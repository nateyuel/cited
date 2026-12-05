"""Document endpoints: upload, list, inspect chunks, delete."""

from datetime import datetime, timedelta
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cited.config import Settings, get_settings
from cited.db import get_session
from cited.demo.limits import check_upload
from cited.demo.visitor import ClientKey, Visitor, find_visible, visible
from cited.ingest.embed import Embedder, get_embedder
from cited.ingest.parse import InvalidPdfError
from cited.ingest.service import NoTextError, TooManyPagesError, ingest_pdf
from cited.models import Chunk, Document

MAX_UPLOAD_BYTES = 25 * 1024 * 1024

router = APIRouter(prefix="/documents", tags=["documents"])

SessionDep = Annotated[Session, Depends(get_session)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class DocumentOut(BaseModel):
    id: int
    filename: str
    page_count: int
    chunk_count: int
    created_at: datetime
    # Demo mode only: part of the library, or when an upload will be removed.
    protected: bool = False
    expires_at: datetime | None = None


class ChunkOut(BaseModel):
    id: int
    position: int
    page: int
    text: str
    bboxes: list[list[float]]


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile,
    session: SessionDep,
    embedder: EmbedderDep,
    settings: SettingsDep,
    visitor: Visitor,
    client: ClientKey,
) -> DocumentOut:
    limit = MAX_UPLOAD_BYTES
    if settings.demo_mode:
        _check_may_upload(session, settings, visitor, client)
        limit = settings.demo_max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"PDF is larger than {limit // (1024 * 1024)} MB"
        )
    try:
        document = ingest_pdf(
            session,
            embedder,
            file.filename or "",
            data,
            owner_id=visitor if settings.demo_mode else None,
            max_pages=settings.demo_max_pages if settings.demo_mode else None,
        )
    except (InvalidPdfError, NoTextError, TooManyPagesError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return _document_out(document, len(document.chunks), settings)


def _check_may_upload(
    session: Session, settings: Settings, visitor: str | None, client: str
) -> None:
    if visitor is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "reload the page, then try again")
    kept = session.scalar(
        select(func.count()).select_from(Document).where(Document.owner_id == visitor)
    )
    if (kept or 0) >= settings.demo_max_documents:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"you can keep {settings.demo_max_documents} documents at a time; "
            "delete one to add another",
        )
    check_upload(session, settings, client)


@router.get("")
def list_documents(
    session: SessionDep, settings: SettingsDep, visitor: Visitor
) -> list[DocumentOut]:
    counts = (
        select(Chunk.document_id, func.count().label("n")).group_by(Chunk.document_id).subquery()
    )
    rows = session.execute(
        select(Document, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.document_id == Document.id)
        .where(visible(settings, visitor))
        .order_by(Document.created_at.desc())
    ).all()
    return [_document_out(doc, n, settings) for doc, n in rows]


@router.get("/{document_id}/chunks")
def list_chunks(
    document_id: int, session: SessionDep, settings: SettingsDep, visitor: Visitor
) -> list[ChunkOut]:
    if find_visible(session, settings, visitor, document_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    chunks = session.scalars(
        select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.position)
    )
    return [
        ChunkOut(id=c.id, position=c.position, page=c.page, text=c.text, bboxes=c.bboxes)
        for c in chunks
    ]


@router.get("/{document_id}/pdf", response_class=Response)
def get_pdf(
    document_id: int, session: SessionDep, settings: SettingsDep, visitor: Visitor
) -> Response:
    """The original file, for the page viewer."""
    document = find_visible(session, settings, visitor, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    return Response(
        document.pdf,
        media_type="application/pdf",
        headers={
            # The filename comes from an upload, so it is percent-encoded.
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(document.filename, safe='')}",
            # A document's bytes never change, but it can be deleted.
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
            # The answer differs by visitor in demo mode.
            "Vary": "X-Visitor-Id",
        },
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int, session: SessionDep, settings: SettingsDep, visitor: Visitor
) -> None:
    document = find_visible(session, settings, visitor, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    if settings.demo_mode and document.protected:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "the demo library cannot be deleted")
    session.delete(document)
    session.commit()


def _document_out(document: Document, chunk_count: int, settings: Settings) -> DocumentOut:
    expires_at = None
    if settings.demo_mode and document.owner_id and not document.protected:
        expires_at = document.created_at + timedelta(hours=settings.demo_upload_ttl_hours)
    return DocumentOut(
        protected=settings.demo_mode and document.protected,
        expires_at=expires_at,
        id=document.id,
        filename=document.filename,
        page_count=document.page_count,
        chunk_count=chunk_count,
        created_at=document.created_at,
    )

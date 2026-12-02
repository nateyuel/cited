"""Document endpoints: upload, list, inspect chunks, delete."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cited.db import get_session
from cited.ingest.chunk import chunk_blocks
from cited.ingest.embed import Embedder, get_embedder
from cited.ingest.parse import InvalidPdfError, parse_pdf
from cited.models import Chunk, Document

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_FILENAME_LENGTH = 255

router = APIRouter(prefix="/documents", tags=["documents"])

SessionDep = Annotated[Session, Depends(get_session)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


class DocumentOut(BaseModel):
    id: int
    filename: str
    page_count: int
    chunk_count: int
    created_at: datetime


class ChunkOut(BaseModel):
    id: int
    position: int
    page: int
    text: str
    bboxes: list[list[float]]


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(file: UploadFile, session: SessionDep, embedder: EmbedderDep) -> DocumentOut:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "PDF is larger than 25 MB")
    try:
        page_count, blocks = parse_pdf(data)
    except InvalidPdfError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    chunks = chunk_blocks(blocks)
    if not chunks:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "no extractable text (scanned PDFs are not supported yet)",
        )

    vectors = embedder.embed([c.text for c in chunks])
    document = Document(
        filename=(file.filename or "document.pdf")[:MAX_FILENAME_LENGTH],
        page_count=page_count,
        pdf=data,
        chunks=[
            Chunk(position=i, page=c.page, text=c.text, bboxes=c.bboxes, embedding=v)
            for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
        ],
    )
    session.add(document)
    session.commit()
    return _document_out(document, len(chunks))


@router.get("")
def list_documents(session: SessionDep) -> list[DocumentOut]:
    counts = (
        select(Chunk.document_id, func.count().label("n")).group_by(Chunk.document_id).subquery()
    )
    rows = session.execute(
        select(Document, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.document_id == Document.id)
        .order_by(Document.created_at.desc())
    ).all()
    return [_document_out(doc, n) for doc, n in rows]


@router.get("/{document_id}/chunks")
def list_chunks(document_id: int, session: SessionDep) -> list[ChunkOut]:
    if session.get(Document, document_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    chunks = session.scalars(
        select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.position)
    )
    return [
        ChunkOut(id=c.id, position=c.position, page=c.page, text=c.text, bboxes=c.bboxes)
        for c in chunks
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, session: SessionDep) -> None:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    session.delete(document)
    session.commit()


def _document_out(document: Document, chunk_count: int) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        filename=document.filename,
        page_count=document.page_count,
        chunk_count=chunk_count,
        created_at=document.created_at,
    )

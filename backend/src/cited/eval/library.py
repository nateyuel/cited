"""The demo document library: download the PDFs and load them into the database."""

import hashlib
import urllib.request
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from cited.eval.testset import LibraryDocument
from cited.ingest.embed import Embedder
from cited.ingest.service import ingest_pdf
from cited.models import Document


def fetch_library(documents: list[LibraryDocument], library: Path) -> list[str]:
    """Download missing PDFs and check every file against its checksum.

    Returns a line per document describing what happened.
    """
    library.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for doc in documents:
        path = library / doc.file
        if path.exists() and _sha256(path.read_bytes()) == doc.sha256:
            lines.append(f"{doc.file}: already present")
            continue
        request = urllib.request.Request(doc.url, headers={"User-Agent": "cited-eval"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if _sha256(data) != doc.sha256:
            raise RuntimeError(f"{doc.file}: downloaded file does not match the expected checksum")
        path.write_bytes(data)
        lines.append(f"{doc.file}: downloaded {len(data) // 1024} KB")
    return lines


def ingest_library(
    session: Session, embedder: Embedder, documents: list[LibraryDocument], library: Path
) -> list[str]:
    """Store each library PDF that is not already in the database."""
    lines: list[str] = []
    for doc in documents:
        # A visitor's upload that happens to share the name is not the library's copy.
        existing = session.scalars(
            select(Document).where(Document.filename == doc.file, Document.owner_id.is_(None))
        ).first()
        if existing is not None:
            existing.protected = True
            session.commit()
            lines.append(f"{doc.file}: already ingested")
            continue
        data = (library / doc.file).read_bytes()
        document = ingest_pdf(session, embedder, doc.file, data, protected=True)
        lines.append(f"{doc.file}: {document.page_count} pages, {len(document.chunks)} chunks")
    return lines


def library_document_ids(session: Session, documents: list[LibraryDocument]) -> list[int]:
    """Database ids of the library documents; raises if one has not been ingested."""
    files = [doc.file for doc in documents]
    rows = session.execute(
        select(Document.filename, Document.id).where(
            Document.filename.in_(files), Document.owner_id.is_(None)
        )
    ).all()
    found = {filename for filename, _ in rows}
    missing = [f for f in files if f not in found]
    if missing:
        raise LookupError(f"not ingested: {missing}; run `cited eval ingest`")
    return [document_id for _, document_id in rows]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

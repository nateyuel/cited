"""Turn PDF bytes into a stored document with embedded chunks."""

from sqlalchemy.orm import Session

from cited.config import get_settings
from cited.ingest.chunk import chunk_blocks
from cited.ingest.embed import Embedder
from cited.ingest.parse import parse_pdf
from cited.models import Chunk, Document

MAX_FILENAME_LENGTH = 255


class NoTextError(ValueError):
    """The PDF has no extractable text, for example a scan."""


def ingest_pdf(session: Session, embedder: Embedder, filename: str, data: bytes) -> Document:
    """Parse, chunk, embed and store a PDF.

    Raises `InvalidPdfError` for bytes that are not a PDF and `NoTextError` for a
    PDF without text.
    """
    page_count, blocks = parse_pdf(data)
    chunks = chunk_blocks(blocks, get_settings().chunk_max_words)
    if not chunks:
        raise NoTextError("no extractable text (scanned PDFs are not supported yet)")

    vectors = embedder.embed([c.text for c in chunks])
    document = Document(
        filename=(filename or "document.pdf")[:MAX_FILENAME_LENGTH],
        page_count=page_count,
        pdf=data,
        chunks=[
            Chunk(position=i, page=c.page, text=c.text, bboxes=c.bboxes, embedding=v)
            for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
        ],
    )
    session.add(document)
    session.commit()
    return document

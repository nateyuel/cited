"""Extract text blocks with their page number and bounding box from a PDF."""

import re

import pymupdf

from cited.ingest.blocks import Block
from cited.ingest.furniture import strip_page_furniture


class InvalidPdfError(ValueError):
    """The bytes are not a readable PDF."""


def clean_block_text(text: str) -> str:
    """Join words hyphenated across a line break and collapse whitespace.

    Only lowercase-to-lowercase breaks are joined, so "magni-\ntude" becomes
    "magnitude" while "AI-\nRMF" keeps its hyphen.
    """
    return " ".join(re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text).split())


def parse_pdf(data: bytes) -> tuple[int, list[Block]]:
    """Return the page count and the text blocks in reading order.

    Pages are numbered from 1. Image blocks, blank text and repeated page headers and
    footers are skipped.
    """
    # PyMuPDF turns plain text into pages, so check the header first.
    # The PDF spec allows the header anywhere in the first 1024 bytes.
    if b"%PDF-" not in data[:1024]:
        raise InvalidPdfError("not a readable PDF")
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise InvalidPdfError("not a readable PDF") from exc
    if not doc.is_pdf:
        doc.close()
        raise InvalidPdfError("not a readable PDF")

    with doc:
        blocks: list[Block] = []
        heights: dict[int, float] = {}
        for page in doc:
            heights[page.number + 1] = page.rect.height
            for x0, y0, x1, y1, text, _, kind in page.get_text("blocks", sort=True):
                cleaned = clean_block_text(str(text))
                if kind == 0 and cleaned:
                    blocks.append(Block(page.number + 1, cleaned, (x0, y0, x1, y1)))
        return doc.page_count, strip_page_furniture(blocks, heights)

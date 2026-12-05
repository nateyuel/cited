"""Find where a cited quote sits on its PDF page, so the UI can highlight it."""

from dataclasses import dataclass
from types import TracebackType

import pymupdf

from cited.answer.citations import Citation
from cited.ingest.blocks import Rect
from cited.text import plain_hyphens

PARTIAL_WORDS = 8


@dataclass(frozen=True)
class Highlight:
    """Rectangles in PDF points, with the page size they are measured against.

    `exact` is False when the quote could not be found on the page and the
    rectangles outline the whole passage instead.
    """

    rects: list[Rect]
    page_width: float
    page_height: float
    exact: bool


class HighlightLocator:
    """Opens each PDF once and locates quotes on its pages. Use as a context manager."""

    def __init__(self, pdfs: dict[int, bytes]) -> None:
        self._pdfs = pdfs
        self._open: dict[int, pymupdf.Document] = {}

    def __enter__(self) -> "HighlightLocator":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        for doc in self._open.values():
            doc.close()
        self._open.clear()

    def locate(self, citation: Citation) -> Highlight | None:
        """Where the quote is, or None if the PDF or page is not available."""
        passage = citation.passage
        doc = self._document(passage.document_id)
        if doc is None or not 1 <= passage.page <= doc.page_count:
            return None
        page = doc[passage.page - 1]
        rects = _search(page, citation.quote)
        exact = bool(rects)
        # Fall back to the passage for text PyMuPDF cannot match, for example a word
        # hyphenated across lines.
        rects = rects or passage.bboxes
        return Highlight(_as_displayed(page, rects), page.rect.width, page.rect.height, exact)

    def _document(self, document_id: int) -> pymupdf.Document | None:
        if document_id not in self._open:
            data = self._pdfs.get(document_id)
            if data is None:
                return None
            self._open[document_id] = pymupdf.open(stream=data, filetype="pdf")
        return self._open[document_id]


def _as_displayed(page: pymupdf.Page, rects: list[Rect]) -> list[Rect]:
    """Text coordinates ignore page rotation; a viewer draws the rotated page."""
    turned = (pymupdf.Rect(r) * page.rotation_matrix for r in rects)
    return [(r.x0, r.y0, r.x1, r.y1) for r in turned]


def _search(page: pymupdf.Page, quote: str) -> list[Rect]:
    words = quote.split()
    start = " ".join(words[:PARTIAL_WORDS])
    for attempt in (quote, plain_hyphens(quote), start, plain_hyphens(start)):
        found = page.search_for(attempt)
        if found:
            return [(r.x0, r.y0, r.x1, r.y1) for r in found]
    return []

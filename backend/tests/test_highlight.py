import pymupdf
import pytest

from cited.answer.citations import Citation, Passage
from cited.answer.highlight import HighlightLocator
from tests.pdfs import make_pdf

SENTENCE = "Risk is the composite measure of an event probability and its consequences."
LONG = " ".join(["Filler words fill this line of the paragraph so it wraps."] * 4) + (
    " The framework does not prescribe risk tolerance for any organization."
)
FALLBACK_BOX = (10.0, 20.0, 30.0, 40.0)


def citation(quote: str, page: int = 1, document_id: int = 1) -> Citation:
    passage = Passage(1, 1, document_id, "doc.pdf", page, SENTENCE, [FALLBACK_BOX])
    return Citation(passage, quote)


def test_a_quote_is_located_on_its_page() -> None:
    pdfs = {1: make_pdf([[SENTENCE]])}

    with HighlightLocator(pdfs) as locator:
        highlight = locator.locate(citation("composite measure of an event"))

    assert highlight is not None
    assert highlight.exact
    x0, y0, x1, y1 = highlight.rects[0]
    assert 0 <= x0 < x1 <= highlight.page_width
    assert 0 <= y0 < y1 <= highlight.page_height


def test_a_quote_that_wraps_across_lines_is_still_found() -> None:
    pdfs = {1: make_pdf([[LONG]])}

    with HighlightLocator(pdfs) as locator:
        highlight = locator.locate(citation("paragraph so it wraps. Filler words fill this line"))

    assert highlight is not None
    assert highlight.exact
    assert len(highlight.rects) >= 2


def test_a_quote_the_pdf_text_does_not_contain_falls_back_to_the_passage_boxes() -> None:
    pdfs = {1: make_pdf([[SENTENCE]])}

    with HighlightLocator(pdfs) as locator:
        highlight = locator.locate(citation("text that is not on the page at all"))

    assert highlight is not None
    assert not highlight.exact
    assert highlight.rects == [FALLBACK_BOX]


def test_the_quote_is_searched_on_the_cited_page_only() -> None:
    pdfs = {1: make_pdf([["Nothing relevant here."], [SENTENCE]])}

    with HighlightLocator(pdfs) as locator:
        on_page_one = locator.locate(citation("composite measure of an event", page=1))
        on_page_two = locator.locate(citation("composite measure of an event", page=2))

    assert on_page_one is not None and not on_page_one.exact
    assert on_page_two is not None and on_page_two.exact


def test_a_missing_pdf_or_page_gives_no_highlight() -> None:
    pdfs = {1: make_pdf([[SENTENCE]])}

    with HighlightLocator(pdfs) as locator:
        assert locator.locate(citation("composite measure", document_id=2)) is None
        assert locator.locate(citation("composite measure", page=5)) is None


def test_a_quote_with_a_typographic_hyphen_is_still_located() -> None:
    pdfs = {1: make_pdf([["The system is privacy-enhanced by design."]])}

    with HighlightLocator(pdfs) as locator:
        highlight = locator.locate(citation("is privacy\N{NON-BREAKING HYPHEN}enhanced by design"))

    assert highlight is not None
    assert highlight.exact


def test_rectangles_on_a_rotated_page_match_the_page_as_displayed() -> None:
    doc = pymupdf.open(stream=make_pdf([[SENTENCE]]), filetype="pdf")
    upright = doc[0].search_for("composite measure of an event")[0]
    doc[0].set_rotation(90)
    pdfs = {1: doc.tobytes()}
    doc.close()

    with HighlightLocator(pdfs) as locator:
        highlight = locator.locate(citation("composite measure of an event"))

    assert highlight is not None
    assert highlight.page_width > highlight.page_height
    x0, y0, x1, y1 = highlight.rects[0]
    # A quarter turn clockwise: the line now runs downwards near the right edge.
    assert y1 - y0 > x1 - x0
    assert x1 == pytest.approx(highlight.page_width - upright.y0, abs=0.5)
    assert y0 == pytest.approx(upright.x0, abs=0.5)

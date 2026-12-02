from cited.ingest.blocks import Block
from cited.ingest.furniture import strip_page_furniture
from cited.ingest.parse import parse_pdf
from tests.pdfs import make_pdf

HEIGHT = 800.0


def block(page: int, text: str, y: float) -> Block:
    return Block(page, text, (0.0, y, 100.0, y + 10))


def heights(pages: int) -> dict[int, float]:
    return {p: HEIGHT for p in range(1, pages + 1)}


def texts(blocks: list[Block]) -> list[str]:
    return [b.text for b in blocks]


def test_repeated_headers_and_numbered_footers_are_removed() -> None:
    blocks = []
    for page in range(1, 6):
        blocks += [
            block(page, "Report Title 2024", 10),
            block(page, f"Body text of page {page}.", 300),
            block(page, f"Page {page}", 760),
        ]

    kept = strip_page_furniture(blocks, heights(5))

    assert texts(kept) == [f"Body text of page {p}." for p in range(1, 6)]


def test_a_repeated_line_in_the_middle_of_pages_is_kept() -> None:
    blocks = [block(p, "See the appendix.", 300) for p in range(1, 6)]

    assert strip_page_furniture(blocks, heights(5)) == blocks


def test_text_in_the_edge_band_that_does_not_repeat_is_kept() -> None:
    blocks = [
        block(p, f"Chapter {p} title", 10) if p == 1 else block(p, "Body.", 300)
        for p in range(1, 6)
    ]
    blocks.append(block(2, "Footnote text unique to this page", 770))

    kept = strip_page_furniture(blocks, heights(5))

    assert "Chapter 1 title" in texts(kept)
    assert "Footnote text unique to this page" in texts(kept)


def test_documents_shorter_than_three_pages_are_left_alone() -> None:
    blocks = [block(p, "Title", 10) for p in (1, 2)]

    assert strip_page_furniture(blocks, heights(2)) == blocks


def test_furniture_must_repeat_on_a_share_of_a_long_documents_pages() -> None:
    # Appears on 3 of 20 pages: above the 3-page floor but below 30% of the document.
    blocks = [block(p, "Section banner", 10) for p in (1, 2, 3)]

    assert strip_page_furniture(blocks, heights(20)) == blocks


def test_parse_pdf_drops_headers_and_page_numbers_from_a_real_pdf() -> None:
    bodies = ["Apples are red.", "Bananas are yellow.", "Cherries are dark.", "Dates are sweet."]
    data = make_pdf([[body] for body in bodies], header="Annual Report 2024", page_numbers=True)

    _, blocks = parse_pdf(data)

    assert texts(blocks) == bodies

import pytest

from cited.ingest.blocks import Block
from cited.ingest.chunk import chunk_blocks
from cited.ingest.parse import InvalidPdfError, clean_block_text, parse_pdf
from tests.pdfs import make_pdf


def block(page: int, text: str, y: float = 0) -> Block:
    return Block(page, text, (0.0, y, 100.0, y + 10))


def test_parse_returns_page_count_and_blocks_with_pages_and_boxes() -> None:
    data = make_pdf([["Alpha on page one."], ["Beta on page two."]])

    page_count, blocks = parse_pdf(data)

    assert page_count == 2
    assert [(b.page, b.text) for b in blocks] == [
        (1, "Alpha on page one."),
        (2, "Beta on page two."),
    ]
    x0, y0, x1, y1 = blocks[0].bbox
    assert x0 < x1 and y0 < y1


@pytest.mark.parametrize(
    "data",
    [b"not a pdf", b"# Notes\n\nPlain text that PyMuPDF would happily open.\n" * 20],
)
def test_parse_rejects_bytes_that_are_not_a_pdf(data: bytes) -> None:
    with pytest.raises(InvalidPdfError):
        parse_pdf(data)


def test_parse_rejects_a_truncated_pdf() -> None:
    with pytest.raises(InvalidPdfError):
        parse_pdf(make_pdf([["Some text."]])[:40])


def test_chunks_never_cross_a_page() -> None:
    blocks = [block(1, "one two three."), block(2, "four five six.")]

    chunks = chunk_blocks(blocks, max_words=100)

    assert [c.page for c in chunks] == [1, 2]


def test_blocks_merge_until_the_word_limit() -> None:
    blocks = [block(1, "a b c d."), block(1, "e f g h."), block(1, "i j k l.")]

    chunks = chunk_blocks(blocks, max_words=8)

    assert [c.text for c in chunks] == ["a b c d.\ne f g h.", "i j k l."]
    assert len(chunks[0].bboxes) == 2


def test_a_heading_moves_to_the_chunk_of_the_text_it_introduces() -> None:
    blocks = [
        block(1, "a b c d e f."),
        block(1, "Risk management"),
        block(1, "g h i j k l."),
    ]

    chunks = chunk_blocks(blocks, max_words=8)

    assert [c.text for c in chunks] == ["a b c d e f.", "Risk management\ng h i j k l."]


def test_a_block_longer_than_the_limit_is_its_own_chunk() -> None:
    long_text = " ".join(["word"] * 50) + "."

    chunks = chunk_blocks([block(1, "Intro."), block(1, long_text)], max_words=10)

    assert [c.text for c in chunks] == ["Intro.", long_text]


def test_words_hyphenated_across_a_line_break_are_rejoined() -> None:
    assert clean_block_text("the magni-\ntude of harm") == "the magnitude of harm"


def test_a_hyphen_before_a_capital_is_kept() -> None:
    assert clean_block_text("the AI-\nRMF") == "the AI- RMF"

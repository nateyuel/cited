"""Group text blocks into chunks that never cross a page."""

from dataclasses import dataclass
from itertools import groupby

from cited.ingest.blocks import Block, Rect

# Chosen on the eval: 120 and 180 words were within noise, 280 and 400 retrieved worse. Smaller
# chunks keep one list item or paragraph from being buried among unrelated ones.
MAX_WORDS = 180
HEADING_MAX_WORDS = 12


@dataclass(frozen=True)
class PageChunk:
    page: int
    text: str
    bboxes: list[Rect]


def _words(text: str) -> int:
    return len(text.split())


def _is_heading(block: Block) -> bool:
    text = block.text
    return _words(text) <= HEADING_MAX_WORDS and not text.endswith((".", ",", ";", ":"))


def chunk_blocks(blocks: list[Block], max_words: int = MAX_WORDS) -> list[PageChunk]:
    """Merge consecutive blocks on a page until a chunk reaches `max_words`.

    A heading is never left at the end of a chunk: it starts the next one.
    A single block longer than `max_words` becomes its own chunk.
    """
    chunks: list[PageChunk] = []
    for page, group in groupby(blocks, key=lambda b: b.page):
        current: list[Block] = []
        size = 0
        for block in group:
            heading_only = len(current) == 1 and _is_heading(current[0])
            if current and not heading_only and size + _words(block.text) > max_words:
                held = current.pop() if _is_heading(current[-1]) and len(current) > 1 else None
                chunks.append(_make_chunk(page, current))
                current = [held] if held else []
                size = sum(_words(b.text) for b in current)
            current.append(block)
            size += _words(block.text)
        if current:
            chunks.append(_make_chunk(page, current))
    return chunks


def _make_chunk(page: int, blocks: list[Block]) -> PageChunk:
    return PageChunk(
        page=page,
        text="\n".join(b.text for b in blocks),
        bboxes=[b.bbox for b in blocks],
    )

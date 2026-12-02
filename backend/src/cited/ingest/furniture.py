"""Drop running headers, footers and page numbers before chunking."""

import re
from collections import defaultdict
from math import ceil

from cited.ingest.blocks import Block

EDGE_FRACTION = 0.12
MIN_PAGES = 3
MIN_SHARE_OF_PAGES = 0.3


def strip_page_furniture(blocks: list[Block], page_heights: dict[int, float]) -> list[Block]:
    """Remove blocks that repeat in the top or bottom band of many pages.

    "Page 4", "Page 5" and a title line repeated on every page carry no content, and
    left in they end up inside chunks, where they add noise to embeddings and make
    every page look like the same page. A block is furniture only if it sits in an
    edge band AND its text, with digits ignored, appears on at least
    `MIN_SHARE_OF_PAGES` of the pages (and at least `MIN_PAGES`), so body text that
    happens to reach the page edge is kept.
    """
    pages_by_text: dict[str, set[int]] = defaultdict(set)
    for block in blocks:
        if _in_edge_band(block, page_heights):
            pages_by_text[_key(block.text)].add(block.page)

    threshold = max(MIN_PAGES, ceil(MIN_SHARE_OF_PAGES * len(page_heights)))
    repeated = {text for text, pages in pages_by_text.items() if len(pages) >= threshold}
    return [b for b in blocks if not (_in_edge_band(b, page_heights) and _key(b.text) in repeated)]


def _in_edge_band(block: Block, page_heights: dict[int, float]) -> bool:
    height = page_heights[block.page]
    centre = (block.bbox[1] + block.bbox[3]) / 2 / height
    return centre < EDGE_FRACTION or centre > 1 - EDGE_FRACTION


def _key(text: str) -> str:
    return re.sub(r"\d+", "#", text.casefold())

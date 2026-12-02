"""The unit the parser produces and the chunker consumes."""

from dataclasses import dataclass

Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class Block:
    page: int
    text: str
    bbox: Rect

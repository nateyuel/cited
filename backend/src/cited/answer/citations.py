"""Check the model's citations against the passages it was given.

The model ends each sentence with `[c3: "words copied from passage c3"]`. A citation
counts only if those words really appear in that passage, so a model cannot invent
a source: a fabricated quote is dropped and its sentence is marked unsupported.

gpt-oss sometimes writes its own native brackets instead, `【c3: "..."】`, or closes
with `}`. Those are read too: the brackets carry no meaning, and the quote is still
checked word for word.
"""

import re
from dataclasses import dataclass

from cited.ingest.blocks import Rect
from cited.retrieve.search import Hit
from cited.text import normalize

MIN_QUOTE_WORDS = 4

_OPEN = '"“'
_CLOSE = '"”'
_CITATION = re.compile(rf"[\[【]c(\d+)\s*:\s*[{_OPEN}](.+?)[{_CLOSE}]\s*[\]】}}]", re.DOTALL)
_BARE_REFERENCE = re.compile(r"[\[【]c\d+[\]】]")
_PLACEHOLDER = re.compile(r"\x00(\d+)\x00")
_PLACEHOLDER_AND_SPACE_BEFORE = re.compile(r"\s*\x00\d+\x00")
_LEADING_PLACEHOLDERS = re.compile(r"^(?:\x00\d+\x00\s*)+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Passage:
    """A retrieved chunk as the model saw it, numbered from 1."""

    ref: int
    chunk_id: int
    document_id: int
    filename: str
    page: int
    text: str
    bboxes: list[Rect]
    score: float = 0.0

    @classmethod
    def from_hit(cls, ref: int, hit: Hit) -> "Passage":
        return cls(
            ref=ref,
            chunk_id=hit.chunk_id,
            document_id=hit.document_id,
            filename=hit.filename,
            page=hit.page,
            text=hit.text,
            bboxes=[(b[0], b[1], b[2], b[3]) for b in hit.bboxes],
            score=hit.score,
        )


@dataclass(frozen=True)
class Citation:
    passage: Passage
    quote: str


@dataclass(frozen=True)
class Statement:
    text: str
    citations: list[Citation]

    @property
    def supported(self) -> bool:
        return bool(self.citations)


@dataclass(frozen=True)
class VerifiedAnswer:
    statements: list[Statement]
    rejected_citations: int


def verify_answer(raw: str, passages: list[Passage]) -> VerifiedAnswer:
    """Split the answer into sentences and keep only citations that check out."""
    by_ref = {p.ref: p for p in passages}
    markers: list[tuple[int, str]] = []

    def stash(match: re.Match[str]) -> str:
        markers.append((int(match.group(1)), match.group(2)))
        return f"\x00{len(markers) - 1}\x00"

    text = _BARE_REFERENCE.sub("", _CITATION.sub(stash, raw))

    statements: list[Statement] = []
    rejected = 0
    for sentence in _split_sentences(text):
        verified: list[Citation] = []
        for index in (int(m.group(1)) for m in _PLACEHOLDER.finditer(sentence)):
            ref, quote = markers[index]
            passage = by_ref.get(ref)
            if passage is not None and _quote_is_in(quote, passage):
                citation = Citation(passage, quote.strip())
                if citation not in verified:
                    verified.append(citation)
            else:
                rejected += 1
        visible = " ".join(_PLACEHOLDER_AND_SPACE_BEFORE.sub("", sentence).split())
        if visible:
            statements.append(Statement(visible, verified))
    return VerifiedAnswer(statements, rejected)


def _quote_is_in(quote: str, passage: Passage) -> bool:
    return len(quote.split()) >= MIN_QUOTE_WORDS and normalize(quote) in normalize(passage.text)


def _split_sentences(text: str) -> list[str]:
    """Split on sentence ends, keeping each citation with the sentence it supports.

    Models put a citation before the full stop or after it. A piece that starts with
    citations, or holds only citations, belongs to the sentence before it.
    """
    sentences: list[str] = []
    for piece in _SENTENCE_END.split(text.strip()):
        leading = _LEADING_PLACEHOLDERS.match(piece)
        if leading and sentences:
            sentences[-1] += " " + leading.group(0)
            piece = piece[leading.end() :]
        if piece.strip():
            sentences.append(piece)
    return sentences

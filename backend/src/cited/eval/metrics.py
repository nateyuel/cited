"""Retrieval metrics."""

import math

from cited.retrieve.search import Hit
from cited.text import normalize


def first_hit_rank(hits: list[Hit], filename: str, pages: set[int]) -> int | None:
    """1-based rank of the first hit on an expected page of the expected document."""
    for rank, hit in enumerate(hits, start=1):
        if hit.filename == filename and hit.page in pages:
            return rank
    return None


def first_evidence_rank(hits: list[Hit], filename: str, evidence: str) -> int | None:
    """1-based rank of the first hit from the expected document whose text has the evidence.

    Stricter than `first_hit_rank`: a chunk on the right page that lacks the answer
    does not count, which is what matters when the chunks are the model's only source.
    """
    quote = normalize(evidence)
    for rank, hit in enumerate(hits, start=1):
        if hit.filename == filename and quote in normalize(hit.text):
            return rank
    return None


def hit_rate(ranks: list[int | None], k: int) -> float:
    """Share of questions whose first correct hit is within the top `k`."""
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mean_reciprocal_rank(ranks: list[int | None]) -> float:
    if not ranks:
        return 0.0
    return sum(1 / r for r in ranks if r is not None) / len(ranks)


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile, `q` in [0, 100]."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(q / 100 * len(ordered)) - 1)
    return ordered[index]

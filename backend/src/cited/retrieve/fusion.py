"""Reciprocal rank fusion."""

RRF_K = 60


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Merge ranked id lists into one list of (id, score), best first.

    Each id scores the sum of 1 / (k + rank) over the lists that contain it, so an
    id ranked well by several retrievers beats one ranked first by only one.
    Ties keep the order of first appearance.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)

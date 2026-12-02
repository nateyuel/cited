from cited.eval.metrics import first_hit_rank, hit_rate, mean_reciprocal_rank, percentile
from cited.retrieve.search import Hit


def hit(filename: str, page: int) -> Hit:
    return Hit(
        chunk_id=0, document_id=0, filename=filename, page=page, text="", bboxes=[], score=0.0
    )


def test_first_hit_rank_requires_the_right_document_and_page() -> None:
    hits = [hit("a.pdf", 2), hit("b.pdf", 5), hit("a.pdf", 5)]

    assert first_hit_rank(hits, "a.pdf", {5, 6}) == 3
    assert first_hit_rank(hits, "a.pdf", {9}) is None


def test_hit_rate_counts_questions_found_within_k() -> None:
    ranks = [1, 3, None, 6]

    assert hit_rate(ranks, 1) == 0.25
    assert hit_rate(ranks, 5) == 0.5
    assert hit_rate(ranks, 10) == 0.75


def test_mean_reciprocal_rank_gives_zero_for_misses() -> None:
    assert mean_reciprocal_rank([1, 2, None, None]) == (1 + 0.5) / 4


def test_empty_inputs_score_zero() -> None:
    assert hit_rate([], 5) == 0.0
    assert mean_reciprocal_rank([]) == 0.0
    assert percentile([], 95) == 0.0


def test_percentile_uses_the_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]

    assert percentile(values, 50) == 50.0
    assert percentile(values, 95) == 95.0

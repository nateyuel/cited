"""Run the retrieval eval: search every question and score where the answer ranked."""

import time
from dataclasses import asdict, dataclass
from statistics import median

from sqlalchemy.orm import Session

from cited.eval.metrics import (
    first_evidence_rank,
    first_hit_rank,
    hit_rate,
    mean_reciprocal_rank,
    percentile,
)
from cited.eval.testset import TestSet
from cited.ingest.embed import Embedder
from cited.retrieve.rerank import Reranker
from cited.retrieve.search import RERANK_DEPTH, Mode, search

DEPTH = 10
KS = (1, 3, 5, 10)
MODES: tuple[Mode, ...] = ("vector", "keyword", "hybrid", "hybrid_rerank")


@dataclass(frozen=True)
class QuestionResult:
    question_id: str
    answerable: bool
    rank: int | None
    top_score: float | None
    latency_ms: float
    # Rank of the first chunk that contains the evidence quote, not just the page.
    evidence_rank: int | None = None


def run_retrieval(
    session: Session,
    testset: TestSet,
    *,
    mode: Mode,
    embedder: Embedder,
    reranker: Reranker,
    document_ids: list[int],
    rerank_depth: int = RERANK_DEPTH,
) -> list[QuestionResult]:
    """Search each question within `document_ids`, the library, so other uploads in the
    database cannot change the result."""
    results: list[QuestionResult] = []
    for q in testset.questions:
        started = time.perf_counter()
        hits = search(
            session,
            q.question,
            embedder=embedder,
            reranker=reranker,
            mode=mode,
            top_k=DEPTH,
            document_ids=document_ids,
            rerank_depth=rerank_depth,
        )
        latency_ms = (time.perf_counter() - started) * 1000
        rank = (
            first_hit_rank(hits, q.expected_doc or "", set(q.expected_pages))
            if q.answerable
            else None
        )
        evidence_rank = (
            first_evidence_rank(hits, q.expected_doc or "", q.evidence or "")
            if q.answerable
            else None
        )
        results.append(
            QuestionResult(
                q.id,
                q.answerable,
                rank,
                hits[0].score if hits else None,
                latency_ms,
                evidence_rank,
            )
        )
    return results


def summarize(results: list[QuestionResult]) -> dict[str, object]:
    """Metrics over the answerable questions, plus timing and top scores for all."""
    ranks = [r.rank for r in results if r.answerable]
    evidence_ranks = [r.evidence_rank for r in results if r.answerable]
    answerable_scores = [r.top_score for r in results if r.answerable and r.top_score is not None]
    unanswerable_scores = [
        r.top_score for r in results if not r.answerable and r.top_score is not None
    ]
    latencies = [r.latency_ms for r in results]
    return {
        "questions": len(ranks),
        **{f"hit@{k}": round(hit_rate(ranks, k), 3) for k in KS},
        "mrr": round(mean_reciprocal_rank(ranks), 3),
        **{f"evidence@{k}": round(hit_rate(evidence_ranks, k), 3) for k in KS},
        "latency_p50_ms": round(percentile(latencies, 50), 1),
        "latency_p95_ms": round(percentile(latencies, 95), 1),
        "median_top_score_answerable": _median(answerable_scores),
        "median_top_score_unanswerable": _median(unanswerable_scores),
    }


def per_question(results: list[QuestionResult]) -> list[dict[str, object]]:
    return [asdict(r) for r in results]


def _median(values: list[float]) -> float | None:
    return round(median(values), 3) if values else None

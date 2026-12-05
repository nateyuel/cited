"""Hybrid search over chunks: pgvector similarity plus Postgres full-text search."""

from dataclasses import dataclass, replace
from typing import Literal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from cited.ingest.embed import Embedder
from cited.models import Chunk, Document
from cited.retrieve.fusion import reciprocal_rank_fusion
from cited.retrieve.rerank import Reranker

Mode = Literal["vector", "keyword", "hybrid", "hybrid_rerank"]

CANDIDATES = 30
RERANK_DEPTH = 20


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    document_id: int
    filename: str
    page: int
    text: str
    bboxes: list[list[float]]
    score: float


def search(
    session: Session,
    query: str,
    *,
    embedder: Embedder,
    reranker: Reranker,
    mode: Mode = "hybrid_rerank",
    top_k: int = 8,
    document_ids: list[int] | None = None,
    rerank_depth: int = RERANK_DEPTH,
) -> list[Hit]:
    """Return the `top_k` chunks that best answer `query`, best first.

    `document_ids` limits the search to those documents; None searches all of them.

    `vector` and `keyword` use one retriever; `hybrid` fuses both with reciprocal
    rank fusion; `hybrid_rerank` also reorders the fused candidates with a
    cross-encoder, scoring only the best `rerank_depth` fused candidates because the
    cross-encoder costs time per candidate. The score is specific to the mode and only
    comparable within it.
    """
    if mode == "keyword":
        ids = _keyword_ids(session, query, CANDIDATES, document_ids)
        return _hits(session, [(i, 0.0) for i in ids[:top_k]])
    if mode == "vector":
        ids = _vector_ids(session, embedder.embed_query(query), CANDIDATES, document_ids)
        return _hits(session, [(i, 0.0) for i in ids[:top_k]])

    fused = reciprocal_rank_fusion(
        [
            _vector_ids(session, embedder.embed_query(query), CANDIDATES, document_ids),
            _keyword_ids(session, query, CANDIDATES, document_ids),
        ]
    )
    if mode == "hybrid":
        return _hits(session, fused[:top_k])

    candidates = _hits(session, fused[:rerank_depth])
    if not candidates:
        return []
    scores = reranker.score(query, [h.text for h in candidates])
    ranked = sorted(zip(candidates, scores, strict=True), key=lambda pair: pair[1], reverse=True)
    return [replace(hit, score=score) for hit, score in ranked[:top_k]]


def _vector_ids(
    session: Session, vector: list[float], limit: int, document_ids: list[int] | None
) -> list[int]:
    stmt = select(Chunk.id).order_by(Chunk.embedding.cosine_distance(vector), Chunk.id).limit(limit)
    if document_ids is not None:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))
        # HNSW filters after the index scan, so a selective filter could return fewer
        # than `limit` rows. Iterative scans keep reading the index until it has enough.
        session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    return list(session.scalars(stmt))


def _keyword_ids(
    session: Session, query: str, limit: int, document_ids: list[int] | None
) -> list[int]:
    # Tokenize the query with the same parser that indexed the chunks, then OR the
    # lexemes. plainto_tsquery would AND them, which finds nothing for a question.
    lexemes = session.scalar(
        text(
            "SELECT string_agg(quote_literal(lexeme), ' | ') "
            "FROM unnest(tsvector_to_array(to_tsvector('english', :query))) AS lexeme"
        ),
        {"query": query},
    )
    if not lexemes:
        return []
    tsquery = func.to_tsquery("simple", lexemes)
    stmt = (
        select(Chunk.id)
        .where(Chunk.tsv.op("@@")(tsquery))
        # Many chunks share a rank, so ties are broken by id; otherwise the order, and
        # the eval, would depend on where rows happen to sit on disk.
        .order_by(func.ts_rank_cd(Chunk.tsv, tsquery).desc(), Chunk.id)
        .limit(limit)
    )
    if document_ids is not None:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))
    return list(session.scalars(stmt))


def _hits(session: Session, scored_ids: list[tuple[int, float]]) -> list[Hit]:
    """Load chunks for (id, score) pairs, keeping the given order.

    Ids whose chunk was deleted in the meantime are skipped.
    """
    if not scored_ids:
        return []
    rows = session.execute(
        select(Chunk, Document.filename)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.id.in_([i for i, _ in scored_ids]))
    ).all()
    by_id = {chunk.id: (chunk, filename) for chunk, filename in rows}
    return [
        Hit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            page=chunk.page,
            text=chunk.text,
            bboxes=chunk.bboxes,
            score=score,
        )
        for chunk_id, score in scored_ids
        if chunk_id in by_id
        for chunk, filename in [by_id[chunk_id]]
    ]

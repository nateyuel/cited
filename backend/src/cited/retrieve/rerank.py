"""Cross-encoder reranking."""

from functools import lru_cache
from typing import Protocol

from cited.inference import MODEL_LOCK

MODEL_NAME = "Xenova/ms-marco-MiniLM-L-6-v2"


class Reranker(Protocol):
    def score(self, query: str, texts: list[str]) -> list[float]: ...


class FastReranker:
    """MiniLM cross-encoder via fastembed: scores each (query, passage) pair on CPU."""

    def __init__(self) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._model = TextCrossEncoder(MODEL_NAME)

    def score(self, query: str, texts: list[str]) -> list[float]:
        with MODEL_LOCK:
            return [float(s) for s in self._model.rerank(query, texts)]


@lru_cache
def get_reranker() -> Reranker:
    return FastReranker()

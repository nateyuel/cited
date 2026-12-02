"""Local text embeddings."""

from functools import lru_cache
from typing import Protocol

EMBEDDING_DIM = 384
MODEL_NAME = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


class FastEmbedder:
    """bge-small via fastembed: runs on CPU, no API key, 384 dimensions."""

    def __init__(self) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(MODEL_NAME)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]

    def embed_query(self, query: str) -> list[float]:
        # bge models are trained to see queries with an instruction prefix.
        return [float(x) for x in next(iter(self._model.query_embed(query)))]


@lru_cache
def get_embedder() -> Embedder:
    return FastEmbedder()

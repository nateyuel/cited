"""Local text embeddings."""

from functools import lru_cache
from typing import Protocol

from cited.inference import MODEL_LOCK

EMBEDDING_DIM = 384
MODEL_NAME = "BAAI/bge-small-en-v1.5"
# Every text in a batch is padded to the longest one, so memory grows with both. The
# library's 267 chunks needed over 2 GB at fastembed's default of 256.
BATCH_SIZE = 16


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


class FastEmbedder:
    """bge-small via fastembed: runs on CPU, no API key, 384 dimensions."""

    def __init__(self) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(MODEL_NAME)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        # A turn for each batch, so a question need not wait for a whole upload.
        for start in range(0, len(texts), BATCH_SIZE):
            with MODEL_LOCK:
                batch = self._model.embed(texts[start : start + BATCH_SIZE], batch_size=BATCH_SIZE)
                vectors.extend(vector.tolist() for vector in batch)
        return vectors

    def embed_query(self, query: str) -> list[float]:
        # bge models are trained to see queries with an instruction prefix.
        with MODEL_LOCK:
            return [float(x) for x in next(iter(self._model.query_embed(query)))]


@lru_cache
def get_embedder() -> Embedder:
    return FastEmbedder()

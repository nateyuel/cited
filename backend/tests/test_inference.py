"""The local models take turns, whatever the number of requests."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from time import sleep
from typing import Any

import numpy as np

from cited.ingest.embed import BATCH_SIZE, FastEmbedder
from cited.retrieve.rerank import FastReranker


class Watched:
    """Stands in for both fastembed models and records how many run together."""

    def __init__(self) -> None:
        self.running = 0
        self.most = 0
        self.batches: list[int] = []

    def _run(self) -> None:
        self.running += 1
        self.most = max(self.most, self.running)
        sleep(0.01)
        self.running -= 1

    def embed(self, texts: list[str], batch_size: int) -> Iterator[Any]:
        self.batches.append(len(texts))
        self._run()
        yield from (np.array([float(len(t))]) for t in texts)

    def query_embed(self, query: str) -> Iterator[Any]:
        self._run()
        yield np.array([1.0])

    def rerank(self, query: str, texts: list[str]) -> Iterator[float]:
        self._run()
        yield from (1.0 for _ in texts)


def build(kind: type, model: Watched) -> Any:
    wrapper: Any = object.__new__(kind)  # without loading the real model
    wrapper._model = model
    return wrapper


def test_only_one_model_runs_at_a_time() -> None:
    model = Watched()
    embedder, reranker = build(FastEmbedder, model), build(FastReranker, model)

    with ThreadPoolExecutor(8) as pool:
        for _ in range(4):
            pool.submit(embedder.embed, ["a", "b"])
            pool.submit(embedder.embed_query, "q")
            pool.submit(reranker.score, "q", ["a"])

    assert model.most == 1


def test_a_long_document_is_embedded_in_order_and_in_small_batches() -> None:
    model = Watched()
    texts = ["x" * n for n in range(1, BATCH_SIZE * 2 + 4)]

    vectors = build(FastEmbedder, model).embed(texts)

    assert model.batches == [BATCH_SIZE, BATCH_SIZE, 3]
    assert vectors == [[float(len(t))] for t in texts]

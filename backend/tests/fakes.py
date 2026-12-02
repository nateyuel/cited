"""Fakes for retrieval tests: controllable embeddings and rerank order, plus a seeding helper."""

from sqlalchemy.orm import Session

from cited.ingest.embed import EMBEDDING_DIM
from cited.models import Chunk, Document

TOPICS = ["alpha", "beta", "gamma"]


class TopicEmbedder:
    """Vectors point along the dimension of the first topic word a text mentions."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        vector = [0.01] * EMBEDDING_DIM
        for i, topic in enumerate(TOPICS):
            if topic in query.lower():
                vector[i] = 1.0
                break
        return vector


class ReverseReranker:
    """Prefers shorter passages, so tests can see the rerank order."""

    def score(self, query: str, texts: list[str]) -> list[float]:
        return [-float(len(t)) for t in texts]


def seed(session: Session, texts: list[str], filename: str = "doc.pdf") -> list[int]:
    """Store one document with one chunk per text; chunk i is on page i + 1."""
    embedder = TopicEmbedder()
    document = Document(filename=filename, page_count=len(texts), pdf=b"", chunks=[])
    document.chunks = [
        Chunk(position=i, page=i + 1, text=t, bboxes=[], embedding=embedder.embed([t])[0])
        for i, t in enumerate(texts)
    ]
    session.add(document)
    session.commit()
    return [c.id for c in document.chunks]

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from cited.db import get_engine
from cited.ingest.embed import get_embedder
from cited.retrieve.rerank import get_reranker
from tests.fakes import ReverseReranker, TopicEmbedder, seed


def use_fakes(client: TestClient) -> None:
    overrides = client.app.dependency_overrides  # type: ignore[attr-defined]
    overrides[get_embedder] = TopicEmbedder
    overrides[get_reranker] = ReverseReranker


def test_search_returns_ranked_hits_with_page_and_boxes(client: TestClient) -> None:
    use_fakes(client)
    with Session(get_engine()) as session:
        seed(session, ["alpha short", "alpha a longer passage"], filename="a.pdf")

    response = client.post("/search", json={"query": "alpha", "top_k": 1})

    assert response.status_code == 200
    [hit] = response.json()
    assert (hit["filename"], hit["page"], hit["text"]) == ("a.pdf", 1, "alpha short")
    assert set(hit) == {"chunk_id", "document_id", "filename", "page", "text", "bboxes", "score"}


def test_search_honours_the_mode(client: TestClient) -> None:
    use_fakes(client)
    with Session(get_engine()) as session:
        seed(session, ["gamma material", "zebra stripes"])

    response = client.post("/search", json={"query": "zebra", "mode": "keyword"})

    assert [h["text"] for h in response.json()] == ["zebra stripes"]


def test_search_rejects_invalid_requests(client: TestClient) -> None:
    use_fakes(client)

    for body in (
        {"query": ""},
        {"query": "x" * 1001},
        {"query": "alpha", "top_k": 0},
        {"query": "alpha", "top_k": 21},
        {"query": "alpha", "mode": "magic"},
    ):
        assert client.post("/search", json=body).status_code == 422, body


def test_search_on_an_empty_library_returns_no_hits(client: TestClient) -> None:
    use_fakes(client)

    assert client.post("/search", json={"query": "alpha"}).json() == []

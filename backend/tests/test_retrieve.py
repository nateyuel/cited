from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from cited.db import get_engine
from cited.models import Chunk
from cited.retrieve.fusion import reciprocal_rank_fusion
from cited.retrieve.search import Mode, search
from tests.fakes import ReverseReranker, TopicEmbedder, seed


def run(session: Session, query: str, mode: Mode, top_k: int = 3) -> list[str]:
    hits = search(
        session,
        query,
        embedder=TopicEmbedder(),
        reranker=ReverseReranker(),
        mode=mode,
        top_k=top_k,
    )
    return [h.text for h in hits]


def test_fusion_prefers_ids_ranked_well_by_both_lists() -> None:
    fused = reciprocal_rank_fusion([[1, 2, 3], [3, 1, 4]])

    assert [i for i, _ in fused] == [1, 3, 2, 4]


def test_fusion_of_a_single_list_keeps_its_order() -> None:
    assert [i for i, _ in reciprocal_rank_fusion([[5, 4, 6]])] == [5, 4, 6]


def test_keyword_search_finds_exact_terms_the_embedding_misses(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha topic overview", "section GV.OC-04 lists critical services"])

        assert run(session, "what does GV.OC-04 say", "keyword") == [
            "section GV.OC-04 lists critical services"
        ]


def test_vector_search_finds_passages_by_meaning_without_shared_words(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["beta material", "gamma material"])

        assert run(session, "gamma", "vector", top_k=1) == ["gamma material"]


def test_hybrid_returns_results_from_either_retriever(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha overview", "plain text with zebra", "beta overview"])

        texts = run(session, "alpha zebra", "hybrid")

        assert "alpha overview" in texts
        assert "plain text with zebra" in texts


def test_rerank_reorders_the_fused_candidates(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha short", "alpha a much longer passage about alpha things"])

        assert run(session, "alpha", "hybrid_rerank", top_k=2)[0] == "alpha short"


def test_search_can_be_limited_to_documents(client: TestClient) -> None:
    with Session(get_engine()) as session:
        first = seed(session, ["alpha one"])
        seed(session, ["alpha two"])
        document_id = session.get(Chunk, first[0]).document_id  # type: ignore[union-attr]

        hits = search(
            session,
            "alpha",
            embedder=TopicEmbedder(),
            reranker=ReverseReranker(),
            mode="keyword",
            document_ids=[document_id],
        )

        assert [h.text for h in hits] == ["alpha one"]


def test_an_empty_document_filter_matches_nothing(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha one"])

        for mode in ("vector", "keyword", "hybrid_rerank"):
            hits = search(
                session,
                "alpha",
                embedder=TopicEmbedder(),
                reranker=ReverseReranker(),
                mode=mode,
                document_ids=[],
            )
            assert hits == [], mode


def test_a_query_with_no_searchable_terms_returns_nothing(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha one"])

        assert run(session, "?!", "keyword") == []


def test_ties_are_returned_in_a_stable_order(client: TestClient) -> None:
    with Session(get_engine()) as session:
        ids = seed(session, ["alpha same text"] * 4)

        for mode in ("keyword", "vector"):
            hits = search(
                session,
                "alpha",
                embedder=TopicEmbedder(),
                reranker=ReverseReranker(),
                mode=mode,
            )
            assert [h.chunk_id for h in hits] == ids, mode

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from cited.db import get_engine
from cited.eval.library import library_document_ids
from cited.eval.runner import QuestionResult, run_retrieval, summarize
from cited.eval.testset import LibraryDocument, Question, TestSet
from tests.fakes import ReverseReranker, TopicEmbedder, seed


def make_testset() -> TestSet:
    doc = LibraryDocument(file="doc.pdf", title="Doc", url="", sha256="")
    return TestSet(
        documents=[doc],
        questions=[
            Question(
                id="hit",
                question="alpha",
                answerable=True,
                expected_doc="doc.pdf",
                expected_pages=[1],
                evidence="alpha",
            ),
            Question(
                id="miss",
                question="alpha",
                answerable=True,
                expected_doc="doc.pdf",
                expected_pages=[2],
                evidence="beta",
            ),
            Question(id="none", question="zebra", answerable=False, absent=["zebra"]),
        ],
    )


def test_run_retrieval_ranks_the_expected_page_for_each_question(client: TestClient) -> None:
    with Session(get_engine()) as session:
        seed(session, ["alpha opening page", "beta second page"])
        library = library_document_ids(session, make_testset().documents)
        # A document outside the library that would otherwise outrank the expected page.
        seed(session, ["alpha alpha alpha"], filename="other.pdf")

        results = run_retrieval(
            session,
            make_testset(),
            mode="keyword",
            embedder=TopicEmbedder(),
            reranker=ReverseReranker(),
            document_ids=library,
        )

    by_id = {r.question_id: r for r in results}
    assert by_id["hit"].rank == 1
    assert by_id["hit"].evidence_rank == 1
    assert by_id["miss"].evidence_rank is None
    assert by_id["miss"].rank is None
    assert by_id["none"].rank is None
    assert not by_id["none"].answerable


def test_summarize_scores_only_answerable_questions() -> None:
    results = [
        QuestionResult("a", True, 1, 2.0, 10.0),
        QuestionResult("b", True, 4, 1.0, 20.0),
        QuestionResult("c", True, None, 0.5, 30.0),
        QuestionResult("d", False, None, -3.0, 40.0),
    ]

    summary = summarize(results)

    assert summary["questions"] == 3
    assert summary["hit@1"] == 0.333
    assert summary["hit@5"] == 0.667
    assert summary["mrr"] == 0.417
    assert summary["median_top_score_answerable"] == 1.0
    assert summary["median_top_score_unanswerable"] == -3.0


def test_library_document_ids_reports_documents_that_are_not_ingested(
    client: TestClient,
) -> None:
    with Session(get_engine()) as session, pytest.raises(LookupError, match=r"doc\.pdf"):
        library_document_ids(session, make_testset().documents)


def test_summarize_reports_how_often_the_answer_text_was_retrieved() -> None:
    results = [
        QuestionResult("a", True, 1, 2.0, 10.0, evidence_rank=1),
        QuestionResult("b", True, 1, 1.0, 20.0, evidence_rank=4),
        QuestionResult("c", True, 2, 0.5, 30.0, evidence_rank=None),
        QuestionResult("d", False, None, -3.0, 40.0),
    ]

    summary = summarize(results)

    assert summary["hit@1"] == 0.667
    assert summary["evidence@1"] == 0.333
    assert summary["evidence@5"] == 0.667

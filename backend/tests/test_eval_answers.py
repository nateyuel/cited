import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from cited.answer.llm import LLMError, Message
from cited.db import get_engine
from cited.eval.answers import QuotaExhausted, ask_model, run_answers, score_answer
from cited.eval.library import library_document_ids
from cited.eval.report import REPORT, build_report
from cited.eval.testset import Question
from tests.fakes import ReverseReranker, TopicEmbedder, seed
from tests.test_eval_runner import make_testset

ROOT = Path(__file__).parents[2]


class ScriptedLLM:
    """Each call takes the next step of the script: a reply, or an error to raise."""

    def __init__(self, *script: str | LLMError) -> None:
        self.script = list(script)
        self.calls = 0

    def stream(self, messages: list[Message]) -> Iterator[str]:
        self.calls += 1
        step = self.script.pop(0)
        if isinstance(step, LLMError):
            raise step
        yield step


def busy() -> LLMError:
    return LLMError("rate_limited", "busy")


QUESTION = Question(
    id="q",
    question="What is the rule?",
    answerable=True,
    expected_doc="doc.pdf",
    expected_pages=[2],
    evidence="register at the desk",
)
PASSAGES = [
    {
        "ref": 1,
        "chunk_id": 1,
        "document_id": 1,
        "filename": "doc.pdf",
        "page": 2,
        "score": 3.0,
        "text": "Visitors must register at the desk.",
    },
    {
        "ref": 2,
        "chunk_id": 2,
        "document_id": 1,
        "filename": "doc.pdf",
        "page": 9,
        "score": 1.0,
        "text": "Badges are returned before leaving.",
    },
]


def record(raw: str) -> dict[str, Any]:
    reply = {"raw": raw, "error": None, "seconds": 1.0, "first_token_seconds": 0.5}
    return {"refused_before_model": False, "passages": PASSAGES, "replies": {"a": reply}}


def test_score_counts_what_was_verified_and_where_it_points() -> None:
    raw = (
        'Visitors sign in [c1: "must register at the desk"]. '
        'Badges go back [c2: "Badges are returned before"]. '
        'Parking is free [c1: "parking is always free"].'
    )

    scored = score_answer(QUESTION, record(raw), "a")

    assert scored["outcome"] == "answered"
    assert [s["supported"] for s in scored["statements"]] == [True, True, False]
    assert scored["rejected_citations"] == 1
    on_page = [c["on_expected_page"] for s in scored["statements"] for c in s["citations"]]
    assert on_page == [True, False]


def test_score_tells_the_two_refusals_apart() -> None:
    assert score_answer(QUESTION, record("NOT_IN_DOCUMENTS"), "a")["outcome"] == "refused_by_model"
    unasked = {"refused_before_model": True, "passages": PASSAGES, "replies": {}}
    assert score_answer(QUESTION, unasked, "a") == {"outcome": "refused_low_relevance"}


def test_a_busy_provider_is_tried_again() -> None:
    waits: list[float] = []

    reply = ask_model(ScriptedLLM(busy(), "Yes."), "q", [], sleep=waits.append)

    assert reply["raw"] == "Yes."
    assert waits == [20.0]


def test_a_lasting_rate_limit_stops_the_run_instead_of_scoring_the_model() -> None:
    with pytest.raises(QuotaExhausted):
        ask_model(ScriptedLLM(busy(), busy(), busy(), busy()), "q", [], sleep=lambda _: None)


def test_an_incomplete_reply_is_recorded_as_an_error() -> None:
    reply = ask_model(ScriptedLLM(LLMError("incomplete", "cut off")), "q", [])

    assert reply == {"raw": None, "error": "incomplete"}


def test_a_stopped_run_resumes_without_asking_twice(client: TestClient, tmp_path: Path) -> None:
    testset = make_testset()
    progress = tmp_path / "run.json"
    first = ScriptedLLM("One.", LLMError("unauthorized", "bad key"))
    second = ScriptedLLM("Two.", "Three.")

    with Session(get_engine()) as session:
        seed(session, ["alpha opening page", "beta second page"])
        options: dict[str, Any] = {
            "embedder": TopicEmbedder(),
            "reranker": ReverseReranker(),
            "document_ids": library_document_ids(session, testset.documents),
            "config": {"refusal_threshold": -1000.0},
            "progress": progress,
            "log": lambda _: None,
        }
        with pytest.raises(QuotaExhausted):
            run_answers(session, testset, providers={"a": first}, **options)
        records = run_answers(session, testset, providers={"a": second}, **options)

    assert [r["replies"]["a"]["raw"] for r in records] == ["One.", "Two.", "Three."]
    assert second.calls == 2


def test_the_committed_report_matches_the_saved_runs() -> None:
    """If this fails, run `uv run cited eval report` and commit the result."""
    committed = json.loads((ROOT / REPORT).read_text())

    assert committed == build_report(ROOT / "eval")

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cited.answer import router
from cited.answer.llm import LLMError, Message
from cited.answer.prompt import NOT_IN_DOCUMENTS
from cited.answer.router import get_llm
from cited.config import Settings, get_settings
from cited.ingest.embed import get_embedder
from cited.retrieve.rerank import get_reranker
from tests.fakes import ReverseReranker, TopicEmbedder
from tests.pdfs import make_pdf

SENTENCE = "Risk is the composite measure of an event probability and its consequences."
ANSWER = 'Risk combines probability and impact. [c1: "composite measure of an event probability"]'


class ScriptedLLM:
    def __init__(self, tokens: list[str], error: Exception | None = None) -> None:
        self.tokens, self.error = tokens, error
        self.messages: list[Message] | None = None

    def stream(self, messages: list[Message]) -> Iterator[str]:
        self.messages = messages
        yield from self.tokens
        if self.error:
            raise self.error


def setup(client: TestClient, llm: ScriptedLLM, threshold: float = -1e9) -> None:
    overrides = client.app.dependency_overrides  # type: ignore[attr-defined]
    overrides[get_embedder] = TopicEmbedder
    overrides[get_reranker] = ReverseReranker
    overrides[get_llm] = lambda: llm
    overrides[get_settings] = lambda: Settings(_env_file=None, refusal_threshold=threshold)


def upload(client: TestClient) -> None:
    pdf = make_pdf([[SENTENCE]])
    assert client.post("/documents", files={"file": ("risk.pdf", pdf)}).status_code == 201


def ask(client: TestClient, question: str = "How is risk defined?") -> list[tuple[str, Any]]:
    response = client.post("/ask", json={"question": question})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def names(events: list[tuple[str, Any]]) -> list[str]:
    return [name for name, _ in events]


def test_a_cited_answer_streams_with_a_verified_highlighted_citation(client: TestClient) -> None:
    llm = ScriptedLLM(["Risk combines ", "probability and impact. ", ANSWER.split(". ")[1]])
    setup(client, llm)
    upload(client)

    events = ask(client)

    assert names(events) == ["sources", "token", "token", "token", "answer", "done"]
    [source] = events[0][1]
    assert (source["ref"], source["filename"], source["page"]) == (1, "risk.pdf", 1)
    assert isinstance(source["score"], float)
    [statement] = events[-2][1]["statements"]
    assert statement["supported"]
    [citation] = statement["citations"]
    assert citation["page"] == 1
    assert citation["highlight"]["exact"]
    assert len(citation["highlight"]["rects"][0]) == 4
    assert events[-2][1]["rejected_citations"] == 0


def test_the_model_is_given_the_numbered_passages_and_the_question(client: TestClient) -> None:
    llm = ScriptedLLM([ANSWER])
    setup(client, llm)
    upload(client)

    ask(client, "How is risk defined?")

    assert llm.messages is not None
    system, user = llm.messages
    assert NOT_IN_DOCUMENTS in system["content"]
    assert f"[c1] risk.pdf, p.1:\n{SENTENCE}" in user["content"]
    assert user["content"].endswith("Question: How is risk defined?")


def test_a_fabricated_citation_is_dropped_and_the_sentence_marked_unsupported(
    client: TestClient,
) -> None:
    setup(client, ScriptedLLM(['Risk is zero. [c1: "risk is always exactly zero in practice"]']))
    upload(client)

    answer = ask(client)[-2][1]

    assert answer["statements"][0]["supported"] is False
    assert answer["statements"][0]["citations"] == []
    assert answer["rejected_citations"] == 1


def test_the_model_can_decline_and_the_closest_passages_are_returned(client: TestClient) -> None:
    setup(client, ScriptedLLM([NOT_IN_DOCUMENTS]))
    upload(client)

    events = ask(client, "What is the capital of France?")

    assert names(events) == ["sources", "token", "refusal", "done"]
    refusal = events[2][1]
    assert refusal["reason"] == "not_in_documents"
    assert refusal["closest"][0]["filename"] == "risk.pdf"


def test_a_weak_best_match_is_refused_without_calling_the_model(client: TestClient) -> None:
    llm = ScriptedLLM([ANSWER])
    # The fake reranker scores a passage as minus its length, so this passage scores < -50.
    setup(client, llm, threshold=-50.0)
    upload(client)

    events = ask(client)

    assert names(events) == ["refusal", "done"]
    assert events[0][1]["reason"] == "low_relevance"
    assert llm.messages is None


def test_an_empty_library_is_refused(client: TestClient) -> None:
    llm = ScriptedLLM([ANSWER])
    setup(client, llm)

    events = ask(client)

    assert names(events) == ["refusal", "done"]
    assert events[0][1] == {"reason": "low_relevance", "closest": []}
    assert llm.messages is None


def test_a_provider_failure_becomes_an_error_event(client: TestClient) -> None:
    setup(client, ScriptedLLM([], LLMError("rate_limited", "limit")))
    upload(client)

    events = ask(client)

    assert names(events) == ["sources", "error", "done"]
    assert events[1][1]["code"] == "rate_limited"
    assert "limit" in events[1][1]["message"]


def test_ask_rejects_invalid_requests(client: TestClient) -> None:
    setup(client, ScriptedLLM([]))

    for body in ({"question": ""}, {"question": "x" * 1001}, {"question": "q", "top_k": 13}):
        assert client.post("/ask", json=body).status_code == 422, body


def test_a_missing_provider_tells_the_user_how_to_fix_it(client: TestClient) -> None:
    setup(client, ScriptedLLM([], LLMError("not_configured", "none")))
    upload(client)

    events = ask(client)

    assert events[1][1]["code"] == "not_configured"
    assert ".env" in events[1][1]["message"]


def test_an_unexpected_failure_mid_stream_still_ends_the_stream(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    setup(client, ScriptedLLM(["Risk "], RuntimeError("bug in a provider client")))
    upload(client)

    with caplog.at_level(logging.ERROR, logger="cited.answer.service"):
        events = ask(client)

    assert names(events) == ["sources", "token", "error", "done"]
    assert events[2][1]["code"] == "internal"
    assert "bug in a provider client" not in events[2][1]["message"]
    assert "answering failed" in caplog.text


def test_a_failure_while_locating_highlights_is_reported_in_the_stream(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(document_ids: set[int]) -> dict[int, bytes]:
        raise ConnectionError("database went away")

    monkeypatch.setattr(router, "load_pdfs", broken)
    setup(client, ScriptedLLM([ANSWER]))
    upload(client)

    events = ask(client)

    assert names(events)[-2:] == ["error", "done"]
    assert "answer" not in names(events)

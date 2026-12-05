"""Demo mode: what one visitor may see and do, and what it costs."""

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import sleep
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from cited.answer.llm import Message
from cited.answer.router import get_llm
from cited.config import Settings, get_settings
from cited.db import get_engine
from cited.demo.cleanup import remove_expired
from cited.demo.saved import SUGGESTED, worth_keeping
from cited.eval.library import ingest_library, library_document_ids
from cited.eval.testset import LibraryDocument
from cited.ingest.embed import get_embedder
from cited.ingest.service import ingest_pdf
from cited.models import Document
from cited.retrieve.rerank import get_reranker
from tests.fakes import ReverseReranker, TopicEmbedder
from tests.pdfs import make_pdf

ALICE = {"X-Visitor-Id": "a" * 32}
BOB = {"X-Visitor-Id": "b" * 32}
LIBRARY_TEXT = "Alpha: the framework does not set how much risk to accept."
ANSWER = 'It sets no level. [c1: "does not set how much risk"]'


class CountingLLM:
    def __init__(self, reply: str = ANSWER) -> None:
        self.reply = reply
        self.calls = 0
        self.passages = ""

    def stream(self, messages: list[Message]) -> Iterator[str]:
        self.calls += 1
        self.passages = messages[-1]["content"]
        yield self.reply


def settings(**changes: Any) -> Settings:
    values: dict[str, Any] = {"demo_mode": True, "refusal_threshold": -1e9, **changes}
    return Settings(_env_file=None, **values)


class Demo:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.llm = CountingLLM()
        with get_engine().begin() as connection:
            connection.execute(text("TRUNCATE usage_counters, saved_answers"))
        self.configure()
        overrides = client.app.dependency_overrides  # type: ignore[attr-defined]
        overrides[get_embedder] = TopicEmbedder
        overrides[get_reranker] = ReverseReranker
        overrides[get_llm] = lambda: self.llm
        with Session(get_engine()) as session:
            document = ingest_pdf(
                session,
                TopicEmbedder(),
                "library.pdf",
                make_pdf([[LIBRARY_TEXT]]),
                protected=True,
            )
            self.library_id = document.id

    def configure(self, **changes: Any) -> None:
        overrides = self.client.app.dependency_overrides  # type: ignore[attr-defined]
        overrides[get_settings] = lambda: settings(**changes)

    def upload(
        self, who: dict[str, str], words: str = "Beta private notes.", pages: int = 1
    ) -> Any:
        pdf = make_pdf([[words]] * pages)
        return self.client.post("/documents", files={"file": ("notes.pdf", pdf)}, headers=who)

    def names(self, who: dict[str, str]) -> list[str]:
        return [d["filename"] for d in self.client.get("/documents", headers=who).json()]

    def ask(
        self,
        question: str = "How much risk?",
        who: dict[str, str] = ALICE,
        **body: Any,
    ) -> Any:
        return self.client.post("/ask", json={"question": question, **body}, headers=who)


@pytest.fixture
def demo(client: TestClient) -> Demo:
    return Demo(client)


def events(response: Any) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    found = {}
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        found[name.removeprefix("event: ")] = json.loads(data.removeprefix("data: "))
    return found


def test_an_upload_is_seen_only_by_the_visitor_who_made_it(demo: Demo) -> None:
    uploaded = demo.upload(ALICE).json()

    assert demo.names(ALICE) == ["notes.pdf", "library.pdf"]
    assert demo.names(BOB) == ["library.pdf"]
    assert demo.names({}) == ["library.pdf"]
    for path in ("pdf", "chunks"):
        url = f"/documents/{uploaded['id']}/{path}"
        assert demo.client.get(url, headers=ALICE).status_code == 200
        assert demo.client.get(url, headers=BOB).status_code == 404
    assert demo.client.delete(f"/documents/{uploaded['id']}", headers=BOB).status_code == 404
    assert demo.client.delete(f"/documents/{uploaded['id']}", headers=ALICE).status_code == 204


def test_another_visitors_text_never_reaches_the_model(demo: Demo) -> None:
    secret = demo.upload(ALICE, "Alpha secret salary table.").json()

    demo.ask(who=BOB)
    assert "secret salary" not in demo.llm.passages
    # Naming the document does not get around it.
    refused = events(demo.ask(who=BOB, document_ids=[secret["id"]]))
    assert refused["refusal"]["closest"] == []

    demo.ask(who=ALICE)
    assert "secret salary" in demo.llm.passages


def test_the_library_cannot_be_deleted(demo: Demo) -> None:
    response = demo.client.delete(f"/documents/{demo.library_id}", headers=ALICE)

    assert response.status_code == 403
    listed = demo.client.get("/documents", headers=ALICE).json()[0]
    assert listed["protected"] is True
    assert listed["expires_at"] is None


def test_uploads_are_limited_in_number_pages_and_size(demo: Demo) -> None:
    demo.configure(demo_max_documents=1, demo_max_pages=2, demo_max_upload_mb=1)

    assert demo.upload({}).status_code == 400
    too_long = demo.upload(ALICE, pages=3)
    assert (too_long.status_code, "limit is 2" in too_long.json()["detail"]) == (422, True)
    too_big = demo.client.post(
        "/documents",
        files={"file": ("big.pdf", b"%PDF-" + b"0" * (1024 * 1024))},
        headers=ALICE,
    )
    assert too_big.status_code == 413
    assert demo.upload(ALICE).json()["expires_at"] is not None
    assert demo.upload(ALICE).status_code == 403
    assert demo.upload(BOB).status_code == 201


def test_uploads_per_hour_are_limited(demo: Demo) -> None:
    demo.configure(demo_uploads_per_hour=1)

    assert demo.upload(ALICE).status_code == 201
    # A new visitor id does not help: the limit is per address.
    assert demo.upload(BOB).status_code == 429


@pytest.mark.parametrize(
    ("limit", "message"),
    [("demo_asks_per_minute", "in a minute"), ("demo_asks_per_day", "today's limit")],
)
def test_questions_are_limited_per_address(demo: Demo, limit: str, message: str) -> None:
    demo.configure(**{limit: 2})

    assert [demo.ask().status_code for _ in range(2)] == [200, 200]
    refused = demo.ask(who=BOB)

    assert refused.status_code == 429
    assert message in refused.json()["detail"]
    assert demo.llm.calls == 2


def test_a_forwarded_address_counts_only_behind_a_trusted_proxy(demo: Demo) -> None:
    def ask(forwarded: str) -> int:
        return demo.client.post(
            "/ask", json={"question": "How much?"}, headers={"X-Forwarded-For": forwarded}
        ).status_code

    demo.configure(demo_asks_per_minute=1)
    assert [ask("1.1.1.1"), ask("2.2.2.2")] == [200, 429]

    demo.configure(demo_asks_per_minute=1, trust_proxy=True)
    # The proxy's own entry is last; what a client puts before it is ignored.
    assert [ask("3.3.3.3"), ask("9.9.9.9, 3.3.3.3"), ask("4.4.4.4")] == [200, 429, 200]


def test_the_daily_model_cap_stops_calls_but_not_free_refusals(demo: Demo) -> None:
    demo.configure(demo_answers_per_day=1)

    assert "answer" in events(demo.ask())
    stopped = events(demo.ask())

    assert stopped["error"]["code"] == "limit_reached"
    assert demo.llm.calls == 1
    demo.configure(demo_answers_per_day=1, refusal_threshold=1e9)
    assert "refusal" in events(demo.ask())


def test_a_suggested_question_is_answered_once_then_replayed(demo: Demo) -> None:
    first = events(demo.ask(SUGGESTED[0]))
    demo.configure(demo_asks_per_minute=0, demo_answers_per_day=0)

    second = events(demo.ask(SUGGESTED[0], who=BOB))

    assert demo.llm.calls == 1
    assert second["answer"] == first["answer"]
    assert second["saved"]["seconds"] > 0
    assert "saved" not in first


def test_the_saved_time_includes_the_search(demo: Demo) -> None:
    class SlowReranker(ReverseReranker):
        def score(self, query: str, texts: list[str]) -> list[float]:
            sleep(0.3)
            return super().score(query, texts)

    overrides = demo.client.app.dependency_overrides  # type: ignore[attr-defined]
    overrides[get_reranker] = SlowReranker
    demo.ask(SUGGESTED[0])

    assert events(demo.ask(SUGGESTED[0]))["saved"]["seconds"] >= 0.3


def test_a_visitor_with_uploads_gets_their_own_answer(demo: Demo) -> None:
    demo.ask(SUGGESTED[0])
    demo.upload(ALICE)

    assert "saved" not in events(demo.ask(SUGGESTED[0], who=ALICE))
    assert demo.llm.calls == 2


def test_other_questions_and_weak_answers_are_not_saved(demo: Demo) -> None:
    demo.ask("Something I typed myself?")
    demo.ask("Something I typed myself?")
    demo.llm.reply = "Nothing here is cited."
    demo.ask(SUGGESTED[1])
    demo.ask(SUGGESTED[1])

    assert demo.llm.calls == 4
    assert not worth_keeping(['event: error\ndata: {"code": "x"}\n\n'])


def test_search_is_closed_in_the_demo(demo: Demo) -> None:
    assert demo.client.post("/search", json={"query": "alpha"}).status_code == 403


def test_cleanup_removes_old_uploads_and_keeps_the_library(demo: Demo) -> None:
    old = demo.upload(ALICE).json()["id"]
    new = demo.upload(BOB).json()["id"]
    long_ago = datetime.now(UTC) - timedelta(hours=25)

    with Session(get_engine()) as session:
        session.execute(
            update(Document)
            .where(Document.id.in_([old, demo.library_id]))
            .values(created_at=long_ago)
        )
        session.commit()
        remove_expired(session, settings())
        left = set(session.scalars(select(Document.id)))

    assert left == {demo.library_id, new}


def test_config_tells_the_app_what_the_limits_are(client: TestClient) -> None:
    assert client.get("/config").json() == {
        "demo": False,
        "max_upload_mb": 25,
        "max_pages": None,
        "max_documents": None,
        "upload_ttl_hours": None,
    }


def test_config_reports_the_demo_limits(demo: Demo) -> None:
    config = demo.client.get("/config").json()

    assert config["demo"] is True
    assert (config["max_documents"], config["max_pages"], config["upload_ttl_hours"]) == (3, 30, 24)


def test_an_upload_cannot_pose_as_a_library_document(demo: Demo, tmp_path: Path) -> None:
    demo.upload(ALICE)
    wanted = [LibraryDocument(file="notes.pdf", title="Notes", url="", sha256="")]
    (tmp_path / "notes.pdf").write_bytes(make_pdf([["The real notes."]]))

    with Session(get_engine()) as session:
        with pytest.raises(LookupError):
            library_document_ids(session, wanted)
        ingest_library(session, TopicEmbedder(), wanted, tmp_path)
        [real] = library_document_ids(session, wanted)
        document = session.get(Document, real)
        assert document is not None
        assert (document.owner_id, document.protected) == (None, True)


def test_suggested_questions_match_the_ones_the_app_offers() -> None:
    offered = (Path(__file__).parents[2] / "frontend/src/components/reading-room.tsx").read_text()

    for question in SUGGESTED:
        assert question in offered

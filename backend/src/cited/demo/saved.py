"""Saved answers to the suggested questions.

A visitor clicking a suggestion gets the recorded event stream at once, and no model
quota is spent. Only the demo library's own questions are ever saved: nothing a
visitor typed or uploaded.
"""

import hashlib
import json
from collections.abc import Iterator
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from cited.answer.prompt import SYSTEM_PROMPT
from cited.answer.service import sse
from cited.config import Settings
from cited.db import get_engine
from cited.models import Document, SavedAnswer

# The questions offered on the start page. A test keeps them equal to the frontend's.
SUGGESTED = (
    "Does the framework say how much risk an organization should accept?",
    "What are the four functions of the AI RMF Core?",
    "Which cloud provider does the Cybersecurity Framework recommend?",
)


def cache_key(
    session: Session, settings: Settings, question: str, ids: list[int] | None, top_k: int
) -> str | None:
    """The key this question would be saved under, or None if it must not be.

    Everything that could change the answer is in the key.
    """
    if not settings.demo_mode or question not in SUGGESTED:
        return None
    library = list(
        session.scalars(select(Document.id).where(Document.protected).order_by(Document.id))
    )
    # A visitor's own uploads change what is searched, so their answer is their own.
    if not library or ids != library:
        return None
    parts = [
        question,
        library,
        top_k,
        SYSTEM_PROMPT,
        settings.llm_providers,
        settings.groq_model,
        settings.gemini_model,
        settings.local_model,
        settings.refusal_threshold,
    ]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def replay(session: Session, key: str) -> Iterator[str] | None:
    saved = session.get(SavedAnswer, key)
    if saved is None:
        return None
    # `saved` tells the app to report the original time rather than the replay's.
    return iter([sse("saved", {"seconds": saved.seconds}), saved.events])


def record(events: Iterator[str], key: str, started: float) -> Iterator[str]:
    """Pass the stream through, and keep it if it ended well.

    `started` is the `perf_counter` reading when the question arrived, so the time
    kept includes the search, as the first visitor experienced it.
    """
    seen: list[str] = []
    for event in events:
        seen.append(event)
        yield event
    if worth_keeping(seen):
        # A session of its own: the request's may be closed while the stream runs.
        with Session(get_engine()) as session:
            session.execute(
                insert(SavedAnswer)
                .values(key=key, events="".join(seen), seconds=perf_counter() - started)
                .on_conflict_do_nothing()
            )
            session.commit()


def worth_keeping(events: list[str]) -> bool:
    """A refusal, or an answer whose every sentence was verified. A weak answer is not
    pinned for every later visitor."""
    outcomes = {}
    for event in events:
        name, data = event.split("\n", 1)
        outcomes[name.removeprefix("event: ")] = data.removeprefix("data: ")
    if "refusal" in outcomes:
        return True
    if "answer" not in outcomes:
        return False
    statements = json.loads(outcomes["answer"])["statements"]
    return bool(statements) and all(s["supported"] for s in statements)

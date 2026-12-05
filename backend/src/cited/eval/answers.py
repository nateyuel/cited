"""Answer eval: give every model the same passages for every question.

A run records the passages and each model's raw reply. Scoring is done from that
record (see `score_answer`), so it can be changed without calling a model again.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from cited.answer.citations import Passage, verify_answer
from cited.answer.llm import LLM, LLMError
from cited.answer.prompt import SYSTEM_PROMPT, build_messages
from cited.answer.service import is_low_relevance, is_model_refusal
from cited.eval.testset import Question, TestSet
from cited.ingest.embed import Embedder
from cited.retrieve.rerank import Reranker
from cited.retrieve.search import search

TOP_K = 6
# Seconds to wait before trying again when a provider is busy or rate limits us.
RETRY_WAITS = (20.0, 60.0, 120.0)
RETRIABLE = ("rate_limited", "unavailable")


class QuotaExhausted(RuntimeError):
    """A provider kept refusing. The run stops and can be resumed later."""


def prompt_fingerprint() -> str:
    return hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]


def ask_model(
    llm: LLM,
    question: str,
    passages: list[Passage],
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.perf_counter,
) -> dict[str, Any]:
    """One reply, or the error that stood in its place. Timing covers only that attempt."""
    for wait in (*RETRY_WAITS, None):
        started = clock()
        first_token: float | None = None
        raw = ""
        try:
            for token in llm.stream(build_messages(question, passages)):
                first_token = clock() - started if first_token is None else first_token
                raw += token
        except LLMError as exc:
            if exc.code in RETRIABLE and wait is not None:
                sleep(wait)
                continue
            if exc.code in ("rate_limited", "unauthorized", "not_configured"):
                # Nothing about the model's quality: recording it would skew the results.
                raise QuotaExhausted(str(exc)) from exc
            return {"raw": None, "error": exc.code}
        return {
            "raw": raw,
            "error": None,
            "seconds": round(clock() - started, 3),
            "first_token_seconds": None if first_token is None else round(first_token, 3),
        }
    raise AssertionError("unreachable")


def run_answers(
    session: Session,
    testset: TestSet,
    *,
    providers: dict[str, LLM],
    embedder: Embedder,
    reranker: Reranker,
    document_ids: list[int],
    config: dict[str, Any],
    progress: Path,
    pause: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> list[dict[str, Any]]:
    """Ask every provider every question, saving after each reply so a run can resume."""
    done = _load_progress(progress, config)
    records: list[dict[str, Any]] = []
    for number, question in enumerate(testset.questions, start=1):
        record = done.get(question.id)
        if record is None:
            hits = search(
                session,
                question.question,
                embedder=embedder,
                reranker=reranker,
                mode="hybrid_rerank",
                top_k=TOP_K,
                document_ids=document_ids,
            )
            record = {
                "question_id": question.id,
                "refused_before_model": is_low_relevance(hits, config["refusal_threshold"]),
                "passages": [
                    {
                        "ref": ref,
                        "chunk_id": hit.chunk_id,
                        "document_id": hit.document_id,
                        "filename": hit.filename,
                        "page": hit.page,
                        "text": hit.text,
                        "score": round(hit.score, 2),
                    }
                    for ref, hit in enumerate(hits, start=1)
                ],
                "replies": {},
            }
        records.append(record)
        done[question.id] = record

        waiting = [name for name in providers if name not in record["replies"]]
        if record["refused_before_model"] or not waiting:
            continue
        passages = _passages(record)
        for name in waiting:
            reply = ask_model(providers[name], question.question, passages, sleep=sleep)
            record["replies"][name] = reply
            _save_progress(progress, config, done)
            log(f"{number}/{len(testset.questions)} {question.id} {name}: {reply['error'] or 'ok'}")
        sleep(pause)
    return records


def score_answer(question: Question, record: dict[str, Any], provider: str) -> dict[str, Any]:
    """What the app would have shown for one reply, and how it holds up."""
    if record["refused_before_model"]:
        return {"outcome": "refused_low_relevance"}
    reply = record["replies"][provider]
    if reply["error"]:
        return {"outcome": "error", "error": reply["error"]}
    timing = {"seconds": reply["seconds"], "first_token_seconds": reply["first_token_seconds"]}
    if is_model_refusal(reply["raw"]):
        return {"outcome": "refused_by_model", **timing}

    verified = verify_answer(reply["raw"], _passages(record))
    statements = [
        {
            "text": statement.text,
            "supported": statement.supported,
            "citations": [
                {
                    "ref": citation.passage.ref,
                    "filename": citation.passage.filename,
                    "page": citation.passage.page,
                    "quote": citation.quote,
                    "on_expected_page": citation.passage.filename == question.expected_doc
                    and citation.passage.page in question.expected_pages,
                }
                for citation in statement.citations
            ],
        }
        for statement in verified.statements
    ]
    return {
        "outcome": "answered",
        "statements": statements,
        "rejected_citations": verified.rejected_citations,
        **timing,
    }


def _passages(record: dict[str, Any]) -> list[Passage]:
    return [
        Passage(
            ref=p["ref"],
            chunk_id=p["chunk_id"],
            document_id=p["document_id"],
            filename=p["filename"],
            page=p["page"],
            text=p["text"],
            bboxes=[],
            score=p["score"],
        )
        for p in record["passages"]
    ]


def _load_progress(path: Path, config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Replies from an interrupted run, if it used the same settings."""
    if not path.exists():
        return {}
    saved = json.loads(path.read_text())
    if saved["config"] != config:
        return {}
    return {record["question_id"]: record for record in saved["questions"]}


def _save_progress(path: Path, config: dict[str, Any], done: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps({"config": config, "questions": list(done.values())}))
    partial.replace(path)

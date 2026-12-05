"""Gather the saved runs into the one file the evaluation page is built from.

Every number on that page comes from here, and a test checks that the committed
file still matches the runs, so none of them can be typed in or go stale.
"""

import json
from pathlib import Path
from typing import Any

from cited.eval.answers import score_answer
from cited.eval.metrics import percentile
from cited.eval.testset import Question, load_testset
from cited.retrieve.search import CANDIDATES
from cited.text import normalize

REPORT = Path("frontend/src/data/eval-report.json")
MAIN_MODE = "hybrid_rerank"


def build_report(eval_dir: Path) -> dict[str, Any]:
    testset = load_testset(eval_dir / "testset.json")
    retrieval = _latest(eval_dir / "runs")
    answers = _latest(eval_dir / "answers")
    ranks = {r["question_id"]: r for r in retrieval["questions"][MAIN_MODE]}
    records = {r["question_id"]: r for r in answers["questions"]}

    questions = []
    for question in testset.questions:
        record = records[question.id]
        ranked = ranks[question.id]
        questions.append(
            {
                "id": question.id,
                "question": question.question,
                "answerable": question.answerable,
                "expected_doc": question.expected_doc,
                "expected_pages": question.expected_pages,
                "evidence": question.evidence,
                "rank": ranked["rank"],
                "evidence_rank": ranked["evidence_rank"],
                "passages": [_passage(question, p) for p in record["passages"]],
                "answers": {
                    name: score_answer(question, record, name) for name in answers["providers"]
                },
            }
        )

    config = answers["config"]
    return {
        "retrieval": {
            "run": retrieval["created_at"],
            "config": retrieval["config"],
            "modes": retrieval["modes"],
        },
        "chunk_sizes": _chunk_sizes(eval_dir / "experiments" / "chunk-size"),
        "answers": {
            "run": answers["created_at"],
            "models": [
                {"provider": name, "model": provider["model"], **_summarize(questions, name)}
                for name, provider in answers["providers"].items()
            ],
        },
        "pipeline": {
            "documents": config["documents"],
            "pages": config["pages"],
            "chunks": config["chunks"],
            "chunk_max_words": config["chunk_max_words"],
            "candidates": CANDIDATES,
            "rerank_depth": config["rerank_depth"],
            "top_k": config["top_k"],
            "refusal_threshold": config["refusal_threshold"],
        },
        "questions": questions,
    }


def render(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


def _latest(folder: Path) -> dict[str, Any]:
    runs = sorted(folder.glob("*.json"))
    if not runs:
        raise FileNotFoundError(f"no saved run in {folder}")
    latest: dict[str, Any] = json.loads(runs[-1].read_text())
    return latest


def _chunk_sizes(folder: Path) -> list[dict[str, Any]]:
    rows = []
    for path in folder.glob("*.json"):
        run = json.loads(path.read_text())
        rows.append(
            {
                "words": run["config"]["chunk_max_words"],
                "chunks": run["config"]["chunks"],
                "run": run["created_at"],
                "modes": run["modes"],
            }
        )
    return sorted(rows, key=lambda row: row["words"])


def _passage(question: Question, passage: dict[str, Any]) -> dict[str, Any]:
    from_expected = passage["filename"] == question.expected_doc
    return {
        **{key: passage[key] for key in ("ref", "filename", "page", "text", "score")},
        "has_evidence": from_expected
        and normalize(question.evidence or "") in normalize(passage["text"]),
    }


def _summarize(questions: list[dict[str, Any]], provider: str) -> dict[str, Any]:
    """Counts rather than percentages, so every rate can show what it is out of."""
    scored = [(q["answerable"], q["answers"][provider]) for q in questions]
    answerable = [a for is_answerable, a in scored if is_answerable]
    unanswerable = [a for is_answerable, a in scored if not is_answerable]
    answered = [a for a in answerable if a["outcome"] == "answered"]
    statements = [s for a in answered for s in a["statements"]]
    citations = [c for s in statements for c in s["citations"]]
    seconds = [a["seconds"] for _, a in scored if "seconds" in a]

    def count(group: list[dict[str, Any]], outcome: str) -> int:
        return sum(1 for a in group if a["outcome"] == outcome)

    return {
        "answerable": {
            "questions": len(answerable),
            "answered": len(answered),
            "refused": count(answerable, "refused_low_relevance")
            + count(answerable, "refused_by_model"),
            "errors": count(answerable, "error"),
            # Answers with at least one verified quote from a page the test set expects.
            "cited_expected_page": sum(
                1
                for a in answered
                if any(c["on_expected_page"] for s in a["statements"] for c in s["citations"])
            ),
        },
        "unanswerable": {
            "questions": len(unanswerable),
            "refused_before_model": count(unanswerable, "refused_low_relevance"),
            "refused_by_model": count(unanswerable, "refused_by_model"),
            "answered": count(unanswerable, "answered"),
            "errors": count(unanswerable, "error"),
        },
        "sentences": len(statements),
        "verified_sentences": sum(1 for s in statements if s["supported"]),
        "citations_verified": len(citations),
        "citations_rejected": sum(a["rejected_citations"] for a in answered),
        "citations_on_expected_page": sum(1 for c in citations if c["on_expected_page"]),
        "model_calls": len(seconds),
        "seconds_p50": round(percentile(seconds, 50), 2),
        "seconds_p95": round(percentile(seconds, 95), 2),
    }

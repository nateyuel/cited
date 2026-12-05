"""Command line: `cited eval fetch | ingest | check | run`."""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from cited.config import get_settings
from cited.db import get_engine
from cited.eval.library import fetch_library, ingest_library, library_document_ids
from cited.eval.runner import KS, MODES, per_question, run_retrieval, summarize
from cited.eval.testset import check_testset, load_testset
from cited.ingest.embed import get_embedder
from cited.models import Chunk
from cited.retrieve.rerank import get_reranker
from cited.retrieve.search import RERANK_DEPTH


def find_eval_dir() -> Path:
    """The nearest `eval/` directory holding a test set, looking from here upwards."""
    here = Path.cwd().resolve()
    for folder in (here, *here.parents):
        if (folder / "eval" / "testset.json").exists():
            return folder / "eval"
    raise SystemExit("eval/testset.json not found; run this from inside the repository")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="cited")
    commands = parser.add_subparsers(dest="group", required=True)
    eval_parser = commands.add_parser("eval", help="retrieval evaluation")
    steps = eval_parser.add_subparsers(dest="step", required=True)
    steps.add_parser("fetch", help="download the library PDFs")
    steps.add_parser("ingest", help="load the library into the database")
    steps.add_parser("check", help="verify the test set against the PDFs")
    run = steps.add_parser("run", help="measure retrieval quality")
    run.add_argument("--modes", default=",".join(MODES), help="comma-separated retrieval modes")
    run.add_argument("--rerank-depth", type=int, default=RERANK_DEPTH, help="candidates to rerank")
    run.add_argument("--save", action="store_true", help="record the run under eval/runs/")

    args = parser.parse_args(argv)
    eval_dir = find_eval_dir()
    testset = load_testset(eval_dir / "testset.json")
    library = eval_dir / "library"

    if args.step == "fetch":
        print("\n".join(fetch_library(testset.documents, library)))
    elif args.step == "ingest":
        with Session(get_engine()) as session:
            print("\n".join(ingest_library(session, get_embedder(), testset.documents, library)))
    elif args.step == "check":
        problems = check_testset(testset, library)
        print("\n".join(problems) if problems else f"{len(testset.questions)} questions OK")
        sys.exit(1 if problems else 0)
    else:
        requested = args.modes.split(",")
        unknown = [m for m in requested if m not in MODES]
        if unknown:
            parser.error(f"unknown mode(s) {unknown}; choose from {list(MODES)}")
        modes = [m for m in MODES if m in requested]
        summaries: dict[str, dict[str, object]] = {}
        details: dict[str, list[dict[str, object]]] = {}
        with Session(get_engine()) as session:
            try:
                document_ids = library_document_ids(session, testset.documents)
                chunk_count = session.scalar(
                    select(func.count())
                    .select_from(Chunk)
                    .where(Chunk.document_id.in_(document_ids))
                )
            except LookupError as exc:
                raise SystemExit(str(exc)) from exc
            embedder, reranker = get_embedder(), get_reranker()
            for mode in modes:
                # The first pass loads models and warms caches, so only the second is timed.
                options = {
                    "mode": mode,
                    "embedder": embedder,
                    "reranker": reranker,
                    "document_ids": document_ids,
                    "rerank_depth": args.rerank_depth,
                }
                run_retrieval(session, testset, **options)
                results = run_retrieval(session, testset, **options)
                summaries[mode] = summarize(results)
                details[mode] = per_question(results)
        print(format_table(summaries))
        if args.save:
            runs = eval_dir / "runs"
            runs.mkdir(exist_ok=True)
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            record = {
                "created_at": stamp,
                "config": {
                    "chunk_max_words": get_settings().chunk_max_words,
                    "rerank_depth": args.rerank_depth,
                    "chunks": chunk_count,
                },
                "modes": summaries,
                "questions": details,
            }
            (runs / f"{stamp}.json").write_text(json.dumps(record, indent=2) + "\n")
            print(f"saved eval/runs/{stamp}.json")


def format_table(summaries: dict[str, dict[str, object]]) -> str:
    columns = [f"hit@{k}" for k in KS] + ["mrr"] + [f"evidence@{k}" for k in KS]
    columns += ["latency_p50_ms"]
    header = f"{'mode':<15}" + "".join(f"{c:>12}" for c in columns)
    rows = [
        f"{mode:<15}" + "".join(f"{summary[c]!s:>12}" for c in columns)
        for mode, summary in summaries.items()
    ]
    return "\n".join([header, *rows])

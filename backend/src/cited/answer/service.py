"""Answer a question from retrieved passages and stream it as server-sent events.

Events, in order: `sources` then `token`s then `answer`; or `refusal` instead of the
last two; or `error`. Every stream ends with `done`.
"""

import json
import logging
from collections.abc import Callable, Iterator
from typing import Any

from cited.answer.citations import Passage, VerifiedAnswer, verify_answer
from cited.answer.highlight import HighlightLocator
from cited.answer.llm import LLM, LLMError
from cited.answer.prompt import NOT_IN_DOCUMENTS, build_messages
from cited.retrieve.search import Hit

PdfLoader = Callable[[set[int]], dict[int, bytes]]

logger = logging.getLogger(__name__)

_ERROR_MESSAGES = {
    "rate_limited": "The language model's usage limit has been reached. Try again later.",
    "unauthorized": "The language model rejected its API key.",
    "unavailable": "The language model is not available right now.",
    "incomplete": "The language model stopped before finishing its answer.",
    "not_configured": "No language model is configured. Add an API key to backend/.env.",
    "internal": "Something went wrong while answering. Please try again.",
    "limit_reached": "The demo has reached its daily limit. It resets at midnight UTC.",
}


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def is_low_relevance(hits: list[Hit], refusal_threshold: float) -> bool:
    """The cheapest refusal: even the best passage looks unrelated to the question."""
    return not hits or hits[0].score < refusal_threshold


def is_model_refusal(raw: str) -> bool:
    return raw.strip().startswith(NOT_IN_DOCUMENTS)


def stream_answer(
    question: str,
    hits: list[Hit],
    *,
    llm: LLM,
    refusal_threshold: float,
    load_pdfs: PdfLoader,
    allow_model: Callable[[], bool] = lambda: True,
) -> Iterator[str]:
    """Stream the events for one question. The stream always ends with `done`.

    `allow_model` is asked just before a model would be called.
    """
    try:
        yield from _stream(question, hits, llm, refusal_threshold, load_pdfs, allow_model)
    except Exception:
        # The response has already started, so an unexpected failure cannot become an
        # HTTP 500. Report it in the stream instead of cutting the connection.
        logger.exception("answering failed")
        yield sse("error", {"code": "internal", "message": _ERROR_MESSAGES["internal"]})
        yield sse("done", {})


def _stream(
    question: str,
    hits: list[Hit],
    llm: LLM,
    refusal_threshold: float,
    load_pdfs: PdfLoader,
    allow_model: Callable[[], bool],
) -> Iterator[str]:
    passages = [Passage.from_hit(i, hit) for i, hit in enumerate(hits, start=1)]

    if is_low_relevance(hits, refusal_threshold):
        yield sse("refusal", _refusal("low_relevance", passages))
        yield sse("done", {})
        return

    if not allow_model():
        yield sse("error", {"code": "limit_reached", "message": _ERROR_MESSAGES["limit_reached"]})
        yield sse("done", {})
        return

    yield sse("sources", [_source(p) for p in passages])
    raw = ""
    try:
        for token in llm.stream(build_messages(question, passages)):
            raw += token
            yield sse("token", {"text": token})
    except LLMError as exc:
        yield sse("error", {"code": exc.code, "message": _ERROR_MESSAGES[exc.code]})
        yield sse("done", {})
        return

    if is_model_refusal(raw):
        yield sse("refusal", _refusal("not_in_documents", passages))
    else:
        yield sse("answer", _answer(verify_answer(raw, passages), load_pdfs))
    yield sse("done", {})


def _source(passage: Passage) -> dict[str, Any]:
    return {
        "ref": passage.ref,
        "chunk_id": passage.chunk_id,
        "document_id": passage.document_id,
        "filename": passage.filename,
        "page": passage.page,
        "text": passage.text,
        "score": round(passage.score, 2),
    }


def _refusal(reason: str, passages: list[Passage]) -> dict[str, Any]:
    return {"reason": reason, "closest": [_source(p) for p in passages]}


def _answer(verified: VerifiedAnswer, load_pdfs: PdfLoader) -> dict[str, Any]:
    cited_documents = {c.passage.document_id for s in verified.statements for c in s.citations}
    with HighlightLocator(load_pdfs(cited_documents) if cited_documents else {}) as locator:
        statements = []
        for statement in verified.statements:
            citations = []
            for citation in statement.citations:
                highlight = locator.locate(citation)
                citations.append(
                    {
                        "ref": citation.passage.ref,
                        "chunk_id": citation.passage.chunk_id,
                        "document_id": citation.passage.document_id,
                        "filename": citation.passage.filename,
                        "page": citation.passage.page,
                        "quote": citation.quote,
                        "highlight": None
                        if highlight is None
                        else {
                            "rects": highlight.rects,
                            "page_width": highlight.page_width,
                            "page_height": highlight.page_height,
                            "exact": highlight.exact,
                        },
                    }
                )
            statements.append(
                {"text": statement.text, "supported": statement.supported, "citations": citations}
            )
    return {"statements": statements, "rejected_citations": verified.rejected_citations}

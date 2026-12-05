"""The /ask endpoint: retrieve, answer from the passages, stream the result."""

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from cited.answer.llm import LLM, build_llm
from cited.answer.service import stream_answer
from cited.config import Settings, get_settings
from cited.db import get_engine, get_session
from cited.ingest.embed import Embedder, get_embedder
from cited.models import Document
from cited.retrieve.rerank import Reranker, get_reranker
from cited.retrieve.search import search

router = APIRouter(tags=["answer"])


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=12)
    document_ids: list[int] | None = None


@lru_cache
def get_llm() -> LLM:
    return build_llm(get_settings())


def load_pdfs(document_ids: set[int]) -> dict[int, bytes]:
    # A session of its own: the request's session may be closed while the stream runs.
    with Session(get_engine()) as session:
        rows = session.execute(
            select(Document.id, Document.pdf).where(Document.id.in_(document_ids))
        )
        return {document_id: pdf for document_id, pdf in rows}


@router.post("/ask")
def ask(
    body: AskRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    reranker: Annotated[Reranker, Depends(get_reranker)],
    llm: Annotated[LLM, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> StreamingResponse:
    hits = search(
        session,
        body.question,
        embedder=embedder,
        reranker=reranker,
        mode="hybrid_rerank",
        top_k=body.top_k,
        document_ids=body.document_ids,
    )
    events = stream_answer(
        body.question,
        hits,
        llm=llm,
        refusal_threshold=settings.refusal_threshold,
        load_pdfs=load_pdfs,
    )
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

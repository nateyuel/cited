"""Search endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from cited.config import Settings, get_settings
from cited.db import get_session
from cited.ingest.embed import Embedder, get_embedder
from cited.retrieve.rerank import Reranker, get_reranker
from cited.retrieve.search import Mode, search

router = APIRouter(tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=8, ge=1, le=20)
    mode: Mode = "hybrid_rerank"
    document_ids: list[int] | None = None


class HitOut(BaseModel):
    chunk_id: int
    document_id: int
    filename: str
    page: int
    text: str
    bboxes: list[list[float]]
    score: float


@router.post("/search")
def search_chunks(
    body: SearchRequest,
    session: Annotated[Session, Depends(get_session)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    reranker: Annotated[Reranker, Depends(get_reranker)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[HitOut]:
    # A debugging endpoint the app does not use. It would let anyone read every upload
    # and spend the server's time, so a public demo does not offer it.
    if settings.demo_mode:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "search is not available in the demo")
    hits = search(
        session,
        body.query,
        embedder=embedder,
        reranker=reranker,
        mode=body.mode,
        top_k=body.top_k,
        document_ids=body.document_ids,
    )
    return [HitOut(**vars(hit)) for hit in hits]

"""FastAPI application."""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cited.answer.router import router as answer_router
from cited.config import Settings, get_settings
from cited.db import database_ready
from cited.demo.cleanup import cleanup_forever
from cited.documents import MAX_UPLOAD_BYTES
from cited.documents import router as documents_router
from cited.ingest.embed import get_embedder
from cited.retrieve.rerank import get_reranker
from cited.retrieve.router import router as search_router


class Health(BaseModel):
    status: str
    database: str


class PublicConfig(BaseModel):
    """What the web app needs to know about how this server is set up."""

    demo: bool
    max_upload_mb: int
    max_pages: int | None = None
    max_documents: int | None = None
    upload_ttl_hours: int | None = None


def warm_models() -> None:
    """Load both models now, so the first visitor does not wait for them."""
    get_embedder().embed_query("warm up")
    get_reranker().score("warm up", ["warm up"])


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if not settings.demo_mode:
        yield
        return
    # The server does not accept requests until this returns, so the health check
    # cannot pass while the models are still loading.
    await asyncio.to_thread(warm_models)
    cleanup = asyncio.create_task(cleanup_forever(settings))
    try:
        yield
    finally:
        cleanup.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup


def create_app() -> FastAPI:
    app = FastAPI(title="Cited API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(documents_router)
    app.include_router(search_router)
    app.include_router(answer_router)

    @app.get("/config")
    def public_config(settings: Annotated[Settings, Depends(get_settings)]) -> PublicConfig:
        if not settings.demo_mode:
            return PublicConfig(demo=False, max_upload_mb=MAX_UPLOAD_BYTES // (1024 * 1024))
        return PublicConfig(
            demo=True,
            max_upload_mb=settings.demo_max_upload_mb,
            max_pages=settings.demo_max_pages,
            max_documents=settings.demo_max_documents,
            upload_ttl_hours=settings.demo_upload_ttl_hours,
        )

    # Uptime monitors often ask with HEAD, which a GET route alone refuses with 405.
    @app.api_route("/health", methods=["GET", "HEAD"])
    def health(response: Response) -> Health:
        if database_ready():
            return Health(status="ok", database="ok")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status="degraded", database="unavailable")

    return app


app = create_app()

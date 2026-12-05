"""FastAPI application."""

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cited.answer.router import router as answer_router
from cited.config import get_settings
from cited.db import database_ready
from cited.documents import router as documents_router
from cited.retrieve.router import router as search_router


class Health(BaseModel):
    status: str
    database: str


def create_app() -> FastAPI:
    app = FastAPI(title="Cited API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(documents_router)
    app.include_router(search_router)
    app.include_router(answer_router)

    @app.get("/health")
    def health(response: Response) -> Health:
        if database_ready():
            return Health(status="ok", database="ok")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status="degraded", database="unavailable")

    return app


app = create_app()

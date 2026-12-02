"""Tests run against their own database, `<DATABASE_URL name>_test`, never the dev data."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from cited.app import create_app
from cited.config import get_settings
from cited.db import get_engine
from cited.ingest.embed import EMBEDDING_DIM, get_embedder

_dev_url = make_url(get_settings().database_url)
_test_url = _dev_url.set(database=f"{_dev_url.database}_test")
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)
get_settings.cache_clear()
get_engine.cache_clear()


class FakeEmbedder:
    """Deterministic vectors so tests don't load a model."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(t) % 7)] * EMBEDDING_DIM for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self.embed([query])[0]


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    admin = create_engine(_dev_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": _test_url.database},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{_test_url.database}"'))
    admin.dispose()
    command.upgrade(Config(str(Path(__file__).parents[1] / "alembic.ini")), "head")


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_embedder] = FakeEmbedder
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE documents, chunks RESTART IDENTITY CASCADE"))
    yield TestClient(app)

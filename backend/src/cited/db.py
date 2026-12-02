"""Database engine and connection check."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text

from cited.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def database_ready() -> bool:
    """Whether the database answers and has the pgvector extension installed."""
    try:
        with get_engine().connect() as conn:
            installed = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
    except Exception:
        return False
    return installed == 1

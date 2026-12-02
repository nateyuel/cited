"""Settings read from the environment (and a local .env file in development)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from cited.ingest.chunk import MAX_WORDS


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://cited:cited@localhost:5432/cited"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Upper bound on words per chunk. Chunks never cross a page, so pages shorter than
    # this are a single chunk.
    chunk_max_words: int = MAX_WORDS


@lru_cache
def get_settings() -> Settings:
    return Settings()

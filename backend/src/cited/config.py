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

    # Answering. Providers are tried in order until one accepts the request, so a rate
    # limit on the first falls back to the next. Names: groq, gemini, local.
    llm_providers: str = "groq,gemini"
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    local_base_url: str = "http://localhost:1234/v1"
    local_model: str | None = None
    # Answer only if the best reranker score reaches this. Chosen on the 45 eval
    # questions (the best single threshold classified 41 of them correctly), so it is an
    # in-sample value and should be re-tuned when the library or reranker changes.
    refusal_threshold: float = -1.0


@lru_cache
def get_settings() -> Settings:
    return Settings()

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.22 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy FASTEMBED_CACHE_PATH=/opt/fastembed

WORKDIR /app

# The server runs as this user, not as root.
RUN useradd --create-home --uid 10001 cited \
    && install -d -o cited "$FASTEMBED_CACHE_PATH"

# Install dependencies first so code changes don't invalidate this layer.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# Bake the models into the image so requests never wait on a download.
USER cited
RUN /app/.venv/bin/python -c "\
from fastembed import TextEmbedding; \
from fastembed.rerank.cross_encoder import TextCrossEncoder; \
TextEmbedding('BAAI/bge-small-en-v1.5'); \
TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2')"

USER root
COPY . .
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"
# Where the server mounts the test set and keeps the demo library's PDFs.
RUN install -d -o cited /eval /eval/library

USER cited
EXPOSE 8000
# exec hands the process to uvicorn, so a stop request reaches it.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn cited.app:app --host 0.0.0.0 --port 8000"]

# Cited

Ask your documents questions and get answers where every sentence cites the exact page it came from, with the passage highlighted. When the documents don't support an answer, Cited says so instead of guessing.

> Work in progress. Done: PDF ingestion (page-aware chunks with bounding boxes, local embeddings). Planned: hybrid retrieval, server-verified citations that work with any LLM (free models by default), a PDF viewer with highlights, and an evaluation dashboard.

## Run locally

Requirements: Docker with Compose.

```bash
docker compose up --build
```

- App: http://localhost:3000
- API health: http://localhost:8000/health
- API docs: http://localhost:8000/docs

Upload a PDF to try ingestion:

```bash
curl -F file=@paper.pdf http://localhost:8000/documents
curl http://localhost:8000/documents/1/chunks
```

## Develop

Backend (Python 3.12, [uv](https://docs.astral.sh/uv/)):

```bash
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn cited.app:app --reload
uv run pytest
```

Frontend (Node 24):

```bash
cd frontend
npm install
npm run dev
```

## Stack

FastAPI · PostgreSQL + pgvector · Next.js · Docker Compose · GitHub Actions

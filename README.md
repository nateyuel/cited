# Cited

Ask your documents questions and get answers where every sentence cites the exact page it came from, with the passage highlighted. When the documents don't support an answer, Cited says so instead of guessing.

> Work in progress. Done: PDF ingestion and hybrid retrieval with a measured eval. Planned: server-verified citations that work with any LLM (free models by default), a PDF viewer with highlights, and an evaluation dashboard.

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
curl -X POST http://localhost:8000/search -H 'Content-Type: application/json' \
  -d '{"query": "How does the framework define risk?", "top_k": 3}'
```

`/search` takes a `mode`: `vector`, `keyword`, `hybrid` or `hybrid_rerank` (the default).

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

## Retrieval eval

`eval/testset.json` holds 45 questions over two public NIST documents (AI RMF 1.0 and CSF 2.0): 36 with the PDF pages that answer them, and 9 the documents cannot answer. Every expected page is checked against the PDFs, so the test set cannot drift from its sources.

```bash
cd backend
uv run cited eval fetch    # download the PDFs and verify checksums
uv run cited eval ingest   # load them into the database
uv run cited eval check    # verify the test set against the PDFs
uv run cited eval run --save
```

A question counts as a hit when one of the top-k chunks is on an expected page of the expected document. Results on the 36 answerable questions (CPU only, 4 cores):

| Mode | hit@1 | hit@3 | hit@5 | hit@10 | MRR | p50 latency |
|---|---|---|---|---|---|---|
| vector | 0.639 | 0.806 | 0.889 | 0.944 | 0.737 | 18 ms |
| keyword | 0.500 | 0.778 | 0.806 | 0.889 | 0.652 | 7 ms |
| hybrid (vector + keyword, rank fusion) | 0.611 | 0.861 | 0.861 | 0.889 | 0.726 | 19 ms |
| hybrid + rerank (20 candidates) | 0.722 | 0.861 | 0.889 | 0.972 | 0.801 | 2.7 s |

What the numbers say:

- With 36 questions, one question is about 0.03, so gaps smaller than about three questions are noise.
- Keyword and vector search are strong on different questions. On the 13 questions that name an identifier such as `GV.OC-04`, keyword search finds the right page in the top 5 every time (vector: 12 of 13) and is the only mode that ranks `ID.IM-01` highly. On the other 23 questions keyword search is clearly worse (16 against 20).
- Plain reciprocal rank fusion did not capture that. A page that only one retriever ranks highly gets outvoted: `ID.IM-01` is second for keyword search but falls out of the hybrid top 10. Overall, hybrid is within noise of vector search.
- The cross-encoder is the one clear gain (MRR 0.74 to 0.80, hit@10 0.94 to 0.97) and it only pays off with a deep pool: reranking 5 or 10 candidates is no better than vector search, and cost grows linearly (about 140 ms per candidate on CPU).
- The reranker score separates the two question types. The median top score is 2.49 for answerable questions and -1.24 for unanswerable ones, which is the signal for refusing to answer.

Recorded runs are in `eval/runs/`.

## Stack

FastAPI · PostgreSQL + pgvector · Next.js · Docker Compose · GitHub Actions

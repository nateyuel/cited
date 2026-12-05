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

Each answerable question is scored two ways. **hit@k**: one of the top-k chunks is on an expected page of the expected document. **evidence@k**: one of the top-k chunks contains the sentence that answers the question. The second is stricter, because the right page can be retrieved through a chunk that does not hold the answer, and then the model never sees it.

Results on the 36 answerable questions with the current settings (120-word chunks, 20 candidates reranked, CPU only, 4 cores):

| Mode | hit@1 | hit@5 | MRR | evidence@1 | evidence@3 | evidence@5 | p50 latency |
|---|---|---|---|---|---|---|---|
| vector | 0.694 | 0.972 | 0.789 | 0.639 | 0.778 | 0.917 | 17 ms |
| keyword | 0.500 | 0.778 | 0.607 | 0.444 | 0.639 | 0.778 | 6 ms |
| hybrid (vector + keyword, rank fusion) | 0.528 | 0.944 | 0.718 | 0.500 | 0.833 | 0.917 | 31 ms |
| hybrid + rerank | 0.694 | 1.000 | 0.824 | 0.639 | 0.917 | 0.944 | 2.2 s |

Retrieval is deterministic: ties in either ranking are broken by chunk id, so the same library gives the same numbers on every run. Each recorded run stores the settings it used.

What the experiments showed (with 36 questions, one question is about 0.03, so gaps under about three questions are noise):

- **Chunk size mattered most.** Re-ingesting the library at four sizes gave these results for hybrid + rerank:

  | Words per chunk | hit@5 | MRR | evidence@1 | evidence@3 | evidence@5 | evidence@10 |
  |---|---|---|---|---|---|---|
  | 120 | 1.000 | 0.824 | 0.639 | 0.917 | 0.944 | 1.000 |
  | 180 | 0.944 | 0.819 | 0.583 | 0.861 | 0.889 | 0.972 |
  | 280 | 0.917 | 0.743 | 0.500 | 0.806 | 0.944 | 0.972 |
  | 400 | 0.889 | 0.695 | 0.472 | 0.889 | 0.889 | 0.944 |

  Large chunks bury a specific item among unrelated ones: on the CSF's list pages, one 273-word chunk held 28 subcategories. The default was 180 words while only page hits were measured, because they could not show whether smaller chunks kept enough of the answer. evidence@k can, and on it 120 does at least as well as 180 at every cutoff while sending the model less text. For vector search alone the gap in evidence@5 is four questions (0.917 against 0.806). Set the size with `CHUNK_MAX_WORDS`; the library must be re-ingested after changing it.
- **Removing page headers and footers did not help retrieval.** It drops 85 blocks from the AI RMF (43 running titles, 42 page numbers) and 57 from the CSF. With it turned off, hybrid + rerank put the answer first more often (evidence@1 0.750 against 0.639, four questions), while vector search was slightly worse (MRR 0.774 against 0.789). It stays on because page numbers and running titles do not belong in chunks that will be quoted and cited, and that is a real cost at rank 1.
- **Plain rank fusion does not clearly beat vector search.** Hybrid has a lower MRR (0.718 against 0.789) and the same evidence@5.
- **Reranking helps, at a price.** Against vector search alone it raises evidence@3 from 0.778 to 0.917 (five questions) and costs about 2 seconds, roughly 110 ms per candidate on this CPU. Reranking 30 candidates scored the same as 20; 5 or 10 candidates scored within two questions of 20 on every metric up to rank 5, so a smaller depth is the first thing to try if latency matters.
- **The reranker score only partly separates answerable from unanswerable questions.** The median top score is 4.85 for answerable questions and -2.16 for unanswerable ones, but the groups overlap: the best single threshold (about -1) classifies 41 of the 45 questions correctly, and that is measured on the same questions it was chosen on. It lets through three near-miss questions, such as which cloud provider the CSF recommends, and wrongly refuses one answerable question. A score threshold alone is not enough, so refusal also has to be enforced in the answer prompt.

These settings were chosen on the same questions the results are reported on, so treat the numbers as optimistic for new documents.

Recorded runs are in `eval/runs/`.

## Stack

FastAPI · PostgreSQL + pgvector · Next.js · Docker Compose · GitHub Actions

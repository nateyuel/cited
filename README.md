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

A question counts as a hit when one of the top-k chunks is on an expected page of the expected document. Results on the 36 answerable questions with the current settings (180-word chunks, 20 candidates reranked, CPU only, 4 cores):

| Mode | hit@1 | hit@3 | hit@5 | hit@10 | MRR | p50 latency |
|---|---|---|---|---|---|---|
| vector | 0.639 | 0.806 | 0.889 | 0.917 | 0.728 | 18 ms |
| keyword | 0.556 | 0.639 | 0.750 | 0.861 | 0.638 | 8 ms |
| hybrid (vector + keyword, rank fusion) | 0.472 | 0.861 | 0.861 | 0.889 | 0.661 | 26 ms |
| hybrid + rerank | 0.722 | 0.917 | 0.944 | 0.972 | 0.819 | 2.9 s |

Retrieval is deterministic: ties in either ranking are broken by chunk id, so the same library gives the same numbers on every run. Each recorded run stores the settings it used.

What the experiments showed (with 36 questions, one question is about 0.03, so gaps under about three questions are noise):

- **Chunk size mattered most.** Re-ingesting the library at four sizes gave these results for hybrid + rerank:

  | Words per chunk | hit@3 | hit@5 | MRR |
  |---|---|---|---|
  | 120 | 0.944 | 1.000 | 0.824 |
  | 180 | 0.917 | 0.944 | 0.819 |
  | 280 | 0.861 | 0.917 | 0.743 |
  | 400 | 0.861 | 0.889 | 0.695 |

  Large chunks bury a specific item among unrelated ones: on the CSF's list pages, one 273-word chunk held 28 subcategories. 120 words scored slightly higher than 180, within noise for the reranked results but clearly for vector search alone (MRR 0.789 against 0.728). The default stays at 180 for now because retrieval metrics cannot show whether a chunk gives the answering model enough context; it will be revisited once answer quality is measured. Set it with `CHUNK_MAX_WORDS`; the library must be re-ingested after changing it.
- **Removing page headers and footers was neutral on retrieval.** It drops 85 blocks from the AI RMF (43 running titles, 42 page numbers) and 57 from the CSF. At 180-word chunks, turning it off changed every metric by two questions or fewer, in both directions (hybrid + rerank MRR 0.815 without it, 0.819 with it). It stays because page numbers and running titles do not belong in chunks that will be quoted and cited.
- **Plain rank fusion does not beat vector search.** Hybrid scores below vector alone at these chunk sizes (MRR 0.661 against 0.728). One known miss: `ID.IM-01` ranks first for keyword search, but the cross-encoder places it outside the top 10.
- **Reranking is the one clear gain, and only with enough candidates.** Reranking 5 or 10 candidates scored about the same as vector search alone (MRR 0.759 against 0.728, hit@5 0.861 against 0.889); 20 candidates gives 0.819. The cross-encoder costs about 100 to 150 ms per candidate on this CPU.
- **The reranker score only partly separates answerable from unanswerable questions.** The median top score is 4.24 for answerable questions and -2.16 for unanswerable ones, but the groups overlap: the best single threshold (about -1) classifies 40 of the 45 questions correctly, and that is measured on the same questions it was chosen on. The misses are near-miss questions such as which cloud provider the CSF recommends. A score threshold alone is not enough, so refusal also has to be enforced in the answer prompt.

Recorded runs are in `eval/runs/`.

## Stack

FastAPI · PostgreSQL + pgvector · Next.js · Docker Compose · GitHub Actions

# Cited

Ask your documents questions and get answers where every sentence cites the exact page it came from, with the passage highlighted. When the documents don't support an answer, Cited says so instead of guessing.

**Live demo: [cited.austriaeast.cloudapp.azure.com](https://cited.austriaeast.cloudapp.azure.com)**

Ask about the two NIST frameworks already loaded (AI RMF 1.0 and CSF 2.0), or add a PDF of your own: it is visible only to your browser and deleted after 24 hours. The [evaluation page](https://cited.austriaeast.cloudapp.azure.com/eval) shows how retrieval and answers were measured.

## Run locally

Requirements: Docker with Compose.

```bash
docker compose up --build
```

- App: http://localhost:3000 (ask in the Reading room, add and browse documents under Library)
- API health: http://localhost:8000/health
- API docs: http://localhost:8000/docs

Upload a PDF in the app, or from the command line:

```bash
curl -F file=@paper.pdf http://localhost:8000/documents
curl http://localhost:8000/documents/1/chunks
curl -X POST http://localhost:8000/search -H 'Content-Type: application/json' \
  -d '{"query": "How does the framework define risk?", "top_k": 3}'
```

`/search` takes a `mode`: `vector`, `keyword`, `hybrid` or `hybrid_rerank` (the default).

## Ask a question

Copy `backend/.env.example` to `backend/.env` and add a key for at least one provider (Groq, Gemini, or a local model through LM Studio or Ollama), then:

```bash
curl -N -X POST http://localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "How does the framework define risk?"}'
```

The response is a stream of server-sent events: `sources` (the passages sent to the model), `token` (the answer as it is written), then `answer` with the checked result. Every stream ends with `done`.

How an answer is checked:

- The model must end each sentence with a citation such as `[c3: "words copied from passage c3"]`.
- The server then checks that those words appear in that passage. A citation that fails is dropped and its sentence is marked `supported: false`, so a model cannot invent a source.
- A quote must be at least four words long, so a short phrase cannot pass by chance. A model that quotes in shorter fragments will have true sentences marked unsupported.
- Each surviving citation comes with the page number and the rectangles to highlight on that page. If the exact words cannot be found on the page (for example a word hyphenated across lines), the rectangles outline the whole passage and `exact` is `false`.

When the documents do not contain the answer, the stream carries a `refusal` event with the closest passages instead of an answer. This happens in two places: before calling the model if the best reranker score is below `REFUSAL_THRESHOLD`, and when the model itself replies that the passages do not answer the question. If every provider fails, or a model stops before finishing, an `error` event explains why.

Providers are tried in the order of `LLM_PROVIDERS`, and a rate limit or outage on one falls back to the next, but only before any text has been sent. A provider without its key is skipped.

## Demo mode

Locally, whoever can reach the app owns the library. `DEMO_MODE=true` in `backend/.env` changes that for a server open to strangers:

- Documents loaded by `uv run cited eval ingest` form a library that everyone can ask and nobody can delete.
- A visitor's uploads are visible only to their browser and are removed after 24 hours: at most 3 documents, 30 pages and 10 MB each, 5 uploads an hour.
- Questions are limited to 10 a minute and 60 a day for each address, with a daily cap on model answers for everyone (`DEMO_ANSWERS_PER_DAY`). Counters are kept in Postgres, and the address is stored only as a hash.
- The suggested questions are answered once and then replayed. The receipt says so and gives the time the first answer took.
- `/search` is closed, and the models are loaded at startup.

Visitors are told apart by a random id their browser keeps and sends as `X-Visitor-Id`. It separates uploads; it is not authentication. Set `TRUST_PROXY=true` only behind a reverse proxy you run, so that the limits see the real client address.

## Architecture

```mermaid
flowchart LR
    pdf[PDF upload] --> ingest[Parse and chunk by page] --> db[(Postgres + pgvector)]
    question[Question] --> search[Vector and keyword search, then rerank] --> gate{Relevant enough?}
    db --> search
    gate -- no --> refuse[Say so, show the closest passages]
    gate -- yes --> model[Model writes, quoting its passages]
    model --> check[Server checks every quote] --> answer[Answer with pages highlighted]
```

The web app is Next.js and the API is FastAPI. On a server, Caddy serves both from one address over HTTPS; [docs/deploy.md](docs/deploy.md) has the setup and a one-command deploy.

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

Frontend (Node 24). It calls the API from the browser at `NEXT_PUBLIC_API_URL`, `http://localhost:8000` by default:

```bash
cd frontend
npm install
npm run dev
npm test          # unit and component tests
npm run e2e       # browser tests, using the installed Google Chrome
```

The browser tests build the app and mock the API, so they need no database or model key. They check the main flow (upload, ask, see the quote marked on its page), the keyboard, the phone layout, and run automated WCAG checks by day and by night.

In the reading room, `/` goes to the question and `Esc` leaves it, `j` and `k` move between cited sentences, `[` and `]` step through a sentence's quotes, and `Enter` opens the page. The shortcuts can be turned off under the question box.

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

`/ask` sends the model the top 6 chunks from hybrid + rerank. For 35 of the 36 questions the answering sentence is among them.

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

Recorded runs are in `eval/runs/`, and the chunk-size runs in `eval/experiments/chunk-size/`.

## Answer eval

```bash
cd backend
uv run cited eval answers   # asks each model every question; uses API quota and can be resumed
uv run cited eval report    # rebuilds the data behind the /eval page
```

Both models get the same passages for the same 45 questions. The run records every raw reply, and scoring is computed from that record. One run, `eval/answers/20261205T191949Z.json`:

| | `openai/gpt-oss-120b` (Groq) | `gemini-3.5-flash-lite` (Gemini) |
|---|---|---|
| Answerable questions answered | 35 of 36 | 33 of 36 |
| Answers quoting an expected page | 28 of 35 | 30 of 33 |
| Sentences with a verified quote | 40 of 47 | 48 of 53 |
| Citations rejected by the server | 3 of 45 | 5 of 57 |
| Unanswerable questions refused | 9 of 9 | 9 of 9 |
| Median model time | 1.7 s | 1.8 s |

- **Refusal needs both layers.** All 9 unanswerable questions were refused by both models: 6 before any model was asked, because no passage scored high enough, and 3 by the model reading the passages.
- **Rejected citations were real misses.** Reading them, the quotes were under four words, joined with "...", missing words from the middle, attributed to the wrong passage, ran past the end of a chunk, or put two quotes in one marker.
- **Format is part of the score.** `gpt-oss-120b` sometimes quotes inside the sentence and adds a bare `[c1]`. That is not the requested form, so those sentences show as unverified.
- **Not measured:** whether each sentence is correct. A verified quote shows the words are on the cited page, not that the sentence follows from them. With this few questions, and one run per model, small differences between the two are noise.

The app's `/eval` page shows these results, the retrieval tables and every question with its retrieved passages. It is built from `frontend/src/data/eval-report.json`, and a test fails if that file and the saved runs disagree.

## Stack

FastAPI · PostgreSQL + pgvector · Next.js · Docker Compose · GitHub Actions

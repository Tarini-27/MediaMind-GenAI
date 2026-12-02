# MediaMind

A local capstone prototype for asking grounded questions about your own saved videos and images. Role 2's media library turns uploads into timestamped evidence passages; Role 3's LangGraph agents answer questions with claims that cite those passages. Role 4 is building the chat interface.

It does not connect to Instagram or import a private account's Saved collections. It is a single-user local app, not a public service.

## Start

Requires Python 3.12+.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

On Windows use `.venv\Scripts\python.exe` (see `WINDOWS-SETUP.md`). On a Mac you can double-click **Start Gather.command**.

Open http://127.0.0.1:8765. Use `start.py --port 8768` if the port is taken. Stop with Ctrl+C.

`requirements.txt` is the single dependency list. `constraints-tested.txt` records the versions Role 2 tested with. Speech transcription uses `mlx-whisper` and is installed on Apple Silicon only; see Known limits.

## Credentials

All model calls go through OpenRouter. Enter your key in **Model connection** on the page, or put `OPENROUTER_API_KEY` in an untracked `.env` copied from `.env.example`. A key entered on the page is held in server memory only; media processing and the agents' model calls use it, but agent retrieval does not (see Known limits), so set `OPENROUTER_API_KEY` in `.env` as well. Never share a filled `.env`.

`AGENT_MODEL` sets the default agent model. Optional `GUARD_MODEL`/`GUARD_API_KEY` enable a JSON-capable guard classifier.

## One server

`start.py` runs `capstone.api`, the only server. It carries:

- **Role 2 workspace** (`capstone/role2_workspace.py`): the page at `/`, uploads, three background media workers, the library, retrieval testing, evidence inspection, `/media/{id}` playback and `/api/memory` preferences.
- **Role 3 agents** (`capstone/api.py`, `capstone/graph.py`): `/api/chat` (streamed), chat restore/delete, notebook approval and `/api/notebook`.
- `/health` and Prometheus `/metrics`.

One middleware applies to everything: localhost-only hosts, same-origin checks, an `X-App-Request: 1` header on writes, JSON-only POST bodies capped at 22 MB, and security headers. Media uploads stream to disk without a size cap.

## Media library (Role 2)

Upload videos or images, choose a category and language, and the workers prepare each file. Settings are in `config/workspace.json`:

1. Frames sampled at 1 FPS plus scene changes.
2. Speech transcription with word timestamps.
3. Visual embeddings for the selected frames.
4. Visual descriptions and OCR through OpenRouter (`media_model`).
5. Text embeddings (`openai/text-embedding-3-small`) and timestamped context chunks.
6. Ready for retrieval.

Steps 4 and 5 need the OpenRouter key; without it a source stops at **needs key** and can be retried. Retrieval is hybrid (keyword plus embeddings) with OpenRouter reranking and strict answerability, so unrelated questions return no passages. Removing a source is a soft delete; the original file is kept.

## Asking questions (Role 3)

`POST /api/chat` with `{"question": "...", "mode": "fixed" | "single" | "team"}` and optional `run_id`, `filters` (`category`, `collection_id`, `after`, `before`), `memory`, `save_requested`, `api_key` and `model`. The response is a server-sent event stream of `started`, `stage`, `approval`, `result` and `error` events.

- **fixed (C0)**: no model; returns labelled source excerpts as cited claims.
- **single (C1)**: one ReAct agent with read tools.
- **team (C2)**: supervisor plan and query rewrite, retriever, writer and verifier, with at most one repair.

The final answer is `{"title", "claims": [{"text", "citations": [...]}], "unknowns": [...]}`. Claims whose support cannot be established are dropped and noted in `unknowns`. Each run is capped at 18k tokens and 10 model calls. With `save_requested`, the run pauses on a LangGraph interrupt showing the exact note; approve, edit the title (which needs a new approval) or reject. Chats persist in SQLite checkpoints and survive restarts.

`capstone/mcp_servers.py` is the project's only MCP layer, with three FastMCP servers over Role 2's library: **knowledge** (search, list, read sources, get passage, inspect source, get frame), **validation** (verify claims, check source version) and **actions** (publish an approved note, which needs a one-use grant). Read tools return storage failures as structured, retryable errors. Each agent role may only call the tools on its allow-list in `capstone/security.py`; the inspection tools are not on any agent's list yet.

## Tests and evaluation

```sh
.venv/bin/python -m pytest tests -q -p no:cacheprovider
```

Tests use temporary data, Role 2's library with keyword-only fixtures, and mocked OpenRouter responses. Passing them does not establish live answer quality. `evaluation/README.md` covers the labelled cases, the fixed/single/team runner, red-team runs, Reflexion lessons and the end-to-end check against a real library. See `VALIDATION.md` for what has been verified.

## Deployment

```sh
docker compose up --build
```

Compose runs the app, the three MCP servers, Prometheus (http://127.0.0.1:9090) and Grafana (http://127.0.0.1:3000) with fresh volumes; it does not import the local `data/` folder. The write MCP server is invoked in process by the app, so approval grants never cross HTTP; the standalone action server denies writes. Container startup has not been verified (see `VALIDATION.md`). `ops/smoke_alert.py` can trigger test alerts on a running deployment.

## Known limits

- Speech transcription imports `mlx_whisper` (Apple Silicon only). From the code, preparing any upload on Windows or Linux/Docker fails at step 2. This has not been tested and is with Role 2.
- Agent searches build a fresh Role 2 library, so their reranking and query embeddings use only `OPENROUTER_API_KEY` (environment or `.env`), not the page key or a chat request's `api_key`. Without it, agent retrieval cannot embed the query or rerank, even when the page shows connected; the exact behaviour has not been tested.
- Keyword search ignores terms that appear in half or more of a very small library.
- Model-reported visual details and timestamps are fallible. A valid citation does not prove a claim is entailed.
- No user authentication or encryption. Keep the port local.

`docs/` holds the architecture walkthrough, threat model, memory policy and course checklist.

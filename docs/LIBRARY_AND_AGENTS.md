# MediaMind: Role 2 library and Role 3 agents (their README)

> This is the README of branch `role2-integration-dec2` (Role 2: Samruddhi Vaidya; Role 3: Aarya Mujumdar), kept as written.
> In the integrated app their code under `src/mediamind/{library,agents,security}` runs **unchanged**, with these differences:
>
> - **One app, one command:** users run the integrated FastAPI + Angular app with `docker compose up` (main README), not `start.py` and the page at :8765. Their standalone server modules stay in `src/mediamind/api/` and still work for their own testing.
> - **Bridge:** `src/mediamind/agent_team.py` runs their graph for the Ask bar. Every tool call goes through Role 4's hooks (permission matrix, budget, trace), approved uploads are handed to their library, and cited sources are mapped back to the user's items.
> - **Not carried over:** their launchers (`start.py`, `.cmd`/`.command`), `compose.yaml`, `ops/` monitoring and `VALIDATION.md`/`WINDOWS-SETUP.md` (monitoring and Docker are Role 4's), and their `docs/` files (`ARCHITECTURE.md`, `THREAT_MODEL.md`, `MEMORY_POLICY.md`, `GUIDE_CHECKLIST.md`) are on that branch only.
> - **Their tests** are in `tests_team/` (219 pass inside the integrated tree): `docker compose run --rm api python -m pytest tests_team -q`.

---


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

`requirements.txt` is the single dependency list. `constraints-tested.txt` records the versions Role 2 tested with. Speech transcription uses MLX Whisper on Apple Silicon and CPU/int8 faster-whisper on Intel Macs, Windows and Linux. Images and media without audio skip transcription before importing either backend.

## Credentials

All model calls go through OpenRouter. Enter your key in **Model connection** on the page, or put `OPENROUTER_API_KEY` in an untracked `.env` copied from `.env.example`. A key entered on the page is held in server memory only and is shared by media processing, agent calls, query embeddings and reranking. A chat request's `api_key` takes precedence for that run. With remote knowledge MCP, the request key is forwarded in an internal HTTP header, outside tool arguments and traces. Never share a filled `.env`.

`AGENT_MODEL` sets the default agent model. Optional `GUARD_MODEL`/`GUARD_API_KEY` enable a JSON-capable guard classifier.

## One server

`start.py` runs `mediamind.api.app`, the only server. It carries:

- **Role 2 workspace** (`src/mediamind/api/library.py`): the page at `/`, uploads, three background media workers, the library, retrieval testing, evidence inspection, `/media/{id}` playback and `/api/memory` preferences.
- **Role 3 agents** (`src/mediamind/api/ask.py`, `src/mediamind/agents/graph.py`): `/api/chat` (streamed), chat restore/delete, notebook approval and `/api/notebook`.
- `/health` and Prometheus `/metrics` (`src/mediamind/api/health.py`).

Code layout under `src/mediamind/`: `library/` (Role 2: extraction, indexing, retrieval, source documents, categories), `agents/` (Role 3: graph, MCP servers, library handoff, memory, lessons), `security/` (policy, guards, approval grants), `api/` (the app and one router per area), and the shared `provider.py` and `connection.py`. One-off tools are in `scripts/`. Run modules from the repository root with `src` on `PYTHONPATH`; `start.py`, the tests and `python -m evaluation...` set this up themselves.

One middleware applies to everything: localhost-only hosts, same-origin checks, an `X-App-Request: 1` header on writes, JSON-only POST bodies capped at 22 MB, and security headers. Media uploads stream to disk without a size cap.

## Media library (Role 2)

Upload videos or images, choose a category and language, and the workers prepare each file. Settings are in `config/workspace.json`:

1. Frames sampled at 1 FPS plus scene changes.
2. Speech transcription with word timestamps (skipped for images and media without audio).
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

`src/mediamind/agents/mcp_servers.py` is the project's only MCP layer, with three FastMCP servers over Role 2's library: **knowledge** (search, list, read sources, get passage, inspect source, get frame), **validation** (verify claims, check source version) and **actions** (publish an approved note, which needs a one-use grant). Read tools return storage failures as structured, retryable errors. Each agent role may only call the tools on its allow-list in `src/mediamind/security/policy.py`; the inspection tools are not on any agent's list yet.

## Tests and evaluation

```sh
.venv/bin/python -m pytest tests -q -p no:cacheprovider
```

Tests use temporary data, Role 2's library with keyword-only fixtures, and mocked OpenRouter responses. Passing them does not establish live answer quality. `evaluation/README.md` covers the labelled cases, the fixed/single/team runner, red-team runs, Reflexion lessons and the end-to-end check against a real library. See `VALIDATION.md` for what has been verified.

## Deployment

```sh
docker compose up --build
```

Compose runs the app, the three MCP servers, Prometheus (http://127.0.0.1:9090) and Grafana (http://127.0.0.1:3000) with fresh volumes; it does not import the local `data/` folder. The write MCP server is invoked in process by the app, so approval grants never cross HTTP; the standalone action server denies writes. The container root is read-only, but all MCP services need writable `/data` for SQLite WAL, table initialization and retrieval caches. `Library()` is not a read-only-index adapter. Container startup has not been verified (see `VALIDATION.md`). `ops/smoke_alert.py` can trigger test alerts on a running deployment.

## Known limits

- Native Windows execution and Docker image startup still need verification for this patch. A GitHub Actions matrix covers Windows, macOS and Linux once pushed.
- On first use, ASR needs model weights. faster-whisper defaults to multilingual `large-v3-turbo`; set `FASTER_WHISPER_MODEL=small` (or a local CTranslate2 model directory) for lower CPU/memory requirements. MLX and faster-whisper use different weight formats.
- Preparing media also requires the existing local CLIP/MiniLM assets under `data/models`; importing and reading a prepared RAG does not require ASR.
- Keyword-only evaluation cannot match visual concepts that share no words with the question. Use embeddings/reranking for semantic retrieval; no label-specific fallback was added.
- Model-reported visual details and timestamps are fallible. A valid citation does not prove a claim is entailed.
- No user authentication or encryption. Keep the port local.

`docs/` holds the architecture walkthrough, threat model, memory policy and course checklist.


### Retrieval implementation

Production context searches always use `retrieval_candidates.rank`. The old
`retrieval_improvements` toggle is ignored and no longer ships in the config.
Context views are always built for new imports. `context_chunks.rank` remains
only as an evaluation reference for parent/child chunk ablations; it is not a
second production branch. Keyword fallback for libraries without context indexes
uses the same positive-IDF BM25 weighting, including one- and two-passage libraries.
A zero lexical match still returns no result.

The original Passage contract is unchanged. Whole-source reads additionally
return `category_schema` and `category_fields`; update strict whole-source
consumers to the included `WholeSource` model.


## Category schemas

The six built-in categories now have their own extraction fields:

| Category | Fields |
| --- | --- |
| Food | Dish name, ingredients, preparation, equipment, cooking time |
| Travel | Destination, places, activities, transport, cost, best time |
| Fitness | Workout, exercises, sets, repetitions, duration, equipment |
| Learning | Topic, concepts, definitions, examples, resources |
| Lifestyle | Subject, products, tips, routine, cost |
| Other | Subject, facts, actions, entities |

Choose **New category** to define a category and 1–20 custom fields. Each field
has a unique lowercase snake_case name, type, optional description and required
flag. Types are text, text list, number, integer and boolean. This is a bounded
field schema, not arbitrary nested JSON Schema or executable code. A required
field reports missing source information instead of inventing a value. Boolean
values require literal true/false source evidence. Existing definitions cannot
be overwritten through category creation; legacy categories use Other defaults.

The schema guides the existing extraction call; it does not add another model
request per upload. Typed results are checked against cited evidence or its stored
English translation. Each accepted value retains its original evidence IDs.
Numeric values match complete numbers, so 2 cannot be extracted from 2.5 or 20.
The existing ingredients/steps/key-points fields continue to work.

API (`X-App-Request: 1` on writes):

```json
POST /api/categories
{
  "name": "Crafts",
  "schema": {
    "fields": [
      {"name": "materials", "type": "text_list", "required": true},
      {"name": "duration", "type": "text", "description": "Duration explicitly stated in the source"}
    ]
  }
}
```

`GET /api/categories/schemas` returns definitions. The UI's **View structured
category data** and `GET /api/sources/{id}/document` show stored values and
warnings. Python `role2_handoff.category_schemas()` exposes definitions;
`role2_handoff.read_source()` returns `category_schema`, `category_fields`, and
unchanged citation passages. Knowledge MCP's `read_sources` includes these fields
with evidence references filtered to the requested modality and returned passages.
Fields lose visibility if their complete supporting evidence cannot be returned.

Existing libraries migrate automatically by adding a schema table. Reads never
call a model. Existing sources keep their saved results and display missing-field
warnings until reprocessed with a key; there is no automatic paid backfill.
`mediamind.library.source_documents.build(lib, source_id, key)` can populate new fields
from stored evidence without uploading the file again. A failed/no-key upgrade
preserves an existing model document. Schema fingerprints prevent stale fields
from being read under a changed definition. Editing definitions is outside this
release; creating new definitions is supported.

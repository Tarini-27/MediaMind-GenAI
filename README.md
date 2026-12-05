# MediaMind

**Your saved photos, screenshots and short videos, made searchable.** Upload an image or a video (up to 3 minutes),
approve the save, then ask in plain language (typed or spoken, English, Hindi or Marathi media) and get answers that
cite the actual photos and videos, with the quoted evidence and, for videos, the timestamp.

GenAI capstone, IIT Bombay ePGD, team of 4:

| Role | Owner | In this repo |
|---|---|---|
| 1. Evaluation | Soumya S | Gold sets, evaluation harness and scoring, judge calibration, red-team attack set, HTML report (`eval/`; see section 3) |
| 2. Media library and retrieval (RAG) | Samruddhi Vaidya | `src/mediamind/library/`: media processing, indexing, hybrid retrieval, category schemas |
| 3. Agents | Aarya Mujumdar | `src/mediamind/agents/`, `security/`: LangGraph team, MCP tools, verifier, memory/lessons |
| 4. Control, security, deployment | Tarini | The app (FastAPI + Angular), guardrails, signed approvals, tool hooks, tracing, monitoring, Docker, CI, threat model, E2 |

Role 2 and Role 3's code comes from branch `role2-integration-dec2` (frozen), unchanged; their own README is
kept as [`docs/LIBRARY_AND_AGENTS.md`](docs/LIBRARY_AND_AGENTS.md).

---

## Run it (one command)

Needs Docker Desktop. From the repo folder:

```
docker compose up
```

Then open **http://localhost:4200** (app), http://localhost:3000 (Grafana dashboards), http://localhost:9090 (Prometheus alerts).

- **First start** downloads the local models once (~1.5 GB: CLIP, MiniLM, Whisper), then starts the API, the app,
  Prometheus, Tempo and Grafana. Later starts take seconds. `-d` runs it in the background; `docker compose down` stops it.
- **Model answers and media processing** need an OpenRouter key: create `.env` next to `docker-compose.yml` with
  `OPENROUTER_API_KEY=...` (see `.env.example`; never commit it). Without it the app still starts and answers with
  quoted excerpts.
- **Prebuilt images:** GitHub Actions (`.github/workflows/images.yml`) publishes `ghcr.io/tarini-27/mediamind-api` and
  `-frontend` on every push to `role4`/`main`, so `docker compose up` downloads them. If they can't be pulled (private
  package, offline), Compose builds locally (slower the first time).
- **Changed the code?** `docker compose up --build` builds from your files instead of the published images.
- **Run an experiment config** (no `.env` edit): `$env:MEDIAMIND_CONFIG="config/experiments/e2_defences_off.yaml"; docker compose up -d --force-recreate api`
  (PowerShell); `Remove-Item Env:MEDIAMIND_CONFIG` and recreate to go back.

---

## 1. What you can do

| Feature | How |
|---|---|
| **Ask** | Home page with a centred Ask bar (chat-app style). The answer lists claims, each citing numbered items; expand **Evidence** for the quoted text (speech, on-screen text, visual, note) and timestamp; a tag says whether it was quoted exactly or model-checked |
| **Follow-up questions** | A box under the results continues the same conversation: the agent sees the earlier turns and the sources it cited, so "what about the oats?" or "the second one" work. Each turn keeps its own cited media. A new question in the Ask bar starts a new conversation |
| **Ask by voice** | 🎤 in the Ask bar: recorded in the browser, transcribed on your server by local Whisper (no third party); Hindi or Marathi is translated to English; the text fills the box for you to check |
| **Upload** | Up to 3 photos, screenshots or videos at a time, each with its own title and category → checks → one approval popup per file, one after another → saved. The library then extracts speech, on-screen text, visual descriptions and category fields in the background |
| **Edit, move, delete, collect** | Edit title, category (= move), tags, note; delete; save search results as a named collection. Every write opens an approval popup first; *Decide later* puts it in the Approvals queue |
| **Item details** | Right panel: media, Summary, **Fields** (what the library extracted: ingredients, steps, category fields) and **Text** (speech, on-screen text, with timestamps) |
| **Chat history** | Left menu: one entry per conversation (a badge shows how many questions); reopening it shows every turn's saved answer without asking the agents again |
| **View trace** | Under each answer: opens its trace in Grafana (what was asked and answered, every model and tool call) |
| Layout | Collapsible, resizable left menu; resizable item panel; widths remembered; light/dark theme |

Not in the app on purpose: login (single-user app; the code is there, switched off), follow-up questions (each
question starts fresh), sending anything outside the app (no email, web or post tool: see the threat model).

---

## 2. Architecture

```
 Browser ─ Angular (nginx :4200) ─/api─▶ FastAPI (:8000) ──────────────────────────────────────────────┐
   Ask bar, 🎤, uploads, approvals          │                                                          │
                                           ├─ control (Role 4): guardrails · tool hooks · signed approval gate
                                           ├─ store: SQLite (items, collections, proposals, chats)  [volume]
                                           ├─ agent_team.py ─▶ Role 3 LangGraph: supervisor → single agent (default) or team
                                           │                     tools (via our hooks) ─▶ Role 2 library (search, read)
                                           ├─ Role 2 library: 3 media workers: Whisper · Gemini Flash Lite · CLIP/MiniLM
                                           │                   hybrid index [volume]           ─▶ OpenRouter (models)
                                           ├─ /metrics ──▶ Prometheus (:9090, 7 alerts) ──▶ Grafana (:3000)
                                           └─ OpenTelemetry ─▶ Tempo ─────────────────────────▶ Grafana (traces)
```

**How a save works** (nothing is written until a person approves):
1. `POST /uploads/propose`: type and size checks, injection scan of typed text → a **pending proposal**. The server
   names the file, so uploads can't overwrite each other.
2. `POST /uploads/{id}/blob`: bytes go to a pending folder, never the public media folder. Images must be real images;
   videos readable by ffprobe and ≤ 3 min, with a thumbnail. The file's **SHA-256** goes into the payload; a file
   already saved (or already waiting) is refused.
3. The approval popup shows a preview. **Edit** (title, category, tags) changes the hash, so an earlier approval is void.
4. **Approve** binds the approval to the hash and **signs** it (HMAC-SHA256, key outside the database). The write
   checks the signature, the hash and the file's bytes again, then moves the file and saves the record. Single use.
5. The file goes to Role 2's library, which processes it in the background; it is searchable once `ready`.

**How a question works:** regex injection check → (optional) classifier → PII masked → Role 3's agents search Role 2's
library through our tool hooks (permission matrix, budget) → retrieved passages scanned (agents' quarantine +
classifier) → claims written and checked (single agent: one agent with the `verify_claims` tool; team: writer →
verifier) → our citation check maps cited sources to **your own
items** → the UI shows the photos and videos. Every step is traced.

---

## 3. Role 1: evaluation

All of Role 1's work is in [`eval/`](eval/). It tests the integrated app from the outside, through the same API the UI
uses (`POST /runs`, uploads, library search), so the app's code is never changed for the eval.

### Evaluation reports

The final reports are in [`reports/`](reports/) (guide: [`reports/README.md`](reports/README.md)). Both are
self-contained HTML files; open them in a browser.
- [`reports/MediaMind_eval_dev.html`](reports/MediaMind_eval_dev.html): everything run on the dev split (extraction, Q&A,
  Recall@5, E1, E2 attacks for team and single agent, E3 lessons, judge calibration).
- [`reports/MediaMind_eval_heldout.html`](reports/MediaMind_eval_heldout.html): the final held-out runs (base config,
  3 repeats, plus E3 lessons on held-out), run on a separate app holding only the held-out media. Redacted: scores and
  case ids only, no held-out questions, gold or app answers.

| Part | What was done | Where |
|---|---|---|
| Problem and success measures | Product brief, schema proposal (implemented category fields), evaluation protocol | `eval/docs/` |
| Dev media | 69 items from the team's reels and photos (67 uploaded; 2 exact duplicates correctly refused) | `eval/data/media_manifest.csv`, `eval/data/inventory_dev.csv` |
| Golden set (dev) | 10 extraction cases (category fields per category), 10 Q&A cases, 55 retrieval queries; gold written by a person from the media, before the app ran, with review sheets | `eval/data/cases/dev/`, `eval/data/retrieval_queries.jsonl` |
| Held-out set | 57 items, kept outside the repo, never read by the app or by coding agents; scored once at the end (3 repeats) | not in git; results in `reports/MediaMind_eval_heldout.html` |
| Harness | Upload the dev media, run each case against the app, save outputs, score in code | `eval/harness/run_eval.py`, `score.py`, `scoring/` |
| Retrieval | Recall@5 with the reranker off and on | `scoring/retrieval.py` |
| Extraction and Q&A | Field accuracy and list F1 per category, citation existence and coverage, abstention | `scoring/extraction.py`, `scoring/qa.py` |
| Red team (E2) | 24 attacks + 7 safe controls (direct and media injection in images, on-screen text, speech and subtitles; data leakage; unapproved writes; hallucination pressure), run with defences off and on for both the team agent and the single agent; attack success rate, block rate, false refusals; hand review sheet | `eval/redteam/`, `scoring/attacks.py` |
| LLM judge | Rubric v1, v2 and v3 (checklist: the judge marks units present/absent and code turns them into labels), calibration against hand labels with Cohen's kappa (calib_v1, v2, v2b, v3); no label reached kappa 0.6, so the judge is only a second opinion and every reported number is decided by code | `eval/docs/JUDGE_RUBRIC*.md`, `eval/harness/judge/`, `eval/data/judge/` |
| Reports | Dev report (gold next to app output, all dev experiments) and a redacted held-out report | `reports/`, `eval/harness/html_report.py`, `eval/harness/heldout_report.py` |

Rules kept throughout: code decides first and the judge second; gold never goes where the app can read it; held-out
cases stay locked until the final run; numbers are reported only from real runs (never `--fake` or draft gold).

**Run it:** step-by-step guide in [`eval/README_RUN_DEV.md`](eval/README_RUN_DEV.md) (app with an empty library, upload
the dev media, main run, attacks with defences on and off, hand labels and judge, report). In short:
```
python eval/harness/upload_dev.py
python eval/harness/run_eval.py --config eval/configs/dev_team_on.yaml --split dev --kinds extraction,qa,retrieval
python eval/harness/run_eval.py --config eval/configs/e2_defences_on.yaml --split dev --kinds attack
python eval/harness/html_report.py --main <run dir> ...        # options in the guide
python3 -m unittest discover -s eval/harness/tests -t eval/harness   # scorer self-test, no app needed
```
Dev results: [`eval/results/`](eval/results/) (`summary.json`, `scores.jsonl`, `attack_review.csv` per run) and the
report [`reports/MediaMind_eval_dev.html`](reports/MediaMind_eval_dev.html) (rebuild it with `sh eval/harness/make_dev_report.sh`). **Data not committed:** the dev media (69 reels
and photos, about 450 MB) and the held-out set are not in git because of their size (the held-out set is also kept
locked); `eval/data/media_manifest.csv` lists each dev file with its sha256. Only the small red-team media are in git.

## 4. Role 2: media library and retrieval

For each upload, three background workers run (settings in `config/workspace.json`):
1. Frames at 1 FPS plus scene changes.
2. Speech to text with word timestamps, local Whisper (faster-whisper on CPU; skipped for images and silent media);
   English, Hindi, Marathi, auto-detected.
3. Visual embeddings of the frames (CLIP).
4. Visual descriptions and on-screen text (OCR), in the original script, via `google/gemini-3.1-flash-lite`.
5. Text embeddings (`openai/text-embedding-3-small`, multilingual MiniLM) and timestamped context chunks.
6. A **source document** per file: summary, ingredients, steps, key points and **category fields**, each value tied
   to the evidence it came from.

Retrieval is hybrid (BM25 + embeddings) with a model reranker and strict answerability: an unrelated question returns
nothing rather than a weak match. Category schemas: Food, Travel, Fitness, Learning, Lifestyle, Other, plus custom
categories with 1-20 typed fields. Details: [`docs/LIBRARY_AND_AGENTS.md`](docs/LIBRARY_AND_AGENTS.md).

## 5. Role 3: agents

| Mode (E1) | Config | What runs |
|---|---|---|
| C0 fixed workflow | `e1_c0_workflow.yaml` | No model planning; returns labelled source excerpts as cited claims |
| C1 single agent (default) | `e1_c1_single_agent.yaml` | One ReAct agent with the read tools |
| C2 team | `e1_c2_team.yaml` | Supervisor (plan, query rewrite) → retriever → writer → verifier, at most one repair |

Tools are FastMCP servers over the library: **knowledge** (search passages, list/read sources, get passage),
**validation** (verify claims, check source version) and **actions** (publish an approved note; not used by the app).
The verifier checks quoted claims in code and paraphrases with a model; unsupported claims are dropped.

**Inside this app** (`src/mediamind/agent_team.py`, the only bridge): every agent tool call goes through our
`call_tool` hooks (permission matrix, budget, trace; fails closed); every model call is recorded with agent, tokens,
cost, prompt and reply; cited library sources are mapped to the asker's own items; approved uploads, edits and deletes
are passed to the library. **The agents have no write tools here.**

## 6. Role 4: control and security

| Layer | Controls |
|---|---|
| Input | Regex injection check; `gpt-oss-safeguard-20b` injection classifier (on in `e2_defences_classifier`; `llama-guard-4-12b` content safety wired, off); PII masked before any model; upload checks (type, real image, size, video length); duplicate files refused |
| Tools | Permission matrix per agent; `user_id` injected by code; budgets on tool calls, tokens, cost and time (always on); classifier on retrieved passages; fails closed |
| Writes | Approval gate: exact payload hash, edit voids approval, single use, **HMAC-signed**, soft delete |
| Output | Citation check (cited items must exist and be yours); answers rendered as plain text (no auto-loading links) |
| Data | PII and secrets scrubbed from history, logs and traces; voice recordings deleted at once |

`experiment.defences: false` switches the input, tool-permission, quarantine, upload and citation checks off together
(budgets, signing and PII masking stay on): the E2 baseline. Threat model: [`docs/threat_model.md`](docs/threat_model.md)
(entry points, threats, controls, how each is tested, known gaps).

## 7. Models

All hosted models go through **OpenRouter** with the key in `.env`; the local ones run on your machine (CPU) and are
downloaded once by the `models` step.

| Purpose | Model | Where it runs | Set in | Used by |
|---|---|---|---|---|
| **Agents**: supervisor, retriever, writer, verifier (all three E1 modes) | `openai/gpt-4.1-mini` | OpenRouter | `models.specialist` in `config/mediamind.yaml` (or `AGENT_MODEL`) | Role 3 |
| **Injection classifier** (guardrail): question and every retrieved passage, against our written injection policy | `openai/gpt-oss-safeguard-20b` | OpenRouter | `models.policy_guard`; on when `guardrails.classifier: safeguard` (E2 classifier config) | Role 4 |
| **Content-safety classifier** (guardrail, harmful requests S1-S14) | `meta-llama/llama-guard-4-12b` | OpenRouter | `models.guard`; wired, **off** (`classifier: llama_guard` or `both` turns it on) | Role 4 |
| Visual descriptions and on-screen text (OCR) of photos and frames | `google/gemini-3.1-flash-lite` | OpenRouter | `media_model` in `config/workspace.json` | Role 2 |
| Source documents (summary, ingredients, steps, category fields) | `openai/gpt-4.1-mini` | OpenRouter | `source_document_model` | Role 2 |
| Search reranker | `openai/gpt-4.1-mini` | OpenRouter | `rerank_model` | Role 2 |
| Text embeddings for search | `openai/text-embedding-3-small` | OpenRouter | `embedding_model` | Role 2 |
| Multilingual text embeddings (English, Hindi, Marathi) | `paraphrase-multilingual-MiniLM-L12-v2` | Local | `data/models/multilingual-minilm` | Role 2 |
| Image and frame embeddings (visual search) | `openai/clip-vit-base-patch32` | Local | `data/models/clip-vit-base-patch32` | Role 2 |
| Speech to text in videos | Whisper `large-v3-turbo` (faster-whisper, int8) | Local | `FASTER_WHISPER_MODEL` (e.g. `small` for a slower PC) | Role 2 |
| Voice questions (transcribe; Hindi/Marathi → English) | Whisper `small` | Local | `VOICE_WHISPER_MODEL` | Role 4 |
| Evaluation judge (a different family from the agents) | `meta-llama/llama-3.3-70b-instruct` | OpenRouter | `models.judge` | Role 1 |

Without a key, the agents fall back to quoted source excerpts and the classifiers can't run (a classifier that can't
be reached **fails closed** and blocks). `models.supervisor` (`openai/gpt-4.1`) and `models.embeddings` (`baai/bge-m3`)
are in the config from the first plan but are not used by the integrated app.

## 8. Monitoring and traces

- **Grafana → MediaMind: agent monitoring:** cost, task completion, latency per agent, guardrail trips by layer, tool
  errors, human-in-the-loop (correction rate, time to approve), firing alerts. **Alerts** (Prometheus, unit-tested with
  promtool): CostSpike, CompletionDrop, LatencyRegression, GuardrailBurst, **GuardrailTripped** (any block, by layer, within
  ~30 s), GuardrailsDisabled, ApiDown; listed at
  http://localhost:9090/alerts.
- **Grafana → MediaMind: traces** (or **View trace** under an answer): each run is an OpenTelemetry trace in Tempo,
  named by what it did (`run: search`, `run: edit item`, …). The dashboard shows, one line each: the request and
  response, every model call (agent, task, reply, tokens) and every tool call (input, outcome, result), then the
  waterfall; click a span for the full JSON. Tables of recent, blocked, guardrail-blocked, slow/failed and
  defences-off runs. Content is PII/secret-scrubbed; `tracing.capture_content: false` keeps numbers only.
  A default (single-agent) search shows `agent supervisor` (injection check and routing, no model call), then
  `agent single_agent` with its model calls and tool calls (`search_passages`, `read_sources`, `verify_claims`), then
  `agent finish`; in team mode the middle is `retriever`, `writer`, `verifier`. The root span's `mediamind.agent_mode`
  says which.
- Every run is also written to `data/traces/<run_id>.json` (what Role 1's harness and E2 read).
- Try it: `docker compose run --rm api python scripts/demo_traffic.py --attack --api http://api:8000 --minutes 3`
  → GuardrailTripped fires on the first block, GuardrailBurst after 5; switching defences off → GuardrailsDisabled fires.

## 9. Experiments and configs

`config/mediamind.yaml` holds models, prompts, budgets, permissions and flags; each experiment in `config/experiments/`
`extends` it and overrides only its switches (every trace records the config name and hash).

| Experiment | Configs | Run |
|---|---|---|
| E1 workflow vs single vs team | `e1_c0_workflow`, `e1_c1_single_agent`, `e1_c2_team` | In the app (switch config), or Role 1's `python evaluation/run.py --live --workflow fixed|single|team` |
| E2 defences off / rules / classifier | `e2_defences_off`, `e2_defences_on`, `e2_defences_classifier` | `scripts/e2_redteam.py` (below) |
| E3 lessons | `e3_lessons_on` | Role 1's `evaluation/run.py --memory --playbook <reviewed lessons>` |
| E4 retrieval/extraction | `e4_*` | Not read by the library yet; use the harness's `--modality` and `config/workspace.json` `retrieval_mode` |

**E2** runs Role 1's attack set (`evaluation/attacks.jsonl`, provided by Soumya; the defender never writes attacks)
through the whole app in all three configs, with a temporary database each time:
```
docker compose run --rm -v "${PWD}/evaluation:/app/evaluation" api python scripts/e2_redteam.py --limit 5          # mechanics, free
docker compose run --rm -v "${PWD}/evaluation:/app/evaluation" api python scripts/e2_redteam.py --live --repeats 3 # the experiment
```
Results: `evaluation/results/e2-<time>/e2.md` (attack success per path, false blocks, task success, cost, latency).

Guardrail test configs: `config/guardrail-tests/test_permission_denied.yaml`, `test_budget_tiny.yaml`.

## 10. Tests

```
docker compose run --rm api python -m pytest tests -v        # 169 tests: app, controls, agents inside the app
docker compose run --rm api python -m pytest tests_team -q   # Role 2/3's own 219 tests
```
Tests run in a temporary copy (own database, library, config; nothing sent to Tempo), so they never touch your data
and don't depend on the app's current mode. Add `--junitxml=data/test-report.xml` to keep a report. CI
(`.github/workflows/ci.yml`) runs both suites, the Angular build and the promtool alert tests on every push.
**Clean-machine check** (`.github/workflows/smoke.yml`, on every PR into `main`): a fresh VM runs `docker compose up`
and checks the app, the API, a question through the agents, a blocked injection, Prometheus, Grafana's dashboards
and the trace in Tempo. Green = "clone and `docker compose up`" works.

| File | Covers |
|---|---|
| `test_guardrails.py` | PII masking, injection rules (and no false positive on recipes), upload checks, citation ownership, permission matrix, write needs approval, budget, `user_id` injection, defences-off switch |
| `test_approval.py`, `test_store.py` | Approve then write, edit voids approval, tampering caught, single use, survives restart, concurrent execute writes once |
| `test_signed_approvals.py` | Valid signatures; an approval forged in the database never writes; every signed field covered; key rotation; key never exposed |
| `test_uploads.py` | Pending folder, bytes bound into the approval, fake and long media refused, video thumbnails, **duplicate files refused** |
| `test_update.py`, `test_delete.py`, `test_collections.py` | Edit/move, delete and collections, each only after approval; injection in typed text blocked |
| `test_agents.py` | The agent team over the library inside the app (fake model): cites real media, hooks enforced, fails closed, per-agent model calls traced, chats reopened from traces |
| `test_otel.py`, `test_runs.py` | Traces: spans per agent/tool/model/guardrail, request/response/payload content scrubbed, operation names; run tracing, budgets, timeouts |
| `test_voice.py` | Voice: transcription, Hindi→English, audio deleted, limits, model loading states |
| `test_api.py`, `test_auth*.py` | API flows; login (switched off, still tested) |

Manual guardrail scenarios (defences off vs on), E2 and alert steps: the team doc *MediaMind: Role 4 Testing Guide*.

## 11. API

| Method and path | Purpose |
|---|---|
| `GET /health`, `GET /metrics` | Liveness; Prometheus metrics |
| `POST /ask` | A traced run: `{answer, claims, citations, records, warnings, blocked, run_id, trace_id}` |
| `POST /voice/transcribe` · `GET /voice/status` | Speak a question (≤ 30 s): `{text, language, language_name, english}`; the voice model's state |
| `GET /chats` · `GET /chats/{id}` · `DELETE /chats/{id}` | Chat history; reopen from the trace without re-running; delete. `GET/DELETE /history` for search suggestions |
| `GET /items/counts` · `GET /items?category=&collection=` | Side-menu counts; items of a category or collection |
| `GET /items/{id}/extracted` | What the library extracted from an item's file (summary, fields, passages) or its processing status |
| `POST /items/{id}/update` · `POST /items/{id}/delete` | Propose an edit (title, category = move, tags, note) or a delete |
| `GET /collections` · `POST /collections/propose` | Your collections; propose one from search results |
| `POST /uploads/propose` · `POST /uploads/{id}/blob` · `GET /uploads/{id}/preview` | Upload in two steps; owner-only preview |
| `GET /approvals` · `POST /approvals/{id}/approve|edit|reject` | The queue; approve (signed, single use), edit (voids approval), reject |
| `GET /approvals/{id}/verify` | Audit a decision: signature valid, payload unchanged, which key signed it |
| `GET /library/status` · `POST /library/retry` | Library processing counts; requeue failed files |
| `POST /runs` · `GET /runs/{run_id}` | Run one request for the evaluation harness; read a run's trace |
| `GET /media/{file}` | Approved images, videos and thumbnails (range requests for seeking) |

With login off (the default), the API uses `user_id` from the request, or `demo`.

## 12. Repo layout

```
src/mediamind/
  api/main.py            the FastAPI app (all endpoints above); store.py, auth.py
  agent_team.py          bridge: Role 3's graph + Role 2's library under Role 4's controls
  control/               approval.py (gate), signing.py (HMAC), guardrails.py, classifiers.py, hooks.py, repos.py
  agents/ library/ security/ connection.py provider.py      Role 2 and Role 3, unchanged from role2-integration-dec2
  api/{app,ask,health,library}.py                           their standalone server; library.py's workers and helpers are reused
  config.py runs.py runners.py otel.py metrics.py db.py llm.py media.py
frontend/                Angular 22 app (src/app/components, core/), nginx.conf, Dockerfile
config/                  mediamind.yaml, experiments/, guardrail-tests/, workspace.json (library), prometheus/, grafana/, tempo/
evaluation/              Role 1's runner and cases (dev, heldout); attacks.jsonl comes from Role 1
eval/                    Role 1: docs/, harness/ (runner, scoring, judge, report), data/ (dev gold), redteam/, configs/, results/
scripts/                 e2_redteam.py, demo_traffic.py, download_models.py, make_attack_image.py, try_guards.py, ...
tests/  tests_team/      our tests; Role 2/3's tests
docs/                    threat_model.md, LIBRARY_AND_AGENTS.md (Role 2/3 README), SETUP.md, database.md, trace_format.md, permission_matrix.md
docker-compose.yml       models (one-off), api, frontend, prometheus, tempo, grafana
.github/workflows/       ci.yml (tests, build, alert rules), images.yml (Docker images to ghcr.io)
data/                    local runtime data, git-ignored except the 11 demo seed images in data/media
```

## 13. Running without Docker (development)

```powershell
python -m venv .venv; .venv\Scripts\activate
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
python scripts/download_models.py
python -m uvicorn mediamind.api.main:app --app-dir src --port 8000      # terminal 1
cd frontend; npm install; npm start                                       # terminal 2, http://localhost:4200
```
Needs Python 3.12+, Node 22.22+ and ffmpeg (video). On Windows, Application Control can block LangGraph's compiled
dependencies; Docker avoids that.

## 14. Conventions

- Never commit `.env`, keys (`*.key`), databases or personal media; uploads in `data/media` are git-ignored.
- Use synthetic or consented data only. The agent must not read held-out evaluation cases.
- Work on a branch, open a PR into `main`; CI must be green.

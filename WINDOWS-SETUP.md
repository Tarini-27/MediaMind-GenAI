# MediaMind on Windows / Cursor

Open this **mediamind** folder in Cursor, rather than its parent planning folder.
The local environment is `.venv`, created with Python 3.12. No activation or
PowerShell execution-policy change is necessary for the commands below.

## Run

Double-click `Start-MediaMind.cmd`, or run in Cursor's PowerShell terminal:

```powershell
.\.venv\Scripts\python.exe start.py
```

Open http://127.0.0.1:8765. Stop with Ctrl+C. If the port is occupied, use
`start.py --port 8768`. Cursor also has a **MediaMind: start** task and an F5
debug configuration named **MediaMind: run and debug**. If prompted for an
interpreter, select `.venv\Scripts\python.exe`.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m pip check
```

The supplied tests mock model providers. Passing them does not establish live
model accuracy or course-provider access.

The Windows test command disables pytest's optional result cache to avoid local
cache-write issues observed in this OneDrive workspace.

## Credentials and media

All model calls use OpenRouter. Copy `.env.example` to `.env` and set
`OPENROUTER_API_KEY` (and optionally `AGENT_MODEL`) locally; a key can also be
entered in **Model connection**, but agent retrieval only reads the `.env` key
(see README, Known limits). No live paid model calls are part of installation.

Media is not bundled. Speech transcription uses `mlx-whisper`, which only runs
on Apple Silicon, and Role 2's pipeline runs it for every upload. From the code,
preparing uploads on Windows is expected to fail at the transcription step; this
has not been tested. Asking questions against an existing library prepared on a
Mac does not need it.

## Dependencies

Install `requirements.txt`, the single dependency list; the whisper packages
are skipped on Windows by a platform marker. CPU-only PyTorch is sufficient.
`constraints-tested.txt` records Role 2's tested versions. Versions actually
installed locally are captured in the ignored `requirements-windows.local.txt`.

There is no npm build step: the current page is Role 2's plain HTML/CSS/JavaScript
workspace. MCP runs in process. Docker Desktop is optional for local development;
it is needed to run the Compose deployment with Prometheus/Grafana.

The new `.gitignore` excludes `.venv`, credentials, imported media and runtime data.
Editor configuration, launchers and this guide are reviewable uncommitted files.

The first Windows test run exposed open SQLite handles during temporary database
cleanup. Local compatibility changes now close the application connection after
each transaction and release the graph checkpointer on shutdown or replacement.
Agent tests explicitly release the checkpointer before removing their fixtures.
These source/test changes are also uncommitted for team review.

## Verified on 2 December 2026

- Python 3.12.10; CPU-only PyTorch 2.15.0+cpu.
- `pip check`: no broken requirements. A dry-run install of `requirements.txt`
  found nothing missing.
- Suite: **152 passed**, with optional pytest caching disabled. The app is
  exercised in process through FastAPI's test client, including `/`, `/health`,
  the Role 2 routes and the media-worker startup.
- A real `start.py` subprocess was not started for this check.

## Role 3 starting points

Read `capstone/graph.py`, `capstone/models.py`, `capstone/role2_handoff.py`,
`capstone/mcp_servers.py`, `capstone/reflexion.py`, `capstone/grants.py`,
`tests/test_capstone.py`, and `evaluation/README.md`.
Reproduce the baseline before changing behaviour. Keep held-out evaluation
cases with Role 1.

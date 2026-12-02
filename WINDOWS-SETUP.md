# MediaMind on Windows

Use Python 3.12. From PowerShell in this repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe start.py
```

Open http://127.0.0.1:8765. Stop with Ctrl+C. `Start-MediaMind.cmd` starts the
same app after installation. No PowerShell activation-policy change is needed.

Windows and Intel Macs use faster-whisper on CPU/int8; Apple Silicon uses MLX
Whisper, with faster-whisper as a fallback if MLX is unavailable. Only MLX has an
Apple-only dependency marker. Images and media without audio do not load ASR.
Word timestamps, VAD filtering and language selection apply to both backends.
ASR defaults to multilingual large-v3-turbo; optionally select a smaller CPU model:

```powershell
$env:FASTER_WHISPER_MODEL = "small"
```

ASR weights download on first use and are cached, so the initial run needs network
access unless weights are already cached or a local model path is supplied.
MLX weights cannot be used by faster-whisper. Existing CLIP/MiniLM assets for
fresh media preparation must also be present under `data/models`. A prepared
RAG can be imported and read without downloading ASR weights.

## Credentials and RAG import

Enter an OpenRouter key in **Model connection**, or set `OPENROUTER_API_KEY` in
an untracked `.env`. The page key works for query embeddings and reranking as
well as media processing and agent calls. Request-specific keys are scoped to
that run and forwarded to remote knowledge MCP outside tool arguments/traces.

With the app and MCP processes stopped, import a supplied RAG snapshot:

```powershell
.\.venv\Scripts\python.exe scripts\import_rag.py path\to\rag.sqlite3
```

Existing data is protected unless `--replace` is explicitly supplied. Both SQLite
handles close before the temporary file is replaced, including on validation
failure. The source snapshot is never modified. `CITATION_INDEX_DIR` can override
the destination directory.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
```

The current patch was tested on macOS: 219 tests pass, including simulated Windows
file-locking and backend selection, plus real localhost HTTP/MCP tests. This is
not a native Windows execution result. `.github/workflows/platform-tests.yml`
runs the suite on Windows, macOS and Linux when pushed; it has not yet run for
this patch. Provider responses and ASR inference are mocked in these tests.

Docker Desktop is optional. Compose's MCP containers require writable `/data`;
SQLite WAL and derived retrieval caches are intentionally allowed to write there.
The container root remains read-only. See `VALIDATION.md` for Docker limitations.


## Category schemas

The same schema builder is available on Windows and Mac: select **New category**,
add typed fields, and save. Built-in categories have default field definitions.
Definitions and source values are stored in SQLite; Unicode category names and
descriptions are covered by the tests. Existing RAG files remain readable, and
new category fields populate when reprocessing with a key. No ASR package or
platform-specific API is involved in editing schemas.

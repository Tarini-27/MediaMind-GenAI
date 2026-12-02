# Validation

Integration fixes checked on 2 December 2026 against branch `role2-integration`,
base commit `54fa4d1`. Includes all six integration fixes plus built-in and custom category schemas.

## Verified for this patch

- macOS 26.7.3 / Apple Silicon, Python 3.12.14, FastAPI 0.162.0:
  **218 tests pass** with `python -m pytest tests -q -p no:cacheprovider`.
- `pip check`: no broken requirements. `git diff --check`: clean.
- All prior integrated tests remain passing: graph execution, checkpoints,
  approvals, storage, MCP schemas/errors and existing media ingestion contracts.
- New regressions cover Windows/Linux/Intel Mac CPU backend selection, Apple
  Silicon MLX selection/fallback, normalized words/timestamps, image/no-audio
  skipping before ASR imports, and dependency markers for each platform.
- A Windows-style file-lock test refuses replacement while either SQLite handle
  remains open. Import closes both handles; invalid snapshots leave the existing
  destination intact and clean temporary files. URI paths with spaces and `#`
  are covered.
- UI key rotation reaches fresh `Library()` instances, embedding retrieval and
  reranking. A chat request's key is scoped/reset. A real separate HTTP MCP
  process receives the key in a header; it is absent from tool args and traces.
- One-, two- and three-passage libraries return common keyword matches, while
  unrelated and stopword-only queries remain empty. BM25 weighting is shared
  between the production/context/reference paths.
- `docker compose config --quiet` passes; MCP data mounts are writable for WAL,
  migrations and query caches. The root filesystem stays read-only.
- An isolated `start.py` process serves health, workspace, existing sample sources
  and a keyword search over real HTTP without paid model calls.

## Not verified here

- Native Windows or Intel Mac execution. A Windows/macOS/Linux GitHub Actions
  matrix is included but has not run because this patch has not been pushed.
- Live ASR inference on either backend and paid embedding/reranking quality.
  Backend/model calls are mocked; protocol, storage and orchestration are real.
- Docker image build/startup. Docker Desktop is installed and running, but image
  building was blocked by the host's administrator-enforced NVIDIA organization
  sign-in requirement. No image/container success is claimed.
- Live C1/C2 quality, held-out comparisons, judge calibration and guard-classifier
  performance still need independently reviewed evaluation.

## Decisions for Role 3

1. MLX on Apple Silicon; faster-whisper CPU/int8 elsewhere. ASR is skipped for
   images/no-audio media, and multilingual transcript JSON is explicitly UTF-8.
2. Memory-only UI key plus request-scoped override; remote MCP receives the key
   in a dedicated internal header, never tool arguments/checkpoints.
3. Explicitly close both import database connections before atomic replacement.
4. Positive Robertson BM25 IDF for tiny and large corpora; no unrelated zero-score
   matches are introduced.
5. One production context ranker (`retrieval_candidates.rank`); parent-chunk
   reference ranker retained only for ablation tests/evaluation. Obsolete toggle
   removed from config and production ingestion/search.
6. `Library()` needs writable storage; Compose mounts `/data` writable for all
   services. Immutable/read-only snapshots are not supported by this interface.

The visual-citation observation is preserved as an evaluation limitation.
Keyword-only fixtures cannot resolve every conceptual visual question without
word overlap; no expected-label-specific retrieval rule was added.

Prior Role 3 Windows baseline results and evaluation numbers are historical;
they do not establish native-platform or live quality results for this patch.


## Category schema verification

- All six built-in definitions compile to typed provider response schemas and
  extract values from evidence in mocked-provider tests.
- Custom definitions persist through the creation API, reloads, and fresh Library
  instances. Field types, required flags, duplicate names, invalid definitions,
  conflicting creation requests and migration from old databases are covered.
- Scalars and text lists keep source-local evidence IDs; forged/cross-source IDs,
  unsupported values, wrong types and non-finite numbers are rejected. Numeric
  matching distinguishes 2 from 2.5, 20 and 2,000. Missing required values warn.
- Fields pass through HTTP source reads, Python handoff and knowledge MCP.
  Transcript-only reads exclude fields supported solely by OCR or visual evidence,
  and MCP never returns custom fields whose full citations were trimmed.
- Existing recipe documents survive no-key and failed upgrades; stale schema
  fingerprints suppress old fields. Unicode definitions persist in SQLite.
- Chrome browser checks passed for built-in previews, custom field creation,
  persistence after reload, and stored-value viewing; no JavaScript errors.
  JavaScript syntax validation passed.
- All earlier cross-platform regressions remain in the passing suite. The
  Windows/macOS/Linux workflow includes these new tests. Native Windows execution
  is pending at the time of local verification; the workflow will run on push.
- Provider calls for schema extraction are mocked. No paid live extraction or
  automatic reprocessing of the user's library occurred during validation.

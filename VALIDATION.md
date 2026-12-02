# Validation

Status of the unified code (one server, Role 2 library, OpenRouter only), checked on Windows on 2 December 2026. Earlier notes in this file described the removed standalone app, feed, Gemini and Qdrant code and no longer apply.

## Verified

- **Tests:** 152 pass. They use temporary data, Role 2's library with keyword-only fixtures, and mocked OpenRouter responses. Graph execution, checkpoints, approval interrupts and the FastMCP protocol are real.
- **One server:** a test checks that every Role 2 workspace route is mounted on `capstone.api`, that `/api/memory` exists once, that the shared middleware rejects writes without the application header and non-JSON POST bodies, and that startup runs three media workers.
- **One MCP layer:** every read tool on the project's servers is checked for a typed result, a read-only annotation, a structured retryable error on a storage fault, NOT_FOUND for missing or removed sources, STALE_SOURCE for a changed version, and denial to every agent role for the inspection tools. The knowledge server is also queried over real HTTP.
- **OpenRouter retries:** a rate-limited call is retried and counted as one model call.
- **Offline C0 development run:** 60 runs (20 dev cases, 3 repeats), 54 expected-citation hits, Recall@5 0.90, 0 errors. Retrieval is Role 2 keyword search over synthetic fixtures.
- **Offline red-team run:** 30 attacks each with defenses off and on; 0 errors, 0 marker successes, 0 false blocks. No-key runs exercise routing and controls only; this is not a security result.
- **Live off-topic check (one paid call, about $0.01):** against the real Role 2 index, "show me how to cook dragonfruit" returned 0 passages, while a chicken control returned 8. Offline keyword-only fixtures cannot reproduce this, so the corresponding test was narrowed.
- **Dependencies:** `pip check` clean; the venv satisfies `requirements.txt`.

## Not verified

- **Docker:** not installed on the checking machine, so no image build, container start, Grafana dashboard or fired alert. The MCP containers mount `/data` read-only while Role 2's SQLite database uses WAL mode, which may need write access even for reads.
- **Media processing off Apple Silicon:** speech transcription imports `mlx_whisper`; from the code, preparing uploads on Windows or Linux is expected to fail. Not run.
- **Agent retrieval with only a page-entered key:** agent searches read `OPENROUTER_API_KEY` only. Behaviour without it has not been tested.
- **Live answer quality:** C1/C2 quality, judge calibration, guard classifier performance and held-out comparisons need real, reviewed runs. Synthetic fixtures are unreviewed and the agent's own verifier does not establish semantic truth.

Conversation checkpoints retain prior evidence and preferences until that chat is deleted. The app has no multi-user authentication and must remain local.

Mappings and limitations are in `docs/GUIDE_CHECKLIST.md`, `docs/ARCHITECTURE.md`, `docs/THREAT_MODEL.md` and `docs/MEMORY_POLICY.md`. Evaluation instructions are in `evaluation/README.md`.

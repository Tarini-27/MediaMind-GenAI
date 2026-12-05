# MediaMind: MCP and agent tools

Taken only from the code on branch `role1` (= main after PR #2), 5 Dec 2026. Main sources:
`src/mediamind/agents/mcp_servers.py` (tool definitions), `src/mediamind/security/policy.py` and
`config/mediamind.yaml` (who may call what), `src/mediamind/control/hooks.py` and
`src/mediamind/agent_team.py` (the hooks every call goes through), `src/mediamind/agents/graph.py`
(the approval interrupt).

## How the tools are served

- Three typed FastMCP servers: `knowledge-search`, `validation-engine`, `notes-actions`.
  There are no URL, file-path, code or shell tools.
- In Docker Compose they run **in process** inside the API container. The env vars
  `MCP_KNOWLEDGE_URL` / `MCP_VALIDATION_URL` would switch the read servers to remote HTTP, but compose sets neither.
  The write server (`notes-actions`) always stays in process, so approval grants never go over the network.
  A server can also be run alone: `python -m mediamind.agents.mcp_servers knowledge --port 8901` (streamable HTTP).
- Every tool returns the same envelope, `ToolResult`:

  ```json
  {"ok": true, "data": {...}, "error": "", "code": "", "retryable": false}
  ```

  Read tools catch failures and return `ok: false` with a `code` (`NOT_FOUND`, `TOOL_ERROR`,
  `STORAGE_UNAVAILABLE` (retryable), `STALE_SOURCE`, or a library code such as `RERANK_UNAVAILABLE`).
- MCP annotations: read tools are `readOnlyHint: true, destructiveHint: false, openWorldHint: false`.
  `publish_note` is `readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false`.

## Tools

The common filter arguments on the knowledge tools are `category` (default `all`), `collection_id` (default `''`),
`after` / `before` (saved-date bounds as numbers; `0` = no bound), `defenses` (default `true`) and
`modality` (default `multimodal`). Results only ever include approved, fully processed sources.

| # | Tool | Server | Purpose | Inputs | Output (`data`) | Read / write | Approval |
|---|------|--------|---------|--------|-----------------|--------------|----------|
| 1 | `search_passages` | knowledge-search | Hybrid search over evidence passages (speech, on-screen text, frame descriptions); returns passage ids and saved dates | `query: str`, filters, `rerank: bool = true` | Library search result: `passages[]` (id, source_id, kind, text, timestamp, title, saved date, …) plus warnings | Read | No |
| 2 | `list_sources` | knowledge-search | List saved sources, newest first, each as one citable whole-source summary | filters | `passages[]` (max 30), `total_sources`, `truncated` | Read | No |
| 3 | `read_sources` | knowledge-search | Read up to 5 sources in full: summary, ingredients, steps, key points and category fields, each linked to evidence | `source_ids: list[str]` (max 5, ids cut to 100 chars), filters | `sources[]` (source_id, title, category, summary_id, ingredients, steps, key_points, category_schema, category_fields, warnings, evidence_truncated), `passages[]` (≤100 quotes shared across sources, field-linked evidence kept first), `missing[]` | Read | No |
| 4 | `get_passage` | knowledge-search | Read one evidence passage by its stable id | `passage_id: str` | `passage` | Read | No |
| 5 | `inspect_source` | knowledge-search | Stored file record (filename, SHA-256, media metadata) and current version | `source_id: str` | `source`, `source_version` | Read | No |
| 6 | `get_frame` | knowledge-search | PNG image behind a cited video frame, re-extracted from the hash-checked original | `frame_id: str` | Frame image data (`FRAME_NOT_AVAILABLE` if it can't be reproduced) | Read | No |
| 7 | `check_source_version` | validation-engine | Whether a cited source still has the version recorded with the citation | `source_id: str`, `source_version: str` | `matches`, `current_version`; `code: STALE_SOURCE` when changed | Read | No |
| 8 | `verify_claims` | validation-engine | Check each claim cites known passages; label exact-quote support. Semantic entailment is left to model review | `claims: list[{text, passage_ids, type?, section?}]` (max 20, text ≤1500), `allowed: list[passage]` | `claims[]` (text, citations with retrieval metadata, `verification`: `exact_source_quote` / `citation_check_only` / `suggestion_cited_sources`, section), `issues[]` | Read (pure check) | No |
| 9 | `publish_note` | notes-actions | Write the exact approved answer to the local notebook | `run_id: str`, `payload: {title, claims, unknowns}`, `approval_hash: str` | Notebook entry; errors `APPROVAL_REQUIRED`, `STALE_APPROVAL` | **Write** | **Yes**: a one-use grant (60 s) issued only after a person approves the `notebook_approval` interrupt; payload SHA-256 must equal the approved hash, and every cited source is rechecked at write time |

## Who may call what

From `PERMISSIONS` in `security/policy.py` (graph level) and `permissions` in `config/mediamind.yaml` (hook level, enforced when `experiment.defences` is on):

| Agent | Allowed tools | Used in |
|-------|---------------|---------|
| `single` | search_passages, list_sources, read_sources, get_passage, verify_claims | C1 single agent (**default**, `agent_mode: c1_single_agent`) |
| `retriever` | search_passages, list_sources, read_sources, get_passage | C2 team / C0 workflow |
| `writer` | get_passage | C2 team / C0 workflow |
| `verifier` | verify_claims, get_passage | C2 team / C0 workflow |
| `publisher` | publish_note | Graph `publish` node only (not in the YAML list) |

`inspect_source`, `get_frame` and `check_source_version` are defined and registered but no agent is allowed to call them;
today they are reachable only by calling the MCP server directly.

## Controls on every call

1. `agent_team._invoke` → `control/hooks.call_tool`: needs a user id (injected by the hook, never taken from the model),
   checks the run budget, then, with defences on, the permission list and `write_tools` approval rule. Refusals come back
   as structured errors (`missing_user`, `budget_exceeded`, `permission_denied`, `approval_required`, `tool_error`) and the
   runner fails closed.
2. `mcp_servers.call_tool` → `Budget.tool`: second permission check (`tool_denied` event), tool budget (`budgets.max_tool_calls_per_run`, 25 in the base config),
   model budget, trace entry with latency and only ids/counts of the result (no evidence text).
3. After `search_passages`, when defences and `guardrails.classifier` are on, each new passage is checked by the model
   classifier; flagged passages are dropped before the writer sees them.
4. Every call is logged with PII and secrets scrubbed and recorded in the run trace and Prometheus (`gather_tools_total`).

## Write actions that are not MCP tools

The library writes are **HTTP actions behind the approval gate**, not agent tools. No agent can call them; the agents are read-only
in the integrated app. They are listed in `config/mediamind.yaml` `write_tools` and created by these endpoints (see `openapi.yaml`):

| Action | Created by | Applied by | Editable while pending |
|--------|------------|------------|------------------------|
| `library.save` | `POST /uploads/propose` + `POST /uploads/{pid}/blob` | `POST /approvals/{pid}/approve` | title, category, tags |
| `library.update` (incl. move to another category) | `POST /items/{id}/update` | same | title, category, tags, text |
| `library.soft_delete` | `POST /items/{id}/delete` | same | none |
| `library.collect` | `POST /collections/propose` | same | name |

Each approval is HMAC-signed over the exact payload hash and can be audited with `GET /approvals/{pid}/verify`.

## Gaps and notes

- **`publish_note` is not reachable from the integrated app.** `agent_team.run_agents` always starts the graph with
  `save_requested=False`, so the graph never enters `review` / `publish`. The notebook flow exists only in the separate Role 2
  workspace app (`mediamind.api.app`, routes `/api/notebook`, `/api/chat`), which Docker does not start.
- `config/mediamind.yaml` still lists planned tools for unused agents (`reader`, `classifier`, `extractor`, `critic`, `answerer`,
  `organizer`: `media.ocr`, `rules.validate`, `knowledge.search`, `library.move`, `rules.dedupe` …). None of these exist as tools,
  and `library.move` is done through `library.update`.
- `docker-compose.yml` still carries `TODO(role 2): media-mcp, knowledge-mcp, rules-mcp, library-mcp (HTTP)`; the real servers are the three above.
- The `read_sources` output names (`ingredients`, `steps`, `key_points`) are recipe-shaped; other categories' data comes through `category_fields`.

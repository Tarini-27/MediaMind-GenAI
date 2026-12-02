# Course checklist — implementation vs evidence

The everyday flow is: upload media to Role 2's library, let the workers prepare it, then ask questions through `/api/chat` (Role 4 is building the chat interface). Library preparation does not pause for approval. Agent notebook writes require exact-payload approval through `interrupt()`.

Read this alongside the faculty guide. “Implemented” never means an experiment has been completed. This checklist is deliberately candid.

| Guide area | Current implementation | What the team still must demonstrate |
|---|---|---|
| Domain and two signature challenges | Media evidence retrieval; grounded answers with missing information | Faculty agreement; real clips with speech/visual differences and independent timestamp labels |
| Retrieval | Role 2 library: timestamped speech/OCR/visual passages with stable IDs, hybrid keyword + embedding retrieval, context chunks, OpenRouter rerank, strict answerability; model query rewrite in team mode | Label 30+ representative retrieval queries; report before/after Recall@5 on real media (offline fixtures use keyword search only) |
| FastMCP | One MCP layer, three typed servers: knowledge (search/list/read/get passage/inspect source/get frame), validation (verify claims/check source version), actions (publish note); structured retryable errors, per-role allow-lists | Live remote read-server demo and per-tool tests; explain in-process write capabilities |
| LangGraph | Typed state, conditional paths, one repair loop, durable SQLite checkpoints, persistent approval interrupt | Restart/pause demo and failure recovery traces |
| Planning and ReAct | Visible model-generated constrained plan, query decomposition, specialist tool-observation loops and repair; single-agent ReAct baseline | Show live plans and tool traces; confirm faculty accepts bounded loops and a constrained routing graph |
| Multi-agent baseline | Supervisor plus retrieval/writer/verifier roles; fixed/single/team harness, shared limits/models | Same-budget held-out three-repeat comparisons; cost/benefit evidence, not just role names |
| Memory | Working context trimmed to six messages; SQLite-backed LangGraph Store; opt-in preferences and policy | Context summarization if needed; meaningful memory on/off cases; validate retention/deletion limitations |
| Reflexion | Dev-only proposal -> human approve/reject -> applicable lesson retrieval -> frozen snapshots | Real development failures, reviewed/rejected lessons, held-out before/after comparison incl reflection cost |
| Golden evaluation | 60 synthetic fixtures grouped 20 dev/40 held-out; isolated evaluator, metrics and failure accounting | Human review and realistic negative/ambiguous cases; member separation and no tuning on held-out labels |
| Independent judge | Other-family guard; judge invocation and 20-pair calibration template; Cohen kappa calculation | Supply actual human labels and run/calibrate independent judge; no scores are fabricated |
| Security | Local boundary, key isolation, role allow-lists, output scrubbing, gated writes, budgets, heuristic injection filtering | Configure/test optional OpenRouter guard classifier, add realistic multimodal red-team attacks and defenses-off/on metrics; false blocks |
| Human control | Exact payload approval/edit/reject via interrupt, one-use grants, source version recheck, idempotent mock notebook write | Demonstrate changed payload and removed source failing approval |
| API/deployment | One FastAPI server (Role 2 workspace + agents) with event streaming; Compose app/MCP/Prometheus/Grafana, dashboard/alert configuration | Successful clean Docker startup and fired alert (Docker not yet run); media processing on the deployment platform |
| Operations/CI | Reported token/cost fields, latency/tool metrics, one `requirements.txt` plus Role 2's tested constraints, evaluator `--min-recall` gate (no CI pipeline is configured) | Provider-complete cost incl extraction/reflection/embedding; executed CI history; optional richer tracing |
| Required experiments | Runner supports E1 baseline, E2 attacks/clean, E3 playbook, E4 evidence/verification switches | All final comparisons repeated three times, held-out tables, human interpretation and failure examples |
| Submission | README, architecture walkthrough, threat/memory policies, evaluator and checklist | Team-authored final 4–6-page report, experiment/contribution logs, slides and backup recording |

Exact team roles from the guide: Product and evaluation lead; Knowledge, memory and tools engineer; Agents and orchestration engineer; Control, security and deployment engineer. Evaluation ownership must be independent of the person tuning agents/defenses as the guide specifies.

Do not present synthetic smoke results or mocked-provider tests as real-video accuracy. Do not claim all requirements are complete while the evidence and the explicit gaps above remain.

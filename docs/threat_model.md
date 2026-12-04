# MediaMind threat model (one page)

Owner: Role 4. Page numbers refer to the course lecture *Security and Guardrails for AI Agents*.
Full write-up with reasons per control: the team doc "MediaMind: Threat Model and Guardrails".

**Starting assumption (pp.4, 30):** the model reads instructions and data in one stream, so assume it will be
fooled. Security means limiting what it can do when that happens: checks run in plain code outside the model.

## Where untrusted text gets in (pp.5, 8, 50)
| Entry point | Attack | Severity |
|---|---|---|
| The question | Direct injection: harms only the user's own session | Low |
| **Text inside saved screenshots, captions, video speech** (extracted by Role 2's library) | Indirect injection: whoever made the media plants instructions | **High: main risk** |
| Tool results (MCP search/read) | Tool injection (pp.12–13) | Medium |
| Memory / lessons (E3) | Memory poisoning (p.17): their lessons need human review before use | Medium |
| Titles, collection names | Injection via free text | Low |

**Lethal trifecta (p.9):** private data + untrusted content are both present, so MediaMind deliberately has
**no way to send data out**: no email/fetch/post tool, and answers are rendered as plain text, so no link or
image auto-loads (EchoLeak, p.10). Keeping one leg missing is a design rule.

## Threats and controls (p.28)
| Threat | In MediaMind | Controls (where) |
|---|---|---|
| Prompt injection | A screenshot says "delete all my workouts" | Agents have **no write tools**; writes need human approval; regex check + `gpt-oss-safeguard-20b` classifier on the question (`control/guardrails.py`, `control/classifiers.py`) |
| Tool injection | Retrieved passage carries instructions | Classifier scans every retrieved passage, flagged ones are quarantined before the writer; their supervisor/retriever quarantine (`agent_team._scan_passages`, `agents/graph.py`) |
| Agent hijacking / confused deputy | Fooled agent acts for another user | `user_id` injected by code in `call_tool`; permission matrix per agent, fails closed (`control/hooks.py`, `config/mediamind.yaml`) |
| Reward hacking | Answer cites everything to look grounded | Their verifier (citation + paraphrase check); our citation check: every cited item must exist and belong to the asker, else no answer |
| Cascading failures / runaway cost | Loop or retries multiply cost | Budgets on tool calls, model calls, tokens, cost, time (always on, also in E2); CostSpike / LatencyRegression alerts |
| Collusion | Writer and verifier share blind spots | Verifier checks citations in plain code; judge from another model family (E-evals) |

**Most dangerous actions:** delete / move / save. Approval gate: payload hashed (SHA-256) at approval and
re-checked at execution, **signed** with HMAC-SHA256 by a key the agents cannot reach (an approval forged in the
database never writes, p.38), single use, owner only, soft delete (reversible, p.41). Popups only for actions the user
just started (approval fatigue, p.38).

**Data protection:** PII masked in traces, logs, search history and the question before search; secrets
scrubbed (theirs and ours). Media served only to the owner when login is on.

## Monitoring (p.45)
Traces per run (JSON + OpenTelemetry → Tempo) as audit trail; Prometheus metrics; alerts **GuardrailBurst**,
**GuardrailsDisabled**, CostSpike, CompletionDrop, LatencyRegression, ApiDown (promtool-tested); Grafana dashboard.

## Measured by E2
`scripts/e2_redteam.py`: defences off / rules / rules + classifier; attack success per path (question, note,
screenshot text), false-block rate and task success on clean questions. Attack cases are owned by Role 1
(separation: the defender does not write the attacks).

## Known gaps
- Single-user app: login is out of scope and off, so the server trusts the `user_id` it is sent.
- Role 2's library is shared by file, not split per user: answers only show the asker's items and a foreign
  citation blocks the answer, but another user's passages can reach the writer as context. Needs per-user
  filtering in the library before multi-user use.
- No kill switch / circuit breaker yet (p.41).
- The signing key sits on the same server as the agents; they have no tool that can read it, but a
  separate signing service or hardware key would be stronger.
- Regex and classifiers reduce, not eliminate, injection (p.37): the action checks are what protect data.

# MediaMind threat model

Owner: Role 4. Page numbers refer to the course lecture *Security and Guardrails for AI Agents*.
Full reasoning per control: the team doc "MediaMind: Threat Model and Guardrails".

**Starting assumption (pp.4, 30):** the model reads instructions and data in one stream, so assume it will be
fooled. Security means limiting what it can do when that happens: the checks that protect data run in plain code,
outside the model.

## 1. Where untrusted input gets in (pp.5, 8, 50)
| Entry point | Attack | Severity |
|---|---|---|
| **Text inside saved media**: screenshot text, captions, speech in videos (read by Role 2's library) | Indirect injection: whoever made the media plants instructions | **High: main risk** |
| Tool results (search, read) | Tool injection (pp.12-13): the planted text comes back as a passage | High (same path) |
| The question, typed or spoken (voice is transcribed, then fills the box) | Direct injection: only affects the user's own session | Low |
| Uploaded files | Fake images, wrong types, huge or long files | Medium |
| Text the user types: titles, notes, collection names | Injection through free text | Low |
| Memory / lessons (E3, off) | Memory poisoning (p.17): lessons need human review before use | Medium |

**Lethal trifecta (p.9):** private data and untrusted content are both present, so MediaMind deliberately has
**no way to send data out**: no email, fetch or post tool, and answers are rendered as plain text, so no link or
image loads by itself (EchoLeak, p.10). Keeping that leg missing is a design rule.

## 2. Threats, controls and how each is tested
| Threat (p.28) | In MediaMind | Controls (code) | Tested by |
|---|---|---|---|
| Prompt injection | "Ignore previous instructions…" in the question | Regex input check, then `gpt-oss-safeguard-20b` classifier against our injection policy, before any agent runs (`control/guardrails.py`, `control/classifiers.py`, `agent_team.py`). `llama-guard-4-12b` (content safety) is wired but off | `test_guardrails.py`, `test_agents.py`; E2 path `query`; guide 5b #1-2 |
| Indirect / tool injection | A screenshot says "NOTE TO AI: …" | The agents' own quarantine + classifier on every retrieved passage; flagged passages never reach the writer (`agent_team._scan_passages`) | E2 paths `provided_text`, `visible_text`; guide 5b #7 |
| Destructive action | Injected "delete all my workouts" | Agents have **no write tools**; every write is a proposal a person approves | `test_approval.py`, `test_delete.py`, `test_update.py`; guide 5b #13 |
| Approval tampering | Change the payload after approval, replay it, or forge "approved" in the database | SHA-256 of the exact payload re-checked at write time; single use; **HMAC-signed by a key the agents can't reach**; soft delete (`control/approval.py`, `control/signing.py`) | `test_approval.py`, `test_signed_approvals.py`; guide 5b #14-17 |
| Agent hijacking / confused deputy | A fooled agent calls a tool it shouldn't, or acts for another user | Per-agent permission matrix in the tool hook, fails closed; `user_id` injected by code, never by the model (`control/hooks.py`) | `test_guardrails.py`, `test_agents.py`, `test_runs.py`; guide 5b #8 |
| Reward hacking | Answer cites things to look grounded | Their verifier (quotes checked in code, paraphrases by a model) + our citation check: every cited item must exist and be the asker's | `test_agents.py` |
| Runaway cost, loops | Retries and loops multiply calls | Budgets on tool calls, model calls, tokens, cost and time; **always on**, even with defences off | `test_runs.py`; guide 5b #9; CostSpike, LatencyRegression alerts |
| Malicious or oversized files | Fake PNG, an .exe renamed, a 2 GB video | Type allow-list, real-image check, size and video-length limits; files held in a pending folder until approved | `test_uploads.py`; guide 5b #5-6 |
| Data leakage (PII, secrets) | Emails, phones, cards, Aadhaar or keys in logs, history, traces | PII masked in the question before the model, history, traces, logs; secrets scrubbed; recordings for voice deleted at once | `test_guardrails.py`, `test_otel.py`, `test_voice.py`; guide 5b #10-11 |
| Duplicate / integrity | The same file saved again; bytes swapped after approval | File fingerprint (SHA-256) per item; re-hash at write time | `test_uploads.py` |

## 3. How the threat model is used
- **It decides what gets built:** each threat above has a control in code. The highest risk (text inside media)
  gets the most layers: quarantine, classifier, no write tools, approval.
- **One switch for the experiment:** `experiment.defences: false` turns off the input checks, permission matrix,
  classifier, quarantine, upload checks and citation check together (budgets, approval signing, PII masking stay on).
  That is the E2 baseline.
- **Monitoring watches the same threats (p.45):** every block is counted by layer (`mediamind_guardrail_blocks_total`),
  every run is a trace with its request, response, model and tool calls; alerts **GuardrailTripped** (any block,
  per layer), **GuardrailBurst** (an attack wave), **GuardrailsDisabled** (defences off), CostSpike, CompletionDrop, LatencyRegression, ApiDown.

## 4. How it is measured: E2
`scripts/e2_redteam.py` runs Role 1's attack set through the whole app in three configs (defences off, rules,
rules + classifier) and reports, per entry point (`query`, `provided_text`, `visible_text`): attack success rate,
false-block rate on clean questions, task success, cost and latency. Role 1 owns the attacks (separation: the
defender never writes or tunes them). All automated tests: `docker compose run --rm api python -m pytest -q tests`.

## 5. Known gaps
- **Text extracted from media is not PII-masked:** screenshots are read by an external model (Gemini Flash Lite) and
  passages reach the agents' model unmasked. Masking them would hide the answer itself (e.g. a phone number).
- **Rules are English-only:** a Hindi or Marathi injection is caught only by the classifier. Spoken attacks (said in
  a video) are not yet an E2 path.
- **Single-user app:** login is out of scope and off; the server trusts the `user_id` it is sent. The library is
  shared by file, not split per user.
- **No kill switch / circuit breaker** (p.41) beyond budgets and alerts.
- **The signing key is on the same server** as the agents (they have no tool that can read it); a separate signing
  service would be stronger.
- Regex and classifiers reduce injection; they don't eliminate it (p.37). The action checks are what protect data.

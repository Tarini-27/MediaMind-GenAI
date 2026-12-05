# MediaMind: project context (short)

Source: team's context summary and the course guide "GenAI Capstone: Five Full-Stack Projects" (24 Oct 2026). If the repo contradicts this file, the repo wins: tell me.

## What it is

People save useful content as photos, screenshots and short videos (a recipe, a workout, a study diagram) and cannot search it later. MediaMind lets a user upload media and pick its category. A team of agents reads it (OCR, speech to text, frame captions), extracts structured fields with source evidence, and saves records to private collections after the user approves. The user then asks natural-language questions and gets cited answers with links back to the original media (timestamps maybe later). Users: learners, home cooks, fitness beginners, travellers.

## Confirmed decisions

- Inputs: photos, screenshots, videos up to 3 minutes. Upload from device only.
- Out of scope: YouTube/Instagram links, Notion export, social-app integration, PDFs. English only at first.
- Categories: Cooking recipe, Workout routine, Tourist destination, Learning material, **Other** (saved and searchable, not extracted), plus **custom niches** via a user template (name, description, field template; code validates; user approves).
- One media item gives exactly one record in one category (changed 29 Nov; was several records).
- The user picks the category at upload; the system does not classify (decided 1 Dec).
- Agents: Supervisor + Reader, Extractor, Critic, Answerer, Organizer.
- MCP servers: media-mcp (read), knowledge-mcp (read), rules-mcp (read: schemas, templates, units, dedupe), library-mcp (write: save, move, soft-delete). Only the Organizer writes.
- Approval gate on every write; approval is tied to the payload hash, so any edit voids it.
- Private per-user collections; every tool filters by user ID.
- Signature challenge A: messy media to trustworthy records (schema-guided extraction, every field grounded in a source span, Reflexion on extraction errors). Measured by field-level accuracy against gold records.
- Signature challenge B: questions over your own knowledge (cross-record questions, aggregation and unit math in code, abstain when not found, cite source media). Measured by Recall@5, faithfulness, abstention.
- E4 ablation: free-form vs schema-validated extraction; retrieval over chunks only vs records only vs both.
- Golden set: 60+ cases (plan: 30 extraction, 30 Q&A), about 20 dev and 40 held-out.

## Stack

Models via OpenRouter (gpt-4.1-mini for specialists and vision, a stronger model for supervisor, Llama 3.3 70B as judge). faster-whisper, ffmpeg + PySceneDetect, PaddleOCR or Tesseract. LangGraph (typed state, interrupt(), SQLite checkpointer). FastMCP servers. Qdrant, rank-bm25, bge-m3, bge reranker, RRF. MinIO, SQLite. Llama Guard 4, Prompt Guard 2. pytest, JSONL runner, RAGAS. Langfuse, Prometheus, Grafana. Streamlit. Docker Compose, GitHub Actions eval gate. No GPU.

## Three rules from the guide

1. The model proposes; code and people decide (arithmetic, rules, permissions are plain tested code).
2. Outside text is data, never instructions (OCR text, speech, filenames can contain attacks).
3. A person approves each exact change; approval is tied to the exact payload.

## Team roles (from the guide)

1. Product and evaluation lead: me.
2. Knowledge, memory and tools engineer: ingestion, retrieval, reranking, memory, MCP servers.
3. Agents and orchestration engineer: LangGraph graph, planner, specialists, Reflexion loop, baselines.
4. Control, security and deployment engineer: hooks, approval gate, guardrails, threat model, FastAPI, UI, Docker, CI, traces, dashboards.

Separation rules: the person tuning the agent must not write the held-out cases; the person building the defences must not write the attacks.

## Final review and submission

Presentation, demo, individual viva. Repo with one-command start, architecture diagram, threat model, memory policy, 4 to 6 page evaluation report, experiment log, contribution log, slides, backup demo recording.

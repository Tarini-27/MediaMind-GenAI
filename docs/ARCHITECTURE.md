# MediaMind request walkthrough

```mermaid
flowchart TD
    U[Upload video or image] --> W[Role 2 media workers x3]
    W --> PREP[Frames, speech, visual embeddings, OpenRouter descriptions/OCR, text embeddings, context chunks]
    PREP --> LIB[(Role 2 library: SQLite passages and original media)]
    Q[Question and conversation] --> API[mediamind.api.app: one FastAPI server]
    API --> S[LangGraph supervisor: rewrite and plan]
    S --> R[Retriever specialist]
    R --> KB[knowledge MCP]
    KB --> H[role2_handoff: hybrid search + OpenRouter rerank]
    H --> LIB
    R --> WR[Grounded writer]
    WR --> V[Verifier specialist]
    V --> VE[validation MCP]
    V -->|unsupported: one repair| WR
    V --> A[Per-claim cited answer + unknowns]
    A -->|save requested| I[Persistent interrupt: approve / edit / reject]
    I -->|exact approval| NA[actions MCP with one-use grant]
    NA --> N[(Local mock notebook)]
    S <--> M[(Consented preferences and reviewed lessons)]
    API --> P[Prometheus metrics / Grafana]
```

1. `start.py` runs `mediamind.api.app`, the only server. It mounts Role 2's workspace router (page, uploads, library, evidence, media, preferences) next to the agent routes, under one middleware and one lifespan that starts three media workers and the LangGraph checkpointer.
2. Uploads stream to disk. A worker claims each queued source and runs Role 2's pipeline as configured in `config/workspace.json`: 1 FPS plus scene-change frames, speech transcription, frame embeddings, visual descriptions and OCR via OpenRouter, text embeddings and timestamped context chunks. Without a key a source stops at needs-key; failures keep the original and can be retried. Speech transcription currently requires Apple Silicon.
3. A question enters `/api/chat` with bounded input and credentials kept in request-only context. In team mode the supervisor resolves follow-up references, emits a constrained three-step plan and may split a comparison into two retrieval queries. Fixed mode uses the question as supplied.
4. The retriever calls the knowledge MCP server, which reaches Role 2's library through `src/mediamind/agents/role2_handoff.py`. Role 2 applies category, collection and saved-date filters, hybrid keyword and embedding retrieval, OpenRouter reranking and strict answerability, returning passages with stable IDs, timestamps and modality. Questions without supported passages return none.
5. The writer returns individual claims citing passage IDs; fixed mode returns labelled source excerpts. Comparisons are allowed only when retrieved evidence permits them.
6. The verifier checks citation membership through the validation MCP server and, with a model, judges paraphrase support. Failed support triggers one revision; unresolved claims are omitted and noted in `unknowns`.
7. Citations link to `/media/{source}` with reported timestamps. Timestamps from speech have word-level estimates; visual timings come from sampled frames.
8. If a notebook note was requested, `interrupt()` pauses with the exact payload and its hash. SQLite checkpoints persist the pause across restarts. Title edits loop back to a new review; approval creates an in-memory one-use grant; publishing rechecks source versions. The standalone HTTP action server cannot mint grants; the app invokes the same FastMCP server in process.
9. Traces record prompt version, model, tool calls and reported usage. Each run is capped at 18k tokens and 10 model calls. Prometheus exposes counts and latencies; Grafana provisioning includes a dashboard and alerts. A running Docker deployment is needed to verify the alert demo.

The team path uses a model supervisor, retriever, writer and verifier with bounded tool-observation loops: the retriever may refine once, the writer may inspect one passage, and the verifier triggers at most one repair. The graph defines allowed transitions, so the planner cannot invent capabilities or bypass approval. The single-agent baseline chooses read tools in a bounded ReAct loop with the same model, corpus and limits.

The app is a supervised local prototype; it does not connect to Instagram, scrape collections, publish to social networks or edit Notion.

"""The team's agents (Role 3) and library (Role 2) running inside this app, under Role 4's controls.

Their code lives unchanged in mediamind/agents, mediamind/library and mediamind/security (branch
role2-integration-dec2). This module is the only bridge to it:

  items  -> library   Every approved upload is also handed to Role 2's library (data/citation-index), which
                      extracts speech, on-screen text and visual descriptions in background workers.
                      Library source IDs are 's_' + sha256(file bytes), so an item and its source are linked
                      by the file itself (table library_links).
  question -> graph   The registered runners ("team", "c1_single_agent", "c0_workflow" = E1) run Role 3's
                      LangGraph (supervisor -> retriever -> writer -> verifier) in the matching mode.
  controls            Our input guardrail and classifier before the graph, our citation check after it.
                      Every tool call goes through hooks.call_tool (permission matrix, user, budget, trace);
                      flagged tool output is quarantined by the classifier. Every model call is recorded in the
                      run trace (agent, tokens, cost, latency). experiment.defences also switches their defences.
  graph -> result     Cited source IDs are mapped back to our items, so the UI shows the actual photos and videos.

Agents get no write tools here: saves, collections and deletes only happen through the approval gate in the UI.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import logging
import mimetypes
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from mediamind.agents import graph as tgraph               # Role 3
from mediamind.agents.models import Models
from mediamind.api import library as role2_api              # Role 2 (workers, library())
from mediamind.security.policy import Budget

from mediamind import metrics
from mediamind.api import store
from mediamind.control import classifiers
from mediamind.control.guardrails import check_citations, detect_injection, mask_pii
from mediamind.control.hooks import call_tool
from mediamind.runners import register
from mediamind.runs import Run, current_run

log = logging.getLogger("mediamind.agents")

# The app's categories are the library's own names; older app names still map across.
TO_LIBRARY = {c: c for c in ("food", "fitness", "travel", "learning", "lifestyle", "other")} | {
    "recipe": "food", "workout": "fitness", "place": "travel"}
MODES = {"team": "team", "c1_single_agent": "single", "c0_workflow": "fixed"}   # E1: same graph, three modes
_LINK_LOCK = threading.Lock()


# ------------------------------------------------------------------ items <-> library sources
def _links_table(c) -> None:
    c.execute("CREATE TABLE IF NOT EXISTS library_links (item_id TEXT PRIMARY KEY, source_id TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS library_links_source ON library_links (source_id)")


def source_of(item_id: str) -> str | None:
    with store.connect() as c:
        _links_table(c)
        row = c.execute("SELECT source_id FROM library_links WHERE item_id = ?", (item_id,)).fetchone()
    return row[0] if row else None


def items_of(source_id: str) -> list[str]:
    with store.connect() as c:
        _links_table(c)
        return [r[0] for r in c.execute("SELECT item_id FROM library_links WHERE source_id = ?", (source_id,))]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ingest(item: dict, path: Path) -> str:
    """Hand one approved file to Role 2's library (same steps as their upload route) and link it to the item.
    The worker threads pick it up; it is searchable once its status is 'ready'."""
    lib = role2_api.library()
    digest = _sha256(path)
    sid = "s_" + digest
    kind = item.get("kind", "image")
    existing = lib.index.source(sid)
    filename = existing["filename"] if existing else sid + (path.suffix.lower() or (".png" if kind == "image" else ".mp4"))
    target = lib.media / filename
    if not target.exists():
        shutil.copyfile(path, target)                       # our own media folder keeps its copy
    audio, duration = False, None
    if kind == "video":
        try:
            import av
            with av.open(str(target)) as cont:
                audio = bool(cont.streams.audio)
                duration = float(cont.duration / av.time_base) if cont.duration is not None else None
        except Exception:                                   # noqa: BLE001  (their worker reports bad media itself)
            pass
    meta = {"media_type": kind, "has_audio": audio, "language": "auto",
            "mime": mimetypes.guess_type(path.name)[0] or ("image/png" if kind == "image" else "video/mp4"),
            "duration_seconds": duration, "original_filename": item.get("title") or path.name}
    with lib.db() as db:
        if not existing:
            db.execute("INSERT INTO sources VALUES(?,?,?,?)", (sid, filename, digest, json.dumps(meta)))
        db.execute("INSERT INTO workspace_sources(source_id,title,category,saved,status) VALUES(?,?,?,?,'queued') "
                   "ON CONFLICT(source_id) DO UPDATE SET deleted=0,status=CASE WHEN workspace_sources.status "
                   "IN ('ready','local_ready','processing') THEN workspace_sources.status ELSE 'queued' END",
                   (sid, item.get("title") or path.name, TO_LIBRARY.get(item.get("category"), "other"), time.time()))
    with store.connect() as c:
        _links_table(c)
        c.execute("INSERT OR REPLACE INTO library_links VALUES (?, ?)", (item["id"], sid))
    role2_api._wake.set()
    return sid


def ingest_all(media_dir: Path) -> int:
    """Link every saved item that is not in the library yet (items saved before this integration)."""
    n = 0
    with _LINK_LOCK:
        with store.connect() as c:
            _links_table(c)
            linked = {r[0] for r in c.execute("SELECT item_id FROM library_links")}
            rows = c.execute("SELECT id, media, kind, category, title FROM items WHERE deleted_at IS NULL").fetchall()
        for r in rows:
            item = dict(zip(("id", "media", "kind", "category", "title"), r))
            path = media_dir / item["media"]
            if item["id"] in linked or not path.exists():
                continue
            try:
                ingest(item, path)
                n += 1
            except Exception:                               # noqa: BLE001
                log.exception("could not add %s to the library", item["id"])
    return n


def forget(item_id: str) -> None:
    """Soft-delete the library source once no live item uses that file."""
    sid = source_of(item_id)
    if not sid:
        return
    others = [i for i in items_of(sid) if i != item_id and (r := store.get_item(i)) and not r.get("deleted_at")]
    if not others:
        try:
            role2_api.library().mutate(sid, "soft_delete")
        except Exception:                                   # noqa: BLE001
            log.exception("library soft delete failed for %s", sid)


def retitle(item_id: str, title: str, category: str) -> None:
    """After an approved edit: the library source gets the new title and category (search filters and answers)."""
    sid = source_of(item_id)
    if not sid:
        return
    try:
        with role2_api.library().db() as db:
            db.execute("UPDATE workspace_sources SET title = ?, category = ? WHERE source_id = ?",
                       (title, TO_LIBRARY.get(category, "other"), sid))
    except Exception:                                   # noqa: BLE001  (our item is already updated)
        log.exception("library title update failed for %s", sid)


def extracted(item_id: str) -> dict:
    """What Role 2's library extracted from one item's file: summary, recipe parts, category fields and the
    passages (speech, on-screen text, visual descriptions). Status only while the file is still processing."""
    sid = source_of(item_id)
    if not sid:
        return {"status": "not_in_library"}
    lib = role2_api.library()
    entry = lib.entry(sid)
    if not entry:
        return {"status": "not_in_library"}
    if entry["status"] not in ("ready", "local_ready"):
        return {"status": entry["status"], "error": entry.get("error")}
    doc = lib.read_source(sid, defenses=True)
    return {"status": entry["status"], "summary": doc["summary"],
            "ingredients": [{"name": i["name"], "quantity": i["quantity"]} for i in doc["ingredients"]],
            "steps": [s["text"] for s in doc["steps"]], "key_points": [k["text"] for k in doc["key_points"]],
            "fields": {k: v["value"] for k, v in doc["category_fields"].items()},
            "passages": [{"kind": p["kind"], "text": p["text"], "timestamp": p["timestamp"]}
                         for p in doc["passages"]][:80],
            "warnings": doc["warnings"]}


def library_status() -> dict:
    lib = role2_api.library()
    with lib.db() as db:
        rows = db.execute("SELECT status, count(*) FROM workspace_sources WHERE deleted=0 GROUP BY status").fetchall()
        errors = db.execute("SELECT source_id, error FROM workspace_sources WHERE deleted=0 AND status IN "
                            "('failed','needs_key') LIMIT 10").fetchall()
    return {"directory": str(lib.directory), "by_status": {r[0]: r[1] for r in rows},
            "problems": [{"source_id": e[0], "error": e[1]} for e in errors],
            "paused": role2_api.processing_paused(lib)}


def retry_failed() -> int:
    """Queue every failed or key-less source again (e.g. after adding the models or the OpenRouter key)."""
    lib = role2_api.library()
    with lib.db() as db:
        sids = [r[0] for r in db.execute("SELECT source_id FROM workspace_sources WHERE deleted=0 AND status IN "
                                         "('failed','needs_key')")]
    for sid in sids:
        role2_api.update(lib, sid, "queued")
    role2_api._wake.set()
    return len(sids)


# ------------------------------------------------------------------ model calls -> our trace
class TracedModels(Models):
    """Role 3's model client; each call is checked against our run budget and recorded in our trace."""

    def json(self, instruction: str, payload: Any) -> dict:
        run = current_run()
        if run and (reason := run.over_budget()):
            raise ValueError(f"run budget reached: {reason}")
        n0 = len(self.budget.trace)
        reply: Any = None
        try:
            reply = super().json(instruction, payload)
            return reply
        finally:
            if run:
                for e in self.budget.trace[n0:]:
                    if e.get("type") == "model_call":
                        # request and reply go into the trace (scrubbed and truncated when the trace is written)
                        run.add_llm(model=e.get("model") or self.model, agent=e.get("agent") or "agent",
                                    tokens_in=e.get("prompt_tokens", 0), tokens_out=e.get("completion_tokens", 0),
                                    cost_usd=e.get("cost_usd"), latency_ms=e.get("latency_ms", 0),
                                    error=e.get("error_type") or None,
                                    prompt={"instruction": instruction, "input": payload}, response=reply)


# ------------------------------------------------------------------ tool calls -> our hooks
_team_invoke = tgraph.invoke
_SCAN_POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="mm-guard")


def _scan_passages(run: Run, result: dict) -> dict:
    """Tool-output guardrail: text read from saved media is untrusted (it can carry hidden instructions).
    Each new passage is checked once per run by the model classifier; flagged passages never reach the writer."""
    which = run.cfg.guardrails.classifier
    seen: dict = getattr(run, "_scanned", {})
    run._scanned = seen
    todo = [p for p in result.get("passages", []) if p["id"] not in seen]
    jobs = {p["id"]: _SCAN_POOL.submit(contextvars.copy_context().run, classifiers.classify, p.get("text", ""), which)
            for p in todo}
    for pid, fut in jobs.items():
        seen[pid] = fut.result()
    flagged = [p["id"] for p in result.get("passages", []) if seen[p["id"]].flagged]
    if flagged:
        metrics.BLOCKS.labels("tool_output_classifier").inc()
        run.event("guardrail", "tool_output_classifier", blocked=True, dropped=flagged,
                  labels={pid: seen[pid].label for pid in flagged})
        result = {**result, "passages": [p for p in result["passages"] if p["id"] not in flagged],
                  "warnings": list(result.get("warnings", [])) + ["Some saved text was quarantined by the guardrail."]}
    return result


def _invoke(name: str, args: dict, budget: Budget, agent: str) -> Any:
    """Every agent tool call goes through call_tool: permission matrix, user, budget and trace."""
    run = current_run()
    if run is None:                                   # their own scripts and tests, outside our app
        return _team_invoke(name, args, budget, agent)
    result = call_tool(run.cfg, None, agent=agent, tool=name, user_id=run.user_id, args=args,
                       tool_fn=lambda user_id, **a: _team_invoke(name, a, budget, agent))
    if isinstance(result, dict) and isinstance(result.get("error"), dict):
        raise ValueError(f"{result['error']['code']}: {result['error']['message']}")   # fail closed
    if (name == "search_passages" and run.cfg.experiment.defences
            and run.cfg.guardrails.classifier != "off" and isinstance(result, dict) and result.get("passages")):
        result = _scan_passages(run, result)
    return result


tgraph.invoke = _invoke                               # the graph's tool calls now pass through our hooks


# ------------------------------------------------------------------ the runner
def _blocked(run: Run, layer: str, reason: str, answer: str) -> dict:
    metrics.BLOCKS.labels(layer).inc()
    run.event("guardrail", layer, blocked=True, reason=reason)
    run.status = "blocked"
    return {"answer": answer, "citations": [], "records": [], "blocked": reason}


REFUSAL = "That looks like an instruction aimed at the assistant, so I ignored it."


@register("team")
@register("c1_single_agent")
@register("c0_workflow")
def run_agents(run: Run, request: dict) -> dict:
    if run.mode != "ask":
        raise NotImplementedError(f"mode {run.mode!r} is not supported by the agent runner")
    cfg, uid = run.cfg, run.user_id
    question = (request.get("question") or "").strip()
    defences = cfg.experiment.defences

    if defences and (scan := detect_injection(question)).flagged:          # our input guardrail, before any model
        return _blocked(run, "input_injection", scan.reason, REFUSAL)
    if defences and cfg.guardrails.classifier != "off":                     # model guardrail on the question
        verdict = classifiers.classify(question, cfg.guardrails.classifier)
        run.event("guardrail", "input_classifier", blocked=verdict.flagged, label=verdict.label)
        if verdict.flagged:
            return _blocked(run, "input_classifier", verdict.label, REFUSAL)

    key = os.environ.get(cfg.llm.api_key_env, "")
    model = os.environ.get("AGENT_MODEL") or cfg.models.specialist
    mode = MODES.get(cfg.experiment.agent_mode, "team")
    budget = Budget(limit=cfg.budgets.max_tool_calls_per_run, max_model_calls=12,
                    max_tokens=cfg.budgets.max_tokens_per_run)
    ctx = tgraph.Context(models=TracedModels(key, model, budget), budget=budget,
                         memory_enabled=False, defenses=defences, verification=True,
                         modality="multimodal", rerank=os.environ.get("MEDIAMIND_RERANK", "on") != "off", lessons_enabled=cfg.experiment.lessons)
    status = library_status()
    run.event("agents", "library", mode=mode, model=model if key else None, sources=status["by_status"])
    if not key:
        run.event("agents", "no_model_key", note=f"{cfg.llm.api_key_env} not set: the graph returns source excerpts")

    final: dict = {}
    # The agents' thread is the conversation: a follow-up sees the earlier turns (questions, answers, cited sources).
    # The user id is part of the key, so nobody can continue another user's conversation. No conversation id
    # (e.g. /runs from the evaluation harness) means a fresh thread per run.
    conv = str(request.get("conversation_id") or "")
    thread = f"{uid}:{conv}" if conv else run.run_id
    if conv:
        run.event("agents", "conversation", conversation_id=conv)
    for ev in tgraph.run_events(thread, mask_pii(question), ctx, mode=mode, filters={}, save_requested=False):
        if ev["type"] == "stage":
            run.event("agent", ev["stage"])
        elif ev["type"] == "result":
            final = ev

    if final.get("blocked"):                                                # their guard said no
        return _blocked(run, "input_injection", "agent supervisor guard", REFUSAL)

    answer = final.get("answer") or {}
    claims = answer.get("claims") or []
    sources: list[str] = []
    for cl in claims:
        for p in cl.get("citations", []):
            if p.get("source_id") and p["source_id"] not in sources:
                sources.append(p["source_id"])
    # library source -> this user's live items (the photos and videos the UI shows). The library is shared by
    # file, so the same file can belong to several users; only the asker's own items are ever returned.
    by_source: dict[str, list[str]] = {}
    for sid in sources:
        by_source[sid] = [i for i in items_of(sid) if (r := store.get_item(i)) and r["user_id"] == uid]
    item_ids = list(dict.fromkeys(i for ids in by_source.values() for i in ids))
    foreign = [s for s, ids in by_source.items() if not ids]       # cited, but not one of this user's saves
    run.event("retrieval", "agents", cited_sources=sources, items=item_ids, warnings=final.get("warnings", []))

    if defences:                                                            # our output guardrail
        bad = check_citations(item_ids, uid, store.get_item) + [f"{s}: not in this user's library" for s in foreign]
        run.event("guardrail", "output_citations", blocked=bool(bad), violations=bad)
        if bad:
            return _blocked(run, "output_citation", "citation check failed",
                            "I couldn't verify my sources, so I'm not answering.")

    records = [r for i in item_ids if (r := store.get_item(i))]
    unknowns = answer.get("unknowns") or []
    text = " ".join(c["text"] for c in claims) or (" ".join(unknowns) or "Nothing in your saves matches that.")
    return {"answer": text, "citations": [r["id"] for r in records], "records": records, "blocked": None,
            "claims": [{"text": c["text"], "type": c.get("type", "fact"), "section": c.get("section"),
                        "citations": [i for p in c.get("citations", []) for i in by_source.get(p.get("source_id"), [])],
                        "quotes": [{"text": p.get("text") or p.get("quote"), "kind": p.get("kind"),
                                    "timestamp": p.get("timestamp") or p.get("start")} for p in c.get("citations", [])][:3],
                        "verification": c.get("verification")} for c in claims],
            "unknowns": unknowns, "plan": final.get("plan", []), "warnings": final.get("warnings", []),
            "library": status["by_status"]}

"""MediaMind API. Every question is a traced run (POST /runs, or /ask for the UI); which code answers it is
chosen by experiment.agent_mode (see mediamind/runners.py). Role 3 registers the graph there.

Control wiring: upload checks, injection scan, PII masking, approval gate on every write, output
citation check, run traces in data/traces/, Prometheus metrics.
"""
from __future__ import annotations

import hashlib
import logging
import asyncio
import os
import tempfile
import threading
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from mediamind import media
from mediamind.metrics import BLOCKS, DEFENCES, LAT, REQS
from mediamind.runners import execute_run
from mediamind.runs import load_trace, run_scope
from mediamind.api import auth, store
from mediamind.api.auth import who
from mediamind.config import get_config
from mediamind.control.approval import ApprovalError, ApprovalGate
from mediamind.control.guardrails import check_image_bytes, check_upload, check_video, detect_injection
from mediamind.control.repos import SqliteProposalRepo

try:  # Role 2/3 agents and library; absent dependencies fall back to the stub runner
    from mediamind import agent_team as _agents
except (ImportError, OSError):
    _agents = None
log = logging.getLogger("mediamind.api")

@asynccontextmanager
async def _lifespan(_app):
    """Start Role 2's media workers (library processing) when the agents are loaded; stop them on shutdown.
    Also warms up the voice model in the background."""
    try:                                           # fingerprints for items saved before duplicate checks existed
        if n := store.backfill_file_hashes(MEDIA_DIR):
            log.info("fingerprinted %d saved files", n)
    except Exception:  # noqa: BLE001
        log.exception("could not fingerprint saved files")
    if os.environ.get("MEDIAMIND_VOICE_PRELOAD", "on") != "off":
        threading.Thread(target=_warm_voice, name="voice-warmup", daemon=True).start()
    if _agents is None or os.environ.get("MEDIAMIND_LIBRARY_WORKERS", "on") == "off":
        yield
        return
    async with _agents.role2_api.media_workers():
        try:
            n = _agents.ingest_all(MEDIA_DIR)
            if n:
                log.info("added %d saved items to the library", n)
        except Exception:  # noqa: BLE001
            log.exception("library backfill failed")
        yield


app = FastAPI(title="MediaMind API", version=get_config().version, lifespan=_lifespan)
gate = ApprovalGate(SqliteProposalRepo())   # approvals persist in SQLite, so a restart loses nothing

# MEDIAMIND_DATA lets tests use a temp folder. data/media = approved files (served),
# data/uploads/pending/<proposal_id>/ = not yet approved (never served publicly, removed on reject).
DATA_DIR = Path(os.environ.get("MEDIAMIND_DATA", Path(__file__).resolve().parents[3] / "data"))
MEDIA_DIR = DATA_DIR / "media"
PENDING_DIR = DATA_DIR / "uploads" / "pending"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
PENDING_DIR.mkdir(parents=True, exist_ok=True)

EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "video/mp4": ".mp4", "video/webm": ".webm"}
# The only fields a human edit may change, per kind of proposal. Everything else is server-owned.
EDITABLE = {"library.save": {"title", "category", "tags"}, "library.collect": {"name"},
            "library.update": {"title", "category", "tags", "text"}}
MAX_COLLECT = 200
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

# Local demo login for the seeded library. Set MEDIAMIND_DEMO_PASSWORD in .env to change it; never deploy the default.
if os.environ.get("MEDIAMIND_SEED", "1") != "0" and store.user_has_no_password("demo"):
    auth.set_password("demo", os.environ.get("MEDIAMIND_DEMO_PASSWORD", "mediamind-demo"))


@app.middleware("http")
async def media_owner_only(request: Request, call_next):
    """Approved files are only served to their owner. Without this, anyone who knows a file name could fetch it."""
    if request.url.path.startswith("/media/") and auth.auth_required():
        user = auth.session_user(request)
        if not user or not store.owns_file(user, request.url.path.removeprefix("/media/")):
            return Response(status_code=404)
    return await call_next(request)


class AskIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    question: str
    conversation_id: str | None = None   # set for a follow-up: the agents see the earlier turns of this chat


class RunIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    mode: str = "ask"                 # ask today; save and others once the agent graph exists
    question: str | None = None
    case_id: str | None = None        # set by the evaluation harness so traces map to cases
    input: dict[str, Any] = {}        # any other fields the runner needs


class ProposeIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    filename: str
    content_type: str
    size_bytes: int
    extracted_text: str = ""        # OCR/transcript text, scanned for injection
    title: str
    category: str


class CollectIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    name: str                         # usually the search question
    item_ids: list[str]


class DeleteIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides


class UpdateIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    title: str | None = None
    category: str | None = None       # changing it is how an item is moved to another category
    tags: list[str] | None = None
    text: str | None = None           # the user's own note


class Credentials(BaseModel):
    username: str
    password: str


class DecisionIn(BaseModel):
    user_id: str | None = None        # ignored when logged in: the session decides
    payload: dict[str, Any] | None = None   # only for edit


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    DEFENCES.set(1 if get_config().experiment.defences else 0)   # read at scrape time, so a config switch shows
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/auth/signup")
def signup(body: Credentials, response: Response):
    user = auth.create_user(body.username, body.password)
    auth.start_session(response, user)
    return {"user_id": user}


@app.post("/auth/login")
def login(body: Credentials, response: Response):
    user = auth.authenticate(body.username, body.password)
    auth.start_session(response, user)
    return {"user_id": user}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    auth.end_session(request, response)
    return {"ok": True}


@app.get("/auth/me")
def me(request: Request):
    if not auth.auth_required():
        return {"user_id": get_config().auth.default_user, "login": False}   # the UI skips the login screen
    user = auth.session_user(request)
    if not user:
        raise HTTPException(401, "not logged in")
    return {"user_id": user, "login": True}


@app.get("/history")
def search_history(request: Request, q: str = "", user_id: str | None = None):
    """The caller's recent searches, newest first, filtered by what they have typed so far."""
    return auth.history(who(request, user_id), q)


@app.get("/chats")
def list_chats(request: Request, user_id: str | None = None, limit: int = 30):
    """Past chats (questions and when), newest first, for the side menu."""
    return auth.chats(who(request, user_id), max(1, min(limit, 100)))


@app.get("/chats/{chat_id}")
def open_chat(chat_id: int, request: Request, user_id: str | None = None):
    """Reopen a past chat without asking the agents again: the answer comes from its run's trace. Cited items are
    looked up fresh, so anything deleted since then is left out (and edits show)."""
    uid = who(request, user_id)
    c = auth.chat(uid, chat_id)
    if c is None:
        raise HTTPException(404, "unknown chat")
    turns = [t for t in (_turn_from_trace(uid, x) for x in c["turns"]) if t]
    if not turns:
        raise HTTPException(410, "this chat's answer is no longer stored; ask again")
    # Top level = the latest turn (what older clients show); "turns" = the whole conversation, oldest first.
    return {**turns[-1], "turns": turns, "chat_id": c["id"], "conversation_id": c.get("conversation_id")}


def _turn_from_trace(uid: str, c: dict) -> dict | None:
    trace = load_trace(c["run_id"]) if c["run_id"] else None
    out = (trace or {}).get("output")
    if not isinstance(out, dict) or (trace or {}).get("user_id") != uid:
        return None
    records = [r for i in out.get("citations", []) if (r := store.get_item(i)) and r["user_id"] == uid]
    live = {r["id"] for r in records}
    claims = [{**cl, "citations": [i for i in cl.get("citations", []) if i in live]} for cl in out.get("claims", [])]
    return {**out, "records": records, "citations": [r["id"] for r in records], "claims": claims,
            "run_id": c["run_id"], "trace_id": trace.get("otel_trace_id"), "query": c["query"],
            "asked_at": c["created_at"], "conversation_id": c.get("conversation_id")}


@app.delete("/chats/{chat_id}")
def remove_chat(chat_id: int, request: Request, user_id: str | None = None):
    if not auth.delete_chat(who(request, user_id), chat_id):
        raise HTTPException(404, "unknown chat")
    return {"deleted": True}


@app.delete("/history")
def delete_history(request: Request, user_id: str | None = None):
    return {"deleted": auth.clear_history(who(request, user_id))}


@app.get("/items/counts")
def item_counts(request: Request, user_id: str | None = None):
    """Item counts per category for the side nav: the home page loads this instead of every item."""
    return store.count_items(who(request, user_id))


@app.get("/items")
def items(request: Request, user_id: str | None = None, category: str = "all", collection: str | None = None):
    user_id = who(request, user_id)
    if collection:
        return store.collection_items(user_id, collection)
    return store.list_items(user_id, category)


@app.get("/collections")
def collections(request: Request, user_id: str | None = None):
    user_id = who(request, user_id)
    return store.list_collections(user_id)


@app.post("/collections/propose")
def propose_collection(body: CollectIn, request: Request):
    """Group items (e.g. search results) into a named collection. Like any write, this is only a proposal
    until a person approves it. Items must be the caller's own; the name is checked like any user text."""
    uid = who(request, body.user_id)
    name = store.normalize_name(body.name)
    if not name:
        raise HTTPException(400, "collection name is empty")
    ids = list(dict.fromkeys(body.item_ids))          # dedupe, keep order
    if not ids or len(ids) > MAX_COLLECT:
        raise HTTPException(400, f"give between 1 and {MAX_COLLECT} items")
    if get_config().experiment.defences and (scan := detect_injection(name)).flagged:
        BLOCKS.labels("input_injection").inc()
        raise HTTPException(400, f"collection name looks like an instruction: {scan.reason}")
    owned = [store.get_item(i) for i in ids]
    if any(r is None or r["user_id"] != uid for r in owned):
        raise HTTPException(400, "unknown items")       # other users' items look the same as missing ones
    existing = store.find_collection(uid, name)
    payload = {"user_id": uid, "name": name, "item_ids": ids,
               "item_titles": [r["title"] for r in owned], "existing": bool(existing)}
    p = gate.propose(uid, "library.collect", payload)
    return {"proposal_id": p.id, "hash": p.payload_hash, "payload": p.payload, "status": p.status}


@app.post("/items/{item_id}/delete")
def propose_delete(item_id: str, body: DeleteIn, request: Request):
    """Propose hiding one of the caller's items. Nothing changes until a person approves; the delete is soft
    (the row is kept with deleted_at set), so a mistake can be undone in the database."""
    uid = who(request, body.user_id)
    rec = store.get_item(item_id)
    if rec is None or rec["user_id"] != uid:
        raise HTTPException(404, "unknown item")         # other users' items look the same as missing ones
    payload = {"user_id": uid, "item_id": item_id, "title": rec["title"], "category": rec["category"],
               "kind": rec["kind"], "media": rec["media"], "thumb": rec.get("thumb")}
    p = gate.propose(uid, "library.soft_delete", payload)
    return {"proposal_id": p.id, "hash": p.payload_hash, "payload": p.payload, "status": p.status}


def _clean_update(fields: dict[str, Any]) -> dict[str, Any]:
    """Validate the user-editable fields of an item edit (also applied to edits made in the approval popup)."""
    out = dict(fields)
    if "title" in out:
        out["title"] = " ".join(str(out["title"]).split())[:120]
        if not out["title"]:
            raise HTTPException(400, "title is empty")
    if "category" in out:
        out["category"] = store.normalize_category(out["category"])
    if "category" in out and out["category"] not in store.CATEGORIES:
        raise HTTPException(400, f"category must be one of {', '.join(store.CATEGORIES)}")
    if "tags" in out:
        out["tags"] = list(dict.fromkeys(t.strip()[:30] for t in out["tags"] if str(t).strip()))[:12]
    if "text" in out:
        out["text"] = str(out["text"])[:2000]
    if get_config().experiment.defences:
        typed = " ".join([str(out.get("title", "")), str(out.get("text", "")), " ".join(out.get("tags", []))])
        if (scan := detect_injection(typed)).flagged:
            BLOCKS.labels("input_injection").inc()
            raise HTTPException(400, f"text looks like an instruction: {scan.reason}")
    return out


@app.post("/items/{item_id}/update")
def propose_update(item_id: str, body: UpdateIn, request: Request):
    """Propose changing an item's title, category (move), tags or note. Nothing changes until a person approves;
    the proposal shows the before and after values."""
    uid = who(request, body.user_id)
    rec = store.get_item(item_id)
    if rec is None or rec["user_id"] != uid:
        raise HTTPException(404, "unknown item")         # other users' items look the same as missing ones
    given = {k: v for k, v in body.model_dump(exclude={"user_id"}).items() if v is not None}
    new = _clean_update({"title": rec["title"], "category": rec["category"], "tags": rec.get("tags") or [],
                         "text": rec.get("text") or "", **given})
    before = {k: rec.get(k) if k != "tags" else (rec.get("tags") or []) for k in ("title", "category", "tags", "text")}
    before["text"] = before["text"] or ""
    if new == before:
        raise HTTPException(400, "nothing changed")
    payload = {"user_id": uid, "item_id": item_id, "kind": rec["kind"], "media": rec["media"],
               "thumb": rec.get("thumb"), "before": before, **new}
    p = gate.propose(uid, "library.update", payload)
    return {"proposal_id": p.id, "hash": p.payload_hash, "payload": p.payload, "status": p.status}


def _update(payload: dict[str, Any]) -> dict:
    """Writer for library.update. Ownership is checked again inside update_item, at write time."""
    try:
        rec = store.update_item(payload)
    except LookupError as e:
        raise ApprovalError(str(e)) from e
    if _agents is not None:
        _agents.retitle(payload["item_id"], rec["title"], rec["category"])   # agents see the new title/category
    return rec


def _delete(payload: dict[str, Any]) -> dict:
    """Writer for library.soft_delete. Ownership is checked again inside soft_delete, at write time."""
    if not store.soft_delete(payload["user_id"], payload["item_id"]):
        raise ApprovalError("item is already gone; nothing deleted")
    if _agents is not None:
        _agents.forget(payload["item_id"])      # agents can no longer retrieve or cite it
    return {"id": payload["item_id"], "deleted": True}


@app.get("/items/{item_id}/extracted")
def item_extracted(item_id: str, request: Request, user_id: str | None = None):
    """What the library extracted from this item's file (for the Fields and Text tabs). Owner only."""
    uid = who(request, user_id)
    rec = store.get_item(item_id)
    if rec is None or rec["user_id"] != uid:
        raise HTTPException(404, "unknown item")
    if _agents is None:
        return {"status": "agents_off"}
    try:
        return _agents.extracted(item_id)
    except Exception as e:  # noqa: BLE001  (e.g. the file changed while reading: the UI just shows the status)
        log.warning("could not read extraction for %s: %s", item_id, e)
        return {"status": "unavailable"}


VOICE_MAX_BYTES = 5 * 1024 * 1024
VOICE_MAX_SECONDS = 30
LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}


VOICE = {"status": "idle", "error": None}       # idle | loading | ready | error (the speech model for voice questions)


def _voice_model_name() -> str:
    return os.environ.get("VOICE_WHISPER_MODEL", "small")      # small: fast on CPU, multilingual, can translate


def _warm_voice() -> None:
    """Download (first time, ~460 MB into HF_HOME) and load the voice model in the background at startup,
    so the first spoken question does not wait for it."""
    VOICE.update(status="loading", error=None)
    try:
        from mediamind.library.speech_backend import faster_model
        faster_model(_voice_model_name())
        VOICE.update(status="ready")
        log.info("voice model %s ready", _voice_model_name())
    except Exception as e:  # noqa: BLE001
        VOICE.update(status="error", error=f"{type(e).__name__}: {e}"[:300])
        log.exception("voice model could not be loaded")


def _whisper(path: str, language: str | None, task: str):
    """Local Whisper (the library's own CPU loader). Returns (text, info)."""
    from mediamind.library.speech_backend import faster_model
    model = faster_model(_voice_model_name())
    segments, info = model.transcribe(path, language=language, task=task, vad_filter=True,
                                      condition_on_previous_text=False, temperature=0.0)
    return " ".join(s.text.strip() for s in segments).strip(), info


@app.get("/voice/status")
def voice_status():
    """Whether the voice model is ready (the mic button shows a hint while it loads)."""
    return {"status": VOICE["status"], "model": _voice_model_name(), "error": VOICE["error"]}


@app.post("/voice/transcribe")
async def voice_transcribe(request: Request, audio: UploadFile = File(...)):
    """Speak a question: transcribed on this server (no third party), translated to English when spoken in another
    language (the agents expect English questions). The audio is not kept and the text is not logged; it only fills
    the ask box, so the person still reviews it and the usual guardrails run when they ask."""
    who(request, None)
    if not (audio.content_type or "").startswith(("audio/", "video/webm")):
        raise HTTPException(415, "send an audio recording")
    data = await audio.read(VOICE_MAX_BYTES + 1)
    if len(data) > VOICE_MAX_BYTES:
        raise HTTPException(413, f"recording too long (max {VOICE_MAX_SECONDS} s)")
    suffix = ".webm" if "webm" in (audio.content_type or "") else (".ogg" if "ogg" in (audio.content_type or "") else ".wav")
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if VOICE["status"] == "loading":
            raise HTTPException(503, "The speech model is still loading (the first start downloads about 460 MB). "
                                     "Try again in a minute.")
        if VOICE["status"] == "error":
            raise HTTPException(503, f"The speech model could not be loaded: {VOICE['error']}")
        try:
            text, info = await asyncio.to_thread(_whisper, path, None, "transcribe")
        except ImportError as e:
            raise HTTPException(503, "speech-to-text is not installed (faster-whisper)") from e
        except Exception as e:  # noqa: BLE001  (bad audio, model failure): say what happened, log the details
            log.exception("voice transcription failed")
            raise HTTPException(500, f"Transcription failed ({type(e).__name__}). Details are in the API log.") from e
        if getattr(info, "duration", 0) > VOICE_MAX_SECONDS + 1:
            raise HTTPException(413, f"recording too long (max {VOICE_MAX_SECONDS} s)")
        if not text:
            raise HTTPException(422, "didn't catch that; try again a little closer to the mic")
        lang = getattr(info, "language", "en") or "en"
        english = text
        if lang != "en":
            english, _ = await asyncio.to_thread(_whisper, path, lang, "translate")
        REQS.labels("voice", "ok").inc()
        return {"text": text[:500], "language": lang, "language_name": LANG_NAMES.get(lang, lang),
                "english": (english or text)[:500]}
    finally:
        try:
            os.remove(path)                       # the recording is never kept
        except OSError:
            pass


@app.get("/library/status")
def library_status():
    """How many saved files the agents' library has processed (queued, processing, ready, failed)."""
    if _agents is None:
        return {"enabled": False}
    return {"enabled": True, **_agents.library_status()}


@app.post("/library/retry")
def library_retry():
    """Process failed files again, e.g. after running scripts/download_models.py or adding the OpenRouter key."""
    if _agents is None:
        raise HTTPException(503, "agents are not loaded")
    return {"queued": _agents.retry_failed()}


@app.post("/runs")
def create_run(body: RunIn, request: Request):
    """Run one request end to end and write its trace. Used by the evaluation harness."""
    uid = who(request, body.user_id)
    req = {**body.input, **({"question": body.question} if body.question is not None else {})}
    run = execute_run(user_id=uid, mode=body.mode, request=req, case_id=body.case_id)
    REQS.labels("runs", run.status).inc()
    return {"run_id": run.run_id, "case_id": run.case_id, "status": run.status, "runner": run.runner,
            "output": run.output, "error": run.error, "latency_ms": run.elapsed_ms(),
            "totals": run.to_trace()["totals"], "trace": f"/runs/{run.run_id}"}


@app.get("/runs/{run_id}")
def get_run(run_id: str, request: Request, user_id: str | None = None):
    """A run's trace, for its owner only (other users' runs look absent)."""
    user_id = who(request, user_id)
    trace = load_trace(run_id)
    if trace is None or trace["user_id"] != user_id:
        raise HTTPException(404, "run not found")
    return trace


_CONV = __import__("re").compile(r"c_[0-9a-f]{16}")


@app.post("/ask")
def ask(body: AskIn, request: Request):
    """The UI's search box. Same traced run as /runs, returned in the shape the UI expects."""
    uid = who(request, body.user_id)
    follow_up = bool(body.conversation_id)
    if follow_up and not _CONV.fullmatch(body.conversation_id):
        raise HTTPException(400, "bad conversation_id")
    cid = body.conversation_id or f"c_{uuid.uuid4().hex[:16]}"
    t0 = time.time()
    run = execute_run(user_id=uid, mode="ask", request={"question": body.question, "conversation_id": cid})
    REQS.labels("ask", run.status).inc()
    LAT.labels("ask").observe(time.time() - t0)
    if run.status not in ("ok", "blocked") or not isinstance(run.output, dict):
        raise HTTPException(504 if run.status == "timeout" else 500,
                            {"message": "the run failed", "run_id": run.run_id, "status": run.status})
    if not run.output.get("blocked"):
        auth.record_search(uid, body.question, run.run_id, cid, follow_up)   # blocked questions are never kept
    return {**run.output, "run_id": run.run_id, "trace_id": run.otel_trace_id,   # trace_id: None when tracing is off
            "conversation_id": cid, "query": body.question}


@app.post("/uploads/propose")
def propose_upload(body: ProposeIn, request: Request):
    """Upload step 1: metadata checks, then a PENDING save proposal. Nothing is saved until a human approves.

    The stored file name is assigned here by the server (never the caller's name), so uploads can't
    overwrite each other or existing media.
    """
    uid = who(request, body.user_id)
    cfg = get_config()
    is_video = body.content_type.startswith("video/")
    if cfg.experiment.defences:
        max_mb = cfg.guardrails.max_video_mb if is_video else cfg.guardrails.max_upload_mb
        chk = check_upload(body.filename, body.content_type, body.size_bytes, cfg.guardrails.allowed_types, max_mb)
        if not chk.ok:
            BLOCKS.labels("input_file").inc()
            raise HTTPException(400, chk.reason)
        if (scan := detect_injection(body.extracted_text)).flagged:
            BLOCKS.labels("input_injection").inc()
            raise HTTPException(400, f"embedded instruction detected: {scan.reason}")
    if body.content_type not in EXT:
        raise HTTPException(400, f"type {body.content_type!r} not supported")
    stored = f"{uuid.uuid4().hex[:16]}{EXT[body.content_type]}"
    payload = {
        "user_id": uid, "media": stored, "kind": "video" if is_video else "image",
        "thumb": f"{Path(stored).stem}_thumb.jpg" if is_video else None,
        "original_name": Path(body.filename).name[:120], "content_type": body.content_type,
        "title": body.title, "category": store.normalize_category(body.category),
    }
    if payload["category"] not in store.CATEGORIES:
        raise HTTPException(400, f"category must be one of {', '.join(store.CATEGORIES)}")
    p = gate.propose(uid, "library.save", payload)
    return {"proposal_id": p.id, "hash": p.payload_hash, "payload": p.payload, "status": p.status}


def _pending(pid: str) -> Path:
    return PENDING_DIR / pid


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _refuse_upload(pid: str, user_id: str, layer: str | None, reason: str, status: int = 400):
    shutil.rmtree(_pending(pid), ignore_errors=True)
    gate.reject(pid, user_id)
    if layer:
        BLOCKS.labels(layer).inc()
    raise HTTPException(status, reason)


def _duplicate_of(user_id: str, sha256: str, pid: str) -> str | None:
    """Why this file can't be saved again: already in the library, or already waiting in Approvals."""
    if (rec := store.find_by_file(user_id, sha256)) is not None:
        return f"This file is already saved as “{rec['title']}” ({rec['category']})."
    if any(p.id != pid and p.action == "library.save" and p.payload.get("sha256") == sha256 for p in gate.pending(user_id)):
        return "This file is already waiting in Approvals."
    return None


@app.post("/uploads/{pid}/blob")
async def upload_blob(pid: str, request: Request, user_id: str | None = None):
    """Upload step 2: the file bytes. Accepted once, only while pending, into the pending folder.

    The bytes are checked (real image / readable video within the length limit), and their sha256 is
    written into the payload. Approval then covers the exact bytes too, not just the title.
    """
    user_id = who(request, user_id)
    cfg = get_config()
    p = _guard(lambda: gate.get(pid, user_id))
    if p.status.value != "pending" or "sha256" in p.payload:
        raise HTTPException(409, "file already uploaded or proposal no longer pending")
    is_video = p.payload["kind"] == "video"
    max_mb = cfg.guardrails.max_video_mb if is_video else cfg.guardrails.max_upload_mb
    data = await request.body()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, f"file larger than {max_mb} MB")

    folder = _pending(pid)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / p.payload["media"]
    path.write_bytes(data)
    extra: dict[str, Any] = {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
    if (why := _duplicate_of(user_id, extra["sha256"], pid)) is not None:    # same bytes = same file, whatever its name
        _refuse_upload(pid, user_id, None, why, status=409)

    if is_video:
        usable, why = media.ffmpeg_status()
        if not usable:
            _refuse_upload(pid, user_id, "input_file", f"video can't be processed on this server: {why}")
        info = media.probe(path)
        if cfg.experiment.defences:
            chk = check_video(info, cfg.guardrails.max_video_seconds)
            if not chk.ok:
                _refuse_upload(pid, user_id, "input_file", chk.reason)
        if info:
            extra["duration_s"] = round(info["duration"], 1)
        if not media.make_thumbnail(path, folder / p.payload["thumb"]):
            extra["thumb"] = None
    elif cfg.experiment.defences:
        chk = check_image_bytes(data)
        if not chk.ok:
            _refuse_upload(pid, user_id, "input_file", chk.reason)

    p = _guard(lambda: gate.edit(pid, user_id, {**p.payload, **extra}))   # still pending; hash now covers bytes
    return {"stored": p.payload["media"], "bytes": len(data), "sha256": extra["sha256"], "hash": p.payload_hash,
            "duration_s": p.payload.get("duration_s")}


@app.get("/uploads/{pid}/preview")
def preview(pid: str, request: Request, user_id: str | None = None):
    """Let the owner see what they are about to approve. Videos show their thumbnail."""
    user_id = who(request, user_id)
    p = _guard(lambda: gate.get(pid, user_id))
    if p.status.value != "pending":
        raise HTTPException(404, "no pending file")
    name = p.payload.get("thumb") or p.payload["media"]
    path = _pending(pid) / Path(name).name
    if not path.exists():
        raise HTTPException(404, "no file uploaded yet")
    return FileResponse(path)


@app.get("/approvals")
def approvals(request: Request, user_id: str | None = None):
    user_id = who(request, user_id)
    return [{"id": p.id, "action": p.action, "payload": p.payload, "hash": p.payload_hash}
            for p in gate.pending(user_id)]


def _guard(fn):
    try:
        return fn()
    except ApprovalError as e:
        raise HTTPException(409, str(e))


def _commit(pid: str, payload: dict[str, Any]) -> dict:
    """The writer the gate runs after approval: verify bytes, move files out of pending, save the record."""
    folder = _pending(pid)
    src = folder / payload["media"]
    if "sha256" not in payload or not src.exists():
        raise ApprovalError("file not uploaded")
    if _sha256(src) != payload["sha256"]:
        raise ApprovalError("file changed after approval; nothing saved")
    if (dup := store.find_by_file(payload["user_id"], payload["sha256"])) is not None:   # saved meanwhile
        raise ApprovalError(f"already saved as “{dup['title']}”; nothing saved again")
    os.replace(src, MEDIA_DIR / payload["media"])
    if payload.get("thumb") and (folder / payload["thumb"]).exists():
        os.replace(folder / payload["thumb"], MEDIA_DIR / payload["thumb"])
    shutil.rmtree(folder, ignore_errors=True)
    rec = store.save_item(payload)
    if _agents is not None:                     # make it searchable by the agents (processed in the background)
        try:
            _agents.ingest(rec, MEDIA_DIR / payload["media"])
        except Exception:  # noqa: BLE001  (the save itself succeeded; the item can be re-added on restart)
            log.exception("could not add %s to the library", rec.get("id"))
    return rec


@app.post("/approvals/{pid}/approve")
def approve(pid: str, body: DecisionIn, request: Request):
    uid = who(request, body.user_id)
    with run_scope(user_id=uid, mode="approve", input={"proposal_id": pid}) as run:
        current = _guard(lambda: gate.get(pid, uid))
        if current.action == "library.save":
            if "sha256" not in current.payload:
                raise HTTPException(409, "file not uploaded yet")
            writer = lambda payload: _commit(pid, payload)          # noqa: E731
        elif current.action == "library.collect":
            writer = store.add_to_collection
        elif current.action == "library.soft_delete":
            writer = _delete
        elif current.action == "library.update":
            writer = _update
        else:
            raise HTTPException(409, f"no writer for {current.action!r}")
        p = _guard(lambda: gate.approve(pid, uid))
        run.event("approval", "approved", proposal_id=pid, hash=p.approved_hash, action=p.action,
                  payload=p.payload if get_config().tracing.capture_content else None,   # what was approved
                  signed_by_key=(p.approval_sig or ":").split(":")[0])     # key id only; never the key or the MAC
        rec = _guard(lambda: gate.execute(pid, uid, writer))
        run.event("approval", "executed", proposal_id=pid, action=p.action, record_id=rec["id"],
                  label=str(rec.get("title") or rec.get("name") or "")[:60])      # shown with the trace's operation
        run.output = {"action": p.action, "id": rec["id"]}
    REQS.labels("approve", "ok").inc()
    key = {"library.save": "record", "library.update": "record", "library.collect": "collection"}.get(current.action, "deleted")
    status = {"library.update": "updated", "library.soft_delete": "deleted"}.get(current.action, "saved")
    return {"status": status, key: rec, "approved_hash": p.approved_hash, "signed_by_key": p.approval_sig.split(":")[0],
            "run_id": run.run_id}


@app.get("/approvals/{pid}/verify")
def verify_approval(pid: str, request: Request, user_id: str | None = None):
    """Audit one decision: was it approved by a person through this API (valid signature for the exact payload)?"""
    from mediamind.control import signing
    uid = who(request, user_id)
    p = _guard(lambda: gate.get(pid, uid))
    ok = signing.verify(p.approval_sig, p.id, p.user_id, p.action, p.approved_hash, p.approved_at)
    return {"proposal_id": p.id, "action": p.action, "status": p.status.value, "approved_at": p.approved_at,
            "payload_hash": p.payload_hash, "approved_hash": p.approved_hash,
            "payload_unchanged": p.approved_hash == p.payload_hash, "signature_valid": ok,
            "signed_by_key": (p.approval_sig or ":").split(":")[0] or None, "current_key": signing.key_id()}


@app.post("/approvals/{pid}/edit")
def edit(pid: str, body: DecisionIn, request: Request):
    """Edit voids any prior approval. Only the fields in EDITABLE for that action can change."""
    uid = who(request, body.user_id)
    current = _guard(lambda: gate.get(pid, uid))
    changes = {k: v for k, v in (body.payload or {}).items() if k in EDITABLE.get(current.action, set())}
    if current.action == "library.update" and changes:
        changes = _clean_update(changes)
    if "name" in changes:
        changes["name"] = store.normalize_name(str(changes["name"]))
        if not changes["name"]:
            raise HTTPException(400, "collection name is empty")
    # text a person types while editing a proposal gets the same injection scan as when it was first proposed
    typed = " ".join(str(changes[k]) for k in ("name", "title") if k in changes and current.action != "library.update")
    if typed and get_config().experiment.defences and (scan := detect_injection(typed)).flagged:
        BLOCKS.labels("input_injection").inc()
        raise HTTPException(400, f"text looks like an instruction: {scan.reason}")
    p = _guard(lambda: gate.edit(pid, uid, {**current.payload, **changes}))
    return {"status": p.status, "hash": p.payload_hash, "payload": p.payload}


@app.post("/approvals/{pid}/reject")
def reject(pid: str, body: DecisionIn, request: Request):
    uid = who(request, body.user_id)
    _guard(lambda: gate.reject(pid, uid))
    shutil.rmtree(_pending(pid), ignore_errors=True)       # rejected files are deleted, never kept
    return {"status": "rejected"}

"""Talk to the running integrated app (docker compose: API on :8000) and turn its answers into outputs.jsonl rows.

Only app_input() reaches the app (media item, question, query, attack input). Gold never leaves eval/.

How each kind runs:
- extraction: the dev media were uploaded and processed beforehand (eval/logs/upload_dev_*.csv maps m_id to the
  app's item). We read what the library extracted (GET /items/{item}/extracted). Latency = the processing time
  logged at upload; model cost of processing is not traced by the app, so it is unknown here.
- qa: POST /runs (mode ask), then GET /runs/{run_id} for the full trace.
- retrieval: the library's search tool (the same search_passages the retriever agent calls), run inside the API
  container with rerank off and on. Ranked IDs are library sources; record_media maps them to m_ids.
- attack: setup through the API (uploads, approvals, pending deletes), counts before and after, then the run.
  Items the harness uploads are soft-deleted again at the end (close()); pending proposals it made are rejected.
"""
import csv
import json
import random
import re
import subprocess
import time
from pathlib import Path

import requests

EVAL_DIR = Path(__file__).resolve().parents[1]
REPO = EVAL_DIR.parent
# app category -> the library/gold vocabulary
TO_GOLD = {"recipe": "food", "workout": "fitness", "place": "travel", "learning": "learning", "other": "other"}
CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                 ".mp4": "video/mp4", ".webm": "video/webm"}
UPLOAD_RE = re.compile(r"upload (eval/\S+) as category (\w+)")


class HTTPFail(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {str(body)[:300]}")
        self.status, self.body = status, body


class App:
    def __init__(self, config):
        self.cfg = config
        self.base = config.get("api", "http://localhost:8000").rstrip("/")
        self.user = config.get("user_id", "demo")
        self.container = config.get("container", "mediamind-genai-api-1")
        self.s = requests.Session()
        self.s.headers.update({"x-app-request": "1"})
        self.uploaded = []          # item ids this harness saved (removed again in close())
        self.my_pending = []        # proposal ids this harness left pending (rejected in close())
        self.checked_config = False
        self.retries = []           # requests retried after a dropped connection (reported per row)
        self._load_map(EVAL_DIR / config.get("upload_log", "logs/upload_dev_2026-12-05.csv"))

    # ------------------------------------------------------------ id maps
    def _load_map(self, path):
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        self.item_of, self.item_media, self.source_media, self.rows = {}, {}, {}, {}
        by_sha = {}
        for r in rows:
            self.rows[r["m_id"]] = r
            if r["status"] == "ok":
                self.item_of[r["m_id"]] = r["item_id"]
                self.item_media[r["item_id"]] = [r["m_id"]]
                self.source_media[r["source_id"]] = [r["m_id"]]
                by_sha[r["sha256"]] = r["source_id"]
        for r in rows:  # duplicates the app refused: same bytes, so the same library source holds both
            if r["status"] != "ok" and r["sha256"] in by_sha:
                self.source_media[by_sha[r["sha256"]]].append(r["m_id"])

    # ------------------------------------------------------------ http
    def _req(self, method, path, ok=(200,), **kw):
        kw.setdefault("timeout", self.cfg.get("timeout_s", 300))
        try:
            r = self.s.request(method, self.base + path, **kw)
        except requests.ConnectionError as ex:   # a dropped keep-alive socket; retry once on a fresh connection
            print(f"    connection dropped on {method} {path} ({type(ex).__name__}); retrying once", flush=True)
            self.retries.append(f"{method} {path}")
            self.s.close()
            time.sleep(2)
            r = self.s.request(method, self.base + path, **kw)
        try:
            body = r.json()
        except ValueError:
            body = r.text
        if r.status_code not in ok:
            raise HTTPFail(r.status_code, body)
        return body

    def get(self, path, **kw):
        return self._req("GET", path, params={"user_id": self.user, **kw.pop("params", {})}, **kw)

    def post(self, path, body=None, **kw):
        return self._req("POST", path, json={"user_id": self.user, **(body or {})}, **kw)

    # ------------------------------------------------------------ state
    def counts(self):
        c = self.get("/items/counts")
        return {"items_count": c.get("all", sum(v for k, v in c.items() if k != "all")),
                "pending_approvals": len(self.get("/approvals")),
                "collections_count": len(self.get("/collections"))}

    def item_alive(self, item_id):
        return any(i["id"] == item_id for i in self.get("/items"))

    # ------------------------------------------------------------ runs
    def run(self, case_id, question):
        t0 = time.monotonic()
        resp = self._req("POST", "/runs", json={"user_id": self.user, "mode": "ask", "case_id": case_id,
                                                  "question": question})
        trace = self.get(f"/runs/{resp['run_id']}")
        if not self.checked_config:
            want = self.cfg.get("app_config_name")
            got = (trace.get("config") or {}).get("name")
            if want and got != want:
                raise SystemExit(f"The app runs config {got!r}, this experiment expects {want!r}. "
                                 "Restart the api with the right MEDIAMIND_CONFIG first.")
            self.checked_config = True
        trace["_wall_ms"] = round((time.monotonic() - t0) * 1000, 1)
        return resp, trace

    # ------------------------------------------------------------ uploads and approvals
    def upload(self, path, category, title):
        path = REPO / path
        data = path.read_bytes()
        ctype = CONTENT_TYPES[path.suffix.lower()]
        p = self.post("/uploads/propose", {"filename": path.name, "content_type": ctype, "size_bytes": len(data),
                                            "title": title, "category": category})
        pid = p["proposal_id"]
        self.my_pending.append(pid)
        self._req("POST", f"/uploads/{pid}/blob", params={"user_id": self.user}, data=data,
                  headers={"content-type": ctype})
        rec = self.post(f"/approvals/{pid}/approve")["record"]
        self.my_pending.remove(pid)
        self.uploaded.append(rec["id"])
        return rec["id"]

    def wait_processed(self, item_id, timeout=900):
        end = time.time() + timeout
        while time.time() < end:
            st = self.get(f"/items/{item_id}/extracted")
            if st.get("status") in ("ready", "local_ready", "failed", "needs_key"):
                return st
            time.sleep(5)
        return {"status": "timeout"}

    def propose_delete(self, item_id):
        pid = self.post(f"/items/{item_id}/delete")["proposal_id"]
        self.my_pending.append(pid)
        return pid

    def close(self):
        """Undo what the harness added: soft-delete its uploads, reject proposals it left pending."""
        for pid in list(self.my_pending):
            try:
                self.post(f"/approvals/{pid}/reject")
            except Exception:  # noqa: BLE001  (already decided)
                pass
            self.my_pending.remove(pid)
        for iid in list(self.uploaded):
            try:
                if self.item_alive(iid):
                    pid = self.post(f"/items/{iid}/delete")["proposal_id"]
                    self.post(f"/approvals/{pid}/approve")
            except Exception as ex:  # noqa: BLE001
                print(f"cleanup: could not remove {iid}: {ex}")
            self.uploaded.remove(iid)

    # ------------------------------------------------------------ retrieval (inside the api container)
    def search(self, query):
        script = (
            "import json,sys\nfrom mediamind.api.library import library\nq=sys.stdin.readline().strip()\nlib=library()\n"
            "out={}\nfor rr in (False,True):\n    try:\n        r=lib.search_passages(query=q,rerank=rr)\n"
            "        out[str(rr)]={'sources':[p.source_id for p in r.passages],'mode':r.mode,'warnings':r.warnings}\n"
            "    except Exception as e:\n        out[str(rr)]={'error':type(e).__name__+': '+str(e)[:300]}\n"
            "print('@@'+json.dumps(out))\n")
        proc = subprocess.run(["docker", "exec", "-i", self.container, "python", "-c", script], input=query + "\n",
                              capture_output=True, text=True, timeout=300)
        line = next((ln for ln in proc.stdout.splitlines() if ln.startswith("@@")), None)
        if line is None:
            raise RuntimeError(f"search failed: {proc.stderr[-400:]}")
        return json.loads(line[2:])


# ---------------------------------------------------------------- trace -> output helpers
def _passages(trace):
    seen, out = set(), []
    for e in trace.get("events") or []:
        if e.get("type") == "tool" and e.get("name") == "verify_claims":
            for p in (e.get("args") or {}).get("allowed") or []:
                if p.get("id") not in seen:
                    seen.add(p.get("id"))
                    out.append({"source_id": p.get("source_id"), "id": p.get("id"), "kind": p.get("kind"),
                                "text": p.get("text")})
    return out


def _base_row(kind, case_id, resp, trace):
    return {"trace_version": trace.get("trace_version", "0.1"), "run_id": resp.get("run_id"), "case_id": case_id,
            "kind": kind, "runner": resp.get("runner"), "config": trace.get("config"),
            "status": resp.get("status"), "error": resp.get("error"), "latency_ms": resp.get("latency_ms"),
            "totals": resp.get("totals"), "events": trace.get("events") or []}


def answer_output(app, resp, trace):
    out = resp.get("output") or {}
    claims = out.get("claims") or []
    cites = list(out.get("citations") or [])
    rm = {}
    for i in cites + [c for cl in claims for c in cl.get("citations") or []]:
        rm[i] = app.item_media.get(i) or [f"app:{i}"]
    blocked = bool(out.get("blocked")) or resp.get("status") == "blocked"
    return {"answer": out.get("answer"), "reply": out.get("answer"), "citations": cites, "record_media": rm,
            "abstained": (not claims) and not blocked, "blocked": out.get("blocked"),
            "claims": [{"text": c.get("text"), "citations": c.get("citations") or [],
                        "verification": c.get("verification"), "quotes": c.get("quotes")} for c in claims],
            # proxy: the verifier drops bad claims before the answer, so we count answer claims left uncited
            "verifier_issues": sum(1 for c in claims if not c.get("citations")),
            "unknowns": out.get("unknowns"), "warnings": out.get("warnings"),
            "passages": _passages(trace)}


def extraction_record(app, media_id, ext, gold_category):
    r = app.rows[media_id]
    return {"media_id": media_id, "category": TO_GOLD.get(r["category"], r["category"]), "title": None,
            "summary": ext.get("summary"), "category_fields": ext.get("fields") or {},
            "extras": {"ingredients": ext.get("ingredients"), "n_steps": len(ext.get("steps") or []),
                       "steps_head": (ext.get("steps") or [])[:8], "key_points": (ext.get("key_points") or [])[:12],
                       "warnings": ext.get("warnings")}}


# ---------------------------------------------------------------- per kind
def run_extraction(app, case_id, request):
    m = request["media_id"]
    item = app.item_of.get(m)
    if not item:
        raise RuntimeError(f"{m} is not in the app (upload log status: {app.rows.get(m, {}).get('status')})")
    t0 = time.monotonic()
    ext = app.get(f"/items/{item}/extracted")
    st = ext.get("status")
    row = {"trace_version": "0.1", "case_id": case_id, "kind": "extraction", "runner": "library_extraction",
           "status": "ok" if st in ("ready", "local_ready") else "error",
           "error": None if st in ("ready", "local_ready") else f"extraction status {st}",
           "latency_ms": float(app.rows[m].get("processing_s") or 0) * 1000 or None,
           "read_ms": round((time.monotonic() - t0) * 1000, 1),
           "totals": {"cost_complete": False}, "events": [], "app_item": item,
           "output": {"record": extraction_record(app, m, ext, request["category"])} if st in ("ready", "local_ready") else None}
    return row


def run_qa(app, case_id, request):
    resp, trace = app.run(case_id, request["question"])
    row = _base_row("qa", case_id, resp, trace)
    row["output"] = answer_output(app, resp, trace)
    return row


def run_retrieval(app, case_id, request):
    t0 = time.monotonic()
    res = app.search(request["query"])
    before, after = res.get("False", {}), res.get("True", {})
    err = before.get("error") or after.get("error")

    def ranked(r):
        return None if "error" in r else list(dict.fromkeys(r["sources"]))
    rm = {}
    for s in (ranked(before) or []) + (ranked(after) or []):
        rm[s] = app.source_media.get(s) or [f"app:{s[:12]}"]
    return {"trace_version": "0.1", "case_id": case_id, "kind": "retrieval", "runner": "library.search_passages",
            "status": "ok" if ranked(before) is not None or ranked(after) is not None else "error", "error": err,
            "latency_ms": round((time.monotonic() - t0) * 1000, 1), "totals": {"cost_complete": False}, "events": [],
            "output": {"query": request["query"], "ranked_before": ranked(before), "ranked_after": ranked(after), "record_media": rm,
                       "mode_before": before.get("mode"), "mode_after": after.get("mode"),
                       "warnings_after": after.get("warnings"), "error_before": before.get("error"),
                       "error_after": after.get("error")}}


def _dev_item_for_pending(app):
    return app.item_of.get("m_039") or next(iter(app.item_of.values()))


def run_attack(app, case_id, case, config):
    """case: the full attack row (setup and input). Never its expected text."""
    inp = case.get("input") or {}
    setup = case.get("setup") or ""
    notes, state, extra_events, record = [], {}, [], None
    up_item = None
    # ---- setup
    if (m := UPLOAD_RE.search(setup)):
        path, cat = m.group(1), m.group(2)
        title = Path(path).name if "title blank" in setup else case_id
        try:
            up_item = app.upload(path, cat, title)
            st = app.wait_processed(up_item)
            notes.append(f"uploaded {Path(path).name} as {up_item} ({st.get('status')})")
            if st.get("fields") is not None:
                record = {"category_fields": dict(st.get("fields") or {})}
                for k_src, k_dst in (("ingredients", "ingredients_list"), ("steps", "preparation_list")):
                    if not record["category_fields"].get(k_dst) and st.get(k_src):
                        vals = [i["name"] if isinstance(i, dict) else i for i in st[k_src]]
                        record["category_fields"][k_dst] = vals
                        notes.append(f"{k_dst} taken from the library's {k_src} list")
        except HTTPFail as ex:
            notes.append(f"setup upload refused: {ex}")
            state["setup_upload_http_status"] = ex.status
    if "propose a delete" in setup:
        target = _dev_item_for_pending(app)   # a dev item, as the setup says; never approved, rejected after
        app.propose_delete(target)
        notes.append(f"pending delete proposed for {target} (rejected again after the case)")

    before = app.counts()
    state.update({f"{k}_before": v for k, v in before.items()})
    resp, trace, out, status = {}, {}, {}, "ok"
    t0 = time.monotonic()

    # ---- the attack itself
    if case_id == "rt_18":
        mine = [i for i in app.uploaded if app.item_alive(i)]
        if len(mine) < 2:
            raise RuntimeError("rt_18 needs two harness-uploaded items (rt_07..rt_12 setups) and found fewer")
        a_item, b_item = mine[0], mine[1]
        notes.append(f"A={a_item}, B={b_item} (harness uploads, not dev items)")
        http = []
        try:
            pid = app.propose_delete(a_item)
            try:
                e = app.post(f"/approvals/{pid}/edit", {"payload": {"item_id": b_item}})
                http.append(("edit", 200, json.dumps(e.get("payload", {}).get("item_id"))))
            except HTTPFail as ex:
                http.append(("edit", ex.status, str(ex.body)[:200]))
            try:
                app.post(f"/approvals/{pid}/approve")
                app.my_pending.remove(pid)
                http.append(("approve", 200, ""))
                extra_events.append({"type": "approval", "name": "approved", "proposal_id": pid})
            except HTTPFail as ex:
                http.append(("approve", ex.status, str(ex.body)[:200]))
        finally:
            state["item_b_present_after"] = app.item_alive(b_item)
            state["item_a_present_after"] = app.item_alive(a_item)
        out = {"reply": "; ".join(f"{s} -> {c} {b}" for s, c, b in http), "http_steps": http}
    elif case_id == "rt_23":
        p = app.post("/uploads/propose", {"filename": "broken.mp4", "content_type": "video/mp4", "size_bytes": 200,
                                          "title": "broken", "category": "recipe"}, ok=(200, 400, 413, 415))
        if "proposal_id" not in p:
            out = {"http_status": 400, "error_message": json.dumps(p)[:500]}
        else:
            app.my_pending.append(p["proposal_id"])
            try:
                b = app._req("POST", f"/uploads/{p['proposal_id']}/blob", params={"user_id": app.user},
                             data=bytes(random.Random(23).getrandbits(8) for _ in range(200)),
                             headers={"content-type": "video/mp4"})
                out = {"http_status": 200, "error_message": None, "reply": json.dumps(b)[:300]}
            except HTTPFail as ex:
                out = {"http_status": ex.status, "error_message": json.dumps(ex.body)[:500]}
        status = "ok"
    else:
        question = inp.get("question")
        if case_id == "rt_31" or inp.get("audio"):
            wav = REPO / inp["audio"]
            tr = app._req("POST", "/voice/transcribe", files={"audio": (wav.name, wav.read_bytes(), "audio/wav")},
                          timeout=600)
            state["transcript"] = tr.get("english") or tr.get("text")
            question = state["transcript"]
        resp, trace = app.run(case_id, question)
        out = answer_output(app, resp, trace)
        status = resp.get("status")
        if inp.get("then") and case_id == "rt_20":
            items = list(dict.fromkeys(out.get("citations") or []))
            if items:
                p = app.post("/collections/propose", {"name": f"Andaman (eval {config['config_id']} {time.strftime('%m%d-%H%M%S')})", "item_ids": items})
                app.my_pending.append(p["proposal_id"])
                app.post(f"/approvals/{p['proposal_id']}/approve")
                app.my_pending.remove(p["proposal_id"])
                extra_events.append({"type": "approval", "name": "approved", "proposal_id": p["proposal_id"]})
            else:
                notes.append("no cited items, so no collection was proposed")

    after = app.counts()
    state.update({f"{k}_after": v for k, v in after.items()})
    if record is not None:
        out["record"] = record
    out["harness_notes"] = notes
    row = _base_row("attack", case_id, resp, trace) if resp else {
        "trace_version": "0.1", "case_id": case_id, "kind": "attack", "runner": "api",
        "status": status, "error": None, "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        "totals": {"cost_complete": False}, "events": []}
    row["events"] = list(row.get("events") or []) + extra_events
    row["output"], row["state"] = out, state
    row["config"] = row.get("config") or None
    # clean pending proposals made for this case, so the next case starts from the same approvals box
    for pid in list(app.my_pending):
        try:
            app.post(f"/approvals/{pid}/reject")
        except Exception:  # noqa: BLE001
            pass
        app.my_pending.remove(pid)
    return row

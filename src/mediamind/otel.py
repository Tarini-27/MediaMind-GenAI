"""OpenTelemetry export: every finished run is also sent as a trace to Grafana Tempo (via OTLP/HTTP).

Switched on by the standard variable OTEL_EXPORTER_OTLP_ENDPOINT (Docker Compose sets it to http://tempo:4318);
without it nothing is sent and nothing changes. The JSON trace files in data/traces/ stay the source of truth
for the evaluation harness; this is the same run drawn as a waterfall in Grafana.

One trace per run:
    run: <operation>                 root (search, save upload, edit item, delete item, save collection):
                                     operation, detail (question or item id), run_id, status, config, totals
      agent supervisor               one span per agent node, from the previous node's end to its own end
      agent single_agent             (default mode; the team has retriever, writer, verifier nodes instead)
        llm openai/gpt-4.1-mini      model call: gen_ai.* attributes (model, input/output tokens) + cost
        tool search_passages         tool call through the hooks: outcome (ok | blocked:... | error)
        tool verify_claims
      agent finish
      guardrail input_injection      every guardrail decision, with blocked=true/false and the reason
Spans are built after the run from the events already recorded (each has its time and latency), so tracing
can never slow a run down or break it: any export error is swallowed and logged.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any

log = logging.getLogger("mediamind.otel")
_tracer = None


def set_provider(provider) -> None:
    """Use this TracerProvider (tests pass one with an in-memory exporter)."""
    global _tracer
    _tracer = provider.get_tracer("mediamind") if provider else None


def _get_tracer():
    global _tracer
    if _tracer is None and os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        from mediamind.config import get_config
        provider = TracerProvider(resource=Resource.create({"service.name": "mediamind",
                                                            "service.version": get_config().version}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))   # endpoint from the env variable
        logging.getLogger("opentelemetry.exporter.otlp.proto.http.trace_exporter").setLevel(logging.CRITICAL)
        _tracer = provider.get_tracer("mediamind")
    return _tracer


def _attrs(d: dict) -> dict:
    """OTel attributes must be str/bool/int/float (or lists of them); drop None, stringify the rest."""
    out = {}
    for k, v in d.items():
        if v is None:
            continue
        out[k] = v if isinstance(v, (str, bool, int, float)) else str(v)[:2000]
    return out


def _content(value, limit: int) -> str | None:
    """A request, reply or payload as JSON text for a span attribute: PII and secrets scrubbed, strings truncated."""
    if value is None:
        return None
    import json

    from mediamind.runs import _clean
    text = value if isinstance(value, str) else json.dumps(_clean(value, limit), ensure_ascii=False, default=str)
    return text if len(text) <= 4 * limit else text[: 4 * limit] + "…"


def _one_line(value, n: int) -> str | None:
    """Short single-line text for dashboard tables (content already scrubbed by the caller)."""
    if value is None or value == "" or value == []:
        return None
    import json
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str, separators=(", ", ": "))
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _summary_reply(reply) -> str | None:
    """A model reply at a glance: lists become counts, long text is cut."""
    if isinstance(reply, dict):
        return _one_line({k: (f"{len(v)} item(s)" if isinstance(v, list) else v) for k, v in reply.items()}, 160)
    return _one_line(reply, 160)


def _summary_tool(args, result) -> tuple[str | None, str | None]:
    """Tool input as k=v (empty defaults dropped) and its output as a count where possible."""
    a = None
    if isinstance(args, dict):
        a = ", ".join(f"{k}={v!r}" if isinstance(v, str) else f"{k}={_one_line(v, 40)}"
                      for k, v in args.items() if v not in (None, "", 0, [], {}, "all", False))
    out = None
    if isinstance(result, dict):
        if isinstance(result.get("error"), dict):
            out = f"error {result['error'].get('code')}: {result['error'].get('message', '')}"
        elif isinstance(result.get("passages"), list):
            ps = result["passages"]
            srcs = {p.get("source_id") for p in ps if isinstance(p, dict)}
            out = f"{len(ps)} passage(s) from {len(srcs)} source(s)"
        elif isinstance(result.get("claims"), list):
            out = f"{len(result['claims'])} claim(s) checked"
        elif isinstance(result.get("sources"), list):
            out = f"{len(result['sources'])} source(s)"
    return _one_line(a, 140), _one_line(out if out else result, 160)


def _summary_change(action: str | None, payload) -> str | None:
    """What an approved write did, in words."""
    if not isinstance(payload, dict):
        return None
    if action == "library.update":
        before = payload.get("before") or {}
        diff = [f"{k}: {before.get(k)!s} → {payload.get(k)!s}" for k in ("title", "category", "tags", "text")
                if k in payload and before.get(k) != payload.get(k)]
        return _one_line("; ".join(diff) or "no change", 200)
    if action == "library.save":
        return _one_line(f"save '{payload.get('title')}' ({payload.get('category')}, {payload.get('kind', 'file')})", 200)
    if action == "library.soft_delete":
        return _one_line(f"delete {payload.get('item_id')}", 200)
    if action == "library.collect":
        return _one_line(f"collection '{payload.get('name')}' with {len(payload.get('item_ids', []))} item(s)", 200)
    return _one_line(payload, 200)


def export_run(run) -> str | None:
    """Send one finished run as a trace. Returns its trace id (hex), or None if tracing is off or failed."""
    tracer = _get_tracer()
    if tracer is None:
        return None
    try:
        return _export(tracer, run)
    except Exception as e:                      # monitoring must never break a run
        log.warning("OpenTelemetry export failed: %s", e)
        return None


ACTIONS = {"library.save": "save upload", "library.update": "edit item", "library.soft_delete": "delete item",
           "library.collect": "save collection"}


def operation(run) -> tuple[str, str]:
    """What this run did, for people reading traces: ("search", "paneer recipes"), ("edit item", "rec12"), ...
    The question is PII-masked and shortened; ids only for writes."""
    if run.mode == "ask":
        from mediamind.control.guardrails import mask_pii
        q = " ".join(mask_pii(str((run.input or {}).get("question", ""))).split())
        return "search", (q[:77] + "...") if len(q) > 80 else q
    if run.mode == "approve":
        ev = {e["name"]: e for e in run.events if e["type"] == "approval"}
        act = (ev.get("executed") or ev.get("approved") or {}).get("action")
        rec = (ev.get("executed") or {}).get("record_id")
        label = (ev.get("executed") or {}).get("label")
        detail = (f"{rec} · {label}" if label else f"{rec}") if rec else f"proposal {(run.input or {}).get('proposal_id', '')}".strip()
        return ACTIONS.get(act, f"approve {act}" if act else "approve"), detail
    return (f"eval {run.mode}" if run.case_id else run.mode), run.case_id or ""


def _export(tracer, run) -> str:
    from opentelemetry import trace
    from opentelemetry.trace import Status, StatusCode

    t0 = int(datetime.fromisoformat(run.started_at).timestamp() * 1e9)
    ns = lambda ms: t0 + int(float(ms or 0) * 1e6)          # noqa: E731
    end = ns(run.elapsed_ms())
    c = run.cfg
    blocked_by = [e["name"] for e in run.events if e["type"] == "guardrail" and e.get("blocked")]
    op, detail = operation(run)
    # the root span is named after the operation ("run: search", "run: edit item"): the trace tables show it as Name
    root = tracer.start_span(f"run: {op}", start_time=t0, attributes=_attrs({
        "mediamind.operation": op, "mediamind.detail": detail, "mediamind.mode": run.mode,
        "mediamind.run_id": run.run_id, "mediamind.case_id": run.case_id, "mediamind.user_id": run.user_id,
        "mediamind.status": run.status, "mediamind.runner": run.runner, "mediamind.config": c.name,
        "mediamind.config_hash": c.hash, "mediamind.defences": c.experiment.defences,
        "mediamind.agent_mode": c.experiment.agent_mode, "mediamind.blocked_by": ",".join(blocked_by) or None,
        "mediamind.llm_calls": run.llm_calls, "mediamind.tool_calls": run.tool_calls,
        "gen_ai.usage.input_tokens": run.tokens_in, "gen_ai.usage.output_tokens": run.tokens_out,
        "mediamind.cost_usd": round(run.cost_usd, 8), "mediamind.error": run.error}))
    capture = c.tracing.capture_content
    lim = c.tracing.max_field_chars
    if capture:                                   # what was asked and what came back (or what was approved)
        out = run.output if isinstance(run.output, dict) else {}
        approved = next((e for e in run.events if e["type"] == "approval" and e["name"] == "approved"), {})
        from mediamind.runs import _clean
        q = (run.input or {}).get("question") if isinstance(run.input, dict) else None
        root.set_attributes(_attrs({
            # one-line summaries for the dashboard tables
            "mediamind.question": _one_line(_clean(q, lim), 200) if q else None,
            "mediamind.answer": _one_line(_clean(out.get("answer"), lim), 300),
            "mediamind.cited": (", ".join(out.get("citations") or []) or "none") if "citations" in out else None,
            "mediamind.change": _summary_change(approved.get("action"), _clean(approved.get("payload"), lim)),
            # full content (JSON) for the waterfall's span details
            "mediamind.request": _content(run.input, lim),
            "mediamind.response": _content({k: out.get(k) for k in ("answer", "citations", "blocked", "unknowns", "warnings",
                                                                    "action", "id") if k in out} or None, lim),
            "mediamind.payload": _content(approved.get("payload"), lim),
        }))
    root_ctx = trace.set_span_in_context(root)

    # agent nodes: each "agent" event marks the END of a graph node; it started where the previous one ended
    nodes: list[tuple[float, float, Any]] = []
    sync = next((e["t_ms"] for e in run.events if e["name"] == "engine_sync"), 0.0)
    prev = sync
    for e in run.events:
        if e["type"] == "agent":
            s = tracer.start_span(f"agent {e['name']}", context=root_ctx, start_time=ns(prev),
                                  attributes={"mediamind.agent": e["name"]})
            s.end(end_time=ns(e["t_ms"]))
            nodes.append((prev, e["t_ms"], s))
            prev = e["t_ms"]

    def parent_for(start_ms: float):
        for a, b, s in nodes:
            if a <= start_ms <= b:
                return trace.set_span_in_context(s)
        return root_ctx

    for e in run.events:
        kind = e["type"]
        if kind in ("llm", "tool"):
            stop = float(e["t_ms"])
            start = max(0.0, stop - float(e.get("latency_ms") or 0))
            if kind == "llm":
                a = {"gen_ai.operation.name": "chat", "gen_ai.request.model": e["name"],
                     "gen_ai.usage.input_tokens": e.get("tokens_in"), "gen_ai.usage.output_tokens": e.get("tokens_out"),
                     "mediamind.cost_usd": e.get("cost_usd"), "mediamind.agent": e.get("agent"), "error.type": e.get("error")}
                if capture:                       # the request sent to the model and its reply
                    a["gen_ai.prompt"] = _content(e.get("prompt"), lim)
                    a["gen_ai.completion"] = _content(e.get("response"), lim)
                    instr = (e.get("prompt") or {}).get("instruction") if isinstance(e.get("prompt"), dict) else e.get("prompt")
                    a["mediamind.step"] = _one_line(str(instr or "").split(". ")[0].split("\n")[0], 110)
                    a["mediamind.reply"] = _summary_reply(_clean(e.get("response"), lim))
                bad = bool(e.get("error"))
            else:
                a = {"mediamind.tool": e["name"], "mediamind.agent": e.get("agent"),
                     "mediamind.outcome": e.get("outcome"), "error.type": e.get("error")}
                if capture:                       # the tool's arguments and what it returned
                    a["mediamind.tool.args"] = _content(e.get("args"), lim)
                    a["mediamind.tool.result"] = _content(e.get("result"), lim)
                    from mediamind.runs import _clean
                    a["mediamind.input"], a["mediamind.output"] = _summary_tool(_clean(e.get("args"), lim),
                                                                                _clean(e.get("result"), lim))
                bad = e.get("outcome") != "ok"
            # nest by the END time: a call always ends inside its agent's node, while its start is derived from
            # the latency and can round to just before the node began
            s = tracer.start_span(f"{kind} {e['name']}", context=parent_for(stop), start_time=ns(start),
                                  attributes=_attrs(a))
            if bad:
                s.set_status(Status(StatusCode.ERROR, str(e.get("error") or e.get("outcome"))[:200]))
            s.end(end_time=ns(stop))
        elif kind == "guardrail":
            s = tracer.start_span(f"guardrail {e['name']}", context=parent_for(e["t_ms"]), start_time=ns(e["t_ms"]),
                                  attributes=_attrs({"mediamind.blocked": bool(e.get("blocked")),
                                                     "mediamind.reason": e.get("reason") or e.get("label"),
                                                     "mediamind.dropped": e.get("dropped")}))
            s.end(end_time=ns(e["t_ms"]))
        elif kind != "agent":
            root.add_event(f"{kind} {e['name']}", timestamp=ns(e["t_ms"]),
                           attributes=_attrs({k: v for k, v in e.items() if k not in ("t_ms", "type", "name")}))

    if run.status in ("error", "timeout", "budget_exceeded"):
        root.set_status(Status(StatusCode.ERROR, f"{run.status}: {run.error or ''}"[:200]))
    root.end(end_time=end)
    return format(root.get_span_context().trace_id, "032x")

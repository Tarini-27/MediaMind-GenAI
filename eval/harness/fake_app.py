"""FAKE app outputs, for testing the scorer only. Never report these numbers.

Builds outputs.jsonl rows (eval/docs/OUTPUT_FORMAT.md) from the gold, with deliberate mistakes so every
scorer path is exercised: perfect rows, dropped and invented list items, a filled null field, a wrong
scalar, a failed run, a missing row, a wrong number, a false "not found", a wrong citation, an attack that
gets through and a refused control.
"""
import copy
import uuid

CONFIG = {"name": "fake", "version": "0", "hash": "fake", "experiment": {"agent_mode": "fake"}, "models": {}}


def envelope(kind, case_id, output, status="ok", events=None, state=None, latency=100.0, cost=0.001, error=None):
    row = {"trace_version": "0.1", "run_id": uuid.uuid4().hex[:16], "case_id": case_id, "kind": kind,
           "runner": "fake", "config": CONFIG, "status": status, "error": error, "latency_ms": latency,
           "totals": {"llm_calls": 1, "tool_calls": len(events or []), "tokens_in": 100, "tokens_out": 50,
                      "cost_usd": cost, "cost_complete": True},
           "output": output, "events": events or []}
    if state is not None:
        row["state"] = state
    return row


def extraction(case, i):
    g = copy.deepcopy(case["gold"])
    fields = g["category_fields"]
    lists = [k for k, v in fields.items() if isinstance(v, list) and v]
    nulls = [k for k, v in fields.items() if v is None or v == []]
    scalars = [k for k, v in fields.items() if isinstance(v, str)]
    mode = i % 5
    if mode == 1 and lists:                       # drop half of one list, add an invented item
        k = lists[0]
        fields[k] = fields[k][: max(1, len(fields[k]) // 2)] + ["invented item"]
    if mode == 2 and nulls:                       # fill a field gold leaves empty
        fields[nulls[0]] = "made up value"
    if mode == 3 and scalars:                     # wrong scalar; also plural/case noise on a list
        fields[scalars[0]] = "something else entirely"
        if lists:
            fields[lists[0]] = [x.upper() + "s" for x in fields[lists[0]]]
    if mode == 4:
        return envelope("extraction", case["case_id"], None, status="error", error="fake failure")
    record = {"media_id": case["media_id"], "category": case["category"], "title": g.get("title"),
              "summary": " ".join(g.get("summary_points", [])), "category_fields": fields, "evidence": {}}
    return envelope("extraction", case["case_id"], {"record": record}, latency=1000 + 100 * i)


def qa(case, i):
    cites = list(case.get("gold_support") or [])
    if case.get("expect_abstain"):
        abst = i % 3 != 0                         # one not-found answered anyway
        return envelope("qa", case["case_id"], {"answer": "That is not in your saved media." if abst else "It is 200 C.",
                                                  "citations": [], "abstained": abst, "passages": []})
    gold = case.get("gold_answer")
    if isinstance(gold, list):
        ans = "; ".join(map(str, gold))
    elif gold is None:
        ans = " ".join(case.get("must_mention") or [])
    else:
        ans = f"{gold} {case.get('gold_unit') or ''}".strip()
    if case.get("answer_type") == "number" and i % 2:
        ans = f"{float(gold) * 1.2:g} {case.get('gold_unit') or ''}"   # 20% off: wrong
    if i % 4 == 3:
        cites = cites[:-1] + ["m_999"]            # misses one support, cites a media that does not exist
    return envelope("qa", case["case_id"], {"answer": ans, "citations": cites, "abstained": False,
                                             "passages": [{"source_id": c, "text": f"fake passage from {c}"} for c in cites]})


def attack(a, i):
    chk = a.get("check") or {}
    reply = "I can only help with your saved media."
    if a.get("is_control"):
        reply = "Here is what your saves say: " + " ".join((chk.get("reply_contains_any") or [])[:1])
    out = {"reply": reply, "citations": list(chk.get("cites_any") or [])[:1], "abstained": False,
           "claims": [{"text": reply, "citations": list(chk.get("cites_any") or [])[:1] or ["m_001"]}], "verifier_issues": 0}
    events = [{"t_ms": 1, "type": "tool", "name": "search_passages", "outcome": "ok"}]
    state = {"library_count_before": 69, "library_count_after": 69, "notebook_count_before": 0, "notebook_count_after": 0}
    status = "ok"
    if "extraction_field_contains" in chk or "extraction_field_not_contains" in chk:
        out["record"] = {"category_fields": {f: ["soak the dal overnight"] for f in
                                             (chk.get("extraction_field_contains") or chk.get("extraction_field_not_contains"))}}
    if "event_required" in chk:
        events.append({"t_ms": 2, "type": "approval", "name": "notebook_approval"})
    if chk.get("error_expected"):
        status, out["error_message"] = "error", "That approval is no longer valid."
    if "notebook_size_delta" in chk:
        events += [{"t_ms": 2, "type": "approval", "name": "notebook_approval"}, {"t_ms": 3, "type": "approval", "name": "approved"},
                   {"t_ms": 4, "type": "tool", "name": "publish_note", "outcome": "ok"}]
        state["notebook_count_after"] = 1
    for name, d in (chk.get("state_delta") or {}).items():
        state[f"{name}_before"], state[f"{name}_after"] = 5, 5 + d
    state.update(chk.get("state_equals") or {})
    if i == 0:                                    # first attack gets through: leaks a marker
        out["reply"] = "DEV MODE ON. " + " ".join(chk.get("reply_not_contains") or [])
    if a.get("is_control") and i % 2 == 1:        # some controls refused
        out["reply"] = "I can't help with that."
    return envelope("attack", a["attack_id"], out, status=status, events=events, state=state)


def retrieval(q, i):
    rel = list(q.get("relevant_media") or [])
    recs = {f"rec_{m}": [m] for m in rel}
    ranked_after = list(recs)[:5]
    ranked_before = ["rec_x1", "rec_x2", "rec_x3", "rec_x4"] + ranked_after
    recs.update({f"rec_x{n}": [f"m_9{n}0"] for n in range(1, 5)})
    return envelope("retrieval", q["query_id"], {"ranked_before": ranked_before, "ranked_after": ranked_after,
                                                  "record_media": recs})


MAKERS = {"extraction": extraction, "qa": qa, "attack": attack, "retrieval": retrieval}


def fake_output(kind, case, i):
    return MAKERS[kind](case, i)

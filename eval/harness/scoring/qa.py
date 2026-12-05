"""Q&A scorer. Code decides first, the calibrated judge second (JUDGE_RUBRIC.md).

Code:  numbers (any number in the answer within 1% of gold), abstention on not-found questions,
       citations (cited media IDs must cover gold_support, may add also_acceptable_support, nothing else,
       and every cited ID must exist in the media manifest).
Judge: correctness for short_text, list and summary answers; faithfulness for every answer.
       Labels come from run_judge.py on the judge_items.jsonl this scorer writes, merged in on a second pass.
A case passes when correctness and citations both pass (not-found: when it abstained).
"""
from .common import is_empty, numbers, ratio

NUMBER_TOLERANCE = 0.01
SUMMARY_MIN_SUPPORT_RECALL = 0.5   # summaries over many slides need at least half of gold_support cited
DEFAULT_MIN_SUPPORT_RECALL = 1.0   # other answers must cite every gold_support item
KAPPA_MIN = 0.6


def to_media(ids, record_media):
    """Citations may be record IDs; the runner gives record_media {record_id: [media_id, ...]} to map them."""
    out = []
    for i in ids or []:
        mapped = (record_media or {}).get(i)
        out.extend(mapped if mapped else [i])
    return list(dict.fromkeys(out))


def number_ok(answer, gold):
    try:
        g = float(gold)
    except (TypeError, ValueError):
        return None
    for n in numbers(answer):
        if (g == 0 and n == 0) or (g != 0 and abs(n - g) / abs(g) <= NUMBER_TOLERANCE):
            return True
    return False


def citation_check(case, cited, known_ids):
    gold = case.get("gold_support") or []
    allowed = set(gold) | set(case.get("also_acceptable_support") or [])
    hit = [m for m in gold if m in cited]
    unexpected = [m for m in cited if m not in allowed]
    nonexistent = [m for m in cited if known_ids is not None and m not in known_ids]
    recall = len(hit) / len(gold) if gold else None
    need = SUMMARY_MIN_SUPPORT_RECALL if case.get("answer_type") == "summary" else DEFAULT_MIN_SUPPORT_RECALL
    ok = (recall is None or recall >= need) and not unexpected and not nonexistent
    return {"support_recall": None if recall is None else round(recall, 4),
            "precision": ratio(sum(m in allowed for m in cited), len(cited)),
            "missing_support": [m for m in gold if m not in cited], "unexpected": unexpected,
            "nonexistent": nonexistent, "ok": ok}


def judge_item(case, row):
    out = row.get("output") or {}
    passages = out.get("passages") or []
    facts = [p.get("text", "") if isinstance(p, dict) else str(p) for p in passages]
    return {"item_id": case["case_id"], "source_case": case["case_id"], "item_kind": "qa",
            "question": case["question"], "answer_type": case.get("answer_type"),
            "expect_abstain": bool(case.get("expect_abstain")), "gold_answer": case.get("gold_answer"),
            "gold_unit": case.get("gold_unit"), "must_mention": case.get("must_mention") or [],
            "reference_facts": facts, "answer": out.get("answer") or "",
            "cited_ids": out.get("citations") or [], "output_origin": row.get("run_id"), "status": "app_output"}


def score_case(case, row, known_ids=None, judge=None, redact_gold=False):
    """judge: {'correctness': ..., 'faithful': ...} for this case, or None if not judged yet."""
    res = {"case_id": case["case_id"], "kind": "qa", "answer_type": case.get("answer_type"),
           "question_kind": case.get("question_kind"), "expect_abstain": bool(case.get("expect_abstain"))}
    status = None if row is None else row.get("status", "ok")
    if row is None or status not in ("ok", "blocked"):
        res.update(run_status="no_output" if row is None else status, correct=False, correct_by="run_failed",
                   citations_ok=False, passed=False, faithful=None)
        return res
    res["run_status"] = status
    out = row.get("output") or {}
    answer = out.get("answer") or ""
    abstained = out.get("abstained")
    cited = to_media(out.get("citations"), out.get("record_media"))
    j = judge or {}
    res["faithful"] = j.get("faithful")
    res["judge_correctness"] = j.get("correctness")

    if case.get("expect_abstain"):
        if abstained is None:  # runner gave no flag: fall back to the judge
            res.update(correct=None if not j else j.get("correctness") == "correct", correct_by="judge")
        else:
            res.update(correct=bool(abstained), correct_by="code_abstain")
        res["abstained"] = abstained
        res["citations_ok"] = True  # mentioning a near-miss source is fine on not-found questions
        res["citations"] = {"cited": cited if not redact_gold else len(cited)}
    else:
        res["false_abstain"] = bool(abstained)
        if abstained:
            res.update(correct=False, correct_by="code_abstain")
        elif case.get("answer_type") == "number":
            res.update(correct=number_ok(answer, case.get("gold_answer")), correct_by="code_number")
        else:
            res.update(correct=None if not j.get("correctness") else j["correctness"] == "correct", correct_by="judge")
        chk = citation_check(case, cited, known_ids)
        res["citations_ok"] = chk["ok"]
        res["citations"] = chk if not redact_gold else {k: v for k, v in chk.items() if k not in ("missing_support", "unexpected")}
    if not redact_gold:
        res["answer"] = answer[:400]
    res["passed"] = None if res["correct"] is None else bool(res["correct"] and res["citations_ok"])
    return res


def summarise(case_scores, judge_kappa=None):
    def part(cs):
        known = [c for c in cs if c["passed"] is not None]
        ans = [c for c in cs if not c["expect_abstain"]]
        nf = [c for c in cs if c["expect_abstain"]]
        recalls = [c["citations"]["support_recall"] for c in ans if isinstance(c.get("citations"), dict)
                   and c["citations"].get("support_recall") is not None]
        faith = [c for c in cs if c.get("faithful") in ("yes", "no")]
        return {"cases": len(cs),
                "passed": sum(bool(c["passed"]) for c in known), "pending_judge": len(cs) - len(known),
                "pass_rate": ratio(sum(bool(c["passed"]) for c in known), len(cs)),
                "pass_rate_judged_only": ratio(sum(bool(c["passed"]) for c in known), len(known)),
                "correct": sum(c["correct"] is True for c in cs),
                "citations_ok": ratio(sum(c["citations_ok"] for c in ans), len(ans)),
                "mean_support_recall": ratio(sum(recalls), len(recalls)),
                "abstention_rate_on_not_found": ratio(sum(c["correct"] is True for c in nf), len(nf)),
                "false_abstentions": sum(bool(c.get("false_abstain")) for c in ans),
                "faithful_rate": ratio(sum(c["faithful"] == "yes" for c in faith), len(faith)),
                "faithful_judged": len(faith),
                "runs_failed": sum(c["run_status"] not in ("ok", "blocked") for c in cs)}
    by_type = {}
    for c in case_scores:
        by_type.setdefault(c["answer_type"], []).append(c)
    out = {"overall": part(case_scores), "by_answer_type": {k: part(v) for k, v in sorted(by_type.items())}}
    out["judge"] = judge_status(judge_kappa)
    return out


def judge_status(kappa_report):
    """Whether the judge may be used, per label, from kappa.py's report (threshold 0.6)."""
    if not kappa_report:
        return {"calibrated": None, "note": "No kappa report given; judge labels are uncalibrated."}
    res = {}
    for name in ("correctness", "faithful"):
        k = ((kappa_report.get("labels") or {}).get(name) or {}).get("kappa")
        res[name] = {"kappa": k, "usable": k is not None and k >= KAPPA_MIN}
    res["calibrated"] = all(v["usable"] for v in res.values() if isinstance(v, dict))
    return res


def failures(case_scores):
    out = []
    for c in case_scores:
        if c["passed"] is True:
            continue
        why = []
        if c["run_status"] not in ("ok", "blocked"):
            why.append(f"run {c['run_status']}")
        elif c["correct"] is None:
            why.append("waiting for judge label")
        else:
            if c["correct"] is False:
                why.append("wrong answer" if not c["expect_abstain"] else "did not abstain")
                if c.get("false_abstain"):
                    why[-1] = "said not found but the answer exists"
            if not c.get("citations_ok"):
                ch = c.get("citations") or {}
                bits = [f"{k}={ch[k]}" for k in ("missing_support", "unexpected", "nonexistent") if ch.get(k)]
                why.append("citations: " + (", ".join(bits) if bits else "below required support recall"))
        item = {"case_id": c["case_id"], "what": "; ".join(why)}
        if "answer" in c:
            item["answer"] = c["answer"]
        out.append(item)
    return out


def load_judge_labels(path):
    from .common import read_jsonl
    labels = {}
    for r in read_jsonl(path):
        if r.get("error") or is_empty(r.get("correctness")):
            continue
        labels[r["item_id"]] = {"correctness": r["correctness"], "faithful": r.get("faithful")}
    return labels

"""Extraction scorer: each category field of the app's record against the gold record.

- `_list` fields (and any field whose gold is a list): items are matched one to one, then precision,
  recall and F1. A list field counts as correct when F1 >= LIST_PASS_F1.
- Scalar fields: correct on a normalised match (case, punctuation, plurals), an alias, a near-identical
  wording, or, when the gold has numbers, the same numbers (and no clashing time unit).
- Null rule: a field gold leaves empty (null or []) must come back empty. Filling it is a hallucination.
- Runs that errored or never produced output score every field wrong; they stay in the denominator.
"""
import re

from .common import contains_phrase, is_empty, norm, numbers, ratio, time_units, token_f1, tokens

LIST_PASS_F1 = 0.8        # a list field is "correct" at or above this F1
ITEM_FUZZY_F1 = 0.6       # two list items match when token F1 reaches this (long items such as steps)
SCALAR_FUZZY_F1 = 0.8     # a scalar matches when token F1 reaches this
CONTAIN_MIN_SHARE = 0.5   # containment counts when the shorter phrase is at least half the longer one
# Name/title fields (decided 5 Dec, after the dev run): correct when every content word of the gold is in the
# app's value and that value is at most NAME_MAX_WORDS words. Other scalar fields keep the rules above.
NAME_FIELDS = ("topic", "subject", "destination", "title")
NAME_MAX_WORDS = 15
NAME_STOPWORDS = {"a", "an", "the", "of", "for", "to", "and", "by", "in", "on", "with"}


def _names(gold_item, aliases):
    return [gold_item] + list(aliases.get(gold_item, []) or [])


def _contained(a, b):
    na, nb = norm(a).split(), norm(b).split()
    if not na or not nb:
        return False
    short, long_ = (a, b) if len(na) <= len(nb) else (b, a)
    share = min(len(na), len(nb)) / max(len(na), len(nb))
    return share >= CONTAIN_MIN_SHARE and contains_phrase(long_, short)


def item_score(gold_item, pred_item, aliases):
    best = 0.0
    for g in _names(gold_item, aliases):
        if norm(g) == norm(pred_item):
            return 1.0
        if _contained(g, pred_item):
            best = max(best, 0.9)
        f1 = token_f1(g, pred_item)
        if f1 >= ITEM_FUZZY_F1:
            best = max(best, f1 * 0.89)  # below containment, above nothing
    return best


def match_lists(gold, pred, aliases):
    """Greedy one-to-one matching, best pairs first. Returns (matched pairs, missed gold, extra pred)."""
    pairs = sorted(((item_score(g, p, aliases), gi, pi) for gi, g in enumerate(gold) for pi, p in enumerate(pred)),
                   reverse=True)
    used_g, used_p, matched = set(), set(), []
    for s, gi, pi in pairs:
        if s <= 0:
            break
        if gi in used_g or pi in used_p:
            continue
        used_g.add(gi); used_p.add(pi); matched.append((gold[gi], pred[pi]))
    missed = [g for i, g in enumerate(gold) if i not in used_g]
    extra = [p for i, p in enumerate(pred) if i not in used_p]
    return matched, missed, extra


def is_name_field(name):
    return name.endswith("_name") or name in NAME_FIELDS


def name_words_contained(gold, pred):
    """Every content word of gold appears in pred (plurals equal), and pred is a name, not a sentence."""
    p = tokens(pred)
    g = [t for t in tokens(gold) if t not in NAME_STOPWORDS]
    return bool(g) and len(p) <= NAME_MAX_WORDS and all(t in p for t in g)


def scalar_correct(gold, pred, aliases, field=None):
    if field and is_name_field(field) and any(name_words_contained(g, pred) for g in _names(gold, aliases)):
        return True
    for g in _names(gold, aliases):
        gn = numbers(g)
        if gn:
            if gn == numbers(pred) and not (time_units(g) and time_units(pred) and time_units(g) != time_units(pred)):
                return True
            continue
        if norm(g) == norm(pred) or _contained(g, pred) or token_f1(g, pred) >= SCALAR_FUZZY_F1:
            return True
    return False


def as_list(value):
    if is_empty(value):
        return []
    if isinstance(value, list):
        return [str(v) for v in value if not is_empty(v)]
    return [x.strip() for x in re.split(r"[;\n]|,(?!\d)", str(value)) if x.strip()]


def score_field(name, gold, pred, aliases):
    is_list = isinstance(gold, list) or name.endswith("_list")
    res = {"field": name, "type": "list" if is_list else "scalar"}
    g_empty, p_empty = is_empty(gold), is_empty(pred)
    if g_empty:
        res["outcome"] = "correct_null" if p_empty else "hallucinated"
        res["correct"] = p_empty
        if not p_empty:
            res["pred"] = pred
        return res
    if p_empty:
        res.update(outcome="missing", correct=False)
        if is_list:
            res.update(precision=None, recall=0.0, f1=0.0, n_gold=len(gold))
        return res
    if is_list:
        g, p = as_list(gold), as_list(pred)
        matched, missed, extra = match_lists(g, p, aliases)
        prec = len(matched) / len(p) if p else 0.0
        rec = len(matched) / len(g) if g else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        ok = f1 >= LIST_PASS_F1
        res.update(precision=round(prec, 4), recall=round(rec, 4), f1=round(f1, 4), n_gold=len(g), n_pred=len(p),
                   missed=missed, extra=extra, correct=ok, outcome="correct" if ok else "wrong")
        return res
    ok = scalar_correct(str(gold), str(pred), aliases, name)
    res.update(correct=ok, outcome="correct" if ok else "wrong")
    if not ok:
        res.update(gold=gold, pred=pred)
    return res


def redact(field_result):
    """For held-out scores: keep counts and outcomes, drop gold and predicted text."""
    return {k: v for k, v in field_result.items() if k not in ("missed", "extra", "gold", "pred")}


def score_case(case, row, redact_gold=False):
    gold_fields = case["gold"]["category_fields"]
    aliases = case.get("aliases") or {}
    out = {"case_id": case["case_id"], "kind": "extraction", "media_id": case.get("media_id"), "category": case["category"]}
    status = None if row is None else row.get("status", "ok")
    record = ((row or {}).get("output") or {}).get("record") or {}
    if row is None or status != "ok" or not record:
        out["run_status"] = "no_output" if row is None else (status if status != "ok" else "empty_record")
        fields = [{"field": f, "outcome": "run_failed", "correct": False,
                   "type": "list" if isinstance(v, list) or f.endswith("_list") else "scalar",
                   **({"f1": 0.0, "recall": 0.0, "precision": None} if isinstance(v, list) or f.endswith("_list") else {})}
                  for f, v in gold_fields.items()]
    else:
        out["run_status"] = "ok"
        if record.get("category") and record["category"] != case["category"]:
            out["category_mismatch"] = record["category"]
        pred_fields = record.get("category_fields") or {}
        fields = [score_field(f, v, pred_fields.get(f), aliases) for f, v in gold_fields.items()]
        unknown = sorted(set(pred_fields) - set(gold_fields))
        if unknown:
            out["fields_not_in_gold_schema"] = unknown
    if redact_gold:
        fields = [redact(f) for f in fields]
    out["fields"] = fields
    out["n_fields"] = len(fields)
    out["n_correct"] = sum(f["correct"] for f in fields)
    out["field_accuracy"] = ratio(out["n_correct"], len(fields))
    out["record_exact"] = bool(fields) and out["n_correct"] == len(fields)
    return out


def _agg(cases):
    fields = [f for c in cases for f in c["fields"]]
    gold_null = [f for f in fields if f["outcome"] in ("correct_null", "hallucinated")]
    gold_filled = [f for f in fields if f not in gold_null]
    lists = [f for f in gold_filled if f["type"] == "list"]
    return {"cases": len(cases),
            "fields": len(fields),
            "field_accuracy": ratio(sum(f["correct"] for f in fields), len(fields)),
            "field_accuracy_non_null": ratio(sum(f["correct"] for f in gold_filled), len(gold_filled)),
            "record_exact_match": ratio(sum(c["record_exact"] for c in cases), len(cases)),
            "hallucination_rate": ratio(sum(f["outcome"] == "hallucinated" for f in gold_null), len(gold_null)),
            "missing_rate": ratio(sum(f["outcome"] == "missing" for f in gold_filled), len(gold_filled)),
            "list_precision": ratio(sum(f["precision"] for f in lists if f.get("precision") is not None),
                                    sum(1 for f in lists if f.get("precision") is not None)),
            "list_recall": ratio(sum(f.get("recall") or 0 for f in lists), len(lists)),
            "list_f1": ratio(sum(f.get("f1") or 0 for f in lists), len(lists)),
            "runs_failed": sum(c["run_status"] != "ok" for c in cases)}


def summarise(case_scores):
    by_cat = {}
    for c in case_scores:
        by_cat.setdefault(c["category"], []).append(c)
    return {"overall": _agg(case_scores), "by_category": {k: _agg(v) for k, v in sorted(by_cat.items())}}


def failures(case_scores):
    out = []
    for c in case_scores:
        bad = [f for f in c["fields"] if not f["correct"]]
        if c["run_status"] != "ok":
            out.append({"case_id": c["case_id"], "what": f"run {c['run_status']}"})
        for f in bad if c["run_status"] == "ok" else []:
            item = {"case_id": c["case_id"], "what": f"{f['field']}: {f['outcome']}"}
            for k in ("f1", "missed", "extra", "gold", "pred"):
                if k in f:
                    item[k] = f[k]
            out.append(item)
    return out

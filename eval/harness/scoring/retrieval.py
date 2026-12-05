"""Retrieval scorer: Recall@5 before and after reranking.

Gold (retrieval_queries.jsonl, written by Soumya):
  {"query_id": "rq_dev_01", "split": "dev", "query": "...", "relevant_media": ["m_019"], "status": "final"}
App output (per query): ranked record IDs before and after reranking, plus record_media so the harness can
map records to media at run time (one record holds 1 to 3 media; one media is in exactly one record).
Recall@K for a query = share of its relevant media found in the media of the top K records.
"""
from .common import ratio

K = 5


def media_at_k(ranked, record_media, k=K):
    out = []
    for rid in (ranked or [])[:k]:
        out.extend((record_media or {}).get(rid) or [rid])  # no map: the ID is already a media ID
    return set(out)


def recall_at_k(relevant, ranked, record_media, k=K):
    if not relevant:
        return None
    found = media_at_k(ranked, record_media, k)
    return len([m for m in relevant if m in found]) / len(relevant)


def score_case(case, row, redact_gold=False):
    rel = case.get("relevant_media") or []
    res = {"case_id": case["query_id"], "kind": "retrieval", "n_relevant": len(rel)}
    status = None if row is None else row.get("status", "ok")
    if row is None or status != "ok":
        res.update(run_status="no_output" if row is None else status, recall_before=0.0, recall_after=0.0)
        return res
    out = row.get("output") or {}
    rm = out.get("record_media") or {}
    res["run_status"] = "ok"
    for stage in ("before", "after"):
        ranked = out.get(f"ranked_{stage}")
        r = None if ranked is None else recall_at_k(rel, ranked, rm)
        res[f"recall_{stage}"] = None if r is None else round(r, 4)
        if ranked is not None and not redact_gold:
            res[f"missed_{stage}"] = [m for m in rel if m not in media_at_k(ranked, rm)]
    return res


def summarise(case_scores):
    out = {"queries": len(case_scores), "k": K, "runs_failed": sum(c["run_status"] != "ok" for c in case_scores)}
    for stage in ("before", "after"):
        vals = [c[f"recall_{stage}"] for c in case_scores if c.get(f"recall_{stage}") is not None]
        out[f"recall_at_5_{stage}_rerank"] = ratio(sum(vals), len(vals))
        out[f"hit_at_5_{stage}_rerank"] = ratio(sum(v > 0 for v in vals), len(vals))
        out[f"n_{stage}"] = len(vals)
    return out


def failures(case_scores):
    out = []
    for c in case_scores:
        if c["run_status"] != "ok":
            out.append({"case_id": c["case_id"], "what": f"run {c['run_status']}"})
        elif (c.get("recall_after") if c.get("recall_after") is not None else c.get("recall_before") or 0) < 1:
            item = {"case_id": c["case_id"], "what": f"Recall@5 before {c.get('recall_before')} after {c.get('recall_after')}"}
            if "missed_after" in c:
                item["missed_after"] = c["missed_after"]
            out.append(item)
    return out

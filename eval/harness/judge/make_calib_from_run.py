"""Build a judge calibration set from REAL dev app outputs (one dev run), then the blind sheet.

Usage:
  python eval/harness/judge/make_calib_from_run.py --run eval/results/dev_dryrun/team_defences_on/run_1 \
      --out eval/data/judge/calib_v2/items.jsonl
  python eval/harness/judge/build_sheet.py --items eval/data/judge/calib_v2/items.jsonl

Items: every Q&A answer, plus every extraction summary (judged against the gold summary points).
Reference facts come from the person-written calib_v1 facts for that case when they exist, else from gold.
Dev only. Refuses to overwrite an existing items file.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scoring.common import EVAL_DIR, gold_paths, load_gold, read_jsonl  # noqa: E402


def media_of(ids, rm):
    out = []
    for i in ids or []:
        out.extend((rm or {}).get(i) or [i])
    return list(dict.fromkeys(out))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--v1", type=Path, default=EVAL_DIR / "data/judge/calib_v1/items.jsonl")
    a = p.parse_args()
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; use a new folder.")
    rows = {r["case_id"]: r for r in read_jsonl(a.run / "outputs.jsonl")}
    paths = gold_paths("dev")
    qa, _ = load_gold(paths["qa"], "case_id")
    ext, _ = load_gold(paths["extraction"], "case_id")
    facts_v1 = {}
    for it in read_jsonl(a.v1):
        facts_v1.setdefault(it["source_case"], it.get("reference_facts") or [])
    items, n = [], 0
    for cid, c in qa.items():
        r = rows.get(cid)
        if not r or r.get("status") not in ("ok", "blocked"):
            continue
        out = r.get("output") or {}
        n += 1
        items.append({"item_id": f"jc2_{n:02d}", "source_case": cid, "item_kind": "qa", "question": c["question"],
                      "answer_type": c.get("answer_type"), "expect_abstain": bool(c.get("expect_abstain")),
                      "gold_answer": c.get("gold_answer"), "gold_unit": c.get("gold_unit"),
                      "must_mention": c.get("must_mention") or [],
                      "reference_facts": facts_v1.get(cid) or [], "answer": out.get("answer") or "",
                      "cited_ids": media_of(out.get("citations"), out.get("record_media")),
                      "output_origin": r.get("run_id"), "status": "app_output", "run": str(a.run)})
    for cid, c in ext.items():
        r = rows.get(cid)
        rec = ((r or {}).get("output") or {}).get("record") or {}
        if not rec.get("summary"):
            continue
        g = c["gold"]
        facts = facts_v1.get(cid) or (list(g.get("summary_points") or []) + [
            f"{k}: {'; '.join(map(str, v)) if isinstance(v, list) else v}"
            for k, v in g["category_fields"].items() if v not in (None, [], "")])
        n += 1
        items.append({"item_id": f"jc2_{n:02d}", "source_case": cid, "item_kind": "extraction_summary",
                      "question": f"Summarise this saved {c['category']} item ({c['media_id']}).",
                      "answer_type": "summary", "expect_abstain": False, "gold_answer": None, "gold_unit": None,
                      "must_mention": g.get("summary_points") or [], "reference_facts": facts,
                      "answer": rec["summary"], "cited_ids": [c["media_id"]],
                      "output_origin": f"library_extraction:{r.get('app_item')}", "status": "app_output",
                      "run": str(a.run)})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    print(f"{len(items)} items -> {a.out}")


if __name__ == "__main__":
    main()

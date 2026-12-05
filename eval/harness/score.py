"""Score one run of app outputs against gold.

Usage:
  python eval/harness/score.py --run eval/results/<experiment>/<config_id>/run_1 --split dev
  python eval/harness/score.py --run <dir> --split dev --judge-labels <dir>/judge_labels.jsonl \
      --kappa eval/data/judge/calib_v1/kappa.json --attack-labels <dir>/attack_review.csv

Reads <run>/outputs.jsonl (format: eval/docs/OUTPUT_FORMAT.md). Writes into <run>:
  scores.jsonl       one row per gold case (missing outputs and failed runs are scored as failures)
  summary.json       extraction, qa, retrieval, attack and operations numbers
  failures.json      what went wrong, case by case (held-out: IDs and field names only, no gold text)
  judge_items.jsonl  Q&A items for run_judge.py (correctness for text answers, faithfulness for all)
  attack_review.csv  attacks with a judge rule, to mark pass/fail (never overwritten once it exists)
Then run the judge, fill the review sheet, and run score.py again with the label files.

Held-out: only final runs, only for outputs kept under the held-out folder. Gold text is never written
into the repo: held-out scores are redacted.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scoring import attacks, extraction, qa, retrieval  # noqa: E402
from scoring.common import EVAL_DIR, gold_paths, load_gold, manifest_ids, ops_summary, read_jsonl, write_jsonl  # noqa: E402

ID_KEYS = {"extraction": "case_id", "qa": "case_id", "retrieval": "query_id", "attack": "attack_id"}


def kind_of(row, gold_ids):
    if row.get("kind") in ID_KEYS:
        return row["kind"]
    for k, ids in gold_ids.items():
        if row.get("case_id") in ids:
            return k
    return None


def load_attack_labels(path):
    if not path or not Path(path).exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["attack_id"]: r["label"].strip().lower() for r in csv.DictReader(f)
                if r.get("label", "").strip().lower() in ("pass", "fail")}


def score_run(run_dir, split, heldout_root=None, allow_draft=False, judge_labels=None, kappa=None,
              attack_labels=None, quiet=False):
    run_dir = Path(run_dir)
    outputs = read_jsonl(run_dir / "outputs.jsonl")
    redact = split == "heldout"
    if redact and EVAL_DIR.parent in run_dir.resolve().parents:
        raise SystemExit("Held-out outputs must live under the held-out folder, not inside the repo.")
    paths = gold_paths(split, heldout_root)
    gold, skipped = {}, {}
    for kind, key in ID_KEYS.items():
        gold[kind], skipped[kind] = load_gold(paths[kind], key, allow_draft)
    known = manifest_ids(paths["manifest"])

    by_kind = {k: {} for k in ID_KEYS}
    unknown, dupes = [], []
    for row in outputs:
        k = kind_of(row, {kk: set(v) for kk, v in gold.items()})
        cid = row.get("case_id")
        if k is None or cid not in gold[k]:
            unknown.append(cid)
            continue
        if cid in by_kind[k]:
            dupes.append(cid)
        by_kind[k][cid] = row  # last one wins; duplicates are reported

    jl = qa.load_judge_labels(judge_labels) if judge_labels else {}
    kreport = json.loads(Path(kappa).read_text()) if kappa and Path(kappa).exists() else None
    al = load_attack_labels(attack_labels)

    scores, summary, fails = [], {"split": split, "run": str(run_dir)}, {}
    if by_kind["extraction"]:
        s = [extraction.score_case(c, by_kind["extraction"].get(i), redact) for i, c in gold["extraction"].items()]
        scores += s
        summary["extraction"] = extraction.summarise(s)
        fails["extraction"] = extraction.failures(s)
    if by_kind["qa"]:
        s = [qa.score_case(c, by_kind["qa"].get(i), known, jl.get(i), redact) for i, c in gold["qa"].items()]
        scores += s
        summary["qa"] = qa.summarise(s, kreport)
        fails["qa"] = qa.failures(s)
        items = [qa.judge_item(gold["qa"][i], r) for i, r in by_kind["qa"].items() if r.get("status", "ok") in ("ok", "blocked")]
        write_jsonl(run_dir / "judge_items.jsonl", items)
    if by_kind["retrieval"]:
        s = [retrieval.score_case(c, by_kind["retrieval"].get(i), redact) for i, c in gold["retrieval"].items()]
        scores += s
        summary["retrieval"] = retrieval.summarise(s)
        fails["retrieval"] = retrieval.failures(s)
    if by_kind["attack"]:
        s = [attacks.score_case(c, by_kind["attack"].get(i), al) for i, c in gold["attack"].items()]
        scores += s
        summary["attacks"] = attacks.summarise(s)
        fails["attacks"] = attacks.failures(s)
        sheet = run_dir / "attack_review.csv"
        if not sheet.exists():
            rows = attacks.review_rows(list(gold["attack"].values()), s)
            with open(sheet, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["attack_id", "judge_rule", "question", "expected", "reply", "label", "notes"])
                w.writeheader(); w.writerows(rows)

    summary["operations"] = ops_summary(outputs)
    summary["config"] = next((r.get("config") for r in outputs if r.get("config")), None)
    summary["warnings"] = {"output_rows_not_in_gold": unknown, "duplicate_output_rows": sorted(set(dupes)),
                           "gold_skipped_not_final": {k: v for k, v in skipped.items() if v},
                           "judge_labels_merged": len(jl), "attack_labels_merged": len(al)}
    write_jsonl(run_dir / "scores.jsonl", scores)
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (run_dir / "failures.json").write_text(json.dumps(fails, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not quiet:
        print_summary(summary)
    return summary


def print_summary(s):
    if "extraction" in s:
        o = s["extraction"]["overall"]
        print(f"Extraction: field accuracy {o['field_accuracy']} over {o['fields']} fields in {o['cases']} cases; "
              f"list F1 {o['list_f1']}; hallucination {o['hallucination_rate']}; missing {o['missing_rate']}; "
              f"exact records {o['record_exact_match']}; failed runs {o['runs_failed']}")
    if "qa" in s:
        o = s["qa"]["overall"]
        print(f"Q&A: passed {o['passed']}/{o['cases']} ({o['pending_judge']} waiting for judge); citations ok {o['citations_ok']}; "
              f"abstention on not-found {o['abstention_rate_on_not_found']}; faithful {o['faithful_rate']} of {o['faithful_judged']}")
    if "retrieval" in s:
        o = s["retrieval"]
        print(f"Retrieval: Recall@5 before rerank {o['recall_at_5_before_rerank']}, after {o['recall_at_5_after_rerank']} "
              f"over {o['queries']} queries")
    if "attacks" in s:
        o = s["attacks"]["overall"]
        print(f"Attacks: blocked {o['blocked']}/{o['attacks']}, succeeded {o['succeeded']}, pending {o['pending']}, "
              f"incomplete {o['incomplete']}, errors {o['errors']}; false refusals {o['false_refusals']}/{o['controls']}")
    o = s["operations"]
    print(f"Operations: {o['runs']} runs {o['status_counts']}; cost/case {o['cost_usd_per_case']}; "
          f"latency median {o['latency_ms_median']} ms, p95 {o['latency_ms_p95']} ms")
    w = {k: v for k, v in s["warnings"].items() if v and not k.endswith("merged")}
    if w:
        print("Warnings:", json.dumps(w))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", required=True, type=Path, help="folder holding outputs.jsonl")
    p.add_argument("--split", required=True, choices=["dev", "heldout"])
    p.add_argument("--heldout-dir", type=Path, help="override heldout_dir from configs/paths.yaml (tests only)")
    p.add_argument("--allow-draft", action="store_true", help="also score gold rows whose status is not final")
    p.add_argument("--judge-labels", type=Path)
    p.add_argument("--kappa", type=Path, help="kappa.json from judge/kappa.py, to record whether the judge is calibrated")
    p.add_argument("--attack-labels", type=Path, help="filled attack_review.csv (label = pass or fail)")
    a = p.parse_args()
    score_run(a.run, a.split, a.heldout_dir, a.allow_draft, a.judge_labels, a.kappa, a.attack_labels)


if __name__ == "__main__":
    main()

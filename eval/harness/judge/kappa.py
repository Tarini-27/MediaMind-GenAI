"""Cohen's kappa between Soumya's hand labels and the judge.

Usage:
  python eval/harness/judge/kappa.py --human eval/data/judge/calib_v1/human_labels.csv \
      --judge eval/data/judge/calib_v1/judge_labels.jsonl [--out eval/data/judge/calib_v1/kappa.json]

Reports, per label: n, raw agreement, Cohen's kappa, a confusion table and every disagreement.
For correctness it also reports linear-weighted kappa (wrong < partial < correct) and kappa on
pass/fail (correct vs not). Blank human labels and judge errors are left out and counted.
Standard library only.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import LABELS, normalise  # noqa: E402

MIN_N = 20


def cohen_kappa(a, b, categories, weights=None):
    """Cohen's kappa for two raters. weights='linear' gives weighted kappa for ordered categories.
    Returns None when kappa is undefined (chance agreement is 1, e.g. both raters use one label)."""
    if len(a) != len(b) or not a:
        return None
    k, n = len(categories), len(a)
    idx = {c: i for i, c in enumerate(categories)}
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1 / n
    row = [sum(r) for r in obs]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    if weights == "linear":
        w = [[abs(i - j) / (k - 1) for j in range(k)] for i in range(k)]  # disagreement weights
    else:
        w = [[0.0 if i == j else 1.0 for j in range(k)] for i in range(k)]
    d_obs = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k))
    d_exp = sum(w[i][j] * row[i] * col[j] for i in range(k) for j in range(k))
    return None if d_exp == 0 else 1 - d_obs / d_exp


def band(k):
    if k is None:
        return "undefined"
    for limit, name in ((0.0, "poor"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")):
        if k <= limit:
            return name
    return "almost perfect"


def confusion(a, b, cats):
    return {h: {j: sum(1 for x, y in zip(a, b) if x == h and y == j) for j in cats} for h in cats}


def load(human_path, judge_path):
    human = {r["item_id"].strip(): r for r in csv.DictReader(open(human_path, encoding="utf-8")) if r.get("item_id")}
    judge = {}
    for line in Path(judge_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            judge[r["item_id"]] = r
    return human, judge


def analyse(human, judge):
    report = {"items_in_human_file": len(human), "items_in_judge_file": len(judge),
              "judge_errors": sorted(i for i, r in judge.items() if r.get("error")),
              "missing_from_judge": sorted(set(human) - set(judge)), "labels": {}}
    for name, cats in LABELS.items():
        ids, a, b, blank = [], [], [], []
        for iid in sorted(human):
            h = normalise(name, human[iid].get(name))
            j = judge.get(iid, {})
            jv = None if j.get("error") else normalise(name, j.get(name))
            if h is None:
                blank.append(iid)
                continue
            if jv is None:
                continue
            ids.append(iid); a.append(h); b.append(jv)
        res = {"n": len(a), "human_blank_or_invalid": blank,
               "agreement": round(sum(x == y for x, y in zip(a, b)) / len(a), 3) if a else None,
               "kappa": cohen_kappa(a, b, cats), "confusion_human_rows_judge_cols": confusion(a, b, cats),
               "disagreements": [{"item_id": i, "human": x, "judge": y, "judge_reason": judge[i].get("reason", ""),
                                  "human_notes": human[i].get("notes", "")}
                                 for i, x, y in zip(ids, a, b) if x != y]}
        if name == "correctness":
            res["kappa_linear_weighted"] = cohen_kappa(a, b, cats, weights="linear")
            pa = ["pass" if x == "correct" else "fail" for x in a]
            pb = ["pass" if y == "correct" else "fail" for y in b]
            res["kappa_pass_fail"] = cohen_kappa(pa, pb, ["fail", "pass"])
        for key in [k for k in res if k.startswith("kappa")]:
            res[key] = None if res[key] is None else round(res[key], 3)
            res[key.replace("kappa", "band")] = band(res[key])
        report["labels"][name] = res
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--human", required=True, type=Path)
    p.add_argument("--judge", required=True, type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--allow-fewer", action="store_true", help=f"report even with fewer than {MIN_N} pairs")
    args = p.parse_args()
    report = analyse(*load(args.human, args.judge))
    n = min(r["n"] for r in report["labels"].values())
    if n < MIN_N and not args.allow_fewer:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        raise SystemExit(f"Only {n} complete human/judge pairs; need {MIN_N}. Finish labelling or pass --allow-fewer.")
    for name, r in report["labels"].items():
        print(f"\n== {name}: n={r['n']}  agreement={r['agreement']}  kappa={r['kappa']} ({r['band']})")
        if name == "correctness":
            print(f"   linear-weighted kappa={r['kappa_linear_weighted']} ({r['band_linear_weighted']})"
                  f"   pass/fail kappa={r['kappa_pass_fail']} ({r['band_pass_fail']})")
        print("   human \\ judge  " + "  ".join(f"{c:>8}" for c in LABELS[name]))
        for h, row in r["confusion_human_rows_judge_cols"].items():
            print(f"   {h:>13}  " + "  ".join(f"{row[c]:>8}" for c in LABELS[name]))
        for d in r["disagreements"]:
            print(f"   {d['item_id']}: human={d['human']} judge={d['judge']}  | {d['judge_reason']}")
    if report["judge_errors"] or report["missing_from_judge"]:
        print(f"\nJudge errors: {report['judge_errors']}  missing: {report['missing_from_judge']}")
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nSaved {args.out}")


if __name__ == "__main__":
    main()

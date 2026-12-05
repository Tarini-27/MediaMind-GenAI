"""Kappa for judge v3: turn each details file (one per model) into item labels with every rule, compare with
the human's holistic labels, and print one table.

Usage:
  python eval/harness/judge/kappa_v3.py --items eval/data/judge/calib_v2b/items.jsonl \
      --human eval/data/judge/calib_v2b/human_labels.csv --details eval/data/judge/calib_v3/details_*.jsonl \
      --out eval/data/judge/calib_v3/kappa_v3.md

Also writes judge_labels_<model-tag>_<c_rule>_<f_rule>.jsonl (kappa.py / score.py format) next to each details file.
Correctness rule literal = rubric v2 as written; lenient = rubric v3. Faithful strict = v2; lenient = v3.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_items  # noqa: E402
from kappa import band, cohen_kappa  # noqa: E402
from units import C_RULES, F_RULES, correctness_units, item_correctness, item_faithful, sentences  # noqa: E402

C = ["wrong", "partial", "correct"]
F = ["no", "yes"]


def ac1(a, b, cats):
    """Gwet's AC1: agreement corrected for chance, stable when one label dominates (e.g. 18 of 19 'yes')."""
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pi = [(a.count(c) + b.count(c)) / (2 * n) for c in cats]
    pe = sum(p * (1 - p) for p in pi) / (len(cats) - 1)
    return None if pe == 1 else (po - pe) / (1 - pe)


def r3(x):
    return None if x is None else round(x, 3)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--items", required=True, type=Path)
    p.add_argument("--human", required=True, type=Path)
    p.add_argument("--details", required=True, nargs="+", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    items = {it["item_id"]: it for it in load_items(a.items)}
    human = {r["item_id"].strip(): r for r in csv.DictReader(open(a.human, encoding="utf-8")) if r.get("item_id")}
    rows, lines = [], ["| model | correctness rule | faithful rule | n c | corr kappa | corr linear | corr pass/fail | corr agree | n f | faith kappa | faith AC1 | faith agree | errors |",
                       "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    disagreements = []
    for d in a.details:
        det = {r["item_id"]: r for r in map(json.loads, d.read_text(encoding="utf-8").splitlines()) if r}
        model = next(iter(det.values()))["model"] if det else d.stem
        errors = sum(1 for r in det.values() if r.get("c_error") or r.get("f_error"))
        for cr in C_RULES:
            for fr in F_RULES:
                hc, jc, hf, jf, out = [], [], [], [], []
                for iid, it in items.items():
                    r = det.get(iid) or {}
                    cl = item_correctness(correctness_units(it), r.get("c_units") or {}, cr) if r.get("c_units") else None
                    fl = item_faithful(sentences(it["answer"]), {k: v["label"] for k, v in (r.get("f_sentences") or {}).items()}, fr) \
                        if r.get("f_sentences") is not None else None
                    out.append({"item_id": iid, "model": model, "prompt_version": f"judge_v3_{cr}_{fr}",
                                "correctness": cl, "faithful": fl, "reason": r.get("c_note") or "",
                                "error": None if cl and fl else (r.get("c_error") or r.get("f_error") or "missing")})
                    h = human.get(iid) or {}
                    if cl and (h.get("correctness") or "").strip() in C:
                        hc.append(h["correctness"].strip()); jc.append(cl)
                        if cr == "lenient" and fr == "lenient" and h["correctness"].strip() != cl:
                            disagreements.append(f"{model} {iid}: human {h['correctness'].strip()}, judge {cl}; units {r.get('c_units')}")
                    if fl and (h.get("faithful") or "").strip() in F:
                        hf.append(h["faithful"].strip()); jf.append(fl)
                tag = model.replace("/", "_").replace(":", "_")
                (d.parent / f"judge_labels_{tag}_{cr}_{fr}.jsonl").write_text(
                    "".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out), encoding="utf-8")
                pf = lambda xs: ["pass" if x == "correct" else "fail" for x in xs]  # noqa: E731
                row = {"model": model, "c_rule": cr, "f_rule": fr, "n_c": len(hc),
                       "corr_kappa": r3(cohen_kappa(hc, jc, C)), "corr_linear": r3(cohen_kappa(hc, jc, C, "linear")),
                       "corr_pass_fail": r3(cohen_kappa(pf(hc), pf(jc), ["fail", "pass"])),
                       "corr_agree": f"{sum(x == y for x, y in zip(hc, jc))}/{len(hc)}", "n_f": len(hf),
                       "faith_kappa": r3(cohen_kappa(hf, jf, F)), "faith_ac1": r3(ac1(hf, jf, F)),
                       "faith_agree": f"{sum(x == y for x, y in zip(hf, jf))}/{len(hf)}", "errors": errors}
                rows.append(row)
                lines.append("| " + " | ".join(str(row[k]) for k in row) + " |")
    text = "\n".join(lines) + "\n\nThreshold: kappa >= 0.6 per label (Cohen). AC1 shown for faithful because the human labels are 18/19 yes, " \
        "where kappa swings hard on one item.\n\nCorrectness disagreements, lenient/lenient:\n" + "\n".join("- " + x for x in disagreements) + "\n"
    print(text)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        a.out.with_suffix(".json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    _ = band


if __name__ == "__main__":
    main()

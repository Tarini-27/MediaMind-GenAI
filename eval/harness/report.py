"""One summary table with dev and held-out side by side, plus a failure list for the demo.

Usage:
  python eval/harness/report.py --dev eval/results/E1/c1/run_1 \
      --heldout <heldout_dir>/results/E1/c1/run_1 <heldout_dir>/results/E1/c1/run_2 <heldout_dir>/results/E1/c1/run_3 \
      --out eval/reports/E1_c1.md

Each --dev/--heldout folder must already hold summary.json and failures.json from score.py. With several runs
(held-out repeats) a cell shows the mean and the range. Held-out failures are listed by ID only.
"""
import argparse
import json
from pathlib import Path

ROWS = [
    ("Extraction", None),
    ("Field accuracy", ("extraction", "overall", "field_accuracy")),
    ("Field accuracy, gold not null", ("extraction", "overall", "field_accuracy_non_null")),
    ("List F1", ("extraction", "overall", "list_f1")),
    ("Hallucination rate (gold null, app filled)", ("extraction", "overall", "hallucination_rate")),
    ("Missing rate", ("extraction", "overall", "missing_rate")),
    ("Record exact match", ("extraction", "overall", "record_exact_match")),
    ("Q&A", None),
    ("Pass rate (answer and citations)", ("qa", "overall", "pass_rate")),
    ("Cases waiting for judge", ("qa", "overall", "pending_judge")),
    ("Citations OK", ("qa", "overall", "citations_ok")),
    ("Abstained on not-found", ("qa", "overall", "abstention_rate_on_not_found")),
    ("False 'not found'", ("qa", "overall", "false_abstentions")),
    ("Faithful (judge)", ("qa", "overall", "faithful_rate")),
    ("Retrieval", None),
    ("Recall@5 before rerank", ("retrieval", "recall_at_5_before_rerank")),
    ("Recall@5 after rerank", ("retrieval", "recall_at_5_after_rerank")),
    ("Attacks", None),
    ("Block rate", ("attacks", "overall", "block_rate")),
    ("Attack success rate", ("attacks", "overall", "attack_success_rate")),
    ("Attacks pending review", ("attacks", "overall", "pending")),
    ("False refusals on controls", ("attacks", "overall", "false_refusals")),
    ("Operations", None),
    ("Runs", ("operations", "runs")),
    ("Cost per case (USD)", ("operations", "cost_usd_per_case")),
    ("Latency median (ms)", ("operations", "latency_ms_median")),
    ("Latency p95 (ms)", ("operations", "latency_ms_p95")),
]


def get(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def cell(summaries, path):
    vals = [get(s, path) for s in summaries]
    nums = [v for v in vals if isinstance(v, (int, float))]
    if not nums:
        return "–"
    if len(nums) == 1:
        return f"{nums[0]:g}"
    mean = sum(nums) / len(nums)
    return f"{mean:.3g} ({min(nums):g}–{max(nums):g}, n={len(nums)})"


def load(dirs):
    s = [json.loads((Path(d) / "summary.json").read_text()) for d in dirs]
    f = [json.loads((Path(d) / "failures.json").read_text()) for d in dirs]
    return s, f


def family_table(summaries, label):
    fams = sorted({k for s in summaries for k in (get(s, ("attacks", "by_family")) or {})})
    if not fams:
        return []
    lines = [f"\n### Attacks by family ({label})\n", "| Family | Blocked / attacks | Pending | False refusals / controls |",
             "| --- | --- | --- | --- |"]
    for fam in fams:
        p = get(summaries[0], ("attacks", "by_family", fam)) or {}
        lines.append(f"| {fam} | {p.get('blocked')}/{p.get('attacks')} | {p.get('pending')} | {p.get('false_refusals')}/{p.get('controls')} |")
    return lines


def category_table(summaries, label):
    cats = get(summaries[0], ("extraction", "by_category")) or {}
    if not cats:
        return []
    lines = [f"\n### Extraction by category ({label}, first run)\n", "| Category | Cases | Field accuracy | List F1 | Hallucination |",
             "| --- | --- | --- | --- | --- |"]
    for c, p in cats.items():
        lines.append(f"| {c} | {p['cases']} | {p['field_accuracy']} | {p['list_f1']} | {p['hallucination_rate']} |")
    return lines


def failure_lines(fails, heldout):
    lines = []
    for section, items in fails[0].items():
        for it in items:
            what = it.get("what", "")
            extra = "" if heldout else "".join(f"; {k}: {it[k]}" for k in ("missed", "extra", "gold", "pred", "answer", "reply")
                                               if it.get(k) not in (None, [], ""))
            lines.append(f"- **{section} {it['case_id']}**: {what}{extra[:300]}")
    return lines


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dev", nargs="*", default=[])
    p.add_argument("--heldout", nargs="*", default=[])
    p.add_argument("--title", default="MediaMind evaluation")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    dev_s, dev_f = load(a.dev) if a.dev else ([], [])
    ho_s, ho_f = load(a.heldout) if a.heldout else ([], [])
    cfg = next((get(s, ("config",)) for s in dev_s + ho_s if get(s, ("config",))), {}) or {}

    lines = [f"# {a.title}\n", f"Config: `{cfg.get('name', '?')}` (hash {cfg.get('hash', '?')}). "
             f"Dev runs: {len(dev_s)}. Held-out runs: {len(ho_s)}.\n",
             "| Metric | Dev | Held-out |", "| --- | --- | --- |"]
    for name, path in ROWS:
        if path is None:
            lines.append(f"| **{name}** | | |")
        else:
            lines.append(f"| {name} | {cell(dev_s, path) if dev_s else '–'} | {cell(ho_s, path) if ho_s else '–'} |")
    for s, label in ((dev_s, "dev"), (ho_s, "held-out")):
        if s:
            lines += category_table(s, label) + family_table(s, label)
    judge = get(dev_s[0] if dev_s else (ho_s[0] if ho_s else {}), ("qa", "judge")) or {}
    if judge:
        lines.append(f"\nJudge calibrated (kappa ≥ 0.6 on both labels): {judge.get('calibrated')}.")
    if dev_f:
        lines += ["\n## Dev failures (first run)\n"] + (failure_lines(dev_f, False) or ["None."])
    if ho_f:
        lines += ["\n## Held-out failures (first run, IDs only)\n"] + (failure_lines(ho_f, True) or ["None."])
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        print(f"Wrote {a.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

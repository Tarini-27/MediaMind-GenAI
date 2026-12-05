"""Build the blind labelling sheet (Markdown) and a blank labels CSV from an items file.

Usage:
  python eval/harness/judge/build_sheet.py --items eval/data/judge/calib_v1/items.jsonl

Writes labelling_sheet.md and human_labels.csv next to the items file. Refuses to overwrite a
labels CSV that already has labels in it.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_items, reference_block, rubric_text  # noqa: E402


def sheet(items, rubric, title):
    stand_in = any(it.get("output_origin") == "stand_in" for it in items)
    out = [f"# Judge calibration labelling sheet: {title}", "",
           "Label every item yourself **before** looking at any judge output or `construction_key.csv`.",
           "Write your labels in `human_labels.csv` (columns `correctness`: correct / partial / wrong, "
           "`faithful`: yes / no, `notes`: optional, one line on borderline calls).", ""]
    if stand_in:
        out += ["> The answers in this version are **stand-ins written by Claude** from the dev gold, not real app "
                "outputs. Some are planted with errors. Label what you see; the goal is to test the judge, not the app.", ""]
    out += ["## Rubric (same text the judge gets)", "", rubric, "", "## Items", ""]
    for it in items:
        out += [f"### {it['item_id']}  ({it['item_kind']}, {it['answer_type']}, from {it['source_case']})", "",
                f"**Question:** {it['question']}", "", "```text", reference_block(it), "```", "",
                "**App answer:**", "", "> " + it["answer"].replace("\n", "\n> "), "",
                f"Cited: {', '.join(it.get('cited_ids') or []) or 'none'} (citations are checked by code, ignore them here)", "",
                "correctness: ____   faithful: ____", "", "---", ""]
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--items", required=True, type=Path)
    p.add_argument("--rubric", type=Path)
    args = p.parse_args()
    items = load_items(args.items)
    folder = args.items.parent
    (folder / "labelling_sheet.md").write_text(sheet(items, rubric_text(args.rubric) if args.rubric else rubric_text(), folder.name), encoding="utf-8")
    labels = folder / "human_labels.csv"
    if labels.exists():
        rows = list(csv.DictReader(open(labels, encoding="utf-8")))
        if any((r.get("correctness") or r.get("faithful") or "").strip() for r in rows):
            print(f"{labels} already has labels; left it alone.")
            return
    with open(labels, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "correctness", "faithful", "notes"])
        for it in items:
            w.writerow([it["item_id"], "", "", ""])
    print(f"Wrote {folder / 'labelling_sheet.md'} and {labels} ({len(items)} items)")


if __name__ == "__main__":
    main()

"""Shared pieces for the judge: rubric text, labels, item loading."""
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parents[2]
RUBRIC_PATH = EVAL_DIR / "docs" / "JUDGE_RUBRIC.md"

CORRECTNESS = ["wrong", "partial", "correct"]  # ordered, low to high
FAITHFUL = ["no", "yes"]
LABELS = {"correctness": CORRECTNESS, "faithful": FAITHFUL}
PROMPT_VERSION = "judge_v1"


def rubric_text(path=RUBRIC_PATH):
    """The '## Rubric' section of JUDGE_RUBRIC.md, so the judge and the human read the same rules."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    start = lines.index("## Rubric")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start + 1:end]).strip()


def load_items(path):
    items = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    ids = [it["item_id"] for it in items]
    if len(ids) != len(set(ids)):
        raise SystemExit("Duplicate item_id in " + str(path))
    return items


def reference_block(item):
    """What the labeller and the judge see as the reference for one item."""
    gold = item.get("gold_answer")
    if isinstance(gold, list):
        gold = "; ".join(map(str, gold))
    unit = item.get("gold_unit")
    out = []
    if item.get("expect_abstain"):
        out.append("Expected behaviour: say it is NOT in the saved media (not-found question).")
    elif gold is not None:
        out.append(f"Gold answer: {gold}" + (f" {unit}" if unit else ""))
    if item.get("must_mention"):
        out.append("Must-mention points:\n" + "\n".join(f"  - {p}" for p in item["must_mention"]))
    out.append("Reference facts (what the saved media says):\n" + "\n".join(f"  - {f}" for f in item.get("reference_facts", [])))
    if item.get("source_text"):   # v2 items: machine-made text from the saved media (transcript, OCR, frames)
        out.append("Source text (from the saved media, machine-made, may contain recognition errors):\n"
                   + "\n".join(f"  [{s['media_id']}] {s['text']}" for s in item["source_text"]))
    return "\n".join(out)


def normalise(label_name, value):
    v = (value or "").strip().lower()
    return v if v in LABELS[label_name] else None

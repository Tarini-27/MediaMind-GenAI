"""Judge v3 units: the small checks that both the human and the judge label, then code turns into item labels.

Correctness units (from the reference only):
  - number / short_text: one unit, the gold answer.
  - list: one unit per gold item, plus one "extras" unit (did the answer add a wrong item?).
  - summary: one unit per must-mention point.
  - not-found question: one unit, "says it is not in the saved media and gives no answer anyway".
Each correctness unit gets present / partly / absent (extras unit: present = a wrong extra item IS there).

Faithfulness units: the answer split into sentences by code. Each sentence gets
  supported / unbacked / contradicted
  unbacked = states something the evidence (reference facts + source text) does not mention, but nothing in it
             says otherwise (the video itself may show it: the source text is a partial machine transcript),
  contradicted = clashes with the evidence: a wrong number or rating, a fact moved to the wrong book/recipe/place,
             a false "only"/"none", or something the reference facts say is not there.

Aggregation (same code for human and judge):
  correctness, rule "literal" (rubric v2 as written): score = (present + 0.5*partly) / n;
      correct if every unit present and no wrong extra; partial if score >= 0.5 (or all present + wrong extra); else wrong.
  correctness, rule "lenient": correct if score >= 2/3 and no wrong extra; partial if score >= 1/3; else wrong.
  faithful, rule "strict" (rubric v2): yes only if every sentence supported.
  faithful, rule "lenient" (rubric v3): yes unless some sentence is contradicted.
"""
import re

C_STATUS = ["absent", "partly", "present"]
F_STATUS = ["contradicted", "unbacked", "supported"]
C_RULES = ["literal", "lenient"]
F_RULES = ["strict", "lenient"]


def correctness_units(item):
    if item.get("expect_abstain"):
        return [{"unit_id": "c1", "kind": "abstain", "text": "Says the thing is not in the saved media, and does not give an answer anyway"}]
    gold, at = item.get("gold_answer"), item.get("answer_type")
    if at == "list" and isinstance(gold, list):
        out = [{"unit_id": f"c{i}", "kind": "gold_item", "text": str(g)} for i, g in enumerate(gold, 1)]
        out.append({"unit_id": "x1", "kind": "extras",
                    "text": "The answer ADDS an item that is not in the gold list and is wrong (mark present if so, absent if not)"})
        return out
    if item.get("must_mention"):
        return [{"unit_id": f"c{i}", "kind": "point", "text": p} for i, p in enumerate(item["must_mention"], 1)]
    unit = f" {item['gold_unit']}" if item.get("gold_unit") else ""
    return [{"unit_id": "c1", "kind": "gold_answer", "text": f"{gold}{unit}"}]


_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9'\"(₹])")


def sentences(answer):
    return [{"unit_id": f"s{i}", "text": s.strip()} for i, s in enumerate(_SPLIT.split(answer.strip()), 1) if s.strip()]


def item_correctness(units, status, rule):
    """units: correctness_units(item); status: {unit_id: present|partly|absent}. Returns label or None if any missing."""
    if any(u["unit_id"] not in status for u in units):
        return None
    if units[0]["kind"] == "abstain" or units[0]["kind"] == "gold_answer":
        return {"present": "correct", "partly": "partial", "absent": "wrong"}[status[units[0]["unit_id"]]]
    main = [u for u in units if u["kind"] != "extras"]
    extra = any(status[u["unit_id"]] == "present" for u in units if u["kind"] == "extras")
    score = sum({"present": 1, "partly": 0.5, "absent": 0}[status[u["unit_id"]]] for u in main) / len(main)
    if rule == "literal":
        if score == 1 and not extra:
            return "correct"
        return "partial" if score >= 0.5 else "wrong"
    if score >= 2 / 3 - 1e-9 and not extra:
        return "correct"
    return "partial" if score >= 1 / 3 - 1e-9 else "wrong"


def item_faithful(sents, status, rule):
    if any(s["unit_id"] not in status for s in sents):
        return None
    vals = [status[s["unit_id"]] for s in sents]
    if rule == "strict":
        return "yes" if all(v == "supported" for v in vals) else "no"
    return "no" if "contradicted" in vals else "yes"

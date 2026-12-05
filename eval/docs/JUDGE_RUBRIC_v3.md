# Judge rubric v3 (lenient, checklist; for calib_v3 onward)

Owner: Soumya (Role 1). Chosen 6 Dec 2026 after calib_v2b (kappa below 0.6). Gold and human labels unchanged.
v3 writes down the standard Soumya actually used when labelling calib_v2: an answer that gives the gist is correct,
and an answer is unfaithful only when it clashes with the media, not when it adds a detail the transcript lacks.
v1 (JUDGE_RUBRIC.md) and v2 (JUDGE_RUBRIC_v2.md) are kept.

## How the judge works

The judge no longer gives a holistic label. It makes two small calls per item and code turns them into labels
(harness/judge/units.py, judge_v3.py):

1. Correctness checklist. Units come from the reference only: the gold answer; or each gold list item plus an
   "extras" unit; or each must-mention point; or, for a not-found question, "says it is not in the saved media".
   The judge marks each unit present / partly / absent. It does not see the source text, so extra details,
   true or invented, cannot change correctness.
2. Faithfulness check. Code splits the answer into sentences. The judge marks each supported / unbacked /
   contradicted against the reference facts plus the source text.

## Rubric

**correctness** (score = (present + 0.5 x partly) / number of units, extras unit not counted)
- `correct`: score at least 2/3 and no wrong extra list item. A one-unit question needs that unit present.
- `partial`: score at least 1/3, or a wrong extra list item.
- `wrong`: score below 1/3; says "not found" when the answer exists; answers when it should say "not found".

**faithful**
- `yes`: no sentence is contradicted. A detail the evidence does not mention (`unbacked`) is allowed, because the
  source text is a partial machine transcript and the video may show it.
- `no`: at least one sentence clashes with the evidence: a wrong number or rating, a fact given to the wrong
  book/recipe/place, a false "only"/"none", or something the reference facts say is not there.

Unit labels:
- present: the answer states it (paraphrase, aliases, the reference's rounding are fine). partly: only part of it
  (places named but not the prices the point asks for). absent: not given, different, or "not found".
- Extras unit: present = the answer lists an item not in gold that the reference facts show is wrong.
- supported: every fact in the sentence is in the reference facts or source text. unbacked: something the evidence
  does not mention but does not contradict. contradicted: as under `faithful: no`.

Rules:
- Only the item's reference, reference facts and source text count, never world knowledge.
- When source text and reference facts disagree, the reference facts win.
- Citations, format and tone are ignored (citations are checked by code).

The literal v2 rules can be computed from the same unit labels (rule `literal` / `strict` in kappa_v3.py), so one
judge run reports both.

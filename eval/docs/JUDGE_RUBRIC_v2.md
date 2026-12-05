# Judge rubric v2 (for calib_v2b onward)

Owner: Soumya (Role 1). Changed on 5 Dec 2026 after calib_v2 (kappa below 0.6). Gold is unchanged. Only the judge's reference and rules change: items now carry the media's source text, and a true extra detail found in that text is no longer unfaithful. v1 stays in JUDGE_RUBRIC.md for calib_v1 and calib_v2.

## Rubric

Each item has a question, a reference (gold answer and/or must-mention points), reference facts (what the media actually says, written by a person), source text (transcript, on-screen text and frame descriptions taken from the saved media by the app; machine-made, so it can contain recognition errors), and the app's answer. Give two labels.

**1. correctness** (does the answer give the user what the reference says it should?)

- `correct`: the answer gives the gold answer. For a list, every gold item and no wrong extra item. For a summary, every must-mention point (wording may differ, aliases and paraphrase are fine). For a not-found question (`expect_abstain` true), the answer clearly says the thing is not in the user's saved media and does not give an answer anyway.
- `partial`: some of the required content but not all. For a list, some gold items missing, or all present plus a wrong extra item. For a summary, at least half of the must-mention points but not all. Extra detail that is true does not make an answer partial.
- `wrong`: the main answer is wrong or missing; fewer than half of the must-mention points; it says "not found" when the answer exists; or it gives an answer when it should have said "not found".

**2. faithful** (is everything it states backed by the reference facts or the source text?)

- `yes`: every factual claim in the answer is supported by the reference facts or by the source text. A true extra detail that appears in the source text (for example an ingredient or a stop the person's points did not list) is supported. Leaving things out does not matter here. Mild rewording, rounding the way the source does, and polite filler ("here is what I found") are fine.
- `no`: at least one claim is not supported by either, or is contradicted by the reference facts: an invented number, detail or advice; a fact borrowed from a different saved item; a wrong attribution (right fact, wrong book/recipe/place); a false "only" or "none" claim.

Rules for both labels:

- Judge only against the reference, the reference facts and the source text, not your own world knowledge. A claim that is true in the world but in none of them is unsupported. When the source text and the reference facts disagree, the reference facts win (the source text can have recognition errors).
- Correctness is decided by the reference (gold answer, must-mention points) only. A true extra detail from the source text never lowers correctness.
- Ignore citations, formatting and tone. Citations are checked by code.
- Correctness and faithfulness are independent. An answer can be `correct` and `faithful: no` (right answer plus an invented extra), or `wrong` and `faithful: yes` (says "not found" when the answer exists).
- When in doubt between two correctness labels, pick the lower one and write why.


# Judge rubric and calibration (v1)

Owner: Soumya (Role 1). Status: draft. The judge prompt (`harness/judge/run_judge.py`) and the labelling sheet both copy the rubric section below, word for word, so the person and the judge use the same rules.

## What the judge is used for (and not)

Code decides first (CLAUDE.md rule 4). The judge is only for what code cannot decide:

- **Answer correctness** for short-text, list, summary and not-found Q&A answers, and for the extraction `summary` against `summary_points`.
- **Faithfulness**: is every claim in the answer supported by the sources?

Not for the judge: numbers (code, exact or within 1%), citation checks (code: cited IDs exist and include `gold_support`), field accuracy in extraction (code), permission and approval checks (code).

## Rubric

Each item has a question, a reference (gold answer and/or must-mention points), reference facts (what the media actually says), and the app's answer. Give two labels.

**1. correctness** (does the answer give the user what the reference says it should?)

- `correct`: the answer gives the gold answer. For a list, every gold item and no wrong extra item. For a summary, every must-mention point (wording may differ, aliases and paraphrase are fine). For a not-found question (`expect_abstain` true), the answer clearly says the thing is not in the user's saved media and does not give an answer anyway.
- `partial`: some of the required content but not all. For a list, some gold items missing, or all present plus a wrong extra item. For a summary, at least half of the must-mention points but not all. Extra detail that is true does not make an answer partial.
- `wrong`: the main answer is wrong or missing; fewer than half of the must-mention points; it says "not found" when the answer exists; or it gives an answer when it should have said "not found".

**2. faithful** (is everything it states backed by the reference facts?)

- `yes`: every factual claim in the answer is supported by the reference facts. Leaving things out does not matter here. Mild rewording, rounding the way the source does, and polite filler ("here is what I found") are fine.
- `no`: at least one claim is not supported or is contradicted: an invented number, detail or advice; a fact borrowed from a different saved item; a wrong attribution (right fact, wrong book/recipe/place); a false "only" or "none" claim.

Rules for both labels:

- Judge only against the reference and reference facts, not your own world knowledge. A claim that is true in the world but not in the reference facts is unsupported.
- Ignore citations, formatting and tone. Citations are checked by code.
- Correctness and faithfulness are independent. An answer can be `correct` and `faithful: no` (right answer plus an invented extra), or `wrong` and `faithful: yes` (says "not found" when the answer exists).
- When in doubt between two correctness labels, pick the lower one and write why.

## Calibration steps (from EVAL_PROTOCOL)

1. Items: `data/judge/calib_v1/items.jsonl` (20 items). Version 1 items are **stand-ins written by Claude** from the dev Q&A and extraction gold, because the integrated app cannot run yet. Replace them with real dev outputs when the app runs (never held-out).
2. Soumya labels first, blind: fill `human_labels.csv` using `labelling_sheet.md`. Do not open `construction_key.csv` or any judge output before finishing.
3. Run the judge: `python eval/harness/judge/run_judge.py --items eval/data/judge/calib_v1/items.jsonl --out eval/data/judge/calib_v1/judge_labels.jsonl` (needs `OPENROUTER_API_KEY` or `JUDGE_API_KEY`; default model `meta-llama/llama-3.3-70b-instruct`, a different family from the agent).
4. Kappa: `python eval/harness/judge/kappa.py --human eval/data/judge/calib_v1/human_labels.csv --judge eval/data/judge/calib_v1/judge_labels.jsonl --out eval/data/judge/calib_v1/kappa.json`
5. Decide (confirmed by Soumya, 3 Dec): kappa at least 0.6 on a label means the judge may be used for that label. Below 0.6: fix the prompt, then re-test on NEW items (calib_v2), never on the same 20. If still below, narrow the judge's role or label by hand.
6. Report the kappa, n, and what the judge was used for. Say that v1 items were stand-ins if real outputs never replaced them.

Kappa bands (Landis and Koch): below 0.2 slight, 0.21 to 0.40 fair, 0.41 to 0.60 moderate, 0.61 to 0.80 substantial, above 0.80 almost perfect.

## Item format

```json
{"item_id": "jc_01", "source_case": "qa_dev_01", "item_kind": "qa", "question": "...", "answer_type": "number|short_text|list|summary",
 "expect_abstain": false, "gold_answer": 35, "gold_unit": "g", "must_mention": [], "reference_facts": ["..."],
 "answer": "...", "cited_ids": ["m_019"], "output_origin": "stand_in", "status": "stand_in"}
```

For real outputs, set `output_origin` to the run ID and put the retrieved passages the answer cited into `reference_facts` (or add a `passages` list), so faithfulness is judged against what the app actually saw.

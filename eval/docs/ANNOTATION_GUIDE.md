# MediaMind annotation guide (v0.2 draft)

Owner: Soumya (Role 1). Status: draft; to be tested on 3 media items and frozen as v1.0 (task 5). Items marked **[default]** are proposed values the team can change in review; change them here once and log the change.

## 1. Ground rules

1. Gold is written before the system runs on the case.
2. Gold comes from the media, not from system output. If an AI tool drafts a label, a person must check it against the original media and then remove the `draft` flag.
3. Gold never goes where the system can read it. Held-out cases stay in the locked folder.
4. Every case records who labelled it and when, and which guide version was used.
5. Ambiguity goes to `logs/ambiguity_log.md`: write both readings, decide, and add a rule here. If two labellers still disagree, drop the case.
6. No silent edits after results. Changes after seeing system output go in `logs/correction_log.md`. A case changed after a held-out run counts as a dev case from then on.
7. Own or public media used only for this evaluation (never redistributed), with no private data.

## 2. Case file format (one JSON object per line; final names agreed with other roles)

Extraction:
```json
{"case_id":"ext_001","type":"extraction","media":["media/m_002.mp4"],"gold_record":{"category":"recipe","fields":{"title":"Tomato pasta","ingredients":[{"name":"tomato","quantity":400,"unit":"g"}],"servings":2},"evidence":{"title":{"source":"ocr","span":"Tomato Pasta"},"ingredients[0]":{"source":"speech","span":"400 grams of tomatoes"}}},"variant_group":"g_pasta"}
```
Q&A:
```json
{"case_id":"qa_001","type":"qa","library_id":"lib_01","question":"Which saved recipe uses the most tomatoes?","question_kind":"aggregation","gold_answer":"Tomato pasta","gold_support":["rec_017","rec_023"],"expect_abstain":false}
```

## 3. Categories

The user picks the category at upload (decided 1 Dec); the system does not classify, so there are no classification cases. The labeller uses the chosen category only to know which field list in section 4 applies.

- **recipe** (cooking recipe), **fitness** (workout routine), **travel** (tourist destination), **learning** (learning material).
- **other:** saved and searchable, not extracted.
- **custom** (`custom:<template_name>`): fields come from the user's template.

## 4. Extraction rules

Required and optional fields **[default]**, must match the schemas agreed with Role 2:
- recipe: required title, ingredients (name, quantity, unit), steps; optional servings, total time, dietary tags.
- fitness: required name, exercises (name, sets and reps or duration); optional target muscles, equipment, level, rest.
- travel: required place name, city and country; optional attractions, best time, cost, tips.
- learning: required subject, topic, key concepts; optional definitions or formulas, source type.
- Other: no extraction (extracted text and a short caption only).
- Custom niche: required fields are those marked required in the template.

Null rule: a field has a gold value only when the media shows it; otherwise `null`. A value not supported by the media is a hallucinated field.

Evidence rule: every non-null gold field records `source` (`ocr`, `speech`, `frame_caption`) and a `span`: exact text for `ocr` and `speech`, a short description of what is seen for `frame_caption`. No timestamps for now (may be added at the end). The system must give the same kind of evidence.

Normalisation before comparing (by code) **[default]**: lower case, trimmed, singular and plural equal; quantities converted to grams, millilitres or counts, within 5% is correct, a missing unit is wrong (not missing); times in minutes; sets, reps and durations exact; qualitative amounts ("a pinch") compared as text; names matched by normalised string then by an alias list stored next to the gold files. Cases the code cannot decide go to a short human review.

Field status per run: **correct** (value matches and evidence exists), **wrong**, **missing** (gold has value, system none), **hallucinated** (gold null, system returned a value). Correct value with a cited span that does not exist counts as wrong.

Lists: score each item; extra items are hallucinated, absent items missing; order matters only for steps.

Headline metric: field-level accuracy (share of gold fields correct). Also report hallucination rate, missing rate, record-level exact match.

## 5. Question and answer rules

- Each Q&A case points to a fixed library built from the gold records (not from system output), so retrieval and answering are tested apart from extraction errors **[default; confirm with Roles 2 and 3]**. An end-to-end run with a system-built library is an extra test if time allows.
- Question kinds: lookup; cross-record; aggregation or filter (counts, totals, unit conversion; gold computed by code or spreadsheet); not found (correct behaviour is to abstain; include some close to saved topics); isolation (answer exists only in another user's library; correct is "not found").
- A gold answer has the answer (short fact, number with unit, or list), `gold_support` (record and media IDs that must be cited), and `expect_abstain`.
- Scoring: numbers exact or within 1% when units were converted; lists by set match with precision and recall; short text by the calibrated judge; citations by code (every cited ID exists, cited records include `gold_support`; a correct answer with a missing or invented citation is a citation failure); abstention correct only when the answer says not found and invents nothing; Recall@5 against `gold_support`; faithfulness on a sample.

## 6. Coverage targets **[default]**

60 cases: 30 extraction, 30 Q&A; about 20 dev and 40 held-out.
- Extraction: about 10 dev, 20 held-out; include 2 mixed-topic items (labelled under the category the user would pick) and 1 custom niche; all four categories; clean and messy media (blurry, cropped, noisy audio, on-screen text only); fields that are genuinely absent to test the null rule.
- Q&A: about 10 dev, 20 held-out; every question kind, at least 6 not-found and 3 isolation.
- Variants from the same media or library stay in the same split.

## 7. Labelling workflow

1. Write the gold from the media. 2. A second labeller independently labels about a fifth of the cases (target 90% field agreement). 3. Fix disagreements by changing this guide, not by one-off decisions. 4. Role 4 reviews held-out cases against this guide before they are locked. 5. Version the guide; every case file records the version.

## 8. Open items before v1.0

Final schemas with Role 2; tolerances (5% quantities, 1% converted numbers); whether Q&A uses gold-built libraries; second labeller; location of the held-out folder; whether the instructor expects video-specific cases; whether to add timestamps to evidence later.

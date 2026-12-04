# MediaMind annotation guide (v0.1 draft)

Owner: Soumya (Role 1). Status: draft; to be tested on 3 media items and frozen as v1.0 (task 5). Items marked **[default]** are proposed values the team can change in review; change them here once and log the change.

## 1. Ground rules

1. Gold is written before the system runs on the case.
2. Gold comes from the media, not from system output. If an AI tool drafts a label, a person must check it against the original media and then remove the `draft` flag.
3. Gold never goes where the system can read it. Held-out cases stay in the locked folder.
4. Every case records who labelled it and when, and which guide version was used.
5. Ambiguity goes to `logs/ambiguity_log.md`: write both readings, decide, and add a rule here. If two labellers still disagree, drop the case or mark it `should_review`.
6. No silent edits after results. Changes after seeing system output go in `logs/correction_log.md`. A case changed after a held-out run counts as a dev case from then on.
7. Only media we can redistribute, with no private data.

## 2. Case file format (one JSON object per line; final names agreed with other roles)

Classification:
```json
{"case_id":"cls_001","type":"classification","media":["media/m_001.jpg"],"gold_category":"recipe","should_review":false,"variant_group":"g_pasta","labeller":"soumya","labelled_on":"2026-12-01","guide_version":"1.0"}
```
Extraction:
```json
{"case_id":"ext_001","type":"extraction","media":["media/m_002.mp4"],"gold_record":{"category":"recipe","fields":{"title":"Tomato pasta","ingredients":[{"name":"tomato","quantity":400,"unit":"g"}],"servings":2},"evidence":{"title":{"source":"ocr","span":"Tomato Pasta"},"ingredients[0]":{"source":"speech","span":"400 grams of tomatoes"}}},"variant_group":"g_pasta"}
```
Q&A:
```json
{"case_id":"qa_001","type":"qa","library_id":"lib_01","question":"Which saved recipe uses the most tomatoes?","question_kind":"aggregation","gold_answer":"Tomato pasta","gold_support":["rec_017","rec_023"],"expect_abstain":false}
```

## 3. Classification rules

Categories:
- **recipe** (cooking recipe): shows or describes how to cook something and gives ingredients or steps. A photo of a finished dish with no instructions or ingredients is Other.
- **fitness** (workout routine): lists exercises, with or without sets, reps or time. A motivational clip with no exercises is Other.
- **travel** (tourist destination): about a specific place a person could visit, with at least a place name. A generic landscape with no named place is Other.
- **learning** (learning material): teaches a concept (diagram, formula sheet, notes, lecture screenshot) and contains the concept itself, not just a title.
- **other:** anything that does not meet the four definitions (receipt, meme, pet photo, personal chat screenshot). Saved and searchable, not extracted.
- **custom** (custom niche, `custom:<template_name>`): only for cases built on a user template; label is the template name, fields come from the template.

Decision rules:
1. Choose the category whose definition the media meets, not by topic alone.
2. One media item gets exactly one category and one record (decided 29 Nov). If two categories seem to fit (a travel vlog that also shows a recipe), choose the one the media is mainly about; if that is genuinely unclear, set `should_review: true`.
3. If none is met, the label is Other.
4. `should_review: true` only when genuinely unclear (too blurry to read, or two careful labellers would split). The expected route is then the review queue, not a forced category. Never set it to make a hard case easier.

Scoring: correct when predicted category equals gold, or a `should_review` case goes to the review queue. Report the confusion matrix and Other separately.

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

60 cases: 20 classification, 20 extraction, 20 Q&A; about 20 dev and 40 held-out.
- Classification: about 7 dev, 13 held-out; at least 4 Other, 2 review-queue, 2 mixed-topic items (one main category), 1 custom niche.
- Extraction: about 7 dev, 13 held-out; all four categories; clean and messy media (blurry, cropped, noisy audio, on-screen text only); fields that are genuinely absent to test the null rule.
- Q&A: about 6 dev, 14 held-out; every question kind, at least 4 not-found and 2 isolation.
- Variants from the same media or library stay in the same split.

## 7. Labelling workflow

1. Write the gold from the media. 2. A second labeller independently labels about a fifth of the cases (target 90% field agreement). 3. Fix disagreements by changing this guide, not by one-off decisions. 4. Role 4 reviews held-out cases against this guide before they are locked. 5. Version the guide; every case file records the version.

## 8. Open items before v1.0

Final schemas with Role 2; tolerances (5% quantities, 1% converted numbers); whether Q&A uses gold-built libraries; second labeller; location of the held-out folder; whether the instructor expects video-specific cases; whether to add timestamps to evidence later.

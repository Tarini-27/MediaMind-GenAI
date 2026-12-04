# Record schema proposal for Sam (Role 2) — v0.3 draft, 29 Nov 2026

From: Soumya (Role 1). Purpose: one field list per category, so gold records, the extractor and the checkers use the same names.
Sources: ANNOTATION_GUIDE.md section 4, `main` (app.py SCHEMA), `origin/role4` (db.py `items`, scripts/try_vision.py).
Nothing here is final until Sam agrees. Changes go into ANNOTATION_GUIDE.md and the log.

## 1. Record envelope (all categories)

Use role4's `items` keys, with two renames: `media` -> `file_name`, `kind` -> `media_type`.
Keys: `id, user_id, file_name, media_type, thumb, category, title, tags, text, fields, confidence, created_at`.

- `file_name`: the stored photo or video file (under `data/media/`).
- `media_type`: `image` or `video`.
- `thumb`: preview image file for videos; null for images.

Add:

| Key | Type | Why |
| --- | --- | --- |
| `evidence` | object | Field path -> evidence (section 3). Needed for the evidence check |
| `routed_to_review` | bool | Low confidence (< 0.70 in role4 config) goes to the review queue |

`category` values: `fitness`, `recipe`, `travel`, `learning`, `other`, `custom:<template_name>`.

**One media item = one record = one category** (decided 29 Nov). No multi-record items for now.

## 2. Fields per category (R = required, O = optional, null when not shown)

**recipe**
| Field | Type | R/O | Note |
| --- | --- | --- | --- |
| title | string | R | |
| ingredients | list of {name, quantity, unit} | R | quantity number or text ("a pinch"); unit null if not stated |
| steps | list of string | R | order matters |
| servings | int | O | |
| total_time_min | number | O | minutes |
| dietary_tags | list of string | O | only if stated (e.g. "vegan") |

**fitness**
| Field | Type | R/O | Note |
| --- | --- | --- | --- |
| name | string | R | |
| exercises | list of {name, sets, reps, duration_s} | R | reps or duration_s, whichever is shown |
| target_muscles | list of string | O | |
| equipment | list of string | O | |
| level | string | O | beginner / intermediate / advanced, only if stated |
| rest_s | number | O | seconds |

**travel**
| Field | Type | R/O | Note |
| --- | --- | --- | --- |
| place_name | string | R | |
| city | string | R | null if not shown |
| country | string | R | null if not shown |
| attractions | list of string | O | |
| best_time | string | O | |
| cost | {amount, currency} | O | only if stated |
| tips | list of string | O | |

**learning**
| Field | Type | R/O | Note |
| --- | --- | --- | --- |
| subject | string | R | e.g. "statistics" |
| topic | string | R | e.g. "Bayes' theorem" |
| key_concepts | list of string | R | |
| formulas | list of string | O | as written |
| definitions | list of {term, definition} | O | |
| source_type | string | O | diagram / notes / slide / formula_sheet |

**other**: no fields. Only `title`, `text` (OCR/transcript) and a short caption in `fields.caption`.

**custom:<name>**: fields come from the user's template; template marks which are required.

## 3. Evidence format (one per non-null field or list item)

```json
"evidence": {
  "title":           {"source": "ocr",    "span": "Tomato Pasta"},
  "ingredients[0]":  {"source": "speech", "span": "400 grams of tomatoes"},
  "attractions[1]":  {"source": "frame_caption", "span": "a white fort on a hill"}
}
```
- `source`: `ocr` | `speech` | `frame_caption`.
- `span`: exact text for `ocr` and `speech` (must appear in the record's `text`); a short description of what is seen for `frame_caption`.
- **No timestamps for now** (decided 29 Nov). Gold does not need them. We may add them at the end, once the RAG side is clear.
- The checker marks a field wrong if an `ocr`/`speech` span is not in `text`. `frame_caption` spans cannot be checked exactly by code; they go to the judge or a short human check.

## 4. Where the codebases differ from this

| Topic | main | role4 | This proposal |
| --- | --- | --- | --- |
| Categories | food, travel, fitness, learning, lifestyle, other | recipe, workout, place, learning, other, custom | fitness, recipe, travel, learning, other, custom |
| Fields | recipe-only (ingredients name+quantity as text, steps, oven) + general key_points | loose: recipe, workout exercises+level, place+highlights, learning topic+key_points | section 2 |
| Units | quantity is one string ("200 g") | not defined | separate quantity and unit |
| Evidence | list E1..En {quote, timestamp "MM:SS", kind spoken/visible_text/visual}, fields point by id | none yet | per-field map, span only (no timestamps for now), source ocr/speech/frame_caption |
| Records per media | one | one | one (agreed) |
| Review queue | no | threshold in config, not wired | `routed_to_review` |

Note: main's evidence list (E1, E2 ... with ids) also works for scoring if Sam prefers it. Then only need: `kind` mapped to ocr/speech/frame_caption. Timestamps are ignored for now.

## 5. Questions for Sam

1. Do you accept these field names, or do you want to keep main's? (I adapt gold either way; I need one answer.)
2. Evidence: per-field map (section 3) or main's E1..En list with ids?
3. Units: do you normalise (grams, ml, minutes) before saving, or do you keep the raw text? 
4. Can you use the category names fitness, recipe, travel, learning, other, custom in the merged code?
5. What's the status of RAG, if any issues what are those?

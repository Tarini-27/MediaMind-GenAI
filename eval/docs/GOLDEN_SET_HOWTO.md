# Golden set: what it is and how to build it (v0.1, 29 Nov 2026)

## Golden set vs held-out
- **Golden set** = all cases with a gold answer written by a person from the media (target 60+: 30 extraction, 30 Q&A).
- It is split in two:
  - **Dev (about 20):** used while building. You and the team may look at results and fix things.
  - **Held-out (about 40):** locked. Never shown to the agent builders, never used to tune. Only the harness reads it, only for the final runs (3 repeats).
- So held-out is not a separate dataset. It is the locked part of the golden set.
- All variants of one media item or one library stay in the same split.

## What you need before writing gold
1. Annotation guide v1.0 (after the schema answer from Sam and a test on 3 media).
2. About 30 media items (DATASET_COLLECTION.md): own recordings or public posts (evaluation use only, never redistributed), no private data, metadata stripped. Add each with `eval/harness/add_media.py`.
3. The media manifest (filled by the script).

## Steps
1. **Collect media** and add them with the script. Decide the split per variant group before labelling held-out items; held-out media go in with `--heldout`.
2. **Watch or read each item and write the gold by hand** in the case format (ANNOTATION_GUIDE.md section 2):
   - extraction: one record with fields and evidence (source + span, no timestamps for now); null for anything not shown
   - Q&A: build a small library from gold records, then write questions (lookup, cross-record, aggregation, not found, isolation) with gold_answer, gold_support, expect_abstain
   - every case: labeller, labelled_on, guide_version, variant_group
3. **Second labeller** labels 4 or 5 dev cases on their own; fix the guide where you disagree.
4. **Retrieval queries:** 30+ queries with relevant record IDs (for Recall@5).
5. **Lock held-out:** Tarini reviews the held-out cases against the guide (about 1 hour), then record a checksum and lock date in the held-out README.

## Rules that keep it valid
- Gold is written before the system runs on that case.
- Never copy model output into gold. An AI draft stays marked `draft` until you check it against the media.
- Gold never goes where the system can read it (not in prompts, tools, the index, or the app's data folders).
- Change a held-out case after seeing results → it becomes a dev case; log it.

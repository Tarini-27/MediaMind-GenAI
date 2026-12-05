# Dataset collection checklist (task 6)

Goal: about 30 media items by Mon 30 Nov. They feed 30 extraction cases (the user picks the category, so there are no classification cases). Q&A cases use fixed libraries built from the gold records, so they need no new media.

## Target mix

| Group | Items | Notes |
| --- | --- | --- |
| Recipes | 6 | Include 1 mixed-topic reel (mainly a recipe, with some travel) and 1 blurry or cropped screenshot of a recipe |
| Workouts | 6 | Include 1 video where exercises are only spoken (no on-screen text) and 1 with on-screen text only (no speech) |
| Tourist destinations | 5 | Include 1 with place name only in the caption or overlay |
| Learning material | 5 | Diagram, formula sheet, handwritten or typed notes, lecture slide |
| Other | 5 | Fake receipt (made up), meme, pet photo, fake chat screenshot (made up), landscape with no place name |
| Custom niche | 2 | For example "plant care" or "skincare routine", each with its own template |
| Near-duplicate | 1 | A second copy of one item (re-saved, cropped) to test dedupe |
| **Total** | **30** | At least 8 short videos (3 minutes or less); the rest photos and screenshots |

Make some items clean and some messy: low light, motion blur, cropped, noisy audio, small text, text over busy backgrounds.

## Sourcing rules

- Best: media we make ourselves (record our own cooking or workout clips, photograph our own notes or diagrams, take our own travel photos).
- Allowed: public posts (for example Instagram reels and carousels), used only to evaluate this project. Write the source link in the manifest. Never redistribute them or commit them to git (decided 2 Dec; licence rule relaxed).
- Anyone who appears must agree. Prefer no faces.

## Naming and folders

- Files: `m_001_recipe_reel.mp4`, `m_002_workout_photo.jpg` (media ID, then a short label). Media IDs never change.
- Folder: `eval/data/media/`. Git-ignore large files; keep a copy in shared storage and put the link in `docs/TEAM_ASKS.md`.
- Manifest: `eval/data/media_manifest.csv` with these columns:

```
media_id,filename,type,duration_s,expected_group,difficulty,source,has_private_data,variant_group,split,notes
```

`type` = photo | screenshot | video. `difficulty` = clean | messy. `has_private_data` must be `no` for every row. `split` is left empty now and set at the end (dev or heldout), by variant group, never splitting a group.

## Rough split

About one third of the groups go to dev (around 10 items, enough for 20 dev cases) and the rest to held-out. Keep near-duplicates and variants together. Decide the split after collecting everything, and write it into the manifest once.

## Checks before moving on

- 30 rows in the manifest, all fields filled, `has_private_data` = no everywhere.
- Every video is 3 minutes or less and has working audio or is deliberately silent (noted).
- Someone other than me opens 5 random files to confirm they play and contain nothing private.

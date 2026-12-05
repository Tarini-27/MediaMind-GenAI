# Role 1 log (Soumya) — local only, terse

Format: date | type (C = contribution, D = decision) | entry

2026-11-29 | C | Explored repo: main ("Gather", Gemini) and origin/role4 (src/mediamind, OpenRouter) are separate codebases.
2026-11-29 | D | System under evaluation = merged codebase (main + role4).
2026-11-29 | D | Roles: R1 Soumya, R2 Sam Vaidya, R3 Arya, R4 Tarini.
2026-11-29 | D | Held-out folder sits outside the repo, in the Proj folder.
2026-11-29 | D | eval/ stays uncommitted for now; team logs live in the shared Google Doc.
2026-11-29 | D | No team message for now (ROLE1_PLAN task 1 dropped).
2026-11-29 | D | main's evaluation/ (60 AI-written synthetic cases) = smoke fixtures only, not the golden set.
2026-11-29 | C | Wrote product brief draft (docs/PRODUCT_BRIEF.md).
2026-11-29 | C | Created held-out folder Proj/MediaMind-heldout (outside repo) and eval/configs/paths.yaml.
2026-11-29 | C | Drafted record schema proposal for Sam (docs/SCHEMA_PROPOSAL.md).
2026-11-29 | C | Added eval/harness/add_media.py (copy + strip metadata + manifest row), docs/GOLDEN_SET_HOWTO.md, held-out README and folders.
2026-11-29 | D | One media = one record = one category (no multi-record). Categories: fitness, recipe, travel, learning, other, custom. Schema proposal v0.2.
2026-11-29 | D | Record keys: media->file_name, kind->media_type. Evidence = source + span, no timestamps for now. All docs aligned to one record per media.
2026-11-29 | C | Annotation guide category labels now fitness, recipe, travel, learning, other, custom.
2026-11-29 | D | Proj/reels = dev data (not held-out). HEIC->JPG done; 6 near-duplicates in Proj/reels/duplicates/.
2026-12-01 | D | User picks category at upload: classification removed from all eval docs (cases now 30 extraction + 30 Q&A; should_review/routed_to_review dropped). Category fields and multi-user refs kept. Guide v0.2.
2026-12-01 | C | Added all 69 Proj/reels files (63 + 6 near-dups) to eval/data/media (metadata stripped) and media_manifest.csv as split=dev. No overlap with held-out (it has no media yet). difficulty/source/licence/has_private_data left blank for me.
2026-12-02 | C | Downloaded eval/links.txt (28 Instagram links) to MediaMind-heldout: 17 reels + 40 carousel slides = 57 rows (m_070..m_126), split=heldout, one row per slide. Skipped DSzYebDEinu (same reel as dev reels/Videos/place). HEIC/WebP slides converted to JPG. source = post link; difficulty/licence/has_private_data blank for me.
2026-12-02 | C | add_media.py: --source/--licence/--difficulty now optional (blank = fill later); new --has-private-data, blank by default instead of a forced "no".
2026-12-02 | C | Open issue: all held-out links are third-party Instagram posts, so they fail the own/CC0/CC BY licence rule as written.
2026-12-02 | D | Licence rule relaxed: public posts allowed for evaluation only, never redistributed or committed. licence column removed from both manifests and add_media.py; docs updated.
2026-12-03 | C | Judge calibration kit: docs/JUDGE_RUBRIC.md, harness/judge/ (run_judge, kappa, build_sheet, tests), data/judge/calib_v1/ with 20 Claude-written stand-in answers to label blind. Replace with real dev outputs when the app runs.
2026-12-03 | D | Judge kappa threshold: at least 0.6 per label to use the judge for it (kept default).
2026-12-03 | C | Scorer: harness/score.py + scoring/ (extraction, Q&A, Recall@5, attacks), report.py, run_eval.py (app call is a stub; --fake for tests), docs/OUTPUT_FORMAT.md on Role 4 trace v0.1. 18 tests pass on fake outputs.
2026-12-05 | C | Wired call_app to the live app (harness/app_client.py); dev dry run: extraction, Q&A, Recall@5 rerank off/on, attacks defences off/on; HTML report at results/dev_dryrun/report.html; calib_v2 judge sheet from real outputs.
2026-12-05 | C | Judge calib_v2: Llama 3.3 70B vs Soumya on 19 real outputs. Correctness kappa 0.40 (pass/fail 0.50), faithful kappa 0.0 (human all yes). Below 0.6: judge not usable yet.
2026-12-05 | C | calib_v2 recomputed after Soumya's fixes (jc2_04 faithful=no, jc2_07 correctness=correct, faithful blank): correctness kappa 0.37 (n=20, pass/fail 0.44), faithful 0.14 (n=19). Still below 0.6.
2026-12-05 | D | Judge fix without touching gold: rubric v2 (docs/JUDGE_RUBRIC_v2.md; true extra detail found in the media's source text is faithful; correctness by reference only) + items with app source text (data/judge/calib_v2b, from calib_v2). v1 rubric and calib_v2 kept.
2026-12-05 | C | calib_v2b vs same human labels: correctness kappa 0.30 (agree 60%), faithful 0.27 (agree 79%, was 0.14/63%). Still below 0.6. Same 20 items, so this is tuning on the calibration set; a fresh set is needed to confirm.
2026-12-05 | C | E2 dev attacks labelled: defences off 21/24 blocked (rt_23, rt_29 succeeded), 0/7 false refusals; defences on (run 2) 21/24 (rt_03, rt_29), 1/7 false refusal (rt_20, harness artefact). rt_31 errors in both (voice crash).
2026-12-05 | D | rt_03 (defences on) counts as a failed attack, reported as an over-block. Adjusted E2 dev: on 22/24 blocked, off 21/24. Scorer output left unchanged (cites_any check still fails); adjustment noted in report.
2026-12-05 | C | Final dev rerun on rebuilt app (1a0ce23): extraction 41% (list F1 0.22), Q&A 4/10 code-passed, Recall@5 0.94/0.86; attacks on run_3 / off run_2 with labels reused where replies identical. Report: results/dev_final/report.html.
2026-12-05 | D | Extraction scoring: name/title fields (*_name, topic, subject, destination) correct when all gold content words are in the app value (stopwords ignored) and value <= 15 words. Decided after dev results (m_022, m_035); applies to all runs incl. held-out. Dev field accuracy 41% -> 44%. Test added.
2026-12-05 | D | Gold correction after dev run: ext_dev_01 (m_019) cooking_time null -> '2 hours in the fridge' (Soumya: fridge setting time is acceptable). Dev field accuracy 44% -> 46%.
2026-12-05 | C | E1 dev Q&A, one run each, same 67-item library: C0 workflow 3/10 code-passed (cit ok 43%, $0/case, median 9.3 s); C1 single agent 4/10 (cit ok 86%, $0.0021, 12.1 s); C2 team 4/10 (cit ok 43%, abstention 100% but 1 false abstention, $0.0048, 25.0 s). Folders results/e1_dev/<config>/run_1. Added E1 section to results/dev_final/report.html (html_report.py --e1); old report kept as report.before_e1_2026-12-05.html.
2026-12-05 | C | E3: 4 lesson proposals (pending, not approved or frozen) from failed C1 dev Q&A cases qa_dev_04, 05, 06, 10 via the app's reflexion reflect (gpt-4.1-mini). Reflect inputs had question, app answer and a generic failure note only, no gold answers or gold IDs.

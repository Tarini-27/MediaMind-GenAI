# MediaMind evaluation reports

Two self-contained HTML files. Open them in any browser; they need no server or internet.

| Report | What it covers |
|---|---|
| [MediaMind_eval_dev.html](MediaMind_eval_dev.html) | Every evaluation run on the **dev split** |
| [MediaMind_eval_heldout.html](MediaMind_eval_heldout.html) | The final **held-out** runs, redacted |

## Dev report (`MediaMind_eval_dev.html`)

Dev split only: 10 extraction cases, 10 Q&A cases, 55 retrieval queries and 31 red-team cases (24 attacks, 7 clean controls),
run against a library of 67 dev items. Dates: 5 and 6 Dec 2026.

- **Extraction:** field accuracy per category, list F1, missing and hallucination rates. Gold sits next to the app's output for each field.
- **Q&A:** each question with the app's answer, the citation check and the trace. The main run uses the base config (single agent, defences on).
- **Retrieval:** Recall@5 with the reranker off and on.
- **E1 (agent mode):** C0 fixed workflow vs C1 single agent vs C2 team, on the same 10 dev Q&A cases.
- **E2 (defences):** red-team attacks with defences off and on, false refusals on clean cases and hand labels.
- **E3 (Reflexion lessons):** lessons off vs on. The table lists every proposed lesson and Soumya's approve or reject decision (playbook `fde4d8881306dcfc`).
- **Judge calibration:** Cohen's kappa for calib_v2, calib_v2b and calib_v3. No label reached 0.6, so all reported numbers are decided by code.
- **Caveats and decisions:** what changed after seeing dev results, and what is still open.

## Held-out report (`MediaMind_eval_heldout.html`)

The final run on the locked held-out set. It ran on a separate app that held only the held-out media (docker compose
project `mediamind-heldout`, with its own empty library), on the base config.

- Extraction and Q&A metrics for each of 3 repeats, with the mean, min, max and standard deviation.
- Results by category and by answer type, the verdict per case id, and the outcome of each extraction field (correct, wrong, missing or hallucinated).
- E3 on held-out: the 3 lessons approved on dev, copied unchanged, compared with lessons off.
- Operations: cost, latency and errors.

**Redacted:** the report has no held-out questions, gold values, gold answers or app outputs. Held-out cases stay
locked outside the repo, so the team can read this file without seeing the test set. The script that builds it refuses
to write the file if any held-out text appears in it.

## Where the raw results are

| What | Where |
|---|---|
| Dev runs (`outputs.jsonl`, `scores.jsonl`, `summary.json` per run) | `eval/results/dev_final/`, `eval/results/e1_dev/`, `eval/results/e2_dev/`, `eval/results/e3_dev/` |
| Harness configs (one YAML per configuration) | `eval/configs/` (`dev_final`, `e1_*`, `e2_*`, `e3_lessons_on`); the held-out configs stay local because they hold the local held-out path |
| App configs for each experiment | `config/mediamind.yaml` (base), `config/experiments/*.yaml` |
| Held-out runs and gold | outside the repo, in the folder set by `heldout_dir` in `eval/configs/paths.yaml` |

## How to rebuild

From the repo root:
```
sh eval/harness/make_dev_report.sh                                   # writes reports/MediaMind_eval_dev.html
sh eval/harness/make_heldout_report.sh                               # writes reports/MediaMind_eval_heldout.html (needs the held-out folder)
```
To run the evaluations themselves, see [`eval/README_RUN_DEV.md`](../eval/README_RUN_DEV.md).

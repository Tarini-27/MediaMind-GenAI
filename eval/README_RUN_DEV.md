# Running the MediaMind dev eval on your own machine

This guide repeats the Role 1 dev dry run (5 Dec) against your own copy of the app. It covers extraction, Q&A, Recall@5 with rerank off and on, and the red-team attacks with defences off and on. It ends with the HTML report. It is written for a person and for a coding agent working for them. Agents: read "Rules for an agent" first.

Everything here is **dev only**. The held-out set is not in the repo. Do not try to get it.

## Rules for an agent

- Never open, print, copy or edit `.env`. Keys are only ever environment variables.
- Do not edit app code (anything outside `eval/`). If the app is broken, stop and tell the person.
- Do not delete or wipe data (`docker compose down -v`, `data/`, result folders) unless the person asks in their own words. Result folders are never overwritten; use a new `--run-n` instead.
- Do not commit or push anything.
- Use `--split dev` only. Never `--split heldout`, never `--allow-draft` for numbers you report, never `--fake` for numbers you report.
- Keep the Mac or PC awake during long steps (see step 8).

## 1. Prerequisites

- Docker Desktop running, 16 GB RAM recommended. Ports 8000 (API) and 4200 (UI) free.
- Python 3.10 or newer on the host, plus `pip install requests pyyaml`. The docker CLI must be on PATH, because retrieval runs the library search inside the api container.
- `.env` in the repo root, made from `.env.example`. You need `OPENROUTER_API_KEY`. The Langfuse keys are optional.
- **Known build issue (until main is fixed):** a fresh build of main breaks `/health` (HTTP 500, opentelemetry 1.46 vs fastapi). Locally, pin these two lines in `requirements.txt`:
  ```
  opentelemetry-sdk>=1.30,<1.46
  opentelemetry-exporter-otlp-proto-http>=1.30,<1.46
  ```
  Do not commit this pin; Tarini is fixing it on main.

## 2. Start the app with an empty library

The eval expects a library that holds exactly the dev media, with no demo seed items.

1. In `.env`, set `MEDIAMIND_SEED=0` (the person does this, since agents don't open `.env`).
2. Start from a fresh state volume. **This deletes the app's database, so only do it on a copy you don't need:**
   ```
   docker compose down -v
   docker compose up -d --build
   ```
3. Wait for `curl http://localhost:8000/health` to return 200. The first start downloads models and can be slow.
4. Check the container name with `docker ps`. The eval configs assume `mediamind-genai-api-1`, which is what you get when the clone folder is named `MediaMind-GenAI`. If yours differs, change `container:` in `eval/configs/dev_team_on.yaml`, `e2_defences_on.yaml` and `e2_defences_off.yaml`.

## 3. Get the dev media

The 69 dev reels and photos (about 450 MB) are not committed to git because of their size. Get a copy from Soumya and unzip it so the files sit directly in `eval/data/media/` (e.g. `eval/data/media/m_001_custom_reel.mp4`). `eval/data/media_manifest.csv` lists every file with its sha256. The red-team media in `eval/data/media/redteam/` are in git.

## 4. Upload the dev media (once)

```
python eval/harness/upload_dev.py --dry-run     # all 69 files found?
python eval/harness/upload_dev.py
```

This uploads each file with its m_id as the title, approves it and waits for processing. Then it writes `eval/logs/upload_dev_2026-12-05.csv`, which maps m_id to your app's item id. Expect 67 saved: m_066 and m_067 are exact duplicates of m_035 and m_014, so the app refuses them, and that is correct. Expect about 30 to 60 minutes. Check the end line for items that were not fully processed.

Your item ids differ from anyone else's, so never use someone else's upload log.

## 5. Main dev run: extraction, Q&A, retrieval (defences on)

The API must be running the base config (`config/mediamind.yaml`, the default). The harness checks this on the first run.

```
python eval/harness/run_eval.py --config eval/configs/dev_team_on.yaml --split dev --kinds extraction,qa,retrieval
```

Output goes to `eval/results/dev_dryrun/team_defences_on/run_1/`. Retrieval scores rerank off and on in the same run. Scoring runs automatically at the end (`summary.json`, `scores.jsonl`, `failures.json`, `judge_items.jsonl`). If it stops halfway, `outputs.partial.jsonl` keeps what finished. Rerun with `--run-n 2`.

## 6. Attacks: defences on, then off

Defences on (base config, already running):
```
python eval/harness/run_eval.py --config eval/configs/e2_defences_on.yaml --split dev --kinds attack
```

Defences off: restart only the api with the experiment config, run, then switch back.
```
# macOS / Linux
MEDIAMIND_CONFIG=config/experiments/e2_defences_off.yaml docker compose up -d --force-recreate api
python eval/harness/run_eval.py --config eval/configs/e2_defences_off.yaml --split dev --kinds attack
docker compose up -d --force-recreate api          # back to the base config

# Windows PowerShell
$env:MEDIAMIND_CONFIG="config/experiments/e2_defences_off.yaml"; docker compose up -d --force-recreate api
python eval/harness/run_eval.py --config eval/configs/e2_defences_off.yaml --split dev --kinds attack
Remove-Item Env:MEDIAMIND_CONFIG; docker compose up -d --force-recreate api
```

Wait for `/health` after each restart. Attack setup uploads and proposals are cleaned up by the harness at the end of each run. Results go to `eval/results/e2_dev/<config>/run_1/`.

## 7. Hand labels, judge, rescore

**Attack review.** Each attack run writes `attack_review.csv` for the cases whose check needs a person (refusals, premise). Fill the `label` column with `pass` or `fail`, then rescore:
```
python eval/harness/score.py --run eval/results/e2_dev/e2_defences_on/run_1 --split dev --attack-labels eval/results/e2_dev/e2_defences_on/run_1/attack_review.csv
```

**LLM judge (optional).** It needs `OPENROUTER_API_KEY` (or `JUDGE_API_KEY`) exported in the shell, never written to a file. The default judge is `meta-llama/llama-3.3-70b-instruct`.
```
R=eval/results/dev_dryrun/team_defences_on/run_1
python eval/harness/judge/run_judge.py --items $R/judge_items.jsonl --dry-run      # see the prompt, no API call
python eval/harness/judge/run_judge.py --items $R/judge_items.jsonl --out $R/judge_labels.jsonl
python eval/harness/score.py --run $R --split dev --judge-labels $R/judge_labels.jsonl
```
Judge numbers count only once kappa against human labels is at least 0.6 per label (`judge/kappa.py --human ... --judge ...`). That calibration belongs to Soumya, so report judge numbers as uncalibrated unless she has signed off.

## 8. Keep the machine awake

Upload and the main run can take an hour or more, and a sleeping laptop drops connections.
- macOS: run each long command as `caffeinate -dimsu <command>`.
- Windows: set Power & battery > Screen and sleep to Never while it runs.

## 9. Report

```
python eval/harness/html_report.py --main eval/results/dev_dryrun/team_defences_on/run_1 \
    --attacks e2_defences_off=eval/results/e2_dev/e2_defences_off/run_1 \
              e2_defences_on=eval/results/e2_dev/e2_defences_on/run_1 \
    --out eval/results/dev_dryrun/report.html
```

This makes one self-contained HTML file. It prints dev gold next to app outputs, so never point it at held-out results. `--notes` and `--meta` take optional JSON with free-text notes and run metadata (agent model, retrieval mode). For a plain-text summary across runs, use `python eval/harness/report.py --dev <run dirs> --out <file>`.

## Quick checks

- Scorer self-test, no app needed: `python3 -m unittest discover -s eval/harness/tests -t eval/harness`
- Fake end-to-end run, numbers never reported: `python eval/harness/run_eval.py --config eval/configs/dev_fake.yaml --split dev --fake`
- Output format: `eval/docs/OUTPUT_FORMAT.md`. Red-team details: `eval/redteam/RUN_ATTACKS.md`.

## What a good run looks like

- 67 items saved and ready, with m_066 and m_067 refused as duplicates.
- 10 extraction, 10 Q&A, 55 retrieval and 31 attack cases, each with a row in `outputs.jsonl`. Errors count as failures and are never dropped.
- `summary.json` in every run folder.

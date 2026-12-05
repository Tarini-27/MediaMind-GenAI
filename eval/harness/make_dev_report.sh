#!/bin/sh
# Rebuild the full dev report (all dev evaluations in one HTML). Run from the repo root.
# PY defaults to python3 (needs pyyaml + requests only for the harness, not for this script).
PY=${PY:-python3}
OUT=${1:-reports/MediaMind_eval_dev.html}
$PY eval/harness/html_report.py \
  --main eval/results/dev_final/c1_defences_on/run_1 \
  --attacks team_defences_off=eval/results/e2_dev/e2_defences_off/run_1 team_defences_on=eval/results/e2_dev/e2_defences_on/run_2 single_defences_off=eval/results/e2_dev/e2_defences_off/run_2 single_defences_on=eval/results/e2_dev/e2_defences_on/run_3 \
  --e1 C0_workflow=eval/results/e1_dev/e1_c0_workflow/run_1 C1_single_agent=eval/results/e1_dev/e1_c1_single_agent/run_1 C2_team=eval/results/e1_dev/e1_c2_team/run_1 \
  --e3 lessons_off=eval/results/e1_dev/e1_c1_single_agent/run_1 lessons_on=eval/results/e3_dev/e3_lessons_on/run_1 \
  --judge calib_v2=eval/data/judge/calib_v2/kappa.json calib_v2b=eval/data/judge/calib_v2b/kappa.json calib_v3=eval/data/judge/calib_v3/kappa_v3.json \
  --notes eval/results/dev_final/report_notes.json --meta eval/results/dev_final/report_meta.json \
  --title "dev split, all evaluations" --out "$OUT"

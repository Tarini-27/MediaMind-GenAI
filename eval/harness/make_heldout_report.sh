#!/bin/sh
# Rebuild the redacted held-out report (scores and case ids only). Run from the repo root.
PY=${PY:-python3}
# Held-out folder: $HELDOUT_DIR, else heldout_dir from eval/configs/paths.yaml (local only, not in git).
H=${HELDOUT_DIR:-$(sed -n 's/^heldout_dir:[[:space:]]*//p' eval/configs/paths.yaml 2>/dev/null | tr -d "\"'")}
[ -n "$H" ] || { echo "Set HELDOUT_DIR or heldout_dir in eval/configs/paths.yaml"; exit 1; }
OUT=${1:-reports/MediaMind_eval_heldout.html}
$PY eval/harness/heldout_report.py \
  --runs $H/results/heldout_final/c1_defences_on/run_1 $H/results/heldout_final/c1_defences_on/run_2 $H/results/heldout_final/c1_defences_on/run_3 \
  --e3 $H/results/heldout_e3/e3_lessons_on/run_1 \
  --upload-log $H/logs/upload_heldout_2026-12-06.csv \
  --judge calib_v2=eval/data/judge/calib_v2/kappa.json calib_v2b=eval/data/judge/calib_v2b/kappa.json calib_v3=eval/data/judge/calib_v3/kappa_v3.json \
  --notes eval/results/heldout_report_notes.json --out "$OUT"
# Hide the local held-out path in the report.
sed -i.bak "s#$H#\&lt;heldout_dir\&gt;#g" "$OUT" && rm -f "$OUT.bak"

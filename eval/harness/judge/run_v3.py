"""One command for judge v3 calibration: check which judge models OpenRouter has, run the checklist judge
with each, then print the kappa table against the human labels.

Usage (from the repo root, key exported in this shell only, never written to a file):
  export OPENROUTER_API_KEY=...        # or JUDGE_API_KEY
  python3 eval/harness/judge/run_v3.py
  python3 eval/harness/judge/run_v3.py --models anthropic/claude-sonnet-4.5     # just one model

Judge models must not be OpenAI (agents, rerank) or Google (media extraction) family.
Each model costs about 40 short calls on 20 items. Results: eval/data/judge/calib_v3/.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parents[1]
DEFAULT_MODELS = ["meta-llama/llama-3.3-70b-instruct", "anthropic/claude-sonnet-4.5",
                  "qwen/qwen3-235b-a22b-2507", "deepseek/deepseek-chat-v3.1"]
BANNED = ("openai/", "google/")


def available():
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as r:
        return {m["id"] for m in json.loads(r.read())["data"]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    p.add_argument("--items", type=Path, default=EVAL / "data/judge/calib_v2b/items.jsonl")
    p.add_argument("--human", type=Path, default=EVAL / "data/judge/calib_v2b/human_labels.csv")
    p.add_argument("--out-dir", type=Path, default=EVAL / "data/judge/calib_v3")
    a = p.parse_args()
    if not (os.environ.get("JUDGE_API_KEY") or os.environ.get("OPENROUTER_API_KEY")):
        raise SystemExit("Export OPENROUTER_API_KEY (or JUDGE_API_KEY) in this shell first.")
    have = available()
    details = []
    for m in a.models:
        if m.startswith(BANNED):
            print(f"skip {m}: same family as the app's models"); continue
        if m not in have:
            fam = m.split("/")[0] + "/"
            print(f"skip {m}: not on OpenRouter. Same family there: {sorted(i for i in have if i.startswith(fam))[:10]}"); continue
        out = a.out_dir / f"details_{m.replace('/', '_').replace(':', '_')}.jsonl"
        if out.exists() and out.stat().st_size:
            print(f"reuse {out.name} (delete it to rerun)")
        else:
            print(f"== judging with {m}", flush=True)
            subprocess.run([sys.executable, str(HERE / "judge_v3.py"), "--items", str(a.items), "--out", str(out), "--model", m], check=False)
        if out.exists() and out.stat().st_size:
            details.append(out)
    if not details:
        raise SystemExit("No model produced results.")
    subprocess.run([sys.executable, str(HERE / "kappa_v3.py"), "--items", str(a.items), "--human", str(a.human),
                    "--details", *map(str, details), "--out", str(a.out_dir / "kappa_v3.md")], check=False)


if __name__ == "__main__":
    main()

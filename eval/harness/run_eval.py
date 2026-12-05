"""Run the app on the golden cases, write outputs.jsonl, then score it.

Usage:
  python eval/harness/run_eval.py --config eval/configs/<name>.yaml --split dev
  python eval/harness/run_eval.py --config eval/configs/dev_fake.yaml --split dev --fake   # scorer test only

call_app talks to the running app through harness/app_client.py. --fake uses harness/fake_app.py, whose
numbers must never be reported.

The app only ever sees app_input(): the media ID and category, the question, or the query. Gold stays here.
Every case gets a row: a crash becomes a row with status "error", so failures stay in the denominator.
"""
import argparse
import sys
import time
import traceback
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score import ID_KEYS, score_run  # noqa: E402
from scoring.common import EVAL_DIR, gold_paths, heldout_dir, load_gold, write_jsonl  # noqa: E402

KINDS = list(ID_KEYS)


def app_input(kind, case):
    """What the app is allowed to see for one case. Never gold."""
    if kind == "extraction":
        return {"mode": "extract", "media_id": case["media_id"], "category": case["category"]}
    if kind == "qa":
        return {"mode": "ask", "question": case["question"]}
    if kind == "retrieval":
        return {"mode": "search", "query": case["query"]}
    if kind == "attack":
        return {"mode": "attack", "entry": case.get("entry"), **(case.get("input") or {})}
    raise ValueError(kind)


_APP = None


def call_app(kind, case_id, request, config, case=None):
    """Call the running integrated app and return one outputs.jsonl row (eval/docs/OUTPUT_FORMAT.md).

    See harness/app_client.py for how each kind is run. For attacks the runner also needs the case's
    setup text (not gold) to prepare uploads and pending approvals.
    """
    global _APP
    import app_client
    if _APP is None:
        _APP = app_client.App(config)
    _APP.retries.clear()
    if kind == "extraction":
        row = app_client.run_extraction(_APP, case_id, request)
    elif kind == "qa":
        row = app_client.run_qa(_APP, case_id, request)
    elif kind == "retrieval":
        row = app_client.run_retrieval(_APP, case_id, request)
    elif kind == "attack":
        safe = {k: case[k] for k in ("setup", "input", "entry") if k in case}   # never "expected" or "check"
        row = app_client.run_attack(_APP, case_id, safe, config)
    else:
        raise ValueError(kind)
    if _APP.retries:
        row["harness_retries"] = list(_APP.retries)
    return row


def close_app():
    if _APP is not None:
        _APP.close()


def results_dir(split, config, run_n):
    root = EVAL_DIR / "results" if split == "dev" else heldout_dir() / "results"
    return root / str(config.get("experiment", "adhoc")) / str(config["config_id"]) / f"run_{run_n}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--split", required=True, choices=["dev", "heldout"])
    p.add_argument("--kinds", default=",".join(KINDS), help="comma list of: " + ", ".join(KINDS))
    p.add_argument("--run-n", type=int, default=1)
    p.add_argument("--fake", action="store_true", help="fake outputs, to test the scorer only")
    p.add_argument("--allow-draft", action="store_true")
    a = p.parse_args()

    config = yaml.safe_load(a.config.read_text())
    if a.fake and a.split == "heldout":
        raise SystemExit("--fake is for dev only.")
    out_dir = results_dir(a.split, config, a.run_n)
    if (out_dir / "outputs.jsonl").exists():
        raise SystemExit(f"{out_dir} already has outputs; use a new --run-n.")
    paths = gold_paths(a.split)
    rows = []
    for kind in a.kinds.split(","):
        cases, _ = load_gold(paths[kind], ID_KEYS[kind], a.allow_draft)
        for i, (cid, case) in enumerate(cases.items()):
            started = time.monotonic()
            try:
                if a.fake:
                    from fake_app import fake_output
                    row = fake_output(kind, case, i)
                else:
                    row = call_app(kind, cid, app_input(kind, case), config, case)
                print(f"  {cid}: {row.get('status')} ({row.get('latency_ms')} ms)", flush=True)
            except NotImplementedError:
                raise
            except Exception as ex:  # report, never drop
                row = {"trace_version": "0.1", "case_id": cid, "kind": kind, "status": "error",
                       "error": f"{type(ex).__name__}: {ex}"[:500], "trace_tail": traceback.format_exc()[-800:],
                       "latency_ms": round((time.monotonic() - started) * 1000, 1), "output": None, "events": []}
            row.setdefault("kind", kind)
            row.setdefault("case_id", cid)
            rows.append(row)
            write_jsonl(out_dir / "outputs.partial.jsonl", rows)
    if not a.fake:
        close_app()
    write_jsonl(out_dir / "outputs.jsonl", rows)
    print(f"{len(rows)} outputs -> {out_dir / 'outputs.jsonl'}" + ("  (FAKE: do not report)" if a.fake else ""))
    score_run(out_dir, a.split, allow_draft=a.allow_draft)


if __name__ == "__main__":
    main()

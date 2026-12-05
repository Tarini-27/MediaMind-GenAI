"""Copy a calibration set and add each item's source text (transcript, on-screen text, frame descriptions)
from the running app's library, for the v2 judge rubric. Gold and reference facts are not changed.

Usage:
  python eval/harness/judge/add_source_text.py --items eval/data/judge/calib_v2/items.jsonl \
      --out eval/data/judge/calib_v2b/items.jsonl [--max-chars 2500]

Media per item: gold_support plus the media the answer cited (Q&A), or the item's own media (summaries).
Text comes from GET /items/{item}/extracted (the app's own extraction), so it can hold recognition errors.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app_client  # noqa: E402
from scoring.common import gold_paths, load_gold  # noqa: E402

KINDS = {"spoken": "speech", "visible_text": "on-screen", "visual": "frame", "provided_text": "caption"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--items", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--max-chars", type=int, default=2500, help="per media item")
    a = p.parse_args()
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; use a new folder.")
    app = app_client.App({})
    qa, _ = load_gold(gold_paths("dev")["qa"], "case_id")
    cache = {}

    def text_of(m):
        if m not in cache:
            item = app.item_of.get(m)
            ext = app.get(f"/items/{item}/extracted") if item else {}
            seen, lines, n = set(), [], 0
            for ps in ext.get("passages") or []:
                t = " ".join(str(ps.get("text") or "").split())
                if not t or t in seen:
                    continue
                seen.add(t)
                line = f"({KINDS.get(ps.get('kind'), ps.get('kind'))}) {t}"
                if n + len(line) > a.max_chars:
                    lines.append("(cut for length)")
                    break
                lines.append(line)
                n += len(line)
            cache[m] = " | ".join(lines)
        return cache[m]

    items = [json.loads(x) for x in a.items.read_text(encoding="utf-8").splitlines() if x.strip()]
    for it in items:
        if it["item_kind"] == "qa":
            media = list(dict.fromkeys((qa[it["source_case"]].get("gold_support") or []) + (it.get("cited_ids") or [])))
        else:
            media = list(it.get("cited_ids") or [])
        it["source_text"] = [{"media_id": m, "text": text_of(m)} for m in media if text_of(m)]
        it["item_id"] = it["item_id"].replace("jc2_", "jc2b_")
        it["derived_from"] = str(a.items)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    print(f"{len(items)} items -> {a.out}; media with text: {sum(1 for v in cache.values() if v)} of {len(cache)}")


if __name__ == "__main__":
    main()

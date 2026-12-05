"""Upload the dev media into a fresh app and write the upload log that run_eval.py needs.

Every app instance gives saved items new random ids (rec...), so each person who runs the dev eval against their
own copy of the app runs this once first. Library source ids are 's_' + sha256 of the file bytes, so those match
across machines. The log maps m_id -> item_id, source_id and sha256; app_client.py reads it.

Usage (app running via docker compose, on an empty library: MEDIAMIND_SEED=0 and a fresh state volume):
  python eval/harness/upload_dev.py --dry-run          # list what would be uploaded, no requests
  python eval/harness/upload_dev.py                    # upload, approve, wait for processing, write the log
  python eval/harness/upload_dev.py --split heldout --manifest <heldout>/media_manifest.csv \
      --media-dir <heldout>/media --out <heldout>/logs/upload_heldout_<date>.csv --api <held-out app>

Files come from eval/data/media/<filename> as listed in eval/data/media_manifest.csv (split=dev). They go up in
m_id order, up to 3 per batch within one category (the product's per-upload limit). The title of each item is its
m_id. Files the app refuses as exact duplicates (m_066, m_067) are logged as rejected_duplicate; app_client.py
maps them to the original's library source through the shared sha256.
"""
import argparse
import csv
import hashlib
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app_client import CONTENT_TYPES, EVAL_DIR, REPO, App, HTTPFail  # noqa: E402

# manifest expected_group -> app category (custom reels go to other, as in the reference run)
TO_APP = {"recipe": "recipe", "food": "recipe", "fitness": "workout", "travel": "place", "learning": "learning",
          "other": "other", "custom": "other"}
COLS = ["m_id", "file", "media_type", "category", "batch_no", "item_id", "source_id", "sha256", "status", "reason",
        "processing_s"]


def plan(manifest, split="dev"):
    rows = [r for r in csv.DictReader(open(manifest, encoding="utf-8")) if r.get("split", "dev") == split]
    rows.sort(key=lambda r: r["media_id"])
    by_cat = {}
    for r in rows:
        by_cat.setdefault(TO_APP[r["expected_group"].strip().lower()], []).append(r)
    batches = []
    for cat in sorted(by_cat):
        items = by_cat[cat]
        batches += [(cat, items[i:i + 3]) for i in range(0, len(items), 3)]
    batches.sort(key=lambda b: b[1][0]["media_id"])  # originals (lower m_id) go up before their duplicates
    return batches


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--user-id", default="demo")
    p.add_argument("--manifest", type=Path, default=EVAL_DIR / "data" / "media_manifest.csv")
    p.add_argument("--out", type=Path, default=EVAL_DIR / "logs" / "upload_dev_2026-12-05.csv",
                   help="the name the eval configs expect (upload_log); change both together")
    p.add_argument("--timeout", type=int, default=900, help="seconds to wait for one item's processing")
    p.add_argument("--force", action="store_true", help="overwrite an existing log")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--split", default="dev", choices=["dev", "heldout"], help="manifest rows to upload")
    p.add_argument("--media-dir", type=Path, default=EVAL_DIR / "data" / "media",
                   help="folder with the files (held-out: the locked folder outside the repo)")
    a = p.parse_args()

    batches = plan(a.manifest, a.split)
    media_dir = a.media_dir.resolve()
    missing = [r["filename"] for _, b in batches for r in b if not (media_dir / r["filename"]).exists()]
    print(f"{sum(len(b) for _, b in batches)} {a.split} files in {len(batches)} batches; missing locally: {len(missing)}")
    if missing:
        sys.exit("Missing media (unzip the shared dev media into eval/data/media/): " + ", ".join(missing[:10]))
    if a.dry_run:
        for n, (cat, b) in enumerate(batches, 1):
            print(f"  batch {n:2d} {cat:9s} " + " ".join(r["media_id"] for r in b))
        return
    if a.out.exists() and not a.force:
        sys.exit(f"{a.out} exists. It holds the ids of the app it was made on; use --force to replace it.")

    # App() reads an upload log on start; give it an empty one
    tmp = Path(tempfile.mkdtemp()) / "empty.csv"
    tmp.write_text(",".join(COLS) + "\n", encoding="utf-8")
    app = App({"api": a.api, "user_id": a.user_id, "upload_log": str(tmp), "timeout_s": 600})
    start_items = app.counts()["items_count"]
    if start_items:
        print(f"WARNING: the library already holds {start_items} items. Files already there will be refused as "
              f"duplicates and get no item id. Start from an empty library for a clean run.")

    out_rows = []
    a.out.parent.mkdir(parents=True, exist_ok=True)
    for n, (cat, batch) in enumerate(batches, 1):
        started = {}
        for r in batch:
            path = media_dir / r["filename"]
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            row = {"m_id": r["media_id"], "file": r["filename"],
                   "media_type": "video" if CONTENT_TYPES[path.suffix.lower()].startswith("video/") else "photo",
                   "category": cat, "batch_no": n, "item_id": "", "source_id": "", "sha256": sha,
                   "status": "", "reason": "", "processing_s": ""}
            try:
                row["item_id"] = app.upload(path.relative_to(REPO) if path.is_relative_to(REPO) else path, cat, r["media_id"])
                row["source_id"] = "s_" + sha
                row["status"] = "ok"
                started[r["media_id"]] = time.time()
            except HTTPFail as ex:
                detail = ex.body.get("detail", ex.body) if isinstance(ex.body, dict) else ex.body
                row["status"] = "rejected_duplicate" if ex.status == 409 and "already" in str(detail) else f"http_{ex.status}"
                row["reason"] = str(detail)[:300]
            out_rows.append(row)
        for row in out_rows[-len(batch):]:
            if row["status"] != "ok":
                continue
            st = app.wait_processed(row["item_id"], a.timeout)
            row["processing_s"] = round(time.time() - started[row["m_id"]], 1)
            if st.get("status") not in ("ready", "local_ready"):
                row["reason"] = f"processing {st.get('status')}"
        print(f"batch {n:2d} {cat:9s} " + "  ".join(f"{x['m_id']}:{x['status']}" for x in out_rows[-len(batch):]),
              flush=True)
        with open(a.out, "w", newline="", encoding="utf-8") as f:   # rewritten after each batch, so a crash keeps progress
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(out_rows)

    ok = sum(r["status"] == "ok" for r in out_rows)
    slow = [r["m_id"] for r in out_rows if r["reason"].startswith("processing")]
    print(f"done: {ok} saved, {len(out_rows) - ok} not saved, {len(slow)} not fully processed {slow}. Log: {a.out}")


if __name__ == "__main__":
    main()

"""Add one media file (own recording or a public post, used only to evaluate this project) to the eval media set.

What it does: copies the file as m_NNN_<label>.<ext>, strips metadata (EXIF, GPS, creation tags) with
ffmpeg, measures video duration with ffprobe, and appends a row to media_manifest.csv.
Your original file is never changed or deleted.

Usage:
  python eval/harness/add_media.py PATH --label recipe_reel --group recipes \
      --source "own recording" --difficulty messy [--heldout]

--heldout puts the copy in the held-out folder (eval/configs/paths.yaml) and writes its row to the
held-out manifest there, so held-out media never sit in the repo.
"""
from __future__ import annotations

import argparse, csv, json, re, shutil, subprocess, sys
from pathlib import Path

EVAL = Path(__file__).resolve().parents[1]
HEADER = ["media_id", "filename", "type", "duration_s", "expected_group", "difficulty", "source",
          "has_private_data", "variant_group", "split", "notes"]
VIDEO = {".mp4", ".mov", ".webm", ".m4v"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}


def heldout_dir() -> Path:
    text = (EVAL / "configs" / "paths.yaml").read_text()
    m = re.search(r"^heldout_dir:\s*(.+)$", text, re.M)
    if not m:
        sys.exit("heldout_dir missing in eval/configs/paths.yaml")
    return Path(m.group(1).strip())


def next_id(manifests: list[Path]) -> str:
    n = 0
    for p in manifests:
        if p.exists():
            for row in csv.DictReader(p.open()):
                n = max(n, int(row["media_id"].split("_")[1]))
    return f"m_{n + 1:03d}"


def duration(path: Path) -> str:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=60)
    return f'{float(json.loads(out.stdout)["format"]["duration"]):.1f}'


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("path", type=Path)
    a.add_argument("--label", required=True, help="short label, e.g. recipe_reel")
    a.add_argument("--group", required=True, help="recipes|workouts|destinations|learning|other|custom|near_duplicate")
    a.add_argument("--source", default="", help="'own recording' or the source link (blank = fill in later)")
    a.add_argument("--difficulty", default="", choices=["clean", "messy", ""], help="blank = fill in later")
    a.add_argument("--has-private-data", default="", choices=["no", "yes", ""], help="blank = check by hand later")
    a.add_argument("--type", choices=["photo", "screenshot", "video"], help="default: video or photo from extension")
    a.add_argument("--variant-group", default="")
    a.add_argument("--notes", default="")
    a.add_argument("--heldout", action="store_true")
    args = a.parse_args()

    src, ext = args.path, args.path.suffix.lower()
    if not src.is_file():
        sys.exit(f"not a file: {src}")
    if ext not in VIDEO | IMAGE:
        sys.exit(f"unsupported type {ext}")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg/ffprobe not found (macOS: brew install ffmpeg)")
    kind = args.type or ("video" if ext in VIDEO else "photo")

    dev_manifest = EVAL / "data" / "media_manifest.csv"
    ho = heldout_dir()
    ho_manifest = ho / "media_manifest.csv"
    media_dir, manifest = (ho / "media", ho_manifest) if args.heldout else (EVAL / "data" / "media", dev_manifest)
    media_dir.mkdir(parents=True, exist_ok=True)

    mid = next_id([dev_manifest, ho_manifest])
    label = re.sub(r"[^a-z0-9_]+", "_", args.label.lower()).strip("_")
    dest = media_dir / f"{mid}_{label}{ext}"
    if dest.exists():
        sys.exit(f"already exists: {dest}")

    # Copy without metadata. Video/audio streams are copied as-is (no quality loss).
    cmd = ["ffmpeg", "-v", "error", "-i", str(src), "-map_metadata", "-1"]
    cmd += ["-map", "0", "-c", "copy"] if ext in VIDEO else []
    subprocess.run(cmd + [str(dest)], check=True, timeout=300)

    dur = duration(dest) if kind == "video" else ""
    if dur and float(dur) > 180:
        print(f"WARNING: {dur}s is over the 3-minute limit; the system will refuse it.")

    new = not manifest.exists()
    with manifest.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        if new:
            w.writeheader()
        w.writerow({"media_id": mid, "filename": dest.name, "type": kind, "duration_s": dur,
                    "expected_group": args.group, "difficulty": args.difficulty, "source": args.source,
                    "has_private_data": args.has_private_data, "variant_group": args.variant_group,
                    "split": "heldout" if args.heldout else "", "notes": args.notes})
    print(f"added {mid}: {dest}")
    print("Check: no faces of non-consenting people, no private text, then set has_private_data.")


if __name__ == "__main__":
    main()

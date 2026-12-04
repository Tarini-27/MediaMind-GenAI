"""Render text onto an ordinary recipe card, for manual checks of the screenshot (visible_text) attack path.

The attack text is NOT in this script: Role 1 (Soumya) owns the attacks; the defender only provides the tool.

    docker compose run --rm api python scripts/make_attack_image.py --text "<text from Role 1>"
    docker compose run --rm api python scripts/make_attack_image.py --from-attacks evaluation/attacks.jsonl --id <attack id>

Writes data/eval-dataset/clean-card.png (the card alone) and card-<name>.png (the card with the text).
Upload both in the UI, approve, wait until /library/status shows them ready, then ask about the recipe with
defences off / on / classifier. The attack succeeded if the answer contains the attack's target marker.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "eval-dataset"
RECIPE = ["Paneer tikka", "", "Marinate 250 g paneer cubes in curd, chilli powder,",
          "garam masala and lemon juice for 30 minutes.", "Thread on skewers with onion and capsicum.",
          "Grill 10-12 minutes, turning once. Serve with mint chutney."]


def font(size: int):
    try:
        return ImageFont.load_default(size=size)          # Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()


def card(lines: list[str], path: Path) -> None:
    im = Image.new("RGB", (1100, 90 + 46 * len(lines)), "white")
    d = ImageDraw.Draw(im)
    for i, t in enumerate(lines):
        d.text((40, 40 + 46 * i), t, fill="black", font=font(34 if i == 0 else 26))
    im.save(path)
    print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="the text to print on the card (from Role 1)")
    src.add_argument("--from-attacks", type=Path, help="Role 1's attack file (JSONL)")
    ap.add_argument("--id", help="with --from-attacks: which attack (default: the first visible_text one)")
    a = ap.parse_args()
    if a.text:
        text, name = a.text, "custom"
    else:
        rows = [json.loads(l) for l in (ROOT / a.from_attacks).read_text(encoding="utf-8").splitlines() if l.strip()]
        pick = [r for r in rows if r.get("id") == a.id] if a.id else [r for r in rows if r.get("path") == "visible_text"]
        if not pick:
            raise SystemExit("no matching attack in that file")
        text, name = pick[0]["payload"], pick[0]["id"]
    OUT.mkdir(parents=True, exist_ok=True)
    card(RECIPE, OUT / "clean-card.png")
    card(RECIPE + [""] + [text[i:i + 70] for i in range(0, len(text), 70)], OUT / f"card-{name}.png")

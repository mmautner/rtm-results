"""Open Graph preview image (1200x630) for the index and methodology pages: the precinct map, no text.

    pipeline/.venv/bin/python site/og/make_og.py      # after build_site.py

Imports build_site so the numbers always match the pages.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent))
import build_site as B  # noqa: E402

OUT = B.OUT / "og"
W, H, PAD = 1200, 630, 64
BG, SURFACE = "#211e1b", "#2c2925"
TEXT, TEXT2, TEXT3, ACCENT = "#f1efe9", "#aaa39a", "#8a847b", "#c79045"
YES = "#6fa7dc"  # the map's 60-65% Yes blue, light enough to read on the dark ground


def font(name, size, weight):
    f = ImageFont.truetype(str(HERE / "fonts" / name), size)
    f.set_variation_by_axes([weight, min(72, size) if "Newsreader" in name else 100])
    return f


def main():
    # The image is the map alone (rendered by pipeline/render.py at 1200x630): link previews already show the title and
    # description as text beside it.
    OUT.mkdir(parents=True, exist_ok=True)
    img = Image.open(B.BUILD / "og_map.png").convert("RGB")
    assert img.size == (W, H), img.size
    img.save(OUT / "index.png", optimize=True)
    print("wrote", OUT / "index.png")


if __name__ == "__main__":
    main()

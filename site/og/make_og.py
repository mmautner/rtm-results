"""Open Graph preview image (1200x630) for the index and methodology pages.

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
    OUT.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 10, W, H], fill=ACCENT)
    # map on the right, on a white card
    m = Image.open(B.BUILD / "map_region_og.png").convert("RGB")
    mw = 420; mh = int(m.height * mw / m.width)  # narrow enough to leave the title room at full size
    m = m.resize((mw, mh), Image.LANCZOS)
    x0, y0 = W - 40 - mw, (H - 10 - mh) // 2
    d.rounded_rectangle([x0 - 8, y0 - 8, x0 + mw + 8, y0 + mh + 8], radius=14, fill="#ffffff")
    img.paste(m, (x0, y0))
    # Two things only, sized for a ~300px-wide link preview (nothing under ~70px at full size):
    # the question and the answer.
    tw = x0 - 8 - PAD - 24
    f = font("Newsreader.ttf", 76, 600)
    y = PAD + 6
    for line in ["How the", "Bay Area voted", "on Measure RTM"]:
        d.text((PAD, y), line, font=f, fill=TEXT); y += 86
    assert max(d.textlength(t, font=f) for t in ["Bay Area voted", "on Measure RTM"]) <= tw, "title too wide"
    y += 44
    d.text((PAD, y), f"{B.TP:.0f}% Yes", font=font("IBMPlexSans.ttf", 112, 600), fill=YES)
    img.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(OUT / "index.png", optimize=True)
    print("wrote", OUT / "index.png")


if __name__ == "__main__":
    main()

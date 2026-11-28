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
YES, NO = "#3b7fc4", "#c4602b"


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
    m = Image.open(B.BUILD / "map_region_precincts.png").convert("RGB")
    mh = H - 2 * 40 - 10; mw = int(m.width * mh / m.height)
    m = m.resize((mw, mh), Image.LANCZOS)
    x0 = W - 40 - mw
    d.rounded_rectangle([x0 - 8, 32, W - 32, 40 + mh + 8], radius=14, fill="#ffffff")
    img.paste(m, (x0, 40))
    tw = x0 - 8 - PAD - 32
    d.text((PAD, PAD), "MEASURE RTM · NOV 3, 2026", font=font("IBMPlexSans.ttf", 22, 600), fill=TEXT3)
    f = font("Newsreader.ttf", 54, 600)
    y = PAD + 44
    for line in ["How the Bay Area", "voted on the Regional", "Transit Measure"]:
        d.text((PAD, y), line, font=f, fill=TEXT); y += 62
    y += 18
    d.text((PAD, y), f"{B.TP:.1f}% Yes", font=font("IBMPlexSans.ttf", 44, 600), fill=TEXT); y += 70
    lab = font("IBMPlexSans.ttf", 22, 400)
    for k in B.ORDER:
        c = B.C[k]
        d.text((PAD, y), k, font=lab, fill=TEXT2)
        bx, bw = PAD + 190, tw - 190 - 80
        d.rectangle([bx, y + 6, bx + bw, y + 22], fill=NO)
        d.rectangle([bx, y + 6, bx + int(bw * c["pct"] / 100), y + 22], fill=YES)
        d.text((bx + bw + 12, y), f"{c['pct']:.0f}%", font=lab, fill=TEXT)
        y += 36
    img.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(OUT / "index.png", optimize=True)
    print("wrote", OUT / "index.png")


if __name__ == "__main__":
    main()

"""Render the on-screen text layers as full-frame 1080x1920 transparent PNGs.

    python3 -I marketing/labels.py <out_dir>

Every layer is drawn at its final position; build.py slides and fades it in.
Text stays inside the TikTok safe area (x 120-960 above y 840, y >= 240).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FONTS = Path("/usr/share/fonts/opentype/inter")
BLACK = str(FONTS / "InterDisplay-Black.otf")
XBOLD = str(FONTS / "InterDisplay-ExtraBold.otf")
SEMI = str(FONTS / "Inter-SemiBold.otf")

YELLOW = (255, 200, 61, 255)   # same accent as the Meru edit (#FFC83D)
INK = (21, 18, 10, 255)        # #15120A
DARK = (21, 18, 10, 222)       # box fill, ~87 %
WHITE = (255, 255, 255, 255)

X0 = 120            # left edge of every block
Y0 = 300            # top of the room labels
MAX_W = 840         # 120..960


def font(path, size):
    return ImageFont.truetype(path, size)


def fit(path, size, text, max_w):
    """Largest font size <= size whose text fits in max_w."""
    while size > 20:
        f = font(path, size)
        l, t, r, b = f.getbbox(text)
        if r - l <= max_w:
            return f
        size -= 2
    return font(path, size)


def chip(draw, x, y, text, f, fg, bg, padx=30, pady=20, bar=None, anchor="l"):
    """Rounded box with text. Returns (x0, y0, x1, y1)."""
    l, t, r, b = f.getbbox(text)
    tw, th = r - l, b - t
    barw = 14 if bar else 0
    bw = tw + 2 * padx + barw
    bh = th + 2 * pady
    if anchor == "c":
        x = (W - bw) // 2
    draw.rounded_rectangle((x, y, x + bw, y + bh), radius=10, fill=bg)
    if bar:
        draw.rounded_rectangle((x, y, x + barw + 6, y + bh), radius=10, fill=bar)
        draw.rectangle((x + barw, y, x + barw + 6, y + bh), fill=bg)
    draw.text((x + barw + padx - l, y + pady - t), text, font=f, fill=fg)
    return x, y, x + bw, y + bh


def canvas():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def room(main, sub=None, kicker=None, accent=False):
    """Room label: optional small kicker, main box, optional sub chip."""
    im, d = canvas()
    y = Y0
    if kicker:
        f = font(XBOLD, 44)
        _, _, _, y1 = chip(d, X0, y, kicker, f, YELLOW, DARK, padx=20, pady=12)
        y = y1 + 10
    if accent:   # yellow box, dark text: the pay-off label
        f = fit(BLACK, 150, main, MAX_W - 60)
        _, _, _, y1 = chip(d, X0, y, main, f, INK, YELLOW, padx=34, pady=26)
    else:
        f = fit(BLACK, 76, main, MAX_W - 80)
        _, _, _, y1 = chip(d, X0, y, main, f, WHITE, DARK, bar=YELLOW)
    if sub:
        f = font(XBOLD, 42)
        chip(d, X0, y1 + 10, sub, f, INK, YELLOW, padx=22, pady=13)
    return im


def hook_line(text, y, yellow=False):
    im, d = canvas()
    f = fit(BLACK, 104, text, MAX_W - 70)
    if yellow:
        chip(d, X0, y, text, f, INK, YELLOW, padx=32, pady=24)
    else:
        chip(d, X0, y, text, f, WHITE, DARK, padx=32, pady=24)
    return im


def cta_layers():
    a, d = canvas()
    f = fit(BLACK, 140, "BERMINAT?", MAX_W)
    l, t, r, b = f.getbbox("BERMINAT?")
    x = (W - (r - l)) // 2 - l
    # soft drop shadow so the white reads on any background
    for dx, dy in ((0, 6), (0, 4)):
        d.text((x + dx, 640 + dy - t), "BERMINAT?", font=f, fill=(0, 0, 0, 110))
    d.text((x, 640 - t), "BERMINAT?", font=f, fill=WHITE)

    bq, d = canvas()
    f = font(BLACK, 76)
    chip(d, 0, 840, "KOMEN “NAK”", f, INK, YELLOW, padx=40, pady=26, anchor="c")

    c, d = canvas()
    f = font(SEMI, 44)
    text = "atau DM untuk info lanjut"
    l, t, r, b = f.getbbox(text)
    x = (W - (r - l)) // 2 - l
    d.text((x, 1010 - t + 3), text, font=f, fill=(0, 0, 0, 120))
    d.text((x, 1010 - t), text, font=f, fill=WHITE)
    return a, bq, c


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    layers = {
        "hook1": hook_line("SILING TINGGI", 330),
        "hook2": hook_line("+ ADA LOFT", 330 + 160, yellow=True),
        "tamu": room("RUANG TAMU"),
        "makan": room("RUANG MAKAN"),
        "dapur": room("DAPUR"),
        "utama": room("BILIK UTAMA"),
        "mandi": room("BILIK AIR", sub="DALAM BILIK UTAMA"),
        "study": room("BILIK STUDY"),
        "loft": room("LOFT", kicker="BILIK NI ADA", accent=True),
        "loftbed": room("KATIL ATAS LOFT"),
    }
    layers["cta1"], layers["cta2"], layers["cta3"] = cta_layers()
    for name, im in layers.items():
        im.save(out / f"{name}.png")
    print("labels ->", out, ", ".join(layers))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "marketing/build/labels")

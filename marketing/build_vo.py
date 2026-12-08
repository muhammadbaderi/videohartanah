"""Voice-over version: ElevenLabs VO + fact-card text animation + SFX + music.

    python3 -I marketing/vo.py                                   # once: VO + word timings
    python3 -I marketing/build_vo.py <clip folder>               # full render
    python3 -I marketing/build_vo.py <clip folder> --stills 1.5 9 20   # check frames only

Picture is laid to the voice: each section of the script gets its own shots,
cuts land just before the section (or on a key word), and every on-screen fact
appears on the word that says it. Output: marketing/renders/marketing-vo.mp4.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build as B  # noqa: E402  (segment renderer, concat, probe)

W, H, FPS = 1080, 1920, 30
VO = HERE / "vo"
SFX = (HERE / "../video/assets/sfx").resolve()
MUSIC = (HERE / "../video/assets/audio/music-bed.mp3").resolve()
OUT = HERE / "build" / "vo"
RENDER = HERE / "renders" / "marketing-vo.mp4"

TEMPO = 1.06        # VO read a touch faster for an ad
GAP = 0.22          # silence between script sections
LEAD = 0.12         # first word at 0.12 s
HOLD = 1.7          # end card after the last word
ORDER = ["01_hook", "02_projek", "03_harga", "04_spek", "05_promo", "06_lokasi", "07_siap", "08_cta"]

FONTS = Path("/usr/share/fonts/opentype/inter")
YELLOW = (255, 200, 61, 255)
INK = (21, 18, 10, 255)
DARK = (21, 18, 10, 225)
WHITE = (255, 255, 255, 255)
GREEN = (37, 211, 102, 255)
X0, MAXW = 120, 840


# ---------------------------------------------------------------- timeline
def norm(s):
    return "".join(c for c in s.lower() if c.isalnum())


def timeline():
    data = json.loads((VO / "words.json").read_text())
    secs, t = {}, LEAD
    for sid in ORDER:
        ws = data[sid]["words"]
        a = max(0.0, ws[0]["s"] - 0.02)
        b = min(B.probe_dur(VO / f"{sid}.mp3"), ws[-1]["e"] + 0.12)
        d = (b - a) / TEMPO
        secs[sid] = {"start": t, "end": t + d, "a": a, "b": b,
                     "words": [dict(w, g=t + (w["s"] - a) / TEMPO, ge=t + (w["e"] - a) / TEMPO) for w in ws]}
        t += d + GAP
    vo_end = t - GAP
    return secs, vo_end, vo_end + HOLD


class Clock:
    def __init__(self, secs):
        self.secs = secs

    def w(self, sid, key, n=1, end=False):
        hits = [x for x in self.secs[sid]["words"] if norm(x["t"]).startswith(norm(key))]
        x = hits[n - 1]
        return x["ge"] if end else x["g"]

    def cut(self, sid):
        return self.secs[sid]["start"] - 0.10


# ---------------------------------------------------------------- sprites
def F(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


BLACK, XB, SEMI = "InterDisplay-Black.otf", "InterDisplay-ExtraBold.otf", "Inter-SemiBold.otf"


def fit(name, size, text, maxw):
    while size > 20:
        f = F(name, size)
        if f.getlength(text) <= maxw:
            return f
        size -= 2
    return F(name, size)


def chip(segs, f, bg, fg=WHITE, padx=30, pady=20, bar=None, icon=None, radius=12, minw=0):
    """Rounded box; segs = str or [(text, colour)]. Text is centred in minw if wider."""
    if isinstance(segs, str):
        segs = [(segs, fg)]
    full = "".join(s for s, _ in segs)
    _, t, _, b = f.getbbox("HÁgy" if any(c.islower() for c in full) else "HÁ")
    tw = f.getlength(full)
    th = b - t
    barw = 14 if bar else 0
    iw = icon.width + 20 if icon else 0
    inner = tw + iw
    w = int(max(inner + 2 * padx + barw, minw))
    h = int(th + 2 * pady)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=bg)
    if bar:
        d.rounded_rectangle((0, 0, barw + 8, h - 1), radius, fill=bar)
        d.rectangle((barw, 0, barw + 8, h - 1), fill=bg)
    x = barw + (w - barw - inner) / 2
    if icon:
        im.alpha_composite(icon, (int(x), (h - icon.height) // 2))
        x += iw
    for s, c in segs:
        d.text((x, pady - t), s, font=f, fill=c)
        x += f.getlength(s)
    return im


def shadow_text(text, f, fill, blur=6):
    l, t, r, b = f.getbbox(text)
    pad = 24
    im = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad - l, pad - t + 4), text, font=f, fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fill)
    return im


def pin_icon(s, colour=(226, 61, 40, 255)):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = s * 0.36
    cx, cy = s / 2, s * 0.38
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=colour)
    d.polygon([(cx - r * 0.82, cy + r * 0.55), (cx + r * 0.82, cy + r * 0.55), (cx, s * 0.97)], fill=colour)
    r2 = r * 0.42
    d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=WHITE)
    return im


def check_icon(s):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, s - 1, s - 1), fill=YELLOW)
    d.line([(s * 0.27, s * 0.52), (s * 0.44, s * 0.69), (s * 0.74, s * 0.34)], fill=INK, width=max(3, s // 9), joint="curve")
    return im


def chat_icon(s):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(4, s // 11)
    d.ellipse((w, w, s - w, s - w), outline=WHITE, width=w)
    d.polygon([(s * 0.12, s * 0.98), (s * 0.20, s * 0.66), (s * 0.40, s * 0.86)], fill=WHITE)
    # handset: two rounded blobs joined
    d.rounded_rectangle((s * 0.33, s * 0.30, s * 0.47, s * 0.44), radius=s * 0.05, fill=WHITE)
    d.rounded_rectangle((s * 0.54, s * 0.56, s * 0.68, s * 0.70), radius=s * 0.05, fill=WHITE)
    d.line([(s * 0.40, s * 0.40), (s * 0.60, s * 0.62)], fill=WHITE, width=int(s * 0.10))
    return im


def chevrons(s):
    im = Image.new("RGBA", (s, int(s * 1.1)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, a in ((0, 255), (1, 150)):
        y = k * s * 0.42
        d.line([(s * 0.12, y + s * 0.1), (s * 0.5, y + s * 0.45), (s * 0.88, y + s * 0.1)],
               fill=(255, 255, 255, a), width=max(6, s // 9), joint="curve")
    return im


def tile(num, label, sub=None, w=MAXW, h=158):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=DARK)
    d.rounded_rectangle((0, 0, 22, h - 1), 16, fill=YELLOW)
    d.rectangle((14, 0, 22, h - 1), fill=DARK)
    fn = fit(BLACK, 118, num, 300)
    l, t, r, b = fn.getbbox(num)
    d.text((48 - l, (h - (b - t)) / 2 - t), num, font=fn, fill=YELLOW)
    x = 48 + (r - l) + 34
    fl = fit(XB, 54, label, w - x - 28)
    ll, lt, lr, lb = fl.getbbox(label)
    if sub:
        fs = F(SEMI, 34)
        sl, st, sr, sb = fs.getbbox(sub)
        total = (lb - lt) + 12 + (sb - st)
        y = (h - total) / 2
        d.text((x - ll, y - lt), label, font=fl, fill=WHITE)
        d.text((x - sl, y + (lb - lt) + 12 - st), sub, font=fs, fill=(225, 220, 205, 255))
    else:
        d.text((x - ll, (h - (lb - lt)) / 2 - lt), label, font=fl, fill=WHITE)
    return im


def panel(w, h, header):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(21, 18, 10, 212))
    f = F(XB, 34)
    d.text((34, 28 - f.getbbox("A")[1]), header, font=f, fill=YELLOW)
    return im


def item(text, f=None):
    f = f or F(XB, 50)
    ic = check_icon(50)
    tw = int(f.getlength(text))
    _, t, _, b = f.getbbox("HÁgy")
    im = Image.new("RGBA", (50 + 18 + tw + 4, max(50, b - t) + 4), (0, 0, 0, 0))
    im.alpha_composite(ic, (0, (im.height - 50) // 2))
    ImageDraw.Draw(im).text((68, (im.height - (b - t)) / 2 - t), text, font=f, fill=WHITE)
    return im


# ---------------------------------------------------------------- elements
class El:
    def __init__(self, sprite, x, y, t_in, t_out, anim="slide", din=0.32, sfx=None,
                 anchor="tl", pulse=False, bob=False, fn=None):
        self.sprite, self.x, self.y = sprite, x, y
        self.t_in, self.t_out, self.anim, self.din = t_in, t_out, anim, din
        self.sfx, self.anchor, self.pulse, self.bob, self.fn = sfx, anchor, pulse, bob, fn

    def size(self):
        return (self.fn(self.t_in + 99) if self.fn else self.sprite).size

    def pos(self):
        w, _ = self.size()
        return ((W - w) // 2 if self.anchor == "tc" else self.x), self.y


def bottom(e, gap=14):
    return e.pos()[1] + e.size()[1] + gap


def elements(c, vo_end, total):
    E = []
    cut = c.cut
    END = total + 1

    # 01 hook ---------------------------------------------------------------
    t_out = cut("02_projek")
    a = El(chip("CARI RUMAH SENDIRI", fit(BLACK, 84, "CARI RUMAH SENDIRI", MAXW - 64), DARK, padx=32, pady=22),
           X0, 340, c.w("01_hook", "cari") - 0.06, t_out, sfx=("whoosh", 0.30))
    E.append(a)
    E.append(El(chip("KAPAR, KLANG?", fit(BLACK, 128, "KAPAR, KLANG?", MAXW - 68), YELLOW, fg=INK, padx=34, pady=26),
                X0, bottom(a, 16), c.w("01_hook", "kapar"), t_out, anim="pop", sfx=("pop", 0.45)))

    # 02 projek -------------------------------------------------------------
    t_out = cut("03_harga")
    a = El(chip("PROJEK BARU", F(XB, 44), YELLOW, fg=INK, padx=22, pady=14), X0, 330,
           c.w("02_projek", "projek") - 0.04, t_out, sfx=("whoosh", 0.25))
    b = El(chip("TERES SETINGKAT", fit(BLACK, 100, "TERES SETINGKAT", MAXW - 80), DARK, bar=YELLOW, padx=30, pady=22),
           X0, bottom(a, 12), c.w("02_projek", "teres") - 0.04, t_out)
    loc = "KAMPUNG PEREPAT, KAPAR"
    fl = fit(XB, 52, loc, MAXW - 140)
    d = El(chip(loc, fl, WHITE, fg=INK, padx=26, pady=18, icon=pin_icon(56)), X0, bottom(b, 16),
           c.w("02_projek", "kampung") - 0.04, t_out, anim="pop", sfx=("pop", 0.4))
    E += [a, b, d]

    # 03 harga --------------------------------------------------------------
    t_out = cut("04_spek")
    a = El(chip("HARGA BERMULA", F(XB, 50), DARK, padx=26, pady=16), 0, 320,
           c.w("03_harga", "harga") - 0.04, t_out, anim="up", anchor="tc", sfx=("whoosh", 0.25))
    fprice = F(BLACK, 200)
    final_w = chip("RM360K", fprice, YELLOW, fg=INK, padx=40, pady=26).width
    c0, c1 = c.w("03_harga", "tiga"), c.w("03_harga", "ringgit", end=True)
    cache = {}

    def price(t):
        p = min(1.0, max(0.0, (t - c0) / max(0.1, c1 - c0)))
        v = int(round(360 * (1 - (1 - p) ** 3)))
        if v not in cache:
            cache[v] = chip(f"RM{v}K", fprice, YELLOW, fg=INK, padx=40, pady=26, minw=final_w)
        return cache[v]

    pr = El(None, 0, bottom(a, 14), c0 - 0.12, t_out, anim="pop", anchor="tc", fn=price)
    s = El(chip("SAHAJA", F(XB, 44), DARK, padx=24, pady=14), 0, bottom(pr, 14),
           c.w("03_harga", "sahaja") - 0.03, t_out, anim="pop", anchor="tc", sfx=("ping", 0.40))
    fb = F(BLACK, 76)
    bk = El(chip([("BOOKING ", WHITE), ("RM100", YELLOW), (" JE!", WHITE)], fb, DARK, padx=32, pady=22),
            0, bottom(s, 26), c.w("03_harga", "booking") - 0.04, t_out, anim="pop", anchor="tc", sfx=("pop", 0.45))
    E += [a, pr, s, bk]

    # 04 spek ---------------------------------------------------------------
    t_out = cut("05_promo")
    for (num, lab, sub, key, n, y) in (("3", "BILIK TIDUR", None, "tiga", 1, 300),
                                       ("2", "BILIK AIR", None, "dua", 1, 476),
                                       ("20×60", "KELUASAN TANAH", "kaki persegi", "dua", 2, 652)):
        E.append(El(tile(num, lab, sub), X0, y, c.w("04_spek", key, n) - 0.05, t_out, sfx=("pop", 0.38)))

    # 05 promo --------------------------------------------------------------
    t_out = cut("06_lokasi")
    k = El(chip("LAGI MENARIK!", F(XB, 44), YELLOW, fg=INK, padx=22, pady=14), X0, 300,
           c.w("05_promo", "lagi") - 0.04, t_out, sfx=("whoosh", 0.25))
    E.append(k)
    y = bottom(k, 18)
    ff, fp = F(BLACK, 80), F(BLACK, 80)
    for n, (fee, key) in enumerate((("SPA FEE", "spa"), ("MOT FEE", "mot"))):
        f1 = El(chip(fee, ff, DARK, padx=28, pady=22), X0, y, c.w("05_promo", key) - 0.04, t_out)
        p = chip("PERCUMA", fp, YELLOW, fg=INK, padx=28, pady=22)
        f2 = El(p, X0 + f1.size()[0] + 14, y, c.w("05_promo", "percuma", n + 1) - 0.04, t_out,
                anim="pop", sfx=("sparkle", 0.32))
        E += [f1, f2]
        y = bottom(f1, 14)
    E.append(El(chip("*untuk pembeli rumah pertama", F(SEMI, 40), DARK, padx=24, pady=14), X0, y + 6,
                c.w("05_promo", "untuk") - 0.04, t_out, anim="up"))

    # 06 lokasi -------------------------------------------------------------
    t_out = cut("07_siap")
    h = El(chip("LOKASI STRATEGIK", F(BLACK, 64), YELLOW, fg=INK, padx=28, pady=18), X0, 300,
           c.w("06_lokasi", "lokasi") - 0.04, t_out, sfx=("whoosh", 0.25))
    py = bottom(h, 18)
    pnl = El(panel(MAXW, 330, "DEKAT DENGAN"), X0, py, c.w("06_lokasi", "dekat") - 0.06, t_out, anim="up")
    E += [h, pnl]
    hdr = El(shadow_text("AKSES KE", F(XB, 34), YELLOW, blur=1), X0 + 440 - 24, py + 28 - 24 - 6,
             c.w("06_lokasi", "akses") - 0.04, t_out, anim="fade")
    E.append(hdr)
    rows = [py + 92, py + 168, py + 244]
    for i, (txt, key) in enumerate((("Sekolah", "sekolah"), ("Masjid", "masjid"), ("Econsave", "econsave"))):
        E.append(El(item(txt), X0 + 34, rows[i], c.w("06_lokasi", key) - 0.03, t_out, anim="pop",
                    sfx=("click-soft", 0.55)))
    for i, (txt, key) in enumerate((("WCE", "wce"), ("Shapadu", "shapadu"), ("LATAR", "latar"))):
        E.append(El(item(txt), X0 + 440, rows[i], c.w("06_lokasi", key) - 0.03, t_out, anim="pop",
                    sfx=("click-soft", 0.55)))

    # 07 siap ---------------------------------------------------------------
    t_out = cut("08_cta")
    a = El(chip("DIJANGKA SIAP", F(XB, 54), DARK, padx=28, pady=18), 0, 380,
           c.w("07_siap", "dijangka") - 0.04, t_out, anim="up", anchor="tc", sfx=("whoosh", 0.25))
    E += [a, El(chip("HUJUNG 2026", F(BLACK, 132), YELLOW, fg=INK, padx=38, pady=28), 0, bottom(a, 16),
                c.w("07_siap", "hujung") - 0.04, t_out, anim="pop", anchor="tc", sfx=("ping", 0.40))]

    # 08 cta (blurred plate) -------------------------------------------------
    q = "NAK TAHU LEBIH LANJUT?"
    a = El(shadow_text(q, fit(BLACK, 92, q, MAXW), WHITE), 0, 300, c.w("08_cta", "nak") - 0.04, END,
           anim="up", anchor="tc")
    b = El(shadow_text("ATAU NAK DAFTAR?", F(BLACK, 64), YELLOW), 0, bottom(a, -14),
           c.w("08_cta", "daftar") - 0.06, END, anim="up", anchor="tc")
    btn_txt = "WHATSAPP SEKARANG"
    fbt = fit(BLACK, 72, btn_txt, MAXW - 190)
    btn = El(chip(btn_txt, fbt, GREEN, padx=40, pady=32, icon=chat_icon(84), radius=64), 0, bottom(b, 18),
             c.w("08_cta", "tekan") - 0.04, END, anim="pop", anchor="tc", pulse=True, sfx=("pop", 0.5))
    chev = El(chevrons(64), 0, bottom(btn, 16), c.w("08_cta", "whatsapp"), END, anim="fade",
              anchor="tc", bob=True)
    j = El(shadow_text("JANGAN LEPASKAN PELUANG!", fit(BLACK, 60, "JANGAN LEPASKAN PELUANG!", MAXW), WHITE),
           0, bottom(chev, 4), c.w("08_cta", "jangan") - 0.04, END, anim="up", anchor="tc", sfx=("ping", 0.35))
    E += [a, b, btn, chev, j]
    return E


# ---------------------------------------------------------------- drawing
def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_back(p, s=1.9):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def draw(canvas, e, t):
    spr = e.fn(t) if e.fn else e.sprite
    p = min(1.0, max(0.0, (t - e.t_in) / e.din))
    q = min(1.0, max(0.0, (e.t_out - t) / 0.16))
    x, y = e.pos()
    w, h = spr.size
    if e.anchor == "tc":
        x = (W - w) // 2
    dx = dy = 0
    scale = 1.0
    if e.anim == "slide":
        dx, alpha = -60 * (1 - ease_out(p)), ease_out(p)
    elif e.anim == "up":
        dy, alpha = 44 * (1 - ease_out(p)), ease_out(p)
    elif e.anim == "pop":
        scale, alpha = 0.55 + 0.45 * ease_back(p), min(1.0, p * 2.5)
    else:
        alpha = ease_out(p)
    since = t - e.t_in - e.din
    if e.pulse and since > 0:
        scale *= 1 + 0.035 * math.sin(2 * math.pi * 1.4 * since)
    if e.bob and since > -e.din:
        dy += 10 * math.sin(2 * math.pi * 1.6 * (t - e.t_in))
    alpha *= q
    if alpha <= 0.003:
        return
    if abs(scale - 1) > 1e-3:
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        spr = spr.resize((nw, nh), Image.BILINEAR)
        x, y = x + (w - nw) / 2, y + (h - nh) / 2
        w, h = nw, nh
    if alpha < 0.997:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    X, Y = int(round(x + dx)), int(round(y + dy))
    sx, sy = max(0, -X), max(0, -Y)
    if sx or sy:
        spr = spr.crop((sx, sy, w, h))
        X, Y = X + sx, Y + sy
    canvas.alpha_composite(spr, (X, Y))


def frame(E, t):
    act = [e for e in E if e.t_in <= t < e.t_out]
    if not act:
        return None
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for e in act:
        draw(cv, e, t)
    return cv


# ---------------------------------------------------------------- picture
def shots(c, total):
    w = lambda sid, k, n=1: c.w(sid, k, n) - 0.08  # noqa: E731
    return [  # id, clip, src in, src out, cut-out time
        ("hook", "IMG_1596", 0.2, 3.9, c.cut("02_projek")),
        ("projek", "IMG_1585", 0.0, 3.4, w("02_projek", "di")),
        ("kampung", "IMG_1595", 0.0, 2.6, c.cut("03_harga")),
        ("harga", "IMG_1589", 0.4, 4.8, w("03_harga", "booking")),
        ("booking", "IMG_1588", 0.6, 4.6, c.cut("04_spek")),
        ("bilik", "IMG_1599", 0.0, 4.1, w("04_spek", "dua")),
        ("mandi", "IMG_1586", 3.6, 6.6, w("04_spek", "dua", 2)),
        ("tanah", "IMG_1590", 0.4, 3.7, c.cut("05_promo")),
        ("promo", "IMG_1591", 0.0, 6.1, c.cut("06_lokasi")),
        ("lokasi", "IMG_1592", 0.0, 7.7, c.cut("07_siap")),
        ("siap", "IMG_1586", 0.0, 3.2, c.cut("08_cta")),
        ("cta", "IMG_1596", 0.5, 4.5, total),
    ]


def render_base(src_dir, S, total, c):
    OUT.mkdir(parents=True, exist_ok=True)
    parts, t0 = [], 0
    print(f"{'shot':8} {'clip':9} {'start':>6} {'len':>5} {'speed':>5}")
    for i, (sid, clip, a, b, t1) in enumerate(shots(c, total)):
        f0, f1 = round(t0 * FPS), round(t1 * FPS)
        n = f1 - f0
        seg = OUT / f"{i:02d}_{sid}.mp4"
        src = B.find_clip(src_dir, clip)
        cta = sid == "cta"
        B.render_segment(src, {"in": a, "out": b}, n, FPS, seg, with_text=cta, end_card=cta)
        print(f"{sid:8} {clip:9} {f0 / FPS:6.2f} {n / FPS:5.2f} {(b - a) / (n / FPS):5.2f}")
        parts.append(seg)
        t0 = f1 / FPS
    B.concat(parts, OUT / "base.mp4")


# ---------------------------------------------------------------- sound
SFX_PEAK = {"whoosh": 0.15, "pop": 0.10, "ping": 0.30, "click-soft": 0.05, "sparkle": 0.0, "impact-bass-1": 0.05}


def mix_audio(S, vo_end, total, E, c):
    OUT.mkdir(parents=True, exist_ok=True)
    # voice: trim each section, speed up a touch, place on the timeline
    ins, fl = [], []
    for i, sid in enumerate(ORDER):
        s = S[sid]
        ins += ["-i", str(VO / f"{sid}.mp3")]
        ms = int(round(s["start"] * 1000))
        fl.append(f"[{i}:a]atrim={s['a']:.3f}:{s['b']:.3f},asetpts=PTS-STARTPTS,atempo={TEMPO},"
                  f"aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{i}]")
    fl.append("".join(f"[v{i}]" for i in range(len(ORDER))) +
              f"amix=inputs={len(ORDER)}:normalize=0,highpass=f=70,apad=whole_dur={total:.3f}[vo]")
    vo_raw = OUT / "vo_raw.wav"
    B.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[vo]",
           "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(vo_raw)])
    vo = OUT / "vo.wav"
    loudnorm(vo_raw, vo, -16)

    # music: the track's last phrase resolves as the voice ends; ducked under the voice
    m0 = 80.2 - vo_end
    lo, hi, t_up = 0.42, 1.0, vo_end + 0.05
    vol = f"if(lt(t,{t_up:.3f}),{lo},if(lt(t,{t_up + 0.6:.3f}),{lo}+({hi}-{lo})*(t-{t_up:.3f})/0.6,{hi}))"
    mus_raw = OUT / "music_raw.wav"
    B.run(["ffmpeg", "-v", "error", "-y", "-i", str(MUSIC), "-af",
           f"atrim=start={m0:.3f}:duration={total:.3f},asetpts=PTS-STARTPTS,aresample=48000",
           "-ac", "2", "-c:a", "pcm_s16le", str(mus_raw)])
    mus_n = OUT / "music_n.wav"
    loudnorm(mus_raw, mus_n, -18)
    mus = OUT / "music.wav"
    B.run(["ffmpeg", "-v", "error", "-y", "-i", str(mus_n), "-af",
           f"volume='{vol}':eval=frame,afade=t=out:st={total - 0.5:.3f}:d=0.5", "-c:a", "pcm_s16le", str(mus)])

    # sfx: section-start whooshes come from the elements; add the hook hit
    cues = [("impact-bass-1", 0.0, 0.28)]
    for e in E:
        if e.sfx:
            cues.append((e.sfx[0], e.t_in, e.sfx[1]))
    ins, fl = [], []
    for i, (name, t, g) in enumerate(cues):
        st = max(0.0, t + 0.03 - SFX_PEAK.get(name, 0.0))  # land on the visual, one frame after
        ms = int(round(st * 1000))
        ins += ["-i", str(SFX / f"{name}.mp3")]
        fl.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,volume={g},adelay={ms}|{ms}[s{i}]")
    fl.append("".join(f"[s{i}]" for i in range(len(cues))) +
              f"amix=inputs={len(cues)}:normalize=0,apad=whole_dur={total:.3f}[sfx]")
    sfx = OUT / "sfx.wav"
    B.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[sfx]",
           "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(sfx)])

    pre = OUT / "mix_pre.wav"
    B.run(["ffmpeg", "-v", "error", "-y", "-i", str(vo), "-i", str(mus), "-i", str(sfx), "-filter_complex",
           "[0:a][1:a][2:a]amix=inputs=3:normalize=0,alimiter=limit=0.89[m]", "-map", "[m]",
           "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(pre)])
    mix = OUT / "mix.wav"
    loudnorm(pre, mix, -14, tp=-1.5)
    print(f"sfx cues: {len(cues)}, music from {m0:.2f}s")
    return mix


def loudnorm(src, dst, lufs, tp=-2.0):
    meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                           f"loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                          check=True, capture_output=True, text=True).stderr
    js = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    B.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
           f"loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
           f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:"
           f"offset={js['target_offset']}:linear=true,aresample=48000", "-c:a", "pcm_s16le", str(dst)])


# ---------------------------------------------------------------- main
def composite(E, total, mix):
    n = round(total * FPS)
    blank = bytes(W * H * 4)
    p = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-i", str(OUT / "base.mp4"), "-i", str(mix),
         "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-filter_complex", "[0:v][2:v]overlay=0:0:format=auto,format=yuv420p[v]",
         "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
         "-profile:v", "high", *B.TAGS, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-movflags", "+faststart", "-frames:v", str(n), "-t", f"{total:.3f}", str(RENDER)],
        stdin=subprocess.PIPE)
    for f in range(n):
        cv = frame(E, f / FPS)
        p.stdin.write(blank if cv is None else cv.tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("composite failed")


def stills(E, times):
    sheet = []
    for t in times:
        bg = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(OUT / "base.mp4"),
                             "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                            check=True, capture_output=True).stdout
        import io
        im = Image.open(io.BytesIO(bg)).convert("RGBA")
        cv = frame(E, t)
        if cv:
            im.alpha_composite(cv)
        sheet.append(im.convert("RGB").resize((360, 640)))
    out = Image.new("RGB", (360 * min(6, len(sheet)), 640 * math.ceil(len(sheet) / 6)))
    for i, im in enumerate(sheet):
        out.paste(im, (360 * (i % 6), 640 * (i // 6)))
    path = OUT / "stills.jpg"
    out.save(path, quality=88)
    print("stills ->", path)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    src_dir = args[0]
    S, vo_end, total = timeline()
    c = Clock(S)
    E = elements(c, vo_end, total)
    print(f"VO ends {vo_end:.2f}s, video {total:.2f}s")
    for sid in ORDER:
        print(f"  {sid:10} {S[sid]['start']:6.2f} - {S[sid]['end']:6.2f}")
    if "--stills" in args:
        stills(E, [float(x) for x in args[args.index("--stills") + 1:]])
        return
    if "--skip-base" not in args:
        render_base(src_dir, S, total, c)
    mix = mix_audio(S, vo_end, total, E, c)
    RENDER.parent.mkdir(exist_ok=True)
    composite(E, total, mix)
    print("done ->", RENDER)


if __name__ == "__main__":
    main()

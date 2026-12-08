# Video marketing padat (rumah berloft, klip IMG_1585–1600)

Short cut for TikTok/Reels: **28.6 s**, 1080×1920, 30 fps. No voice, so the owner can record a VO over it.
Footage: 12 iPhone clips (HDR/HLG, 4K) taken on 26 Nov 2026. 9 of them were used.

| File (in `renders/`, not in git) | What it is |
|---|---|
| `marketing-padat.mp4` | Room labels + light acoustic music (−17.8 LUFS, peak −7 dB) so a VO sits on top |
| `marketing-clean.mp4` | Same cut, **no text and no audio**: for your own edit in CapCut |

## Timeline (for timing the VO)

Each cut lands on a beat of the music (126 BPM).

| Time | Shot | Label on screen | Clip |
|---|---|---|---|
| 0.0 – 2.9 | Living room, high ceiling, clerestory windows | **SILING TINGGI / + ADA LOFT** (hook) | IMG_1596 |
| 2.9 – 5.2 | Living room → dining | RUANG TAMU | IMG_1595 |
| 5.2 – 7.6 | Dining table, view to the living room | RUANG MAKAN | IMG_1589 |
| 7.6 – 10.5 | L-shaped kitchen, back door | DAPUR | IMG_1588 |
| 10.5 – 12.9 | Master bedroom | BILIK UTAMA | IMG_1599 |
| 12.9 – 15.2 | Bathroom inside the master bedroom | BILIK AIR · DALAM BILIK UTAMA | IMG_1586 |
| 15.2 – 17.1 | Study room | BILIK STUDY | IMG_1590 |
| 17.1 – 21.0 | Room with stairs to the loft | BILIK NI ADA **LOFT** | IMG_1591 |
| 21.0 – 24.8 | Bed on the loft, looking down | KATIL ATAS LOFT | IMG_1592 |
| 24.8 – 28.6 | End card (blurred living room) | BERMINAT? · KOMEN “NAK” · atau DM untuk info lanjut | IMG_1585 |

Not used: IMG_1594 and IMG_1600 (second bathroom; cut to keep it tight) and the
first half of IMG_1586 (it repeats the master bedroom).

## Suggested VO (≈ 60 words, edit freely)

Fill in the `[…]` yourself; the video makes no claims about price, location or what's included in the sale.

> **(0–3 s)** Rumah ni siling tinggi… dan ada loft!
> **(3–8 s)** Masuk je, ruang tamu terus ke ruang makan.
> **(8–10 s)** Dapur dia macam ni.
> **(10–15 s)** Bilik utama, siap bilik air dalam bilik.
> **(15–17 s)** Bilik kedua boleh buat bilik study.
> **(17–25 s)** Yang paling best, bilik ni ada loft. Naik atas, boleh letak katil.
> **(25–28 s)** Berminat? Komen “NAK” atau DM saya.

TikTok: keep phone numbers and WhatsApp links out of the video and the caption; put them in the bio.

## Things to check

- **BILIK STUDY**: it's a room with a desk (no bed in the shot). If it's actually bedroom 2/3, change the label in `labels.py`.
- The house has been decorated (a show unit?). Make sure the VO doesn't promise furniture or cabinets unless they're included.

## Rebuild

```bash
pip install pillow                     # labels
python3 -I marketing/build.py /path/to/folder/with/IMG_15xx.mov
```

`edit.json` = cut list (in/out per clip, length in beats, labels). `labels.py` = text.
The music bed is the same track as the Meru edit (`../video/assets/audio/music-bed.mp3`, see its `CREDITS.md`),
taken from 54.77 s so the track's own ending falls on the end card. HDR→SDR: zscale + hable tone map.

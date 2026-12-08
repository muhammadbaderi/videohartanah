"""Generate the voice over with ElevenLabs, one file per section, plus word timings.

    python3 -I marketing/vo.py            # all sections
    python3 -I marketing/vo.py 03_harga   # redo one section

Uses the text-to-speech "with-timestamps" endpoint so every word's start/end is
known exactly (for text animation and SFX). Sections are stitched with
previous_text/next_text so they read as one take. The API key is injected by
the environment's proxy (any placeholder key works here).
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "vo"
VOICE_ID = "graVYRgsElnbev50WXQ2"   # "Suara sendiri (videohartanah)": owner's voice, casual BM
MODEL_ID = "eleven_v4"
# casual read: lower stability = looser, more natural intonation; a little style
SETTINGS = {"stability": 0.4, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True}

# The owner's script, word for word; only numbers/acronyms are spelled for speech.
SECTIONS = [
    ("01_hook", "Tengah cari rumah sendiri sekitar Kapar, Klang?"),
    ("02_projek", "Haa, ada projek rumah teres setingkat baru di Kampung Perepat, Kapar!"),
    ("03_harga", "Harga bermula tiga ratus enam puluh ribu ringgit sahaja. Booking pun seratus ringgit je!"),
    ("04_spek", "Rumah ni ada tiga bilik tidur, dua bilik air, dengan keluasan tanah dua puluh kali enam puluh kaki persegi."),
    ("05_promo", "Lagi menarik, S.P.A. fee percuma dan M.O.T. fee percuma untuk pembeli rumah pertama!"),
    ("06_lokasi", "Lokasi pun strategik, dekat dengan sekolah, masjid, Econsave dan akses ke W.C.E., Shapadu serta LATAR."),
    ("07_siap", "Projek dijangka siap hujung tahun dua ribu dua puluh enam."),
    ("08_cta", "Nak tahu lebih lanjut atau nak daftar? Tekan WhatsApp sekarang. Jangan lepaskan peluang!"),
]


def words_from_alignment(al):
    """Group character timings into words: [{t, s, e}]."""
    chars = al["characters"]
    st, en = al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, cs, ce = [], "", None, None
    for c, s, e in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"t": cur, "s": cs, "e": ce})
            cur, cs = "", None
            continue
        if cs is None:
            cs = s
        cur += c
        ce = e
    if cur:
        words.append({"t": cur, "s": cs, "e": ce})
    return words


def tts(i):
    sid, text = SECTIONS[i]
    body = {
        "text": text,
        "model_id": MODEL_ID,
        "language_code": "ms",
        "voice_settings": SETTINGS,
    }
    if i > 0:
        body["previous_text"] = SECTIONS[i - 1][1]
    if i < len(SECTIONS) - 1:
        body["next_text"] = SECTIONS[i + 1][1]
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps"
           "?output_format=mp3_44100_128")
    r = subprocess.run(
        ["curl", "-sS", "--fail-with-body", "-X", "POST", url,
         "-H", "xi-api-key: placeholder", "-H", "Content-Type: application/json",
         "--data-binary", "@-"],
        input=json.dumps(body).encode(), capture_output=True, check=False)
    if r.returncode != 0:
        sys.exit(f"{sid}: {r.stdout[:400]!r} {r.stderr[:200]!r}")
    d = json.loads(r.stdout)
    (OUT / f"{sid}.mp3").write_bytes(base64.b64decode(d["audio_base64"]))
    al = d.get("normalized_alignment") or d["alignment"]
    return {"text": text, "words": words_from_alignment(al)}


def main():
    OUT.mkdir(exist_ok=True)
    tfile = OUT / "words.json"
    timings = json.loads(tfile.read_text()) if tfile.exists() else {}
    only = set(sys.argv[1:])
    for i, (sid, _) in enumerate(SECTIONS):
        if only and sid not in only:
            continue
        timings[sid] = tts(i)
        w = timings[sid]["words"]
        print(f"ok {sid}: {w[-1]['e']:.2f}s  " + " ".join(f"{x['t']}@{x['s']:.2f}" for x in w))
    tfile.write_text(json.dumps(timings, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

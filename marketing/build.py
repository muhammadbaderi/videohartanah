"""Build the compact marketing cut from the iPhone clips.

    python3 -I marketing/build.py <folder with IMG_15xx.mov> [--only shot_id ...]

Writes, under marketing/renders/ (not in git):
  marketing-padat.mp4   labels + music bed, ready for a voice over
  marketing-clean.mp4   same cut, no text, no audio (for your own edit)

Every shot is cut on the music's beat grid (edit.json), tone-mapped from the
iPhone HLG/HDR source to SDR Rec.709, scaled to 1080x1920 and sped up to fit.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
RENDERS = HERE / "renders"
LABELS = BUILD / "labels"

TONEMAP = (
    "zscale=w=1080:h=1920:filter=lanczos:t=linear:npl=100,format=gbrpf32le,"
    "zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"
    "eq=contrast=1.04:saturation=1.10"
)
X264_MID = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-g", "30", "-pix_fmt", "yuv420p"]
TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def run(cmd):
    subprocess.run(cmd, check=True)


def probe_dur(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True).stdout
    return float(out)


def find_clip(src_dir, name):
    hits = sorted(p for p in Path(src_dir).iterdir() if p.stem.upper().endswith(name.upper()))
    if not hits:
        sys.exit(f"missing clip {name} in {src_dir}")
    return hits[0]


def layer_chain(layers, n_frames, fps, hold_to_end, slide="x"):
    """Filter graph pieces that slide/fade each label PNG in, and out at the cut."""
    dur = n_frames / fps
    pre, ov = [], []
    for i, (name, t_in) in enumerate(layers):
        fade_out = "" if hold_to_end else f",fade=t=out:st={dur - 0.17:.3f}:d=0.14:alpha=1"
        pre.append(f"[{i + 1}:v]format=rgba,fade=t=in:st={t_in:.3f}:d=0.22:alpha=1{fade_out}[l{i}]")
        ease = f"pow(1-min(1,max(0,(t-{t_in:.3f})/0.32)),3)"
        pos = f"x='-46*{ease}':y=0" if slide == "x" else f"x=0:y='40*{ease}'"
        ov.append((f"l{i}", pos))
    return pre, ov


def render_segment(src, shot, n_frames, fps, out, with_text, end_card=False):
    dur = n_frames / fps
    src_len = shot["out"] - shot["in"]
    speed = src_len / dur
    base = (f"[0:v]{TONEMAP},setpts=(PTS-STARTPTS)/{speed:.5f},fps={fps},"
            f"trim=end_frame={n_frames},setpts=PTS-STARTPTS,setsar=1")
    if end_card and with_text:
        # ease from the sharp shot into a dim, blurred plate behind the CTA
        base += (",split[s][b];[b]gblur=sigma=16,eq=brightness=-0.06:saturation=0.85,"
                 "drawbox=c=black@0.38:t=fill[bb];"
                 "[s][bb]blend=all_expr='A*(1-min(1,T/0.35))+B*min(1,T/0.35)'")
    graph, inputs = [], ["-ss", f"{shot['in']:.3f}", "-t", f"{src_len + 0.2:.3f}", "-i", str(src)]
    layers = shot.get("layers", []) if with_text else []
    if layers:
        graph.append(base + "[v0]")
        pre, ov = layer_chain(layers, n_frames, fps, hold_to_end=end_card, slide="y" if end_card else "x")
        graph += pre
        last = "v0"
        for i, (lab, pos) in enumerate(ov):
            nxt = f"v{i + 1}"
            graph.append(f"[{last}][{lab}]overlay={pos}:eval=frame:format=auto[{nxt}]")
            last = nxt
        graph.append(f"[{last}]format=yuv420p[out]")
        for name, _ in layers:
            inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", str(LABELS / f"{name}.png")]
    else:
        graph.append(base + ",format=yuv420p[out]")
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph),
         "-map", "[out]", "-frames:v", str(n_frames), "-an", *X264_MID, *TAGS, str(out)])
    return speed


def concat(parts, out_video):
    lst = out_video.with_suffix(".txt")
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_video)])


def music_bed(cfg, total, out):
    m = cfg["music"]
    src = (HERE / m["file"]).resolve()
    fade_st = max(0.0, total - 0.6)
    chain = (f"atrim=start={m['start']:.3f}:duration={total:.3f},asetpts=PTS-STARTPTS,"
             f"afade=t=out:st={fade_st:.3f}:d=0.6")
    meas = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-af",
         chain + f",loudnorm=I={m['lufs']}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        check=True, capture_output=True, text=True).stderr
    js = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
         chain + f",loudnorm=I={m['lufs']}:TP=-1.5:LRA=11:measured_I={js['input_i']}:"
         f"measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:"
         f"measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000",
         "-ac", "2", "-c:a", "pcm_s16le", str(out)])


def final(video, audio, out, total):
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video)]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-map", "0:v"] + (["-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"] if audio else [])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p",
            *TAGS, "-movflags", "+faststart", "-t", f"{total:.3f}", str(out)]
    run(cmd)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    src_dir = args[0]
    only = set(args[args.index("--only") + 1:]) if "--only" in args else None
    cfg = json.loads((HERE / "edit.json").read_text())
    fps, p = cfg["fps"], cfg["music"]["beat_period"]
    BUILD.mkdir(exist_ok=True)
    RENDERS.mkdir(exist_ok=True)
    run([sys.executable, "-I", str(HERE / "labels.py"), str(LABELS)])

    # frame-exact cut points on the beat grid
    shots = cfg["shots"] + [cfg["end"]]
    beats, bounds = 0, [0]
    for s in cfg["shots"]:
        beats += s["beats"]
        bounds.append(round(beats * p * fps))
    total_frames = round((cfg["music"]["end"] - cfg["music"]["start"]) * fps)
    bounds.append(total_frames)

    parts = {"padat": [], "clean": []}
    print(f"{'shot':8} {'clip':9} {'start':>6} {'len':>5} {'speed':>5}")
    for i, s in enumerate(shots):
        n = bounds[i + 1] - bounds[i]
        src = find_clip(src_dir, s["clip"])
        assert s["out"] <= probe_dur(src) + 1e-3, f"{s['id']}: out past clip end"
        end_card = s is cfg["end"]
        for kind, text in (("padat", True), ("clean", False)):
            seg = BUILD / f"{i:02d}_{s['id']}_{kind}.mp4"
            parts[kind].append(seg)
            if only and s["id"] not in only and seg.exists():
                continue
            render_segment(src, s, n, fps, seg, text, end_card)
        speed = (s["out"] - s["in"]) / (n / fps)
        print(f"{s['id']:8} {s['clip']:9} {bounds[i] / fps:6.2f} {n / fps:5.2f} {speed:5.2f}")

    total = total_frames / fps
    bed = BUILD / "music.wav"
    music_bed(cfg, total, bed)
    for kind in ("padat", "clean"):
        joined = BUILD / f"joined_{kind}.mp4"
        concat(parts[kind], joined)
        final(joined, bed if kind == "padat" else None, RENDERS / f"marketing-{kind}.mp4", total)
    print(f"done: {total:.2f} s -> {RENDERS}")


if __name__ == "__main__":
    main()

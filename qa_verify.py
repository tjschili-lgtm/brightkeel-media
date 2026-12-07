#!/usr/bin/env python3
"""Independent QA: python qa_verify.py <render_dir> [--video] [--studio] [--lufs N] [--lufs-tol X]
    [--min-dur S] [--max-dur S] [--spec spec.json]
Checks report.json sha256 matches the artifact, and ffprobe facts.
--studio = short-form studio gate: --video checks plus loudness (default -14 LUFS +/-1.5, true peak
<= -1.0 dBTP), duration 6-60 s, and (with --spec) caption safe zones. Each flag can override.
Safe zones (1080x1920, platform UI): captions must sit inside x 60..1020 and y 250..1440; scenes
may declare captionBox {x,y,w,h}; scenes without one are reported as 'unchecked', never as pass.
Exit 0 = pass. Prints a JSON result for the hub job-metrics row."""
import json, os, re, subprocess, sys, hashlib
d = sys.argv[1]; studio = "--studio" in sys.argv; video = "--video" in sys.argv or studio
def opt(name, default=None):
    return type(default or 0.0)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
SAFE = (60, 250, 1020, 1440)  # x0, y0, x1, y1
rep = json.load(open(os.path.join(d, "report.json")))
art = os.path.join(d, rep["final"])
errs = []
h = hashlib.sha256(open(art, "rb").read()).hexdigest()
if h != rep.get("sha256"): errs.append("sha256 mismatch")
def probe(*a):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json", *a, art]))
info = probe("-show_format", "-show_streams")
dur = float(info["format"]["duration"])
codecs = {s["codec_type"]: s for s in info["streams"]}
if "audio" not in codecs: errs.append("no audio stream")
if video:
    v = codecs.get("video", {})
    if (v.get("width"), v.get("height")) != (1080, 1920): errs.append("not 1080x1920")
    if v.get("codec_name") != "h264": errs.append("not h264")
    if codecs.get("audio", {}).get("codec_name") != "aac": errs.append("audio not aac")
if dur < 1: errs.append("duration too short")
extra = {}
lo = opt("--min-dur", 6.0 if studio else None); hi = opt("--max-dur", 60.0 if studio else None)
if lo is not None and dur < lo: errs.append(f"duration {dur:.1f}s under {lo}s")
if hi is not None and dur > hi: errs.append(f"duration {dur:.1f}s over {hi}s")
target = opt("--lufs", -14.0 if studio else None)
if target is not None and "audio" in codecs:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", art, "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr

    summ = r[r.rfind("Summary:"):]
    mi = re.search(r"I:\s+(-?[\d.]+) LUFS", summ); mp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    if mi:
        lufs = float(mi.group(1)); tol = opt("--lufs-tol", 1.5)
        extra["lufs"] = lufs
        if abs(lufs - target) > tol: errs.append(f"loudness {lufs} LUFS not within {tol} of {target}")
    else: errs.append("loudness not measurable")
    if mp:
        extra["true_peak_dbtp"] = float(mp.group(1))
        if float(mp.group(1)) > -1.0: errs.append(f"true peak {mp.group(1)} dBTP above -1.0")
if "--spec" in sys.argv:
    spec = json.load(open(sys.argv[sys.argv.index("--spec") + 1]))
    unchecked = 0
    for i, sc in enumerate(spec.get("scenes", [])):
        b = sc.get("captionBox")
        if not b: unchecked += 1; continue
        x0, y0, x1, y1 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
        if x0 < SAFE[0] or y0 < SAFE[1] or x1 > SAFE[2] or y1 > SAFE[3]:
            errs.append(f"scene {i} caption outside safe zone {SAFE}")
        if sc.get("end", 0) - sc.get("start", 0) > 0 and sc["end"] > dur + 0.5: errs.append(f"scene {i} ends after video")
    extra["safe_zone_unchecked_scenes"] = unchecked
out = {**extra, "job": rep["job"], "qa_status": "pass" if not errs else "fail", "errors": errs, "sha256": h, "duration": round(dur, 2)}
print(json.dumps(out)); sys.exit(1 if errs else 0)

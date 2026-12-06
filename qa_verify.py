#!/usr/bin/env python3
"""Independent QA: python qa_verify.py <render_dir> [--video]
Checks report.json sha256 matches the artifact, and ffprobe facts.
Exit 0 = pass. Prints a JSON result for the hub job-metrics row."""
import json, os, subprocess, sys, hashlib
d = sys.argv[1]; video = "--video" in sys.argv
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
out = {"job": rep["job"], "qa_status": "pass" if not errs else "fail", "errors": errs, "sha256": h, "duration": round(dur, 2)}
print(json.dumps(out)); sys.exit(1 if errs else 0)

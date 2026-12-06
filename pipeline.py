#!/usr/bin/env python3
"""brightkeel-media render pipeline.
usage: python pipeline.py jobs/<job> <outdir>
Steps: render silent video -> narration (jobs/<job>/narration.mp3 if present,
else ElevenLabs API using ELEVENLABS_API_KEY + job voice_id) -> mux -> report.json
"""
import json, os, subprocess, sys, time, hashlib, urllib.request

job_dir, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
job = json.load(open(os.path.join(job_dir, "job.json")))
name = os.path.basename(os.path.normpath(job_dir))
report = {"job": name, "title": job.get("title")}

def sh(cmd):
    subprocess.run(cmd, check=True)

t0 = time.time()
audio_only = not job.get("renderer")
silent = os.path.join(out_dir, f"{name}_silent.mp4")
if not audio_only:
    sh([sys.executable, job["renderer"], silent])
report["render_seconds"] = round(time.time() - t0, 1)

if job.get("silent_only") and not audio_only:
    # silent preview mode: no ElevenLabs call, no credits spent
    report["status"] = "ok_silent_preview"
    report["credits_used"] = 0
    report["final"] = os.path.basename(silent)
    report["bytes"] = os.path.getsize(silent)
    report["sha256"] = hashlib.sha256(open(silent, "rb").read()).hexdigest()
    report["total_seconds"] = round(time.time() - t0, 1)
    json.dump(report, open(os.path.join(out_dir, "report.json"), "w"), indent=2)
    print(json.dumps(report, indent=2)); sys.exit(0)

audio = os.path.join(job_dir, job.get("narration_file", "narration.mp3"))
if not os.path.exists(audio):
    key = os.environ.get("ELEVENLABS_API_KEY")
    voice = os.environ.get("ELEVENLABS_VOICE_ID") or job.get("voice_id")
    if not key or not voice:
        report["status"] = "silent_only"
        report["note"] = "No narration.mp3 and no ELEVENLABS_API_KEY/voice_id; silent video only."
        json.dump(report, open(os.path.join(out_dir, "report.json"), "w"), indent=2)
        print(json.dumps(report, indent=2)); sys.exit(0)
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
        data=json.dumps({"text": job["narration_text"], "model_id": job.get("model_id", "eleven_multilingual_v2")}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"})
    audio = os.path.join(out_dir, f"{name}_narration.mp3")
    with urllib.request.urlopen(req, timeout=120) as r, open(audio, "wb") as f:
        f.write(r.read())
        cost = r.headers.get("character-cost")
        if cost is not None:
            report["credits_used"] = int(cost)
        report["chars"] = len(job["narration_text"])
        report["model_id"] = job.get("model_id")
    report["narration_source"] = "elevenlabs_api"
else:
    report["narration_source"] = "job_file"

if audio_only:
    report["status"] = "ok_audio_only"
    report["final"] = os.path.basename(audio)
    report["chars"] = len(job.get("narration_text", ""))
    report["model_id"] = job.get("model_id")
    report["sha256"] = hashlib.sha256(open(audio, "rb").read()).hexdigest()
    json.dump(report, open(os.path.join(out_dir, "report.json"), "w"), indent=2)
    print(json.dumps(report, indent=2)); sys.exit(0)
final = os.path.join(out_dir, f"{name}.mp4")
sh(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-map", "0:v", "-map", "1:a",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-shortest", final])
report["status"] = "ok"
report["final"] = os.path.basename(final)
report["bytes"] = os.path.getsize(final)
report["sha256"] = hashlib.sha256(open(final, "rb").read()).hexdigest()
report["total_seconds"] = round(time.time() - t0, 1)
json.dump(report, open(os.path.join(out_dir, "report.json"), "w"), indent=2)
print(json.dumps(report, indent=2))

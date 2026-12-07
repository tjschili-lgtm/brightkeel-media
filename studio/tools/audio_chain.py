"""Studio audio chain (no paid APIs).
Usage: audio_chain.py <video.mp4> <out.mp4> [--music m.mp3] [--voice v.wav|mp3] [--lufs -14] [--tts "text" (needs espeak-ng)]
- music ducks under voice (sidechaincompress), voice gets light EQ+compression
- two-pass loudnorm to target LUFS (default -14), true peak -1.5 dB
- never calls ElevenLabs; pass an existing narration file as --voice
Prints a JSON report (measured LUFS/TP before and after)."""
import sys, json, subprocess, argparse, shutil, tempfile, os, re

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit(f"ffmpeg failed: {' '.join(cmd[:4])}...\n{r.stderr[-800:]}")
    return r.stderr

def measure(path):
    err = run(["ffmpeg","-hide_banner","-nostats","-i",path,"-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json","-vn","-f","null","-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    return json.loads(m.group(0))

def duration(p):
    return subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p],capture_output=True,text=True).stdout.strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("out")
    ap.add_argument("--music"); ap.add_argument("--voice"); ap.add_argument("--tts")
    ap.add_argument("--lufs", type=float, default=-14.0)
    a = ap.parse_args()
    tmp = tempfile.mkdtemp()
    voice = a.voice
    if a.tts and not voice:
        if not shutil.which("espeak-ng"): sys.exit("--tts needs espeak-ng (draft voice only)")
        voice = os.path.join(tmp, "tts.wav"); run(["espeak-ng","-v","en-us","-s","160","-w",voice,a.tts])
    ins = []; fc = []; n = 1
    if a.music: ins += ["-stream_loop","-1","-i",a.music]; mi = n; n += 1
    if voice: ins += ["-i", voice]; vi = n; n += 1
    if a.music and voice:
        fc += [f"[{vi}:a]highpass=f=80,acompressor=threshold=0.125:ratio=3:attack=5:release=120,asplit=2[v1][v2]",
               f"[{mi}:a]volume=0.55[m0]",
               "[m0][v2]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md]",
               "[v1][md]amix=inputs=2:duration=longest:normalize=0[mix]"]
    elif a.music: fc.append(f"[{mi}:a]volume=0.8[mix]")
    elif voice: fc.append(f"[{vi}:a]highpass=f=80,acompressor=threshold=0.125:ratio=3[mix]")
    else: fc.append("[0:a]anull[mix]")
    pre = os.path.join(tmp, "pre.m4a")
    run(["ffmpeg","-y","-hide_banner","-i",a.video]+ins+["-filter_complex",";".join(fc),"-map","[mix]","-t",duration(a.video),"-c:a","aac","-b:a","192k",pre])
    m1 = measure(pre)
    ln = (f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11:measured_I={m1['input_i']}:measured_TP={m1['input_tp']}:"
          f"measured_LRA={m1['input_lra']}:measured_thresh={m1['input_thresh']}:offset={m1['target_offset']}:linear=true")
    run(["ffmpeg","-y","-hide_banner","-i",a.video,"-i",pre,"-map","0:v","-map","1:a","-af",ln,"-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000","-shortest",a.out])
    m2 = measure(a.out)
    print(json.dumps({"out":a.out,"target_lufs":a.lufs,"before_lufs":m1["input_i"],"after_lufs":m2["input_i"],"after_tp":m2["input_tp"]}))
if __name__ == "__main__": main()

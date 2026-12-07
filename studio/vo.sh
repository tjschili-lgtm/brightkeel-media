set -euo pipefail
# ---------- 1. voice: real interview soundbites, cleaned + remastered ----------
if [ -n "${KSCO:-}" ]; then
  python3 - "$KSCO" "$VO_PARTS_FILE" "$OUT/out.wav" <<'PY'
import sys,subprocess
src,parts,out=sys.argv[1],sys.argv[2],sys.argv[3]
rs=[tuple(map(float,l.split()[:2])) for l in open(parts) if l.strip()]
GAP=0.45; fc=[]; n=0
for i,(s,e) in enumerate(rs):
    fc.append(f'[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d=0.025,afade=t=out:st={e-s-0.04:.3f}:d=0.04,apad=pad_dur={GAP}[p{i}]')
cat=''.join(f'[p{i}]' for i in range(len(rs)))
fc.append(f'{cat}concat=n={len(rs)}:v=0:a=1,aresample=48000,highpass=f=90,lowpass=f=12000,afftdn=nf=-30:tn=1,equalizer=f=250:t=q:w=1:g=-2.5,equalizer=f=3000:t=q:w=1.2:g=3,equalizer=f=9000:t=q:w=1:g=1.5,deesser=i=0.35,acompressor=threshold=-22dB:ratio=3.5:attack=6:release=160:makeup=4,alimiter=limit=0.9,aformat=sample_fmts=fltp:channel_layouts=stereo[o]')
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',src,'-filter_complex',';'.join(fc),'-map','[o]',out],capture_output=True,text=True)
if r.returncode: sys.stderr.write('VOERR '+r.stderr[-1500:]); sys.exit(1)
PY
fi

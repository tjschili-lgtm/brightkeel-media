set -euo pipefail
W=1080; H=1920; FPS=24
GRADE="eq=contrast=1.04:saturation=1.0:gamma_r=1.012:gamma_b=0.988,unsharp=5:5:0.45:3:3:0,vignette=PI/5.5:eval=init,noise=alls=2:allf=t"
seg () { ffmpeg -nostdin -v error -y -i "$1" -t 5 -an -vf "scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,$GRADE,setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 14 "$2"; }
seg "$R1" "$TMP/s0.mp4"; seg "$R2" "$TMP/s1.mp4"; seg "$R3" "$TMP/s2.mp4"; seg "$R4" "$TMP/s3.mp4"
ffmpeg -nostdin -v error -y -i "$R5" -loop 1 -t 9.5 -i "$TXT" -filter_complex "[0:v]trim=0:6,setpts=PTS-STARTPTS,scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,setsar=1,tpad=stop_mode=clone:stop_duration=3.5,scale=w='trunc(1080*(1+0.05*t/9.5)/2)*2':h=-2:eval=frame:flags=bicubic,crop=$W:$H,setsar=1,$GRADE[g];[1:v]format=rgba,fade=t=in:st=4.3:d=0.7:alpha=1[o];[g][o]overlay=0:0:shortest=1,settb=1/15360,format=yuv420p" -t 9.5 -an -c:v libx264 -preset ultrafast -crf 14 "$TMP/s4.mp4"
python3 - "$TMP" "$MUSIC" "$VO" "$LOGO" "$OUT/out.mp4" <<'PY'
import sys,subprocess
tmp,music,voice,logo,out=sys.argv[1:6]
durs=[5,5,5,5,9.5]; n=5
inp=[]
for k in range(n): inp+=['-i',f'{tmp}/s{k}.mp4']
t=sum(durs)
fc=''.join(f'[{k}:v]' for k in range(n))+f'concat=n={n}:v=1:a=0[cv]'
fc+=(f';[{n+2}:v]format=rgba[lg];[cv][lg]overlay=x=W-w-34:y=150:enable=\'lt(t,24.2)\',fade=t=out:st={t-0.6:.3f}:d=0.6[vo]'
     f';[{n+1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=0.12:end=8.85,asetpts=PTS-STARTPTS,afade=t=out:st=8.55:d=0.18,adelay=1200|1200[a1]'
     f';[{n+3}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=8.85,asetpts=PTS-STARTPTS,adelay=15300|15300[a2]'
     f';[a1][a2]amix=inputs=2:normalize=0,apad,atrim=0:{t:.3f},asplit=2[vx][sc]'
     f';[{n}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{t:.3f},afade=t=in:d=0.8,afade=t=out:st={t-2.5:.3f}:d=2.5,volume=0.5[m0]'
     f';[m0][sc]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=450:makeup=1[m]'
     f';[vx][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,alimiter=limit=0.8:level=false[ao]')
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y']+inp+['-i',music,'-i',voice,'-i',logo,'-i',voice,'-filter_complex',fc,'-map','[vo]','-map','[ao]','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','256k','-t',f'{t:.3f}',out],capture_output=True,text=True)
if r.returncode: sys.stderr.write('FFERR '+r.stderr[-2000:]); sys.exit(1)
print('total',t)
PY

set -euo pipefail
W=1080; H=1920; FPS=30; F=0.4
GRADE="eq=contrast=1.04:saturation=1.0:gamma_r=1.012:gamma_b=0.988,unsharp=5:5:0.45:3:3:0,vignette=PI/5.5:eval=init,noise=alls=2:allf=t"
seg () { # src out dur
  ffmpeg -nostdin -v error -y -i "$1" -t "$3" -an -vf "scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,$GRADE,setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 14 "$2"
}
seg "$R1" "$TMP/s0.mp4" 6
seg "$R2" "$TMP/s1.mp4" 6
seg "$R3" "$TMP/s2.mp4" 6
# office shot: camera is locked and the bag never moves, so the bag area is taken from the approved still
# (correct label wording); only the pour comes from the moving footage. Then grade + review card.
ffmpeg -nostdin -v error -y -i "$STILL" -vf "scale=1080:-2:flags=lanczos,crop=1080:1920,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='255*clip(min(min(X-50,640-X),min(Y-330,1610-Y))/28,0,1)'" -frames:v 1 "$TMP/bagmask.png"
ffmpeg -nostdin -v error -y -i "$R4" -loop 1 -t 6 -i "$TMP/bagmask.png" -loop 1 -t 6 -i "$OVT" -filter_complex "[0:v]scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,setsar=1[v];[1:v]format=rgba[m];[v][m]overlay=0:0:shortest=1,$GRADE[g];[2:v]format=rgba,fade=t=in:st=0.9:d=0.5:alpha=1[o];[g][o]overlay=0:0:shortest=1,settb=1/15360,format=yuv420p" -t 6 -an -c:v libx264 -preset ultrafast -crf 14 "$TMP/s3.mp4"
# end card: gentle 3% push over 5.5s
ffmpeg -nostdin -v error -y -loop 1 -t 5.5 -i "$ENDCARD" -vf "fps=$FPS,scale=w='trunc(1080*(1+0.04*t/5.5)/2)*2':h=-2:eval=frame:flags=bicubic,crop=$W:$H,setsar=1,settb=1/15360,format=yuv420p" -an -c:v libx264 -preset ultrafast -crf 14 "$TMP/s4.mp4"
python3 - "$TMP" "$MUSIC" "$VO" "$LOGO" "$OUT/out.mp4" <<'PY'
import sys,subprocess
tmp,music,voice,logo,out=sys.argv[1:6]
durs=[6,6,6,6,5.5]; n=5
inp=[]
for k in range(n): inp+=['-i',f'{tmp}/s{k}.mp4']
t=sum(durs); LE=t-durs[-1]
fc=''.join(f'[{k}:v]' for k in range(n))+f'concat=n={n}:v=1:a=0[cv]'; pv='cv'
fc+=(f';[{n+2}:v]format=rgba[lg];[{pv}][lg]overlay=x=W-w-34:y=150:enable=\'lt(t,18)\',fade=t=in:st=0:d=0.4,fade=t=out:st={t-0.5:.3f}:d=0.5[vo]'
     f';[{n+1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay=700|700,apad,atrim=0:{t:.3f},asplit=2[vx][sc]'
     f';[{n}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{t:.3f},afade=t=in:d=0.6,afade=t=out:st={t-2.2:.3f}:d=2.2,volume=0.5[m0]'
     f';[m0][sc]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=450:makeup=1[m]'
     f';[vx][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[ao]')
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y']+inp+['-i',music,'-i',voice,'-i',logo,'-filter_complex',fc,'-map','[vo]','-map','[ao]','-c:v','libx264','-preset','faster','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','256k',out],capture_output=True,text=True)
if r.returncode: sys.stderr.write('FFERR '+r.stderr[-2000:]); sys.exit(1)
print('total',t)
PY

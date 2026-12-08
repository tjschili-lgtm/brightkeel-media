set -euo pipefail
W=1080; H=1920; FPS=30
GRADE="eq=contrast=1.04:saturation=1.0:gamma_r=1.012:gamma_b=0.988,unsharp=5:5:0.45:3:3:0,vignette=PI/5.5:eval=init,noise=alls=2:allf=t"
D=5
ffmpeg -nostdin -v error -y -i "$BAG" -vf "format=rgba,crop=iw*0.775:ih*0.895:iw*0.068:ih*0.040" "$TMP/bagc.png"
baglayer () { # out BH BX BASE warm(0/1)
  local out=$1 BH=$2 BX=$3 BASE=$4 WARM=$5
  local CB="colorbalance=rs=0.06:gs=0.015:bs=-0.07:rm=0.04:bm=-0.05:rh=0.02:bh=-0.03"
  [ "$WARM" = 0 ] && CB="colorbalance=rs=0.02:bs=-0.02"
  ffmpeg -nostdin -v error -y -i "$TMP/bagc.png" -vf "scale=-2:$BH:flags=lanczos,eq=brightness=0.05:contrast=1.05:saturation=1.12:gamma=1.03,$CB,unsharp=5:5:0.5" "$TMP/bag_$out.png"
  local BW; BW=$(ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$TMP/bag_$out.png")
  local BY=$((BASE-BH))
  ffmpeg -nostdin -v error -y -f lavfi -i "color=c=black@0:s=1080x1920,format=rgba" -i "$TMP/bag_$out.png" -filter_complex "\
[1:v]split=3[b][s1][s2];\
[s1]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.6',scale=iw*1.02:ih*0.06,pad=iw+160:ih+160:80:80:color=black@0,gblur=sigma=9[c];\
[s2]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.18',scale=iw*1.15:ih*0.16,pad=iw+240:ih+240:120:120:color=black@0,gblur=sigma=28[d];\
[0:v][d]overlay=x=$((BX-BW*7/100-120+25)):y=$((BASE-BH*9/100-120))[t1];\
[t1][c]overlay=x=$((BX-BW/100-80)):y=$((BASE-BH*4/100-80))[t2];\
[t2][b]overlay=x=$BX:y=$BY,format=rgba" -frames:v 1 "$TMP/$out.png"
}
seg () { # src out [layer]
  if [ $# -ge 3 ]; then
    ffmpeg -nostdin -v error -y -i "$1" -loop 1 -t $D -i "$3" -filter_complex "[0:v]scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,setsar=1[v];[1:v]format=rgba[m];[v][m]overlay=0:0:shortest=1,$GRADE,settb=1/15360,format=yuv420p" -t $D -an -c:v libx264 -preset ultrafast -crf 14 "$2"
  else
    ffmpeg -nostdin -v error -y -i "$1" -t $D -an -vf "scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,$GRADE,setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 14 "$2"
  fi
}
baglayer L1 ${B1H:-600} ${B1X:-157} ${B1B:-1500} 1
baglayer L3 ${B3H:-560} ${B3X:-120} ${B3B:-1500} 1
baglayer LE ${BEH:-900} ${BEX:-247} ${BEB:-1080} 0
seg "$R1" "$TMP/s0.mp4" "$TMP/L1.png"
seg "$R2" "$TMP/s1.mp4"
seg "$R3" "$TMP/s2.mp4" "$TMP/L3.png"
ffmpeg -nostdin -v error -y -i "$R4" -loop 1 -t $D -i "$OVT" -filter_complex "[0:v]scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,setsar=1,$GRADE[g];[1:v]format=rgba,fade=t=in:st=0.5:d=0.5:alpha=1[o];[g][o]overlay=0:0:shortest=1,settb=1/15360,format=yuv420p" -t $D -an -c:v libx264 -preset ultrafast -crf 14 "$TMP/s3.mp4"
ffmpeg -nostdin -v error -y -i "$ENDCARD" -i "$TMP/LE.png" -filter_complex "[0:v]scale=$W:$H[b];[1:v]format=rgba[l];[b][l]overlay=0:0" -frames:v 1 "$TMP/ec.png"
ffmpeg -nostdin -v error -y -loop 1 -t 5.5 -i "$TMP/ec.png" -vf "fps=$FPS,scale=w='trunc(1080*(1+0.04*t/5.5)/2)*2':h=-2:eval=frame:flags=bicubic,crop=$W:$H,setsar=1,settb=1/15360,format=yuv420p" -an -c:v libx264 -preset ultrafast -crf 14 "$TMP/s4.mp4"
python3 - "$TMP" "$MUSIC" "$VO" "$LOGO" "$OUT/out.mp4" <<'PY'
import sys,subprocess
tmp,music,voice,logo,out=sys.argv[1:6]
durs=[5,5,5,5,5.5]; n=5
inp=[]
for k in range(n): inp+=['-i',f'{tmp}/s{k}.mp4']
t=sum(durs)
fc=''.join(f'[{k}:v]' for k in range(n))+f'concat=n={n}:v=1:a=0[cv]'
fc+=(f';[{n+2}:v]format=rgba[lg];[cv][lg]overlay=x=W-w-34:y=150:enable=\'lt(t,20)\',fade=t=in:st=0:d=0.4,fade=t=out:st={t-0.5:.3f}:d=0.5[vo]'
     f';[{n+1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start=0.28,asetpts=PTS-STARTPTS,adelay=600|600,apad,atrim=0:{t:.3f},asplit=2[vx][sc]'
     f';[{n}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{t:.3f},afade=t=in:d=0.6,afade=t=out:st={t-2.2:.3f}:d=2.2,volume=0.5[m0]'
     f';[m0][sc]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=450:makeup=1[m]'
     f';[vx][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[ao]')
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y']+inp+['-i',music,'-i',voice,'-i',logo,'-filter_complex',fc,'-map','[vo]','-map','[ao]','-c:v','libx264','-preset','faster','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','256k',out],capture_output=True,text=True)
if r.returncode: sys.stderr.write('FFERR '+r.stderr[-2000:]); sys.exit(1)
print('total',t)
PY

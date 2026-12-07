set -euo pipefail
W=1080; H=1920; FPS=30; F=0.25
GRADE="eq=contrast=1.05:saturation=1.0:gamma_r=1.015:gamma_b=0.985,unsharp=5:5:0.55:3:3:0,vignette=PI/5:eval=init,noise=alls=3:allf=t"
SG="eq=contrast=1.04:saturation=1.02:gamma_r=1.015:gamma_b=0.985,unsharp=5:5:0.6:3:3:0,vignette=PI/5.5:eval=init,noise=alls=3:allf=t"
# ---------- 2. picture segments ----------
i=0; durs=()
while IFS='|' read -r kind key a b c; do
  [ -z "$kind" ] && continue
  src="${!key}"; o="$TMP/s$i.mp4"
  if [ "$kind" = raw ]; then
    ffmpeg -nostdin -v error -y -i "$src" -f lavfi -t "$a" -i anullsrc=r=48000:cl=stereo -map 0:v -map 1:a -t "$a" -vf "setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 12 -c:a aac -b:a 192k "$o"
    d="$a"
  elif [ "$kind" = sclip ]; then
    ffmpeg -nostdin -v error -y -i "$src" -f lavfi -t "$b" -i anullsrc=r=48000:cl=stereo -map 0:v -map 1:a -t "$b" -vf "setpts=$a*PTS,scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,$GRADE,setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 14 -c:a aac -b:a 192k "$o"
    d="$b"
  elif [ "$kind" = clip ]; then
    CZ=""; [ "$c" != "0" ] && CZ="crop=trunc(iw/$c/2)*2:trunc(ih/$c/2)*2,"
    ffmpeg -nostdin -v error -y -ss "$a" -t "$b" -i "$src" -f lavfi -t "$b" -i anullsrc=r=48000:cl=stereo -map 0:v -map 1:a -vf "${CZ}scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,fps=$FPS,$GRADE,setsar=1,settb=1/15360,format=yuv420p" -c:v libx264 -preset ultrafast -crf 14 -c:a aac -b:a 192k -shortest "$o"
    d="$b"
  else
    n=$(python3 -c "print(int($a*$FPS))")
    if [ "$kind" = fit ]; then
      PRE="split[x][y];[x]scale=$((W*3/2)):$((H*3/2)):force_original_aspect_ratio=increase,crop=$((W*3/2)):$((H*3/2)),boxblur=60:6,eq=brightness=-0.10:saturation=0.85[bg];[y]scale=$((W*3/2-90)):-2:flags=lanczos,unsharp=7:7:0.8[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
    else
      PRE="scale=$((W*3/2)):$((H*3/2)):force_original_aspect_ratio=increase:flags=lanczos,crop=$((W*3/2)):$((H*3/2))"
    fi
    ffmpeg -nostdin -v error -y -i "$src" -f lavfi -t "$a" -i anullsrc=r=48000:cl=stereo -filter_complex "[0:v]$PRE,zoompan=z='$b+($c-$b)*on/$n':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=$n:s=${W}x${H}:fps=$FPS,$SG,setsar=1,settb=1/15360,format=yuv420p[v]" -map "[v]" -map 1:a -c:v libx264 -preset ultrafast -crf 14 -c:a aac -b:a 192k -shortest "$o"
    d="$a"
  fi
  durs+=("$d"); i=$((i+1))
done < "$PLAN_FILE"
# ---------- 3. assemble, mix (music ducked under voice), master ----------
python3 - "$TMP" "${MUSIC:-none}" "${VOICE:-none}" "$OUT/out.mp4" "$i" "${durs[@]}" <<'PY'
import sys,subprocess,os
tmp,music,voice,out,n=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4],int(sys.argv[5]); durs=[float(x) for x in sys.argv[6:6+n]]
F=0.25; VD=int(float(os.environ.get('VO_DELAY','0.6'))*1000); MV=float(os.environ.get('MUSIC_VOL','0.55'))
inp=[]
for k in range(n): inp+=['-i',f'{tmp}/s{k}.mp4']
vf=[];pv='0:v';t=durs[0]
for k in range(1,n):
    vf.append(f'[{pv}][{k}:v]xfade=transition=fade:duration={F}:offset={t-F:.3f}[v{k}]'); pv=f'v{k}'; t+=durs[k]-F
fc=';'.join(vf)
if os.environ.get('VIDEO_ONLY'):
    fc=(fc+';' if fc else '')+f'[{pv}]null[vo]'
    r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y']+inp+['-filter_complex',fc,'-map','[vo]','-an','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',out],capture_output=True,text=True)
    if r.returncode: sys.stderr.write('FFERR '+r.stderr[-1500:]); sys.exit(1)
    sys.exit(0)
fc+=(f';[{n+1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay={VD}|{VD},apad,atrim=0:{t:.3f},asplit=2[vx][sc]'
     f';[{n}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{t:.3f},afade=t=in:d=0.6,afade=t=out:st={t-2.0:.3f}:d=2.0,volume={MV}[m0]'
     f';[m0][sc]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=450:makeup=1[m]'
     f';[vx][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[ao]'
     f';[{pv}]fade=t=in:st=0:d=0.4[vf]')
logo=os.environ.get('LOGO','')
extra=[]
if logo and os.path.exists(logo):
    LE=t-durs[-1]+F
    fc+=f";[{n+2}:v]format=rgba[lg];[vf][lg]overlay=x=W-w-34:y=150:enable='lt(t,{LE:.3f})':shortest=1[vo]"
    extra=['-loop','1','-i',logo]
else:
    fc+=';[vf]null[vo]'
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-y']+inp+['-i',music,'-i',voice]+extra+['-filter_complex',fc,'-map','[vo]','-map','[ao]','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','256k',out],capture_output=True,text=True)
if r.returncode:
    sys.stderr.write('FFERR '+r.stderr[-1500:]); sys.exit(1)
PY

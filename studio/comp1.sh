set -e
# Place Ted's REAL bag photo (cutout) on a 4:5 scene plate. Vars: CXP BASEP HP (percent of 1350-high frame)
CXP=${CXP:-30}; BASEP=${BASEP:-84}; HP=${HP:-58}
ffmpeg -nostdin -v error -y -i "$PLATE" -vf "scale=1080:1350:force_original_aspect_ratio=increase,crop=1080:1350" "$TMP/p.png"
BH=$((1350*HP/100)); BASE=$((1350*BASEP/100))
ffmpeg -nostdin -v error -y -i "$BAG" -vf "format=rgba,crop=iw*0.775:ih*0.895:iw*0.068:ih*0.040,scale=-2:$BH:flags=lanczos,eq=brightness=0.06:contrast=1.05:saturation=1.15:gamma=1.03,colorbalance=rs=0.06:gs=0.015:bs=-0.07:rm=0.04:bm=-0.05:rh=0.02:bh=-0.03,unsharp=5:5:0.5" "$TMP/b.png"
BW=$(ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$TMP/b.png")
BX=$((1080*CXP/100-BW/2))
ffmpeg -nostdin -v error -y -i "$TMP/p.png" -i "$TMP/b.png" -filter_complex "\
[1:v]split=3[b][s1][s2];\
[s1]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.55',scale=iw*0.98:ih*0.05,pad=iw+160:ih+160:80:80:color=black@0,gblur=sigma=8[c];\
[s2]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.16',scale=iw*1.1:ih*0.12,pad=iw+240:ih+240:120:120:color=black@0,gblur=sigma=26[d];\
[0:v][d]overlay=x=$((BX-BW*5/100-120)):y=$((BASE-BH*7/100-120))[t1];\
[t1][c]overlay=x=$((BX+BW/100-80)):y=$((BASE-BH*3/100-80))[t2];\
[t2][b]overlay=x=$BX:y=$((BASE-BH))" -frames:v 1 "$OUT/out.png"

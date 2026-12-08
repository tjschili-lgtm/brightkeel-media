# Builds $TMP/baglayer.png (1080x1920, transparent) = Ted's REAL bag photo cutout + soft contact shadow.
BH=${BH:-860}; BX=${BX:-45}; BASE=${BASE:-1548}
ffmpeg -nostdin -v error -y -i "$BAG" -vf "format=rgba,crop=iw*0.775:ih*0.895:iw*0.068:ih*0.040,scale=-2:$BH:flags=lanczos,eq=brightness=0.06:contrast=1.05:saturation=1.15:gamma=1.03,colorbalance=rs=0.06:gs=0.015:bs=-0.07:rm=0.04:gm=0.0:bm=-0.05:rh=0.02:bh=-0.03,unsharp=5:5:0.5" "$TMP/bag.png"
BW=$(ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$TMP/bag.png")
BY=$((BASE-BH))
ffmpeg -nostdin -v error -y -f lavfi -i "color=c=black@0:s=1080x1920,format=rgba" -i "$TMP/bag.png" -filter_complex "\
[1:v]split=3[b][s1][s2];\
[s1]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.6',scale=iw*1.02:ih*0.06,pad=iw+160:ih+160:80:80:color=black@0,gblur=sigma=9[c];\
[s2]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.18',scale=iw*1.15:ih*0.16,pad=iw+240:ih+240:120:120:color=black@0,gblur=sigma=28[d];\
[0:v][d]overlay=x=$((BX-BW*7/100-120+25)):y=$((BASE-BH*9/100-120))[t1];\
[t1][c]overlay=x=$((BX-BW/100-80)):y=$((BASE-BH*4/100-80))[t2];\
[t2][b]overlay=x=$BX:y=$BY,format=rgba" -frames:v 1 "$TMP/baglayer.png"

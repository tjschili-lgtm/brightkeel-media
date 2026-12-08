set -e
# Real-bag stills for feed posts. BAG = Ted's real 2026 pouch cutout (alpha). No AI-drawn bags or labels.
prep_bag () { # height out
  ffmpeg -nostdin -v error -y -i "$BAG" -vf "format=rgba,crop=iw*0.775:ih*0.895:iw*0.068:ih*0.040,scale=-2:$1:flags=lanczos,eq=brightness=0.06:contrast=1.05:saturation=1.15:gamma=1.03,colorbalance=rs=0.06:gs=0.015:bs=-0.07:rm=0.04:bm=-0.05:rh=0.02:bh=-0.03,unsharp=5:5:0.5" "$2"
}
comp () { # plate_scaled bagH bagX base out
  prep_bag $2 "$TMP/b.png"
  BW=$(ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$TMP/b.png")
  ffmpeg -nostdin -v error -y -i "$1" -i "$TMP/b.png" -filter_complex "\
[1:v]split=3[b][s1][s2];\
[s1]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.6',scale=iw*1.02:ih*0.06,pad=iw+160:ih+160:80:80:color=black@0,gblur=sigma=9[c];\
[s2]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.18',scale=iw*1.15:ih*0.16,pad=iw+240:ih+240:120:120:color=black@0,gblur=sigma=28[d];\
[0:v][d]overlay=x=$(($3-BW*7/100-95)):y=$(($4-$2*9/100-120))[t1];\
[t1][c]overlay=x=$(($3-BW/100-80)):y=$(($4-$2*4/100-80))[t2];\
[t2][b]overlay=x=$3:y=$(($4-$2))" -frames:v 1 "$5"
  echo "$BW"
}
# A: office counter, 4:5 feed
ffmpeg -nostdin -v error -y -i "$PO" -vf "scale=1080:-2,crop=1080:1920" "$TMP/po.png"
comp "$TMP/po.png" 860 45 1548 "$TMP/a_full.png" >/dev/null
ffmpeg -nostdin -v error -y -i "$TMP/a_full.png" -vf "crop=1080:1350:0:420" "$TMP/A_office_45.png"
cp "$TMP/a_full.png" "$TMP/A_office_916.png"
# B: Christmas-tree counter
ffmpeg -nostdin -v error -y -i "$PT" -vf "scale=-2:1350" "$TMP/pt.png"
TW=$(ffprobe -v error -select_streams v -show_entries stream=width -of csv=p=0 "$TMP/pt.png")
BH=$((1350*62/100)); BASE=$((1350*80/100))
BWEST=$((BH*64/100)); BX=$((TW*40/100-BWEST/2))
comp "$TMP/pt.png" $BH $BX $BASE "$TMP/b_full.png" >/dev/null
CX=$((TW*40/100-540)); [ $CX -lt 0 ] && CX=0; [ $((CX+1080)) -gt $TW ] && CX=$((TW-1080))
ffmpeg -nostdin -v error -y -i "$TMP/b_full.png" -vf "crop=1080:1350:$CX:0" "$TMP/B_tree_45.png"
SX=$((TW*40/100-380)); [ $SX -lt 0 ] && SX=0
ffmpeg -nostdin -v error -y -i "$TMP/b_full.png" -vf "crop=760:1350:$SX:0,scale=1080:1920:flags=lanczos" "$TMP/B_tree_916.png"
ffmpeg -nostdin -v error -y -i "$TMP/A_office_45.png" -i "$TMP/B_tree_45.png" -filter_complex hstack=2 "$OUT/pair.png"
mkdir -p "$OUT"; cp "$TMP"/A_office_45.png "$TMP"/B_tree_45.png "$TMP"/B_tree_916.png "$TMP"/A_office_916.png "$OUT"/ 2>/dev/null || true

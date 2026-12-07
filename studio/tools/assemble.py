"""assemble.py spec.json -> 1080x1920 h264/aac, -14 LUFS
spec: {"out":..., "music":..., "shots":[{"type":"clip","src":..,"in":0,"dur":5,"sfx":0.6,"title":null},
       {"type":"still","src":png,"dur":4,"zoom":[1.0,1.06]}], "fade":0.4}"""
import json, subprocess, sys, os
S=json.load(open(sys.argv[1])); W,H,FPS=1080,1920,30
tmp='build/seg'; os.makedirs(tmp,exist_ok=True)
segs=[]
GRADE="eq=contrast=1.04:saturation=0.96,colorbalance=rs=0.02:bs=-0.02:rh=0.02:bh=-0.03,vignette=PI/5,noise=alls=5:allf=t"
for i,s in enumerate(S['shots']):
    o=f"{tmp}/s{i}.mp4"; d=s['dur']
    if s['type']=='clip':
        vf=f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},{GRADE},format=yuv420p"
        a=f"volume={s.get('sfx',0.5)}"
        cmd=['ffmpeg','-y','-v','error','-ss',str(s.get('in',0)),'-t',str(d),'-i',s['src'],'-vf',vf,'-af',a+",aresample=48000",'-ac','2','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k',o]
    else:
        z0,z1=s.get('zoom',[1.0,1.06]); n=int(d*FPS)
        vf=(f"scale={W*2}:{H*2},zoompan=z='{z0}+({z1}-{z0})*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
            f"noise=alls=4:allf=t,format=yuv420p")
        cmd=['ffmpeg','-y','-v','error','-loop','1','-t',str(d),'-i',s['src'],'-f','lavfi','-t',str(d),'-i','anullsrc=r=48000:cl=stereo',
             '-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k','-shortest',o]
    subprocess.run(cmd,check=True); segs.append((o,d))
# xfade chain
F=S.get('fade',0.4); inputs=[]; 
for o,_ in segs: inputs+=['-i',o]
vf=[];af=[]; prev_v='0:v'; prev_a='0:a'; t=segs[0][1]
for k in range(1,len(segs)):
    off=t-F
    vf.append(f"[{prev_v}][{k}:v]xfade=transition=fade:duration={F}:offset={off:.3f}[v{k}]")
    af.append(f"[{prev_a}][{k}:a]acrossfade=d={F}[a{k}]")
    prev_v=f"v{k}"; prev_a=f"a{k}"; t=t+segs[k][1]-F
total=t
fc=";".join(vf+af)
# music bed + final fade
fc+=f";[{len(segs)}:a]atrim=0:{total},afade=t=out:st={total-1.5}:d=1.5,volume={S.get('music_vol',0.55)}[m];[{prev_a}][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
fc+=f";[{prev_v}]fade=t=in:st=0:d=0.5,fade=t=out:st={total-0.6}:d=0.6[vout]"
cmd=['ffmpeg','-y','-v','error']+inputs+['-i',S['music'],'-filter_complex',fc,'-map','[vout]','-map','[aout]',
     '-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-c:a','aac','-b:a','192k','-ar','48000',S['out']]
subprocess.run(cmd,check=True); print(S['out'],round(total,2))

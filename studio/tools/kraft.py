from PIL import Image, ImageFilter, ImageDraw
import numpy as np
W,H=1080,1920
lab=Image.open('src/label.jpg').convert('RGB')
a=np.asarray(lab).astype(float)
patch=a[8:100,8:1240]; mean=patch.reshape(-1,3).mean(0)
rng=np.random.default_rng(3)
def noise(s):
    n=rng.normal(0,1,(H//s+2,W//s+2)); return np.asarray(Image.fromarray(((n*40)+128).clip(0,255).astype('uint8')).resize((W,H),Image.BICUBIC)).astype(float)-128
n=noise(2)*0.5+noise(6)*0.35+noise(60)*0.12+noise(300)*0.15
f=Image.new('L',(W,H),0);d=ImageDraw.Draw(f)
for i in range(3500):
    x,y=rng.integers(0,W),rng.integers(0,H);ang=rng.uniform(0,np.pi);L=rng.uniform(5,18)
    d.line([x,y,x+L*np.cos(ang),y+L*np.sin(ang)],fill=int(rng.uniform(15,45)),width=1)
fib=np.asarray(f.filter(ImageFilter.GaussianBlur(0.5))).astype(float)
b=mean[None,None,:]+n[...,None]*0.45 - fib[...,None]*0.22
yy,xx=np.mgrid[0:H,0:W]
light=1.05-0.45*(((xx-W*0.42)/W)**2+((yy-H*0.40)/H)**2)
b=b*light[...,None]
bgI=Image.fromarray(b.clip(0,255).astype('uint8')); bgI.save('build/kraft_bg.png')
st=lab.crop((60,112,1192,1182))
mask=Image.new('L',st.size,0);ImageDraw.Draw(mask).rounded_rectangle([4,4,st.size[0]-4,st.size[1]-4],radius=22,fill=255)
st=st.resize((900,int(st.size[1]*900/st.size[0])),Image.LANCZOS); mask=mask.resize(st.size,Image.LANCZOS)
st.save('build/sticker.png'); mask.save('build/sticker_mask.png')
x=(W-900)//2; y=int(H*0.40-st.size[1]/2)
sh=Image.new('L',(W,H),0);ImageDraw.Draw(sh).rounded_rectangle([x+3,y+8,x+903,y+st.size[1]+10],radius=24,fill=90)
sh=sh.filter(ImageFilter.GaussianBlur(9))
out=Image.composite(Image.new('RGB',(W,H),(60,40,22)),bgI,sh); out.paste(st,(x,y),mask)
out.save('build/label_hero.png')

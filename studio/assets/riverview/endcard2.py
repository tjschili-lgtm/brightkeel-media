import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H=1080,1920
LORA='/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf'
DM='/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf'
def font(p,s,wght=None):
    f=ImageFont.truetype(p,s)
    if wght:
        try: f.set_variation_by_axes([14,wght])
        except Exception: pass
    return f
def make(out, headline, cta, small):
    bg=Image.open('build/kraft_bg.png').convert('RGB')
    st=Image.open('build/sticker.png'); m=Image.open('build/sticker_mask.png')
    s=0.70; st2=st.resize((int(st.width*s),int(st.height*s)),Image.LANCZOS); m2=m.resize(st2.size,Image.LANCZOS)
    x=(W-st2.width)//2; y=500
    sh=Image.new('L',(W,H),0);ImageDraw.Draw(sh).rounded_rectangle([x+3,y+8,x+st2.width+3,y+st2.height+10],radius=16,fill=95);sh=sh.filter(ImageFilter.GaussianBlur(9))
    o=Image.composite(Image.new('RGB',(W,H),(60,40,22)),bg,sh); o.paste(st2,(x,y),m2)
    d=ImageDraw.Draw(o); ink=(40,28,18)
    y0=y+st2.height+80
    sz=60; f1=font(LORA,sz)
    while d.textlength(headline,font=f1)>900: sz-=2; f1=font(LORA,sz)
    def c(t,f,yy,fill=ink):
        w=d.textlength(t,font=f); d.text(((W-w)/2,yy),t,font=f,fill=fill)
    c(headline,f1,y0)
    # CTA pill
    f2=font(DM,40,700); tw=d.textlength(cta,font=f2); px,py=44,22
    bx0=(W-tw)/2-px; by0=y0+120
    d.rounded_rectangle([bx0,by0,bx0+tw+2*px,by0+40+2*py+8],radius=46,fill=(40,28,18))
    d.text(((W-tw)/2,by0+py),cta,font=f2,fill=(245,236,220))
    f3=font(DM,32,400); c(small,f3,by0+150,(70,50,34))
    o.save(out)
if __name__=='__main__': make(*sys.argv[1:5])

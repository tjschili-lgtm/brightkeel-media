import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H=1080,1920
def make(out, line1, line2, line3):
    bg=Image.open('build/kraft_bg.png').convert('RGB')
    st=Image.open('build/sticker.png'); m=Image.open('build/sticker_mask.png')
    s=0.62; st2=st.resize((int(st.width*s),int(st.height*s)),Image.LANCZOS); m2=m.resize(st2.size,Image.LANCZOS)
    x=(W-st2.width)//2; y=430
    sh=Image.new('L',(W,H),0);ImageDraw.Draw(sh).rounded_rectangle([x+3,y+7,x+st2.width+3,y+st2.height+9],radius=16,fill=90);sh=sh.filter(ImageFilter.GaussianBlur(8))
    o=Image.composite(Image.new('RGB',(W,H),(60,40,22)),bg,sh); o.paste(st2,(x,y),m2)
    d=ImageDraw.Draw(o); ink=(43,30,20)
    f1=ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf',56)
    f2=ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf',36)
    f3=ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf',30)
    def c(t,f,yy,fill=ink):
        w=d.textlength(t,font=f); d.text(((W-w)/2,yy),t,font=f,fill=fill)
    sz=56
    while d.textlength(line1,font=f1)>880:
        sz-=2; f1=ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf',sz)
    c(line1,f1,1040); d.line([(W/2-60,1150),(W/2+60,1150)],fill=(120,85,55),width=2)
    c(line2,f2,1190); c(line3,f3,1260,(80,58,40))
    o.save(out)
if __name__=='__main__':
    make(*sys.argv[1:5])

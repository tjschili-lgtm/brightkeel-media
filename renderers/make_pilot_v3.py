import subprocess, sys, math
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, K = 1080, 1920, 30, 2
DUR = 32.4
AU = [0, 4.6, 10.3, 18.2, 27.1, 32.4]   # narration anchors (s)
DT = [0, 4.5, 12.0, 24.0, 33.0, 38.0]   # matching animation times (s)
def warp(u):
    for i in range(len(AU) - 1):
        if u <= AU[i + 1]:
            return DT[i] + (u - AU[i]) / (AU[i + 1] - AU[i]) * (DT[i + 1] - DT[i])
    return DT[-1]
OUT = sys.argv[1]
import os
FONT = os.environ.get("BK_FONT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "Poppins-Bold.ttf"))
_fonts = {}
def font(sz):
    if sz not in _fonts:
        _fonts[sz] = ImageFont.truetype(FONT, int(sz * K))
    return _fonts[sz]

BG = (13, 17, 31); WHITE = (244, 247, 252); GREY = (120, 132, 160)
ROPE = (255, 205, 80); CYAN = (70, 215, 255); ORANGE = (255, 130, 70)
STEEL = (92, 104, 132); DARK = (28, 35, 58)

def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)

class C:
    def __init__(self):
        self.im = Image.new("RGB", (W * K, H * K), BG)
        self.d = ImageDraw.Draw(self.im)
    def line(self, a, b, col, w=8):
        self.d.line([a[0]*K, a[1]*K, b[0]*K, b[1]*K], fill=col, width=int(w*K))
        for p in (a, b):
            r = w * K / 2
            self.d.ellipse([p[0]*K-r, p[1]*K-r, p[0]*K+r, p[1]*K+r], fill=col)
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, r=0, w=4):
        box = [x0*K, y0*K, x1*K, y1*K]
        if r:
            self.d.rounded_rectangle(box, radius=r*K, fill=fill, outline=outline, width=int(w*K))
        else:
            self.d.rectangle(box, fill=fill, outline=outline, width=int(w*K))
    def circle(self, cx, cy, r, fill=None, outline=None, w=4):
        self.d.ellipse([(cx-r)*K, (cy-r)*K, (cx+r)*K, (cy+r)*K], fill=fill, outline=outline, width=int(w*K))
    def arc(self, box, a0, a1, col, w=8):
        self.d.arc([box[0]*K, box[1]*K, box[2]*K, box[3]*K], a0, a1, fill=col, width=int(w*K))
    def text(self, xy, s, sz, col=WHITE, anchor="la"):
        self.d.text((xy[0]*K, xy[1]*K), s, font=font(sz), fill=col, anchor=anchor)
    def out(self):
        return self.im.resize((W, H), Image.LANCZOS)

def title(c, big, small=None):
    c.text((W/2, 80), big, 66, WHITE, "ma")
    if small:
        c.text((W/2, 170), small, 36, GREY, "ma")

def readouts(c, seg, effort, hand, lift, y=1330):
    c.rect(90, y, 990, y+190, fill=DARK, r=24)
    c.text((130, y+22), f"Supporting rope segments: {seg}", 40, WHITE)
    c.text((130, y+82), f"Effort: {int(effort*9.81+0.5)} N", 44, CYAN)
    c.text((130, y+138), f"Hand moves {hand:.1f} m  |  Load rises {lift:.1f} m", 34, GREY)
    c.text((960, y+90), "", 30, GREY)

def load_box(c, cx, top, w=220, h=140):
    c.rect(cx-w/2, top, cx+w/2, top+h, fill=(255, 112, 60), r=18)
    c.text((cx, top+h/2), "100 kg", 52, (30, 18, 12), "mm")

def hand(c, x, y, down=True, label="EFFORT"):
    c.circle(x, y, 30, fill=CYAN)
    ya = y + (40 if down else -40)
    yb = y + (110 if down else -110)
    c.line((x, ya), (x, yb), CYAN, 10)
    d = 1 if down else -1
    c.line((x-22, yb-22*d), (x, yb), CYAN, 10)
    c.line((x+22, yb-22*d), (x, yb), CYAN, 10)

def scene_hook(c, s):
    c.text((W/2, 430), "Can you lift", 84, WHITE, "ma")
    c.text((W/2, 540), "100 kg", 150, ORANGE, "ma")
    c.text((W/2, 720), "with one hand?", 84, WHITE, "ma")
    p = 1 + 0.03 * math.sin(s * 5)
    w = 300 * p
    c.rect(W/2-w/2, 960, W/2+w/2, 960+190*p, fill=(255, 112, 60), r=24)
    c.text((W/2, 960+95*p), "100 kg", 80, (30, 18, 12), "mm")
    c.text((W/2, 1280), "Hidden Mechanics: pulleys", 44, CYAN, "ma")

def scene_a(c, s):
    f = ease((s - 1.0) / 5.0)
    title(c, "Fixed pulley", "changes direction, not effort")
    c.rect(300, 250, 780, 285, fill=STEEL, r=6)
    c.line((540, 285), (540, 420), STEEL, 10)
    top = 1000 - 80 * f
    hy = 1000 + 80 * f
    c.line((450, 420), (450, top), ROPE, 8)
    c.line((630, 420), (630, hy), ROPE, 8)
    c.circle(540, 420, 90, fill=DARK, outline=WHITE, w=6)
    c.circle(540, 420, 12, fill=WHITE)
    c.arc((450, 330, 630, 510), 180, 360, ROPE, 8)
    load_box(c, 450, top)
    hand(c, 630, hy, down=True)
    readouts(c, 1, 100, 1.0 * f, 1.0 * f)

def scene_b(c, s):
    f = ease((s - 1.0) / 8.0)
    title(c, "Moving pulley", "the rope splits the weight")
    c.rect(300, 250, 780, 285, fill=STEEL, r=6)
    c.line((480, 285), (480, 300), STEEL, 10)
    py = 900 - 80 * f
    hy = 700 - 160 * f
    c.line((480, 300), (480, py), CYAN, 9)
    c.line((600, py), (600, hy), CYAN, 9)
    c.circle(540, py, 60, fill=DARK, outline=WHITE, w=6)
    c.circle(540, py, 10, fill=WHITE)
    c.arc((480, py-60, 600, py+60), 0, 180, CYAN, 9)
    c.line((540, py+60), (540, py+150), STEEL, 10)
    load_box(c, 540, py+150)
    hand(c, 600, hy, down=False)
    readouts(c, 2, 50, 2.0 * f, 1.0 * f)

def scene_c(c, s):
    f = ease((s - 1.0) / 6.0)
    title(c, "Block and tackle", "more segments, less effort")
    c.rect(400, 250, 740, 285, fill=STEEL, r=6)
    c.rect(420, 285, 720, 400, fill=STEEL, r=10)
    py = 960 - 80 * f
    hy = 700 + 320 * f
    xs = [450, 510, 570, 630]
    for x in xs:
        c.line((x, 420), (x, py), CYAN, 8)
    c.line((690, 420), (690, hy), ROPE, 8)
    c.line((450, 400), (450, 420), CYAN, 8)
    c.arc((510, 390, 570, 450), 180, 360, CYAN, 8)
    c.arc((630, 390, 690, 450), 180, 360, ROPE, 8)
    c.rect(430, py-10, 650, py+44, fill=STEEL, r=12)
    c.arc((450, py-30, 510, py+30), 0, 180, CYAN, 8)
    c.arc((570, py-30, 630, py+30), 0, 180, CYAN, 8)
    for i, x in enumerate(xs):
        my = (420 + py) / 2
        c.circle(x, my, 17, fill=BG, outline=CYAN, w=3)
        c.text((x, my), str(i + 1), 24, CYAN, "mm")
    c.line((540, py+44), (540, py+120), STEEL, 10)
    load_box(c, 540, py+120, 200, 140)
    hand(c, 690, hy, down=True)
    readouts(c, 4, 25, 4.0 * f, 1.0 * f)

def scene_out(c, s):
    title(c, "Work in = work out", "ideal, frictionless pulleys")
    rows = [("1 segment", "981 N x 1 m"), ("2 segments", "491 N x 2 m"), ("4 segments", "245 N x 4 m")]
    y = 420
    for i, (a, b) in enumerate(rows):
        a_on = ease((s - 0.4 - i * 0.6) / 0.5)
        if a_on > 0:
            col = tuple(int(BG[k] + (WHITE[k] - BG[k]) * a_on) for k in range(3))
            c.rect(100, y, 980, y+150, fill=DARK, r=24)
            c.text((140, y+75), a, 42, GREY, "lm")
            c.text((940, y+75), b, 52, col, "rm")
        y += 190
    on = ease((s - 2.4) / 0.6)
    if on > 0:
        col = tuple(int(BG[k] + (CYAN[k] - BG[k]) * on) for k in range(3))
        c.text((W/2, 1060), "= 981 J of work", 64, col, "ma")
    on2 = ease((s - 3.2) / 0.6)
    if on2 > 0:
        col = tuple(int(BG[k] + (ORANGE[k] - BG[k]) * on2) for k in range(3))
        c.text((W/2, 1230), "Pulleys trade distance", 52, col, "ma")
        c.text((W/2, 1300), "for force.", 52, col, "ma")

CAPS = [
    (0.1, 2.5, "Can you lift 100 kilos with one hand?"),
    (2.9, 4.3, "Pulleys say yes."),
    (4.6, 6.9, "A fixed pulley only changes direction."),
    (7.2, 9.95, "Pull down 1 meter, the load rises 1 meter."),
    (10.3, 13.4, "Hang the load from a moving pulley and the rope splits the weight:"),
    (13.8, 15.5, "two segments, half the effort."),
    (15.7, 17.9, "But your hand travels twice as far."),
    (18.2, 21.4, "Add more pulleys: four supporting segments"),
    (21.5, 23.75, "means one quarter of the effort,"),
    (23.8, 26.95, "and four meters of rope per meter lifted."),
    (27.1, 29.2, "In an ideal frictionless system,"),
    (29.3, 30.8, "input work equals output work."),
    (30.9, 32.4, "Pulleys trade distance for force."),
]

def wrap(c, s, sz, maxw):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if c.d.textlength(t, font=font(sz)) / K <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w_
    lines.append(cur)
    return lines

def caption(c, s):
    for a, b, t in CAPS:
        if a <= s < b:
            lines = wrap(c, t, 58, 900)
            h = len(lines) * 78 + 40
            y0 = 1600
            c.rect(70, y0, 1010, y0+h, fill=(0, 0, 0), r=28)
            for i, ln in enumerate(lines):
                c.text((W/2, y0 + 20 + i * 78), ln, 58, WHITE, "ma")
            return

def frame(u):
    t = warp(u)
    c = C()
    if t < 4.5:
        scene_hook(c, t)
    elif t < 12.0:
        scene_a(c, t - 4.5)
    elif t < 24.0:
        scene_b(c, t - 12.0)
    elif t < 33.0:
        scene_c(c, t - 24.0)
    else:
        scene_out(c, t - 33.0)
    caption(c, u)
    c.text((W/2, 1865), "Ideal pulleys, no friction. Original synthetic illustration.", 28, GREY, "ma")
    return c.out()

def main():
    n = int(DUR * FPS)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-t", str(DUR), "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", OUT]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
        if i % 150 == 0:
            print("frame", i, "of", n, flush=True)
    p.stdin.close()
    p.wait()
    print("DONE", p.returncode, flush=True)

if __name__ == "__main__":
    main()

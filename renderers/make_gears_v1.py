"""Hidden Mechanics - gears v1. Original procedural renderer (Pillow -> FFmpeg).
External spur gears, 12 and 36 teeth, equal module, 20 deg pressure angle involute teeth.
Pitch radii 1:3, centre distance = sum of pitch radii. theta_large = -theta_small/3 (+ meshing phase).
Timing: sentence/caption times come from CAPS + char-proportional estimate, or from a timings.json
next to this file's job (env GEARS_TIMINGS) holding [[start,end], ...] per caption chunk once real audio exists.
usage: python make_gears_v1.py out.mp4 | python make_gears_v1.py --selftest
"""
import math, os, subprocess, sys, json
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, K = 1080, 1920, 30, 2
M = 20.0                       # module (px per tooth of pitch diameter)
N1, N2 = 12, 36
R1, R2 = M * N1 / 2, M * N2 / 2
CD = R1 + R2
PA = math.radians(20)
CX = 540
CY1 = 600
CY2 = CY1 + CD
FONT = os.environ.get("BK_FONT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "Poppins-Bold.ttf"))
_f = {}
def font(sz):
    if sz not in _f:
        _f[sz] = ImageFont.truetype(FONT, int(sz * K))
    return _f[sz]

BG = (11, 15, 28); WHITE = (244, 247, 252); GREY = (128, 140, 170)
ORANGE = (255, 140, 66); CYAN = (70, 215, 255); GREEN = (120, 230, 150)
STEEL1 = (84, 98, 132); STEEL2 = (62, 74, 104); DARK = (26, 33, 56); GOLD = (255, 205, 80)

# ---------- narration chunks (concatenate to narration_text) ----------
CAPS = [
    (0, "These two gears are turning together,"),
    (0, "but watch the marks on their rims."),
    (1, "The small gear has twelve teeth."),
    (2, "The large gear has thirty-six."),
    (3, "Every tooth that passes the contact point"),
    (3, "must meet a tooth on the other gear."),
    (4, "So when the small gear makes three complete turns,"),
    (4, "the large gear makes just one,"),
    (4, "in the opposite direction."),
    (5, "Now imagine the small gear driving the large one."),
    (6, "In an ideal system, the output turns at one third the speed"),
    (6, "but delivers three times the torque."),
    (7, "That is not free energy:"),
    (7, "torque times angular speed stays the same."),
    (8, "Real gears lose some power to friction."),
    (9, "Change which gear drives, and the trade reverses."),
    (10, "More speed, less torque."),
    (11, "The same pair of gears,"),
    (11, "two very different jobs."),
]
CHARS_PER_SEC = 19.5     # observed Flash calibration: 224 chars / 11.47 s
SENT_GAP = 0.28

def build_times():
    tp = os.environ.get("GEARS_TIMINGS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jobs", "hm-gears-v1", "timings.json")
    if tp and os.path.exists(tp):
        return [tuple(x) for x in json.load(open(tp))]
    t, out, prev = 0.0, [], None
    for sid, txt in CAPS:
        if prev is not None and sid != prev:
            t += SENT_GAP
        d = (len(txt) + 1) / CHARS_PER_SEC
        out.append((t, t + d)); t += d; prev = sid
    return out
TIMES = build_times()
DUR = TIMES[-1][1] + 1.2
def sent_start(sid):
    for (s, _), (i, _) in zip(TIMES, CAPS):
        if i == sid:
            return s
def chunk_start(idx): return TIMES[idx][0]
T_SMALL_DRIVE = sent_start(5)
T_FRICTION = sent_start(8)
T_REVERSE = sent_start(9)
T_END = sent_start(11)
T_THREE = TIMES[6][1]              # end of "...makes three complete turns,"
OMEGA = 1080.0 / T_THREE           # deg/s of small gear so 3 turns land with the narration

def theta1(t):                     # degrees, clockwise positive on screen
    return OMEGA * t

# ---------- gear geometry ----------
def inv(a): return math.tan(a) - a

def tooth_poly(N, add, ded, backlash):
    """polygon of ONE tooth plus its root, centred on angle 0 (list of (x,y))."""
    r = M * N / 2; rb = r * math.cos(PA)
    rt, rr = r + add, r - ded
    s = math.pi * M / 2 - backlash                 # arc thickness at pitch circle
    psi_p = s / (2 * r)
    def psi(rad):
        a = math.acos(min(1.0, rb / rad))
        return psi_p + inv(PA) - inv(a)
    radii = []
    start = max(rb, rr)
    n = 9
    for i in range(n + 1):
        radii.append(start + (rt - start) * i / n)
    left = [(rad, -psi(rad)) for rad in radii]
    right = [(rad, psi(rad)) for rad in reversed(radii)]
    pts = []
    if rr < rb:                                     # radial segment below base circle
        pts.append((rr, -psi(rb)))
    pts += left
    for k in range(1, 5):                           # tip land
        a = -psi(rt) + 2 * psi(rt) * k / 5
        pts.append((rt, a))
    pts += right
    if rr < rb:
        pts.append((rr, psi(rb)))
    return pts

def gear_polys(N, add, ded, backlash):
    base = tooth_poly(N, add, ded, backlash)
    r = M * N / 2; rr = r - ded
    teeth = []
    for k in range(N):
        a0 = 2 * math.pi * k / N
        teeth.append([(rad, a + a0) for rad, a in base])
    # body: root circle polygon with teeth stitched around
    body = []
    for k in range(N):
        t = teeth[k]
        body += t
        a_next = 2 * math.pi * (k + 1) / N
        a_end = t[-1][1]; a_nstart = teeth[(k + 1) % N][0][1] + (2 * math.pi if k == N - 1 else 0)
        for j in range(1, 3):
            body.append((rr, a_end + (a_nstart - a_end) * j / 3))
    return teeth, body

ADD1, DED1 = 1.0 * M, 1.25 * M
ADD2, DED2 = 0.75 * M, 1.25 * M        # slightly short gear tip: avoids interference with the 12T root region
BL = 0.04 * M
TEETH1, BODY1 = gear_polys(N1, ADD1, DED1, BL)
TEETH2, BODY2 = gear_polys(N2, ADD2, DED2, BL)

def to_xy(poly, cx, cy, rot_deg, scale=K):
    rot = math.radians(rot_deg)
    return [((cx + rad * math.cos(a + rot)) * scale, (cy + rad * math.sin(a + rot)) * scale) for rad, a in poly]

# screen-space orientation: pinion tooth centres at 90deg (toward gear, y down) + theta1 ; gear tooth centres
# at 270deg + half pitch + theta2 with theta2 = -theta1 * N1/N2  -> teeth mesh, no slip at pitch circles.
def rot1(t): return 90.0 + theta1(t)
def rot2(t): return 270.0 + 180.0 / N2 - theta1(t) * N1 / N2

class C:
    def __init__(self):
        self.im = Image.new("RGB", (W * K, H * K), BG)
        self.d = ImageDraw.Draw(self.im)
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, r=0, w=4):
        b = [x0*K, y0*K, x1*K, y1*K]
        self.d.rounded_rectangle(b, radius=r*K, fill=fill, outline=outline, width=int(w*K)) if r else self.d.rectangle(b, fill=fill, outline=outline, width=int(w*K))
    def circle(self, cx, cy, r, fill=None, outline=None, w=4):
        self.d.ellipse([(cx-r)*K, (cy-r)*K, (cx+r)*K, (cy+r)*K], fill=fill, outline=outline, width=int(w*K))
    def line(self, a, b, col, w=6):
        self.d.line([a[0]*K, a[1]*K, b[0]*K, b[1]*K], fill=col, width=int(w*K))
    def text(self, xy, s, sz, col=WHITE, anchor="la"):
        self.d.text((xy[0]*K, xy[1]*K), s, font=font(sz), fill=col, anchor=anchor)
    def out(self): return self.im.resize((W, H), Image.LANCZOS)

def arc_arrow(c, cx, cy, r, a0, a1, col, w, cw=True):
    """curved arrow on circle radius r from a0 to a1 (deg, screen); arrowhead at a1."""
    steps = 30
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]
    for p, q in zip(pts, pts[1:]):
        c.line(p, q, col, w)
    ang = math.radians(a1); d = 1 if a1 > a0 else -1
    tx, ty = -math.sin(ang) * d, math.cos(ang) * d      # tangent
    nx, ny = math.cos(ang), math.sin(ang)
    px, py = pts[-1]; L = 14 + w * 1.6
    tip = (px + tx * L, py + ty * L)
    c.d.polygon([(tip[0]*K, tip[1]*K), ((px + nx*L*0.7)*K, (py + ny*L*0.7)*K), ((px - nx*L*0.7)*K, (py - ny*L*0.7)*K)], fill=col)

def draw_gear(c, teeth, body, N, cx, cy, rot, fill, mark_col, hub_r, glow=None):
    if glow:
        c.circle(cx, cy, M * N / 2 + 38, outline=glow, w=5)
    c.d.polygon(to_xy(body, cx, cy, rot), fill=fill, outline=(150, 166, 204))
    c.circle(cx, cy, M * N / 2 - 3.2 * M, fill=DARK)               # lightening ring
    c.circle(cx, cy, M * N / 2 - 3.2 * M, outline=(150, 166, 204), w=3)
    # spokes
    spokes = 3 if N == N1 else 6
    inner = hub_r; outer = M * N / 2 - 3.2 * M
    if N == N2:
        for s in range(spokes):
            a = math.radians(rot + s * 360 / spokes)
            c.line((cx + inner * math.cos(a), cy + inner * math.sin(a)), (cx + outer * math.cos(a), cy + outer * math.sin(a)), (150, 166, 204), 10)
    c.circle(cx, cy, hub_r, fill=fill, outline=(150, 166, 204), w=4)
    c.circle(cx, cy, hub_r * 0.28, fill=BG)
    # marked tooth + rim mark dot
    c.d.polygon(to_xy(teeth[0], cx, cy, rot), fill=mark_col)
    rr = M * N / 2 - 1.9 * M
    a = math.radians(rot)
    c.circle(cx + rr * math.cos(a), cy + rr * math.sin(a), 0.62 * M, fill=mark_col, outline=WHITE, w=3)
    # secondary reference ticks every quarter of the rim
    for q in (1, 2, 3):
        aq = math.radians(rot + 90 * q)
        c.circle(cx + rr * math.cos(aq), cy + rr * math.sin(aq), 0.25 * M, fill=WHITE)

def pitch_circles(c):
    for cy, r in ((CY1, R1), (CY2, R2)):
        n = 90
        for i in range(n):
            if i % 2 == 0:
                a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
                c.d.line([(CX + r*math.cos(a0))*K, (cy + r*math.sin(a0))*K, (CX + r*math.cos(a1))*K, (cy + r*math.sin(a1))*K], fill=GOLD, width=int(2*K))

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def mix(a, b, f): return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
def fade(col, t, t0, d=0.5): return mix(BG, col, ease((t - t0) / d))

def wrap(c, s, sz, maxw):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if c.d.textlength(t, font=font(sz)) / K <= maxw: cur = t
        else: lines.append(cur); cur = w_
    lines.append(cur); return lines

def caption(c, t):
    for (a, b), (_, txt) in zip(TIMES, CAPS):
        if a - 0.02 <= t < b + 0.12:
            lines = wrap(c, txt, 54, 900)
            h = len(lines) * 72 + 36; y0 = 1650
            c.rect(70, y0, 1010, y0 + h, fill=(0, 0, 0), r=26)
            for i, ln in enumerate(lines):
                c.text((W/2, y0 + 16 + i * 72), ln, 54, WHITE, "ma")
            return

def phase(t):
    if t < T_SMALL_DRIVE: return "ratio"
    if t < T_FRICTION: return "small_drives"
    if t < T_REVERSE: return "friction"
    if t < T_END: return "large_drives"
    return "end"

def frame(t):
    c = C()
    th1 = theta1(t); turns1 = th1 / 360.0; turns2 = turns1 * N1 / N2
    ph = phase(t)
    # title zone
    titles = {"ratio": ("12 teeth : 36 teeth", "every tooth meets a tooth"),
              "small_drives": ("Small gear drives", "slower output, more torque"),
              "friction": ("Real gears", "friction wastes some power"),
              "large_drives": ("Large gear drives", "faster output, less torque"),
              "end": ("Same gears, two jobs", "")}
    big, small = titles[ph]
    c.text((W/2, 58), big, 62, WHITE, "ma")
    if small: c.text((W/2, 138), small, 34, GREY, "ma")
    # hook badge in first 2.4 s
    if t < 2.4:
        f = ease(t / 0.3) * (1 - ease((t - 2.0) / 0.4))
        c.rect(120, 215, 960, 345, fill=mix(BG, DARK, f), outline=mix(BG, CYAN, f), r=30, w=5)
        c.text((W/2, 280), "3 turns  :  1 turn", 76, mix(BG, WHITE, f), "mm")
    # gears
    glow1 = ORANGE if ph in ("small_drives",) else None
    glow2 = CYAN if ph in ("large_drives",) else None
    draw_gear(c, TEETH2, BODY2, N2, CX, CY2, rot2(t), STEEL2, CYAN, 62, glow2)
    draw_gear(c, TEETH1, BODY1, N1, CX, CY1, rot1(t), STEEL1, ORANGE, 38, glow1)
    pitch_circles(c)
    # contact point marker
    cp = CY1 + R1
    c.circle(CX, cp, 11, fill=GOLD, outline=WHITE, w=3)
    if t >= sent_start(3) and t < T_SMALL_DRIVE:
        a = ease((t - sent_start(3)) / 0.4)
        c.text((CX + 175, cp), "contact point", 30, mix(BG, GOLD, a), "lm")
        c.line((CX + 160, cp), (CX + 24, cp), mix(BG, GOLD, a), 4)
    # tooth count labels
    if t >= sent_start(1):
        c.text((CX - 175, CY1 - 150), "12 teeth", 36, mix(BG, ORANGE, ease((t - sent_start(1)) / 0.4)), "rm")
    if t >= sent_start(2):
        c.text((1050, 770), "36 teeth", 36, mix(BG, CYAN, ease((t - sent_start(2)) / 0.4)), "rm")
    # torque / speed arrows
    def arrows(driver):
        if driver == 1:
            arc_arrow(c, CX, CY1, R1 + 62, 205, 335, ORANGE, 7)
            arc_arrow(c, CX, CY2, R2 + 28, 155, 25, CYAN, 20, False)
        else:
            arc_arrow(c, CX, CY2, R2 + 28, 155, 25, CYAN, 7, False)
            arc_arrow(c, CX, CY1, R1 + 62, 205, 335, ORANGE, 3)
    if ph == "small_drives":
        arrows(1)
        c.rect(30, 205, 330, 400, fill=DARK, r=22)
        c.text((50, 222), "INPUT (small)", 28, ORANGE)
        c.text((50, 266), "speed: 1x", 38, WHITE); c.text((50, 316), "torque: 1x", 38, WHITE)
        c.rect(750, 205, 1050, 400, fill=DARK, r=22)
        c.text((770, 222), "OUTPUT (large)", 28, CYAN)
        c.text((770, 266), "speed: 1/3", 38, WHITE); c.text((770, 316), "torque: 3x", 38, WHITE)
    elif ph == "friction":
        arrows(1)
        c.rect(150, 215, 930, 395, fill=DARK, r=24)
        c.text((W/2, 262), "Real gears: friction turns", 40, WHITE, "ma")
        c.text((W/2, 316), "some power into heat", 40, ORANGE, "ma")
    elif ph == "large_drives":
        arrows(2)
        c.rect(30, 205, 330, 400, fill=DARK, r=22)
        c.text((50, 222), "OUTPUT (small)", 28, ORANGE)
        c.text((50, 266), "speed: 3x", 38, WHITE); c.text((50, 316), "torque: 1/3", 38, WHITE)
        c.rect(750, 205, 1050, 400, fill=DARK, r=22)
        c.text((770, 222), "INPUT (large)", 28, CYAN)
        c.text((770, 266), "speed: 1x", 38, WHITE); c.text((770, 316), "torque: 1x", 38, WHITE)
    elif ph == "end":
        c.rect(70, 215, 1010, 400, fill=DARK, r=24)
        c.text((W/2, 244), "Small drives: slower, stronger", 40, ORANGE, "ma")
        c.text((W/2, 316), "Large drives: faster, weaker", 40, CYAN, "ma")
    # bottom data panel
    c.rect(60, 1500, 1020, 1620, fill=DARK, r=26)
    if ph in ("ratio",):
        c.text((330, 1530), "Small gear turns", 30, GREY, "ma"); c.text((330, 1566), f"{turns1:4.2f}", 52, ORANGE, "ma")
        c.text((750, 1530), "Large gear turns", 30, GREY, "ma"); c.text((750, 1566), f"{turns2:4.2f}", 52, CYAN, "ma")
        c.text((W/2, 1580), "", 30)
    elif ph == "small_drives":
        a = ease((t - sent_start(7)) / 0.5)
        c.text((W/2, 1520), "Power = torque x speed", 36, WHITE, "ma")
        c.text((W/2, 1566), "3 x 1/3  =  1 x 1  (same)" if t >= sent_start(7) else "output: 1/3 speed, 3x torque", 42, mix(DARK, GREEN if t >= sent_start(7) else CYAN, 1.0), "ma")
    elif ph == "friction":
        c.text((W/2, 1520), "Ideal: power in = power out", 36, WHITE, "ma")
        c.text((W/2, 1566), "Real: power out < power in", 42, ORANGE, "ma")
    elif ph == "large_drives":
        c.text((W/2, 1520), "Power = torque x speed", 36, WHITE, "ma")
        c.text((W/2, 1566), "1/3 x 3  =  1 x 1  (same)", 42, GREEN, "ma")
    else:
        c.text((W/2, 1535), "Torque x speed stays the same", 40, WHITE, "ma")
        c.text((W/2, 1580), "", 30)
    caption(c, t)
    c.text((W/2, 1872), "Ideal 12:36 spur gears, no friction. Original synthetic illustration.", 26, GREY, "ma")
    return c.out()

def main(out):
    n = int(DUR * FPS)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-t", f"{DUR:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
        if i % 150 == 0: print("frame", i, "of", n, flush=True)
    p.stdin.close(); p.wait(); print("DONE", p.returncode, flush=True)
    if p.returncode: sys.exit(p.returncode)

def selftest():
    """geometry QA: tooth overlap between the two gears over many phases + angle relation."""
    import numpy as np
    S = 2
    def mask(body, cx, cy, rot):
        im = Image.new("L", (W * S, 1400 * S), 0)
        ImageDraw.Draw(im).polygon([(x * S / K, (y) * S / K) for x, y in to_xy(body, cx, cy, rot)], fill=255)
        return np.array(im) > 0
    worst, tot = 0, 0
    for i in range(0, 241):
        th = i * (360.0 / N1) / 40.0            # 6 pinion teeth, 40 steps each
        r1 = 90 + th; r2 = 270 + 180.0 / N2 - th * N1 / N2
        a = mask(BODY1, CX, CY1, r1); b = mask(BODY2, CX, CY2, r2)
        ov = int((a & b).sum()); worst = max(worst, ov); tot += int(a.sum())
    print(f"max overlap px over 241 phases: {worst} (small gear area ~{tot//241} px at {S}x)")
    print(f"pitch radii {R1}:{R2} = 1:{R2/R1:.1f}; centre distance {CD} = R1+R2")
    for t in (0.0, T_THREE, T_THREE * 2):
        th = theta1(t); print(f"t={t:.2f}s small={th:.1f} deg large={-th*N1/N2:.1f} deg  turns {th/360:.2f}:{th/360*N1/N2:.2f}")
    sys.exit(0 if worst <= 40 else 1)

if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest()
    else: main(sys.argv[1])

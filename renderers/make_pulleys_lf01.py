"""Hidden Mechanics - LF01 pulleys (silent development preview). Original procedural renderer (Pillow -> FFmpeg).
Ideal block-and-tackle model: massless rope and sheaves, no friction, vertical strands, constant slow speed.
Load 100 kg, g = 9.81 m/s^2 -> weight 981 N.  Effort F = weight / N (N = rope strands supporting the moving assembly).
Rope pulled = N * lift, work in = F * (N * lift) = weight * lift = 981 J for a 1 m lift, for every N.
Timeline (s): 0-20 hook | 20-70 fixed pulley N=1 | 70-135 moving pulley N=2 | 135-200 tackle N=4 |
              200-260 1 m lift comparison (rope 1/2/4 m, work 981 J each) | 260-320 friction (no numeric efficiency) |
              320-360 N=6 (163.5 N, 6 m rope) + recap.
usage: python make_pulleys_lf01.py out.mp4 | --selftest | --frame T out.png | --timing out.json
"""
import math, os, subprocess, sys, json
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, K = 1080, 1920, 20, 1.25
DUR = 360.0
MASS, G = 100.0, 9.81
WEIGHT = MASS * G            # 981 N
S = 100.0                    # screen px per metre of rope / lift
R = 46.0                     # sheave radius (px)
CXS = 540.0
Y_CEIL = 330.0               # ceiling beam y
Y_F = 430.0                  # fixed sheave centre y
YM0 = 1020.0                 # moving sheave / load attach point at lift 0
YH0 = 780.0                  # free end handle y at lift 0
FONT = os.environ.get("BK_FONT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "Poppins-Bold.ttf"))
_f = {}
def font(sz):
    if sz not in _f:
        _f[sz] = ImageFont.truetype(FONT, int(sz * K))
    return _f[sz]

# copper / deep-teal palette (deliberately unlike the gears and pilot videos)
BG = (8, 24, 28); PANEL = (16, 44, 50); WHITE = (240, 246, 244); GREY = (130, 160, 160)
ROPE = (236, 200, 144); BRONZE = (196, 128, 70); BRONZE2 = (132, 84, 44); MINT = (110, 235, 190)
CORAL = (255, 118, 100); GOLD = (255, 214, 96); SKY = (120, 196, 255); STEEL = (92, 118, 124)

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def mix(a, b, f): return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
def fade(col, t, t0, d=0.5): return mix(BG, col, ease((t - t0) / d))
def fmt(x):
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s

# ---------------- rope path model (shared by renderer and self-test) ----------------
def layout(N):
    if N == 1:
        return dict(N=1, m=0)
    m = N // 2
    xm0 = CXS - 2 * R * m + R
    xm = [xm0 + 4 * R * j for j in range(m)]
    xf = [xm0 + 4 * R * j + 2 * R for j in range(m)]
    return dict(N=N, m=m, xm=xm, xf=xf)

def ym(lift_m): return YM0 - S * lift_m
def yh(N, lift_m): return YH0 + N * S * lift_m

def prims(N, lift_m):
    """Rope as ordered primitives. ('line', (x0,y0), (x1,y1), role) or ('arc', cx, cy, r, a0, a1).
    role: 'support' (strand holding the moving assembly) or 'pull' (free end)."""
    P = []; Ym = ym(lift_m); Yh = yh(N, lift_m)
    if N == 1:
        x = CXS
        P.append(("line", (x - R, Ym), (x - R, Y_F), "support"))
        P.append(("arc", x, Y_F, R, 180, 360))
        P.append(("line", (x + R, Y_F), (x + R, Yh), "pull"))
        return P
    L = layout(N)
    P.append(("line", (L["xm"][0] - R, Y_CEIL), (L["xm"][0] - R, Ym), "support"))
    for j in range(L["m"]):
        P.append(("arc", L["xm"][j], Ym, R, 180, 0))                       # under moving sheave j
        P.append(("line", (L["xm"][j] + R, Ym), (L["xf"][j] - R, Y_F), "support"))
        P.append(("arc", L["xf"][j], Y_F, R, 180, 360))                    # over fixed sheave j
        if j < L["m"] - 1:
            P.append(("line", (L["xf"][j] + R, Y_F), (L["xm"][j + 1] - R, Ym), "support"))
        else:
            P.append(("line", (L["xf"][j] + R, Y_F), (L["xf"][j] + R, Yh), "pull"))
    return P

def prim_len(p):
    if p[0] == "line":
        return math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1])
    return abs(p[5] - p[4]) * math.pi / 180.0 * p[3]

def rope_length(N, lift_m): return sum(prim_len(p) for p in prims(N, lift_m))
def n_support(N, lift_m): return sum(1 for p in prims(N, lift_m) if p[0] == "line" and p[3] == "support")
def effort(N): return WEIGHT / N

# ---------------- canvas ----------------
class C:
    def __init__(self):
        self.im = Image.new("RGB", (int(W * K), int(H * K)), BG)
        self.d = ImageDraw.Draw(self.im)
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, r=0, w=4):
        b = [x0 * K, y0 * K, x1 * K, y1 * K]
        if r: self.d.rounded_rectangle(b, radius=r * K, fill=fill, outline=outline, width=max(1, int(w * K)))
        else: self.d.rectangle(b, fill=fill, outline=outline, width=max(1, int(w * K)))
    def circle(self, cx, cy, r, fill=None, outline=None, w=4):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=fill, outline=outline, width=max(1, int(w * K)))
    def line(self, a, b, col, w=6):
        self.d.line([a[0] * K, a[1] * K, b[0] * K, b[1] * K], fill=col, width=max(1, int(w * K)))
    def poly(self, pts, fill):
        self.d.polygon([(x * K, y * K) for x, y in pts], fill=fill)
    def text(self, xy, s, sz, col=WHITE, anchor="la"):
        self.d.text((xy[0] * K, xy[1] * K), s, font=font(sz), fill=col, anchor=anchor)
    def tw(self, s, sz): return self.d.textlength(s, font=font(sz)) / K
    def out(self): return self.im.resize((W, H), Image.LANCZOS)

def arc_pts(cx, cy, r, a0, a1, n=28):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def arrow(c, x, y0, y1, col, w=8):
    c.line((x, y0), (x, y1), col, w)
    d = 1 if y1 > y0 else -1
    c.poly([(x, y1 + d * 4), (x - 17, y1 - d * 26), (x + 17, y1 - d * 26)], col)

def wrap(c, s, sz, maxw):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if c.tw(t, sz) <= maxw: cur = t
        else: lines.append(cur); cur = w_
    lines.append(cur); return lines

def caption(c, text, y0=1708):
    lines = wrap(c, text, 40, 900)
    h = len(lines) * 54 + 26
    c.rect(60, y0, 1020, y0 + h, fill=PANEL, r=22)
    for i, ln in enumerate(lines):
        c.text((W / 2, y0 + 14 + i * 54), ln, 40, WHITE, "ma")

def header(c, big, small=""):
    c.text((W / 2, 50), big, 60, WHITE, "ma")
    if small: c.text((W / 2, 128), small, 32, GREY, "ma")

def cards(c, items, y=1530, h=150):
    n = len(items); gap = 14; w_ = (960 - gap * (n - 1)) / n; x = 60
    for lab, val, col in items:
        c.rect(x, y, x + w_, y + h, fill=PANEL, r=22)
        c.text((x + w_ / 2, y + 16), lab, 26, GREY, "ma")
        c.text((x + w_ / 2, y + 60), val, 44, col, "ma")
        x += w_ + gap

def draw_sheave(c, cx, cy, hub=BRONZE):
    c.circle(cx, cy, R + 7, fill=BRONZE2)
    c.circle(cx, cy, R - 2, fill=hub, outline=(255, 226, 180), w=3)
    c.circle(cx, cy, 14, fill=BG, outline=(255, 226, 180), w=3)

def draw_load(c, cx, ytop, w=200, h=150, label="100 kg"):
    c.rect(cx - w / 2, ytop, cx + w / 2, ytop + h, fill=(70, 86, 92), outline=(180, 200, 204), r=14, w=5)
    c.rect(cx - w / 2 + 14, ytop + 14, cx + w / 2 - 14, ytop + h - 14, fill=(52, 66, 72), r=8)
    c.text((cx, ytop + h / 2), label, 44, WHITE, "mm")

def tackle(c, N, lift_m, t, count_t0=None, show_counts=True, dim_pull=True):
    """Draw support beam, fixed/moving blocks, rope, load, handle, counting badges. Returns geometry dict."""
    Ym = ym(lift_m); Yh = yh(N, lift_m)
    L = layout(N)
    # ceiling beam
    c.rect(60, Y_CEIL - 34, 1020, Y_CEIL, fill=STEEL, outline=(150, 176, 180), w=3)
    for x in range(80, 1020, 60):
        c.line((x, Y_CEIL - 34), (x - 24, Y_CEIL - 56), (60, 86, 92), 3)
    pr = prims(N, lift_m)
    sup = [p for p in pr if p[0] == "line" and p[3] == "support"]
    # fixed block hardware
    if N == 1:
        c.line((CXS, Y_CEIL), (CXS, Y_F), BRONZE2, 14)
        draw_sheave(c, CXS, Y_F)
    else:
        x0 = L["xm"][0] - R - 14; x1 = L["xf"][-1] + R + 14
        c.rect(x0, Y_CEIL, x1, Y_F - R - 4, fill=BRONZE2, outline=(255, 226, 180), r=10, w=3)
        for xf in L["xf"]:
            c.line((xf, Y_F - R - 4), (xf, Y_F), BRONZE2, 12)
            draw_sheave(c, xf, Y_F)
    # rope under sheaves first, then strands on top for clarity
    k = 0
    for p in pr:
        col = ROPE
        if p[0] == "line":
            if p[3] == "pull" and dim_pull: col = mix(ROPE, BG, 0.15)
            if p[3] == "support":
                k += 1
                if show_counts and count_t0 is not None and t >= count_t0 + (k - 1) * 1.4:
                    f = ease((t - count_t0 - (k - 1) * 1.4) / 0.4)
                    col = mix(ROPE, MINT, f)
            c.line(p[1], p[2], col, 9)
        else:
            pts = arc_pts(p[1], p[2], p[3], p[4], p[5])
            for a, b in zip(pts, pts[1:]): c.line(a, b, ROPE, 9)
    # moving block + load
    if N == 1:
        cxl = CXS - R
        draw_load(c, cxl, Ym)
        c.circle(cxl, Ym, 9, fill=BRONZE, outline=WHITE, w=2)
        load_top = Ym; load_cx = cxl
    else:
        x0 = L["xm"][0] - R - 14; x1 = L["xm"][-1] + R + 14
        c.rect(x0, Ym - R - 4, x1, Ym + R + 22, fill=BRONZE2, outline=(255, 226, 180), r=14, w=3)
        for xm_ in L["xm"]: draw_sheave(c, xm_, Ym)
        cxm = (L["xm"][0] + L["xm"][-1]) / 2
        c.line((cxm, Ym + R + 22), (cxm, Ym + R + 62), BRONZE2, 12)
        draw_load(c, cxm, Ym + R + 62); load_top = Ym + R + 62; load_cx = cxm
    # strand counting badges
    if show_counts and count_t0 is not None:
        k = 0
        for p in sup:
            k += 1
            tk = count_t0 + (k - 1) * 1.4
            if t >= tk:
                f = ease((t - tk) / 0.35)
                x = p[1][0]; y = (max(p[1][1], p[2][1]) + min(p[1][1], p[2][1])) / 2 + 26 * ((k - 1) % 2)
                c.circle(x, y, 22, fill=mix(BG, MINT, f), outline=WHITE, w=3)
                c.text((x, y), str(k), 30, BG, "mm")
    # weight + effort arrows
    arrow(c, load_cx - 150, load_top + 40, load_top + 130, CORAL, 9)
    c.text((load_cx - 168, load_top + 85), f"{fmt(WEIGHT)} N", 34, CORAL, "rm")
    hx = (L["xf"][-1] + R) if N > 1 else CXS + R
    c.circle(hx, Yh, 14, fill=ROPE, outline=WHITE, w=3)
    arrow(c, hx, Yh + 26, Yh + 120, SKY, 9)
    c.text((hx + 26, Yh + 80), f"{fmt(effort(N))} N", 36, SKY, "lm")
    return dict(Ym=Ym, Yh=Yh, load_top=load_top, load_cx=load_cx, hx=hx)

# ---------------- scenes ----------------
SCENES = [
    ("hook", 0, 20), ("fixed", 20, 70), ("moving", 70, 135), ("tackle4", 135, 200),
    ("compare", 200, 260), ("friction", 260, 320), ("six", 320, 360)]
def scene_of(t):
    for name, a, b in SCENES:
        if a <= t < b: return name, a, b
    return SCENES[-1]

LIFT_LEN = 24.0
def lift_at(t, t_start):
    return ease((t - t_start) / LIFT_LEN)    # metres (0..1)

def tackle_scene(c, t, ts, te, N, title, sub, caps):
    rel = t - ts
    count_t0 = ts + 4.0
    lift_start = ts + 4.0 + (N + 1) * 1.4 + 3.0
    lift = lift_at(t, lift_start)
    header(c, title, sub)
    g = tackle(c, N, lift, t, count_t0=count_t0)
    pulled = N * lift
    cards(c, [("strands", str(N), MINT), ("effort", f"{fmt(effort(N))} N", SKY),
              ("rope pulled", f"{pulled:.2f} m", ROPE), ("work in (F x rope)", f"{effort(N) * pulled:.0f} J", GOLD)])
    for (tr, txt) in reversed(caps):
        if rel >= tr:
            caption(c, txt); break
    return g

CAPS_FIXED = [(0, "A fixed pulley only changes the direction of the pull."),
              (4, "Count the rope strands that hold the moving load."),
              (9, "One strand holds the 100 kg load: effort equals weight, 981 N."),
              (20, "Pull the rope down 1 m and the load rises 1 m. No force saved."),
              (40, "Ideal model: no friction, rope and pulley weigh nothing.")]
CAPS_MOVING = [(0, "Now the pulley moves with the load. The rope is anchored overhead."),
               (4, "Count again: two strands hold the moving pulley."),
               (12, "Weight is shared by two strands: 981 / 2 = 490.5 N."),
               (24, "Lift the load 1 m and you must pull 2 m of rope."),
               (52, "The top pulley only turns the pull downward. It adds no strand.")]
CAPS_T4 = [(0, "Add a second pulley to each block: a block and tackle."),
           (4, "Count strands between the blocks that hold the lower block."),
           (14, "Four strands share the weight: 981 / 4 = 245.25 N."),
           (28, "Lifting 1 m now needs 4 m of rope pulled through."),
           (56, "Less force, more rope. The rope end is not counted: it only pulls.")]

def scene_hook(c, t):
    header(c, "Lift 100 kg", "how little pull does it really take?")
    # load hanging from a single rope with hook
    c.rect(60, Y_CEIL - 34, 1020, Y_CEIL, fill=STEEL, outline=(150, 176, 180), w=3)
    drop = (1 - ease((t - 0.2) / 1.2)) * 140
    cx = 540; ytop = 760 - drop
    c.line((cx, Y_CEIL), (cx, ytop), ROPE, 9)
    draw_load(c, cx, ytop, 280, 210)
    if t > 1.4:
        a = ease((t - 1.4) / 0.5)
        arrow(c, cx + 220, ytop + 40, ytop + 170, mix(BG, CORAL, a), 12)
        c.text((cx + 245, ytop + 105), f"{fmt(WEIGHT)} N", 44, mix(BG, CORAL, a), "lm")
        c.text((W / 2, 1060), "100 kg x 9.81 m/s2 = 981 N", 40, mix(BG, WHITE, a), "ma")
    steps = [("1 strand", "981 N", 6.0), ("2 strands", "490.5 N", 8.5), ("4 strands", "245.25 N", 11.0), ("6 strands", "163.5 N", 13.5)]
    y = 1160
    for lab, val, t0 in steps:
        if t >= t0:
            a = ease((t - t0) / 0.4)
            c.rect(120, y, 960, y + 84, fill=mix(BG, PANEL, a), outline=mix(BG, MINT, a), r=20, w=3)
            c.text((170, y + 42), lab, 38, mix(BG, WHITE, a), "lm")
            c.text((920, y + 42), val, 42, mix(BG, SKY, a), "rm")
        y += 102
    if t >= 16.5:
        a = ease((t - 16.5) / 0.5)
        c.text((W / 2, 1600), "What does it cost?", 56, mix(BG, GOLD, a), "ma")
        c.text((W / 2, 1680), "Watch the rope.", 40, mix(BG, WHITE, a), "ma")

def scene_compare(c, t):
    ts = 200.0; rel = t - ts
    header(c, "Lift the load 1 m", "ideal case: effort x rope pulled")
    rows = [(1, 981.0, 1.0, ROPE), (2, 490.5, 2.0, MINT), (4, 245.25, 4.0, SKY)]
    y = 230
    SC_W = 215.0; SC_H = 0.14       # px per metre, px per newton
    for i, (N, F, d, col) in enumerate(rows):
        t0 = 3 + i * 11
        if rel < t0: y += 250; continue
        p = ease((rel - t0 - 1) / 5.0)
        c.text((70, y), f"{N} strand{'s' if N > 1 else ''}", 40, col)
        c.text((1010, y), f"effort {fmt(F)} N", 38, col, "ra")
        wpx = d * SC_W * p; hpx = F * SC_H
        c.rect(70, y + 62, 70 + d * SC_W, y + 62 + hpx, outline=mix(BG, col, 0.35), r=0, w=2)
        c.rect(70, y + 62, 70 + max(wpx, 1), y + 62 + hpx, fill=mix(BG, col, 0.8))
        lab = f"{d * p:.2f} m pulled" if p < 1 else f"{fmt(d)} m rope"
        if d * SC_W > 600: c.text((70 + max(wpx, 1) - 16, y + 62 + hpx / 2), lab, 30, BG, "rm") if wpx > 330 else None
        else: c.text((70 + d * SC_W + 20, y + 62 + hpx / 2), lab, 34, WHITE, "lm")
        if p >= 1:
            a = ease((rel - t0 - 6.2) / 0.5)
            c.text((70, y + 62 + hpx + 8), f"{fmt(F)} N x {fmt(d)} m = 981 J", 34, mix(BG, GOLD, a), "la")
        y += 250
    if rel >= 38:
        a = ease((rel - 38) / 0.6)
        c.rect(70, 1040, 1010, 1120, fill=mix(BG, PANEL, a), outline=mix(BG, GOLD, a), r=22, w=4)
        c.text((W / 2, 1080), "Same area every time: 981 J", 46, mix(BG, GOLD, a), "mm")
    cards(c, [("lift", "1 m", WHITE), ("weight x lift", "981 J", GOLD), ("rope 1 / 2 / 4", "1 / 2 / 4 m", ROPE)], y=1200, h=140)
    caps = [(0, "Same job three ways: raise the 100 kg load by exactly 1 m."),
            (3, "Each box: height is the effort, width is the rope you pull."),
            (14, "Half the force needs twice the rope."),
            (25, "A quarter of the force needs four times the rope."),
            (38, "Pulleys trade force for distance. In the ideal case the work never changes.")]
    for tr, txt in reversed(caps):
        if rel >= tr: caption(c, txt, 1560); break

def scene_friction(c, t):
    ts = 260.0; rel = t - ts
    header(c, "Real pulleys", "friction raises the effort")
    N = 4
    lift = 0.5
    g = tackle(c, N, lift, t, show_counts=False)
    # pulse contact dots at every sheave
    L = layout(N)
    pulse = 0.5 + 0.5 * math.sin(rel * 3.0)
    if rel >= 6:
        a = ease((rel - 6) / 0.5)
        for j in range(L["m"]):
            c.circle(L["xm"][j], ym(lift) + R + 2, 11, fill=mix(BG, CORAL, a * (0.55 + 0.45 * pulse)), outline=WHITE, w=2)
            c.circle(L["xf"][j], Y_F - R - 2, 11, fill=mix(BG, CORAL, a * (0.55 + 0.45 * pulse)), outline=WHITE, w=2)
    # effort gauge (qualitative: only the ideal value is a number)
    gy = 1330
    c.rect(70, gy, 1010, gy + 70, fill=PANEL, r=14)
    ideal_x = 70 + 940 * 0.30
    c.rect(70, gy, ideal_x, gy + 70, fill=mix(BG, SKY, 0.6), r=14)
    if rel >= 22:
        a = ease((rel - 22) / 1.5)
        extra = 70 + 940 * (0.30 + 0.34 * a)
        c.rect(ideal_x, gy, extra, gy + 70, fill=mix(BG, CORAL, 0.75))
        c.text((extra + 16, gy + 35), "real effort: higher", 32, CORAL, "lm") if extra < 760 else None
    c.line((ideal_x, gy - 16), (ideal_x, gy + 86), WHITE, 5)
    c.text((ideal_x, gy - 30), "ideal 245.25 N", 30, WHITE, "ms")
    c.text((70, gy + 88), "extra effort depends on the bearings, rope and sheave size", 30, GREY, "la")
    if rel >= 40:
        a = ease((rel - 40) / 0.6)
        c.rect(70, 1474, 1010, 1544, fill=mix(BG, PANEL, a), outline=mix(BG, GOLD, a), r=22, w=3)
        c.text((W / 2, 1509), "No efficiency number without a friction model", 36, mix(BG, GOLD, a), "mm")
    caps = [(0, "Real ropes bend and real axles rub. Every contact wastes a little effort."),
            (6, "More pulleys means more places to lose it."),
            (22, "The pull rises above the ideal 245.25 N."),
            (34, "How much more depends on the hardware, so no number applies to every setup."),
            (46, "A figure like efficiency needs a defined model and a measurement.")]
    for tr, txt in reversed(caps):
        if rel >= tr: caption(c, txt, 1572); break

def scene_six(c, t):
    ts = 320.0; rel = t - ts
    if rel < 24:
        N = 6
        header(c, "Six supporting strands", "same idea, bigger tackle")
        count_t0 = ts + 2.0
        lift_start = ts + 2.0 + 7 * 1.4 + 1.5
        lift = ease((t - lift_start) / 12.0)
        g = tackle(c, N, lift, t, count_t0=count_t0)
        pulled = N * lift
        cards(c, [("strands", "6", MINT), ("effort", f"{fmt(effort(6))} N", SKY),
                  ("rope pulled", f"{pulled:.2f} m", ROPE), ("work in", f"{effort(6) * pulled:.0f} J", GOLD)])
        caps = [(0, "Six strands: 981 / 6 = 163.5 N."), (11, "Lift 1 m and pull 6 m of rope."), (20, "Still 981 J of work, ideally.")]
        for tr, txt in reversed(caps):
            if rel >= tr: caption(c, txt); break
        return
    header(c, "Force down, distance up", "ideal block and tackle, 100 kg, 1 m lift")
    hdr_y = 230
    c.rect(60, hdr_y, 1020, hdr_y + 70, fill=PANEL, r=16)
    for x, s in ((130, "strands"), (400, "effort"), (680, "rope"), (910, "work")):
        c.text((x, hdr_y + 35), s, 30, GREY, "mm")
    data = [(1, ROPE), (2, MINT), (4, SKY), (6, CORAL)]
    for i, (N, col) in enumerate(data):
        t0 = 26 + i * 2.6
        y = 330 + i * 160
        if rel < t0: continue
        a = ease((rel - t0) / 0.5)
        c.rect(60, y, 1020, y + 130, fill=mix(BG, PANEL, a), outline=mix(BG, col, a), r=22, w=3)
        c.text((130, y + 65), str(N), 66, mix(BG, col, a), "mm")
        c.text((400, y + 65), f"{fmt(effort(N))} N", 46, mix(BG, WHITE, a), "mm")
        c.text((680, y + 65), f"{N} m", 46, mix(BG, WHITE, a), "mm")
        c.text((910, y + 65), "981 J", 46, mix(BG, GOLD, a), "mm")
    if rel >= 38:
        a = ease((rel - 38) / 0.6)
        c.text((W / 2, 1060), "Pulleys trade force for distance.", 52, mix(BG, WHITE, a), "ma")
        c.text((W / 2, 1140), "The work stays 981 J in the ideal case.", 46, mix(BG, GOLD, a), "ma")
        c.text((W / 2, 1260), "Real life adds friction on top.", 40, mix(BG, GREY, a), "ma")
    caption(c, "Count the strands that hold the load. That number divides the force.", 1560)

def frame(t):
    c = C()
    name, a, b = scene_of(t)
    if name == "hook": scene_hook(c, t)
    elif name == "fixed": tackle_scene(c, t, a, b, 1, "Fixed pulley", "1 strand holds the load", CAPS_FIXED)
    elif name == "moving": tackle_scene(c, t, a, b, 2, "Moving pulley", "2 strands hold the load", CAPS_MOVING)
    elif name == "tackle4": tackle_scene(c, t, a, b, 4, "Block and tackle", "4 strands hold the load", CAPS_T4)
    elif name == "compare": scene_compare(c, t)
    elif name == "friction": scene_friction(c, t)
    else: scene_six(c, t)
    c.text((W / 2, 1866), "Ideal model: no friction, massless rope and pulleys. Original synthetic illustration.", 24, GREY, "ma")
    return c.out()

def main(out):
    n = int(DUR * FPS)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-t", f"{DUR:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
        if i % 480 == 0: print("frame", i, "of", n, flush=True)
    p.stdin.close(); p.wait(); print("DONE", p.returncode, flush=True)
    if p.returncode: sys.exit(p.returncode)

def selftest():
    ok = True
    def chk(name, cond, info=""):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name, info); ok = ok and cond
    exp = {1: 981.0, 2: 490.5, 4: 245.25, 6: 163.5}
    for N, F in exp.items():
        chk(f"force N={N}", abs(effort(N) - F) < 1e-9, f"{effort(N)} N")
        rope_pulled = yh(N, 1.0) - yh(N, 0.0)
        chk(f"rope pulled N={N} for 1 m lift", abs(rope_pulled / S - N) < 1e-9, f"{rope_pulled / S} m")
        chk(f"work N={N}", abs(effort(N) * rope_pulled / S - 981.0) < 1e-9, f"{effort(N) * rope_pulled / S} J")
        chk(f"support strands counted N={N}", n_support(N, 0.3) == N, str(n_support(N, 0.3)))
        lens = [rope_length(N, x / 10.0) for x in range(0, 11)]
        chk(f"rope continuity/length constant N={N}", max(lens) - min(lens) < 1e-6, f"spread {max(lens) - min(lens):.2e} px")
        # continuity: each primitive starts where the previous one ends
        pr = prims(N, 0.37); gap = 0.0
        def ends(p):
            if p[0] == "line": return p[1], p[2]
            a = arc_pts(p[1], p[2], p[3], p[4], p[5], 1); return a[0], a[-1]
        for p0, p1 in zip(pr, pr[1:]):
            e = ends(p0)[1]; s = ends(p1)[0]; gap = max(gap, math.hypot(e[0] - s[0], e[1] - s[1]))
        chk(f"rope path continuous N={N}", gap < 1e-6, f"max gap {gap:.2e} px")
        L = layout(N) if N > 1 else None
        if L:
            chk(f"alternating anchors N={N}", len(L['xm']) == len(L['xf']) == N // 2)
    chk("handle never leaves canvas N=6", yh(6, 1.0) + 130 < 1530, f"{yh(6, 1.0)}")
    chk("scene tiling", SCENES[0][1] == 0 and SCENES[-1][2] == 360 and all(a[2] == b[1] for a, b in zip(SCENES, SCENES[1:])))
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

def timing():
    sheet = {"duration_s": DUR, "fps": FPS, "size": [W, H], "mass_kg": MASS, "g": G, "weight_N": WEIGHT,
             "scenes": [{"name": n, "start_s": a, "end_s": b} for n, a, b in SCENES],
             "table": [{"N": N, "effort_N": effort(N), "rope_per_1m_lift_m": N, "work_J": effort(N) * N} for N in (1, 2, 4, 6)]}
    return sheet

if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest()
    elif sys.argv[1] == "--frame": frame(float(sys.argv[2])).save(sys.argv[3])
    elif sys.argv[1] == "--timing": json.dump(timing(), open(sys.argv[2], "w"), indent=2)
    else: main(sys.argv[1])

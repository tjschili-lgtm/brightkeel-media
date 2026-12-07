"""Brightkeel Trade Tools - Margin Guard demo (silent, 40 s, 1080x1920).
Original procedural renderer (Pillow -> FFmpeg). Every number is from the product's own sample run
(4 analysed change orders; batch $3,800 price, $2,750 cost, 27.63% revenue-weighted, target 40%).
Test-case figures only; pre-release; not accounting advice.
usage: python make_margin_guard_demo.py out.mp4 | python make_margin_guard_demo.py --selftest
"""
import math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, K = 1080, 1920, 24, 1
DUR = 40.0
FONT = os.environ.get("BK_FONT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "Poppins-Bold.ttf"))
_f = {}
def font(sz):
    if sz not in _f:
        _f[sz] = ImageFont.truetype(FONT, int(sz))
    return _f[sz]

BG = (12, 17, 24); PANEL = (24, 33, 46); WHITE = (240, 244, 248); GREY = (128, 142, 160)
TEAL = (64, 214, 186); AMBER = (255, 184, 64); RED = (255, 92, 92); GREEN = (96, 224, 140)
TARGET = 0.40
ROWS = [  # id, margin (None = no revenue), note
    ("CO-001", 0.30, "30.00%"),
    ("CO-002", 0.26, "26.00%"),
    ("CO-003", None, "No revenue, $100 loss"),
    ("CO-009", 2 / 3, "66.67%"),
]

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def ease_out(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def mix(a, b, f): return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
def fade(col, t, t0, d=0.5): return mix(BG, col, ease((t - t0) / d))
def tw(c, s, f): return c.textlength(s, font=f)
def ctext(c, y, s, sz, col):
    f = font(sz); c.text(((W - tw(c, s, f)) / 2, y), s, font=f, fill=col)

def backdrop(c, t):
    # slow drifting grid, distinct from other Brightkeel renders
    off = (t * 14) % 60
    for x in range(-60, W + 60, 60):
        c.line([(x + off, 0), (x + off, H)], fill=(17, 24, 34), width=1)
    for y in range(-60, H + 60, 60):
        c.line([(0, y + off * 0.6), (W, y + off * 0.6)], fill=(17, 24, 34), width=1)

def typed(s, t, t0, cps=26):
    n = int(max(0.0, t - t0) * cps)
    return s[:n]

def scene_hook(c, t):
    if t > 4.6: return
    a = 1 - ease((t - 4.0) / 0.6)
    col = mix(BG, WHITE, a)
    l1, l2 = "Four change orders.", "Only one clears"
    l3 = "the 40% target."
    y = 640
    c.text((90, y), typed(l1, t, 0.3), font=font(86), fill=col)
    c.text((90, y + 120), typed(l2, t, 1.6), font=font(86), fill=mix(BG, AMBER, a))
    c.text((90, y + 240), typed(l3, t, 2.5), font=font(86), fill=mix(BG, AMBER, a))
    if t > 3.0:
        ctext(c, 1500, "Margin Guard", 44, mix(BG, TEAL, a))

def chart_geometry():
    x0, x1 = 300, 980
    return x0, x1

def scene_chart(c, t):
    # t relative scenes: cards 4-12, bars 12-24
    if t < 4.0 or t > 32.0: return
    top = 330
    ctext(c, 150, "Margin by change order", 52, fade(WHITE, t, 4.2))
    ctext(c, 225, "target margin 40%", 34, fade(GREY, t, 4.6))
    x0, x1 = chart_geometry()
    span = x1 - x0
    tx = x0 + span * TARGET / 0.70      # axis 0..70%
    for i, (cid, m, note) in enumerate(ROWS):
        t_in = 4.8 + i * 1.6
        y = top + i * 230
        k = ease_out((t - t_in) / 0.8)
        if k <= 0: continue
        slide = int((1 - k) * 220)
        c.rounded_rectangle([50 + slide, y, W - 50 + slide, y + 190], 22, fill=mix(BG, PANEL, k))
        c.text((80 + slide, y + 24), cid, font=font(40), fill=mix(BG, WHITE, k))
        # bar region
        by = y + 100
        c.rounded_rectangle([x0 + slide, by, x1 + slide, by + 40], 10, fill=mix(BG, (36, 48, 66), k))
        grow = ease((t - 12.0 - i * 0.9) / 1.6)
        if m is None:
            if grow > 0:
                # loss marker: red hatch block + label
                bw = int(110 * grow)
                c.rounded_rectangle([x0 + slide, by, x0 + slide + bw, by + 40], 10, fill=RED)
                c.text((x0 + slide + 130, y + 24), typed(note, t, 13.6, 30), font=font(34), fill=RED)
        else:
            bw = int(span * m / 0.70 * grow)
            col = GREEN if m >= TARGET else AMBER
            if bw > 6:
                c.rounded_rectangle([x0 + slide, by, x0 + slide + bw, by + 40], 10, fill=col)
            shown = m * grow
            c.text((x0 + slide, y + 24), f"{shown*100:5.2f}%", font=font(40), fill=mix(BG, col, max(grow, 0.0)))
    # target line
    kt = ease((t - 12.0) / 1.0)
    if kt > 0:
        for yy in range(top - 10, top + 4 * 230 - 20, 18):
            c.line([(tx, yy), (tx, yy + 10)], fill=mix(BG, TEAL, kt), width=4)
        ctext(c, top + 4 * 230 - 10, "40% target line", 30, mix(BG, TEAL, kt))
    # verdict
    if t > 20.5:
        a = ease((t - 20.5) / 0.7)
        c.rounded_rectangle([50, 1370, W - 50, 1520], 24, outline=mix(BG, GREEN, a), width=4)
        ctext(c, 1395, "Only CO-009 clears 40%", 52, mix(BG, GREEN, a))
        ctext(c, 1450, "(66.67%)", 30, mix(BG, GREY, a))

def count(v, t, t0, d=1.6):
    return v * ease((t - t0) / d)

def scene_batch(c, t):
    if t < 24.5 or t > 32.5: return
    a_out = 1 - ease((t - 32.0) / 0.5)
    # wipe the chart region
    c.rectangle([0, 100, W, H - 250], fill=BG)
    backdrop(c, t)
    ctext(c, 190, "The batch", 60, mix(BG, WHITE, ease((t - 24.6) / 0.5) * a_out))
    p = count(3800, t, 25.2); co = count(2750, t, 26.2)
    c.text((110, 420), "Price", font=font(40), fill=mix(BG, GREY, a_out))
    c.text((110, 480), f"${p:,.0f}", font=font(110), fill=mix(BG, WHITE, a_out))
    c.text((110, 680), "Cost", font=font(40), fill=mix(BG, GREY, a_out))
    c.text((110, 740), f"${co:,.0f}", font=font(110), fill=mix(BG, AMBER, a_out))
    # margin gauge
    gx0, gx1, gy = 110, 970, 1020
    c.rounded_rectangle([gx0, gy, gx1, gy + 60], 18, fill=mix(BG, PANEL, a_out))
    gm = count(0.2763, t, 28.0, 2.0)
    gw = int((gx1 - gx0) * gm / 0.5)
    if gw > 10:
        c.rounded_rectangle([gx0, gy, gx0 + gw, gy + 60], 18, fill=mix(BG, AMBER, a_out))
    tx = gx0 + (gx1 - gx0) * TARGET / 0.5
    c.line([(tx, gy - 30), (tx, gy + 90)], fill=mix(BG, TEAL, a_out), width=6)
    c.text((tx - 70, gy + 100), "40% target", font=font(32), fill=mix(BG, TEAL, a_out))
    if t > 28.2:
        ctext(c, 1180, f"{gm*100:.2f}% revenue-weighted", 52, mix(BG, AMBER, a_out))
    if t > 30.0:
        a = ease((t - 30.0) / 0.6) * a_out
        ctext(c, 1290, "12.37 points below target", 40, mix(BG, WHITE, a))

def scene_rest(c, t):
    if t < 32.6: return
    a = ease((t - 32.6) / 0.6)
    ctext(c, 560, "6 more rows", 84, mix(BG, WHITE, a))
    ctext(c, 680, "set aside, each with a reason", 46, mix(BG, GREY, a))
    ctext(c, 820, "Private. Offline.", 56, mix(BG, TEAL, ease((t - 34.2) / 0.6)))
    ctext(c, 900, "Reconciled to the cent.", 56, mix(BG, TEAL, ease((t - 35.0) / 0.6)))
    ctext(c, 1180, "Brightkeel Trade Tools", 56, mix(BG, WHITE, ease((t - 36.4) / 0.6)))
    ctext(c, 1260, "Margin Guard", 40, mix(BG, AMBER, ease((t - 36.8) / 0.6)))

def frame(t):
    im = Image.new("RGB", (W, H), BG)
    c = ImageDraw.Draw(im)
    backdrop(c, t)
    scene_hook(c, t)
    scene_chart(c, t)
    scene_batch(c, t)
    scene_rest(c, t)
    # persistent footer
    ctext(c, 1790, "Test-case figures only. Pre-release. Not accounting advice.", 26, mix(BG, GREY, 0.8))
    # progress bar
    c.rectangle([0, H - 10, int(W * t / DUR), H], fill=TEAL)
    return im

def main(out):
    n = int(DUR * FPS)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-t", f"{DUR:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
        if i % 120 == 0: print("frame", i, "of", n, flush=True)
    p.stdin.close(); p.wait(); print("DONE", p.returncode, flush=True)
    if p.returncode: sys.exit(p.returncode)

def selftest():
    for t in (1.5, 3.0, 9.0, 16.0, 22.0, 29.0, 31.0, 36.0, 39.5):
        im = frame(t); assert im.size == (W, H)
        im.save(os.path.join(os.environ.get("MG_OUT", "/tmp"), "mgdemo_%04d.png" % int(t * 10)))
    print("selftest ok")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest": selftest()
    else: main(sys.argv[1])

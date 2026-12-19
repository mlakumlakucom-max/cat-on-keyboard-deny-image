#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A deterministic illustration rendered with the Python standard library
only (no Pillow, no numpy, no third-party imports at all): a wide-eyed
orange cat caught sitting on a computer keyboard, one paw planted firmly
on the glowing keys, the other raised in an innocent "wasn't me" gesture,
while the monitor behind it fills with gibberish squiggles.

The scene is drawn by a small home-grown scanline rasterizer onto an RGB
bytearray at 2x supersampling, box-downscaled to 1024x1024, and written
out as a PNG encoded by hand with zlib + struct.
"""
import math
import os
import random
import struct
import zlib

SS = 2  # supersample factor; final image is 1024x1024
W = H = 1024
DW = W * SS
DH = H * SS
ROW = DW * 3  # bytes per supersampled scanline

# palette
INK = (43, 30, 46)
ORANGE = (244, 154, 66)
ORANGE_D = (214, 110, 42)
ORANGE_L = (255, 190, 110)
CREAM = (255, 236, 205)
PINK = (245, 130, 145)
CYAN = (120, 225, 235)
SLATE = (52, 60, 86)
SLATE_L = (86, 98, 132)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(round(lerp(a, b, t))) for a, b in zip(c1, c2))


# ---------------------------------------------------------------------------
# Tiny scanline rasterizer over an RGB bytearray.
#
# Coordinates are given in final-image (1024x1024) units and scaled by SS
# internally.  Opaque spans are filled with slice assignment (C speed);
# alpha spans blend through per-(channel, alpha) 256-byte translation
# tables applied to strided channel slices, also at C speed.  Soft glows
# and shadows are faked with many low-alpha layers instead of a blur.
# ---------------------------------------------------------------------------

_buf = bytearray(DW * DH * 3)
_tables = {}


def _table(src, alpha):
    key = (src, alpha)
    tab = _tables.get(key)
    if tab is None:
        inv = 255 - alpha
        tab = bytes((src * alpha + dst * inv) // 255 for dst in range(256))
        _tables[key] = tab
    return tab


def _span(y, x0, x1, color, alpha=255):
    """Fill device pixels [x0, x1) on device row y."""
    if y < 0 or y >= DH:
        return
    if x0 < 0:
        x0 = 0
    if x1 > DW:
        x1 = DW
    n = x1 - x0
    if n <= 0:
        return
    o = y * ROW + x0 * 3
    end = o + n * 3
    if alpha >= 255:
        _buf[o:end] = bytes(color) * n
    elif alpha > 0:
        for ch in range(3):
            seg = bytes(_buf[o + ch:end:3]).translate(_table(color[ch], alpha))
            _buf[o + ch:end:3] = seg


def rect(x0, y0, x1, y1, color, alpha=255):
    xa, xb = int(round(x0 * SS)), int(round(x1 * SS))
    for y in range(int(round(y0 * SS)), int(round(y1 * SS))):
        _span(y, xa, xb, color, alpha)


def ellipse(x0, y0, x1, y1, color, alpha=255, outline=None, width=1):
    if outline is not None:
        ellipse(x0, y0, x1, y1, outline, alpha)
        ellipse(x0 + width, y0 + width, x1 - width, y1 - width, color, alpha)
        return
    cx, cy = (x0 + x1) * 0.5 * SS, (y0 + y1) * 0.5 * SS
    rx, ry = (x1 - x0) * 0.5 * SS, (y1 - y0) * 0.5 * SS
    if rx <= 0 or ry <= 0:
        return
    for y in range(int(math.floor(cy - ry)), int(math.ceil(cy + ry))):
        dy = (y + 0.5 - cy) / ry
        if -1.0 < dy < 1.0:
            dx = rx * math.sqrt(1.0 - dy * dy)
            _span(y, int(round(cx - dx)), int(round(cx + dx)), color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx - r, cy - r, cx + r, cy + r, color, alpha)


def polygon(points, color, alpha=255, outline=None, width=1):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys)))):
        yc = y + 0.5
        xs = []
        for i in range(n):
            xa, ya = pts[i]
            xb, yb = pts[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(round(xs[i])), int(round(xs[i + 1])), color, alpha)
    if outline is not None:
        polyline(points, width, outline, alpha, closed=True)


def polyline(points, width, color, alpha=255, closed=False):
    """Thick line: a quad per segment plus a round stamp at every joint."""
    r = width * 0.5
    seq = list(points) + ([points[0]] if closed else [])
    for (xa, ya), (xb, yb) in zip(seq, seq[1:]):
        dx, dy = xb - xa, yb - ya
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        px, py = -dy / length * r, dx / length * r
        polygon([(xa + px, ya + py), (xb + px, yb + py),
                 (xb - px, yb - py), (xa - px, ya - py)], color, alpha)
    for x, y in points:
        circle(x, y, r, color, alpha)


def line(xa, ya, xb, yb, width, color, alpha=255):
    polyline([(xa, ya), (xb, yb)], width, color, alpha)


def arc(x0, y0, x1, y1, start, end, width, color, alpha=255):
    """Thick elliptical arc; angles in degrees, 0 at 3 o'clock, clockwise
    (y axis pointing down), swept from start to end like Pillow's arc."""
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    rx, ry = (x1 - x0) * 0.5, (y1 - y0) * 0.5
    sweep = (end - start) % 360.0
    if sweep == 0:
        sweep = 360.0
    steps = max(8, int(math.radians(sweep) * max(rx, ry) / max(1.5, width * 0.35)))
    for i in range(steps + 1):
        a = math.radians(start + sweep * i / steps)
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
               width * 0.5, color, alpha)


def rounded_rect(x0, y0, x1, y1, r, color, alpha=255, outline=None, width=1):
    if outline is not None:
        rounded_rect(x0, y0, x1, y1, r, outline, alpha)
        rounded_rect(x0 + width, y0 + width, x1 - width, y1 - width,
                     max(1, r - width), color, alpha)
        return
    xa, ya, xb, yb, rr = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
    for y in range(int(math.floor(ya)), int(math.ceil(yb))):
        yc = y + 0.5
        if yc < ya + rr:
            dy = ya + rr - yc
        elif yc > yb - rr:
            dy = yc - (yb - rr)
        else:
            dy = 0.0
        inset = rr - math.sqrt(max(0.0, rr * rr - dy * dy)) if dy else 0.0
        _span(y, int(round(xa + inset)), int(round(xb - inset)), color, alpha)


def glow_ellipse(x0, y0, x1, y1, color, layers, alpha, spread):
    """Blurred-ellipse substitute: stacked low-alpha ellipses, largest
    first, so the middle accumulates the most alpha."""
    for i in range(layers):
        e = spread * (1.0 - 2.0 * i / max(1, layers - 1))
        ellipse(x0 - e, y0 - e, x1 + e, y1 + e, color, alpha)


def glow_rounded_rect(x0, y0, x1, y1, r, color, layers, alpha, spread):
    for i in range(layers):
        e = spread * (1.0 - 2.0 * i / max(1, layers - 1))
        rounded_rect(x0 - e, y0 - e, x1 + e, y1 + e, r + e, color, alpha)


def glow_polygon(points, color, layers, alpha, grow):
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    for i in range(layers):
        f = 1.0 + grow * (1.0 - 2.0 * i / max(1, layers - 1))
        polygon([(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in points],
                color, alpha)


def vignette(x0, y0, x1, y1, color, layers, alpha, spread):
    """Darken everything outside an ellipse, in soft stacked layers."""
    for i in range(layers):
        e = spread * (1.0 - 2.0 * i / max(1, layers - 1))
        cx, cy = (x0 + x1) * 0.5 * SS, (y0 + y1) * 0.5 * SS
        rx, ry = ((x1 - x0) * 0.5 + e) * SS, ((y1 - y0) * 0.5 + e) * SS
        for y in range(DH):
            dy = (y + 0.5 - cy) / ry
            if -1.0 < dy < 1.0:
                dx = rx * math.sqrt(1.0 - dy * dy)
                _span(y, 0, int(round(cx - dx)), color, alpha)
                _span(y, int(round(cx + dx)), DW, color, alpha)
            else:
                _span(y, 0, DW, color, alpha)


# ---------------------------------------------------------------------------
# The scene (same composition and palette as the original illustration).
# ---------------------------------------------------------------------------

def background():
    top, bot = (16, 22, 44), (38, 44, 74)
    for y in range(H):
        rect(0, y, W, y + 1, mix(top, bot, y / H))
    # soft glow pooled behind the monitor / cat
    glow_ellipse(430, -80, 1120, 620, (90, 200, 225), layers=24, alpha=5, spread=66)
    glow_ellipse(-160, 60, 560, 640, (255, 180, 110), layers=18, alpha=3, spread=60)
    # faint stars / dust motes in the dark room
    rng = random.Random(7)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, 640)
        r = rng.uniform(1.2, 3.0)
        ellipse(x - r, y - r, x + r, y + r, (200, 220, 255), rng.randint(40, 130))


def monitor():
    """Glowing screen, top-right, full of gibberish squiggles."""
    glow_rounded_rect(585, 55, 995, 480, 28, (130, 225, 240),
                      layers=22, alpha=5, spread=36)
    # frame + screen
    rounded_rect(600, 70, 980, 465, 24, (24, 28, 46), outline=(8, 10, 22), width=5)
    rounded_rect(622, 92, 958, 443, 14, (205, 243, 248))
    # title bar dots (no words, just three dots)
    for i, c in enumerate([(245, 120, 130), (250, 200, 90), (120, 220, 160)]):
        cx = 648 + i * 34
        ellipse(cx - 10, 104, cx + 10, 124, c)
    line(622, 140, 958, 140, 4, (160, 205, 218))
    # gibberish: rows of wobbly squiggle "typing"
    rng = random.Random(42)
    y = 168
    row = 0
    while y < 415:
        x = 648 + (26 if row % 3 == 2 else 0)
        end = rng.uniform(800, 932)
        col = (70, 90, 120) if row % 4 else (215, 90, 110)
        while x < end:
            seg = rng.uniform(22, 58)
            wave = [(x + t * seg / 6, y + 6 * math.sin(t * 1.7 + row))
                    for t in range(7)]
            polyline(wave, 7, col)
            x += seg + rng.uniform(12, 24)
        y += 34
        row += 1
    # blinking cursor block + a stray exclamation burst of marks
    rounded_rect(648, 404, 668, 432, 4, (60, 80, 110))
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        line(905 + 16 * math.cos(a), 382 + 16 * math.sin(a),
             905 + 30 * math.cos(a), 382 + 30 * math.sin(a), 6, (240, 150, 60))
    # stand
    polygon([(748, 465), (832, 465), (852, 540), (728, 540)], (24, 28, 46))
    rounded_rect(688, 532, 892, 556, 12, (30, 36, 58))


def desk():
    polygon([(0, 768), (1024, 712), (1024, 1024), (0, 1024)], (74, 52, 66))
    polygon([(0, 768), (1024, 712), (1024, 752), (0, 812)], (96, 68, 80))
    # mug knocked sideways, little puddle
    ellipse(838, 700, 1010, 748, (90, 60, 84))
    rounded_rect(884, 656, 972, 732, 14, (235, 105, 120), outline=INK, width=5)
    arc(958, 664, 1016, 724, -70, 80, 8, INK)
    ellipse(884, 656, 972, 688, (120, 70, 60))


def keyboard():
    """Big perspective keyboard across the foreground."""
    glow_polygon([(36, 866), (986, 796), (1024, 1024), (0, 1024)],
                 (0, 0, 0), layers=10, alpha=16, grow=0.018)
    tl, tr, br, bl = (52, 836), (972, 768), (1016, 1024), (8, 1024)
    polygon([tl, tr, br, bl], (34, 38, 60), outline=(12, 14, 28), width=6)

    def pt(u, v):
        # bilinear point on the keyboard quad
        x = lerp(lerp(tl[0], tr[0], u), lerp(bl[0], br[0], u), v)
        y = lerp(lerp(tl[1], tr[1], u), lerp(bl[1], br[1], u), v)
        return (x, y)

    rng = random.Random(11)
    rows, cols = 4, 12
    for r in range(rows):
        for c in range(cols):
            u0, u1 = 0.035 + 0.93 * c / cols, 0.035 + 0.93 * (c + 1) / cols
            v0, v1 = 0.07 + 0.88 * r / rows, 0.07 + 0.88 * (r + 1) / rows
            du, dv = (u1 - u0) * 0.13, (v1 - v0) * 0.16
            quad = [pt(u0 + du, v0 + dv), pt(u1 - du, v0 + dv),
                    pt(u1 - du, v1 - dv), pt(u0 + du, v1 - dv)]
            # a few keys glow where the paw has been mashing
            hot = (r, c) in {(1, 7), (1, 8), (2, 7), (2, 8), (2, 6)}
            fill = (255, 205, 90) if hot else mix(SLATE, SLATE_L, rng.random() * 0.7)
            polygon(quad, fill, outline=(18, 20, 38), width=3)
            # tiny glyph mark on each key (dot / dash / star-ish cross)
            cx = sum(p[0] for p in quad) / 4
            cy = sum(p[1] for p in quad) / 4
            g = (255, 240, 210) if hot else (170, 185, 220)
            kind = (r * cols + c) % 3
            if kind == 0:
                ellipse(cx - 5, cy - 5, cx + 5, cy + 5, g)
            elif kind == 1:
                line(cx - 9, cy, cx + 9, cy, 5, g)
            else:
                line(cx - 7, cy - 7, cx + 7, cy + 7, 4, g)
                line(cx + 7, cy - 7, cx - 7, cy + 7, 4, g)


def cat():
    # tail curling out to the right, tip flicking up
    tail = [(600, 800), (730, 830), (812, 780), (820, 690), (772, 640)]
    polyline(tail, 64, ORANGE)
    polyline(tail, 64, ORANGE_D)
    polyline([(x, y - 8) for x, y in tail], 52, ORANGE)
    for x, y in [(700, 812), (782, 752), (800, 672)]:
        line(x - 16, y - 22, x + 18, y + 20, 13, ORANGE_D)
    ellipse(736, 596, 812, 676, ORANGE, outline=INK, width=5)
    arc(748, 606, 800, 666, 300, 90, 10, ORANGE_D)

    # body: a plump seated loaf
    ellipse(205, 470, 665, 905, ORANGE, outline=INK, width=7)
    ellipse(300, 600, 575, 900, CREAM)  # belly
    # haunches
    ellipse(168, 700, 380, 905, ORANGE, outline=INK, width=6)
    ellipse(500, 700, 700, 905, ORANGE, outline=INK, width=6)
    for x in (240, 290, 560, 612):
        arc(x - 34, 742, x + 34, 830, 300, 80, 11, ORANGE_D)

    # raised "wasn't me" arm (viewer left)
    line(268, 620, 176, 540, 104, INK)
    line(268, 620, 176, 540, 90, ORANGE)
    ellipse(104, 438, 252, 592, ORANGE, outline=INK, width=7)
    # toe beans facing the viewer
    ellipse(146, 516, 214, 572, PINK)
    for cx, cy in [(128, 486), (164, 462), (204, 466), (230, 496)]:
        ellipse(cx - 17, cy - 22, cx + 17, cy + 22, PINK)
    # denial motion arcs
    for r in (104, 138):
        arc(178 - r, 515 - r, 178 + r, 515 + r, 150, 262, 8, CYAN)

    # head: ears first, then the round face over their bases
    polygon([(262, 300), (300, 108), (428, 212)], ORANGE, outline=INK, width=7)
    polygon([(612, 300), (574, 108), (446, 212)], ORANGE, outline=INK, width=7)
    polygon([(296, 272), (316, 166), (388, 224)], PINK)
    polygon([(578, 272), (558, 166), (486, 224)], PINK)
    ellipse(212, 196, 662, 622, ORANGE, outline=INK, width=8)
    # forehead stripes
    for x, tilt in [(356, -14), (437, 0), (518, 14)]:
        line(x + tilt, 222, x, 300, 17, ORANGE_D)
    for x, y, a in [(248, 420, -1), (626, 420, 1)]:
        line(x + 14 * a, y, x + 52 * a, y + 14, 12, ORANGE_D)
        line(x + 16 * a, y + 50, x + 50 * a, y + 60, 12, ORANGE_D)
    # muzzle
    ellipse(322, 452, 552, 606, CREAM)
    # blush
    for cx in (292, 584):
        ellipse(cx - 42, 478, cx + 42, 522, (250, 150, 140))

    # huge innocent eyes, pupils slid sideways (guilty)
    for cx in (350, 524):
        ellipse(cx - 66, 330, cx + 66, 478, (255, 255, 255), outline=INK, width=7)
        px, py = cx + 30, 396  # looking away toward the screen
        ellipse(px - 30, py - 44, px + 30, py + 44, (52, 34, 40))
        ellipse(px - 12, py - 34, px + 12, py - 8, (255, 255, 255))
        ellipse(px + 8, py + 14, px + 22, py + 30, (255, 255, 255))
        # raised worried brows
        arc(cx - 62, 282, cx + 62, 356, 196, 330, 11, INK)

    # nose + tiny "o" mouth of denial
    polygon([(412, 486), (462, 486), (437, 514)], PINK, outline=INK, width=5)
    ellipse(416, 532, 458, 578, (120, 52, 62), outline=INK, width=6)
    ellipse(428, 556, 448, 574, PINK)
    # whiskers
    for side in (-1, 1):
        for dy in (-16, 10, 38):
            x0 = 437 + side * 92
            line(x0, 508 + dy, x0 + side * 168, 486 + dy * 2, 6, (255, 244, 226))

    # screen-glow rim light down the right side
    arc(220, 204, 654, 614, -52, -6, 8, CYAN)


def seated_on_keys():
    """Hind feet splayed ON the keyboard, so the cat is sitting on it,
    not behind it.  Drawn after the keyboard, before the planted paw."""
    glow_ellipse(150, 812, 930, 1006, (0, 0, 0), layers=12, alpha=12, spread=18)
    # glow of mashed keys peeking out from under the planted paw
    ellipse(542, 798, 766, 950, (255, 205, 90))
    for (lx0, ly0, lx1, ly1) in [(262, 806, 230, 892), (668, 826, 832, 932)]:
        line(lx0, ly0, lx1, ly1, 116, INK)
        line(lx0, ly0, lx1, ly1, 102, ORANGE)
    for (x0, y0, x1, y1) in [(118, 838, 336, 962), (742, 884, 934, 1000)]:
        ellipse(x0, y0, x1, y1, ORANGE, outline=INK, width=7)
        cxm = (x0 + x1) / 2
        for dx in (-58, 0, 58):
            arc(cxm + dx - 30, y0 + 8, cxm + dx + 30, y0 + 74, 180, 360, 6, INK)
            ellipse(cxm + dx - 12, y0 + 24, cxm + dx + 12, y0 + 50, PINK)
        ellipse(cxm - 34, y1 - 52, cxm + 34, y1 - 14, PINK)


def planted_paw():
    line(540, 700, 648, 838, 118, INK)
    line(540, 700, 648, 838, 102, ORANGE)
    line(566, 748, 612, 726, 13, ORANGE_D)
    line(596, 788, 644, 766, 13, ORANGE_D)
    # big paw squashing the glowing keys
    ellipse(552, 806, 756, 940, ORANGE, outline=INK, width=8)
    for cx in (600, 654, 708):
        arc(cx - 34, 812, cx + 34, 892, 180, 360, 6, INK)
        ellipse(cx - 13, 830, cx + 13, 856, PINK)
    # impact starbursts where paw meets keys
    for cx, cy in [(548, 846), (762, 852), (654, 962)]:
        for ang in range(0, 360, 60):
            a = math.radians(ang + 18)
            line(cx + 14 * math.cos(a), cy + 14 * math.sin(a),
                 cx + 34 * math.cos(a), cy + 34 * math.sin(a),
                 8, (255, 214, 100))


def flying_keycaps():
    caps = [(120, 250, -18, (250, 200, 90)), (86, 392, 14, (120, 225, 235)),
            (930, 548, 20, (245, 150, 160))]
    for cx, cy, ang, col in caps:
        # rounded-rectangle perimeter in local coords, rotated into place
        half, r = 42, 16
        local = []
        for ccx, ccy, a0 in [(half - r, -half + r, -90), (half - r, half - r, 0),
                             (-half + r, half - r, 90), (-half + r, -half + r, 180)]:
            for i in range(7):
                a = math.radians(a0 + 90 * i / 6)
                local.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in local]
        polygon(pts, col, outline=INK, width=5)
        circle(cx, cy, 10, (255, 252, 240))
        # little motion ticks
        for dx, dy in [(-58, 30), (-66, 58)]:
            line(cx + dx, cy + dy, cx + dx + 26, cy + dy - 8, 6, (200, 225, 255))


# ---------------------------------------------------------------------------
# Downscale 2x2 and hand-rolled PNG output.
#
# Bytewise averaging of two packed byte strings via big integers:
# avg(a, b) = (a & b) + (((a ^ b) >> 1) & 0x7f7f...) per byte, with no
# carries between bytes.  Vertically average row pairs, then horizontally
# average pixel pairs by shifting one pixel (24 bits) and keeping the
# even pixels.
# ---------------------------------------------------------------------------

_MASK7F = int.from_bytes(b"\x7f" * ROW, "big")


def _avg(a, b):
    return (a & b) + (((a ^ b) >> 1) & _MASK7F)


def downscale_raw():
    """Return PNG scanline bytes (filter 0 per row) at 1024x1024."""
    rows = []
    for y in range(H):
        top = int.from_bytes(_buf[(2 * y) * ROW:(2 * y + 1) * ROW], "big")
        bot = int.from_bytes(_buf[(2 * y + 1) * ROW:(2 * y + 2) * ROW], "big")
        v = _avg(top, bot)
        hb = _avg(v, v >> 24).to_bytes(ROW, "big")
        out = bytearray(W * 3)
        out[0::3] = hb[0::6]
        out[1::3] = hb[1::6]
        out[2::3] = hb[2::6]
        rows.append(b"\x00" + bytes(out))
    return b"".join(rows)


def write_png(path):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(downscale_raw(), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    background()
    monitor()
    desk()
    cat()            # body behind the keyboard front edge...
    keyboard()       # ...keyboard overlaps the loaf...
    seated_on_keys()  # ...hind feet and the planted paw sit on top of it
    planted_paw()
    flying_keycaps()
    vignette(-180, -180, 1204, 1204, (6, 8, 20), layers=22, alpha=8, spread=70)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(os.getcwd(), "out")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    write_png(path)
    print(path)


if __name__ == "__main__":
    main()

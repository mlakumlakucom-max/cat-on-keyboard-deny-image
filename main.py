#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A deterministic Pillow-only illustration: a wide-eyed orange cat caught
sitting on a computer keyboard, one paw planted firmly on the keys, the
other raised in an innocent "wasn't me" gesture, while the glowing monitor
behind it fills with gibberish squiggles.  Writes a 1024x1024 PNG.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2  # supersample factor; final image is 1024x1024
W = H = 1024


def sc(v):
    return int(round(v * S))


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(round(lerp(a, b, t))) for a, b in zip(c1, c2))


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


def background(img):
    d = ImageDraw.Draw(img)
    top, bot = (16, 22, 44), (38, 44, 74)
    for y in range(H):
        d.line([(0, sc(y)), (sc(W), sc(y) + S)], fill=mix(top, bot, y / H), width=S)
    # soft glow pooled behind the monitor / cat
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(430, -80, 1120, 620), fill=(90, 200, 225, 90))
    gd.ellipse(box(-160, 60, 560, 640), fill=(255, 180, 110, 42))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(sc(70))))
    # faint stars / dust motes in the dark room
    rng = random.Random(7)
    d = ImageDraw.Draw(img)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, 640)
        r = rng.uniform(1.2, 3.0)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=(200, 220, 255, rng.randint(40, 130)))


def monitor(img):
    """Glowing screen, top-right, full of gibberish squiggles."""
    d = ImageDraw.Draw(img)
    # halo
    halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.rounded_rectangle(box(585, 55, 995, 480), sc(28), fill=(130, 225, 240, 110))
    img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(sc(38))))
    d = ImageDraw.Draw(img)
    # frame + screen
    d.rounded_rectangle(box(600, 70, 980, 465), sc(24), fill=(24, 28, 46), outline=(8, 10, 22), width=sc(5))
    d.rounded_rectangle(box(622, 92, 958, 443), sc(14), fill=(205, 243, 248))
    # title bar dots (no words, just three dots)
    for i, c in enumerate([(245, 120, 130), (250, 200, 90), (120, 220, 160)]):
        cx = 648 + i * 34
        d.ellipse(box(cx - 10, 104, cx + 10, 124), fill=c)
    d.line(pts([(622, 140), (958, 140)]), fill=(160, 205, 218), width=sc(4))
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
            wave = [(x + t * seg / 6, y + 6 * math.sin(t * 1.7 + row)) for t in range(7)]
            d.line(pts(wave), fill=col, width=sc(7), joint="curve")
            x += seg + rng.uniform(12, 24)
        y += 34
        row += 1
    # blinking cursor block + a stray exclamation burst of marks
    d.rounded_rectangle(box(648, 404, 668, 432), sc(4), fill=(60, 80, 110))
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        x0, y0 = 905 + 16 * math.cos(a), 382 + 16 * math.sin(a)
        x1, y1 = 905 + 30 * math.cos(a), 382 + 30 * math.sin(a)
        d.line(pts([(x0, y0), (x1, y1)]), fill=(240, 150, 60), width=sc(6))
    # stand
    d.polygon(pts([(748, 465), (832, 465), (852, 540), (728, 540)]), fill=(24, 28, 46))
    d.rounded_rectangle(box(688, 532, 892, 556), sc(12), fill=(30, 36, 58))


def desk(img):
    d = ImageDraw.Draw(img)
    d.polygon(pts([(0, 768), (1024, 712), (1024, 1024), (0, 1024)]), fill=(74, 52, 66))
    d.polygon(pts([(0, 768), (1024, 712), (1024, 752), (0, 812)]), fill=(96, 68, 80))
    # mug knocked sideways, little puddle
    d.ellipse(box(838, 700, 1010, 748), fill=(90, 60, 84))
    d.rounded_rectangle(box(884, 656, 972, 732), sc(14), fill=(235, 105, 120), outline=INK, width=sc(5))
    d.arc(box(958, 664, 1016, 724), -70, 80, fill=INK, width=sc(8))
    d.ellipse(box(884, 656, 972, 688), fill=(120, 70, 60))


def keyboard(img):
    """Big perspective keyboard across the foreground."""
    d = ImageDraw.Draw(img)
    # shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.polygon(pts([(36, 866), (986, 796), (1024, 1024), (0, 1024)]), fill=(0, 0, 0, 130))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sc(16))))
    d = ImageDraw.Draw(img)
    tl, tr, br, bl = (52, 836), (972, 768), (1016, 1024), (8, 1024)
    d.polygon(pts([tl, tr, br, bl]), fill=(34, 38, 60), outline=(12, 14, 28), width=sc(6))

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
            d.polygon(pts(quad), fill=fill, outline=(18, 20, 38), width=sc(3))
            # tiny glyph mark on each key (dot / dash / star-ish cross)
            cx = sum(p[0] for p in quad) / 4
            cy = sum(p[1] for p in quad) / 4
            g = (255, 240, 210) if hot else (170, 185, 220)
            kind = (r * cols + c) % 3
            if kind == 0:
                d.ellipse(box(cx - 5, cy - 5, cx + 5, cy + 5), fill=g)
            elif kind == 1:
                d.line(pts([(cx - 9, cy), (cx + 9, cy)]), fill=g, width=sc(5))
            else:
                d.line(pts([(cx - 7, cy - 7), (cx + 7, cy + 7)]), fill=g, width=sc(4))
                d.line(pts([(cx + 7, cy - 7), (cx - 7, cy + 7)]), fill=g, width=sc(4))


def cat(img):
    d = ImageDraw.Draw(img)
    # tail curling out to the right, tip flicking up
    tail = [(600, 800), (730, 830), (812, 780), (820, 690), (772, 640)]
    d.line(pts(tail), fill=ORANGE, width=sc(64), joint="curve")
    d.line(pts(tail), fill=ORANGE_D, width=sc(64), joint="curve")
    d.line(pts([(x, y - 8) for x, y in tail]), fill=ORANGE, width=sc(52), joint="curve")
    for x, y in [(700, 812), (782, 752), (800, 672)]:
        d.line(pts([(x - 16, y - 22), (x + 18, y + 20)]), fill=ORANGE_D, width=sc(13))
    d.ellipse(box(736, 596, 812, 676), fill=ORANGE, outline=INK, width=sc(5))
    d.arc(box(748, 606, 800, 666), 300, 90, fill=ORANGE_D, width=sc(10))

    # body: a plump seated loaf
    d.ellipse(box(205, 470, 665, 905), fill=ORANGE, outline=INK, width=sc(7))
    d.ellipse(box(300, 600, 575, 900), fill=CREAM)  # belly
    # haunches
    d.ellipse(box(168, 700, 380, 905), fill=ORANGE, outline=INK, width=sc(6))
    d.ellipse(box(500, 700, 700, 905), fill=ORANGE, outline=INK, width=sc(6))
    for x in (240, 290, 560, 612):
        d.arc(box(x - 34, 742, x + 34, 830), 300, 80, fill=ORANGE_D, width=sc(11))

    # raised "wasn't me" arm (viewer left)
    d.line(pts([(268, 620), (176, 540)]), fill=INK, width=sc(104))
    d.line(pts([(268, 620), (176, 540)]), fill=ORANGE, width=sc(90))
    d.ellipse(box(104, 438, 252, 592), fill=ORANGE, outline=INK, width=sc(7))
    # toe beans facing the viewer
    d.ellipse(box(146, 516, 214, 572), fill=PINK)
    for cx, cy in [(128, 486), (164, 462), (204, 466), (230, 496)]:
        d.ellipse(box(cx - 17, cy - 22, cx + 17, cy + 22), fill=PINK)
    # denial motion arcs
    for r in (104, 138):
        d.arc(box(178 - r, 515 - r, 178 + r, 515 + r), 150, 262, fill=CYAN, width=sc(8))

    # head
    # ears
    d.polygon(pts([(262, 300), (300, 108), (428, 212)]), fill=ORANGE, outline=INK, width=sc(7))
    d.polygon(pts([(612, 300), (574, 108), (446, 212)]), fill=ORANGE, outline=INK, width=sc(7))
    d.polygon(pts([(296, 272), (316, 166), (388, 224)]), fill=PINK)
    d.polygon(pts([(578, 272), (558, 166), (486, 224)]), fill=PINK)
    d.ellipse(box(212, 196, 662, 622), fill=ORANGE, outline=INK, width=sc(8))
    # forehead stripes
    for x, tilt in [(356, -14), (437, 0), (518, 14)]:
        d.line(pts([(x + tilt, 222), (x, 300)]), fill=ORANGE_D, width=sc(17))
    for x, y, a in [(248, 420, -1), (626, 420, 1)]:
        d.line(pts([(x + 14 * a, y), (x + 52 * a, y + 14)]), fill=ORANGE_D, width=sc(12))
        d.line(pts([(x + 16 * a, y + 50), (x + 50 * a, y + 60)]), fill=ORANGE_D, width=sc(12))
    # muzzle
    d.ellipse(box(322, 452, 552, 606), fill=CREAM)
    # blush
    for cx in (292, 584):
        d.ellipse(box(cx - 42, 478, cx + 42, 522), fill=(250, 150, 140))

    # huge innocent eyes, pupils slid sideways (guilty)
    for cx in (350, 524):
        d.ellipse(box(cx - 66, 330, cx + 66, 478), fill=(255, 255, 255), outline=INK, width=sc(7))
        px, py = cx + 30, 396  # looking away toward the screen
        d.ellipse(box(px - 30, py - 44, px + 30, py + 44), fill=(52, 34, 40))
        d.ellipse(box(px - 12, py - 34, px + 12, py - 8), fill=(255, 255, 255))
        d.ellipse(box(px + 8, py + 14, px + 22, py + 30), fill=(255, 255, 255))
        # raised worried brows
        d.arc(box(cx - 62, 282, cx + 62, 356), 196, 330, fill=INK, width=sc(11))

    # nose + tiny "o" mouth of denial
    d.polygon(pts([(412, 486), (462, 486), (437, 514)]), fill=PINK, outline=INK, width=sc(5))
    d.ellipse(box(416, 532, 458, 578), fill=(120, 52, 62), outline=INK, width=sc(6))
    d.ellipse(box(428, 556, 448, 574), fill=PINK)
    # whiskers
    for side in (-1, 1):
        for i, dy in enumerate((-16, 10, 38)):
            x0 = 437 + side * 92
            d.line(pts([(x0, 508 + dy), (x0 + side * 168, 486 + dy * 2)]),
                   fill=(255, 244, 226), width=sc(6))

    # screen-glow rim light down the right side
    d.arc(box(220, 204, 654, 614), -52, -6, fill=CYAN, width=sc(8))

    # planted paw: arm reaching down onto the keys (drawn last, in front)
    d.line(pts([(540, 700), (648, 838)]), fill=INK, width=sc(118))
    d.line(pts([(540, 700), (648, 838)]), fill=ORANGE, width=sc(102))
    d.line(pts([(566, 748), (612, 726)]), fill=ORANGE_D, width=sc(13))
    d.line(pts([(596, 788), (644, 766)]), fill=ORANGE_D, width=sc(13))
    # big paw squashing the glowing keys
    d.ellipse(box(552, 806, 756, 940), fill=ORANGE, outline=INK, width=sc(8))
    for i, cx in enumerate((600, 654, 708)):
        d.arc(box(cx - 34, 812, cx + 34, 892), 180, 360, fill=INK, width=sc(6))
        d.ellipse(box(cx - 13, 830, cx + 13, 856), fill=PINK)
    # impact starbursts where paw meets keys
    for cx, cy in [(548, 846), (762, 852), (654, 962)]:
        for ang in range(0, 360, 60):
            a = math.radians(ang + 18)
            d.line(pts([(cx + 14 * math.cos(a), cy + 14 * math.sin(a)),
                        (cx + 34 * math.cos(a), cy + 34 * math.sin(a))]),
                   fill=(255, 214, 100), width=sc(8))


def flying_keycaps(img):
    d = ImageDraw.Draw(img)
    caps = [(120, 250, -18, (250, 200, 90)), (86, 392, 14, (120, 225, 235)),
            (930, 548, 20, (245, 150, 160))]
    for cx, cy, ang, col in caps:
        cap = Image.new("RGBA", (sc(96), sc(96)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cap)
        cd.rounded_rectangle(box(6, 6, 90, 90), sc(16), fill=col, outline=INK, width=sc(5))
        cd.ellipse(box(38, 38, 58, 58), fill=(255, 252, 240))
        cap = cap.rotate(ang, resample=Image.BICUBIC, expand=True)
        img.alpha_composite(cap, (sc(cx) - cap.width // 2, sc(cy) - cap.height // 2))
        # little motion ticks
        for dx, dy in [(-58, 30), (-66, 58)]:
            d.line(pts([(cx + dx, cy + dy), (cx + dx + 26, cy + dy - 8)]),
                   fill=(200, 225, 255), width=sc(6))


def vignette(img):
    v = Image.new("RGBA", img.size, (0, 0, 0, 0))
    vd = ImageDraw.Draw(v)
    vd.ellipse(box(-260, -260, 1284, 1284), fill=(0, 0, 0, 0))
    # darken corners by inverting: draw dark frame, blur, keep subtle
    frame = Image.new("RGBA", img.size, (6, 8, 20, 150))
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse(box(-180, -180, 1204, 1204), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(sc(90)))
    img.alpha_composite(Image.composite(Image.new("RGBA", img.size, (0, 0, 0, 0)), frame, mask))


def main():
    img = Image.new("RGBA", (sc(W), sc(H)), (16, 22, 44, 255))
    background(img)
    monitor(img)
    desk(img)
    cat(img)        # body behind keyboard front edge...
    keyboard(img)   # ...keyboard overlaps the loaf...
    # redraw the planted paw + raised paw are part of cat(); keyboard would
    # cover the planted paw, so paint the paw again on top via a fresh pass
    _seated_on_keys(img)
    _planted_paw(ImageDraw.Draw(img))
    flying_keycaps(img)
    vignette(img)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(os.getcwd(), "out")
    os.makedirs(out_dir, exist_ok=True)
    final = img.convert("RGB").resize((W, H), Image.LANCZOS)
    path = os.path.join(out_dir, "entry.png")
    final.save(path, "PNG", optimize=True)
    print(path)


def _seated_on_keys(img):
    """Hind feet splayed ON the keyboard, so the cat is sitting on it,
    not behind it.  Drawn after the keyboard, before the planted paw."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse(box(150, 812, 930, 1006), fill=(0, 0, 0, 120))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sc(18))))
    d = ImageDraw.Draw(img)
    # glow of mashed keys peeking out from under the planted paw
    d.ellipse(box(542, 798, 766, 950), fill=(255, 205, 90))
    for (lx0, ly0, lx1, ly1) in [(262, 806, 230, 892), (668, 826, 832, 932)]:
        d.line(pts([(lx0, ly0), (lx1, ly1)]), fill=INK, width=sc(116))
        d.line(pts([(lx0, ly0), (lx1, ly1)]), fill=ORANGE, width=sc(102))
    for (x0, y0, x1, y1) in [(118, 838, 336, 962), (742, 884, 934, 1000)]:
        d.ellipse(box(x0, y0, x1, y1), fill=ORANGE, outline=INK, width=sc(7))
        cxm = (x0 + x1) / 2
        for dx in (-58, 0, 58):
            d.arc(box(cxm + dx - 30, y0 + 8, cxm + dx + 30, y0 + 74),
                  180, 360, fill=INK, width=sc(6))
            d.ellipse(box(cxm + dx - 12, y0 + 24, cxm + dx + 12, y0 + 50), fill=PINK)
        d.ellipse(box(cxm - 34, y1 - 52, cxm + 34, y1 - 14), fill=PINK)


def _planted_paw(d):
    d.line(pts([(540, 700), (648, 838)]), fill=INK, width=sc(118))
    d.line(pts([(540, 700), (648, 838)]), fill=ORANGE, width=sc(102))
    d.line(pts([(566, 748), (612, 726)]), fill=ORANGE_D, width=sc(13))
    d.line(pts([(596, 788), (644, 766)]), fill=ORANGE_D, width=sc(13))
    d.ellipse(box(552, 806, 756, 940), fill=ORANGE, outline=INK, width=sc(8))
    for cx in (600, 654, 708):
        d.arc(box(cx - 34, 812, cx + 34, 892), 180, 360, fill=INK, width=sc(6))
        d.ellipse(box(cx - 13, 830, cx + 13, 856), fill=PINK)
    for cx, cy in [(548, 846), (762, 852), (654, 962)]:
        for ang in range(0, 360, 60):
            a = math.radians(ang + 18)
            d.line(pts([(cx + 14 * math.cos(a), cy + 14 * math.sin(a)),
                        (cx + 34 * math.cos(a), cy + 34 * math.sin(a))]),
                   fill=(255, 214, 100), width=sc(8))


if __name__ == "__main__":
    main()

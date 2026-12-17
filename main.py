#!/usr/bin/env python3
"""A tiny sleepy owl barista in a cafe apron, one eye half-shut and
feathers ruffled, carefully pouring steamed milk into a big ceramic
mug -- revealing a hilariously crooked, lopsided heart in the foam.
Zzz's drift from its head; the morning sun is barely up, and so is
the owl.

Pure standard library. Drawn by hand into an RGB buffer at 2x
supersampling, box-downsampled to exactly 1024x1024 and written as a
PNG (hand-rolled encoder) to $ENTRY_OUTPUT, default /output/entry.png.
Fully deterministic: no randomness at all.
"""
import math
import os
import struct
import zlib

SS = 2
SIZE = 1024
W = H = SIZE * SS
px = bytearray(W * H * 3)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W, x1)
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    px[i:i + 3 * (x1 - x0)] = bytes(c) * (x1 - x0)


def rect(x, y, w, h, c):
    x0, x1 = int(x * SS), int((x + w) * SS)
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x0, x1, c)


def poly(pts, c):
    """Scanline polygon fill; pts in 1024-space."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(p)
    for yy in range(y0, y1 + 1):
        yc = yy + 0.5
        xs = []
        for i in range(n):
            ax, ay = p[i]; bx, by = p[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), c)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    if rot:
        pts = []
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(72):
            t = 2 * math.pi * i / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        poly(pts, c)
        return
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (yy / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        span(yy, int((cx - dx) * SS), int((cx + dx) * SS), c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def rrect(x, y, w, h, r, c):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(13):
            t = math.radians(a0 + 90 * i / 12)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    poly(pts, c)


def line(x1, y1, x2, y2, w, c):
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], c)
    circle(x1, y1, w / 2, c)
    circle(x2, y2, w / 2, c)


def polyline(pts, w, c):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c)


def bez(p0, p1, p2, p3, w, c, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    polyline(pts, w, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / 40)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / 40)))
           for i in range(41)]
    polyline(pts, w, c)


def star(cx, cy, r, c, rot=0.0):
    pts = []
    for i in range(8):
        t = rot + math.pi * i / 4
        rr = r if i % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
    poly(pts, c)


def vgrad(top, bottom):
    for yy in range(H):
        span(yy, 0, W, mix(top, bottom, yy / H))


def write_png(path):
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x
            raw.append((px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2)
            raw.append((px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2)
            raw.append((px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)



# ------------------------------------------------------------------ scene
INK = (70, 44, 34)
CREAM = (255, 243, 220)
WHITE = (255, 252, 245)
BROWN = (158, 102, 62)
BROWN_D = (116, 70, 42)
BROWN_L = (196, 140, 92)
SAGE = (104, 158, 128)
SAGE_D = (76, 122, 98)
RED = (206, 84, 66)
ORANGE = (240, 150, 60)
PINK = (246, 168, 152)
COFFEE = (98, 56, 34)


def heart(cx, cy, size, c, rot=0.0, squash=0.62, lop=1.0):
    """Parametric heart; lop>1 stretches the left lobe and shrinks the
    right one, for gloriously crooked latte art."""
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t) -
             2 * math.cos(3 * t) - math.cos(4 * t))
        x = x * lop if x < 0 else x / lop
        x, y = x * size / 16, -y * size / 16 * squash
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    poly(pts, c)


def zzz(cx, cy, s, c):
    polyline([(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s),
              (cx + s, cy + s)], max(6, s * 0.42), c)


def draw():
    vgrad((255, 233, 201), (252, 205, 158))
    # arched morning window behind the owl
    rrect(96, 84, 430, 560, 200, (244, 190, 128))
    rrect(116, 104, 390, 520, 180, (255, 244, 208))
    circle(232, 268, 74, (255, 205, 110))          # low sun
    circle(232, 268, 56, (255, 222, 140))
    rect(300, 104, 12, 520, (244, 190, 128))
    rect(116, 380, 390, 12, (244, 190, 128))
    # hanging lamps
    for lx in (660, 856):
        line(lx, 0, lx, 92, 7, INK)
        poly([(lx - 58, 158), (lx + 58, 158), (lx + 30, 92), (lx - 30, 92)],
             SAGE_D)
        circle(lx, 166, 17, (255, 214, 120))
    # shelf with cups, top right
    rect(612, 268, 376, 15, (160, 100, 62))
    for jx, jc in ((648, RED), (736, SAGE), (824, ORANGE), (908, (120, 150, 180))):
        rrect(jx, 216, 56, 52, 10, jc)
        arc(jx + 62, 242, 16, 16, -80, 80, 8, jc)
    # counter
    rect(0, 836, 1024, 188, (146, 90, 54))
    rect(0, 836, 1024, 26, (198, 134, 82))
    for gx in range(140, 1024, 180):
        rect(gx, 888, 6, 136, (128, 76, 44))
    # croissant on a plate, bottom-left
    ellipse(168, 946, 128, 30, (226, 214, 196))
    # a muffin waiting for its coffee
    poly([(104, 880), (232, 880), (216, 946), (120, 946)], INK)
    poly([(112, 886), (224, 886), (210, 940), (126, 940)], (214, 120, 110))
    for fx in (140, 168, 196):
        line(fx, 892, fx - 4, 936, 7, (186, 92, 84))
    ellipse(168, 878, 72, 40, INK)
    ellipse(168, 874, 66, 36, (232, 170, 92))
    circle(168, 842, 17, RED)
    circle(162, 836, 6, (250, 170, 150))
    bez((168, 828), (180, 812), (196, 810), (206, 820), 6, SAGE_D)

    # ------------------------------------------------------------ the owl
    # ear tufts, ruffled
    poly([(196, 330), (168, 196), (238, 262), (252, 180), (300, 282)], INK)
    poly([(204, 322), (184, 222), (240, 274), (254, 206), (292, 284)], BROWN_D)
    poly([(524, 330), (552, 196), (482, 262), (468, 180), (420, 282)], INK)
    poly([(516, 322), (536, 222), (480, 274), (466, 206), (428, 284)], BROWN_D)
    # body
    ellipse(360, 548, 228, 282, INK)
    ellipse(360, 542, 218, 272, BROWN)
    # ruffled feather scallops on the body sides
    for fy in (470, 540, 610):
        arc(176, fy, 34, 26, 300, 130, 9, BROWN_D)
        arc(544, fy, 34, 26, 50, 240, 9, BROWN_D)
    # belly
    ellipse(360, 648, 146, 176, (250, 228, 196))
    for fy in (600, 656, 712):
        arc(316, fy, 30, 20, 20, 160, 7, (232, 196, 152))
        arc(404, fy, 30, 20, 20, 160, 7, (232, 196, 152))
    # face discs
    circle(282, 404, 112, (250, 228, 196))
    circle(438, 404, 112, (250, 228, 196))
    ellipse(360, 452, 120, 92, (250, 228, 196))
    # sleepy eyes: left half-shut, right droopy, both looking at the mug
    for ex, lid in ((282, 0.62), (438, 0.34)):
        circle(ex, 404, 52, INK)
        circle(ex, 404, 46, (246, 176, 72))        # amber iris
        circle(ex + 14, 416, 24, (40, 28, 24))     # pupil, down-right
        circle(ex + 22, 406, 8, WHITE)
        # heavy eyelid
        top = 404 - 52
        lid_y = top + 104 * lid
        pts = [(ex + 54 * math.cos(math.radians(a)),
                404 + 54 * math.sin(math.radians(a)))
               for a in range(180, 361, 10)]
        poly(pts + [(ex + 54, lid_y), (ex - 54, lid_y)], BROWN)
        line(ex - 52, lid_y, ex + 52, lid_y, 9, INK)
    # droopy brows
    arc(282, 330, 56, 30, 200, 320, 12, BROWN_D)
    arc(438, 330, 56, 30, 220, 340, 12, BROWN_D)
    # beak + blush
    poly([(332, 462), (388, 462), (360, 504)], INK)
    poly([(338, 464), (382, 464), (360, 496)], ORANGE)
    ellipse(212, 482, 36, 21, PINK)
    ellipse(508, 482, 36, 21, PINK)
    # ruffled brow feathers
    arc(318, 296, 40, 22, 210, 330, 10, BROWN_D)
    arc(404, 296, 40, 22, 210, 330, 10, BROWN_D)
    # drifting Zzz
    zzz(128, 300, 17, SAGE_D)
    zzz(92, 232, 24, SAGE_D)
    zzz(140, 148, 32, SAGE_D)

    # apron over the belly, thin straps up to the shoulders
    line(272, 566, 318, 502, 15, SAGE_D)
    line(448, 566, 402, 502, 15, SAGE_D)
    poly([(248, 556), (472, 556), (502, 824), (218, 824)], INK)
    poly([(258, 566), (462, 566), (490, 812), (230, 812)], SAGE)
    rect(258, 566, 204, 18, CREAM)
    rrect(312, 690, 96, 78, 14, SAGE_D)            # pocket
    heart(360, 724, 30, CREAM, rot=0.12, squash=0.9, lop=1.25)
    line(240, 640, 484, 640, 8, (140, 196, 164))   # waist tie
    # feet on the counter
    for fx in (288, 432):
        for toe in (-24, 0, 24):
            ellipse(fx + toe, 844, 15, 11, ORANGE)

    # left wing hanging sleepily
    ellipse(176, 646, 48, 132, INK, rot=0.22)
    ellipse(182, 642, 39, 122, BROWN_D, rot=0.22)
    for fy in (580, 650, 720):
        arc(174, fy, 30, 22, 300, 130, 8, BROWN)

    # right wing reaching out with the milk pitcher
    polyline([(520, 620), (606, 566), (648, 540)], 74, INK)
    polyline([(520, 620), (606, 566), (648, 540)], 60, BROWN_D)
    for fy in (0, 1, 2):
        arc(566 + fy * 26, 596 - fy * 20, 26, 18, 320, 120, 8, BROWN)

    # ------------------------------------------------- pitcher + pouring
    # tilted stainless pitcher, spout down toward the mug
    poly([(612, 470), (716, 428), (756, 516), (700, 612), (622, 592),
          (596, 516)], INK)
    poly([(622, 478), (708, 440), (744, 514), (694, 598), (630, 580),
          (608, 518)], (188, 202, 208))
    poly([(622, 478), (708, 440), (722, 478), (640, 522)], (226, 236, 240))
    ellipse(664, 458, 44, 16, WHITE, rot=-0.42)    # milk surface
    arc(612, 528, 34, 44, 110, 290, 13, (140, 156, 164))   # handle
    poly([(712, 432), (764, 472), (732, 508)], INK)        # spout
    poly([(712, 440), (754, 472), (730, 500)], (188, 202, 208))
    # wing tip gripping the pitcher
    ellipse(630, 556, 40, 30, BROWN_D, rot=-0.5)
    # the milk stream
    bez((758, 486), (782, 570), (766, 640), (750, 698), 11, WHITE)
    circle(748, 706, 13, WHITE)

    # ------------------------------------------------------------ the mug
    ellipse(742, 958, 238, 36, (226, 214, 196))    # saucer
    ellipse(742, 950, 238, 36, (244, 234, 216))
    arc(918, 812, 62, 84, -78, 78, 30, INK)        # handle
    arc(918, 812, 62, 84, -78, 78, 18, RED)
    poly([(556, 700), (928, 700), (898, 930), (586, 930)], INK)
    poly([(566, 706), (918, 706), (890, 920), (594, 920)], RED)
    poly([(566, 706), (650, 706), (636, 920), (594, 920)],
         (224, 112, 88))                            # glaze highlight
    heart(742, 826, 44, CREAM, rot=-0.06, squash=0.92, lop=1.15)
    # rim + coffee surface, seen from above-ish
    ellipse(742, 706, 186, 64, INK)
    ellipse(742, 702, 186, 64, CREAM)
    ellipse(742, 702, 164, 52, COFFEE)
    ellipse(742, 700, 150, 45, (122, 74, 44))
    # THE crooked heart: one huge lobe, one tiny, tilted, off-centre
    heart(730, 700, 84, WHITE, rot=0.18, squash=0.55, lop=1.38)
    circle(806, 722, 11, WHITE)                    # stray foam blob
    circle(632, 724, 8, WHITE)
    arc(742, 702, 140, 42, 205, 262, 7, (160, 106, 66))   # crema swirl
    # one steam curl, kept clear of the milk stream
    bez((872, 646), (844, 602), (896, 572), (872, 522), 11, WHITE)
    # coffee beans on the counter
    for bx, by in ((520, 912), (566, 940), (500, 952)):
        ellipse(bx, by, 19, 13, COFFEE, rot=0.6)
        line(bx - 10, by + 8, bx + 10, by - 8, 4, (70, 40, 24))


if __name__ == "__main__":
    draw()
    write_png(os.environ.get("ENTRY_OUTPUT", "/output/entry.png"))

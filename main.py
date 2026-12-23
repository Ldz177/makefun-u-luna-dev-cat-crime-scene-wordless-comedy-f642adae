#!/usr/bin/env python3
"""Cat Crime Scene: Wordless Comedy.

A proud cat sits primly beside a tipped flowerpot, chin up and gaze
averted, while one paw still rests on the pot rim and a trail of soil
and paw prints leads straight back to it.  Pure standard library:
shapes are rasterised at 2x and box-downsampled, then written as PNG
by hand.  No text anywhere in the picture.
"""
import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024               # final size
CW = W * S                 # canvas size

INK = (58, 36, 24)         # warm dark-brown outline
CREAM = (246, 231, 200)
ARCH = (243, 184, 128)
FLOOR = (217, 160, 102)
FLOOR_D = (196, 138, 84)
RUG = (42, 157, 143)
RUG_D = (31, 122, 111)
RUG_L = (94, 190, 175)
CAT = (245, 154, 60)
CAT_D = (214, 116, 36)
CAT_L = (255, 196, 110)
CHEST = (255, 240, 214)
PINK = (244, 143, 160)
PINK_D = (222, 104, 128)
POT = (199, 81, 47)
POT_D = (164, 60, 34)
POT_L = (226, 116, 74)
SOIL = (74, 47, 30)
SOIL_L = (104, 70, 44)
LEAF = (63, 163, 77)
LEAF_D = (44, 128, 58)
LEAF_L = (116, 199, 110)
FLOWER = (244, 114, 182)
FLOWER_C = (255, 209, 102)
SKY = (168, 218, 220)
WHITE = (255, 252, 245)

buf = bytearray(CW * CW * 3)


def _set_span(y, x0, x1, col):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        _set_span(y, int(x0 * S), int(x1 * S), col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    """Filled ellipse, optionally rotated (radians)."""
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
    for y in range(int(cy - exty), int(cy + exty) + 1):
        dy = y - cy
        # solve ( (dx*cr+dy*sr)/rx )^2 + ( (-dx*sr+dy*cr)/ry )^2 = 1
        a = (cr / rx) ** 2 + (sr / ry) ** 2
        b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        c = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x0 = cx + (-b - root) / (2 * a)
        x1 = cx + (-b + root) / (2 * a)
        _set_span(y, int(math.ceil(x0)), int(math.floor(x1)), col)


def poly(points, col):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _set_span(y, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), col)


def disc(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def thick_line(p0, p1, width, col):
    """Capsule stroke from p0 to p1."""
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    steps = max(2, int(length / max(2.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        disc(p0[0] + (p1[0] - p0[0]) * t,
             p0[1] + (p1[1] - p0[1]) * t, width / 2, col)


def stroke_path(points, width, col):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, col)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def arc(cx, cy, rx, ry, a0, a1, width, col, n=36):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
            cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    stroke_path(pts, width, col)


def leaf(cx, cy, length, width, angle, col, vein=True):
    """Pointed leaf shape centred at (cx, cy), pointing along angle."""
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for i in range(21):
        t = i / 20
        along = (t - 0.5) * length
        w = math.sin(math.pi * t) * width / 2
        pts.append((cx + along * ca - w * sa, cy + along * sa + w * ca))
    for i in range(20, -1, -1):
        t = i / 20
        along = (t - 0.5) * length
        w = math.sin(math.pi * t) * width / 2
        pts.append((cx + along * ca + w * sa, cy + along * sa - w * ca))
    poly(pts, INK)
    inner = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for x, y in pts]
    poly(inner, col)
    if vein:
        thick_line((cx - length * 0.36 * ca, cy - length * 0.36 * sa),
                   (cx + length * 0.40 * ca, cy + length * 0.40 * sa),
                   3.5, LEAF_D)


def flower(cx, cy, r, petal=FLOWER):
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        ellipse(cx + r * 0.85 * math.cos(a), cy + r * 0.85 * math.sin(a),
                r * 0.72, r * 0.52, INK, rot=a)
        ellipse(cx + r * 0.85 * math.cos(a), cy + r * 0.85 * math.sin(a),
                r * 0.58, r * 0.40, petal, rot=a)
    disc(cx, cy, r * 0.42, INK)
    disc(cx, cy, r * 0.34, FLOWER_C)


def paw_print(cx, cy, scale, angle, col):
    ca, sa = math.cos(angle), math.sin(angle)

    def place(dx, dy, rx, ry):
        ellipse(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca,
                rx, ry, col, rot=angle)

    place(0, 6 * scale, 13 * scale, 10 * scale)
    for dx, dy in ((-15, -6), (-5, -12), (5, -12), (15, -6)):
        place(dx * scale, dy * scale, 5.5 * scale, 7 * scale)


def soil_blob(cx, cy, rx, ry):
    ellipse(cx, cy, rx, ry, SOIL)
    for dx, dy, r in ((-0.45, -0.3, 0.30), (0.1, -0.45, 0.34),
                      (0.5, -0.15, 0.26), (-0.15, 0.25, 0.30),
                      (0.35, 0.35, 0.22)):
        ellipse(cx + dx * rx, cy + dy * ry, r * rx, r * ry * 0.8, SOIL_L)


# ---------------------------------------------------------------- scene
def draw():
    # wall, arch halo, floor
    rect(0, 0, W, H, CREAM)
    arch_pts = [(120, 880), (120, 300)]
    arch_pts += [(405 + 285 * math.cos(math.pi - i * math.pi / 24),
                  300 - 285 * math.sin(math.pi - i * math.pi / 24) * 0.92)
                 for i in range(25)]
    arch_pts += [(690, 880)]
    poly(arch_pts, ARCH)
    rect(0, 742, W, H, FLOOR)
    rect(0, 742, W, 756, FLOOR_D)
    for i, y in enumerate((800, 862, 930)):
        rect(0, y, W, y + 5, FLOOR_D)
    for x, y in ((180, 756), (560, 806), (880, 756), (330, 868), (760, 936)):
        rect(x, y, x + 5, y + 56, FLOOR_D)

    # round window, top right
    disc(856, 196, 118, INK)
    disc(856, 196, 108, SKY)
    disc(812, 158, 34, FLOWER_C)
    ellipse(884, 238, 58, 24, WHITE)
    ellipse(838, 252, 44, 19, WHITE)
    thick_line((856, 92), (856, 300), 9, INK)
    thick_line((752, 196), (960, 196), 9, INK)

    # rug
    ellipse(512, 856, 452, 128, INK)
    ellipse(512, 856, 442, 120, RUG)
    ellipse(512, 856, 392, 98, RUG_L)
    ellipse(512, 856, 382, 92, RUG)

    # soil spill in the foreground: from the pot mouth to the cat's feet
    soil_blob(700, 852, 168, 56)
    soil_blob(566, 886, 138, 46)
    soil_blob(452, 904, 104, 36)
    soil_blob(782, 806, 104, 48)
    for cx, cy, r in ((636, 820, 14), (588, 856, 11), (706, 888, 13),
                      (512, 858, 10), (788, 862, 11), (420, 876, 9),
                      (660, 792, 10)):
        disc(cx, cy, r, SOIL)
        disc(cx - r * 0.3, cy - r * 0.3, r * 0.45, SOIL_L)
    # guilty paw prints marching away from the pot, across the rug
    paw_print(624, 940, 1.05, -0.45, SOIL)
    paw_print(516, 954, 1.05, -0.85, SOIL)
    paw_print(416, 958, 1.05, -1.15, SOIL)

    # plant sprawled out of the pot, in front of the soil
    stroke_path(bezier((726, 748), (660, 790), (624, 830), (566, 862)), 10, LEAF_D)
    stroke_path(bezier((730, 712), (668, 716), (624, 752), (584, 800)), 10, LEAF_D)
    stroke_path(bezier((738, 784), (700, 836), (664, 866), (616, 892)), 10, LEAF_D)
    leaf(562, 866, 122, 54, 2.85, LEAF)
    leaf(578, 806, 108, 48, -2.7, LEAF_L)
    leaf(622, 902, 96, 42, 3.1, LEAF_D)
    leaf(664, 742, 92, 42, -2.2, LEAF)
    flower(522, 818, 32)
    flower(648, 848, 26)
    # fallen petals
    for cx, cy, a in ((478, 896, 0.6), (700, 918, -0.4), (586, 930, 1.1),
                      (764, 896, 0.2), (382, 922, -0.8), (826, 852, 0.9)):
        ellipse(cx, cy, 18, 11, FLOWER, rot=a)

    # tipped flowerpot, mouth facing the cat
    pot_body = [(726, 580), (950, 634), (950, 792), (726, 844)]
    poly([(x, y) for x, y in pot_body], INK)
    poly([(733, 591), (940, 643), (940, 783), (733, 833)], POT)
    # decorative bands following the taper
    stroke_path([(802, 608), (784, 818)], 14, POT_D)
    stroke_path([(870, 626), (856, 800)], 14, POT_L)
    stroke_path([(928, 640), (918, 786)], 12, POT_D)
    # jagged crack low on the pot (kept abstract, never letter-like)
    stroke_path([(876, 728), (892, 750), (880, 772), (894, 792)], 5, INK)
    stroke_path([(892, 750), (908, 744)], 5, INK)
    # rim + dark mouth full of soil
    ellipse(726, 712, 52, 140, INK)
    ellipse(726, 712, 44, 132, POT_L)
    ellipse(721, 712, 32, 112, SOIL)
    ellipse(714, 658, 18, 40, SOIL_L)
    ellipse(716, 768, 17, 36, SOIL_L)
    # shards
    poly([(660, 934), (714, 914), (724, 948)], INK)
    poly([(667, 932), (710, 920), (716, 943)], POT)
    poly([(800, 936), (846, 918), (856, 950)], INK)
    poly([(807, 934), (843, 926), (848, 944)], POT_L)

    # ------------------------------------------------------------ cat
    # tail curled around the left side and across the front, tip in soil
    tail = bezier((250, 760), (128, 822), (138, 922), (252, 948))
    stroke_path(tail, 58, INK)
    stroke_path(tail, 46, CAT)
    for t in (0.22, 0.48, 0.72):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        thick_line((x - 16, y - 14), (x + 16, y + 14), 14, CAT_D)
    ellipse(262, 946, 30, 21, SOIL)

    # haunches + pear body
    ellipse(268, 782, 96, 118, INK, rot=0.35)
    ellipse(268, 782, 86, 108, CAT, rot=0.35)
    ellipse(542, 782, 96, 118, INK, rot=-0.35)
    ellipse(542, 782, 86, 108, CAT, rot=-0.35)
    body = []
    for i in range(49):
        a = i / 48 * 2 * math.pi
        widen = 1 + 0.16 * max(0.0, math.sin(a))
        body.append((405 + 196 * widen * math.cos(a),
                     640 + 252 * math.sin(a)))
    poly(body, INK)
    poly([(405 + (x - 405) * 0.955, 640 + (y - 640) * 0.965) for x, y in body], CAT)
    # the guilty front leg reaches out to the pot; its shoulder is then
    # covered by the chest bib so the leg grows out of the body
    thick_line((452, 560), (704, 626), 76, INK)
    thick_line((452, 560), (704, 626), 62, CAT)
    thick_line((574, 578), (584, 622), 15, CAT_D)
    thick_line((642, 598), (650, 642), 15, CAT_D)
    # chest bib
    ellipse(398, 640, 100, 166, CHEST)
    # stripes hugging the haunches
    for sx, sy, ex, ey in ((238, 700, 282, 726), (232, 772, 278, 792),
                           (572, 700, 528, 726)):
        thick_line((sx, sy), (ex, ey), 15, CAT_D)

    # hind feet splayed at the base
    for fx, rot in ((258, 0.5), (552, -0.5)):
        ellipse(fx, 902, 74, 38, INK, rot=rot)
        ellipse(fx, 902, 64, 30, CAT_L, rot=rot)
        for d in (-26, 0, 26):
            thick_line((fx + d, 884), (fx + d, 902), 5, INK)

    # one front leg planted straight and prim
    thick_line((352, 660), (352, 876), 76, INK)
    thick_line((352, 660), (352, 876), 62, CAT)
    ellipse(352, 896, 52, 34, INK)
    ellipse(352, 896, 43, 26, CAT_L)
    for d in (-20, 0, 20):
        thick_line((352 + d, 880), (352 + d, 898), 5, INK)
    # soil smudge on the planted paw
    ellipse(330, 908, 18, 10, SOIL)

    # guilty paw draped over the top of the pot rim
    ellipse(720, 624, 58, 44, INK, rot=0.3)
    ellipse(720, 624, 49, 36, CAT_L, rot=0.3)
    for d in (-26, 0, 26):
        thick_line((720 + d, 602), (724 + d, 626), 5, INK)
    ellipse(744, 646, 21, 13, SOIL)          # dirt on the guilty paw
    disc(752, 630, 9, SOIL)

    # ears
    poly([(262, 268), (238, 118), (372, 196)], INK)
    poly([(274, 252), (258, 146), (352, 202)], CAT)
    poly([(292, 238), (284, 176), (336, 208)], PINK)
    poly([(548, 268), (572, 118), (438, 196)], INK)
    poly([(536, 252), (552, 146), (458, 202)], CAT)
    poly([(518, 238), (526, 176), (474, 208)], PINK)

    # head, chin high
    ellipse(405, 348, 198, 172, INK)
    ellipse(405, 348, 188, 162, CAT)
    ellipse(405, 428, 104, 74, CHEST)        # muzzle / chin patch
    # forehead stripes
    for dx in (-64, 0, 64):
        thick_line((405 + dx, 196), (405 + dx, 240), 15, CAT_D)
    # cheek blush, tucked inside the face
    ellipse(282, 414, 28, 16, PINK)
    ellipse(528, 414, 28, 16, PINK)

    # half-lidded eyes, gaze averted up and away from the pot
    for ex in (322, 488):
        ellipse(ex, 342, 43, 37, INK)
        ellipse(ex, 342, 36, 30, WHITE)
        disc(ex - 15, 352, 14, INK)          # pupil glancing away, low
        disc(ex - 20, 346, 5, WHITE)
        # heavy proud eyelid sliding down over the top of the eye
        ellipse(ex, 314, 42, 24, CAT)
        arc(ex, 322, 41, 26, math.pi * 0.08, math.pi * 0.92, 7, INK)
    # raised brows
    arc(322, 282, 38, 20, math.pi * 1.18, math.pi * 1.82, 8, INK)
    arc(488, 282, 38, 20, math.pi * 1.18, math.pi * 1.82, 8, INK)

    # nose + smug little mouth
    poly([(388, 398), (422, 398), (405, 420)], PINK_D)
    stroke_path(bezier((405, 420), (404, 436), (386, 444), (368, 436)), 6, INK)
    stroke_path(bezier((405, 420), (408, 438), (428, 446), (448, 434)), 6, INK)
    # whiskers
    for wy, tilt in ((404, -14), (426, 2), (448, 18)):
        thick_line((300, wy), (196, wy + tilt), 5, INK)
        thick_line((510, wy), (614, wy + tilt), 5, INK)

    # a leaf landed on its head; it has not noticed
    leaf(486, 176, 128, 56, -0.55, LEAF_L)
    thick_line((438, 202), (414, 226), 6, LEAF_D)

    # foreground evidence, drawn last so nothing hides it: a sprig flung
    # toward the cat, soil smeared in front of its feet, fresh paw prints
    stroke_path(bezier((728, 772), (676, 828), (636, 862), (584, 892)), 10, LEAF_D)
    leaf(576, 898, 116, 50, 2.95, LEAF)
    leaf(646, 838, 96, 44, -2.85, LEAF_L)
    flower(606, 922, 27)
    soil_blob(724, 920, 118, 34)
    paw_print(652, 958, 1.05, -0.5, SOIL)
    paw_print(540, 968, 1.05, -0.9, SOIL)


def downsample():
    out = bytearray(W * H * 3)
    row = CW * 3
    for y in range(H):
        top = (2 * y) * row
        bot = top + row
        o = y * W * 3
        for x in range(W):
            i = top + x * 6
            j = bot + x * 6
            out[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            out[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            out[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    draw()
    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    try:
        write_png(out_path, downsample())
    except OSError:
        write_png(os.path.join(os.getcwd(), "entry.png"), downsample())


if __name__ == "__main__":
    main()

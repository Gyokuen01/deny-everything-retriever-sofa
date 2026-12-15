#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, no regrets.

Pure-stdlib procedural editorial cartoon. Draws at 2x and box-downsamples
to a deterministic 1024x1024 PNG at /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = 1024 * S
H = 1024 * S
BUF = bytearray(W * H * 3)

INK = (43, 33, 24)
WALL = (246, 231, 197)
WALL_SHADE = (238, 216, 172)
FLOOR = (178, 124, 76)
FLOOR_DARK = (148, 98, 58)
RUG = (178, 74, 58)
RUG_RING = (240, 205, 150)
SOFA = (38, 116, 116)
SOFA_DARK = (26, 84, 90)
SOFA_LIGHT = (66, 150, 146)
SOFA_DEEP = (18, 58, 64)
FLAP = (214, 164, 90)
GOLD = (224, 166, 74)
GOLD_DARK = (188, 124, 48)
GOLD_DEEP = (160, 100, 38)
CREAM = (252, 235, 196)
CHEST = (250, 226, 170)
NOSE = (54, 38, 32)
COLLAR = (196, 52, 48)
TAG = (244, 196, 84)
FLUFF = (255, 253, 246)
FLUFF_SHADE = (213, 225, 233)
WHITE = (255, 255, 252)
PINK = (226, 140, 130)


def px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        BUF[i:i + 3] = bytes(color)


def span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    BUF[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        span(y, int(x0 * S), int(x1 * S), color)


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, int(cx - dx), int(cx + dx), color)


def ellipse_o(cx, cy, rx, ry, color, outline=INK, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, outline)
    ellipse(cx, cy, rx, ry, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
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
            span(y, int(nodes[i]), int(nodes[i + 1]), color)


def capsule(x0, y0, x1, y1, width, color):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
    circle(x0, y0, width / 2, color)
    circle(x1, y1, width / 2, color)


def stroke(points, width, color, closed=False):
    pts = list(points)
    if closed:
        pts.append(pts[0])
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, color)


def polygon_o(points, color, outline=INK, ow=9):
    polygon(points, color)
    stroke(points, ow, outline, closed=True)


def arc(cx, cy, rx, ry, a0, a1, width, color, steps=40):
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, width, color)


def rot_ellipse_pts(cx, cy, rx, ry, deg, steps=44):
    a = math.radians(deg)
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                    cy + ex * math.sin(a) + ey * math.cos(a)))
    return pts


def rounded_rect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color)


def rounded_rect_o(x0, y0, x1, y1, r, color, outline=INK, ow=5):
    rounded_rect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
    rounded_rect(x0, y0, x1, y1, r, color)


class Rng:
    def __init__(self, seed):
        self.state = seed

    def next(self):
        self.state = (self.state * 1103515245 + 12345) % 2147483648
        return self.state / 2147483648


def fluff_puff(cx, cy, r, seed, outline=True):
    """One cloud-like wad of cushion stuffing."""
    rng = Rng(seed)
    bumps = []
    count = 9
    for i in range(count):
        a = 2 * math.pi * i / count
        d = r * (0.52 + 0.30 * rng.next())
        bumps.append((cx + d * math.cos(a), cy + d * 0.78 * math.sin(a),
                      r * (0.42 + 0.22 * rng.next())))
    if outline:
        for bx, by, br in bumps:
            circle(bx, by + 3, br + 3.5, INK)
        circle(cx, cy + 3, r * 0.72 + 3.5, INK)
    for bx, by, br in bumps:
        circle(bx, by + br * 0.34, br * 0.92, FLUFF_SHADE)
    for bx, by, br in bumps:
        circle(bx, by, br, FLUFF)
    circle(cx, cy, r * 0.72, FLUFF)


def fluff_drift(cx, cy, rx, ry, seed, puffs=13):
    rng = Rng(seed)
    for i in range(puffs):
        a = rng.next() * 2 * math.pi
        d = math.sqrt(rng.next())
        x = cx + rx * d * math.cos(a)
        y = cy + ry * d * math.sin(a)
        fluff_puff(x, y, 20 + 30 * rng.next(), seed + i * 977)


GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    " ": ("00000",) * 7,
}


def text(cx, cy, line, cell, color):
    width = len(line) * 6 * cell - cell
    x = cx - width / 2
    for ch in line:
        glyph = GLYPHS[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    rect(x + col * cell, cy + row * cell,
                         x + (col + 1) * cell - 1, cy + (row + 1) * cell - 1, color)
        x += 6 * cell


def room():
    rect(0, 0, 1024, 770, WALL)
    for i in range(6):  # soft wallpaper stripes
        rect(60 + i * 170, 0, 118 + i * 170, 770, WALL_SHADE)
    rect(0, 748, 1024, 782, (255, 248, 228))
    stroke([(0, 748), (1024, 748)], 5, INK)
    rect(0, 782, 1024, 1024, FLOOR)
    for i in range(5):
        y = 818 + i * 46
        stroke([(0, y), (1024, y - 8)], 4, FLOOR_DARK)
    for x in (140, 420, 700, 930):
        stroke([(x, 786), (x - 26, 1024)], 4, FLOOR_DARK)
    ellipse_o(512, 918, 438, 92, RUG, ow=5)
    ellipse(512, 918, 372, 68, RUG_RING)
    ellipse(512, 918, 318, 52, RUG)
    # crooked picture, knocked by the blast
    frame = [(66, 104), (252, 76), (282, 258), (96, 288)]
    polygon_o(frame, (120, 82, 52), ow=10)
    inner = [(88, 122), (236, 98), (262, 240), (112, 264)]
    polygon(inner, (168, 208, 210))
    circle(150, 152, 26, TAG)
    polygon([(96, 262), (168, 176), (214, 232), (242, 198), (260, 240)], SOFA_DARK)
    stroke([(252, 76), (300, 44)], 4, INK)
    fluff_puff(292, 300, 26, 4242)


def sofa():
    # legs
    for x in (168, 828):
        polygon_o([(x, 792), (x + 34, 792), (x + 26, 852), (x + 6, 852)], (110, 72, 44), ow=7)
    # backrest
    rounded_rect_o(118, 356, 906, 676, 58, SOFA, ow=6)
    rounded_rect(150, 386, 496, 620, 42, SOFA_LIGHT)
    rounded_rect(528, 386, 874, 620, 42, SOFA_LIGHT)
    stroke([(512, 392), (512, 614)], 7, SOFA_DARK)
    for cx in (322, 702):
        for cy in (452, 540):
            circle(cx, cy, 11, SOFA_DARK)
            circle(cx - 3, cy - 3, 4, SOFA_LIGHT)
    # seat base front
    rounded_rect_o(140, 636, 884, 806, 34, SOFA_DARK, ow=6)
    # surviving side cushions
    rounded_rect_o(168, 590, 356, 700, 30, SOFA_LIGHT, ow=6)
    rounded_rect_o(668, 590, 856, 700, 30, SOFA_LIGHT, ow=6)
    stroke([(182, 646), (342, 646)], 5, SOFA_DARK)
    stroke([(682, 646), (842, 646)], 5, SOFA_DARK)
    # the exploded middle cushion: dark torn cavity
    tear = [(348, 616), (402, 586), (452, 622), (512, 584), (574, 620),
            (626, 588), (678, 618), (664, 706), (596, 734), (512, 712),
            (428, 736), (360, 704)]
    polygon_o(tear, SOFA_DEEP, ow=9)
    # burst fabric flaps curling outward
    polygon_o([(356, 624), (286, 566), (330, 668), (386, 690)], SOFA, ow=8)
    polygon_o([(356, 624), (306, 584), (338, 650)], FLAP, ow=6)
    polygon_o([(668, 624), (742, 560), (700, 672), (640, 692)], SOFA, ow=8)
    polygon_o([(668, 624), (724, 582), (692, 652)], FLAP, ow=6)
    polygon_o([(452, 600), (512, 516), (560, 606), (506, 636)], SOFA, ow=8)
    polygon_o([(486, 594), (514, 540), (540, 600)], FLAP, ow=6)
    # arms with rolled tops
    rounded_rect_o(72, 486, 214, 792, 46, SOFA, ow=6)
    rounded_rect_o(810, 486, 952, 792, 46, SOFA, ow=6)
    ellipse_o(143, 492, 76, 52, SOFA_LIGHT, ow=6)
    ellipse_o(881, 492, 76, 52, SOFA_LIGHT, ow=6)
    arc(143, 492, 42, 28, 0, 360, 6, SOFA_DARK, 40)
    arc(881, 492, 42, 28, 0, 360, 6, SOFA_DARK, 40)
    fluff_puff(150, 452, 36, 777)
    fluff_puff(884, 448, 32, 888)
    # the two torn halves of the middle cushion, peeled open either side
    # of the dog so the burst seam reads even with him sitting in it
    left_half = [(214, 566), (330, 540), (372, 596), (336, 622), (384, 656),
                 (340, 690), (378, 724), (300, 756), (222, 730), (196, 644)]
    polygon_o(left_half, SOFA_LIGHT, ow=9)
    polygon([(330, 556), (366, 598), (334, 622), (376, 654), (338, 688),
             (368, 718), (306, 742), (322, 650)], FLAP)
    right_half = [(810, 566), (694, 540), (652, 596), (688, 622), (640, 656),
                  (684, 690), (646, 724), (724, 756), (802, 730), (828, 644)]
    polygon_o(right_half, SOFA_LIGHT, ow=9)
    polygon([(694, 556), (658, 598), (690, 622), (648, 654), (686, 688),
             (656, 718), (718, 742), (702, 650)], FLAP)
    # a sprung coil poking out of the wreckage
    coil = [(700, 700), (736, 676), (706, 652), (744, 630), (716, 606)]
    stroke(coil, 13, INK)
    stroke(coil, 7, (196, 204, 212))
    # stuffing mound the dog has claimed as a throne
    fluff_drift(512, 682, 235, 62, 12345, puffs=17)
    fluff_puff(300, 640, 44, 5150)
    fluff_puff(724, 636, 44, 6160)


def dog():
    # feathered tail sweeping low out the right side, fluff stuck to it
    tail = [(648, 700), (756, 730), (846, 706), (884, 648)]
    stroke(tail, 62, INK)
    stroke(tail, 48, GOLD_DARK)
    stroke([(826, 694), (884, 648)], 42, CREAM)
    fluff_puff(884, 640, 28, 999)
    # haunches spread wide, planted in the wreckage
    ellipse_o(512, 664, 218, 118, GOLD, ow=6)
    ellipse(512, 640, 196, 96, GOLD)
    # splayed hind paws with toe beans
    for cx, flip in ((322, -1), (702, 1)):
        paw = rot_ellipse_pts(cx, 736, 74, 44, flip * -18)
        polygon_o(paw, CREAM, ow=8)
        ellipse(cx, 748, 24, 15, PINK)
        for dx in (-34, 0, 34):
            circle(cx + dx, 720, 9, PINK)
    # proud upright chest
    chest = [(404, 690), (420, 486), (462, 420), (562, 420),
             (604, 486), (620, 690), (560, 724), (464, 724)]
    polygon_o(chest, GOLD, ow=9)
    blaze = [(458, 452), (512, 486), (566, 452), (578, 596),
             (544, 562), (512, 612), (480, 562), (446, 596)]
    polygon(blaze, CHEST)
    # front legs ramrod straight, paws pressed into fluff
    for cx in (444, 580):
        rounded_rect_o(cx - 42, 552, cx + 42, 712, 34, GOLD, ow=6)
        ellipse_o(cx, 722, 58, 36, CREAM, ow=6)
        stroke([(cx - 19, 734), (cx - 19, 750)], 5, GOLD_DEEP)
        stroke([(cx + 19, 734), (cx + 19, 750)], 5, GOLD_DEEP)
    # floppy retriever ears, ending at the jaw
    for cx, deg in ((368, 16), (656, -16)):
        ear = rot_ellipse_pts(cx, 338, 70, 108, deg)
        polygon_o(ear, GOLD_DARK, ow=9)
        inner = rot_ellipse_pts(cx, 350, 38, 74, deg)
        polygon(inner, GOLD_DEEP)
    # head held high
    ellipse_o(512, 302, 162, 140, GOLD, ow=6)
    ellipse(512, 268, 128, 104, (232, 180, 92))
    # cheek ruffs
    for cx in (386, 638):
        fluff_like = [(cx, 330), (cx - 34, 392), (cx + 6, 384),
                      (cx - 20, 438), (cx + 34, 414), (cx + 30, 348)]
        polygon(fluff_like, GOLD)
    # muzzle
    ellipse_o(512, 382, 92, 66, CREAM, ow=5)
    ellipse(512, 362, 74, 46, (255, 244, 214))
    # nose
    ellipse_o(512, 350, 44, 31, NOSE, ow=4)
    ellipse(496, 340, 15, 9, (122, 96, 88))
    circle(494, 356, 7, INK)
    circle(530, 356, 7, INK)
    # philtrum and the smug asymmetric smirk
    stroke([(512, 380), (512, 404)], 6, INK)
    arc(478, 398, 36, 24, 8, 118, 7, INK, 24)
    arc(548, 396, 40, 26, 52, 176, 8, INK, 24)
    circle(588, 384, 6, INK)  # smirk dimple, deeply unbothered
    # half-lidded side-eye: pupils glance away from the crime scene
    for cx in (448, 576):
        ellipse_o(cx, 292, 37, 30, WHITE, ow=5)
        circle(cx - 15, 298, 13, INK)
        circle(cx - 19, 293, 4.5, WHITE)
        # heavy innocent eyelid
        lid = [(cx - 40, 284), (cx - 18, 262), (cx + 20, 260), (cx + 40, 282),
               (cx + 22, 276), (cx - 20, 278)]
        polygon(lid, GOLD)
        arc(cx, 284, 39, 24, 182, 358, 8, INK, 28)
    # raised innocent brows, one higher than the other
    arc(448, 244, 38, 22, 200, 340, 10, GOLD_DEEP, 28)
    arc(576, 232, 38, 22, 200, 340, 10, GOLD_DEEP, 28)
    # one forehead wrinkle of a dog concentrating on innocence
    arc(512, 212, 46, 24, 210, 330, 6, GOLD_DEEP, 28)
    # collar and tag
    arc(512, 428, 96, 62, 18, 162, 30, INK, 36)
    arc(512, 428, 96, 62, 18, 162, 20, COLLAR, 36)
    circle(512, 502, 27, INK)
    circle(512, 502, 22, TAG)
    ellipse(512, 508, 10, 8, GOLD_DEEP)
    for dx, dy in ((-13, -6), (-5, -12), (5, -12), (13, -6)):
        circle(512 + dx, 502 + dy, 4.5, GOLD_DEEP)
    # evidence stuck to the suspect: fluff hat, ear wad, chest wad
    fluff_puff(438, 176, 52, 31337)
    fluff_puff(650, 300, 30, 2718)
    fluff_puff(596, 560, 34, 1618)
    fluff_puff(578, 402, 20, 1414)


def aftermath():
    # torn cushion flaps spilling stuffing in front of the haunches,
    # so the burst seam stays visible around the dog
    polygon_o([(196, 684), (306, 652), (288, 710), (322, 744), (244, 780), (192, 738)], SOFA, ow=8)
    polygon([(278, 676), (294, 708), (262, 724), (292, 746), (250, 760)], FLAP)
    polygon_o([(828, 684), (718, 652), (736, 710), (702, 744), (780, 780), (832, 738)], SOFA, ow=8)
    polygon([(746, 676), (730, 708), (762, 724), (732, 746), (774, 760)], FLAP)
    fluff_puff(268, 712, 38, 7171)
    fluff_puff(756, 712, 38, 8181)
    # a sprung coil poking out of the fluff at the dog's feet
    coil = [(496, 806), (530, 784), (500, 762), (536, 742), (508, 720)]
    stroke(coil, 13, INK)
    stroke(coil, 7, (196, 204, 212))
    # airborne fluff, still settling
    spots = [(250, 300, 34), (330, 190, 26), (700, 210, 30), (790, 330, 38),
             (180, 430, 28), (860, 430, 26), (420, 110, 24), (620, 96, 28),
             (120, 620, 34), (910, 640, 36), (290, 520, 24), (740, 520, 24)]
    for i, (x, y, r) in enumerate(spots):
        fluff_puff(x, y, r, 5000 + i * 631)
    # floor drifts and a torn cushion corner
    fluff_drift(238, 862, 150, 40, 24680, puffs=11)
    fluff_drift(792, 868, 150, 40, 13579, puffs=11)
    fluff_drift(512, 806, 240, 34, 11223, puffs=10)
    polygon_o([(812, 806), (902, 776), (924, 842), (838, 866)], SOFA, ow=8)
    polygon([(838, 812), (896, 792), (908, 834)], FLAP)
    fluff_puff(872, 812, 34, 60606)
    # guilty paw prints trailing through the fluff
    for cx, cy, flip in ((352, 884, 1), (428, 916, -1), (612, 916, 1), (688, 884, -1)):
        ellipse(cx, cy, 17, 13, FLUFF_SHADE)
        for dx in (-20, -7, 7, 20):
            circle(cx + dx, cy - 18, 6.5, FLUFF_SHADE)


def speech():
    # bubble tail first, then the bubble
    polygon_o([(660, 200), (632, 372), (716, 216)], WHITE, ow=8)
    rounded_rect_o(598, 34, 990, 216, 52, WHITE, ow=6)
    polygon([(652, 194), (716, 200), (684, 150)], WHITE)
    text(794, 56, "I HAVE NO IDEA", 4.3, INK)
    text(794, 104, "HOW THIS", 4.3, INK)
    text(794, 152, "HAPPENED.", 4.3, INK)


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (BUF[i0] + BUF[i0 + 3] + BUF[i1] + BUF[i1 + 3] + 2) // 4
            out[j + 1] = (BUF[i0 + 1] + BUF[i0 + 4] + BUF[i1 + 1] + BUF[i1 + 4] + 2) // 4
            out[j + 2] = (BUF[i0 + 2] + BUF[i0 + 5] + BUF[i1 + 2] + BUF[i1 + 5] + 2) // 4
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    room()
    sofa()
    dog()
    aftermath()
    speech()
    # editorial frame line
    stroke([(14, 14), (1010, 14), (1010, 1010), (14, 1010)], 7, INK, closed=True)
    data = png_bytes(downsample())
    target = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()

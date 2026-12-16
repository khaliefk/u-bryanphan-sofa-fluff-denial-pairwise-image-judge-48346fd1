#!/usr/bin/env python3
"""Sofa Fluff Denial: a golden retriever, one exploded cushion, zero remorse.

Pure standard library. The scene is drawn with analytic shapes on a
2048x2048 supersampled buffer, box-downsampled to 1024x1024 for clean
anti-aliased edges, and written with a small hand-rolled PNG encoder.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW = W * SS
SH = H * SS

# Palette: deep teal sofa and warm wall so the golden dog and the white
# fluff both pop at thumbnail size.
INK = (58, 36, 24)
WALL_TOP = (250, 231, 199)
WALL_BOT = (240, 203, 158)
FLOOR = (176, 101, 66)
FLOOR_DARK = (148, 80, 50)
RUG = (150, 52, 58)
RUG_EDGE = (232, 190, 130)
SOFA = (22, 105, 122)
SOFA_LIGHT = (35, 133, 150)
SOFA_DARK = (13, 74, 90)
SOFA_SEAT = (27, 119, 138)
GOLD = (232, 164, 76)
GOLD_LIGHT = (247, 196, 110)
GOLD_DARK = (196, 122, 45)
GOLD_DEEP = (164, 94, 34)
CREAM = (253, 238, 205)
CREAM_SHADOW = (240, 214, 168)
NOSE = (66, 38, 32)
PINK = (244, 160, 140)
FLUFF = (255, 253, 248)
FLUFF_SHADE = (214, 226, 232)
FLUFF_LINE = (168, 188, 198)
NAVY = (30, 48, 74)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.buf = bytearray(SW * SH * 3)

    def _set(self, x, y, color):
        if 0 <= x < SW and 0 <= y < SH:
            i = (y * SW + x) * 3
            self.buf[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        x, y = int(x * SS), int(y * SS)
        if 0 <= x < SW and 0 <= y < SH:
            i = (y * SW + x) * 3
            for k in range(3):
                self.buf[i + k] = int(self.buf[i + k] * (1 - alpha) + color[k] * alpha)

    # -- filled shapes -------------------------------------------------
    def rect(self, x0, y0, x1, y1, top, bottom=None):
        bottom = bottom or top
        xa, xb = int(x0 * SS), int(x1 * SS)
        ya, yb = int(y0 * SS), int(y1 * SS)
        for y in range(max(0, ya), min(SH, yb)):
            t = (y - ya) / max(1, yb - ya)
            row = bytes(lerp(top, bottom, t)) * max(0, xb - xa)
            i = (y * SW + xa) * 3
            self.buf[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, top, bottom=None, outline=None, ow=5):
        bottom = bottom or top
        xa, xb = int((cx - rx) * SS), int((cx + rx) * SS) + 1
        ya, yb = int((cy - ry) * SS), int((cy + ry) * SS) + 1
        for y in range(max(0, ya), min(SH, yb)):
            dy = (y / SS - cy) / ry
            if abs(dy) >= 1:
                continue
            half = rx * math.sqrt(1 - dy * dy)
            color = lerp(top, bottom, (dy + 1) / 2)
            xs, xe = int((cx - half) * SS), int((cx + half) * SS)
            row = bytes(color) * max(0, xe - xs)
            i = (y * SW + xs) * 3
            self.buf[i:i + len(row)] = row
        if outline:
            pts = [(cx + rx * math.cos(a), cy + ry * math.sin(a))
                   for a in [i * math.pi / 72 for i in range(145)]]
            self.polyline(pts, outline, ow)

    def rounded_rect(self, x0, y0, x1, y1, r, top, bottom=None,
                     outline=None, ow=5):
        bottom = bottom or top
        xa, xb = int(x0 * SS), int(x1 * SS)
        ya, yb = int(y0 * SS), int(y1 * SS)
        for y in range(max(0, ya), min(SH, yb)):
            yy = y / SS
            inset = 0.0
            if yy < y0 + r:
                d = (y0 + r) - yy
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif yy > y1 - r:
                d = yy - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            color = lerp(top, bottom, (yy - y0) / max(1.0, y1 - y0))
            xs, xe = int((x0 + inset) * SS), int((x1 - inset) * SS)
            row = bytes(color) * max(0, xe - xs)
            i = (y * SW + xs) * 3
            self.buf[i:i + len(row)] = row
        if outline:
            pts = []
            for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                               (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
                for i in range(19):
                    a = math.radians(a0 + i * 5)
                    pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            pts.append(pts[0])
            self.polyline(pts, outline, ow)

    def polygon(self, pts, top, bottom=None, outline=None, ow=5):
        bottom = bottom or top
        ys = [p[1] for p in pts]
        y0, y1 = min(ys), max(ys)
        n = len(pts)
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            nodes = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            color = lerp(top, bottom, (y - y0) / max(1.0, y1 - y0))
            for i in range(0, len(nodes) - 1, 2):
                xs, xe = int(nodes[i] * SS), int(nodes[i + 1] * SS)
                xs, xe = max(0, xs), min(SW, xe)
                if xe > xs:
                    row = bytes(color) * (xe - xs)
                    j = (yy * SW + xs) * 3
                    self.buf[j:j + len(row)] = row
        if outline:
            self.polyline(list(pts) + [pts[0]], outline, ow)

    # -- strokes -------------------------------------------------------
    def capsule(self, p, q, color, width):
        r = width / 2
        xa = int((min(p[0], q[0]) - r) * SS)
        xb = int((max(p[0], q[0]) + r) * SS) + 1
        ya = int((min(p[1], q[1]) - r) * SS)
        yb = int((max(p[1], q[1]) + r) * SS) + 1
        dx, dy = q[0] - p[0], q[1] - p[1]
        length2 = dx * dx + dy * dy or 1.0
        for y in range(max(0, ya), min(SH, yb)):
            yy = y / SS
            for x in range(max(0, xa), min(SW, xb)):
                xx = x / SS
                t = max(0.0, min(1.0, ((xx - p[0]) * dx + (yy - p[1]) * dy) / length2))
                ddx, ddy = xx - (p[0] + t * dx), yy - (p[1] + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    self._set(x, y, color)

    def polyline(self, pts, color, width):
        for i in range(len(pts) - 1):
            self.capsule(pts[i], pts[i + 1], color, width)

    def arc(self, cx, cy, rx, ry, a0, a1, color, width, steps=40):
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, color, width)


def bezier(p0, p1, p2, p3, steps=36):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def blob(cv, outline_pts, top, bottom, ow=6):
    """Fill a closed bezier outline (list of point runs) with an ink edge."""
    pts = []
    for run in outline_pts:
        pts.extend(run[:-1])
    cv.polygon(pts, top, bottom)
    cv.polyline(pts + [pts[0]], INK, ow)
    return pts


def cloud(cv, cx, cy, r, seed=0, shade=True):
    """One puff of cushion stuffing: overlapping lobes, cool underside."""
    rnd = random.Random(seed)
    lobes = [(0, 0, 0.62), (-0.55, 0.12, 0.45), (0.55, 0.12, 0.45),
             (-0.3, -0.32, 0.42), (0.32, -0.3, 0.4), (0, 0.3, 0.5)]
    if shade:
        for dx, dy, s in lobes:
            cv.ellipse(cx + dx * r, cy + dy * r + r * 0.16, r * s, r * s * 0.82,
                       FLUFF_SHADE)
    for dx, dy, s in lobes:
        cv.ellipse(cx + dx * r, cy + dy * r, r * s, r * s * 0.82, FLUFF)
    # a couple of inner curls so it reads as stuffing, not a speech bubble
    for _ in range(2):
        ax = cx + rnd.uniform(-0.4, 0.4) * r
        ay = cy + rnd.uniform(-0.1, 0.3) * r
        cv.arc(ax, ay, r * 0.16, r * 0.1, 205, 330, FLUFF_LINE, max(2.0, r * 0.045))


def fur_strokes(cv, cx, cy, rx, ry, count, color, seed, downward=True):
    rnd = random.Random(seed)
    placed = 0
    while placed < count:
        x = cx + rnd.uniform(-rx, rx)
        y = cy + rnd.uniform(-ry, ry)
        if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 0.92:
            continue
        ln = rnd.uniform(16, 34)
        sway = rnd.uniform(-7, 7)
        direction = 1 if downward else -1
        mid = (x + sway, y + direction * ln * 0.55)
        end = (x + sway * 1.6, y + direction * ln)
        cv.polyline([(x, y), mid, end], color, 3.2)
        placed += 1


# Stroke glyphs on a unit grid, for the speech bubble.
GLYPHS = {
    "W": [[(0, 0), (0.22, 1), (0.5, 0.35), (0.78, 1), (1, 0)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, 0.5), (1, 0.5)]],
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.62), (0.76, 0.62)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "C": [[(0.95, 0.18), (0.6, 0), (0.25, 0.08), (0.02, 0.4),
           (0.02, 0.62), (0.25, 0.94), (0.6, 1), (0.95, 0.82)]],
    "U": [[(0.05, 0), (0.05, 0.72), (0.25, 0.97), (0.75, 0.97),
           (0.95, 0.72), (0.95, 0)]],
    "S": [[(0.92, 0.16), (0.55, 0), (0.18, 0.1), (0.08, 0.34),
           (0.3, 0.5), (0.72, 0.56), (0.92, 0.72), (0.78, 0.95),
           (0.4, 1), (0.08, 0.86)]],
    "I": [[(0.5, 0), (0.5, 1)], [(0.18, 0), (0.82, 0)], [(0.18, 1), (0.82, 1)]],
    "O": [[(0.5, 0), (0.85, 0.1), (1, 0.5), (0.85, 0.9), (0.5, 1),
           (0.15, 0.9), (0, 0.5), (0.15, 0.1), (0.5, 0)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "?": [[(0.15, 0.22), (0.4, 0), (0.75, 0.05), (0.88, 0.3),
           (0.7, 0.52), (0.5, 0.62), (0.5, 0.74)]],
}


def draw_text(cv, text, cx, cy, size, color, width=7):
    advance = size * 0.78
    total = advance * len(text) - size * 0.22
    x = cx - total / 2
    for ch in text:
        if ch == " ":
            x += advance
            continue
        for run in GLYPHS[ch]:
            pts = [(x + gx * size * 0.56, cy - size / 2 + gy * size)
                   for gx, gy in run]
            cv.polyline(pts, color, width)
        if ch == "?":
            cv.ellipse(x + size * 0.28, cy + size * 0.46, width * 0.62,
                       width * 0.62, color)
        x += advance


def draw_scene(cv):
    # ---- room -------------------------------------------------------
    cv.rect(0, 0, W, 790, WALL_TOP, WALL_BOT)
    cv.rect(0, 790, W, H, FLOOR, FLOOR_DARK)
    for i in range(6):  # floor boards
        y = 818 + i * 38
        cv.polyline([(0, y), (W, y)], FLOOR_DARK, 3)
    for x in (140, 420, 700, 940):
        cv.polyline([(x, 790), (x - 60, H)], FLOOR_DARK, 3)
    cv.rect(0, 778, W, 794, (214, 168, 120))          # skirting board
    # soft spotlight behind the dog
    for r, a in ((430, 0.10), (350, 0.10), (275, 0.10)):
        for yy in range(int(500 - r), int(500 + r), 2):
            half = math.sqrt(max(0, r * r - (yy - 500) ** 2))
            for xx in range(int(512 - half), int(512 + half), 2):
                cv.blend(xx, yy, (255, 248, 225), a)

    # crooked picture frame, knocked askew in the incident
    frame = [(84, 96), (322, 66), (348, 252), (108, 284)]
    cv.polygon(frame, (120, 76, 44), outline=INK, ow=5)
    inner = [(108, 116), (306, 90), (326, 234), (128, 260)]
    cv.polygon(inner, (168, 214, 226))
    cv.polygon([(128, 260), (200, 168), (258, 226), (292, 188), (326, 234)],
               (96, 156, 110))
    cv.ellipse(272, 128, 24, 24, (250, 205, 90))
    # paw print on the wall beside it: evidence
    for dx, dy, r in ((0, 0, 17), (-26, -22, 10), (-9, -32, 10),
                      (10, -32, 10), (27, -20, 10)):
        cv.ellipse(418 + dx, 150 + dy, r, r * 1.25, (196, 150, 104))

    # rug
    cv.ellipse(512, 928, 452, 108, RUG, (124, 42, 50), outline=INK, ow=5)
    cv.ellipse(512, 928, 408, 88, RUG)
    cv.arc(512, 928, 408, 88, 0, 360, RUG_EDGE, 5)
    cv.arc(512, 928, 360, 72, 0, 360, RUG_EDGE, 3)

    # ---- sofa -------------------------------------------------------
    cv.rounded_rect(112, 348, 912, 724, 72, SOFA_LIGHT, SOFA_DARK,
                    outline=INK, ow=7)
    for x in (312, 512, 712):                        # backrest seams
        cv.polyline([(x, 372), (x, 690)], SOFA_DARK, 5)
    for x in (212, 412, 612, 812):                   # buttons
        cv.ellipse(x, 470, 11, 11, SOFA_DARK)
        cv.ellipse(x, 590, 11, 11, SOFA_DARK)
    # seat base and legs
    cv.rounded_rect(168, 668, 856, 852, 42, SOFA_SEAT, SOFA_DARK,
                    outline=INK, ow=7)
    cv.polyline([(512, 686), (512, 836)], SOFA_DARK, 5)
    for x in (216, 782):
        cv.polygon([(x, 846), (x + 34, 846), (x + 28, 892), (x + 6, 892)],
                   (96, 60, 38), outline=INK, ow=4)
    # arms
    for x0, x1 in ((58, 238), (786, 966)):
        cv.rounded_rect(x0, 512, x1, 838, 58, SOFA_LIGHT, SOFA,
                        outline=INK, ow=7)
        cv.arc((x0 + x1) / 2, 566, (x1 - x0) / 2 - 26, 30, 180, 360,
               SOFA_DARK, 4)

    # the victim: two torn halves of the middle cushion, stuffing out
    left_tear = [(196, 612), (330, 588), (392, 640), (352, 668), (398, 700),
                 (344, 730), (392, 768), (320, 800), (204, 788)]
    right_tear = [(828, 612), (694, 588), (632, 640), (672, 668), (626, 700),
                  (680, 730), (632, 768), (704, 800), (820, 788)]
    cv.polygon(left_tear, (44, 143, 160), SOFA, outline=INK, ow=6)
    cv.polygon(right_tear, (44, 143, 160), SOFA, outline=INK, ow=6)
    # white jagged tear edges where the stuffing burst out
    cv.polyline([(392, 640), (352, 668), (398, 700), (344, 730), (392, 768)],
                FLUFF, 17)
    cv.polyline([(632, 640), (672, 668), (626, 700), (680, 730), (632, 768)],
                FLUFF, 17)
    cv.polyline([(214, 630), (322, 608)], SOFA_DARK, 5)
    cv.polyline([(810, 630), (702, 608)], SOFA_DARK, 5)
    cloud(cv, 372, 700, 74, seed=11)
    cloud(cv, 652, 700, 74, seed=12)
    cloud(cv, 330, 776, 58, seed=13)
    cloud(cv, 694, 776, 58, seed=14)

    # ---- dog: tail, haunches, body ----------------------------------
    # tail thumping innocently against the seat, motion arcs included
    tail = bezier((680, 838), (830, 892), (928, 852), (936, 758))
    cv.polyline(tail, INK, 62)
    cv.polyline(tail, GOLD_DARK, 52)
    cv.polyline(tail, GOLD, 40)
    cv.polyline(tail[-8:], CREAM, 36)

    for cx in (338, 686):                            # haunches
        cv.ellipse(cx, 792, 148, 138, GOLD_LIGHT, GOLD_DARK,
                   outline=INK, ow=6)
    fur_strokes(cv, 320, 800, 105, 95, 26, GOLD_DARK, seed=21)
    fur_strokes(cv, 704, 800, 105, 95, 26, GOLD_DARK, seed=22)

    # torso: proud, upright, chest out
    body = (bezier((512, 470), (700, 500), (742, 700), (700, 884)) +
            bezier((700, 884), (600, 924), (424, 924), (324, 884))[1:] +
            bezier((324, 884), (282, 700), (324, 500), (512, 470))[1:])
    cv.polygon(body, GOLD_LIGHT, GOLD)
    cv.polyline(body + [body[0]], INK, 6)
    # cream chest bib with a zigzag lower edge
    chest = [(512, 560), (606, 620), (620, 760), (578, 838), (548, 800),
             (512, 852), (476, 800), (446, 838), (404, 760), (418, 620)]
    cv.polygon(chest, CREAM, CREAM_SHADOW)
    fur_strokes(cv, 512, 700, 82, 130, 34, CREAM_SHADOW, seed=23)
    fur_strokes(cv, 392, 640, 60, 130, 22, GOLD_DARK, seed=24)
    fur_strokes(cv, 632, 640, 60, 130, 22, GOLD_DARK, seed=25)

    # front legs planted straight, paws side by side like a statue
    for cx in (448, 576):
        cv.rounded_rect(cx - 42, 688, cx + 42, 902, 38, GOLD_LIGHT, GOLD,
                        outline=INK, ow=6)
        cv.ellipse(cx, 902, 58, 34, GOLD_LIGHT, GOLD, outline=INK, ow=6)
        for dx in (-20, 0, 20):
            cv.polyline([(cx + dx, 884), (cx + dx, 908)], GOLD_DEEP, 4)

    # torn cushion halves spilling stuffing over the dog's sides
    for pts, tear, sx in (
            ([(188, 618), (318, 592), (368, 646), (322, 676), (372, 712),
              (320, 744), (366, 782), (298, 812), (196, 796)],
             [(368, 646), (322, 676), (372, 712), (320, 744), (366, 782)], 340),
            ([(836, 618), (706, 592), (656, 646), (702, 676), (652, 712),
              (704, 744), (658, 782), (726, 812), (828, 796)],
             [(656, 646), (702, 676), (652, 712), (704, 744), (658, 782)], 684)):
        cv.polygon(pts, (44, 143, 160), SOFA, outline=INK, ow=6)
        # piping along the cushion's surviving outer edge
        cv.polyline([pts[0], pts[1]], SOFA_DARK, 5)
        cv.polyline([pts[-1], pts[-2]], SOFA_DARK, 5)
        cloud(cv, sx, 712, 72, seed=sx)
        cloud(cv, sx - 46 if sx < 512 else sx + 46, 792, 50, seed=sx + 1)

    # ---- head -------------------------------------------------------
    # left ear hangs normally; right ear is flipped inside out, pink side
    # showing, because absolutely nothing happened here
    blob(cv, [bezier((398, 238), (268, 252), (216, 430), (258, 580)),
              bezier((258, 580), (322, 636), (408, 592), (424, 486)),
              bezier((424, 486), (432, 360), (428, 278), (398, 238))],
         GOLD_DARK, GOLD_DEEP)
    fur_strokes(cv, 322, 440, 62, 120, 36, GOLD_DEEP, seed=31)
    blob(cv, [bezier((626, 238), (756, 252), (808, 430), (766, 580)),
              bezier((766, 580), (702, 636), (616, 592), (600, 486)),
              bezier((600, 486), (592, 360), (596, 278), (626, 238))],
         GOLD_DARK, GOLD_DEEP)
    blob(cv, [bezier((644, 292), (736, 322), (758, 452), (726, 548)),
              bezier((726, 548), (672, 574), (630, 512), (626, 420)),
              bezier((626, 420), (626, 344), (634, 308), (644, 292))],
         (238, 178, 158), (222, 146, 130), ow=4)
    fur_strokes(cv, 702, 440, 52, 110, 20, GOLD_DEEP, seed=32)

    cv.ellipse(512, 398, 208, 192, GOLD_LIGHT, GOLD, outline=INK, ow=7)
    # forehead tuft, three proud spikes
    for cx, cy, r in ((452, 232, 34), (512, 214, 40), (572, 232, 34)):
        cv.ellipse(cx, cy, r, r * 0.78, GOLD_LIGHT, GOLD)
    cv.arc(452, 232, 34, 27, 180, 360, INK, 5)
    cv.arc(512, 214, 40, 31, 180, 360, INK, 5)
    cv.arc(572, 232, 34, 27, 180, 360, INK, 5)
    fur_strokes(cv, 512, 300, 140, 62, 26, GOLD, seed=33)

    # cheeks and muzzle
    cv.ellipse(398, 478, 74, 62, GOLD_LIGHT)
    cv.ellipse(626, 478, 74, 62, GOLD_LIGHT)
    cv.ellipse(512, 500, 122, 88, CREAM, CREAM_SHADOW, outline=INK, ow=5)
    # rosy cheeks, the picture of innocence
    for cx in (384, 640):
        for r, a in ((40, 0.16), (28, 0.16)):
            for yy in range(cy_i := int(470 - r), int(470 + r), 2):
                half = math.sqrt(max(0, r * r - (yy - 470) ** 2))
                for xx in range(int(cx - half), int(cx + half), 2):
                    cv.blend(xx, yy, PINK, a)

    # eyes: wide, glossy, looking up and away to the left. Who, me?
    for cx in (428, 596):
        cv.ellipse(cx, 392, 46, 52, (255, 255, 255), (238, 232, 220),
                   outline=INK, ow=6)
        cv.ellipse(cx - 15, 378, 21, 25, (52, 34, 26))
        cv.ellipse(cx - 22, 366, 8, 10, (255, 255, 255))
        cv.ellipse(cx - 6, 392, 4, 5, (255, 255, 255))
        # smug half-lid sweeping down over the top of each eye
        lid = bezier((cx - 48, 372), (cx - 20, 336), (cx + 26, 336),
                     (cx + 48, 366))
        cv.polygon(lid + [(cx + 48, 344), (cx - 48, 348)], GOLD)
        cv.polyline(lid, INK, 6)
    # raised brows, far too innocent
    cv.arc(428, 330, 52, 26, 195, 340, INK, 9)
    cv.arc(596, 330, 52, 26, 200, 345, INK, 9)

    # nose and the smug little mouth, one tooth escaping
    cv.ellipse(512, 462, 52, 38, (84, 52, 44), NOSE, outline=INK, ow=5)
    cv.ellipse(492, 446, 16, 10, (255, 235, 220))
    cv.polyline([(512, 498), (512, 522)], INK, 6)
    smile = bezier((512, 522), (470, 552), (428, 548), (414, 522))
    smirk = bezier((512, 522), (556, 556), (606, 548), (616, 514))
    cv.polyline(smile, INK, 7)
    cv.polyline(smirk, INK, 7)
    cv.polygon([(556, 544), (580, 542), (570, 574)], (255, 255, 255),
               outline=INK, ow=4)
    # chin fluff beard of evidence
    cloud(cv, 512, 592, 40, seed=41)

    # ---- fluff everywhere -------------------------------------------
    cloud(cv, 512, 196, 52, seed=51)                 # on top of the head
    cloud(cv, 566, 448, 30, seed=52)                 # stuck to the nose
    cloud(cv, 700, 330, 36, seed=53)                 # in the flipped ear
    cloud(cv, 448, 918, 62, seed=54)                 # burying the left paw
    cloud(cv, 600, 930, 54, seed=55)
    cloud(cv, 196, 906, 92, seed=56)                 # floor piles
    cloud(cv, 836, 910, 96, seed=57)
    cloud(cv, 512, 962, 78, seed=58)
    cloud(cv, 120, 760, 56, seed=59)
    cloud(cv, 912, 742, 58, seed=60)
    # airborne puffs drifting down, with little motion ticks
    airborne = [(150, 300, 44), (238, 180, 34), (356, 116, 28), (700, 128, 30),
                (884, 300, 46), (934, 452, 36), (96, 470, 38), (168, 612, 30),
                (872, 606, 32), (300, 330, 26), (736, 300, 24), (452, 84, 24)]
    for i, (x, y, r) in enumerate(airborne):
        cloud(cv, x, y, r, seed=70 + i)
        cv.arc(x, y - r - 16, r * 0.7, 12, 205, 335, FLUFF_LINE, 4)
    rnd = random.Random(99)
    for _ in range(46):                              # stray wisps
        x, y = rnd.uniform(40, 984), rnd.uniform(60, 980)
        if 330 < x < 694 and 210 < y < 600:
            continue                                 # keep the face clear
        cv.ellipse(x, y, rnd.uniform(5, 13), rnd.uniform(4, 9), FLUFF)

    # a chewed cushion corner on the floor, zipper hanging open
    corner = [(96, 838), (252, 806), (292, 884), (150, 932), (92, 900)]
    cv.polygon(corner, (44, 143, 160), SOFA_DARK, outline=INK, ow=6)
    cv.polyline([(150, 856), (238, 840)], NAVY, 6)
    for i in range(6):
        x = 158 + i * 15
        cv.polyline([(x, 850 - i * 2), (x + 6, 862 - i * 2)], (220, 226, 230), 4)
    cloud(cv, 262, 866, 48, seed=61)

    # ---- speech bubble: the denial ----------------------------------
    bubble = [(618, 66), (946, 66), (946, 196), (700, 196), (618, 150)]
    cv.polygon([(700, 196), (612, 286), (640, 196)], FLUFF, outline=INK, ow=6)
    cv.rounded_rect(612, 56, 958, 204, 44, FLUFF, (238, 242, 244),
                    outline=INK, ow=7)
    draw_text(cv, "WHAT", 785, 104, 52, NAVY, width=8)
    draw_text(cv, "CUSHION?", 785, 164, 52, NAVY, width=8)


def downsample(cv):
    """Box-downsample the supersampled buffer to 1024x1024 RGB bytes."""
    out = bytearray(W * H * 3)
    src = cv.buf
    for y in range(H):
        row0 = (2 * y) * SW * 3
        row1 = (2 * y + 1) * SW * 3
        base = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = base + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw_scene(cv)
    rgb = downsample(cv)
    if os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
    size = write_png(path, rgb)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib procedural illustration: a small scanline rasteriser renders the
scene at 2x and box-downsamples to a 1024x1024 PNG. No third-party packages,
so it runs in the pinned grader image exactly as it runs here.
"""
import math
import os
import random
import struct
import zlib

S = 2            # supersampling factor
W = H = 1024     # design / output size
_BLEND = {}
HAT = True
SQUINT = True


def canvas_size():
    return W, H


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            # per-channel 256-entry blend tables + strided slice assign: C speed
            buf = self.buf
            end = base + n * 3
            for k in range(3):
                key = (color[k], round(alpha, 4))
                table = _BLEND.get(key)
                if table is None:
                    ia = 1.0 - alpha
                    table = bytes(int(v * ia + color[k] * alpha) for v in range(256))
                    _BLEND[key] = table
                buf[base + k:end:3] = bytes(buf[base + k:end:3]).translate(table)

    def px(self, x, y, color, alpha=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if alpha >= 0.999:
                self.buf[i:i + 3] = bytes(color)
            else:
                ia = 1.0 - alpha
                for k in range(3):
                    self.buf[i + k] = int(self.buf[i + k] * ia + color[k] * alpha)

    # ---- shapes, coordinates in design space (scaled by S) ----
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0 * S), int(y1 * S)):
            self.span(y, x0 * S, x1 * S, color, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        rows = max(1, int((y1 - y0) * S))
        for j in range(rows):
            self.span(int(y0 * S) + j, x0 * S, x1 * S, lerp(top, bottom, j / rows))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, grad=None):
        y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
        for y in range(y0, y1 + 1):
            t = (y / S - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            c = lerp(grad[0], grad[1], (t + 1) / 2) if grad else color
            self.span(y, (cx - dx) * S, (cx + dx) * S, c, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0, grad=None):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, color, alpha)
        if grad:  # repaint interior rows with gradient, clipped by re-drawing is costly; use overlay
            rows = int((y1 - y0) * S)
            for j in range(rows):
                y = y0 + j / S
                inset = 0
                if y < y0 + r:
                    inset = r - math.sqrt(max(0, r * r - (y - y0 - r) ** 2))
                elif y > y1 - r:
                    inset = r - math.sqrt(max(0, r * r - (y - y1 + r) ** 2))
                self.span(int(y0 * S) + j, (x0 + inset) * S, (x1 - inset) * S,
                          lerp(grad[0], grad[1], j / max(1, rows)))

    def poly(self, pts, color, alpha=1.0, grad=None):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * S), int(max(ys) * S)
        n = len(pts)
        for y in range(y0, y1 + 1):
            yy = y / S
            xs = []
            for i in range(n):
                ax, ay = pts[i]; bx, by = pts[(i + 1) % n]
                if (ay <= yy < by) or (by <= yy < ay):
                    xs.append(ax + (yy - ay) * (bx - ax) / (by - ay))
            xs.sort()
            c = color
            if grad:
                c = lerp(grad[0], grad[1], (yy - min(ys)) / max(1e-6, max(ys) - min(ys)))
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i] * S, xs[i + 1] * S, c, alpha)

    def capsule(self, ax, ay, bx, by, r, color, alpha=1.0):
        # stamp filled ellipses along the segment: span fills are C-speed,
        # and 2x supersampling supplies the antialiasing.
        dist = math.hypot(bx - ax, by - ay)
        steps = max(1, int(dist / max(1.5, r * 0.45)))
        # overlapping alpha stamps accumulate; soften so the core lands near alpha
        a = alpha if alpha >= 0.999 else 1.0 - (1.0 - alpha) ** (1.0 / 3.2)
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(ax + (bx - ax) * t, ay + (by - ay) * t, r, r, color, a)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        """Elliptical arc stroke; angles in degrees, 0=east, positive clockwise (screen)."""
        steps = max(24, int(abs(a1 - a0) * 2))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], width / 2, color, alpha)
            prev = p

    def curve(self, pts, width, color, alpha=1.0):
        """Smooth polyline through pts (Catmull-Rom), stroked."""
        sm = smooth(pts, closed=False)
        for i in range(len(sm) - 1):
            self.capsule(sm[i][0], sm[i][1], sm[i + 1][0], sm[i + 1][1], width / 2, color, alpha)

    def glow(self, cx, cy, r, color, peak=0.35, steps=26):
        for i in range(steps, 0, -1):
            rr = r * i / steps
            self.ellipse(cx, cy, rr, rr * 0.92, color, peak / steps * 2.2)

    def shadow(self, cx, cy, rx, ry, peak=0.30, steps=18):
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx, cy, rx * t, ry * t, (58, 32, 18), peak / steps * 2.0)


def smooth(pts, closed=True, per=10):
    """Catmull-Rom sampling of a point loop / chain."""
    out = []
    n = len(pts)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[(i + 1) % n] if closed else pts[min(n - 1, i + 1)]
        p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
        for j in range(per):
            t = j / per; t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                       (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                       (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in range(2)))
    if closed:
        out.append(out[0])
    return out


# ---------------------------------------------------------------- palette
CREAM = (250, 238, 214)
WALL_T, WALL_B = (240, 230, 192), (212, 184, 138)
WOOD_T, WOOD_B = (176, 116, 66), (120, 72, 38)
WOOD_D = (94, 56, 30)
TEAL_T, TEAL_B = (94, 178, 168), (44, 118, 116)
TEAL_D = (30, 84, 86)
FACE = (24, 42, 54)
AMBER = (255, 196, 84)
CRUST_T, CRUST_B = (234, 166, 84), (142, 74, 30)
CRUST_D = (116, 58, 24)
SCORE = (250, 226, 176)
RED = (206, 74, 60)
WHITE = (255, 252, 246)
FLOUR = (255, 255, 255)


def kitchen(c):
    c.vgrad(0, 0, W, 790, WALL_T, WALL_B)
    # tile hint, very low contrast
    for x in range(0, W, 128):
        c.rect(x, 0, x + 3, 760, (255, 244, 220), 0.10)
    for y in range(64, 760, 128):
        c.rect(0, y, W, y + 3, (255, 244, 220), 0.08)
    # arched window, left
    c.rrect(64, 84, 300, 452, 110, (255, 246, 224))
    c.rrect(82, 102, 282, 434, 94, (186, 220, 226), grad=((214, 238, 238), (250, 224, 178)))
    c.glow(190, 210, 150, (255, 226, 150), 0.5)
    c.ellipse(196, 196, 44, 44, (255, 240, 190))
    c.ellipse(196, 196, 34, 34, (255, 248, 214))
    # distant rooftops / hills in window
    c.poly(smooth([(96, 434), (96, 372), (150, 342), (215, 374), (268, 350), (268, 434)]),
           (150, 186, 160), 0.75)
    c.rect(176, 102, 188, 434, (255, 246, 224))
    c.rect(82, 258, 282, 270, (255, 246, 224))
    # curtains
    c.poly(smooth([(82, 102), (282, 102), (282, 150), (230, 178), (182, 152), (132, 178), (82, 150)]), (214, 120, 96), 0.92)
    c.poly(smooth([(82, 102), (124, 102), (104, 260), (118, 356), (88, 434), (82, 434)]), (206, 112, 90), 0.88)
    c.poly(smooth([(282, 102), (244, 102), (258, 260), (248, 356), (278, 434), (282, 434)]), (206, 112, 90), 0.88)
    # shelf, right, with jars + plant (quiet silhouettes)
    c.rect(712, 196, 972, 212, WOOD_D, 0.85)
    for x, w, h, col in ((736, 52, 74, (196, 150, 104)), (802, 44, 58, (168, 128, 92)),
                         (858, 56, 84, (206, 164, 112))):
        c.rrect(x, 196 - h, x + w, 196, 10, col, 0.62)
        c.rect(x + 6, 196 - h - 12, x + w - 6, 196 - h + 2, WOOD_D, 0.9)
        c.ellipse(x + w / 2, 196 - h / 2, w * 0.30, h * 0.30, (255, 240, 210), 0.35)
    # hanging lamp, top right of centre
    c.capsule(838, 0, 838, 66, 3, WOOD_D)
    c.poly([(792, 116), (884, 116), (856, 64), (820, 64)], (70, 110, 108))
    c.ellipse(838, 118, 46, 10, (255, 224, 150))
    c.glow(838, 150, 130, (255, 214, 140), 0.35)
    # counter: top surface + front
    c.poly([(0, 762), (W, 762), (W, 812), (0, 812)], (196, 140, 88))
    c.vgrad(0, 812, W, H, WOOD_T, WOOD_B)
    c.rect(0, 762, W, 770, (226, 178, 120))
    for x in range(40, W, 170):  # cabinet seams + knobs
        c.rect(x, 836, x + 4, 1000, WOOD_D, 0.45)
        c.ellipse(x + 84, 880, 9, 9, (240, 200, 130), 0.8)
    for y in (846, 930):
        c.rect(0, y, W, y + 3, WOOD_D, 0.28)
    # oven front, right: warm window it just baked in
    c.rrect(716, 842, 962, 1006, 18, (84, 62, 54))
    c.rrect(744, 884, 934, 982, 14, (52, 34, 30), grad=((96, 52, 30), (44, 28, 24)))
    c.glow(839, 933, 86, (255, 166, 80), 0.55)
    c.capsule(748, 862, 930, 862, 7, (214, 200, 186))
    for x in (770, 839, 908):
        c.ellipse(x, 862, 11, 11, (240, 226, 204))
    # checkered towel hanging on a rail, left front
    c.capsule(96, 852, 268, 852, 6, (214, 200, 186))
    c.poly([(118, 852), (246, 852), (240, 986), (126, 986)], (250, 244, 230))
    for x in range(118, 247, 32):
        c.rect(x, 852, x + 14, 986, RED, 0.35)
    for y in range(852, 987, 32):
        c.rect(118, y, 246, y + 14, RED, 0.35)
    # framed wheat print, right wall
    c.rrect(806, 452, 946, 606, 8, WOOD_D, 0.9)
    c.rrect(820, 466, 932, 592, 6, (250, 240, 218))
    c.capsule(876, 574, 876, 492, 4, (176, 128, 62))
    for i, dy in enumerate(range(500, 566, 14)):
        c.capsule(876, dy, 852, dy - 16, 6, (206, 158, 82))
        c.capsule(876, dy, 900, dy - 16, 6, (206, 158, 82))


def flour_puff(c, cx, cy, r, alpha=0.5):
    for dx, dy, rr in ((0, 0, r), (-r * 0.7, r * 0.25, r * 0.62), (r * 0.7, r * 0.2, r * 0.66),
                       (-r * 0.35, -r * 0.4, r * 0.55), (r * 0.4, -r * 0.35, r * 0.5)):
        c.ellipse(cx + dx, cy + dy, rr, rr * 0.78, FLOUR, alpha)


def loaf(c, lean=1.0):
    """Huge lopsided loaf on a tilted board; right side sags and threatens to slide."""
    # board (tilted, high left -> low right)
    c.poly([(222, 356), (908, 280), (918, 318), (232, 396)], (146, 94, 52))
    c.poly([(222, 356), (908, 280), (910, 294), (224, 370)], (204, 152, 94))
    for i in range(5):  # board grain
        y = 356 + i * 5
        c.capsule(280, y, 860, y - 62, 1.6, WOOD_D, 0.35)
    # loaf body: high proud dome left, sagging droop right
    pts = [(330, 340), (326, 252), (380, 178), (492, 138), (626, 146),
           (748, 188), (842, 258), (876, 322), (836, 362), (716, 330),
           (566, 336), (438, 348)]
    body = smooth(pts)
    c.poly(body, CRUST_T, grad=(CRUST_T, CRUST_B))
    # warm top light + deep underside shade
    c.ellipse(520, 196, 230, 62, (255, 214, 140), 0.45)
    c.ellipse(600, 330, 260, 34, CRUST_D, 0.35)
    c.ellipse(838, 300, 46, 52, CRUST_D, 0.30)          # droop shade
    # blistered crust spots
    rng = random.Random(7)
    for _ in range(46):
        x = rng.uniform(360, 830); y = rng.uniform(190, 320)
        if y > 150 + (x - 318) * 0.22:
            c.ellipse(x, y, rng.uniform(4, 11), rng.uniform(3, 7), (255, 206, 130), 0.35)
    # the score: pale slash with a proud ear flap, slightly crooked
    c.curve([(408, 252), (520, 206), (648, 198), (748, 226)], 30, SCORE)
    c.curve([(408, 252), (520, 206), (648, 198), (748, 226)], 15, (255, 240, 204))
    c.poly(smooth([(424, 248), (536, 196), (656, 188), (750, 216), (742, 228),
                   (652, 204), (540, 212), (438, 258)]), (220, 146, 72))   # ear flap
    c.curve([(438, 252), (542, 204), (654, 196), (744, 222)], 5, (146, 76, 30), 0.8)
    # flour dusting patches on crust
    rng2 = random.Random(31)
    for _ in range(26):
        x = rng2.uniform(370, 830); y = rng2.uniform(210, 330)
        if y > 170 + (x - 330) * 0.20:
            r = rng2.uniform(9, 30)
            c.ellipse(x, y, r, r * 0.38, FLOUR, rng2.uniform(0.14, 0.30))
    for _ in range(30):
        x = rng2.uniform(370, 840); y = rng2.uniform(200, 335)
        if y > 165 + (x - 330) * 0.20:
            c.ellipse(x, y, rng2.uniform(2.5, 6), rng2.uniform(2, 4.5), CRUST_D, 0.35)
    # cracks on the sagging side
    c.curve([(788, 268), (812, 292), (806, 318)], 4, CRUST_D, 0.55)
    c.curve([(748, 292), (772, 310), (770, 330)], 4, CRUST_D, 0.45)
    # steam curls
    for x, hgt in ((470, 96), (600, 124), (716, 88)):
        c.curve([(x, 150), (x - 22, 150 - hgt * 0.4), (x + 20, 150 - hgt * 0.72), (x - 6, 150 - hgt)],
                10, WHITE, 0.38)
        c.curve([(x, 150), (x - 22, 150 - hgt * 0.4), (x + 20, 150 - hgt * 0.72), (x - 6, 150 - hgt)],
                5, WHITE, 0.5)
    # crumbs escaping off the drooping edge
    for x, y, r in ((884, 330, 9), (902, 372, 7), (876, 402, 6), (916, 428, 5), (852, 360, 6)):
        c.ellipse(x, y, r, r * 0.8, (222, 164, 96))
        c.ellipse(x - r * 0.3, y - r * 0.3, r * 0.45, r * 0.35, SCORE)


def robot(c):
    cx = 402
    # soft shadow on counter
    c.shadow(cx + 30, 800, 250, 34, 0.34)
    # legs braced apart, one foot sliding in flour
    c.capsule(cx - 52, 712, cx - 96, 772, 21, TEAL_D)
    c.capsule(cx + 56, 712, cx + 118, 766, 21, TEAL_D)
    for bx, by in ((cx - 112, 786), (cx + 140, 782)):        # boots
        c.rrect(bx - 34, by - 34, bx + 30, by + 8, 14, (96, 88, 102))
        c.ellipse(bx + 26, by + 2, 34, 15, (84, 76, 92))
        c.rect(bx - 40, by + 8, bx + 58, by + 17, (56, 50, 62))
    c.ellipse(cx + 196, 798, 66, 12, FLOUR, 0.75)        # flour skid
    for i in range(3):
        c.capsule(cx + 196 + i * 8, 766 - i * 14, cx + 232 + i * 8, 758 - i * 14, 3.5, WHITE, 0.8)
    # arms raised to the board (drawn before body top, hands after board in scene())
    # body: enamel capsule leaning back a touch
    body = smooth([(cx - 108, 596), (cx + 104, 588), (cx + 122, 676), (cx + 92, 742),
                   (cx - 84, 748), (cx - 120, 678)])
    c.poly(body, TEAL_T, grad=(TEAL_T, TEAL_B))
    c.ellipse(cx - 58, 640, 34, 74, (190, 236, 224), 0.5)   # enamel sheen
    # belly dial + buttons
    c.ellipse(cx - 66, 700, 17, 17, (240, 220, 170))
    c.capsule(cx - 66, 700, cx - 54, 688, 3.5, RED)
    # apron
    apron = smooth([(cx - 74, 612), (cx + 76, 606), (cx + 96, 700), (cx + 78, 756),
                    (cx - 70, 760), (cx - 94, 698)])
    c.poly(apron, WHITE, grad=((255, 253, 248), (238, 228, 208)))
    c.capsule(cx - 74, 612, cx - 40, 578, 7, WHITE)          # straps
    c.capsule(cx + 76, 606, cx + 44, 576, 7, WHITE)
    c.rrect(cx - 44, 700, cx + 48, 752, 10, (246, 238, 222))
    c.rect(cx - 44, 700, cx + 48, 708, (222, 206, 182))
    # flour handprint on apron
    hx, hy = cx + 34, 662
    c.ellipse(hx, hy, 17, 20, (224, 206, 172))
    for dx, dy in ((-16, -20), (-6, -27), (5, -28), (15, -21), (20, -6)):
        c.capsule(hx + dx * 0.5, hy - 8, hx + dx, hy + dy, 5.5, (224, 206, 172))
    c.ellipse(cx - 46, 676, 30, 16, (240, 232, 214), 0.8)   # flour smear
    c.ellipse(cx + 52, 724, 24, 12, (240, 232, 214), 0.7)
    # neckerchief
    c.poly([(cx - 62, 570), (cx + 64, 566), (cx + 6, 644)], RED)
    c.ellipse(cx + 2, 580, 15, 12, (178, 52, 42))
    # head: big dome
    c.ellipse(cx, 468, 154, 140, TEAL_T, grad=((126, 198, 188), (58, 132, 130)))
    c.ellipse(cx - 78, 392, 62, 40, (205, 242, 232), 0.55)   # dome sheen
    # ear caps / side dials
    c.ellipse(cx - 152, 486, 26, 40, TEAL_D)
    c.ellipse(cx + 152, 486, 26, 40, TEAL_D)
    c.ellipse(cx - 158, 486, 12, 20, AMBER)
    c.ellipse(cx + 158, 486, 12, 20, AMBER)
    # face screen
    c.ellipse(cx, 482, 122, 106, FACE, grad=((38, 64, 80), (16, 32, 44)))
    c.ellipse(cx - 52, 420, 58, 30, (150, 200, 210), 0.28)   # glass glint
    # eyes: left wide & glowing, right squinting with pride
    c.glow(cx - 50, 468, 52, AMBER, 0.55)
    c.ellipse(cx - 50, 468, 27, 32, AMBER)
    c.ellipse(cx - 50, 468, 17, 21, (255, 224, 140))
    c.ellipse(cx - 59, 455, 8, 10, WHITE)
    if SQUINT:
        c.arc(cx + 54, 476, 30, 24, 195, 345, 15, AMBER)     # squint crescent (upper arc)
    else:
        c.ellipse(cx + 54, 468, 24, 29, AMBER)
        c.ellipse(cx + 54, 468, 15, 19, (255, 224, 140))
        c.ellipse(cx + 46, 456, 7, 9, WHITE)
    c.glow(cx + 54, 462, 40, AMBER, 0.4)
    # brows: raised left, determined right
    c.arc(cx - 50, 440, 34, 22, 200, 330, 9, (255, 214, 140))
    c.capsule(cx + 26, 430, cx + 80, 441, 6.5, (255, 214, 140))
    # proud open smile + tongue
    c.poly(smooth([(cx - 34, 524), (cx + 38, 522), (cx + 26, 556), (cx - 20, 558)]), (255, 236, 200))
    c.ellipse(cx + 4, 548, 17, 9, (240, 130, 120))
    c.ellipse(cx - 96, 540, 22, 11, FLOUR, 0.34)             # flour smudge on the face
    c.ellipse(cx + 98, 532, 18, 10, FLOUR, 0.30)
    # rosy cheek lights
    c.ellipse(cx - 88, 518, 20, 13, (255, 150, 130), 0.75)
    c.ellipse(cx + 90, 516, 20, 13, (255, 150, 130), 0.75)
    if HAT:
        # chef hat, tilted, flour-dusted (over dome top-left)
        hat = [(cx - 168, 388), (cx - 206, 318), (cx - 164, 262), (cx - 96, 240),
               (cx - 34, 264), (cx - 24, 332), (cx - 66, 384)]
        c.poly(smooth(hat), WHITE, grad=((255, 255, 252), (232, 224, 206)))
        c.ellipse(cx - 152, 300, 42, 36, WHITE)
        c.ellipse(cx - 92, 278, 46, 40, WHITE)
        c.ellipse(cx - 40, 308, 36, 32, (248, 244, 234))
        c.poly([(cx - 176, 396), (cx - 16, 356), (cx - 6, 396), (cx - 164, 436)], (244, 238, 224))
        c.poly([(cx - 176, 396), (cx - 16, 356), (cx - 12, 372), (cx - 170, 412)], (226, 214, 192))
        c.capsule(cx - 172, 424, cx - 10, 386, 4, RED, 0.85)   # band trim
        c.arc(cx - 150, 306, 30, 26, 20, 160, 5, (228, 220, 202))  # puff shading
        c.arc(cx - 92, 284, 34, 30, 20, 160, 5, (228, 220, 202))
    # antenna peeking out with a wheat stalk
    c.capsule(cx + 96, 356, cx + 138, 292, 6, TEAL_D)
    c.ellipse(cx + 142, 286, 13, 13, AMBER)
    c.glow(cx + 142, 286, 34, AMBER, 0.5)
    # flour dust on face + dome
    for x, y, r, a in ((cx - 104, 430, 30, 0.5), (cx + 104, 428, 24, 0.45),
                       (cx - 20, 352, 36, 0.4), (cx + 96, 442, 16, 0.30)):
        c.ellipse(x, y, r, r * 0.55, FLOUR, a)


def arms_and_hands(c):
    cx = 402
    # left arm up to board underside, right arm stretched far (the strain is the joke)
    c.capsule(cx - 104, 618, cx - 168, 486, 25, TEAL_B)
    c.capsule(cx - 168, 486, 300, 372, 23, TEAL_T)
    c.ellipse(cx - 168, 486, 22, 22, TEAL_D)                 # elbow joint
    c.ellipse(cx - 168, 486, 12, 12, AMBER)
    c.capsule(cx + 108, 612, cx + 196, 478, 25, TEAL_B)
    c.capsule(cx + 196, 478, 668, 336, 22, TEAL_T)
    c.ellipse(cx + 196, 478, 22, 22, TEAL_D)
    c.ellipse(cx + 196, 478, 12, 12, AMBER)
    # shoulder caps
    c.ellipse(cx - 112, 612, 27, 27, TEAL_D)
    c.ellipse(cx + 116, 606, 27, 27, TEAL_D)
    # mitten hands gripping board edge, fingers over the top
    for hx, hy in ((300, 366), (668, 330)):
        c.ellipse(hx, hy, 34, 28, (240, 244, 240))
        for i, dx in enumerate((-22, -8, 7, 21)):
            c.capsule(hx + dx, hy - 6, hx + dx + 2, hy - 34, 9.5, (240, 244, 240))
        c.ellipse(hx, hy + 6, 26, 18, (214, 224, 220))


def props(c):
    # tipped flour sack, counter left, spilling
    c.shadow(150, 796, 110, 20, 0.3)
    sack = smooth([(84, 792), (76, 706), (104, 664), (168, 656), (214, 692), (222, 792)])
    c.poly(sack, (238, 226, 200), grad=((246, 238, 216), (216, 200, 168)))
    c.poly(smooth([(104, 664), (168, 656), (196, 680), (120, 692)]), (255, 252, 244))  # flour top
    c.ellipse(150, 726, 34, 26, (206, 150, 96), 0.85)        # wheat badge
    c.capsule(150, 744, 150, 710, 4, (150, 100, 52))
    for dy in (716, 726, 736):
        c.capsule(150, dy, 136, dy - 8, 4, (150, 100, 52))
        c.capsule(150, dy, 164, dy - 8, 4, (150, 100, 52))
    flour_puff(c, 238, 788, 34, 0.85)                        # spilled pile
    c.ellipse(250, 800, 72, 13, FLOUR, 0.8)
    # rolling pin, counter right
    c.shadow(838, 800, 120, 18, 0.3)
    c.capsule(742, 782, 934, 762, 21, (214, 170, 116))
    c.capsule(742, 782, 934, 762, 9, (236, 202, 152))
    c.capsule(706, 786, 744, 782, 10, WOOD_D)
    c.capsule(932, 762, 968, 758, 10, WOOD_D)
    c.ellipse(838, 770, 60, 12, FLOUR, 0.55)                 # flour on pin
    # small starter jar with a name tag heart — the starter it kept alive
    c.shadow(668, 800, 62, 14, 0.3)
    c.rrect(624, 700, 712, 796, 16, (214, 232, 228), 0.92)
    c.rrect(632, 736, 704, 788, 12, (244, 230, 196))         # bubbly starter
    rng = random.Random(11)
    for _ in range(16):
        c.ellipse(rng.uniform(642, 694), rng.uniform(744, 782), rng.uniform(3, 7),
                  rng.uniform(3, 6), (255, 250, 232), 0.9)
    c.rect(620, 686, 716, 706, RED)
    c.rrect(644, 750, 692, 782, 6, WHITE)
    c.ellipse(660, 764, 8, 8, RED); c.ellipse(676, 764, 8, 8, RED)
    c.poly([(652, 768), (684, 768), (668, 784)], RED)        # heart on tag
    # scattered flour + footprints on counter
    rng = random.Random(23)
    for _ in range(70):
        x = rng.uniform(30, 994); y = rng.uniform(768, 806)
        c.ellipse(x, y, rng.uniform(2, 6), rng.uniform(1.5, 3), FLOUR, rng.uniform(0.25, 0.7))


def scene():
    c = Canvas(W * S, H * S)
    kitchen(c)
    c.glow(560, 300, 430, (255, 220, 160), 0.30)             # warm halo behind hero
    c.ellipse(452, 560, 205, 255, (120, 84, 48), 0.07)       # soft wall shadow
    c.ellipse(620, 300, 300, 130, (120, 84, 48), 0.06)
    robot(c)                                                  # body/head behind board+loaf
    loaf(c)                                                   # board + loaf over head top
    arms_and_hands(c)                                         # arms/hands over board edge
    props(c)
    for sx, sy, sr in ((282, 150, 20), (918, 150, 16), (862, 452, 14), (196, 452, 13)):
        c.poly([(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28), (sx + sr, sy),
                (sx + sr * 0.28, sy + sr * 0.28), (sx, sy + sr), (sx - sr * 0.28, sy + sr * 0.28),
                (sx - sr, sy), (sx - sr * 0.28, sy - sr * 0.28)], (255, 214, 120), 0.9)
    # flour cloud puffs in the air (the lost fight with the bag)
    flour_puff(c, 252, 316, 34, 0.30)
    flour_puff(c, 906, 210, 34, 0.36)
    flour_puff(c, 574, 432, 24, 0.22)
    flour_puff(c, 146, 566, 30, 0.22)
    # drifting flour motes
    rng = random.Random(41)
    for _ in range(130):
        x = rng.uniform(40, 984); y = rng.uniform(60, 760)
        r = rng.uniform(1.6, 4.6)
        c.ellipse(x, y, r, r, FLOUR, rng.uniform(0.18, 0.55))
    # gentle vignette
    for i in range(22):
        a = 0.016
        inset = i * 7
        c.rect(0, inset, W, inset + 7, (70, 38, 20), a)
        c.rect(0, H - inset - 7, W, H - inset, (70, 38, 20), a)
        c.rect(inset, 0, inset + 7, H, (70, 38, 20), a)
        c.rect(W - inset - 7, 0, W - inset, H, (70, 38, 20), a)
    return c


def downsample(c):
    """2x box downsample to 1024x1024 RGB bytes."""
    out = bytearray(W * H * 3)
    src, sw = c.buf, c.w
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = r0 + sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6; i1 = r1 + x * 6; j = o + x * 3
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    rgb = downsample(scene())
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        write_png(out, rgb)
    except OSError:
        write_png("entry.png", rgb)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Draw and prepare the sprite sheets of core_shader_kit.py: frost, petals, flames, ground marks, portal, slash.

    effect_sheets.py draw [NAME ...]            write the default sheets into data/core-shader-kit/sheets
    effect_sheets.py look NAME out.png          a sheet enlarged, in the colour of --tint
    effect_sheets.py names                      what every sheet must contain

A sheet is an ordinary PNG, at most 256 x 252. The shader only moves, reveals and colours it:
  grey pixels take the colour the server sends (black = darkest step, white = lightest), coloured pixels keep theirs.
  At most 16 different colours, no half transparent pixels, one pixel = one GUI pixel or 1/16 block.
Pieces of a sheet are named boxes. When you replace a sheet, keep the names, give your own boxes in JSON.
Every shape below is placed by hand: curves, lengths and gaps are typed numbers, not noise. Needs Pillow and numpy.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "data" / "core-shader-kit" / "sheets"
G = [tuple([v] * 3) for v in (0, 51, 102, 153, 204, 255)]            # the six tint steps


class Sheet:
    """Pixels with a birth time (0..1: when the shape reaches them) and a group (0..7: parts that fall together)."""

    def __init__(self, w=256, h=252):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), np.uint8)
        self.on = np.zeros((h, w), bool)
        self.birth = np.zeros((h, w), float)
        self.group = np.zeros((h, w), np.uint8)
        self.pieces: dict[str, dict] = {}
        self.clip = (0, 0, w, h)

    def box(self, name, x, y, w, h, **how):
        """Declare a piece and draw inside it from now on; coordinates stay those of the sheet."""
        assert x + w <= self.w and y + h <= self.h, name
        self.pieces[name] = {"box": [x, y, w, h], **how}
        self.clip = (x, y, x + w, y + h)
        return x, y

    def dot(self, x, y, c, birth=0.0, group=0, under=False):
        x, y = math.floor(x), math.floor(y)
        if not (self.clip[0] <= x < self.clip[2] and self.clip[1] <= y < self.clip[3]) or under and self.on[y, x]:
            return
        self.rgb[y, x] = G[max(0, min(5, c))] if isinstance(c, int) else c
        self.on[y, x], self.birth[y, x], self.group[y, x] = True, birth, group

    def erase(self, x, y):
        x, y = math.floor(x), math.floor(y)
        if self.clip[0] <= x < self.clip[2] and self.clip[1] <= y < self.clip[3]:
            self.on[y, x] = False

    def rows(self, x, y, rows, colours=None, birth=0.0, group=0):
        """A typed picture: 0-5 are tint steps, letters come from colours, . is empty."""
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch not in ". ":
                    self.dot(x + i, y + j, int(ch) if ch.isdigit() else colours[ch], birth, group)

    def blade(self, x, y, angle, length, width, bend=0.0, birth=(0.0, 0.1), group=0, tone=(4, 2), rib=5, belly=0.35, tip=None):
        """A leaf or ice needle: pointed, bent, light on its upper left half, with a rib. Returns the point at its tip."""
        px, py, a = x, y, math.radians(angle)
        steps = max(2, int(length * 2))
        cells = {}
        for i in range(steps + 1):
            t = i / steps
            half = width / 2 * (min(1.0, t / belly) ** 0.7 if t < belly else ((1 - t) / (1 - belly)) ** 0.8)
            nx, ny = -math.sin(a), math.cos(a)
            lit = nx * -0.6 + ny * -0.8 > 0                             # which side looks at the light
            k = -half
            while k <= half + 0.01:
                side = k > 0.4 if lit else k < -0.4
                cells[math.floor(px + nx * k), math.floor(py + ny * k)] = (tone[0] if side else tone[1], t)
                k += 0.45
            if rib is not None and t < 0.86:
                cells[math.floor(px), math.floor(py)] = (rib if half > 0.8 else tone[0], t)
            px, py = px + math.cos(a) * length / steps, py + math.sin(a) * length / steps
            a += math.radians(bend) / steps
        for (cx, cy), (c, t) in cells.items():
            self.dot(cx, cy, c, birth[0] + (birth[1] - birth[0]) * t, group)
        if tip is not None:
            self.dot(px, py, tip, birth[1], group)
        return px, py

    def curve(self, points, n=80):
        """Points of a smooth line through typed points, with its direction in degrees."""
        p = [points[0], *points, points[-1]]
        out = []
        for i in range(1, len(p) - 2):
            for k in range(n // (len(p) - 3)):
                t = k / (n // (len(p) - 3))
                f = lambda j: 0.5 * (2 * p[i][j] + (p[i + 1][j] - p[i - 1][j]) * t + (2 * p[i - 1][j] - 5 * p[i][j] + 4 * p[i + 1][j] - p[i + 2][j]) * t * t
                                     + (3 * p[i][j] - p[i - 1][j] - 3 * p[i + 1][j] + p[i + 2][j]) * t ** 3)
                out.append((f(0), f(1)))
        out.append(points[-1])
        return [(x, y, math.degrees(math.atan2(out[min(i + 1, len(out) - 1)][1] - out[max(i - 1, 0)][1], out[min(i + 1, len(out) - 1)][0] - out[max(i - 1, 0)][0]))) for i, (x, y) in enumerate(out)]

    def image(self, tint=None) -> Image.Image:
        out = np.zeros((self.h, self.w, 4), np.uint8)
        out[..., :3], out[..., 3] = self.rgb, np.where(self.on, 255, 0)
        return Image.fromarray(out)


# ---- frost: three ferns of ice, each with its own stem, side feathers of typed length ------------------------------
def fern(s, stem, left, right, spread, start, end, group, wide=5.0, tone=(4, 2)):
    """stem: typed points. left, right: (place on the stem 0..1, length, bend) of every feather, typed so that none repeats."""
    line = s.curve(stem, 120)
    at = lambda t: line[min(len(line) - 1, int(t * (len(line) - 1)))]
    for side, feathers in ((-1, left), (1, right)):
        for number, (t, length, bend) in enumerate(feathers):
            x, y, a = at(t)
            part = (group * 3 + number * 2 + (side > 0)) % 8             # every feather breaks off on its own
            b0 = start + (end - start) * t
            ang = a + side * (spread - 12 * t)
            n = max(3, int(length / 4.2))
            sub = s.curve([(x, y), (x + math.cos(math.radians(ang)) * length * 0.5, y + math.sin(math.radians(ang)) * length * 0.5),
                           (x + math.cos(math.radians(ang + side * bend)) * length, y + math.sin(math.radians(ang + side * bend)) * length)], 40)
            grow = (end - start) * 0.42 * length / 40
            for i in range(1, n):                                        # small needles on the feather, longer on its outer side
                u = i / n
                sx, sy, sa = sub[int(u * (len(sub) - 1))]
                for q, k in ((-1, 0.52), (1, 0.40)):
                    size = length * k * (1 - u) ** 0.7 * (1.12 if (i + (q > 0)) % 3 else 0.72)
                    if size > 2.2:
                        s.blade(sx, sy, sa + q * 46, size, min(4.2, 1.4 + size * 0.17), -q * 14, (b0 + grow * u, b0 + grow * (u + 0.35)), part, tone if q * side < 0 else (tone[0] - 1, max(1, tone[1] - 1)), None)
            for i, (sx, sy, _) in enumerate(sub):
                u = i / len(sub)
                s.dot(sx, sy, 5 if u < 0.75 else 4, b0 + grow * u, part)
                if u < 0.4:
                    s.dot(sx, sy + 1, tone[1], b0 + grow * u, part, under=True)
    for i, (x, y, a) in enumerate(line):                                 # the stem last: a bright line with a dark lower side
        t = i / len(line)
        thick = wide * (1 - t) ** 1.2
        b = start + (end - start) * t
        k = 0.0
        while k <= max(1.0, thick / 2):
            s.dot(x + math.sin(math.radians(a)) * k * 0.5, y - math.cos(math.radians(a)) * k * 0.5, 5, b, group)
            s.dot(x - math.sin(math.radians(a)) * k, y + math.cos(math.radians(a)) * k, 3 if k < 1 else 1, b, group, under=k >= 1)
            k += 0.5


def film(s, reach, group=None, level=0):
    """Thin frost between the feathers: the shape grown by a few pixels, solid close to it and a checkerboard further out."""
    x0, y0, x1, y1 = s.clip
    on, birth, grp = s.on.copy(), s.birth.copy(), s.group.copy()
    near = [(dx, dy, math.hypot(dx, dy)) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1) if math.hypot(dx, dy) <= reach]
    near.sort(key=lambda n: n[2])
    for y in range(y0, y1):
        for x in range(x0, x1):
            if on[y, x]:
                continue
            for dx, dy, d in near:
                u, v = x + dx, y + dy
                if x0 <= u < x1 and y0 <= v < y1 and on[v, u]:
                    if d <= reach * 0.45 or (x + y) % 2 == 0 and d <= reach * 0.8 or x % 2 == 0 and y % 2 == 0:
                        s.dot(x, y, level + (d <= 1.5), min(1.0, birth[v, u] + 0.05), int(grp[v, u]))
                    break


def frost():
    s = Sheet()
    s.box("big", 0, 0, 158, 150, slot="top_left", offset=[0, 0], delay=0.0)
    fern(s, [(-6, 22), (6, 52), (24, 82), (52, 110), (84, 126)],
         [(0.10, 24, 8), (0.20, 30, 10), (0.30, 43, 14), (0.40, 34, 8), (0.50, 40, 16), (0.60, 27, 12), (0.69, 30, 14), (0.78, 17, 8), (0.87, 12, 5)],
         [(0.12, 34, 8), (0.22, 46, 12), (0.33, 38, 14), (0.43, 52, 12), (0.54, 34, 8), (0.64, 36, 16), (0.74, 20, 10), (0.83, 15, 6), (0.91, 9, 4)], 60, 0.0, 0.78, 0, 6.0)
    fern(s, [(-8, -10), (26, 14), (62, 26), (100, 27), (132, 19)],
         [(0.16, 20, 10), (0.27, 28, 14), (0.38, 19, 8), (0.49, 24, 12), (0.60, 14, 6), (0.71, 17, 10), (0.83, 9, 6)],
         [(0.24, 15, 8), (0.38, 21, 8), (0.52, 13, 6), (0.65, 16, 10), (0.79, 9, 5)], 56, 0.10, 0.86, 1, 5.0, (4, 1))
    film(s, 5)
    s.box("small", 160, 0, 96, 100, slot="top_right", offset=[0, 0], delay=0.20)
    fern(s, [(262, -8), (246, 18), (222, 38), (190, 46)],
         [(0.12, 14, 8), (0.24, 25, 8), (0.36, 33, 12), (0.48, 22, 8), (0.60, 26, 14), (0.72, 15, 8), (0.84, 9, 4)],
         [(0.10, 22, 8), (0.21, 36, 14), (0.33, 25, 8), (0.45, 31, 14), (0.57, 18, 8), (0.69, 20, 9), (0.81, 11, 5)], 59, 0.0, 0.84, 2, 5.0)
    film(s, 4)
    s.box("sprig", 160, 102, 74, 56, slot="bottom_left", offset=[0, 0], delay=0.42)
    fern(s, [(156, 162), (172, 142), (192, 132), (216, 131)], [(0.14, 12, 6), (0.30, 17, 8), (0.46, 11, 6), (0.62, 13, 8), (0.80, 7, 3)],
         [(0.16, 16, 6), (0.32, 24, 10), (0.48, 15, 6), (0.64, 17, 8), (0.80, 8, 4)], 58, 0.0, 0.84, 3, 4.0)
    film(s, 4)
    return s


# ---- petals: six typed poses in two sizes, two big ones for the foreground, and the edge of the gust ------------------
PETAL = [  # 13-15 px, light from the upper left. 5 rim, 4 lit, 3 body, 2 fold or shade, 1 crease
    ["...55....44..", "..5445..4443.", ".544445443333", ".544444433333", "5444443433332", "5444443433322", "5444443333322", ".444443333222", ".44444333322.", "..444433322..", "...44433322..", "....443322...", ".....4322....", ".....321.....", "......1......"],
    [".......5555....", "....5554444433.", "..55444444333..", ".54444443333322", "544444433333322", "54443333332222.", ".44333333222...", "..3333222......", "...322........."],
    ["............55", "..........5544", "........554443", "......5544432.", "....554443322.", "..55444332....", ".54443322.....", "544322........", "3322.........."],
    ["..555.......", ".54445......", ".544445..222", "5444444523321", "5444444433321", ".54444444332.", ".4444444332..", "..444443332..", "..34444332...", "...3443322...", "....33322....", ".....221.....", "......1......"],
    ["....55.......", "...5443......", "...54433.....", "..544433.....", "..544332.....", "..54433......", ".544332......", ".54332.......", ".5432........", ".4321........", ".321.........", "..1.........."],
    ["...5555......", ".55444445....", "5444444443...", "54444444433..", ".4444433333..", "..3333222233.", "....22334432.", "......344332.", ".......3322..", "........22..."],
]
SMALL = [["..5.4..", ".54443.", "544433.", "544332.", ".44322.", "..332..", "...1..."], ["...555.", ".544433", "5444332", ".33322.", "..21..."], ["....55", "..5443", "54432.", "432..."], [".55...", "54443.", ".44333", "..3322", "...21."]]


def petal(s, x, y, angle, size, tone=(4, 3, 2), group=0, birth=0.0, crease=True, wide=0.62):
    """One cherry petal as a shape: narrow foot at (x, y), notched tip. tone: lit half, dark half, outline of the foot."""
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    for v in range(int(size * 2) + 1):
        t = v / (size * 2)
        half = size * wide / 2 * math.sin(math.pi * (0.05 + 0.80 * t ** 1.2)) ** 0.9
        for k in np.arange(-half, half + 0.01, 0.5):
            notch = t > 0.86 and abs(k) < (t - 0.86) * size * 0.7
            if notch:
                continue
            px, py = x + ux * t * size - uy * k, y + uy * t * size + ux * k
            lit = (-uy * k) * -0.6 + (ux * k) * -0.8 > 0
            edge = abs(k) > half - 1.0
            c = tone[0] + 1 if edge and lit and t > 0.25 else tone[2] if edge and not lit or t < 0.14 else tone[0] if lit else tone[1]
            if crease and abs(k) < 0.4 and 0.12 < t < 0.55:
                c = tone[2]
            s.dot(px, py, c, birth, group)


GUST = [  # the front of the gust: (x, y, direction, size, depth 0 far .. 2 near), typed from the back to the front
    (58, 6, -28, 30, 0), (70, 24, 12, 26, 0), (50, 40, 38, 33, 0), (76, 58, -14, 28, 0), (66, 78, 26, 34, 0), (40, 94, 64, 24, 0), (52, 112, -8, 30, 0), (30, 128, 30, 26, 0), (44, 150, -36, 30, 0), (34, 168, 8, 36, 0), (18, 190, 46, 24, 0), (28, 208, -20, 28, 0), (40, 226, 16, 30, 0), (52, 246, -30, 24, 0),
    (44, 16, 8, 29, 1), (58, 44, -32, 27, 1), (54, 66, 6, 35, 1), (46, 88, 34, 22, 1), (32, 104, -14, 31, 1), (24, 142, 14, 29, 1), (22, 160, -42, 25, 1), (10, 180, 22, 33, 1), (14, 200, -12, 24, 1), (22, 220, 40, 27, 1), (34, 238, -6, 30, 1),
    (38, 30, 28, 24, 2), (44, 74, -22, 26, 2), (20, 116, 10, 27, 2), (8, 150, 30, 24, 2), (4, 206, 4, 27, 2), (20, 244, -24, 22, 2)]


def petals():
    s = Sheet()
    for i, rows in enumerate(PETAL):
        s.box(f"petal{i + 1}", 100 + (i % 3) * 16, (i // 3) * 16, 16, 16)
        s.rows(100 + (i % 3) * 16, (i // 3) * 16, rows)
    for i, rows in enumerate(SMALL):
        s.box(f"small{i + 1}", 150 + (i % 2) * 8, (i // 2) * 8, 8, 8)
        s.rows(150 + (i % 2) * 8, (i // 2) * 8, rows)
    s.box("near1", 170, 0, 42, 44)
    petal(s, 206, 40, -132, 46, (4, 3, 2))
    s.box("near2", 214, 0, 42, 44)
    petal(s, 217, 8, 38, 44, (3, 3, 2), wide=0.4)
    s.box("front", 0, 0, 98, 252)                                        # its left side is full, its right side is the uneven front
    for y in range(252):
        for x in range(47 + int(20 * math.sin(y / 252 * math.pi * 1.3 + 1.2))):
            s.dot(x, y, 2)
    for layer in range(3):
        for x, y, a, size, depth in GUST:
            for oy in (-252, 0, 252):                                    # the front repeats without a seam on tall screens
                if depth == layer:
                    petal(s, x, y + oy, a, size, ((2, 2, 1), (3, 2, 1), (4, 3, 2))[depth], crease=depth > 0)
    s.box("fill", 100, 48, 128, 128)                                     # what the closed screen shows: quiet, two tones, few accents
    for y in range(48, 176):
        for x in range(100, 228):
            s.dot(x, y, 2)
    for x, y, a, size, tone in ((108, 92, 24, 58, 0), (150, 74, -20, 44, 0)):      # two groups and an empty half
        for ox in (-128, 0, 128):
            for oy in (-128, 0, 128):
                petal(s, x + ox, y + oy, a, size, ((2, 2, 1), (3, 2, 1))[tone], crease=False)
    for y in range(48, 176):                                             # only the shaded side of the outlines stays
        for x in range(100, 228):
            if tuple(s.rgb[y, x]) == G[3] and not 172 <= x < 212:
                s.rgb[y, x] = G[2]
    return s


INK = (0x2A, 0x1B, 0x24)                                             # a coloured pixel, so it keeps its colour
CHAR = (0x45, 0x2E, 0x33)


def knots(points, x):
    """Straight interpolation between typed (x, value) knots."""
    for (x0, a), (x1, b) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return a + (b - a) * (x - x0) / max(1, x1 - x0)
    return points[-1][1]


def _gap(x, room, row, lengths):
    """Is this pixel of a dry stretch bare? A row starts late or stops early by its typed length; negative lengths start at the left."""
    n = lengths[row % len(lengths)]
    return x < -n if n < 0 else room - x <= n if n > 0 else False


def brush(s, x0, y0, length, upper, lower, dry=(), bristles=((0.18, 4), (0.45, 5), (0.7, 3)), body=3, shade=2, under=None, birth=True):
    """A brush stroke along x. upper, lower: typed knots of its two edges. dry: (from, to, lengths): between from and to every bristle
    row misses a stretch of its own typed length. bristles: (place across the stroke, step) of the streaks a real brush leaves."""
    for x in range(length):
        a, b = knots(upper, x), knots(lower, x)
        for y in range(math.floor(a), math.ceil(b)):
            u = (y - a) / max(1.0, b - a)
            c = shade if u > 0.78 else body
            for place, step in bristles:
                wander = place + 0.05 * math.sin(x * 0.11 + place * 9)
                if abs(u - wander) < 0.6 / max(1.0, b - a):
                    c = step
            if any(f <= x < t and _gap(x - f, t - f, y - y0, lengths) for f, t, lengths in dry):
                continue
            s.dot(x0 + x, y0 + y, c, x / length if birth else 0.0)
        if under:
            s.dot(x0 + x, y0 + math.ceil(b), under, x / length if birth else 0.0, under=True)


def stroke(s, points, widths, c=4, dark=None, birth=(0.0, 1.0), group=0, n=480):
    """A line through typed points with typed widths, lit on its upper left edge."""
    line = s.curve(points, n)
    for i, (x, y, a) in enumerate(line):
        t = i / (len(line) - 1)
        w = knots(list(zip([j / (len(widths) - 1) for j in range(len(widths))], widths)), t)
        k = -w / 2
        while k <= w / 2:
            px, py = x - math.sin(math.radians(a)) * k, y + math.cos(math.radians(a)) * k
            lit = -math.sin(math.radians(a)) * k * -0.6 + math.cos(math.radians(a)) * k * -0.8 > 0.4
            s.dot(px, py, c + 1 if isinstance(c, int) and lit else c if not dark or k * (1 if math.cos(math.radians(a)) > 0 else -1) < w / 2 - 1 else dark, birth[0] + (birth[1] - birth[0]) * t, group)
            k += 0.45


def polygon(s, points, c, birth=0.0, group=0):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    for y in range(math.floor(min(ys)), math.ceil(max(ys)) + 1):
        for x in range(math.floor(min(xs)), math.ceil(max(xs)) + 1):
            inside, j = False, len(points) - 1
            for i, (xi, yi) in enumerate(points):
                xj, yj = points[j]
                if (yi > y + 0.5) != (yj > y + 0.5) and x + 0.5 < (xj - xi) * (y + 0.5 - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                s.dot(x, y, c, birth, group)


# ---- marks on the ground: a rim painted with one brush, a scorched ground, a sign in the middle ---------------------------
def rim(s, y=0):
    s.box("rim", 0, y, 256, 16)
    brush(s, 0, y, 256, [(0, 6), (14, 4), (40, 5), (66, 3), (92, 5), (118, 4), (150, 2), (176, 5), (205, 4), (232, 3), (256, 6)],
          [(0, 9), (18, 12), (44, 11), (72, 13), (96, 10), (124, 12), (158, 14), (182, 11), (210, 12), (240, 13), (256, 9)],
          dry=[(26, 52, (0, 9, 0, 0, 17, 4, 0, 12, 0, 0, 6)), (104, 132, (5, 0, 0, 14, 22, 8, 0, 0, 11, 3)), (176, 200, (0, 0, 7, 0, 13, 0, 18, 5, 0)), (240, 256, (3, 9, 0, 14, 6, 0, 11, 2, 8))], under=INK)
    for x, yy in ((22, 1), (23, 2), (74, 0), (130, 1), (131, 0), (197, 1), (238, 0)):       # splashes outside the stroke
        s.dot(x, y + yy, 3, x / 256)


def ground(s, x, y):
    """Short scorched brush marks that point towards the middle of the tile, with bare ground between them."""
    s.box("ground", x, y, 64, 64)
    for px, py, a, length, w, dark in ((4, 6, 24, 19, 4, 1), (27, 3, 12, 25, 5, 0), (50, 10, 38, 15, 3, 1), (10, 19, 18, 26, 5, 0), (38, 22, 30, 18, 4, 1), (57, 27, 15, 14, 3, 0), (2, 33, 32, 17, 4, 1), (22, 36, 9, 30, 5, 0),
                                       (47, 41, 26, 19, 4, 1), (8, 49, 20, 22, 4, 0), (33, 53, 35, 15, 3, 1), (52, 56, 11, 20, 4, 0)):
        for ox in (-64, 0, 64):
            for oy in (-64, 0, 64):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                for i in range(length):
                    half = w / 2 * min(1.0, i / 3 + 0.3) * min(1.0, (length - i) / 6)
                    for k in np.arange(-half, half + 0.1, 0.8):
                        if i > length * 0.6 and int(k * 2 + i) % 3 == 0:
                            continue
                        s.dot(px + ox + ca * i - sa * k, py + oy + sa * i + ca * k, (2 if k < 0 else 1) if dark else INK if k > 0 else CHAR)


def fissure(s, points, widths, birth):
    """A crack: straight pieces with hard corners, dark, a thin glowing line in its depth and a lit edge on one side."""
    for part in range(3):                                                # lit edge, dark body, glow
        total = len(points) - 1
        for j, ((x0, y0), (x1, y1)) in enumerate(zip(points, points[1:])):
            n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
            for i in range(n + 1):
                t = i / n
                w = widths[j] + (widths[j + 1] - widths[j]) * t
                x, y, b = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, birth[0] + (birth[1] - birth[0]) * (j + t) / total
                if part == 0 and w > 1.4:
                    for k in range(int(w)):
                        s.dot(x - w / 2 + k, y - w / 2 - 1, 3, b, under=True)
                elif part == 1:
                    for u in np.arange(-w / 2, w / 2, 0.7):
                        for v in np.arange(-w / 2, w / 2, 0.7):
                            s.dot(x + u, y + v, INK, b)
                elif part == 2 and w > 2.2:
                    s.dot(x, y, 4 if w > 3.4 else 3, b)


def crack(s, x, y):
    """The sign of the kit: the ground splits where something heavy will land. Five typed cracks of different length."""
    s.box("sign", x, y, 72, 72)
    cx, cy = x + 33, y + 39
    for points, widths in (([(0, 0), (6, -9), (5, -15), (17, -24), (18, -31), (25, -38)], (6, 5, 5, 3, 2, 1)), ([(0, 0), (-9, -4), (-13, -13), (-22, -15), (-27, -25)], (6, 5, 4, 3, 1)),
                           ([(0, 0), (11, 3), (17, 1), (25, 8), (37, 9)], (5, 5, 3, 3, 1)), ([(0, 0), (-3, 9), (3, 15), (-2, 24), (0, 31)], (6, 4, 4, 2, 1)), ([(0, 0), (-10, 5), (-15, 12), (-26, 13), (-31, 19)], (5, 4, 3, 2, 1)),
                           ([(5, -15), (-2, -22), (-1, -30)], (3, 2, 1)), ([(17, 1), (23, -8), (32, -10)], (3, 2, 1)), ([(3, 15), (13, 20), (15, 27)], (3, 2, 1)), ([(-22, -15), (-32, -13)], (2, 1))):
        fissure(s, [(cx + a, cy + b) for a, b in points], widths, (0.0, 0.9))


def mark():
    s = Sheet()
    rim(s)
    ground(s, 0, 18)
    crack(s, 66, 18)
    dust(s)
    return s


PUFF = [["....455......", "..455554.45..", ".45555554554.", "4555444444543", "4454433344433", ".433322333322", "..2222..2222."],
        ["...445...", ".4455444.", "445544433", "444433332", ".3333222.", "...222..."], ["..44..", ".45443", "444332", ".3322."],
        [".....445....", "..44455544..", ".44555544433", "4455444433..", "44443333....", ".333322.....", "..22........"]]


def dust(s):
    for i, rows in enumerate(PUFF):
        x, y = 140 + (i % 2) * 14, 18 + (i // 2) * 10
        s.box(f"puff{i + 1}", x, y, 13, 9)
        s.rows(x, y, rows)
    s.box("stone1", 170, 18, 7, 6); s.rows(170, 18, [".454..", "544332", "433222", ".2221."])
    s.box("stone2", 178, 18, 5, 4); s.rows(178, 18, [".44.", "4332", ".21."])


# ---- slash: one stroke with a loaded brush, thin at both ends, dry at the tail -------------------------------------------
def slash():
    s = Sheet()
    s.box("stroke", 0, 0, 220, 30)
    brush(s, 0, 0, 220, [(0, 21), (12, 17), (34, 11), (70, 5), (112, 2), (150, 2), (182, 6), (206, 12), (220, 17)], [(0, 22), (16, 21), (40, 22), (78, 23), (116, 24), (152, 22), (184, 19), (208, 18), (220, 18)],
          dry=[(0, 96, (-22, -41, -8, -57, -30, -12, -66, -25, -48, -4, -36, -74, -18, -52, -9, -28)), (96, 220, (0, 0, 0, 16, 0, 0, 34, 9, 0, 0, 0, 22, 5))], bristles=((0.06, 5), (0.16, 5), (0.40, 3), (0.62, 4), (0.84, 2)), body=4, shade=2)
    for x, y in ((40, 26), (58, 27), (61, 28), (90, 27), (24, 25), (128, 27), (30, 28)):
        s.dot(x, y, 3, x / 220)
    return s


# ---- fire: three tongues, four drawings each -----------------------------------------------------------------------------
def tongue(s, x, y, licks, foot):
    """One drawing. licks: (place at the foot, direction, length, width, bend) of every tip, typed; the same licks, shorter and
    thinner, make the hotter flame inside."""
    for step, long, thin in ((1, 1.0, 1.0), (2, 0.86, 0.76), (3, 0.70, 0.55), (4, 0.50, 0.36), (5, 0.30, 0.20)):
        for at, a, length, width, bend in licks:
            s.blade(x + at, y, a, length * long, width * thin, bend, tone=(step, step), rib=None, belly=0.26)
        for i in range(int(foot * thin)):                                # they stand on one common bed
            for j in range(int(7 * long)):
                s.dot(x - foot * thin / 2 + i, y - j, step)


def flames():
    s = Sheet()
    big = ([(0, -100, 74, 26, 34), (-10, -112, 40, 17, 44), (11, -72, 46, 18, -40)], [(2, -84, 68, 27, -30), (-11, -98, 50, 17, 36), (12, -80, 32, 15, -44)],
           [(-2, -96, 75, 24, 26), (-12, -118, 32, 15, 52), (9, -66, 54, 19, -48)], [(1, -78, 63, 27, -34), (-9, -108, 46, 18, 40), (13, -88, 27, 14, -30)])
    for i, licks in enumerate(big):
        s.box(f"big{i + 1}", i * 48, 0, 48, 78)
        tongue(s, i * 48 + 24, 77, licks, 32)
    mid = ([(0, -98, 46, 19, 36), (8, -70, 28, 13, -40)], [(1, -82, 41, 20, -34), (-8, -108, 29, 13, 42)], [(0, -94, 48, 18, 28), (-7, -120, 22, 12, 50)], [(1, -84, 38, 20, -38), (8, -76, 26, 12, -30)])
    for i, licks in enumerate(mid):
        s.box(f"mid{i + 1}", i * 34, 80, 34, 50)
        tongue(s, i * 34 + 17, 129, licks, 22)
    low = ([(0, -96, 25, 14, 34)], [(0, -82, 20, 15, -30)], [(0, -92, 27, 13, 40), (5, -70, 13, 7, -30)], [(0, -86, 21, 14, -36)])
    for i, licks in enumerate(low):
        s.box(f"low{i + 1}", 138 + i * 24, 80, 24, 30)
        tongue(s, 138 + i * 24 + 12, 109, licks, 16)
    for i, rows in enumerate((["..4..", ".454.", "4553.", ".43.."], [".5.", "454", ".4."], ["4.", "54"], ["..3.", ".43.", "44.."])):
        s.box(f"spark{i + 1}", 196 + i * 7, 0, 6, 5)
        s.rows(196 + i * 7, 0, rows)
    return s


# ---- portal: a torn edge and the place behind it, in four layers that move against each other -----------------------------
TORN = [  # how far the edge reaches inwards, typed every 6 pixels, three drawings
    [4, 6, 3, 5, 8, 4, 3, 6, 5, 9, 5, 3, 4, 7, 4, 6, 3, 5, 10, 5, 4, 6],
    [5, 4, 4, 7, 5, 3, 5, 8, 4, 6, 4, 4, 6, 5, 3, 8, 5, 4, 7, 4, 5, 5],
    [3, 5, 6, 4, 6, 5, 4, 5, 7, 7, 3, 5, 5, 4, 5, 6, 4, 7, 6, 3, 6, 4]]
OUTER = [(0, 0), (7, 0), (9, 3), (12, 1), (26, 0), (31, 2), (34, 2), (37, 0), (58, 0), (61, 4), (65, 2), (69, 0), (92, 1), (96, 3), (99, 0), (126, 0)]      # bites from outside
SKY = [(0, 1, 0), (9, 1, 0), (21, 2, 1), (40, 3, 2), (62, 4, 3), (82, 5, 4), (96, 5, 5)]      # row, step above it, step below it


def portal():
    s = Sheet()
    for f, depth in enumerate(TORN):
        s.box(f"rim{f + 1}", 0, f * 14, 126, 12)
        for x in range(126):
            d = knots([(i * 6, v) for i, v in enumerate(depth)], x)
            for y in range(int(d) + 1):
                if y >= knots(OUTER, (x + f * 37) % 126):
                    s.dot(x, f * 14 + y, 4 if y < 2 else 5 if y < d * 0.5 else 4 if y < d - 2 else 3 if y < d - 1 else 2)
    s.box("sky", 0, 44, 112, 96)
    for y in range(96):
        for x in range(112):
            for (y0, _, c), (y1, _, d) in zip(SKY, SKY[1:]):
                if y0 <= y < y1:                                        # a band ends in a woven edge three rows high, not in a gradient
                    left = y1 - y
                    s.dot(x, 44 + y, d if left <= 1 and x % 4 != 1 or left == 2 and (x + y) % 2 == 0 or left == 3 and x % 4 == 3 else c)
    for x0, y0, w, step in ((6, 74, 30, 4), (14, 77, 40, 4), (62, 66, 38, 3), (54, 69, 27, 3), (84, 88, 24, 4), (20, 92, 34, 5), (70, 52, 21, 2)):    # flat evening clouds
        for x in range(w):
            for j in range(1 + (3 < x < w - 5) + (8 < x < w - 12)):
                s.dot(x0 + x, 44 + y0 - 44 + j if False else y0 + j + 30 if y0 + j + 30 < 140 else 139, step + (j == 0 and x % 7 != 2))
    for y in range(-10, 11):                                             # a low sun, cut by one cloud
        for x in range(-10, 11):
            if x * x + y * y <= 100 and y not in (3, 4, 7):
                s.dot(50 + x, 44 + 36 + y, 5)
    s.box("far", 126, 152, 126, 68)
    ridge = [(0, 25), (12, 17), (20, 20), (31, 8), (37, 11), (44, 4), (52, 13), (63, 18), (74, 14), (86, 21), (99, 12), (107, 15), (118, 9), (126, 14)]
    for x in range(126):
        top = int(knots(ridge, x))
        for y in range(top, 68):
            face = knots(ridge, x + 3) > knots(ridge, x) + 0.2           # slopes that look at the light
            s.dot(126 + x, 152 + y, 4 if y < top + 1 else 3 if face and y < top + 8 - (x % 4) or y > 30 + 3 * math.sin(x * 0.13) + 2 * math.sin(x * 0.31) else 2)
    s.box("near", 114, 90, 126, 62)
    hill = [(0, 33), (18, 26), (34, 29), (52, 40), (66, 45), (80, 42), (97, 31), (112, 27), (126, 32)]
    for x in range(126):
        top = int(knots(hill, x))
        for y in range(top, 62):
            s.dot(114 + x, 90 + y, 2 if y == top else 1)
    for x, h, w in ((15, 17, 11), (25, 9, 8), (45, 12, 8), (51, 18, 11), (84, 10, 8), (101, 18, 12)):       # tree crowns, typed sizes
        base = int(knots(hill, x)) + 3
        for u in range(-w // 2, w // 2 + 1):
            for v in range(h):
                if (u / (w / 2 + 0.3)) ** 2 + ((v - h * 0.45) / (h * 0.5)) ** 2 <= 1:
                    s.dot(114 + x + u, 90 + base - h + v, 2 if u + v * 0.9 < h * 0.22 and (u * 3 + v) % 5 != 0 else 1)
    for y in range(40, 62):                                              # a path that leads there
        w = 1 + (y - 40) * 0.42
        c = 114 + 66 + 5 * math.sin((y - 40) * 0.21)
        for x in range(int(c - w), int(c + w) + 1):
            s.dot(x, 90 + y, 3 if x < c + w - 1 else 2)
    s.box("bough", 0, 142, 74, 44)                                       # a dark bough right behind the opening
    stroke(s, [(-3, 141), (12, 144), (24, 143), (36, 149), (47, 148)], (4, 4, 3, 2, 1), 0)
    stroke(s, [(14, 144), (19, 152), (26, 156)], (2, 2, 1), 0)
    for x, y, a, n in ((8, 145, 110, 9), (30, 147, 45, 8), (36, 149, 100, 9), (42, 149, 20, 7), (47, 148, 65, 8), (22, 154, 105, 9), (26, 156, 30, 8)):
        s.blade(x, y, a, n, 5, 18, tone=(1, 0), rib=None)
    for i, rows in enumerate((["45.", ".43"], [".5", "44", "3."], ["554", ".33"], ["4.", "53"], ["5"])):
        s.box(f"bit{i + 1}", 80 + i * 5, 142, 4, 4)
        s.rows(80 + i * 5, 142, rows)
    return s


# ---- corners for the other screen effects: the same idea as the frost, other gestures -------------------------------------
def health():
    """Brambles: dark red canes with typed thorns creep in from all four corners, each one another length."""
    s = Sheet()

    def cane(points, widths, thorns, birth, group):
        stroke(s, points, [w + 1.6 for w in widths], INKRED, birth=birth, group=group)
        stroke(s, points, widths, 2, 1, birth=birth, group=group)
        line = s.curve(points, 160)
        for i, (t, side, n) in enumerate(thorns):
            x, y, d = line[int(t * (len(line) - 1))]
            b = birth[0] + (birth[1] - birth[0]) * t
            s.blade(x, y, d + side * 68, n, n * 0.42, side * -22, (b, min(1.0, b + 0.1)), group, (4, 2), None, 0.1)
    s.box("tl", 0, 0, 128, 92, slot="top_left", offset=[0, 0], delay=0.0)
    cane([(-6, 74), (18, 58), (30, 34), (56, 20), (88, 24), (116, 14)], (8, 7, 6, 4, 3, 1), ((0.10, 1, 10), (0.21, -1, 13), (0.33, 1, 9), (0.42, -1, 11), (0.55, 1, 14), (0.66, -1, 9), (0.76, 1, 8), (0.88, -1, 7)), (0.0, 0.9), 0)
    cane([(-5, 26), (22, 22), (44, 6), (62, -6)], (6, 5, 4, 3), ((0.2, 1, 9), (0.45, -1, 10), (0.7, 1, 8)), (0.05, 0.6), 1)
    s.box("br", 0, 94, 124, 104, slot="bottom_right", offset=[0, 0], delay=0.08)
    cane([(130, 116), (104, 126), (92, 150), (66, 168), (38, 164), (10, 176)], (9, 8, 6, 5, 3, 1), ((0.12, -1, 12), (0.22, 1, 9), (0.35, -1, 14), (0.47, 1, 11), (0.58, -1, 9), (0.70, 1, 12), (0.82, -1, 8), (0.92, 1, 6)), (0.0, 0.92), 2)
    cane([(128, 168), (104, 176), (88, 200)], (6, 5, 3), ((0.3, -1, 10), (0.6, 1, 9)), (0.05, 0.6), 3)
    s.box("tr", 130, 0, 84, 66, slot="top_right", offset=[0, 0], delay=0.25)
    cane([(220, 52), (198, 40), (186, 20), (162, 14), (138, 20)], (6, 5, 4, 3, 1), ((0.15, 1, 9), (0.32, -1, 11), (0.5, 1, 8), (0.68, -1, 9), (0.86, 1, 6)), (0.0, 0.9), 4)
    s.box("bl", 130, 70, 74, 62, slot="bottom_left", offset=[0, 0], delay=0.32)
    cane([(124, 92), (146, 100), (156, 116), (178, 120), (196, 112)], (6, 5, 4, 3, 1), ((0.18, -1, 10), (0.36, 1, 8), (0.52, -1, 9), (0.74, -1, 7)), (0.0, 0.9), 5)
    return s


def ink_arms():
    """Arms of darkness: long, curled, each with typed side shoots; a thin rim shows the tint."""
    s = Sheet()

    def arm(points, widths, shoots, birth, group):
        stroke(s, points, [w + 2 for w in widths], 2, birth=birth, group=group)
        stroke(s, [(x, y + 1) for x, y in points], widths, INKBLUE, birth=birth, group=group)
        line = s.curve(points, 120)
        for t, a, n, w, bend in shoots:
            x, y, d = line[int(t * (len(line) - 1))]
            b = birth[0] + (birth[1] - birth[0]) * t
            s.blade(x, y, d + a, n, w, bend, (b, min(1.0, b + 0.3)), group, (2, INKBLUE), None, 0.12)
    s.box("low", 0, 0, 170, 128, slot="bottom_left", offset=[0, 0], delay=0.0)
    arm([(-8, 60), (22, 58), (44, 40), (52, 18), (40, 6), (30, 12)], (20, 17, 11, 7, 4, 1), ((0.25, 50, 26, 8, -40), (0.45, -70, 20, 6, 50), (0.62, 48, 17, 5, -60)), (0.0, 0.9), 0)
    arm([(-6, 112), (34, 104), (66, 86), (92, 82), (108, 94), (98, 104)], (26, 21, 14, 9, 5, 1), ((0.22, -52, 30, 9, 44), (0.40, -60, 24, 7, 50), (0.55, 55, 18, 6, -40), (0.70, -64, 15, 5, 60)), (0.05, 0.95), 1)
    arm([(24, 136), (72, 124), (108, 118), (134, 127)], (18, 13, 7, 1), ((0.35, -48, 18, 6, 40), (0.6, -55, 13, 4, 40)), (0.15, 1.0), 2)
    s.box("high", 0, 130, 150, 104, slot="top_right", offset=[0, 0], delay=0.15)
    arm([(156, 150), (118, 150), (88, 166), (74, 188), (84, 202), (94, 194)], (24, 19, 12, 8, 4, 1), ((0.25, 50, 26, 8, -46), (0.42, -58, 21, 7, 48), (0.6, 60, 16, 5, -50)), (0.0, 0.9), 3)
    arm([(144, 124), (124, 178), (128, 208), (112, 224)], (20, 13, 8, 1), ((0.4, 60, 20, 7, -40), (0.65, -56, 14, 5, 40)), (0.1, 0.95), 4)
    return s


def vines():
    """Poison: a creeper with typed leaves and two toadstools, one shoot from above."""
    s = Sheet()

    def creeper(points, leaves, birth, group):
        stroke(s, points, (5, 4, 3, 2, 1), 1, birth=birth, group=group)
        line = s.curve(points, 120)
        for t, a, n, w in leaves:
            x, y, d = line[int(t * (len(line) - 1))]
            b = birth[0] + (birth[1] - birth[0]) * t
            s.blade(x, y, d + a, n, w, -20 if a > 0 else 20, (b, min(1.0, b + 0.15)), group, (4, 2), 1, 0.32)
    s.box("low", 0, 0, 150, 120, slot="bottom_left", offset=[0, 0], delay=0.0)
    creeper([(4, 126), (12, 92), (6, 62), (18, 34), (10, 8)], [(0.12, 62, 22, 11), (0.24, -58, 17, 9), (0.36, 55, 26, 13), (0.50, -60, 15, 8), (0.60, 58, 21, 10), (0.74, 64, 14, 8), (0.86, -50, 12, 6), (0.97, 10, 12, 5)], (0.0, 0.85), 0)
    creeper([(-6, 112), (32, 106), (62, 113), (92, 104), (118, 110)], [(0.16, -64, 21, 11), (0.30, 50, 14, 8), (0.42, -58, 26, 13), (0.56, -70, 15, 8), (0.68, 55, 11, 6), (0.80, -55, 18, 9), (0.97, -8, 14, 6)], (0.1, 0.95), 1)
    for x, y, rows in ((34, 86, ["....555444....", "..5544444333..", ".554554443333.", "55444444335332", "54444333333322", ".222222222222.", "....DEEF......", "....DEEF......", "....DEEF......", "...DEEEFF.....", "...DEEEFF....."]),
                       (52, 97, ["..5544..", ".544453.", "54444332", ".222222.", "..DEF...", "..DEF...", ".DEEFF.."])):
        s.rows(x, y, rows, {"D": (0xE8, 0xDD, 0xB8), "E": (0xC4, 0xB4, 0x90), "F": (0x7E, 0x70, 0x62)}, 0.7, 2)
    s.box("high", 152, 0, 100, 92, slot="top_right", offset=[0, 0], delay=0.25)
    creeper([(256, 4), (232, 16), (222, 38), (204, 52), (196, 74)], [(0.10, 60, 17, 9), (0.22, -62, 22, 11), (0.36, 58, 25, 12), (0.50, -56, 16, 8), (0.62, 62, 18, 9), (0.76, -60, 13, 7), (0.98, 6, 13, 6)], (0.0, 0.9), 3)
    return s


RUNES = ["#..#/##.#/#.##/#..#/#..#", "..#/.##/#.#/..#/..#", "#.#/#.#/###/.#./.#.", ".##./#..#/..##/.#../#...", "#../##./#.#/##./#..", ".#./###/.#./.#./#.#", "##./..#/.##/#../###", "#..#/.##./.##./#..#", "#/#/#/./#", ".#./#.#/.#./###/.#.", "#.../###./#..#/###.", "##/#./##/#./#."]


def circle_of_runes():
    """A calm circle: two thin lines, carved letters with uneven gaps, a sprig over a crescent in the middle."""
    s = Sheet()
    s.box("rim", 0, 0, 256, 16)
    brush(s, 0, 0, 256, [(0, 1), (70, 0), (150, 1), (256, 1)], [(0, 2), (60, 3), (130, 2), (200, 3), (256, 2)], bristles=(), body=4, shade=3, under=INK)
    brush(s, 0, 0, 256, [(0, 13), (90, 13), (180, 12), (256, 13)], [(0, 14), (110, 14), (190, 14), (256, 14)], dry=[(150, 186, (4, 9))], bristles=(), body=3, shade=3, under=INK)
    x = 3
    for i, gap in enumerate((4, 7, 3, 5, 14, 4, 3, 8, 4, 5, 11, 3, 6, 4, 9, 4, 5, 3, 16, 4, 6, 3, 8, 5, 4, 12, 3, 5, 4, 7)):
        rune = RUNES[(i * 5 + i // 4) % 12].split("/")
        if x + len(rune[0]) > 254:
            break
        for j, row in enumerate(rune):
            for k, ch in enumerate(row):
                if ch == "#":
                    s.dot(x + k + 1, 6 + j + 1, INK, x / 256)
                    s.dot(x + k, 6 + j, 5 if j == 0 else 4, x / 256)
        x += len(rune[0]) + gap
    s.box("ground", 0, 18, 64, 64)
    s.box("sign", 66, 18, 80, 80)
    cx, cy = 106, 58
    for a in np.arange(38, 322, 0.6):                                    # crescent, open to the right, thicker at the lower left
        t = (a - 38) / 284
        w = 1 + 6.5 * math.sin(math.pi * t) ** 1.4 * (1.15 if t < 0.6 else 0.9)
        for k in np.arange(0, w, 0.5):
            r_ = 30 - k
            s.dot(cx + math.cos(math.radians(a)) * r_, cy + math.sin(math.radians(a)) * r_, 5 if k < 1 and 150 < a < 300 else 4 if k < w - 1.2 else 2, 0.5 * t)
    stroke(s, [(98, 88), (103, 72), (109, 56), (121, 40), (128, 27)], (3, 2.4, 2, 1.4, 1), 3, birth=(0.3, 0.8))
    for x, y, a, n, w in ((102, 74, -150, 13, 6), (105, 67, -20, 16, 7), (107, 61, -140, 17, 8), (111, 53, 2, 15, 7), (114, 49, -132, 14, 6), (119, 43, 12, 12, 5), (122, 38, -118, 11, 5), (127, 30, -75, 10, 4)):
        s.blade(x, y, a, n, w, 16 if a > -90 else -16, (0.5 + (88 - y) / 160, 0.62 + (88 - y) / 160), 0, (5, 3), 2, 0.4)
    for x, y in ((86, 34), (133, 74), (76, 77)):
        s.rows(x, y, ["..4..", ".454.", "45543", ".433.", "..3.."], birth=0.85)
    return s


INKBLUE = (0x0D, 0x0A, 0x16)
INKRED = (0x1C, 0x08, 0x12)
SHEETS = {"frost": frost, "petals": petals, "mark": mark, "slash": slash, "flames": flames, "portal": portal, "health": health, "ink": ink_arms, "vines": vines, "runes": circle_of_runes}


def look(s, tint="#7FB7E6", back=(38, 54, 94), scale=3):
    import pack_art
    ramp = pack_art.make_ramp(tint)
    im = Image.new("RGB", (s.w, s.h), back)
    for y in range(s.h):
        for x in range(s.w):
            if s.on[y, x]:
                r, g, b = map(int, s.rgb[y, x])
                im.putpixel((x, y), ramp[r // 51] if r == g == b else (r, g, b))
    return im.resize((s.w * scale, s.h * scale), Image.NEAREST)


def save(name, folder=OUT):
    """NAME.png is the drawing, NAME-birth.png tells when (red) and with which group (green) a pixel appears, NAME.json the pieces."""
    s = SHEETS[name]()
    folder.mkdir(parents=True, exist_ok=True)
    s.image().save(folder / f"{name}.png", optimize=False)
    time = np.zeros((s.h, s.w, 4), np.uint8)
    time[..., 0], time[..., 1], time[..., 3] = np.clip(s.birth * 255, 0, 255), s.group, 255
    from core_shader_kit import write_png                                # plain PNGs that the kit reads without Pillow
    (folder / f"{name}.png").write_bytes(write_png(s.w, s.h, np.asarray(s.image()).tobytes()))
    (folder / f"{name}-birth.png").write_bytes(write_png(s.w, s.h, time.tobytes()))
    (folder / f"{name}.json").write_text(json.dumps({"tint": TINTS[name], "pieces": s.pieces}, indent=1) + "\n")


TINTS = {"frost": "#7FB7E6", "petals": "#F29BB2", "mark": "#E8613A", "slash": "#DCE6EE", "flames": "#EA6A24", "portal": "#F29BB2", "health": "#8E1F2C", "ink": "#6A3C96", "vines": "#6F9A3A", "runes": "#D8B45A"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("draw")
    p.add_argument("name", nargs="*")
    p.add_argument("--out", default=str(OUT))
    p = sub.add_parser("look")
    p.add_argument("name", choices=SHEETS)
    p.add_argument("out")
    p.add_argument("--tint")
    sub.add_parser("names")
    a = parser.parse_args(argv)
    if a.cmd == "draw":
        for name in a.name or SHEETS:
            save(name, Path(a.out))
            print(name)
    elif a.cmd == "look":
        look(SHEETS[a.name](), a.tint or TINTS[a.name]).save(a.out)
    else:
        for name in SHEETS:
            print(name + ": " + ", ".join(f"{k} {v['box'][2]}x{v['box'][3]}" for k, v in SHEETS[name]().pieces.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

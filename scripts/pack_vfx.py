#!/usr/bin/env python3
"""Draw attack and skill effects as pixel-art frames. Used by pack_kit.py.

    python pack_vfx.py sheet out.png                                   # every effect in four palettes, as film strips
    python pack_vfx.py draw out.png --kind slash --ramp petal --motif petal --frames 10

Each effect is a list of square frames. 16 pixels are one block at scale 1, the density of normal items and blocks.
Alpha has three steps only (255, 190, 110), so edges stay crisp. Needs Pillow and numpy.
"""
from __future__ import annotations

import argparse
import math
import random

import numpy as np
from PIL import Image

from pack_art import _free, drawing
from pack_art import ramp as get_ramp

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32
MOTIFS = {  # small sprites, level per cell; two or three sizes so that they can shrink while they fly
    "petal": ([".54", "543", "43."], ["54", "43"], ["4"]), "drop": ([".5.", "543", "543", ".3."], [".5", "43"], ["5"]),
    "leaf": (["..4.", ".453", "4533", ".3.."], [".4.", "453", ".3."], ["4"]), "flake": (["5.5.5", ".454.", "54545", ".454.", "5.5.5"], [".5.", "545", ".5."], ["5"]),
    "spark": (["..5..", "..5..", "55555", "..5..", "..5.."], [".5.", "555", ".5."], ["5"]), "ember": (["54", "43"], ["5"], ["4"]),
    "star": (["..5..", ".554.", "55544", ".444.", ".4.3."], [".5.", "554", ".4."], ["5"]), "none": ((), (), ()),
    "coin": ([".55.", "5445", "5445", ".43."], ["55", "43"], ["5"]), "sand": (["5..4", "..5.", "4..5"], ["5.", ".4"], ["4"]), "skull": ([".555.", "50504", "55544", ".404."], ["555", "505", "444"], ["5"]),
    "bone": (["5..4", ".54.", ".45.", "4..5"], ["5.", ".4"], ["4"]), "smoke": ([".43.", "4433", "3332", ".32."], [".3.", "332", ".2."], ["2"]), "bolt": (["..55", ".54.", "554.", ".5..", "5..."], [".5", "54", "5."], ["5"]),
    "feather": (["..55", ".544", "543.", "4..."], [".5", "54"], ["4"]), "shard": (["..5", ".54", "543", "43."], [".5", "43"], ["4"]),
}


def add_motif(name: str, spec, base=None) -> None:
    """Small sprites that fly with an effect: {"rows": [...]} with digits 0-5, or {"sizes": [large, middle, small]}, or a PNG.
    Only the brightness counts; the colour is the accent of the effect."""
    _free("motif", name, MOTIFS)
    if isinstance(spec, dict) and "sizes" in spec:
        sizes = [tuple(drawing(rows) and rows) for rows in spec["sizes"]]
        if not 1 <= len(sizes) <= 3:
            raise ValueError(f"motif {name!r}: give one to three sizes")
    else:
        rows = spec if isinstance(spec, (list, tuple)) else spec.get("rows", ()) if isinstance(spec, dict) else ()
        if any(c not in ".012345" for row in rows for c in row):
            raise ValueError(f"motif {name!r}: use the digits 0-5 only, its colour comes from the effect")
        s = drawing(spec, base=base)
        if max(s.w, s.h) > 7:
            raise ValueError(f"motif {name!r} is {s.w}x{s.h}; at most 7x7")
        light = lambda c: sum(k * v for k, v in zip((0.3, 0.59, 0.11), get_ramp(c[0])[c[1]])) if c[0].startswith("=") else None
        cell = lambda c: "." if c is None else str(c[1] if light(c) is None else min(5, int(light(c) / 43)))
        rows = tuple("".join(cell(s.px.get((x, y))) for x in range(s.w)) for y in range(s.h))
        sizes = [rows, tuple(r[::2] for r in rows[::2])]
    if any(c not in ".012345" for rows in sizes for row in rows for c in row):
        raise ValueError(f"motif {name!r}: use the digits 0-5 only, its colour comes from the effect")
    MOTIFS[name] = tuple([*sizes, ("5",)][:3]) if len(sizes) < 3 else tuple(sizes)


class Frame:
    """Levels and alpha on a grid with polar helpers. Forward (away from the player) is up."""

    def __init__(self, size):
        self.n = size
        self.level, self.alpha, self.second = np.full((size, size), -1.0), np.zeros((size, size)), np.zeros((size, size), bool)
        c = (size - 1) / 2
        self.y, self.x = np.mgrid[0:size, 0:size]
        self.dx, self.dy = (self.x - c) / (size / 2), (c - self.y) / (size / 2)          # -1..1, dy up
        self.r, self.angle = np.hypot(self.dx, self.dy), np.degrees(np.arctan2(self.dx, self.dy))      # 0 = forward, clockwise
        self.dither = np.tile(BAYER, (size // 4 + 1, size // 4 + 1))[:size, :size]

    def put(self, mask, level, alpha=1.0, second=False):
        """Draw where mask; the brighter cell wins. alpha below 1 first thins out by dithering, then fades."""
        level, alpha = np.broadcast_to(level, self.r.shape), np.broadcast_to(alpha, self.r.shape)
        keep = mask & (alpha > self.dither * 0.85) & (level > self.level)
        self.level[keep], self.alpha[keep], self.second[keep] = level[keep], np.clip(alpha, 0, 1)[keep], second
        return self

    def sprite(self, rows, cx, cy, second=True, dim=0):
        """Stamp a motif at pixel position (cx, cy)."""
        if not rows:
            return
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                x, y = round(cx - len(row) / 2 + i), round(cy - len(rows) / 2 + j)
                if ch != "." and 0 <= x < self.n and 0 <= y < self.n:
                    self.level[y, x], self.alpha[y, x], self.second[y, x] = max(0, int(ch) - dim), 1, second

    def image(self, main, accent):
        a, b = np.array(get_ramp(main)), np.array(get_ramp(accent))
        lev = np.clip(np.rint(self.level), 0, 5).astype(int)
        rgb = np.where(self.second[..., None], b[lev], a[lev])
        alpha = np.where(self.level < -0.5, 0, np.where(self.alpha > 0.66, 255, np.where(self.alpha > 0.33, 190, 110)))
        return Image.fromarray(np.dstack([rgb, alpha]).astype("uint8"), "RGBA")


def _ease(t):
    return 1 - (1 - max(0, min(1, t))) ** 3


def _motes(frame, motif, seeds, t, spread=1.0, centre=(0, 0)):
    """Motif sprites that start at (angle, radius) and drift outward and down while they shrink."""
    sizes = MOTIFS[motif]
    n = frame.n
    for angle, radius, speed, start, big in seeds:
        life = (t - start) / 0.75
        if not 0 <= life <= 1 or not sizes[0]:
            continue
        r = radius + speed * spread * _ease(life)
        x = centre[0] + math.sin(math.radians(angle)) * r
        y = centre[1] + math.cos(math.radians(angle)) * r - 0.18 * life * life * (motif != "none")
        size = min(2, (0 if big else 1) + (life > 0.55) + (life > 0.85))
        frame.sprite(sizes[size], (x + 1) * n / 2, (1 - y) * n / 2, dim=int(life > 0.7))


def slash(n, count, motif, rng, sweep=210, thick=0.42, start=-105, radius=0.92):
    """A crescent that races round from the left to the right and dissolves from its tail."""
    seeds = [(start + sweep * rng.uniform(0.15, 0.95), radius * rng.uniform(0.7, 0.95), rng.uniform(0.08, 0.3), 0, rng.random() < 0.5) for _ in range(11)]
    seeds = [(a, r, s, max(0.1, (a - start) / sweep * 0.45), b) for a, r, s, _, b in seeds]
    grooves = [rng.uniform(-0.8, 0.5) for _ in range(12)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        head = start + sweep * _ease(t * 1.9)
        tail = start + sweep * _ease((t - 0.3) * 1.05) if t > 0.3 else start - 1
        u = (f.angle - tail) / max(1e-3, head - tail)                                    # 0 at the tail, 1 at the head
        where = (u >= 0) & (u <= 1)
        shape = np.where(where, np.sin(np.clip(u, 0, 1) * math.pi * 0.62) ** 0.8 * np.clip((1.02 - u) * 9, 0, 1) ** 0.5, 0)
        width = thick * shape * (1 - 0.45 * max(0, t - 0.4))
        depth = (radius - f.r) / np.maximum(width, 1e-3)                                  # 0 at the outer edge, 1 inside
        inside = where & (depth >= 0) & (depth <= 1) & (width > 0.02)
        groove = np.array(grooves)[np.clip((depth * 11).astype(int), 0, 11)]
        level = 5.3 - depth * 3.6 + groove * (depth > 0.2) + (u - 0.75) * 1.4
        fade = np.clip(1.25 - depth * 0.75, 0, 1) * np.clip(u * 2.6 + 0.35 - max(0, t - 0.55) * 1.6, 0, 1) * (1 if t < 0.6 else 1 - (t - 0.6) * 1.9)
        f.put(inside, level, fade)
        f.put(where & (np.abs(f.r - radius) < 1.6 / n) & (u > 0.25), 5, np.clip(u * 1.2, 0, 1) * (1 if t < 0.6 else 1 - (t - 0.6) * 2.4))
        _motes(f, motif, seeds, t)
        out.append(f)
    return out


def spin(n, count, motif, rng):
    """Two crescents chasing each other: a full turn."""
    half = slash(n, count, motif, rng, sweep=300, thick=0.34, start=-150)
    out = []
    for f in half:
        g = Frame(n)
        for src in (f, None):
            level, alpha, second = (f.level, f.alpha, f.second) if src else (np.rot90(f.level, 2), np.rot90(f.alpha, 2), np.rot90(f.second, 2))
            keep = level > g.level
            g.level[keep], g.alpha[keep], g.second[keep] = level[keep], alpha[keep], second[keep]
        out.append(g)
    return out


def _cut(f, middle, long, tilt, life, thick=0.2, bend=0.22):
    """One quick crescent cut through `middle`, seen from the front. tilt in degrees, 0 is level, life 0..1."""
    a = math.radians(tilt)
    dx, dy = f.dx - middle[0], f.dy - middle[1]
    along, across = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    across = across + bend * (along / long) ** 2 * long - bend * long * 0.35
    head, tail = -long + 2 * long * _ease(life * 2.8), -long + 2 * long * _ease((life - 0.4) * 1.0)
    u = (along - tail) / max(1e-3, head - tail)
    shape = np.sin(np.clip((along + long) / (2 * long), 0, 1) * math.pi) ** 0.8            # the cut is thickest in its middle, not at the head
    width = thick * shape * (1 - 0.55 * max(0, life - 0.3))
    k = across / np.maximum(width, 1e-3)
    hit = (u > 0) & (u < 1) & (k > -0.45) & (k < 1)
    f.put(hit, 5.4 - np.abs(k) * 2.8 - (1 - np.clip(u, 0, 1)) * 0.6, 1.25 - max(0, life - 0.45) * 1.5)
    return along, across


def cross(n, count, motif, rng):
    """Two curved cuts, one after the other. Sparks leave along the blades, so it stays a wound and never a flower."""
    sizes, out = MOTIFS[motif], []
    sparks = [(k, rng.uniform(-0.05, 0.12), rng.uniform(0.35, 0.95), rng.uniform(-0.1, 0.1), rng.random() < 0.5) for k in (0, 0, 0, 1, 1, 1)]
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        for k, (tilt, delay) in enumerate(((38, 0.0), (142, 0.24))):
            life = (t - delay) / 0.76
            if 0 < life < 1:
                _cut(f, (0, 0), 0.95, tilt, life)
            for which, start, reach, side, big in sparks:
                age = (life - 0.25 - start) / 0.6
                if which == k and 0 < age < 1 and sizes[0]:
                    d, a = 0.35 + reach * _ease(age), math.radians(tilt)
                    f.sprite(sizes[min(2, (not big) + (age > 0.6))], ((d * math.cos(a) - side * math.sin(a)) + 1) * n / 2, (1 - (d * math.sin(a) + side * math.cos(a)) + 0.3 * age * age) * n / 2, dim=int(age > 0.7))
        out.append(f)
    return out


def claw(n, count, motif, rng):
    """Three parallel cuts of a beast."""
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        for k in (-1, 0, 1):
            life = (t - 0.07 * (k + 1)) / 0.85
            if 0 < life < 1:
                _cut(f, (k * 0.34, -k * 0.16), 0.92 - 0.12 * abs(k), 62, life, 0.13, 0.16)
        for j, (sx, sy) in enumerate(((-0.5, -0.45), (-0.12, -0.7), (0.2, -0.5), (0.42, 0.1), (-0.3, 0.1))):
            age = (t - 0.3 - 0.05 * j) / 0.6
            if 0 < age < 1 and MOTIFS[motif][0]:                       # drops fall off the three cuts
                f.sprite(MOTIFS[motif][min(2, 1 + (age > 0.55))], (sx - 0.12 * age + 1) * n / 2, (1 - sy + 0.45 * age * age) * n / 2, dim=int(age > 0.7))
        out.append(f)
    return out


def thrust(n, count, motif, rng):
    """A lance of light that shoots forward, with speed lines and a ring at the tip."""
    return _lance(n, count, motif, rng, 0.2, (0,))


def lance(n, count, motif, rng):
    """A heavy thrust with three points, for tridents, halberds and charged stabs."""
    return _lance(n, count, motif, rng, 0.3, (0, -0.42, 0.42))


def _lance(n, count, motif, rng, thick, points):
    seeds = [(rng.uniform(-35, 35), 0.05, rng.uniform(0.3, 0.8), rng.uniform(0.1, 0.35), rng.random() < 0.4) for _ in range(8)]
    lines = [(rng.choice((-1, 1)) * rng.uniform(0.12, 0.34), rng.uniform(-0.7, 0.2), rng.uniform(0.3, 0.6)) for _ in range(7)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        tip, end = -0.95 + 1.88 * _ease(t * 2.3), -0.95 + 1.75 * _ease((t - 0.22) * 1.5)
        for x in points:
            wide, reach = (thick if x == 0 else thick * 0.6), (tip if x == 0 else tip - 0.24)
            u = (f.dy - end) / max(1e-3, reach - end)
            width = wide * np.where(u < 0.72, np.clip(u, 0, 1) ** 0.7, np.clip((1 - u) / 0.28, 0, 1) ** 0.8) * (1 - 0.55 * t)
            k = np.abs(f.dx - x * np.clip(0.55 + u * 0.45, 0, 1)) / np.maximum(width, 1e-3)
            f.put((u > 0) & (u < 1) & (k <= 1), 5.4 - k * 3 - (1 - np.clip(u, 0, 1)) * 0.8, np.clip(u * 2 + 0.3, 0, 1) * (1.2 - max(0, t - 0.5) * 1.9))
        for x, y, long in lines:
            y0 = y + 0.9 * _ease(t * 1.6)
            f.put((np.abs(f.dx - x) < 1.1 / n) & (f.dy > y0 - long * (1 - t)) & (f.dy < y0), 3.6, 1 - t * 0.9)
        if t > 0.3:
            grow = _ease((t - 0.3) * 1.6)
            ring = np.hypot(f.dx, (f.dy - 0.55) * 2.6)
            f.put(np.abs(ring - 0.18 - 0.42 * grow) < 0.05 * (1.3 - grow), 4.4 - grow, 1.1 - grow)
        _motes(f, motif, seeds, t, centre=(0, 0.35))
        out.append(f)
    return out


def shot(n, count, motif, rng):
    """Muzzle flash that faces the camera: a jagged star, then puffs of smoke that open and thin out."""
    spikes = [(k * 51 + rng.uniform(-14, 14), rng.uniform(0.55, 1)) for k in range(7)]
    puffs = [(rng.uniform(0, 360), rng.uniform(0.25, 0.62), rng.uniform(0.2, 0.34)) for _ in range(7)]
    seeds = [(rng.uniform(0, 360), 0.2, rng.uniform(0.4, 0.8), rng.uniform(0, 0.1), rng.random() < 0.4) for _ in range(9)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.5) / count
        if t > 0.12:
            age = (t - 0.12) / 0.88
            for a, far, size in puffs:
                x, y = math.sin(math.radians(a)) * far * _ease(age), math.cos(math.radians(a)) * far * _ease(age) + 0.25 * age
                d = np.hypot(f.dx - x, f.dy - y) / (size * (0.7 + 0.5 * age))
                f.put(d < 1, 3.4 - d * 1.2 - age * 1.6 - (f.dx - x - (f.dy - y)) * 1.2, 1.3 - age * 1.25 - d * 0.25, second=True)
        if t < 0.42:
            gone = t / 0.42
            for a, long in spikes:
                d = np.abs((f.angle - a + 180) % 360 - 180)
                u = f.r / (long * (0.75 + 0.25 * gone))
                f.put((u < 1) & (u > gone * 0.7) & (d < 17 * (1 - u) + 1), 5.5 - u * 2.2 - gone, 1.2)
            f.put(f.r < 0.34 * (1 - gone * 0.8), 5.5 - f.r * 3, 1)
        _motes(f, motif, seeds, t)
        out.append(f)
    return out


def smash(n, count, motif, rng):
    """Ground impact: flash, shock ring, broken ground. The cracks are thin and forked and leave the middle free;
    slabs of ground jump up between them. Lies flat on the floor."""
    cracks, slabs = [], []
    for k in range(7):
        a, r_, pts = k * 360 / 7 + rng.uniform(-12, 12), rng.uniform(0.2, 0.3), []
        end = rng.uniform(0.62, 0.92)
        while r_ < end:
            pts.append((a, r_))
            a, r_ = a + rng.choice((-1, 1)) * rng.uniform(4, 9), r_ + rng.uniform(0.08, 0.14)
            if 0.4 < r_ < 0.7 and rng.random() < 0.55:
                side = rng.choice((-1, 1))
                cracks.append([(a, r_), (a + side * 11, r_ + 0.1), (a + side * 15, r_ + 0.2)])
        cracks.append(pts)
    for k in range(14):
        slabs.append((k * 360 / 14 + rng.uniform(-8, 8), rng.uniform(0.42, 0.8), rng.uniform(0.05, 0.1), rng.uniform(0, 90)))
    seeds = [(rng.uniform(0, 360), 0.25, rng.uniform(0.3, 0.7), rng.uniform(0, 0.2), rng.random() < 0.5) for _ in range(12)]
    point = lambda a, r_: (math.sin(math.radians(a)) * r_, math.cos(math.radians(a)) * r_)
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        reach = _ease(t * 2.2)
        for pts in cracks:
            for p, q in zip(pts, pts[1:]):
                if p[1] > reach:
                    break
                (ax, ay), (bx, by) = point(*p), point(*q)
                k = np.clip(((f.dx - ax) * (bx - ax) + (f.dy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
                d = np.hypot(f.dx - ax - k * (bx - ax), f.dy - ay - k * (by - ay))
                f.put(d < 1.25 / n * (2 if p[1] < 0.5 and t < 0.6 else 1.2), 4.6 - 3.6 * t, 1.25 - t * 0.85)
        for a, far, size, turn in slabs:
            if far > reach or t > 0.85:
                continue
            x, y = point(a, far + 0.12 * _ease(t * 1.5))
            c, q = math.cos(math.radians(a + turn / 4)), math.sin(math.radians(a + turn / 4))
            u, v = (f.dx - x) * c - (f.dy - y) * q, (f.dx - x) * q + (f.dy - y) * c
            grow = size * (1 - max(0, t - 0.45) * 1.6)
            f.put((np.abs(u) < grow * 1.3) & (np.abs(v) < grow * 0.7) & (np.abs(u) + np.abs(v) < grow * 1.6), 2.6 + (v - u) / max(size, 0.01) * 1.1, 1.2 - max(0, t - 0.6))
        ring = 0.2 + 0.74 * _ease(t * 1.5)
        wide = 0.17 * (1 - t) + 0.02
        k = (ring - f.r) / wide
        wobble = np.sin(np.radians(f.angle * 9)) * 0.12 + np.sin(np.radians(f.angle * 23)) * 0.1
        f.put((k + wobble > 0) & (k + wobble < 1), 5.2 - k * 2.6 - t, (1.2 - t * 1.1) * (1.1 - k * 0.6))
        if t < 0.35:
            f.put(f.r < 0.34 * (1 - t * 2), 5.4 - f.r * 4, 1)
        _motes(f, motif, seeds, t, 1.1)
        out.append(f)
    return out


def burst(n, count, motif, rng):
    """Impact star that faces the camera."""
    spikes = [(k * 45 + rng.uniform(-8, 8), 1.0 if k % 2 == 0 else 0.6) for k in range(8)]
    seeds = [(rng.uniform(0, 360), 0.15, rng.uniform(0.45, 0.85), rng.uniform(0, 0.15), rng.random() < 0.5) for _ in range(12)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        grow, gone = _ease(t * 2.4), max(0, t - 0.3) / 0.7
        for a, long in spikes:
            d = (f.angle - a + 180) % 360 - 180
            r0, r1 = 0.85 * _ease(gone * 1.3) * long, 0.9 * grow * long
            u = (f.r - r0) / max(1e-3, r1 - r0)
            half = 15 * (1 - np.clip(u, 0, 1)) * (1 - gone * 0.7) + 1.2
            f.put((u > 0) & (u < 1) & (np.abs(d) < half), 5.4 - np.abs(d) / half * 1.8 - u * 1.4, 1.2 - gone * 0.8)
        if t < 0.45:
            f.put(f.r < 0.3 * (1 - t * 1.6), 5.4 - f.r * 3, 1)
        ring = 0.25 + 0.6 * grow
        f.put(np.abs(f.r - ring) < 0.06 * (1 - t), 3.6, 1.1 - t)
        _motes(f, motif, seeds, t)
        out.append(f)
    return out


def circle(n, count, motif, rng):
    """Magic circle for the floor. The strip loops: every frame turns by 360/8/count degrees, and the drawing has 8-fold symmetry."""
    out = []
    for i in range(count):
        f, turn = Frame(n), 45 * i / count
        glow = 0.5 + 0.5 * math.sin(2 * math.pi * i / count)
        px = 2 / n
        for r, w, lev in ((0.93, 1.0, 4.4), (0.84, 0.55, 3.2), (0.42, 0.6, 3.6)):
            f.put(np.abs(f.r - r) < w * px, lev + glow * 0.6, 1)
        for k in range(8):                                                             # two squares, drawn as chords
            a0, a1 = math.radians(k * 45 + turn), math.radians(k * 45 + 90 + turn)
            ax, ay, bx, by = math.sin(a0) * .82, math.cos(a0) * .82, math.sin(a1) * .82, math.cos(a1) * .82
            d = np.abs((bx - ax) * (f.dy - ay) - (by - ay) * (f.dx - ax)) / math.hypot(bx - ax, by - ay)
            f.put((d < 0.5 * px) & (f.r < 0.82), 3 + glow * 0.4, 1)
        back = (f.angle - turn * -1 + 720) % 45                                         # rune ticks turn the other way
        f.put((f.r > 0.86) & (f.r < 0.91) & (np.abs(back - 22.5) < 7), 5, 1)
        f.put((f.r < 0.42) & (np.abs((f.angle + turn + 720) % 45 - 22.5) > 22.5 - 4 * (0.45 - f.r) / 0.45 - 1.5), 4.2 + glow, 1)
        for k in range(8):
            a = math.radians(k * 45 + 22.5 - turn)
            f.sprite(MOTIFS[motif][0] or ["5"], (math.sin(a) * 0.63 + 1) * n / 2, (1 - math.cos(a) * 0.63) * n / 2)
        out.append(f)
    return out


def gather(n, count, motif, rng):
    """Motes fall into a growing core: the look of a charging skill."""
    seeds = [(rng.uniform(0, 360), rng.uniform(0.6, 0.95), rng.uniform(0, 1), rng.choice((-1, 1))) for _ in range(18)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.5) / count
        for a, far, phase, way in seeds:
            life = (t * 1.6 + phase) % 1
            r, ang = far * (1 - life ** 1.6), a + way * 70 * life
            for back in range(4):
                rr, aa = r + back * 0.035, ang - way * back * 5
                x, y = math.sin(math.radians(aa)) * rr, math.cos(math.radians(aa)) * rr
                f.put(np.hypot(f.dx - x, f.dy - y) < (0.055 - back * 0.009) * (0.6 + life * 0.6), 5 - back * 0.9, 1)
            if life < 0.3:
                f.sprite(MOTIFS[motif][1], (math.sin(math.radians(ang)) * r + 1) * n / 2, (1 - math.cos(math.radians(ang)) * r) * n / 2)
        core = 0.1 + 0.2 * t + 0.02 * math.sin(i * 2.1)
        f.put(f.r < core, 5.6 - f.r / core * 2, 1)
        f.put(np.abs(f.r - core - 0.09) < 0.02, 3.4, 0.9)
        out.append(f)
    return out


def column(n, count, motif, rng):
    """A spout or beam that rises, stands and collapses. The lower edge of the frame is the ground."""
    seeds = [(rng.uniform(-60, 60), 0.1, rng.uniform(0.6, 1.2), rng.uniform(0, 0.35), rng.random() < 0.5) for _ in range(12)]
    out = []
    for i in range(count):
        f, t = Frame(n), (i + 0.6) / count
        top, foot = -1 + 1.9 * _ease(t * 2.1), -1 + 1.6 * _ease((t - 0.55) * 1.6)
        h = (f.dy - foot) / max(1e-3, top - foot)
        wave = 0.03 * np.sin(f.dy * 11 - t * 16)
        width = (0.2 + 0.1 * np.clip(0.25 - h, 0, 1) * 4 + 0.13 * np.exp(-((h - 0.93) / 0.09) ** 2)) * (1 - 0.6 * max(0, t - 0.5))
        k = (f.dx + wave) / width
        stripes = np.sin((f.dx * 26) + f.dy * 5 + t * 9)
        f.put((h > 0) & (h < 1) & (np.abs(k) < 1), 4.1 - np.abs(k + 0.3) * 1.9 + stripes * 0.7 + (h > 0.86) * 1.2, 1.25 - np.abs(k) * 0.35 - max(0, t - 0.6) * 1.6)
        ring = np.hypot(f.dx, (f.dy + 0.88) * 3.2)
        f.put(np.abs(ring - 0.3 - 0.6 * _ease(t * 1.6)) < 0.08 * (1.2 - t), 4.6 - t * 1.5, 1.2 - t)
        _motes(f, motif, seeds, t, centre=(0, -0.55 + 0.6 * _ease(t * 2)))
        out.append(f)
    return out


# plane: how the picture lies in the world. flat = parallel to the ground at hand height, floor = on the ground,
# camera = always turned to the viewer, upright = turns around the vertical axis only.
KINDS = {"slash": (slash, "flat", 48), "spin": (spin, "flat", 64), "cross": (cross, "facing", 32), "claw": (claw, "facing", 32), "thrust": (thrust, "flat", 48), "lance": (lance, "flat", 64), "shot": (shot, "camera", 48), "smash": (smash, "floor", 64),
         "burst": (burst, "camera", 48), "circle": (circle, "floor", 48), "gather": (gather, "camera", 32), "column": (column, "upright", 48)}
LOOPS = {"circle", "gather"}
STABS = {"thrust", "lance"}                                            # start at the player and point forward; a slash surrounds the player
PLANES = ("flat", "floor", "camera", "upright", "facing")


def register(name: str, draw, plane="camera", size=48, loop=False) -> None:
    """An effect of your own. draw(n, count, motif, rng) returns `count` Frames of n x n cells; see burst() for a short example."""
    _free("effect", name, KINDS)
    if plane not in PLANES or size % 16 or not 16 <= size <= 128:
        raise ValueError(f"effect {name!r}: plane is one of {', '.join(PLANES)}, size a multiple of 16 up to 128")
    KINDS[name] = (draw, plane, size)
    (LOOPS.add if loop else LOOPS.discard)(name)


def frames(kind: str, ramp: str = "ice", accent: str | None = None, motif: str = "none", count: int = 10, size: int | None = None, seed: int = 7) -> list[Image.Image]:
    """Draw one effect. ramp colours the light, accent the motif sprites. size in pixels, 16 per block."""
    if kind not in KINDS:
        raise ValueError(f"unknown effect {kind!r}; use one of {', '.join(KINDS)}")
    if motif not in MOTIFS:
        raise ValueError(f"unknown motif {motif!r}; use one of {', '.join(MOTIFS)}")
    if not 4 <= count <= 32:
        raise ValueError("an effect needs 4 to 32 frames")
    draw, _, default = KINDS[kind]
    size = size or default
    if size % 16 or not 16 <= size <= 128:
        raise ValueError("size must be a multiple of 16 between 16 and 128")
    return [f.image(ramp, accent or ramp) for f in draw(size, count, motif, random.Random(seed))]


def strip(images, columns=None) -> Image.Image:
    n, columns = images[0].width, columns or len(images)
    out = Image.new("RGBA", (n * columns, n * math.ceil(len(images) / columns)))
    for i, im in enumerate(images):
        out.paste(im, (n * (i % columns), n * (i // columns)))
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Effects: " + ", ".join(KINDS) + ". Motifs: " + ", ".join(MOTIFS) + ".")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sheet", help="all effects")
    s.add_argument("out")
    d = sub.add_parser("draw", help="one effect as a horizontal strip")
    d.add_argument("out"), d.add_argument("--kind", required=True, choices=KINDS), d.add_argument("--ramp", default="ice"), d.add_argument("--accent"), d.add_argument("--motif", default="none", choices=MOTIFS), d.add_argument("--frames", type=int, default=10), d.add_argument("--size", type=int)
    a = p.parse_args(argv)
    if a.command == "draw":
        strip(frames(a.kind, a.ramp, a.accent, a.motif, a.frames, a.size)).save(a.out)
    else:
        looks = [("blood", "bone", "bone"), ("sand", "gold", "coin"), ("magma", "gold", "ember"), ("violet", "neon", "spark"), ("moss", "bone", "skull"), ("gold", "ink", "smoke")]
        out = Image.new("RGBA", (64 * 10, 64 * len(KINDS)), (52, 60, 66, 255))
        for j, kind in enumerate(KINDS):
            r, c, m = looks[j % 6]
            for i, im in enumerate(frames(kind, r, c, m)):
                out.alpha_composite(im, (64 * i + (64 - im.width) // 2, 64 * j + (64 - im.height) // 2))
        out.resize((out.width * 2, out.height * 2), Image.NEAREST).save(a.out)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

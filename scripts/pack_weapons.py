#!/usr/bin/env python3
"""Draw 2D weapon sprites from a short description, with the hand pose each type needs. Used by pack_kit.py.

    python pack_weapons.py sheet out.png                      # every type in four palettes, enlarged
    python pack_weapons.py draw out.png --type katana --blade petal --metal gold --grip leaf --emblem blossom

A weapon lies on the diagonal like vanilla tools, butt at the bottom left, tip at the top right. Shapes are written in
weapon coordinates: a = position along the weapon (0 butt .. 31 tip), v = sideways (negative is the lit upper-left side).
"""
from __future__ import annotations

import argparse
import math

from PIL import Image

from pack_art import ICON_NAMES, Sprite, _free, drawing, icon, ramp

SIZE = 32


class Draft:
    """A sprite addressed in weapon coordinates."""

    def __init__(self, size=SIZE):
        self.s, self.n = Sprite(size, size), size

    def cells(self):
        for x in range(self.n):
            for y in range(self.n):
                a, v = (x + self.n - 1 - y) / 2, (x - self.n + 1 + y) / 2
                yield x, y, a, v

    def paint(self, fn):
        """fn(a, v) returns (ramp, level) or None."""
        for x, y, a, v in self.cells():
            got = fn(a, v)
            if got:
                self.s.set(x, y, *got)
        return self

    def blade(self, a0, a1, width, ramp, curve=lambda a: 0, fuller=False, single=False, base=3.0, notch=None):
        """width(t) with t from 0 at the guard to 1 at the tip. single: only the lower-right edge is sharp."""
        def fn(a, v):
            if not a0 <= a <= a1:
                return None
            t = (a - a0) / (a1 - a0)
            w, r = width(t), v - curve(a)
            if notch:
                w -= notch(a, r)
            if w < 0 or abs(r) > w + 0.01:
                return None
            k = r / max(w, 0.5)
            level = base + 0.7 * t
            if single:
                level += 1.2 if k > 0.55 else -0.9 if k < -0.35 else 0
            else:
                level += 1.6 if k < -0.65 else 0.7 if k < -0.05 else -0.2 if k < 0.25 else -1.0 if k < 0.8 else -0.4
                if fuller and abs(r) < 0.6 and t < 0.72 and w > 1.4:
                    level = base - 1.3
            return ramp, level
        return self.paint(fn)

    def rod(self, a0, a1, ramp, w=1.0, wrap=None, every=3, curve=lambda a: 0, base=3):
        """Handle or shaft. wrap: a second ramp wound around it."""
        def fn(a, v):
            r = v - curve(a)
            if not a0 <= a <= a1 or abs(r) > w:
                return None
            level = base + (1 if r < -0.3 * w else -1 if r > 0.3 * w else 0)
            if wrap and (math.floor(a - r)) % every == 0:
                return wrap, level + 1
            return ramp, level
        return self.paint(fn)

    def ball(self, a0, v0, r, ramp, base=3.0):
        def fn(a, v):
            da, dv = a - a0, v - v0
            d = math.hypot(da, dv) * math.sqrt(2)
            if d > r:
                return None
            light = (-dv * 1.2) / max(r, 1)                           # up-left is -v
            return ramp, base + light * 2 + (1 if d < r * 0.45 and dv < 0 else 0)
        return self.paint(fn)

    def guard(self, a0, reach, ramp, sweep=0.0, thick=1.0, tip=0.0, base=3):
        """Cross guard. sweep > 0 bends the ends towards the blade; tip thickens them."""
        def fn(a, v):
            if abs(v) > reach:
                return None
            k = abs(v) / reach
            mid = a0 + sweep * k * k
            if abs(a - mid) > thick + (tip if k > 0.72 else 0):
                return None
            return ramp, base + (1 if v < 0 else -0.6) + (0.8 if a > mid else -0.4)
        return self.paint(fn)

    def poly(self, points, ramp, base=3.0, rim=None, slope=0.0, edge=1.2):
        """Filled polygon given as (a, v). Lit rim on the upper-left, dark on the lower-right; rim colours the outer cells."""
        inside = set()
        for x, y, a, v in self.cells():
            hit, j = False, len(points) - 1
            for i, (pa, pv) in enumerate(points):
                qa, qv = points[j]
                if (pv > v) != (qv > v) and a < (qa - pa) * (v - pv) / (qv - pv) + pa:
                    hit = not hit
                j = i
            if hit:
                inside.add((x, y))
        for x, y in inside:
            up = (x - 1, y) not in inside or (x, y - 1) not in inside
            down = (x + 1, y) not in inside or (x, y + 1) not in inside
            deep = (x - 2, y) in inside and (x, y - 2) in inside
            v = (x - self.n + 1 + y) / 2
            level = base + slope * v + (edge if up else -edge * 0.7 if down else 0.4 if not deep else 0)
            name = rim if rim and (up or down) else ramp
            self.s.set(x, y, name, level)
        return self

    def stamp(self, sprite, a, v):
        """Upright ornament centred on (a, v), with its own ink outline."""
        x, y = a + v, self.n - 1 - (a - v)
        boxed = Sprite(sprite.w + 2, sprite.h + 2).paste(sprite, 1, 1).outline()
        self.s.paste(boxed, round(x - boxed.w / 2 + 0.5), round(y - boxed.h / 2 + 0.5))
        return self

    def dot(self, a, v, ramp, level):
        self.s.set(round(a + v), round(self.n - 1 - a + v), ramp, level)
        return self


SMALL = {  # 5x5 ornaments that still read at game size
    "blossom": (["..5..", "55255", ".2A2.", ".525.", "5...5"], ["petal", "gold"]), "sun": (["4.4.4", ".555.", "45554", ".554.", "4.4.4"], ["gold"]),
    "leaf": (["..4..", "4.5.4", ".454.", "33433", "..2.."], ["autumn"]), "flake": (["5.4.5", ".454.", "44544", ".454.", "5.4.5"], ["ice"]),
    "star": (["..5..", ".554.", "55544", ".444.", ".4.3."], ["gold"]), "gem": ([".55..", "5544.", "54433", ".433.", "..3.."], ["violet"]),
    "skull": ([".555.", "5a5a4", "55544", ".4a4.", ".3.3."], ["bone", "ink"]), "crown": (["5.5.4", "55544", "5A5A4", "44433"], ["gold", "gold", "coral"]),
    "eye": ([".5554.", "55aa54", "5abba4", "45aa43", ".4443."], ["bone", "blood"]), "anchor": (["..5..", ".554.", "..4..", "5.4.3", ".443."], ["silver"]),
    "gear": ([".5.4.", "55544", ".5.4.", "44433", ".4.3."], ["brass"]), "rune": (["..5..", ".5.5.", "5.4.4", ".4.4.", "..3.."], ["neon"]), "flame": (["..5..", ".54..", ".5554", "55a54", ".4a4."], ["magma", "gold"]),
    "dragon": (["...4.4.", ".55444.", "5a44443", "5444433", "A.A.433", ".33333."], ["blood", "gold", "snow"]), "cross": ([".55.", "5544", ".54.", ".44.", ".43."], ["silver"]),
    "pearl": ([".55..", "5554.", "5544.", ".443.", "....."], ["snow"]), "moon": ([".55..", "55...", "54...", "44..4", ".443."], ["gold"]),
}


def add_emblem(name, spec, base=None):
    """An ornament of your own for guards, orbs, shields and capes; 5x5 to 7x7 reads best."""
    _free("emblem", name, SMALL)
    s = drawing(spec, base=base)
    if max(s.w, s.h) > 9:
        raise ValueError(f"emblem {name!r} is {s.w}x{s.h}; at most 9x9")
    SMALL[name] = s


def small(name, ramp=None):
    if name not in SMALL:
        raise ValueError(f"unknown emblem {name!r}; use one of {', '.join(SMALL)} or none")
    if isinstance(SMALL[name], Sprite):
        return SMALL[name]
    rows, ramps = SMALL[name]
    return Sprite(len(rows[0]), len(rows)).text(rows, 0, 0, [ramp or ramps[0], *ramps[1:]])


def badge(name):
    """The larger form for shields and books: the 9x9 icon of that name if there is one."""
    return icon(name) if name in ICON_NAMES else small(name)


def _leaf(top):
    """Width profile of a blade: slightly wasp-waisted, widest at two thirds, pointed."""
    return lambda t: top * (0.82 + 0.25 * math.sin(math.pi * min(1, t * 1.15))) if t < 0.78 else top * 1.02 * math.sqrt(max(0, 1 - ((t - 0.78) / 0.22) ** 1.6))


def _straight(top):
    return lambda t: top if t < 0.86 else top * (1 - (t - 0.86) / 0.14)


def _finish(d):
    d.s.outline()
    return d


def sword(c):
    d = Draft()
    d.blade(10, 30.5, _leaf(2.0), c["blade"], fuller=True)
    d.rod(3, 9, c["grip"], 0.6, c["metal"]).guard(9.5, 5.5, c["metal"], 1.6, 0.8, 0.5).ball(2.2, 0, 2.2, c["gem"])
    return d


def greatsword(c):
    d = Draft()
    style = c.get("style", "broad")
    if style == "crystal":
        d.blade(10, 30.6, lambda t: 3.6 if t < 0.66 else 3.6 * (1 - (t - 0.66) / 0.34), c["blade"], notch=lambda a, r: 1.1 if (r > 0 and int(a) % 7 in (3, 4)) or (r < 0 and int(a) % 7 in (6, 0)) else 0)
        d.paint(lambda a, v: (c["blade"], 5) if 12 < a < 27 and v == ((a * 2) % 5 - 2) / 2 and int(a) % 4 == 1 else None)
    elif style == "saw":
        d.blade(10, 30.4, lambda t: 3.2 if t < 0.72 else 3.2 * (1 - (t - 0.72) / 0.28), c["blade"], fuller=True, notch=lambda a, r: 1 if r > 1 and int(a) % 4 == 0 else 0)
    else:
        d.blade(10, 30.4, lambda t: 2.6 + 0.8 * t if t < 0.7 else 3.2 * math.sqrt(max(0, 1 - ((t - 0.7) / 0.3) ** 1.2)), c["blade"], fuller=True)
    d.rod(2.5, 9, c["grip"], 0.6, c["metal"]).guard(9.8, 7, c["metal"], c.get("sweep", -1.8), 1.0, 0.7).ball(2, 0, 2.4, c["gem"])
    return d


def katana(c):
    d = Draft()
    bow = lambda a: -0.011 * (a - 11) * (a - 11) + 0.16 * (a - 11) if a > 11 else 0
    d.blade(10, 30.5, lambda t: 1.35 if t < 0.88 else 1.35 * (1 - (t - 0.88) / 0.12), c["blade"], bow, single=True, base=3.4)
    d.rod(1, 8.5, c["grip"], 0.6, c["metal"], 2).ball(9.3, 0, 3.1, c["metal"], 2.6)
    d.paint(lambda a, v: (c["gem"], 4 if v < 0 else 2) if abs(a - 9.3) + abs(v) <= 0.8 else None)
    return d


def dagger(c):
    d = Draft()
    d.blade(12, 27, lambda t: (1.9 if c.get("style") == "wave" else 2.3) * (1 - t) ** (0.45 if c.get("style") == "wave" else 0.6) + 0.1, c["blade"], (lambda a: 0.75 * math.sin((a - 12) * 1.05) * (1 - (a - 12) / 18)) if c.get("style") == "wave" else (lambda a: 0), fuller=c.get("style") != "wave")
    d.rod(6, 11, c["grip"], 0.6, c["metal"], 2).guard(11.5, 4, c["metal"], 1.4, 0.7, 0.3).ball(5, 0, 2.0, c["gem"])
    return d


def rapier(c):
    d = Draft()
    d.blade(11, 31, lambda t: 1.0 if t < 0.35 else 0.55 if t < 0.94 else 0.3, c["blade"], base=3.4)
    d.rod(3, 8, c["grip"], 0.6, c["metal"], 2)
    d.paint(lambda a, v: (c["metal"], 4.4 - (v + 4.5) * 0.35) if 8.6 <= a + 0.1 * v * v <= 10.6 and abs(v) <= 4 else None)      # bell guard
    d.paint(lambda a, v: (c["metal"], 3) if 2.5 <= a <= 9 and abs(v - (3.2 - 0.26 * (a - 6) ** 2)) <= 0.5 else None)
    d.ball(2, 0, 2.0, c["gem"])
    return d


def spear(c):
    d = Draft()
    d.rod(0, 21, c["grip"], 0.6, c["metal"], 7)
    d.blade(20, 31, lambda t: 2.6 * math.sin(math.pi * (t * 0.8 + 0.2)) ** 0.8 if t < 0.95 else 0.3, c["blade"], fuller=True)
    d.guard(20, 2.6, c["metal"], 1.8, 0.8)
    d.rod(16.5, 19, c["gem"], 1.4)
    return d


def glaive(c):
    d = Draft()
    d.rod(0, 19, c["grip"], 0.6, c["metal"], 6)
    d.blade(17.4, 30.4, lambda t: 1.0 + 1.9 * math.sin(math.pi * min(1, t * 1.05 + 0.08)) ** 0.8 if t < 0.9 else 1.4 * (1 - t) / 0.1, c["blade"], lambda a: 2.2 * math.sin((a - 17.4) / 13 * math.pi * 0.9) - 2.4 * ((a - 17.4) / 13) ** 3, single=True, base=3.1)
    d.poly([(20.4, -0.4), (21.2, -3.6), (22.6, -4.4), (23.2, -0.6)], c["metal"], 3)
    d.guard(17.2, 2.4, c["metal"], 0.8, 0.9).ball(0.9, 0, 1.6, c["gem"])
    return d


def axe(c):
    d = Draft()
    d.rod(1, 27.5, c["grip"], 0.7, c["metal"], 6)
    d.poly([(18.6, 0.5), (16.4, 3.2), (13, 6.4), (17.2, 8.9), (21.8, 8.6), (26, 5.0), (25, 2.6), (24.6, 0.5)], c["blade"], 2.8, slope=0.12)
    if c.get("style") == "double":
        d.poly([(18.6, -0.5), (16.4, -3.2), (13, -6.4), (17.2, -8.9), (21.8, -8.6), (26, -5.0), (25, -2.6), (24.6, -0.5)], c["blade"], 3, slope=-0.05)
    else:
        d.poly([(19.6, -0.6), (20.6, -5.2), (23.2, -4.6), (23.8, -0.6)], c["metal"], 3)
    d.rod(19, 24.6, c["metal"], 1.4).ball(21.8, 0, 2.4, c["gem"]).ball(1.5, 0, 1.8, c["metal"])
    return d


def hammer(c):
    d = Draft()
    d.rod(1, 23, c["grip"], 0.7, c["metal"], 5)
    d.poly([(18.5, -7), (17.8, -5), (18.8, -2), (18.8, 2), (17.8, 5), (18.5, 7.4), (26.6, 7.4), (27.4, 5), (26.2, 2), (26.2, -2), (27.4, -5), (26.6, -7)], c["blade"], 3, slope=-0.06)
    for side in (-1, 1):
        d.paint(lambda a, v, k=side: (c["metal"], 4 if v < 0 else 2.6) if 18 <= a <= 27 and 4 <= v * k <= 4.6 else None)
    d.ball(22.5, 0, 3.2, c["gem"]).rod(17, 18.4, c["metal"], 1.5).ball(1.5, 0, 1.8, c["metal"])
    return d


def anchor(c):
    d = Draft()
    d.rod(4, 27, c["blade"], 1.1)
    d.paint(lambda a, v: (c["blade"], 3.6 - v * 0.14) if 24.6 <= a + 0.085 * v * v <= 28.6 and abs(v) <= 8.4 else None)
    d.poly([(20.4, -8.8), (18.4, -6.2), (25.2, -7.4)], c["blade"], 3.4).poly([(20.4, 8.8), (18.4, 6.2), (25.2, 7.4)], c["blade"], 2.4)
    d.rod(11, 11.9, c["metal"], 4.6, base=3).rod(4, 10, c["grip"], 0.8, c["metal"], 2)
    d.paint(lambda a, v: (c["metal"], 4 if v < 0 else 2.5) if 1.9 <= math.hypot(a - 2.6, v) * 1.41 <= 3.4 else None)
    return d


def scythe(c):
    d = Draft()
    d.rod(0, 25, c["grip"], 0.7, c["metal"], 6, lambda a: 0.6 * math.sin(a / 4.5))
    outer = [(26.4 - 12.6 * (1 - math.cos(t)), 1.4 - 11.8 * math.sin(t)) for t in (i * math.pi / 2 / 10 for i in range(11))]
    inner = [(22.0 - 8.2 * (1 - math.cos(t)), 1.4 - 11.4 * math.sin(t)) for t in (i * math.pi / 2 / 10 for i in range(11))]
    d.poly(outer + inner[::-1], c["blade"], 3, slope=0.05)
    d.poly([(25.4, 1), (27, 4.4), (23, 3.6), (22.6, 1)], c["metal"], 3)
    d.rod(22, 25.6, c["metal"], 1.5).ball(23.8, 0.4, 2.4, c["gem"]).ball(12, 0, 1.6, c["metal"])
    return d


def staff(c):
    d = Draft()
    style = c.get("style", "prongs")
    d.rod(0, 18.4 if style == "ring" else 20, c["grip"], 0.7, c["metal"], 6)
    if style == "crook":
        d.paint(lambda a, v: (c["grip"], 3.4 - (v + 2) * 0.3) if 4.2 <= math.hypot(a - 24.4, v + 1.2) * 1.18 <= 6.1 and not (v > 0.6 and a < 23.2 and v < 2.8 and a > 19) else None)
        d.stamp(small(c.get("emblem") or "gem", c["gem"]), 24.4, -1.2)
    elif style == "ring":
        d.paint(lambda a, v: (c["metal"], 3.6 - v * 0.3) if 3.7 <= math.hypot(a - 23.4, v) <= 5.1 else None)
        for da, dv in ((5.4, 0), (0, 5.4), (0, -5.4)):
            d.ball(23.4 + da, dv, 1.7, c["blade"], 3.4)
        d.stamp(small(c.get("emblem") or "gem", c["gem"]), 23.4, 0)
    else:
        for k in (-1, 1):
            d.paint(lambda a, v, k=k: (c["metal"], 3.6 - v * 0.3) if 19 <= a <= 29.5 and abs(v * k - (4.4 * math.sin((a - 19) / 10.5 * math.pi * 0.86))) <= 0.8 else None)
        d.ball(25, 0, 3.6, c["blade"], 3.3)
    d.rod(18.6, 20, c["metal"], 1.5).ball(0.8, 0, 1.5, c["metal"])
    return d


def wand(c):
    d = Draft()
    d.rod(5, 17, c["grip"], 0.7, c["metal"], 4, lambda a: 0)
    d.guard(18, 3.2, c["metal"], 3.4, 0.7, 0.3).ball(21.8, 0, 4.0, c["blade"], 3.2).ball(4.6, 0, 1.7, c["metal"])
    return d


def fan(c):
    d = Draft()
    count = 7
    def fn(a, v):
        r, angle = math.hypot(a - 5.5, v) * 1.06, math.degrees(math.atan2(v, a - 5.5))
        if abs(angle) > 62 or not 2 <= r <= 21:
            return None
        k = (angle + 62) / 124 * count
        part = k - math.floor(k)
        r_top = 18.6 + 1.3 * math.sin(part * math.pi)
        if r > r_top:
            return None
        lit = 1 if part < 0.4 else 0 if part < 0.75 else -1
        if r < 7.5:
            return (c["grip"], 2.4 + lit) if 0.2 < part < 0.85 else None
        if r > r_top - 1.4 or 7.5 <= r < 8.8:
            return c["metal"], 3 + lit
        band = 13 < r < 14.6
        return c["gem"] if band else c["blade"], (3 if band else 2.9 + (r - 8) * 0.12) + lit * 0.9
    d.paint(fn).ball(5.5, 0, 2.2, c["metal"])
    if c.get("emblem"):
        d.stamp(small(c["emblem"]), 17.6, 0)
    return d


def bow(c, pull=0):
    """pull 0 is at rest, 1..3 are the drawing stages with an arrow."""
    d = Draft()
    bend = (0, 1.4, 2.6, 3.4)[pull]
    lim = 13.2 - bend * 0.5
    def limbs(a, v):
        t = (a - 15.5) / lim
        if abs(t) > 1.02:
            return None
        mid = -8.6 + bend * 0.5 + (8.2 + bend * 0.3) * abs(t) ** 2.0
        if c.get("style") == "recurve" and abs(t) > 0.82:
            mid -= (abs(t) - 0.82) * 9
        w = 1.35 - 0.5 * abs(t)
        if abs(v - mid) > w:
            return None
        k = (v - mid) / w
        level = 3 + (1.2 if k < -0.3 else -1 if k > 0.4 else 0)
        return (c["metal"], level) if 0.52 < abs(t) < 0.62 or abs(t) > 0.94 else (c["grip"] if abs(t) < 0.16 else c["blade"], level)
    end_v = -8.6 + bend * 0.5 + 8.2 + bend * 0.3 - (1.2 if c.get("style") == "recurve" else 0)
    nock = end_v + (0, 2.6, 5.4, 8.2)[pull]
    string = lambda a, v: ("snow", 2) if abs(a - 15.5) < lim - 0.4 and abs(v - (nock + (end_v - nock) * abs(a - 15.5) / lim)) <= 0.5 else None
    d.s.outline()
    d.paint(limbs).ball(15.5, -8.6 + bend * 0.5, 2.0, c["gem"])
    d.s.outline()
    d.paint(lambda a, v: string(a, v))
    if pull:
        tip = nock - 15.4
        d.paint(lambda a, v: (("wood", 4 if a > 15.5 else 3) if v > tip + 2 else None) if abs(a - 15.5) <= 0.5 and tip <= v <= nock else None)
        d.paint(lambda a, v: (c["gem"], 5 if a > 15.5 else 3) if tip - 0.5 <= v <= tip + 2 and abs(a - 15.5) <= (v - tip + 0.5) * 0.62 + 0.3 else None)
        d.paint(lambda a, v: ("snow", 3) if nock - 3 <= v <= nock - 0.6 and 0.5 < abs(a - 15.5) <= 1.4 else None)
    return d


def scimitar(c):
    d = Draft()
    bow = lambda a: 2.5 * math.sin(max(0, a - 9) / 21.5 * math.pi) - 0.9 if a > 9 else 0
    width = lambda t: 1.35 + 1.75 * max(0, (t - 0.2) / 0.5) ** 1.4 if t < 0.7 else 3.1 * max(0, 1 - ((t - 0.7) / 0.3) ** 1.5) ** 0.8
    d.blade(9.6, 30, width, c["blade"], bow, single=True, base=3.2)
    d.rod(2.8, 9, c["grip"], 0.7, c["metal"], 3).guard(9.4, 4.4, c["metal"], 1.8, 0.8, 0.6).ball(2.2, 0.8, 2.3, c["metal"]).ball(9.4, 0, 1.8, c["gem"])
    return d


def trident(c):
    d = Draft()
    d.rod(0, 20, c["grip"], 0.7, c["metal"], 6)
    d.paint(lambda a, v: (c["metal"], 3.8 - v * 0.2) if 0 <= a - 18.6 - 0.12 * v * v <= 1.9 and abs(v) <= 4.9 else None)
    for v, tip in ((-4.6, 27.4), (0, 30.8), (4.6, 27.4)):
        barb = lambda t: 0.8 if t < 0.5 else 1.9 * (1 - t) / 0.5 + 0.05
        d.blade(20, tip, barb, c["blade"], lambda a, v=v: v, base=3.4)
    d.ball(19.4, 0, 2.5, c["gem"]).ball(0.8, 0, 1.6, c["metal"])
    return d


def halberd(c):
    d = Draft()
    d.rod(0, 24, c["grip"], 0.7, c["metal"], 6)
    d.poly([(18.4, 0.5), (15.6, 4.4), (15.4, 7.0), (18.4, 7.9), (21.8, 7.4), (24.6, 4.6), (22.4, 3.4), (22, 0.5)], c["blade"], 3, slope=0.1)
    d.poly([(19, -0.5), (18.6, -3.4), (16.8, -6.4), (21, -5), (22.2, -0.5)], c["blade"], 3.2)
    d.blade(22, 30.8, lambda t: 1.7 * (1 - t) ** 0.7 + 0.1, c["blade"], base=3.4)
    d.rod(17.8, 23, c["metal"], 1.4).ball(20.2, 0, 2.2, c["gem"]).ball(0.9, 0, 1.6, c["metal"])
    return d


def crossbow(c, pull=0):
    """0 at rest, 1 and 2 while drawing, 3 loaded with a bolt."""
    d = Draft()
    back = (1.5, 4.2, 7.4, 9.6)[pull]
    limbs = lambda a, v: (c["blade"], 3.6 - (a - 23.4 + 0.055 * v * v) - v * 0.06) if abs(a - 23.6 + 0.055 * v * v) <= 1.1 and abs(v) <= 8.4 else None
    nock = 23.6 - 0.055 * 8.4 ** 2 - back + 1.5
    ends = 23.6 - 0.055 * 8.4 ** 2
    d.poly([(3, -1.5), (3, 1.8), (6, 2.4), (11, 1.6), (26, 1.4), (26, -1.4), (11, -1.4), (7, -2)], c["grip"], 3, slope=-0.3)
    d.paint(limbs)
    d.paint(lambda a, v: (c["metal"], 3.6 - v * 0.3) if (abs(v) >= 7 and limbs(a, v)) or (abs(v) <= 2 and 22.4 <= a <= 25) else None)
    d.rod(13, 14.4, c["metal"], 2).rod(3, 4.4, c["metal"], 1.9)
    d.s.outline()
    d.paint(lambda a, v: ("snow", 3) if abs(v) <= 8.2 and abs(a - (nock + (ends - nock) * abs(v) / 8.2)) <= 0.5 else None)
    d.ball(18.4, 0, 2.2, c["gem"])
    if pull == 3:
        d.paint(lambda a, v: ("wood", 5) if nock <= a <= 27 and abs(v) <= 0.4 else ("silver", 5 if v <= 0 else 3) if 27 < a <= 29.6 and abs(v) <= (29.8 - a) * 0.5 else None)
    return d


def pistol(c):
    d = Draft()
    d.poly([(9, -1.8), (17, -1.6), (17, 1.8), (12.4, 2.4), (9.6, 5), (5.8, 9.2), (2.8, 7), (5, 3.6), (6.4, 0)], c["grip"], 3, slope=-0.12)
    d.rod(12, 30, c["blade"], 1.2, base=3).rod(28.6, 30.4, c["metal"], 1.8).rod(20, 21.4, c["metal"], 1.7)
    d.paint(lambda a, v: (c["metal"], 3.8 - (v - 4) * 0.3) if 1.7 <= math.hypot(a - 13.4, v - 3.6) <= 2.7 and v > 2.6 else None)
    d.poly([(9.6, -1.2), (12, -4.6), (13.6, -4), (13, -1.4)], c["metal"], 3.6).ball(13.2, 0, 2.0, c["metal"])
    d.paint(lambda a, v: (c["metal"], 4 - (a - 3) * 0.3) if (a - 4.2) ** 2 + (v - 8) ** 2 <= 2.6 else None).dot(13.2, 0, c["gem"], 4)
    return d


def spellbook(c):
    """Upright book, seen from the front. The emblem sits on the cover."""
    d = Draft()
    s = d.s
    s.rect(7, 4, 19, 24, c["blade"], 2).rect(8, 4, 17, 1, c["blade"], 4).rect(6, 5, 2, 22, c["blade"], 1)
    s.rect(9, 27, 17, 2, "paper", 4).rect(9, 28, 17, 1, "paper", 2).rect(7, 29, 19, 1, c["blade"], 1).rect(25, 5, 1, 22, c["blade"], 1)
    for y in range(5, 27):
        s.set(8, y, c["blade"], 0 if y % 6 else 1).set(10, y, c["blade"], 3)
    for x0, y0, kx, ky in ((24, 5, -1, 1), (24, 26, -1, -1), (10, 5, 1, 1), (10, 26, 1, -1)):
        for i in range(5):
            for k in range(5 - i):
                s.set(x0 + kx * i, y0 + ky * k, c["metal"], 4 if k == 0 or i == 0 else 3)
    for x in range(13, 23):
        for y in range(10, 22):
            q = math.hypot((x - 17.5) / 5.4, (y - 15.5) / 6.6)
            if q <= 1:
                s.set(x, y, c["metal"] if q > 0.76 else c["gem"], (4 if x + y < 33 else 2) if q > 0.76 else 1)
    s.rect(24, 13, 4, 5, c["metal"], 3).rect(24, 13, 4, 1, c["metal"], 5).set(26, 15, c["gem"], 4).set(26, 16, c["gem"], 3)
    return d


def shield(c):
    d, style = Draft(), c.get("style", "kite")
    s = d.s
    def inside(x, y, grow=0):
        dx, dy = x - 15.5, y - 15.5
        if style == "round":
            return math.hypot(dx, dy) <= 13.4 - grow
        if style == "tower":
            return abs(dx) <= 10 - grow and abs(dy) <= 14 - grow - 0.03 * dx * dx
        half = 11.2 if dy < 0 else 11.2 * (1 - (dy / 15.2) ** 2.1)
        return dy >= -13 + grow - 0.02 * (11 - abs(dx)) * (abs(dx) < 11) and abs(dx) <= half - grow and dy < 14.6 - grow * 1.3
    for x in range(32):
        for y in range(32):
            if not inside(x, y):
                continue
            light = 0.6 - (x + y - 31) / 26
            if not inside(x, y, 2.2):
                s.set(x, y, c["metal"], 3 + light * 1.3)
            elif not inside(x, y, 3.2):
                s.set(x, y, c["blade"], 0.6)
            else:
                split = x < 16 if style != "round" else (math.degrees(math.atan2(y - 15.5, x - 15.5)) % 90) < 45
                s.set(x, y, c["blade"] if split else c["grip"], 2.6 + light - (y % 7 == 6) * 0.4)
    if style != "round":
        for y in range(32):
            for x in (15, 16):
                if inside(x, y, 2.2):
                    s.set(x, y, c["metal"], 4 - (x == 16))
    for x, y in ((8, 7), (23, 7), (8, 15), (23, 15)):
        if inside(x, y, 3):
            s.set(x, y, c["metal"], 5)
    d.ball(15.5, 0, 6.4, c["metal"], 3).ball(15.5, 0, 4.8, c["gem"], 2.4)
    return d


# ---- your own weapons --------------------------------------------------------------------------------------
def _curve(points, what):
    """[[x, y], ...] as a function with straight lines between the points; a number is a constant."""
    if isinstance(points, (int, float)):
        return lambda x: points
    table = sorted(points)
    if len(table) < 2 or any(len(p) != 2 for p in table):
        raise ValueError(f"{what} is a number or at least two [position, value] pairs, got {points!r}")

    def at(x):
        for (x0, y0), (x1, y1) in zip(table, table[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * max(0, x - x0) / max(1e-6, x1 - x0)
        return table[-1][1]
    return at


PARTS = {  # part: (needed keys, optional keys)
    "blade": (("from", "to", "width"), ("ramp", "curve", "fuller", "single", "level")), "rod": (("from", "to"), ("ramp", "width", "wrap", "every", "curve", "level")),
    "ball": (("at", "size"), ("ramp", "level")), "guard": (("at", "reach"), ("ramp", "sweep", "thick", "tip", "level")), "poly": (("points",), ("ramp", "rim", "level")), "stamp": (("at",), ("emblem", "rows", "ramps", "png")),
}


def _from_parts(parts, c, base):
    d, late = Draft(), []
    paint = lambda name: c.get(name, name)
    for i, part in enumerate(parts):
        kind = next((k for k in PARTS if k in part), None)
        if kind is None:
            raise ValueError(f"part {i + 1} {part!r} needs one of {', '.join(PARTS)}")
        o = part[kind]
        needed, optional = PARTS[kind]
        if set(needed) - set(o) or set(o) - {*needed, *optional}:
            raise ValueError(f"part {i + 1} ({kind}) needs {', '.join(needed)} and may have {', '.join(optional)}; got {', '.join(o)}")
        level = o.get("level", 3)
        if kind == "blade":
            d.blade(o["from"], o["to"], _curve(o["width"], "width"), paint(o.get("ramp", "blade")), _curve(o.get("curve", 0), "curve"), o.get("fuller", False), o.get("single", False), level)
        elif kind == "rod":
            d.rod(o["from"], o["to"], paint(o.get("ramp", "grip")), o.get("width", 0.7), paint(o["wrap"]) if "wrap" in o else None, o.get("every", 5), _curve(o.get("curve", 0), "curve"), level)
        elif kind == "ball":
            d.ball(*o["at"], o["size"], paint(o.get("ramp", "gem")), level)
        elif kind == "guard":
            d.guard(o["at"], o["reach"], paint(o.get("ramp", "metal")), o.get("sweep", 0), o.get("thick", 0.8), o.get("tip", 0.4), level)
        elif kind == "poly":
            d.poly(o["points"], paint(o.get("ramp", "blade")), level, paint(o["rim"]) if "rim" in o else None)
        else:
            late.append(o)
    _finish(d)
    for o in late:
        art = small(paint(o["emblem"])) if "emblem" in o else drawing({k: v for k, v in o.items() if k != "at"}, roles=c, base=base)
        d.stamp(art, *o["at"])
    return d


def register(name: str, draw, pose="sword", emblem_at=None) -> None:
    """A weapon kind of your own. draw(c) gets the colours {"blade", "metal", "grip", "gem", "style"} and returns a Draft or a 32x32 Sprite."""
    _free("weapon kind", name, TYPES)
    if isinstance(pose, str) and pose not in POSES:
        raise ValueError(f"weapon kind {name!r}: unknown pose {pose!r}; use one of {', '.join(POSES)}")
    TYPES[name], POSE_OF[name], STYLES[name] = draw, pose, None
    EMBLEM_AT.pop(name, None)
    if emblem_at:
        EMBLEM_AT[name] = tuple(emblem_at)


def add_weapon(name: str, spec: dict, base=None) -> None:
    """From a description: "parts" in weapon coordinates, or "rows" / "png" (square, 16 to 64 px, tip at the top right)."""
    extra = set(spec) - {"parts", "rows", "ramps", "png", "outline", "pose", "emblem_at"}
    if extra:
        raise ValueError(f"weapon kind {name!r}: unknown {sorted(extra)}; use parts, or rows and ramps, or png; and pose, emblem_at, outline")
    if "parts" in spec:
        make = lambda c: _from_parts(spec["parts"], c, base)
    else:
        def make(c):
            s = drawing({k: v for k, v in spec.items() if k not in ("pose", "emblem_at")}, ["blade", "metal", "grip", "gem"], c, base)
            side = max(16, 32 if max(s.w, s.h) > 16 else 16, s.w, s.h)
            return Sprite(side, side).paste(s, (side - s.w) // 2, (side - s.h) // 2)
    make(dict(DEFAULTS))                                               # mistakes show up here, not when it is used
    register(name, make, spec.get("pose", "sword"), spec.get("emblem_at"))


TYPES = {"sword": sword, "greatsword": greatsword, "katana": katana, "scimitar": scimitar, "dagger": dagger, "rapier": rapier, "spear": spear, "trident": trident, "glaive": glaive, "halberd": halberd, "axe": axe, "hammer": hammer,
         "anchor": anchor, "scythe": scythe, "staff": staff, "wand": wand, "fan": fan, "spellbook": spellbook, "shield": shield, "pistol": pistol, "bow": bow, "crossbow": crossbow}
STYLES = {"greatsword": ("broad", "saw", "crystal"), "staff": ("prongs", "ring", "crook"), "axe": ("single", "double"), "dagger": ("straight", "wave"), "bow": ("longbow", "recurve"), "shield": ("kite", "round", "tower")}
EMBLEM_AT = {"sword": (10, 0), "greatsword": (10, 0), "katana": (9.3, 0), "scimitar": (9.4, 0), "dagger": (11.5, 0), "rapier": (9.4, 0), "hammer": (22.5, 0), "axe": (21.8, 0), "halberd": (20.2, 0), "scythe": (23.8, 0.4), "glaive": (17.4, 0), "wand": (21.6, 0),
             "spear": (19.6, 0), "trident": (19.4, 0), "anchor": (11.5, 0), "staff": (25, 0), "fan": (17.6, 0), "bow": (15.5, -8.6), "crossbow": (18.4, 0), "pistol": (13.2, 0), "spellbook": (15.5, 0), "shield": (15.5, 0)}
FRAMES = {"bow": 4, "crossbow": 4}                                    # kinds whose picture changes while the button is held
DEFAULTS = {"blade": "silver", "metal": "gold", "grip": "wood", "gem": "coral"}
OPTIONS = {*DEFAULTS, "emblem", "style", "sweep"}


def weapon(kind: str, **options) -> Sprite:
    """Draw one weapon. Options: blade, metal, grip, gem (ramp names or #RRGGBB), emblem, style, motif, and pull for bows."""
    if kind not in TYPES:
        raise ValueError(f"unknown weapon type {kind!r}; use one of {', '.join(TYPES)}")
    pull = options.pop("pull", 0)
    unknown = set(options) - OPTIONS
    if unknown:
        raise ValueError(f"unknown weapon option {sorted(unknown)}; use {', '.join(sorted(OPTIONS))}")
    c = {**DEFAULTS, **options}
    styles = STYLES.get(kind, ())
    if c.get("style") and (styles is not None and c["style"] not in styles):
        raise ValueError(f"weapon kind {kind!r} has {'the styles ' + ', '.join(styles) if styles else 'no styles'}, not {c['style']!r}")
    if "sweep" in c and kind != "greatsword":
        raise ValueError(f"only greatsword knows sweep, not {kind!r}")
    if c.get("emblem") and kind not in EMBLEM_AT:
        raise ValueError(f"weapon kind {kind!r} has no place for an emblem; give emblem_at [a, v] when you add it")
    for role in DEFAULTS:
        ramp(c[role])
    if pull and kind not in FRAMES:
        raise ValueError(f"weapon kind {kind!r} has no drawing stages")
    d = TYPES[kind](c, pull) if kind in FRAMES else TYPES[kind](c)
    if isinstance(d, Sprite):
        d = _holder(d)
    elif kind != "bow" and kind not in EXTRA_FINISHED:
        _finish(d)
    if c.get("emblem") and kind in EMBLEM_AT:
        if kind == "staff" and c.get("style", "prongs") != "prongs":
            return d.s                                                 # ring and crook draw it themselves
        a, v = EMBLEM_AT[kind]
        d.stamp(badge(c["emblem"]) if kind in ("shield", "spellbook") else small(c["emblem"]), a + (0 if kind != "spellbook" else -0.8), v + (0 if kind != "spellbook" else 1.6))
    return d.s


EXTRA_FINISHED = {"crossbow"}


def _holder(sprite):
    d = Draft(sprite.w)
    d.s = sprite
    return d


def glow(sprite: Sprite, ramps, low: int = 3) -> Image.Image:
    """Only the cells that shine in the dark: the bright steps of the given ramps. For pictures the entries are "#RRGGBB"
    (that colour and close ones) or "bright" (the lightest quarter of the picture)."""
    light = lambda c: sum(k * v for k, v in zip((0.3, 0.59, 0.11), ramp(c[0])[c[1]]))
    levels = sorted(light(c) for c in sprite.px.values())
    top = levels[len(levels) * 3 // 4] if levels else 0
    wanted = [tuple(int(n[i:i + 2], 16) for i in (1, 3, 5)) for n in ramps if n.startswith("#")]

    def shines(c):
        if c[0] in ramps:
            return c[1] >= low
        if "bright" in ramps and light(c) >= top:
            return True
        return c[0].startswith("=#") and any(sum(abs(a - b) for a, b in zip(w, ramp(c[0])[0])) < 60 for w in wanted)
    out = Sprite(sprite.w, sprite.h)
    out.px = {p: c for p, c in sprite.px.items() if shines(c)}
    if not out.px:
        raise ValueError(f"glow {list(ramps)} matches nothing in the drawing; its colours are {', '.join(sorted({c[0] for c in sprite.px.values()})[:12])}")
    return out.image()


# ---- hand poses --------------------------------------------------------------------------------------------
def _pose(third, first, gui=1.0, ground=0.6, fixed=1.0):
    """third and first are (rotation, translation, scale) for the right hand; the left hand mirrors them."""
    def both(name, pose):
        (rx, ry, rz), move, k = pose
        return {f"{name}_righthand": {"rotation": [rx, ry, rz], "translation": list(move), "scale": [k, k, k]},
                f"{name}_lefthand": {"rotation": [rx, -ry, -rz], "translation": list(move), "scale": [k, k, k]}}
    return {**both("thirdperson", third), **both("firstperson", first), "ground": {"rotation": [0, 0, 0], "translation": [0, 3, 0], "scale": [ground] * 3},
            "gui": {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [gui] * 3}, "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [fixed] * 3},
            "head": {"rotation": [0, 180, 0], "translation": [0, 13, 7], "scale": [1, 1, 1]}, "on_shelf": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [fixed] * 3}}


# Vanilla handheld is third [0,-90,55] scale .85, first [0,-90,25] scale .68. Longer weapons grow and slide so that
# the hand still closes around the grip: moving along the weapon means equal steps on y and z in third person.
POSES = {
    "tool": _pose((( 0, -90, 55), (0, 4, 0.5), 0.85), ((0, -90, 25), (1.13, 3.2, 1.13), 0.68)),
    "dagger": _pose(((0, -90, 55), (0, 2.6, 0.2), 0.85), ((0, -90, 25), (0.2, 3.2, 0.4), 0.72)),
    "sword": _pose(((0, -90, 55), (0, 6.0, 1.0), 1.15), ((0, -90, 25), (-0.6, 4.0, 0.2), 0.8)),
    "heavy": _pose(((0, -90, 55), (0, 9.0, 1.6), 1.6), ((0, -90, 25), (-1.4, 4.6, -0.8), 0.92)),
    "pole": _pose(((0, -90, 50), (0, 5.0, 1.0), 1.75), ((0, -90, 25), (-1.0, 3.8, -0.6), 0.88)),
    "edge": _pose(((0, 90, 35), (0, 6.0, 1.0), 1.15), ((0, 90, 65), (-0.6, 4.0, 0.2), 0.8)),
    "edge_heavy": _pose(((0, 90, 35), (0, 9.0, 1.6), 1.6), ((0, 90, 65), (-1.4, 4.6, -0.8), 0.92)),
    "edge_pole": _pose(((0, 90, 40), (0, 5.0, 1.0), 1.75), ((0, 90, 65), (-1.0, 3.8, -0.6), 0.88)),
    "gun": _pose(((0, 90, 45), (0, 3.4, 1.6), 0.95), ((0, 90, -38), (0.4, 4.4, -1.6), 0.78)),
    "crossbow": _pose(((-90, 0, 30), (2, 0.1, -3), 1.1), ((-90, 0, 35), (0.6, 3.2, 0.4), 0.8)),
    "shield": _pose(((0, 90, 0), (1.6, 2, 1.5), 0.95), ((0, 180, 5), (-1.5, 1.5, -1), 0.85)),
    "shield_up": _pose(((45, 155, 0), (-3.5, 4, 0), 0.95), ((0, 180, -5), (-6, 3, -2), 0.85)),
    "bow": _pose(((-80, 260, -40), (-1, -2, 2.5), 1.05), ((0, -90, 25), (1.13, 3.2, 1.13), 0.78)),
}
POSE_OF = {"sword": "sword", "greatsword": "heavy", "katana": "edge", "scimitar": "edge", "dagger": "dagger", "rapier": "sword", "spear": "pole", "trident": "pole", "glaive": "edge_pole", "halberd": "edge_pole", "axe": "edge_heavy", "hammer": "heavy", "anchor": "heavy",
           "scythe": "pole", "staff": "pole", "wand": "dagger", "fan": "dagger", "bow": "bow", "crossbow": "crossbow", "pistol": "gun", "spellbook": "tool", "shield": "shield"}
POSES["bow"]["thirdperson_lefthand"]["rotation"] = [-80, -280, 40]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Types: " + ", ".join(TYPES) + ". Emblems: " + ", ".join(SMALL) + ".")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sheet", help="every type in four palettes")
    s.add_argument("out")
    w = sub.add_parser("draw", help="one weapon")
    w.add_argument("out"), w.add_argument("--type", required=True, choices=TYPES), w.add_argument("--scale", type=int, default=1)
    for key in ("blade", "metal", "grip", "gem", "emblem", "style"):
        w.add_argument("--" + key)
    a = p.parse_args(argv)
    if a.command == "sheet":
        looks = [dict(blade="silver", metal="gold", grip="wood", gem="coral"), dict(blade="petal", metal="gold", grip="leaf", gem="leaf"), dict(blade="teal", metal="sand", grip="wood", gem="coral"), dict(blade="ice", metal="silver", grip="night", gem="gold")]
        out = Image.new("RGBA", (len(TYPES) * 34 + 2, 34 * len(looks) + 2), (70, 84, 78, 255))
        for i, kind in enumerate(TYPES):
            for j, look in enumerate(looks):
                out.alpha_composite(weapon(kind, **look, **({"pull": j} if kind in FRAMES else {})).image(), (2 + 34 * i, 2 + 34 * j))
        out.resize((out.width * 3, out.height * 3), Image.NEAREST).save(a.out)
    else:
        im = weapon(a.type, **{k: getattr(a, k) for k in ("blade", "metal", "grip", "gem", "emblem", "style") if getattr(a, k)}).image()
        im.resize((im.width * a.scale, im.height * a.scale), Image.NEAREST).save(a.out)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

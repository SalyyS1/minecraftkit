#!/usr/bin/env python3
"""Big pixel icons (24x24, outline and light) and the chunky title letters for menus, ESC screen and HUD.

    python pack_icons.py sheet icons.png                 # every icon by name, enlarged
    python pack_icons.py title out.png "Cửa Hàng" --ramp gold

An icon is a list of parts, back to front. Each part is one shape in one ramp; light from the top left, rim light and the dark
line between parts are added here, so a new icon needs only shapes:
    ["disc", [x0, y0, x1, y1], "gold", 3]        ellipse inside this box          ["box", [x, y, w, h], ...]
    ["poly", [x, y, x, y, ...], "silver", 3]     filled polygon                   ["line", [x, y, x, y, ...], ramp, level, "2"]  width 2
    ["dots", [x, y, x, y, ...], "snow", 5]       single flat pixels
A fifth entry holds flags: "o" round like a ball, "f" flat, "x" cuts a hole, "s" no dark line around it, a digit = line width.
Used by pack_frames.py, pack_kit.py and dialog_kit.py. Needs Pillow; nothing is read from disk.
"""
from __future__ import annotations

import argparse
import functools
import math
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_art as art  # noqa: E402
from pack_art import Sprite  # noqa: E402


# ---- shapes ----------------------------------------------------------------------------------
def _cells(kind: str, at, width: int, w: int, h: int) -> set[tuple[int, int]]:
    page = Image.new("1", (w, h))
    pen = ImageDraw.Draw(page)
    if kind == "box":
        pen.rectangle((at[0], at[1], at[0] + at[2] - 1, at[1] + at[3] - 1), fill=1)
    elif kind == "disc":
        pen.ellipse(tuple(at), fill=1)
    elif kind == "poly":
        pen.polygon(list(at), fill=1, outline=1)
    elif kind == "line":
        points = list(zip(at[::2], at[1::2]))
        out = set()
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            n = max(abs(x1 - x0), abs(y1 - y0), 1)
            for i in range(n + 1):
                x, y = round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)
                out |= {(x + a, y + b) for a in range(width) for b in range(width)}
        return {(x, y) for x, y in out if 0 <= x < w and 0 <= y < h}
    elif kind == "dots":
        return {(x, y) for x, y in zip(at[::2], at[1::2]) if 0 <= x < w and 0 <= y < h}
    else:
        raise ValueError(f"unknown shape {kind!r}; use box, disc, poly, line or dots")
    return {(i % w, i // w) for i, v in enumerate(page.convert("L").tobytes()) if v}


def shade(s: Sprite, cells: set, ramp: str, level: float, flags: str = "") -> Sprite:
    """Put one lit part on the sprite. The heart of every big picture of the kit."""
    if not cells:
        return s
    if "x" in flags:
        for p in cells:
            s.px.pop(p, None)
        return s
    if "f" in flags:
        for x, y in cells:
            s.set(x, y, ramp, level)
        return s
    if "s" not in flags:                                            # a dark line where the part lies on another one
        for x, y in cells:
            for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if p not in cells and p in s.px:
                    s.px[p] = (s.px[p][0], max(0, min(1, s.px[p][1] - 2)), s.px[p][2])
    xs, ys = [p[0] for p in cells], [p[1] for p in cells]
    x0, y0, bw, bh = min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    for x, y in cells:
        u, v = (x - x0 + .5) / bw * 2 - 1, (y - y0 + .5) / bh * 2 - 1
        if "o" in flags:                                            # ball: lit from the top left, a little light back from below
            z = math.sqrt(max(0, 1 - u * u - v * v))
            lit = (-u * .5 - v * .62 + z * .6)
            step = 1.7 if lit > .88 else 1 if lit > .62 else 0 if lit > .2 else -1 if lit > -.3 else -2
        else:
            along = -(u + v) / 2
            step = 1 if along > .5 else -1 if along < -.55 else 0
            if min(bw, bh) > 2:
                lit = (x - 1, y) not in cells or (x, y - 1) not in cells
                dark = (x + 1, y) not in cells or (x, y + 1) not in cells
                step += (lit and not dark) - (dark and not lit)
            step = max(-2, min(2, step))
        s.set(x, y, ramp, level + step)
    return s


def drawn(parts, w: int = 24, h: int = 24, outline: bool = True, swap: dict | None = None) -> Sprite:
    """A picture from parts. swap renames ramps, for example {"gold": "ice"}."""
    s = Sprite(w, h)
    for part in parts:
        kind, at, ramp, level, *rest = part
        flags = str(rest[0]) if rest else ""
        width = next((int(c) for c in flags if c.isdigit()), 1)
        shade(s, _cells(kind, at, width, w, h), (swap or {}).get(ramp, ramp), level, flags + ("f" if kind == "dots" else ""))
    return s.outline("ink") if outline else s


def _both(parts, w=23):
    """The parts and their mirror image; the mirrored ones stand on the side away from the light."""
    out = []
    for kind, at, ramp, level, *rest in parts:
        out.append((kind, at, ramp, level, *rest))
        if kind == "box":
            m = [w - at[0] - at[2] + 1, at[1], at[2], at[3]]
        elif kind == "disc":
            m = [w - at[2], at[1], w - at[0], at[3]]
        else:
            thick = next((int(c) for c in str(rest[0]) if c.isdigit()), 1) - 1 if rest and kind == "line" else 0
            m = [w - v - thick if i % 2 == 0 else v for i, v in enumerate(at)]
        out.append((kind, m, ramp, level - (0 if kind == "dots" else .5), *rest))
    return out


def _round(n, x, y, r, make, turn=0.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n + turn
        out += make(x + r * math.cos(a), y + r * math.sin(a), a)
    return out


def _spike(a, x=11.5, y=11.5, near=4, far=10.5, wide=2.2):
    c, s = math.cos(a), math.sin(a)
    return [round(v) for v in (x + near * c - wide * s, y + near * s + wide * c, x + far * c, y + far * s, x + near * c + wide * s, y + near * s - wide * c)]


PARTS = {
    "sword": [("poly", [19, 2, 21, 2, 21, 4, 10, 15, 8, 13], "silver", 3), ("line", [19, 3, 10, 12], "snow", 5, "f"), ("poly", [5, 11, 7, 10, 13, 16, 12, 18], "gold", 3), ("line", [7, 15, 4, 18], "wood", 3, "2"), ("disc", [2, 18, 5, 21], "gold", 3, "o")],
    "axe": [("line", [16, 4, 5, 20], "wood", 3, "2"), ("poly", [10, 3, 14, 2, 20, 8, 21, 14, 16, 13, 12, 9], "silver", 3), ("line", [20, 8, 21, 14, 16, 13], "snow", 5, "f"), ("box", [13, 5, 4, 3], "gold", 3)],
    "hammer": [("line", [12, 9, 4, 20], "wood", 3, "2"), ("poly", [8, 5, 13, 2, 21, 9, 17, 14], "steel", 3), ("line", [9, 5, 13, 3, 16, 5], "silver", 4, "f"), ("poly", [18, 6, 21, 9, 17, 14, 14, 11], "steel", 2)],
    "pick": [("line", [15, 8, 4, 19], "wood", 3, "2"), ("poly", [6, 4, 12, 2, 18, 5, 21, 11, 19, 17, 17, 10, 13, 6], "silver", 3)],
    "bow": [("line", [6, 3, 14, 5, 18, 9, 20, 17], "wood", 3, "2"), ("line", [6, 4, 19, 17], "linen", 4, "f"), ("line", [18, 5, 6, 17], "silver", 3, "1"), ("poly", [18, 2, 21, 2, 21, 5], "silver", 4), ("poly", [3, 17, 6, 16, 7, 18, 5, 20], "blood", 3), ("disc", [14, 5, 18, 9], "gold", 3, "o")],
    "shield": [("poly", [4, 3, 11, 5, 12, 5, 19, 3, 20, 10, 17, 17, 12, 21, 11, 21, 6, 17, 3, 10], "gold", 3), ("poly", [6, 6, 11, 7, 12, 7, 17, 6, 17, 11, 15, 15, 12, 18, 11, 18, 8, 15, 6, 11], "blood", 3), ("box", [11, 7, 2, 11], "snow", 4, "f"), ("box", [6, 10, 12, 2], "snow", 4, "f"), ("disc", [9, 8, 14, 13], "gold", 3, "o")],
    "helmet": [("disc", [4, 3, 19, 20], "steel", 3, "o"), ("box", [4, 11, 16, 9], "steel", 3, "s"), ("poly", [10, 9, 13, 9, 13, 20, 18, 20, 18, 12, 5, 12, 5, 20, 10, 20], "ink", 1, "f"), ("box", [10, 7, 4, 11], "gold", 3), ("poly", [10, 1, 13, 1, 19, 3, 14, 5, 10, 5], "blood", 3)],
    "coin": [("disc", [2, 2, 21, 21], "gold", 2), ("disc", [4, 3, 18, 18], "gold", 3, "o"), ("disc", [7, 6, 16, 15], "gold", 2), ("poly", [11, 6, 13, 9, 16, 10, 13, 12, 12, 15, 10, 12, 7, 10, 10, 9], "gold", 5, "f")],
    "coins": [("disc", [9, 13, 22, 21], "gold", 2), ("disc", [9, 10, 22, 18], "gold", 3), ("disc", [1, 15, 14, 22], "gold", 2), ("disc", [1, 12, 14, 19], "gold", 3), ("disc", [1, 9, 14, 16], "gold", 3), ("disc", [4, 11, 11, 14], "gold", 2, "f"), ("disc", [8, 1, 18, 9], "gold", 3, "o"), ("dots", [12, 4, 13, 3, 13, 4, 13, 5, 14, 4], "gold", 5)],
    "bag": [("disc", [2, 8, 21, 22], "wood", 3, "o"), ("poly", [8, 9, 6, 3, 10, 5, 13, 2, 15, 5, 18, 4, 15, 9], "wood", 4), ("box", [7, 8, 10, 2], "gold", 3), ("disc", [8, 12, 15, 19], "gold", 3, "o"), ("dots", [11, 14, 12, 14, 11, 15, 11, 16, 12, 17, 11, 17], "gold", 1)],
    "gem": [("poly", [6, 4, 17, 4, 22, 10, 12, 21, 11, 21, 1, 10], "violet", 3), ("poly", [8, 10, 15, 10, 12, 20, 11, 20], "violet", 4, "s"), ("poly", [6, 5, 10, 5, 7, 10, 3, 10], "violet", 4, "fs"), ("line", [2, 10, 21, 10], "violet", 5, "f"), ("dots", [6, 7, 7, 6, 8, 5, 5, 8], "snow", 5)],
    "chest": [("poly", [2, 9, 4, 4, 19, 4, 21, 9, 21, 12, 2, 12], "wood", 4), ("box", [2, 11, 20, 10], "wood", 3), ("box", [2, 10, 20, 2], "ink", 1, "f"), ("box", [4, 4, 3, 17], "gold", 3), ("box", [17, 4, 3, 17], "gold", 3), ("box", [9, 9, 6, 6], "gold", 4), ("dots", [11, 11, 12, 11, 11, 12, 12, 12, 11, 13], "ink", 0)],
    "key": [("disc", [2, 2, 12, 12], "gold", 3), ("disc", [5, 5, 9, 9], "gold", 3, "x"), ("line", [10, 10, 19, 19], "gold", 3, "3"), ("line", [15, 20, 18, 17], "gold", 3, "2"), ("line", [11, 16, 13, 14], "gold", 3, "2")],
    "map": [("poly", [1, 5, 8, 3, 8, 19, 1, 21], "linen", 4), ("poly", [8, 3, 15, 5, 15, 21, 8, 19], "linen", 3), ("poly", [15, 5, 22, 3, 22, 19, 15, 21], "linen", 4), ("poly", [3, 8, 7, 7, 12, 10, 11, 14, 5, 15, 3, 12], "leaf", 3, "s"), ("dots", [8, 16, 10, 17, 12, 17, 14, 16, 16, 14], "blood", 3), ("line", [17, 9, 20, 12], "blood", 3, "f2"), ("line", [20, 9, 17, 12], "blood", 3, "f2")],
    "compass": [("disc", [1, 1, 22, 22], "gold", 3), ("disc", [4, 4, 19, 19], "night", 2), ("poly", [16, 5, 13, 13, 10, 10], "blood", 4, "s"), ("poly", [7, 18, 13, 13, 10, 10], "snow", 4, "s"), ("dots", [11, 5, 12, 5, 11, 18, 12, 18, 5, 11, 5, 12, 18, 11, 18, 12], "gold", 4), ("box", [11, 11, 2, 2], "gold", 5, "f")],
    "book": [("poly", [2, 5, 11, 7, 12, 7, 21, 5, 21, 19, 12, 21, 11, 21, 2, 19], "blood", 3), ("poly", [3, 3, 9, 3, 11, 5, 11, 19, 3, 17], "paper", 4), ("poly", [20, 3, 14, 3, 12, 5, 12, 19, 20, 17], "paper", 3), ("line", [5, 7, 9, 8], "wood", 3, "f"), ("line", [5, 10, 9, 11], "wood", 3, "f"), ("line", [5, 13, 8, 14], "wood", 3, "f"), ("line", [14, 8, 18, 7], "wood", 3, "f"), ("line", [14, 11, 18, 10], "wood", 3, "f"), ("poly", [16, 12, 18, 12, 18, 18, 17, 17, 16, 18], "gold", 4, "f")],
    "scroll": [("box", [5, 4, 14, 16], "paper", 4), ("disc", [2, 1, 21, 6], "paper", 3), ("disc", [2, 17, 21, 22], "paper", 3), ("line", [8, 9, 15, 9], "wood", 3, "f"), ("line", [8, 11, 14, 11], "wood", 3, "f"), ("line", [8, 13, 15, 13], "wood", 3, "f"), ("dots", [4, 3, 4, 4, 19, 3, 19, 4, 4, 19, 4, 20, 19, 19, 19, 20], "wood", 2), ("disc", [12, 13, 17, 18], "blood", 3, "o")],
    "quest": [("poly", [8, 2, 15, 2, 14, 14, 9, 14], "gold", 4), ("disc", [8, 16, 15, 22], "gold", 3, "o"), ("line", [10, 4, 10, 11], "snow", 5, "f")],
    "heart": [("disc", [1, 3, 12, 14], "blood", 3, "o"), ("disc", [11, 3, 22, 14], "blood", 3), ("poly", [2, 11, 21, 11, 12, 21, 11, 21], "blood", 3, "s"), ("disc", [2, 4, 13, 13], "blood", 4, "os"), ("line", [4, 7, 5, 6, 7, 5], "snow", 5, "f"), ("dots", [4, 8, 5, 7], "snow", 5)],
    "potion": [("disc", [3, 8, 20, 22], "ice", 4, "o"), ("disc", [4, 12, 19, 22], "blood", 3, "os"), ("box", [4, 13, 16, 2], "blood", 5, "f"), ("box", [9, 4, 6, 6], "ice", 4), ("box", [8, 1, 8, 4], "wood", 4), ("dots", [7, 11, 6, 12, 6, 13, 8, 17, 14, 18, 12, 16], "snow", 5)],
    "star": [("poly", [11, 1, 12, 1, 15, 8, 22, 9, 17, 14, 18, 21, 12, 18, 11, 18, 5, 21, 6, 14, 1, 9, 8, 8], "gold", 3), ("poly", [11, 3, 12, 3, 13, 10, 11, 16, 8, 14, 3, 10, 9, 9], "gold", 4, "s"), ("dots", [11, 5, 10, 7, 9, 9, 7, 10], "snow", 5)],
    "trophy": [("line", [5, 5, 2, 5, 2, 9, 6, 12], "gold", 3, "2"), ("line", [17, 5, 20, 5, 20, 9, 16, 12], "gold", 2, "2"), ("poly", [5, 2, 18, 2, 17, 10, 13, 14, 10, 14, 6, 10], "gold", 3), ("box", [10, 14, 4, 4], "gold", 2), ("box", [6, 18, 12, 4], "wood", 3), ("line", [8, 4, 8, 9], "snow", 5, "f"), ("dots", [12, 5, 11, 6, 12, 6, 13, 6, 12, 7], "gold", 1)],
    "crown": [("poly", [2, 6, 7, 12, 11, 3, 12, 3, 16, 12, 21, 6, 20, 20, 3, 20], "gold", 3), ("box", [3, 16, 18, 5], "gold", 4), ("disc", [10, 1, 13, 4], "blood", 3, "o"), ("disc", [1, 4, 4, 7], "ice", 3, "o"), ("disc", [19, 4, 22, 7], "ice", 3, "o"), ("box", [11, 17, 2, 3], "blood", 4, "f"), ("box", [6, 17, 2, 3], "ice", 4, "f"), ("box", [16, 17, 2, 3], "ice", 3, "f")],
    "skull": [("disc", [2, 1, 21, 17], "bone", 4, "o"), ("box", [7, 14, 10, 8], "bone", 3), ("disc", [5, 8, 10, 13], "ink", 0, "f"), ("disc", [13, 8, 18, 13], "ink", 0, "f"), ("poly", [11, 13, 12, 13, 13, 15, 10, 15], "ink", 0, "f"), ("line", [9, 18, 9, 22], "ink", 1, "f"), ("line", [12, 18, 12, 22], "ink", 1, "f"), ("line", [15, 18, 15, 22], "ink", 1, "f"), ("dots", [6, 4, 7, 3, 8, 3], "bone", 5)],
    "bones": [*_both([("line", [5, 5, 18, 18], "bone", 3, "2"), ("disc", [1, 3, 5, 7], "bone", 4, "o"), ("disc", [3, 1, 7, 5], "bone", 4, "o"), ("disc", [16, 18, 20, 22], "bone", 3, "o"), ("disc", [18, 16, 22, 20], "bone", 3, "o")])],
    "flame": [("poly", [12, 1, 15, 6, 14, 9, 18, 6, 20, 13, 18, 19, 13, 22, 9, 22, 4, 18, 3, 12, 6, 8, 8, 11], "magma", 3), ("poly", [12, 8, 15, 13, 16, 18, 12, 21, 9, 21, 6, 17, 8, 14, 10, 15], "gold", 3, "s"), ("poly", [11, 14, 13, 18, 11, 21, 9, 19], "gold", 5, "fs")],
    "flake": [*[("line", [11, 11, *[round(11 + 9.5 * f(i * math.pi / 3 + math.pi / 6)) for f in (math.cos, math.sin)]], "ice", 4, "2s") for i in range(6)], *[("line", [*[round(11 + 7 * f(a)) for f in (math.cos, math.sin)], *[round(11 + 10 * f(a + t)) for f in (math.cos, math.sin)]], "ice", 5, "1s") for i in range(6) for a in [i * math.pi / 3 + math.pi / 6] for t in (-.42, .42)], ("disc", [8, 8, 15, 15], "ice", 4, "o"), ("dots", [10, 10, 11, 10, 10, 11], "snow", 5)],
    "leaf": [("poly", [20, 2, 21, 9, 18, 16, 11, 19, 5, 18, 4, 12, 8, 6, 14, 3], "leaf", 3), ("line", [2, 21, 7, 16, 18, 5], "leaf", 1, "f"), ("line", [11, 12, 10, 7], "leaf", 1, "f"), ("line", [14, 9, 14, 5], "leaf", 1, "f"), ("line", [11, 12, 16, 13], "leaf", 1, "f"), ("line", [8, 15, 13, 16], "leaf", 1, "f"), ("line", [2, 21, 5, 18], "wood", 3, "2")],
    "blossom": [*[("disc", [round(11.5 + 6 * math.cos(a) - 4.6), round(11.5 + 6 * math.sin(a) - 4.6), round(11.5 + 6 * math.cos(a) + 4.6), round(11.5 + 6 * math.sin(a) + 4.6)], "petal", 4, "o") for a in (-1.571, -.314, .942, 2.199, 3.456)], ("disc", [8, 8, 15, 15], "gold", 3, "o"), ("dots", [11, 5, 12, 5, 17, 9, 15, 17, 8, 17, 6, 9], "petal", 2)],
    "sun": [*[("poly", _spike(i * math.pi / 4, far=11 if i % 2 == 0 else 10), "coral" if i % 2 else "gold", 3, "s") for i in range(8)], ("disc", [5, 5, 18, 18], "gold", 4, "o"), ("dots", [9, 10, 9, 11, 14, 10, 14, 11, 10, 14, 11, 15, 12, 15, 13, 14], "gold", 1)],
    "moon": [("disc", [2, 1, 21, 21], "straw", 4), ("disc", [8, -2, 25, 15], "straw", 4, "x"), ("disc", [5, 12, 8, 15], "straw", 2, "f"), ("dots", [10, 18, 11, 18, 4, 9], "straw", 2), ("poly", [16, 4, 17, 6, 19, 7, 17, 8, 16, 10, 15, 8, 13, 7, 15, 6], "gold", 5, "f")],
    "gear": [*[("poly", _spike(i * math.pi / 4, near=6, far=10.6, wide=3), "brass", 3, "s") for i in range(8)], ("disc", [3, 3, 20, 20], "brass", 3, "o"), ("disc", [7, 7, 16, 16], "brass", 2), ("disc", [9, 9, 14, 14], "ink", 1, "x")],
    "anvil": [("poly", [1, 5, 22, 5, 22, 9, 16, 12, 7, 12, 3, 9], "steel", 3), ("box", [8, 11, 7, 6], "steel", 2), ("poly", [4, 21, 6, 17, 17, 17, 19, 21], "steel", 3), ("line", [5, 5, 20, 5], "silver", 4, "f")],
    "home": [("box", [4, 10, 16, 12], "linen", 3), ("box", [15, 3, 4, 6], "steel", 3), ("poly", [11, 1, 12, 1, 22, 11, 20, 13, 12, 5, 11, 5, 3, 13, 1, 11], "blood", 3), ("box", [10, 14, 5, 8], "wood", 3), ("box", [6, 13, 3, 4], "gold", 4), ("box", [16, 13, 3, 4], "gold", 4), ("dots", [13, 18], "gold", 5)],
    "portal": [("disc", [2, 1, 21, 22], "steel", 3), ("disc", [5, 4, 18, 21], "violet", 2, "f"), ("disc", [7, 6, 16, 19], "violet", 3, "f"), ("disc", [9, 9, 14, 16], "violet", 4, "f"), ("disc", [10, 11, 13, 14], "violet", 5, "f"), ("dots", [7, 8, 15, 7, 16, 16, 8, 18, 12, 6], "snow", 5), ("dots", [3, 8, 4, 16, 19, 6, 20, 14, 11, 2], "steel", 1)],
    "player": [("poly", [3, 22, 4, 17, 8, 15, 15, 15, 19, 17, 20, 22], "ice", 3), ("disc", [6, 2, 17, 15], "straw", 4, "o"), ("poly", [6, 8, 6, 4, 9, 1, 15, 1, 18, 5, 17, 9, 15, 5, 9, 6], "wood", 3), ("dots", [9, 9, 9, 10, 14, 9, 14, 10], "ink", 0), ("dots", [11, 13, 12, 13], "blood", 3)],
    "friends": [("poly", [11, 21, 12, 15, 21, 15, 22, 21], "leaf", 3), ("disc", [12, 5, 21, 15], "straw", 3, "o"), ("poly", [12, 9, 13, 5, 19, 4, 22, 9, 19, 7], "ink", 3), ("poly", [1, 22, 2, 16, 13, 16, 14, 22], "blood", 3), ("disc", [2, 4, 13, 16], "straw", 4, "o"), ("poly", [2, 9, 3, 4, 10, 2, 14, 8, 10, 7], "wood", 3), ("dots", [5, 10, 5, 11, 10, 10, 10, 11], "ink", 0)],
    "mail": [("box", [1, 5, 22, 15], "paper", 4), ("line", [2, 18, 9, 12], "paper", 2, "f"), ("line", [21, 18, 14, 12], "paper", 2, "f"), ("poly", [1, 5, 22, 5, 12, 14, 11, 14], "paper", 4), ("disc", [9, 10, 14, 15], "blood", 3, "o")],
    "gift": [("box", [3, 11, 18, 11], "blood", 3), ("box", [1, 7, 22, 5], "blood", 4), ("box", [10, 7, 4, 15], "gold", 4), ("disc", [4, 1, 12, 7], "gold", 3), ("disc", [11, 1, 19, 7], "gold", 3), ("dots", [7, 4, 8, 4, 15, 4, 16, 4], "blood", 1), ("box", [10, 4, 4, 4], "gold", 4)],
    "calendar": [("box", [2, 4, 20, 18], "paper", 4), ("box", [2, 4, 20, 5], "blood", 3), ("box", [6, 1, 3, 5], "silver", 3), ("box", [15, 1, 3, 5], "silver", 3), *[("box", [5 + 5 * i, 11 + 4 * j, 3, 2], "wood", 3, "f") for i in range(3) for j in range(2)], ("line", [13, 17, 15, 19, 20, 13], "leaf", 3, "2")],
    "lock": [("line", [7, 11, 7, 5, 9, 3, 14, 3, 16, 5, 16, 11], "silver", 3, "2"), ("box", [3, 10, 18, 12], "gold", 3), ("disc", [10, 13, 13, 16], "ink", 0, "f"), ("box", [11, 15, 2, 4], "ink", 0, "f")],
    "door": [("box", [3, 1, 14, 21], "wood", 2), ("box", [5, 3, 10, 19], "gold", 5, "f"), ("poly", [5, 3, 11, 5, 11, 22, 5, 22], "wood", 3), ("dots", [9, 13, 9, 14], "gold", 5), ("line", [13, 12, 21, 12], "leaf", 4, "2"), ("poly", [18, 8, 22, 12, 22, 13, 18, 17], "leaf", 4)],
    "bell": [("poly", [9, 4, 14, 4, 17, 8, 18, 15, 21, 18, 2, 18, 5, 15, 6, 8], "gold", 3), ("disc", [10, 1, 13, 4], "gold", 4, "o"), ("disc", [9, 18, 14, 22], "gold", 2, "o"), ("line", [8, 8, 7, 14], "snow", 5, "f")],
    "food": [("line", [15, 15, 20, 20], "bone", 4, "2"), ("disc", [18, 20, 20, 22], "bone", 5, "o"), ("disc", [20, 18, 22, 20], "bone", 5, "o"), ("disc", [1, 1, 17, 17], "autumn", 3, "o"), ("line", [5, 6, 7, 4, 9, 4], "gold", 5, "f"), ("dots", [11, 12, 8, 13, 13, 9], "autumn", 1)],
    "bread": [("poly", [2, 15, 4, 9, 13, 3, 19, 3, 22, 7, 20, 13, 11, 20, 5, 20], "straw", 2), ("line", [7, 10, 10, 14], "straw", 5, "2"), ("line", [11, 7, 14, 11], "straw", 5, "2"), ("line", [15, 5, 18, 8], "straw", 5, "2")],
    "fish": [("poly", [15, 12, 22, 5, 21, 12, 22, 19], "coral", 3), ("disc", [1, 5, 18, 18], "coral", 3, "o"), ("poly", [8, 5, 13, 1, 14, 6], "coral", 2), ("disc", [4, 9, 7, 12], "snow", 5, "f"), ("dots", [5, 10, 5, 11], "ink", 0), ("line", [10, 8, 11, 11, 10, 15], "coral", 1, "f"), ("dots", [13, 10, 14, 12, 13, 14], "coral", 5)],
    "eye": [("poly", [1, 12, 6, 6, 11, 4, 12, 4, 17, 6, 22, 12, 17, 18, 12, 20, 11, 20, 6, 18], "bone", 4), ("disc", [6, 6, 17, 17], "blood", 3, "o"), ("poly", [11, 7, 12, 7, 13, 12, 12, 16, 11, 16, 10, 12], "ink", 0, "f"), ("dots", [9, 9, 9, 10, 10, 9], "snow", 5)],
    "wave": [("poly", [1, 21, 1, 13, 5, 6, 11, 2, 18, 4, 21, 9, 18, 13, 15, 12, 16, 9, 13, 8, 11, 12, 13, 17, 22, 19, 22, 21], "teal", 3), ("line", [5, 7, 11, 3, 17, 5, 20, 9], "snow", 5, "2f"), ("line", [4, 13, 7, 9, 10, 7], "teal", 5, "f"), ("dots", [17, 15, 20, 14, 19, 2, 22, 6], "snow", 5)],
    "shell": [("poly", [11, 21, 12, 21, 17, 18, 22, 10, 20, 5, 15, 2, 8, 2, 3, 5, 1, 10, 6, 18], "petal", 4), *[("line", [11, 19, x, y], "petal", 2, "f") for x, y in ((4, 7), (8, 4), (15, 4), (19, 7))], ("line", [11, 19, 11, 3], "petal", 5, "f"), ("box", [8, 19, 8, 3], "petal", 3)],
    "rune": [("poly", [8, 1, 15, 1, 20, 6, 20, 17, 15, 22, 8, 22, 3, 17, 3, 6], "night", 3), ("line", [11, 4, 11, 19], "neon", 4, "2f"), ("line", [12, 5, 16, 9, 12, 12], "neon", 4, "2f"), ("line", [11, 11, 7, 8], "neon", 4, "2f"), ("dots", [11, 6, 11, 10, 11, 15], "snow", 5)],
    "chip": [*[("line", at, "gold", 3, "2") for at in ([7, 1, 7, 21], [15, 1, 15, 21], [1, 7, 21, 7], [1, 15, 21, 15], [11, 1, 11, 21], [1, 11, 21, 11])], ("box", [4, 4, 16, 16], "ink", 3), ("box", [8, 8, 8, 8], "neon", 3), ("dots", [9, 9, 10, 9, 9, 10], "snow", 5), ("dots", [6, 6], "ink", 5)],
    "anchor": [("disc", [8, 1, 15, 8], "silver", 3), ("disc", [10, 3, 13, 6], "silver", 3, "x"), ("box", [10, 7, 4, 15], "silver", 3), ("box", [6, 8, 12, 3], "wood", 3), ("line", [3, 13, 4, 17, 8, 20, 11, 21, 12, 21, 15, 20, 18, 17, 19, 13], "silver", 3, "2s"), ("poly", [1, 15, 3, 11, 6, 15], "silver", 4), ("poly", [17, 15, 20, 11, 22, 15], "silver", 3)],
    "bolt": [("poly", [14, 1, 4, 13, 10, 13, 8, 22, 19, 9, 13, 9, 17, 1], "gold", 4), ("line", [14, 3, 8, 11], "snow", 5, "f")],
    "drop": [("poly", [11, 1, 12, 1, 18, 11, 5, 11], "ice", 3, "s"), ("disc", [3, 7, 20, 22], "ice", 3, "os"), ("poly", [11, 2, 12, 2, 16, 10, 7, 10], "ice", 4, "fs"), ("line", [7, 13, 7, 16, 9, 18], "snow", 5, "2f")],
    "candle": [("box", [8, 10, 8, 12], "paper", 4), ("line", [8, 11, 8, 14], "paper", 5, "f"), ("dots", [14, 13, 14, 14, 14, 15, 10, 12], "paper", 2), ("line", [11, 7, 11, 9], "ink", 1, "f"), ("poly", [11, 1, 12, 1, 14, 5, 12, 8, 10, 7, 9, 5], "gold", 4), ("dots", [11, 5, 11, 6], "snow", 5), ("poly", [4, 20, 19, 20, 17, 22, 6, 22], "brass", 3)],
    "lantern": [("line", [9, 4, 9, 1, 14, 1, 14, 4], "steel", 3, "f"), ("poly", [7, 7, 9, 4, 14, 4, 16, 7], "steel", 3), ("box", [6, 7, 12, 12], "gold", 4), ("poly", [11, 9, 12, 9, 14, 13, 12, 17, 11, 17, 9, 13], "snow", 5, "f"), ("box", [6, 7, 2, 12], "steel", 3), ("box", [16, 7, 2, 12], "steel", 2), ("box", [5, 18, 14, 4], "steel", 3)],
    "rocket": [("poly", [8, 14, 4, 17, 4, 21, 9, 19], "blood", 3), ("poly", [15, 14, 19, 17, 19, 21, 14, 19], "blood", 2), ("poly", [9, 18, 14, 18, 12, 23, 11, 23], "gold", 4), ("poly", [11, 1, 12, 1, 16, 7, 16, 15, 14, 19, 9, 19, 7, 15, 7, 7], "silver", 4), ("poly", [11, 1, 12, 1, 15, 5, 8, 5], "blood", 3), ("disc", [9, 8, 14, 13], "ice", 3, "o")],
    "check": [("poly", [2, 12, 5, 9, 9, 13, 18, 3, 22, 6, 9, 21], "leaf", 3)],
    "cross": [("poly", [2, 5, 5, 2, 12, 9, 18, 2, 21, 5, 14, 12, 21, 18, 18, 21, 11, 14, 5, 21, 2, 18, 9, 11], "blood", 3)],
    "plus": [("poly", [9, 2, 14, 2, 14, 9, 21, 9, 21, 14, 14, 14, 14, 21, 9, 21, 9, 14, 2, 14, 2, 9, 9, 9], "leaf", 3)],
    "minus": [("box", [2, 9, 20, 6], "coral", 3)],
    "left": [("poly", [11, 2, 11, 7, 21, 7, 21, 16, 11, 16, 11, 21, 1, 12, 1, 11], "gold", 3)],
    "right": [("poly", [12, 2, 12, 7, 2, 7, 2, 16, 12, 16, 12, 21, 22, 12, 22, 11], "gold", 3)],
    "stats": [("box", [2, 13, 5, 8], "blood", 3), ("box", [9, 8, 5, 13], "gold", 3), ("box", [16, 3, 5, 18], "leaf", 3), ("box", [1, 20, 22, 2], "steel", 3)],
    "talk": [("disc", [1, 2, 22, 17], "paper", 4), ("poly", [5, 14, 11, 16, 4, 22], "paper", 4, "s"), ("box", [6, 8, 3, 3], "wood", 2, "f"), ("box", [11, 8, 3, 3], "wood", 2, "f"), ("box", [16, 8, 3, 3], "wood", 2, "f")],
    "flag": [("box", [4, 1, 3, 21], "wood", 3), ("poly", [7, 2, 13, 4, 21, 2, 18, 8, 21, 14, 13, 13, 7, 14], "blood", 3), ("disc", [3, 0, 7, 3], "gold", 4, "o")],
    "news": [("poly", [2, 8, 8, 8, 18, 2, 18, 19, 8, 14, 2, 14], "coral", 3), ("box", [2, 8, 5, 7], "silver", 3), ("line", [6, 15, 8, 20], "wood", 3, "3"), ("line", [18, 2, 18, 19], "gold", 4, "2f"), ("dots", [21, 6, 22, 5, 21, 11, 22, 11, 21, 15, 22, 16], "gold", 4)],
    "stamina": [("poly", [10, 2, 17, 2, 16, 11, 22, 15, 22, 20, 6, 20, 6, 17, 10, 14], "leaf", 3), ("box", [5, 18, 18, 4], "wood", 3), ("line", [10, 5, 15, 5], "snow", 5, "f"), ("line", [10, 8, 15, 8], "snow", 5, "f"), ("line", [1, 8, 6, 8], "snow", 4, "f"), ("line", [2, 12, 7, 12], "snow", 4, "f")],
    "clock": [("disc", [1, 1, 22, 22], "gold", 3), ("disc", [4, 4, 19, 19], "paper", 4), ("line", [11, 6, 11, 11, 15, 14], "ink", 1, "2f"), ("dots", [11, 4, 12, 4, 18, 11, 18, 12, 11, 18, 12, 18, 5, 11, 5, 12], "wood", 2)],
    "pin": [("line", [11, 13, 11, 21], "silver", 3, "2"), ("disc", [4, 1, 19, 16], "blood", 3, "o"), ("disc", [9, 5, 14, 10], "snow", 4, "o")],
    "tree": [("box", [9, 14, 5, 8], "wood", 3), ("disc", [1, 7, 13, 18], "leaf", 2, "o"), ("disc", [10, 7, 22, 18], "leaf", 2, "o"), ("disc", [4, 1, 19, 15], "leaf", 3, "o"), ("dots", [8, 5, 13, 9, 6, 13, 17, 12], "blood", 4)],
}
PARTS["petals"], PARTS["dragon"], PARTS["ration"], PARTS["oxygen"] = PARTS["blossom"], [
    ("poly", [3, 13, 8, 5, 15, 4, 21, 9, 22, 15, 17, 22, 9, 22, 12, 17, 6, 17, 1, 16], "blood", 3), ("poly", [12, 5, 18, 1, 16, 7], "bone", 4), ("poly", [17, 7, 22, 4, 20, 10], "bone", 3), ("disc", [8, 8, 11, 11], "gold", 5, "f"), ("dots", [10, 9, 10, 10], "ink", 0), ("dots", [3, 14, 5, 18, 7, 18, 9, 18], "snow", 5)], PARTS["food"], [
    ("box", [7, 5, 10, 17], "ice", 3), ("box", [9, 1, 6, 4], "steel", 3), ("box", [7, 8, 10, 3], "snow", 5, "f"), ("line", [9, 13, 9, 19], "snow", 5, "f"), ("line", [17, 8, 21, 8, 21, 15], "steel", 4, "f"), ("disc", [19, 14, 22, 18], "steel", 4, "o")]
PARTS["radiation"] = [("disc", [1, 1, 22, 22], "gold", 3, "o"), *[("poly", [round(v) for v in (11.5 + 3 * math.cos(a - .5), 11.5 + 3 * math.sin(a - .5), 11.5 + 9 * math.cos(a - .5), 11.5 + 9 * math.sin(a - .5), 11.5 + 9 * math.cos(a + .5), 11.5 + 9 * math.sin(a + .5), 11.5 + 3 * math.cos(a + .5), 11.5 + 3 * math.sin(a + .5))], "ink", 0, "f") for a in (-math.pi / 2, math.pi / 6, math.pi * 5 / 6)], ("disc", [10, 10, 13, 13], "ink", 0, "f")]
OWN: dict[str, Sprite] = {}


def names() -> list[str]:
    return sorted({*PARTS, *OWN, *art.ICON_NAMES})


def add_big_icon(name: str, spec, base=None) -> None:
    """A 24x24 icon of your own: {"parts": [...]}, typed rows or a PNG. It may also replace the big version of a small icon you added."""
    if name in PARTS:
        raise ValueError(f"big icon {name!r} is part of the kit; choose another name")
    s = drawn(spec["parts"]) if isinstance(spec, dict) and "parts" in spec else art.drawing(spec, base=base)
    if s.w > 32 or s.h > 32:
        raise ValueError(f"big icon {name!r} is {s.w}x{s.h}; use 24x24, at most 32x32")
    OWN[name] = s


_CACHE: dict = {}


def big(name: str, *ramps: str) -> Sprite:
    """The 24x24 icon. Other ramps replace its colours in the order in which they appear. A name that only exists small is enlarged."""
    key = (name, *ramps)
    if key not in _CACHE or name in OWN:
        if name in OWN:
            s = OWN[name]
        elif name in PARTS:
            seen = list(dict.fromkeys(p[2] for p in PARTS[name]))
            s = drawn(PARTS[name], swap=dict(zip(seen, ramps)))
        elif name in art.ICON_NAMES:
            small, s = art.icon(name, *ramps), Sprite(24, 24)
            for (x, y), (r, l, _) in small.px.items():
                s.rect(3 + 2 * x, 3 + 2 * y, 2, 2, r, l)
            s.outline("ink")
        else:
            raise ValueError(f"unknown icon {name!r}; use one of {', '.join(names())}")
        _CACHE[key] = s
    return _CACHE[key]


def medium(name: str, *ramps: str) -> Sprite:
    """The 9x9 icon with its ink line, 11x11: for buttons and lists. Names that only exist big are reduced."""
    if name in art.ICON_NAMES:
        return Sprite(11, 11).paste(art.icon(name, *ramps), 1, 1).outline("ink")
    source, s = big(name, *ramps), Sprite(12, 12)
    for y in range(12):
        for x in range(12):                                        # the cell most seen in a 2x2 block; the ink line is dropped and drawn again
            block = [source.px[p] for p in ((2 * x + i, 2 * y + j) for i in (0, 1) for j in (0, 1)) if p in source.px and source.px[p][:2] != ("ink", 0)]
            if len(block) > 1:
                s.set(x, y, *max(block, key=lambda c: (block.count(c), c[1]))[:2])
    return s.outline("ink")


# ---- title letters -------------------------------------------------------------------------------------
# Capitals 10 rows high with strokes two pixels wide, drawn for this kit. Small letters are written as capitals.
_CAPS = {
    "A": "..##../.####./##..##/##..##/##..##/######/######/##..##/##..##/##..##", "B": "#####./######/##..##/##..##/#####./#####./##..##/##..##/######/#####.",
    "C": ".#####/######/##..../##..../##..../##..../##..../##..../######/.#####", "D": "#####./######/##..##/##..##/##..##/##..##/##..##/##..##/######/#####.",
    "E": "######/######/##..../##..../#####./#####./##..../##..../######/######", "F": "######/######/##..../##..../#####./#####./##..../##..../##..../##....",
    "G": ".#####/######/##..../##..../##.###/##.###/##..##/##..##/######/.#####", "H": "##..##/##..##/##..##/##..##/######/######/##..##/##..##/##..##/##..##",
    "I": "####/####/.##./.##./.##./.##./.##./.##./####/####", "J": "..####/..####/....##/....##/....##/....##/....##/##..##/######/.####.",
    "K": "##..##/##..##/##.##./####../###.../###.../####../##.##./##..##/##..##", "L": "##..../##..../##..../##..../##..../##..../##..../##..../######/######",
    "M": "##....##/###..###/########/########/##.##.##/##.##.##/##....##/##....##/##....##/##....##", "N": "##...##/###..##/###..##/####.##/#######/##.####/##..###/##..###/##...##/##...##",
    "O": ".####./######/##..##/##..##/##..##/##..##/##..##/##..##/######/.####.", "P": "#####./######/##..##/##..##/######/#####./##..../##..../##..../##....",
    "Q": ".####../######./##..##./##..##./##..##./##..##./##..##./##.###./#######/.###.##", "R": "#####./######/##..##/##..##/######/#####./####../##.##./##..##/##..##",
    "S": ".#####/######/##..../###.../#####./.#####/...###/....##/######/#####.", "T": "######/######/..##../..##../..##../..##../..##../..##../..##../..##..",
    "U": "##..##/##..##/##..##/##..##/##..##/##..##/##..##/##..##/######/.####.", "V": "##..##/##..##/##..##/##..##/##..##/##..##/##..##/.####./.####./..##..",
    "W": "##....##/##....##/##....##/##....##/##.##.##/##.##.##/########/########/###..###/##....##", "X": "##..##/##..##/.####./.####./..##../..##../.####./.####./##..##/##..##",
    "Y": "##..##/##..##/##..##/######/.####./..##../..##../..##../..##../..##..", "Z": "######/######/....##/...###/..###./.###../###.../##..../######/######",
    "0": ".####./######/##..##/##.###/######/###.##/##..##/##..##/######/.####.", "1": "..##./.###./####./..##./..##./..##./..##./..##./#####/#####", "2": "#####./######/....##/....##/.#####/#####./##..../##..../######/######",
    "3": "#####./######/....##/....##/.####./.####./....##/....##/######/#####.", "4": "##..##/##..##/##..##/##..##/######/######/....##/....##/....##/....##", "5": "######/######/##..../##..../#####./######/....##/....##/######/#####.",
    "6": ".####./#####./##..../##..../#####./######/##..##/##..##/######/.####.", "7": "######/######/....##/....##/...##./...##./..##../..##../..##../..##..", "8": ".####./######/##..##/##..##/.####./######/##..##/##..##/######/.####.",
    "9": ".####./######/##..##/##..##/######/.#####/....##/....##/.#####/.####.", "!": "##/##/##/##/##/##/##/../##/##", "?": "#####./######/....##/....##/..###./..##../..##../....../..##../..##..",
    ".": "../../../../../../../../##/##", ",": "../../../../../../../##/##/.#", ":": "../../##/##/../../##/##/../..", "'": "##/##/.#/../../../../../../..", "-": "..../..../..../..../####/####/..../..../..../....", "+": "....../....../..##../..##../######/######/..##../..##../....../......",
    "/": "....##/....##/...##./...##./..##../..##../.##.../.##.../##..../##....", "&": ".###.../##.##../##.##../.###.../.####../##.##.#/##..###/##..##./#######/.###.##", "Đ": ".#####./.######/.##..##/.##..##/####.##/####.##/.##..##/.##..##/.######/.#####.",
}
_TONES = {"\u0302": ("..##..", ".####.", "##..##"), "\u0306": ("##..##", ".####."), "\u0301": (".##", "##."), "\u0300": ("##.", ".##"), "\u0309": ("###", "..#", ".#."), "\u0303": (".##..#", "#..##."), "\u0308": ("##.##",), "\u0304": ("#####",)}
TITLE_UP, TITLE_BODY, TITLE_DOWN = 8, 10, 3                                # rows above, of and below the capitals


def big_letter(ch: str) -> tuple[int, set[tuple[int, int]]]:
    """Width and cells of one title letter; row 0 is the top of the accents. Works for all Vietnamese letters."""
    w, cells = _big_letter(ch)
    return w, set(cells)


@functools.lru_cache(maxsize=None)
def _big_letter(ch: str):
    ch = ch.upper()
    if ch in _CAPS:
        rows = _CAPS[ch].split("/")
        return len(rows[0]), {(x, y + TITLE_UP) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"}
    base, *marks = unicodedata.normalize("NFD", ch)
    if base not in _CAPS or not marks:
        raise ValueError(f"the title letters have no {ch!r}")
    w, cells = big_letter(base)
    hat = next((m for m in marks if m in "\u0302\u0306"), None)
    tone = next((m for m in marks if m in _TONES and m != hat), None)
    grown = w

    def stamp(rows, x0, bottom):
        nonlocal grown
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#" and bottom - len(rows) + 1 + j >= 0:
                    cells.add((x0 + i, bottom - len(rows) + 1 + j))
        grown = max(grown, x0 + len(rows[0]))
    if "\u031b" in marks:                                               # the horn
        cells |= {(w, TITLE_UP - 1), (w + 1, TITLE_UP - 1), (w + 1, TITLE_UP - 2), (w, TITLE_UP), (w, TITLE_UP + 1), (w - 1, TITLE_UP + 1), (w + 1, TITLE_UP)}
        grown = w + 2
    for m in marks:
        if m not in _TONES and m not in "\u031b\u0323":
            raise ValueError(f"the title letters have no {ch!r}")
    if hat:
        rows = _TONES[hat]
        stamp(rows, (w - len(rows[0])) // 2, TITLE_UP - 2)
        if tone:                                                           # tilde above the hat, the other tones to its right
            rows = _TONES[tone]
            stamp(rows, (w - len(rows[0])) // 2 if tone == "\u0303" else w - 1, TITLE_UP - 6 if tone == "\u0303" else TITLE_UP - 4)
    elif tone:
        rows = _TONES[tone]
        stamp(rows, max(0, (w - len(rows[0]) + (tone in "\u0301\u0309")) // 2), TITLE_UP - 2)
    if "\u0323" in marks:
        cells |= {((w - 2) // 2 + i, TITLE_UP + TITLE_BODY + 1 + j) for i in (0, 1) for j in (0, 1)}
    return grown, cells


def title_width(text: str) -> int:
    """Width of a title with its outline."""
    return sum(5 if c == " " else _big_letter(c)[0] + 1 for c in text) + 1


def can_write(text: str) -> bool:
    try:
        title_width(text)
        return True
    except ValueError:
        return False


def title(text: str, ramp: str = "gold", depth: int = 1, scale: int = 1, edge: str = "ink") -> Sprite:
    """A word like the logo of a game: light at the top, dark at the bottom, ink line, and `depth` rows of side below the letters.
    Height is TITLE_UP + TITLE_BODY + TITLE_DOWN + 2 + depth (times scale); capitals start in row (TITLE_UP + 1) * scale."""
    w, h = title_width(text) * scale + (scale > 1) * 2, (TITLE_UP + TITLE_BODY + TITLE_DOWN + 2) * scale + depth
    s, x, mask = Sprite(w, h), 1, set()
    for ch in text:
        if ch == " ":
            x += 5
            continue
        width, cells = big_letter(ch)
        mask |= {((x + i) * scale + a, (j + 1) * scale + b) for i, j in cells for a in range(scale) for b in range(scale)}
        x += width + 1
    if scale > 1:                                                          # large letters lose their outer corner pixels, that reads as carved
        corner = lambda x, y: any((x + a, y) not in mask and (x, y + b) not in mask and (x + a, y + b) not in mask for a in (1, -1) for b in (1, -1))
        mask -= {p for p in mask if corner(*p)}
    top, last = (TITLE_UP + 1) * scale, (TITLE_UP + 1 + TITLE_BODY) * scale - 1
    for x, y in mask:
        t = (y - top) / max(1, last - top)
        level = 5 if t < .12 else 4 if t < .5 else 3 if t < .86 else 2
        if (x, y - 1) not in mask and level < 5:
            level += 1
        elif (x + 1, y) not in mask and scale > 1:
            level -= 1
        s.set(x, y, ramp, level)
    for d in range(1, depth + 1):                                          # the side of the letters
        for x, y in mask:
            if (x, y + d) not in mask and (x, y + d) not in s.px:
                s.set(x, y + d, ramp, 1)
    return s.outline(edge, 0)


# ---- command line ----------------------------------------------------------------------------------------
def sheet(scale: int = 3) -> Image.Image:
    every, cols = names(), 14
    out = Sprite(cols * 34 + 4, (len(every) + cols - 1) // cols * 38 + 34)
    for i, name in enumerate(every):
        x, y = 6 + 34 * (i % cols), 4 + 38 * (i // cols)
        out.paste(big(name), x + 2, y)
        art.write(out, x + 14, y + 26, name[:8], "paper", 5, None, "centre")
    out.paste(title("Cửa Hàng Đỉnh Ấm 0123"), 4, out.h - 28).paste(title("QUEST LOG", "ice"), 230, out.h - 28)
    page = Image.new("RGBA", (out.w, out.h), (86, 96, 104, 255))
    page.alpha_composite(out.image())
    return page.resize((page.width * scale, page.height * scale), Image.NEAREST)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("sheet", help="draw every icon")
    a.add_argument("out"), a.add_argument("--scale", type=int, default=3)
    b = sub.add_parser("title", help="write a title")
    b.add_argument("out"), b.add_argument("text"), b.add_argument("--ramp", default="gold"), b.add_argument("--scale", type=int, default=2)
    v = p.parse_args(argv)
    try:
        (sheet(v.scale) if v.command == "sheet" else title(v.text, v.ramp, 2, v.scale).image()).save(v.out)
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(v.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

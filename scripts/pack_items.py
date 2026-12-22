#!/usr/bin/env python3
"""Ready 16x16 item drawings that move, in any colours. Used by pack_kit.py.

    python pack_items.py sheet out.png         # every drawing in four palettes with some of its frames

Each function returns a list of Sprites (frames). DIALS return one frame per direction or hour instead of a loop.
"""
from __future__ import annotations

import argparse
import math

from PIL import Image

from pack_art import Sprite, _free, drawing, icon

GLASS = "snow"


def _sprite(rows, x, y, ramps):
    return Sprite(16, 16).text(rows, x, y, ramps)


def flask(ramp="teal", cap="gold", accent=None, count=8):
    """Round potion: the liquid sways and bubbles rise."""
    inside = {(x, y) for x in range(16) for y in range(16) if math.hypot(x - 7.5, y - 9.8) < 4.6 and y >= 6}
    out = []
    for i in range(count):
        s, phase = Sprite(), 2 * math.pi * i / count
        for x, y in inside:
            top = 8 + math.sin(phase + x * 0.7) * 0.8
            if y >= top:
                level = 3 + (x < 6) - (x > 9) - (y > 12) + (1.4 if y - top < 1 else 0)
                s.set(x, y, ramp, level)
            else:
                s.set(x, y, "ink", 2 + (x < 6))
        for k, (bx, start) in enumerate(((6, 0), (9, 3), (8, 6))):
            by = 13 - ((i + start) % count) * 5 / count
            if by > 8.5:
                s.set(bx + (k == 1 and i % 2), round(by), ramp, 5)
        for x, y in ((5, 8), (4, 9), (4, 10), (5, 7)):
            s.set(x, y, GLASS, 5)
        s.set(10, 12, GLASS, 3), s.set(11, 11, GLASS, 3)
        s.text(["dcb", "5.3", "5.3", "dcb"], 6, 2, [GLASS, cap]).rect(7, 3, 1, 2, "ink", 2)
        s.text([".cb.", "dccb"], 6, 0, [GLASS, "wood"]) if cap == "wood" else s.text([".ed.", "edcb"], 6, 0, [GLASS, cap])
        s.set(10, 1, cap, 2), s.set(9, 0, cap, 2)
        out.append(s.outline("ink"))
    return out


def orb(ramp="ice", cap="gold", accent=None, count=12):
    """Glass ball on a claw stand with a band of light turning inside."""
    out = []
    for i in range(count):
        s, turn = Sprite(), 2 * math.pi * i / count
        for x in range(16):
            for y in range(16):
                dx, dy = x - 7.5, y - 6.5
                d = math.hypot(dx, dy)
                if d > 5.7:
                    continue
                swirl = math.sin(math.atan2(dy, dx) * 2 + d * 1.1 - turn * 2)
                level = 2.4 - (dx + dy) * 0.16 + swirl * 1.3
                s.set(x, y, accent if accent and swirl > 0.75 else ramp, level)
        for x, y in ((4, 4), (5, 3), (4, 5)):
            s.set(x, y, GLASS, 5)
        s.text(["e......b", "ed....cb", ".edccbb.", "..edcb..", ".eddccb."], 4, 10, [ramp, cap])
        out.append(s.outline("ink"))
    return out


def _jar(s, cap):
    s.text(["..dccccb..", ".edddddcb.", "..cccccb.."], 3, 1, [GLASS, cap])
    for y in range(4, 14):
        s.set(3 + (y in (4, 13)), y, GLASS, 5 if y < 9 else 4), s.set(12 - (y in (4, 13)), y, GLASS, 2)
    for x in range(5, 11):
        s.set(x, 14, GLASS, 2)
    s.set(5, 6, GLASS, 5), s.set(5, 7, GLASS, 5)
    return s


def flame_jar(ramp="autumn", cap="gold", accent=None, count=6):
    """A flame in a glass jar."""
    shapes = [["...4....", "..44....", "..454.4.", ".45544..", ".455543.", "4555543.", "4555543.", ".34433.."], ["....4...", "...44...", ".4.454..", "..45544.", ".345554.", ".4555543", ".4555543", "..33443."], ["...4....", "..444...", "..4554..", ".345544.", ".4555543", ".4555543", ".3455543", "..34433."]]
    out = []
    for i in range(count):
        s = Sprite()
        s.rect(4, 4, 8, 10, ramp, 0)
        s.rect(5, 9, 6, 5, ramp, 1)
        rows = shapes[(0, 1, 2, 1, 0, 2)[i % 6]]
        s.text([r.replace("5", "e").replace("4", "4") for r in rows], 4, 6, [ramp, accent or "gold"])
        _jar(s, cap)
        out.append(s.outline("ink"))
    return out


def firefly_jar(ramp="gold", cap="wood", accent="leaf", count=16):
    """Three fireflies that wander and glow at different times."""
    out = []
    for i in range(count):
        s, t = Sprite(), 2 * math.pi * i / count
        s.rect(4, 4, 8, 10, "night", 1)
        s.text(["a...b..a", "b.a.c.ab", "cbbccbbc"], 4, 11, [ramp, accent])
        for k in range(3):
            x = round(7.5 + 2.6 * math.sin(t + k * 2.1)), round(7.6 + 1.8 * math.sin(2 * t + k * 1.7))
            glow = math.sin(t * 2 + k * 2.4)
            if glow > -0.2:
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if glow > 0.5:
                        s.set(x[0] + d[0], x[1] + d[1], ramp, 2)
                s.set(*x, ramp, 5 if glow > 0.4 else 4)
            else:
                s.set(*x, ramp, 1)
        _jar(s, cap)
        out.append(s.outline("ink"))
    return out


def globe(ramp="ice", cap="wood", accent="leaf", count=12):
    """Snow globe: a small tree and falling flakes."""
    flakes = [(4, 0), (6, 5), (9, 2), (11, 8), (7, 9), (10, 6), (5, 10)]
    out = []
    for i in range(count):
        s = Sprite()
        for x in range(16):
            for y in range(12):
                d = math.hypot(x - 7.5, y - 6)
                if d <= 5.8:
                    s.set(x, y, ramp, 1 if y < 5 else 2)
        for x in range(3, 13):
            for y in (10, 11):
                if math.hypot(x - 7.5, y - 6) <= 6.4:
                    s.set(x, y, "snow", 4 - (x > 9))
        s.text(["..d..", ".5dc.", ".ddc.", "5ddcb", "ddccb", "..1.."], 5, 4, ["snow", accent]).set(7, 9, "wood", 2)
        for x, start in flakes:
            y = 1 + (start + i * 10 / count) % 9
            if math.hypot(x - 7.5, y - 6) < 5:
                s.set(x + (int(y) % 3 == 0), int(y), "snow", 5)
        for x, y in ((4, 3), (3, 4), (3, 5), (5, 2)):
            s.set(x, y, "snow", 5)
        s.text([".eddccb.", "eddddccb", "dccccbba"], 4, 12, ["snow", cap])
        out.append(s.outline("ink"))
    return out


def hourglass(ramp="sand", cap="gold", accent=None, count=12):
    """Sand runs down, then the glass is turned."""
    out = []
    wide = [3, 3, 3, 2, 1, 0, 0, 1, 2, 3, 3, 3]
    for i in range(count):
        s, t = Sprite(), i / (count - 1)
        for k, w in enumerate(wide):
            y = 2 + k
            for x in range(7 - w, 9 + w):
                left = x - (7 - w)
                s.set(x, y, "ink", 2 + (left == 0))
                upper = k < 6 and k >= 1 + t * 5
                lower = k >= 6 and k > 11 - t * 4.4 - (1.2 - abs(x - 7.5) * 0.4 if t > 0.1 else 0)
                if upper or lower:
                    s.set(x, y, ramp, 4 - (x > 8) - (x > 9))
            s.set(6 - w, y, GLASS, 5 if k < 8 else 3), s.set(9 + w, y, GLASS, 2)
        if t < 0.97:
            for y in range(7, 13):
                if (y + i) % 3:
                    s.set(7, y, ramp, 5)
        for y in (0, 1):
            s.text(["eddddcccbb" if y == 0 else "dccccbbbba"], 3, y, [ramp, cap]), s.text(["eddddcccbb" if y == 0 else "dccccbbbba"], 3, y + 14, [ramp, cap])
        out.append(s.outline("ink"))
    return out + [out[-1]] * 3


def heart(ramp="blood", cap="gold", accent=None, count=10):
    """Crystal heart with a double beat."""
    big = [".554..443.", "55554.4443", "5455444443", "5554444433", "4544444332", ".44443332.", "..444332..", "...4332...", "....32...."]
    small = ["..........", ".554.443..", ".55544443.", ".54444433.", ".44444332.", "..444332..", "...4432...", "....32....", ".........."]
    out = []
    for i in range(count):
        s = _sprite(big if i in (0, 1, 3, 4) else small, 3, 3, [ramp])
        if i in (0, 3):
            for p in ((5, 5), (4, 6), (5, 7)):
                s.set(*p, GLASS, 5)
        out.append(s.outline("ink" if cap == "ink" else None))
    return out


def tome(ramp="violet", cap="gold", accent="ice", count=8):
    """Closed book with a breathing rune."""
    accent = "gold" if accent == ramp else accent
    out = []
    for i in range(count):
        glow = round(1.5 - 1.5 * math.cos(2 * math.pi * i / count))
        s = _sprite([".444444443.", "44444444432", "44333333432", "44333333432", "44333333432", "44333333432", "44333333432", "44333333432", "44333333432", "44444444432", "4uuuuuuuuv2", ".1wwwwwwwv.", "..11111111."], 2, 1, [ramp, cap, accent, "paper"])
        s.px = {p: ("paper", {2: 3, 1: 2, 0: 4}.get(c[1], c[1]), 1) if c[0] == "paper" else c for p, c in s.px.items()}
        for x, y in ((2, 2), (12, 2), (2, 10), (12, 10), (3, 1), (11, 1)):
            s.set(x, y, cap, 4)
        s.text(["..A..", ".A.A.", "A.A.A", ".A.A.", "..A.."], 5, 4, [ramp, cap, accent])
        for p, c in list(s.px.items()):
            if c[0] == accent:
                s.set(*p, accent, 2 + glow)
        out.append(s.outline("ink"))
    return out


def gem(ramp="violet", cap="gold", accent=None, count=12):
    """Cut stone with a glint that travels over its facets."""
    rows = ["...55444...", "..5544433..", ".554444333.", "55443433322", "54433433222", ".443343322.", ".44334322..", "..443432...", "...4432....", "....33.....", "....3......"]
    out = []
    for i in range(count + 6):
        s = _sprite(rows, 2, 2, [ramp])
        for p, c in list(s.px.items()):
            if abs(p[0] + p[1] - i * 2) < 1.6 and i < count:
                s.set(*p, c[0], c[1] + 2)
        s.outline()
        if i in (3, 4, 5):
            for d in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                if i == 4 or d == (0, 0):
                    s.set(4 + d[0], 3 + d[1], "snow", 5)
        out.append(s)
    return out


def feather(ramp="autumn", cap="gold", accent=None, count=8):
    """A burning quill: light climbs along the vane."""
    rows = ["..........55", ".......55554", ".....55d5543", "....55d55443", "...55d554432", "...5d554433.", "..55d544433.", "..5d544433..", "..5d44433...", "..d44432....", ".d.332......", "d..........."]
    out = []
    for i in range(count):
        s = _sprite(rows, 2, 2, [ramp, cap])
        for p, c in list(s.px.items()):
            wave = (p[0] - p[1] + 14 - i * 28 / count) % 28
            s.set(*p, c[0], c[1] + (1 if wave < 4 else 0) - (1 if 10 < wave < 18 else 0))
        out.append(s.outline())
    return out


def scroll(ramp="paper", cap="coral", accent="wood", count=1):
    s = _sprite([".555544443.", "54444444432", "25555555542", ".5BBBBBB54.", ".555555554.", ".5BBBBBB54.", ".555555554.", ".5BBBB5554.", ".555555dc4.", ".55555eddb.", "54444444cb2", "25555544443", ".3333333332"], 2, 1, [ramp, cap, accent])
    return [s.outline("ink")]


def bell(ramp="gold", cap="wood", accent="ice", count=1):
    s = _sprite(["....cb....", "...dccb...", "...5443...", "..544433..", "..544433..", ".55444332.", ".5BBBBAA2.", ".54444332.", "5544443322", "5444433322", "3333222211", "...1dc0...", "....cb...."], 3, 1, [ramp, cap, accent])
    return [s.outline("ink")]


def crate(ramp="wood", cap="gold", accent="violet", count=4):
    """Loot crate, frame 0 shut to frame 3 open with light coming out. Meant for the look by=use."""
    lids = [(3, 0), (2, 1), (0, 3), (0, 5)]
    out = []
    for lid, light in lids[:count]:
        s = Sprite()
        if light:
            for y in range(8 - light - 1, 8):
                for x in range(3 + (8 - y) // 3, 13 - (8 - y) // 3):
                    s.set(x, y, accent, 5 if abs(x - 7.5) < 2 else 4 if (x + y) % 2 else 3)
        s.text(["d4444444443c", "d4433333332c", "d43333dc332c", "d43333cb322c", "d4333333322c", "d3222222222b"], 2, 8, [ramp, cap])
        top = ["d5555555554c", "d5444444443c", "dddddddccccc"]
        s.text(top, 2, lid + 2, [ramp, cap])
        out.append(s.outline("ink"))
    return out


def _dial_face(cap, face, level):
    s = Sprite()
    for x in range(16):
        for y in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            if d <= 7:
                s.set(x, y, cap if d > 5.3 else face, (3 - round((x + y - 15) / 7) + (1 if d > 6.3 and x + y < 13 else 0)) if d > 5.3 else level)
    return s


def compass(ramp="night", cap="gold", accent="blood", count=16):
    """One frame per direction for the look by=compass."""
    out = []
    for i in range(count):
        s, a = _dial_face(cap, ramp, 1), 2 * math.pi * i / count
        for k in (0, 1, 2, 3):
            s.set(round(7.5 + 4.6 * math.sin(k * math.pi / 2)), round(7.5 - 4.6 * math.cos(k * math.pi / 2)), "paper", 3)
        for r in range(-7, 9):
            q = r / 2
            x, y = 7.5 + q * math.sin(a), 7.5 - q * math.cos(a)
            s.set(round(x), round(y), accent if q > 0 else "paper", 4 if q > 2 else 3)
        s.set(7, 7, "paper", 5), s.set(8, 8, "paper", 3), s.set(7, 8, "paper", 4), s.set(8, 7, "paper", 4)
        out.append(s.outline("ink"))
    return out


def sundial(ramp="ice", cap="gold", accent="night", count=16):
    """One frame per part of the day for the look by=daytime: sun and moon walk round, the sky changes colour. Frame 0 is noon."""
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count
        day = math.cos(a)
        s = _dial_face(cap, ramp if day > -0.15 else accent, 3 if day > 0.35 else 2)
        for x in range(16):
            for y in range(9, 14):
                if math.hypot(x - 7.5, y - 7.5) <= 5.3:
                    s.set(x, y, "leaf", 3 if day > 0.2 else 1)
        if day <= -0.15:
            for x, y in ((5, 5), (9, 4), (7, 7), (11, 7)):
                s.set(x, y, "paper", 4)
        for turn, drawing, name in ((a, [".5.", "555", ".4."], "gold"), (a + math.pi, ["55.", "5..", "554"], "snow")):
            if math.cos(turn) > -0.35:
                x, y = 7.5 + 3.4 * math.sin(turn), 7.8 - 3.6 * math.cos(turn)
                s.text(drawing, round(x - 1.5), round(y - 1), [name])
        for x in range(16):                                            # the rim and the ground stay in front
            for y in range(16):
                d = math.hypot(x - 7.5, y - 7.5)
                if 5.3 < d <= 7:
                    s.set(x, y, cap, 3 - round((x + y - 15) / 7))
                elif d <= 5.3 and y > 9:
                    s.set(x, y, "leaf", (3 if day > 0.2 else 1) + (y == 10))
        out.append(s.outline("ink"))
    return out


def rune(ramp="violet", cap="gold", accent="star", count=1):
    """Skill icon: a framed tile with an icon of pack_art on it. accent is the icon name."""
    s = Sprite()
    for x in range(16):
        for y in range(16):
            edge = min(x, y, 15 - x, 15 - y)
            corner = min(x, 15 - x) + min(y, 15 - y)
            if corner < 2:
                continue
            if edge == 0 or corner == 2:
                s.set(x, y, "ink", 0)
            elif edge == 1:
                s.set(x, y, cap, 4 if x == 1 or y == 1 else 2)
            else:
                s.set(x, y, ramp, 2 if x + y < 13 else 1)
    mark = Sprite(11, 11).paste(icon(accent), 1, 1).outline("ink")
    return [s.paste(mark, 3, 3)]


def medal(ramp="gold", cap="gold", accent="skull", count=10):
    """A thick coin with an icon on it that turns around. accent is the icon name; the back carries a ring of dots."""
    out = []
    for i in range(count):
        c = math.cos(2 * math.pi * i / count)
        half, s = max(0.9, 6.6 * abs(c)), Sprite()
        thick = 1 if abs(c) < 0.95 else 0
        for shift in ((1, 0) if thick else (0,)):                      # the rim behind, then the face
            for y in range(16):
                for x in range(16):
                    dx, dy = (x - 7.5 + (0.5 if thick else 0) - shift) / half * 6.6, y - 7.5
                    d = math.hypot(dx, dy)
                    if d <= 6.7:
                        s.set(x, y, cap if shift or d > 5.3 else ramp, 1 if shift else (4 if d > 5.3 else 3) - (dx + dy > 4) + (dx + dy < -4))
        for (x, y), (name, level, _) in icon(accent).px.items():
            tx = math.floor(8 + (x - 4) * abs(c) - (0.5 if thick else 0))
            if c > 0.35:
                s.set(tx, y + 3, name, level)
            elif c < -0.35 and (x, y) in ((4, 1), (7, 4), (4, 7), (1, 4), (2, 2), (6, 2), (2, 6), (6, 6)):
                s.set(tx, y + 3, ramp, 1)
        out.append(s.outline("ink"))
    return out


def lamp(ramp="gold", cap="gold", accent="teal", count=12):
    """Oil lamp with coloured smoke that curls out of the spout."""
    body = ["......ed........", ".....eddc.......", "...5544433......", "5.45555444433.4.", "445444444443.4.4", ".444444444333..4", "..4444443332.44.", "...33333322.....", "....ddccc.......", "...eddccbbb....."]
    out = []
    for i in range(count):
        s, t = Sprite(), 2 * math.pi * i / count
        for k in range(8):
            y, wide = 7 - k, 1 + (k > 1) + (k > 4)
            x = 1 + k * 0.55 + (0.4 + k * 0.17) * math.sin(k * 0.9 - t)
            for dx in range(wide):
                s.set(round(x) + dx, y, accent, 5 - k * 0.35 - (dx == wide - 1) - ((k + i) % 5 == 0) * 0.8)
        s.text(body, 0, 6, [ramp, cap])
        out.append(s.outline("ink"))
    return out


def gears(ramp="brass", cap="steel", accent=None, count=8):
    """A cog wheel that turns around a hub of another metal."""
    out = []
    for i in range(count):
        s, turn = Sprite(), 2 * math.pi / 6 * i / count
        for x in range(16):
            for y in range(16):
                dx, dy = x - 7.5, y - 7.5
                d, a = math.hypot(dx, dy), math.atan2(dy, dx) + turn
                lit = -round((dx + dy) / 6)
                if d <= 4.8 or d <= 6.9 and math.cos(a * 6) > 0.25:
                    s.set(x, y, ramp, 3 + lit - (d > 5.4))
                if 2.6 < d <= 3.6:
                    s.set(x, y, ramp, 1)
                elif d <= 2.6:
                    s.set(x, y, cap, 3 + round(-(dx + dy) / 2.6))
                if d <= 0.9:
                    s.set(x, y, "ink", 0)
        out.append(s.outline("ink"))
    return out


def eyeball(ramp="violet", cap="blood", accent=None, count=16):
    """An eye that looks around and blinks."""
    path = [(0, 0)] * 5 + [(1.8, 0.3)] * 4 + [(-1.8, 0)] * 4 + [(0, 1.2)] * 3
    out = []
    for i in range(count):
        s, (px, py) = Sprite(), path[i * len(path) // count]
        for x in range(16):
            for y in range(16):
                dx, dy = x - 7.5, y - 7.5
                d, near = math.hypot(dx, dy), math.hypot(dx - px, dy - py)
                if d <= 6.4:
                    s.set(x, y, "bone", 4 - (dx + dy > 5) - (d > 5.4))
                    if near <= 3:
                        s.set(x, y, ramp, 4 - (near > 2.2) * 2 + (dy > 0))
                    if near <= 1.4:
                        s.set(x, y, "ink", 0)
        for x, y in ((2, 6), (3, 5), (12, 10), (11, 11), (3, 10), (12, 5)):
            if math.hypot(x - 7.5 - px, y - 7.5 - py) > 3.2:
                s.set(x, y, cap, 3)
        s.set(round(6 + px), round(6 + py), "snow", 5)
        if i == count - 1:
            for x in range(16):
                for y in range(16):
                    if math.hypot(x - 7.5, y - 7.5) <= 6.4:
                        s.set(x, y, cap, 1 if y != 8 else 0)
        out.append(s.outline("ink"))
    return out


def register(name: str, make, ticks: int = 3) -> None:
    """An item drawing of your own. make(ramp, cap, accent) returns a list of 16x16 Sprites."""
    _free("drawing", name, {**DRAWINGS, **DIALS})
    DRAWINGS[name], TICKS[name] = make, ticks


def add_drawing(name: str, spec: dict, base=None) -> None:
    """From a description: {"frames": [rows or PNG, ...], "ramps": [...], "ticks": 3}, or one still picture with rows / png.
    ramps may name ramp, cap and accent, which the item then sets through its colours."""
    extra = set(spec) - {"frames", "rows", "png", "ramps", "ticks", "outline"}
    if extra:
        raise ValueError(f"drawing {name!r}: unknown {sorted(extra)}; use frames, rows, png, ramps, ticks, outline")
    frames = spec.get("frames") or [{k: spec[k] for k in ("rows", "png") if k in spec}]

    def make(ramp="gold", cap="gold", accent="teal"):
        out = []
        for f in frames:
            one = f if isinstance(f, dict) else {"rows": f} if isinstance(f, (list, tuple)) else {"png": f}
            s = drawing({"ramps": spec.get("ramps", ["ramp", "cap", "accent"]), "outline": spec.get("outline", False), **one}, None, {"ramp": ramp, "cap": cap, "accent": accent}, base)
            side = max(16, s.w, s.h)
            out.append(Sprite(side, side).paste(s, (side - s.w) // 2, (side - s.h) // 2))
        return out
    make()
    register(name, make, spec.get("ticks", 3))


DRAWINGS = {"flask": flask, "orb": orb, "flame_jar": flame_jar, "firefly_jar": firefly_jar, "globe": globe, "hourglass": hourglass, "heart": heart, "tome": tome, "gem": gem, "feather": feather, "scroll": scroll, "bell": bell, "crate": crate, "rune": rune, "medal": medal, "lamp": lamp, "gears": gears, "eyeball": eyeball}
DIALS = {"compass": compass, "sundial": sundial}
TICKS = {"flask": 3, "orb": 2, "flame_jar": 3, "firefly_jar": 3, "globe": 3, "hourglass": 4, "heart": 3, "tome": 4, "gem": 2, "feather": 3, "medal": 2, "lamp": 3, "gears": 2, "eyeball": 4}


def draw(name, **colours):
    """frames = draw("flask", ramp="teal", cap="gold")"""
    table = {**DRAWINGS, **DIALS}
    if name not in table:
        raise ValueError(f"unknown drawing {name!r}; use one of {', '.join(table)}")
    try:
        return table[name](**colours)
    except TypeError:
        raise ValueError(f"drawing {name!r}: colours are ramp, cap and accent, got {', '.join(colours)}") from None


def sheet(scale=4) -> Image.Image:
    looks = [{}, dict(ramp="petal", cap="leaf"), dict(ramp="teal", cap="sand"), dict(ramp="autumn", cap="gold"), dict(ramp="ice", cap="silver")]
    names = [*DRAWINGS, *DIALS]
    out = Image.new("RGBA", (18 * 12 + 2, 18 * len(names) + 2), (92, 92, 100, 255))
    for j, name in enumerate(names):
        frames = draw(name)
        for i in range(8):
            out.alpha_composite(frames[i * len(frames) // 8].image(), (2 + 18 * i, 2 + 18 * j))
        for i, look in enumerate(looks[1:]):
            f = draw(name, **look)
            out.alpha_composite(f[len(f) // 3].image(), (2 + 18 * (8 + i), 2 + 18 * j))
    return out.resize((out.width * scale, out.height * scale), Image.NEAREST)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Drawings: " + ", ".join([*DRAWINGS, *DIALS]) + ".")
    p.add_argument("command", choices=("sheet",)), p.add_argument("out")
    a = p.parse_args(argv)
    sheet().save(a.out)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

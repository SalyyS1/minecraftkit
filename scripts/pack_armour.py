#!/usr/bin/env python3
"""Draw worn armour: 64x32 body textures, wings for the wings layer, 3D helmets and inventory icons. Used by pack_kit.py.

    python pack_armour.py sheet out.png            # every style, helmet and wing shape, enlarged

What a plain 1.21.11 client can draw on a player without shaders:
  humanoid, humanoid_leggings   flat textures on slightly inflated body boxes
  wings                         a real 10x20x2 box per side on the back that swings with the body (also as cape or fins)
  item model on the head        any 3D shape, follows the head exactly
"""
from __future__ import annotations

import argparse
import math

import numpy as np
from PIL import Image

from pack_art import Model, Sprite, _free, drawing, icon as sign, material, ramp
from pack_weapons import badge

STYLES = ("plate", "scale", "leaf", "cloth")


def _surface(style, x, y, base):
    """Level of one cell. Patterns stay quiet: only rims and joints are drawn."""
    if style == "scale":
        col = (x + 2 * (y // 3 % 2)) % 4
        return base + (1 if y % 3 == 0 and col in (1, 2) else -1 if y % 3 == 2 and col == 3 else 0)
    if style == "leaf":
        col = (x + 2 * (y // 4 % 2)) % 4
        return base + (1 if (y % 4, col) in ((0, 1), (1, 1), (0, 0)) else -1 if (y % 4, col) in ((3, 0), (3, 2), (2, 3), (3, 3)) else 0)
    if style == "cloth":
        return base + (1 if x % 4 == 1 else -1 if x % 4 == 3 and y > 2 else 0)
    return base + (1 if y % 6 == 0 else -1 if y % 6 == 5 else 0)


def _walk(s, u, v, w, h, d, cell):
    """Paint the four sides of a box whose net starts at (u, v). cell(face, x, y, around) returns (ramp, level) or None.
    around runs once around the body, so a pattern that uses it has no seams."""
    around = 0
    for face, width in (("right", d), ("front", w), ("left", d), ("back", w)):
        for x in range(width):
            for y in range(h):
                got = cell(face, x, y, around + x)
                if got:
                    s.set(u + around + x, v + d + y, *got)
        around += width


def _cap(s, u, v, w, d, name, level, bottom=False):
    for x in range(w):
        for y in range(d):
            s.set(u + d + (w if bottom else 0) + x, v + y, name, level - (x == w - 1) + (x == 0 and not bottom))


def _humanoid(style, main, trim, gem, helmet):
    s, base = Sprite(64, 32), 3
    if helmet:
        def head(face, x, y, a):
            if face == "front" and (y > 6 or 2 <= y and 1 <= x <= 6 and not (y in (2, 3) and x in (3, 4))):
                return None
            if y > (5 if face != "back" else 6):
                return None
            if y == 1:
                return trim, 4 if a % 3 else 5
            if y == (6 if face in ("front", "back") else 5):
                return trim, 2
            return main, _surface(style, a, y, base) + (y == 0)
        _walk(s, 0, 0, 8, 8, 8, head)
        _cap(s, 0, 0, 8, 8, main, base + 1)
        for y in range(8):
            s.set(11, y, trim, 4), s.set(12, y, trim, 3)
        s.set(11, 9, gem, 5), s.set(12, 9, gem, 4), s.set(11, 10, gem, 4), s.set(12, 10, gem, 3)

    def chest(face, x, y, a):
        side = face in ("right", "left")
        if y in (8, 9):                                               # belt with a buckle
            if face == "front" and x in (3, 4):
                return gem, 5 - (y == 9) - (x == 4)
            return ("wood", 2 if y == 8 else 1) if not (a % 6 == 0) else (trim, 3)
        if y > 9:                                                     # split skirt
            if face in ("front", "back") and x in (3, 4) and y == 11:
                return None
            return (trim, 3) if y == 11 else (main, base - 1 + (a % 4 == 0))
        if face == "front":
            v = abs(x - 3.5) - 0.5                                    # 0 at the middle, 3 at the edge
            if y == 0 and v < 2:
                return None
            if y == (0 if v >= 2 else 1 if v == 1 else 2 if v == 0 else 1):
                return trim, 4 if x < 4 else 3                        # V-shaped collar
            if y == 7 or v == 3 and y < 7:
                return main, base - 1
            if v == 0 and y in (3, 4):
                return gem, 5 - (x == 4) - (y == 4)
            if y == 5 and v <= 2:
                return trim, 3 + (x < 4) - (v == 2)
            return main, _surface(style, a, y, base) + (x in (1, 2)) - (x in (5, 6) and y > 4)
        if face == "back" and x in (3, 4) and 1 <= y < 8:
            return trim, 3 - (x == 4) - (y > 5)
        return main, _surface(style, a, y, base) - (2 if side and y < 3 else 1 if side else 0) - (y == 7)

    _walk(s, 16, 16, 8, 12, 4, chest)
    _cap(s, 16, 16, 8, 4, main, base + 1)

    def arm(face, x, y, a):
        if y > 9:
            return None
        if y <= 3:                                                    # shoulder plate, two layers
            if y == 3:
                return trim, 4 - (face in ("left", "back")) - (x == 3)
            return main, base + 1 - (y == 2) + (x == 0 and y == 0) - (face == "back")
        if y == 4:
            return main, base - 2
        if y in (5, 6):
            return ("wood", 1 + (x == 0)) if y == 6 else (main, base - 1)
        if y == 7:
            return trim, 4 - (x == 3)
        return main, _surface(style, a, y, base) - (y == 9) - (x == 3)

    _walk(s, 40, 16, 4, 12, 4, arm)
    _cap(s, 40, 16, 4, 4, main, base + 1)

    def boot(face, x, y, a):
        if y < 7:
            return None
        if y == 7:
            return trim, 4 - (x == 3)
        if y == 11:
            return "wood", 0
        return main, (_surface(style, a, y, base) + (face == "front" and x == 1) - (y == 10) - (face in ("left", "back"))) if not (face == "front" and y == 9) else base + 1

    _walk(s, 0, 16, 4, 12, 4, boot)
    _cap(s, 0, 16, 4, 4, "wood", 0, True)
    return s


def humanoid(style="plate", main="silver", trim="gold", gem="coral", helmet=True) -> Image.Image:
    """Helmet, chestplate and boots. helmet=False leaves the head free for a 3D helmet."""
    if style not in STYLES:
        raise ValueError(f"unknown armour style {style!r}; use one of {', '.join(STYLES)}")
    return _humanoid(style, main, trim, gem, helmet).image()


def _leggings(style, main, trim, gem):
    s, base = Sprite(64, 32), 3

    def leg(face, x, y, a):
        if y > 9:
            return None
        if face == "front" and y in (4, 5, 6):                        # knee plate
            return (trim, 5 - (x > 1) - (y == 6) * 2) if y > 4 or x in (1, 2) else (main, base)
        if face in ("right", "left") and x in (1, 2):
            return trim, 3 - (x == 2) - (y > 6)
        return main, _surface(style, a, y, base) - (y > 6) - (face == "back")

    _walk(s, 0, 16, 4, 12, 4, leg)
    _walk(s, 16, 16, 8, 12, 4, lambda f, x, y, a: None if y < 7 else ("wood", 2 - (y == 8)) if y < 9 else (main, _surface(style, a, y, base) - 1))
    return s


def leggings(style="plate", main="silver", trim="gold", gem="coral") -> Image.Image:
    return _leggings(style, main, trim, gem).image()


def _sweep(cells, name, offset, period=40):
    """A light line that runs from the head to the feet and then rests. cells: {(x, y): height below the top of the head}."""
    out = []
    for i in range(period):
        f = Image.new("RGBA", (64, 32))
        for (x, y), down in cells.items():
            d = i - down - offset
            if 0 <= d <= 4:
                f.putpixel((x, y), (*ramp(name)[(5, 5, 4, 3, 3)[d]], 255 if d < 2 or (x + y) % 2 == 0 else 0))
        out.append(f)
    return out


def _heights(sprite, boxes):
    cells = {}
    for (x, y) in sprite.px:
        for u, v, w, h, top in boxes:
            if u <= x < u + w and v <= y < v + h:
                cells[x, y] = top + y - v
    return cells


def humanoid_glow(name="snow", style="plate"):
    """40 frames for an animated trim sprite: chest and arms first, then the boots."""
    s = _humanoid(style, "silver", "gold", "coral", False)
    return _sweep(_heights(s, [(16, 20, 24, 12, 0), (40, 20, 16, 12, 0), (0, 20, 16, 12, 12)]), name, 0)


def leggings_glow(name="snow", style="plate"):
    return _sweep(_heights(_leggings(style, "silver", "gold", "coral"), [(0, 20, 16, 12, 12), (16, 20, 24, 12, 0)]), name, 0)


# ---- wings: drawn as one 10x20 half, column 0 at the shoulder, column 9 at the spine -------------------------
WINGS = {
    "petal": (["..344555..", ".34455554.", "3445545554", "3455455553", "3454555543", "2455455443", "2444554432", ".344444332", ".233443321", "..2333221.", "..aa2221..", ".dcbaa1...", "3444dca1..", "34555443..", "24555443..", "2345544...", ".234443...", "..23332...", "...222....", ".........."], "leaf"),
    "fin": (["..dddd4433", ".d3443d432", "d344d344d3", "d34d3444d3", "d3d3444d43", ".d34444d42", ".d3444d443", "d3444d4432", "d344d44432", "d34d44443.", ".dd444433.", ".d34444d3.", "d34444d3..", "d3444d43..", "d344d43...", "d34d43....", ".dd33.....", ".d33......", "..d.......", ".........."], "sand"),
    "leaf": (["...3445544", ".3344cd544", "3344c4d443", "344c44d433", ".34c44d432", "3344cd4433", "34444d4443", "344ccdcc43", ".3c44d44c2", "33444d4443", "34444d4443", "3444cdc432", ".34c4d4c2.", "334c4d443.", "34444d43..", ".3344d43..", "..344d3...", "...33d....", ".....c....", ".........."], "gold"),
    "crystal": (["......4554", "..4..45543", ".454.45432", "45543455.3", "4543245432", "45432.5432", ".5432.4432", ".5432.543.", ".4432.543.", "..432.543.", "..43..432.", "..43..43..", "...3..43..", "...3..43..", "......43..", "......3...", "......3...", "..........", "..........", ".........."], "snow"),
    "feather": (["..34455544", ".345555443", "3455544433", "3454443332", "2343454332", "3445444332", "3444343322", "2334433221", "3444433322", "3344332221", ".233433221", ".344332221", ".334322211", "..34332211", "..3433221.", "...343221.", "...33221..", "....3221..", "....322...", ".....2...."], "gold"),
    "drape": (["dddddddddd", "4544434443", "4543434433", "4543434433", "4543434433", "4543434433", "4543434433", "4543434433", "4543434433", "4543434433", "3543434432", "3543433432", "3543433432", "3433433432", "3433433322", "3433433322", "cdcdcdcdcd", "3332332222", "dcdcdcdcdc", ".........."], "gold"),
}


# The two halves hang from the shoulders and are turned by 15 degrees, so they cross at the spine: a drawing made for one
# half shows only in part, and a centred emblem falls apart. Capes are therefore drawn the way one sees them from behind and
# projected onto the turned halves, at four texels per pixel. Both halves share one texture, so a cape is always symmetric.
CAPE_W, CAPE_H, FINE = 24, 24, 4                                       # x -12..12 from the spine, y -2..22 below the shoulders


def _cape_body(x, y, top=5.6, foot=8.4, length=19.5):
    """Half-width test for a hanging cloth. x from the spine, y below the shoulders."""
    return -1.6 <= y <= length and abs(x) <= top + (foot - top) * max(0, y) / length


def _cloth(s, inside, main, base=3, folds=True):
    for px in range(CAPE_W):
        for py in range(CAPE_H):
            x, y = px - 11.5, py - 1.5
            if inside(x, y):
                fold = math.sin(abs(x) * 1.75 + 0.4) * (0.35 + y / 22) if folds else 0
                s.set(px, py, main, base + (fold > 0.55) - (fold < -0.5) - (y > 16) * 0.6)


def _hem(s, inside, trim, rows=1, level=3):
    """Colour the rim of the cloth: sides one pixel, lower edge `rows` pixels."""
    for (px, py) in list(s.px):
        x, y = px - 11.5, py - 1.5
        if not inside(x + (1 if x > 0 else -1), y) or not inside(x, y + rows):
            s.set(px, py, trim, level + (x < 0) * 0.6)


def _cape(main, trim, gem, emblem):
    s = Sprite(CAPE_W, CAPE_H)
    _cloth(s, _cape_body, main), _hem(s, _cape_body, trim, 2)
    for px in range(6, 18):
        s.set(px, 0, trim, 4).set(px, 1, trim, 3)
    s.rect(6, 0, 2, 2, gem, 4).rect(16, 0, 2, 2, gem, 4)
    return s, 11


def _tattered(main, trim, gem, emblem):
    s = Sprite(CAPE_W, CAPE_H)
    ends = (18.5, 15, 17.4, 12.5, 16.6, 19, 14, 17, 11)
    inside = lambda x, y: _cape_body(x, y, 5.6, 9) and y <= ends[min(8, int(abs(x)))]
    _cloth(s, inside, main, 2.6)
    for (px, py) in list(s.px):
        x, y = px - 11.5, py - 1.5
        if not inside(x, y + 1):
            s.set(px, py, main, 0)
        elif not inside(x, y + 2.6):
            s.set(px, py, trim, 1)
    for hx, hy in ((3, 13), (5, 9), (1, 15)):                          # moth holes
        for k in (-1, 1):
            for dx, dy in ((0, 0), (1, 0), (0, 1)):
                s.clear(round(11.5 + k * (hx + dx)), hy + dy + 2)
    for px in range(6, 18):
        s.set(px, 0, trim, 2).set(px, 1, trim, 1)
    return s, 9


def _royal(main, trim, gem, emblem):
    s = Sprite(CAPE_W, CAPE_H)
    _cloth(s, _cape_body, main), _hem(s, _cape_body, trim, 1)
    for (px, py) in list(s.px):                                        # white fur with black tails at the collar and the hem
        y = py - 1.5
        if y < 2.6 or y > 16.4:
            s.set(px, py, "snow", 4 - (px + py) % 3 * 0.5)
            if (min(px, 23 - px) + (py > 10)) % 4 == 1 and py in (2, 19):
                s.set(px, py, "ink", 1)
    s.rect(10, 0, 4, 2, gem, 4)
    return s, 11


def _bat(main, trim, gem, emblem):
    """Folded leathery wings: an arm along the shoulder, three fingers hanging from the wrist, membrane between them.
    At rest the wings are only 11 px wide at the top and 20 px at the bottom, so spread wings cannot be drawn."""
    s = Sprite(CAPE_W, CAPE_H)
    wrist, tips = (5.2, -0.8), ((9.2, 13.5), (6.4, 19.2), (2.6, 17.0), (0.4, 9.5))
    spokes = [(*t, math.atan2(t[1] - wrist[1], t[0] - wrist[0]), math.hypot(t[0] - wrist[0], t[1] - wrist[1])) for t in tips]
    for px in range(12, 24):
        for py in range(CAPE_H):
            x, y = px - 11.5, py - 1.5
            angle, far = math.atan2(y - wrist[1], x - wrist[0]), math.hypot(x - wrist[0], y - wrist[1])
            for (*_, a0, r0), (*_, a1, r1) in zip(spokes, spokes[1:]):
                if a0 <= angle <= a1:
                    k = (angle - a0) / (a1 - a0)
                    edge = (r0 * (1 - k) + r1 * k) * (1 - 0.2 * math.sin(k * math.pi))
                    if far <= edge:
                        s.set(px, py, main, 0 if far > edge - 1 else 2.6 - 1.7 * k)
    for tx, ty in [*tips[:3], (0.5, 0.6)]:
        for k in range(30):
            q = k / 29
            s.set(round(11.5 + wrist[0] + (tx - wrist[0]) * q + 0.7 * math.sin(q * math.pi)), round(1.5 + wrist[1] + (ty - wrist[1]) * q), trim, 4.4 - q * 1.6)
    s.set(17, 0, trim, 5).set(17, 1, gem, 4)
    for (px, py), c in list(s.px.items()):
        s.px[23 - px, py] = c
    return s, None


CAPES = {"cape": _cape, "tattered": _tattered, "royal": _royal, "bat": _bat}
_EMBLEM_ROOM = {"cape", "tattered", "royal"}


def _project(back: Sprite) -> Image.Image:
    """Put a drawing seen from behind onto the wings texture (four texels per pixel)."""
    f, turn = FINE, math.radians(15)
    c, q = math.cos(turn), math.sin(turn)
    out = Image.new("RGBA", (64 * f, 32 * f))
    sheet, inner = back.image(), Sprite(back.w, back.h)
    inner.px = {p: (n, max(0, lev - 2), 1) for p, (n, lev, _) in back.px.items()}
    lining = inner.image()
    for i in range(10 * f):
        for j in range(20 * f):
            x, y = 1 - (i + 0.5) / f * 1.2, -1 + (j + 0.5) / f * 1.1          # the box is one pixel fatter on every side
            y = y * c - 3 * q
            wx, wy = 5 + x * c + y * q, -x * q + y * c
            px, py = math.floor(wx + 12), math.floor(wy + 2)
            if wx < -0.6 or not (0 <= px < back.w and 0 <= py < back.h):       # behind the other half
                px = 23 - px
                if not (0 <= px < back.w and 0 <= py < back.h):
                    continue
            colour = sheet.getpixel((px, py))
            if colour[3]:
                out.putpixel((36 * f + i, 2 * f + j), colour)
                out.putpixel((34 * f - 1 - i, 2 * f + j), lining.getpixel((px, py)))
    for j in range(20 * f):                                                    # the narrow sides take the colour of their edge
        for i in range(2 * f):
            for source, target in ((36 * f, 34 * f), (46 * f - 1, 22 * f)):
                colour = out.getpixel((source, 2 * f + j))
                if colour[3]:
                    out.putpixel((target + i, 2 * f + j), colour)
    return out


def add_wings(name: str, spec: dict, base=None) -> None:
    """A back piece of your own, drawn as seen from behind: 24 px wide with the spine in the middle, or only the right half
    with 12 px; up to 24 rows, the shoulders are on row 2. ramps may name main, trim and gem. emblem_row: where an emblem is centred."""
    _free("wings", name, {**WINGS, **CAPES})
    extra = set(spec) - {"rows", "ramps", "png", "emblem_row"}
    if extra:
        raise ValueError(f"wings {name!r}: unknown {sorted(extra)}; use rows, ramps, png, emblem_row")
    row = spec.get("emblem_row")

    def make(main, trim, gem, emblem):
        s = drawing({k: v for k, v in spec.items() if k != "emblem_row"}, ["main", "trim", "gem"], {"main": main, "trim": trim, "gem": gem}, base)
        if s.w not in (12, 24) or s.h > 24:
            raise ValueError(f"wings {name!r}: the drawing is {s.w}x{s.h}; it must be 24 wide, or 12 for the right half, and at most 24 high")
        full = Sprite(CAPE_W, CAPE_H).paste(s, 12 if s.w == 12 else 0, 0)
        for (x, y), cell in list(full.px.items()):
            if x >= 12:
                full.px[23 - x, y] = cell
        return full, row
    make("silver", "gold", "coral", None)
    CAPES[name] = make
    (_EMBLEM_ROOM.add if row is not None else _EMBLEM_ROOM.discard)(name)


def cape_back(kind, main="silver", trim="gold", gem="coral", emblem=None) -> Sprite:
    """The cape as one sees it from behind, before it is projected."""
    if emblem and kind not in _EMBLEM_ROOM:
        raise ValueError(f"wings {kind!r} have no room for an emblem; use one of {', '.join(sorted(_EMBLEM_ROOM))}")
    s, row = CAPES[kind](main, trim, gem, emblem)
    if emblem:
        mark = badge(emblem)
        mark = Sprite(mark.w + 2, mark.h + 2).paste(mark, 1, 1).outline("ink")
        half = {}
        for (x, y), cell in mark.px.items():                          # both halves share one texture: keep the left half and mirror it
            if x <= (mark.w - 1) / 2:
                half[x, y] = half[mark.w - 1 - x, y] = cell
        mark.px = half
        wide = Sprite(mark.w + 1, mark.h)                             # an even width sits exactly on the spine
        for (x, y), cell in mark.px.items():
            wide.px[x if x < mark.w / 2 else x + 1, y] = cell
            if x == (mark.w - 1) // 2:
                wide.px[x + 1, y] = cell
        s.paste(wide, 12 - wide.w // 2, row - wide.h // 2)
    return s


def wings(kind="feather", main="silver", trim="gold", gem="coral", emblem=None) -> Image.Image:
    """Texture for equipment layer type "wings". Holes in the drawing are holes in the wing."""
    if kind in CAPES:
        return _project(cape_back(kind, main, trim, gem, emblem))
    if kind not in WINGS:
        raise ValueError(f"unknown wings {kind!r}; use one of {', '.join([*WINGS, *CAPES])}")
    if emblem:
        raise ValueError(f"wings {kind!r} have no room for an emblem; use one of {', '.join(sorted(_EMBLEM_ROOM))}")
    rows, _ = WINGS[kind]
    half = Sprite(10, 20).text([r.ljust(10, ".") for r in rows], 0, 0, [main, trim, gem])
    out = Sprite(64, 32).paste(half, 36, 2)
    for (x, y), (r, lev, _) in half.px.items():
        out.set(24 + 9 - x, 2 + y, r, lev - 1)                        # inner side, mirrored and darker
        if x == 0:
            out.set(34, 2 + y, r, lev - 1), out.set(35, 2 + y, r, lev - 1)
        if x == 9:
            out.set(22, 2 + y, r, lev - 2), out.set(23, 2 + y, r, lev - 2)
        if y == 0:
            out.set(24 + 9 - x, 0, r, lev), out.set(24 + 9 - x, 1, r, lev)
    return out.image()


def wings_glow(kind="feather", name="snow"):
    """The same light line for the wings. Needed whenever a winged chestplate has a trim: the game draws the trim there as well."""
    im = wings(kind).resize((64, 32), Image.NEAREST)
    cells = {(x, y): y for x in range(64) for y in range(32) if im.getpixel((x, y))[3]}
    return _sweep(cells, name, 4)


# ---- 3D helmets ----------------------------------------------------------------------------------------------
# In the "head" pose with scale 1.6 one model unit is one skin pixel and the head fills 4..12 on every axis.
# The face looks towards -z. Ornaments are small drawings that Model.extrude turns into cuboids.
def _shell(m, main, trim, gem, style="plate", face="open"):
    tone = lambda level: material(main, level, lambda x, y, f: _surface(style, x, y, 0) if f != "up" else 0)
    m.box([3.2, 8.8, 3.2], (9.6, 4, 9.6), tone(3), skip=("down",))
    m.box([4.4, 12.8, 4.4], (7.2, 0.9, 7.2), material(main, 3), skip=("down",))
    m.box([3.2, 4.4, 5.6], (0.9, 4.6, 7.2), tone(2)).box([11.9, 4.4, 5.6], (0.9, 4.6, 7.2), tone(2))
    m.box([3.2, 4.0, 11.9], (9.6, 5, 0.9), tone(2))
    m.box([2.9, 8.2, 2.9], (10.2, 1.2, 10.2), material(trim, 3, bevel=False), skip=("up", "down"))
    if face == "guard":
        m.box([3.1, 4.8, 3.1], (1.6, 3.6, 2.6), material(trim, 3)).box([11.3, 4.8, 3.1], (1.6, 3.6, 2.6), material(trim, 3))
    m.box([7, 7.9, 2.4], (2, 2, 0.8), material(gem, 4), glow=8)


HORN = ["......44.", ".......44", ".......43", "......443", "......432", ".....4432", "...44432.", "4444432..", "443322...", "3221....."]
ANTLER = ["....4.....", "4...4....4", "43..43..43", ".4..43..4.", ".43.43.43.", "..4343.4..", "..44344...", "...4443...", "....43....", "...443....", "..443.....", "443......."]
FEATHERS = ["........55", "......5554", "...5555444", ".555444443", "5544444332", "444443332.", "..4433322.", "44433322..", "..43322...", "4433221...", "..3221....", "..322....."]
FIN = ["....d....", "...d4d...", "..d434d..", ".d4343d..", "d43434d..", "d3434d...", "d434d....", ".d3d.....", "..d......"]
CRESCENT = ["d...........d", "dd.........dd", "cdd.......ddc", "cddd.....dddc", ".cddd...dddc.", ".ccdddddddcc.", "..ccdddddcc..", "...cccccccc.."]
SPIKE = [".5.", ".5.", "554", "543", "543", "543", "432"]
BLOSSOM5 = ["..5..", "55455", ".4c4.", ".545.", "5...5"]
LEAF5 = [".dd..", "dddc.", ".dccb", "..cb."]


def _mirrored(rows):
    return [r[::-1] for r in rows]


def _pair(m, rows, ramps, right, plane="xy", tilt=0, glow=0, depth=1.0):
    """The same ornament on both sides of the head."""
    w = len(rows[0])
    a, b = Sprite(w, len(rows)).text(rows, 0, 0, ramps, depth), Sprite(w, len(rows)).text(_mirrored(rows), 0, 0, ramps, depth)
    x, y, z = right
    if plane == "xy":
        turn = (lambda k: {"origin": [8, y, z], "axis": "y", "angle": k * tilt}) if tilt else (lambda k: None)
        m.extrude(a, (x, y, z), rotation=turn(1), glow=glow).extrude(b, (16 - x - w, y, z), rotation=turn(-1), glow=glow)
    else:
        turn = (lambda k: {"origin": [x if k > 0 else 16 - x, y, z], "axis": "y", "angle": k * tilt}) if tilt else (lambda k: None)
        m.extrude(a, (x, y, z), "zy", rotation=turn(1), glow=glow).extrude(a, (16 - x, y, z), "zy", rotation=turn(-1), glow=glow)


def _horned(m, main, trim, gem):
    _shell(m, main, trim, gem, "plate", "guard")
    _pair(m, HORN, ["paper" if main != "paper" else "ink"], (12.4, 9, 7.6), depth=2)
    m.box([7.3, 13.2, 3.4], (1.4, 1.4, 9), material(trim, 4))


def _winged(m, main, trim, gem):
    _shell(m, main, trim, gem, "plate", "guard")
    _pair(m, FEATHERS, ["snow"], (13.2, 8, 6.5), "zy", 24)
    m.box([7.3, 13.2, 3.4], (1.4, 1.2, 8), material(trim, 4))


def _antlers(m, main, trim, gem):
    _shell(m, main, trim, gem, "leaf")
    _pair(m, ANTLER, ["wood"], (10, 12.4, 7.4), depth=1.4, tilt=14)
    leaf = Sprite(5, 4).text(LEAF5, 0, 0, [gem, trim])
    for x, y, z in ((2.2, 9, 2.6), (9.2, 9.2, 2.6)):
        m.extrude(leaf, (x, y, z))


def _finned(m, main, trim, gem):
    _shell(m, main, trim, gem, "scale")
    _pair(m, FIN, [main, trim], (13, 5.4, 6), "zy", 32)
    crest = Sprite(12, 7).text(["....dd......", "..dd44dd....", ".d434343dd..", "d43434343ddd", "4343434343dc", "343434343433", "333333333333"], 0, 0, [main, trim])
    m.extrude(crest, (8, 12.6, 3), "zy")


def _kabuto(m, main, trim, gem):
    _shell(m, main, trim, gem, "plate")
    m.extrude(Sprite(13, 8).text(CRESCENT, 0, 0, [trim, trim], 1), (1.5, 9.8, 2.4))
    for k, x in ((1, 11.8), (-1, 0.6)):                               # neck guard, three flared plates
        m.box([x, 4.2, 5], (3.6, 1, 8.4), material(main, 3), {"origin": [12.6 if k > 0 else 3.4, 5, 9], "axis": "z", "angle": -28 * k})
        m.box([x, 6.6, 5], (3.2, 1, 8), material(trim, 3), {"origin": [12.6 if k > 0 else 3.4, 7, 9], "axis": "z", "angle": -28 * k})
    m.box([3, 4.2, 12], (10, 1, 3.4), material(main, 3), {"origin": [8, 5, 12.4], "axis": "x", "angle": 28})


def _crown(m, main, trim, gem):
    band = material(trim, 3)
    m.box([3.1, 9.6, 3.1], (9.8, 2, 0.9), band).box([3.1, 9.6, 12], (9.8, 2, 0.9), band).box([3.1, 9.6, 4], (0.9, 2, 8), band).box([12, 9.6, 4], (0.9, 2, 8), band)
    spike = Sprite(3, 7).text(SPIKE, 0, 0, [main])
    low = Sprite(3, 5).text(SPIKE[2:], 0, 0, [main])
    m.extrude(spike, (6.5, 11.2, 3.4), glow=9)
    for z in (3.4, 12.6):
        m.extrude(low, (3.1, 11.2, z), glow=5).extrude(low, (9.9, 11.2, z), glow=5)
    m.extrude(low, (6.5, 11.2, 12.6), glow=5)
    for x in (3.4, 12.6):
        m.extrude(low, (x, 11.2, 6.5), "zy", glow=5)
    m.box([7, 9.5, 2.5], (2, 2, 0.8), material(gem, 4), glow=12)


def _star(m, main, trim, gem):
    _shell(m, main, trim, gem, "cloth")
    ray = Sprite(13, 13).text(["......5......", "......5......", ".....545.....", "..5..545..5..", "...5.444.5...", "....54445....", "5554445444555", "....54445....", "...5.444.5...", "..5..545..5..", ".....545.....", "......5......", "......5......"], 0, 0, [gem])
    m.extrude(ray, (1.5, 9.5, 13.6), glow=12)                         # star halo behind the head
    _pair(m, SPIKE, [main], (10.6, 12.6, 5), glow=6)


def _wreath(m, main, trim, gem):
    vine = material(trim, 2, lambda x, y, f: 1 if (x + y) % 3 == 0 else 0, False)
    m.box([3.3, 10, 3.3], (9.4, 1.4, 1), vine).box([3.3, 10, 11.7], (9.4, 1.4, 1), vine).box([3.3, 10, 4.3], (1, 1.4, 7.4), vine).box([11.7, 10, 4.3], (1, 1.4, 7.4), vine)
    flower, leaf = Sprite(5, 5).text(BLOSSOM5, 0, 0, [main, gem]), Sprite(5, 4).text(LEAF5, 0, 0, [trim, trim])
    for x, y in ((1.4, 8.6), (5.5, 9.6), (9.6, 8.6)):
        m.extrude(flower, (x, y, 2.9)).extrude(flower, (x, y, 13.1))
    for z in (4, 8):
        m.extrude(flower, (2.9, 9, z), "zy").extrude(flower, (13.1, 9, z - 0.6), "zy")
    for x, a in ((3.8, 18), (8.2, -18)):
        m.extrude(leaf, (x, 11, 3.3), rotation={"origin": [8, 11, 3.3], "axis": "z", "angle": a})
        m.extrude(leaf, (x, 11, 12.7), rotation={"origin": [8, 11, 12.7], "axis": "z", "angle": a})


def _wizard(m, main, trim, gem):
    cloth = material(main, 3, lambda x, y, f: 1 if x % 4 == 1 else 0)
    m.box([0.6, 10, 0.6], (14.8, 0.9, 14.8), material(main, 2)).box([3.2, 10.9, 3.2], (9.6, 3.2, 9.6), cloth, skip=("down",))
    m.box([3, 10.9, 3], (10, 1.3, 10), material(trim, 3, bevel=False), skip=("up", "down"))
    m.box([4.6, 14.1, 4.8], (6.8, 3, 6.8), cloth, skip=("down",)).box([5.8, 17.1, 6.6], (4.4, 2.6, 4.4), cloth, skip=("down",))
    m.box([6.8, 19.4, 8.6], (2.6, 2.2, 3.6), cloth)
    m.box([7, 10.6, 2.4], (2, 2, 0.8), material(gem, 4), glow=10)


def _both(m, make):
    """Call make(k, mirror) for the right side and its mirror image."""
    for k in (1, -1):
        make(k, lambda x, w=0: x if k > 0 else 16 - x - w)


def _tricorne(m, main, trim, gem):
    felt, cloth = material(main, 2), material(gem, 3, lambda x, y, f: 1 if (x + 2 * y) % 5 == 0 else 0, False)
    m.box([3.2, 8.3, 3.2], (9.6, 2.5, 9.6), cloth, skip=("up", "down"))                       # bandana with a knot at the back
    m.box([10.6, 7.2, 12.4], (1.8, 1.8, 1), cloth).box([11, 4.6, 12.6], (0.8, 3, 1), cloth, {"origin": [11.4, 7.4, 13], "axis": "z", "angle": 14})
    m.box([3.7, 10.6, 3.7], (8.6, 3.6, 8.6), felt, skip=("down",)).box([4.7, 14.2, 4.7], (6.6, 0.9, 6.6), material(main, 3), skip=("down",))
    m.box([3.55, 10.8, 3.55], (8.9, 1, 8.9), material(trim, 3, bevel=False), skip=("up", "down"))
    for z, half in ((0.4, 2.2), (2.4, 4.6), (4.4, 6.4), (6.4, 7.6), (8.4, 8.0), (10.4, 7.6), (12.4, 6.6)):       # brim, pointed at the front
        m.box([8 - half, 10.3, z], (2 * half, 0.6, 2), felt)
    flap = ["......dddddd....", "...ddd444444dd..", ".dd444333333344d", "d443333333333333", "4333333333222222", "3333333222222222"]
    back = Sprite(16, 6).text(["....dddddddd....", "..dd44444444dd..", "dd443333333344dd", "4433333333333322", "3333333333222222", "3333222222222222"], 0, 0, [main, trim])
    m.extrude(back, (0, 10.6, 14.4), rotation={"origin": [8, 10.6, 14.4], "axis": "x", "angle": 10})
    for k in (1, -1):
        x = 12.4 if k > 0 else 3.6
        m.extrude(Sprite(16, 6).text(flap, 0, 0, [main, trim]), (x, 10.6, -0.6), "zy", rotation={"origin": [x, 10.6, 8], "axis": "y", "angle": -31 * k})
    mark = Sprite(7, 6).text([".55555.", "5555554", "5aa5aa4", "5aa5aa3", ".55a43.", "..4.4.."], 0, 0, ["bone", "ink"])
    m.extrude(mark, (4.5, 11.2, 0.4), glow=5)
    plume = Sprite(6, 11).text(["...55.", "..5544", ".55444", ".54443", "554443", "544433", "54433.", ".5433.", ".443..", "..33..", "..3..."], 0, 0, [trim])
    m.extrude(plume, (12.4, 12.4, 7), "zy", rotation={"origin": [12.4, 12.4, 8], "axis": "x", "angle": 22})


def _turban(m, main, trim, gem):
    wrap = lambda turn: material(main, 3, lambda x, y, f: 1 if (x + turn * y) % 6 in (0, 1) else -1 if (x + turn * y) % 6 == 4 else 0, False)
    m.box([2.6, 8.4, 2.6], (10.8, 2.6, 10.8), wrap(1)).box([2.1, 10.2, 2.1], (11.8, 2.8, 11.8), wrap(-1)).box([2.9, 12.6, 2.9], (10.2, 1.9, 10.2), wrap(1)).box([4.6, 14.3, 4.6], (6.8, 1.1, 6.8), wrap(-1), skip=("down",))
    m.box([3, 3.6, 12], (10, 5, 1), material(main, 2, lambda x, y, f: 1 if x % 3 == 0 else 0, False)).box([3.6, 0.6, 12.4], (3, 4, 0.8), material(main, 2), {"origin": [5, 4, 12.6], "axis": "z", "angle": -8})
    m.box([6.4, 9.8, 1.3], (3.2, 3.2, 1), material(trim, 4)).box([7.1, 10.5, 0.8], (1.8, 1.8, 1), material(gem, 4), glow=10)
    plume = Sprite(5, 9).text(["..55.", ".5544", ".5444", "55443", "54443", "5443.", ".443.", ".33..", ".3..."], 0, 0, [trim])
    m.extrude(plume, (5.5, 12.8, 1.8), rotation={"origin": [8, 12.8, 1.8], "axis": "z", "angle": -8})


def _hood(m, main, trim, gem):
    cloth = lambda level: material(main, level, lambda x, y, f: 1 if (x + y // 3) % 4 == 1 else 0)
    m.box([2.8, 11.4, 2.4], (10.4, 1.8, 11), cloth(3)).box([4, 13, 4.4], (8, 1.2, 8.6), cloth(3), skip=("down",)).box([5.6, 13.4, 11.6], (4.8, 2, 3.4), cloth(2), {"origin": [8, 14, 12], "axis": "x", "angle": -24})
    m.box([2.6, 3.4, 11.6], (10.8, 8.6, 1.6), cloth(2))
    _both(m, lambda k, at: m.box([at(11.7, 1.5), 3.4, 2.6], (1.5, 8.4, 9.4), cloth(2)))
    _both(m, lambda k, at: m.box([at(11.0, 1.2), 4.4, 2.1], (1.2, 7.2, 0.8), material(trim, 3, bevel=False)))
    m.box([3.8, 11.0, 2.0], (8.4, 1.1, 0.9), material(trim, 3, bevel=False))
    m.box([1.6, 2.2, 3.4], (12.8, 1.6, 10.6), cloth(2)).box([7, 2.0, 2.6], (2, 2, 1), material(gem, 4), glow=6)


def _visor(m, main, trim, gem):
    """Closed helmet with a glowing slit."""
    plate = lambda level: material(main, level)
    m.box([3.1, 9.6, 3.1], (9.8, 3.4, 9.8), plate(3), skip=("down",)).box([4.4, 12.9, 4.4], (7.2, 0.9, 7.2), plate(3), skip=("down",)).box([3.1, 3.8, 5.4], (9.8, 6, 7.5), plate(2), skip=("up",))
    m.box([2.8, 3.6, 2.4], (10.4, 3.4, 3.4), plate(3)).box([3.6, 7.0, 3.3], (8.8, 1.7, 1), material(gem, 4, lambda x, y, f: 1 if 2 < x < 7 else 0, False), glow=13)
    m.box([2.7, 8.6, 2.5], (10.6, 1.4, 3), material(trim, 3))
    for y in (4.5, 5.6):
        m.box([5.4, y, 2.1], (5.2, 0.6, 0.6), material(trim, 1, bevel=False))
    _both(m, lambda k, at: m.box([at(12.7, 1), 6.2, 6.2], (1, 3.4, 3.4), material(trim, 3)))
    _both(m, lambda k, at: m.box([at(13.1, 0.8), 7.2, 7.2], (0.8, 5.6, 1.2), material(trim, 4)))
    m.box([7.3, 13.4, 3.2], (1.4, 1.2, 9), material(trim, 4))


def _skull(m, main, trim, gem):
    """Skull of a great beast worn as a helmet."""
    bone = lambda level: material(main, level, lambda x, y, f: -1 if (x * 5 + y * 3) % 13 == 0 else 0)
    m.box([3.0, 9.4, 2.4], (10, 4, 10.4), bone(3)).box([4.2, 13.2, 3.8], (7.6, 1, 7.6), bone(4), skip=("down",)).box([3.0, 4.8, 9], (10, 4.8, 3.6), bone(2))
    m.box([7.2, 7.4, 1.8], (1.6, 2.4, 1), bone(4))
    _both(m, lambda k, at: m.box([at(11.4, 1.6), 5.4, 2.6], (1.6, 4.2, 6.6), bone(3)))
    _both(m, lambda k, at: m.box([at(9.2, 2.2), 8.2, 2.2], (2.2, 1.5, 0.9), material("ink", 1, bevel=False)))
    _both(m, lambda k, at: m.box([at(9.8, 1), 8.6, 2.0], (1, 0.8, 0.6), material(gem, 4, bevel=False), glow=14))
    fang = Sprite(8, 3).text(["5.45.45.", "4.34.34.", "3.......".replace("3", "3")], 0, 0, [main])
    m.extrude(fang, (4, 4.6, 2.6)).extrude(fang.recolour({}), (4, 4.6, 3.4))
    _pair(m, HORN, [trim], (12, 10.4, 8), depth=2)


def _elements(spec, name, base):
    """Check a helmet description once and return a function that builds it."""
    extra = set(spec) - {"base", "parts", "style"}
    if extra or spec.get("base", "none") not in ("none", "shell", "guard"):
        raise ValueError(f"helmet {name!r}: use base (none, shell or guard), style ({', '.join(STYLES)}) and parts")

    def make(m, main, trim, gem):
        roles = {"main": main, "trim": trim, "gem": gem}
        if spec.get("base", "none") != "none":
            _shell(m, main, trim, gem, spec.get("style", "plate"), "guard" if spec["base"] == "guard" else "open")
        for i, p in enumerate(spec.get("parts", ())):
            where = f"helmet {name!r}, part {i + 1}"
            unknown = set(p) - {"box", "sprite", "at", "plane", "ramp", "level", "turn", "glow", "both", "thick"}
            if unknown or ("box" in p) == ("sprite" in p):
                raise ValueError(f"{where}: use box [x, y, z, w, h, d] or sprite with at [x, y, z]; optional ramp, level, turn, glow, both, plane, thick" + (f"; unknown {sorted(unknown)}" if unknown else ""))
            turn = p.get("turn")
            if turn and (len(turn) != 5 or turn[0] not in "xyz"):
                raise ValueError(f"{where}: turn is [axis, degrees, x, y, z of the pivot]")
            for k in (1, -1) if p.get("both") else (1,):
                rotation = turn and {"origin": [turn[2] if k > 0 else 16 - turn[2], *turn[3:]], "axis": turn[0], "angle": turn[1] * (1 if k > 0 or turn[0] == "x" else -1)}
                if "box" in p:
                    x, y, z, w, h, d = p["box"]
                    m.box([x if k > 0 else 16 - x - w, y, z], (w, h, d), material(roles.get(p.get("ramp", "main"), p.get("ramp", "main")), p.get("level", 3)), rotation, p.get("glow", 0))
                    continue
                art = sign(p["sprite"]["icon"]) if isinstance(p["sprite"], dict) and "icon" in p["sprite"] else drawing(p["sprite"], ["main", "trim", "gem"], roles, base)
                side = p.get("plane", "front") == "side"
                if k < 0 and not side:
                    flipped = Sprite(art.w, art.h)
                    flipped.px = {(art.w - 1 - x, y): c for (x, y), c in art.px.items()}
                    art = flipped
                art.px = {q: (c[0], c[1], p.get("thick", 1)) for q, c in art.px.items()}
                x, y, z = p["at"]
                m.extrude(art, ((16 - x if side else 16 - x - art.w) if k < 0 else x, y, z), "zy" if side else "xy", rotation, p.get("glow", 0))
    return make


def _cowboy(m, main, trim, gem):
    felt, dark = material(main, 3, lambda x, y, f: 1 if (x * 3 + y) % 7 == 0 else 0), material(main, 2)
    for z, half in ((-1.4, 3.4), (0.6, 5.4), (2.6, 6.6), (4.6, 7.2), (6.6, 7.4), (8.6, 7.2), (10.6, 6.6), (12.6, 5.4), (14.6, 3.6)):      # brim, long to the front and back
        m.box([8 - half, 9.7, z], (2 * half, 0.6, 2), dark)
    for k in (1, -1):                                                                          # its sides roll up
        x = 14.6 if k > 0 else 1.4
        m.box([x - 0.4, 9.9, 3], (0.8, 2.6, 10), felt, {"origin": [x, 9.9, 8], "axis": "z", "angle": -22.5 * k})
    m.box([3.6, 10.2, 3.4], (8.8, 4, 9.2), felt, skip=("down",)).box([3.4, 10.3, 3.2], (9.2, 1.2, 9.6), material(trim, 3, bevel=False), skip=("up", "down"))
    for k in (1, -1):                                                                          # two ridges with the crease between them
        m.box([8.9 if k > 0 else 4.1, 14, 3.9], (3, 1.6, 8.2), felt, skip=("down",))
    star = Sprite(7, 7).text(["...5...", "...5...", "5555554", ".55a54.", "..554..", ".54.44.", ".4...3."], 0, 0, [gem, "ink"])
    m.extrude(star, (4.5, 9.6, 2.6), glow=5)


def _conical(m, main, trim, gem):
    weave = lambda level: material("straw", level, lambda x, y, f: 1 if y % 2 == 0 else -1 if x % 5 == 0 else 0, False)
    for i, half in enumerate((9.2, 8, 6.7, 5.4, 4.1, 2.8, 1.5)):                                # a cone of palm leaves in rings
        m.box([8 - half, 9 + i * 1.15, 8 - half], (2 * half, 1.2, 2 * half), weave(3 + (i > 2)), skip=("down",) if i else ())
    m.box([7.4, 17, 7.4], (1.2, 0.8, 1.2), material(trim, 4))
    for k in (1, -1):                                                                          # silk ribbon under the chin
        m.box([12.2 if k > 0 else 3.2, 0.6, 7], (0.6, 8.6, 2), material(main, 4, bevel=False))


def register_helmet(name: str, build) -> None:
    """A 3D helmet of your own. build(m, main, trim, gem) adds cuboids to a pack_art.Model: m.box(...), m.extrude(...)."""
    _free("helmet", name, HELMETS)
    build(Model(128), "silver", "gold", "coral")                       # mistakes show up here
    HELMETS[name] = build


def add_helmet(name: str, spec: dict, base=None) -> None:
    """From a description: {"base": "none" | "shell" | "guard", "parts": [{"box": [...]}, {"sprite": {...}, "at": [...]}]}."""
    register_helmet(name, _elements(spec, name, base))


HELMETS = {"horned": _horned, "winged": _winged, "antlers": _antlers, "finned": _finned, "kabuto": _kabuto, "crown": _crown, "star": _star, "wreath": _wreath, "wizard": _wizard,
           "tricorne": _tricorne, "turban": _turban, "hood": _hood, "visor": _visor, "skull": _skull, "cowboy": _cowboy, "conical": _conical}


def helmet(kind="horned", main="silver", trim="gold", gem="coral"):
    """Returns (Model, display). Give the item equippable={slot:"head"} without asset_id: then the game draws this model."""
    if kind not in HELMETS:
        raise ValueError(f"unknown helmet {kind!r}; use one of {', '.join(HELMETS)}")
    m = Model(128)
    HELMETS[kind](m, main, trim, gem)
    pose = lambda r, t, k: {"rotation": r, "translation": t, "scale": [k, k, k]}
    return m, {"head": pose([0, 0, 0], [0, 0, 0], 1.6), "gui": pose([18, 205, 0], [0, -2.2, 0], 0.8), "ground": pose([0, 0, 0], [0, 2, 0], 0.5), "fixed": pose([0, 180, 0], [0, -1, 0], 0.9), "on_shelf": pose([0, 180, 0], [0, -2, 0], 0.9),
               "thirdperson_righthand": pose([70, 0, 0], [0, 2, 2], 0.5), "firstperson_righthand": pose([10, 150, 10], [0, 2, 0], 0.42)}


def _turn(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


LIGHT = {"up": 1.0, "down": 0.55, "north": 0.95, "south": 0.9, "east": 0.74, "west": 0.8}


def _corners(low, high):
    """Upper-left, upper-right and lower-left corner of each face, seen from outside. y is up."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    return {"north": ((x1, y1, z0), (x0, y1, z0), (x1, y0, z0)), "south": ((x0, y1, z1), (x1, y1, z1), (x0, y0, z1)), "west": ((x0, y1, z0), (x0, y1, z1), (x0, y0, z0)), "east": ((x1, y1, z1), (x1, y1, z0), (x1, y0, z1)),
            "up": ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1)), "down": ((x0, y0, z1), (x1, y0, z1), (x0, y0, z0))}


def _draw(quads, yaw, pitch, centre, scale, size) -> Image.Image:
    """Small software render. quads: (upper left, upper right, lower left, texture array, (u0, v0, u1, v1) in texels, light)."""
    w, h = size
    view, middle = _turn("x", pitch) @ _turn("y", yaw), np.array(centre, float)
    out, depth = np.zeros((h, w, 4), "uint8"), np.full((h, w), -1e9)
    gy, gx = np.mgrid[0:h, 0:w] + 0.5
    for *points, tex, (u0, v0, u1, v1), light in quads:
        a, b, d = (view @ (np.array(p, float) - middle) for p in points)
        ax, ay, ux, uy, vx, vy = w / 2 + a[0] * scale, h / 2 - a[1] * scale, (b[0] - a[0]) * scale, -(b[1] - a[1]) * scale, (d[0] - a[0]) * scale, -(d[1] - a[1]) * scale
        det = ux * vy - uy * vx
        if det <= 1e-6:
            continue
        s, t = ((gx - ax) * vy - (gy - ay) * vx) / det, (ux * (gy - ay) - uy * (gx - ax)) / det
        z = a[2] + s * (b[2] - a[2]) + t * (d[2] - a[2])
        cu, cv = np.clip(np.floor(u0 + s * (u1 - u0)).astype(int), 0, tex.shape[1] - 1), np.clip(np.floor(v0 + t * (v1 - v0)).astype(int), 0, tex.shape[0] - 1)
        c = tex[cv, cu]
        hit = (s >= 0) & (s < 1) & (t >= 0) & (t < 1) & (c[..., 3] > 10) & (z > depth)
        out[hit, :3], out[hit, 3], depth[hit] = (c[hit][:, :3] * light).astype("uint8"), 255, z[hit]
    return Image.fromarray(out, "RGBA")


def _model_quads(m, move=lambda p: p):
    tex, k = np.array(m.sheet), m.size / 16
    for e in m.elements:
        turn, origin = np.eye(3), np.zeros(3)
        if "rotation" in e:
            origin, turn = np.array(e["rotation"]["origin"], float), _turn(e["rotation"]["axis"], e["rotation"]["angle"])
        corners = _corners(e["from"], e["to"])
        for face, info in e["faces"].items():
            yield (*(move(turn @ (np.array(p, float) - origin) + origin) for p in corners[face]), tex, tuple(v * k for v in info["uv"]), 1.0 if e.get("light_emission") else LIGHT[face])


def helmet_preview(m, yaw=205, pitch=18, scale=2.0, size=32) -> Image.Image:
    """A cuboid model alone, for contact sheets."""
    return _draw(_model_quads(m), yaw, pitch, (8, 10.5, 8), scale / 16 * size / 2, (size, size))


def _limb(tex, u, v, low, dims, grow, mirror=False):
    """A body box with the usual unfolding, grown on all sides. The face looks towards -z."""
    (w, h, d), k = dims, tex.shape[1] / 64
    corners = _corners([c - grow for c in low], [c + n + grow for c, n in zip(low, dims)])
    rects = {"west": (u + d + w, v + d, d, h), "north": (u + d, v + d, w, h), "east": (u, v + d, d, h), "south": (u + 2 * d + w, v + d, w, h), "up": (u + d, v, w, d), "down": (u + d + w, v, w, d)}
    for face, (x, y, a, b) in rects.items():
        x0, x1 = (x, x + a) if not mirror else (x + a, x)
        if mirror and face in ("west", "east"):
            other = rects["east" if face == "west" else "west"]
            x0, x1 = other[0] + a, other[0]
        yield (*corners[face], tex, (x0 * k, y * k, x1 * k, (y + b) * k), LIGHT[face])


def _figure() -> np.ndarray:
    """A plain body below the armour."""
    s = Sprite(64, 32)
    skin, shirt = "#C08A68", "#6F7378"
    s.rect(0, 0, 32, 16, skin, 3).rect(0, 16, 16, 16, "#4B5560", 3).rect(16, 16, 24, 16, shirt, 3).rect(40, 16, 16, 16, skin, 3)
    s.rect(0, 0, 32, 10, "wood", 2).rect(8, 10, 8, 6, skin, 3).rect(9, 12, 2, 1, "snow", 5).rect(13, 12, 2, 1, "snow", 5).set(10, 12, "ink", 1).set(13, 12, "ink", 1).rect(11, 14, 2, 1, skin, 1)
    return np.array(s.image())


def worn(body: Image.Image, legs: Image.Image, back: Image.Image | None = None, hat: Model | None = None, view="front", size=(56, 80), scale=1.75) -> Image.Image:
    """The armour on a body, from the "front" or the "back", with 3D helmet and wings where the game puts them."""
    skin, outer, inner, quads = _figure(), np.array(body.convert("RGBA")), np.array(legs.convert("RGBA")), []
    for tex, grow, parts in ((skin, 0, "hbal"), (inner, 0.5, "bl"), (outer, 1, "hba"), (outer, 0.9, "l")):
        if "h" in parts:
            quads += _limb(tex, 0, 0, (-4, 24, -4), (8, 8, 8), grow)
        if "b" in parts:
            quads += _limb(tex, 16, 16, (-4, 12, -2), (8, 12, 4), grow)
        if "a" in parts:
            quads += [*_limb(tex, 40, 16, (4, 12, -2), (4, 12, 4), grow), *_limb(tex, 40, 16, (-8, 12, -2), (4, 12, 4), grow, True)]
        if "l" in parts:
            quads += [*_limb(tex, 0, 16, (0, 0, -2), (4, 12, 4), grow), *_limb(tex, 0, 16, (-4, 0, -2), (4, 12, 4), grow, True)]
    if hat is not None:
        quads += _model_quads(hat, lambda p: p + np.array([-8, 20, -8]))
    if back is not None:
        tex = np.array(back.convert("RGBA"))
        k = tex.shape[1] / 64
        lean = _turn("x", 15)
        for side in (1, -1):                                          # side 1 is drawn at +x; both use the same picture, one mirrored
            hang = _turn("z", 15 * side)
            place = lambda x, y, z: hang @ (lean.T @ np.array([x * side, -y, z], float)) + np.array([5 * side, 24, 0])
            for z, u0, u1 in ((3, 46, 36), (-1, 24, 34)):
                near, far = (-11, 1) if side > 0 else (1, -11)         # upper left as seen from that face
                if z < 0:
                    near, far = far, near
                    u0, u1 = u1, u0
                if side < 0:
                    u0, u1 = u1, u0
                quads.append((place(near, -1, z), place(far, -1, z), place(near, 21, z), tex, (u0 * k, 2 * k, u1 * k, 22 * k), 0.92))
    return _draw(quads, 200 if view == "front" else 14, 8, (0, 20.5, 0), scale, size)


# ---- icons ---------------------------------------------------------------------------------------------------
_ICON = {  # right halves; the left half is mirrored and one step lighter
    "helmet": (["DC", "44433.", "444433", "4444332", "4443332", "dddcccb", "3...332", "....332", "....321"], 3), "chestplate": (["...cb", "...dcb33", "3..344432", "444333332", "44433332", "4444332", "444433", "dddccb", "444332", "333322", "333221", "dddccb"], 2),
    "leggings": (["dddccb", "DCdccb", "443332", "443322", ".43322", "..4332", "..4332", "..4322", "..4322", "..dccb", "..3322", "..3321", "..2211"], 1), "boots": ([".4433", ".4432", ".dccb", ".4332", ".4332", ".43332", ".333332", ".222221"], 5)}


def icon(piece, style="plate", main="silver", trim="gold", gem="coral") -> Sprite:
    rows, top = _ICON[piece]
    s = Sprite().text(rows, 7, top, [main, trim, gem], 1, True)
    if piece == "chestplate":
        s.text([".E.", "EDC", ".C."], 6, 5, [main, trim, gem])
    return s.outline()


def sheet(scale=3) -> Image.Image:
    """Every helmet and every back piece on a body, front and back."""
    looks = [("petal", "leaf", "gold"), ("teal", "sand", "coral"), ("autumn", "gold", "coral"), ("night", "ice", "gold"), ("burgundy", "brass", "verdigris"), ("obsidian", "bone", "moss"), ("steel", "silver", "neon"), ("royal", "gold", "burgundy")]
    backs = [*WINGS, *CAPES]
    count = max(len(HELMETS), len(backs))
    columns = 7
    out = Image.new("RGBA", (columns * 114 + 2, math.ceil(count / columns) * 82 + 2), (92, 92, 100, 255))
    for i in range(count):
        look, back = looks[i % len(looks)], backs[i % len(backs)]
        hat, _ = helmet(list(HELMETS)[i % len(HELMETS)], *look)
        flat = humanoid(STYLES[i % 4], *look, helmet=False), leggings(STYLES[i % 4], *look)
        texture = wings(back, *look, "skull" if back in _EMBLEM_ROOM else None)
        for k, view in enumerate(("front", "back")):
            out.alpha_composite(worn(*flat, texture, hat, view), (2 + 114 * (i % columns) + 56 * k, 2 + 82 * (i // columns)))
    return out.resize((out.width * scale, out.height * scale), Image.NEAREST)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=f"Styles: {', '.join(STYLES)}. Helmets: {', '.join(HELMETS)}. Wings: {', '.join([*WINGS, *CAPES])}.")
    p.add_argument("command", choices=("sheet",)), p.add_argument("out")
    a = p.parse_args(argv)
    sheet().save(a.out)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Draw 64x64 pixel-art portraits of NPCs from a short description, with expressions, blinking and talking frames.

    portrait_kit.py example > smith.json                 # one character to start from
    portrait_kit.py options                              # every hair style, hat, beard, ... that exists
    portrait_kit.py sheet smith.json out.png             # all moods and mouth frames, at 1x and enlarged
    portrait_kit.py draw smith.json out.png [--mood happy]

A character is an object; every field is optional:
  {"theme": "autumn", "skin": "tan", "face": "square", "eyes": "autumn", "lashes": false,
   "hair": {"style": "wild", "color": "ginger"}, "beard": "full", "headwear": "goggles",
   "clothes": {"style": "apron", "color": "wood", "trim": "autumn"}, "extras": ["freckles"], "emblem": "anvil", "background": "forge"}
Colours are ramp names (pack_art.RAMPS and SKINS / HAIRS below) or "#RRGGBB". In a dialog_kit description use
{"type": "portrait", "character": {...}, "mood": "happy"}. Python: portrait(character, mood), frames(character, mood).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack_art import ICON_NAMES, RAMPS, THEMES, Sprite, icon, ramp, theme  # noqa: E402

SIZE, MID = 64, 32
MOODS = ("calm", "happy", "worried", "angry", "surprised")
_OWN = {
    "fair": "6b2f3a a85a55 dc957c f4bf9f ffdcc0 fff0de", "tan": "4a2130 85443c b8714f d99a6c f0bf8d ffe0b4", "olive": "3f2630 74493f a4784f c9a06d e6c791 f9e6bd",
    "deep": "2e1626 57293a 854639 ab6746 cd8d5e e9b684", "dark": "1d1020 3a1f30 5f3436 834d40 a96d50 cf9870", "pale": "4d3a5e 8d6c86 c9a0a6 ecc9c0 fbe4d8 fffaf2",
    "orc": "17302b 2b5038 477540 6b9a4b 97bf62 cbe28c", "frost": "26365e 4a6296 7b9bc6 a9c8e4 d3e8f6 f5fcff",
    "chestnut": "2c1524 512536 7f3a3a a95a43 cf8557 efb77c", "black": "0f0c1a 1d1a30 2e2c49 474767 6b6d8c 9aa0b8", "ginger": "4a1624 7f2a27 b44a26 dc7430 f5a24a ffd384",
    "blond": "5e3a28 94622f c8923c e9be5a fadf8a fff5c4", "white": "39406b 6470a0 97a5cf c3d0ea e4eefa ffffff", "brown": "24141f 40232b 623a35 865643 ae7c58 d5a97f",
}
_OWN |= {"rot": "1f2a24 39493a 5a6d4c 82946a acb98c d6dcb4", "fur": "2a1a1c 4a2f2a 73503c 9d7753 c7a378 ecd3a6", "greyfur": "1c1f2b 363c4e 586075 838ca0 b3bbc8 e3e7ec"}
for _name, _steps in _OWN.items():
    RAMPS.setdefault(_name, [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in _steps.split()])
SKINS = ("pale", "fair", "olive", "tan", "deep", "dark", "orc", "frost", "rot")
HAIRS = ("black", "brown", "chestnut", "ginger", "blond", "white")


class Canvas(Sprite):
    """A Sprite with a few shapes. `inside` limits a shape to cells that already have that ramp."""

    def __init__(self, w: int = SIZE, h: int = SIZE):
        super().__init__(w, h)

    def ellipse(self, cx, cy, rx, ry, name, level, inside=None):
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 and (inside is None or self.px.get((x, y), ("",))[0] == inside):
                    self.set(x, y, name, level)
        return self

    def polygon(self, points, name, level, inside=None):
        ys = [p[1] for p in points]
        for y in range(math.floor(min(ys)), math.ceil(max(ys)) + 1):
            hits = []
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for a, b in zip(hits[::2], hits[1::2]):
                for x in range(round(a), round(b) + 1):
                    if inside is None or self.px.get((x, y), ("",))[0] == inside:
                        self.set(x, y, name, level)
        return self

    def line(self, points, name, level):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            n = math.ceil(max(abs(x2 - x1), abs(y2 - y1), 1))
            for i in range(n + 1):
                self.set(round(x1 + (x2 - x1) * i / n), round(y1 + (y2 - y1) * i / n), name, level)
        return self

    def dots(self, rows, x, y, ramps):
        return self.text(rows, x, y, ramps)


def layer(draw, rim: str | None = "ink"):
    """Draw on a fresh sheet and outline it, so every part of the figure reads on its own. rim=None: darkest own colour."""
    c = Canvas()
    draw(c)
    return c.outline(rim)


def badge(name: str, *ramps: str) -> Sprite:
    return Sprite(11, 11).paste(icon(name, *ramps), 1, 1).outline("ink")


# ---- head and body ---------------------------------------------------------------------------
# Half width of the face per row: forehead, cheekbone, jaw, chin. The last row is the chin itself.
FACES = {
    "oval": [(15, 8), (18, 11), (24, 12), (31, 12), (35, 10.5), (38, 8), (41, 5), (43, 2.5)],
    "round": [(15, 8), (18, 11), (24, 12.5), (33, 12.5), (37, 10.5), (40, 7.5), (42, 4), (42.4, 3)],
    "square": [(15, 9), (18, 12), (24, 12.5), (33, 12.5), (37, 11.5), (40, 9), (43, 5.5), (43.4, 5)],
    "narrow": [(15, 7), (18, 10), (24, 11), (30, 11), (34, 9.5), (38, 6.5), (42, 3), (44, 1.5)],
}


def half_width(face: str, y: float) -> float:
    rows = FACES[face]
    for (y1, w1), (y2, w2) in zip(rows, rows[1:]):
        if y1 <= y <= y2:
            return w1 + (w2 - w1) * (y - y1) / (y2 - y1)
    return -1


def neck(skin: str, face: str):
    """About half as wide as the head, opening into the shoulders, with the shadow of the chin on it."""
    chin = int(FACES[face][-1][0])

    def draw(c):
        c.polygon([(27, 36), (27, 47), (23, 52), (20, 56), (44, 56), (41, 52), (37, 47), (37, 36)], skin, 3)
        c.line([(28, 40), (28, 47), (25, 51)], skin, 4)
        for x in range(27, 38):                                                  # the shadow follows the jaw line
            edge = max((y for y in range(30, chin + 1) if half_width(face, y) >= abs(x - MID)), default=30)
            for y in range(edge, edge + 6):
                c.set(x, y, skin, 1 if y < edge + 3 and x > 31 else 2 if y < edge + 5 or x > 33 else 3)
        c.line([(36, 44), (36, 48), (38, 51)], skin, 2)
        c.set(30, 52, skin, 2).set(31, 53, skin, 2).set(34, 52, skin, 2).set(33, 53, skin, 2)   # collar bones
    return draw


def head(skin: str, face: str):
    def draw(c):
        ear = half_width(face, 31)
        c.ellipse(MID - ear - .5, 30.5, 2, 3, skin, 3).ellipse(MID + ear + .5, 30.5, 2, 3, skin, 2)
        c.set(round(MID - ear - 1), 30, skin, 2).set(round(MID + ear + 1), 30, skin, 1)
        for y in range(15, 46):
            w = half_width(face, y)
            for x in range(math.ceil(MID - w), math.floor(MID + w) + 1) if w >= 0 else ():
                right, low = MID + w - x, w < half_width(face, 31) - 1
                level = 4
                if right < 2.5 or low and right < 4:
                    level = 2
                elif right < 5 or x < MID - w + 1 and y > 30 or half_width(face, y + 1.2) < abs(x - MID):
                    level = 3
                c.set(x, y, skin, level)
        c.rect(30, 17, 6, 1, skin, 5)
    return draw


def expression(c, skin, eye, mood, lids, talk, brow, lashes, blush):
    """Eyes, brows, nose and mouth. lids: 0 open, 1 half, 2 closed. talk: 0 closed, 1 open."""
    for side, x in ((-1, 24), (1, 36)):                                          # left edge of each 5 px eye
        if lids == 2 or mood == "happy" and lids:
            arc = [(0, 1), (1, 0), (2, 0), (3, 0), (4, 1)] if mood == "happy" else [(0, 0), (1, 1), (2, 1), (3, 1), (4, 0)]
            for i, j in arc:
                c.set(x + i, 29 + j, "ink", 1)
        else:
            top = 27 + lids - (mood == "surprised")
            for i in range(5):
                c.set(x + i, top - 1, "ink", 0)
                for y in range(top, 32):
                    c.set(x + i, y, "snow", 5 if y > top else 3)
            if lashes:
                c.set(x - 1 if side < 0 else x + 5, top - 1, "ink", 0).set(x - 1 if side < 0 else x + 5, top - 2, "ink", 0)
            left = x + 1
            for i in range(3):
                for y in range(top, 32):
                    c.set(left + i, y, eye, 1 if y == top else 2 if y < 30 else 4)
            c.set(left + 1, top + 1, "ink", 0).set(left + 1, top + 2, "ink", 0).set(left, top, "snow", 5)
            c.line([(x + 1, 32), (x + 3, 32)], skin, 2)
        inner, outer, lift = {"happy": (0, 0, -1), "worried": (-1, 1, 0), "calm": (0, 0, 0), "angry": (2, -1, 0), "surprised": (-1, 0, -2)}[mood]
        a, b = (outer, inner) if side < 0 else (inner, outer)
        c.line([(x, 24 + lift + a), (x + 2, 23 + lift + max(0, (a + b) // 2)), (x + 4, 24 + lift + b)], brow, 1)
    c.set(31, 32, skin, 5).set(32, 33, skin, 2).set(33, 34, skin, 1).set(32, 34, skin, 2)                          # nose
    if mood in ("calm", "happy"):
        for x in (22, 40):
            c.rect(x, 34, 3, 1, *blush), c.set(x + 1, 35, *blush)
    mouth = {"calm": [(29, 37), (30, 38), (34, 38), (35, 37)], "happy": [(28, 37), (29, 38), (31, 39), (33, 39), (35, 38), (36, 37)], "worried": [(30, 39), (31, 38), (33, 38), (34, 39)],
             "angry": [(29, 39), (30, 38), (34, 38), (35, 39)], "surprised": [(31, 38), (33, 38)]}[mood]
    if talk:                                                                     # an open mouth: dark inside, no pink below that could read as a tongue
        rows = {"calm": ["#######", "#ttttt#", ".#mmm#.", "..###.."], "happy": ["#######", "#ttttt#", "#mmmmm#", ".#####."], "worried": ["..###..", ".#mmm#.", "#mmmmm#", "#######"],
                "angry": ["#######", "#ttttt#", "#mmmmm#", "#######"], "surprised": ["..###..", ".#mmm#.", ".#mmm#.", "..###.."]}[mood]
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch != ".":
                    c.set(29 + i, 36 + j, *{"#": ("ink", 1), "t": ("snow", 4), "m": ("blood", 0)}[ch])
    else:
        c.line(mouth, "ink", 1)
        c.rect(31, max(y for _, y in mouth) + 1, 3, 1, skin, 3)


# ---- hair ------------------------------------------------------------------------------------
def _sheen(s, h, points, level=5):
    s.line(points, h, level)


def hair_long(h):
    def back(s):
        s.ellipse(32, 29, 17, 18, h, 1).polygon([(15, 28), (12, 50), (18, 57), (25, 50), (39, 50), (46, 57), (52, 50), (49, 28)], h, 1)
        for x, y in ((15, 34), (18, 38), (47, 36), (50, 40)):
            s.line([(x, y), (x - (1 if x < 32 else -1), 51)], h, 2 if x < 32 else 0)

    def front(s):
        s.polygon([(16, 44), (15, 24), (20, 14), (32, 10), (44, 14), (49, 24), (48, 44), (45, 38), (44, 27), (40, 21), (34, 24), (29, 19), (24, 25), (21, 28), (20, 38)], h, 2)
        s.polygon([(17, 27), (21, 16), (31, 12), (30, 17), (24, 21), (19, 28)], h, 3, h), _sheen(s, h, [(22, 18), (28, 14)], 4), _sheen(s, h, [(21, 21), (25, 17)], 4)
        s.line([(17, 30), (17, 42)], h, 3), s.line([(37, 14), (43, 18)], h, 3), s.line([(47, 28), (47, 41)], h, 1)
    return back, front


def hair_straight(h):
    def back(s):
        s.ellipse(32, 29, 17, 19, h, 1).polygon([(15, 28), (12, 65), (23, 65), (25, 48), (39, 48), (41, 65), (52, 65), (49, 28)], h, 1)
        for x in (15, 18, 46, 49):
            s.line([(x, 36), (x, 62)], h, 2 if x < 32 else 0)

    def front(s):
        s.polygon([(16, 46), (16, 24), (21, 14), (32, 10), (43, 14), (48, 24), (48, 46), (45, 38), (44, 27), (40, 20), (33, 16), (26, 21), (21, 27), (20, 38)], h, 3)
        s.polygon([(18, 28), (22, 16), (31, 12), (30, 16), (24, 21), (20, 27)], h, 4, h), _sheen(s, h, [(23, 18), (29, 14)]), _sheen(s, h, [(22, 21), (25, 17)])
        s.polygon([(44, 26), (46, 24), (48, 30), (48, 44), (46, 40)], h, 2, h)
    return back, front


def hair_bob(h):
    def back(s):
        s.ellipse(32, 30, 17, 17, h, 1).rect(15, 30, 35, 13, h, 1)

    def front(s):
        s.polygon([(16, 43), (15, 24), (21, 13), (32, 10), (43, 13), (49, 24), (48, 43), (44, 42), (44, 25), (21, 25), (20, 42)], h, 2)
        s.polygon([(17, 27), (22, 15), (31, 12), (30, 23), (21, 24)], h, 3, h), _sheen(s, h, [(20, 19), (30, 17)], 4), _sheen(s, h, [(34, 17), (43, 19)], 3)
        for x in (25, 30, 35, 40):
            s.line([(x, 21), (x, 24)], h, 1)
    return back, front


def hair_short(h):
    def front(s):
        s.polygon([(19, 29), (17, 20), (23, 12), (33, 10), (42, 12), (47, 20), (45, 29), (44, 23), (39, 20), (35, 22), (30, 18), (26, 22), (22, 21), (20, 26)], h, 2)
        s.polygon([(19, 21), (24, 13), (32, 11), (29, 17), (25, 20)], h, 3, h), _sheen(s, h, [(23, 16), (28, 13)], 4), _sheen(s, h, [(35, 13), (42, 16)], 3)
    return None, front


def hair_wild(h):
    def front(s):
        s.polygon([(19, 30), (16, 20), (20, 17), (21, 10), (27, 12), (32, 7), (37, 11), (43, 10), (45, 17), (49, 20), (45, 30), (44, 23), (38, 20), (33, 22), (27, 19), (20, 23)], h, 2)
        s.polygon([(19, 22), (23, 13), (28, 14), (31, 10), (31, 18), (24, 19)], h, 3, h), _sheen(s, h, [(22, 17), (26, 14)], 4), _sheen(s, h, [(36, 14), (41, 14)], 3)
    return None, front


def hair_curly(h):
    spots = ((19, 23, 5), (22, 16, 5), (28, 12, 5), (35, 11, 5), (41, 14, 5), (45, 20, 5), (17, 30, 4), (47, 28, 4), (18, 37, 4), (46, 36, 4))

    def back(s):
        s.ellipse(32, 26, 18, 17, h, 1)

    def front(s):
        for x, y, r in spots:
            s.ellipse(x, y, r, r, h, 2)
        for x, y, r in spots:
            s.ellipse(x - 1, y - 1, r - 2, r - 2, h, 3), s.set(x - 2, y - 2, h, 4), s.set(x - 1, y - 3, h, 4)
    return back, front


def hair_bun(h):
    _, cap = hair_short(h)

    def back(s):
        s.ellipse(32, 8, 7, 6, h, 2).ellipse(30, 6, 4, 3, h, 3), _sheen(s, h, [(28, 5), (31, 4)], 4), s.line([(28, 12), (36, 12)], h, 0)

    def front(s):
        cap(s)
        s.line([(20, 26), (19, 36)], h, 2), s.line([(44, 26), (45, 36)], h, 1)
    return back, front


def hair_braids(h):
    _, cap = hair_bob(h)

    def front(s):
        cap(s)
        for (x, y) in list(s.px):
            if y > 34:
                s.clear(x, y)
        for side in (17, 47):
            for i, y in enumerate(range(35, 60, 5)):
                s.ellipse(side, y + 2, 3.4 - i * .25, 3, h, 2), s.line([(side - 2, y + 1), (side + 1, y + 3)], h, 3 if side < 32 else 1)
            s.rect(side - 2, 57, 5, 2, "gold", 3)
    return (lambda s: s.ellipse(32, 27, 16, 16, h, 1)), front


def hair_ponytail(h):
    _, cap = hair_short(h)

    def back(s):
        s.polygon([(42, 12), (52, 16), (56, 28), (54, 44), (49, 52), (48, 36), (45, 24)], h, 2), s.line([(50, 18), (53, 28), (51, 44)], h, 3)
    return back, cap


HAIR = {"long": hair_long, "straight": hair_straight, "bob": hair_bob, "short": hair_short, "wild": hair_wild, "curly": hair_curly, "bun": hair_bun, "braids": hair_braids, "ponytail": hair_ponytail}


# ---- beards ----------------------------------------------------------------------------------
def beard_shape(style, face, h):
    chin = FACES[face][-1][0]

    def draw(s):
        if style in ("full", "long"):
            low = 58 if style == "long" else chin + 6
            s.polygon([(19, 29), (22, 35), (27, 36), (32, 35), (37, 36), (42, 35), (45, 29), (45, 40), (40, low - 4), (32, low), (24, low - 4), (19, 40)], h, 2)
            s.polygon([(20, 33), (23, 38), (28, 38), (27, low - 5), (21, 41)], h, 3, h)
            for x, y in ((24, 41), (28, 44), (32, 45), (36, 44), (40, 41)):
                s.line([(x, y), (x + (0 if x == 32 else 1 if x < 32 else -1), y + (6 if style == "long" else 3))], h, 4 if x < 32 else 1)
        elif style == "goatee":
            s.polygon([(28, 40), (36, 40), (35, chin + 2), (32, chin + 5), (29, chin + 2)], h, 2), s.line([(30, 41), (30, chin + 1)], h, 3)
        elif style == "stubble":
            for y in range(36, int(chin) + 1):
                for x in range(20, 45):
                    if (x + y) % 2 == 0 and abs(x - 32) < half_width(face, y) - 1:
                        s.set(x, y, h, 3)
    return draw


def moustache(c, h):
    c.line([(26, 36), (28, 35), (31, 35)], h, 3), c.line([(33, 35), (36, 35), (38, 36)], h, 2), c.set(25, 37, h, 3), c.set(39, 37, h, 1)


# ---- clothes ---------------------------------------------------------------------------------
SHOULDERS = [(5, 65), (7, 60), (12, 56), (19, 53), (25, 50), (28, 53), (32, 56), (36, 53), (39, 50), (45, 53), (52, 56), (57, 60), (59, 65)]


def clothes_shape(style, main, trim):
    def draw(s):
        s.polygon(SHOULDERS, main, 2)
        s.polygon([(5, 65), (7, 60), (12, 56), (19, 53), (22, 52), (15, 58), (12, 65)], main, 3, main), s.polygon([(52, 65), (49, 59), (43, 53), (52, 56), (57, 60), (59, 65)], main, 1, main)
        s.line([(13, 56), (19, 54)], main, 4)
        if style == "tunic":
            s.polygon([(24, 50), (28, 53), (32, 57), (36, 53), (40, 50), (43, 53), (33, 63), (31, 63), (21, 53)], trim, 3), s.line([(22, 53), (31, 62)], trim, 4), s.line([(42, 53), (33, 62)], trim, 2)
        elif style == "robe":
            s.polygon([(23, 51), (27, 53), (32, 58), (37, 53), (41, 51), (46, 54), (38, 60), (36, 65), (28, 65), (26, 60), (18, 54)], trim, 3), s.polygon([(29, 65), (30, 60), (32, 59), (34, 60), (35, 65)], main, 1)
            s.line([(19, 54), (26, 59), (28, 64)], trim, 4), s.line([(45, 54), (38, 59), (36, 64)], trim, 1)
        elif style == "apron":
            s.polygon([(21, 65), (23, 57), (41, 57), (43, 65)], trim, 2), s.polygon([(22, 65), (24, 58), (30, 58), (28, 65)], trim, 3), s.line([(23, 57), (41, 57)], trim, 4)
            for a, b in (((23, 57), (19, 53)), ((41, 57), (45, 53))):
                s.line([a, b], trim, 1), s.line([(a[0] + 1, a[1]), (b[0] + 1, b[1])], trim, 3)
        elif style == "armour":
            for side in (-1, 1):
                x = MID + side * 20
                s.ellipse(x, 61, 9, 6.5, main, 2 if side < 0 else 1).ellipse(x - 1, 59.5, 7, 4.5, main, 3 if side < 0 else 2), s.line([(x - 5, 57), (x + 1, 56)], main, 5)
                s.set(x - 5, 62, trim, 4), s.set(x + 5, 62, trim, 3)
            s.polygon([(24, 50), (28, 53), (32, 56), (36, 53), (40, 50), (41, 55), (32, 61), (23, 55)], main, 4), s.line([(23, 56), (32, 62), (41, 56)], trim, 3), s.line([(32, 60), (32, 64)], main, 4)
        elif style == "coat":
            s.polygon([(22, 46), (25, 50), (31, 60), (29, 65), (22, 65), (17, 54)], trim, 2), s.polygon([(42, 46), (39, 50), (33, 60), (35, 65), (42, 65), (47, 54)], trim, 1)
            s.line([(22, 47), (30, 60)], trim, 4), s.set(31, 63, "gold", 4)
        elif style == "scarf":
            s.polygon([(21, 48), (27, 51), (37, 51), (43, 48), (45, 53), (37, 58), (27, 58), (19, 53)], trim, 2), s.line([(21, 50), (28, 54), (36, 54), (43, 50)], trim, 4), s.polygon([(37, 56), (43, 54), (45, 65), (38, 65)], trim, 1), s.line([(39, 58), (40, 64)], trim, 3)
        elif style == "suit":
            s.polygon([(26, 50), (32, 58), (38, 50), (36, 65), (28, 65)], "snow", 4), s.polygon([(30, 54), (34, 54), (35, 65), (29, 65)], trim, 2), s.line([(30, 55), (30, 64)], trim, 3)
            s.polygon([(25, 49), (30, 65), (24, 65), (18, 54)], main, 3), s.polygon([(39, 49), (34, 65), (40, 65), (46, 54)], main, 1), s.line([(25, 50), (29, 64)], main, 4), s.line([(39, 50), (35, 64)], main, 0)
        elif style == "kimono":
            s.polygon([(39, 48), (44, 52), (28, 65), (20, 65)], trim, 2), s.polygon([(25, 48), (20, 52), (36, 65), (44, 65)], trim, 3), s.line([(24, 49), (40, 65)], trim, 5), s.line([(20, 53), (32, 65)], main, 0)
            for x, y in ((13, 60), (17, 57), (50, 59), (46, 62), (10, 63)):
                s.set(x, y, trim, 4)
        elif style == "spacesuit":
            s.ellipse(32, 53, 15, 5, trim, 1).ellipse(32, 52, 14, 4, trim, 3), s.line([(19, 51), (26, 55)], trim, 5), s.ellipse(32, 51, 11, 2.6, "ink", 1)
            s.rect(12, 59, 8, 4, trim, 3), s.rect(13, 60, 3, 2, "gold", 4), s.rect(17, 60, 2, 1, "leaf", 4), s.line([(44, 58), (50, 64)], trim, 3), s.line([(9, 62), (13, 57)], main, 5)
    return draw


CLOTHES = ("plain", "tunic", "robe", "apron", "armour", "coat", "scarf", "suit", "kimono", "spacesuit")


# ---- headwear and extras ---------------------------------------------------------------------
def headwear(c, kind, main, trim, emblem):
    """main and trim are ramps. Drawn over the hair."""
    if kind == "flower_crown":
        c.paste(layer(lambda s: (s.line([(18, 20), (24, 14), (32, 12), (40, 14), (46, 20)], "leaf", 2), s.line([(19, 20), (25, 15), (32, 13), (39, 15), (45, 20)], "leaf", 4))), 0, 0)
        for x, y in ((13, 14), (22, 7), (33, 7), (42, 13)):
            c.paste(badge("blossom", main), x - 1, y - 1)
    elif kind == "straw_hat":
        def draw(s):
            s.ellipse(32, 15, 25, 5, main, 3).polygon([(19, 13), (23, 4), (32, 1), (41, 4), (45, 13)], main, 3)
            s.ellipse(32, 17, 22, 3, main, 1, main), s.polygon([(20, 12), (24, 5), (31, 2), (27, 12)], main, 4, main)
            s.polygon([(19, 13), (20, 10), (44, 10), (45, 13)], trim, 2), s.line([(20, 10), (44, 10)], trim, 3)
            for x in range(9, 56, 4):
                s.set(x, 14, main, 4), s.set(x + 1, 15, main, 2)
            for x in range(24, 40, 4):
                s.set(x, 6, main, 2), s.set(x + 2, 8, main, 2)
        c.paste(layer(draw), 0, 0)
    elif kind == "goggles":
        def draw(s):
            s.rect(18, 17, 29, 3, main, 1)
            for x in (26, 38):
                s.ellipse(x, 18, 5, 4.4, "gold", 2).ellipse(x, 18, 3.4, 3, trim, 2).ellipse(x - 1, 17, 1.6, 1.2, trim, 5), s.line([(x - 4, 15), (x - 1, 14)], "gold", 5)
        c.paste(layer(draw), 0, 0)
    elif kind == "diadem":
        def draw(s):
            s.line([(19, 21), (25, 17), (32, 16), (39, 17), (45, 21)], main, 4), s.line([(20, 22), (26, 18), (32, 17), (38, 18), (44, 22)], main, 2)
            s.text(["...5...", "...5...", "..554..", "5554443", ".55443.", "..443..", ".54.43."], 29, 10, [main])
        c.paste(layer(draw), 0, 0)
    elif kind == "crown":
        c.paste(layer(lambda s: (s.polygon([(19, 17), (18, 5), (24, 11), (32, 3), (40, 11), (46, 5), (45, 17)], main, 3), s.polygon([(20, 16), (19, 8), (24, 13), (29, 9), (28, 16)], main, 4, main), s.rect(19, 15, 27, 3, main, 2), s.line([(19, 15), (45, 15)], main, 5),
                                    [s.ellipse(x, 17, 1.2, 1, trim, 3) for x in (24, 32, 40)])), 0, 0)
    elif kind == "wizard_hat":
        c.paste(layer(lambda s: (s.ellipse(32, 17, 23, 4.5, main, 2), s.polygon([(20, 16), (27, 5), (37, 0), (46, 3), (41, 5), (44, 16)], main, 2), s.polygon([(21, 15), (28, 5), (36, 1), (31, 8), (29, 15)], main, 3, main), s.ellipse(32, 19, 20, 2.4, main, 1, main),
                                    s.polygon([(20, 16), (21, 13), (43, 13), (44, 16)], trim, 3), s.line([(21, 13), (43, 13)], trim, 4))), 0, 0)
        c.paste(badge(emblem), 27, 6)
    elif kind == "hood":
        def draw(s):
            s.polygon([(12, 56), (12, 26), (18, 11), (32, 5), (46, 11), (52, 26), (52, 56), (44, 52), (46, 40), (46, 27), (42, 18), (32, 14), (22, 18), (18, 27), (18, 40), (20, 52)], main, 2)
            s.polygon([(13, 50), (13, 27), (19, 12), (31, 6), (27, 12), (19, 19), (16, 28), (16, 48)], main, 3, main), s.line([(18, 28), (22, 19), (32, 15), (42, 19), (46, 28)], main, 1), s.line([(16, 19), (22, 11)], main, 4)
        c.paste(layer(draw), 0, 0)
    elif kind == "helmet":
        def draw(s):
            s.polygon([(17, 36), (16, 20), (22, 9), (32, 5), (42, 9), (48, 20), (47, 36), (43, 38), (43, 24), (34, 22), (34, 32), (30, 32), (30, 22), (21, 24), (21, 38)], main, 2)
            s.polygon([(18, 32), (17, 21), (23, 10), (31, 6), (28, 14), (21, 21), (19, 30)], main, 3, main), s.line([(20, 17), (25, 10)], main, 5), s.line([(18, 21), (32, 19), (46, 21)], trim, 3), s.line([(32, 6), (32, 30)], trim, 4)
        c.paste(layer(draw), 0, 0)
    elif kind == "cap":
        c.paste(layer(lambda s: (s.polygon([(18, 20), (19, 12), (27, 7), (38, 7), (45, 12), (46, 20)], main, 2), s.polygon([(19, 18), (21, 11), (29, 8), (28, 18)], main, 3, main), s.polygon([(17, 20), (46, 18), (52, 22), (48, 23), (20, 23)], trim, 2), s.line([(18, 20), (47, 19)], trim, 4))), 0, 0)
    elif kind == "space_helmet":                                                 # a glass dome: the face stays visible behind it
        ring = layer(lambda s: s.ellipse(32, 29, 24, 25, main, 3))
        for y in range(SIZE):
            for x in range(SIZE):
                if ((x - 32) / 20.5) ** 2 + ((y - 29) / 21.5) ** 2 <= 1:
                    ring.clear(x, y)
                elif ring.px.get((x, y), ("",))[0] == main:
                    ring.set(x, y, main, 4 if x + y < 50 else 2 if x + y > 74 else 3)
        for y in range(SIZE):                                                    # ink line on the inside of the ring
            for x in range(SIZE):
                far = ((x - 32) / 20.5) ** 2 + ((y - 29) / 21.5) ** 2
                if .9 < far <= 1:
                    ring.set(x, y, "ink", 0)
        for side in (8, 52):
            ring.rect(side, 26, 5, 9, trim, 3 if side < 32 else 2), ring.rect(side, 25, 5, 1, "ink", 0), ring.rect(side, 35, 5, 1, "ink", 0)
        ring.line([(17, 20), (20, 14), (25, 10)], "snow", 5), ring.line([(16, 26), (16, 23)], "snow", 5), ring.line([(44, 45), (48, 39)], "ice", 4)
        c.paste(ring, 0, 0)
    elif kind == "visor":
        c.paste(layer(lambda s: (s.polygon([(19, 24), (45, 24), (46, 33), (36, 34), (32, 31), (28, 34), (18, 33)], main, 2), s.line([(20, 25), (44, 25)], main, 5), s.line([(21, 27), (28, 27)], main, 4), s.line([(22, 30), (25, 30)], "snow", 5),
                                    s.rect(16, 25, 3, 7, trim, 3), s.rect(46, 25, 3, 7, trim, 1))), 0, 0)
    elif kind == "headset":
        c.paste(layer(lambda s: (s.line([(17, 28), (17, 18), (23, 10), (32, 8), (41, 10), (47, 18), (47, 28)], main, 3), s.line([(18, 18), (24, 11), (32, 9)], main, 5), s.rect(15, 26, 5, 8, trim, 3), s.rect(45, 26, 5, 8, trim, 1))), 0, 0)
        c.line([(18, 35), (20, 40), (26, 42)], main, 1), c.rect(26, 41, 3, 2, trim, 4)
    elif kind == "horns":
        for side in (-1, 1):
            c.paste(layer(lambda s: (s.polygon([(32 + side * 10, 17), (32 + side * 17, 15), (32 + side * 23, 8), (32 + side * 22, 1), (32 + side * 18, 7), (32 + side * 11, 10)], main, 3 if side < 0 else 2), s.line([(32 + side * 12, 13), (32 + side * 18, 9), (32 + side * 21, 4)], main, 5 if side < 0 else 4))), 0, 0)
    elif kind == "bamboo_hat":
        c.paste(layer(lambda s: (s.polygon([(6, 22), (32, 2), (58, 22), (32, 26)], main, 3), s.polygon([(8, 21), (32, 3), (30, 24)], main, 4, main), s.polygon([(7, 22), (32, 25), (57, 22), (32, 20)], main, 1, main),
                                    [s.line([(32, 3), (x, 20)], main, 2) for x in (14, 23, 41, 50)])), 0, 0)
    elif kind == "bandana":
        c.paste(layer(lambda s: (s.polygon([(18, 22), (19, 14), (27, 9), (38, 9), (45, 14), (46, 22), (32, 18)], main, 2), s.polygon([(19, 19), (22, 12), (30, 10), (28, 17)], main, 3, main), s.polygon([(46, 20), (53, 23), (50, 26), (54, 30), (46, 25)], main, 1),
                                    [s.set(x, y, trim, 5) for x, y in ((24, 14), (30, 12), (36, 13), (41, 16), (27, 17), (39, 19))])), 0, 0)


HEADWEAR = {"none": ("ink", "ink"), "flower_crown": ("petal", "gold"), "straw_hat": ("straw", "coral"), "goggles": ("wood", "teal"), "diadem": ("gold", "ice"), "crown": ("gold", "blood"),
            "wizard_hat": ("violet", "gold"), "hood": ("night", "ink"), "helmet": ("steel", "gold"), "cap": ("autumn", "gold"), "bandana": ("blood", "paper"), "space_helmet": ("snow", "coral"), "visor": ("neon", "steel"), "headset": ("steel", "neon"), "horns": ("bone", "bone"), "bamboo_hat": ("straw", "wood")}   # default colours
EXTRAS = ("freckles", "glasses", "scar", "eyepatch", "earrings")


def extra(c, kind, skin):
    if kind == "freckles":
        for x in (21, 41):
            c.dots(["2.2", ".2."], x, 33, [skin])
    elif kind == "glasses":
        for x in (22, 35):
            for i in range(8):
                c.set(x + i, 25, "gold", 3), c.set(x + i, 33, "gold", 2)
            for j in range(25, 34):
                c.set(x, j, "gold", 4), c.set(x + 7, j, "gold", 2)
        c.line([(30, 28), (34, 28)], "gold", 3)
    elif kind == "scar":
        c.line([(39, 22), (41, 27)], skin, 1), c.line([(41, 33), (42, 37)], skin, 1), c.line([(38, 22), (40, 27)], skin, 5)
    elif kind == "eyepatch":
        c.line([(20, 20), (45, 28)], "ink", 0), c.ellipse(38, 29, 4, 4, "ink", 1), c.line([(36, 27), (38, 26)], "ink", 3)
    elif kind == "earrings":
        for x in (19, 45):
            c.set(x, 34, "gold", 5), c.set(x, 35, "gold", 3)


# ---- background ------------------------------------------------------------------------------
BACKGROUNDS = ("garden", "sea", "forge", "snow", "night", "forest", "stone", "rays", "plain", "space", "bridge", "city", "library", "dungeon", "temple")
OF_THEME = {"spring": "garden", "summer": "sea", "autumn": "forge", "winter": "snow"}


def background(kind: str, look) -> Canvas:
    c, t = Canvas(), theme(look)
    bands = {"garden": [("petal", 4)] * 14 + [("petal", 5)] * 18 + [("leaf", 5)] * 14 + [("leaf", 4)] * 18, "sea": [("teal", 4)] * 16 + [("teal", 5)] * 20 + [("teal", 3)] * 14 + [("sand", 4)] * 14,
             "forge": [("autumn", 1)] * 18 + [("autumn", 2)] * 20 + [("autumn", 1)] * 12 + [("wood", 1)] * 14, "snow": [("night", 1)] * 22 + [("night", 2)] * 16 + [("night", 3)] * 10 + [("ice", 3)] * 16, "night": [("night", 1)] * 26 + [("night", 2)] * 22 + [("night", 3)] * 16, "space": [("obsidian", 0)] * SIZE, "city": [("obsidian", 0)] * 24 + [("violet", 0)] * 20 + [("violet", 1)] * 20,
             "forest": [("leaf", 4)] * 20 + [("leaf", 3)] * 22 + [("leaf", 1)] * 22}.get(kind, [(t.deep, t.deep_level)] * SIZE)
    for y, (name, level) in enumerate(bands):
        c.rect(0, y, SIZE, 1, name, level)
    if kind == "garden":
        for cx, cy, r in ((4, 8, 12), (60, 4, 14), (54, 20, 7), (8, 24, 6)):
            c.ellipse(cx, cy, r, r * .8, "petal", 2).ellipse(cx - 1, cy - 2, r - 2, r * .8 - 2, "petal", 3)
            for i in range(5):
                c.set(int(cx + math.cos(i * 1.9) * r * .6), int(cy + math.sin(i * 1.9) * r * .45), "petal", 5)
        for x, y in ((8, 42), (57, 46), (40, 6)):
            c.set(x, y, "petal", 3).set(x + 1, y, "petal", 2)
    elif kind == "sea":
        c.ellipse(54, 11, 6, 6, "gold", 5).ellipse(54, 11, 4, 4, "gold", 4)
        for x in range(0, SIZE, 8):
            c.rect(x, 37, 4, 1, "teal", 5), c.rect(x + 3, 42, 3, 1, "teal", 4), c.rect(x + 1, 46, 4, 1, "teal", 2)
        c.polygon([(0, 14), (12, 10), (18, 14), (10, 14), (4, 20), (0, 20)], "leaf", 2).polygon([(0, 8), (8, 4), (15, 5), (6, 9), (0, 13)], "leaf", 3)
    elif kind == "forge":
        c.ellipse(52, 40, 14, 12, "autumn", 3).ellipse(52, 42, 10, 9, "gold", 3).ellipse(52, 44, 6, 6, "gold", 4)
        for x in (0, 22, 44):
            c.rect(x, 4, 20, 1, "autumn", 0), c.rect(x + 8, 12, 20, 1, "autumn", 0), c.rect(x + 2, 20, 18, 1, "autumn", 0)
        for x, y in ((54, 18), (58, 28), (51, 12), (60, 10), (5, 26)):
            c.set(x, y, "gold", 5).set(x, y + 1, "gold", 3)
    elif kind == "snow":
        for x, y in ((6, 6), (10, 18), (50, 5), (58, 15), (4, 27), (60, 30), (22, 4), (40, 3)):
            c.set(x, y, "snow", 5)
        for x, y in ((9, 11), (56, 23)):
            c.set(x, y, "snow", 5), [c.set(x + a, y + b, "ice", 3) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        for x, top in ((8, 34), (56, 32)):
            c.polygon([(x - 14, 48), (x, top), (x + 14, 48)], "night", 4).polygon([(x - 5, top + 6), (x, top), (x + 5, top + 6), (x, top + 9)], "snow", 4)
    elif kind == "forest":
        for x, level in ((4, 2), (14, 1), (50, 1), (59, 2)):
            c.rect(x - 2, 10, 5, 54, "wood", level), c.rect(x - 2, 10, 1, 54, "wood", level + 1)
        for x, y, r in ((2, 6, 12), (20, 2, 10), (44, 2, 10), (62, 7, 12)):
            c.ellipse(x, y, r, r * .8, "leaf", 1).ellipse(x - 1, y - 2, r - 2, r * .8 - 2, "leaf", 2)
    elif kind == "stone":
        for row, y in enumerate(range(0, SIZE, 8)):
            c.rect(0, y, SIZE, 8, "steel", 1), c.rect(0, y, SIZE, 1, "steel", 0)
            for x in range(-8 if row % 2 else 0, SIZE, 16):
                c.rect(x, y, 1, 8, "steel", 0), c.rect(x + 1, y + 1, 14, 1, "steel", 2)
    elif kind == "rays":
        for y in range(SIZE):
            for x in range(SIZE):
                if int((math.atan2(y - 34, x - 32) + math.pi) / math.tau * 24) % 2:
                    c.set(x, y, t.deep, t.deep_level + 1)
        for x, y in ((3, 3), (50, 3), (3, 40), (50, 40)):
            c.paste(icon(t.emblem).recolour({r: t.deep for r in RAMPS}), x, y)
    elif kind in ("night", "space"):
        for x, y, b in ((6, 9, 5), (11, 20, 3), (4, 33, 4), (9, 44, 3), (20, 5, 4), (44, 4, 3), (59, 24, 5), (54, 36, 3), (60, 44, 4), (30, 3, 3), (5, 54, 3), (52, 19, 3)):
            c.set(x, y, "snow", b)
        if kind == "night":
            c.ellipse(54, 11, 6, 6, "gold", 5).ellipse(57, 9, 5, 5, "night", 1)
        else:
            c.ellipse(56, 10, 11, 11, t.accent, 1).ellipse(54, 8, 9, 9, t.accent, 2, t.accent).ellipse(52, 6, 5, 5, t.accent, 3, t.accent), c.line([(40, 17), (50, 13), (63, 4)], t.accent, 4)
            c.ellipse(8, 50, 5, 5, t.frame, 1).ellipse(7, 49, 3, 3, t.frame, 2)
    elif kind == "bridge":                                                      # inside a ship or a laboratory
        c.rect(0, 0, SIZE, SIZE, t.deep, t.deep_level + 1)
        for x in (0, 16, 48):
            c.rect(x, 0, 1, SIZE, t.deep, max(0, t.deep_level - 1)), c.rect(x + 1, 0, 1, SIZE, t.deep, min(5, t.deep_level + 2))
        for x, y in ((4, 8), (4, 22), (52, 8), (52, 22)):
            c.rect(x, y, 9, 9, "ink", 0), c.rect(x + 1, y + 1, 7, 7, t.accent, 0)
            for i, n in enumerate((5, 3, 6) if (x + y) % 3 else (2, 6, 4)):
                c.rect(x + 1, y + 2 + 2 * i, n, 1, t.accent, 4)
        for i in range(6):
            c.set(5 + i % 3 * 3, 38 + i // 3 * 4, ("leaf", "gold", "coral")[i % 3], 4), c.set(53 + i % 3 * 3, 38 + i // 3 * 4, ("gold", "leaf", "ice")[i % 3], 4)
    elif kind == "city":
        for x, w, top in ((0, 9, 22), (10, 7, 32), (46, 8, 26), (55, 9, 16)):
            c.rect(x, top, w, SIZE - top, "obsidian", 1), c.rect(x, top, 1, SIZE - top, "obsidian", 3)
            for i in range(w // 3):
                for j in range((SIZE - top) // 5):
                    if (i * 5 + j * 3 + x) % 4:
                        c.set(x + 2 + i * 3, top + 3 + j * 5, "gold" if (i + j) % 3 else t.accent, 4)
        c.rect(3, 26, 3, 14, "coral", 3), c.rect(57, 24, 4, 3, "neon", 4), c.rect(48, 34, 4, 10, "neon", 3)
    elif kind == "library":
        c.rect(0, 0, SIZE, SIZE, "wood", 0)
        for row, y in enumerate(range(3, SIZE, 15)):
            c.rect(0, y + 11, SIZE, 2, "wood", 3), c.rect(0, y + 12, SIZE, 1, "wood", 1)
            x = 1
            while x < SIZE:
                n = (x * 7 + row * 5) % 3 + 2
                name, high = ("blood", "teal", "gold", "leaf", "violet", "paper")[(x + row * 3) % 6], 8 + (x * 3 + row) % 3
                c.rect(x, y + 11 - high, n, high, name, 1), c.rect(x, y + 11 - high, 1, high, name, 2), c.rect(x, y + 13 - high, n, 1, name, 3)
                x += n + 1
    elif kind == "dungeon":
        c = background("stone", look)
        c.recolour({}), [c.px.__setitem__(p, (n, max(0, l - 1), d)) for p, (n, l, d) in list(c.px.items())]
        for x in (6, 57):
            c.rect(x - 1, 26, 3, 9, "wood", 2), c.rect(x - 2, 25, 5, 2, "steel", 2), c.ellipse(x, 20, 3, 5, "magma", 3).ellipse(x, 21, 1.6, 3, "gold", 4)
        c.line([(20, 0), (20, 9)], "steel", 3), c.line([(44, 0), (44, 6)], "steel", 3)
    elif kind == "temple":
        c.rect(0, 0, SIZE, SIZE, "gold", 4), c.rect(0, 40, SIZE, 24, "gold", 3)
        for x in (3, 53):
            c.rect(x, 0, 8, SIZE, "blood", 2), c.rect(x, 0, 2, SIZE, "blood", 3), c.rect(x + 6, 0, 2, SIZE, "blood", 1)
        c.rect(0, 4, SIZE, 6, "blood", 1), c.rect(0, 4, SIZE, 1, "gold", 2), c.rect(0, 9, SIZE, 1, "gold", 2)
        for x in (15, 49):
            c.line([(x, 10), (x, 14)], "wood", 1), c.ellipse(x, 19, 4, 5, "coral", 2).ellipse(x - 1, 18, 2, 3, "coral", 4), c.rect(x - 2, 14, 5, 1, "wood", 0), c.rect(x - 2, 24, 5, 1, "wood", 0)
    return c


# ---- other kinds of people -------------------------------------------------------------------
KINDS = ("human", "elf", "dwarf", "orc", "undead", "skeleton", "robot", "core", "wolf", "cat")


def ears(c, kind, skin, face):
    """Pointed ears for elves, orcs and dwarfs (shorter); drawn before the hair."""
    long = {"elf": 9, "orc": 7}.get(kind)
    if long:
        for side in (-1, 1):
            x = MID + side * half_width(face, 30)
            c.paste(layer(lambda s: (s.polygon([(x - side * 2, 26), (x + side * long, 21 if kind == "elf" else 25), (x + side * 2, 34), (x - side * 2, 34)], skin, 3 if side < 0 else 2), s.line([(x + side, 29), (x + side * (long - 3), 25)], skin, 1)), None), 0, 0)


def marks(c, kind, skin):
    """What makes the face of a kind, on top of the expression."""
    if kind == "orc":
        for x, lit in ((27, 5), (36, 4)):
            c.set(x, 38, "ink", 0), c.set(x + 1, 38, "ink", 0), c.rect(x, 36, 2, 2, "bone", lit), c.set(x, 35, "bone", lit), c.set(x + 1, 35, "ink", 0) if x > 30 else c.set(x - 1, 35, "ink", 0)
        c.line([(22, 22), (29, 23)], skin, 2), c.line([(35, 23), (42, 22)], skin, 1)
    elif kind == "dwarf":
        c.ellipse(32, 33, 3, 2.4, skin, 3), c.set(31, 32, skin, 5), c.line([(30, 35), (34, 35)], skin, 1)
    elif kind == "undead":
        for y in (22, 24, 26):
            c.set(40, y, skin, 0), c.set(42, y, skin, 0)
        c.line([(41, 20), (41, 27)], skin, 1), c.line([(22, 36), (26, 40)], skin, 1), c.set(23, 38, skin, 0), c.set(25, 37, skin, 0)
        for x in (24, 36):
            c.line([(x, 32), (x + 4, 32)], "violet", 1)


def skull_head(c, mood, lids, talk, eye):
    def draw(s):
        s.ellipse(32, 24, 13, 12, "bone", 4).rect(24, 32, 17, 9, "bone", 4)
        for x in range(18, 46):
            for y in range(10, 42):
                if s.px.get((x, y), ("",))[0] == "bone" and x + (y - 24) * .3 > 40:
                    s.set(x, y, "bone", 3 if x < 43 else 2)
        s.line([(23, 17), (28, 13)], "bone", 5), s.line([(37, 12), (39, 16), (38, 19)], "bone", 1)
    c.paste(layer(draw), 0, 0)
    for x in (22, 34):
        c.ellipse(x + 4, 27, 4, 4, "ink", 0)
        if lids < 2:
            size = 1 if lids else 2
            c.rect(x + 3, 27 - (size > 1), 3, size, eye, 4), c.set(x + 4, 27, eye, 5)
        slope = {"angry": 1, "worried": -1}.get(mood, 0) * (1 if x < 30 else -1)
        if slope:
            c.line([(x + 1, 24 - slope), (x + 7, 24 + slope)], "bone", 2)
        elif mood == "happy":
            c.line([(x + 1, 30), (x + 7, 30)], "bone", 3)
    c.dots([".0.", "000", "0.0"], 31, 31, ["ink"])
    drop = 3 if talk else 0
    if drop:
        c.rect(26, 37, 13, 4, "ink", 0)
    c.paste(layer(lambda s: s.rect(26, 38 + drop, 13, 5, "bone", 3).rect(27, 38 + drop, 11, 1, "bone", 5)), 0, 0)
    for x in range(26, 39, 2):
        c.set(x, 36, "ink", 0), c.set(x, 37, "ink", 0), c.set(x, 38 + drop, "ink", 1)
    if mood == "surprised" and talk:
        c.rect(29, 38, 7, 4, "ink", 0)


def robot_head(c, main, trim, eye, mood, lids, talk):
    def draw(s):
        s.rect(20, 15, 25, 27, main, 3)
        for x, y in ((20, 15), (44, 15), (20, 41), (44, 41), (21, 41), (43, 41), (20, 40), (44, 40)):
            s.clear(x, y)
        s.rect(21, 16, 23, 1, main, 5), s.rect(20, 17, 1, 22, main, 4), s.rect(42, 17, 3, 23, main, 2), s.rect(22, 40, 20, 2, main, 1)
        for side in (16, 45):
            s.rect(side, 24, 4, 9, trim, 3 if side < 30 else 2), s.rect(side, 24, 4, 1, trim, 4)
        s.rect(31, 8, 3, 7, main, 2), s.ellipse(32, 7, 2, 2, eye, 4)
    c.paste(layer(draw), 0, 0)
    c.rect(22, 21, 20, 12, "ink", 0), c.rect(23, 22, 18, 10, "ink", 1)
    shapes = {"calm": (["111", "111", "111"], ["111", "111", "111"]), "happy": ([".1.", "1.1", "..."], [".1.", "1.1", "..."]), "worried": (["..1", ".11", "111"], ["1..", "11.", "111"]),
              "angry": (["1..", "11.", "111"], ["..1", ".11", "111"]), "surprised": (["111", "1.1", "111"], ["111", "1.1", "111"])}[mood]
    for x, rows in zip((25, 34), shapes):
        if lids == 2:
            c.rect(x, 27, 5, 1, eye, 3)
            continue
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "1" and not (lids and j == 0):
                    c.rect(x + i + i // 2, 24 + j * 2, 2 if i == 1 else 1, 2, eye, 4 if j else 5)
        c.set(x, 24, "snow", 5) if mood == "calm" and not lids else None
    c.rect(26, 35, 13, 4, "ink", 0)
    wave = {"calm": (1, 1, 2, 2, 2, 1, 1), "happy": (1, 2, 2, 3, 2, 2, 1), "worried": (2, 1, 1, 1, 1, 1, 2), "angry": (3, 2, 3, 2, 3, 2, 3), "surprised": (0, 1, 3, 3, 3, 1, 0)}[mood] if talk else {"happy": (2, 1, 1, 1, 1, 1, 2), "worried": (0, 1, 1, 1, 1, 1, 0)}.get(mood, (1,) * 7)
    for i, n in enumerate(wave):
        for j in range(n):
            c.set(27 + i * 2 - (i > 3) * 0, 37 - j, eye, 4), c.set(28 + i * 2, 37 - j, eye, 3) if i < 6 else None


def core(c, main, eye, mood, lids, talk):
    """A computer without a body: a glowing eye in a ring."""
    tone = {"angry": "blood", "worried": "gold"}.get(mood, eye)
    size = {"surprised": 11, "angry": 8}.get(mood, 9) + (1 if talk else 0) - 2 * lids
    c.paste(layer(lambda s: s.ellipse(32, 30, 23, 23, main, 2)), 0, 0)
    c.ellipse(32, 30, 22, 22, main, 1).ellipse(32, 30, 19, 19, "ink", 0)
    for i in range(60):
        a = i / 60 * math.tau
        gap = i % 15 in (0, 1, 14) if not talk else i % 10 == 0
        if not gap:
            for r in (20, 21):
                c.set(round(32 + math.cos(a) * r), round(30 + math.sin(a) * r), tone, 4 if r == 21 and i > 30 else 3)
        if i % 5 == 0:
            c.set(round(32 + math.cos(a) * 16), round(30 + math.sin(a) * 16), tone, 2)
    c.ellipse(32, 30, size + 3, size + 3, tone, 0).ellipse(32, 30, size + 1, size + 1, tone, 1)
    flat = {"happy": .55, "calm": 1}.get(mood, 1)
    c.ellipse(32, 30, size, size * flat, tone, 3).ellipse(31, 29, size * .7, size * .7 * flat, tone, 4).ellipse(30, 28, size * .35, size * .35 * flat, "snow", 5)
    for i in range(9):
        n = (2, 4, 3, 5, 6, 5, 3, 4, 2)[i] if talk else 1
        c.rect(16 + i * 4, 59 - n, 2, n, tone, 4 if talk else 3)


def beast_head(c, kind, fur, eye, mood, lids, talk):
    cat = kind == "cat"
    for side in (-1, 1):
        x = MID + side * 10
        tip = (x + side * 3, 4) if not cat else (x + side * 4, 7)
        c.paste(layer(lambda s: (s.polygon([(x - side * 6, 18), tip, (x + side * 5, 22)], fur, 3 if side < 0 else 2), s.polygon([(x - side * 2, 17), (tip[0] - side, tip[1] + 4), (x + side * 3, 20)], "coral" if cat else fur, 2 if cat else 1)), None if False else "ink"), 0, 0)

    def draw(s):
        s.ellipse(32, 27, 14, 13, fur, 3)
        for side in (-1, 1):                                                    # cheeks
            s.polygon([(32 + side * 9, 24), (32 + side * 17, 33), (32 + side * 13, 36), (32 + side * 14, 40), (32 + side * 7, 41)], fur, 3 if side < 0 else 2)
        s.ellipse(27, 21, 7, 6, fur, 4, fur), s.polygon([(29, 13), (32, 22), (35, 13)], fur, 2 if cat else 1, fur)
        s.ellipse(32, 36, 7.5 if not cat else 6.5, 6.5 if not cat else 5, fur, 5)
    c.paste(layer(draw), 0, 0)
    if cat:
        for y in (32, 35):
            c.line([(13, y - 1), (22, y)], "snow", 4), c.line([(42, y), (51, y - 1)], "snow", 4)
    for side, x in ((-1, 22), (1, 37)):
        if lids == 2 or mood == "happy" and lids:
            c.line([(x, 27), (x + 2, 26), (x + 5, 27)], "ink", 0)
        else:
            top = 24 + lids - (mood == "surprised")
            c.rect(x, top - 1, 6, 1, "ink", 0), c.rect(x, top, 6, 29 - top, eye, 4), c.rect(x, top, 6, 1, eye, 2), c.rect(x + 2, top, 2, 29 - top, "ink", 0), c.set(x + 1, top + 1, "snow", 5), c.rect(x + 1, 29, 4, 1, "ink", 0)
        slope = {"angry": 1, "worried": -1}.get(mood, 0) * -side
        c.line([(x, 21 - slope), (x + 5, 21 + slope)], fur, 1) if mood != "happy" else None
    c.polygon([(29, 31), (35, 31), (33, 34), (31, 34)], "ink", 0), c.set(30, 31, "ink", 4), c.line([(32, 34), (32, 36)], "ink", 0)
    if talk:
        c.rect(28, 37, 9, 1, "ink", 0), c.rect(29, 38, 7, 3, "blood", 0), c.rect(30, 41, 5, 1, "ink", 0), c.set(29, 38, "snow", 5), c.set(35, 38, "snow", 5), c.set(29, 39, "snow", 5), c.set(35, 39, "snow", 5)
    else:
        ends = {"happy": 36, "calm": 37}.get(mood, 39)
        c.line([(27, ends), (29, 38), (31, 38), (32, 36), (33, 38), (35, 38), (37, ends)], "ink", 0)


# ---- the whole portrait ----------------------------------------------------------------------
FIELDS = {"kind", "name", "theme", "skin", "face", "eyes", "lashes", "hair", "beard", "headwear", "clothes", "extras", "emblem", "background", "frame", "blush"}


def _pick(value: Any, options, what: str) -> Any:
    if value not in options:
        raise ValueError(f"unknown {what} {value!r}; use one of {', '.join(options)}")
    return value


def _part(value: Any, default: dict, what: str) -> dict:
    value = {"style": value} if isinstance(value, str) else dict(value or {})
    if set(value) - {"style", "color", "trim"}:
        raise ValueError(f"{what}: unknown field {', '.join(sorted(set(value) - {'style', 'color', 'trim'}))}; use style, color, trim")
    out = {**default, **{k: v for k, v in value.items() if v is not None}}
    for key in ("color", "trim"):
        if key in out:
            ramp(out[key])                                                       # raises for an unknown name
    return out


def compose(character: dict, mood: str = "calm", lids: int = 0, talk: int = 0) -> Canvas:
    if set(character) - FIELDS:
        raise ValueError(f"unknown character field {', '.join(sorted(set(character) - FIELDS))}; use {', '.join(sorted(FIELDS))}")
    _pick(mood, MOODS, "mood")
    look = character.get("theme", "neutral")
    kind_of = _pick(character.get("kind", "human"), KINDS, "kind")
    t, skin = theme(look), character.get("skin", {"orc": "orc", "undead": "rot", "wolf": "greyfur", "cat": "fur", "skeleton": "bone", "robot": "steel", "core": "steel"}.get(kind_of, "fair"))
    ramp(skin)
    face = _pick(character.get("face", {"dwarf": "round", "orc": "square", "elf": "narrow", "undead": "narrow"}.get(kind_of, "oval")), FACES, "face")
    eye = character.get("eyes", {"robot": "neon", "core": t.accent, "skeleton": "magma", "wolf": "gold", "cat": "leaf", "orc": "gold", "undead": "snow"}.get(kind_of, t.deep if t.deep not in ("ink", "obsidian") else "wood"))
    ramp(eye)
    hair = _part(character.get("hair"), {"style": "short" if kind_of in ("human", "elf", "dwarf") else "bald", "color": "brown"}, "hair")
    _pick(hair["style"], [*HAIR, "bald"], "hair style")
    cloth = _part(character.get("clothes"), {"style": "tunic", "color": t.deep if t.deep != "ink" else "wood", "trim": t.page}, "clothes")
    _pick(cloth["style"], CLOTHES, "clothes style")
    hat = character.get("headwear") or "none"
    kind = _pick(hat if isinstance(hat, str) else hat.get("style"), HEADWEAR, "headwear")
    hat = _part(hat, {"color": HEADWEAR[kind][0], "trim": HEADWEAR[kind][1]}, "headwear")
    beard = _pick(character.get("beard") or "none", ("none", "stubble", "goatee", "moustache", "full", "long"), "beard")
    emblem = character.get("emblem", t.emblem)
    if emblem:
        _pick(emblem, ICON_NAMES, "emblem")
    for name in character.get("extras", []):
        _pick(name, EXTRAS, "extra")
    ground = character.get("background") or (OF_THEME.get(look, "rays") if isinstance(look, str) else "rays")
    c = background(_pick(ground, BACKGROUNDS, "background"), look)
    flesh = kind_of in ("human", "elf", "dwarf", "orc", "undead")
    if not flesh and kind_of not in ("skeleton",) and hair["style"] != "bald":
        raise ValueError(f"a {kind_of} has no hair; use headwear, clothes and skin (fur or metal) instead")
    if kind_of == "core":
        core(c, skin, eye, mood, lids, talk)
        return _framed(c, character.get("frame", t.frame))
    h = hair["color"]
    back, front = HAIR[hair["style"]](h) if hair["style"] != "bald" else (None, None)
    if back:
        c.paste(layer(back), 0, 0)
    c.paste(layer(neck(skin, face), None), 0, 0).paste(layer(clothes_shape(cloth["style"], cloth["color"], cloth["trim"])), 0, 0)
    if beard == "long":                                                          # falls over the clothes, starts behind the chin
        c.paste(layer(beard_shape("long", face, h)), 0, 0)
    if flesh:
        ears(c, kind_of, skin, face)
        c.paste(layer(head(skin, face), None), 0, 0)
    elif kind_of == "skeleton":
        skull_head(c, mood, lids, talk, eye)
    elif kind_of == "robot":
        robot_head(c, skin, cloth["trim"] if cloth["trim"] != skin else t.accent, eye, mood, lids, talk)
    else:
        beast_head(c, kind_of, skin, eye, mood, lids, talk)
    if beard in ("full", "goatee"):
        c.paste(layer(beard_shape(beard, face, h), None), 0, 0)
    elif beard == "long":
        shape = Canvas()
        beard_shape("long", face, h)(shape)
        c.paste(shape, 0, 0)
    elif beard == "stubble":
        beard_shape(beard, face, h)(c)
    blush = character.get("blush")
    if flesh:
        expression(c, skin, eye, mood, lids, talk, h if hair["style"] != "bald" or beard != "none" else "brown", character.get("lashes", False),
                   (blush, 4) if blush else ("coral", 4) if skin in ("fair", "pale") else (skin, 3))
        marks(c, kind_of, skin)
    if beard in ("full", "long", "moustache"):
        moustache(c, h)
    for name in character.get("extras", []):
        extra(c, name, skin)
    if front and kind != "helmet":
        c.paste(layer(front), 0, 0)
    headwear(c, kind, hat["color"], hat["trim"], emblem or "star")
    if emblem and cloth["style"] != "scarf":
        c.paste(badge(emblem), 27, 53)
    return _framed(c, character.get("frame", t.frame))


def _framed(c: Canvas, frame: str | None) -> Canvas:
    if frame:
        for i in range(SIZE):                                                    # metal rim, light from the top left
            for p, d in (((i, 0), 0), ((0, i), 0), ((i, 63), 0), ((63, i), 0), ((i, 1), 1), ((1, i), 1), ((i, 62), 2), ((62, i), 2)):
                if d == 0 or 0 < i < 63:
                    c.set(*p, *(("ink", 0) if d == 0 else (frame, 4 if d == 1 else 2)))
        for p in ((0, 0), (63, 0), (0, 63), (63, 63)):
            c.clear(*p)
    return c


def portrait(character: dict, mood: str = "calm", lids: int = 0, talk: int = 0) -> Image.Image:
    """One 64x64 picture."""
    return compose(character, mood, lids, talk).image()


def frames(character: dict, mood: str = "calm", speaking: bool = True) -> tuple[list[Image.Image], list[int]]:
    """A loop of about four seconds: some talking, a pause, one blink. (pictures, ticks per picture)"""
    open_, half, shut = (portrait(character, mood, lids) for lids in (0, 1, 2))
    loop = [(open_, 34), (half, 2), (shut, 3), (half, 2), (open_, 26)]
    if speaking:
        talk = portrait(character, mood, 0, 1)
        loop = [(talk, 4), (open_, 3), (talk, 3), (open_, 4), (talk, 4)] + loop
    return [f for f, _ in loop], [t for _, t in loop]


def sheet(character: dict, scale: int = 3) -> Image.Image:
    """Every mood: closed mouth, open mouth, blink. Left at game size x1, then enlarged."""
    looks = ((0, 0), (0, 1), (2, 0))
    big = SIZE * scale
    out = Image.new("RGB", (len(looks) * (SIZE + big + 12) + 6, len(MOODS) * (big + 6) + 6), (233, 211, 180))
    for row, mood in enumerate(MOODS):
        for i, (lids, talk) in enumerate(looks):
            image, y = portrait(character, mood, lids, talk), 6 + row * (big + 6)
            out.paste(image, (6 + i * (SIZE + 6), y), image)
            large = image.resize((big, big), Image.NEAREST)
            out.paste(large, (6 + len(looks) * (SIZE + 6) + i * (big + 6), y), large)
    return out


EXAMPLE = {"theme": "autumn", "skin": "tan", "face": "square", "eyes": "autumn", "hair": {"style": "wild", "color": "ginger"}, "beard": "full", "headwear": "goggles",
           "clothes": {"style": "apron", "color": "wood", "trim": "autumn"}, "extras": ["freckles"], "emblem": "anvil", "background": "forge"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("example", help="print one character"), commands.add_parser("options", help="list every option")
    for name, text in (("sheet", "all moods and mouth frames"), ("draw", "one picture")):
        p = commands.add_parser(name, help=text)
        p.add_argument("character", help="JSON file"), p.add_argument("out"), p.add_argument("--mood", default="calm", choices=MOODS), p.add_argument("--scale", type=int, default=3 if name == "sheet" else 1)
    args = parser.parse_args(argv)
    if args.command == "example":
        print(json.dumps(EXAMPLE, indent=1))
        return 0
    if args.command == "options":
        for name, values in (("theme", THEMES), ("kind", KINDS), ("skin", SKINS), ("face", FACES), ("hair style", [*HAIR, "bald"]), ("hair colour", HAIRS), ("beard", ("none", "stubble", "goatee", "moustache", "full", "long")), ("headwear", HEADWEAR),
                             ("clothes style", CLOTHES), ("extras", EXTRAS), ("background", BACKGROUNDS), ("mood", MOODS), ("emblem", ICON_NAMES), ("any colour", [*RAMPS, "#RRGGBB"])):
            print(f"{name}: {', '.join(values)}")
        return 0
    try:
        character = json.loads(Path(args.character).read_text(encoding="utf-8"))
        image = sheet(character, args.scale) if args.command == "sheet" else portrait(character, args.mood)
        if args.command == "draw" and args.scale > 1:
            image = image.resize((SIZE * args.scale,) * 2, Image.NEAREST)
        image.save(args.out)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

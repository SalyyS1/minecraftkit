#!/usr/bin/env python3
"""Material frames: windows, signs, buttons, slots and bars that look made of something, for menus, dialogs, tooltips and HUD.

    python pack_frames.py list                                       # families, and which setting uses which
    python pack_frames.py sheet out.png --family ruin --theme undead # every part of one family, enlarged
    python pack_frames.py all out.png                                # one window of each family

A family is a material with a silhouette of its own, not a colour: its rails, corners and ornaments differ. The theme still gives
the colours: `frame` tints the material and is the metal of the fittings, `accent` colours cloth, gems, lights and buttons,
`deep` and `page` are the two bodies. Any size works; nothing is stretched, because every window is drawn at its own size.
frame() returns a picture that is MARGIN pixels larger on every side: horns, leaves and lanterns stand outside the window.
Rails are INSET pixels wide inside the window, so content may begin at 12. Needs Pillow.
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_art as art  # noqa: E402
import pack_icons as icons  # noqa: E402
from pack_art import Sprite  # noqa: E402

MARGIN, INSET = 12, 8
FAMILIES = ("timber", "bough", "scroll", "ruin", "iron", "brass", "lacquer", "candy", "frost", "bone", "hull", "gilt", "tome", "reef")
ABOUT = {"timber": "carved beams, a sign on chains; ivy, lamps, or rope and shields by emblem", "bough": "living branch with leaves and blossoms", "scroll": "torn paper between two rolls, wax seal", "ruin": "broken stone blocks, moss, candles",
         "iron": "riveted plates, spikes and horns, a glowing seam", "brass": "pipes with flanges, gears, a pressure gauge", "lacquer": "lacquered posts under a curved tile roof, hanging lanterns", "candy": "candy cane, dripping icing, sweets",
         "frost": "ice crystals and icicles, snow on top", "bone": "a spine with skulls on the corners", "hull": "bolted hull plates, light strips, cut corners", "gilt": "gold moulding, scrollwork, velvet curtains",
         "tome": "leather cover with page edges, gold corners, a bookmark", "reef": "twisted rope with coral, shells and a starfish"}
# The window body that suits the family when nothing else is said.
BODY = {f: "deep" for f in FAMILIES} | {f: "page" for f in ("timber", "bough", "scroll", "candy", "tome")}
# setting of mckit_presets.py -> family
SETTINGS = {"spring": "bough", "summer": "reef", "autumn": "timber", "winter": "frost", "desert": "ruin", "pirate": "scroll", "undead": "bone", "infernal": "iron", "arcane": "tome", "tech": "hull", "cyberpunk": "hull", "royal": "gilt",
            "jungle": "ruin", "sakura": "lacquer", "undersea": "reef", "vietnam": "lacquer", "xianxia": "lacquer", "viking": "timber", "western": "brass", "candy": "candy", "fairytale": "bough", "heaven": "gilt", "horror": "ruin", "holiday": "candy", "neutral": "timber"}
# the older, flat styles of dialog_styles.py -> the family that keeps their idea
OLD_STYLES = {"fantasy": "timber", "tech": "hull", "stone": "ruin", "parchment": "scroll", "neon": "hull", "minimal": "gilt", "lacquer": "lacquer"}


def for_setting(name: str = "", style: str = "") -> str:
    """The family for a setting name of the kit, else for one of the older style names, else timber."""
    return SETTINGS.get(name) or OLD_STYLES.get(style, "timber")


def for_project(theme: dict, preset: dict) -> str:
    """The family of an mckit project: the one of its setting, unless its owner asked for another style."""
    asked = theme.get("style", preset.get("style", ""))
    if asked in FAMILIES or asked == "lacquered":
        return family(asked)
    return for_setting(preset.get("name", "") if asked == preset.get("style", asked) else "", asked)


def for_theme(look) -> str:
    """A theme name has a family; own themes are told by their base, then by their emblem."""
    if isinstance(look, str) and look in SETTINGS:
        return SETTINGS[look]
    t = art.theme(look)
    by_emblem = {"blossom": "bough", "flake": "frost", "sun": "ruin", "skull": "bone", "flame": "iron", "rune": "tome", "gear": "hull", "chip": "hull", "crown": "gilt", "wave": "reef", "anchor": "scroll", "leaf": "timber", "moon": "tome", "eye": "ruin", "rocket": "hull", "radiation": "hull", "anvil": "iron"}
    if isinstance(look, dict) and look.get("base") in SETTINGS and "emblem" not in look:
        return SETTINGS[look["base"]]
    for name, known in art.THEMES.items():
        if known == t and name in SETTINGS:
            return SETTINGS[name]
    return by_emblem.get(t.emblem, "timber")


def family(value, look="neutral") -> str:
    """A family name; "auto" or None asks the theme; an old style name gives its successor."""
    if value in (None, "auto"):
        return for_theme(look)
    if value in FAMILIES:
        return value
    if value == "lacquered":                                                   # its name among the dialog styles
        return "lacquer"
    if value in OLD_STYLES:
        return OLD_STYLES[value]
    raise ValueError(f"unknown frame family {value!r}; use auto, {', '.join(FAMILIES)}")


def _remember(draw):
    """Menus draw the same button and slot again and again. Kept by the colours of the theme, not by its name."""
    kept: dict = {}
    names = draw.__code__.co_varnames[:draw.__code__.co_argcount]

    def wrapped(*args, **options):
        given = {**dict(zip(names, args)), **options}
        t = art.theme(given.get("look", "neutral"))
        fam = family(given.get("fam", "auto"), given.get("look", "neutral"))
        colours = [r for r in (t.frame, t.deep, t.accent, t.page, given.get("ramp"), given.get("mark")) if r]
        key = (fam, t.emblem, t.deep_level, tuple(tuple(art.ramp(r)) for r in colours), tuple(sorted((k, str(v)) for k, v in given.items() if k not in ("look", "fam"))))
        if key not in kept:
            kept[key] = draw(**{**given, "fam": fam})
        out = Sprite(kept[key].w, kept[key].h)
        out.px = dict(kept[key].px)
        return out
    wrapped.__doc__, wrapped.__name__ = draw.__doc__, draw.__name__
    return wrapped


# ---- helpers ---------------------------------------------------------------------------------
def rnd(*key) -> float:
    """0..1, always the same for the same numbers: a window looks the same in every build."""
    v = 2166136261
    for k in key:
        v = ((v ^ (int(k) & 0xffffffff)) * 16777619) & 0xffffffff
        v ^= v >> 13
    v = (v * 2654435761) & 0xffffffff
    return ((v ^ (v >> 16)) & 0xffff) / 65536


@functools.lru_cache(maxsize=None)
def _blend(first, second, share):
    made = [tuple(round(p * (1 - share) + q * share) for p, q in zip(x, y)) for x, y in zip(first, second)]
    return "~" + "".join("%02x%02x%02x" % c for c in made), made


def mix(a: str, b: str, share: float) -> str:
    """A ramp between two ramps, step by step. share = part of b."""
    name, made = _blend(tuple(art.ramp(a)), tuple(art.ramp(b)), share)         # named by its colours, so a theme that changes never meets an old ramp
    art._MADE.setdefault(name, made)
    return name


def deep(fam: str, look) -> str:
    """The dark body. A colourless one becomes a screen or a cellar wall in the light of the theme."""
    t = art.theme(look)
    if fam == "hull" and _chroma(t.deep) < 24:
        return mix(t.deep, t.accent if _chroma(t.accent) > 60 else "ice", .3)
    if fam == "timber" and _chroma(t.deep) < 24:
        return mix(t.deep, "wood", .7)
    return t.deep


def _chroma(name):
    c = art.ramp(name)[3]
    return max(c) - min(c)


def material(fam: str, look) -> str:
    """The ramp of the main material, tinted by the frame colour of the theme."""
    t = art.theme(look)
    base, share = {"timber": ("wood", .12), "bough": ("wood", .1), "scroll": ("wood", .15), "ruin": ("steel", .55), "iron": ("steel", .15), "brass": ("brass", .3), "lacquer": (t.accent, 0), "candy": (t.accent, 0), "frost": ("ice", .25),
                   "bone": ("bone", .3), "hull": ("steel", .3), "gilt": ("gold", .85), "tome": (t.deep, 0), "reef": ("straw", .15)}[fam]
    if fam == "ruin" and sandy(t):                                             # desert ruins are sandstone
        return mix("sand", "straw", .5)
    return mix(base, t.frame, share) if share else base


def sandy(t) -> bool:
    return art.ramp(t.page) == art.ramp("sand")


def trim(fam: str, look) -> str:
    """The ramp of nails, corner plates and rims."""
    t = art.theme(look)
    return {"timber": "steel", "scroll": t.frame, "ruin": t.accent, "iron": t.accent, "candy": "snow", "frost": "snow", "bone": "straw", "hull": t.accent, "tome": "gold", "lacquer": "gold" if _chroma(t.frame) < 60 or t.frame == "wood" else t.frame, "reef": t.accent}.get(fam, t.frame)


def flip(parts, fx: bool, fy: bool, n: int = 24):
    """Parts of pack_icons.PARTS turned to another corner; the light stays where it is because shading comes later."""
    if not (fx or fy):
        return parts
    out = []
    for kind, at, ramp, level, *rest in parts:
        thick = next((int(c) for c in str(rest[0]) if c.isdigit()), 1) - 1 if rest and kind == "line" else 0
        if kind == "box":
            m = [n - at[0] - at[2] if fx else at[0], n - at[1] - at[3] if fy else at[1], at[2], at[3]]
        elif kind == "disc":
            m = [n - 1 - at[2] if fx else at[0], n - 1 - at[3] if fy else at[1], n - 1 - at[0] if fx else at[2], n - 1 - at[1] if fy else at[3]]
        else:
            m = [(n - 1 - thick - v if fx else v) if i % 2 == 0 else (n - 1 - thick - v if fy else v) for i, v in enumerate(at)]
        out.append((kind, m, ramp, level, *rest))
    return out


def corners(s, w, h, parts, off=-8, which="tl tr bl br", n=24):
    """One drawing on the corners of the window; off is its distance outside the window edge."""
    m = MARGIN
    for c in which.split():
        fx, fy = c[1] == "r", c[0] == "b"
        s.paste(icons.drawn(flip(parts, fx, fy, n), n, n), m + (w - n - off if fx else off), m + (h - n - off if fy else off))


LEAF = (["..45.", ".4433", "44332", ".322."], ["..3..", ".443.", ".4432", "3332.", ".22.."], [".54..", "4443.", "33432", "..221"])


def foliage(s, x, y, n, ramp, seed, wide=14, high=10, flower=None):
    """A clump of leaves, dark ones first; flowers on top."""
    clump = Sprite(s.w, s.h)
    for i in range(n):
        lx, ly = x + round((rnd(seed, i, 1) - .5) * wide), y + round((rnd(seed, i, 2) - .5) * high)
        one = Sprite(5, 5).text(LEAF[int(rnd(seed, i, 3) * 3)], 0, 0, [ramp])
        for (a, b), (r, l, _) in one.px.items():
            clump.set(lx + a - 2, ly + b - 2, r, l - (1 if i < n / 2 else 0))
    s.paste(clump.outline("ink"), 0, 0)
    for i in range(n // 5 if flower else 0):
        fx, fy = x + round((rnd(seed, i, 5) - .5) * wide * .8), y + round((rnd(seed, i, 6) - .5) * high * .8)
        s.paste(Sprite(9, 9).text([".55.44.", "5545444", "5444443", ".4aba3.", "444a443", "4443333", ".33.32."], 1, 1, [flower, "gold"]).outline("ink"), fx - 4, fy - 4)


def rails(s, w, h, fn, lo=-6, hi=INSET, over=0, order="lrtb", under=0):
    """Paint four rails. fn(a, k, side, length) gives a cell; a runs along the rail, k from outside (negative) to inside.
    over: how far top and bottom rails stick out sideways; under: the same for the two others."""
    m = MARGIN
    for side in order:
        long, more = (w, over) if side in "tb" else (h, under)
        for a in range(-more, long + more):
            for k in range(lo, hi):
                cell = fn(a, k, side, long)
                if cell:
                    x, y = {"t": (a, k), "b": (a, h - 1 - k), "l": (k, a), "r": (w - 1 - k, a)}[side]
                    s.set(m + x, m + y, *cell)


def _bevel(k, lo, hi, side):
    """Light on the edges of a rail: the outer edge of top and left is lit, of bottom and right it is dark."""
    lit = side in "tl"
    return (1 if lit else -1) if k <= lo else (-1 if lit else 1) if k >= hi else 0


# ---- the surface inside ---------------------------------------------------------------------
def surface(fam: str, look, body: str):
    """fn(x, y) -> cell. The pattern stays within one step, so that small text reads on it."""
    t = art.theme(look)
    name, base = (t.page, 4) if body == "page" else (deep(fam, look), t.deep_level)
    low, high = max(0, base - 1), min(5, base + 1)
    if body == "deep" and fam in ("timber", "ruin", "iron", "bone", "hull", "frost", "reef") and base == 0:
        base, low, high = 1, 0, 2
    quiet = body == "page"

    def fn(x, y):
        if quiet:                                                              # paper: fibres and a few darker flecks
            if rnd(x // 5, y, 3) > .985 or rnd(x, y, 5) > .996:
                return name, 3 if fam != "candy" else 5
            if fam == "candy" and (x + y) % 16 < 8:
                return name, 5
            return name, base
        if fam in ("timber", "bough"):                                         # dark boards
            row = y // 17
            if y % 17 == 0:
                return name, low
            if y % 17 == 1 and x % 3:
                return name, high if rnd(x // 9, row) > .55 else base
            return name, low if rnd(x // 11, y, 7) > .93 else base
        if fam in ("ruin", "bone"):
            row = y // 14
            off = x + (row % 2) * 13
            if y % 14 == 0 or off % 26 == 0:
                return name, low
            if (y % 14 == 1 or off % 26 == 1) and rnd(off // 26, row) > .5:
                return name, high
            return name, low if rnd(x, y, 9) > .985 else base
        if fam in ("iron", "brass"):
            u, v = x % 12, y % 12
            if (u + v == 4 and 1 <= u <= 3) or (u - v == 2 and 7 <= u <= 9):
                return name, high
            return name, base
        if fam == "hull":
            return name, high if x % 12 == 6 and y % 12 == 6 else low if y % 3 == 2 else base
        if fam == "frost":
            return name, high if (x + 2 * y) % 41 == 0 and rnd((x + 2 * y) // 41, y // 9) > .5 or rnd(x, y, 4) > .996 else base
        if fam == "lacquer":                                                   # lattice
            return name, high if (x + y) % 16 == 0 or (x - y) % 16 == 0 else base
        if fam == "gilt":                                                      # damask
            u, v = abs(x % 20 - 10), abs(y % 20 - 10)
            return name, high if u + v in (8, 3, 2) else base
        if fam == "reef":
            return name, high if (y + round(2 * math.sin(x / 7))) % 13 == 0 and rnd(x // 13, y // 13) > .45 else base
        return name, base
    return fn


# ---- families: rails and ornaments ----------------------------------------------------------
def _timber(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        sd = "tblr".index(side) + seed
        lo = -4 + (rnd(a // 5, sd) > .72) + (rnd(a // 2, sd, 8) > .94)
        if not lo <= k < 7:
            return None
        if side in "tb" and (a < -8 + (k % 3 == 0) or a > long + 7 - (k % 3 == 1)):
            return None
        end = side in "tb" and (a < -5 or a > long + 4)
        if end:                                                            # the sawn end of the beam
            return mat, 5 if k in (-1, 3) else 4
        if side in "tb" and (a == -5 or a == long + 4):
            return mat, 1
        seam = 50 + int(rnd(sd, 1) * 30)
        if a % seam == 0 and 20 < a < long - 20:
            return mat, 0
        grain = rnd(a // 9, k, sd)
        step = -1 if k in (-2, 1, 4) and grain > .35 else 1 if k in (-1, 2, 5) and grain > .82 else 0
        knot = math.hypot((a - 34 - int(rnd(sd, 2) * 30)) / 1.6, k - 1.5)
        if knot < 3:
            step = -2 if knot < 1 else 1 if knot < 1.8 else -1
        return mat, 3 + step + _bevel(k, lo, 6, side)
    rails(s, w, h, rail, over=9)
    s.outline("ink")
    if t.emblem in ("anchor", "shield", "sword"):                              # the hall of a seafarer: lashed with rope, shields on the wall
        lash = [("poly", [1, 1, 16, 1, 16, 16, 1, 16], "straw", 3), *(("line", [1, i, i, 1], "straw", 1, "f") for i in (5, 9, 13)), *(("line", [i, 16, 16, i], "straw", 1, "f") for i in (4, 8, 12)), ("line", [1, 1, 16, 16], "straw", 4, "2"), ("line", [15, 1, 1, 15], "straw", 3, "2")]
        corners(s, w, h, lash, off=-5, n=18)
        wall = [("disc", [1, 1, 20, 20], "steel", 3), ("disc", [3, 3, 18, 18], t.accent, 3), ("poly", [10, 3, 17, 5, 18, 10, 11, 10], "linen", 4, "f"), ("poly", [3, 11, 10, 11, 10, 18, 5, 16], "linen", 3, "f"), ("disc", [7, 7, 14, 14], "steel", 4, "o")]
        for y in (h // 3, h - h // 3) if h > 100 else (h // 2,):
            for x in (-11, w - 11):
                s.paste(icons.drawn(wall, 22, 22), MARGIN + x, MARGIN + y - 11)
        return
    plate = [("poly", [1, 1, 15, 1, 15, 5, 11, 7, 7, 11, 5, 15, 1, 15], metal, 3), ("disc", [3, 3, 6, 6], metal, 5, "o"), ("disc", [11, 2, 13, 4], metal, 5, "o"), ("disc", [2, 11, 4, 13], metal, 5, "o")]
    corners(s, w, h, plate, off=-5, n=17)
    if t.emblem != "leaf":                                                     # a tavern: lamps instead of ivy
        lamp = [("box", [0, 1, 9, 2], "steel", 3), ("line", [7, 3, 7, 6], "steel", 3, "f"), ("poly", [4, 8, 6, 5, 8, 5, 10, 8], "steel", 3), ("box", [4, 8, 7, 8], "gold", 4), ("box", [6, 9, 3, 6], "snow", 5, "f"), ("box", [4, 8, 1, 8], "steel", 2), ("box", [10, 8, 1, 8], "steel", 2), ("box", [3, 16, 9, 2], "steel", 3)]
        for right in (False, True):
            s.paste(icons.drawn(flip(lamp, not right, False, 14), 14, 19), MARGIN + (w - 2 if right else -12), MARGIN + 20)
        return
    green = mix("leaf", t.deep, .15)
    foliage(s, MARGIN + w - 14, MARGIN - 1, 16, green, seed + 4, 34, 11, None)
    foliage(s, MARGIN + w + 1, MARGIN + 18, 11, green, seed + 6, 9, 30, None)
    foliage(s, MARGIN + 6, MARGIN + h - 1, 12, green, seed + 9, 26, 9, None)


def _bough(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        sd = "tblr".index(side) + seed
        mid, thick = 1.5 + 2 * math.sin(a / 11 + sd * 2), 4 + .9 * math.sin(a / 6 + sd)
        d = (k - mid) / thick
        if abs(d) <= 1:
            lit = -d if side in "tl" else d
            step = 1 if lit > .55 else -1 if lit < -.45 else 0
            if rnd(a // 6, k, sd) > .72:
                step -= 1
            return mat, 3 + step
        twig = 1.5 - 4.4 * math.sin(a / 8.5 + sd * 2)
        if abs(k - twig) < 1.1:
            return "moss", 3 if k < twig else 2
        return None
    rails(s, w, h, rail, over=6, under=6)
    s.outline("ink")
    green, bloom = mix("leaf", t.deep, .1), t.accent
    for i in range(3, (w - 30) // 22):
        foliage(s, MARGIN + i * 22 + int(rnd(seed, i) * 10), MARGIN - 1 + int(rnd(seed, i, 2) * 4), 4, green, seed + i, 11, 7)
        foliage(s, MARGIN + i * 22 - int(rnd(seed, i, 4) * 9), MARGIN + h - 2 + int(rnd(seed, i, 3) * 3), 3, green, seed + i + 50, 11, 6)
    for i in range(2, (h - 20) // 24):
        foliage(s, MARGIN - 1, MARGIN + i * 24, 4, green, seed + i + 90, 8, 11)
        foliage(s, MARGIN + w, MARGIN + i * 24 + 9, 4, green, seed + i + 130, 8, 11)
    for x, y, n in ((2, 2, 26), (w - 3, 1, 22), (1, h - 3, 18), (w - 2, h - 2, 26)):
        foliage(s, MARGIN + x + (4 if x < 9 else -4), MARGIN + y, n, green, seed + x + y, 26, 17, bloom)


def _scroll(s, w, h, t, mat, metal, seed):
    paper = t.page

    def side_rail(a, k, side, long):                                       # torn sheet edge, burnt at the rim
        torn = -1 + round(1.6 * rnd(a // 3, seed + ord(side)) + 1.2 * math.sin(a / 13 + ord(side)))
        if k < torn or k >= torn + 5 or k > 7:
            return None
        return paper, 1 if k == torn else 2 if k == torn + 1 else 3
    rails(s, w, h, side_rail, order="lr")
    s.outline("ink")
    roll = Sprite(s.w, s.h)

    def rail(a, k, side, long):
        if not -6 <= k <= 6:
            return None
        if a < -6 or a > long + 5:                                         # the wooden rod
            tip = min(a + 11, long + 10 - a)
            if tip < 0 or abs(k) > (3 if tip in (2, 3) else 2 if tip > 0 else 1):
                return None
            return metal if tip < 4 else mat, 4 - (k > 0) - (k > 1) + (k < -1)
        y = k if side == "t" else -k
        level = (2, 4, 5, 5, 4, 4, 4, 3, 3, 3, 2, 2, 1)[y + 6]
        if a in (-6, long + 5, -4, long + 3) and abs(k) < 6:
            level = 1 if a in (-4, long + 3) else 3
        if rnd(a // 7, k, seed) > .9:
            level -= 1
        return paper, level
    rails(roll, w, h, rail, lo=-6, order="tb", over=11)
    s.paste(roll.outline("ink"), 0, 0)
    seal = [("poly", [8, 12, 5, 22, 8, 20, 10, 23, 12, 13], t.accent, 2), ("poly", [13, 12, 18, 21, 15, 20, 13, 23, 11, 13], t.accent, 2), ("disc", [3, 1, 20, 17], "blood", 3, "o"), ("disc", [6, 4, 17, 14], "blood", 2), ("poly", [11, 5, 12, 5, 13, 8, 16, 9, 13, 10, 12, 13, 11, 13, 10, 10, 7, 9, 10, 8], "blood", 5, "f")]
    s.paste(icons.drawn(seal), MARGIN + w - 34, MARGIN + h - 13)


def _ruin(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        sd = "tblr".index(side) * 7 + seed
        n, at = 0, -5                                                      # blocks of uneven length
        while True:
            size = 11 + int(rnd(n, sd) * 13)
            if a < at + size:
                break
            at, n = at + size, n + 1
        lo, hi = -4 + int(rnd(n, sd, 2) * 3.2), 6 + int(rnd(n, sd, 3) * 2.4)
        if not lo <= k <= hi or (a in (at, at + size - 1) and k in (lo, hi)):
            return None
        if a == at + size - 1:
            return mat, 0
        if rnd(n, sd, 4) > .7 and k <= lo + 1 and rnd(a // 3, n, sd) > .5:     # a chipped edge
            return None
        tone = (rnd(n, sd, 5) > .66) - (rnd(n, sd, 5) < .3)
        crack = rnd(n, sd, 6) > .6 and abs((a - at - size // 2) - round(1.5 * math.sin(k * 1.3 + n))) < 1
        speck = rnd(a, k, sd) > .94
        green = k <= lo + 1 + (rnd(a // 2, sd, 9) > .5) if side != "b" else k >= hi - 1
        if green and rnd(a // 9, sd, 12) > .52:
            return "moss", 4 if k == lo else 3 if rnd(a, k) > .3 else 2
        return mat, max(0, 2 + tone + _bevel(k, lo, hi, side) + (a == at) - 2 * crack - speck)
    rails(s, w, h, rail, over=5, under=5)
    for i in range(3, w // 9):                                             # moss that hangs from the upper rail
        x, long = i * 9 + int(rnd(i, seed) * 6), int(rnd(i, seed, 5) * 12) - 4
        for j in range(max(0, long)):
            s.set(MARGIN + x + (j % 5 == 3), MARGIN + 7 + j, "moss", 4 - (j % 2) - (j == long - 1))
            if j % 3 == 1:
                s.set(MARGIN + x + 1, MARGIN + 7 + j, "moss", 3)
    s.outline("ink")
    block = [("poly", [1, 3, 4, 1, 18, 1, 19, 6, 18, 18, 12, 19, 3, 18, 1, 14], mat, 3), ("poly", [5, 5, 14, 5, 14, 14, 5, 14], mat, 1), ("line", [6, 6, 13, 6, 13, 13, 6, 13, 6, 6], mat, 3, "f"), ("box", [9, 9, 2, 2], metal, 4, "f"), ("dots", [3, 9, 2, 11, 16, 3, 17, 12], mat, 1)]
    corners(s, w, h, block, off=-7, n=20)
    for x in (4, w - 5):                                                   # candles on the upper corners; palms of the desert need none
        if not sandy(t):
            wax = [("poly", [0, 9, 11, 9, 10, 11, 1, 11], mat, 2), ("box", [4, 5, 4, 5], "paper", 4), ("poly", [5, 0, 6, 0, 7, 2, 6, 4, 5, 4, 4, 2], "gold", 4)]
            s.paste(icons.drawn(wax, 12, 12), MARGIN + x - 6, 0)


def _iron(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        if not -3 <= k <= 7:
            return None
        plate = (a + 6) % 44
        if plate == 0:
            return mat, 0
        if 2 <= k <= 3 and 8 < plate < 38:                                 # heat behind the plates
            return metal, (4 if k == 2 else 3) - (rnd(a // 3, seed + ord(side)) > .6)
        if k in (1, 4) and 7 < plate < 39:
            return mat, 0
        rivet = plate in (4, 5) and k in (0, 1, 4, 5)
        if rivet:
            return mat, 5 if plate == 4 and k in (0, 4) else 3 if k in (0, 4) or plate == 4 else 1
        return mat, max(0, 2 + _bevel(k, -3, 7, side) + (plate == 1) - (rnd(a // 4, k, seed) > .85) + (k == -2 and side in "tl"))
    rails(s, w, h, rail)
    for i in range((w - 40) // 22):                                        # spikes
        x = MARGIN + 28 + i * 22
        if x > MARGIN + w - 28:
            break
        for j in range(6):
            for d in range(-(j // 2) - 0, j // 2 + 1):
                s.set(x + d, MARGIN - 9 + j, mat, 4 if d < 0 else 2 if d else 3)
                s.set(x + d, MARGIN + h + 8 - j, mat, 3 if d < 0 else 1 if d else 2)
    s.outline("ink")
    horn = [("poly", [22, 9, 15, 10, 9, 9, 5, 6, 2, 0, 1, 6, 2, 11, 6, 15, 12, 17, 22, 16], "bone", 3), ("line", [4, 9, 7, 7], "bone", 1, "f"), ("line", [8, 13, 10, 10], "bone", 1, "f"), ("line", [13, 15, 14, 11], "bone", 1, "f"),
            ("poly", [9, 8, 22, 8, 22, 13, 17, 15, 15, 17, 13, 22, 8, 22, 8, 9], mat, 3), ("disc", [11, 11, 16, 16], metal, 4, "o"), ("dots", [20, 10, 10, 20], mat, 5)]
    corners(s, w, h, horn, off=-11)


def _brass(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        y = k if side in "tl" else -k + 4                                  # light runs over both pipes from the same side
        flange = (a + 9 + 7 * ord(side)) % 38
        if flange < 5:
            if not -5 <= k <= 9:
                return None
            return mat, 1 if flange == 4 else (5 if flange == 0 else 3) - (y > 3) - (y > 6) + (flange == 2 and k in (-3, 7))
        if -3 <= k <= 2:
            r = (k + 3) if side in "tl" else (2 - k)
            return mat, (3, 5, 4, 3, 2, 1)[r]
        if 4 <= k <= 7:
            r = (k - 4) if side in "tl" else (7 - k)
            return "verdigris" if t.deep != "leaf" else "coral", (4, 3, 2, 1)[r]
        return (mat, 0) if k == 3 else None
    rails(s, w, h, rail)
    s.outline("ink")
    m = MARGIN
    s.paste(icons.big("gear", mat, mat, mat), m - 11, m - 11).paste(icons.big("gear", mat, mat, mat), m + w - 13, m + h - 13)
    gauge = [("disc", [1, 1, 22, 22], mat, 3), ("disc", [4, 4, 19, 19], "paper", 4), ("dots", [6, 11, 7, 7, 11, 5, 16, 7], "ink", 1), ("line", [16, 9, 17, 12, 16, 15], "blood", 3, "f"), ("line", [11, 12, 15, 8], "blood", 3, "f"), ("disc", [10, 11, 13, 14], mat, 3, "o")]
    s.paste(icons.drawn(gauge), m + w - 13, m - 10)
    valve = [*[("line", [11, 11, round(11 + 8 * math.cos(i * math.pi / 3)), round(11 + 8 * math.sin(i * math.pi / 3))], "blood", 3, "2s") for i in range(6)], ("disc", [1, 1, 22, 22], "blood", 3), ("disc", [4, 4, 19, 19], "blood", 3, "x"),
             *[("line", [11, 11, round(11 + 8 * math.cos(i * math.pi / 3)), round(11 + 8 * math.sin(i * math.pi / 3))], "blood", 3, "2s") for i in range(6)], ("disc", [8, 8, 15, 15], mat, 4, "o")]
    s.paste(icons.drawn(valve), m - 11, m + h - 13)


def _lacquer(s, w, h, t, mat, gold, seed):
    def rail(a, k, side, long):
        if side == "t" or not -3 <= k <= 6 or (side == "b" and (a < -5 or a > long + 4)):
            return None
        if side in "lr" and (long - 9 < a < long - 4 or a in (14, 15)) or side == "b" and (a < -2 or a > long + 1):
            return gold, 4 if k < 2 else 3
        if side == "b" and 0 <= k <= 3 and (a // 7) % 2 == 0 and 14 < a < long - 14:
            return gold, 4 if k == 0 or a % 7 == 0 else 2
        if k == 4 or side in "lr" and k == -1:
            return gold, 4 if side in "tl" else 3
        return mat, max(0, 2 + _bevel(k, -3, 6, side))
    rails(s, w, h, rail, order="lrb", over=5)
    s.outline("ink")
    roof, m = Sprite(s.w, s.h), MARGIN
    tile = mix("night", mat, .25)
    for x in range(-12, w + 12):
        end = min(x + 12, w + 11 - x)
        up = max(0, 17 - end) ** 2 / 34                                    # the eave turns up at both ends
        top, low = -8 - up * .35 if end > 5 else -8 - up * .6 + 1, 4 - up
        for y in range(-MARGIN, 9):
            if not top <= y <= low:
                continue
            if y > low - 2:
                cell = gold, 4 if y > low - 1 else 2
            elif y > low - 4:
                cell = mat, 2 if y > low - 3 else 3
            elif y < top + 2:
                cell = tile, 4 if y < top + 1 else 3
            else:
                cell = tile, (4, 3, 2, 0)[x % 4]
            roof.set(m + x, m + y, *cell)
    s.paste(roof.outline("ink"), 0, 0)
    lamp = [("line", [5, 0, 5, 4], gold, 3, "f"), ("box", [3, 3, 6, 2], gold, 4), ("disc", [0, 4, 11, 14], "blood" if t.accent != "blood" else "coral", 3, "o"), ("line", [5, 5, 5, 13], "gold", 4, "f"), ("box", [3, 14, 6, 2], gold, 3), ("line", [5, 16, 5, 21], gold, 3, "2f")]
    for x in (-11, w - 1):
        s.paste(icons.drawn(lamp, 13, 23), m + x, m + 2)


def _candy(s, w, h, t, mat, white, seed):
    def rail(a, k, side, long):
        if not -4 <= k <= 6:
            return None
        r = (k + 4) if side in "tl" else (6 - k)
        shade = (0, 1, 1, 0, 0, 0, 0, -1, -1, -2, -2)[r]
        turn = (a + k if side in "tr" else a - k) % 16
        colour, base = (mat, 3) if turn < 7 else ("snow", 4) if turn not in (10, 11) else ("leaf" if t.emblem == "flake" else "ice", 4)
        return colour, max(1, base + shade)
    rails(s, w, h, rail)
    s.outline("ink")
    icing, m = Sprite(s.w, s.h), MARGIN
    x, i = -5, 0
    while x < w + 5:                                                       # icing runs down in tongues
        wide, long = 5 + int(rnd(i, seed) * 5), 2 + int(rnd(i, seed, 2) * 10)
        for c in range(wide + 1):
            cut = (0 if 0 < c < wide - 1 else 1 if c in (0, wide - 1) else 9)
            for y in range(-6 + (c in (0, wide)), 1 + max(0, long - cut)):
                icing.set(m + x + c, m + y, "snow", 5 if y < 0 or c < 2 else 4 if y < long - 2 else 3)
        x, i = x + wide, i + 1
    s.paste(icing.outline(mix("ink", mat, .35), 1), 0, 0)
    for i in range(w // 7):                                                # sprinkles
        c = ("gold", "ice", "leaf", mat)[int(rnd(i, seed, 7) * 4)]
        px, py = m + 4 + i * 7 + int(rnd(i, seed, 8) * 4), m - 4 + int(rnd(i, seed, 9) * 4)
        s.set(px, py, c, 3), s.set(px + 1, py + (i % 2), c, 2)
    sweet = [("poly", [0, 5, 7, 11, 0, 17, 3, 11], "gold", 3), ("poly", [23, 5, 16, 11, 23, 17, 20, 11], "gold", 3), ("disc", [4, 4, 19, 19], mat, 3, "o"), ("line", [8, 6, 12, 11, 11, 17], "snow", 4, "2fs"), ("line", [14, 6, 16, 11, 15, 16], "snow", 4, "fs")]
    lolly = [("line", [15, 15, 22, 22], "snow", 4, "2"), ("disc", [1, 1, 18, 18], mat, 3, "o"), ("line", [9, 9, 12, 8, 13, 11, 10, 13, 6, 11, 6, 6, 11, 4, 15, 7], "snow", 5, "2fs")]
    corners(s, w, h, sweet, off=-11, which="tr bl")
    corners(s, w, h, lolly, off=-11, which="tl br")


def _frost(s, w, h, t, mat, snow, seed):
    def rail(a, k, side, long):
        sd = ord(side) + seed
        lo = -3
        if side in "blr":                                                  # needles that grow outwards
            cell, at = a // 9, a % 9
            grow = int(rnd(cell, sd) * (8 if side == "b" else 5))
            lo = -3 - max(0, grow - abs(at - 4) * 2)
        inner = 6
        if side == "t":
            cell, at = a // 8, a % 8
            grow = int(rnd(cell, sd, 3) * 8)
            inner = 5 + max(0, grow - abs(at - 3) * 2)
        if not lo <= k <= inner:
            return None
        facet = ((a + 2 * k) // 7 + (a - k) // 11) % 3 - 1
        if (a + 2 * k) % 14 == 0:
            facet = 2
        return mat, max(1, min(5, 3 + facet + _bevel(k, lo, inner, side)))
    rails(s, w, h, rail, lo=-10, hi=13)
    s.outline(mat, 0)
    cap, m = Sprite(s.w, s.h), MARGIN
    for x in range(-4, w + 4):                                             # snow lies on the upper rail
        top = -6 - round(1.5 * math.sin(x / 9 + seed) + 1.2 * math.sin(x / 4))
        low = 0 + round(1.6 * math.sin(x / 5 + 2) + 1.2 * math.sin(x / 11))
        for y in range(top, low + 1):
            cap.set(m + x, m + y, "snow", 5 if y <= top + 1 else 3 if y == low else 4)
    s.paste(cap.outline(mat, 0), 0, 0)
    shards = [("poly", [10, 22, 1, 8, 0, 3, 5, 6, 14, 18], mat, 4), ("poly", [14, 22, 7, 5, 9, 0, 13, 4, 18, 18], mat, 3), ("poly", [22, 12, 9, 3, 4, 4, 7, 9, 18, 18], mat, 3), ("line", [9, 2, 13, 14], "snow", 5, "f"), ("line", [2, 5, 9, 15], "snow", 5, "f"), ("poly", [22, 22, 10, 14, 7, 8, 14, 10, 22, 15], mat, 4)]
    corners(s, w, h, shards, off=-11, which="tl tr bl br")


def _bone(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        at = a % 12 - 5                                                    # one vertebra: a waisted drum, a thorn outwards, a joint
        drum = 5 if k in (-1, 0, 6, 7) else 4 if k in (1, 5) else 3
        if -1 <= k <= 7 and abs(at) <= drum:
            lit = side in "tl"
            level = 4 if k == (0 if lit else 6) else 1 if k in (7, 2) and lit or k in (-1, 4) and not lit else 3
            return mat, max(1, level + (at == -drum) - (at == drum) - (at > 2))
        if -7 <= k < -1 and abs(at + (k + 1) // 3) <= (1 if k > -5 else 0):
            return mat, 4 if at + (k + 1) // 3 <= 0 else 2
        if 2 <= k <= 4:
            return "blood" if t.accent == "blood" else mix(mat, "ink", .5), 1
        return None
    rails(s, w, h, rail, lo=-8)
    s.outline("ink")
    m = MARGIN
    skull = icons.big("skull", mat)
    for x in (-9, w - 15):
        s.paste(skull, m + x, m - 11)
        for i, at in enumerate((5, 6, 7, 8, 13, 14, 15, 16)):             # a light in the eyes
            if i % 4 in (1, 2):
                s.set(m + x + at + 1, m - 1, t.accent, 4), s.set(m + x + at + 1, m, t.accent, 3)
    s.paste(icons.big("bones", mat), m - 10, m + h - 14).paste(icons.big("bones", mat), m + w - 14, m + h - 14)


def _hull(s, w, h, t, mat, light, seed):
    cut = 13

    def rail(a, k, side, long):
        x, y = {"t": (a, k), "b": (a, h - 1 - k), "l": (k, a), "r": (w - 1 - k, a)}[side]
        far = min(x, w - 1 - x) + min(y, h - 1 - y)
        part = (a - cut) % 62
        lo, hi = (-4, 6) if 8 < part < 40 else (-2, 6)                     # raised and lowered hull parts
        if part in (8, 40) and k < -2:
            return None
        if far < cut - 5 or not (lo <= k <= hi or far < cut + 8):
            return None
        if far < cut - 2:
            return mat, 4 if y < h // 2 else 1
        if far < cut + 8 and k > 6:                                        # the slanted corner plate
            return mat, 1 if far > cut + 6 else 2
        if part in (0, 7, 41):
            return mat, 0
        if 1 <= k <= 3 and 12 < part < 36:
            return ("ink", 0) if k != 2 and part in (13, 35) else (light, 4 if k == 2 else 2)
        if 44 < part < 58 and 0 <= k <= 4 and part % 3:                     # vents
            return "ink", 1
        if part in (3, 4) and k in (1, 2):
            return mat, 5 if part == 3 and k == 1 else 1
        return mat, max(0, 2 + _bevel(k, lo, hi, side) + (part == 9) + (k == lo + 1 and side in "tl"))
    rails(s, w, h, rail)
    s.outline("ink")
    m = MARGIN
    stripes = Sprite(34, 5)                                               # hazard stripes on the lower rail
    for x in range(34):
        for y in range(5):
            stripes.set(x, y, *(("gold", 3 if y < 3 else 2) if (x + y) % 8 < 4 else ("ink", 1)))
    s.paste(stripes, m + w - 62, m + h - 6)
    bracket = [("poly", [1, 11, 11, 1, 22, 1, 22, 4, 13, 4, 4, 13, 4, 22, 1, 22], mat, 4), ("line", [6, 14, 14, 6], light, 4, "2f"), ("disc", [17, 1, 20, 4], mat, 5, "o"), ("disc", [1, 17, 4, 20], mat, 5, "o")]
    corners(s, w, h, bracket, off=-6)


def _gilt(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        if not -4 <= k <= 6:
            return None
        r = (k + 4) if side in "tl" else (6 - k)
        level = (3, 5, 4, 2, 1, 3, 3, 2, 4, 3, 1)[r]
        if 1 <= k <= 2 and a % 5 < 3:                                      # a string of beads
            return mat, (5 if a % 5 == 0 else 4) - (r > 5)
        if 1 <= k <= 2:
            return mat, 1
        return mat, level
    rails(s, w, h, rail)
    s.outline("ink")
    m, cloth = MARGIN, t.accent
    drape = Sprite(s.w, s.h)
    if h > 90 and w > 140:                                                 # curtains in the upper corners
        for i in range(34):
            deep = round(30 * (1 - (i / 34) ** .55)) + 3
            for j in range(deep):
                fold = (i * 2 + j) % 9
                cell = ("gold", 4 - (i % 2)) if j >= deep - 2 else (cloth, 3 if fold < 2 else 2 if fold < 6 else 1)
                drape.set(m + 7 + i, m + 7 + j, *cell), drape.set(m + w - 8 - i, m + 7 + j, *cell)
        s.paste(drape.outline("ink"), 0, 0)
        for x in (m + 5, m + w - 14):                                      # cords
            s.paste(icons.drawn([("disc", [2, 0, 6, 4], "gold", 4, "o"), ("poly", [3, 5, 5, 5, 8, 13, 0, 13], "gold", 3), ("line", [3, 8, 2, 12], "gold", 1, "f"), ("line", [5, 8, 6, 12], "gold", 1, "f")], 9, 15), x, m + 33)
    curl = [("disc", [1, 1, 13, 13], mat, 4), ("disc", [4, 4, 10, 10], mat, 1), ("disc", [5, 5, 9, 9], mat, 4, "o"), ("poly", [11, 2, 17, 0, 23, 3, 17, 5, 12, 7], mat, 4), ("poly", [2, 11, 0, 17, 3, 23, 5, 17, 7, 12], mat, 3), ("poly", [10, 10, 17, 11, 21, 17, 14, 15], mat, 3), ("poly", [10, 10, 11, 17, 17, 21, 15, 14], mat, 3), ("disc", [9, 9, 14, 14], cloth, 3, "o")]
    corners(s, w, h, curl, off=-9)


def _tome(s, w, h, t, mat, gold, seed):
    pages = "paper"

    def rail(a, k, side, long):
        if side in "br" and -7 <= k <= -2:                                 # the edges of the pages under the cover
            if a < 6 or a > long - 1 - (k < -5):
                return None
            return pages, (2, 4, 3, 4, 2, 4)[k + 7] - (rnd(a // 11, k, seed) > .7)
        lo = -4 if side in "tl" else -1
        if not lo <= k <= 6:
            return None
        if k == 3 and a % 6 < 4 and 12 < a < long - 12:                    # stitches
            return gold, 4 if side in "tl" else 3
        worn = rnd(a // 3, k, seed + ord(side)) > .92
        return mat, 2 + _bevel(k, lo, 6, side) - worn + (k == 5 and side in "br")
    rails(s, w, h, rail, over=0)
    if True:                                                               # the rounded back of the book on the left
        for y in range(-3, h + 3):
            for i, level in enumerate((1, 2, 4, 3, 3, 2)):
                band = y % 46 in (18, 19, 20, 21, 22)
                s.set(MARGIN - 8 + i, MARGIN + y, gold if band else mat, level + (not band and level < 4))
    ribbon = t.accent
    for j in range(13):                                                    # bookmark
        for i in range(7):
            if not (j > 9 and abs(i - 3) < j - 9):
                s.set(MARGIN + 34 + i, MARGIN + h - 2 + j, ribbon, 4 if i == 1 else 2 if i > 4 else 3)
    s.outline("ink")
    guard = [("poly", [0, 0, 22, 0, 18, 6, 11, 8, 8, 11, 6, 18, 0, 22], gold, 3), ("line", [3, 16, 5, 10, 10, 5, 16, 3], gold, 1, "f"), ("disc", [3, 3, 10, 10], t.accent, 3, "o"), ("dots", [5, 4, 4, 5], "snow", 5), ("dots", [17, 2, 2, 17], gold, 5)]
    corners(s, w, h, guard, off=-6)
    clasp = [("box", [1, 4, 13, 14], gold, 3), ("box", [4, 7, 7, 8], mat, 2), ("disc", [5, 8, 9, 13], t.accent, 4, "o")]
    s.paste(icons.drawn(clasp, 16, 22), MARGIN + w - 9, MARGIN + h // 2 - 10)


def _reef(s, w, h, t, mat, metal, seed):
    def rail(a, k, side, long):
        if not -3 <= k <= 5:
            return None
        r = (k + 3) if side in "tl" else (5 - k)
        turn = (a + (k if side in "tr" else -k)) % 9                       # twisted rope
        if turn == 0:
            return mat, 0
        return mat, max(1, (3, 4, 4, 3, 3, 3, 2, 2, 1)[r] + (turn in (2, 3)) - (turn > 6))
    rails(s, w, h, rail)
    s.outline("ink")
    m, coral = MARGIN, t.accent
    branch = [("line", [4, 23, 5, 15, 2, 9, 3, 5], coral, 3, "3"), ("line", [5, 15, 10, 9, 9, 3], coral, 3, "3s"), ("line", [10, 9, 16, 6, 18, 2], coral, 3, "2s"), ("line", [6, 18, 14, 14, 21, 14], coral, 3, "3s"), ("line", [14, 14, 17, 10], coral, 3, "2s"), ("line", [21, 14, 22, 11], coral, 3, "2s"), ("dots", [3, 6, 10, 4, 18, 3, 6, 13, 12, 8, 16, 14], "snow", 4)]
    corners(s, w, h, branch, off=-11, which="tl br")
    weed = [("line", [16, 22, 14, 16, 17, 11, 14, 5, 16, 1], "verdigris", 3, "2"), ("line", [21, 22, 20, 15, 22, 9, 20, 4], "verdigris", 4, "2"), ("line", [11, 22, 9, 17, 11, 12, 9, 8], "verdigris", 2, "2")]
    s.paste(icons.drawn(weed), m - 9, m + h - 14)
    s.paste(icons.big("shell"), m - 6, m + h - 14)
    fan = [("poly", [11, 0, 12, 0, 15, 8, 23, 8, 17, 13, 20, 22, 12, 17, 11, 17, 3, 22, 6, 13, 0, 8, 8, 8], "autumn", 4), ("dots", [11, 5, 11, 8, 12, 11, 8, 11, 5, 10, 15, 11, 18, 10, 9, 14, 7, 18, 14, 14, 16, 18], "gold", 5)]
    s.paste(icons.drawn(fan), m + w - 14, m - 10)
    for i, (x, y) in enumerate(((w + 3, 40), (w + 6, 33), (w + 2, 27))):
        s.paste(icons.drawn([("disc", [1, 1, 5 - i % 2, 5 - i % 2], "ice", 4, "o")], 7, 7), m + x - 3, m + y)


_DRAW = {k[1:]: v for k, v in list(globals().items()) if k[1:] in FAMILIES}


_FRAMES: dict = {}


def frame(w: int, h: int, look="neutral", fam: str = "auto", body: str = "page", seed: int = 0) -> Sprite:
    """The window: (w + 2 MARGIN) x (h + 2 MARGIN), its own corner at (MARGIN, MARGIN). body: page, deep or none (open)."""
    fam, t = family(fam, look), art.theme(look)
    key = (w, h, t.emblem, t.deep_level, fam, body, seed, tuple(tuple(art.ramp(r)) for r in (t.frame, t.deep, t.accent, t.page)))
    if key not in _FRAMES:                                                     # a menu shows the same window on many pages
        _FRAMES[key] = _frame(w, h, look, fam, t, body, seed)
    s = Sprite(w + 2 * MARGIN, h + 2 * MARGIN)
    s.px = dict(_FRAMES[key].px)
    return s


def _frame(w, h, look, fam, t, body, seed) -> Sprite:
    edge = Sprite(w + 2 * MARGIN, h + 2 * MARGIN)
    _DRAW[fam](edge, w, h, t, material(fam, look), trim(fam, look), seed + (w * 7 + h) % 13)
    s = Sprite(edge.w, edge.h)
    if body != "none":
        fill, small = surface(fam, look, body), min(w, h) < 60
        cut = 9 if fam == "hull" else 4
        for y in range(h):
            for x in range(w):
                if min(x, w - 1 - x) + min(y, h - 1 - y) >= cut:
                    cell = fill(x, y)
                    d = min(x, y)
                    if not small and (d in (8, 9) or 9 < d < 12 and (x + y) % 2) and (MARGIN + x, MARGIN + y) not in edge.px:      # the frame throws a shadow on the sheet
                        cell = cell[0], cell[1] - 1
                    s.set(MARGIN + x, MARGIN + y, *cell)
        s.px = {p: c for p, c in s.px.items() if p in edge.px or _held(p, w, h, edge)}
    return s.paste(edge, 0, 0)


def _held(p, w, h, edge) -> bool:
    """Body cells outside the drawn rail are dropped, or the sheet would look out from behind a chipped stone."""
    x, y = p[0] - MARGIN, p[1] - MARGIN
    d = min(x, y, w - 1 - x, h - 1 - y)
    if d >= INSET:
        return True
    step = (1, 0) if x == d else (-1, 0) if w - 1 - x == d else (0, 1) if y == d else (0, -1)
    return any((p[0] - step[0] * i, p[1] - step[1] * i) in edge.px for i in range(1, d + 8))


def window(w: int, h: int, look="neutral", fam="auto", body="page") -> Sprite:
    """The same, cut to exactly w x h."""
    big, s = frame(w, h, look, fam, body), Sprite(w, h)
    s.px = {(x - MARGIN, y - MARGIN): c for (x, y), c in big.px.items() if 0 <= x - MARGIN < w and 0 <= y - MARGIN < h}
    return s


# ---- signs ----------------------------------------------------------------------------------
SIGN_H = 25


@_remember
def sign(text: str, look="neutral", fam="auto", emblem: str | None = "", room: int = 400, ramp: str | None = None) -> Sprite:
    """The title plate with the text on it, 25 px high (put it 8 px above the window edge). emblem "" = the one of the theme, None = no emblem.
    Text wider than `room` is written with the small letters."""
    fam, t = family(fam, look), art.theme(look)
    mat, metal = material(fam, look), trim(fam, look)
    emblem = t.emblem if emblem == "" else emblem
    large = icons.can_write(text) and icons.title_width(text) + 26 + (22 if emblem else 0) <= room
    wide = icons.title_width(text) if large else art.text_width(text) + 2
    pad, left = 13, 20 if emblem else 0
    w = wide + 2 * pad + left + (wide + left) % 2
    s = Sprite(w, SIGN_H)
    top, low = 4, SIGN_H - 2                                             # the plate lies between these rows, the crest may stand above
    paint, cloth = {"timber": mat, "bough": mat, "scroll": t.accent, "ruin": mat, "iron": mat, "brass": mat, "lacquer": t.accent, "candy": "snow", "frost": mat, "bone": mix("wood", mat, .2), "hull": mat, "gilt": t.accent, "tome": t.accent, "reef": "wood"}[fam], fam in ("scroll", "gilt", "tome")
    base = {"candy": 5, "frost": 2, "hull": 1, "ruin": 1, "iron": 1, "brass": 1, "timber": 2, "lacquer": 1}.get(fam, 2 if not cloth else 1)
    for y in range(top, low + 1):
        v = y - top
        high = low - top
        for x in range(w):
            e = min(x, w - 1 - x)
            if cloth:                                                     # a ribbon: tails left and right behind the front
                if e < 8:
                    if v < 4 or e < 4 - abs(v - (high + 4) / 2) * .55:
                        continue
                    s.set(x, y, paint, 0 if e > 5 else 1 if v > 5 else 2)
                    continue
                if v > high - 3:
                    continue
                s.set(x, y, metal if v in (1, high - 4) else paint, (4 if v == 1 else 2) if v in (1, high - 4) else base + (v < 4) + ((x // 5 + v // 3) % 4 == 0 and v > 3) * 0)
                continue
            shape = {"timber": lambda: e >= (int(rnd(v // 3, x > 9, 3) * 4)), "bough": lambda: e >= (int(rnd(v // 4, x > 9, 6) * 4)), "reef": lambda: e >= (int(rnd(v // 4, x > 9, 8) * 5)), "bone": lambda: e >= (int(rnd(v // 3, x > 9, 5) * 5)),
                     "hull": lambda: e + min(v, high - v) >= 7, "iron": lambda: e >= abs(v - high / 2) * .7, "candy": lambda: e + min(v, high - v) * 1.4 >= 5, "brass": lambda: e + min(v, high - v) >= 4, "frost": lambda: e >= (v * 3 % 5) * (v > 2),
                     "ruin": lambda: e + min(v, high - v) >= 2 + (rnd(v // 3, x > 9) > .6) * 2, "lacquer": lambda: e >= 2 or 3 < v < high - 3}[fam]()
            if not shape:
                continue
            level = base + (v < 2) - (v > high - 3)
            if fam in ("timber", "bough", "reef", "bone") and v % 5 == 3 and rnd(x // 8, v, 2) > .3:
                level -= 1
            if fam == "candy" and v > high - 5:
                level = 4 if v < high - 2 else 3
            if fam == "ruin" and rnd(x, v, 4) > .95:
                level += 1
            rim = fam in ("iron", "brass", "hull", "lacquer") and (v in (2, high - 2) and 5 < e)
            s.set(x, y, metal if rim else paint, (4 if v == 2 else 2) if rim else max(0, level))
    s.outline("ink")
    nail = Sprite(5, 5).text([".54.", "5432", "4321", ".21."], 0, 0, [metal if fam not in ("candy", "frost", "ruin") else "gold"])
    if not cloth and fam not in ("bough", "candy", "ruin", "frost"):
        for x in (6, w - 10):
            s.paste(nail, x, top + (low - top) // 2 - 1)
    if fam == "timber":                                                    # chains up to the beam
        for x in (13, w - 16):
            s.paste(Sprite(5, 6).text([".43.", "4..2", ".32.", "4..2"], 0, 0, ["steel"]).outline("ink"), x, 0)
    if fam in ("bough", "ruin"):
        foliage(s, 5, SIGN_H - 6, 6, "moss" if fam == "ruin" else mix("leaf", t.deep, .1), 3, 9, 7, t.accent if fam == "bough" else None)
        foliage(s, w - 6, 8, 6, "moss" if fam == "ruin" else mix("leaf", t.deep, .1), 5, 9, 7, None)
    if emblem:
        s.paste(icons.big(emblem), pad - 6, 1)
    x = pad + left
    colour = ramp or {"candy": t.accent, "frost": "snow", "scroll": "straw", "hull": t.accent, "brass": "gold", "bone": "bone", "ruin": "linen" if _chroma(mat) < 40 else "gold"}.get(fam, "gold")
    if large:
        s.paste(icons.title(text, colour), x, -2 + (0 if not cloth else -2) + 0)
    else:
        art.write(s, x + 1, top + 6 - cloth, text, colour if fam != "candy" else t.accent, 4 if fam != "candy" else 1, ("ink", 0) if fam != "candy" else None)
    return s


# ---- buttons -------------------------------------------------------------------------------
@_remember
def button(w: int, h: int, look="neutral", fam="auto", state="normal", ramp: str | None = None, rich=True, beat: int = 0) -> Sprite:
    """A push button with a thick lower lip. rich: ends of up to 9 px with nails, gems or arrows; otherwise corners stay within 4 px.
    beat 0..5 is the frame of the hover animation. Ordinary buttons take the material, `ramp` gives another face."""
    if state not in ("normal", "hover", "pressed", "disabled"):
        raise ValueError(f"unknown button state {state!r}")
    fam, t = family(fam, look), art.theme(look)
    mat, metal = material(fam, look), trim(fam, look)
    off, hot, down = state == "disabled", state == "hover", state == "pressed"
    own = {"timber": mat, "bough": mix("wood", t.accent, .45), "scroll": mat, "ruin": mat, "iron": mat, "brass": mat, "lacquer": t.accent, "candy": t.accent, "frost": mat, "bone": mix("wood", "ink", .25), "hull": mix(t.deep, "steel", .5), "gilt": t.accent, "tome": t.accent, "reef": mix("wood", t.frame, .25)}[fam]
    face = "ink" if off else ramp or (own if not hot else mix(own, t.accent if fam not in ("iron", "ruin") else metal, .35))
    rim = "ink" if off else metal
    base = 2 if off else {"normal": 2, "hover": 3, "pressed": 1}[state]
    if fam in ("ruin", "iron", "frost", "hull") and not off and not ramp:
        base = max(1, base - (fam != "frost")) + (fam == "hull" and hot)
    if not off:
        base = art.readable(face, base, 4.5 if hot else 5.5)                  # the game writes white words on it
    cut = {"candy": 4, "hull": 3, "brass": 3, "frost": 2, "lacquer": 0, "iron": 2, "gilt": 2, "ruin": 1}.get(fam, 1)
    lip = 0 if down else 3 if h >= 16 else 1
    s = Sprite(w, h)
    for y in range(h):
        for x in range(w):
            e, low = min(x, w - 1 - x), h - 1 - y
            c = min(y, low)
            if fam == "candy":
                if e < (4, 2, 1, 1)[min(c, 3)] and c < 4:
                    continue
            elif e + c < cut:
                continue
            if fam in ("timber", "bough", "reef") and rich and e == 0 and rnd(y // 3, x > 3, 2) > .5:
                continue
            level = base
            if y <= 1 and not down:
                level += 1
            elif low < lip:
                level = max(0, base - 2 + (low == lip - 1) * 0)
            elif low == lip:
                level -= 1
            elif down and y <= 2:
                level -= 1
            if e == 0 and c > 0:
                level += (x == 0) - (x > 0)
            if fam in ("timber", "bough", "reef", "bone") and y in (6, 11) and not off:
                level -= 1
            if fam == "frost" and y == 4:
                level += 1
            if fam == "candy" and y in (2, 3) and 3 < e:
                level = 5 if not off else 3
            name = face
            if fam in ("gilt", "lacquer", "tome", "brass", "hull") and (y == 2 or low == lip + 1) and e >= 2 or fam in ("gilt", "lacquer", "tome", "brass", "hull") and e == 2 and 2 <= y <= h - 2 - lip:
                name, level = rim, (4 if hot else 3) - (low == lip + 1) - (off * 1)
            if fam == "scroll" and (y == 2 or low == lip + 1) and e >= 3:
                name, level = rim, 3 + hot
            s.set(x, y, name, max(0, level))
    if fam == "frost" and not off:                                         # snow on the upper edge
        for x in range(1, w - 1):
            s.set(x, 0, "snow", 5), s.set(x, 1, "snow", 4)
    if fam == "ruin" and not off and rich:
        for x, y in ((1, 0), (2, 0), (3, 0), (1, 1), (2, 1), (1, 2), (w - 2, h - 5), (w - 3, h - 4), (w - 2, h - 4), (w - 4, h - 4)):
            s.set(x, y, "moss", 4 if y < 1 else 3)
    ring = Sprite(w, h)                                                    # the ink line lies inside the size of the button
    for (x, y) in s.px:
        if any((x + a, y + b) not in s.px for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            ring.set(x, y, "ink" if not hot else t.accent if fam != "candy" else "gold", 0 if not hot else (4, 5, 5, 4, 3, 3)[beat % 6])
    s.paste(ring, 0, 0)
    if rich and w >= 30 and h >= 16:
        shift = (0, 1, 1, 1, 0, 0)[beat % 6] if hot else 0
        mid = (h - lip) // 2 + down
        if hot:                                                            # a pair of arrows points at the label
            arrow = [("5...", "54..", "543.", "5432", "543.", "54..", "5..."), ("...5", "..54", ".543", "5432", ".432", "..32", "...2")]
            s.paste(Sprite(6, 9).text(arrow[0], 1, 1, ["gold"]).outline("ink"), 2 + shift, mid - 4).paste(Sprite(6, 9).text(arrow[1], 1, 1, ["gold"]).outline("ink"), w - 8 - shift, mid - 4)
        else:
            stud = {"timber": ([".54.", "5432", "4321", ".21."], "steel"), "bough": ([".5.4.", "54344", ".3a3.", "44333", ".3.2."], t.accent), "scroll": ([".54.", "5432", "4321", ".21."], metal), "ruin": (["2222", "2...", "2.33", "2.3."], mat), "iron": ([".54.", "5432", "4321", ".21."], mat), "brass": ([".54.", "5113", "4312", ".21."], mat),
                    "lacquer": (["4444", "4..4", "4.44", "4..."], metal), "candy": ([".5.", "5..", "..."], "snow"), "frost": (["..5..", ".454.", "55455", ".454.", "..5.."], "snow"), "bone": (["44.", "443", ".33"], "bone"), "hull": (["54", "54", "43", "43", "32"], metal), "gilt": (["..5..", ".543.", "54332", ".332.", "..2.."], metal), "tome": (["..5..", ".543.", "54332", ".332.", "..2.."], metal), "reef": ([".5.4.", "54543", "45434", ".444.", "..3.."], "petal")}[fam]
            rows, colour = stud
            one = Sprite(len(rows[0]), len(rows)).text(rows, 0, 0, ["ink" if off else colour, "gold"])
            y = mid - len(rows) // 2
            s.paste(one, 5, y).paste(one, w - 5 - one.w, y)
    return s


def button_meta(w: int = 200, h: int = 20, side: int = 10, frames: int = 1, ticks: int = 3) -> dict:
    """The .mcmeta of a button sprite; several frames lie below each other."""
    out = art.sprite_meta(w, h, {"left": side, "right": side, "top": 6, "bottom": 6})
    if frames > 1:
        out["animation"] = {"frametime": ticks, "width": w, "height": h}
    return out


# ---- slots, tiles, bars -------------------------------------------------------------------
RARITY = {"common": "silver", "uncommon": "leaf", "rare": "ice", "epic": "violet", "legendary": "gold", "mythic": "blood"}


@_remember
def slot(look="neutral", fam="auto", state="normal", size: int = 18, surface="page") -> Sprite:
    """An item well cut into the material. state: normal, accent, chosen, locked, or a rarity name for a coloured rim and glow."""
    fam, t = family(fam, look), art.theme(look)
    mat, metal = material(fam, look), trim(fam, look)
    if state not in ("normal", "accent", "chosen", "locked", *RARITY):
        raise ValueError(f"unknown slot state {state!r}; use normal, accent, chosen, locked, {', '.join(RARITY)}")
    rare = RARITY.get(state)
    cut = {"candy": 3, "hull": 3, "frost": 2, "brass": 2, "gilt": 2, "reef": 2, "bone": 1, "timber": 0, "ruin": 1}.get(fam, 1)
    light = surface == "page"
    rim = {"timber": mat, "bough": mat, "scroll": t.page, "ruin": mat, "iron": mat, "brass": mat, "lacquer": metal, "candy": t.accent, "frost": mat, "bone": mat, "hull": mat, "gilt": mat, "tome": metal, "reef": mat}[fam]
    well = mix("ink", deep(fam, look), .55) if not light else mix(t.page, rim, .35) if fam in ("scroll", "tome") else mix("ink", rim, .45)
    inner = 2 if light and fam in ("scroll", "tome") else 1 if not light else 2
    if fam == "candy":
        well, inner = "petal", 4
    if state == "accent":
        well, inner = mix("ink", t.accent, .7), 2
    if rare:
        well, inner = mix("ink", rare, .5), 2
    if state == "locked":
        well, inner = "ink", 2
    line = rare or ("gold" if state == "chosen" else "ink" if state == "locked" else rim)
    s = Sprite(size, size)
    for y in range(size):
        for x in range(size):
            r, b = size - 1 - x, size - 1 - y
            corner = min(x, r) + min(y, b)
            if corner < cut - 1:
                continue
            if x == 0 or y == 0 or r == 0 or b == 0 or corner < cut:
                shade = (1 if x == 0 or y == 0 else 3) if not (rare or state == "chosen") else (4 if x == 0 or y == 0 else 3)
                s.set(x, y, line, shade)
            elif x == 1 or y == 1:
                s.set(x, y, well, max(0, inner - (1 if not rare else 0)))
            else:
                glow = rare and (r + b < 13)                                # rarity light in the lower right
                s.set(x, y, well, inner + (1 if glow and (r + b < 9 or (x + y) % 2) else 0))
    if rare or state == "chosen":
        for x, y in ((0, 0), (size - 3, 0), (0, size - 3), (size - 3, size - 3)):
            for i in range(3):
                for j in range(3):
                    if (x + i, y + j) in s.px and (x + i in (0, size - 1) or y + j in (0, size - 1)):
                        s.set(x + i, y + j, line, 5)
    if state == "locked":
        s.paste(icons.medium("lock"), (size - 11) // 2, (size - 11) // 2)
    return s


@_remember
def tile(w: int, h: int, look="neutral", fam="auto", face="page", mark: str | None = None) -> Sprite:
    """A card, tab or small panel: two pixels of material around a sheet, a fitting on each corner.
    face: page, deep, accent, chosen, locked. mark = ramp of the rim, for example of a rarity."""
    fam, t = family(fam, look), art.theme(look)
    mat, metal = material(fam, look), trim(fam, look)
    if face not in ("page", "deep", "accent", "chosen", "locked"):
        raise ValueError(f"unknown card look {face!r}; use page, deep, accent, chosen or locked")
    night = (deep(fam, look), min(5, t.deep_level + 1))
    dark = BODY[fam] == "deep"
    fill = {"page": (t.page, 5), "deep": night, "accent": (t.accent, 1), "chosen": night if dark else (t.page, 5), "locked": ("ink", 1)}[face]
    rim = mark or {"chosen": "gold", "locked": "ink"}.get(face) or {"candy": t.accent, "tome": metal, "scroll": mat, "lacquer": metal, "hull": mat}.get(fam, mat)
    cut = {"hull": 5, "candy": 4, "scroll": 1, "gilt": 4, "frost": 3, "brass": 3, "lacquer": 2, "timber": 0}.get(fam, 2)
    s = Sprite(w, h)
    for y in range(h):
        for x in range(w):
            r, b = w - 1 - x, h - 1 - y
            corner, d = min(x, r) + min(y, b), min(x, y, r, b)
            if fam == "gilt" and min(x, r) < 4 and min(y, b) < 4:
                if min(x, r) + min(y, b) < 3:
                    continue
                corner = 3 if corner < 4 else 9
            if corner < cut:
                continue
            near = min(d, corner - cut) if cut and fam != "gilt" else d if corner != 3 else 0
            lit = min(x, y) <= min(r, b)
            if near == 0:
                s.set(x, y, "ink", 0)
            elif near == 1:
                s.set(x, y, rim, 4 if lit else 2)
            elif near == 2:
                s.set(x, y, rim, 3 if lit else 1)
            elif near == 3:
                s.set(x, y, fill[0], max(0, fill[1] - 1) if lit else fill[1])
            else:
                s.set(x, y, *fill)
    if min(w, h) >= 20:
        bit, colour = {"timber": (["554", "543", "432"], "steel"), "bough": (["..44", ".443", "4433", "33.."], "leaf"), "ruin": (["4443", "433.", "43..", "3..."], "moss"), "iron": (["554", "543", "432"], mat), "brass": (["554", "513", "432"], mat), "hull": (["444", "4..", "4.."], metal), "bone": (["554", "544", "443"], "bone"), "gilt": ([".4.", "454", ".4."], mat),
                       "tome": (["444", "44.", "4.."], metal), "lacquer": (["444", "4.4", "444"], metal), "frost": (["5.5", ".5.", "5.5"], "snow"), "candy": ([".5.", "5..", "..."], "snow"), "reef": ([".54", "543", "43."], t.accent), "scroll": (["332", "32.", "2.."], mat)}[fam]
        for fx in (0, 1):
            for fy in (0, 1):
                if fam == "candy" and (fx or fy):
                    continue
                for j, row in enumerate(bit):
                    for i, c in enumerate(row):
                        if c != ".":
                            x, y = 1 + cut // 2 + i, 1 + cut // 2 + j
                            s.set(w - 1 - x if fx else x, h - 1 - y if fy else y, colour if face != "locked" else "ink", int(c) - (fx and fy) - (face == "locked"))
    return s


def tab(w: int, h: int, look="neutral", fam="auto", chosen=False, body=None) -> Sprite:
    """A rider on top of a page; the chosen one is open below and joins the page."""
    fam, t = family(fam, look), art.theme(look)
    fill = surface(fam, look, body or BODY[fam])
    mat = material(fam, look) if fam not in ("tome", "lacquer") else trim(fam, look)
    s = Sprite(w, h)
    top = 0 if chosen else 2
    for y in range(top, h):
        for x in range(w):
            e = min(x, w - 1 - x)
            if e + (y - top) < 3:
                continue
            if e == 0 or y == top or e + (y - top) == 3:
                s.set(x, y, "ink", 0)
            elif e == 1 or y == top + 1 or e + (y - top) == 4:
                s.set(x, y, mat, 4 if x < w // 2 or y == top + 1 else 2)
            else:
                name, level = fill(x + 20, y + 20)
                s.set(x, y, name, level if chosen else max(0, level - 1))
    return s


def bar(w: int, h: int, fill: float, look="neutral", fam="auto", ramp: str = "blood", marks: int = 0) -> Sprite:
    """A gauge as a glass tube between two fittings; the liquid has a bright surface and bubbles."""
    fam, t = family(fam, look), art.theme(look)
    mat, metal = material(fam, look), trim(fam, look)
    s, inner = Sprite(w, h), w - 8
    full = max(1 if fill > 0 else 0, min(inner, round(inner * fill)))
    for y in range(h):
        for x in range(w):
            e, c = min(x, w - 1 - x), min(y, h - 1 - y)
            if e < 4:                                                      # end caps
                if e + c < 1:
                    continue
                s.set(x, y, "ink", 0) if e == 0 or c == 0 or e == 3 else s.set(x, y, mat, (4 if y < h // 2 else 2) + (y == 1) - (x > w // 2))
                continue
            if c == 0:
                s.set(x, y, "ink", 0)
                continue
            i, row = x - 4, y - 1
            if i < full:
                level = 5 if row == 0 and h > 6 else 4 if row <= 1 else 2 if y == h - 2 else 3
                if i == full - 1 and full < inner:
                    level = 5
                elif rnd(i, y, 3) > .94:
                    level += 1
                s.set(x, y, ramp, min(5, level))
            else:
                s.set(x, y, "ink", 2 if row else 1)
            if marks and i and i % max(1, inner // marks) == 0 and i < inner - 2:
                s.set(x, y, "ink", 0 if y > h // 3 else 1)
    return s


def tooltip(look="neutral", fam="auto") -> tuple[Image.Image, Image.Image, dict]:
    """Background, frame and .mcmeta for tooltip_style. The game draws both 12 px beyond the text box, nine-sliced."""
    fam, t, size = family(fam, look), art.theme(look), 64
    back, front, night, a, b = Sprite(size, size), Sprite(size, size), deep(fam, look), 7, size - 8
    full = tile(b - a + 5, b - a + 5, look, fam, "deep")
    for (x, y), (r, l, _) in full.px.items():
        if r != night:
            front.set(x + a - 2, y + a - 2, r, l)
        back.set(x + a - 2, y + a - 2, night, t.deep_level if y < 14 or t.deep_level == 0 else max(0, t.deep_level - 1))
    front.paste(icons.medium(t.emblem), 1, 1)
    return _alpha(back.image(), 246), front.image(), art.sprite_meta(size, size, 18)


def _alpha(im, value):
    im.putalpha(im.getchannel("A").point(lambda v: value if v else 0))
    return im


# ---- look at a family ---------------------------------------------------------------------
def sheet(fam: str = "timber", look=None, scale: int = 3) -> Image.Image:
    look = look or SAMPLES[fam]
    t, body = art.theme(look), BODY[fam]
    out = Sprite(430, 236)
    out.paste(frame(250, 170, look, fam, body), 4, 8)
    plate = sign("Cửa Hàng", look, fam, room=230)
    out.paste(plate, 4 + MARGIN + 125 - plate.w // 2, 8 + MARGIN - 9)
    x0, y0 = 4 + MARGIN + 14, 8 + MARGIN + 26
    for i in range(7):
        for j in range(2):
            out.paste(slot(look, fam, (("normal",) * 4 + ("accent", "chosen", "locked"))[i] if j == 0 else ("common", "uncommon", "rare", "epic", "legendary", "mythic", "normal")[i], surface=body), x0 + 19 * i, y0 + 19 * j)
    for i, face in enumerate((body, "accent", "chosen", "locked")):
        out.paste(tile(46, 40, look, fam, face), x0 + 50 * i, y0 + 46).paste(icons.big(("chest", "map", t.emblem, "potion")[i]), x0 + 50 * i + 11, y0 + 53)
    for i, state in enumerate(("normal", "hover")):
        b = button(96, 20, look, fam, state)
        art.write(b, 48, 5, ("Back to game", "Tiếp tục")[i], "paper", 5, ("ink", 0), "centre")
        out.paste(b, x0 + 104 * i, y0 + 96)
    out.paste(bar(90, 10, .7, look, fam, "blood"), x0 + 140, y0 + 4).paste(bar(90, 10, .4, look, fam, "ice", 5), x0 + 140, y0 + 18)
    out.paste(frame(86, 60, look, fam, "deep" if body == "page" else "page"), 296, 8)
    for i, state in enumerate(("normal", "hover", "pressed", "disabled")):
        out.paste(button(120, 20, look, fam, state), 296, 100 + 24 * i)
    for i in range(3):
        out.paste(tab(34, 20, look, fam, i == 0), 296 + 36 * i, 204)
    page = Image.new("RGBA", (out.w, out.h), (74, 92, 88, 255))
    page.alpha_composite(out.image())
    return page.resize((out.w * scale, out.h * scale), Image.NEAREST)


# Looks for the sheets; the colours are those of the settings in mckit_presets.py.
SAMPLES = {"timber": "autumn", "bough": "spring", "scroll": "pirate", "ruin": {"base": "jungle", "frame": "verdigris", "deep": "moss", "accent": "gold"}, "iron": "infernal", "brass": {"base": "desert", "deep": "wood", "accent": "autumn", "page": "linen", "emblem": "star"},
           "lacquer": {"base": "royal", "deep": "burgundy", "accent": "blood", "page": "paper", "emblem": "blossom"}, "candy": {"base": "spring", "deep": "violet", "emblem": "star"}, "frost": "winter", "bone": "undead", "hull": "tech", "gilt": "royal", "tome": "arcane",
           "reef": {"base": "summer", "frame": "verdigris", "deep": "#123E63", "emblem": "wave"}}


def overview(scale: int = 2) -> Image.Image:
    cols, w, h = 4, 196, 136
    page = Image.new("RGBA", (cols * w, -(-len(FAMILIES) // cols) * h), (74, 92, 88, 255))
    for i, fam in enumerate(FAMILIES):
        look = SAMPLES[fam]
        s = frame(166, 106, look, fam, BODY[fam])
        plate = sign(fam.title(), look, fam, room=150)
        s.paste(plate, s.w // 2 - plate.w // 2, 3)
        page.alpha_composite(s.image(), (i % cols * w + 3, i // cols * h + 3))
    return page.resize((page.width * scale, page.height * scale), Image.NEAREST)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="families and the settings that use them")
    a = sub.add_parser("sheet", help="every part of one family")
    a.add_argument("out"), a.add_argument("--family", default="timber"), a.add_argument("--theme", help="name or JSON"), a.add_argument("--scale", type=int, default=3)
    b = sub.add_parser("all", help="one window of each family")
    b.add_argument("out"), b.add_argument("--scale", type=int, default=2)
    v = p.parse_args(argv)
    try:
        if v.command == "list":
            for f in FAMILIES:
                print(f"{f:8} {ABOUT[f]}; settings: {', '.join(k for k, x in SETTINGS.items() if x == f)}")
            return 0
        look = json.loads(v.theme) if v.command == "sheet" and (v.theme or "").startswith("{") else getattr(v, "theme", None)
        (sheet(family(v.family), look, v.scale) if v.command == "sheet" else overview(v.scale)).save(v.out)
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(v.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

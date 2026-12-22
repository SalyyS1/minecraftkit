#!/usr/bin/env python3
"""Pixel-art functions shared by pack_kit.py and dialog_kit.py: colour ramps, panels, buttons, a pixel font, icons.

    python pack_art.py sheet out.png --theme spring      # look at every widget of a theme, enlarged
    python pack_art.py ramp "#D9662B"                    # six hue-shifted steps from one colour

Everything is drawn from six-step ramps (0 darkest .. 5 lightest), light from the top left, one ink outline.
A ramp is a name from RAMPS or any "#RRGGBB"; the latter is turned into a ramp by make_ramp().
Needs Pillow. No picture is read from disk and nothing comes from the game.
"""
from __future__ import annotations

import argparse
import json
import math
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

import pixel_font  # noqa: E402

_NAMED = {
    "petal": "5a2347 943a68 cf6590 f29bb2 ffc8cf fff1ea", "leaf": "1f3b37 2f5f45 4f8a50 7fb069 b4d67c e8f4ac",
    "teal": "12304f 14586f 17808c 1fa7a0 62d3b6 c8f7dd", "sand": "6e4038 a06a4a cb9b63 eac286 fadfa9 fffbe0",
    "coral": "5e1f3d 9c3247 d9525a f47f6b ffb08c ffdcb8", "autumn": "4a1a2e 7e2a2c b2432a d9662b f0934a ffc47c",
    "gold": "6b3a22 9f5c22 d08a26 f2b134 ffd968 fff6b8", "ice": "24407f 3b68ae 5890cf 7fb7e6 b6e0f6 f1fcff",
    "night": "11132b 1a2347 26365e 3d5488 6280b5 98b2d9", "wood": "2b1a26 4a2c2f 6f4639 966649 bb8e60 dfb987",
    "paper": "5b4353 91716b bf9d87 e0c8a9 f3e3c7 fff8ec", "ink": "0f0c15 1e1a24 342d3d 51475a 776b80 a79bac",
    "snow": "5f77a8 809bc6 a3bddd c2d7eb deedf9 ffffff", "straw": "6d4524 98682e c39240 e0b75b f2d583 fff3c0",
    "silver": "2c3047 4a5272 7a86a6 a9b6cc d6e0ea ffffff", "steel": "1f2238 353d5c 56638a 8291b4 b4c3d8 e8f1f8",
    "violet": "2a1a4e 4a2d84 7549bd a279e0 cfb0f5 f5e8ff", "blood": "3a0f22 6b1a2c a52a34 d9443f f4836a ffd0ac",
    "bone": "3d2f3a 6f5a56 a68f75 d6c39a efe3bf fffbe6", "burgundy": "220e1c 431629 641e30 87303a ad4745 cf6d55", "brass": "3a2226 6a4028 9c6a30 c9983f e8c866 fbeeb0",
    "verdigris": "14302f 205049 2f7463 4c9b80 86c6a2 d0efc8", "obsidian": "0c0913 1a142b 2f244a 4c3b70 73609a a08cc0", "moss": "1a2620 2f4429 4a6632 6f8d3e a2b85a d9dd92",
    "magma": "2a0d18 5c1420 a82a1c ea5a1e ffa53a ffee9a", "neon": "0b2140 0f4c74 1487b0 25c6da 7cf0ea e4fffb", "royal": "141440 23286e 344aa8 5277d6 8fb2f0 dcebff", "linen": "4c3f42 7f6d62 b09a80 d8c6a4 efe5cb fffaea",
    "pumpkin": "3a1a10 74330f b4540f ee7f1e ffb14e ffe2ab",
}
RAMPS: dict[str, list[tuple[int, int, int]]] = {k: [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in v.split()] for k, v in _NAMED.items()}


# ---- colour ------------------------------------------------------------------------------------------------
def _oklab(rgb):
    r, g, b = (((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10.3 else c / 255 / 12.92 for c in rgb)
    l, m, s = (0.4122 * r + 0.5363 * g + 0.0514 * b) ** (1 / 3), (0.2119 * r + 0.6807 * g + 0.1074 * b) ** (1 / 3), (0.0883 * r + 0.2817 * g + 0.63 * b) ** (1 / 3)
    return 0.2105 * l + 0.7936 * m - 0.0041 * s, 1.978 * l - 2.4286 * m + 0.4506 * s, 0.026 * l + 0.7828 * m - 0.8087 * s


def _rgb(lab):
    lum, a, b = lab
    l, m, s = (lum + 0.3963 * a + 0.2158 * b) ** 3, (lum - 0.1056 * a - 0.0639 * b) ** 3, (lum - 0.0895 * a - 1.2915 * b) ** 3
    linear = 4.0767 * l - 3.3077 * m + 0.231 * s, -1.2684 * l + 2.6098 * m - 0.3413 * s, -0.0042 * l - 0.7034 * m + 1.7076 * s
    return tuple(max(0, min(255, round(255 * (12.92 * c if c <= 0.0031 else 1.055 * c ** (1 / 2.4) - 0.055)))) for c in linear)


def make_ramp(colour: str) -> list[tuple[int, int, int]]:
    """Six steps around one colour, each clearly lighter than the one before. The colour itself is step 3; a very light one is step 4 or 5.
    Shadows turn towards blue-violet, those of orange and yellow towards brown, lights towards yellow.
    Dark colours climb in small steps and keep their colour: a dark red must not end in pink."""
    text = colour.lstrip("#")
    if len(text) != 6 or any(c not in "0123456789abcdefABCDEF" for c in text):
        raise ValueError(f"{colour!r} is not a #RRGGBB colour")
    given = tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    lum, a, b = _oklab(given)
    chroma, hue = math.hypot(a, b), math.atan2(b, a)
    at = 3 if lum <= 0.855 else 4 if lum <= 0.925 else 5                       # no room above a very light colour: it moves up, and step 3 is made
    lum -= {3: 0, 4: 0.075, 5: 0.135}[at]
    turn_to = lambda goal, share: hue + ((goal - hue + math.pi) % (2 * math.pi) - math.pi) * share
    colour_at = lambda light, strong, angle: _rgb((light, chroma * strong * math.cos(angle), chroma * strong * math.sin(angle)))
    degrees = math.degrees(hue)
    warm = max(0.0, min(1.0, (degrees - 26) / 14, (130 - degrees) / 15))       # 1 for orange and yellow, 0 for red and green
    mixed = lambda usual, special: usual + (special - usual) * warm
    steps = []
    for light, strong, turn, brown, to_brown in ((0.40, 0.75, 0.34, 0.45, 0.9), (0.58, 0.92, 0.22, 0.68, 0.75), (0.79, 1.03, 0.09, 0.93, 0.4)):
        angle = hue + mixed(turn_to(-1.2, turn) - hue, turn_to(0.87, to_brown) - hue)
        steps.append(colour_at(lum * light, mixed(strong, brown), angle))
    steps.append(given if at == 3 else colour_at(lum, 1, hue))
    last = lum
    for share, floor, slope, strong, turn, to_yellow in ((0.36, 0.05, 0.24, 0.88, 0.07, 0.25), (0.8, 0.10, 0.44, 0.42, 0.16, 0.5)):
        wish = (0.98 - lum) * share
        rise = min(wish, floor + slope * lum)
        kept = strong + (1 - strong) * (1 - rise / max(wish, 1e-6)) * 1.15     # held back in light: keep the colour instead
        last = max(lum + rise, min(last + 0.065, 0.995))
        steps.append(colour_at(last, kept, turn_to(1.75, mixed(turn, to_yellow))))
    if at > 3:
        steps[at] = given
    return steps


_MADE: dict[str, list[tuple[int, int, int]]] = {}


def ramp(name: str) -> list[tuple[int, int, int]]:
    """Six colours of a ramp name, of "#RRGGBB" (a ramp is made), or of "=#RRGGBB" (that one colour on every step)."""
    if name in RAMPS:
        return RAMPS[name]
    if name not in _MADE:
        if name.startswith("=#"):
            _MADE[name] = [tuple(int(name[i:i + 2], 16) for i in (2, 4, 6))] * 6
        elif name.startswith("#"):
            _MADE[name] = make_ramp(name)
        else:
            raise ValueError(f"unknown ramp {name!r}; use one of {', '.join(sorted(RAMPS))} or #RRGGBB")
    return _MADE[name]


_BUILT_IN = {}
NEWER = {"pumpkin", "shirt"}                       # came later: a description that already uses the name for something of its own stays right


def _free(kind: str, name: str, table):
    """Names of the kit stay what they are; names you added may be replaced."""
    if name in _BUILT_IN.setdefault(kind, frozenset(table) - NEWER):
        raise ValueError(f"{kind} {name!r} is part of the kit; choose another name")
    if not name.replace("_", "").isalnum() or name != name.lower():
        raise ValueError(f"{kind} name {name!r}: use a-z 0-9 _")


def add_ramp(name: str, colours) -> None:
    """A ramp of your own: one "#RRGGBB", or six from dark to light."""
    _free("ramp", name, RAMPS)
    if isinstance(colours, str):
        RAMPS[name] = make_ramp(colours)
        return
    if len(colours) != 6:
        raise ValueError(f"ramp {name!r} needs one colour or exactly six from dark to light, got {len(colours)}")
    RAMPS[name] = [ramp("=#" + c.lstrip("#"))[0] for c in colours]


def rgba(name: str, level: float, alpha: int = 255) -> tuple[int, int, int, int]:
    return (*ramp(name)[max(0, min(5, int(round(level))))], alpha)


def hexcode(name: str, level: int = 3) -> str:
    return "#%02X%02X%02X" % ramp(name)[level]


# ---- sprites -----------------------------------------------------------------------------------------------
GROUPS = ("012345", "abcdef", "ABCDEF", "uvwxyz")


class Sprite:
    """Cells by (x, y), y down. A cell is (ramp, level, thickness); thickness only matters when it becomes a 3D model."""

    def __init__(self, w=16, h=16):
        self.w, self.h, self.px = w, h, {}

    def set(self, x, y, name, level, depth=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[x, y] = (name, max(0, min(5, int(round(level)))), depth)
        return self

    def clear(self, x, y):
        self.px.pop((x, y), None)

    def rect(self, x, y, w, h, name, level):
        for i in range(w):
            for j in range(h):
                self.set(x + i, y + j, name, level)
        return self

    def text(self, rows, x, y, ramps, depth=1.0, mirror=False):
        """Stamp a drawing. 0-5 use the first ramp, a-f the second, A-F the third, u-z the fourth. '.' is empty.
        mirror=True: rows are the right half starting at the centre column; the left half is one step lighter."""
        ramps = [ramps] if isinstance(ramps, str) else ramps
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                group = next((g for g in GROUPS if ch in g), None)
                if group is None:
                    continue
                name, level = ramps[min(GROUPS.index(group), len(ramps) - 1)], group.index(ch)
                self.set(x + i, y + j, name, level, depth)
                if mirror and i:
                    self.set(x - i, y + j, name, level + 1, depth)
        return self

    def outline(self, name=None, level=0):
        """Selective outline: each border cell takes the darkest step of the colour it touches (or one given colour)."""
        new = {}
        for (x, y), cell in self.px.items():
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = x + dx, y + dy
                if p not in self.px and 0 <= p[0] < self.w and 0 <= p[1] < self.h:
                    new.setdefault(p, (name or cell[0], level, cell[2]))
        self.px.update(new)
        return self

    def recolour(self, table):
        out = Sprite(self.w, self.h)
        out.px = {p: (table.get(r, r), l, d) for p, (r, l, d) in self.px.items()}
        return out

    def paste(self, other, x, y):
        for (i, j), (r, l, d) in other.px.items():
            self.set(x + i, y + j, r, l, d)
        return self

    @classmethod
    def from_image(cls, image):
        """Any picture as cells, colour by colour. Pixels below half opacity are left out."""
        image = image.convert("RGBA")
        out = cls(*image.size)
        for y in range(image.height):
            for x in range(image.width):
                r, g, b, a = image.getpixel((x, y))
                if a >= 128:
                    out.px[x, y] = ("=#%02X%02X%02X" % (r, g, b), 3, 1.0)
        return out

    def image(self):
        w, h, seen = max(1, self.w), max(1, self.h), {}
        data = bytearray(4 * w * h)
        for (x, y), (name, level, _) in self.px.items():
            if (name, level) not in seen:
                seen[name, level] = bytes(rgba(name, level))
            at = 4 * (y * w + x)
            data[at:at + 4] = seen[name, level]
        return Image.frombytes("RGBA", (w, h), bytes(data))


def drawing(spec, ramps=None, roles=None, base=None, outline=False) -> Sprite:
    """One rule for every picture you add: {"rows": [...], "ramps": [...]} or a PNG path (also {"png": path}).
    In rows, 0-5 are the steps of the first ramp, a-f of the second, A-F of the third, u-z of the fourth; '.' is empty.
    ramps may contain role names ("blade", "main", "trim" ...), which roles turns into colours."""
    if isinstance(spec, (list, tuple)):
        spec = {"rows": list(spec)}
    if isinstance(spec, str):
        spec = {"png": spec}
    if not isinstance(spec, dict) or not {"rows", "png"} & spec.keys():
        raise ValueError(f"a drawing is {{\"rows\": [...], \"ramps\": [...]}} or a PNG path, got {spec!r}")
    if "png" in spec:
        path = Path(base or ".") / spec["png"]
        if not path.is_file():
            raise ValueError(f"picture {path} not found")
        with Image.open(path) as im:
            out = Sprite.from_image(im)
    else:
        rows, wide = spec["rows"], {len(r) for r in spec["rows"]}
        if len(wide) != 1:
            raise ValueError(f"all rows of a drawing need the same length, got {sorted(wide)}: {rows[0]!r}...")
        strange = {c for r in rows for c in r if c != "." and not any(c in g for g in GROUPS)}
        if strange:
            raise ValueError(f"unknown characters {''.join(sorted(strange))!r} in rows; use . 0-5 a-f A-F u-z")
        names = [(roles or {}).get(n, n) for n in spec.get("ramps", ramps or ["silver"])]
        for n in names:
            ramp(n)
        out = Sprite(wide.pop(), len(rows)).text(rows, 0, 0, names)
    if spec.get("outline", outline):
        grown = Sprite(out.w + 2, out.h + 2).paste(out, 1, 1)
        out = grown.outline(None if spec.get("outline") == "own" else "ink")
    return out


# ---- themes and widgets ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Theme:
    """frame = metal around everything, deep = dark lacquer body, accent = gems and fills, page = reading surface."""
    frame: str = "gold"
    deep: str = "night"
    accent: str = "coral"
    page: str = "paper"
    emblem: str = "star"
    deep_level: int = 1


THEMES = {
    "spring": Theme("petal", "leaf", "petal", "paper", "blossom", 0), "summer": Theme("sand", "teal", "coral", "paper", "sun", 0),
    "autumn": Theme("gold", "autumn", "autumn", "paper", "leaf", 0), "winter": Theme("ice", "night", "ice", "paper", "flake", 1),
    "neutral": Theme("gold", "ink", "gold", "paper", "star", 1),
    "desert": Theme("brass", "wood", "teal", "sand", "sun", 1), "pirate": Theme("brass", "burgundy", "verdigris", "linen", "skull", 0),
    "undead": Theme("bone", "obsidian", "moss", "bone", "skull", 1), "infernal": Theme("steel", "burgundy", "magma", "bone", "flame", 0),
    "arcane": Theme("violet", "obsidian", "violet", "paper", "rune", 1), "tech": Theme("steel", "ink", "neon", "silver", "gear", 1),
    "pumpkin": Theme("brass", "wood", "pumpkin", "linen", "leaf", 0),
    "royal": Theme("gold", "royal", "burgundy", "linen", "crown", 0), "jungle": Theme("moss", "wood", "leaf", "linen", "leaf", 1),
}


def add_theme(name: str, spec: dict) -> None:
    _free("theme", name, THEMES)
    THEMES[name] = theme({"base": "neutral", **spec})


def theme(value) -> Theme:
    if isinstance(value, Theme):
        return value
    if isinstance(value, dict):
        extra = set(value) - {"base", *Theme.__dataclass_fields__}
        if extra or value.get("base", "neutral") not in THEMES:
            raise ValueError(f"theme {value!r}: use base ({', '.join(THEMES)}) and {', '.join(Theme.__dataclass_fields__)}")
        base = THEMES[value.get("base", "neutral")]
        return Theme(**{**base.__dict__, **{k: v for k, v in value.items() if k != "base"}})
    if value not in THEMES:
        raise ValueError(f"unknown theme {value!r}; use one of {', '.join(THEMES)} or an object with frame, deep, accent, page, emblem")
    return THEMES[value]


def _cut(x, y, w, h, n):
    """True when (x, y) falls into a corner cut by n pixels."""
    return min(x, w - 1 - x) + min(y, h - 1 - y) < n


def panel(w: int, h: int, look="neutral", body: str = "page", studs: bool = True, border: int = 5) -> Sprite:
    """The frame of the whole kit. From outside in: ink line, light metal, metal, dark groove, body line, body.
    body: "page" (dark text on it), "deep" (light text on it) or "none" (open middle). Safe for nine-slicing at 12 px."""
    t, s = theme(look), Sprite(w, h)
    for y in range(h):
        for x in range(w):
            if _cut(x, y, w, h, 3):
                continue
            d = min(x, y, w - 1 - x, h - 1 - y)
            corner = min(x, w - 1 - x) + min(y, h - 1 - y)
            top = min(x, y) <= min(w - 1 - x, h - 1 - y)                      # nearer to the lit edges, top and left
            if d == 0 or corner == 3:
                s.set(x, y, "ink", 0)
            elif d == 1 or corner == 4:
                s.set(x, y, t.frame, 5 if top and d == 1 else 4 if top else 2)
            elif d < border - 2:
                s.set(x, y, t.frame, 3 if top else 2)
            elif d == border - 2:
                s.set(x, y, t.frame, 1 if top else 0)
            elif body == "none":
                continue
            elif d == border - 1:
                s.set(x, y, *(("paper" if t.page == "paper" else t.page, 2 if top else 5) if body == "page" else (t.deep, max(0, t.deep_level - 1) if top else t.deep_level + 1)))
            else:
                s.set(x, y, *((t.page, 4) if body == "page" else (t.deep, t.deep_level)))
    if studs:
        gem = Sprite(7, 7).text(["..5..", ".543.", "54332", ".332.", "..2.."], 1, 1, [t.accent]).outline("ink")
        for x, y in ((-1, -1), (w - 6, -1), (-1, h - 6), (w - 6, h - 6)):
            s.paste(gem, x + (1 if x < 0 else -1), y + (1 if y < 0 else -1))
    return s


def nine_slice(look="neutral", body="page", size: int = 32, border: int = 12, **kw) -> tuple[Image.Image, dict]:
    """Panel as a GUI sprite plus the .mcmeta that lets the game stretch it to any size."""
    return panel(size, size, look, body, **kw).image(), sprite_meta(size, size, border)


def sprite_meta(w: int, h: int, border, stretch: bool = True) -> dict:
    return {"gui": {"scaling": {"type": "nine_slice", "width": w, "height": h, "border": border, "stretch_inner": stretch}}}


def contrast(name: str, level: int, other=(255, 255, 255)) -> float:
    """How well `other` can be read on a colour of a ramp, 1 to 21. Words need 4.5."""
    def light(c):
        r, g, b = ((v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c[:3])
        return .2126 * r + .7152 * g + .0722 * b
    a, b = sorted((light(rgba(name, level)), light(other)))
    return (b + .05) / (a + .05)


def readable(name: str, level: int, need: float = 4.5) -> int:
    """The same or the next darker level on which white words can be read."""
    while level > 0 and contrast(name, level) < need:
        level -= 1
    return level


def button(w: int, h: int, look="neutral", state: str = "normal", ramp_name: str | None = None) -> Sprite:
    """state: normal, hover, pressed, disabled. The label is not included; white text reads on every state."""
    if state not in ("normal", "hover", "pressed", "disabled"):
        raise ValueError(f"unknown button state {state!r}")
    t, s = theme(look), Sprite(w, h)
    face = "ink" if state == "disabled" else ramp_name or t.accent
    base = {"normal": 2, "hover": 3, "pressed": 1, "disabled": 2}[state]
    if state != "disabled":
        base = readable(face, base, 4.5 if state == "hover" else 5.5)
    rim = "ink" if state == "disabled" else t.frame
    for y in range(h):
        for x in range(w):
            if _cut(x, y, w, h, 2):
                continue
            d, corner = min(x, y, w - 1 - x, h - 1 - y), min(x, w - 1 - x) + min(y, h - 1 - y)
            low = y >= h - 1 - d
            if d == 0 or corner == 2:
                s.set(x, y, "ink", 0)
            elif d == 1:
                s.set(x, y, rim, (5 if state == "hover" else 4 if y == 1 else 3) - (2 if low else 0) if state != "disabled" else 3)
            elif y == 2:
                s.set(x, y, face, max(0, base + (1 if state != "pressed" else -1)))
            elif y >= h - 4 and state != "pressed":
                s.set(x, y, face, max(0, base - 1))
            else:
                s.set(x, y, face, base)
    return s


def slot(look="neutral", state: str = "normal", size: int = 18, surface: str = "page") -> Sprite:
    """One 18x18 item well. state: normal, accent, locked, chosen. Darker than the surface so that every item stands out."""
    t, s = theme(look), Sprite(size, size)
    base, fill = {"normal": ((t.page, 2) if surface == "page" else (t.deep, t.deep_level + 1)), "accent": (t.accent, 1), "chosen": (t.accent, 2), "locked": ("ink", 2)}[state]
    for y in range(size):
        for x in range(size):
            edge_tl, edge_br = x == 0 or y == 0, x == size - 1 or y == size - 1
            level = fill
            if edge_tl and edge_br:
                level = fill
            elif edge_tl:
                level = fill - 2 if fill > 1 else 0
            elif edge_br:
                level = fill + 2
            elif x == 1 or y == 1:
                level = fill - 1 if fill else 0
            s.set(x, y, base, level)
    if state == "chosen":
        for i in range(size):
            for p in ((i, 0), (0, i), (i, size - 1), (size - 1, i)):
                s.set(*p, "gold", 5 if 3 < i < size - 4 else 4)
    if state == "locked":
        s.paste(icon("lock"), (size - 9) // 2, (size - 9) // 2)
    return s


def bar(w: int, h: int, fill: float, colour: str = "coral", look="neutral", ticks: int = 0) -> Sprite:
    """Progress bar with ink rim, metal line, dark track and a glossy fill. fill runs from 0 to 1."""
    t, s = theme(look), Sprite(w, h)
    inner = w - 4
    full = max(0, min(inner, round(inner * fill)))
    if fill > 0:
        full = max(1, full)
    for y in range(h):
        for x in range(w):
            if _cut(x, y, w, h, 1):
                continue
            d = min(x, y, w - 1 - x, h - 1 - y)
            if d == 0:
                s.set(x, y, "ink", 0)
            elif d == 1:
                s.set(x, y, t.frame, 4 if y == 1 else 2)
            else:
                rel, high = x - 2, h - 4
                row = y - 2
                if rel < full:
                    level = 4 if row == 0 else 2 if row == high - 1 and high > 2 else 3
                    if rel == full - 1 and full < inner:
                        level += 1
                    s.set(x, y, colour, level)
                else:
                    s.set(x, y, "ink", 1 if row == 0 else 2)
                if ticks and rel and rel % max(1, inner // ticks) == 0 and rel < inner - 1 and row > 0:
                    cell = s.px[x, y]
                    s.set(x, y, cell[0], cell[1] - 1)
    return s


def ribbon(w: int, look="neutral", h: int = 15) -> Sprite:
    """Title plate with swallow tails; put a word on it with write()."""
    t, s = theme(look), Sprite(w, h)
    for side in (0, 1):
        for x in range(9):
            for y in range(3, h):
                notch = abs(y - (h + 2) // 2 - 0.5)
                if x < 4 - notch * 0.8:
                    continue
                s.set(w - 1 - x if side else x, y, t.accent, 0 if y in (3, h - 1) or x < 5 - notch * 0.8 else 1)
    for y in range(h - 2):
        for x in range(6, w - 6):
            edge = y in (0, h - 3) or x in (6, w - 7)
            s.set(x, y, "ink" if edge else t.frame if y in (1, h - 4) else t.accent, 0 if edge else (4 if y == 1 else 2) if y in (1, h - 4) else 2 if y < h - 5 else 1)
    return s


# ---- pixel font --------------------------------------------------------------------------------------------
# Rows separated by '/', body is 7 rows (baseline under row 7), up to 2 more rows hang below. Drawn for this kit.
_FONT = {
    "A": ".##./#..#/#..#/####/#..#/#..#/#..#", "B": "###./#..#/#..#/###./#..#/#..#/###.", "C": ".###/#.../#.../#.../#.../#.../.###", "D": "###./#..#/#..#/#..#/#..#/#..#/###.",
    "E": "####/#.../#.../###./#.../#.../####", "F": "####/#.../#.../###./#.../#.../#...", "G": ".###/#.../#.../#.##/#..#/#..#/.###", "H": "#..#/#..#/#..#/####/#..#/#..#/#..#",
    "I": "###/.#./.#./.#./.#./.#./###", "J": "..##/...#/...#/...#/...#/#..#/.##.", "K": "#..#/#..#/#.#./##../#.#./#..#/#..#", "L": "#.../#.../#.../#.../#.../#.../####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#", "N": "#...#/##..#/##..#/#.#.#/#..##/#..##/#...#", "O": ".##./#..#/#..#/#..#/#..#/#..#/.##.", "P": "###./#..#/#..#/###./#.../#.../#...",
    "Q": ".##../#..#./#..#./#..#./#..#./#.#../.#.##", "R": "###./#..#/#..#/###./#.#./#..#/#..#", "S": ".###/#.../#.../.##./...#/...#/###.", "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#..#/#..#/#..#/#..#/#..#/#..#/.##.", "V": "#...#/#...#/#...#/#...#/.#.#./.#.#./..#..", "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#", "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..", "Z": "####/...#/..#./..#./.#../#.../####",
    "a": "..../..../.##./...#/.###/#..#/.###", "b": "#.../#.../###./#..#/#..#/#..#/###.", "c": ".../.../.##/#../#../#../.##", "d": "...#/...#/.###/#..#/#..#/#..#/.###", "e": "..../..../.##./#..#/####/#.../.###",
    "f": "..#/.#./###/.#./.#./.#./.#.", "g": "..../..../.###/#..#/#..#/#..#/.###/...#/.##.", "h": "#.../#.../###./#..#/#..#/#..#/#..#", "i": "#/./#/#/#/#/#", "j": "..#/.../..#/..#/..#/..#/..#/#.#/.#.",
    "k": "#.../#.../#..#/#.#./##../#.#./#..#", "l": "#./#./#./#./#./#./.#", "m": "...../...../####./#.#.#/#.#.#/#.#.#/#.#.#", "n": "..../..../###./#..#/#..#/#..#/#..#", "o": "..../..../.##./#..#/#..#/#..#/.##.",
    "p": "..../..../###./#..#/#..#/#..#/###./#.../#...", "q": "..../..../.###/#..#/#..#/#..#/.###/...#/...#", "r": ".../.../#.#/##./#../#../#..", "s": "..../..../.###/#.../.##./...#/###.", "t": ".#./.#./###/.#./.#./.#./..#",
    "u": "..../..../#..#/#..#/#..#/#..#/.###", "v": "...../...../#...#/#...#/.#.#./.#.#./..#..", "w": "...../...../#.#.#/#.#.#/#.#.#/#.#.#/.#.#.", "x": ".../.../#.#/#.#/.#./#.#/#.#", "y": "..../..../#..#/#..#/#..#/#..#/.###/...#/.##.", "z": "..../..../####/..#./.#../#.../####",
    "0": ".##./#..#/#.##/##.#/#..#/#..#/.##.", "1": ".#./##./.#./.#./.#./.#./###", "2": ".##./#..#/...#/..#./.#../#.../####", "3": "###./...#/...#/.##./...#/...#/###.", "4": "...#/..##/.#.#/#..#/####/...#/...#",
    "5": "####/#.../###./...#/...#/#..#/.##.", "6": ".##./#.../###./#..#/#..#/#..#/.##.", "7": "####/...#/..#./..#./.#../.#../.#..", "8": ".##./#..#/#..#/.##./#..#/#..#/.##.", "9": ".##./#..#/#..#/.###/...#/...#/.##.",
    ".": "././././././#", ",": "../../../../../.#/.#/#.", ":": "././#/././#/.", ";": "../../.#/../../.#/.#/#.", "!": "#/#/#/#/#/./#", "?": "###./...#/...#/.##./.#../..../.#..", "'": "#/#/./././././", '"': "#.#/#.#/.../.../.../.../...",
    "-": ".../.../.../###/.../.../...", "+": "...../..#../..#../#####/..#../..#../.....", "/": "...#/...#/..#./..#./.#../#.../#...", "\\": "#.../#.../.#../.#../..#./...#/...#", "%": "#...#/#..#./...#./..#../.#.../.#..#/#...#",
    "(": ".#/#./#./#./#./#./.#", ")": "#./.#/.#/.#/.#/.#/#.", "[": "##/#./#./#./#./#./##", "]": "##/.#/.#/.#/.#/.#/##", "<": "..#/.#./#../#../.#./..#/...", ">": "#../.#./..#/..#/.#./#../...", "=": ".../.../###/.../###/.../...",
    "*": ".../#.#/.#./###/.#./#.#/...", "&": ".#.../#.#../.#.../#.#.#/#..#./#..#./.##.#", "#": ".#.#./.#.#./#####/.#.#./#####/.#.#./.#.#.", "@": ".###./#...#/#.###/#.#.#/#.###/#..../.###.", "_": "..../..../..../..../..../..../..../####",
    "|": "#/#/#/#/#/#/#", "$": "..#../.####/#.#../.###./..#.#/####./..#..", "^": ".#./#.#/.../.../.../.../...", "~": "...../...../.#..#/#.##./...../...../.....", "`": "#./.#/../../../../..", "{": "..#/.#./.#./#../.#./.#./..#", "}": "#../.#./.#./..#/.#./.#./#..",
    "×": ".../.../#.#/.#./#.#/.../...", "•": "../../##/##/../../..", "…": "...../...../...../...../...../...../#.#.#", "→": "...../..#../...#./#####/...#./..#../.....", "đ": "...#./..###/.###./#..#./#..#./#..#./.###.", "Đ": ".####./.#...#/.#...#/###..#/.#...#/.#...#/.####.", "ı": "././#/#/#/#/#",
}
_MARKS = {"\u0302": (".#.", "#.#"), "\u0306": ("#..#", ".##."), "\u0301": (".#", "#."), "\u0300": ("#.", ".#"), "\u0309": ("##", ".#"), "\u0303": (".#.#", "#.#."), "\u0308": ("#.#",), "\u0304": ("###",)}
# Two marks on a small letter stand on top of each other with a free row between them, four wide at most: the word stays together.
_TONES = {"\u0301": ("..#.", ".#.."), "\u0300": (".#..", "..#."), "\u0309": (".##.", "..#."), "\u0303": (".#.#", "#.#.")}
FONT_ROWS, FONT_BODY = 15, 5                       # a glyph cell is 15 rows: 5 for marks, 7 body, 3 below
VIETNAMESE = "".join(sorted({unicodedata.normalize("NFC", b + m + t) for b, m in [*((c, "") for c in "aeiouy"), ("a", "\u0302"), ("a", "\u0306"), ("e", "\u0302"), ("o", "\u0302"), ("o", "\u031b"), ("u", "\u031b")] for t in ("", "\u0300", "\u0301", "\u0309", "\u0303", "\u0323")} - set("aeiouy")))
VIETNAMESE = VIETNAMESE + VIETNAMESE.upper()                   # đ and Đ are drawn in _FONT
CHARSET = "".join(c for c in _FONT if c != "ı") + VIETNAMESE


def letter(ch: str) -> tuple[int, list[tuple[int, int]]]:
    """Width and set cells of one character in a FONT_ROWS high cell. Accents are composed, so Vietnamese works."""
    if ch in _FONT:
        rows = _FONT[ch].split("/")
        return len(rows[0]), [(x, y + FONT_BODY) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"]
    parts = unicodedata.normalize("NFD", ch)
    if parts[0] not in _FONT or len(parts) == 1:
        raise ValueError(f"the pixel font has no {ch!r} (U+{ord(ch):04X})")
    base, marks = parts[0], parts[1:]
    if base == "i" and any(m in _MARKS for m in marks):
        base = "ı"
    w, cells = letter(base)
    top = FONT_BODY + (0 if parts[0].isupper() else 2)
    left = 0
    above = [m for m in marks if m in _MARKS]
    if "\u031b" in marks:                                   # the horn grows out of the upper right corner
        cells = cells + [(w, top - 1), (w - 1 if parts[0] in "oO" else w, top)]
        w += 1
    if len(above) == 2:                                     # hat or breve with a tone
        hat, tone = above
        if parts[0].isupper():                              # capitals have less room above: the tone stands beside the hat
            rows = pixel_font.PAIRS[hat, tone]
        else:
            rows = (*_TONES[tone], "....", *(r.ljust(4, ".") for r in _MARKS[hat]))
        gap = 1 if len(rows) + 1 <= top else 0
        cells = cells + [(x, top - gap - len(rows) + y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"]
    elif above:
        rows = (".##", "##.") if w == 1 and above[0] == "\u0303" else _MARKS[above[0]]
        x0 = max(0, (w - len(rows[0]) + 1) // 2)
        cells = cells + [(x0 + x, top - 1 - len(rows) + y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"]
        w = max(w, x0 + len(rows[0]))
    if "\u0323" in marks:
        drop = 10 if parts[0] == "y" else 8
        cells = cells + [((w - 1) // 2 + left + (1 if parts[0] == "y" else 0) * 0, FONT_BODY + min(drop, 9))]
    return max(w, max(x for x, _ in cells) + 1), sorted(set(cells))


def text_width(text: str, space: int = 3) -> int:
    return sum(space + 1 if c == " " else letter(c)[0] + 1 for c in text) - 1 if text else 0


def write(sprite: Sprite, x: int, y: int, text: str, name: str = "ink", level: int = 1, shadow: tuple[str, int] | None = None, align: str = "left") -> Sprite:
    """Write with the pixel font; y is the top of capital letters. align: left, centre, right."""
    x -= {"left": 0, "centre": text_width(text) // 2, "right": text_width(text)}[align]
    for pas in ((1, 1, shadow), (0, 0, (name, level))) if shadow else ((0, 0, (name, level)),):
        cx = x
        for ch in text:
            if ch == " ":
                cx += 4
                continue
            w, cells = letter(ch)
            for i, j in cells:
                sprite.set(cx + i + pas[0], y + j - FONT_BODY + pas[1], *pas[2])
            cx += w + 1
    return sprite


# ---- icons -------------------------------------------------------------------------------------------------
_ICONS = {  # 9x9; the ramps follow each drawing
    "blossom": (["...5.5...", "...454...", "54.454.45", "443242344", ".432A234.", "..2ABA2..", ".434A434.", "4442.2444", ".44...44."], ["petal", "gold", "leaf"]),
    "sun": (["....4....", ".4.....3.", "...555...", "..55544..", "4.55444.3", "..54443..", "...443...", ".3.....3.", "....3...."], ["gold", "coral", "teal"]),
    "leaf": (["....4....", ".3..4..3.", ".44.5.43.", "..45543..", "444354333", ".4435333.", "..43c32..", ".33.c.22.", "....b...."], ["autumn", "gold"]),
    "flake": (["....5....", ".5..5..4.", "..5.5.4..", "...555...", "555555444", "...544...", "..4.4.3..", ".4..4..3.", "....4...."], ["ice"]),
    "star": (["....5....", "....5....", "...554...", "555544443", ".4555443.", "..45443..", ".454.343.", ".44...33.", "........."], ["gold"]),
    "heart": ([".........", ".55..44..", "5544443..", "54444433.", "44444332.", ".444332..", "..4332...", "...32....", "........."], ["blood"]),
    "drop": (["....5....", "....4....", "...554...", "...544...", "..55443..", "..54443..", "..44432..", "...332...", "........."], ["ice"]),
    "bolt": ([".....55..", "....54...", "...54....", "..55444..", "....43...", "...43....", "..43.....", "..3......", "........."], ["gold"]),
    "coin": (["..5555...", ".544443..", "54455432.", "54543432.", "54533432.", "54443332.", ".333332..", "..2222...", "........."], ["gold"]),
    "petals": (["....54...", "...5543..", "...5443..", ".54.43.54", "5544.5543", "5443.5443", ".433..433", ".........", "........."], ["petal"]),
    "lock": (["...444...", "..4...3..", "..4...3..", ".5544433.", ".5443332.", ".54.1332.", ".44.1322.", ".4333322.", "........."], ["silver"]),
    "check": ([".........", "........5", ".......54", "......54.", "5....54..", "45..54...", ".4554....", "..44.....", "........."], ["leaf"]),
    "cross": ([".........", ".54...54.", "..54.54..", "...544...", "...443...", "..43.43..", ".43...43.", ".........", "........."], ["blood"]),
    "plus": ([".........", "...54....", "...54....", ".5555444.", ".4444333.", "...43....", "...43....", ".........", "........."], ["leaf"]),
    "minus": ([".........", ".........", ".........", ".5555444.", ".4444333.", ".........", ".........", ".........", "........."], ["coral"]),
    "left": ([".........", "....54...", "...544...", "..5444444", ".54443333", "..3443333", "...343...", "....33...", "........."], ["paper"]),
    "right": ([".........", "...45....", "...445...", "444444...", "3333444..", "333344...", "...343...", "...33....", "........."], ["paper"]),
    "sword": ([".......55", "......554", ".....554.", "....554..", "c..554...", "cd554....", ".cd4.....", ".bcdd....", "b..cc...."], ["silver", "gold"]),
    "shield": ([".554443..", ".54DD33..", ".5DDDD3..", ".5DDDD3..", ".54DD33..", ".444332..", "..4332...", "...32....", "........."], ["silver", "gold", "coral"]),
    "quest": (["...44....", "..5543...", "..5543...", "..5443...", "...43....", "...43....", ".........", "...44....", "...33...."], ["gold"]),
    "bag": (["..3223...", "...cc....", "..5443...", ".544433..", "5444c332.", "544ccc32.", "444c3332.", ".333322..", "........."], ["wood", "gold"]),
    "clock": (["..34443..", ".3eeeee2.", "3eee1eee2", "4eee1eee2", "4eee111e2", "4eeeeeed2", "3eeeeedd2", ".2eeddd1.", "..22221.."], ["gold", "paper"]),
    "pin": (["..555....", ".54443...", ".5BB43...", ".54443...", "..443....", "...43....", "...3.....", ".........", "........."], ["blood", "gold", "snow"]),
    "crown": ([".........", "5...5...5", "4.4.4.4.3", "454445433", "444444333", "4A4A4A3A3", "333333222", ".........", "........."], ["gold", "gold", "coral"]),
    "gem": ([".........", "..55444..", ".5544433.", "555444333", ".5443332.", "..54332..", "...432...", "....3....", "........."], ["violet"]),
    "book": ([".........", ".444.333.", "4f5f3e4e2", "4fff3eee2", "4f5f3e4e2", "4fff3eee2", "333323222", "....2....", "........."], ["coral", "paper"]),
    "anvil": ([".........", "544444433", ".33444433", "...4433..", "....43...", "...3432..", "..543332.", "..222222.", "........."], ["steel"]),
    "stamina": (["....5....", "...554...", "..54.44..", ".54...43.", "....5....", "...554...", "..54.44..", ".54...43.", "........."], ["leaf"]),
    "skull": (["..45554..", ".4555554.", ".5555554.", ".5aa5aa4.", ".5aa5aa3.", ".4550443.", "..44444..", "..4a4a3..", "..3.3.3.."], ["bone", "ink"]),
    "bones": (["44.....44", "454...444", ".454.443.", "..45443..", "...444...", "..44343..", ".443.333.", "443...333", "33.....33"], ["bone"]),
    "anchor": (["...444...", "...4.3...", "...443...", ".5554333.", "....4....", "4...4...3", "44..4..33", ".4444333.", "...443..."], ["silver"]),
    "eye": ([".........", "..44443..", ".4555543.", "45dAAd543", "45dAAd543", "45cddc543", ".4555533.", "..33332..", "........."], ["bone", "blood", "ink"]),
    "gear": (["...444...", ".4.444.3.", ".4444433.", "444...333", "444...333", "444...333", ".4433332.", ".3.332.2.", "...332..."], ["brass"]),
    "dragon": (["....4..4.", "...54.44.", ".5544443.", "55c444433", "544444433", "A.A.A4333", "..3333332", ".4433.332", "........."], ["blood", "gold", "snow"]),
    "rune": (["....5....", "...545...", "..5.4.5..", ".5..4..5.", "544444445", ".5..4..5.", "..5.4.5..", "...545...", "....5...."], ["violet"]),
    "moon": (["...555...", "..554....", ".554.....", ".554.....", ".544.....", ".5444...4", "..444444.", "...4433..", "........."], ["gold"]),
    "flame": (["....4....", "...44....", "...454.4.", "..4554.4.", ".44555443", ".45ee5543", ".45fee543", "..4eee43.", "...3333.."], ["magma", "gold"]),
    "key": ([".444.....", "4...4....", "4...4....", "4...4....", ".4443....", "...333...", "....333..", ".....3.33", "......33."], ["gold"]),
    "wave": ([".........", "...555...", ".55444...", "554..44..", "54...33..", "44....33.", "444443333", "333333222", "........."], ["teal"]),
    "oxygen": (["...55....", "..5443...", ".544443..", ".54AA43..", ".5A44A3..", ".5A44A3BB", ".44AA43.B", "..44333BB", "......B..", ][:8] + ["......BB."], ["ice", "ice", "night", "snow"]),
    "radiation": (["..a444a..", ".aaa4aaa.", "aaaa4aaaa", "4aa444aa3", "4444a4443", "444444443", "444aaa433", ".4aaaaa3.", "..aaaaa.."], ["gold", "ink"]),
    "chip": ([".e.e.e.e.", "e4444443d", ".4111113.", "e41ee113d", ".41ed113.", "e4111113d", ".4111113.", "e3333333d", ".d.d.d.d."], ["moss", "gold"]),
    "rocket": ([".....5554", "....55443", "...55a443", "..555443.", "A555443..", "AA44433..", ".A.433A..", "BCA..AA..", "CB...A..."], ["silver", "ice", "blood"]),
    "ration": ([".........", ".5555554.", ".4333332.", "555555544", "54aaaaa43", "54abbba43", "54aaaaa43", "544444433", ".3333332."], ["moss", "paper"]),
    "potion": (["...cc....", "...dc....", "..4..3...", "..4..3...", ".5BBBB3..", "5BDCCBB3.", "4BCCBBA3.", "4BBBBAA2.", ".333322.."], ["snow", "wood", "blood"]),
    "scroll": ([".5555544.", "55444443.", ".5444443.", ".5aaaa43.", ".5444443.", ".5aaa443.", ".5444443.", "554444433", ".4433333."], ["paper", "wood"]),
    "shirt": ([".54...43.", "5554.4443", "555444443", ".5544443.", "..54443..", "..54443..", "..54433..", "..44333..", "........."], ["ice"]),
    "pip": (["54.......", "43......."] + ["........."] * 7, ["silver"]),
    "arrow_down": ([".........", "555444433", ".5544433.", "..54443..", "...443...", "....3....", ".........", ".........", "........."], ["gold"]),
    "arrow_up": ([".........", ".........", ".........", "....5....", "...554...", "..55443..", ".5544433.", "554444333", "........."], ["gold"]),
    "map": ([".........", "554.55.44", "5444A5443", "54a44A443", "5444a4A43", "544B4a443", "54444B443", "443.44.33", "........."], ["linen", "blood", "leaf"]),
}
_ICONS["crown"] = (["4...5...3", "45.454.43", "454444433", "454444433", "444444333", "4A4A4A3A3", "333333222", ".........", "........."], ["gold", "gold", "coral"])


class _Names(tuple):
    """Icon names that also know the icons added later, so that `in`, len and loops stay right."""
    def __iter__(self):
        return iter(_ICONS)

    def __contains__(self, name):
        return name in _ICONS

    def __len__(self):
        return len(_ICONS)


ICON_NAMES = _Names(_ICONS)


def add_icon(name: str, spec, base=None) -> None:
    """An icon of your own, at most 9x9; smaller drawings are centred."""
    _free("icon", name, _ICONS)
    s = drawing(spec, base=base)
    if s.w > 9 or s.h > 9:
        raise ValueError(f"icon {name!r} is {s.w}x{s.h}; icons have at most 9x9 pixels")
    _ICONS[name] = Sprite(9, 9).paste(s, (9 - s.w) // 2, (9 - s.h) // 2)


def icon(name: str, *ramps: str) -> Sprite:
    """A 9x9 icon. Give other ramps to recolour it."""
    if name not in _ICONS:
        raise ValueError(f"unknown icon {name!r}; use one of {', '.join(_ICONS)}")
    if isinstance(_ICONS[name], Sprite):                              # added ones keep their colours unless new ramps are given
        done = _ICONS[name]
        seen = list(dict.fromkeys(c[0] for c in done.px.values()))
        return done.recolour(dict(zip(seen, ramps)))
    rows, default = _ICONS[name]
    return Sprite(9, 9).text(rows, 0, 0, [*ramps, *default[len(ramps):]])


def tooltip(look="neutral") -> tuple[Image.Image, Image.Image, dict]:
    """Background, frame and .mcmeta for the tooltip_style component. The game draws both 12 px beyond the text box."""
    t, size = theme(look), 48
    back, frame = Sprite(size, size), Sprite(size, size)
    a, b = 7, size - 8
    for y in range(a, b + 1):
        for x in range(a, b + 1):
            back.set(x, y, t.deep, t.deep_level if y < a + 9 else 0) if y < a + 9 or t.deep_level == 0 else back.set(x, y, "ink", 0)
    for i in range(a, b + 1):
        frame.set(i, a, t.frame, 4), frame.set(i, b, t.frame, 2), frame.set(a, i, t.frame, 4 if i < 22 else 3), frame.set(b, i, t.frame, 3 if i < 28 else 2)
        for p in ((i, a - 1), (i, b + 1), (a - 1, i), (b + 1, i)):
            frame.set(*p, "ink", 0)
    frame.paste(Sprite(11, 11).paste(icon(t.emblem), 1, 1).outline("ink"), 2, 2)
    bead = Sprite(7, 7).text(["..5..", ".543.", "54332", ".332.", "..2.."], 1, 1, [t.accent]).outline("ink")
    for x, y in ((b - 3, a - 3), (a - 3, b - 3), (b - 3, b - 3)):
        frame.paste(bead, x, y)
    im = back.image()
    im.putalpha(im.getchannel("A").point(lambda v: 244 if v else 0))
    return im, frame.image(), sprite_meta(size, size, 16)


# ---- cuboid models -----------------------------------------------------------------------------------------
def rnd(value):
    value = round(value, 4)
    return int(value) if value == int(value) else value


class Model:
    """Collects cuboids and the texture sheet they share."""

    def __init__(self, size=64):
        self.size, self.sheet, self.elements = size, Image.new("RGBA", (size, size)), []
        self.x = self.y = self.shelf = 0
        self.seen = {}

    def place(self, image):
        key = (image.size, image.tobytes())
        if key in self.seen:
            return self.seen[key]
        w, h = image.size
        if self.x + w > self.size:
            self.x, self.y, self.shelf = 0, self.y + self.shelf, 0
        if self.y + h > self.size:
            raise ValueError(f"texture sheet {self.size} is full")
        self.sheet.paste(image, (self.x, self.y))
        self.seen[key] = spot = (self.x, self.y)
        self.x, self.shelf = self.x + w, max(self.shelf, h)
        return spot

    def uv(self, spot, x0, y0, x1, y1):
        k = 16 / self.size
        return [rnd((spot[0] + x0) * k), rnd((spot[1] + y0) * k), rnd((spot[0] + x1) * k), rnd((spot[1] + y1) * k)]

    def extrude(self, sprite, at, plane="xy", rotation=None, glow=0):
        """Turn a sprite into cuboids: neighbouring cells of equal thickness are merged, hidden sides are dropped.
        at = model position of the sprite's bottom-left corner on the two drawing axes and of its middle on the third."""
        spot, todo, px = self.place(sprite.image()), set(sprite.px), sprite.px
        while todo:
            x0, y0 = min(todo, key=lambda p: (p[1], p[0]))
            depth, x1, y1 = px[x0, y0][2], x0 + 1, y0 + 1
            same = lambda x, y: (x, y) in todo and px[x, y][2] == depth
            while same(x1, y0):
                x1 += 1
            while all(same(x, y1) for x in range(x0, x1)):
                y1 += 1
            todo -= {(x, y) for x in range(x0, x1) for y in range(y0, y1)}
            open_side = lambda cells: any(px.get(c, (0, 0, 0))[2] < depth for c in cells)
            rows, cols = range(y0, y1), range(x0, x1)
            front, back = self.uv(spot, x0, y0, x1, y1), self.uv(spot, x1, y0, x0, y1)
            right = self.uv(spot, x1 - 1, y0, x1, y1) if open_side([(x1, y) for y in rows]) else None
            left = self.uv(spot, x0, y0, x0 + 1, y1) if open_side([(x0 - 1, y) for y in rows]) else None
            top = self.uv(spot, x0, y0, x1, y0 + 1) if open_side([(x, y0 - 1) for x in cols]) else None
            bottom = self.uv(spot, x0, y1 - 1, x1, y1) if open_side([(x, y1) for x in cols]) else None
            a0, a1, b0, b1 = x0, x1, sprite.h - y1, sprite.h - y0
            if plane == "xy":
                low, high = [at[0] + a0, at[1] + b0, at[2] - depth / 2], [at[0] + a1, at[1] + b1, at[2] + depth / 2]
                faces = {"south": front, "north": back, "east": right, "west": left, "up": top, "down": bottom}
            else:  # "zy": the drawing faces west, its x axis runs along z
                low, high = [at[0] - depth / 2, at[1] + b0, at[2] + a0], [at[0] + depth / 2, at[1] + b1, at[2] + a1]
                faces = {"west": front, "east": back, "south": right, "north": left, "up": top, "down": bottom}
            self.add(low, high, {k: {"uv": v} for k, v in faces.items() if v}, rotation, glow)
        return self

    def box(self, low, size, paint, rotation=None, glow=0, skip=()):
        """A cuboid with its own painted faces. paint(face, w, h) returns a Sprite of that size."""
        w, h, d = size
        faces = {}
        for face, (fw, fh) in {"north": (w, h), "south": (w, h), "east": (d, h), "west": (d, h), "up": (w, d), "down": (w, d)}.items():
            if face not in skip:
                iw, ih = max(1, round(fw)), max(1, round(fh))
                faces[face] = {"uv": self.uv(self.place(paint(face, iw, ih).image()), 0, 0, iw, ih)}
        return self.add(low, [low[0] + w, low[1] + h, low[2] + d], faces, rotation, glow)

    def add(self, low, high, faces, rotation, glow):
        for value in (*low, *high):
            if not -16 <= value <= 32:
                raise ValueError(f"{value} is outside the -16..32 the game accepts")
        for face in faces.values():
            face["texture"] = "#t"
        element = {"from": [rnd(v) for v in low], "to": [rnd(v) for v in high], "faces": faces}
        if rotation:
            element["rotation"] = rotation
        if glow:
            element["light_emission"] = glow
        self.elements.append(element)
        return self

    def json(self, texture, display, **extra):
        return {**extra, "textures": {"t": texture, "particle": texture}, "elements": self.elements, "display": display}


FACE_LIGHT = {"up": 1, "north": 0, "south": 0, "east": -1, "west": -1, "down": -2}


def material(ramp, level=3, pattern=None, bevel=True):
    """Face painter: base level by direction, lit top/left rim, dark bottom/right rim, optional pattern(x, y, face) -> +/-steps."""
    def paint(face, w, h):
        s = Sprite(w, h)
        for y in range(h):
            for x in range(w):
                v = level + FACE_LIGHT[face]
                if bevel and w > 2 and h > 2:
                    v += (x == 0 or y == 0) - (x == w - 1 or y == h - 1)
                r = ramp
                if pattern:
                    got = pattern(x, y, face)
                    if isinstance(got, tuple):
                        r, v = got
                    else:
                        v += got
                s.set(x, y, r, v)
        return s
    return paint


def land_map(w: int, h: int, ground="leaf", water="teal", seed=1, look="neutral", land=0.62, marks=(), route=(), dunes=False, frame=True) -> Sprite:
    """A little island map for menus and HUDs: coast, shallows, hills or dunes, icons and a dashed route.
    marks: [{"icon": name, "x": .., "y": ..}], route: [[x, y], ...], both in pixels of the picture."""
    import random
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(64)] for _ in range(64)]

    def noise(x, y, size):
        i, j = int(x / size), int(y / size)
        u, v = x / size - i, y / size - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        g = lambda a, b: grid[b % 64][a % 64]
        return (g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v
    unit = max(10, min(w, h) / 5)
    dry = {(x, y) for x in range(w) for y in range(h)
           if math.hypot((x - w / 2) / (w / 2), (y - h / 2) / (h / 2)) + (noise(x + 5, y + 9, unit) - 0.5) * 0.75 + (noise(x + 90, y + 40, unit / 2.6) - 0.5) * 0.25 < land + 0.16}
    s = Sprite(w, h)
    for y in range(h):
        for x in range(w):
            sea = min((abs(a) + abs(b) for a in range(-4, 5) for b in range(-4, 5) if abs(a) + abs(b) < 5 and (x + a, y + b) in dry), default=9)
            if (x, y) in dry:
                shore = not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} <= dry
                if dunes:
                    fold = math.sin(y * 0.6 + 7 * noise(x, y, unit) + x * 0.07)
                    level = 4 if fold > 0.8 else 2 if fold < -0.92 else 3
                else:
                    level = 3 + (noise(x + 30, y, 5) > 0.72) - (noise(x, y + 30, 6) > 0.74)
                s.set(x, y, "wood" if shore else ground, 1 if shore else level)
            elif sea <= 2:
                s.set(x, y, water, 4)
            else:
                s.set(x, y, water, 3 if sea <= 4 else 2 if y % 6 == 0 and (x // 4 + y) % 4 == 0 else 1)
    for (x0, y0), (x1, y1) in zip(route, list(route)[1:]):
        long = max(1, math.hypot(x1 - x0, y1 - y0))
        for k in range(int(long)):
            if k % 6 < 4:
                q = k / long
                x, y = round(x0 + (x1 - x0) * q), round(y0 + (y1 - y0) * q + 4 * math.sin(q * math.pi))
                s.set(x, y, "blood", 3).set(x + 1, y, "blood", 2).set(x, y + 1, "blood", 2)
    for m in marks:
        s.paste(Sprite(11, 11).paste(icon(m["icon"], *m.get("ramps", [])), 1, 1).outline("ink"), m["x"] - 5, m["y"] - 5)
    if frame:
        for x, y in [p for p in s.px if _cut(*p, w, h, 3)]:
            s.clear(x, y)
        s.paste(panel(w, h, look, "none", studs=False, border=4), 0, 0)
    return s


# ---- preview -----------------------------------------------------------------------------------------------
def sheet(look: str = "neutral", scale: int = 3) -> Image.Image:
    t = theme(look)
    out = Image.new("RGBA", (330, 214), (70, 84, 78, 255))

    def put(s, x, y):
        im = s if isinstance(s, Image.Image) else s.image()
        out.alpha_composite(im, (x, y))
    page, deep = panel(150, 84, look), panel(150, 84, look, "deep")
    put(page, 6, 14), put(deep, 170, 14)
    head = ribbon(96, look)
    put(write(head, 48, 3, "Quest Log", "paper", 5, ("ink", 0), "centre"), 33, 7)
    head = ribbon(96, look)
    put(write(head, 48, 3, "Cửa Hàng", "paper", 5, ("ink", 0), "centre"), 197, 7)
    words = Sprite(150, 60)
    write(words, 4, 4, "The quick brown fox jumps 0123456789", "ink", 1), write(words, 4, 18, "Vườn đã mở cửa, thủy triều đổi hướng", "wood", 2), write(words, 4, 32, "Ấm áp Ổn Ữ ẫ ễ ỗ ặ ợ ỹ", "wood", 1)
    put(words, 12, 28)
    words = Sprite(150, 40)
    write(words, 4, 4, "Damage +12  (Rare)", "gold", 4), write(words, 4, 18, "Lò rèn đỏ lửa", t.accent, 4)
    put(words, 176, 30)
    for i, state in enumerate(("normal", "hover", "pressed", "disabled")):
        b = button(64, 20, look, state)
        put(write(b, 32, 6 + (state == "pressed"), state.capitalize(), "paper", 5 if state != "disabled" else 2, ("ink", 0), "centre"), 6 + 68 * i, 104)
    for i, state in enumerate(("normal", "accent", "chosen", "locked")):
        put(slot(look, state), 12 + 20 * i, 76), put(slot(look, state, surface="deep"), 178 + 20 * i, 76)
    for i, (c, f) in enumerate((("blood", 0.7), ("ice", 0.4), ("leaf", 1.0))):
        put(bar(80, 8, f, c, look), 6 + 86 * i, 130)
    for i, name in enumerate(ICON_NAMES):
        put(Sprite(11, 11).paste(icon(name), 1, 1).outline("ink"), 6 + 13 * (i % 24), 146 + 13 * (i // 24))
    back, frame, _ = tooltip(look)
    put(back, 278, 150), put(frame, 278, 150)
    return out.resize((out.width * scale, out.height * scale), Image.NEAREST)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Themes: " + ", ".join(THEMES))
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sheet", help="draw every widget of a theme")
    s.add_argument("out"), s.add_argument("--theme", default="neutral", help="a name, a JSON object like {\"base\": \"tech\", \"accent\": \"#FF8800\"}, or a .json file with one"), s.add_argument("--scale", type=int, default=3)
    r = sub.add_parser("ramp", help="print six steps made from one colour")
    r.add_argument("colour")
    a = p.parse_args(argv)
    if a.command == "sheet":
        try:
            look = a.theme
            if look.lstrip().startswith("{"):
                look = json.loads(look)
            elif look.endswith(".json"):
                look = json.loads(Path(look).read_text(encoding="utf-8"))
            sheet(look, a.scale).save(a.out)
        except (OSError, ValueError) as problem:
            p.error(str(problem))
        print(a.out)
    else:
        print(" ".join("#%02X%02X%02X" % c for c in ramp(a.colour)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

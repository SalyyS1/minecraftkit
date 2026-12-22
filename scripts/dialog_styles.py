#!/usr/bin/env python3
"""Shapes for dialog_kit: windows, headers, cards, buttons and speech bubbles in several styles.

    dialog_styles.py list
    dialog_styles.py sheet out.png --style tech --theme tech       # every part of one style, enlarged
    dialog_styles.py sheet out.png --style stone --theme '{"base": "undead", "accent": "#7FE08A"}'

A style says how things are built (cut corners, stone blocks, torn paper ...), a theme says in which colours. Any style works
with any theme. In a dialog_kit description: "style": "tech", or single parts: {"base": "tech", "ribbon": "tab", "studs": false}.
The material families of pack_frames.py (timber ruin frost ...) are styles too, with thick ornamented frames; "auto" takes the one
that fits the theme. "fantasy" is drawn by pack_art.py; the other flat ones are drawn here. Needs Pillow.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_art as art  # noqa: E402
import pack_frames as frames  # noqa: E402

FRAMES = ("fantasy", "tech", "stone", "parchment", "neon", "minimal", "lacquer")
RIBBONS = ("swallow", "flat", "tab", "bar", "none", "sign")
BUBBLES = ("speech", "cut", "square", "outline", "framed")
MATERIALS = tuple("lacquered" if f == "lacquer" else f for f in frames.FAMILIES)      # "lacquer" was taken by the flat style
FRAMES += MATERIALS
PARTS = {"frame": FRAMES, "ribbon": RIBBONS, "bubble": BUBBLES, "card": FRAMES, "button": FRAMES, "studs": (True, False)}
# What goes well together. `window` is the body a page of this style gets when it does not say so itself.
STYLES: dict[str, dict[str, Any]] = {
    "fantasy": {"frame": "fantasy", "ribbon": "swallow", "bubble": "speech", "card": "fantasy", "button": "fantasy", "studs": True, "window": "page", "theme": "neutral"},
    "tech": {"frame": "tech", "ribbon": "bar", "bubble": "cut", "card": "tech", "button": "tech", "studs": False, "window": "deep", "theme": "tech"},
    "stone": {"frame": "stone", "ribbon": "flat", "bubble": "square", "card": "stone", "button": "stone", "studs": False, "window": "deep", "theme": "undead"},
    "parchment": {"frame": "parchment", "ribbon": "none", "bubble": "outline", "card": "parchment", "button": "minimal", "studs": False, "window": "page", "theme": "pirate"},
    "neon": {"frame": "neon", "ribbon": "tab", "bubble": "outline", "card": "neon", "button": "neon", "studs": False, "window": "deep", "theme": "arcane"},
    "minimal": {"frame": "minimal", "ribbon": "bar", "bubble": "square", "card": "minimal", "button": "minimal", "studs": False, "window": "deep", "theme": "neutral"},
    "lacquer": {"frame": "lacquer", "ribbon": "flat", "bubble": "square", "card": "lacquer", "button": "lacquer", "studs": False, "window": "deep", "theme": "royal"},
}


STYLES.update({name: {"frame": name, "ribbon": "sign", "bubble": "framed", "card": name, "button": name, "studs": False, "window": frames.BODY[f], "theme": frames.SAMPLES[f]} for name, f in zip(MATERIALS, frames.FAMILIES)})


def material(part: str) -> str | None:
    """The family of pack_frames behind a frame, card or button name; None for the flat ones."""
    return ("lacquer" if part == "lacquered" else part) if part in MATERIALS else None


def style(value: Any, look: Any = None) -> dict[str, Any]:
    """A complete set of parts from a name or {"base": name, part: choice}. "auto" picks the material that fits the theme `look`."""
    if value is None:
        value = "fantasy"
    auto = lambda: MATERIALS[frames.FAMILIES.index(frames.for_theme(look if look is not None else "neutral"))]
    if value == "auto":
        value = auto()
    elif isinstance(value, dict) and value.get("base") == "auto":
        value = {**value, "base": auto()}
    if isinstance(value, dict) and value.get("_done"):
        return value
    extra = dict(value) if isinstance(value, dict) else {"base": value}
    base = extra.pop("base", "fantasy")
    if base not in STYLES:
        raise ValueError(f"unknown style {base!r}; use one of {', '.join(STYLES)}")
    for key, choice in extra.items():
        if key not in PARTS:
            raise ValueError(f"unknown style part {key!r}; use {', '.join(PARTS)}")
        if choice not in PARTS[key]:
            raise ValueError(f"style part {key}: {choice!r} is not one of {', '.join(map(str, PARTS[key]))}")
    return {**STYLES[base], **extra, "_done": True}


# ---- helpers ---------------------------------------------------------------------------------
def _surface(t: art.Theme, body: str) -> tuple[str, int]:
    return (t.page, 4) if body == "page" else (t.deep, t.deep_level)


def _shape(w: int, h: int, cuts: tuple[int, int, int, int], paint) -> art.Sprite:
    """paint(d, x, y) -> cell for every pixel inside a box whose corners (top left, top right, bottom right, bottom left) are cut.
    d is the distance to the edge, also along the cut corners."""
    s = art.Sprite(w, h)
    for y in range(h):
        for x in range(w):
            right, low = w - 1 - x, h - 1 - y
            d = min(x, y, right, low, x + y - cuts[0], right + y - cuts[1], right + low - cuts[2], x + low - cuts[3])
            if d >= 0:
                cell = paint(d, x, y)
                if cell:
                    s.set(x, y, *cell)
    return s


def _lit(x, y, w, h) -> bool:
    return x <= y and x < w - 1 - y or y < x and y < h - 1 - x


def _brackets(s: art.Sprite, w: int, h: int, cut: int, ramp: str, level: int, long: int = 14) -> None:
    """Bright corner marks at the two cut corners of the tech style."""
    long = min(long, w // 3, max(3, h // 2))
    for i in range(cut, cut + long):
        s.set(i, 0, ramp, level), s.set(w - 1 - i, h - 1, ramp, level)
    for i in range(cut, cut + max(3, long // 2)):
        s.set(0, i, ramp, level), s.set(w - 1, h - 1 - i, ramp, level)
    for i in range(cut + 1):
        s.set(i, cut - i, ramp, level), s.set(w - 1 - i, h - 1 - cut + i, ramp, level)


# ---- windows ---------------------------------------------------------------------------------
def window(w: int, h: int, look: Any = "neutral", kind: Any = "fantasy", body: str = "page") -> Image.Image:
    """The whole window. body: page (light), deep (dark) or none (open)."""
    parts, t = style(kind), art.theme(look)
    frame = parts["frame"]
    if frame == "fantasy":
        return art.panel(w, h, look, body, parts["studs"]).image()
    if material(frame):
        return frames.window(w, h, look, material(frame), body).image()
    name, level = _surface(t, body)
    empty = body == "none"
    if frame == "tech":
        def paint(d, x, y):
            if d == 0:
                return t.frame, 1
            if d == 1:
                return "ink", 0
            if empty:
                return None
            if d == 2:
                return name, max(0, level - 1)
            return name, min(5, level + 1) if x % 8 == 4 and y % 8 == 4 and body == "deep" else level
        s = _shape(w, h, (9, 0, 9, 0), paint)
        _brackets(s, w, h, 9, t.accent, 4, 26)
    elif frame == "stone":
        r = random.Random(w * 1000 + h)
        chips = {(r.randrange(w), r.randrange(h)) for _ in range((w + h) // 3)}

        def paint(d, x, y):
            if d == 0:
                return "ink", 0
            if d < 8:
                along, across = (x, min(y, h - 1 - y)) if min(y, h - 1 - y) < min(x, w - 1 - x) else (y, min(x, w - 1 - x))
                corner = min(x, w - 1 - x) < 14 and min(y, h - 1 - y) < 14
                seam = not corner and along % 22 == 14 or corner and (min(x, w - 1 - x) == 13 or min(y, h - 1 - y) == 13)
                if seam:
                    return t.frame, 0
                if (x, y) in chips:
                    return t.frame, 1
                top = _lit(x, y, w, h)
                return t.frame, (4 if top else 2) if across == 1 else (1 if top else 0) if across == 7 else (3 if corner else 2) + (0 if (along // 22) % 3 else -1)
            if empty:
                return None
            return ("ink", 0) if d == 8 and _lit(x, y, w, h) else (name, level)
        s = _shape(w, h, (0, 0, 0, 0), paint)
        for cx, cy in ((3, 3), (w - 11, 3), (3, h - 11), (w - 11, h - 11)):
            s.text([".1111...", "1....4..", "1....4..", "1....4..", "1....4..", ".4444...", "........"], cx + 1, cy + 1, [t.frame])
    elif frame == "parchment":
        r = random.Random(w * 7 + h)
        edge = {side: _torn(r, n) for side, n in (("l", h), ("r", h), ("t", w), ("b", w))}
        stains = [(r.randrange(w), r.randrange(h), r.randrange(6, 15)) for _ in range(5)]
        dark = (t.page, 1) if body != "deep" else (t.deep, 0)

        def paint(d, x, y):
            d = min(x - edge["l"][y], w - 1 - edge["r"][y] - x, y - edge["t"][x], h - 1 - edge["b"][x] - y)
            if d < 0:
                return None
            if d == 0:
                return dark
            if empty and d > 6:
                return None
            if d < 3:
                return name, max(0, level - 2)
            if d < 6 and (x * 3 + y * 5) % 7 < 7 - d:
                return name, max(0, level - 1)
            for cx, cy, size in stains:
                far = ((x - cx) ** 2 + (y - cy) ** 2) ** .5
                if size - 1 < far < size and (x + y) % 3:
                    return name, max(0, level - 1)
            return name, level
        s = _shape(w, h, (0, 0, 0, 0), paint)
    elif frame == "neon":
        def paint(d, x, y):
            gap = y in (0, 1, 2, 3, 4) and w * 2 // 3 < x < w * 2 // 3 + 12 or y >= h - 5 and w // 4 < x < w // 4 + 12
            if d == 0 or d == 4:
                return t.accent, 0
            if d in (1, 3):
                return t.accent, 0 if gap else 1
            if d == 2:
                return t.accent, 1 if gap else 4
            if empty:
                return None
            return name, max(0, level - 1) if d < 8 or y % 4 == 3 else level
        s = _shape(w, h, (6, 6, 6, 6), paint)
    elif frame == "minimal":
        def paint(d, x, y):
            if d == 0:
                return (name, max(0, level - 2)) if body == "page" else ("ink", 0)
            if empty:
                return None if d > 1 else (t.frame, 3)
            if y < 3:
                return t.accent, 3
            return (name, min(5, level + 1)) if d == 1 else (name, level)
        s = _shape(w, h, (2, 2, 2, 2), paint)
    else:                                                                       # lacquer
        def paint(d, x, y):
            if d == 0:
                return "ink", 0
            if d < 4:
                return t.accent, 2 if d == 1 and _lit(x, y, w, h) else 1 if d < 3 else 0
            if d == 4 or d == 7:
                return t.frame, 4 if _lit(x, y, w, h) else 2
            if empty:
                return None if d > 7 else (t.deep, t.deep_level)
            return name, level
        s = _shape(w, h, (0, 0, 0, 0), paint)
        fret = ["#########", "#.......#", "#.#####.#", "#.#...#.#", "#.#.#.#.#", "#.#.###.#", "#.#......", "#.#######", "#........"]
        for right in (0, 1):
            for low in (0, 1):
                for j, row in enumerate(fret):
                    for i, ch in enumerate(row):
                        x, y = 4 + i, 4 + j
                        s.set(w - 1 - x if right else x, h - 1 - y if low else y, *((t.frame, 4 if not low else 3) if ch == "#" else (t.accent, 1)))
    if parts["studs"]:
        gem = art.Sprite(7, 7).text(["..5..", ".543.", "54332", ".332.", "..2.."], 1, 1, [t.accent]).outline("ink")
        for x, y in ((0, 0), (w - 7, 0), (0, h - 7), (w - 7, h - 7)):
            s.paste(gem, x, y)
    return s.image()


def _torn(r: random.Random, n: int) -> list[int]:
    out, v = [], 1
    for i in range(n):
        if i % 3 == 0:
            v = max(0, min(3, v + r.choice((-1, 0, 0, 1))))
        out.append(v + (1 if i in (0, n - 1) else 0))
    return out


INSET = {"fantasy": 5, "tech": 3, "stone": 9, "parchment": 6, "neon": 6, "minimal": 3, "lacquer": 8, **{f: frames.INSET for f in MATERIALS}}   # width of the frame


# ---- header ----------------------------------------------------------------------------------
def header(w: int, size: int, look: Any, kind: Any, body: str) -> dict:
    """The plate behind a page title: {"image", "x", "y", "text_x", "text_y", "color", "shadow", "room"}; image may be None.
    size = width of the title text. Text positions are the top left corner of its capitals, in window pixels."""
    parts, t = style(kind), art.theme(look)
    ribbon, frame = parts["ribbon"], parts["frame"]
    light = ("paper", 5)
    centre = (w - size + 1) // 2
    if ribbon == "swallow":
        wide = min(w - 40, size + 40) // 2 * 2
        return {"image": art.ribbon(wide, look).image(), "x": (w - wide) // 2, "y": -5, "text_x": centre, "text_y": -2, "color": light, "shadow": True, "room": w - 70}
    if ribbon in ("flat", "tab"):
        wide = min(w - 30, size + (24 if ribbon == "flat" else 30)) // 2 * 2
        high, dark = 15, {"neon": 0, "tech": 0}.get(frame, 1)
        face = (t.accent, dark) if frame != "stone" else (t.frame, 1)

        def paint(d, x, y):
            if d == 0:
                return ("ink", 0) if frame != "neon" else (t.accent, 0)
            if d == 1:
                return (t.accent, 4) if frame == "neon" else (t.frame, 4 if y == 1 else 3 if ribbon == "tab" else 2)
            return face
        image = _shape(wide, high, (0, 0, 0, 0) if ribbon == "flat" else (5, 5, 0, 0), paint).image()
        y = -5 if ribbon == "flat" else -8
        return {"image": image, "x": (w - wide) // 2, "y": y, "text_x": centre, "text_y": y + 4, "color": light, "shadow": True, "room": w - 50}
    if ribbon == "bar":
        inset = INSET[frame]
        wide, high, start = w - 2 * inset, 15, inset
        name, level = _surface(t, body)

        def strip(d, x, y):
            if y == high - 1:
                return t.accent, 2
            if frame == "tech" and wide - 26 < x < wide - 8 and y in (7, 8) and (x - wide) % 6 > 1:
                return t.accent, 4 if x < wide - 14 else 2
            return name, min(5, level + 1) if body == "deep" else max(0, level - 1)
        cut = 8 if frame == "tech" else 0
        s = _shape(wide, high, (max(0, cut - 2), 0, 0, 0), strip)
        for j in range(3, 12):
            s.set(cut + 1, j, t.accent, 4), s.set(cut + 2, j, t.accent, 3)
        dark_text = body == "page"
        return {"image": s.image(), "x": start, "y": inset, "text_x": start + cut + 7, "text_y": inset + 4, "color": (t.accent, 1) if dark_text else (t.accent, 4) if frame == "tech" else light, "shadow": not dark_text, "room": w - 60}
    return {"image": None, "x": 0, "y": 0, "text_x": centre, "text_y": INSET[frame] + 3, "color": (t.accent, 1) if body == "page" else (t.accent, 4), "shadow": body != "page", "room": w - 40}


# ---- cards, buttons, bubbles -----------------------------------------------------------------
CARD_LOOKS = ("page", "deep", "accent", "chosen", "locked")


def card(w: int, h: int, look: Any, kind: Any, face: str) -> Image.Image:
    """A tile to put things on. face: page, deep, accent, chosen (highlighted) or locked."""
    if face not in CARD_LOOKS:
        raise ValueError(f"unknown card look {face!r}; use {', '.join(CARD_LOOKS)}")
    t, frame = art.theme(look), style(kind)["card"]
    deep = (t.deep, min(5, t.deep_level + 1))
    fill = {"page": (t.page, 5), "deep": deep, "accent": (t.accent, 1), "chosen": deep, "locked": ("ink", 1)}[face]
    mark = {"chosen": ("gold", 4) if t.accent != "gold" else ("snow", 5), "locked": ("ink", 3)}.get(face)
    if material(frame):
        return frames.tile(w, h, look, material(frame), face).image()
    if frame == "tech":
        s = _shape(w, h, (5, 0, 5, 0), lambda d, x, y: (mark or (t.frame, 1)) if d == 0 else fill)
        if face != "locked":
            _brackets(s, w, h, 5, *(mark or (t.accent, 4)), 10)
    elif frame == "stone":
        s = _shape(w, h, (2, 2, 2, 2), lambda d, x, y: ("ink", 0) if d == 0 else (mark if mark else (t.frame, 3 if _lit(x, y, w, h) else 1)) if d == 1 else (t.frame, 0) if d == 2 and _lit(x, y, w, h) else fill)
    elif frame == "parchment":
        r = random.Random(w * 31 + h)
        side = _torn(r, max(w, h))
        line = mark or ((t.page, 1) if face == "page" else (t.frame, 1))

        def paint(d, x, y):
            d = min(x - side[y] // 2, y - side[x] // 2, w - 1 - x - side[-y - 1] // 2, h - 1 - y - side[-x - 1] // 2)
            return None if d < 0 else line if d == 0 else (fill[0], max(0, fill[1] - 1)) if d == 1 else fill
        s = _shape(w, h, (1, 1, 1, 1), paint)
    elif frame == "neon":
        s = _shape(w, h, (3, 3, 3, 3), lambda d, x, y: (t.accent, 0) if d == 0 and face != "locked" else (mark or (t.accent, 3)) if d == 1 else fill)
    elif frame == "minimal":
        s = _shape(w, h, (2, 2, 2, 2), lambda d, x, y: (mark or (fill[0], max(0, fill[1] - 1))) if d == 0 else (mark or (t.accent, 3)) if x < 3 and face != "locked" else fill)
    else:                                                                       # lacquer
        s = _shape(w, h, (0, 0, 0, 0), lambda d, x, y: ("ink", 0) if d == 0 else (mark or (t.frame, 3)) if d == 1 and not (min(x, w - 1 - x) in (4, 5) or min(y, h - 1 - y) in (4, 5)) or d == 3 and False else fill)
        for x, y in ((2, 2), (w - 5, 2), (2, h - 5), (w - 5, h - 5)):
            s.rect(x, y, 3, 3, *(mark or (t.frame, 4))), s.set(x + 1, y + 1, *fill)
    return s.image()


def button(w: int, h: int, look: Any, kind: Any, state: str = "normal", ramp: str | None = None, rich: bool = False, beat: int = 0) -> Image.Image:
    """state: normal, hover, pressed, disabled. White text with a shadow reads on every face. Corners stay within 4 px (nine-slicing).
    rich: the materials may put nails, gems and arrows on the first and last 9 px; beat is the frame of their hover animation."""
    part = style(kind)["button"]
    if part == "fantasy":
        return art.button(w, h, look, state, ramp).image()
    if material(part):
        return frames.button(w, h, look, material(part), state, ramp, rich, beat).image()
    t = art.theme(look)
    if state not in ("normal", "hover", "pressed", "disabled"):
        raise ValueError(f"unknown button state {state!r}")
    off, lift = state == "disabled", {"normal": 0, "hover": 1, "pressed": -1, "disabled": 0}[state]
    face = "ink" if off else ramp or t.accent
    base = 2 if off else 1 + lift
    rim = ("ink", 3) if off else (ramp or t.accent, min(5, 3 + 2 * lift)) if part in ("tech", "neon") else (t.frame, min(5, 3 + 2 * lift))
    if part == "tech":
        s = _shape(w, h, (3, 0, 3, 0) if w > 8 else (1, 1, 1, 1), lambda d, x, y: ("ink", 0) if d == 0 else rim if d == 1 else (face, base + 1) if y < h // 2 else (face, base))
    elif part == "neon":
        s = _shape(w, h, (2, 2, 2, 2), lambda d, x, y: (face, 0) if d == 0 else rim if d == 1 else (face, max(0, base - 1)) if d == 2 or state != "hover" else (face, base - 1))
    elif part == "stone":
        s = _shape(w, h, (1, 1, 1, 1), lambda d, x, y: ("ink", 0) if d == 0 else (rim if y == 1 or x == 1 else (rim[0], max(0, rim[1] - 2))) if d == 1 else (face, max(0, base - 1)) if y >= h - 4 and state != "pressed" else (face, base))
    elif part == "minimal":
        s = _shape(w, h, (2, 2, 2, 2), lambda d, x, y: ("ink", 0) if d == 0 else (face, base + 1) if d == 1 and state == "hover" else (face, base + (0 if off else 1)))
    elif part == "parchment":
        s = _shape(w, h, (2, 2, 2, 2), lambda d, x, y: ("ink", 0) if d == 0 else (face, max(0, base)) if d < 3 and (x + y) % 2 else (face, base + 1))
    else:                                                                       # lacquer
        s = _shape(w, h, (0, 0, 0, 0), lambda d, x, y: ("ink", 0) if d == 0 else (face, base) if d == 1 else rim if d == 2 and min(x, w - 1 - x) != 3 else (face, base))
    return s.image()


def bubble(w: int, h: int, look: Any, kind: Any, tail: str = "left", body: str = "page") -> Image.Image:
    """Box for spoken text. The 7 px tail is part of the width (left, right) or absent (none)."""
    part, t = style(kind)["bubble"], art.theme(look)
    pad = 7 if tail in ("left", "right") else 0
    inner = w - pad
    fill = (t.page, 5) if body == "page" else (t.deep, max(0, t.deep_level - 1))
    if part == "framed":
        rim = frames.material(material(style(kind)["frame"]) or "timber", look)
        s = _shape(inner, h, (3, 3, 3, 3), lambda d, x, y: ("ink", 0) if d == 0 else (rim, 4 if y == 1 or x == 1 else 2) if d == 1 else (rim, 1) if d == 2 else (fill[0], max(0, fill[1] - 1)) if d == 3 and (x < 5 or y < 5) else fill)
        s = art.Sprite(w, h).paste(s, pad if tail == "left" else 0, 0)
        for i in range(8 if pad else 0):
            for j in range(-i, i + 1):
                cell = ("ink", 0) if abs(j) == i else (rim, 4 if j < 0 else 2) if abs(j) == i - 1 else fill
                s.set(i if tail == "left" else w - 1 - i, 16 + j, *cell)
        for j in range(-6, 7) if pad else ():
            for i in (7, 8, 9):
                if abs(j) < 5 + (i == 7):
                    s.set(i if tail == "left" else w - 1 - i, 16 + j, *fill)
        return s.image()
    edge = {"speech": ("ink", 0), "cut": (t.accent, 3), "square": ("ink", 0), "outline": (t.accent, 2 if body == "page" else 3)}[part]
    second = {"speech": (t.accent, 2), "cut": fill, "square": (t.frame, 3), "outline": fill}[part]
    cuts = {"speech": (3, 3, 3, 3), "cut": (7, 0, 7, 0), "square": (0, 0, 0, 0), "outline": (2, 2, 2, 2)}[part]
    box = _shape(inner, h, cuts, lambda d, x, y: edge if d == 0 else ((second[0], second[1] + 1) if part == "speech" and (y == 1 or x == 1) else second) if d == 1 else fill)
    s = art.Sprite(w, h).paste(box, pad if tail == "left" else 0, 0)
    if pad:
        for i in range(7):
            for j in range(-i, i + 1):
                s.set(i if tail == "left" else w - 1 - i, 16 + j, *(edge if abs(j) == i else second if abs(j) >= i - 1 else fill))
        for j in range(-4, 5):
            for i in (7, 8):
                s.set(i if tail == "left" else w - 1 - i, 16 + j, *fill)
    return s.image()


def divider(w: int, look: Any, kind: Any) -> Image.Image:
    t, frame = art.theme(look), style(kind)["frame"]
    s = art.Sprite(w, 5)
    if material(frame):                                                         # a groove with a gem between two leaves
        rim, dark = frames.trim(material(frame), look), style(kind)["window"] == "deep"
        rim = frames.material(material(frame), look) if rim in ("steel", "snow") else rim
        for x in range(w):
            if abs(x - w // 2) > 7:
                s.set(x, 2, rim, (3 if dark else 2) if min(x, w - 1 - x) > 5 else 4 - dark), s.set(x, 3, rim if dark else t.page, 1 if dark else 5)
        s.text(["....4....", "44.454.33", ".4454333.", "44.343.33", "....2...."], w // 2 - 4, 0, [rim])
        s.rect(0, 1, 2, 3, rim, 3), s.rect(w - 2, 1, 2, 3, rim, 2)
        return s.image()
    for x in range(w):
        if frame == "tech":
            s.set(x, 2, *((t.accent, 4) if x < 12 or x >= w - 12 else (t.frame, 1)))
        elif frame == "stone":
            s.set(x, 2, "ink", 0), s.set(x, 3, t.frame, 3)
        elif frame == "neon":
            s.set(x, 1, t.accent, 1), s.set(x, 2, t.accent, 4), s.set(x, 3, t.accent, 1)
        elif frame == "parchment":
            s.set(x, 2 + (x // 9) % 2, t.page, 1) if x % 9 < 7 else None
        else:
            s.set(x, 2, t.frame if frame == "lacquer" else t.accent, 3)
    if frame == "lacquer":
        s.rect(w // 2 - 2, 0, 5, 5, t.frame, 3), s.rect(w // 2 - 1, 1, 3, 3, t.accent, 1)
    return s.image()


# ---- look at a style -------------------------------------------------------------------------
def sheet(kind: Any = "fantasy", look: Any = None, scale: int = 3) -> Image.Image:
    parts = style(kind, look)
    look = look or parts["theme"]
    t = art.theme(look)
    if material(parts["frame"]):
        return frames.sheet(material(parts["frame"]), look, scale)
    out = Image.new("RGBA", (330, 214), (70, 84, 78, 255))

    def words(text, x, y, name, level, shadow=True):
        s = art.write(art.Sprite(130, 14), 0, 3, text, name, level, ("ink", 0) if shadow else None)
        out.alpha_composite(s.image(), (x, y - 3))
    for i, body in enumerate(("page", "deep")):
        x, dark = 8 + 162 * i, body == "deep"
        out.alpha_composite(window(152, 104, look, kind, body), (x, 14))
        head = header(152, art.text_width("Harbour"), look, kind, body)
        if head["image"]:
            out.alpha_composite(head["image"], (x + head["x"], 14 + head["y"]))
        words("Harbour", x + head["text_x"], 14 + head["text_y"], *head["color"], head["shadow"])
        for j, face in enumerate((body, "accent", "chosen", "locked")):
            out.alpha_composite(card(31, 24, look, kind, face), (x + 11 + 33 * j, 40))
        out.alpha_composite(divider(128, look, kind), (x + 12, 67))
        out.alpha_composite(bubble(130, 34, look, kind, "left", body), (x + 11, 76))
        words("Đường về đảo", x + 26, 88, *(("paper", 5) if dark else ("ink", 1)), dark)
    for i, state in enumerate(("normal", "hover", "pressed", "disabled")):
        out.alpha_composite(button(74, 20, look, kind, state), (8 + 79 * i, 126))
        words(state.capitalize(), 24 + 79 * i, 132, "paper", 5 if state != "disabled" else 2)
    out.alpha_composite(art.bar(150, 8, .6, t.accent, look).image(), (8, 152))
    for i, name in enumerate(list(art.ICON_NAMES)):
        if i < 78:
            out.alpha_composite(art.Sprite(11, 11).paste(art.icon(name), 1, 1).outline("ink").image(), (8 + 12 * (i % 26), 166 + 13 * (i // 26)))
    return out.resize((out.width * scale, out.height * scale), Image.NEAREST)


def read_theme(value: str | None) -> Any:
    """A theme name, a JSON object or a JSON file."""
    if value and value.lstrip().startswith("{"):
        return json.loads(value)
    if value and value.endswith(".json"):
        return json.loads(Path(value).read_text(encoding="utf-8"))
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="styles and their parts")
    p = commands.add_parser("sheet", help="draw every part of a style")
    p.add_argument("out"), p.add_argument("--style", default="fantasy", help="name or JSON"), p.add_argument("--theme", help="name, JSON or a JSON file"), p.add_argument("--scale", type=int, default=3)
    args = parser.parse_args(argv)
    if args.command == "list":
        for name, parts in STYLES.items():
            print(f"{name}: " + ", ".join(f"{k} {v}" for k, v in parts.items()))
        print("parts: " + "; ".join(f"{k}: {', '.join(map(str, v))}" for k, v in PARTS.items()))
        print("themes: " + ", ".join(art.THEMES) + "\nauto: the material that fits the theme; pack_frames.py list tells which")
        return 0
    try:
        sheet(read_theme(args.style), read_theme(args.theme), args.scale).save(args.out)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

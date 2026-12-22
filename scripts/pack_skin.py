#!/usr/bin/env python3
"""Replacements for the sprites of the vanilla interface: hearts, armour, food, air, hotbar, XP bar, boss bars, toasts, tooltip, slot cursor.

    python pack_skin.py sheet out.png --look hearts --family timber --theme autumn      # a HUD on an empty screen, enlarged

pack_kit.py calls it for "interface" in a description. These files lie in assets/minecraft, so they change the game for everybody
who has the pack; nothing is written unless the description asks for it. Three HUD looks:
    hearts   the vanilla rows in new shapes; the game itself fills them, no functions needed
    orbs     two glass globes beside the hotbar; the vanilla rows become invisible and pack_kit draws the globes
    cells    slanted energy cells on two plates above the hotbar, also drawn by pack_kit
Needs Pillow. Guide: references/gui-hud-and-vfx.md.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_art as art  # noqa: E402
import pack_frames as frames  # noqa: E402
import pack_icons as icons  # noqa: E402
from pack_art import Sprite  # noqa: E402

LOOKS = ("hearts", "orbs", "cells")
PARTS = ("hud", "hotbar", "xp", "boss_bars", "toasts", "tooltip", "cursor")
ROOT = "assets/minecraft/textures/gui/sprites/"

# 9x9, one per kind of life. 0-5 first ramp, a-f second. The empty container is made from the outline.
LIFE = {
    "heart": [".00...00.", "0440.0330", "045443320", "054443320", "044433320", ".0433320.", "..03320..", "...020...", "....0...."],
    "gem": ["...000...", "..05430..", ".0554430.", "055444330", "045443320", "044433220", ".0443220.", "..03220..", "...000..."],
    "drop": ["....0....", "...050...", "..05440..", "..05430..", ".0544330.", "045443320", "044433220", ".0332220.", "..00000.."],
    "blossom": ["...000...", "..05440..", ".0054300.", "0540e0330", "044eee330", "0330e0220", ".0444330.", "0433.3220", ".00...00."],
    "vial": ["..00000..", "...0d0...", "...0a0...", "..05440..", ".0544430.", "054443320", "054433320", "043332220", ".0000000."],
    "cell": ["000000000", "055444330", "054444320", "054443320", "044443320", "044433320", "043333220", "033322220", "000000000"],
}
FOOD = {
    "drumstick": ["...0000..", "..045430.", ".04544330", ".04443320", ".04433320", "..033220.", ".0a0000..", "0aba.....", ".00......"],
    "bread": ["....000..", "..005440.", ".05a44430", ".0444a320", "05a443320", "0444a320.", "0433320..", ".00000...", "........."],
    "berry": ["...0b0...", "..0bab0..", ".0540430.", "055443320", "054443320", "044433320", ".0433220.", "..02220..", "...000..."],
    "fish": [".........", "..0000..0", ".0554400a", "05e443320", "054443320", ".03332200", "..0000..0", ".........", "........."],
    "cell": ["000000000", "0aaaaaaa0", "0a44443a0", "0a44433a0", "0a44433a0", "0a44333a0", "0a33332a0", "0aaaaaaa0", "000000000"],
}
ARMOUR = {
    "shield": ["000000000", "054404430", "054404430", "054404320", "055000320", "044403320", ".0440330.", "..04030..", "...000..."],
    "plate": [".000.000.", "054000430", "054444330", "005443300", ".0444330.", ".0444330.", ".0433320.", ".0333220.", "..00000.."],
    "scale": ["000000000", "054054043", "044044033", "000000000", "405405430", "404404330", "000000000", ".0440330.", "..00000.."],
    "cell": ["....0....", "...050...", "..05440..", ".0544430.", "054444330", ".0444330.", "..04330..", "...030...", "....0...."],
}
BUBBLE = ["..00000..", ".0544430.", "054433330", "045333330", "043333330", "043333240", ".0333430.", "..00000..", "........."]
BY_FAMILY = {"candy": ("heart", "berry", "scale"), "frost": ("gem", "drumstick", "scale"), "hull": ("cell", "cell", "cell"), "bough": ("heart", "berry", "shield"), "reef": ("drop", "fish", "scale"), "tome": ("vial", "bread", "plate"),
             "scroll": ("heart", "fish", "shield"), "lacquer": ("heart", "berry", "scale"), "bone": ("heart", "drumstick", "plate"), "iron": ("vial", "drumstick", "plate")}


def _small(rows, *ramps) -> Sprite:
    return Sprite(9, 9).text(rows, 0, 0, list(ramps))


def _clear(w, h):
    return Image.new("RGBA", (w, h))


def _half(s: Sprite, right=False) -> Sprite:
    out = Sprite(s.w, s.h)
    out.px = {(x, y): c for (x, y), c in s.px.items() if (x >= 4 if right else x <= 4)}
    return out


def _bright(s: Sprite, add=1) -> Sprite:
    out = Sprite(s.w, s.h)
    out.px = {p: (r, min(5, l + add) if l else 0, d) for p, (r, l, d) in s.px.items()}
    return out


def _socket(rows, ramp="ink", line=("ink", 0)) -> Sprite:
    """The empty holder of a heart or shield: its outline with a dark hollow."""
    s = Sprite(9, 9)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == "0" or c != "." and (x in (0, 8) or y in (0, 8)):
                s.set(x, y, *line)
            elif c != ".":
                s.set(x, y, ramp, 1 if y and rows[y - 1][x] in ".0" else 2)
    return s


def life_colour(look) -> str:
    return "blood"


def hearts(look="neutral", fam="auto", life=None, food=None, armour=None) -> dict[str, Image.Image]:
    """All sprites of the three rows and the bubbles, by their vanilla names below hud/."""
    fam = frames.family(fam, look)
    own = BY_FAMILY.get(fam, ("heart", "drumstick", "shield"))
    for value, table, what in ((life, LIFE, "life"), (food, FOOD, "food"), (armour, ARMOUR, "armour")):
        if value is not None and value not in table:
            raise ValueError(f"interface {what}: {value!r} is not one of {', '.join(table)}")
    heart, meal, plate = LIFE[life or own[0]], FOOD[food or own[1]], ARMOUR[armour or own[2]]
    out: dict[str, Image.Image] = {}
    second = "gold"
    kinds = {"": "blood" if fam != "hull" else "neon", "poisoned_": "moss", "withered_": "obsidian", "absorbing_": "gold", "frozen_": "ice", "vehicle_": "autumn"}
    for kind, ramp in kinds.items():
        full = _small(heart, ramp, second)
        for hard in ("", "hardcore_") if kind != "vehicle_" else ("",):
            s = Sprite(9, 9).paste(full, 0, 0)
            if hard:                                                       # hardcore: two dark eyes, as in the original game
                for x in (3, 5):
                    s.set(x, 3, "ink", 0), s.set(x, 4, "ink", 0)
            for blink in ("", "_blinking") if kind != "vehicle_" else ("",):
                t = _bright(s) if blink else s
                out[f"heart/{kind}{hard}full{blink}"], out[f"heart/{kind}{hard}half{blink}"] = t.image(), _half(t).image()
    holder = _socket(heart)
    for hard in ("", "_hardcore"):
        out[f"heart/container{hard}"], out[f"heart/container{hard}_blinking"] = holder.image(), _socket(heart, "ink", ("snow", 5)).image()
    out["heart/vehicle_container"] = holder.image()
    metal = {"iron": "steel", "gilt": "gold", "brass": "brass", "scroll": "brass", "candy": "ice", "hull": "silver"}.get(fam, "silver")
    s = _small(plate, metal)
    out |= {"armor_full": s.image(), "armor_half": Sprite(9, 9).paste(_socket(plate), 0, 0).paste(_half(s), 0, 0).image(), "armor_empty": _socket(plate).image()}
    fill, bone = {"bread": ("straw", "gold"), "berry": ("blood", "leaf"), "fish": ("coral", "coral"), "cell": ("gold", "ink")}.get(food or own[1], ("autumn", "bone"))
    for tail, ramp in (("", fill), ("_hunger", "moss")):
        s = _small(meal, ramp, bone)
        out |= {f"food_full{tail}": s.image(), f"food_half{tail}": _half(s, True).image(), f"food_empty{tail}": _socket(meal, "ink" if not tail else "moss").image()}
    pop = Sprite(9, 9).text(["..5...5..", ".........", "5..4.4..5", "...3.3...", "..4...4..", "...3.3...", "5..4.4..5", ".........", "..5...5.."], 0, 0, ["ice"])
    out |= {"air": _small(BUBBLE, "ice").image(), "air_bursting": pop.image(), "air_empty": _socket(BUBBLE).image()}
    return out


def no_hearts() -> dict[str, Image.Image]:
    """The same names as empty pictures, for looks that draw their own bars."""
    return {k: _clear(9, 9) for k in hearts()}


# ---- hotbar and bars -------------------------------------------------------------------------------
def hotbar(look="neutral", fam="auto") -> dict[str, tuple[Image.Image, dict | None]]:
    fam, t = frames.family(fam, look), art.theme(look)
    mat, metal, night = frames.material(fam, look), frames.trim(fam, look), frames.deep(fam, look)
    if fam in ("lacquer", "tome"):
        metal = frames.trim(fam, look)

    def rail(w, h):
        s = Sprite(w, h)
        for y in range(h):
            for x in range(w):
                e, c = min(x, w - 1 - x), min(y, h - 1 - y)
                if e + c < 2:
                    continue
                level = 4 if y == 1 else 3 if y < h - 3 else 1 if y == h - 2 else 2
                if fam in ("timber", "bough", "reef", "scroll") and y in (1, h - 2) and frames.rnd(x // 6, y) > .5:
                    level -= 1
                if fam == "candy" and (x + y) % 10 < 5:
                    s.set(x, y, "snow", min(5, level + 1))
                    continue
                if fam == "frost" and (x + 2 * y) % 13 == 0:
                    level += 1
                if fam == "ruin" and frames.rnd(x // 3, y) > .78:
                    level -= 1
                s.set(x, y, mat, level)
        return s

    def well(s, x, y):
        for i in range(18):
            for j in range(18):
                edge = i in (0, 17) or j in (0, 17)
                if i in (0, 17) and j in (0, 17):
                    continue
                light = 0 if j == 0 or i == 0 else 3
                s.set(x + i, y + j, *((("ink", 0) if light == 0 else (mat, 4)) if edge else (frames.mix("ink", night, .5), 1 if j == 1 or i == 1 else 2 if j < 12 else 1)))
    bar = rail(182, 22)
    for i in range(9):
        well(bar, 2 + 20 * i, 2)
    for i in range(1, 9):                                                  # a stud where two wells meet
        for y in (1, 20):
            bar.set(20 * i, y, metal if metal not in ("snow",) else mat, 5), bar.set(20 * i + 1, y, metal if metal != "snow" else mat, 3)
    bar.outline("ink")
    for (x, y) in [p for p in bar.px if any((p[0] + a, p[1] + b) not in bar.px for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]:
        bar.set(x, y, "ink", 0)
    glow, strip = "gold" if t.accent != "gold" else "snow", Image.new("RGBA", (24, 23 * 6))
    for beat in range(6):                                                  # the cursor breathes: brackets move out and back by a pixel
        s, far = Sprite(24, 23), (0, 0, 1, 1, 1, 0)[beat]
        for i in range(2, 22):
            for x, y in ((i, 1), (i, 21), (1, i), (22, i)):
                if y < 23:
                    s.set(x, y, glow, 4 if y < 12 else 3)
            for x, y in ((i, 2), (i, 20), (2, i), (21, i)):
                if 2 <= y <= 20:
                    s.set(x, y, glow, 2)
        s.outline("ink")
        for fx in (0, 1):
            for fy in (0, 1):
                for i in range(6):
                    for x, y in ((i, 0), (0, i), (i, 1), (1, i)):
                        x, y = x + (not far), y + (not far)
                        s.set(23 - x if fx else x, 22 - y if fy else y, glow, 5 if min(x, y) - (not far) == 0 else 4)
        strip.paste(s.image(), (0, 23 * beat))
    out = {"hotbar": (bar.image(), None), "hotbar_selection": (strip, {"animation": {"frametime": 3, "width": 24, "height": 23}})}
    for side in ("left", "right"):
        s = rail(22, 22)
        well(s, 2, 2)
        for p in [p for p in s.px if any((p[0] + a, p[1] + b) not in s.px for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]:
            s.set(*p, "ink", 0)
        out[f"hotbar_offhand_{side}"] = Sprite(29, 24).paste(s, 0 if side == "left" else 7, 1).image(), None
    empty, full = Sprite(18, 18), Sprite(18, 18)
    blade = icons.medium("sword").px
    for (x, y), (r, l, _) in blade.items():
        empty.set(x + 3, y + 3, "ink", 1 if l else 0), full.set(x + 3, y + 3, r, l)
    out["hotbar_attack_indicator_background"], out["hotbar_attack_indicator_progress"] = (empty.image(), None), (full.image(), None)
    return out


def strip(w, look, fam, ramp, fill, ticks=0) -> Sprite:
    """A bar five pixels high: XP, jump and boss bars."""
    mat, s = frames.material(frames.family(fam, look), look), Sprite(w, 5)
    for x in range(w):
        for y in range(5):
            e = min(x, w - 1 - x)
            if e == 0 and y in (0, 4):
                continue
            if e == 0 or y in (0, 4):
                s.set(x, y, "ink", 0) if not fill else None
            elif e == 1 and not fill:
                s.set(x, y, mat, 5 - y)
            elif fill:
                level = {1: 5, 2: 4, 3: 2}[y]
                s.set(x, y, ramp, level - (frames.rnd(x // 4, y) > .8) + (x % 23 == 5 and y == 2))
            else:
                s.set(x, y, "ink", {1: 1, 2: 2, 3: 3}[y])
            if ticks and x % ticks == 0 and 1 < e and 0 < y < 4:
                s.set(x, y, "ink", 0 if not fill else 1) if not fill or y > 1 else None
    return s


BOSS = {"red": "blood", "blue": "ice", "green": "leaf", "pink": "petal", "purple": "violet", "white": "silver", "yellow": "gold"}


def boss_bars(look="neutral", fam="auto", keep=()) -> dict[str, Image.Image]:
    """The seven colours and the four notch overlays. keep: colours whose bar somebody else makes invisible."""
    out = {}
    for colour, ramp in BOSS.items():
        if colour not in keep:
            out[f"{colour}_background"], out[f"{colour}_progress"] = strip(182, look, fam, ramp, False).image(), strip(182, look, fam, ramp, True).image()
    for n in (6, 10, 12, 20):
        s = Sprite(182, 5)
        for i in range(1, n):
            x = round(182 * i / n)
            for y in range(1, 4):
                s.set(x, y, "ink", 0), s.set(x + 1, y, "ink", 4)
        out[f"notched_{n}_background"] = out[f"notched_{n}_progress"] = s.image()
    return out


# ---- toasts and cursor -----------------------------------------------------------------------------
def toasts(look="neutral", fam="auto") -> dict[str, tuple[Image.Image, dict | None]]:
    """Text of recipe and tutorial toasts is dark, so they stay light; the others are dark."""
    fam = frames.family(fam, look)
    out = {}
    for name, face, well in (("advancement", "deep", True), ("recipe", "page", True), ("tutorial", "page", False), ("now_playing", "deep", False)):
        s = frames.tile(160, 32, look, fam, face)
        if well:
            s.paste(frames.slot(look, fam, "accent" if name == "advancement" else "normal", 22, face), 5, 5)
        out[name] = s.image(), None if well else art.sprite_meta(160, 32, 8)
    out["system"] = frames.tile(160, 64, look, fam, "deep").image(), art.sprite_meta(160, 64, {"left": 17, "top": 30, "right": 8, "bottom": 8})
    return out


def cursor(look="neutral") -> dict[str, tuple[Image.Image, dict]]:
    """The mark under the mouse in every inventory: brackets that breathe. They stand on the edge of the slot, 2 px wide at most on its inner
    side, so that a number inside the slot stays readable."""
    beats, front = 6, Image.new("RGBA", (24, 24 * 6))
    for beat in range(beats):
        far, s = (1, 1, 0, 0, 0, 1)[beat], Sprite(24, 24)                     # the slot of 18 px begins at 3
        for fx in (0, 1):
            for fy in (0, 1):
                for i in range(6):
                    for x, y in ((i, 0), (0, i), (i, 1), (1, i)):
                        x, y = x + 1 + far, y + 1 + far
                        s.set(23 - x if fx else x, 23 - y if fy else y, "gold", 5 if min(x, y) == 1 + far else 3)
        s.outline("ink")
        front.paste(s.image(), (0, 24 * beat))
    back = Image.new("RGBA", (24, 24))
    back.paste((*art.ramp("snow")[5], 44), (4, 4, 20, 20))
    meta = art.sprite_meta(24, 24, 4)
    return {"slot_highlight_back": (back, meta), "slot_highlight_front": (front, {**meta, "animation": {"frametime": 3, "width": 24, "height": 24}})}


# ---- globes and cells for the HUD of pack_kit ----------------------------------------------------------
def orb(size: int, fill: float, ramp: str, look="neutral", fam="auto", mark: str | None = None) -> Sprite:
    """A glass globe in a ring of the material; the liquid stands `fill` high (0..1)."""
    fam, t = frames.family(fam, look), art.theme(look)
    mat, metal, s = frames.material(fam, look), frames.trim(fam, look), Sprite(size, size)
    mid, r = (size - 1) / 2, size / 2 - 1
    glass, level = r - 4, mid + (r - 4) * (1 - 2 * fill)
    for y in range(size):
        for x in range(size):
            dx, dy = x - mid, y - mid
            d = math.hypot(dx, dy)
            if d > r + .3:
                continue
            if d > glass:
                lit = -(dx + dy) / max(d, 1)
                ring = d - glass
                s.set(x, y, mat, 0 if ring < .9 else (4 if lit > .6 else 3 if lit > -.2 else 2 if lit > -.9 else 1) - (ring > 3) + (ring < 2 and lit < -.7))
                continue
            wave = level + (1 if (x // 3) % 3 == 1 else 0) * (0 < fill < 1)
            edge = d > glass - 2.2
            if y >= wave:
                v = 3 - (dy > glass * .45) - (edge and dy > 0) + (dx < 0 and dy < 0 and not edge)
                if y < wave + 1 and 0 < fill < 1:
                    v = 5
                elif frames.rnd(x // 2, y // 2, 11) > .955:
                    v = min(5, v + 1)
                s.set(x, y, ramp, max(1, v))
            else:
                s.set(x, y, "ink", 1 if edge else 2)
    for a in range(200, 256, 4):                                           # the reflection on the glass
        for q in (.72, .64):
            s.set(round(mid + glass * q * math.cos(math.radians(a))), round(mid + glass * q * math.sin(math.radians(a))), "snow", 5)
    s.set(round(mid + glass * .55), round(mid + glass * .55), ramp if fill > .3 else "ink", 5 if fill > .3 else 4)
    if mark:
        dark = icons.medium(mark)
        s.paste(dark, round(mid) - 5, size - 12)
    return s.outline("ink")


def orb_stand(size: int, look="neutral", fam="auto") -> Sprite:
    """Claws of the material that hold a globe from below; drawn behind it."""
    fam = frames.family(fam, look)
    mat, metal = frames.material(fam, look), frames.trim(fam, look)
    w = size + 12
    k = w / 52
    q = lambda *v: [round(a * k) for a in v]
    parts = [("poly", q(0, 47, 6, 40, 45, 40, 51, 47, 51, 51, 0, 51), mat, 3), ("poly", q(2, 40, 0, 26, 4, 14, 8, 20, 7, 30, 12, 42), mat, 3), ("poly", q(49, 40, 51, 26, 47, 14, 43, 20, 44, 30, 39, 42), mat, 2), ("disc", q(2, 41, 9, 48), metal, 4, "o"), ("disc", q(42, 41, 49, 48), metal, 4, "o")]
    return icons.drawn(parts, w, w)


def cells(w: int, h: int, fill: float, ramp: str, look="neutral", fam="auto", icon: str | None = None, count: int = 10, mirror=False, overlay=False) -> Sprite:
    """Slanted cells on a plate; the last lit one may be half full. overlay: only the lit upper half of the cells, to be laid over other cells."""
    fam, t = frames.family(fam, look), art.theme(look)
    mat, metal, s = frames.material(fam, look), frames.trim(fam, look), Sprite(w, h)
    slant = lambda y: (h - 1 - y) // 3
    left = 13 if icon else 3
    for y in () if overlay else range(h):
        for x in range(slant(y), w - (h - 1) // 3 + slant(y)):
            e = min(x - slant(y), w - (h - 1) // 3 + slant(y) - 1 - x)
            s.set(x, y, mat, 4 if y == 1 else 1 if y == h - 2 else 2) if 0 < y < h - 1 and e else s.set(x, y, "ink", 0)
    room = w - left - 5 - (h - 1) // 3
    pitch = room // count
    for i in range(count):
        part = max(0, min(1, fill * count - i))
        for y in range(2, h - 2):
            for x in range(pitch - 1):
                on = x < math.ceil(part * (pitch - 1))
                px = left + slant(y) + i * pitch + x
                if overlay and (not on or y > h // 2):
                    continue
                s.set(px, y, *((ramp, 5 if y == 2 else 4 if y < h // 2 else 3) if on else ("ink", 1 if y == 2 else 2)))
    if mirror:
        m = Sprite(w, h)
        m.px = {(w - 1 - x, y): c for (x, y), c in s.px.items()}
        s = m
    if icon:
        out = Sprite(w, max(h, 13))
        out.paste(s, 0, (out.h - h) // 2)
        if overlay:
            return out
        return out.paste(icons.medium(icon), w - 12 if mirror else 1, (out.h - 11) // 2)
    return s


def globe(size: int, fill: float, ramp: str, look="neutral", fam="auto", mark=None, overlay=False) -> Sprite:
    """The globe on its stand, (size + 12) wide and high. overlay: only a ring of light inside the glass, clockwise from the top."""
    if overlay:
        s, mid, glass = Sprite(size + 12, size + 12), (size - 1) / 2, size / 2 - 5
        for y in range(size):
            for x in range(size):
                far, turn = math.hypot(x - mid, y - mid), math.atan2(x - mid, mid - y) / math.tau % 1
                if glass - 2.6 < far <= glass and turn < fill:
                    s.set(x + 6, y, ramp, 5 if far <= glass - 1.3 else 3)
        return s
    return orb_stand(size, look, fam).paste(orb(size, fill, ramp, look, fam, mark), 6, 0)


def tracker(w: int, title: str, step: dict, icon: str, look="neutral", fam="auto") -> Sprite:
    """The note of a running quest: a board with a heading, a line of text, a bar and a count."""
    from pack_screens import wrap
    fam, t = frames.family(fam, look), art.theme(look)
    lines = wrap(step.get("text", ""), w - 16)
    h = 22 + 10 * len(lines) + (13 if "share" in step else 0) + 4
    s = Sprite(w + 8, max(h, 48) + 6)
    s.paste(frames.tile(w, h, look, fam, "deep"), 8, 5)
    s.paste(frames.tile(w - 14, 16, look, fam, "accent"), 20, 1).paste(icons.big(icon), 0, 0)
    art.write(s, 30, 5, title, "gold" if t.accent != "gold" else "paper", 4, ("ink", 0))
    y = 23
    for line in lines:
        art.write(s, 16, y, line, "paper", 5, ("ink", 0))
        y += 10
    if "share" in step:
        count = str(step.get("count", ""))
        room = w - 16 - (art.text_width(count) + 5 if count else 0)
        s.paste(frames.bar(room, 9, step["share"], look, fam, "leaf"), 16, y)
        art.write(s, w + 1, y + 1, count, "paper", 5, ("ink", 0), "right")
    return s


def boss_frame(look="neutral", fam="auto", icon="skull", title="") -> Sprite:
    """A setting for the 182x5 boss bar, 214 wide; the bar shows through at (16, 12)."""
    fam, t = frames.family(fam, look), art.theme(look)
    s, mat = Sprite(214, 28), frames.material(fam, look)
    for y in range(9, 21):
        for x in range(8, 206):
            e = min(y - 9, 20 - y)
            if not (12 <= y < 17 and 16 <= x < 198):
                s.set(x, y, mat, (4, 3, 2)[min(e, 2)] - (y > 16) - (x % 26 == 8) + (x % 26 == 9))
    for x in range(20, 198, 26):
        for y, level in ((9, 5), (20, 2)):
            s.set(x + 1, y, frames.trim(fam, look), level)
    for i, size in enumerate((5, 3, 1)):                                   # a point below the middle
        for x in range(-size, size + 1):
            s.set(107 + x, 21 + i, mat, 3 - i)
    s.outline("ink")
    for x in range(16, 198):
        for y in range(12, 17):
            s.clear(x, y)
    if title:
        w = art.text_width(title) + 22
        s.paste(frames.tile(w + w % 2, 12, look, fam, "accent"), 107 - (w + 1) // 2, 0)
        art.write(s, 107, 2, title, "paper", 5, ("ink", 0), "centre")
    head = icons.big(icon)
    return s.paste(head, 0, 3).paste(head, 190, 3)


def look_parts(hud: str, look, fam: str, second: dict | None = None) -> list[dict]:
    """The parts pack_kit has to draw for a HUD look. second replaces food on the right side, for example mana."""
    if hud == "hearts":
        return []
    right = {"source": "food", "ramp": "gold" if hud == "cells" else "autumn", "icon": "food", **(second or {})}
    # The game writes the level in the middle, 35 px above the edge, up to three digits: 11 px on both sides of the middle stay free.
    extra = {"id": "look_extra", "ramp": "gold", "source": "absorption", "overlay": True}
    if hud == "orbs":
        life = {"orb": 40, "x": -174, "bottom": 53}
        return [{"id": "look_life", **life, "ramp": "blood", "source": "health"}, {**extra, **life}, {"id": "look_food", "orb": 40, **{k: v for k, v in right.items() if k != "icon"}, "x": 122, "bottom": 53},
                {"id": "look_armour", "cells": [80, 9], "count": 10, "ramp": "silver", "icon": "shield", "x": -91, "bottom": 43, "source": "armor"}, {"id": "look_air", "cells": [80, 9], "count": 10, "ramp": "ice", "icon": "drop", "mirror": True, "x": 11, "bottom": 43, "source": "air", "hide_full": True}]
    life = {"cells": [82, 13], "count": 10, "icon": "heart", "x": -93, "bottom": 44}
    return [{"id": "look_life", **life, "ramp": "blood", "source": "health"}, {**extra, **life}, {"id": "look_food", "cells": [82, 13], "count": 10, **right, "mirror": True, "x": 11, "bottom": 44},
            {"id": "look_armour", "cells": [80, 9], "count": 10, "ramp": "ice", "icon": "shield", "x": -90, "bottom": 56, "source": "armor"}, {"id": "look_air", "cells": [80, 9], "count": 10, "ramp": "teal", "icon": "oxygen", "mirror": True, "x": 10, "bottom": 56, "source": "air", "hide_full": True}]


# ---- everything together -------------------------------------------------------------------------------
def sprites(look="neutral", style="auto", hud="hearts", life=None, food=None, armour=None, parts=PARTS, keep=()) -> dict[str, tuple[Image.Image, dict | None]]:
    """{path below gui/sprites without .png: (picture, .mcmeta or None)}."""
    if hud not in LOOKS:
        raise ValueError(f"interface hud: {hud!r} is not one of {', '.join(LOOKS)}")
    if set(parts) - set(PARTS):
        raise ValueError(f"interface: unknown part {', '.join(sorted(set(parts) - set(PARTS)))}; use {', '.join(PARTS)}")
    fam, out = frames.family(style, look), {}
    if "hud" in parts:
        rows = hearts(look, fam, life, food, armour) if hud == "hearts" else no_hearts()
        out |= {f"hud/{k}": (v, None) for k, v in rows.items()}
    if "hotbar" in parts:
        out |= {f"hud/{k}": v for k, v in hotbar(look, fam).items()}
    if "xp" in parts:
        out["hud/experience_bar_background"], out["hud/experience_bar_progress"] = (strip(182, look, fam, "leaf", False, 9).image(), None), (strip(182, look, fam, "leaf" if fam != "hull" else "neon", True, 9).image(), None)
        for name, ramp, fill in (("background", "gold", False), ("progress", "gold", True), ("cooldown", "blood", True)):
            out[f"hud/jump_bar_{name}"] = strip(182, look, fam, ramp, fill).image(), None
    if "hud" in parts:                                                      # the frames of potion effects in the upper right corner
        out["hud/effect_background"] = frames.tile(24, 24, look, fam, "deep").image(), None
        out["hud/effect_background_ambient"] = frames.tile(24, 24, look, fam, "deep", "ice").image(), None
    if "boss_bars" in parts:
        out |= {f"boss_bar/{k}": (v, None) for k, v in boss_bars(look, fam, keep).items()}
    if "toasts" in parts:
        out |= {f"toast/{k}": v for k, v in toasts(look, fam).items()}
    if "tooltip" in parts:
        back, frame, meta = frames.tooltip(look, fam)
        out |= {"tooltip/background": (back, meta), "tooltip/frame": (frame, meta)}
    if "cursor" in parts:
        out |= {f"container/{k}": v for k, v in cursor(look).items()}
    return out


def on_screen(done: dict, width=427, height=240, health=15, food=13, armour=12, xp=.62, chosen=2, level=27, ground=(96, 118, 104, 255)) -> Image.Image:
    """The vanilla layout of the lower screen edge, drawn with these sprites."""
    page, mid = Image.new("RGBA", (width, height), ground), width // 2

    def put(name, x, y, crop=None):
        if name in done:
            im, meta = done[name]
            beat = (meta or {}).get("animation")
            im = im.crop((0, 0, beat["width"], beat["height"])) if beat else im
            page.alpha_composite(im.crop(crop) if crop else im, (x, y))
    put("hud/hotbar", mid - 91, height - 22), put("hud/hotbar_selection", mid - 92 + 20 * chosen, height - 23), put("hud/hotbar_offhand_left", mid - 120, height - 23)
    put("hud/experience_bar_background", mid - 91, height - 29), put("hud/experience_bar_progress", mid - 91, height - 29, (0, 0, round(182 * xp), 5))
    for i in range(10):
        for name, value, x, y in (("heart/", health, mid - 91 + 8 * i, height - 39), ("armor_", armour, mid - 91 + 8 * i, height - 49), ("food_", food, mid + 82 - 8 * i, height - 39)):
            put("hud/" + name + ("container" if name == "heart/" else "empty"), x, y)
            if value > 2 * i:
                put("hud/" + name + ("full" if value > 2 * i + 1 else "half"), x, y)
        if i < 7:
            put("hud/air" if i < 6 else "hud/air_bursting", mid + 82 - 8 * i, height - 49)
    if level:                                                              # the game writes it itself, in this colour and at this place
        s, x = Sprite(width, height), mid - art.text_width(str(level)) // 2
        for dx, dy, colour in ((1, 0, "=#000000"), (-1, 0, "=#000000"), (0, 1, "=#000000"), (0, -1, "=#000000"), (0, 0, "=#80FF20")):
            art.write(s, x + dx, height - 35 + dy, str(level), colour, 3)
        page.alpha_composite(s.image())
    return page


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("sheet", help="the lower screen edge, toasts and boss bars")
    a.add_argument("out"), a.add_argument("--look", choices=LOOKS, default="hearts"), a.add_argument("--family", default="auto"), a.add_argument("--theme", default="autumn", help="name or JSON"), a.add_argument("--scale", type=int, default=3)
    v = p.parse_args(argv)
    try:
        look = json.loads(v.theme) if v.theme.startswith("{") else v.theme
        done = sprites(look, v.family, v.look)
        page = on_screen(done)
        for i, name in enumerate(("advancement", "recipe")):
            page.alpha_composite(done[f"toast/{name}"][0], (page.width - 162, 2 + 34 * i))
        for i, colour in enumerate(("red", "purple", "blue")):
            page.alpha_composite(done[f"boss_bar/{colour}_background"][0], (10, 12 + 12 * i))
            page.alpha_composite(done[f"boss_bar/{colour}_progress"][0].crop((0, 0, 120, 5)), (10, 12 + 12 * i))
        fam = frames.family(v.family, look)
        for i, (ramp, fill) in enumerate((("blood", .7), ("ice", .4))):
            page.alpha_composite(orb_stand(40, look, fam).image(), (10 + 60 * i, 80)), page.alpha_composite(orb(40, fill, ramp, look, fam).image(), (16 + 60 * i, 82))
            page.alpha_composite(cells(84, 11, fill, ramp, look, fam, ("heart", "bolt")[i], mirror=bool(i)).image(), (140 + 90 * i, 100))
        page.resize((page.width * v.scale, page.height * v.scale), Image.NEAREST).save(v.out)
    except (OSError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(v.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Minimap, full-screen world map, waypoints and guiding arrows for vanilla clients of 1.21.11, 26.3 and 26.4.

  python hud_map.py example > hud.json            a small configuration to edit
  python hud_map.py picture spawn.schem out.png   the map picture alone (--tint grass=#A7CE72, --scale 4)
  python hud_map.py build hud.json RESOURCES DATAPACK     resource pack part and data pack (--mc 26.3, or --mc all for every version)
  python hud_map.py look hud.json out.png         minimap, world map and every marker drawn offline, for judging the art
  python hud_map.py refresh RESOURCES             builds again if a .schem or the configuration changed (check: only says so, exit code 1)
  python hud_map.py strings RESOURCES             characters, colours and Java helpers for a plugin

The picture comes from a map of this kit (.schem or map_builder.Map). The shaders belong to core_shader_kit.py, features `minimap` and
`waypoints`: the client scrolls the map with its own camera position, so the server only sends which way the player looks.
Needs NumPy and Pillow. No Mojang file is read.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import core_shader_kit as csk

COLORS = json.loads((Path(__file__).resolve().parents[1] / "data" / "block-colors.json").read_text(encoding="utf-8"))
SKIP = re.compile(r"^(air|cave_air|void_air|light|barrier|structure_void|tripwire.*|.*_button|lever|string|.*pressure_plate|.*_wall_sign|.*_wall_banner|.*wall_torch|chain|iron_chain|.*_hanging_sign|ladder|vine|glow_lichen|end_rod|lightning_rod)$")
SMALL = re.compile(r"(short_grass|tall_grass|fern|seagrass|kelp|bush|sprouts|roots|petals|litter|wildflowers|dry_grass|sapling|carpet)")
FLOWER = re.compile(r"(poppy|dandelion|tulip|orchid|allium|bluet|daisy|cornflower|lily|rose|torchflower|peony|lilac|azalea|pitcher)")
LAMP = re.compile(r"(lantern|torch|campfire|glowstone|shroomlight|froglight|candle|lava|sea_lantern|redstone_lamp|^fire$|soul_fire|beacon)")
TINTS = {"grass": "#7FB069", "leaf": "#5E9A4B", "water": "#4C8FD6"}
INK, VOID = (38, 30, 44), (126, 170, 206)


class HudMapError(csk.KitError):
    """A configuration that cannot work, with the reason."""


# ---------------------------------------------------------------- the picture of a map

def _hsv_shift(rgb, light, warm=0.0):
    """Light goes towards warm white, shadow towards violet: the rule of the kit's pixel art."""
    rgb = np.asarray(rgb, float)
    light = np.asarray(light, float)[..., None]
    up = rgb + (np.array([255, 246, 214]) - rgb) * np.clip(light, 0, 1)
    down = rgb * (1 + np.clip(light, -1, 0)) + np.array([44, 30, 74]) * np.clip(-light, 0, 1) * 0.55
    return np.where(light >= 0, up, down)


def picture(m, tint=None, void=VOID) -> np.ndarray:
    """Top view, one pixel per block, RGBA. Alpha 250 marks lamps, which stay bright on the map at night. Heights become steps of light with
    short shadows, water gets darker with its depth, an island in the void gets a rim and lies over a pale sea of clouds."""
    tint = {**TINTS, **(tint or {})}
    grass, leaf, sea = (np.array(csk._rgb(tint[k]), float) for k in ("grass", "leaf", "water"))
    names = [p.partition("[")[0].removeprefix("minecraft:") for p in m.palette]
    skip = np.array([bool(SKIP.match(n)) for n in names])
    water = np.array([n in ("water", "seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column") for n in names])
    small = np.array([bool(SMALL.search(n) or FLOWER.search(n)) and not water[i] for i, n in enumerate(names)])
    lamp = np.array([bool(LAMP.search(n)) for n in names])
    table = np.zeros((len(names), 3))
    for i, n in enumerate(names):
        c = COLORS.get(n) or COLORS.get(re.sub(r"_(stairs|slab|wall|fence|fence_gate|trapdoor|door)$", "", n)) or [128] * 6
        table[i] = c[3:]
        if n in ("grass_block",):
            table[i] = grass
        elif n.endswith("leaves") and n not in ("cherry_leaves", "azalea_leaves", "flowering_azalea_leaves", "pale_oak_leaves"):
            table[i] = leaf if n not in ("spruce_leaves", "birch_leaves") else leaf * (0.82 if n[0] == "s" else 1.08)
        elif SMALL.search(n) and n.split("_")[-1] in ("grass", "fern") or n in ("vine", "lily_pad"):
            table[i] = grass * 0.9
    a = m.a
    solid = ~skip[a]
    ys = np.arange(m.h)[:, None, None]
    top = np.where(solid.any(0), (solid * ys).max(0), -1)
    zz, xx = np.mgrid[0:m.d, 0:m.w]
    first = a[np.maximum(top, 0), zz, xx]
    ground = solid & ~small[a]
    floor = np.where(ground.any(0), (ground * ys).max(0), top)
    under = a[np.maximum(floor, 0), zz, xx]
    wet = water[under] & (top >= 0)
    color = table[under].copy()
    tiny = small[first] & (top > floor)
    bloom = np.array([bool(FLOWER.search(n)) for n in names])[first]
    keep = np.where(bloom, 0.45, 0.85)[..., None]
    lonely = ~(wet | bloom)                                              # single odd ground blocks take the colour of their surroundings
    for shift, axis in (((1, 0)), ((-1, 0)), ((1, 1)), ((-1, 1))):
        lonely &= np.roll(under, shift, axis) != under
    around = sum(np.roll(color, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))) / 4
    color[lonely] = color[lonely] * 0.3 + around[lonely] * 0.7
    color[tiny] = (color * keep + table[first] * (1 - keep))[tiny]
    bed = solid & ~water[a]
    deep = np.where(wet, floor - np.where(bed.any(0), (bed * ys).max(0), 0), 0)
    color[wet] = sea * (1.12 - 0.07 * np.clip(deep[wet], 1, 6))[:, None]
    land = top >= 0
    height = np.where(land, floor, -40).astype(float)

    def at(dx, dz, src=height):
        return src[np.clip(zz + dz, 0, m.d - 1), np.clip(xx + dx, 0, m.w - 1)]
    slope = (height - at(-1, -1)) + 0.5 * (height - at(0, -1)) + 0.5 * (height - at(-1, 0))
    light = np.where(slope > 5, 0.24, np.where(slope > 0.4, 0.13, np.where(slope < -5, -0.24, np.where(slope < -0.4, -0.12, 0))))
    light = np.where(wet, 0, light)
    for step in range(1, 5):                                             # shadows fall to the south-east, longer behind tall things
        light = np.where(at(-step, -step) - height >= step * 2 + 1, np.minimum(light, -0.26), light)
    rolling = np.zeros_like(height)
    rows = height[land]
    if rows.size:
        low, high = np.percentile(rows, [4, 97])
        rolling = np.clip((height - low) / max(high - low, 1), 0, 1) * 0.10 - 0.03
    shore = wet & ((at(1, 0, wet.astype(float)) < 1) | (at(-1, 0, wet.astype(float)) < 1) | (at(0, 1, wet.astype(float)) < 1) | (at(0, -1, wet.astype(float)) < 1))
    light = light + np.where(wet, np.where(shore, 0.16, 0), rolling)
    grey = color.mean(-1, keepdims=True)
    color = np.clip(grey + (color - grey) * 1.22, 0, 255)               # average colours are duller than the block looks
    out = _hsv_shift(color, light)
    out = np.round(out / 9) * 9                                          # few steps, no noise
    rgba = np.zeros((m.d, m.w, 4), np.uint8)
    rgba[..., :3] = np.clip(out, 0, 255)
    rgba[..., 3] = 255
    glow = lamp[first] & land
    crowd = sum(np.roll(np.roll(glow, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1)) > 3
    rgba[glow & (~crowd | ((xx + zz) % 3 == 0))] = (255, 214, 130, 250)
    off = ~land
    if off.any():
        void = np.array(void, float)
        near = land.copy()
        for _ in range(1):
            near |= np.roll(near, 1, 0) | np.roll(near, -1, 0) | np.roll(near, 1, 1) | np.roll(near, -1, 1)
        shade = np.roll(land, (5, 4), (0, 1)) & off
        rgba[off, :3] = void
        rgba[shade, :3] = void * 0.86 + np.array([60, 50, 110]) * 0.10
        rgba[near & off, :3] = INK
    return rgba


# ---------------------------------------------------------------- hand-drawn parts

RAMPS = {  # five steps from shadow to light, shadows towards violet, lights towards warm white
    "ink": ("#17121C", "#261E2C", "#3A2E3E", "#54444F", "#75616A"), "wood": ("#3A2230", "#5E3636", "#8A5440", "#B57A50", "#DBA76C"),
    "gold": ("#5E3230", "#9A5A32", "#D9932F", "#F6C64C", "#FFEFA0"), "paper": ("#8A6A5C", "#BF9C78", "#E3CB9E", "#F4E4BE", "#FFF8E2"),
    "red": ("#4E1A36", "#8A2A3C", "#C9433F", "#EF6E50", "#FFB089"), "green": ("#1C3A40", "#2C6248", "#4E9550", "#86C25C", "#CDEB8B"),
    "blue": ("#202850", "#2E4A8A", "#3F7FC4", "#66B5E8", "#B4E8FA"), "violet": ("#2E1C50", "#533088", "#8450C0", "#B47EE4", "#E4BEFA"),
    "teal": ("#163848", "#1F6068", "#2F958C", "#5CC9AC", "#B4F0D0"), "pink": ("#4E1E44", "#8E3560", "#D2607F", "#F297A2", "#FFD3CC"),
    "stone": ("#2C2A3C", "#4A4A5C", "#72747F", "#A0A3A6", "#D3D5CE"), "snow": ("#5C6A94", "#8FA4C4", "#BFD3E2", "#E4F0F2", "#FFFFFF")}
# 11 x 11 drawings. 1 to 5 = steps of the marker's own colour, a to e = steps of white and grey, A to E = gold, x = ink.
ICONS = {
    "house": ["...........", ".....5.....", "....444....", "...43334...", "..4333333..", ".433333332.", ".xdddddddx.", ".xdxxdexdx.", ".xdxxdxxdx.", ".xcxxdddcx.", "..xxxxxxx.."],
    "shop": ["...........", ".xxxxxxxxx.", ".4e4e4e4e4.", ".3d3d3d3d3.", ".2c2c2c2c2.", ".xdddddddx.", ".xdxxxxddx.", ".xdxABxddx.", ".xcxxxxccx.", ".xxxxxxxxx.", "..........."],
    "quest": ["...xxxxx...", "..xCDDDCx..", "..xDDEDCx..", "..xDDECCx..", "..xCDDCBx..", "...xDDBx...", "...xCCBx...", "....xxx....", "...xDDBx...", "...xCCBx...", "....xxx...."],
    "crate": ["...........", ".xxxxxxxxx.", "x443CDC332x", "x333CDC222x", "xxxxCECxxxx", "x443xDx332x", "x333CCC222x", "x332222221x", "x322222211x", ".xxxxxxxxx.", "..........."],
    "portal": ["...xxxxx...", "..xcddccx..", ".xcx555xbx.", ".xdx454xbx.", ".xdx545xbx.", ".xcx434xbx.", ".xcx343xax.", ".xcx333xax.", ".xbx232xax.", ".xbx323xax.", ".xxxxxxxxx."],
    "tower": [".....x.....", "...x555x...", "..x54443x..", ".x5444332x.", ".xxxdxcxxx.", "..x54432x..", ".x5443332x.", "x544433322x", "xxxdxxxcxxx", "..xdxxxcx..", "..xxxxxxx.."],
    "food": ["...........", "...e..e....", "....e..e...", "...e..e....", ".xxxxxxxxx.", "x544444432x", "x443333322x", ".x3333322x.", "..xx222xx..", ".xdcccccbx.", "..xxxxxxx.."],
    "boat": [".....x.....", ".....xe....", "....dxee...", "...ddxeee..", "..dddxeeee.", ".....x.....", "x443333322x", ".x33333221x", ".x3222221x.", "..xxxxxxx..", "..........."],
    "tree": ["....xxx....", "...x544x...", "..x54443x..", ".x5444333x.", ".x4443332x.", "x444333322x", "x433332221x", ".xxx2xxxxx.", "....xBx....", "....xBx....", "....xxx...."],
    "cave": ["....xxxx...", "...xddccx..", "..xddcccbx.", ".xddcccbbx.", ".xdcxxxxbbx", "xdcxx11xxbx", "xccx1111xbx", "xcbx1111xax", "xcbx1111xax", "xxxxxxxxxxx", "..........."],
    "skull": ["...xxxxx...", "..xeeeedx..", ".xeeeeeddx.", ".xexxexxdx.", ".xexxexxdx.", ".xeeexeddx.", "..xeeeddx..", "...xexdx...", "...xexdx...", "....xxx....", "..........."],
    "friend": ["...xxxxx...", "..x44443x..", "..x4xe4xx..", "..x44443x..", "...xxxxx...", "..x54443x..", ".x5444333x.", ".x4x443x2x.", ".xxx33xxxx.", "...x3x2x...", "...xxxxx..."],
    "flag": ["..xx.......", "..xDx555...", "..xD54444x.", "..xD444443x", "..xD443333x", "..xC33332x.", "..xCx22xx..", "..xCx......", "..xBx......", ".xxBxx.....", ".xxxxx....."],
    "bed": ["...........", "...........", "xx.........", "xBx.xxxxxxx", "xBxe4444433", "xBxd4444333", "xBCCCCCCCCx", "xAAAAAAAAAx", "xAx.....xAx", "xx.......xx", "..........."],
    "star": [".....x.....", "....x5x....", "....x5x....", "xxxx54xxxxx", "x555544443x", ".x5544433x.", "..x54443x..", ".x5443433x.", ".x44xx332x.", "x4xx..xx2x.", "xx......xx."],
}
ARROW = ["......x......", ".....xEx.....", ".....xEx.....", "....xEEDx....", "....xEDDx....", "...xEEDDCx...", "...xEDDCCx...", "..xEEDDCCBx..", "..xEDDxCCBx..", ".xEDDx.xCCBx.", ".xDDx...xCBx.", ".xxx.....xxx.", "............."]
MOB = ["..xxx..", ".x443x.", "x44433x", "x43332x", "x33322x", ".x322x.", "..xxx.."]
MATE = ["...x...", "..x4x..", ".x443x.", "x44332x", ".x332x.", "..x2x..", "...x..."]
_DIGIT_ROWS = {"0": "0110100110011001100110010110", "1": "0010011000100010001000100111", "2": "0110100100010010010010001111", "3": "1110000100010110000100011110",
               "4": "0001001101011001111100010001", "5": "1111100011100001000110010110", "6": "0110100011101001100110010110", "7": "1111000100010010001001000100",
               "8": "0110100110010110100110010110", "9": "0110100110010111000100010110", ".": "0000000000000000000001100110", "k": "1000100010011010110010101001",
               "m": "0000000011111101110111011101", "-": "0000000000001111000000000000"}


def _drawing(rows, colour) -> np.ndarray:
    ramp = lambda n: [csk._rgb(c) for c in RAMPS[n]]
    keys = {**{str(i + 1): c for i, c in enumerate(ramp(colour))}, **dict(zip("abcde", ramp("stone")[:3] + ramp("paper")[3:])), **dict(zip("ABCDE", ramp("gold"))), "x": csk._rgb(RAMPS["ink"][0])}
    out = np.zeros((len(rows), len(rows[0]), 4), np.uint8)
    for y, row in enumerate(rows):
        if len(row) != len(rows[0]):
            raise HudMapError(f"drawing row {y} has {len(row)} instead of {len(rows[0])} pixels")
        for x, c in enumerate(row):
            if c != ".":
                out[y, x] = (*keys[c], 255)
    return out


def _digits(chars) -> np.ndarray:
    """Cells of 6 x 9: a 4 x 7 digit in warm white with a dark shadow."""
    out = np.zeros((9, 6 * len(chars), 4), np.uint8)
    for i, c in enumerate(chars):
        bits = np.array([int(b) for b in _DIGIT_ROWS[c]]).reshape(7, 4) > 0
        cell = np.zeros((9, 6), bool)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                cell[dy:dy + 7, dx:dx + 4] |= bits
        part = out[:, i * 6:i * 6 + 6]
        part[cell] = (*csk._rgb(RAMPS["ink"][0]), 255)
        part[1:8, 1:5][bits] = (255, 248, 226, 255)
    return out


# Letters that the pixel font lacks and how they are usually written without them. Accents fall off by themselves.
NEAR = {**dict(zip("ßŁłØøÆæŒœÞþÐðıĲĳ", ("ss", "L", "l", "O", "o", "AE", "ae", "OE", "oe", "Th", "th", "D", "d", "i", "IJ", "ij"))), **dict.fromkeys("–—−‐‑", "-"), **dict.fromkeys("’‘‚´`ʼ", "'"), **dict.fromkeys("“”„«»″", '"'),
        "…": "...", "·": ".", "•": ".", "¿": "", "¡": "", "\u00a0": " ", "\u3000": " ", "×": "x", "＆": "&",
        **dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґ", "a b v g d e yo zh z i y k l m n o p r s t u f kh ts ch sh shch - y - e yu ya i yi ye g".replace("-", "").split(" ")))}


def writable(text: str, where="text") -> str:
    """The text as the pixel font can write it: a letter that is missing becomes the nearest one. What has none is an error that names it."""
    import pack_art

    def known(c):
        try:
            return c == " " or bool(pack_art.letter(c))
        except ValueError:
            return False
    out, missing = "", []
    for ch in pack_art.unicodedata.normalize("NFC", str(text)):
        base = pack_art.unicodedata.normalize("NFD", ch)[0]
        near = NEAR.get(ch) if ch in NEAR else NEAR[ch.lower()].capitalize() if ch.lower() in NEAR else base
        if known(ch):
            out += ch
        elif all(known(c) for c in near):
            out += near
        elif pack_art.unicodedata.category(ch) in ("So", "Sk", "Cf", "Mn", "Cs"):       # stars, hearts and emoji are only decoration
            continue
        else:
            missing.append(ch)
    out = " ".join(out.split())
    if missing or not out:
        raise HudMapError(f"{where}: the pixel font of the map cannot write {' '.join(dict.fromkeys(missing)) or 'an empty name'} in {str(text)!r}. It has Latin letters with Vietnamese accents, digits and ordinary signs. "
                          'Add "label": "..." with letters it has; menus and messages keep the real name')
    return out


def label(text: str, colour=(255, 248, 226), pad=1) -> np.ndarray:
    """One line of the kit's pixel font (Vietnamese included) with a dark rim, 14 pixels high."""
    import pack_art
    text = writable(text)
    w = pack_art.text_width(text) + 2 * pad + 1
    mask, x = np.zeros((14, w), bool), pad
    for ch in text:
        if ch == " ":
            x += 4
            continue
        wide, cells = pack_art.letter(ch)
        for i, j in cells:
            if 0 <= j - 1 < 14 and x + i < w:
                mask[max(0, j - 1), x + i] = True
        x += wide + 1
    rim = mask.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            rim |= np.roll(np.roll(np.pad(mask, 1), dy, 0), dx, 1)[1:-1, 1:-1]
    out = np.zeros((14, w, 4), np.uint8)
    out[rim] = (*csk._rgb(RAMPS["ink"][0]), 255)
    out[mask] = (*colour, 255)
    return out


def _ring(size, look, square=False) -> np.ndarray:
    """Frame of the minimap: turned wood with brass studs, or a square one. The hole has the size of the map."""
    n = size + 14
    wood, gold, ink = ([csk._rgb(c) for c in RAMPS[k]] for k in (look, "gold", "ink"))
    yy, xx = np.mgrid[0:n, 0:n] + 0.5 - n / 2
    r = np.maximum(np.abs(xx), np.abs(yy)) if square else np.hypot(xx, yy)
    if square:                                                           # cut corners
        r = np.maximum(r, (np.abs(xx) + np.abs(yy)) / 1.90 + 0.0)
    inner, out = size / 2, np.zeros((n, n, 4), np.uint8)
    lit = -(xx + yy) / (np.abs(xx) + np.abs(yy) + 0.01)                 # light from the upper left
    band = r - inner

    def put(mask, rgb):
        out[mask] = (*rgb, 255)
    put((band >= -1) & (band < 0), ink[0])
    for k, (lo, hi) in enumerate(((0, 1), (1, 3), (3, 4), (4, 5))):
        ring_ = (band >= lo) & (band < hi)
        base = (gold[2], wood[2], wood[1], ink[0])[k]
        put(ring_, base)
        if k == 0:
            put(ring_ & (lit > 0.35), gold[1]), put(ring_ & (lit < -0.35), gold[3])
        elif k == 1:
            put(ring_ & (lit > 0.3), wood[3]), put(ring_ & (lit < -0.45), wood[1])
        elif k == 2:
            put(ring_ & (lit > 0.6), wood[2])
    if not square:                                                       # wood grain: short darker strokes along the ring
        angle = np.degrees(np.arctan2(yy, xx)) % 360
        for start in (17, 71, 112, 160, 205, 247, 291, 333):
            put((band >= 1) & (band < 2) & (np.abs(angle - start) < 5), wood[1])
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):                    # four brass seats for the compass letters
        cx, cy = n / 2 + dx * (inner + 2), n / 2 + dy * (inner + 2)
        d = np.abs(np.mgrid[0:n, 0:n][1] + 0.5 - cx) + np.abs(np.mgrid[0:n, 0:n][0] + 0.5 - cy)
        put(d < 5.6, ink[0]), put(d < 4.6, gold[1]), put((d < 4.6) & (np.mgrid[0:n, 0:n][0] + 0.5 < cy), gold[2])
    return out


def _letter(c, colour) -> np.ndarray:
    out = np.zeros((11, 11, 4), np.uint8)
    art = {"N": "10001 11001 10101 10011 10001", "E": "1111. 1.... 111.. 1.... 1111.", "S": ".1111 1.... .111. ....1 1111.", "W": "10001 10001 10101 11011 10001"}[c].split()
    ramp = [csk._rgb(x) for x in RAMPS[colour]]
    yy, xx = np.mgrid[0:11, 0:11] - 5
    d = np.hypot(xx, yy)
    out[d < 5.4] = (*csk._rgb(RAMPS["ink"][0]), 255)
    out[d < 4.5] = (*ramp[1], 255)
    out[(d < 4.5) & (yy < 0)] = (*ramp[2], 255)
    for y, row in enumerate(art):
        for x, v in enumerate(row):
            if v == "1":
                out[3 + y, 3 + x] = (255, 248, 226, 255)
    return out


def _sheet() -> np.ndarray:
    """Frame of the world map, 48 x 48: old paper with a dark rim, bent corners in brass. The shader repeats its edges."""
    wood, gold, ink, paper = ([csk._rgb(c) for c in RAMPS[k]] for k in ("wood", "gold", "ink", "paper"))
    out = np.zeros((48, 48, 4), np.uint8)
    yy, xx = np.mgrid[0:48, 0:48]
    d = np.minimum(np.minimum(xx, 47 - xx), np.minimum(yy, 47 - yy))
    top = (yy <= xx) & (yy <= 47 - xx) | (xx <= yy) & (xx <= 47 - yy)
    for k, tone in enumerate((ink[0], wood[3], wood[2], wood[2], wood[1], ink[0], paper[1], paper[2], paper[3], paper[3], paper[2], paper[1], ink[1])):
        out[d == k] = (*tone, 255)
    out[(d == 1) & ~top] = (*wood[1], 255)
    out[(d == 3) & ((xx * 3 + yy * 5) % 8 < 2)] = (*wood[1], 255)       # grain, repeats every 8 pixels
    out[(d == 9) & ((xx + yy) % 4 == 0)] = (*paper[2], 255)
    out[d > 12] = (*paper[2], 255)
    for cx, cy in ((0, 0), (1, 0), (0, 1), (1, 1)):                      # brass corners with a rivet
        x, y = (47 - xx if cx else xx), (47 - yy if cy else yy)
        near = (x + y < 15) & (x < 12) & (y < 12)
        out[near] = (*gold[2], 255)
        out[near & (y < 2)] = (*gold[3], 255)
        out[near & ((x + y == 14) | (x == 0) | (y == 0))] = (*ink[0], 255)
        out[near & (x + y == 13)] = (*gold[1], 255)
        out[(x >= 4) & (x <= 6) & (y >= 4) & (y <= 6)] = (*gold[1], 255)
        out[(x == 4) & (y == 4)] = (*gold[4], 255)
        out[(x + y < 3)] = 0
    return out


def _marker(icon, colour) -> np.ndarray:
    """19 x 19: the drawing on a dark plate with a rim in the colour of the marker."""
    ramp, ink = [csk._rgb(c) for c in RAMPS[colour]], [csk._rgb(c) for c in RAMPS["ink"]]
    yy, xx = np.mgrid[0:19, 0:19] - 9
    d = np.maximum(np.maximum(np.abs(xx), np.abs(yy)), (np.abs(xx) + np.abs(yy)) * 0.72)
    out = np.zeros((19, 19, 4), np.uint8)
    out[d <= 9] = (*ink[0], 255)
    out[d <= 8] = (*ramp[2], 255)
    out[(d <= 8) & (xx + yy < -4)] = (*ramp[3], 255)
    out[(d <= 8) & (xx + yy > 6)] = (*ramp[1], 255)
    out[d <= 6.9] = (*ink[0], 255)
    out[d <= 6.2] = (*ink[1], 255)
    out[(d <= 6.2) & (yy > 2)] = (*ink[2], 255)
    art = _drawing(ICONS[icon], colour)
    part = out[4:15, 4:15]
    seen = art[..., 3] > 0
    part[seen] = art[seen]
    return out


def _ribbon(text) -> np.ndarray:
    """Title of the world map on a cloth band."""
    word = label(text)
    w = max(word.shape[1] + 26, 60)
    red, ink = ([csk._rgb(c) for c in RAMPS[k]] for k in ("red", "ink"))
    out = np.zeros((21, w, 4), np.uint8)
    for x0, x1 in ((0, 14), (w - 14, w)):                                # folded ends
        out[5:20, x0:x1] = (*ink[0], 255)
        out[6:19, x0 + 1:x1 - 1] = (*red[1], 255)
    for k in range(6):
        for x in (k, w - 1 - k):
            out[7 + k:18 - k, x] = 0
            if 0 <= 6 + k < 21:
                out[6 + k, x] = out[18 - k, x] = (*ink[0], 255)
    out[1:18, 9:w - 9] = (*ink[0], 255)
    out[2:17, 10:w - 10] = (*red[2], 255)
    out[2, 10:w - 10], out[3, 10:w - 10], out[15, 10:w - 10], out[16, 10:w - 10] = (*red[3], 255), (*red[2], 255), (*red[1], 255), (*red[1], 255)
    x = (w - word.shape[1]) // 2
    part = out[2:16, x:x + word.shape[1]]
    seen = word[..., 3] > 0
    part[seen] = word[seen]
    return out


# ---------------------------------------------------------------- routes

def _walk_grid(m):
    names = [p.partition("[")[0].removeprefix("minecraft:") for p in m.palette]
    import map_builder as mb
    soft = np.array([bool(SKIP.match(n) and "ladder" not in n or SMALL.search(n) or FLOWER.search(n) or n in ("snow", "water") or n.endswith(("carpet", "door", "banner", "sign", "torch"))
                          or mb._PLANTS.search(n)) and not n.endswith("trapdoor") for n in names])
    wet = np.array([n in ("water", "lava") or n.endswith("leaves") or n.endswith(("fence", "wall", "fence_gate", "bars", "pane")) for n in names])
    solid = ~soft[m.a]
    head = np.zeros_like(solid)
    head[:-2] = ~solid[1:-1] & ~solid[2:]
    stand = solid & head & ~wet[m.a]
    stand[:-1] &= ~np.isin(m.a[1:], [i for i, n in enumerate(names) if n in ("water", "lava", "fire", "campfire")])
    low = np.array(["slab" in n and "type=bottom" in p for n, p in zip(names, m.palette)])
    return stand, low


def route(m, start, end, reach=400000) -> list[tuple[float, float, float]]:
    """Points one block apart along the easiest walk from start to end (map coordinates), on the ground, never through walls."""
    stand, low = _walk_grid(m)
    h, d, w = stand.shape

    def ground(p):
        x, z = round(p[0]) - m.x0, round(p[2]) - m.z0
        best = min(((abs(dx) + abs(dz) + 1.5 * abs(y + 1 - p[1]), y, zz, xx) for dx in range(-5, 6) for dz in range(-5, 6)
                    for zz, xx in [(z + dz, x + dx)] if 0 <= zz < d and 0 <= xx < w for y in np.nonzero(stand[:, zz, xx])[0]), default=None)
        if best is None:
            raise HudMapError(f"no ground to stand on near {tuple(p)}")
        return tuple(int(v) for v in best[1:])
    a, b = ground(start), ground(end)
    open_, seen, came = [(0.0, 0.0, a)], {a: 0.0}, {}
    sides = [(0, 1, 1.0), (1, 0, 1.0), (0, -1, 1.0), (-1, 0, 1.0)]
    while open_:
        _, cost, at = heapq.heappop(open_)
        if at == b:
            break
        if cost > seen[at] or len(seen) > reach:
            continue
        y, z, x = at
        for dz, dx, price in sides:
            zz, xx = z + dz, x + dx
            if not (0 <= zz < d and 0 <= xx < w):
                continue
            for yy in (y, y + 1, y - 1, y - 2):
                if 0 <= yy < h and stand[yy, zz, xx] and (yy <= y or not stand.shape[0] <= y + 3):
                    tight = sum(1 for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0)) if not (0 <= zz + i < d and 0 <= xx + j < w and stand[max(0, yy - 1):yy + 2, zz + i, xx + j].any()))
                    new = cost + price + 0.6 * abs(yy - y) + 0.7 * tight
                    if new < seen.get((yy, zz, xx), 1e9):
                        seen[yy, zz, xx] = new
                        came[yy, zz, xx] = at
                        heapq.heappush(open_, (new + abs(zz - b[1]) + abs(xx - b[2]), new, (yy, zz, xx)))
                    break
    if b not in came and a != b:
        raise HudMapError(f"no way on foot from {tuple(start)} to {tuple(end)}")
    cells = [b]
    while cells[-1] != a:
        cells.append(came[cells[-1]])
    cells = np.array(cells[::-1])
    tops = np.array([y + (0.5 if low[m.a[y, z, x]] else 1.0) for y, z, x in cells])
    flat = np.stack([cells[:, 2] + m.x0 + 0.5, cells[:, 1] + m.z0 + 0.5], 1).astype(float)
    if len(flat) > 6:                                                    # round the staircase of cells into a walk
        pad = np.concatenate([flat[:1]] * 3 + [flat] + [flat[-1:]] * 3)
        flat = np.stack([np.convolve(pad[:, i], np.ones(7) / 7, "valid") for i in (0, 1)], 1)
    way = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(flat, axis=0).T))])
    steps = np.arange(0, max(way[-1], 1.0) + 0.99)
    which = np.clip(np.searchsorted(way, steps), 0, len(tops) - 1)
    return [(float(np.interp(s, way, flat[:, 0])), float(tops[i]), float(np.interp(s, way, flat[:, 1]))) for s, i in zip(steps, which)]


# ---------------------------------------------------------------- glyphs for the shaders

STATIC, CLAMP, TURNS, LETTER, SELF = 1, 2, 4, 8, 16
MINI, WORLD, OWN = 1, 2, 4
SHIFT_PLUS, SHIFT_MINUS = 0xF800, 0xF820                                 # +1, +2, +4 .. 2^23 pixels and the way back
DYNAMIC = {"mob": ("red", MOB), "party": ("teal", MATE), "quest": ("gold", "quest"), "danger": ("red", "skull"), "friend": ("teal", "friend")}


def _i24(v) -> tuple[int, int, int]:
    v = int(np.floor(v)) + 8388608
    if not 0 <= v < 1 << 24:
        raise HudMapError("a place must lie within 8 million blocks of 0 0")
    return v >> 16, v >> 8 & 255, v & 255


def _glyph(gid, kind, art, *, map_id="", style=0, seen=MINI, mini=(1, 1), texel=1, pos=(0, 0), centre=(0, 0), across=1, square=False, move=(0, 0), y=0, size=None, slot="top_left", offset=(0, 0), more=(), char=None):
    """One entry for core_shader_kit: art plus the numbers that map_common_vertex.glsl reads."""
    h, w = art.shape[:2]
    if w < 32:                                                           # room for the marker pixels
        wide = np.zeros((h, 32, 4), np.uint8)
        wide[:, (32 - w) // 2:(32 - w) // 2 + w] = art
        art, size = wide, (32, (size or (w, h))[1]) if kind != "sheet" else size
        w = 32
    level = int(round((y + 64) / 2))
    if not 0 <= level <= 255:
        raise HudMapError(f"{gid}: y {y} is outside -64 .. 446")
    ext = [(w - 1, h - 1, seen), (mini[0], mini[1], texel), _i24(pos[0]), _i24(pos[1]), _i24(centre[0]), _i24(centre[1]),
           (across >> 8, across & 255, int(square)), (move[0] + 128, move[1] + 128, level), *more]
    return {"id": gid, "kind": kind, "art": (w, h, np.ascontiguousarray(art, np.uint8).tobytes()), "style": style, "slot": slot, "offset": tuple(offset),
            "size": tuple(size or (w, h)), "ext": [tuple(int(v) for v in e) for e in ext], **({"char": char} if char else {}), **({"map": map_id} if map_id else {})}


def _spec(spec) -> dict:
    """Checked copy of a configuration with every default filled in."""
    known = {"namespace", "maps", "minimap", "places", "areas", "mobs", "party", "arrive", "locator", "about", "channel"}
    bad = set(spec) - known
    if bad or not spec.get("maps"):
        raise HudMapError(f"unknown {', '.join(sorted(bad))}; known are {', '.join(sorted(known))}" if bad else "give at least one map")
    out = {"namespace": "hudmap", "places": [], "areas": [], "mobs": True, "party": True, "arrive": 5, "locator": True, "channel": "bossbar", **json.loads(json.dumps({k: v for k, v in spec.items() if k != "maps"})), "maps": [dict(m) for m in spec["maps"]]}
    if out["channel"] not in ("bossbar", "actionbar"):
        raise HudMapError("channel is bossbar (default, a hidden bar per player that nothing else covers) or actionbar")
    if not re.fullmatch(r"[a-z0-9_]{1,10}", out["namespace"]):
        raise HudMapError("namespace: 1 to 10 of a-z, 0-9 and _ (it is part of scoreboard names)")
    look = {"slot": "top_right", "offset": [-6, 6], "size": 82, "frame": "round", "look": "wood", **out.get("minimap", {})}
    if set(look) != {"slot", "offset", "size", "frame", "look"} or look["frame"] not in ("round", "square") or look["look"] not in RAMPS or not 48 <= look["size"] <= 160:
        raise HudMapError(f"minimap: slot, offset, size 48 to 160, frame round or square, look one of {', '.join(RAMPS)}")
    out["minimap"], ids = look, set()
    for m in out["maps"]:
        if not re.fullmatch(r"[a-z0-9_]+", m.get("id", "")) or "map" not in m or m["id"] in ids:
            raise HudMapError(f"a map needs an id of its own (a-z, 0-9, _) and map, a .schem file: {m.get('id')!r}")
        ids.add(m["id"])
        m["label"] = writable(m.get("label", m.get("title", m["id"].capitalize())), f"map {m['id']}, title")
    place_ids = set()
    for p in out["places"]:
        pid = p.get("id", "")
        if not re.fullmatch(r"[a-z0-9_]+", str(pid)) or pid in place_ids or p.get("map", out["maps"][0]["id"]) not in ids or len(p.get("at", ())) != 3:
            raise HudMapError(f"place {pid!r}: needs an id of its own (a-z, 0-9, _), at [x, y, z] and the id of its map")
        if p.get("icon", "star") not in ICONS or p.get("color", "red") not in RAMPS:
            raise HudMapError(f"place {pid}: icon is one of {', '.join(ICONS)}; color one of {', '.join(RAMPS)}")
        place_ids.add(pid)
        p.setdefault("map", out["maps"][0]["id"]), p.setdefault("icon", "star"), p.setdefault("color", "red"), p.setdefault("name", pid.replace("_", " ").capitalize())
        p["label"] = writable(p.get("label", p["name"]), f"place {pid}, name")
    return out


def replaced(spec) -> list[str]:
    """Names that the map writes with other letters than the configuration."""
    import unicodedata
    rows = [(f"map {m['id']}", m.get("title"), m["label"]) for m in spec["maps"]] + [(f"place {p['id']}", p["name"], p["label"]) for p in spec["places"]]
    return [f"{who}: {name!r} stands on the map as {text!r}" for who, name, text in rows if name and " ".join(unicodedata.normalize("NFC", name).split()) != text]


def _way(pid) -> str:
    """Glyph name of a place's marker; quest, danger and friend are the names of the moving ones."""
    return f"way_{pid}" + ("_place" if pid in DYNAMIC else "")


def _load(entry):
    import map_builder as mb
    m = entry["map"]
    return m if hasattr(m, "palette") else mb.load_schem(m)


def glyphs(spec) -> tuple[list[dict], list[dict]]:
    """(glyphs of the minimap, glyphs of the waypoints) for core_shader_kit."""
    spec = _spec(spec)
    look, mini, way = spec["minimap"], [], []
    size, square = look["size"], look["frame"] == "square"
    where = {"mini": (size, size), "square": square, "slot": look["slot"], "offset": look["offset"]}
    for entry in spec["maps"]:
        mid, m, (ox, oy, oz) = entry["id"], _load(entry), entry.get("origin", (0, 0, 0))
        void = csk._rgb(entry.get("void", "#7EAACE"))
        art = picture(m, entry.get("tint"), void)
        texel = 1
        while max(art.shape[:2]) / texel > 1000:                        # huge maps: one pixel for 2, 4 .. blocks
            texel *= 2
        if texel > 1:
            art = art[texel // 2::texel, texel // 2::texel]
        h, w = art.shape[:2]
        across = max(h, w) * texel
        # the picture is centred in a square, so that the world map has no empty band
        x0, z0 = m.x0 + ox, m.z0 + oz
        centre = (x0 + w * texel // 2, z0 + h * texel // 2)
        place = {**where, "centre": centre, "across": across, "map_id": mid}
        flat = np.zeros((32, 32, 4), np.uint8)
        flat[:] = (*void, 255)
        mini.append(_glyph(f"{mid}_void", "map", flat, seen=MINI | WORLD, texel=128, pos=(centre[0] - 2048, centre[1] - 2048), size=(size, size), **place))
        for j in range(0, h, 240):
            for i in range(0, w, 240):
                part = art[j:j + 240, i:i + 240]
                if part.shape[1] < 32 or part.shape[0] < 2:             # a thin last strip still needs its marker pixels
                    wide = np.zeros((max(2, part.shape[0]), 32, 4), np.uint8)
                    wide[:part.shape[0], :part.shape[1]] = part
                    part = wide
                mini.append(_glyph(f"{mid}_{i // 240}_{j // 240}", "map", part, seen=MINI | WORLD, texel=texel, pos=(x0 + i * texel, z0 + j * texel), size=(size, size), **place))
        mini.append(_glyph(f"{mid}_title", "pin", _ribbon(entry["label"]), style=STATIC, seen=WORLD, pos=(centre[0], centre[1] - across // 2), move=(0, -14), **place))
        here = [q for q in spec["places"] if q["map"] == mid]
        sides = _label_sides([(q["at"][0], q["at"][2], label(q["label"]).shape[1]) for q in here], 200 / across)
        for p, side in zip(here, sides):
            pid, (x, y, z) = p["id"], p["at"]
            at = {"pos": (x, z), "y": y}
            mini.append(_glyph(f"pin_{pid}", "pin", _drawing(ICONS[p["icon"]], p["color"]), style=STATIC | (CLAMP if p.get("always", False) else 0), seen=MINI | WORLD, **at, **place))
            mini.append(_glyph(f"track_{pid}", "pin", _drawing(ICONS[p["icon"]], p["color"]), style=STATIC | CLAMP, seen=MINI | WORLD, **at, **place))
            mini.append(_glyph(f"name_{pid}", "pin", label(p["label"]), style=STATIC, seen=WORLD, move=side, **at, **place))
            tag = label(p["label"], csk._rgb(RAMPS[p["color"]][4]))
            wide = max(120, tag.shape[1] | 1)
            plate = np.zeros((34, wide + (wide + 1) % 2, 4), np.uint8)
            plate[:19, :19] = _marker(p["icon"], p["color"])
            plate[:9, 20:20 + 78] = _digits("0123456789.km")
            left = (plate.shape[1] - tag.shape[1]) // 2
            plate[20:34, left:left + tag.shape[1]] = tag
            tone = csk._rgb(RAMPS[p["color"]][3])
            way.append(_glyph(_way(pid), "waypoint", plate, style=STATIC, seen=OWN, size=(10, 3), **at))
            way.append(_glyph(f"beam_{pid}", "beam", np.zeros((2, 32, 4), np.uint8), style=STATIC, seen=OWN, size=(10, 2), **at))
            if p.get("route", True):
                start = p["route"] if isinstance(p.get("route"), (list, tuple)) else entry.get("spawn", (0, oy + 53, 0))
                try:
                    points = route(m, [a - b for a, b in zip(start, (ox, oy, oz))], [a - b for a, b in zip((x, y, z), (ox, oy, oz))])[:1000]
                except HudMapError as e:
                    if "route" in p:
                        raise HudMapError(f"place {pid}: {e}") from None
                    points = []
                if len(points) > 3:
                    base = (int(points[0][0] + ox), int(points[0][1] + oy) // 2 * 2, int(points[0][2] + oz))
                    data = np.zeros((max(2, (len(points) + 31) // 32), 64, 4), np.uint8)
                    for i, (px, py, pz) in enumerate(points):
                        dx, dy, dz = (int(round(2 * (v - b))) for v, b in zip((px + ox, py + oy, pz + oz), base))
                        data[i // 32, i % 32 * 2] = ((dx + 32768) >> 8, (dx + 32768) & 255, max(0, min(255, dy + 128)), 255)
                        data[i // 32, i % 32 * 2 + 1] = ((dz + 32768) >> 8, (dz + 32768) & 255, 0, 255)
                    way.append(_glyph(f"route_{pid}", "route", data, style=STATIC, seen=OWN | MINI | WORLD, pos=(base[0], base[2]), y=base[1], size=(10, 3),
                                      more=[(len(points) >> 8, len(points) & 255, 0), tone], **place))
    n = size + 14
    mini.append(_glyph("map_frame", "image", _ring(size, look["look"], square), size=(n, n), slot=look["slot"], offset=[o - d for o, d in zip(look["offset"], _pull(look["slot"]))], char="\uebff"))
    ring_ = {**where, "mini": (size + 4, size + 4), "offset": [o - d * 2 // 7 for o, d in zip(look["offset"], _pull(look["slot"]))]}
    for name, (dx, dz), tone in (("n", (0, -1), "red"), ("e", (1, 0), "wood"), ("s", (0, 1), "wood"), ("w", (-1, 0), "wood")):
        mini.append(_glyph(f"map_{name}", "pin", _letter(name.upper(), tone), style=LETTER, pos=(dx, dz), **ring_))
    first = spec["maps"][0]["id"]
    for entry in spec["maps"]:                                           # what moves needs the middle of each map for the world map
        place = next({k: g["ext"][i] for k, i in (("centre", 4), ("centre2", 5), ("across", 6))} for g in mini if g["id"] == f"{entry['id']}_void")
        back = lambda e: (e[0] << 16 | e[1] << 8 | e[2]) - 8388608
        common = {**where, "centre": (back(place["centre"]), back(place["centre2"])), "across": place["across"][0] << 8 | place["across"][1], "map_id": entry["id"]}
        end = "" if entry["id"] == first else "_" + entry["id"]
        mini.append(_glyph(f"map_me{end}", "pin", _drawing(ARROW, "red"), style=SELF | TURNS, seen=MINI | WORLD, **common))
        mini.append(_glyph(f"map_sheet{end}", "sheet", _sheet(), seen=WORLD, **common))
        for name, (tone, art) in DYNAMIC.items():
            mini.append(_glyph(f"dot_{name}{end}", "pin", _drawing(ICONS[art] if isinstance(art, str) else art, tone), style=0 if name == "mob" else CLAMP, seen=MINI | WORLD, **common))
    for name, (tone, art) in DYNAMIC.items():
        if isinstance(art, str):
            tag = np.zeros((34, 121, 4), np.uint8)
            tag[:19, :19] = _marker(art, tone)
            tag[:9, 20:98] = _digits("0123456789.km")
            way.append(_glyph(f"way_{name}", "waypoint", tag, seen=OWN, size=(10, 3)))
    digits = np.zeros((9, 66, 4), np.uint8)
    digits[:] = _digits("0123456789-")
    mini.append(_glyph("map_coords", "coords", digits, size=(110, 9), slot="map_text", offset=(int(110 * (csk.SLOTS[look["slot"]][0] - 0.5)), 10 + int(9 * csk.SLOTS[look["slot"]][1]))))
    return mini, way


def _pull(slot) -> tuple[int, int]:
    """The frame is 7 pixels wider on each side than the map: how far its corner lies from the corner of the map."""
    x, y = csk.SLOTS[slot][:2]
    return tuple(7 if v == 0 else -7 if v == 1 else 0 for v in (x, y))


def map_slot(spec) -> list[float]:
    """Slot for the area name: centred under the minimap, or above it when the map stands at the lower edge."""
    look = _spec(spec)["minimap"]
    x, y, px, py = csk.SLOTS[look["slot"]]
    n, (ox, oy) = look["size"], look["offset"]
    middle = px + ox + (n / 2 if x == 0 else -n / 2 if x == 1 else 0)
    return [x, y, middle, py + oy + (n + 9 if y == 0 else -n - 30 if y == 1 else n / 2 + 9)]


def _label_sides(places, scale) -> list[tuple[int, int]]:
    """Where each name stands beside its icon on the world map: below, above, right or left, the first place that is free. places: x, z, width."""
    taken = [(x * scale - 6, z * scale - 6, x * scale + 6, z * scale + 6) for x, z, _ in places]
    out = []
    for x, z, w in places:
        best = None
        for dx, dy in ((0, 12), (0, -11), (w // 2 + 8, 0), (-w // 2 - 8, 0), (0, 22), (0, -21)):
            cx, cy = x * scale + dx, z * scale + dy
            box = (cx - w / 2, cy - 5, cx + w / 2, cy + 5)
            hits = sum(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken)
            if best is None or hits < best[0]:
                best = (hits, (max(-127, min(127, dx)), dy), box)
        out.append(best[1])
        taken.append(best[2])
    return out


def features(spec, more=None) -> dict:
    """Features for core_shader_kit.build(): minimap and waypoints."""
    spec = _spec(spec)
    out = {**(more or {}), "minimap": {"spec": spec}, "waypoints": {"spec": spec}}
    if spec["channel"] == "bossbar":                                  # the strip of the bar that carries the map must not show
        out["hide_hud"] = {"pieces": sorted({"bossbar_yellow", *out.get("hide_hud", {}).get("pieces", [])})}
    return out


# ---------------------------------------------------------------- what the server sends

def line_value(yaw: float, turn: float = 0.0, time: int = 0, zoom: int = 1, rotate: bool = False, world: bool = False) -> int:
    """The number K by which the map line is moved. yaw and turn (per tick) in degrees, time = game time in ticks, zoom 1 to 3 pixels a block."""
    y = int(yaw * 1024 / 360 // 1) % 1024
    t = max(-64, min(63, round(turn * 512 / 360))) + 64
    return y | t << 10 | (time % 8) << 17 | (3 if world else max(1, min(3, zoom)) - 1) << 20 | int(rotate) << 22


def shift(value: int) -> tuple[str, str]:
    """(before, after): invisible characters that move the line by value pixels and back."""
    if not 0 <= value < 1 << 23:
        raise HudMapError("the line can carry 23 bits")
    return tuple("".join(chr(base + i) for i in range(23) if value >> i & 1) for base in (SHIFT_PLUS, SHIFT_MINUS))


def target_color(x: float, z: float) -> str:
    """Colour of a moving marker: x and z modulo 4096."""
    v = (int(np.floor(x)) & 4095) << 12 | int(np.floor(z)) & 4095
    return f"#{v:06X}"


def target_opacity(y: float) -> int:
    """text_opacity of a display that carries a moving waypoint, as the signed byte the game wants."""
    v = max(4, min(255, round((y + 64) / 2) + 16))
    return v - 256 if v > 127 else v


# ---------------------------------------------------------------- data pack

HOSTILE = """zombie husk drowned zombie_villager skeleton stray bogged parched creeper spider cave_spider enderman witch slime magma_cube silverfish phantom
pillager vindicator evoker ravager vex blaze ghast wither_skeleton piglin_brute hoglin zoglin guardian elder_guardian warden breeze creaking zombified_piglin""".split()


def _line(kit, ids, colour="#FFFFFF") -> dict:
    return {"text": "".join(kit.glyphs[i]["char"] + csk.space(-kit.glyphs[i]["advance"]) for i in ids), "color": colour}


def _route_text(kit, gid, count) -> list[dict]:
    return [{"text": kit.glyphs[gid]["char"] + csk.space(-kit.glyphs[gid]["advance"]), "color": f"#0000{i:02X}"} for i in range(count)]


# From 26.3 on the screen has no light table, so the server says how bright the map is: the colour of its picture, for every 1500 ticks of the day.
# In 1.21.11 the shader reads the light itself and ignores this colour.
DAYLIGHT = ["#FFFFFF"] * 8 + ["#7E7EA8"] + ["#474780"] * 6 + ["#6A6A9C"]


def _tiles(kit, map_id, world, light="#FFFFFF") -> dict:
    """The picture of a map, for the world map with its sheet below."""
    kind = lambda k: [i for i, g in kit.glyphs.items() if g.get("map") == map_id and g["kind"] == k]
    return _line(kit, (kind("sheet") if world else []) + kind("map"), light)


def _newer(kit) -> bool:
    return bool(kit.m.get("daylight")) or csk.versions(kit.m["minecraft"]) != ["1.21.11"]


def _assemble(kit, map_id, world, before, way, pins, after, tiles=None) -> dict:
    """Order of drawing: sheet, picture, way, places, frame, moving markers, the player."""
    mine = [i for i, g in kit.glyphs.items() if g.get("map") == map_id]
    kind = lambda k: [i for i in mine if kit.glyphs[i]["kind"] == k]
    named = lambda start: [i for i in kind("pin") if i.startswith(start) and i != f"{map_id}_title"]
    ids = lambda names: _line(kit, names)
    me = named("map_me")
    parts = [*before, tiles or _tiles(kit, map_id, world), *way, ids(named("pin_"))]
    parts.append(ids([f"{map_id}_title"] + named("name_")) if world else ids(["map_frame", "map_w", "map_s", "map_e", "map_n"]))
    parts += [*pins, ids(me + ([] if world else ["map_coords"])), *after]
    return {"text": "", "font": csk.FONT, "color": "#FFFFFF", "shadow_color": 0, "extra": [p for p in parts if p.get("text") != ""]}


def line(kit, spec, map_id, world=False) -> dict:
    """The map line of the data pack for one map. The moving pieces are read from storage NS:v: k0 k1 k2 and n0 n1 n2 (the shift and its
    way back), pins (moving markers), way (route and target), area and plain (name of the place with and without the pack)."""
    ns = f"{_spec(spec)['namespace']}:v"
    read = lambda key, **more: {"nbt": key, "storage": ns, **more}
    skin = _assemble(kit, map_id, world, [read(k) for k in ("k0", "k1", "k2")], [read("way[]", interpret=True, separator="")], [read("pins[]", interpret=True, separator="")], [read(k) for k in ("n0", "n1", "n2")],
                     read(f"tiles_{map_id}_{int(world)}", interpret=True) if _newer(kit) else None)
    return kit.either({"text": "", "extra": [skin, *([] if world else [read("area", interpret=True)])]}, read("plain", interpret=True))


def component(kit, map_id=None, yaw=180.0, *, turn=0.0, time=0, zoom=1, rotate=False, world=False, pins=(), track=None, area="", plain="", light="#FFFFFF") -> dict:
    """The same line ready to send, for a plugin written in Python, for tests and pictures. pins: (name, x, z) with a name of DYNAMIC.
    track: id of a place whose route and marker are shown. light: from 26.3 on how bright the map is, see DAYLIGHT."""
    maps = list(dict.fromkeys(g["map"] for g in kit.glyphs.values() if g.get("map")))
    map_id = map_id or maps[0]
    if map_id not in maps:
        raise HudMapError(f"no map {map_id!r} in this pack; it has {', '.join(maps)}")
    end = "" if map_id == maps[0] else "_" + map_id
    before, after = ({"text": t} for t in shift(line_value(yaw, turn, time, zoom, rotate, world)))
    way = [*(_route_text(kit, f"route_{track}", 28) if f"route_{track}" in kit.glyphs else []), _line(kit, [f"track_{track}"])] if track else []
    skin = _assemble(kit, map_id, world, [before], way, [_line(kit, [f"dot_{name}{end}"], target_color(x, z)) for name, x, z in pins], [after], _tiles(kit, map_id, world, light))
    return kit.either({"text": "", "extra": [skin, *([kit.hud(area, "map_text", "bar", align="center")] if area and not world else [])]}, plain or area)


def carrier_text(kit, pid) -> dict:
    """Text of the display that shows a place in the world: arrows, beam and marker."""
    arrows = f"route_{pid}" in kit.glyphs
    tone = csk._hex(kit.glyphs[f"route_{pid}"]["ext"][9]) if arrows else "#F6C64C"
    parts = _route_text(kit, f"route_{pid}", 18) if arrows else []
    parts += [_line(kit, [f"beam_{pid}"], tone), _line(kit, [_way(pid)])]
    return kit.either({"text": "", "font": csk.FONT, "shadow_color": 0, "extra": parts}, "")


def carrier_nbt(kit, pid, tag="") -> str:
    """Entity data of that display. It must stay within 3 blocks of the player's eyes, move it there every tick."""
    return (f"{{{f'Tags:[{json.dumps(tag)}],' if tag else ''}text:{csk.snbt(carrier_text(kit, pid))},background:0,brightness:{{sky:15,block:15}},line_width:4000,view_range:8f,"
            "transformation:{translation:[0f,0f,0f],left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],scale:[0.1f,0.1f,0.1f]}}")


def data_pack(kit, spec) -> dict[str, str]:
    """{path: text}: everything as functions. Players use /trigger NS or the function NS:menu, no plugin and no operator rights needed."""
    spec = _spec(spec)
    ns, maps, places = spec["namespace"], spec["maps"], spec["places"]
    out: dict[str, str] = {}
    marker = "6d636b00-0000-0014-0000-" + format(sum(ord(c) * 131 ** i for i, c in enumerate(ns)) % (1 << 48), "012x")
    dump = lambda v: csk.snbt(v)

    def fn(name, *lines):
        out[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    hexes = [f"{i:02X}" for i in range(256)]
    tables = {"h": hexes}
    for k in range(3):
        for name, base in (("p", SHIFT_PLUS), ("n", SHIFT_MINUS)):
            tables[f"{name}{k}"] = ["".join(chr(base + k * 8 + b) for b in range(8) if v >> b & 1 and k * 8 + b < 23) for v in range(256)]
    areas, plain = [{"text": ""}], [{"text": ""}]
    for a in spec["areas"]:
        areas.append(kit.hud(a["name"], "map_text", "bar", a.get("tint", "paper"), align="center"))
        plain.append({"text": a["name"]})
    ways = [[]]
    for p in places:
        trail = _route_text(kit, f"route_{p['id']}", 28) if f"route_{p['id']}" in kit.glyphs else []
        ways.append([*trail, _line(kit, [f"track_{p['id']}"])])
    light = [(m["id"], w) for m in maps for w in (0, 1)] if _newer(kit) else []
    values = ",".join([*(f"{k}:{json.dumps(v)}" for k, v in tables.items()), f"areas:{dump(areas)}", f"plains:{dump(plain)}", f"ways:{dump(ways)}",
                       *(f"tiles_{m}_{w}:{dump([_tiles(kit, m, bool(w), c) for c in DAYLIGHT])}" for m, w in light)])
    bars = spec["channel"] == "bossbar"
    bar = f"{ns}:map_$(id)"
    my_bar = f"execute store result storage {ns}:v bar.id int 1 run scoreboard players get @s {ns}.id"
    score = lambda name, value: f"scoreboard players set {name} {ns} {value}"
    op = lambda a, o, b: f"scoreboard players operation {a} {o} {b}"
    fn("load",
       f"scoreboard objectives add {ns} dummy", f"scoreboard objectives add {ns}.yaw dummy", f"scoreboard objectives add {ns}.turn dummy", f"scoreboard objectives add {ns}.zoom dummy",
       f"scoreboard objectives add {ns}.spin dummy", f"scoreboard objectives add {ns}.world dummy", f"scoreboard objectives add {ns}.way dummy", f"scoreboard objectives add {ns}.id dummy",
       f"scoreboard objectives add {ns}.area dummy", f"scoreboard objectives add {ns}.mark dummy", f"scoreboard objectives add {ns}.do trigger",
       *(score(f"#{v}", v) for v in (2, 8, 20, 256, 512, 1024, *([1500] if light else []), 4096, 65536, 131072, 1048576, 4194304)),
       f"data merge storage {ns}:t {{{values}}}",
       f'data merge storage {ns}:v {{k0:"",k1:"",k2:"",n0:"",n1:"",n2:"",pins:[],way:[],area:{{text:""}},plain:{{text:""}}}}',
       "# The view is read from a marker at 0 0, so that chunk stays loaded. Only what this pack loaded itself is given back by remove.",
       f"execute in minecraft:overworld unless score #loaded {ns} matches 1 store success score #loaded {ns} run forceload add 0 0",
       *([score("#old", 0), f"execute unless data storage {ns}:bars list run scoreboard players operation #old {ns} = #last {ns}.id", f"execute unless data storage {ns}:bars list run data modify storage {ns}:bars list set value []",
          f"function {ns}:bar/setup"] if bars else []),
       f"schedule function {ns}:ready 2t replace")
    fn("ready", "# A marker turns the view of a player into a number without reading the whole player.",
       f"execute in minecraft:overworld unless entity {marker} positioned 0 0 0 run summon marker ~ ~ ~ {{UUID:{_uuid(marker)},Tags:[\"{ns}.view\"]}}")
    fn("show", "# As a player: the minimap appears. Your join function or plugin can call this for everybody.",
       f"tag @s add {ns}.on", f"execute unless score @s {ns}.zoom matches 1..3 run scoreboard players set @s {ns}.zoom 1", f"scoreboard players set @s {ns}.world 0",
       f"execute unless score @s {ns}.spin matches 0..1 run scoreboard players set @s {ns}.spin 0", f"scoreboard players set @s {ns}.turn 1",
       f"scoreboard players enable @s {ns}.do", f"execute unless score @s {ns}.id matches 1.. run function {ns}:number", *([my_bar, f"function {ns}:bar/show with storage {ns}:v bar"] if bars else []))
    if bars:
        fn("bar/show", "# Every player has a bar of his own, because the name of a bar is the same for all who see it. Yellow is the colour whose bar the resource pack makes invisible.",
           f'$execute store success score #new {ns} run bossbar add {bar} ""', f"$execute if score #new {ns} matches 1 run data modify storage {ns}:bars list append value $(id)", f"$bossbar set {bar} color yellow", f"$bossbar set {bar} players @s", f"$bossbar set {bar} visible true")
        fn("bar/hide", f"$bossbar set {bar} visible false")
        fn("bar/remove", f"$bossbar remove {bar}")
        first = (f"data modify storage {ns}:v bar.id set from storage {ns}:bars list[0]", f"data remove storage {ns}:bars list[0]")
        fn("bar/remove_all", f"execute unless data storage {ns}:bars list[0] run return 0", *first, f"function {ns}:bar/remove with storage {ns}:v bar", f"function {ns}:bar/remove_all")
        fn("bar/cleanup", "# Once a second: more bars than players with a map? Then some belong to players who left. They go; whoever returns gets a new one within a second.",
           f"execute store result score #bars {ns} run data get storage {ns}:bars list", f"execute store result score #on {ns} if entity @a[tag={ns}.on]", score("#steps", 20),
           f"execute if score #bars {ns} > #on {ns} run function {ns}:bar/next")
        fn("bar/next", "# The first bar of the list: to the end if its player is here, else away. At most 20 a second.", *first,
           f"execute store result score #bar {ns} run data get storage {ns}:v bar.id", score("#found", 0), f"execute as @a[tag={ns}.on] if score @s {ns}.id = #bar {ns} run scoreboard players set #found {ns} 1",
           f"execute if score #found {ns} matches 1 run data modify storage {ns}:bars list append from storage {ns}:v bar.id",
           f"execute if score #found {ns} matches 0 run function {ns}:bar/remove with storage {ns}:v bar", f"execute if score #found {ns} matches 0 run scoreboard players remove #bars {ns} 1",
           f"scoreboard players remove #steps {ns} 1", f"execute if score #steps {ns} matches 1.. if score #bars {ns} > #on {ns} run function {ns}:bar/next")
        fn("bar/setup", "# A world from before there was a list: enter the bars that exist.", f"execute if score #old {ns} matches ..0 run return 0", f"execute store result storage {ns}:v bar.id int 1 run scoreboard players get #old {ns}",
           f"function {ns}:bar/enter with storage {ns}:v bar", f"scoreboard players remove #old {ns} 1", f"function {ns}:bar/setup")
        fn("bar/enter", score("#new", 0), f"$execute store success score #new {ns} run bossbar get {bar} max", f"$execute if score #new {ns} matches 1 run data modify storage {ns}:bars list append value $(id)")
    fn("number", f"scoreboard players add #last {ns}.id 1", op("@s", "=", "#last").replace("@s =", f"@s {ns}.id =") + f" {ns}.id")
    fn("hide", f"tag @s remove {ns}.on", *([my_bar, f"function {ns}:bar/hide with storage {ns}:v bar"] if bars else ['title @s actionbar ""']))
    fn("tick", f"execute store result score #now {ns} run time query gametime", op(f"#stamp {ns}", "=", f"#now {ns}"), op(f"#stamp {ns}", "%=", f"#8 {ns}"),
       op(f"#beat {ns}", "=", f"#now {ns}"), op(f"#beat {ns}", "%=", f"#20 {ns}"),
       *([f"execute if score #beat {ns} matches 0 store result score #day {ns} run time query daytime", f"execute if score #beat {ns} matches 0 run scoreboard players operation #day {ns} /= #1500 {ns}"] if light else []),
       f"execute as @a[scores={{{ns}.do=1..}}] at @s run function {ns}:do",
       f"execute as @a[tag={ns}.on] at @s run function {ns}:player",
       f"execute as @a[scores={{{ns}.way=1..}}] at @s run function {ns}:way/follow",
       f"execute if score #beat {ns} matches 5 as @e[type=text_display,tag={ns}.way] at @s run function {ns}:way/check",
       *([f"execute if score #beat {ns} matches 15 run function {ns}:bar/cleanup"] if bars else []))
    dims = [f"execute if dimension {m.get('dimension', 'minecraft:overworld')} run scoreboard players set #map {ns} {i + 1}" for i, m in enumerate(maps)]
    fn("player", "# Runs as every player with the map, every tick. Nothing is sent while the player looks in the same direction.",
       score("#map", 0), *dims, f"execute if score #map {ns} matches 0 run return 0",
       f"execute in minecraft:overworld positioned 0.0 0.0 0.0 rotated as @s run tp {marker} ~ ~ ~ ~ ~",
       f"execute store result score #yaw {ns} run data get entity {marker} Rotation[0] 2.8444444", op(f"#yaw {ns}", "%=", f"#1024 {ns}"),
       op(f"#moved {ns}", "=", f"#yaw {ns}"), op(f"#moved {ns}", "-=", f"@s {ns}.yaw"), op(f"@s {ns}.yaw", "=", f"#yaw {ns}"),
       f"scoreboard players add #moved {ns} 512", op(f"#moved {ns}", "%=", f"#1024 {ns}"), f"scoreboard players remove #moved {ns} 512",
       "# still, was still, and no second has passed", f"execute if score #moved {ns} matches 0 if score @s {ns}.turn matches 0 unless score #beat {ns} matches 0 unless score #beat {ns} matches 10 run return 0",
       op(f"@s {ns}.turn", "=", f"#moved {ns}"), op(f"#moved {ns}", "/=", f"#2 {ns}"), f"scoreboard players add #moved {ns} 64",
       f"execute if score #moved {ns} matches ..0 run scoreboard players set #moved {ns} 0", f"execute if score #moved {ns} matches 128.. run scoreboard players set #moved {ns} 127",
       "# code = yaw + turn * 1024 + time * 131072 + zoom * 1048576 + spin * 4194304", op(f"#code {ns}", "=", f"@s {ns}.zoom"), f"scoreboard players remove #code {ns} 1",
       f"execute if score @s {ns}.world matches 1 run scoreboard players set #code {ns} 3",
       op(f"#code {ns}", "*=", f"#8 {ns}"), op(f"#code {ns}", "+=", f"#stamp {ns}"), f"execute if score @s {ns}.spin matches 1 run scoreboard players add #code {ns} 32",
       f"scoreboard players set #128 {ns} 128", op(f"#code {ns}", "*=", f"#128 {ns}"), op(f"#code {ns}", "+=", f"#moved {ns}"), op(f"#code {ns}", "*=", f"#1024 {ns}"), op(f"#code {ns}", "+=", f"#yaw {ns}"),
       *(line_ for i in range(3) for line_ in ((op(f"#byte {ns}", "=", f"#code {ns}"), op(f"#byte {ns}", "%=", f"#256 {ns}"), f"execute store result storage {ns}:v args.b{i} int 1 run scoreboard players get #byte {ns}", op(f"#code {ns}", "/=", f"#256 {ns}")))),
       f"execute if score #beat {ns} matches 0 run function {ns}:area", f"execute if score #beat {ns} matches 10 run function {ns}:area",
       f"execute store result storage {ns}:v args.area int 1 run scoreboard players get @s {ns}.area", score("#way", 0),
       f"execute if score @s {ns}.way matches 1.. " + op("run scoreboard players operation #way " + ns, "=", f"@s {ns}.way").replace("scoreboard players operation run scoreboard", "run scoreboard"),
       f"execute store result storage {ns}:v args.way int 1 run scoreboard players get #way {ns}",
       *([f"execute store result storage {ns}:v args.day int 1 run scoreboard players get #day {ns}"] if light else []),
       f"function {ns}:pick with storage {ns}:v args", f"data modify storage {ns}:v pins set value []", f"function {ns}:pins",
       *([my_bar, f"execute if score #beat {ns} matches 0 run function {ns}:bar/show with storage {ns}:v bar"] if bars else []),
       *(f"execute if score #map {ns} matches {i + 1} if score @s {ns}.world matches {w} run return run " + (f"function {ns}:bar/draw/{m['id']}{'_world' * w} with storage {ns}:v bar" if bars else f"title @s actionbar {dump(line(kit, spec, m['id'], bool(w)))}")
         for i, m in enumerate(maps) for w in (0, 1)))
    if bars:
        for m in maps:
            for w in (0, 1):
                fn(f"bar/draw/{m['id']}{'_world' * w}", f"$bossbar set {bar} name {dump(line(kit, spec, m['id'], bool(w)))}")
    fn("pick", *(f"$data modify storage {ns}:v {a}{i} set from storage {ns}:t {b}{i}[$(b{i})]" for i in range(3) for a, b in (("k", "p"), ("n", "n"))),
       f"$data modify storage {ns}:v area set from storage {ns}:t areas[$(area)]", f"$data modify storage {ns}:v plain set from storage {ns}:t plains[$(area)]",
       f"$data modify storage {ns}:v way set from storage {ns}:t ways[$(way)]", *(f"$data modify storage {ns}:v tiles_{m}_{w} set from storage {ns}:t tiles_{m}_{w}[$(day)]" for m, w in light))
    boxes = []
    for i, a in enumerate(spec["areas"]):
        x1, z1, x2, z2 = a["box"]
        where = next(m for m in maps if m["id"] == a.get("map", maps[0]["id"]))
        boxes.append(f"execute if score #map {ns} matches {maps.index(where) + 1} if entity @s[x={min(x1, x2)},y={a.get('from', -64)},z={min(z1, z2)},dx={abs(x2 - x1)},dy={a.get('to', 320) - a.get('from', -64)},dz={abs(z2 - z1)}] run return run scoreboard players set @s {ns}.area {i + 1}")
    fn("area", "# The first box that contains the player gives the name; put small places before the big ones that surround them.", *boxes, f"scoreboard players set @s {ns}.area 0")
    dot = lambda name: {n: csk.space(-kit.glyphs[f"dot_{name}" + n]["advance"]) for n in ["", *("_" + m["id"] for m in maps[1:])]}
    pins = [f"# Moving markers. Add your own: execute as <entity> run function {ns}:pin/quest"]
    if spec["mobs"]:
        pins.append(f"execute as @e[type=#{ns}:on_map,distance=..48,limit=12,sort=nearest] run function {ns}:pin/mob")
        out[f"data/{ns}/tags/entity_type/on_map.json"] = json.dumps({"values": [{"id": f"minecraft:{t}", "required": False} for t in HOSTILE]}, indent=1) + "\n"
    if spec["party"]:
        pins += [f"tag @s add {ns}.me", f"execute as @a[tag={ns}.party,tag=!{ns}.me,distance=0..] run function {ns}:pin/party", f"tag @s remove {ns}.me"]
    pins.append(f"execute as @e[type=!player,tag={ns}.quest,distance=0..] run function {ns}:pin/quest")
    fn("pins", *pins)
    for name in DYNAMIC:
        fn(f"pin/{name}", f"execute store result score #pin {ns} run data get entity @s Pos[0] 1", f"execute store result score #pin_z {ns} run data get entity @s Pos[2] 1", f"function {ns}:pin/number",
           *(f"execute if score #map {ns} matches {i + 1} run data modify storage {ns}:v pin.c set value \"{_u(kit.glyphs['dot_' + name + ('' if i == 0 else '_' + m['id'])]['char'] + csk.space(-kit.glyphs['dot_' + name]['advance']))}\"" for i, m in enumerate(maps)),
           f"function {ns}:pin/add with storage {ns}:v pin")
    fn("pin/number", "# x and z modulo 4096 as three bytes", op(f"#pin {ns}", "%=", f"#4096 {ns}"), op(f"#pin_z {ns}", "%=", f"#4096 {ns}"), op(f"#pin {ns}", "*=", f"#4096 {ns}"), op(f"#pin {ns}", "+=", f"#pin_z {ns}"),
       *(line_ for i in (2, 1, 0) for line_ in (op(f"#byte {ns}", "=", f"#pin {ns}"), op(f"#byte {ns}", "%=", f"#256 {ns}"), f"execute store result storage {ns}:v pin.b{i} int 1 run scoreboard players get #byte {ns}", op(f"#pin {ns}", "/=", f"#256 {ns}"))))
    fn("pin/add", *(f"$data modify storage {ns}:v pin.h{i} set from storage {ns}:t h[$(b{i})]" for i in range(3)), f"$data modify storage {ns}:v pin.c set value \"$(c)\"", f"function {ns}:pin/write with storage {ns}:v pin")
    fn("pin/write", f"$data modify storage {ns}:v pins append value {{text:\"$(c)\",color:\"#$(h0)$(h1)$(h2)\"}}")

    # --- a tracked place. Every display carries a number of its own (NS.mark); the player remembers the number of the one that is his.
    # A display that no guided player nearby remembers is left over from a teleport, a death or a player who has gone: way/check removes it,
    # also when its chunk is loaded again much later.
    dims_of = {p["id"]: next(m for m in maps if m["id"] == p["map"]).get("dimension", "minecraft:overworld") for p in places}
    words = spec.get("about", {})
    fn("way/stop", f"scoreboard players set @s {ns}.way 0", f"scoreboard players operation #id {ns} = @s {ns}.mark", f"scoreboard players set @s {ns}.mark 0",
       f"execute as @e[type=text_display,tag={ns}.way] if score @s {ns}.mark = #id {ns} run kill @s", f"scoreboard players set @s {ns}.turn 1")
    for i, p in enumerate(places):
        pid, dim, (x, y, z) = p["id"], dims_of[p["id"]], p["at"]
        fn(f"way/to/{pid}", f"# As a player: show the way to {p['label']}.", f"function {ns}:way/stop",
           f"execute unless dimension {dim} run return run title @s actionbar {dump({'text': words.get('elsewhere', '{} is in another world').replace('{}', p['name'])})}",
           f"scoreboard players set @s {ns}.way {i + 1}", f"execute at @s run function {ns}:way/new", "playsound minecraft:block.note_block.chime player @s ~ ~ ~ 0.6 1.4")
        fn(f"way/summon/{pid}", f"data merge entity @s {carrier_nbt(kit, pid, ns + '.way')}")
        fn(f"way/near/{p['id']}", f"execute unless dimension {dim} run return run function {ns}:way/stop",
           f"execute positioned {x} {y} {z} if entity @s[distance=..{spec['arrive']}] run function {ns}:way/arrived/{p['id']}")
        fn(f"way/arrived/{p['id']}", f"function {ns}:way/stop", "title @s times 5 30 15", f"title @s subtitle {dump({'text': p['name'], 'color': 'gold'})}", 'title @s title ""', "playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.5 1.6")
    fn("way/new", "# A display at the eyes of the player, for the place he is guided to.",
       *(f"execute if score @s {ns}.way matches {i + 1} unless dimension {dims_of[p['id']]} run return run function {ns}:way/stop" for i, p in enumerate(places)),
       f"scoreboard players add #last {ns}.mark 1", f"scoreboard players operation @s {ns}.mark = #last {ns}.mark",
       *(f"execute if score @s {ns}.way matches {i + 1} anchored eyes positioned ^ ^ ^ summon text_display run function {ns}:way/new/{p['id']}" for i, p in enumerate(places)))
    for p in places:
        fn(f"way/new/{p['id']}", f"scoreboard players operation @s {ns}.mark = #last {ns}.mark", f"function {ns}:way/summon/{p['id']}")
    fn("way/follow", "# The display stays at the eyes of its player. The shader draws everything at the real place. After a teleport, a death or a new login it is far away: then the player gets a new one.",
       f"scoreboard players operation #id {ns} = @s {ns}.mark", score("#found", 0),
       f"execute store success score #found {ns} anchored eyes positioned ^ ^ ^ as @e[type=text_display,tag={ns}.way,distance=..64] if score @s {ns}.mark = #id {ns} run tp @s ~ ~ ~",
       f"execute if score #found {ns} matches 0 run return run function {ns}:way/new",
       *(f"execute if score @s {ns}.way matches {i + 1} if score #beat {ns} matches 0 run function {ns}:way/near/{p['id']}" for i, p in enumerate(places)))
    fn("way/check", "# As a display, once a second: does a guided player nearby still remember me?", f"scoreboard players operation #id {ns} = @s {ns}.mark", score("#found", 0),
       f"execute as @a[scores={{{ns}.way=1..}},distance=..64] if score @s {ns}.mark = #id {ns} run scoreboard players set #found {ns} 1", f"execute if score #found {ns} matches 0 run kill @s")

    # --- what players may do
    acts = {1: f"scoreboard players add @s {ns}.world 1", 2: f"scoreboard players add @s {ns}.zoom 1", 3: f"scoreboard players add @s {ns}.spin 1", 4: f"function {ns}:toggle", 5: f"function {ns}:way/stop", 6: f"function {ns}:menu"}
    fn("do", f"scoreboard players operation #do {ns} = @s {ns}.do", f"scoreboard players set @s {ns}.do 0", f"scoreboard players enable @s {ns}.do", f"scoreboard players set @s {ns}.turn 1",
       *(f"execute if score #do {ns} matches {n} run {c}" for n, c in acts.items()), *(f"execute if score #do {ns} matches {10 + i} run function {ns}:way/to/{p['id']}" for i, p in enumerate(places)),
       f"execute if score @s {ns}.world matches 2.. run scoreboard players set @s {ns}.world 0", f"execute if score @s {ns}.zoom matches 4.. run scoreboard players set @s {ns}.zoom 1", f"execute if score @s {ns}.spin matches 2.. run scoreboard players set @s {ns}.spin 0")
    fn("toggle", f"execute if entity @s[tag={ns}.on] run return run function {ns}:hide", f"function {ns}:show")
    press = lambda text, n, tip=None: {"label": text, "width": 150, "action": {"type": "minecraft:run_command", "command": f"trigger {ns}.do set {n}"}, **({"tooltip": tip} if tip else {})}
    word = {**{"title": "Map and places", "world": "World map", "zoom": "Zoom", "spin": "Turn with me", "hide": "Minimap on or off", "stop": "Stop guiding"}, **spec.get("about", {})}
    for i, m in enumerate(maps):
        here = [(10 + n, p) for n, p in enumerate(places) if p["map"] == m["id"]]
        out[f"data/{ns}/dialog/{m['id']}.json"] = json.dumps({"type": "minecraft:multi_action", "title": m.get("title", word["title"]), "columns": 2, "pause": False, "after_action": "close",
            "actions": [press(word["world"], 1), press(word["zoom"], 2), press(word["spin"], 3), press(word["hide"], 4),
                        *(press({"text": p["name"], "color": csk._hex(csk._rgb(RAMPS[p["color"]][3]))}, n) for n, p in here), press(word["stop"], 5)]}, indent=1, ensure_ascii=False) + "\n"
    fn("menu", "# As a player: buttons for the map and for every place of this world.", *(f"execute if dimension {m.get('dimension', 'minecraft:overworld')} run dialog show @s {ns}:{m['id']}" for m in maps))

    # --- the vanilla locator bar
    if spec["locator"]:
        # An entity transmits only while its chunk is loaded. A chunk that something else keeps loaded, above all 0 0 for the view of the
        # minimap, is not given back by locator/off.
        chunks = sorted({(dims_of[p["id"]], math.floor(p["at"][0]) >> 4, math.floor(p["at"][2]) >> 4) for p in places} - {("minecraft:overworld", 0, 0)})
        rows = ["# Icons in the vanilla locator bar for every place: an invisible armour stand that transmits. Undo with locator/off.", f"kill @e[type=armor_stand,tag={ns}.locator]",
                *(f"execute in {dim} unless score #chunk{i} {ns} matches 1 store success score #chunk{i} {ns} run forceload add {x * 16} {z * 16}" for i, (dim, x, z) in enumerate(chunks))]
        for p in places:
            dim, (x, y, z) = dims_of[p["id"]], p["at"]
            rows += [f"execute in {dim} run summon armor_stand {x} {y} {z} {{Tags:[\"{ns}.locator\",\"{ns}.l_{p['id']}\"],Marker:1b,Invisible:1b,NoGravity:1b,attributes:[{{id:\"minecraft:waypoint_transmit_range\",base:{p.get('range', 300)}}}]}}",
                     f"waypoint modify @e[type=armor_stand,tag={ns}.l_{p['id']},limit=1] style set {csk.NS}:{p['icon']}", f"waypoint modify @e[type=armor_stand,tag={ns}.l_{p['id']},limit=1] color hex {csk._hex(csk._rgb(RAMPS[p['color']][3]))[1:]}"]
        fn("locator/on", *rows)
        fn("locator/off", f"kill @e[type=armor_stand,tag={ns}.locator]",
           *(row for i, (dim, x, z) in enumerate(chunks) for row in (f"execute in {dim} if score #chunk{i} {ns} matches 1 run forceload remove {x * 16} {z * 16}", score(f"#chunk{i}", 0))))
    fn("remove", f"tag @a remove {ns}.on", f"kill @e[type=text_display,tag={ns}.way]", f"kill {marker}", *([f"function {ns}:locator/off"] if spec["locator"] else []),
       *([f"function {ns}:bar/remove_all"] if bars else []), f"execute in minecraft:overworld if score #loaded {ns} matches 1 run forceload remove 0 0",
       *(f"scoreboard objectives remove {ns}{o}" for o in ("", ".yaw", ".turn", ".zoom", ".spin", ".world", ".way", ".mark", ".id", ".area", ".do")), f"data remove storage {ns}:t h", f"data remove storage {ns}:v args", *([f"data remove storage {ns}:bars list"] if bars else []))
    out["data/minecraft/tags/function/load.json"] = json.dumps({"values": [f"{ns}:load"]}) + "\n"
    out["data/minecraft/tags/function/tick.json"] = json.dumps({"values": [f"{ns}:tick"]}) + "\n"
    fmt = csk.VERSIONS["1.21.11"]["data_pack"]
    out["pack.mcmeta"] = json.dumps({"pack": {"description": "Minimap, world map and waypoints", "min_format": fmt, "max_format": fmt}}) + "\n"
    return out


def _u(text) -> str:
    return "".join(f"\\u{ord(c):04x}" if ord(c) > 126 else c for c in text)


def _uuid(text) -> str:
    v = int(text.replace("-", ""), 16)
    parts = [(v >> s) & 0xFFFFFFFF for s in (96, 64, 32, 0)]
    return "[I;" + ",".join(str(p - (1 << 32) if p >> 31 else p) for p in parts) + "]"


def locator_styles(spec) -> dict[str, bytes]:
    """Waypoint styles for the vanilla locator bar: the drawing nearby, then a smaller plate, then a dot. White parts take the waypoint colour."""
    out = {}
    for icon in sorted({p["icon"] for p in _spec(spec)["places"]}):
        art = _drawing(ICONS[icon], "snow")
        small = art[1:10, 1:10].copy()
        dot = lambda n: np.where((np.abs(np.mgrid[0:9, 0:9] - 4).sum(0) <= n)[..., None], np.where((np.abs(np.mgrid[0:9, 0:9] - 4).sum(0) < n)[..., None], [255, 255, 255, 255], [23, 18, 28, 255]), 0).astype(np.uint8)
        for i, part in enumerate((art[:, :], dot(4), dot(3))):
            h, w = part.shape[:2]
            out[f"assets/{csk.NS}/textures/gui/sprites/hud/locator_bar_dot/{icon}_{i}.png"] = csk.write_png(w, h, np.ascontiguousarray(part).tobytes())
        out[f"assets/{csk.NS}/waypoint_style/{icon}.json"] = (json.dumps({"near_distance": 48, "far_distance": 160, "sprites": [f"{csk.NS}:{icon}_{i}" for i in range(3)]}) + "\n").encode()
    return out


LISTING = "mck-parts.json"                                            # in a data pack: which files each tool has written


def write(folder, files, tool=None) -> None:
    """Write a part of a data pack. Function and other tags that are there already are added up, so several tools can share one folder. With a tool
    name the files of its last build that are not needed any more are removed."""
    folder = Path(folder)
    book = folder / LISTING
    parts = json.loads(book.read_text(encoding="utf-8")) if book.is_file() else {}
    shared = lambda rel: rel == "pack.mcmeta" or re.match(r"data/[^/]+/tags/", rel)
    for rel in set(parts.get(tool, ())) - set(files):
        if not shared(rel):
            (folder / rel).unlink(missing_ok=True)
    for rel, data in files.items():
        path, data = folder / rel, data if isinstance(data, bytes) else data.encode()
        if path.is_file() and shared(rel):
            if rel == "pack.mcmeta":
                continue
            try:
                there, new = json.loads(path.read_text(encoding="utf-8")), json.loads(data)
            except ValueError as e:
                raise HudMapError(f"{path} is not valid JSON ({e}); correct or remove it") from None
            if not new.get("replace"):
                data = (json.dumps({**there, "values": [*there.get("values", []), *(v for v in new["values"] if v not in there.get("values", []))]}) + "\n").encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if tool:
        parts[tool] = sorted(files)
        book.write_text(json.dumps(parts, indent=1) + "\n", encoding="utf-8")


def build(spec, resources, datapack=None, more=None, mc=None, daylight=False) -> dict:
    """Write both packs. Parts of other tools in the same folders stay. more: other features of core_shader_kit for the same resource pack.
    mc: versions of the resource pack, see core_shader_kit.versions(); None keeps those of the folder. The data pack is written for 1.21.11; pack_port.py translates it.
    daylight: the server also says how bright the map is. Set it when both packs are built for 1.21.11 and translated afterwards, or the map has no night there."""
    spec = _spec(spec)
    manifest = csk.add("hud_map", features(spec, more), resources, files=locator_styles(spec) if spec["locator"] else None, standalone=True, mc=mc)
    if datapack:
        write(datapack, data_pack(csk.Kit({**manifest, "daylight": daylight}), spec), "hud_map")
    return manifest


# ---------------------------------------------------------------- is the picture still true?

SOURCE = "hud-map-source.json"                                        # in the resource folder of a build from a file; the game ignores it


def _prints(config) -> dict[str, str]:
    """Hash of the configuration and of every map file it names."""
    config = Path(config)
    names = {m["map"] for m in json.loads(config.read_text(encoding="utf-8")).get("maps", [])}
    return {n: hashlib.sha1(f.read_bytes()).hexdigest() if f.is_file() else "missing" for n, f in [("", config), *((n, config.parent / n) for n in sorted(names))]}


def build_file(config, resources, datapack=None, mc=None) -> tuple[dict, list[str]]:
    """build() for a configuration file; remembers from which files, for stale() and refresh(). Returns (manifest, notes)."""
    config, resources = Path(config), Path(resources)
    spec = _config(config)
    manifest = build(spec, resources, datapack, mc=mc)
    relative = lambda p: Path(os.path.relpath(p, resources)).as_posix()
    (resources / SOURCE).write_text(json.dumps({"config": relative(config), "datapack": relative(datapack) if datapack else None, "files": _prints(config)}, indent=1) + "\n", encoding="utf-8")
    return manifest, replaced(_spec(spec))


def stale(resources) -> list[str]:
    """What changed since the minimap in this folder was built: names of map files, or the configuration. Empty = up to date, or not built from a file."""
    note = Path(resources) / SOURCE
    if not note.is_file():
        return []
    was = json.loads(note.read_text(encoding="utf-8"))
    config = Path(resources) / was["config"]
    if not config.is_file():
        return []
    now = _prints(config)
    return [n or config.name for n in sorted({*was["files"], *now}) if was["files"].get(n) != now.get(n) and now.get(n) != "missing"]


def refresh(resources) -> list[str]:
    """Build the minimap in this folder again if its map changed. Returns what had changed."""
    changed = stale(resources)
    if changed:
        was = json.loads((Path(resources) / SOURCE).read_text(encoding="utf-8"))
        build_file(Path(os.path.normpath(Path(resources) / was["config"])), resources, Path(os.path.normpath(Path(resources) / was["datapack"])) if was["datapack"] else None)
    return changed


# ---------------------------------------------------------------- command line

EXAMPLE = {
    "namespace": "hudmap", "minimap": {"slot": "top_right", "offset": [-6, 6], "size": 82, "frame": "round", "look": "wood"},
    "maps": [{"id": "spawn", "map": "spawn.schem", "origin": [0, 0, 0], "dimension": "minecraft:overworld", "title": "Spawn", "spawn": [0, 53, 38], "tint": {"grass": "#7FB069"}, "void": "#7EAACE"}],
    "places": [{"id": "market", "map": "spawn", "name": "Market", "icon": "shop", "color": "gold", "at": [20, 53, 10]}, {"id": "portal", "map": "spawn", "name": "Portals", "icon": "portal", "color": "blue", "at": [0, 53, -30], "always": True}],
    "areas": [{"map": "spawn", "name": "Old square", "box": [-18, -18, 18, 18]}], "mobs": True, "party": True, "arrive": 5, "locator": True}

JAVA = """\
/** Moves the map line and brings it back. yaw in degrees, turn = change since the last tick, time = world.getGameTime(). */
static Component mapLine(Component glyphs, float yaw, float turn, long time, int zoom, boolean rotate, boolean world) {
    int k = Math.floorMod((int) Math.floor(yaw * 1024 / 360), 1024) | (Math.clamp(Math.round(turn * 512 / 360), -64, 63) + 64) << 10
          | (int) (time % 8) << 17 | (world ? 3 : zoom - 1) << 20 | (rotate ? 1 : 0) << 22;
    StringBuilder there = new StringBuilder(), back = new StringBuilder();
    for (int i = 0; i < 23; i++) if ((k >> i & 1) == 1) { there.append((char) (0xF800 + i)); back.append((char) (0xF820 + i)); }
    return Component.text(there.toString()).append(glyphs).append(Component.text(back.toString()))
        .font(Key.key("mck", "hud")).color(NamedTextColor.WHITE).shadowColor(ShadowColor.shadowColor(0));
}
/** Colour of a moving marker and of a moving waypoint. */
static TextColor target(Location at) { return TextColor.color((at.getBlockX() & 4095) << 12 | at.getBlockZ() & 4095); }
/** Text opacity of the display that carries a moving waypoint. */
static byte height(double y) { return (byte) Math.clamp(Math.round((y + 64) / 2) + 16, 4, 255); }"""


def _config(path) -> dict:
    path = Path(path)
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or not isinstance(spec.get("maps", []), list):
        raise HudMapError(f"{path}: the configuration is an object with a list of maps, see `hud_map.py example`")
    for m in spec.get("maps", []):
        if not isinstance(m, dict) or not isinstance(m.get("map"), str):
            raise HudMapError(f"{path}: map {m.get('id', '?') if isinstance(m, dict) else m!r} needs \"map\": the path of its .schem file, counted from the folder of the configuration")
        m["map"] = str(path.parent / m["map"])
    return spec


def look(spec, out) -> None:
    """Minimap, world map and waypoints on one picture, drawn by the real shader without the game (needs EGL)."""
    import tempfile
    from core_shader_gl import render_line
    spec = _spec(spec)
    with tempfile.TemporaryDirectory() as tmp:
        kit = csk.Kit(build(spec, tmp))
        files = csk._pack_files(tmp)
    first, places = spec["maps"][0], [p for p in spec["places"] if p["map"] == spec["maps"][0]["id"]]
    x, y, z = first.get("spawn", (0, 64, 0))
    camera, white = (x + 0.5, y + 1.62, z + 0.5), (255, 255, 255)

    def flat(node, colour="#FFFFFF"):
        if "with" in node:
            node = node["with"][0]
        colour = node.get("color", colour)
        chars = {g["char"]: i for i, g in kit.glyphs.items()}
        got = [(chars[c], csk._rgb(colour), 255) for c in node.get("text", "") if c in chars]
        return got + [q for e in node.get("extra", []) for q in flat(e, colour)]
    track = places[0]["id"] if places else None
    sheet = Image.new("RGB", (1280, 1080))
    for i, (world, zoom, yaw, day) in enumerate(((True, 1, 200, 255), (False, 1, 200, 255), (False, 2, 130, (70, 76, 120)))):
        raw = render_line(files, flat(component(kit, first["id"], yaw, zoom=zoom, rotate=zoom > 1, world=world, track=track)), shift=line_value(yaw, 0, 0, zoom, zoom > 1, world), camera=camera, size=(1280, 720), daylight=day)
        im = Image.frombytes("RGBA", (1280, 720), raw).convert("RGB")
        sheet.paste(im if world else im.crop((920, 0, 1280, 360)), (0, 0) if world else (360 * (i - 1), 720))
    if places:
        items = [q for p in places[:6] for q in flat(carrier_text(kit, p["id"]))]
        raw = render_line(files, items, camera=(*camera, 180, 5), size=(560, 315), background=(126, 150, 170))
        sheet.paste(Image.frombytes("RGBA", (560, 315), raw).convert("RGB"), (720, 742))
    sheet.save(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("example")
    p = sub.add_parser("picture")
    p.add_argument("map"), p.add_argument("out"), p.add_argument("--tint", default=""), p.add_argument("--scale", type=int, default=4)
    p = sub.add_parser("build")
    p.add_argument("config"), p.add_argument("resources"), p.add_argument("datapack", nargs="?"), p.add_argument("--mc", help="1.21.11, 26.3, 26.4 or all")
    for name in ("refresh", "check"):
        p = sub.add_parser(name)
        p.add_argument("resources")
    p = sub.add_parser("look")
    p.add_argument("config"), p.add_argument("out")
    p = sub.add_parser("strings")
    p.add_argument("resources")
    a = parser.parse_args(argv)
    try:
        if a.cmd == "example":
            print(json.dumps(EXAMPLE, indent=1))
        elif a.cmd == "picture":
            art = picture(_load({"map": a.map}), dict(q.split("=") for q in a.tint.split(",") if q))
            Image.fromarray(art[..., :3]).resize((art.shape[1] * a.scale, art.shape[0] * a.scale), 0).save(a.out)
            print(a.out)
        elif a.cmd == "build":
            m, notes = build_file(a.config, a.resources, a.datapack, a.mc)
            ns = _spec(_config(a.config))["namespace"]
            for note in notes:
                print(f"note: {note}")
            print(f"{a.resources}: {len(m['glyphs'])} glyphs" + (f"\n{a.datapack}: /reload, then as a player /function {ns}:show and /trigger {ns}.do set 6 for the menu" if a.datapack else ""))
        elif a.cmd in ("refresh", "check"):
            changed = (refresh if a.cmd == "refresh" else stale)(a.resources)
            if not (Path(a.resources) / SOURCE).is_file():
                raise HudMapError(f"{a.resources} was not built from a configuration file by `hud_map.py build`")
            print(f"changed: {', '.join(changed)}. " + ("Built again." if a.cmd == "refresh" else f"The minimap shows the old map; run: hud_map.py refresh {a.resources}") if changed else "The minimap is up to date.")
            return 1 if changed and a.cmd == "check" else 0
        elif a.cmd == "look":
            look(_config(a.config), a.out)
            print(a.out)
        else:
            kit = csk.Kit(a.resources)
            for i, g in kit.glyphs.items():
                if g["kind"] in csk.MAP_KINDS + csk.WAY_KINDS or i == "map_frame":
                    print(f"{g['kind']:9}{i:22}{_u(g['char'])}  advance {g['advance']}  {g.get('map', '')}")
            print("\n" + JAVA)
    except (csk.KitError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Detail library for map_builder: everything between "the shape is right" and "this looks finished".

    from map_builder import Map
    import map_details as d
    m = Map(96, 90, 96, seed=3)
    ...                                                       # terrain first
    home = d.house(3, 2, floors=2, style="harvest", rooms=("tavern", "bedroom"), seed=4)
    d.place(m, home, 20, -8, "west", name="inn")              # foundation, steps, furnished rooms, marks
    d.grand_tree(m, -18, m.ground(-18, 6), 6, "oak", 1.4)
    d.market_stall(m, 4, 12, "north", color="orange", goods="fruit")
    print(d.report_text(d.detail_report(m, start=(0, 41, 30))))

Measure any schematic, also one built by hand:  python map_details.py report spawn.schem --at 0,53,38 [--json out.json]
List the catalogue:                             python map_details.py list

Conventions. `look` is the direction something faces (north, south, west, east). Small parts are written in a local frame:
u to the right, h up, o out of the wall or towards the viewer. In their block states @ means "faces out", ! "faces in",
< and > "left / right along the wall". Everything is seeded by position and by the map's seed, so a rebuild is identical.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import re
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

import map_builder as mb
from map_builder import (BLOCKS, DIRS, OPP, Byte, Float, Map, banner_data, curve, fbm, is_full, light_level, mix, parse, rand, shelf_data, sign_text, smooth,
                         value_noise)

TURN = {"south": 0, "west": 1, "north": 2, "east": 3}
_CW = {"south": "west", "west": "north", "north": "east", "east": "south"}
_NAMES = {"@": lambda f: f, "!": lambda f: OPP[f], ">": lambda f: OPP[_CW[f]], "<": lambda f: _CW[f]}


# ================================================================== frames and materials
@functools.lru_cache(maxsize=20000)
def face(state: str, look: str) -> str:
    """Fill the direction marks of a state: face("oak_stairs[facing=!]", "south") -> oak_stairs[facing=north]."""
    if "[" not in state:
        return state

    def put(hit):
        d = _NAMES[hit[2]](look)
        return hit[1] + ({"axis=": "x" if d in ("east", "west") else "z", "rotation=": str(TURN[d] * 4)}.get(hit[1], d))
    return re.sub(r"(axis=|rotation=|)([@!<>])", put, state)


class Side:
    """Local frame at x, y, z facing `look`:  s(u, h, o, "lantern")  writes a block. u right, h up, o forward."""

    def __init__(self, m: Map, x, y, z, look="south", words=None):
        self.m, self.x, self.y, self.z, self.look, self.words = m, x, y, z, look, words or {}
        self.f, self.r = DIRS[look], DIRS[OPP[_CW[look]]]

    def at(self, u, h, o):
        return self.x + self.r[0] * u + self.f[0] * o, self.y + h, self.z + self.r[1] * u + self.f[1] * o

    def __call__(self, u, h, o, block, keep=False, data=None):
        if isinstance(block, str):
            if "{" in block:
                block = block.format(**self.words)
            block = face(block, self.look)
        self.m.set(*self.at(u, h, o), block, keep=keep, data=data)

    def get(self, u, h, o):
        return self.m.get(*self.at(u, h, o))

    def fill(self, u1, h1, o1, u2, h2, o2, block, keep=False):
        for u in range(min(u1, u2), max(u1, u2) + 1):
            for o in range(min(o1, o2), max(o1, o2) + 1):
                for h in range(min(h1, h2), max(h1, h2) + 1):
                    self(u, h, o, block, keep=keep)


def fam(name: str, part: str = "") -> str:
    """Member of a block family: fam("spruce", "stairs"), fam("brick") -> bricks. Missing members use the closest relative
    (fam("prismarine_brick", "wall") -> prismarine_wall)."""
    if part:
        near = (name, name.removeprefix("smooth_"), name.removesuffix("_brick"), name.removeprefix("cut_"))
        return next((f"{n}_{part}" for n in near if f"{n}_{part}" in BLOCKS), f"{name}_{part}")
    return next((c for c in (name + "_planks", name + "s", name, name.replace("brick", "bricks"), name + "_block") if c in BLOCKS), name)


def beam(wood: str) -> str:
    """The stripped trunk of a wood family: a log, for warped and crimson a stem, for bamboo its block."""
    return f"stripped_{wood}_{dict(warped='stem', crimson='stem', bamboo='block').get(wood, 'log')}"


def pick(block, x, y, z) -> str:
    """The single state a mix() or gradient() gives at one place."""
    if not callable(block):
        return block
    which, names = block(np.array([round(x)]), np.array([round(y)]), np.array([round(z)]))
    return names[int(which[0])]


def gradient(*blocks, y0, y1, blur=1.6, seed=0):
    """Vertical fade from the first block at y0 to the last at y1, with ragged borders. Entries may be mixes of states."""
    names, parts = [], []
    for b in blocks:
        if callable(b):
            _, n = b(np.array([0]), np.array([0]), np.array([0]))
        else:
            n = [b]
        parts.append((b, len(names)))
        names += n

    def choose(x, y, z):
        x, y, z = np.asarray(x), np.asarray(y), np.asarray(z)
        t = (y - y0 + value_noise(x / 2.7, y / 2.7, z / 2.7, seed=seed) * blur + (rand(x, y, z, seed=seed + 3) - .5) * blur) / max(1, y1 - y0) * len(blocks)
        level = np.clip(np.floor(t), 0, len(blocks) - 1).astype(int)
        out = np.zeros(len(x), int)
        for i, (b, start) in enumerate(parts):
            sel = level == i
            if sel.any():
                out[sel] = start + (b(x[sel], y[sel], z[sel])[0] if callable(b) else 0)
        return out, names
    return choose


def strata(*layers, warp=5.0, scale=22.0, seed=0):
    """Rock in tilted, wavy bands: strata(("stone", 5), ("andesite", 2), ("tuff", 3)); numbers are band heights in blocks."""
    names = [n for n, _ in layers]
    edges = np.cumsum([t for _, t in layers], dtype=float)

    def choose(x, y, z):
        x, y, z = (np.asarray(v, float) for v in (x, y, z))
        h = y + value_noise(x / scale, z / scale, seed=seed) * warp + x * .10 + value_noise(x / 4, y / 4, z / 4, seed=seed + 1) * .9 + rand(x, y, z, seed=seed + 2) * .7
        return np.minimum(np.searchsorted(edges, h % edges[-1], side="right"), len(names) - 1), names
    return choose


def bands(*layers, y0=0):
    """Clean horizontal stripes that repeat upwards from y0: bands(("white_concrete", 5), ("red_concrete", 5), y0=60)."""
    names = [n for n, _ in layers]
    edges = np.cumsum([t for _, t in layers])

    def choose(x, y, z):
        return np.searchsorted(edges, (np.asarray(y) - y0) % edges[-1], side="right"), names
    return choose


AGED = {"stone_bricks": ("mossy_stone_bricks", "cracked_stone_bricks"), "cobblestone": ("mossy_cobblestone",), "deepslate_bricks": ("cracked_deepslate_bricks",), "deepslate_tiles": ("cracked_deepslate_tiles",),
        "stone_brick_stairs": ("mossy_stone_brick_stairs",), "stone_brick_slab": ("mossy_stone_brick_slab",), "cobblestone_stairs": ("mossy_cobblestone_stairs",), "cobblestone_slab": ("mossy_cobblestone_slab",),
        "cobblestone_wall": ("mossy_cobblestone_wall",), "stone_brick_wall": ("mossy_stone_brick_wall",), "bricks": ("granite",), "smooth_sandstone": ("sandstone",), "white_terracotta": ("calcite",)}


def weather(m: Map, x1, y1, z1, x2, y2, z2, amount=.25, table=None, seed=0):
    """Age a finished structure: swaps blocks for their mossy or cracked version in patches, more of them near the ground."""
    table = table or AGED
    for y in range(max(0, y1), min(m.h, y2 + 1)):
        low = 1.6 - 1.2 * (y - y1) / max(1, y2 - y1)
        for z in range(z1, z2 + 1):
            for x in range(x1, x2 + 1):
                name, _, rest = m.get(x, y, z).partition("[")
                if name in table and value_noise(x / 2.5, y / 2.5, z / 2.5, seed=m.seed + seed) * .5 + .5 < amount * low:
                    options = table[name]
                    m.set(x, y, z, options[int(rand(x, y, z, seed=seed) * len(options))] + (f"[{rest}" if rest else ""))


@dataclass(frozen=True)
class Style:
    """Materials of a building. Blocks may be mixes; `wood`, `roof` and `trim` are family names (spruce, brick, deepslate_tile)."""
    base: object = "cobblestone"          # plinth and foundation
    wall: object = "white_terracotta"     # filling between the posts
    upper: object = None                  # filling of the upper floors, default = wall
    frame: str = "stripped_dark_oak_log"  # posts and beams, a log
    wood: str = "spruce"                  # doors, shutters, furniture
    roof: object = "dark_oak"
    trim: str = "spruce"                  # roof edges and ridge
    floor: object = "spruce_planks"
    lining: str = "spruce_planks"         # ceiling under the roof
    glass: str = "glass_pane"
    light: str = "lantern"                # a lantern block that can hang (lantern, soul_lantern, copper lanterns)
    color: str = "red"                    # carpets, beds, banners
    hearth: str = "brick"
    plants: tuple = ("potted_red_tulip", "potted_fern", "potted_azalea_bush")
    snow: bool = False
    furniture: str = ""                   # wood of the furniture, default = wood


STYLES = {
    "sakura": Style(mix(("stone_bricks", 4), ("andesite", 1), ("mossy_stone_bricks", 1)), mix(("calcite", 5), ("white_terracotta", 1), size=4), None, "stripped_dark_oak_log", "cherry", mix(("dark_prismarine", 1)), "dark_oak", "spruce_planks", "spruce_planks",
                    "white_stained_glass_pane", "lantern", "pink", "stone_brick", ("potted_cherry_sapling", "potted_pink_tulip", "potted_bamboo", "potted_flowering_azalea_bush"), furniture="spruce"),
    "garden": Style(mix(("cobblestone", 2), ("mossy_cobblestone", 2), ("andesite", 1)), mix(("birch_planks", 3), ("stripped_birch_wood", 1)), "calcite", "stripped_cherry_log", "birch", "cherry", "birch", "birch_planks", "birch_planks",
                    "glass_pane", "lantern", "lime", "brick", ("potted_allium", "potted_white_tulip", "potted_pink_tulip", "potted_azalea_bush")),
    "harbour": Style(mix(("sandstone", 2), ("stone_bricks", 1), ("andesite", 1)), mix(("white_terracotta", 1), ("calcite", 4), ("smooth_quartz", 1), size=4), None, "stripped_oak_log", "warped", mix(("brick", 7), ("granite", 1), size=1.2), "smooth_sandstone", "oak_planks", "oak_planks",
                     "light_blue_stained_glass_pane", "lantern", "cyan", "smooth_sandstone", ("potted_blue_orchid", "potted_cactus", "potted_bamboo", "potted_oxeye_daisy"), furniture="oak"),
    "reed": Style("stripped_jungle_log", "bamboo_mosaic", "bamboo_planks", "stripped_jungle_log", "jungle", mix(("bamboo_mosaic", 4), ("bamboo", 1), size=2), "jungle", "bamboo_planks", "bamboo_planks", "glass_pane", "lantern", "orange", "mud_brick",
                  ("potted_bamboo", "potted_jungle_sapling", "potted_fern", "potted_orange_tulip")),
    "harvest": Style(mix(("cobblestone", 3), ("stone_bricks", 2), ("andesite", 1), ("mossy_cobblestone", 1), size=2), mix(("white_terracotta", 6), ("calcite", 1), size=3), None, "stripped_dark_oak_log", "spruce", mix(("dark_oak", 7), ("spruce", 1), size=1.2), "spruce", "spruce_planks", "spruce_planks",
                     "glass_pane", "lantern", "orange", "brick", ("potted_orange_tulip", "potted_red_tulip", "potted_brown_mushroom", "potted_fern")),
    "farm": Style(mix(("cobblestone", 3), ("mossy_cobblestone", 1)), mix(("red_terracotta", 4), ("mangrove_planks", 1), size=4), None, "stripped_birch_log", "dark_oak", mix(("spruce", 7), ("oak", 1), size=1.2), "birch", "coarse_dirt", "spruce_planks",
                  "glass_pane", "lantern", "yellow", "brick", ("potted_red_tulip", "potted_dandelion")),
    "nordic": Style(mix(("cobbled_deepslate", 2), ("cobblestone", 2), ("andesite", 1)), "spruce_log[axis=>]", None, "stripped_dark_oak_log", "spruce", mix(("deepslate_tile", 4), ("cobbled_deepslate", 1), size=1.2), "dark_oak", "spruce_planks", "stripped_spruce_log[axis=x]",
                    "yellow_stained_glass_pane", "lantern", "red", "stone_brick", ("potted_spruce_sapling", "potted_fern", "potted_dead_bush"), True),
    "stone": Style(mix(("stone_bricks", 4), ("andesite", 1), ("cobblestone", 1)), mix(("stone_bricks", 5), ("cracked_stone_bricks", 1), ("andesite", 1), size=2), None, "stripped_spruce_log", "spruce", mix(("deepslate_tile", 1)), "stone_brick", "polished_andesite", "spruce_planks",
                   "light_gray_stained_glass_pane", "lantern", "blue", "stone_brick", ("potted_fern", "potted_blue_orchid")),
    "night": Style("deepslate_bricks", mix(("deepslate_bricks", 4), ("deepslate_tiles", 1), ("cracked_deepslate_bricks", 1), size=2), "polished_diorite", "stripped_pale_oak_log", "dark_oak", mix(("waxed_oxidized_cut_copper", 3), ("waxed_weathered_cut_copper", 2)), "deepslate_brick",
                   "dark_oak_planks", "dark_oak_planks", "light_blue_stained_glass_pane", "soul_lantern", "blue", "deepslate_brick", ("potted_blue_orchid", "potted_cornflower", "potted_spruce_sapling"), True),
    "desert": Style(mix(("sandstone", 3), ("cut_sandstone", 1)), mix(("smooth_sandstone", 4), ("sandstone", 1), ("birch_planks", 1)), None, "stripped_acacia_log", "acacia", mix(("smooth_red_sandstone", 1)), "cut_copper", "smooth_sandstone", "acacia_planks", "orange_stained_glass_pane",
                    "lantern", "orange", "mud_brick", ("potted_cactus", "potted_dead_bush", "potted_acacia_sapling")),
    "hoian": Style("bricks", mix(("bamboo_planks", 4), ("yellow_terracotta", 1), size=4), None, "stripped_bamboo_block", "dark_oak", mix(("brick", 5), ("mud_brick", 1), size=1.3), "dark_oak", "dark_oak_planks", "dark_oak_planks",
                   "yellow_stained_glass_pane", "lantern", "red", "brick", ("potted_bamboo", "potted_red_tulip", "potted_flowering_azalea_bush", "potted_fern")),
    "western": Style("cobblestone", mix(("oak_planks", 3), ("spruce_planks", 2), size=3), "spruce_planks", "stripped_spruce_log", "spruce", mix(("dark_oak", 4), ("spruce", 1), size=1.4), "oak", "spruce_planks", "spruce_planks",
                     "glass_pane", "lantern", "red", "brick", ("potted_cactus", "potted_dead_bush", "potted_acacia_sapling")),
    "candy": Style("pink_concrete", mix(("white_terracotta", 5), ("white_concrete", 2), size=3), "pink_terracotta", "stripped_cherry_log", "cherry", mix(("resin_brick", 3), ("mangrove", 1), size=1.4), "smooth_quartz", "cherry_planks", "cherry_planks",
                   "magenta_stained_glass_pane", "lantern", "pink", "quartz", ("potted_pink_tulip", "potted_cherry_sapling", "potted_allium")),
    "mushroom": Style(mix(("mossy_cobblestone", 2), ("cobblestone", 1)), "mushroom_stem", None, "stripped_oak_log", "oak", mix(("mangrove", 5), ("crimson", 1), size=1.4), "birch", "spruce_planks", "spruce_planks",
                      "yellow_stained_glass_pane", "lantern", "orange", "mossy_cobblestone", ("potted_red_mushroom", "potted_brown_mushroom", "potted_fern")),
    "cloud": Style("smooth_quartz", mix(("calcite", 3), ("quartz_bricks", 2), size=3), None, "quartz_pillar", "birch", mix(("prismarine_brick", 1)), "smooth_quartz", "birch_planks", "birch_planks",
                   "light_blue_stained_glass_pane", "lantern", "yellow", "quartz", ("potted_white_tulip", "potted_lily_of_the_valley", "potted_oxeye_daisy")),
    "clinic": Style("stone_bricks", mix(("diorite", 1), ("calcite", 4), ("light_gray_terracotta", 1), size=2.6), None, "polished_basalt", "pale_oak", mix(("deepslate_tile", 4), ("cobbled_deepslate", 1), size=1.4), "stone_brick", "polished_andesite", "polished_andesite",
                    "light_gray_stained_glass_pane", "soul_lantern", "light_gray", "stone_brick", ("potted_dead_bush", "potted_fern")),
    "elder": Style(mix(("tuff_bricks", 3), ("tuff", 1), ("mossy_cobblestone", 1)), mix(("pale_oak_planks", 3), ("stripped_pale_oak_wood", 1)), None, "dark_oak_log", "pale_oak", mix(("mossy_stone_brick", 2), ("tuff_brick", 3)), "dark_oak", "dark_oak_planks", "dark_oak_planks",
                   "green_stained_glass_pane", "lantern", "green", "tuff_brick", ("potted_red_mushroom", "potted_open_eyeblossom", "potted_fern")),
}


def style_of(style, **changes) -> Style:
    """A named style, or your own, with some fields replaced."""
    s = STYLES[style] if isinstance(style, str) else style
    return replace(s, **changes) if changes else s


def _words(s: Style, rng=None):
    n = 0 if rng is None else int(rng.integers(0, 99))
    return {"w": s.wood, "c": s.color, "l": s.light, "p": s.plants[n % len(s.plants)], "q": s.plants[(n + 1) % len(s.plants)], "f": s.frame, "k": s.hearth if f"{s.hearth}_wall" in BLOCKS else s.hearth.removeprefix("smooth_"), "K": fam(s.hearth), "b": fam(s.wood), "t": s.trim if fam(s.trim, "stairs").startswith(s.trim) else s.trim.removeprefix("smooth_"), "g": s.glass}


# ================================================================== ground shaping (height fields, before terrain())
def level_pad(m: Map, top, x, z, rx, rz, y, blend=6.0):
    """Flatten a rectangle of a height field to ground block y and blend it into the slope around it. Returns the new field."""
    dist = np.maximum(np.abs(m.gx - x) - rx, np.abs(m.gz - z) - rz)
    dist = np.where((np.abs(m.gx - x) > rx) & (np.abs(m.gz - z) > rz), np.hypot(np.abs(m.gx - x) - rx, np.abs(m.gz - z) - rz), dist)
    w = 1 - smooth(0, blend, dist + value_noise(m.gx / 5, m.gz / 5, seed=m.seed + 5) * 1.2 * (dist > .5))
    return top * (1 - w) + y * w


def grade_road(m: Map, top, points, width, soft=7, blend=4.0, height=None):
    """Give a road an even slope: smooths the height field along a curve and blends the sides. Use the same points for road().
    height = a fixed level instead (canals, level promenades)."""
    pts = curve([(p[0], 0, p[-1]) for p in points], 1.0)
    ix, iz = (np.clip(np.round(pts[:, k]).astype(int) - o, 0, n - 1) for k, o, n in ((0, m.x0, m.w), (2, m.z0, m.d)))
    line = np.pad(top[iz, ix], soft, mode="edge")
    line = np.convolve(line, np.hanning(2 * soft + 3)[1:-1] / np.hanning(2 * soft + 3).sum(), "valid")
    if height is not None:
        line = np.full(len(pts), float(height))
    best, height = np.full(top.shape, 1e9), np.zeros(top.shape)
    for (x, _, z), y in zip(pts, line):
        dist = np.hypot(m.gx - x, m.gz - z)
        near = dist < best
        best[near], height[near] = dist[near], y
    w = 1 - smooth(width / 2 + .5, width / 2 + .5 + blend, best)
    return top * (1 - w) + height * w


def hanging_rock(m: Map, edge, level, spikes=7, depth=44, seed=0):
    """Underside of a floating island: a shallow bowl with several uneven spikes. Returns the lowest block per column for terrain(under=)."""
    rng = np.random.default_rng(m.seed * 97 + seed)
    reach = float(edge.max())
    core = np.clip(edge / reach, 0, 1)
    low = 3 + 9 * core ** .6 + fbm(m.gx, m.gz, 11, 3, seed=m.seed + seed + 20) * 4 * core ** .4
    for k in range(spikes):
        far = 0 if k == 0 else reach * rng.uniform(.22, .62)
        a = k * 2.4 + rng.uniform(-.4, .4)
        x, z, r = math.cos(a) * far, math.sin(a) * far, reach * rng.uniform(.26, .42) * (1.25 if k == 0 else 1)
        d = np.hypot(m.gx - x, m.gz - z) * (1 + .22 * value_noise(m.gx / 6, m.gz / 6, seed=m.seed + seed + k)) / r
        low = np.maximum(low, 5 + depth * (1 if k == 0 else rng.uniform(.45, .85)) * np.clip(1 - d, 0, 1) ** 1.35 * smooth(0, .12, core))
    steps = low + 1.8 * np.sin(low * .9 + value_noise(m.gx / 8, m.gz / 8, seed=m.seed + seed + 9) * 3)      # broken into ledges
    lip = level + 5 * (1 - smooth(0, 9, edge))                                 # the rim gets thin instead of ending in a wall
    return np.clip(lip - steps, 1, level + 5)


def dress_cliffs(m: Map, below, moss=("moss_block", "mossy_cobblestone"), carve=.34, plants=True, lamps=0, seed=0):
    """Roughen every rock face lower than `below`, and every drop of five blocks or more above it (call it before you build): niches, mossy ledges, hanging plants (dripstone only with plants=False) and `lamps` glowing crystals."""
    solid = m.a > 0
    skin = np.zeros_like(solid)
    for axis, step in ((1, 1), (1, -1), (2, 1), (2, -1)):
        skin |= solid & ~np.roll(solid, step, axis)
    top = m.surface()
    fall = top - np.stack([np.roll(top, s, ax) for ax in (0, 1) for s in (1, -1)]).min(0)
    zone = (np.arange(m.h)[:, None, None] < below) | (fall >= 5)[None] & (np.arange(m.h)[:, None, None] < top[None] - 2)
    y, z, x = np.nonzero(skin & zone)
    n = value_noise(x / 5.5, y / 2.1, z / 5.5, seed=m.seed + seed + 40)
    cut = n < -carve
    m.a[y[cut], z[cut], x[cut]] = 0
    solid = m.a > 0
    shelf = solid.copy()
    shelf[:-1] &= ~solid[1:]
    y, z, x = np.nonzero(shelf & zone & (np.arange(m.h)[:, None, None] < top[None] - 1))
    sel = value_noise(x / 4, y / 3, z / 4, seed=m.seed + seed + 41) > -.1
    names = mix(*[(b, 1) for b in moss], size=3)
    m.paint(y[sel], z[sel] + m.z0, x[sel] + m.x0, names)
    under = solid.copy()
    under[1:] &= ~solid[:-1]
    y, z, x = np.nonzero(under & (np.arange(m.h)[:, None, None] < below) & (np.arange(m.h)[:, None, None] > 6))
    r = rand(x, y, z, seed=m.seed + seed + 42)
    for q in np.nonzero(r < .05)[0].tolist():
        X, Y, Z = x[q] + m.x0, y[q], z[q] + m.z0
        kind = int(r[q] * 6000) % (5 if plants else 2)
        if kind < 2:
            for k in range(1, 2 + kind + int(r[q] * 1e4) % 3):
                size = 1 + kind + int(r[q] * 1e4) % 3
                m.set(X, Y - k, Z, f"pointed_dripstone[vertical_direction=down,thickness={'tip' if k == size else 'frustum' if k == size - 1 else 'middle' if k > 1 else 'base'}]", keep=True)
        elif kind == 2:
            m.set(X, Y - 1, Z, "hanging_roots", keep=True)
        else:
            size = 2 + int(r[q] * 1e5) % 6
            for k in range(1, size + 1):
                if m.get(X, Y - k, Z) == "air":
                    m.set(X, Y - k, Z, ("cave_vines" if k == size else "cave_vines_plant") + f"[berries={'true' if k % 3 == 0 else 'false'}]")
    if plants:
        drape(m, below - 1, 5, .12, seed=seed)
    spots = np.nonzero(r > .985)[0]
    for q in spots[np.argsort(rand(x[spots], z[spots], seed=m.seed))][:lamps].tolist():
        X, Y, Z = x[q] + m.x0, y[q], z[q] + m.z0
        m.blob(X, Y, Z, 1.6, 2.2, 1.6, mix(("amethyst_block", 2), ("sea_lantern", 1), ("calcite", 2), size=1.5), rough=.4, only=None)


def drape(m: Map, y, spread, density, block="vine", length=(2, 8), on=None, where=None, seed=0):
    """Hang vines on free vertical faces around height y (give or take `spread`), only in the columns of `where`."""
    solid = np.array([is_full(p.partition("[")[0]) and i > 0 for i, p in enumerate(m.palette)])[m.a]
    for d, (dx, dz) in DIRS.items():
        face_at = np.roll(solid, (-dz, -dx), (1, 2)) & (m.a == 0)
        lo, hi = max(1, y - spread), min(m.h - 1, y + spread + 1)
        ys, zs, xs = np.nonzero(face_at[lo:hi])
        ys = ys + lo
        if where is not None:
            sel = where[zs, xs]
            ys, zs, xs = ys[sel], zs[sel], xs[sel]
        hit = rand(xs, ys, zs, seed=m.seed + seed + TURN[d]) < density / max(1, spread)
        for yy, zz, xx in zip(ys[hit].tolist(), zs[hit].tolist(), xs[hit].tolist()):
            X, Z = xx + m.x0, zz + m.z0
            if on and m.name(X + dx, yy, Z + dz) not in on or not m.inside(X + dx, yy, Z + dz):
                continue
            for k in range(length[0] + int(rand(xx, zz, seed=seed + 7) * (length[1] - length[0]))):
                if yy - k < 1 or m.get(X, yy - k, Z) != "air":
                    break
                m.set(X, yy - k, Z, f"{block}[{d}=true]")


def dress_slopes(m: Map, where, steep=None, foot=None, seed=0):
    """Natural transitions on open ground: rock and coarse soil where the slope is steep, gravel and moss at its foot."""
    steep = steep or mix(("stone", 3), ("andesite", 2), ("coarse_dirt", 2), ("mossy_cobblestone", 1), size=3)
    foot = foot or mix(("coarse_dirt", 2), ("moss_block", 2), ("podzol", 1), ("grass_block", 5), size=3)
    top = m.surface()
    near = np.stack([np.roll(top, s, ax) for ax in (0, 1) for s in (1, -1)])
    drop, rise = top - near.min(0), near.max(0) - top
    noise = value_noise(m.gx / 3.5, m.gz / 3.5, seed=m.seed + seed)
    for mask, block in (((rise >= 1) & (noise > .15), foot), ((drop >= 2) | (drop >= 1) & (noise > .42), steep)):
        z, x = np.nonzero(mask & where & (top > 0) & (drop < 30))
        soil = np.array([m.palette[m.a[top[b, a] - 1, b, a]].partition("[")[0] in ("grass_block", "dirt", "snow_block", "sand") for b, a in zip(z, x)], bool)
        if len(z):
            m.paint(top[z, x][soil] - 1, z[soil] + m.z0, x[soil] + m.x0, block)
    raw = np.isin(m.a, [i for i, p in enumerate(m.palette) if p in ("dirt", "sandstone")])                    # bare soil in the face of a step
    ys = np.arange(m.h)[:, None, None]
    y, z, x = np.nonzero(raw & (where & (drop >= 2) & (drop < 30))[None] & (ys < top[None] - 1) & (ys >= near.min(0)[None]))
    if len(z):
        m.paint(y, z + m.z0, x + m.x0, steep)


def road(m: Map, points, width, centre, edge, curb=None, slab=None, stairs=None, seed=0, on=None):
    """Worn road: firm centre, loose ragged edge, optional curb stones. On slopes `slab` adds half steps and
    `stairs` (a family such as "stone_brick") real ones. Returns distance to its middle."""
    kinds = on or ("grass_block", "dirt", "sand", "sandstone", "snow_block", "podzol", "coarse_dirt", "moss_block", "stone", "andesite", "gravel", "dirt_path", "mossy_cobblestone", "red_sand", "packed_ice", "mud", "rooted_dirt")
    field = m.path(points, width + 1.4, edge, None, seed=seed, on=kinds)
    all_on = kinds + tuple({n.partition("[")[0] for b in (edge, centre) for n in ([b] if isinstance(b, str) else b(np.array([0]), np.array([0]), np.array([0]))[1])})
    m.path(points, width - 1, centre, None, seed=seed + 1, on=all_on)
    top = m.surface()
    if curb:
        z, x = np.nonzero((field > width / 2 + .35) & (field < width / 2 + 1.2) & (rand(m.gx, m.gz, seed=m.seed + seed) < .16))
        for a, b in zip(x.tolist(), z.tolist()):
            if top[b, a] > 0 and m.a[top[b, a], b, a] == 0:
                m.a[top[b, a], b, a] = m.id(pick(curb, a, 0, b))
    if stairs:
        on_road = (field < width / 2 + .3) & (top > 0)
        best = {}
        for d, (dx, dz) in DIRS.items():
            up = on_road & np.roll(on_road, (-dz, -dx), (0, 1)) & (np.roll(top, (-dz, -dx), (0, 1)) - top == 1)
            for b, a in zip(*np.nonzero(up)):
                best.setdefault((b, a), []).append(d)
        flow = np.gradient(np.where(top > 0, top, np.nan))
        line = curve([(p[0], 0, p[-1]) for p in points], .5)
        course = np.gradient(line, axis=0)
        for (b, a), ways in best.items():
            tx, _, tz = course[np.argmin((line[:, 0] - a - m.x0) ** 2 + (line[:, 2] - b - m.z0) ** 2)]
            ways = [w for w in ways if abs(DIRS[w][0] * tx + DIRS[w][1] * tz) > .55 * math.hypot(tx, tz)]   # not sideways into the bank
            if not ways:
                continue
            if m.a[top[b, a], b, a] and not mb._PLANTS.search(m.palette[m.a[top[b, a], b, a]].partition("[")[0]):
                continue
            slope = {"east": flow[1][b, a], "west": -flow[1][b, a], "south": flow[0][b, a], "north": -flow[0][b, a]}
            m.a[top[b, a], b, a] = m.id(f"{stairs}_stairs[facing={max(ways, key=lambda w: np.nan_to_num(slope[w]))}]")
    elif slab:
        on_road = (field < width / 2 + .3) & (top > 0)
        higher = np.zeros_like(on_road)
        for ax in (0, 1):
            for s in (1, -1):
                higher |= on_road & np.roll(on_road, s, ax) & (np.roll(top, s, ax) - top == 1)
        for b, a in zip(*np.nonzero(higher)):
            if m.a[top[b, a], b, a] == 0 or m.palette[m.a[top[b, a], b, a]].startswith(("short_", "snow[")):
                m.a[top[b, a], b, a] = m.id(pick(slab, a, 0, b))
    return field


def beside(points, gap=9, offset=3.5, start=4.0, both=False):
    """Places along a road, alternating sides: [(x, z, look towards the road), ...]. For lamps, benches, hedges, signs."""
    line = curve([(p[0], 0, p[-1]) for p in points], .5)
    step = np.gradient(line, axis=0)
    run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line[:, [0, 2]], axis=0).T))])
    out, k = [], 0
    while start + k * gap < run[-1] - 1:
        i = int(np.searchsorted(run, start + k * gap))
        tx, tz = step[i][0], step[i][2]
        n = math.hypot(tx, tz) or 1
        for side in ((1, -1) if both else ((1,) if k % 2 else (-1,))):
            nx, nz = -tz / n * side, tx / n * side
            look = max(DIRS, key=lambda d: -(DIRS[d][0] * nx + DIRS[d][1] * nz))
            out.append((round(line[i][0] + nx * offset), round(line[i][2] + nz * offset), look))
        k += 1
    return out


def retaining_wall(m: Map, points, height_from, wall="stone_bricks", cap="stone_brick_slab", post=None, gap=6):
    """Wall along a line that holds a terrace: from the lower ground up to height_from, with buttresses every `gap` blocks."""
    line, seen = curve([(p[0], 0, p[-1]) for p in points], .5), set()
    for x, _, z in line:
        c = (round(x), round(z))
        if c in seen or not m.inside(c[0], 0, c[1]):
            continue
        seen.add(c)
        low = min([g for dx, dz in DIRS.values() if (g := m.ground(c[0] + dx, c[1] + dz)) > 0] or [0])
        if low < 1:
            continue
        for y in range(low - 2, height_from + 1):
            m.set(c[0], y, c[1], wall)
        m.set(c[0], height_from + 1, c[1], post if post and len(seen) % gap == 0 else cap)


def hold_edges(m: Map, fixed, wall="stone_bricks", cap=None, rail="stone_brick_wall", drop=3) -> int:
    """Finish the border of every level place: a wall where the ground beside it is lower, a cap stone on top, and a railing
    where a player would fall `drop` blocks or more. fixed = mask [z, x] of columns with a planned level (Site.built). Run it after
    terrain and cliffs and before paving; returns the number of railing blocks."""
    top = m.surface()
    wet = m.a == m.id("water")                                               # a quay needs no railing: the water counts as ground
    top = np.where(wet.any(0), np.maximum(top, m.h - np.argmax(wet[::-1], 0)), top)
    around = np.stack([np.where(np.roll(top, s, ax) > 0, np.roll(top, s, ax), 1) for ax in (0, 1) for s in (1, -1)])
    fall = top - around.min(0)
    count = 0
    for z, x in np.argwhere(fixed & (top > 0) & (fall >= 2)).tolist():
        y, low = int(top[z, x]), int(max(around[:, z, x].min(), top[z, x] - 26))
        X, Z = x + m.x0, z + m.z0
        for h in range(low - 1, y):
            if m.get(X, h, Z) != "air" or h > low:
                m.set(X, h, Z, wall)
        if cap:
            m.set(X, y - 1, Z, cap)
        if cap and y - low >= 7:                                               # a string course breaks tall walls
            m.set(X, low + 2, Z, cap)
        if rail and fall[z, x] >= drop:
            m.set(X, y, Z, rail)
            count += 1
    return count


def steps(m: Map, x, y, z, look, width=3, block="stone_brick", fill="stone_bricks", rail=None, most=24):
    """Stairs down from floor height y at x, z towards `look` until they meet the ground. rail = wall or fence on both sides."""
    half = width // 2
    s = Side(m, x, y, z, look)
    for k in range(most):
        grounds = [m.ground(*(s.at(u, 0, k)[0], s.at(u, 0, k)[2]), y + 1) for u in range(-half, half + 1)]
        if min(grounds) >= y - k + 1 or max(grounds) < 1:
            break
        for u in range(-half - bool(rail), half + 1 + bool(rail)):
            g = m.ground(s.at(u, 0, k)[0], s.at(u, 0, k)[2], y - k)
            side = abs(u) > half
            s(u, -k, k, fill if side else f"{block}_stairs[facing=!]")
            for h in range(max(1, g) - 1, y - k):
                s(u, h - y, k, fill)
            if side:
                s(u, 1 - k, k, rail)
            for h in range(1 + side, 4):
                s(u, h - k, k, "air")
    return k


# ================================================================== roofs
PROFILES = {"straight": (2,), "steep": (2, 4, 2, 4, 2, 4), "bell": (1, 1, 2, 2, 4, 2, 4, 4), "gambrel": (2, 4, 4, 4, 2, 1, 1, 1), "low": (1,), "pagoda": (1, 1, 1, 2, 2, 2, 4, 2)}


def _heights(profile, n):
    rise = PROFILES[profile] if isinstance(profile, str) else profile
    out = [0]
    for k in range(n):
        out.append(out[-1] + rise[min(k, len(rise) - 1)])
    return np.array(out)


class Roof:
    """Roof as a height field, so that wings, dormers and porches join by themselves:
        r = Roof(m, 20); r.gable(-6, -4, 6, 4, "x", "bell"); r.gable(-2, 0, 2, 6, "z", lift=2); r.build("dark_oak", "spruce")
    Corner coordinates are the eaves. y is the block height of the lowest roof row."""

    def __init__(self, m: Map, y):
        self.m, self.y = m, y
        self.t = np.full((m.d, m.w), -1)
        self.verge = np.zeros((m.d, m.w), bool)

    def _add(self, mask, h, verge=None):
        h = np.where(mask, h, -1)
        win = h > self.t
        self.verge = np.where(win, False if verge is None else verge, self.verge)
        self.t = np.maximum(self.t, h)
        return self

    def gable(self, x1, z1, x2, z2, axis="x", profile="straight", lift=0):
        """Ridge along `axis`. lift raises the eaves by whole blocks (dormers)."""
        m = self.m
        mask = (m.gx >= x1) & (m.gx <= x2) & (m.gz >= z1) & (m.gz <= z2)
        o = np.minimum(m.gz - z1, z2 - m.gz) if axis == "x" else np.minimum(m.gx - x1, x2 - m.gx)
        table = _heights(profile, max(m.w, m.d))
        ends = (m.gx == x1) | (m.gx == x2) if axis == "x" else (m.gz == z1) | (m.gz == z2)
        return self._add(mask, 2 * self.y + 2 + 2 * lift + table[np.clip(o, 0, None)], ends)

    def hip(self, x1, z1, x2, z2, profile="straight", lift=0):
        m = self.m
        o = np.minimum(np.minimum(m.gx - x1, x2 - m.gx), np.minimum(m.gz - z1, z2 - m.gz))
        return self._add(o >= 0, 2 * self.y + 2 + 2 * lift + _heights(profile, max(m.w, m.d))[np.clip(o, 0, None)])

    def cone(self, x, z, r, profile="steep", lift=0):
        m = self.m
        o = np.floor(r + .4 - np.hypot(m.gx - x, m.gz - z)).astype(int)
        return self._add(o >= 0, 2 * self.y + 2 + 2 * lift + _heights(profile, max(m.w, m.d))[np.clip(o, 0, None)])

    def top(self, x, z):
        """Height of the first free block above the roof."""
        return int(self.t[round(z) - self.m.z0, round(x) - self.m.x0] + 1) // 2

    def build(self, main="spruce", trim=None, lining=None, inside=None, curl=False, snow=False):
        """main = family or mix of families, trim = family of the edge. lining goes under the roof where inside(x, z) is true."""
        m, t, trim = self.m, self.t, trim or pick(main, 0, 0, 0)
        big = np.pad(t, 1, constant_values=-1)
        for z, x in zip(*np.nonzero(t >= 0)):
            h, X, Z = int(t[z, x]), x + m.x0, z + m.z0
            near = {d: int(big[z + 1 + dz, x + 1 + dx]) for d, (dx, dz) in DIRS.items()}
            known = [v for v in near.values() if v >= 0 and not (self.verge[z, x] and v < h - 4)]
            cell = (h - 1) // 2
            base = min(min([*known, h]) // 2, cell)
            f = trim if self.verge[z, x] else pick(main, X, cell, Z)
            if snow and not self.verge[z, x] and value_noise(X / 3.4, Z / 3.4, seed=m.seed + 8) > -.22:
                f = "smooth_quartz"                                           # reads as lying snow, and keeps the slope of the roof
            stairs, slab, full = fam(f, "stairs"), fam(f, "slab"), fam(f)
            for y in range(base, cell):
                m.set(X, y, Z, full)
            up = max(near, key=lambda d: near[d])
            if h % 2:
                m.set(X, cell, Z, slab)
            elif near[up] > h:
                m.set(X, cell, Z, f"{stairs}[facing={up}]")
            else:
                diagonal = {(dx, dz): int(big[z + 1 + dz, x + 1 + dx]) for dx in (-1, 1) for dz in (-1, 1)}
                (dx, dz), high = max(diagonal.items(), key=lambda i: i[1])
                if high > h and len(known) >= 2:
                    m.set(X, cell, Z, f"{stairs}[facing={'south' if dz > 0 else 'north'}]")
                elif min(known or [0]) < h - 1:
                    m.set(X, cell, Z, fam(trim, "slab"))
                else:
                    m.set(X, cell, Z, full)
            if self.verge[z, x]:                                             # barge board under the edge
                low = [d for d, v in near.items() if 0 <= v < h]
                if low and near[OPP[low[0]]] != near[low[0]]:
                    m.set(X, base - 1, Z, f"{fam(trim, 'stairs')}[facing={OPP[low[0]]},half=top]", keep=True)
            if lining and (inside is None or inside(X, Z)):
                m.set(X, base - 1, Z, lining, keep=True)
        if curl:
            zs, xs = np.nonzero(t >= 0)
            for cx, sx in ((xs.min(), -1), (xs.max(), 1)):
                for cz, sz in ((zs.min(), -1), (zs.max(), 1)):
                    X, Z, cell = cx + m.x0, cz + m.z0, (int(t[cz, cx]) - 1) // 2
                    slab = fam(pick(main, X, cell, Z), "slab")
                    m.set(X, cell, Z, slab + "[type=double]")
                    m.set(X + sx, cell, Z + sz, slab + "[type=top]")
                    m.set(X + sx, cell + 1, Z + sz, slab)
                    m.set(X + 2 * sx, cell + 1, Z + 2 * sz, slab)
        return self


# ================================================================== furniture and rooms
def _books(seed):
    return "chiseled_bookshelf[facing=@," + ",".join(f"slot_{i}_occupied={'true' if rand(seed, i) < .7 else 'false'}" for i in range(6)) + "]"


# name: (width along the wall, depth, tall, [(u, h, o, state[, data]), ...])
PIECES = {
    "bed": (2, 2, False, [(0, 0, 0, "{c}_bed[part=head,facing=!]"), (0, 0, 1, "{c}_bed[part=foot,facing=!]"), (1, 0, 0, "barrel[facing=up]"), (1, 1, 0, "candle[candles=2,lit=true]")]),
    "double_bed": (4, 2, False, [(0, 0, 0, "{w}_slab[type=top]"), (0, 1, 0, "{l}"), (1, 0, 0, "{c}_bed[part=head,facing=!]"), (1, 0, 1, "{c}_bed[part=foot,facing=!]"), (2, 0, 0, "{c}_bed[part=head,facing=!]"), (2, 0, 1, "{c}_bed[part=foot,facing=!]"), (3, 0, 0, "{w}_slab[type=top]"), (3, 1, 0, "{p}")]),
    "dresser": (2, 1, False, [(0, 0, 0, "barrel[facing=@]"), (1, 0, 0, "barrel[facing=@]"), (0, 1, 0, "decorated_pot[facing=@]"), (1, 1, 0, "{c}_candle[candles=3,lit=true]")]),
    "wardrobe": (2, 1, True, [(0, 0, 0, "{b}"), (1, 0, 0, "{b}"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("leather_boots", "leather_chestplate", "leather_helmet")), (1, 1, 0, "{w}_shelf[facing=@]", shelf_data("white_wool", "string", "leather_leggings")), (0, 2, 0, "{w}_slab"), (1, 2, 0, "{w}_slab")]),
    "chest": (1, 1, False, [(0, 0, 0, "chest[facing=@]")]),
    "bookcase": (2, 1, True, [(0, 0, 0, "bookshelf"), (1, 0, 0, _books(1)), (0, 1, 0, _books(2)), (1, 1, 0, "bookshelf"), (0, 2, 0, "bookshelf"), (1, 2, 0, "{w}_slab")]),
    "low_books": (2, 1, False, [(0, 0, 0, _books(3)), (1, 0, 0, _books(4)), (0, 1, 0, "{p}"), (1, 1, 0, "{l}")]),
    "desk": (3, 2, False, [(0, 0, 0, "{w}_stairs[half=top,facing=>]"), (1, 0, 0, "{w}_slab[type=top]"), (2, 0, 0, "{w}_stairs[half=top,facing=<]"), (0, 1, 0, "candle[candles=2,lit=true]"), (2, 1, 0, "{q}"), (1, 0, 1, "{w}_stairs[facing=@]")]),
    "kitchen": (4, 1, False, [(0, 0, 0, "smoker[facing=@,lit=true]"), (1, 0, 0, "{b}"), (2, 0, 0, "water_cauldron[level=3]"), (3, 0, 0, "barrel[facing=@]"), (1, 1, 0, "cake"), (3, 1, 0, "{p}")]),
    "pantry": (2, 1, True, [(0, 0, 0, "barrel[facing=up]"), (1, 0, 0, "barrel[facing=@]"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("bread", "apple", "honey_bottle")), (1, 1, 0, "{w}_shelf[facing=@]", shelf_data("carrot", "potato", "egg")), (0, 2, 0, "decorated_pot[facing=@]"), (1, 2, 0, "{q}")]),
    "hearth": (3, 1, True, [(0, 0, 0, "{K}"), (2, 0, 0, "{K}"), (0, 1, 0, "{K}"), (2, 1, 0, "{K}"), (1, 0, 0, "campfire[facing=@]"), (1, 1, 0, "{k}_stairs[half=top,facing=!]"), (0, 2, 0, "{k}_slab"), (1, 2, 0, "{K}"), (2, 2, 0, "{k}_slab"), (1, 3, 0, "{K}")]),
    "sofa": (3, 1, False, [(0, 0, 0, "{w}_stairs[facing=!]"), (1, 0, 0, "{w}_stairs[facing=!]"), (2, 0, 0, "{w}_stairs[facing=!]")]),
    "plant": (1, 1, False, [(0, 0, 0, "composter[level=8]"), (0, 1, 0, "flowering_azalea")]),
    "pot": (1, 1, False, [(0, 0, 0, "decorated_pot[facing=@]")]),
    "loom": (2, 1, False, [(0, 0, 0, "loom[facing=@]"), (1, 0, 0, "{c}_wool"), (1, 1, 0, "white_carpet")]),
    "maps": (3, 1, False, [(0, 0, 0, "cartography_table"), (1, 0, 0, "{w}_slab[type=top]"), (2, 0, 0, "lectern[facing=@]"), (1, 1, 0, "candle[candles=3,lit=true]")]),
    "anvil": (1, 1, False, [(0, 0, 0, "anvil[facing=>]")]),
    "forge": (4, 1, True, [(0, 0, 0, "blast_furnace[facing=@,lit=true]"), (1, 0, 0, "{K}"), (2, 0, 0, "lava_cauldron"), (3, 0, 0, "{K}"), (0, 1, 0, "{K}"), (1, 1, 0, "{k}_wall"), (3, 1, 0, "{k}_wall"), (0, 2, 0, "{k}_stairs[facing=>]"), (1, 2, 0, "{K}"), (2, 2, 0, "{K}"), (3, 2, 0, "{k}_stairs[facing=<]")]),
    "smith": (3, 1, False, [(0, 0, 0, "smithing_table"), (1, 0, 0, "grindstone[face=floor,facing=@]"), (2, 0, 0, "water_cauldron[level=3]")]),
    "weapons": (2, 1, True, [(0, 0, 0, "barrel[facing=@]"), (1, 0, 0, "chest[facing=@]"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("iron_sword", "iron_pickaxe", "iron_axe")), (0, 2, 0, "{w}_shelf[facing=@]", shelf_data("iron_ingot", "shield", "copper_ingot"))]),
    "kegs": (3, 1, True, [(0, 0, 0, "barrel[facing=@]"), (1, 0, 0, "barrel[facing=@]"), (2, 0, 0, "barrel[facing=@]"), (0, 1, 0, "barrel[facing=@]"), (1, 1, 0, "barrel[facing=@]"), (2, 1, 0, "decorated_pot[facing=@]"), (0, 2, 0, "{l}")]),
    "goods": (3, 1, True, [(0, 0, 0, "barrel[facing=up]"), (1, 0, 0, "chest[facing=@]"), (2, 0, 0, "barrel[facing=@]"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("honeycomb", "paper", "candle")), (2, 1, 0, "{w}_shelf[facing=@]", shelf_data("glass_bottle", "clock", "compass")), (0, 2, 0, "{q}"), (2, 2, 0, "{l}")]),
    "potions": (3, 1, True, [(0, 0, 0, "{b}"), (1, 0, 0, "water_cauldron[level=3]"), (2, 0, 0, "{b}"), (0, 1, 0, "brewing_stand[has_bottle_0=true,has_bottle_1=true]"), (2, 1, 0, "{w}_shelf[facing=@]", shelf_data("potion", "glass_bottle", "potion")), (2, 2, 0, "potted_red_mushroom")]),
    "hay": (2, 2, True, [(0, 0, 0, "hay_block"), (1, 0, 0, "hay_block[axis=x]"), (0, 1, 0, "hay_block[axis=z]"), (0, 0, 1, "hay_block"), (1, 0, 1, "hay_block[axis=z]"), (1, 1, 0, "hay_block")]),
    "crates": (2, 1, False, [(0, 0, 0, "barrel[facing=up]"), (1, 0, 0, "composter[level=7]"), (0, 1, 0, "barrel[facing=@]")]),
    "tools": (2, 1, True, [(0, 0, 0, "crafting_table"), (1, 0, 0, "barrel[facing=@]"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("iron_axe", "shears", "iron_hoe")), (1, 1, 0, "{l}")]),
    "music": (2, 1, False, [(0, 0, 0, "jukebox"), (1, 0, 0, "note_block"), (1, 1, 0, "candle[candles=2,lit=true]")]),
    "planter": (3, 1, False, [(0, 0, 0, "moss_block"), (1, 0, 0, "moss_block"), (2, 0, 0, "moss_block"), (0, 1, 0, "pink_tulip"), (1, 1, 0, "azure_bluet"), (2, 1, 0, "allium")]),
    "armor": (1, 1, True, [(0, 0, 0, "polished_andesite"), (0, 1, 0, "{w}_shelf[facing=@]", shelf_data("chainmail_chestplate", "iron_helmet", "chainmail_boots"))]),
    "globe": (1, 1, False, [(0, 0, 0, "{w}_fence"), (0, 1, 0, "heavy_core")]),
    "lectern": (1, 1, False, [(0, 0, 0, "lectern[facing=@]")]),
    "banner": (1, 1, True, [(0, 2, 0, "{c}_wall_banner[facing=@]")]),
}
# room: (must have, fill up with, centre)
ROOMS = {
    "living": (("hearth", "sofa"), ("bookcase", "low_books", "plant", "dresser", "pot"), "rug"),
    "bedroom": (("double_bed", "wardrobe"), ("dresser", "chest", "low_books", "plant"), "rug"),
    "bunks": (("bed", "bed", "bed"), ("chest", "dresser", "globe", "pot"), "rug"),
    "kitchen": (("kitchen", "pantry"), ("crates", "pot", "kegs"), "dining"),
    "dining": (("hearth",), ("dresser", "plant", "low_books", "pot"), "dining"),
    "tavern": (("kegs", "hearth", "kegs"), ("goods", "pot", "music"), "tables"),
    "library": (("bookcase", "desk", "bookcase"), ("bookcase", "low_books", "globe", "lectern"), "table"),
    "study": (("desk", "bookcase", "maps"), ("low_books", "globe", "plant", "chest"), "rug"),
    "smithy": (("forge", "smith", "anvil", "weapons"), ("tools", "armor", "crates"), "anvil"),
    "shop": (("goods", "goods"), ("pantry", "pot", "chest", "low_books"), "counter"),
    "workshop": (("tools", "loom", "maps"), ("crates", "chest", "goods", "pot"), "table"),
    "alchemist": (("potions", "bookcase", "potions"), ("low_books", "plant", "pot"), "table"),
    "storage": (("crates", "kegs", "goods"), ("crates", "hay", "chest", "pot"), None),
    "stable": (("hay", "hay", "crates"), ("hay", "tools", "chest"), None),
    "florist": (("planter", "planter", "goods"), ("planter", "plant", "tools"), "table"),
    "tea": (("low_books",), ("pot", "plant", "dresser"), "tea"),
    "guard": (("weapons", "bed", "armor"), ("armor", "chest", "maps"), "table"),
    "observatory": (("maps", "bookcase", "desk"), ("bookcase", "low_books", "globe", "lectern"), None),
}


def furnish(m: Map, x1, y, z1, x2, z2, room="living", style="harvest", keep_free=(), seed=0, lights=True):
    """Furnish the free floor x1..x2, z1..z2 (y = first air above the floor) as one of ROOMS.

    Furniture stands along solid walls, never in front of doors or openings, never in `keep_free` cells [(x, z), ...], and
    low pieces go under windows. Lamps hang from the ceiling. Returns the number of pieces placed."""
    s = style_of(style)
    s = replace(s, wood=s.furniture or s.wood)
    rng = np.random.default_rng(abs(m.seed * 31 + seed * 101 + round(x1) * 7 + round(z1) * 13 + y))
    x1, x2, z1, z2 = min(x1, x2), max(x1, x2), min(z1, z2), max(z1, z2)
    must, fill, centre = ROOMS[room]
    blocked = {(round(a), round(b)) for a, b in keep_free}

    def air(x, h, z):
        return m.get(x, y + h, z) == "air"
    walls = []
    for look in ("south", "north", "east", "west"):
        dx, dz = DIRS[look]
        if dx:
            line = [(x1 if dx > 0 else x2, z) for z in range(z1, z2 + 1)]
        else:
            line = [(x, z1 if dz > 0 else z2) for x in range(x1, x2 + 1)]
        if DIRS[OPP[_CW[look]]][0 if dz else 1] < 0:
            line.reverse()                                                    # u runs to the right of the piece
        kinds = []
        for x, z in line:
            back = [m.name(x - dx, y + h, z - dz) for h in (0, 1, 2)]
            open_ = any(b == "air" or b.endswith(("_door", "_gate")) for b in back[:2])
            if open_:
                for k in range(3):
                    blocked.add((x + dx * k, z + dz * k))
            kinds.append(0 if open_ else 1 if any(b.endswith(("pane", "glass", "bars", "trapdoor")) for b in back) else 2)
        walls.append((look, line, kinds))
    placed, used = 0, []

    def attempt(name):
        width, depth, tall, cells = PIECES[name]
        spots = [(rng.random() - (.35 if i == 0 or i + width == len(line) else 0), w, i) for w, (_, line, _) in enumerate(walls) for i in range(len(line) - width + 1)]
        for _, w, i in sorted(spots):
            look, line, kinds = walls[w]
            dx, dz = DIRS[look]
            span = line[i:i + width]
            if min(kinds[i:i + width]) < (2 if tall else 1):
                continue
            floor = [(x + dx * k, z + dz * k) for x, z in span for k in range(depth)]
            front = [(x + dx * depth, z + dz * depth) for x, z in span]
            if any(c in blocked or not (x1 <= c[0] <= x2 and z1 <= c[1] <= z2) for c in floor) or any(f in used for f in front):
                continue
            side = Side(m, span[0][0], y, span[0][1], look, _words(s, rng))
            if any(side.get(u, h, o) != "air" for u, h, o, *_ in cells) or any(m.get(x, y - 1, z) == "air" for x, z in floor):
                continue
            for u, h, o, state, *data in cells:
                side(u, h, o, state, data=data[0] if data else None)
            used.extend(floor)
            blocked.update(floor)
            blocked.update(front)
            return 1
        return 0
    for name in must:
        placed += attempt(name)
    limit = .72 * sum(len(line) for _, line, _ in walls)
    order = [*fill, *(p for p in ("pot", "chest", "low_books", "globe", "dresser", "sofa", "plant") if p not in fill)]
    for name in [*fill, *order, *order]:                                      # at most three of a kind
        if len(used) > limit or not fill:
            break
        placed += attempt(name)
    w = _words(s, rng)
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    long_x = x2 - x1 >= z2 - z1
    fronts = {(round(a), round(b)) for a, b in keep_free}

    def clear(x, z):
        return x1 < x < x2 and z1 < z < z2 and air(x, 0, z) and air(x, 1, z) and (x, z) not in fronts and all((x + a, z + b) not in used for a in (-1, 0, 1) for b in (-1, 0, 1))
    middles = [(cx, cz)]
    if (x2 - x1 if long_x else z2 - z1) >= 10:                                # long rooms get two groups
        q = (x2 - x1 if long_x else z2 - z1) // 4 + 1
        middles = [(cx - q, cz), (cx + q, cz)] if long_x else [(cx, cz - q), (cx, cz + q)]
    for i, (px, pz) in enumerate(middles if centre in ("rug", "tea", "table") else ()):
        for x in range(x1 + 1, x2):
            for z in range(z1 + 1, z2):
                if air(x, 0, z) and is_full(m.name(x, y - 1, z)) and (abs(x - px) <= 2 and abs(z - pz) <= 1 if long_x else abs(x - px) <= 1 and abs(z - pz) <= 2):
                    rim = (abs(x - px) == 2 or abs(z - pz) == 1) if long_x else (abs(x - px) == 1 or abs(z - pz) == 2)
                    m.set(x, y, z, f"{s.color if rim else 'white'}_carpet")
        if (air(px, 0, pz) or "carpet" in m.get(px, y, pz)) and air(px, 1, pz) and (px, pz) not in fronts and x2 - x1 >= 4 and z2 - z1 >= 4 and all((px + a, pz + b) not in used for a, b in DIRS.values()):
            m.set(px, y, pz, f"{s.wood}_slab[type=top]" if centre != "table" else "cartography_table" if room == "study" else fam(s.wood))
            m.set(px, y + 1, pz, "candle[candles=3,lit=true]" if centre == "tea" else w["p" if i % 2 == 0 else "q"] if centre == "rug" else "enchanting_table" if room == "library" and i == 0 else "brewing_stand" if room == "alchemist" and i == 0 else "candle[candles=4,lit=true]")
            placed += 1
    if centre == "dining":
        run = [(cx + k, cz) if long_x else (cx, cz + k) for k in (-1, 0, 1)]
        run = [c for c in run if clear(*c)]
        for i, (x, z) in enumerate(run):
            m.set(x, y, z, f"{s.wood}_slab[type=top]")
            m.set(x, y + 1, z, ("candle[candles=3,lit=true]", "cake", w["p"])[i % 3])
            for sign in (-1, 1):
                a, b = (x, z + sign) if long_x else (x + sign, z)
                if clear(a, b) and (x2 - x1 if not long_x else z2 - z1) >= 4 and i % 2 == 0:
                    m.set(a, y, b, f"{s.wood}_stairs[facing={('south' if sign > 0 else 'north') if long_x else ('east' if sign > 0 else 'west')}]")
        placed += bool(run)
    if centre == "anvil" and clear(cx, cz):
        m.set(cx, y, cz, f"anvil[facing={'north' if long_x else 'east'}]")
        for a, block in ((-1, "water_cauldron[level=3]"), (1, "grindstone[face=floor,facing=south]")):
            px, pz = (cx + 2 * a, cz) if long_x else (cx, cz + 2 * a)
            if clear(px, pz):
                m.set(px, y, pz, block)
        placed += 1
    if centre == "tables":
        for x in range(x1 + 2, x2 - 1, 4):
            for z in range(z1 + 2, z2 - 1, 3):
                if clear(x, z):
                    m.set(x, y, z, f"{s.wood}_fence")
                    m.set(x, y + 1, z, f"{s.color}_carpet" if (x + z) % 2 else "light_weighted_pressure_plate")
                    for a, f in ((-1, "west"), (1, "east")):
                        if clear(x + a, z):
                            m.set(x + a, y, z, f"{s.wood}_stairs[facing={f}]")
                    placed += 1
    if centre == "counter":
        z = cz
        for x in range(cx - 2, cx + 3):
            if clear(x, z) and x < x2 - 1:
                m.set(x, y, z, "barrel[facing=up]" if (x - cx) % 2 else f"{s.wood}_stairs[half=top,facing=north]")
                m.set(x, y + 1, z, {-2: "candle[candles=3,lit=true]", 0: w["p"], 2: "decorated_pot"}.get(x - cx, f"{s.color}_carpet"))
        placed += 1
    if lights:
        xs = [cx] if x2 - x1 < 9 else [x1 + (x2 - x1) // 4, x2 - (x2 - x1) // 4]
        zs = [cz] if z2 - z1 < 9 else [z1 + (z2 - z1) // 4, z2 - (z2 - z1) // 4]
        for x in xs:
            for z in zs:
                hang_lamp(m, x, y, z, s.light)
    return placed


def hang_lamp(m: Map, x, y, z, light="lantern", low=3, most=14):
    """Lantern on a chain below the next ceiling above x, y, z; its bottom stays `low` blocks above the floor."""
    top = next((k for k in range(2, most) if m.get(x, y + k, z) != "air"), None)
    if top is None or m.name(x, y + top, z).endswith(("lantern", "chain", "carpet")):
        return False
    at = min(low, top - 1)
    for k in range(at + 1, top):
        m.set(x, y + k, z, "iron_chain")
    m.set(x, y + at, z, f"{light}[hanging=true]")
    return True


# ================================================================== houses
F = 6                                      # floor height inside a house module; below it is foundation


def window(s: Side, kind, h=2, tall=2):
    """Window in a wall frame (o = 0 is the wall, o = 1 the post line). kinds: shutter, wide, arch, bay, box, slit, lattice, round."""
    st = s.words
    if kind == "slit":
        s.fill(0, h, 0, 0, h + 1, 0, st["g"])
        s(0, h - 1, 1, "{t}_slab[type=top]")
    elif kind in ("shutter", "box"):
        s.fill(0, h, 0, 0, h + tall - 1, 0, st["g"])
        for u, f in ((-1, "<"), (1, ">")):
            for k in range(tall):
                s(u, h + k, 1, f"{{w}}_trapdoor[open=true,facing=@,half={'top' if k else 'bottom'}]")
        s(0, h + tall, 1, "{t}_slab[type=top]")
        if kind == "box":
            for u in (-1, 0, 1):
                s(u, h - 1, 1, "{w}_trapdoor[half=top,facing=@]")
            s(0, h, 1, "{p}")
        else:
            s(0, h - 1, 1, "{w}_slab[type=top]")
    elif kind == "wide":
        s.fill(-1, h, 0, 1, h + tall - 1, 0, st["g"])
        for u in (-1, 0, 1):
            s(u, h + tall, 1, "{t}_stairs[half=top,facing=!]")
            s(u, h - 1, 1, "{w}_slab[type=top]")
    elif kind == "arch":
        s.fill(0, h - 1, 0, 0, h + tall - 1, 0, st["g"])
        for u, f in ((-1, "<"), (1, ">")):
            s(u, h + tall - 1, 1, "{t}_stairs[half=top,facing=%s]" % f)
            s(u, h - 1, 1, "{t}_slab[type=top]")
        s(0, h + tall, 1, "{t}_slab[type=top]")
    elif kind == "lattice":
        for u in (-1, 0, 1):
            s.fill(u, h - 1, 0, u, h + tall - 1, 0, st["g"])
            s(u, h + tall, 1, "{t}_slab[type=top]")
        s(0, h - 2, 1, "{w}_slab[type=top]") if h > 2 else None
    elif kind == "round":
        s.fill(-1, h, 0, 1, h + 2, 0, st["g"])
        for u, k, state in ((-1, h, "{t}_stairs[facing=<]"), (1, h, "{t}_stairs[facing=>]"), (-1, h + 2, "{t}_stairs[half=top,facing=<]"), (1, h + 2, "{t}_stairs[half=top,facing=>]")):
            s(u, k, 0, state)
    elif kind == "bay":
        for u in (-1, 0, 1):
            s.fill(u, h - 1, 0, u, h + tall - 1, 0, "air")
            s(u, h - 2, 0, "{b}")
            s(u, h - 1, 0, "{c}_carpet")
            s(u, h - 2, 1, "{b}")
            s(u, h - 1, 1, "{b}")      # a full block: half a one leaves a slit to the outside
            s.fill(u, h, 1, u, h + tall - 1, 1, st["g"])
            s(u, h + tall, 1, "{b}")
            s(u, h - 2, 2, "{t}_stairs[half=top,facing=!]")
            s(u, h + tall, 2, "{t}_stairs[facing=!]")
            s(u, h - 1, 2, "{w}_trapdoor[half=bottom,facing=@]")
        s(0, h - 1, 2, "{p}")


def doorway(s: Side, kind="door", canopy=True, sign=None):
    """Entrance at o = 0. kinds: door, arch (open, one wide), wide (open, three wide), gate (double height, three wide)."""
    if kind == "door":
        s(0, 1, 0, "{w}_door[half=lower,facing=!]")
        s(0, 2, 0, "{w}_door[half=upper,facing=!]")
        s(0, 3, 0, "{b}")
    else:
        half, high = {"arch": (0, 3), "wide": (1, 3), "gate": (1, 4)}[kind]
        s.fill(-half, 1, 0, half, high, 1, "air")
        if half:
            for u, f in ((-1, "<"), (1, ">")):
                s(u, high, 0, "{t}_stairs[half=top,facing=%s]" % f)
    if kind == "door":
        for u in (-1, 1):
            s(u, 3, 1, "{l}[hanging=true]")
            s(u, 4, 1, "{t}_slab[type=top]")
    if canopy:
        for u in range(-2, 3):
            s(u, 5, 1, "{b}")
            s(u, 5, 2, "{t}_stairs[facing=!]")
            s(u, 4, 3, "{t}_slab[type=top]")
        for u in (-2, 2):
            s(u, 4, 2, "{t}_stairs[half=top,facing=!]")
    if sign:
        s(0, 4, 3, "{w}_slab[type=top]")
        s(0, 3, 3, "{w}_hanging_sign[rotation=@,attached=false]", data=sign_text(*(sign if isinstance(sign, (tuple, list)) else (sign,))))


def _bay_extra(s: Side, kind):
    """Small life in front of a windowless ground-floor bay."""
    if kind == "wood":
        for h, us in ((1, (-1, 0, 1)), (2, (-1, 0))):
            for u in us:
                s(u, h, 1, "{f}[axis=@]")
    elif kind == "planter":
        for u in (-1, 0, 1):
            s(u, 0, 1, "rooted_dirt")
            s(u, 1, 1, ("azalea", "flowering_azalea", "fern")[u + 1])
    elif kind == "barrels":
        s(-1, 1, 1, "barrel[facing=up]")
        s(0, 1, 1, "barrel[facing=@]")
        s(-1, 2, 1, "{p}")
        s(1, 1, 1, "composter[level=5]")
    elif kind == "bench":
        for u in (-1, 0, 1):
            s(u, 1, 1, "{w}_stairs[facing=!]")
    elif kind == "ivy":
        for u in (-1, 0, 1):
            for h in range(1, 5):
                if rand(u + s.x, h, s.z) < .75:
                    s(u, h, 1, "vine[!=true]")


def house(bays_x=3, bays_z=2, floors=1, style="harvest", roof="gable", ridge=None, profile="straight", jetty=False, windows=("shutter", "box"), door="door", canopy=True, chimney=True, dormers=0, balcony=False,
          rooms=("living",), wing=0, extras=("wood", "planter", "barrels", "bench", "ivy"), sign=None, height=4, over=1, stilts=False, parapet="wall", seed=0) -> Map:
    """A finished, furnished house as a module that faces south; put it on the map with place().

    One bay is four blocks: 3 x 2 bays give 13 x 9 outside and 9 x 5 inside. rooms = one entry per floor, or a pair for a
    floor split by a wall (needs four bays). roof: gable, hip, cross, pagoda, flat (parapet: wall, battlement, glass). wing = extra depth in blocks of a gabled porch
    over the door. windows are used in turn, see window(). The posts stand one block in front of the walls. stilts=True leaves out the foundation (huts over water). An empty room
    name ("") leaves the floor free for your own interior."""
    s = style_of(style)
    a, b, H = 2 * bays_x, 2 * bays_z, height + 1
    ridge = ridge or ("x" if a >= b else "z")
    c = Map(2 * a + 17, F + floors * H + 2 * max(a, b) + 14, 2 * b + 17 + 2 * wing, seed=seed + 1, module=True)
    rng = np.random.default_rng(seed + 5)
    words = _words(s, rng)
    beam = {d: face(f"{s.frame}[axis=>]", d) for d in DIRS}
    T = F + floors * H
    if stilts:
        for px in {-a, 0, a}:
            for pz in {-b, 0, b}:
                c.box(px, 0, pz, px, F - 1, pz, f"{s.frame}[axis=y]")
    else:
        c.box(-a, 0, -b, a, F - 1, b, s.base)
    door_bay = -a + 2 + 4 * (bays_x // 2)
    def flight(f):
        """Direction along x, row and free side of the stairs that leave floor f."""
        return (1, -b + 2, 1) if f % 2 == 0 else (-1, -b + 2, 1) if a >= 8 else (-1, b - 2, -1)

    for f in range(floors):
        y0, j = F + f * H, 1 if jetty and f else 0
        ax, bz = a + j, b + j
        c.box(-ax, y0, -bz, ax, y0, bz, s.base if f == 0 and not stilts else s.floor)
        c.box(-ax + 2, y0, -bz + 2, ax - 2, y0, bz - 2, s.floor)
        c.box(-ax + 2, y0 + 1, -bz + 2, ax - 2, y0 + H - 1, bz - 2, "air")
        for look in DIRS:                                                     # walls, posts and beams, one side at a time
            along, out = (a, bz) if look in ("north", "south") else (b, ax)
            reach = along + j
            side = Side(c, *((0, y0, out if look == "south" else -out) if look in ("north", "south") else (out if look == "east" else -out, y0, 0)), look, words)
            fill = (s.upper or s.wall) if f else s.wall
            for u in range(-reach + 1, reach):
                for h in range(1, H):
                    side(u, h, -1, fill)
                side(u, H, 0, beam[look])
                if f and j:
                    side(u, 0, 0, beam[look])
            for u in sorted({-reach, reach, *range(-along + 4, along, 4)}):
                for h in range(1, H):
                    side(u, h, 0, f"{s.frame}[axis=y]")
                side(u, H, 0, beam[look])
                if f and j and abs(u) < reach + 1:
                    side(max(-along, min(along, u)), -1, 0, "{t}_stairs[half=top,facing=!]")
        for look in DIRS:
            along, out = (a, bz) if look in ("north", "south") else (b, ax)
            bays = range(-along + 2, along, 4)
            for i, u in enumerate(bays):
                if look == "south":
                    x, z = u, out - 1
                elif look == "north":
                    x, z = -u, -out + 1
                elif look == "east":
                    x, z = out - 1, -u
                else:
                    x, z = -out + 1, u
                bay = Side(c, x, y0, z, look, _words(s, rng))
                if look == "south" and u == door_bay and f == 0:
                    doorway(bay, door, canopy and not wing, sign)
                    c.marks["door"] = (x, y0 + 1, z + 3)
                elif look == "south" and u == door_bay and f == 1 and balcony:
                    doorway(bay, "door", False)
                    for q in range(-2, 3):
                        for o in (1, 2, 3):
                            bay(q, 0, o, fam(s.wood))
                            if o == 3 or abs(q) == 2:
                                bay(q, 1, o, "{w}_fence")
                            bay(q, -1, o, "{t}_stairs[half=top,facing=!]") if abs(q) == 2 and o < 3 else None
                    bay(-2, 2, 3, "{l}")
                    bay(1, 1, 2, "{p}")
                elif f == 0 and extras and look != "south" and i == (1 if len(bays) > 2 else 0) and rng.random() < .75:
                    _bay_extra(bay, extras[int(rng.integers(0, len(extras)))])
                else:
                    window(bay, windows[(i + f + TURN[look]) % len(windows)])
    ax, bz = a + (jetty and floors > 1), b + (jetty and floors > 1)
    r = Roof(c, T)
    e = 1 + (over - 1)
    if roof == "flat":
        r._add((np.abs(c.gx) <= ax) & (np.abs(c.gz) <= bz), np.full(c.gx.shape, 2 * T + 2))
        dormers = 0
    elif roof in ("hip", "pagoda"):
        r.hip(-ax - e, -bz - e, ax + e, bz + e, profile if roof == "hip" or profile != "straight" else "pagoda")
    else:
        box = (-ax - e, -bz - e, ax + e, bz + e)
        r.gable(*box, ridge, profile)
        if roof == "cross":
            r.gable(*((door_bay - 3, 0, door_bay + 3, bz + e) if ridge == "x" else (0, -3, ax + e, 3)), "z" if ridge == "x" else "x", profile)
    spots = [] if not dormers or ridge != "x" else [round(-a + (k + .5) * 2 * a / dormers) for k in range(dormers)]
    for cx in spots:
        r.gable(cx - 2, 0, cx + 2, bz, "z", "straight", lift=3)
    if wing:
        r.y, keep_y = F + H - 1, r.y
        r.gable(door_bay - 3, 0, door_bay + 3, b + wing + 1, "z", profile)
        r.y = keep_y
        r.t[: -c.z0 + b, :] = np.where((r.t < 2 * T)[: -c.z0 + b, :], -1, r.t[: -c.z0 + b, :])
        for u in (-2, 2):
            for h in range(-F, H):
                c.set(door_bay + u, F + h, b + wing, s.base if h < 1 else f"{s.frame}[axis=y]")
            c.box(door_bay + u, F + H - 1, b + 1, door_bay + u, F + H - 1, b + wing, face(f"{s.frame}[axis=@]", "south"))
        c.box(door_bay - 2, 0, b + 1, door_bay + 2, F, b + wing, s.base)
        c.box(door_bay - 1, F + 1, b + 1, door_bay + 1, F + H - 1, b + wing, "air")
        c.set(door_bay + 1, F + 1, b + 1, "barrel[facing=up]")
        c.set(door_bay + 1, F + 2, b + 1, words["p"])
        c.set(door_bay - 1, F + 1, b + 1, f"{s.wood}_stairs[facing=west]")
        c.marks["door"] = (door_bay, F + 1, b + wing + 1)
    inside = lambda x, z: abs(x) <= ax - 2 and abs(z) <= bz - 2  # noqa: E731
    for look in DIRS:                                                         # close the gap between wall and roof
        flat = look in ("north", "south")
        along, out = (ax, bz) if flat else (bz, ax)
        for u in range(-along + 1, along):
            x, z = (u, out - 1 if look == "south" else 1 - out) if flat else (out - 1 if look == "east" else 1 - out, u)
            for y in range(T, (r.t[z - c.z0, x - c.x0] - 1) // 2):
                c.set(x, y, z, face(pick(s.upper or s.wall, x, y, z), look))
    gable_mid = (r.t[-c.z0, -c.x0] - 1) // 2
    r.build(s.roof, s.trim, s.lining, inside, curl=roof == "pagoda", snow=s.snow)
    if roof != "flat":
        c.box(-ax + 2, T, -bz + 2, ax - 2, T, bz - 2, "air")
    for u in () if roof == "flat" else range(-a + 4, a, 4) if ridge == "x" else range(-b + 4, b, 4):    # tie beams instead of a flat ceiling
        for v in range(-(bz if ridge == "x" else ax) + 2, (bz if ridge == "x" else ax) - 1):
            c.set(*((u, T, v) if ridge == "x" else (v, T, u)), face(f"{s.frame}[axis=@]", "south" if ridge == "x" else "east"))
    if roof == "gable" and gable_mid - T > 4:                                 # window in both gable ends
        for look in (("east", "west") if ridge == "x" else ("north", "south")):
            out = ax if ridge == "x" else bz
            x, z = {"east": (out - 1, 0), "west": (1 - out, 0), "south": (0, out - 1), "north": (0, 1 - out)}[look]
            g = Side(c, x, T, z, look, words)
            g.fill(0, 1, 0, 0, 2, 0, s.glass)
            g(0, 3, 1, "{t}_slab[type=top]")
            g(0, 0, 1, beam[look])
            for u in (-1, 1):
                g.fill(u, 1, 1, u, 2, 1, "{w}_trapdoor[open=true,facing=@]")
    for cx in spots:
        g = Side(c, cx, T, bz - 1, "south", words)
        low = (r.t[bz - 1 - c.z0, cx + 3 - c.x0] - 1) // 2 - T
        for u in (-1, 0, 1):
            for h in range(low, 5 - abs(u)):
                g(u, h, 0, s.glass if u == 0 and h >= 3 else pick(s.upper or s.wall, cx + u, h, 0))
        g(0, 2, 1, "{w}_trapdoor[half=top,facing=@]")
        g(0, 3, 1, "{p}")
    if roof == "flat":                                                        # roof terrace: parapet, planters, lamps
        ring = np.maximum(np.abs(c.gx) - ax, np.abs(c.gz) - bz) == 0
        for z, x in np.argwhere(ring).tolist():
            X, Z = x + c.x0, z + c.z0
            corner = abs(X) == ax and abs(Z) == bz
            c.set(X, T, Z, fam(s.trim) if parapet != "glass" else s.wall if isinstance(s.wall, str) else pick(s.wall, X, T, Z))
            c.set(X, T + 1, Z, s.glass if parapet == "glass" and not corner else fam(s.trim) if parapet == "glass" or parapet == "battlement" else fam(s.trim, "wall") if fam(s.trim, "wall") in BLOCKS else fam(s.trim))
            if parapet == "battlement" and (X + Z) % 4 < 2:
                c.set(X, T + 2, Z, fam(s.trim))
            if corner:
                c.set(X, T + 2 + (parapet == "battlement" and (X + Z) % 4 < 2), Z, s.light)
        for q in range(-ax + 3, ax - 2, 3):
            c.set(q, T + 1, -bz + 2, "moss_block")
            c.set(q, T + 2, -bz + 2, ("azalea", "fern", "flowering_azalea")[q % 3])
        chimney = False
    if chimney:                                                               # stands on the back slope, clear of the rooms
        x, z = (-a // 2, -(bz // 2)) if ridge == "x" else (-(ax // 2), -b // 2)
        big, stone = a * b >= 24, fam(s.hearth)
        cells = [(x, z), (x + 1, z), (x, z - 1), (x + 1, z - 1)] if big else [(x, z)]
        peak = int(r.t[max(0, -c.z0 + (0 if ridge == "x" else z)), -c.x0 + (x if ridge == "x" else 0)] + 1) // 2 + 1
        for px, pz in cells:
            c.box(px, (int(r.t[pz - c.z0, px - c.x0]) - 1) // 2, pz, px, peak, pz, stone)
        for px in range(min(q[0] for q in cells) - 1, max(q[0] for q in cells) + 2):
            for pz in range(min(q[1] for q in cells) - 1, max(q[1] for q in cells) + 2):
                if (px, pz) not in cells:
                    d = min(DIRS, key=lambda k: min(abs(px + DIRS[k][0] - q[0]) + abs(pz + DIRS[k][1] - q[1]) for q in cells))
                    c.set(px, peak - 1, pz, f"{s.hearth}_stairs[facing={d},half=top]", keep=True)
        for i, (px, pz) in enumerate(cells):
            c.set(px, peak + 1, pz, "campfire[signal_fire=true]" if i == 0 else f"{s.hearth}_slab")
    # ---------------------------------------------------------------- inside
    for f in range(floors):
        y0, j = F + f * H, 1 if jetty and f else 0
        ix, iz = a + j - 2, b + j - 2
        free = [(door_bay + u, iz - k) for u in (-1, 0, 1) for k in (0, 1)] if f == 0 or f == 1 and balcony else []
        if f:                                                                 # opening of the stairs that come up here
            way, z, side_z = flight(f - 1)
            free += [(way * (-a + 2 + k), q) for k in range(H + 2) for q in (z, z + side_z)]
            if a < 6:                                                         # narrow house: the way off the last step
                free += [(way * (a - 2), z + side_z * k) for k in (2, 3)]
        if f + 1 < floors:                                                    # every second flight runs back, or it would stand on the first
            way, z, side_z = flight(f)
            start, up, down = way * (-a + 2), "east" if way > 0 else "west", "west" if way > 0 else "east"
            for k in range(H):
                for h in range(1, k + 1):
                    c.set(start + way * k, y0 + h, z, f"{s.wood}_stairs[facing={down},half=top]" if h == k else "barrel[facing=south]" if (k + h) % 2 else "bookshelf")
                c.set(start + way * k, y0 + 1 + k, z, f"{s.wood}_stairs[facing={up}]")
                for h in range(2 + k, min(H + 3, k + 5)):
                    if k or h < H or H < 5:
                        c.set(start + way * k, y0 + h, z, "air")
            if H < 4:                                                         # head room for the first step, which is taken from the side
                c.set(start, y0 + H, z + side_z, "air")
            free += [(start + way * k, z) for k in range(H)] + [(start + way * k, z + side_z) for k in (0, 1)] + [(start - way, z)]
            if b >= 6:
                for k in range(1, H - 1):
                    c.set(start + way * k, y0 + H + 1, z + side_z, f"{s.wood}_fence")
        want = rooms[f] if f < len(rooms) else "storage"
        pair = (want, want) if isinstance(want, str) else tuple(want)
        if len(pair) > 1 and pair[0] != pair[1] and f % 2 and f + 1 < floors:
            raise ValueError("the middle floor of a three-floor house holds the second stairs: give it one room, not a pair")
        if not want:
            _mark(c, "hall", door_bay if f == 0 else ix, y0 + 1, iz)
        elif isinstance(want, str) or ix < 5:
            furnish(c, -ix, y0 + 1, -iz, ix, iz, pair[0], s, free, seed=seed + f)
            _mark(c, f"{pair[0]}", door_bay if f == 0 else ix, y0 + 1, iz)
        else:
            w = door_bay + 2 if door_bay + 2 < ix - 2 else 1
            c.box(w, y0 + 1, -iz, w, y0 + H - 1, iz, fam(s.wood))
            if f + 1 == floors:
                for z in range(-iz, iz + 1):
                    for y in range(T, T + 40):
                        if c.get(w, y, z) != "air":
                            break
                        c.set(w, y, z, fam(s.wood))
            c.box(w, y0 + 1, iz - 1, w, y0 + 2, iz - 1, "air")
            c.set(w, y0 + 3, iz - 1, f"{s.frame}[axis=z]")
            free += [(w + k, iz - 1) for k in (-1, 1)]
            furnish(c, -ix, y0 + 1, -iz, w - 1, iz, pair[0], s, free, seed=seed + f)
            furnish(c, w + 1, y0 + 1, -iz, ix, iz, pair[1], s, free, seed=seed + f + 50)
            _mark(c, pair[0], door_bay if f == 0 else w - 1, y0 + 1, iz - 1)
            _mark(c, pair[1], w + 1, y0 + 1, iz - 1)
    return c


def place(m: Map, module: Map, x, z, look="south", y=None, name=None, base=None, stairs="stone_brick", clear=True, floor=F, rail=None):
    """Stand a module from house() on the map, facing `look`. y = first free block of the ground (measured if omitted).

    Clears its own shape plus two blocks (so a house can stand in a cave), extends the foundation to uneven ground, adds steps at the door, and copies the marks as
    "<name>" (in front of the door) and "<name>/<room>". Returns the height of the floor."""
    turn = TURN[look]
    ys, zs, xs = np.nonzero(module.a)
    low = ys <= floor
    foot, down = set(), {}                                                    # down: columns that reach the ground, and their material
    for h, cx, cz in zip(ys[low].tolist(), (xs[low] + module.x0).tolist(), (zs[low] + module.z0).tolist()):
        material = module.get(cx, 0, cz) if h == 0 else None
        for _ in range(turn):
            cx, cz = -cz, cx
        spot = (cx + round(x), cz + round(z))
        if m.inside(spot[0], 0, spot[1]):
            foot.add(spot)
            if material:
                down[spot] = material
    top = m.surface()
    if y is None:
        y = int(np.median([top[cz - m.z0, cx - m.x0] for cx, cz in foot]))
    if clear:
        wide = {(cx + dx, cz + dz) for cx, cz in foot for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
        high = np.where((module.a > 0).any(0), module.h - np.argmax((module.a > 0)[::-1], 0), 0)        # top of the module per column
        tall = {}
        for cz, cx in np.argwhere(high > 0).tolist():
            px, pz = cx + module.x0, cz + module.z0
            for _ in range(turn):
                px, pz = -pz, px
            tall[(px + round(x), pz + round(z))] = int(high[cz, cx]) - floor
        for cx, cz in wide:                                                   # its own shape plus two blocks: rock above a house in a cave stays
            if m.inside(cx, 0, cz):
                top_ = max(tall.get((cx + dx, cz + dz), 0) for dx in (-1, 0, 1) for dz in (-1, 0, 1))
                m.a[y:y + top_ + 2, cz - m.z0, cx - m.x0] = 0
    for (cx, cz), material in down.items():                                   # carry the foundation down to the ground
        for h in range(y - floor - 1, max(0, y - floor - 14), -1):
            if top[cz - m.z0, cx - m.x0] >= y - floor or m.name(cx, h, cz) not in ("air", "water", "seagrass", "kelp", "kelp_plant", "tall_seagrass") or top[cz - m.z0, cx - m.x0] < 0:
                break
            m.set(cx, h, cz, base or material)
    marks = dict(m.marks)
    m.stamp(module, x, y - floor, z, turn)
    fresh, m.marks = {k: v for k, v in m.marks.items() if k in module.marks}, marks
    if "door" in fresh:
        dx, dy, dz = fresh.pop("door")
        steps(m, dx, y, dz, look, 3, stairs, base or "stone_bricks", rail)
        if name:
            far = Side(m, dx, dy, dz, look).at(0, 0, 2)
            m.marks[name] = (far[0], m.ground(far[0], far[2], y + 1), far[2])
    if name:
        m.marks.update({f"{name}/{k}": v for k, v in fresh.items()})
    return y + 1


def _mark(c: Map, name, x, y, z, reach=4):
    """Set a mark on the free floor cell closest to x, z."""
    cells = [(px, pz) for _, px, pz in sorted((dx * dx + dz * dz, x + dx, z + dz) for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1))]
    free = {(px, pz) for px, pz in cells if all(c.get(px, y + h, pz) == "air" or "carpet" in c.get(px, y + h, pz) for h in (0, 1)) and c.get(px, y - 1, pz) != "air"}

    def roomy(cell):                                                          # not a corner shut in by furniture
        seen, queue = {cell}, [cell]
        for px, pz in queue:
            for dx, dz in DIRS.values():
                n = (px + dx, pz + dz)
                if n in free and n not in seen:
                    seen.add(n)
                    queue.append(n)
            if len(seen) > 4:
                return True
        return False

    options = [cell for cell in cells if cell in free]
    best = next((cell for cell in options if roomy(cell)), options[0] if options else (x, z))
    c.marks[name] = (best[0], y, best[1])


def tower(radius=5, floors=3, style="stone", rooms=("guard", "study"), height=5, cap="cone", profile="steep", windows=True, balcony=True, taper=0.0, seed=0) -> Map:
    """cap: cone (open lookout under a pointed roof), beacon (lighthouse lamp in a glass room), battlement, none.
    Round tower with a spiral stair around the inner wall and one furnished platform per floor. Faces south; use place()."""
    s, H = style_of(style), height + 1
    R = radius
    c = Map(2 * R + 13, F + floors * H + 3 * R + 16, 2 * R + 13, seed=seed + 2, module=True)
    words = _words(s, np.random.default_rng(seed))
    dist = np.hypot(c.gx, c.gz)
    T = F + floors * H
    for y in range(0, T + 1):
        r = R - taper * max(0, y - F)
        wall = (dist <= r + .35) & (dist > r - .75)
        z, x = np.nonzero(wall)
        c.paint(np.full(len(x), y), z + c.z0, x + c.x0, s.base if y < F + 3 else s.wall)
        z, x = np.nonzero(dist <= r - .75)
        c.paint(np.full(len(x), y), z + c.z0, x + c.x0, s.base if y < F else "air")
    for y in range(F + 3, T, H):                                              # string course
        r = R - taper * (y - F)
        for z, x in zip(*np.nonzero((dist <= r + 1.2) & (dist > r + .35))):
            X, Z = x + c.x0, z + c.z0
            d = ("west" if X > 0 else "east") if abs(X) > abs(Z) else ("north" if Z > 0 else "south")
            c.set(X, y, Z, fam(s.trim, "stairs") + f"[facing={d},half=top]")
    inner = R - taper * floors * H - 1.75                                     # measured at the top, so that no step is higher than one block
    turn_steps, top_y = max(10, int(2 * math.pi * inner * .95)), F + floors * H
    for f in range(floors + 1):
        y0 = F + f * H
        r = R - taper * (y0 - F)
        for z, x in zip(*np.nonzero(dist <= r - .75)):
            c.set(x + c.x0, y0, z + c.z0, s.floor)
    band = (dist >= max(1.0, inner - 1.3)) & (dist <= R)
    wedge = (np.arctan2(c.gz, c.gx) + math.pi) / (2 * math.pi) * turn_steps
    for k in range(floors * H):
        for z, x in zip(*np.nonzero(band & (wedge.astype(int) % turn_steps == k % turn_steps) & (dist <= R - taper * (k + 1) - .75))):
            X, Z = x + c.x0, z + c.z0
            c.set(X, F + k + 1, Z, f"{s.wood}_slab[type=top]" if k else f"{s.wood}_slab")
            for h in range(2, 5):
                if F + k + h <= top_y + 3:
                    c.set(X, F + k + h, Z, "air")
    c.marks["top"] = (2 if cap in ("beacon", "battlement") else 0, top_y + 1, 0)
    for look, (dx, dz) in DIRS.items():
        side = Side(c, dx * R, F, dz * R, look, words)
        if look == "south":
            doorway(side, "door", False)
            side(0, 1, -1, "air")
            side(0, 2, -1, "air")
            side(0, 4, 1, "{t}_slab[type=top]")
            c.marks["door"] = (0, F + 1, R + 1)
        for f in range(floors):
            if windows and not (look == "south" and f == 0):
                y = F + f * H + 3
                r = round(R - taper * (y - F))
                w = Side(c, dx * r, y, dz * r, look, words)
                w(0, 0, 0, "{g}")
                w(0, 1, 0, "{g}")
    if balcony and cap != "battlement":
        r = R - taper * (T - F)
        ring = (dist <= r + 2.3) & (dist > r + .3)
        for z, x in zip(*np.nonzero(ring)):
            X, Z = x + c.x0, z + c.z0
            c.set(X, T, Z, fam(s.wood))
            d = ("west" if X > 0 else "east") if abs(X) > abs(Z) else ("north" if Z > 0 else "south")
            c.set(X, T - 1, Z, fam(s.trim, "stairs") + f"[facing={d},half=top]") if dist[z, x] <= r + 1.3 else None
            if dist[z, x] > r + 1.3:
                c.set(X, T + 1, Z, f"{s.wood}_fence")
    if cap in ("cone", "beacon"):
        r = R - taper * (T - F)
        for z, x in zip(*np.nonzero((dist <= r + .35) & (dist > r - .75))):
            X, Z = x + c.x0, z + c.z0
            post = (X * Z == 0) or abs(abs(X) - abs(Z)) <= 0
            for h in range(1, 5):
                c.set(X, T + h, Z, f"{s.frame}[axis=y]" if post else fam(s.wood) if h == 4 else f"{s.wood}_fence" if h == 1 else "air")
        for d in DIRS.values():
            for h in (1, 2, 3):
                c.set(d[0] * round(r), T + h, d[1] * round(r), "air")
        Roof(c, T + 4).cone(0, 0, r + 1.6, profile).build(s.roof, s.trim, s.lining, lambda x, z: math.hypot(x, z) < r - .7, snow=s.snow)
        peak = int(c.surface()[-c.z0, -c.x0])
        c.set(0, peak, 0, "lightning_rod")
        if cap == "beacon":
            for z, x in zip(*np.nonzero((dist <= 1.5))):
                c.box(x + c.x0, T + 1, z + c.z0, x + c.x0, T + 3, z + c.z0, "sea_lantern" if (x + c.x0, z + c.z0) == (0, 0) else "glass")
        else:
            hang_lamp(c, 0, T + 1, 0, s.light)
    if cap == "battlement":
        for z, x in zip(*np.nonzero((dist <= R - taper * floors * H + 1.35) & (dist > R - taper * floors * H + .35))):
            X, Z = x + c.x0, z + c.z0
            tooth = int((math.atan2(Z, X) + math.pi) / math.pi * 8 + .5) % 2
            c.set(X, T, Z, fam(s.trim))
            c.set(X, T + 1, Z, fam(s.trim))
            c.set(X, T + 2, Z, fam(s.trim)) if tooth else None
            d_ = ("west" if X > 0 else "east") if abs(X) > abs(Z) else ("north" if Z > 0 else "south")
            c.set(X, T - 1, Z, f"{fam(s.trim, 'stairs')}[facing={d_},half=top]")
        for d_ in DIRS.values():
            if c.get(d_[0] * (R - 2), T, d_[1] * (R - 2)) != "air":
                c.set(d_[0] * (R - 2), T + 1, d_[1] * (R - 2), s.light)
        c.set(0, T + 1, 0, f"{s.wood}_fence")
        for h in range(2, 7):
            c.set(0, T + h, 0, f"{s.wood}_fence")
        for k in range(1, 4):
            for h in (5, 6):
                c.set(k, T + h, 0, f"{s.color}_wool")
    for f in range(floors):
        y0 = F + f * H + 1
        room = rooms[f % len(rooms)]
        sets = {"study": ("lectern[facing=south]", "bookshelf", "cartography_table", "bookshelf", "barrel[facing=up]", "chest[facing=south]"), "guard": ("smithing_table", "barrel[facing=up]", "chest[facing=south]", "grindstone[face=floor,facing=south]", "barrel[facing=south]", "bookshelf"),
                "storage": ("hay_block", "barrel[facing=up]", "barrel[facing=south]", "composter[level=7]", "chest[facing=south]", "hay_block[axis=x]")}
        pieces = sets.get(room, sets["study"])
        spots = ((0, 0), (-1, 0), (1, 0), (-1, -1), (0, -1), (1, -1)) if inner >= 2.4 else ((0, 0),)
        for k, ((dx, dz), p) in enumerate(zip(spots, pieces)):
            if c.get(dx, y0, dz) == "air" and c.get(dx, y0 - 1, dz) != "air":
                c.set(dx, y0, dz, p)
                if k in (1, 3, 5):
                    c.set(dx, y0 + 1, dz, ("candle[candles=3,lit=true]", "decorated_pot", s.plants[f % len(s.plants)])[k // 2])
        hang_lamp(c, 0, y0, 1, s.light)
        _mark(c, f"floor {f + 1}", 0, y0, 1)
    return c


def pagoda(tiers=4, half=7, style="sakura", rooms=("tea", "library", "study"), height=4, seed=0) -> Map:
    """Square tower of stacked roofs, each floor one block smaller on every side, with stairs inside. Faces south; use place()."""
    s, H = style_of(style), height + 2
    c = Map(2 * half + 15, F + tiers * H + 20, 2 * half + 15, seed=seed + 3, module=True)
    words = _words(s, np.random.default_rng(seed))
    c.box(-half - 1, 0, -half - 1, half + 1, F, half + 1, s.base)
    spans = [half - f for f in range(tiers)]
    for f, a in enumerate(spans):
        y0 = F + f * H
        c.box(-a + 2, y0, -a + 2, a - 2, y0, a - 2, s.floor)
        c.box(-a + 2, y0 + 1, -a + 2, a - 2, y0 + H - 1, a - 2, "air")
        for look in DIRS:
            dx, dz = DIRS[look]
            side = Side(c, dx * a, y0, dz * a, look, words)
            for u in range(-a + 1, a):
                for h in range(1, H + 1):
                    side(u, h, -1, s.wall if h < H - 1 else fam(s.wood))
                side(u, H - 1, 0, f"{s.frame}[axis=>]")
                side(u, 1, 0, "{w}_fence") if f and abs(u) < a else None
            for u in {-a, a, -a + 4, a - 4}:
                for h in range(1, H):
                    side(u, h, 0, f"{s.frame}[axis=y]")
            for u in (range(-a + 6, a - 5) if a > 5 else (0,)):
                if f or look != "south":
                    side.fill(u, 2, -1, u, 3, -1, s.glass)
            for u in (-a + 2, a - 2):
                side(u, 2, -1, s.glass) if a > 4 else None
                side(u, 3, -1, s.glass) if a > 4 else None
            side(0, H - 2, 1, "{l}[hanging=true]")
            side(0, H - 1, 1, f"{s.frame}[axis=@]")
            if look == "south" and f == 0:
                side.fill(0, 1, -1, 0, 3, 1, "air")
                side(0, 1, -1, "{w}_door[half=lower,facing=!]")
                side(0, 2, -1, "{w}_door[half=upper,facing=!]")
                side(0, 3, -1, "{b}")
                c.marks["door"] = (0, F + 1, a + 2)
    for f, a in enumerate(spans):                                             # a skirt of roof above every floor
        y = F + f * H + H - 1
        r = Roof(c, y)
        r.hip(-a - 3, -a - 3, a + 3, a + 3, "low" if f + 1 < tiers else "pagoda")
        if f + 1 < tiers:
            keep = spans[f + 1]
            hole = (np.abs(c.gx) < keep) & (np.abs(c.gz) < keep)
            r.t[hole] = -1
        r.build(s.roof, s.trim, s.lining if f + 1 == tiers else None, lambda x, z, a=a: max(abs(x), abs(z)) <= a - 2, curl=True)
    peak = int(c.surface()[-c.z0, -c.x0])
    for h, b in enumerate(("gold_block", "lightning_rod", )):
        c.set(0, peak + h, 0, b)
    for f, a in enumerate(spans):
        y0 = F + f * H
        free = [(u, a - 2 - k) for u in (-1, 0, 1) for k in (0, 1)] if f == 0 else []
        if f:
            z, start = -(spans[f] - 2), -spans[f - 1] + 2
            free += [(start + k, zz) for k in range(H + 2) for zz in (z, z + 1)]
        if f + 1 < tiers:
            z, start = -(spans[f + 1] - 2), -a + 2
            for k in range(H):
                c.set(start + k, y0 + 1 + k, z, f"{s.wood}_stairs[facing=east]")
                if k:
                    c.set(start + k, y0 + k, z, f"{s.wood}_stairs[facing=west,half=top]")
                for h in range(2 + k, min(H + 3, k + 5)):
                    if k or h < H:
                        c.set(start + k, y0 + h, z, "air")
            free += [(start + k, z) for k in range(H)] + [(start + k, z + 1) for k in (0, 1)]
        room = rooms[f % len(rooms)]
        if room:
            furnish(c, -a + 2, y0 + 1, -a + 2, a - 2, a - 2, room, s, free, seed=seed + f)
        _mark(c, f"floor {f + 1}", a - 2 if f else 0, y0 + 1, a - 2)
    return c


def wall_stair(m: Map, x, z, half, y0, y1, wood="spruce"):
    """Stair that climbs along the inside of a square shaft (inner half width `half`) from floor y0 to y1, half a turn clear."""
    ring = [(k, -half, "east") for k in range(-half, half)] + [(half, k, "south") for k in range(-half, half)] + [(-k, half, "west") for k in range(-half, half)] + [(-half, -k, "north") for k in range(-half, half)]
    y, i = y0, 2 * half * 3 + 1
    while y < y1:
        dx, dz, look = ring[i % len(ring)]
        corner = abs(dx) == half and abs(dz) == half
        for h in range(1, 4):
            m.set(x + dx, y + h, z + dz, "air")
        if corner:
            m.set(x + dx, y, z + dz, f"{wood}_slab[type=top]" if y > y0 else fam(wood))
        else:
            y += 1
            m.set(x + dx, y, z + dz, f"{wood}_stairs[facing={look}]")
            for h in range(1, 4):
                m.set(x + dx, y + h, z + dz, "air")
            m.set(x + dx, y - 1, z + dz, f"{wood}_stairs[facing={OPP[look]},half=top]", keep=True)
        i += 1
    dx, dz, _ = ring[i % len(ring)]
    return x + dx, y1 + 1, z + dz


def greenhouse(bays=3, style="garden", flowers=("pink_tulip", "white_tulip", "allium", "azure_bluet", "cornflower", "oxeye_daisy"), seed=0) -> Map:
    """Glass house with raised beds, a potting table and hanging lamps. Faces south (door in the gable end); use place()."""
    s, b = style_of(style), 2 * bays
    c = Map(21, F + 16, 2 * b + 13, seed=seed + 4, module=True)
    words = _words(s, np.random.default_rng(seed))
    c.box(-5, 0, -b, 5, F, b, s.base)
    c.box(-4, F + 1, -b + 1, 4, F + 10, b - 1, "air")
    for z in range(-b, b + 1):
        for x in (-5, 5):
            c.set(x, F + 1, z, s.base)
            post = (z + b) % 4 == 0
            for h in (2, 3, 4):
                c.set(x, F + h, z, f"{s.frame}[axis=y]" if post else "glass")
            c.set(x, F + 5, z, f"{s.frame}[axis=z]")
        for k in range(6):
            for sx in (-1, 1):
                rib = (z + b) % 4 == 0 or k == 5
                c.set(sx * (5 - k), F + 5 + k, z, (f"{s.frame}[axis=z]" if k == 5 else fam(s.wood)) if rib else ("glass" if (k + z) % 5 else "white_stained_glass"))
    for z in (-b, b):
        for x in range(-4, 5):
            for h in range(1, 10 - abs(x)):
                c.set(x, F + h, z, s.base if h == 1 else f"{s.frame}[axis=y]" if x in (-2, 2) and h < 6 else f"{s.frame}[axis=x]" if h == 5 else "glass")
    c.box(0, F + 1, b, 0, F + 1, b, f"{s.wood}_door[half=lower,facing=north]")
    c.set(0, F + 2, b, f"{s.wood}_door[half=upper,facing=north]")
    c.marks["door"] = (0, F + 1, b + 1)
    for z in range(-b + 1, b):
        c.set(0, F, z, "gravel" if (z % 3) else "stone_bricks")
        for x in (-4, -3, 3, 4):
            if abs(z) == b - 1 and abs(x) == 3:
                continue
            c.set(x, F + 1, z, "moss_block" if (x + z) % 3 else "rooted_dirt")
            c.set(x, F + 2, z, flowers[(z + b) // 2 % len(flowers)] if abs(x) == 4 or z % 3 else "flowering_azalea")
        for x, f in ((-2, "east"), (2, "west")):
            c.set(x, F + 1, z, f"{s.wood}_trapdoor[open=true,facing={f}]") if abs(z) < b - 1 else None
        if z % 4 == 0:
            hang_lamp(c, 0, F + 1, z, s.light, low=4)
        elif z % 4 == 2:
            top = next(h for h in range(F + 3, F + 14) if c.get(0, h, z) != "air")
            c.set(0, top - 1, z, "spore_blossom")
    for x, h, state in ((-1, 1, "composter[level=6]"), (0, 1, f"{s.wood}_slab[type=top]"), (1, 1, "water_cauldron[level=3]"), (0, 2, words["p"]), (-1, 2, "air")):
        c.set(x, F + h, -b + 1, state)
    c.marks["beds"] = (0, F + 1, 0)
    return c


def ship(m: Map, x, y, z, look="south", length=21, wood="spruce", dark="dark_oak", sail="white", stripe="red", masts=2):
    """Moored sailing ship: y = height of the water surface block, bow towards `look`. Deck, cabin with a room, masts, bow sprit."""
    s, n = Side(m, x, y, z, look, {"w": wood}), length // 2
    wide = lambda o: 3.4 * (1 - max(0, (o - n * .25) / (n * .78)) ** 2.2) if o > n * .25 else 3.4 - max(0, -o - n * .7) * .35  # noqa: E731
    for o in range(-n, n + 1):
        w = wide(o)
        if w < .4:
            continue
        lift = (1 if o > n * .55 else 0) + (1 if o > n * .85 else 0) + (1 if o < -n * .75 else 0)
        for h, part in ((-2, .35), (-1, .75), (0, .95), (1, 1.0), (2, 1.0)):
            q = w * part
            for u in range(-4, 5):
                if abs(u) <= q + .2:
                    shell = abs(u) > q - .8 or h == -2 or abs(o) >= n - 1
                    if h == 2 or h == 1 and not shell:
                        s(u, h + lift, o, f"{beam(wood)}[axis=@]" if h == 2 else "air")
                    if h < 2:
                        s(u, h, o, (dark + "_planks" if h != 1 else wood + "_planks") if shell else "air")
        edge = round(w)
        for u in (-edge, edge):
            s(u, 3 + lift, o, f"{dark}_stairs[facing={'>' if u > 0 else '<'}]" if o % 4 else dark + "_planks")
            s(u, 2 + lift, o, dark + "_planks")
        for u in range(-edge + 1, edge):
            for h in range(3, 6):
                s(u, h + lift, o, "air")
    for o in range(-n + 1, -n + 7):                                           # cabin at the stern
        for u in range(-2, 3):
            for h in range(3, 7):
                rim = abs(u) == 2 or o in (-n + 1, -n + 6)
                s(u, h + 1, o, (f"stripped_{dark}_log[axis=y]" if abs(u) == 2 and o in (-n + 1, -n + 6) else wood + "_planks" if h != 4 or o % 2 else "glass_pane") if rim else "air")
            s(u, 3, o, dark + "_planks")
            s(u, 8, o, dark + "_slab")
    for h in (4, 5):
        s(0, h, -n + 6, "air")
    s(0, 3, -n + 6, dark + "_stairs[facing=!]")
    s(0, 3, -n + 7, dark + "_stairs[facing=!]")
    s(-1, 4, -n + 2, "barrel[facing=up]")
    s(1, 4, -n + 2, "cartography_table")
    s(0, 4, -n + 2, "chest[facing=@]")
    s(-1, 5, -n + 2, "candle[candles=3,lit=true]")
    s(0, 7, -n + 4, "lantern[hanging=true]")
    s(0, 9, -n + 1, "lantern") if s.get(0, 8, -n + 1) != "air" else None
    s.fill(0, 9, -n + 1, 0, 9, -n + 1, dark + "_fence")
    s(0, 10, -n + 1, "lantern")
    spots = [round(-n + 9 + k * (n * 1.05)) for k in range(masts)]
    for k, o in enumerate(spots):
        tall = 19 - 3 * k
        for h in range(2, tall):
            s(0, h, o, f"stripped_{dark}_log[axis=y]")
        for low, high, half in ((6, 11, 5 - k), (12, tall - 1, 3 - k)):
            for u in range(-half, half + 1):
                s(u, high, o, f"{beam(wood)}[axis=>]")
                for h in range(low, high):
                    belly = 1 + round(1.5 * math.sin((h - low + .6) / (high - low) * math.pi) * (1 - (u / (half + 1)) ** 2))
                    s(u, h, o + belly, f"{stripe if (h - low) == (high - low) // 2 else sail}_wool")
        s(0, tall, o, dark + "_fence")
        for u in (1, 2):
            s(u, tall, o, f"{stripe}_wool")
        for u in (-1, 1):
            s(u, 3, o, "barrel[facing=up]" if u > 0 else "spruce_slab")
    lift = 2
    for k in range(5):
        s(0, 3 + lift + k // 2, n - 1 + k, dark + ("_planks" if k < 2 else "_fence"))
        if k and k % 2 == 0:                                                  # close the step, so that nothing seems to float
            s(0, 2 + lift + k // 2, n - 1 + k, dark + ("_planks" if k < 2 else "_fence"))
    return s


# ================================================================== trees and plants
SPECIES = {   # log, bark, leaves, height, branches, reach, rise, pad radius, flatness, strands
    "oak": ("oak_log", "oak_wood", mix(("oak_leaves", 6), ("azalea_leaves", 1), size=4), 13, 7, .62, .30, 3.7, .55, .25),
    "cherry": ("cherry_log", "cherry_wood", mix(("cherry_leaves", 14), ("flowering_azalea_leaves", .5), size=5), 11, 7, .85, .26, 3.8, .45, .8),
    "maple": ("dark_oak_log", "dark_oak_wood", "oak_leaves", 14, 8, .55, .34, 3.6, .55, .2),
    "birch": ("birch_log", "birch_wood", "birch_leaves", 14, 6, .33, .30, 2.6, .7, .2),
    "willow": ("mangrove_log", "mangrove_wood", mix(("mangrove_leaves", 6), ("azalea_leaves", 1), size=4), 12, 8, .7, .22, 3.4, .5, 2.0),
    "jungle": ("jungle_log", "jungle_wood", mix(("jungle_leaves", 6), ("azalea_leaves", 1), size=4), 18, 7, .5, .24, 3.6, .42, .6),
    "acacia": ("acacia_log", "acacia_wood", "acacia_leaves", 11, 5, .9, .34, 4.2, .28, 0),
    "elder": ("pale_oak_log", "pale_oak_wood", "pale_oak_leaves", 15, 8, .6, .28, 3.8, .5, .6),
}


def pad(m: Map, x, y, z, r, flat=.5, leaf="oak_leaves", rough=.3, seed=0):
    """One cloud of foliage: domed above, nearly flat below."""
    ys, zs, xs = np.mgrid[math.floor(y - r * flat):math.ceil(y + r * flat * 1.3) + 1, math.floor(z - r * 1.3):math.ceil(z + r * 1.3) + 1, math.floor(x - r * 1.3):math.ceil(x + r * 1.3) + 1]
    dy = np.where(ys >= y, (ys - y) / (r * flat), (y - ys) / (r * flat * .45))
    d = np.sqrt(((xs - x) / r) ** 2 + ((zs - z) / r) ** 2 + dy ** 2) + rough * value_noise(xs / 2.3, ys / 1.9, zs / 2.3, seed=m.seed + seed)
    hit = d <= 1
    m.paint(ys[hit], zs[hit], xs[hit], leaf, keep=True)


def grand_tree(m: Map, x, y, z, kind="oak", size=1.0, leaves=None, turn=None, lanterns=0, seed=0):
    """Large tree with buttress roots that follow the ground, a tapering trunk, forked branches and layered foliage.
    size 0.6 is a garden tree (8 blocks), 1 a good park tree (13 to 18), 2.5 a landmark. Returns the height of its top."""
    if y < 1:
        return y
    log, bark, leaf, tall, count, reach, rise, pads, flat, strands = SPECIES[kind]
    leaf = leaves or leaf
    rng = np.random.default_rng(abs(m.seed * 7919 + seed * 31 + round(x) * 131 + round(z) * 17))
    turn = rng.uniform(0, 2 * math.pi) if turn is None else turn
    height, thick = tall * size ** .9 * rng.uniform(.9, 1.12), max(.55, .85 * size)
    dx, dz = math.cos(turn), math.sin(turn)
    trunk = curve([(x, y - 2, z), (x + dx * thick * .9, y + height * .3, z + dz * thick * .9), (x - dx * thick * .7, y + height * .58, z - dz * thick * .7), (x + dx * thick, y + height * .84, z + dz * thick)])
    m.tube(trunk[::4], (thick * 1.35, thick * .7), bark if thick >= .8 else log)
    for k in range(int(4 + size * 2)):                                        # roots
        a = turn + k * 2 * math.pi / int(4 + size * 2) + rng.uniform(-.35, .35)
        far, pts = thick * rng.uniform(2.6, 4.2), []
        for t in (0, .35, .7, 1):
            px, pz = x + math.cos(a + t * .5) * (thick * .6 + far * t), z + math.sin(a + t * .5) * (thick * .6 + far * t)
            g = m.ground(px, pz, round(y + 3))
            pts.append((px, (y + thick * 2.2 if t == 0 else (g if g > 0 and abs(g - y) < 5 else y) - .1 - t * 1.0 + (thick * .8 if t == .35 else 0)), pz))
        m.tube(pts, (thick * .75, .45), bark)
    n = max(3, round(count * (.75 + .3 * size)))
    top = y + height
    for k in range(n):
        t = .5 + .46 * (k + .5) / n
        a = turn + k * 2.39996 + rng.uniform(-.25, .25)
        p0 = trunk[min(len(trunk) - 1, int(t * len(trunk)))]
        length = height * reach * (1.12 - .55 * t) * rng.uniform(.85, 1.15) + thick
        up = height * rise * rng.uniform(.75, 1.2) * (.7 + .5 * t)
        p1 = (p0[0] + math.cos(a) * length * .5, p0[1] + up * .55, p0[2] + math.sin(a) * length * .5)
        p2 = (p0[0] + math.cos(a + .2) * length, p0[1] + up, p0[2] + math.sin(a + .2) * length)
        m.tube([p0, p1, p2], (thick * .62, .4), bark if thick > 1 else log)
        tips = [(p2, 1.0)]
        for sign in (-1, 1):                                                  # fork
            b = a + sign * rng.uniform(.6, 1.0)
            q = (p1[0] + math.cos(b) * length * .42, p1[1] + up * rng.uniform(.35, .75), p1[2] + math.sin(b) * length * .42)
            m.tube([p1, q], (max(.4, thick * .4), .4), bark)
            tips.append((q, .78))
        if kind == "dead":
            continue
        for i, (p, f) in enumerate(tips):
            r = pads * size ** .55 * f * rng.uniform(.88, 1.14)
            pad(m, p[0], p[1] + .6, p[2], r, flat, leaf, seed=seed + k * 3 + i)
            top = max(top, p[1] + r * flat)
            for _ in range(int(r * strands * 2)):
                b, q = rng.uniform(0, 2 * math.pi), r * rng.uniform(.55, .95)
                X, Z = p[0] + math.cos(b) * q, p[2] + math.sin(b) * q
                h = next((h for h in range(round(p[1] + 2), round(p[1] - 4), -1) if m.get(X, h, Z) == "air" and m.name(X, h + 1, Z).endswith("leaves")), None)
                if h:
                    for j in range(int(rng.integers(1, 3 if strands < 2 else 6))):
                        if m.get(X, h - j, Z) != "air" or h - j <= m.ground(X, Z) + 2:
                            break
                        m.set(X, h - j, Z, leaf)
            if lanterns and i == 0:
                h = next((h for h in range(round(p[1] + 1), round(p[1] - 5), -1) if m.get(p[0], h, p[2]) == "air" and m.get(p[0], h + 1, p[2]) != "air"), None)
                if h and k % max(1, n // lanterns) == 0:
                    for j in range(2):
                        m.set(p[0], h - j, p[2], "iron_chain")
                    m.set(p[0], h - 2, p[2], "lantern[hanging=true]")
    for i, (h, f) in enumerate(((.86, 1.15), (1.0, .85))):
        p = trunk[-1]
        pad(m, p[0], y + height * h, p[2], pads * size ** .55 * f, flat * 1.2, leaf, seed=seed + 90 + i)
    return round(top) + 1


def fir(m: Map, x, y, z, size=1.0, leaf="spruce_leaves", snow=0.0, log="spruce_log", lights=None, seed=0):
    """Conifer with drooping boughs in whorls. snow 0..1 = share of boughs that carry snow. lights = list of glowing blocks for the tips."""
    if y < 1:
        return y
    rng = np.random.default_rng(abs(m.seed * 7919 + seed * 31 + round(x) * 131 + round(z) * 17))
    height, k = 15 * size * rng.uniform(.88, 1.12), 0
    m.tube([(x, y - 1, z), (x, y + height - 1, z)], (max(.45, .62 * size), .4), log)
    level = y + max(2.0, height * .13)
    while level < y + height:
        f = (level - y) / height
        reach = (1 - f) ** .82 * height * .30 + .7
        n = max(5, round(reach * 2.7))
        for q in range(n):
            a = k * .9 + q * 2 * math.pi / n + rng.uniform(-.12, .12)
            r = reach * rng.uniform(.82, 1.12)
            white = snow and rng.random() < snow
            for t in np.arange(.4, r + .01, .5):
                h = level + .9 * (1 - f) - (t / r) ** 1.6 * (.9 + r * .22)
                X, Z = x + math.cos(a) * t, z + math.sin(a) * t
                m.set(X, h, Z, leaf, keep=True)
                if t < r * .72:
                    m.set(X, h + 1, Z, leaf, keep=True)
                    m.set(X + math.cos(a + 1.57) * .8, h, Z + math.sin(a + 1.57) * .8, leaf, keep=True)
                if white and t > r * .35 and m.get(X, h + 1, Z) == "air":
                    m.set(X, h + 1, Z, f"snow[layers={1 + int(rng.integers(0, 3))}]")
            if lights and q % 2 == 0:
                X, Z = x + math.cos(a) * r, z + math.sin(a) * r
                m.set(X, level + .9 * (1 - f) - (.9 + r * .22), Z, lights[(q // 2 + k) % len(lights)])
        level += 1.55 + (1 - f) * .55 * size
        k += 1
    for h in range(3):
        m.set(x, y + height + h - 1, z, leaf)
    return round(y + height) + 2


def palm(m: Map, x, y, z, size=1.0, turn=None, seed=0):
    """Leaning palm with a thick foot, arching fronds and cocoa pods."""
    if y < 1:
        return y
    rng = np.random.default_rng(abs(m.seed * 7919 + seed * 31 + round(x) * 131 + round(z) * 17))
    turn = rng.uniform(0, 2 * math.pi) if turn is None else turn
    height, dx, dz = 11 * size * rng.uniform(.88, 1.12), math.cos(turn), math.sin(turn)
    lean = height * rng.uniform(.25, .45)
    tip = (x + dx * lean, y + height, z + dz * lean)
    m.tube([(x, y - 2, z), (x + dx * lean * .18, y + height * .45, z + dz * lean * .18), tip], .5, "jungle_wood")
    for d in DIRS.values():
        g = m.ground(x + d[0], z + d[1], y + 1)
        m.set(x + d[0], g if abs(g - y) < 2 else y, z + d[1], "jungle_wood")
    n = 7
    for k in range(n):
        a = turn + k * 2 * math.pi / n + rng.uniform(-.12, .12)
        r = (5.2 + (k % 2) * 1.2) * size ** .6 * rng.uniform(.9, 1.1)
        for t in np.arange(.5, r + .1, .45):
            h = tip[1] + 1 + 1.5 * math.sin(min(1, t / r * 1.15) * math.pi) - (t / r) ** 2 * (3 + k % 2)
            X, Z = tip[0] + math.cos(a) * t, tip[2] + math.sin(a) * t
            m.set(X, h, Z, "jungle_leaves", keep=True)
            if .42 * r < t < .62 * r and k % 2 == 0:
                for s in (-1, 1):
                    m.set(X - math.sin(a) * .9 * s, h - .5, Z + math.cos(a) * .9 * s, "jungle_leaves", keep=True)
    X, Y, Z = (round(v) for v in tip)
    m.set(X, Y, Z, "jungle_log")
    m.set(X, Y + 1, Z, "jungle_leaves")
    for d, (ex, ez) in DIRS.items():
        m.set(X + ex, Y, Z + ez, f"cocoa[age=2,facing={OPP[d]}]", keep=True)
    return Y + 3


def any_tree(m: Map, x, y, z, kind="oak", size=1.0, snow=0.0, seed=0):
    """A tree by its name: palm, fir or a kind of SPECIES. A map that takes the name from a table changes its woods in one place."""
    if kind == "palm":
        return palm(m, x, y, z, size * 1.1, seed=seed)
    if kind == "fir":
        return fir(m, x, y, z, size * 1.15, snow=snow, seed=seed)
    if kind not in SPECIES:
        raise ValueError(f"no tree is called {kind!r}; use {', '.join((*SPECIES, 'palm', 'fir'))}")
    return grand_tree(m, x, y, z, kind, size, seed=seed)


def thin_leaves(m: Map, depth=2):
    """Remove leaves nobody can see (at least `depth` leaves away from air). Large crowns lose about a third of their blocks,
    and the client draws far fewer faces. Returns the number removed."""
    ids = [i for i, p in enumerate(m.palette) if p.partition("[")[0].endswith("_leaves")]
    leaf = np.isin(m.a, ids)
    core = (m.a > 0)
    for _ in range(depth):
        inner = core.copy()
        for axis in range(3):
            for s in (1, -1):
                inner &= np.roll(core, s, axis)
        core = inner
    gone = leaf & core
    m.a[gone] = 0
    return int(gone.sum())


SOIL = ("grass_block", "dirt", "coarse_dirt", "podzol", "moss_block", "mud", "rooted_dirt", "sand", "red_sand", "gravel", "snow_block", "stone", "andesite", "mossy_cobblestone", "dirt_path", "tuff")


def grove(m: Map, spots, maker, gap=1):
    """Plant maker(m, x, y, z, i) at each (x, z) that still has free ground and nothing above it."""
    planted = []
    for i, (x, z, *_rest) in enumerate(spots):
        y = m.ground(x, z)
        if y < 1 or m.name(x, y - 1, z) not in SOIL or any(m.get(x + a, y + h, z + b) != "air" and not mb._PLANTS.search(m.name(x + a, y + h, z + b)) and "snow" not in m.name(x + a, y + h, z + b) for a in range(-gap, gap + 1) for b in range(-gap, gap + 1) for h in (0, 2, 4)):
            continue
        maker(m, x, y, z, i)
        planted.append((x, z))
    return planted


def free_spots(m: Map, where, count, gap=6, radius=1, slope=1, clear=6, seed=0, soil=()):
    """Random free places on open ground: [(x, z), ...] at least `gap` apart, level within `radius`, with nothing
    above, and `clear` blocks away from every mark, so that doors and work places stay open. Ground counts when it is one of SOIL;
    soil = names of more blocks, for places of wool, blackstone or concrete."""
    top = m.surface()
    soft = np.array([i == 0 or bool(mb._PLANTS.search(p.partition("[")[0])) or p.startswith("snow[") for i, p in enumerate(m.palette)])[m.a]
    out, order = [], np.argsort(rand(m.gx, m.gz, seed=m.seed + seed).ravel())
    soil = np.isin(m.a, [i for i, p in enumerate(m.palette) if p.partition("[")[0] in (*SOIL, *soil)])
    good = (where & (top > 0) & np.take_along_axis(soil, np.clip(top - 1, 0, m.h - 1)[None], 0)[0]).ravel()
    for q in order:
        if len(out) >= count:
            break
        if not good[q]:
            continue
        z, x = divmod(int(q), m.w)
        if any(math.hypot(x + m.x0 - p[0], z + m.z0 - p[2]) < clear for p in m.marks.values()):
            continue
        if not (radius <= z < m.d - radius and radius <= x < m.w - radius) or any(math.hypot(x + m.x0 - a, z + m.z0 - b) < gap for a, b in out):
            continue
        area = top[z - radius:z + radius + 1, x - radius:x + radius + 1]
        y = top[z, x]
        if area.max() - area.min() > slope or area.min() < 1 or not soft[y:y + (9 if m.ceiling is None else 3), z - radius:z + radius + 1, x - radius:x + radius + 1].all():
            continue
        out.append((x + m.x0, z + m.z0))
    return out


def flower_bed(m: Map, x, z, rx, rz, flowers=("red_tulip", "oxeye_daisy", "cornflower"), rim=None, soil="moss_block", seed=0):
    """Oval bed with drifts of flowers, taller plants in the middle, and an optional rim of stones or slabs."""
    noise = value_noise(m.gx / 3, m.gz / 3, seed=m.seed + seed) * .18
    r = np.hypot((m.gx - x) / rx, (m.gz - z) / rz) + noise
    for b, a in zip(*np.nonzero(r < 1.25)):
        X, Z = a + m.x0, b + m.z0
        y = m.ground(X, Z)
        if y < 1 or m.a[y, b, a] and not mb._PLANTS.search(m.name(X, y, Z)):
            continue
        if r[b, a] < 1:
            if m.name(X, y - 1, Z) not in ("grass_block", "dirt", "moss_block", "podzol", "coarse_dirt", "mud", "rooted_dirt", soil):
                continue
            m.set(X, y - 1, Z, soil)
            kind = flowers[int((value_noise(X / 2.6, Z / 2.6, seed=m.seed + seed + 5) * .5 + .5) * .999 * len(flowers))]
            if rand(X, Z, seed=seed) < .86:
                if BLOCKS[parse(kind)[0]][0].get("half") == ["upper", "lower"]:
                    m.set(X, y, Z, f"{kind}[half=lower]")
                    m.set(X, y + 1, Z, f"{kind}[half=upper]")
                else:
                    m.set(X, y + 1, Z, "air") if mb._PLANTS.search(m.name(X, y + 1, Z)) else None
                    m.set(X, y, Z, kind)
        elif rim and rand(X, Z, seed=seed + 1) < .8:
            m.set(X, y, Z, pick(rim, X, y, Z))


def planter(m: Map, x, z, rx=3, rz=2, rim="stone_brick_slab", soil="grass_block", leaf="azalea_leaves", flowers=("oxeye_daisy", "cornflower", "short_grass"), tree=None, y=None, seed=0):
    """Raised bed on a paved floor: a rim of half height, one layer of soil, a clipped bush in the middle and flowers round it.
    tree = maker(m, x, y, z) for a small tree instead of the bush. Breaks up floors that are wider than a plaza needs to be."""
    y = m.ground(x, z) if y is None else y
    if y < 1:
        return
    for u in range(-rx, rx + 1):
        for v in range(-rz, rz + 1):
            corner = abs(u) == rx and abs(v) == rz
            if corner and min(rx, rz) > 1:
                continue
            edge = abs(u) == rx or abs(v) == rz or abs(u) == rx - 1 and abs(v) == rz - 1 and min(rx, rz) > 2
            m.set(x + u, y, z + v, rim if edge else soil)
            if not edge and (u or v):
                kind = flowers[int(rand(x + u, z + v, seed=seed) * len(flowers))]
                if rand(x + u, z + v, seed=seed + 1) < .8 and mb._PLANTS.search(kind):
                    m.set(x + u, y + 1, z + v, kind)
    if tree:
        tree(m, x, y + 1, z)
    else:
        m.set(x, y + 1, z, fam_log(leaf))
        m.blob(x, y + 1.6, z, max(1.2, rx * .5), 1.3, max(1.1, rz * .6), leaf, rough=.2, keep=True, seed=seed)


def hedge(m: Map, points, height=2, leaf="oak_leaves", base=None, accent=None):
    """Clipped hedge along a line, with an accent block (flowering leaves) here and there."""
    for x, _, z in curve([(p[0], 0, p[-1]) for p in points], .5):
        y = m.ground(x, z)
        if y > 0 and m.get(x, y, z) == "air" or mb._PLANTS.search(m.name(x, y, z)):
            for h in range(height):
                m.set(x, y + h, z, accent if accent and rand(round(x), h, round(z), seed=3) < .25 else leaf)
            if base:
                m.set(x, y - 1, z, base)


def shrub(m: Map, x, z, leaf="azalea_leaves", size=1.6, seed=0):
    """Low bush of leaves that sits on the ground: fills the gap between grass and tree crowns."""
    y = m.ground(x, z)
    if y > 0 and m.get(x, y, z) in ("air", "short_grass", "fern"):
        m.set(x, y, z, fam_log(leaf))
        m.blob(x, y + size * .35, z, size, size * .8, size, leaf, rough=.45, keep=True, seed=seed + round(x) * 3 + round(z))


def fam_log(leaf) -> str:
    """The log below a leaf block; a bush without one would hang in the air when its ground is dug away."""
    name = leaf if isinstance(leaf, str) else leaf(np.array([0]), np.array([0]), np.array([0]))[1][0]
    wood = name.partition("[")[0].removesuffix("_leaves")
    return f"{wood}_log" if f"{wood}_log" in BLOCKS else "oak_log"


def undergrowth(m: Map, where, leaves=("azalea_leaves", "oak_leaves"), share=.03, seed=0) -> int:
    """Bushes in drifts at the foot of trees and walls. where = mask of free ground; share = part of its columns that carry one."""
    drift = fbm(m.gx, m.gz, 11, 2, seed=m.seed + seed + 71)
    spots = np.argwhere(where & (drift > .05) & (rand(m.gx, m.gz, seed=m.seed + seed + 72) < share * 2.2))
    for i, (z, x) in enumerate(spots.tolist()):
        shrub(m, x + m.x0, z + m.z0, leaves[i % len(leaves)], 1.1 + (i * 7 % 5) * .28, seed=i)
    return len(spots)


def gateway(m, x, z, look="south", width=7, kind="arch", frame="stone_bricks", trim="stone_brick", wood="spruce", light="lantern", color="red", y=None):
    """Gate to walk through, as the frame of a first view: `width` blocks wide inside, 7 high. Stand it 5 to 9 blocks in front of the arrival.

    kinds: arch (stone, with a battlement), torii (Japanese: two posts, two beams), beam (timber with a small roof), pylon (dark
    posts with a line of light), tamquan (Vietnamese village or temple gate: plastered pillars, curved tile roofs, side roofs). The opening stays free, so the landmark is seen through it."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    a, high = width // 2 + 1, 7
    for side in (-1, 1):                                                       # feet reach the ground on both sides
        for o in (-1, 0, 1):
            X, _, Z = s.at(side * a, 0, o)
            for h in range(1, 12):
                if m.name(X, s.y - h, Z) not in ("air", "water"):
                    break
                m.set(X, s.y - h, Z, frame if kind in ("arch", "pylon") else fam(trim))
    if kind == "torii":
        post = beam(wood) + "[axis=y]"
        for side in (-1, 1):
            s(side * a, 0, 0, fam(trim))
            s.fill(side * a, 1, 0, side * a, high + 1, 0, post)
        s.fill(-a - 1, high - 1, 0, a + 1, high - 1, 0, fam(wood))
        for u in range(-a - 2, a + 3):
            s(u, high + 1 + (abs(u) > a + 1), 0, fam(wood))
            s(u, high + 2 + (abs(u) > a + 1), 0, f"{trim}_slab")
        s(0, high, 0, fam(wood))
        for u in (-a + 2, a - 2):
            s(u, high - 2, 0, f"{light}[hanging=true]")
    elif kind == "beam":
        for side in (-1, 1):
            for o in (-1, 1):
                s.fill(side * a, 0, o, side * a, high - 1, o, beam(wood) + "[axis=y]")
            s(side * a, 0, 0, fam(trim))
            s(side * a, high - 2, 0, f"{wood}_fence")
        for u in range(-a - 1, a + 2):
            for o in (-1, 1):
                s(u, high, o, beam(wood) + "[axis=>]")
                s(u, high + 1, o * 2, f"{wood}_stairs[facing={'!' if o > 0 else '@'}]")
                s(u, high + 1, o, fam(wood))
            s(u, high + 2, 0, f"{wood}_slab[type=double]")
            s(u, high + 2, 1, f"{wood}_stairs[facing=!]"), s(u, high + 2, -1, f"{wood}_stairs[facing=@]")
            s(u, high + 1, 0, fam(wood)), s(u, high, 0, fam(wood)), s(u, high + 3, 0, f"{wood}_slab")
        for u in (-a + 1, a - 1):
            s(u, high - 1, 0, f"{light}[hanging=true]")
    elif kind == "tamquan":
        plaster = mix(("yellow_terracotta", 5), ("smooth_sandstone", 2.4), ("mud_bricks", .7), size=2.2)
        tile = mix(("brick", 5), ("mud_brick", 1), size=1.4)

        def roofed(u1, u2, h, deep, lift=0):                                   # a hipped roof over a part of the gate
            (x1, _, z1), (x2, _, z2) = (map(round, s.at(u, 0, o)) for u, o in ((u1, -deep), (u2, deep)))
            Roof(m, s.y + h).hip(min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2), lift=lift).build(tile, "dark_oak", "dark_oak_planks", curl=True)
        for side in (-1, 1):
            for u, tall in ((a, high), (a + 1, high), (a + 3, 4)):
                s.fill(side * u, 0, -1, side * u, tall, 1, plaster)
                for o in (-1, 0, 1):
                    s(side * u, 0, o, frame)
            s.fill(side * (a + 2), 0, 0, side * (a + 2), 4, 0, plaster)           # the small side gate is walled up, as in old villages
            s(side * (a + 2), 2, 0, f"{color}_stained_glass"), s(side * (a + 2), 0, 0, frame)
            for h in (2, 3, 4, 5):                                             # a red board with a line of writing on each pillar
                s(side * a, h, 2, "red_terracotta" if h % 3 else "gold_block")
            s(side * (a - 1), high - 1, 0, f"{light}[hanging=true]")
            roofed(side * (a + 3) - 1, side * (a + 3) + 1, 5, 2)            # its eaves stay out of the opening
        for u in range(-a - 1, a + 2):
            for o in (-1, 0, 1):
                s(u, high, o, "stripped_mangrove_log[axis=>]" if o else plaster)
                s(u, high + 1, o, plaster if abs(u) > 2 or o != 1 else "red_terracotta" if abs(u) == 2 else "gold_block")
        roofed(-a - 2, a + 2, high + 2, 2)
        for u in range(-2, 3):
            for o in (-1, 0, 1):
                s(u, high + 3, o, plaster), s(u, high + 4, o, plaster if abs(u) == 2 or o == 0 else "stripped_mangrove_log[axis=y]" if abs(u) == 1 else "ochre_froglight")
        roofed(-4, 4, high + 5, 2)
    elif kind == "pylon":
        for side in (-1, 1):
            s.fill(side * a, 0, 0, side * a, high + 2, 0, frame)
            s.fill(side * (a + 1), 0, 0, side * (a + 1), high + 3, 0, frame)
            for h in range(2, high + 2):
                s(side * a, h, 0, f"{color}_stained_glass" if h % 3 else "sea_lantern")
        s.fill(-a - 1, high + 1, 0, a + 1, high + 1, 0, frame)
        for u in range(-a + 1, a):
            s(u, high + 1, 0, "sea_lantern" if u % 4 == 0 else f"{color}_stained_glass"), s(u, high + 2, 0, f"{trim}_slab")
    else:
        for side in (-1, 1):
            s.fill(side * a, 0, -1, side * (a + 1), high, 1, frame)
            s(side * (a + 1), high + 1, 0, fam(trim)), s(side * (a + 1), high + 2, 0, light)
            for h in (2, 3, 4):
                s(side * a, h, 2, f"{color}_wool")
        for u in range(-a - 1, a + 2):
            for o in (-1, 0, 1):
                s(u, high, o, frame), s(u, high + 1, o, frame if u % 2 == 0 or abs(u) > a else f"{trim}_slab") if abs(u) <= a else None
            if abs(u) in (a - 1, a - 2):
                for o in (-1, 0, 1):
                    s(u, high - 1, o, f"{trim}_stairs[half=top,facing={'>' if u > 0 else '<'}]")
        s(-a + 3, high - 1, 0, f"{light}[hanging=true]"), s(a - 3, high - 1, 0, f"{light}[hanging=true]")


def fence_line(m: Map, points, block="oak_fence", post=None, gap=4, gates=()):
    """Fence that follows the ground through straight pieces; `gates` = [(x, z), ...] stay open."""
    last, n = None, 0
    pts = [(p[0], p[-1]) for p in points]
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        count = int(max(abs(x2 - x1), abs(z2 - z1)))
        for k in range(count + 1):
            x, z = round(x1 + (x2 - x1) * k / max(1, count)), round(z1 + (z2 - z1) * k / max(1, count))
            if (x, z) == last:
                continue
            path = [(x, z)] if last is None or x == last[0] or z == last[1] else [(x, last[1]), (x, z)]
            for a, b in path:
                y = m.ground(a, b)
                if y > 0 and not any(math.hypot(a - g[0], b - g[1]) < 1.6 for g in gates) and (m.get(a, y, b) == "air" or mb._PLANTS.search(m.name(a, y, b)) or "snow" in m.name(a, y, b)):
                    m.set(a, y, b, post if post and n % gap == 0 else block)
                    m.set(a, y + 1, b, "air") if mb._PLANTS.search(m.name(a, y + 1, b)) else None
                n += 1
            last = (x, z)


# ================================================================== rock and water
def pond(m: Map, x, z, rx, rz, depth=3, bed=None, rim=None, level=None, plants=True, seed=0):
    """Pool with an uneven, sealed bank. Returns (mask of the water, height of the water block)."""
    bed = bed or mix(("sand", 2), ("gravel", 1), ("clay", 1))
    rim = rim or mix(("stone", 2), ("mossy_cobblestone", 2), ("andesite", 1), ("moss_block", 2))
    n = value_noise(m.gx / 5, m.gz / 5, seed=m.seed + seed + 60) * .16
    r = np.hypot((m.gx - x) / rx, (m.gz - z) / rz) + n
    top = m.surface()
    level = level if level is not None else int(np.median(top[r < 1])) - 1
    for ring, (lo, hi) in (("rim", (1, 1 + 1.7 / min(rx, rz))), ("water", (0, 1))):
        hz, hx = np.nonzero((r >= lo) & (r < hi) & (top > 0))
        wx, wz = hx + m.x0, hz + m.z0
        for k in range(1, 12):
            m.paint(np.full(len(wx), level + k), wz, wx, "air")
        if ring == "rim":
            for k in range(depth + 2):
                m.paint(np.full(len(wx), level - k), wz, wx, rim)
        else:
            d = np.maximum(1, np.round(depth * np.sqrt(1 - np.clip(r[hz, hx], 0, 1)) + .3)).astype(int)
            for k in range(depth + 3):
                m.paint(np.full(len(wx), level - k), wz, wx, bed)
                sel = d > k
                m.paint(np.full(sel.sum(), level - k), wz[sel], wx[sel], "water")
            if plants:
                plant_water(m, r < 1, level, seed=seed)
    return r < 1, level


def plant_water(m: Map, mask, level, density=.22, lilies=.05, seed=0):
    """Seagrass, kelp and lily pads in still water whose surface block is at `level`."""
    for b, a in zip(*np.nonzero(mask)):
        x, z = a + m.x0, b + m.z0
        if not 0 < level < m.h - 1 or m.get(x, level, z) != "water[level=0]":
            continue
        u, deep = rand(x, z, seed=m.seed + seed), 0
        while level - deep > 0 and m.get(x, level - deep, z) == "water[level=0]":
            deep += 1
        if u < density:
            if deep >= 3 and u < density * .3:
                m.set(x, level - deep + 1, z, "tall_seagrass[half=lower]")
                m.set(x, level - deep + 2, z, "tall_seagrass[half=upper]")
            else:
                m.set(x, level - deep + 1, z, "seagrass")
        elif u > 1 - lilies:
            m.set(x, level + 1, z, "lily_pad", keep=True)


def stream(m: Map, points, width=3, bed=None, bank=None, within=None, fall=0, seed=0):
    """Brook along points [(x, y, z), ...] with y = height of the water surface block, falling step by step.

    Every change of level becomes a small fall, banks are sealed, and banks grow a rough rim. Points must not climb.
    within = mask of the island: water that reaches its rim falls `fall` blocks, or onto whatever is below (an islet with a
    basin). Returns the mask of its columns."""
    bed = bed or mix(("gravel", 2), ("stone", 1), ("sand", 1), ("mossy_cobblestone", 1), size=2)
    bank = bank or mix(("stone", 2), ("mossy_cobblestone", 2), ("moss_block", 2), ("andesite", 1), size=2)
    line = curve(points, .4)
    level = np.minimum.accumulate(np.round(line[:, 1])).astype(int)
    best, height = np.full((m.d, m.w), 1e9), np.zeros((m.d, m.w), int)
    for (x, _, z), y in zip(line, level):
        d = np.hypot(m.gx - x, m.gz - z)
        near = d < best - .15
        best[near], height[near] = d[near], y
    best = best + value_noise(m.gx / 3, m.gz / 3, seed=m.seed + seed) * .5
    wet = best <= width / 2
    side = (best <= width / 2 + 1.6) & ~wet & (m.surface() > 0)
    if within is not None:
        wet, side = wet & within, side & within
    for b, a in zip(*np.nonzero(side)):
        y = height[b, a]
        near = [height[b + dz, a + dx] for dx, dz in DIRS.values() if 0 <= b + dz < m.d and 0 <= a + dx < m.w and wet[b + dz, a + dx]]
        y = max([y, *near])
        x, z = a + m.x0, b + m.z0
        for h in range(y - 2, y + 1):
            m.set(x, h, z, bank)
        for h in range(y + 1, y + 6):
            if m.name(x, h, z) in ("grass_block", "dirt", "stone", "andesite", "moss_block", "coarse_dirt", "tuff", "snow_block") or mb._PLANTS.search(m.name(x, h, z)):
                m.set(x, h, z, "air") if best[b, a] < width / 2 + .9 else None
    for b, a in zip(*np.nonzero(wet)):
        x, z, y = a + m.x0, b + m.z0, int(height[b, a])
        for h in range(y + 1, y + 7):
            m.set(x, h, z, "air")
        m.set(x, y, z, "water")
        deep = 2 if best[b, a] < width / 2 - 1 else 1
        for h in range(1, deep):
            m.set(x, y - h, z, "water")
        for h in range(deep, deep + 3):
            m.set(x, y - h, z, bed if h == deep and m.get(x, y - h - 1, z) != "air" else bank)
    for b, a in zip(*np.nonzero(wet)):                                        # falls between levels, sealed sides
        x, z, y = a + m.x0, b + m.z0, int(height[b, a])
        for dx, dz in DIRS.values():
            if not (0 <= b + dz < m.d and 0 <= a + dx < m.w):
                continue
            if wet[b + dz, a + dx] and height[b + dz, a + dx] < y:
                low = int(height[b + dz, a + dx])
                for h in range(low + 1, y + 1):
                    m.set(x + dx, h, z + dz, "water[level=8]" if h < y else "water[level=1]")
            elif fall and within is not None and not within[b + dz, a + dx]:
                for h in range(fall):
                    if y - h < 1 or m.get(x + dx, y - h, z + dz) not in ("air", "water[level=8]"):
                        break
                    m.set(x + dx, y - h, z + dz, "water[level=8]" if h else "water[level=1]")
            else:
                for h in (y, y - 1):
                    if m.get(x + dx, h, z + dz) == "air" and not wet[b + dz, a + dx]:
                        m.set(x + dx, h, z + dz, bank)
    return wet


def seal_water(m: Map, block="stone", rounds=3) -> int:
    """Close every place where still water could run out sideways or down. Run it after the last pond, stream and cave."""
    done = 0
    for _ in range(rounds):
        still, air = (v[m.a] for v in m._water())                              # plants and snow count as open: water washes them away
        gaps = np.zeros_like(air)
        gaps[:-1] |= air[:-1] & still[1:]
        gaps[:, :-1] |= air[:, :-1] & still[:, 1:]
        gaps[:, 1:] |= air[:, 1:] & still[:, :-1]
        gaps[:, :, :-1] |= air[:, :, :-1] & still[:, :, 1:]
        gaps[:, :, 1:] |= air[:, :, 1:] & still[:, :, :-1]
        y, z, x = np.nonzero(gaps)
        if not len(y):
            break
        m.paint(y, z + m.z0, x + m.x0, block)
        done += len(y)
    return done


def tidy(m: Map, rounds=3) -> int:
    """Take away what lost its hold while other things were built: plants, snow, candles and carpets over air, and tall plants with
    one half. Run it after sweep() and melt(), before finish()."""
    states = [parse(p) for p in m.palette]
    plant = np.array([bool(mb._PLANTS.search(n)) and not re.search(r"potted|vine|lichen|lily_pad|hanging|kelp|seagrass|coral|spore|propagule|bamboo|cane", n) for n, _ in states])
    loose = np.array([n == "snow" or n.endswith("carpet") or "candle" in n and "cake" not in n for n, _ in states])
    full = np.array([is_full(n) or n == "farmland" for n, _ in states])
    lower, upper = (np.array([q.get("half") == h and BLOCKS[n][0].get("half") == ["upper", "lower"] for n, q in states]) for h in ("lower", "upper"))
    count = 0
    for _ in range(rounds):
        under, above = np.zeros_like(m.a), np.zeros_like(m.a)
        under[1:], above[:-1] = m.a[:-1], m.a[1:]
        gone = plant[m.a] & ~upper[m.a] & ~full[under] | loose[m.a] & (under == 0) | lower[m.a] & ~upper[above] | upper[m.a] & ~lower[under]
        if not gone.any():
            break
        count += int(gone.sum())
        m.a[gone] = 0
    return count


def firm_ground(m: Map, table=None) -> int:
    """Give sand and gravel that hangs over air a solid floor: the lowest grain becomes stone of the same colour."""
    table = table or {"sand": "sandstone", "red_sand": "red_sandstone", "gravel": "andesite"}
    done, below = 0, np.zeros_like(m.a, bool)
    below[1:] = m.a[:-1] == 0
    for name, solid in table.items():
        y, z, x = np.nonzero(below & np.isin(m.a, [i for i, p in enumerate(m.palette) if p.partition("[")[0] == name]))
        m.paint(y, z + m.z0, x + m.x0, solid)
        done += len(y)
    return done


def waterfall(m: Map, x, z, look, top, bottom, width=3, rock=None):
    """Curtain of falling water in front of a rock wall at x, z, falling on the `look` side, from block height top down to
    just above `bottom` (the surface of the pool below, which must exist). A cave can hide behind it: see hollow()."""
    rock = rock or mix(("stone", 3), ("mossy_cobblestone", 1), ("andesite", 1))
    s, half = Side(m, x, 0, z, look), width // 2
    for u in range(-half - 1, half + 2):
        side = abs(u) > half
        for h in range(bottom, top + 1):
            s(u, h, -1, rock)
            s(u, h, 0, rock if side else "water[level=8]" if h > bottom else "water")
        if not side:
            s(u, top, -1, "water")
            s(u, top, -2, rock)
            s(u, top - 1, -1, rock)
            s(u, top + 1, -2, "moss_block")
        else:
            s(u, top + 1, 0, "moss_carpet")
            s(u, top, -1, rock)
            s(u, top + 1, -1, "moss_block")


def hollow(m: Map, points, radius, floor="stone", light="lantern", seed=0):
    """Dig a walkable cave along points (feet height): flat floor, rough ceiling, a lantern every seven blocks."""
    line = curve(points)
    for k, (x, y, z) in enumerate(line):
        r = radius * (1 + .2 * math.sin(k * .7 + seed))
        ys, zs, xs = np.mgrid[round(y):math.ceil(y + r * 1.4) + 1, math.floor(z - r):math.ceil(z + r) + 1, math.floor(x - r):math.ceil(x + r) + 1]
        hit = np.sqrt(((xs - x) / r) ** 2 + ((zs - z) / r) ** 2 + ((ys - y) / (r * 1.35)) ** 2) <= 1
        m.paint(ys[hit], zs[hit], xs[hit], "air")
        flat = hit[0]
        m.paint(np.full(flat.sum(), round(y) - 1), zs[0][flat], xs[0][flat], floor)
    for x, y, z in line[4::12]:
        hang_lamp(m, round(x), round(y), round(z), light, low=2)


def boulders(m: Map, x, z, size=2.0, count=4, block=None, seed=0):
    """Group of half-buried rocks: one large, the others leaning around it, with moss on the shaded side."""
    rng = np.random.default_rng(abs(m.seed * 17 + seed * 7 + round(x) * 3 + round(z)))
    block = block or mix(("stone", 3), ("andesite", 2), ("mossy_cobblestone", 2), ("moss_block", 1), size=2)
    for k in range(count):
        r = size * (1 if k == 0 else rng.uniform(.35, .65))
        a = k * 2.2 + rng.uniform(-.4, .4)
        px, pz = (x, z) if k == 0 else (x + math.cos(a) * size * 1.35, z + math.sin(a) * size * 1.35)
        y = m.ground(px, pz)
        if y > 0:
            m.blob(px, y + r * .1, pz, r * rng.uniform(.9, 1.3), r * rng.uniform(.7, 1), r * rng.uniform(.9, 1.3), block, rough=.4, seed=seed + k)


def spire(m: Map, x, y, z, height, radius, block, lean=(0, 0)):
    """Tapering rock or ice needle with smaller ones around its foot."""
    for dx, dz, h, r in ((0, 0, 1, 1), (radius, radius * .6, .55, .62), (-radius * .9, radius * .7, .42, .55), (radius * .2, -radius, .5, .6)):
        m.tube([(x + dx, y - 3, z + dz), (x + dx * 1.3 + lean[0] * h * .4, y + height * h * .5, z + dz * 1.3 + lean[1] * h * .4), (x + dx * 1.6 + lean[0] * h, y + height * h, z + dz * 1.6 + lean[1] * h)], (radius * r, .4), block)


def islet(m: Map, x, y, z, r, top="grass_block", soil="dirt", rock=None, depth=None, basin=False, seed=0):
    """Small floating rock with its surface block at y. basin = a pond that can catch a waterfall from above."""
    rock = rock or mix(("stone", 4), ("andesite", 1), ("mossy_cobblestone", 1))
    depth = depth or r * 1.7
    d = np.hypot(m.gx - x, m.gz - z) * (1 + .25 * value_noise(m.gx / 4, m.gz / 4, seed=m.seed + seed)) / r
    for b, a in zip(*np.nonzero(d < 1)):
        low = depth * (1 - d[b, a]) ** .8 * (1 + .3 * value_noise(a / 2, b / 2, seed=m.seed + seed + 1)) + 1.5
        X, Z = a + m.x0, b + m.z0
        for k in range(int(low) + 1):
            m.set(X, y - k, Z, top if k == 0 else soil if k < 2 and low > 3 else rock)
    if basin:
        pond(m, x, z, r * .55, r * .55, depth=2, level=y, seed=seed)


def shore(m: Map, water_level, near=None, plants=(("sugar_cane", 3), ("short_grass", 3), ("bush", 1)), sand=None, seed=0):
    """Soften the edge between land and still water: sand and gravel patches, reeds, stones in the shallows."""
    sand = sand or mix(("sand", 3), ("gravel", 2), ("clay", 1), ("mud", 1), size=2.5)
    wet = m.a[water_level] == m.id("water")
    if near is not None:
        wet &= near
    ring = np.zeros_like(wet)
    for axis in (0, 1):
        for s in (1, -1):
            ring |= np.roll(wet, s, axis)
    ring &= ~wet
    weights = np.cumsum([w for _, w in plants], dtype=float) / sum(w for _, w in plants)
    for b, a in zip(*np.nonzero(ring)):
        x, z = a + m.x0, b + m.z0
        y = m.ground(x, z)
        if y != water_level + 1 or m.name(x, y - 1, z) not in ("grass_block", "dirt", "sand", "moss_block", "stone", "mossy_cobblestone", "andesite", "coarse_dirt") or m.a[y, b, a]:
            continue
        n = value_noise(x / 3, z / 3, seed=m.seed + seed)
        if n > .1:
            m.set(x, y - 1, z, pick(sand, x, y, z) if m.a[y - 2, b, a] else "clay")
        if rand(x, z, seed=m.seed + seed) < .45 and n > -.2:
            kind = plants[int(np.searchsorted(weights, rand(z, x, seed=seed)))][0]
            for h in range(2 + int(rand(x, z, seed=seed + 1) * 2) if kind == "sugar_cane" else 1):
                if kind != "sugar_cane" or m.name(x, y - 1, z) in ("sand", "grass_block", "dirt", "moss_block", "mud", "coarse_dirt"):
                    m.set(x, y + h, z, kind)


# ================================================================== props: prop(m, x, z, look, ...), y is measured when omitted
def spot(m, x, z, look, y=None, style=None, seed=0, **words):
    y = m.ground(x, z) if y is None else y
    if y < 1:
        return None
    s = style_of(style or "harvest")
    return Side(m, x, y, z, look, {**_words(s, np.random.default_rng(abs(m.seed + seed + round(x) * 7 + round(z) * 3))), **words})


def lamp_post(m, x, z, look="south", kind="arm", post="oak_fence", light="lantern", base="stone_brick_wall", height=4, y=None):
    """kinds: arm (one lantern on a bracket), double, top, shrine (stone lantern), brazier, hook (chain)."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    if kind == "shrine":
        for h, b in enumerate(("chiseled_stone_bricks", base, "polished_andesite")):
            s(0, h, 0, b)
        s(0, 3, 0, light if light != "lantern" else "sea_lantern")
        for u, o, f in ((1, 0, ">"), (-1, 0, "<"), (0, 1, "@"), (0, -1, "!")):
            s(u, 3, o, f"spruce_trapdoor[open=true,facing={f}]")
        s(0, 4, 0, "stone_brick_slab")
        return
    if kind == "brazier":
        s(0, 0, 0, base)
        s(0, 1, 0, base)
        s(0, 2, 0, "soul_campfire" if "soul" in light else "campfire")
        for u, o, f in ((1, 0, ">"), (-1, 0, "<"), (0, 1, "@"), (0, -1, "!")):
            s(u, 2, o, f"iron_trapdoor[open=true,facing={f}]")
        return
    s(0, 0, 0, base)
    for h in range(1, height):
        s(0, h, 0, post)
    if kind == "top":
        s(0, height, 0, light)
        return
    s(0, height, 0, post)
    for o in (1, -1) if kind == "double" else (1,):
        s(0, height, o, post)
        if kind == "hook":
            s(0, height - 1, o, "iron_chain")
        s(0, height - 1 - (kind == "hook"), o, f"{light}[hanging=true]")


def bench(m, x, z, look="south", wood="spruce", length=3, y=None, back=False):
    """Seat that looks towards `look`; back adds a rail and flower pots."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    half = length // 2
    for u in range(-half, length - half):
        s(u, 0, 0, f"{wood}_stairs[facing=!]")
        if back:
            s(u, 0, -1, f"{wood}_trapdoor[open=true,facing=!]")
    s(-half - 1, 0, 0, f"{wood}_trapdoor[open=true,facing=<]")
    s(length - half, 0, 0, f"{wood}_trapdoor[open=true,facing=>]")


def picnic(m, x, z, look="south", wood="spruce", y=None, food=("cake", "candle[candles=2,lit=true]")):
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-1, 0, 1):
        s(u, 0, 0, f"{wood}_slab[type=top]")
        s(u, 0, 1, f"{wood}_stairs[facing=@]")
        s(u, 0, -1, f"{wood}_stairs[facing=!]")
    s(-1, 1, 0, food[0])
    s(1, 1, 0, food[1])


def well(m, x, z, look="south", style="harvest", y=None):
    s = spot(m, x, z, look, y, style)
    if not s:
        return
    base = style_of(style).base
    for u in (-2, -1, 0, 1, 2):
        for o in (-2, -1, 0, 1, 2):
            if abs(u) == 2 and abs(o) == 2:
                continue
            s(u, -1, o, base)
            if max(abs(u), abs(o)) == 2:
                continue
            s.fill(u, -3, o, u, -1, o, base)
            s(u, 0, o, "{k}_slab[type=top]" if abs(u) + abs(o) == 2 else "{k}_wall" if u or o else "water")
    s(0, -1, 0, "water")
    for u in (-1, 1):
        for o in (-1, 1):
            s(u, 0, o, base)
        for h in (1, 2):
            s(u, h, 0, "{w}_fence")
        for o in (-1, 0, 1):
            s(u, 3, o, "{w}_slab[type=top]" if o == 0 else "{t}_stairs[facing=%s]" % ("!" if o > 0 else "@"))
    for o in (-1, 0, 1):
        s(0, 3, o, "{f}[axis=>]" if o == 0 else "{t}_stairs[facing=%s]" % ("!" if o > 0 else "@"))
    for u in (-1, 0, 1):
        s(u, 4, 0, "{t}_slab")
    s(0, 2, 0, "iron_chain")
    s(0, 1, 0, "{l}[hanging=true]")


def cart(m, x, z, look="south", wood="spruce", load="hay_block", y=None):
    """Two-wheeled hand cart, shafts towards `look`. load = block, or a list of small things."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for o in (-1, 0, 1):
        for u in (-1, 0, 1):
            s(u, 1, o, f"{wood}_slab")
    for u, f in ((-2, "<"), (2, ">")):
        s(u, 0, 0, f"{wood}_trapdoor[open=true,facing={f}]")
        s(u, 1, 0, f"dark_oak_trapdoor[open=true,facing={f}]")
    s(0, 0, -1, f"{wood}_fence")
    s(0, 0, 0, f"{beam(wood)}[axis=>]")
    for u in (-1, 1):
        s(u, 0, 0, f"{beam(wood)}[axis=>]")
    s(0, 0, 2, f"{wood}_stairs[facing=!]")
    goods = [load] * 5 if isinstance(load, str) else list(load)
    for (u, o), g in zip(((0, 0), (-1, 0), (1, 0), (0, -1), (-1, -1)), goods):
        if g:
            s(u, 1, o, g)
    s(0, 2, 0, goods[0])


GOODS = {"fruit": ("melon", "potted_azalea_bush", "honeycomb_block", "composter[level=8]"), "fish": ("cyan_glazed_terracotta", "sponge", "barrel[facing=up]", "water_cauldron[level=3]"), "flowers": ("potted_pink_tulip", "potted_allium", "flowering_azalea", "potted_cherry_sapling"),
         "bread": ("cake", "hay_block", "decorated_pot", "honeycomb_block"), "harvest": ("pumpkin", "hay_block", "jack_o_lantern[facing=@]", "potted_red_mushroom"), "tools": ("grindstone[face=floor,facing=@]", "anvil[facing=>]", "smithing_table", "lantern"),
         "potions": ("brewing_stand[has_bottle_0=true,has_bottle_2=true]", "potted_red_mushroom", "purple_candle[candles=3,lit=true]", "decorated_pot"), "gifts": ("red_wool", "lime_wool", "light_blue_wool", "white_wool"), "cloth": ("loom[facing=@]", "pink_wool", "cyan_wool", "yellow_wool"),
         "street food": ("water_cauldron[level=3]", "smoker[facing=@,lit=true]", "cake", "composter[level=8]"), "lamps": ("lantern", "sea_lantern", "candle[candles=4,lit=true]", "soul_lantern")}
ITEMS = {"fruit": ("melon_slice", "apple", "glow_berries"), "fish": ("cod", "tropical_fish", "salmon"), "flowers": ("poppy", "blue_orchid", "honey_bottle"), "bread": ("bread", "cookie", "pumpkin_pie"), "harvest": ("carrot", "wheat", "beetroot"), "tools": ("iron_ingot", "iron_axe", "shears"),
         "potions": ("potion", "glass_bottle", "sugar"), "gifts": ("cookie", "snowball", "bell"), "cloth": ("string", "white_dye", "red_dye"), "street food": ("rabbit_stew", "bread", "cooked_chicken"), "lamps": ("glowstone_dust", "honeycomb", "flint_and_steel")}


def market_stall(m, x, z, look="south", color="red", second="white", goods="fruit", wood="spruce", roof="gable", sign=None, width=5, y=None):
    """Stall five wide, three deep. roof: gable, slope, flat. goods = a key of GOODS. The keeper stands behind the counter."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    half = width // 2
    things, items = GOODS[goods], ITEMS[goods]
    for u in range(-half - 1, half + 2):
        for o in (-2, -1, 0, 1, 2):
            for h in range(0, 6):
                if s.get(u, h, o) != "air":
                    s(u, h, o, "air")
    for u in (-half, half):
        for h in range(0, 4 if roof != "slope" else 5):
            s(u, h, -1, f"{wood}_fence")
        for h in range(0, 3):
            s(u, h, 1, f"{wood}_fence")
        s(u, 0, 1, f"{beam(wood)}[axis=y]")
    for u in range(-half + 1, half):
        s(u, 0, 1, "barrel[facing=@]" if u % 2 else f"{wood}_stairs[half=top,facing=!]")
        s(u, 1, 1, things[(u + half) % len(things)])
        s(u, 0, 2, f"{wood}_trapdoor[open=true,facing=@]") if u % 2 == 0 else None
    s(-half + 1, 0, -1, "chest[facing=@]")
    s(half - 1, 0, -1, "barrel[facing=up]")
    s(half - 1, 1, -1, f"{wood}_shelf[facing=@]", data=shelf_data(*items))
    for u in range(-half - 1, half + 2):
        c = color if (u + half) % 2 else second
        if roof == "slope":
            for o, h in ((-1, 5), (0, 4), (1, 4), (2, 3)):
                s(u, h, o, f"{c}_wool")
        elif roof == "flat":
            for o in (-2, -1, 0, 1, 2):
                s(u, 4 if abs(o) < 2 else 3, o, f"{c}_wool")
            for uu in (-half, half):
                s(uu, 3, 1, f"{wood}_fence")
        else:
            for o, h in ((-2, 3), (-1, 4), (0, 5), (1, 4), (2, 3)):
                s(u, h, o, f"{c}_wool")
            for uu in (-half, half):
                s(uu, 3, 1, f"{wood}_fence")
                s(uu, 4, 0, f"{wood}_fence")
    s(0, 4 if roof == "gable" else 3, 0, "lantern[hanging=true]")
    if sign:
        s(0, 2, 2, f"{wood}_hanging_sign[rotation=@,attached=false]", data=sign_text("", *([sign] if isinstance(sign, str) else sign)))


def signpost(m, x, z, look="south", texts=("Spawn",), wood="spruce", y=None):
    """Post with up to four pointed boards; each text can start with < or > to point left or right."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    s(0, 0, 0, "cobblestone_wall")
    for k, t in enumerate(texts[:4]):
        h = 1 + len(texts[:4]) - 1 - k
        s(0, h, 0, f"{beam(wood)}[axis=y]")
        s(0, h, 1, f"{wood}_wall_sign[facing=@]", data=sign_text("", t.replace("<", "← ") if t.startswith("<") else t[1:] + " →" if t.startswith(">") else t))
    s(0, 1 + len(texts[:4]), 0, "lantern")


def sign_lines(text: str, width=15, most=3) -> list[str]:
    """A name spread over the lines of a sign: broken between words, and with an ellipsis when it is too long even so."""
    rows = [""]
    for word in text.split():
        if rows[-1] and len(rows[-1]) + 1 + len(word) > width:
            rows.append("")
        rows[-1] = f"{rows[-1]} {word}".strip()
    if len(rows) > most:
        rows = [*rows[:most - 1], " ".join(rows[most - 1:])]
    return [r if len(r) <= width else r[:width - 1].rstrip() + "…" for r in rows]


def notice_board(m, x, z, look="south", title="News", lines=((),), wood="spruce", roof="dark_oak", y=None, run=""):
    """Roofed board for rules or news: a title sign and up to six text signs. run: the command of whoever touches one of them."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-2, 2):
        for h in range(4):
            s(u, h, 0, f"{beam(wood)}[axis=y]")
    for u in (-1, 0, 1):
        for h in (1, 2, 3):
            s(u, h, 0, fam(wood))
        s(u, 0, 0, f"{wood}_fence")
    for u in range(-3, 4):
        s(u, 4, 0, fam(roof))
        s(u, 4, 1, f"{roof}_stairs[facing=!]")
        s(u, 4, -1, f"{roof}_stairs[facing=@]")
        s(u, 5, 0, f"{roof}_slab")
    s(0, 3, 1, f"{wood}_wall_sign[facing=@]", data=sign_text(*([""] * (len(sign_lines(title)) < 3)), *sign_lines(title), color="orange", glow=True, run=run))
    for k, text in enumerate(lines[:6]):
        s((-1, 0, 1)[k % 3], 2 - k // 3, 1, f"{wood}_wall_sign[facing=@]", data=sign_text(*text, run=run))
    for u in (-2, 2):
        s(u, 3, 1, "lantern[hanging=true]")


def flagpole(m, x, z, look="south", colors=("red", "white"), height=9, wood="spruce", y=None):
    """Tall pole with a rippling wool flag."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    s(0, 0, 0, "polished_andesite")
    for h in range(1, height):
        s(0, h, 0, f"{wood}_fence")
    s(0, height, 0, "lantern")
    for u in range(1, 6):
        for h in range(3):
            s(u, height - 1 - h - (u > 3), round(math.sin(u * 1.3) * .8), f"{colors[h % len(colors)]}_wool") if u < 5 or h != 1 else None


def banner_row(m, points, color="red", layers=(), post="spruce_fence", height=4, look="south"):
    """Banner poles at each (x, z). layers as in banner_data()."""
    for x, z in points:
        s = spot(m, x, z, look)
        if s:
            s(0, 0, 0, "polished_andesite")
            for h in range(1, height):
                s(0, h, 0, post)
            s(0, height, 0, fam(post.removesuffix("_fence")) if post.endswith("_fence") else post)
            s(0, height, 1, f"{color}_wall_banner[facing=@]", data=banner_data(*layers) if layers else None)
            s(0, height + 1, 0, "lantern")


def string_lights(m, x1, z1, x2, z2, y, light="lantern", every=3, chain="iron_chain"):
    """Chain with hanging lanterns between two supports on one axis, sagging by one block."""
    along = "x" if abs(x2 - x1) >= abs(z2 - z1) else "z"
    n = abs(x2 - x1) if along == "x" else abs(z2 - z1)
    for k in range(1, n):
        x, z = (min(x1, x2) + k, z1) if along == "x" else (x1, min(z1, z2) + k)
        sag = 1 if n >= 8 and n * .25 < k < n * .75 else 0
        if m.get(x, y - sag, z) == "air":
            m.set(x, y - sag, z, f"{chain}[axis={along}]")
            if k % every == every // 2 + 1 and m.get(x, y - sag - 1, z) == "air":
                m.set(x, y - sag - 1, z, f"{light}[hanging=true]")


def campfire_ring(m, x, z, seats="stripped_spruce_log", radius=3, y=None, soul=False):
    y = m.ground(x, z) if y is None else y
    if y < 1:
        return
    m.disc(x, y - 1, z, 1.5, mix(("cobblestone", 2), ("gravel", 1), ("coarse_dirt", 1)))
    m.set(x, y, z, "soul_campfire" if soul else "campfire")
    for d, (dx, dz) in DIRS.items():
        for k in (-1, 0, 1):
            px, pz = x + dx * radius + (k if dz else 0), z + dz * radius + (k if dx else 0)
            g = m.ground(px, pz)
            if abs(g - y) < 2 and (k or d in ("north", "south")):
                m.set(px, g, pz, f"{seats}[axis={'x' if dz else 'z'}]" if d in ("north", "south") or k < 1 else "barrel[facing=up]")


def woodpile(m, x, z, look="south", log="spruce_log", length=4, height=3, y=None):
    s = spot(m, x, z, look, y)
    if not s:
        return
    for h in range(height):
        for u in range(length - h):
            s(u, h, 0, f"{log}[axis=@]")
    s(length, 0, 0, "oak_log[axis=y]")
    s(-1, 0, 0, "stripped_oak_log[axis=y]")


def hay_stack(m, x, z, y=None):
    y = m.ground(x, z) if y is None else y
    if y > 0:
        for dx, dz, h, a in ((0, 0, 2, "y"), (1, 0, 1, "x"), (0, 1, 1, "z"), (-1, 0, 1, "y")):
            for k in range(h):
                m.set(x + dx, y + k, z + dz, f"hay_block[axis={a}]")


def crates(m, x, z, look="south", kinds=("barrel[facing=up]", "barrel[facing=@]", "composter[level=8]", "chest[facing=@]"), y=None, top="lantern"):
    s = spot(m, x, z, look, y)
    if not s:
        return
    s(0, 0, 0, kinds[0])
    s(1, 0, 0, kinds[1 % len(kinds)])
    s(0, 0, 1, kinds[2 % len(kinds)])
    s(0, 1, 0, kinds[3 % len(kinds)])
    s(1, 1, 0, top)


def laundry(m, x, z, look="south", colors=("white", "light_blue", "pink"), y=None):
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-3, 3):
        for h in range(3):
            s(u, h, 0, "spruce_fence")
    for u in range(-2, 3):
        s(u, 2, 0, "iron_chain[axis=>]")
    for u, c in zip((-2, 0, 1), colors):
        s(u, 1, 0, f"{c}_wool")


def beehives(m, x, z, look="south", count=3, wood="oak", y=None):
    s = spot(m, x, z, look, y)
    if not s:
        return
    for k in range(count):
        s(k * 2, 0, 0, f"{wood}_fence")
        s(k * 2, 1, 0, "beehive[facing=@,honey_level=5]" if k % 2 == 0 else "bee_nest[facing=@,honey_level=5]")
        s(k * 2, 2, 0, f"{wood}_slab")
        s(k * 2 + 1, 0, 0, "potted_azalea_bush") if k < count - 1 else None


def pergola(m, x, z, look="south", length=8, width=3, wood="spruce", leaf=None, y=None):
    """Row of arches with climbing plants; one can walk through it."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    leaf = leaf or mix(("flowering_azalea_leaves", 2), ("azalea_leaves", 2), size=2)
    half = width // 2 + 1
    for o in range(0, length + 1):
        for u in (-half, half):
            if o % 4 == 0:
                g = m.ground(*(s.at(u, 0, -o)[0], s.at(u, 0, -o)[2]))
                for h in range(min(0, g - s.y) if g > 0 else 0, 4):
                    s(u, h, -o, f"{beam(wood)}[axis=y]")
            s(u, 4, -o, f"{beam(wood)}[axis=@]")
        if o % 2 == 0:
            for u in range(-half - 1, half + 2):
                s(u, 5, -o, f"{wood}_slab")
        for u in range(-half, half + 1):
            X, Y, Z = s.at(u, 5, -o)
            if value_noise(X / 2.2, Z / 2.2, seed=m.seed) > 0 and o % 2:
                m.set(X, Y, Z, pick(leaf, X, Y, Z))
                if abs(u) == half and o % 4:
                    m.set(X, Y - 2, Z, pick(leaf, X, Y - 2, Z)) if rand(X, Z) < .5 else None
        if o % 4 == 2:
            s(0, 4, -o, "lantern[hanging=true]")


def tent(m, x, z, look="south", color="red", second="white", y=None):
    s = spot(m, x, z, look, y)
    if not s:
        return
    for o in range(-2, 3):
        for u, h in ((-3, 0), (-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1), (3, 0)):
            s(u, h, o, f"{color if o % 2 else second}_wool")
        for u in (-1, 0, 1):
            s(u, 0, o, f"{color}_carpet" if u or o == 2 else "white_carpet")
    s(-1, 0, -1, f"{color}_bed[part=head,facing=!]")
    s(-1, 0, 0, f"{color}_bed[part=foot,facing=!]")
    s(1, 0, -1, "barrel[facing=up]")
    s(1, 1, -1, "lantern")
    s(0, 0, -2, f"{second}_wool")
    s(0, 1, -2, f"{second}_wool")


def umbrella(m, x, z, color="red", y=None, seats=True):
    """Parasol with two loungers."""
    y = m.ground(x, z) if y is None else y
    if y < 1:
        return
    for k in range(4):
        m.set(x, y + k, z, "birch_fence")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if abs(dx) + abs(dz) < 4:
                m.set(x + dx, y + (4 if max(abs(dx), abs(dz)) < 2 else 3), z + dz, f"{color}_wool" if (dx + dz) % 2 == 0 else "white_wool")
    if seats:
        for s in (-2, 2):
            g = m.ground(x + s, z + 1, y + 2)
            m.set(x + s, g, z + 1, "birch_stairs[facing=north]")
            if m.ground(x + s, z + 2, y + 2) == g:
                m.set(x + s, g, z + 2, "birch_slab")


def rowboat(m, x, y, z, look="south", wood="spruce", oars=True):
    """Small boat lying on the water: y = height of the water surface block."""
    s = Side(m, x, y, z, look)
    for o in range(-2, 3):
        s(0, 0, o, fam(wood))
        for u in (-1, 1):
            if abs(o) < 2:
                s(u, 1, o, f"{wood}_trapdoor[open=true,facing={'>' if u < 0 else '<'}]")
                s(u, 0, o, f"{wood}_stairs[half=top,facing={'>' if u < 0 else '<'}]")
    s(0, 1, 2, f"{wood}_stairs[facing=!]")
    s(0, 1, -2, f"{wood}_stairs[facing=@]")
    s(0, 1, 0, f"{wood}_slab")
    if oars:
        s(0, 1, -1, "barrel[facing=up]")


def bridge(m: Map, a, b, width=3, rise=2, deck="stone_bricks", slab="stone_brick_slab", rail="stone_brick_wall", arch=True, lamp=None, piers=0):
    """Bridge between two floor points (x, y, z), y = first free block at each end; any direction. rise = extra height in the middle.
    piers = distance between pillars that carry it, where there is ground within 24 blocks below."""
    a, b = np.array(a, float), np.array(b, float)
    span = math.hypot(b[0] - a[0], b[2] - a[2])
    ux, uz = (b[0] - a[0]) / span, (b[2] - a[2]) / span
    lo, hi = np.minimum(a, b) - width - 1, np.maximum(a, b) + width + 1
    for z in range(int(lo[2]), int(hi[2]) + 1):
        for x in range(int(lo[0]), int(hi[0]) + 1):
            t, w = (x - a[0]) * ux + (z - a[2]) * uz, abs((x - a[0]) * uz - (z - a[2]) * ux)
            if not -.5 <= t <= span + .5 or w > width / 2 + 1:
                continue
            f = min(1, max(0, t / span))
            top = a[1] + (b[1] - a[1]) * f + rise * math.sin(math.pi * f)
            full, half = int(top + .25), int((top + .25) % 1 >= .5)
            edge = w > width / 2
            thick = 2 + int(3 * abs(2 * f - 1) ** 2) if arch else 1
            for k in range(1, thick + 1):
                m.set(x, full - k, z, deck, keep=k > 1)
            if half:
                m.set(x, full, z, slab if not edge else deck)
            for k in range(half, 4):
                if m.get(x, full + k, z) != "air":
                    m.set(x, full + k, z, "air")
            if edge:
                m.set(x, full + half, z, rail)
                if lamp and (round(t) % 6 == 0):
                    m.set(x, full + half + 1, z, lamp)
            if piers and 3 < t < span - 3 and round(t) % piers in (0, 1) and w > width / 2 - 1:
                low = next((h for h in range(full - thick - 1, max(0, full - 25), -1) if m.name(x, h, z) not in ("air", "water", "seagrass", "kelp", "kelp_plant", "tall_seagrass")), None)
                for h in range(low + 1, full - thick) if low else ():
                    m.set(x, h, z, deck)


def dock(m: Map, x1, z1, x2, z2, y, wood="spruce", post=None, rail=True, lamp="lantern", every=4):
    """Plank deck at block height y over water or a slope, with mooring posts that reach the bottom."""
    x1, x2, z1, z2 = min(x1, x2), max(x1, x2), min(z1, z2), max(z1, z2)
    post = post or f"{beam(wood)}"
    long_x = x2 - x1 >= z2 - z1
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge = x in (x1, x2) or z in (z1, z2)
            along = (x - x1) if long_x else (z - z1)
            m.set(x, y, z, fam(wood) if edge else f"{wood}_slab[type=top]" if along % 5 == 3 else fam(wood) if (along // 2) % 2 else f"{beam(wood)}[axis={'z' if long_x else 'x'}]")
            for k in range(1, 4):
                m.set(x, y + k, z, "air")
            side = z in (z1, z2) if long_x else x in (x1, x2)
            if side and along % every == 0:
                for k in range(y - 1, 0, -1):
                    if m.name(x, k, z) not in ("water", "air", "seagrass", "kelp", "kelp_plant", "tall_seagrass"):
                        break
                    m.set(x, k, z, post)
                m.set(x, y + 1, z, f"{wood}_fence")
                if (along // every) % 2 == 0 and lamp:
                    m.set(x, y + 2, z, lamp)
            elif side and rail and rand(x, z) < .7:
                m.set(x, y + 1, z, f"{wood}_fence") if along % every in (1, every - 1) else None


def statue(m, x, z, look="south", stone="polished_andesite", figure=("stone_brick_wall", "stone_bricks", "chiseled_stone_bricks"), plaque=None, y=None):
    """Plinth with a simple figure of three blocks (or your own list) and an optional plaque."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-1, 0, 1):
        for o in (-1, 0, 1):
            s(u, 0, o, f"{stone}_slab" if f"{stone}_slab" in BLOCKS else stone)
    s(0, 0, 0, stone)
    s(0, 1, 0, stone)
    for k, b in enumerate(figure):
        s(0, 2 + k, 0, b)
    if plaque:
        s(0, 1, 1, "oak_wall_sign[facing=@]", data=sign_text(*plaque))


def blanket(m, x, z, look="south", color="red", y=None):
    """Picnic on the ground: chequered cloth, basket, cake."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-1, 0, 1):
        for o in (-1, 0, 1):
            X, Y, Z = s.at(u, 0, o)
            if m.ground(X, Z, Y + 1) == Y:
                s(u, 0, o, f"{color if (u + o) % 2 else 'white'}_carpet")
    s(0, 0, 0, "cake")
    s(1, 0, -1, "barrel[facing=up]")
    s(-1, 0, 1, "decorated_pot[facing=@]")


def fallen_log(m, x, z, look="south", log="oak_log", length=5, top="moss_carpet", y=None):
    """Trunk on the ground with its stump, moss and mushrooms."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    s(-2, 0, 0, f"{log}[axis=y]")
    for u in range(length):
        X, _, Z = s.at(u, 0, 0)
        g = m.ground(X, Z)
        if g > 0 and abs(g - s.y) < 2:
            m.set(X, g, Z, face(f"{log}[axis=>]", look))
            if u % 3 != 1:
                m.set(X, g + 1, Z, top if u % 3 == 0 else "brown_mushroom")
    X, _, Z = s.at(length // 2, 0, 1)
    if m.ground(X, Z) == s.y:
        m.set(X, s.y, Z, "red_mushroom")


def leaf_pile(m, x, z, block="oak_leaves", radius=2.2, y=None):
    """Raked heap with a rake leaning on it."""
    y = m.ground(x, z) if y is None else y
    if y > 0:
        m.blob(x, y - .3, z, radius, radius * .7, radius, block, rough=.35, keep=True)
        g = m.ground(x + 3, z)
        if abs(g - y) < 2:
            m.set(x + 3, g, z, "spruce_fence")
            m.set(x + 3, g + 1, z, "lightning_rod[facing=down]")


def net_rack(m, x, z, look="south", wood="spruce", y=None):
    """Fishing nets hung up to dry, floats and a barrel."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-2, 0, 2):
        for h in range(3):
            s(u, h, 0, f"{wood}_fence")
    for u in (-1, 1):
        s(u, 2, 0, f"{wood}_fence")
        s(u, 1, 0, "cobweb")
    s(3, 0, 0, "barrel[facing=up]")
    s(-1, 0, 1, "sponge")


def birdbath(m, x, z, stone="stone_brick", plants=("fern", "azure_bluet"), y=None):
    """Small basin on a foot, with flowers around it."""
    s = spot(m, x, z, "south", y)
    if not s:
        return
    s(0, 0, 0, fam(stone, "wall"))
    s(0, 1, 0, "water_cauldron[level=3]")
    for k, (dx, dz) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        if m.ground(x + dx, z + dz, s.y + 1) == s.y and m.name(x + dx, s.y - 1, z + dz) in SOIL:
            m.set(x + dx, s.y, z + dz, plants[k % len(plants)] if m.name(x + dx, s.y - 1, z + dz) in ("grass_block", "dirt", "moss_block", "podzol") else fam(stone, "slab"))


def garden_plot(m, x, z, look="south", crop="carrots[age=7]", wood="spruce", y=None):
    """Raised bed five by three; its water channel sits under the rear board."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in range(-2, 3):
        for o in (-1, 0, 1):
            rim = abs(u) == 2 or abs(o) == 1
            s(u, 0, o, f"{wood}_slab" if rim else crop)
            s(u, -1, o, "dirt" if rim else "farmland[moisture=7]")


# ================================================================== places a server needs
def portal_gate(m, x, z, look="south", shape="arch", frame="stone_bricks", trim="stone_brick", glow="light_blue", label="Survival", light="lantern", y=None):
    """Warp gate with an opening 3 wide and 4 high (5 x 5 for shape "moon"); the field one step behind is lit glass.

    shapes: arch, moon (round), ruin (broken, overgrown), beam (timber). Adds the mark "portal/<label>" on the tile where a
    player triggers the warp: point your portal plugin or a command block there."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    y = s.y
    for u in range(-4, 5):
        for o in range(-2, 3):
            for h in range(0, 9):
                if s.get(u, h, o) != "air":
                    s(u, h, o, "air")
            if abs(u) < 4:
                X, Y, Z = s.at(u, -1, o)
                m.set(X, Y, Z, fam(trim))
                for k in range(2, 5):
                    m.set(X, y - k, Z, "stone", keep=True)
    field = [f"{glow}_stained_glass", "sea_lantern"]
    if shape == "moon":
        for u in range(-4, 5):
            for h in range(0, 8):
                r = math.hypot(u, h - 3)
                if 2.6 < r <= 3.9:
                    s(u, h, 0, frame)
                    if r > 3.3:
                        s(u, h, -1, frame)
                elif r <= 2.6:
                    s(u, h, -1, field[0])
                    s(u, h, -2, field[1])
        for u in (-1, 0, 1):
            s(u, 0, 0, f"{trim}_slab")
        top = 7
    else:
        for u in (-1, 0, 1):
            for h in range(0, 4):
                s(u, h, -1, field[0])
                s(u, h, -2, field[1])
        for u in (-2, 2):
            for h in range(0, 5 if shape != "ruin" or u < 0 else 4):
                s(u, h, 0, frame)
                s(u, h, -1, frame)
                s(u, h, -2, frame, keep=True)
            s(u, 0, 1, f"{trim}_stairs[facing=!]")
            s(u, 5 if shape != "ruin" or u < 0 else 4, 0, f"{trim}_slab")
        for u in (-1, 0, 1):
            for o in (0, -1, -2):
                s(u, 4, o, frame)
            s(u, 5, 0, frame if u == 0 or shape == "beam" else f"{trim}_stairs[facing={'>' if u < 0 else '<'}]")
        for u, f in ((-1, "<"), (1, ">")):
            s(u, 3, 0, f"{trim}_stairs[half=top,facing={f}]")
        s(0, 6, 0, f"{trim}_slab" if shape != "beam" else "lantern")
        if shape == "ruin":
            for u, h in ((-3, 0), (3, 0), (3, 1), (-2, 6)):
                s(u, h, 0, "mossy_cobblestone" if h < 6 else "mossy_cobblestone_slab")
            for u in (-2, 0, 2):
                for h in (4, 3) if u else (4,):
                    s(u, h, 1, "vine[!=true]", keep=True)
        top = 6
    for u in range(-3, 4):                                                    # stone behind the light
        for h in range(0, 7):
            if s.get(u, h, -2).startswith("sea_lantern"):
                s(u, h, -3, frame)
                s(u, -1, -3, frame)
    for u in (-3, 3):
        if shape != "moon":
            s(u, 0, 1, fam(trim, "wall"))
            s(u, 1, 1, light)
        else:
            s(u, 0, 1, light, keep=True)
    s(3 if shape != "moon" else 4, 0, 2, "polished_andesite")
    s(3 if shape != "moon" else 4, 1, 2, "oak_sign[rotation=@]", data=sign_text("", label, color="white", glow=True))
    at = s.at(0, 0, 0 if shape != "moon" else 0)
    m.marks[f"portal/{label}"] = (at[0], at[1] + (1 if shape == "moon" else 0), at[2])
    return y + top


def leaderboard(m, x, z, look="south", title="Top players", rows=("1.", "2.", "3.", "4.", "5."), frame="stripped_dark_oak_log", panel="black_concrete", trim="dark_oak", y=None):
    """Framed panel seven wide for a hologram or signs. Adds the mark "board/<title>" two blocks in front of it."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in range(-4, 5):
        for h in range(0, 7):
            for o in (0, 1):
                if s.get(u, h, o) != "air":
                    s(u, h, o, "air")
        s(u, -1, 0, "stone_bricks")
    for u in range(-3, 4):
        s(u, 0, 0, fam(trim))
        s(u, 0, 1, f"{trim}_stairs[facing=!]") if abs(u) < 3 else None
        for h in range(1, 5):
            s(u, h, 0, panel)
        s(u, 5, 0, f"{frame}[axis=>]")
        s(u, 5, 1, f"{trim}_stairs[facing=!]")
        s(u, 6, 0, f"{trim}_slab")
    for u in (-4, 4):
        for h in range(0, 6):
            s(u, h, 0, f"{frame}[axis=y]")
        s(u, 6, 0, "lantern")
        s(u, 0, 1, "stone_brick_wall")
        s(u, 1, 1, "potted_azalea_bush")
    s(0, 4, 1, "dark_oak_wall_sign[facing=@]", data=sign_text("", title, color="yellow", glow=True))
    for i, row in enumerate(rows[:9]):
        s((-2, 0, 2)[i % 3], 3 - i // 3, 1, "dark_oak_wall_sign[facing=@]", data=sign_text("", row, color="white", glow=True))
    at = s.at(0, 0, 3)
    m.marks[f"board/{title}"] = (at[0], m.ground(at[0], at[2], s.y + 1), at[2])


def crate_stand(m, x, z, look="south", crate="chest[facing=@]", stone="polished_andesite", glow="ochre_froglight", label=None, y=None):
    """Pedestal for a reward crate: glowing floor, corner posts, room to stand on all sides. Mark "crate/<label>" is the crate block."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    for u in (-1, 0, 1):
        for o in (-1, 0, 1):
            s(u, -1, o, glow if u == 0 or o == 0 else stone)
            s(u, 0, o, f"{stone}_slab" if f"{stone}_slab" in BLOCKS else f"{fam(stone)}")
    s(0, 0, 0, stone)
    s(0, 1, 0, crate)
    for u in (-1, 1):
        for o in (-1, 1):
            s(u, 0, o, stone)
            if o > 0:
                s(u, 1, o, "lantern")
    for u in (-1, 1):
        s(u, 1, -1, "iron_bars")
        s(u, 2, -1, "lantern")
    if label:
        m.marks[f"crate/{label}"] = s.at(0, 1, 0)


def npc_spot(m, x, z, look="south", name="Guide", color="red", y=None, role=None, robe=None, hold=None, skin="wide/steve", **more):
    """Marked standing place for a shopkeeper or quest giver: rug, mark "npc/<name>" and, in the entity list, a stand-in figure."""
    s = spot(m, x, z, look, y)
    if not s:
        return
    if s.get(0, 0, 0) == "air" or mb._PLANTS.search(s.get(0, 0, 0).partition("[")[0]) or "snow" in s.get(0, 0, 0):
        s(0, 0, 0, f"{color}_carpet")
    mark, k = f"npc/{name}", 2
    while mark in m.marks and m.marks[mark] != s.at(0, 0, 0):                  # a second figure with this name keeps its own place
        mark, k = f"npc/{name} {k}", k + 1
    m.marks[mark] = s.at(0, 0, 0)
    person(m, s.x + .5, s.y + .06, s.z + .5, TURN[look] * 90, name, role, robe if robe is not None else 0xB0503A, hold, skin, **more)


def stall_keeper(m, x, z, look="south", name="Seller", role=None, y=None, robe=0x6A7F4A, **more):
    """Somebody behind the counter of the market_stall() at the same place. The goods in front of his face are taken away."""
    s = spot(m, x, z, look, y)
    if s:
        s(0, 1, 1, "air")
        person(m, s.x + .5, s.y, s.z + .5, TURN[look] * 90, name, role, robe, **more)


def host(m, mark, name="Innkeeper", role=None, robe=0x8A4B3A, pet="cat", **more):
    """Somebody who lives in a furnished room: two to four blocks from the mark of the room, looking at whoever comes in; and a pet."""
    if mark not in m.marks:
        return
    x, y, z = (int(round(v)) for v in m.marks[mark])
    free = lambda px, pz: all(m.get(px, y + h, pz) == "air" or "carpet" in m.name(px, y + h, pz) for h in (0, 1)) and m.is_solid(px, y - 1, pz)
    seen, queue = {(x, z): 0}, [(x, z)]                                       # only what one can walk to from the mark, inside this room
    for px, pz in queue:
        for dx, dz in DIRS.values():
            n = px + dx, pz + dz
            if n not in seen and max(abs(n[0] - x), abs(n[1] - z)) < 6 and m.rooms[y, n[1] - m.z0, n[0] - m.x0] and free(*n):
                seen[n] = seen[px, pz] + 1
                queue.append(n)
    places = sorted((c for c in seen if c != (x, z)), key=lambda c: (abs(math.hypot(c[0] - x, c[1] - z) - 3), c))
    if not places:
        return
    px, pz = places[0]
    m.marks[f"npc/{name}"] = (px, y, pz)
    person(m, px + .5, y + .06, pz + .5, math.degrees(math.atan2(-(x - px), z - pz)), name, role, robe, **more)
    corner = max(places, key=lambda c: (math.hypot(c[0] - px, c[1] - pz) + math.hypot(c[0] - x, c[1] - z), c))
    if pet and math.hypot(corner[0] - px, corner[1] - pz) > 1:
        lively(m, corner[0], y, corner[1], pet, yaw=(px + pz) * 40 % 360)


def lively(m, x, y, z, kind="cat", yaw=0, **tags):
    """An animal that cannot walk away but looks round, turns to players and makes its noises. creature() is the one that stands still like a statue."""
    m.entities.append((_middle(x), y, _middle(z), yaw, kind, {"Invulnerable": Byte(1), "PersistenceRequired": Byte(1), "attributes": [{"id": "minecraft:movement_speed", "base": 0.0}, {"id": "minecraft:knockback_resistance", "base": 1.0}],
                       **({"EggLayTime": mb.Int(2000000000)} if kind == "chicken" else {}), **tags}))


def parkour(m: Map, start, goals, blocks=("moss_block", "stripped_oak_log", "stone_bricks"), step=3.2, seed=0):
    """Jump course from start (feet position) through goals. Every jump is 3 to 4 blocks far with at most one block up,
    so any player can make it. Returns the feet positions; the last one gets the mark "parkour end"."""
    rng = np.random.default_rng(abs(m.seed + seed * 13))
    here, out = np.array(start, float), [tuple(start)]
    for goal in goals:
        goal = np.array(goal, float)
        for _ in range(60):
            left = goal - here
            flat = math.hypot(left[0], left[2])
            if flat < 2.5 and abs(left[1]) < 1.5:
                break
            a = math.atan2(left[2], left[0]) + rng.uniform(-.55, .55) * (flat > 6)
            far = min(step + rng.uniform(-.3, .3), max(2.0, flat)) if flat > 1 else 2.6
            up = float(np.clip(round(left[1]), -1, 1)) if abs(left[1]) >= max(1, flat / step * .6) else float(rng.integers(0, 2)) * (left[1] > 0)
            here = np.round(here + np.array([math.cos(a) * far, up, math.sin(a) * far]))
            k = len(out)
            m.set(here[0], here[1] - 1, here[2], blocks[k % len(blocks)])
            for h in range(3):
                m.set(here[0], here[1] + h, here[2], "air")
            if k % 4 == 0:
                for dx, dz in ((1, 0), (0, 1), (1, 1)):
                    m.set(here[0] + dx, here[1] - 1, here[2] + dz, f"{fam(blocks[k % len(blocks)].removeprefix('stripped_').removesuffix('_log'))}", keep=True)
            out.append(tuple(here))
    m.marks["parkour end"] = tuple(out[-1])
    return out


# ================================================================== entities (written by Map.save_entities)
def _still(**tags):
    return {"Silent": Byte(1), "Invulnerable": Byte(1), "PersistenceRequired": Byte(1), **tags}


def _middle(v):
    """A whole number means the middle of that block."""
    return v + .5 if isinstance(v, (int, np.integer)) else v


def creature(m, x, y, z, kind="cat", yaw=0, still=True, **tags):
    """Harmless animal. still=True freezes it, which costs the server almost nothing."""
    m.entities.append((_middle(x), y, _middle(z), yaw, kind, _still(**({"NoAI": Byte(1)} if still else {}), **tags)))


def person(m, x, y, z, yaw, name, role=None, robe=0xB0503A, hold=None, skin="wide/steve", scale=1.0, head=None, **tags):
    """Stand-in for an NPC: a mannequin with a vanilla skin, dyed clothes and a name. Replace it with your NPC plugin.
    robe = clothes colour (None = no clothes), scale .75 = dwarf, 1.1 = elf, head = item worn on the head, tags = more entity
    data (Tags=["shop"], pose="sitting")."""
    def wear(part, color):
        return {"id": f"minecraft:leather_{part}", "count": mb.Int(1), "components": {"minecraft:dyed_color": mb.Int(color)}}
    tags = {**tags, "profile": {"texture": f"minecraft:entity/player/{skin}", "model": skin.split("/")[0]}, "immovable": Byte(1), "Invulnerable": Byte(1), "CustomName": {"text": name, "color": "gold"}, "CustomNameVisible": Byte(1),
            "equipment": {} if robe is None else {"chest": wear("chestplate", robe), "legs": wear("leggings", robe // 2 & 0x7F7F7F), "feet": wear("boots", 0x4A3528)}}
    if head:
        tags["equipment"]["head"] = {"id": f"minecraft:{head}", "count": mb.Int(1)}
    if scale != 1:
        tags["attributes"] = [{"id": "minecraft:scale", "base": float(scale)}]
    if role:
        tags["description"] = {"text": role, "color": "gray"}
    else:
        tags["hide_description"] = Byte(1)
    if hold:
        tags["equipment"]["mainhand"] = {"id": f"minecraft:{hold}", "count": mb.Int(1)}
    m.entities.append((_middle(x), y, _middle(z), yaw, "mannequin", tags))


def item(m, x, y, z, what, yaw=0, scale=.6, flat=True):
    """Item lying on a table or counter (flat) or standing upright, as an item display."""
    turn = [Float(.7071068), Float(0), Float(0), Float(.7071068)] if flat else [Float(0), Float(0), Float(0), Float(1)]
    m.entities.append((x, y, z, yaw, "item_display", {"item": {"id": f"minecraft:{what}", "count": mb.Int(1)}, "item_display": "fixed",
                       "transformation": {"left_rotation": turn, "right_rotation": [Float(0), Float(0), Float(0), Float(1)], "translation": [Float(0), Float(.03 if flat else scale / 2), Float(0)], "scale": [Float(scale)] * 3}}))


def label(m, x, y, z, text, color="white", scale=1.0, yaw=None):
    """Floating text; without yaw it always turns to the player."""
    m.entities.append((x, y, z, yaw or 0, "text_display", {"text": {"text": text, "color": color}, "billboard": "center" if yaw is None else "fixed", "background": mb.Int(0x40000000), "shadow": Byte(1), "view_range": Float(.6),
                       "transformation": {"left_rotation": [Float(0), Float(0), Float(0), Float(1)], "right_rotation": [Float(0), Float(0), Float(0), Float(1)], "translation": [Float(0)] * 3, "scale": [Float(scale)] * 3}}))


# ================================================================== measuring
_NATURE = re.compile(r"^(stone|andesite|granite|diorite|tuff|deepslate|calcite|dirt|coarse_dirt|rooted_dirt|podzol|mud|grass_block|moss_block|sand|red_sand|sandstone|gravel|clay|snow_block|snow|ice|packed_ice|blue_ice|water|dripstone_block|mossy_cobblestone|lava|.*_leaves|.*_log|.*_wood)$")
_THINGS = re.compile(r"(shelf|barrel|chest|_bed$|carpet|candle|pot$|potted|table|furnace|smoker|loom|lectern|cauldron|anvil|grindstone|stonecutter|composter|hay_block|jukebox|note_block|brewing|bell|campfire|cake|head$|banner|sign$|beehive|bee_nest|target|tulip|azalea|allium|bluet|golem_statue|flower)")


def block_light(m: Map) -> np.ndarray:
    """Light from blocks in every cell, 0..15 (sky light is not counted)."""
    return m.light()


def sky_light(m: Map) -> np.ndarray:
    """Daylight in every cell, 0..15. Leaves and glass let it through, water swallows it (see map_builder.day_light)."""
    dark = np.array([i > 0 and is_full(n := p.partition("[")[0]) and "glass" not in n for i, p in enumerate(m.palette)])[m.a]
    wet = np.array([p.partition("[")[0] in ("water", "bubble_column") for p in m.palette])[m.a]
    return mb.day_light(dark, wet)


def _groups(mask, steps, most=200000):
    """Connected cells of a mask as lists; steps = allowed offsets."""
    todo = set(map(tuple, np.argwhere(mask)[:most].tolist()))
    out = []
    while todo:
        first = todo.pop()
        group, queue = [first], [first]
        while queue:
            c = queue.pop()
            for s in steps:
                n = (c[0] + s[0], c[1] + s[1], c[2] + s[2])
                if n in todo:
                    todo.remove(n)
                    group.append(n)
                    queue.append(n)
        out.append(group)
    return sorted(out, key=len, reverse=True)


def loose_pieces(m: Map, start) -> list:
    """Groups of blocks (cells as [y, z, x]) that touch nothing connected to the ground below `start`, corners counted as touching."""
    grown, blocks = np.zeros_like(m.a, bool), m.a > 0
    cx, cz = round(start[0]) - m.x0, round(start[2]) - m.z0
    grown[:, cz, cx] = blocks[:, cz, cx]
    last = 0
    while (count := int(grown.sum())) != last:
        last = count
        for _ in range(6):
            for axis in range(3):
                more = grown.copy()
                lo, hi = [slice(None)] * 3, [slice(None)] * 3
                lo[axis], hi[axis] = slice(None, -1), slice(1, None)
                more[tuple(lo)] |= grown[tuple(hi)]
                more[tuple(hi)] |= grown[tuple(lo)]
                grown = more
            grown &= blocks
    return _groups(blocks & ~grown, [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c])


def sweep(m: Map, start, most=8) -> int:
    """Delete detached crumbs of up to `most` blocks (single leaves, chips of rock). Returns the number of blocks removed."""
    gone = [c for g in loose_pieces(m, start) if len(g) <= most for c in g]
    soft = np.array([bool(mb._PLANTS.search(p.partition("[")[0])) or p.startswith("snow[") for p in m.palette])
    for y, z, x in gone:
        m.a[y, z, x] = 0
        if y + 1 < m.h and soft[m.a[y + 1, z, x]]:
            m.a[y + 1, z, x] = 0
    snow = np.array([p.startswith("snow[") for p in m.palette])[m.a]          # and snow that lies on nothing
    snow[1:] &= m.a[:-1] == 0
    m.a[snow] = 0
    return len(gone)


# what a finished map reaches, by kind; `bare` counts floor with nothing on it, so paved and underground maps have more of it
TARGETS = {"island": {"bare_share": (0, .35), "object_share": (.15, 1), "dark_ground_share": (0, .12), "block_kinds": (110, 260)},
           "paved": {"bare_share": (0, .65), "object_share": (.12, 1), "dark_ground_share": (0, .05), "block_kinds": (80, 260)},
           "city": {"bare_share": (0, .60), "object_share": (.18, 1), "dark_ground_share": (0, .05), "block_kinds": (100, 260)},
           "underground": {"bare_share": (0, .65), "object_share": (.12, 1), "dark_ground_share": (0, .03), "block_kinds": (80, 260)}}
_ALWAYS = {"flat_areas": (0, 2), "thin_tiles": (0, 2), "bare_walls": (0, 0), "empty_rooms": (0, 0), "dark_rooms": (0, 0), "loose_pieces": (0, 0), "repeats": (0, 0), "roof_holes": (0, 0), "one_way": (0, 0), "outside": (0, 200)}


def detail_report(m: Map, start, flat=70, wall=45, tile=12, ignore=(), kind="island") -> dict:
    """Measure how finished a map is. start = feet position of the spawn point; ignore = [(x, z, radius), ...] left bare on purpose;
    kind = island, paved, city or underground: which targets apply (TARGETS).

    Returns numbers plus "findings": lines that name a place, the problem and what to do. Read it as a work list, not a score:
    a quiet lawn can be right, an empty room never is."""
    names = [p.partition("[")[0] for p in m.palette]
    feet = m.reach(start)
    full = np.array([i > 0 and is_full(n) for i, n in enumerate(names)])
    plant = np.array([bool(mb._PLANTS.search(n)) or n == "snow" for n in names])
    leaf = np.array([n.endswith("_leaves") for n in names])
    solid = full[m.a] | np.array([n.endswith(("_slab", "_stairs", "glass", "_wool")) for n in names])[m.a]
    above = np.zeros_like(solid)                                              # under a roof, however high: no free way up to the sky
    above[:-2] = np.logical_or.accumulate(solid[::-1], 0)[::-1][2:]
    daylight = sky_light(m)
    skip = np.zeros((m.d, m.w), bool)
    for x, z, r in ignore:
        skip |= np.hypot(m.gx - x, m.gz - z) < r
    light, finds = block_light(m), []

    def where(cells):
        c = np.array(cells)
        mid = c[np.argmin(np.abs(c - c.mean(0)).sum(1))]
        return int(mid[2] + m.x0), int(mid[0]), int(mid[1] + m.z0)

    def say(cells, text, advice):
        x, y, z = where(cells)
        finds.append({"at": [x, y, z], "size": len(cells), "problem": text, "do": advice})
    # open ground
    ground = np.zeros_like(m.a)
    ground[1:] = m.a[:-1]
    out = feet & ~above
    bare = out & (m.a == 0) & ~skip[None] & ~np.array([n in ("water", "seagrass", "kelp", "kelp_plant") for n in names])[ground]
    thing = (m.a > 0) & ~plant[m.a] & ~np.array([bool(_NATURE.match(n)) for n in names])[m.a]
    flats = []
    for i in np.unique(ground[bare]):
        flats += [g for g in _groups(bare & (ground == i), ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))) if len(g) >= flat]
    for g in sorted(flats, key=len, reverse=True)[:12]:
        c = g[0]
        say(g, f"{len(g)} blocks of plain {names[ground[c]]} at one height", "mix two close blocks in, break the edge, add a bed, a step or a prop")
    # tiles
    top = m.surface()
    land = np.zeros((m.d, m.w), bool)
    seen = feet.any(0)
    land |= seen
    cover = np.zeros((m.d, m.w), np.int8)                                     # 0 nothing, 1 plant, 2 object
    low = np.where(land, np.argmax(feet, 0), m.h)                             # floor level around each column: a counter top is not the floor
    floor_ = low.copy()
    for dz in range(-2, 3):
        for dx in range(-2, 3):
            near = np.roll(low, (dz, dx), (0, 1))
            floor_ = np.where(near >= floor_ - 3, np.minimum(floor_, near), floor_)
    ys, xs = np.nonzero(land)
    for z, x in zip(ys, xs):
        col = m.a[floor_[z, x]:min(m.h, floor_[z, x] + 8), z, x]
        cover[z, x] = 2 if (col > 0).any() and not (plant | leaf)[col[col > 0]].all() and (floor_[z, x] == low[z, x] or thing[floor_[z, x]:low[z, x], z, x].any()) else 1 if (col > 0).any() else 0
    thin = []
    for z in range(0, m.d - tile + 1, tile):
        for x in range(0, m.w - tile + 1, tile):
            area = land[z:z + tile, x:x + tile] & ~skip[z:z + tile, x:x + tile]
            if area.sum() < tile * tile * .6:
                continue
            part = cover[z:z + tile, x:x + tile]
            near = (top[z:z + tile, x:x + tile] > 0) & ~land[z:z + tile, x:x + tile]
            objects, plants = float((part == 2).sum() + near.sum()) / tile ** 2, float((part == 1).sum()) / tile ** 2
            if objects < (.05 if kind == "island" else .03) and (plants < .5 or kind != "island"):
                thin.append((objects * 3 + plants, x + tile // 2, z + tile // 2))
    for _, x, z in sorted(thin)[:12]:
        finds.append({"at": [x + m.x0, int(floor_[z, x]) if land[z, x] else int(low[z - tile // 2:z + tile // 2, x - tile // 2:x + tile // 2].min()), z + m.z0], "size": tile * tile, "problem": f"{tile} x {tile} area with almost nothing on it", "do": "give it a purpose: tree group, garden, seat with a view, work place, rock group"})
    # walls
    ids = np.array([i > 0 and is_full(n) and not _NATURE.match(n) and not re.search(r"glass|shelf|barrel|froglight|lantern", n) for i, n in enumerate(names)])[m.a]
    walls = 0
    for d, (dx, dz) in DIRS.items():
        front = np.roll(m.a, (-dz, -dx), (1, 2)) == 0
        second = np.roll(m.a, (-2 * dz, -2 * dx), (1, 2)) == 0
        steps_ = ((1, 0, 0), (-1, 0, 0), *(((0, 0, 1), (0, 0, -1)) if dz else ((0, 1, 0), (0, -1, 0))))
        for g in _groups(ids & front & second, steps_):
            if len(g) < wall:
                break
            c = np.array(g)
            box = (np.ptp(c[:, 0]) + 1) * (np.ptp(c[:, 2 if dz else 1]) + 1)
            kinds = np.unique(m.a[c[:, 0], c[:, 1], c[:, 2]], return_counts=True)[1]
            if len(g) / box > .7 and np.ptp(c[:, 0]) >= 3 and (kinds.max() / len(g) > .85 or len(g) >= 2 * wall):
                walls += 1
                say(g, f"flat wall facing {d}, {np.ptp(c[:, 2 if dz else 1]) + 1} x {np.ptp(c[:, 0]) + 1}", "add posts one block in front, a window or niche, a plinth and a cornice")
    # rooms
    door = np.array([n.endswith("_door") for n in names])[m.a]
    rooms, empty, dark, halls, passages = [], 0, 0, 0, 0
    inner = np.full((m.d, m.w), -99)                                          # height of the ceiling over every room
    for g in _groups(feet & above & ~door, ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))):
        if len(g) < 12:
            break
        if sum(bool(_THINGS.search(names[m.a[y - 1, z, x]])) for y, z, x in g) > len(g) / 3:
            continue                                                          # tops of furniture
        cells = set(g)
        rim = opened = links = 0
        stuff = set()
        for y, z, x in g:
            for dx, dz in DIRS.values():
                n = (y, z + dz, x + dx)
                if n in cells or not (0 <= n[1] < m.d and 0 <= n[2] < m.w):
                    continue
                if above[n] and any(feet[k, n[1], n[2]] and above[k, n[1], n[2]] for k in (max(0, y - 1), y, min(m.h - 1, y + 1))) and not solid[n]:
                    links += 1
                    continue
                rim += 1
                opened += any(feet[k, n[1], n[2]] and not above[k, n[1], n[2]] for k in (y, max(0, y - 1), min(m.h - 1, y + 1))) and not door[n]
                for h in (0, 1):
                    if _THINGS.search(names[m.a[y + h, n[1], n[2]]]) or h == 0 and names[m.a[y, n[1], n[2]]].endswith(("_stairs", "_slab", "_fence")):
                        stuff.add((y + h, n[1], n[2]))
            if m.a[y, z, x]:
                stuff.add((y, z, x))
        soil = sum(bool(_NATURE.match(names[m.a[y - 1, z, x]])) for y, z, x in g) / len(g)
        if links > .4 * (links + rim) and len(g) < 150:
            continue                                                          # dais or landing: part of a larger room
        if opened / max(1, rim) > .25 or rim < 6 or soil > .7 and opened / rim > .08:
            continue
        c = np.array(g)
        lit = light[c[:, 0], c[:, 1], c[:, 2]]
        size = len(g)
        if opened and float(daylight[c[:, 0], c[:, 1], c[:, 2]].mean()) > 10.5:
            continue                                                          # arcade, overhang, space between the legs of a statue
        for y, z, x in g:
            up = np.flatnonzero(solid[y + 1:, z, x])
            inner[z, x] = max(inner[z, x], y + 1 + int(up[0]) if len(up) else -99)
        if (lit < 4).mean() > .25:
            dark += 1
            say(g, f"dark room, light {int(lit.min())} in the worst corner", "hang a lantern per 25 floor blocks, candles on tables; brighten() does it for large halls")
        if 2 * size / max(1, rim) < 4.4 and size > 40 and len(stuff) < size / 7:
            passages += 1                                                     # corridor or gallery: needs light, not furniture
            continue
        if size > 260:
            halls += 1
            if len(stuff) < size / 40 and soil < .7:
                say(g, f"hall with {size} floor blocks and {len(stuff)} things in it", "columns, a floor pattern, groups of seats or goods, a centre piece")
            continue
        rooms.append({"at": list(where(g)), "floor": size, "things": len(stuff), "darkest": int(lit.min())})
        if len(stuff) < max(3, min(size / 7, 10 + size / 40)) and soil < .7:
            empty += 1
            say(g, f"room with {size} free floor blocks and {len(stuff)} pieces of furniture", "furnish() it for a purpose, or make it smaller")
    holes = 0                                                                 # a shaft of daylight through the rock above a cave
    wall_ = full[m.a]
    open_sky = ~np.logical_or.accumulate(wall_[::-1], 0)[::-1]
    shaft = open_sky & (m.a == 0)
    for axis in (1, 2):
        for sign in (1, -1):
            near = np.zeros_like(wall_)
            for k in range(1, 9):
                near |= np.roll(wall_, sign * k, axis)
            shaft &= near
    runs = shaft[2:-3] & shaft[3:-2] & shaft[4:-1] & shaft[5:]
    beside = np.zeros_like(shaft)                                             # just below the shaft it opens into a roofed room
    for axis in (1, 2):
        for sign in (1, -1):
            beside |= np.roll((m.a == 0) & above, sign, axis)
    mouth = np.zeros_like(shaft)
    mouth[1:-4] = runs & (~shaft[1:-4] | beside[1:-4]) & beside[1:-4] & open_sky[1:-4] & (m.a[1:-4] == 0)
    near = inner.copy()
    for axis in (0, 1):
        for sign in (1, -1):
            near = np.maximum(near, np.roll(inner, sign, axis))
    flat_mouth = (mouth.any(0) & (np.argmax(mouth, 0) <= near + 1))[None]
    for g in _groups(flat_mouth, ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))):
        y_ = [int(np.argmax(mouth[:, z, x])) for _, z, x in g]
        holes += 1
        say([(y_[i], z, x) for i, (_, z, x) in enumerate(g)], f"{len(g)} columns open to the sky through the roof of a room", "a building may have been cut through the ceiling: close it, or frame it as a skylight")
    traps, open_traps = [], 0
    for size, at in m.one_way(start, least=12):
        if above[at[1], at[2] - m.z0, at[0] - m.x0]:
            traps.append((size, at))
        else:
            open_traps += 1                                                   # ledges outdoors: normal on a mountain
    for size, at in traps[:8]:
        finds.append({"at": list(at), "size": size, "problem": f"{size} blocks a player can enter but not leave", "do": "add a step, a ladder or a rail"})
    # light outside
    spots = (feet if kind == "underground" else out) & full[ground]
    night = float((light[spots] == 0).mean()) if spots.any() else 0.0
    if night > .12:
        g = _groups(spots & (light == 0), ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)))
        for c in g[:6]:
            if len(c) > 60:
                say(c, f"{len(c)} walkable blocks without any block light", "monsters can spawn here: lamp, lit window, glowing plant or light under a carpet")
    # loose pieces
    loose = loose_pieces(m, start)
    for g in loose:
        if len(g) < 120:
            say(g, f"piece of {len(g)} blocks hangs in the air ({names[m.a[g[0]]]})", "connect it or delete it")
    # copies: hash that ignores turning, over 7 x 6 x 7 windows of built blocks
    built = np.where(thing, m.a, 0)
    key = np.array([0 if i == 0 else int(mb._hash(sum(ord(c) * 31 ** (k % 5) for k, c in enumerate(n)) % 2 ** 31, seed=9)) | 1 for i, n in enumerate(names)], np.uint32)[built]
    total, amount = np.zeros_like(key), np.zeros(key.shape, np.uint16)
    with np.errstate(over="ignore"):
        for dy in range(6):
            for dz in range(-3, 4):
                for dx in range(-3, 4):
                    moved = np.roll(key, (-dy, -dz, -dx), (0, 1, 2))
                    total += moved * (np.uint32(mb._hash(dx * dx + dz * dz, dy, seed=4)) | np.uint32(1))
                    amount += moved != 0
    spots = (built > 0) & (amount > 60) & (amount < 270)
    values = total[spots]
    order = np.argsort(values)
    where_, values = np.argwhere(spots)[order], values[order]
    cut = np.nonzero(np.diff(values))[0] + 1
    copies: dict[tuple, int] = {}
    for part in np.split(where_, cut):
        if len(part) < 3:
            continue
        kept = []
        for c in part.tolist():
            if all(abs(c[1] - k[1]) + abs(c[2] - k[2]) > 8 for k in kept):
                kept.append(c)
        if len(kept) >= 3:
            spot = tuple(sorted((c[2] // 6, c[1] // 6) for c in kept))
            copies[spot] = copies.get(spot, 0) + 1
    repeats = sorted(((n, s) for s, n in copies.items() if n >= 12), reverse=True)
    for n, s in repeats[:6]:
        finds.append({"at": [s[0][0] * 6 + m.x0, 0, s[0][1] * 6 + m.z0], "size": len(s), "problem": f"the same {'large ' if n > 60 else ''}structure stands in {len(s)} places", "do": "change seed, size, colour or roof of each copy; turning it is not enough"})
    entities = sum(1 for _ in m.block_entities())
    walk = int(land.sum())
    return {"walkable_ground": walk, "bare_share": round(float((cover[land] == 0).mean()), 3), "object_share": round(float((cover[land] == 2).mean()), 3), "block_kinds": len({n for i, n in enumerate(names) if (m.a == i).any()}) - 1,
            "largest_flat": max([len(g) for g in flats], default=0), "flat_areas": len(flats), "thin_tiles": len(thin), "bare_walls": walls, "rooms": len(rooms), "empty_rooms": empty, "dark_rooms": dark, "furniture_per_room": round(float(np.mean([r["things"] for r in rooms])), 1) if rooms else 0,
            "dark_ground_share": round(night, 3), "loose_pieces": sum(len(g) < 120 for g in loose), "repeats": len(repeats), "halls": halls, "passages": passages, "roof_holes": holes, "one_way": len(traps), "one_way_outdoors": open_traps, "outside": m.outside, "kind": kind, "block_entities": entities, "leaves": int(leaf[m.a].sum()), "room_list": rooms, "findings": finds}


def report_text(r: dict, most=40) -> str:
    """The report as text: numbers first, then the work list."""
    goals = {**_ALWAYS, **TARGETS.get(r.get("kind", "island"), {})}
    lines = ["  ".join(f"{k}={v}" for k, v in r.items() if k not in ("findings", "room_list"))]
    off = [f"{k} {r[k]} (wanted {lo}..{hi})" for k, (lo, hi) in goals.items() if k in r and not lo <= r[k] <= hi]
    lines.append(f"targets for {r.get('kind', 'island')} maps: " + ("; ".join(off) if off else "all met"))
    groups: dict[str, list] = {}
    for f in r["findings"][:most]:
        groups.setdefault(f["do"], []).append(f)
    for advice, found in groups.items():
        lines.append(f"* {advice}:")
        lines += [f"    {f['problem']} at {f['at'][0]} {f['at'][1]} {f['at'][2]}" for f in found]
    if len(r["findings"]) > most:
        lines.append(f"... and {len(r['findings']) - most} more")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="measure a .schem file")
    rep.add_argument("schem", type=Path)
    rep.add_argument("--at", default="0,1,0", help="feet position of the spawn point as x,y,z; x and z count from the middle of the schematic, y from its bottom")
    rep.add_argument("--json", type=Path)
    rep.add_argument("--kind", choices=sorted(TARGETS), default="island", help="which targets apply")
    sub.add_parser("list", help="styles, rooms, furniture, trees, props")
    args = parser.parse_args()
    if args.command == "list":
        print("styles   ", *STYLES, "\nrooms    ", *ROOMS, "\nfurniture", *PIECES, "\ntrees    ", *SPECIES, "fir palm\nroofs    ", *PROFILES, "\ngoods    ", *GOODS)
        return
    if not args.schem.is_file():
        parser.error(f"{args.schem} does not exist")
    m = mb.load_schem(args.schem)
    at = tuple(float(v) for v in args.at.split(","))
    if len(at) != 3:
        parser.error("--at needs three numbers: x,y,z")
    if not m.reach(at).any():
        parser.error(f"nobody can stand at {args.at}; the map is {m.w} x {m.h} x {m.d}, x from {m.x0}, z from {m.z0}")
    r = detail_report(m, at, kind=args.kind)
    if args.json:
        args.json.write_text(json.dumps(r, indent=1))
    print(report_text(r))


if __name__ == "__main__":
    main()

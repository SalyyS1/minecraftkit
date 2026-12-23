"""Mountains, halls cut into rock, carved walls and landmark parts for map_builder. Companion of map_details.

    from map_builder import Map, mix
    import map_carve as c, map_details as d
    m = Map(120, 120, 120, seed=3)
    land = c.landform(m, "mountain", level=40, ridges=[[(-20, -30, 60), (0, -20, 75), (30, -34, 40)]])
    c.raise_land(m, land, rock=c.d.strata(("stone", 5), ("andesite", 3), ("tuff", 3)))
    dig = c.Dig(m)
    dig.hall("great hall", -14, -30, 14, 4, y=41, height=9, vault="groin", rise=8, bay=9, order="dwarven")
    dig.tunnel("gate", [(0, 41, 4), (0, 41, 20)], width=7, height=8, vault="pointed", order="dwarven")
    print(dig.cut())                                           # warnings: rooms with too little rock above them
    c.gate_front(18, 34, "dwarven", gate=(4, 9)).carve(m, 0, 41, 20, "south")
    c.brighten(m, (0, 41, 30))                                 # lamps until no walkable corner is dark

y is always the first free block above the floor, as everywhere in the kit. `order` names a set of materials (ORDERS).
List everything:  python map_carve.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

import map_builder as mb
import map_details as d
from map_builder import BLOCKS, DIRS, Map, curve, fbm, mix, rand, smooth, value_noise
from map_details import Side, fam


@dataclass(frozen=True)
class Order:
    """Materials of carved architecture. `edge` is a family with stairs, slabs and walls; it makes the mouldings."""
    body: object = "stone_bricks"
    dark: object = "deepslate_bricks"
    edge: str = "polished_deepslate"
    band: str = "waxed_cut_copper"        # family of the accent bands
    gold: str = "gold_block"
    light: str = "ochre_froglight"        # block that glows inside niches, capitals and bosses
    lamp: str = "lantern"
    floor: object = "polished_andesite"
    cloth: str = "red"
    bars: str = "waxed_copper_bars"


ORDERS = {
    "dwarven": Order(mix(("stone_bricks", 5), ("polished_andesite", 2), ("andesite", 1.5), ("tuff_bricks", 2), size=2.6), mix(("deepslate_bricks", 6), ("deepslate_tiles", 2), ("cracked_deepslate_bricks", 1), size=2.2),
                     floor=mix(("polished_andesite", 4), ("andesite", 1.5), ("stone_bricks", 3), size=2)),
    "castle": Order(mix(("stone_bricks", 6), ("cobblestone", 1.5), ("andesite", 1.5), ("mossy_stone_bricks", 1), size=2.4), mix(("cobblestone", 3), ("mossy_cobblestone", 1), ("stone_bricks", 1), size=2), "stone_brick", "cut_sandstone", "gold_block", "sea_lantern", "lantern",
                    mix(("cobblestone", 2), ("stone_bricks", 3), ("gravel", .4), size=2), "blue", "iron_bars"),
    "gothic": Order(mix(("polished_blackstone_bricks", 5), ("blackstone", 1), ("cracked_polished_blackstone_bricks", 1), size=2.2), mix(("deepslate_tiles", 4), ("deepslate_bricks", 1)), "polished_blackstone", "nether_brick", "gilded_blackstone", "pearlescent_froglight", "soul_lantern",
                    mix(("polished_blackstone", 3), ("polished_deepslate", 2), size=1.5), "purple", "iron_bars"),
    "temple": Order(mix(("smooth_sandstone", 5), ("cut_sandstone", 1.5), ("sandstone", 1), size=2.6), mix(("cut_sandstone", 3), ("chiseled_sandstone", 1)), "smooth_sandstone", "waxed_oxidized_cut_copper", "gold_block", "ochre_froglight", "lantern",
                    mix(("smooth_sandstone", 3), ("smooth_red_sandstone", 1), size=1.6), "orange", "waxed_copper_bars"),
    "elven": Order(mix(("calcite", 5), ("smooth_quartz", 2), ("diorite", .6), size=3), mix(("pale_oak_planks", 3), ("stripped_pale_oak_wood", 1)), "smooth_quartz", "waxed_oxidized_cut_copper", "waxed_oxidized_copper", "verdant_froglight", "waxed_oxidized_copper_lantern",
                   mix(("calcite", 3), ("moss_block", 1), ("polished_diorite", 2), size=2), "lime", "waxed_oxidized_copper_bars"),
    "tech": Order(mix(("smooth_quartz", 6), ("white_concrete", 2), size=4), mix(("gray_concrete", 4), ("cyan_terracotta", 1), size=3), "quartz", "waxed_cut_copper", "light_blue_concrete", "sea_lantern", "sea_lantern", mix(("light_gray_concrete", 4), ("smooth_stone", 1), size=3), "light_blue", "iron_bars"),
}

d.STYLES.update({
    "dwarven": d.Style(ORDERS["dwarven"].dark, ORDERS["dwarven"].body, mix(("tuff_bricks", 4), ("polished_tuff", 1), ("stone_bricks", 1)), "stripped_dark_oak_log", "dark_oak", mix(("deepslate_tile", 6), ("cobbled_deepslate", 1), size=1.2), "waxed_cut_copper", "polished_andesite", "dark_oak_planks",
                       "orange_stained_glass_pane", "lantern", "red", "polished_deepslate", ("potted_red_mushroom", "potted_brown_mushroom", "potted_fern"), furniture="spruce"),
    "castle": d.Style(ORDERS["castle"].dark, ORDERS["castle"].body, None, "polished_basalt", "oak", mix(("brick", 6), ("granite", 1), size=1.2), "stone_brick", "oak_planks", "oak_planks", "light_gray_stained_glass_pane", "lantern", "blue", "stone_brick", ("potted_red_tulip", "potted_fern", "potted_oxeye_daisy"), furniture="spruce"),
    "gothic": d.Style(ORDERS["gothic"].dark, ORDERS["gothic"].body, None, "dark_oak_log", "dark_oak", mix(("deepslate_tile", 5), ("polished_blackstone_brick", 1), size=1.2), "polished_blackstone", "dark_oak_planks", "dark_oak_planks", "purple_stained_glass_pane", "soul_lantern", "purple", "polished_blackstone_brick",
                      ("potted_wither_rose", "potted_crimson_fungus", "potted_dead_bush")),
    "oriental": d.Style(ORDERS["temple"].dark, mix(("smooth_sandstone", 5), ("cut_sandstone", 1), ("white_terracotta", 2), size=3), None, "stripped_acacia_log", "acacia", "waxed_oxidized_cut_copper", "smooth_sandstone", mix(("smooth_red_sandstone", 2), ("terracotta", 1)), "acacia_planks",
                        "cyan_stained_glass_pane", "lantern", "orange", "sandstone", ("potted_cactus", "potted_acacia_sapling", "potted_orange_tulip")),
    "elven": d.Style(ORDERS["elven"].body, mix(("calcite", 4), ("pale_oak_planks", 1), size=3), "pale_oak_planks", "stripped_birch_log", "pale_oak", mix(("waxed_oxidized_cut_copper", 5), ("waxed_weathered_cut_copper", 1), size=1.4), "smooth_quartz", "pale_oak_planks", "pale_oak_planks",
                     "lime_stained_glass_pane", "waxed_oxidized_copper_lantern", "lime", "stone_brick", ("potted_azalea_bush", "potted_fern", "potted_lily_of_the_valley")),
    "undersea": d.Style("prismarine_bricks", mix(("calcite", 4), ("smooth_quartz", 2), ("prismarine", 1), size=3), None, "stripped_warped_stem", "warped", mix(("dark_prismarine", 5), ("prismarine_brick", 1), size=1.6), "smooth_quartz", "prismarine_bricks", "warped_planks",
                        "light_blue_stained_glass_pane", "soul_lantern", "cyan", "prismarine_brick", ("potted_warped_fungus", "potted_warped_roots", "potted_blue_orchid")),
    "sunken": d.Style(mix(("prismarine", 3), ("mossy_stone_bricks", 1)), mix(("prismarine_bricks", 4), ("prismarine", 2), ("cracked_stone_bricks", 1), size=2.4), None, "stripped_warped_stem", "warped", mix(("waxed_oxidized_cut_copper", 5), ("waxed_weathered_cut_copper", 1), size=1.4), "dark_prismarine", "prismarine_bricks",
                      "warped_planks", "cyan_stained_glass_pane", "soul_lantern", "orange", "prismarine_brick", ("potted_warped_roots", "potted_fern", "potted_blue_orchid")),
    "ruin": d.Style(mix(("mossy_cobblestone", 3), ("cobblestone", 2), ("moss_block", 1)), mix(("mossy_stone_bricks", 3), ("cracked_stone_bricks", 2), ("stone_bricks", 2), ("cobblestone", 1), size=2), None, "stripped_oak_log", "oak", mix(("mossy_stone_brick", 2), ("mossy_cobblestone", 1)), "stone_brick",
                    mix(("mossy_cobblestone", 2), ("coarse_dirt", 1)), "oak_planks", "iron_bars", "soul_lantern", "gray", "stone_brick", ("potted_fern", "potted_dead_bush", "potted_brown_mushroom")),
    "modern": d.Style("gray_concrete", mix(("white_concrete", 6), ("smooth_quartz", 1), size=5), None, "stripped_dark_oak_log", "dark_oak", "polished_andesite", "polished_andesite", "birch_planks", "smooth_quartz", "light_gray_stained_glass_pane", "lantern", "light_gray", "polished_andesite",
                      ("potted_bamboo", "potted_fern", "potted_azalea_bush"), furniture="birch"),
    "scifi": d.Style("gray_concrete", mix(("smooth_quartz", 5), ("light_gray_concrete", 1), size=4), mix(("cyan_terracotta", 1), ("light_gray_concrete", 3), size=4), "quartz_pillar", "warped", "smooth_quartz", "smooth_quartz", "light_gray_concrete", "smooth_quartz", "cyan_stained_glass_pane", "soul_lantern", "cyan",
                     "smooth_quartz", ("potted_warped_fungus", "potted_warped_roots", "potted_open_eyeblossom")),
})


def order_of(order, **changes) -> Order:
    """A named order, or your own, with some fields replaced."""
    o = ORDERS[order] if isinstance(order, str) else order
    return replace(o, **changes) if changes else o


def _arch(t, shape="pointed"):
    """Height 0..1 of an arch at t = distance from the middle / half width."""
    t = np.clip(np.abs(t), 0, 1)
    return {"round": np.sqrt(1 - t * t), "barrel": np.sqrt(1 - t * t), "pointed": np.clip(1 - t ** 1.7, 0, 1) ** .78, "flat": np.ones_like(t), "tudor": np.sqrt(1 - t ** 4) * .5}[shape]


# ================================================================== carved walls
class Relief:
    """A wall as a depth map: for every cell how far it stands out (positive) or lies back (negative), and its material.

        r = Relief(12, 20, "castle")                          # 25 wide, 20 high; u = 0 is the middle, h = 0 the floor
        r.block(0, 0, 12, 2, depth=1)                          # plinth. Shapes are mirrored left and right unless mirror=False
        r.pier(9, 0, 18, width=3)                              # with plinth and capital
        r.arch(0, 0, 3, 7, rise=3, depth="open")               # opening through the wall
        r.niche(6, 5, 1, 5)                                    # with a hidden light
        r.cornice(18)
        r.carve(m, x, y, z, "south")                           # x, z = middle of the wall face, y = first block above the ground

    Every ledge gets stairs as a moulding by itself. Later shapes overwrite earlier ones."""

    def __init__(self, half, height, order="castle", outline=None):
        self.o, self.half, self.high = order_of(order), half, height
        self.u, self.h = np.meshgrid(np.arange(-half, half + 1), np.arange(height))
        inside = np.ones(self.u.shape, bool) if outline is None else self.h <= np.vectorize(outline)(np.abs(self.u))
        self.depth = np.where(inside, 0, -99)
        self.what = np.full(self.u.shape, "body", object)
        self.trim = np.full(self.u.shape, None, object)
        self.lights: list[tuple] = []

    def put(self, mask, depth=1, what="body", edge="edge"):
        """Set cells. depth = number or "open"; what = a field of the order (body, dark, edge, band, gold, light) or any block;
        edge = family or field for the moulding, None for a sharp edge."""
        mask = mask & (self.depth > -99)
        self.what[mask] = "open" if depth == "open" else what
        self.depth[mask] = 0 if depth == "open" else depth
        self.trim[mask] = edge
        return self

    def _u(self, mirror):
        return np.abs(self.u) if mirror else self.u

    def block(self, u1, h1, u2, h2, depth=1, what="body", edge="edge", mirror=True):
        u = self._u(mirror)
        return self.put((u >= min(u1, u2)) & (u <= max(u1, u2)) & (self.h >= h1) & (self.h <= h2), depth, what, edge)

    def arch(self, u, h, half, spring, rise=3, depth=-1, what="dark", edge="edge", shape="pointed", mirror=True):
        """Filled arch: straight up to `spring`, then `rise` more. u = its middle."""
        t = (self._u(mirror) - u) / (half + .6)
        return self.put((np.abs(self._u(mirror) - u) <= half) & (self.h >= h) & (self.h < h + spring + np.round(rise * _arch(t, shape))), depth, what, edge)

    def frame(self, u, h, half, spring, rise=3, what="edge", shape="pointed", rings=((1, 1),), mirror=True):
        """Stepped surround of an arch, drawn from the outside in; call it before the arch itself. rings = [(extra, depth), ...]."""
        for extra, out in rings:
            self.arch(u, h, half + extra, spring, rise + extra, out, what, "edge", shape, mirror)
        return self

    def disc(self, u, h, r, depth=1, what="band", hollow=0.0, edge="edge", mirror=True):
        q = np.hypot(self._u(mirror) - u, self.h - h)
        return self.put((q <= r + .3) & (q >= hollow), depth, what, edge)

    def pier(self, u, h, top, width=3, depth=2, what="body", mirror=True):
        """Flat pillar on the wall with plinth, two bands and a wider capital."""
        a, b = u - (width - 1) // 2, u + width // 2
        self.block(a, h, b, top, depth, what, "edge", mirror)
        self.block(a, h, b, h + 2, depth + 1, "dark", "edge", mirror)
        self.block(a, top - 2, b, top, depth + 1, "edge", "edge", mirror)
        if top - h > 12:
            self.block(a, h + (top - h) // 3, b, h + (top - h) // 3, depth, "band", None, mirror)
            self.block(a, h + 2 * (top - h) // 3, b, h + 2 * (top - h) // 3, depth, "band", None, mirror)
        return self

    def niche(self, u, h, half, spring, rise=2, deep=2, light=True, mirror=True):
        """Recess with a raised surround; light glows behind bars at its back."""
        self.arch(u, h - 1, half + 1, spring + 1, rise + 1, 1, "edge", "edge", "pointed", mirror)
        self.arch(u, h, half, spring, rise, -deep, "light" if light and half < 1 else "dark", None, "pointed", mirror)
        if light:
            self.lights += [(s * u, h, half, deep) for s in ((1, -1) if mirror and u else (1,))]
        return self

    def cornice(self, h, depth=2, u1=0, u2=None, dentils=True):
        """Projecting band of two rows with a toothed row below."""
        end = self.half if u2 is None else u2
        self.block(u1, h, end, h + 1, depth, "edge", "edge")
        if dentils:
            self.put((np.abs(self.u) >= u1) & (np.abs(self.u) <= end) & (self.h == h - 1) & (self.u % 2 == 0), max(1, depth - 1), "body", None)
        return self

    def frieze(self, h, u1, u2, what="gold", back="dark", depth=1):
        """Dark band with a zigzag of accent blocks, three rows high."""
        self.block(u1, h, u2, h + 2, depth, back, "edge")
        a = np.abs(self.u)
        return self.put((a > u1) & (a < u2) & (self.h == h + 1 + (np.abs((a - u1) % 4 - 2) == 0) - (((a - u1) % 4) == 0)), depth, what, None)

    def emblem(self, h, kind="sun", r=5, depth=1):
        """Round device in the middle: sun, hammer, star, shield, eye or rose (window)."""
        self.disc(0, h, r + 1.4, depth + 1, "band", 0)
        self.disc(0, h, r, depth - 1, "dark", 0, None)
        a, v = np.abs(self.u), self.h - h
        q, angle = np.hypot(self.u, v), np.arctan2(v, self.u)
        on = {"sun": (q <= r * .42) | (q <= r - .4) & (np.cos(angle * 8) > .72), "star": q <= (r - .3) * (.45 + .55 * np.abs(np.cos(angle * 2 + math.pi / 2 * 0)) ** 3), "eye": (np.abs(v) <= (r * .62) * np.sqrt(np.clip(1 - (self.u / (r - .4)) ** 2, 0, 1))) & (np.abs(v) > (r * .62) * np.sqrt(np.clip(1 - (self.u / (r - .4)) ** 2, 0, 1)) - 1.2) | (q <= 1.2),
              "hammer": (a <= .5) & (np.abs(v) <= r - 1) | (a <= r * .62) & (v >= r * .25) & (v <= r * .72), "shield": (a <= (r - 1.4) * np.where(v > 0, 1, np.sqrt(np.clip(1 - (v / (r - .4)) ** 2, 0, 1)))) & (v <= r - 1.6) & ((a <= .5) | (np.abs(v - 1) < .6) | (a > (r - 1.4) * np.where(v > 0, 1, np.sqrt(np.clip(1 - (v / (r - .4)) ** 2, 0, 1))) - 1.1) | (v > r - 2.6)),
              "rose": q < 0}[kind]
        if kind == "rose":
            glass = f"{self.o.cloth}_stained_glass"
            self.put(q <= r + .2, depth - 1, glass, None)
            self.put((q <= r + .2) & (np.abs(np.sin(angle * 4)) * q < .62) | (np.abs(q - r * .5) < .5), depth - 1, "edge", None)
        return self.put(on & (q <= r + .2), depth, "gold", None)

    def crenels(self, h, depth=1, what="body", every=4):
        """Battlement on top: h = its lowest row. Cells above it are cut away."""
        self.block(0, h, self.half, h, depth + 1, "edge", "edge")
        tooth = (self.u % every) < every / 2
        self.put((self.h == h + 1) | (self.h == h + 2) & tooth, depth, what, None)
        self.depth[(self.h > h + 2) | (self.h == h + 2) & ~tooth] = -99
        return self

    def carve(self, m: Map, x, y, z, look="south", back=3, front=None):
        """Write the wall. Rock in front of it is cut away (up to `front` blocks), `back` blocks behind it are filled."""
        s, o = Side(m, x, y, z, look), self.o
        reach = int(self.depth.max()) + 1 if front is None else front
        get = lambda h, u: int(self.depth[h, u + self.half]) if 0 <= h < self.high and abs(u) <= self.half else -99  # noqa: E731
        for h in range(self.high):
            for u in range(-self.half, self.half + 1):
                out = get(h, u)
                if out == -99:
                    continue
                for q in range(out + 1, reach + 1):
                    s(u, h, q, "air")
                what = self.what[h, u + self.half]
                block = getattr(o, what) if isinstance(what, str) and hasattr(o, what) else what
                if what == "open":
                    for q in range(-back, reach + 1):
                        s(u, h, q, "air")
                    continue
                if isinstance(block, str) and what in ("edge", "band"):
                    block = fam(block)
                for q in range(min(-back, out - 1), out + 1):
                    s(u, h, q, block)
        for h in range(self.high):                                            # mouldings
            for u in range(-self.half, self.half + 1):
                out, edge = get(h, u), self.trim[h, u + self.half]
                if out == -99 or not edge or self.what[h, u + self.half] == "open":
                    continue
                family = getattr(o, edge) if hasattr(o, edge) else edge
                up, down = get(h + 1, u), get(h - 1, u)
                if -99 < up < out and s.get(u, h + 1, up + 1) == "air":
                    s(u, h + 1, up + 1, f"{fam(family, 'stairs')}[facing=!]")
                if -99 < down < out and s.get(u, h - 1, down + 1) == "air":
                    s(u, h - 1, down + 1, f"{fam(family, 'stairs')}[half=top,facing=!]")
        for u, h, half, deep in self.lights:
            for k in range(-int(half), int(half) + 1):
                s(u + k, h, -deep, fam(o.edge))
                if half >= 1:
                    s(u + k, h + 1, -deep, o.light if k == 0 else fam(o.edge))
            if half < 1:
                for q in range(int(max(1, self.high))):
                    if s.get(u, h + q, 0) != "air" or q > 8:
                        break
                    s(u, h + q, 0, o.bars)
        return s


def gate_front(half=18, height=34, order="dwarven", gate=(4, 9), emblem="hammer", niches=True, steps_top=True) -> Relief:
    """A finished monumental front: plinth, great piers, stepped gate, niches for statues, frieze, emblem, cornice, stepped gable.
    gate = (half width, height to the spring of the arch). Middle of the statue niches: u = +-Relief.statues[0], floor = statues[1]."""
    g, spring = gate
    r = Relief(half, height, order, (lambda u: height - 1 - (max(0, u - g - 4) // 3) * 2 if u <= half - 5 else height - 7 - ((half - 5 - g - 4) // 3) * 2) if steps_top else None)
    top = height - 7 - ((half - 5 - g - 4) // 3) * 2 if steps_top else height - 3
    r.block(0, 0, half, 3, 1, "dark")
    arch_top = spring + 6
    if niches and half - g >= 12:
        mid = (g + 5 + half - 4) // 2
        wide = max(2, (half - 4 - g - 5) // 2 - 1)
        r.arch(mid, 3, wide + 1, min(top - 9, 20), 4, 1, "edge")
        r.arch(mid, 3, wide, min(top - 9, 20), 4, -3, "dark")
        r.statues = (mid, 3, wide)
    r.pier(half - 2, 0, top - 2, 4, 2)
    r.pier(g + 4, 0, height - 9, 3, 3)
    r.frame(0, 0, g, spring, 5, rings=((3, 2), (2, 1)))
    r.arch(0, 0, g + 1, spring, 6, 0, "band", "band")
    r.arch(0, 0, g, spring, 5, "open")
    r.frieze(arch_top + 2, 0, g + 2)
    if emblem:
        size = min(6, g + 1, (height - arch_top - 14) // 2)
        if size >= 3:
            r.emblem(arch_top + 6 + size, emblem, size)
    r.cornice(height - 8, 3, 0, g + 5)
    r.cornice(top - 3, 2, g + 7, half)
    return r


# ================================================================== land
@dataclass
class Land:
    """Height fields of a piece of land: top = height of the surface block, under = lowest block, inside = its columns,
    edge = distance to the border. Change `top` as you like before raise_land()."""
    top: np.ndarray
    under: np.ndarray
    inside: np.ndarray
    edge: np.ndarray
    level: int


def ridge(m: Map, nodes, slope=1.5, rough=.4, seed=0):
    """Height of a mountain ridge above the plain: nodes = [(x, z, height), ...] along its crest."""
    out, bend = np.full(m.gx.shape, -99.0), 1 + rough * fbm(m.gx, m.gz, 17, 3, seed=m.seed + seed + 7)
    for (x1, z1, h1), (x2, z2, h2) in zip(nodes, nodes[1:]):
        dx, dz = x2 - x1, z2 - z1
        t = np.clip(((m.gx - x1) * dx + (m.gz - z1) * dz) / max(1, dx * dx + dz * dz), 0, 1)
        far = np.hypot(m.gx - x1 - t * dx, m.gz - z1 - t * dz) * bend
        out = np.maximum(out, h1 + (h2 - h1) * t - slope * far)
    return out


def ledges(field, step=7.0, share=.5, seed=0):
    """Break an even slope into rock steps: share 0 = untouched, 1 = terraces. `field` is height above the plain."""
    zs, xs = np.mgrid[0:field.shape[0], 0:field.shape[1]]
    k = field / step + fbm(xs, zs, 19, 2, seed=seed + 11) * .6
    stepped = step * (np.floor(k) + smooth(.45, 1, k - np.floor(k)) - (k - field / step))
    return np.where(field > 1, field * (1 - share) + stepped * share, field)


def landform(m: Map, kind="plot", level=50, rough=3.0, ridges=(), slope=1.5, margin=0, radius=None, drop=24, depth=40, seed=0) -> Land:
    """The piece of land a map stands on.

    plot         fills the map to its borders with straight sides, for a flat world or a paste into a field
    island       floating, with hanging rock below (radius)
    mountain     a plot with mountain ridges behind a flat southern forecourt; also give ridges= to other kinds
    cliff        high ground in the north, `drop` blocks down to the south
    valley       flat floor along z, rising to both sides
    harbour      quay level in the north, sea bed `drop` blocks deep in the south
    underground  solid rock up to level + depth, for maps without a sky
    city         a plot that is flat enough for streets (rough is ignored)
    margin = width of a level strip along the border, so that the map meets its surroundings."""
    x, z = m.gx, m.gz
    side = np.minimum(np.minimum(x - m.x0, m.x0 + m.w - 1 - x), np.minimum(z - m.z0, m.z0 + m.d - 1 - z)).astype(float)
    inside, edge, under = np.ones(x.shape, bool), side + 1, np.zeros(x.shape)
    top = level + fbm(x, z, 28, 3, seed=m.seed + seed + 3) * (0 if kind in ("city", "underground") else rough)
    if kind == "island":
        reach = radius or min(m.w, m.d) / 2 - 10
        edge = reach + fbm(x, z, 30, 3, seed=m.seed + seed) * reach * .14 - np.hypot(x, z)
        edge = np.minimum(edge, side - 1)
        inside = edge > 0
        top = np.where(edge < 7, top - (7 - np.clip(edge, 0, 7)) ** 1.5 * .2, top)
        under = d.hanging_rock(m, edge, level - 5, depth=depth, seed=seed)
    elif kind == "underground":
        top = np.full(x.shape, float(level + depth))
    elif kind == "cliff":
        line = fbm(x, z * 0, 16, 3, seed=m.seed + seed + 5) * 9 + z
        top = top - drop * smooth(-1.5, 2.5, line)
    elif kind == "valley":
        top = top + ledges(np.clip(np.abs(x + fbm(x, z, 22, 2, seed=m.seed + seed + 6) * 8) - m.w * .22, 0, None) * 1.3, seed=m.seed)
    elif kind == "harbour":
        top = np.where(z > 0, level - drop * smooth(0, m.d * .35, z + fbm(x, z, 14, 2, seed=m.seed + seed) * 4) - 2, top)
    elif kind not in ("plot", "city", "mountain"):
        raise ValueError(f"unknown landform {kind!r}")
    lift = np.full(x.shape, -99.0)
    for i, nodes in enumerate(ridges):
        lift = np.maximum(lift, ridge(m, nodes, slope, seed=seed + 5 * i))
    if len(ridges):
        lift = ledges(lift + fbm(x, z, 11, 3, seed=m.seed + seed + 8) * 6 * smooth(2, 16, lift), seed=m.seed)
        top = np.maximum(top, level + lift * (smooth(-1, 12, edge) * .8 + .2 if kind == "island" else 1))
    if margin:
        w = smooth(margin + 6, margin, side)
        top = top * (1 - w) + level * w
    return Land(np.clip(top, 2, m.h - 4), under, inside, edge, level)


def raise_land(m: Map, land: Land, layers=(), rock="stone", shift=3.4, calm=None, snow=None, seed=0):
    """Fill the land. Steep parts are read through a shift that changes with height, which gives overhangs, shelves and
    gullies instead of straight pipes. calm = mask of columns that must stay exact (building plots, a wall to be carved).
    layers = [(block, depth), ...] lie on slopes flatter than about 45 degrees; snow = height from which snow covers them."""
    top, h = land.top, np.arange(m.h)[:, None, None]
    steep = np.hypot(*np.gradient(ndblur(top, 2)))
    loose = smooth(.7, 1.6, steep) * (land.top > land.level - 60)
    if calm is not None:
        loose = loose * (1 - ndblur(calm.astype(float), 2).clip(0, 1))
        loose[calm] = 0
    zs, xs = np.mgrid[0:m.d, 0:m.w]
    whole, low, high = np.round(top).astype(int), np.round(land.under).astype(int), int(top.max()) + 1
    solid = np.zeros_like(m.a, bool)
    for y in range(high + 1):
        if shift and loose.any():
            f = np.full(top.shape, y / 3.2)
            sx = (value_noise(xs / 9, zs / 9, f, seed=m.seed + seed + 91) + .45 * value_noise(zs / 4, xs / 4, f * 1.7, seed=m.seed + 92)) * shift * loose
            sz = (value_noise(xs / 9, zs / 9, f, seed=m.seed + seed + 93) + .45 * value_noise(zs / 4, xs / 4, f * 1.7, seed=m.seed + 94)) * shift * loose
            jx, jz = np.clip(np.round(xs + sx).astype(int), 0, m.w - 1), np.clip(np.round(zs + sz).astype(int), 0, m.d - 1)
            solid[y] = (y <= whole[jz, jx]) & (y >= low) & land.inside
        else:
            solid[y] = (y <= whole) & (y >= low) & land.inside
    y, z, x = np.nonzero(solid & (h >= 0))
    m.paint(y, z + m.z0, x + m.x0, rock)
    if layers or snow is not None:
        top_ = m.surface()
        slope = np.stack([np.roll(top_, s, ax) for ax in (0, 1) for s in (1, -1)])
        easy = land.inside & (top_ - slope.min(0) <= 1) & (slope.max(0) - top_ <= 3)
        done = 0
        for block, thick in layers:
            for k in range(done, done + thick):
                z, x = np.nonzero(easy & (top_ - 1 - k > low))
                m.paint(top_[z, x] - 1 - k, z + m.z0, x + m.x0, block)
            done += thick
        if snow is not None:
            ragged = top_ + fbm(xs, zs, 9, 2, seed=m.seed + 31) * 7
            z, x = np.nonzero(land.inside & (ragged > snow) & (top_ - slope.min(0) <= 2) & (top_ < m.h))
            for k in (1, 2):
                m.paint(top_[z, x] - k, z + m.z0, x + m.x0, "snow_block")
            flat = np.nonzero(easy & (ragged > snow) & (top_ < m.h))
            for q in range(5):
                sel = (top[flat] * 7).astype(int) % 5 == q
                m.paint(top_[flat][sel], flat[0][sel] + m.z0, flat[1][sel] + m.x0, f"snow[layers={1 + q}]", keep=True)
    return m


def ndblur(field, r=2):
    """Mean over a (2r + 1) square."""
    out = np.zeros(field.shape, float)
    for dz in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out += np.roll(field, (dz, dx), (0, 1))
    return out / (2 * r + 1) ** 2


def scree(m: Map, where, block=None, reach=4, seed=0):
    """Loose stones at the foot of rock faces: cones that get thinner away from the wall."""
    block = block or mix(("cobblestone", 3), ("andesite", 2), ("gravel", 1), ("mossy_cobblestone", 1), size=2)
    top = m.surface()
    high = top.copy()
    for _ in range(reach):
        high = np.max([high, *(np.roll(high, s, ax) - 1.2 for ax in (0, 1) for s in (1, -1))], 0)
    pile = np.clip((high - top) * .35 * (value_noise(m.gx / 5, m.gz / 5, seed=m.seed + seed) + .35), 0, 3).astype(int)
    for z, x in np.argwhere(where & (pile > 0) & (top > 0)).tolist():
        for k in range(pile[z, x]):
            m.set(x + m.x0, top[z, x] + k, z + m.z0, block, keep=True)
    d.firm_ground(m)


# ================================================================== rooms in rock
class Dig:
    """Halls, caves, tunnels and shafts in solid rock. Describe all of them first, then cut() lines every one and only then
    removes the rock, so that no room walls up its neighbour. Names become marks."""

    def __init__(self, m: Map):
        self.m, self.rooms, self.y = m, {}, np.arange(m.h)[:, None, None]

    def _room(self, name, air, order=None, lining=None, thick=2, **more):
        if name in self.rooms:
            raise ValueError(f"room {name!r} exists already")
        self.rooms[name] = {"air": air, "lining": lining if lining is not None else (order_of(order).body if order else None), "order": order_of(order) if order else None, "thick": thick, **more}
        return self

    def hall(self, name, x1, z1, x2, z2, y, height=6, vault="barrel", rise=None, bay=8, axis=None, order="dwarven", lining=None, floor=True, ribs=True, glow=True, thick=2):
        """Rectangular hall. height = walls up to the vault, rise = height of the vault on top. vault: flat, barrel, pointed,
        groin (two crossing vaults per bay), dome, coffer (flat with sunken fields). axis = direction of the ridge.
        glow = a cornice under the vault with lights set into the wall above it, and a lit boss in every bay."""
        m = self.m
        x1, x2, z1, z2 = min(x1, x2), max(x1, x2), min(z1, z2), max(z1, z2)
        axis = axis or ("x" if x2 - x1 >= z2 - z1 else "z")
        mx, mz, hx, hz = (x1 + x2) / 2, (z1 + z2) / 2, (x2 - x1) / 2 + .5, (z2 - z1) / 2 + .5
        rise = rise if rise is not None else {"flat": 0, "coffer": 1}.get(vault, round(min(hx, hz)))
        inside = (m.gx >= x1) & (m.gx <= x2) & (m.gz >= z1) & (m.gz <= z2)
        across, along = ((m.gz - mz) / hz, m.gx - mx) if axis == "x" else ((m.gx - mx) / hx, m.gz - mz)
        length = hx if axis == "x" else hz
        count = max(1, round(2 * length / bay))
        cell = 2 * length / count                                             # bays fitted to the length
        phase = (along + length) / cell
        local = (phase - np.floor(phase)) * 2 - 1
        seam = np.abs(np.abs(local) * cell / 2 - cell / 2) <= .55 if count > 1 else np.zeros(inside.shape, bool)
        seam |= np.abs(np.abs(along) - length + .5) < .3
        if vault == "dome":
            top = height + rise * np.sqrt(np.clip(1 - ((m.gx - mx) / hx) ** 2 - ((m.gz - mz) / hz) ** 2, 0, 1))
            seam = (np.abs(m.gx - mx) < .6) | (np.abs(m.gz - mz) < .6)
        elif vault == "groin":
            one, two = _arch(across, "pointed"), _arch(local, "pointed")
            top = height + rise * np.maximum(one, two)
            seam |= np.abs(one - two) < .11
        elif vault == "coffer":
            step = 4
            top = height + ((np.abs((m.gx - round(mx)) % step) != 0) & (np.abs((m.gz - round(mz)) % step) != 0)) * rise
            seam = np.zeros(inside.shape, bool)
        else:
            top = height + rise * _arch(across, {"barrel": "round"}.get(vault, vault))
        top = np.round(top).astype(int)
        air = inside[None] & (self.y >= y) & (self.y < y + top[None])
        self._room(name, air, order, lining, thick, kind="hall", box=(x1, z1, x2, z2), y=y, height=height, top=top, inside=inside, rib=seam & inside if ribs else None, floor=floor, glow=glow, axis=axis, bays=[round(-length + cell * k + (mx if axis == "x" else mz)) for k in range(count + 1)])
        return self

    def cave(self, name, x, z, rx, rz, y, height=9, rough=.3, lining=None, seed=0):
        """Natural cavern with an even floor, leaning walls and a rough ceiling."""
        m = self.m
        ys = self.y - y
        q = ((m.gx - x) / rx) ** 2 + ((m.gz - z) / rz) ** 2 + (np.clip(ys - 2, 0, None) / max(1, height - 2)) ** 2
        lo, hi = max(0, y), min(m.h, y + height + 5)
        noise = np.zeros(m.a.shape)
        yy, zz, xx = np.mgrid[lo:hi, 0:m.d, 0:m.w]
        noise[lo:hi] = value_noise(xx / 5.0, yy / 3.6, zz / 5.0, seed=m.seed + seed + 70) + .5 * value_noise(xx / 2.6, yy / 2.4, zz / 2.6, seed=m.seed + seed + 71)
        air = (q + noise * rough < 1) & (ys >= 0) & (self.y < hi)
        return self._room(name, air, None, lining, 2, kind="cave", box=(round(x - rx), round(z - rz), round(x + rx), round(z + rz)), y=y, centre=(round(x), y, round(z)))

    def tunnel(self, name, points, width=3, height=4, vault="pointed", rise=None, order=None, lining=None, stairs="stone_brick", thick=1):
        """Passage along points [(x, y, z), ...]; y may change: it gets steps. vault = flat, barrel, pointed or rough (mine)."""
        m = self.m
        line = curve(points, .5)
        best, floor, course = np.full(m.gx.shape, 1e9), np.zeros(m.gx.shape), np.zeros(m.gx.shape, int)
        for i, (px, py, pz) in enumerate(line):
            far = np.hypot(m.gx - px, m.gz - pz)
            near = far < best - 1e-6
            best[near], floor[near], course[near] = far[near], py, i
        rough = value_noise(m.gx / 3, m.gz / 3, seed=m.seed + 5) if vault == "rough" else 0
        rise = rise if rise is not None else {"flat": 0, "rough": 1}.get(vault, max(1, round(width / 2)))
        inside = best <= width / 2 + rough * .45
        level = np.round(floor).astype(int)
        top = height + np.round(rise * _arch(best / (width / 2 + .3), {"rough": "round", "barrel": "round"}.get(vault, vault)) + rough * .7).astype(int)
        air = inside[None] & (self.y >= level[None]) & (self.y < (level + top)[None])
        return self._room(name, air, order, lining, thick, kind="tunnel", level=level, inside=inside, stairs=stairs, line=line, course=course, y=int(round(points[0][1])), floor=bool(order), centre=tuple(int(round(v)) for v in line[len(line) // 2]))

    def shaft(self, name, x, z, r, y1, y2, lining=None, order=None):
        """Upright round shaft between two levels."""
        air = (np.hypot(self.m.gx - x, self.m.gz - z) <= r + .3)[None] & (self.y >= min(y1, y2)) & (self.y < max(y1, y2))
        return self._room(name, air, order, lining, 1, kind="shaft", y=min(y1, y2), centre=(x, min(y1, y2), z))

    def shelter(self, land: Land, rock=6, spread=9.0, skip=()) -> Land:
        """Lift the land so that every room has at least `rock` blocks above it. Call it after describing the rooms and before
        raise_land(). skip = names that lead outside (gate tunnels)."""
        m = self.m
        for name, r in self.rooms.items():
            if name in skip:
                continue
            columns = r["air"].any(0)
            need = np.where(columns, m.h - np.argmax(r["air"][::-1], 0) + rock, -99.0)
            wide = columns
            for _ in range(rock):                                             # and as much beside it
                wide = wide | np.roll(wide, 1, 0) | np.roll(wide, -1, 0) | np.roll(wide, 1, 1) | np.roll(wide, -1, 1)
            need = np.where(wide, need[columns].max() if columns.any() else -99, -99.0)
            for _ in range(int(spread)):
                need = np.max([need, *(np.roll(need, s, ax) - 2.5 for ax in (0, 1) for s in (1, -1))], 0)
            hills = need + fbm(m.gx, m.gz, 9, 2, seed=m.seed + 30) * 3
            land.top = np.maximum(land.top, np.where(need > land.top, np.minimum(np.maximum(hills, need), m.h - 5), land.top))
        return land

    def refresh(self):
        """Move the marks of all rooms to free floor. Call it after furnishing."""
        for name, r in self.rooms.items():
            self.m.marks[name] = _free(self.m, *self._middle(r))

    def _middle(self, r):
        if r["kind"] == "hall":
            x1, z1, x2, z2 = r["box"]
            return (x1 + x2) // 2, r["y"], (z1 + z2) // 2
        return r["centre"]

    def cover(self, least=3) -> list[str]:
        """Rooms that come too close to the open air: [(text), ...]. Run by cut(); call it earlier to plan."""
        out, solid = [], self.m.a > 0
        dug = np.zeros_like(solid)
        for r in self.rooms.values():
            dug |= r["air"]
        sky = ~np.logical_or.accumulate((solid & ~dug)[::-1], 0)[::-1]
        for name, r in self.rooms.items():
            columns = r["air"].any(0)
            peak = self.m.h - 1 - np.argmax(r["air"][::-1], 0)
            above = np.cumsum((solid | dug)[::-1], 0)[::-1]
            rock = np.where(columns, np.take_along_axis(above, np.clip(peak + 1, 0, self.m.h - 1)[None], 0)[0], 999)
            thin = columns & (rock < least)
            if thin.any() and r["kind"] != "shaft":
                z, x = np.argwhere(thin)[len(np.argwhere(thin)) // 2]
                out.append(f"{name}: only {int(rock[thin].min())} blocks of rock above {int(thin.sum())} columns, for example at {x + self.m.x0} {z + self.m.z0}")
            beside = np.zeros_like(dug)
            for axis in (1, 2):
                for s in (1, -1):
                    beside |= np.roll(r["air"], s, axis)
            gap = beside & ~solid & ~dug & sky
            if gap.any() and r["kind"] in ("hall", "cave"):
                y, z, x = np.argwhere(gap)[len(np.argwhere(gap)) // 2]
                out.append(f"{name}: breaks through the side of the rock near {x + self.m.x0} {y} {z + self.m.z0}")
        return out

    def cut(self, least=3) -> list[str]:
        """Line all rooms, remove the rock, add ribs, floors and steps. Returns the warnings of cover()."""
        m, warnings = self.m, self.cover(least)
        for r in self.rooms.values():
            if r["lining"] is None:
                continue
            ring = r["air"]
            for _ in range(r["thick"]):
                ring = _grow(ring)
            y, z, x = np.nonzero(ring & ~r["air"] & (m.a > 0))
            m.paint(y, z + m.z0, x + m.x0, r["lining"])
        for r in self.rooms.values():
            m.a[r["air"]] = 0
            m.rooms |= r["air"]
        for r in self.rooms.values():
            o = r["order"]
            if r["kind"] == "hall":
                self._ribs(r)
                x1, z1, x2, z2 = r["box"]
                if r["floor"] and o:
                    inlay(m, x1, z1, x2, z2, r["y"] - 1, o)
                if r["glow"] and o:
                    self._cove(r)
            elif r["kind"] == "tunnel":
                self._steps(r)
        self.refresh()
        return warnings

    def _ribs(self, r):
        """Arches of darker stone that stand one block out of the vault, with a light in every crossing."""
        m, o = self.m, r["order"]
        if r["rib"] is None or o is None:
            return
        for z, x in np.argwhere(r["rib"]).tolist():
            y = r["y"] + int(r["top"][z, x])
            if y < m.h and m.a[y, z, x]:
                m.set(x + m.x0, y, z + m.z0, fam(o.edge))
                if y - 1 >= r["y"] + r["height"] - 1:
                    m.set(x + m.x0, y - 1, z + m.z0, o.light if r["glow"] and (x + 2 * z) % 9 == 0 else fam(o.edge))

    def _cove(self, r):
        """Cornice all round at the foot of the vault, lights in the wall above it, a boss in the middle of every bay."""
        m, o, (x1, z1, x2, z2) = self.m, r["order"], r["box"]
        y = r["y"] + r["height"] - 1
        for look in DIRS:
            dx, dz = DIRS[look]
            line = [(x, z1 if dz > 0 else z2) for x in range(x1, x2 + 1)] if dz else [(x1 if dx > 0 else x2, z) for z in range(z1, z2 + 1)]
            for i, (x, z) in enumerate(line):
                if not mb.is_full(m.name(x - dx, y, z - dz)) or m.get(x, y, z) != "air" or m.name(x - dx, y, z - dz) == "air":
                    continue
                m.set(x, y, z, f"{fam(o.edge, 'stairs')}[facing={d.OPP[look]},half=top]")
                if i % 4 == 2 and m.get(x, y + 1, z) == "air" and mb.is_full(m.name(x - dx, y + 1, z - dz)) and m.name(x - dx, y + 1, z - dz) != "air":
                    m.set(x - dx, y + 1, z - dz, o.light)
        bays = r["bays"]
        body = fam(o.edge)
        for look in DIRS:                                                     # dark foot of the walls, pilasters under the ribs
            dx, dz = DIRS[look]
            long_wall = (r["axis"] == "x") == bool(dz)
            line = [(x, z1 if dz > 0 else z2) for x in range(x1, x2 + 1)] if dz else [(x1 if dx > 0 else x2, z) for z in range(z1, z2 + 1)]
            middle = ((x1 + x2) // 2) if dz else ((z1 + z2) // 2)
            for x, z in line:
                p = x if dz else z
                wall = [m.get(x - dx, h, z - dz) for h in range(r["y"], y)]
                for k in range(min(2, len(wall))):
                    if wall[k] != "air" and mb.is_full(wall[k].partition("[")[0]):
                        m.set(x - dx, r["y"] + k, z - dz, o.dark)
                foot = p in bays[1:-1] if long_wall else abs(p - middle) % 8 == 5
                if foot and "air" not in wall and y - r["y"] >= 4:
                    for h in range(r["y"], y + 1):
                        m.set(x, h, z, fam(o.band) if h in (r["y"] + 2, y - 2) and y - r["y"] > 5 else body)
        for a, b in zip(bays, bays[1:]):
            x, z = ((a + b) // 2, (z1 + z2) // 2) if r["axis"] == "x" else ((x1 + x2) // 2, (a + b) // 2)
            top = r["y"] + int(r["top"][z - m.z0, x - m.x0])
            if m.get(x, top, z) != "air":
                m.set(x, top, z, o.light)

    def _steps(self, r):
        m = self.m
        inside, level = r["inside"], r["level"].copy()
        for z, x in np.argwhere(inside).tolist():                             # where the passage enters a deeper room, that room's floor counts
            while m.a[level[z, x] - 1, z, x] == 0 and r["level"][z, x] - level[z, x] < 6 and level[z, x] > 1:
                level[z, x] -= 1
        o = r["order"]
        for z, x in np.argwhere(inside).tolist():
            y = int(level[z, x])
            if r["floor"] and o and m.a[y - 1, z, x] and y == r["level"][z, x]:
                m.set(x + m.x0, y - 1, z + m.z0, o.floor)
            ways = [f for f, (dx, dz) in DIRS.items() if 0 <= z + dz < m.d and 0 <= x + dx < m.w and inside[z + dz, x + dx] and level[z + dz, x + dx] == y + 1]
            if ways and r["stairs"]:
                tx, _, tz = np.gradient(r["line"], axis=0)[r["course"][z, x]]
                best = max(ways, key=lambda f: abs(DIRS[f][0] * tx + DIRS[f][1] * tz))
                if m.a[y, z, x]:
                    continue
                m.set(x + m.x0, y, z + m.z0, f"{fam(r['stairs'], 'stairs')}[facing={best}]")
                for k in (1, 2, 3):
                    if m.a[y + k, z, x]:
                        m.set(x + m.x0, y + k, z + m.z0, "air")

    def columns(self, name, inset=3, kind="square", r=1, every=1, **more):
        """Two rows of columns under the ribs of a hall. inset = distance from the wall. Returns their places."""
        h = self.rooms[name]
        x1, z1, x2, z2 = h["box"]
        out = []
        for p in h["bays"][1:-1:every]:
            for q in ((z1 + inset, z2 - inset) if h["axis"] == "x" else (x1 + inset, x2 - inset)):
                x, z = (p, q) if h["axis"] == "x" else (q, p)
                column(self.m, x, h["y"], z, None, h["order"], kind, r, **more)
                out.append((x, z))
        return out


def _grow(mask):
    from map_render import _shift_or
    return _shift_or(mask)


def _free(m, x, y, z):
    probe = type("P", (), {"marks": {}, "get": m.get})()
    d._mark(probe, "p", x, y, z, reach=6)
    return probe.marks["p"]


def inlay(m: Map, x1, z1, x2, z2, y, order="dwarven", field=6):
    """Stone floor with a border, bands and a lit medallion in every field. y = height of the floor blocks."""
    o = order_of(order)
    mx, mz = (x1 + x2) // 2, (z1 + z2) // 2
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if m.get(x, y + 1, z) != "air" or m.get(x, y, z) == "air":
                continue
            rim = min(x - x1, x2 - x, z - z1, z2 - z)
            a, b = (x - mx) % field, (z - mz) % field
            p, q = min(a, field - a), min(b, field - b)
            block = o.floor
            if rim == 0 or rim == 2:
                block = fam(o.edge)
            elif rim == 1:
                block = fam(o.band) if (x + z) % 4 == 0 else o.dark
            elif p == field // 2 or q == field // 2:
                block = fam(o.edge)
            elif p + q == 0:
                block = o.light
            elif p + q == 1:
                block = fam(o.band)
            m.set(x, y, z, block)


def brighten(m: Map, start, target=5, lamp="lantern", floor_light=None, spacing=7, rounds=8, where=None) -> int:
    """Light every dark roofed place a player can reach: lanterns on chains where the ceiling is lower than 12, otherwise a glowing
    floor tile (floor_light) with a lantern on a post beside walls. Returns the number of lamps. Run it before the last checks."""
    floor_light = floor_light or "ochre_froglight"
    placed = 0
    for _ in range(rounds):
        feet = m.reach(start)
        solid = np.array([mb.is_full(p.partition("[")[0]) and i > 0 for i, p in enumerate(m.palette)])[m.a]
        roof = np.logical_or.accumulate(solid[::-1], 0)[::-1]
        light = m.light()
        dark = feet & roof & (light < target) & (m.a == 0)
        if where is not None:
            dark &= where
        spots = np.argwhere(dark)
        if not len(spots):
            break
        done = []
        order = np.argsort(light[dark] * 10 + rand(spots[:, 2], spots[:, 1], seed=3) * 5)
        for y, z, x in spots[order].tolist():
            if any(abs(y - b) < 4 and math.hypot(x - a, z - c) < spacing for a, b, c in done):
                continue
            X, Z = x + m.x0, z + m.z0
            room = next((k for k in range(1, 13) if m.get(X, y + k, Z) != "air"), None)
            if room and room >= 4 and mb.is_full(m.name(X, y + room, Z)):
                d.hang_lamp(m, X, y, Z, lamp, low=min(4, room - 1))
            elif m.name(X, y - 1, Z) in BLOCKS and mb.is_full(m.name(X, y - 1, Z)):
                m.set(X, y - 1, Z, floor_light)
            else:
                continue
            done.append((x, y, z))
            placed += 1
        if not done:
            break
    return placed


# ================================================================== columns, statues, fire
def column(m: Map, x, y, z, height=None, order="castle", kind="square", r=1, lamps=True):
    """Free column from floor to ceiling (height=None measures it). kind: square (chamfered), round, cluster (gothic bundle), twist."""
    o = order_of(order)
    if height is None:
        height = next((k for k in range(2, m.h - y) if m.get(x, y + k, z) != "air" and m.get(x, y + k + 1, z) != "air"), None)
        if height is None:
            return 0
    cells = [(a, b) for a in range(-r - 1, r + 2) for b in range(-r - 1, r + 2)]
    for k in range(height):
        head, foot = height - k <= 3, k < 2
        for a, b in cells:
            p, q = max(abs(a), abs(b)), min(abs(a), abs(b))
            core = p <= r
            if kind == "round":
                core = math.hypot(a, b) <= r + .35
            elif kind == "cluster":
                core = p <= r and p + q <= r + .5 or p == r + 1 and q == 0
            elif kind == "twist":
                turn = (k + (0 if a >= 0 else 2)) % 4
                core = p <= r and not (p == r and q == r and (a * b > 0) == (turn < 2))
            if foot or head:
                core = p <= r
            if not core:
                continue
            block = fam(o.edge) if foot or head else fam(o.band) if k in (4, height - 6) and height > 13 else o.body
            if kind == "square" and r > 1 and p == q == r and not (foot or head):
                block = fam(o.edge, "wall")
            elif kind == "cluster" and p == r + 1:
                block = fam(o.edge, "wall")
            m.set(x + a, y + k, z + b, block)
    for look in DIRS:
        s = Side(m, x, y, z, look)
        for u in range(-r - 1, r + 2):
            corner = abs(u) == r + 1
            s(u, 0, r + 1, fam(o.edge, "slab") if corner else f"{fam(o.edge, 'stairs')}[facing=!]", keep=True)
            s(u, height - 1, r + 1, fam(o.edge, "slab") + "[type=top]" if corner else f"{fam(o.edge, 'stairs')}[half=top,facing=!]", keep=True)
        if lamps and height > 7:
            s(0, height - 3, r, o.light)
            if height > 14:
                s(0, 5, r + 1, f"{fam(o.edge, 'stairs')}[half=top,facing=!]", keep=True)
                s(0, 6, r + 1, o.lamp if o.lamp in BLOCKS and "lantern" in o.lamp else "lantern", keep=True)
    return height


# part: (from u, to u, from h, to h, from o, to o, material); u is mirrored; b body, d dark, e edge, c band, g gold, w pale stone, l light
FIGURES = {
    "dwarf": [(0, 6, 0, 0, -4, 5, "e"), (0, 5, 1, 2, -4, 4, "d"), (0, 1, 1, 1, 4, 4, "g"), (2, 4, 3, 4, -2, 3, "e"), (2, 4, 5, 8, -2, 2, "b"), (0, 1, 3, 8, -2, 0, "d"), (0, 4, 9, 9, -2, 3, "d"), (0, 4, 10, 10, -3, 3, "e"), (0, 1, 10, 10, 4, 4, "g"), (0, 4, 11, 16, -2, 2, "b"),
              (5, 7, 13, 16, -2, 2, "b"), (5, 7, 17, 17, -2, 2, "e"), (5, 6, 18, 18, -1, 1, "c"), (6, 7, 10, 12, -1, 2, "b"), (4, 6, 10, 12, 2, 4, "b"), (3, 4, 11, 12, 4, 5, "c"), (0, 3, 17, 21, -2, 2, "b"), (0, 3, 13, 18, 3, 3, "w"), (0, 2, 11, 16, 3, 4, "w"), (0, 1, 9, 15, 4, 5, "w"), (0, 0, 8, 9, 5, 5, "g"),
              (1, 3, 18, 18, 4, 4, "w"), (0, 0, 18, 19, 3, 4, "b"), (1, 1, 20, 20, 2, 2, "l"), (2, 3, 20, 20, 2, 2, "e"), (0, 3, 21, 21, 3, 3, "e"), (0, 4, 22, 22, -3, 3, "e"), (0, 3, 23, 24, -2, 2, "c"), (0, 2, 25, 25, -1, 1, "c"), (0, 0, 22, 26, 3, 3, "g"), (0, 0, 26, 26, -1, 2, "g"), (4, 5, 23, 23, 0, 0, "w"), (5, 5, 24, 26, 0, 0, "w")],
    "guard": [(0, 5, 0, 1, -4, 4, "e"), (1, 3, 2, 3, -1, 2, "e"), (1, 2, 4, 10, -1, 1, "b"), (0, 3, 9, 12, -1, 1, "d"), (0, 3, 13, 13, -2, 2, "c"), (0, 3, 14, 21, -1, 1, "b"), (0, 1, 14, 20, 2, 2, "e"), (4, 5, 18, 20, -1, 1, "b"), (4, 6, 21, 21, -2, 2, "e"), (4, 5, 13, 17, -1, 1, "b"), (2, 4, 13, 14, 2, 3, "b"), (0, 1, 12, 14, 3, 4, "e"),
              (0, 1, 22, 22, -1, 1, "b"), (0, 2, 23, 27, -2, 2, "b"), (0, 1, 24, 25, 3, 3, "d"), (1, 1, 25, 25, 2, 2, "l"), (0, 2, 27, 27, -2, 3, "e"), (0, 1, 28, 28, -1, 2, "c"), (0, 0, 28, 30, -2, 1, "g"), (4, 6, 2, 18, -3, -2, "d")],
}
TOOLS = {
    "axe": [(0, 0, 2, 13, "stripped_dark_oak_log[axis=y]"), (1, 3, 3, 5, "e"), (1, 2, 6, 6, "e"), (4, 4, 3, 5, "iron_block"), (0, 0, 14, 14, "g")],
    "hammer": [(0, 0, 2, 13, "stripped_dark_oak_log[axis=y]"), (0, 3, 3, 5, "e"), (3, 3, 4, 4, "c"), (4, 4, 3, 5, "iron_block"), (0, 0, 14, 14, "g")],
    "sword": [(0, 1, 2, 2, "iron_block"), (0, 0, 2, 11, "iron_block"), (1, 1, 5, 10, "light_gray_concrete"), (0, 3, 12, 12, "g"), (0, 0, 13, 15, "e"), (0, 0, 16, 16, "g")],
    "staff": [(0, 0, 2, 24, "stripped_dark_oak_log[axis=y]"), (0, 1, 25, 25, "g"), (0, 0, 26, 26, "l")],
    "none": [],
}


def colossus(m: Map, x, y, z, look="south", figure="dwarf", tool="axe", order="dwarven", pale="calcite"):
    """Stone giant leaning on his tool. dwarf: 27 high, 15 wide, 10 deep; guard: 31 high, 13 wide. y = first free block."""
    s, o = Side(m, x, y, z, look), order_of(order)
    blocks = {"b": o.body, "d": o.dark, "e": fam(o.edge), "c": fam(o.band), "g": o.gold, "w": mix((pale, 5), ("polished_diorite", 1), size=1.4), "l": o.light}
    parts = FIGURES[figure]
    for u1, u2, h1, h2, o1, o2, what in parts:
        for side in (1, -1):
            s.fill(side * u1, h1, o1, side * u2, h2, o2, blocks[what])
    front = 6 if figure == "dwarf" else 4
    for u1, u2, h1, h2, what in TOOLS[tool]:
        for side in (1, -1):
            s.fill(side * u1, h1, front, side * u2, h2, front, blocks.get(what, what))
    stairs = f"{fam(o.edge, 'stairs')}[facing=!]"                              # soften the largest steps
    plinth = 6 if figure == "dwarf" else 5
    for u in range(-plinth, plinth + 1):
        s(u, 1 if figure == "dwarf" else 2, 5 if figure == "dwarf" else 4, stairs, keep=True)
    others = [v for k, v in m.marks.items() if k.startswith("statue")]
    if s.at(0, 0, 9) not in others:
        m.marks[f"statue {len(others) + 1}" if others else "statue"] = s.at(0, 0, 9)
    return s


def brazier(m: Map, x, y, z, order="dwarven", large=False):
    """Fire bowl. large = 3 x 3 with a lava heart behind a high rim."""
    o = order_of(order)
    if not large:
        m.set(x, y, z, fam(o.edge, "wall"))
        m.set(x, y + 1, z, fam(o.edge))
        m.set(x, y + 2, z, "campfire")
        return
    m.box(x - 1, y, z - 1, x + 1, y, z + 1, fam(o.edge))
    m.box(x - 1, y + 1, z - 1, x + 1, y + 1, z + 1, fam(o.edge))
    m.set(x, y + 1, z, "lava")
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx or dz:
                m.set(x + dx, y + 2, z + dz, fam(o.edge, "wall") if dx and dz else o.bars)


def chandelier(m: Map, x, y, z, r=3, tiers=1, order="dwarven", kind="ring"):
    """Hanging crown of lights, 2r + 1 wide; y = its lowest ring. kind: ring or cross. Needs a ceiling above."""
    o = order_of(order)
    top = next((k for k in range(y + 2, m.h) if m.get(x, k, z) != "air"), None)
    if top is None:
        return False
    lamp = o.lamp if "lantern" in o.lamp and o.lamp != "sea_lantern" else "lantern"
    for k in range(y, top):
        m.set(x, k, z, "iron_chain")
    for t in range(tiers):
        q, h = max(1, r - 2 * t), y + 3 * t
        if h >= top - 1:
            break
        if kind == "ring":
            for i in range(int(q * 8)):
                a = i * math.pi / (q * 4)
                m.set(x + math.cos(a) * q, h, z + math.sin(a) * q, fam(o.band, "slab"))
        for look in DIRS:
            s = Side(m, x, h, z, look)
            for k in range(1, q):
                s(0, 0, k, fam(o.edge, "wall") if q < 3 else fam(o.edge, "slab"))
            s(0, 0, q, fam(o.band))
            s(0, 1, q, lamp)
            s(0, -1, q, f"{lamp}[hanging=true]")
            if q > 2 and kind == "ring":
                e = round(q * .7071)
                s(e, 0, e, fam(o.band))
                s(e, 1, e, lamp)
        m.set(x, h, z, fam(o.edge))
    m.set(x, y - 1, z, o.light)
    return True


# ================================================================== forge, mine, cellar
def lava_fall(m: Map, x, y, z, look="south", top=8, half=1, order="dwarven"):
    """Lava from a carved mouth in the wall into a railed basin. x, y, z = floor in front of the wall, `top` = height of the mouth.
    The basin is closed, so nothing spreads."""
    s, o = Side(m, x, y, z, look), order_of(order)
    stone = fam(o.edge)
    for u in range(-half - 1, half + 2):
        side = abs(u) > half
        for q in range(0, 3):
            s(u, -1, q, stone)
            s(u, 0, q, stone if side or q == 2 else "lava")
            for h in range(1, top + 2):
                if q or side:
                    s(u, h, q, "air") if h > 1 or not (side or q == 2) else s(u, h, q, fam(o.edge, "wall") if side and q == 2 else o.bars)
        for h in range(0, top + 3):
            s(u, h, -1, stone if side or h in (top + 1, top + 2) else o.dark)
            s(u, h, -2, stone)
            s(u, h, -3, stone)
        if side:
            for h in range(1, top + 1):
                s(u, h, 0, fam(o.edge, "wall"))
            s(u, top + 1, 0, fam(o.band))
        else:
            s(u, top, -2, "lava")
            s(u, top, -1, "lava[level=1]")
            for h in range(1, top + 1):
                s(u, h, 0, "lava[level=8]" if h < top else "lava[level=2]")
            s(u, top + 1, 0, f"{fam(o.edge, 'stairs')}[half=top,facing=!]")
    m.marks.setdefault("lava fall", _free(m, *(round(v) for v in s.at(0, 0, 4))))


def great_forge(m: Map, x, y, z, r=6, order="dwarven", chimney=True):
    """Centre piece: round dais, ring of lava under grates, hearth behind bars, hood and a chimney up to the ceiling, four work places."""
    o = order_of(order)
    grate = "waxed_copper_grate"
    for dx in range(-r - 1, r + 2):
        for dz in range(-r - 1, r + 2):
            q = math.hypot(dx, dz)
            if q > r + .4:
                continue
            m.set(x + dx, y, z + dz, fam(o.edge, "slab") if q > r - .6 else fam(o.band) if q > r - 1.6 else fam(o.edge))
            if r - 2.8 < q <= r - 1.6:
                m.set(x + dx, y, z + dz, grate)
                m.set(x + dx, y - 1, z + dz, "lava")
                m.set(x + dx, y - 2, z + dz, fam(o.edge))
            elif q <= r - .6:
                m.set(x + dx, y - 1, z + dz, fam(o.edge))
    for h in range(1, 7):
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                a, b = abs(dx), abs(dz)
                rim = max(a, b) == 2
                block = fam(o.edge) if a == b == 2 or rim and h in (1, 6) else o.bars if rim and min(a, b) < 2 else "magma_block" if h == 1 else "lava" if h == 2 else "air"
                m.set(x + dx, y + h, z + dz, block)
    for look in DIRS:
        s = Side(m, x, y, z, look)
        for u in range(-3, 4):
            s(u, 7, 3, f"{fam(o.band, 'stairs')}[facing=!]")
            s(u, 6, 3, fam(o.edge, "slab") + "[type=top]" if abs(u) != 3 else fam(o.edge, "wall"))
        for u in range(-2, 3):
            s(u, 7, 2, fam(o.band))
            s(u, 8, 2, f"{fam(o.band, 'stairs')}[facing=!]")
        for u, h, q, b in ((0, 1, 3, "anvil[facing=>]"), (-2, 1, 3, "blast_furnace[facing=@,lit=true]"), (2, 1, 3, "smithing_table" if look in ("north", "south") else "water_cauldron[level=3]"), (3, 1, 3, fam(o.edge, "wall"))):
            s(u, h, q, b)
    m.box(x - 1, y + 7, z - 1, x + 1, y + 8, z + 1, fam(o.edge))
    if chimney:
        k = y + 9
        while k < m.h - 1 and any(m.get(x + a, k, z + b) == "air" for a in (-1, 0, 1) for b in (-1, 0, 1)):
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    m.set(x + a, k, z + b, fam(o.band) if (k - y) % 6 == 4 else o.dark if a * b else o.body, keep=True)
            if (k - y) % 6 == 4:
                for look in DIRS:
                    for u in (-1, 0, 1):
                        Side(m, x, k, z, look)(u, 0, 2, f"{fam(o.band, 'stairs')}[half=top,facing=!]", keep=True)
            k += 1
    m.marks.setdefault("forge", (x, y, z + r + 2))


def mine_frames(m: Map, points, every=6, half=1, height=4, wood="spruce", track=True, lamp="lantern"):
    """Timber frames, planks on the floor and a cart track along a tunnel. points as given to Dig.tunnel(); the tunnel
    must be at least height + 1 high, or lamps and beams get in the way of the steps."""
    line = curve(points, .5)
    step = np.gradient(line, axis=0)
    cells = []
    for (x, y, z) in line:
        c = (round(x), round(y), round(z))
        if not cells or c != cells[-1]:
            if cells and cells[-1][0] != c[0] and cells[-1][2] != c[2]:
                cells.append((c[0], c[1], cells[-1][2]))
            cells.append(c)
    if track and len({c[1] for c in cells}) == 1:
        spots = {(c[0], c[2]) for c in cells}
        for x, y, z in cells:
            if m.get(x, y, z) != "air" or not mb.is_full(m.name(x, y - 1, z)):
                continue
            near = {k: (x + v[0], z + v[1]) in spots for k, v in DIRS.items()}
            ends = [k for k in ("north", "south", "east", "west") if near[k]][:2]
            shape = {frozenset(("north", "south")): "north_south", frozenset(("east", "west")): "east_west", frozenset(("south", "east")): "south_east", frozenset(("south", "west")): "south_west", frozenset(("north", "west")): "north_west", frozenset(("north", "east")): "north_east"}.get(frozenset(ends), "north_south" if near["north"] or near["south"] else "east_west")
            m.set(x, y, z, f"rail[shape={shape}]")
    for i in range(every, len(line) - every // 2, 2 * every):
        x, y, z = (round(v) for v in line[i])
        look = max(DIRS, key=lambda q: DIRS[q][0] * step[i][0] + DIRS[q][1] * step[i][2])
        s = Side(m, x, y, z, look)
        for u in (-half - 1, half + 1):
            for h in range(height):
                s(u, h, 0, f"stripped_{wood}_log[axis=y]")
        for u in range(-half - 1, half + 2):
            s(u, height, 0, f"{wood}_log[axis=>]")
        for u, f in ((-half, "<"), (half, ">")):
            s(u, height - 1, 0, f"{wood}_stairs[half=top,facing={f}]") if half else None
        if lamp:
            s(0, height - 1, 0, f"{lamp}[hanging=true]")


def headframe(m: Map, x, y, z, height=9, wood="spruce", order="dwarven"):
    """Winding tower over a shaft of radius 2: four legs, crossbeams, wheel, cage on a chain."""
    o = order_of(order)
    for a in (-3, 3):
        for b in (-3, 3):
            for h in range(height):
                m.set(x + a, y + h, z + b, f"stripped_{wood}_log")
            m.set(x + a, y, z + b, fam(o.edge))
    for h in (height // 2, height - 1):
        for q in range(-3, 4):
            for a, b, axis in ((q, -3, "x"), (q, 3, "x"), (-3, q, "z"), (3, q, "z")):
                m.set(x + a, y + h, z + b, f"{wood}_log[axis={axis}]" if abs(q) < 3 else f"stripped_{wood}_log")
    for q in range(-3, 4):
        m.set(x + q, y + height - 1, z, f"{wood}_log[axis=x]")
        for b in (-2, 2):
            m.set(x + q, y + height - 1, z + b, f"{wood}_slab[type=top]")
    for i in range(24):
        a = i * math.pi / 12
        m.set(x + math.cos(a) * 2.2, y + height + 1.4 + math.sin(a) * 2.2, z, fam(o.band))
    m.set(x, y + height + 1, z, "iron_block")
    for a in (-1, 1):
        m.set(x + a, y + height + 1, z, "iron_chain[axis=x]")
    for h in range(3, height - 1):
        m.set(x, y + h, z, "iron_chain")
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            m.set(x + a, y - 1, z + b, f"{wood}_slab[type=top]")
            if a and b:
                for h in (0, 1):
                    m.set(x + a, y + h, z + b, "iron_bars")
            m.set(x + a, y + 2, z + b, f"{wood}_slab")
    m.set(x, y + 1, z, "lantern[hanging=true]")


def cask(m: Map, x, y, z, look="south", r=2, length=5, wood="spruce", order="dwarven"):
    """Giant barrel on its side with hoops, tap and a tub. x, z = middle of its front."""
    s, o = Side(m, x, y + r, z, look), order_of(order)
    for q in range(-length + 1, 1):
        for u in range(-r - 1, r + 2):
            for h in range(-r, r + 1):
                far = math.hypot(u, h)
                if far <= r + .45:
                    s(u, h, q, fam(o.band) if q in (-1, 2 - length) and far > r - .6 else ("dark_oak" if q in (0, 1 - length) else wood) + "_planks")
        for u, f in ((-r, "<"), (r, ">")):
            s(u, -r, q, f"{wood}_stairs[facing={f}]")
    s(0, -1, 1, "tripwire_hook[facing=@]")
    s(0, -r, 1, "water_cauldron[level=2]")


def still(m: Map, x, y, z, r=2, order="dwarven"):
    """Brewing kettle: firebox, copper belly, domed lid, pipe to the ceiling."""
    o = order_of(order)
    for h, q, b in ((0, r + .3, fam(o.edge)), (1, r + .3, fam(o.band)), (2, r + .3, "waxed_copper_block"), (3, r + .3, fam(o.band)), (4, r - .6, fam(o.band)), (5, max(0, r - 1.6), fam(o.band))):
        m.disc(x, y + h, z, q, b)
    h = 6
    while m.get(x, y + h, z) == "air" and h < 18:
        m.set(x, y + h, z, "lightning_rod")
        h += 1
    for look in DIRS:
        s = Side(m, x, y, z, look)
        s(0, 0, r + 1, "furnace[facing=@,lit=true]" if look in ("south", "east") else f"{fam(o.edge, 'stairs')}[facing=!]", keep=True)
        s(0, 2, r + 1, "iron_trapdoor[open=true,facing=@]", keep=True)


# ================================================================== castles, domes, ruins
def curtain_wall(m: Map, points, height=9, width=3, order="castle", gate=None, base=None):
    """Defensive wall with a walk behind battlements. points = [(x, z), ...] corners; pieces should run along x or z.
    gate = (x, z) of an opening five wide. A closed ring (last point = first) faces outwards; on an open line the outside is on
    the left when you follow the points. base = first block above the ground, for pieces on different levels that are built one by one
    (measured if omitted, and then a neighbouring piece or a tree counts as ground)."""
    o = order_of(order)
    half, fixed = width // 2, base
    if points[0] == points[-1] and sum(x1 * z2 - x2 * z1 for (x1, z1), (x2, z2) in zip(points, points[1:])) < 0:
        points = points[::-1]
    land = m.surface()                                                        # before the first piece stands: walls must not climb on each other

    def ground(x, z):
        return int(land[z - m.z0, x - m.x0]) if m.inside(x, 0, z) else -1

    for (x1, z1), (x2, z2) in zip(points, points[1:]):
        look = {(1, 0): "north", (-1, 0): "south", (0, 1): "east", (0, -1): "west"}[(int(np.sign(x2 - x1)) if abs(x2 - x1) >= abs(z2 - z1) else 0, 0 if abs(x2 - x1) >= abs(z2 - z1) else int(np.sign(z2 - z1)))]
        n = max(abs(x2 - x1), abs(z2 - z1))
        base = fixed if fixed is not None else max(ground(round(x1 + (x2 - x1) * k / max(1, n)), round(z1 + (z2 - z1) * k / max(1, n))) for k in range(n + 1))
        for k in range(n + 1):
            x, z = round(x1 + (x2 - x1) * k / max(1, n)), round(z1 + (z2 - z1) * k / max(1, n))
            s = Side(m, x, base, z, look)
            for q in range(-half, half + 1):
                px, _, pz = s.at(0, 0, q)
                low = ground(px, pz)
                for h in range(min(0, low - base) - 1 if low > 0 else -1, height):
                    s(0, h, q, o.dark if h < 2 else o.body)
                s(0, height, q, o.floor)
                for h in range(1, 4):
                    s(0, height + h, q, "air")
            s(0, 0, half + 1, f"{fam(o.edge, 'stairs')}[facing=!]", keep=True)
            s(0, height - 1, half + 1, f"{fam(o.edge, 'stairs')}[half=top,facing=!]")
            s(0, height, half + 1, o.body)
            s(0, height + 1, half + 1, o.body)
            if k % 4 < 2:
                s(0, height + 2, half + 1, o.body)
                s(0, height + 3, half + 1, fam(o.edge, "slab"))
            if k % 8 == 4 and height > 5:
                s(0, 3, half, "air")
                s(0, 4, half, "air")
                s(0, 4, half - 1, o.light if k % 16 == 4 else o.dark)
                s(0, 3, half, o.bars)
                s(0, 4, half, o.bars)
            if k % 10 == 5:
                s(0, height + 1, -half, "lantern")
        if gate:
            for u in range(-3, 4):
                gx, gz = gate
                s = Side(m, gx, base, gz, look)
                if min(x1, x2) - 1 <= gx <= max(x1, x2) + 1 and min(z1, z2) - 1 <= gz <= max(z1, z2) + 1:
                    for q in range(-half - 1, half + 2):
                        for h in range(0, 7):
                            if abs(u) <= 2 and h < 4 + round(2 * _arch(u / 2.8, "round")):
                                s(u, h, q, "air")
                            elif q == half + 1 and h < 6 + (abs(u) < 3):
                                s(u, h, q, fam(o.edge))
                    s(u, 5, half - 1, o.bars) if abs(u) <= 1 else None


def dome(m: Map, x, y, z, r, kind="round", block="waxed_oxidized_cut_copper", ribs=None, tip="gold_block", thick=1):
    """Hollow dome on a round or square drum. kind: round, onion, pointed. y = its lowest row. Returns the height above its tip."""
    high = {"round": r, "onion": r * 1.55, "pointed": r * 1.5}[kind]
    ys, zs, xs = np.mgrid[0:int(high) + 2, -r - 2:r + 3, -r - 2:r + 3]
    t = ys / high
    if kind == "round":
        wide = r * np.sqrt(np.clip(1 - t * t, 0, 1))
    elif kind == "pointed":
        wide = r * np.clip(1 - t ** 1.6, 0, 1) ** .8
    else:
        wide = r * np.interp(t, (0, .12, .3, .5, .68, .82, .93, 1), (.86, 1.0, 1.1, .98, .66, .32, .12, .03))
    far = np.hypot(xs, zs)
    shell = (far <= wide + .35) & ((far > wide - thick - .15) | (ys >= high - 1)) & (ys <= high)
    m.paint(ys[~shell & (far <= wide)] + y, zs[~shell & (far <= wide)] + round(z), xs[~shell & (far <= wide)] + round(x), "air")
    m.paint(ys[shell] + y, zs[shell] + round(z), xs[shell] + round(x), block if callable(block) else fam(block) if block not in BLOCKS else block)
    if ribs:
        angle = np.arctan2(zs, xs)
        on = shell & (np.abs(np.sin(angle * 4)) * far < .8) & (far > 1)
        m.paint(ys[on] + y, zs[on] + round(z), xs[on] + round(x), ribs)
    top = y + int(high) + 1
    for k in range(2):
        m.set(x, top + k, z, tip)
    m.set(x, top + 2, z, "lightning_rod")
    return top + 3


def ruin(m: Map, x1, y1, z1, x2, y2, z2, amount=.45, rubble=True, vines=True, seed=0) -> int:
    """Let a finished building decay: walls crumble from the top, holes in the roof, moss, vines, rubble around it.
    Then call sweep() to drop pieces that lost their support. Returns the number of blocks removed."""
    d.weather(m, x1, y1, z1, x2, y2, z2, min(.8, amount + .2), seed=seed)
    gone = 0
    top = m.surface()
    for y in range(y2, y1, -1):
        f = (y - y1) / max(1, y2 - y1)
        for z in range(z1, z2 + 1):
            for x in range(x1, x2 + 1):
                if m.get(x, y, z) == "air":
                    continue
                n = value_noise(x / 4.5, y / 5.5, z / 4.5, seed=m.seed + seed + 3) * .5 + .5
                if n < amount * (.45 + 1.3 * f):
                    m.set(x, y, z, "air")
                    gone += 1
    if rubble:
        for z in range(z1 - 3, z2 + 4):
            for x in range(x1 - 3, x2 + 4):
                g = m.ground(x, z, y1 + 3)
                if 0 < g <= y1 + 3 and rand(x, z, seed=m.seed + seed) < .16 * (1 + amount) and m.get(x, g, z) == "air" and top[z - m.z0, x - m.x0] > 0:
                    m.set(x, g, z, ("mossy_cobblestone", "cobblestone_slab", "mossy_stone_brick_slab", "cobblestone", "fern")[int(rand(z, x, seed=seed) * 5)] if m.name(x, g - 1, z) in d.SOIL or rand(x, z, seed=9) < .7 else "mossy_cobblestone")
    if vines:
        d.drape(m, (y1 + y2) // 2, max(2, (y2 - y1) // 2), .35, length=(2, 5), where=(m.gx >= x1 - 1) & (m.gx <= x2 + 1) & (m.gz >= z1 - 1) & (m.gz <= z2 + 1), seed=seed)
    return gone


def main() -> None:
    import argparse
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    print("orders     ", *ORDERS, "\nvaults      flat barrel pointed groin dome coffer; tunnels also rough\nlandforms   plot island mountain cliff valley harbour underground city\nemblems     sun hammer star shield eye rose\nfigures    ", *FIGURES, "with", *TOOLS,
          "\ncolumns     square round cluster twist\nparts       gate_front column colossus brazier chandelier lava_fall great_forge mine_frames headframe cask still curtain_wall dome ruin brighten inlay\nhouse styles", *d.STYLES)


if __name__ == "__main__":
    main()

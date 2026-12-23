"""Build Minecraft maps in Python and export them as .schem, world regions, or a web preview.

    from map_builder import Map, fbm
    m = Map(96, 80, 96, seed=7)                      # width X, height Y, depth Z; x and z are centred on 0
    top = 30 + fbm(m.gx, m.gz, 24, 4, seed=1) * 6    # height field
    m.terrain(top, [("grass_block", 1), ("dirt", 3), ("stone", 999)])
    m.tree(12, m.ground(12, 5), 5, "oak")
    m.set(0, 31, 0, "lantern")
    m.finish()                                       # joins fences, walls, panes and stair corners
    m.save_schem("spawn.schem")

Blocks are state strings: "oak_stairs[facing=east,half=top]". Missing properties take the game's
defaults and unknown names raise at once, because every state is checked against the block list
of the target version. North is -Z, east is +X. Needs numpy.
"""

from __future__ import annotations

import gzip
import json
import math
import re
import struct
import zlib
from collections import deque
from contextlib import contextmanager
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
REGISTRY = json.loads((DATA / "block-states-1.21.11.json").read_text(encoding="utf-8"))
BLOCKS, DATA_VERSION = REGISTRY["blocks"], REGISTRY["data_version"]
DIRS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPP = {"north": "south", "south": "north", "west": "east", "east": "west"}
CCW = {"north": "west", "west": "south", "south": "east", "east": "north"}
WET = {"seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column"}
_PLANTS = re.compile(
    r"(sapling|_tulip|orchid|allium|bluet|daisy|cornflower|lily_of|dandelion|poppy|torchflower|grass$|fern|dead_bush|bush$|rose|peony|lilac|sunflower|petals|wildflowers|leaf_litter|"
    r"mushroom$|fungus|(?<!mangrove_)roots|sprouts|vine|lichen|kelp$|kelp_plant|seagrass|coral$|coral_fan|_fan$|pickle|cane|bamboo$|crop|wheat|carrots|potatoes|beetroots|lily_pad|dripleaf|spore|eyeblossom|propagule|hanging_moss)")
_PARTIAL = re.compile(
    r"(air$|water|lava|_slab|_stairs|fence|_wall$|wall_|pane|bars|chain|(?<!sea_)(?<!_o_)lantern|torch|carpet|button|lever|sign|banner|pressure|door|ladder|rail|candle|campfire|head|skull|pot$|potted|"
    r"cake|bell|brewing|cauldron|hopper|lectern|enchanting|anvil|grindstone|stonecutter|rod|bed$|bud|cluster|decorated_pot|chest|^snow$|cobweb|scaffolding|egg|composter|cocoa|conduit|(?<!book)shelf$|statue|string|tripwire|repeater|comparator|redstone_wire|heavy_core|dripstone$|azalea$|path$|farmland|daylight|frame)")


# Blocks that need stored data. Without it chests, beds, signs, banners, heads and pots are invisible when a chunk is loaded from disk.
_ENTITY = [(re.compile(p), i) for p, i in (
    (r"^trapped_chest$", "trapped_chest"), (r"^ender_chest$", "ender_chest"), (r"chest$", "chest"), (r"hanging_sign$", "hanging_sign"), (r"_sign$", "sign"), (r"_banner$", "banner"), (r"_bed$", "bed"),
    (r"(_head|_skull)$", "skull"), (r"campfire$", "campfire"), (r"(bee_nest|beehive)$", "beehive"), (r"copper_golem_statue$", "copper_golem_statue"), (r"shulker_box$", "shulker_box"),
    (r"^(barrel|furnace|blast_furnace|smoker|bell|lectern|decorated_pot|chiseled_bookshelf|brewing_stand|enchanting_table|hopper|dispenser|dropper|beacon|conduit|jukebox|daylight_detector)$", None),
    (r"(?<!book)shelf$", "shelf"))]
GLOW = {"beacon": 15, "glowstone": 15, "sea_lantern": 15, "shroomlight": 15, "lantern": 15, "jack_o_lantern": 15, "campfire": 15, "lava": 15, "lava_cauldron": 15, "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15,
        "conduit": 15, "torch": 14, "wall_torch": 14, "end_rod": 14, "copper_torch": 14, "copper_wall_torch": 14, "soul_lantern": 10, "soul_campfire": 10, "soul_torch": 10, "soul_wall_torch": 10, "crying_obsidian": 10, "enchanting_table": 7,
        "ender_chest": 7, "glow_lichen": 7, "redstone_torch": 7, "amethyst_cluster": 5, "magma_block": 3, "firefly_bush": 2, "brewing_stand": 1, "brown_mushroom": 1}


def block_entity(name: str) -> str | None:
    """Id of the block entity a block needs, or None."""
    return next((i or name for rule, i in _ENTITY if rule.search(name)), None)


def light_level(state: str) -> int:
    """Block light 0..15 given off by a state."""
    name, props = parse(state)
    if props.get("lit") == "false":
        return 0
    if name == "light":                                               # the invisible light block
        return int(props.get("level", 15))
    if "candle" in name:
        return 3 * int(props.get("candles", 1)) if props.get("lit") == "true" else 0
    if name == "sea_pickle":
        return 3 + 3 * int(props.get("pickles", 1)) if props.get("waterlogged") == "true" else 0
    if name.startswith("cave_vines"):
        return 14 if props.get("berries") == "true" else 0
    if name.endswith(("furnace", "smoker", "redstone_lamp")):
        return (15 if name == "redstone_lamp" else 13) if props.get("lit") == "true" else 0
    if name.endswith("copper_bulb"):
        return {"": 15, "exposed": 12, "weathered": 8, "oxidized": 4}.get(name.removeprefix("waxed_").removesuffix("copper_bulb").strip("_"), 15) if props.get("lit") == "true" else 0
    return 15 if name.endswith("copper_lantern") else GLOW.get(name, 0)


def spread_light(source, solid) -> np.ndarray:
    """Let light 0..15 spread from cell to cell, one level per step; solid cells keep only what they emit."""
    level = source.copy()
    for _ in range(15):
        best = level.copy()
        for axis in range(3):
            lo, hi = [slice(None)] * 3, [slice(None)] * 3
            lo[axis], hi[axis] = slice(None, -1), slice(1, None)
            np.maximum(best[tuple(lo)], level[tuple(hi)] - 1, out=best[tuple(lo)])
            np.maximum(best[tuple(hi)], level[tuple(lo)] - 1, out=best[tuple(hi)])
        best[solid] = source[solid]
        if (best == level).all():
            break
        level = best
    return level


def day_light(solid, water) -> np.ndarray:
    """Daylight 0..15 in every cell. It falls straight down through air and glass without loss; the first block of water ends
    that: from there it loses one level per block, also in the air below. A hall under a few blocks of sea is therefore dark."""
    stopped = np.logical_or.accumulate((solid | water)[::-1], 0)[::-1]
    return spread_light(np.where(stopped, 0, 15).astype(np.int8), solid)


def parse(state: str) -> tuple[str, dict[str, str]]:
    name, _, rest = state.removeprefix("minecraft:").partition("[")
    return name, dict(p.split("=") for p in rest.rstrip("]").split(",") if p)


def canonical(state: str) -> str:
    """Complete and check a block state. Leaves become persistent so they never decay."""
    name, props = parse(state)
    if name not in BLOCKS:
        raise ValueError(f"unknown block {name!r} in {REGISTRY['version']}")
    allowed, default = BLOCKS[name]
    full = dict(default)
    if name.endswith("_leaves"):
        full["persistent"] = "true"
    for key, value in props.items():
        if key not in allowed or value not in allowed[key]:
            raise ValueError(f"{name}: bad property {key}={value}; allowed {allowed.get(key, sorted(allowed))}")
        full[key] = value
    return name + (f"[{','.join(f'{k}={full[k]}' for k in sorted(full))}]" if full else "")


WET = ("water", "bubble_column", "seagrass", "tall_seagrass", "kelp", "kelp_plant")      # blocks that are water themselves


def is_full(name: str) -> bool:
    """True for blocks with six solid faces (leaves count as not full: fences do not join them)."""
    return not (_PARTIAL.search(name) or _PLANTS.search(name) or name.endswith("_leaves"))


# ------------------------------------------------------------------ noise
def _hash(*parts, seed=0):
    n = np.uint32(seed * 374761393 & 0xFFFFFFFF)
    with np.errstate(over="ignore"):
        for k, p in zip((668265263, 2246822519, 3266489917), parts):
            n = (n ^ (np.asarray(p).astype(np.int64) & 0xFFFFFFFF).astype(np.uint32)) * np.uint32(k)
            n ^= n >> np.uint32(15)
        n = n * np.uint32(2654435761)
        n ^= n >> np.uint32(16)
    return n


def rand(*parts, seed=0):
    """Repeatable random number 0..1 for each integer coordinate."""
    return _hash(*parts, seed=seed) / 4294967295.0


def value_noise(*coords, seed=0):
    """Smooth noise -1..1 at any number (1-3) of coordinate arrays."""
    coords = [np.asarray(c, float) for c in coords]
    base = [np.floor(c).astype(np.int64) for c in coords]
    frac = [c - b for c, b in zip(coords, base)]
    frac = [f * f * f * (f * (f * 6 - 15) + 10) for f in frac]
    total = 0.0
    for corner in range(1 << len(coords)):
        weight, index = 1.0, []
        for axis, (b, f) in enumerate(zip(base, frac)):
            bit = corner >> axis & 1
            weight = weight * (f if bit else 1 - f)
            index.append(b + bit)
        total = total + weight * rand(*index, seed=seed)
    return total * 2 - 1


def fbm(*args, seed=0, gain=0.5):
    """Layered noise -1..1: fbm(x, z, size, octaves) or fbm(x, y, z, size, octaves)."""
    *coords, size, octaves = args
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(int(octaves)):
        total = total + amp * value_noise(*[np.asarray(c, float) / size * 2 ** o + 17.3 * o for c in coords], seed=seed + o)
        norm += amp
        amp *= gain
    return total / norm


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(*pairs, size=3.0, seed=0):
    """Material picker with clusters: mix(("stone", 5), ("andesite", 2)). Use wherever a block is accepted."""
    names = [p[0] for p in pairs]
    edges = np.cumsum([p[1] for p in pairs], dtype=float)
    edges /= edges[-1]

    def pick(x, y, z):
        n = value_noise(np.asarray(x) / size, np.asarray(y) / size, np.asarray(z) / size, seed=seed) * 0.72 + rand(x, y, z, seed=seed + 9) * 0.56 - 0.28
        u = np.clip(0.5 + n * 0.62, 0, 0.9999)
        return np.searchsorted(edges, u, side="right"), names
    return pick


def enclosed(free) -> np.ndarray:
    """Cells of a flat mask that no path of straight steps joins with its border: ponds, courtyards, holes."""
    out = np.zeros_like(free)
    out[0], out[-1], out[:, 0], out[:, -1] = free[0], free[-1], free[:, 0], free[:, -1]
    while True:
        more = grow(out, 1) & free
        if (more == out).all():
            return free & ~out
        out = more


def grow(mask, steps: int) -> np.ndarray:
    """A flat mask, wider by a number of straight steps."""
    out = mask.copy()
    for _ in range(steps):
        more = out.copy()
        more[1:] |= out[:-1]
        more[:-1] |= out[1:]
        more[:, 1:] |= out[:, :-1]
        more[:, :-1] |= out[:, 1:]
        out = more
    return out


class Map:
    """Block grid indexed [y, z, x]. Public coordinates: x and z centred on 0, y from 0 up."""

    def __init__(self, width: int, height: int, depth: int, seed: int = 0, module: bool = False):
        """module=True: air you write on purpose is remembered, and stamp() cuts it out of the target (rooms, doorways)."""
        self.w, self.h, self.d, self.seed = width, height, depth, seed
        self.x0, self.z0 = -(width // 2), -(depth // 2)
        self.a = np.zeros((height, depth, width), np.uint16)
        self.palette = ["air"]
        self._ids = {"air": 0}
        zs, xs = np.mgrid[0:depth, 0:width]
        self.gx, self.gz = xs + self.x0, zs + self.z0
        self.marks: dict[str, tuple[float, float, float]] = {}
        self.biome = "minecraft:plains"
        self.ceiling = None                                   # see level()
        self.outside = 0                                      # blocks written beyond the border and lost
        self.over, self.wants = 0, 0                          # how many of them were above the top, and the height that would hold them
        self.data: dict[tuple[int, int, int], dict] = {}      # block entity data by map position: signs, banners, books, shelves
        self.entities: list[tuple[float, float, float, float, str, dict]] = []   # x, y, z, yaw, id, nbt: see save_entities()
        self.carved = np.zeros(self.a.shape, bool) if module else None
        self.rooms = np.zeros(self.a.shape, bool)             # air cut by stamped modules: keep=True stays out, so no branch grows into a house

    # -------------------------------------------------------------- access
    def id(self, state: str) -> int:
        if state not in self._ids:
            full = canonical(state)
            if full not in self._ids:
                self._ids[full] = len(self.palette)
                self.palette.append(full)
            self._ids[state] = self._ids[full]
        return self._ids[state]

    def inside(self, x, y, z) -> bool:
        return 0 <= x - self.x0 < self.w and 0 <= z - self.z0 < self.d and 0 <= y < self.h

    def get(self, x, y, z) -> str:
        x, y, z = round(x), round(y), round(z)
        return self.palette[self.a[y, z - self.z0, x - self.x0]] if self.inside(x, y, z) else "air"

    def is_solid(self, x, y, z) -> bool:
        """True for a block that stops a player; air, plants, light and carpets do not."""
        n = self.name(x, y, z)
        return not (n in ("air", "light", "water", "snow") or _PLANTS.search(n) or n.endswith("carpet"))

    def name(self, x, y, z) -> str:
        return self.get(x, y, z).partition("[")[0]

    def paint(self, ys, zs, xs, block, keep=False, only=None):
        """Write many cells (map coordinates). block: a state or a mix(). keep skips filled cells; only = set of names to replace."""
        xs, ys, zs = (np.asarray(v).astype(int).ravel() for v in np.broadcast_arrays(xs, ys, zs))
        ok = (ys >= 0) & (ys < self.h) & (zs >= self.z0) & (zs < self.z0 + self.d) & (xs >= self.x0) & (xs < self.x0 + self.w)
        if block != "air" and not ok.all():
            self.outside += int((~ok).sum())
            self._above(ys[(ys >= self.h) & (xs >= self.x0) & (xs < self.x0 + self.w) & (zs >= self.z0) & (zs < self.z0 + self.d)])
        xs, ys, zs = xs[ok], ys[ok], zs[ok]
        index = (ys, zs - self.z0, xs - self.x0)
        if keep or only is not None:
            now = self.a[index]
            allowed = [i for i, p in enumerate(self.palette) if (p.partition("[")[0] in only if only is not None else i == 0)]
            sel = np.isin(now, allowed)
            if only is None:
                sel &= ~self.rooms[index]
            xs, ys, zs = xs[sel], ys[sel], zs[sel]
            index = (ys, zs - self.z0, xs - self.x0)
        if self.carved is not None:
            self.carved[index] = block == "air"
        if callable(block):
            which, names = block(xs, ys, zs)
            self.a[index] = np.array([self.id(n) for n in names], np.uint16)[which]
        else:
            self.a[index] = self.id(block)

    def set(self, x, y, z, block, keep=False, data=None):
        """One block. data = block entity content, for example sign_text("Shop")."""
        x, y, z = round(x), round(y), round(z)
        if not self.inside(x, y, z):
            if block != "air":
                self.outside += 1
                if y >= self.h and self.inside(x, 0, z):
                    self._above(np.array([y]))
            return
        i = (y, z - self.z0, x - self.x0)
        if keep and (self.a[i] or self.rooms[i]):
            return
        if callable(block):
            which, names = block(np.array([x]), np.array([y]), np.array([z]))
            block = names[int(which[0])]
        self.a[i] = self.id(block)
        if self.carved is not None:
            self.carved[i] = block == "air"
        if data is not None:
            self.data[(x, y, z)] = data

    def _above(self, ys):
        if len(ys):
            self.over, self.wants = self.over + len(ys), max(self.wants, int(ys.max()) + 1)

    def raise_top(self, height: int):
        """More empty room above. What is built stays where it is."""
        more = min(384, height) - self.h                      # a world has 384 blocks from bottom to top
        if more > 0:
            up = lambda a: None if a is None else np.concatenate([a, np.zeros((more, self.d, self.w), a.dtype)])      # noqa: E731
            self.a, self.rooms, self.carved = up(self.a), up(self.rooms), up(self.carved)
            self.h += more

    def box(self, x1, y1, z1, x2, y2, z2, block, hollow=False, keep=False, only=None):
        x1, x2, y1, y2, z1, z2 = (round(v) for v in (*sorted((x1, x2)), *sorted((y1, y2)), *sorted((z1, z2))))
        ys, zs, xs = np.mgrid[y1:y2 + 1, z1:z2 + 1, x1:x2 + 1]
        if hollow:
            shell = (xs == x1) | (xs == x2) | (zs == z1) | (zs == z2) | (ys == y1) | (ys == y2)
            ys, zs, xs = ys[shell], zs[shell], xs[shell]
        self.paint(ys, zs, xs, block, keep=keep, only=only)

    def blob(self, x, y, z, rx, ry=None, rz=None, block="stone", rough=0.0, keep=False, only=None, seed=0):
        """Ellipsoid with a noisy edge."""
        ry, rz = ry or rx, rz or rx
        ys, zs, xs = np.mgrid[math.floor(y - ry * 1.4):math.ceil(y + ry * 1.4) + 1, math.floor(z - rz * 1.4):math.ceil(z + rz * 1.4) + 1, math.floor(x - rx * 1.4):math.ceil(x + rx * 1.4) + 1]
        r = np.sqrt(((xs - x) / rx) ** 2 + ((ys - y) / ry) ** 2 + ((zs - z) / rz) ** 2)
        if rough:
            r = r + rough * value_noise(xs / 2.6, ys / 2.6, zs / 2.6, seed=self.seed + seed)
        hit = r <= 1
        self.paint(ys[hit], zs[hit], xs[hit], block, keep=keep, only=only)

    def disc(self, x, y, z, r, block, height=1, keep=False, only=None, ring=0.0):
        """Filled circle, or a ring of the given width."""
        zs, xs = np.mgrid[math.floor(z - r):math.ceil(z + r) + 1, math.floor(x - r):math.ceil(x + r) + 1]
        dist = np.hypot(xs - x, zs - z)
        hit = (dist <= r + 0.35) & ((dist > r - ring + 0.35) if ring else True)
        for k in range(height):
            self.paint(np.full(hit.sum(), round(y) + k), zs[hit], xs[hit], block, keep=keep, only=only)

    def tube(self, points, radius, block, keep=False, only=None):
        """Thick curve through points [(x, y, z), ...]; radius is a number or (start, end). Logs follow the direction."""
        points = np.asarray(curve(points), float)
        r0, r1 = radius if isinstance(radius, tuple) else (radius, radius)
        step = np.gradient(points, axis=0)
        for k, (p, s) in enumerate(zip(points, step)):
            r = r0 + (r1 - r0) * k / max(1, len(points) - 1)
            state = block
            if isinstance(block, str) and "axis" in BLOCKS.get(parse(block)[0], ({},))[0] and "axis=" not in block:
                state = f"{block}[axis={'xyz'[int(np.argmax(np.abs(s) * (1, 1.05, 1)))]}]"
            if r < 0.8:
                self.set(*p, state, keep=keep)
            else:
                self.blob(*p, r, block=state, keep=keep, only=only)

    # -------------------------------------------------------------- ground
    @contextmanager
    def level(self, y):
        """Work inside a cave or on one floor of a building:  with m.level(70): d.boulders(m, 4, 9); m.scatter(...)

        ground(), surface() and everything that uses them (roads, props, scatter, free spots) then see only what lies below
        block height y, and treat a column whose block just below y is solid as wall. Choose y a little under the ceiling."""
        before, self.ceiling = self.ceiling, int(y)
        try:
            yield self
        finally:
            self.ceiling = before

    def terrain(self, top, layers, where=None, under=None):
        """Fill columns up to the height field. layers = [(block, thickness), ...] from the surface down.
        under = lowest y per column (array) for floating islands."""
        top = np.round(top).astype(int)
        where = np.ones_like(top, bool) if where is None else where
        low = np.zeros_like(top) if under is None else np.round(under).astype(int)
        ys = np.arange(self.h)[:, None, None]
        depth = top[None] - ys
        solid = where[None] & (depth >= 0) & (ys >= low[None])
        done = 0
        for block, thick in layers:
            hit = solid & (depth >= done) & (depth < done + thick)
            y, z, x = np.nonzero(hit)
            self.paint(y, z + self.z0, x + self.x0, block)
            done += thick

    def ground(self, x, z, start=None) -> int:
        """First free y above the highest solid, non-plant, non-leaf block; -1 for an empty column."""
        x, z = round(x), round(z)
        if not self.inside(x, 0, z):
            return -1
        column = self.a[:, z - self.z0, x - self.x0]
        if self.ceiling is not None:
            start = self.ceiling - 1 if start is None else min(start, self.ceiling - 1)
            if self._hard()[column[self.ceiling - 1]]:
                return -1
        for y in range(self.h - 1 if start is None else start, -1, -1):
            if column[y]:
                n = self.palette[column[y]].partition("[")[0]
                if not (_PLANTS.search(n) or n.endswith(("_leaves", "_log", "_wood")) or n in ("snow", "water", "light")):
                    return y + 1
        return -1

    def fill_pits(self, rounds=2):
        """Raise single-block holes in open ground to the level of their neighbours."""
        for _ in range(rounds):
            top = self.surface()
            sides = np.sort(np.stack([np.roll(top, s, ax) for ax in (0, 1) for s in (1, -1)]), 0)
            hz, hx = np.nonzero((top > 1) & (sides[1] > top) & (sides[1] - top <= 3))
            for z, x in zip(hz, hx):
                y = top[z, x]
                if self.a[y, z, x] == 0 or _PLANTS.search(self.palette[self.a[y, z, x]].partition("[")[0]):
                    self.a[y:sides[1][z, x], z, x] = self.a[y - 1, z, x]

    def _hard(self) -> np.ndarray:
        """Per palette entry: does it count as ground?"""
        if getattr(self, "_hard_table", (0,))[0] != len(self.palette):
            names = [p.partition("[")[0] for p in self.palette]
            self._hard_table = len(names), np.array([i > 0 and not (_PLANTS.search(n) or n.endswith(("_leaves", "_log", "_wood")) or n in ("snow", "water")) for i, n in enumerate(names)])
        return self._hard_table[1]

    def surface(self) -> np.ndarray:
        """Ground height (first free y) of every column as an array [z, x]; -1 where there is none."""
        soft = np.array([bool(i == 0 or _PLANTS.search(p.partition("[")[0]) or p.partition("[")[0].endswith(("_leaves", "_log", "_wood")) or p.partition("[")[0] in ("snow", "water")) for i, p in enumerate(self.palette)])
        solid = ~soft[self.a[:self.ceiling]]
        top = np.where(solid.any(0), len(solid) - np.argmax(solid[::-1], 0), -1)
        return np.where(solid[-1], -1, top) if self.ceiling is not None else top

    def path(self, points, width, block, edge=None, carve=3, seed=0, on=("grass_block", "dirt", "sand", "snow_block", "podzol", "coarse_dirt", "moss_block", "stone", "red_sand", "dirt_path", "gravel")):
        """Walkable path that follows the ground: repaves the surface along a curve and clears plants above it."""
        pts = curve([(p[0], 0, p[-1]) for p in points])
        field = np.full((self.d, self.w), 1e9)
        for x, _, z in pts:
            np.minimum(field, np.hypot(self.gx - x, self.gz - z), out=field)
        field = field + value_noise(self.gx / 3.1, self.gz / 3.1, seed=self.seed + seed) * 0.7
        top = self.surface()
        for limit, mat in ((width / 2 + 1, edge), (width / 2, block)):
            if mat is None:
                continue
            z, x = np.nonzero((field <= limit) & (top > 0))
            y = top[z, x] - 1
            names = np.array([self.palette[i].partition("[")[0] in on or (edge is not None and limit == width / 2) for i in self.a[y, z, x]], bool)
            self.paint(y[names], z[names] + self.z0, x[names] + self.x0, mat)
            for k in range(1, carve + 1):
                self.paint(y[names] + k, z[names] + self.z0, x[names] + self.x0, "air", only=_plant_names(self))
        return field

    def scatter(self, items, density, where=None, on=("grass_block", "moss_block", "podzol", "dirt"), cluster=7.0, seed=0):
        """Sow plants in clusters on free ground. items = [(state, weight), ...]; two-block plants get both halves."""
        top = self.surface()
        noise = fbm(self.gx, self.gz, cluster, 2, seed=self.seed + seed)
        chance = rand(self.gx, self.gz, seed=self.seed + seed + 1)
        hit = (top > 0) & (top < self.h - 2) & (chance < density * np.clip(1 + noise * 1.9, 0, 3))
        if where is not None:
            hit &= where
        weights = np.cumsum([w for _, w in items], dtype=float)
        weights /= weights[-1]
        kind = np.clip(value_noise(self.gx / 4.0, self.gz / 4.0, seed=self.seed + seed + 2) * 0.6 + rand(self.gx, self.gz, seed=self.seed + seed + 3), 0, 0.9999)
        for z, x in zip(*np.nonzero(hit)):
            y = top[z, x]
            if self.palette[self.a[y - 1, z, x]].partition("[")[0] not in on or self.a[y, z, x]:
                continue
            state = items[int(np.searchsorted(weights, kind[z, x], side="right"))][0]
            name, props = parse(state)
            wx, wz = x + self.x0, z + self.z0
            if props.get("half") is None and BLOCKS[name][0].get("half") == ["upper", "lower"] and not self.a[y + 1, z, x]:
                self.set(wx, y, wz, f"{name}[half=lower]")
                self.set(wx, y + 1, wz, f"{name}[half=upper]")
            elif BLOCKS[name][0].get("half") != ["upper", "lower"]:
                if "facing" in BLOCKS[name][0] and "facing" not in props:
                    state = f"{name}[{','.join([f'{k}={v}' for k, v in props.items()] + ['facing=' + 'north south east west'.split()[int(chance[z, x] * 4e4) % 4]])}]"
                self.set(wx, y, wz, state)

    # -------------------------------------------------------------- trees
    def tree(self, x, y, z, kind="oak", size=1.0, lean=0.0, turn=None, seed=0, leaves=None, log=None):
        """Organic tree standing on y (first free block). kinds: oak, cherry, maple, birch, pine, willow, palm, dead."""
        if y < 1:
            return
        rng = np.random.default_rng(self.seed * 7919 + seed * 31 + round(x) * 131 + round(z) * 17)
        turn = rng.uniform(0, 2 * math.pi) if turn is None else turn
        spec = {"oak": ("oak_log", mix(("oak_leaves", 5), ("azalea_leaves", 1), size=4), 7), "cherry": ("cherry_log", mix(("cherry_leaves", 9), ("flowering_azalea_leaves", 0.5), size=5), 7),
                "maple": ("dark_oak_log", "oak_leaves", 9), "birch": ("birch_log", "birch_leaves", 9), "pine": ("spruce_log", "spruce_leaves", 15), "willow": ("mangrove_log", "mangrove_leaves", 8),
                "palm": ("jungle_log", "jungle_leaves", 10), "dead": ("spruce_log", None, 8)}[kind]
        log, leaf, height = log or spec[0], leaves or spec[1], spec[2] * size * rng.uniform(0.88, 1.15)
        dx, dz = math.cos(turn), math.sin(turn)
        if kind == "pine":
            self.tube([(x, y - 1, z), (x, y + height, z)], (0.9 if size > 1.1 else 0.5, 0.4), log)
            base, k = y + max(2, height * 0.16), 0
            while base + k <= y + height + 1:
                f = k / (y + height + 1 - base)
                r = (1 - f) ** 0.85 * height * 0.27 * (1.0 if k % 3 == 0 else 0.72 if k % 3 == 1 else 0.45) + 0.5
                self.disc(x + rng.uniform(-.3, .3), base + k, z + rng.uniform(-.3, .3), r, leaf, keep=True)
                k += 1
            self.set(x, y + height + 1, z, leaf if isinstance(leaf, str) else 'spruce_leaves')
            return
        if kind == "palm":
            tip = (x + dx * height * 0.35, y + height, z + dz * height * 0.35)
            self.tube([(x, y - 1, z), (x + dx * height * 0.05, y + height * 0.5, z + dz * height * 0.05), tip], 0.5, log)
            for k in range(8):
                a = turn + k * math.pi / 4 + rng.uniform(-.15, .15)
                reach = 4.5 * size * rng.uniform(0.85, 1.15)
                self.tube([tip, (tip[0] + math.cos(a) * reach * 0.55, tip[1] + 1.4, tip[2] + math.sin(a) * reach * 0.55), (tip[0] + math.cos(a) * reach, tip[1] - 1.4, tip[2] + math.sin(a) * reach)], 0.4, leaf, keep=True)
            return
        # roots, trunk with a bend, then branches that each carry foliage
        thick = max(0.5, 0.72 * size)
        bend = lean + rng.uniform(0.05, 0.16)
        crown = (x + dx * height * bend, y + height * 0.72, z + dz * height * bend)
        self.tube([(x, y - 1, z), (x - dx * 0.4, y + height * 0.32, z - dz * 0.4), crown], (thick * 1.25, thick * 0.8), log)
        for k in range(int(3 + size * 1.5)):
            a = turn + k * 2 * math.pi / int(3 + size * 1.5) + rng.uniform(-.4, .4)
            self.tube([(x, y, z), (x + math.cos(a) * thick * 2.2, y - 1, z + math.sin(a) * thick * 2.2)], 0.5, log)
        count = int({"cherry": 6, "oak": 5, "maple": 6, "birch": 3, "willow": 6, "dead": 6}[kind] * (0.7 + 0.3 * size))
        for k in range(count):
            a = turn + k * 2.4 + rng.uniform(-.3, .3)
            reach = height * {"cherry": .62, "oak": .45, "maple": .42, "birch": .25, "willow": .5, "dead": .5}[kind] * rng.uniform(.75, 1.15)
            rise = height * {"cherry": .22, "oak": .3, "maple": .4, "birch": .45, "willow": .2, "dead": .42}[kind] * rng.uniform(.7, 1.2)
            t = rng.uniform(0.55, 1)
            start = (x + dx * height * bend * t, y + height * 0.72 * t, z + dz * height * bend * t)
            end = (start[0] + math.cos(a) * reach, start[1] + rise, start[2] + math.sin(a) * reach)
            self.tube([start, (start[0] + math.cos(a) * reach * .5, start[1] + rise * .75, start[2] + math.sin(a) * reach * .5), end], 0.5, log)
            if leaf is None:
                continue
            r = {"cherry": 2.9, "oak": 2.7, "maple": 2.8, "birch": 2.1, "willow": 2.7}[kind] * size ** 0.7 * rng.uniform(.85, 1.15)
            self.blob(end[0], end[1] + .4, end[2], r * 1.15, r * (.62 if kind == "cherry" else .8), r * 1.15, leaf, rough=.38, keep=True, seed=seed + k)
            if kind in ("willow", "cherry"):
                for _ in range(int(r * (7 if kind == "willow" else 2.2))):
                    b, q = rng.uniform(0, 2 * math.pi), r * rng.uniform(.6, 1.15)
                    vx, vz, drop = end[0] + math.cos(b) * q, end[2] + math.sin(b) * q, int(rng.integers(2, 6) if kind == "willow" else rng.integers(1, 3))
                    for j in range(drop):
                        self.set(vx, end[1] - j, vz, leaf, keep=True)
        if leaf is not None:
            r = 3.0 * size ** 0.7
            self.blob(crown[0], crown[1] + height * .3, crown[2], r * 1.1, r * .75, r * 1.1, leaf, rough=.35, keep=True, seed=seed + 50)

    # -------------------------------------------------------------- buildings
    def roof(self, x1, z1, x2, z2, y, stairs, axis="x", fill=None, over=1, ridge=None, steep=1):
        """Gable roof over a rectangle. axis = direction of the ridge. fill = gable wall block. stairs = wood or stone name without '_stairs'."""
        x1, x2, z1, z2 = min(x1, x2), max(x1, x2), min(z1, z2), max(z1, z2)
        lo, hi = (z1 - over, z2 + over) if axis == "x" else (x1 - over, x2 + over)
        a0, a1 = (x1 - over, x2 + over) if axis == "x" else (z1 - over, z2 + over)
        near, far = ("south", "north") if axis == "x" else ("east", "west")
        full = {"spruce": "spruce_planks"}.get(stairs) or next((c for c in (stairs + "_planks", stairs, stairs + "s", stairs.replace("brick", "bricks"), stairs + "_block") if c in BLOCKS), None)
        level = y - over * steep
        while lo <= hi:
            for t in range(a0, a1 + 1):
                for pos, face in ((lo, near), (hi, far)):
                    px, pz = (t, pos) if axis == "x" else (pos, t)
                    if lo == hi:
                        self.set(px, level, pz, ridge or f"{stairs}_slab" if f"{stairs}_slab" in BLOCKS else full)
                        break
                    for k in range(steep):
                        self.set(px, level + k, pz, f"{stairs}_stairs[facing={face}]" if k == steep - 1 else full)
                    if t in (a0, a1) and level > y - over * steep:
                        self.set(px, level - 1, pz, f"{stairs}_stairs[facing={OPP[face]},half=top]", keep=True)
                if fill and t in (a0 + over, a1 - over):
                    for p in range(lo + 1, hi):
                        px, pz = (t, p) if axis == "x" else (p, t)
                        for k in range(steep):
                            self.set(px, level + k, pz, fill, keep=True)
            lo, hi, level = lo + 1, hi - 1, level + steep
        return level

    def pagoda_roof(self, x1, z1, x2, z2, y, stairs, over=2, curl=True, top=None):
        """Hipped roof with lifted corners; returns the height of its top."""
        x1, x2, z1, z2 = min(x1, x2) - over, max(x1, x2) + over, min(z1, z2) - over, max(z1, z2) + over
        level, ring = y, 0
        while x1 <= x2 and z1 <= z2:
            for x in range(x1, x2 + 1):
                self.set(x, level, z1, f"{stairs}_stairs[facing=south]")
                self.set(x, level, z2, f"{stairs}_stairs[facing=north]")
            for z in range(z1 + 1, z2):
                self.set(x1, level, z, f"{stairs}_stairs[facing=east]")
                self.set(x2, level, z, f"{stairs}_stairs[facing=west]")
            if ring == 0 and curl:
                for cx, sx in ((x1, -1), (x2, 1)):
                    for cz, sz in ((z1, -1), (z2, 1)):
                        self.set(cx, level + 1, cz, f"{stairs}_slab")
                        self.set(cx + sx, level + 1, cz + sz, f"{stairs}_slab")
            if ring >= 1 or x2 - x1 < 3 or z2 - z1 < 3:
                level += 1
            else:
                for x in range(x1 + 1, x2):
                    for z in range(z1 + 1, z2):
                        self.set(x, level, z, f"{stairs}_slab[type=top]", keep=True)
                level += 1 if ring else 0
                level += 0 if ring else 1
            x1, x2, z1, z2, ring = x1 + 1, x2 - 1, z1 + 1, z2 - 1, ring + 1
        if top:
            self.set((x1 + x2) / 2, level, (z1 + z2) / 2, top)
        return level

    def stamp(self, other: "Map", x, y, z, turn=0, keep=False):
        """Copy another map in with its centre at x, z and bottom at y, turned clockwise by quarter turns. A map that is too low
        for it grows; what lies beyond the sides is lost and counted in `outside`."""
        a, table = other.a, [self.id(rotate(p, turn)) for p in other.palette]
        a = np.array(table, np.uint16)[a]
        ys, zs, xs = np.nonzero(other.a)
        if len(ys) and self.carved is None:                                   # a taller tower must not lose its roof
            self.raise_top(int(ys.max()) + round(y) + 3)
        cx, cz = xs + other.x0, zs + other.z0
        for _ in range(turn % 4):
            cx, cz = -cz, cx
        px, py, pz = cx + round(x), ys + round(y), cz + round(z)
        ok = (py >= 0) & (py < self.h) & (px >= self.x0) & (px < self.x0 + self.w) & (pz >= self.z0) & (pz < self.z0 + self.d)
        self.outside += int((~ok & (py >= 0)).sum())                          # a foundation that goes below the bottom is no loss
        i = (py[ok], pz[ok] - self.z0, px[ok] - self.x0)
        v = a[ys[ok], zs[ok], xs[ok]]
        if keep:
            free = self.a[i] == 0
            i, v = tuple(q[free] for q in i), v[free]

        def move(px, pz):
            for _ in range(turn % 4):
                px, pz = -pz, px
            return px + round(x), pz + round(z)
        if other.carved is not None:
            cy, cz, cx = np.nonzero(other.carved & (other.a == 0))
            hx, hz = move(cx + other.x0, cz + other.z0)
            cy = cy + round(y)
            good = (cy >= 0) & (cy < self.h) & (hx >= self.x0) & (hx < self.x0 + self.w) & (hz >= self.z0) & (hz < self.z0 + self.d)
            self.a[cy[good], hz[good] - self.z0, hx[good] - self.x0] = 0
            self.rooms[cy[good], hz[good] - self.z0, hx[good] - self.x0] = True
            if self.carved is not None:
                self.carved[cy[good], hz[good] - self.z0, hx[good] - self.x0] = True
        self.a[i] = v
        for (dx, dy, dz), value in other.data.items():
            wx, wz = move(dx, dz)
            self.data[(wx, dy + round(y), wz)] = value
        for ex, ey, ez, yaw, kind, tags in other.entities:
            wx, wz = move(ex, ez)
            self.entities.append((wx, ey + round(y), wz, (yaw + 90 * turn) % 360, kind, tags))
        for name, (dx, dy, dz) in other.marks.items():
            wx, wz = move(dx, dz)
            self.marks[name] = (wx, dy + round(y), wz)

    # -------------------------------------------------------------- finishing
    def finish(self):
        """Join fences, walls, panes, bars and stair corners the way the game does. Call once, before saving."""
        names = [p.partition("[")[0] for p in self.palette]
        full = [is_full(n) and n not in ("pumpkin", "carved_pumpkin", "jack_o_lantern", "melon", "barrier") for n in names]
        kind = []
        for n in names:
            kind.append("stairs" if n.endswith("_stairs") else "gate" if n.endswith("_fence_gate") else "nether_fence" if n == "nether_brick_fence" else "fence" if n.endswith("_fence")
                        else "wall" if n.endswith("_wall") and "sides" not in n and "east" in BLOCKS[n][0] else "pane" if n.endswith("_pane") or n.endswith("_bars") else "")
        targets = np.isin(self.a, [i for i, k in enumerate(kind) if k and k != "gate"])
        updates = []
        for y, z, x in zip(*np.nonzero(targets)):
            here = self.a[y, z, x]
            k = kind[here]
            name, props = parse(self.palette[here])

            def near(d, base=(x, z)):
                nx, nz = base[0] + DIRS[d][0], base[1] + DIRS[d][1]
                return self.a[y, nz, nx] if 0 <= nx < self.w and 0 <= nz < self.d else 0
            if k == "stairs":
                f, half = props["facing"], props["half"]

                def like(i):
                    return parse(self.palette[i])[1] if kind[i] == "stairs" and parse(self.palette[i])[1]["half"] == half else None

                def free(d):
                    q = like(near(d))
                    return q is None or q["facing"] != f
                shape, front, back = "straight", like(near(f)), like(near(OPP[f]))
                if front and front["facing"] not in (f, OPP[f]) and free(OPP[front["facing"]]):
                    shape = "outer_left" if front["facing"] == CCW[f] else "outer_right"
                elif back and back["facing"] not in (f, OPP[f]) and free(back["facing"]):
                    shape = "inner_left" if back["facing"] == CCW[f] else "inner_right"
                props["shape"] = shape
            else:
                joins = {}
                for d in DIRS:
                    i = near(d)
                    gate = kind[i] == "gate" and (parse(self.palette[i])[1]["facing"] in ("north", "south")) == (d in ("east", "west"))
                    joins[d] = bool(full[i] or (k == "pane" and kind[i] in ("pane", "wall")) or (k == "wall" and (kind[i] in ("wall", "pane") or gate)) or (k in ("fence", "nether_fence") and (kind[i] == k or gate)))
                if k == "wall":
                    above = self.a[y + 1, z, x] if y + 1 < self.h else 0
                    covered = full[above]
                    for d in DIRS:
                        props[d] = ("tall" if covered else "low") if joins[d] else "none"
                    line = (joins["north"] and joins["south"] and not joins["east"] and not joins["west"]) or (joins["east"] and joins["west"] and not joins["north"] and not joins["south"])
                    props["up"] = "false" if line and not above else "true"
                else:
                    for d in DIRS:
                        props[d] = "true" if joins[d] else "false"
            updates.append((y, z, x, f"{name}[{','.join(f'{a}={b}' for a, b in props.items())}]"))
        for y, z, x, state in updates:
            self.a[y, z, x] = self.id(state)
        return self

    def light(self) -> np.ndarray:
        """Light from blocks in every cell, 0..15 (sky light is not counted). Ice and leaves let it pass."""
        source = np.array([light_level(p) if i else 0 for i, p in enumerate(self.palette)], np.int8)[self.a]
        dark = np.array([i > 0 and is_full(n := p.partition("[")[0]) and "glass" not in n and n != "ice" for i, p in enumerate(self.palette)])[self.a]
        level = spread_light(source, dark)
        return np.maximum(level, 0)

    def melt(self) -> int:
        """Do now what lamps would do later: remove snow layers and freeze-proof ice that stands in bright light."""
        light, names = self.light(), [p.partition("[")[0] for p in self.palette]
        snow = np.isin(self.a, [i for i, n in enumerate(names) if n == "snow"]) & (light > 11)
        ice = np.isin(self.a, [i for i, n in enumerate(names) if n == "ice"]) & (light > 10)
        self.a[snow], self.a[ice] = 0, self.id("packed_ice")
        return int(snow.sum() + ice.sum())

    def _water(self):
        """(holds still water, water can run into it) for every palette entry. Plants, snow and carpets give way to water."""
        states = [parse(p) for p in self.palette]
        still = np.array([p == "water[level=0]" or n in WET or q.get("waterlogged") == "true" for p, (n, q) in zip(self.palette, states)])
        gives = np.array([i == 0 or n != "sugar_cane" and (bool(_PLANTS.search(n)) or n in ("snow", "torch", "wall_torch", "cobweb", "redstone_wire") or n.endswith(("carpet", "button", "rail"))) for i, (n, _) in enumerate(states)])
        return still, gives & ~still

    def problems(self) -> list[str]:
        """Things that break or look wrong in game: floating plants and lamps, falling blocks, missing halves, loose water."""
        out, names = [], [p.partition("[")[0] for p in self.palette]
        full = np.array([is_full(n) for n in names])
        plant = np.array([bool(_PLANTS.search(n)) and not re.search(r"potted|vine|lichen|lily_pad|hanging|kelp|seagrass|coral|spore|propagule|bamboo|cane", n) for n in names])
        fall = np.array([n in ("sand", "red_sand", "gravel") or n.endswith("concrete_powder") or n.endswith("anvil") for n in names])
        water, gives = self._water()                                         # falling water (level 8) is meant to hang
        under = np.zeros_like(self.a)
        under[1:] = self.a[:-1]

        def report(mask, text):
            for y, z, x in list(zip(*np.nonzero(mask)))[:6]:
                out.append(f"{text}: {names[self.a[y, z, x]]} at {x + self.x0} {y} {z + self.z0}")
            if mask.sum() > 6:
                out.append(f"{text}: {int(mask.sum())} in total")
        upper = np.array(["half=upper" in p for p in self.palette])
        report(plant[self.a] & ~full[under] & ~upper[self.a] & ~np.array([n == "farmland" for n in names])[under], "plant without ground")
        report(fall[self.a] & (under == 0), "block will fall")
        lamp = np.array([n in ("lantern", "soul_lantern") and "hanging=false" in p for n, p in zip(names, self.palette)])
        report(lamp[self.a] & (under == 0), "standing lantern in the air")
        above = np.zeros_like(self.a)
        above[:-1] = self.a[1:]
        hung = np.array([n.endswith("lantern") and "hanging=true" in p for n, p in zip(names, self.palette)])
        report(hung[self.a] & (above == 0), "hanging lantern without support")
        self._loose(report, names)
        still = water[self.a]
        for axis, step in ((2, 1), (2, -1), (1, 1), (1, -1)):
            side = np.roll(self.a, step, axis)
            edge = np.ones_like(still)
            index = [slice(None)] * 3
            index[axis] = 0 if step == 1 else -1
            edge[tuple(index)] = False
            report(still & edge & gives[side], "water will spill")
        lava = np.array([p == "lava[level=0]" for p in self.palette])[self.a]
        for axis, step in ((2, 1), (2, -1), (1, 1), (1, -1)):
            edge = np.ones_like(lava)
            index = [slice(None)] * 3
            index[axis] = 0 if step == 1 else -1
            edge[tuple(index)] = False
            report(lava & edge & gives[np.roll(self.a, step, axis)], "lava will spill")
        report(lava & gives[under] & (np.arange(self.h)[:, None, None] > 0), "lava will drop")
        melts = np.array([n in ("snow", "ice") for n in names])[self.a]
        if melts.any():                                                       # snow layers go above light 11, ice above 10
            light = self.light()
            for name, most in (("snow", 11), ("ice", 10)):
                report((np.array([n == name for n in names])[self.a]) & (light > most), "will melt beside a lamp")
        report(still & gives[under] & (np.arange(self.h)[:, None, None] > 0), "water will drop")
        out += self._open_floor()
        if self.over > 60:
            out.append(f"cut off at the top: {self.over} blocks are higher than the map ({self.h}): make room with new_map(height={self.wants + 2}) or Map(width, {self.wants + 2}, depth)")
        called = [str((tags.get("CustomName") or {}).get("text", "")) for *_, kind, tags in self.entities if kind.endswith("mannequin") and isinstance(tags.get("CustomName"), dict)]
        out += [f"{called.count(n)} figures are called {n}: give each its own name" for n in sorted(set(called)) if n and called.count(n) > 1]
        for x, y, z, _yaw, kind, tags in self.entities:                       # figures are drawn black inside a block
            tall = 1.8 * next((a["base"] for a in tags.get("attributes", ()) if a.get("id", "").endswith("scale")), 1.0) if kind.endswith("mannequin") else 0
            for k in range(math.ceil(tall)):
                at = math.floor(x), math.floor(y + .5) + k, math.floor(z)
                n = self.name(*at)
                if n != "air" and (is_full(n) or n.endswith(("_stairs", "_slab", "_wall", "_fence"))):
                    out.append(f"figure stands inside a block: {n} at {at[0]} {at[1]} {at[2]}")
                    break
        return out

    def _open_floor(self) -> list[str]:
        """Holes in the ground through which players fall out of the world. The gaps between islands joined by bridges are none."""
        hole = self.holes()
        if not hole.any():
            return []
        z, x = np.argwhere(hole)[hole.sum() // 2]
        return [f"open to the void: {int(hole.sum())} columns in the middle of the map have no ground, for example at {x + self.x0} {z + self.z0}; players fall out of the world there"]

    def holes(self) -> np.ndarray:
        """These columns as a flat mask [z, x]."""
        if self.carved is not None or min(self.w, self.d) < 40:
            return np.zeros((self.d, self.w), bool)
        solid = np.array([i > 0 and not _PLANTS.search(p.partition("[")[0]) for i, p in enumerate(self.palette)])
        thick = sum((solid[row]).astype(np.int16) for row in self.a) >= 4      # a deck is thinner
        ground = grow(~grow(~thick, 3), 3) & thick                             # without piers and narrow walls
        if "spawn" in self.marks:                                              # banks of cloud far below are no ground either
            ground &= self.h - np.argmax((self.a > 0)[::-1], 0) > self.marks["spawn"][1] - 12
        return enclosed(~ground) & ~(self.a > 0).any(0)

    def _loose(self, report, names):
        """Attached blocks whose support is missing, and beds, doors and tall plants with only one half."""
        states = [parse(p) for p in self.palette]
        air = self.a == 0
        soft = np.array([i == 0 or n in ("water", "lava") or bool(_PLANTS.search(n)) or n.endswith(("torch", "carpet", "button", "_sign", "banner")) for i, n in enumerate(names)])[self.a]

        def shifted(mask, dy=0, dz=0, dx=0):
            out = np.ones_like(mask)
            src = tuple(slice(max(0, d), n + min(0, d)) for d, n in zip((dy, dz, dx), mask.shape))
            dst = tuple(slice(max(0, -d), n + min(0, -d)) for d, n in zip((dy, dz, dx), mask.shape))
            out[dst] = mask[src]
            return out
        wall = re.compile(r"(wall_torch|_wall_sign|_wall_banner|_wall_fan|^ladder|^cocoa|^tripwire_hook)$")
        for d, (dx, dz) in DIRS.items():
            ids = np.array([bool(wall.search(n)) and p.get("facing") == (OPP[d] if n != "cocoa" else d) or n.endswith(("button", "lever")) and p.get("face") == "wall" and p.get("facing") == OPP[d] for n, p in states])
            report(ids[self.a] & shifted(soft, 0, dz, dx), "nothing to hang on")
            half = np.array([n.endswith("_bed") and p.get("facing") == (d if p.get("part") == "foot" else OPP[d]) for n, p in states])
            beds = np.array([n.endswith("_bed") for n in names])
            report(half[self.a] & shifted(~beds[self.a], 0, dz, dx), "half a bed")
        floor = np.array([n.endswith(("carpet", "_banner", "_sign", "pressure_plate", "rail")) and "wall" not in n and "hanging" not in n or n in ("torch", "soul_torch", "snow", "redstone_wire") or "candle" in n and "cake" not in n
                          or n.endswith(("button", "lever")) and p.get("face") == "floor" for n, p in states])
        report(floor[self.a] & shifted(air, -1), "nothing to stand on")
        for a, b, dy in (("lower", "upper", 1), ("upper", "lower", -1)):
            one = np.array([p.get("half") == a and (n.endswith("_door") or BLOCKS[n][0].get("half") == ["upper", "lower"]) for n, p in states])
            two = np.array([p.get("half") == b for _, p in states])
            report(one[self.a] & shifted(~two[self.a], dy), "door or tall plant cut in half")
        hang = np.array([n.endswith("_hanging_sign") and "wall" not in n or n in ("hanging_roots", "spore_blossom", "pale_hanging_moss", "cave_vines", "cave_vines_plant") or n == "pointed_dripstone" and p.get("vertical_direction") == "down" for n, p in states])
        report(hang[self.a] & shifted(air, 1), "nothing to hang from")

    def reach(self, start, jump=1, drop=3, swim=True) -> np.ndarray:
        """Every cell [y, z, x] a player's feet can get to from start: walking, one-block steps, drops, ladders and doors. Water counts as a
        way in every direction, which is more than a swimmer can do; swim=False leaves it out, map_plan.swimmers() measures the rest."""
        names = [p.partition("[")[0] for p in self.palette]
        passes = np.array([bool(i == 0 or _PLANTS.search(n) or n in ("water", "snow") or re.search(r"carpet|torch|button|rail$|sign$|pressure|banner|door$|gate$|ladder|lever|string", n)) for i, n in enumerate(names)])
        shut = np.array([n.endswith("trapdoor") and "open=false" in p for n, p in zip(names, self.palette)])
        passes = (passes & ~shut)[self.a]
        high = np.array([n.endswith(("_fence", "_wall")) and "banner" not in n for n in names])[self.a]     # 1.5 blocks: nobody steps up here
        climb = np.array([n in ("ladder", "scaffolding", "water", "bubble_column", "seagrass", "tall_seagrass", "kelp", "kelp_plant") or n.endswith("vines_plant") for n in names])[self.a]
        ok = np.zeros_like(passes)
        ok[1:-1] = passes[1:-1] & passes[2:] & (~passes[:-2] | climb[1:-1] | climb[:-2])
        if not swim:
            wet = np.array([n in WET for n in names])[self.a]
            ok[1:] &= ~wet[1:] & ~wet[:-1]
        seen = np.zeros_like(ok)
        first = self._feet(ok, start)
        self._ways: dict[tuple, list] = {}
        if first is None:
            return seen
        seen[first] = True
        queue, (h, d, w) = deque([first]), ok.shape
        while queue:
            y, z, x = queue.popleft()
            steps = [(y + k, z, x) for k in (1, -1) if (climb[y, z, x] or climb[y + k, z, x]) and 0 < y + k < h]
            for dx, dz in DIRS.values():
                nz, nx = z + dz, x + dx
                if not (0 <= nz < d and 0 <= nx < w):
                    continue
                for k in range(jump, -drop - 1, -1):
                    n = y + k
                    if 0 < n < h - 1 and ok[n, nz, nx]:
                        if k <= 0 and all(passes[q, nz, nx] for q in range(n, y + 2)) or k > 0 and passes[min(h - 1, y + 2), z, x] and not high[n - 1, nz, nx]:
                            steps.append((n, nz, nx))
                        break
            for n in steps:
                if ok[n]:
                    self._ways.setdefault(n, []).append((y, z, x))
                if ok[n] and not seen[n]:
                    seen[n] = True
                    queue.append(n)
        return seen

    def one_way(self, start, least=1) -> list:
        """Places a player can get into but not out of again: [(cells, (x, y, z)), ...], largest first. Pits, sunken rooms, roofs
        one can only jump down from. Walking and jumping only; doors, ladders and swimming count as ways."""
        return [(len(g), (g[len(g) // 2][2] + self.x0, g[len(g) // 2][0], g[len(g) // 2][1] + self.z0)) for g in self._lost(start) if len(g) >= least]

    def close_traps(self, start, most=120, rounds=6) -> int:
        """Raise the ground of natural pits (up to `most` cells) that a player can fall into but not leave. Run it before sweep()."""
        full = [is_full(p.partition("[")[0]) and i > 0 for i, p in enumerate(self.palette)]
        count = 0
        for _ in range(rounds):
            before = count
            for g in self._lost(start):
                for y, z, x in g if len(g) <= most else ():
                    if self.a[y, z, x] == 0 and full[self.a[y - 1, z, x]]:
                        self.a[y, z, x] = self.a[y - 1, z, x]
                        count += 1
            if count == before:
                break
        return count

    def _lost(self, start) -> list:
        """Groups of cells [(y, z, x), ...] without a way back to start, largest first."""
        seen = self.reach(start)
        first = self._feet(seen, start)
        if first is None:
            return []
        back, queue = {first}, deque([first])
        while queue:
            for n in self._ways.get(queue.popleft(), ()):
                if n not in back:
                    back.add(n)
                    queue.append(n)
        lost = {c for c in map(tuple, np.argwhere(seen).tolist())} - back
        groups = []
        while lost:
            group = [lost.pop()]
            for y, z, x in group:
                for n in ((y + k, z + dz, x + dx) for dx, dz in DIRS.values() for k in (-1, 0, 1)):
                    if n in lost:
                        lost.remove(n)
                        group.append(n)
            groups.append(group)
        return sorted(groups, key=lambda g: (-len(g), g[0]))

    def _feet(self, ok, p):
        x, y, z = round(p[0]) - self.x0, round(p[1]), round(p[2]) - self.z0
        return next(((y + k, z, x) for k in (0, 1, -1, 2, -2) if self.inside(p[0], y + k, p[2]) and ok[y + k, z, x]), None)

    def walkable(self, start, goals, jump=1, drop=3) -> dict[str, bool]:
        """Can a player walk from start to each goal? Points are feet positions (x, y, z). Slabs and stairs count as steps, fences do not."""
        seen = self.reach(start, jump, drop)
        return {name: self._feet(seen, p) is not None for name, p in goals.items()}

    def stats(self) -> dict:
        ids, counts = np.unique(self.a[self.a > 0], return_counts=True)
        total: dict[str, int] = {}
        for i, c in zip(ids, counts):
            n = self.palette[i].partition("[")[0]
            total[n] = total.get(n, 0) + int(c)
        return {"size": [self.w, self.h, self.d], "blocks": int((self.a > 0).sum()), "kinds": len(total), "top": sorted(total.items(), key=lambda t: -t[1])[:12]}

    # -------------------------------------------------------------- export
    def _used(self):
        used = np.unique(self.a)
        table = np.zeros(len(self.palette), np.int64)
        table[used] = np.arange(len(used))
        return [self.palette[i] for i in used], table[self.a]

    def save_schem(self, path, anchor=(0, 0, 0)):
        """Sponge schematic v3 (WorldEdit 7.3+, FAWE). anchor = map position that lands on the player with //paste."""
        states, data = self._used()
        blob = bytearray()
        for v in data.ravel().tolist():
            while v > 127:
                blob.append(v & 127 | 128)
                v >>= 7
            blob.append(v)
        offset = [round(self.x0 - anchor[0]), round(-anchor[1]), round(self.z0 - anchor[2])]
        body = {"Version": Int(3), "DataVersion": Int(DATA_VERSION), "Width": Short(self.w), "Height": Short(self.h), "Length": Short(self.d), "Offset": IntArray(offset),
                "Blocks": {"Palette": {"minecraft:" + s: Int(i) for i, s in enumerate(states)}, "Data": bytes(blob),
                "BlockEntities": [{"Id": "minecraft:" + kind, "Pos": IntArray([x - self.x0, y, z - self.z0]), "Data": tags} for (x, y, z), kind, tags in self.block_entities()]}}
        Path(path).write_bytes(gzip.compress(nbt({"Schematic": body}), 9, mtime=0))

    def block_entities(self):
        """(position, id, data) of every block that needs stored data; empty data where you gave none."""
        kinds = {i: k for i, p in enumerate(self.palette) if (k := block_entity(p.partition("[")[0]))}
        ys, zs, xs = np.nonzero(np.isin(self.a, list(kinds)))
        for y, z, x in zip(ys.tolist(), zs.tolist(), xs.tolist()):
            at = (x + self.x0, y, z + self.z0)
            yield at, kinds[self.a[y, z, x]], self.data.get(at, {})

    def save_entities(self, path, origin=(0, 0, 0), tag="map_decor", note=""):
        """Write m.entities as an .mcfunction with positions relative to `origin` (a map position). Running it again replaces
        the old set. Run it where origin should be, in loaded chunks:  execute positioned 0 53 38 run function ns:decor
        `align` makes it exact from anywhere within that block; whole numbers after `positioned` mean the middle of a block."""
        lines = [f"# {note or 'Decoration entities'}", f"kill @e[tag={tag},distance=..200]"]
        for x, y, z, yaw, kind, tags in self.entities:
            tags = {**tags, "Tags": [tag, *tags.get("Tags", [])], "Rotation": [Float(yaw), Float(tags.get("Rotation", [0, 0])[1])]}
            lines.append(f"execute align xyz run summon minecraft:{kind} " + " ".join(f"~{v:g}" for v in (round(x - origin[0], 3), round(y - origin[1], 3), round(z - origin[2], 3))) + " " + snbt(tags))
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def save_regions(self, folder, x=0, y=0, z=0, min_y=0, max_y=256):
        """Write Anvil region files so that map position 0,0,0 sits at world x, y, z.
        folder = the `region` folder of a world or datapack dimension whose height range is min_y..max_y."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        ox, oz = self.x0 + x, self.z0 + z
        regions: dict[tuple[int, int], dict[int, bytes]] = {}
        wide = np.zeros((max_y - min_y, (self.d + 15 + oz % 16) // 16 * 16, (self.w + 15 + ox % 16) // 16 * 16), np.uint16)
        sy, sz, sx = y - min_y, oz % 16, ox % 16
        if sy < 0 or sy + self.h > wide.shape[0]:
            raise ValueError("the map does not fit the height range")
        wide[sy:sy + self.h, sz:sz + self.d, sx:sx + self.w] = self.a
        stored: dict[tuple[int, int], list] = {}
        for (bx, by, bz), kind, tags in self.block_entities():
            stored.setdefault((bx + x >> 4, bz + z >> 4), []).append({"id": "minecraft:" + kind, "x": Int(bx + x), "y": Int(by + y), "z": Int(bz + z), "keepPacked": Byte(0), **tags})
        for cz in range(wide.shape[1] // 16):
            for cx in range(wide.shape[2] // 16):
                sections = []
                for s in range(wide.shape[0] // 16):
                    part = wide[s * 16:s * 16 + 16, cz * 16:cz * 16 + 16, cx * 16:cx * 16 + 16]
                    used, inverse = np.unique(part, return_inverse=True)
                    states = {"palette": [_state_nbt(self.palette[i]) for i in used]}
                    if len(used) > 1:
                        states["data"] = LongArray(_pack(inverse.ravel(), max(4, (len(used) - 1).bit_length())))
                    sections.append({"Y": Byte(min_y // 16 + s), "block_states": states, "biomes": {"palette": [self.biome]}})
                wx, wz = ox // 16 + cx, oz // 16 + cz
                chunk = {"DataVersion": Int(DATA_VERSION), "xPos": Int(wx), "yPos": Int(min_y // 16), "zPos": Int(wz), "Status": "minecraft:full", "LastUpdate": Long(0), "InhabitedTime": Long(0),
                         "sections": sections, "block_entities": stored.get((wx, wz), []), "Heightmaps": {}, "structures": {"References": {}, "starts": {}}, "isLightOn": Byte(0)}
                regions.setdefault((wx >> 5, wz >> 5), {})[(wx & 31) + (wz & 31) * 32] = zlib.compress(nbt(chunk), 6)
        for (rx, rz), chunks in regions.items():
            table, body, at = bytearray(4096), bytearray(), 2
            for index, blob in sorted(chunks.items()):
                raw = struct.pack(">IB", len(blob) + 1, 2) + blob
                sectors = -(-len(raw) // 4096)
                table[index * 4:index * 4 + 4] = struct.pack(">I", at << 8 | sectors)
                body += raw.ljust(sectors * 4096, b"\0")
                at += sectors
            (folder / f"r.{rx}.{rz}.mca").write_bytes(bytes(table) + bytes(4096) + bytes(body))

    def save_preview(self, path, tint=None, without=None):
        """Compact mesh for the web map viewer (site/mapview.js) and map_shots.py. tint = {"grass": "#7FB069", "leaf": ..., "water": ...}.
        without = mask [y, z, x] of blocks to leave out, for a view into a mountain or a house."""
        from map_preview import write_preview
        if without is not None:
            whole, self.a = self.a, np.where(without, 0, self.a).astype(np.uint16)
            try:
                return write_preview(self, path, tint or {})
            finally:
                self.a = whole
        return write_preview(self, path, tint or {})


def load_schem(path) -> Map:
    """Read a Sponge schematic (version 2 or 3) back into a Map, for reports on maps made elsewhere. Unknown blocks become stone."""
    root = read_nbt(gzip.decompress(Path(path).read_bytes()))
    body = root.get("Schematic", root)
    part = body.get("Blocks", body)
    table, raw = part["Palette"], part.get("Data", part.get("BlockData"))
    m = Map(body["Width"], body["Height"], body["Length"])
    ids = np.zeros(max(table.values()) + 1, np.uint16)
    for state, i in table.items():
        try:
            ids[i] = m.id(state) if not state.removeprefix("minecraft:").startswith(("air", "cave_air", "void_air")) else 0
        except ValueError:
            ids[i] = m.id("stone")
    data = np.frombuffer(raw, np.uint8).astype(np.int64)
    last = data < 128                                                         # varints: group bytes, seven bits each
    group = np.concatenate([[0], np.cumsum(last)[:-1]])
    first = np.concatenate([[0], np.nonzero(last)[0][:-1] + 1])
    values = np.zeros(int(last.sum()), np.int64)
    np.add.at(values, group, (data & 127) << (7 * (np.arange(len(data)) - first[group])))
    m.a = ids[values].reshape(m.h, m.d, m.w)
    for e in part.get("BlockEntities", []):
        px, py, pz = e["Pos"]
        m.data[(px + m.x0, py, pz + m.z0)] = e.get("Data", {k: v for k, v in e.items() if k not in ("Id", "Pos")})
    return m


def sign_text(*lines, color="black", glow=False, run=""):
    """Block entity data for a sign: up to four lines, waxed so that players cannot edit it. run: a command for whoever clicks or touches the sign, on a phone too."""
    texts = [str(t) for t in (*lines, "", "", "", "")[:4]]
    if run:
        texts = [{"text": t, **({} if i else {"click_event": {"action": "run_command", "command": run}})} for i, t in enumerate(texts)]
    face = {"messages": texts, "color": color, "has_glowing_text": Byte(glow)}
    return {"front_text": face, "back_text": face, "is_waxed": Byte(1)}


def banner_data(*layers):
    """Block entity data for a banner: banner_data(("stripe_top", "red"), ("circle", "yellow"))."""
    return {"patterns": [{"pattern": f"minecraft:{p}", "color": c} for p, c in layers]}


def book_data(title, author, *pages):
    """Block entity data for a lectern[has_book=true] with a readable book."""
    return {"Book": {"id": "minecraft:written_book", "count": Int(1), "components": {"minecraft:written_book_content": {"title": title, "author": author, "pages": list(pages)}}}, "Page": Int(0)}


def shelf_data(*items):
    """Block entity data for a wooden shelf: up to three item ids; None leaves a gap."""
    return {"Items": [{"Slot": Byte(i), "id": f"minecraft:{n}", "count": Int(1)} for i, n in enumerate(items[:3]) if n]}


def _plant_names(m: Map) -> set[str]:
    return {n for p in m.palette if _PLANTS.search(n := p.partition("[")[0]) or n == "snow"}


def curve(points, step=0.6):
    """Smooth curve (Catmull-Rom) through 3D points, sampled about every `step` blocks."""
    p = np.asarray(points, float)
    if len(p) < 2:
        return p
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, math.ceil(np.linalg.norm(c - b) / step))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack([*out, p[-2:-1]])


def rotate(state: str, turn: int) -> str:
    """Turn a block state clockwise by quarter turns (seen from above)."""
    name, props = parse(state)
    for _ in range(turn % 4):
        new = dict(props)
        if "facing" in props and props["facing"] in CCW:
            new["facing"] = {v: k for k, v in CCW.items()}[props["facing"]]
        if props.get("axis") in ("x", "z"):
            new["axis"] = "z" if props["axis"] == "x" else "x"
        if "rotation" in props:
            new["rotation"] = str((int(props["rotation"]) + 4) % 16)
        for d in DIRS:
            if d in props:
                new[{v: k for k, v in CCW.items()}[d]] = props[d]
        props = new
    return name + (f"[{','.join(f'{k}={v}' for k, v in props.items())}]" if props else "")


# ------------------------------------------------------------------ NBT
class Byte(int): pass
class Short(int): pass
class Int(int): pass
class Long(int): pass
class Float(float): pass
class IntArray(list): pass
class LongArray(list): pass


def _tag(v):
    return (1 if isinstance(v, Byte) else 2 if isinstance(v, Short) else 3 if isinstance(v, Int) else 4 if isinstance(v, Long) else 7 if isinstance(v, bytes) else 8 if isinstance(v, str)
            else 11 if isinstance(v, IntArray) else 12 if isinstance(v, LongArray) else 9 if isinstance(v, list) else 10 if isinstance(v, dict) else 5 if isinstance(v, Float) else 6 if isinstance(v, float) else 3)


def _payload(v) -> bytes:
    t = _tag(v)
    if t in (1, 2, 3, 4):
        return struct.pack({1: ">b", 2: ">h", 3: ">i", 4: ">q"}[t], v)
    if t in (5, 6):
        return struct.pack(">f" if t == 5 else ">d", v)
    if t == 7:
        return struct.pack(">i", len(v)) + v
    if t == 8:
        raw = v.encode()
        return struct.pack(">H", len(raw)) + raw
    if t == 11:
        return struct.pack(f">i{len(v)}i", len(v), *v)
    if t == 12:
        return struct.pack(f">i{len(v)}q", len(v), *v)
    if t == 9:
        return struct.pack(">bi", _tag(v[0]) if v else 0, len(v)) + b"".join(_payload(i) for i in v)
    return b"".join(struct.pack(">b", _tag(i)) + _payload(str(k)) + _payload(i) for k, i in v.items()) + b"\0"


def nbt(root: dict, name: str = "") -> bytes:
    """Serialise a compound. Wrap numbers in Byte, Short, Int or Long; plain ints are written as Int."""
    return b"\x0a" + _payload(name) + _payload(root)


def read_nbt(raw: bytes) -> dict:
    """Parse an uncompressed NBT file into plain Python values."""
    at = 0

    def take(fmt):
        nonlocal at
        out = struct.unpack_from(">" + fmt, raw, at)
        at += struct.calcsize(">" + fmt)
        return out

    def text():
        nonlocal at
        n = take("H")[0]
        at += n
        return raw[at - n:at].decode("utf-8", "replace")

    def value(t):
        nonlocal at
        if t in (1, 2, 3, 4, 5, 6):
            return take("bhiqfd"[t - 1])[0]
        if t == 7:
            n = take("i")[0]
            at += n
            return raw[at - n:at]
        if t == 8:
            return text()
        if t == 9:
            kind, n = take("bi")
            return [value(kind) for _ in range(n)]
        if t in (11, 12):
            n = take("i")[0]
            return list(take(f"{n}{'i' if t == 11 else 'q'}"))
        out = {}
        while kind := take("b")[0]:
            key = text()
            out[key] = value(kind)
        return out
    kind = take("b")[0]
    text()
    return value(kind)


def snbt(v) -> str:
    """Python values as command text; Byte, Short, Long and Float keep their type suffix."""
    if isinstance(v, bool):
        return "1b" if v else "0b"
    if isinstance(v, dict):
        return "{" + ",".join(f"{k if re.fullmatch('[A-Za-z0-9_]+', k) else json.dumps(k)}:{snbt(i)}" for k, i in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ",".join(snbt(i) for i in v) + "]"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, float):
        return f"{v:g}" + ("f" if isinstance(v, Float) else "d")
    return f"{int(v)}" + ("b" if isinstance(v, Byte) else "s" if isinstance(v, Short) else "L" if isinstance(v, Long) else "")


def _state_nbt(state):
    name, props = parse(state)
    return {"Name": "minecraft:" + name, **({"Properties": props} if props else {})}


def _pack(values, bits):
    per = 64 // bits
    v = np.zeros(-(-len(values) // per) * per, np.uint64)
    v[:len(values)] = values
    v = v.reshape(-1, per) << (np.arange(per, dtype=np.uint64) * np.uint64(bits))
    return np.bitwise_or.reduce(v, axis=1).astype(np.int64).tolist()

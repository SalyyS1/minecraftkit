"""The step before the first block: a plan of a map as data, checked by rules, drawn as a picture, and able to shape the ground.

    python map_plan.py list                              layouts, and what each one is for
    python map_plan.py draw terraces plan.png            picture of a layout (a spawn.py with a PLAN works too)
    python map_plan.py check map/spawn.py                what the rules find: reachable, sight line, overlaps, slopes, distances

A plan is a list of zones (what stands where, how large, how high) and routes (how one gets there). Levels are blocks above G,
the lowest walking level of the plan. Coordinates: x and z are 0 in the middle, north is -z; players arrive in the south and look north.
The numbers behind the rules were measured on professional maps: data/map-layout-priors.json. Guide: references/map-building.md
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_details as d  # noqa: E402
import map_builder as mb  # noqa: E402
from map_builder import BLOCKS, Map, enclosed, fbm, grow, mix, rand, smooth, value_noise  # noqa: E402

PRIORS = Path(__file__).resolve().parents[1] / "data" / "map-layout-priors.json"
ROLES = {                       # colour in the picture, and what the zone is for
    "arrival": ("#E8483F", "players appear here"),
    "plaza": ("#E9C46A", "open floor to meet on"),
    "landmark": ("#8E4EC6", "the sign of the place"),
    "shop": ("#F28C28", "shop"),
    "inn": ("#F28C28", "tavern"),
    "house": ("#C98A5A", "building"),
    "market": ("#F6B24A", "stalls"),
    "portals": ("#2A9DF4", "gates to other worlds"),
    "garden": ("#58B368", "calm green place"),
    "view": ("#3FB8AF", "lookout"),
    "pier": ("#A97142", "deck over the water"),
    "arena": ("#C2543D", "fighting ground: flat and empty, light at the rim"),
    "field": ("#A8C545", "ground for crops"),
    "free": ("#B9BFCC", "level ground, the kit puts nothing on it"),
}
EMPTY = ("arena", "field", "free")                  # no lamp, stall, bed or tree of the kit stands inside
BUILDINGS = ("shop", "inn", "house")
TALL = {"shop": 13, "inn": 15, "house": 13, "landmark": 34, "market": 5, "portals": 8}      # how high one usually builds there


@dataclass
class Zone:
    name: str
    role: str                   # see ROLES
    x: float
    z: float
    rx: float                   # half width and half depth
    rz: float
    level: int = 0
    look: str = "south"         # where doors and gates of this zone face
    shape: str = "box"          # box or round
    high: int = 0               # expected height of what stands here; 0 = usual for the role

    @property
    def form(self):
        return self.shape, self.x, self.z, self.rx, self.rz


@dataclass
class Route:
    name: str
    points: list                # [(x, z, level), ...]; the level changes evenly between two points
    width: int = 5
    kind: str = "road"          # road (with stairs where it climbs) or bridge (first and last point stand on land)

    @property
    def form(self):
        return "lane", [(p[0], p[1]) for p in self.points], self.width / 2


@dataclass
class Plan:
    layout: str
    zones: list
    routes: list
    rocks: list = field(default_factory=list)       # [(form, height), ...]: crags and ridges round the built places
    water: list = field(default_factory=list)       # [(form, level of the surface, depth), ...]
    walls: list = field(default_factory=list)       # [((x, z), (x, z), level), ...]: straight pieces of a wall round the place
    spots: dict = field(default_factory=dict)       # small things: {"portal": [(x, z, look), ...], "stall": ...}
    border: str = "cliff"                           # how the map ends: cliff (floating), dome (round, closed)
    margin: float = 12                              # green strip outside the last zone
    blend: float = 5                                # blocks from a level place to natural ground; small = walls, large = slopes
    G: int = 60                                     # block height of level 0
    seed: int = 7
    yaw: int = 180                                  # 180 = players arrive looking north
    keel: float = 0                                 # depth of a broad, lit underside for a small island; 0 = the long spikes of a large one

    # -- finding things
    def zone(self, role) -> Zone:
        return self._named(role, [q for q in self.zones if role in (q.role, q.name)], [q.name for q in self.zones], "zone")

    def of(self, *roles) -> list:
        return [q for q in self.zones if q.role in roles]

    def route(self, name) -> Route:
        return self._named(name, [r for r in self.routes if r.name == name], [r.name for r in self.routes], "route")

    @staticmethod
    def _named(name, found, all_names, what):
        if not found:
            raise ValueError(f"the plan has no {what} {name!r}; it has: {', '.join(all_names)}. Give one of them this name, or take out the line that asks for it")
        return found[0]

    def at(self, name, up=1) -> tuple:
        """Feet position in the middle of a zone."""
        q = self.zone(name)
        return q.x, self.G + q.level + up, q.z

    def reach(self) -> tuple[int, int]:
        """Half width and half depth of the map this plan needs."""
        x, z = [], []
        for form, extra in [(q.form, self.margin) for q in self.zones] + [(r.form, 4 if r.kind == "bridge" else self.margin) for r in self.routes] + [(("lane", [a, b], 3), 6) for a, b, _ in self.walls] + [(f, 2) for f, _ in self.rocks] + [(f, 9) for f, *_ in self.water]:
            (x1, z1), (x2, z2) = bounds(form)
            x += [abs(x1) + extra, abs(x2) + extra]
            z += [abs(z1) + extra, abs(z2) + extra]
        if self.border == "dome":                                             # round: far enough for every corner, and room for the glass
            r = max([math.hypot(abs(q.x) + q.rx * (.7 if q.shape == "round" else 1), abs(q.z) + q.rz * (.7 if q.shape == "round" else 1)) for q in self.zones]
                    + [math.hypot(q.x, q.z) + max(q.rx, q.rz) for q in self.zones if q.shape == "round"])
            return math.ceil(r) + 13, math.ceil(r) + 13
        return math.ceil(max(x)) + 9, math.ceil(max(z)) + 9        # room for the crowns of trees at the rim

    def top(self) -> int:
        return self.G + round(max([q.level + (q.high or TALL.get(q.role, 6)) + 14 for q in self.zones] + [h * 1.05 + 32 for _, h in self.rocks]))      # crags carry trees

    def new_map(self, height=0, air=0) -> Map:
        """An empty map in which the plan fits. air = free blocks round it, for clouds and floating rocks."""
        w, deep = (v + air for v in self.reach())
        return Map(2 * w, max(118, self.top(), height), 2 * deep, seed=self.seed)

    def text(self) -> str:
        """The plan as Python source, for the head of a spawn.py that people edit."""
        n = lambda v: f"{v:g}" if isinstance(v, (int, float)) else json.dumps(v) if isinstance(v, str) else "(" + ", ".join(map(n, v)) + ("," if len(v) == 1 else "") + ")" if isinstance(v, tuple) else "[" + ", ".join(map(n, v)) + "]"
        rows = [f'PLAN = Plan("{self.layout}", G={self.G}, seed={self.seed}, yaw={self.yaw}, border="{self.border}", margin={self.margin:g}, blend={self.blend:g},{f" keel={self.keel:g}," if self.keel else ""}', "    zones=[         # name, role, x, z, half width, half depth, level above G"]
        rows += [f"        Zone({n(q.name)}, {n(q.role)}, {q.x:g}, {q.z:g}, {q.rx:g}, {q.rz:g}, {q.level:g}, {n(q.look)}{', ' + n(q.shape) if q.shape != 'box' or q.high else ''}{f', {q.high}' if q.high else ''})," for q in self.zones]
        rows += ["    ],", "    routes=[        # name, [(x, z, level), ...], width"]
        rows += [f"        Route({n(r.name)}, {n(r.points)}, {r.width:g}{', ' + n(r.kind) if r.kind != 'road' else ''})," for r in self.routes]
        rows += ["    ],"] + ([f"    walls={n(self.walls)},      # (from, to, level)"] if self.walls else []) + ["    rocks=[         # (shape, height): crags round the places", *(f"        {n(v)}," for v in self.rocks), "    ],", f"    water={n(self.water)},      # (shape, level of the surface, depth)", "    spots={         # x, z, side it faces"]
        rows += [f"        {n(k)}: {n(v)}," for k, v in self.spots.items()]
        return "\n".join([*rows, "    })"])


# ================================================================== shapes
def arc(x, z, r, a, b, level=0, end=None, step=12) -> list:
    """Points on a circle from angle a to b in degrees; 0 is east, 90 south, 270 north. The level may change on the way."""
    n = max(2, round(abs(b - a) / step))
    end = level if end is None else end
    return [(round(x + r * math.cos(math.radians(a + (b - a) * k / n)), 1), round(z + r * math.sin(math.radians(a + (b - a) * k / n)), 1), round(level + (end - level) * k / n, 1)) for k in range(n + 1)]


def bounds(form):
    if form[0] == "lane":
        xs, zs, r = [p[0] for p in form[1]], [p[1] for p in form[1]], form[2]
        return (min(xs) - r, min(zs) - r), (max(xs) + r, max(zs) + r)
    _, x, z, rx, rz = form
    return (x - rx, z - rz), (x + rx, z + rz)


def away(form, gx, gz):
    """Blocks from the border of a shape, 0 and less inside. Shapes: ("round" or "box", x, z, rx, rz), ("lane", [(x, z), ...], half width)."""
    if form[0] == "lane":
        return along(form[1], gx, gz)[0] - form[2]
    kind, x, z, rx, rz = form
    if kind == "round":
        return (np.hypot((gx - x) / rx, (gz - z) / rz) - 1) * min(rx, rz)
    dx, dz = np.abs(gx - x) - rx, np.abs(gz - z) - rz
    return np.where((dx > 0) & (dz > 0), np.hypot(dx, dz), np.maximum(dx, dz))


def along(points, gx, gz):
    """(distance to a line of straight pieces, value there): the value is the third number of the points, evenly between them."""
    best, value = np.full(gx.shape, 1e9), np.zeros(gx.shape)
    for p, q in zip(points, points[1:]):
        dx, dz = q[0] - p[0], q[1] - p[1]
        t = np.clip(((gx - p[0]) * dx + (gz - p[1]) * dz) / max(1e-9, dx * dx + dz * dz), 0, 1)
        dist = np.hypot(gx - p[0] - t * dx, gz - p[1] - t * dz)
        near = dist < best - 1e-9
        best[near] = dist[near]
        if len(p) > 2:
            value[near] = (p[2] + t * (q[2] - p[2]))[near]
    return best, value


# ================================================================== from plan to ground
@dataclass
class Site:
    """Height field of a plan. All arrays are [z, x] like Map.gx."""
    top: np.ndarray             # ground block of every column
    edge: np.ndarray            # blocks to the rim, 0 and less = no land
    built: np.ndarray           # columns whose level the plan fixes: zones, roads and one block beside them
    near: np.ndarray            # blocks to the next such column
    road: np.ndarray            # blocks to the next road
    water: np.ndarray           # columns under water
    surface: np.ndarray         # height of that water
    sight: np.ndarray           # blocks to the line from the arrival to the landmark: nothing tall belongs close to it
    wild: np.ndarray            # free ground for trees, rocks and plants

    def fits(self, m, x, z, r=1):
        """Is a circle round x, z free of roads, houses and water?"""
        hit = np.hypot(m.gx - x, m.gz - z) <= r
        return bool(hit.any() and self.wild[hit].all())


def shape(m, plan: Plan) -> Site:
    """Heights for a plan: exact levels where people walk, crags and soft ground elsewhere, water basins, a rim that falls away."""
    gx, gz, G = m.gx, m.gz, plan.G
    zones = [(away(q.form, gx, gz), np.full(gx.shape, float(q.level))) for q in plan.zones if q.role != "pier"]
    roads = [(along(r.points, gx, gz)) for r in plan.routes if r.kind == "road"]
    roads = [(d - r.width / 2, v) for (d, v), r in zip(roads, [r for r in plan.routes if r.kind == "road"])]
    zones += [(away(("lane", [a, b], 3), gx, gz), np.full(gx.shape, float(v))) for a, b, v in plan.walls]
    # nearest fixed level; where several overlap, the zone counts
    near, level = np.full(gx.shape, 1e9), np.zeros(gx.shape)
    weight, total = np.zeros(gx.shape), np.zeros(gx.shape)
    for kind, group in ((0, roads), (1, zones)):
        for dist, value in group:
            here = np.maximum(dist, 0) - (.5 if kind else 0)
            hit = here < near
            near[hit], level[hit] = here[hit], value[hit]
            w = 1 / (np.maximum(dist, 0) + 3) ** 2.4
            weight, total = weight + w, total + w * value
    near = np.maximum(near, 0)
    soft = total / weight + fbm(gx, gz, 24, 3, seed=m.seed + 2) * 3.2 * smooth(4, 16, near)
    # land reaches a margin round everything that is built, further where crags stand
    land = np.full(gx.shape, -99.0)
    for q in plan.zones:
        if q.role != "pier":
            land = np.maximum(land, plan.margin - away(q.form, gx, gz))
    for r in plan.routes:
        if r.kind == "road":
            land = np.maximum(land, plan.margin * .8 - away(r.form, gx, gz))
    for a, b, _ in plan.walls:
        land = np.maximum(land, plan.margin * .6 - away(("lane", [a, b], 3), gx, gz))
    lift = np.zeros(gx.shape)
    for k, (form, high) in enumerate(plan.rocks):
        size = form[2] if form[0] == "lane" else min(form[3:])
        out = away(form, gx, gz) / size + value_noise(gx / 7, gz / 7, seed=m.seed + 31 + k) * .30      # -1 in the middle, 0 at the border
        body = smooth(.12, -.55, out)
        flat = high * (.80 + .28 * value_noise(gx / 6, gz / 6, seed=m.seed + 50 + k))
        lift = np.maximum(lift, body * flat)
        land = np.maximum(land, 3 - away(form, gx, gz))
    basin = np.full(gx.shape, 99.0)
    for form, *_ in plan.water:
        basin = np.minimum(basin, away(form, gx, gz))
    land = np.maximum(land, np.where(basin < 9, 9 - basin, -99))
    if plan.border == "dome":
        land = min(plan.reach()) - np.hypot(gx, gz)
        lift = lift * smooth(12, 24, land)                                    # nothing touches the glass
    else:
        land = close_gaps(land + fbm(gx, gz, 20, 3, seed=m.seed + 1) * 5 * smooth(1, 7, near), islands=sum(r.kind == "bridge" for r in plan.routes) > len(roads))
    lift = shelves(lift, m.seed) * smooth(1.5, 7, near)
    top = soft + lift
    if plan.border == "dome":
        top = np.where(land < 16, top * smooth(9, 16, land), top)             # flat where the glass stands
    if plan.border != "dome":
        top = np.where(land < 7, top - (7 - np.clip(land, 0, 7)) ** 1.5 * .25, top)
    # water: a bed with a bank that is never lower than the surface
    water, surface = np.zeros(gx.shape, bool), np.zeros(gx.shape, int)
    built = near <= 1
    for form, height, depth in plan.water:
        out = away(form, gx, gz) + value_noise(gx / 6, gz / 6, seed=m.seed + 77) * 1.6
        pool = np.logical_or.reduce([(away(q.form, gx, gz) <= 0) & (q.level == height) for q in plan.zones])      # a basin sunk into a floor
        ways = np.minimum.reduce([d for d, _ in roads]) > 1.5 if roads else True
        wet = (away(form, gx, gz) < 0) & pool & ways | (out < 0) & ~built
        bed = height - 1 - (depth - 1) * smooth(0, -min(8, depth * 1.6), out)
        top = np.where(wet, np.minimum(bed, height - 1), np.where((out < 3.5) & ~built, np.maximum(np.minimum(top, height + 1 + np.maximum(out, 0) * 1.2), height), top))
        water |= wet
        surface[wet] = G + height
        level = np.where(wet, top, level)
    w = 1 - smooth(1, 1 + plan.blend, near)
    dry = ~water & (basin > 3)
    built &= ~water
    top = np.where(built, level, np.where(dry, top * (1 - w) + level * w, top))
    a, b = plan.zone("arrival"), plan.zone("landmark")
    cone = along([(a.x, a.z), (b.x, b.z)], gx, gz)[0]
    edge = np.where(built, np.maximum(land, 2), land)
    wild = (edge > 3) & (near > 2) & ~water
    road = np.minimum.reduce([d for d, _ in roads]) if roads else np.full(gx.shape, 99.0)
    return Site(np.floor(top + G + .5), edge, built, near, road, water, surface, cone, wild)


def close_gaps(land, islands=False, again=False):
    """Ground where land lies round a gap: a basin without its water becomes a meadow, not a hole into the void. islands = the
    plan consists of islands joined by bridges; the wide gaps between them stay."""
    free = land <= 0
    hole = enclosed(free & ~grow(~free, 4)) if not islands and not again else np.zeros_like(free)      # also when a narrow way leads out
    hole = grow(hole, 5) & free | enclosed(free)
    if islands and hole.sum() > 40:
        hole &= ~grow(~grow(~hole, 3), 3)                                      # only what is narrower than seven blocks
    if not hole.any():
        return land
    far, sea = np.full(land.shape, 12.0), free & ~hole                         # blocks to the real rim
    for k in range(12):
        far = np.where(sea & (far > k), k, far)
        sea = grow(sea, 1)
    return close_gaps(np.where(grow(hole, 8), np.maximum(land, np.maximum(far, hole)), land), islands, True)      # what the new ground encloses


def shelves(lift, seed=0, step=6.0):
    """Crags as rock steps with flat heads, where trees can stand."""
    zs, xs = np.mgrid[0:lift.shape[0], 0:lift.shape[1]]
    k = lift / step + fbm(xs, zs, 15, 2, seed=seed + 11) * .5 * (lift > 2)
    part = k - np.floor(k)
    return np.where(lift > 1.5, step * (np.floor(k) + smooth(.35, .8, part)), lift).clip(0)


# ================================================================== from ground to blocks
def raise_ground(m, plan: Plan, site: Site, land: dict, snow=None):
    """Rock, soil and water of the plan. land = the material table of a project: top, soil, rock (three blocks), floor (two), path (two),
    trim (a family with stairs, slabs and walls), wood (a family); liquid may be water, ice or ember."""
    import map_carve as c
    G, rock = plan.G, d.strata(*zip(land["rock"], (5, 3, 2, 1.5, 1)))
    inside = site.edge > 0
    import map_lively
    under = map_lively.broad_rock(m, site.edge, G - 6, plan.keel) if plan.keel and plan.border != "dome" else d.hanging_rock(m, site.edge, G - 6, depth=46 if plan.margin > 6 else 34) if plan.border != "dome" else np.full(site.top.shape, float(G - 14))
    calm = site.built | site.water | (site.near < 3)
    c.raise_land(m, c.Land(np.where(inside, site.top, 1), under, inside, site.edge, G), [(cover(land), 1), (land["soil"], 3)], rock, shift=2.6, calm=calm, snow=snow)
    fall = site.top - np.stack([np.roll(site.top, s, ax) for ax in (0, 1) for s in (1, -1)]).min(0)
    z, x = np.nonzero((site.built | (site.near < 3)) & inside & ~site.water & (fall < 2))          # soil of the level places; faces stay rock
    y = site.top[z, x].astype(int)
    m.paint(y, z + m.z0, x + m.x0, cover(land))
    for k in (1, 2):
        m.paint(y - k, z + m.z0, x + m.x0, land["soil"])
    if plan.border != "dome":
        d.dress_cliffs(m, G - 6, lamps=0 if plan.keel else 4, plants=land["top"] in ("grass_block", "podzol"))
        if plan.keel:
            map_lively.lights_below(m, G - 6, site.edge > 5)
    fill_water(m, plan, site, land)
    z, x = np.nonzero(enclosed(~(m.a > 0).any(0)) & inside)                    # thin rock that got carved through
    for k in range(5):
        m.paint(site.top[z, x] - k, z + m.z0, x + m.x0, cover(land) if k == 0 else land["rock"][0])


def cover(land):
    """The surface of open ground: the main block with drifts of its neighbours, because one block alone looks like a carpet."""
    more = {"grass_block": (("moss_block", 1.6), ("podzol", .9), ("coarse_dirt", .7)), "podzol": (("moss_block", 1.5), ("coarse_dirt", 1.5), ("mud", .8)), "snow_block": (("packed_ice", .5), ("calcite", .9)),
            "sand": (("sandstone", 1), ("smooth_sandstone", .8)), "red_sand": (("terracotta", 1), ("coarse_dirt", .9)), "blackstone": (("basalt", 1.4), ("gilded_blackstone", .3), ("netherrack", .8)),
            "pink_wool": (("pink_terracotta", 1), ("white_wool", .9), ("pink_concrete", 1.2)), "polished_deepslate": (("deepslate_tiles", 1.5), ("gray_concrete", 1)), "smooth_stone": (("andesite", 1.5), ("light_gray_concrete", 1))}
    return mix((land["top"], 9), *more.get(land["top"], ()), size=5)


def fill_water(m, plan, site, land):
    """Water, ice or embers in the basins; the bed is sealed below."""
    z, x = np.nonzero(site.water)
    if not len(z):
        return
    bed, kind = mix(("sand", 2), ("gravel", 2), ("clay", 1), size=3), land.get("liquid", "water")
    low, high = np.minimum(site.top[z, x], site.surface[z, x] - 1).astype(int), site.surface[z, x]
    for k in range(3):
        m.paint(low - k, z + m.z0, x + m.x0, bed if k == 0 else "stone")
    for y in range(int(low.min()) + 1, int(high.max()) + 1):
        hit = (y > low) & (y <= high)
        block = "water"
        if kind == "ember":                                                    # looks like lava, burns nothing and nobody
            block = mix(("magma_block", 3), ("shroomlight", 1), size=4)
        elif kind == "ice":
            block = mix(("packed_ice", 4), ("blue_ice", 1), size=5)
        m.paint(np.full(hit.sum(), y), z[hit] + m.z0, x[hit] + m.x0, block)
    if kind == "ember":
        m.paint(high, z + m.z0, x + m.x0, mix(("orange_stained_glass", 5), ("shroomlight", 1), ("red_stained_glass", 1.5), size=4))
    for k in range(1, 9):                                                      # cliffs may not hang into the basin
        m.paint(high + k, z + m.z0, x + m.x0, "air")
    if kind == "water":
        for level in np.unique(high).tolist():
            d.plant_water(m, site.water & (site.surface == level), int(level), density=.14, lilies=.02, seed=4)


def hold_levels(m, plan: Plan, site: Site, land: dict):
    """Retaining walls and railings round everything the plan holds level."""
    a, b = land["floor"]
    wall = d.gradient(mix((land["rock"][0], 3), (land["rock"][1], 1)), mix((a, 6), (land["rock"][0], 1)), y0=plan.G - 6, y1=plan.G + 14)
    d.hold_edges(m, site.built & (site.edge > 0), wall, b, land.get("rail") or d.fam(land["trim"], "wall"))


def pave(m, plan: Plan, site: Site, land: dict):
    """Roads with stairs, then the floors of the zones, then bridges."""
    (a, b), (p, q), trim = land["floor"], land["path"], land["trim"]
    worn = [(n, .8) for n in d.AGED.get(a, ())]
    stone, road, loose = mix((a, 5), (b, 1.2), *worn, size=2.4), mix((p, 3), (q, 1)), mix((q, 2), (p, 1), (land["top"], 1), size=2)
    soft = tuple({land["top"], "moss_block", "podzol", "mud", "calcite", "packed_ice", "sandstone", "smooth_sandstone", "terracotta", "netherrack", "magma_block", land["soil"], *land["rock"], p, q, "stone", "dirt", "grass_block", "snow_block", "sand", "coarse_dirt"})
    rail = {n for n in (land.get("rail"), d.fam(trim, "wall")) if n}
    for i, r in enumerate(plan.routes):
        if r.kind == "road":
            d.road(m, [(v[0], v[1]) for v in r.points], r.width, stone if r.width > 5 else road, loose, stairs=trim, seed=i, on=soft)
    for i, zone in enumerate(plan.zones):
        out = away(zone.form, m.gx, m.gz)
        hit = (out <= .5) & (site.edge > 0) & ~site.water
        put = lambda mask, block: m.paint(np.full(int(mask.sum()), plan.G + zone.level), *(v + o for v, o in zip(np.nonzero(mask), (m.z0, m.x0))), block)      # noqa: B023, E731
        if zone.role == "garden":
            put(hit & (rand(m.gx, m.gz, seed=i) < .5) & (out > -2), mix((land["top"], 2), (q, 1)))
            continue
        if zone.role in ("field", "free"):                                     # stays natural ground
            continue
        if zone.role in BUILDINGS:
            put(hit, loose)
            put(hit & (out > -1.6), road)
            continue
        put(hit, stone if zone.role != "market" else road)
        put(hit & (out > -1), b)                                               # an edge in the second material
        if zone.shape == "round":
            for ring in (.62, .3) if min(zone.rx, zone.rz) > 8 else (.5,):
                r = np.hypot((m.gx - zone.x) / zone.rx, (m.gz - zone.z) / zone.rz)
                put(hit & (np.abs(r - ring) * min(zone.rx, zone.rz) < .6), b)
            if zone.role in ("plaza", "landmark"):                             # eight rays between the rings
                turn = np.arctan2(m.gz - zone.z, m.gx - zone.x) / (math.pi / 4)
                put(hit & (np.abs(turn - np.round(turn)) * r * min(zone.rx, zone.rz) < .5) & (r > .3), b)
        else:                                                                  # a second band inside the edge, and a carpet of stone down the middle
            if min(zone.rx, zone.rz) < 10:
                continue
            put(hit & (np.abs(out + 3.5) < .6), b)
            put(hit & (out < -4) & (np.abs(np.abs(m.gx - round(zone.x)) - 5) < .5), b)
    for r in plan.routes:
        if r.kind == "bridge":
            (x1, z1, l1), (x2, z2, l2) = r.points[0], r.points[-1]
            if land.get("pier") == "boards" and r.name == "pier" and x1 == x2 and l1 == l2:      # a jetty: boards on posts, open to the water on both sides
                half = int(r.width // 2)
                d.dock(m, round(x1) - half, round(min(z1, z2)), round(x1) + half, round(max(z1, z2)), plan.G + round(l1), land["wood"], rail=False, every=6)
                continue
            stone_deck = r.width > 3 or land.get("bridges") == "stone"
            w = land["wood"]
            d.bridge(m, (x1, plan.G + l1 + 1, z1), (x2, plan.G + l2 + 1, z2), r.width, rise=1 if r.width > 3 else 0 if l1 == l2 else .4, deck=a if stone_deck else d.fam(w), slab=(d.fam(trim, "slab") if stone_deck else f"{w}_slab"),
                     rail=d.fam(trim, "wall") if stone_deck else f"{w}_fence", arch=r.width > 3, lamp="lantern", piers=9 if r.width > 3 else 0)
    y, z, x = np.nonzero(np.isin(m.a, [i for i, n in enumerate(m.palette) if n.partition("[")[0] in rail]))
    for r in plan.routes:                                                      # no railing across a way; bridges high above it keep theirs
        lane, level = away(("lane", [(v[0], v[1]) for v in r.points], max(1, r.width / 2 - .5)), m.gx, m.gz) <= 0, site.top
        for end in (r.points[0], r.points[-1]) if r.kind == "bridge" else (None,):
            here = lane if end is None else lane & (np.hypot(m.gx - end[0], m.gz - end[1]) < 6)
            level = site.top if end is None else np.full(site.top.shape, plan.G + end[2])
            hit = here[z, x] & (np.abs(y - level[z, x]) < 4)
            m.a[y[hit], z[hit], x[hit]] = 0


def off_bridges(plan: Plan, m, gap=4) -> np.ndarray:
    """Free ground that lies under or beside no bridge: a tree that grows there stands in the way of whoever walks above."""
    far = np.full(m.gx.shape, True)
    for r in plan.routes:
        if r.kind == "bridge":
            far &= away(r.form, m.gx, m.gz) > gap
    return far


def close_holes(m, land: dict) -> int:
    """Fills columns without ground that lie in the middle of land, up to the lowest of their neighbours. Returns how many."""
    top, count = m.surface(), 0
    for z, x in np.argwhere(m.holes()).tolist():
        beside = [int(top[z + dz, x + dx]) for dz in (-1, 0, 1) for dx in (-1, 0, 1) if top[z + dz, x + dx] > 0]
        if beside:
            high = min(beside)
            m.a[max(0, high - 7):high - 1, z, x], m.a[high - 1, z, x] = m.id(land["rock"][0]), m.id(land["top"])
            count += 1
    return count


def clear_bridges(m, plan: Plan) -> None:
    """Takes away boughs that reach over the deck of a bridge. Run it after the trees."""
    plants = [i for i, n in enumerate(m.palette) if re.search(r"_(leaves|log|wood|sapling)$|vine", n.partition("[")[0])]
    for r in plan.routes:
        if r.kind != "bridge":
            continue
        dist, level = along(r.points, m.gx, m.gz)
        for z, x in np.argwhere(dist <= r.width / 2).tolist():
            low = plan.G + int(level[z, x]) + 1
            column = m.a[low:low + 5, z, x]
            column[np.isin(column, plants)] = 0


# ================================================================== out of the water
SWIM = 18                       # nobody swims further than this to a place where he can climb out


def swimmers(m, start) -> tuple[np.ndarray, np.ndarray]:
    """(cells [y, z, x] at the surface of water, blocks from each to the next place where a swimmer gets out; 9999 = nowhere).

    A swimmer climbs onto a block that is as high as the water, not onto one above it, and he climbs ladders. A place counts only
    when one can walk on from there to `start`, up and down without a drop."""
    names = [s.partition("[")[0] for s in m.palette]
    wet = np.array([n in mb.WET for n in names])[m.a]
    free = np.array([i == 0 or bool(mb._PLANTS.search(n)) for i, n in enumerate(names)])[m.a]
    top = np.zeros_like(wet)
    top[:-1] = wet[:-1] & free[1:] & ~wet[1:]
    home = m.reach(start, 1, 1, swim=False)
    out = np.zeros_like(wet)
    for axis, step in ((1, 1), (1, -1), (2, 1), (2, -1)):                      # dry ground beside the cell, on its own height or right above the block beside it
        side = np.roll(home, step, axis)
        out |= side
        out[:-1] |= side[1:]
    far = np.where(top & out, 0, 9999)
    for y in np.nonzero(top.any((1, 2)))[0].tolist():
        spread(top[y], far[y], far[y] == 0)
    return top, far


def spread(top, far, here, most=9999) -> None:
    """Writes into far (blocks, one layer) how far each cell of the water is from the cells `here`, where that is less than before."""
    n = 0
    while here.any() and n < most:
        n += 1
        here = grow(here, 1) & top & (far > n)
        far[here] = n


def ways_out(m, plan: Plan, site: Site, land: dict, most=60) -> int:
    """Whoever falls into the water gets out again: steps into the water where the bank is low, else a ladder, with an opened railing and a
    lantern on both sides, until no swimmer is further than SWIM blocks from one. Run it after the trees. Returns how many were built."""
    spawn = plan.at("arrival")
    top, far = swimmers(m, spawn)
    home, trim, count = m.reach(spawn, 1, 1, swim=False), land["trim"], 0
    names = np.array([s.partition("[")[0] for s in m.palette])
    rail = {i for i, n in enumerate(names) if n.endswith(("_wall", "_fence", "lantern", "_carpet", "torch")) or n == "snow"}
    air = lambda y, z, x: m.a[y, z, x] == 0 or bool(mb._PLANTS.search(m.palette[m.a[y, z, x]].partition("[")[0]))
    open_ = lambda y, z, x: air(y, z, x) or int(m.a[y, z, x]) in rail
    beside = np.zeros_like(top)
    for axis, step in ((1, 1), (1, -1), (2, 1), (2, -1)):
        beside |= np.roll(~top, step, axis)
    choices = []                                                              # (y, z, x of the water, feet level above, step to the bank z and x, does the way go on straight ahead, do people walk there)
    for y, z, x in np.argwhere(top & beside).tolist():
        for dz, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            ez, ex, iz, ix = z + dz, x + dx, z + 2 * dz, x + 2 * dx
            if not (0 <= iz < m.d and 0 <= ix < m.w) or top[y, ez, ex]:
                continue
            for f in range(y + 2, min(y + 9, m.h - 3)):
                if not (home[f, iz, ix] or home[f, ez, ex]) or m.rooms[f, ez, ex]:
                    continue
                floor = names[m.a[f - 1, ez, ex]]
                if floor != "air" and not floor.endswith(("_fence", "_wall", "_leaves")) and open_(f, ez, ex) and open_(f + 1, ez, ex) and all(air(h, z, x) for h in range(y + 1, f + 2)):
                    choices.append((y, z, x, f, dz, dx, bool(home[f, iz, ix]), bool(site.built[iz, ix]) or not site.built[ez, ex] and floor == names[m.a[f - 1, iz, ix]] and site.water[ez, ex]))
                break
    at, near = np.array([c[:3] for c in choices]).reshape(-1, 3), None
    liked = np.array([(1.6 if c[7] else 1) * (1 - .06 * (c[3] - c[0])) for c in choices])      # where people walk, and where it is low
    left = np.ones(len(choices), bool)
    while left.any() and count < most:
        if near is None:                                                      # how many lost swimmers each place would help
            lost, near = np.argwhere(top & (far > SWIM)), np.zeros(len(choices))
            for k in range(0, len(choices), 400):
                part = at[k:k + 400]
                near[k:k + 400] = ((part[:, None, 0] == lost[None, :, 0]) & (np.abs(part[:, None, 1:] - lost[None, :, 1:]).sum(-1) < SWIM)).sum(1)
        best = int((near * liked * left).argmax())
        if near[best] * left[best] < 6:
            break
        chosen = choices[best]
        y, z, x = chosen[:3]                                                  # from here on the water around it is near a way out
        grown, here = far[y].copy(), np.zeros(top[y].shape, bool)
        grown[z, x], here[z, x] = 0, True
        spread(top[y], grown, here, SWIM)
        left &= np.abs(at - at[best]).sum(1) > 4
        if ((far[y] > SWIM) & (grown <= SWIM) & top[y]).sum() > 5:                    # else a wall between two pools: near, but no help
            climb_out(m, chosen, trim, land, open_, top)
            far[y], count, near = grown, count + 1, None
    return count


def climb_out(m, choice, trim, land, open_, top) -> None:
    """One way out of the water, see ways_out."""
    y, z, x, f, dz, dx, inward, _ = choice
    look = {(0, 1): "east", (0, -1): "west", (1, 0): "south", (-1, 0): "north"}[(dz, dx)]
    away_ = {"east": "west", "west": "east", "south": "north", "north": "south"}[look]
    put = lambda h, cz, cx, block: m.set(cx + m.x0, h, cz + m.z0, block)
    high, stone = f - 1 - y, land["floor"][0]
    room = lambda cz, cx: 0 <= cz < m.d and 0 <= cx < m.w and top[y, cz, cx] and all(m.a[h, cz, cx] == 0 for h in range(y + 1, f + 2))
    wide = [s for s in (-1, 0, 1) if all(room(z + s * dx - k * dz, x + s * dz - k * dx) for k in range(high)) and m.is_solid(x + s * dz + dx + m.x0, f - 1, z + s * dx + dz + m.z0) and open_(f, z + s * dx + dz, x + s * dz + dx)] if high < 3 else []
    if wide == [-1, 0, 1]:
        for s in wide:
            cz, cx = z + s * dx, x + s * dz
            for k in range(high):                                             # from the bank down to the water, one step for each block of height
                step = f - 2 - k
                put(step, cz - k * dz, cx - k * dx, d.fam(trim, "stairs") + f"[facing={look}]")
                for h in range(step - 1, max(0, step - 9), -1):               # carried by the bed
                    if m.name(cx - k * dx + m.x0, h, cz - k * dz + m.z0) not in ("air", *mb.WET):
                        break
                    put(h, cz - k * dz, cx - k * dx, stone)
            for h in (f, f + 1):
                put(h, cz + dz, cx + dx, "air")
    else:
        for h in range(y - 1, f):
            if h < f - 1 and not m.is_solid(x + dx + m.x0, h, z + dz + m.z0) or not mb.is_full(m.name(x + dx + m.x0, h, z + dz + m.z0)):
                put(h, z + dz, x + dx, stone)                                 # something to lean on, also under a bridge
            wet = m.name(x + m.x0, h, z + m.z0) in mb.WET
            if h >= y or wet:
                put(h, z, x, f"ladder[facing={away_}{',waterlogged=true' if wet else ''}]")
        for h in (f, f + 1):
            put(h, z + dz, x + dx, "air")
    side = 2 if wide == [-1, 0, 1] else 1
    for s in (-side, side) if inward else ():                                 # two lights, so that it is seen from the water; on a narrow ledge they would stand in the way
        cz, cx = z + s * dx + dz, x + s * dz + dx
        if 0 <= cz < m.d and 0 <= cx < m.w and m.is_solid(cx + m.x0, f - 1, cz + m.z0) and open_(f, cz, cx) and open_(f + 1, cz, cx):
            put(f, cz, cx, d.fam(trim, "wall")), put(f + 1, cz, cx, "lantern")


def beds(plan: Plan, gap=10) -> list:
    """Where wide floors want a green bed: [(x, z, half width, half depth), ...], away from ways, doors, things and the view."""
    small = [(v[0], v[1]) for group in plan.spots.values() for v in group]
    a, b, out = plan.zone("arrival"), plan.zone("landmark"), []
    one = lambda form, x, z: float(away(form, np.array([float(x)]), np.array([float(z)]))[0])
    for q in plan.of("plaza"):
        if q.rx * q.rz < 150:
            continue
        flat = q.rx >= q.rz
        for z in np.arange(q.z - q.rz + 4, q.z + q.rz - 3, 2.0):
            for x in np.arange(q.x - q.rx + 5, q.x + q.rx - 4, 2.0):
                if min([99, *(math.hypot(x - u, z - v) for u, v in small)]) < 6.5 or min([99, *(math.hypot(x - v[0], z - v[1]) for v in out)]) < gap:
                    continue
                if one(q.form, x, z) > -4 or abs(one(("lane", [(a.x, a.z), (b.x, b.z)], 0), x, z)) < 8 or any(one(r.form, x, z) < 4 for r in plan.routes):
                    continue
                if any(one(o.form, x, z) < (7 if o.role in BUILDINGS else 4) for o in plan.zones if o is not q) or any(one(f, x, z) < 4 for f, *_ in plan.water):
                    continue
                out.append((round(x), round(z), 3 if flat else 2, 2 if flat else 3))
    return out


def lamps(m, plan: Plan, site: Site, gap=12) -> list:
    """Places for lamps along roads and round open places: [(x, z, look), ...], never in a door, on a way or beside another lamp."""
    asked = []
    for r in plan.routes:
        if r.kind == "road":
            asked += d.beside([(v[0], v[1]) for v in r.points], gap, r.width / 2 + 1, start=3)
    for q in plan.zones:
        if q.role in ("plaza", "arrival", "portals", "market", "view", "garden", "landmark", *EMPTY):
            n = max(4, round(2 * (q.rx + q.rz) * (.8 if q.shape == "round" else 1) * 1.8 / gap / 2) * 2)
            for k in range(n):
                t = 2 * math.pi * (k + .5) / n
                u, v = math.cos(t), math.sin(t)
                grow = 1 if q.shape == "round" else 1 / max(abs(u), abs(v))
                asked.append((round(q.x + u * grow * (q.rx - 1)), round(q.z + v * grow * (q.rz - 1)), ("west" if u > 0 else "east") if abs(u) > abs(v) else ("north" if v > 0 else "south")))
    out, taken = [], occupied(plan)
    for x, z, look in asked:
        if lamp_fits(m, plan, site, x, z, taken) and site.built[z - m.z0, x - m.x0] and all(math.hypot(x - a, z - b) >= gap * .75 for a, b, _ in out):
            out.append((x, z, look))
    return out


def dark_places(m, plan: Plan, site: Site, target=5, gap=9) -> list:
    """Where the ways and the ground beside them are still dark after lamps(): [(x, z, look), ...]. Monsters appear at light 0."""
    light, out, taken = m.light(), [], occupied(plan)
    y = np.clip(site.top.astype(int) + 1, 0, m.h - 1)
    here = np.take_along_axis(light, y[None], 0)[0]
    free = np.take_along_axis(m.a, y[None], 0)[0] == 0
    dark = np.argwhere(free & (here < target) & (site.near < 9) & (site.edge > 3) & ~site.water)
    order = np.argsort(site.near[dark[:, 0], dark[:, 1]] // 3 + rand(dark[:, 1], dark[:, 0], seed=m.seed + 5))      # on the floors first
    for z, x in dark[order].tolist():
        x, z = x + m.x0, z + m.z0
        if all(math.hypot(x - a, z - b) >= gap for a, b, _ in out) and lamp_fits(m, plan, site, x, z, taken):
            out.append((x, z, ("south", "west", "north", "east")[len(out) % 4]))
    return out


def occupied(plan: Plan) -> list:
    """Centres of the small things and beds of a plan."""
    return [(v[0], v[1]) for group in (*plan.spots.values(), beds(plan)) for v in group]


def lamp_fits(m, plan, site, x, z, taken) -> bool:
    """May a post stand here? Not in a door, on a way, in the view, in a bed or beside a small thing."""
    ix, iz, first = x - m.x0, z - m.z0, plan.zone("arrival")
    if not (2 < ix < m.w - 3 and 2 < iz < m.d - 3) or site.water[iz, ix] or site.road[iz, ix] < .4 or site.sight[iz, ix] < 4 or math.hypot(x - first.x, z - first.z) < 14 and site.sight[iz, ix] < 7:
        return False
    if any(math.hypot(x - v[0], z - v[2]) < 4 for v in m.marks.values()) or any(math.hypot(x - v[0], z - v[1]) < 4.5 for v in taken):
        return False
    if any(away(q.form, np.float64(x), np.float64(z)) < .5 for q in plan.of(*BUILDINGS)) or any(away(q.form, np.float64(x), np.float64(z)) < -1.6 for q in plan.of(*EMPTY)) or any(np.hypot(x - v[0], z - v[1]) < 4 for r in plan.routes if r.kind == "bridge" for v in (r.points[0], r.points[-1])):
        return False
    y = plan_feet(site, m, x, z)
    if y + 4 >= m.h or m.rooms[y, iz, ix]:                                     # inside the landmark
        return False
    return m.is_solid(x, y - 1, z) and not any(m.is_solid(x, y + h, z) for h in (1, 2, 3, 4))


def plan_feet(site, m, x, z) -> int:
    """First free block above the planned ground, whatever has been built over it since."""
    return int(site.top[round(z) - m.z0, round(x) - m.x0]) + 1


def views(plan: Plan) -> list[str]:
    """Pictures from the ground for `look`: back from the landmark, and across the first open place."""
    q = plan.zone("landmark")
    out = [f"stand:{q.x:g}:{plan.G + q.level + 1}:{round(q.z + q.rz - 1)}:0:4"]
    a, s = next(iter(plan.of("plaza") or plan.of("market", "portals")), None), next(iter(plan.of(*BUILDINGS)), None)
    if not a or not s:
        return out
    yaw = math.degrees(math.atan2(-(s.x - a.x), s.z - a.z))
    back, far = math.radians(yaw), .7
    things = [(v[0], v[1]) for group in plan.spots.values() for v in group]
    while True:
        x, z = a.x + math.sin(back) * a.rx * far, a.z - math.cos(back) * a.rz * far
        here = np.float64(x), np.float64(z)
        clear = all(away(o.form, *here) > 1.5 for o in plan.of(*BUILDINGS)) and all(away(form, *here) > 1 for form, *_ in plan.water) and all(math.hypot(x - u, z - v) > 3 for u, v in things)
        if clear or far < 0:                                                  # not from inside a house, a pond or a stall
            break
        far -= .05
    return out + [f"stand:{round(x)}:{plan.G + a.level + 1}:{round(z)}:{yaw:.0f}:-8"]


# ================================================================== rules
def priors() -> dict:
    try:
        return json.loads(PRIORS.read_text(encoding="utf-8"))["measured"]
    except (OSError, ValueError, KeyError):                              # a project may carry map_plan.py without the data folder
        return {}


def check(plan: Plan) -> list[str]:
    """Everything that would make a bad map, each with the fix. Empty = go and build."""
    out = []
    say = out.append
    roles = [q.role for q in plan.zones]
    for need in ("arrival", "landmark"):
        if roles.count(need) != 1:
            say(f"the plan needs exactly one zone with the role {need}, it has {roles.count(need)}")
    if out:
        return out
    names = [q.name for q in plan.zones] + [r.name for r in plan.routes]
    for n in sorted({n for n in names if names.count(n) > 1}):
        say(f"two things are called {n!r}: give each its own name")
    for q in plan.zones:
        if q.role not in ROLES:
            say(f"{q.name}: unknown role {q.role!r}; use {', '.join(ROLES)}")
    w, deep = plan.reach()
    gz, gx = np.mgrid[-deep:deep, -w:w]
    # overlaps
    area = {q.name: away(q.form, gx, gz) <= -.5 for q in plan.zones}
    for i, a in enumerate(plan.zones):
        for b in plan.zones[i + 1:]:
            both = int((area[a.name] & area[b.name]).sum())
            if both > 6 and "plaza" not in (a.role, b.role) and "pier" not in (a.role, b.role):
                say(f"{a.name} and {b.name} overlap by {both} blocks: move one of them")
    for q in plan.of("arena"):
        if min(q.rx, q.rz) < 12:
            say(f"{q.name} is {2 * min(q.rx, q.rz):g} blocks wide: a fight needs 24, half width and half depth 12 or more")
    guides = plan.spots.get("npc", [])
    if len(guides) > 1:
        called = [v[3] if len(v) > 3 else "" for v in guides]
        for v, name in zip(guides[1:], called[1:]):
            if not name:
                say(f"the npc at {v[:2]} has no name and becomes a twin of the first: write ({v[0]:g}, {v[1]:g}, {json.dumps(v[2])}, \"Name\", \"what they do\")")
        for name in sorted({n for n in called if n and called.count(n) > 1}):
            say(f"two npcs are called {name}: a click finds only one of them, give each its own name")
    small = [(k, v) for k, group in plan.spots.items() if k not in ("gate", "fall", "boat", "ship") for v in group]
    for i, (k, v) in enumerate(small):
        for k2, v2 in small[i + 1:]:
            need = 8 if k == k2 == "portal" else 5 if "stall" in (k, k2) else 3.5
            if math.hypot(v[0] - v2[0], v[1] - v2[1]) < need:
                say(f"{k} at {v[:2]} and {k2} at {v2[:2]} stand in each other's way: {need:g} blocks apart at least")
        for x, z, wide in plan.spots.get("gate", []):
            if wide / 2 - 1.5 < abs(v[0] - x) < wide / 2 + 3.5 and abs(v[1] - z) < 3.5:
                say(f"{k} at {v[:2]} stands in a post of the gate at {(x, z)}: move one of them by 4 blocks")
        for q in plan.of(*BUILDINGS):
            if away(q.form, np.float64(v[0]), np.float64(v[1])) < 0:
                say(f"{k} at {v[:2]} stands in the building {q.name}")
    for r in plan.routes:
        lane = away(("lane", r.form[1], max(1, r.width / 2 - 1)), gx, gz) <= 0
        for q in plan.of(*BUILDINGS):
            inner = replace(q, rx=q.rx - 2, rz=q.rz - 2)
            if (lane & (away(inner.form, gx, gz) <= 0)).sum() > 4:
                say(f"the route {r.name} runs through the building {q.name}: move the route or the zone")
        for p, q in zip(r.points, r.points[1:]):
            run, rise = math.hypot(q[0] - p[0], q[1] - p[1]), abs(q[2] - p[2])
            limit = .5 if r.kind == "bridge" else .9
            if rise > run * limit + .01:
                say(f"{r.name} climbs {rise:g} blocks on {run:.0f} between {p[:2]} and {q[:2]}: at most {limit:g} per block, make it longer or turn it")
    # can one walk to every zone on the ground the plan really makes?
    feet = walk(plan, gx, gz)
    for q in plan.zones:
        if not (feet & area[q.name]).any():
            say(f"{q.name} cannot be reached: end a route inside it at level {q.level}")
    # what a player sees on arrival
    a, b = plan.zone("arrival"), plan.zone("landmark")
    far = math.hypot(a.x - b.x, a.z - b.z)
    lo, hi = 38, 125
    if not lo <= far <= hi:
        say(f"arrival and landmark are {far:.0f} blocks apart: keep {lo} to {hi}, best about {priors().get('arrival_to_landmark', {}).get('median', 63):.0f}")
    turn = math.degrees(math.atan2(-(b.x - a.x), b.z - a.z)) - plan.yaw
    if abs((turn + 180) % 360 - 180) > 35:
        say(f"players look {plan.yaw} but the landmark is {abs((turn + 180) % 360 - 180):.0f} degrees beside: turn yaw or move the arrival")
    hidden = sight(plan)
    if hidden[0] < .6:
        say(f"only {hidden[0]:.0%} of the landmark can be seen from the arrival, {hidden[1]} stands in between: move it, lower it, or raise one end")
    for x, z, *_ in plan.spots.get("gate", []):
        near = math.hypot(a.x - x, a.z - z)
        if 5.4 / max(1, near) < (b.level + (b.high or TALL["landmark"]) - a.level - 1.6) / far:
            say(f"the gate at {(x, z)} covers the landmark with its beam: move it closer than {5.4 * far / (b.level + (b.high or TALL['landmark']) - a.level - 1.6):.0f} blocks to the arrival, or leave it out")
    rise = math.degrees(math.atan2(b.level + (b.high or TALL["landmark"]) - a.level - 1.6, far))
    if rise < 14:
        say(f"the landmark ends {rise:.0f} degrees above the horizon and will look small: raise its level, make it higher or closer (14 or more)")
    if rise > 44.5:
        fits = math.floor(math.tan(math.radians(40)) * far - b.level + a.level + 1.6)
        say(f"the landmark ends {rise:.0f} degrees above the horizon: players see 35 without looking up, so its top is cut off in the first view. Make it at most {fits} high or move the arrival {max(1, math.ceil((b.level + (b.high or TALL['landmark']) - a.level - 1.6) / math.tan(math.radians(40)) - far))} blocks away from it")
    if plan.layout != "plaza" and len({q.level for q in plan.zones}) < 3:
        say("fewer than three walking levels: a flat map looks like a model on a table; steps of 4 to 8 blocks read best")
    return out


def walk(plan: Plan, gx, gz):
    """Columns of zones and roads that can be reached from the arrival with steps of one block. A bridge joins its two ends."""
    level, best = np.full(gx.shape, np.nan), np.full(gx.shape, 1e9)
    for q in (*[r for r in plan.routes if r.kind == "road"], *plan.zones):
        if isinstance(q, Zone):
            dist, value = away(q.form, gx, gz), np.full(gx.shape, float(q.level))
        else:
            dist, value = along(q.points, gx, gz)
            dist = dist - q.width / 2
        hit = (dist <= .5) & (dist < best if not isinstance(q, Zone) else True)
        level[hit], best[hit] = np.floor(value[hit] + .5), dist[hit]      # not np.round: it makes steps of two
    ends = [[(np.hypot(gx - p[0], gz - p[1]) <= r.width / 2 + 1) & (np.abs(level - p[2]) <= 1) for p in (r.points[0], r.points[-1])] for r in plan.routes if r.kind == "bridge"]
    a = plan.zone("arrival")
    seen = np.zeros(gx.shape, bool)
    seen[np.unravel_index(np.hypot(gx - a.x, gz - a.z).argmin(), gx.shape)] = True
    while True:
        more = seen.copy()
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            more |= np.roll(seen, step, axis) & (np.abs(level - np.roll(level, step, axis)) <= 1)
        for one, other in ends:
            if (more & one).any() or (more & other).any():
                more |= one | other
        if (more == seen).all():
            return seen
        seen = more


def sight(plan: Plan) -> tuple[float, str]:
    """(share of the landmark that is visible from the arrival, what hides most of it)."""
    a, b = plan.zone("arrival"), plan.zone("landmark")
    eye, high = a.level + 2.6, b.high or TALL["landmark"]
    walls = [(q.name, replace(q, rx=max(1, q.rx - 1), rz=max(1, q.rz - 1)).form, q.level + (q.high or TALL.get(q.role, 0))) for q in plan.zones if q not in (a, b)]
    walls += [("a crag", f, h + 0.0) for f, h in plan.rocks]
    seen, count, blame = 0, 0, {}
    for u in np.linspace(-.6, .6, 5):
        for h in np.linspace(.25, 1, 6):
            t = np.linspace(.04, 1 - b.rz / math.hypot(a.x - b.x, a.z - b.z), 90)
            x, z, y = a.x + (b.x + u * b.rx - a.x) * t, a.z + (b.z - a.z) * t, eye + (b.level + h * high - eye) * t
            hit = next((n for n, form, top in walls if ((away(form, x, z) < (-2 if n == "a crag" else 0)) & (y < top)).any()), None)
            count, seen = count + 1, seen + (hit is None)
            if hit:
                blame[hit] = blame.get(hit, 0) + 1
    return seen / count, max(blame, key=blame.get) if blame else "nothing"


# ================================================================== layouts
def street(rng, s):
    lane = [(0, 52, 0), (0, 42, 0), (3 * s, 30, 1), (-1 * s, 18, 3), (0, 8, 4), (0, 0, 4)]
    return Plan("street", [
        Zone("arrival", "arrival", 0, 46, 6, 6, 0, "north", "round"),
        Zone("square", "plaza", 0, -5, 12, 11, 4, "south", "round"),
        Zone("landmark", "landmark", 0, -38, 14, 14, 9, "south", "round"),
        Zone("shop", "shop", -12 * s, 34, 6.5, 8, 1, "east" if s > 0 else "west"),
        Zone("inn", "inn", 14 * s, 36, 6.5, 8, 1, "west" if s > 0 else "east"),
        Zone("weaver", "house", 13 * s, 20, 6.5, 7, 3, "west" if s > 0 else "east"),
        Zone("potter", "house", -12 * s, 18, 6.5, 7, 3, "east" if s > 0 else "west"),
        Zone("bakery", "house", -19 * s, -6, 6.5, 8, 4, "east" if s > 0 else "west"),
        Zone("tea house", "house", 19 * s, -8, 6.5, 8, 4, "west" if s > 0 else "east"),
        Zone("gates", "portals", -31 * s, 9, 10, 9, 0, "south"),
        Zone("upper court", "garden", 33 * s, 8, 9, 10, 11, "west" if s > 0 else "east"),
    ], [
        Route("street", lane, 7),
        Route("stairs", [(0, -14, 4), (0, -16.5, 4), (0, -23.5, 9), (0, -27, 9)], 7),
        Route("west alley", [(-1 * s, 8, 4), (-10 * s, 8, 4), (-20 * s, 8, 0), (-24 * s, 9, 0)], 4),
        Route("east alley", [(0, 8, 4), (12 * s, 7, 4), (23 * s, 7, 11), (27 * s, 8, 11)], 4),
    ], rocks=[(("round", 34 * s, 34, 14, 15), 20), (("round", -31 * s, 33, 13, 13), 14), (("round", 27 * s, -39, 14, 13), 28), (("round", -29 * s, -37, 15, 15), 22), (("round", 4 * s, -60, 20, 10), 34)],
        spots={"portal": [(-36 * s, 4, "south"), (-27 * s, 4, "south")], "npc": [(5, -1, "south")], "board": [(-5 * s, 45, "east" if s > 0 else "west")], "stall": [(-8, -11, "south"), (8, -11, "south"), (32 * s, 2, "south")],
               "bench": [(-4, 3, "north"), (3, -13, "south"), (36 * s, 12, "north")], "gate": [(0, 40, 7)], "crate": [(-8, 0, "east")]},
        margin=11, blend=4)


def terraces(rng, s):
    return Plan("terraces", [
        Zone("arrival", "arrival", 0, 56, 8, 7, 1, "north", "round"),
        Zone("gates", "portals", -23 * s, 52, 10, 8, 0, "south", "round"),
        Zone("lower terrace", "plaza", 0, 27, 33, 9, 5),
        Zone("middle terrace", "plaza", 0, 2, 35, 9, 11),
        Zone("landmark", "landmark", 0, -29, 16, 15, 18, "south", "round"),
        Zone("shop", "shop", -18 * s, 24, 8, 6, 5),
        Zone("inn", "inn", 18 * s, 24, 8, 6, 5),
        Zone("mill", "house", 18 * s, -1, 8, 6, 11),
        Zone("workshop", "house", -26 * s, -1, 8, 6, 11),
        Zone("lookout", "view", 40 * s, -20, 6, 6, 23, "south", "round"),
    ], [
        Route("path to the gates", [(0, 56, 1), (-10 * s, 54, 1), (-17 * s, 53, 0), (-20 * s, 52, 0)], 4),
        Route("first stairs", [(0, 52, 1), (8 * s, 46, 1), (21 * s, 41.5, 5), (24 * s, 36, 5), (25 * s, 33, 5)], 5),
        Route("second stairs", [(-29 * s, 26, 5), (-29 * s, 14.5, 5), (-17 * s, 14.5, 11), (-16 * s, 9, 11)], 4),
        Route("third stairs", [(30 * s, 4, 11), (30 * s, -10.5, 11), (17 * s, -14.5, 18), (9 * s, -19, 18)], 4),
        Route("ridge path", [(12 * s, -28, 18), (22 * s, -30, 18), (34 * s, -24, 23), (39 * s, -21, 23)], 3),
    ], rocks=[(("round", -26 * s, -34, 13, 16), 34), (("round", -8 * s, -56, 20, 12), 46), (("round", 20 * s, -52, 17, 11), 38), (("round", -46 * s, 0, 11, 16), 24), (("round", 45 * s, 6, 9, 13), 20), (("round", -43 * s, 30, 10, 11), 14)],
        water=[(("round", 0, 25, 5, 4.5), 5, 2), (("round", 0, 43, 9, 3.5), -1, 3)],
        spots={"portal": [(-28 * s, 49, "south"), (-19 * s, 49, "south")], "npc": [(-7 * s, 57, "east" if s > 0 else "west")], "board": [(6 * s, 59, "west" if s > 0 else "east")], "stall": [(-28 * s, 33, "north"), (-7, -3, "south"), (7, -3, "south")],
               "bench": [(-9, 32, "south"), (9, 32, "south"), (-6, 8, "south"), (6, 8, "south"), (40 * s, -23, "south")], "crate": [(-13 * s, -4, "south")], "gate": [(0, 50.5, 9)], "fall": [(0, 13, "south", 11, 5), (0, 37, "south", 5, -1)]},
        margin=10, blend=1.5)


def stairway(rng, s):
    inward, outward = ("east", "west") if s > 0 else ("west", "east")
    return Plan("stairway", [
        Zone("arrival", "arrival", 0, 60, 9, 7, 0, "north", "round"),
        Zone("gates", "portals", -22 * s, 59, 9, 8, 0, "south", "round"),
        Zone("lower terrace", "plaza", 0, 30, 24, 9, 6),
        Zone("middle terrace", "plaza", 0, 4, 24, 9, 12),
        Zone("landmark", "landmark", 0, -31, 16, 15, 22, "south", "round"),
        Zone("shop", "shop", -19 * s, 30, 6.5, 8, 6, inward),
        Zone("inn", "inn", 19 * s, 30, 6.5, 8, 6, outward),
        Zone("mill", "house", 19 * s, 4, 6.5, 8, 12, outward),
        Zone("workshop", "house", -19 * s, 4, 6.5, 8, 12, inward),
        Zone("lookout", "view", 29 * s, -31, 6, 6, 26, "south", "round"),
    ], [
        Route("path to the gates", [(0, 59, 0), (-13 * s, 59, 0), (-18 * s, 59, 0)], 5),
        Route("first stairs", [(0, 54, 0), (0, 49, 0), (0, 41, 6), (0, 38, 6)], 11),
        Route("second stairs", [(0, 22.5, 6), (0, 20.5, 6), (0, 13.5, 12), (0, 11, 12)], 11),
        Route("third stairs", [(0, -3, 12), (0, -5, 12), (0, -16.5, 22), (0, -19, 22)], 9),
        Route("ridge path", [(13 * s, -31, 22), (17 * s, -31, 22), (23 * s, -31, 26), (27 * s, -31, 26)], 3),
    ], rocks=[(("lane", [(-39 * s, 42), (-40 * s, 6), (-32 * s, -34)], 9), 30), (("lane", [(39 * s, 44), (41 * s, 4), (44 * s, -30)], 9), 27), (("round", -22 * s, -53, 9, 10), 46), (("round", 24 * s, -50, 8, 8), 34)],
        spots={"portal": [(-26 * s, 57, "south"), (-17 * s, 57, "south")], "npc": [(-8, 34, "south")], "board": [(6 * s, 63, outward)], "stall": [(-9, 0, "south"), (9, 0, "south")],
               "bench": [(-9, 24, "south"), (9, 24, "south"), (29 * s, -34, "south")], "crate": [(9, 34, "south")], "gate": [(0, 53, 9)]},
        margin=9, blend=1.5)


def hamlet(rng, s):
    left, right = ("east", "west") if s > 0 else ("west", "east")
    return Plan("village", [
        Zone("arrival", "arrival", 0, 57, 6, 6, 0, "north", "round"),
        Zone("village green", "plaza", 0, 2, 15, 13, 3, "south", "round"),
        Zone("landmark", "landmark", 0, -37, 15, 14, 8, "south", "round"),
        Zone("west field", "field", -19 * s, 37, 13, 11, 0),
        Zone("east field", "field", 19 * s, 37, 13, 11, 0),
        Zone("old tree yard", "free", -31 * s, 6, 11, 11, 3, left, "round"),
        Zone("shop", "shop", 25 * s, 11, 6.5, 8, 3, right),
        Zone("inn", "inn", 25 * s, -9, 6.5, 8, 3, right),
        Zone("farmhouse", "house", 44 * s, 1, 6.5, 8, 5, right),
        Zone("weaver", "house", -26 * s, -17, 8, 6.5, 3, "south"),
        Zone("potter", "house", -44 * s, -15, 8, 6.5, 5, "south"),
        Zone("gates", "portals", 44 * s, 32, 9, 8, 0, "south"),
    ], [
        Route("village road", [(0, 57, 0), (0, 26, 0), (0, 21, 3), (0, 10, 3)], 6),
        Route("stairs", [(0, -8, 3), (0, -12, 3), (0, -20, 8), (0, -24, 8)], 7),
        Route("east lane", [(11 * s, 1, 3), (19 * s, 1, 3), (29 * s, 1, 3), (38 * s, 1, 5)], 4),
        Route("west lane", [(-11 * s, 3, 3), (-20 * s, 4, 3), (-26 * s, 5, 3)], 4),
        Route("potters' lane", [(-13 * s, -3, 3), (-22 * s, -8, 3), (-32 * s, -7, 4), (-43 * s, -7, 5)], 3),
        Route("gate path", [(3 * s, 51.5, 0), (32 * s, 51.5, 0), (41 * s, 45, 0), (43 * s, 38, 0)], 4),
        Route("field path", [(-2 * s, 51.5, 0), (-33 * s, 51.5, 0), (-35.5 * s, 46, 0), (-35.5 * s, 28, 0), (-34 * s, 23, 1), (-32 * s, 14, 3)], 3),
    ], rocks=[(("round", -23 * s, -45, 10, 13), 38), (("round", 24 * s, -43, 11, 14), 44), (("round", 3 * s, -63, 20, 10), 40), (("round", 45 * s, -24, 9, 12), 28), (("round", -56 * s, 10, 8, 14), 26), (("round", 60 * s, 12, 8, 12), 20), (("round", -51 * s, 40, 8, 10), 16)],
        water=[(("round", 14 * s, 18.5, 6, 3), 1, 2)],
        spots={"portal": [(40 * s, 30, "south"), (48 * s, 30, "south")], "npc": [(6, 12, "south")], "board": [(-5, 60, "east")], "stall": [(-10, -3, "east"), (10, -5, "west"), (-7, 9, "east")], "bench": [(-5, -9, "south"), (5, -9, "south")],
               "crate": [(9, 7, "west")], "gate": [(0, 49, 7)], "tree": [(-33 * s, 5, "south")], "well": [(-25 * s, 11, "south")], "table": [(-31 * s, 13, "south"), (-37 * s, 11, "south"), (-27 * s, -1, "south")]},
        margin=11, blend=5)


def ring(rng, s):
    k, sides = 40, ("east", "west") if s > 0 else ("west", "east")
    turn = lambda points: [(p[0] * s, *p[1:]) for p in points]
    return Plan("ring", [
        Zone("arrival", "arrival", 0, 55, 8, 6, 5, "north", "round"),
        Zone("landmark", "landmark", 0, 0, 15, 15, 5, "south", "round"),
        Zone("shop", "shop", -50 * s, 4, 6.5, 8, 0, sides[0]),
        Zone("inn", "inn", 50 * s, -4, 6.5, 8, 3, sides[1]),
        Zone("boathouse", "house", -35 * s, -36, 8, 6.5, 3, "south"),
        Zone("chapel", "house", 33 * s, -39, 8, 6.5, 5, "south"),
        Zone("north court", "plaza", 0, -50, 11, 9, 5, "south", "round"),
        Zone("gates", "portals", -34 * s, 35, 10, 9, 0, "south", "round"),
        Zone("market", "market", 34 * s, 34, 10, 9, 0, "south", "round"),
    ], [
        Route("shore path west", turn(arc(0, 0, k, 90, 180) + arc(0, 0, k, 180, 225, 0, 3)[1:] + arc(0, 0, k, 225, 270, 3, 5)[1:]), 5),
        Route("shore path east", turn(arc(0, 0, k, 90, 30) + arc(0, 0, k, 30, 0, 0, 3)[1:] + arc(0, 0, k, 0, -45, 3, 5)[1:] + arc(0, 0, k, -45, -90, 5)[1:]), 5),
        Route("steps", [(0, 53, 5), (0, 49.5, 5), (0, 42, 0), (0, 40, 0)], 7),
        Route("bridge", [(0, 37, 0), (0, 14, 5)], 5, "bridge"),
        Route("north bridge", [(0, -37, 5), (0, -14, 5)], 3, "bridge"),
    ], rocks=[(("round", -62 * s, -26, 13, 18), 26), (("round", 62 * s, -27, 12, 15), 30), (("round", -20 * s, -64, 17, 10), 32), (("round", 22 * s, -65, 16, 10), 24), (("round", -62 * s, 24, 11, 10), 16), (("round", 60 * s, 22, 12, 14), 20), (("round", -20 * s, 62, 9, 8), 12), (("round", 21 * s, 61, 9, 8), 13)],
        water=[(("round", 0, 0, 36, 36), -2, 7)],
        spots={"portal": [(-38 * s, 34, "south"), (-29 * s, 34, "south")], "npc": [(5, 44, "south")], "board": [(-6 * s, 55, sides[0])], "stall": [(29 * s, 38, "north"), (33 * s, 29, "south"), (39 * s, 37, "north")],
               "bench": [(-6, -46, "south"), (6, -46, "south")], "crate": [(6, -53, "south")], "gate": [], "boat": [(-24 * s, 14, "south"), (22 * s, -17, "west")]},
        margin=9, blend=5)


def harbour(rng, s):
    left, right = ("east", "west") if s > 0 else ("west", "east")
    return Plan("harbour", [
        Zone("arrival", "arrival", 0, 40, 5, 5, 0, "north"),
        Zone("landmark", "landmark", 0, -46, 15, 14, 12, "south", "round"),
        Zone("quay", "plaza", 0, -10, 26, 5, 0),
        Zone("harbour west", "plaza", -36 * s, 10, 7, 15, 0),
        Zone("harbour east", "plaza", 36 * s, 10, 7, 15, 0),
        Zone("shop", "shop", -24 * s, -31, 8, 6, 6, "south"),
        Zone("captain", "house", 25 * s, -31, 8, 6, 6, "south"),
        Zone("chandler", "house", -44 * s, -31, 8, 6, 9, "south"),
        Zone("inn", "inn", 49 * s, 12, 6.5, 8, 0, right),
        Zone("net loft", "house", -49 * s, 14, 6.5, 8, 0, left),
        Zone("gates", "portals", 34 * s, 37, 10, 8, 1, "south"),
        Zone("mole", "view", -30 * s, 44, 7, 6, 3, "south", "round"),
    ], [
        Route("pier", [(0, 36, 0), (0, -7, 0)], 5, "bridge"),
        Route("quay west", [(-22 * s, -10, 0), (-32 * s, -6, 0), (-36 * s, 2, 0)], 7),
        Route("quay east", [(22 * s, -10, 0), (32 * s, -6, 0), (36 * s, 2, 0)], 7),
        Route("harbour steps", [(0, -13, 0), (0, -14.5, 0), (0, -21.5, 6), (0, -23, 6)], 7),
        Route("upper street", [(-44 * s, -23, 9), (-38 * s, -23, 9), (-31 * s, -22.5, 6), (0, -22.5, 6), (27 * s, -22.5, 6)], 5),
        Route("tower stairs", [(0, -23, 6), (0, -24.5, 6), (0, -32, 12), (0, -35, 12)], 7),
        Route("mole path", [(-36 * s, 22, 0), (-37 * s, 32, 1), (-33 * s, 42, 3)], 4),
        Route("gate path", [(36 * s, 22, 0), (35 * s, 32, 1)], 5),
    ], rocks=[(("round", -24 * s, -52, 13, 13), 28), (("round", 26 * s, -53, 14, 13), 34), (("round", 2 * s, -69, 20, 9), 34), (("round", 52 * s, -20, 13, 14), 22), (("round", -63 * s, -10, 10, 15), 22), (("round", -48 * s, 37, 9, 9), 12)],
        water=[(("round", 0, 24, 29, 30), -2, 8)],
        spots={"portal": [(30 * s, 35, "south"), (39 * s, 35, "south")], "npc": [(5, -8, "south")], "board": [(-4, 42, "east")], "stall": [(-12, -13, "south"), (12, -13, "south"), (39 * s, 4, right), (-39 * s, 3, left)],
               "bench": [(-8, -7, "south"), (10, -7, "south"), (-30 * s, 47, "south")], "crate": [(-39 * s, 22, left)], "gate": [], "ship": [(-16 * s, 22, "south")], "boat": [(14 * s, 12, "west"), (17 * s, 30, "south"), (-9 * s, 6, "east")]},
        margin=9, blend=3)


def canyon(rng, s):
    return Plan("canyon", [
        Zone("arrival", "arrival", -4 * s, 50, 8, 6, 2, "north", "round"),
        Zone("landmark", "landmark", 0, -35, 15, 14, 10, "south", "round"),
        Zone("west bank", "plaza", -13 * s, 20, 8, 11, 0),
        Zone("east bank", "plaza", 14 * s, 2, 8, 11, 0),
        Zone("west ledge", "view", -31 * s, 24, 6, 10, 15, "east" if s > 0 else "west"),
        Zone("east ledge", "garden", 31 * s, 24, 6, 12, 15, "west" if s > 0 else "east"),
        Zone("shop", "shop", -27 * s, 5, 6.5, 8, 0, "east" if s > 0 else "west"),
        Zone("inn", "inn", 28 * s, 0, 6.5, 8, 0, "west" if s > 0 else "east"),
        Zone("cliff house", "house", 43 * s, 20, 6.5, 8, 15, "west" if s > 0 else "east"),
        Zone("hermit", "house", -43 * s, 28, 6.5, 8, 15, "east" if s > 0 else "west"),
        Zone("gates", "portals", 16 * s, 38, 9, 8, 0, "south"),
    ], [
        Route("canyon road", [(-4 * s, 50, 2), (-11 * s, 40, 1), (-13 * s, 30, 0)], 5),
        Route("ford bridge", [(-7 * s, 11, 0), (8 * s, 6, 0)], 4, "bridge"),
        Route("gate bridge", [(-7 * s, 28, 0), (9 * s, 33, 0)], 4, "bridge"),
        Route("shop lane", [(-13 * s, 12, 0), (-17 * s, 4, 0), (-20 * s, 3, 0)], 6),
        Route("temple stairs", [(13 * s, -6, 0), (12.5 * s, -10, 0), (8 * s, -22.5, 10), (5 * s, -27, 10)], 6),
        Route("ledge stairs", [(-20 * s, 8, 0), (-19 * s, -7, 0), (-26 * s, -9, 2), (-37 * s, -4, 7), (-38 * s, 11, 14), (-33 * s, 16, 15)], 3),
        Route("rope bridge", [(-25.5 * s, 25, 15), (25.5 * s, 25, 15)], 3, "bridge"),
    ], rocks=[(("lane", [(-50 * s, 48), (-52 * s, 14), (-48 * s, -22)], 13), 32), (("lane", [(50 * s, 44), (54 * s, 8), (46 * s, -24)], 13), 36), (("round", -31 * s, -39, 16, 16), 40), (("round", 31 * s, -40, 16, 15), 44), (("round", -32 * s, 46, 12, 9), 24), (("round", 34 * s, 50, 13, 9), 26), (("round", 0, -60, 24, 11), 34)],
        water=[(("lane", [(9 * s, 55), (3 * s, 42), (-1 * s, 26), (1 * s, 8), (-3 * s, -6), (-6 * s, -14)], 4.5), -2, 4)],
        spots={"portal": [(12 * s, 36, "south"), (20 * s, 36, "south")], "npc": [(-10 * s, 26, "north")], "board": [(-9 * s, 49, "east" if s > 0 else "west")], "stall": [(-15 * s, 22, "east" if s > 0 else "west"), (17 * s, 8, "west" if s > 0 else "east"), (31 * s, 32, "north")],
               "bench": [(-31 * s, 30, "north"), (10 * s, 8, "north")], "crate": [(18 * s, -6, "west" if s > 0 else "east")], "gate": []},
        margin=9, blend=2)


def courtyard(rng, s):
    return Plan("courtyard", [
        Zone("arrival", "arrival", 0, 36, 7, 5, 0, "north"),
        Zone("forecourt", "plaza", 0, 24, 33, 17, 0),
        Zone("inner court", "plaza", 0, -8, 33, 11, 4),
        Zone("landmark", "landmark", 0, -40, 17, 14, 9, "south"),
        Zone("shop", "shop", -25 * s, 27, 6.5, 8, 0, "east" if s > 0 else "west"),
        Zone("inn", "inn", 25 * s, 27, 6.5, 8, 0, "west" if s > 0 else "east"),
        Zone("west gallery", "house", -25 * s, -8, 6.5, 8, 4, "east" if s > 0 else "west"),
        Zone("east gallery", "house", 25 * s, -8, 6.5, 8, 4, "west" if s > 0 else "east"),
        Zone("quiet garden", "garden", -27 * s, -40, 7, 12, 9, "east" if s > 0 else "west"),
        Zone("gates", "portals", 27 * s, -40, 8, 12, 9, "south"),
    ], [
        Route("great stairs", [(0, 9, 0), (0, 7.5, 0), (0, 2.5, 4), (0, 1, 4)], 13),
        Route("podium stairs", [(0, -17, 4), (0, -19.5, 4), (0, -25.5, 9), (0, -29, 9)], 9),
        Route("garden passage", [(-14 * s, -42, 9), (-22 * s, -42, 9)], 5),
        Route("gate passage", [(14 * s, -42, 9), (22 * s, -42, 9)], 5),
    ], rocks=[(("round", -22 * s, -67, 17, 9), 26), (("round", 10 * s, -70, 20, 10), 34), (("round", -50 * s, -24, 8, 12), 18), (("round", 50 * s, -14, 8, 13), 22)],
        water=[(("box", 0, 22, 3.5, 7), 0, 2)],
        spots={"portal": [(23 * s, -47, "south"), (31 * s, -47, "south")], "npc": [(-7, 32, "north")], "board": [(8, 38, "north")], "stall": [(-12 * s, 14, "south"), (12 * s, 14, "south"), (-13 * s, -14, "south")], "bench": [(-7, 24, "east"), (7, 24, "west"), (-27 * s, -34, "north"), (-27 * s, -46, "south")],
               "crate": [(12 * s, -14, "south")], "gate": []},
        walls=[((-38, 45), (38, 45), 0), ((38, 45), (38, 5), 0), ((38, 5), (38, -22), 4), ((38, -22), (38, -58), 9), ((38, -58), (-38, -58), 9), ((-38, -58), (-38, -22), 9), ((-38, -22), (-38, 5), 4), ((-38, 5), (-38, 45), 0)],
        margin=13, blend=2)


def islets(rng, s):
    return Plan("islets", [
        Zone("arrival", "arrival", 0, 42, 6, 5, 0, "north", "round"),
        Zone("hub", "plaza", 0, 28, 15, 14, 0, "south", "round"),
        Zone("landmark", "landmark", 0, -32, 16, 15, 9, "south", "round"),
        Zone("shop", "shop", -46 * s, 26, 6.5, 8, 5, "east" if s > 0 else "west"),
        Zone("west yard", "market", -34 * s, 25, 6, 8, 5, "east" if s > 0 else "west"),
        Zone("inn", "inn", 47 * s, 18, 6.5, 8, -4, "west" if s > 0 else "east"),
        Zone("east yard", "plaza", 35 * s, 18, 6, 8, -4, "west" if s > 0 else "east"),
        Zone("gates", "portals", -39 * s, -12, 10, 9, 12, "south", "round"),
        Zone("orchard", "garden", 40 * s, -24, 10, 9, 4, "south", "round"),
    ], [
        Route("great bridge", [(0, 15, 0), (0, -18, 9)], 5, "bridge"),
        Route("west bridge", [(-13 * s, 28, 0), (-29 * s, 26, 5)], 3, "bridge"),
        Route("east bridge", [(13 * s, 25, 0), (30 * s, 19, -4)], 3, "bridge"),
        Route("gate bridge", [(-36 * s, 18, 5), (-38 * s, -4, 12)], 3, "bridge"),
        Route("high bridge", [(-31 * s, -17, 12), (-14 * s, -27, 9)], 3, "bridge"),
        Route("orchard bridge", [(36 * s, 11, -4), (39 * s, -16, 4)], 3, "bridge"),
        Route("low bridge", [(32 * s, -27, 4), (14 * s, -31, 9)], 3, "bridge"),
    ], rocks=[(("round", -8 * s, -52, 13, 8), 30), (("round", 12 * s, -51, 11, 8), 22), (("round", -54 * s, -14, 8, 9), 24), (("round", 54 * s, -28, 7, 9), 14), (("round", -45 * s, 41, 9, 7), 14), (("round", 50 * s, 32, 8, 7), 8)],
        spots={"portal": [(-43 * s, -16, "south"), (-34 * s, -16, "south")], "npc": [(-6, 36, "north")], "board": [(7, 38, "west")], "stall": [(-9, 22, "south"), (9, 22, "south"), (-34 * s, 31, "north")], "bench": [(-10, 32, "east"), (10, 32, "west"), (40 * s, -20, "north")],
               "crate": [(-5, 17, "south")], "gate": []},
        margin=5, blend=4)


def plaza(rng, s):
    return Plan("plaza", [
        Zone("arrival", "arrival", 0, 37, 6, 6, 3, "north", "round"),
        Zone("plaza", "plaza", 0, 0, 15, 15, 0, "south", "round"),
        Zone("landmark", "landmark", 0, -37, 14, 14, 5, "south", "round"),
        Zone("shop", "shop", -30 * s, 1, 6.5, 8, 0, "east" if s > 0 else "west"),
        Zone("inn", "inn", 31 * s, -3, 6.5, 8, 3, "west" if s > 0 else "east"),
        Zone("cottage", "house", -26 * s, -23, 8, 6.5, 4, "south"),
        Zone("gates", "portals", 25 * s, 22, 9, 8, 0, "south", "round"),
        Zone("pond garden", "garden", -26 * s, 25, 9, 8, 0, "south", "round"),
    ], [
        Route("avenue", [(0, 38, 3), (0, 32, 3), (0, 25, 1), (0, 14, 0)], 7),
        Route("stairs", [(0, -13, 0), (0, -15.5, 0), (0, -22, 5), (0, -26, 5)], 6),
        Route("west road", [(-12 * s, 0, 0), (-18 * s, 1, 0), (-24 * s, 1, 0)], 5),
        Route("east road", [(12 * s, -2, 0), (19 * s, -2, 3), (25 * s, -3, 3)], 5),
        Route("cottage path", [(-19 * s, 2, 0), (-20 * s, -8, 2), (-25 * s, -15, 4), (-26 * s, -18, 4)], 4),
        Route("gate path", [(10 * s, 9, 0), (18 * s, 18, 0)], 5),
        Route("garden path", [(-10 * s, 9, 0), (-18 * s, 19, 0)], 4),
    ], rocks=[(("round", 27 * s, -28, 13, 12), 24), (("round", -14 * s, -59, 14, 9), 24), (("round", 12 * s, -58, 14, 10), 32), (("round", -45 * s, -10, 8, 12), 15), (("round", 46 * s, 12, 8, 10), 13)],
        spots={"portal": [(21 * s, 19, "south"), (29 * s, 19, "south")], "npc": [(5, 9, "south")], "board": [(-6, 36, "east")], "stall": [(-10, -7, "east"), (10, -8, "west"), (-11, 6, "east")], "bench": [(-9, 1, "east"), (9, 3, "west"), (-26 * s, 28, "north")], "crate": [(-7, 11, "north")], "gate": [(0, 30, 7)]},
        margin=11, blend=6)


def yard(rng, s):
    """The small map of a wish such as "map nhỏ": everything a spawn needs on less than half of the ground."""
    left, right = ("east", "west") if s > 0 else ("west", "east")
    return Plan("yard", [
        Zone("arrival", "arrival", 0, 32, 6, 6, 3, "north", "round"),
        Zone("yard", "plaza", 0, 4, 11, 10, 0, "south", "round"),
        Zone("landmark", "landmark", 0, -25, 13, 13, 4, "south", "round"),
        Zone("shop", "shop", -20 * s, 3, 6.5, 8, 0, left),
        Zone("inn", "inn", 20 * s, 1, 6.5, 8, 0, right),
        Zone("gates", "portals", 17 * s, 23, 9, 6, 0, "south"),
    ], [
        Route("steps", [(0, 32, 3), (0, 27, 3), (0, 20, 0), (0, 13, 0)], 6),
        Route("stairs", [(0, -4, 0), (0, -6, 0), (0, -11.5, 4), (0, -16, 4)], 6),
        Route("shop path", [(-9 * s, 3, 0), (-15 * s, 3, 0)], 4),
        Route("inn path", [(9 * s, 1, 0), (15 * s, 1, 0)], 4),
        Route("gate path", [(5 * s, 10, 0), (10 * s, 19, 0)], 4),
    ], rocks=[(("round", 22 * s, -22, 9, 10), 28), (("round", -20 * s, -27, 8, 9), 13), (("round", -21 * s, 23, 10, 9), 9)],
        spots={"portal": [(13 * s, 21, "south"), (21 * s, 21, "south")], "npc": [(5, 9, "south")], "board": [(-5 * s, 32, left)], "stall": [(-7, -3, "east"), (7, -4, "west")], "bench": [(-8, 3, "east"), (8, 5, "west")], "crate": [(-5, 10, "north")], "gate": []},
        margin=7, blend=4, keel=14)


def cove(rng, s):
    """The small map with water: a pier across a little bay with a boat in it, shop and inn on the quay, the landmark on the headland beside them."""
    left, right = ("east", "west") if s > 0 else ("west", "east")
    return Plan("cove", [
        Zone("arrival", "arrival", 0, 37, 5, 5, 0, "north"),
        Zone("quay", "plaza", -3 * s, -1, 24, 6, 0),
        Zone("landmark", "landmark", 17 * s, -27, 12, 12, 7, "south", "round"),
        Zone("shop", "shop", -22 * s, -14, 8, 6.5, 0, "south"),
        Zone("inn", "inn", -4 * s, -14, 8, 6.5, 0, "south"),
        Zone("gates", "portals", 30 * s, 19, 6, 9, 1, right),
    ], [
        Route("pier", [(0, 33, 0), (0, 3, 0)], 5, "bridge"),
        Route("stairs", [(12 * s, -5, 0), (12.5 * s, -7.5, 0), (15 * s, -16, 7), (15.5 * s, -19, 7)], 5),
        Route("gate path", [(18 * s, 2, 0), (26 * s, 4, 0), (29 * s, 12, 1)], 4),
    ], rocks=[(("round", 33 * s, -30, 8, 11), 14), (("round", 14 * s, -43, 15, 6), 13), (("round", -14 * s, -31, 17, 8), 17), (("round", -36 * s, -8, 7, 11), 13)],
        water=[(("round", -4 * s, 18, 25, 16), -2, 6)],
        spots={"portal": [(28 * s, 15, right), (28 * s, 23, right)], "npc": [(5, 1, "south")], "board": [(-4, 39, "east")], "stall": [(-13 * s, -4, "south"), (20 * s, -2, "south")], "bench": [(-8 * s, 3, "south"), (12 * s, 3, "south")], "crate": [(-24 * s, 1, "south")], "gate": [],
               "ship": [(-14 * s, 15, "south")], "boat": [(10 * s, 13, "west"), (9 * s, 24, "south")]},
        margin=7, blend=3, keel=15)


LAYOUTS = {                     # function, one line that helps to choose
    "plaza": (plaza, "round square in the middle, buildings on three sides, landmark behind it: easy to find one's way"),
    "street": (street, "a bent lane of houses that ends at the landmark, with an alley down to the gates and one up to a court"),
    "terraces": (terraces, "a hillside in steps: stairs left, right, left, houses against the walls, the landmark on top"),
    "stairway": (stairway, "one grand staircase, 11 wide, climbs straight over two terraces to the landmark"),
    "village": (hamlet, "a gate, a road between two fields, a green with houses round it, a yard under an old tree"),
    "ring": (ring, "a lake with the landmark on its island; the shore path links everything, crags close the crater"),
    "harbour": (harbour, "arrival on the pier; quays, houses and landmark rise round the bay like seats of a theatre"),
    "canyon": (canyon, "a river between two walls of rock, ledges with houses, a rope bridge overhead, the landmark at the end"),
    "courtyard": (courtyard, "a walled compound: court, stairs, inner court, stairs, landmark; strict and symmetrical"),
    "islets": (islets, "one hub and six islands at different heights, joined by bridges"),
    "yard": (yard, "the small one: a round yard with shop, inn and gates, the landmark right behind it; less than half of the usual ground"),
    "cove": (cove, "the small one with water: a pier over a little bay, shop and inn on the quay below the landmark"),
}
SMALL = ("yard", "cove")


def make(layout: str, seed: int = 0, mountain: bool = False, closed: bool = False, village: bool = False, market: bool = False) -> Plan:
    """A plan for one of LAYOUTS. An odd seed mirrors it; the seed also changes crags and noise. mountain adds a ridge in the
    north, closed makes round ground for a dome, village and market add houses and stalls."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; use {', '.join(LAYOUTS)}")
    rng = np.random.default_rng(seed)
    plan = LAYOUTS[layout][0](rng, 1 if seed % 2 == 0 else -1)
    if seed % 2:                                                               # north is up in the picture: a mirrored west is east
        swap = lambda name: re.sub(r"\b(west|east)\b", lambda w: {"west": "east", "east": "west"}[w[0]], name)      # noqa: E731
        for q in (*plan.zones, *plan.routes):
            q.name = swap(q.name)
    plan.seed = 7 + seed % 89
    plan.rocks = [(f, round(h * rng.uniform(.85, 1.2))) for f, h in plan.rocks]
    if mountain:
        far = min(q.z - q.rz for q in plan.zones)
        plan.rocks += [(("lane", [(-24, far - 3), (0, far - 9), (22, far - 4)], 9), 40)] if layout in SMALL else [(("lane", [(-44, far - 6), (-16, far - 15), (14, far - 17), (42, far - 7)], 15), 54)]
    if village and layout == "plaza":
        s = 1 if seed % 2 == 0 else -1
        plan.zones.append(Zone("farmhouse", "house", 28 * s, -25, 8, 6.5, 5, "south"))
        plan.routes.append(Route("farm path", [(20 * s, -3, 3), (21 * s, -8, 3), (27 * s, -15, 5), (28 * s, -20, 5)], 4))
        plan.rocks[0] = (("round", 45 * s, -30, 9, 12), plan.rocks[0][1])
    elif village and layout != "village":
        add_houses(plan)
    if market:
        plan.spots["stall"] = plan.spots["stall"] + free_places(plan, 5)
    if closed:                                                                 # room below a dome is short: low rocks, none at the glass
        plan.border, plan.rocks = "dome", [(f, round(h * .45)) for f, h in plan.rocks if f[0] != "lane"]
    return plan


def add_houses(plan: Plan, count=2) -> int:
    """More houses beside level ways and open places, each only where every rule still holds. Returns how many found room."""
    a, b = plan.zone("arrival"), plan.zone("landmark")
    found = []
    for r in plan.routes:
        if r.kind != "road":
            continue
        for p, q in zip(r.points, r.points[1:]):
            run = math.hypot(q[0] - p[0], q[1] - p[1])
            if p[2] == q[2] and run:
                nx, nz = -(q[1] - p[1]) / run, (q[0] - p[0]) / run
                found += [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, nx * k, nz * k, r.width / 2, p[2]) for t in np.linspace(0, 1, max(2, round(run / 3))) for k in (1, -1)]
    for z in plan.of("plaza", "market", "garden", "view", "portals"):
        for k in range(24):
            u, v = math.cos(k * math.pi / 12), math.sin(k * math.pi / 12)
            grown = 1 if z.shape == "round" else 1 / max(abs(u), abs(v))
            found.append((z.x + u * grown * z.rx, z.z + v * grown * z.rz, u, v, 0, z.level))
    done, wall = 0, [(p, q) for p, q, _ in plan.walls]
    inside = [max(abs(v[i]) for pair in wall for v in pair) if wall else 1e9 for i in (0, 1)]
    names = [n for n in ("smith", "farmhouse", "carpenter", "baker") if n not in {q.name for q in plan.zones}]
    middle = (a.z + b.z) / 2
    for x, z, u, v, off, level in sorted(found, key=lambda f: math.hypot(f[0], f[1] - middle)):      # near the others first
        flat, start = abs(u) > abs(v), (round(x - u * 2), round(z - v * 2), level)
        rx, rz = (6.5, 8) if flat else (8, 6.5)
        x, z = round(x + (math.copysign(off + rx + .5, u) if flat else 0)), round(z + (0 if flat else math.copysign(off + rz + .5, v)))
        look = ("west" if u > 0 else "east") if flat else ("north" if v > 0 else "south")
        gz, gx = np.mgrid[z - rz:z + rz + 1, x - rx:x + rx + 1]
        if abs(x) + rx > inside[0] - 4 or abs(z) + rz > inside[1] - 4 or z - rz < b.z or along([(a.x, a.z), (b.x, b.z)], gx, gz)[0].min() < 9:
            continue
        if any(away(q.form, gx, gz).min() < (1 if q.role in (*BUILDINGS, *EMPTY, "landmark", "arrival") else 0) for q in plan.zones) or any(away(r.form, gx, gz).min() < .4 for r in plan.routes):
            continue
        if any(away(form, gx, gz).min() < 3 for form, *_ in plan.water) or any(form[0] != "lane" and away((*form[:3], form[3] * .5, form[4] * .5), gx, gz).min() < 0 for form, _ in plan.rocks) or any(np.hypot(gx - s[0], gz - s[1]).min() < {"portal": 9, "stall": 6}.get(k, 4.5) for k, group in plan.spots.items() for s in group):
            continue
        dx, dz = {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}[look]
        door = (round(x + dx * (rx - .5)), round(z + dz * (rz - .5)), level)       # a path of its own, so that nothing grows between the way and the door
        plan.zones.append(Zone(names[done], "house", x, z, rx, rz, int(level), look))
        plan.routes.append(Route(f"path to the {names[done]}", [start, door], 3))
        if start[:2] == door[:2] or check(plan):
            plan.zones.pop(), plan.routes.pop()
            continue
        done += 1
        if done == min(count, len(names)):
            break
    return done


def add_place(plan: Plan, name: str, role: str, rx: float, rz: float, shape="box", near=("plaza", "market", "portals", "garden", "arrival")):
    """One more zone beside the plan, joined by a short level road to a zone with one of the roles `near`. It goes where every
    rule still holds, turned if that helps (rx and rz swap); returns the Zone, or None when nothing fits."""
    a, b = plan.zone("arrival"), plan.zone("landmark")
    middle, choices = (a.z + b.z) / 2, []
    for q in plan.of(*near):
        for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for wide, deep in {(rx, rz), (rz, rx)}:
                for gap in (3, 7, 12, 18, 25):
                    for slide in (0, -8, 8, -16, 16, -24, 24, -32, 32):
                        x = q.x + u * (q.rx + gap + wide) + (slide if v else 0)
                        z = q.z + v * (q.rz + gap + deep) + (slide if u else 0)
                        lane = [(round(q.x + u * (q.rx - 2)), round(q.z + v * (q.rz - 2)), q.level), (round(x - u * (wide - 1)) if u else round(q.x), round(z - v * (deep - 1)) if v else round(q.z), q.level)]
                        if abs(slide) < (wide if v else deep) - 1:
                            choices.append((gap + abs(slide) * .4 + math.hypot(x, z - middle) * .35, round(x), round(z), wide, deep, q, lane))
    for _, x, z, wide, deep, q, lane in sorted(choices, key=lambda c: c[:5]):
        gz, gx = np.mgrid[z - deep:z + deep + 1, x - wide:x + wide + 1]
        way = ("lane", [p[:2] for p in lane], 2)
        (x1, z1), (x2, z2) = way[1]
        t, w = np.meshgrid(np.linspace(0, 1, 30), (-2, 0, 2))
        lx, lz = (x1 + (x2 - x1) * t + (w if x1 == x2 else 0)).ravel(), (z1 + (z2 - z1) * t + (w if z1 == z2 else 0)).ravel()
        if along([(a.x, a.z), (b.x, b.z)], gx, gz)[0].min() < 8 or z - deep < b.z - 4:
            continue
        if any(away(o.form, gx, gz).min() < 1.5 for o in plan.zones) or any(away(o.form, lx, lz).min() < .5 for o in plan.zones if o is not q):
            continue
        if any(away(r.form, gx, gz).min() < 1.5 for r in plan.routes) or any(away((form[0], *form[1:]), gx, gz).min() < 3 or away(form, lx, lz).min() < 3 for form, *_ in plan.water):
            continue
        if any(away(("lane", [p, w], 5), gx, gz).min() < 0 or away(("lane", [p, w], 4), lx, lz).min() < 0 for p, w, _ in plan.walls) or any(np.hypot(lx - s[0], lz - s[1]).min() < 3 for group in plan.spots.values() for s in group):
            continue
        rocks = plan.rocks
        plan.zones.append(Zone(name, role, x, z, wide, deep, q.level, "south", shape))
        plan.routes.append(Route(f"way to the {name}", lane, 4))
        plan.rocks = [(form, high) for form, high in rocks if form[0] == "lane" or away((*form[:3], form[3] * .6, form[4] * .6), gx, gz).min() > 0]      # no crag on top of it
        if not check(plan):
            return plan.zones[-1]
        plan.zones.pop(), plan.routes.pop()
        plan.rocks = rocks
    return None


def greeter(plan: Plan) -> tuple | None:
    """Where somebody can stand beside the arrival: in the first view, some steps ahead, on neither way nor thing. (x, z, look), None when there is no room.
    Whoever plays on a phone has no key and no command for the menu: he has to have somebody to touch."""
    a = plan.zone("arrival")
    ahead = math.radians(plan.yaw)
    fx, fz = -math.sin(ahead), math.cos(ahead)
    others = [v for k, group in plan.spots.items() for i, v in enumerate(group) if not (k == "npc" and i == 0)]
    look = min(d.DIRS, key=lambda k: math.hypot(d.DIRS[k][0] + fx, d.DIRS[k][1] + fz))      # he looks at whoever arrives
    found = []
    for f in (4, 5, 6, 3, 7, 2):
        for u in (3, -3, 4, -4, 5, -5):
            x, z = round(a.x + fx * f - fz * u), round(a.z + fz * f + fx * u)
            here, spot = (np.float64(x), np.float64(z)), (np.array([float(x)]), np.array([float(z)]))
            if any(wide / 2 - 1.5 < abs(x - gx) < wide / 2 + 3.5 and abs(z - gz) < 3.5 for gx, gz, wide in plan.spots.get("gate", [])):
                continue                                                       # in a post of the gate
            kerb = any(r.kind == "road" and away(r.form, *here) <= 1 and along(r.points, *spot)[1][0] == a.level for r in plan.routes)      # the paved block beside a level road
            if (away(a.form, *here) <= -.3 or kerb) and all(away(r.form, *here) > (1.2 if r.kind == "bridge" else .4) for r in plan.routes) and all(math.hypot(x - v[0], z - v[1]) >= 4 for v in others):
                found.append((x, z, look, abs(u) / f))
    seen = [v for v in found if v[3] <= 1.01]                                  # nearer to the middle than 45 degrees: he is in the picture
    return min(seen or found, key=lambda v: v[3] > 1.01 and v[3])[:3] if found else None


def free_places(plan: Plan, count: int, gap=8) -> list:
    """More places for stalls: on the rim of open places, looking inwards, away from ways, doors and other things."""
    taken = [(v[0], v[1]) for k, group in plan.spots.items() for v in group]
    a, b, out = plan.zone("arrival"), plan.zone("landmark"), []
    for q in plan.of("plaza", "market"):
        for k in range(24):
            t = k * 2.39996
            u, v = math.cos(t), math.sin(t)
            grow = 1 if q.shape == "round" else 1 / max(abs(u), abs(v))
            x, z = round(q.x + u * grow * (q.rx - 4)), round(q.z + v * grow * (q.rz - 4))
            here = (np.array([float(x)]), np.array([float(z)]))
            if min([99, *(math.hypot(x - p[0], z - p[1]) for p in taken)]) < gap or along([(a.x, a.z), (b.x, b.z)], *here)[0][0] < 5:
                continue
            if any(away(r.form, *here)[0] < 3.5 for r in plan.routes) or any(away(o.form, *here)[0] < 4 for o in plan.zones if o is not q):
                continue
            if any(away(form, *here)[0] < 4 for form, *_ in plan.water):
                continue
            out.append((x, z, ("west" if u > 0 else "east") if abs(u) > abs(v) else ("north" if v > 0 else "south")))
            taken.append((x, z))
    return out[:count]


# ================================================================== the picture
def draw(plan: Plan, size=1100, title="", words=None):
    """The plan as a PIL picture: heights, zones by role, routes, sight line, a section through it and what check() says."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda n: ImageFont.load_default(n)
    w, deep = plan.reach()
    m = Map(2 * w, 4, 2 * deep, seed=plan.seed)
    site = shape(m, plan)
    side = 330
    k = min((size - side) / (2 * w), 820 / (2 * deep))
    W, H = round(2 * w * k), round(2 * deep * k)
    # ground: green when low, paler when high, with contour lines every four blocks
    up = site.top - plan.G
    t = np.clip((up + 6) / 46, 0, 1)[..., None]
    rgb = np.array([150, 178, 132]) * (1 - t) + np.array([238, 232, 220]) * t
    line = np.floor(up / 4) != np.floor(np.roll(up, 1, 0) / 4)
    line |= np.floor(up / 4) != np.floor(np.roll(up, 1, 1) / 4)
    rgb = np.where(line[..., None], rgb * .86, rgb)
    rgb = np.where(site.water[..., None], np.array([98, 160, 210]), rgb)
    rgb = np.where((site.edge <= 0)[..., None], np.array([246, 247, 249]), rgb)
    base = Image.fromarray(rgb.astype(np.uint8)).resize((W, H), Image.LANCZOS)
    paper = Image.new("RGB", (W + side, H + 210), "#F6F7F9")
    paper.paste(base, (0, 0))
    g = ImageDraw.Draw(paper, "RGBA")
    X, Z = lambda x: (x + w) * k, lambda z: (z + deep) * k
    a, b = plan.zone("arrival"), plan.zone("landmark")
    # sight cone
    f, far = math.radians(plan.yaw), math.hypot(a.x - b.x, a.z - b.z)
    cone = [(X(a.x), Z(a.z))] + [(X(a.x - math.sin(f + q) * far), Z(a.z + math.cos(f + q) * far)) for q in np.radians(np.linspace(-32, 32, 9))]
    g.polygon(cone, fill=(232, 72, 63, 34))
    for r in plan.routes:
        pts = [(X(p[0]), Z(p[1])) for p in r.points]
        g.line(pts, fill="#6B5B4B" if r.kind == "road" else "#8A4B2A", width=max(2, round(r.width * k)), joint="curve")
        g.line(pts, fill="#E8DCC4" if r.kind == "road" else "#D9A066", width=max(1, round((r.width - 1) * k)), joint="curve")
        for p, q in zip(r.points, r.points[1:]):                          # steps where it climbs
            run, rise = math.hypot(q[0] - p[0], q[1] - p[1]), abs(q[2] - p[2])
            if r.kind == "road" and rise > 2:
                ux, uz = (q[0] - p[0]) / run, (q[1] - p[1]) / run
                for n in range(int(rise) + 1):
                    x, z = p[0] + ux * run * n / rise, p[1] + uz * run * n / rise
                    g.line([(X(x - uz * r.width / 2), Z(z + ux * r.width / 2)), (X(x + uz * r.width / 2), Z(z - ux * r.width / 2))], fill="#6B5B4B", width=1)
    for q in sorted(plan.zones, key=lambda q: q.role in BUILDINGS):
        box = (X(q.x - q.rx), Z(q.z - q.rz), X(q.x + q.rx), Z(q.z + q.rz))
        (g.ellipse if q.shape == "round" else g.rectangle)(box, fill=ROLES.get(q.role, ("#999999",))[0] + ("B0" if q.role == "plaza" else "E6"), outline="#2B2B33", width=2)
        if q.role in BUILDINGS:                                           # the door side
            dx, dz = {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}[q.look]
            cx, cz = q.x + dx * q.rx, q.z + dz * q.rz
            g.line([(X(cx - dz * 3), Z(cz - dx * 3)), (X(cx + dz * 3), Z(cz + dx * 3))], fill="#FFFFFF", width=4)
    for name, places in plan.spots.items():
        for p in places if name not in ("gate", "fall") else ():
            g.ellipse((X(p[0]) - 4, Z(p[1]) - 4, X(p[0]) + 4, Z(p[1]) + 4), fill="#FFFFFF", outline="#2B2B33")
    for p, q, _ in plan.walls:
        g.line([(X(p[0]), Z(p[1])), (X(q[0]), Z(q[1]))], fill="#2B2B33", width=max(3, round(2.4 * k)))
    g.line([(X(a.x), Z(a.z)), (X(b.x), Z(b.z))], fill="#E8483F", width=2)

    taken = []

    def label(x, z, text, big=15):
        box = g.textbbox((0, 0), text, font=font(big))
        tw, th = box[2] + 8, box[3] + 6
        x, z = min(max(2, x - tw / 2), W - tw - 2), min(max(2, z - th / 2), H - th - 2)
        for shift in (0, th, -th, 2 * th, -2 * th):                       # labels never cover each other
            if not any(x < t[2] and x + tw > t[0] and z + shift < t[3] and z + shift + th > t[1] for t in taken):
                z += shift
                break
        taken.append((x, z, x + tw, z + th))
        g.rounded_rectangle((x, z, x + tw, z + th), 4, fill=(255, 255, 255, 225))
        g.text((x + 4, z + 2), text, fill="#1F2430", font=font(big))
    for q in sorted(plan.zones, key=lambda q: q.role not in ("arrival", "landmark")):
        label(X(q.x), Z(q.z), f"{q.name} {q.level:+g}" if q.level else q.name)
    # legend and rules
    x, y = W + 18, 14
    g.text((x, y), title or plan.layout, fill="#1F2430", font=font(26))
    y += 36
    for row in wrap(words or LAYOUTS.get(plan.layout, (0, ""))[1], 38):
        g.text((x, y), row, fill="#4A5163", font=font(15))
        y += 19
    y += 10
    for role in ROLES:
        if plan.of(role):
            g.rectangle((x, y + 2, x + 16, y + 16), fill=ROLES[role][0], outline="#2B2B33")
            g.text((x + 24, y), f"{role}: {ROLES[role][1]}", fill="#1F2430", font=font(14))
            y += 21
    y += 8
    levels = sorted({q.level for q in plan.zones})
    facts = [f"{2 * w} x {2 * deep} blocks, levels {', '.join(f'{v:+g}' for v in levels)}", f"arrival to landmark: {far:.0f} blocks", f"landmark in view: {sight(plan)[0]:.0%}", "white bar = door, white dot = small thing", "thin lines = 4 blocks of height"]
    for row in facts:
        g.text((x, y), row, fill="#4A5163", font=font(14))
        y += 19
    y += 8
    found = check(plan)
    g.text((x, y), "Rules: all fine" if not found else f"Rules: {len(found)} to fix", fill="#2E8B57" if not found else "#C0392B", font=font(17))
    y += 24
    for row in [r for f in found[:6] for r in wrap("- " + f, 42)]:
        g.text((x, y), row, fill="#C0392B", font=font(13))
        y += 16
    # section along the sight line
    g.line([(0, H), (W + side, H)], fill="#C9CEDA", width=1)
    g.text((12, H + 8), "Section from the arrival (left) to the landmark, twice as high as real", fill="#4A5163", font=font(14))
    run = np.arange(-10, far + 34)
    ux, uz = (b.x - a.x) / far, (b.z - a.z) / far
    ix, iz = np.clip(np.round(a.x + ux * run + w).astype(int), 0, 2 * w - 1), np.clip(np.round(a.z + uz * run + deep).astype(int), 0, 2 * deep - 1)
    prof = np.where(site.edge[iz, ix] > 0, up[iz, ix], -14)
    sx = (W + side - 40) / len(run)
    sy = min(3.2, 150 / max(20, prof.max() + 14, b.level + 34 + 10))
    floor = H + 196
    pt = lambda n, h: (20 + n * sx, floor - (h + 10) * sy)
    g.polygon([pt(0, -10), *[pt(n, max(-10, h)) for n, h in enumerate(prof)], pt(len(run) - 1, -10)], fill="#A9B79A", outline="#6B7A5E")
    for n in np.nonzero(site.water[iz, ix])[0]:
        g.line([pt(n, prof[n]), pt(n, site.surface[iz[n], ix[n]] - plan.G)], fill="#62A0D2", width=max(1, math.ceil(sx)))
    n0, high = 10 + far, b.high or TALL["landmark"]
    g.polygon([pt(n0 - b.rz * .5, b.level), pt(n0 - b.rz * .3, b.level + high * .7), pt(n0, b.level + high), pt(n0 + b.rz * .3, b.level + high * .7), pt(n0 + b.rz * .5, b.level)], fill=ROLES["landmark"][0])
    eye = pt(10, a.level + 1.6)
    g.line([eye, pt(n0, b.level + high)], fill="#E8483F", width=2)
    g.line([eye, pt(n0 - b.rz, b.level + 1)], fill="#E8483F", width=1)
    g.ellipse((eye[0] - 5, eye[1] - 5, eye[0] + 5, eye[1] + 5), fill="#E8483F")
    return paper


def wrap(text, width):
    rows, row = [], ""
    for word in text.split():
        if len(row) + len(word) + 1 > width:
            rows.append(row)
            row = ""
        row = f"{row} {word}".strip()
    return rows + [row]


def of_file(path) -> Plan:
    """The PLAN of a spawn.py. The file is code of this project and runs as such."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("map_with_a_plan", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not isinstance(getattr(module, "PLAN", None), Plan):                    # see the end of this file for the command line
        raise ValueError(f"{path} has no PLAN (it was made before plans existed, or it was taken out)")
    return module.PLAN


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("list", "draw", "check"))
    parser.add_argument("what", nargs="?", help="a layout, or a spawn.py")
    parser.add_argument("out", nargs="?", default="plan.png")
    parser.add_argument("--seed", type=int, default=0, help="odd numbers give the mirrored version")
    a = parser.parse_args(argv)
    if a.do == "list":
        for name, (_, text) in LAYOUTS.items():
            print(f"{name:10} {text}")
        return 0
    if not a.what:
        parser.error("say which layout or which spawn.py")
    try:
        plan = of_file(a.what) if a.what.endswith(".py") else make(a.what, a.seed)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    found = check(plan)
    for text in found:
        print("- " + text)
    if a.do == "draw":
        draw(plan).save(a.out)
        print(a.out)
    elif not found:
        print("The plan keeps all rules.")
    return bool(found and a.do == "check")


if __name__ == "__main__":
    sys.modules["map_plan"] = sys.modules[__name__]                           # a spawn.py imports map_plan: one module, one class Plan
    raise SystemExit(main())

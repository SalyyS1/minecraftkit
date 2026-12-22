"""Whole scenes for a map: fighting ground, rice field, railway with a train, street food, volcano, old tree with air roots.

    import map_scenes as scenes
    scenes.fill(m, PLAN, site, LAND)                draws every zone of the plan with the role arena or field
    scenes.railway(m, [(-30, 8), (30, 8)], y=61)    track; scenes.train(m, -10, 61, 8, "east") stands on it
    python map_scenes.py out.schem                  one of each on a lawn, to look at

y is always the first free block above the ground, like everywhere in map_details. LAND is the material table of a spawn.py.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_details as d  # noqa: E402
from map_builder import Map, fbm, mix, rand, sign_text, value_noise  # noqa: E402

CROPS = {"wheat": "wheat[age={}]", "carrots": "carrots[age={}]", "potatoes": "potatoes[age={}]", "beetroots": "beetroots[age={}]"}
AGES = {"wheat": 7, "carrots": 7, "potatoes": 7, "beetroots": 3}
STREET_FOOD = ("rabbit_stew", "bread", "cooked_chicken", "beetroot_soup", "cooked_cod", "suspicious_stew", "cooked_porkchop", "baked_potato")


def fill(m: Map, plan, site, land: dict) -> None:
    """Every zone with the role arena or field becomes one. The other steps of the kit keep off these zones."""
    for i, q in enumerate(plan.of("arena")):
        ways = [min((r.points[0], r.points[-1]), key=lambda p: math.hypot(p[0] - q.x, p[1] - q.z)) for r in plan.routes]
        ways = [(p[0], p[1]) for p in ways if math.hypot((p[0] - q.x) / (q.rx + 5), (p[1] - q.z) / (q.rz + 5)) < 1]
        arena(m, q.x, plan.G + q.level + 1, q.z, min(q.rx, q.rz), wall=land["floor"][0], edge=land["trim"], color=land["wool"][0], gates=ways or [(q.x, q.z + q.rz)], name=q.name)
    for i, q in enumerate(plan.of("field")):
        field(m, q.x, plan.G + q.level + 1, q.z, q.rx, q.rz, crop=land.get("crop", "wheat"), wet=land.get("crop") == "rice", round_=q.shape == "round", seed=i)


def arena(m: Map, x, y, z, r, wall="stone_bricks", edge="stone_brick", color="red", gates=(), name="arena") -> None:
    """Fighting ground inside a circle: sand without anything on it, a low wall with light in it, banner poles, and an opening
    in the direction of every gate (x, z). With r of 16 and more, rows of seats stand inside the wall. Mark: <name>, in the middle."""
    rows = 3 if r >= 16 else 0
    floor = r - 1.5 - rows
    dx, dz = m.gx - x, m.gz - z
    out, turn = np.hypot(dx, dz), np.arctan2(dz, dx)
    ways = [math.atan2(b - z, a - x) for a, b in gates]
    gap = np.zeros(out.shape, bool)
    for a in ways:
        gap |= (np.abs(-math.sin(a) * dx + math.cos(a) * dz) <= 2.5) & (math.cos(a) * dx + math.sin(a) * dz > 0)

    def put(hit, h, block):
        iz, ix = np.nonzero(hit)
        m.paint(np.full(len(ix), y + h), iz + m.z0, ix + m.x0, block)
    for h in range(9):
        put(out <= r + .3, h, "air")
    sand = mix(("sand", 5), ("smooth_sandstone", 2), ("gravel", .8), size=2.6)
    put(out <= r + .3, -2, "sandstone")
    put(out <= r + .3, -1, sand)
    put(np.abs(out - floor * .62) < .55, -1, wall)                              # rings tell fighters where the middle is
    put(out < 2.6, -1, wall), put(out < 1.3, -1, f"{color}_terracotta")
    put(gap & (out > floor), -1, wall)
    stand = (out > floor) & (out <= r + .3) & ~gap
    first = stand & (out <= floor + 1.3)
    for h in range(2):
        put(first, h, wall)
    put(first, 2, d.fam(edge, "slab"))
    lit = first & (np.round(turn * (floor + .7)).astype(int) % 5 == 0)
    put(lit, 1, "shroomlight")
    for k in range(1, rows + 1):                                                # seats rise to the outside
        row = stand & (out > floor + k + .3) & (out <= floor + k + 1.3 if k < rows else out <= r + .3)
        for h in range(k):
            put(row, h, wall)
        for look, (ux, uz) in (("east", (1, 0)), ("west", (-1, 0)), ("south", (0, 1)), ("north", (0, -1))):
            put(row & (ux * dx + uz * dz >= np.maximum(np.abs(dx), np.abs(dz)) - .01), k, f"{edge}_stairs[facing={look}]")
    count = max(8, round(r * .6) // 2 * 2)
    for k in range(count):                                                      # poles on the rim: light and colour, seen from afar
        a = 2 * math.pi * (k + .5) / count
        px, pz = round(x + math.cos(a) * (r - .4)), round(z + math.sin(a) * (r - .4))
        if any(abs(math.remainder(a - w, 2 * math.pi)) * r < 4 for w in ways):
            continue
        for h in range(7):
            m.set(px, y + h, pz, wall if h < 3 + (rows > 0) else "spruce_fence")
        m.set(px, y + 7, pz, "lantern")
        ix, iz = (-1 if math.cos(a) > 0 else 1, 0) if abs(math.cos(a)) > abs(math.sin(a)) else (0, -1 if math.sin(a) > 0 else 1)
        m.box(px + ix, y + 4, pz + iz, px + ix, y + 6, pz + iz, f"{color}_wool" if k % 2 else "white_wool")
    for a in ways:                                                              # two posts and a beam over every opening
        side = (-math.sin(a), math.cos(a))
        posts = [(round(x + math.cos(a) * (r - .5) + side[0] * k), round(z + math.sin(a) * (r - .5) + side[1] * k)) for k in (-3.4, 3.4)]
        for px, pz in posts:
            m.box(px, y - 1, pz, px, y + 5, pz, wall)
            m.set(px, y + 6, pz, "lantern")
    m.marks[name] = (round(x), y, round(z))


def field(m: Map, x, y, z, rx, rz, crop="wheat", wet=False, plot=(8, 6), round_=False, seed=0) -> None:
    """Plots between low banks. crop: rice, wheat, carrots, potatoes or beetroots; wet=True (always for rice) floods them:
    young rice stands in water, ripe rice between ditches. The water lies one block below the banks and cannot run out."""
    wet = wet or crop == "rice"
    dx, dz = np.round(m.gx - x), np.round(m.gz - z)
    inside = (np.hypot(dx / rx, dz / rz) <= 1) if round_ else (np.abs(dx) <= rx) & (np.abs(dz) <= rz)
    core = inside.copy()
    for axis in (0, 1):
        for step in (1, -1):
            core &= np.roll(inside, step, axis)
    bend = np.round(value_noise(dz / 7, dx * 0 + seed, seed=5) * 1.5).astype(int) if wet else np.zeros(dx.shape, int)    # banks of old fields are not straight
    column, row = np.floor((dx + rx + bend) / plot[0]).astype(int), np.floor((dz + rz) / plot[1]).astype(int)
    bank = np.zeros(dx.shape, bool)
    for axis in (0, 1):
        bank |= (np.roll(column, 1, axis) != column) | (np.roll(row, 1, axis) != row)
    for iz, ix in np.argwhere(inside).tolist():
        px, pz = ix + m.x0, iz + m.z0
        for h in range(0, 4):
            m.set(px, y + h, pz, "air")
        m.set(px, y - 3, pz, "dirt"), m.set(px, y - 2, pz, "dirt")
        luck = float(rand(px, pz, seed=seed + 3))
        if not core[iz, ix] or bank[iz, ix]:
            m.set(px, y - 1, pz, ("mud" if luck < .25 else "moss_block" if luck < .5 else "grass_block") if wet else "coarse_dirt" if luck < .4 else "dirt_path" if luck < .6 else "grass_block")
            if luck > .82:
                m.set(px, y, pz, "short_grass" if m.name(px, y - 1, pz) != "dirt_path" else "air")
            continue
        kind = (int(column[iz, ix]) * 5 + int(row[iz, ix]) * 3 + seed) % 5       # every plot is a week ahead of its neighbour
        across = int(dz[iz, ix]) % 2 if wet else int(dx[iz, ix] + rx) % 5
        if wet and kind < 4:
            m.set(px, y - 2, pz, "mud")
            young = kind > 0 and across == 0 and luck < .93
            m.set(px, y - 1, pz, "small_dripleaf[half=lower,waterlogged=true]" if young and kind != 2 else "water")
            if young and kind != 2:
                m.set(px, y, pz, "small_dripleaf[half=upper]")
            elif kind == 2 and across == 0:                                      # green rice on rows of earth
                m.set(px, y - 1, pz, "farmland[moisture=7]"), m.set(px, y, pz, f"wheat[age={3 + (luck > .5)}]")
            continue
        if not wet and across == 4:                                              # the ditch that keeps farmland dark
            m.set(px, y - 1, pz, "water")
            continue
        grown = "wheat" if crop == "rice" else crop
        m.set(px, y - 1, pz, "farmland[moisture=7]")
        m.set(px, y, pz, CROPS[grown].format(max(0, AGES[grown] - (luck > .8) - (0 if wet else kind % 3))))
    cx, cz = np.argwhere(core & bank)[seed * 7 % max(1, int((core & bank).sum()))][::-1] if (core & bank).any() else (0, 0)
    sx, sz = int(cx) + m.x0, int(cz) + m.z0                                      # a scarecrow on a bank
    m.set(sx, y - 1, sz, "coarse_dirt"), m.set(sx, y, sz, "spruce_fence"), m.set(sx, y + 1, sz, "hay_block[axis=x]"), m.set(sx, y + 2, sz, "carved_pumpkin[facing=south]")
    for side in (-1, 1):
        m.set(sx + side, y + 1, sz, "spruce_fence")


def railway(m: Map, points, y=None, end=True) -> None:
    """A track three wide on gravel, along points [(x, z), ...] in straight pieces parallel to x or z. Buffers close both ends."""
    for (x1, z1), (x2, z2) in zip(points, points[1:]):
        if round(x1) != round(x2) and round(z1) != round(z2):
            raise ValueError(f"the track from {(x1, z1)} to {(x2, z2)} is slanted: rails of blocks need pieces along x or along z")
        along_x = round(z1) == round(z2)
        a, b = sorted((round(x1), round(x2)) if along_x else (round(z1), round(z2)))
        mid, axis = round(z1 if along_x else x1), "z" if along_x else "x"
        for t in range(a, b + 1):
            put = (lambda u, h, block, t=t: m.set(t, base + h, mid + u, block)) if along_x else (lambda u, h, block, t=t: m.set(mid + u, base + h, t, block))      # noqa: B023
            base = m.ground(t, mid) if y is None and along_x else m.ground(mid, t) if y is None else y
            for u in range(-3, 4):
                for h in range(0, 7):
                    put(u, h, "air")
                put(u, -2, "stone")
                put(u, -1, ("gravel", "gravel", "cobblestone", "andesite")[int(rand(t, u, seed=4) * 4)])
            if t % 2 == 0:                                                       # sleepers lie flush in the gravel
                for u in (-2, -1, 0, 1, 2):
                    put(u, -1, f"stripped_dark_oak_log[axis={axis}]")
            for u in (-1, 1):
                put(u, 0, "polished_andesite_slab")
        if end:
            for t in (a, b):
                for u in (-1, 0, 1):
                    spot = (t, mid + u) if along_x else (mid + u, t)
                    m.set(spot[0], base, spot[1], "stripped_spruce_log[axis=y]" if u else "red_concrete"), m.set(spot[0], base + 1, spot[1], "stripped_spruce_log[axis=y]" if u else "ochre_froglight")


def train(m: Map, x, y, z, look="east", color="red", wagons=1, wood="spruce") -> None:
    """Steam engine with its tender and wagons, five wide, standing on a railway at height y. x, z is the middle of the engine;
    the wagons follow behind. An engine takes 13 blocks, every wagon 11."""
    s = d.Side(m, x, y, z, look)
    dark, metal = "polished_deepslate", "waxed_cut_copper"

    def wheels(o1, o2, big=False):
        for o in range(o1, o2 + 1):
            for u in (-2, 2):
                s(u, 0, o, "polished_blackstone" if (o - o1) % 3 != 2 else "air"), s(u, 1, o, "polished_blackstone_slab[type=bottom]" if big and (o - o1) % 3 != 2 else "air")
            for u in (-1, 0, 1):
                s(u, 1, o, dark)
            s(-1, 0, o, "air"), s(1, 0, o, "air")
            s(-1, 0, o, "polished_andesite_slab"), s(1, 0, o, "polished_andesite_slab")
    wheels(-6, 6, True)
    for o in range(-1, 6):                                                      # boiler: a lying barrel with bands
        body = metal if o in (0, 3) else "black_concrete"
        for u, h in ((-1, 2), (0, 2), (1, 2), (-1, 3), (0, 3), (1, 3), (-1, 4), (0, 4), (1, 4)):
            s(u, h, o, body)
        s(0, 5, o, "polished_deepslate_slab")
        for u in (-2, 2):
            s(u, 2, o, f"{color}_concrete"), s(u, 3, o, f"deepslate_tile_stairs[half=bottom,facing={'>' if u < 0 else '<'}]")
    for u in (-1, 0, 1):                                                        # front: smoke box, lamp, cow catcher
        for h in (2, 3, 4):
            s(u, h, 6, dark if (u, h) != (0, 3) else "ochre_froglight")
        s(u, 1, 7, f"{color}_nether_brick_stairs[facing=!]" if color == "red" else "brick_stairs[facing=!]"), s(u, 0, 7, "iron_bars")
    s(-2, 1, 7, "polished_blackstone_button[face=wall,facing=@]"), s(2, 1, 7, "polished_blackstone_button[face=wall,facing=@]")
    for h in (5, 6, 7):                                                         # chimney, dome, bell
        s(0, h, 4, "polished_blackstone_wall")
    s(0, 8, 4, "campfire[lit=true]"), s(0, 5, 2, metal), s(0, 6, 2, f"{metal}_slab"), s(0, 6, 0, "bell[attachment=floor,facing=@]"), s(0, 5, 0, dark)
    for o in range(-5, -1):                                                     # cab
        for u in (-2, -1, 0, 1, 2):
            s(u, 1, o, f"{color}_concrete"), s(u, 6, o, "dark_oak_planks" if abs(u) < 2 else "dark_oak_slab")
        for u in (-2, 2):
            for h in (2, 3, 4, 5):
                s(u, h, o, f"{color}_concrete" if h in (2, 5) or o in (-5, -2) else "glass_pane" if o == -3 else "air")
        s(0, 7, o, "dark_oak_slab")
    for u in (-1, 0, 1):
        s(u, 2, -2, "blast_furnace[facing=!,lit=true]" if u == 0 else dark), s(u, 3, -2, dark), s(u, 4, -2, "glass"), s(u, 5, -2, f"{color}_concrete")
    s(0, 5, -4, "lantern[hanging=true]")
    s(0, 1, -6, dark)
    back = -6
    for k in range(wagons):                                                     # wagons: an open one with coal first, then coaches
        first, last = back - 11, back - 1
        wheels(first, last)
        s(0, 1, back, "iron_bars")
        for o in range(first, last + 1):
            rim = o in (first, last)
            for u in (-2, -1, 0, 1, 2):
                s(u, 1, o, d.fam(wood))
                if k == 0:                                                      # tender
                    if abs(u) == 2 or rim:
                        s(u, 2, o, f"{color}_concrete"), s(u, 3, o, f"{wood}_slab")
                    else:
                        heap = 2 + int(3 - abs(u) - abs(o - (first + last) / 2) * .4)
                        for h in range(2, max(3, heap + 1)):
                            s(u, h, o, "coal_block" if (u + o * 3 + h) % 4 else "black_concrete_powder" if h == 2 else "coal_block")
                else:                                                           # coach: a room with benches
                    if rim or abs(u) == 2:
                        pane = not rim and (o - first) % 3 != 0
                        for h in (2, 3, 4, 5):
                            s(u, h, o, "air" if rim and u == 0 and h < 4 else "glass_pane" if pane and h in (3, 4) else f"{color}_concrete" if h == 2 else d.fam(wood))
                    elif abs(u) == 1 and (o - first) % 3 == 1:
                        s(u, 2, o, f"{wood}_stairs[facing=!]")
                    s(u, 6, o, "dark_oak_planks" if abs(u) < 2 else "dark_oak_slab")
                    if u == 0 and not rim:
                        s(u, 7, o, "dark_oak_slab")
        if k:
            s(0, 5, (first + last) // 2, "lantern[hanging=true]")
        back = first - 1


def platform(m: Map, x, y, z, look="south", length=17, wood="spruce", stone="stone_brick", name="Station") -> None:
    """Station: a raised floor with a roof on posts, benches, a clock board. The track runs along its front, 6 blocks away."""
    s, half = d.Side(m, x, y, z, look), length // 2
    for u in range(-half, half + 1):
        for o in range(-2, 3):
            s(u, 0, o, d.fam(stone) if abs(o) < 2 else f"{stone}_stairs[facing={'!' if o > 0 else '@'}]")
            for h in range(1, 7):
                s(u, h, o, "air")
        for o, h in ((-2, 5), (-1, 5), (0, 6), (1, 5), (2, 5)):
            s(u, h, o, f"{wood}_slab" if o == 0 else f"dark_oak_stairs[facing={'!' if o > 0 else '@'}]" if abs(o) == 1 else "dark_oak_slab[type=top]")
        s(u, 5, 0, d.fam(wood))
    for u in range(-half + 1, half, 5):
        for h in range(1, 5):
            s(u, h, 0, f"{d.beam(wood)}[axis=y]")
        for o, f in ((1, "!"), (-1, "@")):
            s(u, 4, o, f"{wood}_stairs[half=top,facing={f}]")
        if u + 2 < half:
            s(u + 2, 4, 0, "lantern[hanging=true]"), s(u + 2, 1, -1, f"{wood}_stairs[facing=!]"), s(u + 3, 1, -1, f"{wood}_stairs[facing=!]")
    mid = -half + 1 + 5 * ((half - 1) // 5)
    s(mid, 3, 1, f"{wood}_wall_sign[facing=@]", data=sign_text("", name, color="orange", glow=True))
    m.marks["station"] = s.at(mid + 1, 1, 1)


def station(m: Map, x, y, z, rx, rz, door, color="red", wood="spruce", stone="stone_brick") -> None:
    """A stop on level ground of at least 54 x 12: the track runs along the longer side, away from the door (x, z) of the road
    that leads here, the platform lies on the side of the door. As many wagons as fit."""
    along_x = rx >= rz
    half, side = (rx, 1 if door[1] > z else -1) if along_x else (rz, 1 if door[0] > x else -1)      # side = where people come from
    if along_x and abs(door[0] - x) > rx or not along_x and abs(door[1] - z) > rz:                     # the road enters at one end
        side = 1
    track, floor, half = -3 * side, 3.5 * side, round(half) - 1
    at = (lambda t, u: (x + t, z + u)) if along_x else (lambda t, u: (x + u, z + t))
    railway(m, [at(-half, track), at(half, track)], y)
    wagons = max(1, min(4, (2 * half - 18) // 12))
    middle = (6 + 7 + 12 * wagons) // 2 - 7                                      # the train stands in the middle of its track
    train(m, *_between(at(middle, track), y), "east" if along_x else "south", color, wagons, wood)
    platform(m, *_between(at(0, math.copysign(3.5, floor) + side * .5), y), ("north" if side > 0 else "south") if along_x else "west" if side > 0 else "east", min(23, 2 * half - 14), wood, stone)


def _between(flat, y):
    return round(flat[0]), y, round(flat[1])


def food_court(m: Map, x, y, z, rx, rz, colors=("red", "yellow"), wood="spruce") -> None:
    """Street kitchens in a row at the back, low tables in front, strings of light above. Needs 22 x 18 or 18 x 22 blocks."""
    kinds = [c for c in dict.fromkeys((*colors, "yellow", "light_blue", "orange", "lime")) if c != "white"]      # the other stripe is white
    places = [(-7, 0), (0, 1), (7, 2)] if rx >= 10.5 else [(-4, 0), (4, 1)]
    for u, k in places:
        food_stall(m, round(x + u), round(z - rz + 3), "south", kinds[k], "white", tables=False, seed=k * 2, y=y)
    for i, (u, v) in enumerate((u, v) for v in range(round(-rz + 9), round(rz) - 1, 4) for u in range(round(-rx + 3), round(rx) - 1, 4)):
        low_table(m, round(x + u + (i % 2) * .6), round(z + v), y, seed=i)
    for v in (round(-rz + 7), round(rz - 2)):
        for u in (round(-rx + 1), round(rx - 1)):
            m.box(x + u, y, z + v, x + u, y + 5, z + v, f"{wood}_fence")
        d.string_lights(m, round(x - rx + 1), round(z + v), round(x + rx - 1), round(z + v), y + 6, every=4)


def food_stall(m: Map, x, z, look="south", color="red", second="white", wood="bamboo", sign=None, tables=True, seed=0, y=None) -> None:
    """Street kitchen: counter with a glass case, a steaming pot, an awning, and low tables with little stools in front.
    Needs 7 x 5 blocks, with tables 7 x 9 (they stand on the side players come from)."""
    s = d.spot(m, x, z, look, y)
    if not s:
        return
    for u in range(-3, 4):
        for o in range(-2, 3):
            for h in range(0, 6):
                s(u, h, o, "air")
    for u in (-3, 3):
        for h in range(0, 4):
            s(u, h, -1, "bamboo_fence" if wood == "bamboo" else f"{wood}_fence")
        for h in range(0, 3):
            s(u, h, 1, "bamboo_fence" if wood == "bamboo" else f"{wood}_fence")
    for u in range(-2, 3):
        s(u, 0, 1, d.fam(wood) if u % 2 else f"{color}_terracotta")
    s(-2, 1, 1, "smooth_quartz_slab"), s(-1, 1, 1, "glass"), s(0, 1, 1, "glass"), s(1, 1, 1, "smooth_quartz_slab")
    s(2, 0, 1, "smoker[facing=@,lit=true]"), s(2, 1, 1, "water_cauldron[level=3]")     # the pot steams over the fire
    s(-2, 0, -1, "barrel[facing=up]"), s(-1, 0, -1, "campfire[lit=true]"), s(-1, 1, -1, "water_cauldron[level=2]"), s(2, 0, -1, "composter[level=8]"), s(1, 0, -1, "barrel[facing=@]"), s(1, 1, -1, "decorated_pot[facing=@]")
    for u in range(-3, 4):
        c = color if u % 2 else second
        for o, h in ((-2, 5), (-1, 5), (0, 4), (1, 4), (2, 3)):
            s(u, h, o, f"{c}_wool")
    s(0, 3, 0, "lantern[hanging=true]")
    s(-3, 2, 2, "lantern[hanging=true]"), s(3, 2, 2, "lantern[hanging=true]")
    turn = {"south": 0, "west": 90, "north": 180, "east": 270}[look]
    for k, u in enumerate((-2, 1)):
        px, py, pz = s.at(u, 1, 1)
        d.item(m, px + .5, py + .5, pz + .5, STREET_FOOD[(seed + k) % len(STREET_FOOD)], yaw=turn, scale=.7)
    if sign:
        s(0, 2, 2, f"{'bamboo' if wood == 'bamboo' else wood}_hanging_sign[rotation=@,attached=false]", data=sign_text("", *([sign] if isinstance(sign, str) else sign)))
    if tables:
        for k, u in enumerate((-2, 2)):
            low_table(m, *(v for i, v in enumerate(s.at(u, 0, 5)) if i != 1), y=s.y, color=(color, second)[k], seed=seed + k)


def low_table(m: Map, x, z, y=None, color="blue", seed=0) -> None:
    """Knee-high table with little stools round it, as on every pavement in Vietnam."""
    y = m.ground(x, z) if y is None else y
    if any(m.is_solid(x + u, y, z + v) for u in (-1, 0, 1) for v in (-1, 0, 1)) or not m.is_solid(x, y - 1, z):
        return
    m.set(x, y, z, "bamboo_mosaic_slab[type=bottom]")
    for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if m.is_solid(x + u, y - 1, z + v):
            m.set(x + u, y, z + v, "flower_pot")
    for k, (u, v) in enumerate(((.3, .35), (.7, .65))):
        d.item(m, x + u, y + .5, z + v, STREET_FOOD[(seed * 3 + k * 2) % len(STREET_FOOD)], yaw=40 * k + 20 * seed, scale=.45)


def volcano(m: Map, x, y, z, r=14, high=23, rock=("blackstone", "basalt", "tuff"), seed=0) -> None:
    """Cone with ribs, a broken crater that glows, and streams that look like lava but burn nobody. Smoke rises from two fires."""
    dx, dz = m.gx - x, m.gz - z
    turn, out = np.arctan2(dz, dx), np.hypot(dx, dz)
    ribs = np.cos(turn * 7 + seed) * .03 + (fbm(m.gx, m.gz, 6, 3, seed=seed + 8) - .5) * .12
    t = out / r + ribs * np.clip(out / r * 1.6 - .5, 0, 1)
    rim = .31
    lip = 1 + .16 * np.cos(turn - 1.2) + .05 * np.cos(turn * 3 + seed)          # the crater is lower on one side
    height = high * lip * np.clip(1 - (t - rim) / (1 - rim), 0, 1) ** 1.25
    bowl = high * .70
    height = np.where(t < rim, np.maximum(bowl, height * 0), np.maximum(height, 0))
    streams = np.zeros(out.shape, bool)
    for k, a in enumerate((1.45, 2.5, .35, -1.9)):
        way = a + np.sin(out / 2.7 + k * 2) * .16
        streams |= (np.abs(np.arctan2(np.sin(turn - way), np.cos(turn - way))) * out < (1.25 if k == 0 else .8)) & (t >= rim - .06) & (out < r * (1.02 if k == 0 else .62 + .1 * k))
    body = d.strata(*zip(rock, (3, 2, 1.4)), warp=3, scale=9)
    glow = mix(("magma_block", 3), ("shroomlight", 1.6), ("orange_terracotta", .8), size=1.7)
    iz, ix = np.nonzero((t < 1.02) & (height >= .5))
    tops = np.round(height[iz, ix]).astype(int)
    for h in range(-2, int(tops.max()) + 1):
        hit = tops >= h
        m.paint(np.full(int(hit.sum()), y + h - 1), iz[hit] + m.z0, ix[hit] + m.x0, body)
    fire = streams[iz, ix]
    for h in (0, 1):
        m.paint(y + tops[fire] - 1 - h, iz[fire] + m.z0, ix[fire] + m.x0, glow)
    lake = t[iz, ix] < rim
    m.paint(y + tops[lake] - 1, iz[lake] + m.z0, ix[lake] + m.x0, mix(("shroomlight", 2), ("magma_block", 2), ("orange_stained_glass", 1), size=2))
    level = y + round(bowl) - 1
    for u, v in ((0, 0), (2, -1)):                                              # hay below a fire makes its smoke rise 24 blocks
        m.set(x + u, level, z + v, "hay_block"), m.set(x + u, level + 1, z + v, "campfire[lit=true,signal_fire=true]")
    for k in range(9):                                                          # blocks it threw out
        a, far = k * 2.4 + seed, r * (.98 + .1 * (k % 3))
        px, pz = round(x + math.cos(a) * far), round(z + math.sin(a) * far)
        g = m.ground(px, pz)
        if abs(g - y) < 3 and math.sin(a) < .5:                                 # the south is the front: people stand there
            m.blob(px, g, pz, 1.2 + k % 2 * .5, .9, 1.2, rock[k % 2], seed=k)


def old_tree(m: Map, x, y, z, size=1.7, kind="oak", shrine=True, seed=0) -> int:
    """Banyan of a village yard: a wide low crown, air roots that became trunks, a red cloth and a small altar. Returns its top."""
    top = d.grand_tree(m, x, y, z, kind, size, seed=seed)
    rng = np.random.default_rng(seed + 11)
    wood = d.SPECIES[kind][1]
    done = 0
    for k in range(46):
        a, far = k * 2.39996, 2.6 + size * 1.1 + rng.uniform(0, size * 3.4)
        px, pz = round(x + math.cos(a) * far), round(z + math.sin(a) * far)
        low = m.ground(px, pz, y + 3)
        crown = next((h for h in range(low + 3, top) if m.name(px, h, pz) not in ("air", "vine")), None)
        if crown is None or abs(low - y) > 2 or any(m.get(px, h, pz) != "air" for h in range(low, crown)):
            continue
        if k % 3 == 0:                                                          # one that reached the ground and grew thick
            m.box(px, low - 1, pz, px, crown, pz, wood)
            for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if rng.random() < .35:
                    m.set(px + u, low, pz + v, wood, keep=True)
        else:                                                                   # one that still hangs
            m.box(px, max(low + 3, crown - 3 - k % 3), pz, px, crown - 1, pz, "dark_oak_fence")
        done += 1
        if done == 15:
            break
    if shrine:
        front = next((v for v in range(1, 9) if not m.is_solid(x, y + 1, z + v)), 4) + 1
        s = d.Side(m, x, m.ground(x, z + front, y + 2), z + front, "south")
        for u in (-1, 0, 1):
            s(u, 0, 0, "stone_bricks" if u else "chiseled_stone_bricks"), s(u, 1, 0, "red_candle[candles=3,lit=true]" if u else "decorated_pot[facing=@]"), s(u, 2, 0, "air")
    return top


def main() -> None:
    m = Map(150, 80, 110, seed=3)
    m.box(-75, 0, -55, 74, 9, 54, "dirt"), m.box(-75, 10, -55, 74, 10, 54, "grass_block")
    y = 11
    arena(m, -50, y, 30, 18, gates=[(-50, 60), (-50, 0)]), field(m, -10, y, 32, 17, 13, "rice"), field(m, 26, y, 32, 14, 13, "wheat")
    railway(m, [(-70, -4), (70, -4)], y), train(m, 30, y, -4, "east", wagons=3), platform(m, 10, y, 5, "north")
    volcano(m, -50, y, -30), old_tree(m, -14, y, -32), d.gateway(m, 14, -30, "south", 7, "tamquan")
    for i, x in enumerate((36, 48, 60)):
        food_stall(m, x, -34, color=("red", "blue", "yellow")[i], sign=("Phở", "Bánh Mì", "Cà Phê")[i], seed=i)
    m.finish()
    for text in m.problems():
        print("-", text)
    m.save_schem(sys.argv[1] if len(sys.argv) > 1 else "scenes.schem")


if __name__ == "__main__":
    main()

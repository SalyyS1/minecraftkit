"""Christmas furniture: twelve pieces that share one palette, one wood and one set of gold details.

`python3 -B xmas_set.py [id ...]` writes ../models/xmas_<id>.bbmodel. showcase/cast/build.py reads PIECES and
turns the same cubes into a vanilla resource pack and data pack.

A piece is built around the middle of its block (x = z = 0, floor y = 0) and looks north. `parts` lists the
bones that move or switch in the game; everything else is the static base.
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from model_kit import *  # noqa: E402,F401,F403
from model_kit import CLEAR, SIDES, Clip, Kit, art, by_face, cloth, disc, edged, flame, flat, fringe, h, metal, pick, ramp, soft, stripes, wood  # noqa: E402
from names_kit import dress  # noqa: E402

RED = ramp("561426", "86202c", "b83232", "d85540", "f08a62")
GREEN = ramp("12332e", "1d4d3c", "2f6b47", "4c8c54", "7cae66")
GOLD = ramp("774518", "a86a20", "d8992e", "f3c650", "ffec98")
WOOD = ramp("3b2220", "55322a", "774934", "9a6442", "bd8656")
LIGHTWOOD = ramp("6b4028", "8f5a34", "b57a45", "d49c5e", "ecc084")
SNOW = ramp("7f97c2", "a5bbdb", "c3d4e8", "d9e4ee", "e9eff2")
CREAM = ramp("ab8662", "ceab7e", "ead0a4", "f7e6c6", "fff7e4")
BRICK = ramp("4c2530", "71343a", "96493f", "b5654d", "d08a68")
STONE = ramp("3f4356", "575d72", "747b8d", "959ca8", "b9bec4")
IRON = ramp("1f212d", "323544", "4b5062", "6d7486", "9aa2b0")
FIRE = ramp("c8371a", "f26e1c", "ffa52c", "ffd95c", "fffad0")
SOOT = ramp("17121b", "221a24", "31262f", "43343a", "584549")
BLUE = ramp("1d2d5e", "2c4688", "4166b0", "6a90d0", "a4c0ea")
INK = ramp("17121d", "2a2130", "44374a", "655468", "8d7a8c")
SKIN = ramp("a55a4a", "c9806a", "e6a486", "f4bf9e", "fdd8b8")
GLASS = ramp("5f93b4", "8ab8ce", "b2d6e2", "d2e9ee", "e6f3f4")

PIECES = {}


def piece(en, vi, **game):
    """Register a builder. `game` holds what the data pack needs: solids, hit boxes, light, action."""
    def wrap(f):
        PIECES[f.__name__] = dict(id=f.__name__, build=f, en=en, vi=vi, **game)
        return f
    return wrap


# ================================================================ shared details
def snow(seed=0, depth=.5):
    """Snow lying on an edge: a cutout with a soft uneven lower border."""
    def paint(f, p, u, v, w, hh):
        if f == "up": return pick(SNOW, 4 if h(seed, u // 3, v // 3) > .25 else 3)
        k = u / 3.2
        end = hh * (1 - depth * (.5 + .5 * math.sin(k * 2.1 + h(seed) * 6) * .8))
        return CLEAR if v > end and f != "down" else pick(SNOW, 3.6 - 2 * v / hh)
    return paint


def needles(seed=0, i=2):
    """Pine: rows of short strokes that point down and outwards."""
    def paint(f, p, u, v, w, hh):
        s = 1 if u < w / 2 else -1
        d = (u * s + v * 2 + math.floor(h(seed, u // 4) * 3)) % 6
        x = i + (1.1 if d == 0 else .4 if d == 1 else -.9 if d in (4, 5) else 0) - .5 * v / hh + .3
        return pick(GREEN, x)
    return paint


def pine_edge(seed=0, i=2, cut=3.4, snowy=True):
    """A branch tier: needles, a zigzag lower border and snow on the tips."""
    base = needles(seed, i)
    def paint(f, p, u, v, w, hh):
        z = cut * (1 - abs((u + h(seed) * 5) % 7 - 3) / 3) + 1.6 * h(seed, (u + int(h(seed) * 5)) // 7)
        left = hh - 1 - v
        if left < z: return CLEAR
        if snowy and left < z + 2.2 and h(seed, u // 5, 3) > .3: return pick(SNOW, 3 if left > z + 1 else 2)
        return base(f, p, u, v, w, hh)
    return paint


def garland(r=GREEN):
    """Hanging pine garland with berries, as a cutout strip: deep in the middle of every 16 texels."""
    def paint(f, p, u, v, w, hh):
        t = (u % 24) / 24
        mid = 1.5 + (hh - 6) * math.sin(math.pi * t) ** .8
        d = abs(v - mid)
        if d > 2.6 - (u % 3 == 0) + (u % 4 == 1): return CLEAR
        if u % 6 == 3 and abs(v - mid) < 1.1: return pick(RED, 3 if v < mid else 2)
        return pick(r, 2.4 + (.8 if v < mid else -.7) + (.5 if (u + v) % 3 == 0 else 0))
    return paint


def bow(m, bone, c, s=1.0, r=RED):
    """Ribbon bow of two turned loops, two tails and a knot, facing north."""
    x, y, z = c
    def loop(f, p, u, v, w, hh):
        return pick(r, .8) if f == "north" and 1 < u < w - 2 and 1 < v < hh - 2 else pick(r, 3 if v == 0 else 2.2)
    for d in (-1, 1):
        lo, hi = sorted((x, x + d * 3.4 * s))
        m.cube(bone, "bow_loop", (lo, y - 1.1 * s, z - .5 * s), (hi, y + 1.1 * s, z + .5 * s), loop, rot=("z", 22.5 * d), origin=(x, y, z))
        lo, hi = sorted((x + d * .3 * s, x + d * 1.7 * s))
        m.cube(bone, "bow_tail", (lo, y - 4.4 * s, z - .25 * s), (hi, y, z + .25 * s), lambda f, p, u, v, w, hh: CLEAR if v >= hh - 2 and u == w // 2 and f in ("north", "south") else pick(r, 2.6 - 1.2 * v / hh), rot=("z", 22.5 * d), origin=(x, y, z))
    m.cube(bone, "bow_knot", (x - .9 * s, y - .9 * s, z - .9 * s), (x + .9 * s, y + .9 * s, z + .7 * s), flat(r, 3))


def gift(m, bone, name, lo, hi, r, ribbon=GOLD, turn=None, lid=True, dots=None, bones=None):
    """Wrapped box with a lid that sticks out, a painted ribbon cross and a bow on top."""
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    rad = math.radians(turn[1]) if turn else 0
    def wrap(f, p, u, v, w, hh):
        a = p[0] - cx if f in ("north", "south") else p[2] - cz
        if f in ("up", "down"): on = min(abs(p[0] - cx), abs(p[2] - cz)) < .8
        else: on = abs(a) < .8
        if on: return pick(ribbon, 3 if f == "up" or v < 2 else 2)
        if dots and (u + (v // 4 % 2) * 3) % 6 < 2 and v % 4 < 2: return pick(dots, 3)
        return pick(r, 2.4 + (.6 if f == "up" else 0) - 1.1 * v / hh * (f in VERT))
    top = bones or bone
    cut = hi[1] - (hi[1] - lo[1]) * .28
    m.cube(bone, name, lo, (hi[0], cut + .2, hi[2]), wrap, rot=turn, origin=(cx, lo[1], cz))
    m.cube(top, name + "_lid", (lo[0] - .4, cut, lo[2] - .4), (hi[0] + .4, hi[1], hi[2] + .4), wrap, rot=turn, origin=(cx, lo[1], cz))
    s = max(.7, (hi[0] - lo[0]) / 9)
    for a in (45, -45):
        m.plane(top, name + "_bow", (cx - 3 * s, hi[1], cz), (cx + 3 * s, hi[1] + 3 * s, cz), lambda f, p, u, v, w, hh: (lambda x, y: pick(ribbon, 3.4 if y > .6 else 2) if .3 < math.hypot((x - .5) / .5, (y - .5) / .5) < 1 or x < .16 and y < .3 else CLEAR)(abs((u + .5) / w - .5) * 2, 1 - (v + .5) / hh), rot=("y", a))


def candle(m, bone, c, tall, r=.8, wax=CREAM):
    x, y, z = c
    m.cube(bone, "candle", (x - r, y, z - r), (x + r, y + tall, z + r), lambda f, p, u, v, w, hh: pick(wax, 3.6 if v < 2 + (u % 2) else 2.6 - .8 * v / hh))
    m.cube(bone, "wick", (x - .2, y + tall, z - .2), (x + .2, y + tall + .7, z + .2), flat(INK, 1), skip=("down",))


def fire_frame(k, n, seed, r=FIRE):
    """Frame k of n of a tongue of fire; closes after n frames."""
    a = 2 * math.pi * k / n
    def paint(f, p, u, v, w, hh):
        y = 1 - (v + .5) / hh
        x = (u + .5) / w - .5 - .16 * y * math.sin(a + y * 4 + seed)
        tall = .86 + .12 * math.sin(a * 2 + seed * 2)
        if y > tall: return CLEAR
        q = y / tall
        edge = min(1, q * 4 + .55) * (1 - q ** 1.7) * (.9 + .22 * math.sin(a + v * .9 + seed * 3 + (3 if x > 0 else 0)))
        d = abs(x) * 2
        return CLEAR if d > edge + .05 else pick(r, 4.3 - 2.6 * d / max(.2, edge) * .8 - 2.0 * q)
    return paint


def flicker(c, bone, seed=0, n=None):
    """Bone version of a flame for the web model."""
    n = n or max(3, round(c.length * 4))
    c.scale(bone, *[(round(c.length * i / n * 20) / 20, (1 - .12 * h(seed, i % n), 1 + .2 * (h(seed, i % n, 1) * 2 - 1), 1 - .12 * h(seed, i % n, 2))) for i in range(n + 1)])


def done(m, *clips):
    m.clips = {c.name: c for c in clips}      # the pack builder reads the same motion for its display entities
    for c in clips: c.done()
    return m


# ================================================================ 1 tree
BALLS = [(9, 9.4, 9), (-9.4, 9.2, 8), (9.6, 9.2, -8.4), (-8.4, 9.4, -9.4), (0, 8.8, -12.4), (12.6, 9, 0), (-12.6, 9, 1), (.6, 8.8, 12.4), (6.6, 19, -7.4), (-7.4, 19, -6.4), (7.2, 19, 6.4), (-6.4, 19, 7.4), (0, 28, -7.2), (6.8, 28, 1), (-6.6, 28, 1.6), (1, 28, 6.8)]
LAMPS = [(5, 12.8, -10.6), (-4.6, 13, -10.6), (10.6, 12.6, 4.6), (-10.6, 13, -4), (10.8, 13, -4.6), (-10.6, 12.6, 5), (3.8, 12.8, 10.6), (-4.4, 13, 10.6), (3.4, 22.8, -7.6), (-3.4, 23, -7.6), (7.8, 23, 2.8), (-7.6, 22.8, -3), (7.6, 22.8, -3.4), (-7.8, 23, 3), (3, 23, 7.6), (-3.4, 22.8, 7.8), (2.2, 31.6, -5), (-5, 31.6, -2), (5, 31.8, 2), (-1.8, 31.6, 5)]


def lamp_cubes(m, bone, k, frame=None):
    """Every third fairy light; with `frame` the light is painted bright or dim."""
    cols = (GOLD, RED, BLUE)
    for i, (x, y, z) in enumerate(LAMPS):
        if i % 3 != k: continue
        r = cols[k]
        lit = 4 if frame is None or (frame + k) % 3 else 1
        m.cube(bone, "light", (x - .7, y - .9, z - .7), (x + .7, y + .9, z + .7), lambda f, p, u, v, w, hh, r=r, lit=lit: pick(r, lit - (v == hh - 1)), glow=True)


@piece("Christmas Tree", "Cây Thông Noel", solids=[(0, 0, 0), (0, 1, 0)], light=(0, 2, 0, 13), action="light", hit=[(0, 0, 0, 1.7, 2.9)])
def tree():
    m = Kit("xmas_tree", density=2)
    m.bone("base", (0, 0, 0))
    m.skirt("base", "pot", (0, 0), 0, 6.4, (4, 4), edged(cloth(RED, "pot", 2.4, 1), GOLD, 3, 2, ("top",)), inner=flat(RED, 0), angle=22.5)
    m.drum("base", "soil", (0, 0), 5, 4.6, 5.2, flat(WOOD, 1))
    m.cube("base", "trunk", (-1.6, 5, -1.6), (1.6, 12, 1.6), wood(WOOD, "tr", 1, 2, 1.6))
    bow(m, "base", (0, 4, -6.2), 1.1, GOLD)
    m.bone("crown", (0, 8, 0), "base")
    m.bone("crown_45", (0, 8, 0), "crown", rot=(0, 45, 0))
    # four tiers, each made of two square tapers turned by 45 degrees: an eight-sided cone with real slopes
    tiers = [(18.8, 9.4, 3.4, 45), (27.6, 17.4, 1.6, 45), (35.4, 26.4, .6, 45)]
    dark = lambda f, p, u, v, w, hh: pick(GREEN, .3 + (u // 2 + v // 2) % 2 * .5)
    for t, (top, low, half, a) in enumerate(tiers):
        m.skirt("crown", f"tier_{t}", (0, 0), top, low, (half, half), pine_edge(f"t{t}", 2.2 + t * .15), angle=a, inner=dark)
        m.skirt("crown_45", f"tier_{t}b", (0, 0), top - .5, low + .5, (half - .3, half - .3), pine_edge(f"u{t}", 1.9 + t * .15), angle=a, inner=dark)
    m.skirt("crown", "top", (0, 0), 42.4, 34.4, (.2, .2), pine_edge("top", 2.8), angle=22.5, inner=dark)
    m.skirt("crown_45", "top_b", (0, 0), 41.6, 34.8, (.2, .2), pine_edge("topb", 2.4), angle=22.5, inner=dark)
    m.bone("balls", (0, 8, 0), "crown")
    for i, (x, y, z) in enumerate(BALLS):
        r = (RED, GOLD, SNOW, RED, BLUE)[i % 5]
        s = 1.5 if y < 12 else 1.25
        def ball(f, p, u, v, w, hh, r=r): return pick(r, 4 if (u, v) in ((1, 0), (0, 1)) and f in VERT else 3 if v < hh / 2 or f == "up" else 1.8)
        m.cube("balls", "ball", (x - s, y - 2 * s, z - s), (x + s, y, z + s), ball)
        m.cube("balls", "cap", (x - .5, y - .1, z - .5), (x + .5, y + .7, z + .5), flat(GOLD, 3), skip=("down",))
    def candy(f, p, u, v, w, hh): return pick(RED, 2.6) if (u + v) // 2 % 2 else pick(SNOW, 3)
    for x, y, z, d in ((4.8, 17.6, -9.6, 1), (-5.6, 26.6, -7, -1), (-10.4, 16.6, -2.4, -1)):
        m.cube("balls", "cane", (x - .5, y - 4, z - .5), (x + .5, y, z + .5), candy); m.cube("balls", "cane_top", (min(x, x + 2 * d) - .5, y - .5, z - .5), (max(x, x + 2 * d) + .5, y + .5, z + .5), candy)
    for k in range(3):
        m.bone(f"lights_{k + 1}", (0, 8, 0), "crown"); lamp_cubes(m, f"lights_{k + 1}", k)
    m.bone("star", (0, 45, 0), "crown")
    def ray(f, p, u, v, w, hh): return pick(GOLD, 4 if u < w / 2 else 2.6)
    for a, l, w in ((0, 5.4, 1.1), (90, 5.4, 1.1), (45, 3.4, .9), (-45, 3.4, .9)):
        m.cube("star", "ray", (-w, 45 - l * .62, -w * .9), (w, 45 + l * .62, w * .9), ray, rot=("z", a) if a else None, glow=True)
        m.cube("star", "ray_tip", (-w * .5, 45 - l, -w * .5), (w * .5, 45 + l, w * .5), ray, rot=("z", a) if a else None, glow=True)
    c = Clip(m, "idle", 3, True)
    c.sway("crown", rot=(.5, 0, .7), cycles=1); c.sway("star", rot=(0, 12, 0), cycles=1)
    for k in range(3): c.scale(f"lights_{k + 1}", (0, 1), *[x for t in range(3) if t == k for x in ((t + .05, 1), (t + .3, .7), (t + .6, 1.25), (t + .9, 1))], (3, 1))
    c.scale("star", (0, 1), (1.4, 1), (1.6, 1.18), (1.9, 1), (3, 1))
    return done(m, c)


# ================================================================ 2 fireplace
def hearth_fire(m, bones, frame=None, n=8):
    spots = [(0, 0, 6.4, 12.5, 0), (-4.4, 1, 4.4, 8.4, 1.7), (4.6, .6, 4.6, 9.4, 3.9)]
    for i, (x, z, half, tall, seed) in enumerate(spots):
        b = bones[i % len(bones)]
        p = fire_frame(frame or 0, n, seed)
        for a in ((45, -45) if i else (22.5, -22.5)): m.cube(b, "fire", (x - half, 5, z), (x + half, 5 + tall, z), p, rot=("y", a), glow=True)
        m.cube(b, "fire_front", (x - half, 5, z - 2), (x + half, 5 + tall * .8, z - 2), fire_frame(frame or 0, n, seed + 2.2), glow=True)


@piece("Fireplace with Stockings", "Lò Sưởi Treo Tất", solids=[(x, y, 0) for x in (-1, 0, 1) for y in (0, 1, 2) if (x, y) not in ((0, 0),)], light=(0, 0, -1, 14), action="light", hit=[(x, 0, 0, 1.02, 2.8) for x in (-1, 0, 1)])
def fireplace():
    m = Kit("xmas_fireplace", density=2)
    m.bone("base", (0, 0, 0))
    B = bricks(BRICK, "b", 2.2, (8, 5), 0)
    m.cube("base", "hearth", (-23, 0, -9.6), (23, 2.4, 8), bricks(STONE, "h", 2.4, (14, 6), 0))
    for d in (-1, 1):
        m.cube("base", "pillar", (d * 16.5 - 5.5, 2.4, -6.4), (d * 16.5 + 5.5, 25, 8), B)
        m.cube("base", "pillar_foot", (d * 16.5 - 6.1, 2.4, -7), (d * 16.5 + 6.1, 5, 8), rock(STONE, f"pf{d}", 2.4))
        m.cube("base", "arch_edge", (d * 9.4 - 2.6, 17.4, -6.2), (d * 9.4 + 2.6, 24, 7.6), B, rot=("z", -45 * d), origin=(d * 11, 21, 0))
    m.cube("base", "lintel", (-11.2, 20.6, -6.3), (11.2, 25, 8), B)
    m.cube("base", "keystone", (-2, 19.2, -7.2), (2, 25, -5), rock(STONE, "ks", 3))
    m.cube("base", "back", (-11, 2.4, 6), (11, 21, 7.9), lambda f, p, u, v, w, hh: pick(SOOT, 1.4 + (v % 5 != 4 and (u + (v // 5 % 2) * 4) % 8 != 7) * .9 - .8 * v / hh))
    m.cube("base", "mantel_under", (-22.6, 24.6, -7.4), (22.6, 26.2, 8), wood(WOOD, "mu", 0, 3, 1.4))
    m.cube("base", "mantel", (-24, 26, -9.4), (24, 28.4, 8), wood(WOOD, "ma", 0, 4, 2.8))
    m.cube("base", "breast", (-14.4, 28.4, -3), (14.4, 43, 8), B)
    for d in (-1, 1): m.cube("base", "breast_slope", (d * 14.4 - 1.6, 28.2, -2.8), (d * 14.4 + 1.6, 39.6, 7.8), B, rot=("z", 22.5 * d), origin=(d * 14.4, 39, 2))
    m.cube("base", "cornice", (-16, 42.4, -4.6), (16, 44.4, 8), rock(STONE, "co", 2.8))
    m.plane("base", "garland", (-24, 19.4, -9.6), (24, 27.4, -9.6), garland())
    # painting above the mantel: winter night with a sleigh in front of the moon
    def night(f, p, u, v, w, hh):
        if f != "north" or u < 2 or u >= w - 2 or v < 2 or v >= hh - 2: return pick(GOLD, 3 if u < 1 or v < 1 else 2)
        x, y = p[0], p[1]
        if math.hypot(x - 3, y - 38.4) < 2.6: return pick(CREAM, 4 if math.hypot(x - 2.4, y - 39) < 1.7 else 3)
        hill = 33.4 + 1.2 * math.sin(x * .55 + 1)
        if y < hill: return pick(SNOW, 3 if y > hill - .8 else 2)
        if any(abs(x - a) < (hill + b - y) * .42 for a, b in ((-5.4, 4), (-3, 2.6), (6, 2.8)) if y > hill): return pick(GREEN, 1.6)
        return pick(SNOW, 3) if h("st", u, v) > .965 else pick(BLUE, 1.4 - (y - 34) * .12)
    m.cube("base", "painting", (-8.6, 31, -4), (8.6, 41, -2.9), night)
    for x, t in ((-19, 5), (-16.4, 3.4), (17.6, 5.6)):
        m.cube("base", "dish", (x - 1.4, 28.4, -7.4), (x + 1.4, 29, -4.6), metal(GOLD, 2.4)); candle(m, "base", (x, 29, -6), t)
    # nut bowl and a small clock on the shelf
    m.cube("base", "clock", (10.4, 28.4, -5), (15, 33.4, -2.4), art([".ggggg.", "gwwkwwg", "gwwkwwg", "gwwkkwg", "gwwwwwg", ".ggggg."], {"g": pick(GOLD, 3), "w": pick(CREAM, 4), "k": pick(INK, 0)}, wood(WOOD, "ck", 1, 9, 2.4), center=True))
    m.cube("base", "clock_top", (10, 33.2, -5.4), (15.4, 34.4, -2), wood(WOOD, "ct", 0, 3, 3))
    for x, z, a in ((-3.6, 1.6, 22.5), (3.4, 1.4, -22.5), (0, -.6, 0)):
        m.cube("base", "log", (x - 6, 3 + (a == 0) * 1.6, z - 1.3), (x + 6, 5.6 + (a == 0) * 1.6, z + 1.3), lambda f, p, u, v, w, hh: pick(LIGHTWOOD, 2 + (abs(u - w / 2) < 1.4) * 1.4) if f in ("east", "west") else pick(FIRE, 1) if h("em", u // 2, v) > .86 else pick(SOOT, 1.6 + (u % 5 == 0)), rot=("y", a) if a else None)
    for x in (-8, 8): m.cube("base", "andiron", (x - .7, 2.4, -5.4), (x + .7, 9, -4), metal(IRON, 2.4)); m.cube("base", "andiron_ball", (x - 1.2, 8.6, -5.9), (x + 1.2, 11, -3.5), metal(GOLD, 2.6))
    m.bone("embers", (0, 3, 0), "base"); m.cube("embers", "embers", (-8.6, 2.6, -3), (8.6, 3.5, 5), lambda f, p, u, v, w, hh: pick(FIRE, 2.4 * h("e", u // 2, v // 2) + .2), glow=True)
    for i, (x, r) in enumerate(((-15.4, RED), (-6.6, GREEN), (7.2, RED), (15.8, BLUE)), 1):
        b = m.bone(f"stocking_{i}", (x, 25.6, -9.4), "base")
        wool = lambda f, p, u, v, w, hh, r=r: pick(r, 2.6 + (.7 if (u + v) % 4 == 0 else 0) - .9 * v / hh)
        star = art(["..w..", "wwwww", ".www.", ".w.w."], {"w": pick(CREAM, 4)}, wool, center=True)
        m.cube(b, "stocking", (x - 2.2, 17.4, -11), (x + 2.2, 24.4, -8.8), star)
        m.cube(b, "stocking_foot", (x - 2.2, 15, -11.05), (x + 4, 18.6, -8.75), lambda f, p, u, v, w, hh, x=x, wool=wool: pick(CREAM, 3) if p[0] > x + 2.9 or p[0] < x - 1 and p[1] < 16.6 else wool(f, p, u, v, w, hh))
        m.cube(b, "stocking_cuff", (x - 2.7, 23.6, -11.5), (x + 2.7, 26, -8.4), soft(SNOW, 3, i))
    m.bone("fire_1", (0, 5, 0), "base"); m.bone("fire_2", (0, 5, 0), "base"); m.bone("fire_3", (0, 5, 0), "base")
    hearth_fire(m, ("fire_1", "fire_2", "fire_3"))
    m.bone("candles", (0, 33, -2), "base")
    for x, t in ((-19, 5), (-16.4, 3.4), (17.6, 5.6)): m.cross("candles", "candle_fire", (x, -6), 1.25, 29 + t + .3, 29 + t + 4, flame(FIRE), glow=True)
    for i in range(4): m.bone(f"spark_{i + 1}", (-5 + 3.4 * i, 9, -1)); m.cube(f"spark_{i + 1}", "spark", (-5.3 + 3.4 * i, 8.7, -1.3), (-4.7 + 3.4 * i, 9.3, -.7), flat(FIRE, 3), glow=True)
    c = Clip(m, "idle", 3, True)
    for i in range(3): flicker(c, f"fire_{i + 1}", i, 12 + i)
    c.sway("embers", pos=(0, .15, 0), cycles=2)
    for i in range(4):
        c.sway(f"stocking_{i + 1}", rot=(2.4, 0, 3), cycles=1, phase=i * .27)
        t0 = .1 + i * .7
        c.pos(f"spark_{i + 1}", (0, (0, 0, 0)), (t0, (0, 0, 0), "hold"), (t0 + .7, (1.5 - i, 9, 0)), (3, (0, 0, 0), "hold")); c.scale(f"spark_{i + 1}", (0, 0), (t0, 1, "hold"), (t0 + .7, 0, "in"), (3, 0))
    return done(m, c)


# ================================================================ 3 sleigh
@piece("Santa's Sleigh", "Xe Trượt Tuyết", solids=[(0, 0, 1)], action="sit", seat=(0, .62, .05), hit=[(0, 0, z, 1.3, 1.5) for z in (-1, 0, 1)], light=None)
def sleigh():
    m = Kit("xmas_sleigh", density=2)
    m.bone("base", (0, 0, 0))
    lacquer = lambda seed: (lambda f, p, u, v, w, hh: pick(RED, 2.5 + (.7 if v == 0 else 0) - 1.2 * v / hh * (f in VERT) + (.6 if f == "up" else 0) + (.5 if (u - v) % 17 in (2, 3) and w > 8 else 0)))
    gold = metal(GOLD, 2.4)
    for d in (-1, 1):
        x = 8.4 * d
        m.cube("base", "runner", (x - .8, 0, -16), (x + .8, 1.6, 20), gold)
        # the runner curls up in 22.5 degree steps
        px, py = -16.0, .8
        for i, (a, l) in enumerate(((22.5, 3.4), (45, 3), (67.5, 2.8), (90, 2.6), (112.5, 2.3), (135, 2), (180, 1.9), (225, 1.5))):
            q = 90 * math.floor(a / 90 + .5); rest = a - q
            v0 = {0: (-1, 0), 90: (0, 1), 180: (1, 0), 270: (0, -1)}[q % 360]
            a0, a1 = (px + min(0, v0[0] * l) - .4 * abs(v0[0]), px + max(0, v0[0] * l) + .4 * abs(v0[0])) if v0[0] else (px - .8, px + .8)
            b0, b1 = (py + min(0, v0[1] * l) - .4 * abs(v0[1]), py + max(0, v0[1] * l) + .4 * abs(v0[1])) if v0[1] else (py - .8, py + .8)
            m.cube("base", f"curl_{i}", (x - .8, b0, a0), (x + .8, b1, a1), gold, rot=("x", rest) if rest else None, origin=(x, py, px))
            r = math.radians(a); px, py = px - math.cos(r) * l, py + math.sin(r) * l
        for z in (-9, 2, 13): m.cube("base", "strut", (x - .7, 1.4, z - .7), (x + .7, 7, z + .7), gold, rot=("x", 22.5 if z < 0 else 0) if z < 0 else None)
        # side walls: low in the middle, sweeping up to the back
        m.cube("base", "side", (x - .9, 6, -13), (x + .9, 12.4, 16), lambda f, p, u, v, w, hh: pick(GOLD, 3 if v == 0 else 2) if v < 1 or v == hh - 1 else pick(GOLD, 2.4) if f in ("east", "west") and abs(math.hypot((p[2] - 1) / 2.2, p[1] - 9.2) - 1.7) < .3 else lacquer("s")(f, p, u, v, w, hh))
        m.cube("base", "side_back", (x - .95, 11.8, 5), (x + .95, 17, 17.4), lacquer("sb"), rot=("x", -22.5), origin=(x, 12, 6))
        m.cube("base", "side_rail", (x - 1.3, 16.6, 4.6), (x + 1.3, 18, 18), gold, rot=("x", -22.5), origin=(x, 12, 6))
        m.cube("base", "side_front", (x - .95, 11, -15.4), (x + .95, 15, -10), lacquer("sf"), rot=("x", 22.5), origin=(x, 12, -11))
    m.cube("base", "floor", (-8.6, 6, -14), (8.6, 7.4, 17), wood(WOOD, "fl", 2, 3, 2.4))
    m.cube("base", "dash", (-8.6, 7, -15.2), (8.6, 17.4, -13.6), lambda f, p, u, v, w, hh: pick(GOLD, 3) if v < 2 else art(["g.....g", ".g.g.g.", "..ggg..", ".ggggg.", "..ggg..", ".g.g.g.", "g.....g"], {"g": pick(GOLD, 3)}, lacquer("da"), center=True)(f, p, u, v, w, hh), rot=("x", 22.5), origin=(0, 7, -14))
    m.cube("base", "bench", (-7.6, 7.2, -1), (7.6, 10.4, 7), wood(WOOD, "be", 0, 3, 2))
    quilt = lambda f, p, u, v, w, hh: pick(GOLD, 3) if u % 7 == 3 and v % 7 == 3 else pick(GREEN, 2.6 + (.7 if (u + v) % 7 == 0 or (u - v) % 7 == 0 else 0) - .8 * v / hh * (f in VERT))
    m.cube("base", "cushion", (-7.5, 10.2, -1.8), (7.5, 12.6, 6.4), quilt)
    m.cube("base", "back", (-7.6, 11, 6), (7.6, 23, 8.4), lambda f, p, u, v, w, hh: quilt(f, p, u, v, w, hh) if f == "north" else lacquer("bk")(f, p, u, v, w, hh), rot=("x", 22.5), origin=(0, 11, 7))
    m.cube("base", "back_rail", (-8.8, 22.4, 5.8), (8.8, 24.4, 8.8), gold, rot=("x", 22.5), origin=(0, 11, 7))
    m.cube("base", "blanket", (-7.9, 12.5, -2.6), (-1.4, 13.2, 5.6), stripes(flat(CREAM, 3), flat(RED, 2.4), 3, 0)); m.cube("base", "blanket_drop", (-7.9, 5.4, -2.7), (-1.4, 13.1, -2), lambda f, p, u, v, w, hh: CLEAR if v >= hh - 2 and u % 2 else (flat(CREAM, 3) if (u // 3) % 2 else flat(RED, 2.4))(f, p, u, v, w, hh))
    m.bevel("base", "sack", (-6, 7.4, 11.4), (5, 20, 19.6), 2, cloth(LIGHTWOOD, "sack", 2.2, .9)); m.cube("base", "sack_neck", (-3, 19.4, 13.4), (2, 21.4, 17.6), cloth(LIGHTWOOD, "sn", 2.6, 2)); m.cube("base", "sack_rope", (-3.4, 19.2, 13), (2.4, 20.2, 18), flat(RED, 2.6))
    gift(m, "base", "gift_a", (-3.4, 19.8, 12), (.6, 23.6, 16), BLUE, SNOW, ("y", 22.5)); gift(m, "base", "gift_b", (3.4, 7.4, 12), (7.4, 12.6, 16.4), GREEN, GOLD)
    m.cube("base", "bear_head", (.8, 20.4, 13.4), (4.4, 23.8, 16.8), lambda f, p, u, v, w, hh: pick(INK, 0) if f == "north" and v == 2 and u in (1, 2, 5, 6) and u in (1, 5) else pick(LIGHTWOOD, 3.4) if f == "north" and v > 3 and 2 <= u <= 4 else soft(WOOD, 3)(f, p, u, v, w, hh))
    for d in (-1, 1): m.cube("base", "bear_ear", (2.6 + d * 1.6 - .8, 23.4, 14.4), (2.6 + d * 1.6 + .8, 25, 15.4), soft(WOOD, 3))
    m.bone("lantern", (0, 19, -18.4), "base"); m.cube("base", "lantern_arm", (-.5, 16.6, -19), (.5, 19.4, -17.8), gold)
    m.cube("lantern", "lantern_cap", (-1.6, 18, -20), (1.6, 19, -16.8), gold); m.cube("lantern", "lantern_light", (-1.2, 14.8, -19.6), (1.2, 18, -17.2), lambda f, p, u, v, w, hh: pick(FIRE, 4 if 0 < u < w - 1 and v > 1 else 2.6), glow=True); m.cube("lantern", "lantern_foot", (-1.6, 14, -20), (1.6, 15, -16.8), gold)
    bow(m, "base", (0, 12.4, -19), 1.2, GREEN)
    c = Clip(m, "idle", 3, True)
    c.sway("base", rot=(.8, 0, .4), cycles=1); c.sway("lantern", rot=(6, 0, 5), cycles=2, phase=.2)
    return done(m, c)


# ================================================================ 4 presents
@piece("Stack of Presents", "Chồng Quà", solids=[(0, 0, 0)], action="peek", hit=[(0, 0, 0, 1.3, 1.5)], light=None)
def presents():
    m = Kit("xmas_presents", density=2)
    m.bone("base", (0, 0, 0))
    gift(m, "base", "big", (-9, 0, -4), (4, 10, 8), RED, GOLD)
    gift(m, "base", "flat", (-3, 0, -10), (8, 4.6, -4.4), BLUE, SNOW, ("y", 22.5), dots=SNOW)
    gift(m, "base", "tall", (4.6, 0, -3), (10, 13.4, 3), GREEN, RED, ("y", -22.5))
    gift(m, "base", "wide", (-7.4, 0, -10), (-3.6, 3.4, -6.4), CREAM, GREEN)
    m.bone("lid", (-2.4, 17.4, 5.4), "base")
    m.cube("base", "magic", (-6.6, 10.4, -2), (1.8, 16.4, 5.4), lambda f, p, u, v, w, hh: pick(SOOT, 0) if f == "up" and 1 < u < w - 2 and 1 < v < hh - 2 else pick(GOLD, 3 if f == "up" or v < 1 else 2.2) if f != "up" and abs(u + .5 - w / 2) < 1.8 else pick(CREAM, 3) if f == "up" else (lambda s: pick(RED, 2.6 - .8 * v / hh) if s else pick(CREAM, 3.4 - v / hh))((u + v) // 3 % 2))
    m.cube("lid", "lid", (-7, 16.2, -2.4), (2.2, 18.2, 5.8), lambda f, p, u, v, w, hh: pick(GOLD, 3) if min(abs(p[0] + 2.4), abs(p[2] - 1.7)) < .9 and f != "down" else pick(SOOT, 1) if f == "down" else pick(RED, 3 if f == "up" else 2.4))
    for a in (45, -45): m.plane("lid", "lid_bow", (-6, 18.2, 1.7), (1.2, 22, 1.7), lambda f, p, u, v, w, hh: (lambda x, y: pick(GOLD, 3.4 if y > .6 else 2) if .35 < math.hypot((x - .5) / .5, (y - .5) / .5) < 1 or x < .16 and y < .3 else CLEAR)(abs((u + .5) / w - .5) * 2, 1 - (v + .5) / hh), rot=("y", a))
    # somebody lives in there: a reindeer toy
    m.bone("toy", (-2.4, 12, 1.7), "base")
    m.cube("toy", "toy_head", (-4.6, 11, -.4), (-.2, 15.6, 3.8), lambda f, p, u, v, w, hh: pick(INK, 0) if f == "north" and v in (2, 3) and u in (1, w - 2) else soft(LIGHTWOOD, 2.2)(f, p, u, v, w, hh))
    m.cube("toy", "toy_nose", (-3.1, 12.4, -1.4), (-1.7, 13.8, -.2), lambda f, p, u, v, w, hh: pick(RED, 4 if (u, v) == (0, 0) else 2.6), glow=False)
    m.plane("toy", "toy_antlers", (-6.4, 15.2, 1.7), (1.6, 18.8, 1.7), art(["w....w..w....w..", "ww..ww..ww..ww..", ".wwww....wwww...", "...ww....ww.....", "...ww....ww.....", "....w....w......", "....w....w......"], {"w": pick(WOOD, 3)}))
    c = Clip(m, "peek", 4, True)
    c.rot("lid", (0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.1, (4, 0, 0)), (1.2, (0, 0, 0)), (1.35, (6, 0, 0)), (1.5, (0, 0, 0)), (1.8, (48, 0, 0)), (3.0, (44, 0, 0)), (3.15, (0, 0, 0), "in"), (3.25, (6, 0, 0)), (3.4, (0, 0, 0)), (4, (0, 0, 0)))
    c.pos("toy", (0, (0, 0, 0)), (1.55, (0, 0, 0)), (1.9, (0, 5.4, 0)), (2.9, (0, 5, 0)), (3.08, (0, 0, 0)), (4, (0, 0, 0)))
    c.rot("toy", (0, (0, 0, 0)), (1.9, (0, 0, 0)), (2.1, (0, 28, 0)), (2.35, (0, 28, 0)), (2.55, (0, -28, 0)), (2.8, (0, -28, 0)), (3, (0, 0, 0)), (4, (0, 0, 0)))
    c.scale("toy", (0, 0), (1.5, 0, "hold"), (1.55, 1), (3.1, 1), (3.15, 0), (4, 0))
    return done(m, c)


# ================================================================ 5 rocking chair
@piece("Rocking Chair", "Ghế Bập Bênh", solids=[], action="sit", seat=(0, .44, 0), hit=[(0, 0, 0, 1.1, 1.75)], light=None)
def chair():
    m = Kit("xmas_chair", density=2)
    m.bone("rock", (0, 0, 0))
    W = lambda s, a=1, i=2.4: wood(WOOD, s, a, 3, i)
    for d in (-1, 1):
        x = 7 * d
        m.cube("rock", "rocker", (x - .8, .4, -5), (x + .8, 2, 5), W("r", 2, 2.8))
        m.cube("rock", "rocker_f", (x - .75, .4, -11), (x + .75, 2, -4.6), W("rf", 2, 2.6), rot=("x", 22.5), origin=(x, 1.2, -5))
        m.cube("rock", "rocker_b", (x - .75, .4, 4.6), (x + .75, 2, 12), W("rb", 2, 2.6), rot=("x", -22.5), origin=(x, 1.2, 5))
        m.cube("rock", "leg_f", (x - .9, 1.6, -6), (x + .9, 14.4, -4.2), W("lf")); m.cube("rock", "leg_b", (x - .9, 1.6, 4), (x + .9, 9, 5.8), W("lb"))
        m.cube("rock", "arm", (x - 1.3, 14, -7.4), (x + 1.3, 15.6, 6.4), W("a", 2, 3)); m.cube("rock", "arm_end", (x - 1.6, 13.4, -8), (x + 1.6, 16, -6), W("ae", 2, 3.2))
        m.cube("rock", "post", (x - .9, 8, 5), (x + .9, 29, 6.8), W("p"), rot=("x", 22.5), origin=(x, 9, 5.8)); m.cube("rock", "knob", (x - 1.3, 28.6, 4.6), (x + 1.3, 31, 7.2), metal(GOLD, 2.4), rot=("x", 22.5), origin=(x, 9, 5.8))
        m.cube("rock", "spindle", (x - .5, 10, -.6), (x + .5, 14.2, .6), W("s"))
    m.cube("rock", "stretcher", (-6.4, 4.6, -5.6), (6.4, 5.8, -4.6), W("st", 0))
    m.cube("rock", "seat", (-8, 8, -6.8), (8, 9.8, 6.6), W("se", 0, 2.8))
    plaid = lambda f, p, u, v, w, hh: pick(CREAM, 3.4) if u % 8 == 0 or v % 8 == 0 else pick(GREEN, 1.6 if u % 8 in (4, 5) and v % 8 in (4, 5) else 2.4) if u % 8 in (4, 5) or v % 8 in (4, 5) else pick(RED, 2.5 - .5 * v / hh)
    m.cube("rock", "cushion", (-6.6, 9.6, -6), (6.6, 12, 5.6), plaid)
    for i in range(5): m.cube("rock", "slat", (-5.7 + i * 2.6, 10, 5.4), (-4.7 + i * 2.6, 26, 6.4), W(f"sl{i}"), rot=("x", 22.5), origin=(0, 9, 5.8))
    m.cube("rock", "crest", (-7.6, 24.4, 5), (7.6, 29, 6.8), art(["...g...g...", "..ggg.ggg..", ".ggggggggg.", "..ggggggg..", "...ggggg...", "....ggg....", ".....g....."], {"g": pick(RED, 3)}, W("cr", 0, 2.8), center=True), rot=("x", 22.5), origin=(0, 9, 5.8))
    knit = lambda f, p, u, v, w, hh: CLEAR if f in ("north", "south") and v >= hh - 3 and u % 3 == 1 else pick(SNOW, 3) if v % 9 in (3, 4) and (u + v) % 4 < 2 else pick(BLUE, 2.4 + ((u + v) % 3 == 0) * .7)
    m.cube("rock", "throw_back", (-1.4, 14, 7), (6.8, 30.4, 7.7), knit, rot=("x", 22.5), origin=(0, 9, 5.8)); m.cube("rock", "throw_top", (-1.4, 28.8, 4.3), (6.8, 30.6, 7.6), knit, rot=("x", 22.5), origin=(0, 9, 5.8)); m.cube("rock", "throw_front", (-1.4, 20, 4.2), (6.8, 30, 4.8), knit, rot=("x", 22.5), origin=(0, 9, 5.8))
    m.cube("rock", "book", (-5.4, 12, -4), (-1, 13.2, .6), lambda f, p, u, v, w, hh: pick(CREAM, 3) if f in ("north", "east") and v == 1 else pick(GREEN, 2.6) if not (f == "up" and 2 < u < w - 3 and v in (3, 4)) else pick(GOLD, 3), rot=("y", 22.5))
    c = Clip(m, "rock", 2.4, True)
    c.sway("rock", rot=(7, 0, 0), pos=None); c.sway("rock", pos=(0, 0, .9))
    return done(m, c)


# ================================================================ 6 candy cane lamp
@piece("Candy Cane Lamp", "Đèn Kẹo Gậy", solids=[(0, 0, 0)], light=(0, 2, 0, 14), action="light", hit=[(0, 0, 0, 1.02, 2.8)])
def lamp():
    m = Kit("xmas_lamp", density=2)
    m.bone("base", (0, 0, 0))
    cane = lambda f, p, u, v, w, hh: (pick(RED, 2.8 - (u == w - 1)) if int((p[1] + (u if f in VERT else 0) * .5) // 2.6) % 2 else pick(SNOW, 3.4 - (u == w - 1)))
    m.drum("base", "foot", (0, 0), 6.4, 0, 2.2, by_face(metal(IRON, 2), up=flat(SNOW, 3))); m.drum("base", "mound", (0, 0), 4.8, 2, 3.6, soft(SNOW, 3)); m.drum("base", "socket", (0, 0), 2.8, 3, 6, metal(GOLD, 2.2))
    m.bevel("base", "post", (-1.8, 5, -1.8), (1.8, 34, 1.8), .8, cane)
    # crook: blocks on a half circle, 22.5 degrees apart, going to -x... the lantern hangs on the free end
    R, cx, cy = 6, 6, 34
    for i in range(9):
        a = 180 - i * 22.5                                   # angle on the circle, from the post over the top
        q = math.floor(a / 90 + .5); rest = a - 90 * q
        x, y = [(R, 0), (0, R), (-R, 0)][q]
        s = (1.62, 1.5) if q != 1 else (1.5, 1.62)
        col = RED if i % 2 else SNOW
        m.cube("base", f"crook_{i}", (cx + x - (1.62 if q != 1 else 1.45), cy + y - (1.45 if q != 1 else 1.62), -1.62 - .01 * (i % 2)), (cx + x + (1.62 if q != 1 else 1.45), cy + y + (1.45 if q != 1 else 1.62), 1.62 + .01 * (i % 2)), flat(col, 2.8 if i % 2 else 3.4), rot=("z", rest) if rest else None, origin=(cx, cy, 0))
    m.cube("base", "crook_end", (cx + R - 1.7, 31.4, -1.7), (cx + R + 1.7, 33.4, 1.7), metal(GOLD, 2.6))
    bow(m, "base", (0, 25, -2.2), 1.5, GREEN)
    m.cube("base", "holly", (-1.2, 26.4, -3.4), (1.2, 28, -2), lambda f, p, u, v, w, hh: pick(RED, 4 if (u + v) % 4 == 0 else 2.6))
    m.bone("lantern", (cx + R, 31.4, 0), "base")
    x = cx + R
    m.cube("lantern", "chain", (x - .3, 28.6, -.3), (x + .3, 31.6, .3), metal(IRON, 3)); m.skirt("lantern", "roof", (x, 0), 28.8, 26.6, (1, 1), metal(IRON, 2.6), angle=45, inner=flat(IRON, 0)); m.cube("lantern", "roof_top", (x - 1.2, 28.4, -1.2), (x + 1.2, 29.4, 1.2), metal(GOLD, 3))
    def cage(f, p, u, v, w, hh): return pick(IRON, 2.6 if u == 0 or v == 0 else 1.6) if u in (0, w - 1) or v in (0, hh - 1) or f in ("up", "down") or u == w // 2 and v % 6 == 0 else CLEAR
    m.cube("lantern", "cage", (x - 2.4, 20.6, -2.4), (x + 2.4, 26.8, 2.4), cage); m.cube("lantern", "cage_foot", (x - 2.8, 19.8, -2.8), (x + 2.8, 20.8, 2.8), metal(IRON, 2.4)); m.skirt("lantern", "snow", (x, 0), 29.1, 27.6, (1, 1), snow("ls", .7), angle=45)
    m.bone("glow", (x, 23.6, 0), "lantern"); m.cube("glow", "glow", (x - 2, 20.8, -2), (x + 2, 26.4, 2), lambda f, p, u, v, w, hh: pick(FIRE, 4.4 - 2.2 * math.hypot((u + .5) / w - .5, (v + .5) / hh - .55) * 1.6), glow=True)
    c = Clip(m, "idle", 3, True)
    c.sway("lantern", rot=(3, 0, 7), cycles=1); flicker(c, "glow", 3, 10)
    return done(m, c)


# ================================================================ 7 snow globe
FLAKES = 20


def globe_snow(m, bone, frame, n=16, storm=False):
    """Falling flakes on two crossed sheets inside the glass; every column closes after n frames."""
    for i, (axis, off) in enumerate((("z", -.6), ("x", .6))):
        def paint(f, p, u, v, w, hh, i=i):
            a = (p[0] if axis == "z" else p[2])
            if math.hypot(a, p[1] - 12.4, off) > 6.2: return CLEAR
            for k in range(FLAKES):
                s = 1 + (k % 2) * (2 if storm else 1)
                x = (h("fx", i, k) * w + (2 if storm else 1) * math.sin(2 * math.pi * (frame / n + h("fp", i, k)))) % w
                y = (h("fy", i, k) + s * frame / n) % 1 * hh
                if abs(u + .5 - x) < .8 and abs(v + .5 - y) < .8: return pick(SNOW, 4 if k % 3 else 3)
            return CLEAR
        lo, hi = ((-6.4, 6, off), (6.4, 18.8, off)) if axis == "z" else ((off, 6, -6.4), (off, 18.8, 6.4))
        m.plane(bone, "flakes", lo, hi, paint)


@piece("Snow Globe", "Quả Cầu Tuyết", solids=[(0, 0, 0)], action="shake", hit=[(0, 0, 0, 1.02, 1.3)], light=None)
def globe():
    m = Kit("xmas_globe", density=2)
    m.bone("base", (0, 0, 0))
    for d in (-1, 1):
        for e in (-1, 1): m.cube("base", "foot", (d * 5.4 - 1, 0, e * 5.4 - 1), (d * 5.4 + 1, 1.4, e * 5.4 + 1), metal(GOLD, 2.4), rot=None)
    m.drum("base", "plinth", (0, 0), 7.6, 1, 3.4, wood(WOOD, "pl", 0, 3, 2.4)); m.drum("base", "plinth_top", (0, 0), 6.4, 3.2, 5.4, wood(WOOD, "pt", 0, 3, 3)); m.ring("base", "band", (0, 0), 6.5, .7, 4.8, 5.8, metal(GOLD, 2.8))
    m.cube("base", "plate", (-3.4, 1.4, -8), (3.4, 3.2, -7.4), art(["k.k.k.k.k.k"], {"k": pick(WOOD, 0)}, metal(GOLD, 2.8), center=True))
    m.drum("base", "ground", (0, 0), 5.4, 5.4, 7, soft(SNOW, 3.2)); m.drum("base", "hill", (-2.4, 1.6), 2.6, 6.8, 8, soft(SNOW, 3.4))
    # cottage
    def wall(f, p, u, v, w, hh): return pick(FIRE, 3.4) if f in ("north", "south") and 2 <= v <= 4 and 1 <= u <= 2 else pick(WOOD, 0) if f == "north" and v >= 2 and 4 <= u <= 6 else pick(LIGHTWOOD, 1.6 if v % 3 == 2 else 2.8)
    m.cube("base", "cottage", (-.6, 6.8, -2.2), (3.8, 10.4, 2), wall)
    for d in (-1, 1): m.cube("base", "roof", (1.6 - .2, 12.2, -2.9), (1.6 + 3.9, 13.1, 2.7), by_face(flat(RED, 2), up=soft(SNOW, 3.4)), rot=("z", -45), origin=(1.6, 13, 0)) if d > 0 else m.cube("base", "roof", (1.6 - 3.9, 12.2, -2.92), (1.6 + .2, 13.1, 2.72), by_face(flat(RED, 2), up=soft(SNOW, 3.4)), rot=("z", 45), origin=(1.6, 13, 0))
    m.cube("base", "gable", (.4, 10.2, -2), (2.8, 11.8, 1.8), flat(LIGHTWOOD, 2.6)); m.cube("base", "chimney", (2.8, 11, .2), (3.9, 14, 1.3), flat(BRICK, 2.6))
    for x, z, t in ((-3, -1.4, 6), (-2.6, 2.6, 7.4)):
        for a in (0, 1): m.skirt("base", "fir", (x, z), 7 + t - a * 1.8, 7 + t - 3.4 - a * 2.4, (.1, .1), needles("fir", 2.4), angle=22.5, inner=flat(GREEN, .6))
    m.bone("snowfall", (0, 12.4, 0), "base"); globe_snow(m, "snowfall", 0)
    m.bone("glass", (0, 12.4, 0), "base")
    def wall_(f, p, u, v, w, hh):
        """Only a shine and a few edge pixels are painted; the rest is open."""
        if f == "north" and p[0] > 0 and u in (2, 3, 5) and (3 < v < 13 if u < 5 else 5 < v < 10): return pick(GLASS, 3)
        return pick(GLASS, 1.6) if u == 0 and v % 5 < 3 and f in ("east", "south", "west") else CLEAR
    def dome(f, p, u, v, w, hh):
        if v == hh - 1 or v == 0: return pick(GLASS, 2)
        return pick(GLASS, 3) if f == "north" and w * .3 < u < w * .3 + 2 and v > 1 else CLEAR
    R = 6.8
    m.drum("glass", "wall", (0, 0), R, 5.8, 15.4, wall_, caps=False)
    m.cone("glass", "dome_low", (0, 0), 17.8, 15.4, R - 2.4 * math.tan(math.radians(45)), dome, angle=45)
    m.cone("glass", "dome_high", (0, 0), 18.8, 17.8, R - 2.4 - 1 * math.tan(math.radians(67.5)), lambda f, p, u, v, w, hh: dome(f, p, u, v, w, hh), angle=67.5)
    m.plane("glass", "cap", (-2, 18.8, -2), (2, 18.8, 2), disc(lambda f, p, u, v, w, hh: pick(GLASS, 3 if u + v < 7 else 2), (0, 0, 0), 2.1))
    c = Clip(m, "idle", 4, True)
    c.rot("snowfall", (0, (0, 0, 0))); c.sway("snowfall", pos=(0, .5, 0), rot=(0, 22, 0), cycles=1)
    return done(m, c)


# ================================================================ 8 toy train
TR = 18.5


@piece("Toy Train", "Tàu Hỏa Đồ Chơi", solids=[], action="train", hit=[(x, 0, z, 1.0, .55) for x in (-1, 0, 1) for z in (-1, 0, 1) if (x, z) != (0, 0)], light=None)
def train():
    m = Kit("xmas_train", density=2)
    m.bone("base", (0, 0, 0))
    m.bone("track", (0, 0, 0), "base")
    # sleepers and rails: 16 pieces on a circle
    m.ring("track", "rail_out", (0, 0), TR + 2, .7, .9, 1.7, metal(IRON, 3), sides=16); m.ring("track", "rail_in", (0, 0), TR - 2, .7, .9, 1.7, metal(IRON, 3), sides=16)
    for i in range(32):
        a = i * 11.25
        q = math.floor(a / 90 + .5); rest = a - 90 * q
        x, z = [(0, 1), (1, 0), (0, -1), (-1, 0)][q % 4]
        lo, hi = ((x * TR - 1, 0, z * TR - 3.6), (x * TR + 1, 1, z * TR + 3.6)) if x == 0 else ((x * TR - 3.6, 0, z * TR - 1), (x * TR + 3.6, 1, z * TR + 1))
        m.cube("track", "sleeper", lo, hi, wood(WOOD, f"sp{i % 4}", 2 if x == 0 else 0, 3, 2.2), rot=("y", rest) if rest else None, origin=(0, .5, 0))
    m.bone("train", (0, 0, 0), "base")
    def car(name, deg):
        """Bone turned around the ring's centre; the car itself stands at -z and drives towards -x."""
        b = m.bone(name, (0, 0, 0), "train", rot=(0, deg, 0)); return b
    Z = -TR
    def wheels(b, xs, r=1.5):
        for x in xs:
            for d in (-1, 1): m.drum(b, "wheel", (x, 1.7 + r - .1), r, Z + d * 2 - .5, Z + d * 2 + .5, lambda f, p, u, v, w, hh: pick(GOLD, 3) if f in ("north", "south") and (abs(u + .5 - w / 2) < 1 or abs(v + .5 - hh / 2) < 1) else pick(RED, 2), axis=2)
    b = car("loco", 0)
    m.cube(b, "frame", (-6, 3, Z - 2.4), (5.4, 4.2, Z + 2.4), metal(IRON, 2)); wheels(b, (-3.6, 0, 3.4))
    m.drum(b, "boiler", (6.2, Z), 2.3, -5.6, 1.6, lambda f, p, u, v, w, hh: pick(GOLD, 3) if f in VERT + ("up", "down") and f not in ("east", "west") and (u if w > hh else v) % 6 == 1 else pick(GREEN, 2.6 - (v > hh / 2) * .8), axis=0)
    m.cube(b, "boiler_face", (-6.1, 4.6, Z - 1.6), (-5.4, 7.8, Z + 1.6), metal(GOLD, 2.6)); m.cube(b, "headlight", (-7, 6.2, Z - .9), (-6, 8, Z + .9), flat(FIRE, 4), glow=True)
    m.cube(b, "chimney", (-4.4, 8, Z - .9), (-2.6, 10.8, Z + .9), metal(IRON, 2)); m.cube(b, "chimney_top", (-4.9, 10.6, Z - 1.4), (-2.1, 11.8, Z + 1.4), metal(GOLD, 2.8)); m.cube(b, "dome", (-1.2, 8, Z - .8), (.4, 9.4, Z + .8), metal(GOLD, 3))
    m.cube(b, "cab", (1.6, 4.2, Z - 2.6), (5.6, 10.6, Z + 2.6), lambda f, p, u, v, w, hh: pick(FIRE, 3.6) if f in VERT and 2 <= v <= 5 and 2 <= u <= w - 3 else pick(RED, 2.6 - v / hh)); m.cube(b, "cab_roof", (1, 10.4, Z - 3.2), (6.2, 11.6, Z + 3.2), by_face(flat(GOLD, 2.4), up=soft(SNOW, 3.4)))
    m.cube(b, "cowcatcher", (-7.6, 1.8, Z - 2.2), (-5.4, 3.6, Z + 2.2), metal(RED, 2.4), rot=("z", 22.5))
    b = car("wagon_1", -36)
    m.cube(b, "bed", (-5, 3, Z - 2.6), (5, 4.2, Z + 2.6), wood(WOOD, "bd", 0, 3, 2)); wheels(b, (-3, 3), 1.3); m.cube(b, "side", (-5, 4, Z - 2.6), (5, 6.6, Z + 2.6), edged(cloth(RED, "ws", 2.6), GOLD, 3, 1, ("top", "bottom")))
    gift(m, b, "g1", (-4.2, 6, Z - 2), (-.6, 9.8, Z + 2), GREEN, GOLD); gift(m, b, "g2", (.4, 6, Z - 1.8), (4, 8.8, Z + 1.8), BLUE, SNOW)
    b = car("wagon_2", -70)
    m.cube(b, "bed", (-5, 3, Z - 2.6), (5, 4.2, Z + 2.6), wood(WOOD, "be", 0, 3, 2)); wheels(b, (-3, 3), 1.3); m.cube(b, "side", (-5, 4, Z - 2.6), (5, 6, Z + 2.6), edged(cloth(GREEN, "wg", 2.6), GOLD, 3, 1, ("top", "bottom")))
    for i, (dx, dz) in enumerate(((-3, -1), (0, .8), (3, -1), (-1.4, .4), (1.6, .8))): m.cube(b, "coal_snow", (dx - 1.6, 5.4, Z + dz - 1.4), (dx + 1.6, 7.6 + (i % 2) * 1.4, Z + dz + 1.4), soft(SNOW, 3, i), rot=("y", 22.5 * (i % 3 - 1)) if i % 3 != 1 else None)
    m.skirt(b, "mini_tree", (0, Z), 14, 8.4, (.1, .1), needles("mt", 2.6), angle=22.5, inner=flat(GREEN, .6))
    for a, d_ in (("coupling_1", -20), ("coupling_2", -54)): b = car(a, d_); m.cube(b, "coupling", (-2.4, 3.2, Z - .4), (2.4, 4, Z + .4), metal(IRON, 3))
    for i in range(3):
        m.bone(f"smoke_{i + 1}", (-3.5, 12, Z), "loco"); s = 1.2 + .3 * i
        m.cube(f"smoke_{i + 1}", "smoke", (-3.5 - s, 12 - s, Z - s), (-3.5 + s, 12 + s, Z + s), soft(SNOW, 3)); m.cube(f"smoke_{i + 1}", "smoke_b", (-3.5 - s * .8, 12 - s * 1.2, Z - s * .8), (-3.5 + s * .8, 12 + s * 1.2, Z + s * .8), soft(SNOW, 3.4), rot=("y", 45))
    c = Clip(m, "drive", 6, True)
    c.spin("train", 1)
    for b in ("loco", "wagon_1", "wagon_2"): c.sway(b, pos=(0, .1, 0), cycles=12, phase=h(b))
    for i in range(3):
        ks, ss = [(0, (0, 0, 0))], [(0, 0)]
        for k in range(5):
            t0 = .1 + i * .4 + k * 1.2
            if t0 + 1 > 6: break
            ks += [(t0, (0, 0, 0), "hold"), (t0 + .9, (6, 6, -2), "out"), (t0 + 1, (0, 0, 0), "hold")]; ss += [(t0, .4, "hold"), (t0 + .5, 1.3), (t0 + .9, 0), (t0 + 1, 0)]
        c.pos(f"smoke_{i + 1}", *ks, (6, (0, 0, 0), "hold")); c.scale(f"smoke_{i + 1}", *ss, (6, 0))
    return done(m, c)


# ================================================================ 9 wreath
@piece("Christmas Wreath", "Vòng Nguyệt Quế Noel", solids=[], action="bells", wall=True, hit=[(0, .1, .3, .8, .8)], light=None)
def wreath():
    m = Kit("xmas_wreath", density=2)
    m.bone("base", (0, 8, 7))
    m.ring("base", "pine", (0, 8), 6.2, 3.6, 4.6, 7.8, needles("wr", 2.4), axis=2, sides=16)
    m.ring("base", "pine_front", (0, 8), 6.2, 2, 3.8, 4.8, needles("wf", 3), axis=2, sides=8)
    def sprig(f, p, u, v, w, hh):
        x, y = p[0], p[1] - 8
        d, a = math.hypot(x, y), math.atan2(y, x)
        k = (a * 16 / math.pi + d * .7) % 1
        return pick(GREEN, 2.6 if k < .4 else 1.6) if 3.4 < d < 9.4 + 1.6 * abs(math.sin(a * 11)) and (d < 8 or k < .55) and (d > 4.4 or k < .5) else CLEAR
    m.plane("base", "needles_back", (-11, -3, 6.6), (11, 19, 6.6), sprig); m.plane("base", "needles_front", (-10.6, -2.6, 4.3), (10.6, 18.6, 4.3), lambda f, p, u, v, w, hh: sprig(f, p, u, v, w, hh) if math.hypot(p[0], p[1] - 8) < 9.2 else CLEAR)
    for i, a in enumerate((20, 62, 110, 150, 205, 335)):
        x, y = 6.2 * math.cos(math.radians(a)), 8 + 6.2 * math.sin(math.radians(a))
        r = RED if i % 2 == 0 else GOLD
        m.cube("base", "berry", (x - 1.1, y - 1.1, 2.6), (x + 1.1, y + 1.1, 4.8), lambda f, p, u, v, w, hh, r=r: pick(r, 4 if (u, v) == (1, 1) and f == "north" else 2.8 - (v > hh / 2)))
        if i % 2 == 0: m.cube("base", "berry_2", (x + .6, y + .4, 3), (x + 2, y + 1.8, 4.6), flat(RED, 3))
    m.bone("bow", (0, 2, 3), "base"); bow(m, "bow", (0, 1.9, 3), 1.7, RED)
    for d, nm in SIDES:
        x = 1.9 * d
        m.bone(f"bell_{nm}", (x, 1.4, 2.4), "base")
        m.skirt(f"bell_{nm}", "bell", (x, 2.4), .6, -2, (.7, .7), metal(GOLD, 2.6), angle=22.5, inner=flat(GOLD, .4)); m.cube(f"bell_{nm}", "bell_top", (x - .8, .4, 1.6), (x + .8, 1.4, 3.2), metal(GOLD, 3)); m.cube(f"bell_{nm}", "clapper", (x - .4, -2.8, 2), (x + .4, -1.6, 2.8), flat(IRON, 2))
    c = Clip(m, "idle", 3, True)
    c.sway("bell_r", rot=(0, 0, 9), cycles=2); c.sway("bell_l", rot=(0, 0, 9), cycles=2, phase=.15); c.sway("bow", rot=(1, 0, 2), cycles=1)
    return done(m, c)


# ================================================================ 10 feast table
CANDLES = ((-12.4, 0, 6.4), (0, 6.6, 7.4), (12.4, 0, 6.4))      # x, z, height


@piece("Feast Table", "Bàn Tiệc Giáng Sinh", solids=[(x, 0, 0) for x in (-1, 0, 1)], light=(0, 1, 0, 12), action="light", hit=[(x, 0, 0, 1.04, 1.5) for x in (-1, 0, 1)])
def table():
    m = Kit("xmas_table", density=2)
    m.bone("base", (0, 0, 0))
    m.cube("base", "top", (-24, 12.4, -9), (24, 14.4, 9), wood(WOOD, "top", 0, 3.6, 2.8)); m.cube("base", "rail_f", (-21, 10.4, -7), (21, 12.6, -6), wood(WOOD, "rf", 0, 3, 1.6), skip=("up",)); m.cube("base", "rail_b", (-21, 10.4, 6), (21, 12.6, 7), wood(WOOD, "rb", 0, 3, 1.6), skip=("up",))
    for d in (-1, 1):
        for e in (-1, 1): m.cube("base", "leg", (d * 20 - 1.4, 1.6, e * 6 - 1.4), (d * 20 + 1.4, 12.6, e * 6 + 1.4), wood(WOOD, f"l{d}{e}", 1, 3, 2.2)); m.cube("base", "leg_foot", (d * 20 - 1.9, 0, e * 6 - 1.9), (d * 20 + 1.9, 2, e * 6 + 1.9), metal(GOLD, 1.8)); m.cube("base", "leg_ring", (d * 20 - 1.8, 9, e * 6 - 1.8), (d * 20 + 1.8, 10.2, e * 6 + 1.8), wood(WOOD, "lr", 0, 3, 3))
        m.cube("base", "leg_bar", (d * 20 - .7, 3.4, -5), (d * 20 + .7, 4.8, 5), wood(WOOD, "lb", 2, 3, 2))
    m.cube("base", "long_bar", (-20, 3.6, -.7), (20, 4.8, .7), wood(WOOD, "lo", 0, 3, 2))
    star = art(["..g..", "g.g.g", ".ggg.", "g.g.g", "..g.."], {"g": pick(GOLD, 3)}, center=True)
    def runner(f, p, u, v, w, hh):
        if v in (0, hh - 1) or v in (2, hh - 3) and u % 2: return pick(GOLD, 3)
        return pick(CREAM, 3.4) if (u % 14 - 7) ** 2 + (v - hh / 2) ** 2 < 5 and (u + v) % 2 == 0 else pick(RED, 2.7)
    m.cube("base", "runner", (-24.3, 14.4, -4.6), (24.3, 14.8, 4.6), runner)
    for d in (-1, 1): x = d * 24.3; m.cube("base", "runner_end", (min(x, x - d * .4), 7.6, -4.6), (max(x, x - d * .4), 14.8, 4.6), lambda f, p, u, v, w, hh: CLEAR if f in ("east", "west") and v >= hh - 2 and u % 2 else pick(GOLD, 3) if hh - 5 <= v <= hh - 4 else pick(RED, 2.7 - 1.2 * v / hh))
    T = 14.8
    # roast on a silver dish
    m.drum("base", "dish", (0, 0), 4.6, T, T + .7, metal(IRON, 4)); roast = lambda f, p, u, v, w, hh: pick(LIGHTWOOD, 2.4 + (.9 if v < 2 and f in VERT or f == "up" and (u + v) % 7 == 0 else 0) - 1.3 * v / hh * (f in VERT))
    m.bevel("base", "roast", (-3.4, T + .6, -2.8), (3.2, T + 5, 2.8), 1.2, roast, axis=0)
    for d in (-1, 1): m.cube("base", "drumstick", (2, T + 1.2, d * 2.4 - .9), (5.4, T + 3.2, d * 2.4 + .9), roast, rot=("z", 22.5)); m.cube("base", "bone", (5, T + 1.8, d * 2.4 - .4), (7, T + 2.6, d * 2.4 + .4), flat(CREAM, 4), rot=("z", 22.5), origin=(3.7, T + 2.2, d * 2.4)); m.cube("base", "wing", (-2.4, T + 1.4, d * 3 - .6), (.8, T + 3.4, d * 3 + .6), roast)
    for i, (x, z) in enumerate(((-4, -3), (-4.4, 2), (-1, 3.8), (3, -3.8), (0, -4))): m.cube("base", "sprout", (x - .8, T + .5, z - .8), (x + .8, T + 1.9, z + .8), flat(GREEN if i % 2 else RED, 3))
    # pudding, pie, gingerbread house, bottle, bowl
    m.drum("base", "plate_p", (8, -.4), 2.8, T, T + .5, flat(CREAM, 3.6)); m.drum("base", "pudding", (8, -.4), 2.2, T + .5, T + 2.8, lambda f, p, u, v, w, hh: pick(WOOD, 1 + (h("pu", f, u, v // 2) > .75) * 1.6)); m.drum("base", "icing", (8, -.4), 2.35, T + 2.4, T + 3.5, snow("ic", .7)); m.cube("base", "holly", (7.4, T + 3.4, -1), (8.6, T + 4.4, .2), flat(RED, 3)); m.plane("base", "holly_leaf", (5.8, T + 3.6, -.4), (10.2, T + 5, -.4), art(["..gg...gg", ".ggg.ggg.", "..ggggg.."], {"g": pick(GREEN, 3)}))
    m.drum("base", "pie_tin", (-8, .4), 2.9, T, T + 1.4, metal(IRON, 3)); m.drum("base", "pie", (-8, .4), 2.7, T + 1.2, T + 2.2, lambda f, p, u, v, w, hh: pick(LIGHTWOOD, 3.4 if (u + v) % 4 < 2 else 0) if f == "up" and (u + v) % 4 < 2 or f != "up" else pick(LIGHTWOOD, 3.4) if (u - v) % 4 < 2 else pick(RED, 1.4))
    ginger = lambda f, p, u, v, w, hh: pick(CREAM, 4) if f in VERT and (v == hh - 1 or u in (0, w - 1)) else pick(FIRE, 3) if f in VERT and v in (2, 3) and u in (2, 3) else pick(LIGHTWOOD, 2)
    m.cube("base", "ginger", (15.4, T, 1.4), (20.4, T + 3.6, 6.4), ginger)
    for d in (-1, 1): lo, hi = sorted((17.9, 17.9 + d * 4.4)); m.cube("base", "ginger_roof", (lo, T + 5.6, 1), (hi, T + 6.4, 6.8), by_face(flat(CREAM, 3), up=art(["r.g.r.g.r.g"] + ["..........."] * 2 + [".g.r.g.r.g."] + ["..........."] * 2 + ["r.g.r.g.r.g"], {"r": pick(RED, 3), "g": pick(GREEN, 3)}, flat(CREAM, 3.4)), down=flat(LIGHTWOOD, 1)), rot=("z", -45 * d), origin=(17.9, T + 6.2, 4))
    m.cube("base", "bottle", (-19.6, T, 3), (-17, T + 5, 5.6), lambda f, p, u, v, w, hh: pick(CREAM, 3) if f in VERT and 3 <= v <= 7 else pick(GREEN, 1.4 + (u == 1) * 1.6)); m.cube("base", "bottle_neck", (-18.9, T + 5, 3.7), (-17.7, T + 8.4, 4.9), lambda f, p, u, v, w, hh: pick(GOLD, 3) if v < 3 else pick(GREEN, 1.6))
    m.drum("base", "bowl", (18.4, -4.6), 2.6, T, T + 2, lambda f, p, u, v, w, hh: pick(BLUE, 3.4 if v % 3 == 0 else 2.4))
    for x, z, r in ((17.4, -5.4, RED), (19.4, -5, RED), (18.6, -3.4, GOLD), (18.4, -4.6, FIRE)): m.cube("base", "fruit", (x - 1, T + 1.4, z - 1), (x + 1, T + 3.3 + (r is FIRE) * .9, z + 1), lambda f, p, u, v, w, hh, r=r: pick(r, 4 if (u, v) == (1, 1) else (1.6 if r is FIRE else 2.8) - (v > 2)))
    for x, z in ((-16, -6.4), (-5.6, -6.6), (5.6, -6.6), (-13, 6.6), (6.6, 6.6)):
        m.drum("base", "plate", (x, z), 2.1, T - .3, T + .2, lambda f, p, u, v, w, hh, x=x, z=z: pick(RED, 2.6) if f == "up" and 1.2 < math.hypot(p[0] - x, p[2] - z) < 1.7 else pick(CREAM, 4)); m.cube("base", "napkin", (x + 2.4, T - .35, z - 1), (x + 3.8, T, z + 1), flat(GREEN, 2.6)); m.cube("base", "goblet", (x - 3.6, T - .3, z - .6), (x - 2.4, T + 2.4, z + .6), lambda f, p, u, v, w, hh: pick(GOLD, 3.4 if u == 0 else 2.4) if v < 3 or v == hh - 1 else CLEAR if u in (0, w - 1) else pick(GOLD, 2))
    for x, z, t in CANDLES: m.drum("base", "stick_foot", (x, z), 1.7, T, T + .8, metal(GOLD, 2.6)); m.cube("base", "stick", (x - .5, T + .6, z - .5), (x + .5, T + 2.4, z + .5), metal(GOLD, 3)); candle(m, "base", (x, T + 2.2, z), t, .75, RED if x else CREAM)
    m.bone("flames", (0, T + 8, 0), "base")
    for i, (x, z, t) in enumerate(CANDLES): b = m.bone(f"flame_{i + 1}", (x, T + 2.4 + t, z), "flames"); m.cross(b, "flame", (x, z), 1.5, T + 2.5 + t, T + 6.8 + t, flame(FIRE), glow=True)
    for i in range(3): m.bone(f"steam_{i + 1}", (-1.6 + i * 1.6, T + 5, 0)); m.cube(f"steam_{i + 1}", "steam", (-2.1 + i * 1.6, T + 4.5, -.5), (-1.1 + i * 1.6, T + 5.5, .5), flat(SNOW, 3))
    c = Clip(m, "idle", 3, True)
    for i in range(3):
        flicker(c, f"flame_{i + 1}", i + 7, 11 + i); t0 = .1 + i * .9
        c.pos(f"steam_{i + 1}", (0, (0, 0, 0)), (t0, (0, 0, 0), "hold"), (t0 + .9, (1 - i, 6, 0)), (3, (0, 0, 0), "hold")); c.scale(f"steam_{i + 1}", (0, 0), (t0, .5, "hold"), (t0 + .4, 1.2), (t0 + .9, 0), (3, 0))
    return done(m, c)


# ================================================================ 11 nutcracker
@piece("Nutcracker", "Tượng Kẹp Hạt Dẻ", solids=[(0, 0, 0), (0, 1, 0)], action="crack", hit=[(0, 0, 0, 1.02, 2.9)], light=None)
def nutcracker():
    m = Kit("xmas_nutcracker", density=2)
    m.bone("base", (0, 0, 0))
    m.bevel("base", "plinth", (-7.4, 0, -6.4), (7.4, 2.6, 6.4), 2, edged(cloth(GREEN, "pl", 2.4), GOLD, 3, 1, ("top",)))
    for d in (-1, 1):
        m.cube("base", "boot", (d * 2.9 - 2.1, 2.4, -3.4), (d * 2.9 + 2.1, 11, 2), lambda f, p, u, v, w, hh: pick(GOLD, 3) if v < 2 else pick(INK, 1.2 + (u == 1) * 1.4)); m.cube("base", "boot_toe", (d * 2.9 - 2.1, 2.4, -5), (d * 2.9 + 2.1, 5, -3), soft(INK, 1.6)); m.cube("base", "leg", (d * 2.9 - 1.8, 10.8, -2.4), (d * 2.9 + 1.8, 17, 1.6), lambda f, p, u, v, w, hh: pick(GOLD, 3) if f in ("east", "west") and abs(u + .5 - w / 2) < 1 else pick(CREAM, 3.4 - v / hh))
    m.skirt("base", "coat_tail", (0, -.4), 19, 14.4, (4.8, 3), edged(cloth(RED, "ct", 2.5, .8), GOLD, 3, 1, ("bottom",)), inner=flat(RED, .6))
    def coat(f, p, u, v, w, hh):
        if f == "north":
            if abs(p[0]) < .6: return pick(GOLD, 3 if v % 4 < 2 else 1.4)
            if v % 4 == 1 and abs(p[0]) < 3.4: return pick(GOLD, 3)
        return cloth(RED, "co", 2.6, .8)(f, p, u, v, w, hh)
    m.bevel("base", "torso", (-5.6, 18, -4), (5.6, 28, 3.2), 1.4, coat); m.cube("base", "belt", (-5.9, 18.4, -4.4), (5.9, 20.2, 3.6), flat(INK, 1)); m.cube("base", "buckle", (-1.4, 18, -4.9), (1.4, 20.6, -4.2), metal(GOLD, 3)); m.cube("base", "collar", (-3.8, 27.4, -3.2), (3.8, 29, 2.6), flat(GOLD, 2.6))
    for d in (-1, 1):
        x = 7.6 * d
        m.cube("base", "epaulette", (x - 2.6, 26.6, -2.9), (x + 2.6, 28.6, 2.1), by_face(metal(GOLD, 2.6), up=flat(GOLD, 3))); m.cube("base", "epaulette_fringe", (x - 2.8, 24.6, -3.1), (x + 2.8, 26.8, 2.3), lambda f, p, u, v, w, hh: CLEAR if f in ("up", "down") or v > 1 and u % 2 else pick(GOLD, 3.4 - v * .5))
    m.cube("base", "arm_l", (-9.4, 16.6, -2.2), (-5.9, 27, 1.4), lambda f, p, u, v, w, hh: pick(GOLD, 3) if hh - 6 < v < hh - 3 else cloth(RED, "al", 2.5)(f, p, u, v, w, hh)); m.cube("base", "hand_l", (-9.2, 14.6, -2), (-6.2, 16.8, 1.2), soft(CREAM, 3.4))
    m.bone("arm", (7.6, 26, -.4), "base"); m.cube("arm", "arm_r", (5.9, 16.6, -2.2), (9.4, 27, 1.4), lambda f, p, u, v, w, hh: pick(GOLD, 3) if hh - 6 < v < hh - 3 else cloth(RED, "ar", 2.5)(f, p, u, v, w, hh)); m.cube("arm", "hand_r", (6.2, 14.6, -2), (9.2, 16.8, 1.2), soft(CREAM, 3.4))
    m.cube("arm", "staff", (7.1, 3, -3.4), (8.3, 36, -2.2), stripes(flat(RED, 2.6), flat(SNOW, 3), 3, 1)); m.cube("arm", "staff_ball", (6.2, 35.6, -4.3), (9.2, 38.6, -1.3), metal(GOLD, 3)); m.cube("arm", "staff_tip", (7.2, 38.4, -3.3), (8.2, 40.4, -2.3), metal(GOLD, 3.4))
    # head: hair, painted face, a jaw on a lever
    FACE = ["....................", ".kkkk..........kkkk.", "kkkkkk........kkkkkk", "....................", "..wwww........wwww..", "..wbbw........wbbw..", "..wbkw........wkbw..", "..wwww........wwww..", "....................", ".rrr............rrr.", ".rrr............rrr."]
    m.bevel("base", "head", (-5, 32, -4.6), (5, 39, 3.4), 1.4, soft(SKIN, 3)); m.cube("base", "head_back", (-5, 28.6, -1.6), (5, 32.2, 3.4), soft(SKIN, 2)); m.cube("base", "mouth_dark", (-3, 28.8, -3.4), (3, 32.2, -1.4), flat(INK, 0))
    m.plane("base", "face", (-5, 33, -4.64), (5, 38.5, -4.64), art(FACE, {"k": pick(INK, 1), "w": pick(SNOW, 4), "b": pick(BLUE, 2), "r": pick(RED, 4)}))
    m.cube("base", "nose", (-1, 33, -6.6), (1, 35.6, -4.4), soft(SKIN, 3.4)); m.cube("base", "teeth", (-2.6, 31.2, -4.9), (2.6, 32.4, -3), lambda f, p, u, v, w, hh: pick(SNOW, 4 if u % 3 else 1.4))
    hair = fringe(SNOW, "hr", 3.4, .35, 3)
    for d in (-1, 1):
        lo, hi = sorted((1 * d, 4.6 * d)); m.cube("base", "moustache", (lo, 31.8, -5.8), (hi, 33.2, -4.4), soft(SNOW, 3), rot=("z", 22.5 * d), origin=(1 * d, 32.8, -5)); lo, hi = sorted((4.6 * d, 6 * d)); m.cube("base", "hair", (lo, 29, -3), (hi, 38.4, 3.6), hair)
    m.cube("base", "hair_back", (-5.4, 28.4, 3), (5.4, 38.4, 4.6), hair)
    m.bone("jaw", (0, 31.4, -2), "base"); m.cube("jaw", "jaw", (-2.8, 28.6, -5), (2.8, 31.2, -1.6), lambda f, p, u, v, w, hh: pick(SNOW, 4 if u % 3 else 1.4) if f == "north" and v < 2 or f == "up" and v < 1 else pick(RED, .6) if f == "up" else soft(SKIN, 2.8)(f, p, u, v, w, hh)); m.cube("jaw", "beard", (-3.2, 23.4, -5.6), (3.2, 29.4, -4.4), fringe(SNOW, "bd", 3.6, .45, 3))
    # tall hat with a crown band
    m.bevel("base", "hat", (-5.4, 39, -5), (5.4, 45.4, 3.8), 1.6, cloth(BLUE, "hat", 2.2)); m.bevel("base", "hat_band", (-5.9, 38.4, -5.5), (5.9, 40.6, 4.3), 1.8, metal(GOLD, 2.6)); m.bevel("base", "hat_rim", (-5.9, 44.8, -5.5), (5.9, 46.4, 4.3), 1.8, metal(GOLD, 2.8)); m.cube("base", "hat_badge", (-1.6, 40.8, -5.9), (1.6, 44.4, -4.9), art(["..g..", "ggggg", ".ggg.", "gg.gg"], {"g": pick(GOLD, 4)}, flat(RED, 2.4), center=True))
    m.cross("base", "plume", (0, -3.4), 1.8, 44.4, 47.9, fringe(RED, "pm", 3, .4, 3, up=True))
    c = Clip(m, "bite", 4, True)
    c.pos("jaw", (0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.1, (0, -1.8, 0)), (1.25, (0, 0, 0), "in"), (1.4, (0, -1.8, 0)), (1.55, (0, 0, 0), "in"), (1.7, (0, -1.8, 0)), (1.85, (0, 0, 0), "in"), (4, (0, 0, 0)))
    c.pos("arm", (0, (0, 0, 0)), (2.4, (0, 0, 0)), (2.7, (0, 2.6, 0)), (2.85, (0, 0, 0), "in"), (3.1, (0, 2.6, 0)), (3.25, (0, 0, 0), "in"), (4, (0, 0, 0)))
    return done(m, c)


# ================================================================ 12 advent cupboard
GLYPH = {"0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"), "2": ("###", "..#", "###", "#..", "###"), "3": ("###", "..#", ".##", "..#", "###"), "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"), "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."), "8": ("###", "#.#", "###", "#.#", "###"), "9": ("###", "#.#", "###", "..#", "###")}
DOOR_ORDER = [7, 15, 3, 21, 11, 18, 1, 23, 9, 5, 13, 20, 2, 16, 8, 22, 12, 4, 19, 10, 14, 6, 17]


@piece("Advent Cupboard", "Tủ Lịch Mùa Vọng", solids=[(0, 0, 0), (0, 1, 0)], action="door", hit=[(0, 0, 0, 1.3, 2.9)], light=None)
def advent():
    m = Kit("xmas_advent", density=2)
    m.bone("base", (0, 0, 0))
    m.cube("base", "plinth", (-12.4, 0, -6.4), (12.4, 3, 8), edged(wood(WOOD, "pl", 0, 3, 2), GOLD, 2, 1, ("top",))); m.cube("base", "body", (-11.4, 3, -5), (11.4, 34, 8), wood(GREEN, "bo", 1, 4, 2))
    for d in (-1, 1): m.cube("base", "stile", (d * 11.4 - 1, 3, -6), (d * 11.4 + 1, 34, 8), wood(WOOD, "st", 1, 3, 2.6))
    m.cube("base", "shelf", (-12.6, 32.6, -6.6), (12.6, 34.4, 8), wood(WOOD, "sh", 0, 3, 3))
    # gable roof with snow and icicles
    for k in range(3): m.cube("base", "gable", (-9.6 + k * 3.2, 34.2 + k * 3, -4.6), (9.6 - k * 3.2, 37.4 + k * 3, 7.6), wood(GREEN, "ga", 1, 4, 2))
    for d in (-1, 1):
        lo, hi = sorted((-.6 * d, 19.4 * d)); m.cube("base", "roof", (lo, 45, -7.4), (hi, 46.6, 8), wood(RED, "ro", 2, 4, 2.2), rot=("z", -45 * d), origin=(0, 46, 0)); lo, hi = sorted((-.4 * d, 18.6 * d)); m.cube("base", "roof_snow", (lo, 46.5, -7.8), (hi, 47.9, 8.2), by_face(soft(SNOW, 3, d), north=snow("rs", .4)), rot=("z", -45 * d), origin=(0, 46, 0))
    m.plane("base", "icicles", (-12, 31, -6.7), (12, 33, -6.7), fringe(SNOW, "ice", 3.6, .8, 3)); m.cube("base", "round", (-3, 36, -5.6), (3, 42, -4.4), disc(lambda f, p, u, v, w, hh: pick(GOLD, 3) if math.hypot(p[0], p[1] - 39) > 2.3 else pick(FIRE, 4 if abs(p[0]) > .4 and abs(p[1] - 39) > .4 else 1), (0, 39, 0), 3.05, axis=2), skip=("up", "down", "east", "west", "south"))
    cols = (RED, CREAM, BLUE, GOLD)
    def door(n, r):
        s = str(n)
        ink = pick(CREAM, 4) if r in (RED, BLUE) else pick(RED, 1)
        rows = [" ".join(GLYPH[c][i] for c in s) for i in range(5)]
        base = lambda f, p, u, v, w, hh: pick(r, 3.4 if v == 0 or u == 0 else 1.6 if v == hh - 1 or u == w - 1 else 2.6)
        a = art([q.replace("#", "k") for q in rows], {"k": ink}, base, center=True)
        return lambda f, p, u, v, w, hh: pick(GOLD, 4) if u == w - 2 and v == hh - 2 and f == "north" else a(f, p, u, v, w, hh)
    i = 0
    for row in range(6):
        for col in range(4):
            x, y = -10.2 + col * 5.1, 28.2 - row * 4.7
            if row in (2, 3) and col in (1, 2): continue
            n = DOOR_ORDER[i]; i += 1
            m.cube("base", f"door_{n}", (x + .25, y, -5.6), (x + 4.85, y + 4.3, -4.8), door(n, cols[(row + col * 2 + (row // 2)) % 4]), skip=("south",))
    m.cube("base", "niche", (-4.8, 14.2, -5.3), (4.8, 23, -4.9), lambda f, p, u, v, w, hh: pick(SOOT, 1.4 - v / hh)); m.bone("treat", (0, 14.6, -5), "base"); gift(m, "treat", "treat", (-2.2, 14.5, -6.1), (2.2, 19, -5.2), RED, GOLD)
    m.bone("door", (-5, 18.6, -5.5), "base"); m.cube("door", "door_24", (-5, 14.1, -6.9), (5, 23.1, -6.1), lambda f, p, u, v, w, hh: art([" ".join(GLYPH[c][j // 2][k // 2] * 1 for c in "24" for k in range(6)).replace(" ", "").replace("#", "k")[:6] + ".." + "".join(GLYPH["4"][j // 2][k // 2] for k in range(6)).replace("#", "k") for j in range(10)], {"k": pick(GOLD, 4)}, edged(flat(RED, 2.6), GOLD, 3, 1), center=True)(f, p, u, v, w, hh))
    m.cube("door", "door_knob", (3, 18, -7.6), (4.2, 19.2, -6.8), metal(GOLD, 3))
    m.plane("base", "garland", (-12, 1.6, -6.7), (12, 7.4, -6.7), garland())
    c = Clip(m, "open", 4, True)
    c.rot("door", (0, (0, 0, 0)), (.8, (0, 0, 0)), (1.3, (0, 118, 0), "back"), (2.9, (0, 112, 0)), (3.2, (0, 0, 0), "in"), (3.3, (0, 7, 0)), (3.45, (0, 0, 0)), (4, (0, 0, 0)))
    c.pos("treat", (0, (0, 0, 0)), (1.2, (0, 0, 0)), (1.6, (0, .6, -4)), (2.5, (0, .2, -4)), (2.8, (0, 0, 0)), (4, (0, 0, 0))); c.rot("treat", (0, (0, 0, 0)), (1.6, (0, 0, 0)), (1.8, (0, 0, 9)), (2.0, (0, 0, -9)), (2.2, (0, 0, 6)), (2.4, (0, 0, 0)), (4, (0, 0, 0)))
    return done(m, c)


# ================================================================ film strips: (build(kit, frame), frames, ticks per frame)
def _film(f):
    def build(m, k):
        m.bone("film", (0, 0, 0)); f(m, k)
    return build


def _tree_lights(m, k):
    for i in range(3): lamp_cubes(m, "film", i, k)


def _tree_dark(m, k):
    for i in range(3): lamp_cubes(m, "film", i, (3 - i) % 3)


def _hearth(m, k):
    hearth_fire(m, ("film",), k)
    for i, (x, t) in enumerate(((-19, 5), (-16.4, 3.4), (17.6, 5.6))): m.cross("film", "candle_fire", (x, -6), 1.25, 29 + t + .3, 29 + t + 4, fire_frame(k, 8, i * 2 + 1), glow=True)


def _table_flames(m, k):
    for i, (x, z, t) in enumerate(CANDLES): m.cross("film", "flame", (x, z), 1.5, 17.3 + t, 21.6 + t, fire_frame(k, 8, i * 2 + 1), glow=True)


FILMS = {
    "tree": {"lights": (_film(_tree_lights), 3, 12), "dark": (_film(_tree_dark), 1, 1)},
    "fireplace": {"fire": (_film(_hearth), 8, 2)},
    "globe": {"snow": (_film(lambda m, k: globe_snow(m, "film", k)), 16, 4), "storm": (_film(lambda m, k: globe_snow(m, "film", k, storm=True)), 16, 1)},
    "table": {"flames": (_film(_table_flames), 8, 2)},
}

# Names in the file. The outermost group is the piece itself; the pack builder reads the names of the script, not these.
WORDS = {
    "tree": {"base": "tree", "crown": "branches"},
    "chair": {"rock": "chair"},
    "globe": {"base": "globe", "snowfall": "snow"},
    "train": {"base": "rails", "loco": "engine"},
    "presents": {"base": "presents"},
    "advent": {"base": "cupboard"},
    "lamp": {"base": "pole"},
}


def fit(kit, key):
    """The file for people who open or spawn the model: still parts belong to the part that carries them, loose pieces hang in the
    piece, and it brings the boxes and the seat that the pack uses too, for plugins such as ModelEngine."""
    top = kit.roots[0]["name"]
    kit.regroup({b["name"]: top for b in kit.roots[1:]})
    kit.join_still()
    boxes = sorted(PIECES[key]["hit"], key=lambda b: abs(b[0]) + abs(b[2]))
    if len(boxes) > 3: boxes = [(0, 0, 0, max(abs(b[0]) + b[3] / 2 for b in boxes) * 2, boxes[0][4])]            # a ring of small ones: one flat box
    for x, y, z, wide, high in boxes:
        name = "hitbox" if (x, y, z, wide, high) == boxes[0] else "b_" + ("left" if x < 0 else "right" if x > 0 else "front" if z < 0 else "back")
        kit.hitbox(wide * 16, high * 16, name=name, at=(x * 16, y * 16, z * 16))
    if "seat" in PIECES[key]: kit.point("p_seat", [c * 16 for c in PIECES[key]["seat"]], top)
    dress(kit, {w: n for w, n in {"base": key, **WORDS.get(key, {})}.items() if w in kit.bones})


if __name__ == "__main__":
    for key in sys.argv[1:] or PIECES:
        kit = PIECES[key]["build"]()
        fit(kit, key)
        kit.save(str(HERE.parent / "models" / f"xmas_{key}.bbmodel"), names="keep")

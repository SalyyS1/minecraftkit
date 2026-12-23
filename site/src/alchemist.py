"""Alchemist at work: a stooped old man, a crooked hat and a bench full of glass.

Run `python3 -B alchemist.py`; it writes ../models/alchemist.bbmodel.
Body motion is keyed by hand. Hands follow world-space targets through two-bone IK, so they
stay on the props while the body moves; the held vial is baked from the same hand frames.
"""
import math, sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp, wave  # noqa: E402
from rig import arrange  # noqa: E402

m = Model("alchemist", density=2)

# ---------------------------------------------------------------- colours, dark to light
ROBE = ramp("241a45", "33245e", "443079", "573f92", "6f55aa")
GOLD = ramp("7a4a1c", "a86c22", "d69a30", "f2c44e", "ffe98c")
SKIN = ramp("a55a4a", "c9806a", "e6a486", "f4bf9e", "fdd8b8")
NOSE = ramp("a8433f", "c95f52", "e2806b", "f29f83", "fbbd9c")
HAIR = ramp("8f9bb8", "b4bfd6", "d5dcea", "eef1f6", "ffffff")
LEATHER = ramp("5a3420", "7c4a2a", "a06639", "bd8349", "d6a261")
WOOD = ramp("3d2418", "573422", "74482b", "915f37", "ad7a48")
DARKWOOD = ramp("2b1a17", "3d2620", "52342a", "694536", "805843")
STONE = ramp("343b4d", "454e62", "586278", "6d788d", "8791a2")
IRON = ramp("20232e", "323746", "4a5163", "6b7488", "98a2b3")
GLASS = ramp("5f9fb0", "8cc8d2", "b9e6e8", "e2fafa", "ffffff")
CREAM = ramp("a98a5e", "cdb083", "e8d3a6", "f6e8c4", "fff8e0")
GREEN = ramp("0f8a5c", "1fbf6d", "4fe57f", "9cf79a", "e2ffd0")
AMBER = ramp("d9541a", "f58220", "ffae2e", "ffd95a", "fff6b8")
PINK = ramp("a81d6b", "dd3389", "ff5fa6", "ff9cc6", "ffe0ee")
BLUE = ramp("1c3f92", "2a63c4", "3f92e6", "7cc4f7", "d2f1ff")
RED = ramp("5a1626", "7f2230", "a8353a", "c9544a", "e07e62")
BONE = ramp("8f7d68", "b8a688", "d9caa8", "efe5c8", "fffbe8")
SMOKE = ramp("5b2a86", "8a3fae", "bb5fce", "e08be0", "fbc4f0")
VERT = ("north", "south", "east", "west")


# ---------------------------------------------------------------- paint
def across(f, p):
    """Horizontal coordinate along a side face."""
    return p[2] if f in ("east", "west") else p[0]


def cloth(r, seed, base=2, hem=None, trim=None, trim_top=False):
    """Folds as soft vertical clusters; optional darker hem and gold trim rows."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"):
            return pick(r, base + (0.4 if f == "up" else -1.2))
        if trim and (v if trim_top else hh - 1 - v) < 2:
            return pick(trim, 3 if (v if trim_top else hh - 1 - v) == 1 else 2)
        col = across(f, p)
        fold = math.sin(col * 1.25 + h(seed) * 6 + 0.35 * math.sin(p[1] * .5))
        i = base + (0.9 if fold > .62 else -0.9 if fold < -.55 else 0)
        i += .35 - .8 * (v / hh)
        if hem and hh - v <= hem: i -= .7
        return pick(r, i)
    return paint


def wood(r, seed, axis=0, plank=4.0, base=2):
    """Planks along `axis` with grain streaks and dark seams."""
    def paint(f, p, u, v, w, hh):
        other = [a for a in (0, 1, 2) if a != axis]
        c = p[other[1]] if f in ("up", "down") or axis == 1 and f in ("east", "west") else p[other[0]]
        k = math.floor(c / plank)
        if c / plank - k < .5 / plank: return pick(r, base - 1.6)
        run = math.floor(p[axis] / 3.5 + h(seed, k) * 4)
        streak = h(seed, k, math.floor(c * 2), run)
        i = base + (h(seed, k) - .5) * .9 + (.9 if streak > .78 else -.8 if streak < .2 else 0)
        if f in VERT and v == 0 and axis != 1: i += 1
        if f == "down": i -= 1
        return pick(r, i)
    return paint


def metal(r, base=2):
    def paint(f, p, u, v, w, hh):
        i = base + (1.4 if v == 0 or u == 0 else -1 if v == hh - 1 or u == w - 1 else 0)
        if (u + v) % 9 in (3, 4): i += .8
        return pick(r, i)
    return paint


def flat(r, i):
    return lambda f, p, u, v, w, hh: pick(r, i + (.6 if f == "up" else -.8 if f == "down" else 0))


def rock(r, seed, base=2):
    def paint(f, p, u, v, w, hh):
        n = h(seed, f, u // 3, v // 2)
        return pick(r, base + (.9 if v == 0 or n > .8 else -.9 if n < .2 or v == hh - 1 else 0) + (.3 if f == "up" else 0))
    return paint


def skin(r=SKIN, base=3):
    return lambda f, p, u, v, w, hh: pick(r, base + (.5 if v == 0 or f == "up" else -1 if v >= hh - 1 or f == "down" else 0))


def fringe(r, seed, down=True, base=3, depth=.55, step=2):
    """Cutout strands with uneven ends."""
    def paint(f, p, u, v, w, hh):
        vv = v if down else hh - 1 - v
        c = across(f, p) if f in VERT else p[0]
        k = math.floor(c * 2 / step)
        end = hh * (1 - depth * h(seed, k)) - abs((c * 2) % step - step / 2 + .5) * .9
        if vv > end: return CLEAR
        return pick(r, base + (.8 if h(seed, k, 1) > .6 else -.6 if h(seed, k, 1) < .3 else 0) - 1.3 * vv / hh)
    return paint


def liquid(r):
    def paint(f, p, u, v, w, hh):
        if f == "up": return pick(r, 3)
        i = 3 if v == 0 else 2 - 1.2 * v / hh
        if u == 1 and 1 < v < hh - 1: i += 1
        return pick(r, i)
    return paint


def glass(f, p, u, v, w, hh):
    """Clear pane: bright left streak, thin rim at the bottom, open elsewhere."""
    if f == "up": return pick(GLASS, 2)
    if f == "down": return pick(GLASS, 1)
    if u == 0 and v < hh * .75 and w > 3: return pick(GLASS, 3 if v < hh * .45 else 2)
    if u == 1 and 1 <= v <= 2 and w > 4: return pick(GLASS, 4)
    if u == w - 1 and v > hh * .55: return pick(GLASS, 1)
    return CLEAR


def pane(f, p, u, v, w, hh):
    """Painted glass for shoulders and necks: opaque, with a shine and a darker far edge."""
    if f in ("up", "down"): return pick(GLASS, 2)
    if u == 1 and v < hh - 1 or v == 0: return pick(GLASS, 4 if u == 1 else 3)
    return pick(GLASS, .4 if u >= w - 2 else 1.2 if v < hh * .6 else .8)


def tube(f, p, u, v, w, hh):
    long, short = (u, v) if w >= hh else (v, u)
    return pick(GLASS, 3 if short == 0 else 1 if long % 7 == 5 else 2)


def flame(r):
    """Teardrop for crossed planes, hot at the base."""
    def paint(f, p, u, v, w, hh):
        x, y = abs((u + .5) / w - .5) * 2, 1 - (v + .5) / hh
        edge = min(1, y * 5 + .45) * (1 - y ** 1.6)
        return CLEAR if x > edge + .08 else pick(r, 4.2 - 2.6 * x - 1.8 * y)
    return paint


# ---------------------------------------------------------------- shape helpers
def octo(bone, name, c, r, y0, y1, paint, glow=False, caps=("up", "down")):
    """Eight-sided drum from four crossed slabs; hidden inner faces are skipped."""
    a = r * math.tan(math.pi / 8)
    x, z = c
    drop = tuple(f for f in ("up", "down") if f not in caps)
    for i, (hx, hz, rot) in enumerate(((a, r, None), (r, a, None), (a, r, ("y", 45)), (r, a, ("y", 45)))):
        e = .015 * i
        m.cube(bone, f"{name}_{i}", (x - hx, y0 + e, z - hz), (x + hx, y1 - e, z + hz), paint, rot=rot, glow=glow,
               skip=(("east", "west") if hx == a else ("north", "south")) + drop)


def cross(bone, name, c, half, y0, y1, paint, glow=True):
    x, z = c
    m.cube(bone, name + "_a", (x - half, y0, z), (x + half, y1, z), paint, rot=("y", 45), glow=glow)
    m.cube(bone, name + "_b", (x - half, y0, z), (x + half, y1, z), paint, rot=("y", -45), glow=glow)


def bottle(bone, name, c, y, half, tall, r, neck=1.6):
    """Painted glass bottle: liquid, shine, neck and cork."""
    x, z = c
    def body(f, p, u, v, w, hh):
        if f == "up": return pick(GLASS, 1)
        if v <= hh * .22: return pick(GLASS, 1 if u else 3)
        if u == 1 and v < hh * .75: return pick(r, 4)
        return pick(r, (3 if v <= hh * .22 + 1 else 2 - 1.4 * v / hh) - (.8 if u == w - 1 else 0))
    m.cube(bone, name, (x - half, y, z - half), (x + half, y + tall, z + half), body)
    n = min(half * .5, .75)
    m.cube(bone, name + "_neck", (x - n, y + tall, z - n), (x + n, y + tall + neck, z + n), tube, skip=("down",))
    m.cube(bone, name + "_cork", (x - n - .2, y + tall + neck, z - n - .2), (x + n + .2, y + tall + neck + 1, z + n + .2), flat(LEATHER, 3))


# ---------------------------------------------------------------- floor
def floor(f, p, u, v, w, hh):
    if f != "up":
        k = math.floor((across(f, p) + 24) / 8)
        seam = (across(f, p) + 24) % 8 < .5
        return pick(STONE, 0 if seam or v == hh - 1 else 2.6 if v == 0 else 1 + (h("fe", f, k) > .6))
    d = math.hypot(p[0], p[2])
    a = math.atan2(p[2], p[0])
    line = abs(d - 21) < .5 or abs(d - 18) < .3 or (18 < d < 21 and abs((a / (math.pi / 6)) % 1 - .5) < .05)
    tri = max(p[2] * 1 - 9, abs(p[0]) * .866 - p[2] * .5 - 9)
    line = line or (d < 18 and abs(tri) < .33)
    row = math.floor((p[2] + 24) / 8)
    x = p[0] + 24 + 4 * (row % 2)
    col = math.floor(x / 8)
    if x % 8 < .5 or (p[2] + 24) % 8 < .5: i = .2
    else:
        i = 2 + (h("t", row, col) - .5) * 1.3 + (.8 if x % 8 < 1 or (p[2] + 24) % 8 < 1 else 0)
        if h("c", row, col, x % 8 // 2, (p[2] + 24) % 8 // 1.5) > .9: i -= .8
    if line: return pick(GOLD, i - .4)
    return pick(STONE, i)


m.bone("floor", (0, 0, 0))
m.cube("floor", "slab", (-24, 0, -24), (24, 2, 24), floor, skip=("down",))

# ---------------------------------------------------------------- bench
m.bone("bench", (0, 2, -8))
BT = 15.0  # bench top


def bench_top(f, p, u, v, w, hh):
    base = wood(WOOD, "bt", 0, 4.0, 2.6)(f, p, u, v, w, hh)
    if f == "up":
        for x, z, r, col in ((-2.6, -13, 1.6, GREEN), (20.6, -10, 1.2, BLUE), (16.6, -13, 1.1, PINK)):
            d = math.hypot(p[0] - x, (p[2] - z) * 1.25)
            if d < r: return pick(col, 2 if d < r - .6 else 1)
        if math.hypot(p[0] - 1, p[2] + 6) < 1.8: return pick(WOOD, .4)
    return base


m.cube("bench", "top", (-22.5, 13, -15.5), (22.5, BT, -2.5), bench_top)
m.cube("bench", "apron_front", (-20, 10.6, -14), (20, 13.2, -13), wood(DARKWOOD, "af", 0, 2.6), skip=("up",))
m.cube("bench", "apron_back", (-20, 10.6, -5), (20, 13.2, -4), wood(DARKWOOD, "ab", 0, 2.6), skip=("up",))
for x in (-19.5, 19.5):
    for z in (-13.5, -4.5):
        m.cube("bench", "leg", (x - 1.5, 2, z - 1.5), (x + 1.5, 13.2, z + 1.5), wood(WOOD, f"l{x}{z}", 1, 3), skip=("up", "down"))
        m.cube("bench", "foot", (x - 2, 2, z - 2), (x + 2, 3.6, z + 2), metal(IRON, 2), skip=("down",))
    m.cube("bench", "rail", (x - .7, 5, -12.5), (x + .7, 6.6, -5.5), wood(DARKWOOD, "r", 2, 2))

# under the bench: a small chest and a pile of books
def chest(f, p, u, v, w, hh):
    if f in VERT and (u < 2 or u >= w - 2 or v in (4, 5)): return pick(GOLD, 3 if v == 4 or u in (0, w - 2) else 1.6)
    return wood(LEATHER, "ch", 0, 2.5)(f, p, u, v, w, hh)
m.cube("bench", "chest", (8, 2, -13), (16, 7.5, -7), chest, skip=("down",))
m.cube("bench", "chest_lock", (11.2, 4.4, -13.5), (12.8, 6.2, -12.9), metal(GOLD, 3))


def tome(r):
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"): return pick(r, 2.4 if 1 < u < w - 2 and 1 < v < hh - 2 else 1.4)
        if f == "north" or v in (0, hh - 1): return pick(GOLD, 3) if f == "north" and u in (3, 4, w - 5, w - 4) else pick(r, 2.6 if v == 0 else 1.6)
        return pick(CREAM, 2 + (v % 2))
    return paint
for i, (r, y, ht, dx, turn) in enumerate(((RED, 2, 2, 0, None), (BLUE, 4, 1.5, .5, ("y", 22.5)), (LEATHER, 5.5, 2, -.4, None))):
    m.cube("bench", f"tome_{i}", (-16 + dx, y, -12.5), (-8 + dx, y + ht, -7), tome(r), rot=turn)

# ---------------------------------------------------------------- burner, flask
FX, FZ = 8.4, -10.4
MOUTH = np.array([FX, 29.8, FZ])
m.bone("apparatus", (FX, BT, FZ), "bench")
m.cube("apparatus", "burner_base", (FX - 1.9, BT, FZ - 1.9), (FX + 1.9, BT + 1.1, FZ + 1.9), metal(GOLD, 2), skip=("down",))
m.cube("apparatus", "burner_stem", (FX - 1, BT + 1, FZ - 1), (FX + 1, BT + 2.5, FZ + 1), metal(GOLD, 2), skip=("down",))
for x in (-3.4, 3.4):
    for z in (-3.4, 3.4):
        m.cube("apparatus", "tripod_leg", (FX + x - .4, BT, FZ + z - .4), (FX + x + .4, 20.6, FZ + z + .4), metal(IRON, 2), skip=("down",))
    m.cube("apparatus", "tripod_x", (FX + x - .4, 19.8, FZ - 3), (FX + x + .4, 20.6, FZ + 3), metal(IRON, 3))
    m.cube("apparatus", "tripod_z", (FX - 3, 19.8, FZ + x - .4), (FX + 3, 20.6, FZ + x + .4), metal(IRON, 3))
m.bone("flame", (FX, BT + 2.4, FZ), "apparatus")
cross("flame", "flame", (FX, FZ), 1.5, BT + 2.2, BT + 5.2, flame(AMBER))

m.bone("flask", (FX, 20, FZ), "apparatus")
octo("flask", "glass_low", (FX, FZ), 2.9, 19.6, 20.8, glass, caps=("down",))
octo("flask", "glass_mid", (FX, FZ), 4.25, 20.8, 24.7, glass, caps=())
octo("flask", "glass_top", (FX, FZ), 2.95, 24.7, 25.9, pane, caps=())
def rim(ro, ri):
    """Flat ring painted on a square plane."""
    def paint(f, p, u, v, w, hh):
        d = max(abs(p[0] - FX), abs(p[2] - FZ), (abs(p[0] - FX) + abs(p[2] - FZ)) * .7071)
        return pick(GLASS, 3 if d > ro - .5 else 2) if ri < d < ro else CLEAR
    return paint
m.cube("flask", "shoulder_low", (FX - 4.25, 24.7, FZ - 4.25), (FX + 4.25, 24.7, FZ + 4.25), rim(4.25, 2.7))
m.cube("flask", "shoulder_top", (FX - 3, 25.9, FZ - 3), (FX + 3, 25.9, FZ + 3), rim(2.95, 1.1))
m.cube("flask", "neck", (FX - 1.4, 25.9, FZ - 1.4), (FX + 1.4, 29, FZ + 1.4), pane, skip=("up", "down"))
for i, (a, b) in enumerate((((-2, -2), (2, -1.2)), ((-2, 1.2), (2, 2)), ((-2, -1.2), (-1.2, 1.2)), ((1.2, -1.2), (2, 1.2)))):
    m.cube("flask", f"lip_{i}", (FX + a[0], 29, FZ + a[1]), (FX + b[0], 29.8, FZ + b[1]), tube)

m.bone("liquid_a", (FX, 23.5, FZ), "flask")
octo("liquid_a", "green_low", (FX, FZ), 2.6, 19.8, 20.95, liquid(GREEN), True, ("down",))
octo("liquid_a", "green", (FX, FZ), 3.9, 20.9, 23.4, liquid(GREEN), True, ("up", "down"))
m.bone("liquid_b", (FX, 23.5, FZ), "flask")
octo("liquid_b", "amber_low", (FX, FZ), 2.68, 19.72, 20.9, liquid(AMBER), True, ("down",))
octo("liquid_b", "amber", (FX, FZ), 4.02, 20.85, 23.5, liquid(AMBER), True, ("up", "down"))

def bubble(r):
    return lambda f, p, u, v, w, hh: pick(r, 4 if (u, v) == (0, 0) else 3 if v == 0 or u == 0 else 2)
for i, (x, z, s) in enumerate(((-1.6, -1.2, .8), (1.3, .9, .7), (.2, -2.2, .6), (-.8, 1.6, .7))):
    m.bone(f"simmer_{i + 1}", (FX + x, 23.4, FZ + z), "flask")
    m.cube(f"simmer_{i + 1}", "bubble", (FX + x - s, 23.4 - s, FZ + z - s), (FX + x + s, 23.4 + s, FZ + z + s), bubble(GREEN if i % 2 else AMBER), glow=True)
for i, s in enumerate((.8, .6, .9, .6)):
    m.bone(f"bubble_{i + 1}", (FX, 28, FZ))
    m.cube(f"bubble_{i + 1}", "bubble", (FX - s, 28 - s, FZ - s), (FX + s, 28 + s, FZ + s), bubble(AMBER if i < 3 else GREEN), glow=True)

# ---------------------------------------------------------------- coil and beaker
CX, CZ = -7.2, -10.4
m.bone("coil", (CX, BT, CZ), "apparatus")
m.cube("coil", "bridge", (CX + 2, 25.9, CZ - .5), (FX - 1.3, 26.9, CZ + .5), tube)
R, SEG = 2.4, 2.4 * 2 * math.tan(math.pi / 8) + .35
for i in range(25):
    a = i % 8
    y = 25.9 - i * .245
    dx, dz = math.cos(a * math.pi / 4) * R, math.sin(a * math.pi / 4) * R
    lo, hi = [CX + dx, y, CZ + dz], [CX + dx, y + 1, CZ + dz]
    along = 2 if a % 4 in (0, 1, 3) else 0
    for ax in (0, 2):
        e = SEG / 2 if ax == along else .5
        lo[ax] -= e; hi[ax] += e
    m.cube("coil", f"coil_{i}", lo, hi, tube, rot={1: ("y", -45), 3: ("y", 45)}.get(a % 4))
m.cube("coil", "spout_arm", (CX - .5, 19.9, CZ - .45), (CX + 3, 20.8, CZ + .45), tube)
m.cube("coil", "spout", (CX - .5, 18.9, CZ - .5), (CX + .5, 20.4, CZ + .5), tube)
m.cube("coil", "stand_foot", (CX - 1.6, BT, CZ + 2.8), (CX + 1.6, BT + .8, CZ + 5.4), metal(IRON, 2), skip=("down",))
m.cube("coil", "stand", (CX - .4, BT + .8, CZ + 3.5), (CX + .4, 27.6, CZ + 4.3), metal(IRON, 3))
m.cube("coil", "clamp", (CX - .7, 22.6, CZ + 2.1), (CX + .7, 23.8, CZ + 4.6), metal(GOLD, 3))
octo("coil", "beaker", (CX, CZ), 2.3, BT, 18.3, glass, caps=())
octo("coil", "beaker_fill", (CX, CZ), 2.05, BT + .1, 16.9, liquid(BLUE), True, ("up",))
m.bone("drip", (CX, 18.8, CZ), "coil")
m.cube("drip", "drip", (CX - .4, 18.2, CZ - .4), (CX + .4, 19.2, CZ + .4), bubble(BLUE), glow=True)

# ---------------------------------------------------------------- rack with vials
VX, VZ, VY = 14.8, -5.6, 19.4  # held vial and the height of the grip
m.bone("rack", (17.4, BT, VZ), "bench")
m.cube("rack", "rack_low", (13.2, BT, VZ - 1.7), (21.6, BT + .8, VZ + 1.7), wood(LEATHER, "rk", 0, 2))
m.cube("rack", "rack_top", (13.2, 16.9, VZ - 1.5), (21.6, 17.7, VZ + 1.5), wood(LEATHER, "rt", 0, 2, 3))
for x in (13.2, 20.9):
    m.cube("rack", "rack_side", (x, BT + .7, VZ - 1.1), (x + .7, 17, VZ + 1.1), wood(LEATHER, "rs", 1, 2))


def vial(bone, x, r):
    m.cube(bone, "fill", (x - .75, 16.1, VZ - .75), (x + .75, 20.6, VZ + .75), liquid(r), glow=True)
    def tubeglass(f, p, u, v, w, hh):
        if u == 0 and v < hh - 1: return pick(GLASS, 4)
        return pick(GLASS, 1) if v == hh - 1 or u == w - 1 and v > hh * .3 else CLEAR
    m.cube(bone, "tube", (x - .95, 15.9, VZ - .95), (x + .95, 22.4, VZ + .95), tubeglass, skip=("up",))
    m.cube(bone, "lip", (x - 1.15, 22.3, VZ - 1.15), (x + 1.15, 22.9, VZ + 1.15), rimtube(x))


def rimtube(x):
    return lambda f, p, u, v, w, hh: CLEAR if f in ("up", "down") and abs(p[0] - x) < .6 and abs(p[2] - VZ) < .6 else pick(GLASS, 3 if u < 2 else 2)


vial("rack", 17.4, BLUE)
vial("rack", 20.0, GREEN)
m.bone("vial", (VX, VY, VZ))
vial("vial", VX, PINK)
for i in range(3):
    m.bone(f"drop_{i + 1}", (FX, 31, FZ))
    m.cube(f"drop_{i + 1}", "drop", (FX - .45, 30.3, FZ - .45), (FX + .45, 31.5, FZ + .45), bubble(PINK), glow=True)

# ---------------------------------------------------------------- mortar, book, candle, bottle
m.bone("mortar", (1.2, BT, -12.4), "bench")
octo("mortar", "bowl", (1.2, -12.4), 2.4, BT + .7, BT + 3.4, lambda f, p, u, v, w, hh: pick(PINK, 1) if f == "up" and math.hypot(p[0] - 1.2, p[2] + 12.4) < 1.7 else pick(STONE, 3 if f == "up" or v == 0 else 2.4 - v * .25), caps=("up",))
m.cube("mortar", "bowl_foot", (-.3, BT, -13.9), (2.7, BT + .9, -10.9), rock(STONE, "mf", 1), skip=("down", "up"))
m.cube("mortar", "pestle", (.7, BT + 2, -12.9), (1.7, BT + 7, -11.9), lambda f, p, u, v, w, hh: pick(BONE, 3 if u == 0 or v < 2 else 2), rot=("z", -22.5), origin=(1.2, BT + 2, -12.4))

BX, BZ = -15.6, -6.6
def page(side):
    def paint(f, p, u, v, w, hh):
        if f == "down": return pick(RED, 2)
        if f != "up": return pick(CREAM, 2 + v % 2) if v < hh - 1 else pick(RED, 2)
        if u in (0, w - 1) or v in (0, hh - 1): return pick(CREAM, 2)
        if side > 0:  # drawing: sun and moon circle
            d = math.hypot(u - w / 2 + .5, v - hh * .4)
            if 1.8 < d < 3.1: return pick(RED, 2)
            if d < 1: return pick(GOLD, 2)
            if v > hh * .72 and v % 2 == 0 and 1 < u < w - 2: return pick(LEATHER, 1.5)
        elif v % 2 == 0 and 1 < u < w - 2 - int(3 * h("ln", v)) and v > 2: return pick(LEATHER, 1.5)
        elif v % 2 == 0 and 1 < u < 4: return pick(RED, 2)
        return pick(CREAM, 3.4)
    return paint
m.bone("book", (BX, BT, BZ), "bench", rot=(6, 0, 0))
m.cube("book", "page_r", (BX, BT + .3, BZ - 3.8), (BX + 5, BT + 1.5, BZ + 3.8), page(1), rot=("z", 22.5), origin=(BX, BT + .3, BZ))
m.cube("book", "page_l", (BX - 5, BT + .3, BZ - 3.8), (BX, BT + 1.5, BZ + 3.8), page(-1), rot=("z", -22.5), origin=(BX, BT + .3, BZ))
m.cube("book", "ribbon", (BX - .5, BT + .1, BZ - 6), (BX + .5, BT + .4, BZ - 3), flat(RED, 3))
m.cube("book", "wedge", (BX - 2.5, BT - .3, BZ - 3), (BX + 2.5, BT + .8, BZ + 3), wood(DARKWOOD, "wd", 0, 2))

m.bone("candle", (-19.6, BT, -13), "bench")
m.cube("candle", "dish", (-21.4, BT, -14.8), (-17.8, BT + .7, -11.2), metal(GOLD, 2), skip=("down",))
m.cube("candle", "wax", (-20.6, BT + .6, -14), (-18.6, BT + 5, -12), lambda f, p, u, v, w, hh: pick(CREAM, 4 if v < 1 + 3 * h("wax", f, u) else 3 if u < 2 else 2.2), skip=("down",))
m.cube("candle", "drip_wax", (-20.9, BT + 2.8, -13.6), (-20.5, BT + 4.6, -12.7), flat(CREAM, 4))
m.bone("candle_flame", (-19.6, BT + 5, -13), "candle")
cross("candle_flame", "candle_flame", (-19.6, -13), 1, BT + 4.8, BT + 8.3, flame(AMBER))
bottle("bench", "ink", (20.2, -13), BT, 1.3, 2.4, BLUE, .8)
bottle("bench", "tonic", (-10.6, -13.2), BT, 1.2, 3.6, PINK, 1.2)

# ---------------------------------------------------------------- back shelf
m.bone("shelf", (0, 2, 19.5))
for x in (-20.5, 20.5):
    m.cube("shelf", "side", (x - 1, 2, 16.5), (x + 1, 23, 22.5), wood(DARKWOOD, f"ss{x}", 1, 3, 2.4), skip=("down",))
    m.cube("shelf", "finial", (x - 1.3, 23, 18), (x + 1.3, 24.6, 21), metal(GOLD, 2))
m.cube("shelf", "back", (-19.6, 3, 21.6), (19.6, 21.4, 22.2), wood(DARKWOOD, "sb", 1, 4, 1.3))
for y, hang in ((3, 0), (12, 0), (20.8, .7)):
    m.cube("shelf", f"board_{y}", (-19.6, y, 16.2 - hang), (19.6, y + 1.2, 21.7), wood(WOOD, f"b{y}", 0, 3))
for i, (x, wd, ht, r) in enumerate(((-18, 2, 6.4, RED), (-15.8, 1.6, 5.4, BLUE), (-13.9, 2.2, 6.8, LEATHER), (-11.4, 1.6, 6, ROBE), (14.4, 2, 6.2, BLUE), (16.7, 2.2, 5.4, RED))):
    def spine(f, p, u, v, w, hh, r=r): return pick(GOLD, 3) if v in (2, hh - 3) and f != "up" else pick(r, 3 if u == 0 else 2)
    m.cube("shelf", f"book_{i}", (x - wd / 2, 13.2, 16.8), (x + wd / 2, 13.2 + ht, 21.4), spine, skip=("down",))
bottle("shelf", "big_green", (-16, 18.8), 4.2, 2.2, 4, GREEN)
bottle("shelf", "big_pink", (-10.4, 18.6), 4.2, 1.7, 5, PINK, 1.2)
bottle("shelf", "big_blue", (15.6, 18.6), 4.2, 2.3, 4.2, BLUE, 1.2)
bottle("shelf", "top_amber", (-17, 18.8), 22, 1.8, 3.4, AMBER)
bottle("shelf", "top_blue", (-12.8, 19), 22, 1.4, 4.6, BLUE)
def chart(f, p, u, v, w, hh):
    if h("tear", f, u // 3) > .5 and v == hh - 1 or (u, v) in ((0, 0), (w - 1, 0)): return CLEAR
    d, a = math.hypot(p[0], p[1] - 12.6), math.atan2(p[1] - 12.6, p[0])
    if 4.7 < d < 5.3 or 2 < d < 2.6: return pick(RED, 2)
    if d < 4.7 and d > 2.6 and abs((a / (math.pi / 4)) % 1 - .5) < .09: return pick(RED, 2)
    if d < 1.1: return pick(GOLD, 2)
    if abs(p[1] - 5.4) < .3 and abs(p[0]) < 5: return pick(LEATHER, 2)
    return pick(CREAM, 1.8 if u in (0, w - 1) or v == hh - 2 else 3)
m.cube("shelf", "chart", (-7.5, 4, 22.4), (7.5, 19, 22.4), chart)
for x in (-6.6, 6.6):
    m.cube("shelf", "chart_pin", (x - .5, 17.6, 22.2), (x + .5, 18.6, 22.8), metal(GOLD, 3))
def skull(f, p, u, v, w, hh):
    if f == "north":
        if v in (4, 5, 6) and (u in (1, 2, 3) or u in (w - 4, w - 3, w - 2)): return pick(IRON, 0)
        if v in (7, 8) and u in (w // 2 - 1, w // 2): return pick(BONE, .4)
    return pick(BONE, 3 if v < 3 or f == "up" else 2.4 if v < 7 else 1.6)
m.cube("shelf", "skull", (9, 23.2, 16.8), (14, 27.8, 21.6), skull)
m.cube("shelf", "skull_jaw", (9.8, 22, 17), (13.2, 23.4, 20), lambda f, p, u, v, w, hh: pick(BONE, 0 if u % 2 and v else 3), skip=("down",))
m.cube("shelf", "pot", (16, 22, 17.6), (19.2, 24.4, 20.8), rock(RED, "pot", 2.4), skip=("down",))
def fern(f, p, u, v, w, hh):
    x, y = (u + .5) / w * 2 - 1, 1 - (v + .5) / hh
    on = any(abs(x - s * y ** 1.3) < .13 * (1.25 - y) + .05 for s in (-.95, -.4, .15, .75)) or (abs(x) < .3 and y < .15)
    return pick(ramp("1f5a3a", "2f7d45", "4ba353", "7cc566"), 1 + 2 * y) if on else CLEAR
cross("shelf", "fern", (17.6, 19.2), 3.6, 24, 30.5, fern, glow=False)

# ---------------------------------------------------------------- the alchemist (upright; bones make the stoop)
AZ = 6.5
m.bone("alchemist", (0, 2, AZ))
m.cube("alchemist", "skirt_low", (-6.9, 2.8, AZ - 6.4), (6.9, 9.6, AZ + 5.4), cloth(ROBE, "sl", 1.8, trim=GOLD))
m.cube("alchemist", "skirt_top", (-5.9, 9, AZ - 5.6), (5.9, 17.8, AZ + 4.6), cloth(ROBE, "st", 2))
for s in (-1, 1):
    x = 3.1 * s
    m.cube("alchemist", "shoe", (x - 1.8, 2, AZ - 8.6), (x + 1.8, 4.2, AZ - 3), flat(LEATHER, 1.2), skip=("down",))
    m.cube("alchemist", "shoe_curl", (x - 1.1, 3, AZ - 9.8), (x + 1.1, 5.2, AZ - 8), flat(LEATHER, 2), rot=("x", -22.5))

STAINS = ((-2.2, 9, 1.6, GREEN), (2.4, 12.6, 1.1, PINK), (1, 7.2, 1.0, BLUE), (-1.8, 24.6, 1.2, GREEN), (2.4, 20.4, .9, AMBER))
def apron(f, p, u, v, w, hh):
    if f in ("north",):
        for x, y, r, col in STAINS:
            d = math.hypot(p[0] - x, p[1] - y)
            if d < r or abs(p[0] - x) < .3 and 0 < y - p[1] < r * 2.2: return pick(col, 1 if d > r * .5 else 2)
        if u in (0, w - 1) or v == 0: return pick(LEATHER, 1.2)
        if u in (1, w - 2) and v % 3: return pick(LEATHER, 4)
        return pick(LEATHER, 2.8 - (h("ap", u // 4, v // 5) > .75) - v / hh * .5)
    return pick(LEATHER, 1.6)
m.bone("apron", (0, 17.5, AZ - 6), "alchemist")
m.cube("apron", "apron_skirt", (-4.6, 5.4, AZ - 7), (4.6, 18, AZ - 6.3), apron)

m.bone("torso", (0, 17, AZ), "alchemist", rot=(-12, 0, 0))
m.cube("torso", "belly", (-5.7, 16.4, AZ - 5.4), (5.7, 23.2, AZ + 4.4), cloth(ROBE, "be", 2.2))
m.cube("torso", "chest", (-6.4, 22.6, AZ - 5), (6.4, 30.6, AZ + 4.8), cloth(ROBE, "chs", 2.6))
m.cube("torso", "hump", (-4.8, 24, AZ + 2), (4.8, 31.2, AZ + 7), cloth(ROBE, "hu", 2.6), rot=("x", 22.5))
m.cube("torso", "belt", (-6.1, 17, AZ - 5.7), (6.1, 18.8, AZ + 4.8), metal(LEATHER, 1))
m.cube("torso", "bib", (-4.1, 18, AZ - 6.2), (4.1, 28, AZ - 5.4), apron)
m.cube("torso", "strap", (-4.8, 27, AZ - 5.5), (-3, 31.1, AZ + 5.2), flat(LEATHER, 1.8))
m.cube("torso", "strap", (3, 27, AZ - 5.5), (4.8, 31.1, AZ + 5.2), flat(LEATHER, 1.8))
m.cube("torso", "collar", (-4.8, 30, AZ - 5.6), (4.8, 32, AZ + 3.4), cloth(ROBE, "co", 3.4, trim=GOLD, trim_top=True))
m.cube("torso", "pocket", (-3.2, 19.4, AZ - 6.7), (.6, 22.6, AZ - 6.1), metal(LEATHER, 2))
m.cube("torso", "spoon", (-2.4, 21, AZ - 6.5), (-1.6, 25, AZ - 6.2), metal(GOLD, 3))
def bow(f, p, u, v, w, hh):
    x, y = abs(p[0]) / 5, (p[1] - 12) / 7.6
    loop, tail = abs(y - .78) < .06 + .22 * math.sin(min(1, x * 1.15) * math.pi), abs(x - .22 - .3 * (1 - y)) < .1 and .1 < y < .75
    return pick(LEATHER, 4 if y > .8 else 3) if loop and x < .88 or tail else CLEAR
m.cube("torso", "bow", (-5, 12, AZ + 5.1), (5, 19.6, AZ + 5.1), bow)
m.cube("torso", "bow_knot", (-.9, 17, AZ + 4.6), (.9, 18.8, AZ + 5.7), flat(LEATHER, 3))
m.cube("torso", "pouch", (5.6, 13.8, AZ - 3), (8, 17.8, AZ + 1.4), metal(LEATHER, 2))

# head
m.bone("head", (0, 30, AZ - 1.5), "torso", rot=(13, 0, 0))
HZ = AZ - 5.5  # head centre
def face(f, p, u, v, w, hh):
    i = 3 - .8 * v / hh
    if f == "north":
        if 11 <= v <= 13 and (u < 4 or u >= w - 4): return pick(NOSE, 3)   # cheeks
        if v in (6, 7) and u in (4, 5, w - 6, w - 5): return pick(IRON, 0) if v == 7 else pick(HAIR, 4)
    if f in ("east", "west") and v > 13: i -= .8
    if f == "down": i = 1
    return pick(SKIN, i)
m.cube("head", "skull", (-5, 30.4, HZ - 4.5), (5, 39.6, HZ + 4.5), face)
m.cube("head", "chin", (-2.8, 29, HZ - 4.9), (2.8, 31.2, HZ + 1), skin(SKIN, 2.6))
for s in (-1, 1):
    m.cube("head", "ear", (min(4.8 * s, 6.4 * s), 33, HZ - 1), (max(4.8 * s, 6.4 * s), 37, HZ + 1.6), skin(NOSE, 3), rot=("z", -22.5 * s))
m.cube("head", "hair_back", (-5.5, 31, HZ + 2), (5.5, 39.4, HZ + 5.2), fringe(HAIR, "hb", depth=.3))
m.cube("head", "hair_tail", (-5.8, 26.4, HZ + 4.8), (5.8, 34, HZ + 4.8), fringe(HAIR, "ht"))
for s, nm in ((1, "r"), (-1, "l")):
    m.bone(f"tuft_{nm}", (5 * s, 36, HZ + 1.5), "head")
    def tuft(f, p, u, v, w, hh, s=s):
        x = (abs(p[0]) - 4.5) / 5.5
        y = p[1] - 34.6
        k = math.floor(y / 1.5)
        frac = abs((y / 1.5) % 1 - .5) * 2
        reach = (.95 - .28 * abs(k + .3) * .6) * (1 - .35 * frac) * (.8 + .3 * h("tf", k, s))
        return CLEAR if x > reach else pick(HAIR, 3.4 - 1.6 * frac * x - (f == "down"))
    lo, hi = sorted((4.5 * s, 10 * s))
    m.cube(f"tuft_{nm}", "tuft_a", (lo, 31.2, HZ + 1), (hi, 38.8, HZ + 1), tuft, rot=("y", 22.5 * s), origin=(4.5 * s, 35, HZ + 1))
    m.cube(f"tuft_{nm}", "tuft_b", (lo, 31.6, HZ + 3), (hi, 38.4, HZ + 3), tuft, rot=("y", -22.5 * s), origin=(4.5 * s, 35, HZ + 3))
    m.cube(f"tuft_{nm}", "tuft_core", (min(4.6 * s, 6.6 * s), 32.6, HZ + .6), (max(4.6 * s, 6.6 * s), 38, HZ + 4.4), fringe(HAIR, "tc", depth=.35))
    m.bone(f"moustache_{nm}", (.8 * s, 32.4, HZ - 5.2), "head")
    def whisk(f, p, u, v, w, hh):
        x, y = (abs(p[0]) - 3) / 5.4, (p[1] - 27.8) / 5.4
        mid, half = .62 - .6 * x + .55 * x * x, .3 * (1 - x) + .05
        return CLEAR if abs(y - mid) > half else pick(HAIR, 3.4 if y > mid else 2)
    def strands(f, p, u, v, w, hh):
        if f == "down": return pick(HAIR, .6)
        return pick(HAIR, 4 if v == 0 or f == "up" else 1.4 if v == hh - 1 else 3 if (u + v // 2) % 4 else 2)
    lo, hi = sorted((3 * s, 8.4 * s))
    m.cube(f"moustache_{nm}", "tip", (lo, 27.8, HZ - 5.6), (hi, 33.2, HZ - 5.6), whisk)
    lo, hi = sorted((0, 3.9 * s))
    m.cube(f"moustache_{nm}", "moustache", (lo, 30.6, HZ - 6.8), (hi, 33, HZ - 4.4), strands)
    lo, hi = sorted((3 * s, 6.8 * s))
    m.cube(f"moustache_{nm}", "moustache_out", (lo, 30.8, HZ - 6.5), (hi, 32.7, HZ - 4.6), strands, rot=("z", -22.5 * s), origin=(3.2 * s, 32, HZ - 5.5))
m.cube("head", "nose_bridge", (-1.3, 33, HZ - 7.6), (1.3, 36.6, HZ - 4.2), skin(NOSE, 3), rot=("x", 22.5))
m.cube("head", "nose_ball", (-1.8, 31.4, HZ - 9.6), (1.8, 34.8, HZ - 6.2), skin(NOSE, 2.2))
m.cube("head", "nose_hook", (-1.1, 30.2, HZ - 9.3), (1.1, 32, HZ - 7.3), skin(NOSE, 1.6), rot=("x", -22.5))

# goggles
m.bone("goggles", (0, 36, HZ), "head")
m.cube("goggles", "strap", (-5.75, 35.2, HZ - 4.8), (5.75, 36.8, HZ + 5.5), metal(LEATHER, .8))
def lens(cx):
    def paint(f, p, u, v, w, hh):
        d = math.hypot(p[0] - cx, p[1] - 36)
        if d > 1.75: return CLEAR
        if (p[0] - cx) > .1 and .1 < p[1] - 36 < 1.2: return pick(GREEN, 4)
        return pick(GREEN, 3 if d < 1.2 else 2)
    return paint
for s in (-1, 1):
    cx = 2.65 * s
    for i, (hx, hy, rot) in enumerate(((1, 2.4, None), (2.4, 1, None), (1, 2.4, ("z", 45)), (2.4, 1, ("z", 45)))):
        m.cube("goggles", "ring", (cx - hx, 36 - hy, HZ - 6.6 + .02 * i), (cx + hx, 36 + hy, HZ - 4.4), metal(GOLD, 2.4), rot=rot)
    m.cube("goggles", "lens", (cx - 1.9, 34.1, HZ - 6.72), (cx + 1.9, 37.9, HZ - 6.72), lens(cx), glow=True)
for s in (-1, 1):
    lo, hi = sorted((.9 * s, 5.6 * s))
    m.cube("head", "brow", (lo, 37.9, HZ - 6.2), (hi, 39.2, HZ - 4.4), fringe(HAIR, f"bw{s}", base=3.6, depth=.25))

# hat
m.bone("hat", (0, 39.4, HZ), "head", rot=(0, 0, 4))
def brim(f, p, u, v, w, hh):
    if f in ("up", "down"):
        d = max(abs(p[0]), abs(p[2] - HZ), (abs(p[0]) + abs(p[2] - HZ)) * .74)
        if d > 8.6: return CLEAR
        if d > 7.7: return pick(GOLD, 2.4 if f == "up" else 1)
        return pick(ROBE, (2.6 if (u // 5 + v // 6) % 3 else 2) if f == "up" else .6)
    return pick(GOLD, 2) if abs(across(f, p) - (HZ if f in ("east", "west") else 0)) < 3.1 else CLEAR
m.cube("hat", "brim", (-8.6, 39.4, HZ - 8.6), (8.6, 40.2, HZ + 8.6), brim)
for i, (sx, sz) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):  # bevelled brim corners
    c = 5.85
    m.cube("hat", f"brim_edge_{i}", (sx * c - .3, 39.4, HZ + sz * c - 3.6), (sx * c + .3, 40.2, HZ + sz * c + 3.6), metal(GOLD, 2), rot=("y", -45 * sx * sz))
m.cube("hat", "crown", (-5, 40, HZ - 5), (5, 44.8, HZ + 5), cloth(ROBE, "h1", 2.4))
m.cube("hat", "band", (-5.3, 40.1, HZ - 5.3), (5.3, 42, HZ + 5.3), metal(GOLD, 1.4), skip=("down",))
m.cube("hat", "buckle", (-1.5, 39.9, HZ - 5.8), (1.5, 42.6, HZ - 5.2), lambda f, p, u, v, w, hh: pick(LEATHER, 0) if 1 < u < w - 2 and 1 < v < hh - 2 else pick(GOLD, 4 if u == 0 or v == 0 else 3))
m.bone("hat_2", (0, 44, HZ), "hat", rot=(12, 0, 9))
def patched(f, p, u, v, w, hh):
    if f == "north" and 2 < u < 9 and 2 < v < 8: return pick(RED, 3.4 if u in (3, 8) or v in (3, 7) else 2.4)
    return cloth(ROBE, "h2", 2.4)(f, p, u, v, w, hh)
m.cube("hat_2", "cone_2", (-3.9, 43.6, HZ - 3.9), (3.9, 49, HZ + 3.9), patched)
m.bone("hat_3", (0, 48.4, HZ), "hat_2", rot=(16, 0, 18))
m.cube("hat_3", "cone_3", (-2.8, 47.6, HZ - 2.8), (2.8, 52.8, HZ + 2.8), cloth(ROBE, "h3", 2.4))
m.bone("hat_4", (0, 52.2, HZ), "hat_3", rot=(14, 0, 46))
m.cube("hat_4", "cone_4", (-1.7, 51, HZ - 1.7), (1.7, 56.6, HZ + 1.7), cloth(ROBE, "h4", 2.4))
m.bone("hat_bell", (0, 56.4, HZ), "hat_4", rot=(0, 0, 40))
m.cube("hat_bell", "bell", (-1.4, 55.8, HZ - 1.4), (1.4, 58.6, HZ + 1.4), metal(GOLD, 3))
def feather(f, p, u, v, w, hh):
    y = 1 - (v + .5) / hh
    x = (u + .5) / w * 2 - 1 - .5 * (y - .3) ** 2
    if y < .16: return pick(CREAM, 3) if abs(x) < .14 else CLEAR
    edge = .72 * math.sin(math.pi * min(1, (y - .1) * .95 + .06)) ** .7 - (.22 if v % 5 == 4 else 0)
    if abs(x) > edge: return CLEAR
    return pick(CREAM, 3) if abs(x) < .12 and y < .85 else pick(RED, 4 if y > .82 else 3 if x > 0 else 2)
m.bone("feather", (5, 41, HZ), "hat", rot=(8, 25, -24))
m.cube("feather", "feather", (2, 40.4, HZ), (8, 52.4, HZ), feather)
m.cube("feather", "feather_b", (5, 40.4, HZ - 2.5), (5, 51.4, HZ + 2.5), feather)

def shift(bone, d):
    """Move a finished bone with everything on it."""
    b, cubes = m.bones[bone], {c["uuid"]: c for c in m.cubes}
    b["origin"] = [a + e for a, e in zip(b["origin"], d)]
    for n in b["children"]:
        if isinstance(n, dict): shift(n["name"], d); continue
        for k in ("from", "to", "origin"): cubes[n][k] = [a + e for a, e in zip(cubes[n][k], d)]


LIFT = (0, 2.1, 1.7)  # keeps the moustache clear of the glassware
shift("head", LIFT)
m.cube("torso", "neck", (-2.6, 30, AZ - 4), (2.6, 34, AZ + 1), skin(SKIN, 1.6))

# arms: straight down at rest, IK poses them
SH, UP, LO, GRIP = 7.0, 8.0, 8.0, 1.8
def droop(f, p, u, v, w, hh):
    y, z = (p[1] - 12.4) / 8, (p[2] - AZ - 1.5) / 4.2
    edge = (1 - y) * .95
    return CLEAR if z > edge else pick(GOLD, 2) if z > edge - .2 else pick(ROBE, 2.4)
for s, nm in ((1, "r"), (-1, "l")):
    x = SH * s
    m.bone(f"arm_{nm}", (x, 29, AZ), "torso")
    m.cube(f"arm_{nm}", "upper", (x - 2.5, 20.6, AZ - 2.5), (x + 2.5, 30.8, AZ + 2.5), cloth(ROBE, "ua" + nm, 2.8))
    m.bone(f"forearm_{nm}", (x, 21, AZ), f"arm_{nm}")
    m.cube(f"forearm_{nm}", "fore", (x - 2.2, 14.6, AZ - 2.2), (x + 2.2, 22, AZ + 2.2), cloth(ROBE, "fa" + nm, 2.6))
    def cuff(f, p, u, v, w, hh):
        return pick(ROBE, 0) if f == "down" else cloth(ROBE, "cu", 2.6, trim=GOLD)(f, p, u, v, w, hh)
    m.cube(f"forearm_{nm}", "cuff", (x - 2.9, 13, AZ - 2.7), (x + 2.9, 17, AZ + 3.1), cuff)
    m.cube(f"forearm_{nm}", "droop", (x - .6, 12.4, AZ + 1.5), (x - .6, 20.4, AZ + 5.7), droop)
    m.cube(f"forearm_{nm}", "droop_b", (x + .6, 12.4, AZ + 1.5), (x + .6, 20.4, AZ + 5.7), droop)
    m.bone(f"hand_{nm}", (x, 13, AZ), f"forearm_{nm}")
    m.cube(f"hand_{nm}", "palm", (x - 1.4, 10.4, AZ - 1.1), (x + 1.4, 13.6, AZ + 1.1), skin())
    m.cube(f"hand_{nm}", "thumb", (x - 1.9 * s - .5, 10.8, AZ - 1.7), (x - 1.9 * s + .5, 13, AZ - .5), skin(SKIN, 3.4), rot=("z", -22.5 * s))
    m.cube(f"hand_{nm}", "knuckles", (x - 1.55, 10.1, AZ - 1.25), (x + 1.55, 11.2, AZ + .9), lambda f, p, u, v, w, hh: pick(SKIN, 1.6 if f in ("down", "north") and u % 2 else 3.2))

# ---------------------------------------------------------------- effects
def star(f, p, u, v, w, hh):
    x, y = (u + .5) / w * 2 - 1, (v + .5) / hh * 2 - 1
    d, a = math.hypot(x, y), math.atan2(y, x)
    edge = .42 + .55 * max(0, math.cos(a * 4)) ** 5 + .2 * max(0, math.cos(a * 4 + math.pi)) ** 4
    return pick(AMBER, 4.4 - 3.2 * d / edge) if d < edge else CLEAR
m.bone("flash", tuple(MOUTH + (0, -4, 0)))
fc = MOUTH + (0, -4, 0)
m.cube("flash", "flash_a", (fc[0] - 14, fc[1] - 14, fc[2]), (fc[0] + 14, fc[1] + 14, fc[2]), star, glow=True)
m.cube("flash", "flash_b", (fc[0], fc[1] - 14, fc[2] - 14), (fc[0], fc[1] + 14, fc[2] + 14), star, glow=True)
def puff(k):
    def paint(f, p, u, v, w, hh):
        if f == "down": return pick(SMOKE, .6)
        i = 3.4 - 2 * v / hh if f != "up" else 4
        if h("pf", k, f, u // 4, v // 2) > .75: i += .7
        return pick(SMOKE, i)
    return paint
PUFFS = [(0, 13, 0, 3.4), (7, 9, 2, 2.7), (-6, 11, 3, 2.9), (4, 7, -5, 2.3), (-5, 5, -4, 2.2), (2, 19, 3, 2.6), (9, 3, 3, 1.9), (-2, 16, -4, 2.2)]
for i, (_, _, _, r) in enumerate(PUFFS):
    b, (x, y, z) = f"puff_{i + 1}", MOUTH
    m.bone(b, (x, y, z))
    m.cube(b, "puff_a", (x - r, y - r * .8, z - r), (x + r, y + r * .8, z + r), puff(i))
    m.cube(b, "puff_b", (x - r * .95, y - r * .85, z - r * .95), (x + r * .95, y + r * .85, z + r * .95), puff(i + 9), rot=("y", 45))
    m.cube(b, "puff_c", (x - r * .7, y - r * 1.05, z - r * .7), (x + r * .7, y + r * 1.15, z + r * .7), puff(i + 5), rot=("y", 22.5))
for i in range(7):
    b, (x, y, z) = f"spark_{i + 1}", MOUTH
    m.bone(b, (x, y, z))
    m.cube(b, "spark", (x - .6, y - .6, z - .6), (x + .6, y + .6, z + .6), bubble(AMBER if i % 3 else PINK), glow=True)

# ---------------------------------------------------------------- motion helpers
PARENT = {}
def _link(nodes, parent=None):
    for n in nodes:
        if isinstance(n, dict): PARENT[n["name"]] = parent; _link(n["children"], n["name"])
_link(m.roots)


def sample(keys, t):
    """Same smooth curve as the player."""
    if t <= keys[0][0]: return np.array(keys[0][1], float)
    if t >= keys[-1][0]: return np.array(keys[-1][1], float)
    i = next(n for n, k in enumerate(keys) if k[0] > t)
    a, b = keys[i - 1], keys[i]
    x = (t - a[0]) / (b[0] - a[0])
    p1, p2 = np.array(a[1], float), np.array(b[1], float)
    if len(a) > 2 and a[2] == "linear" and len(b) > 2 and b[2] == "linear": return p1 + (p2 - p1) * x
    p0, p3 = np.array(keys[max(0, i - 2)][1], float), np.array(keys[min(len(keys) - 1, i + 1)][1], float)
    m1, m2 = (p2 - p0) / 2, (p3 - p1) / 2
    return (2 * p1 - 2 * p2 + m1 + m2) * x ** 3 + (-3 * p1 + 3 * p2 - 2 * m1 - m2) * x ** 2 + m1 * x + p1


def matrix(deg):
    x, y, z = np.radians(deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array([[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
                     [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx], [-sy, cy * sx, cy * cx]])


def euler(r, near):
    """Matrix to degrees, choosing the solution closest to the previous key."""
    y = math.asin(max(-1, min(1, -r[2, 0])))
    a = np.degrees([math.atan2(r[2, 1], r[2, 2]), y, math.atan2(r[1, 0], r[0, 0])])
    options = [a, np.array([a[0] + 180, 180 - a[1], a[2] + 180])]
    options = [o - 360 * np.round((o - near) / 360) for o in options]
    return min(options, key=lambda o: np.abs(o - near).sum())


def world(tracks, bone, t):
    """Rotation and pivot position of a bone at time t (scale is ignored)."""
    chain = []
    while bone: chain.append(bone); bone = PARENT[bone]
    R, P, last = np.eye(3), np.zeros(3), np.zeros(3)
    for b in reversed(chain):
        o, ch = np.array(m.bones[b]["origin"], float), tracks.get(b, {})
        P = P + R @ (o - last + (sample(ch["position"], t) if "position" in ch else 0))
        R = R @ matrix(np.array(m.bones[b]["rotation"], float) + (sample(ch["rotation"], t) if "rotation" in ch else 0))
        last = o
    return R, P


def point(tracks, bone, p, t):
    R, P = world(tracks, bone, t)
    return P + R @ (np.array(p, float) - np.array(m.bones[bone]["origin"], float))


unit = lambda v: np.array(v, float) / np.linalg.norm(v)
UPV, FWD = (0, 1, 0), (0, 0, -1)


def frame(keys, t):
    """Hand frame at t: grip point, rotation. keys = (time, grip, up, fingers)."""
    g, up, fw = (sample([(k[0], k[i]) for k in keys], t) for i in (1, 2, 3))
    z = -unit(up)
    y = -unit(fw - (fw @ z) * z)
    return g, np.column_stack([np.cross(y, z), y, z])


def arm(tracks, side, keys, times, pole):
    """Bake one arm so the grip point follows `keys`."""
    s = 1 if side == "r" else -1
    out, near = {f"arm_{side}": [], f"forearm_{side}": [], f"hand_{side}": []}, [np.zeros(3)] * 3
    hinge = None
    for t in times:
        Rp, _ = world(tracks, "torso", t)
        S = point(tracks, "torso", (SH * s, 29, AZ), t)
        g, Rh = frame(keys, t)
        W = g + Rh @ (0, GRIP, 0)
        d = np.linalg.norm(W - S)
        if d > UP + LO - .05: print(f"  reach {side} {t:.2f}s short by {d - UP - LO:.2f}")
        d = min(d, UP + LO - .05)
        ax = unit(W - S)
        pl = np.array(pole, float)
        side_v = unit(pl - (pl @ ax) * ax)
        c = (d * d + UP ** 2 - LO ** 2) / (2 * d)
        E = S + ax * c + side_v * math.sqrt(max(0, UP ** 2 - c * c))
        W = S + ax * d
        yu, yf = -unit(E - S), -unit(W - E)
        x = unit(np.cross(side_v, ax))
        if hinge is None: hinge = 1 if x[0] > 0 else -1  # keep one bending direction for the clip
        x = x * hinge
        Ru, Rf = np.column_stack([x, yu, np.cross(x, yu)]), np.column_stack([x, yf, np.cross(x, yf)])
        for i, (b, R) in enumerate(zip(out, (Rp.T @ Ru, Ru.T @ Rf, Rf.T @ Rh))):
            near[i] = euler(R, near[i])
            out[b].append((t, tuple(near[i])))
    for b, k in out.items(): tracks[b] = {"rotation": k}


def steps(length, rate=12):
    n = round(length * rate)
    return [length * i / n for i in range(n + 1)]


def lin(*keys): return [(t, v if isinstance(v, tuple) else (v, v, v), "linear") for t, v in keys]
HIDE = {"scale": [(0, (0, 0, 0), "linear")]}


def hidden(*names): return {n: dict(HIDE) for n in names}


def flicker(length, n, seed, amp=.22):
    k = [(length * i / n, (1 - amp * .5 * h(seed, i, 1), 1 + amp * (h(seed, i) * 2 - 1), 1 - amp * .5 * h(seed, i, 2))) for i in range(n)]
    lean = [(length * i / n, (8 * (h(seed, i, 3) - .5), 0, 10 * (h(seed, i, 4) - .5))) for i in range(n)]
    return {"scale": k + [(length, k[0][1])], "rotation": lean + [(length, lean[0][1])]}


def rise(t0, dur, lift, sway=1.0, size=1.0):
    """A bubble that leaves the neck, wobbles up and away from the face, and pops."""
    return {"position": [(t0, (0, 0, 0)), (t0 + dur * .33, (.8 + sway * .6, lift * .3, -1)), (t0 + dur * .66, (2.6 - sway * .5, lift * .65, -2.4)), (t0 + dur, (4 + sway * .3, lift, -3.4))],
            "scale": lin((0, 0), (t0, 0), (t0 + dur * .25, size * .8), (t0 + dur * .92, size), (t0 + dur * .96, size * 1.35), (t0 + dur, 0))}


def pops(length, times, size=1.0):
    k = [(0, 0)]
    for t in times: k += [(t, 0), (t + .22, size), (t + .28, size * 1.3), (t + .33, 0)]
    return {"scale": lin(*k, (length, 0))}


def dripping(length, times):
    p, s = [(0, (0, 0, 0), "linear")], [(0, 0)]
    for t in times:
        p += [(t, (0, 0, 0), "linear"), (t + .4, (0, -.2, 0), "linear"), (t + .5, (0, -.8, 0), "linear"), (t + .6, (0, -2.2, 0), "linear"), (t + .62, (0, 0, 0), "linear")]
        s += [(t, 0), (t + .4, 1), (t + .59, 1), (t + .6, 0)]
    return {"position": p + [(length, (0, 0, 0), "linear")], "scale": lin(*s, (length, 0))}


FX_BONES = ["flash"] + [f"puff_{i + 1}" for i in range(len(PUFFS))] + [f"spark_{i + 1}" for i in range(7)]
DROPS = ["drop_1", "drop_2", "drop_3"]
# shared start pose: reading, left hand on the page, right hand on the bench edge
HEAD0 = (-5, 20, 3)
PAGE = ((-12.2, 18.9, -5.2), (.25, 1, .25), (-.35, -.45, -1))
EDGE = ((9.6, 16.4, -3.2), (0, 1, .1), (-.3, -.15, -1))
POLE_R, POLE_L = (1, -.5, .35), (-1, -.5, .35)

# ---------------------------------------------------------------- idle
L = 3.6
T = {
    "torso": {"rotation": wave(L, (1.8, 0, 0)), "position": wave(L, (0, .22, 0), .05)},
    "head": {"rotation": [(0, HEAD0), (.9, (-7, 25, 3)), (1.8, (-8, 27, 2)), (2.5, (-6, 15, 4)), (3.0, (-4, 16, 4)), (L, HEAD0)]},
    "hat_2": {"rotation": wave(L, (2, 0, 2), .15)}, "hat_3": {"rotation": wave(L, (3, 0, 3), .22)},
    "hat_4": {"rotation": wave(L, (4, 0, 5), .3)}, "hat_bell": {"rotation": wave(L, (0, 0, 14), .38)},
    "feather": {"rotation": wave(L, (3, 0, 4), .3)}, "tuft_r": {"rotation": wave(L, (0, 4, 3), .2)}, "tuft_l": {"rotation": wave(L, (0, -4, -3), .2)},
    "moustache_r": {"rotation": wave(L, (0, 0, 4), .3)}, "moustache_l": {"rotation": wave(L, (0, 0, -4), .3)},
    "apron": {"rotation": wave(L, (1.2, 0, 0), .2)},
    "flame": flicker(L, 14, "fl"), "candle_flame": flicker(L, 10, "cf"),
    "drip": dripping(L, (.3, 1.5, 2.7)),
    "simmer_1": pops(L, (.2, 1.7, 2.8)), "simmer_2": pops(L, (.7, 2.2)), "simmer_3": pops(L, (1.2, 3.0)), "simmer_4": pops(L, (.5, 1.9)),
    "bubble_4": rise(.6, 1.9, 9), **hidden("liquid_b", "bubble_1", "bubble_2", "bubble_3", *DROPS, *FX_BONES),
}
ts = steps(L, 8)
arm(T, "r", [(0, *EDGE), (L, *EDGE)], ts, POLE_R)
# the finger slides along a line of the page
arm(T, "l", [(0, *PAGE), (.9, (-13, 18.6, -5.8), *PAGE[1:]), (1.8, (-14.2, 18.2, -5.8), *PAGE[1:]), (2.5, (-12.0, 19.1, -5.2), *PAGE[1:]), (L, *PAGE)], ts, POLE_L)
m.clip("idle", L, "loop", T)

# ---------------------------------------------------------------- brew
L = 6.6
LIP = MOUTH + (0, 1.3, -.3)
POUR_UP = unit((-.92, -.38, 0))
POUR = tuple(LIP - POUR_UP * 3.4)
IN_RACK = (VX, VY, VZ)
T = {
    "alchemist": {"rotation": [(0, (0, 0, 0)), (.9, (0, -9, 0)), (1.3, (0, -9, 0)), (2, (0, -4, 0)), (3.1, (0, -4, 0)), (4.0, (0, -9, 0)), (4.3, (0, -8, 0)), (4.9, (0, -5, 0)), (5.4, (0, -5, 0)), (L, (0, 0, 0))]},
    "torso": {"rotation": [(0, (0, 0, 0)), (.35, (3, 3, 0)), (.95, (0, -11, -6)), (1.25, (0, -11, -6)), (1.8, (3, 4, 2)), (2.3, (1, 9, 2)), (3.1, (0, 9, 2)), (3.5, (3, 0, 0)), (4.05, (0, -11, -6)), (4.3, (0, -14, -4)), (4.85, (-2, -4, 3)), (5.4, (-3, -4, 3)), (6.0, (3, -2, 0)), (L, (0, 0, 0))]},
    "head": {"rotation": [(0, HEAD0), (.3, (0, 4, 0)), (.8, (0, -30, -5)), (1.25, (0, -30, -5)), (1.8, (-4, -28, -3)), (2.2, (-13, -32, 0)), (3.1, (-14, -31, -1)), (3.5, (-4, -28, 0)), (4.0, (0, -32, -5)), (4.4, (-2, -22, 2)), (4.9, (-4, -26, 8)), (5.15, (-7, -28, 4)), (5.4, (-4, -26, 8)), (6.0, (2, 4, 0)), (L, HEAD0)]},
    "hat_2": {"rotation": [(0, (0, 0, 0)), (.9, (4, 0, 4)), (1.4, (-3, 0, -3)), (2.2, (3, 0, 0)), (3.1, (0, 0, 0)), (4.1, (4, 0, 4)), (4.9, (6, 0, -4)), (5.5, (2, 0, 2)), (6.1, (-4, 0, 2)), (L, (0, 0, 0))]},
    "hat_3": {"rotation": [(0, (0, 0, 0)), (1.0, (5, 0, 7)), (1.5, (-5, 0, -5)), (2.4, (4, 0, 2)), (3.2, (0, 0, 0)), (4.2, (5, 0, 7)), (5.0, (7, 0, -6)), (5.6, (0, 0, 3)), (6.2, (-6, 0, 2)), (L, (0, 0, 0))]},
    "hat_4": {"rotation": [(0, (0, 0, 0)), (1.1, (4, 0, 12)), (1.6, (-4, 0, -10)), (2.5, (3, 0, 4)), (3.3, (0, 0, -2)), (4.3, (4, 0, 12)), (5.1, (5, 0, -10)), (5.7, (0, 0, 6)), (6.25, (-6, 0, -5)), (L, (0, 0, 0))]},
    "hat_bell": {"rotation": [(0, (0, 0, 0)), (1.2, (0, 0, 24)), (1.7, (0, 0, -26)), (2.2, (0, 0, 12)), (2.8, (0, 0, -5)), (3.6, (0, 0, 0)), (4.4, (0, 0, 24)), (5.0, (0, 0, -22)), (5.6, (0, 0, 12)), (6.2, (0, 0, -14)), (L, (0, 0, 0))]},
    "feather": {"rotation": wave(L, (5, 0, 6), .3, cycles=3)}, "tuft_r": {"rotation": wave(L, (0, 6, 4), .2, cycles=3)}, "tuft_l": {"rotation": wave(L, (0, -6, -4), .2, cycles=3)},
    "moustache_r": {"rotation": wave(L, (0, 0, 5), .1, cycles=4)}, "moustache_l": {"rotation": wave(L, (0, 0, -5), .1, cycles=4)},
    "apron": {"rotation": wave(L, (2, 0, 0), .3, cycles=2)},
    "flame": flicker(L, 26, "fw", .3), "candle_flame": flicker(L, 18, "cw"),
    "drip": dripping(L, (.4, 1.6, 2.8, 4.0, 5.2)),
    "liquid_b": {"scale": lin((0, 0), (2.62, 0), (2.64, (1, .03, 1)), (2.8, (1, .35, 1)), (3.0, (1, .55, 1)), (3.35, (1, 1, 1)), (5.3, (1, 1, 1)), (6.25, (1, .04, 1)), (6.27, 0), (L, 0))},
    "flask": {"rotation": [(0, (0, 0, 0)), (2.6, (0, 0, 0)), (2.75, (0, 0, 2)), (2.9, (0, 0, -2)), (3.05, (1, 0, 2)), (3.2, (0, 0, -1.5)), (3.35, (0, 0, 1.5)), (3.6, (0, 0, 0)), (L, (0, 0, 0))]},
    "simmer_1": pops(L, (.2, 1.5, 2.65, 3.1, 3.5, 3.9, 4.4, 5.0), 1.2), "simmer_2": pops(L, (.9, 2.1, 2.8, 3.2, 3.7, 4.2, 4.8), 1.3),
    "simmer_3": pops(L, (.5, 2.75, 3.15, 3.6, 4.1, 4.6, 5.4), 1.3), "simmer_4": pops(L, (1.2, 2.95, 3.4, 3.8, 4.3, 5.9), 1.2),
    "bubble_1": rise(2.9, 1.5, 12, 1.2, 1.2), "bubble_2": rise(3.2, 1.6, 15, -1.6), "bubble_3": rise(3.7, 1.5, 11, 1.4), "bubble_4": rise(4.6, 1.5, 9),
    **hidden(*FX_BONES),
}
right = [(0, *EDGE), (.4, (12.6, 24, -3.2), UPV, (.1, -.2, -1)), (.72, (VX, 22, VZ + 1.8), UPV, (.1, -.1, -1)), (.95, IN_RACK, UPV, (.1, -.1, -1)),
         (1.12, IN_RACK, UPV, (.1, -.1, -1)), (1.4, (VX - .1, 26.6, VZ), UPV, (.05, -.1, -1)), (1.9, (13.6, 34.4, -8.4), (-.1, 1, 0), (-.1, 0, -1)),
         (2.2, (12.6, 33.8, FZ), (-.6, .7, 0), (-.1, .05, -1)), (2.42, POUR, POUR_UP, (-.1, .1, -1)), (2.7, POUR, POUR_UP, (-.1, .1, -1)), (3.0, POUR, POUR_UP, (-.1, .1, -1)),
         (3.3, (13.2, 34, -8.4), (-.1, 1, 0), (0, 0, -1)), (3.7, (VX, 26.6, VZ), UPV, (.05, -.1, -1)), (4.0, IN_RACK, UPV, (.1, -.1, -1)), (4.15, IN_RACK, UPV, (.1, -.1, -1)),
         (4.4, (13.8, 22.4, VZ + 2.6), UPV, (.1, -.1, -1)), (4.85, (12.8, 17.2, -3.8), EDGE[1], EDGE[2]), (5.4, (12.8, 17.2, -3.8), EDGE[1], EDGE[2]), (6.0, (11.4, 18.8, -2.6), EDGE[1], EDGE[2]), (L, *EDGE)]
ts = steps(L, 14)
arm(T, "r", right, ts, POLE_R)
def rim_at(t): return tuple(point(T, "goggles", (-6.2, 35.4 + LIFT[1], HZ - 5.6 + LIFT[2]), t))
ADJ = ((0, .9, -.45), (.75, .45, .3))
arm(T, "l", [(0, *PAGE), (.5, (-12.0, 19.1, -5.4), *PAGE[1:]), (3.9, (-12.0, 19.1, -5.4), *PAGE[1:]), (4.35, (-13, 26, -8), UPV, (.2, .4, -1)), (4.8, rim_at(4.8), *ADJ), (5.0, rim_at(5.0), *ADJ), (5.2, rim_at(5.2), *ADJ), (5.45, rim_at(5.45), *ADJ),
               (5.9, (-13, 26, -7.4), UPV, (.2, .4, -1)), (6.4, (-12.3, 19.4, -5.6), *PAGE[1:]), (L, *PAGE)], ts, POLE_L)
# the vial is baked from the hand between grab and release
pos, rot, near = [(0, (0, 0, 0), "linear")], [(0, (0, 0, 0), "linear")], np.zeros(3)
_, R0 = frame(right, 1.05)
_, R1 = frame(right, 4.05)
for t in ts:
    if not 1.0 <= t <= 4.1: continue
    g, Rh = frame(right, t)
    near = euler(Rh @ R0.T, near)
    pos.append((t, tuple(g - np.array(IN_RACK)), "linear")); rot.append((t, tuple(near), "linear"))
T["vial"] = {"position": pos + [(4.15, (0, 0, 0), "linear"), (L, (0, 0, 0), "linear")], "rotation": rot + [(4.15, (0, 0, 0), "linear"), (L, (0, 0, 0), "linear")]}
for n, t0 in zip(DROPS, (2.3, 2.6, 2.9)):  # swell on the lip, fall, vanish in the liquid
    fall = [(t0 + .14 + .3 * k / 5, (0, -7.4 * (k / 5) ** 2, 0), "linear") for k in range(6)]
    T[n] = {"position": [(0, (0, 0, 0), "linear"), (t0 + .1, (0, 0, 0), "linear"), *fall], "scale": lin((0, 0), (t0, 0), (t0 + .12, 1), (t0 + .42, 1), (t0 + .44, 0), (L, 0))}
m.clip("brew", L, "loop", T)

# ---------------------------------------------------------------- eureka
L, B = 3.2, .5  # B = moment of the blast
T = {
    "alchemist": {"position": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .14, (0, 2.6, 1.4)), (B + .3, (0, 0, 2.6)), (B + .42, (0, 0, 2.6)), (1.4, (0, 0, 2.4)), (1.72, (0, 0, 1.6)), (1.86, (0, 1.8, 1)), (2.02, (0, 0, .8)), (L, (0, 0, .8))],
                  "rotation": [(0, (0, 0, 0)), (.35, (0, -6, 0)), (B, (0, -6, 0)), (B + .3, (0, 5, 0)), (1.5, (0, 2, 0)), (1.9, (0, -4, 0)), (L, (0, -4, 0))]},
    "torso": {"rotation": [(0, (0, 0, 0)), (.32, (-3, -8, 5)), (B, (-3, -8, 5)), (B + .16, (30, 6, 3)), (B + .36, (24, 5, 2)), (1.1, (8, 2, 0)), (1.4, (4, 0, 0)), (1.68, (-3, 4, 0)), (1.88, (21, -8, -3)), (2.05, (15, -7, -2)), (2.45, (18, -7, -3)), (2.8, (15, -7, -2)), (L, (16, -7, -2))]},
    "head": {"rotation": [(0, HEAD0), (.3, (-6, -16, 4)), (B, (-7, -16, 6)), (B + .14, (-8, -4, 0)), (B + .3, (16, 0, -4)), (.98, (-6, -8, 4)), (1.12, (-4, 10, -3)), (1.26, (-4, -10, 3)), (1.42, (-4, -6, 0)), (1.68, (-12, 0, 0)), (1.9, (10, -8, 10)), (2.2, (5, -8, 4)), (2.5, (7, -8, 9)), (2.8, (5, -8, 5)), (L, (6, -8, 7))]},
    "hat": {"position": [(0, (0, 0, 0)), (B + .04, (0, 0, 0)), (B + .22, (0, 4.8, 1)), (B + .36, (0, 5.8, 1.4)), (B + .5, (0, 4.4, 1)), (B + .64, (0, .4, 0)), (B + .72, (0, 0, 0)), (1.76, (0, 0, 0)), (1.92, (0, 1.6, 0)), (2.08, (0, 0, 0)), (L, (0, 0, 0))],
            "rotation": [(0, (0, 0, 0)), (B + .04, (0, 0, 0)), (B + .22, (10, 20, -16)), (B + .4, (4, 40, -26)), (B + .64, (0, 16, -11)), (B + .8, (0, 12, -7)), (1.8, (0, 12, -7)), (L, (0, 12, -7))],
            "scale": [(0, (1, 1, 1)), (B, (1, 1, 1)), (B + .2, (.92, 1.16, .92)), (B + .5, (1, 1, 1)), (B + .68, (1.12, .8, 1.12)), (B + .84, (.97, 1.05, .97)), (1.5, (1, 1, 1)), (L, (1, 1, 1))]},
    "hat_2": {"rotation": [(0, (0, 0, 0)), (B, (6, 0, 0)), (B + .2, (-14, 0, -8)), (B + .5, (12, 0, 10)), (B + .75, (-10, 0, -6)), (1.2, (4, 0, 2)), (1.7, (6, 0, 0)), (1.95, (-10, 0, -6)), (2.25, (6, 0, 4)), (2.6, (-2, 0, -2)), (L, (0, 0, 0))]},
    "hat_3": {"rotation": [(0, (0, 0, 0)), (B, (8, 0, 0)), (B + .24, (-18, 0, -14)), (B + .55, (16, 0, 14)), (B + .8, (-14, 0, -10)), (1.3, (4, 0, 4)), (1.75, (8, 0, 0)), (2.0, (-14, 0, -10)), (2.3, (8, 0, 8)), (2.65, (-3, 0, -3)), (L, (0, 0, 0))]},
    "hat_4": {"rotation": [(0, (0, 0, 0)), (B, (4, 0, 6)), (B + .26, (0, 0, -40)), (B + .6, (0, 0, 20)), (B + .85, (0, 0, -20)), (1.35, (0, 0, 6)), (1.8, (0, 0, 8)), (2.05, (0, 0, -26)), (2.35, (0, 0, 14)), (2.7, (0, 0, -5)), (L, (0, 0, 0))]},
    "hat_bell": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 10)), (B + .3, (0, 0, -60)), (B + .65, (0, 0, 40)), (1.0, (0, 0, -26)), (1.5, (0, 0, 10)), (2.1, (0, 0, -40)), (2.4, (0, 0, 24)), (2.75, (0, 0, -10)), (L, (0, 0, 0))]},
    "feather": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .2, (0, 0, 24)), (B + .5, (0, 0, -22)), (B + .75, (0, 0, 16)), (1.2, (0, 0, -6)), (1.7, (0, 0, 0)), (1.95, (0, 0, 16)), (2.25, (0, 0, -12)), (2.6, (0, 0, 5)), (L, (0, 0, 0))]},
    "goggles": {"position": [(0, (0, 0, 0)), (B + .06, (0, 0, 0)), (B + .2, (0, 2.3, -2.2)), (B + .34, (0, 2.0, -2.4)), (B + .52, (0, -.7, -.4)), (B + .62, (0, 0, 0)), (L, (0, 0, 0))],
                "rotation": [(0, (0, 0, 0)), (B + .06, (0, 0, 0)), (B + .24, (12, 0, 10)), (B + .52, (-4, 0, -5)), (B + .66, (0, 0, 0)), (L, (0, 0, 0))]},
    "tuft_r": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .14, (0, -26, 34)), (B + .4, (0, -10, 14)), (B + .7, (0, 6, -8)), (1.4, (0, 0, 0)), (1.9, (0, 0, -20)), (2.2, (0, 0, 10)), (L, (0, 0, 0))]},
    "tuft_l": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .14, (0, 26, -34)), (B + .4, (0, 10, -14)), (B + .7, (0, -6, 8)), (1.4, (0, 0, 0)), (1.9, (0, 0, 20)), (2.2, (0, 0, -10)), (L, (0, 0, 0))]},
    "moustache_r": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .12, (0, 0, 48)), (B + .4, (0, 0, 30)), (B + .7, (0, 0, -8)), (1.3, (0, 0, 0)), (1.92, (0, 0, 22)), (2.3, (0, 0, 14)), (2.6, (0, 0, 19)), (L, (0, 0, 16))]},
    "moustache_l": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .12, (0, 0, -48)), (B + .4, (0, 0, -30)), (B + .7, (0, 0, 8)), (1.3, (0, 0, 0)), (1.92, (0, 0, -22)), (2.3, (0, 0, -14)), (2.6, (0, 0, -19)), (L, (0, 0, -16))]},
    "apron": {"rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .2, (-5, 0, 0)), (B + .5, (3, 0, 0)), (1.2, (0, 0, 0)), (1.95, (-4, 0, 0)), (2.3, (1, 0, 0)), (L, (0, 0, 0))]},
    "flame": {"scale": lin((0, 1), (.3, 1.2), (B, .8), (B + .08, (1.3, 1.7, 1.3)), (B + .5, 1), (1.4, (.9, 1.15, .9)), (1.9, 1), (2.4, (.9, 1.2, .9)), (2.8, .95), (L, 1))},
    "candle_flame": {"scale": lin((0, 1), (B, 1.05), (B + .1, (.5, .3, .5)), (B + .4, (.8, .6, .8)), (1.4, (1, 1.15, 1)), (1.9, .95), (2.5, (1, 1.1, 1)), (L, 1)),
                     "rotation": [(0, (0, 0, 0)), (B, (0, 0, 0)), (B + .1, (0, 0, 40)), (B + .5, (0, 0, -8)), (1.4, (0, 0, 0)), (L, (0, 0, 0))]},
    "flask": {"rotation": [(0, (0, 0, 0)), (.15, (0, 0, 2)), (.22, (0, 0, -2)), (.29, (0, 0, 3)), (.36, (0, 0, -3)), (.43, (0, 0, 4)), (B, (0, 0, -3)), (B + .15, (0, 0, 5)), (B + .3, (0, 0, -3)), (B + .5, (0, 0, 1)), (1.3, (0, 0, 0)), (L, (0, 0, 0))]},
    "liquid_b": {"scale": lin((0, 0), (.12, 0), (.14, (1, .04, 1)), (.42, (1, 1, 1)), (L, (1, 1, 1)))},
    "flash": {"scale": lin((0, 0), (B - .06, 0), (B, .35), (B + .08, 1.15), (B + .18, .95), (B + .3, 0)), "rotation": lin((0, (0, 0, 0)), (B, (0, 0, 0)), (B + .28, (0, 0, 24)))},
    "drip": dripping(L, (.9, 2.1)),
    "simmer_1": pops(L, (.1, .8, 1.4, 2.0, 2.7), 1.3), "simmer_2": pops(L, (.05, 1.1, 1.7, 2.4), 1.3), "simmer_3": pops(L, (.15, .95, 1.9), 1.3), "simmer_4": pops(L, (.02, 1.25, 2.2), 1.2),
    "bubble_1": rise(1.5, 1.4, 11, 1.2), "bubble_2": rise(2.0, 1.1, 9, -1.2), **hidden("bubble_3", "bubble_4", *DROPS),
}
for i, (x, y, z, r) in enumerate(PUFFS):
    t0, turn = B + .02 + .025 * i, 50 * (h("pt", i) - .5)
    end = 1.75 + .1 * (i % 4)
    T[f"puff_{i + 1}"] = {"position": [(0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + .14, (x * .75, y * .6, z * .75)), (t0 + .4, (x, y * .9, z)), (t0 + .85, (x * 1.12, y + 2.5, z * 1.1)), (end, (x * 1.2, y + 5, z * 1.15))],
                          "rotation": [(0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + .4, (0, turn, turn * .3)), (end, (0, turn * 2, turn * .5))],
                          "scale": lin((0, 0), (t0, 0), (t0 + .12, 1.15), (t0 + .22, 1), (t0 + .6, .92), (t0 + .9, .6), (end, 0))}
for i in range(7):
    a, sp = i * 2 * math.pi / 7 + .4, 8 + 5 * h("sp", i)
    up, dur = 22 + 10 * h("su", i), .95
    keys = [(B + dur * k / 6, (math.cos(a) * sp * k / 6 * dur * 1.3, up * (k / 6 * dur) - 26 * (k / 6 * dur) ** 2, math.sin(a) * sp * k / 6 * dur * 1.3)) for k in range(7)]
    T[f"spark_{i + 1}"] = {"position": [(0, (0, 0, 0)), *keys], "scale": lin((0, 0), (B, 0), (B + .05, 1.2), (B + .6, .8), (B + dur, 0))}
ts = steps(L, 20)
CHEER = unit((.58, .8, -.12))
def cheer(t, k):
    """Fist held at k of the full arm length above the shoulder."""
    g = point(T, "torso", (SH, 29, AZ), t) + CHEER * (UP + LO + GRIP) * k
    return t, tuple(g), (-.3, .1, -1), tuple(CHEER)
arm(T, "r", [(0, *EDGE), (.35, (11.4, 16.8, -3.6), *EDGE[1:]), (B, (11.4, 17, -3.6), *EDGE[1:]), (B + .16, (18, 29.5, 1), (0, 1, .3), (.8, .3, -.6)), (B + .36, (17.5, 27.5, 1), (0, 1, .3), (.8, .1, -.7)),
               (1.1, (13.5, 22, -2), UPV, (.3, -.2, -1)), (1.4, (12, 21, -2), UPV, (.1, -.2, -1)), (1.68, (12, 19.5, -1.5), (-.2, .8, -.4), (.1, -.1, -1)), (1.78, (15.5, 30, -4), (-.3, .6, -.8), (.2, .7, -.7)),
               cheer(1.88, .965), cheer(2.0, .93), cheer(2.2, .975), cheer(2.4, .92), cheer(2.6, .975), cheer(2.8, .955), cheer(L, .975)], ts, POLE_R)
arm(T, "l", [(0, *PAGE), (.35, (-12.2, 19.0, -5.6), *PAGE[1:]), (B, (-12.2, 19.0, -5.6), *PAGE[1:]), (B + .16, (-18, 30, 1), (0, 1, .3), (-.8, .3, -.6)), (B + .36, (-17.5, 28, 1), (0, 1, .3), (-.8, .1, -.7)),
               (1.1, (-13.5, 23, -2), UPV, (-.3, -.2, -1)), (1.4, (-12.5, 21, -2), UPV, (0, -.2, -1)), (1.68, (-12, 20, -1.5), UPV, (0, -.2, -1)), (1.9, (-13, 27, -5), (.3, 1, -.3), (.2, .3, -1)), (2.05, (-12.6, 25.4, -4.6), (.3, 1, -.3), (.2, .3, -1)), (2.4, (-12.6, 26, -4.6), (.3, 1, -.3), (.2, .3, -1)), (L, (-12.6, 25.7, -4.6), (.3, 1, -.3), (.2, .3, -1))], ts, POLE_L)
m.clip("eureka", L, "once", T)

# The tree in the file. A scene in three parts: the bench with the still, the shelf, and the man between them.
arrange(m, """
hitbox [30 50 38]
alchemist
  torso
    head
      goggles
      hat
        hat_fold = hat_2
          hat_fold2 = hat_3
            hat_tip = hat_4
              bell = hat_bell
        feather
      moustache_right = moustache_r
      moustache_left = moustache_l
      hair_right = tuft_r
      hair_left = tuft_l
    arm_right = arm_r
      forearm_right = forearm_r
        hand_right = hand_r
    arm_left = arm_l
      forearm_left = forearm_l
        hand_left = hand_l
  apron
bench = bench + rack + mortar + candle
  book
  candle_flame
  still = apparatus + coil
    burner_flame = flame
    drip
    flask
      potion_green = liquid_a
      potion_gold = liquid_b
      boiling = simmer_1
      boiling2 = simmer_2
      boiling3 = simmer_3
      boiling4 = simmer_4
shelf = shelf + floor
vial
pouring
  drop = drop_1
  drop2 = drop_2
  drop3 = drop_3
steam
  bubble = bubble_1
  bubble2 = bubble_2
  bubble3 = bubble_3
  bubble4 = bubble_4
bang
  flash
  smoke = puff_1
  smoke2 = puff_2
  smoke3 = puff_3
  smoke4 = puff_4
  smoke5 = puff_5
  smoke6 = puff_6
  smoke7 = puff_7
  smoke8 = puff_8
  spark = spark_1
  spark2 = spark_2
  spark3 = spark_3
  spark4 = spark_4
  spark5 = spark_5
  spark6 = spark_6
  spark7 = spark_7
""")
m.save(str(HERE.parent / "models" / "alchemist.bbmodel"))

"""Crescent Horn: a water-buffalo warlord of the flooded fields. Bronze drum on the back, plough blade on a pole.

Run `python3 -B boss_beast.py`; it writes ../models/boss_beast.bbmodel. Units: 16 = one block, front is north (-Z).
"""
import math
import os

from bossb_craft import CLEAR, HERE, Craft, Limb, Motion, Spring, ankle, arrange, fight, h, pick, ramp

BLOCKOUT = bool(os.environ.get("BLOCKOUT"))
m = Craft("boss_beast", density=2)

# ---------------------------------------------------------------- colours, dark to light
HIDE = ramp("1f1c2a", "2f2a3b", "433c4f", "5a5164", "75697a", "94867f")
PALE = ramp("7d6a66", "a08a7c", "c4ad95", "e2d0b2", "f6ead0")
MANE = ramp("3a1016", "611c1a", "8d2f1c", "b84c22", "dc7430", "f5a552")
HORN = ramp("2a2024", "493a38", "74604f", "a08a6c", "cdb88e", "f0e2bb")
BRONZE = ramp("3d2413", "6b421c", "9d6a26", "cc9637", "eec35c", "ffeaa0")
PATINA = ramp("123c3c", "1d5c56", "2f8072", "56a78f", "93cfb0")
CLOTH = ramp("0f1a3c", "182a5c", "24407f", "3a5da3", "6c90c6")
CREAM = ramp("9c8a72", "c8b795", "e9dcba", "fbf4dc")
BAMBOO = ramp("5e431c", "8c6a2a", "b8923e", "dab75c", "f3dc90")
ROPE = ramp("6b5436", "967a4c", "c0a26a", "e2c98f")
IRON = ramp("1d212a", "323944", "505a67", "77838f", "a5b0b8", "dfe7ea")
HOOF = ramp("15121a", "26212a", "3d353c", "5b4f50")
GUM = ramp("3d0f1c", "6d1d2c", "a03842", "cc5f5c")
TOOTH = ramp("a8936a", "d9c795", "f7ecc8")
MOON = ramp("1f7fb8", "4cc0e4", "8fe9f4", "d0fbff", "ffffff")
RAGE = ramp("8a0f12", "d42a16", "ff6a22", "ffb54a", "fff1b8")
MUD = ramp("2a1d18", "422f24", "5e4532", "7d6044", "a08560")
WATER = ramp("1c5a78", "2f86a0", "5fb8c4", "aee6e2", "f0ffff")
SHOOT = ramp("2c5a1c", "4a8a28", "7dba3c", "b8e066")
VERT = ("north", "south", "east", "west")
sin, cos, pi = math.sin, math.cos, math.pi


def across(f, p):
    return p[2] if f in ("east", "west") else p[0]


def shade(f):
    return .6 if f == "up" else -1 if f == "down" else 0


# ---------------------------------------------------------------- paint
def hide(seed, i=2.4, r=HIDE, scars=0, belly=None):
    """Thick skin: broad soft patches, folds near the ends, a few short hairs."""
    def paint(f, p, u, v, w, hh):
        n = sin(u * .23 + h(seed) * 9 + 1.4 * sin(v * .16)) + sin(v * .29 + h(seed, 1) * 9 + 1.2 * sin(u * .19))
        x = i + shade(f) + (.55 if n > .9 else -.6 if n < -.95 else 0) + .45 - .9 * v / hh
        if f in VERT:
            fold = (v + 1.5 * sin(u * .3 + h(seed, f))) % 13
            if fold < 1 and (v < hh * .3 or v > hh * .72):
                x -= .9
            if h(seed, f, u // 2, v // 5) > .93:
                x += .8 if v % 5 < 3 else 0                                   # hair
        for k in range(scars):
            cx, cy, a = w * (.25 + .5 * h(seed, f, k)), hh * (.25 + .5 * h(seed, f, k, 1)), .5 + h(seed, k, 2)
            along, off = (u - cx) * cos(a) + (v - cy) * sin(a), -(u - cx) * sin(a) + (v - cy) * cos(a)
            if abs(along) < 6 + 4 * h(seed, k, 3) and abs(off) < .9:
                return pick(PALE, 1.6 if off < 0 else .6)
        return pick(r, x)
    return paint


def fur(r, seed, i=2.4, strand=3, long=9):
    """Layered locks: every lock has a lit tip and a dark root under the lock above it."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"):                                             # locks lie back over the top
            u, v, hh = u + 2 * h(seed, v // 9), v, max(hh, 12)
        c = u + 1.2 * sin(v * .3 + h(seed, f) * 5)
        k = math.floor(c / strand)
        q = ((v + long * h(seed, f, k)) % long) / long
        side = (c / strand - k)
        x = i - 1.3 + 2.4 * q - (.9 if side > .7 else 0) + .3 - .5 * v / hh
        return pick(r, x)
    return paint


def fringe(r, seed, i=3.0, depth=.5, step=5, up=False, lean=0.0):
    """Cut-out locks with pointed, uneven ends."""
    def paint(f, p, u, v, w, hh):
        vv = hh - 1 - v if up else v
        c = u + lean * vv
        k = math.floor(c / step)
        mid = abs((c / step - k) - .5) * 2
        end = hh * (1 - depth * h(seed, k)) - mid ** 1.6 * step * 1.5
        if vv > end:
            return CLEAR
        return pick(r, i - 1.7 * (1 - vv / max(end, 1)) + .5 + (.7 if .1 < (c / step - k) < .45 else -.5 if mid > .75 else 0))
    return paint


def bronze(seed, i=2.6, patina=.5):
    """Cast bronze: warm where hands rub it, green where water stands."""
    def paint(f, p, u, v, w, hh):
        edge = min(u, w - 1 - u, v, hh - 1 - v)
        x = i + shade(f) * .8 + (1.4 if v == 0 or u == 0 else -1 if v == hh - 1 or u == w - 1 else 0)
        if edge > 0 and h(seed, f, u // 4, v // 3) + .25 * v / hh > 1.12 - patina * .5:
            return pick(PATINA, 1.6 + 1.4 * h(seed, u // 2, v // 2))
        return pick(BRONZE, x + (.6 if (u + v) % 17 in (6, 7) else 0))
    return paint


def drum_face(cx, cy, radius, axes=(0, 1)):
    """Star in the middle, rings of rays, birds as small wedges, dots: laid out like a cast drum head, drawn new."""
    def paint(f, p, u, v, w, hh):
        a, b = p[axes[0]] - cx, p[axes[1]] - cy
        d, t = math.hypot(a, b) / radius, math.degrees(math.atan2(b, a)) % 360
        if d > 1:
            return CLEAR
        if d < .3:
            ray = abs((t % 36) - 18) / 18
            return pick(BRONZE, 5 if d < .1 + .2 * ray else 1)
        for edge in (.32, .5, .72, .93):
            if abs(d - edge) < .022:
                return pick(BRONZE, 4.4)
        if d < .5:
            return pick(BRONZE, 3.6 if (t % 15) < 7 else 1.4)
        if d < .72:
            q = (t % 45) / 45
            return pick(BRONZE, 4.2) if abs((d - .61) * 9) < (1 - q) * .8 and q < .85 else pick(PATINA, 1.2 + (h("df", u // 3, v // 3) > .6))
        if d < .93:
            return pick(BRONZE, 4 if (t % 12) < 5 and .78 < d < .87 else 1.8)
        return pick(BRONZE, 3 + (.9 if b > 0 else -.6))
    return paint


def weave(seed, i=2.4, r=BAMBOO):
    """Split bamboo, over one and under one."""
    def paint(f, p, u, v, w, hh):
        a, b = (u // 4), (v // 3)
        over = (a + b) % 2
        if min(u, w - 1 - u, v, hh - 1 - v) < 2:
            return pick(r, i - .8 + (1.6 if v < 1 or u < 1 else 0))
        x = i + shade(f) * .7 + (.9 if over else -.5) + (.6 if (v % 3 == 0 and over) or (u % 4 == 0 and not over) else -.9 if (v % 3 == 2 and over) or (u % 4 == 3 and not over) else 0)
        return pick(r, x)
    return paint


def cloth(seed, i=2, hem=6, ragged=False):
    """Indigo cloth with a resist-dyed border: rice grains and a water line."""
    def paint(f, p, u, v, w, hh):
        if ragged and v > hh - 1 - 7 * h(seed, u // 3) - 2 * h(seed, u):
            return CLEAR
        fold = sin(across(f, p) * 1.1 + h(seed) * 6 + .3 * sin(p[1] * .4))
        x = i + shade(f) + (.8 if fold > .6 else -.9 if fold < -.55 else 0) + .3 - .6 * v / hh
        k = hh - v - (8 if ragged else 0)
        if 3 <= k < 3 + hem * 2:
            q = k - 3
            if q in (0, hem * 2 - 1) or (abs(q - hem + .5) < 3 - abs((u % 8) - 3.5) * .9):
                return pick(CREAM, 2 + (.6 if fold > .6 else -.8 if fold < -.55 else 0))
        return pick(CLOTH, x)
    return paint


def rope(axis=0, i=2):
    def paint(f, p, u, v, w, hh):
        return pick(ROPE, i + ((u if axis == 0 else v) + (v if axis == 0 else u)) % 5 * .5 - 1 + shade(f) * .5)
    return paint


def horn_paint(tip=0.0):
    """Growth rings, close together at the root; pale worn tip."""
    def paint(f, p, u, v, w, hh):
        x = abs(p[0])
        ring = (x * 1.6 + p[1] * .5) % 4
        worn = max(0, min(1, (p[1] - tip) / 16)) if tip else 0
        return pick(HORN, 1.6 + 2.4 * worn + (.8 if ring < 1 else -.7 if ring > 3 else 0) + shade(f) * .6)
    return paint


def iron(seed, i=2.4):
    def paint(f, p, u, v, w, hh):
        x = i + shade(f) * .5 + (1.3 if v == 0 or u == 0 else -1 if v == hh - 1 or u == w - 1 else 0)
        n = h(seed, f, u // 3, v // 2)
        return pick(IRON, x + (.8 if n > .85 else -.8 if n < .13 else 0))
    return paint


def wood(i=2):
    def paint(f, p, u, v, w, hh):
        return pick(MUD, i + (.9 if h("pole", u, v // 7) > .7 else -.7 if h("pole", u, v // 7) < .2 else 0) + (.6 if u == 0 else -.6 if u == w - 1 else 0))
    return paint


def disc(c, radius, paint, axes=(0, 1), inner=0.0):
    def cut(f, p, u, v, w, hh):
        a, b = p[axes[0]] - c[0], p[axes[1]] - c[1]
        d = math.hypot(a, b) / radius
        return paint(d, math.degrees(math.atan2(b, a)) % 360) if inner <= d <= 1 else CLEAR
    return cut


if BLOCKOUT:
    grey = (120, 126, 140, 255)
    real_cube = m.cube

    def flat_cube(bone, name, lo, hi, paint, **kw):
        if not bone.startswith(("fx_", "rage_", "eye_")):
            real_cube(bone, name, lo, hi, lambda *a: CLEAR if paint(*a)[3] == 0 else grey, **kw)
    m.cube = flat_cube


def prism(bone, name, c, radius, depth, axis, paint, **kw):
    half = radius * math.tan(math.radians(22.5))
    a, b = [n for n in (0, 1, 2) if n != axis]
    for k, (ra, rb, turn) in enumerate(((radius, half, 0), (half, radius, 0), (radius, half, 45), (half, radius, 45))):
        lo, hi = list(c), list(c)
        lo[a] -= ra; hi[a] += ra
        lo[b] -= rb; hi[b] += rb
        lo[axis] -= depth / 2 - .02 * k; hi[axis] += depth / 2 - .02 * k
        m.cube(bone, name, lo, hi, paint, rot=("xyz"[axis], turn) if turn else None, origin=c, **kw)


# ================================================================ skeleton (legs and arms hang straight; the rest pose bends them)
m.bone("root", (0, 0, 0))                       # stays on the floor and carries the effects
m.bone("mover", (0, 0, 0), "root")              # carries leaps and falls
m.bone("hips", (0, 32, 3), "mover")
m.pair("thigh_r", (8.5, 31, 3), "hips")
m.pair("shin_r", (8.5, 16, 3), "thigh_r")
m.pair("foot_r", (8.5, 3, 3), "shin_r")
m.bone("body", (0, 35, 3), "hips")
m.bone("chest", (0, 45, 3), "body")

# ---------------------------------------------------------------- hips, legs
m.cube("hips", "pelvis", (-10, 26, -4), (10, 37, 10), hide("pel", 1.8))
m.cube("hips", "rope_belt", (-10.8, 34, -4.8), (10.8, 37.4, 10.8), rope())
m.bone("cloth_f", (0, 35, -5), "hips")
m.cube("cloth_f", "loin_front", (-7, 12, -5.4), (7, 36, -5.4), cloth("lf", ragged=True))
m.bone("cloth_b", (0, 35, 11), "hips")
m.cube("cloth_b", "loin_back", (-8, 14, 11.2), (8, 36, 11.2), cloth("lb", ragged=True))
m.pair("armor_hip_r", (10, 36, 3), "hips")
m.cube("armor_hip_r", "tasset", (10, 21, -5), (12, 37, 11), weave("ta"), both=True, rot=("z", 22.5), origin=(10, 36, 3))
m.cube("thigh_r", "thigh", (3.4, 13.4, -3.6), (14, 34, 10), hide("th", 2.2, scars=1), both=True)
m.cube("shin_r", "shin", (5, 1, -.4), (12, 17.4, 7.4), hide("sh", 1.8), both=True)
m.cube("shin_r", "shag", (4, -1.6, -1.6), (13, 9, 8.8), fringe(MANE, "sg", 2.6, .45), both=True, skip=("up", "down"))
m.cube("foot_r", "hoof_out", (8.9, -4, -6), (13.4, 3.4, 7), lambda f, p, u, v, w, hh: pick(HOOF, 2 + shade(f) + (1 if v < 2 else -.6 if v % 5 == 4 else 0)), both=True)
m.cube("foot_r", "hoof_in", (3.6, -4, -5.4), (8.1, 3.4, 7), lambda f, p, u, v, w, hh: pick(HOOF, 1.8 + shade(f) + (1 if v < 2 else -.6 if v % 5 == 4 else 0)), both=True)
m.pair("armor_shin_r", (8.5, 14, 0), "shin_r")
m.cube("armor_shin_r", "greave", (4.2, 7, -2.6), (12.8, 19, 2), bronze("gr", 2.6), both=True, rot=("x", -22.5), origin=(8.5, 14, 0))

# ---------------------------------------------------------------- torso
m.cube("body", "belly", (-10.6, 33, -5.4), (10.6, 48, 10.4), hide("be", 2.4, scars=1))
CH = "chest"


def chest_paint(f, p, u, v, w, hh):
    """Two pale bands under the throat, as on the real animal."""
    x, y = abs(p[0]), p[1]
    if f == "north":
        for top, thick in ((60, 2.6), (54.5, 1.8)):
            line = top - x * .42 + .5 * sin(p[0] * 1.7)
            if line - thick < y < line and x < 13:
                return pick(PALE, 3 - 1.6 * (line - y) / thick)
        if abs(x) < .4 and y < 57:
            return pick(HIDE, .8)
    return hide("ch", 2.5, scars=2)(f, p, u, v, w, hh)


m.cube(CH, "ribs", (-17, 44, -9), (17, 66, 13), chest_paint)
m.cube(CH, "hump", (-14, 58, -8), (14, 73, 12), fur(MANE, "hu", 2.2), rot=("x", 22.5), origin=(0, 62, 4))
m.cube(CH, "strap", (-17.6, 43.4, -9.6), (17.6, 66.6, 13.6), lambda f, p, u, v, w, hh: CLEAR if f in ("up", "down") or abs((p[1] - 55) - (p[0] * .55 if f in ("north", "south") else (9.3 if p[0] > 0 else -9.3))) > 2.4 else pick(CREAM, 2.4) if (u // 2 + v // 2) % 5 == 0 else pick(CLOTH, 2.2 + (.8 if v % 9 < 2 else 0)), skip=("up", "down"))
m.bone("armor_chest", (-8, 52, -10), "chest")
m.cube("armor_chest", "plate", (-15.4, 45, -10.6), (-1.4, 59, -9.4), drum_face(-8.4, 52, 7, (0, 1)), skip=("up", "down", "east", "west"))
m.cube("armor_chest", "boss", (-11.4, 49, -12), (-5.4, 55, -10.2), bronze("bs", 3.2), rot=("z", 45), origin=(-8.4, 52, -11))

# mane: planes down the spine, a second set stands up in the second phase
m.bone("mane", (0, 70, 2), "chest")
m.cube("mane", "crest", (0, 62, -10), (0, 84, 16), fringe(MANE, "cr", 3, .45, up=True, lean=-.25))
m.cube("mane", "crest_r", (5, 60, -8), (5, 80, 15), fringe(MANE, "crr", 2.6, .5, up=True, lean=-.3), rot=("z", -22.5), origin=(5, 66, 2))
m.cube("mane", "crest_l", (-5, 60, -8), (-5, 80, 15), fringe(MANE, "crl", 2.6, .5, up=True, lean=-.3), rot=("z", 22.5), origin=(-5, 66, 2))
m.cube(CH, "ruff", (-15, 47, -10.8), (15, 64, -10.8), lambda f, p, u, v, w, hh: CLEAR if abs(p[0]) < 5 and p[1] < 58 or v < 1 else fringe(MANE, "ru", 2.8, .6)(f, p, u, v, w, hh))

# ---------------------------------------------------------------- drum on the back
DRUM = (0, 57, 21)
m.bone("drum", DRUM, "chest")


def drum_side(f, p, u, v, w, hh):
    z = p[2] - DRUM[2]
    k = (v if f in ("up", "down") else u)
    if abs(z) > 4.6:
        return pick(BRONZE, 4 if abs(z) > 5.4 else 1.4)
    if abs(z) < 2.4:
        return pick(PATINA, 1.4 + 1.6 * (((u + v) // 3) % 3 == 0))
    return pick(BRONZE, 2.2 + (h("ds", u // 3, v // 3) > .7))


def drum_all(f, p, u, v, w, hh):
    if f in ("north", "south"):
        c = drum_face(DRUM[0], DRUM[1], 17.6)(f, p, u, v, w, hh)
        return c if c[3] else pick(BRONZE, 2)
    return drum_side(f, p, u, v, w, hh)


prism("drum", "shell", DRUM, 16, 11, 2, drum_all)
m.cube("drum", "head", (-16.6, DRUM[1] - 16.6, DRUM[2] + 5.62), (16.6, DRUM[1] + 16.6, DRUM[2] + 5.62), drum_face(DRUM[0], DRUM[1], 16.4), skip=("north",))
m.cube("drum", "frog", (-2, DRUM[1] + 11, DRUM[2] + 5.4), (2, DRUM[1] + 15, DRUM[2] + 8), bronze("fr", 3.4))

# ---------------------------------------------------------------- neck and head
m.bone("neck", (0, 62, -5), "chest")
m.cube("neck", "neck", (-8, 54, -16), (8, 69, 0), fur(MANE, "ne", 1.8), rot=("x", 22.5), origin=(0, 62, -6))
m.bone("beard", (0, 56, -15), "neck")
m.cube("beard", "beard", (-6, 40, -16), (6, 58, -16), fringe(MANE, "bd", 3.2, .55))
HX, HZ = 0, -14
m.bone("h_head", (0, 64, HZ), "neck")


def skull(f, p, u, v, w, hh):
    x, y = abs(p[0]), p[1]
    if f == "north" and x < 2.6 - (y - 58) * .04 and y > 58:
        return pick(PALE, 2.4 if x < 1.4 else 1.4)
    if f in ("north", "east", "west") and 62.4 < y < 65.6 and (x > 3.6 if f == "north" else p[2] < HZ - 7):
        return pick(HIDE, 0)                                                 # eye socket
    if f == "north" and p[0] > 2.6 and abs((y - 60) - (p[0] - 6) * 2) < .8:
        return pick(PALE, 1.2)                                               # old cut through the right brow
    return hide("sk", 2.6)(f, p, u, v, w, hh)


m.cube("h_head", "skull", (-6.6, 58, HZ - 11), (6.6, 70, HZ + 3), skull)
m.cube("h_head", "snout", (-4.8, 55.4, HZ - 20), (4.8, 64, HZ - 10), lambda f, p, u, v, w, hh: pick(PALE, 2 - 1.8 * v / hh) if f in ("up",) and abs(p[0]) < 1.8 else hide("sn", 2.4)(f, p, u, v, w, hh), rot=("x", -22.5), origin=(0, 62, HZ - 10))


def nose(f, p, u, v, w, hh):
    if f == "north" and 2 < abs(p[0]) < 4.2 and v in (2, 3, 4):
        return pick(HOOF, 0)
    return pick(HOOF, 2.4 + shade(f) + (1 if v == 0 else 0))


m.cube("h_head", "nose", (-5.2, 55.6, HZ - 21.6), (5.2, 60.4, HZ - 18.6), nose, rot=("x", -22.5), origin=(0, 62, HZ - 10))
m.bone("nose_ring", (0, 53, HZ - 18.4), "h_head")
m.cube("nose_ring", "ring", (-3, 47.6, HZ - 18.6), (3, 53.6, HZ - 18.6), disc((0, 50.6), 3, lambda d, a: pick(BRONZE, 5 if a < 180 else 3), inner=.6))
m.bone("jaw", (0, 57, HZ - 6), "h_head")
m.cube("jaw", "jaw", (-4.2, 52, HZ - 17), (4.2, 56, HZ - 4), hide("ja", 1.8))
m.cube("jaw", "teeth", (-3.8, 55, HZ - 16.8), (3.8, 57.4, HZ - 9), lambda f, p, u, v, w, hh: CLEAR if f in ("up", "down") or u % 3 == 2 and v < 3 else pick(TOOTH, 2 - v * .4), skip=("up", "down", "south"))
m.cube("jaw", "tongue", (-2.4, 55.6, HZ - 14), (2.4, 56.6, HZ - 5), lambda f, p, u, v, w, hh: pick(GUM, 2.4 + shade(f)))
m.cube("h_head", "mouth", (-3.9, 55.2, HZ - 15), (3.9, 58, HZ - 5), lambda f, p, u, v, w, hh: pick(GUM, .4))
m.pair("brow_r", (5.4, 67, HZ - 11), "h_head")
m.cube("brow_r", "brow", (1.8, 65.4, HZ - 12.6), (7.6, 68.4, HZ - 7), hide("br", 3.2), both=True)
m.pair("eye_r", (5.4, 64, HZ - 11), "h_head")
m.cube("eye_r", "eye", (3.9, 62.7, HZ - 11.15), (6.7, 65.3, HZ - 6.6), lambda f, p, u, v, w, hh: (pick(RAGE, 4 if v < 2 else 3) if (abs(p[0]) > 4.6 if f == "north" else p[2] < HZ - 9) and not (f == "north" and 5.2 < abs(p[0]) < 6 and v > 0) else pick(HOOF, 0)) if f in ("north", "east", "west") else CLEAR, both=True, glow=True, skip=("south", "up", "down", "west"))
m.pair("ear_r", (6.4, 66, HZ - 1), "h_head")
m.cube("ear_r", "ear", (6, 63.6, HZ - 3), (17, 68, HZ + 1), lambda f, p, u, v, w, hh: pick(GUM, 1.6) if f == "north" and 1 < v < hh - 2 and u > 2 else hide("ea", 2.6)(f, p, u, v, w, hh), both=True)
m.cube("ear_r", "ear_hair", (7, 58.4, HZ - 1.2), (17.6, 65, HZ - 1.2), fringe(MANE, "eh", 2.6, .5), both=True)
m.bone("forelock", (0, 70, HZ - 6), "h_head")
m.cube("forelock", "lock_a", (-6, 62, HZ - 11.8), (6, 72.4, HZ - 11.8), lambda f, p, u, v, w, hh: CLEAR if abs(p[0]) > 2 and p[1] < 66.5 else fringe(MANE, "fl", 3.4, .5)(f, p, u, v, w, hh))
m.cube("forelock", "lock_b", (-7, 69, HZ - 11), (7, 74, HZ + 3), fur(MANE, "fb", 2.8))

# horns: a crescent wider than the shoulders. The left tip is sawn off and capped in bronze.
m.pair("horn_r", (6, 70, HZ - 2), "h_head", (0, 0, 0))
HR = [((4, 67.6, 4.4), (15, 74.6, 4.4), None), ((13, 66.8, 4), (25, 73.2, 4), 22.5), ((21.6, 70.4, 3.4), (33, 76, 3.4), 45), ((29.4, 78, 2.6), (34, 91, 2.6), None), ((30.2, 90, 1.8), (33.6, 99, 1.8), 22.5)]
for k, (lo, hi, turn) in enumerate(HR):
    lo_, hi_ = (lo[0], lo[1], HZ - 2 - lo[2]), (hi[0], hi[1], HZ - 2 + hi[2])
    if k < 4:
        m.cube("horn_r", f"horn_{k}", lo_, hi_, horn_paint(76), rot=("z", turn) if turn else None, both=True)
    else:
        m.cube("horn_r", "tip", lo_, hi_, horn_paint(76), rot=("z", turn))
m.cube("horn_l", "cap", (-34.8, 88, HZ - 5.4), (-28.6, 94, HZ + 1.4), bronze("cap", 3.2))
m.cube("horn_l", "cap_knob", (-33.4, 94, HZ - 4), (-30, 96.6, HZ), bronze("kn", 3.8))
m.bone("charm", (22, 67, HZ - 2), "horn_r")
m.cube("charm", "cord", (21.6, 54, HZ - 2), (22.4, 67, HZ - 2), rope(1), skip=())
m.cube("charm", "bell", (20, 49, HZ - 4), (24, 54, HZ), bronze("bell", 3.2))

# ---------------------------------------------------------------- arms
m.pair("arm_r", (20, 62, 1), "chest")
m.pair("fore_r", (20, 45, 1), "arm_r")
m.pair("hand_r", (20, 29, 1), "fore_r")
m.cube("arm_r", "deltoid", (14, 53, -7), (27.4, 68, 9), hide("de", 2.7, scars=1), both=True)
m.cube("arm_r", "upper", (15.4, 43, -4.6), (25, 56, 6.6), hide("up", 2.3), both=True)
m.cube("fore_r", "forearm", (14.4, 28.6, -5), (25.6, 47, 7), hide("fo", 2.6, scars=2), both=True)
m.cube("fore_r", "elbow_hair", (20, 32, 5), (20, 50, 15), fringe(MANE, "el", 2.8, .5), both=True)
m.cube("fore_r", "wrist_hair", (13.8, 26, -5.6), (26.2, 36, 7.6), fringe(MANE, "wr", 2.8, .5), both=True, skip=("up", "down"))
m.cube("hand_r", "palm", (15.4, 21, -4), (24.6, 30, 6), hide("pa", 2), both=True)
m.cube("hand_r", "fingers", (15, 20, -7), (25, 25.6, -2.6), lambda f, p, u, v, w, hh: pick(HOOF, 1 if u % 7 == 6 else 2.8 - v * .12), both=True)
m.bone("armor_shoulder_l", (-20, 66, 1), "arm_l")
m.cube("armor_shoulder_l", "basket", (-31, 56, -9.4), (-15, 71, 11.4), weave("bk"), rot=("z", 22.5), origin=(-20, 66, 1))
m.cube("armor_shoulder_l", "rim", (-33, 54.4, -10.6), (-14.4, 57.4, 12.6), rope(), rot=("z", 22.5), origin=(-20, 66, 1))
m.bone("armor_shoulder_r", (20, 66, 1), "arm_r")
m.cube("armor_shoulder_r", "disc", (29.4, 52, -11), (29.4, 76, 13), drum_face(1, 64, 12, (2, 1)), rot=("z", 22.5), origin=(20, 66, 1))
m.cube("armor_shoulder_r", "disc_back", (26.6, 56, -7), (29.2, 72, 9), bronze("db", 2), rot=("z", 22.5), origin=(20, 66, 1))
m.pair("armor_wrist_r", (20, 38, 1), "fore_r")
m.cube("armor_wrist_r", "bracer", (13.4, 34, -6), (26.6, 44, 8), bronze("wr", 2.4, .7), both=True)

# ---------------------------------------------------------------- tail
m.bone("tail_1", (0, 34, 10), "hips")
m.cube("tail_1", "tail_1", (-2, 32, 9), (2, 36, 20), hide("t1", 2.4))
m.bone("tail_2", (0, 34, 19.4), "tail_1")
m.cube("tail_2", "tail_2", (-1.5, 32.5, 18.8), (1.5, 35.5, 29), hide("t2", 2.2))
m.bone("tail_3", (0, 34, 28.4), "tail_2")
m.cube("tail_3", "tail_3", (-1.1, 32.9, 27.8), (1.1, 35.1, 34), hide("t3", 2))


def tuft(f, p, u, v, w, hh):
    k, off = (p[2] - 32) / 14, (p[1] - 34 if f in ("east", "west") else p[0]) / 4.6
    edge = min(1, .3 + 2 * k) * (1 - k ** 3) * (.75 + .25 * h("tt", int(k * 9)))
    return CLEAR if abs(off) > edge else pick(MANE, 1.8 + 2.4 * k + (.7 if int(off * 5) % 2 else 0))


m.cube("tail_3", "tuft_a", (0, 29.4, 32), (0, 38.6, 46), tuft)
m.cube("tail_3", "tuft_b", (-4.6, 34, 32), (4.6, 34, 46), tuft)

# ---------------------------------------------------------------- plough glaive: pole along Y, edge towards the front
GX, GY, GZ = 20, 25, -1
m.bone("weapon", (GX, GY, GZ), "hand_r")
m.bone("glaive", (GX, GY, GZ), "weapon")
m.cube("glaive", "pole_low", (GX - 1.3, GY - 24, GZ - 1.3), (GX + 1.3, GY + 8, GZ + 1.3), wood())
m.cube("glaive", "pole_top", (GX - 1.3, GY + 8, GZ - 1.3), (GX + 1.3, GY + 50, GZ + 1.3), wood(2.3))
m.cube("glaive", "grip", (GX - 1.7, GY - 6, GZ - 1.7), (GX + 1.7, GY + 8, GZ + 1.7), rope(1))
m.cube("glaive", "butt", (GX - 2.4, GY - 29, GZ - 2.4), (GX + 2.4, GY - 23, GZ + 2.4), bronze("bu", 3), rot=("y", 45))
m.cube("glaive", "socket", (GX - 2.2, GY + 44, GZ - 3), (GX + 2.2, GY + 54, GZ + 3), bronze("so", 3))
BY = GY + 50


def blade(f, p, u, v, w, hh):
    """Ploughshare turned into a blade: a new moon that grows out of the socket, ground on the outer edge."""
    z, y = -(p[2] - GZ), p[1] - BY
    out, inn = math.hypot(z + 9, y - 19), math.hypot(z + 17.5, y - 23)          # outer and inner circle of the moon
    neck = y < 8 and -3 < z < 5 + max(0, y) * .6
    if out > 27 or (inn < 26 and not neck) or y < -8 or (y < 0 and not neck):
        return CLEAR
    edge = 27 - out
    if not neck or z > 4:
        if edge < 1.2:
            return pick(IRON, 5)
        if edge < 3.6:
            return pick(IRON, 4 if (int(y * 2) + int(z)) % 9 else 3)
        if edge < 4.4:
            return pick(IRON, 1.2)
        if inn < 27.2:
            return pick(IRON, 3.4)
    line = abs(((edge + 1.6 * sin(y * .5)) % 4.4) - 2.2)
    return pick(BRONZE, 3.6) if line < .5 and -2 < y < 38 else pick(IRON, 2.1 + .9 * (h("bl", u // 3, v // 4) - .4))


for k, x in enumerate((GX - .5, GX + .5)):
    m.cube("glaive", f"blade_{k}", (x, BY - 8, GZ - 19), (x, BY + 40, GZ + 6), blade)
m.bone("tassel", (GX, BY - 4, GZ + 3), "glaive")
m.cube("tassel", "tassel", (GX, BY - 20, GZ + 1), (GX, BY - 3, GZ + 7), fringe(MANE, "tas", 3.4, .4))
m.cube("tassel", "tassel_b", (GX - 3, BY - 19, GZ + 4), (GX + 3, BY - 3, GZ + 4), fringe(MANE, "tab", 3.4, .4))

# ================================================================ second phase: what shows when the armour is gone
RUNES = ["..#..", ".###.", "#.#.#", "..#..", ".#.#.", "#...#", ".....", "#####", "..#..", ".#.#.", "..#..", "....."]


def runes(f, p, u, v, w, hh):
    """Notches that run around the horn like tally marks of a flood calendar."""
    x = int(abs(p[0]) * 2)
    lit = x % 9 in (0, 1) or (x % 9 in (4, 5) and v % 6 in (2, 3))
    return pick(MOON, 3 if v % 6 in (2, 3) else 1.6) if lit else CLEAR


m.pair("rage_horn_r", (6, 70, HZ - 2), "horn_r")
for (lo, hi, turn) in HR[1:3]:
    m.cube("rage_horn_r", "rune_glow", (lo[0] - .1, lo[1] - .1, HZ - 2.1 - lo[2]), (hi[0] + .1, hi[1] + .1, HZ - 1.9 + hi[2]), runes, rot=("z", turn), both=True, glow=True)
m.pair("rage_eye_r", (5.4, 64, HZ - 11), "h_head")


def eye_fire(f, p, u, v, w, hh):
    k, y = (p[2] - (HZ - 11)) / 11, p[1] - 64
    top = 1.6 * (1 - k) + 3.4 * k * (1 - k) * (1 + .6 * sin(k * 17)) + .4
    return CLEAR if k < 0 and abs(y) > 1.4 or y > top or y < -1.4 * (1 - k) else pick(MOON, 4 - 3.4 * max(k, 0))


m.cube("rage_eye_r", "eye_glow", (7.3, 62, HZ - 12), (7.3, 69, HZ), eye_fire, both=True, glow=True)
m.cube("rage_eye_r", "eye_front_glow", (3.2, 62.5, HZ - 11.3), (7, 65.5, HZ - 11.3), lambda f, p, u, v, w, hh: CLEAR if (u in (0, w - 1) and v in (0, hh - 1)) else pick(MOON, 4 if 0 < v < hh - 1 else 2), both=True, glow=True, skip=("south",))
m.bone("rage_mane", (0, 68, 2), "chest")
for turn, x, name in ((0, 0, "mid"), (-22.5, 6, "r"), (22.5, -6, "l"), (-45, 11, "rr"), (45, -11, "ll")):
    m.cube("rage_mane", f"bristle_{name}", (x, 60, -12), (x, 92 - abs(turn) * .3, 18), fringe(MANE, "rg" + name, 3.6, .6, up=True, step=6, lean=-.45), rot=("z", turn) if turn else None, origin=(x, 62, 2))


def war_paint(f, p, u, v, w, hh):
    """Moon over water, drawn on the chest: lights up when the plates are off."""
    x, y = p[0], p[1]
    if f == "north":
        d, e = math.hypot(x, y - 53), math.hypot(x, y - 55.6)
        if d < 6.4 and e > 5.4:
            return pick(MOON, 3 - (d > 5.6))
        for k in range(3):
            if abs(y - 45.8 + k * 0 - 1.6 * k - .7 * sin(x * .9 + k)) < .4 and abs(x) < 13 - 3 * k and y < 51:
                return pick(MOON, 1.8)
    return CLEAR


m.bone("rage_chest", (0, 52, -9), "chest")
m.cube("rage_chest", "paint_glow", (-15, 44, -9.12), (15, 62, -9.12), war_paint, glow=True, skip=("south",))

# ================================================================ effects
m.bone("fx_ring", (0, .3, 0), "root")
m.cube("fx_ring", "ring_glow", (-24, .3, -24), (24, .3, 24), disc((0, 0), 24, lambda d, a: CLEAR if d < .8 + .09 * h("r", int(a / 7)) else pick(MOON, 2.6 - 18 * abs(d - .92)), (0, 2)), glow=True, skip=("down",))


def crater(d, a):
    arm = min(abs((a - k * 45 - 12 * sin(k * 5) + 9 * sin(d * 11 + k) + 180) % 360 - 180) for k in range(8)) / 57.3 * d * 24
    if d < .4 + .08 * h("cg", int(a / 11)):
        ripple = (d * 24) % 4
        return pick(WATER, 2.6 if ripple < 1 else 1 - d) if d < .32 else pick(MUD, .4)
    return pick(MUD, 1) if arm < 1.5 * (1.05 - d) else CLEAR


m.bone("fx_crack", (0, .2, 0), "root")
m.cube("fx_crack", "crater", (-24, .2, -24), (24, .2, 24), disc((0, 0), 24, crater, (0, 2)), skip=("down",))
m.bone("fx_splash", (0, 0, 0), "root")


def splash(f, p, u, v, w, hh):
    """Crown of muddy water: thick at the foot, breaking into drops at the top."""
    x, k = (u + .5) / w, (hh - v) / hh
    jet = abs(sin(x * 11 + 1.3)) ** 2 * .5 + abs(sin(x * 23 + .4)) ** 3 * .4
    top = (.22 + jet) * min(1, 6 * min(x, 1 - x) + .2)
    if k > top:
        return pick(WATER, 4) if k < top + .3 and h("dr", u // 2, v // 2) > .92 else CLEAR
    if k < .1 + .1 * h("sm", u // 3):
        return pick(MUD, 2 + (u // 3) % 2)
    return pick(WATER, 4 if top - k < .07 else 3 if top - k < .18 else 1.2 + (h("sw", u // 3, v // 5) > .6))


for z, turn in ((-19, 0), (19, 0), (-19, 90), (19, 90)):
    m.cube("fx_splash", "splash", (-20, 0, z), (20, 16, z), splash, rot=("y", 45) if turn else None, origin=(0, 0, 0))

for n in (0, 1):
    m.bone(f"fx_slash_{n}", (0, 40, 0), "root")

    def arc(f, p, u, v, w, hh, n=n):
        """Sweep of the blade: bright rim, thin tail. The head is on the left in the first one, on the right in the second."""
        d, a = math.hypot(p[0], p[2]) / 24, math.degrees(math.atan2(p[0] if n else -p[0], -p[2]))
        t = (a + 85) / 170
        if not 0 <= t <= 1 or d > 1:
            return CLEAR
        thick = .3 * sin(pi * t ** 1.5) ** .8 + .02
        edge = (1 - d) / max(thick, .01)
        return CLEAR if edge > 1 or (edge > .55 and h("sl", int(a / 5), n) > .6 + t * .3) else pick(MOON, 4.4 - 4 * edge)
    m.cube(f"fx_slash_{n}", "slash_glow", (-24, 40, -24), (24, 40, 24), arc, glow=True)


def moon(cx, cy, r):
    def paint(f, p, u, v, w, hh):
        x, y = p[0] - cx, p[1] - cy
        d, e = math.hypot(x, y) / r, math.hypot(x, y - r * .42) / (r * .86)
        return CLEAR if d > 1 or e < 1 else pick(MOON, 2.4 - 7 * max(0, d - .82) - (.8 if h("mo", u // 4, v // 4) > .75 else 0))
    return paint


m.bone("fx_moon", (0, 90, 26), "root")
m.cube("fx_moon", "moon_glow", (-24, 66, 26), (24, 114, 26), moon(0, 90, 23.8), glow=True)
m.bone("fx_wave", (0, 0, 0), "root")


def wave_paint(f, p, u, v, w, hh):
    """Standing crescent that runs along the furrow."""
    x, y = p[0], p[1]
    d, e = math.hypot(x, y + 4) / 30, math.hypot(x, y + 10) / 28
    return CLEAR if d > 1 or e < 1 else pick(MOON, 3 - 8 * max(0, d - .84))


m.cube("fx_wave", "wave_glow", (-24, 0, 0), (24, 27, 0), wave_paint, glow=True)
m.cube("fx_wave", "wave_back_glow", (-24, 0, 6), (24, 27, 6), wave_paint, glow=True, rot=("x", 22.5), origin=(0, 0, 6))
m.bone("fx_furrow", (0, .25, -24), "root")


def furrow(f, p, u, v, w, hh):
    """Turned mud on both sides of a wet channel; green shoots stand in it."""
    x = p[0] + 1.6 * sin(p[2] * .21)
    a = abs(x)
    if a > 13 + 3 * h("fu", v // 3, x > 0):
        return CLEAR
    if a < 4:
        return pick(WATER, 2.8 if (v + int(x * 2)) % 11 < 2 else .8)
    if h("sh", u // 2, v // 3) > .95:
        return pick(SHOOT, 2)
    return pick(MUD, 3.2 if 4 <= a < 5.4 else 2.4 - (a - 5) * .16 + (.8 if (v + u // 5) % 6 < 2 else 0))


for k in range(4):
    m.cube("fx_furrow", "furrow", (-16, .25, -72 - 48 * k), (16, .25, -24 - 48 * k), furrow, skip=("down",))
CLODS = []
for k in range(6):
    m.bone(f"fx_clod_{k}", (0, 0, 0), "root")
    CLODS.append(f"fx_clod_{k}")
    m.cube(f"fx_clod_{k}", "clod", (-5, -3, -4), (5, 5, 4), lambda f, p, u, v, w, hh, k=k: pick(SHOOT, 2 + (u % 3 == 0)) if (f == "up" or v < 2 + 3 * h("g", u // 2)) and k % 2 else pick(MUD, 2.2 + shade(f) + (.9 if h(k, f, u // 3, v // 2) > .7 else 0)), rot=("x", 22.5))
for k in range(3):
    m.bone(f"fx_roar_{k}", (0, 0, 0), "root")
    m.cube(f"fx_roar_{k}", "roar_glow", (-20, -20, 0), (20, 20, 0), disc((0, 0), 20, lambda d, a: CLEAR if d < .84 or int(a / 7.5) % 4 == 3 and d > .9 else pick(MOON, 3 - 14 * abs(d - .93))), glow=True)


def star_ring(d, a):
    """Drum head pattern thrown on the floor."""
    if .8 < d:
        return pick(MOON, 3 if d > .94 or d < .84 else 1.4 if (a % 10) < 5 else 0) if d > .94 or d < .84 or (a % 10) < 5 else CLEAR
    if .52 < d < .74:
        q = (a % 30) / 30
        return pick(MOON, 2) if abs(d - .63) * 10 < 1 - q else CLEAR
    return CLEAR


for k in range(2):
    m.bone(f"fx_beat_{k}", (0, .35 + .1 * k, 0), "root")
    m.cube(f"fx_beat_{k}", "beat_glow", (-24, .35 + .1 * k, -24), (24, .35 + .1 * k, 24), disc((0, 0), 24, star_ring, (0, 2)), glow=True, skip=("down",))

STANCE = {
    "foot_r_at": (12.5, 7, -3), "foot_l_at": (-12.5, 7, 9), "foot_r": (0, -14, 0), "foot_l": (0, 18, 0),
    "hips": (-4, 6, 0), "body": (-6, 0, 0), "chest": (-12, -6, 0), "neck": (30, 0, 0), "h_head": (-14, 0, 0), "jaw": (0, 0, 0),
    "hand_r_at": (31, 36, -12), "hand_l_at": (-30, 34, -8), "weapon": (-6, 0, -8), "glaive": (0, 20, 0),
    "horn_r": (8, -14, 14), "horn_l": (8, 14, -14), "ear_r": (0, -14, -16), "ear_l": (0, 14, 16), "brow_r": (0, 0, 20), "brow_l": (0, 0, -20),
    "tail_1": (52, 0, 0), "tail_2": (14, 0, 0), "tail_3": (-16, 0, 0), "drum": (-8, 0, 0), "mane": (0, 0, 0), "cloth_f": (6, 0, 0), "cloth_b": (-10, 0, 0),
}
LIMBS = [Limb("foot_r_at", "thigh_r", "shin_r", "foot_r", (.3, 0, -1)), Limb("foot_l_at", "thigh_l", "shin_l", "foot_l", (-.3, 0, -1)),
         Limb("hand_r_at", "arm_r", "fore_r", "hand_r", (1, -.2, .7), front=False, space="chest"), Limb("hand_l_at", "arm_l", "fore_l", "hand_l", (-1, -.2, .7), front=False, space="chest")]
ARMOR = [b for b in m.bones if b.startswith("armor_")]
RAGE_BONES = [b for b in m.bones if b.startswith("rage_")]
HIDDEN = [b for b in m.bones if b.startswith("fx_")]
SPRINGS = [Spring("tail_1", (0, 0, 1), 11, 70, 7, 40), Spring("tail_2", (0, 0, 1), 10, 60, 6, 45), Spring("tail_3", (0, 0, 1), 14, 50, 5, 55),
           Spring("ear_r", (1, 0, 0), 9, 170, 10, 34), Spring("ear_l", (-1, 0, 0), 9, 170, 10, 34), Spring("cloth_f", (0, -1, 0), 18, 60, 7, 40), Spring("cloth_b", (0, -1, 0), 18, 60, 7, 40),
           Spring("nose_ring", (0, -1, 0), 5, 130, 7, 50), Spring("charm", (0, -1, 0), 14, 60, 4, 60, gravity=260), Spring("beard", (0, -1, 0), 12, 80, 7, 40), Spring("mane", (0, 1, 0), 14, 170, 11, 18),
           Spring("rage_mane", (0, 1, 0), 18, 150, 9, 20), Spring("tassel", (0, -1, 0), 12, 50, 5, 100, gravity=300), Spring("forelock", (0, 1, 0), 6, 200, 12, 14), Spring("drum", (0, 0, 1), 10, 300, 16, 9)]
for side in ("r", "l"):
    SPRINGS.append(Spring(f"armor_hip_{side}", (0, -1, 0), 14, 120, 9, 24))
mo = Motion(m, LIMBS, hidden=HIDDEN, world={"weapon"}, grip="weapon", late="arm_l", aims={"h_head": (0, 0, -1)},
            tips={"weapon": [(0, -29, 0), (0, 84, 0), (0, 70, -17)]}, low=11)
mo.settle(STANCE)
mo.springs = SPRINGS


def S(bone, x=0, y=0, z=0):
    a = STANCE.get(bone, (0, 0, 0))
    return (a[0] + x, a[1] + y, a[2] + z)


HOME = {**STANCE, "hips@p": (0, 0, 0), "hand_l_at@grip": 0}
CALM = {}
RAGING = {**{a + "@s": 0 for a in ARMOR}, "mane@s": 0}                # what he has thrown off; the parts he gains are shown by the server


def home(t, ease="io", **more):
    return (t, {**HOME, **more}, ease)


def skill(name, length, keys, layer=None, second=False, **kw):
    """One clip for both forms: armour, bare hide and lit horns are switched by the server. second: only the raging one has it."""
    mo.clip(name, length, keys, layer=layer, always=RAGING if second else None, **kw)


def ring(t, x=0, z=0, size=3.6, time=.5):
    return [(t, {"fx_ring@p": (x, 0, z), "fx_ring@s": .3}, "hold"), (t + time, {"fx_ring@s": (size, 1, size)}, "out"), (t + time + .05, {"fx_ring@s": 0}, "hold"),
            (t, {"fx_splash@p": (x, 0, z), "fx_splash@s": (.4, .5, .4)}, "hold"), (t + time * .7, {"fx_splash@s": (size * .8, 1.9, size * .8)}, "out3"), (t + time * .95, {"fx_splash@s": (size * .88, .8, size * .88)}, "in"), (t + time * .95 + .05, {"fx_splash@s": 0}, "hold")]


def crater_at(t, x=0, z=0, size=1.5, stay=.9):
    return [(t, {"fx_crack@p": (x, 0, z), "fx_crack@s": .3}, "hold"), (t + .12, {"fx_crack@s": (size, 1, size)}, "out3"), (t + stay, {"fx_crack@s": (size, 1, size)}, "lin"), (t + stay + .3, {"fx_crack@s": 0}, "in")]


def clods(t, spots, high=16, stay=.8):
    """Mud thrown up at the given (x, z) spots, one after the other."""
    keys = []
    for k, (c, (x, z, late)) in enumerate(zip(CLODS, spots)):
        q, spin = t + late, 90 + 60 * h("sp", k)
        keys += [(q, {c + "@p": (x * .8, -6, z), c + "@s": .8 + .5 * h("cs", k), c: (0, 60 * k, 0)}, "hold"), (q + .2, {c + "@p": (x, high * (.7 + .5 * h("ch", k)), z), c: (spin * .6, 60 * k, 20)}, "out"),
                 (q + .42, {c + "@p": (x * 1.15, 1, z), c: (spin, 60 * k, 30)}, "in"), (q + stay, {c + "@p": (x * 1.15, 1, z)}, "lin"), (q + stay + .25, {c + "@p": (x * 1.15, -9, z)}, "in"), (q + stay + .3, {c + "@s": 0}, "hold")]
    return keys


AROUND = [(26 * sin(k * pi / 3 + .4), 26 * cos(k * pi / 3 + .4), .02 * (k % 3)) for k in range(6)]


def slash(n, t0, t1, y, start, end, size, tilt=0):
    """One sweep of light. start, end = heading of the bright head in degrees, 0 = front, positive = the boss's right."""
    b, head = f"fx_slash_{n}", 85 if n else -85
    turn = lambda a: (0, head - a, tilt)
    return [(t0, {b + "@p": (0, y - 40, 0), b + "@s": (size * .8, 1, size * .8), b: turn(start)}, "hold"), (t1, {b: turn(end), b + "@s": (size, 1, size)}, "out"),
            (t1 + .12, {b: turn(end), b + "@s": (size * 1.08, 1, size * 1.08)}, "out"), (t1 + .17, {b + "@s": 0}, "hold")]


# ================================================================ clips
def breath(length, big=1.0):
    def layer(t):
        k = 2 * pi * t / length
        return {"hips@p": (.5 * big * sin(k), -1.1 * big * (1 - cos(k)) / 2, 0), "body": (1 * big * sin(k - .2), 0, 0), "chest": (2.2 * big * sin(k - .4), 1.4 * big * sin(k - .3), 0),
                "neck": (-2.4 * big * sin(k - .8), 0, 0), "h_head": (1.6 * big * sin(k - 1.1), 3 * big * sin(k + .6), 1.6 * big * sin(k)), "hand_l_at": (0, 1.2 * big * sin(k - .9), 1.4 * big * sin(k - 1)),
                "jaw": (-3 * big * max(0, sin(k - 1)), 0, 0), "tail_1": (0, 14 * sin(k), 0), "tail_2": (0, 16 * sin(k - .7), 0), "tail_3": (0, 18 * sin(k - 1.4), 0)}
    return layer


def flick(t, at, bone, turn):
    """A short twitch, for ears."""
    q = (t - at) / .3
    return {bone: tuple(a * sin(pi * q) for a in turn)} if 0 < q < 1 else {}


def blink(t, at):
    return {f"eye_{s}@s": (0, -1 * sin(pi * (t - at) / .2) ** .5, 0) for s in "rl"} if 0 < t - at < .2 else {}


def join(*parts):
    out = {}
    for one in parts:
        for c, v in one.items():
            out[c] = tuple(a + b for a, b in zip(out.get(c, (0, 0, 0)), v))
    return out


mo.clip("idle", 4.0, [], "loop", layer=lambda t: join(breath(4.0)(t), flick(t, 1.2, "ear_r", (0, 26, -20)), flick(t, 1.6, "ear_r", (0, 20, -16)), flick(t, 2.9, "ear_l", (0, -26, 20)), blink(t, .9), blink(t, 3.1)))
CROUCH = {"hips@p": (0, -3, 0), "chest": S("chest", -8), "neck": S("neck", 6), "brow_r": (0, 0, 28), "brow_l": (0, 0, -28), "hand_l_at": (-33, 38, -14)}
mo.clip("idle_rage", 1.8, [], "loop", layer=lambda t: join(breath(1.8, 1.9)(t), {"h_head": (0, 1.4 * sin(2 * pi * 5 * t / .9), 0)}), always={**RAGING, **CROUCH})

STEP, STRIDE, DUTY = 1.3, 30, .6
HASTY = 1.05                               # raging he takes shorter and quicker steps; the ground passes at the same speed


def walker(side, offset, x, turn, beat=STEP):
    far = STRIDE * beat / STEP

    def pitch(t):
        k = (t / beat + offset) % 1
        q = (k - DUTY) / (1 - DUTY)
        return 0 if k < DUTY - .1 else -42 * (k - DUTY + .1) / .1 if k < DUTY else -42 + 58 * min(1, q * 1.4) if q < .72 else 16 * (1 - (q - .72) / .28)

    def spot(t):
        k = (t / beat + offset) % 1
        floor = ankle(pitch(t), 9, 5, 7)
        if k < DUTY:
            return (x, floor, -far / 2 + far * k / DUTY + 2)
        q = (k - DUTY) / (1 - DUTY)
        return (x, floor + 6 * sin(pi * q), far / 2 - far * q * q * (3 - 2 * q) + 2)
    return {f"foot_{side}_at": spot, f"foot_{side}": lambda t: (pitch(t), turn, 0)}


def stride(big=1.0, beat=STEP):
    def layer(t):
        k = 2 * pi * t / beat
        return {"hips@p": (2.2 * sin(k + .3), -2.6 + 2.4 * abs(sin(k + .35)) ** .8, 0), "hips": (0, -6 + 8 * cos(k), 2.4 * sin(k + .3)), "body": (0, -4 * cos(k), -1.5 * sin(k + .3)), "chest": (-2 + 2 * cos(2 * k) * big, 6 - 9 * cos(k - .2), -2 * sin(k + .2)),
                "neck": (-2.2 * cos(2 * k - .7) * big, 5 * cos(k - .3), 0), "h_head": (-1.6 * cos(2 * k - 1.2), 0, 1.5 * sin(k)), "hand_l_at": (0, -2 * cos(2 * k), 15 * cos(k - .3)), "hand_r_at": (0, 1.2 * cos(2 * k - .6), -2 * cos(k)),
                "weapon": (3 * cos(2 * k - .8), 0, 2 * sin(k)), "cloth_f": (12 + 8 * abs(cos(k)), 0, 0), "cloth_b": (-8 - 8 * abs(cos(k)), 0, 0), "tail_1": (-6, 12 * sin(k), 0), "tail_2": (0, 14 * sin(k - .7), 0)}
    return layer


WALK = {**walker("r", 0, 10, -5), **walker("l", .5, -10, 5), "hand_r_at": (31, 46, -15), "weapon": (38, 0, -26), "glaive": (0, 0, 0)}
mo.clip("walk", STEP, [], "loop", layer=stride(), always=WALK)
mo.clip("walk_rage", HASTY, [], "loop", layer=stride(1.6, HASTY), always={**RAGING, **WALK, **walker("r", 0, 10, -5, HASTY), **walker("l", .5, -10, 5, HASTY), "chest": S("chest", -10), "neck": S("neck", 8), "jaw": (-14, 0, 0)})

GRIP = {"hand_l_at@grip": 1, "hand_l_at@spot": (0, -13, 0)}
FROWN = {"brow_r": (0, 0, 30), "brow_l": (0, 0, -30)}

# ---------------------------------------------------------------- 1. reaping: right to left, back again, then the chop
skill("triple_swing", 3.2, [
    (.25, {"hips@p": (0, -3, 3), "hand_r_at": (24, 50, -10), "weapon": (-20, -20, -20), **FROWN}, "io"), (.35, GRIP, "io"),
    (.75, {"hips@p": (4, -6, 6), "hips": (-4, -26, 0), "body": (-4, -16, 0), "chest": (-10, -34, 0), "neck": S("neck", 0, 44), "h_head": S("h_head", 0, 20), "hand_r_at": (22, 50, -10), "weapon": (-84, -128, 0), "glaive": (0, 90, 0), "foot_l_at": (-13, 7, 3)}, "io5"),
    (.85, {"hips@p": (4, -7, 7), "weapon": (-84, -134, 0)}, "io"),
    (1.05, {"hips@p": (-3, -7, -7), "hips": (-6, 22, 0), "body": (-6, 14, 0), "chest": (-14, 26, 0), "neck": S("neck", 0, -30), "h_head": S("h_head", 0, -10), "hand_r_at": (6, 50, -24), "weapon": (-88, 86, 0), "glaive": (0, 90, 0), "jaw": (-14, 0, 0), "foot_r_at": (13, 7, -12)}, "in"),
    *slash(0, .9, 1.08, 40, 110, -80, 3.7, 4),
    (1.2, {"weapon": (-84, 104, 0), "chest": (-14, 32, 0), "jaw": (-4, 0, 0)}, "out"),
    (1.4, {"weapon": (-80, 112, 0), "glaive": (0, -90, 0), "hips@p": (-4, -8, -5)}, "io"),
    (1.6, {"hips@p": (3, -6, -9), "hips": (-6, -20, 0), "body": (-6, -12, 0), "chest": (-14, -24, 0), "neck": S("neck", 0, 28), "h_head": S("h_head", 0, 12), "hand_r_at": (24, 52, -20), "weapon": (-94, -84, 0), "jaw": (-16, 0, 0), "foot_l_at": (-13, 7, -10)}, "in"),
    *slash(1, 1.45, 1.63, 44, -110, 80, 3.7, -5),
    (1.75, {"weapon": (-92, -100, 0), "jaw": (-4, 0, 0)}, "out"),
    (2.1, {"hips@p": (0, 2, 2), "hips": (2, 0, 0), "body": (6, 0, 0), "chest": (12, -6, 0), "neck": S("neck", -12), "h_head": S("h_head", -6), "hand_r_at": (12, 74, -8), "weapon": (52, -10, 0), "glaive": (0, 0, 0), "foot_r_at": (12, 7, 0)}, "io5"),
    (2.2, {"weapon": (60, -6, 0), "hips@p": (0, 3, 3)}, "io"),
    (2.4, {"hips@p": (0, -11, -9), "hips": (-8, 0, 0), "body": (-14, 0, 0), "chest": (-26, 0, 0), "neck": S("neck", 14), "h_head": S("h_head", 6), "hand_r_at": (9, 38, -22), "weapon": (-101, 0, 0), "jaw": (-24, 0, 0), "foot_r_at": (13, 7, -14)}, "in3"),
    *ring(2.4, 0, -96, 2, .45), *crater_at(2.4, 0, -96, 1.1, .4), *clods(2.4, [(x * .7, z * .7 - 96, l) for x, z, l in AROUND], 18, .35),
    (2.5, {"weapon": (-98, 0, 0)}, "out"), (2.65, {"weapon": (-101, 0, 0), "jaw": (-6, 0, 0), **GRIP}, "io"),
    (2.9, {"foot_r_at": (13, 11, -8), "hand_l_at@grip": 0, "weapon": (-50, 0, -6)}, "io"), home(3.15, "io"),
])

# ---------------------------------------------------------------- 2. moonfall: up in front of the moon, down with the blade
AIR = {"foot_r": (-40, 0, 0), "foot_l": (-50, 0, 0)}
skill("jump_slash", 3.1, [
    (.3, {"hips@p": (0, -6, 2), "hand_r_at": (24, 48, -12), "weapon": (-10, 0, -20), **FROWN}, "io"), (.4, GRIP, "io"),
    (.8, {"hips@p": (0, -15, 5), "hips": (-12, 0, 0), "body": (-14, 0, 0), "chest": (-26, -10, 0), "neck": S("neck", 18), "hand_r_at": (26, 44, 4), "weapon": (-60, -150, 0), "glaive": (0, 60, 0)}, "io5"),
    (.95, {"hips@p": (0, -17, 5)}, "io"),
    (1.0, {"mover@p": (0, 0, 0)}, "lin"), (1.4, {"mover@p": (0, 78, -10)}, "out"), (1.55, {"mover@p": (0, 80, -14)}, "lin"), (1.8, {"mover@p": (0, 0, -20)}, "in3"), (2.6, {"mover@p": (0, 0, -20)}, "lin"),
    (1.05, {"hips@p": (0, 2, 0), "foot_r_at": (12, 7, -3), "foot_l_at": (-12, 7, 9)}, "in"),
    (1.35, {"hips@p": (0, 0, 0), "hips": (8, 0, 0), "body": (10, 0, 0), "chest": (18, 0, 0), "neck": S("neck", -20), "h_head": S("h_head", -10), "hand_r_at": (10, 78, -4), "weapon": (60, 0, 0), "glaive": (0, 0, 0), "foot_r_at": (10, 94, 14), "foot_l_at": (-10, 90, 22), **AIR, "jaw": (-22, 0, 0)}, "io"),
    (1.6, {"weapon": (74, 0, 0), "foot_r_at": (10, 96, 8), "foot_l_at": (-10, 92, 16)}, "io"),
    (1.15, {"fx_moon@s": .2}, "hold"), (1.4, {"fx_moon@s": 1.9, "fx_moon@p": (0, 98, 10)}, "out3"), (1.65, {"fx_moon@s": 2.1}, "lin"), (1.8, {"fx_moon@s": (2.4, .05, 1)}, "in"), (1.85, {"fx_moon@s": 0}, "hold"),
    (1.8, {"hips@p": (0, -16, -4), "hips": (-12, 0, 0), "body": (-18, 0, 0), "chest": (-28, 0, 0), "neck": S("neck", 22), "h_head": S("h_head", 8), "hand_r_at": (9, 38, -22), "weapon": (-104, 0, 0), "foot_r_at": (15, 7, -34), "foot_l_at": (-15, 7, -10), "foot_r": (0, -10, 0), "foot_l": (0, 18, 0)}, "in3"),
    *ring(1.8, 0, -66, 3.7, .55), *crater_at(1.8, 0, -66, 2.1, .8), *clods(1.8, [(x * 1.4, z * 1.4 - 66, l) for x, z, l in AROUND], 26, .8),
    (1.9, {"hips@p": (0, -18, -4), "weapon": (-101, 0, 0)}, "out"), (2.3, {"hips@p": (0, -15, -4), "weapon": (-103, 0, 0), "jaw": (-8, 0, 0), **GRIP}, "io"),
    (2.65, {"mover@p": (0, 0, -20), "hand_l_at@grip": 0, "foot_r_at": (13, 10, -28), "foot_l_at": (-13, 7, -10)}, "io"), (2.9, {"foot_r_at": (12.5, 7, -8), "foot_l_at": (-12.5, 11, 4), "mover@p": (0, 0, -5)}, "io"),
    home(3.05, "io", **{"mover@p": (0, 0, 0)}),
])


# ---------------------------------------------------------------- 3. bellow: the rings go out, strength comes in
def roar(t0, count, gap, y=66, z=-34, size=2.6, dist=90, flat=False):
    keys = []
    for k in range(count):
        b, q = f"fx_roar_{k % 3}", t0 + k * gap
        keys += [(q, {b + "@p": (0, y, z), b + "@s": .3, b: (12, 0, 0)}, "hold"), (q + gap * 2.6, {b + "@p": (0, y + 16, z - dist), b + "@s": size}, "out"), (q + gap * 2.6 + .05, {b + "@s": 0}, "hold")]
    return keys


skill("roar", 3.0, [
    (.4, {"hips@p": (0, -6, 4), "body": (-12, 0, 0), "chest": (-26, 0, 0), "neck": S("neck", -6), "h_head": S("h_head", -14), "hand_l_at": (-20, 44, -20), "weapon": (-4, 0, -10), **FROWN}, "io5"),
    (.9, {"hips@p": (0, -9, 5), "chest": (-32, 0, 0), "neck": S("neck", -16)}, "io"),
    (1.1, {"hips@p": (0, 3, -2), "body": (6, 0, 0), "chest": (18, 0, 0), "neck": S("neck", 10), "h_head": S("h_head", 22), "jaw": (-34, 0, 0), "hand_l_at": (-46, 60, 6), "hand_r_at": (40, 56, 0), "weapon": (8, 0, -34), "brow_r": (0, 0, 8), "brow_l": (0, 0, -8)}, "back"),
    *roar(1.1, 7, .16), *ring(1.12, 0, 0, 4.8, .8), *crater_at(1.12, 0, 0, 1.7, 1.1), *clods(1.12, AROUND, 12, 1.0),
    (1.2, {"fx_beat_0@s": .4}, "hold"), (1.7, {"fx_beat_0@s": (1.9, 1, 1.9), "fx_beat_0": (0, 60, 0)}, "out"), (2.3, {"fx_beat_0@s": (.2, 1, .2), "fx_beat_0": (0, 200, 0)}, "in"), (2.35, {"fx_beat_0@s": 0}, "hold"),
    (2.1, {"hips@p": (0, 2, -2), "chest": (16, 0, 0), "h_head": S("h_head", 20), "jaw": (-32, 0, 0), "hand_l_at": (-45, 60, 6), "hand_r_at": (39, 56, 0), "weapon": (8, 0, -32)}, "io"),
    (2.4, {"hips@p": (0, -4, 0), "chest": (-18, 0, 0), "jaw": (-4, 0, 0), "h_head": S("h_head", -4), "hand_l_at": (-28, 40, -14)}, "io"), home(2.95, "io"),
], layer=lambda t: {"h_head": (1.6 * sin(t * 62), 3 * sin(t * 47), 0), "chest": (1.2 * sin(t * 58), 0, 0)} if 1.1 < t < 2.1 else {})

# ---------------------------------------------------------------- 4. furrow: the plough does what it was forged for
skill("ground_cut", 3.0, [
    (.3, {"hips@p": (0, -4, 4), "hand_r_at": (24, 50, -6), "weapon": (-20, -40, -20), **FROWN}, "io"), (.4, GRIP, "io"),
    (.85, {"hips@p": (5, -10, 10), "hips": (-6, -20, 0), "body": (-10, -14, 0), "chest": (-18, -30, 0), "neck": S("neck", 6, 40), "h_head": S("h_head", 0, 18), "hand_r_at": (27, 42, 8), "weapon": (-116, -158, 0), "glaive": (0, 180, 0), "foot_l_at": (-13, 7, -8), "foot_r_at": (14, 7, 12)}, "io5"),
    (1.0, {"hips@p": (6, -11, 12), "chest": (-20, -34, 0)}, "io"),
    (1.2, {"hips@p": (-2, -8, -8), "hips": (-6, 10, 0), "body": (-8, 6, 0), "chest": (-12, 12, 0), "neck": S("neck", 4, -10), "h_head": S("h_head", 0, -6), "hand_r_at": (18, 40, -24), "weapon": (-108, -10, 0), "jaw": (-26, 0, 0)}, "in"),
    (1.4, {"hips@p": (-2, -2, -9), "chest": (4, 14, 0), "body": (0, 8, 0), "hand_r_at": (16, 62, -26), "weapon": (-30, 0, 0), "h_head": S("h_head", 4, -6)}, "out"),
    (1.15, {"fx_furrow@s": (1, 1, .02)}, "hold"), (1.65, {"fx_furrow@s": (1, 1, 1.08)}, "out"), (2.5, {"fx_furrow@s": (1, 1, 1.08)}, "lin"), (2.8, {"fx_furrow@s": (.02, 1, 1.08)}, "in"), (2.85, {"fx_furrow@s": 0}, "hold"),
    (1.15, {"fx_wave@p": (0, 0, -40), "fx_wave@s": .5}, "hold"), (1.3, {"fx_wave@p": (0, 0, -80), "fx_wave@s": 1.5}, "out"), (1.75, {"fx_wave@p": (0, 0, -236), "fx_wave@s": 1.7}, "lin"), (1.9, {"fx_wave@p": (0, 0, -262), "fx_wave@s": (1.9, .05, 1)}, "out"), (1.95, {"fx_wave@s": 0}, "hold"),
    *clods(1.2, [((-1) ** k * 17, -56 - 34 * k, .07 * k) for k in range(6)], 22, .9),
    (1.9, {"hips@p": (-2, -3, -9), "weapon": (-34, 0, 0), "chest": (2, 14, 0), "jaw": (-6, 0, 0), **GRIP}, "io"), (2.4, {"hand_l_at@grip": 0, "foot_r_at": (13, 10, 4), "foot_l_at": (-13, 7, 2)}, "io"), home(2.9, "io"),
])

# ---------------------------------------------------------------- 5. war drum (second phase): off the back, onto the ground, three beats
DX, DZ = -20, -33
BEATS = (1.45, 1.95, 2.55)
drumming = []
for k, t in enumerate(BEATS):
    big = (2.4, 3.1, 4.3)[k]
    drumming += [(t - .22, {"hand_l_at@pos": (DX - 12, 62 + 8 * k, DZ + 6), "chest": (0 + 6 * k, 10, 0), "hips@p": (0, -3 + 2 * k, 0)}, "out"), (t, {"hand_l_at@pos": (DX, 21, DZ + 1), "chest": (-28, 16, 0), "hips@p": (0, -13, -4), "jaw": (-20, 0, 0)}, "in3"),
                 (t, {"drum@at": (DX, 6, DZ)}, "lin"), (t + .05, {"drum@at": (DX, 4.6, DZ)}, "lin"), (t + .15, {"drum@at": (DX, 7, DZ)}, "out"), (t + .22, {"drum@at": (DX, 6, DZ), "jaw": (-6, 0, 0)}, "in"),
                 (t, {f"fx_beat_{k % 2}@p": (DX, 0, DZ), f"fx_beat_{k % 2}@s": .3, f"fx_beat_{k % 2}": (0, 0, 0)}, "hold"), (t + .45, {f"fx_beat_{k % 2}@s": (big, 1, big), f"fx_beat_{k % 2}": (0, 40, 0)}, "out"), (t + .5, {f"fx_beat_{k % 2}@s": 0}, "hold")]
skill("war_drum", 4.0, [
    (.35, {"hips@p": (0, -3, 2), "body": (-8, 8, 0), "chest": (-20, 14, 0), "hand_l_at": (-34, 60, 14), **FROWN}, "io"),
    (.5, {"drum@at": (0, 62, 42), "drum@turn": (-20, 0, 0), "drum@free": 0}, "hold"), (.6, {"drum@free": 1}, "lin"),
    (.85, {"drum@at": (-34, 96, 0), "drum@turn": (-60, 60, 0), "hand_l_at": (-40, 76, 0), "chest": (6, 0, 0)}, "out"), (1.1, {"drum@at": (DX, 6, DZ), "drum@turn": (-90, 0, 0), "chest": (-24, 10, 0), "hips@p": (0, -10, -2), "hand_l_at": (-20, 44, -26)}, "in"),
    *ring(1.1, DX, DZ, 1.6, .3),
    (1.1, {"hand_l_at@fix": 0, "hand_l_at@pos": (DX - 8, 40, DZ + 10)}, "hold"), (1.23, {"hand_l_at@fix": 1}, "io"),
    *drumming, *ring(2.55, DX, DZ, 4.3, .55), *crater_at(2.55, DX, DZ, 1.7, .7), *clods(2.55, [(x * 1.2 + DX, z * 1.2 + DZ, l) for x, z, l in AROUND], 20, .7),
    (2.85, {"hand_l_at@fix": 1}, "lin"), (3.05, {"hand_l_at@fix": 0, "chest": (-18, 14, 0)}, "io"),
    (3.0, {"drum@at": (DX, 6, DZ), "drum@turn": (-90, 0, 0)}, "lin"), (3.3, {"drum@at": (-38, 92, 0), "drum@turn": (-50, 50, 0), "hand_l_at": (-42, 72, -4), "chest": (2, 6, 0), "hips@p": (0, 0, 0)}, "out"), (3.6, {"drum@at": (0, 64, 34), "drum@turn": (-26, 6, 0), "hand_l_at": (-34, 60, 8), "drum@free": 1}, "in"), (3.65, {"drum@free": 0}, "lin"),
    home(3.95, "io"),
], second=True)

# ---------------------------------------------------------------- 6. horn toss (second phase): scrape, drop the head, throw
skill("horn_charge", 2.8, [
    (.3, {"hips@p": (0, -6, 6), "hips": (-10, 0, 0), "body": (-14, 0, 0), "chest": (-22, 0, 0), "neck": S("neck", -10), "h_head": S("h_head", -30), "hand_r_at": (36, 40, 10), "weapon": (50, 0, -34), "hand_l_at": (-36, 38, 8), **FROWN}, "io5"),
    (.45, {"foot_l_at": (-13, 9, 0)}, "io"), (.6, {"foot_l_at": (-13, 7, 20), "foot_l": (-20, 14, 0)}, "in"), (.75, {"foot_l_at": (-13, 10, 0), "foot_l": (0, 14, 0)}, "io"), (.9, {"foot_l_at": (-13, 7, 20), "foot_l": (-20, 14, 0)}, "in"),
    *clods(.55, [(-14, 34, 0), (-18, 40, .32), (-10, 42, .34)], 14, .6),
    (1.0, {"hips@p": (0, -9, 12), "chest": (-26, 0, 0), "neck": S("neck", -20), "h_head": S("h_head", -38)}, "io"),
    (1.0, {"mover@p": (0, 0, 0)}, "lin"), (1.25, {"mover@p": (0, 0, -46)}, "in"), (1.45, {"mover@p": (0, 0, -58)}, "out"), (2.0, {"mover@p": (0, 0, -58)}, "lin"),
    (1.12, {"foot_l_at": (-12, 14, -14), "foot_r_at": (12, 7, 6), "foot_l": (10, 0, 0)}, "lin"), (1.25, {"hips@p": (0, -13, -6), "body": (-20, 0, 0), "chest": (-34, 0, 0), "neck": S("neck", -26), "h_head": S("h_head", -34), "foot_l_at": (-13, 7, -62), "foot_r_at": (13, 10, -26), "foot_l": (0, 8, 0), "foot_r": (-24, 0, 0)}, "in"),
    (1.45, {"hips@p": (0, 3, -4), "hips": (4, 0, 0), "body": (10, 0, 0), "chest": (22, 0, 0), "neck": S("neck", 22), "h_head": S("h_head", 34), "jaw": (-26, 0, 0), "hand_r_at": (42, 50, 14), "hand_l_at": (-44, 52, 12), "weapon": (70, 0, -40), "foot_l_at": (-14, 7, -70), "foot_r_at": (14, 7, -46), "foot_r": (0, -10, 0)}, "out3"),
    *ring(1.35, 0, -128, 1.8, .4), *clods(1.32, [(x * .8, z * .8 - 124, l) for x, z, l in AROUND][3:] + [(x * .8, z * .8 - 124, l) for x, z, l in AROUND][:3], 30, .5),
    (1.3, {"fx_wave@p": (0, 0, -120), "fx_wave@s": (1.2, .2, 1)}, "hold"), (1.5, {"fx_wave@p": (0, 30, -124), "fx_wave@s": (1.5, 2, 1)}, "out"), (1.65, {"fx_wave@p": (0, 70, -120), "fx_wave@s": (1.2, .05, 1)}, "in"), (1.7, {"fx_wave@s": 0}, "hold"),
    (1.9, {"chest": (18, 0, 0), "h_head": S("h_head", 26), "jaw": (-14, 0, 0), "hips@p": (0, 1, -4)}, "io"),
    (1.95, {"foot_l_at": (-14, 7, -70), "foot_r_at": (14, 7, -46)}, "lin"), (2.2, {"mover@p": (0, 0, -40), "foot_r_at": (12, 13, -26), "foot_l_at": (-13, 7, -68), "foot_r": (0, 0, 0), "chest": (-10, 0, 0), "hips@p": (0, -3, 0)}, "io"), (2.45, {"mover@p": (0, 0, -16), "foot_r_at": (12.5, 7, -6), "foot_l_at": (-13, 13, -28)}, "io"),
    home(2.75, "io", **{"mover@p": (0, 0, 0)}),
], second=True)

# ---------------------------------------------------------------- spawn, second phase, hurt, death
mo.clip("spawn", 3.4, [
    (0, {"mover@p": (0, 230, 0), "fx_moon@s": .1, "fx_moon@p": (0, 120, 40), "foot_r_at": (12, 236, 0), "foot_l_at": (-12, 232, 8), **AIR, "weapon": (40, 0, -30), "hand_r_at": (32, 62, -8), "hand_l_at": (-40, 66, -4), "chest": (6, 0, 0)}),
    (.4, {"fx_moon@s": 2.6}, "out3"), (.95, {"fx_moon@s": 2.8}, "lin"), (1.15, {"fx_moon@s": (3.2, .04, 1)}, "in"), (1.2, {"fx_moon@s": 0}, "hold"),
    (.55, {"mover@p": (0, 230, 0), "foot_r_at": (12, 236, 0), "foot_l_at": (-12, 232, 8)}, "lin"), (.95, {"mover@p": (0, 0, 0), "foot_r_at": (15, 7, -6), "foot_l_at": (-15, 7, 10), "foot_r": (0, -14, 0), "foot_l": (0, 18, 0)}, "in"),
    (1.05, {"hips@p": (0, -19, 0), "hips": (-12, 0, 0), "body": (-16, 0, 0), "chest": (-30, 0, 0), "neck": S("neck", -10), "hand_l_at": (-26, 28, -16), "hand_r_at": (36, 46, -2), "weapon": (24, 0, -40)}, "out3"),
    *ring(.95, 0, 0, 4.4, .6), *crater_at(.95, 0, 0, 2.1, 1.3), *clods(.95, [(x * 1.3, z * 1.3, l) for x, z, l in AROUND], 30, 1.2),
    (1.6, {"hips@p": (0, -17, 0), "neck": S("neck", -8), "chest": (-28, 0, 0)}, "io"),
    (1.9, {"neck": S("neck", 8), "h_head": S("h_head", 6), "eye_r@s": (1, 1, 1)}, "io"),
    (2.3, {"hips@p": (0, 1, 0), "hips": S("hips"), "body": (2, 0, 0), "chest": (4, -6, 0), "hand_r_at": (34, 52, -10), "weapon": (0, 0, -14), "hand_l_at": (-36, 42, -6), "jaw": (-4, 0, 0)}, "io5"),
    (2.45, {"hand_r_at": (31, 34, -12), "weapon": S("weapon"), "chest": S("chest", -4), "h_head": S("h_head", 10), "jaw": (-24, 0, 0)}, "in"), *ring(2.45, 34, -16, 1, .35),
    (2.75, {"jaw": (-20, 0, 0), "h_head": S("h_head", 8)}, "io"), home(3.3, "io", **{"jaw": (0, 0, 0)}),
], layer=lambda t: {"h_head": (0, 6 * sin((t - 2.45) * 30) * (1 - (t - 2.45) / .4), 0)} if 2.45 < t < 2.85 else {})

BURST = []
for k, b in enumerate(ARMOR):
    side = 1 if m.pivot[b][0] > 0 else -1
    out = (side * (46 + 22 * h("bx", k)), 26 + 24 * h("by", k), -30 + 50 * h("bz", k))
    BURST += [(1.65, {b + "@p": (0, 0, 0), b: m.stance[b]}, "lin"), (1.95, {b + "@p": out, b: (200, 90 * side, 150 * side)}, "out"), (2.25, {b + "@p": (out[0] * 1.7, -26 - m.pivot[b][1] * .4, out[2] * 1.7), b: (420, 160 * side, 260 * side)}, "in"), (2.2, {b + "@s": 1}, "lin"), (2.35, {b + "@s": 0}, "lin")]
mo.clip("enrage", 3.6, [
    (.2, {"hips@p": (0, -6, 6), "chest": (8, 14, 8), "neck": S("neck", -16), "h_head": S("h_head", 10, 14, 10), "jaw": (-16, 0, 0), "hand_l_at": (-36, 50, 0)}, "out3"),
    (.6, {"hips@p": (0, -16, 0), "hips": (-10, 0, 0), "body": (-16, 0, 0), "chest": (-30, 0, 0), "neck": S("neck", -22), "h_head": S("h_head", -20), "jaw": (-4, 0, 0), "hand_l_at": (-14, 40, -24)}, "io"),
    (1.5, {"hips@p": (0, -18, 0), "chest": (-34, 0, 0), "hand_l_at": (-12, 46, -20)}, "io"),
    (1.1, {r + "@s": 0 for r in RAGE_BONES}, "hold"), (1.45, {"rage_eye_r@s": 1.6, "rage_eye_l@s": 1.6, "rage_horn_r@s": 1, "rage_horn_l@s": 1}, "in"), (2.4, {"rage_eye_r@s": 1.5, "rage_eye_l@s": 1.5}, "lin"), (3.4, {"rage_eye_r@s": 1, "rage_eye_l@s": 1}, "io"),
    (1.72, {"hips@p": (0, 3, -2), "hips": (0, 0, 0), "body": (8, 0, 0), "chest": (24, 0, 0), "neck": S("neck", 12), "h_head": S("h_head", 24), "jaw": (-36, 0, 0), "hand_l_at": (-50, 58, 6), "hand_r_at": (44, 54, 0), "weapon": (10, 0, -40)}, "back"),
    (1.65, {"rage_mane@s": (1, .1, 1), "mane@s": 1, "rage_chest@s": 0}, "hold"), (1.9, {"rage_mane@s": (1.15, 1.35, 1.1), "mane@s": 0, "rage_chest@s": 1}, "back"), (2.6, {"rage_mane@s": 1}, "io"),
    *BURST, *roar(1.72, 8, .15), *ring(1.72, 0, 0, 5, .8), *crater_at(1.72, 0, 0, 2, 1.2), *clods(1.72, [(x * 1.2, z * 1.2, l) for x, z, l in AROUND], 30, 1.1),
    (2.8, {"chest": (20, 0, 0), "h_head": S("h_head", 20), "jaw": (-32, 0, 0), "hand_l_at": (-48, 58, 6), "hand_r_at": (42, 54, 0), "weapon": (10, 0, -36), "hips@p": (0, 2, -2)}, "io"),
    home(3.5, "io", **CROUCH),
], layer=lambda t: {"h_head": (1.6 * sin(t * 62), 3 * sin(t * 47), 0), "chest": (1.4 * sin(t * 58), 1.2 * sin(t * 71), 0)} if .7 < t < 2.9 else {}, always={r + "@s": 0 for r in RAGE_BONES})


mo.clip("hurt", .5, [(.1, {"hips@p": (0, -4, 5), "chest": (2, 12, 6), "neck": S("neck", -14), "h_head": S("h_head", 8, 16, 12), "jaw": (-20, 0, 0), "hand_l_at": (-36, 48, 2), "eye_r@s": (1, .2, 1), "eye_l@s": (1, .2, 1)}, "out3"),
                       (.25, {"hips@p": (0, -5, 3), "chest": (-14, 6, 3)}, "io"), (.35, {"eye_r@s": 1, "eye_l@s": 1}, "io"), home(.5, "io")])

mo.clip("death", 4.4, [
    (.2, {"hips@p": (0, -4, 8), "chest": (12, 14, 8), "neck": S("neck", -10), "h_head": S("h_head", 24, 10, 10), "jaw": (-30, 0, 0), "hand_l_at": (-40, 54, 4), "brow_r": (0, 0, -8), "brow_l": (0, 0, 8)}, "out3"),
    (.7, {"hips@p": (-3, -8, 4), "chest": (-20, -10, -6), "neck": S("neck", -14), "h_head": S("h_head", -10, 0, -8), "jaw": (-10, 0, 0), "foot_l_at": (-14, 7, 16)}, "io"),
    # he leans on the glaive once more, then the knees go
    (1.2, {"hips@p": (2, -3, 0), "chest": (-6, 4, 0), "neck": S("neck", 4), "h_head": S("h_head", 6), "hand_l_at": (16, 44, -26)}, "io"),
    (1.7, {"hips@p": (0, -17, -2), "hips": (-6, 0, 0), "body": (-8, 0, 0), "chest": (-18, 0, 0), "foot_r_at": (14, 8, 12), "foot_l_at": (-14, 8, 20), "foot_r": (-60, -10, 0), "foot_l": (-60, 14, 0), "neck": S("neck", -12)}, "in"),
    *ring(1.7, 0, 0, 2.4, .5),
    (1.85, {"hips@p": (0, -15.6, -2)}, "out"), (2.0, {"hips@p": (0, -17, -2)}, "in"),
    (2.4, {"chest": (-10, 0, 4), "h_head": S("h_head", 14), "neck": S("neck", 6), "eye_r@s": 1, "eye_l@s": 1}, "io"),
    (2.95, {"hips": (-34, 0, 6), "body": (-20, 0, 4), "chest": (-24, 0, 6), "neck": S("neck", 14, 0, 14), "h_head": S("h_head", 20, 16, 20), "hips@p": (0, -19, -10), "hand_l_at": (-34, 50, -22), "hand_r_at": (32, 50, -22), "jaw": (-14, 0, 0), "eye_r@s": (1, .3, 1), "eye_l@s": (1, .3, 1)}, "in3"),
    *ring(2.95, 0, -50, 2.6, .5), *clods(2.95, [(x * .9, z * .9 - 46, l) for x, z, l in AROUND], 12, .9),
    (3.1, {"hips": (-31, 0, 6)}, "out"), (3.25, {"hips": (-34, 0, 6)}, "in"), (3.6, {"eye_r@s": (1, 0, 1), "eye_l@s": (1, 0, 1), "jaw": (-8, 0, 0), "tail_1": (76, 0, 0)}, "io"),
    # the pole slips out of the hand
    (2.3, {"weapon": S("weapon")}, "lin"), (2.95, {"weapon": (-40, 0, -50)}, "in"), (3.15, {"weapon": (-70, 0, -62)}, "in"), (3.25, {"weapon": (-64, 0, -60)}, "out"), (3.35, {"weapon": (-70, 0, -62)}, "in"),
    # the drum comes off, lands on its rim and spins down like a coin
    (2.9, {"drum@at": (0, 48, 6), "drum@turn": (-60, 0, 0), "drum@free": 0}, "hold"), (3.0, {"drum@free": 1}, "lin"), (3.25, {"drum@at": (-76, 17, 34), "drum@turn": (0, 40, 0)}, "in"),
    *[(3.25 + .1 * k, {"drum@at": (-76 - 2 * k, 6 + 11 * (1 - k / 9) ** 1.4, 35), "drum@turn": (-90 + (90 * (1 - k / 9) ** 1.4) * 1, 40 + 95 * k, 0)}, "lin") for k in range(1, 10)],
], loop="hold", always={**RAGING, "rage_eye_r@s": 0, "rage_eye_l@s": 0, "rage_horn_r@s": 0, "rage_horn_l@s": 0, "rage_chest@s": 0}, loose=.8)

# ================================================================ the tree in the file
# A man with the body of a buffalo: the hips carry everything, also his leaps. All that is tied on (armour, drum, bell,
# glaive) is a bone of its own, because it swings, is used, or flies off when he loses his temper. ? = bare hide and glow after that.
TREE = """
hitbox [45 80 64]
hips
  belly = body
    chest
      armor_chest
      warpaint = rage_chest ?
      mane
      mane_raised = rage_mane ?
      drum
      neck
        beard
        hi_head = h_head
          jaw
          nose_ring
          eyes = eye_r + eye_l
          glowing_eyes = rage_eye_r + ~rage_eye_l ?
          brow_right = brow_r
          brow_left = brow_l
          ear_right = ear_r
          ear_left = ear_l
          forelock
          horn_right = horn_r
            glowing_horn_right = rage_horn_r ?
            bell = charm
          horn_left = horn_l
            glowing_horn_left = rage_horn_l ?
      arm_right = arm_r
        armor_shoulder_right = armor_shoulder_r
        forearm_right = fore_r + hand_r
          armor_wrist_right = armor_wrist_r
          grip = weapon
            glaive
              tassel
      arm_left = arm_l
        armor_shoulder_left = armor_shoulder_l
        forearm_left = fore_l + hand_l
          armor_wrist_left = armor_wrist_l
  loincloth = cloth_f
  loincloth_back = cloth_b
  armor_hip_right = armor_hip_r
  armor_hip_left = armor_hip_l
  tail = tail_1
    tail2 = tail_2
      tail3 = tail_3
  thigh_right = thigh_r
    shin_right = shin_r
      armor_shin_right = armor_shin_r
      hoof_right = foot_r
  thigh_left = thigh_l
    shin_left = shin_l
      armor_shin_left = armor_shin_l
      hoof_left = foot_l
fx
  ring = fx_ring
  splash = fx_splash
  crack = fx_crack
  dirt = fx_clod_0
  dirt2 = fx_clod_1
  dirt3 = fx_clod_2
  dirt4 = fx_clod_3
  dirt5 = fx_clod_4
  dirt6 = fx_clod_5
  slash = fx_slash_0
  slash2 = fx_slash_1
  moon = fx_moon
  furrow = fx_furrow
  wave = fx_wave
  roar_ring = fx_roar_0
  roar_ring2 = fx_roar_1
  roar_ring3 = fx_roar_2
  drum_ring = fx_beat_0
  drum_ring2 = fx_beat_1
"""
lengths = arrange(m, TREE, second=("idle_rage", "walk_rage", "war_drum", "horn_charge", "enrage", "death"), restless=("tail", "tail2", "tail3", "bell", "nose_ring", "beard", "tassel", "loincloth", "loincloth_back", "armor_hip_right", "armor_hip_left"))
m.save(HERE.parent / "models" / "boss_beast.bbmodel")
fight("boss_beast", lengths, "enrage", "rage", ("warpaint", "mane_raised", "glowing_eyes", "glowing_horn_right", "glowing_horn_left"),
      ("mane", "armor_chest", "armor_shoulder_right", "armor_shoulder_left", "armor_wrist_right", "armor_wrist_left", "armor_hip_right", "armor_hip_left", "armor_shin_right", "armor_shin_left"))

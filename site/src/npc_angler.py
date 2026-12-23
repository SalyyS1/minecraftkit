"""Cat angler: a cone hat, a crooked rod and a washtub that is far too small for the fish in it.
Run `python3 -B npc_angler.py`."""
import math

from npc_base import *

FUR = ramp("3f4256", "5b6076", "7e8597", "a5acb8", "cdd2d6")
BELLY = ramp("a59aa4", "cdc3c4", "e6ddd8", "f2ebe2", "fbf6ec")
VEST = ramp("6a2f1c", "954a24", "c2702d", "e09a44", "f4c574")
SHIRT = ramp("2c3f5e", "3c5a7e", "52789c", "7a9eb8", "aac6d2")
PANTS = ramp("3b3a2e", "56553f", "757353", "97946c", "bab78c")
WATER = ramp("1f5f8a", "2f86ad", "4fb0c8", "86d3dc", "d3f4ee")
FISH = ramp("8a2f2a", "c44a2e", "ee7a35", "fbae55", "ffe0a0")
TUB = ramp("4a3026", "6d4632", "926244", "b7845a", "d6aa7c")
TAPE = ramp("2c2a35", "413f4d", "5c5a6a", "7d7b8a", "a2a0ac")

def tabby(f, p, u, v_, w, hh):
    base = 2.5 + (.6 if v_ == 0 else -.6 if v_ == hh - 1 else 0)
    if f in ("east", "west", "south", "up") and (v_ if f != "up" else u) % 6 in (2, 3) and (u if f != "up" else v_) % 9 < 7: base -= 1.2
    return pick(FUR, base - (1 if f == "down" else 0))

# The cat sits on a crate; its feet rest on the ground in front.
SEAT = 7.4             # top of the crate; the hips sink by LOW when the cat sits down
LOW = 1.9
v = Villager("npc_angler", hip=11, waist=15, shoulder=(5.2, 23.2, 1.6), neck=(0, 25.2, 1.6), leg=(3.8, 3.4), arm=(3.6, 3.2), reach=(6.4, 6.4),
             stance=2.9, depth=2, sleeve=cloth(SHIRT, "sl", 2.4), trouser=cloth(PANTS, "tr", 2.2), palm=paw(FUR, BLUSH),
             foot=lambda m, b, x, z, d: m.cube(b, "foot", (x - 1.9, 0, z - 4), (x + 1.9, 2.2, z + 1.8), lambda f, p, u, v_, w, hh: pick(BELLY, 2.6) if p[2] < z - 2 else tabby(f, p, u, v_, w, hh)))
m = v.m

# ---------------------------------------------------------------- body
m.bevel("body", "hips", (-4.6, 9.4, -1.4), (4.6, 15.6, 5.6), 1.6, cloth(PANTS, "hips", 2.2))
m.bevel("chest", "chest", (-4.4, 14.6, -1.4), (4.4, 25, 5), 1.6, cloth(SHIRT, "ch", 2.4))
def vest(f, p, u, v_, w, hh):
    if f == "north" and abs(p[0]) < .9 + (p[1] - 14) * .12: return CLEAR
    if v_ == hh - 1: return pick(VEST, .6)
    if f == "north" and 2.2 < abs(p[0]) < 4.4 and 16.2 < p[1] < 19.2: return pick(VEST, 3.4 if p[1] > 18.6 else 1 if p[1] < 16.8 else 2.8)
    return cloth(VEST, "ve", 2.4, 1)(f, p, u, v_, w, hh)
m.bevel("chest", "vest", (-4.9, 14, -1.9), (4.9, 24.4, 5.5), 1.8, vest)
m.cube("chest", "pouch", (3.4, 13.4, -2.8), (6.2, 16.8, .4), edged(cloth(VEST, "pch", 1.4), VEST, 3, 1, ("top",)))
m.cube("chest", "neckerchief", (-3.4, 23.6, -2.2), (3.4, 25.6, 4.6), cloth(RED, "nk", 2.4))
# the tail hangs behind the crate and curls up
TAIL = [((0, 11.4, 5), (0, 10.4, 11)), ((0, 10.4, 10.6), (0, 8.6, 16)), ((0, 8.8, 15.6), (0, 11, 20)), ((0, 10.6, 19.6), (0, 15, 21.4))]
par = "body"
for i, (a, b) in enumerate(TAIL, 1):
    m.bone(f"tail_{i}", a, par)
    par = f"tail_{i}"
    w = 1.5 - .12 * i
    d = math.dist(a, b)
    ang = math.degrees(math.atan2(b[1] - a[1], b[2] - a[2]))
    snap = 22.5 * round(ang / 22.5)
    m.cube(par, "tail", (-w, a[1] - w, a[2] - .5), (w, a[1] + w, a[2] + d + .5), (lambda f, p, u, v_, w_, hh: pick(BELLY, 3)) if i == 4 else tabby, rot=("x", -snap), origin=a)

# ---------------------------------------------------------------- head
Z = -4.4
m.bevel("h_head", "skull", (-6, 24.6, -4.4), (6, 33.8, 5), 1.8, lambda f, p, u, v_, w, hh: pick(BELLY, 2.8) if f in ("north",) and p[1] < 27.6 else tabby(f, p, u, v_, w, hh))
m.cube("h_head", "muzzle", (-2.6, 25, -6), (2.6, 28, -4), lambda f, p, u, v_, w, hh: pick(INK, 1) if f == "north" and (v_ == 3 and u in (w // 2 - 3, w // 2 + 2, w // 2 - 1, w // 2) or v_ == 4 and u in (w // 2 - 2, w // 2 + 1)) else soft(BELLY, 2.8)(f, p, u, v_, w, hh))
m.cube("h_head", "nose", (-.8, 27.4, -6.5), (.8, 28.4, -5.4), flat(BLUSH, 1.4))
CAT = [".ggg.............ggg.", "gGkkg...........gkkGg", "gGkkg...........gkkGg", "ggkkg...........gkkgg", ".ggg.............ggg."]
CAT = [r[:9] + r[10:] for r in CAT]
m.plane("h_head", "face", (-5, 28, -4.44), (5, 30.5, -4.44), art(CAT, {"g": pick(GOLD, 3), "G": pick(GOLD, 4), "k": pick(INK, 0)}))
v.face(-4.46, (3.9, 29.3), lambda f, p, u, v_, w, hh: pick(INK, 1) if v_ == hh - 1 else pick(FUR, 2), brow=(2.6, 31.6, FUR[:1] * 5), mouth=(0, 25.8, 2, 1.8, -6.06), size=(2.4, 2.6))
for d, nm in SIDES:
    m.bone(f"whisk_{nm}", (2.4 * d, 26.6, -5), "h_head")
    lo, hi = sorted((2.4 * d, 9.4 * d))
    m.plane(f"whisk_{nm}", "whisker", (lo, 24.6, -5.2), (hi, 28.6, -5.2), lambda f, p, u, v_, w, hh: pick(WHITE, 3) if v_ in (1 + int(abs(p[0]) > 6), 4, 7 - int(abs(p[0]) > 6)) and abs(p[0]) < 9.2 - .5 * abs(v_ - 4) else CLEAR, rot=("y", -22.5 * d), origin=(2.4 * d, 26.6, -5.2))
    m.bone(f"ear_{nm}", (4.6 * d, 32.6, 1), "h_head")
    m.cube(f"ear_{nm}", "ear", (4.9 * d - 1.9, 32.6, .2), (4.9 * d + 1.9, 36.6, 1.6), lambda f, p, u, v_, w, hh, d=d: pick(BLUSH, 1.4) if f == "north" and 1 < u < w - 2 and v_ > 1 else tabby(f, p, u, v_, w, hh), rot=("z", -22.5 * d))
    m.cube("h_head", "cheek", (min(5.4 * d, 8 * d), 25, -1.4), (max(5.4 * d, 8 * d), 29, -1.4), lambda f, p, u, v_, w, hh: pick(FUR, 3) if abs(p[0]) < 8 - (v_ % 3) * .9 else CLEAR, rot=("y", 22.5 * d))

# cone hat: two real tapers, woven rings, a chin strap
def woven(f, p, u, v_, w, hh):
    r = v_ % 4
    x = 2.6 - (1.5 if r == 3 else 0) + (.6 if (u + (v_ // 4) * 3) % 6 < 2 else 0) + (.7 if r == 0 else 0)
    return pick(STRAW, x - (.9 if v_ >= hh - 2 else 0))
under = lambda f, p, u, v_, w, hh: pick(STRAW, .8 + ((u // 2 + v_ // 2) % 2) * .6)
m.bone("hat", (0, 33.4, .4), "h_head", rot=(5, 0, -4))
m.skirt("hat", "cone", (0, .4), 41.4, 33.6, (2.2, 2.2), woven, angle=45, inner=under)
m.cube("hat", "cone_tip", (-2.3, 41, -1.9), (2.3, 42.6, 2.7), woven)
m.cube("hat", "cone_knob", (-1.2, 42.4, -.8), (1.2, 44, 1.6), flat(STRAW, 3))
m.cube("hat", "cone_core", (-5.2, 33.6, -4.8), (5.2, 37.8, 5.6), under)
for a, d in ((0, -1),):
    m.plane("hat", "patch", (2.4, 35.6, -6.6), (6, 39.6, -6.6), art(["..rrr..", ".rRRRr.", "rRRRRRr", "rRRRRRr", "rRRRRRr", ".rRRRr.", "..rrr.."], {"r": pick(RED, 1), "R": pick(RED, 3)}), rot=("x", 45), origin=(4, 37.6, -5.4))

# ---------------------------------------------------------------- crate, tub, water
def crate(f, p, u, v_, w, hh):
    if f in VERT and (u < 2 or u >= w - 2 or v_ < 2 or v_ >= hh - 2): return pick(WOOD, 3 if v_ == 0 or u == 0 else 2)
    if f in VERT and abs(u - v_ * w / hh) < 1.6: return pick(WOOD, 2.6)
    return wood(DARKWOOD, "crate", 0, 3, 2.4)(f, p, u, v_, w, hh) if f != "up" else wood(WOOD, "ct", 0, 3.2, 2.4)(f, p, u, v_, w, hh)
m.bone("crate", (0, 0, 3))
m.cube("crate", "crate", (-6.4, 0, -1.6), (6.4, SEAT, 10), crate)
m.cube("crate", "cushion", (-5.6, SEAT, -1.2), (5.6, SEAT + 1, 8), stripes(flat(RED, 2.4), flat(CREAM, 2.6), 3, 0))
TZ, TR, TT = -20, 8.4, 7.6                 # washtub centre, radius, height of the rim
m.bone("tub", (0, 0, TZ))
def staves(f, p, u, v_, w, hh):
    if v_ in (3, 4, hh - 4, hh - 3): return pick(IRON, 3 if v_ in (3, hh - 4) else 1)
    c = across(f, p)
    k = math.floor(c / 2.3)
    return pick(TUB, .4 if c / 2.3 - k < .22 else 2.2 + (h("st", f, k) - .5) * 1.4 + (1 if v_ == 0 else 0))
m.ring("tub", "stave", (0, TZ), TR, 1.4, 0, TT, staves)
m.drum("tub", "bottom", (0, TZ), TR - .4, .2, 1.2, wood(TUB, "bt", 0, 3, 1))
for d in (-1, 1): m.cube("tub", "handle", (d * 8.4 - 1, TT - .6, TZ - 2), (d * 8.4 + 1, TT + 2.2, TZ + 2), lambda f, p, u, v_, w, hh: CLEAR if f in ("east", "west") and 1 < u < w - 2 and 1 < v_ < 4 else staves(f, p, u, 9, w, hh))
m.bone("water", (0, 6, TZ))
def pool(f, p, u, v_, w, hh):
    d = math.hypot(p[0], p[2] - TZ)
    if f != "up": return pick(WATER, 1)
    return pick(WATER, 3.6 if abs(d - 6.4) < .5 or abs(d - 3) < .35 and (u + v_) % 5 else 2.4 - (h("w", u // 4, v_ // 2) > .7))
m.drum("water", "water", (0, TZ), TR - .8, 5, 6, pool)
for i in range(6):
    m.bone(f"fx_drop_{i + 1}", (0, 6, TZ))
    m.cube(f"fx_drop_{i + 1}", "drop", (-.7, 5.3, TZ - .7), (.7, 6.7, TZ + .7), lambda f, p, u, v_, w, hh: pick(WATER, 4 if (u, v_) == (0, 0) or f == "up" else 2.6))
m.bone("fx_ring", (0, 6.15, TZ))
m.plane("fx_ring", "ripple", (-4, 6.15, TZ - 4), (4, 6.15, TZ + 4), disc(flat(WATER, 3.6), (0, 0, TZ), 3.9, inner=3.1))
m.bone("fx_sweat", (6.6, 32, -3), "h_head")
m.cube("fx_sweat", "sweat", (6.2, 30.6, -4), (7.4, 32.6, -2.8), lambda f, p, u, v_, w, hh: pick(WATER, 4 if v_ == 0 else 3))

# a bucket with one tiny fish tail for company
m.bone("bucket", (12, 0, -6))
m.drum("bucket", "bucket", (12, -6), 3.2, 0, 5.6, lambda f, p, u, v_, w, hh: pick(WATER, 2.4) if f == "up" else staves(f, p, u, v_ + 1, w, hh))
m.bone("small_tail", (12, 5.4, -6), "bucket")
def fin(r, points=2):
    def paint(f, p, u, v_, w, hh):
        x, y = abs((u + .5) / w - .5) * 2, 1 - (v_ + .5) / hh
        return CLEAR if x > .25 + y * .9 or y > .6 + .42 * x else pick(r, 2.4 + (u % 3 == 0) - 1.4 * (1 - y))
    return paint
m.plane("small_tail", "small_tail", (10, 5, -6), (14, 10, -6), fin(WATER), rot=("y", 22.5))

# ---------------------------------------------------------------- the fish: longer than the tub is wide
FO = np.array((0, 2, TZ), float)        # rest: mouth up, hidden by scale until it shows itself
m.bone("fish", tuple(FO))
def scales(f, p, u, v_, w, hh):
    if f in ("east", "west"):
        k = p[2] - TZ                    # belly lighter than the back
        i = 2.6 + (.9 if (v_ + (u // 2 % 2) * 2) % 4 == 0 else 0) - (.9 if k > 1.6 else 0)
        return pick(CREAM, 3) if k < -1.8 else pick(FISH, i)
    return pick(CREAM, 2.8) if f == "north" else pick(FISH, 1.6 + (v_ % 4 == 0)) if f == "south" else pick(FISH, 2)
x, y, z = FO
m.bevel("fish", "fish_body", (-2.6, y - 2, z - 3.4), (2.6, y + 9, z + 3.4), 1, scales)
def fish_head(f, p, u, v_, w, hh):
    if f in ("east", "west"):
        if math.hypot(p[1] - (y + 11.4), p[2] - z - .4) < 1.3: return pick(INK, 0) if math.hypot(p[1] - (y + 11.4), p[2] - z - .4) < .75 else pick(WHITE, 4)
    return scales(f, p, u, v_, w, hh)
m.cube("fish", "fish_head", (-2.2, y + 8.6, z - 2.8), (2.2, y + 13.6, z + 2.8), fish_head)
m.cube("fish", "fish_lip", (-1.8, y + 13.2, z - 2.2), (1.8, y + 14.6, z + 2.2), lambda f, p, u, v_, w, hh: pick(BLUSH, 0) if f == "up" and 0 < u < w - 1 and 0 < v_ < hh - 1 else pick(FISH, 3.4))
m.plane("fish", "fish_back", (0, y - 1, z + 3), (0, y + 9, z + 7), lambda f, p, u, v_, w, hh: pick(FISH, 1.4 + (v_ % 3 == 0) * 1.6) if p[2] - z - 3 < 3.8 * math.sin(math.pi * min(1, max(0, (p[1] - y + 1.4) / 10.4))) - (v_ % 3 == 1) * .7 else CLEAR)
for d, nm in SIDES:
    m.bone(f"fin_{nm}", (2.4 * d, y + 7, z), "fish")
    lo, hi = sorted((2.4 * d, 6.6 * d))
    m.plane(f"fin_{nm}", "fin", (lo, y + 3.6, z), (hi, y + 8, z), lambda f, p, u, v_, w, hh: pick(FISH, 3 if v_ % 3 == 0 else 1.8) if abs(p[0]) - 2.4 < 4 * (1 - abs(p[1] - y - 6) / 3) + .4 else CLEAR, rot=("y", 22.5 * d))
m.bone("fish_tail", (0, y - 1.6, z), "fish")
m.cube("fish_tail", "tail_root", (-1.4, y - 5, z - 2), (1.4, y - 1, z + 2), scales)
m.plane("fish_tail", "tail_fin", (0, y - 11, z - 5), (0, y - 4.4, z + 5), lambda f, p, u, v_, w, hh: pick(FISH, 3.2 if u % 3 == 0 else 1.8) if abs(p[2] - z) < 1 + (y - 4.4 - p[1]) * .75 and (p[1] > y - 8 or abs(p[2] - z) > (y - 8 - p[1]) * 1.4) else CLEAR)

# ---------------------------------------------------------------- rod: lies along the fist (local -Z is the thumb side)
HX, HY, HZ = v.arms["r"].grip
m.bone("rod", (HX, HY, HZ), "hand_r")
def bamboo(f, p, u, v_, w, hh):
    k = (p[2] - HZ) % 5
    return pick(STRAW, .6 if k < .5 else 3.4 if u == 0 or v_ == 0 else 2.4)
m.cube("rod", "rod_grip", (HX - .8, HY - .8, HZ - 1.6), (HX + .8, HY + .8, HZ + 5.6), lambda f, p, u, v_, w, hh: pick(RED, 2.8 if int(p[2] * 2) % 3 else 1))
m.cube("rod", "rod_1", (HX - .55, HY - .55, HZ - 11), (HX + .55, HY + .55, HZ - 1.4), bamboo)
m.bone("rod_2", (HX, HY, HZ - 10.8), "rod")
m.cube("rod_2", "rod_2", (HX - .42, HY - .42, HZ - 18), (HX + .42, HY + .42, HZ - 10.6), bamboo)
m.bone("rod_3", (HX, HY, HZ - 17.8), "rod_2")
m.cube("rod_3", "rod_3", (HX - .3, HY - .3, HZ - 24.4), (HX + .3, HY + .3, HZ - 17.6), bamboo)
TIP = (HX, HY, HZ - 24.2)
m.cube("rod", "reel", (HX - 1.5, HY - 2.8, HZ - 3.6), (HX + .9, HY - .4, HZ - 1.2), metal(IRON, 2))
# line: one unit long plane, stretched by scale between tip and float
m.bone("line", (0, 40, TZ))
m.plane("line", "line", (-.12, 24, TZ), (.12, 40, TZ), lambda f, p, u, v_, w, hh: pick(WHITE, 3))
m.plane("line", "line_b", (0, 24, TZ - .12), (0, 40, TZ + .12), lambda f, p, u, v_, w, hh: pick(WHITE, 2))
m.bone("bobber", (0, 6, TZ))
m.cube("bobber", "bobber", (-1.1, 5, TZ - 1.1), (1.1, 7.6, TZ + 1.1), lambda f, p, u, v_, w, hh: pick(RED, 3 if u == 0 else 2.2) if f == "up" or v_ < 3 and f in VERT else pick(WHITE, 3 if v_ == 3 else 2.4))
m.cube("bobber", "bobber_pin", (-.3, 7.4, TZ - .3), (.3, 9, TZ + .3), flat(INK, 2))

# ================================================================ motion
UPR = lambda pitch, side=0.0: ((-side, math.sin(math.radians(pitch)), -math.cos(math.radians(pitch))), (-.75, -.5, -.25))  # rod direction
HOLD_R = (3.4, 17.4, -6.4)
low = lambda keys: [(t, tuple(a - (LOW if i == 1 else 0) for i, a in enumerate(p)) if isinstance(p, tuple) else p, *r) for t, p, *r in keys]
FX = [f"fx_drop_{i + 1}" for i in range(6)] + ["fx_ring", "fx_sweat"]


def sit(c, **moved):
    c.pos("body", (0, (0, .7 - LOW, 0)))    # the hips rest on the cushion
    v.stand(c, **(moved or {s: [(0, (.4 * d, 0, -5.4))] for d, s in SIDES}))


def rest_left(t=0): return (-3.2, 13.6, -6.2), (1, .5, 0), (.3, -.35, -1)


def soft_parts(c):
    c.dangle("ear_r", (6, 37, 1), 200, 12).dangle("ear_l", (-6, 37, 1), 200, 12).dangle("hat", (0, 44, .4), 130, 9, limit=12)
    c.dangle("whisk_r", (9, 26.6, -5), 120, 7, limit=20).dangle("whisk_l", (-9, 26.6, -5), 120, 7, limit=20)
    for i in (2, 3, 4): c.dangle(f"tail_{i}", TAIL[i - 1][1], 70, 5, limit=35)


def tackle(c, bob):
    """Float at bob(t), line from the real rod tip to the float. Call when the arm is baked."""
    c.place("bobber", lambda t: (bob(t), (0, 0, 0)))
    def ends(t): return c.point("rod_3", TIP, t), np.array(bob(t), float) + (0, 2.6, 0)
    def where(t):
        a, b = ends(t)
        return a, between((0, -1, 0), b - a)
    c.place("line", where)
    c.scale("line", *[(t, (1, np.linalg.norm(ends(t)[1] - ends(t)[0]) / 16, 1), "linear") for t in c.times])


def ripple(c, *times):
    keys = [(0, 0)]
    for t in times: keys += [(t, (.2, 1, .2), "hold"), (t + .7, (1.6, 1, 1.6), "out"), (t + .75, 0, "linear")]
    c.scale("fx_ring", *keys)


def splash(c, t0, k, power=1.0):
    """Drops leave the tub in a fan and fall."""
    for i in range(6):
        a = i * 1.05 + k
        p0, p1 = (0, 0, 0), (math.cos(a) * 12 * power, -6, math.sin(a) * 12 * power)
        c.pos(f"fx_drop_{i + 1}", *[(0, p0)], *[(t0 + .06 * n, tuple(arc(p0, p1, 9 * power + i % 3 * 2, n / 10)), "linear") for n in range(11)], (c.length, p0, "hold"))
        c.scale(f"fx_drop_{i + 1}", (0, 0), (t0, .8 + .3 * (i % 2), "hold"), (t0 + .5, .7 + .3 * (i % 2)), (t0 + .6, 0), (c.length, 0, "hold"))


FLOAT = np.array((0, 6, TZ), float)
bobbing = lambda t, L: FLOAT + (0, .35 * math.sin(2 * math.pi * 3 * t / L), 0)

# ---------------------------------------------------------------- idle: waits, tail flicks, half asleep
L = 6.0
c = v.clip("idle", L, True)
c.bend("body", (0, (2, 0, 0)))
c.bend("chest", (0, (8, 0, 0)), (2, (10, -4, 0)), (4, (7, 3, 0)), (L, (8, 0, 0)))
c.bend("h_head", (0, (6, 0, 0)), (1.2, (12, 0, 5)), (2.2, (14, 0, 6)), (2.5, (2, -26, 0)), (3.6, (2, -26, 0)), (4.1, (6, 8, 0)), (5.2, (6, 4, 0)), (L, (6, 0, 0)))
c.sway("chest", rot=(1.2, 0, 0), cycles=2); c.sway("tail_1", rot=(0, 16, 0), cycles=2).sway("tail_3", rot=(8, 12, 0), cycles=2, phase=.25).sway("tail_4", rot=(14, 0, 0), cycles=3, phase=.3)
c.rot("ear_r", (0, (0, 0, 0)), (2.9, (0, 0, 0)), (3.0, (0, 30, 0)), (3.1, (0, 0, 0)), (3.2, (0, 24, 0)), (3.35, (0, 0, 0)), (L, (0, 0, 0)))
c.blink(("lid_r", "lid_l"), .5, 1.9, 2.3, 4.6, 4.85); sit(c)
rodkeys = [(0, HOLD_R, *UPR(32)), (2, (3.4, 17, -6.4), *UPR(30)), (4, (3.4, 17.7, -6.4), *UPR(33)), (L, HOLD_R, *UPR(32))]
c.reach(v.arms["r"], *low(rodkeys)); c.reach(v.arms["l"], *low([(0, *rest_left())]))
c.scale("mouth", (0, 0)); c.hide("fish", *FX); soft_parts(c); c.sway("small_tail", rot=(0, 24, 0), cycles=4); tackle(c, lambda t: bobbing(t, L)); c.done()

# ---------------------------------------------------------------- fishing: cast, wait, bite, fight, gone
L = 10.0
CAST, LANDS, BITE, HOOK, SNAP = .75, 1.35, 3.5, 3.9, 7.1
c = v.clip("fishing", L, True)
c.bend("body", (0, (2, 0, 0)), (.45, (-6, -8, 0)), (.8, (10, 4, 0)), (1.4, (2, 0, 0)), (BITE, (2, 0, 0)), (3.8, (8, 0, 0)), (4.2, (-9, 0, 0)), (4.8, (4, 6, 0)), (5.4, (-10, -4, 0)), (5.9, (5, -6, 0)), (6.5, (-12, 2, 0)), (SNAP, (-14, 0, 0)), (7.25, (-22, 0, 0)), (7.6, (-15, 0, 0)), (8.2, (0, 0, 0)), (9, (8, 0, 0)), (L, (2, 0, 0)))
c.bend("chest", (0, (8, 0, 0)), (.45, (-10, -16, -4)), (.8, (16, 8, 0)), (1.4, (8, 0, 0)), (BITE, (10, 0, 0)), (3.8, (16, 0, 0)), (4.2, (-8, 4, 0)), (4.8, (14, 8, 4)), (5.4, (-8, -8, -5)), (5.9, (13, -8, -4)), (6.5, (-9, 6, 4)), (SNAP, (-10, 0, 0)), (7.3, (-16, 0, 0)), (7.7, (-8, 0, 0)), (8.3, (8, 0, 0)), (9, (18, 0, 0)), (L, (8, 0, 0)))
c.bend("h_head", (0, (6, 0, 0)), (.45, (-6, -10, 0)), (.85, (-2, 0, 0)), (1.3, (-8, 0, 0)), (1.6, (6, 0, 0)), (2.3, (4, 14, 4)), (3.2, (10, 6, 6)), (BITE, (10, 4, 6)), (3.62, (2, 0, 0)), (4.2, (4, 0, 0)), (4.8, (-4, -10, 0)), (5.4, (6, 10, 0)), (5.9, (-4, 8, 0)), (6.5, (8, -6, 0)), (SNAP, (10, 0, 0)), (7.3, (-14, 0, 0)), (7.7, (6, 0, 0)), (8.05, (12, 0, 0)), (8.6, (10, 0, 0)), (9, (22, 0, 0)), (9.4, (18, 0, 0)), (L, (6, 0, 0)))
c.sway("tail_1", rot=(0, 14, 0), cycles=4)
c.rot("tail_2", (0, (0, 0, 0)), (BITE, (0, 0, 0)), (3.65, (-40, 0, 0)), (SNAP, (-30, 0, 0)), (7.6, (0, 0, 0)), (L, (0, 0, 0)))
c.rot("tail_3", (0, (0, 0, 0)), (BITE, (0, 0, 0)), (3.7, (-30, 0, 0)), (SNAP, (-20, 0, 0)), (7.7, (20, 0, 0)), (8.6, (25, 0, 0)), (L, (0, 0, 0)))
for d, s in SIDES: c.rot(f"ear_{s}", (0, (0, 0, 0)), (BITE, (0, 0, 0)), (3.62, (0, 0, -d * -14)), (4.2, (0, 0, -d * 34)), (6.9, (0, 0, -d * 34)), (7.4, (0, 0, 0)), (8.2, (0, 0, -d * 40)), (9.3, (0, 0, -d * 40)), (L, (0, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (BITE, (0, 0, 0)), (3.62, (0, 1, 0)), (4.2, (0, -.7, 0)), (6.9, (0, -.8, 0)), (7.3, (0, 1, 0)), (8.4, (0, .4, 0)), (L, (0, 0, 0)))
c.rot("brow_r", (0, (0, 0, 0)), (4.2, (0, 0, 16)), (6.9, (0, 0, 16)), (7.4, (0, 0, 0)), (8.3, (0, 0, -18)), (9.3, (0, 0, -18)), (L, (0, 0, 0)))
c.rot("brow_l", (0, (0, 0, 0)), (4.2, (0, 0, -16)), (6.9, (0, 0, -16)), (7.4, (0, 0, 0)), (8.3, (0, 0, 18)), (9.3, (0, 0, 18)), (L, (0, 0, 0)))
c.scale("mouth", (0, 0), (BITE, 0), (3.65, (.9, .8, 1)), (4.1, (1.4, .5, 1)), (6.9, (1.6, .6, 1)), (7.2, (1.3, 1.3, 1)), (7.8, (1.2, 1.1, 1)), (8.2, 0), (L, 0))
c.blink(("lid_r", "lid_l"), 1.8, 2.7, 7.75, 8.6, 8.85, 9.3)
sit(c, r=[(0, (.4, 0, -5.4)), (3.9, (.4, 0, -5.4)), (4.1, (.6, 0, -7.6)), (SNAP, (.6, 0, -7.6)), (7.3, (.8, 5, -9)), (7.8, (.4, 1.5, -8)), (8.1, (.4, 0, -5.4)), (L, (.4, 0, -5.4))],
    l=[(0, (-.4, 0, -5.4)), (4.0, (-.4, 0, -5.4)), (4.2, (-.6, 0, -7.6)), (SNAP, (-.6, 0, -7.6)), (7.25, (-.8, 6, -9)), (7.7, (-.4, 1.5, -8)), (8.0, (-.4, 0, -5.4)), (L, (-.4, 0, -5.4))])
rodkeys = [(0, HOLD_R, *UPR(34)), (.2, (4.2, 19, -5), *UPR(60)), (.48, (6.2, 25.4, -1), *UPR(118)), (.6, (6, 25.8, -1.4), *UPR(112)), (CAST, (3.6, 20.4, -8), *UPR(24)), (.95, (3.2, 17, -8.2), *UPR(16)), (1.5, HOLD_R, *UPR(32)), (BITE, HOLD_R, *UPR(30)),
           (3.62, (3.2, 16, -7.4), *UPR(12)), (3.8, (3.2, 16.4, -7), *UPR(16)), (4.2, (3.2, 19.6, -4.4), *UPR(62)), (4.8, (3, 17.4, -7.6), *UPR(36, .16)), (5.4, (3.2, 20, -4.6), *UPR(64, -.16)), (5.9, (3, 17.6, -7.4), *UPR(38, -.18)), (6.5, (3.4, 20.6, -4.2), *UPR(68)), (SNAP, (3.4, 21, -4), *UPR(72)),
           (7.24, (4.4, 26, -1.6), *UPR(112)), (7.6, (4.4, 23.4, -3.4), *UPR(80)), (8.2, (3.8, 17, -6.4), *UPR(40)), (9, (3.6, 15.6, -6.8), *UPR(24)), (L, HOLD_R, *UPR(34))]
c.reach(v.arms["r"], *low(rodkeys))
def on_rod(t): return c.point("rod", (HX, HY, HZ + 4), t)
left = [(0, *rest_left()), (3.7, *rest_left())] + [(t, tuple(on_rod(t) + (0, LOW, 0)), (1, .2, -.4), (.5, -.35, -.6)) for t in (4.0, 4.2, 4.5, 4.8, 5.1, 5.4, 5.65, 5.9, 6.2, 6.5, 6.8, 7.0)] + [(7.3, (-10, 28, -4), (.3, .8, 0), (-.6, .8, -.2)), (7.6, (-10, 24, -6), (.3, .8, 0), (-.6, .6, -.4)), (8.2, *rest_left()), (L, *rest_left())]
c.reach(v.arms["l"], *low(left))
soft_parts(c)
# the rod bends under load
BEND = [(0, 0), (.48, 8), (CAST, -26), (1.0, 14), (1.2, -5), (1.5, 0), (BITE, 0), (3.62, 14), (3.8, 6), (4.2, 26), (4.8, 18), (5.4, 30), (5.9, 20), (6.5, 32), (SNAP, 34), (7.2, -30), (7.35, 20), (7.5, -12), (7.7, 6), (7.9, 0), (L, 0)]
for b, k in (("rod_2", .8), ("rod_3", 1.1)): c.rot(b, *[(t, (-k * a, 0, 0)) for t, a in BEND])
def bob(t):
    if t < .2: return bobbing(t, L)
    if t < CAST:                                           # hangs from the raised tip
        x = min(1, (t - .2) / .28)
        return bobbing(t, L) * (1 - x) + (c.point("rod_3", TIP, t) + (0, -9, 2)) * x
    if t < LANDS:
        a = c.point("rod_3", TIP, CAST) + (0, -9, 2)
        return arc(a, FLOAT, 7, (t - CAST) / (LANDS - CAST))
    if t < 3.2: return bobbing(t, L) - (0, 1.2 * math.exp(-5 * (t - LANDS)) * math.cos(14 * (t - LANDS)), 0)
    if t < BITE: return FLOAT - (0, .9 * abs(math.sin((t - 3.2) * 10.5)), 0)
    if t < HOOK: return FLOAT - (0, 4 * min(1, (t - BITE) / .12), 0)
    if t < SNAP: return FLOAT + (3.4 * math.sin((t - HOOK) * 4.4) * min(1, (t - HOOK) * 2), -3.2, 0)
    if t < 8.6:
        a = FLOAT + (0, 8, 0)
        x = (t - SNAP) / 1.0
        return arc(a, FLOAT, 20, x) if x < 1 else FLOAT - (0, 1.3 * math.exp(-5 * (t - 8.1)) * math.cos(14 * (t - 8.1)), 0) if t < 8.6 else FLOAT
    return bobbing(t, L)
tackle(c, bob)
# the fish: bulges up twice during the fight, then leaps out, mocks the cat and dives
PEEK = [(4.2, 0, .74), (4.5, 1.6, .5), (4.8, 2.6, .66), (5.1, 0, .4), (5.4, -2.4, .78), (5.9, -2.6, .55), (6.2, 0, .42), (6.5, 1, .8), (6.9, 0, .4), (SNAP, 0, .4)]
c.pos("fish", (0, (0, 0, 0)), *[(t, (x, .6, 0)) for t, x, _ in PEEK], (7.3, (0, 12, 0)), (7.6, (0, 23, 0)), (7.85, (0, 25, 0)), (8.1, (0, 18, 0)), (8.4, (0, 3.4, 0)), (8.5, (0, 0, 0)), (L, (0, 0, 0)))
c.rot("fish", (0, (0, 0, 0)), (HOOK, (0, 0, 0)), (4.2, (0, 20, 14)), (4.8, (0, -10, -22)), (5.4, (0, 24, 24)), (5.9, (0, -14, 14)), (6.5, (0, 0, -16)), (SNAP, (0, 0, 0)), (7.35, (0, -40, 0)), (7.75, (0, -45, 90)), (8.1, (0, -45, 172)), (8.4, (0, -45, 180)), (8.6, (0, -45, 180)), (8.65, (0, 0, 0), "hold"), (L, (0, 0, 0)))
c.scale("fish", (0, 0), (HOOK, 0, "hold"), *[(t, (.9, y, .9)) for t, _, y in PEEK], (7.3, (.85, 1.15, .85)), (7.8, 1), (8.1, (.9, 1.08, .9)), (8.4, (.7, .25, .7)), (8.45, 0), (L, 0))
c.scale("fish_tail", (0, 0), (SNAP, 0, "hold"), (7.3, 1), (8.3, 1), (8.4, .3), (L, 0))
c.rot("fish_tail", *[(t, (0, 0, a)) for t, a in ((0, 0), (HOOK, 0), (4.1, 26), (4.4, -26), (4.7, 26), (5, -26), (5.3, 26), (5.6, -26), (5.9, 26), (6.2, -26), (6.5, 26), (6.8, -26), (7.2, 34), (7.4, -34), (7.6, 34), (7.8, -34), (8.0, 30), (8.2, 0), (L, 0))])
for d, s in SIDES: c.rot(f"fin_{s}", (0, (0, 0, 0)), (7.2, (0, 0, 0)), (7.4, (0, 0, 40 * d)), (7.55, (0, 0, -20 * d)), (7.7, (0, 0, 40 * d)), (7.85, (0, 0, -20 * d)), (8.1, (0, 0, 0)), (L, (0, 0, 0)))
ripple(c, LANDS, 2.2, 3.2, 8.1, 9.1); splash(c, SNAP + .05, .4, 1.1); 
c.scale("fx_sweat", (0, 0), (5.2, 0, "hold"), (5.3, 1), (5.9, 1), (6, 0), (L, 0)); c.pos("fx_sweat", (0, (0, 0, 0)), (5.3, (0, 0, 0), "hold"), (6, (1.4, -3, 0), "in"), (6.05, (0, 0, 0), "hold"), (L, (0, 0, 0)))
c.rot("tub", (0, (0, 0, 0)), (HOOK, (0, 0, 0)), (4.2, (0, 0, 3)), (4.5, (0, 0, -3)), (4.8, (0, 0, 4)), (5.1, (0, 0, -3)), (5.4, (0, 0, -4)), (5.7, (0, 0, 3)), (5.9, (0, 0, -3)), (6.2, (0, 0, 3)), (6.5, (0, 0, -4)), (6.9, (0, 0, 2)), (7.2, (0, 0, 0)), (L, (0, 0, 0)))
c.sway("small_tail", rot=(0, 24, 0), cycles=7); c.done()

# ---------------------------------------------------------------- lift_hat: lifts the hat
L = 2.8
c = v.clip("lift_hat", L)
c.bend("body", (0, (2, 0, 0)), (.9, (6, 0, 0)), (1.6, (6, 0, 0)), (L, (2, 0, 0)))
c.bend("chest", (0, (8, 0, 0)), (.4, (0, 4, 0)), (.95, (18, 4, 0)), (1.6, (16, 4, 0)), (L, (8, 0, 0)))
c.bend("h_head", (0, (6, 0, 0)), (.4, (-6, 0, 0)), (.95, (6, 0, -6)), (1.6, (4, 0, -6)), (2.2, (0, 0, 0)), (L, (6, 0, 0)))
c.sway("tail_1", rot=(0, 20, 0), cycles=2).sway("tail_3", rot=(10, 0, 0), cycles=2, phase=.3); c.blink(("lid_r", "lid_l"), 1.1, 1.25, 2.4, shut=.2); sit(c)
c.scale("mouth", (0, 0), (.6, 0), (.8, (1.3, .7, 1)), (1.8, (1.3, .7, 1)), (2, 0))
c.reach(v.arms["r"], *low([(0, HOLD_R, *UPR(32))]))
BRIM = lambda t: c.point("hat", (-8.6, 33.8, -3.4), t)
c.pos("hat", (0, (0, 0, 0)), (.5, (0, 0, 0)), (.9, (-1.2, 1.6, -.6)), (1.6, (-1.2, 1.6, -.6)), (2.0, (0, 0, 0)), (L, (0, 0, 0)))
c.rot("hat", (0, (0, 0, 0)), (.5, (0, 0, 0)), (.9, (0, 0, 16)), (1.6, (0, 0, 16)), (2.0, (0, 0, 0)), (L, (0, 0, 0)))
c.reach(v.arms["l"], *low([(0, *rest_left())]), *[(t, tuple(BRIM(t)), (.8, .5, .2), (.35, .9, .1)) for t in (.5, .6, .75, .9, 1.2, 1.6, 1.75, 1.9, 2.0)], *low([(L, *rest_left())]))
soft_parts(c); c.hide("fish", *FX); tackle(c, lambda t: bobbing(t, L)); c.done()

# ---------------------------------------------------------------- fish_slap: the fish slaps the cat and leaves
L = 5.0
UPF, SLAP1, SLAP2, DIVE = 1.0, 1.75, 2.15, 2.9
c = v.clip("fish_slap", L)
c.bend("body", (0, (2, 0, 0)), (.6, (12, 0, 0)), (1.1, (10, 0, 0)), (1.3, (-4, 0, 0)), (SLAP1, (-4, 0, 0)), (1.85, (-4, 0, 10)), (SLAP2, (-4, 0, 0)), (2.25, (-4, 0, -10)), (2.7, (0, 0, 0)), (L, (2, 0, 0)))
c.bend("chest", (0, (8, 0, 0)), (.6, (18, 0, 0)), (1.1, (16, 0, 0)), (1.3, (-4, 0, 0)), (2.7, (4, 0, 0)), (3.6, (6, 0, 0)), (L, (8, 0, 0)))
c.bend("h_head", (0, (6, 0, 0)), (.6, (16, 0, 0)), (1.0, (14, 0, 0)), (1.3, (-8, 0, 0)), (SLAP1, (-4, 0, 0)), (1.84, (0, 50, 14)), (2.05, (0, 30, 6)), (SLAP2, (0, 20, 0)), (2.24, (0, -52, -14)), (2.6, (0, -20, -6)), (3.0, (4, 0, 0)), (4.2, (8, 0, 0)), (L, (6, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (.9, (0, 0, 0)), (1.2, (0, 1, 0)), (2.6, (0, .6, 0)), (3.2, (0, -.6, 0)), (4.6, (0, -.6, 0)), (L, (0, 0, 0)))
c.rot("tail_2", (0, (0, 0, 0)), (1.1, (0, 0, 0)), (1.3, (-45, 0, 0)), (2.6, (-35, 0, 0)), (3.4, (0, 0, 0)))
c.scale("mouth", (0, 0), (1.0, 0), (1.2, (1.2, 1.2, 1)), (2.5, (1, .9, 1)), (3.0, 0)); c.blink(("lid_r", "lid_l"), .5, 1.84, 2.24, 3.4, 3.9, shut=.16); sit(c)
c.reach(v.arms["r"], *low([(0, HOLD_R, *UPR(32)), (1.0, (3.4, 16.6, -6.8), *UPR(24)), (1.3, (4, 19, -4.6), *UPR(66)), (2.7, (4, 18.4, -5), *UPR(60)), (3.6, HOLD_R, *UPR(30)), (L, HOLD_R, *UPR(32))]))
c.reach(v.arms["l"], *low([(0, *rest_left()), (1.05, *rest_left()), (1.35, (-8.5, 24, -5), (.4, .8, 0), (-.5, .8, -.3)), (2.6, (-8, 22, -6), (.4, .8, 0), (-.5, .7, -.4)), (3.3, *rest_left()), (L, *rest_left())]))
soft_parts(c)
c.pos("fish", (0, (0, 0, 0)), (.7, (0, .6, 0)), (UPF, (0, 4, 0)), (1.3, (0, 11, 4)), (1.55, (0, 12, 5)), (SLAP1, (0, 13, 8.6)), (1.95, (0, 13, 6)), (SLAP2, (0, 13, 8.6)), (2.4, (0, 13, 4)), (DIVE - .1, (0, 14, 0)), (DIVE + .2, (0, 1, 0)), (L, (0, 0, 0)))
c.rot("fish", (0, (0, 0, 0)), (UPF, (0, 0, 0)), (1.5, (0, 60, 0)), (SLAP1 - .06, (0, 60, -28)), (SLAP1 + .06, (0, 130, 10)), (1.98, (0, 160, 0)), (SLAP2 - .05, (0, 140, 0)), (SLAP2 + .08, (0, 50, 0)), (2.5, (0, 90, 0)), (L, (0, 90, 0)))
c.rot("fish_tail", (0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.2, (0, 0, 30)), (1.4, (0, 0, -30)), (1.6, (50, 0, 0)), (SLAP1, (-50, 0, 0)), (2.0, (50, 0, 0)), (SLAP2, (-50, 0, 0)), (2.4, (0, 0, 20)), (2.6, (0, 0, -20)), (2.8, (0, 0, 0)), (L, (0, 0, 0)))
for d, s in SIDES: c.rot(f"fin_{s}", (0, (0, 0, 0)), (1.0, (0, 0, 40 * d)), (1.2, (0, 0, -20 * d)), (1.4, (0, 0, 40 * d)), (1.6, (0, 0, -20 * d)), (1.8, (0, 0, 40 * d)), (2.2, (0, 0, -20 * d)), (2.6, (0, 0, 40 * d)), (L, (0, 0, 0)))
c.scale("fish", (0, 0), (.65, 0, "hold"), (.8, (.9, .5, .9)), (1.0, (.85, 1.15, .85)), (1.4, 1), (DIVE, 1), (DIVE + .2, (.9, .5, .9)), (DIVE + .3, 0), (L, 0))
c.scale("fish_tail", (0, 0), (.85, 0), (1.05, 1), (DIVE, 1), (DIVE + .2, 0), (L, 0))
splash(c, .85, 0, 1); ripple(c, .85, DIVE + .15, 4.1); c.hide("fx_sweat")
tackle(c, lambda t: bobbing(t, L) - (0, 0, 0) if t < .8 or t > 3.3 else FLOAT + (5, -.2, 2)); c.done()
# ---------------------------------------------------------------- the tree in the file
v.save("""
hitbox [18 44 30]
hips = body
  chest
    hi_head = h_head
      hat
      ear_right = ear_r
      ear_left = ear_l
      whiskers_right = whisk_r
      whiskers_left = whisk_l
      eyelids = lid_r + lid_l
      eyebrow_right = brow_r
      eyebrow_left = brow_l
      mouth
      sweat = fx_sweat
    arm_right = arm_r
      arm_right2 = fore_r
        paw_right = hand_r
          rod
            rod2 = rod_2
              rod3 = rod_3
    arm_left = arm_l
      arm_left2 = fore_l
        paw_left = hand_l
    tag_name @ 0 49 0
  tail = tail_1
    tail2 = tail_2
      tail3 = tail_3
        tail4 = tail_4
  leg_right = leg_r
    leg_right2 = shin_r
      foot_right = foot_r
  leg_left = leg_l
    leg_left2 = shin_l
      foot_left = foot_l
fishing_line = line
float = bobber
fish
  fin_right = fin_r
  fin_left = fin_l
  fish_tail
tub
water
splash
  drop = fx_drop_1
  drop2 = fx_drop_2
  drop3 = fx_drop_3
  drop4 = fx_drop_4
  drop5 = fx_drop_5
  drop6 = fx_drop_6
  ripple = fx_ring
crate = crate + bucket
bucket_fish = small_tail
""", restless=("tail", "tail2", "tail3", "tail4", "whiskers_right", "whiskers_left", "ear_right", "ear_left", "hat", "rod2", "rod3", "fishing_line", "float", "bucket_fish"))

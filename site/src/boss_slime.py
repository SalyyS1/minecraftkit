"""King Glup, the Slime King: a mini boss. A clear jelly body with the last hero's sword and lunch inside, a moustache, and a crown he throws.

Run: python3 -B boss_slime.py  ->  ../models/boss_slime.bbmodel and ../../showcase/bosses/data/boss_slime.json
"""
import math
import os
from pathlib import Path

import numpy as np

from bossa_craft import CLEAR, HERE, arrange, finish, h, hit, pick, ramp, skill, write_json
from model_kit import SIDES, VERT, Clip, Kit, arc, art, by_face, cloth, disc, flat, metal, soft, stripes, tone

JELLY = ramp("0f5a4b", "1c8059", "35a862", "62cc6b", "98e67e", "cff7a4")
DEEP = ramp("0b3a3a", "14524a", "1f6d55", "2f8a61")
GOLD = ramp("7a4316", "b87420", "e2a531", "f8cf57", "fff0a6")
VELVET = tone("a3263f"); ERMINE = ramp("a99f9a", "d8cfc6", "f3ecdf", "fffaf2")
RUBY = ramp("7d1636", "c8264a", "f4617a", "ffc0c4"); SAPH = ramp("1b3a80", "2c6fc4", "62b4ee", "c8efff")
BONE = tone("d9cba6"); STEEL = ramp("39415f", "5c6a8c", "8b9cb9", "bccbdc", "eef6fa"); GRIP = tone("6b4226")
INK = (18, 40, 42, 255)
ONE = {"n": (0, 0, -1), "s": (0, 0, 1), "e": (1, 0, 0), "w": (-1, 0, 0)}
ALPHA = 176
M = Kit("boss_slime", density=1)


def gel(seed, i=2.2, shine=False):
    """Jelly: light from above, dark foot, bubbles as small rings, thicker (less clear) at the rims."""
    def paint(f, p, u, v, w, hh):
        rim = v == 0 or f in VERT and v == hh - 1
        x = i + (1.7 - 2.4 * v / hh if f in VERT else 1.1) + (.9 if v == 0 and f in VERT else 0)
        a = 225 if rim else ALPHA
        for k in range(max(1, w * hh // 170)):                         # bubbles
            cx, cy, r = h(seed, f, k, 1) * w, h(seed, f, k, 2) * hh, 1 + 1.6 * h(seed, f, k, 3)
            d = math.hypot(u + .5 - cx, v + .5 - cy)
            if d < r: x += 1.2 if d > r - 1.1 else .4; a = min(235, a + 30)
        if shine and f == "north":                                     # two window lights, top left as seen by the player
            if 3 <= u < 9 and 2 <= v < 4 or 3 <= u < 5 and 4 <= v < 8 or 11 <= u < 13 and 2 <= v < 4: return (240, 255, 224, 245)
        c = pick(JELLY, x)
        return (*c[:3], a)
    return paint


def octagon(x, z, half, b):
    return abs(x) <= half and abs(z) <= half and abs(x) + abs(z) <= 2 * half - b


CUT = .44                                                              # share of the corners that is cut off

def taper(bone, name, y0, h0, y1, h1, paint, cap=False, only=None, lining=()):
    """One storey of an eight-sided body, half width h0 at y0 and h1 at y1. Only outer faces: with a clear texture every
    hidden inner face would show. The four corner faces sit in the helper bone <bone>_45.
    only: names of the walls to build, c = corner. lining: more faces to paint, for a wall that is seen from both sides."""
    side = f"{bone}_45"
    if side not in M.bones: M.bone(side, (0, M.bones[bone]["origin"][1], 0), bone, rot=(0, 45, 0))
    for b, reach, wide in ((bone, lambda q: q, lambda q: q * (1 - CUT)), (side, lambda q: q * (2 - CUT) / math.sqrt(2), lambda q: q * CUT / math.sqrt(2))):
        a0, a1, w0, w1 = reach(h0), reach(h1), wide(h0), wide(h1)
        lean = math.degrees(math.atan((a0 - a1) / (y1 - y0))); tall = (y1 - y0) / math.cos(math.radians(lean)); w = max(w0, w1)
        for f in VERT:
            if only and f + "c" * (b == side) not in only: continue
            d = 1 if f in ("south", "east") else -1
            back = {"north": "south", "south": "north", "east": "west", "west": "east"}[f]
            skip = tuple(n for n in ("north", "south", "east", "west", "up", "down") if n != f and not (lining and n == back))
            along = 0 if f in ("north", "south") else 2
            def cut(ff, p, u, v, ww, hh, along=along):
                return CLEAR if abs(p[along]) > w0 + (w1 - w0) * (p[1] - y0) / tall + .35 else paint(ff, p, u, v, ww, hh)
            lo, hi, o = [0, y0, 0], [0, y0 + tall, 0], [0, y0, 0]
            lo[along], hi[along] = -w, w
            n = 2 - along
            lo[n], hi[n] = sorted((d * a0, d * (a0 - 1))); o[n] = d * a0
            M.cube(b, f"{name}_{f}{'c' if b == side else ''}", lo, hi, cut, rot=("x", -lean * d) if n == 2 else ("z", lean * d), origin=o, skip=skip)
    if cap:
        flat_top = lambda f, p, u, v, w, hh: paint(f, p, u, v, w, hh) if abs(p[0]) + abs(p[2]) <= (2 - CUT) * h1 else CLEAR
        M.cube(bone, f"{name}_cap", (-h1, y1 - 1, -h1), (h1, y1, h1), flat_top, skip=("down", *VERT))


# ================================================================ bones and body
M.bone("root", (0, 0, 0)); M.bone("mover", (0, 0, 0), "root"); M.bone("body", (0, 0, 0), "mover")
taper("body", "foot", 0, 26, 4, 23.5, gel("foot", 1.2))
taper("body", "low", 4, 23.5, 20, 22.5, gel("low", 1.9))
M.bone("h_head", (0, 20, 0), "body")
taper("h_head", "dome", 20, 22.5, 29, 21, gel("dome", 2.5))
taper("h_head", "shoulder", 29, 21, 35, 15.5, gel("sh", 3.4, True))
taper("h_head", "top", 35, 15.5, 37.5, 10, gel("top", 3.8), cap=True)

# a short royal cape over his back, five of the eight walls; it swings on its own bone
CLOAK = ramp("3f0d2b", "6d1638", "a3263f", "c8434c", "e4736a")
def cape(outer, hem=0):
    """Velvet with folds, ermine at the lower edge, dark on the inner side."""
    def paint(f, p, u, v, w, hh):
        x = p[0 if f in ("north", "south") else 2] * .55         # by place, so the folds run on over the seam
        if hem and v >= hh - hem: return INK if (u % 6 == 2 and hh - v in (2, 3)) else pick(ERMINE, 2.8 - .9 * (v == hh - 1) + .5 * (v == hh - hem))
        if f != outer: return pick(CLOAK, .6 + .4 * (math.sin(x) > .5))
        n = math.sin(x) + .3 * math.sin(x * 2.3 + 1)
        return pick(CLOAK, 2.1 + (1 if n > .75 else -1 if n < -.6 else 0) + .7 * p[1] / 30 - .4)
    return paint
M.bone("cape", (0, 32, 0), "body")
for wall, side in (("south", "south"), ("westc", "west"), ("southc", "south")):      # back, back left, back right: the sword needs the side
    taper("cape", f"cape_low_{wall}", 2.5, 28.2, 19, 24.6, cape(side, 5), only=(wall,), lining=True)
    taper("cape", f"cape_top_{wall}", 19, 24.6, 30.5, 22.4, cape(side), only=(wall,), lining=True)
    taper("cape", f"cape_neck_{wall}", 30.5, 22.4, 36, 16.6, lambda f, p, u, v, w, hh: INK if (u % 6 == 3 and v % 4 == 2) else pick(ERMINE, 2.9 - .35 * v + .4 * (v == 0)), only=(wall,), lining=True)

# what he swallowed
M.bone("lunch", (0, 11, 2), "body")
skull = art(["bbbbbbb", "bbbbbbb", "bKKbKKb", "bKKbKKb", "bbbKbbb", ".bbbbb.", ".bKbKb."], {"b": BONE[3], "K": BONE[0]}, base=soft(BONE, 2.6))
M.cube("lunch", "skull", (-13, 5, -13), (-6, 12, -6), skull, rot=("y", 22.5))
M.cube("lunch", "bone", (4, 4, -12), (15, 6, -10), soft(BONE, 3), rot=("z", 22.5))
for x in (4, 14): M.cube("lunch", f"knob_{x}", (x - 1, 3, -12.5), (x + 2, 7, -9.5), soft(BONE, 3), rot=("z", 22.5), origin=(9.5, 5, -11))
M.bone("sword", (9, 26, 4), "h_head")                                  # the last hero's blade, still stuck in him
T = dict(rot=("z", -45), origin=(9, 26, 4))
M.cube("sword", "blade", (6.8, 8, 3.2), (11.2, 34, 4.8), lambda f, p, u, v, w, hh: pick(STEEL, 4 if u == 0 else 1 if u == w - 1 else 2.6 if u != 2 else 1.8), **T)
M.cube("sword", "guard", (3, 34, 2.4), (15, 37, 5.6), metal(GOLD), **T)
M.cube("sword", "handle", (7.6, 37, 2.6), (10.4, 45, 5.4), stripes(flat(GRIP, 3), flat(GRIP, 1), 2), **T)
M.cube("sword", "pommel", (6.8, 45, 1.8), (11.2, 49, 6.2), metal(GOLD), **T)

# ---------------------------------------------------------------- face
Z = -22.5
M.bone("eyes", (0, 26, Z), "h_head"); M.bone("eyes_shut", (0, 25, Z), "h_head"); M.bone("brows", (0, 29, Z), "h_head")
EYE = [".KKKK.", "KKKLLK", "KKKLLK", "KKKKKK", "KGKKKK", "KGGKKK", ".KKKK."]
key = {"K": INK, "L": (255, 255, 255, 255), "G": JELLY[3]}
for sx, n in SIDES:
    x = sx * 8
    M.plane("eyes", f"eye_{n}", (x - 3, 22, Z), (x + 3, 29, Z), art(EYE, key))
    M.plane("eyes_shut", f"lid_{n}", (x - 3, 23, Z), (x + 3, 26, Z), art(["K....K", "KK..KK", ".KKKK."], key))
    M.cube("brows", f"brow_{n}", (min(sx * 3.5, sx * 12.5), 29.5, -24.5), (max(sx * 3.5, sx * 12.5), 32.5, -20), lambda f, p, u, v, w, hh: pick(DEEP, 2.4 if v == 0 else 1), rot=("z", sx * 22.5))
    M.bone(f"stache_{n}", (sx * 1, 21, -23), "h_head")
    hair = lambda f, p, u, v, w, hh: pick(DEEP, 3 if v == 0 else .6 if v == hh - 1 else 1.5 + (u % 3 == 0) * .8)
    M.cube(f"stache_{n}", f"st_{n}0", (min(0, sx * 9), 18.5, -25.8), (max(0, sx * 9), 22.5, -22), hair, rot=("z", sx * -22.5), origin=(sx * 1, 21, -23))
    M.cube(f"stache_{n}", f"st_{n}1", (min(sx * 7, sx * 13), 15.8, -25.4), (max(sx * 7, sx * 13), 18.8, -22.4), hair)
    M.cube(f"stache_{n}", f"st_{n}2", (min(sx * 11.4, sx * 14), 17.5, -25.1), (max(sx * 11.4, sx * 14), 22, -22.7), hair)
M.bone("mouth", (0, 17, -23), "h_head")
M.plane("mouth", "maw", (-5, 10, -25), (5, 17, -25), art([".KKKKKKKK.", "KWWKKKKWWK", "KKKKKKKKKK", "KKKKKKKKKK", "KKRRRRRRKK", ".KRRRRRRK.", "..KKKKKK.."], {"K": INK, "W": BONE[4], "R": RUBY[1]}))


# ---------------------------------------------------------------- crown, built twice: on the head and as the thing he throws
def crown(bone, y):
    M.ring(bone, "fur", (0, 0), 10, 4, y, y + 4, lambda f, p, u, v, w, hh: INK if (u % 5 == 2 and v % 3 == 1) else pick(ERMINE, 2.6 - .5 * v / hh + (v == 0) * .6))
    M.ring(bone, "band", (0, 0), 9.6, 2.4, y + 4, y + 8, metal(GOLD, 2))
    M.bevel(bone, "cap", (-7.5, y + 3, -7.5), (7.5, y + 11, 7.5), 3, cloth(VELVET, "cap"))
    M.bone(f"{bone}_45", M.bones[bone]["origin"], bone, rot=(0, 45, 0))
    for b, big in ((bone, True), (f"{bone}_45", False)):               # eight points, a diamond half sunk in the band makes a triangle
        for f in VERT:
            d = 1 if f in ("south", "east") else -1
            ax = 2 if f in ("north", "south") else 0
            def at(side, up, out, w, hh, t):                           # box given by side, height and distance from the middle
                lo, hi = [0, y + up - hh, 0], [0, y + up + hh, 0]
                lo[2 - ax], hi[2 - ax] = side - w, side + w
                lo[ax], hi[ax] = d * out - t, d * out + t
                return lo, hi
            spin = "z" if ax == 2 else "x"
            q = 3 if big else 2.4
            M.cube(b, f"base_{f}{big}", *at(0, 8, 9.6, q, q, 1.15), metal(GOLD, 2.4), rot=(spin, 45))
            top = 14 if big else 11.5
            M.cube(b, f"tine_{f}{big}", *at(0, (8 + top) / 2, 9.6, 1.3, (top - 8) / 2, 1), metal(GOLD, 3))
            M.cube(b, f"gem_{f}{big}", *at(0, top + 1.2, 9.6, 1.7 if big else 1.3, 1.7 if big else 1.3, 1.7 if big else 1.3), metal(RUBY if big else GOLD, 1.7 if big else 3), rot=(spin, 45))
            M.cube(b, f"stone_{f}{big}", *at(0, 6, 11, 1.5, 1.4, .7), metal(SAPH if big else RUBY, 1.8))


M.bone("crown", (0, 37, 0), "h_head", rot=(0, 0, 7)); crown("crown", 36)
M.bone("fx_crown", (0, 0, 0), "root"); M.bone("fx_crown_spin", (0, 8, 0), "fx_crown"); crown("fx_crown_spin", 0)

# ---------------------------------------------------------------- effects
M.bone("fx_wave", (0, 0, 0), "root")                                    # a wall of jelly that runs outwards
M.ring("fx_wave", "wave", (0, 0), 30, 4, 0, 9, lambda f, p, u, v, w, hh: CLEAR if f in VERT and v < 5 * h("wv", u // 3) else (*pick(JELLY, 4 - 2.6 * v / hh)[:3], 235), sides=16)
M.bone("fx_shadow", (0, .3, 0), "root")
M.plane("fx_shadow", "shadow", (-20, .3, -20), (20, .3, 20), disc(lambda *a: (12, 34, 34, 255), (0, 0, 0), 20))
for k in range(3):
    M.bone(f"fx_ball_{k}", (0, 0, 0), "root")
    M.bevel(f"fx_ball_{k}", f"ball{k}", (-6, -5, -6), (6, 6, 6), 2.5, by_face(soft(JELLY, 3.2), up=flat(JELLY, 4)))
    for sx in (1, -1): M.plane(f"fx_ball_{k}", f"ball_eye{k}{sx}", (sx * 3 - 1, -1, -6.1), (sx * 3 + 1, 2, -6.1), lambda *a: INK)
    M.bone(f"fx_splat_{k}", (0, .4, 0), "root")
    def splat(f, p, u, v, w, hh, k=k):
        r, a = math.hypot(p[0], p[2]), math.atan2(p[2], p[0])
        e = 11.5 + 2 * math.sin(5 * a + k) + 1.6 * math.sin(3 * a + 2 * k)
        return CLEAR if r > e else (*pick(JELLY, 1.4 if r > e - 1.6 else 3.6 if r < 4 else 2.6)[:3], 255)
    M.plane(f"fx_splat_{k}", f"splat{k}", (-17, .4 + k * .06, -17), (17, .4 + k * .06, 17), splat)
# Between two clips the engine shows the rest pose for a moment, with every "hidden" part at full size. So the effects
# rest far below the ground and the mouth inside the body; every clip lifts them to where they belong.
DEEP_DOWN, TUCK = 64, 14
FX = ["fx_crown", "fx_wave", "fx_shadow", *(f"fx_{n}_{k}" for n in ("ball", "splat") for k in range(3))]

for b in FX: M.shift(b, (0, -DEEP_DOWN, 0))
M.shift("mouth", (0, 0, TUCK))


# ================================================================ clips
Q = lambda y, x=.6: (1 + (1 - y) * x, y, 1 + (1 - y) * x)              # squash that keeps the volume
def clip(name, length, loop=False, fx=(), shut=(), mouth=False):
    c = Clip(M, name, length, loop)
    for b in FX: c.pos(b, (0, (0, DEEP_DOWN, 0)))                        # see DEEP_DOWN
    c.pos("mouth", (0, (0, 0, -TUCK)))
    c.hide(*(b for b in FX if b not in fx))
    lid = np.array([[float(any(a - .001 <= t < b - .001 for a, b in shut))] * 3 for t in c.times])
    c.put("eyes_shut", "scale", lid); c.put("eyes", "scale", 1 - lid)
    if not mouth: c.hide("mouth")
    return c


def CAPE(c, *keys):
    """The cape may only lift away from the body: (time, degrees), the first pose closes the clip."""
    c.rot("cape", *((t, (a, 0, 0)) for t, a in keys), (c.length, (keys[0][1], 0, 0)))


c = clip("idle", 3.0, True, shut=((1.4, 1.5), (2.6, 2.7)))
c.scale("body", (0, Q(1)), (.75, Q(.93)), (1.5, Q(1.03)), (2.25, Q(.94)))
c.sway("lunch", rot=(0, 9, 5), pos=(0, 1.6, 0), phase=.2); CAPE(c, (0, -2), (.75, -5), (1.5, -1), (2.25, -5))
c.sway("crown", rot=(0, 0, 2.5), cycles=2, phase=.2); c.sway("brows", pos=(0, .5, 0))
for n, s in (("stache_r", 1), ("stache_l", -1)): c.sway(n, rot=(0, 0, 5 * s), cycles=2, phase=.1)
c.done()

c = clip("walk", 1.0, True)
CAPE(c, (0, -3), (.3, -1), (.62, -17), (.8, -20), (.9, -8))
c.pos("mover", (0, 0), (.2, 0), (.5, (0, 13, 0)), (.78, 0, "in"), (1, 0))
c.scale("body", (0, Q(.86)), (.14, Q(.78)), (.32, Q(1.16)), (.55, Q(1.03)), (.76, Q(1.1)), (.86, Q(.74), "out"), (1, Q(.86)))
c.rot("mover", (0, 0), (.3, (5, 0, 0)), (.7, (-5, 0, 0)), (.85, 0))
c.pos("crown", (0, 0), (.3, 0), (.55, (0, 2.5, 0)), (.86, 0, "in"), (1, 0))
c.dangle("lunch", tip=(0, 24, 2), stiff=50, damp=5)
for n, s in (("stache_r", 1), ("stache_l", -1)): c.rot(n, (0, (0, 0, -6 * s)), (.4, (0, 0, -12 * s)), (.8, (0, 0, 14 * s)), (1, (0, 0, -6 * s)))
c.done()

c = clip("spawn", 2.8, fx=("fx_splat_0", "fx_crown"), shut=((0, 1.75), (2.35, 2.45)))
c.scale("fx_splat_0", (0, 0), (.3, 1.2), (.9, 1.9), (1.3, 1.6), (1.7, 0), (2.8, 0))
c.scale("body", (0, 0), (.55, 0), (.6, (.9, .06, .9), "linear"), (.95, (1.15, .16, 1.15)), (1.15, (1.2, .1, 1.2)), (1.4, Q(1.32), "out"), (1.6, Q(.8)), (1.8, Q(1.08)), (2.0, Q(.86), "out"), (2.25, Q(1.05)), (2.5, Q(1)), (2.8, Q(1)))
c.scale("crown", (0, 0), (1.95, 0), (2.0, 1, "linear"), (2.8, 1))
c.scale("fx_crown", (0, 0), (1.35, 0), (1.4, 1, "linear"), (1.95, 1), (2.0, 0, "linear"), (2.8, 0))
c.pos("fx_crown", (0, (0, 150, 0)), (1.4, (0, 150, 0)), (1.95, (0, 34, 0), "in"), (2.8, (0, 34, 0)))
c.rot("fx_crown_spin", (0, 0), (1.4, (0, -200, 0)), (1.95, 0, "linear"), (2.8, 0))
c.rot("crown", (0, 0), (2.0, 0), (2.1, (0, 0, 12)), (2.3, (0, 0, -8)), (2.55, 0), (2.8, 0))
c.pos("brows", (0, 0), (1.75, 0), (1.85, (0, 2.5, 0)), (2.2, (0, 2.5, 0)), (2.4, 0), (2.8, 0))
c.done()

HIT = 1.55                                                             # royal belly flop
c = clip("belly_flop", 3.0, fx=("fx_wave", "fx_shadow", "fx_splat_0"), shut=((HIT, HIT + .5),))
c.scale("body", (0, Q(1)), (.35, Q(.72)), (.8, Q(.6)), (.9, Q(.58)), (1.0, Q(1.35), "out"), (1.25, Q(1)), (HIT - .1, Q(1.12)), (HIT + .05, Q(.42, .85), "out"), (HIT + .3, Q(.52, .8)), (HIT + .55, Q(1.18)), (HIT + .8, Q(.9)), (HIT + 1.05, Q(1)), (3, Q(1)))
CAPE(c, (0, -2), (.9, -2), (1.1, 0), (1.3, -14), (HIT, -26), (HIT + .1, -22), (HIT + .4, -3), (HIT + .7, -8), (HIT + 1, -2))
c.pos("mover", (0, 0), (.9, 0), (1.25, (0, 78, 0), "out"), (HIT, 0, "in"), (3, 0))
c.rot("mover", (0, 0), (.9, (6, 0, 0)), (1.2, (-10, 0, 0)), (HIT, 0), (3, 0))
c.pos("crown", (0, 0), (1.2, 0), (1.35, (0, 3, 0)), (HIT, (0, 10, 0)), (HIT + .15, (0, 14, 0)), (HIT + .4, 0, "in"), (3, 0))
c.rot("crown", (0, 0), (HIT, 0), (HIT + .2, (0, 30, 14)), (HIT + .4, (0, 0, -10)), (HIT + .7, 0), (3, 0))
c.rot("brows", (0, 0), (.4, (0, 0, 0)), (3, 0)); c.pos("brows", (0, 0), (.5, (0, -2.5, 0)), (HIT, (0, -2.5, 0)), (HIT + .6, 0), (3, 0))
c.scale("fx_shadow", (0, 0), (.9, 0), (1.0, .5), (1.25, .7), (HIT, 1.2, "in"), (HIT + .05, 0, "linear"), (3, 0))
c.scale("fx_wave", (0, 0), (HIT, 0), (HIT + .05, (.7, .8, .7), "linear"), (HIT + .3, (1.9, 1.3, 1.9), "out"), (HIT + .5, (2.35, .4, 2.35)), (HIT + .55, 0, "linear"), (3, 0))
c.scale("fx_splat_0", (0, 0), (HIT, 0), (HIT + .1, 2.9, "out"), (2.5, 2.9), (2.9, 0), (3, 0))
c.dangle("lunch", tip=(0, 24, 2), stiff=60, damp=6)
c.done()

SHOTS = (1.05, 1.4, 1.75); FLY = .55; FAN = (24, 0, -24); REACH = 92   # three princes, spat one after another
c = clip("spit", 3.4, fx=tuple(f"fx_{n}_{k}" for n in ("ball", "splat") for k in range(3)), mouth=True)
c.scale("body", (0, Q(1)), (.5, (1.16, 1.06, 1.16)), (.95, (1.24, 1.1, 1.24)), *[k for t in SHOTS for k in ((t + .08, (.94, .92, .94), "out"), (t + .28, (1.12, 1.06, 1.12)))], (2.5, Q(.8)), (2.8, Q(1.04)), (3.1, Q(1)), (3.4, Q(1)))
c.rot("mover", (0, 0), (.95, (9, 0, 0)), *[k for t in SHOTS for k in ((t + .08, (-9, 0, 0), "out"), (t + .28, (6, 0, 0)))], (2.5, (-3, 0, 0)), (3, 0), (3.4, 0))
c.rot("h_head", (0, 0), (.95, (0, FAN[0] * .45, 0)), (1.2, (0, FAN[0] * .45, 0)), (1.38, 0), (1.5, 0), (1.73, (0, FAN[2] * .45, 0)), (2.0, (0, FAN[2] * .45, 0)), (2.4, 0), (3.4, 0))
c.scale("mouth", (0, 0), (.3, 0), (.5, (.5, .4, 1)), (.95, (.6, .3, 1)), *[k for t in SHOTS for k in ((t + .05, (1.15, 1.3, 1), "linear"), (t + .28, (.6, .4, 1)))], (2.3, 0), (3.4, 0))
c.pos("brows", (0, 0), (.6, (0, 2, 0)), (1, (0, -1.5, 0)), (2, (0, -1.5, 0)), (2.5, 0), (3.4, 0))
for n, s in (("stache_r", 1), ("stache_l", -1)): c.rot(n, (0, 0), (.6, (0, 0, 22 * s)), (2.0, (0, 0, 22 * s)), (2.4, (0, 0, -8 * s)), (2.8, 0), (3.4, 0))
CAPE(c, (0, -2), (.95, -3), *[k for t in SHOTS for k in ((t + .1, -10), (t + .28, -3))], (2.6, -5), (3, -2))
for k, t0 in enumerate(SHOTS):
    a = math.radians(FAN[k]); d = np.array((-math.sin(a), 0, -math.cos(a)))
    goal = d * REACH
    p = [[*(arc((d * 25 + (0, 13, 0)), goal + (0, 5, 0), 22, min(1, max(0, (t - t0) / FLY))))] for t in c.times]
    c.put(f"fx_ball_{k}", "position", np.array(p))
    c.put(f"fx_ball_{k}", "rotation", np.array([[-360 * min(1, max(0, (t - t0) / FLY)), 0, 0] for t in c.times]) @ np.diag([1, 1, 1]))
    c.scale(f"fx_ball_{k}", (0, 0), (t0, 0), (t0 + .05, .7, "linear"), (t0 + .2, 1.1), (t0 + FLY - .05, 1), (t0 + FLY, (1.5, .4, 1.5), "linear"), (t0 + FLY + .1, 0), (3.4, 0))
    c.pos(f"fx_splat_{k}", (0, tuple(goal)))
    c.scale(f"fx_splat_{k}", (0, 0), (t0 + FLY, 0), (t0 + FLY + .1, 1.7, "out"), (3.0, 1.6), (3.3, 0), (3.4, 0))
c.dangle("lunch", tip=(0, 24, 2), stiff=60, damp=6)
c.done()

OUT, BACK, TURNS, R = 1.1, 2.9, 2, 58                                    # the crown goes round him twice; close to him it is safe
c = clip("crown_throw", 4.0, fx=("fx_crown",), shut=((3.3, 3.45),))
c.scale("body", (0, Q(1)), (.5, Q(.8)), (.85, Q(.74)), (1.05, Q(1.16), "out"), (1.4, Q(.96)), (2.8, Q(1)), (3.25, Q(1.08)), (3.35, Q(.72), "out"), (3.6, Q(1.06)), (3.8, Q(1)), (4, Q(1)))
c.rot("crown", (0, 0), (.4, (0, 40, 0)), (.95, (0, -300, 0), "in"), (3.3, 0, "linear"), (3.4, (0, 0, -16)), (3.65, (0, 0, 9)), (3.85, 0), (4, 0))
c.pos("crown", (0, 0), (.4, (0, -1, 0)), (.95, (0, 9, 0), "in"), (3.3, 0, "linear"), (4, 0))
c.scale("crown", (0, 1), (.95, 1), (1.0, 0, "linear"), (3.25, 0), (3.3, 1, "linear"), (4, 1))
CAPE(c, (0, -2), (.85, -4), (1.05, -13, ), (1.5, -3), (2.8, -4), (3.35, -12), (3.6, -2))
c.scale("fx_crown", (0, 0), (.95, 0), (1.0, 1, "linear"), (1.35, 1.7), (2.75, 1.7), (3.2, 1), (3.25, 1), (3.3, 0, "linear"), (4, 0))
def path(t):
    x = min(1, max(0, (t - OUT) / (BACK - OUT)))
    a = 2 * math.pi * TURNS * x - math.pi / 2
    r = R * min(1, max(0, (t - .95) / .4)) * min(1, max(0, (3.15 - t) / .35))
    r = R * (3 * (r / R) ** 2 - 2 * (r / R) ** 3)
    y = 46 + (6 - 46) * (r / R)
    return [r * math.cos(a), y + (8 * math.sin(max(0, min(1, (t - 3.0) / .3)) * math.pi)), r * math.sin(a)]
c.put("fx_crown", "position", np.array([path(t) for t in c.times]))
c.put("fx_crown_spin", "rotation", np.array([[0, -720 * max(0, t - .95) / 2.35 * 2, 0] for t in c.times]))
c.rot("h_head", (0, 0), (1.0, 0), (1.3, (0, 25, 0)), (1.75, (0, -25, 0)), (2.2, (0, 25, 0)), (2.65, (0, -25, 0)), (3.05, 0), (4, 0))
c.rot('mover', (0, 0), (.8, (-7, 0, 0)), (1.05, (8, 0, 0), 'out'), (1.5, 0), (2.9, 0), (3.15, (7, 0, 0)), (3.4, 0), (4, 0))
c.pos("brows", (0, 0), (.7, (0, -2, 0)), (1.1, (0, 2.5, 0)), (3.2, (0, 2.5, 0)), (3.6, 0), (4, 0))
c.dangle("lunch", tip=(0, 24, 2), stiff=60, damp=6)
c.done()

c = clip("hurt", .5, shut=((0, .3),))
c.scale("body", (0, Q(1)), (.1, (1.12, .82, 1.12), "out"), (.25, Q(1.1)), (.5, Q(1)))
CAPE(c, (0, -2), (.1, -14), (.3, -3))
c.rot("mover", (0, 0), (.1, (8, 0, 5), "out"), (.3, (-3, 0, -2)), (.5, 0))
c.pos("crown", (0, 0), (.15, (0, 4, 0), "out"), (.35, 0, "in"), (.5, 0)); c.rot("crown", (0, 0), (.15, (0, 0, 14)), (.5, 0))
c.done()

c = clip("laugh", 1.6, shut=((.1, 1.4),), mouth=True)
c.scale("mouth", (0, 0), (.1, 1), (1.4, 1), (1.5, 0), (1.6, 0))
c.scale("body", (0, Q(1)), *[k for i in range(4) for k in ((.15 + i * .32, Q(1.1)), (.31 + i * .32, Q(.86)))], (1.6, Q(1)))
c.rot("mover", (0, 0), (.3, (9, 0, 0)), (1.3, (9, 0, 0)), (1.6, 0))
CAPE(c, (0, -2), *[k for i in range(4) for k in ((.15 + i * .32, -3), (.31 + i * .32, -9))])
c.sway("crown", rot=(0, 0, 6), cycles=5)
c.done()

c = clip("death", 3.2, fx=("fx_crown", "fx_splat_0"), shut=((.9, 3.2),))   # melts; the crown stays and wobbles to rest
c.scale("body", (0, Q(1)), (.12, Q(.8), "out"), (.35, Q(1.14)), (.55, Q(.92)), (.9, Q(1.1)), (1.6, (1.15, .55, 1.15)), (2.1, (1.32, .14, 1.32)), (2.5, (1.2, .03, 1.2)), (2.55, 0, "linear"), (3.2, 0))
c.rot("mover", (0, 0), (.12, (8, 0, 6)), (.35, (-4, 0, -5)), (.6, (2, 0, 4)), (.9, 0), (3.2, 0))
c.scale("crown", (0, 1), (.9, 1), (.95, 0, "linear"), (3.2, 0))
c.scale("fx_crown", (0, 0), (.9, 0), (.95, 1, "linear"), (2.95, 1), (3.15, 0), (3.2, 0))
c.pos("fx_crown", (0, (0, 40, 0)), (.95, (0, 40, 0)), (1.25, (0, 62, -8), "out"), (1.9, (0, 1, -16), "in"), (2.1, (0, 7, -17), "out"), (2.25, (0, 1, -18), "in"), (3.2, (0, 1, -18)))
c.rot("fx_crown", (0, 0), (.95, 0), (1.9, (-12, 90, 10)), (2.1, (8, 110, -10)), (2.3, (-5, 125, 6)), (2.5, (3, 130, -3)), (2.7, (0, 130, 0)), (3.2, (0, 130, 0)))
CAPE(c, (0, -2), (.15, -14), (.4, -2), (1.2, -2), (2, -10))
c.scale("sword", (0, 1), (2.0, 1), (2.3, 0), (3.2, 0))
c.scale("fx_splat_0", (0, 0), (1.0, 0), (2.2, 2.4), (2.8, 2.4), (3.15, 0), (3.2, 0))
c.done()

# ================================================================ the fight, read by BossStage
GOO, SQUISH, SPIT, THROW = "minecraft:item_slime", "minecraft:entity.slime.squish", "minecraft:entity.slime.attack", "minecraft:item.trident.throw"
DATA = {
    "id": "boss_slime", "name": {"en": "King Glup", "vi": "Vua Nhầy"}, "title": {"en": "The Slime King", "vi": "Slime Vua Đội Vương Miện"},
    "scale": 1.0, "hitbox": [2.7, 2.8], "health": 300, "speed": 0.17, "walk_speed": 1.3, "bar": "#4FBF62", "phase2_at": 0,
    "skills": [
        skill("belly_flop", "Royal Belly Flop", "Hoàng Thượng Giáng Thế", "flop", 7, (0, 5), 1, [hit(1.7, "circle", 9, "none", GOO, SQUISH, radius=4.5, push=0.9, lift=0.45)]),
        skill("spit", "Three Little Princes", "Phun Ba Hoàng Tử", "spit", 8, (3, 9), 1, [hit(t, "cone", 4, "slow", GOO, SPIT, radius=7, angle=75, push=0.3, lift=0.1) for t in (1.75, 2.1, 2.45)]),
        skill("crown_throw", "Crown Boomerang", "Vương Miện Phi Tiêu", "crown", 11, (2, 7), 1, [hit(t, "ring", 5, "none", "minecraft:crit", THROW, radius=5, width=2.6, push=0.6, lift=0.2) for t in (1.55, 2.15, 2.75)]),
    ]}

# The tree in the file. A slime has no limbs: everything floats in the jelly and is squashed with it. *_corners is the same
# shape turned by 45 degrees, which makes eight sides out of four.
TREE = """
hitbox [43 45 30]
slime = mover
  jelly = body
    jelly_corners = body_45
    skeleton = lunch
    cloak = cape
      cloak_corners = cape_45
    hi_face = h_head
      face_corners = h_head_45
      eyes
      eyes_shut
      brows
      moustache_left = stache_l
      moustache_right = stache_r
      mouth
      crown
        crown_corners = crown_45
      sword
puddle = fx_splat_0
dark_spot = fx_shadow
jelly_wave = fx_wave
flying_crown = fx_crown_spin
  flying_crown_corners = fx_crown_spin_45
princes
  prince = fx_ball_0
  prince2 = fx_ball_1
  prince3 = fx_ball_2
  splat = fx_splat_1
  splat2 = fx_splat_2
"""

if __name__ == "__main__":
    lengths = arrange(M, TREE, restless=("skeleton",))
    M.save(Path(os.environ.get("OUT", HERE.parent / "models")) / "boss_slime.bbmodel", names="keep")
    write_json(Path(os.environ.get("OUT", HERE.parents[1] / "showcase" / "bosses" / "data")) / "boss_slime.json", finish(DATA, lengths))

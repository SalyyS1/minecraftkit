"""Kill effect "Cat Sit": a calico the size of a house drops on the victim, settles down, washes a paw and leaps away. A paw print stays for a moment.

Run: python3 -B kill_effect_cat.py  ->  ../models/kill_effect_cat.bbmodel

The coat is one painted volume: `Fur` gives every paint the resting model point of a texel, also on turned cubes, so
the orange and black patches run over the edges of the cubes.
"""
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts")]
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402
from model_kit import SIDES, VERT, Clip, Kit, Limb, art, flat, matrix, soft, tone  # noqa: E402
from victim import add_victim, fit_victim  # noqa: E402

OUT = Path(os.environ.get("OUT", HERE.parent / "models" / "kill_effect_cat.bbmodel"))

WHITE = ramp("a8968f", "cfbfb0", "ece0cd", "f9f1df", "fffaf0")
ORANGE = ramp("8e3f1c", "bd5f22", "dd852f", "eea348", "f8c06c")
DARK = ramp("1e1a28", "2f2838", "43394a", "5a4d5b", "74656f")
PINK = ramp("9c4a58", "c96f78", "e8979a", "f6b8b4", "ffd6cf")
RED = tone("b92f36"); GOLD = ramp("7a4316", "b87420", "e2a531", "f8cf57", "fff0a6")
DUST = ramp("b3a18d", "d2c4b0", "ebe1d0", "fbf6ea")
EARTH = ramp("1d1518", "33262a", "4d3b38")


class Fur(Kit):
    """Hands every paint the real model point of a texel, also on turned cubes, so the coat runs over the edges."""
    def cube(s, bone, name, lo, hi, paint, rot=None, origin=None, **kw):
        if rot:
            R = matrix([rot[1] if a == rot[0] else 0 for a in "xyz"])
            o = np.array(origin or [(a + b) / 2 for a, b in zip(lo, hi)], float)
            inner = paint
            paint = lambda f, p, u, v, w, hh: inner(f, tuple(o + R @ (np.array(p) - o)), u, v, w, hh)
        super().cube(bone, name, lo, hi, paint, rot=rot, origin=origin, **kw)


WORD = {"r": "right", "l": "left"}


def nth(word, k):
    """petal, petal2, petal3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


M = Fur("kill_effect_cat", density=1)
SPOTS = [((19, 34, 6), 15, DARK), ((-20, 16, 10), 17, ORANGE), ((4, 44, 20), 13, ORANGE), ((22, 6, 22), 10, ORANGE),      # body
         ((-14, 74, -6), 14, ORANGE), ((15, 76, -8), 13, DARK), ((-3, 66, 14), 9, DARK),                                  # head
         ((-13, 14, -18), 6, ORANGE)]


def coat(i=2.4, seed="c", spots=SPOTS, stripes=True):
    def paint(f, p, u, v, w, hh):
        x, y, z = p
        jag = (h(seed, "j", f, u // 2) - .5) * 4
        r = WHITE
        for c, rad, col in spots:
            if math.dist(p, c) + jag < rad: r = col
        col = u // 4
        row = (v + int(h(seed, f, col) * 6)) % 6
        n = 0
        if r is ORANGE and stripes and math.sin(y * .75 + abs(x) * .18) > .72: n -= 1.1
        k = h(seed, f, col, (v + int(h(seed, f, col) * 6)) // 6)       # locks of fur: one in three cells carries a short stroke
        if k > .68 and u % 4 == 1 + int(k * 40) % 2 and row in (1, 2, 3): n += -.9 if row < 3 else .8
        if k > .68 and u % 4 == 2 + int(k * 40) % 2 and row == 3: n -= .9
        n += {"up": .6, "down": -1}.get(f, 0) + (.5 if v == 0 and f in VERT else -.6 if v == hh - 1 and f in VERT and hh > 6 else 0)
        return pick(r, i + n)
    return paint


def tuft(seed, up=False, depth=.6, spots=SPOTS):
    c = coat(2.2, seed, spots)
    def paint(f, p, u, v, w, hh):
        vv = hh - 1 - v if up else v
        k, x = u // 4, u % 4
        if vv > hh * (1 - depth * h(seed, k)) - abs(x - 1.5) * 1.4: return CLEAR
        return c(f, p, u, v, w, hh)
    return paint


_fur = coat()
def FUR(f, p, u, v, w, hh):
    """The coat, darker where the front legs keep the light away."""
    shade = f == "north" and abs(p[0]) < 21 and p[1] < 36
    return (coat(1.35) if shade else _fur)(f, p, u, v, w, hh)
# ---------------------------------------------------------------- body
M.bone("cat", (0, 0, 0))
M.bone("body", (0, 0, 0), "cat")
M.bevel("body", "bum", (-21, 0, -12), (21, 22, 20), 8, FUR)
M.bevel("body", "rump", (-15, 2, 14), (15, 21, 23), 5, FUR, axis=2)
M.bevel("body", "belly", (-19, 20, -11), (19, 34, 16), 8, FUR)
M.cube("body", "back", (-17, 17, 4), (17, 37, 14), FUR, rot=("x", -22.5), origin=(0, 28, 14))      # the line of the spine
M.cube("body", "nape", (-12, 33, 0), (12, 45, 9), FUR, rot=("x", -22.5), origin=(0, 40, 9))
for sx, n in SIDES: M.cube("body", f"flank_{n}", (sx * 13 - 5, 20, -7), (sx * 13 + 5, 42, 11), FUR, rot=("z", sx * 22.5))
M.bevel("body", "chest", (-14.5, 32, -12), (14.5, 44.5, 10), 6, FUR)
M.bevel("body", "neck", (-12, 43, -11), (12, 48.5, 8), 5, FUR)
for sx, n in SIDES:                                                    # round thighs, hind feet
    a, b = sorted((sx * 14, sx * 25)); M.drum("body", f"thigh_{n}", (12.2, 2), 12, a, b, FUR, axis=0)
    a, b = sorted((sx * 24, sx * 26.5)); M.drum("body", f"thigh_{n}b", (11.7, 2.5), 8.5, a, b, FUR, axis=0)
    a, b = sorted((sx * 15, sx * 25))
    M.bevel("body", f"hind_{n}", (a, 0, -24), (b, 7.5, -6), 2.5, coat(2.6, "ft"), axis=2)
    M.cube("body", f"instep_{n}", (a + 1.5, 4, -19), (b - 1.5, 10, -8), coat(2.6, "is"), rot=("x", -22.5))
    for k in (18.2, 21.6): M.cube("body", f"toe_{n}{k}", (sx * k - .3, .6, -24.3), (sx * k + .3, 4.6, -23.8), flat(WHITE, 0))
M.bevel("body", "ruff", (-8.5, 27, -16), (8.5, 43, -11), 3, coat(3, "rf", []), axis=2)     # chest fur in three jagged layers
M.plane("body", "bib_0", (-10, 21, -13), (10, 34, -13), tuft("bib", depth=.6, spots=[]))
M.plane("body", "bib_1", (-8.5, 23, -16.3), (8.5, 38, -16.3), tuft("bib2", depth=.55, spots=[]))
M.plane("body", "bib_2", (-6, 32, -16.9), (6, 43, -16.9), tuft("bib3", depth=.6, spots=[]))
# collar and bell
M.bevel("body", "collar", (-14, 43.8, -16.8), (14, 47.5, 11), 6, lambda f, p, u, v, w, hh: pick(RED, 3 if v == 0 else 1 if v == hh - 1 else 2))
M.drum("body", "bell", (0, 41), 3.8, -20.2, -15.4, lambda f, p, u, v, w, hh: pick(GOLD, 0 if f == "north" and (abs(p[0]) < .7 and p[1] < 41 or abs(p[1] - 41) < .5) else 3.4 if p[1] > 42.5 else 2.2), axis=2)

# ---------------------------------------------------------------- front legs
def leg(n, sx, bones):
    up, lo, paw = bones
    x = sx * 9
    M.bevel(up, f"upper_{n}", (x - 5, 17, -18), (x + 5, 35, -7), 2.5, coat(2.5, "u" + n))
    M.bevel(lo, f"fore_{n}", (x - 4.5, 4, -17.5), (x + 4.5, 19, -8.5), 2.5, coat(2.6, "f" + n))
    M.bevel(paw, f"paw_{n}", (x - 5.5, 0, -21), (x + 5.5, 7, -8), 2.5, coat(2.8, "p" + n, []), axis=1)
    for k in (-1.9, 1.9): M.cube(paw, f"claw_{n}{k}", (x + k - .3, .5, -21.3), (x + k + .3, 4, -20.8), flat(WHITE, 0))
    M.plane(paw, f"pad_{n}", (x - 3, -.06, -17), (x + 3, -.06, -11), art([".PP.PP", "PP..PP", "..PP..", ".PPPP.", ".PPPP.", "..PP.."], {"P": PINK[2]}, faces=("up", "down")))
M.bone("right_leg", (9, 31, -12.5), "body"); M.bone("right_lower_leg", (9, 18, -12.5), "right_leg"); M.bone("right_paw", (9, 5.5, -12.5), "right_lower_leg")
leg("r", 1, ("right_leg", "right_lower_leg", "right_paw"))
leg("l", -1, ("body", "body", "body"))

# ---------------------------------------------------------------- head
M.bone("head", (0, 47, 0), "body")
M.bevel("head", "skull", (-20, 47, -14), (20, 73, 7), 7, FUR, axis=2)              # wide in the middle, smaller plates in front and behind
M.bevel("head", "face", (-17.5, 48.5, -18.5), (17.5, 71, -12), 6.5, FUR, axis=2)
M.bevel("head", "nape_up", (-16.5, 49.5, 5), (16.5, 70.5, 12), 6, FUR, axis=2)
M.bevel("head", "crown", (-13, 69, -15.5), (13, 75.3, 8), 5, FUR, axis=0)
for sx, n in SIDES:
    a, b = sorted((sx * 12, sx * 21.8))
    M.bevel("head", f"cheek_{n}", (a, 47.5, -16.5), (b, 59, -2), 3.5, coat(2.6, "ck"), axis=2)
    M.plane("head", f"cheek_tuft_{n}", (min(sx * 18, sx * 26.5), 45.5, -9), (max(sx * 18, sx * 26.5), 58, -9), tuft("ct" + n, depth=.7))
    a, b = sorted((sx * .2, sx * 8))
    M.bevel("head", f"muzzle_{n}", (a, 50, -24), (b, 57.5, -17), 1.6, coat(3.2, "mz", []), axis=2)
    for k, (y, turn) in enumerate(((55, 8), (52.5, -8))):
        x0, x1 = sorted((sx * 8, sx * 26))
        M.plane("head", f"whisker_{n}{k}", (x0, y - .5, -21 + k * .4), (x1, y + .5, -21 + k * .4), flat(WHITE, 4), rot=("z", sx * turn), origin=(sx * 8, y, -21))
M.bevel("head", "chin", (-5, 47.5, -22.5), (5, 51.5, -16), 1.5, coat(2.4, "cn", []), axis=2)
M.cube("head", "nose", (-2.5, 56, -25), (2.5, 59, -22), lambda f, p, u, v, w, hh: pick(PINK, 1 if v == hh - 1 and u in (1, 3) else 3 if v == 0 else 2))
M.cube("head", "smile", (-.4, 51.5, -24.3), (.4, 56, -23.5), flat(PINK, 0))
for sx, n in SIDES:                                                    # ears: broad base, turned tip
    ear = M.bone(f"{WORD[n]}_ear", (sx * 13, 72, -4), "head", rot=(0, 0, -sx * 14))
    c = DARK if sx > 0 else ORANGE
    paint = lambda f, p, u, v, w, hh, c=c: pick(c, 2 + (.8 if v == 0 else 0) - (.8 if h("e", u // 2, v // 3) > .8 else 0))
    x = sx * 13
    M.cube(ear, f"ear_{n}back", (x - 4.4, 69, -4.5), (x + 4.4, 78.5, .5), paint, rot=("x", -22.5), origin=(x, 71, .5))
    M.cube(ear, f"ear_{n}ridge", (x - 2.2, 71, -5), (x + 2.2, 84, -1), paint, rot=("x", -11), origin=(x, 71, -1))
    for t in (1, -1):                                                  # two leaning walls meet in the tip
        M.cube(ear, f"ear_{n}{t}", (x + t * 5.2 - 3, 69, -7), (x + t * 5.2 + 3, 86, -2.02 + .04 * t), paint, rot=("z", t * 22.5), origin=(x + t * 5.2, 71, -4))
    M.cube(ear, f"ear_{n}c", (x - 5, 69, -5.4), (x + 5, 79, -2.4), paint)
    M.cube(ear, f"in_{n}", (x - 4.2, 70.5, -7.7), (x + 4.2, 80, -6.9), lambda f, p, u, v, w, hh: CLEAR if abs(p[0] - x) > (81.5 - p[1]) * .42 else pick(PINK, 2.4 - .16 * (78 - p[1]) + .5 * (u % 3 == 0)))

# eyes: two faces, swapped by scale
IRIS = ramp("2f6b3c", "5da047", "9fce55", "d8ec86")
M.bone("eyes", (0, 63, -19), "head"); M.bone("eyes_closed", (0, 63, -19), "head")
EYE = ["..KKKKK..", ".KgggggK.", "KgGKKLLGK", "KGKKKLLGK", "KGKKKKKGK", "KGKKKKKGK", "KyLKKKKyK", ".KyyyyyK.", "..KKKKK.."]
SHUT = ["..KKKKK..", ".KK...KK.", "KK.....KK", "K.......K"]
key = {"K": DARK[0], "G": IRIS[2], "g": IRIS[1], "y": IRIS[3], "L": (255, 255, 255, 255)}
for sx, n in SIDES:
    x = sx * 10
    M.plane("eyes", f"eye_{n}", (x - 4.5, 57.5, -18.8), (x + 4.5, 66.5, -18.8), art(EYE, key))
    M.plane("eyes_closed", f"lid_{n}", (x - 4.5, 60, -18.8), (x + 4.5, 64, -18.8), art(SHUT, key))
    M.plane("head", f"blush_{n}", (sx * 13.5 - 2.5, 53.5, -18.75), (sx * 13.5 + 2.5, 56.5, -18.75), art([".PPP.", "PPPPP", ".PPP."], {"P": PINK[4]}))
M.bone("tongue", (0, 51, -20), "head")
M.cube("tongue", "tongue", (-2.5, 50, -30), (2.5, 51.2, -20), lambda f, p, u, v, w, hh: pick(PINK, 1 if u in (2,) and f == "up" else 2.4))

# ---------------------------------------------------------------- tail: curls round the right side
prev, px = "cat", (12, 5.5, 18)
for k, (turn, size, ln) in enumerate(((-62, 9, 15), (-38, 8.5, 14), (-34, 8, 13), (-28, 7, 12))):
    b = M.bone(nth("tail", k), px, prev, rot=(0, turn, 0))
    s = size / 2
    spots = [((0, 0, 0), 999, (ORANGE, WHITE, ORANGE, DARK)[k])]
    M.bevel(b, f"tail_{k + 1}", (px[0] - s, px[1] - s, px[2] - 2), (px[0] + s, px[1] + s, px[2] + ln), 2.4, coat(2.4, f"t{k}", spots), axis=2)
    prev, px = b, (px[0], px[1], px[2] + ln - 1)
M.cube(prev, "tail_tip", (px[0] - 2.4, px[1] - 2.4, px[2]), (px[0] + 2.4, px[1] + 2.4, px[2] + 3), flat(DARK, 2))

# ---------------------------------------------------------------- victim (only for the preview; the game puts the dead player here)
add_victim(M)

# ---------------------------------------------------------------- effects
M.folder("vfx")
M.bone("ground_shadow", (0, .4, 0), "vfx")
def shadow(f, p, u, v, w, hh):
    x, z = p[0], p[2]
    head = (x / 17) ** 2 + ((z + 1) / 13) ** 2 < 1
    ear = any(abs(x - s * 11) < (z + 20) * .55 and -20 < z < -6 for s in (1, -1))
    return EARTH[0] if head or ear else CLEAR
M.plane("ground_shadow", "shadow", (-20, .4, -20), (20, .4, 20), shadow)
M.bone("crack", (0, .2, 0), "vfx")
def crack(f, p, u, v, w, hh):
    x, z = p[0], p[2]; r = math.hypot(x, z); a = math.atan2(z, x)
    k = (a / (2 * math.pi) * 11) % 11
    d = abs(k - round(k) + .16 * math.sin(r * .35 + round(k) * 2)) * r * .57
    if r < 14 + 2 * h("cr", int(k * 2)): return pick(EARTH, .4 + (h("e", u // 3, v // 3) > .6))
    if d < 1.5 * (1 - r / (27 + 4 * h("len", round(k) % 11))): return pick(EARTH, 1 if d > .7 else 0)
    return CLEAR
for ix in (0, 1):
    M.plane("crack", f"crack_{ix}", (-32 + 32 * ix, .2, -32), (32 * ix, .2, 0), crack)
    M.plane("crack", f"crack_{ix}b", (-32 + 32 * ix, .2, 0), (32 * ix, .2, 32), crack)
M.bone("paw_print", (0, .5, 0), "vfx")
def paw(f, p, u, v, w, hh):
    x, z = p[0], p[2]
    for cx, cz, rx, rz in ((0, 4, 7.5, 6), (-8.5, -3, 3, 4), (-3.2, -7.5, 3, 4), (3.2, -7.5, 3, 4), (8.5, -3, 3, 4)):
        d = ((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2
        if d < 1: return pick(PINK, 3 if d < .55 else 2)
        if d < 1.35: return pick(PINK, 0)
    return CLEAR
M.plane("paw_print", "print", (-13, .5, -13), (13, .5, 13), paw)
M.bone("dust", (0, 0, 0), "vfx")
for k in range(11):                                                    # a ring of small clouds, one bone
    a = k * math.tau / 11 + .2
    r, q = 27 + 5 * h("dr", k), 2.6 + 1.5 * h("d", k)
    for j, (da, dr, up, z, turn) in enumerate(((0, 0, 0, 1, "y"), (.13, 1.5, .1, .72, "x"), (-.12, -1, .2, .66, "z"), (.03, 3, 1, .6, "x"))):
        x, w, y = (r + dr) * math.cos(a + da), q * z, up * q
        M.cube("dust", f"puff_{k}{j}", (x - w, y, (r + dr) * math.sin(a + da) - w), (x + w, y + 2 * w, (r + dr) * math.sin(a + da) + w), soft(DUST, 2.8 - .4 * (j == 1), k), rot=(turn, 45))
M.bone("shockwave", (0, .8, 0), "vfx")                                          # the air that is pressed out
def gust(f, p, u, v, w, hh):
    r, a = math.hypot(p[0], p[2]), math.atan2(p[2], p[0])
    return DUST[2] if 29.6 - 3.4 * (.5 + .5 * math.sin(a * 7 + 2 * math.sin(a * 3))) ** 2 < r < 30.6 else CLEAR
M.plane("shockwave", "gust", (-32, .8, -32), (32, .8, 32), gust)

# hearts: only for the page, the game shows its own particles
HEART = [".RR.RR.", "RLRRRRR", "RRRRRRR", ".RRRRR.", "..RRR..", "...R..."]
HEARTS = ((-25, 60, -10, 2.8), (26, 66, -6, 3.25), (-22, 74, -4, 3.75), (24, 56, -12, 4.2))
M.folder("web_hearts")                                                # the exporter leaves out every bone that begins with web_
for k, (x, y, z, t0) in enumerate(HEARTS):
    M.bone(nth("heart", k), (x, y, z), "web_hearts")
    M.plane(nth("heart", k), f"heart_{k}", (x - 3.5, y - 3, z), (x + 3.5, y + 3, z), art(HEART, {"R": RED[3], "L": PINK[4]}))

# ================================================================ the show
i = Clip(M, "idle", 3, loop=True)                                       # the pose for the poster, first in the file
i.hide("vfx", "web_hearts", "victim", "eyes_closed", "tongue")
i.sway("head", rot=(1.5, 0, 0)); i.sway("body", pos=(0, .3, 0))
i.done()

L, HIT = 6.0, 1.15
RIGHT = Limb("right_leg", "right_lower_leg", "right_paw", (9, 1, -19), (.25, -.6, -1))
c = Clip(M, "kill", L)
c.scale("victim", (0, 1), (HIT - .1, 1), (HIT, 0, "linear"), (L, 0))
c.rot("victim_head", (0, 0), (.25, 0), (.45, (-38, 0, 0), "out"), (L, (-38, 0, 0)))              # he looks up, too late
for n, s in (("right", 1), ("left", -1)):
    c.rot(f"victim_{n}_arm", (0, 0), (.55, 0), (.8, (-150, 0, 14 * s), "out"), (L, (-150, 0, 14 * s)))
c.scale("ground_shadow", (0, .05), (.1, .25), (HIT - .05, 1.35, "in"), (HIT, 0, "linear"), (L, 0))
# fall, land, rest, leap away
c.pos("cat", (0, (0, 180, 0)), (.65, (0, 180, 0)), (HIT, (0, 0, 0), "in"), (5.05, (0, 0, 0)), (5.45, (0, 200, 0), "in"), (L, (0, 200, 0)))
c.scale("cat", (0, 0), (.6, 0), (.65, 1, "linear"), (5.4, 1), (5.45, 0, "linear"), (L, 0))
S = lambda y: (1 + (1 - y) * .55, y, 1 + (1 - y) * .55)
c.scale("body", (0, S(1.12)), (HIT, S(1.1), "linear"), (HIT + .1, S(.6), "out"), (HIT + .3, S(1.12)), (HIT + .5, S(.93)), (HIT + .7, S(1)),
        (4.7, S(1)), (4.95, S(.72)), (5.05, S(.72)), (5.15, S(1.18), "linear"), (L, S(1.1)))
c.rot("tail", (0, (55, 0, 0)), (HIT, (55, 0, 0), "linear"), (HIT + .15, (0, 0, 0), "out"), (HIT + .3, (22, 0, 0)), (HIT + .55, (0, 0, 0)), (5, (0, 0, 0)), (5.2, (-30, 0, 0), "linear"))
# head
c.rot("head", (0, (0, 0, 0)), (1.75, (0, 0, 0)), (1.95, (0, 24, 0)), (2.15, (0, 24, 0)), (2.35, (0, -14, 4)), (2.5, (-6, -8, 6)),
      *[k for i in range(4) for k in ((2.6 + i * .5, (-20, -6, 8)), (2.85 + i * .5, (6, -8, 12)))], (4.45, (0, 0, 0)), (4.7, (0, 0, -8)), (4.95, (0, 0, 0)), (L, (0, 0, 0)))
SHUT_AT = ((1.15, 1.45), (1.75, 1.85), (2.55, 4.5), (4.68, 4.78))
shut = np.array([[float(any(a - .001 <= t < b - .001 for a, b in SHUT_AT))] * 3 for t in c.times])
c.put("eyes_closed", "scale", shut); c.put("eyes", "scale", 1 - shut)
c.scale("eyes", (0, 1.15), (HIT + .2, 1.15), (HIT + .4, 1), (L, 1))
licks = [2.6 + i * .5 for i in range(4)]
c.scale("tongue", (0, (1, 1, 0)), (2.5, (1, 1, 0)), *[k for t in licks for k in ((t, (1, 1, .5)), (t + .15, (1, 1, 1.1)), (t + .35, (1, 1, .9)))], (4.5, (1, 1, 0)), (L, (1, 1, 0)))
for n, s in (("right_ear", 1), ("left_ear", -1)):
    c.rot(n, (0, (0, 0, -s * 25)), (HIT, (0, 0, -s * 25), "linear"), (HIT + .15, (0, 0, s * 20), "out"), (HIT + .5, (0, 0, 0)), (2.0, (0, 0, 0)), (2.1, (0, 0, -s * 18)), (2.25, (0, 0, 0)), (5, (0, 0, 0)), (5.2, (0, 0, -s * 25)), (L, (0, 0, 0)))
# the paw: up to the mouth, four strokes, down again
floor = (9, 1, -19)
lick = lambda t, dy: (t, (3, 51 + dy, -31), (0, .75, -.6), (-.35, .85, .15))
hang = lambda ts: [(t, c.point("cat", (10, 3, -20), t), (0, 0, -1), (0, -1, 0), "linear") for t in ts]
down = hang([.05 * k for k in range(24)])
keys = [*down, (1.2, floor, (0, 0, -1), (0, -1, 0), "linear"), (2.2, floor, (0, 0, -1), (0, -1, 0)), (2.35, (11, 26, -34), (0, .4, -1), (0, -.4, -1))]
for t in licks: keys += [lick(t, 4), lick(t + .25, 0)]
keys += [(4.6, (11, 24, -34), (0, .4, -1), (0, -.4, -1)), (4.75, floor, (0, 0, -1), (0, -1, 0)), *hang([5.05 + .05 * k for k in range(20)])]
c.reach(RIGHT, *keys)
for k in range(2, 5):
    c.sway(f"tail{k}", rot=(0, 9, 0), cycles=4, phase=.12 * k)
# ground
c.scale("shockwave", (0, 0), (HIT, 0), (HIT + .05, (.8, 1, .8), "linear"), (HIT + .35, (1.9, 1, 1.9), "out"), (HIT + .4, 0, "linear"), (L, 0))
c.scale("crack", (0, 0), (HIT, 0), (HIT + .05, 1, "linear"), (5.6, 1), (5.95, 0, "in"), (L, 0))
c.scale("paw_print", (0, 0), (5.1, 0), (5.15, 1, "linear"), (5.65, 1), (5.95, 0, "in"), (L, 0))
c.scale("dust", (0, 0), (HIT, 0), (HIT + .05, (.75, .7, .75), "linear"), (HIT + .35, (1.45, 1.3, 1.45), "out"), (HIT + .5, (1.6, 1.0, 1.6)), (HIT + .75, 0, "in"), (L, 0))
for k, (x, y, z, t0) in enumerate(HEARTS):
    c.pos(nth("heart", k), (0, 0), (t0, 0), (t0 + 1, (2 if k % 2 else -2, 12, 0), "out"), (L, (0, 12, 0)))
    c.scale(nth("heart", k), (0, 0), (t0, 0), (t0 + .12, 1.3), (t0 + .25, 1), (t0 + .7, 1), (t0 + 1, 0), (L, 0))
c.done(trim=True)
fit_victim(M)
M.hitbox(8, 8)                                                         # small: nobody is meant to hit the cat, but ModelEngine asks for one
M.save(OUT)

"""Kill effect "Black Hole": a bead of darkness opens over the victim, a tilted disc of streaks unfolds, he is swung round and drawn up into it, the hole
closes to a point and bursts.

Run: python3 -B kill_effect_void.py  ->  ../models/kill_effect_void.bbmodel
In the game only position, yaw and uniform size of `victim` are used; his limbs, tilt and stretch are for the website.
"""
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts")]
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402
from model_kit import Clip, Kit, arc, between, curve, euler, matrix, unit  # noqa: E402
from victim import add_victim, fit_victim  # noqa: E402

OUT = Path(os.environ.get("OUT", HERE.parent / "models" / "kill_effect_void.bbmodel"))
KILL, IDLE = 4.6, 4.0
OPEN, GONE, SHUT, BURST = 1.0, 2.7, 3.05, 3.25     # disc snaps open, victim swallowed, all light out, burst
LAND = 4.2                                       # the last spark touches the ground
HY = 50                                          # height of the hole
R0 = 8                                           # radius of the black ball

# ---------------------------------------------------------------- colour
FIRE = ramp("8a1f3a", "d9452a", "ff8a2b", "ffc861", "fff4d6")
ROSE = ramp("4d1673", "95288c", "dd4470", "ff8550", "ffcf8a")
VIOLET = ramp("27125e", "45209c", "7436d8", "ab68ff", "e3c4ff")
NOVA = ramp("4a22b0", "7e46f0", "b48cff", "e2d2ff", "ffffff")
DIRT = ramp("3a2620", "553829", "745039", "93694a", "b0885f")
GRASS = ramp("2f5130", "447238", "639544", "8ab855")
STEEL = ramp("39415f", "5c6a8c", "8b9cb9", "bccbdc", "eef6fa")
GOLD = ramp("6b3a1e", "a8642a", "dc9c3c", "f7ce62", "fff2b0")
GRIP = ramp("37305c", "574c8a", "7f73b8")
PLUME = ramp("5c1730", "8f2238", "c73a42", "ee6a55")
BLACK = (0, 0, 0, 255)


class VoidKit(Kit):
    """Kit whose one-colour faces take a single texel, and whose cubes can turn around several axes (1.21.11)."""

    def cube(s, *a, turn=None, **k):
        first = len(s.tiles)
        super().cube(*a, **k)
        if turn is not None:
            s.cubes[-1]["rotation"] = [round(float(x), 4) for x in turn]
        for i in range(first, len(s.tiles)):
            img, face = s.tiles[i]
            if (img == img[0, 0]).all():
                s.tiles[i] = (img[:1, :1], face)


M = VoidKit("kill_effect_void", density=2)
one = lambda c: lambda *_: c
def nth(word, k):
    """dirt, dirt2, dirt3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


add_victim(M)


# ================================================================ shapes
def ball(bone, name, c, r, colour, inside=False, around=16, keep=0):
    """Sphere of narrow panels in rows of latitude; one box carries two opposite panels. inside=True turns the panels inwards:
    such a shell is seen only where it sticks out behind the ball in front of it, a rim of even width from every side."""
    t = math.tan(math.pi / around)
    rows = around // 4
    for k in range(-rows + 1, rows + 1):
        lat = 360 / around * k
        n = around if k < rows else 2
        wide = r * (math.cos(math.radians(lat)) + t * math.sin(math.radians(abs(lat))))
        for i in range(n // 2):
            if keep and h(name, k, i) > keep:
                continue
            w, hh = (r if k == rows else wide) * t * 1.03, r * t * 1.03      # a hair too wide: no light through the seams
            lo, hi = [c[0] - w, c[1] - hh, c[2] - r], [c[0] + w, c[1] + hh, c[2] + r]
            if inside:
                lo, hi = hi, lo
            M.cube(bone, name, lo, hi, one(pick(colour, 1.5 + 1.8 * (h(name, k // 2, i) - .5)) if isinstance(colour, list) else colour), origin=c, turn=(lat, 360 / around * i, 0), glow=True, skip=("east", "west", "up", "down"))


def spike(bone, name, c, up, length, width, paint_, start=0.0, steps=((0, .3, 1), (.26, .54, .72), (.5, .78, .46), (.74, 1, .22))):
    """Tapering needle along `up`: square rods on their edge, each thinner than the last."""
    turn = euler(between((0, 1, 0), up) @ matrix((0, 45, 0)))
    for a, b, w in steps:
        w = w * width / 2
        lo, hi = (c[0] - w, c[1] + start + a * length, c[2] - w), (c[0] + w, c[1] + start + b * length, c[2] + w)
        M.cube(bone, name, lo, hi, paint_(c[1] + start, length), origin=c, turn=turn, glow=True)


angle = lambda x, z: math.degrees(math.atan2(-z, x)) % 360       # grows in the direction in which the disc spins


def comets(lanes, fold, seed):
    """Streaks for `streaks`: lanes = (radius, how many, length in degrees, width, brightness), spread evenly with a little play."""
    out = []
    for k, (rad, n, length, width, light) in enumerate(lanes):
        for i in range(n):
            j = h(seed, k, i)
            out.append(((fold * (i + .3 * j) / n + 67 * k) % fold, rad, length * (.75 + .5 * h(seed, k, i, "l")), width, light - .7 * (i % 2)))
    return out


def streaks(ramp_, r0, r1, marks, base=None, fold=360, pitch=.02):
    """Accretion ring. marks = (head angle, radius at the head, length, width, brightness): every streak has a bright blunt head,
    falls inwards and thins out behind it. base(r, a) -> ramp step or None fills between them. The pattern repeats every `fold` degrees."""
    def out(f, p, *_):
        x, z = p[0], p[2]
        r, a = math.hypot(x, z), angle(x, z)
        best = base(r, a) if base else None
        for head, rad, length, width, light in marks:
            back = (head - a) % fold
            q = back / length
            if q < 1 and abs(r - rad - back * pitch) < width / 2 * (1 - q) ** .6 + .1:
                x_ = light - 2.2 * q
                best = x_ if best is None else max(best, x_)
        return CLEAR if best is None or r < r0 or r > r1 else pick(ramp_, best)
    return out


def sheet(bone, name, y, r, paint_, parts=2, bend=0.0, skip=()):
    """Disc of radius r in `parts` equal tiles that share one texture; bend lifts the rims of the tiles."""
    for k in range(parts):
        lo, hi = ((-r, y, -r), (r, y, 0)) if parts == 2 else ((0, y, -r), (r, y, 0)) if parts == 4 else ((-r, y, -r), (r, y, r))
        M.cube(bone, name, lo, hi, paint_, origin=(0, y, 0), turn=(bend, 360 / parts * k, 0), glow=True, skip=skip)


def shard(bone, y, r, a, length, thick, colour, high=.8):
    """Solid streak that rides on a ring and gives it a body when it is seen from its edge."""
    M.cube(bone, "shard", (r - thick / 2, y - high / 2, -length / 2), (r + thick / 2, y + high / 2, length / 2), one(colour), origin=(0, y, 0),
           turn=(0, a, 0), glow=True)


# ================================================================ the hole
C = (0, HY, 0)
M.bone("black_hole", C)
M.bone("core", C, "black_hole")
ball("core", "dark", C, R0, BLACK)
for a, b, d in ((4.4, 4.4, 4.4), (2.2, 5.2, 5.2), (5.2, 2.2, 5.2), (5.2, 5.2, 2.2)):      # nothing shines through the hollow ball
    M.cube("core", "dark_fill", (-a, HY - b, -d), (a, HY + b, d), one(BLACK), glow=True)
ball("core", "photon_ring", C, R0 + .6, FIRE[4], inside=True)
M.bone("glow", C, "black_hole")
# light bent round the hole: shells that get redder and more torn outwards, so the disc has a crown even when it is seen from its edge
ball("glow", "halo_hot", C, R0 + 1.4, FIRE[2:4], inside=True)
ball("glow", "halo_torn", C, R0 + 2.5, ROSE[2:4], inside=True, keep=.72)
ball("glow", "halo_rose", C, R0 + 3.4, ROSE[1:3], inside=True, keep=.36)

TILT = {"inner": (-25, 0, 9), "mid": (-28, 0, 3), "outer": (-20, 0, 17)}
for name in TILT:
    M.bone(f"{name}_ring_tilt", C, "black_hole", rot=TILT[name])
    M.bone(f"{name}_ring", C, f"{name}_ring_tilt")

waver = lambda r, a, n, amp: r + amp * math.sin(math.radians(a * n))


def inner_base(r, a):
    r = waver(r, a, 4, .45)
    return 3 if r < 13 else 2 if r < 14.6 else 1 if r < 15.4 else None


def mid_base(r, a):
    r = waver(r, a, 4, .6)
    return 3 if 16.4 < r < 17 else 2 if 17 <= r < 18.4 else 1 if 18.4 <= r < 19.6 else 0 if 20.6 < r < 21.4 else None


def outer_base(r, a):
    r = waver(r, a, 4, .7)
    return 2 if 22 < r < 22.8 else 1 if 22.8 <= r < 24.4 else 0 if 25.4 < r < 26.6 else None


sheet("inner_ring", "streaks", HY, 17.5, streaks(FIRE, 10.4, 17.4, comets(((11.2, 1, 80, 1.1, 4.4), (12.5, 2, 75, 1.1, 5), (13.9, 2, 60, 1, 4.3),
      (15.2, 1, 90, 1, 3.6), (16.4, 2, 48, .9, 3)), 180, "in"), inner_base, 180), 2)
sheet("mid_ring", "streaks", HY, 24, streaks(ROSE, 15.8, 24, comets(((17, 2, 70, 1.1, 5), (18.6, 2, 80, 1.2, 4.4), (20.1, 2, 95, 1.1, 4), (21.4, 3, 45, 1, 3.2),
      (22.7, 2, 60, 1, 2.6)), 180, "mid"), mid_base, 180), 2, bend=-6)
sheet("outer_ring", "streaks", HY, 30, streaks(VIOLET, 21.6, 30, comets(((22.6, 2, 70, 1.1, 4.6), (24.2, 2, 90, 1.3, 4), (25.6, 3, 50, 1.1, 4.4), (27, 2, 85, 1.2, 3.4),
      (28.4, 3, 40, 1, 2.8), (29.2, 1, 60, .9, 2.4)), 180, "out"), outer_base, 180), 2, bend=9)


def arc_(bone, r, a, sweep, thick, high, ramp_, light, bend=0.0, bits=4):
    """Solid streak that follows the ring: blunt bright head, thinner, lower and darker towards the tail. It gives the disc a body from its edge."""
    for j in range(bits):
        q = j / bits
        b = a - sweep * (j + .5) / bits
        rr = r + j * .25
        lift = abs(math.sin(math.radians(b))) * math.tan(math.radians(bend)) * rr
        shard(bone, HY + lift, rr, b, rr * math.radians(sweep / bits) * 1.12, thick * (1 - .65 * q), pick(ramp_, light - 2.6 * q), high * (1 - .7 * q))


for i in range(5):
    arc_("inner_ring", 11.8 + 1.7 * (i % 3), 72 * i + 25, (46, 34, 40)[i % 3], 1.3, (2.2, 1.7, 1.3)[i % 3], FIRE, 4.4)
for i in range(6):
    arc_("mid_ring", (17.6, 20.4, 22.6)[i % 3], 60 * i + 14 * (i % 3), (34, 28, 20)[i % 3], 1.3, (1.9, 1.6, 1.2)[i % 3], ROSE, (4.4, 4, 3.4)[i % 3], bend=-6)
for i in range(8):
    arc_("outer_ring", (23.4, 26.4, 28.6, 25)[i % 4], 45 * i + 17 * (i % 3), (26, 20, 13, 22)[i % 4], 1.3, (1.8, 1.5, 1.1, 1.6)[i % 4], VIOLET, (4.4, 4, 3.6, 4)[i % 4], bend=9)

# the comet he drags behind him: three strands of torn light that part from one head, sink and cool; the head lies at (20, 0, 0) of this bone
M.bone("comet_tail", C)
for strand, (sweep, out_r, sink, thick) in enumerate(((190, 6, -9, 2.4), (140, 2, -4, 1.5), (105, 9, -14, 1.1))):
    bits = round(sweep / 13)
    for j in range(bits):
        q = (j + .5) / bits
        r = 20 + out_r * q
        shard("comet_tail", HY + sink * q ** 1.2, r, -6 - sweep * q, r * math.radians(sweep / bits) * (1.12 - (.6 * q if strand else 0)),
              thick * (1 - q) ** .7 + .35, pick(FIRE, 4.3 - 3.6 * q) if q < .45 else pick(ROSE, 3.6 - 2 * q) if q < .7 else pick(VIOLET, 5 - 3.4 * q), thick * .75 * (1 - q) + .5)

# ================================================================ the burst
M.folder("burst")                                              # the end: star, two jets, a wave and the one spark that falls
M.bone("flash", C, "burst", rot=TILT["inner"])
ball("flash", "heart", C, 4.2, NOVA[4], around=8)


def needle(y0, length):
    """White at the root, violet at the point; the steps of the ramp run along the edges like a cut gem."""
    def paint_(f, p, u, v, w, hh):
        q = (p[1] - y0) / length
        return pick(NOVA, 4.7 - 3.6 * q - (.9 if u in (0, w - 1) else 0))
    return paint_


needle_fire = lambda y0, length: lambda f, p, *_: pick(FIRE, 4.4 - 3 * (p[1] - y0) / length)
for i in range(8):
    a = math.radians(45 * i)
    long = (32, 13, 27, 16, 31, 13, 26, 15)[i]
    spike("flash", "ray", C, (math.cos(a), 0, math.sin(a)), long, 3.6 if i % 2 == 0 else 2.2, needle if i % 2 == 0 else needle_fire)
    a += math.radians(22.5)
    spike("flash", "ray", C, (math.cos(a), (.9, -.7, .6, -1)[i % 4], math.sin(a)), (18, 24, 16, 21)[i % 4], (2.4, 1.6)[i % 2], (needle, needle_fire)[(i // 2 + i) % 2])


def beam(up, tall):
    """Jet: a hot thread, side strands that leave it and tear off."""
    def paint_(f, p, u, v, w, hh):
        y = (p[1] - HY) * up / tall
        x = u - w / 2 + .5                                             # texel column from the axis
        ax = abs(x)
        if ax > 1 + 6.5 * math.sin(math.pi * min(1, y * 1.05 + .04)) ** .8 * (1 - .45 * y):
            return CLEAR
        phase = (y * tall / 9 + h("beam", ax, x > 0) * 1.0) % 1                          # each column is cut into long dashes
        if ax > 1 and phase > (.86, .74, .62, .5)[min(3, int(ax / 2))]:
            return CLEAR
        return pick(NOVA, 4.5 - .5 * ax - 1.7 * y + (.6 if phase < .12 else 0))
    return paint_


M.bone("beam", C, "burst", rot=(6, 0, -8))
for up, tall in ((1, 32), (-1, 48)):
    spike("beam", "thread", C, (0, up, 0), tall, 2.6, needle)
    lo, hi = sorted((HY, HY + up * tall))
    for turn in (22.5, 112.5):
        M.cube("beam", "beam", (-4, lo, 0), (4, hi, 0), beam(up, tall), turn=(0, turn, 0), glow=True)


def front(r1, deep, cut, ramp_, fold=90):
    """Pressure wave: a bright front that swells and thins out, behind it strips torn towards the centre, before it a few splinters."""
    def paint_(f, p, *_):
        r, a = math.hypot(p[0], p[2]), angle(p[0], p[2]) % fold
        k, n = math.floor(a / cut), round(fold / cut)
        swell = .5 + .5 * math.sin(math.tau * (a / fold * 2 + .1))
        edge = r1 - 2 + .5 * (k % 3 == 0)
        if r > edge:                                                                        # splinters thrown ahead
            return pick(ramp_, 3) if k % 5 == 2 and r < r1 else CLEAR
        if r > edge - .6 - 1.5 * swell:
            return pick(ramp_, 4)
        reach = 2 + deep * (.35 + .65 * swell) * (1 if k % 2 else .4) * (.7 + .3 * h("front", k % n))
        q = (edge - r) / reach
        return CLEAR if q > 1 or abs(a / cut - k - .5) > .56 - .3 * q else pick(ramp_, 3.4 - 3 * q)
    return paint_


# the disc that was swallowed comes back as the wave, therefore in its colours
WAVE = ramp("7a1f6e", "d23a5c", "ff7a3a", "ffc261", "fff1cf")
M.bone("shockwave", C, "burst", rot=TILT["mid"])
sheet("shockwave", "shockwave", HY, 28, front(28, 9, 3.75, WAVE), 4)
for i in range(24):                                            # splinters that stand up from the front: a crown from the edge, not a line
    a, up_ = math.radians(15 * i + 5 * h("cr", i)), (.55, -.45, .2)[i % 3]
    at = (24.5 * math.cos(a), HY, -24.5 * math.sin(a))
    spike("shockwave", "splinter", at, (math.cos(a), up_, -math.sin(a)), (7, 5, 9)[i % 3], (1.6, 1.4, 1.2)[i % 3],
          lambda y0, length: lambda f, p, *_: pick(WAVE, 4.4 - 3 * (p[1] - y0) / length), steps=((0, .5, 1), (.42, 1, .5)))
M.folder("ground")
M.bone("ground_ring", (0, .2, 0), "ground")
sheet("ground_ring", "ground_ring", .2, 12, front(12, 5, 7.5, NOVA), 4, skip=("down",))
M.bone("ground_swirl", (0, .12, 0), "ground")
sheet("ground_swirl", "ground_swirl", .12, 24, streaks(VIOLET, 3, 24, comets(((5, 1, 85, 1.8, 3.8), (9, 2, 66, 1.9, 3.4), (13, 2, 46, 1.7, 2.9), (17, 2, 40, 1.4, 2.3)), 90, "well"), None, 90, .13), 4, skip=("down",))

M.bone("spark", (0, 0, 0), "burst")                            # the last ember: a small star with a broken trail
for turn in ((45, 0, 45), (0, 45, 0), (45, 45, 0)):
    M.cube("spark", "ember", (-1.1, -1.1, -1.1), (1.1, 1.1, 1.1), one(FIRE[4]), turn=turn, glow=True)
for up, long in (((1, .5, 0), 3.4), ((-1, .3, .2), 2.6), ((.2, .5, 1), 3), ((0, .3, -1), 3.6), ((0, -1, 0), 2.6)):
    spike("spark", "glint", (0, 0, 0), up, long, 1.1, needle_fire, steps=((0, .55, 1), (.5, 1, .45)))
for j in range(7):                                            # the trail flickers from side to side and cools: gold, rose, violet
    q = j / 7
    wide = 1.5 * (1 - q) ** 1.2 + .25
    x, z = .55 * q * math.sin(j * 2.3), .55 * q * math.cos(j * 1.7)
    M.cube("spark", "trail", (x - wide / 2, 1.2 + 18 * q, z - wide / 2), (x + wide / 2, 1.2 + 18 * (q + .125 + .02 * (j < 5)), z + wide / 2),
           one((FIRE[4], FIRE[3], FIRE[2], ROSE[2], ROSE[1], VIOLET[2], VIOLET[1])[j]), turn=(0, 45 * (j % 2), 0), glow=True)

# ================================================================ things that fall in: rest pose at the origin of their bone
def soil(seed):
    """Dirt in patches of two to five texels, turf with a ragged lower edge."""
    def paint_(f, p, u, v, w, hh):
        if f == "up":
            return pick(GRASS, 1.6 + 1.4 * h(seed, u // 3, v // 2))
        if f != "down" and v < 2 + (h(seed, f, u // 2) > .5) + (h(seed, f, u // 2, 1) > .75):
            return pick(GRASS, 2.6 if v == 0 else 1)
        n = h(seed, f, (u + v // 2) // 3, v // 2)
        return pick(DIRT, 2 + (n - .5) * 2.6 - (f == "down") * .8 - v / hh * .8)
    return paint_


def earth(seed):
    def paint_(f, p, u, v, w, hh):
        n = h(seed, f, (u + v // 2) // 3, v // 2)
        return (147, 134, 126, 255) if n > .94 else pick(DIRT, 1.4 + (n - .5) * 2.4 + (v == 0) * .6)
    return paint_


CLODS = (((-13, 0, -9), 1.0), ((17, 0, 2), .85), ((-9, 0, 14), .75), ((6, 0, -16), .6))
M.folder("debris")                                             # everything that circles and falls in
for i, (_, k) in enumerate(CLODS):
    b = M.bone(nth("dirt", i), (0, 0, 0), "debris")
    M.cube(b, "turf", (-3.5, -.5, -3), (3.5, 3, 3), soil(i))
    M.cube(b, "earth", (-2.5, -3, -2), (2, .2, 2.5), earth(i), turn=(0, 22.5, 0))
    M.cube(b, "root", (-1, -4.5, -1), (1.5, -2, 1), earth(i + 9), turn=(0, 0, 22.5))
    if i < 2:
        M.cube(b, "side", (2, -1.5, -2.2), (5, 2, 1.2), soil(i + 4), turn=(0, 22.5, 0))

M.bone("sword", (0, 0, 0), "debris")                            # blade along +Y, balanced at the pivot


def blade(f, p, u, v, w, hh):
    if f in ("north", "south"):
        if abs(p[0]) < .5:
            return pick(STEEL, 1)                             # fuller
        return pick(STEEL, (4 if p[0] < 0 else 2) + (.9 if math.floor(p[1] - p[0]) % 7 == 0 else 0))
    return pick(STEEL, 4)


def trim(f, p, u, v, w, hh):
    return pick(GOLD, 3.4 if v == 0 or u == 0 else 1.2 if v == hh - 1 else 2.2)


M.cube("sword", "blade", (-1.5, -3, -.4), (1.5, 9, .4), blade)
M.cube("sword", "point", (-1.06, 7.94, -.36), (1.06, 10.06, .36), one(STEEL[3]), turn=(0, 0, 45))
M.cube("sword", "guard", (-3, -4.2, -.9), (3, -2.8, .9), trim)
for s in (1, -1):
    M.cube("sword", "quillon", (s * 3.6 - 1, -3.9, -.7), (s * 3.6 + 1, -2.4, .7), trim, turn=(0, 0, 45 * s))
M.cube("sword", "grip", (-.7, -8, -.7), (.7, -4, .7), lambda f, p, u, v, *_: pick(GRIP, (0, 2, 1)[(u + v) % 3]))
M.cube("sword", "pommel", (-1, -9.6, -1), (1, -7.6, 1), trim, turn=(0, 0, 45))

M.bone("helmet", (0, 0, 0), "debris")


def plate(f, p, u, v, w, hh):
    x = 2.2 + (1.3 if v == 0 else -1.2 if v == hh - 1 else 0) + (.7 if (u + v) % 9 in (3, 4) else 0) - .5 * (f == "down")
    return pick(STEEL, x)


M.cube("helmet", "bowl", (-4.5, 0, -4.5), (4.5, 4, 4.5), plate)
M.cube("helmet", "crown", (-3.5, 3.8, -3.5), (3.5, 5.4, 3.5), plate)
M.cube("helmet", "brow", (-4.9, -.6, -4.9), (4.9, .8, 4.9), trim)
for s in (1, -1):
    M.cube("helmet", "cheek", (s * 3.7 - .8, -4.5, -4.5), (s * 3.7 + .8, 0, 1), plate)
M.cube("helmet", "neck", (-4.5, -4, 3), (4.5, 0, 4.5), plate)
M.cube("helmet", "nose", (-.6, -3, -5), (.6, .4, -4.2), trim)
M.cube("helmet", "comb", (-.6, 5, -4), (.6, 7, 4), lambda f, p, u, v, w, hh: pick(PLUME, 1 + (u // 2) % 2 + (v == 0)))
M.cube("helmet", "plume", (0, 5, -5), (0, 10, 7), lambda f, p, u, v, w, hh: CLEAR if (p[1] - 5) > (2.6 + 2.2 * math.sin((p[2] + 5) / 12 * math.pi)) * (.72 + .28 * h("pl", math.floor(p[2])))
       else pick(PLUME, .6 + (p[1] - 5) * .5 + (math.floor(p[2]) % 2) * .7))

WEB = 4                                                       # handfuls of three, only for the website
M.folder("web_sparks")
for i in range(WEB):
    M.bone(nth("sparks", i), (0, 0, 0), "web_sparks")
    for q in range(3):
        r, at = .45 + .3 * h("web", i, q), np.array([(h("wo", i, q, x) - .5) * 6 for x in "xyz"])
        M.cube(nth("sparks", i), "mote", at - r, at + r, one((FIRE[4], FIRE[3], VIOLET[3], NOVA[3])[(i + q) % 4]), glow=True, turn=(45, 0, 45) if q % 2 else None)

# ================================================================ motion
TOP = np.array(C, float)
NORMAL = matrix((-25, 0, 8)) @ np.array((0, 1.0, 0))          # the plane in which everything ends up circling


def plane_y(x, z, t=None):
    """Height of that plane; in the clip "kill" it slowly turns, so the open side of the disc wanders past the spectators."""
    n = NORMAL if t is None else matrix((0, drift_yaw(t), 0)) @ NORMAL
    return -(n[0] * x + n[2] * z) / n[1]


num = lambda *keys: (lambda f: lambda t: float(f(t)[0]))(curve(keys))
drift_yaw = num((0, -10), (OPEN, -10), (SHUT, -85))
ease = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0, min(1, x)))


def fly(c, bone, f):
    """Bake a bone at the top or in a folder that stands still: f(t) -> (point of its pivot, rotation matrix or None, uniform size)."""
    o, near, P, R, S = np.array(M.bones[bone]["origin"], float), np.zeros(3), [], [], []
    for t in c.times:
        p, r, s = f(t)
        P.append(np.array(p, float) - o)
        near = near if r is None else euler(r, near)
        R.append(near)
        S.append((max(0, s),) * 3)
    c.put(bone, "position", np.array(P)); c.put(bone, "rotation", np.array(R)); c.put(bone, "scale", np.array(S))


axis_turn = lambda n, deg: matrix((deg * (n == 0), deg * (n == 1), deg * (n == 2)))

k = Clip(M, "kill", KILL)

# the hole: a bead in front of the chest, up over the head, open
k.pos("black_hole", (0, (0, 21 - HY, -7)), (.5, (0, 22 - HY, -7)), (.95, (0, 0, 0)), (KILL, (0, 0, 0)))
k.put("black_hole", "rotation", k._grid(lambda t: (0, drift_yaw(t), 0)))
SWALLOW = {"dirt4": 1.9, "dirt2": 2.05, "dirt3": 2.2, "dirt": 2.3, "helmet": 2.42, "sword": 2.55, "victim": GONE}
k.scale("core", (0, 0), (.05, 0), (.2, .3, "back"), (.3, .2), (.5, .24), (.7, .3), (.88, .3), (.95, .14, "in"), (OPEN + .1, 1.2, "out"), (OPEN + .25, .95), (OPEN + .4, 1),
        (GONE, 1), (GONE + .1, 1.22, "out"), (GONE + .22, 1.12), (SHUT - .05, .1, "in"), (SHUT, 0, "linear"), (KILL, 0))
gulp = lambda amp: lambda t: [1 + amp * sum(max(0, 1 - abs(t - a - .05) / .1) for a in list(SWALLOW.values())[:-1])] * 3
k.put("core", "scale", k._grid(gulp(.09)))
k.scale("comet_tail", (0, 0), (1.35, 0), (1.65, 1, "out"), (2.5, 1), (2.65, 0, "in"), (KILL, 0))
k.scale("glow", (0, 0), (.15, 0), (.25, .22), (.88, .3), (.95, .1, "in"), (OPEN + .1, 1.3, "out"), (OPEN + .25, .96), (OPEN + .4, 1), (GONE, 1), (GONE + .1, 1.4, "out"),
        (GONE + .25, 1.12), (SHUT - .05, 0, "in"), (KILL, 0))
k.put("glow", "scale", k._grid(gulp(.2)))
k.rot("glow", (0, (0, 0, 0)), (KILL, (200, 300, 0), "linear"))
for i, (name, turns) in enumerate((("inner", 2.9), ("mid", 1.75), ("outer", 1.05))):
    a, b = OPEN + .05 * i, SHUT - .3 + .1 * (2 - i)
    mini = [(.15, 0), (.3, .44, "back"), (.5, .38), (.75, .36), (.85, .42), (.95, 0, "in")] if i == 0 else []        # a small whirl round the bead
    k.scale(f"{name}_ring", (0, 0), *mini, (max(a - .05, .96), 0), (a + .15, 1.07, "out"), (a + .3, .97), (a + .4, 1), (b - .2, 1), (b - .1, 1.07), (b + .07, 0, "in"), (KILL, 0))
    # the rings swing into their places, waver, and spin faster and faster as they are drawn in
    k.rot(f"{name}_ring_tilt", (0, ((-62, 0, -9), (-55, 0, 30), (45, 0, 60))[i]), (.55, ((-62, 0, -9), (-55, 0, 30), (45, 0, 60))[i]), (a - .05, ((50, 0, -40), (-55, 0, 30), (45, 0, 60))[i]), (a + .3, (0, 0, 0), "back"),
          (1.8, (3, 0, -3)), (2.4, (-3, 0, 2)), (SHUT, (0, 0, 0)))
    k.rot(f"{name}_ring", (0, (0, -360, 0)), (a - .05, (0, 0, 0), "linear"), (a + .35, (0, 200 - 40 * i, 0), "out"), (GONE - .2, (0, 200 - 40 * i + 360 * turns * .85, 0), "linear"),
          (SHUT + .1, (0, 200 - 40 * i + 360 * turns * 1.5, 0), "in"))
k.scale("ground_swirl", (0, 0), (.25, 0), (.6, .45), (.95, .4), (OPEN + .2, 1.1, "out"), (OPEN + .4, 1), (GONE, .95), (SHUT, 0, "in"), (KILL, 0))
k.rot("ground_swirl", (0, (0, 0, 0)), (OPEN, (0, 120, 0)), (SHUT, (0, 620, 0), "linear"))

# the victim: lifted by the chest, swung round once under the disc, then up into the hole from below. That space is empty, so everybody sees it
way = num((OPEN, 45), (1.35, 62), (1.65, 120), (1.95, 215), (2.2, 315), (2.4, 425), (GONE, 700))
dist = num((OPEN, 0), (1.15, 1), (1.6, 19), (1.85, 21), (2.15, 14), (2.35, 3), (2.45, .5), (GONE, 0))
rise = num((0, 14), (.05, 14), (.12, 13), (.5, 15), (OPEN, 18), (1.2, 16.5), (1.7, 17), (2.1, 18.5), (2.3, 20), (2.45, 20.5), (2.55, 26), (2.6, 32), (2.65, 40), (GONE, 48))
size = num((0, 1), (1.6, 1), (2.1, .9), (2.45, .8), (2.55, .7), (2.6, .58), (2.65, .42), (GONE, 0))
yaw = num((0, 0), (.6, 0), (OPEN, 12), (1.5, 70), (2.0, 170), (GONE, 380))


def centre(t):
    a, r = math.radians(way(t)), dist(t)
    return np.array((r * math.cos(a), rise(t), -r * math.sin(a)))


def wake_at(t):
    """The comet lies flat at his height, its head just behind him, as wide as his path is at that moment."""
    return centre(t) * (0, 1, 0), axis_turn(1, way(t)), max(8 if t > 2 else 0, dist(t)) / 20      # at the end a tight whirl round him


fly(k, "comet_tail", wake_at)
HIP = 12
fly(k, "victim", lambda t: (centre(t) - np.array((0, HIP * size(t), 0)), matrix((0, yaw(t), 0)), size(t)))
near, tilt = np.zeros(3), []
UP = np.array((0, 1.0, 0))
for t in k.times:                                             # his head leads: along the path, at the end straight up into the hole
    go = unit(centre(min(GONE, t + .05)) - centre(max(OPEN, min(GONE, t + .05) - .1))) if t > OPEN else UP
    along = ease((t - 1.3) / .35) * (1 - ease((t - 2.05) / .28))
    lead = unit(UP * (1 - along) + (go * .85 + unit(TOP - centre(t)) * .5) * along)
    Y = matrix((0, yaw(t), 0))
    near = euler(Y.T @ between((0, 1, 0), lead) @ Y, near)
    tilt.append(near)
k.put("victim_body", "rotation", np.array(tilt))
k.rot("victim_body", (0, (0, 0, 0)), (.05, (0, 0, 0)), (.15, (-13, 0, 0), "out"), (.5, (14, 0, 2)), (.95, (24, 0, 0)), (OPEN + .1, (-6, 0, 0), "out"), (1.4, (8, 0, 0)), (1.85, (-8, 0, 4)), (2.3, (0, 0, 0)))
k.scale("victim_body", (0, 1), (2.4, 1), (2.5, (.9, 1.25, .9)), (2.6, (.68, 1.8, .68)), (GONE, (.5, 2.4, .5)))
k.rot("victim_chest", (0, (0, 0, 0)), (.05, (0, 0, 0)), (.15, (-15, 0, 0), "out"), (.55, (18, 0, 0)), (.95, (26, 0, 0)), (OPEN + .1, (-14, 0, 0), "out"), (1.4, (14, 0, 0)), (1.85, (-16, 0, 6)), (2.3, (0, 0, 0)))
k.rot("victim_head", (0, (0, 0, 0)), (.05, (0, 0, 0)), (.17, (-26, 0, 0), "out"), (.5, (-16, 0, 0)), (.95, (30, 0, 0)), (OPEN + .1, (10, 14, 0), "out"), (1.4, (24, -10, 0)), (1.85, (-18, 12, 0)), (2.3, (0, 0, 0)))
for side, s in (("right", 1), ("left", -1)):
    late = .04 * (s < 0)
    k.rot(f"victim_{side}_arm", (0, (0, 0, 0)), (.05, (0, 0, 0)), (.18, (38, 0, 26 * s), "out"), (.55 + late, (-38, 0, 24 * s)), (.95, (-58, 0, 34 * s)),
          (OPEN + .12 + late, (40, 0, 70 * s), "out"), (1.4 + late, (110, 0, 24 * s)), (1.85 + late, (118 + 20 * s, 0, 52 * s)), (2.3, (180, 0, 0)))
    k.rot(f"victim_{side}_forearm", (0, (0, 0, 0)), (.24, (40, 0, 0)), (.6 + late, (10, 0, 0)), (.95, (-6 + 12, 0, 0)), (OPEN + .12, (35, 0, 0)), (1.5, (20, 0, 0)), (1.85, (38 - 16 * s, 0, 0)), (2.3, (0, 0, 0)))
    k.rot(f"victim_{side}_leg", (0, (0, 0, 0)), (.35, (0, 0, 0)), (.6 + late, (-14 - 8 * s, 0, 3 * s)), (.95, (-28 - 10 * s, 0, 6 * s)), (OPEN + .12 + late, (16 + 14 * s, 0, 12 * s), "out"),
          (1.4 + late, (-16 - 10 * s, 0, 5 * s)), (1.85 + late, (4 + 30 * s, 0, 12 * s)), (2.3, (0, 0, 0)))
    k.rot(f"victim_{side}_shin", (0, (0, 0, 0)), (.35, (0, 0, 0)), (.65 + late, (-18, 0, 0)), (.95, (-30, 0, 0)), (OPEN + .15 + late, (-50 + 20 * s, 0, 0)), (1.45, (-24, 0, 0)), (1.85, (-34 + 14 * s, 0, 0)), (2.3, (0, 0, 0)))
k.rot("victim_scarf", (0, (0, 0, 0)), (.2, (-10, 0, 0)), (.6, (-46, 0, 0)), (.95, (-60, 0, 10)), (OPEN + .15, (-100, 0, 0)), (1.45, (-40, 0, 12)), (1.85, (-54, 0, -10)), (2.3, (0, 0, 0)))


def infall(start, t0, t1, turns, wide, spin_, big=1.0, pop=.12, spill=None, lie=np.eye(3)):
    """Path of one torn-off thing: shaken loose, up in a widening spiral, into the plane of the disc, in.
    spill = (from, begin, landing): it first springs out of the victim like the items of a dead player and lies there as `lie`."""
    r0, a0 = math.hypot(start[0], start[2]), angle(start[0], start[2])
    rad, up = num((0, r0), (.45, wide), (.75, wide * .8), (1, 3)), num((0, 0), (.2, .16), (.62, 1), (1, 1))
    shrink = num((0, 1), (.55, 1), (.85, .6), (1, .15))
    def f(t):
        if spill and t < spill[2]:
            x = max(0, (t - spill[1]) / (spill[2] - spill[1]))
            return arc(spill[0], start, 9, x), axis_turn(0, 420 * (1 - x)) @ lie, big * min(1, 4 * x)
        x = max(0, min(1, (t - t0) / (t1 - t0)))
        a, r = math.radians(a0 + 360 * turns * x ** 1.8), rad(x)
        px, pz = r * math.cos(a), -r * math.sin(a)
        shake = .5 * math.sin(t * 60) if t < t0 else 0
        y = start[1] + (HY + plane_y(px, pz, t) - start[1]) * up(x)
        w = x ** 1.3
        R = axis_turn(0, spin_[0] * w) @ axis_turn(1, spin_[1] * w) @ axis_turn(2, spin_[2] * w) @ lie
        show = 0 if t >= t1 else 1 if spill else min(1, max(0, (t - t0 + .2) / pop))
        return (px + shake, y * (show if t < t0 else 1), pz), R, big * shrink(x) * show
    return f


for i, (at, big) in enumerate(CLODS):
    name = nth("dirt", i)
    fly(k, name, infall((at[0], 4.9 * big, at[2]), .8 + .07 * i, SWALLOW[name], 1.25 + .15 * i, (22, 25, 20, 26)[i], ((200, 300, 90), (-260, 200, 60), (180, -320, 0), (300, 90, 200))[i], big))
fly(k, "helmet", infall((8, 4, 17), .7, SWALLOW["helmet"], 1.15, 22, (-420, 300, 160), .85, spill=((2, 22, -3), .1, .5), lie=matrix((0, -35, 0))))
fly(k, "sword", infall((-15, 1.1, -2), .65, SWALLOW["sword"], 1.6, 25, (260, 200, -620), spill=((-3, 20, -3), .1, .45), lie=matrix((90, 130, 0))))

# the burst: star, two jets, a wave, one spark that falls
k.pos("flash", (0, (0, 21 - HY, -7)), (1, (0, 21 - HY, -7)), (1.05, (0, 0, 0)), (KILL, (0, 0, 0)))                          # the flash of the bead, later the burst
k.scale("flash", (0, 0), (.05, .12, "linear"), (.1, .6, "linear"), (.15, .46), (.3, 0, "in"), (BURST - .05, 0), (BURST, .55, "linear"), (BURST + .05, 1.12, "linear"), (BURST + .15, 1), (BURST + .3, .92), (BURST + .55, 0, "in"), (KILL, 0))
k.rot("flash", (0, (0, 0, 0)), (BURST, (0, 0, 0)), (BURST + .5, (0, 50, 0), "out"))
k.scale("beam", (0, 0), (BURST - .05, 0), (BURST, (1.5, .3, 1.5), "linear"), (BURST + .1, (1.15, 1, 1.15), "linear"), (BURST + .35, (.75, 1.02, .75)), (BURST + .6, (0, 1.05, 0), "in"), (KILL, 0))
k.scale("shockwave", (0, 0), (BURST, 0), (BURST + .05, .3, "linear"), (BURST + .3, 1.05, "out"), (BURST + .4, 1.1), (BURST + .6, 0, "in"), (KILL, 0))      # falls back into one spark
k.rot("shockwave", (0, (0, 0, 0)), (BURST, (0, 0, 0)), (BURST + .5, (0, 40, 0)))
k.scale("ground_ring", (0, 0), (OPEN + .05, 0), (OPEN + .1, .5, "linear"), (OPEN + .3, 1.9, "out"), (OPEN + .35, 1.95), (OPEN + .5, 0, "in"), (BURST + .05, 0), (BURST + .1, .5, "linear"), (BURST + .3, 1.7, "out"), (BURST + .4, 1.8), (BURST + .6, 0, "in"),
        (LAND - .05, 0), (LAND, .2, "linear"), (LAND + .2, .75, "out"), (LAND + .35, 0, "in"), (KILL, 0))
fall = curve([(0, C), (BURST + .45, C), (BURST + .55, (1, HY + 1, -2)), (LAND, (4, 3.6, -9), "in"), (KILL, (4, 3.6, -9))])
glint = num((0, 0), (BURST + .4, 0), (BURST + .55, 1.7), (LAND - .05, 1.15), (LAND, 1.5), (LAND + .1, .9), (LAND + .3, 0), (KILL, 0))
fly(k, "spark", lambda t: (fall(t), None, glint(t)))
foot = matrix(M.bones["beam"]["rotation"]) @ (0, -1.0, 0)
foot = foot * (HY / -foot[1]) * (1, 0, 1)
k.put("ground_ring", "position", k._grid(lambda t: (4, 0, -9) if t > 3.9 else (0, 0, 0) if t < 2 else tuple(foot)))          # under the opening, the jet, the spark

# motes for the website: breathed in by the bead, carried round, thrown out
for i in range(WEB):
    a0, r0, y0 = 90 * i, 13 + 9 * h("r", i), 6 + 30 * h("y", i)
    s0, e0, s1 = .1 + .09 * i, .5 + .09 * i, 1.1 + .12 * i
    out_ = unit((h("ox", i) - .5, h("oy", i) - .35, h("oz", i) - .5)) * (22 + 12 * h("ol", i))
    bead = lambda t: TOP + k.ch[("black_hole", "position")][round(t * 20)]
    def mote(t, a0=a0, r0=r0, y0=y0, s0=s0, e0=e0, s1=s1, out_=out_, i=i):
        if t < e0:
            x = max(0, (t - s0) / (e0 - s0))
            a = math.radians(a0 + 120 * x * x)
            far = np.array((r0 * math.cos(a), y0, -r0 * math.sin(a)))
            return far + (bead(t) - far) * x ** 2.2, None, 1.3 * math.sin(math.pi * min(1, x * .9 + .05)) * (t >= s0)
        if t < BURST:
            x = max(0, (t - s1) / (GONE + .2 - s1))
            a, r = math.radians(a0 + 900 * x ** 1.4), 27 - 22 * x ** 1.5
            px, pz = r * math.cos(a), -r * math.sin(a)
            return (px, HY + plane_y(px, pz, t) + 3 * math.sin(i) * (1 - x), pz), None, min(1, 6 * x) * (0 < x < 1)
        x = (t - BURST) / (.55 + .3 * h("life", i))
        return TOP + out_ * (1 - (1 - min(1, x)) ** 2.5) + np.array((0, -9 * x * x, 0)), None, 1.2 * max(0, 1 - x)
    fly(k, nth("sparks", i), mote)
k.done(trim=True)

# ---------------------------------------------------------------- idle: the open hole, the victim hanging below, his things in orbit
d = Clip(M, "idle", IDLE, loop=True)
for name, turns in (("inner", 3), ("mid", 2), ("outer", 1)):
    d.spin(f"{name}_ring", turns)
    d.sway(f"{name}_ring_tilt", rot=(2, 0, 2), phase={"inner": 0, "mid": .15, "outer": .35}[name])
d.sway("black_hole", pos=(0, .8, 0), cycles=2)
d.put("core", "scale", d._grid(lambda t: [1 + .025 * math.sin(math.tau * t)] * 3))
d.put("glow", "scale", d._grid(lambda t: [1 + .05 * math.sin(math.tau * t - .8)] * 3))
d.spin("glow", 1)
d.spin("ground_swirl", 1)
d.hide("comet_tail", "burst", "ground_ring")
d.pos("victim", (0, (0, 2, 0)), (2, (0, 4, 0)), (4, (0, 2, 0)))
d.sway("victim", rot=(0, 10, 0))
d.rot("victim_body", (0, (16, 0, 3))); d.rot("victim_chest", (0, (20, 0, 0))); d.rot("victim_head", (0, (30, -8, 0)))
d.sway("victim_chest", rot=(4, 0, 0), phase=.1); d.sway("victim_head", rot=(4, 0, 2), phase=.2)
for side, s in (("right", 1), ("left", -1)):
    d.rot(f"victim_{side}_arm", (0, (-34 - 6 * s, 0, 34 * s))); d.sway(f"victim_{side}_arm", rot=(8, 0, 5 * s), phase=.25)
    d.rot(f"victim_{side}_forearm", (0, (12, 0, 0))); d.sway(f"victim_{side}_forearm", rot=(7, 0, 0), phase=.35)
    d.rot(f"victim_{side}_leg", (0, (-18 - 12 * s, 0, 5 * s))); d.sway(f"victim_{side}_leg", rot=(5, 0, 0), phase=.3)
    d.rot(f"victim_{side}_shin", (0, (-26, 0, 0))); d.sway(f"victim_{side}_shin", rot=(7, 0, 0), phase=.42)
d.rot("victim_scarf", (0, (-48, 0, 8))); d.sway("victim_scarf", rot=(10, 0, 4), phase=.4)
for j, (name, a0, r, low, big) in enumerate((("dirt", 20, 24, 16, 1), ("dirt2", 150, 27, 10, .85), ("dirt3", 250, 21, 20, .75), ("dirt4", 320, 26, 7, .6), ("helmet", 85, 23, 9, .85), ("sword", 205, 25, 14, 1))):
    def orbit(t, j=j, a0=a0, r=r, low=low, big=big):
        a = math.radians(a0 + 360 * t / IDLE)
        x, z = r * math.cos(a), -r * math.sin(a)
        q = 360 * t / IDLE
        R = axis_turn(1, q) @ matrix((25 + 20 * j, 40 * j, 35 - 25 * j)) @ axis_turn(j % 3, q)
        return (x, HY - low + plane_y(x, z) * .6 + 1.5 * math.sin(math.radians(2 * q) + j), z), R, big
    fly(d, name, orbit)
for i in range(WEB):
    def drift(t, i=i):
        x = (t / IDLE + i / WEB) % 1
        a, r = math.radians(90 * i + 540 * x), 27 - 21 * x
        px, pz = r * math.cos(a), -r * math.sin(a)
        return (px, HY + plane_y(px, pz) - 26 * (1 - x) ** 2.5, pz), None, 1.1 * math.sin(math.pi * x)
    fly(d, nth("sparks", i), drift)
d.done()
fit_victim(M)
M.hitbox(8, 8)                                                # small: nobody is meant to hit the hole, but ModelEngine asks for one
M.save(str(OUT))

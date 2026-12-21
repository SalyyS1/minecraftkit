"""Ly-dynasty dragon (Vietnam, 11th-13th century): serpent body in shrinking S-curves,
flame crest rising from the upper lip, swept mane and beard, pearl held in the open mouth.

The body is laid out straight along Z (head at -Z) and posed by a solver: every clip gives a
pitch and yaw for each point of the spine, and the solver turns them into bone rotations.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp  # noqa: E402

CLAY = ramp("4a1820", "6f2422", "973726", "bb512e", "d9743c", "eb9a55")
GOLD = ramp("8a4420", "b86c26", "dd9a36", "f3c455", "fde79c")
CREAM = ramp("b07a4c", "d3a66c", "ecd09a", "fbedc8")
JADE = ramp("0d3440", "12544f", "1f7c69", "45a985", "8fd8ae")
IVORY = ramp("c9a878", "efdcb4", "fff8e2")
FIRE = ramp("e0482a", "f58a34", "ffc85a", "fff3b8")
INK = (30, 14, 22, 255)

# ---------------------------------------------------------------- spine layout
N = 34                 # body segments, neck included
CHEST = 6              # segments 0..5 are the neck; the chain is rooted at the chest
Y0 = 40                # height of the straight layout
LEN = [10.2 * 0.966 ** i for i in range(N)]
Z = [0.0]
for _l in LEN:
    Z.append(Z[-1] + _l)
LEGS = {"front": 8, "back": 17}


def girth(i):
    if i <= CHEST:
        return 7.6 + 1.7 * i / CHEST
    return 1.1 + 8.2 * (1 - (i - CHEST) / (N - CHEST)) ** 0.95


m = Model("rong_ly", density=2)


# ---------------------------------------------------------------- paint
def body_paint(d):
    def paint(f, p, u, v, w, hh):
        t = (p[1] - Y0) / d
        a = p[0] if f in ("up", "down") else p[1] - Y0
        if f == "up" and t > 0:
            t = 0.5 - 0.25 * (abs(p[0]) / d) ** 2
        if f == "down" and t < 0:
            t = -0.5
        zi = int(math.floor(p[2] * 2))
        if t < -0.24:                                   # belly plates
            return pick(CREAM, (0.8 if zi % 5 == 0 else 2.1) + (0.7 if zi % 5 == 2 else 0) - (0.6 if t < -0.45 else 0))
        if t < -0.24 + 0.8 / d:                         # gold line between belly and flank
            return pick(GOLD, 3 if zi % 6 < 4 else 2)
        base = 4.1 if t < 0 else 3.4 if t < 0.2 else 2.8 if t < 0.38 else 2.2
        if d > 3.2:                                     # fine scales, one ramp step deep
            row, cell = zi // 3, int(math.floor(a * 2))
            c = (cell + (row % 2) * 2) % 4
            if (zi % 3 == 0 and c) or (zi % 3 == 1 and c == 0):
                base -= 0.9
            elif zi % 3 == 2 and c == 2:
                base += 0.6
        return pick(CLAY, base)
    return paint


def fin_paint(y0, tall, z0, length, teeth):
    """Low, even dorsal fin: teeth lean towards the tail."""
    def paint(f, p, u, v, w, hh):
        k = (p[2] - z0) / length * teeth % 1
        y = (p[1] - y0) / tall
        if y > 0.3 + 0.7 * k ** 0.8 and y > 0.3:
            return CLEAR
        return pick(GOLD, 0.6 + 3.2 * max(0, y) + (0.6 if k > 0.75 else 0))
    return paint


def in_tongue(x, k):
    """Row of flame tongues along an edge. x: 0 at the root, 1 at full reach; k: place in the
    repeat. Each tongue leans forward and its tip hangs over the start of the next one."""
    return x <= (k / 1.5) ** 0.9 or 2 * k <= x <= ((1 + k) / 1.5) ** 0.9


def lock_paint(ax_along, ax_off, start, c0, total, half, ramp_, sign=1, tongues=5, seed=0):
    """Hair lock: tapering, with split ends on both edges and long strands."""
    def paint(f, p, u, v, w, hh):
        d = (p[ax_along] - start) * sign / total
        o = p[ax_off] - c0
        size = half * (1.05 - max(0, min(1, d))) ** 0.7
        x = (abs(o) - max(0.3, size * 0.45)) / (size * 0.6)
        if d > 0.99 or x > 0 and not in_tongue(x, (d * tongues + (0.45 if o > 0 else 0) + seed) % 1):
            return CLEAR
        s = int(math.floor(o * 2 + 40 + 1.5 * math.sin(d * 9 + seed)))
        return pick(ramp_, [1.7, 2.6, 3.5, 2.6, 1.3, 3.1][s % 6] + (0.9 if d > 0.7 else 0) - (0.8 if d < 0.08 else 0))
    return paint


def crest_paint(start, total, half, core):
    """Flame crest: red heart, bright golden rim, tongues licking upwards."""
    def inside(d, o):
        x = (abs(o) - core * (1.02 - d) - 0.3) / (half * (1 - 0.72 * d))
        return d < 0.99 and (x <= 0 or (d > 0.3 or o > 0 or d > 0.19 and x < 0.2) and in_tongue(x, (d * 5 + (0.5 if o > 0 else 0.05)) % 1))

    def paint(f, p, u, v, w, hh):
        d, o, e = (p[1] - start) / total, p[2] - C0[2], 0.5 / total
        if not inside(d, o):
            return CLEAR
        if not all(inside(d + a, o + b) for a, b in ((e, 0), (-e, 0), (0, .5), (0, -.5))):
            return pick(GOLD, 4)                        # the bright flame rim of the carvings
        q = abs(o) / (core * (1.02 - d) + half * (1 - 0.72 * d))
        return pick(GOLD, 3) if q > 0.6 else pick(FIRE, 1) if q > 0.32 else pick(FIRE, 0.2 + d)
    return paint


def solid(r, lo=1.0, hi=3.0, axis=1, a=0.0, b=1.0, stripe=0):
    def paint(f, p, u, v, w, hh):
        t = (p[axis] - a) / (b - a)
        i = lo + (hi - lo) * t
        if stripe and int(math.floor(p[2] * 2)) % stripe == 0:
            i -= 0.8
        return pick(r, i)
    return paint


# ---------------------------------------------------------------- body
m.bone("root", (0, Y0, Z[CHEST]))


def seg_name(i):
    return f"neck_{CHEST - i}" if i < CHEST else f"body_{i - CHEST + 1}" if i < 22 else f"tail_{i - 21}"


def segment(i):
    b, d, a, z = seg_name(i), girth(i), Z[i], Z[i + 1]
    nxt = girth(i + 1)
    P = body_paint(d)
    pivot = z if i < CHEST else a
    tall, wide = d * 0.37, d * 0.5
    m.cube(b, "core", (-tall, Y0 - d / 2, a), (tall, Y0 + d / 2, z), P)
    if d > 2.4:
        m.cube(b, "flank", (-wide, Y0 - d * 0.33, a), (wide, Y0 + d * 0.33, z), P)
    # Wedges fan out around the joint, so a bend stays round and closed.
    r = d / 2 - 0.05
    e = d * 0.17
    for s in (-22.5, 22.5):
        off = 0.05 if s < 0 else 0.09
        m.cube(b, "joint", (-tall + off, Y0 - r, pivot - e), (tall - off, Y0 + r, pivot + e), P, rot=("x", s))
        if d > 2.4:
            m.cube(b, "joint_flank", (-wide + off, Y0 - d * 0.32, pivot - e), (wide - off, Y0 + d * 0.32, pivot + e), P, rot=("x", s))
    tallf = 0.9 + d * 0.27
    y = Y0 + d / 2 - 0.5
    teeth = 3 if LEN[i] > 7 else 2 if LEN[i] > 4 else 1
    m.cube(b, "fin", (0, y, a), (0, y + tallf, z), fin_paint(y, tallf, a, z - a, teeth))
    return nxt


for i in range(CHEST, N):
    m.bone(seg_name(i), (0, Y0, Z[i]), "root" if i == CHEST else seg_name(i - 1))
    segment(i)
for i in range(CHEST - 1, -1, -1):
    m.bone(seg_name(i), (0, Y0, Z[i + 1]), seg_name(i + 1))
    segment(i)
m.cube(seg_name(N - 1), "tip", (0, Y0 - 1.2, Z[N] - 0.6), (0, Y0 + 1.8, Z[N] + 6),
       lock_paint(2, 1, Z[N] - 0.6, Y0 + 0.2, 6.6, 1.5, GOLD, tongues=2))

# ---------------------------------------------------------------- head
m.bone("head", (0, Y0, 0), seg_name(0))


def Y(v):
    return Y0 + v


def face_paint(f, p, u, v, w, hh):
    y, z = p[1] - Y0, p[2]
    if f == "down":
        return pick(CREAM, 1.2)
    if y < -1.6:
        return pick(CREAM, 2 if y > -2.6 else 1)
    if y < -1.0:
        return pick(GOLD, 3)
    i = 3.9 if y < 1 else 3.2 if y < 3 else 2.4
    if int(math.floor(z * 2)) % 6 == 0 and int(math.floor(y * 2)) % 4 < 2:
        i -= 0.8
    return pick(CLAY, i)


def snout_paint(f, p, u, v, w, hh):
    y, z = p[1] - Y0, p[2]
    if f == "down":
        return pick(CLAY, 1)
    if y < 0.5:
        return pick(GOLD, 3 if y > 0 else 2)            # golden upper lip
    if f == "up":
        return pick(CLAY, 2.2 if int(math.floor(z * 2)) % 5 == 0 else 3)
    return pick(CLAY, 3.9 if y < 2 else 3)


def teeth_paint(y0, tall, up, step=2.0):
    def paint(f, p, u, v, w, hh):
        k = abs((p[2] / step) % 1 - 0.5) * 2
        y = (p[1] - y0) / tall
        y = y if up else 1 - y
        return CLEAR if y > 1 - k * 0.85 else pick(IVORY, 1 + y)
    return paint


def eye_paint(f, p, u, v, w, hh):
    if f not in ("east", "west"):
        return pick(GOLD, 2)
    x, y = (u + .5) / w * 2 - 1, (v + .5) / hh * 2 - 1
    if max(abs(x), abs(y)) > 0.72:
        return pick(GOLD, 4)
    if abs(x) < 0.3 and abs(y) < 0.6:
        return (255, 255, 240, 255) if y < -0.3 and x * (1 if f == "west" else -1) < 0 else INK
    return pick(JADE, 4)


def curl_paint(cy, cz, r):
    """The curled S / omega motif carved on the brow."""
    def paint(f, p, u, v, w, hh):
        y, z = p[1] - cy, p[2] - cz
        rr, an = math.hypot(y, z) / r, math.atan2(y, z)
        if rr > 1:
            return CLEAR
        k = (rr * 1.9 - an / (2 * math.pi)) % 1
        return pick(GOLD, 3) if k < 0.5 else pick(CLAY, 1.4)
    return paint


H = "head"
m.cube(H, "skull", (-4.2, Y(-3.6), -10), (4.2, Y(5.2), 2), face_paint)
m.cube(H, "cheeks", (-5.2, Y(-3), -8.5), (5.2, Y(3.4), 0.5), face_paint)
m.cube(H, "nape", (-3.6, Y(-3), -1.5), (3.6, Y(3), 4), face_paint, rot=("x", -22.5))
m.cube(H, "brow", (-4.9, Y(3.4), -11.5), (4.9, Y(5.6), -5), solid(GOLD, 1.4, 3.2, 1, Y(3.4), Y(5.6)), rot=("x", 22.5))
m.cube(H, "bridge", (-2.6, Y(2.6), -17), (2.6, Y(5), -8), snout_paint, rot=("x", -22.5))
m.cube(H, "snout", (-3.4, Y(-0.6), -21), (3.4, Y(3.4), -9), snout_paint)
m.cube(H, "lip", (-2.9, Y(0.2), -23.4), (2.9, Y(4.4), -19), snout_paint, rot=("x", 22.5))
m.cube(H, "palate", (-2.8, Y(-1.1), -20.4), (2.8, Y(-0.4), -8), solid(CLAY, 1, 1))
for s, n in ((-1, "r"), (1, "l")):
    def X(a, b, s=s):
        return sorted((a * s, b * s))
    x0, x1 = X(1.5, 3.9)
    m.cube(H, "nostril", (x0, Y(2.6), -20.4), (x1, Y(4.8), -17.4), solid(CLAY, 2.4, 4.4, 1, Y(2.6), Y(4.8)))
    x0, x1 = X(4.4, 6.1)
    m.cube(H, "eye", (x0, Y(0.9), -10.4), (x1, Y(4.4), -6.9), eye_paint)
    x = 3.3 * s
    m.cube(H, "teeth", (x, Y(-2.2), -20), (x, Y(-0.4), -10), teeth_paint(Y(-2.2), 1.8, False))
    x0, x1 = X(2.7, 3.7)
    m.cube(H, "fang", (x0, Y(-5.2), -20.8), (x1, Y(0), -19.4), solid(IVORY, 2, 0.6, 1, Y(-5.2), Y(0)), rot=("x", -22.5))
    x = 5.45 * s
    m.cube(H, "brow_curl", (x, Y(1), -6), (x, Y(7), 0), curl_paint(Y(4), -3, 3))
    m.bone(f"ear_{n}", (4.4 * s, Y(2.4), -1), H, rot=(12, 28 * s, 0))
    x0, x1 = X(4.0, 5.0)
    m.cube(f"ear_{n}", "ear", (x0, Y(1.2), -2), (x1, Y(3.8), 4), solid(CLAY, 2, 4, 1, Y(1.2), Y(3.8)))
    x = 4.5 * s
    m.cube(f"ear_{n}", "ear_tip", (x, Y(-0.5), 1), (x, Y(5.5), 11), lock_paint(2, 1, 1, Y(2.5), 10, 3, GOLD, tongues=2))

m.bone("jaw", (0, Y(-2.2), -3), H)


def jaw_paint(f, p, u, v, w, hh):
    y = p[1] - Y0
    if f == "up":
        return pick(CLAY, 1)
    if y > -2.9:
        return pick(GOLD, 3)
    return pick(CREAM, 2 if y > -4 else 1)


m.cube("jaw", "jaw", (-3.1, Y(-4.8), -18.5), (3.1, Y(-2.3), -1), jaw_paint)
m.cube("jaw", "chin", (-2.5, Y(-4.9), -20), (2.5, Y(-1.8), -16.6), jaw_paint, rot=("x", 22.5))
m.cube("jaw", "hinge", (-4.7, Y(-4.4), -6), (4.7, Y(-1.4), 0.5), jaw_paint)
for s in (-1, 1):
    m.cube("jaw", "lower_teeth", (2.9 * s, Y(-2.5), -18), (2.9 * s, Y(-0.9), -8), teeth_paint(Y(-2.5), 1.6, True))
    x0, x1 = sorted((2.1 * s, 3.0 * s))
    m.cube("jaw", "lower_fang", (x0, Y(-3), -18.6), (x1, Y(0.4), -17.6), solid(IVORY, 0.6, 2, 1, Y(-3), Y(0.4)))
m.bone("tongue", (0, Y(-2.2), -7), "jaw")
m.cube("tongue", "tongue", (-1.6, Y(-2.6), -15), (1.6, Y(-1.8), -6), solid(FIRE, 0, 0))
m.cube("tongue", "tongue_tip", (-1.2, Y(-2.4), -18), (1.2, Y(-1.7), -14.6), solid(FIRE, 0.6, 0.6), rot=("x", -22.5))


# ---------------------------------------------------------------- pearl
def orb(name, bone, c, r):
    def paint(f, p, u, v, w, hh):
        x, y = (u + .5) / w - .5, (v + .5) / hh - .5
        d = math.hypot(x + .12, y + .12)
        return (255, 255, 246, 255) if d < .28 else (255, 240, 196, 255) if d < .5 else (255, 214, 140, 255)
    k = r * 0.72
    for q, (a, b, e) in enumerate(((r, k, k), (k, r, k), (k, k, r))):
        m.cube(bone, name, (c[0] - a, c[1] - b, c[2] - e), (c[0] + a, c[1] + b, c[2] + e), paint, glow=True)


PEARL = (0, Y(-4.4), -18.2)
m.bone("pearl", PEARL, H)
orb("pearl", "pearl", PEARL, 2.6)

# ---------------------------------------------------------------- chains: crest, mane, beard
CHAINS = {}


def chain(name, parent, start, lengths, axis, base, build, yaw=0, amp=5, lag=1.0, delay=0.13, phase=0.0):
    """base = absolute tilt of each link (degrees about X); the clips add waves and drag."""
    pos, par = list(start), parent
    for j, l in enumerate(lengths):
        b = f"{name}_{j + 1}"
        m.bone(b, pos, par)
        end = list(pos)
        end[axis] += l
        build(b, j, pos, end)
        pos, par = end, b
    CHAINS[name] = dict(n=len(lengths), base=base, yaw=yaw, amp=amp, lag=lag, delay=delay, phase=phase)


C0 = (0, Y(2.4), -21.2)
CL = [5.6, 5.4, 5.1, 4.8, 4.5, 4.3, 4.1, 4.0]


def crest_link(b, j, a, e):
    T = sum(CL)
    d = (a[1] - C0[1]) / T
    w, dz = 1.0 * (1 - d) + 0.2, 1.2 * (1 - d) + 0.2
    lo, hi = a[1] - 0.6, e[1] + (0.4 if j < 7 else -2)
    m.cube(b, "crest_core", (-w, lo, a[2] - dz), (w, hi, a[2] + dz), solid(FIRE, 0, 1.2, 1, C0[1], C0[1] + T))
    reach = 8
    P = crest_paint(C0[1], T, 6.6, 1.7)
    # Two planes in a narrow X keep the flame visible from the front.
    for turn in (-22.5, 22.5):
        m.cube(b, "crest_flame", (0.03 * j, a[1] - 1.5 * (j > 0), a[2] - reach), (0.03 * j, e[1], a[2] + reach), P, rot=("y", turn))


chain("crest", H, C0, CL, 1, [-34, -20, 4, 36, 66, 80, 62, 28], crest_link, amp=4, lag=0.5, delay=0.1)


def lock(ramp_, half, total, thick, seed):
    def build(b, j, a, e):
        d = (a[2] - build.z0) / total
        t = thick * (1 - d) + 0.25
        P = lock_paint(2, 1, build.z0, a[1], total, half, ramp_, tongues=5, seed=seed)
        x = a[0]
        if d < 0.7:
            m.cube(b, "strand", (x - t, a[1] - t * 1.3, a[2] - 0.5), (x + t, a[1] + t * 1.3, e[2] + 0.2),
                   lambda f, p, u, v, w, hh: pick(ramp_, 1.8 + 1.2 * ((v // 2) % 2) + d))
        m.cube(b, "lock", (x, a[1] - half, a[2]), (x, a[1] + half, e[2]), P)
    return build


def mane(name, start, lengths, base, half, thick, yaw=0, seed=0.0, **k):
    b = lock(JADE, half * 1.25, sum(lengths), thick * 0.72, seed)
    b.z0 = start[2]
    chain(name, H, start, lengths, 2, base, b, yaw=yaw, phase=seed, **k)


mane("mane_top", (0, Y(4.6), -2), [8, 8, 7, 6, 5], [-30, -14, 14, 10, -14], 5, 1.5, seed=0.1)
for s, n in ((-1, "r"), (1, "l")):
    mane(f"mane_mid_{n}", (3.4 * s, Y(2.4), 0), [8, 8, 7, 6], [-8, 10, 20, -4], 4.5, 1.3, yaw=20 * s, seed=0.35)
    mane(f"mane_low_{n}", (3.6 * s, Y(-1.2), 0.5), [7, 7, 6], [18, 30, 8], 3.6, 1.0, yaw=26 * s, seed=0.6)

b_ = lock(JADE, 3.2, 20, 0.9, 0.2)
b_.z0 = -16.5
chain("beard", "jaw", (0, Y(-4.4), -16.5), [7, 7, 6], 2, [66, 38, 4], b_, amp=7, phase=0.2)

# ---------------------------------------------------------------- legs
LEGB = []


def leg_paint(f, p, u, v, w, hh):
    zi, yi = int(math.floor(p[2] * 2)), int(math.floor(p[1] * 2))
    i = 3.4 if f in ("north", "east", "west") else 2.6
    if yi % 4 == 0 and (zi + yi // 4) % 3:
        i -= 0.8
    return pick(CLAY, i)


def leg(name, seg, s):
    d = girth(seg)
    k = 1.0 if name.startswith("front") else 0.88
    x, y, z = s * (d / 2 - 0.4), Y(-d * 0.12), (Z[seg] + Z[seg + 1]) / 2
    n = f"leg_{name}"
    u, l = 9.5 * k, 9 * k
    m.bone(n, (x, y, z), seg_name(seg))
    m.cube(n, "thigh", (x - 1.9 * k, y - u * 0.62, z - 2.5 * k), (x + 1.9 * k, y + 2 * k, z + 2.5 * k), leg_paint)
    m.cube(n, "upper", (x - 1.4 * k, y - u - 0.8, z - 1.7 * k), (x + 1.4 * k, y - u * 0.5, z + 1.7 * k), leg_paint)
    m.bone(f"{n}_shin", (x, y - u, z), n)
    m.cube(f"{n}_shin", "shin", (x - 1.15 * k, y - u - l, z - 1.35 * k), (x + 1.15 * k, y - u + 0.7, z + 1.35 * k), leg_paint)
    # Elbow tuft streams back in the same rhythm as the mane.
    m.cube(f"{n}_shin", "tuft", (x, y - u - 3, z + 0.6), (x, y - u + 3, z + 10.6),
           lock_paint(2, 1, z + 0.6, y - u, 10, 3, JADE, tongues=3))
    fy = y - u - l
    m.bone(f"{n}_foot", (x, fy, z), f"{n}_shin")
    m.cube(f"{n}_foot", "palm", (x - 1.7 * k, fy - 1.2, z - 2.4 * k), (x + 1.7 * k, fy + 1, z + 1.6 * k), solid(GOLD, 1, 3, 1, fy - 1.2, fy + 1))
    for q in (-1, 0, 1):                               # three claws
        t = m.bone(f"{n}_claw_{q + 2}", (x + q * 1.2 * k, fy, z - 1.8 * k), f"{n}_foot", rot=(-14, -24 * q, 0))
        cx = x + q * 1.2 * k
        m.cube(t, "toe", (cx - 0.65, fy - 1, z - 5.4 * k), (cx + 0.65, fy + 0.5, z - 1.4 * k), solid(GOLD, 1.4, 3.4, 1, fy - 1, fy + 0.5))
        m.cube(t, "claw", (cx - 0.4, fy - 1.2, z - 7.8 * k), (cx + 0.4, fy - 0.2, z - 5 * k), solid(IVORY, 2, 0.6, 2, z - 7.8 * k, z - 5 * k), rot=("x", -22.5))
    LEGB.append((n, seg, s, name.startswith("front")))


for part, seg in LEGS.items():
    for s, n in ((-1, "r"), (1, "l")):
        leg(f"{part}_{n}", seg, s)

# ---------------------------------------------------------------- roar effects
FX = []


def ribbon_paint(f, p, u, v, w, hh):
    d = (PEARL[2] - p[2]) / 40
    o = (p[1] - PEARL[1]) - 2.2 * math.sin(d * 8)
    k = (d * 4 + (0.5 if o > 0 else 0)) % 1
    reach = 3.6 * math.sin(math.pi * min(1, d * 0.9 + 0.08)) ** 0.7 * (0.5 + 0.5 * (1 - k))
    if abs(o) > reach or d > 0.99:
        return CLEAR
    return pick(FIRE, 3.4 - 3.2 * abs(o) / max(0.6, reach) - d * 0.8)


for q in range(6):
    b = m.bone(f"fx_ribbon_{q + 1}", PEARL, "pearl", rot=(0, 0, 0))
    FX.append(b)
    m.cube(b, "ribbon", (0, PEARL[1] - 6, PEARL[2] - 40), (0, PEARL[1] + 6, PEARL[2] - 1), ribbon_paint, glow=True)
    # A second blade at an angle, so no ribbon thins to a line when seen edge-on.
    m.cube(b, "ribbon_cross", (0, PEARL[1] - 6, PEARL[2] - 40), (0, PEARL[1] + 6, PEARL[2] - 1), ribbon_paint, rot=("z", 45), glow=True)


def ring_paint(f, p, u, v, w, hh):
    x, y = p[0], p[1] - PEARL[1]
    r, a = math.hypot(x, y), math.atan2(y, x) / (2 * math.pi) * 12
    out = 14 + 4.5 * (1 - (a % 1)) ** 1.3
    if r > out or r < 12:
        return CLEAR
    return pick(FIRE, 3.4 - (r - 12) / (out - 12 + .01) * 2.6)


m.bone("fx_ring", PEARL, "pearl")
m.cube("fx_ring", "ring", (-19, PEARL[1] - 19, PEARL[2]), (19, PEARL[1] + 19, PEARL[2]), ring_paint, glow=True)
m.bone("fx_halo", PEARL, "pearl")


def halo_paint(f, p, u, v, w, hh):
    x, y = (u + .5) / w * 2 - 1, (v + .5) / hh * 2 - 1
    r, a = math.hypot(x, y), math.atan2(y, x) / (2 * math.pi) * 8
    out = 0.45 + 0.55 * abs(a % 1 - 0.5) * 2
    return CLEAR if r > out else pick(FIRE, 3.3 - 2.4 * r / out)


for ax in range(3):
    lo, hi = [c - 6 for c in PEARL], [c + 6 for c in PEARL]
    lo[ax] = hi[ax] = PEARL[ax]
    m.cube("fx_halo", "halo", lo, hi, halo_paint, glow=True)
SPARKS = []
for q in range(10):
    b = m.bone(f"fx_spark_{q + 1}", PEARL, "root")
    r = 0.45 + 0.35 * h("s", q)
    m.cube(b, "spark", [c - r for c in PEARL], [c + r for c in PEARL], lambda *a: FIRE[2], glow=True, rot=("z", 45))
    SPARKS.append(b)


# ---------------------------------------------------------------- pose solver
def rx(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def euler(r):
    """Angles for the bone order Z * Y * X."""
    return tuple(math.degrees(v) for v in (math.atan2(r[2, 1], r[2, 2]), math.asin(max(-1, min(1, -r[2, 0]))), math.atan2(r[1, 0], r[0, 0])))


def smooth(a, b, x):
    x = max(0, min(1, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def lerp_keys(keys, t):
    """Eased interpolation between (time, value) keys; values are numbers or lists."""
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            k = smooth(t0, t1, t)
            return [x + (y - x) * k for x, y in zip(a, b)] if isinstance(a, (list, tuple)) else a + (b - a) * k
    return keys[-1][1]


PER_WAVE = 8.6                    # segments in one S-curve
CENTRE = np.array([0.0, 0.0, 0.0])  # filled in once the height is known


def solve(q):
    """q: phase (turns), swing, neck pitches, head pitch/yaw, bend, sway -> local bone angles."""
    fr = []
    for i in range(N):
        w = smooth(0.5, q.get("stiff", 6.8), i)
        a = q["swing"] * (1 - 0.22 * i / N)
        wave_ = a * math.sin(2 * math.pi * (i / PER_WAVE - q["phase"]) + 0.6)
        neck = np.interp(i, range(len(q["neck"])), q["neck"])
        pitch = w * wave_ + (1 - w) * neck
        yaw = np.interp(i, (0, 3, 12, 22, N), q["bend"]) + q["sway"] * smooth(0, 6, i) * math.sin(2 * math.pi * (i / 19 - q["phase"]))
        fr.append(ry(yaw) @ rx(pitch))
    pts = [np.zeros(3)]
    for i in range(N):
        pts.append(pts[-1] + fr[i] @ np.array([0, 0, LEN[i]]))
    pts = np.array(pts)
    centre = pts[CHEST - 1:].mean(0)
    out = {"root": pts[CHEST] - centre + CENTRE + np.array(q.get("move", (0, 0, 0)))}
    for i in range(N):
        ref = np.eye(3) if i == CHEST else fr[i - 1] if i > CHEST else fr[i + 1]
        out[seg_name(i)] = euler(ref.T @ fr[i])
    head = ry(q["head"][1]) @ rx(q["head"][0])
    out["head"] = euler(fr[0].T @ head)
    for n, seg, s, front in LEGB:
        up, shin, foot = q["leg"](front, s)
        body = np.array(fr[seg])
        yaw = math.degrees(math.atan2(body[0, 2], body[2, 2]))
        own = math.degrees(math.atan2(body[2, 1], body[1, 1]))
        out[n] = euler(body.T @ ry(yaw + 10 * s * -1) @ rx(up + own * 0.3))
        out[f"{n}_shin"], out[f"{n}_foot"] = (shin, 0, 0), (foot, 0, 0)
    for name, c in CHAINS.items():
        prev = 0
        for j in range(c["n"]):
            g = c["base"][j] * q.get("flat", 1) + q.get("lift", 0) * (j + 1) / c["n"]
            g += c["amp"] * q["flow"] * (0.6 + 0.35 * j) * math.sin(2 * math.pi * (q["beat"] - j * c["delay"] - c["phase"]))
            g += c["lag"] * q["drag"](j)
            out[f"{name}_{j + 1}"] = (g - prev, c["yaw"] if j == 0 else 0, 0)
            prev = g
    out["jaw"] = (-q["jaw"], 0, 0)
    out["tongue"] = (q.get("tongue", 0), 0, 0)
    for s, n in ((-1, "r"), (1, "l")):
        out[f"ear_{n}"] = (12 + 6 * math.sin(2 * math.pi * q["beat"]) * q["flow"], (28 + q.get("ear", 0)) * s, 0)
    return out


NECK = [14, 50, 74, 72, 44, 6, -30]
BEND = [-8, 14, 58, 52, 30]


def idle(t, T=6.0):
    k = t / T
    s = lambda a, c=1: math.sin(2 * math.pi * (c * k - a))
    return dict(phase=k, swing=78, neck=[v + 5 * s(0.1 + 0.05 * i) for i, v in enumerate(NECK)], bend=BEND, sway=9,
                head=(4 + 4 * s(0.2), -14 + 5 * s(0.45)), jaw=25 + 3 * s(0.1, 2), tongue=5 * s(0.3, 2), flow=1.0, beat=2 * k,
                drag=lambda j: 0, move=(0, 1.5 * s(0), 0),
                leg=lambda front, side: ((34 if front else -26) + 7 * s(0.15 * (side + 1) + (0 if front else .4)),
                                         (-58 if front else 62) + 8 * s(0.2 + 0.15 * side), (34 if front else -20) + 8 * s(0.4 + 0.1 * side)))


def fly(t, T=1.8):
    k = t / T
    s = lambda a, c=1: math.sin(2 * math.pi * (c * k - a))

    def legs(front, side):
        a = 0.25 * (side + 1) + (0 if front else 0.35)
        return (-12 if front else -34) + 34 * s(a), (-34 if front else 40) + 24 * s(a + 0.2), -20 + 26 * s(a + 0.35)
    return dict(phase=k, swing=82, neck=[v + 7 * s(0.1 + 0.06 * i) for i, v in enumerate([4, 22, 34, 30, 14, 0, -10])],
                bend=[0, 4, 14, 12, 6], sway=11, head=(-2 + 5 * s(0.25), 3 * s(0.5)), jaw=19 + 4 * s(0.2), tongue=4 * s(0.4),
                flow=1.7, beat=k, drag=lambda j: 0, flat=0.75, lift=-4, stiff=6, move=(0, 2.5 * s(0.1), 0), leg=legs)


ROAR = 3.4
HIT = 1.15
HEAD_P = [(0, 1.0), (0.75, -26), (1.0, -30), (HIT, 24), (1.3, 32), (2.0, 26), (2.7, -2), (ROAR, 1.0)]


def roar(t):
    base = idle(0)
    h0 = lerp_keys([(0, base["head"][0])] + HEAD_P[1:-1] + [(ROAR, base["head"][0])], t)
    past = lambda d: lerp_keys([(0, base["head"][0])] + HEAD_P[1:-1] + [(ROAR, base["head"][0])], max(0, t - d))
    n0 = base["neck"]
    coil = [-20, 40, 92, 104, 72, 20, -20]
    rear = [44, 74, 84, 74, 50, 14, -20]
    neck = lerp_keys([(0, n0), (0.8, coil), (1.0, coil), (1.2, rear), (2.0, rear), (2.8, n0), (ROAR, n0)], t)
    shake = smooth(HIT, HIT + .1, t) * (1 - smooth(1.8, 2.2, t))
    j0 = base["jaw"]
    lg = base["leg"]
    spread = lerp_keys([(0, 0), (0.9, -0.7), (1.0, -0.7), (1.25, 1), (2.0, 0.85), (2.9, 0), (ROAR, 0)], t)
    tuck = lambda front, side: tuple(a + spread * b for a, b in zip(lg(front, side), (34, 26, -20) if front else (-24, -26, 14)))
    burst = lerp_keys([(0, 1), (0.9, 0.5), (HIT, 1.2), (1.5, 2.4), (2.2, 1.6), (3.0, 1), (ROAR, 1)], t)
    return dict(phase=lerp_keys([(0, 0), (1.0, 0.12), (2.1, 0.82), (ROAR, 1.0)], t), swing=lerp_keys([(0, 78), (0.95, 88), (1.5, 68), (2.6, 78), (ROAR, 78)], t),
                neck=neck, bend=BEND, sway=9, head=(h0 + shake * 1.8 * math.sin(t * 42), base["head"][1] * lerp_keys([(0, 1), (0.9, 0.4), (2.2, 0.4), (3.0, 1), (ROAR, 1)], t)),
                jaw=lerp_keys([(0, j0), (0.7, 11), (1.0, 9), (HIT + .02, 48), (1.35, 52), (1.95, 46), (2.6, 21), (ROAR, j0)], t) + shake * 2 * math.sin(t * 37),
                tongue=base["tongue"] + 14 * shake, flow=burst, beat=lerp_keys([(0, 0), (1.0, 0.4), (2.2, 2.0), (ROAR, 3.0)], t),
                drag=lambda j: 0.75 * (past(0.05 * (j + 1)) - h0), ear=18 * shake, lift=lerp_keys([(0, 0), (1.0, 0), (1.3, 12), (2.0, 10), (2.8, 0), (ROAR, 0)], t),
                move=lerp_keys([(0, base["move"]), (0.9, (0, -4, 5)), (1.0, (0, -4, 5)), (1.25, (0, 6, -7)), (2.0, (0, 5, -5)), (2.9, base["move"]), (ROAR, base["move"])], t), leg=tuck)


# ---------------------------------------------------------------- clips
CENTRE = np.array([22.0, 37.0, 62.0])
rest = solve(idle(0))
PIVOT = np.array([0, Y0, Z[CHEST]])
for name, v in rest.items():
    if name != "root":
        m.bones[name]["rotation"] = [round(a, 3) for a in v]


def bake(fn, times, step="catmullrom"):
    tracks = {}
    for t in times:
        for name, v in solve(fn(t)).items():
            if name == "root":
                tracks.setdefault("root", {}).setdefault("position", []).append((t, tuple(v - PIVOT), step))
            else:
                r = m.bones[name]["rotation"]
                d = [((a - b + 180) % 360) - 180 for a, b in zip(v, r)]
                tracks.setdefault(name, {}).setdefault("rotation", []).append((t, tuple(d), step))
    return tracks


HIDE = {b: {"scale": [(0, (0, 0, 0), "linear")]} for b in FX + SPARKS + ["fx_ring", "fx_halo"]}


def looped(fn, T, n):
    tr = bake(fn, [T * i / n for i in range(n + 1)])
    tr["pearl"] = {"scale": [(T * i / 4, (1 + .07 * (i % 2),) * 3) for i in range(5)]}
    return {**tr, **HIDE}


m.clip("idle", 6.0, "loop", looped(idle, 6.0, 16))
m.clip("fly", 1.8, "loop", looped(fly, 1.8, 10))

times = [0, .2, .4, .6, .75, .9, 1.0, 1.05, 1.1, 1.15, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.05, 2.2, 2.4, 2.6, 2.8, 3.0, 3.2, ROAR]
tr = bake(roar, times)
s3 = lambda *k: [(t, (v,) * 3 if not isinstance(v, tuple) else v, "linear") for t, v in k]
tr["pearl"] = {"scale": s3((0, 1), (.7, .8), (1.0, .66), (1.12, 1.0), (1.2, 1.75), (1.35, 1.5), (1.5, 1.65), (1.95, 1.4), (2.5, .94), (2.8, 1.03), (ROAR, 1))}
for q, b in enumerate(FX):
    a, e = 60 * q, 1.12 + 0.03 * (q % 3)
    tr[b] = {"scale": s3((0, 0), (e, 0), (e + .16, (.9, .9, .75)), (e + .5, (1, 1, 1)), (e + .8, (.8, .55, 1.05)), (e + 1.02, 0), (ROAR, 0)),
             # X opens the cone, Z spins the fan around the breath axis
             "rotation": [(t, (r_, 0, a + sp), "linear")
                          for t, r_, sp in ((0, 8, 0), (e, 8, 0), (e + .16, 24, 25), (e + .5, 32, 70), (e + 1.02, 44, 120), (ROAR, 44, 120))]}
tr["fx_ring"] = {"scale": s3((0, 0), (1.13, 0), (1.17, .2), (1.35, .8), (1.6, 1.1), (1.78, 0), (ROAR, 0)),
                 "position": s3((0, (0, 0, 0)), (1.13, (0, 0, 0)), (1.6, (0, 0, -12)), (ROAR, (0, 0, -12))),
                 "rotation": s3((0, (0, 0, 0)), (1.13, (0, 0, 0)), (1.78, (0, 0, 60)), (ROAR, (0, 0, 60)))}
tr["fx_halo"] = {"scale": s3((0, 0), (.6, 0), (1.0, .55), (1.12, .4), (1.22, 1.7), (1.4, 1.25), (1.6, 1.45), (1.9, 1.05), (2.3, 0), (ROAR, 0)),
                 "rotation": s3((0, (0, 0, 0)), (ROAR, (0, 0, 200)))}


# Sparks live under `root`; start them where the mouth is at the strike.
def mouth(t):
    q = solve(roar(t))
    M, o = np.eye(3), q["root"]
    mz = lambda e: (lambda c, s: np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]))(math.cos(math.radians(e)), math.sin(math.radians(e)))
    R = lambda e: mz(e[2]) @ ry(e[1]) @ rx(e[0])
    M = R(q[seg_name(CHEST)])
    # the neck hangs off the chest joint, each link pivoting at its rear end
    p = np.array(o)
    for i in range(CHEST - 1, -1, -1):
        M = M @ R(q[seg_name(i)])
        p = p + M @ np.array([0, 0, -LEN[i]])
    M = M @ R(q["head"])
    return p + M @ (np.array(PEARL) - np.array([0, Y0, 0])), M, o


p0, M0, _ = mouth(1.2)
for q, b in enumerate(SPARKS):
    a = 2 * math.pi * (q / 10 + 0.05 * h("a", q))
    spread_, reach = 10 + 16 * h("r", q), 26 + 26 * h("d", q)
    e = 1.16 + 0.12 * h("t", q)
    keys = []
    for f_ in (0, .25, .5, .75, 1):
        t = e + f_ * (0.9 + 0.35 * h("l", q))
        out = 1 - (1 - f_) ** 2.2
        w = p0 + M0 @ np.array([spread_ * out * math.cos(a), spread_ * out * math.sin(a), -reach * out]) + np.array([0, 7 * f_ * f_, 0])
        root = np.array([np.interp(t, [k[0] for k in tr["root"]["position"]], [k[1][n] for k in tr["root"]["position"]]) for n in range(3)])
        keys.append((t, tuple(w - np.array(PEARL) - root), "linear"))
    tr[b] = {"position": keys, "scale": s3((0, 0), (e - .01, 0), (e + .06, 1.5), (keys[3][0], .9), (keys[4][0], 0), (ROAR, 0))}
m.clip("roar", ROAR, "once", tr)
if __name__ == "__main__":
    m.save(HERE.parent / "models" / "rong_ly.bbmodel")

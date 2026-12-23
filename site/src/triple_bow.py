"""Storm Eagle bow: the wings are the limbs, and the beak opens to loose three arrows.

    python3 -B triple_bow.py          # writes ../models/triple_bow.bbmodel

The bow stands in the YZ plane and shoots north (-Z). Limb bend, string and arrows are solved
together in that plane for every key, so the string always meets the limb tips and the nock.
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402
from model_kit import Kit  # noqa: E402

GOLD = ramp("74411a", "ad7022", "dda038", "fccb58", "ffeea6")
PLUME = ramp("2a3380", "364fae", "4a7cd6", "78b0ee", "b4dcfa", "eefaff")
ICE = ramp("8296cc", "b0c4e8", "d6e4f6", "eef5fd")
SILK = ramp("7c1230", "b81d3c", "e63a4a", "ff7a68")
HIDE = ramp("331c22", "50302f", "744838", "976547")
BOLT = ramp("1c9fe6", "57d8ff", "b4f3ff", "ffffff")

LIFT = 4                      # hover height, added to every y below
NOCK_Y = 26
FAN = 10.5                    # degrees between neighbouring arrows
PULL = 15.0                   # draw length
SHAFT = 33.0                  # arrow length
sin, cos, pi = math.sin, math.cos, math.pi

m = Kit("triple_bow")


def nth(word, k):
    """arrow, arrow2, arrow3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


def bone(name, pivot, parent=None, rot=(0, 0, 0)):
    return m.bone(name, (pivot[0], pivot[1] + LIFT, pivot[2]), parent, rot)


def cube(owner, name, lo, hi, paint, rot=None, origin=None, glow=False, skip=()):
    up = lambda q: (q[0], q[1] + LIFT, q[2])
    for i in range(3):
        if lo[i] == hi[i]:      # a cutout: a hair of thickness keeps its two sides from flickering
            lo, hi = ([v + e * (n == i) for n, v in enumerate(q)] for q, e in ((lo, -.02), (hi, .02)))
            skip = [("east", "west"), ("up", "down"), ("north", "south")]
            skip = [f for n in range(3) if n != i for f in skip[n]]
            break
    m.cube(owner, name, up(lo), up(hi), lambda f, p, *a: paint(f, (p[0], p[1] - LIFT, p[2]), *a),
           rot, up(origin) if origin else None, glow, skip)


# ---------------------------------------------------------------- paint
def metal(base=2, r=GOLD):
    """Lit edge, darker foot, a few long scratches."""
    def paint(f, p, u, v, w, hh):
        i = base + {"up": 1, "down": -1}.get(f, 0)
        if min(w, hh) > 2:
            if v == 0 or (u == 0 and f != "down"): i += 1
            elif v == hh - 1 or u == w - 1: i -= 1
            elif h("scratch", f, (u + v) // 3, round(p[1] + p[2])) > .84: i += 1
        return pick(r, i)
    return paint


def scales(r, base, step=2.0):
    """Overlapping short feathers, pointing back."""
    def paint(f, p, u, v, w, hh):
        a = p[2] if f in ("east", "west", "up", "down") else p[0]
        b = p[0] if f in ("up", "down") else p[1]
        row = math.floor(a / step)
        x = (b / step + row * .5) % 1
        edge = (a / step) % 1 > .72 - .5 * abs(x - .5)
        return pick(r, base - (1 if edge else 0) + (1 if .3 < x < .7 and not edge else 0) - (f == "down"))
    return paint


def leather(f, p, u, v, w, hh):
    band = (p[1] * 1.0 + (p[2] if f in ("east", "west") else p[0]) * .5) % 2
    return pick(HIDE, 0 if band < .5 else 2 if band < 1.5 else 1) if band < 1.5 or f != "north" else pick(HIDE, 3)


def feather(base, tip, d, z0, half, lo=0, hi=5, seed=""):
    """Vane from y=base to y=tip centred on z0: dark root, pale tip, slanted barbs, split edge."""
    length = abs(tip - base)

    def paint(f, p, u, v, w, hh):
        a, s = d * (p[1] - base), p[2] - z0
        t = a / length
        wide = half * min(1, .45 + 2.4 * t) * (1 if t < .55 else max(0, 1 - ((t - .55) / .45) ** 1.7))
        lean = s + half * .35 * max(0, t - .5) * 2     # the tip hooks forward
        if abs(lean) > wide + .12: return CLEAR
        barb = math.floor((a - abs(s) * 1.1) / 1.5)
        if abs(lean) > half * .5 and t > .3 and h(seed, barb, lean > 0) > .86: return CLEAR
        i = lo + (hi - lo) * max(0, (a - abs(s) * 1.1) / length) ** 1.6 - (.5 if lean > 0 else 0)
        if abs(lean) < .3 and t < .85: i += 1
        return pick(PLUME, max(lo, min(hi, i)))
    return paint


def bolt_line(axis, amp, period, seed=0, thick=.5):
    """Zigzag of light on a plane that runs along y."""
    def paint(f, p, u, v, w, hh):
        x = (p[1] / period + seed) % 1
        off = p[axis[0]] - axis[1] - amp * (4 * abs(x - .5) - 1)
        return pick(BOLT, 2 if abs(off) < thick * .5 else 1) if abs(off) < thick else CLEAR
    return paint


def flat(i, r=BOLT):
    return lambda *_: r[i]


# ---------------------------------------------------------------- limbs
class Limb:
    """d = +1 upper, -1 lower. `lean` holds each segment's forward angle from the vertical."""

    def __init__(s, tag, d, root, lengths, lean):
        s.tag, s.d, s.root, s.lengths, s.lean = tag, d, root, lengths, lean
        s.names = [nth(f"{tag}_limb", i) for i in range(3)]
        s.joints = [root[0] + d * sum(lengths[:i]) for i in range(4)]     # unrotated heights

    def solve(s, bend):
        """Tip (y, z) and the segments' forward angles for a bend in degrees."""
        y, z = s.root
        total, angles = 0, []
        for a, n, k in zip(s.lean, s.lengths, (.7, 1, 1.25)):
            total += bend * k
            angles.append(a - total)
            y += s.d * n * cos(math.radians(angles[-1])); z -= n * sin(math.radians(angles[-1]))
        return (y, z), angles

    def keys(s, bend):
        """Extra rotation about X for each limb bone."""
        return [s.d * bend * k for k in (.7, 1, 1.25)]


UP = Limb("upper", 1, (31.5, 1.4), (5.5, 5.8, 5.2), (24, -12, -48))
LOW = Limb("lower", -1, (13.5, .6), (4.5, 4.5, 4.2), (24, -16, -56))


def rest_nock():
    (y1, z1), (y0, z0) = UP.solve(0)[0], LOW.solve(0)[0]
    return z0 + (z1 - z0) * (NOCK_Y - y0) / (y1 - y0)


BRACE = rest_nock()
STRING = sum(math.dist(l.solve(0)[0], (NOCK_Y, BRACE)) for l in (UP, LOW))


def bend_for(z):
    """Limb bend that keeps the string length while the nock is at depth z."""
    lo, hi = 0, 45
    for _ in range(40):
        mid = (lo + hi) / 2
        long = sum(math.dist(l.solve(mid)[0], (NOCK_Y, z)) for l in (UP, LOW))
        lo, hi = (mid, hi) if long > STRING else (lo, mid)
    return lo


def string_pose(limb, bend, z):
    """World angle about X and length of the string half between a limb tip and the nock."""
    tip, angles = limb.solve(bend)
    vy, vz = NOCK_Y - tip[0], z - tip[1]
    world = math.degrees(math.atan2(-limb.d * vz, -limb.d * vy))
    return world + limb.d * angles[-1], math.hypot(vy, vz)     # relative to the last limb bone


# ---------------------------------------------------------------- build: riser and head
bone("bow", (0, NOCK_Y, 0))
bone("grip", (0, 17, .2), "bow", (-7, 0, 0))
cube("grip", "grip", (-1.25, 13.2, -1.25), (1.25, 20, 1.75), leather)
cube("grip", "grip_swell", (-1, 15, 1), (1, 18.5, 2.5), leather)
cube("grip", "collar", (-1.75, 18.75, -1.75), (1.75, 20.25, 2.25), metal(3))
cube("grip", "pommel", (-1.75, 12.5, -1.75), (1.75, 14, 2.25), metal(3))
cube("grip", "spur", (-.5, 17.5, -4), (.5, 19, -1), metal(2), ("x", -22.5), (0, 18.5, -1.5))

bone("body", (0, 21, 1), "bow")
cube("body", "sill", (-2.5, 19.5, -1.5), (2.5, 21.5, 3), metal(2))
for x, side in ((1, "left"), (-1, "right")):
    lo, hi = sorted((x * 1.75, x * 2.75))
    cube("body", f"cheek_{side}", (lo, 20.5, -.5), (hi, 31.5, 3.25), scales(ICE, 2))
    lo, hi = sorted((x * 2, x * 3.25))
    cube("body", f"hinge_{side}", (lo, 20.5, -1.5), (hi, 23.5, 1.5), metal(3), ("x", 45), (0, 22, 0))
    cube("body", f"hinge_gem_{side}", *zip(*(sorted((x * 3.25, x * 3.75)), (21.5, 22.5), (-.5, .5))), flat(2), ("x", 45), (0, 22, 0), glow=True)
cube("body", "nape", (-2.25, 30.5, -1), (2.25, 34, 3.5), scales(PLUME, 2))
for x, side in ((1, "left"), (-1, "right")):
    bone(f"{side}_neck", (x * 2.7, 26, 1.5), "body", (0, x * 20, 0))
    for i, (y, n, a) in enumerate(((31, 6.5, 62), (28.5, 6.5, 80), (26, 5.5, 98), (23.5, 4.5, 116))):
        # Feathers are painted along y, so a neck feather lies back by a bone, not by its cube.
        b, px = bone(nth(f"{side}_neck_feather", i), (x * 2.75, y, 0), f"{side}_neck", (a, 0, 0)), x * (2.85 + .12 * i)
        cube(b, b, (px, y - .5, -1.5), (px, y + n, 1.5), feather(y - .5, y + n, 1, 0, 1.5, 3, 5, f"r{i}"))

NOD = 8                       # at rest the head bows and the beak nearly shuts
bone("head", (0, 30.5, 1.5), "bow", (-NOD, 0, 0))
cube("head", "skull", (-3, 30, -5), (3, 35.5, 3), scales(ICE, 3))
cube("head", "crown", (-2.5, 34, -4.5), (2.5, 36.5, 2), scales(ICE, 2), ("x", 22.5), (0, 35, -1.5))
cube("head", "cere", (-2.5, 30, -6.5), (2.5, 34, -4.5), metal(3))
cube("head", "beak", (-2, 30, -9), (2, 33.5, -6), metal(3))
cube("head", "beak_ridge", (-1.5, 32, -8.75), (1.5, 34, -5), metal(4), ("x", -22.5), (0, 34, -6))
cube("head", "beak_hook", (-1.5, 28.5, -10.5), (1.5, 32.5, -8.25), metal(3), ("x", 22.5), (0, 32, -9))
cube("head", "beak_tip", (-1, 27, -10.25), (1, 29, -8.75), metal(2), ("x", 45), (0, 29, -9.5))
for x, side in ((1, "left"), (-1, "right")):
    lo, hi = sorted((x * 2, x * 3.75))
    cube("head", f"brow_{side}", (lo, 34, -6.5), (hi, 35.25, .5), metal(3), ("x", -22.5), (0, 34.75, -3))
    lo, hi = sorted((x * 2.9, x * 3.15))
    cube("head", f"eye_ring_{side}", (lo, 31.25, -4.5), (hi, 34, -1), flat(0, PLUME))
    lo, hi = sorted((x * 3, x * 3.3))
    cube("head", f"eye_{side}", (lo, 32, -4), (hi, 33.5, -2), lambda f, p, u, v, w, hh: BOLT[3 if v < 1 else 1], glow=True)
    bone(f"{side}_crest", (x * 1.6, 35, 0), "head", (0, 0, -x * 16))
    for i, (n, a, z) in enumerate(((6.5, 22, -2), (8.5, 38, 0), (8, 54, 1.5))):
        b = bone(nth(f"{side}_crest_feather", i), (x * 1.6, 35, z), f"{side}_crest", (a, 0, 0))
        cube(b, b, (x * (1.6 + .1 * i), 34.5, z - 1.5), (x * (1.6 + .1 * i), 34.5 + n, z + 1.5), feather(34.5, 34.5 + n, 1, z, 1.5, 3, 5, f"c{i}"))

JAW_SHUT = 24
bone("jaw", (0, 21.5, .5), "bow", (JAW_SHUT, 0, 0))
cube("jaw", "jaw", (-1.5, 20.25, -7), (1.5, 21.75, 1), metal(2))
cube("jaw", "chin", (-2, 19.5, -4), (2, 21.75, 1.5), scales(ICE, 2))
cube("jaw", "jaw_tip", (-1, 20.5, -9), (1, 21.75, -6.5), metal(3), ("x", 22.5), (0, 21.5, -7))
cube("jaw", "tongue", (-.75, 21.75, -5.5), (.75, 22.25, 0), flat(0), glow=True)
cube("jaw", "beard", (0, 16.5, -5.5), (0, 20.75, -.5), lambda f, p, u, v, w, hh:
     pick(PLUME, 5 - (20.75 - p[1]) * .7) if 20.75 - p[1] < 4.2 - 1.6 * abs((p[2] / 1.7) % 1 - .5) * 2 - (p[2] + 5.5) * .2 else CLEAR)

bone("core", (0, 26, -1.5), "bow")
cube("core", "core", (-1.25, 24.75, -2.75), (1.25, 27.25, -.25), flat(2), ("x", 45), glow=True)
cube("core", "core_heart", (-1.5, 25.5, -2), (1.5, 26.5, -1), flat(3), glow=True)
star = lambda ax: lambda f, p, u, v, w, hh: (BOLT[1] if abs(p[1] - 26) * abs(p[ax] - (0 if ax == 0 else -1.5)) < .8 else CLEAR)
cube("core", "core_star", (0, 22.5, -5), (0, 29.5, 2), star(2), glow=True)

# ---------------------------------------------------------------- build: wings, string, ribbon
# Per limb bone: (offset along it, length, half width, forward angle from the vertical at rest)
WING = {
    "upper": (((.4, 6.5, 1.5, 82), (2.2, 8, 1.75, 75), (4, 9.5, 1.75, 68)),
              ((.5, 11, 1.75, 62), (2.4, 13, 2, 55), (4.3, 13.5, 2, 48)),
              ((.7, 10, 1.75, 38), (2.4, 7, 1.5, 26), (4, 4.5, 1.25, 11))),
    "lower": (((.5, 5.5, 1.5, 78), (2.1, 7, 1.5, 70), (3.6, 8, 1.75, 63)),
              ((.7, 10, 1.75, 57), (2.2, 10, 1.75, 49), (3.8, 7.5, 1.5, 39)),
              ((.7, 5.5, 1.5, 28), (2.2, 3.5, 1.25, 12))),
}
fans = []
for limb in (UP, LOW):
    d, parent, before = limb.d, "bow", 0
    for i, name in enumerate(limb.names):
        y0, n, z = limb.joints[i], limb.lengths[i], limb.root[1]
        bone(name, (0, y0, z), parent, (-d * (limb.lean[i] - before), 0, 0))
        parent, before = name, limb.lean[i]
        hw, hd = (1.5, 1.25, 1)[i], (2, 1.75, 1.25)[i]
        span = lambda a, b: sorted((y0 + d * a, y0 + d * b))
        a, b = span(-.75, n + (.5 if i < 2 else 0))
        cube(name, f"{name}_bar", (-hw, a, z - hd), (hw, b, z + hd), metal(2))
        a, b = span(n - 1.25, n + .25)
        cube(name, f"{name}_band", (-hw - .5, a, z - hd - .5), (hw + .5, b, z + hd + .5), metal(3))
        a, b = span(0, n - 1.25)
        for x in (1, -1):
            cube(name, f"{name}_vein", (x * (hw + .03), a, z - 1), (x * (hw + .03), b, z + 1), bolt_line((2, z), .45, 3, .2 * i, .3), glow=True)
        for x, side in ((1, "left"), (-1, "right")):
            fan = bone(nth(f"{limb.tag}_{side}_wing", i), (x * hw, y0 + d * n / 2, z), name, (0, -x * 20, -x * d * 7))
            fans.append((fan, d, i))
            for j, (at, size, half, angle) in enumerate(WING[limb.tag][i]):
                base, zc, px = y0 + d * at, z - .5, x * (hw + .12 + .22 * j)
                a, b = sorted((base, base + d * size))
                q = bone(nth(f"{fan}_feather", j), (px, base, zc), fan, (-d * (angle - limb.lean[i]), 0, 0))
                cube(q, q, (px, a, zc - half), (px, b, zc + half), feather(base, base + d * size, d, zc, half, 0, 5, f"{limb.tag}_limb_{i + 1}{j}"))
                # A short pale covert on top hides the root and gives the wing a second row.
                short, px = size * .42, px + x * .14
                a, b = sorted((base - d * .5, base + d * short))
                cube(q, f"{q}_covert", (px, a, zc - 1.25), (px, b, zc + 1.25), feather(base - d * .5, base + d * short, d, zc, 1.25, 4, 5, f"{limb.tag}_limb_{i + 1}{j}c"))
    # Horn that holds the string.
    y0, z = limb.joints[3], limb.root[1]
    a, b = sorted((y0 - d * .5, y0 + d * 2.5))
    cube(parent, f"{limb.tag}_horn", (-.75, a, z - .75), (.75, b, z + .75), metal(3), ("x", -d * 45), (0, y0, z))
    rest, size = string_pose(limb, 0, BRACE)
    limb.string, limb.rest, limb.size = f"{limb.tag}_string", rest, size
    bone(limb.string, (0, y0, z), parent, (rest, 0, 0))
    a, b = sorted((y0, y0 - d * size))
    cube(limb.string, limb.string, (-.25, a, z - .25), (.25, b, z + .25), lambda f, p, u, v, w, hh: BOLT[1 if int(p[1]) % 4 == 0 else 2], glow=True)

# A silk ribbon knotted on the left of the grip only; it trails behind.
RIBBON = []
cube("grip", "knot", (1, 12.25, .75), (3, 14.25, 2.75), metal(2, SILK), ("x", 45))


def silk(top, n, end, seed):
    def paint(f, p, u, v, w, hh):
        a, s = top - p[1], p[2] - 1.75
        if end and a > n - 2.5 + 2.2 * abs(s): return CLEAR
        return pick(SILK, 1.5 + 1.2 * sin(a * .9 + s * 1.3 + seed) + (.6 if abs(s) > 1 else 0))
    return paint


for tag, x, size, angles in (("long", 2.4, 5, (-62, 26, 22)), ("short", 2.8, 4, (-28, 14, -16))):
    parent = "grip"
    for i, turn in enumerate(angles):
        y = 13.25 - i * size
        parent = bone(nth(f"{tag}_ribbon", i), (x, y, 1.75), parent, (turn, 0, 6 if i == 0 else 0))
        cube(parent, parent, (x, y - size - .25, .5), (x, y, 3), silk(y, size + .25, i == 2, i * 4.5 + x))
        RIBBON.append((parent, i, 0 if tag == "long" else .5))

# ---------------------------------------------------------------- build: arrows and effects
AIMS = (0, FAN, -FAN)
Z = BRACE


def along(z):
    return Z - z          # distance from the nock


def vane(f, p, u, v, w, hh, ax):
    a, s = along(p[2]), abs(p[ax] - (NOCK_Y if ax else 0))
    if s > 2 or a - s * .9 < .6 or a + s * .8 > 7: return CLEAR
    return pick(PLUME, 5 - s * 1.2 + (h("vane", math.floor((a - s * .9) / 1.5)) - .5) * 1.4)


def glint(a, b):
    """Four thin rays."""
    return BOLT[2 if a + b < 1.6 else 1] if min(a, b) < .3 or a + b < 1.1 else CLEAR


def tip_shape(ax):
    def paint(f, p, u, v, w, hh):
        a, s = SHAFT - along(p[2]), abs(p[ax] - (NOCK_Y if ax else 0))
        edge = a * .42 + .1 if a < 4.6 else 2.1       # long point, swept barbs
        if s > edge or (a > 4 and .5 < s < (a - 4) * 1.1): return CLEAR
        return BOLT[3 if s < .5 else 1 if s > edge - .55 else 2]
    return paint


def streak(ax):
    def paint(f, p, u, v, w, hh):
        a, s = p[2] - Z, abs(p[ax] - (NOCK_Y if ax else 0))
        ragged = 1.5 * (1 - a / 34) - .4 * h("trail", math.floor(a / 3), ax)
        return CLEAR if s > max(.26, ragged) else pick(BOLT, 3 - s * 1.5 - a / 14)
    return paint


for k, aim in enumerate(AIMS):
    x = (0, .12, -.12)[k]
    a = bone(nth("arrow", k), (0, NOCK_Y, Z), None, (aim, 0, 0))
    cube(a, f"shaft_{k + 1}", (x - .5, NOCK_Y - .5, Z - SHAFT + 3), (x + .5, NOCK_Y + .5, Z - .25), lambda f, p, u, v, w, hh:
         pick(GOLD, 4 if int(along(p[2])) in (0, 1, 8, 25, 26) else 2) if int(along(p[2])) in (0, 1, 8, 25, 26) else pick(ICE, 3 if (v if f in ("east", "west") else u) == 0 else 2 if f != "down" else 1))
    cube(a, f"vane_a_{k + 1}", (x, NOCK_Y - 2, Z - 7), (x, NOCK_Y + 2, Z), lambda *q: vane(*q, 1), ("z", 45), (x, NOCK_Y, Z))
    cube(a, f"vane_b_{k + 1}", (x - 2, NOCK_Y, Z - 7), (x + 2, NOCK_Y, Z), lambda *q: vane(*q, 0), ("z", 45), (x, NOCK_Y, Z))
    cube(a, f"head_{k + 1}", (x - .5, NOCK_Y - .5, Z - SHAFT + 2), (x + .5, NOCK_Y + .5, Z - SHAFT + 3.5), flat(3), ("z", 45), glow=True)
    cube(a, f"head_a_{k + 1}", (x, NOCK_Y - 2, Z - SHAFT), (x, NOCK_Y + 2, Z - SHAFT + 6), tip_shape(1), glow=True)
    cube(a, f"head_b_{k + 1}", (x - 2, NOCK_Y, Z - SHAFT), (x + 2, NOCK_Y, Z - SHAFT + 6), tip_shape(0), glow=True)
    c = bone(nth("arrow_glow", k), (0, NOCK_Y, Z - SHAFT + 1), a)
    zc = Z - SHAFT + 1
    for ax, reach in ((0, (2.5, 0)), (2, (0, 2.5))):
        cube(c, f"charge_{k + 1}_{ax}", (-reach[0], NOCK_Y - 2.5, zc - reach[1]), (reach[0], NOCK_Y + 2.5, zc + reach[1]), lambda f, p, *_:
             glint(abs(p[ax] - (zc if ax else 0)), abs(p[1] - NOCK_Y)), glow=True)
    t = bone(nth("trail", k), (0, NOCK_Y, Z), None, (aim, 0, 0))
    cube(t, f"trail_a_{k + 1}", (0, NOCK_Y - 1.5, Z), (0, NOCK_Y + 1.5, Z + 34), streak(1), glow=True)
    cube(t, f"trail_b_{k + 1}", (-1.5, NOCK_Y, Z), (1.5, NOCK_Y, Z + 34), streak(0), glow=True)

SPARKS = 3                                             # one swarm for each arrow head
for i in range(SPARKS):
    b = bone(nth("sparks", i), (0, NOCK_Y, 0))
    for x, y, z, s in ((0, 0, 0, .5), (1.6, -1.2, 1.4, .4), (-1.3, 1.5, 2.2, .35)):
        cube(b, b, (x - s, NOCK_Y + y - s, z - s), (x + s, NOCK_Y + y + s, z + s), flat(2), ("z", 45), glow=True)

bone("shockwave", (0, NOCK_Y, -11))


def shock(f, p, *_):
    r, a = math.hypot(p[0], p[1] - NOCK_Y), math.atan2(p[1] - NOCK_Y, p[0])
    out = 7.5 + 1.4 * (abs((a * 9 / (2 * pi)) % 1 - .5) * 2)
    return pick(BOLT, 3 - (out - r)) if out - 2.1 < r < out else CLEAR


cube("shockwave", "shock", (-9, NOCK_Y - 9, -11), (9, NOCK_Y + 9, -11), shock, glow=True)
for tag, y0, y1, z in (("upper_lightning", 32, 45, -8), ("lower_lightning", 5, 19, -7)):
    bone(tag, (0, (y0 + y1) / 2, z), "bow")
    cube(tag, tag, (0, y0, z - 2.5), (0, y1, z + 2.5), bolt_line((2, z), 1.6, 5.2, .3, .5), glow=True)


# ---------------------------------------------------------------- motion helpers
def ease(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def curve(t, *points):
    """Eased path through (time, value) points."""
    if t <= points[0][0]: return points[0][1]
    for (a, p), (b, q) in zip(points, points[1:]):
        if t <= b: return p + (q - p) * ease((t - a) / (b - a))
    return points[-1][1]


def spring(t, start, amp, hz, fade, phase=0):
    s = t - start
    return amp * math.exp(-fade * s) * sin(2 * pi * hz * s + phase) if s > 0 else 0


def bow_point(y, z, lean, py, pz):
    """Move a point of the bow plane by the root bone's pitch and offset."""
    a = math.radians(lean)
    return NOCK_Y + (y - NOCK_Y) * cos(a) - z * sin(a) + py, (y - NOCK_Y) * sin(a) + z * cos(a) + pz


class Track(dict):
    def add(s, name, channel, t, value, mode="linear"):
        s.setdefault(name, {}).setdefault(channel, []).append((t, tuple(value), mode))

    def hide(s, *names):
        for n in names: s[n] = {"scale": [(0, (0, 0, 0), "linear")]}


def key_bow(k, t, bend, nock, lean=0, py=0, pz=0, yaw=0):
    k.add("bow", "rotation", t, (lean, yaw, 0)); k.add("bow", "position", t, (0, py, pz))
    for limb in (UP, LOW):
        for name, r in zip(limb.names, limb.keys(bend)): k.add(name, "rotation", t, (r, 0, 0))
        turn, size = string_pose(limb, bend, nock)
        k.add(limb.string, "rotation", t, (turn - limb.rest, 0, 0))
        k.add(limb.string, "scale", t, (1, size / limb.size, 1))


def key_head(k, t, gape):
    k.add("head", "rotation", t, ((NOD + 23) * gape, 0, 0)); k.add("jaw", "rotation", t, (-(JAW_SHUT + 15) * gape, 0, 0))


def nock_between(bend):
    """Depth where a straight string crosses the nock height."""
    (y1, z1), (y0, z0) = UP.solve(bend)[0], LOW.solve(bend)[0]
    return z0 + (z1 - z0) * (NOCK_Y - y0) / (y1 - y0)


def mote_path(k, i, t0, t1, head):
    """A spark that falls into an arrow head on a curl; head(t) gives (y, z)."""
    turn = 2.4 * i + t0 * 5
    for n in range(6):
        x = n / 5
        r, a, (y, z) = 8 * (1 - x) ** 1.4, turn + 2.2 * x, head(t0 + (t1 - t0) * x)
        t = t0 + (t1 - t0) * x
        k.add(nth("sparks", i), "position", t, (r * cos(a), y - NOCK_Y + r * sin(a), z - 5 * (1 - x)))
        k.add(nth("sparks", i), "scale", t, [(0, .7, 1, 1, .8, 0)[n]] * 3)


def head_of(k, lean, py, pz, nock):
    y, z = bow_point(NOCK_Y, nock, lean, py, pz)
    a = math.radians(AIMS[k] + lean)
    return y + (SHAFT - 2.5) * sin(a), z - (SHAFT - 2.5) * cos(a)


FULL = BRACE + PULL
FULL_BEND = bend_for(FULL)
EFFECTS = [nth(n, k) for n in ("arrow", "trail", "arrow_glow") for k in range(3)] + [nth("sparks", i) for i in range(SPARKS)] + ["shockwave", "upper_lightning", "lower_lightning"]

# ---------------------------------------------------------------- idle
k, L = Track(), 3.0
for n in range(61):
    t = L * n / 60; w = 2 * pi * t / L
    bend = .9 * sin(w - .5)
    key_bow(k, t, bend, nock_between(bend) + .06 * sin(8 * w), 1.2 * sin(w - .8), .7 * sin(w), 0, 2.5 * sin(w + .6))
for n in range(13):
    t = L * n / 12; w = 2 * pi * t / L
    key_head(k, t, .07 + .07 * sin(w - 1))
    k.add("core", "scale", t, [1 + .2 * sin(2 * w)] * 3, "catmullrom")
    k.add("core", "rotation", t, (14 * sin(w), 0, 10 * cos(w)), "catmullrom")
    for fan, d, i in fans: k.add(fan, "rotation", t, (-d * 4 * sin(w - .6 - .6 * i), 0, 0), "catmullrom")
    for name, i, off in RIBBON: k.add(name, "rotation", t, ((6 + 5 * i) * sin(w - .4 - i - off * 2), 0, 3 * sin(w + off * 4)), "catmullrom")
    for side in ("left", "right"): k.add(f"{side}_crest", "rotation", t, (4 * sin(w - 1.6), 0, 0), "catmullrom")
k.hide(*EFFECTS)
m.clip("idle", L, "loop", k)

# ---------------------------------------------------------------- shoot
k, L = Track(), 3.2
DRAW, HELD, LOOSE, LEAVE = .3, 1.35, 1.6, 1.675      # start, full draw, release, arrows leave the string
SPEED, GONE = 310, 1.9
times = sorted({round(.05 * n, 4) for n in range(65)} | {round(LOOSE + .00625 * n, 4) for n in range(13)} | {round(LEAVE + .0125 * n, 4) for n in range(23)} | {round(1.95 + .025 * n, 4) for n in range(28)})


def shoot_state(t):
    """bend, nock depth, pitch, lift, push"""
    shake = ease((t - 1.0) / .4) * (t < LOOSE)
    if t <= LOOSE:
        x = max(0, min(1, (t - DRAW) / (HELD - DRAW)))
        z = BRACE + PULL * (.985 * (1 - (1 - x) ** 2.1) * ease(x * 5) + .015 * ease((t - HELD) / .25)) + .12 * shake * sin(75 * t)
        bend = bend_for(z)
    elif t <= LEAVE:
        z = FULL + (BRACE - FULL) * ((t - LOOSE) / (LEAVE - LOOSE)) ** 1.8
        bend = bend_for(z)
    else:
        bend = -spring(t, LEAVE, 8.5, 6.5, 5.2) * ease((L - t) / .4)
        z = nock_between(bend) - spring(t, LEAVE, 2.4, 10, 4.2) * ease((L - t) / .4)
    kick = t - LOOSE
    lean = curve(t, (0, 0), (.25, -1.5), (HELD, 3), (LOOSE, 3.4)) if kick <= 0 else 3.4 * max(0, 1 - kick / .075) - spring(t, LEAVE, 7, 1.5, 3.6)
    push = curve(t, (0, 0), (.25, -.6), (HELD, .9), (LOOSE, 1)) if kick <= 0 else 1 * max(0, 1 - kick / .075) + spring(t, LEAVE, 3.2, 1.6, 4)
    lift = curve(t, (0, 0), (HELD, .8), (LOOSE, .8), (2.6, 0)) + .1 * shake * sin(62 * t + 1)
    fade = ease((L - t) / .4)
    return bend, z, (lean + .22 * shake * sin(83 * t)) * fade, lift, push * fade


for t in times:
    key_bow(k, t, *shoot_state(t))
    key_head(k, t, curve(t, (0, .02), (.3, .15), (.75, 1), (1.5, 1), (1.62, 1.3), (1.82, 1.2), (1.93, -.05), (2.05, .3), (2.2, 0), (2.4, .05), (3.2, .02)))

for i, aim in enumerate(AIMS):
    a, tr, ch, born = nth("arrow", i), nth("trail", i), nth("arrow_glow", i), .5 + .12 * i
    dy, dz = sin(math.radians(aim)), -cos(math.radians(aim))
    bend, z, lean, lift, push = shoot_state(LEAVE)
    y0, z0 = bow_point(NOCK_Y, z, lean, lift, push)
    for t in times:
        if t > 2.2: break
        if t <= LEAVE:
            bend, z, lean, lift, push = shoot_state(t)
            y, z = bow_point(NOCK_Y, z, lean, lift, push)
        else:
            far, lean = SPEED * (min(t, GONE) - LEAVE), 0
            y, z = y0 + dy * far, z0 + dz * far
        for n in (a, tr):
            k.add(n, "position", t, (0, y - NOCK_Y, z - Z)); k.add(n, "rotation", t, (lean, 0, 0))
    for t, s in ((0, (0, 0, 0)), (born, (0, 0, 0)), (born + .01, (.3, .3, .05)), (born + .2, (.7, .7, 1.04)), (born + .28, (1.15, 1.15, 1)), (born + .36, (1, 1, 1)), (GONE - .03, (1, 1, 1)), (GONE, (0, 0, 0))):
        k.add(a, "scale", t, s)
    for t, s in ((0, (0, 0, 0)), (LEAVE + .005, (0, 0, 0)), (LEAVE + .01, (1.2, 1.2, .05)), (LEAVE + .12, (1.2, 1.2, 1.05)), (GONE, (1, 1, 1.1)), (GONE + .05, (.6, .6, .7)), (GONE + .095, (0, 0, 0))):
        k.add(tr, "scale", t, s)
    for t, s in ((0, 0), (.95, 0), (1.15, .5), (1.2, .4), (1.32, .85), (1.38, .7), (1.45, 1), (1.5, .85), (1.55, .95), (LOOSE, 1.1), (LEAVE, .5), (GONE, .4)):
        k.add(ch, "scale", t, [s] * 3)
    k.add(ch, "rotation", 0, (0, 0, 0)); k.add(ch, "rotation", .95, (0, 0, 0)); k.add(ch, "rotation", GONE, (270 * (1 if i % 2 else -1), 0, 0))

for i in range(SPARKS):
    k.add(nth("sparks", i), "scale", 0, (0, 0, 0))
    for turn in range(2):
        t0 = .82 + .11 * i + .36 * turn

        def head(t, i=i):
            _, z, lean, lift, push = shoot_state(t)
            return head_of(i, lean, lift, push, z)
        mote_path(k, i, t0, min(t0 + .33, LOOSE - .01), head)

for t, s in ((0, 1), (.25, 1.25), (.45, 1.5), (.62, .2), (.7, 0), (2.35, 0), (2.7, 1.2), (2.9, .95), (3.2, 1)): k.add("core", "scale", t, [s] * 3)
for t, s, r in ((0, 0, 0), (LOOSE + .03, 0, 0), (LOOSE + .05, .35, 0), (LOOSE + .15, 1.15, 25), (LOOSE + .25, 1.5, 40), (LOOSE + .3, 0, 45)):
    k.add("shockwave", "scale", t, [s] * 3); k.add("shockwave", "rotation", t, (0, 0, r))
for n, tag in enumerate(("upper_lightning", "lower_lightning")):
    k.add(tag, "scale", 0, (0, 0, 0), "step")
    for j, t in enumerate((1.05, 1.2, 1.32, 1.42, 1.5)):
        k.add(tag, "scale", t + .05 * n, (1, 1 if j % 2 else -1, .7 + .1 * j), "step"); k.add(tag, "scale", t + .05 * n + .05, (0, 0, 0), "step")
    k.add(tag, "scale", LEAVE, (1, 1.1, 1.3), "step"); k.add(tag, "scale", LEAVE + .1, (0, 0, 0), "step")
for t in sorted(set(times[::2] + [L])):
    for fan, d, i in fans:
        late, flare = .03 * i, (7, 20, 30)[i]
        fold = curve(t, (0, 0), (.25 + late, 5), (HELD, -14 - 3 * i), (LOOSE, -15 - 3 * i), (LEAVE + .06 + late, flare))
        if t > LEAVE + .06 + late: fold = spring(t, LEAVE + .06 + late, flare, 1.9, 3.4, pi / 2) * ease((L - t) / .4)
        k.add(fan, "rotation", t, (-d * fold, 0, 0))
    for name, i, off in RIBBON:
        start = LOOSE + .05 * i + .03 * off
        swing = curve(t, (0, 0), (HELD, -8 - 3 * i), (start, -7)) if t < start else -7 * max(0, 1 - (t - start) / .1) + spring(t, start, 26 + 9 * i, 1.4 + .3 * off, 1.8)
        k.add(name, "rotation", t, ((swing + 4 * sin(5 * t - i)  * ease(t / .3)) * ease((L - t) / .4), 0, 0))
    for side in ("left", "right"):
        k.add(f"{side}_crest", "rotation", t, (curve(t, (0, 0), (HELD, -16), (LOOSE, -18)) if t < LOOSE else (-18 * max(0, 1 - (t - LOOSE) / .1) + spring(t, LOOSE, 26, 2, 3.5)) * ease((L - t) / .4), 0, 0))
m.clip("shoot", L, "once", k)

# ---------------------------------------------------------------- aim: drawn and held
k, L = Track(), 1.6


def hold_state(t):
    w = 2 * pi * t / L
    z = FULL + .16 * sin(w) + .13 * sin(11 * w) + .07 * sin(17 * w + 1)
    return bend_for(z), z, 3 + .35 * sin(w + 1) + .2 * sin(13 * w), .8 + .1 * sin(9 * w + 2), 1


for n in range(65):
    t = L * n / 64; w = 2 * pi * t / L
    state = hold_state(t)
    key_bow(k, t, *state)
    y, z = bow_point(NOCK_Y, state[1], *state[2:])
    for i in range(3):
        k.add(nth("arrow", i), "position", t, (0, y - NOCK_Y, z - Z)); k.add(nth("arrow", i), "rotation", t, (state[2], 0, 0))
for n in range(33):
    t = L * n / 32; w = 2 * pi * t / L
    key_head(k, t, 1 + .05 * sin(w) + .02 * sin(10 * w))
    for i in range(3): k.add(nth("arrow_glow", i), "scale", t, [.8 + .16 * sin(3 * w + 2 * i) + .3 * (h("flicker", n % 32, i) - .5)] * 3)
    for fan, d, i in fans: k.add(fan, "rotation", t, (-d * (-15 - 3 * i + 1.2 * sin(6 * w + i) + 1.5 * sin(w - i)), 0, 0))
    for name, i, off in RIBBON: k.add(name, "rotation", t, (-8 - 3 * i + (3 + 3 * i) * sin(w - i - off * 2) + .8 * sin(9 * w + i), 0, 0))
    for side in ("left", "right"): k.add(f"{side}_crest", "rotation", t, (-17 + 1.5 * sin(5 * w), 0, 0))
for i in range(3):
    k.add(nth("arrow_glow", i), "rotation", 0, (0, 0, 0)); k.add(nth("arrow_glow", i), "rotation", L, (180 * (1 if i % 2 else -1), 0, 0))
for i in range(SPARKS):
    k.add(nth("sparks", i), "scale", 0, (0, 0, 0))
    for turn in range(3):
        t0 = .02 + .14 * i + .4 * turn
        mote_path(k, i, t0, t0 + .36, lambda t, i=i: head_of(i, *hold_state(t)[2:], hold_state(t)[1]))
    k.add(nth("sparks", i), "scale", L, (0, 0, 0))
for n, tag in enumerate(("upper_lightning", "lower_lightning")):
    k.add(tag, "scale", 0, (0, 0, 0), "step")
    for j, t in enumerate((.15, .45, .55, .95, 1.25)):
        k.add(tag, "scale", t + .15 * n, (1, 1 if j % 2 else -1, .8 + .1 * j), "step"); k.add(tag, "scale", t + .15 * n + .05, (0, 0, 0), "step")
k.hide("trail", "trail2", "trail3", "shockwave", "core")
m.clip("aim", L, "loop", k)

if __name__ == "__main__":
    out = HERE.parent / "models" / "triple_bow.bbmodel"
    out.parent.mkdir(exist_ok=True)
    m.join_still()                                     # a feather that never moves on its own belongs to its fan, crest or neck
    m.folder("vfx")
    m.regroup({name: "vfx" for name in (*(nth("trail", i) for i in range(3)), *(nth("sparks", i) for i in range(SPARKS)), "shockwave")})
    m.save(out)
    print(f"brace {BRACE:.2f}, full bend {FULL_BEND:.1f} degrees per joint, string {STRING:.1f}")

"""Kill effect "Lotus Farewell" / "Sen Siêu Thoát": a lotus lifts the slain player, closes to a glowing bud and opens
again; a paper lantern with the soul flame rises in his place.

Run: python3 -B kill_effect_lotus.py  ->  ../models/kill_effect_lotus.bbmodel      (BLOCKOUT=1: flat colours)

How the flower moves: the eight outer petals are bones with a hinge at the root, so an arc-shaped petal closes over the
axis. The inner rings are one bone each: the same x and z scale is an exact hinge for a whole ring.
"""
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from model_kit import *  # noqa: E402,F403
from victim import add_victim, fit_victim  # noqa: E402

BLOCKOUT = bool(os.environ.get("BLOCKOUT"))
KILL, IDLE = 5.0, 4.0
m = Kit("kill_effect_lotus", density=3)

# ---------------------------------------------------------------- colour
PETAL = ramp("b3286a", "d94181", "f0669c", "fb8fb6", "ffb4cc", "ffcddb", "ffe2e6", "fff5ec")   # deep pink to cream
LEAF = ramp("123f3c", "1c5a48", "2f7a52", "4f9a5a", "86ba66", "bcd884")
POD = ramp("5c6a24", "8a9430", "b9b843", "dcd766", "f4f0a0")
GOLD = ramp("a8591c", "dc8e2a", "f7bd45", "ffe07a", "fff6c8")
SOUL = ramp("1a7f9c", "2fb7c0", "6fe3d6", "b8f8e6", "f2fff6")
WARM = ramp("e0782c", "f8a43e", "ffcb62", "ffe79a", "fffbe0")
PAPER = ramp("c4582e", "e8823a", "f9ad4e", "ffd076", "ffecb0")
GLIM = ramp("3a2850", "5c3362", "8a3f74")                       # pink light on dark water
WOOD = ramp("3a1a22", "5c2a2a", "86412f", "ad6238", "d08c4e")


# ---------------------------------------------------------------- geometry
def roty(a): return matrix((0, a, 0))
def rotx(a): return matrix((a, 0, 0))


def panel(bone, name, at, turn, x0, x1, y0, y1, paint, glow=False):
    """Plane with any orientation: `at` is its zero point, the columns of `turn` are its right, up and outer side."""
    o = [float(v) for v in at]
    def local(f, p, u, v, w, hh): return paint(f, p[0] - o[0], p[1] - o[1], u, v, w, hh)
    m.cube(bone, name, (o[0] + x0, o[1] + y0, o[2]), (o[0] + x1, o[1] + y1, o[2]), local, origin=o, glow=glow)
    m.cubes[-1]["rotation"] = [round(float(a), 3) for a in euler(turn)]


def spine(r0, y0, segs):
    """Points and directions of a petal that grows outwards from radius r0: segs = (length, elevation)."""
    out, z, y, s = [], r0, y0, 0
    for n, e in segs:
        out.append((z, y, e, s, n))
        z += n * math.cos(math.radians(e)); y += n * math.sin(math.radians(e)); s += n
    return out, s


SHAPE = curve([(0, .3), (.14, .55), (.3, .82), (.46, .98), (.57, 1), (.7, .9), (.82, .66), (.92, .34), (1, .03)])


def petal(bone, name, az, r0, y0, segs, half, mid, fold, paint, centre=(0, 0), glow=False):
    """Spoon-shaped petal: a middle strip and two folded side strips per segment, cut to one smooth outline."""
    A = roty(az)
    parts, total = spine(r0, y0, segs)
    width = lambda s: half * float(SHAPE(max(0, min(1, s / total)))[0])
    for i, (z, y, e, s0, n) in enumerate(parts):
        at = A @ np.array((0, y, z)) + np.array((centre[0], 0, centre[1]))
        R = A @ matrix((90 - e, 0, 0))                         # up runs along the petal, outer side faces out
        over = .35 if i < len(parts) - 1 else 0
        def cut(shift, sign, s0=s0):
            def go(f, x, yy, u, v, w, hh):
                xx, s = shift + sign * x if sign else x, s0 + yy
                if abs(xx) > width(s) + .1: return CLEAR
                return paint(f == "south", xx if sign else x, s, total, width(s))
            return go
        panel(bone, f"{name}_mid", at, R, -mid, mid, 0, n + over, cut(0, 0), glow)
        wide = max(width(s0 + n * k / 6) for k in range(7)) - mid
        if wide < .5: continue
        wide = math.ceil(wide * 2) / 2
        for d in (1, -1):
            side = at + R @ np.array((d * mid, 0, 0))
            x0, x1 = sorted((0, d * wide))
            panel(bone, f"{name}_side", side, R @ roty(fold * d), x0, x1, 0, n + over, cut(mid, d), glow)


def flat_petal(i):
    return lambda outer, x, s, total, wd: pick(PETAL, i + (0 if outer else 1.5))


def lotus_paint(base, tip, green=.07):
    """Cream root, pink tip. The petals shine by themselves, so the form is painted: the colour bands bend round the
    petal, the outer side is deeper than the inner one, and a light lip parts a petal from the one behind it."""
    def paint(outer, x, s, total, wd):
        u, q = s / total, abs(x) / max(wd, .5)
        if u < green: return pick(LEAF, 5 if outer else 4.4)
        t = min(1, max(0, u - .08 + .13 * q * q) / .92)
        i = base + (tip - base) * t ** 1.1 + (-1.1 - .7 * q * q if outer else .3 * q)
        if wd - abs(x) < .34 and u > .2: return pick(PETAL, i + 1.3)
        i = math.floor(i + .5)
        if any(abs(abs(x) - k * wd) < .17 and .1 < u < top for k, top in ((0, .9), (.33, .8), (.64, .62))): i -= 1
        return pick(PETAL, i)
    return paint


def nth(word, k):
    """petal, petal2, petal3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


add_victim(m)

# ---------------------------------------------------------------- flower
BASE = 6.5                                                     # height of the hinge ring
m.bone("lotus", (0, 0, 0))
OUTER = [(5, 47), (5.5, 75), (6, 99), (6.5, 117), (7, 124)]
for k in range(8):
    low = k % 2 == 0
    r0, y0 = (4.8, BASE - .5) if low else (3.7, BASE + .4)
    az = 45 * k
    hinge = roty(az) @ np.array((0, y0, r0))
    m.bone(nth("petal", k), hinge, "lotus", rot=(0, az, 0))
    # built in the bone's own frame: the bone rest rotation turns it to its place
    paint = flat_petal(3) if BLOCKOUT else lotus_paint(6.3 if low else 6.6, 1.7 if low else 2.2)
    petal(nth("petal", k), "petal", 0, 0, y0, OUTER, 6.8 if low else 6.4, 3, 34, paint, centre=(hinge[0], hinge[2]), glow=not BLOCKOUT)
m.bone("inner_petals", (0, BASE, 0), "lotus")
for k in range(8):
    petal("inner_petals", "petal", 45 * k + 22.5, 3.4, BASE + (k % 2) * .3, [(5, 36), (5.5, 60), (5, 78), (4.5, 92)], 5, 2, 32,
          flat_petal(4) if BLOCKOUT else lotus_paint(6.7, 2.7), glow=not BLOCKOUT)
m.bone("center_petals", (0, BASE, 0), "lotus")
for k in range(6):
    petal("center_petals", "petal", 60 * k, 3, BASE + .5 + (k % 2) * .3, [(4, 48), (4.5, 74), (4.5, 94)], 3.8, 1.5, 30,
          flat_petal(5) if BLOCKOUT else lotus_paint(7, 3.4), glow=not BLOCKOUT)


def pod_side(f, p, u, v, w, hh):
    if p[1] < BASE + 2: return pick(LEAF, 4)                    # the green foot shows under the closed bud
    return pick(POD, 2.4 - 1.6 * v / hh + (.7 if v == 0 else 0) - (.8 if u % 4 == 0 and v > 1 else 0))


def pod_top(f, p, u, v, w, hh):
    x, z = p[0], p[2]
    r, a = math.hypot(x, z), math.degrees(math.atan2(z, x)) % 60
    if r < .8 or (2.1 < r < 3.1 and 18 < a < 42): return pick(POD, 0)
    return pick(POD, 3.4 if r > 3.4 else 2.8)


m.bone("seed_pod", (0, BASE, 0), "lotus")
m.drum("seed_pod", "pod", (0, 0), 3.9, BASE - 1, BASE + 5.5, by_face(pod_side, up=pod_top), caps=True)
m.drum("seed_pod", "stalk", (0, 0), 2.2, 0, BASE, flat(LEAF, 2), caps=False)
def sepal(outer, x, s, total, wd): return pick(LEAF, 2.4 + 1.6 * s / total + (.8 if abs(x) < .3 else 0))
for k in range(4):
    petal("seed_pod", "sepal", 90 * k + 22.5, 1.6, BASE - 2.6, [(3.5, 12), (4, 24)], 2.6, 1.3, 20, sepal)
def stamen(f, x, y, u, v, w, hh):
    k, up = u // 2, hh - 1 - v
    top = hh - 1 - (k * 5) % 4
    if up > top or (u % 2 and up < top - 1): return CLEAR
    return pick(GOLD, 3.6 if up >= top - 1 else 1 + 1.4 * up / hh)
for k in range(16):
    A = roty(22.5 * k)
    R = A @ rotx(16 + 20 * (k % 2))
    panel("seed_pod", "stamen", A @ np.array((0, BASE + 1.5, 3.9)), R, -1.5, 1.5, 0, 9 - (k % 2), stamen, glow=not BLOCKOUT)

def mirror(f, x, y, u, v, w, hh):
    """Reflection of the flower on the still water: every petal is a few strokes, thinner and darker towards its tip."""
    r, a = math.hypot(x, y), math.degrees(math.atan2(x, y)) % 45 - 22.5
    for ring, wide, thick in ((5, 20, 1), (8.6, 17, .85), (12.2, 13, .7), (15.6, 8, .5)):
        bow = ring + 1.1 * (1 - (a / wide) ** 2)                # each stroke bends outwards like the edge of a petal
        if abs(a) < wide and abs(r - bow) < thick * (1 - (a / wide) ** 2) ** .5: return pick(GLIM, 2.6 - .14 * ring)
    return CLEAR
for k in range(4):                                             # four equal quarters share one tile
    panel("seed_pod", "mirror", (0, .06, 0), roty(90 * k) @ rotx(-90), 0, 17, 0, 17, mirror, glow=not BLOCKOUT)

# ---------------------------------------------------------------- light: veins of the closed bud. They lie just outside the petals; a little
# smaller they are hidden inside, so growing by a few percent makes the light come through the skin.
def vein_light(outer, x, s, total, wd):
    u, q = s / total, abs(x)
    if not outer or not .04 < u < .97: return CLEAR
    if wd - q < .7 - .35 * u: return pick(WARM, 4.3 - 1.7 * u)
    side = .5 * wd * math.sin(math.pi * min(1, u / .74))       # two side veins leave the foot and bend back to the middle
    if q < .5 * (1 - u) + .1 or (abs(q - side) < .34 - .2 * u and u < .72): return pick(WARM, 4.3 - 2.4 * u)
    return CLEAR
m.bone("glow", (0, BASE, 0), "lotus")
for k in range(4):                                             # only on the four petals that lie on top
    petal("glow", "vein", 90 * k, 5.1, BASE - .5, OUTER, 6.8, 3, 34, vein_light, glow=True)

# The accent: a second lotus made of light, thrown outwards when the flower opens. Each petal is a solid flame inside a loose outline.
def bloom(outer, x, s, total, wd):
    u, q = s / total, abs(x)
    if u < .06: return CLEAR
    if wd - q < 1.35 - .3 * u or u > .94: return pick(WARM, 4.2 - 1.5 * u)
    core = 4.7 * float(SHAPE(min(1, u / .58))[0]) if u < .58 else 0     # low enough to leave the lantern free
    if q < core and not (q < .34 and .16 < u < .44): return pick(WARM, 4.4 - 4 * u - .8 * (q / core) ** 2)
    return CLEAR
m.bone("aura", (0, BASE, 0))
for k in range(8):
    tall = k % 2
    petal("aura", "aura", 45 * k, 4, BASE + 2, [(7, 34), (8, 52 + 10 * tall), (8, 64 + 12 * tall), (7, 70 + 14 * tall)], 7, 3, 24, bloom, glow=True)

# ---------------------------------------------------------------- water: two crests of light and the pads
def crest(bone, r, tall, seed):
    m.bone(bone, (0, 0, 0), "pond")
    n, half = 24, r * math.tan(math.pi / 24)
    for k in range(n):
        A = roty(360 / n * k)
        def paint(f, x, y, u, v, w, hh, k=k):
            y_ = (y + .001) / tall
            edge = .5 + .42 * math.sin((x / half + 2 * (k % 6)) * math.pi / 6 + seed)     # four strokes, thick in the middle, thin at the ends
            if y_ > edge: return CLEAR
            return pick(SOUL, .8 + 2.4 * y_ / edge)
        panel(bone, "crest", A @ np.array((0, .05, r + .8)), A @ rotx(-62), -half - .2, half + .2, 0, tall, paint, glow=True)
m.folder("pond")
crest("big_wave", 24, 3, 0)
crest("small_wave", 15, 2.5, 1.7)

def pad(f, p, c, r, notch):
    x, z = p[0] - c[0], p[2] - c[1]
    d, a = math.hypot(x, z), (math.degrees(math.atan2(z, x)) - notch + 180) % 360 - 180
    if d > r - .1 or abs(a) < 13 * min(1, d / 2): return CLEAR
    if f == "down": return pick(LEAF, 1)
    if BLOCKOUT: return pick(LEAF, 3)
    vein = abs(a % 40 - 20) * math.pi / 180 * d
    if d > r - .7: return pick(LEAF, 4.6)
    if d < 1: return pick(LEAF, 5)
    return pick(LEAF, 4 if vein < .3 and d < r - 1.6 else 2 if d < r * .45 or (a // 40) % 3 == 1 else 2.8)
m.bone("lily_pads", (0, 0, 0), "pond")
for i, (az, dist, r, tilt) in enumerate(((22, 21, 7.5, 5), (112, 23, 5.5, -6), (202, 21.5, 6.5, 5), (247, 25, 4, -5), (292, 22, 7, 6))):
    c = roty(az) @ np.array((0, .9, dist))
    m.cube("lily_pads", "pad", (c[0] - r, .9, c[2] - r), (c[0] + r, .9, c[2] + r),
           lambda f, p, u, v, w, hh, c=c, r=r, az=az: pad(f, p, (c[0], c[2]), r, 90 - az + 150), rot=("x" if i % 2 else "z", tilt))

# ---------------------------------------------------------------- lantern: silk belly on eight ribs, wooden caps, soul flame in a window
m.bone("lantern", (0, 0, 0))
RIB = [(-6, 2.8), (-3.6, 5.4), (0, 6.5), (3.6, 5.4), (6, 2.8)]
MOTIF = [".....#.....",                                        # a small lotus on every second panel
         "....###....",
         ".#..###..#.",
         ".##.###.##.",
         ".##.###.##.",
         "#.##.#.##.#",
         "##.##.##.##",
         ".##.#.#.##.",
         "..#######..",
         "...........",
         "..#.###.#..",
         "....###...."]
for i, ((ya, ra), (yb, rb)) in enumerate(zip(RIB, RIB[1:])):
    n = math.hypot(yb - ya, rb - ra)
    lean = math.degrees(math.atan2(rb - ra, yb - ya))
    for k in range(8):
        A = roty(45 * k)
        hw = max(ra, rb) * math.tan(math.pi / 8)
        def paint(f, x, y, u, v, w, hh, n=n, ra=ra, rb=rb, i=i, ya=ya, yb=yb, k=k):
            half = (ra + (rb - ra) * y / n) * math.tan(math.pi / 8)
            if abs(x) > half + .15: return CLEAR
            if abs(x) > half - .35: return pick(PAPER, .4)
            high = ya + (yb - ya) * y / n
            c_, r_ = math.floor(x * 3 + 5.5), math.floor((2.1 - high) * 3)
            if k % 2 == 0 and 0 <= r_ < len(MOTIF) and 0 <= c_ < 11 and MOTIF[r_][c_] == "#": return pick(PAPER, .8)
            return pick(PAPER, 4.4 - (high / 6) ** 2 * 2.4 - (x / half) ** 2 * .8)
        panel("lantern", "silk", A @ np.array((0, ya, ra)), A @ rotx(lean), -hw, hw, 0, n, paint, glow=True)
for y0, y1, r in ((5.8, 7.2, 3.1), (-7.2, -5.8, 3.1)):
    m.drum("lantern", "cap", (0, 0), r, y0, y1, lambda f, p, u, v, w, hh: pick(WOOD, 3.4 if v == 0 else 2) if f != "up" else pick(WOOD, 3))
def soul(f, p, u, v, w, hh):
    y = (p[1] - 7.2) / 7.5
    x = (p[0] - .9 * math.sin(y * 4.2) * y) / 2.4              # a drop with a tip that curls
    half = min(1, .62 + 1.9 * y) * max(0, 1 - y) ** .72 * (1 + .25 * math.sin(math.pi * min(1, y * 2)))
    if abs(x) > max(.13, half): return CLEAR
    return pick(SOUL, 4 if abs(x) < half * .5 and y < .5 else 3 if abs(x) < half * .72 and y < .75 else 1.8)
m.cross("lantern", "flame", (0, 0), 3.5, 7.2, 14.7, soul, glow=True)
def tassel(f, p, u, v, w, hh): return CLEAR if u % 2 and v > 1 or v > hh - 1 - (u * 3) % 4 else pick(PETAL, 2 + (v < 3) * 2)
m.cross("lantern", "tassel", (0, 0), 1.5, -13, -7.2, tassel)

# ---------------------------------------------------------------- butterflies: one bone each, flapped by scale x
def wing(f, x, y, u, v, w, hh):
    """A big front wing and a round hind wing: bright rim, deeper cells between light veins that run out from the body."""
    x = abs(x)
    def lobe(cx, cy, rx, ry, turn):                            # < 1 inside a turned ellipse
        c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        a, b = (x - cx) * c + (y - cy) * s_, (y - cy) * c - (x - cx) * s_
        return math.hypot(a / rx, b / ry)
    front, hind = lobe(3.1, 1.3, 3.4, 1.75, 24), lobe(2, -1.9, 2.4, 1.5, -38)
    d = min(front, hind)
    if d > 1: return CLEAR
    if d > .8: return pick(SOUL, 3.8)
    a = math.degrees(math.atan2(y + .4, x))
    return pick(SOUL, 3 if abs(a % 24 - 12) < 4 else 1.6 + .6 * (x < 1.6))
FLY = ("butterfly", "butterfly2", "butterfly3")
for nm in FLY:
    m.bone(nm, (0, 0, 0))
    for d in (1, -1):
        x0, x1 = sorted((0, 6 * d))
        R = matrix((0, 0, 32 * d)) @ rotx(-90)                 # lies flat, head to the north, wing tip raised
        panel(nm, "wing", (0, 0, 0), R, x0, x1, -4, 3.5, wing, glow=True)
    m.cube(nm, "body", (-.33, -.3, -2.6), (.33, .3, 1.7), flat(SOUL, 0), glow=True)

# ---------------------------------------------------------------- website only: loose petals that fall in pairs, and lights that gather
LOOSE = [nth("loose_petal", i) for i in range(4)]
m.folder("web_petals")
for i, nm in enumerate(LOOSE):
    m.bone(nm, (0, 0, 0), "web_petals")
    for az, y0, centre in ((0, 0, (0, 0)), (130 + 40 * i, 4 - 2.5 * i, (6 - i, 5 + 2 * i))):
        petal(nm, "loose", az, -3, y0, [(3, -14), (3, 16)], 2.2, 1, 24, flat_petal(3) if BLOCKOUT else lotus_paint(6, 2.4, green=0), centre, glow=not BLOCKOUT)
m.bone("web_lights", (0, 0, 0))
for i in range(5):
    x, y, z = roty(72 * i) @ np.array((0, 0, 7 + 1.5 * (i % 3))) + (0, 4 * i - 8, 0)
    m.cube("web_lights", "light", (x - .5, y - .5, z - .5), (x + .5, y + .5, z + .5), flat(WARM if i % 2 else SOUL, 3), rot=("x", 45), glow=True)


# ================================================================ motion
def lerp(a, b, x): return a + (b - a) * x
def ease(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)
def out_dir(a, r, y=0): return np.array((math.sin(math.radians(a)) * r, y, math.cos(math.radians(a)) * r))


SEAT = BASE + 5.5                                                # top of the seed pod, where the victim stands
OPEN = {True: 63, False: 47}                                   # hinge angle of the open flower, low and high petals


def bake(c, bone, channel, f):
    """Write one channel from a function of time."""
    c.put(bone, channel, np.array([np.array(f(t)) * np.ones(3) for t in c.times], float))


def fly(c, bone, path, size, flap, phase):
    """A butterfly on a path: it looks where it goes, leans into the turn and beats its wings."""
    P = [np.array(path(t), float) for t in c.times]
    yaw, last = [], None
    for i in range(len(P)):
        d = P[(i + 1) % c.n if c.loop else min(i + 1, c.n)] - P[(i - 1) % c.n if c.loop else max(i - 1, 0)]
        a = math.degrees(math.atan2(-d[0], -d[2])) if math.hypot(d[0], d[2]) > 1e-3 else (last or 0)
        if last is not None: a += 360 * round((last - a) / 360)
        yaw.append(a); last = a
    c.put(bone, "position", np.array(P))
    c.put(bone, "rotation", np.array([(14, a, 0) for a in yaw]))
    beat = lambda t: .5 + .5 * math.cos(2 * math.pi * (flap * t + phase))
    bake(c, bone, "scale", lambda t: np.array((.3 + .75 * beat(t), 1.35 - .5 * beat(t), 1)) * size(t))


c = Clip(m, "kill", KILL)
GONE, BURST = 2.3, 2.9
# --- flower: rises, closes petal by petal, holds its breath, opens
c.scale("lotus", (0, 0), (.1, 0), (.15, .1), (.85, 1.05, "out"), (1.15, 1), (1.6, 1), (GONE, 1.0), (2.6, 1.05), (2.85, .93), (3.0, 1.1, "out"), (3.35, 1))
c.rot("lotus", (0, (0, -50, 0)), (1.2, (0, -8, 0), "out"), (1.6, (0, 0, 0)), (2.85, (0, 62, 0)), (3.2, (0, 95, 0), "out"), (KILL, (0, 112, 0)))
for k in range(8):
    low, b = k % 2 == 0, nth("petal", k)
    o, late, az = OPEN[low], .05 * ((k * 3) % 8), 45 * k
    a = (lambda x: (x, 0, 0))
    leave = 3.95 + .05 * ((k * 3) % 8)
    c.rot(b, (0, a(20)), (.15, a(20)), (.9 + late * .3, a(o + 9), "out"), (1.25 + late * .3, a(o)), (1.45 + late * .5, a(o + 3)), (2.15 + late * .5, a(-1)), (2.35, a(0)),
          (2.75, a(0)), (2.85, a(-2)), (3.05, a(o + 9), "out"), (3.4, a(o)), (leave, a(o + 2)), (leave + .5, a(66 if low else 62)))
    far = out_dir(az, 9 if low else 13, -(BASE - 1.5 if low else BASE - .5))
    c.pos(b, (0, a(0)), (leave, a(0)), (leave + .35, tuple(far * (.35, .75, .35))), (KILL - .05, tuple(far)))
    c.scale(b, (0, 1), (leave + .1, 1), (KILL - .1, 0, "in"))
for b, shut, wide, d in (("inner_petals", (.5, 1.2, .5), (1.5, .8, 1.5), 0), ("center_petals", (.42, 1.15, .42), (1.6, .78, 1.6), .06)):
    over = tuple(np.array(wide) * (1.14, .88, 1.14))
    c.scale(b, (0, shut), (.3, shut), (1 + d, over, "out"), (1.3 + d, wide), (1.55 - d, wide), (2.2 - d, shut), (BURST, shut), (3.1 + d, over, "out"), (3.45 + d, wide),
            (3.95 - d, wide), (4.6 - d, (.6, .35, .6)), (4.75, 0))
c.scale("seed_pod", (0, 1), (4.1, 1), (4.7, 0))
c.scale("glow", (0, 0), (2.25, 0), (2.3, .93), (2.6, 1), (2.7, .99), (2.85, 1.012), (BURST, 0))
c.scale("aura", (0, 0), (2.85, 0), (BURST, (.45, .95, .45)), (3.05, (1.05, 1.35, 1.05), "out"), (3.3, (1.18, 1.25, 1.18)), (3.65, (1.3, .02, 1.3), "in"), (3.7, 0))
c.rot("aura", (0, (0, 0, 0)), (BURST, (0, 0, 0)), (3.6, (0, 30, 0), "out"))
# --- water
def ripple(c, bone, *spans):
    """(start, end, from, to): the crest runs outwards, rises quickly and flattens at the end."""
    def f(t):
        for t0, t1, a, b in spans:
            if t0 <= t < t1:
                x = (t - t0) / (t1 - t0)
                r = lerp(a, b, 1 - (1 - x) ** 2)
                return r, max(.02, min(1, x / .15) * (1 - x) ** .8), r
        return 0, 0, 0
    bake(c, bone, "scale", f)
ripple(c, "small_wave", (0, .8, .1, 1.5), (.9, 1.9, .5, 1.5), (2.05, 2.85, 1.5, .55), (2.95, 3.7, .6, 1.95), (3.9, 4.85, .5, 1.6))
ripple(c, "big_wave", (.2, 1.3, .1, 1.2), (1.5, 2.4, .5, 1.15), (3.05, 4.1, .4, 1.3))
c.scale("lily_pads", (0, 0), (.1, 0), (.6, 1.08, "out"), (.85, 1), (2.85, 1), (3.1, 1.07, "out"), (3.5, 1), (4.45, 1), (4.7, 0, "in"))
c.sway("lily_pads", rot=(0, 3, 0), cycles=1)
# --- victim: lifted on the pod, sinks into the closing flower
c.pos("victim", (0, (0, 0, 0)), (.15, (0, 0, 0)), (.85, (0, SEAT * 1.05, 0), "out"), (1.15, (0, SEAT, 0)), (1.6, (0, SEAT + 1, 0)), (GONE, (0, SEAT + 3, 0)))
c.rot("victim", (0, (0, 0, 0)), (1.6, (0, 0, 0)), (GONE, (0, 50, 0)))
c.scale("victim", (0, 1), (1.45, 1), (1.85, .8), (2.15, .4), (GONE, 0), (KILL, 0))
c.pos("victim_body", (0, (0, 0, 0)), (.7, (0, 0, 0)), (1.25, (0, -8.4, 0)))
c.rot("victim_chest", (0, (0, 0, 0)), (.12, (14, 0, 0), "out"), (.6, (-8, 0, 0)), (1.25, (0, 0, 0)))
c.rot("victim_head", (0, (0, 0, 0)), (.15, (24, 0, 6), "out"), (.7, (-16, 0, 4)), (1.3, (-14, 0, 0)))
for side, d in (("right", 1), ("left", -1)):
    c.rot(f"victim_{side}_arm", (0, (0, 0, 0)), (.2, (-20, 0, 28 * d), "out"), (.75, (10, 0, 40 * d)), (1.3, (26, 0, 0)))
    c.rot(f"victim_{side}_forearm", (0, (0, 0, 0)), (.75, (14, 0, 0)), (1.3, (84, 44 * d, 0)))
    c.rot(f"victim_{side}_leg", (0, (0, 0, 0)), (.65, (0, 0, 4 * d)), (1.25, (82, -38 * d, 0)))
    c.rot(f"victim_{side}_shin", (0, (0, 0, 0)), (.65, (-10, 0, 0)), (1.25, (-40, 0, -88 * d)))
c.rot("victim_scarf", (0, (0, 0, 0)), (.4, (-30, 0, 0)), (.9, (24, 0, 0)), (1.3, (4, 0, 0)))
# --- lantern and butterflies
def lift(t): return float(curve([(0, 17), (BURST, 17), (3.2, 29, "out"), (3.5, 30), (4.4, 43), (KILL, 52)])(t)[0])
bake(c, "lantern", "position", lambda t: (1.6 * math.sin((t - BURST) * 2.6), lift(t), 1.2 * math.sin((t - BURST) * 2)))
c.scale("lantern", (0, 0), (BURST, 0), (2.95, .3), (3.2, 1.12, "out"), (3.45, 1), (4.45, 1), (4.7, .55), (4.85, 0))
c.rot("lantern", (0, (0, 0, 0)), (BURST, (0, 0, 0)), (KILL, (0, 110, 0)))
c.sway("lantern", rot=(3, 0, 4), cycles=3)
for i, nm in enumerate(FLY):
    a0, leave, away = 120 * i, 3.7 + .12 * i, (75, 200, 320)[i]
    def orbit(t, a0=a0, i=i):
        x = max(0, t - 3.0)
        return out_dir(a0 + 230 * x, lerp(3, 15, ease(x / .6)), lift(t) + (i - 1) * 5 * ease(x / .6) + 1.5 * math.sin(5 * t + i))
    def path(t, leave=leave, away=away, orbit=orbit):
        if t <= leave: return orbit(t)
        p, v = orbit(leave), (orbit(leave) - orbit(leave - .05)) / .05
        x = t - leave
        return p + v * x * max(0, 1 - x * .7) + out_dir(away, 30 * x * x, 12 * x * x)
    fly(c, nm, path, lambda t, leave=leave: ease((t - 3.0) / .25) * (1 - ease((t - 4.45) / .42)), 5, i * .33)
# --- website extras
for i, nm in enumerate(LOOSE):
    a, r = 90 * i + 12, 17 + 9 * h("r", i)
    t0, top, down = 2.95, 24 + 12 * h("top", i), 4.35 + .4 * h("dn", i)
    def drop(t, a=a, r=r, top=top, down=down, i=i):
        x = max(0, min(1, (t - t0) / .45)); y = max(0, min(1, (t - t0 - .45) / (down - t0 - .45)))
        o = 1 - (1 - x) ** 3
        return out_dir(a + 14 * math.sin(7 * y + i), lerp(6, r, o) + 4 * y, lerp(16, top, o) - (top - 1.2) * y ** 1.2)
    bake(c, nm, "position", drop)
    bake(c, nm, "rotation", lambda t, a=a, i=i: (34 * math.sin(4.2 * t + i), a + 60 * t, 30 * math.sin(3.6 * t + 2 * i)))
    bake(c, nm, "scale", lambda t, down=down: ease((t - 2.92) / .15) * (1 - ease((t - down + .15) / .25)))
# the lights sink into the bud, then climb out of the open flower
c.rot("web_lights", (0, 0), (1.3, 0, "hold"), (2.4, (0, 210, 0), "linear"), (3.0, (0, 210, 0), "hold"), (4.7, (0, 340, 0), "linear"))
c.pos("web_lights", (0, (0, 13, 0)), (1.3, (0, 13, 0)), (2.3, (0, 21, 0)), (3.0, (0, 20, 0), "hold"), (4.7, (0, 56, 0)))
c.scale("web_lights", (0, 0), (1.3, 0), (1.6, 1.9, "out"), (2.3, .3, "in"), (2.35, 0), (3.0, 0), (3.3, 1.1, "out"), (4.2, 1.25), (4.7, 0, "in"))
c.done(tol=(.3, .03, .004), trim=True)

# ---------------------------------------------------------------- idle: the open flower, the lantern above it, butterflies around it
c = Clip(m, "idle", IDLE, loop=True)
c.hide("victim", "glow", "aura")
c.sway("lotus", rot=(0, 5, 0))
for k in range(8):
    c.rot(nth("petal", k), (0, (OPEN[k % 2 == 0] + (2 if k % 2 == 0 else 9), 0, 0)))
    c.sway(nth("petal", k), rot=(3.2, 0, 0), phase=.1 * (k % 4))
for b, wide, ph in (("inner_petals", (1.5, .8, 1.5), .1), ("center_petals", (1.6, .78, 1.6), .2)):
    bake(c, b, "scale", lambda t: np.array(wide) + np.array((.05, -.03, .05)) * math.sin(2 * math.pi * (t / IDLE - ph)))
c.sway("lily_pads", rot=(0, 2, 0), phase=.3)
bake(c, "lantern", "position", lambda t: (0, 32 + 1.4 * math.sin(2 * math.pi * t / IDLE), 0))
c.sway("lantern", rot=(2, 25, 3), phase=.2)
for i, nm in enumerate(FLY):
    fly(c, nm, lambda t, i=i: out_dir(120 * i + 360 * t / IDLE, 15 + 2 * math.sin(2 * math.pi * t / IDLE + 2 * i), 31 + (i - 1) * 6 + 2 * math.sin(4 * math.pi * t / IDLE + i)),
        lambda t: 1, 3.5 if i % 2 else 3.0, i * .33)
def loop_ripple(c, bone, a, b, phase):
    def f(t):
        x = (t / 2 + phase) % 1
        r = lerp(a, b, 1 - (1 - x) ** 1.6)
        y = min(1, x / .15) * (1 - x) ** .8
        return (r, y, r) if y > .02 else (0, 0, 0)
    bake(c, bone, "scale", f)
loop_ripple(c, "small_wave", .6, 1.5, 0)
loop_ripple(c, "big_wave", .5, 1.25, .5)
for i, nm in enumerate(LOOSE):
    def x_of(t, i=i): return (t / IDLE + i / 4) % 1
    bake(c, nm, "position", lambda t, i=i: out_dir(90 * i + 25 * math.sin(6 * x_of(t)), 14 + 10 * x_of(t) + 3 * h("i", i), 1.2 + 34 * (1 - x_of(t))))
    bake(c, nm, "rotation", lambda t, i=i: (32 * math.sin(2 * math.pi * 2 * x_of(t)), 90 * i + 200 * x_of(t), 28 * math.cos(2 * math.pi * 2 * x_of(t))))
    bake(c, nm, "scale", lambda t: ease(x_of(t) / .1) * (1 - ease((x_of(t) - .9) / .09)))
c.spin("web_lights", 1)
bake(c, "web_lights", "position", lambda t: (0, 30 + 5 * math.sin(2 * math.pi * t / IDLE), 0))
bake(c, "web_lights", "scale", lambda t: 1.15 + .25 * math.sin(4 * math.pi * t / IDLE))
c.done()

shown = {b for b in m.bones if any(isinstance(n, str) for n in m.bones[b]["children"])}
game = [b for b in shown if not b.startswith(("victim", "web_", "loose_"))]
print("bones for the game:", len(game))
assert len(game) <= 20
fit_victim(m)
m.hitbox(8, 8)                                                         # small: nobody is meant to hit the flower, but ModelEngine asks for one
m.save(str(HERE.parent / "models" / "kill_effect_lotus.bbmodel"))

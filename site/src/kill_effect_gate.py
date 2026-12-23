"""Kill effect: a trapdoor gate with a horned face opens under the victim, two bony hands catch it and drag it down.
Then the gate slams and a burning head rises from it for a moment.

Run: python3 -B kill_effect_gate.py  ->  ../models/kill_effect_gate.bbmodel     (BLOCKOUT=1 paints flat colours)
Only the victim and the hands go below the floor, for the two ticks 3.10 to 3.20: the glowing surface and the ground hide them. The rest stays above.
"""
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts")]
from model_kit import CLEAR, Clip, Kit, between, curve, euler, h, matrix, pick, ramp, unit  # noqa: E402
from victim import add_victim, fit_victim  # noqa: E402

BLOCKOUT = os.environ.get("BLOCKOUT")
OUT = os.environ.get("OUT", str(HERE.parent / "models" / "kill_effect_gate.bbmodel"))
KILL, IDLE = 4.6, 3.0
SLAM, OPEN, HIT, PULL, GONE, SHUT = .6, 1.05, 2.15, 2.95, 3.2, 3.3      # the beats of the story

IRON = ramp("17151d", "262430", "393846", "515261", "777b88", "aeb1b4")
BONE = ramp("4b2d30", "85604f", "bd9b76", "dfc79c", "f6eac8")
EMBER = ramp("31080f", "74101a", "bd2417", "ee5a1b", "ffa338", "ffe08a")
RUST = ramp("33181a", "5f2a20", "8d4326", "bd6b34", "dc9a56")
CLAW = ramp("171018", "2c1d26", "493039", "74504c")
HOLE = ramp("0f0a10", "1b1118")

M = Kit("kill_effect_gate", density=2)
SG = {"r": 1, "l": -1}                          # +X is the right side
R = 17.6                                        # radius of the two leaves
HINGE = (18.6, 2.5)                             # x and y of the hinge line
TOP = 3.2                                       # upper side of the leaves
PIT = 1.4                                       # height of the glowing surface


def paint(real, colour):
    return (lambda f, p, u, v, w, hh: CLEAR if real(f, p, u, v, w, hh)[3] == 0 else colour) if BLOCKOUT else real


# ================================================================ paint
def iron(i=2.0, seed=0, stud=0):
    """Forged plate: lit upper edge, worn corners, a few hammer marks."""
    def f_(f, p, u, v, w, hh):
        edge = min(u, v, w - 1 - u, hh - 1 - v)
        corner = min(u, w - 1 - u) + min(v, hh - 1 - v)
        x = i + {"up": .5, "down": -1}.get(f, 0)
        if edge == 0: x += 1.2 if (v == 0 or u == 0) else -.8
        elif corner < 3: x += .8
        elif h(seed, f, u // 3, v // 2) > .84: x -= .8
        if stud and edge > 0 and w > 5 and hh > 5 and (u in (2, w - 3)) and (v in (2, hh - 3)): return pick(RUST, 3.6)
        if h(seed, "r", f, u // 3, v // 2) > .97: return pick(RUST, 1.4)
        return pick(IRON, x)
    return f_


def bone_(i=2.6, seed=0, hot=0.0):
    """Old bone along its own Y axis: light shaft, dark ends, thin cracks. `hot` tints the lower end with ember."""
    def f_(f, p, u, v, w, hh):
        x = i + (.8 if u == 0 else -1.1 if u == w - 1 and w > 2 else 0) + (.4 if f == "up" else -1 if f == "down" else 0)
        if hh > 5 and (v < 1 or v >= hh - 1): x -= .8
        if hh > 6 and h(seed, f, v // 3) > .8 and u % 3 == 1: x -= 1.3
        if hot and v / hh > 1 - hot + .12 * h(seed, u): return pick(EMBER, 1 + 3.4 * (v / hh - 1 + hot) / hot + (u == 0))
        return pick(BONE, x)
    return f_


def rust_(i=2.2, seed=0):
    def f_(f, p, u, v, w, hh):
        edge = min(u, v, w - 1 - u, hh - 1 - v) == 0
        return pick(RUST, i + (1 if edge and v <= u else -.6 if edge else 0) + (.7 if h(seed, f, u // 2, v // 2) > .8 else 0))
    return f_


def claw_(f, p, u, v, w, hh):
    return pick(CLAW, 1.4 + (1.6 if u == 0 else 0) + (f == "up"))


# ================================================================ builders
def mirrored(sg, lo, hi):
    return ((lo[0], lo[1], lo[2]), (hi[0], hi[1], hi[2])) if sg > 0 else ((-hi[0], lo[1], lo[2]), (-lo[0], hi[1], hi[2]))


def box(bone, name, sg, lo, hi, pt, turn=0, origin=None, glow=False, skip=()):
    """Box on the right side, mirrored for the left. `turn` = degrees around Y."""
    a, b = mirrored(sg, lo, hi)
    o = (sg * origin[0], origin[1], origin[2]) if origin else None
    M.cube(bone, name, a, b, pt, rot=("y", turn * sg) if turn else None, origin=o, glow=glow, skip=skip)


def seg(bone, name, a, b, w, pt, d=None, lap=.4, glow=False):
    """Bar from point a to point b, any direction. `w` and `d` are its two thicknesses."""
    a, b, d = np.array(a, float), np.array(b, float), d or w
    n = np.linalg.norm(b - a) + 2 * lap
    c = (a + b) / 2
    M.cube(bone, name, (c[0] - w / 2, c[1] - n / 2, c[2] - d / 2), (c[0] + w / 2, c[1] + n / 2, c[2] + d / 2), pt, glow=glow)
    M.cubes[-1]["rotation"] = [round(float(x), 3) for x in euler(between((0, 1, 0), b - a))]


def arc_block(bone, name, angle, r, thick, y0, y1, x0, x1, pt):
    """Block of a ring around the origin. angle 0 = +Z, 90 = +X. x0..x1 = extent along the ring."""
    q = math.floor(angle / 90 + .5)
    rest = angle - 90 * q
    c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][q % 4]                    # z and x share of the direction
    pts = [(c * x + s * z, -s * x + c * z) for x in (x0, x1) for z in (r - thick / 2, r + thick / 2)]
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    M.cube(bone, name, (min(xs), y0, min(zs)), (max(xs), y1, max(zs)), pt, rot=("y", rest) if rest else None, origin=(0, (y0 + y1) / 2, 0))


T16 = math.tan(math.pi / 16)
SIDE = {"r": "right", "l": "left"}


def nth(word, k):
    """petal, petal2, petal3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


add_victim(M)
M.folder("gate")


# ================================================================ the gate
def pit(f, p, u, v, w, hh):
    """A shaft lit from its bottom: ribs run to the middle, each ring deeper and hotter."""
    x, z = p[0], p[2]
    r = math.hypot(x, z)
    if r > 18.4: return CLEAR
    a = math.atan2(z, x) / math.tau * 16
    rib = abs(a - round(a)) * r * .4 < .5
    ring = min((abs(r - q) for q in (15.5, 12, 9, 6.6)), default=9) < .4
    x_ = 4.9 - r * .22 + (.5 if h("pit", round(a), int(r / 2)) > .7 else 0)
    if r > 5 and (rib or ring): x_ -= 1.3
    return pick(EMBER, x_)


M.bone("frame", (0, 0, 0), "gate")
M.cube("frame", "pit", (-19, PIT, -19), (19, PIT, 19), paint(pit, EMBER[3]), glow=True, skip=("down",))
for k in range(16):
    hw = 21.6 * T16
    arc_block("frame", f"rim_{k}", k * 22.5, 20.1, 3 - .02 * (k % 2), 0, 3.3 + .5 * (k % 2), -hw, hw, paint(iron(2.2, k, 1), IRON[2]))
for sg in (1, -1):
    for z in (-7, 7):
        box("frame", "hinge", sg, (17.6, .4, z - 2), (22.4, 4.6, z + 2), paint(iron(3, z), IRON[3]))
    M.cube("frame", "pin", *mirrored(sg, (18, 1.9, -8.8), (19.6, 3.5, 8.8)), paint(rust_(2.6), RUST[2]))
    for a in (22.5, 45, 135, 157.5):                                    # ribs that grow out of the ring
        s, c = math.sin(math.radians(a)) * sg, math.cos(math.radians(a))
        k = 1.25 if a in (22.5, 157.5) else 1
        P = lambda r, y: (s * r, y, c * r)
        seg("frame", "rib_a", P(20.6, 2), P(23.6, 2 + 3.6 * k), 2.6, paint(bone_(2.2, a), BONE[2]))
        seg("frame", "rib_b", P(23.6, 2 + 3.6 * k), P(23.2, 2 + 7 * k), 1.9, paint(bone_(2.8, a), BONE[3]))
        seg("frame", "rib_c", P(23.2, 2 + 7 * k), P(21, 2 + 9.6 * k), 1.1, paint(bone_(3.4, a), BONE[4]))


MASK = ((-15.6, 4.6), (-14, 6.6), (-9, 9.6), (-4, 13.2), (1, 13), (6, 12.2), (10, 9), (12.5, 6), (14, 2.4), (14.6, 0))   # (z, half width) of the carved skull


def face(f, p, u, v, w, hh):
    """The carved plate: a horned skull let into dark iron. Drawn on x >= 0, both leaves share it."""
    x, z = abs(p[0]), p[2]
    r = math.hypot(x, z)
    if f != "up": return pick(IRON, 1.4 + (v == 0) * 1.6)
    inside = float(np.interp(z, *zip(*MASK), left=-9, right=-9)) - x
    if inside < 0:                                                      # iron: a groove, then radial plates
        a = math.atan2(z, x) / math.tau * 24
        if inside > -.6: return pick(IRON, 0)
        return pick(IRON, .6 if abs(a - round(a)) * r * .26 < .3 else 1.7 + (.7 if h("pl", round(a)) > .6 else 0))
    if inside < .5: return pick(BONE, 3.4)
    ex, ez = x * .924 + (z - 1.3) * .383, (z - 1.3) * .924 - x * .383   # eye socket, slanted
    if 1.9 < ex < 11.4 and abs(ez + .1) < 2.7 - .13 * abs(ex - 6): return pick(HOLE, 0)
    if -5.6 < z < -1.2 and x < (z + 6.4) * .42 and x > .5: return pick(HOLE, 0)                    # nose
    if -13.2 < z < -6.8 and x < 9.4 - (z + 10) ** 2 * .16: return pick(HOLE, 0)                     # mouth
    if abs(x - 3 - (z - 8) * .3) < .3 and z > 7.5 or abs(z + 5 + (x - 10) * .5) < .3 and x > 8.5: return pick(BONE, 0)
    if x < .5: return pick(BONE, .4)
    n = h("plate", int(x / 1.5), int((z + 40) / 2))
    return pick(BONE, 2.1 - (inside < 1.6) * .7 + (.7 if n > .86 else -.7 if n < .14 else 0) + (z > 8) * .4)


def under(f, p, u, v, w, hh):
    """Inner side, lit red by the pit: beams with a hot edge."""
    x, z = abs(p[0]), p[2]
    if math.hypot(x, z) > R: return CLEAR
    r, beam = math.hypot(x, z), min(abs(z - k) for k in (-11, 0, 11))
    if r > R - 1.2 or x < 1: return pick(IRON, 1.6)
    if beam < 1.5:                                                      # iron straps with rivets, their hinge end glows
        if x % 4.5 < .9 and beam < .5: return pick(RUST, 3)
        return pick(IRON, 1 + (z % 11 > 9.5) * 1.4) if x < 11 + 3 * h("st", int(z * 2)) else pick(EMBER, 1.4 + (x - 11) * .3)
    row = math.floor((z + 40) / 2.6)                                    # planks: scorched, light leaks through the joints
    heat = .3 + x * .13 + .7 * (h("un", row, int(x / 3)) > .72) - .5 * (h("grain", int(z * 2), int(x / 4)) > .75)
    return pick(EMBER, 2.2 + x * .16 if (z + 40) % 2.6 < .5 else heat)


for s, sg in SG.items():
    B = M.bone(f"{SIDE[s]}_door", (sg * HINGE[0], HINGE[1], 0), "gate")
    last = 0
    for k, z in enumerate((4.5, 8.5, 11.5, 14, 16, 17.2)):              # half disc in strips, the rim hides the steps
        x = math.sqrt(R * R - ((last + z) / 2) ** 2)
        for d in ((-1, 1) if k else (0,)):
            z0, z1 = (-z, z) if not d else sorted((d * last, d * z))
            box(B, "plate", sg, (.04, 1.85, z0), (x, TOP, z1), paint(face, IRON[2]), skip=("down",))
        last = z
    M.cube(B, "under", *mirrored(sg, (.04, 1.8, -R), (R, 1.8, R)), paint(under, EMBER[2]), glow=True, skip=("up",))
    for k in range(9):                                                  # its own iron rim
        hw = 17.9 * T16
        arc_block(B, "edge", sg * k * 22.5, 17, 1.9, 1.7, 3.9 - .1 * (k % 2), *((-hw, hw) if 0 < k < 8 else sorted((.05 * sg * (1 if k == 0 else -1), hw * sg * (1 if k == 0 else -1)))), paint(iron(2.8, k), IRON[3]))
    old = lambda i=2.4, k=0: paint(bone_(i, k), BONE[min(4, int(i + .5))])
    box(B, "brow", sg, (1, TOP - .2, 4.1), (12.8, TOP + 3.2, 6.8), old(2.6, 1), -22.5, (2, TOP, 4.6))
    box(B, "brow_top", sg, (2.4, TOP - .2, 6.4), (10.6, TOP + 1.8, 8.4), old(1.8, 2), -22.5, (2, TOP, 4.6))
    box(B, "bridge", sg, (.05, TOP - .2, -1.4), (1.5, TOP + 2, 5.2), old(3, 3))
    box(B, "cheek", sg, (6, TOP - .2, -5.4), (13.2, TOP + 2, -2.4), old(2.8, 4), -22.5, (9, TOP, -3))
    box(B, "gum", sg, (.05, TOP - .2, -7.4), (5.8, TOP + 1.6, -5.8), old(2.2, 5))
    box(B, "gum_end", sg, (5.4, TOP - .2, -7.4), (10.2, TOP + 1.6, -5.8), old(2.2, 6), -22.5, (5.6, TOP, -6.6))
    box(B, "jaw", sg, (.05, TOP - .2, -15.4), (5.4, TOP + 2.1, -13), old(2.4, 7))
    box(B, "jaw_end", sg, (4.8, TOP - .2, -14.8), (11.6, TOP + 1.7, -12.8), old(2, 8), -45, (5.4, TOP, -13.8))
    for k, (x, n, wd) in enumerate(((.4, 2, 1.6), (2.4, 2.4, 1.7), (4.6, 4.2, 2.1), (7.2, 2.2, 1.5))):     # upper teeth, one fang
        z = -7.2 + max(0, x - 5) * .42
        box(B, "tooth", sg, (x, TOP, z - n), (x + wd, TOP + 1.3, z), old(3.8, k))
        if k == 2: box(B, "tooth_tip", sg, (x + .5, TOP + .1, z - n - 1.3), (x + 1.5, TOP + 1.1, z - n), old(4, k))
    for k, (x, n) in enumerate(((1.4, 1.8), (7, 3))): box(B, "tooth_low", sg, (x, TOP, -13.2), (x + 1.6, TOP + 1.3, -13.2 + n), old(3.6, k))
    horn = [(5.6, 3.6, 9), (9.4, 5.6, 14), (10.4, 7.6, 18.6), (8.6, 9.6, 22.4), (5, 10.6, 24.4)]
    for k, wd in enumerate((5.2, 4.2, 3, 1.7)):                         # horns rise behind the ring
        A, C = ((sg * q[0], q[1], q[2]) for q in horn[k:k + 2])
        seg(B, f"horn_{k}", A, C, wd, paint(bone_(1.6 + .6 * k, k), BONE[min(4, 1 + k)]))
    seg(B, "horn_band", (sg * 7.4, 4.1, 10), (sg * 8.8, 4.8, 11.3), 5.9, paint(rust_(2.4), RUST[2]), lap=0)

M.bone("eyes", (0, TOP, 0), "gate")
for sg in (1, -1):
    def eye(f, p, u, v, w, hh, sg=sg):
        a, b = abs(p[0]) - 6.4, p[2] - 1.9
        return pick(EMBER, 5.4 - .75 * (abs(a) + abs(b)))
    box("eyes", "eye", sg, (3, TOP + .1, .5), (9.8, TOP + 1.3, 3.2), paint(eye, EMBER[5]), -22.5, (2, TOP, 1.6), glow=True, skip=("down",))


SKULL = ((-.5, 4.6), (1.5, 5.6), (5, 6.2), (8, 6.8), (9.6, 8.8), (12.5, 9.5), (16, 9.5), (18.6, 8.6), (20.4, 6.4), (21.6, 3), (22.4, 0))   # (y, half width) of the burning head


def burning(f, p, u, v, w, hh):
    """One face of the burning head. From outside it glows, its back is dark red: so the holes look deep from every side."""
    front = f in ("north", "south")
    y, x = p[1] - TOP - LIFT, round(abs(p[0]) if front else abs(p[2]) * 10 / DEPTH, 3)      # rounded: equal faces then share one place in the texture
    rag = h("rg", int(x * 1.2)) * 2.2
    inside = float(np.interp(y, *zip(*SKULL), left=-9, right=-9)) - x if y > 18 else float(np.interp(y, *zip(*SKULL))) - x
    if y < rag: return CLEAR
    if 18 < y < 27:                                                     # horns on the corners, tongues of fire on the crown
        q = (y - 18) / 9
        inside = max(inside, 1.7 * (1 - q) ** .6 - abs(x - 7.6 - 1.7 * math.sin(q * 2.7) + 1.2 * q * q), .9 * (1 - (y - 18) / (3 + 5 * h("cr", int(x / 1.5)))) - abs(x % 1.5 - .75) if x < 5.5 else -9)
    if inside <= 0: return CLEAR
    lid = 10.4 + (x - 1.4) * .62
    if 1.4 < x < 8 and 9.9 + abs(x - 4.4) * .22 < y < lid + 1.2: return CLEAR                      # eye sockets, angry
    if 7.2 < y < 10 and x < (10.2 - y) * .62: return CLEAR                                          # nose
    if x < 5.8:                                                         # wide jaw with pointed teeth
        top, low, saw = 6.3 + x * .09, 1.9 + x * .34, 1 - abs(x % 1.7 - .85) / .85
        if low + 1.3 * (1 - saw) < y < top - (2.4 if 3.4 < x < 5.1 else 1.5) * saw: return CLEAR
    if f != {True: "north", False: "south"}[p[2] < 0] and f in ("north", "south") or f != {True: "west", False: "east"}[p[0] < 0] and f in ("east", "west"):
        return pick(EMBER, 1.5 - y * .06 + .5 * (h("in", int(x / 2)) > .6))
    heat = 1.4 + min(inside, 3) * .85 + (1.1 if 0 < y - lid - 1.2 < 1.6 and x < 8.4 else 0) - (.8 if h("hd", int(x / 1.5), int(y / 2)) > .8 else 0)
    return pick(EMBER, heat if front else 1 + (heat - 1) * .62)              # the sides lie in shade, so the front owns the picture


DEPTH, LIFT = 7.5, 3.0                                                   # LIFT keeps the jaw above the relief of the leaves
for a, b in (((-10, -DEPTH), (10, -DEPTH)), ((-10, DEPTH), (10, DEPTH)), ((-10, -DEPTH), (-10, DEPTH)), ((10, -DEPTH), (10, DEPTH))):       # four faces: one looks at every side
    M.cube("eyes", "burning_head", (a[0], TOP + LIFT, a[1]), (b[0], TOP + LIFT + 27, b[1]), paint(burning, EMBER[4]), glow=True)


# ================================================================ light: fissures in the ground, and the blaze
def fissures():
    """Set of lit texels on a 64 x 64 plate: the seam along Z and branches that leave the ring."""
    lit = {}
    def walk(x, z, a, n, power):
        for k in range(int(n * 2)):
            heat = power * (1 - k / (n * 2)) ** .6
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    q = math.hypot(dx, dz)
                    if q <= heat * .55:
                        key = (math.floor(x * 2) + dx, math.floor(z * 2) + dz)
                        lit[key] = max(lit.get(key, 0), 1.6 + heat * 1.1 - q * 1.3)
            if k % 5 == 0: turn = (h("fi", round(a * 9), n, k) - .5) * 1.5
            x, z = x + math.sin(a + turn) * .5, z + math.cos(a + turn) * .5
    for d in (0, math.pi): walk(0, 0, d, 31, 3)
    for k in range(11):
        a = .5 + k * .571 + .25 * h("fa", k)
        n = 8 + 4 * h("fl", k)
        walk(math.sin(a) * 18.5, math.cos(a) * 18.5, a, n, 2.5)
        walk(math.sin(a) * 23, math.cos(a) * 23, a + (.8 if k % 2 else -.8), 5, 1.7)
    return lit


LIT = fissures()
def ground(f, p, *_):
    q = LIT.get((math.floor(p[0] * 2), math.floor(p[2] * 2)))
    return pick(EMBER, q) if q is not None else CLEAR


def licks(tall, seed, wide=5.0, power=5.2):
    """Row of flames on a plane: each one leans, bends and tapers, hot inside and dark red at the rim."""
    def f_(f, p, u, v, w, hh):
        y, best = (hh - 1 - v) / 2 + .25, -1.0
        n = max(1, round(w / 2 / (wide * .52)))
        for k in range(n):
            q = h(seed, "a", k)
            top = tall * (.42 + .58 * q) * (.55 + .45 * math.sin(math.pi * (k + .5) / n))
            x = y / top
            if x >= 1: continue
            mid = (k + .5 + .5 * (h(seed, "b", k) - .5)) * w / n + math.sin(x * 4.4 + 6 * h(seed, "c", k)) * wide * .42 * (.3 + x) + (h(seed, "d", k) - .5) * wide * 1.2 * x * x
            half = wide * (.8 + .4 * h(seed, "e", k)) * min(1, .72 + 1.6 * x) * (1 - x) ** .8
            best = max(best, (1 - abs(u + .5 - mid) / max(half, .01)) * (1.15 - .75 * x) if abs(u + .5 - mid) < half else -1)
        spark = h(seed, u // 2, v // 2) > .985 and y < tall * .9 and y > tall * .35
        return pick(EMBER, 1 + (power - 1) * min(1, best * 1.25 + .06)) if best > 0 else pick(EMBER, 2) if spark else CLEAR
    return f_


M.bone("crack", (0, .15, 0), "gate")
M.cube("crack", "fissures", (-32, .15, -32), (32, .15, 32), paint(ground, EMBER[3]), glow=True, skip=("down",))
M.cube("crack", "seam_light", (0, .15, -26), (0, 9.15, 26), paint(licks(9, "seam", 3.6), EMBER[4]), glow=True)
M.bone("fire", (0, PIT, 0), "gate")
def foot(f, p, *_):
    r, a = math.hypot(p[0], p[2]), math.atan2(p[2], p[0])
    k = int(a % (math.pi / 2) * 9)                                      # repeats every quarter, so the ring may turn 90 degrees in the loop
    return CLEAR if not 15 + h("fo", k) < r < 17 + 3 * h("fo", k, 1) else pick(EMBER, 4.6 - (r - 15) * .7)
M.cube("fire", "foot", (-20, PIT + .2, -20), (20, PIT + .2, 20), paint(foot, EMBER[4]), glow=True, skip=("down",))
for k in range(8):
    a, lean = k * 45, 22.5
    q, x = licks(13 if k % 2 else 16, ("bl", k % 2), 5.2), 6.4
    if k % 2 == 0:                                                      # four lean outwards, four stand
        n = {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}[a]
        c = (n[0] * 15.4, n[1] * 15.4)
        lo = (c[0] - x * abs(n[1]), PIT, c[1] - x * abs(n[0])); hi = (c[0] + x * abs(n[1]), PIT + 16, c[1] + x * abs(n[0]))
        M.cube("fire", "tongue", lo, hi, paint(q, EMBER[3]), rot=("x", lean * n[1]) if n[1] else ("z", -lean * n[0]), origin=(c[0], PIT, c[1]), glow=True)
    else:
        M.cube("fire", "tongue", (-x, PIT, 15.4), (x, PIT + 13, 15.4), paint(q, EMBER[3]), rot=("y", a), origin=(0, PIT, 0), glow=True)

# ================================================================ the hands: rest pose = fingers up, palms towards each other, thumb side south
ARM = 24.0
KNUCKLE, MIDDLE = 11.0, 18.6
FINGERS = (("index", 5.6, 7.2, 8.4), ("index", 1.9, 8.2, 9.4), ("pinky", -1.8, 7.6, 8.8), ("pinky", -5.3, 6.2, 6.8))        # two fingers bend together, z, length of base and tip
for s, sg in SG.items():
    o = (sg * 14, 0, 0)                                                 # wrist
    X = lambda x, y, z: (o[0] - sg * x, o[1] + y, o[2] + z)              # x counts towards the palm side
    fan = lambda p: (p[0], p[1], p[2] * (1 + .034 * max(0, p[1] - KNUCKLE)))             # fingers spread towards the tips
    part = lambda bone, name, a, b, w, pt, d=None, lap=.3: seg(bone, name, X(*fan(a)), X(*fan(b)), w, pt, d, lap)
    P = M.bone(f"{SIDE[s]}_hand", o)
    old = lambda i, k=0: paint(bone_(i, (s, k)), BONE[min(4, int(i + .5))])
    M.cube(P, "wrist", (o[0] - 1.7, -.6, -2.9), (o[0] + 1.7, 3.2, 2.9), old(1.8))
    sinew = lambda f, p, u, v, w, hh: CLEAR if v < 5 + 5 * h("si", s, u // 2) and u % 6 not in (0, 1) else pick(RUST, 1 - .8 * (u % 3 == 0))
    M.cube(P, "sinew", (o[0], 1, -5.8), (o[0], 11, 6), paint(sinew, RUST[1]))
    for k, (g, z, n1, n2) in enumerate(FINGERS):
        part(P, "palm", (0, 2, z * .55), (0, KNUCKLE - .4, z), 2.0, old(2.5, k), 1.8)
        part(P, "knuckle", (-.4, KNUCKLE - 1.2, z), (-.4, KNUCKLE + 1.0, z), 2.9, old(2.5, k), 2.0, 0)
    for g, z in (("index", 3.8), ("pinky", -3.5)):
        M.bone(f"{SIDE[s]}_{g}", X(0, KNUCKLE, z), P)
        M.bone(f"{SIDE[s]}_{g}_tip", X(0, MIDDLE, z), f"{SIDE[s]}_{g}")
    for k, (g, z, n1, n2) in enumerate(FINGERS):
        F, T = f"{SIDE[s]}_{g}", f"{SIDE[s]}_{g}_tip"
        part(F, "phalanx", (0, KNUCKLE + .4, z), (0, MIDDLE - .4, z), 1.5, old(2.7, k), 1.4)
        part(T, "joint", (-.25, MIDDLE - 1.1, z), (-.25, MIDDLE + 1.0, z), 2.6, old(2.7, k), 1.9, 0)
        m, e = (.5, MIDDLE + n2 * .5, z), (2.0, MIDDLE + n2 * .78, z)
        part(T, "phalanx_2", (0, MIDDLE + .3, z), m, 1.4, old(2.7, k + 9), 1.3)
        part(T, "phalanx_3", m, e, 1.2, old(3.1, k), 1.2)
        part(T, "claw", e, (4.4, MIDDLE + n2 + .6, z), 1.1, paint(claw_, CLAW[1]), 1.1, .5)
    TH = M.bone(f"{SIDE[s]}_thumb", X(0, 2.6, 3), P)
    part(TH, "thumb_1", (.2, 2.6, 3), (1.0, 7, 8.2), 2.2, old(2.4), 2)
    part(TH, "thumb_j", (.8, 6.4, 7.6), (1.3, 7.8, 9.2), 2.8, old(3.2), 2.6, 0)
    part(TH, "thumb_2", (1.0, 7, 8.2), (2.8, 12, 10), 1.9, old(2.8), 1.8)
    part(TH, "thumb_claw", (2.8, 12, 10), (6, 14.8, 10), 1.3, paint(claw_, CLAW[1]))
    for k in range(8):                                                  # shackle around the wrist
        a = math.radians(k * 45)
        c = lambda r, q: (r * math.sin(q), 0, r * math.cos(q))
        t = 4.3 * math.tan(math.pi / 8)
        n = np.array((math.sin(a), 0, math.cos(a)))
        lo, hi = (o[0] - t, -1.2, 3.3), (o[0] + t, 1.5 - .02 * (k % 2), 4.3)
        M.cube(P, "shackle", lo, hi, paint(rust_(2.2, k), RUST[2]), rot=("y", k * 45), origin=(o[0], 0, 0))
    M.cube(P, "lock", (o[0] - 1.2, -1.6, -5.4), (o[0] + 1.2, 2, -3.8), paint(iron(3), IRON[3]))
    link = lambda f, p, u, v, w, hh: CLEAR if 1 < u < w - 2 and 1 < v < hh - 2 else pick(RUST, 3 - (u >= w - 2) - (v >= hh - 2))
    A = M.bone(f"{SIDE[s]}_forearm", o, P)
    hot = lambda i, k: paint(bone_(i, (s, k), .45), BONE[2])
    M.cube(A, "ulna", (o[0] - .9, -ARM, -3.2), (o[0] + .9, .4, -1.2), hot(2.4, 1), skip=("down",))
    M.cube(A, "radius", (o[0] - 1.1, -ARM, .9), (o[0] + 1.1, .4, 3.3), hot(2.8, 2), skip=("down",))
    for k in (1, 2):                                                    # broken chain, only the website swings it
        up = f"web_{SIDE[s]}_chain" if k == 2 else P
        y = -1 - 5 * (k - 1)
        M.bone(nth(f"web_{SIDE[s]}_chain", k - 1), (o[0], y, -4.9), up)
        for q in range(3 - k):
            y0 = y - 2.6 * q
            lo, hi = ((o[0] - 1.1, y0 - 3.4, -4.9), (o[0] + 1.1, y0, -4.9)) if q else ((o[0], y0 - 3.4, -6), (o[0], y0, -3.8))
            M.cube(nth(f"web_{SIDE[s]}_chain", k - 1), "link", lo, hi, paint(link, RUST[3]))

SPARKS = 4                                                              # handfuls of three, only for the website: the game has its own particles
M.folder("web_sparks")
for i in range(SPARKS):
    b = M.bone(nth("sparks", i), (0, 0, 0), "web_sparks")
    for k in range(3):
        r, at = .4 + .25 * h("sp", i, k), np.array([(h("so", i, k, x) - .5) * 7 for x in "xyz"])
        M.cube(b, "spark", at - r, at + r, lambda f, p, *_, k=i + k: pick(EMBER, 3 + k % 3), rot=("x", 45), glow=True)

# ================================================================ motion helpers
V = lambda *a: np.array(a, float)
BIG = 1.22                                                              # size of the hands
# The right hand comes over the shoulder from behind, claws on the chest; the left closes round the thighs from the side.
# Wrists count from the victim's feet. f = way of the fingers, u = side of the thumb.
GRIP = {"r": V(15, 20, 9), "l": V(-9.6, 8.5, 8)}
GRIP_F = {"r": V(-.35, .55, -.75), "l": V(.1, .05, -.99)}
GRIP_U = {"r": V(-.74, .31, .57), "l": V(.46, .88, .08)}
ANCHOR = {"r": V(14.5, PIT + 1, 8), "l": V(-14, PIT + 1, 7)}             # where the arms leave the pit


def put_hand(c, s, wrist, fingers, thumb, size):
    """Bake one hand from functions of time, and stretch the forearm from the wrist down to the pit."""
    sg, o = SG[s], V(SG[s] * 14, 0, 0)
    pos, rot, scl, arot, ascl = [], [], [], [], []
    near, near_a = np.zeros(3), np.zeros(3)
    for t in c.times:
        W, f, k = wrist(t), unit(fingers(t)), float(np.atleast_1d(size(t))[0])
        u = thumb(t); u = unit(u - (u @ f) * f)
        Rm = np.column_stack([np.cross(f, u), f, u])
        near = euler(Rm, near)
        pos.append(W - o); rot.append(near); scl.append((k * BIG,) * 3)
        foot_ = ANCHOR[s] if t < 3 or W[1] > 9 else V(W[0], W[1] - 6, W[2])       # a hand that is under the surface keeps its arm below it
        d = Rm.T @ (foot_ - W)
        near_a = euler(between((0, -1, 0), d), near_a)
        arot.append(near_a); ascl.append((1, max(.02, np.linalg.norm(d) / max(k * BIG, .05) / ARM), 1))
    for b, ch, data in ((f"{SIDE[s]}_hand", "position", pos), (f"{SIDE[s]}_hand", "rotation", rot), (f"{SIDE[s]}_hand", "scale", scl), (f"{SIDE[s]}_forearm", "rotation", arot), (f"{SIDE[s]}_forearm", "scale", ascl)):
        c.put(b, ch, np.array(data))


def fingers(c, s, a, a2, b, b2, thumb):
    """Curl angles, positive = towards the palm. Each argument is a list of (t, degrees[, ease])."""
    for bone, keys in ((f"{SIDE[s]}_index", a), (f"{SIDE[s]}_index_tip", a2), (f"{SIDE[s]}_pinky", b), (f"{SIDE[s]}_pinky_tip", b2)):
        c.rot(bone, *[(k[0], (0, 0, SG[s] * k[1]), *k[2:]) for k in keys])
    c.rot(f"{SIDE[s]}_thumb", *[(k[0], (k[1][0], 0, SG[s] * k[1][1]), *k[2:]) for k in thumb])


def leaves(c, opened, fold=None, flat=None):
    """opened(t): degrees around the hinges (right, left). fold(t): degrees around the seam while the gate unfolds.
    flat(t): size along x, y, z."""
    zero, one = (lambda t: V(0, 0, 0)), (lambda t: V(1, 1, 1))
    for s, sg in SG.items():
        rot, pos, scl = [], [], []
        for t in c.times:
            q, a, k = opened(t)[0 if sg > 0 else 1], (fold or zero)(t)[0], (flat or one)(t)
            x, ra = HINGE[0] * k[0], math.radians(a)
            rot.append((0, 0, sg * (a - q)))
            pos.append((sg * (x * math.cos(ra) - HINGE[0]), HINGE[1] * k[1] + x * math.sin(ra) - HINGE[1], 0)); scl.append(k)
        for ch, data in (("rotation", rot), ("position", pos), ("scale", scl)): c.put(f"{SIDE[s]}_door", ch, np.array(data, float))


WIDE = 104.0                                                            # how far the leaves stand open

# ================================================================ kill
c = Clip(M, "kill", KILL)
L = "linear"

# --- the ground cracks, the leaves shoot up as a V round the victim and drop flat
SIZE = curve([(0, (0, 0, 0)), (.15, (0, 0, 0)), (.2, (.3, .8, .3), L), (.4, (1.04, 1, 1.04), "out"), (.5, (1, 1, 1)), (4.05, (1, 1, 1)), (4.2, (1, .45, 1), "in"), (4.3, (.9, .3, 1), L), (4.35, (.6, .3, .98), L), (4.4, (.25, .3, .95), L), (4.45, 0, L)])
leaves(c, curve([(0, 0), (.72, 0), (.75, (7, 5, 0), L), (.85, 0, L), (.9, (9, 13, 0), L), (1.0, 0, L), (OPEN, 0), (1.1, (30, 24, 0), L), (1.15, (82, 70, 0), L), (1.2, (110, 102, 0), L),
                 (1.25, (114, 113, 0), L), (1.4, (WIDE - 5, WIDE - 4, 0)), (1.55, WIDE), (3.05, WIDE), (3.15, (98, 101, 0), L), (3.2, (84, 92, 0), L), (3.25, (40, 54, 0), L), (SHUT, (0, 14, 0), L), (3.35, (4, 0, 0), L), (3.4, (0, 2, 0), L), (3.45, 0, L)]),
       curve([(0, 66), (.35, 66), (.45, 60), (.5, 44, L), (.55, 18, L), (SLAM, 0, L), (.65, 5, L), (.7, 0, L), (3.95, 0), (4.0, 5), (4.05, 4), (4.25, 74, "in"), (4.3, 84, L), (4.35, 80, L), (KILL, 80)]), SIZE)
c.scale("frame", (0, 0), (.4, (.1, .1, .4), "hold"), (.45, (.6, .3, .8), L), (.55, (1.06, 1.25, 1.06), "out"), (.65, (1, 1, 1)), (4.05, (1, 1, 1)), (4.25, (.4, .5, 1), "in"), (4.3, (.12, .4, 1), L), (4.4, (.06, .3, .9), L), (4.45, 0, L))
c.scale("crack", (0, (.25, .4, .05)), (.1, (.4, 1.2, .7), L), (.2, (.6, 1.5, 1.05), L), (.3, (.8, .9, 1)), (.45, (1, .5, 1)), (.55, (1, 0, 1)), (SLAM, (1, 0, 1)), (.65, (1.05, 0, 1.05), L), (.8, (1, 0, 1)),
        (SHUT, (1, 0, 1)), (3.35, (1.05, 2, .85), L), (3.4, (1.04, 1.3, .85), L), (3.5, (1, 0, 1), L), (4.05, (1, 0, 1)), (4.2, (.7, .5, 1)), (4.3, (.35, 1.5, .95)), (4.4, (.2, .9, .7)), (4.55, 0, "in"))
c.scale("fire", (0, 0), (OPEN, (.6, 0, .6), "hold"), (1.1, (.9, .7, .9), L), (1.2, (1, 1.55, 1), L), (1.35, (1, .8, 1)), (1.6, (1, 1, 1)), (1.85, (.98, .72, .98)), (2.1, (1, .8, 1)), (HIT, (1.08, 1.6, 1.08), L), (2.25, (1.04, 1.3, 1.04), L), (2.45, (1, .8, 1)),
        (2.7, (1, 1.05, 1)), (2.95, (.98, .75, .98)), (3.05, (1, 1, 1), L), (3.1, (.96, 1.9, .96), L), (3.15, (.9, 1.7, .9), L), (3.2, (.86, .9, .86), L), (3.25, (.8, .3, .8), L), (SHUT, (1.12, .9, 1.12), L), (3.35, (1.3, 1.05, 1.3), L), (3.55, (1.44, .55, 1.44), "out"), (3.7, (1.5, 0, 1.5), "in"), (3.75, 0, L))
c.rot("fire", (0, 0), (OPEN, 0), (SHUT, (0, 40, 0)), (3.7, (0, 62, 0)))
c.pos("eyes", (0, (0, -1.4, 0)), (SHUT, (0, -1.4, 0)), (3.35, (0, 0, 0), L), (4.05, (0, 0, 0)), (4.15, (0, -1.4, 0)))
c.scale("eyes", (0, 0), (SHUT, (.9, .1, .9), "hold"), (3.35, (1.08, .55, 1.08), L), (3.4, (.94, 1.22, .94), L), (3.45, (.97, 1.12, .97)), (3.55, (1.04, .94, 1.04)), (3.65, (1, 1.02, 1)), (3.8, (1, 1, 1)), (3.88, (.97, 1.1, .97)),
        (4.0, (1.04, .3, 1.04), "in"), (4.05, (1, .06, 1), L), (4.1, (.9, .04, 1), L), (4.15, 0, L))
c.rot("eyes", (0, 0), (3.35, (0, 16, 0)), (3.45, (0, 20, 0)), (3.7, (0, -20, 0)), (3.88, (0, -16, 0)), (4.0, 0), (KILL, 0))                  # it looks round, daring the next one

# --- the victim: `victim` alone tells the story, the limbs are a bonus
FEET = curve([(0, (0, 0, 0)), (.4, (0, 0, 0)), (.5, (0, 7.5, 0), "out"), (SLAM, (0, 6.2, 0)), (.65, (0, 5.7, 0), L), (.72, (0, 5.7, 0)), (.8, (0, 7.4, 0), "out"), (.88, (0, 6, 0), "in"), (.95, (0, 8.4, 0), "out"), (OPEN, (0, 6.2, 0), "in"),
              (1.1, (0, 11, 0), L), (1.2, (0, 17, .4), L), (1.35, (0, 19, .6), "out"), (1.7, (0, 14.5, .4)), (1.9, (-.8, 12.6, .4)), (2.05, (0, 12.4, .4)), (HIT, (0, 13.4, 0), L), (2.2, (0, 13, 0)), (2.48, (0, 13, 0)),
              (2.6, (0, 7, 0), "in"), (2.65, (0, 7.8, 0)), (2.8, (.4, 18, 0), "out"), (PULL, (-.2, 19, 0)), (3.0, (0, 15.5, 0), L), (3.05, (0, 5, 0), L), (3.1, (0, -12, 0), L), (3.15, (0, -27, 0), L), (GONE, (0, -27, 0), L), (3.25, (0, 0, 0), "hold"), (KILL, (0, 0, 0))])
SWALLOW = curve([(0, 1), (3.05, 1), (3.1, .95, L), (3.15, .8, L), (GONE, 0, L), (KILL, 0)])      # under the glowing surface nobody sees it shrink
def group(p, t):
    """World point of something held at `p` above the victim's feet."""
    return FEET(t) + p * SWALLOW(t)[0]
YAW = curve([(0, 0), (OPEN, 0), (1.9, 14), (2.05, 12), (HIT, 0, L), (2.48, 0), (2.6, -4), (2.8, 7), (PULL, -5), (3.1, 0)])
c.put("victim", "position", np.array([group(V(0, 0, 0), t) for t in c.times]))
c.put("victim", "rotation", np.array([(0, YAW(t)[0], 0) for t in c.times]))
c.put("victim", "scale", np.array([SWALLOW(t) for t in c.times]))
def limp(bone, late, *keys): c.rot(bone, *[(max(0, k[0] + (late if 0 < k[0] else 0)), *k[1:]) for k in keys])
limp("victim_body", 0, (0, 0), (.4, 0), (.5, (-4, 0, 0)), (.7, (2, 0, 0)), (OPEN, (4, 0, 0)), (1.25, (-12, 0, 3)), (1.7, (6, 0, -3)), (2.05, (4, 0, 0)), (2.2, (-3, 0, 0), L), (2.6, (6, 0, 0)), (2.8, (-8, 0, 5)), (PULL, (-10, 0, -4)), (3.1, 0))
limp("victim_head", .05, (0, (14, 0, 0)), (.45, (-10, 0, 4)), (.7, (-20, 0, 4)), (OPEN, (-16, 0, 4)), (1.25, (20, 10, -8)), (1.7, (-22, 0, 10)), (2.0, (-24, 0, 8)), (2.2, (26, 0, 0), L), (2.45, (-6, 0, 8)), (2.62, (30, 0, -8)), (2.8, (-26, 0, 10)), (PULL, (12, 14, 6)), (3.1, (34, 0, 0)))
for q, sg in (("right", 1), ("left", -1)):
    limp(f"victim_{q}_arm", .04 if sg > 0 else .08, (0, (0, 0, 4 * sg)), (.5, (0, 0, 26 * sg)), (.7, (4, 0, 8 * sg)), (.82, (0, 0, 24 * sg)), (OPEN - .04, (6, 0, 8 * sg)), (1.2, (20, 0, 60 * sg)), (1.4, (0, 0, 118 * sg)), (1.75, (12, 0, 50 * sg)), (2.02, (10, 0, 34 * sg)), (2.12, (10, 0, 4 * sg), L), (KILL, (10, 0, 4 * sg)))
    limp(f"victim_{q}_leg", .05 if sg > 0 else .1, (0, 0), (OPEN, 0), (1.2, (-22 - 8 * sg, 0, 8 * sg)), (1.45, (24 + 10 * sg, 0, 6 * sg)), (1.9, (4 + 8 * sg, 0, 4 * sg)), (2.2, (26, 0, 4 * sg), L), (2.5, (4 + 4 * sg, 0, 3 * sg)), (2.65, (-26 * sg, 0, 4 * sg)), (2.78, (30 * sg, 0, 4 * sg)), (2.9, (-24 * sg, 0, 4 * sg)), (3.1, (0, 0, 0)))
    limp(f"victim_{q}_shin", .08, (0, 0), (OPEN, 0), (1.25, (-34, 0, 0)), (1.6, (-14, 0, 0)), (2.2, (-40, 0, 0), L), (2.5, (-12, 0, 0)), (2.65, (-40, 0, 0)), (2.8, (-14, 0, 0)), (2.92, (-44, 0, 0)), (3.1, 0))
c.dangle("victim_scarf", (2, 11, 2.6), 45, 5, limit=70)

# --- the hands: one shoots past the victim, the other slaps the rim and gropes its way back
TREMBLE = lambda t: V(0, 0, 0) if t < 2.2 or t > PULL else V(math.sin(t * 63), math.sin(t * 47), 0) * (.5 if t > 2.8 else .16)
def reach(s, *keys):
    """keys (t, wrist, fingers, thumb[, ease]); before HIT in world space, afterwards the hand is locked to the victim."""
    P = curve([(k[0], k[1], *k[4:5]) for k in keys] + [(HIT, FEET(HIT) + GRIP[s], L)], KILL)
    F = curve([(k[0], k[2], *k[4:5]) for k in keys] + [(HIT, GRIP_F[s], L)], KILL)
    U = curve([(k[0], k[3], *k[4:5]) for k in keys] + [(HIT, GRIP_U[s], L)], KILL)
    return lambda t: P(t) if t < HIT else group(GRIP[s] + TREMBLE(t), t), F, U
UP, BACK = (0, 1, 0), (0, 0, 1)
W, F, U = reach("r", (1.1, (6, 3, 8), UP, BACK), (1.15, (8, 4, 8), UP, BACK, L), (1.25, (15, 17, 9), (.12, 1, 0), (-.5, 0, .8), L), (1.35, (17.5, 23, 9), (.2, 1, .1), (-.7, 0, .7), "out"), (1.55, (17, 20, 6), (.05, .9, -.35), (0, .4, 1)),
                (1.75, (13.4, 24, 6), (-.1, .75, -.6), (.1, .6, .8)), (1.88, (13, 26, 7), (-.15, .7, -.7), (.1, .7, .7)), (2.05, (18.5, 27, 9.5), (.35, .5, -.8), (.2, .8, .5)))
put_hand(c, "r", W, F, U, lambda t: SWALLOW(t) * curve([(0, 0), (1.1, 0), (1.15, .45, L), (1.25, 1, L)])(t))
W, F, U = reach("l", (1.3, (-7, 3, 5), UP, BACK), (1.35, (-9, 6, 4), (0, 1, -.2), (.2, 0, 1), L), (1.5, (-12, 16, -1), (0, .8, -.6), (.6, .3, 1), L), (1.55, (-12, 14, -3), (-.05, .1, -1), (1, .1, 0), L), (1.6, (-11.5, 12.6, -4), (-.1, .08, -1), (1, .1, 0), L),
                (1.76, (-11.5, 12.4, -3.6), (-.1, .1, -1), (1, .1, 0)), (1.9, (-14, 15, 1), (0, .5, -.85), (.4, .8, .4)), (2.05, (-18.5, 20, 9), (-.35, .5, -.8), (-.2, .8, .5)))
put_hand(c, "l", W, F, U, lambda t: SWALLOW(t) * curve([(0, 0), (1.3, 0), (1.35, .45, L), (1.45, 1, L)])(t))
#             base a, tip a, base b, tip b, thumb (splay, curl)
fingers(c, "r", [(0, 70), (1.15, 60), (1.3, 6, L), (1.4, -14), (1.55, 24), (1.65, 6), (1.8, 34), (1.88, 30), (2.05, -12), (HIT, 66, L), (KILL, 66)],
        [(0, 60), (1.15, 60), (1.35, 4), (1.45, 0), (1.6, 40), (1.72, 10), (1.84, 40), (2.05, 10), (HIT, 26, L), (2.2, 36), (KILL, 36)],
        [(0, 70), (1.2, 60), (1.35, -8), (1.48, 0), (1.65, 38), (1.78, 14), (1.88, 46), (2.05, -14), (HIT, 80, L), (KILL, 80)],
        [(0, 60), (1.2, 60), (1.4, 0), (1.55, 12), (1.7, 46), (1.8, 16), (2.05, 12), (HIT, 24, L), (2.25, 38), (KILL, 38)],
        [(0, (0, 30)), (1.35, (30, -20)), (1.7, (10, 20)), (2.05, (34, -24)), (HIT, (-4, 64), L), (KILL, (-4, 64))])
fingers(c, "l", [(0, 70), (1.35, 50), (1.5, -20), (1.6, 8, L), (1.68, 16), (1.76, 4), (1.9, 20), (2.05, -12), (HIT, 58, L), (KILL, 58)],
        [(0, 60), (1.35, 50), (1.5, 0), (1.6, 20, L), (1.7, 25), (1.8, 16), (2.05, 10), (HIT, 38, L), (2.2, 52), (KILL, 52)],
        [(0, 70), (1.35, 50), (1.5, -16), (1.62, 10, L), (1.7, 4), (1.78, 18), (1.92, 10), (2.05, -14), (HIT, 66, L), (KILL, 66)],
        [(0, 60), (1.35, 50), (1.5, 0), (1.62, 24, L), (1.72, 18), (1.8, 34), (2.05, 12), (HIT, 42, L), (2.25, 56), (KILL, 56)],
        [(0, (0, 30)), (1.5, (30, -20)), (1.62, (24, 10), L), (2.05, (34, -24)), (HIT, (-4, 64), L), (KILL, (-4, 64))])
for s, sg in SG.items():
    c.dangle(f"web_{SIDE[s]}_chain", (sg * 14, -6, -4.9), 40, 4, gravity=160, limit=170).dangle(f"web_{SIDE[s]}_chain2", (sg * 14, -11, -4.9), 30, 3, gravity=160, limit=170)
    c.scale(f"web_{SIDE[s]}_chain", (0, 0), (1.25 if s == "r" else 1.85, 0), (1.4 if s == "r" else 2.05, 1 if s == "r" else .7), (2.95, 1 if s == "r" else .7), (3.05, 0), (KILL, 0))

def sparks(c, *bursts):
    """Each handful flies once per burst (t0, radius, height, start radius) and spreads on the way."""
    for i in range(SPARKS):
        pos, size = [(0, (0, 0, 0))], [(0, 0)]
        for t0, far, high, r0 in bursts:
            a, t = i * math.tau / SPARKS + t0, t0 + .05 * (i % 3)
            n = 9 + i % 4
            for k in range(n + 1):
                x = k / n
                r = r0 + (far - r0) * (.6 + .5 * h("sr", i, t0)) * (1 - (1 - x) ** 2)
                y = 3 + high * (.6 + .5 * h("sy", i, t0)) * 4 * x * (1 - x) * (1 - .25 * x)
                pos.append((t + k * .05, (r * math.cos(a + .5 * x), y, r * math.sin(a + .5 * x)), "hold" if k == 0 else L))
                size.append((t + k * .05, 0 if k == n else .5 + 1.1 * math.sin(math.pi * min(1, .25 + .7 * x)), "hold" if k == 0 else L))
        c.pos(nth("sparks", i), *pos); c.scale(nth("sparks", i), *size)
sparks(c, (SLAM, 27, 5, 21), (1.15, 20, 26, 8), (HIT, 24, 14, 10), (SHUT, 30, 17, 14))
c.done(trim=True)

# ================================================================ idle: caught, the hands squeeze, the fire breathes
c = Clip(M, "idle", IDLE, loop=True)
FEET_I = lambda t: V(.3 * math.sin(math.tau * t / IDLE), 13.4 + 1.1 * math.sin(math.tau * t / IDLE), 0)
leaves(c, lambda t: V(WIDE + 1.6 * math.sin(math.tau * t / IDLE), WIDE + 1.6 * math.sin(math.tau * t / IDLE - .8), 0))
c.put("victim", "position", np.array([FEET_I(t) for t in c.times]))
c.rot("victim_head", (0, (-4, 0, 9)), (1.5, (-9, 0, 5)), (IDLE, (-4, 0, 9)))
for q, sg in (("right", 1), ("left", -1)):
    c.rot(f"victim_{q}_arm", (0, (10, 0, 4 * sg))); c.rot(f"victim_{q}_shin", (0, (-16, 0, 0))); c.rot(f"victim_{q}_leg", (0, (6 + 5 * sg, 0, 3 * sg))); c.sway(f"victim_{q}_leg", rot=(5, 0, 0), phase=.2 + .15 * sg)
c.dangle("victim_scarf", (2, 11, 2.6), 45, 5)
for s, sg in SG.items():
    put_hand(c, s, lambda t, s=s: FEET_I(t) + GRIP[s], lambda t, s=s: GRIP_F[s], lambda t, s=s: GRIP_U[s], lambda t: 1)
    sq = lambda a, d, p: [(0, a), (.7 + p, a + d), (1.6 + p, a - d), (IDLE, a)]
    curl = (66, 36, 80, 38) if s == "r" else (58, 52, 66, 56)
    fingers(c, s, sq(curl[0], 2, 0), sq(curl[1], 6, .1), sq(curl[2], 2, .3), sq(curl[3], 6, .4), [(0, (-4, 64)), (1.2, (-4, 58)), (IDLE, (-4, 64))])
    c.dangle(f"web_{SIDE[s]}_chain", (sg * 14, -6, -4.9), 40, 4, gravity=160, limit=170).dangle(f"web_{SIDE[s]}_chain2", (sg * 14, -11, -4.9), 30, 3, gravity=160, limit=170)
c.scale("crack", (0, (1, 0, 1)))
c.scale("fire", (0, (1, .8, 1)), (.5, (1.01, 1.05, 1.01)), (1.0, (1, .75, 1)), (1.6, (1.02, 1.15, 1.02)), (2.3, (1, .7, 1)), (IDLE, (1, .8, 1)))
c.rot("fire", (0, 0, L), (IDLE, (0, 90, 0), L))
c.hide("eyes")
for i in range(SPARKS):
    a, r = i * math.tau / SPARKS, 7 + 8 * h("ir", i)
    at = lambda t: (t / IDLE * (1 + i % 2) + i / SPARKS) % 1
    c.put(nth("sparks", i), "position", np.array([(math.cos(a + at(t)) * r, 2 + 38 * at(t), math.sin(a + at(t)) * r) for t in c.times]))
    c.put(nth("sparks", i), "scale", np.array([(1.5 * math.sin(math.pi * at(t)) ** .6 * (at(t) < .97),) * 3 for t in c.times]))
c.done()
fit_victim(M)
M.hitbox(8, 8)                                                         # small: nobody is meant to hit the gate, but ModelEngine asks for one
M.save(OUT)

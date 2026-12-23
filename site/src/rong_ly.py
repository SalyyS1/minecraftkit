"""Ly dynasty dragon (Vietnam, 11th-13th century), after stone reliefs of the period. A piece to look at, for films and pictures:
its loops need 290 bones, too many for a mob on a server.

The body is a meander: its heading swings as a sine of the arc length, which gives the tight
"purse" loops of Ly carvings. Every part is laid out straight along Z and posed by bone rest
rotations, so the model holds its pose without a clip and the clips only add small motion.
"""
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp  # noqa: E402
from rig import arrange  # noqa: E402

GOLD = ramp("7a3410", "a8551a", "cf7f22", "eba935", "f9cf5e", "fff0a8")
RED = ramp("4f0f1a", "7d1a1f", "ab2a20", "d24a28", "ee7a3a", "ffb066")
FLAME = ramp("8c1c1c", "b92c20", "dc4a26", "f2752f", "ffa24a", "ffd27a")
JADE = ramp("0b3a40", "0f5a55", "1c8270", "45ab86", "8cd3a4", "d6f3c8")
CREAM = ramp("b98350", "d9ab70", "f0d09a", "fdeec8")
IVORY = ramp("a98558", "d2b483", "ecd9b0")
FIRE = ramp("d63a1e", "f5752a", "ffb545", "fff0a6", "ffffff")
BLAZE = ramp("9c2412", "cc3c16", "e8601c", "f48a2c", "fcb84c", "ffe08a")
INK = (36, 12, 18, 255)

sin, cos, pi = math.sin, math.cos, math.pi
m = Model("rong_ly")

# ------------------------------------------------------------------ body curve
WAVES = [132, 106, 84, 64, 47, 34]          # arc length of each loop, head to tail
TOTAL = sum(WAVES)
SWING = 101                                  # degrees; above 90 the loops overhang


def phase(s):
    """Loop phase at arc length s; each full loop adds 2 pi."""
    p = 0.0
    for w in WAVES:
        if s <= w:
            return p + 2 * pi * s / w
        s, p = s - w, p + 2 * pi
    return p


def girth(s):
    u = s / TOTAL
    return 11.2 + 2.6 * sin(pi * min(1, u / 0.42)) if u < 0.21 else 2.2 + 11.6 * (1 - (u - 0.21) / 0.79) ** 1.05


def heading(s):
    """World pitch in degrees of the body running tailward; the neck drops away from the head."""
    fade = 1 - 0.22 * (s / TOTAL) ** 2
    return SWING * fade * sin(phase(s))      # positive rx points +Z downwards


segs, s = [], 0.0
while s < TOTAL - 2:
    n = max(2.9, min(6.4, girth(s) * 0.5))
    segs.append((s, n))
    s += n
N = len(segs)
MID = min(range(N), key=lambda i: abs(phase(segs[i][0]) - 2 * pi))   # first crest carries the root
REST = [heading(a + n / 2) for a, n in segs]
SWAY = [16 * sin(2 * pi * (a / TOTAL) * 1.5 + 0.5) for a, _ in segs]  # slow sideways weave

HEAD_Y = 60.0


def mix(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def body_ramp(u):
    k = round(max(0.0, min(1.0, (u - 0.25) / 0.7)) * 8) / 8
    return [mix(a, b, k) for a, b in zip(GOLD, RED)]


def body_paint(t, u, cy):
    r = body_ramp(u)

    def paint(f, p, a, b, w, hh):
        y, z = (p[1] - cy) / t, p[2]
        if y < -0.27:
            return pick(CREAM, 2.6 + 4 * (y + 0.27) - (1.3 if z % 3 < 0.6 else 0))
        if y < -0.27 + 1.1 / t:
            return pick(GOLD, 5 if z % 2 < 1 else 1)                  # beaded seam
        row = math.floor(p[1] / 1.5)
        arc = (z + 1.5 * (row % 2)) % 3
        scale = -1.1 if arc < 0.6 else 0.5 if arc > 1.9 and p[1] % 1.5 > 0.7 else 0
        if y > 0.36:
            scale -= 0.7
        return pick(r, 2.7 + 2.6 * y + scale)
    return paint


def fin_paint(cy, t, tall, z0, n, u):
    r = [mix(a, b, 0.75) for a, b in zip(body_ramp(u), RED)]

    def paint(f, p, a, b, w, hh):
        y = (p[1] - cy - t / 2) / tall
        x = ((p[2] - z0) / n * 2) % 1
        top = 0.3 + 0.7 * x
        return CLEAR if y > top else pick(GOLD, 4.4) if y < 0.18 else pick(r, 2 + 3 * y)
    return paint


m.bone("root", (0, HEAD_Y, segs[MID][0]))
rot = {}                                     # bone -> rest rotation


def bone(name, origin, parent, r=(0, 0, 0)):
    rot[name] = r
    m.bone(name, origin, parent, tuple(round(a, 3) for a in r))


def spine_local(i, world, sway):
    """Rotation of segment i relative to the neighbour nearer to the root."""
    if i == MID:
        return world[i], sway[i]
    j = i - 1 if i > MID else i + 1
    return world[i] - world[j], sway[i] - sway[j]


for i in list(range(MID, N)) + list(range(MID - 1, -1, -1)):
    a, n = segs[i]
    parent = "root" if i == MID else f"body_{i - 1 if i > MID else i + 1}"
    dx, dy = spine_local(i, REST, SWAY)
    joint = a if i >= MID else a + n
    bone(f"body_{i}", (0, HEAD_Y, joint), parent, (dx, dy, 0))
    t, u = girth(a + n / 2), a / TOTAL
    paint = body_paint(t, u, HEAD_Y)
    w, tall = t * 0.92, t
    lap = 0.35
    for name, hw, hh in (("core", w * 0.34, tall / 2), ("flank", w / 2, tall * 0.33)):
        m.cube(f"body_{i}", name, (-hw, HEAD_Y - hh, a - lap), (hw, HEAD_Y + hh, a + n + lap), paint)
        # A turned copy at the joint closes the wedge that opens on the outside of the bend.
        if abs(dx) > 9:
            deep = min(n, hh * 0.85)
            m.cube(f"body_{i}", name + "_knuckle", (-hw + 0.03, HEAD_Y - hh, joint - deep / 2), (hw - 0.03, HEAD_Y + hh, joint + deep / 2),
                   paint, rot=("x", -22.5 if dx > 0 else 22.5), origin=(0, HEAD_Y, joint))
    fin = 1.2 + t * 0.24
    m.cube(f"body_{i}", "fin", (0, HEAD_Y + t / 2 - 0.4, a - 0.4), (0, HEAD_Y + t / 2 + fin, a + n + 0.4), fin_paint(HEAD_Y, t, fin, a, n, u))


# ------------------------------------------------------------------ flame locks
def lock_paint(start, total, half, r, tongues, axis, seed, strands=2.2, round_tip=0.0):
    """A flame-edged lock running along +Z: parallel strands and a rim that breaks into tongues."""
    def paint(f, p, a, b, w, hh):
        k = max(0.0, (p[2] - start[2]) / total)
        if k >= 1:
            return CLEAR
        off = (p[axis] - start[axis]) / half
        env = min(1, 0.6 + 2.4 * k) * (1 - k ** (2.4 + round_tip)) ** 0.8
        saw = (k * tongues + (0.5 if off > 0 else 0)) % 1
        edge = env * (0.66 + 0.34 * saw)
        if abs(off) > edge:
            return CLEAR
        line = sin((off / max(env, 0.2)) * pi * strands + seed + k * 3)
        rim = 1.3 if abs(off) > edge - 0.9 / half else 0
        return pick(r, 2.2 + 1.2 * line + 1.4 * k + rim)
    return paint


CHAINS = {}


def lock(name, parent, start, links, step, half, r, base, curl=(), yaw=0, tongues=4, amp=5, lag=0.7, seed=0.0, glow=False, flat=0.6, round_tip=0.0):
    """Chain of bones carrying one lock. base = first pitch, curl = pitch added at each later link."""
    total = links * step
    CHAINS[name] = (links, amp, lag, seed)
    for i in range(links):
        z = start[2] + i * step
        r_i = (base, yaw, 0) if i == 0 else (curl[(i - 1) % len(curl)] if curl else 0, 0, 0)
        bone(f"{name}_{i}", (start[0], start[1], z), parent if i == 0 else f"{name}_{i - 1}", r_i)
        for tag, ax, hw in (("tall", 1, half), ("flat", 0, half * flat)):
            if not hw:
                continue
            lo, hi = [start[0], start[1], z - 0.3], [start[0], start[1], z + step + 0.3]
            lo[ax] -= hw
            hi[ax] += hw
            m.cube(f"{name}_{i}", tag, lo, hi, lock_paint(start, total, hw, r, tongues, ax, seed, round_tip=round_tip), glow=glow)


# ------------------------------------------------------------------ head
HY = HEAD_Y + 1.5
HEAD_PITCH = 13                              # world pitch of the head; positive lifts the snout
bone("head", (0, HEAD_Y, 1), "body_0", (HEAD_PITCH - REST[0], -SWAY[0], 0))


def at(x, y, z):
    return (x, HY + y, z)


def skin(r=GOLD, base=2.9, lo=-3.0, hi=8.0, line=0.0):
    def paint(f, p, a, b, w, hh):
        y = (p[1] - HY - lo) / (hi - lo)
        row = math.floor(p[1] / 2)
        spot = -0.8 if line and (p[2] + 2 * (row % 2)) % 4 < 0.6 else 0
        if f == "up":
            edge = 1 if a in (0, w - 1) else 0
            return pick(r, base + 0.1 + edge + (-1.2 if (abs(p[0]) + p[2] * 0.25) % 2 < 0.7 else 0.3 * sin(p[2] * 0.9)))
        rim = 0.7 if f != "down" and b == 0 else 0
        return pick(r, base - 1 + 2.2 * y + spot + rim)
    return paint


def lip(f, p, a, b, w, hh):
    return pick(RED, 3.6 if b == 0 else 2.4) if f not in ("down", "up") else pick(RED, 1.2)


def teeth(y0, tall, up):
    def paint(f, p, a, b, w, hh):
        along = p[2] if f in ("east", "west") else p[0]
        y = (p[1] - y0) / tall
        y = y if up else 1 - y
        return CLEAR if y > 1 - 1.5 * abs((along % 2) - 1) else pick(IVORY, 2.2 - 1.4 * y if y > 0.2 else 0.4)
    return paint


def box(name, lo, hi, paint, b="head", **k):
    m.cube(b, name, at(*lo), at(*hi), paint, **k)


box("skull", (-5.5, -3, -10), (5.5, 7.5, 3), skin(line=1))
box("crown", (-3.4, 7, -9), (3.4, 8.8, 2), skin(base=3))
box("cheek", (-7, -3.5, -7.5), (7, 3, 0.5), skin(line=1, base=2.6))
box("snout", (-4.4, 0, -23), (4.4, 4.6, -9.5), skin(line=1))
box("bridge", (-2.2, 4.2, -22), (2.2, 6, -8), skin(base=3.2))
box("nose", (-4.2, 0.4, -28), (4.2, 5, -22.5), skin(base=3.2))
box("nose_top", (-2.6, 4.2, -28), (2.6, 6.2, -24), skin(base=3.6), rot=("x", 22.5))
box("lip", (-5, -1.6, -28.6), (5, 0.6, -8), lip)
box("teeth_side_l", (5, -3.8, -27), (5, -1.5, -10), teeth(HY - 3.8, 2.3, False))
box("teeth_side_r", (-5, -3.8, -27), (-5, -1.5, -10), teeth(HY - 3.8, 2.3, False))
box("teeth_front", (-5, -3.8, -28.2), (5, -1.5, -28.2), teeth(HY - 3.8, 2.3, False))


def tusk(f, p, a, b, w, hh):
    return pick(IVORY, 2 - 1.6 * b / hh)


def nostril(f, p, a, b, w, hh):
    if f == "north" and b >= hh - 2 and w // 2 - 1 <= a <= w // 2:
        return RED[0]
    return pick(GOLD, 4.6 - 2.2 * b / hh) if f != "up" else pick(GOLD, 4)


EYE = ramp("7a2a10", "c4541a", "e88a26", "f6bb4a")


def eye(f, p, a, b, w, hh):
    x, y = a + 0.5 - w / 2, b + 0.5 - hh / 2
    if f in ("up", "down", "south"):
        return pick(RED, 1)
    if abs(x) < 1.1 and abs(y) < 4:
        return INK                                             # upright slit pupil
    return pick(EYE, 3.2 - math.hypot(x, y) * 0.55 - (0.8 if b == 0 else 0))


def curl(f, p, a, b, w, hh):
    x, y = a + 0.5 - w / 2, b + 0.5 - hh / 2
    d, turn = math.hypot(x, y), math.atan2(y, x)
    if d > min(w, hh) / 2 + 0.2:
        return CLEAR
    return pick(GOLD, 4.8 if (d / 1.5 - turn / pi) % 2 < 1 else 1.2)


for sgn, side in ((1, "l"), (-1, "r")):
    def sbox(name, lo, hi, paint, **k):
        x = sorted((lo[0] * sgn, hi[0] * sgn))
        box(f"{name}_{side}", (x[0], *lo[1:]), (x[1], *hi[1:]), paint, **k)
    sbox("tusk", (4.4, -7, -26), (5.9, -1.5, -24), tusk)
    sbox("tusk_back", (4.5, -5, -13), (5.7, -1.5, -11.4), tusk)
    sbox("nostril", (1.6, 1.4, -29.4), (4.8, 4.4, -25.4), nostril)
    sbox("nose_scroll", (4.9, 0.8, -29.2), (4.9, 5.8, -24.2), curl)
    sbox("snout_ridge", (3.4, 3.6, -21), (5, 5.4, -10), skin(RED, 4))
    sbox("socket", (4.8, 0.6, -12.6), (8.6, 9, -3.6), skin(RED, 2.6))
    sbox("eye", (5.2, 2.8, -13.8), (10, 8.4, -7.4), eye, glow=True)
    sbox("brow", (4.4, 8, -15.2), (10.8, 9.8, -6.6), skin(RED, 4), rot=("x", -22.5))
    sbox("brow_rim", (5.4, 9.5, -14), (9.8, 10.8, -6), skin(GOLD, 4), rot=("x", -22.5))
    lock(f"brow_{side}", "head", at(sgn * 7.6, 10.6, -8), 3, 5.4, 3.8, FLAME, -34, (14, -18), yaw=sgn * 18, tongues=2.5, amp=3, seed=0.7, flat=0.8)
    sbox("temple", (5, 0, -4.4), (8, 7.4, 2), skin(line=1, base=2.6))
    sbox("curl", (8.2, 0.6, -4.2), (8.2, 7, 2.2), curl)
    # Layered cheek mane, spread like a wing.
    for k in range(7):
        tilt = -52 + 17 * k
        long = 5 + (k in (2, 3, 4)) + (k == 3)
        lock(f"mane_{side}{k}", "head", at(sgn * (5.6 + 0.5 * (k % 2)), 5.4 - 1.4 * k, -1.5 + 0.4 * k), 3, long * 1.5, 3.5, JADE,
             tilt, (-13,), yaw=sgn * (20 + 5 * (k % 3)), tongues=2.5, amp=4, seed=k * 0.9 + sgn, flat=0.55)
    # Whisker ribbon from the snout and a small ear flame.
    lock(f"whisker_{side}", "head", at(sgn * 5.2, 2.2, -24.5), 7, 5, 2.2, FLAME, 14, (-16, 10, 22, 12, -20, -24), yaw=sgn * 40, tongues=3, amp=7, seed=sgn, flat=0.8)
    lock(f"ear_{side}", "head", at(sgn * 5, 7.6, -2), 3, 4.4, 3, GOLD, -42, (12, -26), yaw=sgn * 30, tongues=2, amp=3, seed=2)
    # Long streamers that echo the loops of the body.
    lock(f"streamer_{side}", "head", at(sgn * 2.6, 7.4, 0), 12, 7.6, 5.2, FLAME if sgn > 0 else JADE, -44 if sgn > 0 else -30,
         (24, 26, 14, -22, -30, -24, 10, 26, 24, -6, -22) if sgn > 0 else (12, 24, 24, 4, -20, -28, -18, 14, 24, 16, -14),
         yaw=sgn * 9, tongues=7, amp=6, lag=0.55, seed=1.5 * sgn, flat=0.7)

# Broad leaf-shaped flame crest rising from the upper lip.
lock("crest", "head", at(0, 6.4, -25), 5, 5.4, 9.4, FLAME, -108, (-10, 6, 20, 24), tongues=6, amp=3.5, seed=0.4, flat=0.36, round_tip=0.9)
lock("crest_core", "crest_0", at(0, 6.4, -25), 4, 6, 4, GOLD, 0, (-9, 10, 20), tongues=4, amp=0, seed=1.2, flat=1.0, round_tip=0.8)

JAW = -33
bone("jaw", at(0, -2.4, -5), "head", (JAW, 0, 0))
box("jaw_bone", (-4.4, -6.4, -23), (4.4, -3.2, -2), skin(GOLD, 2.6, -8, -2), b="jaw")
box("jaw_tip", (-3.8, -6, -26), (3.8, -2.6, -22), skin(GOLD, 3.2, -8, -2), b="jaw")
box("jaw_lip", (-5, -3.8, -25), (5, -2.2, -6), lip, b="jaw")
for x, side in ((4.6, "l"), (-4.6, "r")):
    box(f"jaw_teeth_{side}", (x, -2.4, -24), (x, -0.4, -9), teeth(HY - 2.4, 2, True), b="jaw")
    box(f"jaw_tusk_{side}", (x - 0.7, -2.6, -25.2), (x + 0.7, 1.4, -23.6), lambda f, p, a, b, w, hh: pick(IVORY, 0.4 + 1.8 * (1 - b / hh)), b="jaw")
box("jaw_teeth_front", (-4, -2.4, -25.6), (4, -0.4, -25.6), teeth(HY - 2.4, 2, True), b="jaw")
tongue = lambda f, p, a, b, w, hh: pick(RED, 4.4 if abs(p[0]) > 0.6 else 3)  # noqa: E731
box("tongue", (-2.4, -2.6, -17), (2.4, -1.6, -5), tongue, b="jaw")
bone("tongue_tip", at(0, -2.1, -17), "jaw", (24, 0, 0))
box("tongue_tip", (-1.8, -2.5, -23), (1.8, -1.6, -16.7), tongue, b="tongue_tip")
for k, (x, tilt, long) in enumerate(((0, 62, 6.5), (2.6, 44, 5.5), (-2.6, 44, 5.5))):
    lock(f"beard_{k}", "jaw", at(x, -5.6, -20 + 2 * abs(x)), 4, long, 3, JADE, tilt, (-14, -20, -16), yaw=8 * x, tongues=3, amp=6, seed=k)

bone("pearl", at(0, -7.4, -21), "head")
for k, (a, b_, c) in enumerate(((3.4, 2.2, 2.2), (2.2, 3.4, 2.2), (2.2, 2.2, 3.4), (2.9, 2.9, 1.3), (1.3, 2.9, 2.9), (2.9, 1.3, 2.9))):
    box(f"pearl_{k}", (-a, -7.4 - b_, -21 - c), (a, -7.4 + b_, -21 + c), lambda f, p, u, v, w, hh: pick(FIRE, 3.1 - 1.4 * v / hh + (0.6 if u < w / 2 else 0)), b="pearl", glow=True)


# ------------------------------------------------------------------ legs
def limb(base):
    def paint(f, p, a, b, w, hh):
        if f == "south":
            return pick(CREAM, 2.4 - (1 if p[1] % 2 < 0.6 else 0))
        row = math.floor(p[1] / 1.5)
        return pick(GOLD, base + 1.4 * (0.5 - b / hh) - (1 if (p[2] + 1.5 * (row % 2)) % 3 < 0.6 else 0))
    return paint


LEGS = {}


def leg(name, i, sgn, scale, pose):
    """pose = world pitch of thigh, shin and foot; 0 hangs straight down, positive swings forward."""
    a, n = segs[i]
    t = girth(a)
    z, y, x = a + n / 2, HEAD_Y - t * 0.12, sgn * (t * 0.4)
    thigh, shin = 15 * scale, 16 * scale
    LEGS[name] = pose
    bone(f"{name}_thigh", (x, y, z), f"body_{i}", (pose[0] - REST[i], -SWAY[i] + sgn * 10, 0))
    q = limb(3)

    def part(b, tag, lo, hi, paint=q, **k):
        m.cube(f"{name}_{b}", tag, (x + lo[0] * scale, y + lo[1] * scale, z + lo[2] * scale), (x + hi[0] * scale, y + hi[1] * scale, z + hi[2] * scale), paint, **k)
    part("thigh", "haunch", (-2.9, -6.8, -4.8), (2.9, 2.8, 4.8))
    part("thigh", "haunch_turn", (-2.8, -6.6, -4.6), (2.8, 2.6, 4.6), rot=("x", 45))
    part("thigh", "haunch_low", (-2.5, -11.5, -3.8), (2.5, -6, 3.8))
    part("thigh", "scroll", (3.05 * sgn, -6.6, -4.6), (3.05 * sgn, 2.6, 4.6), curl)
    part("thigh", "thigh", (-2, -16, -2.7), (2, -7, 2.7))
    bone(f"{name}_shin", (x, y - thigh, z), f"{name}_thigh", (pose[1] - pose[0], 0, 0))
    part("shin", "knee", (-2.3, -17.4, -2.6), (2.3, -12.6, 2.6), limb(3.8))
    part("shin", "calf", (-2, -24, -2.4), (2, -16, 2.6))
    part("shin", "shin", (-1.6, -32, -1.8), (1.6, -22, 1.8))
    bone(f"{name}_foot", (x, y - thigh - shin, z), f"{name}_shin", (pose[2] - pose[1], 0, 0))
    part("foot", "palm", (-2.6, -33.4, -3.4), (2.6, -29.6, 2), limb(3.6))
    claw = lambda f, p, a_, b_, w, hh: pick(IVORY, 2.2 - 1.2 * b_ / hh)  # noqa: E731
    for k, (cx, turn) in enumerate(((0, 0), (2, -20), (-2, 20))):
        toe = f"{name}_toe{k}"
        bone(toe, (x + cx * scale, y - 31.6 * scale, z - 2.6 * scale), f"{name}_foot", (0, turn, 0))
        part(f"toe{k}", "toe", (cx - 0.9, -32.4, -8), (cx + 0.9, -30.2, -2), limb(4.2))
        part(f"toe{k}", "claw", (cx - 0.6, -32.4, -12), (cx + 0.6, -31, -7.4), claw, rot=("x", -22.5))
        part(f"toe{k}", "hook", (cx - 0.45, -36.2, -12), (cx + 0.45, -32.8, -10.8), claw, rot=("x", 22.5))
    part("foot", "spur", (-0.6, -32.6, 1.6), (0.6, -31.4, 5.6), claw, rot=("x", 22.5))
    # Flame ribbon streaming from the elbow.
    lock(f"{name}_flame", f"{name}_shin", (x, y - thigh, z + 1.5 * scale), 6, 5.4 * scale, 3.4 * scale, FLAME, -pose[1] - 14, (-22, 20, 28, -16, -26), yaw=sgn * 12, tongues=4, amp=7, seed=sgn + i, flat=0.7)


def valley(k):
    """Segment at the bottom of loop k, where the legs grow."""
    return min(range(N), key=lambda i: abs(phase(segs[i][0]) - (2 * k + 1) * pi))


FRONT, HIND = valley(0), valley(1)
leg("arm_l", FRONT, 1, 1.2, (38, 92, 60))
leg("arm_r", FRONT, -1, 1.2, (-34, 34, 0))
leg("leg_l", HIND, 1, 1.1, (46, -22, 14))
leg("leg_r", HIND, -1, 1.1, (-30, -74, -34))
tip = segs[-1][0] + segs[-1][1]
lock("tail_flame", f"body_{N - 1}", (0, HEAD_Y, tip - 1.5), 5, 5, 4.4, FLAME, 0, (-16, -20, 14, 20), tongues=5, amp=8, seed=3, flat=0.6)

# ------------------------------------------------------------------ roar effects
BLAST = 9
for k in range(BLAST):
    a = 2 * pi * k / BLAST
    lock(f"fx_ray{k}", "head", at(0, -6, -24), 1, 33, 5, BLAZE, 180 - 40 * sin(a) + 7 * sin(a * 2) - 5 * sin(a), yaw=-46 * cos(a), tongues=4, amp=0, seed=k, glow=True, flat=0.7)


def ring_paint(f, p, a, b, w, hh):
    x, y = a + 0.5 - w / 2, b + 0.5 - hh / 2
    d, turn = math.hypot(x, y) / (w / 2), math.atan2(y, x)
    edge = 0.84 + 0.14 * ((turn * 14 / pi) % 1)
    return pick(FIRE, 4.4 - 5 * abs(d - 0.76) / 0.12 * 0.5) if 0.66 < d < edge else CLEAR


bone("fx_ring", at(0, -6, -30), "head")
box("ring", (-13, -19, -30), (13, 7, -30), ring_paint, b="fx_ring", glow=True)
FX = [f"fx_ray{k}_0" for k in range(BLAST)] + ["fx_ring"]


# ------------------------------------------------------------------ motion
def bake(name, length, loop, count, pose, extra=None):
    """Sample pose(t) -> (spine pitch deltas, sway deltas, {bone: delta}, root offset) into keys."""
    tracks = {}
    for k in range(count + 1):
        t = length * k / count
        d, w, more, lift = pose(t)
        for i in range(N):
            dx, dy = spine_local(i, d, w)
            tracks.setdefault(f"body_{i}", {}).setdefault("rotation", []).append((t, (dx, dy, 0)))
        for b, r in more.items():
            tracks.setdefault(b, {}).setdefault("rotation", []).append((t, r))
        tracks.setdefault("root", {}).setdefault("position", []).append((t, lift))
    for b, chans in (extra or {}).items():
        tracks.setdefault(b, {}).update(chans)
    for b in FX:
        tracks.setdefault(b, {}).setdefault("scale", [(0, (0, 0, 0), "step"), (length, (0, 0, 0), "step")])
    m.clip(name, length, loop, tracks)


def ripple(clock, pitch, sway, gain=1.0):
    d = [pitch * sin(2 * pi * a / 150 - clock) * (0.45 + 0.75 * a / TOTAL) for a, _ in segs]
    w = [sway * sin(2 * pi * a / 210 - clock + 1) * (0.4 + 0.8 * a / TOTAL) for a, _ in segs]
    more = {}
    for name, (links, amp, lag, seed) in CHAINS.items():
        for i in range(links):
            if amp:
                more[f"{name}_{i}"] = (gain * amp * (0.5 + 0.18 * i) * sin(clock * 1 - lag * i - seed), gain * amp * 0.5 * sin(clock - lag * i - seed + 1.4), 0)
    return d, w, more


def settle(d, w, more, nod=0.0, look=0.0):
    """Keep the head and feet steady while the body moves under them."""
    more["head"] = (nod - d[0], look - w[0], 0)
    return more


def step_legs(more, d, clock, swing):
    for name, off in (("arm_l", 0), ("arm_r", pi), ("leg_l", pi), ("leg_r", 0)):
        i = FRONT if name.startswith("arm") else HIND
        a = swing * sin(clock + off)
        more[f"{name}_thigh"] = (a - 0.6 * d[i], 0, 0)
        more[f"{name}_shin"] = (0.8 * swing * sin(clock + off - 0.9), 0, 0)
        more[f"{name}_foot"] = (0.7 * swing * sin(clock + off - 1.7), 0, 0)


def idle(t, T=5.0):
    c = 2 * pi * t / T
    d, w, more = ripple(c, 7, 6)
    settle(d, w, more, 3 * sin(c - 0.5), 4 * sin(c + 0.6))
    step_legs(more, d, c, 5)
    more["jaw"] = (3 * sin(c - 1), 0, 0)
    more["tongue_tip"] = (8 * sin(2 * c), 0, 0)
    return d, w, more, (0, 2.4 * sin(c), 0)


def fly(t, T=1.8):
    c = 2 * pi * t / T
    d, w, more = ripple(c, 14, 10, 2.0)
    settle(d, w, more, 5 * sin(c - 0.5), 4 * sin(c))
    step_legs(more, d, c, 20)
    more["jaw"] = (8 + 5 * sin(c), 0, 0)
    more["tongue_tip"] = (10 * sin(c), 0, 0)
    return d, w, more, (0, 4 * sin(c + 0.4), 0)


def track(keys, t):
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return x + (y - x) * k * k * (3 - 2 * k)
    return keys[-1][1]


REAR = [(0, 0), (0.95, -1), (1.1, -1), (1.3, 1.15), (1.5, 0.9), (2.3, 0.95), (3.4, 0)]


def roar(t, T=3.4):
    c = 2 * pi * t / T
    p = track(REAR, t)
    d, w, more = ripple(c, 7, 6, 1 + 0.5 * max(0, p))
    shake = sin(t * 46) * track([(0, 0), (1.2, 0), (1.35, 1), (2.1, 0.5), (2.6, 0), (3.4, 0)], t)
    near = [max(0.0, 1 - a / 95) for a, _ in segs]
    d = [x + 17 * p * n * n for x, n in zip(d, near)]     # the neck coils, then uncoils forward
    w = [x + 1.5 * shake * n for x, n in zip(w, near)]
    settle(d, w, more, 3 * sin(c - 0.5) + (22 * p if p < 0 else 15 * p) + 1.6 * shake, 4 * sin(c + 0.6) + 2 * shake)
    step_legs(more, d, c, 5)
    more["arm_l_thigh"] = tuple(a + b for a, b in zip(more["arm_l_thigh"], (24 * p, 0, 0)))
    more["jaw"] = (3 * sin(c - 1) + (24 * -p if p < 0 else -14 * p) + 2 * shake, 0, 0)
    more["tongue_tip"] = (8 * sin(2 * c) + 14 * max(0, p), 0, 0)
    for i in range(5):
        x, y, z = more[f"crest_{i}"]
        more[f"crest_{i}"] = (x + (7 if p < 0 else -5) * p, y, z)
    return d, w, more, (0, 2.4 * sin(c) + 3 * p, 3 * p if p < 0 else -5 * p)


bake("idle", 5.0, "loop", 10, idle)
bake("fly", 1.8, "loop", 8, fly)
burst = {}
for k in range(BLAST):
    t0 = 1.2 + 0.03 * (k * 4 % BLAST)
    burst[f"fx_ray{k}_0"] = {"scale": [(0, (0, 0, 0), "step"), (t0, (0.2, 0.2, 0.1), "linear"), (t0 + 0.14, (1, 1, 1), "linear"), (t0 + 0.55, (0.85, 0.85, 1.25), "linear"),
                                       (t0 + 0.8, (0.3, 0.3, 0.9), "linear"), (t0 + 0.95, (0, 0, 0), "linear"), (3.4, (0, 0, 0), "step")]}
burst["fx_ring"] = {"scale": [(0, (0, 0, 0), "step"), (1.2, (0.2, 0.2, 0.2), "linear"), (1.45, (1.5, 1.5, 1.5), "linear"), (1.75, (2.3, 2.3, 2.3), "linear"), (1.8, (0, 0, 0), "step"), (3.4, (0, 0, 0), "step")],
                    "position": [(0, (0, 0, 0)), (1.2, (0, 0, 0), "linear"), (1.8, (0, 0, -22), "linear"), (3.4, (0, 0, -22), "linear")],
                    "rotation": [(0, (0, 0, 0), "linear"), (3.4, (0, 0, 180), "linear")]}
burst["pearl"] = {"scale": [(0, (1, 1, 1)), (0.95, (0.7, 0.7, 0.7)), (1.25, (1.7, 1.7, 1.7)), (1.9, (1.25, 1.25, 1.25)), (3.4, (1, 1, 1))]}
bake("roar", 3.4, "once", 20, roar, burst)

# The tree in the file. The bone that carries everything lies on the first crest of the body. From there the neck runs forward to
# the head, the body backward to the hind legs, and the tail goes on from them. A lock of hair is a chain: its first bone moves the rest.
def chain(names, links, deep):
    """Tree lines for bones that hang on each other."""
    return [("  " * (deep + i)) + f"{new} = {old}" for i, (new, old) in enumerate(zip(names, links))]


def count(name, n):
    return [name + (str(i + 1) if i else "") for i in range(n)]


def limb_lines(name, old, deep):
    """Leg, foot with its claws, and the flame that streams from the elbow."""
    pad = "  " * deep
    return [f"{pad}{name}_leg = {old}_thigh", f"{pad}  {name}_shin = {old}_shin", f"{pad}    {name}_foot = {old}_foot + {old}_toe0",
            f"{pad}      {name}_claw = {old}_toe1", f"{pad}      {name}_claw2 = {old}_toe2", *chain(count(f"{name}_flame", 6), [f"{old}_flame_{i}" for i in range(6)], deep + 2)]


def head_lines(deep):
    pad = "  " * deep
    out = [f"{pad}head", f"{pad}  jaw", f"{pad}    tongue_tip", *[q for k in range(3) for q in chain(count(("beard", "beard_left", "beard_right")[k], 4), [f"beard_{k}_{i}" for i in range(4)], deep + 2)], f"{pad}  pearl"]
    out += [f"{pad}  crest = crest_0", *chain(count("crest_gold", 4), [f"crest_core_{i}" for i in range(4)], deep + 2), *chain(count("crest", 5)[1:], [f"crest_{i}" for i in range(1, 5)], deep + 2)]
    for s, side in (("l", "left"), ("r", "right")):
        for new, old in (("brow", "brow"), ("ear", "ear"), ("whisker", "whisker"), ("hair", "streamer")):
            links = [b for b in m.bones if re.fullmatch(rf"{old}_{s}_\d+", b)]
            out += chain(count(f"{side}_{new}", len(links)), links, deep + 1)
        for k in range(7):
            out += chain([f"{side}_mane{k + 1}{end}" for end in ("", "_mid", "_tip")], [f"mane_{s}{k}_{i}" for i in range(3)], deep + 1)
    out += [f"{pad}  roar_fire", *[f"{pad}    {new} = fx_ray{k}_0" for k, new in enumerate(count("flame", BLAST))], f"{pad}    ring = fx_ring"]
    return out


def tree():
    out = ["hitbox [64 130 100]", "dragon = root"]
    spine = [*zip(count("body", HIND - MID + 1), range(MID, HIND + 1)), *zip(count("tail", N - 1 - HIND), range(HIND + 1, N))]
    neck = [*zip(count("neck", MID), range(MID - 1, -1, -1))]
    # what hangs on a link comes before the next link, so that the long chains stay readable
    for deep, (new, i) in enumerate(spine, 1):
        out.append("  " * deep + f"{new} = body_{i}")
        if i == HIND:
            out += limb_lines("hind_left", "leg_l", deep + 1) + limb_lines("hind_right", "leg_r", deep + 1)
    out += chain(count("tail_flame", 5), [f"tail_flame_{i}" for i in range(5)], len(spine) + 1)
    at_mid = 2                                            # the neck hangs on the first bone of the body
    for deep, (new, i) in enumerate(neck, at_mid):
        out.append("  " * deep + f"{new} = body_{i}")
        if i == FRONT:
            out += limb_lines("front_left", "arm_l", deep + 1) + limb_lines("front_right", "arm_r", deep + 1)
    return "\n".join(out + head_lines(len(neck) + at_mid))


# On a server the model stands on the entity: its middle over the origin, the lowest loop just above the ground.
for thing in [*m.bones.values(), *m.cubes]:
    for key in {"origin", "from", "to"} & thing.keys():
        thing[key] = [thing[key][0], thing[key][1] + 32, thing[key][2] - 166]

if __name__ == "__main__":
    print("  clips:", *(f"{name} {length}" for name, length in arrange(m, tree()).items()))
    m.save(HERE.parent / "models" / "rong_ly.bbmodel")

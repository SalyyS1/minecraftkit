"""Red Light: a crossroads that stopped obeying. A road-works giant whose head is a traffic light on a mast.

The lamp tells the player what comes next: green is safe, yellow is the wind-up, red is the hit.
Run `python3 -B boss_modern.py`; it writes ../models/boss_modern.bbmodel. Units: 16 = one block, front is north (-Z).
"""
import math
import os

from bossb_craft import CLEAR, HERE, Craft, Limb, Motion, Spring, ankle, arrange, fight, h, pick, ramp

BLOCKOUT = bool(os.environ.get("BLOCKOUT"))     # one flat colour, to judge the silhouette
m = Craft("boss_modern", density=2)

# ---------------------------------------------------------------- colours, dark to light
YELLOW = ramp("8a4a12", "c07a16", "e8a21c", "f8c02e", "ffdf6a")
STEEL = ramp("1c1f28", "2b303c", "3f4654", "5b6474", "8390a0", "b4c0ca")
TAR = ramp("15151b", "1f2028", "2b2c36", "393b47", "4c4f5c")
ROAD = ramp("26262d", "33343c", "42434c", "55565f", "6d6e75")
CHROME = ramp("4a5566", "77869a", "a9b7c6", "dbe5ea", "ffffff")
WHITE = ramp("9a9aa6", "c3c3c8", "e4e2de", "faf6ec")
RED = ramp("5c1018", "96161c", "cf2a22", "ee5236", "ff8d62")
RUST = ramp("4a2116", "71351b", "985024", "bb6e33")
COPPER = ramp("5e2a18", "8f4520", "c26a2e", "e89a4c", "ffcb84")
L_RED = ramp("b3101a", "ee2a24", "ff6a48", "ffc09a", "fff4e4")
L_AMB = ramp("c25a08", "f48c12", "ffb930", "ffe07a", "fff8d8")
L_GRN = ramp("0a8a5a", "17c478", "56f09a", "aaffc4", "f0fff4")
L_CYA = ramp("1560c0", "2c98ee", "62ccff", "b0f0ff", "f4ffff")
HEAT = ramp("7a1408", "c8300a", "f86a10", "ffb030", "fff0a8")
SMOKE = ramp("4f4b55", "6f6a73", "958f96", "bdb7b8", "dcd7d3")
VERT = ("north", "south", "east", "west")


def across(f, p):
    return p[2] if f in ("east", "west") else p[0]


# ---------------------------------------------------------------- paint
def shade(f):
    return .5 if f == "up" else -.9 if f == "down" else 0


def panel(r, seed, i=2.0, cell=(16, 12), wear=.5, rivet=True, chip=STEEL, hatch=None, band=None):
    """Painted sheet metal. Seams sit off centre, rust creeps up from the foot, paint is rubbed off at corners.

    hatch = (left, top, right, bottom) in 0..1 of the face: a sunk service door with hinges and a handle.
    band = ramp for a painted stripe near the top."""
    def paint(f, p, u, v, w, hh):
        x = i + shade(f) + .35 - .7 * v / hh
        edge = min(u, w - 1 - u, v, hh - 1 - v)
        corner = min(math.hypot(u - a, v - b) for a in (0, w - 1) for b in (0, hh - 1))
        ragged = 1.2 * h(seed, f, u // 2, v // 2) + h(seed, f, u // 3, v // 3, 2)
        if corner < wear * (2.4 + 3.2 * h(seed, f, u > w / 2, v > hh / 2)) * (.45 + .4 * ragged):
            return pick(chip, 3.4 - .8 * corner + (.6 if v < 2 else 0))
        if edge == 0:
            if h(seed, f, u // 5, v // 5, 5) < wear * .3:
                return pick(chip, 3.4)
            return pick(r, x + (1.4 if v == 0 or u == 0 else -.9))
        if f in VERT and hh > 16:                                          # dirt climbs from the foot in tongues
            climb = hh * (.05 + .16 * h(seed, f, u // 2, 11))
            if hh - 1 - v < climb:
                return pick(r, x - (1.6 if hh - 1 - v < climb * .5 else .9))
        if hatch and w > 14 and hh > 14:
            l, t, rr, bb = round(hatch[0] * w), round(hatch[1] * hh), round(hatch[2] * w), round(hatch[3] * hh)
            if l <= u < rr and t <= v < bb:
                if u in (l, rr - 1) or v in (t, bb - 1):
                    return pick(r, x - 2 if v == t or u == l else x + 1.2)
                if u - l in (2, 3) and (v - t in (3, 4, 5) or bb - v in (4, 5, 6)):
                    return pick(chip, 3.2 if u - l == 2 else 1.4)          # hinges
                if rr - u in (3, 4) and abs(v - (t + bb) / 2) < 2.6:
                    return pick(TAR, 0 if rr - u == 3 else 2)              # handle
                return pick(r, x + .3)
        if band and hh > 16 and .1 * hh < v < .1 * hh + 5:
            return pick(band, 2 if (v - int(.1 * hh)) < 3 else 1)
        cx, cy = max(1, round(w / cell[0])), max(1, round(hh / cell[1]))
        su = [round(w * (k + (h(seed, f, k) - .5) * .35) / cx) for k in range(1, cx)]
        sv = [round(hh * (k + (h(seed, f, k, 1) - .5) * .35) / cy) for k in range(1, cy)]
        if u in su or v in sv:
            return pick(r, x - 1.8)
        if u - 1 in su or v - 1 in sv:
            return pick(r, x + .9)
        if rivet and w > 11 and hh > 11 and edge in (3, 4) and u in (3, 4, w - 4, w - 5) and v in (3, 4, hh - 4, hh - 5):
            return pick(chip, 3.6 if v in (3, hh - 5) else 1.2)
        if f in VERT and h(seed, f, u, 7) > .9:                             # rain streaks hang from the seams
            top = max([q for q in sv if q < v], default=0)
            if v - top < 3 + 9 * h(seed, u, top):
                return pick(r, x - .9)
        return pick(r, x)
    return paint


def steel(i=2.0, r=STEEL):
    """Bare machined part: bright left and top edge, dark foot, one slanted glint."""
    def paint(f, p, u, v, w, hh):
        x = i + shade(f) * .7 + (1.5 if v == 0 or u == 0 else -1 if v == hh - 1 or u == w - 1 else 0)
        if w > 5 and (u + v) % 13 in (5, 6):
            x += .8
        return pick(r, x)
    return paint


def rod(r=CHROME, axis=1):
    """Polished cylinder: light runs along the axis, whatever the face."""
    def paint(f, p, u, v, w, hh):
        n = (u + .5) / w if axis == 1 else (v + .5) / hh
        return pick(r, 3.6 - 9 * abs(n - .36))
    return paint


def bellows(r=TAR):
    def paint(f, p, u, v, w, hh):
        return pick(r, [3.2, 2, .4, 1.2][int(p[1] * 2) % 4] + shade(f) * .4)
    return paint


def hazard(seed, wide=4.0, a=YELLOW, b=TAR, lean=1.0, wear=.35, axis=None):
    """Slanted warning stripes with rubbed corners."""
    def paint(f, p, u, v, w, hh):
        c = across(f, p) if axis is None else p[axis]
        other = p[2] if f in ("up", "down") else p[1]
        on = ((c + lean * other) / wide) % 2 < 1
        edge = min(u, w - 1 - u, v, hh - 1 - v) == 0
        if edge and h(seed, f, u // 3, v // 3) < wear:
            return pick(STEEL, 3.4)
        if h(seed, f, u // 3, v // 2, 1) > .95:
            return pick(STEEL, 2)
        x = shade(f) + (.8 if v == 0 else -.7 if v == hh - 1 else 0)
        return pick(a, 2.5 + x) if on else pick(b, 1.6 + x)
    return paint


def winding():
    """Copper wire wound on a coil: rows of thin lit threads between two steel end plates."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down") or v < 2 or v >= hh - 2:
            return pick(STEEL, 3 if v == 0 else 1.8 + shade(f))
        lit = 1.2 - 2.2 * abs((u + .5) / w - .4)
        return pick(COPPER, (3 if v % 3 == 0 else 1.8 if v % 3 == 1 else .2) + lit * .8)
    return paint


def grille(i=1.4, step=4, r=TAR, glow=None):
    def paint(f, p, u, v, w, hh):
        if min(u, w - 1 - u, v, hh - 1 - v) == 0:
            return pick(STEEL, 2.6 if v == 0 or u == 0 else 1)
        k = v % step
        return pick(r, 3.4 if k == 0 else i if k == 1 else 0) if not glow or k < 2 else pick(glow, 3.2 - 5 * abs(u / w - .5))
    return paint


def asphalt(seed, i=2):
    def paint(f, p, u, v, w, hh):
        n = h(seed, f, u // 2, v // 2)
        x = i + shade(f) + (1 if n > .82 else -.8 if n < .16 else 0) + (.6 if v == 0 else 0)
        return pick(ROAD, x)
    return paint


def only(front, rest, face="north"):
    return lambda f, p, u, v, w, hh: (front if f == face else rest)(f, p, u, v, w, hh)


def disc(c, radius, paint, axes=(0, 1), inner=0.0):
    """Cuts a round shape out of a plane; `paint(d, angle)` gets the distance 0..1."""
    def cut(f, p, u, v, w, hh):
        a, b = p[axes[0]] - c[0], p[axes[1]] - c[1]
        d = math.hypot(a, b) / radius
        return paint(d, math.degrees(math.atan2(b, a)) % 360) if inner <= d <= 1 else CLEAR
    return cut


if BLOCKOUT:
    grey = (120, 126, 140, 255)
    real_cube = m.cube

    def flat_cube(bone, name, lo, hi, paint, **kw):
        if not bone.startswith(("fx_", "face_", "lamp_", "heat_")):
            real_cube(bone, name, lo, hi, lambda *a: CLEAR if paint(*a)[3] == 0 else grey, **kw)
    m.cube = flat_cube


def prism(bone, name, c, radius, depth, axis, paint, both=False, glow=False, skip=()):
    """Eight-sided drum from four boxes; the caps sit a hair apart so that they do not flicker."""
    half = radius * math.tan(math.radians(22.5))
    a, b = [n for n in (0, 1, 2) if n != axis]
    for k, (ra, rb, turn) in enumerate(((radius, half, 0), (half, radius, 0), (radius, half, 45), (half, radius, 45))):
        lo, hi = list(c), list(c)
        lo[a] -= ra; hi[a] += ra
        lo[b] -= rb; hi[b] += rb
        lo[axis] -= depth / 2 - .02 * k; hi[axis] += depth / 2 - .02 * k
        m.cube(bone, name, lo, hi, paint, rot=("xyz"[axis], turn) if turn else None, origin=c, both=both, glow=glow, skip=skip)


# ================================================================ skeleton
# Legs are modelled hanging straight down; the rest pose bends them, so the unposed feet are below the floor.
m.bone("root", (0, 0, 0))                       # stays on the floor and carries the effects
m.bone("mover", (0, 0, 0), "root")              # carries leaps and falls
m.bone("hips", (0, 29, 5), "mover")
m.pair("thigh_r", (12, 28, 5), "hips")
m.pair("shin_r", (12, 13, 5), "thigh_r")
m.pair("foot_r", (12, 0, 5), "shin_r")
m.bone("body", (0, 33, 5), "hips")

# ---------------------------------------------------------------- hips and legs
m.cube("hips", "pelvis", (-8, 24, -2), (8, 34, 12), steel(1.6))
m.cube("hips", "belt", (-13, 27, -.5), (13, 31, 10.5), hazard("belt", 3.2))
m.cube("thigh_r", "thigh", (8, 11.4, .6), (16, 29, 9.4), panel(STEEL, "th", 2, rivet=False), both=True)
m.cube("thigh_r", "hip_cap", (7.6, 20, -1.4), (18.4, 31, 11.4), panel(YELLOW, "hc", 2.2, cell=(60, 60), band=TAR), both=True)
m.cube("shin_r", "piston", (10.6, 5.6, 8.4), (13.4, 14, 11.2), rod(), both=True)
m.cube("shin_r", "shin", (6, 1.4, -2.4), (18, 11, 9), panel(YELLOW, "sh", 2, cell=(12, 24)), both=True)
m.cube("shin_r", "knee", (7, 8.6, -5.4), (17, 17, 3), hazard("kn", 3), both=True)
m.cube("foot_r", "sole", (4, -4, -7), (20, .6, 14), panel(TAR, "so", 2.2, rivet=False), both=True)
m.cube("foot_r", "toe", (5, -3.6, -12.4), (19, 2, -5), hazard("to", 3), both=True, rot=("x", 22.5), origin=(12, -1, -7))

# ---------------------------------------------------------------- torso
m.cube("body", "waist", (-9, 31, -2), (9, 40, 11), bellows())
m.bone("chest", (0, 39, 6), "body")
m.cube("chest", "core", (-17, 37, -12), (17, 60, 15), panel(YELLOW, "core", 2, cell=(40, 30)))
m.cube("chest", "collar", (-21, 56, -10), (21, 64, 12), panel(STEEL, "col", 2.2))
m.cube("chest", "flank", (14.5, 37, -10), (22, 61, 12), panel(YELLOW, "fl", 1.9, cell=(44, 20)), both=True, rot=("z", -22.5), origin=(18, 48, 0))
m.cube("chest", "chin", (-13, 34.6, -13), (13, 39.4, -3), hazard("chin", 3.2), rot=("x", 22.5), origin=(0, 39, -9))
# road sign with the face
m.cube("chest", "sign", (-16.5, 39.6, -17), (16.5, 56, -11.6), only(lambda f, p, u, v, w, hh: pick(TAR, 0) if 1 < u < w - 2 and 1 < v < hh - 2 else pick(STEEL, 3 if v < 2 or u < 2 else 1.2), steel(1.6)))
m.cube("chest", "sign_hood", (-18, 55.4, -20.5), (18, 57.6, -10), panel(TAR, "hood", 3, rivet=False))
# engine on the back
m.cube("chest", "engine", (-15, 38, 14), (15, 58, 23), panel(TAR, "eng", 2.4, cell=(30, 20)))
m.cube("chest", "fan", (-9, 40, 22.6), (9, 54, 24.6), grille())
m.pair("pipe_r", (12, 55, 20), "chest")
m.cube("pipe_r", "pipe", (9.6, 53, 17.6), (14.4, 74, 22.4), rod(COPPER), both=True)
m.cube("pipe_r", "pipe_tip", (9, 72, 17), (15, 82, 23), panel(STEEL, "tip", 2.4, rivet=False), both=True)

# ---------------------------------------------------------------- mast and traffic light
MZ, HZ = 13, -24
m.bone("mast", (0, 60, MZ), "chest")
m.cube("mast", "socket", (-5, 58, MZ - 5), (5, 67, MZ + 5), hazard("soc", 2.6))
m.cube("mast", "pole", (-2.6, 64, MZ - 2.6), (2.6, 94, MZ + 2.6), rod(STEEL))
m.bone("jib", (0, 94, MZ), "mast")
m.cube("jib", "elbow", (-3.6, 90.4, MZ - 3.6), (3.6, 97.6, MZ + 3.6), steel(2.6), rot=("x", 45), origin=(0, 94, MZ))
m.cube("jib", "beam", (-2.2, 92, HZ - 2.6), (2.2, 96.4, MZ + 1), panel(YELLOW, "jib", 2.2, cell=(16, 9)))
m.cube("jib", "stay", (-1, 74, MZ - 15), (1, 94, MZ - 13), rod(), rot=("x", -45), origin=(0, 94, MZ - 14))
m.bone("h_head", (0, 93, HZ), "jib")
m.cube("h_head", "hanger", (-1.6, 88, HZ - 1.6), (1.6, 94.6, HZ + 1.6), steel(3))
LAMPS = {"red": 83, "amber": 73, "green": 63}


def lens_front(f, p, u, v, w, hh):
    """Housing face: three dark glass lenses, so that an unlit lamp still reads as glass."""
    for y, r in ((83, RED), (73, COPPER), (63, ramp("0a2a22", "0e3d2f", "14523d", "1d6b4d"))):
        d = math.hypot(p[0], p[1] - y)
        if d < 4.6:
            return pick(TAR, 0) if d > 4 else pick(r, .9 + (1.4 if p[0] > .6 and p[1] > y + .8 and d < 3.2 else 0))
    if min(u, w - 1 - u, v, hh - 1 - v) < 2:
        return pick(YELLOW, 3 if v < 2 or u < 2 else 1.6)
    return pick(TAR, 1.6 if (v // 20 + 1) % 2 else 2)


m.cube("h_head", "box", (-6.5, 57, HZ - 5), (6.5, 89, HZ + 4), only(lens_front, panel(TAR, "box", 2.6, cell=(18, 20))))
m.cube("h_head", "plate", (-9.5, 55.5, HZ + 1), (9.5, 90.5, HZ + 2.4), panel(YELLOW, "pl", 2.4, cell=(99, 99), rivet=False))
for name, y in LAMPS.items():
    m.cube("h_head", "visor", (-5.6, y + 3.8, HZ - 12), (5.6, y + 5.2, HZ - 4.4), steel(1.8, TAR), rot=("x", -22.5), origin=(0, y + 5, HZ - 5))
    m.cube("h_head", "visor_side", (4.4, y - 2, HZ - 9.6), (5.6, y + 4.6, HZ - 4.4), steel(1.6, TAR), both=True)

# ---------------------------------------------------------------- right arm: magnet crane
AX = 32
m.bone("arm_r", (AX, 57, 2), "chest")
m.bone("fore_r", (AX, 38, 2), "arm_r")
m.bone("hand_r", (AX, 20, 2), "fore_r")
m.cube("arm_r", "shoulder", (AX - 7, 49, -7), (AX + 6, 63, 11), panel(YELLOW, "shr", 2.2, cell=(60, 40), band=TAR))
m.cube("arm_r", "boom", (AX - 3.4, 36, -2), (AX + 3.4, 52, 6), panel(STEEL, "bm", 2.2, rivet=False))
m.cube("arm_r", "elbow", (AX - 4.6, 34.6, -1.4), (AX + 4.6, 41.4, 5.4), steel(3))
m.cube("fore_r", "jib", (AX - 3, 20, -1.6), (AX + 3, 39, 5.6), panel(YELLOW, "fj", 2, cell=(12, 14)))
m.bone("ram_r", (AX, 48, 9), "arm_r")
m.cube("ram_r", "sleeve", (AX - 2, 36, 7), (AX + 2, 49, 11), steel(2.2))
m.bone("ram_r_rod", (AX, 37, 9), "ram_r")
m.cube("ram_r_rod", "rod", (AX - 1, 25, 8), (AX + 1, 41, 10), rod())
prism("hand_r", "magnet", (AX, 12, 2), 15, 7, 1, panel(TAR, "mag", 2.6, cell=(30, 30), rivet=False))
m.cube("hand_r", "coil", (AX - 7.6, 15, -5.6), (AX + 7.6, 20.4, 9.6), winding())
# stop sign on the right shoulder
SX = AX + 9
m.bone("plate_r", (AX + 4, 58, 2), "arm_r")


def stop_sign(f, p, u, v, w, hh):
    y, z = p[1] - 58, p[2] - 2
    r = max(abs(y), abs(z), (abs(y) + abs(z)) * .7071)
    if r > 14:
        return CLEAR
    if r > 12.6:
        return pick(WHITE, 2.4 if h("st", int(y), int(z)) > .15 else 0)
    if abs(y) < 2.6 and abs(z) < 8:
        return pick(WHITE, 2.6 if y > -1.6 else 1)
    n = h("sg", u // 4, v // 3)
    return pick(STEEL, 3) if n > .965 else pick(RED, 2.2 + .7 * (y / 13) + (.5 if (u + v) % 26 < 5 else 0))


m.cube("plate_r", "stop", (SX, 44, -12), (SX, 72, 16), stop_sign, rot=("z", 22.5), origin=(SX, 58, 2))
m.cube("plate_r", "stop_back", (SX - 2.4, 50, -6), (SX - .2, 66, 10), steel(1.6), rot=("z", 22.5), origin=(SX, 58, 2))

# ---------------------------------------------------------------- left arm: pile driver
def hammer(f, p, u, v, w, hh):
    """Cast block with a stepped collar and a battered lower half."""
    x = 2.3 + shade(f)
    if f in ("up", "down"):
        return pick(STEEL, x + (.9 if min(u, w - 1 - u, v, hh - 1 - v) < 2 else 0))
    if v < 5:
        return pick(YELLOW, 3 if v == 0 else 2 if v < 4 else .4) if h("hc", f, u // 4) > .2 else pick(STEEL, 3 - .4 * v)
    dent = h("hd", f, u // 3, v // 3)
    lit = 1.2 if u == 0 or v == 5 else -1 if u == w - 1 else 0
    return pick(STEEL, x + lit + 1.5 * (v / hh) + (1 if dent > .82 else -1.1 if dent < .16 else 0))



m.bone("arm_l", (-AX, 57, 2), "chest")
m.bone("fore_l", (-AX, 40, 2), "arm_l")
m.bone("hand_l", (-AX, 20, 2), "fore_l")
m.cube("arm_l", "shoulder", (-AX - 8, 48, -9), (-AX + 8, 65, 12), panel(YELLOW, "shl", 2.2, cell=(50, 60), hatch=(.2, .34, .82, .84), band=TAR))
m.cube("arm_l", "upper", (-AX - 4, 37, -2), (-AX + 4, 50, 6), panel(STEEL, "ul", 2, rivet=False))
m.cube("fore_l", "casing", (-AX - 11, 20, -9), (-AX + 11, 42, 13), panel(YELLOW, "cas", 2.1, cell=(60, 26), hatch=(.16, .3, .86, .8), wear=.7))
m.cube("fore_l", "cuff", (-AX - 12.4, 17, -10.4), (-AX + 12.4, 23, 14.4), hazard("cuff", 3.6))
m.cube("fore_l", "breech", (-AX - 7, 40, -5), (-AX + 7, 45, 9), panel(TAR, "br", 2.6))
m.bone("fist_l", (-AX, 24, 2), "fore_l")
m.cube("fist_l", "shaft", (-AX - 5, 12, -3), (-AX + 5, 38, 7), rod(CHROME))
m.cube("fist_l", "hammer", (-AX - 11, 4, -9), (-AX + 11, 15, 13), hammer)
m.cube("fist_l", "face", (-AX - 9, 2.4, -7), (-AX + 9, 4.4, 11), steel(3.4))
# level-crossing barrier on the left shoulder
m.bone("barrier", (-AX - 3, 64, 8), "arm_l")
m.cube("barrier", "motor", (-AX - 7, 60, 3.6), (-AX + 1, 69, 12.4), panel(TAR, "mot", 2.6))
m.cube("barrier", "bar", (-AX - 4.6, 62, 6.4), (-AX - 1.4, 108, 9.6), hazard("bar", 6, RED, WHITE, lean=.6, wear=.15))
m.cube("barrier", "lamp", (-AX - 4, 107.5, 7), (-AX - 2, 110, 9), steel(3, RED))

# ---------------------------------------------------------------- cone rack: spikes on the back
def cone(bone, x, y, z):
    m.cube(bone, "cone_base", (x - 4, y, z - 4), (x + 4, y + 1.2, z + 4), steel(2, TAR))
    m.cube(bone, "cone_low", (x - 2.8, y + 1, z - 2.8), (x + 2.8, y + 6, z + 2.8), cone_paint(y))
    m.cube(bone, "cone_top", (x - 1.6, y + 6, z - 1.6), (x + 1.6, y + 11.6, z + 1.6), cone_paint(y))


def cone_paint(y):
    def paint(f, p, u, v, w, hh):
        k = (p[1] - y)
        r = WHITE if 3.2 < k < 5.6 or 7.6 < k < 9.4 else ORANGE
        return pick(r, 2.2 + shade(f) - (u + .5) / w * 1.2)
    return paint


ORANGE = ramp("8f2f0c", "cf4a12", "f56a1c", "ff8f3c", "ffbd78")
RACK = []
for i, (x, z) in enumerate(((-15, 4), (15, 4), (-9.5, 25), (9.5, 25))):
    m.bone(f"cone_{i}", (x, 62 if z < 9 else 50, z), "chest")
    RACK.append(f"cone_{i}")
    cone(f"cone_{i}", x, 63 if z < 9 else 50, z)

# ---------------------------------------------------------------- faces on the road sign (one lit dot = one unit)
FACES = {
    "calm": (L_AMB, """
............................
............................
....########....########....
....########....########....
......######....######......
............................
............................
............................
........############........
........############........
............................
............................"""),
    "angry": (L_AMB, """
..##....................##..
..#####..............#####..
....######........######....
.....#######....#######.....
......######....######......
.......###........###.......
............................
............................
.....#..##..#..#..##..#.....
.....##################.....
.....#..##..#..#..##..#.....
............................"""),
    "warn": (L_AMB, """
.............##.............
............####............
............#..#............
...........##..##...........
...........#.##.#...........
..........##.##.##..........
..........#..##..#..........
.........##......##.........
.........#...##...#.........
........############........
........############........
............................"""),
    "pull": (L_CYA, """
............................
#.....#.....#..#.....#.....#
##....##....#..#....##....##
.##....##...####...##....##.
..##....##...##...##....##..
...##....##..##..##....##...
...##....##..##..##....##...
..##....##...##...##....##..
.##....##...####...##....##.
##....##....#..#....##....##
#.....#.....#..#.....#.....#
............................"""),
    "go": (L_GRN, """
.....##......##......##.....
....####....####....####....
...##..##..##..##..##..##...
..##....####....####....##..
.##......##......##......##.
.....##......##......##.....
....####....####....####....
...##..##..##..##..##..##...
..##....####....####....##..
.##......##......##......##.
............................
............................"""),
    "hot": (HEAT, """
.#......................#...
..##..................##..#.
.#.####............####.....
...######........######..#..
....#######....#######......
.#...######....######...#...
.......##........##.........
...#....................#...
...##.##.##.##.##.##.##.....
...####################.....
....#.##.##.##.##.##.#......
............................"""),
    "hurt": (L_RED, """
............................
....##................##....
.....###............###.....
.......###........###.......
.........##......##.........
.......###........###.......
.....###............###.....
....##................##....
............................
..........########..........
............................
............................"""),
    "dead": (L_RED, """
............................
....##...##......##...##....
.....##.##........##.##.....
......###..........###......
......###..........###......
.....##.##........##.##.....
....##...##......##...##....
............................
............................
........############........
............................
............................"""),
}


def led(colours, art):
    rows = art.strip().split("\n")

    def paint(f, p, u, v, w, hh):
        row, col = v // 2, u // 2
        lit = rows[row][col] == "#" if row < len(rows) else False
        if not lit:
            return CLEAR
        return pick(colours, 2.4 if u % 2 == 0 and v % 2 == 0 else 1.6)
    return paint


for k, (name, (colours, art)) in enumerate(FACES.items()):
    m.bone(f"face_{name}", (0, 48, -17), "chest")
    m.cube(f"face_{name}", f"face_{name}_glow", (-14, 41.6, -17.1 - .02 * k), (14, 53.6, -17.1 - .02 * k), led(colours, art), glow=True, skip=("south",))

# ---------------------------------------------------------------- lamps
for name, y, colours in (("red", 83, L_RED), ("amber", 73, L_AMB), ("green", 63, L_GRN)):
    m.bone(f"lamp_{name}", (0, y, HZ - 5), "h_head")

    def bulb(d, turn, c=colours):
        ring = int(d * 9)
        return pick(c, 4 if d < .3 else 3 if d < .55 else 2.2 if ring % 2 else 1.4)
    m.cube(f"lamp_{name}", f"lamp_{name}_glow", (-4.2, y - 4.2, HZ - 5.12), (4.2, y + 4.2, HZ - 5.12), disc((0, y), 4.2, bulb), glow=True, skip=("south",))


# In the second form the screen and the lens rest on red. alarm lies on the red lens, go on the green one, for the lorry.
for name, y, colours in (("alarm", 83, L_RED), ("go", 63, L_GRN)):
    m.bone(f"{name}_light", (0, y, HZ - 5), "h_head")

    def bulb(d, turn, c=colours):
        ring = int(d * 9)
        return pick(c, 4 if d < .3 else 3 if d < .55 else 2.2 if ring % 2 else 1.4)
    m.cube(f"{name}_light", name, (-4.2, y - 4.2, HZ - 5.12), (4.2, y + 4.2, HZ - 5.12), disc((0, y), 4.2, bulb), glow=True, skip=("south",))


# ---------------------------------------------------------------- heat: glowing seams that open in the second phase
def cracks(seed, dense=1.0):
    """Branching molten cracks; everything else is cut away."""
    def paint(f, p, u, v, w, hh):
        a = (u - w / 2) / 7 + 1.1 * math.sin(v * .19 + h(seed) * 9)
        b = (v - hh / 2) / 7 + 1.1 * math.sin(u * .17 + h(seed, 1) * 9)
        d = min(abs(math.sin(a * .9)), abs(math.sin(b * .8)) + .1, abs(math.sin((a + b) * .5)) + .06)
        fade = math.hypot((u - w / 2) / (w / 2), (v - hh / 2) / (hh / 2)) * .16
        if d > .3 * dense - fade:
            return CLEAR
        return pick(HEAT, 4.4 - (d + fade) * 12)
    return paint


m.bone("heat_body", (0, 48, 0), "chest")
m.cube("heat_body", "vent_glow", (-8.4, 40.6, 24.7), (8.4, 53.4, 24.7), lambda f, p, u, v, w, hh: CLEAR if v % 4 < 2 else pick(HEAT, 4 - 6 * abs(u / w - .5) - 1.5 * abs(v / hh - .5)), glow=True, skip=("north",))
m.cube("heat_body", "waist_glow", (-9.1, 32, -2.1), (9.1, 37, 11.1), lambda f, p, u, v, w, hh: pick(HEAT, 3 - 2 * abs(u / w - .5)) if v % 4 == 2 else CLEAR, glow=True, skip=("up", "down"))
for side, bone, lo, hi in (("l", "arm_l", (-AX - 8.1, 49, -9.1), (-AX + 8.1, 62, 12.1)), ("casing", "fore_l", (-AX - 11.1, 23, -9.1), (-AX + 11.1, 41, 13.1)), ("r", "arm_r", (AX - 7.1, 50, -7.1), (AX + 6.1, 62, 11.1))):
    m.bone(f"heat_{side}", [(a + b) / 2 for a, b in zip(lo, hi)], bone)
    m.cube(f"heat_{side}", f"cracks_{side}_glow", lo, hi, cracks(side), glow=True, skip=("up", "down"))

# ================================================================ effects
# shock ring on the floor
m.bone("fx_ring", (0, .3, 0), "root")
m.cube("fx_ring", "ring_glow", (-24, .3, -24), (24, .3, 24), disc((0, 0), 24, lambda d, a: CLEAR if d < .78 + .1 * h("r", int(a / 7)) else pick(L_AMB, 2.6 - 16 * abs(d - .9)), (0, 2)), glow=True, skip=("down",))


def crack_ground(d, a):
    arm = min(abs((a - k * 40 - 14 * math.sin(k * 5) + 9 * math.sin(d * 11 + k) + 180) % 360 - 180) for k in range(9)) / 57.3 * d * 24
    if d < .26 + .06 * h("cg", int(a / 12)):
        return pick(ROAD, .4 if d < .2 else 2.6)
    return pick(HEAT, 3.4 - 2.6 * d) if arm < .8 * (1.05 - d) else pick(ROAD, 0) if arm < 1.9 * (1.05 - d) else CLEAR


m.bone("fx_crack", (0, .2, 0), "root")
m.cube("fx_crack", "crack", (-24, .2, -24), (24, .2, 24), disc((0, 0), 24, crack_ground, (0, 2)), skip=("down",))
m.bone("fx_dust", (0, 0, 0), "root")


def dust(f, p, u, v, w, hh):
    x = (u + .5) / w
    top = hh * (.42 + .22 * math.sin(x * 19 + 1) + .2 * math.sin(x * 41) + .1 * h("d", u // 3)) * min(1, 6 * min(x, 1 - x) + .2)
    if hh - v > top or h("dh", u // 3, v // 3) > 1.02 - .4 * (hh - v) / max(top, 1):
        return CLEAR
    return pick(SMOKE, 4.2 - 3 * (1 - (hh - v) / max(top, 1)) if (u // 3 + v // 3) % 3 else 1.6)


for z, turn in ((-19, 0), (19, 0), (-19, 90), (19, 90)):
    m.cube("fx_dust", "dust", (-20, 0, z), (20, 13, z), dust, rot=("y", 45 if turn else 0) if turn else None, origin=(0, 0, 0))
CHUNKS = []
for k in range(6):
    a = math.radians(k * 60 + 17)
    x, z, r = math.sin(a) * 26, math.cos(a) * 26, 5 + 2.4 * h("ck", k)
    m.bone(f"fx_chunk_{k}", (x, 0, z), "root", (0, k * 60 + 17, 0))
    CHUNKS.append(f"fx_chunk_{k}")

    def slab(f, p, u, v, w, hh, k=k, x=x):
        return pick(WHITE, 2) if f in ("up", "north") and k % 2 and abs(p[0] - x) < 1.6 else asphalt(k, 2.2)(f, p, u, v, w, hh)
    m.cube(f"fx_chunk_{k}", "chunk", (x - r, -5, z - 3), (x + r, 5 + 5 * h("ch", k), z + 3), slab, rot=("x", 22.5), origin=(x, 0, z))

# laser out of the red lamp, 96 units long; clips stretch it with scale z
m.bone("fx_beam", (0, 83, HZ - 6), "h_head")
for k in range(2):
    z1, z0 = HZ - 6 - 48 * k, HZ - 54 - 48 * k
    m.cube("fx_beam", "beam_core_glow", (-1.2, 81.8, z0), (1.2, 84.2, z1), lambda f, p, u, v, w, hh: pick(L_RED, 4), glow=True, skip=("north", "south"))
    for flat in (0, 1):
        def ray(f, p, u, v, w, hh, flat=flat):
            off = abs(p[0] if flat else p[1] - 83) / 3.6
            wob = .72 + .28 * math.sin(p[2] * .7) * math.sin(p[2] * .23 + 1)
            return CLEAR if off > wob else pick(L_RED, 3.2 - 2.8 * off)
        lo, hi = ((-3.6, 83, z0), (3.6, 83, z1)) if flat else ((0, 79.4, z0), (0, 86.6, z1))
        m.cube("fx_beam", "beam_glow", lo, hi, ray, glow=True)
m.bone("fx_flare", (0, 83, HZ - 9), "h_head")


def flare(f, p, u, v, w, hh):
    a, b = abs(p[0]) / 13, abs(p[1] - 83) / 13
    s_ = (a + .03) * (b + .03) * 26 + max(a, b) * .9 + min(a, b) * 1.4
    return CLEAR if s_ > 1 else pick(L_RED, 4.6 - 4 * s_)


m.cube("fx_flare", "flare_glow", (-13, 70, HZ - 12.4), (13, 96, HZ - 12.4), flare, glow=True)
m.bone("fx_burn", (0, 0, 0), "root")


def flames(seed, r=HEAT):
    def paint(f, p, u, v, w, hh):
        x = (u + .5) / w
        top = (.45 + .35 * abs(math.sin(x * 13 + h(seed) * 7)) + .2 * h(seed, u // 2)) * min(1, 5 * min(x, 1 - x) + .15)
        k = (hh - v) / hh
        return CLEAR if k > top else pick(r, 4.4 - 3.6 * k / top)
    return paint


for turn in (0, 45, -45):
    m.cube("fx_burn", "burn_glow", (-9, 0, 0), (9, 15, 0), flames(turn), rot=("y", turn) if turn else None, origin=(0, 0, 0), glow=True)

# magnet pull: rings that run into the disc, and scrap that comes with them
for k in range(3):
    m.bone(f"fx_pull_{k}", (AX, 8, 2), "hand_r")
    m.cube(f"fx_pull_{k}", "pull_glow", (AX - 18, 8, -16), (AX + 18, 8, 20), disc((AX, 2), 18, lambda d, a: CLEAR if d < .74 or int(a / 9) % 5 == 4 else pick(L_CYA, 2.4 - 12 * abs(d - .88)), (0, 2)), glow=True)
m.bone("fx_tyre", (0, 0, 0), "root")
prism("fx_tyre", "tyre", (0, 0, 0), 7, 5, 0, lambda f, p, u, v, w, hh: (pick(STEEL, 3) if math.hypot(p[1], p[2]) < 3.4 else pick(TAR, 2)) if f in ("east", "west") else pick(TAR, 2.6 if (u + v) % 4 < 2 else .6))
m.bone("fx_lid", (0, 0, 0), "root")
m.cube("fx_lid", "lid", (-7, 0, -7), (7, 0, 7), disc((0, 0), 7, lambda d, a: pick(STEEL, 3.4 if d > .84 else 1 if int(d * 7) % 2 else 2.6), (0, 2)))

# exhaust fire, and the fire under each launched cone
for side in ("r", "l"):
    sx = 12 if side == "r" else -12
    m.bone(f"fx_pipe_{side}", (sx, 82, 20), f"pipe_{side}")
    for turn in (45, -45):
        m.cube(f"fx_pipe_{side}", "pipe_glow", (sx - 5, 81, 20), (sx + 5, 97, 20), flames(side + str(turn)), rot=("y", turn), origin=(sx, 82, 20), glow=True)
m.bone("fx_exhaust", (0, 82, 20), "chest")            # one puff out of both pipes when he arrives
for sx in (12, -12):
    for turn in (45, -45):
        m.cube("fx_exhaust", "pipe_glow", (sx - 5, 81, 20), (sx + 5, 97, 20), flames(("r" if sx > 0 else "l") + str(turn)), rot=("y", turn), origin=(sx, 82, 20), glow=True)
for i, (x, z) in enumerate(((-15, 4), (15, 4), (-9.5, 25), (9.5, 25))):
    y = 63 if z < 9 else 50
    m.bone(f"fx_jet_{i}", (x, y, z), f"cone_{i}")
    m.cube(f"fx_jet_{i}", "jet_glow", (x - 4, y - 16, z), (x + 4, y, z), lambda f, p, u, v, w, hh: flames("jet")(f, p, u, hh - 1 - v, w, hh), glow=True, rot=("y", 45))

# green light: a lorry made of light
m.bone("fx_truck", (0, 0, 0), "root")


def wire(f, p, u, v, w, hh):
    """A lorry drawn in light: outline, dark windscreen, solid grille and lamps, scan lines on the sides."""
    if min(u, w - 1 - u, v, hh - 1 - v) < 2:
        return pick(L_GRN, 3)
    x, y = abs(p[0]), p[1]
    if f == "north":
        if 25 < y < 38 and x < 15.4:                                    # windscreen with two wipers
            return pick(L_GRN, 3) if y > 37 or y < 26 or x > 14.4 else pick(L_GRN, 2.6) if abs(y - 26 - abs(x - 7) * .8) < .5 else pick(L_GRN, 0) if v % 2 else CLEAR
        if y < 15 and x > 8.5:
            d = math.hypot(x - 13, y - 10)
            return pick(L_GRN, 4 if d < 3 else 2) if d < 4.4 else pick(L_GRN, .3)
        if y < 21 and x < 8:
            return pick(L_GRN, 2 if v % 4 < 2 else 0)
        return pick(L_GRN, .8 if v % 4 < 2 else .1)
    return pick(L_GRN, 2) if v in (hh // 3, hh // 3 + 1) else pick(L_GRN, .6) if v % 4 < 2 and (u // 6 + v // 4) % 5 else CLEAR


m.cube("fx_truck", "cab_glow", (-18, 4, -14), (18, 42, 10), wire, glow=True, skip=("down",))
m.cube("fx_truck", "bumper_glow", (-20, 1, -17), (20, 6, -14), lambda f, p, u, v, w, hh: pick(L_GRN, 3 if v < 2 else 1.4), glow=True)
m.cube("fx_truck", "trailer_glow", (-20, 5, 12), (20, 50, 56), wire, glow=True, skip=("north", "down"))
m.cube("fx_truck", "light_glow", (-17, .4, -62), (17, .4, -16), lambda f, p, u, v, w, hh: CLEAR if abs(abs(p[0]) - 9) > 2 + 6 * (v / hh if f == "down" else 1 - v / hh) or (u + v) % 2 else pick(L_GRN, 3.4 - 2.6 * (1 - v / hh)), glow=True, skip=("down",))
m.bone("fx_lane", (0, .25, -20), "root")


def lane(f, p, u, v, w, hh):
    x, z = abs(p[0]), (-p[2]) % 24
    if x > 18.4:
        return pick(L_GRN, 2.4)
    return pick(L_GRN, 3) if abs(z - 6 - (12 - x)) < 3 and x < 12 else CLEAR


for k in range(4):
    m.cube("fx_lane", "lane_glow", (-20, .25, -68 - 48 * k), (20, .25, -20 - 48 * k), lane, glow=True, skip=("down",))

# overheat: a wall of fire that opens like a ring
m.bone("fx_heat", (0, 0, 0), "root")
for k, turn in enumerate((0, 45)):
    for z in (-20, 20):
        m.cube("fx_heat", "heat_glow", (-9, 0, z), (9, 20, z), flames(f"hw{k}{z}"), rot=("y", turn) if turn else None, origin=(0, 0, 0), glow=True)
        m.cube("fx_heat", "heat_glow", (z, 0, -9), (z, 20, 9), flames(f"hx{k}{z}"), rot=("y", turn) if turn else None, origin=(0, 0, 0), glow=True)

STANCE = {
    "foot_r_at": (15, 4, 1), "foot_l_at": (-15, 4, 9), "foot_r": (0, -12, 0), "foot_l": (0, 14, 0),
    "hips": (-6, 0, 0), "body": (-8, 0, 0), "chest": (-12, 0, 0), "mast": (32, 0, 0), "jib": (-14, 0, 0), "h_head": (6, 0, 0),
    "arm_r": (12, 0, 22), "fore_r": (50, 0, -14), "hand_r": (-20, 0, -6), "ram_r": (0, 0, 0),
    "arm_l": (30, 0, -10), "fore_l": (22, 0, 10), "barrier": (24, 0, 34),
    "pipe_r": (14, 0, -20), "pipe_l": (14, 0, 20), "cone_0": (0, 0, 16), "cone_1": (0, 0, -16), "cone_2": (50, 0, -14), "cone_3": (50, 0, 14),
}
LIMBS = [Limb("foot_r_at", "thigh_r", "shin_r", "foot_r", (.25, 0, -1)), Limb("foot_l_at", "thigh_l", "shin_l", "foot_l", (-.25, 0, -1)),
         Limb("fist_at", "arm_l", "fore_l", "hand_l", (-.8, .2, 1), front=False), Limb("disc_at", "arm_r", "fore_r", "hand_r", (.8, .2, 1), front=False)]
SPRINGS = [Spring("h_head", (0, -1, 0), 24, stiff=46, damp=4.6, limit=34, gravity=0), Spring("barrier", (0, 1, 0), 30, stiff=120, damp=7, limit=26),
           Spring("pipe_r", (0, 1, 0), 18, stiff=220, damp=11, limit=9), Spring("pipe_l", (0, 1, 0), 18, stiff=220, damp=11, limit=9),
           Spring("plate_r", (0, -1, 0), 14, stiff=130, damp=8, limit=14)]
SPRINGS += [Spring(c, (0, 1, 0), 8, stiff=260, damp=9, limit=16) for c in RACK]
HIDDEN = [b for b in m.bones if b.startswith(("fx_", "face_", "lamp_")) or b.endswith("_light")]
mo = Motion(m, LIMBS, hidden=HIDDEN, aims={"h_head": (0, 0, -1), "hand_r": (0, -1, 0)},
            floors=[("arm_l", "fore_l", ["fore_l", "fist_l"]), ("arm_r", "fore_r", ["hand_r"])])
# The magnet hangs level from its arm like a load on a crane, unless a clip aims it.
STANCE.update({"hand_r@aim": (34, -4000, -20), "hand_r@aimw": .85})
mo.settle(STANCE)
mo.springs = SPRINGS

sin, cos, pi = math.sin, math.cos, math.pi
SCREEN = list(FACES)


def S(bone, x=0, y=0, z=0):
    a = STANCE.get(bone, (0, 0, 0))
    return (a[0] + x, a[1] + y, a[2] + z)


def lamp(t, *on):
    """Lit lamps and the face on the sign switch hard, like the real thing. Wherever green burns, alarm burns too: a server
    shows green until the second form and alarm from then on."""
    return (t, {**{f"lamp_{n}@s": 1 if n in on else 0 for n in LAMPS}, "alarm_light@s": 1 if "green" in on else 0, "go_light@s": 1 if "go" in on else 0}, "hold")


def face(t, name):
    """In the same way the furnace takes the place of the calm and the angry face."""
    return (t, {f"face_{n}@s": 1 if n == name or n == "hot" and name in ("calm", "angry") else 0 for n in SCREEN}, "hold")


def show(bone, t0, t1, a=1, b=1, ease="lin"):
    """Effect that is there from t0 to t1 only, growing from scale a to b."""
    return [(t0, {bone + "@s": a}, "hold"), (t1, {bone + "@s": b}, ease), (t1 + .05, {bone + "@s": 0}, "hold")]


HOT = {f"heat_{k}@s": 1 for k in ("body", "l", "casing", "r")}
ENGINE = {"hips": (0, 0, 0)}


def pulse(n):
    return lambda t: 1 + .07 * sin(2 * pi * n * t)


def engine(rate, amount):
    """The idling diesel: the mast and the pipes tremble."""
    def layer(t):
        k = 2 * pi * rate * t
        return {"mast": (amount * 1.3 * sin(k + 1), 0, amount * .8 * sin(k)),
                "pipe_r": (0, 0, amount * 2 * sin(k + 2)), "pipe_l": (0, 0, -amount * 2 * sin(k + 2.5))}
    return layer


def add(*layers):
    def total(t):
        out = {}
        for one in layers:
            for c, v in one(t).items():
                out[c] = tuple(a + b for a, b in zip(out.get(c, (0, 0, 0)), v))
        return out
    return total


def breath(length, n=1, big=1.0):
    def layer(t):
        k = 2 * pi * n * t / length
        return {"hips@p": (.7 * big * sin(k / n if n == 1 else k), -1.2 * big * (1 - cos(k)) / 2, 0), "chest": (2.4 * big * sin(k - .5), 1.6 * big * sin(k), 0),
                "arm_r": (3 * big * sin(k - 1), 0, 2 * big * sin(k - .8)), "fore_r": (4 * big * sin(k - 1.5), 0, 0),
                "arm_l": (-2.6 * big * sin(k - .9), 0, -1.5 * big * sin(k - .9)), "fore_l": (3 * big * sin(k - 1.4), 0, 0),
                "jib": (1.8 * big * sin(k - 1.2), 0, 0), "h_head": (0, 5 * big * sin(k - .6), 0)}
    return layer


def flicker(bone, base, amp, rate, seed):
    return {bone + "@s": lambda t: (base + amp * sin(2 * pi * rate * t + seed), base + amp * 1.6 * sin(2 * pi * rate * t + seed + 1), base + amp * sin(2 * pi * rate * t + seed))}


FIRE = {**flicker("fx_pipe_r", .62, .1, 5, 0), **flicker("fx_pipe_l", .62, .1, 5, 2)}
PHASE1 = {"lamp_green@s": 1, "face_calm@s": 1}
FIGHT = {"lamp_green@s": 1, "alarm_light@s": 1, "face_angry@s": 1, "face_hot@s": 1, **FIRE}
PHASE2 = {"lamp_red@s": 1, "face_hot@s": 1, **FIRE}


def skill(name, length, keys, layer=None, second=False, extra=None, **kw):
    """One clip for both forms, the server switches screen, lens and glow. second: only the overheated one has it, so red and
    furnace are its rest."""
    if second:
        for _, pose, *_ in keys:
            if pose.get("alarm_light@s"):
                pose.update({"lamp_green@s": 0, "alarm_light@s": 0, "lamp_red@s": 1})
    mo.clip(name, length, keys, layer=layer, always={**(PHASE2 if second else FIGHT), **(extra or {})}, **kw)


# ================================================================ clips
IDLE = 4.0
mo.clip("idle", IDLE, [], "loop", layer=add(breath(IDLE), engine(5, .12)), always=PHASE1)
mo.clip("idle_hot", 2.0, [], "loop", layer=add(breath(2.0, 1, 1.5), engine(5, .3)),
        always={**PHASE2, "chest": S("chest", -8), "hips@p": (0, -2, 0)})

STRIDE, STEP, DUTY = 28, 1.6, .62          # units on the floor per step; the clip is made for 28 / (1.6 * .62) = 28.2 units/s


HASTY = 1.4                                # overheated it takes shorter, quicker steps at the same speed


def walker(side, offset, x, turn, beat=STEP):
    far = STRIDE * beat / STEP

    def pitch(t):
        k = (t / beat + offset) % 1
        q = (k - DUTY) / (1 - DUTY)
        return 0 if k < DUTY - .1 else -26 * (k - DUTY + .1) / .1 if k < DUTY else -26 + 40 * min(1, q * 1.4) if q < .72 else 14 * (1 - (q - .72) / .28)

    def spot(t):
        k = (t / beat + offset) % 1
        floor = ankle(pitch(t), 17, 9, 4)
        if k < DUTY:
            return (x, floor, -far / 2 + far * k / DUTY + 4)
        q = (k - DUTY) / (1 - DUTY)
        return (x, floor + 7 * sin(pi * q), far / 2 - far * q * q * (3 - 2 * q) + 4)

    def tilt(t):
        return (pitch(t), turn, 0)
    return {f"foot_{side}_at": spot, f"foot_{side}": tilt}


def stomp(big=1.0, beat=STEP):
    def layer(t):
        k = 2 * pi * t / beat
        drop = abs(sin(k + .35)) ** .7
        return {"hips@p": (3 * sin(k + .3), -3.4 + 3.2 * drop, 0), "hips": (0, 7 * cos(k), 3 * sin(k + .3)), "body": (0, -5 * cos(k), -2 * sin(k + .3)),
                "chest": (-3 + 2.4 * cos(2 * k) * big, -9 * cos(k - .2), -3 * sin(k + .2)), "arm_r": (17 * cos(k - .25), 0, 3), "fore_r": (8 * cos(k - .7), 0, 0),
                "arm_l": (-13 * cos(k - .25), 0, -2), "fore_l": (-7 * cos(k - .7), 0, 0), "mast": (2.5 * cos(2 * k - .8), 0, 0), "jib": (2 * cos(2 * k - 1.4), 6 * cos(k - .5), 0)}
    return layer


WALK = {**walker("r", 0, 13, -6), **walker("l", .5, -13, 6)}
mo.clip("walk", STEP, [], "loop", layer=add(stomp(), engine(5, .15)), always={**FIGHT, **WALK})
mo.clip("walk_hot", HASTY, [], "loop", layer=add(stomp(1.6, HASTY), engine(5, .3)), always={**PHASE2, **WALK, **walker("r", 0, 13, -6, HASTY), **walker("l", .5, -13, 6, HASTY), "chest": S("chest", -9)})

HOME = {k: v for k, v in STANCE.items()}
HOME["hips@p"] = (0, 0, 0)


def home(t, ease="io", **more):
    return (t, {**{k: v for k, v in HOME.items() if not k.startswith(("cone_", "pipe_"))}, **more}, ease)


def ring(t, x=0, z=0, size=3.6, time=.5):
    return [(t, {"fx_ring@p": (x, 0, z), "fx_ring@s": .3}, "hold"), (t + time, {"fx_ring@s": (size, 1, size)}, "out"), (t + time + .05, {"fx_ring@s": 0}, "hold"),
            (t, {"fx_dust@p": (x, 0, z), "fx_dust@s": .4}, "hold"), (t + time * .8, {"fx_dust@s": (size * .85, 1.7, size * .85)}, "out3"), (t + time * 1.05, {"fx_dust@s": (size * .9, .5, size * .9)}, "in"), (t + time * 1.05 + .05, {"fx_dust@s": 0}, "hold")]


def quake(t, x=0, z=0, size=1.6, stay=1.0, wide=1.0):
    """Cracked road and slabs that jump up around the blow."""
    keys = [(t, {"fx_crack@p": (x, 0, z), "fx_crack@s": .3}, "hold"), (t + .15, {"fx_crack@s": (size, 1, size)}, "out3"), (t + stay, {"fx_crack@s": (size, 1, size)}, "lin"), (t + stay + .3, {"fx_crack@s": 0}, "in")]
    for k, c in enumerate(CHUNKS):
        a = math.radians(k * 60 + 17)
        dx, dz = x + sin(a) * 26 * (wide - 1), z + cos(a) * 26 * (wide - 1)
        late = .03 * (k % 3)
        keys += [(t + late, {c + "@p": (dx, -9, dz), c + "@s": 1, c: (0, k * 60 + 17, 0)}, "hold"), (t + late + .15, {c + "@p": (dx * 1.05, 5 + 3 * h("jump", k), dz * 1.05), c: (30, k * 60 + 17, 12)}, "out"),
                 (t + late + .4, {c + "@p": (dx * 1.08, 0, dz * 1.08), c: (38, k * 60 + 17, 16)}, "in"), (t + stay, {c + "@p": (dx * 1.08, 0, dz * 1.08)}, "lin"),
                 (t + stay + .3, {c + "@p": (dx * 1.08, -14, dz * 1.08)}, "in"), (t + stay + .35, {c + "@s": 0}, "hold")]
    return keys


# ---------------------------------------------------------------- 1. pile driver
PX, PZ = -46, -30
skill("pile_driver", 2.7, [
    lamp(.1, "amber"), face(.1, "warn"),
    (.45, {"hips@p": (3, -2, 5), "hips": (4, -14, 0), "body": (4, -8, 0), "chest": (10, -16, 4), "arm_l": (120, 0, -26), "fore_l": (62, 0, 10), "fist_l@p": (0, 6, 0), "arm_r": (-14, 0, 34), "fore_r": (34, 0, -10), "jib": S("jib", 10)}, "io5"),
    (.95, {"hips@p": (4, 1, 8), "chest": (17, -22, 6), "arm_l": (172, 0, -18), "fore_l": (46, 0, 6), "fist_l@p": (0, 10, 0), "arm_r": (-24, 0, 38), "foot_l_at": (-15, 4, 9)}, "io"),
    (1.0, {"foot_l_at": (-15, 6, 6)}, "io"),
    lamp(1.05, "red"), face(1.05, "angry"),
    (1.2, {"hips@p": (-3, -9, -8), "hips": (-8, 10, 0), "body": (-10, 6, 0), "chest": (-22, 16, -4), "arm_l": (58, 0, 2), "fore_l": (4, 0, 6), "arm_r": (30, 0, 44), "fore_r": (40, 0, -20), "foot_l_at": (-17, 4, -8), "jib": S("jib", -4)}, "in3"),
    (1.2, {"fist_l@p": (0, 9, 0)}, "io"), (1.25, {"fist_l@p": (0, -7, 0), "hips@p": (-3, 1, -7), "arm_l": (66, 0, 0)}, "lin"),
    (1.35, {"hips@p": (-3, 2.4, -7)}, "lin"), (1.45, {"hips@p": (-3, .6, -7)}, "lin"), (1.6, {"hips@p": (-3, 1, -7)}, "out"),
    *ring(1.25, PX, PZ, 3.4), *quake(1.25, PX, PZ, 1.7, .95),
    (1.75, {"fist_l@p": (0, -7, 0), "arm_l": (66, 0, 0), "fore_l": (4, 0, 6), "chest": (-22, 16, -4), "hips": (-8, 10, 0), "body": (-10, 6, 0), "hips@p": (-3, 1, -7), "foot_l_at": (-17, 4, -8)}, "lin"),
    (1.95, {"fist_l@p": (0, 4, 0), "arm_l": (46, 0, -4), "chest": (-18, 10, 0)}, "io"),
    (2.2, {"foot_l_at": (-16, 9, 2)}, "io"), lamp(2.3, "green"),
    home(2.65, "io", **{"fist_l@p": (0, 0, 0)}),
], layer=engine(5, .15))

# ---------------------------------------------------------------- 2. magnet: pulls everybody in, then drops the disc on them
PULLS = []
for k in range(7):
    t0, b = 1.0 + .2 * k, f"fx_pull_{k % 3}"
    PULLS += [(t0, {b + "@p": (0, -92, 0), b + "@s": 1.9}, "hold"), (t0 + .5, {b + "@p": (0, -6, 0), b + "@s": .75}, "in"), (t0 + .55, {b + "@s": 0}, "hold")]
SCRAP = []
for b, start, t0, stick in (("fx_tyre", (70, 6, -170), 1.05, 1.75), ("fx_lid", (-10, 2, -180), 1.3, 2.0)):
    SCRAP += [(t0, {b + "@p": start, b + "@s": 1, b: (0, 0, 0)}, "hold"), (stick, {b + "@p": (34 if b == "fx_tyre" else 24, 46, -52), b: (400, 160, 90)}, "in"), (stick + .05, {b + "@s": 0}, "hold")]
skill("magnet_pull", 3.3, [
    lamp(.1, "amber"), face(.1, "pull"),
    (.4, {"hips@p": (0, -3, 3), "chest": (-20, 14, 0), "arm_r": (-20, 0, 26), "fore_r": (44, 0, -8), "hand_r": (0, 0, 0), "arm_l": (10, 0, -22)}, "io"),
    (.9, {"hips@p": (0, -4, 8), "hips": (4, 10, 0), "chest": (4, 14, 0), "arm_r": (74, -8, 8), "fore_r": (14, 0, -4), "hand_r": (0, 0, 0), "hand_r@aim": (14, 30, -200), "hand_r@aimw": 1, "arm_l": (-24, 0, -34), "fore_l": (40, 0, 6),
          "foot_r_at": (17, 4, -8), "jib": S("jib", 8)}, "io5"),
    *PULLS, *SCRAP,
    (2.2, {"hips@p": (0, -5, 12), "chest": (10, 18, 0), "arm_r": (82, -8, 8), "hand_r@aim": (14, 30, -200), "hand_r@aimw": 1}, "io"),
    lamp(2.3, "red"), face(2.3, "angry"),
    (2.45, {"hips@p": (0, 0, 6), "chest": (14, 10, 0), "arm_r": (140, 0, 12), "fore_r": (24, 0, 0), "hand_r@aim": (14, 30, -200), "hand_r@aimw": 1}, "io"),
    (2.6, {"hips@p": (0, -7, -5), "hips": (-6, -6, 0), "chest": (-24, -12, 0), "arm_l": (-10, 0, -40), "fore_l": (50, 0, 8), "arm_r": (56, 0, 4), "fore_r": (12, 0, 0), "hand_r@aim": (34, -4000, -40), "hand_r@aimw": 1}, "in3"),
    *ring(2.6, 40, -24, 2.6, .4), *quake(2.6, 40, -24, 1.2, .3, .8),
    (2.8, {"chest": (-22, -12, 0), "hips@p": (0, -6, -5)}, "out"), lamp(2.95, "green"),
    home(3.25, "io"),
], layer=engine(5, .2))


# ---------------------------------------------------------------- 3. red light: the lamp burns a line across the road
def sweep(t):
    k = max(0.0, min(1.0, (t - 1.25) / 1.15))
    k = k * k * (3 - 2 * k)
    a = math.radians(48 - 96 * k)
    return (sin(a) * 135, 0, -22 - cos(a) * 135)


def beam_size(t):
    if not 1.2 <= t <= 2.5:
        return 0
    x, y, z = sweep(t)
    size = min(1, (t - 1.2) / .1, (2.5 - t) / .1) * (1 + .22 * sin(t * 50))
    return (max(size, .01), max(size, .01), math.dist((x, y, z), (0, 82, -34)) / 96)


skill("laser", 3.2, [
    lamp(.1, "amber"), face(.1, "warn"),
    (.5, {"hips@p": (0, -5, 5), "chest": (-4, 0, 0), "mast": S("mast", -26), "jib": S("jib", 20), "arm_r": (6, 0, 34), "arm_l": (10, 0, -26), "h_head@aimw": 0}, "io5"),
    lamp(.6, "red"),
    (.6, {"fx_flare@s": .1}, "hold"), (1.1, {"fx_flare@s": 1.7, "h_head@aimw": .2}, "in"), (1.25, {"fx_flare@s": .7, "h_head@aimw": 1}, "lin"), (2.45, {"fx_flare@s": .7}, "lin"), (2.55, {"fx_flare@s": 0}, "lin"),
    face(1.15, "angry"),
    (1.1, {"hips@p": (0, 1, 9), "hips": (2, 0, 0), "chest": (16, -10, 0), "mast": S("mast", -34), "jib": S("jib", 34), "arm_r": (-8, 0, 66), "arm_l": (-6, 0, -58)}, "io"),
    (1.25, {"hips@p": (0, -5, -4), "hips": (-6, 0, 0), "chest": (-20, -16, 0), "mast": S("mast", 2), "jib": S("jib", 2), "arm_r": (16, 0, 50), "arm_l": (24, 0, -40)}, "out3"),
    (2.45, {"chest": (-20, 18, 0), "hips@p": (0, -5, -4)}, "io"),
    (2.6, {"h_head@aimw": 1}, "lin"), (2.95, {"h_head@aimw": 0}, "io"), lamp(2.7, "green"),
    home(3.1, "io"),
], layer=engine(5, .2), extra={"fx_beam@s": beam_size, "h_head@aim": sweep, "fx_burn@p": lambda t: sweep(t), "fx_burn@s": lambda t: 0 if not 1.3 <= t <= 2.6 else (1.5, 1.3 + .5 * sin(t * 40), 1.5)})

# ---------------------------------------------------------------- 4. cone barrage
CONES = []
for i, b in enumerate(RACK):
    t0 = 1.0 + .13 * i
    side = 1 if i % 2 else -1
    y0 = (13 if i % 2 else -13) if i < 2 else side * 9
    path = [(0, (y0, 74 if i < 2 else 62, 2 if i < 2 else 24), (0, 0, 0)), (.18, (y0 * 1.3, 104, 10), (0, 0, 0)), (.42, (y0 * 1.8, 170, -8), (-24, 0, 0)), (.7, (y0 * 2.6, 226, -52), (-62, 0, 0))]
    CONES += [(t0 - .05, {b + "@at": path[0][1], b + "@turn": path[0][2], b + "@free": 0}, "hold"), (t0, {b + "@free": 1}, "hold")]
    CONES += [(t0 + q, {b + "@at": at, b + "@turn": turn}, "lin" if n else "hold") for n, (q, at, turn) in enumerate(path)]
    CONES += [(t0 - .12, {f"fx_jet_{i}@s": .4}, "hold"), (t0, {f"fx_jet_{i}@s": 1.1}, "lin"), (t0 + .7, {f"fx_jet_{i}@s": 1}, "lin"), (t0 + .75, {f"fx_jet_{i}@s": 0, b + "@s": 0}, "hold"),
              (t0 + .8, {b + "@free": 0}, "hold"), (2.3 + .07 * i, {b + "@s": 0}, "lin"), (2.5 + .07 * i, {b + "@s": 1}, "back")]
skill("cone_rockets", 2.9, [
    lamp(.1, "amber"), face(.1, "warn"),
    (.5, {"hips@p": (0, -8, 2), "hips": (-10, 0, 0), "body": (-14, 0, 0), "chest": (-30, 0, 0), "mast": S("mast", 10), "arm_r": (52, 0, 40), "fore_r": (22, 0, -10), "arm_l": (56, 0, -30), "fore_l": (22, 0, 10)}, "io5"),
    (.9, {"hips@p": (0, -10, 3), "chest": (-36, 0, 0)}, "io"),
    lamp(.95, "red"), face(.95, "angry"),
    *[(1.0 + .13 * i, {"hips@p": (0, -10, 3), "chest": (-36, 0, 0)}, "io") for i in range(4)],
    *[(1.05 + .13 * i, {"hips@p": (0, -12.5, 5), "chest": (-40, 3 - 6 * (i % 2), 0)}, "lin") for i in range(4)],
    *CONES,
    (1.8, {"hips@p": (0, -6, 2), "chest": (-20, 0, 0)}, "io"), (2.0, {"hips@p": (0, -6, 2), "h_head@aimw": 0}, "io"), lamp(2.1, "green"),
    home(2.7, "io"),
], layer=engine(5, .2))

# ---------------------------------------------------------------- 5. green light (second phase): the lorry
skill("truck_ram", 3.0, [
    lamp(.1, "amber"), face(.1, "warn"),
    (.45, {"hips@p": (0, -4, 4), "chest": (-20, 18, 0), "arm_l": (24, 0, -20), "fore_l": (40, 0, 8), "arm_r": (20, 0, 36), "barrier": (86, 0, 10)}, "io5"),
    (.2, {"fx_lane@s": (.05, 1, 1)}, "hold"), (.6, {"fx_lane@s": 1}, "out3"), (1.95, {"fx_lane@s": 1}, "lin"), (2.15, {"fx_lane@s": (.02, 1, 1)}, "in"), (2.2, {"fx_lane@s": 0}, "hold"),
    (1.2, {"hips@p": (0, -6, 7), "chest": (-10, 26, 0), "arm_l": (30, 0, -24), "barrier": (92, 0, 8)}, "io"),
    lamp(1.3, "go"), face(1.3, "go"),
    (1.45, {"hips@p": (0, 1, -3), "chest": (-6, -14, 0), "arm_l": (150, 0, -34), "fore_l": (20, 0, 4), "barrier": (6, 0, 24), "arm_r": (86, 0, 12), "fore_r": (14, 0, 0), "hand_r": (-10, 0, 0)}, "in"),
    (1.3, {"fx_truck@p": (0, 0, 44), "fx_truck@s": (.8, .1, .3)}, "hold"), (1.45, {"fx_truck@p": (0, 0, 10), "fx_truck@s": 1}, "out"), (1.95, {"fx_truck@p": (0, 0, -215), "fx_truck@s": (1, 1, 1.15)}, "in"), (2.1, {"fx_truck@p": (0, 0, -260), "fx_truck@s": (1.3, .02, 1.4)}, "lin"), (2.15, {"fx_truck@s": 0}, "hold"),
    (2.1, {"hips@p": (0, 0, -3), "chest": (-8, -14, 0), "arm_l": (146, 0, -34), "arm_r": (84, 0, 12)}, "io"),
    lamp(2.3, "red"), face(2.3, "hot"), home(2.9, "io"),
], layer=engine(5, .3), second=True)

# ---------------------------------------------------------------- 6. overheat (second phase): vents blow, then it hangs there steaming
skill("steam_blast", 3.4, [
    lamp(.1, "amber"), face(.1, "warn"),
    (.6, {"hips@p": (0, -9, 2), "body": (-14, 0, 0), "chest": (-34, 0, 0), "arm_r": (40, 0, -4), "fore_r": (50, 0, -10), "arm_l": (52, 0, 6), "fore_l": (44, 0, 0), "mast": S("mast", 14), "jib": S("jib", -10)}, "io5"),
    (1.2, {"hips@p": (0, -11, 2), "chest": (-40, 0, 0)}, "io"),
    lamp(1.25, "red", "amber", "go"), face(1.25, "hot"),
    (1.4, {"hips@p": (0, 3, 0), "body": (4, 0, 0), "chest": (22, 0, 0), "arm_r": (-10, 0, 74), "fore_r": (20, 0, 6), "arm_l": (-10, 0, -70), "fore_l": (20, 0, -6), "mast": S("mast", -20), "jib": S("jib", 30)}, "in"),
    (1.35, {"fx_heat@s": (.5, .4, .5)}, "hold"), (1.75, {"fx_heat@s": (3.6, 1.7, 3.6)}, "out"), (2.1, {"fx_heat@s": (5.4, .05, 5.4)}, "in"), (2.15, {"fx_heat@s": 0}, "hold"),
    *ring(1.4, 0, 0, 4.6, .6), *quake(1.4, 0, 0, 2.2, 1.4, 1.5),
    (1.95, {"hips@p": (0, 2, 0), "chest": (20, 0, 0), "arm_r": (-10, 0, 70), "arm_l": (-10, 0, -66)}, "io"), lamp(2.0),
    (2.35, {"hips@p": (0, -8, 0), "chest": (-34, 0, 0), "arm_r": (24, 0, 10), "fore_r": (12, 0, 0), "arm_l": (30, 0, -4), "fore_l": (10, 0, 0), "mast": S("mast", 12), "jib": S("jib", -12)}, "io"),
    (2.8, {"hips@p": (0, -9, 0), "chest": (-37, 0, 0)}, "io"), lamp(2.85, "red"), home(3.35, "io"),
], layer=lambda t: add(engine(5, .3), lambda t: {"chest": (0, 3 * sin(t * 75), 2 * sin(t * 61))} if t < 1.25 else {})(t), second=True)

# ---------------------------------------------------------------- spawn, second phase, hurt, death
mo.clip("spawn", 3.6, [
    (0, {"mover@p": (0, -128, 0), "hips@p": (0, -10, 0), "chest": (-34, 0, 0), "arm_r": (30, 0, 2), "arm_l": (30, 0, 2), "jib": S("jib", -16), "barrier": (80, 0, 6)}),
    *quake(.05, 0, 0, 2, 2.4, 1.25), *ring(1.15, 0, 0, 3.6, .6),
    (.35, {"mover@p": (0, -128, 0)}, "lin"), (1.1, {"mover@p": (0, 8, 0), "hips@p": (0, 0, 0), "chest": (-14, 0, 0), "arm_l": (70, 0, -40), "arm_r": (60, 0, 50)}, "out"), (1.25, {"mover@p": (0, 0, 0), "hips@p": (0, -8, 0), "chest": (-28, 0, 0), "arm_l": (40, 0, -16), "arm_r": (30, 0, 26)}, "in"),
    (1.8, {"hips@p": (0, -6, 0), "chest": (-26, 0, 0)}, "io"),
    (1.7, {"lamp_red@s": 1}, "hold"), (2.1, {"lamp_amber@s": 1}, "hold"), (2.5, {"lamp_green@s": 1}, "hold"), (2.55, {"lamp_red@s": 0, "lamp_amber@s": 0}, "hold"),
    face(1.7, "warn"), face(2.5, "angry"), face(3.3, "calm"),
    (2.2, {"hips@p": (0, -7, 0), "chest": (-26, -10, 0)}, "io"),
    (2.6, {"hips@p": (0, 3, 0), "chest": (12, 6, 0), "arm_r": (10, 0, 62), "arm_l": (10, 0, -58), "jib": S("jib", 20), "barrier": (0, 0, 20)}, "back"),
    *show("fx_exhaust", 2.5, 3.0, (1, 1.3, 1), (1, .5, 1)),
    (3.0, {"chest": (10, 4, 0)}, "io"), home(3.55, "io5"),
], layer=engine(5, .15), always={"lamp_green@s": 0})

STUTTER = [lamp(.1 + .1 * k, ("red", "green", "amber")[k % 3]) for k in range(12)]
mo.clip("malfunction", 3.4, [
    face(.05, "hurt"), *STUTTER, lamp(1.4, "red"),
    (.2, {"hips@p": (0, -5, 5), "chest": (8, 16, 6), "arm_l": (10, 0, -40), "arm_r": (0, 0, 44)}, "out"),
    (.45, {"chest": (-30, -20, -6), "hips@p": (4, -9, 0)}, "io"), (.75, {"chest": (-6, 18, 6), "hips@p": (-4, -7, 2)}, "io"), (1.05, {"chest": (-38, -8, 0), "hips@p": (0, -12, 2), "arm_r": (50, 0, 4), "arm_l": (56, 0, -2), "fore_r": (46, 0, 0), "fore_l": (40, 0, 0)}, "io"),
    (1.5, {"chest": (-42, 0, 0), "hips@p": (0, -13, 2)}, "io"), face(1.5, "hot"),
    (1.45, {k: .05 for k in HOT}, "hold"), (1.75, {k: 1 for k in HOT}, "back"),
    (1.7, {"hips@p": (0, 4, 0), "body": (6, 0, 0), "chest": (24, 0, 0), "arm_r": (-6, 0, 78), "fore_r": (30, 0, 10), "arm_l": (-6, 0, -74), "fore_l": (30, 0, -10), "mast": S("mast", -22), "jib": S("jib", 34)}, "in"),
    *ring(1.7, 0, 0, 4.4, .6), *quake(1.7, 0, 0, 2, 1.2, 1.4),
    (1.65, {"fx_pipe_r@s": .3, "fx_pipe_l@s": .3}, "hold"), (1.85, {"fx_pipe_r@s": 2.1, "fx_pipe_l@s": 2.1}, "out3"), (2.7, {"fx_pipe_r@s": 1.7, "fx_pipe_l@s": 1.7}, "lin"), (3.35, {"fx_pipe_r@s": .62, "fx_pipe_l@s": .62}, "io"),
    (2.7, {"hips@p": (0, 3, 0), "chest": (20, 0, 0), "arm_r": (-6, 0, 72), "arm_l": (-6, 0, -68)}, "io"),
    home(3.35, "io", **{"chest": S("chest", -8), "hips@p": (0, -2, 0)}),
], layer=lambda t: {"chest": (0, 2.5 * sin(t * 70), 2 * sin(t * 57)), "h_head": (0, 14 * sin(t * 30) if t < 1.6 else 6 * sin(t * 52), 0)} if .1 < t < 2.8 else {}, always={"face_hurt@s": 1, "lamp_red@s": 1, **{k: 0 for k in HOT}})


mo.clip("hurt", .55, [
        face(0, "hurt"), (.1, {"hips@p": (0, -3, 5), "chest": (4, 8, 5), "body": (0, 0, 0), "arm_r": (30, 0, 32), "arm_l": (40, 0, -22), "jib": S("jib", 8)}, "out3"),
        (.25, {"hips@p": (0, -4, 4), "chest": (-18, 4, 2)}, "io"), face(.4, "angry"), home(.55, "io")], always={"lamp_red@s": 1, **FIRE})

DROP = (-3, 54, -53)
mo.clip("death", 4.0, [
    face(0, "hurt"), *[lamp(.12 * k, ("red", "amber", "go")[k % 3]) for k in range(9)], lamp(1.1, "red"), lamp(1.3), lamp(1.45, "red"), lamp(1.6),
    (0, {k: 1 for k in HOT}), (1.6, {k: 1 for k in HOT}, "lin"), (2.4, {k: 0 for k in HOT}, "hold"),
    (.25, {"hips@p": (0, -3, 7), "chest": (10, 14, 8), "arm_r": (20, 0, 50), "arm_l": (30, 0, -44)}, "out3"),
    (.7, {"hips@p": (-2, -8, 4), "hips": (-4, 0, 4), "chest": (-20, -12, -6), "arm_r": (24, 0, 20), "arm_l": (34, 0, -10)}, "io"),
    (1.15, {"hips@p": (2, -5, 4), "chest": (-4, 6, 4), "arm_r": (50, 0, 30)}, "io"),
    (1.6, {"hips@p": (0, -17, -2), "hips": (-10, 0, 0), "body": (-14, 0, 0), "chest": (-28, 0, 3), "arm_r": (44, 0, 16), "fore_r": (18, 0, -6), "arm_l": (24, 0, -34), "fore_l": (24, 0, 20),
           "foot_r_at": (17, 4, 14), "foot_l_at": (-17, 4, 16), "foot_r": (0, -20, 0), "foot_l": (0, 20, 0)}, "in"),
    *ring(1.6, 0, -6, 2.4, .5), face(1.65, "dead"),
    (1.7, {"hips@p": (0, -16, -2)}, "out"), (1.8, {"hips@p": (0, -17, -2)}, "in"),
    (2.1, {"mast": S("mast", 4), "jib": S("jib", 2)}, "io"),
    # the cable snaps: the light falls on its back in front of the wreck and blinks a last time
    (2.1, {"h_head@at": DROP, "h_head@turn": (-14, 0, 0), "h_head@free": 0}, "hold"), (2.2, {"h_head@free": 1}, "lin"),
    (2.5, {"h_head@at": (6, 8, -66), "h_head@turn": (66, 14, 8)}, "in"), (2.65, {"h_head@at": (6, 13, -65), "h_head@turn": (84, 16, 5)}, "out"), (2.8, {"h_head@at": (6, 6, -64), "h_head@turn": (90, 18, 0)}, "in"),
    *ring(2.5, 4, -80, 1.4, .4),
    (2.2, {"mast": S("mast", 4), "jib": S("jib", 2)}, "io"), (2.45, {"mast": S("mast", -8), "jib": S("jib", 18)}, "out"), (2.9, {"mast": S("mast", 0), "jib": S("jib", -6)}, "io"),
    (2.6, {"barrier": S("barrier")}, "lin"), (3.0, {"barrier": (100, 0, 16)}, "in"), (3.1, {"barrier": (92, 0, 16)}, "out"), (3.2, {"barrier": (100, 0, 16)}, "in"),
    lamp(2.7, "go"), lamp(3.2), lamp(3.3, "go"), lamp(3.4),
    face(3.4, "none"),
], loop="hold", loose=.6)


# ================================================================ the tree in the file
# Site equipment bolted together: mast and crane carry the signal, one arm ends in a magnet, the other in a pile driver.
# screen and signal hold the pictures that a clip switches. ? = overheated: seams, fire, and red instead of green.
TREE = """
hitbox [54 86 73]
hips
  waist = body
    chest
      chest_heat = heat_body ?
      screen
        face_calm
        face_angry
        face_warning = face_warn
        face_magnet = face_pull
        face_truck = face_go
        face_hurt
        face_dead
        face_hot ?
      mast
        crane = jib
          hi_signal = h_head
            red_light = lamp_red
            yellow_light = lamp_amber
            green_light = lamp_green
            alarm_light ?
            go_light ?
            flare = fx_flare
            laser = fx_beam
      right_pipe = pipe_r
        right_pipe_fire = fx_pipe_r ?
      left_pipe = pipe_l
        left_pipe_fire = fx_pipe_l ?
      exhaust = fx_exhaust
      right_arm = arm_r + ram_r + ram_r_rod
        shoulder_plate = plate_r
        right_arm_heat = heat_r ?
        right_forearm = fore_r
          magnet = hand_r
            magnet_ring_1 = fx_pull_0
            magnet_ring_2 = fx_pull_1
            magnet_ring_3 = fx_pull_2
      left_arm = arm_l
        barrier
        left_arm_heat = heat_l ?
        left_forearm = fore_l
          hammer = fist_l
          left_forearm_heat = heat_casing ?
      cones
        cone_1 = cone_0
          cone_1_flame = fx_jet_0
        cone_2 = cone_1
          cone_2_flame = fx_jet_1
        cone_3 = cone_2
          cone_3_flame = fx_jet_2
        cone_4 = cone_3
          cone_4_flame = fx_jet_3
  right_thigh = thigh_r
    right_shin = shin_r
      right_foot = foot_r
  left_thigh = thigh_l
    left_shin = shin_l
      left_foot = foot_l
impact
  ring = fx_ring
  dust = fx_dust
  crack = fx_crack
  rubble_1 = fx_chunk_0
  rubble_2 = fx_chunk_1
  rubble_3 = fx_chunk_2
  rubble_4 = fx_chunk_3
  rubble_5 = fx_chunk_4
  rubble_6 = fx_chunk_5
road
  truck = fx_truck
  burning_lane = fx_lane
  laser_burn = fx_burn
  tire = fx_tyre
  manhole_cover = fx_lid
fire_wall = fx_heat
"""
lengths = arrange(m, TREE, second=("idle_hot", "walk_hot", "truck_ram", "steam_blast", "malfunction", "death"), restless=("right_pipe", "left_pipe", "mast"))
m.save(HERE.parent / "models" / "boss_modern.bbmodel")
fight("boss_modern", lengths, "malfunction", "hot", ("chest_heat", "face_hot", "alarm_light", "go_light", "right_pipe_fire", "left_pipe_fire", "right_arm_heat", "left_arm_heat", "left_forearm_heat"),
      ("face_calm", "face_angry", "green_light"))

"""Kill effect "Ground Shark": a fin circles the victim, then the shark bursts out of the ground, swallows him, spits out a boot, winks and dives back.

Run: python3 -B kill_effect_shark.py  ->  ../models/kill_effect_shark.bbmodel     (FLAT=1: blockout in flat colours)

The shark rests upright: snout +Y, belly north, back south. Its skin is lofted from flat panels, so it tapers without steps.
Nothing may be seen under y = 0 (a page has no ground), so `sink` shortens every part to the piece above the ground.
"""
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts")]
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402
from model_kit import Clip, Kit, curve, euler, matrix, unit  # noqa: E402
from victim import add_victim, fit_victim  # noqa: E402

FLAT = bool(os.environ.get("FLAT"))
OUT = Path(os.environ.get("OUT", HERE.parent / "models" / "kill_effect_shark.bbmodel"))


class Mirrored(Kit):
    """Left and right half share their texels: a tile that is the mirror image of another one uses its place, U swapped."""
    def pack(s, layer):
        keep, flipped = s.tiles, []
        s.tiles = []
        for img, face in keep:
            other = img[:, ::-1]
            swap = other.tobytes() < img.tobytes()
            s.tiles.append((other if swap else img, face))
            if swap and face["texture"] == layer: flipped.append(face)
        sheet = s.dense(layer)
        for face in flipped: face["uv"] = [face["uv"][i] for i in (2, 1, 0, 3)]
        s.tiles = keep
        return sheet

    def dense(s, layer, side=256):
        """Fill one square sheet by free rectangles (best short side); the writer's rows would need twice the width."""
        unique = {}
        for img, face in s.tiles:
            if face["texture"] != layer: continue
            if (img == img[0, 0]).all(): img = img[:1, :1]                 # a face of one colour needs one texel
            unique.setdefault((img.shape, img.tobytes()), (img, []))[1].append(face)
        orders = (lambda a, b: (-max(a, b), -min(a, b)), lambda a, b: (-a * b, -a), lambda a, b: (-a, -b), lambda a, b: (-b, -a), lambda a, b: (-a - b, -a))
        for order in orders:                                              # one of them usually leaves the smallest gaps
            sheet = s.fill(sorted(unique.values(), key=lambda t: order(*t[0].shape[:2])), side)
            if sheet is not None: return sheet
        raise SystemExit("the sheet is full")

    @staticmethod
    def fill(tiles, side):
        sheet, free = np.zeros((side, side, 4), np.uint8), [(0, 0, side, side)]
        for img, faces in tiles:
            hh, w = img.shape[:2]
            fits = [(min(c - w, d - hh), max(c - w, d - hh), a, b) for a, b, c, d in free if c >= w and d >= hh]
            if not fits: return None
            x, y = min(fits)[2:]
            sheet[y:y + hh, x:x + w] = img
            for face in faces: face["uv"] = [x, y, x + w, y + hh]
            cut = []
            for a, b, c, d in free:
                if x >= a + c or x + w <= a or y >= b + d or y + hh <= b: cut.append((a, b, c, d)); continue
                if x > a: cut.append((a, b, x - a, d))
                if x + w < a + c: cut.append((x + w, b, a + c - x - w, d))
                if y > b: cut.append((a, b, c, y - b))
                if y + hh < b + d: cut.append((a, y + hh, c, b + d - y - hh))
            free = [r for i, r in enumerate(cut) if not any(j != i and q[0] <= r[0] and q[1] <= r[1] and q[0] + q[2] >= r[0] + r[2] and q[1] + q[3] >= r[1] + r[3]
                                                            and (q != r or j < i) for j, q in enumerate(cut))]
        return sheet


M = Mirrored("kill_effect_shark", density=2)
KILL, IDLE = 5.0, 3.0
HIT, SNAP = 2.3, 2.5

# ---------------------------------------------------------------- colour
SLATE = ramp("1c2b4a", "2a4468", "3c6288", "5684a6", "7ba9c0", "a9cfd6")
CHALK = ramp("8794ad", "acb8c6", "ced5d4", "e7e5d8", "fffdf2")
CORAL = ramp("4a1230", "86233f", "c4444f", "ec7466", "fba98c")
SAND = ramp("5f4238", "8a6549", "b98f5e", "dcb87a", "f3dca0")
WATER = ramp("22365c", "2f5580", "4580a6", "72b2c8", "b8e2e2", "f4fdf6")
INK = ramp("0c1020", "18203a", "2b3658")
AMBER = ramp("b8621c", "f0a830", "ffe07a")


# ---------------------------------------------------------------- flat panels: the shark is a mesh of cutout planes
def inside(poly, x, y, grow):
    """Is (x, y) in the polygon, or closer to its edge than `grow`?"""
    hit, near = False, 1e9
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax): hit = not hit
        dx, dy = bx - ax, by - ay
        q = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
        near = min(near, math.hypot(x - ax - q * dx, y - ay - q * dy))
    return hit or near < grow


def turn_of(r):
    """Matrix to degrees; a panel that looks exactly sideways (y = 90) needs its own formula."""
    if abs(r[2, 0]) < .9999: return [round(float(a), 4) for a in euler(r)]
    return [round(math.degrees(math.atan2(-r[1, 2], r[1, 1])), 4), -90.0 if r[2, 0] > 0 else 90.0, 0.0]


def block(bone, name, c, size, r, paint, glow=False, skip=()):
    """Box around `c` with a free rotation matrix."""
    M.cube(bone, name, [a - b / 2 for a, b in zip(c, size)], [a + b / 2 for a, b in zip(c, size)], paint, glow=glow, skip=skip)
    M.cubes[-1]["rotation"] = turn_of(r)


def panel(bone, name, pts, paint, away=None, along=(0, 1, 0), grow=.2, both=False, glow=False):
    """One flat polygon. `away` = a point on the inner side, `along` = direction of the texel columns.
    paint(p) gets the real resting position."""
    pts = [np.array(p, float) for p in pts]
    n = sum((np.cross(a, b) for a, b in zip(pts, pts[1:] + pts[:1])), np.zeros(3))
    n = unit(n)
    mid = sum(pts) / len(pts)
    if away is not None and n @ (mid - np.array(away, float)) < 0: n = -n
    v = np.array(along, float) - n * (n @ np.array(along, float))
    if np.linalg.norm(v) < .05: v = np.array((0, 0, 1.0)) - n * n[2]
    v = unit(v)
    u = np.cross(v, n)
    flat = [(round(float((p - mid) @ u), 4), round(float((p - mid) @ v), 4)) for p in pts]
    x0, x1, y0, y1 = min(a for a, _ in flat), max(a for a, _ in flat), min(b for _, b in flat), max(b for _, b in flat)
    w, hh = math.ceil((x1 - x0) * 2 + .3) / 2, math.ceil((y1 - y0) * 2 + .3) / 2
    c = mid + u * (x0 + x1) / 2 + v * (y0 + y1) / 2
    ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
    def paint_(f, p, *_):
        x, y = p[0] - c[0], p[1] - c[1]
        if not inside(flat, x + ox, y + oy, grow): return CLEAR
        return paint(np.round(c + u * x + v * y, 3))
    M.cube(bone, name, (c[0] - w / 2, c[1] - hh / 2, c[2]), (c[0] + w / 2, c[1] + hh / 2, c[2]), paint_, glow=glow,
           skip=() if both else ("north",))
    M.cubes[-1]["rotation"] = turn_of(np.column_stack([u, v, n]))


def facet(bone, name, pts, paint, away):
    """Tapered side of a loft, pts = left foot, right foot, right top, left top. A cutout has pixel steps on a slanted edge,
    so the side is made of two pieces, each turned until its own cube edge lies on the edge of the shape. The steps meet in
    the middle, where both have the same colour."""
    pts = [np.array(p, float) for p in pts]
    n = unit(sum((np.cross(a, b) for a, b in zip(pts, pts[1:] + pts[:1])), np.zeros(3)))
    mid = sum(pts) / 4
    if n @ (mid - np.array(away, float)) < 0: n = -n
    p0, p1, p2, p3 = pts
    edges = (p0, p3), (p1, p2)
    a, b = unit(p3 - p0), unit(p2 - p1)
    whole = a @ b > math.cos(math.radians(1))
    m0, axis = (p0 + p1) / 2, unit((p2 + p3) / 2 - (p0 + p1) / 2)
    for i, (e0, e1) in enumerate(edges[:1] if whole else edges):
        v = unit(a + b) if whole else unit(e1 - e0)
        if v[1] < 0: v = -v
        u = np.cross(v, n)
        mine = u @ (mid - e0) > 0                                      # this edge is the low side in u
        X, Yy = [float((p - e0) @ u) for p in pts], [float((p - e0) @ v) for p in pts]
        far = max(map(abs, X))
        w = far if whole else math.ceil(2 * (max(abs((m - e0) @ u) for m in (m0, (p2 + p3) / 2)) + .9037)) / 2
        x0, x1 = (-.03, w) if mine else (-w, .03)                       # a hair over the edge closes the crease
        if whole: x0, x1 = (-.03, w + .03) if mine else (-w - .03, .03)
        y0, y1 = min(Yy) - .1, max(Yy) + .1
        c = e0 + u * (x0 + x1) / 2 + v * (y0 + y1) / 2 - n * .03 * i
        shape = list(zip(X, Yy))
        side = np.cross(n, axis)
        side = side if side @ (mid - e0) < 0 else -side                # points from the middle line to this edge
        def paint_(f, p, *_):
            x, y = p[0] - c[0], p[1] - c[1]
            q = c + u * x + v * y
            if not whole and (q - m0) @ side < -.75: return CLEAR
            if not inside(shape, x + (x0 + x1) / 2, y + (y0 + y1) / 2, .36): return CLEAR
            return paint(np.round(q, 3) + (math.copysign(.0037, q[0]), .0037, .0037))      # off the grid: left and right get equal texels
        h2 = (y1 - y0) / 2
        M.cube(bone, name, (c[0] - (x1 - x0) / 2, c[1] - h2, c[2]), (c[0] + (x1 - x0) / 2, c[1] + h2, c[2]), paint_, skip=("north",))
        M.cubes[-1]["rotation"] = turn_of(np.column_stack([u, v, n]))


def loft(bone, name, loops, paint, closed=True):
    """Skin between loops of points; paint(p, k) also gets the number of the side."""
    for i, (a, b) in enumerate(zip(loops, loops[1:])):
        core = (sum(np.array(p, float) for p in a) / len(a) + sum(np.array(p, float) for p in b) / len(b)) / 2
        n = len(a)
        for k in range(n if closed else n - 1):
            q = (k + 1) % n
            facet(bone, f"{name}_{i}{k}", (a[k], a[q], b[q], b[k]), lambda p, k=k: paint(p, k), core)


def ring8(y, w, back, belly, c):
    """Eight-cornered cross-section. Sides: 0 back, 1 bevel, 2 right, 3 bevel, 4 belly, 5 bevel, 6 left, 7 bevel."""
    return [(-w + c, y, back), (w - c, y, back), (w, y, back - c), (w, y, belly + c), (w - c, y, belly), (-w + c, y, belly), (-w, y, belly + c), (-w, y, back - c)]


def fin(bone, name, poly, plane, at, thick, paint):
    """Solid blade from an outline. plane 'yz' stands on the back, 'xy' spreads to the side.
    thick = (thickness, point, thickness, point): it changes evenly between the two points, so both sides stay flat."""
    (t0, a0, t1, a1) = thick
    d = np.subtract(a1, a0)
    def wide(q): return max(.3, t0 + (t1 - t0) * float(np.subtract(q, a0) @ d / (d @ d)))
    def P(q, s):
        s *= wide(q)
        return (at + s, q[1], q[0]) if plane == "yz" else (q[0], q[1], at + s)
    mid = P([sum(q[i] for q in poly) / len(poly) for i in (0, 1)], 0)
    for s in (-.5, .5):
        panel(bone, name, [P(q, s) for q in poly], lambda p: paint(p if plane == "yz" else (p[0], p[1], 0)), away=mid, grow=.01)
    for a, b in zip(poly, poly[1:] + poly[:1]):
        panel(bone, name + "_rim", [P(a, -.5), P(b, -.5), P(b, .5), P(a, .5)], lambda p: paint(p, True), away=mid,
              along=np.subtract(P(b, 0), P(a, 0)), grow=.05)


# ---------------------------------------------------------------- skin
def skin(gills=False):
    """Slate back, chalk belly with a torn border, lit bevels, long flecks, scars."""
    def paint(p, k=0):
        x, y, z = p
        if FLAT: return SLATE[2] if z > -1 else CHALK[2]
        line = -.6 + 1.5 * h("line", math.floor(y / 2)) + 1.2 * math.sin(y * .21)
        if gills and k in (2, 6, 1, 7) and -5.5 < z < 6:                  # slits lean backwards, each with a lit lip
            q = (y - 58.2 - .22 * z - .04 * z * z) / -2.9
            if 0 <= q < 4.3 and z < 5.4 - .8 * math.floor(q):
                f = (q % 1) * 2.9
                if f < .95: return pick(INK, .6)
                if f < 1.5: return pick(SLATE, 3.8) if z >= line else pick(CHALK, 4)
        if z < line:
            sx, sy = x - 1.5 - (y - 46) * .45, y - 46
            if gills and k == 4 and abs(sy) < 6 and (abs(sx) < .5 or abs(sx) < 1.7 and (sy + 6) % 3 < .6): return pick(CHALK, .4 if abs(sx) < .5 else 1)
            return pick(CHALK, 2.7 - .9 * (z > line - .6 or k in (3, 5) and h("sh", math.floor(y / 2)) * 3 > z + 9) - .9 * (y < 30 + 3 * h("low", math.floor(x / 1.5))))
        i = 1.0 if z > 7.6 - 2.4 * h("saddle", math.floor(y / 2.5)) else 2.0      # dark saddle with a torn border
        q = math.floor(abs(x) - z if k in (1, 7) else abs(x) + z)              # counts across the panel
        n = h("fl", math.floor(y / 4.5 + 7 * h("c", q)), q)
        i += .9 if n > .93 else -.8 if n < .05 else 0
        if z < line + .6: i += .9
        for cx, cy, tilt, size in ((4.5, 70, .55, 4), (6, 67.5, .55, 3), (-5, 36, -.5, 4), (-6, 33.5, -.5, 3)):   # claw marks
            if z > 2 and abs(x - cx - (y - cy) * tilt) < .5 and abs(y - cy) < size: return pick(SLATE, 4.6)
        return pick(SLATE, i)
    return paint


# ---------------------------------------------------------------- rig
def nth(word, k):
    """dirt, dirt2, dirt3: the way Blockbench counts copies."""
    return f"{word}{k + 1}" if k else word


add_victim(M)
M.bone("shark", (0, 0, 0))
NECK, HIPS, STEM, FLUKE = 60, 41, 25, 12
HINGE = (0, 61, 0)
M.bone("neck", (0, NECK, 0), "shark")
M.bone("head", HINGE, "neck")
M.bone("jaw", HINGE, "neck")
M.bone("cheeks", (0, NECK + 5, -2), "shark")
M.bone("back", (0, HIPS, 0), "shark")
M.bone("chest", (0, HIPS, 0), "back")
for s, nm in ((1, "right"), (-1, "left")): M.bone(f"{nm}_fin", (s * 10, 55, -4), "back")
M.bone("hips", (0, STEM, 0), "shark")
M.bone("tail", (0, FLUKE, 0), "shark")
M.bone("tail_fin", (0, FLUKE, 0), "shark")

# body: each part ends in a narrower plug that sits inside its neighbour, so a bend shows no gap
loft("chest", "chest", [ring8(NECK + 3, 8.2, 7.2, -7.2, 3.4), ring8(NECK - 1, 10.2, 9, -9, 4), ring8(51, 11, 10, -10.4, 4.5), ring8(HIPS - 1.5, 9.8, 9.2, -9.6, 4.2)], skin(True))
loft("hips", "hips", [ring8(HIPS + 7, 7, 6.6, -6.8, 3), ring8(HIPS + 2.5, 8.9, 8.4, -8.7, 3.8), ring8(HIPS - .5, 9.8, 9.2, -9.5, 4.2), ring8(STEM - 1.5, 6.4, 6.8, -6.6, 2.8)], skin())
loft("tail", "tail", [ring8(STEM + 5, 4.8, 5.2, -5, 2.2), ring8(STEM + 1.5, 5.8, 6.2, -6, 2.6), ring8(STEM - .5, 6.4, 6.8, -6.6, 2.8), ring8(FLUKE - 1, 2.4, 3.6, -3.4, 1)], skin())
# lids of the plugs, seen in a tight bend; whole boxes of one colour cost one texel each
for at, y, w, d in (("hips", HIPS + 6.9, 5.6, 5.2), ("tail", STEM + 4.9, 3.8, 4)):
    for z0, z1, c in ((0, d, SLATE[1]), (-d, 0, CHALK[1])): M.cube(at, "plug", (-w, y - .5, z0), (w, y, z1), lambda *_, c=c: c)
M.cube("chest", "throat", (-6, NECK + 1.5, -5), (6, NECK + 2, 5), lambda *_: CORAL[0])


# head: upper half with the snout, a hollow mouth, two rows of teeth
def upper(y, w, back, lip, c): return [(w, y, lip), (w, y, back - c), (w - c, y, back), (-w + c, y, back), (-w, y, back - c), (-w, y, lip)]
def lower(y, w, lip, front, c): return [(w, y, lip), (w, y, front + c), (w - c, y, front), (-w + c, y, front), (-w, y, front + c), (-w, y, lip)]


Y = lambda a: NECK + a
UP = [upper(Y(-7), 6.4, 6, 0, 2.6), upper(Y(-3), 9, 8, -.5, 3.6), upper(Y(-1), 9.8, 8.8, -1, 4), upper(Y(2), 10.6, 9.6, -1, 4.2), upper(Y(10), 10.3, 8.6, -1, 4.2),
      upper(Y(18), 7.6, 5.6, -1, 3), upper(Y(25), 4.3, 2.6, -1.4, 1.8), upper(Y(31), 1.5, .2, -2.4, .6)]
side_of = {0: 2, 1: 1, 2: 0, 3: 7, 4: 6}


def head_skin(p, k):
    if not FLAT and p[1] < Y(23.5) and p[2] < .7: return pick(CORAL, 2.2) if p[2] < -.3 else pick(CHALK, 2.6)      # gum under a white lip
    if not FLAT and p[1] > Y(26.5) and p[2] < -1.2: return pick(CHALK, 2.2)
    if not FLAT and k in (1, 3) and abs(p[1] - Y(25.2)) < 1.1 and abs(p[2] - 1.3) < .5: return pick(INK, 0)      # nostril
    return pick(SLATE, 2.2) if FLAT else skin()((p[0], p[1], max(p[2], 1.6 + (p[2] > .4))), side_of[k])


def jaw_skin(p, k=0):
    if FLAT: return CHALK[2]
    x, y, z = p
    if z > -2.3: return pick(CORAL, 3.2 if z > -1.6 else 2.2)                        # gum: the teeth need a dark ground
    if z > -3 - .8 * h("jl", math.floor(y / 1.5)): return pick(CHALK, 1.4)
    for cx, cy in ((3.2, Y(9)), (4.8, Y(8)), (-2.6, Y(4))):                          # old bite scars
        if z < -4 and abs(x - cx - (y - cy) * .5) < .4 and abs(y - cy) < 2.4: return pick(CHALK, 1)
    return pick(CHALK, 2.7 - .9 * (y < Y(0) + h("jw", math.floor(x))))


loft("head", "skull", UP, head_skin, closed=False)
panel("head", "nose", UP[-1], lambda p: pick(SLATE, 2), away=(0, Y(20), 0), along=(0, 0, 1))
panel("head", "nape", UP[0], lambda p: pick(SLATE, 1), away=(0, Y(20), 0), along=(0, 0, 1))
panel("head", "snout", [(5.2, Y(20.5), -1), (-5.2, Y(20.5), -1), (-4.3, Y(25), -1.4), (4.3, Y(25), -1.4)], lambda p: pick(CHALK, 2.2), away=(0, Y(20), 5))
panel("head", "snout", [(4.3, Y(25), -1.4), (-4.3, Y(25), -1.4), (-1.5, Y(31), -2.4), (1.5, Y(31), -2.4)], lambda p: pick(CHALK, 2.2), away=(0, Y(20), 5))
LOW = [lower(Y(-3), 7.6, -1.6, -7.4, 3), lower(Y(0), 9.2, -1, -8.8, 3.6), lower(Y(8), 9.3, -1, -8.2, 3.6), lower(Y(15), 7.2, -1, -6, 2.8), lower(Y(20), 3.6, -1, -3.4, 1.4)]
loft("jaw", "chin", LOW, jaw_skin, closed=False)
panel("jaw", "lip", LOW[-1], jaw_skin, away=(0, Y(10), -2), along=(0, 0, 1))
half = lambda pts: pts + [(-x, y) for x, y in reversed(pts)]
ARCH_UP = half([(10.1, Y(2)), (9.9, Y(10)), (7.3, Y(17.6)), (3.8, Y(22))])
ARCH_LOW = half([(8.8, Y(2)), (8.8, Y(8)), (6.8, Y(14.5)), (3.2, Y(19.2))])


def mouth(bone, arch, lip, deep, sign):
    """Hollow half of the mouth: gum walls that lean inwards and a ribbed floor."""
    inner = [(x * .8, Y(0) + (y - Y(0)) * .88) for x, y in arch]
    def flesh(p):
        if FLAT: return CORAL[2]
        y = p[1] - Y(0)
        rib = abs((y + abs(p[0]) * .35) % 4 - 2) < .5
        return pick(CORAL, .2 + min(2.6, y * .2) - rib * .7)
    gum = lambda p: CORAL[3] if FLAT else pick(CORAL, 3.4 if abs(p[2] - lip) < .8 else 2.4)
    for (a, b, c, d) in zip(arch, arch[1:], inner, inner[1:]):
        panel(bone, "gum", [(*a, lip), (*b, lip), (*d, deep), (*c, deep)], gum, away=(0, Y(8), deep + sign * 20), along=(0, 0, 1), both=True)
    panel(bone, "palate", [(*q, deep) for q in inner], flesh, away=(0, Y(8), deep + sign * 9))


def teeth(bone, arch, lip, sizes, sign, pitch, half=21):
    """Row of solid pointed teeth. Each is two thin boxes that lean against each other: the outer edges are real cube
    edges and stay sharp, the pixel steps lie on the ridge in the middle. sign = direction in Z, half = half angle of the tip."""
    t, k = math.radians(half), 0
    for a, b in zip(arch, arch[1:]):
        d = math.dist(a, b)
        n = max(1, round(d / pitch))
        e1, e2 = np.array((b[0] - a[0], b[1] - a[1], 0)) / d, np.array((0, 0, sign))
        for i in range(n):
            q = (i + .5) / n
            high = sizes[k % len(sizes)]; k += 1
            tip = np.array((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, lip)) + e2 * high
            for m in (-1, 1):
                X, Yy = -(m * math.cos(t) * e1 + math.sin(t) * e2), math.cos(t) * e2 - m * math.sin(t) * e1
                Z = np.cross(X, Yy)
                long = round(high / math.cos(t) * 2 + 1) / 2
                wide = math.ceil(long * math.tan(t) * 2) / 2
                c = tip + X * wide / 2 - Yy * long / 2 + .03 * (m > 0) * np.cross(e1, e2)
                def paint(f, p, *_):
                    x, y = p[0] - c[0] + wide / 2, c[1] + long / 2 - p[1]
                    if y < .5 or f in ("north", "south") and x > y * math.tan(t) + .12: return CLEAR
                    return pick(CHALK, (4 if m < 0 else 3) - (y > long - .8))
                block(bone, "tooth", c, (wide, long, .8), np.column_stack([X, Yy, Z]), paint, skip=("up", "down", "east"))


mouth("head", ARCH_UP, -1, 3.6, -1)
mouth("jaw", ARCH_LOW, -1.2, -4, 1)
shrink = lambda arch, k: [(x * k, Y(0) + (y - Y(0)) * (k + .02)) for x, y in arch]
teeth("head", ARCH_UP, -.4, (4, 4.6, 3.6), -1, 3.2)
teeth("head", shrink(ARCH_UP, .82), .8, (3.2, 2.7), -1, 2.6)
teeth("jaw", ARCH_LOW, -1.6, (3.8, 4.4, 3.4), 1, 3.1)
teeth("jaw", shrink(ARCH_LOW, .8), -2.6, (3, 2.5), 1, 2.5)

# tongue
TONGUE = [[(-4, Y(3), -2.6), (4, Y(3), -2.6), (4.6, Y(3), -4), (-4.6, Y(3), -4)], [(-3.8, Y(10), -1.6), (3.8, Y(10), -1.6), (4.4, Y(10), -4), (-4.4, Y(10), -4)],
          [(-2, Y(14), -2.8), (2, Y(14), -2.8), (2.4, Y(14), -4), (-2.4, Y(14), -4)]]
loft("jaw", "tongue", TONGUE, lambda p, k: pick(CORAL, 2 if abs(p[0]) < .5 else 3.2 if p[2] > -3 else 2))


# eyes: small, amber, under a slanted brow; the left one can wink
LOOK = [".KKKKKKKK.", "KoAAKKWaoK", "KoAAKKAaoK", "KoAAKKAaoK", "KKoAAAAoKK", "..KKKKKK.."]          # seen with the back up, nose to the right


def eye(f, p, u, v, w, hh):
    if f not in ("east", "west"): return pick(INK, 0)
    k = LOOK[min(5, int((EYE[1] + 1.5 - p[2]) * 2))][min(9, int((p[1] - EYE[0] + 2.5) * 2))]
    return {"K": INK[0], "o": AMBER[0], "A": AMBER[1], "a": AMBER[2], "W": CHALK[4], ".": SLATE[2]}[k]


EYE = (Y(13.6), 2.0)
SIDE = 21                                                         # the cheek narrows towards the nose by this angle
for s in (1, -1):
    x = s * 9.1
    M.cube("head", "eye", (x - .7, EYE[0] - 2.5, EYE[1] - 1.5), (x + .7, EYE[0] + 2.5, EYE[1] + 1.5), eye, rot=("z", s * SIDE))
    R = matrix((0, 0, s * SIDE)) @ matrix((26, 0, 0))
    block("head", "brow", (s * 9, EYE[0] + .1, EYE[1] + 1.7), (2.6, 7.6, 1.3), R, lambda f, p, *_: pick(SLATE, .8 if f in ("east", "west") else 2.6))
M.bone("eyelid", (-9.2, EYE[0], EYE[1] + 1.8), "neck")
def shut(f, p, *_):
    y, z = p[1] - EYE[0], p[2] - EYE[1]
    return pick(INK, 0) if f in ("east", "west") and abs(z - .8 + .28 * y * y) < .7 else pick(SLATE, 3)
M.cube("eyelid", "eyelid", (-10, EYE[0] - 2.75, EYE[1] - 1.7), (-8.8, EYE[0] + 2.75, EYE[1] + 1.8), shut, rot=("z", -SIDE), origin=(-9.2, *EYE))

# cheeks: hidden in the head until the mouth is full
for s in (1, -1):
    C = lambda x, r: [(s * x, Y(6.5) + r * 1.25 * math.cos(a), .2 + r * math.sin(a)) for a in (math.radians(22.5 + 45 * i) for i in range(8))]
    def puff(p, k=0):
        if p[2] < -4 + .8 * h("pf", math.floor(p[1] / 1.5)): return pick(CHALK, 2)
        return pick(SLATE, 4 if abs(p[1] - Y(9)) < 1.6 and abs(p[2] - 2.4) < .6 else 3 if p[2] > 1.4 + h("ps", math.floor(p[1] / 2)) else 2.2)
    loft("cheeks", "cheek", [C(5, 5), C(9.2, 5.5), C(11.7, 4.6), C(13, 2.6)], puff)
    panel("cheeks", "cheek", C(13, 2.6), puff, away=(0, Y(6.5), 0))

# fins
finskin = lambda p, rim=False: SLATE[1] if FLAT else pick(SLATE, 3 if rim else 1.6 + .9 * (math.floor((abs(p[0]) + p[2]) * .9 + p[1] * .25) % 5 == 0 and h("f", math.floor(p[1] / 3)) > .35))
fin("chest", "dorsal", [(7, 57), (13, 53.5), (18.5, 47.5), (22, 40), (18, 42.2), (16.4, 41.8), (15.4, 43.2), (7, 42.6)], "yz", 0, (3.4, (8, 50), .6, (22, 41)), finskin)
fin("hips", "dorsal_2", [(5, 33), (9, 28.5), (5, 28)], "yz", 0, (1.8, (5, 30), .5, (9, 29)), finskin)
fin("tail_fin", "tail_fin", [(2.6, 13), (7, 8), (12, 0), (15, -8), (10, -4), (4.5, 1.6), (.5, 3.4), (-4, 1), (-9.5, -3.5), (-7.5, 3), (-2.6, 13)], "yz", 0, (3, (0, 12), .7, (0, -8)), finskin)
for s, nm in ((1, "right"), (-1, "left")):
    fin(f"{nm}_fin", "pectoral", [(s * 9, 58), (s * 15, 55), (s * 21, 48), (s * 25, 38.5), (s * 19, 43), (s * 13, 46.5), (s * 9, 48)], "xy", -4, (3.2, (s * 9, 53), .6, (s * 25, 39)), finskin)


# ---------------------------------------------------------------- the ground that turns to water
def polar(p, c=(0, 0)): return math.hypot(p[0] - c[0], p[2] - c[1]), math.atan2(p[2] - c[1], p[0] - c[0])


def pool(f, p, *_):
    r, a = polar(p)
    a = a % (math.pi / 2)                                                    # four equal quarters
    rim = 24.4 + 1.2 * math.sin(a * 4 + 1) + .7 * math.sin(a * 8) + .5 * math.sin(a * 16)
    if r > rim: return CLEAR
    if r > rim - 1: return pick(SAND, .2 + (h("rs", math.floor(a * 14)) > .5))
    if r > rim - 1.7 - h("foam", math.floor(a * 9)) * .9: return pick(WATER, 4)
    q = r + .7 * math.sin(a * 4 + r * .3)                                    # broken ripples, darker towards the middle
    band = q % 5.2
    if band < .8 and h("rip", math.floor(q / 5.2), math.floor(a * 3.2)) > .34: return pick(WATER, 3 if r > 10 else 2)
    return pick(WATER, .3 + r / 14 + (.7 if band > 4.2 else 0))


def ripple(f, p, *_):
    r, a = polar(p)
    k = math.floor(a / math.tau * 28)
    lo, hi = 15.4 + .8 * h("lo", k), 17.4 - .8 * h("hi", k)
    if not lo < r < hi or h("gap", k) < .1: return CLEAR
    return pick(WATER, 4 if r > hi - .8 else 3)


def maw(f, p, *_):
    """The shadow that grows under the victim: a dark throat with a ring of teeth."""
    r, a = polar(p)
    if r > 15 + .8 * math.sin(a * 4): return CLEAR
    for r0, long, n, turn in ((14, 4.2, 16, 0), (9.6, 3, 12, .5)):
        x = abs((a / math.tau * n + turn) % 1 - .5) * math.tau / n * r
        if 0 < r0 - r < long and x < (1 - (r0 - r) / long) * 1.9: return pick(CHALK, 1.4 if r0 > 12 else .4)
    return pick(INK, 1 if r > 12 else 0)


def flat_disc(bone, r, y, paint, glow=False, parts=4):
    """Disc of two halves or four quarters that share one tile."""
    for i in range(parts):
        M.cube(bone, bone, (0, y, 0 if parts == 4 else -r), (r, y, r), paint, rot=("y", 360 * i / parts), origin=(0, y, 0), glow=glow, skip=("down",))


M.folder("water")
M.bone("pool", (0, 0, 0), "water")
flat_disc("pool", 27, .1, pool)
M.bone("mouth_shadow", (0, 0, 0), "water")
flat_disc("mouth_shadow", 16, .35, maw, True)
for nm, y in (("ripple", .5), ("ripple2", .6)):
    M.bone(nm, (0, 0, 0), "water")
    flat_disc(nm, 18, y, ripple, True)

# the fin that hunts, with the dark body under the surface and two sheets of spray
M.bone("fin_circle", (0, 0, 0))
M.bone("fin", (0, 0, 0), "fin_circle")
fin("fin", "fin", [(-8, 0), (-4.5, 7.5), (.5, 13), (7.5, 17), (5.4, 12), (6, 10.2), (4.8, 8.6), (5.6, 0)], "yz", 0, (5, (0, 0), .7, (0, 17)), finskin)
fin("fin", "tail_tip", [(16, 0), (18, 4), (21, 7.5), (20.4, 3.6), (21, 0)], "yz", 0, (2, (0, 0), .5, (0, 7.5)), finskin)
BODY = [(0, -13), (2.2, -10), (3.2, -5), (8.5, 1), (3.2, .5), (2.4, 7), (1, 12), (4, 17), (0, 15)]
for s in (1, -1): panel("fin", "body", [(s * x, .75, z) for x, z in BODY], lambda p: pick(INK, 1), away=(0, -9, 0), along=(0, 0, 1), glow=True)
def spray(p):
    q = (p[2] + 7) / 17
    top = 5.5 * math.sin(math.pi * min(1, q * .8 + .12)) * (.55 + .45 * h("sp", math.floor(p[2] / 1.5)))
    return CLEAR if p[1] > top else pick(WATER, 5 if p[1] > top - 1.6 else 3)
for s in (1, -1):
    panel("fin", "spray", [(s * 1, 0, -7), (s * 6, 0, 10), (s * 8.5, 5.5, 11), (s * 2, 5.5, -7)], spray, both=True, glow=True)

# splash: foam tongues that lean outwards, a tall ring and a low one
def tongues(base, high, seed):
    """Sheet of water with a scalloped rim: round white crests, a few free drops above them."""
    def paint(p):
        r, a = polar(p)
        q = a * base / 5.4 + .5
        k, mid = math.floor(q), abs(q % 1 - .5) * 2
        tall = high * (.62 + .36 * h(seed, k))
        top = tall * (.5 + .5 * math.sqrt(max(0, 1 - mid * mid)))
        y = p[1]
        if y > top:
            d = math.hypot(mid * 2.7, y - tall - 2.2)
            return pick(WATER, 5) if d < 1.1 and h(seed, k, "e") > .45 else CLEAR
        if y > top - 1.2: return pick(WATER, 5)
        if y > top - 2.4: return pick(WATER, 4)
        if y < tall * .42 and mid < .5 - y / tall and h(seed, k, "hole") > .4 and y > 1.5: return pick(WATER, 1)
        streak = h(seed, "s", math.floor(q * 4))
        return pick(WATER, 1.3 + 2 * y / tall + (.8 if streak > .7 else -.6 if streak < .25 else 0))
    return paint


M.bone("splash", (0, 0, 0), "water")
for base, high, lean, n, turn, seed in ((14, 15, .45, 8, 0, "tall"), (19, 8, .8, 8, .5, "low")):
    for i in range(n):
        a0, a1 = (i + turn) * math.tau / n, (i + 1 + turn) * math.tau / n
        P = lambda a, r, y: (r * math.cos(a), y, r * math.sin(a))
        paint = tongues(base, high, seed + str(i % 4))
        panel("splash", "foam", [P(a0, base, 0), P(a1, base, 0), P(a1, base + lean * high, high), P(a0, base + lean * high, high)],
              lambda p, a=(a0 + a1) / 2, f=paint: f((p[0] * math.cos(a) + p[2] * math.sin(a), p[1], p[2] * math.cos(a) - p[0] * math.sin(a))), both=True, glow=True)


# earth: broken plates around the hole and clods in the air; two crossed boxes each, so no outline is a plain square
EARTH = ramp("36282d", "57423e", "7c6150", "a18262", "bfa27a", "dcc79d")


def earth(seed):
    """Calm soil: one tone per side and few flakes."""
    def paint(f, p, u, v, w, hh):
        return pick(EARTH, {"up": 3, "down": 1}.get(f, 2) + (.9 if h(seed, f, (u + v // 3) // 5, v // 4) > .9 else 0))
    return paint


def slab(bone, c, r, edge, thick, seed):
    """Torn piece of ground: sandy skin above, dark soil on the broken sides. edge = outline in (outwards, along)."""
    P = lambda q, y: c + r @ (q[0], y, q[1])
    def top(p):
        q = np.round(r.T @ (p - c), 2) + .0037                          # off the grid, so equal plates get equal texels
        n = h(seed, math.floor((q[0] + q[2] * .5) / 2.5), math.floor(q[2] / 2))
        crack = abs(q[2] - .5 + .55 * q[0] + .5 * math.sin(q[0] * 2.3)) < .42 and q[0] < 2.2
        return pick(EARTH, 1 if crack else 5 if min_edge(edge, q[0], q[2]) < .4 else 2.6 if n < .22 else 4 if n > .72 else 3)
    def soil(p):
        y = round((r.T @ (p - c))[1], 2) + .0037
        return pick(EARTH, 3 if y > thick / 2 - .6 else 1 if y < -thick / 2 + .8 else 2)
    under = [(x * .72, z * .72) for x, z in edge]
    panel(bone, "plate", [P(q, thick / 2) for q in edge], top, away=c, along=r[:, 0], grow=.05)
    panel(bone, "plate", [P(q, -thick / 2) for q in under], lambda p: pick(EARTH, .6), away=c, along=r[:, 0], grow=.05)
    for k, a in enumerate(edge):
        q = (k + 1) % len(edge)
        panel(bone, "plate", [P(a, thick / 2), P(edge[q], thick / 2), P(under[q], -thick / 2), P(under[k], -thick / 2)], soil, away=c, along=r[:, 1], grow=.1)


def min_edge(poly, x, y):
    """Distance to the outline."""
    out = 1e9
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = bx - ax, by - ay
        q = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        out = min(out, math.hypot(x - ax - q * dx, y - ay - q * dy))
    return out


M.folder("ground")
M.bone("broken_ground", (0, 0, 0), "ground")
PLATE = ([(-5, -3), (-3.2, 3.6), (1, 5.5), (4.2, 2.4), (4.8, -2.6), (1, -5)], [(-4.4, -4.6), (-5.2, 1), (-1.5, 4.8), (3.6, 3.4), (3.8, -3.4)], [(-3.4, -2), (-2.4, 2.6), (2.6, 2.9), (3, -2.8)])
for i in range(10):                                                 # the inner edge is torn up, the outer one still touches the ground
    a, tilt = (i + .5 * h("ca", i)) * math.tau / 10, 24 + 26 * h("cl", i)
    edge = PLATE[i % 3]
    r = 20.5 + 2.5 * h("cr", i)
    low = max(x for x, _ in edge) * math.sin(math.radians(tilt)) + 1
    slab("broken_ground", np.array((r * math.cos(a), low, r * math.sin(a))), matrix((0, -math.degrees(a), 0)) @ matrix((16 * h("ct", i) - 8, 0, -tilt)), edge, (2.4, 3, 2)[i % 3], "plate" + str(i % 3))
for nm, seed, n, r0, top in (("dirt", "clods_a", 9, 15, 15), ("dirt2", "clods_b", 8, 21, 9)):
    M.bone(nm, (0, 0, 0), "ground")
    for i in range(n):
        a, size = (i + .7 * h(seed, i)) * math.tau / n, (2, 1.5, 3, 4)[i % 4]
        r = r0 + 5 * h(seed, i, "r")
        R = matrix([90 * h(seed, i, k) for k in "xyz"])
        c = (r * math.cos(a), 3 + top * h(seed, i, "y"), r * math.sin(a))
        block(nm, "clod", c, (size * 1.2, size * .8, size), R, earth("clod"))
        if size > 1.5: block(nm, "clod", c, (size * .8, size * 1.05, size * .85), R @ matrix((40, 0, 35)), earth("clod"))

# the boot that comes back, with a bite in the shaft
M.bone("boot", (0, 0, 0))
HIDE = ramp("2b1b22", "503330", "7a4e39", "a37147", "cd9f64")
leather = lambda f, p, u, v, w, hh: pick(HIDE, 3 if v == 0 or f == "up" and 1 < u < w - 2 else 1 if p[1] < 2 else 2)
def bitten(f, p, *a):
    """Shaft of the boot: high at the heel, two round bites at the front."""
    z, y = p[2], p[1]
    if any(math.hypot(z - cz, y - cy) < rr for cz, cy, rr in ((-1.8, 10.4, 2.5), (1.1, 11.4, 1.5))): return CLEAR
    if 5 < y < 6: return pick(HIDE, 4 if f == "north" and abs(p[0]) < .8 else .4)      # strap and buckle
    return leather(f, p, *a)
M.cube("boot", "sole", (-2.7, 0, -5.8), (2.7, 1.1, 2.9), lambda f, *_: pick(HIDE, 0))
M.cube("boot", "toe", (-2.4, 1, -5.4), (2.4, 3.9, 2.6), leather)
M.cube("boot", "shaft", (-2.2, 3.5, -1.4), (2.2, 11, 2.7), bitten, skip=("up", "down"))
M.cube("boot", "lining", (-2.1, 7.2, -1.3), (2.1, 7.2, 2.6), lambda *_: pick(HIDE, .6))

# small things that only the website shows
DROPS, BURPS = [nth("drops", i) for i in range(3)], ["burp", "burp2"]
M.folder("web_drops")
for i, nm in enumerate(DROPS):                                      # drops that fly the same way share a bone
    M.bone(nm, (0, 0, 0), "web_drops")
    for k in range(4 if i < 2 else 3):
        q, at = .5 + .25 * (k % 3), np.array([(h("wo", i, k, x) - .5) * 9 for x in "xyz"])
        M.cube(nm, "drop", at - q, at + q, lambda f, *_: pick(WATER, 5 if f == "up" else 4), glow=True)
for i in range(2):                                                  # a small cloud: rounded lumps, lit from above
    nm = BURPS[i]
    M.bone(nm, (0, 0, 0), "web_drops")
    puff_ = lambda f, p, *_: pick(CHALK, {"up": 4, "down": 1}.get(f, 2.8 if p[1] > -.4 else 1.8))
    for x, y, z, q in ((0, 0, 0, 3), (2.2, .5, .4, 2.2), (-2, .7, -.3, 2.4), (.3, 1.7, .5, 2.2), (.6, .2, 1.9, 2)):
        M.cube(nm, "puff", (x - q / 2, y - q / 2, z - q / 2), (x + q / 2, y + q / 2, z + q / 2), puff_, rot=("y", 45 * (q < 2.3)))

# ---------------------------------------------------------------- motion: the body follows one path like a train
LEN = {"neck": 91 - NECK, "back": 91 - HIPS, "hips": 91 - STEM, "tail": 91 - FLUKE}
SPAN = {"head": (-8, 30), "jaw": (-4, 19.5), "chest": (-1, 21), "hips": (-1, 23), "tail": (-2, 18), "tail_fin": (-20, 1),
        "right_fin": (-17, 4), "left_fin": (-17, 4)}

UPPER = .42                                                       # share of the gape that the upper jaw takes
DEPTH = {"head": 7.5, "jaw": 7.5, "tail_fin": 10, "chest": 3.5, "hips": 2.5}


def path(s, up, r):
    """Point after `s` units: straight up for `up` units, over a half circle to the north, straight down."""
    if s <= up: return np.array((0, s, 0.0))
    a = (s - up) / r
    if a <= math.pi: return np.array((0, up + r * math.sin(a), -r * (1 - math.cos(a))))
    return np.array((0, up - (s - up - math.pi * r), -2 * r))


def swim(c, nose, up, r, gape, tilt=None):
    """nose, up, r, gape = curves over time. Sets the joints, the jaws and hides what is under the ground."""
    last = {}
    rows = {b: ([], []) for b in ("neck", "back", "hips", "tail", "tail_fin")}
    for t in c.times:
        s, u, q = nose(t)[0], up(t)[0], r(t)[0]
        at = lambda d: path(s - d, u, q)
        ahead = {"neck": 0, "back": LEN["neck"], "hips": LEN["back"], "tail": LEN["hips"], "tail_fin": LEN["hips"]}
        for b, (P, R) in rows.items():
            p = at(LEN["tail"] if b == "tail_fin" else LEN[b])
            d = at(ahead[b]) - p
            a = math.degrees(math.atan2(d[2], d[1]))
            a -= 360 * round((a - last.get(b, 0)) / 360)
            last[b] = a
            P.append(p - np.array(M.bones[b]["origin"], float)); R.append((a, 0, 0))
    for b, (P, R) in rows.items():
        c.put(b, "position", np.array(P)); c.put(b, "rotation", np.array(R))
    if tilt: c.put("neck", "rotation", c._grid(tilt))
    c.put("head", "rotation", c._grid(lambda t: (gape(t)[0] * UPPER, 0, 0)))
    c.put("jaw", "rotation", c._grid(lambda t: (-gape(t)[0] * (1 - UPPER), 0, 0)))


def sink(c, ground=.6):
    """Shorten every part to the piece above the ground, along its own length."""
    for b, (a0, a1) in SPAN.items():
        o, S, T = np.array(M.bones[b]["origin"], float), [], []
        got = [c.world(b, i) for i in range(c.n + 1)]
        for i, (_, R, P) in enumerate(got):
            up, lo, hi = R[1, 1], a0, a1
            edge = ground + DEPTH.get(b, 1.5) * math.sqrt(max(0, 1 - up * up))      # a leaning part is cut higher, its corners hang down
            if abs(up) < .02: lo, hi = (a0, a1) if P[1] > edge else (0, 0)
            else:
                q = (edge - P[1]) / up
                if up > 0: lo = min(a1, max(a0, q))
                else: hi = max(a0, min(a1, q))
            k = (hi - lo) / (a1 - a0)
            par = c.world(c.up[b], i)[1]
            if k < .04:                                              # hidden parts wait at the surface: between two ticks a part must not flash below
                S.append((0, 0, 0)); T.append(par.T @ np.array((0, edge - P[1], 0))); continue
            local = par.T @ R
            S.append((1, k, 1)); T.append(local @ np.array((0, lo - k * a0, 0)))
        for i in range(len(S)):
            if not any(S[j][0] for j in range(max(0, i - 1), min(len(S), i + 2))): T[i] = np.zeros(3)
        c.put(b, "scale", np.array(S)); c.put(b, "position", np.array(T))


def keys(*k): return curve([(a[0], (a[1], 0, 0), *a[2:]) for a in k])



SWEEP = -24                                                       # the fins point backwards a little, so they show their face from the side
SMALL = ("eyelid", "cheeks", "boot", "fin", "mouth_shadow")


def fly(c, bone, start, speed, t0, t1, pull=170.0, size=1.0):
    """Ballistic drop: visible from t0 until it is back on the ground."""
    v = np.array(speed, float)
    def at(t):
        q = max(0, min(t, t1) - t0)
        p = np.array(start, float) + v * q - np.array((0, pull * q * q / 2, 0))
        return p if p[1] > .5 else np.array((p[0], .5, p[2]))
    c.put(bone, "position", c._grid(at))
    c.scale(bone, (0, 0), (t0, 0, "hold"), (t0 + .05, size, "linear"), (t1 - .1, size * .8, "linear"), (t1, 0, "linear"), (c.length, 0, "linear"))


# ---- poster: the moment before the jaws close
c = Clip(M, "idle", IDLE, loop=True)
tau = math.tau / IDLE
wave = lambda mid, amp, cycles=1, lag=0.0: (lambda t: (mid + amp * math.sin(tau * cycles * t - lag), 0, 0))
c.put("shark", "rotation", c._grid(lambda t: (0, -42 + 3 * math.sin(tau * t), 0)))
swim(c, wave(57, 1.6), wave(90, 0), wave(14, 0), wave(98, 5, 1, 1.2))
for s, nm in ((1, "right_fin"), (-1, "left_fin")): c.rot(nm, (0, (0, s * SWEEP, s * 40))).sway(nm, rot=(0, 0, s * 9), cycles=1, phase=.2)
sink(c)
c.put("victim", "position", c._grid(lambda t: (0, 25 + 1.8 * math.sin(tau * t - .5), 0)))
c.rot("victim", (0, (0, -10, 0))).sway("victim", rot=(3, 5, 3), cycles=1, phase=.1)
FLAIL = {"victim_right_arm": (20, 0, 142), "victim_left_arm": (-12, 0, -150), "victim_right_leg": (28, 0, 8), "victim_left_leg": (-22, 0, -10), "victim_left_shin": (-40, 0, 0), "victim_head": (-14, 0, 0)}
for b, r in FLAIL.items():
    c.rot(b, (0, r)).sway(b, rot=[a * .09 for a in r], cycles=2, phase=h(b.replace("victim", "v")))
c.sway("victim_scarf", rot=(16, 0, 0), cycles=2)
c.scale("splash", (0, .97), (1.5, 1.05), (3, .97))
c.scale("ripple", (0, 1.5), (1.5, 1.58), (3, 1.5)); c.scale("ripple2", (0, 1.74), (1.5, 1.66), (3, 1.74))
c.rot("ripple", (0, (0, 0, 0), "linear")).spin("ripple2", -1)
for nm, turns, lag in (("dirt", 1, 0), ("dirt2", -1, .4)):
    c.spin(nm, turns); c.sway(nm, pos=(0, 1.6, 0), phase=lag)
for i, nm in enumerate(DROPS):
    a, r = i * 2.1 + .8, 15 + 5 * h("wd", i)
    c.pos(nm, (0, (r * math.cos(a), 14 + 26 * h("wy", i), r * math.sin(a)))).sway(nm, pos=(1, 3, 1), phase=i / 3)
c.hide(*SMALL, *BURPS)
c.done()

# ---- the story
c = Clip(M, "kill", KILL)
# 1 a fin circles the victim, stops in front of him, looks, dips
turn = curve([(0, 150), (.15, 162), (.55, 285), (1.05, 455), (1.4, 540)])
R0 = curve([(0, 19), (1.35, 18.4), (1.5, 16.4, "back"), (1.7, 16.4)])
def hunter(t):
    a = math.radians(turn(t)[0])                                    # 180 degrees = north, in front of the victim
    r = R0(t)[0]
    return np.array((math.sin(a) * r, 0, math.cos(a) * r))
c.put("fin_circle", "position", c._grid(hunter))
face = curve([(0, 0), (1.25, 0), (1.45, 90), (2, 90)])
c.put("fin_circle", "rotation", c._grid(lambda t: (0, turn(t)[0] - 90 - face(t)[0], 0)))
c.rot("fin", (0, (0, 0, 0)), (.3, (0, 0, 13)), (1.0, (0, 0, 15)), (1.35, (0, 0, -7)), (1.5, (0, 0, 0)))
c.pos("fin", (0, (0, .4, 0)), (.3, (0, 1.6, 0)), (1.2, (0, 1.6, 0)), (1.5, (0, .4, 0)))
c.scale("fin", (0, (.7, 0, .7)), (.05, (.8, .1, .8), "linear"), (.25, (1, 1.12, 1), "out"), (.35, (1, 1, 1)), (1.5, (1, 1, 1)), (1.57, (1, 1.12, 1)), (1.72, (.6, 0, .6), "in"), (1.75, 0, "linear"))
c.scale("pool", (0, 0), (.35, 1, "back"), (1.5, .97), (1.95, .9), (2.15, 1.08, "out"), (2.6, 1), (4.2, 1.0), (4.4, 1.12), (4.62, .97), (4.9, 0, "in"))
c.pos("pool", (0, (0, 0, 0)), (3.85, (0, 0, 0)), (4.2, (0, 0, -18)), (4.6, (0, 0, -27)), (5.0, (0, 0, -28)))
c.scale("mouth_shadow", (0, 0), (1.55, 0), (2.0, 1, "inout"), (2.1, 1.1), (2.2, 0, "linear"))
c.spin("mouth_shadow", .5)
rings = lambda bone, *spans: [c.put(bone, "scale", c._grid(curve([(0, 0)] + [k for a, b, lo, hi in spans for k in ((a, 0), (a + .05, lo, "linear"), (b - .1, hi, "out"), (b, 0, "linear"))])))]
rings("ripple", (.0, .55, .3, 1.0), (1.55, 2.05, .3, 1.1), (2.05, 2.7, .7, 1.7), (3.05, 3.75, .45, 1.15), (4.25, 4.8, .4, 1.5))
rings("ripple2", (.45, 1.1, .4, 1.15), (1.75, 2.15, .3, .9), (2.2, 2.95, .8, 1.6), (3.4, 4.0, .45, 1.1), (4.4, 4.95, .5, 1.3))
for b in ("ripple", "ripple2"): c.pos(b, (0, (0, 0, 0)), (4.0, (0, 0, 0)), (4.2, (0, 0, -28), "hold"), (5.0, (0, 0, -28)))

# 2 burst, bite, hang with full cheeks, chew, swallow, spit, wink; 3 arc back into the ground
up = curve([(0, 92), (2.48, 92), (2.74, 25), (3.85, 25), (3.97, 22), (4.2, 34)])
bow = curve([(0, 26), (3.85, 26), (4.2, 16)])                              # radius of the arc: a lazy bow while he eats, a tight one for the dive
nose = curve([(0, -30), (1.95, -30), (2.0, 10, "linear"), (2.1, 31, "linear"), (2.2, 50, "linear"), (2.3, 55, "out"), (2.45, 57), (2.55, 63),
              (2.72, 75, "out"), (2.95, 68), (3.1, 69), (3.25, 71), (3.4, 68), (3.8, 70), (3.95, 64), (4.15, 100, "in"), (4.3, 136, "linear"), (4.62, 224, "linear"), (5.0, 240)])
gape = curve([(0, 100), (2.2, 106), (2.42, 118), (2.5, 0, "in"), (2.74, 0), (2.85, 30), (2.93, 0, "in"), (2.98, 0), (3.07, 22), (3.14, 0, "in"), (3.38, 0), (3.46, 52, "out"), (3.55, 44), (3.66, 6), (3.86, 6), (4.0, 0), (4.05, 0), (4.2, 34), (4.4, 0)])
c.put("shark", "rotation", c._grid(curve([(0, (0, -130, 0)), (2.0, (0, -130, 0)), (2.3, (0, -46, 0), "out"), (2.45, (0, -40, 0)), (2.72, (0, 12, 0)), (3.0, (0, 0, 0)), (5.0, (0, 0, 0))])))
swim(c, nose, up, lambda t: (bow(t)[0], 0, 0), gape,
     curve([(0, (0, 0, 0)), (2.5, (0, 0, 0)), (2.68, (-8, 0, 0)), (2.85, (6, 0, 8)), (3.0, (2, 0, -8)), (3.14, (0, 0, 5)), (3.24, (16, 0, 0)), (3.36, (-4, 0, 0)), (3.46, (12, 0, 0), "out"), (3.58, (0, 0, 0)),
            (3.68, (5, -16, 15)), (3.86, (5, -16, 15)), (3.98, (0, 0, 0)), (5.0, (0, 0, 0))]))
c.scale("cheeks", (0, 0), (2.45, 0), (2.5, .6, "linear"), (2.64, 1.16, "out"), (2.74, 1.02), (2.85, 1.1), (2.93, .94), (3.05, 1.1), (3.14, .96), (3.22, 1.06), (3.38, .94), (3.5, 0, "in"), (5.0, 0))
gulp = curve([(0, 0), (3.12, 0), (3.42, 1, "inout"), (5.0, 1)])
def lump(i):
    """The mouthful sits in the cheeks, then slides down the throat inside the chest."""
    q, (_, S, _), (_, N, _), (_, C, _) = gulp(c.times[i])[0], *(c.world(b, i) for b in ("shark", "neck", "back"))
    p = c.point("neck", (0, NECK + 5, -2), c.times[i]) * (1 - q) + c.point("back", (0, 45, -1), c.times[i]) * q
    return S.T @ p - (0, NECK + 5, -2), euler(S.T @ N) * (1 - q) + euler(S.T @ C) * q
way = [lump(i) for i in range(c.n + 1)]
c.put("cheeks", "position", np.array([p for p, _ in way])); c.put("cheeks", "rotation", np.array([a for _, a in way]))
c.pos("cheeks", (0, (0, 0, 0)), (2.74, (0, 0, 0)), (2.86, (2, 0, 0)), (3.0, (-2, 0, 0)), (3.12, (0, 0, 0)))
for s, nm in ((1, "right_fin"), (-1, "left_fin")):
    c.rot(nm, (0, (0, s * SWEEP, s * -30)), (2.0, (0, s * SWEEP, s * -30)), (2.2, (0, s * SWEEP, s * 46), "out"), (2.45, (0, s * SWEEP, s * 40)), (2.55, (0, s * SWEEP, s * -22), "in"), (2.8, (0, s * SWEEP, s * 26)), (3.0, (0, s * SWEEP, s * 4)),
          (3.2, (0, s * SWEEP, s * -8)), (3.36, (0, s * SWEEP, s * 2)), (3.47, (0, s * SWEEP, s * 34), "out"), (3.65, (0, s * SWEEP, s * 8)), (3.95, (0, s * SWEEP, s * 40)), (4.2, (0, s * SWEEP, s * -28)), (5.0, (0, s * SWEEP, s * -28)))
c.rot("tail_fin", (0, (0, 0, 0)), (3.95, (0, 0, 0)), (4.2, (24, 0, 0)), (4.4, (-24, 0, 0)), (4.55, (30, 0, 0)))
sink(c)
c.scale("eyelid", (0, 0), (3.6, 0, "hold"), (3.65, (1, 1, 1), "linear"), (3.88, (1, 1, 1)), (3.93, 0, "linear"), (5.0, 0))

# 4 the victim: only place, yaw and size tell the story, the limbs add to it
hinge = lambda t: c.point("neck", HINGE, t)
def rider(t):
    if t < 2.1: return (0, 0, 0)
    y = max(0, hinge(t)[1] - 3)
    return (0, y * min(1, (t - 2.1) / .1 + .3), 0)
c.put("victim", "position", c._grid(rider))
c.pos("victim", (0, (0, 0, 0)), (.12, (0, 0, 0)), (.2, (0, 3.2, 0), "out"), (.3, (0, 0, 0), "in"), (1.7, (0, 0, 0)), (1.95, (0, 1.2, 0)), (2.1, (0, 3, 0)), (2.2, (0, 2, 0)), (2.42, (0, 4, 0), "out"), (2.5, (0, -4, 0), "in"))
c.rot("victim", (0, (0, -40, 0)), (.2, (0, -30, 0)), (.75, (0, 140, 0)), (1.2, (0, 280, 0)), (1.5, (0, 360, 0)), (2.0, (0, 360, 0)), (2.45, (0, 400, 0)))
c.scale("victim", (0, 1), (2.42, 1), (2.5, 0, "linear"), (5.0, 0))
A = lambda b, r: c.rot(b, (0, (0, 0, 0)), (.2, [a * .25 for a in r]), (.5, (0, 0, 0)), (1.75, (0, 0, 0)), (2.05, [a * .2 for a in r]), (2.25, r, "out"), (2.45, [a * 1.1 for a in r]))
for b, r in FLAIL.items():
    if b != "victim_head": A(b, r)
c.rot("victim_head", (0, (0, 0, 0)), (.18, (10, 0, 0)), (.4, (-6, 0, 0)), (1.6, (-8, 0, 0)), (1.8, (-38, 0, 0)), (2.05, (-34, 0, 0)), (2.2, (20, 0, 0)))
c.rot("victim_scarf", (0, (0, 0, 0)), (.7, (26, 0, 0)), (1.3, (22, 0, 0)), (1.6, (0, 0, 0)), (2.1, (0, 0, 0)), (2.25, (-20, 0, 0)), (2.45, (60, 0, 0)))

# 5 splashes, earth, the boot
far = (0, 0, -32)
for b in ("splash", "broken_ground", "dirt", "dirt2"): c.pos(b, (0, (0, 0, 0)), (4.05, (0, 0, 0)), (4.1, far, "hold"), (5.0, far))
# after the burst the splash falls back and stays as a collar of foam around the body
c.scale("splash", (0, 0), (2.0, 0), (2.05, (.7, .5, .7), "linear"), (2.25, (1, 1.2, 1), "out"), (2.4, (1.08, 1.02, 1.08)), (2.7, (.9, .4, .9), "in"), (2.85, (.54, .32, .54), "out"), (3.0, (.58, .5, .58)),
        (3.3, (.62, .3, .62)), (3.5, (.55, .46, .55)), (3.75, (.62, .3, .62)), (3.95, (.7, 0, .7), "in"), (4.0, 0, "linear"),
        (4.2, 0), (4.25, (.45, .4, .45), "linear"), (4.4, (.86, 1.15, .86), "out"), (4.52, (.92, .9, .92)), (4.78, (1.05, 0, 1.05), "in"), (4.85, 0, "linear"), (5.0, 0))
c.scale("broken_ground", (0, 0), (2.0, 0), (2.05, .7, "linear"), (2.2, 1.08, "out"), (2.35, 1), (3.55, 1), (3.9, 0, "in"), (5.0, 0))
c.rot("dirt", (0, (0, 0, 0)), (2.0, (0, 0, 0)), (2.8, (0, 50, 0)), (4.2, (0, 0, 0)), (4.9, (0, -50, 0)))
c.rot("dirt2", (0, (0, 0, 0)), (2.0, (0, 0, 0)), (2.8, (0, -35, 0)), (4.2, (0, 0, 0)), (4.9, (0, 40, 0)))
for b, big, high in (("dirt", 1.25, 26), ("dirt2", 1.15, 13)):
    c.scale(b, (0, 0), (2.0, 0), (2.05, .35, "linear"), (2.35, big, "out"), (2.6, big), (2.9, 0, "in"), (4.23, 0), (4.28, .3, "linear"), (4.45, big * .72, "out"), (4.6, big * .7), (4.85, 0, "in"), (5.0, 0))
    c.pos(b, (0, (0, 0, 0)), (2.0, (0, 0, 0)), (2.4, (0, high, 0), "out"), (2.9, (0, 0, 0), "in"), (4.2, (0, 0, 0)), (4.45, (0, high * .6, 0), "out"), (4.85, (0, 0, 0), "in"))
lips = c.point("jaw", (0, Y(17), 0), 3.45)
def boot(t):
    a, b = lips - (0, 3, 0), np.array((-23, 0, -20))
    if t < 3.45: return a
    x = min(1, (t - 3.45) / .4)
    p = a + (b - a) * x + np.array((0, 4 * 9 * x * (1 - x), 0))
    if t > 3.85: p[1] += 5 * max(0, 1 - ((t - 3.97) / .12) ** 2)
    return p
c.put("boot", "position", c._grid(boot))
c.rot("boot", (0, (0, 0, 0)), (3.45, (100, 40, 0)), (3.85, (-360, 40, 0), "linear"), (3.97, (-375, 60, 10)), (4.09, (-360, 60, 0)), (4.5, (-360, 60, 0)), (4.8, (-385, 60, 0)))
c.scale("boot", (0, 0), (3.4, 0), (3.45, .6, "linear"), (3.55, 1.4, "out"), (3.85, 1.35), (3.9, (1.5, 1, 1.5), "linear"), (4.0, 1.35), (4.5, 1.35), (4.75, 0, "in"), (5.0, 0))

for i, a in enumerate((.6, 3.5)):                                    # drops: two handfuls at the burst, one at the dive
    fly(c, DROPS[i], (9 * math.cos(a), 6, 9 * math.sin(a)), (22 * math.cos(a), 95 + 40 * h("vy", i), 22 * math.sin(a)), 2.05, 2.05 + 1.15 + .3 * h("vy", i))
fly(c, DROPS[2], (5, 3, -27), (20, 48, 8), 4.2, 4.9)
for nm, side, t0 in (("burp", 4, 3.5), ("burp2", -3, 3.6)):                   # the burp drifts up and away
    c.pos(nm, (0, lips + (0, 1, -4)), (t0, lips + (0, 1, -4)), (t0 + .6, lips + (side, 11, -15), "out"), (5.0, lips + (side, 11, -15)))
    c.rot(nm, (0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + .6, (0, side * 12, side * 3), "out"))
    c.scale(nm, (0, 0), (t0, 0), (t0 + .05, .5, "linear"), (t0 + .3, 1.35, "out"), (t0 + .6, 0, "in"), (5.0, 0))
c.done(trim=True)
fit_victim(M)
M.hitbox(8, 8)                                                     # small: nobody is meant to hit the shark, but ModelEngine asks for one
M.save(OUT)
print("bones with cubes:", sum(any(isinstance(x, str) for x in b["children"]) for n, b in M.bones.items() if not n.startswith(("web_", "victim"))))

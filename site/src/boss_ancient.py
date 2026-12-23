"""Khorundal, Warden of the Buried Sun: a temple that stood up. Its parts do not touch, runes hold them together.

Weight comes from the outline (shoulders four times as wide as the head, fists near the ground) and from timing.
One shoulder still carries a temple roof with a tree, the other is raw rock with a broken column. The heart is a
bronze sun disc. The hands float, so their paths are written in world space and the upper arms aim at them.
"""
from bossa_craft import CLEAR, HERE, Boss, arrange, blob, cos, euler, finish, h, hit, mat, math, mc_speed, np, pi, pick, ramp, sin, skill, stride, sway, timeline, track, write_json

STONE = ramp("2a2d33", "42484b", "5d6563", "7c857d", "9da596", "c3c8b3")
DARK = ramp("16171f", "23252f", "343842", "4a5058", "656d70")
GOLD = ramp("5e3512", "94601b", "c98f2a", "eec04a", "fbe58e", "fffbdc")
MOSS = ramp("1f3a22", "31562a", "4b7a2f", "729f38", "a5c654")
BARK = ramp("2a1c18", "46302a", "67493a", "8a684c")
LEAF = ramp("8a2f2a", "bf4a2e", "e5743a", "f6a44e", "ffd27c")
SUN = ramp("b4380a", "ef7418", "ffb12e", "ffe07a", "fffbe6")

m = Boss("boss_ancient")
FRET = ("111110", "100010", "101110", "101000", "101111")      # one key of the carved border


# ------------------------------------------------------------------ materials
def stone(seed, moss=0.0, r=STONE, base=2.6, course=0, inlay=None, chip=True, under=False):
    """Weathered block: large calm patches, lit upper edge, chipped corners, a few cracks, moss that grows from the top."""
    def paint(f, p, u, v, w, hh):
        if f == "down" and not under:
            return pick(r, base - 1.4)
        f = "up" if f == "down" else f
        s = seed + ("u" if f == "up" else "n")                   # faces of equal size share one tile
        k = base + (1.5 * blob(s, u, v, 7) - 0.75)
        if v == 0 or (u == 0 and f != "up"):
            k += 0.9
        if v == hh - 1 or u == w - 1:
            k -= 1
        if chip and min(u, w - 1 - u) + min(v, hh - 1 - v) < 2 + 2 * h(s, u > w / 2, v > hh / 2):
            k -= 1.2
        if course and f != "up":
            row = v // course
            if v % course == 0 and row:
                k -= 1.5
            elif (u + (row % 2) * course) % (course * 2) == 0 and v > 0:
                k -= 1.3
        crack = abs(u - w * h(s, "c") - 3 * sin(v * 0.6 + 5 * h(s, "d"))) < 0.6 and h(s, "e", v // 5) > 0.35
        if crack and w > 10 and hh > 10:
            k = base - 2
        if inlay and f in inlay[0]:
            g = inlay[1](u, v, w, hh, f)
            if g:
                return pick(GOLD, g + (0.6 if v < hh / 2 else 0))
            if inlay[1](u, v - 1, w, hh, f):
                k -= 1.2                                        # shadow under the metal
        if moss:
            n = blob(s + "m", u, v, 5)
            grow = n > 1.05 - moss if f == "up" else n * (1 - v / (hh * 0.75)) > 0.72 - moss * 0.6
            if grow:
                return pick(MOSS, 1.2 + 2.6 * blob(s + "n", u, v, 3) + (0.8 if v == 0 else 0))
        return pick(r, k)
    return paint


def fret(row0, bright=3):
    """Carved key pattern running along the face at the given row (negative counts from the bottom)."""
    def g(u, v, w, hh, f):
        y = v - (row0 if row0 >= 0 else hh + row0)
        x = (u - (w % 6) // 2) % 6
        return bright - 0.5 if 0 <= y < 5 and FRET[y][x] == "1" and (w % 6) // 2 <= u < w - (w % 6 + 1) // 2 else 0
    return g


def frame(inset=2, bright=3):
    def g(u, v, w, hh, f):
        d = min(u, v, w - 1 - u, hh - 1 - v)
        return bright if d == inset else 0
    return g


def gold(base=2.6, seed="g"):
    def paint(f, p, u, v, w, hh):
        edge = 1.2 if v == 0 or u == 0 else -1.2 if v == hh - 1 or u == w - 1 else 0
        green = blob(seed + f, u, v, 4) > 0.78
        return pick(MOSS, 1.5) if green and edge <= 0 else pick(GOLD, base + edge + 0.8 * blob(seed, u + v, v, 5) - 0.4)
    return paint


def disc_star(points, r):
    """Drum face: a pointed star in the middle, then rings of dashes and hooks."""
    def paint(f, p, u, v, w, hh):
        x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
        d, a = math.hypot(x, y) / (w / 2), math.atan2(y, x)
        if d > 1:
            return CLEAR
        ray = abs(((a * points / (2 * pi)) % 1) - 0.5) * 2
        star = 0.24 + 0.36 * ray ** 1.4
        if d < star:
            return pick(r, 5 - 3.2 * d / 0.6)
        if d < 0.62:
            return pick(r, 0)
        if d < 0.70 or d > 0.94:
            return pick(r, 2.6)
        return pick(r, 2.2 if (a * 24 / (2 * pi)) % 1 < 0.5 else 0.2)
    return paint


def drape_(seed, r=MOSS):
    """Hanging moss: strands of different length."""
    def paint(f, p, u, v, w, hh):
        x = u if f in ("north", "east") else w - 1 - u
        long = hh * (0.35 + 0.65 * h(seed, x // 2)) * (0.75 + 0.25 * h(seed, x, "s"))
        return CLEAR if v > long else pick(r, 3.6 - 2.8 * v / hh + (0.7 if x % 3 == 0 else 0))
    return paint


def runes(seed, r=SUN, every=6):
    """Rows of angular signs."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"):
            return CLEAR
        x, y = u % every, v % every
        q = (seed, f, u // every, v // every)
        if x > 3 or y > 3 or h(*q) < 0.25 or u // every * every + 4 > w:
            return CLEAR
        bar = (x in (0, 3) and h(*q, x) > 0.4) or (y in (0, 2, 3) and h(*q, "y", y) > 0.55)
        return pick(r, 3 if (x + y) % 2 else 2.4) if bar else CLEAR
    return paint


def fire_cracks(seed, r=SUN, amount=1.0, faces=("north", "south", "east", "west", "up")):
    """Net of glowing cracks between dark plates: borders of cells of a jittered grid."""
    def cells(u, v, f):
        best = []
        for i in range(-1, 2):
            for j in range(-1, 2):
                a, b = u // 10 + i, v // 10 + j
                best.append((math.hypot((a + h(seed, f, a, b)) * 10 - u, (b + h(seed, f, b, a, 1)) * 10 - v), (a, b)))
        best.sort()
        return best[1][0] - best[0][0]

    def paint(f, p, u, v, w, hh):
        if f not in faces:
            return CLEAR
        d = cells(u, v, f)
        return CLEAR if d > 1.7 * amount else pick(r, 4.4 - 2.4 * d / amount)
    return paint


def halo(r, solid):
    """Broken sun wheel: ring, twelve rays, one bite missing."""
    def paint(f, p, u, v, w, hh):
        x, y = p[0], p[1] - 110
        d, a = math.hypot(x, y) / 24, math.atan2(y, x)
        ray = abs(((a * 12 / (2 * pi) + 0.5) % 1) - 0.5) * 2
        if 0.5 < a < 0.95 and d > 0.5 + 0.1 * sin(a * 30):
            return CLEAR
        ring, spike = 0.58 < d < 0.74, 0.7 < d < 0.98 - 0.02 * h(int(a * 6)) and ray < (0.98 - d) * 1.9
        inner = 0.5 < d < 0.54
        if solid:
            if not (ring or spike or inner):
                return CLEAR
            dash = ring and 0.63 < d < 0.69 and (a * 36 / (2 * pi)) % 1 < 0.5
            return pick(r, 0.6 if dash else 2.4 + (1.2 if y > 0 else 0) + (0.8 if spike else 0) - (1 if d > 0.72 and not spike else 0))
        flame = ray < (1.0 - d) * 2.6 and d > 0.5
        return pick(r, 4.6 - 6 * abs(d - 0.66)) if (ring and not spike) or flame else CLEAR
    return paint


# ------------------------------------------------------------------ pelvis, waist, legs
m.bone("root", (0, 0, 0))
m.bone("mover", (0, 0, 0), "root")             # leaps, spins and falls; effects stay on the root
m.shift = (0, 6, 0)
m.bone("body", (0, 42, 0), "mover")
m.cube("body", "pelvis", (-15, 36, -11), (15, 49, 11), stone("pelvis", 0.15, inlay=(("north", "south"), fret(3))))
m.cube("body", "hip_plate", (-19, 40, -8), (19, 47, 8), stone("hips", 0.1, base=2.2))
m.cube("body", "tasset", (-7, 20, -14), (7, 45, -11), stone("tasset", 0.12, base=3, inlay=(("north",), lambda u, v, w, hh, f: 3 if min(u, w - 1 - u) == 1 or v in (1, hh - 2) else (3.6 if math.hypot(u + .5 - w / 2, v - 8) < 3.6 and math.hypot(u + .5 - w / 2, v - 8) > 1.6 else 0))))
m.cube("body", "tasset_moss", (-9, 14, 11.6), (9, 40, 11.6), drape_("tm"))
m.shift = (0, 0, 0)
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"leg_{s}", (g * 17, 46, 0), "body")
    m.bone(f"shin_{s}", (g * 17, 26, 0), f"leg_{s}")
    m.bone(f"foot_{s}", (g * 17, 7, 0), f"shin_{s}")
m.pair("leg_{}", "thigh", (8.5, 23, -9), (25.5, 49, 9), stone("thigh", 0.12))
m.pair("shin_{}", "knee", (10, 21, -13), (24, 33, -6), gold(2.4, "knee"))
m.pair("shin_{}", "shin", (7.5, 5, -10.5), (26.5, 28, 10.5), stone("shin", 0.1, base=2.9, inlay=(("north", "east", "west", "south"), fret(-8))))
m.pair("foot_{}", "foot", (6, 0, -16), (28, 8, 12), stone("foot", 0.16, base=2.3))
m.pair("foot_{}", "toe", (8, 0, -19), (16.5, 6, -15), stone("toe", 0, base=3))
m.pair("foot_{}", "toe_b", (18, 0, -19), (26, 6, -15), stone("toeb", 0, base=2.8))
m.leg("right", "leg_r", "shin_r", "foot_r", target=(22, 7, -8), yaw=-14)
m.leg("left", "leg_l", "shin_l", "foot_l", target=(-22, 7, 6), yaw=20)

m.shift = (0, 9, 0)
m.bone("spine", (0, 52, 0), "body")
m.cube("spine", "spine_light", (-4, 44, -4), (4, 64, 4), runes("spine", every=5), glow=True)
m.cube("spine", "vertebra", (-11, 51.5, -9), (11, 56.5, 9), stone("vert", 0.1, DARK, 2.6), rot=("y", 22.5))

# ------------------------------------------------------------------ chest: dark core inside a shell of temple blocks
m.shift = (0, 14, 0)
m.bone("chest", (0, 60, 0), "body", (-9, 0, 0))
m.cube("chest", "core", (-17, 59, -12), (17, 93, 12), stone("core", 0, DARK, 2.0, chip=False))
m.bone("core_light", (0, 76, 0), "chest")
m.cube("core_light", "core_fire", (-17.3, 58.7, -12.3), (17.3, 93.3, 12.3), fire_cracks("core"), glow=True)
m.cube("chest", "yoke", (-24, 88, -15), (24, 98, 14), stone("yoke", 0.35, base=2.7, inlay=(("north", "south"), fret(3))))
m.cube("chest", "yoke_moss", (-25, 78, -15.4), (-9, 97, -15.4), drape_("ym"))
SHELL = {"shell_1": ((3, 60, -20), (27, 88, -9), 0.12), "shell_2": ((-27, 58, -20), (-3, 88, -9), 0.3), "shell_3": ((-23, 62, 9), (23, 89, 18), 0.3),
         "shell_4": ((17, 57, -10), (28, 86, 10), 0.12), "shell_5": ((-28, 60, -10), (-17, 87, 10), 0.35)}
for n, (lo, hi, green) in SHELL.items():
    m.bone(n, [(a + b) / 2 for a, b in zip(lo, hi)], "chest")
    m.cube(n, n, lo, hi, stone(n, green, course=0, base=2.8, inlay=(("north", "south", "east", "west"), frame(2, 2.6) if n in ("shell_1", "shell_2") else fret(-8))))
m.bone("heart", (0, 75, -20), "chest")
for k, turn in enumerate((0, 45)):
    m.cube("heart", f"heart_rim{k}", (-12, 63, -24 + 0.1 * k), (12, 87, -18), gold(2.8, "rim"), rot=("z", turn) if turn else None, skip=("south",))
m.bone("heart_light", (0, 75, -21), "heart")
m.cube("heart_light", "heart_sun", (-12, 63, -24.4), (12, 87, -24.4), disc_star(8, SUN), glow=True, skip=("south",))

# ------------------------------------------------------------------ head: a carved mask, too small for the body
m.bone("h_head", (0, 95, -8), "chest")


def mask(f, p, u, v, w, hh):
    base = stone("mask", 0.1, base=3.4)(f, p, u, v, w, hh)
    if f != "north":
        return base
    x, y = abs(u + 0.5 - w / 2), v
    if 8 <= y <= 12 and 2 < x < 8:
        return DARK[0]                                           # deep eye sockets
    if y > 12 and x > 5 and abs(x - 7 + (y - 13) * 0.25) < 1:
        return pick(GOLD, 2.6)                                   # tear lines
    if y < 6 and x < 1:
        return pick(GOLD, 3.4)
    return base


m.cube("h_head", "mask", (-9, 93, -25), (9, 114, -9), mask)
m.cube("h_head", "brow", (-10, 105.5, -27.5), (10, 109.5, -22), stone("brow", 0.2, base=3.6, inlay=(("north",), lambda u, v, w, hh, f: 3 if v == 1 else 0)))
m.cube("h_head", "nose", (-2, 97, -27.4), (2, 107, -24), stone("nose", 0, base=3.6, chip=False))
m.pair("h_head", "eye", (3, 101, -25.6), (7.6, 104.4, -24.4), lambda f, p, u, v, w, hh: pick(SUN, 3 if v < hh - 1 else 1.6), glow=True)
m.pair("h_head", "ear", (9, 90, -20), (12.4, 107, -12), gold(2.6, "ear"))
m.cube("h_head", "crown", (-7, 113, -22), (7, 118, -11), gold(3, "crown"))
m.cube("h_head", "crown_top", (-3.5, 117, -20), (3.5, 124, -13), stone("ct", 0.1, base=3.2, inlay=(("north", "south"), frame(1, 3))))
m.bone("jaw", (0, 96, -18), "h_head")
m.cube("jaw", "jaw", (-6.5, 86, -27), (6.5, 95.5, -17), stone("jaw", 0.1, base=3.2, inlay=(("north",), lambda u, v, w, hh, f: 2.8 if v > 1 and u % 3 == 1 else 0)))
m.bone("halo", (0, 110, 4), "chest")
m.cube("halo", "halo", (-24, 86, 4), (24, 134, 4), halo(GOLD, True))

# ------------------------------------------------------------------ shoulders
m.bone("pauldron_r", (33, 90, 0), "chest")
m.cube("pauldron_r", "rock", (22, 80, -17), (54, 107, 16), stone("rock", 0.4, base=2.5), rot=("z", -22.5))
m.cube("pauldron_r", "rock_low", (30, 76, -14), (56, 92, 13), stone("rockl", 0.1, base=2.2))
m.cube("pauldron_r", "column", (36, 102, -7), (48, 124, 5), stone("col", 0.1, base=3.4, inlay=(("north", "east", "south", "west"), lambda u, v, w, hh, f: 2.6 if v in (hh - 9, hh - 11) else 0)), rot=("z", -22.5), origin=(42, 104, -1))
m.cube("pauldron_r", "shard", (24, 100, 4), (33, 113, 12), stone("shard", 0.2, base=2.9), rot=("x", 22.5))
m.cube("pauldron_r", "rock_moss", (34, 68, -17.6), (54, 92, -17.6), drape_("rm"))

ROOF = ramp("3a1f1c", "5c2f25", "834636", "a9654a", "cc8f68")


def tiles(f, p, u, v, w, hh):
    """Old roof tiles: rounded ribs, moss in the gutters."""
    if f == "down":
        return pick(BARK, 1.5 + (u % 4 == 0))
    if f != "up":
        return pick(GOLD, 2.4) if v == hh - 1 else pick(ROOF, 3.6 if u % 4 in (1, 2) else 1)
    if blob("tiles", u, v, 5) > 0.7:
        return pick(MOSS, 1.5 + 2 * blob("t2", u, v, 3))
    return pick(ROOF, (3.4 if u % 4 in (1, 2) else 1.2) - (0.9 if v % 6 == 5 else 0))


def shrine(f, p, u, v, w, hh):
    if f in ("up", "down"):
        return pick(STONE, 1.5)
    if u % 8 < 2 or v < 1:
        return pick(STONE, 3.8 if u % 8 == 0 else 2.8)
    return pick(BARK, 0.4 if v % 3 else 1.6) if v > 2 else pick(GOLD, 2.6)


m.bone("pauldron_l", (-33, 88, 0), "chest")
m.cube("pauldron_l", "base", (-54, 76, -14), (-24, 90, 13), stone("base", 0.25, base=2.6, inlay=(("north", "west", "south"), fret(-7))))
m.cube("pauldron_l", "eave", (-60, 97, -20), (-19, 101, 19), tiles)
m.cube("pauldron_l", "wall", (-53, 89, -13), (-26, 98, 12), shrine)
m.cube("pauldron_l", "roof", (-54, 100, -14), (-25, 105, 13), tiles)
m.cube("pauldron_l", "ridge", (-50, 104, -3), (-29, 108, 3), tiles)
for k, (x, zz, rot) in enumerate(((-60, -20, 22.5), (-60, 15, 22.5), (-22, -20, -22.5))):
    m.cube("pauldron_l", f"horn{k}", (x - 4 if x < -40 else x, 100, zz), (x + 4 if x < -40 else x + 7, 103, zz + 4), gold(3, "tip"), rot=("z", -rot))
m.bone("tree", (-42, 104, 4), "pauldron_l", (0, 0, 8))
m.cube("tree", "trunk", (-44, 103, 2), (-40, 121, 6), lambda f, p, u, v, w, hh: pick(BARK, 2.6 - (u % 2) - (v % 5 == 0)))
m.cube("tree", "branch", (-43, 117, 3), (-32, 119.4, 5.4), lambda f, p, u, v, w, hh: pick(BARK, 2.4 - (v % 2)), rot=("z", 22.5))


def leaves(seed, cut=0.4):
    def paint(f, p, u, v, w, hh):
        n = blob(seed + f, u, v, 3)
        edge = min(u, v, w - 1 - u, hh - 1 - v)
        if n < cut * (1.35 if edge == 0 else 0.55):
            return CLEAR
        return pick(LEAF, 0.6 + 3.6 * blob(seed, u + 9, v, 4) + (0.8 if v < hh / 3 else 0) - (0.8 if f == "down" else 0))
    return paint


m.cube("tree", "crown_a", (-55, 119, -7), (-33, 129, 14), leaves("a"))
m.cube("tree", "crown_b", (-50, 126, -3), (-37, 135, 10), leaves("b"))
m.cube("tree", "crown_c", (-37, 118, -2), (-24, 126, 10), leaves("c"))
m.cube("pauldron_l", "eave_moss", (-58, 84, -20.4), (-36, 99, -20.4), drape_("em"))
m.cube("pauldron_l", "roots", (-60.4, 80, -8), (-60.4, 99, 14), drape_("rt", BARK))

# ------------------------------------------------------------------ arms: the lower halves float, held by rune rings
m.bone("arm_r", (42, 86, 0), "chest", (26, 0, 14))
m.cube("arm_r", "upper_r", (34, 60, -8), (50, 87, 8), stone("ur", 0.15, base=2.3, inlay=(("north", "east", "south"), lambda u, v, w, hh, f: 2.8 if v in (hh - 4, hh - 6) else 0)))
m.bone("arm_l", (-40, 82, 0), "chest", (30, 0, -14))
m.cube("arm_l", "upper_l", (-47, 58, -7), (-33, 83, 7), stone("ul", 0.15, base=2.3))


def ring_flat(r0):
    def paint(f, p, u, v, w, hh):
        x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
        d, a = math.hypot(x, y) / (w / 2), math.atan2(y, x)
        if d > 1 or d < r0:
            return CLEAR
        if d > 0.88 or d < r0 + 0.1:
            return pick(SUN, 2.6)
        return pick(SUN, 3.4) if h("ring", int((a + pi) * 6), int(d * 9)) > 0.5 else CLEAR
    return paint


m.shift = (8, 8, -10)
m.bone("forearm_r", (44, 55, -6), "mover", (8, 0, 5))
m.cube("forearm_r", "forearm_r", (33, 30, -17), (55, 54, 5), stone("fr", 0.12, base=2.8, inlay=(("north", "east", "south", "west"), fret(3))))
m.cube("forearm_r", "cuff_r", (31.5, 34, -18.5), (56.5, 39, 6.5), gold(2.6, "cuff"))
m.bone("hand_r", (44, 31, -6), "forearm_r")
m.cube("hand_r", "fist_r", (31, 8, -19), (57, 32, 7), stone("fist", 0.18, base=2.5, under=True))
m.cube("hand_r", "knuckles_r", (32.5, 9, -23), (55.5, 20, -17), stone("kn", 0, base=3.3, inlay=(("north",), lambda u, v, w, hh, f: 3 if u % 6 == 2 and 3 < v < 8 else 0)))
m.cube("hand_r", "thumb_r", (25, 12, -17), (32, 25, -7), stone("thumb", 0.1, base=3))
m.bone("runes_r", (44, 58, -6), "forearm_r")
m.cube("runes_r", "runes_r", (29, 57.5, -21), (59, 57.5, 9), ring_flat(0.66), glow=True)

m.shift = (-8, 11, -12)
m.bone("forearm_l", (-42, 54, -6), "mover", (12, 0, -8))


def fluted(f, p, u, v, w, hh):
    base = stone("flute", 0.1, base=3.2)(f, p, u, v, w, hh)
    return base if f in ("up", "down") or v < 2 or v > hh - 3 else pick(STONE, 1.6) if u % 4 == 0 else base


m.cube("forearm_l", "drum", (-51, 31, -15), (-33, 52, 3), fluted)
m.cube("forearm_l", "drum_turn", (-51, 31.1, -15), (-33, 51.9, 3), fluted, rot=("y", 45))
m.cube("forearm_l", "capital", (-54, 47, -18), (-30, 53, 6), stone("cap", 0.2, base=3, inlay=(("north", "south", "west", "east"), lambda u, v, w, hh, f: 2.8 if v == 2 or (v == 3 and u % 4 < 2) else 0)))
m.bone("hand_l", (-42, 31, -6), "forearm_l")
m.cube("hand_l", "palm_l", (-53, 18, -16), (-31, 31.5, 4), stone("palm", 0.12, base=2.5, under=True))
for k in range(3):
    x = -52.5 + 7.4 * k
    m.bone(f"finger_l{k}", (x + 3, 20, -13), "hand_l", (14, 0, 0))
    m.cube(f"finger_l{k}", f"finger_l{k}", (x, 5, -17), (x + 6, 21, -10), stone(f"fg{k}", 0, base=2.9, inlay=(("north",), lambda u, v, w, hh, f: 3 if v in (5, 6) else 0)))
m.bone("thumb_l", (-32, 25, -8), "hand_l", (0, 0, 20))
m.cube("thumb_l", "thumb_l", (-34, 10, -12), (-28, 26, -5), stone("thl", 0, base=2.9))
m.bone("runes_l", (-42, 57, -6), "forearm_l")
m.cube("runes_l", "runes_l", (-56, 56.5, -20), (-28, 56.5, 8), ring_flat(0.66), glow=True)
m.shift = (0, 0, 0)
m.aims += [("arm_r", "forearm_r"), ("arm_l", "forearm_l")]

# ------------------------------------------------------------------ rubble that hovers around the shoulders
for k, (x, y, zz, a) in enumerate(((70, 124, 8, 6), (-74, 92, 10, 6), (24, 142, 14, 6), (-14, 128, 22, 6)), 1):
    m.bone(f"rubble_{k}", (x, y, zz), "chest", (20 * k, 35 * k, 10))
    m.cube(f"rubble_{k}", f"rubble_{k}", (x - a, y - a * 0.8, zz - a), (x + a, y + a * 0.8, zz + a), stone("rubble", 0.25, base=2.8))

# ------------------------------------------------------------------ second phase: the sun shows through
BLAZES = []


def blaze(name, parent, lo, hi, seed, amount=0.8, **k):
    m.bone(name, [(a + b) / 2 for a, b in zip(lo, hi)], parent)
    m.cube(name, name, [a - 0.35 for a in lo], [a + 0.35 for a in hi], fire_cracks(seed, amount=amount), glow=True, **k)
    BLAZES.append(name)


m.shift = (8, 8, -10)
blaze("blaze_fist", "hand_r", (31, 8, -19), (57, 32, 7), "bf")
blaze("blaze_forearm", "forearm_r", (33, 30, -17), (55, 54, 5), "bfa")
m.shift = (-8, 11, -12)
blaze("blaze_palm", "hand_l", (-53, 18, -16), (-31, 31.5, 4), "bp")
m.shift = (0, 14, 0)
blaze("blaze_rock", "pauldron_r", (30, 76, -14), (56, 92, 13), "br")
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"blaze_eye_{s}", (g * 5.5, 103, -25.4), "h_head")
    BLAZES.append(f"blaze_eye_{s}")


def eye_fire(f, p, u, v, w, hh):
    k = 1 - v / hh
    off = abs(u + 0.5 - w / 2 - 2.5 * k * k * 2) / (w / 2)
    return CLEAR if off > (1 - k) * (0.75 + 0.25 * (v % 3 == 0)) + 0.12 else pick(SUN, 4.2 - 3.4 * k)


m.pair("blaze_eye_{}", "eye_fire", (1.5, 101, -26), (11.5, 118, -26), eye_fire, glow=True)
m.bone("blaze_halo", (0, 110, 4), "halo")
m.cube("blaze_halo", "halo_fire", (-24, 86, 4.3), (24, 134, 4.3), halo(SUN, False), glow=True)
BLAZES.append("blaze_halo")
m.shift = (0, 0, 0)
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"blaze_shin_{s}", (g * 17, 16, 0), f"shin_{s}")
    BLAZES.append(f"blaze_shin_{s}")
m.pair("blaze_shin_{}", "shin_fire", (7.1, 5, -10.9), (26.9, 28, 10.9), fire_cracks("bs", amount=0.7), glow=True)

# The plates of the shell leave the chest and circle around him. They are bones of their own, because the wheel they sit
# on turns by itself; the plates on the chest are gone from then on.
ORBIT_R, FACING = 82, {"shell_1": 180, "shell_2": 180, "shell_4": -90, "shell_5": 90}
m.bone("orbit", (0, 78, 0), "mover")
CHEST, ROCKS = m.fk({})["chest"][0], []
for k, (n, (lo, hi, green)) in enumerate(SHELL.items()):
    a, mid = 2 * pi * k / 5, [(p + q) / 2 for p, q in zip(lo, hi)]
    m.shift = tuple(p - q for p, q in zip((ORBIT_R * sin(a), 78 + 8 * sin(2 * pi * 0.4 * k), ORBIT_R * cos(a)), mid))
    ROCKS.append(m.bone(f"rock_{k + 1}", mid, "orbit", euler(mat((14 * sin(a), math.degrees(a) + FACING.get(n, 0), 10 * cos(a))) @ CHEST)))
    m.cube(ROCKS[-1], n, lo, hi, stone(n, green, course=0, base=2.8, inlay=(("north", "south", "east", "west"), frame(2, 2.6) if n in ("shell_1", "shell_2") else fret(-8))))
m.shift = (0, 0, 0)
m.armour += list(SHELL)


# ------------------------------------------------------------------ effects
def quarter(sign):
    """Quarter of a shock wave: broken slabs of light with a toothed front."""
    def paint(f, p, u, v, w, hh):
        x, zz = abs(p[0]), p[2] * sign
        d, a = math.hypot(x, zz) / 46, math.atan2(zz, x) * 2 / pi
        cell = (a * 11) % 1
        out = 0.84 + 0.14 * h("rim", int(a * 11))
        if d > out or d < 0.60 or cell < 0.08:
            return CLEAR
        if d < 0.72:
            return pick(SUN, 1.2) if 0.63 < d < 0.68 and (a * 44) % 1 < 0.6 else CLEAR
        return pick(SUN, 3.4 - 14 * abs(d - (out + 0.72) / 2) + (0.6 if cell < 0.5 else 0))
    return paint


m.bone("fx_ring", (0, 0.6, 0), "root")
for tag, sign in (("front", -1), ("back", 1)):
    zz = sorted((0, 46 * sign))
    m.pair("fx_ring", f"ring_{tag}", (0, 0.6, zz[0]), (46, 0.6, zz[1]), quarter(sign), glow=True)


def rift(f, p, u, v, w, hh):
    """Crack in the ground, running away along -Z."""
    zz = v
    mid = w / 2 + 3.2 * sin(zz * 0.35) + 2 * sin(zz * 0.93 + 1)
    wide = 1.2 + 4.2 * sin(pi * min(1, (zz + 4) / hh)) * (0.6 + 0.5 * h("rift", zz // 3))
    d = abs(u + 0.5 - mid)
    side = h("side", zz // 5) > 0.55 and abs(d - wide - 2.5 - (zz % 5)) < 1
    return pick(SUN, 4.2 - 2.6 * d / wide) if d < wide else SUN[0] if side else CLEAR


m.bone("fx_rift", (0, 0.5, 0), "root")
m.cube("fx_rift", "rift", (-12, 0.5, -48), (12, 0.5, 0), rift, glow=True)

PILLARS = [f"fx_pillar{k}" for k in range(1, 5)]
for b in PILLARS:
    m.bone(b, (0, 0, 0), "root")
    m.cube(b, b, (-9, -4, -9), (9, 40, 9), stone("pillar", 0.15, base=2.8, inlay=(("north", "south", "east", "west"), fret(5))))
    m.cube(b, b + "_tip", (-6, 34, -6), (6, 47, 6), stone("ptip", 0, base=3.3), rot=("z", 22.5))
    m.cube(b, b + "_fire", (-9.4, -4, -9.4), (9.4, 18, 9.4), fire_cracks("pf", faces=("north", "south", "east", "west")), glow=True)


def ray(axis):
    def paint(f, p, u, v, w, hh):
        d = abs(p[axis] - (0 if axis == 0 else 60))
        edge = 7.2 + 1.6 * sin(p[2] * 0.8) + (1 if int(p[2]) % 7 < 2 else 0)
        if d > edge or (d > 5.6 and int(p[2]) % 5 == 0):
            return CLEAR
        return pick(SUN, 4.6 - 3.8 * (d / edge) ** 1.5)
    return paint


m.bone("fx_beam", (0, 60, 0), "root")
m.cube("fx_beam", "beam_flat", (-10, 60, -48), (10, 60, 0), ray(0), glow=True)
m.cube("fx_beam", "beam_tall", (0, 50, -48), (0, 70, 0), ray(1), glow=True)
m.bone("fx_flare", (0, 60, 0), "root")
m.cube("fx_flare", "flare", (-24, 36, 0), (24, 84, 0), (lambda f, p, u, v, w, hh: (lambda d, a: CLEAR if d > 0.3 + 0.68 * abs(cos(a * 6)) ** 7 * (0.7 + 0.3 * (int(a * 6 / pi + 9.5) % 2)) else pick(SUN, 4.8 - 4.6 * d))(math.hypot(u + .5 - w / 2, v + .5 - hh / 2) / (w / 2), math.atan2(v + .5 - hh / 2, u + .5 - w / 2))), glow=True)
m.bone("fx_nova", (0, 75, 0), "root")


def corona(f, p, u, v, w, hh):
    """Three of these at right angles read as a burning sphere, whatever the scale."""
    x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
    d, a = math.hypot(x, y) / (w / 2), math.atan2(y, x)
    lick = 0.84 + 0.14 * abs(sin(a * 9)) * h("lick", int((a + pi) * 9 / pi))
    if d > lick or d < 0.62 - 0.08 * sin(a * 5):
        return CLEAR
    return pick(SUN, 3.5 - 10 * abs(d - 0.76))


for name, half in (("nova_xy", (20, 20, 0)), ("nova_yz", (0, 20, 20)), ("nova_xz", (20, 0, 20))):
    m.cube("fx_nova", name, tuple(c - q for c, q in zip((0, 75, 0), half)), tuple(c + q for c, q in zip((0, 75, 0), half)), corona, glow=True)

# ------------------------------------------------------------------ motion
m.chain(["tree"], gain=0.8, freq=1.7, damp=0.2, push=1.4)
m.chain(["halo"], gain=0.5, freq=1.3, damp=0.3, push=0.4)
m.chain(["h_head"], gain=0.25, freq=1.8, damp=0.5, push=0.2)
for k in range(3):
    m.chain([f"finger_l{k}"], gain=0.5, freq=2.2 + 0.2 * k, push=0.5)
SHELLS = list(SHELL)
HOME = {b: m.fk({})[b][1] for b in SHELLS + ["heart", "h_head", "forearm_r", "forearm_l"] + [f"rubble_{k}" for k in range(1, 5)]}
HEART = HOME["heart"]


def alive(length, cycles=1, power=1.0, phase=1):
    """Slow breath of a thing held together by force: every part hovers with its own delay."""
    P = length / cycles
    w = {"body@": lambda t: (0, -0.7 * power * (1 - cos(2 * pi * t / P)), 0), "chest@": sway((0, 1.5 * power, 0), P, 0.12), "chest": sway((1.4 * power, 0, 0), P, 0.1),
         "h_head": sway((-1.6 * power, 2.5 * power, 0), P, 0.25), "jaw": sway((2, 0, 0), P, 0.3), "spine": sway((0, 12, 0), P), "halo": sway((0, 0, 7), P, 0.2),
         "forearm_r@": sway((0.6, 2.6 * power, 0), P, 0.3), "forearm_l@": sway((-0.6, 2.4 * power, 0), P, 0.42), "forearm_r": sway((2, 0, 1), P, 0.35), "forearm_l": sway((2, 0, -1), P, 0.5),
         "pauldron_r@": sway((0, 1.1, 0), P, 0.2), "pauldron_l@": sway((0, 1.1, 0), P, 0.28), "runes_r": lambda t: (0, 360 * t / length, 0), "runes_l": lambda t: (0, -360 * t / length, 0),
         "tree": sway((1.5, 0, 2.5), P, 0.4), "heart%": lambda t: (lambda q: (q, q, 0))(0.05 * max(0, sin(2 * pi * 2 * t / P)) ** 3 + 0.03 * max(0, sin(2 * pi * 2 * t / P - 0.9)) ** 3)}
    for k in range(1, 5):
        w[f"rubble_{k}@"] = sway((0, 3, 1), P, 0.21 * k)
        w[f"rubble_{k}"] = sway((9, 14, 5), P, 0.17 * k)
    if phase == 1:
        for k, b in enumerate(SHELLS):
            out = HOME[b] - (0, HOME[b][1], 0)
            q = out / max(1, math.hypot(*out))
            w[b + "@"] = lambda t, q=q, k=k: tuple(0.7 * a * (1 + sin(2 * pi * (t / P - 0.1 * k))) * min(1, t / 0.3, (length - t) / 0.3 + (0 if cycles_open else 1)) for a in q)
    else:
        for j, b in enumerate(BLAZES):
            w[b + "%"] = lambda t, j=j: ((0.03 if "eye" not in BLAZES[j] else 0.14) * sin(2 * pi * (3 * t / length + 0.23 * j)),) * 3
    if cycles_open:
        env = lambda t: min(1, t / 0.3, max(0, length - t) / 0.3)  # noqa: E731
        w = {k: f if k in ("runes_r", "runes_l") else (lambda t, f=f: tuple(a * env(t) for a in f(t))) for k, f in w.items()}
    return w


cycles_open = False                           # True while clips that start and end at rest are made


def carousel(length, turns=1, radius=None, height=None, start=None):
    """The wheel turns, the plates on it bob. radius and height are keys over time: they move the plates in and out."""
    way = lambda t: track(start, t)[0] if start else t / length  # noqa: E731
    out = {"orbit": lambda t: (0, 360 * turns * way(t), 0)}
    for k, b in enumerate(ROCKS):
        def place(t, k=k):
            a, far, up = 2 * pi * k / 5, track(radius, t)[0] - ORBIT_R if radius else 0, track(height, t)[0] if height else 0
            return (far * sin(a), 8 * (sin(2 * pi * (0.4 * k + way(t))) - sin(2 * pi * 0.4 * k)) + up, far * cos(a))
        out[b + "@"] = place
    return out


def off_the_wheel(k, path):
    """A world path of plate k that starts on the chest -> the same path for its twin on the wheel."""
    (R0, o0), (R1, o1) = m.fk({})[SHELLS[k]], m.fk({})[ROCKS[k]]

    def moved(t):
        x = path(t)
        return (*(o0 + x[:3] - o1), *euler(mat(x[3:6]) @ R0 @ R1.T), x[6])
    return moved


def circling(k, length, t):
    """Where plate k is at the time t of an even round, as an offset from its place on the chest."""
    q = t / length
    a = 2 * pi * (k / 5 + q)
    goal = (ORBIT_R * sin(a), 78 + 8 * sin(2 * pi * (k * 0.4 + q)), ORBIT_R * cos(a))
    return (*[g - o for g, o in zip(goal, HOME[SHELLS[k]])], 14 * sin(a), math.degrees(a) + FACING.get(SHELLS[k], 0), 10 * cos(a), 1)


def ring(*waves, at=None):
    size, turn = [(0, (0, 0, 0))], [(0, (0, 0, 0))]
    for a, b, reach in waves:
        k = reach / 43
        size += [(a, (0.2, 1, 0.2), "hold"), (b, (k, 1, k), "out"), (b + 0.05, (0, 0, 0), "hold")]
        turn += [(a, (0, 0, 0), "hold"), (b, (0, 24, 0), "lin")]
    return {"fx_ring%": size, "fx_ring": turn, **({"fx_ring@": [(0, at)]} if at else {})}


def pillars(*ups):
    """ups = (time, end, x, z, yaw, size): columns that burst out of the ground, stand and sink."""
    out = {}
    for b, (a, e, x, zz, yaw, k) in zip(PILLARS, ups):
        out[b + "%"] = [(0, (0, 0, 0)), (a, (k, 0.1, k), "hold"), (a + 0.12, (k, 1.12 * k, k), "snap"), (a + 0.22, (k, k, k), "io"), (e, (k, k, k)), (e + 0.4, (k, 0.05, k), "in"), (e + 0.45, (0, 0, 0), "hold")]
        out[b + "@"] = [(0, (x, 0, zz))]
        out[b] = [(0, (0, yaw, 0))]
    return out


ZERO = (0, 0, 0)
CALM = {k: ZERO for k in ("body@", "body", "chest", "chest@", "h_head", "jaw", "halo", "halo@", "forearm_r@", "forearm_r", "hand_r", "forearm_l@", "forearm_l", "hand_l", "pauldron_r", "pauldron_l", "finger_l0", "finger_l1", "finger_l2", "thumb_l")}


def act(name, length, poses, extra=None, feet=None, phase=1, power=0.5, wheel=None):
    """One clip for both forms: the fire is switched on by the server, and the wheel turns on in the loop below. phase=2: only he on fire has it."""
    global cycles_open
    cycles_open = True
    keys = {**timeline((0, "io", CALM), *poses, (length, "io", CALM)), **(extra or {})}
    m.clip(name, length, "once", keys, {**alive(length, 1, power, phase), **(wheel or {})}, feet, phase=phase)
    cycles_open = False


m.clip("idle", 4.8, "loop", {}, alive(4.8))
# The wheel turns once in 4.4 seconds, here and in the walk, so nobody sees a change of speed when he sets off.
m.clip("idle_burning", 4.4, "loop", timeline((0, "io", {"chest": (7, 0, 0), "chest@": (0, 5, 0), "h_head": (4, 0, 0), "jaw": (-14, 0, 0), "forearm_r@": (6, 6, -4), "forearm_l@": (-6, 10, -4), "forearm_r": (16, 0, 12), "forearm_l": (18, 0, -12), "halo%": (1.15, 1.15, 1)})),
       {**alive(4.4, 2, 1.5, 2), **carousel(4.4)}, phase=2)

# ---- walk: the body leans over the standing foot and drops when the other one lands
WALK, REACH, STAND = 2.2, 17, 0.62


def walk_waves(phase, length):
    c = lambda t, d=0.0, n=1: cos(2 * pi * (n * t / WALK - d))  # noqa: E731
    w = {"body@": lambda t: (7 * c(t, 0.31), -2.6 - 2.4 * c(t, 0.08, 2), 0), "body": lambda t: (-3, 7 * c(t, 0.02), 3.5 * c(t, 0.31)), "chest": lambda t: (-2 + 1.6 * c(t, 0.2, 2), -13 * c(t, 0.06), -3 * c(t, 0.36)),
         "chest@": lambda t: (0, 1.4 * c(t, 0.25, 2), 0), "h_head": lambda t: (1.5 * c(t, 0.3, 2), 6 * c(t, 0.08), 0), "halo": lambda t: (0, 0, 6 * c(t, 0.4)),
         "forearm_r@": lambda t: (4 * c(t, 0.31), 2 + 5 * c(t, 0.1, 2) * 0.5, -2 + 20 * c(t, 0.07)), "forearm_l@": lambda t: (4 * c(t, 0.31), 2 + 5 * c(t, 0.1, 2) * 0.5, -2 - 20 * c(t, 0.07)),
         "forearm_r": lambda t: (-20 * c(t, 0.14), 0, 0), "forearm_l": lambda t: (20 * c(t, 0.14), 0, 0), "pauldron_r@": lambda t: (0, 1.8 * c(t, 0.24, 2), 0), "pauldron_l@": lambda t: (0, 1.8 * c(t, 0.27, 2), 0),
         "tree": lambda t: (3 * c(t, 0.3, 2), 0, 4 * c(t, 0.4)), "runes_r": lambda t: (0, 360 * t / length, 0), "runes_l": lambda t: (0, -360 * t / length, 0)}
    for k in range(1, 5):
        w[f"rubble_{k}@"] = lambda t, k=k: (0, 2.5 * c(t, 0.2 * k, 2), 0)
    if phase == 2:
        w.update({b + "%": (lambda t, j=j: (0.04 * sin(2 * pi * (4 * t / length + 0.23 * j)),) * 3) for j, b in enumerate(BLAZES)})
    return w


STEP = {"right": stride(WALK, REACH, 11, 0, STAND, curl=14), "left": stride(WALK, REACH, 11, 0.5, STAND, curl=14)}
m.clip("walk", WALK, "loop", {}, walk_waves(1, WALK), STEP, springs=0.6)
m.clip("walk_burning", WALK * 2, "loop", {}, {**walk_waves(2, WALK * 2), **carousel(WALK * 2)}, STEP, phase=2, springs=0.6)

# ---- temple slam: both fists over the head, a held breath, then everything comes down
OVER = {"forearm_r@": (-22, 66, 18), "forearm_r": (158, 0, -16), "forearm_l@": (22, 62, 18), "forearm_l": (154, 0, 16)}
DOWN = {"forearm_r@": (-22, -17, -34), "forearm_r": (34, 0, -8), "forearm_l@": (20, -20, -34), "forearm_l": (34, 0, 8)}
act("slam", 3.4, [
    (0.95, "io", {"body@": (0, 2, 7), "body": (6, 0, 0), "chest": (20, 0, 0), "chest@": (0, 6, 2), "h_head": (10, 0, 0), "jaw": (-22, 0, 0), **OVER}),
    (1.2, "io", {"body@": (0, 3, 9), "chest": (24, 0, 0), "forearm_r@": (-22, 71, 22), "forearm_l@": (22, 67, 22)}),
    (1.38, "hit", {"body@": (0, -13, -9), "body": (-8, 0, 0), "chest": (-26, 0, 0), "chest@": (0, -5, -4), "h_head": (-6, 0, 0), "jaw": (-6, 0, 0), **DOWN}),
    (1.52, "out", {"body@": (0, -10, -8), "chest": (-21, 0, 0), "forearm_r@": (-22, -12, -34), "forearm_l@": (20, -15, -34)}),
    (1.66, "in", {"body@": (0, -13, -9), "chest": (-25, 0, 0), "forearm_r@": (-22, -17, -34), "forearm_l@": (20, -20, -34)}),
    (2.2, "io", {**DOWN, "body@": (0, -12, -8), "chest": (-24, 0, 0), "h_head": (4, 0, 0)})],
    {**ring((1.38, 2.15, 165), at=(0, 0, -40)), "fx_rift%": [(0, ZERO), (1.38, (1, 1, 0.2), "hold"), (1.6, (2.2, 1, 2), "out"), (2.4, (2, 1, 2)), (2.7, (0.1, 1, 2), "in"), (2.75, ZERO, "hold")], "fx_rift@": [(0, (0, 0, -46))]})

# ---- marching pillars: one punch into the ground, columns run away from it
act("pillars", 3.4, [
    (0.85, "io", {"body@": (5, -5, 6), "body": (0, -14, 0), "chest": (6, -30, -4), "h_head": (0, 34, 0), "forearm_r@": (16, 34, 46), "forearm_r": (40, 0, 28), "forearm_l@": (8, 10, -26), "forearm_l": (50, 0, 0)}),
    (1.05, "io", {"forearm_r@": (18, 40, 52), "forearm_r": (34, 0, 30), "chest": (8, -34, -4)}),
    (1.2, "hit", {"body@": (-4, -14, -10), "body": (-8, 12, 0), "chest": (-20, 26, 6), "h_head": (4, -26, 0), "forearm_r@": (-34, -18, -52), "forearm_r": (28, 14, -10), "forearm_l@": (-12, 14, 22), "forearm_l": (-20, 0, -26), "jaw": (-20, 0, 0)}),
    (1.34, "out", {"forearm_r@": (-34, -13, -52), "chest": (-17, 26, 6)}), (1.46, "in", {"forearm_r@": (-34, -18, -52), "chest": (-20, 26, 6)}),
    (2.2, "io", {"body@": (-4, -13, -9), "chest": (-18, 24, 6), "forearm_r@": (-34, -18, -52), "forearm_r": (28, 14, -10), "forearm_l@": (-12, 14, 22), "forearm_l": (-20, 0, -26)})],
    {**pillars((1.32, 2.3, 6, -112, 20, 0.8), (1.48, 2.42, -8, -156, 65, 1.0), (1.64, 2.54, 9, -204, 10, 1.2), (1.8, 2.66, -4, -258, 40, 1.45)),
     "fx_rift%": [(0, ZERO), (1.2, (1, 1, 0.2), "hold"), (1.75, (1.8, 1, 4.6), "lin"), (2.6, (1.6, 1, 4.6)), (2.9, (0.1, 1, 4.6), "in"), (2.95, ZERO, "hold")], "fx_rift@": [(0, (0, 0, -66))]})

# ---- buried sun: arms open, the halo spins up, a ray from the heart
OPEN = {"forearm_r@": (26, 30, 10), "forearm_r": (20, 0, 62), "forearm_l@": (-26, 28, 10), "forearm_l": (20, 0, -62)}
AIM = {"body@": (0, -3, 5), "chest": (9, 0, 0), "chest@": (0, 2, 3)}
BEAM = m.fk({k: v for k, v in AIM.items()})["heart"][1]
act("beam", 3.8, [
    (0.9, "io", {"body@": (0, -7, 2), "chest": (-8, 0, 0), "h_head": (-6, 0, 0), "forearm_r@": (-30, 26, -30), "forearm_r": (70, 0, -44), "forearm_l@": (30, 24, -30), "forearm_l": (70, 0, 44)}),
    (1.3, "back", {**AIM, "h_head": (12, 0, 0), "jaw": (-26, 0, 0), **OPEN}),
    *[(1.45 + 0.15 * k, "lin", {"body@": (0.8 * (-1) ** k, -3, 7), "chest": (9 + 0.8 * (-1) ** k, 0, 0)}) for k in range(8)],
    (2.7, "io", {"h_head": (12, 0, 0), "jaw": (-24, 0, 0), **OPEN})],
    {"halo%": [(0, (1, 1, 1)), (0.9, (0.8, 0.8, 1)), (1.35, (1.45, 1.45, 1), "back"), (2.6, (1.4, 1.4, 1)), (3.3, (1, 1, 1))], "halo": [(0, ZERO), (0.9, (0, 0, 60)), (2.7, (0, 0, 660), "io"), (3.4, (0, 0, 720), "out")],
     "heart%": [(0, (1, 1, 1)), (0.9, (0.85, 0.85, 1)), (1.35, (1.3, 1.3, 1.2), "back"), (2.6, (1.25, 1.25, 1.2)), (3.1, (1, 1, 1))], "heart": [(0, ZERO), (0.9, (0, 0, -40)), (2.7, (0, 0, 315), "io"), (3.3, (0, 0, 360), "out")],
     "fx_flare%": [(0, ZERO), (0.7, (0.1, 0.1, 0.1), "hold"), (1.3, (0.9, 0.9, 0.9), "in"), (1.42, (2, 2, 2), "lin"), (1.6, (1.2, 1.2, 1.2)), (2.55, (1.2, 1.2, 1.2)), (2.75, ZERO, "in")], "fx_flare": [(0, ZERO), (2.8, (0, 0, 260), "lin")], "fx_flare@": [(0, tuple(BEAM - (0, 60, 6)))],
     "fx_beam%": [(0, ZERO), (1.4, (0.5, 0.5, 0.5), "hold"), (1.5, (1.7, 1.7, 7.4), "lin"), *[(1.6 + 0.12 * k, (1.25 + 0.3 * (k % 2),) * 2 + (7.4,), "lin") for k in range(8)], (2.66, (0, 0, 7.4), "in"), (2.7, ZERO, "hold")],
     "fx_beam": [(0, (-8, 0, 0)), (2.7, (-8, 0, 120), "lin")], "fx_beam@": [(0, tuple(BEAM - (0, 60, 6)))]})

# ---- rocket fist: the floating hand is thrown and comes back
act("fist_throw", 3.0, [
    (0.85, "io", {"body@": (6, -4, 7), "body": (0, -12, 0), "chest": (4, -34, 0), "h_head": (0, 38, 0), "forearm_r@": (4, 26, 48), "forearm_r": (84, 0, 6), "forearm_l@": (10, 16, -30), "forearm_l": (76, 0, 0), "jaw": (-8, 0, 0)}),
    (1.05, "io", {"forearm_r@": (4, 28, 58), "chest": (4, -38, 0)}),
    (1.18, "in", {"body@": (-5, -6, -10), "body": (-4, 12, 0), "chest": (-10, 30, 0), "h_head": (0, -30, 0), "forearm_r@": (-30, 6, -60), "forearm_r": (82, 0, -4), "forearm_l@": (-14, 16, 26), "forearm_l": (-14, 0, -30), "jaw": (-24, 0, 0)}),
    (1.42, "lin", {"forearm_r@": (-52, -16, -270), "forearm_r": (78, 90, -4)}),
    (1.56, "out", {"forearm_r@": (-52, -10, -274), "forearm_r": (70, 100, -4)}),
    (1.8, "io", {"forearm_r@": (-52, 6, -250), "forearm_r": (60, 100, 0), "chest": (-8, 28, 0), "body@": (-5, -5, -9)}),
    (2.35, "io", {"forearm_r@": (-4, 24, 8), "forearm_r": (20, 0, 10), "chest": (6, -12, 0), "body": (0, -4, 0), "body@": (2, -3, 5)})],
    {**ring((1.42, 1.95, 85), at=(0, 0, -325)), "runes_r%": [(0, (1, 1, 1)), (1.0, (1.3, 1, 1.3)), (1.2, (2, 1, 2), "out"), (1.8, (1.2, 1, 1.2)), (2.4, (1, 1, 1))]})

# ---- second phase: stone carousel
act("rock_spin", 3.8, [
    (0.8, "io", {"body@": (0, -8, 0), "chest": (-14, 0, 0), "h_head": (-6, 0, 0), "forearm_r@": (-26, 24, -34), "forearm_r": (80, 0, -40), "forearm_l@": (26, 22, -34), "forearm_l": (80, 0, 40)}),
    (1.15, "back", {"body@": (0, 2, 0), "chest": (12, 0, 0), "h_head": (10, 0, 0), "jaw": (-28, 0, 0), **OPEN}),
    (2.7, "io", {"body@": (0, 0, 0), "chest": (10, 0, 0), "h_head": (8, 0, 0), "jaw": (-22, 0, 0), **OPEN})],
    {**ring((1.15, 1.8, 150), (2.0, 2.6, 175)), "halo": [(0, ZERO), (0.8, (0, 0, -30)), (2.8, (0, 0, 690), "io"), (3.5, (0, 0, 720), "out")]}, phase=2,
    wheel=carousel(3.8, 4, [(0, (82, 0, 0)), (0.85, (44, 0, 0)), (1.3, (112, 0, 0), "back"), (2.4, (150, 0, 0)), (3.1, (70, 0, 0)), (3.8, (82, 0, 0))], [(0, ZERO), (0.85, (26, 0, 0)), (1.3, (-52, 0, 0), "in"), (2.4, (-46, 0, 0)), (3.2, (10, 0, 0)), (3.8, ZERO)],
                 [(0, ZERO), (0.85, (0.06, 0, 0)), (2.6, (0.9, 0, 0), "io"), (3.8, (1, 0, 0), "out")]))

# ---- second phase: sun nova
act("explode", 4.2, [
    (1.1, "io", {"body@": (0, -17, 2), "body": (-6, 0, 0), "chest": (-24, 0, 0), "h_head": (-14, 0, 0), "forearm_r@": (-34, 6, -30), "forearm_r": (64, 0, -50), "forearm_l@": (34, 4, -30), "forearm_l": (64, 0, 50)}),
    *[(1.2 + 0.1 * k, "lin", {"body@": (1.1 * (-1) ** k, -18, 2), "chest": (-25 + (-1) ** k, 0, 0)}) for k in range(6)],
    (1.95, "snap", {"body@": (0, 6, 0), "body": (4, 0, 0), "chest": (20, 0, 0), "chest@": (0, 12, 0), "h_head": (16, 0, 0), "jaw": (-34, 0, 0), "forearm_r@": (34, 46, 14), "forearm_r": (30, 0, 96), "forearm_l@": (-34, 44, 14), "forearm_l": (30, 0, -96)}),
    (2.8, "io", {"body@": (0, 3, 0), "chest": (16, 0, 0), "chest@": (0, 9, 0), "h_head": (12, 0, 0), "jaw": (-26, 0, 0), "forearm_r@": (32, 40, 12), "forearm_r": (26, 0, 88), "forearm_l@": (-32, 38, 12), "forearm_l": (26, 0, -88)})],
    {**ring((1.92, 2.8, 240)), **pillars((1.98, 2.9, 96, -96, 45, 1.2), (2.02, 2.95, -96, -96, 45, 1.2), (2.06, 3.0, 96, 96, 45, 1.2), (2.1, 3.05, -96, 96, 45, 1.2)),
     "fx_nova%": [(0, ZERO), (0.6, (0.2, 0.2, 0.2), "hold"), (1.8, (1.6, 1.6, 1.6), "in"), (1.92, (1.2, 1.2, 1.2)), (2.2, (5.4, 5.4, 5.4), "out"), (2.5, (6.4, 6.4, 6.4), "lin"), (2.55, ZERO, "hold")], "fx_nova": [(0, ZERO), (2.55, (60, 420, 30), "in")], "fx_nova@": [(0, (0, 14, -4))],
     "halo%": [(0, (1, 1, 1)), (1.8, (0.7, 0.7, 1)), (1.98, (1.7, 1.7, 1), "snap"), (3.0, (1.5, 1.5, 1)), (3.8, (1, 1, 1))]}, phase=2,
    wheel=carousel(4.2, 2, [(0, (82, 0, 0)), (1.3, (34, 0, 0)), (1.9, (30, 0, 0)), (2.3, (150, 0, 0), "snap"), (2.9, (140, 0, 0)), (3.8, (82, 0, 0))], None, [(0, ZERO), (1.9, (0.6, 0, 0), "in"), (4.2, (1, 0, 0), "out")]))

# ---- the shell breaks
bang = {}
for k, b in enumerate(SHELLS):
    def fly(t, b=b, k=k):
        """Bulges with the trembling, is thrown outward, then the runes catch it."""
        goal = circling(k, 4.4, t)
        out = HOME[b] - (0, 0, 0)
        d = math.hypot(out[0], out[2]) or 1
        far = track([(0, ZERO), (1.95, ZERO), (2.35, (1, 0, 0), "out"), (3.0, (0.75, 0, 0)), (4.1, ZERO)], t)[0]
        catch = track([(0, ZERO), (2.35, ZERO), (4.1, (1, 0, 0), "io")], t)[0]
        free = (out[0] / d * 75 * far, (18 + 10 * (k % 3)) * far - 6 * catch, out[2] / d * 75 * far, 160 * far * (1 if k % 2 else -1), 0, 90 * far, 1)
        return tuple(a * (1 - catch) + g * catch for a, g in zip(free[:6], goal[:6])) + (1.0 if t >= 1.95 else 0.0,)
    bang[ROCKS[k]] = off_the_wheel(k, fly)
shaking = [(1.0 + 0.1 * k, "lin", {"chest": (-14 - 0.6 * k, 0, 1.6 * (-1) ** k), "body@": (1.3 * (-1) ** k, -11 - 0.3 * k, 0), **{b + "@": tuple(((HOME[b] - (0, HOME[b][1], 0)) / 20 * (0.6 + 0.45 * k) * (1 if k % 2 else 0.6))) for b in SHELLS}}) for k in range(9)]
cycles_open = True
m.clip("shell_break", 4.4, "once", {**timeline(
    (0, "io", CALM), (0.9, "io", {"body@": (0, -11, 0), "body": (-4, 0, 0), "chest": (-14, 0, 0), "h_head": (-12, 0, 0), "forearm_r@": (-36, 20, -34), "forearm_r": (84, 0, -52), "forearm_l@": (36, 18, -34), "forearm_l": (84, 0, 52)}), *shaking,
    (2.05, "snap", {"body@": (0, 5, 0), "body": (4, 0, 0), "chest": (22, 0, 0), "chest@": (0, 12, 0), "h_head": (18, 0, 0), "jaw": (-36, 0, 0), "forearm_r@": (36, 52, 12), "forearm_r": (30, 0, 104), "forearm_l@": (-36, 50, 12), "forearm_l": (30, 0, -104)}),
    (3.1, "io", {"body@": (0, 2, 0), "chest": (18, 0, 0), "chest@": (0, 10, 0), "h_head": (14, 0, 0), "jaw": (-28, 0, 0), "forearm_r@": (34, 46, 12), "forearm_r": (26, 0, 96), "forearm_l@": (-34, 44, 12), "forearm_l": (26, 0, -96)}),
    (4.4, "io", CALM)),
    **ring((1.95, 2.8, 220)), "fx_flare%": [(0, ZERO), (1.9, (0.3, 0.3, 0.3), "hold"), (2.1, (3.6, 3.6, 3.6), "out"), (2.5, (3, 3, 3)), (2.7, ZERO, "in")], "fx_flare": [(0, ZERO), (2.7, (0, 0, 120), "lin")], "fx_flare@": [(0, tuple(HEART - (0, 60, 6)))],
    **{b + "%": [(0, ZERO), (2.0 + 0.05 * j, (0.9, 0.9, 0.9), "hold"), (2.3 + 0.05 * j, (1.1, 1.1, 1.1), "out"), (2.8, (1, 1, 1))] for j, b in enumerate(BLAZES)},
    **{b + "%": [(0, (1, 1, 1)), (1.95, ZERO, "hold")] for b in SHELLS}, **{b + "%": [(0, ZERO), (1.95, (1, 1, 1), "hold")] for b in ROCKS}},
    {k: v for k, v in alive(4.4, 1, 0.3, 1).items() if k[:-1] not in SHELLS}, world=bang)

# ---- arrival: a hill with a tree on it stands up
SINK = 104
climb = timeline(
    (0, "io", {"chest": (-34, 0, 0), "body": (-8, 0, 0), "h_head": (-20, 0, 0), "forearm_r@": (10, -SINK - 10, -20), "forearm_l@": (-10, -SINK - 10, -20)}),
    (0.5, "io", {"forearm_r@": (6, -SINK - 10, -20), "forearm_r": ZERO}),
    (0.95, "out", {"forearm_r@": (6, 8, -30), "forearm_r": (30, 0, 6)}), (1.2, "in", {"forearm_r@": (4, -16, -40), "forearm_r": (30, 0, 6)}),
    (0.9, "io", {"forearm_l@": (-6, -SINK - 10, -20), "forearm_l": ZERO}), (1.35, "out", {"forearm_l@": (-6, 8, -30), "forearm_l": (30, 0, -6)}), (1.6, "in", {"forearm_l@": (-4, -20, -40), "forearm_l": (30, 0, -6)}),
    (2.6, "io", {"chest": (-30, 0, 0), "body": (-8, 0, 0), "forearm_r@": (4, -16, -40), "forearm_l@": (-4, -20, -40), "forearm_r": (30, 0, 6), "forearm_l": (30, 0, -6)}),
    (3.1, "io", {"chest": (-22, 0, 0), "h_head": (-14, 0, 0), "body@": (0, -10, 0)}),
    (3.7, "back", {"body@": (0, 2, 0), "body": ZERO, "chest": (16, 0, 0), "h_head": (12, 0, 0), "jaw": (-30, 0, 0), **OPEN}), (4.4, "io", {"chest": (12, 0, 0), "h_head": (8, 0, 0), "jaw": (-20, 0, 0), **OPEN, "body@": ZERO}), (5.2, "io", CALM))
rise = [(0, (0, -SINK, 0)), (0.6, (0, -SINK, 0)), *[(0.7 + 0.1 * k, ((-1) ** k * 0.8, -SINK + 3 * k, 0), "lin") for k in range(8)], (1.7, (0, -SINK + 22, 0), "io"), (3.0, (0, 0, 0), "io"), (5.2, ZERO)]
arms = {b + "@": [(t, tuple(a - q for a, q in zip(v, track(rise, t)))) for t, v in [(k * 0.05, track(climb[b + "@"], k * 0.05)) for k in range(105)]] for b in ("forearm_r", "forearm_l")}
light = lambda t: [(0, ZERO), (t, (0.1, 0.1, 0.1), "hold"), (t + 0.15, (1.25, 1.25, 1.25), "out"), (t + 0.4, (1, 1, 1))]  # noqa: E731
m.clip("spawn", 5.2, "once", {**climb, "mover@": rise, **{k: [(t, tuple(v), "lin") for t, v in q] for k, q in arms.items()}, "heart%": light(3.4), "halo%": light(3.55), "runes_r%": light(3.3), "runes_l%": light(3.3), "spine%": light(2.9),
                              **ring((0.9, 1.4, 60), (3.6, 4.4, 200)), **{f"rubble_{k}%": light(3.2 + 0.1 * k) for k in range(1, 5)}},
       {k: v for k, v in alive(5.2, 1, 0.3).items() if k != "heart%"})

# ---- hurt
act("hurt", 0.9, [(0.12, "out", {"body@": (0, -4, 6), "chest": (12, 9, 4), "h_head": (8, -14, 6), "forearm_r@": (8, 8, 14), "forearm_l@": (-8, 4, 10), "jaw": (-16, 0, 0), "pauldron_l": (0, 0, 5), "pauldron_r": (0, 0, -5)}),
                  (0.4, "io", {"body@": (0, -5, 4), "chest": (4, 5, 2), "h_head": (4, -8, 3), "jaw": (-4, 0, 0)})], power=0)

# ---- death: the light goes out, then gravity remembers every stone


def drop(t0, x, y, zz, rx, ry, rz, fall=0.5, hop=5):
    return [(0, (0,) * 7), (t0, (0,) * 7), (t0 + 0.01, (0, 0, 0, 0, 0, 0, 1), "hold"), (t0 + fall, (x, y, zz, rx, ry, rz, 1), "in"), (t0 + fall + 0.13, (x * 1.04, y + hop, zz * 1.04, rx * 1.08, ry * 1.05, rz * 1.08, 1), "out"),
            (t0 + fall + 0.27, (x * 1.06, y, zz * 1.06, rx, ry, rz, 1), "in")]


ruin = {"forearm_r": drop(1.5, 14, -50, -44, -84, -24, 0), "forearm_l": drop(1.62, -20, -54, -40, -84, 30, 0), "h_head": drop(2.2, -4, -99, -86, 30, 34, 78, 0.6, 7),
        "rubble_1": drop(1.45, 14, -118, -20, 40, 10, 0), "rubble_2": drop(1.5, -8, -93, -30, 0, 70, 20), "rubble_3": drop(1.55, 16, -146, 40, 60, 0, 0, 0.6), "rubble_4": drop(1.6, -30, -128, 34, 0, 30, 90, 0.6)}
resting = {"shell_1": (74, -40, -62, 80, 0, 0), "shell_2": (-58, -40, -76, 84, 30, 0), "shell_3": (-20, -38, 52, -82, 12, 0), "shell_4": (70, -38, 34, 0, 20, 84), "shell_5": (-74, -40, 40, 0, -24, -84)}
for k, b in enumerate(SHELLS):
    a0 = circling(k, 4.4, 1.3 + 0.08 * k)
    x, y, zz, rx, ry, rz = resting[b]
    goal = (x, 5.5 - HOME[b][1], zz, rx, ry, rz, 1)
    fallen = [(t, circling(k, 4.4, t), "lin") for t in [0.1 * j for j in range(13)]] + [(1.3 + 0.08 * k, a0, "lin"), (1.85 + 0.08 * k, goal, "in"), (1.98 + 0.08 * k, (*goal[:1], goal[1] + 5, *goal[2:]), "out"), (2.12 + 0.08 * k, goal, "in")]
    ruin[ROCKS[k]] = off_the_wheel(k, lambda t, keys=fallen: track(keys, t))
out_at = lambda t: [(0, (1, 1, 1)), (t - 0.5, (1, 1, 1)), (t - 0.42, (0.5, 0.5, 0.5), "lin"), (t - 0.34, (1, 1, 1), "lin"), (t - 0.2, (0.4, 0.4, 0.4), "lin"), (t - 0.12, (0.9, 0.9, 0.9), "lin"), (t, ZERO, "lin")]  # noqa: E731
m.clip("death", 4.4, "once", {**timeline((0, "io", CALM), (0.35, "out", {"body@": (0, -4, 6), "chest": (14, 8, 4), "h_head": (14, -10, 6), "jaw": (-30, 0, 0), "forearm_r@": (12, 14, 10), "forearm_l@": (-12, 10, 10)}),
                                        (1.1, "io", {"body@": (0, -8, -4), "chest": (-16, -6, -4), "h_head": (-16, 6, 0), "jaw": (0, 0, 0), "forearm_r@": (-10, -2, -20), "forearm_l@": (10, -2, -20)}),
                                        (1.7, "io", {"chest@": (0, 0, 0), "chest": (-10, 0, 3), "body@": (0, -8, 0), "body": ZERO}),
                                        (2.15, "in", {"chest@": (0, -14, -2), "chest": (-6, 0, 6), "body@": (0, -10, 0)}),
                                        (2.75, "in", {"body@": (0, -33, 4), "body": (4, 0, 0), "chest": (-14, 0, 9), "chest@": (0, -17, -3)}), (2.9, "out", {"body@": (0, -31, 4), "chest": (-10, 0, 7), "pauldron_l": (0, 0, 0)}), (3.05, "in", {"body@": (0, -33, 4), "chest": (-14, 0, 9), "pauldron_l": (0, 0, 12), "pauldron_l@": (0, -5, 0)}),
                                        (4.4, "io", {"body@": (0, -33, 4), "chest": (-14, 0, 9)})),
                              **{b + "%": out_at(1.45) for b in BLAZES + ["runes_r", "runes_l", "spine"]}, "core_light%": out_at(2.2), "heart_light%": out_at(2.9), **ring((2.72, 3.2, 90))},
       {k: v for k, v in alive(4.8, 1, 0.3, 2).items() if k in ("runes_r", "runes_l")},
       {"right": [(0, (0,) * 5), (2.15, (0,) * 5), (2.75, (8, 0, -8, 0, -14), "in")], "left": [(0, (0,) * 5), (2.15, (0,) * 5), (2.75, (-8, 0, 2, 0, 16), "in")]}, phase=2, world=ruin)

SIZE = 0.6
STONE_HIT, BOOM = "minecraft:block.anvil.land", "minecraft:entity.generic.explode"
DATA = {
    "id": "boss_ancient", "name": {"en": "Khorundal", "vi": "Khorundal"}, "title": {"en": "Warden of the Buried Sun", "vi": "Kẻ Canh Giữ Mặt Trời Ngủ Quên"},
    "scale": SIZE, "hitbox": [3.4, 5.0], "health": 1200, "speed": mc_speed(REACH, WALK * STAND, SIZE), "bar": "#FFB12E", "phase2_at": 0.5,
    "skills": [
        skill("slam", "Temple Slam", "Đền Sập", "slam", 8, (0, 6), 1, [hit(1.38, "circle", 12, "slow", "minecraft:explosion", BOOM, radius=4, push=0.8, lift=0.7), hit(1.75, "ring", 5, "slow", "minecraft:campfire_cosy_smoke", STONE_HIT, radius=5.6, width=2, push=0.6, lift=0.3)]),
        skill("pillars", "Marching Pillars", "Hàng Cột Trỗi Dậy", "pillars", 9, (3, 11), 1, [hit(1.34, "lane", 6, "none", "minecraft:crit", STONE_HIT, length=6, width=2.4, push=0.4, lift=0.9), hit(1.8, "lane", 8, "none", "minecraft:crit", BOOM, length=11, width=2.6, push=0.4, lift=1.0)]),
        skill("beam", "Buried Sun", "Tia Dương Cổ", "sunray", 12, (4, 14), 1, [hit(t, "lane", 5, "burn", "minecraft:flame", "minecraft:entity.blaze.shoot", length=14, width=2, push=0.2) for t in (1.5, 1.85, 2.2, 2.55)], charge=("heart", "minecraft:flame")),
        skill("fist_throw", "Rocket Fist", "Quyền Đá Phi Thiên", "hurl", 9, (5, 13), 1, [hit(1.32, "lane", 9, "none", "minecraft:cloud", "minecraft:entity.breeze.shoot", length=11, width=2.2, push=1.6, lift=0.4)]),
        skill("rock_spin", "Stone Carousel", "Vòng Xoay Cự Thạch", "orbit", 11, (0, 7), 2, [hit(t, "ring", 6, "none", "minecraft:crit", STONE_HIT, radius=5, width=3, push=1.0, lift=0.3) for t in (1.35, 1.8, 2.25)]),
        skill("explode", "Sun Nova", "Nhật Bạo", "nova", 18, (0, 9), 2, [hit(1.98, "circle", 14, "burn", "minecraft:flame", BOOM, radius=5, push=1.4, lift=0.7), hit(2.4, "ring", 8, "burn", "minecraft:lava", BOOM, radius=7.5, width=3, push=0.8, lift=0.4)], charge=("heart", "minecraft:flame")),
    ]}

# The tree as it stands in Blockbench. The parts of a temple float around a fire, so fists and legs do not hang on the arms:
# what holds them is not stone. Everything marked with ? is the fire that shows when half of his health is gone.
TREE = """
hitbox [90 133 117]
golem = mover
  body
    spine
    chest
      core = core_light
      heart
        sun = heart_light
      plate = shell_1
      plate2 = shell_2
      plate3 = shell_3
      plate4 = shell_4
      plate5 = shell_5
      hi_head = h_head
        jaw
        burning_eyes = blaze_eye_r + ~blaze_eye_l ?
      halo
        halo_fire = blaze_halo ?
      boulder = pauldron_r
        boulder_fire = blaze_rock ?
      right_arm = arm_r
      shrine = pauldron_l
        tree
      left_arm = arm_l
      rubble = rubble_1
      rubble2 = rubble_2
      rubble3 = rubble_3
      rubble4 = rubble_4
    left_leg = leg_l
      left_shin = shin_l
        left_foot = foot_l
        left_shin_fire = blaze_shin_l ?
    right_leg = leg_r
      right_shin = shin_r
        right_foot = foot_r
        right_shin_fire = blaze_shin_r ?
  right_fist = forearm_r + hand_r
    right_runes = runes_r
    right_fist_fire = blaze_forearm + ~blaze_fist ?
  left_hand = forearm_l + hand_l
    left_runes = runes_l
    finger = finger_l0
    finger2 = finger_l1
    finger3 = finger_l2
    thumb = thumb_l
    palm_fire = blaze_palm ?
  orbit = orbit ?
    rock = rock_1
    rock2 = rock_2
    rock3 = rock_3
    rock4 = rock_4
    rock5 = rock_5
vfx
  ring = fx_ring
  crack = fx_rift
  explosion = fx_nova
  beam = fx_beam
  flash = fx_flare
pillars
  pillar = fx_pillar1
  pillar2 = fx_pillar2
  pillar3 = fx_pillar3
  pillar4 = fx_pillar4
"""

if __name__ == "__main__":
    lengths = arrange(m, TREE, second=("idle_burning", "walk_burning", "rock_spin", "explode", "shell_break", "death"), restless=("right_runes", "left_runes", "rubble", "rubble2", "rubble3", "rubble4", "orbit", "rock", "rock2", "rock3", "rock4", "rock5"))
    m.save(HERE.parent / "models" / "boss_ancient.bbmodel")
    write_json(HERE.parents[1] / "showcase" / "bosses" / "data" / "boss_ancient.json", finish(
        DATA, lengths, "shell_break", "burning", ("burning_eyes", "halo_fire", "boulder_fire", "left_shin_fire", "right_shin_fire", "right_fist_fire", "palm_fire", "orbit"), ("plate", "plate2", "plate3", "plate4", "plate5")))

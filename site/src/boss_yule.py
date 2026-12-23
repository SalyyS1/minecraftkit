"""Krakemund, the Nutcracker King: a toy the size of a house whose key never runs down.

Funny first, frightening second: goose step, clacking jaw, a sack that grins. Then the hat pops off and the winter
spirit that lives in the wood looks out: antlers of ice, icicles for a beard, blue fire in every crack.
"""
from bossa_craft import CLEAR, HERE, Boss, arrange, blob, both, cos, finish, h, hit, math, mc_speed, pi, pick, ramp, show, sin, skill, sway, timeline, write_json

RED = ramp("4a0c18", "7c1424", "b0202c", "d63a36", "ee6e50")
BLUE = ramp("12183a", "1c2a5c", "2c4488", "4a6cb4", "7f9fd8")
GOLD = ramp("6a3a10", "a56a1c", "d99a2e", "f6cc55", "fff2b0")
WOOD = ramp("6e3a24", "a0603a", "cc8c58", "e6b47e", "f6d6a8")
BLACK = ramp("0b0b13", "181925", "292c3d", "474d66", "7a829e")
FUR = ramp("7f8cb0", "adb9d6", "d6e0f0", "f4f8ff", "ffffff")
GREEN = ramp("10341f", "1a5631", "2a8044", "56ac5e", "9ad184")
BURLAP = ramp("38261a", "5a3f28", "80603a", "a48452", "c4a873")
ICE = ramp("1b4fb4", "2f8fe8", "70ceff", "bff2ff", "ffffff")
MOUTH = ramp("22060e", "430c18", "701524")

m = Boss("boss_yule")


# ------------------------------------------------------------------ materials
def cloth(r=RED, base=2.2, seed="c", trim=None):
    """Heavy wool: broad soft folds that run downwards, a dark hem or a metal trim at the lower edge."""
    def paint(f, p, u, v, w, hh):
        if f == "down":
            return r[0]
        fold = sin(u * 0.75 + 3 * h(seed)) * 0.55 * min(1, v / 5)
        k = base + fold + 0.6 * (blob(seed, u, v, 6) - 0.5) + (0.9 if v == 0 and f != "up" else 0)
        if trim and f != "up" and v >= hh - 2:
            return pick(trim, 3 if v == hh - 2 else 1.6)
        return pick(r, k - (0.9 if v == hh - 1 else 0))
    return paint


def lacquer(r, base=2.4, seed="l"):
    """Painted wood: smooth, one highlight column, thin grain, chips that show the wood."""
    def paint(f, p, u, v, w, hh):
        if f == "down":
            return r[0]
        k = base + (1 if u == max(1, w // 5) and 1 < v < hh - 2 else 0) - (1 if u == w - 1 or v == hh - 1 else 0) + (0.6 if v == 0 else 0)
        if blob(seed + f, u, v, 4) > 0.93:
            return pick(WOOD, 1.6)
        return pick(r, k)
    return paint


def wood(base=2.6, seed="w", rows=5):
    def paint(f, p, u, v, w, hh):
        grain = sin(v * 0.9 + 2 * sin(u * 0.35 + h(seed) * 6)) * 0.5
        return pick(WOOD, base + grain + (0.7 if v == 0 else 0) - (0.9 if v == hh - 1 or u in (0, w - 1) else 0))
    return paint


def gold(base=2.4):
    return lambda f, p, u, v, w, hh: pick(GOLD, base + (1.2 if v == 0 or u == 0 else -1.2 if v == hh - 1 or u == w - 1 else 0.6 * ((u + v) % 5 == 0)))


def fringe(long=0.6, r=GOLD):
    """Hanging threads of different length; the box has no top or bottom."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"):
            return CLEAR
        if v < 2:
            return pick(r, 3)
        return CLEAR if v > hh * (long + (1 - long) * h("fr", u, f in ("north", "south"))) or u % 3 == 2 else pick(r, 2.6 - 1.6 * v / hh)
    return paint


def fur(seed, tall=0.55, base=2.2):
    """Tufts that end in points."""
    def paint(f, p, u, v, w, hh):
        if f == "up":
            return pick(FUR, 2.6)
        x = u % 5
        tip = hh * (tall + (1 - tall) * h(seed, u // 5, f in ("north", "south"))) * (1 - 0.28 * abs(x - 2) / 2)
        if v > tip or f == "down":
            return CLEAR
        return pick(FUR, base + (0.9 if x == 2 else -1.1 if x == 0 else 0) - 1.2 * v / hh)
    return paint


def candy(f, p, u, v, w, hh):
    """Stripes that wind around the stick."""
    turn = {"north": 0, "west": 1, "south": 2, "east": 3}.get(f, 0) * w
    q = (v + (turn + u) * 1.0) % 12 if f not in ("up", "down") else (u + v) % 8
    if q < 6:
        return pick(RED, 3 - (q > 4) + (u == 1))
    return pick(FUR, 2.8 if u < w - 1 else 1.4) if q < 11 else pick(GREEN, 2)


def candy_flat(f, p, u, v, w, hh):
    q = (u + v) % 12
    return pick(RED, 3 - (v == hh - 1)) if q < 6 else pick(FUR, 2.8 - (v == hh - 1)) if q < 11 else pick(GREEN, 2)


def frost(seed, amount=1.0, r=ICE, faces=("north", "south", "east", "west", "up")):
    """Ice breaking through: few long branching cracks."""
    def paint(f, p, u, v, w, hh):
        if f not in faces:
            return CLEAR
        best = sorted(math.hypot((u // 11 + i + h(seed, f, u // 11 + i, v // 11 + j)) * 11 - u, (v // 11 + j + h(seed, f, v // 11 + j, u // 11 + i, 1)) * 11 - v) for i in (-1, 0, 1) for j in (-1, 0, 1))
        d = best[1] - best[0]
        return CLEAR if d > 1.5 * amount or blob(seed, u, v, 7) < 0.3 else pick(r, 3.8 - 2.2 * d / amount)
    return paint


# ------------------------------------------------------------------ hips and legs
m.bone("root", (0, 0, 0))
m.bone("mover", (0, 0, 0), "root")             # leaps, spins and falls; effects stay on the root
m.bone("body", (0, 46, 0), "mover")
m.cube("body", "hips", (-13, 40, -9), (13, 52, 9), cloth(BLUE, 1.8, "hip"))
m.cube("body", "belt", (-15, 50, -11), (15, 55, 11), lambda f, p, u, v, w, hh: pick(GOLD, 3.4 - (v == hh - 1) - (u in (w // 2 - 1, w // 2) and 0 < v < 4) * 3) if f == "north" and abs(u + .5 - w / 2) < 5 else pick(BLACK, 1.6 + (v == 0) * 1.4))
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"skirt_{s}", (g * 8, 51, -9), "body", (14, 0, g * 9))
    m.bone(f"tail_{s}", (g * 8, 51, 9), "body", (-18, 0, g * 7))
    m.bone(f"leg_{s}", (g * 9, 43, 0), "body")
    m.bone(f"shin_{s}", (g * 9, 25, 0), f"leg_{s}")
    m.bone(f"foot_{s}", (g * 9, 7, 0), f"shin_{s}")
m.pair("skirt_{}", "skirt", (0.5, 32, -11), (16, 52, -7.5), cloth(RED, 2.4, "sk", GOLD))
m.pair("tail_{}", "tail", (0.5, 24, 7.5), (16, 52, 11), cloth(RED, 2.0, "tl", GOLD))
m.pair("leg_{}", "thigh", (4, 24, -5.5), (14, 45, 5.5), lambda f, p, u, v, w, hh: pick(GOLD, 2.6) if f in ("east", "west") and abs(u + .5 - w / 2) < 1.2 else lacquer(BLUE, 2.2, "th")(f, p, u, v, w, hh))
m.pair("shin_{}", "peg", (6, 21, -3.5), (12, 28, 3.5), wood(2.2, "peg"))
m.pair("shin_{}", "boot", (3, 5, -6.5), (15, 23, 6.5), lambda f, p, u, v, w, hh: pick(GOLD, 3 - v) if v < 2 and f != "up" else lacquer(BLACK, 1.8, "bt")(f, p, u, v, w, hh))
m.pair("foot_{}", "foot", (2.5, 0, -14), (15.5, 8, 7), lacquer(BLACK, 2.0, "ft"))
m.pair("foot_{}", "toe", (4, 3, -19), (14, 10, -13), lacquer(BLACK, 2.3, "to"), rot=("x", -22.5))
m.pair("foot_{}", "toe_bell", (6.5, 9, -20.5), (11.5, 14, -15.5), gold(2.8))
m.leg("right", "leg_r", "shin_r", "foot_r", target=(11, 7, -3), yaw=-14)
m.leg("left", "leg_l", "shin_l", "foot_l", target=(-11, 7, 3), yaw=18)


# ------------------------------------------------------------------ coat
def coat(f, p, u, v, w, hh):
    x = u + 0.5 - w / 2
    if f == "north":
        if abs(x) < 1:
            return pick(GOLD, 1.4)
        if v % 7 in (2, 3) and abs(x) < 11 - 0.2 * v:
            return pick(GOLD, 3.4 if v % 7 == 2 else 1.8)             # braid across the chest
        if v % 7 in (1, 4) and 10 - 0.2 * v <= abs(x) < 12 - 0.2 * v or (v % 7 in (2, 3) and abs(x) < 3):
            return pick(GOLD, 3.8)
    return cloth(RED, 2.4, "coat")(f, p, u, v, w, hh)


m.bone("chest", (0, 53, 0), "body")
m.cube("chest", "waist", (-14, 53, -10), (14, 68, 10), coat)
m.cube("chest", "breast", (-19, 64, -12), (19, 84, 12), coat)
m.cube("chest", "collar", (-12, 82, -10), (12, 88, 10), lambda f, p, u, v, w, hh: pick(GOLD, 3) if v in (0, hh - 1) else pick(BLUE, 1.8))
m.pair("chest", "epaulette", (15, 82, -9), (32, 86, 9), gold(2.8), rot=("z", -22.5), origin=(16, 84, 0))
m.pair("chest", "epaulette_fringe", (18, 73, -9.6), (32.6, 84, 9.6), fringe(), rot=("z", -22.5), origin=(16, 84, 0))
m.bone("key", (0, 70, 12), "chest")
m.cube("key", "key_shaft", (-2, 68, 11), (2, 72, 22), gold(2))


def key_bow(f, p, u, v, w, hh):
    x, y = abs(p[0]), p[1] - 70
    if f in ("up", "down", "east", "west"):
        return pick(GOLD, 1.6)
    d = math.hypot(x - 8.5, y)
    if x > 3 and d > 7.6 or d < 3.6:
        return CLEAR
    return pick(GOLD, 3.6 - 0.35 * d + (0.8 if y > 3 else 0))


m.cube("key", "key_bow", (-16, 62.5, 20), (16, 77.5, 23), key_bow)

# ------------------------------------------------------------------ head: the jaw is a lever
m.bone("h_head", (0, 87, 0), "chest")


def face(f, p, u, v, w, hh):
    x, y = abs(u + 0.5 - w / 2), v
    if f == "down":
        return MOUTH[1]
    if f == "north":
        if 4 <= y <= 11 and 3 < x < 12:
            d = math.hypot((x - 7.5) / 1.0, (y - 7.5) * 1.1)
            if d < 4.6:
                if d > 3.7:
                    return BLACK[0]
                if math.hypot(x - 6.4, y - 8) < 1.5:
                    return BLACK[0]
                return RED[3] if math.hypot(x - 6.4, y - 8) < 2.5 else pick(FUR, 3 if y < 9 else 2)
        if 13 <= y <= 17 and math.hypot(x - 10, y - 15) < 2.8:
            return pick(RED, 3.6)                                   # rosy cheeks
        if y > 19:
            return pick(WOOD, 1)
    elif f in ("east", "west", "south"):
        lock_ = (u + (v // 4)) % 4
        if f == "south" or v < 15 + 3 * h("hair", u // 3):
            return pick(FUR, 2.4 if lock_ else 0.8)
    return wood(3.0, "face")(f, p, u, v, w, hh)


m.cube("h_head", "skull", (-14, 98, -13), (14, 121, 13), face)
m.pair("h_head", "cheek_post", (9.5, 87, -12), (14, 99, 12), wood(2.6, "post"))
m.cube("h_head", "throat", (-9.6, 87, -5), (9.6, 98.5, 12), lambda f, p, u, v, w, hh: pick(FUR, 1.4 if u % 4 else 0.4) if f == "south" else pick(MOUTH, 0.6 + (v < 4)))
m.cube("h_head", "nose", (-2.5, 103, -20), (2.5, 109.5, -12), lambda f, p, u, v, w, hh: pick(RED, 3.4 - 0.4 * v) if f == "north" else wood(3, "nose")(f, p, u, v, w, hh))
m.pair("h_head", "brow", (2, 113, -16), (13.5, 117, -12), lambda f, p, u, v, w, hh: pick(BLACK, 1.4 + (v == 0)), rot=("z", 22.5))
m.pair("h_head", "moustache", (0.5, 99, -17.5), (10, 104, -12.5), lambda f, p, u, v, w, hh: pick(BLACK, 1.6 + (v == 0) * 1.4 - (u % 4 == 3)), rot=("z", -22.5), origin=(0, 103, -15))
m.pair("h_head", "moustache_tip", (9, 98, -17), (13, 109, -13), lambda f, p, u, v, w, hh: pick(BLACK, 2 + (v == 0) - (v == hh - 1)), rot=("z", -22.5))


def teeth(up):
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"):
            return pick(FUR, 1.5)
        gap = u % 4 == 3
        return BLACK[0] if gap else pick(FUR, (3 if (v < 2) == (not up) else 1.8) - (h("tooth", u // 4, up) > 0.8) * 1.5)
    return paint


m.cube("h_head", "teeth_up", (-9, 95.5, -14.5), (9, 99.5, -10), teeth(False))
m.bone("jaw", (0, 91, 6), "h_head")
m.cube("jaw", "jaw", (-9, 82, -14.5), (9, 92, 0), wood(2.7, "jaw"))
m.cube("jaw", "teeth_low", (-8.5, 91.6, -14), (8.5, 95.4, -10), teeth(True))
m.cube("jaw", "tongue", (-5, 91.4, -10), (5, 93, 0), lambda f, p, u, v, w, hh: pick(RED, 2.8 - (abs(p[0]) < 1)))
m.cube("jaw", "lever", (-5, 84, 6), (5, 90, 22), wood(2.2, "lever"))
m.bone("beard", (0, 85, -13), "jaw", (6, 0, 0))
m.cube("beard", "beard", (-10, 62, -16.5), (10, 88, -11.5), fur("beard", 0.6))
m.cube("beard", "beard_low", (-6, 54, -17.2), (6, 72, -12.4), fur("beard2", 0.55, 2.6))
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"hair_{s}", (g * 14, 101, 0), "h_head", (0, 0, g * 8))
m.pair("hair_{}", "hair", (13.4, 82, -9), (16.4, 106, 13), fur("hair", 0.6, 2))

# ------------------------------------------------------------------ hat, worn at a slant
m.bone("hat", (0, 120, 0), "h_head", (-4, 0, -9))


def drum(f, p, u, v, w, hh):
    if f == "up":
        return pick(BLUE, 1.6 if min(u, v, w - 1 - u, hh - 1 - v) else 3)
    if v < 3 or v > hh - 4:
        return pick(GOLD, 3.2 - (v % 3))
    x = u + 0.5 - w / 2
    if f == "north" and math.hypot(x, v - 12) < 5:                    # cockade
        d = math.hypot(x, v - 12)
        return pick(GOLD, 3.6) if d > 3.8 or d < 1.5 else pick(FUR, 2.6) if d > 2.8 else pick(RED, 3)
    zig = abs((u + 3) % 12 - 6)
    return pick(GOLD, 2.4) if abs(v - 8 - zig) < 1 and f != "north" else pick(BLUE, 1.8 + (u == 2) - (u == w - 1))


def spikes(f, p, u, v, w, hh):
    if f in ("up", "down"):
        return CLEAR
    x = abs((u + (w % 8) / 2) % 8 - 4)
    top = 1.8 * (4 - x)
    if v < hh - 5 - top:
        return CLEAR
    if v == hh - 3 and u % 8 == 4:
        return pick(RED, 3.6)
    return pick(GOLD, 3.4 - 0.25 * (v - (hh - 5 - top)) + (x < 1))


m.cube("hat", "drum", (-12, 119, -11), (12, 145, 11), drum)
m.cube("hat", "crown", (-15.5, 118, -14.5), (15.5, 132, 14.5), spikes)
m.cube("hat", "crown_in", (15.4, 118, 14.4), (-15.4, 132, -14.4), spikes)
m.cube("hat", "plume", (0, 143, -10), (0, 166, 12), lambda f, p, u, v, w, hh: CLEAR if abs((p[2] - 1 - (166 - p[1] - 23) * -0.25) / 9) > (0.35 + 0.65 * sin(pi * min(1, (v + 3) / hh))) * (0.75 + 0.25 * ((v // 2) % 2)) else pick(RED, 1.4 + 2.6 * (1 - v / hh) + (0.8 if abs(p[2] - 1) < 1 else 0)))
m.armour += ["hat", "beard"]

# ------------------------------------------------------------------ arms
for s, g in (("r", 1), ("l", -1)):
    m.bone(f"arm_{s}", (g * 25, 79, 0), "chest", (18, 0, g * 14) if s == "r" else (4, 0, g * 24))
    m.bone(f"forearm_{s}", (g * 25, 61, 0), f"arm_{s}", (68, 0, 0) if s == "r" else (14, 0, g * -14))
    m.bone(f"hand_{s}", (g * 25, 44, 0), f"forearm_{s}")
m.pair("arm_{}", "sleeve", (19.5, 60, -5.5), (30.5, 83, 5.5), cloth(RED, 2.3, "sl"))
m.pair("forearm_{}", "forearm", (20.5, 47, -4.5), (29.5, 63, 4.5), cloth(RED, 2.6, "fa"))
m.pair("forearm_{}", "cuff", (18.8, 46, -6.2), (31.2, 53, 6.2), fur("cuff", 0.8, 2.8))
m.pair("hand_{}", "glove", (20, 36, -5.5), (30, 47, 5.5), lambda f, p, u, v, w, hh: pick(FUR, 2.2 + (v == 0) - (u % 3 == 2 and v > 4)))

# ------------------------------------------------------------------ candy cane, taller than its owner
m.bone("cane", (25, 41, 0), "hand_r", world=(-4, 0, -5))
CX = 25
m.bone("cane_rod", (25, 41, 0), "cane")
m.cube("cane_rod", "cane_low", (CX - 3, -16, -3), (CX + 3, 32, 3), candy)
m.cube("cane_rod", "cane_high", (CX - 3, 32, -3), (CX + 3, 80, 3), candy)
m.cube("cane_rod", "cane_neck", (CX - 3, 78, -3), (CX + 3, 96, 3), candy)
m.cube("cane_rod", "cane_bend", (CX - 3, 92, -4), (CX + 25, 98, 3.4), candy_flat)
m.cube("cane_rod", "cane_drop", (CX + 19, 78, -3.4), (CX + 25.6, 96, 2.8), candy)
m.cube("cane_rod", "cane_edge", (CX + 14, 66, -0.2), (CX + 44, 100, -0.2), lambda f, p, u, v, w, hh: (lambda x, y: CLEAR if math.hypot(x + 6, y) > 17.5 or math.hypot(x + 14, y) < 16.5 else pick(FUR, 3.4 if math.hypot(x + 6, y) > 15.6 else 1.4 + (u + v) % 6 / 4))(p[0] - CX - 26, p[1] - 84))
m.cube("cane_rod", "bow_a", (CX - 9, 66, -4.6), (CX + 9, 76, -4.6), lambda f, p, u, v, w, hh: (lambda x, y: CLEAR if abs(y) > 1.2 + abs(x) * 0.55 else pick(GREEN, 3.4 - 0.25 * abs(x) + (abs(y) < 1)) if abs(x) > 2 else pick(GOLD, 3.4))(u + .5 - w / 2, v + .5 - hh / 2))
m.bone("cane_bell", (CX + 22, 78, 0), "cane_rod")
m.cube("cane_bell", "cane_bell", (CX + 18, 68, -4), (CX + 26, 77, 4), lambda f, p, u, v, w, hh: BLACK[1] if f != "up" and v == hh - 2 else gold(3)(f, p, u, v, w, hh))

# ------------------------------------------------------------------ sack that grins
m.bone("sack", (-25, 40, 0), "hand_l", world=(0, 0, 0))


def burlap(face_=False):
    def paint(f, p, u, v, w, hh):
        if f == "down":
            return BURLAP[0]
        k = 2.2 + 1.2 * (blob("burlap", u, v, 6) - 0.5) + 0.5 * sin(u * 0.6 + v * 0.15) + (0.4 if (u + v) % 2 else 0) - 0.9 * (v / hh)
        if face_ and f == "north":
            x, y = u + 0.5 - w / 2, v
            for g in (-1, 1):
                d = math.hypot(x - 7 * g, y - 7)
                if d < 3.2:
                    return pick(BLACK, 0) if d < 2.4 else pick(RED, 2)
            smile = 18 - 0.05 * x * x
            if abs(x) < 13 and abs(y - smile) < 2.6:
                saw = abs((u % 4) - 2)
                return MOUTH[0] if abs(y - smile) > 0.6 + saw * 0.7 else pick(FUR, 2.2)
            if 7 < x < 16 and 19 < y < 25:
                return pick(GREEN, 2 + ((u + v) % 3 == 0)) if 8 < x < 15 and 20 < y < 24 else pick(GOLD, 2)
        return pick(BURLAP, k)
    return paint


m.cube("sack", "sack", (-43, 2, -15), (-9, 27, 14), burlap(True))
m.cube("sack", "sack_wide", (-38, 24, -11), (-13, 33, 11), burlap())
m.cube("sack", "sack_neck", (-33, 30, -8), (-17, 38, 8), burlap())
m.cube("sack", "sack_rope", (-34, 34, -9), (-16, 37, 9), gold(2.2))
m.cube("sack", "sack_mouth", (-36, 36, -11), (-14, 44, 11), lambda f, p, u, v, w, hh: CLEAR if f != "up" and v < 3 * abs(sin(u * 0.7)) else MOUTH[0] if f == "up" else pick(BURLAP, 3 - 0.2 * v))


def gift(r, ribbon, seed="gift"):
    def paint(f, p, u, v, w, hh):
        if f == "down":
            return r[1]
        cx, cy = abs(u + 0.5 - w / 2), abs(v + 0.5 - hh / 2)
        if cx < 1.6 or (f == "up" and cy < 1.6):
            return pick(ribbon, 3.2 - (cx > 0.6))
        if f != "up" and v == 3:
            return pick(r, 1)
        dot = (u % 6 == 2) and (v % 6 == 1)
        return pick(FUR, 3) if dot else pick(r, 2.6 + (v == 0) - (v == hh - 1) - (u == w - 1))
    return paint


m.cube("sack", "peek_gift", (-32, 38, -8), (-20, 50, 4), gift(GREEN, GOLD), rot=("z", 22.5))
m.cube("sack", "peek_cane", (-20, 38, 2), (-17, 56, 5), candy, rot=("z", -22.5))
m.cube("sack", "peek_gift_b", (-26, 36, 0), (-16, 46, 10), gift(BLUE, FUR), rot=("y", 22.5))

# ------------------------------------------------------------------ second phase: the winter spirit inside
BLAZES = []


def ice(base=2.0, seed="ice"):
    """Clear facets: light upper edge, one bright diagonal, deep blue core."""
    def paint(f, p, u, v, w, hh):
        q = (u * 0.8 + v) % 9
        return pick(ICE, base + (1.4 if v == 0 or u == 0 else 0) + (1 if q < 2 else -0.6 if q > 6 else 0) - 1.2 * v / hh)
    return paint


def grow(name, pivot, parent, rot=(0, 0, 0)):
    m.bone(name, pivot, parent, rot)
    BLAZES.append(name)


for s, g in (("r", 1), ("l", -1)):
    grow(f"blaze_antler_{s}", (g * 8, 119, 0), "h_head", (10, 0, -g * 42))
    m.bone(f"antler_{s}2", (g * 8, 141, 0), f"blaze_antler_{s}", (-14, 0, g * 48))
    grow(f"blaze_eye_{s}", (g * 7.5, 113, -14), "h_head")
    grow(f"blaze_boot_{s}", (g * 9, 14, 0), f"shin_{s}")
    grow(f"blaze_sleeve_{s}", (g * 25, 71, 0), f"arm_{s}")
m.pair("blaze_antler_{}", "antler", (5, 118, -3), (11, 143, 3), ice(1.8), glow=True)
m.pair("blaze_antler_{}", "antler_tine", (10, 128, -2), (24, 132, 2), ice(2.4), glow=True, rot=("z", 45), origin=(10, 130, 0))
m.pair("antler_{}2", "antler_top", (5.8, 140, -2.2), (10.2, 164, 2.2), ice(2.6), glow=True)
m.pair("antler_{}2", "antler_fork", (-6, 146, -1.6), (6.4, 149.6, 1.6), ice(3), glow=True, rot=("z", -45), origin=(6, 148, 0))


def eye_fire(f, p, u, v, w, hh):
    k = 1 - v / hh
    side = u if f == "north" else w - 1 - u
    off = abs(side + 0.5 - w / 2 - 3 * k * k) / (w / 2)
    return CLEAR if off > (1 - k) ** 0.8 * (0.7 + 0.3 * (v % 3 == 0)) + 0.1 else pick(ICE, 4.2 - 3.2 * k)


m.pair("blaze_eye_{}", "eye_fire", (2.5, 107, -14), (13.5, 124, -14), eye_fire, glow=True)
m.pair("blaze_boot_{}", "boot_frost", (2.6, 5, -6.9), (15.4, 23, 6.9), frost("boot"), glow=True)
m.pair("blaze_sleeve_{}", "sleeve_frost", (19.1, 60, -5.9), (30.9, 83, 5.9), frost("sleeve", 1.1), glow=True)
grow("blaze_breast", (0, 74, 0), "chest")
m.cube("blaze_breast", "breast_frost", (-19.4, 63.6, -12.4), (19.4, 84.4, 12.4), frost("breast", 1.2), glow=True)
grow("blaze_skull", (0, 109, 0), "h_head")
m.cube("blaze_skull", "skull_frost", (-14.4, 97.6, -13.4), (14.4, 121.4, 13.4), frost("skull", 1.0), glow=True)
grow("blaze_beard", (0, 85, -13), "jaw", (6, 0, 0))


def icicles(f, p, u, v, w, hh):
    if f in ("up", "down"):
        return CLEAR
    x = u % 6
    tip = hh * (0.45 + 0.55 * h("icicle", u // 6, f in ("north", "south"))) * (1 - abs(x - 2.5) / 3.4)
    return CLEAR if v > tip else pick(ICE, 3.4 - (x > 3) * 1.4 - 1.4 * v / hh)


m.cube("blaze_beard", "icicles", (-10, 54, -16.5), (10, 88, -11.5), icicles, glow=True)
grow("blaze_crown", (0, 120, 0), "h_head")


def cold_fire(f, p, u, v, w, hh):
    x, y = (u + 0.5) / w, 1 - v / hh
    top = 0.35 + 0.6 * abs(sin(x * pi * 2.5 + 0.4)) * sin(pi * x) ** 0.5
    return CLEAR if y > top else pick(ICE, 4.4 - 4 * y / top)


m.cube("blaze_crown", "fire_a", (-14, 120, 0), (14, 144, 0), cold_fire, glow=True, rot=("y", 45))
m.cube("blaze_crown", "fire_b", (-14, 120, 0), (14, 144, 0), cold_fire, glow=True, rot=("y", -45))
grow("blaze_grin", (-26, 14, -15), "sack")


def grin(f, p, u, v, w, hh):
    x, y = abs(u + 0.5 - w / 2), v
    if math.hypot(x - 7, y - 7) < 3.4 - (y < 6) * 0.8:
        return pick(ICE, 4 - math.hypot(x - 7, y - 7) * 0.7)
    smile = 18 - 0.05 * x * x
    return pick(ICE, 3) if x < 14 and abs(y - smile) < 3 and u % 4 != 3 else CLEAR


m.cube("blaze_grin", "grin", (-43, 2, -15.3), (-9, 27, -15.3), grin, glow=True)
grow("blaze_blade", (CX + 26, 84, 0), "cane_rod")
m.cube("blaze_blade", "ice_blade", (CX + 10, 60, 0.2), (CX + 56, 106, 0.2), lambda f, p, u, v, w, hh: (lambda x, y: CLEAR if math.hypot(x + 10, y) > 25 - 3 * ((v // 3) % 2) or math.hypot(x + 18, y) < 22 else pick(ICE, 1.4 + 0.35 * (math.hypot(x + 18, y) - 22) + ((u + v) % 7 < 2)))(p[0] - CX - 33, p[1] - 83), glow=True)

# ------------------------------------------------------------------ effects


def quarter(sign):
    """Quarter of a frost ring made of snow-crystal branches."""
    def paint(f, p, u, v, w, hh):
        x, zz = abs(p[0]), p[2] * sign
        d, a = math.hypot(x, zz) / 46, math.atan2(zz, x) * 2 / pi
        cell = abs((a * 9) % 1 - 0.5) * 2                              # 1 on a branch, 0 between
        if 0.72 < d < 0.79 or 0.58 < d < 0.605:
            return pick(ICE, 2.6 if d > 0.7 else 1.2)
        if 0.6 < d < 0.98 and cell > 0.80:
            return pick(ICE, 3)
        if 0.82 < d < 0.97 and cell > 1.1 - abs(d - 0.88) * 7 and cell > 0.35:
            return pick(ICE, 2)
        return CLEAR
    return paint


m.bone("fx_ring", (0, 0.6, 0), "root")
for tag, sign in (("front", -1), ("back", 1)):
    zz = sorted((0, 46 * sign))
    m.pair("fx_ring", f"ring_{tag}", (0, 0.6, zz[0]), (46, 0.6, zz[1]), quarter(sign), glow=True)


def bite(up):
    """Row of giant wooden teeth, a box open at the back."""
    def paint(f, p, u, v, w, hh):
        if f == "south":
            return CLEAR
        if f in ("up", "down"):
            return pick(RED, 2 if (f == "up") == up else 0.6)
        y = v if up else hh - 1 - v
        if y < 5:
            return pick(GOLD, 3) if y == 4 else pick(RED, 2.6 - (y == 3))
        x = abs(u % 8 - 3.5)
        return CLEAR if x > 3 or y > hh - 1 - x * 1.6 else pick(FUR, 3 - x * 0.5 - (y == 5))
    return paint


m.bone("fx_bite_up", (0, 70, -60), "root")
m.cube("fx_bite_up", "bite_up", (-24, 60, -84), (24, 78, -52), bite(True))
m.bone("fx_bite_low", (0, 30, -60), "root")
m.cube("fx_bite_low", "bite_low", (-22, 22, -82), (22, 40, -52), bite(False))


def slash(f, p, u, v, w, hh):
    """Crescent in candy stripes, bow forward."""
    x, zz = p[0] / 24, (p[2] + 24) / 24
    if abs(x) >= 1:
        return CLEAR
    front, back = 0.02 + 0.9 * (1 - (1 - x * x) ** 0.5), 0.98 - 0.52 * (1 - x * x) ** 0.5
    if zz < front or zz > back:
        return CLEAR
    k = (zz - front) / max(0.05, back - front)
    red = int(math.atan2(p[2] + 4, p[0]) * 9 + k * 2) % 2
    return CLEAR if k > 0.6 and h("sl", int(p[0])) < k else pick(FUR, 4 - 2 * k) if red else pick(RED, 4 - 1.6 * k)


m.bone("fx_slash", (0, 40, 0), "root")
m.cube("fx_slash", "slash", (-24, 40, -24), (24, 40, 0), slash, glow=True)


def star(f, p, u, v, w, hh):
    x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
    d, a = math.hypot(x, y) / (w / 2), math.atan2(y, x)
    lim = 0.34 + 0.62 * abs(cos(a * 4)) ** 3
    return CLEAR if d > lim else pick(ICE, 4.6 - 2 * d) if d < lim * 0.5 else pick(GOLD, 4) if d < lim * 0.75 else pick(RED, 3)


GIFTS = [f"fx_gift{k}" for k in range(1, 5)]
BURSTS = [f"fx_burst{k}" for k in range(1, 5)]
for b, c, (r1, r2) in zip(GIFTS, BURSTS, ((GREEN, GOLD), (RED, FUR), (BLUE, GOLD), (GREEN, RED))):
    m.bone(b, (0, 8, 0), "root")
    m.cube(b, b, (-8, 0, -8), (8, 15, 8), gift(r1, r2))
    m.cube(b, b + "_bow", (-7, 15, 0), (7, 21, 0), lambda f, p, u, v, w, hh, r2=r2: (lambda x, y: CLEAR if y > 1.4 + x * 0.7 or x > 6.4 or (2 < x < 5 and abs(y - 2.4) < 0.8) else pick(r2, 3 - 0.2 * x))(abs(u + .5 - w / 2), hh - 1 - v), rot=("y", 45))
    m.bone(c, (0, 14, 0), "root")
    m.cube(c, c, (-14, 0, 0), (14, 28, 0), star, glow=True)


def bell(f, p, u, v, w, hh):
    if f == "down":
        return BLACK[1]
    if f == "up":
        return pick(GOLD, 3)
    x = abs(u + 0.5 - w / 2) / (w / 2)
    if v in (hh - 7, hh - 8):
        return pick(RED, 2.6)
    return pick(GOLD, 3.6 - 2.2 * x - (0.8 if v > hh - 6 else 0) + (1 if u == w // 4 and v < hh - 9 else 0) + (v == 0))


m.bone("fx_bell", (0, 200, -26), "root")
m.cube("fx_bell", "bell_dome", (-15, 172, -36), (15, 196, -16), bell)
m.cube("fx_bell", "bell_dome_b", (-10, 172, -41), (10, 196.1, -11), bell)
m.cube("fx_bell", "bell_top", (-9, 195, -35), (9, 200, -17), gold(3))
lip_ = (lambda f, p, u, v, w, hh: BLACK[1] if f == "down" else pick(GOLD, 3.4 - (v > 5) * 1.4 - (v == 3)))
m.cube("fx_bell", "bell_lip", (-20, 164, -39), (20, 172, -13), lip_)
m.cube("fx_bell", "bell_lip_b", (-13, 163.9, -46), (13, 171.9, -6), lip_)
m.cube("fx_bell", "bell_clapper", (-4, 156, -30), (4, 170, -22), gold(1.6))
m.cube("fx_bell", "bell_bow", (-16, 197, -26), (16, 213, -26), lambda f, p, u, v, w, hh: (lambda x, y: CLEAR if abs(y) > 1.6 + x * 0.5 else pick(GREEN, 3.4 - 0.18 * x) if x > 3 else pick(RED, 3))(abs(u + .5 - w / 2), v + .5 - hh / 2))

SPIKES = [f"fx_spike{k}" for k in range(1, 5)]


def shard(f, p, u, v, w, hh):
    """Three upright facets, white at the point, dark in the ground."""
    k = 1 - v / hh
    facet = 1.1 if u < w * 0.3 else 0 if u < w * 0.7 else -0.9
    return pick(ICE, 0.8 + 2.6 * k + facet + (0.8 if (u + v // 3) % 6 == 0 else 0))


for b in SPIKES:
    m.bone(b, (0, 0, 0), "root")
    m.cube(b, b, (-6.5, -6, -6.5), (6.5, 27, 6.5), shard, glow=True)
    m.cube(b, b + "_tip", (-3.5, 23, -3.5), (3.5, 48, 3.5), shard, glow=True)
    m.cube(b, b + "_side", (3, -5, -4), (10, 22, 3), shard, glow=True, rot=("z", -22.5), origin=(6, 0, 0))


def whirl(f, p, u, v, w, hh):
    """Snow carried around: broken spiral arms."""
    x, y = u + 0.5 - w / 2, v + 0.5 - hh / 2
    d, a = math.hypot(x, y) / (w / 2), math.atan2(y, x)
    if d > 1 or d < 0.42:
        return CLEAR
    arm = (a / (2 * pi) * 4 + d * 1.4) % 1
    if arm > 0.34 or h("wh", u // 2, v // 2) < 0.22:
        return CLEAR
    return pick(ICE, 4 - 7 * abs(arm - 0.17))


STORMS = ["fx_storm1", "fx_storm2"]
for k, b in enumerate(STORMS):
    m.bone(b, (0, 24 + 50 * k, 0), "root")
    m.cube(b, b, (-24, 24 + 50 * k, -24), (24, 24 + 50 * k, 24), whirl, glow=True)

# ------------------------------------------------------------------ motion: a clockwork, everything ticks and overshoots
m.chain(["beard"], gain=0.8, freq=2.0, damp=0.25, push=0.6)
m.chain(["blaze_beard"], gain=0.4, freq=3.0, damp=0.3, push=0.3)
m.chain(["hat"], gain=0.5, freq=2.4, damp=0.22, push=0.4)
for s in "rl":
    m.chain([f"skirt_{s}"], gain=0.5, freq=2.4, push=0.7)
    m.chain([f"tail_{s}"], gain=0.8, freq=1.9, push=0.9)
    m.chain([f"hair_{s}"], gain=0.5, freq=2.2, push=0.5)
m.hanging = {"sack": 46, "cane_bell": 12}
m.lifted = {"sack": ["sack"], "cane": ["cane_rod"]}
ZERO = (0, 0, 0)
SHUT, OPEN = ZERO, (-34, 0, 0)


def ticks(length, count, step=30, sharp=0.35):
    """The key: turns in jerks, `count` of them, `step` degrees each."""
    def f(t):
        k = t / length * count
        i, x = int(min(k, count - 1e-6)), 0
        x = min(1, (k - i) / sharp)
        return (0, 0, step * (i + 1 - (1 - x) ** 2 * (1 - 1.6 * x)))
    return f


def clack(*times):
    """Jaw keys: a slow lift is never used, wood just drops and snaps."""
    keys = [(0, SHUT)]
    for t in times:
        keys += [(t - 0.12, SHUT, "lin"), (t - 0.04, (-20, 0, 0), "out"), (t + 0.05, SHUT, "hit")]
    return keys


def alive(length, phase=1, power=1.0, loop=False, tick=None):
    """Breath of the wood: tiny squash, sack that fidgets, bells. Written so that loops close."""
    P = length / max(1, round(length / 3.2))
    env = (lambda t: 1) if loop else (lambda t: min(1, t / 0.3, max(0, length - t) / 0.3))
    w = {"body@": sway((0, 0.6 * power, 0), P), "chest": sway((1.2 * power, 0, 1.0 * power), P, 0.1), "h_head": sway((-1.2 * power, 0, -1.6 * power), P, 0.2),
         "arm_r": sway((2, 0, 1), P, 0.2), "arm_l": sway((1.5, 0, 1.5), P, 0.35), "hat": sway((1.5, 0, 2), P, 0.4), "sack%": lambda t: (0.012 * sin(6 * pi * t / P), -0.016 * sin(6 * pi * t / P), 0.012 * sin(6 * pi * t / P))}
    w = {k: (lambda t, f=f: tuple(a * env(t) for a in f(t))) for k, f in w.items()}
    count = tick or 12 * max(1, round(length / 4))
    w["key"] = ticks(length, count, 360 * max(1, round(count / 12)) / count)
    if phase == 2:
        for j, b in enumerate(BLAZES):
            hot = "eye" in b or "crown" in b
            w[b + "%"] = lambda t, j=j, hot=hot: tuple(a * (0.55 * sin(2 * pi * (4 * t / length + 0.29 * j)) + 0.45 * sin(2 * pi * (7 * t / length + 0.53 * j))) for a in ((0.06, 0.2, 0.06) if hot else (0.012,) * 3))
    return w


CALM = both({k: ZERO for k in ("body@", "body", "chest", "h_head", "jaw", "hat", "arm_{}", "forearm_{}", "hand_{}", "skirt_{}", "cane_rod@")})
UPRIGHT = (0, 0, 0, 0)


def act(name, length, poses, extra=None, feet=None, phase=1, power=0.5, cane=None, tick=None):
    """One clip for both forms. phase=2: only the winter spirit has it."""
    base = {**CALM}
    keys = timeline((0, "io", base), *[(t, e, both(q)) for t, e, q in poses], (length, "io", base))
    keys.update(extra or {})
    m.clip(name, length, "once", keys, alive(length, phase, power, tick=tick), feet, phase=phase, world={"cane": cane} if cane else None)


# ---- loops
look = [(0, ZERO), (0.9, ZERO), (1.02, (0, 24, 5), "back"), (1.9, (0, 24, 5)), (2.02, (0, -22, -7), "back"), (2.95, (0, -22, -7)), (3.1, ZERO, "back"), (4, ZERO)]
thump = [(0, ZERO), (2.5, ZERO), (2.72, (0, 9, 0), "out"), (2.84, ZERO, "hit"), (4, ZERO)]
m.clip("idle", 4.0, "loop", {"h_head": look, "jaw": clack(1.3, 1.5, 3.3), "cane_rod@": thump, "forearm_r": [(0, ZERO), (2.5, ZERO), (2.72, (7, 0, 0), "out"), (2.84, ZERO, "hit"), (4, ZERO)]}, alive(4.0, 1, 1, True))
crook = [(0, (0, 0, 26)), (1.1, (0, 6, 30)), (1.2, (0, -8, -24), "back"), (2.2, (0, -4, -28)), (2.3, (0, 0, 26), "back"), (3.2, (0, 0, 26))]
m.clip("idle_frost", 3.2, "loop", {"h_head": crook, "body@": [(0, (0, -4, 0))], "body": [(0, (-6, 0, 0))], "chest": [(0, (-9, 0, 0))], "jaw": [(0, (-22, 0, 0)), (1.1, (-26, 0, 0)), (1.2, (-6, 0, 0), "hit"), (1.35, (-24, 0, 0), "out"), (2.2, (-20, 0, 0)), (2.3, (-4, 0, 0), "hit"), (2.45, (-22, 0, 0), "out"), (3.2, (-22, 0, 0))],
                              "arm_l": [(0, (22, 0, -14))], "forearm_l": [(0, (22, 0, 0))], "arm_r": [(0, (8, 0, 10))]}, alive(3.2, 2, 1.8, True, 24), phase=2)

WALK, REACH, STAND = 1.36, 14, 0.56


def goose(phase):
    """Goose step: the swinging leg is thrown up straight in front and slaps down."""
    def path(t):
        k = (t / WALK + phase) % 1
        if k < STAND:
            q = k / STAND
            return (0, 0, REACH * (2 * q - 1), -20 * max(0, (q - 0.7) / 0.3), 0)
        q = (k - STAND) / (1 - STAND)
        zz = REACH - (REACH + 25) * min(1, q / 0.62) ** 0.9 if q < 0.62 else -25 + (25 - REACH) * ((q - 0.62) / 0.38)
        y = 21 * sin(pi / 2 * min(1, q / 0.62)) if q < 0.62 else 21 * (1 - ((q - 0.62) / 0.38) ** 2.2)
        return (0, y, zz, -20 * (1 - q) + 34 * sin(pi * q), 0)
    return path


def march():
    c = lambda t, d=0.0, n=1: cos(2 * pi * (n * t / WALK - d))  # noqa: E731
    w = {"body@": lambda t: (1.6 * c(t, 0.28), -1.4 - 1.5 * c(t, 0.06, 2), 0), "body": lambda t: (4, 5 * c(t), 4 * c(t, 0.28)), "chest": lambda t: (5, -11 * c(t, 0.03), -6 * c(t, 0.3)), "h_head": lambda t: (-3 + 2 * c(t, 0.2, 2), 6 * c(t), 5 * c(t, 0.36)),
         "arm_l": lambda t: (20 * c(t, 0.03), 0, -12), "arm_r": lambda t: (-9 * c(t, 0.03), 0, 0), "cane_rod@": lambda t: (0, 5 + 6 * c(t, 0.62), 0), "jaw": lambda t: (-7 * max(0, c(t, 0.3, 2)), 0, 0), "hat": lambda t: (3 * c(t, 0.25, 2), 0, 4 * c(t, 0.4)), "key": ticks(WALK, 6, 60)}
    return w


m.clip("walk", WALK, "loop", {}, march(), {"right": goose(0), "left": goose(0.5)}, springs=0.7)

# ---- nut crack: the jaw is wound open, a hop forward, two bites
row = lambda t0: [(0, ZERO), (0.75, (0.4, 0.4, 0.4), "hold"), (1.0, (1.1, 1.1, 1.1), "out"), (1.55, (1.1, 1.1, 1.1)), (1.78, ZERO, "in")]  # noqa: E731
act("bite", 2.7, [
    (0.35, "io", {"body@": (0, -4, 4), "chest": (8, 0, 0), "h_head": (4, 0, 0), "jaw": (-14, 0, 0)}), (0.5, "snap", {"jaw": (-26, 0, 0), "h_head": (8, 0, 0)}), (0.7, "snap", {"jaw": (-40, 0, 0), "h_head": (13, 0, 0), "chest": (13, 0, 0)}),
    (0.95, "io", {"body@": (0, -9, 9), "body": (6, 0, 0), "chest": (17, 0, 0), "h_head": (18, 0, 0), "jaw": (-46, 0, 0), "arm_{}": (-24, 0, 22), "hat": (10, 0, 0)}),
    (1.14, "hit", {"body@": (0, -2, -6), "body": (-14, 0, 0), "chest": (-20, 0, 0), "h_head": (-6, 0, 0), "jaw": (-44, 0, 0), "arm_{}": (-46, 0, 14), "hat": (-10, 0, 0)}),
    (1.2, "hit", {"jaw": ZERO, "h_head": (-14, 0, 0)}), (1.36, "out", {"jaw": (-40, 0, 0), "h_head": (6, 0, 0), "chest": (-14, 0, 0)}), (1.5, "hit", {"jaw": ZERO, "h_head": (-16, 0, 0), "chest": (-22, 0, 0)}),
    (1.85, "io", {"body@": (0, -4, -4), "chest": (-12, 0, 0), "h_head": (-6, 0, 0)}), (2.02, "out", {"jaw": (-14, 0, 0)}), (2.1, "hit", {"jaw": ZERO}), (2.2, "out", {"jaw": (-14, 0, 0)}), (2.28, "hit", {"jaw": ZERO})],
    {"mover@": [(0, ZERO), (0.98, ZERO), (1.08, (0, 9, -20), "out"), (1.18, (0, 0, -42), "in"), (1.9, (0, 0, -42)), (2.12, (0, 8, -20), "out"), (2.34, ZERO, "in"), (2.7, ZERO)],
     "fx_bite_up%": row(0), "fx_bite_low%": row(0),
     "fx_bite_up@": [(0, (0, 34, -26)), (1.08, (0, 38, -30)), (1.2, (0, -12, -36), "hit"), (1.36, (0, 28, -36), "out"), (1.5, (0, -13, -36), "hit"), (2.7, (0, -13, -36))],
     "fx_bite_low@": [(0, (0, -22, -26)), (1.08, (0, -22, -30)), (1.2, (0, 6, -36), "hit"), (1.36, (0, -16, -36), "out"), (1.5, (0, 6, -36), "hit"), (2.7, (0, 6, -36))]}, tick=16,
    cane=[(0, UPRIGHT), (0.95, (6, 0, -8, 1)), (1.2, (-14, 0, -20, 1), "in"), (1.9, (-10, 0, -16, 1)), (2.5, UPRIGHT)])

# ---- candy scythe: the cane slides out to full length and mows
act("cane_swing", 2.5, [
    (0.7, "io", {"body@": (4, -7, 3), "body": (0, -22, 0), "chest": (2, -40, -4), "h_head": (0, 46, 0), "arm_r": (34, 0, 48), "forearm_r": (-44, 0, 0), "arm_l": (-6, 0, -14), "cane_rod@": (0, 42, 0), "jaw": (-10, 0, 0)}),
    (0.95, "io", {"body@": (5, -9, 4), "chest": (3, -46, -4), "arm_r": (36, 0, 54)}),
    (1.2, "in", {"body@": (-3, -8, -6), "body": (-6, 18, 0), "chest": (-10, 44, 4), "h_head": (4, -34, 0), "arm_r": (66, 0, 8), "forearm_r": (-50, 0, 0), "arm_l": (-24, 0, -34), "cane_rod@": (0, 44, 0), "jaw": (-30, 0, 0)}),
    (1.38, "out", {"chest": (-8, 56, 4), "body": (-4, 22, 0), "arm_r": (62, 0, -14)}),
    (1.75, "io", {"chest": (-4, 46, 2), "jaw": ZERO, "arm_r": (50, 0, -8), "forearm_r": (-40, 0, 0), "cane_rod@": (0, 40, 0), "body@": (-3, -6, -4)})],
    {"fx_slash%": show(1.04, 1.55, 0.14, 0.2, (3.4, 1, 3.4), (5.2, 1, 5.2)), "fx_slash": [(0, (0, -70, 4)), (1.04, (0, -70, 4)), (1.55, (0, 40, 4), "out")], "fx_slash@": [(0, (0, 4, 14))]},
    cane=[(0, UPRIGHT), (0.7, (-78, -128, 0, 1)), (0.95, (-80, -136, 0, 1)), (1.22, (-86, 64, 0, 1), "in"), (1.4, (-84, 86, 0, 1), "out"), (1.75, (-70, 70, 0, 1)), (2.35, UPRIGHT)])

# ---- presents: the sack goes over the shoulder and empties itself; they land, wobble and burst
LAND = [(-66, -120, 1.75), (30, -178, 1.9), (-14, -232, 2.05), (88, -132, 1.85)]
fly = {}
for j, (b, c, (x, zz, t1)) in enumerate(zip(GIFTS, BURSTS, LAND)):
    t0, home_ = 1.16 + 0.03 * j, (-24, 118, -30)
    fly[b + "@"] = [(0, home_), (t0, home_)] + [(t0 + (t1 - t0) * k / 6, (home_[0] + (x - home_[0]) * k / 6, home_[1] * (1 - k / 6) + 4 * 46 * (k / 6) * (1 - k / 6), home_[2] + (zz - home_[2]) * k / 6), "lin") for k in range(1, 7)] + \
        [(t1 + 0.1, (x, 9, zz - 8), "out"), (t1 + 0.2, (x, 0, zz - 12), "in"), (3.4, (x, 0, zz - 12))]
    fly[b] = [(0, ZERO), (t0, ZERO), (t1, (360, 90 * j, 0), "lin"), (t1 + 0.25, (360, 90 * j, 0)), (t1 + 0.32, (360, 90 * j, 9), "lin"), (t1 + 0.4, (360, 90 * j, -9), "lin"), (t1 + 0.48, (360, 90 * j, 9), "lin"), (t1 + 0.55, (360, 90 * j, 0), "lin")]
    fly[b + "%"] = [(0, ZERO), (t0, (0.5,) * 3, "hold"), (t0 + 0.12, (1.15,) * 3, "out"), (t1, (1.15,) * 3), (t1 + 0.04, (1.35, 0.8, 1.35), "lin"), (t1 + 0.14, (1.1, 1.25, 1.1), "lin"), (t1 + 0.24, (1.15,) * 3), (t1 + 0.52, (1.6,) * 3, "in"), (t1 + 0.55, ZERO, "hold")]
    fly[c + "@"] = [(0, (x, 4, zz - 12))]
    fly[c + "%"] = [(0, ZERO), (t1 + 0.53, (0.8,) * 3, "hold"), (t1 + 0.68, (2.7,) * 3, "out"), (t1 + 0.85, (3.1, 3.1, 3.1), "lin"), (t1 + 0.95, ZERO, "in")]
    fly[c] = [(0, (0, -10 + 20 * j, 0)), (3.4, (0, -10 + 20 * j, 70))]
act("gift_throw", 3.4, [
    (0.55, "io", {"body@": (-3, -8, 3), "body": (0, 14, 0), "chest": (-6, 24, 4), "h_head": (4, -26, 0), "arm_l": (-46, 0, -20), "forearm_l": (20, 0, 0), "jaw": (-8, 0, 0)}),
    (0.98, "io", {"body@": (0, 0, 7), "body": (6, 0, 0), "chest": (18, 10, 0), "h_head": (6, -4, 0), "arm_l": (168, 0, 22), "forearm_l": (34, 0, 0), "jaw": (-24, 0, 0)}),
    (1.16, "hit", {"body@": (0, -7, -7), "body": (-10, -8, 0), "chest": (-22, -16, 0), "h_head": (10, 14, 0), "arm_l": (92, 0, 22), "forearm_l": (6, 0, 0), "jaw": (-36, 0, 0)}),
    (1.5, "io", {"arm_l": (74, 0, 16), "forearm_l": (20, 0, 0), "chest": (-14, -12, 0), "jaw": (-10, 0, 0)}),
    (1.95, "io", {"arm_l": (6, 0, 0), "forearm_l": ZERO, "chest": (4, 0, 0), "body@": (0, -2, 0), "h_head": (6, 0, 0)}),
    *[q for k in range(4) for q in ((2.2 + 0.2 * k, "out", {"jaw": (-26, 0, 0), "h_head": (10, 0, 0), "chest": (7, 0, 0)}), (2.3 + 0.2 * k, "hit", {"jaw": ZERO, "h_head": (3, 0, 0), "chest": (3, 0, 0)}))]],
    fly)


# ---- midnight bell: a huge bell swings in overhead, one blow, three rings
def rings(*waves):
    size, turn = [(0, ZERO)], [(0, ZERO)]
    for a, b, reach in waves:
        k = reach / 44
        size += [(a, (0.2, 1, 0.2), "hold"), (b, (k, 1, k), "out"), (b + 0.05, ZERO, "hold")]
        turn += [(a, ZERO, "hold"), (b, (0, 20, 0), "lin")]
    return {"fx_ring%": size, "fx_ring": turn}


toll = [(0, ZERO), (1.18, ZERO)] + [(1.18 + 0.32 * k, ((-1) ** k * 26 * 0.8 ** k, 0, (-1) ** k * 7 * 0.8 ** k)) for k in range(1, 6)] + [(3.4, ZERO)]
act("bell_ring", 3.4, [
    (0.65, "io", {"body@": (3, -8, 4), "chest": (-6, -24, 0), "h_head": (20, 20, 0), "arm_r": (10, 0, 40), "forearm_r": (-30, 0, 0), "arm_l": (-10, 0, -20)}),
    (0.98, "io", {"body@": (3, -10, 5), "chest": (4, -34, 0), "h_head": (24, 26, 0), "arm_r": (30, 0, 52), "forearm_r": (-34, 0, 0), "cane_rod@": (0, 26, 0)}),
    (1.18, "hit", {"body@": (0, 5, -2), "body": (6, 0, 0), "chest": (12, 22, 0), "h_head": (22, -10, 0), "arm_r": (138, 0, 6), "forearm_r": (-30, 0, 0), "cane_rod@": (0, 30, 0), "jaw": (-34, 0, 0)}),
    (1.3, "out", {"arm_r": (122, 0, 22), "chest": (8, 10, 0), "body@": (0, 0, 2)}),
    *[(1.4 + 0.07 * k, "lin", {"h_head": (14, 7 * (-1) ** k * (1 - k / 14), 0), "jaw": (-14 - 9 * (-1) ** k, 0, 0)}) for k in range(14)],
    (2.5, "io", {"arm_r": (20, 0, 10), "chest": (0, 0, 0), "cane_rod@": ZERO, "jaw": ZERO, "forearm_r": (-8, 0, 0)})],
    {"fx_bell%": [(0, ZERO), (0.3, (0.3, 0.3, 0.3), "hold"), (0.62, (1.2, 1.2, 1.2), "back"), (2.8, (1.2, 1.2, 1.2)), (3.1, ZERO, "in")], "fx_bell@": [(0, (0, 40, 0)), (0.3, (0, 60, 0)), (0.7, (0, 0, 0), "back"), (2.8, ZERO), (3.1, (0, 40, 0), "in")], "fx_bell": toll,
     **rings((1.2, 1.72, 150), (1.77, 2.27, 175), (2.32, 2.85, 200))},
    cane=[(0, UPRIGHT), (0.65, (10, 0, -30, 0.6)), (0.98, (24, 0, -46, 1)), (1.18, (-4, 0, 4, 1), "hit"), (1.35, (6, 0, -14, 1), "out"), (2.4, UPRIGHT)])


def spikes(*ups):
    out = {}
    for b, (a, e, x, zz, yaw, k) in zip(SPIKES, ups):
        out[b + "%"] = [(0, ZERO), (a, (k, 0.1, k), "hold"), (a + 0.1, (k, 1.15 * k, k), "snap"), (a + 0.2, (k, k, k)), (e, (k, k, k)), (e + 0.25, (0.2, 0.3 * k, 0.2), "in"), (e + 0.3, ZERO, "hold")]
        out[b + "@"] = [(0, (x, 0, zz))]
        out[b] = [(0, (-12, yaw, 6))]                   # leaning, never two alike
    return out


# ---- second phase: ice lane
act("ice_spikes", 3.0, [
    (0.85, "io", {"body@": (0, 2, 6), "body": (4, 0, 0), "chest": (18, 0, 0), "h_head": (14, 0, 0), "arm_r": (112, 0, -6), "forearm_r": (-16, 0, 0), "arm_l": (96, 0, 30), "forearm_l": (30, 0, 0), "cane_rod@": (0, 16, 0), "jaw": (-30, 0, 0)}),
    (1.05, "io", {"body@": (0, 4, 8), "chest": (22, 0, 0), "arm_r": (120, 0, -6)}),
    (1.2, "hit", {"body@": (0, -12, -8), "body": (-10, 0, 0), "chest": (-26, 0, 0), "h_head": (4, 0, 0), "arm_r": (56, 0, -8), "forearm_r": (-36, 0, 0), "arm_l": (40, 0, 20), "forearm_l": (10, 0, 0), "cane_rod@": ZERO, "jaw": (-44, 0, 0)}),
    (1.9, "io", {"body@": (0, -11, -7), "chest": (-23, 0, 0), "arm_r": (54, 0, -8), "jaw": (-34, 0, 0)})],
    {**spikes((1.24, 2.2, 6, -82, 10, 1.0), (1.38, 2.3, -8, -128, 200, 1.35), (1.52, 2.4, 10, -180, 40, 1.7), (1.66, 2.5, -4, -244, 170, 2.2)), **rings((1.2, 1.6, 60))}, phase=2,
    cane=[(0, UPRIGHT), (0.85, (-6, 0, 0, 1)), (1.2, (4, 0, 0, 1), "hit"), (1.9, (4, 0, 0, 1)), (2.6, UPRIGHT)])

# ---- second phase: runaway key, the king becomes a spinning top and gets dizzy
SPIN = {"body@": (0, 2, 0), "body": ZERO, "chest": (4, 0, 0), "h_head": (8, 0, 0), "arm_r": (6, 0, 74), "forearm_r": (-62, 0, 0), "arm_l": (6, 0, -66), "forearm_l": (-10, 0, 0), "skirt_{}": (30, 0, 0), "cane_rod@": (0, 34, 0), "jaw": (-40, 0, 0)}
drunk = [(3.15 + 0.22 * k, "io", {"chest": (6 * (-1) ** k * (1 - k / 5), 0, 13 * (-1) ** k * (1 - k / 5)), "h_head": (0, 0, -20 * (-1) ** k * (1 - k / 5)), "body@": (5 * (-1) ** k * (1 - k / 5), -4, 0)}) for k in range(5)]
turned = [(0, ZERO), (0.6, ZERO), (1.0, (0, -50, 0), "io"), (1.5, (0, 330, 0), "in"), (2.6, (0, 1500, 0), "lin"), (3.05, (0, 1800, 0), "out"), (4.4, (0, 1800, 0))]
act("spinning_top", 4.4, [
    (0.9, "io", {"body@": (0, -12, 0), "body": (0, -10, 0), "chest": (-10, -30, 0), "h_head": (-6, 20, 0), "arm_r": (30, 0, -10), "arm_l": (34, 0, 10), "jaw": ZERO}),
    (1.35, "out", SPIN), (2.7, "lin", SPIN), (3.05, "out", {"body@": (0, -5, 0), "arm_{}": (-6, 0, 18), "forearm_r": (-20, 0, 0), "forearm_l": ZERO, "cane_rod@": (0, 6, 0), "skirt_{}": ZERO, "jaw": (-16, 0, 0)}), *drunk],
    {"mover": turned, "mover@": [(0, ZERO), (1.1, ZERO), (1.4, (0, 7, 0), "out"), (2.6, (0, 7, 0)), (2.85, ZERO, "in"), (4.4, ZERO)],
     "fx_storm1%": show(1.2, 2.9, 0.4, 0.3, (3.6, 1, 3.6), (5.4, 1, 5.4)), "fx_storm2%": show(1.35, 2.9, 0.4, 0.3, (2.6, 1, 2.6), (4.2, 1, 4.2)), "fx_storm1": [(0, ZERO), (1.2, ZERO), (2.95, (0, 900, 0), "lin")], "fx_storm2": [(0, ZERO), (1.35, ZERO), (2.95, (0, 1300, 0), "lin")],
     **{b + "%": show(1.4 + 0.05 * j, 2.8, 0.2, 0.2, 0.9) for j, b in enumerate(SPIKES)},
     **{b + "@": [(0, ZERO)] + [(1.4 + 0.05 * k, (104 * cos(0.42 * k + pi / 2 * j), 34 + 14 * sin(0.3 * k + j), 104 * sin(0.42 * k + pi / 2 * j)), "lin" if k else "hold") for k in range(29)] for j, b in enumerate(SPIKES)},
     **{b: [(0, ZERO), (1.4, (40, 90 * j, 0)), (2.85, (400, 90 * j, 300), "lin")] for j, b in enumerate(SPIKES)},
     **rings((1.4, 2.0, 160), (2.05, 2.7, 190))}, phase=2, tick=44)

# ---- the spirit breaks out: the key jams, the hat pops, antlers grow
rattle = [(0.7 + 0.08 * k, "lin", {"h_head": (3 * (-1) ** k, 5 * (-1) ** k, (4 + 0.7 * k) * (-1) ** k), "body@": (0.9 * (-1) ** k, -8 - 0.3 * k, 0), "chest": (-10 - 0.5 * k, 0, 2 * (-1) ** (k + 1)), "jaw": (-6 * (k % 2) - 0.6 * k, 0, 0), "hat": (0, 0, 5 * (-1) ** k), "arm_{}": (24 + (k % 2) * 3, 0, 4)}) for k in range(13)]
out_ = {b + "%": [(0, ZERO), (1.86 + 0.05 * j, (0.1, 0.1, 0.1), "hold"), (2.2 + 0.05 * j, (1.12, 1.12, 1.12), "back"), (3.0, (1, 1, 1))] for j, b in enumerate(BLAZES)}
act("spirit_out", 4.2, [
    (0.6, "io", {"body@": (0, -8, 0), "chest": (-10, 0, 0), "h_head": (-6, 0, 0), "arm_{}": (24, 0, 4)}), *rattle,
    (1.95, "snap", {"body@": (0, 5, 2), "body": (4, 0, 0), "chest": (22, 0, 0), "h_head": (20, 0, 0), "jaw": (-52, 0, 0), "arm_{}": (-20, 0, 62), "forearm_r": (-50, 0, 0), "forearm_l": (-8, 0, 0)}),
    *[(2.1 + 0.1 * k, "lin", {"h_head": (20 + 2 * (-1) ** k, 0, 3 * (-1) ** k), "jaw": (-50 + 4 * (-1) ** k, 0, 0)}) for k in range(11)],
    (3.2, "io", {"body@": (0, 2, 1), "chest": (16, 0, 0), "arm_{}": (-14, 0, 52), "forearm_r": (-40, 0, 0)}), (3.45, "io", {"h_head": (6, 0, 24), "jaw": (-34, 0, 0)}), (3.6, "hit", {"jaw": ZERO})],
    {"hat%": [(0, (1, 1, 1)), (1.8, (1.06, 0.86, 1.06), "io"), (1.92, (0.95, 1.2, 0.95), "out"), (2.7, (1, 1, 1)), (2.9, ZERO, "in")], "hat@": [(0, ZERO), (1.85, ZERO), (2.35, (18, 88, 30), "out"), (2.9, (40, 40, 78), "in")], "hat": [(0, ZERO), (1.85, ZERO), (2.9, (420, 80, 200), "lin")],
     "beard%": [(0, (1, 1, 1)), (1.85, (1, 1, 1)), (2.05, (1.3, 0.2, 1.3), "in"), (2.1, ZERO, "hold")], **out_, **rings((1.92, 2.8, 210)), "fx_storm1%": show(1.9, 3.0, 0.4, 0.3, (3, 1, 3), (5, 1, 5)), "fx_storm1": [(0, ZERO), (3.0, (0, 500, 0), "lin")]},
    power=0.2, tick=9, cane=[(0, UPRIGHT), (1.8, UPRIGHT), (1.98, (-10, 0, -34, 1), "snap"), (3.2, (-8, 0, -30, 1)), (3.9, UPRIGHT)])

# ---- arrival: a toy falls out of the sky, stands there dead, then the key begins to click
LIMP = {"body@": (0, -5, 0), "body": (-6, 0, 0), "chest": (-20, 0, 0), "h_head": (-26, 0, 8), "jaw": (-20, 0, 0), "arm_{}": (18, 0, -8), "hat": (-6, 0, 0)}
come = timeline((0, "io", both({"arm_{}": (-10, 0, 40), "h_head": ZERO, "chest": ZERO})), (0.55, "lin", both({"arm_{}": (-14, 0, 56)})), (0.62, "hit", both({"body@": (0, -20, 0), "chest": (-26, 0, 0), "h_head": (-20, 0, 0), "jaw": (-40, 0, 0), "arm_{}": (20, 0, 6), "hat": (-14, 0, 0)})),
                (0.85, "out", both({"body@": (0, 3, 0), "chest": (6, 0, 0), "h_head": (10, 0, 0), "jaw": ZERO, "hat": (10, 0, 0)})), (1.2, "io", both(LIMP)), (2.3, "io", both(LIMP)),
                (2.4, "back", both({"body@": ZERO, "body": ZERO})), (2.6, "io", {"chest": (-20, 0, 0)}), (2.7, "back", {"chest": (4, 0, 0)}), (2.85, "io", {"h_head": (-26, 0, 8)}), (2.95, "back", {"h_head": (6, 0, 0)}), (3.05, "io", {"jaw": (-20, 0, 0)}), (3.1, "hit", {"jaw": ZERO}),
                (3.2, "io", both({"arm_{}": (18, 0, -8)})), (3.4, "back", {"arm_r": (30, 0, 30), "arm_l": ZERO, "forearm_r": (6, 0, 0)}), *[q for k in range(4) for q in ((3.55 + 0.2 * k, "out", {"jaw": (-30, 0, 0), "h_head": (14, 0, 0), "chest": (9, 0, 0)}), (3.65 + 0.2 * k, "hit", {"jaw": ZERO, "h_head": (4, 0, 0), "chest": (3, 0, 0)}))],
                (4.8, "io", CALM))
key_start = lambda t: (0, 0, 0) if t < 1.35 else ticks(3.45, 12, 30, 0.5)(t - 1.35)  # noqa: E731
m.clip("spawn", 4.8, "once", {**come, "mover@": [(0, (0, 330, 0)), (0.6, ZERO, "in"), (0.74, (0, 9, 0), "out"), (0.88, ZERO, "in"), (4.8, ZERO)], "mover": [(0, (0, -40, 7)), (0.6, ZERO, "lin")], **rings((0.6, 1.2, 130), (3.4, 4.0, 150))},
       {"key": key_start, "sack%": alive(4.8)["sack%"]}, world={"cane": [(0, (0, 0, -10, 1)), (0.6, (0, 0, -10, 1)), (1.2, UPRIGHT)]})

# ---- hurt
act("hurt", 0.7, [(0.1, "out", {"body@": (0, -3, 6), "chest": (14, 12, 4), "h_head": (10, -20, -12), "jaw": (-34, 0, 0), "arm_{}": (-14, 0, 24), "hat": (12, 0, 8)}), (0.24, "hit", {"jaw": ZERO}), (0.32, "out", {"jaw": (-14, 0, 0), "h_head": (4, 14, 8), "chest": (4, 4, 0)}), (0.42, "hit", {"jaw": ZERO})],
    {"hat@": [(0, ZERO), (0.14, (0, 10, 3), "out"), (0.32, ZERO, "in"), (0.7, ZERO)]}, power=0)

# ---- death: the spring runs down, a salute, and over it goes like a felled toy
cane_y = m.fk({})["cane"][1][1]
CANE_DOWN, CANE_UP = (34, 4 - cane_y, -46, -86, 60, 0, 1), (34, 10 - cane_y, -46, -80, 60, 0, 1)
SACK_DOWN = (-14, 2 - (m.fk({})["sack"][1][1] - 38), -12, 0, 24, 0, 1)
dead = lambda t: [(0, (1, 1, 1)), (t - 0.6, (1, 1, 1)), (t - 0.5, (0.6, 0.5, 0.6), "lin"), (t - 0.4, (1, 1, 1), "lin"), (t - 0.2, (0.5, 0.4, 0.5), "lin"), (t - 0.12, (0.8, 0.8, 0.8), "lin"), (t, ZERO, "lin")]  # noqa: E731
slow = [(0, 0), (0.25, 70), (0.55, 120), (0.9, 155), (1.3, 178), (1.65, 170), (1.9, 160)]
m.clip("death", 4.2, "once", {**timeline((0, "io", CALM), (0.3, "out", both({"body@": (0, -4, 5), "chest": (12, 10, 0), "h_head": (12, -16, 10), "jaw": (-40, 0, 0), "arm_{}": (-10, 0, 30)})),
                                        (0.6, "snap", {"chest": (-8, 0, 0), "h_head": (-10, 0, -14), "jaw": ZERO}), (0.9, "io", both({"arm_{}": (4, 0, 6)})), (1.0, "snap", {"h_head": (2, 0, 12), "jaw": (-20, 0, 0)}), (1.1, "io", {"arm_r": (4, 0, 6)}), (1.35, "snap", {"body@": (0, 0, 0), "chest": (4, 0, 0), "h_head": (4, 0, 0), "arm_l": (4, 0, 0)}),
                                        (1.5, "io", {"arm_r": (4, 0, 6), "forearm_r": ZERO}), (1.75, "back", {"arm_r": (40, 0, 44), "forearm_r": (20, 0, 0), "jaw": ZERO}), (2.1, "io", {"arm_r": (40, 0, 44), "forearm_r": (20, 0, 0), "h_head": (6, 0, 0), "chest": (6, 0, 0), "arm_l": (0, 0, 0)}),
                                        (2.8, "in", {"arm_r": (30, 0, 60), "forearm_r": (-50, 0, 0), "arm_l": (-6, 0, -46), "h_head": (14, 0, 0), "jaw": (-10, 0, 0)}), (2.95, "out", {"jaw": (-50, 0, 0), "h_head": (24, 0, 0), "arm_l": (20, 0, -50), "arm_r": (40, 0, 62)}), (3.15, "in", {"jaw": (-6, 0, 0), "h_head": (8, 0, 14), "arm_l": (-10, 0, -50), "arm_r": (24, 0, 62)}),
                                        (3.3, "io", {"jaw": (-26, 0, 0), "h_head": (8, 0, 20)}), (4.2, "io", {"jaw": (-26, 0, 0), "h_head": (8, 0, 20), "arm_l": (-10, 0, -50), "arm_r": (24, 0, 62), "forearm_r": (-50, 0, 0), "chest": (6, 0, 0)})),
                              "key": [(t, (0, 0, a), "snap") for t, a in slow], **{b + "%": dead(2.0) for b in BLAZES if "antler" not in b and "beard" not in b},
                              "mover": [(0, ZERO), (1.95, ZERO), (2.2, (4, 0, 0), "io"), (2.8, (85, 6, 0), "in"), (2.95, (79, 6, 0), "out"), (3.12, (85, 6, 0), "in"), (4.2, (85, 6, 0))], "mover@": [(0, ZERO), (2.2, (0, 1, 0)), (2.8, (0, 20, 30), "in"), (4.2, (0, 20, 30))], **rings((2.8, 3.3, 130))}, {}, phase=2,
       world={"cane": [(0, CANE_DOWN[:6] + (0,)), (1.15, CANE_DOWN[:6] + (0,)), (1.7, CANE_DOWN, "in"), (1.8, CANE_UP, "out"), (1.9, CANE_DOWN, "in"), (4.2, CANE_DOWN)],
              "sack": [(0, SACK_DOWN[:6] + (0,)), (2.2, SACK_DOWN[:6] + (0,)), (2.6, SACK_DOWN, "in"), (4.2, SACK_DOWN)]})

SIZE = 0.6
SNOW, CHIME = "minecraft:snowflake", "minecraft:block.bell.use"
DATA = {
    "id": "boss_yule", "name": {"en": "Krakemund", "vi": "Krakemund"}, "title": {"en": "The Nutcracker King", "vi": "Vua Kẹp Hạt Dẻ"},
    "scale": SIZE, "hitbox": [2.4, 5.2], "health": 800, "speed": mc_speed(REACH, WALK * STAND, SIZE), "bar": "#D63A36", "phase2_at": 0.5,
    "skills": [
        skill("bite", "Nut Crack", "Cú Kẹp Vỡ Hạt", "bite", 6, (0, 5), 1, [hit(1.2, "cone", 8, "none", "minecraft:crit", "minecraft:entity.phantom.bite", radius=5, angle=60, push=0.3), hit(1.5, "cone", 8, "none", "minecraft:crit", "minecraft:entity.phantom.bite", radius=5, angle=60, push=0.9, lift=0.3)]),
        skill("cane_swing", "Candy Scythe", "Lưỡi Hái Kẹo Gậy", "scythe", 7, (0, 5), 1, [hit(1.18, "cone", 9, "none", "minecraft:sweep_attack", "minecraft:entity.player.attack.sweep", radius=5.5, angle=160, push=1.2, lift=0.2)]),
        skill("gift_throw", "Special Delivery", "Quà Tặng Bất Ngờ", "presents", 10, (3, 10), 1, [hit(t, "cone", 6, "burn", "minecraft:firework", "minecraft:entity.firework_rocket.large_blast", radius=10, angle=70, push=0.7, lift=0.4) for t in (2.3, 2.6)]),
        skill("bell_ring", "Midnight Bell", "Chuông Nửa Đêm", "bell", 12, (0, 8), 1, [hit(t, "ring", 5, "slow", "minecraft:note", CHIME, radius=r, width=2.5, push=0.5, lift=0.2) for t, r in ((1.4, 4), (1.97, 5), (2.52, 6))]),
        skill("ice_spikes", "Icicle Row", "Hàng Băng Nhọn", "icicles", 8, (3, 10), 2, [hit(1.28, "lane", 7, "freeze", SNOW, "minecraft:block.glass.break", length=5.5, width=2.4, push=0.2, lift=0.8), hit(1.6, "lane", 9, "freeze", SNOW, "minecraft:block.glass.break", length=10.5, width=3, push=0.2, lift=0.9)]),
        skill("spinning_top", "Runaway Key", "Bão Tuyết Dây Cót", "blizzard", 15, (0, 7), 2, [hit(t, "circle", 5, "freeze", SNOW, "minecraft:entity.player.hurt_freeze", radius=6, push=0.7, lift=0.2) for t in (1.5, 1.9, 2.3, 2.7)], charge=("key", SNOW)),
    ]}

# The tree as it stands in Blockbench. A toy: everything is turned from wood and sits on one stick, only the key, the jaw and
# what he carries work by themselves. With ?: the winter spirit in him, which shows after the hat has popped off.
TREE = """
hitbox [64 138 104]
king = mover
  body
    chest
      key
      frost_chest = blaze_breast ?
      hi_head = h_head
        jaw
          beard
          ice_beard = blaze_beard ?
        hat
        lefthair = hair_l
        righthair = hair_r
        ghost_eyes = blaze_eye_l + ~blaze_eye_r ?
        ghost_fire = blaze_crown ?
        frost_head = blaze_skull ?
        leftantler = blaze_antler_l ?
          leftantler2 = antler_l2
        rightantler = blaze_antler_r ?
          rightantler2 = antler_r2
      rightarm = arm_r
        frost_rightarm = blaze_sleeve_r ?
        rightforearm = forearm_r + hand_r
          cane
            stick = cane_rod
              cane_bell
              ice_blade = blaze_blade ?
      leftarm = arm_l
        frost_leftarm = blaze_sleeve_l ?
        leftforearm = forearm_l + hand_l
          sack
            sack_grin = blaze_grin ?
    rightskirt = skirt_r
    leftskirt = skirt_l
    rightcoattail = tail_r
    leftcoattail = tail_l
    leftleg = leg_l
      leftshin = shin_l
        leftboot = foot_l
        frost_leftshin = blaze_boot_l ?
    rightleg = leg_r
      rightshin = shin_r
        rightboot = foot_r
        frost_rightshin = blaze_boot_r ?
vfx
  ring = fx_ring
  slash = fx_slash
  snowstorm = fx_storm1
  snowstorm2 = fx_storm2
  icicle = fx_spike1
  icicle2 = fx_spike2
  icicle3 = fx_spike3
  icicle4 = fx_spike4
bite_teeth
  teeth_top = fx_bite_up
  teeth_bottom = fx_bite_low
big_bell = fx_bell
gifts
  gift = fx_gift1
  gift2 = fx_gift2
  gift3 = fx_gift3
  gift4 = fx_gift4
  bang = fx_burst1
  bang2 = fx_burst2
  bang3 = fx_burst3
  bang4 = fx_burst4
"""

if __name__ == "__main__":
    lengths = arrange(m, TREE, second=("idle_frost", "ice_spikes", "spinning_top", "spirit_out", "death"), restless=("key", "cane_bell", "sack"))
    m.save(HERE.parent / "models" / "boss_yule.bbmodel")
    write_json(HERE.parents[1] / "showcase" / "bosses" / "data" / "boss_yule.json", finish(
        DATA, lengths, "spirit_out", "frost", ("frost_chest", "ice_beard", "ghost_eyes", "ghost_fire", "frost_head", "leftantler", "rightantler", "frost_rightarm", "frost_leftarm", "ice_blade", "sack_grin", "frost_leftshin", "frost_rightshin"),
        ("hat", "beard")))

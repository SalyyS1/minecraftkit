"""Kill effect: a slain adventurer floats up, a sword drives through the chest, both dissolve into light.

Run: python3 -B kill_effect_sword.py  ->  ../models/kill_effect_sword.bbmodel
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp, wave  # noqa: E402

M = Model("kill_effect_sword", density=2)
KILL, IDLE = 4.6, 2.4
HIT = 1.9                       # the moment of contact
WY = 20                         # wound height on the resting body
GUARD = -13                     # guard position along the blade axis when the sword is embedded

# ---------------------------------------------------------------- colour
SKIN = ramp("9c5a45", "c98363", "e6a981", "f6c9a0")
HAIR = ramp("4a1f1c", "74301f", "a34a24", "cf7430", "eba04a")
VEST = ramp("3b1d26", "5c2c2f", "844036", "ab5b41", "cd8053")
SHIRT = ramp("8d7f86", "b9ab9f", "ddd0b8", "f6edd3")
PANTS = ramp("262a45", "363d5e", "4b5578", "667294")
BOOT = ramp("231a22", "3a2a2c", "573e36", "7b5a44")
SCARF = ramp("8a4a1c", "bd7422", "e3a433", "f8d265")
GOLD = ramp("6b3a1e", "a8642a", "dc9c3c", "f7ce62", "fff2b0")
STEEL = ramp("39415f", "5c6a8c", "8b9cb9", "bccbdc", "eef6fa")
GRIP = ramp("37305c", "574c8a", "7f73b8")
GLOW = ramp("2747b8", "3f86ee", "6cc8ff", "b9f1ff", "f6feff")


def tone(ramp_, base, f, p, seed=""):
    """Ramp step with a soft top light and small clusters that follow the cloth."""
    row = math.floor(p[1] / 1.5)
    n = h(seed, math.floor(p[0] + row * .5), row, math.floor(p[2]))
    base += {"down": -1, "up": .5}.get(f, 0) + (.8 if n > .86 else -.8 if n < .16 else 0)
    return pick(ramp_, base)


# ---------------------------------------------------------------- body paint, in resting model space
def torso(f, p, *_):
    x, y, z = p
    ax = abs(x)
    if 13 <= y < 14.5:                                             # belt
        if f == "north" and ax < 1:
            return pick(GOLD, 1 if ax < .5 and 13.5 <= y < 14 else 3)
        return pick(BOOT, 2 if y >= 14 else 1)
    if f == "north":
        neck = (y - 19.5) * .45
        if y > 19.5 and ax < neck:                                 # open collar
            return pick(SHIRT, 2.6 if ax < neck - .6 else 1)
        if y < 19.5 and y > 14.5 and ax < .5:                      # lacing
            return pick(SHIRT, 2) if math.floor(y) % 2 else pick(VEST, 0)
    if f in ("north", "south") and 2.5 <= ax < 3:                  # seams
        return pick(VEST, 1)
    if y < 12.5:
        return pick(VEST, 1)
    if f == "south" and ax < 1.5 and 17 < y < 23:                  # back panel
        return pick(VEST, 1.2 if ax > 1 else 2)
    return tone(VEST, 2.4 + (y - 18) * .1, f, p, "v")


def arm(f, p, *_):
    x, y, z = p
    if y < 14:
        return tone(SKIN, 2 - (y < 12.5) * .8, f, p, "s")
    if y < 17.5:                                                   # bracer
        if y < 14.5 or y >= 17:
            return pick(GOLD, 2.4 if y >= 17 else 1.6)
        return pick(BOOT, 1) if math.floor(y * 2 + abs(z)) % 4 == 0 else tone(BOOT, 2.3, f, p, "b")
    fold = math.floor((y + (x + z) * .5) * 2) % 7
    return pick(SHIRT, 1 if fold == 0 else 3 if fold in (1, 2) else 2)


def leg(f, p, *_):
    x, y, z = p
    if y < .5:
        return pick(BOOT, 0)
    if y < 5.5:
        if 3 <= y < 3.5 or (f == "north" and 1.5 < abs(x) < 2.5 and math.floor(y * 2) % 2):
            return pick(BOOT, 1)
        return tone(BOOT, 2 + (y - 3) * .15, f, p, "b")
    if 6.5 < y < 9 and f == "north" and .8 < abs(x) < 3.2:         # knee patch
        return pick(PANTS, 3 if y > 8.5 else 2.4)
    return tone(PANTS, 1.5 + (y - 8) * .12, f, p, "p")


def head(f, p, *_):
    x, y, z = p
    ax = abs(x)
    if f == "north":
        if y < 30 - (h("fr", math.floor(x)) > .5) * .5:
            if 27.5 <= y < 28 and 1 <= ax < 3:                     # closed eyes
                return pick(HAIR, 0)
            if 27 <= y < 27.5 and (2.5 <= ax < 3 or 1 <= ax < 1.5):
                return pick(SKIN, 0)
            if 29 <= y < 29.5 and 1 <= ax < 3:
                return pick(HAIR, 1)
            if 25.5 <= y < 26 and ax < 1:
                return pick(SKIN, 0)
            if 26.5 <= y < 27 and ax < .5:
                return pick(SKIN, 1)
            return pick(SKIN, 1 if y < 24.5 else 1.4 if ax > 3.5 else 3 if 26 <= y < 27 and ax > 1.5 else 2)
    if f == "down" or (f in ("east", "west") and z < 1 and y < 28):
        if f != "down" and -.5 <= z < 1 and 26 <= y < 28:
            return pick(SKIN, 1)
        return pick(SKIN, 1 if f == "down" else 1.7)
    return hair(f, p)


def hair(f, p, *_):
    x, y, z = p
    s = x if f in ("north", "south") else z if f in ("east", "west") else x + math.floor(z / 2)
    lock = h("lock", math.floor(s))
    return pick(HAIR, 1.4 + lock * 1.5 + (y > 30.5) * .8 - (y < 26) * .8 + (30 <= y < 30.5) * .6)


def fringe(low):
    """Hair shell with a jagged lower edge."""
    def paint(f, p, *_):
        s = p[0] if f in ("north", "south") else p[2]
        if f == "down" or (f != "up" and p[1] < low + h("cut", f, math.floor(s)) * 1.8):
            return CLEAR
        return hair(f, p)
    return paint


def flat(ramp_, i, seed="f"):
    return lambda f, p, *_: tone(ramp_, i, f, p, seed)


def core(f, p, u, v, w, hh):
    edge = min(u, v, w - 1 - u, hh - 1 - v)
    return pick(GLOW, 2 + min(edge, 2))


# ---------------------------------------------------------------- effect paint
def on_wound(p):
    return p[0], p[1] - WY


def ring(r0, r1, teeth, gap=0.0, seed="r"):
    """Broken ring in the plane square to the blade."""
    def paint(f, p, *_):
        x, y = on_wound(p)
        r, a = math.hypot(x, y), math.atan2(y, x) / math.tau % 1
        n = h(seed, math.floor(a * teeth))
        outer, inner = r1 - n * (r1 - r0) * .45, r0 + h(seed, "i", math.floor(a * teeth * 1.5)) * (r1 - r0) * .3
        if not inner <= r < outer or n < gap:
            return CLEAR
        return pick(GLOW, 4.4 - 3.4 * abs((r - (r0 + r1) / 2) / (r1 - r0) * 2))
    return paint


def rays(count, radius, width, seed, plane="xy"):
    """Star of tapered rays with uneven lengths."""
    def paint(f, p, *_):
        x, y = on_wound(p)
        if plane == "yz":
            x = p[2]
        if plane == "xz":
            x, y = p[0], p[2]
        r, a = math.hypot(x, y), math.atan2(y, x) / math.tau % 1 * count
        i = round(a) % count
        reach = radius * (.45 + .55 * h(seed, i)) * (1 if i % 2 else .7)
        off = abs(a - round(a)) / count * math.tau * r
        if r > reach or off > width * (1 - r / reach) + .15:
            return CLEAR
        return pick(GLOW, 4.4 - 3.6 * r / reach)
    return paint


def cracks(f, p, *_):
    """Light breaking through the vest: jagged branches from the wound."""
    x, y = on_wound(p)
    r, a = math.hypot(x, y), math.atan2(y, x)
    if r < 2.5:
        return pick(GLOW, 4)
    for i in range(7):
        reach = 2.8 + 3 * h("c", i)
        bend = math.tau * i / 7 + .25 * (h("b", i, math.floor(r)) - .5) * 2
        d = abs((a - bend + math.pi) % math.tau - math.pi) * r
        if r < reach and d < .42:
            return pick(GLOW, 4.2 - r * .4)
    return CLEAR


def magic_circle(inner):
    def paint(f, p, *_):
        x, z = p[0] / .8, p[2] / .8
        r, a = math.hypot(x, z), math.atan2(z, x) / math.tau % 1
        q = a * 8 % 1
        if inner:
            ca, sa = math.cos(math.pi / 4), math.sin(math.pi / 4)
            for u, v in ((x, z), (x * ca - z * sa, x * sa + z * ca)):       # two squares, eight-fold
                if abs(max(abs(u), abs(v)) - 7.2) < .35:
                    return pick(GLOW, 2.6)
            if 4 <= r < 4.6:
                return pick(GLOW, 3)
            return CLEAR
        if 17.4 <= r < 18.4:
            return pick(GLOW, 3)
        if 12.6 <= r < 13.2:
            return pick(GLOW, 2)
        if 18.4 <= r < 20.5 - abs(q - .5) * 12:                             # outer teeth
            return pick(GLOW, 2)
        if 14 <= r < 16.6 and .2 < q < .8:                                  # runes, repeated eight times
            cell = (math.floor((q - .2) * 12), math.floor((r - 14) * 1.6))
            return pick(GLOW, 2 + (h("rune", *cell) > .8)) if h("rn", *cell) > .42 else CLEAR
        return CLEAR
    return paint


def wisp(seed, height):
    def paint(f, p, u, v, w, hh):
        reach = height * (.25 + .75 * h(seed, u // 2)) * (.55 + .45 * math.sin(math.pi * (u + .5) / w))
        if p[1] > reach:
            return CLEAR
        return pick(GLOW, 3.4 - 3 * p[1] / reach)
    return paint


def streak(axis, length, start):
    """Speed trail: solid at the sword, torn into strips at the end."""
    def paint(f, p, *_):
        d = (start - p[2]) / length
        off = abs(p[axis] - (WY if axis == 1 else 0))
        strip = math.floor((p[axis] + 40) * 2)
        if off > 2.6 * (1 - d) ** .6 or d > .35 + .65 * h("st", axis, strip):
            return CLEAR
        return pick(GLOW, 4.3 - off * .7 - d * 2.6)
    return paint


# ---------------------------------------------------------------- rig
CHUNKS = []                     # (bone, parent, rest centre, kind)


def chunk(parent, name, lo, hi, paint, skip=(), kind="body", lit=True):
    """One breakable piece: a painted shell around a glowing core that shows when neighbours leave."""
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    M.bone(name, c, parent)
    M.cube(name, name, lo, hi, paint, skip=skip)
    if lit:
        M.cube(name, name + "_core", [a + .12 for a in lo], [b - .12 for b in hi], core, glow=True)
    CHUNKS.append((name, parent, c, kind))
    return name


def split(parent, prefix, xs, ys, zs, paint):
    """Cut a box into chunks. Faces between two chunks are left open so the core shines through."""
    out = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            for k in range(len(zs) - 1):
                skip = [n for n, hidden in (("west", i), ("east", i < len(xs) - 2), ("down", j), ("up", j < len(ys) - 2),
                                            ("north", k), ("south", k < len(zs) - 2)) if hidden]
                out[i, j, k] = chunk(parent, f"{prefix}_{i}{j}{k}", (xs[i], ys[j], zs[k]), (xs[i + 1], ys[j + 1], zs[k + 1]), paint, skip)
    return out


M.bone("body", (0, 12, 0))
M.bone("chest", (0, 16, -2), "body")
M.bone("head", (0, 24, 0), "chest")
split("body", "pelvis", (-4, -1, 1, 4), (12, 16), (-2, 2), torso)
ribs = split("chest", "rib", (-4, -2, 0, 2, 4), (16, 18.5, 21, 24), (-2, 2), torso)
skull = split("head", "skull", (-4, 0, 4), (24, 28, 32), (-4, 0, 4), head)
for i, sx in ((0, -1), (1, 1)):
    for k in (0, 1):
        x0, x1 = sorted((0, sx * 4.5))
        z0, z1 = (-4.5, 0) if k == 0 else (0, 4.5)
        inner = ("east" if i == 0 else "west", "south" if k == 0 else "north", "down")
        M.cube(skull[i, 1, k], "hair_top", (x0, 28, z0), (x1, 32.5, z1), fringe(29.2 if k == 0 else 28), skip=inner)
        if k:
            M.cube(skull[i, 0, k], "hair_back", (x0, 24.5, 1), (x1, 28, z1), fringe(24.4), skip=(inner[0], "north", "up"))
tuft = lambda f, p, u, v, w, hh: CLEAR if v > hh * (.35 + .65 * h("tf", u // 2)) else hair(f, p)
tuft_up = lambda f, p, u, v, w, hh: CLEAR if v < hh * .7 * h("tu", u // 2) else hair(f, p)
M.cube(skull[0, 0, 1], "hair_tail", (-3.5, 21.5, 4.4), (0, 25.5, 4.4), tuft)
M.cube(skull[1, 0, 1], "hair_tail", (0, 21.5, 4.4), (3.5, 25.5, 4.4), tuft)
M.cube(skull[1, 1, 0], "cowlick", (0, 32, -3), (4, 34.5, -3), tuft_up, rot=("x", 45), origin=(2, 32.2, -3))
M.cube(skull[0, 1, 1], "cowlick", (-4, 32, 1), (0, 34.5, 1), tuft_up, rot=("x", 22.5), origin=(-2, 32.2, 1))

for side, sx in (("right", 1), ("left", -1)):
    X = lambda a, b: sorted((sx * a, sx * b))
    xs_arm, xs_leg = [sorted((sx * 4, sx * 6, sx * 8)), sorted((0, sx * 2, sx * 4))]
    M.bone(f"{side}_arm", (sx * 5, 22, 0), "chest")
    M.bone(f"{side}_forearm", (sx * 6, 18, 2), f"{side}_arm")
    M.bone(f"{side}_leg", (sx * 2, 12, 0), "body")
    M.bone(f"{side}_shin", (sx * 2, 6, -2), f"{side}_leg")
    upper = split(f"{side}_arm", f"{side}_arm", xs_arm, (18, 21, 24), (-2, 2), arm)
    split(f"{side}_forearm", f"{side}_forearm", xs_arm, (12, 15, 18), (-2, 2), arm)
    split(f"{side}_leg", f"{side}_leg", xs_leg, (6, 9, 12), (-2, 2), leg)
    low = split(f"{side}_shin", f"{side}_shin", xs_leg, (0, 3, 6), (-2, 2), leg)
    for i in (0, 1):
        x0, x1 = xs_leg[i] - .4 * (i == 0), xs_leg[i + 1] + .4 * (i == 1)
        M.cube(low[i, 1, 0], "boot_cuff", (x0, 4.5, -2.4), (x1, 6, 2.4), flat(BOOT, 2.8), skip=("east",) if i == 0 else ("west",))
    if side == "left":                                              # one shoulder guard breaks the symmetry
        M.cube(upper[0, 1, 0], "pauldron", (-9, 21.5, -2.6), (-6, 24.8, 2.6),
               lambda f, p, *_: pick(GOLD, 2.6) if p[1] < 22 or (f == "up" and p[0] < -8.5) else tone(BOOT, 2.2, f, p, "pd"), skip=("east",))
        M.cube(upper[1, 1, 0], "pauldron", (-6, 22, -2.4), (-4.2, 24.6, 2.4), flat(BOOT, 1.8), skip=("west",))

# Scarf: a collar on the ribs and a two-part tail that trails.
for i, (a, b) in enumerate(((-3.2, 0), (0, 3.2))):
    M.cube(ribs[1 + i, 2, 0], "scarf", (a, 22.8, -2.8), (b, 25, 2.8), flat(SCARF, 2.2, "sc"), skip=("east",) if i == 0 else ("west",))
M.bone("scarf_1", (2, 23.5, 2.6), "chest")
M.bone("scarf_2", (2, 17.5, 2.9), "scarf_1")
cloth = lambda f, p, *_: pick(SCARF, 1 if p[1] % 3 < .5 else 2 + (math.floor(p[0] * 2) % 3 == 0))
torn = lambda f, p, u, v, w, hh: CLEAR if v > hh * (.55 + .45 * h("torn", u // 2)) else cloth(f, p)
chunk("scarf_1", "scarf_a", (.5, 17.5, 2.6), (3.5, 24, 3.1), cloth, lit=False)
chunk("scarf_2", "scarf_b", (.5, 11, 2.85), (3.5, 17.8, 2.85), torn, lit=False)

# ---------------------------------------------------------------- sword: rests embedded, points south, blade broad in Y
M.bone("sword", (0, WY, 0), "chest", rot=(-6, 0, 0))   # a little flatter than the chest
M.bone("sword_roll", (0, WY, 0), "sword")
S = lambda x, y, z: (x, WY + y, GUARD + z)


def steel(f, p, *_):
    y, z = p[1] - WY, p[2] - GUARD
    if f in ("east", "west"):
        if abs(y) < .5:                                            # rune channel
            return pick(STEEL, 0)
        glint = math.floor(z - y * 1.5) % 9
        return pick(STEEL, (3 if y > 0 else 2) + (1 if glint in (0, 1) else 0))
    return pick(STEEL, 3)


def gold(f, p, u, v, w, hh):
    edge = min(u, v, w - 1 - u, hh - 1 - v) == 0
    return pick(GOLD, (3.4 if edge else 2) + (.8 if f == "up" else -1 if f == "down" else 0))


def rune(f, p, *_):
    z = math.floor((p[2] - GUARD) * 2)
    return CLEAR if h("gl", z // 2, math.floor(p[1] * 2)) < .3 else pick(GLOW, 3)


white = lambda f, p, *_: pick(GLOW, 4 if h("e", math.floor(p[2])) > .35 else 3)


def piece(name, z):
    M.bone(name, S(0, 0, z), "sword_roll")
    CHUNKS.append((name, "sword_roll", S(0, 0, z), "sword"))


def sbar(bone, name, x, y0, y1, z0, z1, paint, rot=None, origin=None, glow=False):
    M.cube(bone, name, S(-x, y0, z0), S(x, y1, z1), paint, rot=rot, origin=S(*origin) if origin else None, glow=glow)


# leaf-shaped blade: (start, end, half width)
for n, (a, b, wd) in enumerate(((1, 5, 1.5), (5, 9, 2.6), (9, 14, 2.1), (14, 19, 1.8), (19, 23, 2.2)), 1):
    bone = f"blade_{n}"
    piece(bone, (a + b) / 2)
    sbar(bone, "steel", .6, -wd + .7, wd - .7, a, b, steel)
    sbar(bone, "bevel", .4, -wd + .3, wd - .3, a, b, steel)
    sbar(bone, "edge", .2, -wd, wd, a + .02 * n, b, white, glow=True)
    for x in (-.63, .63):
        M.cube(bone, "runes", S(x, -.5, a), S(x, .5, b), rune, glow=True)
for sg in (1, -1):                                                 # barbs at the flare
    o = (0, sg * 2.2, 8.6)
    y0, y1 = sorted((sg * 2.0, sg * 5))
    sbar("blade_2", "barb", .35, y0, y1, 7.4, 8.8, steel, ("x", -45 * sg), o)
    y0, y1 = sorted((sg * 2.2, sg * 5.6))
    sbar("blade_2", "barb_edge", .18, y0, y1, 7.1, 8.0, white, ("x", -45 * sg), o, True)
piece("blade_6", 25)
sbar("blade_6", "tip_core", .55, -1.1, 1.1, 22.9, 24.4, steel)
sbar("blade_6", "tip_core", .4, -.7, .7, 24.4, 26, steel)
for sg in (1, -1):
    y0, y1 = sorted((sg * .3, sg * 1.1))
    sbar("blade_6", "tip_edge", .2, y0, y1, 22.8, 28.3, white, ("x", 22.5 * sg), (0, sg * 1.1, 25.55), True)

piece("guard", 0)
sbar("guard", "boss", 1.4, -2, 2, -1.2, 1.6, gold)
sbar("guard", "boss_x", 1.15, -1.7, 1.7, -1.7, 1.7, gold, ("x", 45), (0, 0, .2))
sbar("guard", "gem", 1.8, -.8, .8, -.6, 1, white, ("x", 45), (0, 0, .2), True)
for sg, nm in ((1, "wing_top"), (-1, "wing_low")):
    piece(nm, 1)
    bar = lambda n, x, a, b, z0, z1, ang, o, paint=gold, glow=False: sbar(nm, n, x, *sorted((sg * a, sg * b)), z0, z1, paint, ("x", ang * sg), (0, sg * o[0], o[1]), glow)
    bar("arm", .85, 1.4, 6.2, -.9, .9, 22.5, (1.5, 0))
    bar("feather_1", .6, 5.4, 10.6, .9, 2.4, 45, (5.8, 1.7))
    bar("feather_2", .45, 4.0, 7.4, 2.0, 3.2, 45, (4.0, 1.4))
    bar("spur", .5, 5.2, 7.8, .5, 1.7, -22.5, (5.6, 1.4))
    bar("jewel", 1.05, 5.0, 6.2, 1.1, 2.3, 45, (5.6, 1.7), white, True)
piece("grip", -5)
sbar("grip", "grip", .7, -.8, .8, -8.4, -1,
     lambda f, p, *_: pick(GRIP, [0, 2, 1][math.floor((p[2] + (p[1] if f in ("east", "west") else p[0])) * 2) % 3]))
for z in (-1.7, -5, -8.4):
    sbar("grip", "band", .95, -1.05, 1.05, z - .4, z + .4, gold)
piece("pommel", -10)
sbar("pommel", "pommel", .8, -1.4, 1.4, -11.4, -8.6, gold, ("x", 45), (0, 0, -10))
sbar("pommel", "pommel_gem", 1.1, -.7, .7, -10.7, -9.3, white, ("x", 45), (0, 0, -10), True)
sbar("pommel", "spike", .4, -.4, .4, -12.6, -11, gold)

TAIL = GUARD - 9
M.bone("trail", (0, WY, TAIL + 8), "sword_roll")
M.cube("trail", "trail", (0, WY - 3, TAIL - 36), (0, WY + 3, TAIL + 8), streak(1, 44, TAIL + 8), glow=True)
M.cube("trail", "trail", (-3, WY, TAIL - 36), (3, WY, TAIL + 8), streak(0, 44, TAIL + 8), glow=True)

# ---------------------------------------------------------------- effects on the chest
for nm, z, paint, r in (("wound_front", -2.12, cracks, 4), ("wound_back", 2.12, cracks, 4),
                        ("shock_a", -3.2, ring(5, 9, 22), 9), ("shock_b", 3.4, ring(11.5, 14, 30, .25, "q"), 14),
                        ("leak_front", -2.7, rays(11, 10, .8, "lf"), 10), ("leak_back", 2.7, rays(9, 8, .8, "lb"), 8)):
    M.bone(nm, (0, WY, z), "chest")
    M.cube(nm, nm, (-r, WY - r, z), (r, WY + r, z), paint, glow=True)
M.bone("star", (0, WY, 0), "chest")
M.cube("star", "star", (-13, WY - 13, -2.4), (13, WY + 13, -2.4), rays(14, 13, 1.5, "s1"), glow=True)
M.cube("star", "star", (.0, WY - 13, -13), (.0, WY + 13, 13), rays(12, 13, 1.4, "s2", "yz"), glow=True)
M.cube("star", "star", (-13, WY, -13), (13, WY, 13), rays(12, 13, 1.4, "s3", "xz"), glow=True)


def jet(axis):
    def paint(f, p, *_):
        off, z = p[axis] - (WY if axis == 1 else 0), (p[2] - 1.5) / 20
        lane = math.floor(off)
        if abs(off) > .8 + z * 7 or z > .4 + .6 * h("j", axis, lane) or (h("jg", lane) < .3 and z > .3):
            return CLEAR
        return pick(GLOW, 4.4 - z * 4)
    return paint


M.bone("jet", (0, WY, 1.5), "chest")
M.cube("jet", "jet", (0, WY - 7, 1.5), (0, WY + 7, 21.5), jet(1), glow=True)
M.cube("jet", "jet", (-7, WY, 1.5), (7, WY, 21.5), jet(0), glow=True)

# ---------------------------------------------------------------- effects on the ground, and motes
M.bone("circle_outer", (0, .1, 0))
M.cube("circle_outer", "circle", (-17, .1, -17), (17, .1, 17), magic_circle(False), glow=True, skip=("down",))
M.bone("circle_inner", (0, .2, 0))
M.cube("circle_inner", "circle", (-9, .2, -9), (9, .2, 9), magic_circle(True), glow=True, skip=("down",))
for g in (0, 1):
    nm = f"wisps_{g + 1}"
    M.bone(nm, (0, 0, 0))
    for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        c, tall = (sx * 14.4, 0, sz * 14.4), 8 - 2 * g
        lo = (c[0] - 5 * abs(sz), 0, c[2] - 5 * abs(sx))
        hi = (c[0] + 5 * abs(sz), tall, c[2] + 5 * abs(sx))
        M.cube(nm, "wisp", lo, hi, wisp((g, sx, sz), tall), rot=("y", 45) if g else None, origin=(0, 0, 0), glow=True)
MOTES = 26
for i in range(MOTES):
    r = .35 + .25 * h("ms", i)
    M.bone(f"mote_{i:02d}", (0, 0, 0))
    M.cube(f"mote_{i:02d}", "mote", (-r, -r, -r), (r, r, r), lambda f, p, *_, i=i: pick(GLOW, 2 + i % 3), glow=True,
           rot=("x", 45) if i % 2 else None)

# ---------------------------------------------------------------- poses: rotation per bone, `at` = body offset
def poses(**table):
    return table


LIE = poses(at=(0, -9.4, -4), body=(90, 14, 0), chest=(-14, 0, 0), head=(-32, 0, 6), right_arm=(10, 0, 48), right_forearm=(4, 0, 0),
            left_arm=(10, 0, -20), left_forearm=(3, 0, 0), right_leg=(35, 0, 5), right_shin=(-72, 0, 0), left_leg=(0, 0, -9), left_shin=(0, 0, 0),
            scarf_1=(12, 0, 36), scarf_2=(3, 0, 24))
LIFT = poses(at=(0, -4, -2), body=(82, 15, 0), chest=(14, 0, 0), head=(16, -6, 8), right_arm=(-44, 0, 30), right_forearm=(6, 0, 0),
             left_arm=(-50, 0, -20), left_forearm=(4, 0, 0), right_leg=(-12, 0, 5), right_shin=(-14, 0, 0), left_leg=(-20, 0, -6), left_shin=(-4, 0, 0),
             scarf_1=(-40, 0, 8), scarf_2=(-20, 0, 4))
RISE = poses(at=(0, 6, 0), body=(46, 17, 2), chest=(24, 0, 0), head=(34, -14, 6), right_arm=(-74, 0, 40), right_forearm=(10, 0, 0),
             left_arm=(-80, 0, -36), left_forearm=(8, 0, 0), right_leg=(-34, 0, 5), right_shin=(-36, 0, 0), left_leg=(-46, 0, -5), left_shin=(-18, 0, 0),
             scarf_1=(-70, 0, 0), scarf_2=(-14, 0, 0))
FLOAT = poses(at=(0, 9.5, 0), body=(22, 18, 3), chest=(24, 0, 0), head=(24, -34, 8), right_arm=(-62, 0, 58), right_forearm=(12, 0, 0),
              left_arm=(-66, 0, -56), left_forearm=(10, 0, 0), right_leg=(-10, 0, 7), right_shin=(-26, 0, 0), left_leg=(-28, 0, -6), left_shin=(-6, 0, 0),
              scarf_1=(-50, 0, 0), scarf_2=(-10, 0, 0))
HOLD = {**FLOAT, "at": (0, 10.5, 0), "head": (28, -36, 8), "right_arm": (-66, 0, 64), "left_arm": (-70, 0, -62), "right_shin": (-30, 0, 0)}
# The blow throws the chest back along the blade; head and limbs whip forward.
RECOIL = poses(at=(2, 8.4, 6.5), body=(6, 18, 3), chest=(36, 0, 0), head=(-10, -14, 4), right_arm=(14, 0, 52), right_forearm=(28, 0, 0),
               left_arm=(4, 0, -50), left_forearm=(32, 0, 0), right_leg=(38, 0, 9), right_shin=(-14, 0, 0), left_leg=(24, 0, -8), left_shin=(-4, 0, 0),
               scarf_1=(-8, 0, 0), scarf_2=(20, 0, 0))
PINNED = poses(at=(1, 9.4, 3.2), body=(18, 18, 3), chest=(28, 0, 0), head=(24, -38, 10), right_arm=(-60, 0, 56), right_forearm=(12, 0, 0),
               left_arm=(-68, 0, -54), left_forearm=(14, 0, 0), right_leg=(2, 0, 7), right_shin=(-34, 0, 0), left_leg=(-20, 0, -6), left_shin=(-8, 0, 0),
               scarf_1=(-46, 0, 0), scarf_2=(-12, 0, 0))
DRIFT = {**PINNED, "at": (1, 12, 3.2), "head": (28, -40, 10), "right_arm": (-64, 0, 62), "left_arm": (-72, 0, -60), "left_leg": (-24, 0, -8)}
creep = lambda a, b, k: {n: tuple(x + (y - x) * k for x, y in zip(a[n], b[n])) for n in a}
LAG = {"head": .06, "right_arm": .06, "left_arm": .09, "right_forearm": .12, "left_forearm": .15, "right_leg": .06, "left_leg": .1,
       "right_shin": .12, "left_shin": .16, "scarf_1": .12, "scarf_2": .18}

kill, idle = {}, {}


def key(track, bone, channel, *keys):
    track.setdefault(bone, {}).setdefault(channel, []).extend(keys)


for bone in LIE:
    lag = LAG.get(bone, 0)
    target, channel = ("body", "position") if bone == "at" else (bone, "rotation")
    late = bone in LAG
    key(kill, target, channel, (0, LIE[bone], "linear"), (.15 + lag, LIE[bone], "linear"), (.48 + lag, LIFT[bone]), (.82 + lag, RISE[bone]), (1.2 + lag, FLOAT[bone]),
        (1.65, HOLD[bone], "linear"), (HIT, HOLD[bone], "linear"), (HIT + .05, creep(HOLD, RECOIL, .55 if late else .9)[bone], "linear"),
        (HIT + .1, RECOIL[bone], "linear"), (HIT + .25, creep(RECOIL, PINNED, .06)[bone], "linear"),
        (2.45 + lag * .8, PINNED[bone]), (3.4, DRIFT[bone]), (KILL, DRIFT[bone]))
    amp = {"at": (0, .7, 0), "body": (1, 0, 0), "chest": (1.4, 0, 0), "head": (3, 0, 1), "scarf_1": (6, 0, 2), "scarf_2": (10, 0, 3)}.get(bone, (3.5, 0, 1.5))
    key(idle, target, channel, *wave(IDLE, amp, .12 + lag * 1.6, PINNED[bone], n=8))


# ---------------------------------------------------------------- forward kinematics, to send fragments upwards in world space
def turn(r):
    x, y, z = (math.radians(a) for a in r)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


PARENT = {"chest": "body", "head": "chest", "scarf_1": "chest", "scarf_2": "scarf_1", "sword": "chest", "sword_roll": "sword"}
for side in ("right", "left"):
    PARENT |= {f"{side}_arm": "chest", f"{side}_forearm": f"{side}_arm", f"{side}_leg": "body", f"{side}_shin": f"{side}_leg"}


def world(bone, pose):
    """Matrix and offset that carry a resting point into the pose."""
    o = np.array(M.bones[bone]["origin"], float)
    r = turn(pose.get(bone, M.bones[bone]["rotation"]))
    t = o - r @ o + (np.array(pose["at"]) if bone == "body" else 0)
    if bone in PARENT:
        pr, pt = world(PARENT[bone], pose)
        return pr @ r, pr @ t + pt
    return r, t


chest_r, chest_t = world("chest", DRIFT)
WOUND = chest_r @ np.array([0, WY, 0]) + chest_t


# ---------------------------------------------------------------- dissolve: from the wound outward
def dissolve(name, parent, centre, kind):
    r, t = world(parent, DRIFT)
    at = r @ np.array(centre) + t
    away = at - WOUND
    d = np.linalg.norm(np.array(centre) - (0, WY, 0))
    t0 = 2.12 + (1.28 * d / 21 if kind == "body" else .15 + .95 * d / 26) + .12 * h("t", name)
    life = .75 + .2 * h("l", name)
    out = away / (np.linalg.norm(away) + 1e-6) * (4 + 4 * h("o", name))
    up = np.array([0, 10 + 9 * h("u", name), 0])
    swirl = np.array([-away[2], 0, away[0]]) * .45
    local = lambda k_out, k_up, k_sw: tuple(r.T @ (out * k_out + up * k_up + swirl * k_sw))
    spin = np.array([h(name, a) - .5 for a in "xyz"]) * 520
    key(kill, name, "position", (t0, (0, 0, 0)), (t0 + .14, local(.45, .03, .02)), (t0 + life * .55, local(.9, .38, .4)), (t0 + life, local(1.1, 1, 1)))
    key(kill, name, "rotation", (t0, (0, 0, 0)), (t0 + .14, tuple(spin * .06)), (t0 + life * .55, tuple(spin * .45)), (t0 + life, tuple(spin)))
    key(kill, name, "scale", (t0, (1, 1, 1), "linear"), (t0 + .14, (.96,) * 3, "linear"), (t0 + life * .55, (.78,) * 3, "linear"), (t0 + life, (0, 0, 0), "linear"))


for c in CHUNKS:
    dissolve(*c)

# ---------------------------------------------------------------- sword flight, in chest space: a straight line into the wound
L = "linear"
P = lambda d, lift=0: (0, lift + d * math.sin(math.radians(6)), d * math.cos(math.radians(6)))     # distance along the blade axis
key(kill, "sword", "position", (1.2, P(-37, 3), L), (1.45, P(-35, .6)), (1.6, P(-37)), (1.75, P(-41), L),
    (1.8, P(-30), L), (1.85, P(-13), L), (HIT, P(1), L), (HIT + .05, P(1.4), L), (HIT + .25, P(1), L), (2.4, (0, 0, 0), L))
key(kill, "sword", "rotation", (1.2, (-14, 0, 0)), (1.45, (3, 0, 0)), (1.6, (0, 0, 0), L), (HIT, (0, 0, 0), L))
key(kill, "sword", "scale", (0, (0, 0, 0), "step"), (1.2, (0, 0, .1), L), (1.3, (1.1, 1.1, 1.1), L), (1.4, (1, 1, 1), L))
key(kill, "sword_roll", "rotation", (1.2, (0, 0, -270)), (1.45, (0, 0, -40)), (1.6, (0, 0, 0), L))
key(kill, "trail", "scale", (0, (0, 0, 0), L), (1.7, (0, 0, 0), L), (1.75, (.6, .6, .1), L), (1.8, (1.1, 1.1, .6), L), (1.85, (1.3, 1.3, 1), L),
    (HIT, (1.2, 1.2, 1), L), (HIT + .1, (.7, .7, .8), L), (HIT + .3, (0, 0, .2), L))


def pulse(bone, *keys, tail=True):
    """Hidden outside the given (time, scale) keys."""
    v = lambda s: s if isinstance(s, tuple) else (s,) * 3
    key(kill, bone, "scale", (0, (0, 0, 0), "step"), *((t, v(s), L) for t, s in keys))


pulse("star", (1.25, 0), (1.5, .16), (1.6, .1), (1.72, .24), (HIT - .05, .14), (HIT, 1.25), (HIT + .1, 1), (HIT + .2, .55), (HIT + .3, 0))
key(kill, "star", "rotation", (HIT, (0, 0, 0), L), (HIT + .3, (0, 0, 24), L))
pulse("jet", (HIT - .05, 0), (HIT, (.7, .7, .5)), (HIT + .05, (1, 1, 1.15)), (HIT + .2, (.8, .8, 1.2)), (HIT + .4, (0, 0, 1.25)))
pulse("shock_a", (HIT - .05, 0), (HIT, .5), (HIT + .05, 1.15), (HIT + .15, 1.7), (HIT + .25, 0))
pulse("shock_b", (HIT + .05, 0), (HIT + .1, .7), (HIT + .25, 1.35), (HIT + .5, 1.75), (HIT + .6, 0))
key(kill, "shock_b", "rotation", (HIT, (0, 0, 0), L), (HIT + .6, (0, 0, 40), L))
for nm in ("wound_front", "wound_back"):
    pulse(nm, (HIT - .05, 0), (HIT, .5), (HIT + .1, 1), (2.45, 1), (2.6, 0))
for nm, sg in (("leak_front", 1), ("leak_back", -1)):
    pulse(nm, (HIT + .1, 0), (HIT + .25, .7), (2.35, 1), (2.6, 1.35), (2.9, .9), (3.15, 0))
    key(kill, nm, "rotation", (HIT, (0, 0, 0), L), (3.15, (0, 0, 70 * sg), L))
    key(idle, nm, "scale", *wave(IDLE, (.12,) * 3, .2 if sg > 0 else .6, (.92,) * 3, cycles=2))
    key(idle, nm, "rotation", *wave(IDLE, (0, 0, 9 * sg), 0))

for nm, sg in (("circle_outer", 1), ("circle_inner", -1)):
    late = .1 * (sg < 0)
    pulse(nm, (.02 + late, 0), (.3 + late, 1.08), (.42 + late, 1), (HIT, 1), (HIT + .1, 1.18), (HIT + .3, 1), (3.5, 1), (4.0 + late, .55), (4.3 + late, 0))
    key(kill, nm, "rotation", (0, (0, -60 * sg, 0), L), (1.2, (0, 0, 0), L), (KILL, (0, 80 * sg, 0), L))
    key(idle, nm, "rotation", (0, (0, 0, 0), L), (IDLE, (0, 45 * sg, 0), L))
for g in (1, 2):
    nm, o = f"wisps_{g}", .12 * (g - 1)
    pulse(nm, (.15 + o, (1, 0, 1)), (.45 + o, (1, 1.1, 1)), (.7 + o, (1, .6, 1)), (.95 + o, (1, 1, 1)), (1.4 + o, (1, .35, 1)), (HIT, (1, .3, 1)),
          (HIT + .1, (1.1, 1.3, 1.1)), (2.4 + o, (1, .5, 1)), (3 + o, (1, .9, 1)), (3.6 + o, (1, .6, 1)), (4.1 + o, (1, 0, 1)))
    key(kill, nm, "rotation", (0, (0, 0, 0), L), (KILL, (0, 90, 0), L))
    key(idle, nm, "scale", *wave(IDLE, (0, .2, 0), .5 * (g - 1), (1, .5, 1), cycles=2))
    key(idle, nm, "rotation", (0, (0, 0, 0), L), (IDLE, (0, 45, 0), L))

# ---------------------------------------------------------------- motes: rise, gather, burst, then float away
hold_r, hold_t = world("chest", HOLD)
AIM = hold_r @ np.array([0, WY, -2]) + hold_t
pin_r, pin_t = world("chest", PINNED)
LEAK = pin_r @ np.array([0, WY, -2]) + pin_t
for i in range(MOTES):
    nm, a = f"mote_{i:02d}", math.tau * i * .382
    ring_at = lambda r, y, b: np.array([math.cos(b) * r, y, math.sin(b) * r])
    pos, size = [], []

    def flight(t0, t1, pts, sizes):
        n = len(pts) - 1
        for j, (q, z) in enumerate(zip(pts, sizes)):
            t = t0 + (t1 - t0) * j / n
            pos.append((t, tuple(q), "step" if j == n else L))
            size.append((t, (z,) * 3, "step" if j == n else L))

    s0 = .1 + .55 * h("a", i)
    start = ring_at(8 + 6 * h("r", i), .5, a)
    side = ring_at(12 + 4 * h("r2", i), 14 + 14 * h("y", i), a + .7)
    flight(s0, min(s0 + 1, 1.5), [start, (start + side) / 2 + ring_at(1.5, 0, a + 1), side, side * .45 + AIM * .55, AIM], [0, 1.2, 1.3, 1, 0])
    b = np.array([h("bx", i) - .5, h("by", i) - .3, h("bz", i) - .2])
    b = b / np.linalg.norm(b) * (15 + 12 * h("bl", i))
    flight(HIT, HIT + .5 + .2 * h("bt", i), [AIM, AIM + b * .7, AIM + b * .95, AIM + b + (0, -2, 0)], [.9, 1.4, 1, 0])
    t0 = 2.35 + 1.25 * h("d", i)
    base = WOUND + ring_at(3 + 7 * h("dr", i), -12 + 16 * h("dy", i), a)
    flight(t0, min(t0 + .95, 4.5), [base, base + ring_at(2, 6, a + 1), base + ring_at(3.5, 13, a + 2), base + ring_at(3, 21, a + 3)], [0, 1.5, 1.1, 0])
    key(kill, nm, "position", *pos)
    key(kill, nm, "scale", (0, (0, 0, 0), "step"), *size)
    if i < 12:                                                     # idle: light seeps out of the wound and climbs
        for j in range(25):
            u = (j / 24 + i / 12) % 1
            p = LEAK + ring_at(1 + 8 * u ** .7, 13 * u ** 1.4, a + u * 1.6)
            mode = "step" if u > .95 and j < 24 else L
            z = 1.4 * math.sin(math.pi * min(1, u * 1.05)) ** .7 if u else 0
            key(idle, nm, "position", (IDLE * j / 24, tuple(p), mode))
            key(idle, nm, "scale", (IDLE * j / 24, (max(0, z),) * 3, mode))
    else:
        key(idle, nm, "scale", (0, (0, 0, 0), L))
for nm in ("trail", "star", "jet", "shock_a", "shock_b"):
    key(idle, nm, "scale", (0, (0, 0, 0), L))

# Nothing remains on the last frame.
key(kill, "body", "scale", (0, (1, 1, 1), "step"), (KILL - .05, (0, 0, 0), L))
for track in kill.values():
    if "scale" in track:
        end = track["scale"][-1]
        if end[0] < KILL:
            track["scale"].append((KILL, (0, 0, 0), L))

M.clip("kill", KILL, "once", kill)
M.clip("idle", IDLE, "loop", idle)
M.save(str(HERE.parent / "models" / "kill_effect_sword.bbmodel"))

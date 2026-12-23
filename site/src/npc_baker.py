"""Bear baker: kneads, throws the dough, looks after it, catches it. Run `python3 -B npc_baker.py`."""
import math

from npc_base import *

FUR = ramp("4a2a22", "693c2a", "8a5434", "ab7043", "cb945e")
MUZZLE = ramp("9a6a44", "c0905f", "deb582", "f0d2a4", "fbe8c8")
LINEN = ramp("7f7396", "a99eb6", "cbc1c8", "e2d9d3", "f1eae0")
SHIRT = ramp("27505c", "33707a", "45949a", "6cb5b0", "a0d6c6")
DOUGH = ramp("b98a5c", "d9b283", "efd3a6", "f9e6c4", "fff6e2")
CRUST = ramp("7a3a1c", "a4561f", "cb7c2c", "e8a548", "f8cf80")

v = Villager("npc_baker", hip=7, waist=13, shoulder=(8.2, 21.5, -.5), neck=(0, 24, -.5), leg=(4.6, 4.2), arm=(5, 4.6),
             reach=(7, 7), stance=3.8, sleeve=cloth(SHIRT, "sl", 2.2), trouser=cloth(FUR, "tr", 1.6),
             palm=paw(FUR, MUZZLE),
             foot=lambda m, b, x, z, d: m.cube(b, "foot", (x - 2.4, 0, z - 4), (x + 2.4, 2.4, z + 2.4), soft(FUR, 1.8)))
m = v.m

# ---------------------------------------------------------------- body
m.bevel("body", "belly", (-8, 6, -6.4), (8, 17.4, 5.6), 2.8, cloth(SHIRT, "belly", 2.2))
m.bevel("chest", "chest", (-7, 16, -5.6), (7, 24, 4.6), 2.4, cloth(SHIRT, "chest", 2.4))
def tail(f, p, u, v_, w, hh): return soft(FUR, 2.4)(f, p, u, v_, w, hh)
m.cube("body", "tail", (-1.8, 6.4, 5), (1.8, 9.8, 8), tail)

# apron: bib, skirt that swings, straps and a bow at the back
WHEAT = ["...g...", ".g.g.g.", ".gggg..", "..ggg..", ".g.g.g.", "..ggg..", "...g...", "...g..."]
bib = art(WHEAT, {"g": pick(GOLD, 2)}, cloth(LINEN, "bib", 3, .9), center=True)
m.cube("chest", "bib", (-4.6, 13.4, -6.7), (4.6, 22.6, -5.5), bib)
for d in (-1, 1): m.cube("chest", "strap", (d * 3.9 - .8, 22, -6.1), (d * 3.9 + .8, 24.6, 4.9), flat(LINEN, 2.4))
m.cube("body", "apron_band", (-8.3, 12.2, -6.8), (8.3, 14, 5.9), cloth(LINEN, "band", 2.4))
m.bone("apron", (0, 13, -6.7), "body")
m.cube("apron", "apron_front", (-6.4, 3.4, -7.2), (6.4, 13.2, -6.6), edged(cloth(LINEN, "ap", 3, .8), RED, 2, 1, ("bottom",)))
m.cube("apron", "pocket", (-3, 6, -7.7), (3, 9.6, -7.1), edged(cloth(LINEN, "po", 2.6), LINEN, 4, 1, ("top",)))
m.cube("apron", "towel", (3.6, 4.6, -7.9), (6, 11.8, -7.1), lambda f, p, u, v, w, hh: pick(RED, 2.6 if v % 5 < 2 else -9) if v % 5 < 2 else pick(LINEN, 3))
m.bone("bow", (0, 13, 6), "body")
def bow(f, p, u, v_, w, hh):
    x, y = abs(p[0]) / 5.5, (p[1] - 7.5) / 9
    loop = abs(y - .76) < .04 + .22 * math.sin(min(1, x * 1.1) * math.pi) and x < .92
    return pick(LINEN, 4 if y > .8 else 2.4) if loop or abs(x - .2 - .35 * (.75 - y)) < .12 and .02 < y < .72 else CLEAR
m.plane("bow", "bow", (-5.5, 7.5, 6.6), (5.5, 16.5, 6.6), bow)
m.cube("bow", "bow_knot", (-1, 12.4, 5.8), (1, 14.4, 7.2), flat(LINEN, 3))
m.cube("chest", "scarf", (-5.4, 22.6, -6), (5.4, 25, 4.4), cloth(RED, "sc", 2.4))
m.bone("scarf_end", (3, 23.4, -6), "chest")
m.cube("scarf_end", "scarf_end", (1.6, 19.4, -7.4), (4, 24, -6.5), edged(cloth(RED, "se", 2.6), CREAM, 3, 1, ("bottom",)), rot=("z", 22.5))

# ---------------------------------------------------------------- head
m.bevel("h_head", "skull", (-6.6, 23.6, -6.4), (6.6, 33.6, 5), 2.2, soft(FUR, 2.3, "sk"))
def snout(f, p, u, v_, w, hh):
    x = abs(u + .5 - w / 2)                     # a line down from the nose and a smile
    if f == "north" and (x < 1 and 3 <= v_ < 6 or 1 < x < 3 and v_ == 6 or 3 < x < 4 and v_ == 5): return pick(INK, 1)
    return soft(MUZZLE, 3)(f, p, u, v_, w, hh)
m.cube("h_head", "snout", (-3.2, 23.8, -9.4), (3.2, 28.6, -6), snout)
m.cube("h_head", "nose", (-1.7, 26.9, -10.1), (1.7, 29, -8.4), soft(INK, 1.6))
EYE = ["kkk", "wkk", "kkk", "kkk"]
FACE = ["kkk.............kkk", "wkk.............wkk", "kkk.............kkk", "kkk.............kkk", "...................", "bbbb...........bbbb", "bbbb...........bbbb"]
m.plane("h_head", "face", (-4.75, 26.6, -6.44), (4.75, 30.1, -6.44), art(FACE, {"k": pick(INK, 0), "w": pick(WHITE, 4), "b": pick(BLUSH, 1)}))
v.face(-6.46, (4, 29.1), lambda f, p, u, v_, w, hh: pick(INK, 1) if v_ == hh - 1 else pick(FUR, 1.8), brow=(2.8, 31.4, FUR[:1] * 5), mouth=(0, 24.9, 2.6, 2.2, -9.46), size=(1.5, 2))
for d, nm in SIDES:
    m.bone(f"ear_{nm}", (6 * d, 31.6, 0), "h_head")
    def ear(f, p, u, v_, w, hh): return pick(BLUSH, 1) if f == "north" and 1 < u < w - 2 and 1 < v_ < hh - 1 else soft(FUR, 2.6)(f, p, u, v_, w, hh)
    m.cube(f"ear_{nm}", "ear", (7.4 * d - 2.5, 30.6, -1.2), (7.4 * d + 2.5, 35.8, 1), ear, rot=("z", -22.5 * d))

    m.cube(f"fore_{nm}", "cuff", (8.2 * d - 2.7, 8.3, -3.2), (8.2 * d + 2.7, 10.5, 2.2), cloth(LINEN, "cuff", 2.8))
    m.plane("h_head", "cheek_fur", (min(6.4 * d, 8.8 * d), 24.4, -2), (max(6.4 * d, 8.8 * d), 30.4, -2),
            lambda f, p, u, v_, w, hh: pick(FUR, 2.6 - abs(p[0]) * .1) if abs(p[0]) < 8.8 - 1.5 * ((p[1] - 24.4) % 2) - .2 * (p[1] - 24.4) else CLEAR, rot=("y", 22.5 * d))

# hat: a band and a soft crown that lags
m.bone("hat", (0, 33, -.6), "h_head", rot=(0, 0, 6))
m.bevel("hat", "hat_band", (-5.2, 32.8, -5.6), (5.2, 37, 4.6), 1.8, edged(cloth(LINEN, "hb", 3, 1.6), LINEN, 1, 1, ("bottom",)))
m.bone("puff", (0, 36.6, -.6), "hat")
crown = cloth(LINEN, "puff", 3, .9)
m.bevel("puff", "crown", (-7.4, 36.6, -7.6), (7.4, 42.6, 6.6), 2.6, crown)
m.cube("puff", "crown_top", (-5.4, 42, -5.4), (4.6, 44.6, 4.4), crown, rot=("y", 22.5))
m.cube("puff", "crown_lump", (2.4, 40.4, -7), (8.6, 44, -.8), crown, rot=("z", -22.5))

# ---------------------------------------------------------------- table and goods
T = 12.4
m.bone("table", (0, 0, -13))
m.cube("table", "top", (-16, T - 2, -20), (16, T, -8.4), wood(WOOD, "top", 0, 3.9, 2.8), skip=())
m.cube("table", "apron_rail", (-14, T - 4, -18.6), (14, T - 1.8, -17.6), wood(DARKWOOD, "rail", 0, 3, 2), skip=("up",))
for d in (-1, 1):
    for z in (-17.6, -10.4):
        m.cube("table", "leg", (d * 13.4 - 1.4, 0, z - 1.4), (d * 13.4 + 1.4, T - 1.8, z + 1.4), wood(WOOD, f"l{d}{z}", 1, 4, 2), rot=("z", 0), skip=("up", "down"))
    m.cube("table", "side_rail", (d * 13.4 - .6, 3.4, -17), (d * 13.4 + .6, 5, -11), wood(DARKWOOD, "sr", 2, 3, 2))
m.cube("table", "flour_dust", (-8, T, -18.4), (8, T + .06, -9.4), lambda f, p, u, v_, w, hh: pick(LINEN, 4) if f == "up" and math.hypot(p[0] / 7.6, (p[2] + 13.8) / 4.2) < .82 + .3 * h("fd", u // 3, v_ // 2) else CLEAR, skip=VERT + ("down",))
def loaf(f, p, u, v_, w, hh):
    if f == "up": return pick(DOUGH, 2) if (u + v_) % 7 in (0, 1) and 0 < v_ < hh - 1 else pick(CRUST, 3)
    return pick(CRUST, 2.4 - 1.4 * v_ / hh)
m.cube("table", "basket", (8.4, T, -18), (15, T + 3, -10.4), lambda f, p, u, v_, w, hh: pick(STRAW, 3 if v_ == 0 else 1 + ((u // 2 + v_ // 2) % 2) * 1.4))
for i, (x, z, a, y) in enumerate(((10, -14.6, 0, 2.2), (12.8, -14, 22.5, 2.8), (11.4, -13.4, -45, 4))):
    m.cube("table", f"loaf_{i}", (x - 1.3, T + y, z - 3), (x + 1.3, T + y + 2.4, z + 3), loaf, rot=("y", a))
def sack(f, p, u, v_, w, hh):
    base = cloth(CREAM, "sack", 2.2)
    return art(WHEAT, {"g": pick(CRUST, 1)}, base, center=True)(f, p, u, v_, w, hh)
m.cube("table", "sack", (-15.4, T, -17.6), (-9.4, T + 6.6, -12), sack)
m.cube("table", "sack_neck", (-14.4, T + 6.4, -16.6), (-10.4, T + 8.2, -13), by_face(cloth(CREAM, "sn", 2.4, 2.4), up=flat(WHITE, 3)), rot=("y", 22.5))
m.bone("pin", (6.4, T + 1, -10.6))
m.cube("pin", "pin", (2.4, T, -11.6), (8, T + 2, -9.6), wood(STRAW, "pin", 0, 3, 3))
for a, b in ((.9, 2.4), (8, 9.5)): m.cube("pin", "pin_grip", (a, T + .5, -11.1), (b, T + 1.5, -10.1), flat(RED, 2))

# ---------------------------------------------------------------- dough and flour
D = (0, T, -13.6)
m.bone("dough", D)
def lump(f, p, u, v_, w, hh):
    x = 3 - 1.5 * v_ / hh if f in VERT else 3.4
    return pick(DOUGH, x + (.7 if h("du", f, u // 3, v_ // 2) > .82 else 0))
m.drum("dough", "dough", (D[0], D[2]), 4, T + .7, T + 3.1, lump)
m.drum("dough", "dough_core", (D[0], D[2]), 3.2, T, T + 4.2, lump)
for i in range(5):
    m.bone(f"fx_flour_{i + 1}", D)
    blob(m, f"fx_flour_{i + 1}", "flour", (D[0], T + 1, D[2]), 1.7, lambda f, p, u, v_, w, hh: pick(WHITE, 3.6 - 1.4 * v_ / hh))
m.bone("fx_splat", (0, 38, -1), "h_head")
def drip(f, p, u, v_, w, hh):
    if f in ("up", "down"): return pick(DOUGH, 3.4)
    if v_ > hh * (.45 + .55 * h("dr", f, u // 3)): return CLEAR
    return pick(DOUGH, 3.2 - 1.6 * v_ / hh)
m.cube("fx_splat", "splat", (-7.6, 27, -8), (7.6, 35, 6.4), drip, skip=("down",))
m.cube("fx_splat", "splat_top", (-4.4, 34.6, -5), (4.6, 36.6, 3.6), lump, rot=("y", 22.5))

# ================================================================ motion
UP, FWD, DOWN = (0, 1, 0), (0, 0, -1), (0, -1, 0)
FLAT = {"r": ((-1, .45, -.2), (0, -.35, -1)), "l": ((1, .45, -.2), (0, -.35, -1))}   # palm on the table
CUP = {"r": ((1, .45, 0), (-.3, .25, -1)), "l": ((-1, .45, 0), (.3, .25, -1))}      # palms up, thumbs outside
REST = {"r": ((7.4, T + 1.4, -9.6), *FLAT["r"]), "l": ((-7.4, T + 1.4, -9.6), *FLAT["l"])}


def lively(c, breath=2, blinks=(1.1,)):
    """Breath, blinks and everything soft. Call after the body motion and before `soft_parts`."""
    c.sway("chest", rot=(1.4, 0, 0), cycles=breath).sway("body", pos=(0, .16, 0), cycles=breath, phase=.1)
    c.blink(("lid_r", "lid_l"), *blinks)


def soft_parts(c):
    c.dangle("puff", (0, 44, -.6), 70, 6).dangle("apron", (0, 3.4, -7), 60, 6, limit=16).dangle("scarf_end", (3, 18, -7), 45, 5, limit=30)
    c.dangle("bow", (0, 7, 6.6), 50, 5, limit=25).dangle("ear_r", (6, 36, 0), 160, 10).dangle("ear_l", (-6, 36, 0), 160, 10)


def puff(c, i, t0, p0, p1, size=1.0, dur=.7):
    """One flour cloud: bursts, drifts, thins out."""
    b = f"fx_flour_{i}"
    c.pos(b, (0, tuple(a - q for a, q in zip(p0, D)), "hold"), (t0, tuple(a - q for a, q in zip(p0, D)), "hold"), (t0 + dur, tuple(a - q for a, q in zip(p1, D)), "out"), (c.length, tuple(a - q for a, q in zip(p0, D)), "hold"))
    c.scale(b, (0, 0), (t0, 0, "hold"), (t0 + .1, size, "out"), (t0 + dur, 0, "in"), (c.length, 0, "hold"))


# ---------------------------------------------------------------- idle: leans on the table, sniffs at the bread
c = v.clip("idle", 6.0, True)
c.pos("body", (0, (0, 0, 0)), (1.5, (.5, -.1, 0)), (3, (0, 0, 0)), (4.4, (-.5, -.1, 0)), (6, (0, 0, 0)))
c.bend("body", (0, (4, 0, 0)), (1.5, (4, -3, -1)), (4.4, (4, 3, 1)), (6, (4, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (2.2, (6, -4, 0)), (2.9, (12, -10, 0)), (3.6, (12, -10, 0)), (4.5, (6, 2, 0)), (6, (6, 0, 0)))
c.bend("h_head", (0, (-6, 0, 0)), (.9, (-6, 14, 2)), (1.8, (-6, 14, 2)), (2.7, (4, -24, -6)), (3.0, (0, -24, -6)), (3.2, (4, -24, -6)), (3.45, (0, -24, -6)), (3.7, (3, -24, -6)), (4.6, (-10, -4, 3)), (6, (-6, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (2.7, (0, .5, 0)), (3.7, (0, .5, 0)), (4.5, (0, -.3, 0)), (5.2, (0, 0, 0)), (6, (0, 0, 0)))
c.scale("mouth", (0, 0), (4.3, 0), (4.6, (1.2, .5, 1)), (5.2, (1.2, .5, 1)), (5.5, 0), (6, 0))
lively(c, 2, (.5, 2.1, 4.9)); v.stand(c)
for _, s in SIDES: c.reach(v.arms[s], (0, *REST[s]))
soft_parts(c)
c.hide("fx_splat", *[f"fx_flour_{i + 1}" for i in range(5)])
c.scale("dough", (0, 1), (3, (1.05, .92, 1.05)), (6, 1))
c.done()

# ---------------------------------------------------------------- knead
L = 8.0
c = v.clip("knead", L, True)
P1, P2, P3 = .5, 1.4, 2.3                       # three pushes, weight changes sides
c.bend("body", (0, (4, 0, 0)), (.2, (-1, 0, 0)), (P1, (9, -5, -2)), (.95, (0, 0, 0)), (P2, (9, 5, 2)), (1.85, (0, 0, 0)), (P3, (10, 0, 0)), (2.8, (2, 0, 0)), (3.2, (10, 0, 0)), (3.45, (-5, 0, 0)), (4.3, (-6, 0, 0)), (4.62, (0, 0, 0)), (4.8, (7, 0, 0)), (5.0, (-6, 0, 0)), (6.1, (-7, 0, 0)), (6.42, (-2, 0, 0)), (6.62, (11, 0, 0)), (7.0, (10, 0, 0)), (L, (4, 0, 0)))
c.pos("body", (0, (0, 0, 0)), (.2, (0, .3, .6)), (P1, (.7, -.7, -1)), (.95, (0, .2, .5)), (P2, (-.7, -.7, -1)), (1.85, (0, .2, .5)), (P3, (0, -.9, -1)), (2.8, (0, 0, 0)), (3.2, (0, -1.8, 0)), (3.45, (0, .5, 0)), (4.3, (0, .4, .4)), (4.62, (0, -.6, 0)), (4.8, (0, -1.8, 0)), (5.0, (0, .6, 0)), (6.1, (0, .5, .6)), (6.42, (0, -.2, 0)), (6.62, (0, -1.4, -1)), (7.0, (0, -.6, -.4)), (L, (0, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (.2, (0, 0, 0)), (P1 + .05, (11, -9, 0)), (.95, (2, 0, 0)), (P2 + .05, (11, 9, 0)), (1.85, (2, 0, 0)), (P3 + .05, (12, 0, 0)), (2.8, (6, 0, 0)), (3.2, (12, 0, 0)), (3.5, (-8, 0, 0)), (4.3, (-8, 0, 0)), (4.8, (8, 0, 0)), (5.05, (-9, 0, 0)), (6.1, (-9, 3, 0)), (6.4, (-4, 0, 0)), (6.66, (12, 0, 0)), (7.0, (12, 0, 0)), (L, (6, 0, 0)))
# eyes follow the dough: down, up after the throw, down again
c.bend("h_head", (0, (-4, 0, 0)), (P1 + .1, (-8, 6, 5)), (1.0, (6, 0, 0)), (P2 + .1, (-8, -6, -5)), (1.9, (6, 0, 0)), (P3 + .1, (-10, 0, 0)), (2.9, (8, 0, 0)), (3.25, (6, 0, 0)), (3.55, (-22, 0, 0)), (4.3, (-26, 0, 5)), (4.65, (-10, 0, 0)), (4.85, (-2, 0, 0)), (5.12, (-24, 0, 0)), (5.6, (-32, 0, -7)), (6.1, (-24, 0, -4)), (6.45, (-10, 0, 0)), (6.72, (-10, 0, 0)), (7.1, (0, 12, 6)), (7.6, (2, 12, 6)), (L, (-4, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (P1, (0, -.5, 0)), (.95, (0, 0, 0)), (P2, (0, -.5, 0)), (1.85, (0, 0, 0)), (P3, (0, -.6, 0)), (3.2, (0, -.4, 0)), (3.5, (0, .8, 0)), (4.7, (0, .2, 0)), (5.1, (0, 1, 0)), (6.3, (0, .8, 0)), (6.7, (0, -.5, 0)), (7.2, (0, .4, 0)), (L, (0, 0, 0)))
c.scale("mouth", (0, 0), (3.4, 0), (3.6, (1, .8, 1)), (4.6, (1, .5, 1)), (4.8, 0), (5.1, (1.2, 1, 1)), (6.3, (1.2, 1, 1)), (6.6, 0), (7.1, (1.4, .6, 1)), (7.6, (1.4, .6, 1)), (7.8, 0), (L, 0))
lively(c, 3, (.1, 2.75, 6.7, 7.75)); v.stand(c)
A, B = np.array((0, 24.5, -13.5)), np.array((0, 27, -13))   # where the dough leaves the paws
THROW1, CATCH1, THROW2, CATCH2, SLAP = 3.45, 4.6, 5.0, 6.35, 6.62


def dough_at(t):
    """World place of the dough's underside."""
    if t < 3.05: return np.array(D, float)
    if t < THROW1: return np.array(D) + (np.array((0, 24.2, -13.4)) - D) * EASE["in"]((t - 3.05) / (THROW1 - 3.05)) if t > 3.1 else np.array(D, float)
    if t < CATCH1: return arc((0, 24.2, -13.4), (0, 25, -13.4), 17, (t - THROW1) / (CATCH1 - THROW1))
    if t < THROW2:
        x = (t - CATCH1) / (THROW2 - CATCH1)
        return np.array((0, 25 - 5.6 * math.sin(math.pi * x) + 1.4 * x, -13.4))
    if t < CATCH2: return arc((0, 26.4, -13.4), (0, 27, -13.4), 24, (t - THROW2) / (CATCH2 - THROW2))
    if t < SLAP: return np.array((0, 27, -13.4)) + (np.array(D) - (0, 27, -13.4)) * EASE["in"]((t - CATCH2) / (SLAP - CATCH2))
    return np.array(D, float)


def spin_at(t):
    if t < THROW1: return 0
    if t < CATCH1: return 360 * (t - THROW1) / (CATCH1 - THROW1)
    if t < THROW2: return 0
    if t < CATCH2: return 1080 * (t - THROW2) / (CATCH2 - THROW2)
    return 0


c.place("dough", lambda t: (dough_at(t), (7 * math.sin(t * 9) if THROW1 < t < CATCH2 else 0, spin_at(t), 0)))
c.scale("dough", (0, (1, 1, 1)), (.25, (.95, 1.1, .95)), (P1, (1.3, .55, 1.12)), (.9, (1.0, 1.02, .98)), (P2, (1.3, .55, 1.12)), (1.8, (1, 1.02, 1)), (P3, (1.36, .48, 1.25)), (2.85, (1.05, 1, 1.05)), (3.15, (.95, 1.1, .95)), (3.5, (.9, 1.25, .9)),
        (4.3, (1.15, .8, 1.15)), (4.62, (1.1, .8, 1.1)), (4.75, (1.35, .5, 1.35)), (5.0, (1.3, .5, 1.3)), (5.4, (1.75, .3, 1.75)), (6.0, (1.95, .24, 1.95)), (6.35, (1.95, .24, 1.95)), (SLAP, (1.9, .3, 1.9)), (6.72, (2.05, .18, 1.7)), (7.05, (1.7, .34, 1.4)), (7.5, (1.15, .8, 1.1)), (7.8, (.96, 1.06, .96)), (L, (1, 1, 1)))
def grasp(s, dx, dy=1.4, dz=0): return lambda t: tuple(dough_at(t) + ((dx if s == "r" else -dx), dy, dz))
for d, s in SIDES:
    push = P1 if s == "r" else P2
    press = lambda x, y, z: (d * x, T + y, z)
    lead = [(0, press(3.4, 4.4, -11.8), *FLAT[s])]
    for k, p in enumerate((P1, P2, P3)):
        strong = p in (push, P3)
        lead += [(p - .3, press(3.4, 6.2 if strong else 4.6, -10.6), *FLAT[s]), (p, press(2.4 if strong else 5, 2.6 if strong else 3.2, -15.4 if strong else -12.4), *FLAT[s]), (p + .3, press(3, 4.2, -11.6), *FLAT[s])]
    hold = 3.6
    keys = lead + [(2.85, press(5.2, 2.2, -13), *CUP[s]), (3.05, press(hold, 1.0, -13.4), *CUP[s])]
    keys += [(t, tuple(dough_at(t) + (d * hold, -.4, 0)), *CUP[s]) for t in (3.15, 3.25, 3.35, 3.45)]
    keys += [(3.62, (d * 4.6, 28.5, -12.4), *CUP[s]), (3.95, (d * 5.8, 25.6, -12.6), *CUP[s]), (4.35, (d * 4.8, 27.2, -13), *CUP[s])]
    keys += [(t, tuple(dough_at(t) + (d * (hold + .6), -.4, 0)), *CUP[s]) for t in (4.6, 4.7, 4.8, 4.9, 5.0)]
    keys += [(5.18, (d * 5, 30, -10.6), *CUP[s]), (5.6, (d * 7.4, 26, -10), *CUP[s]), (6.0, (d * 7, 28.4, -12), *CUP[s])]
    keys += [(6.35, tuple(dough_at(6.35) + (d * 6, -.2, 0)), *CUP[s]), (6.5, tuple(dough_at(6.5) + (d * 6.2, 1.4, 0)), *FLAT[s]), (SLAP, press(5.4, 2, -13), *FLAT[s]), (6.8, press(5.6, 1.8, -13), *FLAT[s]),
             (7.1, press(6.8, 2.4, -12.6), *FLAT[s]), (7.5, press(4.4, 3, -13), *FLAT[s]), (7.75, press(3.8, 4.6, -12.4), *FLAT[s])]
    c.reach(v.arms[s], *keys)
soft_parts(c)
puff(c, 1, SLAP, (6, T + 1, -14), (12, T + 5, -15), 1.5); puff(c, 2, SLAP, (-6, T + 1, -14), (-12, T + 5.5, -15), 1.4); puff(c, 3, SLAP, (0, T + 1, -18), (1, T + 5, -23), 1.6)
puff(c, 4, P1, (2, T + 1, -17), (4, T + 3, -20), .8, .5); puff(c, 5, P2, (-2, T + 1, -17), (-4, T + 3, -20), .8, .5)
c.hide("fx_splat")
c.done()

# ---------------------------------------------------------------- wave: a big wave, the hat bounces
c = v.clip("wave", 2.6)
c.pos("body", (0, (0, 0, 0)), (.25, (0, -1.4, 0)), (.55, (0, .5, 0)), (.75, (0, 0, 0)), (2.6, (0, 0, 0)))
c.bend("body", (0, (4, 0, 0)), (.3, (8, 0, 0)), (.6, (-4, 4, 3)), (1.9, (-3, 4, 3)), (2.6, (4, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (.3, (12, 0, 0)), (.65, (-5, 4, 4)), (.95, (-4, 4, -1)), (1.25, (-4, 4, 4)), (1.55, (-4, 4, -1)), (1.9, (-3, 3, 2)), (2.6, (6, 0, 0)))
c.bend("h_head", (0, (-6, 0, 0)), (.3, (8, 0, 0)), (.7, (-8, 0, -9)), (1.3, (-6, 0, -5)), (1.9, (-8, 0, -9)), (2.6, (-6, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (.6, (0, .9, 0)), (1.9, (0, .8, 0)), (2.6, (0, 0, 0)))
c.scale("mouth", (0, 0), (.4, 0), (.6, (1.5, 1, 1)), (1.8, (1.5, .9, 1)), (2.1, 0))
lively(c, 1, (.3, 1.5)); v.stand(c)
WAVE = lambda x, y, tilt: ((x, y, -7), (-1, tilt, -.1), (tilt, 1, -.15))
c.reach(v.arms["r"], (0, *REST["r"]), (.25, (9.5, T + 3, -9), *FLAT["r"]), (.65, *WAVE(15, 31, .45)), (.95, *WAVE(11.6, 32.4, -.3)), (1.25, *WAVE(15, 31, .45)), (1.55, *WAVE(11.6, 32.4, -.3)), (1.85, *WAVE(14.4, 31, .35)), (2.3, (10, T + 5, -9.6), *FLAT["r"]), (2.6, *REST["r"]))
c.reach(v.arms["l"], (0, *REST["l"]))
soft_parts(c)
c.hide("fx_splat", *[f"fx_flour_{i + 1}" for i in range(5)]); c.done()

# ---------------------------------------------------------------- dough_on_head: thrown too high, it lands on the head
c = v.clip("dough_on_head", 5.4)
UPT, LAND, OFF = .7, 2.2, 3.9
c.pos("body", (0, (0, 0, 0)), (.45, (0, -2.4, 0)), (UPT, (0, .8, 0)), (1.2, (0, .2, 0)), (LAND, (0, .4, 0)), (LAND + .12, (0, -2.6, 0)), (LAND + .5, (0, -.2, 0)), (OFF - .3, (0, -.2, 0)), (4.3, (0, 0, 0)), (5.4, (0, 0, 0)))
c.bend("body", (0, (4, 0, 0)), (.45, (12, 0, 0)), (UPT, (-7, 0, 0)), (LAND, (-6, 0, 0)), (LAND + .12, (5, 0, 0)), (2.8, (0, 0, 0)), (5.4, (4, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (.45, (12, 0, 0)), (.75, (-9, 0, 0)), (1.6, (-8, 6, 0)), (LAND, (-6, 0, 0)), (LAND + .15, (8, 0, 0)), (2.8, (0, 0, 0)), (OFF, (0, 0, 0)), (4.6, (2, 0, 0)), (5.4, (6, 0, 0)))
c.bend("h_head", (0, (-6, 0, 0)), (.45, (8, 0, 0)), (.8, (-30, 0, 0)), (1.2, (-34, 14, 0)), (1.6, (-34, -14, 0)), (1.95, (-30, 0, 0)), (LAND, (-6, 0, 0)), (LAND + .12, (12, 0, 0)), (2.7, (0, 0, 0)), (3.1, (0, 0, 0)), (3.35, (0, 16, 0)), (3.6, (0, -4, 0)), (OFF, (-6, 0, 0)), (4.3, (-2, 0, 10)), (5.0, (-2, 0, 10)), (5.4, (-6, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (.8, (0, 1, 0)), (LAND, (0, 1, 0)), (LAND + .1, (0, -.4, 0)), (4.2, (0, .9, 0)), (5.4, (0, 0, 0)))
c.scale("mouth", (0, 0), (.6, 0), (.8, (1.1, 1, 1)), (LAND - .1, (1.3, 1.2, 1)), (LAND + .1, 0), (4.2, 0), (4.4, (1.6, .6, 1)), (5.0, (1.6, .6, 1)), (5.2, 0))
lively(c, 2, (.4, 4.05, 4.25, 5.1)); v.stand(c)
def fly(t):
    if t < .5: return np.array(D, float)
    if t < UPT: return np.array(D) + (np.array((0, 25, -13)) - D) * EASE["in"]((t - .5) / (UPT - .5))
    return arc((0, 25, -13), (0, 33, -1), 34, min(1, (t - UPT) / (LAND - UPT)))
c.place("dough", lambda t: (fly(t) if t < LAND + .02 else D, (0, 720 * max(0, t - UPT) if t < LAND else 0, 0)))
c.scale("dough", (0, 1), (.45, (1.1, .85, 1.1)), (.8, (.9, 1.25, .9)), (1.5, (1.7, .35, 1.7)), (LAND, (1.9, .3, 1.9)), (LAND + .05, 0, "hold"), (OFF + .3, 0, "hold"), (OFF + .5, (1.3, .7, 1.3)), (OFF + .7, (1.1, .95, 1.1)), (5.4, 1))
c.scale("fx_splat", (0, 0), (LAND, 0, "hold"), (LAND + .1, (1.15, .6, 1.15)), (LAND + .35, (.96, 1.08, .96)), (LAND + .6, 1), (3.5, (1, 1.12, 1)), (OFF - .1, (1, 1.12, 1)), (OFF + .05, (.6, 1.3, .6), "in"), (OFF + .1, 0, "hold"))
c.pos("puff", (0, (0, 0, 0)), (LAND, (0, 0, 0)), (LAND + .1, (0, -3.4, 0)), (OFF, (0, -3.2, 0)), (OFF + .25, (0, 1, 0)), (OFF + .5, (0, 0, 0)), (5.4, (0, 0, 0)))
for d, s in SIDES:
    HEADTOP = (d * 7.6, 34, -5.5)
    SHRUG = ((d * 14, 21, -9), (-d * .1, .2, -1), (d * .7, .75, -.3))
    keys = [(0, *REST[s]), (.3, (d * 3.8, T + 1, -13.4), *CUP[s]), (.5, (d * 3.8, T + 1, -13.4), *CUP[s]), (UPT, (d * 4, 25, -13), *CUP[s]), (.9, (d * 5, 31, -12), *CUP[s]), (1.4, (d * 8, 29, -11.5), *CUP[s]), (2.0, (d * 7, 31, -12), *CUP[s]), (LAND + .1, (d * 9, 29, -10), *CUP[s]),
            (2.7, (d * 10, 17, -8), *FLAT[s]), (3.2, (d * 10, 17, -8), *FLAT[s]), (3.6, HEADTOP, (0, .4, -1), (-d * .6, .6, .4)), (OFF - .1, HEADTOP, (0, .4, -1), (-d * .6, .6, .4)), (OFF + .15, (d * 5, 34, -13), *CUP[s]), (OFF + .45, (d * 5, T + 3, -13), *FLAT[s]),
            (4.5, *SHRUG), (4.95, *SHRUG), (5.4, *REST[s])]
    c.reach(v.arms[s], *keys)
soft_parts(c)
puff(c, 1, LAND, (6, 36, -2), (13, 37, -4), 1.3); puff(c, 2, LAND, (-6, 36, -2), (-13, 38, -4), 1.2); puff(c, 3, LAND, (0, 37, -7), (1, 39, -14), 1.2)
puff(c, 4, OFF + .45, (5, T + 1, -15), (9, T + 4, -18), 1.1); puff(c, 5, OFF + .45, (-5, T + 1, -15), (-9, T + 4, -18), 1.1)
c.done()
# ---------------------------------------------------------------- the tree in the file
v.save("""
hitbox [20 44 30]
belly = body
  chest
    hi_head = h_head
      eyes_shut = lid_r + lid_l
      brows = brow_r + brow_l
      mouth
      right_ear = ear_r
      left_ear = ear_l
      hat
        hat_top = puff
      dough_on_head = fx_splat
    scarf = scarf_end
    right_arm = arm_r
      right_forearm = fore_r
        right_paw = hand_r
    left_arm = arm_l
      left_forearm = fore_l
        left_paw = hand_l
    tag_name @ 0 49 0
  apron
  apron_bow = bow
  right_leg = leg_r
    right_shin = shin_r
      right_foot = foot_r
  left_leg = leg_l
    left_shin = shin_l
      left_foot = foot_l
table = table + pin
dough
flour
  puff = fx_flour_1
  puff2 = fx_flour_2
  puff3 = fx_flour_3
  puff4 = fx_flour_4
  puff5 = fx_flour_5
""", restless=("hat_top", "apron", "apron_bow", "scarf", "right_ear", "left_ear"))

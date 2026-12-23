"""Moon rabbit who paints star lanterns and lets them go. Run `python3 -B npc_lantern.py`."""
import math

from npc_base import *

FUR = ramp("9a8593", "bfaab2", "dccdcd", "eae0da", "f6eee4")
INNER = ramp("a34e62", "cf7480", "eb9c9c", "f7bfb4", "ffdfd0")
SILK = ramp("5a1a4a", "7f2759", "a83a6a", "cf5e80", "ee93a0")
TROUSER = ramp("8a7a78", "b3a39a", "d3c5b6", "e6dac8", "f4ead8")
WRAP = ramp("1d2b5e", "2a4085", "3c5cad", "6286cd", "9ab8e6")
JADE = ramp("1d5a4e", "2b7d66", "46a27e", "7cc69a", "bbe6bc")
PAPER = ramp("a8957c", "cbb998", "e2d3b2", "f0e5c8", "fbf4de")
LIT = ramp("d9481f", "f47a22", "ffab34", "ffd55e", "fff3b4")

v = Villager("npc_lantern", hip=10.6, waist=14, shoulder=(5.6, 21.4, 0), neck=(0, 23.4, 0), leg=(3.8, 3), arm=(3.6, 3.4), reach=(6.6, 6.6),
             stance=2.5, sleeve=cloth(SILK, "sl", 2.4), trouser=cloth(TROUSER, "tr", 2.4), palm=paw(FUR, INNER),
             foot=lambda m, b, x, z, d: m.cube(b, "foot", (x - 1.9, 0, z - 5.6), (x + 1.9, 2.2, z + 2), lambda f, p, u, v_, w, hh: pick(FUR, .6) if f == "north" and u in (2, 5) and v_ > 1 else soft(FUR, 2.4)(f, p, u, v_, w, hh)))
m = v.m

# ---------------------------------------------------------------- long tunic with free panels front and back
def silk(seed, blossoms=()):
    base = cloth(SILK, seed, 2.4, 1.1)
    def paint(f, p, u, v_, w, hh):
        for x, y in blossoms:
            d = math.hypot(p[0] - x, p[1] - y)
            if f in ("north", "south") and d < 1.35:
                return pick(GOLD, 3) if d < .5 else pick(INNER, 4) if abs(math.sin(2.5 * math.atan2(p[1] - y, p[0] - x) + .8)) > .38 else base(f, p, u, v_, w, hh)
        return base(f, p, u, v_, w, hh)
    return paint
m.bevel("body", "hips", (-4.2, 9, -3.4), (4.2, 15, 3.4), 1.4, silk("hi"))
m.bevel("chest", "chest", (-4.4, 14, -3.4), (4.4, 23, 3.4), 1.4, silk("ch", ((-2, 18.4),)))
m.cube("chest", "collar", (-2.6, 22.6, -2.6), (2.6, 24.4, 2.6), flat(GOLD, 2.4))
m.cube("chest", "placket", (.4, 16, -3.7), (1.2, 23, -3.3), lambda f, p, u, v_, w, hh: pick(GOLD, 3 if v_ % 4 == 1 else 1.4))
def panel(f, p, u, v_, w, hh):
    if v_ >= hh - 2 or u in (0, w - 1): return pick(GOLD, 3 if v_ == hh - 2 else 2)
    return silk("pa", ((-1.6, 6.4), (2, 4.2), (1.2, 9)))(f, p, u, v_, w, hh)
for nm, z in (("front", -3.6), ("back", 3.6)):
    m.bone(f"panel_{nm}", (0, 13.6, z), "body")
    m.cube(f"panel_{nm}", "panel", (-4, 2.6, z - .3), (4, 14, z + .3), panel)
m.cube("body", "sash", (-4.6, 13.2, -3.9), (4.6, 15.2, 3.9), cloth(JADE, "sash", 2.4))
m.bone("sash_end", (3.4, 14, -4), "body")
m.cube("sash_end", "sash_end", (2.4, 7.6, -4.6), (4.6, 14.4, -4), edged(cloth(JADE, "se", 2.4), GOLD, 3, 1, ("bottom",)))
m.bone("tail", (0, 10.6, 3.6), "body")
blob(m, "tail", "tail", (0, 10.8, 5.4), 2.2, soft(FUR, 3.2))

# ---------------------------------------------------------------- head: small face, huge ears
m.bevel("h_head", "skull", (-4.9, 23.6, -4.8), (4.9, 31.6, 4), 1.8, soft(FUR, 2.7, "sk"))
m.cube("h_head", "muzzle", (-2.1, 24, -6.2), (2.1, 27, -4.4), lambda f, p, u, v_, w, hh: pick(SILK, 1) if f == "north" and (u in (w // 2, w // 2 - 1) and v_ in (2, 3) or v_ == 4 and u in (w // 2 - 2, w // 2 + 1)) else soft(FUR, 3.4)(f, p, u, v_, w, hh))
m.cube("h_head", "nose", (-.8, 26.2, -6.6), (.8, 27.2, -5.6), flat(INNER, 1.6))
RABBIT = [".kkk...........kkk.", "kwkkk.........kwkkk", "kkkkk.........kkkkk", "kkkkk.........kkkkk", ".kkk...........kkk.", "bbb.............bbb", "bbb.............bbb"]
m.plane("h_head", "face", (-4.75, 25.3, -4.84), (4.75, 28.8, -4.84), art(RABBIT, {"k": pick(INK, 0), "w": pick(WHITE, 4), "b": pick(INNER, 2)}))
v.face(-4.86, (3.5, 27.55), lambda f, p, u, v_, w, hh: pick(INK, 1) if v_ == hh - 1 else pick(FUR, 2), brow=(2, 29.7, FUR[:1] * 5), mouth=(0, 24.8, 1.5, 1.5, -6.26), size=(2.5, 2.7))
for d, nm in SIDES:
    m.cube("h_head", "cheek", (min(4.4 * d, 6 * d), 23.8, -2.4), (max(4.4 * d, 6 * d), 27.6, 1), soft(FUR, 3), rot=("y", 22.5 * d))
    # two-part ears: the base stands, the tip flops
    m.bone(f"ear_{nm}", (2.6 * d, 31, .4), "h_head", rot=(-6, 0, -9 * d))
    def ear(f, p, u, v_, w, hh): return pick(INNER, 2.6 - (u in (1, w - 2)) * .8) if f == "north" and 0 < u < w - 1 else soft(FUR, 2.6)(f, p, u, v_, w, hh)
    m.cube(f"ear_{nm}", "ear", (2.6 * d - 1.7, 30.6, -.6), (2.6 * d + 1.7, 38.4, 1.2), ear)
    m.bone(f"ear_tip_{nm}", (2.6 * d, 38, .4), f"ear_{nm}", rot=(0, 0, -5 * d) if d > 0 else (-14, 0, 34))
    m.cube(f"ear_tip_{nm}", "ear_tip", (2.6 * d - 1.5, 37.6, -.5), (2.6 * d + 1.5, 43.4, 1.1), ear)
    m.cube(f"ear_tip_{nm}", "ear_end", (2.6 * d - .9, 43, -.3), (2.6 * d + .9, 44.6, .9), soft(FUR, 3.2))
m.bevel("h_head", "wrap", (-5.3, 29.6, -5.2), (5.3, 32, 4.4), 1.9, stripes(flat(WRAP, 2.6), flat(WRAP, 1.6), 3, 1))
m.cube("h_head", "wrap_gem", (-1, 30.2, -5.7), (1, 32.2, -5), metal(GOLD, 2.6, False))
m.cube("h_head", "brush_behind_ear", (4.9, 27.6, -5), (5.7, 28.4, 3.4), lambda f, p, u, v_, w, hh: pick(SILK, 0) if p[2] < -3.4 else pick(STRAW, 2.6), rot=("x", -22.5))

# ---------------------------------------------------------------- frame with finished lanterns behind the rabbit
BZ, BAR = 9.5, 41
m.bone("frame", (0, 0, BZ))
for d in (-1, 1):
    m.cube("frame", "post", (d * 17 - 1, 0, BZ - 1), (d * 17 + 1, BAR + 3, BZ + 1), wood(DARKWOOD, f"po{d}", 1, 3, 2.6))
    m.cube("frame", "post_foot", (d * 17 - 1.8, 0, BZ - 3.6), (d * 17 + 1.8, 2, BZ + 3.6), wood(WOOD, "pf", 2, 3, 2))
    m.cube("frame", "brace", (d * 17 - .6, BAR - 6.4, BZ - .6), (d * 17 + .6, BAR - .6, BZ + .6), wood(WOOD, "br", 1, 3, 2), rot=("z", 45 * d), origin=(d * 17, BAR - 6, BZ))
m.cube("frame", "bar", (-20, BAR, BZ - .9), (20, BAR + 1.8, BZ + .9), wood(WOOD, "bar", 0, 3, 2.6))
for d in (-1, 1): m.cube("frame", "bar_end", (d * 20 - 1, BAR - .5, BZ - 1.4), (d * 20 + 1, BAR + 2.3, BZ + 1.4), flat(RED, 2.4))
def tassel(r):
    return lambda f, p, u, v_, w, hh: pick(GOLD, 3) if v_ < 2 else CLEAR if v_ >= hh - 1 - (u * 5 % 3) else pick(r, 2.4 - (u % 2) * 1.2)
def paper_drum(r):
    def paint(f, p, u, v_, w, hh):
        if f in ("up", "down"): return pick(GOLD, 2)
        return pick(r, (3.4 if v_ % 4 else 1.8) - 1.4 * abs(v_ / hh - .45))
    return paint
HUNG = [("lamp_1", -11.4, 6.4, 3.2, JADE), ("lamp_2", 11.6, 9.4, 3.6, RED)]
for nm, x, drop, r, col in HUNG:
    y = BAR - drop
    m.bone(nm, (x, BAR, BZ - .2), None)
    m.cube(nm, "cord", (x - .2, y, BZ - .4), (x + .2, BAR + .2, BZ), flat(INK, 1), skip=("up", "down"))
    m.drum(nm, "cap", (x, BZ - .2), r * .55, y - .8, y + .4, flat(GOLD, 2))
    m.bone(nm + "_body", (x, y - .6, BZ - .2), nm)
    m.drum(nm + "_body", "paper", (x, BZ - .2), r, y - 1 - r * 1.7, y - .6, paper_drum(col))
    m.bone(nm + "_lit", (x, y - .6 - r * .8, BZ - .2), nm)
    m.drum(nm + "_lit", "light", (x, BZ - .2), r + .06, y - 1.05 - r * 1.7, y - .55, paper_drum([mix(c, LIT[min(4, i + 1)], .55) for i, c in enumerate(col)]), glow=True)
    m.bone(nm + "_tassel", (x, y - 1 - r * 1.7, BZ - .2), nm)
    m.cross(nm + "_tassel", "tassel", (x, BZ - .2), 1.2, y - 5.6 - r * 1.7, y - 1 - r * 1.7, tassel(col))

# ---------------------------------------------------------------- work stool: paint pots, peg for the lantern
T, WZ = 7.6, -13.5
m.bone("stool", (0, 0, WZ))
m.drum("stool", "stool_top", (0, WZ), 7.4, T - 1.8, T, by_face(wood(WOOD, "st", 0, 3.4, 2.4), up=wood(WOOD, "st", 0, 3.4, 3)))
for d in (-1, 1):
    for e in (-1, 1): m.cube("stool", "stool_leg", (d * 4.6 - .9, 0, WZ + e * 4.6 - .9), (d * 4.6 + .9, T - 1.6, WZ + e * 4.6 + .9), wood(DARKWOOD, "sl", 1, 3, 2.4), rot=("z", 0))
m.cube("stool", "stretcher", (-4.6, 2.4, WZ - .6), (4.6, 3.6, WZ + .6), wood(DARKWOOD, "sx", 0, 3, 1.6))
def pot(r): return lambda f, p, u, v_, w, hh: (pick(r, 3) if 0 < u < w - 1 and 0 < v_ < hh - 1 else pick(CREAM, 3)) if f == "up" else pick(r, 2.4) if v_ < 2 or v_ == 2 and u % 3 == 0 else pick(CREAM, 3 - 1.4 * v_ / hh)
POTS = (("red", 5.4, WZ + 1.2, RED), ("gold", 5.0, WZ - 3.4, GOLD), ("jade", -5.2, WZ + 1.4, JADE))
for nm, x, z, r in POTS: m.cube("stool", f"pot_{nm}", (x - 1.5, T, z - 1.5), (x + 1.5, T + 2.4, z + 1.5), pot(r), rot=("y", 22.5))
m.cube("stool", "peg", (-.6, T, WZ - .6), (.6, T + 2, WZ + .6), flat(STRAW, 2))

# ---------------------------------------------------------------- the star lantern: bamboo, three washes of paint, light
C = np.array((0, 15.6, WZ), float)
R1, R2 = 7.2, 3.3
def star_r(a):
    """Radius of a five-pointed star at angle a (0 = straight up)."""
    k = (a / (2 * math.pi / 5)) % 1
    k = min(k, 1 - k) * 2                       # 0 at a tip, 1 at a notch
    x0, y0 = R1, 0
    x1, y1 = R2 * math.cos(math.pi / 5), R2 * math.sin(math.pi / 5)
    t = k * math.pi / 5
    return (x0 * y1 - y0 * x1) / ((y1 - y0) * math.cos(t) - (x1 - x0) * math.sin(t))
def star(kind, r=None, part=None):
    def paint(f, p, u, v_, w, hh):
        x, y = p[0] - C[0], p[1] - C[1]
        d, a = math.hypot(x, y), math.atan2(x, y)
        lim = star_r(a)
        if d > lim: return CLEAR
        k = (a / (2 * math.pi / 5)) % 1
        rib = d > lim - .8
        half = .5 < k                                          # each point has a light and a dark side
        sector = int(((a / (2 * math.pi / 5)) + .5) % 5)
        if kind == "paper": return pick(STRAW, 2.4 if d > lim - .75 else 1.6) if rib else pick(PAPER, 3 if half else 2.3)
        if rib: return CLEAR if kind == "wash" else pick(LIT, 1.6)
        if kind == "wash": return CLEAR if (d < R2 - .3 if part == "tips" else d >= R2 - .3) else pick(r, 3 if half else 2)
        return pick(LIT, 4 if d < R2 - .3 else 2.6) if d < R2 - .3 else pick(RED, 3.6 if half else 3)
    return paint
m.bone("lantern", tuple(C))
for s_, z in ((-1, -1.1), (1, 1.1)):
    skip_other = "south" if s_ < 0 else "north"
    m.cube("lantern", "star", (-7.5, C[1] - 7.5, WZ + z), (7.5, C[1] + 7.5, WZ + z), star("paper"), skip=())
m.drum("lantern", "core", (0, C[1]), 1.6, WZ - 1.05, WZ + 1.05, flat(PAPER, 2), axis=2)
for i in range(5):                                              # spacers at the tips give the star its thickness
    a = i * 2 * math.pi / 5
    x, y = math.sin(a) * (R1 - .9), math.cos(a) * (R1 - .9)
    m.cube("lantern", "spacer", (x - .4, C[1] + y - .4, WZ - 1.3), (x + .4, C[1] + y + .4, WZ + 1.3), flat(STRAW, 2.6))
m.cube("lantern", "loop", (-.5, C[1] + 6.4, WZ - .2), (.5, C[1] + 9.4, WZ + .2), lambda f, p, u, v_, w, hh: pick(RED, 2))
m.bone("lantern_tassel", (0, C[1] - 2.6, WZ), "lantern")
m.cross("lantern_tassel", "tassel", (0, WZ), 1.2, C[1] - 7.4, C[1] - 2.6, tassel(RED))
for i, (part, r) in enumerate((("heart", GOLD), ("tips", RED)), 1):
    m.bone(f"wash_{i}", tuple(C), "lantern")
    for z in (-1.14, 1.14): m.plane(f"wash_{i}", "wash", (-7.5, C[1] - 7.5, WZ + z), (7.5, C[1] + 7.5, WZ + z), star("wash", r, part))
m.bone("lit", tuple(C), "lantern")
for z in (-1.18, 1.18): m.plane("lit", "lit", (-7.5, C[1] - 7.5, WZ + z), (7.5, C[1] + 7.5, WZ + z), star("lit"), glow=True)
m.drum("lit", "lit_core", (0, C[1]), 1.66, WZ - 1.1, WZ + 1.1, flat(LIT, 3), axis=2, glow=True)
def twinkle(f, p, u, v_, w, hh):
    x, y = abs((u + .5) / w * 2 - 1), abs((v_ + .5) / hh * 2 - 1)
    return pick(LIT, 4.4 - 3 * (x + y)) if x * y < .035 and x + y < 1 else CLEAR
for i in range(5):
    m.bone(f"fx_star_{i + 1}", tuple(C))
    m.plane(f"fx_star_{i + 1}", "twinkle", (-2, C[1] - 2, WZ), (2, C[1] + 2, WZ), twinkle, glow=True)

# brush in the right hand: lies along the thumb side, tip forward
HX, HY, HZ = v.arms["r"].grip
m.bone("brush", (HX, HY, HZ), "hand_r")
m.cube("brush", "brush_stick", (HX - .45, HY - .45, HZ - 4.4), (HX + .45, HY + .45, HZ + 4), lambda f, p, u, v_, w, hh: pick(STRAW, 3 if u == 0 or v_ == 0 else 2))
m.cube("brush", "brush_hair", (HX - .8, HY - .8, HZ - 6.4), (HX + .8, HY + .8, HZ - 4.2), lambda f, p, u, v_, w, hh: pick(INK, 1.4))
m.bone("wet_gold", (HX, HY, HZ - 6), "brush"); m.cube("wet_gold", "wet", (HX - .9, HY - .9, HZ - 6.9), (HX + .9, HY + .9, HZ - 5.3), flat(GOLD, 3))
m.bone("wet_red", (HX, HY, HZ - 6), "brush"); m.cube("wet_red", "wet", (HX - .9, HY - .9, HZ - 6.9), (HX + .9, HY + .9, HZ - 5.3), flat(RED, 3))
TIP = np.array((HX, HY, HZ - 6.6), float)

# ================================================================ motion
POINT = unit((-.35, .1, -1))              # where the brush points
FING = (-.7, -.5, -.3)
def brush_to(p, d=POINT): return tuple(np.array(p, float) - unit(d) * 6.6), tuple(unit(d)), FING
STAR = lambda x, y: C + (x, y, 1.3)       # a spot on the side of the lantern that faces the rabbit
RED_POT, GOLD_POT = np.array((POTS[0][1], T + 2.4, POTS[0][2])), np.array((POTS[1][1], T + 2.4, POTS[1][2]))
DIP = (-.12, -1, -.35)
REST_R = brush_to((4.4, 17.4, -10.2), (-.3, .5, -1))
HOLD_L = ((-5.2, 12.6, WZ + 1.6), (.5, .8, .2), (.8, .1, -.7))
FXS = [f"fx_star_{i + 1}" for i in range(5)]


def soft_parts(c):
    for _, s in SIDES: c.dangle(f"ear_{s}", (2.6 if s == "r" else -2.6, 38, 0), 150, 9, limit=22)
    for d, s in SIDES: c.dangle(f"ear_tip_{s}", (2.6 * d, 44.6, .3), 70, 5, limit=45)
    c.dangle("panel_front", (0, 2.6, -3.6), 60, 6, limit=16).dangle("panel_back", (0, 2.6, 3.6), 45, 5, limit=22).dangle("sash_end", (3.4, 7.6, -4.3), 45, 5, limit=25)
    c.dangle("tail", (0, 10.8, 7.6), 160, 8, limit=20)


def frame_sway(c, lit=True):
    n = max(1, round(c.length / 3))
    for i, (nm, *_r) in enumerate(HUNG):
        c.sway(nm, rot=(3, 0, 5), cycles=n, phase=.3 * i); c.sway(nm + "_tassel", rot=(4, 0, 8), cycles=n, phase=.3 * i + .15)
        if not lit: c.hide(nm + "_lit")


def breathe(c, n, *blinks):
    c.sway("chest", rot=(1.2, 0, 0), cycles=n).sway("body", pos=(0, .14, 0), cycles=n, phase=.1); c.blink(("lid_r", "lid_l"), *blinks); v.stand(c)


def twinkles(c, t0, centre, size=1.0, radius=9):
    for i, b in enumerate(FXS):
        a = i * 2 * math.pi / 5 + .4
        p0 = np.array(centre) - C
        p1 = p0 + (math.cos(a) * radius, math.sin(a) * radius, -2)
        c.pos(b, (0, tuple(p0)), (t0, tuple(p0), "hold"), (t0 + .7, tuple(p1), "out"), (c.length, tuple(p0), "hold"))
        c.rot(b, (0, (0, 0, 0)), (t0, (0, 0, 0), "hold"), (t0 + .7, (0, 0, 90)), (c.length, (0, 0, 0), "hold"))
        c.scale(b, (0, 0), (t0, 0, "hold"), (t0 + .15, size, "out"), (t0 + .4, size * .7), (t0 + .7, 0), (c.length, 0, "hold"))


# ---------------------------------------------------------------- idle: looks the lantern over
L = 6.0
c = v.clip("idle", L, True)
c.pos("body", (0, (0, 0, 0)), (1.6, (.6, 0, 0)), (4.2, (-.6, 0, 0)), (L, (0, 0, 0)))
c.bend("body", (0, (2, 0, 0)), (1.6, (2, 0, -2)), (4.2, (2, 0, 2)), (L, (2, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (1.8, (9, -5, 0)), (4.2, (9, 6, 0)), (L, (6, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), (1.4, (8, -10, -10)), (2.6, (8, -10, -10)), (3.2, (-8, 0, 0)), (3.5, (-8, 0, 0)), (4.3, (8, 12, 10)), (5.2, (8, 12, 10)), (L, (4, 0, 0)))
c.rot("ear_l", (0, (0, 0, 0)), (3.0, (0, 0, 0)), (3.2, (0, 0, -12)), (3.6, (0, 0, -12)), (4, (0, 0, 0)), (L, (0, 0, 0)))
breathe(c, 2, .9, 2.9, 3.05, 5.5)
c.reach(v.arms["r"], (0, *REST_R), (1.8, *brush_to((4.8, 18, -10.4), (-.3, .6, -1))), (4.2, *brush_to((4.2, 17, -10), (-.3, .4, -1))), (L, *REST_R)); c.reach(v.arms["l"], (0, *HOLD_L))
c.rot("lantern", (0, (0, 0, 0)), (1.8, (0, 10, 0)), (4.2, (0, -10, 0)), (L, (0, 0, 0)))
c.scale("mouth", (0, 0)); c.hide("wash_1", "wash_2", "lit", "wet_gold", "wet_red", *FXS); frame_sway(c); soft_parts(c); c.dangle("lantern_tassel", (0, C[1] - 7, WZ), 50, 5); c.done()

# ---------------------------------------------------------------- painting: gold heart, red points, light, let go, next one
L = 9.6
DIP1, DIP2, DONE, LIGHT, GO, NEW = .7, 2.7, 4.9, 5.5, 6.3, 8.4
c = v.clip("painting", L, True)
c.pos("body", (0, (0, 0, 0)), (DIP1, (.8, -.4, -.4)), (1.4, (0, 0, 0)), (2.3, (-.3, 0, 0)), (DIP2, (.8, -.4, -.4)), (3.3, (-.5, .2, 0)), (4.6, (.4, -.4, 0)), (DONE, (0, 0, .6)), (5.3, (0, -.8, 0)), (GO - .15, (0, -1.6, 0)), (GO + .1, (0, .8, 0)), (7.6, (0, .6, .6)), (8.0, (0, 0, 0)), (NEW, (-1, -2.6, 0)), (8.9, (0, 0, 0)), (L, (0, 0, 0)))
c.bend("body", (0, (2, 0, 0)), (DIP1, (6, -6, 0)), (1.4, (4, 0, 0)), (DIP2, (6, -6, 0)), (3.3, (3, 2, 0)), (DONE, (-3, 0, 0)), (5.4, (0, 0, 0)), (GO - .15, (8, 0, 0)), (GO + .15, (-5, 0, 0)), (7.6, (-6, 0, 0)), (NEW, (12, 14, 6)), (9, (3, 0, 0)), (L, (2, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (DIP1, (14, -8, 0)), (1.3, (9, 0, 0)), (DIP2, (14, -8, 0)), (3.3, (7, 4, 0)), (4.4, (10, -3, 0)), (DONE, (-4, 0, 0)), (5.4, (2, 0, 0)), (GO - .15, (10, 0, 0)), (GO + .15, (-10, 0, 0)), (7.6, (-10, 0, 0)), (NEW, (16, 14, 4)), (9, (7, 0, 0)), (L, (6, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), (DIP1, (16, -14, 0)), (1.2, (10, 0, 0)), (2.2, (8, 0, 6)), (DIP2, (16, -16, 0)), (3.2, (0, 2, -4)), (3.8, (6, 8, 0)), (4.4, (12, -6, 4)), (DONE, (-2, 0, -14)), (5.3, (-2, 0, -14)), (LIGHT + .1, (0, 0, 6)), (GO - .15, (4, 0, 0)), (GO + .3, (-18, 0, 0)), (7.2, (-34, 0, 4)), (7.7, (-36, 0, 4)), (NEW, (12, 22, 0)), (9, (2, 4, 0)), (9.5, (6, 0, 4)), (L, (4, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (1.3, (0, -.4, 0)), (4.6, (0, -.4, 0)), (DONE, (0, .4, 0)), (LIGHT + .1, (0, .9, 0)), (7.6, (0, .8, 0)), (NEW, (0, 0, 0)), (L, (0, 0, 0)))
c.scale("mouth", (0, 0), (LIGHT, 0), (LIGHT + .15, (1.2, 1, 1)), (6, (1, .5, 1)), (GO, (1, .5, 1)), (GO + .3, (1.4, 1.2, 1)), (7.6, (1.4, 1, 1)), (8, 0), (L, 0))
breathe(c, 3, .4, 2.4, 5.0, 5.15, 8.1, 9.3)
r = [(0, *REST_R), (.45, *brush_to(RED_POT * 0 + GOLD_POT + (0, 4.4, 0), DIP)), (DIP1, *brush_to(GOLD_POT - (0, .6, 0), DIP)), (.9, *brush_to(GOLD_POT + (0, 4.4, 0), DIP))]
r += [(1.2, *brush_to(STAR(-1.4, 1.6))), (1.45, *brush_to(STAR(1.6, .8))), (1.7, *brush_to(STAR(-1.6, -.2))), (1.95, *brush_to(STAR(1.4, -1.2))), (2.2, *brush_to(STAR(2.4, .2) + (0, 0, 3)))]
r += [(2.5, *brush_to(RED_POT + (0, 4.4, 0), DIP)), (DIP2, *brush_to(RED_POT - (0, .6, 0), DIP)), (2.9, *brush_to(RED_POT + (0, 4.4, 0), DIP))]
r += [(3.2, *brush_to(STAR(.3, 3.4))), (3.42, *brush_to(STAR(0, 6))), (3.62, *brush_to(STAR(-3.4, 1.4) + (0, 0, .4))), (3.82, *brush_to(STAR(-5.4, 1.8))), (4.05, *brush_to(STAR(-2.4, -2.6))), (4.2, *brush_to(STAR(-3.4, -4.6))), (4.38, *brush_to(STAR(2.4, -2.4))), (4.5, *brush_to(STAR(3.6, -4.8))), (4.66, *brush_to(STAR(5.6, 1.8)))]
r += [(DONE + .1, *brush_to((7.6, 23, -7.4), (.1, .9, -.5))), (5.3, *brush_to((7.6, 23, -7.4), (.1, .9, -.5))), (LIGHT, *brush_to(STAR(2.4, 0) + (0, 0, .6))), (LIGHT + .25, *brush_to((7.4, 21, -8), (.2, .8, -.6)))]
r += [(GO - .1, *brush_to((8.6, 16, -9.6), (-.2, .4, -1))), (GO + .15, *brush_to((9.4, 27, -8), (.3, .9, -.2))), (6.9, *brush_to((11.4, 32, -5), (.4, 1, -.1))), (7.3, *brush_to((8.6, 33, -6), (-.2, 1, -.1))), (7.7, *brush_to((11.4, 32, -5), (.4, 1, -.1))), (NEW, *brush_to((7, 17, -9), (-.2, .3, -1))), (L, *REST_R)]
c.reach(v.arms["r"], *r)
UNDER = np.array((-11, 6, -8), float)                          # where the next lantern comes from
def lan(t):
    if t < GO - .5: return C, 0
    if t < GO: return C + (0, -1.2 * math.sin(math.pi * (t - GO + .5) / .5) + 3 * EASE["in"]((t - GO + .5) / .5), 0), 0
    if t < NEW - .1:
        x = (t - GO) / (NEW - .1 - GO)
        return C + (3.5 * math.sin(x * 5), 3 + 38 * x ** 1.35, 4 * x), 300 * x ** 1.4
    if t < 9.2:
        x = EASE["inout"](min(1, max(0, (t - NEW) / (9.2 - NEW))))
        return UNDER + (C - UNDER) * x + (0, 3 * math.sin(math.pi * x), 0), -50 * (1 - x)
    return C, 0
TURN = curve([(0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.3, (0, 0, 5)), (1.9, (0, 0, -4)), (2.3, (0, 0, 0)), (2.9, (0, 0, 0)), (3.4, (0, 12, -6)), (3.8, (0, 0, 22)), (4.2, (0, 0, 10)), (4.6, (0, 0, -20)), (DONE, (0, 0, 0)), (5.2, (0, 0, 0)), (L, (0, 0, 0))])
c.place("lantern", lambda t: (lan(t)[0], TURN(t) + (0, lan(t)[1], 0)))
c.scale("lantern", (0, 1), (LIGHT, 1), (LIGHT + .1, 1.14), (LIGHT + .3, 1), (7.4, 1), (NEW - .15, .3), (NEW - .1, 0), (NEW, 0, "hold"), (NEW + .05, .75, "hold"), (9.1, 1), (L, 1))
c.scale("wash_1", (0, 0), (1.15, 0, "hold"), (1.2, (.3, .3, 1)), (1.95, 1), (NEW - .1, 1, "linear"), (NEW, 0, "hold"), (L, 0))
c.scale("wash_2", (0, 0), (3.15, 0, "hold"), (3.2, (.45, .45, 1)), (3.6, (.6, .85, 1)), (4.6, 1), (NEW - .1, 1, "linear"), (NEW, 0, "hold"), (L, 0))
c.scale("lit", (0, 0), (LIGHT, 0, "hold"), (LIGHT + .08, 1, "linear"), (NEW - .1, 1, "linear"), (NEW, 0, "hold"), (L, 0))
c.scale("wet_gold", (0, 0), (DIP1, 1, "hold"), (2.0, 1), (2.4, 0), (L, 0)); c.scale("wet_red", (0, 0), (DIP2, 1, "hold"), (4.7, 1), (5.2, 0), (L, 0))
def edge(t, dx=-4.6, dy=-3): return tuple(c.point("lantern", C + (dx, dy, 1.4), t))
G = ((.5, .8, .2), (.8, .1, -.7))
l = [(t, edge(t), *G) for t in (0, 1, 1.6, 2.2, 3, 3.4, 3.8, 4.2, 4.6, DONE, 5.4, 5.8, 6.0, GO - .1, GO)]
l += [(GO + .15, (-7.6, 27, -9), (.6, .5, 0), (-.1, 1, -.4)), (7.0, (-10, 29, -6), (.6, .5, 0), (-.3, 1, -.2)), (7.7, (-10, 28, -6), (.6, .5, 0), (-.3, 1, -.2)), (NEW, tuple(UNDER + (2, 3, 1.4)), *G)]
l += [(t, edge(t), *G) for t in (8.65, 8.8, 9.0, 9.2, 9.5, L)]
c.reach(v.arms["l"], *l)
twinkles(c, LIGHT, C); frame_sway(c); soft_parts(c); c.dangle("lantern_tassel", (0, C[1] - 7, WZ), 50, 5); c.done()

# ---------------------------------------------------------------- bow: a bow with folded paws, ears follow late
L = 2.6
c = v.clip("bow", L)
c.bend("body", (0, (2, 0, 0)), (.35, (-3, 0, 0)), (.95, (14, 0, 0)), (1.4, (14, 0, 0)), (2.0, (0, 0, 0)), (L, (2, 0, 0))); c.pos("body", (0, (0, 0, 0)), (.95, (0, -.8, 1.4)), (1.4, (0, -.8, 1.4)), (2.0, (0, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (.35, (-4, 0, 0)), (.95, (22, 0, 0)), (1.4, (22, 0, 0)), (2, (2, 0, 0)), (L, (6, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), (.35, (-8, 0, 0)), (1.0, (16, 0, 0)), (1.4, (14, 0, 0)), (2, (-6, 0, 8)), (L, (4, 0, 0)))
c.scale("mouth", (0, 0), (1.7, 0), (1.95, (1.2, .8, 1)), (2.4, 0)); breathe(c, 1, .8, 1.0, 1.2, 1.4)
PR = lambda t: tuple(c.point("chest", (.9, 18.6, -7), t)); PL = lambda t: tuple(c.point("chest", (-1.1, 19, -7), t))
c.reach(v.arms["r"], (0, *REST_R), *[(t, PR(t), (.5, 1, -.25), (-.8, .5, -.3)) for t in (.4, .7, .95, 1.4, 1.7, 1.9)], (L, *REST_R))
c.reach(v.arms["l"], (0, *HOLD_L), *[(t, PL(t), (.2, .5, -.9), (.5, .8, -.1)) for t in (.4, .7, .95, 1.4, 1.7, 1.9)], (L, *HOLD_L))
c.hide("wash_1", "wash_2", "lit", "wet_gold", "wet_red", *FXS); frame_sway(c); soft_parts(c); c.done()

# ---------------------------------------------------------------- light_lanterns: blows on the lanterns, they light up one after another, happy hop
L = 4.6
c = v.clip("light_lanterns", L)
HOP = [(2.5, -1.8), (2.75, 5), (2.95, 0), (3.05, -1.6), (3.3, 5), (3.5, 0), (3.6, -1.2)]
c.pos("body", (0, (0, 0, 0)), (.6, (0, -1, 0)), (1.0, (0, .3, 0)), (2.2, (0, 0, 0)), *[(t, (0, y, 0)) for t, y in HOP], (3.9, (0, 0, 0)), (L, (0, 0, 0)))
c.bend("body", (0, (2, 0, 0)), (.6, (-6, 0, 0)), (1.0, (6, 0, 0)), (2.2, (2, 0, 0)), (2.5, (10, 0, 0)), (2.75, (-4, 0, 6)), (3.05, (8, 0, 0)), (3.3, (-4, 0, -6)), (3.6, (4, 0, 0)), (L, (2, 0, 0)))
c.bend("chest", (0, (6, 0, 0)), (.6, (-12, 0, 0)), (1.0, (14, 0, 0)), (1.6, (2, 0, 0)), (L, (6, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), (.6, (-14, 0, 0)), (1.0, (4, 0, 0)), (1.45, (-6, 34, 0)), (1.7, (-6, 34, 0)), (2.0, (-6, -34, 0)), (2.3, (-6, -34, 0)), (2.6, (0, 0, 0)), (3.8, (-4, 0, -8)), (L, (4, 0, 0)))
c.scale("mouth", (0, 0), (.4, 0), (.6, (.9, 1, 1)), (1.1, (.7, .7, 1)), (1.3, 0), (2.4, 0), (2.6, (1.5, 1.2, 1)), (3.9, (1.5, 1, 1)), (4.2, 0)); c.blink(("lid_r", "lid_l"), .62, 2.4, 3.95, 4.1)
LEG = [(0, (0, 0, 0))] + [(t, (0, max(0, y - .6), 0)) for t, y in HOP] + [(L, (0, 0, 0))]
v.stand(c, r=LEG, l=LEG)
up_r = lambda y: brush_to((10, y, -4), (.4, 1, -.2)); up_l = lambda y: ((-10, y - 4, -4), (.5, .4, -.2), (-.4, 1, -.1))
c.reach(v.arms["r"], (0, *REST_R), (.6, *brush_to((6, 20, -8), (.1, .8, -.6))), (2.3, *brush_to((6, 20, -8), (.1, .8, -.6))), (2.75, *up_r(36)), (3.05, *up_r(30)), (3.3, *up_r(36)), (3.8, *up_r(31)), (L, *REST_R))
CUPL = ((-2.4, 23.4, -8), (.3, .6, -.6), (.7, .7, 0))
c.reach(v.arms["l"], (0, *HOLD_L), (.55, *CUPL), (1.1, *CUPL), (1.6, *HOLD_L), (2.3, *HOLD_L), (2.75, *up_l(36)), (3.05, *up_l(30)), (3.3, *up_l(36)), (3.8, *up_l(31)), (L, *HOLD_L))
c.scale("lamp_2_lit", (0, 0), (1.45, 0, "hold"), (1.5, 1.2), (1.75, 1)); c.scale("lamp_1_lit", (0, 0), (2.0, 0, "hold"), (2.05, 1.2), (2.3, 1))
c.scale("lit", (0, 0), (2.5, 0, "hold"), (2.55, 1)); c.scale("lantern", (0, 1), (2.5, 1), (2.62, 1.18), (2.85, .96), (3.1, 1)); c.hide("wash_1", "wash_2", "wet_gold", "wet_red")
c.rot("lamp_2", (0, (0, 0, 0)), (1.2, (0, 0, 0)), (1.5, (12, 0, 8)), (1.9, (-8, 0, -6)), (2.3, (5, 0, 4)), (2.8, (-3, 0, -2)), (3.4, (0, 0, 0))); c.rot("lamp_1", (0, (0, 0, 0)), (1.8, (0, 0, 0)), (2.1, (12, 0, -8)), (2.5, (-8, 0, 6)), (2.9, (5, 0, -4)), (3.4, (0, 0, 0)))
twinkles(c, 2.5, C, 1.2, 12); soft_parts(c); c.dangle("lantern_tassel", (0, C[1] - 7, WZ), 50, 5); c.done()
# ---------------------------------------------------------------- the tree in the file
v.save("""
hitbox [16 46 28]
body
  torso = chest
    hi_head = h_head
      left_ear = ear_l
        left_ear_tip = ear_tip_l
      right_ear = ear_r
        right_ear_tip = ear_tip_r
      eyelids = lid_l + lid_r
      eyebrows = brow_l + brow_r
      mouth
    left_arm = arm_l
      left_elbow = fore_l
        left_hand = hand_l
    right_arm = arm_r
      right_elbow = fore_r
        right_hand = hand_r + brush
          paint_on_brush = wet_gold
          paint_on_brush2 = wet_red
    tag_name @ 0 50 0
  dress_front = panel_front
  dress_back = panel_back
  ribbon = sash_end
  tail
  left_leg = leg_l
    left_knee = shin_l
      left_foot = foot_l
  right_leg = leg_r
    right_knee = shin_r
      right_foot = foot_r
lantern
  gold_paint = wash_1
  red_paint = wash_2
  lantern_light = lit
  lantern_tassel
stool
frame
round_lantern = lamp_1 + lamp_1_body
  round_lantern_light = lamp_1_lit
  round_lantern_tassel = lamp_1_tassel
long_lantern = lamp_2 + lamp_2_body
  long_lantern_light = lamp_2_lit
  long_lantern_tassel = lamp_2_tassel
stars
  star = fx_star_1
  star2 = fx_star_2
  star3 = fx_star_3
  star4 = fx_star_4
  star5 = fx_star_5
""", restless=("left_ear", "left_ear_tip", "right_ear", "right_ear_tip", "ribbon", "tail", "dress_front", "dress_back", "lantern_tassel", "round_lantern", "long_lantern", "round_lantern_tassel", "long_lantern_tassel"))

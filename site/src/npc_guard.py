"""Water buffalo on the night watch: nods off, blows a bubble, jerks awake and pretends nothing happened.
Run `python3 -B npc_guard.py`."""
import math

from npc_base import *

HIDE_ = ramp("2c2b38", "3f3f50", "56586b", "737689", "9a9dac")
MUZ = ramp("6d5a63", "8f7a80", "b39c9c", "d2bdb7", "ead9cf")
HORN = ramp("3a3036", "5d4d4b", "8d7966", "c0a988", "ead9b4")
COAT = ramp("6f1d24", "9a2a2b", "c4402f", "e06a43", "f49c6a")
TRIM = ramp("8c6a35", "b98f42", "dfb658", "f3d67f", "fdeeb4")
NAVY = ramp("1c2547", "2a3866", "3e5288", "5f77ab", "91a7cd")
GREY = ramp("555a68", "747b8a", "99a1ad", "bfc6cd", "e2e6e8")
SNOT = ramp("5a9fa8", "7cc3c6", "a6dfdc", "cdf2ec", "f4fffb")

def coat(seed, **kw): return cloth(COAT, seed, 2.3, .9, **kw)
def hoof(m, bone, x, wy, z, d):
    m.cube(bone, "wrist", (x - 1.9, wy - 1.6, z - 1.9), (x + 1.9, wy + .5, z + 1.9), soft(HIDE_, 2.4))
    for k in (-1, 1): m.cube(bone, "hoof", (x - 1.8, wy - 4, z + k * 1.1 - 1), (x + 1.8, wy - 1.4, z + k * 1.1 + 1), soft(HORN, 1.6))

v = Villager("npc_guard", hip=9, waist=15, shoulder=(10, 25, .6), neck=(0, 27, -1), leg=(5.6, 5), arm=(5.4, 5), reach=(7.6, 7.6),
             stance=4.4, depth=1, sleeve=coat("sl"), trouser=cloth(NAVY, "tr", 2.3), palm=hoof,
             foot=lambda m, b, x, z, d: [m.cube(b, "hoof", (x + k * 1.45 - 1.4, 0, z - 4.2), (x + k * 1.45 + 1.4, 3, z + 2.4), soft(HORN, 1.4)) for k in (-1, 1)])
m = v.m

# ---------------------------------------------------------------- body: a barrel in a guard's coat
m.bevel("body", "belly", (-8.4, 8, -6), (8.4, 18, 7), 2.6, coat("be"))
m.bevel("chest", "chest", (-9, 16.6, -6.2), (9, 28, 6.6), 2.8, coat("ch"))
m.bevel("chest", "hump", (-6, 25.4, -2), (6, 31, 7), 2.2, coat("hu"))
CREST = [".ggggg.", "gGGGGGg", "gGbGbGg", "gGGGGGg", "gGbbbGg", ".gGGGg.", "..ggg.."]
def plate(f, p, u, v_, w, hh):
    if u in (0, w - 1) or v_ in (0, hh - 1): return pick(TRIM, 3 if v_ == 0 else 2)
    return pick(NAVY, 2.4 - 1.2 * v_ / hh + (.8 if (u + v_) % 6 == 0 else 0))
m.cube("chest", "breastplate", (-5, 16.8, -7), (5, 26, -6), art(CREST, {"g": pick(TRIM, 1), "G": pick(TRIM, 3), "b": pick(NAVY, 0)}, plate, center=True))
m.cube("body", "belt", (-8.8, 14, -6.5), (8.8, 16.6, 7.4), metal(ramp("3b241c", "573426", "7a4b32", "9c6844", "c08b5e"), 1.6))
m.cube("body", "buckle", (-1.8, 13.6, -7), (1.8, 17, -6.3), lambda f, p, u, v_, w, hh: pick(NAVY, 0) if 1 < u < w - 2 and 1 < v_ < hh - 2 else pick(TRIM, 3 if u == 0 or v_ == 0 else 2))
for nm, z in (("front", -6.4), ("back", 7.2)):
    m.bone(f"tabard_{nm}", (0, 14.4, z), "body")
    m.cube(f"tabard_{nm}", "tabard", (-5, 3.6, z - .4), (5, 14.6, z + .4), edged(coat("tb"), TRIM, 3, 1, ("bottom", "left", "right")))
for d, nm in SIDES:
    m.cube(f"arm_{nm}", "pauldron", (10 * d - 3.8, 23.6, -3.2), (10 * d + 3.8, 28.2, 4.4), edged(cloth(NAVY, "pd", 2.4), TRIM, 3, 1, ("bottom",)), rot=("z", -22.5 * d))
    m.cube(f"fore_{nm}", "bracer", (10 * d - 2.9, 10.4, -2.3), (10 * d + 2.9, 14, 3.5), metal(NAVY, 2.2))
m.bone("tail", (0, 13, 7), "body")
m.cube("tail", "tail", (-.7, 4, 7), (.7, 13.4, 8.4), soft(HIDE_, 2))
m.bone("tail_tuft", (0, 4.4, 7.7), "tail")
m.cross("tail_tuft", "tuft", (0, 7.7), 1.6, .4, 5, fringe(HIDE_, "tt", 1.4, .5))

# ---------------------------------------------------------------- head: low, long, with very wide horns
m.bevel("h_head", "skull", (-5.8, 25.4, -9), (5.8, 34, 1), 1.9, soft(HIDE_, 2.4, "sk"))
def snout(f, p, u, v_, w, hh):
    if f == "north" and 2 <= v_ <= 3 and (2 <= u <= 4 or w - 5 <= u <= w - 3): return pick(HIDE_, 0)
    if f == "north" and v_ == hh - 3 and 3 < u < w - 4: return pick(HIDE_, 1)
    return soft(MUZ, 2.6)(f, p, u, v_, w, hh)
m.cube("h_head", "snout", (-4.4, 23.6, -13), (4.4, 29.2, -8), snout)
m.cube("h_head", "bridge", (-2.4, 28.4, -11.4), (2.4, 31.6, -8.4), soft(HIDE_, 2.6), rot=("x", 22.5))
m.cube("h_head", "nose_ring", (-1.2, 23, -13.7), (1.2, 25.6, -12.9), lambda f, p, u, v_, w, hh: CLEAR if f in ("north", "south") and 0 < u < w - 1 and v_ < hh - 1 else pick(TRIM, 3))
OX = ["wkkkw............wkkkw", "wKkkw............wKkkw", "wkkkw............wkkkw", "wkkkw............wkkkw", "wwwww............wwwww"]
m.plane("h_head", "face", (-5.5, 28.8, -9.04), (5.5, 31.3, -9.04), art(OX, {"k": pick(INK, 0), "K": pick(WHITE, 4), "w": pick(MUZ, 4)}))
v.face(-9.06, (4.25, 30.05), lambda f, p, u, v_, w, hh: pick(INK, 1) if v_ == hh - 1 else pick(HIDE_, 3), brow=(3, 32, HIDE_[:1] * 5), mouth=(0, 24.8, 2.4, 1.6, -13.06), size=(2.4, 2.4))
for d, nm in SIDES:
    m.bone(f"ear_{nm}", (5.6 * d, 30.6, -3), "h_head")
    lo, hi = sorted((5.2 * d, 11 * d))
    m.cube(f"ear_{nm}", "ear", (lo, 28.8, -3.8), (hi, 31.6, -2.6), lambda f, p, u, v_, w, hh: pick(BLUSH, 1) if f == "north" and 1 < u < w - 2 and 0 < v_ < hh - 1 else soft(HIDE_, 2.4)(f, p, u, v_, w, hh), rot=("z", -22.5 * d), origin=(5.6 * d, 30.6, -3))
    def horn(i): return lambda f, p, u, v_, w, hh: pick(HORN, 1 + i * .75 + (.7 if f == "up" or v_ == 0 else 0) - (1 if int(abs(p[0]) * 1) % 3 == 0 and i < 3 else 0))
    m.bone(f"horn_{nm}", (4.6 * d, 33, -3), "h_head")
    # four pieces along an arc: out, out and up, up, tip
    x0, y0, segs = 4, 33, [(0, 5.4, 2.1), (22.5, 5.2, 1.75), (45, 4.8, 1.35), (90, 4.2, .9)]
    for i, (a, ln, r) in enumerate(segs):
        lo, hi = sorted((x0 * d, (x0 + ln + .7) * d))
        m.cube(f"horn_{nm}", f"horn_{i}", (lo, y0 - r, -3 - r), (hi, y0 + r, -3 + r), horn(i), rot=("z", a * d) if a else None, origin=(x0 * d, y0, -3))
        x0, y0 = x0 + ln * math.cos(math.radians(a)), y0 + ln * math.sin(math.radians(a))
# small cone hat of the old country guards, on a string
m.bone("hat", (0, 33.8, -4), "h_head")
def lacquer(f, p, u, v_, w, hh): return pick(TRIM, 2.4) if v_ >= hh - 2 else pick(COAT, 2.8 - (v_ % 4 == 3) * 1.1 + (v_ < 2))
m.skirt("hat", "cone", (0, -4), 39.4, 34, (1.4, 1.4), lacquer, angle=45, inner=lambda f, p, u, v_, w, hh: pick(HORN, 1))
m.cube("hat", "cone_tip", (-1.5, 39, -5.5), (1.5, 40.4, -2.5), metal(TRIM, 2.4))
m.cube("hat", "spike", (-.6, 40.2, -4.6), (.6, 42.4, -3.4), metal(TRIM, 3))
m.cube("hat", "hat_core", (-3.4, 33.4, -7.4), (3.4, 36.6, -.6), flat(HORN, .6))
m.bone("tassel", (0, 41.6, -4), "hat")
m.cross("tassel", "tassel", (0, -4), 1.7, 37, 42, fringe(RED, "hat", 2.8, .4))

# ---------------------------------------------------------------- halberd: planted on the ground, a top-level prop
PX, PZ = 13.6, -8.5
m.bone("spear", (PX, 0, PZ))
m.cube("spear", "shaft_low", (PX - .8, 0, PZ - .8), (PX + .8, 24, PZ + .8), wood(DARKWOOD, "sh", 1, 3, 2.6), skip=("up",))
m.cube("spear", "shaft_high", (PX - .7, 24, PZ - .7), (PX + .7, 44, PZ + .7), wood(DARKWOOD, "sj", 1, 3, 2.6), skip=("down",))
m.cube("spear", "ferrule", (PX - 1.1, 0, PZ - 1.1), (PX + 1.1, 2.4, PZ + 1.1), metal(GREY, 1.6))
m.cube("spear", "grip_wrap", (PX - 1.05, 17, PZ - 1.05), (PX + 1.05, 24, PZ + 1.05), stripes(flat(RED, 2.4), flat(RED, 1), 2, 1))
m.cube("spear", "socket", (PX - 1.3, 42.4, PZ - 1.3), (PX + 1.3, 45, PZ + 1.3), metal(TRIM, 2.4))
def blade(f, p, u, v_, w, hh):
    y, x = (p[1] - 44.6) / 11, abs(p[0] - PX) / 2.6
    lim = .55 + .45 * math.sin(min(1, y * 2.4) * math.pi) if y < .42 else 1.02 * (1 - (y - .42) / .58) ** .8
    if x > lim: return CLEAR
    return pick(GREY, 4 if x > lim - .3 else 1 if x < .16 else 2.6 if p[0] < PX else 1.9)
m.cube("spear", "blade", (PX - 2.6, 44.6, PZ - .3), (PX + 2.6, 55.6, PZ + .3), blade, skip=("east", "west", "up", "down"))
def crescent(f, p, u, v_, w, hh):
    a, b = p[0] - PX, p[1] - 47
    d, e = math.hypot(a, b), math.hypot(a + 2.2, b)
    return pick(GREY, 4 if d > 4.6 else 2.4) if d < 5.4 and e > 4.9 and a > 0 else CLEAR
m.plane("spear", "crescent", (PX, 41.6, PZ), (PX + 5.6, 52.4, PZ), crescent)
m.bone("spear_tassel", (PX, 43, PZ), "spear")
m.cross("spear_tassel", "tassel", (PX, PZ), 2, 37.6, 43, fringe(RED, "spt", 2.8, .4))

# ---------------------------------------------------------------- effects
m.bone("fx_bubble", (-2.6, 27.6, -13), "h_head")
def bubble(f, p, u, v_, w, hh):
    edge = u in (0, w - 1) or v_ in (0, hh - 1)
    if (u, v_) in ((1, 1), (2, 1), (1, 2)): return pick(SNOT, 4)
    return pick(SNOT, 2.6 if edge else 1.7 if v_ > hh * .6 else 2.2)
blob(m, "fx_bubble", "bubble", (-2.6, 27.4, -15.4), 2.4, bubble, 1)
for i in range(4):
    m.bone(f"fx_bit_{i + 1}", (-2.6, 27.6, -15.2), "h_head")
    m.cube(f"fx_bit_{i + 1}", "bit", (-3.1, 27.1, -15.7), (-2.1, 28.1, -14.7), flat(SNOT, 3))
Z_ART = ["zzzzzzz", "....zz.", "...zz..", "..zz...", ".zz....", "zzzzzzz"]
for i in range(3):
    m.bone(f"fx_z_{i + 1}", (-3, 38, -10))
    m.plane(f"fx_z_{i + 1}", "z", (-4.75, 36.5, -10), (-1.25, 39.5, -10), lambda f, p, u, v_, w, hh: pick(TRIM, 4) if Z_ART[v_][u if f == "north" else w - 1 - u] == "z" else CLEAR, glow=False)
for d, nm in SIDES:
    m.bone(f"fx_steam_{nm}", (3 * d, 27, -13.4), "h_head")
    blob(m, f"fx_steam_{nm}", "steam", (3 * d, 27, -15), 1.8, lambda f, p, u, v_, w, hh: pick(GREY, 4 - 1.4 * v_ / hh))
m.bone("fx_shock", (PX, .2, PZ))
m.plane("fx_shock", "shock", (PX - 9, .2, PZ - 9), (PX + 9, .2, PZ + 9), disc(flat(TRIM, 3.4), (PX, 0, PZ), 8.8, inner=7.6))
m.bone("fx_bang", (0, 46, -6))
m.cube("fx_bang", "bang", (-1.1, 47, -7), (1.1, 53, -5), flat(TRIM, 3.4), glow=True); m.cube("fx_bang", "bang_dot", (-1.1, 44, -7), (1.1, 46, -5), flat(TRIM, 3.4), glow=True)

# ================================================================ motion
FX = ["fx_bubble", "fx_shock", "fx_bang", "fx_steam_r", "fx_steam_l"] + [f"fx_bit_{i + 1}" for i in range(4)] + [f"fx_z_{i + 1}" for i in range(3)]
GRIP_Y = 20.5
def spear(c, *lean):
    """The spear stands on its foot and tilts: keys (t, (x, z) degrees, lift)."""
    ang, lift = curve([(k[0], (k[1][0], 0, k[1][1]), *k[3:4]) for k in lean], c.length, c.loop), curve([(k[0], k[2], *k[3:4]) for k in lean], c.length, c.loop)
    c.place("spear", lambda t: ((PX, lift(t)[1], PZ), ang(t)))
def on_spear(c, slide=lambda t: 0):
    """Right hoof stays on the shaft wherever the spear goes."""
    def target(t):
        M, R, P = c.world("spear", min(c.n, round(t * RATE)))
        g = c.point("spear", (PX, GRIP_Y - slide(t), PZ), t)
        return g, R @ hand((0, 1, 0), (-.75, 0, -.65))
    c.reach(v.arms["r"], target=target)
HIP = ((-11.4, 14.2, -3), (.4, .5, -1), (.75, -.6, -.1))      # left hoof on the belt
def soft_parts(c):
    c.dangle("ear_r", (11, 29, -3), 90, 6, limit=30).dangle("ear_l", (-11, 29, -3), 90, 6, limit=30)
    c.dangle("tassel", (0, 37, -4), 60, 5).dangle("spear_tassel", (PX, 38, PZ), 45, 5)
    c.dangle("tabard_front", (0, 3.6, -6.4), 60, 6, limit=14).dangle("tabard_back", (0, 3.6, 7.2), 60, 6, limit=14).dangle("tail_tuft", (0, 0, 7.7), 60, 5)

# ---------------------------------------------------------------- idle: at attention, eyes already heavy
L = 5.0
c = v.clip("idle", L, True)
c.bend("chest", (0, (0, 0, 0))); c.sway("chest", rot=(1.6, 0, 0), cycles=2); c.sway("body", pos=(0, .2, 0), cycles=2, phase=.1)
c.bend("h_head", (0, (4, 0, 0)), (1.2, (4, 16, 0)), (2.0, (4, 16, 0)), (3.2, (4, -14, 0)), (4.0, (4, -14, 0)), (L, (4, 0, 0)))
c.scale(("lid_r", "lid_l"), (0, (1, .45, 1)), (1.0, (1, .45, 1)), (1.1, 1), (1.2, (1, .4, 1)), (2.9, (1, .5, 1)), (3.0, 1), (3.15, (1, .5, 1)), (L, (1, .45, 1)))
c.rot("ear_l", (0, (0, 0, 0)), (2.2, (0, 0, 0)), (2.3, (0, 0, 20)), (2.45, (0, 0, -10)), (2.6, (0, 0, 0)), (L, (0, 0, 0)))
c.sway("tail", rot=(0, 0, 16), cycles=2); c.scale("mouth", (0, 0)); v.stand(c); spear(c, (0, (0, 0), 0)); on_spear(c); c.reach(v.arms["l"], (0, *HIP)); c.hide(*FX); soft_parts(c); c.done()

# ---------------------------------------------------------------- doze: nod, nod, asleep on the spear, pop, awake
L = 10.4
POP = 7.0
c = v.clip("doze", L, True)
c.bend("body", (0, (0, 0, 0)), (2.4, (2, 0, -1)), (4.2, (3, 0, -5)), (5.6, (4, 0, -8)), (POP, (4, 0, -9)), (POP + .15, (-6, 0, 0)), (7.6, (-2, 0, 0)), (L, (0, 0, 0)))
c.pos("body", (0, (0, 0, 0)), (2.4, (0, -.2, 0)), (4.2, (1, -.7, 0)), (5.6, (1.8, -1.2, 0)), (POP, (2, -1.4, 0)), (POP + .12, (0, 1.4, 0)), (POP + .3, (0, -.5, 0)), (7.6, (0, 0, 0)), (L, (0, 0, 0)))
c.bend("chest", (0, (0, 0, 0)), (1.4, (4, 0, 0)), (1.75, (-1, 0, 0)), (2.9, (9, 0, -2)), (3.25, (2, 0, 0)), (4.4, (7, 0, -6)), (5.2, (9, 0, -7)), (6.0, (4, 0, -7)), (6.8, (9, 0, -8)), (POP, (9, 0, -8)), (POP + .15, (-10, 0, 0)), (7.6, (-5, 0, 0)), (9.4, (-3, 0, 0)), (L, (0, 0, 0)))
# each nod sinks further and is caught later
c.bend("h_head", (0, (4, 0, 0)), (.6, (6, 0, 0)), (1.45, (20, 0, -4)), (1.6, (22, 0, -4), "in"), (1.8, (0, 0, 0), "out"), (2.2, (5, 0, 0)), (3.0, (20, 0, -12)), (3.12, (23, 0, -13), "in"), (3.35, (0, 0, 3), "out"), (3.7, (6, 0, 0)), (4.6, (10, 8, -24)), (5.3, (13, 8, -27)), (6.0, (7, 8, -25)), (6.8, (14, 8, -28)), (POP, (14, 8, -28)),
       (POP + .15, (-16, 0, 0), "out"), (7.5, (-4, 0, 0)), (7.75, (0, 48, 0)), (8.1, (0, 48, 0)), (8.35, (0, -48, 0)), (8.75, (0, -48, 0)), (9.1, (-6, 0, 0)), (9.5, (-6, 0, 0)), (L, (4, 0, 0)))
LID = lambda y: (1, y, 1)
c.scale(("lid_r", "lid_l"), (0, LID(.45)), (1.3, LID(1)), (1.65, LID(1)), (1.75, LID(.25)), (2.1, LID(.5)), (2.8, LID(1)), (3.2, LID(1)), (3.3, LID(.2)), (3.8, LID(.6)), (4.3, LID(1)), (POP, LID(1)), (POP + .05, LID(0)), (8.0, LID(0)), (8.15, LID(1)), (8.25, LID(0)), (9.0, LID(.2)), (L, LID(.45)))
c.pos(("brow_r", "brow_l"), (0, (0, -.3, 0)), (1.6, (0, 0, 0)), (1.8, (0, .8, 0)), (2.4, (0, 0, 0)), (4.4, (0, .4, 0)), (POP, (0, .4, 0)), (POP + .1, (0, 1.5, 0)), (7.6, (0, 1, 0)), (8.9, (0, -.6, 0)), (L, (0, -.3, 0)))
c.scale("mouth", (0, 0), (5.0, 0), (5.4, (1, .5, 1)), (6.0, (.8, .2, 1)), (6.7, (1, .6, 1)), (POP, (1, .6, 1)), (POP + .08, (1.5, 1.4, 1)), (7.5, (1.2, 1, 1)), (7.7, 0), (L, 0))
c.sway("chest", rot=(1, 0, 0), cycles=5); c.sway("tail", rot=(0, 0, 12), cycles=3)
hop = lambda y: [(0, (0, 0, 0)), (POP, (0, 0, 0)), (POP + .12, (0, y, 0)), (POP + .28, (0, 0, 0)), (L, (0, 0, 0))]
v.stand(c, r=hop(1.6), l=hop(2.4))
spear(c, (0, (0, 0), 0), (1.4, (0, 0), 0), (2.9, (-2, 3), 0), (4.4, (-4, 6), 0), (5.6, (-5, 9), 0), (POP, (-5, 10), 0), (POP + .12, (2, -3), 2.4, "out"), (POP + .28, (0, 0), 0, "in"), (POP + .4, (0, 1.5), 0), (7.7, (0, 0), 0), (L, (0, 0), 0))
SL = curve([(0, 0), (2.8, 0), (4.4, 2.4), (6.8, 5), (POP, 5), (POP + .15, 0), (L, 0)])
on_spear(c, lambda t: SL(t)[0])
SALUTE = ((-6.4, 34.6, -9.6), (.1, .35, -1), (.9, .5, 0))
c.reach(v.arms["l"], (0, *HIP), (2.4, *HIP), (4.4, (-12, 11.6, -3), (0, 0, -1), (.1, -1, -.1)), (POP, (-12.4, 11, -5), (0, 0, -1), (.1, -1, -.2)), (POP + .2, (-19, 25, -5), (0, .8, -1), (-.8, .5, -.3)), (7.6, (-15, 18, -6), (.2, .5, -1), (-.2, -.6, -.4)), (8.8, (-12.4, 15, -5), (.2, .5, -1), (.4, -.8, -.2)), (9.1, *SALUTE), (9.5, *SALUTE), (L, *HIP))
c.pos("hat", (0, (0, 0, 0)), (4.0, (0, 0, 0)), (4.8, (0, 0, .4)), (POP, (0, 0, .6)), (POP + .12, (0, 5, 0)), (POP + .32, (0, 0, 0), "in"), (POP + .4, (0, .8, 0)), (POP + .5, (0, 0, 0)), (L, (0, 0, 0)))
c.rot("hat", (0, (0, 0, 0)), (4.0, (0, 0, 0)), (4.8, (4, 0, -5)), (POP, (6, 0, -7)), (POP + .2, (12, 0, -8)), (POP + .5, (0, 0, 0)), (L, (0, 0, 0)))
# bubble breathes with the snore, one size bigger each time
c.scale("fx_bubble", (0, 0), (4.5, 0, "hold"), (5.2, .7), (5.5, .5), (6.1, 1.05), (6.4, .8), (6.95, 1.75), (POP, 1.9), (POP + .05, 0, "linear"), (L, 0))
c.sway("fx_bubble", rot=(0, 0, 5), cycles=6)
for i in range(4):
    a = i * math.pi / 2 + .6
    b = f"fx_bit_{i + 1}"
    c.pos(b, (0, (0, 0, 0)), (POP, (0, 0, 0), "hold"), (POP + .35, (6 * math.cos(a), 5 * math.sin(a) - 1, -3), "out"), (POP + .5, (0, 0, 0), "hold"), (L, (0, 0, 0)))
    c.scale(b, (0, 0), (POP, 1.2, "hold"), (POP + .35, 0), (L, 0))
for i in range(3):
    t0 = 4.7 + i * .7
    b = f"fx_z_{i + 1}"
    c.pos(b, (0, (0, 0, 0)), (t0, (0, 0, 0), "hold"), (t0 + 1.3, (-5 - i, 11, 0)), (min(t0 + 1.4, 9), (0, 0, 0), "hold"), (L, (0, 0, 0)))
    c.rot(b, (0, (0, 0, 0)), (t0, (0, 0, 14), "hold"), (t0 + .65, (0, 0, -12)), (t0 + 1.3, (0, 0, 12)), (L, (0, 0, 0)))
    c.scale(b, (0, 0), (t0, 0, "hold"), (t0 + .25, 1.1), (min(t0 + 1.0, POP - .05), 1.7 + .2 * i), (min(t0 + 1.3, POP), 0), (L, 0))
c.scale("fx_bang", (0, 0), (POP + .02, 0, "hold"), (POP + .12, (1.2, 1.4, 1.2), "out"), (POP + .25, 1), (7.65, 1), (7.75, 0), (L, 0))
c.hide("fx_shock", "fx_steam_r", "fx_steam_l"); soft_parts(c); c.done()

# ---------------------------------------------------------------- sleep: the middle of his nap by itself, for a guard that players may sneak past
L = 3.6
c = v.clip("sleep", L, True)
c.bend("body", (0, (4, 0, -8))); c.pos("body", (0, (1.8, -1.2, 0)), (1.7, (1.8, -1.6, 0)), (L, (1.8, -1.2, 0)))
c.bend("chest", (0, (9, 0, -7)), (1.4, (3, 0, -7)), (2.0, (4, 0, -7)), (L, (9, 0, -7)))
c.bend("h_head", (0, (14, 8, -28)), (1.5, (7, 8, -25)), (2.1, (8, 8, -25)), (L, (14, 8, -28)))
c.scale(("lid_r", "lid_l"), (0, LID(1))); c.pos(("brow_r", "brow_l"), (0, (0, .4, 0)))
c.scale("mouth", (0, (1, .6, 1)), (1.4, (.8, .2, 1)), (L, (1, .6, 1))); c.sway("tail", rot=(0, 0, 9), cycles=1)
c.pos("hat", (0, (0, 0, .5))); c.rot("hat", (0, (5, 0, -6)))
v.stand(c); spear(c, (0, (-5, 9), 0)); on_spear(c, lambda t: 3.6)
c.reach(v.arms["l"], (0, (-12, 11.6, -3), (0, 0, -1), (.1, -1, -.1)), (1.7, (-12.2, 11, -3.4), (0, 0, -1), (.1, -1, -.1)), (L, (-12, 11.6, -3), (0, 0, -1), (.1, -1, -.1)))
c.scale("fx_bubble", (0, 1.05), (1.5, .55), (L, 1.05)); c.sway("fx_bubble", rot=(0, 0, 5), cycles=2)
for i in range(3):
    t0, b = .1 + 1.15 * i, f"fx_z_{i + 1}"
    c.pos(b, (0, (0, 0, 0)), (t0, (0, 0, 0), "hold"), (t0 + 1.1, (-5 - i, 11, 0)), (t0 + 1.15, (0, 0, 0), "hold"), (L, (0, 0, 0)))
    c.rot(b, (0, (0, 0, 0)), (t0, (0, 0, 14), "hold"), (t0 + .55, (0, 0, -12)), (t0 + 1.1, (0, 0, 12)), (L, (0, 0, 0)))
    c.scale(b, (0, 0), (t0, 0, "hold"), (t0 + .25, 1.1), (t0 + .85, 1.7 + .2 * i), (t0 + 1.1, 0), (L, 0))
c.hide("fx_shock", "fx_steam_r", "fx_steam_l", "fx_bang", *[f"fx_bit_{i + 1}" for i in range(4)]); soft_parts(c); c.done()

# ---------------------------------------------------------------- salute: a proper salute, a little late
L = 2.6
c = v.clip("salute", L)
c.scale(("lid_r", "lid_l"), (0, LID(.45)), (.3, LID(.45)), (.4, LID(1)), (.55, LID(0)), (1.9, LID(0)), (L, LID(.45)))
c.bend("chest", (0, (0, 0, 0)), (.5, (4, 0, 0)), (.75, (-8, 0, 0)), (1.7, (-7, 0, 0)), (L, (0, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), (.45, (10, 0, 0)), (.75, (-8, 0, 0)), (1.5, (-8, 0, 0)), (1.75, (6, 0, 0)), (2.0, (0, 0, 0)), (L, (4, 0, 0)))
c.pos("body", (0, (0, 0, 0)), (.5, (0, -.8, 0)), (.75, (0, .5, 0)), (1, (0, .2, 0)), (L, (0, 0, 0))); c.pos(("brow_r", "brow_l"), (0, (0, -.3, 0)), (.6, (0, 1, 0)), (1.8, (0, .6, 0)), (L, (0, -.3, 0)))
c.scale("mouth", (0, 0), (.8, 0), (1.0, (1.4, .8, 1)), (1.6, (1.4, .6, 1)), (1.9, 0)); c.sway("tail", rot=(0, 0, 22), cycles=2); v.stand(c)
spear(c, (0, (0, 0), 0), (.5, (0, 0), 0), (.65, (0, 0), 2), (.75, (0, 0), 0, "in"), (L, (0, 0), 0)); on_spear(c)
c.reach(v.arms["l"], (0, *HIP), (.4, *HIP), (.6, (-13, 25, -10), (.1, .4, -1), (.2, .9, -.2)), (.8, *SALUTE), (1.6, *SALUTE), (1.8, (-10, 28, -12), (.1, .4, -1), (.4, .8, -.5)), (L, *HIP))
c.hide(*FX); soft_parts(c); c.done()

# ---------------------------------------------------------------- halt: "Halt!" three blows of the spear, steam from the nose
L = 3.6
c = v.clip("halt", L)
BLOWS = (.6, 1.2, 1.8)
c.scale(("lid_r", "lid_l"), (0, LID(.45)), (.25, LID(0)), (2.9, LID(0)), (3.1, LID(.9)), (L, LID(.45)))
c.bend("body", (0, (0, 0, 0)), *[(t + o, (a, 0, 0)) for t in BLOWS for o, a in ((-.22, -4), (.02, 6), (.2, 1))], (2.4, (8, 0, 0)), (2.9, (6, 0, 0)), (L, (0, 0, 0)))
c.pos("body", (0, (0, 0, 0)), *[(t + o, (0, a, 0)) for t in BLOWS for o, a in ((-.22, .5), (.02, -1.4), (.2, 0))], (L, (0, 0, 0)))
c.bend("chest", (0, (0, 0, 0)), *[(t + o, (a, 0, 0)) for t in BLOWS for o, a in ((-.2, -8), (.05, 9), (.24, 1))], (2.2, (-6, 0, 0)), (2.45, (14, 0, 0)), (2.9, (10, 0, 0)), (L, (0, 0, 0)))
c.bend("h_head", (0, (4, 0, 0)), *[(t + o, (a, 0, 0)) for t in BLOWS for o, a in ((-.18, -8), (.08, 12), (.26, 2))], (2.2, (-14, 0, 0)), (2.45, (14, 0, 0)), (2.9, (12, 0, 0)), (L, (4, 0, 0)))
c.pos(("brow_r", "brow_l"), (0, (0, -.3, 0)), (.3, (0, -.8, 0)), (3, (0, -.8, 0)), (L, (0, -.3, 0)))
for d, s in SIDES: c.rot(f"brow_{s}", (0, (0, 0, 0)), (.3, (0, 0, 20 * d)), (3, (0, 0, 20 * d)), (L, (0, 0, 0)))
v.stand(c, l=[(0, (0, 0, 0)), (.35, (-1, 2.4, 0)), (.6, (-1.6, 0, 0), "in"), (3.0, (-1.6, 0, 0)), (3.3, (-.6, 1.2, 0)), (L, (0, 0, 0))])
spear(c, (0, (0, 0), 0), *[x for t in BLOWS for x in ((round(t - .2, 2), (0, 0), 6, "out"), (t, (0, 0), 0, "in"), (round(t + .1, 2), (0, 0), 0))], (2.2, (0, 0), 0), (2.45, (-24, 0), 1.4, "out"), (2.95, (-24, 0), 1.4), (3.35, (0, 0), 0), (L, (0, 0), 0)); on_spear(c)
PUSH = ((-9, 24, -16), (.6, .2, 0), (0, 1, -.15))
c.reach(v.arms["l"], (0, *HIP), (2.1, *HIP), (2.3, (-11, 22, -6), (.6, .2, 0), (0, 1, -.15)), (2.5, *PUSH), (2.95, *PUSH), (L, *HIP))
c.scale("mouth", (0, 0), (2.3, 0), (2.45, (1.6, 1.6, 1)), (2.9, (1.5, 1.3, 1)), (3.05, 0))
ks = [(0, 0)]
for t in BLOWS: ks += [(t, 0, "hold"), (t + .05, .3, "linear"), (round(t + .45, 2), 1.5, "out"), (round(t + .5, 2), 0, "linear")]
c.scale("fx_shock", *ks, (L, 0))
for d, s in SIDES:
    c.scale(f"fx_steam_{s}", (0, 0), (2.42, 0, "hold"), (2.5, .7, "out"), (2.8, 1.6), (3.1, 0), (L, 0)); c.pos(f"fx_steam_{s}", (0, (0, 0, 0)), (2.42, (0, 0, 0), "hold"), (3.1, (7 * d, -2, -7), "out"), (L, (0, 0, 0), "hold"))
c.sway("tail", rot=(0, 0, 20), cycles=2)
c.hide(*[f for f in FX if f not in ("fx_shock", "fx_steam_r", "fx_steam_l")]); soft_parts(c); c.done()
# ---------------------------------------------------------------- the tree in the file
v.save("""
hitbox [22 44 30]
waist = body
  torso = chest
    hi_head = h_head + horn_r + horn_l
      helmet = hat
        tassel
      eyelids = lid_r + lid_l
      right_brow = brow_r
      left_brow = brow_l
      mouth
      right_ear = ear_r
      left_ear = ear_l
      snot_bubble = fx_bubble
      bubble_pop
        bit = fx_bit_1
        bit2 = fx_bit_2
        bit3 = fx_bit_3
        bit4 = fx_bit_4
      right_steam = fx_steam_r
      left_steam = fx_steam_l
    right_arm = arm_r
      right_forearm = fore_r
        right_hand = hand_r
    left_arm = arm_l
      left_forearm = fore_l
        left_hand = hand_l
    tag_name @ 0 49 0
  coat_front = tabard_front
  coat_back = tabard_back
  tail
    tail_tuft
  right_leg = leg_r
    right_shin = shin_r
      right_hoof = foot_r
  left_leg = leg_l
    left_shin = shin_l
      left_hoof = foot_l
spear
  spear_tassel
  ground_shock = fx_shock
alarm_mark = fx_bang
sleeping
  z = fx_z_1
  z2 = fx_z_2
  z3 = fx_z_3
""", restless=("tail", "tail_tuft", "tassel", "spear_tassel", "coat_front", "coat_back", "right_ear", "left_ear"))

"""Toad drummer. In a Vietnamese folk tale the toad beats the drum at heaven's gate until it rains; this one
still practises. Run `python3 -B npc_drummer.py`."""
import math

from npc_base import *

SKIN_ = ramp("2f4a2c", "456a35", "648c40", "8cad52", "b9cd76")
BELLY = ramp("a08a4e", "c7b168", "e2d08c", "f1e5b0", "fbf6d6")
WART = ramp("5a4a28", "7d6a34", "a08c44", "bda95c", "d6c67e")
SASH = ramp("6b1a2b", "94252f", "c23a35", "de6145", "f39468")
SHORTS = ramp("2a2f57", "3a4480", "5463a8", "7b8ccb", "aebde6")
DRUMRED = ramp("571425", "7f1f2b", "aa3130", "cc5040", "e87f5c")
HIDE = ramp("9c7a55", "c5a377", "e2c89c", "f0dfbb", "faf1da")
RAIN = ramp("3a76b8", "5a9bd4", "8cc2e8", "bfe1f5", "eaf8ff")
CLOUD = ramp("4a5070", "656d8e", "8790ad", "aab3c9", "ced5e2")

def warty(f, p, u, v_, w, hh):
    for i in range(5):
        x, y = h("wx", f, i) * w, h("wy", f, i) * hh
        d = math.hypot(u + .5 - x, v_ + .5 - y)
        if w > 7 and hh > 5 and d < 1.5: return pick(WART, 3 if d < .8 else 1.8)
    return soft(SKIN_, 2.2, "sk")(f, p, u, v_, w, hh)

def webbed(m, bone, x, wy, z, d):
    """Broad hand with three round fingertips."""
    m.cube(bone, "palm", (x - 1.5, wy - 2.6, z - 1.8), (x + 1.5, wy + .4, z + 1.8), soft(SKIN_, 2.6))
    for k in (-1, 0, 1): m.cube(bone, "finger", (x - .8, wy - 4, z + k * 1.7 - .8), (x + .8, wy - 2.2, z + k * 1.7 + .8), soft(SKIN_, 3.2))

v = Villager("npc_drummer", hip=6.4, waist=10, shoulder=(8.6, 14.8, 1), neck=(0, 15.4, 1), leg=(5, 4.2), arm=(3.8, 3.4), reach=(6.4, 6.4),
             stance=6.4, depth=2, sleeve=soft(SKIN_, 2.3), trouser=soft(SKIN_, 2), palm=webbed,
             foot=lambda m, b, x, z, d: [m.cube(b, "foot", (x - 2, 0, z - 4), (x + 2, 1.8, z + 2), soft(SKIN_, 2.4))] + [m.cube(b, "toe", (x + k * 2.2 - 1, 0, z - 6.2), (x + k * 2.2 + 1, 1.4, z - 3.2), soft(SKIN_, 3.2)) for k in (-1, 0, 1)])
m = v.m

# ---------------------------------------------------------------- pear-shaped body
m.bevel("body", "belly", (-8.4, 3.4, -5), (8.4, 12, 8), 2.6, lambda f, p, u, v_, w, hh: pick(BELLY, 2.6 - (v_ % 5 == 4) * .9) if f == "north" and abs(p[0]) < 5.4 else cloth(SHORTS, "sh", 2.4)(f, p, u, v_, w, hh) if p[1] < 7.6 else warty(f, p, u, v_, w, hh))
m.bevel("chest", "chest", (-7.4, 10.4, -4), (7.4, 17, 6.6), 2.2, lambda f, p, u, v_, w, hh: pick(BELLY, 2.8) if f == "north" and abs(p[0]) < 4.8 else warty(f, p, u, v_, w, hh))
m.cube("body", "sash", (-8.8, 6.8, -5.4), (8.8, 9.2, 8.4), cloth(SASH, "sash", 2.4))
m.bone("sash_end", (-6, 8, -5.6), "body")
m.cube("sash_end", "sash_end", (-7.4, 1.4, -6.1), (-4.4, 8.6, -5.4), edged(cloth(SASH, "se", 2.4), GOLD, 3, 1, ("bottom",)))
m.cube("body", "sash_knot", (-7.2, 6.8, -6.4), (-4.6, 9.4, -5.2), cloth(SASH, "kn", 3))

# ---------------------------------------------------------------- head: one wide mouth, eyes on top, throat pouch
m.bone("jaw", (0, 17, 4), "h_head")
def lip(f, p, u, v_, w, hh):
    if f in ("up",): return (120, 36, 52, 255)
    if f == "north" or f in ("east", "west"): return pick(BELLY, 3 if v_ else 1.4)
    return soft(BELLY, 2.4)(f, p, u, v_, w, hh)
m.bevel("jaw", "jaw", (-9, 14.4, -7.4), (9, 18, 5), 2.4, lip)
m.bevel("h_head", "skull", (-9.4, 18, -7.8), (9.4, 23.6, 5.4), 2.6, lambda f, p, u, v_, w, hh: pick(SKIN_, .4) if f in VERT and v_ == hh - 1 else warty(f, p, u, v_, w, hh))
m.plane("h_head", "nostrils", (-2, 20.4, -7.84), (2, 21.4, -7.84), art(["kk....kk", "........"], {"k": pick(SKIN_, 0)}))
m.plane("h_head", "cheeks", (-7, 18.6, -7.86), (7, 20.6, -7.86), art(["bbbb....................bbbb"] * 3, {"b": pick(BLUSH, 1.4)}))
m.bone("pouch", (0, 14.8, -4.6), "jaw")
m.bevel("pouch", "pouch", (-4.6, 10.6, -8), (4.6, 15.4, -2.4), 1.8, soft(BELLY, 3.2))
for d, nm in SIDES:
    x = 5.4 * d
    m.bone(f"eye_{nm}", (x, 23, -1.4), "h_head")
    m.bevel(f"eye_{nm}", "eye_bump", (x - 3, 22.6, -4.4), (x + 3, 28, 1.6), 1.2, warty, axis=2)
    def ball(f, p, u, v_, w, hh, x=x):
        a, b = p[0] - x, p[1] - 25.4
        if math.hypot(a, b) > 2.35: return CLEAR
        if -1.4 < a < -.3 and .5 < b < 1.4: return pick(WHITE, 4)           # one light from the left
        if abs(a) < 1.7 and abs(b) < .85: return pick(INK, 0)                 # a toad has a bar for a pupil
        return pick(GOLD, 3.2 if b > 0 else 2)
    m.plane(f"eye_{nm}", "eyeball", (x - 2.5, 22.9, -4.46), (x + 2.5, 27.9, -4.46), ball)
    m.bone(f"lid_{nm}", (x, 27.9, -4.5), f"eye_{nm}")
    m.plane(f"lid_{nm}", "lid", (x - 2.5, 22.9, -4.52), (x + 2.5, 27.9, -4.52), lambda f, p, u, v_, w, hh, x=x: CLEAR if math.hypot(p[0] - x, p[1] - 25.4) > 2.5 else pick(INK, 1) if v_ > hh - 4 else pick(SKIN_, 3))
    m.bone(f"brow_{nm}", (x, 28, -3.6), f"eye_{nm}")
    m.cube(f"brow_{nm}", "brow", (x - 2.8, 27.6, -5), (x + 2.8, 28.8, -1.6), soft(SKIN_, 1.2))
# a leaf worn as a hat, slightly off centre
m.bone("leaf", (0, 27, 1), "h_head", rot=(-13, 0, -7))
def leaf(f, p, u, v_, w, hh):
    x, z = p[0], p[2] - 1
    d = math.hypot(x * .9, z)
    a = math.atan2(z, x)
    if d > 8.4 + .5 * math.cos(a * 9) or (abs(a + 1.2) < .22 and d > 2): return CLEAR
    vein = abs(math.sin(a * 4.5)) < .12 and d > 1.2
    return pick(SHORTS[:0] or ramp("1f5a3c", "2f7d48", "4ba35a", "80c46c", "bce28c"), (3.6 if vein else 2.6 if d < 6 else 2) - (1.6 if f == "down" else 0))
m.plane("leaf", "leaf", (-9, 29.2, -8), (9, 29.2, 10), leaf)
m.cube("leaf", "leaf_core", (-3.4, 23.4, -2.4), (3.4, 29, 4.4), soft(SKIN_, 1.6))
m.cube("leaf", "leaf_stalk", (-.5, 29, .4), (.5, 32, 1.4), flat(ramp("1f5a3c", "2f7d48", "4ba35a", "80c46c", "bce28c"), 2.4), rot=("z", 22.5))

# ---------------------------------------------------------------- the big drum on its stand
DZ, DT, DR = -15.5, 14.0, 8.0
m.bone("drum", (0, 0, DZ))
def barrel(f, p, u, v_, w, hh):
    y = p[1]
    if y > DT - 2.4 or y < 5: return pick(GOLD, 3.2 if (u % 4) in (1, 2) and v_ % 3 == 1 else 1.4)          # rows of brass nails
    a = math.hypot(across(f, p) - (DZ if f in ("east", "west") else 0), (y - 9.2) * 1.1)
    if f == "north" and 1.5 < a < 2.2 or f == "north" and a < .8: return pick(GOLD, 2.6)
    c = across(f, p)
    return pick(DRUMRED, .6 if (c + 40) % 2.7 < .4 else 2.4 + (h("dr", f, math.floor((c + 40) / 2.7)) - .5) - .8 * abs(y - 9) / 5)
def skin_top(f, p, u, v_, w, hh):
    d = math.hypot(p[0], p[2] - DZ)
    return pick(HIDE, 1.2 if abs(d - 5.8) < .4 else 3.4 if d < 3 else 2.8) if f == "up" else pick(HIDE, 2)
m.drum("drum", "shell_low", (0, DZ), DR - .8, 2.6, 5, barrel)
m.drum("drum", "shell", (0, DZ), DR + .7, 5, DT - 2.2, barrel)
m.drum("drum", "shell_top", (0, DZ), DR - .4, DT - 2.4, DT - .4, barrel)
for d in (-1, 1):
    m.cube("drum", "stand", (d * 7 - 1, 0, DZ - 7), (d * 7 + 1, 3, DZ + 7), wood(DARKWOOD, "ds", 2, 3, 2.4))
    m.cube("drum", "stand_x", (-7.6, 1, DZ + d * 6 - .8), (7.6, 2.6, DZ + d * 6 + .8), wood(DARKWOOD, "dx", 0, 3, 2))
m.bone("skin", (0, DT - .5, DZ), "drum")
m.drum("skin", "skin", (0, DZ), DR, DT - .6, DT, skin_top)
# little gong on a post, for the off beat
m.bone("gong_stand", (15, 0, -9))
m.cube("gong_stand", "post", (14.4, 0, -9.6), (15.6, 23, -8.4), wood(DARKWOOD, "gp", 1, 3, 2.4))
m.cube("gong_stand", "post_foot", (12.4, 0, -11.6), (17.6, 1.6, -6.4), wood(WOOD, "gf", 0, 3, 2), rot=("y", 45))
m.cube("gong_stand", "gong_arm", (10, 22, -9.5), (16, 23.2, -8.5), wood(WOOD, "ga", 0, 3, 2.4))
m.bone("gong", (11, 22, -9), "gong_stand")
m.cube("gong", "gong_cord", (10.8, 19, -9.1), (11.2, 22, -8.9), flat(RED, 2))
def brass(f, p, u, v_, w, hh):
    d = math.hypot(p[0] - 11, p[1] - 15.8)
    return pick(GOLD, 4 if d < 1 else 1.4 if abs(d - 1.6) < .4 else 3 if (p[0] - 11) + (p[1] - 15.8) > 1.4 else 2.4 if d < 3 else 1.4)
m.drum("gong", "gong_plate", (11, 15.8), 3.6, -9.5, -8.5, brass, axis=2)

# sticks in both hands, along the thumb side
for d, nm in SIDES:
    X, Y, Z = v.arms[nm].grip
    m.bone(f"stick_{nm}", (X, Y, Z), f"hand_{nm}")
    m.cube(f"stick_{nm}", "stick", (X - .5, Y - .5, Z - 8.6), (X + .5, Y + .5, Z + 2.4), lambda f, p, u, v_, w, hh: pick(STRAW, 3.2 if u == 0 or v_ == 0 else 2.2))
    m.cube(f"stick_{nm}", "stick_head", (X - 1, Y - 1, Z - 10.4), (X + 1, Y + 1, Z - 8.4), cloth(RED, "sh", 2.6))
STICK = 9.6
# the stick that is tossed is a twin on a loose bone
X, Y, Z = v.arms["r"].grip
m.bone("toss", (X, Y, Z - 4))
m.cube("toss", "stick", (X - .5, Y - .5, Z - 8.6), (X + .5, Y + .5, Z + 2.4), lambda f, p, u, v_, w, hh: pick(STRAW, 3.2 if u == 0 or v_ == 0 else 2.2))
m.cube("toss", "stick_head", (X - 1, Y - 1, Z - 10.4), (X + 1, Y + 1, Z - 8.4), cloth(RED, "sh", 2.6))

# ---------------------------------------------------------------- effects: sound rings, notes, the rain cloud
for i in (1, 2):
    m.bone(f"fx_ring_{i}", (0, DT + .2, DZ))
    m.plane(f"fx_ring_{i}", "ring", (-8, DT + .2, DZ - 8), (8, DT + .2, DZ + 8), disc(flat(HIDE, 3.6), (0, 0, DZ), 7.8, inner=6.9))
CY = 47
m.bone("fx_cloud", (0, CY, -6))
puffy = lambda f, p, u, v_, w, hh: pick(CLOUD, (3.8 if f == "up" else 3 if v_ < 2 else 2 if v_ < hh * .6 else 1) - (1.4 if f == "down" else 0))
for i, (x, y, z, r) in enumerate(((0, 1, 0, 7), (9, -.6, 1, 5), (-9, 0, -1, 5.4), (3, 3.6, 2, 5), (-3, -1, -6, 4.6))): blob(m, "fx_cloud", f"cloud_{i}", (x, CY + y, -6 + z), r, puffy, .62)
DROPS = [(-11, -8), (-6, -13), (-2, -4), (4, -9), (8, -14), (12, -3), (6, 1), (-8, 1), (-13, -2), (1, -14), (-4, 3), (13, -9)]
def fall_of(x, z):
    """How far a drop falls: to the drum, to the leaf on his head, or to the floor."""
    return CY - 6 - DT if math.hypot(x, z - DZ) < 7 else 11.5 if abs(x) < 8 and z > -8 else CY - 7


SHOWERS = {}                                              # drops that land together share a bone; the floor gets two turns
for i, (x, z) in enumerate(DROPS):
    far = fall_of(x, z)
    SHOWERS.setdefault((far, i % 2 if far == CY - 7 else 0), []).append((x, z))
for i, spots in enumerate(SHOWERS.values()):
    m.bone(f"fx_rain_{i + 1}", (0, CY - 4, -6))
    for x, z in spots: m.cube(f"fx_rain_{i + 1}", "rain", (x - .5, CY - 7, z - .5), (x + .5, CY - 3, z + .5), lambda f, p, u, v_, w, hh: pick(RAIN, 4 if v_ > hh - 3 else 2))

# ================================================================ motion
PAL = {"r": (-.55, -.5, -.3), "l": (.55, -.5, -.3)}
def stick_to(s, p, d):
    """Hand pose that puts the stick head on point p while the stick points along d."""
    return tuple(np.array(p, float) - unit(d) * STICK), tuple(unit(d)), PAL[s]
SPOT = {"r": (2.6, DT + .9, DZ + .6), "l": (-2.6, DT + .9, DZ + .6)}
RIM = {"r": (6.6, DT + .9, DZ + 2.6), "l": (-6.6, DT + .9, DZ + 2.6)}
HITD = {"r": (-.35, -.42, -1), "l": (.35, -.42, -1)}
def raised(s, k=1.0):
    d = 1 if s == "r" else -1
    return stick_to(s, (d * (4.4 + 1.6 * k), DT + 4 + 9 * k, DZ + 3 + 2 * k), (-d * .3, .15 + .9 * k, -1))
READY = {s: raised(s, .12) for s in "rl"}
FXN = ["fx_ring_1", "fx_ring_2", "fx_cloud"] + [f"fx_rain_{i + 1}" for i in range(len(SHOWERS))]


def drumming(c, hits):
    """hits = (time, hand, strength, 'skin' or 'rim'). Bakes both arms, the skin and the sound rings."""
    keys = {"r": [(0, *READY["r"])], "l": [(0, *READY["l"])]}
    for t, s, k, where in hits:
        up = max(keys[s][-1][0] + .05, t - (.12 + .1 * k))
        if up < t - .08: keys[s].append((round(up, 2), *raised(s, k)))
        keys[s].append((t, *stick_to(s, (SPOT if where == "skin" else RIM)[s], HITD[s]), "in"))
        keys[s].append((round(t + .05, 2), *stick_to(s, (SPOT if where == "skin" else RIM)[s], HITD[s]), "linear"))
        keys[s].append((round(t + .2, 2), *raised(s, .2 * k), "out"))
    return keys


def beat_marks(c, hits):
    sk = [(0, (1, 1, 1))]
    for t, s, k, where in hits:
        if where == "skin": sk += [(t, (1, 1, 1), "linear"), (t + .05, (1 + .03 * k, 1 - .7 * k, 1 + .03 * k), "linear"), (t + .12, (1, 1 + .5 * k, 1), "linear"), (t + .2, (1, 1, 1), "linear")]
    c.scale("skin", *sk)
    big = [t for t, _, k, where in hits if where == "skin" and k > .8 and t < c.length - .5]
    for i in (0, 1):
        ks, ps = [(0, 0)], [(0, (0, 0, 0))]
        for t in big[i::2]:
            ks += [(t, 0, "hold"), (t + .05, (.4, 1, .4), "linear"), (t + .4, (1.5, 1, 1.5), "out"), (t + .45, 0, "linear")]
            ps += [(t, (0, 0, 0), "hold"), (t + .45, (0, 3, 0), "out"), (t + .5, (0, 0, 0), "linear")]
        c.scale(f"fx_ring_{i + 1}", *ks); c.pos(f"fx_ring_{i + 1}", *ps)


def soft_parts(c):
    c.dangle("leaf", (0, 32, 1), 110, 7, limit=16).dangle("sash_end", (-6, 1.4, -5.8), 45, 5, limit=28)
    c.dangle("eye_r", (5.4, 28, -1.4), 240, 13, limit=12).dangle("eye_l", (-5.4, 28, -1.4), 240, 13, limit=12)


def croak(c, *times, size=1.5):
    ks = [(0, 1)]
    for t in times: ks += [(t, 1), (t + .12, (size, size * .95, size)), (t + .4, (size, size * .95, size)), (t + .6, 1)]
    c.scale("pouch", *ks, (c.length, 1))


# ---------------------------------------------------------------- idle
L = 4.0
c = v.clip("idle", L, True)
c.bend("chest", (0, (4, 0, 0))); c.sway("chest", rot=(1.6, 0, 0), cycles=2); c.sway("body", pos=(0, .2, 0), cycles=2, phase=.1)
c.bend("h_head", (0, (0, 0, 0)), (1, (0, 9, 4)), (1.8, (0, 9, 4)), (2.6, (0, -9, -4)), (3.4, (0, -9, -4)), (L, (0, 0, 0)))
c.blink(("lid_r", "lid_l"), 1.2, 3.1, 3.25); croak(c, .5, 2.5, size=1.25); v.stand(c)
for s in "rl": c.reach(v.arms[s], (0, *READY[s]), (1.4, *raised(s, .2)), (2.8, *raised(s, .06)), (L, *READY[s]))
c.sway("gong", rot=(0, 10, 3), cycles=1); c.hide("toss", *FXN); soft_parts(c); c.done()

# ---------------------------------------------------------------- drumming: two bars of rhythm, a tossed stick, a croak
L = 8.0
B = .5
hits = []
for bar in (0, 2.0, 6.0):
    hits += [(bar + .25, "r", 1, "skin"), (bar + .75, "l", 1, "skin"), (bar + 1.0, "r", .45, "rim"), (bar + 1.25, "l", .45, "rim"), (bar + 1.5, "r", .5, "rim"), (bar + 1.75, "l", .9, "skin")]
hits += [(4.25, "l", 1, "skin"), (4.75, "l", .6, "skin"), (5.25, "l", .6, "skin"), (5.75, "r", 1, "skin"), (5.6, "l", .5, "rim")]
hits = sorted(hits)
c = v.clip("drumming", L, True)
# the whole body plays: weight goes to the hand that hits, a bounce on every beat
c.pos("body", *[(t + o, (dx * (.7 if s == "r" else -.7) * k, dy * k, 0)) for t, s, k, w in hits if k > .55 for o, dx, dy in ((-.13, .3, .5), (0.02, 1, -.9), (.16, .4, 0))])
c.bend("chest", *[(t + o, (a * k, (4 if s == "r" else -4) * k * b, (-3 if s == "r" else 3) * k * b)) for t, s, k, w in hits if k > .55 for o, a, b in ((-.13, -5, -.6), (0.03, 11, 1), (.17, 3, .3))])
c.bend("h_head", (0, (0, 0, 0)), (.3, (8, -6, -4)), (.55, (-2, 0, 0)), (.8, (8, 6, 4)), (1.2, (-4, 8, 6)), (1.8, (8, 6, 4)), (2.0, (-2, 0, 0)), (2.3, (8, -6, -4)), (2.55, (-2, 0, 0)), (2.8, (8, 6, 4)), (3.2, (-4, -8, -6)), (3.8, (8, 4, 3)), (4.05, (-6, -6, 0)),
       (4.4, (-28, -10, 0)), (4.8, (-30, -10, 4)), (5.25, (-16, -8, 0)), (5.5, (-2, -6, 0)), (5.8, (12, 0, 0)), (6.05, (-4, 0, 0)), (6.3, (8, -6, -4)), (6.55, (-2, 0, 0)), (6.8, (8, 6, 4)), (7.2, (-6, 0, 8)), (7.8, (8, 6, 4)), (L, (0, 0, 0)))
c.rot("jaw", *[(0, (0, 0, 0))], *[(t + o, (a, 0, 0)) for t in (3.0, 7.0) for o, a in ((0, 0), (.12, -24), (.4, -22), (.55, 0))], (4.3, (0, 0, 0)), (4.5, (-9, 0, 0)), (5.3, (-9, 0, 0)), (5.6, (0, 0, 0)), (L, (0, 0, 0)))
croak(c, 1.0, 3.0, 7.0, size=1.6)
c.pos(("brow_r", "brow_l"), (0, (0, 0, 0)), (4.2, (0, 0, 0)), (4.4, (0, 1, 0)), (5.4, (0, 1, 0)), (5.8, (0, -.5, 0)), (6.3, (0, 0, 0)), (L, (0, 0, 0)))
c.blink(("lid_r", "lid_l"), 1.3, 3.2, 3.35, 5.85, 7.2, shut=.14)
tap = [(t + o, (0, 0, 0) if o != .12 else (0, 1.1, -.4)) for t in (.25, .75, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75, 4.25, 4.75, 5.25, 5.75, 6.25, 6.75, 7.25) for o in (-.02, .12, .3)]
v.stand(c, l=[(0, (0, 0, 0)), *tap, (L, (0, 0, 0))])
keys = drumming(c, hits)
OUT, IN = 4.15, 5.35                       # the right stick flies between these times
FLY0, FLY1 = (9, 22, -9.4), (9, 22, -9.4)
r = [k for k in keys["r"] if k[0] < 3.95 or k[0] > 5.45]
r += [(3.98, (8, 15, -10), (0, .5, -1), PAL["r"]), (OUT, FLY0, (0, .9, -.6), PAL["r"]), (4.35, (10, 23.6, -8.6), (0, 1, -.3), (-.2, .3, -1)), (4.9, (10.4, 20, -9), (0, 1, -.3), (-.2, .3, -1)), (IN, FLY1, (0, .9, -.6), PAL["r"])]
c.reach(v.arms["r"], *sorted(r, key=lambda k: k[0]), (L, *READY["r"]))
c.reach(v.arms["l"], *keys["l"], (L, *READY["l"]))
def loose(t):
    g0, R0 = c.grip(v.arms["r"], OUT); g1, _ = c.grip(v.arms["r"], IN)
    x = min(1, max(0, (t - OUT) / (IN - OUT)))
    mid0, mid1 = g0 + R0 @ (0, 0, -4), g1 + R0 @ (0, 0, -4)
    return arc(mid0, mid1, 17, x), matrix((-1080 * x, 0, 0)) @ R0
c.place("toss", loose)
c.scale("toss", (0, 0), (OUT, 1, "hold"), (IN, 1, "linear"), (IN + .05, 0, "linear"), (L, 0))
c.scale("stick_r", (0, 1), (OUT, 0, "hold"), (IN, 0, "linear"), (IN + .05, 1, "linear"), (L, 1))
beat_marks(c, hits)
c.sway("gong", rot=(0, 14, 4), cycles=2); c.hide("fx_cloud", *[f"fx_rain_{i + 1}" for i in range(len(SHOWERS))]); soft_parts(c); c.done()

# ---------------------------------------------------------------- croak: one croak, one bow, sticks crossed
L = 2.6
c = v.clip("croak", L)
c.pos("body", (0, (0, 0, 0)), (.3, (0, -1.4, 0)), (.55, (0, .9, 0)), (.75, (0, 0, 0)), (L, (0, 0, 0)))
c.bend("chest", (0, (4, 0, 0)), (.3, (12, 0, 0)), (.6, (-6, 0, 0)), (1.3, (-5, 0, 0)), (1.7, (18, 0, 0)), (2.0, (18, 0, 0)), (L, (4, 0, 0)))
c.bend("h_head", (0, (0, 0, 0)), (.3, (8, 0, 0)), (.6, (-14, 0, 8)), (1.3, (-12, 0, -8)), (1.75, (10, 0, 0)), (L, (0, 0, 0)))
c.rot("jaw", (0, (0, 0, 0)), (.5, (0, 0, 0)), (.65, (-28, 0, 0)), (1.2, (-26, 0, 0)), (1.4, (0, 0, 0)))
croak(c, .6, size=1.9); c.blink(("lid_r", "lid_l"), .3, 1.8, shut=.24); v.stand(c)
for d, s in SIDES: c.reach(v.arms[s], (0, *READY[s]), (.3, *READY[s]), (.6, (d * 11, 25, -7), (-d * .7, 1, -.3), (-d * .2, .4, -1)), (1.3, (d * 11, 25, -7), (-d * .7, 1, -.3), (-d * .2, .4, -1)), (1.75, *raised(s, .3)), (L, *READY[s]))
c.sway("gong", rot=(0, 10, 3), cycles=1); c.hide("toss", *FXN); soft_parts(c); c.done()

# ---------------------------------------------------------------- rain: drums up a cloud, it rains, bliss
L = 7.0
hits = [(round(.3 + i * .25 - .008 * i * i * .5, 2), "rl"[i % 2], .55 + .05 * i, "skin") for i in range(8)]
hits = [(round(t * 20) / 20, s, k, w) for t, s, k, w in hits] + [(2.45, "r", 1.2, "skin"), (2.45, "l", 1.2, "skin")]
c = v.clip("rain", L)
c.pos("body", (0, (0, 0, 0)), (1.2, (0, -.6, 0)), (2.2, (0, .9, 0)), (2.45, (0, -1.6, 0)), (2.7, (0, 0, 0)), (4.2, (0, 0, 0)), (4.5, (0, -.8, 0)), (4.7, (0, 1.4, 0)), (4.9, (0, -.4, 0)), (5.2, (0, 1.2, 0)), (5.4, (0, 0, 0)), (L, (0, 0, 0)))
c.bend("chest", (0, (4, 0, 0)), (1.2, (12, 0, 0)), (2.25, (-10, 0, 0)), (2.45, (18, 0, 0)), (2.8, (0, 0, 0)), (3.4, (-8, 0, 0)), (6.2, (-8, 0, 0)), (L, (4, 0, 0)))
c.bend("h_head", (0, (0, 0, 0)), (.4, (8, 4, 3)), (.8, (8, -4, -3)), (1.2, (8, 4, 3)), (1.6, (8, -4, -3)), (2.25, (-12, 0, 0)), (2.45, (12, 0, 0)), (3.1, (-20, 0, 0)), (3.6, (-26, 0, 6)), (4.6, (-24, 0, -8)), (5.6, (-24, 0, 8)), (6.2, (-18, 0, 0)), (L, (0, 0, 0)))
c.rot("jaw", (0, (0, 0, 0)), (3.4, (0, 0, 0)), (3.7, (-28, 0, 0)), (6, (-26, 0, 0)), (6.3, (0, 0, 0)))
croak(c, 2.5, 6.2, size=1.6); c.blink(("lid_r", "lid_l"), 3.0); 
c.scale("lid_r", (0, 1), (L, 1)); v.stand(c, l=[(0, (0, 0, 0)), (4.4, (0, 0, 0)), (4.7, (0, 2, 0)), (4.9, (0, 0, 0)), (L, (0, 0, 0))], r=[(0, (0, 0, 0)), (4.9, (0, 0, 0)), (5.2, (0, 2, 0)), (5.4, (0, 0, 0)), (L, (0, 0, 0))])
keys = drumming(c, hits)
OPEN = lambda d, y: ((d * 14, y, -7), (d * .5, .9, -.4), (d * .3, .5, -1))
for d, s in SIDES: c.reach(v.arms[s], *keys[s], (3.0, *raised(s, .3)), (3.6, *OPEN(d, 21)), (4.6, *OPEN(d, 24)), (5.2, *OPEN(d, 21)), (5.8, *OPEN(d, 23)), (6.4, *raised(s, .3)), (L, *READY[s]))
beat_marks(c, hits)
c.scale("fx_cloud", (0, 0), (1.6, 0), (2.4, (.4, .4, .4)), (2.5, (.4, .4, .4)), (2.75, (1.15, .9, 1.15)), (3.0, 1), (6.0, 1), (6.5, 0), (L, 0)); c.pos("fx_cloud", (0, (0, 6, 0)), (2.5, (0, 4, 0)), (3, (0, 0, 0)), (4.5, (1.5, 0, 0)), (6, (0, 0, 0)), (6.6, (0, 6, 0)))
for i, (low, _) in enumerate(SHOWERS):
    ps, ss, t = [(0, (0, 0, 0))], [(0, 0)], 2.95 + (i * .15) % .55
    while t < 5.9:
        d_ = .2 + low / 90
        ps += [(t, (0, 0, 0), "hold"), (t + d_, (0, -low, 0), "in"), (t + d_ + .05, (0, 0, 0), "hold")]
        ss += [(t, 0, "hold"), (t + .05, 1, "linear"), (t + d_, 1, "linear"), (t + d_ + .05, 0, "linear")]
        t += .5
    snap = lambda ks: [(round(k[0] * 20) / 20, *k[1:]) for k in ks]
    c.pos(f"fx_rain_{i + 1}", *snap(ps)); c.scale(f"fx_rain_{i + 1}", *snap(ss))
c.sway("gong", rot=(0, 14, 4), cycles=2); c.hide("toss"); soft_parts(c); c.done()
# ---------------------------------------------------------------- the tree in the file
v.save("""
hitbox [22 32 24]
body
  shoulders = chest
    hi_head = h_head
      jaw
        throat = pouch
      lefteye = eye_l
        lefteyelid = lid_l
        lefteyebrow = brow_l
      righteye = eye_r
        righteyelid = lid_r
        righteyebrow = brow_r
      leaf
    leftarm = arm_l
      leftforearm = fore_l
        lefthand = hand_l + stick_l
    rightarm = arm_r
      rightforearm = fore_r
        righthand = hand_r
          stick = stick_r
    tag_name @ 0 37 0
  belt = sash_end
  leftleg = leg_l
    leftshin = shin_l
      leftfoot = foot_l
  rightleg = leg_r
    rightshin = shin_r
      rightfoot = foot_r
stick_in_the_air = toss
drum
  drum_skin = skin
  soundwave = fx_ring_1
  soundwave2 = fx_ring_2
gong_stand
  gong
cloud = fx_cloud
rain
  shower = fx_rain_1
  shower2 = fx_rain_2
  shower3 = fx_rain_3
  shower4 = fx_rain_4
""", restless=("leaf", "belt", "gong", "throat"))

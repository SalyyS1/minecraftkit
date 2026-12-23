"""River Guard crate: falls from the sky, shakes, bursts; prizes orbit and one lands. Clips: idle, open, short.

Run: python3 -B hands_crate.py  ->  ../models/hands_crate.bbmodel and ../models/hands_key.bbmodel

Contract for crate_kit.py: bones `prize` (the winner) and `other_1` .. `other_4` are replaced by the real items in the
game, wherever they hang; bones that start with `tint_` take the colour of the rarity, `shine` stays pale. The front looks north (-Z).
"""
import math

from hands_craft import *

GLOW = ramp("b9b9b9", "d8d8d8", "f2f2f2", "ffffff")       # grey: the game multiplies it with the colour of the rarity


def haze(alpha):
    """Light one can see through. Solid pixels of one colour looked like wood; thin ones mix with what is behind them."""
    return (255, 255, 255, alpha)


W, D, H = 14, 10, 13                                       # half width, half depth, height of the lower part


def planks(f, p, u, v, w, hh):
    """Upright lacquered boards, four units wide, with dark joints."""
    c = p[2] if f in ("east", "west") else p[0]
    k = math.floor((c + 40) / 4)
    if f in ("up", "down"): return pick(LACQUER, 1 if f == "up" else 0)
    if (c + 40) % 4 < 1: return pick(LACQUER, 0)
    return pick(LACQUER, 2 + (.8 if h("b", k) > .6 else -.4) + (1 if v == 0 else 0) - (1 if v > hh - 3 else 0))


m = Kit("hands_crate", density=1)
m.bone("chest", (0, 0, 0))
def deep(f, p, u, v, w, hh):
    """Inner side of a wall: a little warm light at the rim, black wood below."""
    return pick(LACQUER, 2 if p[1] > H - 1 else 1 if p[1] > H - 3 else 0)


# four real walls and a floor: whoever looks in sees a dark box, not a lid of colour
for name, a, b, inner in (("front", (-W, 1, -D), (W, H, -D + 1), "south"), ("back", (-W, 1, D - 1), (W, H, D), "north"), ("left", (-W, 1, -D + 1), (-W + 1, H, D - 1), "east"), ("right", (W - 1, 1, -D + 1), (W, H, D - 1), "west")):
    m.cube("chest", name, a, b, lambda f, p, u, v, w, hh, inner=inner: deep(f, p, u, v, w, hh) if f == inner else planks(f, p, u, v, w, hh))
m.cube("chest", "floor", (-W + 1, 1, -D + 1), (W - 1, 2, D - 1), plain(LACQUER, 0))
for x in (-W - 1, W - 3): 
    for k, (z0, z1) in enumerate(((-D - 1, -D), (D, D + 1))): m.cube("chest", f"band{x}_{k}", (x, 0, z0), (x + 4, H, z1), plain(BRASS, 2))
m.cube("chest", "sill", (-W - .5, 0, -D - .5), (W + .5, 2, D + .5), plain(STEEL, 1))
for k, (a, b) in enumerate((((-W - .5, H - 2, -D - .5), (W + .5, H, -D + .5)), ((-W - .5, H - 2, D - .5), (W + .5, H, D + .5)), ((-W - 1, H - 2, -D + .5), (-W + .5, H, D - .5)), ((W - .5, H - 2, -D + .5), (W + 1, H, D - .5)))):
    m.cube("chest", f"rim{k}", a, b, plain(BRASS, 2))
for s in (-1, 1):                                          # rope handles at the sides
    a, b = sorted((s * (W + 1), s * (W + 3)))
    m.cube("chest", f"handle{s}", (a, 5, -4), (b, 7, 4), cord(TEAL, 2))
m.bone("lid", (0, H, D), "chest")
m.cube("lid", "lid", (-W, H, -D), (W, H + 4, D), planks)
m.cube("lid", "crown", (-W, H + 4, -D + 2), (W, H + 6, D - 2), planks)
for x in (-W - 1, W - 3):
    m.cube("lid", f"lband{x}", (x, H, -D - 1), (x + 4, H + 5, D + 1), plain(BRASS, 2))
    m.cube("lid", f"lcrown{x}", (x, H + 5, -D + 1), (x + 4, H + 7, D - 1), plain(BRASS, 3))
m.cube("lid", "panel", (-6, H + 6, -4), (6, H + 7, 4), lambda f, p, u, v, w, hh: pick(BRASS, 3 if f == "up" else 1) if u in (0, w - 1) or v in (0, hh - 1) else pick(TEAL, 3 if f == "up" else 2))
m.bone("lock", (0, H + 1, -D - 1), "chest")
FACE = ["bbbbbb", "bccccb", "bcddcb", "bcddcb", "bccdcb", "bccccb", ".bccb.", "..bb.."]
m.cube("lock", "plate", (-3, H - 5, -D - 3), (3, H + 3, -D - 1), lambda f, p, u, v, w, hh:
       {"b": BRASS[1], "c": BRASS[3], "d": STEEL[0], ".": BRASS[1]}[FACE[v][u]] if f == "north" else plain(BRASS, 2)(f, p, u, v, w, hh))
# light in the gap between lid and body: a thin frame on the rim, the middle stays open
m.bone("tint_slit", (0, H, 0), "chest")
for k, (a, b) in enumerate((((-W + .5, H - 1, -D + .5), (W - .5, H + 2, -D + 1.5)), ((-W + .5, H - 1, D - 1.5), (W - .5, H + 2, D - .5)), ((-W + .5, H - 1, -D + 1.5), (-W + 1.5, H + 2, D - 1.5)), ((W - 1.5, H - 1, -D + 1.5), (W - .5, H + 2, D - 1.5)))):
    m.cube("tint_slit", f"slit{k}", a, b, lambda f, p, u, v, w, hh: GLOW[3], glow=True)

# The beam: streaks one unit wide. Runs of light get shorter and the gaps longer on the way up, so it ends in single pixels.
RUNS = ((22, 1), (7, 1), (4, 1), (3, 2), (2, 2), (1, 2), (1, 3), (1, 4))       # lit, dark, from the foot to the top
LIT = [k for a, b in RUNS for k in [1] * a + [0] * b]
STREAKS = ({1: 34, 6: 49, 10: 62, 15: 40}, {3: 43, 8: 56, 13: 30}, {2: 28, 11: 52, 16: 37})     # per plane: column and height
FOOT, TALL = 3, 62                                         # the light starts on the floor of the chest


def ray(k, low, high, pale):
    """Plane k of the beam, only the part between two heights. The core streak of each plane stays pale twice as high as the others."""
    def paint(f, p, u, v, w, hh):
        y = hh - 1 - v
        tall = STREAKS[k].get(u, 0)
        if y >= tall or not low <= y < high or not LIT[y * len(LIT) // tall]: return CLEAR
        if pale != (y < (PALE * 2 if tall == max(STREAKS[k].values()) else PALE)): return CLEAR
        return (*SPARK[4][:3], 225 if y < PALE else 170) if pale else haze(205 if y < tall * .5 else 150 if y < tall * .8 else 95)
    return paint


PALE = 14
m.folder("vfx")
for bone, low, high in (("shine", 0, 2 * PALE), ("tint_beam", PALE, 36), ("tint_sparks", 36, TALL)):
    m.bone(bone, (0, FOOT, 0), "vfx")
    for k, turn in enumerate((0, 60, 120)):
        m.cube(bone, f"beam{k}", (-9, FOOT, 0), (9, FOOT + TALL, 0), ray(k, low, high, bone == "shine"), rot=("y", turn), glow=True)
m.bone("tint_ring", (0, 30, 0), "vfx")
def hoop(f, p, u, v, w, hh):
    d = math.hypot(p[0], p[2])
    return CLEAR if not 13 <= d < 16 else haze(230 if d >= 14.5 else 110)
m.plane("tint_ring", "ring", (-16, 30, -16), (16, 30, 16), hoop, glow=True)
RAYS, REACH = 10, 13                                       # every second ray is shorter
def star(f, p, u, v, w, hh):
    """Wedges of light behind the prize: narrow inside, wider and thinner outside, gone before they reach the name."""
    x, y = p[0], p[1] - 38
    d = math.hypot(x, y)
    turn = math.degrees(math.atan2(y, x)) / (360 / RAYS)
    k, off = round(turn) % RAYS, abs(turn - round(turn))
    far = REACH if k % 2 == 0 else REACH * .72
    if d >= far or off > (.24 if k % 2 == 0 else .16): return haze(70) if d < 5 else CLEAR
    return haze(70 + 32 * int((1 - d / far) * 5.99))
# The game darkens upright faces, glowing ones too (0.74 of the light), and gold turned into mustard. A face that is modelled
# lying back more than 45 degrees counts as an upper side; the bone sets it upright again and it keeps nearly the full light.
LEAN = 50
m.density = 2                                              # the prize is a shrunken weapon with fine pixels, the light follows it
m.bone("tint_star", (0, 38, 0), "vfx")
m.plane("tint_star", "star", (-REACH, 38 - REACH, 0), (REACH, 38 + REACH, 0), star, rot=("x", LEAN), origin=(0, 38, 0), glow=True)
m.density = 1
# splinters of the bursting lid
CHIPS = [((-10, H + 2, -6), 1), ((9, H + 2, -7), 2), ((-4, H + 3, 5), 3), ((7, H + 3, 4), 4)]
m.folder("chips")
for (x, y, z), k in CHIPS:
    m.bone(f"chip{k}", (x, y, z), "chips")
    m.cube(f"chip{k}", "wood", (x - 3, y - .5, z - 1), (x + 3, y + .5, z + 1), plain(LACQUER, 3) if k % 2 else plain(BRASS, 2))
COIN = ["..cccc..", ".cbbbbc.", "cbbccbbc", "cbbbcbbc", "cbbcbbbc", "cbbbbbbc", ".cbcbbc.", "..cccc.."]
m.folder("prizes")
for name in ("prize", "other_1", "other_2", "other_3", "other_4"):
    m.bone(name, (0, 8, 0), "prizes")
    m.cube(name, "token", (-4, 4, -.5), (4, 12, .5), lambda f, p, u, v, w, hh: {"b": BRASS[2], "c": BRASS[4], ".": CLEAR}[COIN[v][u]] if f in ("north", "south") else CLEAR if (u if f in ("up", "down") else v) in (0, 1, 6, 7) else BRASS[1])
OTHERS = [f"other_{k}" for k in range(1, 5)]
ALL = ["prize", *OTHERS]
BURST, LAND = 2.6, 5.0                                     # seconds; crate_kit reads LAND from the marker track below
STAY = 2.0                                                 # the prize floats this long, then it leaps to the player: HOLD in crate_kit, 40 ticks


def orbit(c, name, k, t0, t1, up, wide):
    """Five places on a ring that turns fast and comes to rest; every prize looks outwards."""
    spin = curve([(t0, (0, 0, 0)), (t0 + .5, (200, 0, 0)), (t1 - .5, (760, 0, 0)), (t1, (792, 0, 0))])
    out = curve([(t0, (0, 0, 0)), (t0 + .45, (1, 1, 0), "back"), (t1, (1, 1, 0))])
    def at(t):
        a, r = math.radians(spin(t)[0] + 72 * k - 90 - 792), out(t)
        return np.array((math.cos(a) * wide * r[0], (up - 8) * r[1] + math.sin(t * 5 + k * 1.3) * 1.2 * r[1], math.sin(a) * wide * r[0])), a
    return at


def show(c, land, end, others=True, t0=None):
    """The part after the burst: prizes, beam, landing, the end."""
    t0, off = t0 if t0 is not None else BURST, land + STAY
    leap = lambda t: max(0, min(1, (t - off + .3) / .3)) ** 2 * np.array((0, -7, -26))      # towards the one who opened it
    if others:
        for k, name in enumerate(ALL):
            go = orbit(c, name, k, t0, land - .45, 44, 21)
            gone = land - .9 + .12 * k if name != "prize" else None
            def pos(t, go=go, name=name):
                if t <= t0: return np.array((0, 6, 0))
                if name != "prize" or t <= land - .45: return go(min(t, land - .45))[0]
                a = go(land - .45)[0]
                x = (t - land + .45) / .45
                if x < 1:                                   # one step up and forward, then it drops into place
                    b = np.array((0, 30, 0))
                    return a + (b - a) * (x * x * (3 - 2 * x)) + np.array((0, 34 * x * (1 - x), 0))
                y = max(0, 1 - (t - land) / .35)
                return np.array((0, 30 + 2.2 * math.sin((t - land) * 9) * y ** 2, 0)) + leap(t)
            def turn(t, go=go, name=name):
                a = go(max(t0, min(t, land - .45)))[1]
                face = -math.degrees(a) - 90
                if name == "prize" and t > land - .45:
                    x = min(1, (t - land + .45) / .45)
                    face = face * (1 - x) + (-360 if face < -180 else 0) * x
                    if t > land + .6: face += 40 * math.sin((t - land - .6) * 1.7)
                return (0, face, 0)
            size = [(0, 0), (t0, 0), (t0 + .15, .5, "out"), (t0 + .45, .75)] + ([(gone, .75), (gone + .15, 0, "in"), (end, 0)] if gone else [(land - .45, .75), (land - .05, 1.25), (land + .05, 1.0), (off - .3, 1.0), (off - .05, .35, "in"), (off, 0), (end, 0)])
            c.put(name, "position", c._grid(pos)); c.put(name, "rotation", c._grid(turn)); c.scale(name, *size)
    else:
        c.pos("prize", (0, (0, 6, 0)), (t0, (0, 6, 0)), (t0 + .3, (0, 42, 0), "out"), (land, (0, 30, 0), "in"), (land + .1, (0, 32, 0)), (land + .2, (0, 30, 0)), (off - .3, (0, 30, 0)), (off, (0, 23, -26), "in"), (end, (0, 23, -26)))
        c.rot("prize", (0, (0, 0, 0)), (t0, (0, 0, 0)), (land, (0, 360, 0), "out"), (land + .5, (0, 360, 0)), (land + 1.2, (0, 395, 0)), (end, (0, 340, 0)))
        c.scale("prize", (0, 0), (t0, 0), (t0 + .3, 1.2, "out"), (land + .05, 1.0), (off - .3, 1.0), (off - .05, .35, "in"), (off, 0), (end, 0))
        c.hide(*OTHERS)
    # The light shoots up and is over after 0.6 s. A display cannot fade, so it goes from the foot upwards: foot, beam, last pixels.
    c.scale("shine", (0, 0), (t0, 0), (t0 + .05, (1, .7, 1), "hold"), (t0 + .1, (1, 1.2, 1), "linear"), (t0 + .25, (.8, .8, .8)), (t0 + .3, 0, "hold"), (end, 0))
    c.scale("tint_beam", (0, 0), (t0, 0), (t0 + .05, (1, .5, 1), "hold"), (t0 + .15, (1.1, 1.1, 1.1), "out"), (t0 + .4, (.8, 1.1, .8)), (t0 + .45, 0, "hold"), (end, 0))
    c.scale("tint_sparks", (0, 0), (t0 + .05, 0), (t0 + .1, (1, .6, 1), "hold"), (t0 + .2, 1, "out"), (t0 + .55, (1.25, 1, 1.25)), (t0 + .6, 0, "hold"), (end, 0))
    c.pos("tint_beam", (0, (0, 0, 0)), (t0 + .15, (0, 0, 0)), (t0 + .45, (0, 9, 0)), (end, (0, 9, 0)))
    c.pos("tint_sparks", (0, (0, 0, 0)), (t0 + .15, (0, 0, 0)), (t0 + .6, (0, 15, 0), "out"), (end, (0, 15, 0)))
    c.scale("tint_ring", (0, 0), (land - .05, 0), (land, .3, "linear"), (land + .3, 1.7, "out"), (land + .4, 0, "linear"), (end, 0))
    c.scale("tint_star", (0, 0), (land - .05, 0), (land + .15, 1.1, "back"), (land + .3, 1), (off - .4, 1), (off - .15, 0, "in"), (end, 0))
    c.rot("tint_star", (0, (-LEAN, 0, -15)), (land, (-LEAN, 0, -15)), (off, (-LEAN, 0, 20), "linear"), (end, (-LEAN, 0, 20)))
    c.pos("tint_star", (0, (0, 0, 7)))


def burst(c, t0, end):
    """Lid, lock and splinters."""
    c.rot("lid", (0, (0, 0, 0)), (t0 - .05, (0, 0, 0)), (t0 + .1, (128, 0, 0), "out"), (t0 + .25, (104, 0, 0)), (t0 + .4, (112, 0, 0)), (end, (110, 0, 0)))
    c.pos("lock", (0, (0, 0, 0)), (t0 - .05, (0, 0, 0)), (t0 + .1, (9, 8, -5), "out"), (t0 + .3, (24, 12, -9), "out"), (t0 + .6, (34, -12, -12), "in"), (end, (34, -12, -12)))
    c.rot("lock", (0, (0, 0, 0)), (t0 - .05, (0, 0, 0)), (t0 + .6, (-260, 0, 40)), (end, (-260, 0, 40)))
    for (x, y, z), k in CHIPS:
        a = np.array((x * 2.6, 0, z * 3.0))
        c.pos(f"chip{k}", (0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + .25, a * .55 + (0, 17 + 3 * k, 0), "out"), (t0 + .65, a + (0, -14, 0), "in"), (end, a + (0, -14, 0)))
        c.rot(f"chip{k}", (0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + .65, (330 - 90 * k, 150 * (-1) ** k, 200)), (end, (330 - 90 * k, 150 * (-1) ** k, 200)))
        c.scale(f"chip{k}", (0, 0), (t0 - .05, 0), (t0, 1, "hold"), (t0 + .75, 1), (t0 + .95, 0), (end, 0))


# ---- the whole show
END = 7.6
c = Clip(m, "open", END)
c.pos("chest", (0, (0, 100, 0)), (.4, (0, 0, 0), "in"), (.5, (0, 5, 0)), (.6, (0, 0, 0), "in"), (END - .35, (0, 0, 0)), (END, (0, 0, 0)))
c.rot("chest", (0, (14, 50, -10)), (.4, (0, -4, 0), "linear"), (.5, (-3, 2, 1)), (.6, (0, 0, 0)), (1.1, (0, 0, 0)))
squash = [(0, (.95, 1.08, .95)), (.35, (.95, 1.08, .95)), (.4, (1.12, .8, 1.12), "linear"), (.5, (.97, 1.04, .97)), (.6, (1.03, .95, 1.03)), (.7, 1)]
for t, big in ((1.15, .5), (1.65, .75), (2.15, 1.0)):     # three knocks from the inside, each stronger and shorter apart in feeling
    for k in range(4):
        s = 1 if k % 2 == 0 else -1
        c.rot("chest", (0, (0, 0, 0)), (t + k * .06, (0, 0, 0)), (t + k * .06 + .03, (2 * big * -s, 2 * s * big, 7 * s * big)), (t + k * .06 + .06, (0, 0, 0)), (END, (0, 0, 0)))
    c.pos("chest", (0, (0, 0, 0)), (t, (0, 0, 0)), (t + .08, (0, 3.5 * big, 0), "out"), (t + .2, (0, 0, 0), "in"), (END, (0, 0, 0)))
    c.rot("lid", (0, (0, 0, 0)), (t, (0, 0, 0)), (t + .07, (11 * big, 0, 0), "out"), (t + .2, (0, 0, 0), "in"), (END, (0, 0, 0)))
c.scale("chest", *squash, (BURST - .3, 1), (BURST - .15, (1.12, .82, 1.12)), (BURST - .05, 1, "linear"), (END - .4, 1), (END - .1, 0, "in"), (END, 0))
c.scale("tint_slit", (0, (1, .2, 1)), (1.1, (1, .2, 1)), (1.2, 1), (1.4, (1, .3, 1)), (BURST, 1), (BURST + .5, (1, .25, 1)), (END, (1, .25, 1)))
burst(c, BURST, END); show(c, LAND, END); c.done(trim=True)

# ---- the short way for a player who skips: chest, burst, one prize
c = Clip(m, "short", 3.5)
c.pos("chest", (0, (0, 0, 0)))
c.scale("chest", (0, .3), (.15, 1.12, "out"), (.2, (1.1, .84, 1.1)), (.25, 1, "linear"), (3.1, 1), (3.4, 0, "in"), (3.5, 0))
c.scale("tint_slit", (0, 1), (.3, 1), (.8, (1, .25, 1)), (3.5, (1, .25, 1)))
burst(c, .3, 3.5); show(c, .9, 3.5, others=False, t0=.3); c.done(trim=True)

# ---- poster and resting pose
c = Clip(m, "idle", 4.0, loop=True)
c.sway("chest", pos=(0, .6, 0)); c.hide("tint_slit", "vfx", "chips", "prizes").done()

m.hitbox(30, 20)                                           # what a player clicks on when a plugin such as ModelEngine shows the crate

# ---------------------------------------------------------------- the key
key = Kit("hands_key", density=1)
key.bone("key", (0, 0, 0))
key.cube("key", "shaft", (-1, -1, -12), (1, 1, 2), bar(BRASS, 2, [(-3, -2)], STEEL))
key.cube("key", "bit0", (1, -1, -12), (4, 1, -10), plain(BRASS, 3))
key.cube("key", "bit1", (1, -1, -9), (3, 1, -7), plain(BRASS, 2))
for n, (a, b) in enumerate((((-4, -1.5, 2), (4, 1.5, 4)), ((-4, -1.5, 8), (4, 1.5, 10)), ((-5, -1.5, 3), (-3, 1.5, 9)), ((3, -1.5, 3), (5, 1.5, 9)))):
    key.cube("key", f"bow{n}", a, b, plain(BRASS, 2 + n % 2))
key.cube("key", "drop", (-1, -.5, 4), (1, .5, 8), plain(TEAL, 3))
key.cube("key", "tassel", (-1, -1, 10), (1, 1, 16), lambda f, p, u, v, w, hh: pick(TEAL, 1 + int(p[0] + 1) % 2 + (p[2] < 12)))
c = Clip(key, "idle", 4.0, loop=True); c.spin("key", 1).done()

if __name__ == "__main__":
    m.save(MODELS / "hands_crate.bbmodel")
    key.save(MODELS / "hands_key.bbmodel")

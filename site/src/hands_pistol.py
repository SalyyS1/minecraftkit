"""River Guard flintlock: box-lock pistol, one ball. Clips: idle, draw, inspect, fire, reload.

Run: python3 -B hands_pistol.py  ->  ../models/hands_pistol.bbmodel
"""
from hands_craft import *

m = Kit("hands_pistol", density=1)
m.bone("root", (0, 0, 0))
m.bone("pistol", (0, 0, 0), "root")

# barrel, a row of brass bands, the muzzle ring stands proud
m.cube("pistol", "barrel", (-1.5, 5, -20), (1.5, 8, -1), bar(STEEL, 2, [(-12, -11), (-5, -4)], BRASS))
m.cube("pistol", "muzzle", (-2, 4.5, -22), (2, 8.5, -20), lambda f, p, u, v, w, hh:
       STEEL[0] if f == "north" and 0 < u < w - 1 and 0 < v < hh - 1 else plain(BRASS, 2)(f, p, u, v, w, hh))
m.cube("pistol", "sight", (-.5, 8, -19), (.5, 9, -18), plain(BRASS, 3))
m.cube("pistol", "breech", (-2, 5, -1), (2, 8, 2), plain(STEEL, 1))
m.cube("pistol", "tang", (-1.5, 4, 2), (1.5, 7, 4), grain(LACQUER, 2, 3))
# stock and grip
m.cube("pistol", "stock", (-2, 3, -14), (2, 5, 3), grain(LACQUER, 2, 1))
m.cube("pistol", "nose", (-2.5, 2.5, -15), (2.5, 5.5, -13), plain(BRASS, 2))
m.cube("pistol", "grip", (-1.5, -7, -1), (1.5, 4, 3), cord(TEAL, 2, axis=1), rot=("x", -18), origin=(0, 3, 1))
m.cube("pistol", "butt", (-2, -10, -1.5), (2, -7, 3.5), plain(BRASS, 2), rot=("x", -18), origin=(0, 3, 1))
# brass drop on the lacquer, the mark of the whole set
m.plane("pistol", "mark", (-2.02, 3, -9), (-2.02, 5, -4), art(["b.ccb", "bcccc"], {"b": BRASS[2], "c": BRASS[3]}, faces=("west",)))
# trigger and guard
m.cube("pistol", "guard", (-.5, 0, -7), (.5, 1, -3), plain(BRASS, 2))
m.cube("pistol", "guard_front", (-.5, 0, -8), (.5, 3, -7), plain(BRASS, 2))
m.bone("trigger", (0, 3, -4), "pistol")
m.cube("trigger", "trigger", (-.5, 1, -4.5), (.5, 3, -3.5), plain(STEEL, 3))
# lock: hammer with a flint in its jaw, frizzen in front of it
m.bone("hammer", (0, 7, 2), "pistol")
m.cube("hammer", "neck", (-.5, 7, 1), (.5, 11, 3), plain(STEEL, 3))
m.cube("hammer", "jaw", (-1, 11, -1), (1, 13, 3), plain(STEEL, 2))
m.cube("hammer", "flint", (-.5, 11, -3), (.5, 12, -1), plain(BONE, 3))
m.cube("hammer", "spur", (-.5, 12, 3), (.5, 13, 5), plain(BRASS, 3))
m.bone("frizzen", (0, 8, -5), "pistol")
m.cube("frizzen", "plate", (-1.5, 8, -4), (1.5, 11, -3), plain(STEEL, 3))
m.cube("frizzen", "lid", (-1.5, 8, -5), (1.5, 9, -1), plain(BRASS, 2))
# ramrod under the barrel
m.bone("ramrod", (0, 2.5, -18), "pistol")
m.cube("ramrod", "rod", (-.5, 2, -18), (.5, 3, -2), grain(LACQUER, 3, 4))
m.cube("ramrod", "tip", (-1, 1.5, -20), (1, 3.5, -18), plain(BRASS, 3))
# fire and smoke, only in first person
STAR = [".....a.....", ".....b.....", ".a...b...a.", "..b..c..b..", "...bcdcb...", "abbcdddcbba", "...bcdcb...", "..b..c..b..", ".a...b...a.", ".....b.....", ".....a....."]
KEY = {"a": SPARK[0], "b": SPARK[1], "c": SPARK[2], "d": SPARK[4]}
m.bone("fp_flash", (0, 6.5, -22), "pistol")
m.plane("fp_flash", "star", (-5.5, 1, -23), (5.5, 12, -23), art(STAR, KEY, faces=("south", "north")), glow=True)
heat = lambda f, p, u, v, w, hh: SPARK[4] if p[2] > -25 else SPARK[3] if p[2] > -27 else SPARK[2] if p[2] > -29 else SPARK[1]
m.cube("fp_flash", "core", (-1.5, 5, -27), (1.5, 8, -22), heat, glow=True)
m.cube("fp_flash", "jet", (-.5, 6, -32), (.5, 7, -27), heat, glow=True)
m.cube("fp_flash", "jet_up", (-.5, 8, -29), (.5, 10, -26), heat, rot=("x", 35), glow=True)
m.cube("fp_flash", "jet_side", (-3.5, 6, -29), (-1.5, 7, -26), heat, rot=("y", 35), glow=True)
PUFF = ("fp_smoke", "fp_smoke2", "fp_smoke3", "fp_smoke4")
for puff, (x, y, z, s) in zip(PUFF, ((0, 7, -25, 3), (-2, 9, -27, 2), (1, 8, -29, 2), (0, 9, 0, 1))):
    m.bone(puff, (x, y, z), "pistol")
    m.cube(puff, "puff", (x - s, y - s, z - s), (x + s, y + s, z + s), plain(SMOKE, 2))

glove(m, "fp_right_hand", (0, 0, 0), "root")
glove(m, "fp_left_hand", (-24, -14, -4), "root", side=-1, arm=(30, 30, 0), long=46)
F = (-24, -14, -4)                                       # rest place of the left fist; props sit on its thumb side
m.bone("fp_cartridge", F, "fp_left_hand")
m.cube("fp_cartridge", "paper", (F[0] + 1, F[1] + 2, F[2] + 1), (F[0] + 3, F[1] + 4, F[2] + 7), lambda f, p, u, v, w, hh: pick(BONE, 1 if abs(p[2] - F[2] - 5) < .6 else 3 if f == "up" else 2))
m.bone("fp_ramrod", F, "fp_left_hand")
m.cube("fp_ramrod", "rod", (F[0] + 1.5, F[1] + 2.5, F[2] - 6), (F[0] + 2.5, F[1] + 3.5, F[2] + 12), grain(LACQUER, 3, 4))
m.cube("fp_ramrod", "tip", (F[0] + 1, F[1] + 2, F[2] + 12), (F[0] + 3, F[1] + 4, F[2] + 14), plain(BRASS, 3))

# the slot shows this one: short thick barrel, oversized lock. It lies on its side, because the slot looks from above
m.bone("gui_pistol", (0, 0, 0), rot=(0, 0, -90))
m.cube("gui_pistol", "barrel", (-2, 4, -15), (2, 9, 2), bar(STEEL, 3, [(-7, -5)], BRASS))
m.cube("gui_pistol", "muzzle", (-3, 3, -19), (3, 10, -15), plain(BRASS, 3))
m.cube("gui_pistol", "stock", (-2.5, 0, -11), (2.5, 4, 5), plain(LACQUER, 3))
m.cube("gui_pistol", "lock", (-3.5, 3, -3), (3.5, 8, 3), plain(BRASS, 3))
m.cube("gui_pistol", "hammer", (-1.5, 8, 0), (1.5, 13, 4), plain(STEEL, 4))
m.cube("gui_pistol", "jaw", (-1.5, 11, -4), (1.5, 14, 0), plain(STEEL, 3))
m.cube("gui_pistol", "grip", (-2, -9, 1), (2, 2, 7), cord(TEAL, 3, axis=1), rot=("x", -24), origin=(0, 2, 3))
m.cube("gui_pistol", "butt", (-3, -13, .5), (3, -9, 7.5), plain(BRASS, 3), rot=("x", -24), origin=(0, 2, 3))

HIP, AIM = (-3, 3, -2), (5, 15, 2)
COCK = (-38, 0, 0)
at = lambda x, y, z: (x - F[0], y - F[1], z - F[2])     # offset that puts the left fist on a point of the gun


def clip(name, seconds, hide=(), cocked=True, loop=False):
    c = Clip(m, name, seconds, loop)
    if cocked: c.rot("hammer", (0, COCK))
    return c.hide("gui_pistol", *hide)


# ---- at rest
c = clip("idle", .1, ("fp_flash", *PUFF, "fp_cartridge", "fp_ramrod", "fp_left_hand"))
c.pos("root", (0, HIP)).rot("root", (0, AIM)); arms(c).done()

# ---- comes up from the belt, muzzle first, and settles
c = clip("draw", .5, ("fp_flash", *PUFF, "fp_cartridge", "fp_ramrod", "fp_left_hand"))
c.pos("root", (0, (3, -17, 4)), (.25, (-3.5, 4.5, -3)), (.35, (-3, 2.6, -1.5)), (.5, HIP))
c.rot("root", (0, (-55, 30, -20)), (.25, (14, 13, 4)), (.35, (2, 15, 1)), (.5, AIM)); arms(c).done()

# ---- the flash stands in the first two frames, the kick is over after a third of a second
c = clip("fire", .5, ("fp_cartridge", "fp_ramrod", "fp_left_hand"), cocked=False)
c.pos("root", (0, (-3, 3.4, 0)), (.05, (-3.2, 5.5, 4)), (.1, (-3.2, 6, 4.6)), (.25, (-3, 3.4, -.6)), (.35, (-3, 2.7, -2.4)), (.5, HIP))
c.rot("root", (0, (9, 15, 2)), (.05, (24, 13, 5)), (.1, (27, 13, 6)), (.25, (8, 15, 2)), (.35, (3, 15, 1)), (.5, AIM))
c.rot("frizzen", (0, (-50, 0, 0)))
c.scale("fp_flash", (0, 1.25), (.05, 1.35, "linear"), (.1, .5, "linear"), (.15, 0, "linear"), (.5, 0))
for k, (d, s0) in enumerate((((-1, 3, -9), .55), ((-4, 4, -7), .5), ((3, 5, -12), .6), ((-2, 5, -2), .5))):
    c.scale(PUFF[k], (0, 0), (.05, s0, "linear"), (.15, 1.1, "out"), (.4, .35, "linear"), (.45, 0, "linear"), (.5, 0))
    c.pos(PUFF[k], (0, (0, 0, 0)), (.45, d, "out"), (.5, d))
    c.rot(PUFF[k], (0, (0, 0, 0)), (.5, (20, 45, 15 * k), "out"))
arms(c).done()

# ---- reload: muzzle up, paper cartridge, two strokes of the ramrod, back down, the thumb cocks the hammer
c = clip("reload", 2.2, ("fp_flash", *PUFF), cocked=False)
UP, UPT = (-10, -3, -7), (50, 6, 10)
c.pos("root", (0, HIP), (.3, UP), (.7, (-10, -3.4, -7)), (.86, UP), (.98, (-10, -5, -6)), (1.1, (-10, -3, -7)), (1.24, (-10, -5.2, -6)), (1.5, UP), (1.78, (-3, 2, -1)), (1.9, (-3, 2.4, -1)), (1.96, (-3, 3.6, -1.4)), (2.2, HIP))
c.rot("root", (0, AIM), (.3, UPT), (.98, (47, 6, 11)), (1.1, UPT), (1.24, (46, 6, 11)), (1.5, UPT), (1.78, (2, 17, -4)), (1.9, (0, 17, -5)), (1.96, (9, 15, 3)), (2.2, AIM))
c.rot("hammer", (0, (0, 0, 0)), (1.86, (0, 0, 0)), (1.96, (-46, 0, 0), "out"), (2.02, COCK), (2.2, COCK))
c.rot("frizzen", (0, (-50, 0, 0)), (1.7, (-50, 0, 0)), (1.8, (0, 0, 0), "in"), (2.2, (0, 0, 0)))
LOW = (-16, -16, -20)
OVER, IN = at(-2, 3.5, -31), at(-2, 3.5, -27)
UNDER = at(-1, -.5, -20)
c.pos("fp_left_hand", (0, LOW), (.25, LOW), (.48, OVER), (.56, IN), (.62, at(-2, 3.9, -28)), (.68, IN), (.78, at(-4, -4, -28)),
      (.86, at(-2, 3.5, -40)), (.98, at(-2, 3.5, -26), "in"), (1.1, at(-2, 3.5, -36), "inout"), (1.24, at(-2, 3.5, -25), "in"), (1.36, at(-3, 2, -38)), (1.5, at(-6, -12, -26)), (1.65, LOW), (2.2, LOW))
c.show("fp_left_hand", (.2, 1.65), fade=.05)
c.show("fp_cartridge", (.2, .72), fade=.05)
c.show("fp_ramrod", (.8, 1.5), fade=.05)
c.scale("ramrod", (0, 1), (.76, 1), (.8, 0, "hold"), (1.45, 0), (1.5, 1, "hold"), (2.2, 1))
arms(c).done()

# ---- a look at the lock and the brass drop, then a small toss of the muzzle
c = clip("inspect", 2.6, ("fp_flash", *PUFF, "fp_cartridge", "fp_ramrod", "fp_left_hand"))
c.pos("root", (0, HIP), (.4, (-12, 4, -4)), (1.0, (-12.5, 4.5, -4)), (1.4, (-9, 3, -5)), (2.0, (-8.6, 3.4, -5)), (2.3, (-3, 2.2, -1)), (2.6, HIP))
c.rot("root", (0, AIM), (.4, (10, 78, 12)), (1.0, (14, 86, 16)), (1.4, (34, -28, -30)), (2.0, (38, -34, -34)), (2.3, (0, 17, 0)), (2.6, AIM))
c.rot("hammer", (0, (0, 0, 0)), (.65, (0, 0, 0)), (.75, (16, 0, 0)), (.85, (-6, 0, 0)), (.95, (0, 0, 0)), (2.6, (0, 0, 0))); arms(c).done()

if __name__ == "__main__": finish(m, "pistol")

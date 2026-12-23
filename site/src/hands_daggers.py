"""River Guard twin daggers: right, left, then both with a leap. Clips: idle, draw, inspect, strike1, strike2, strike3.

Run: python3 -B hands_daggers.py  ->  ../models/hands_daggers.bbmodel
"""
from hands_craft import *

m = Kit("hands_daggers", density=1)
BLADE = ["...44",
         "..432",
         ".4332",
         ".4322",
         "44322",
         "43322",
         "43221",
         "43221",
         "43221",
         ".4321",
         ".4321",
         ".4321",
         "..321"]
L = (-31, 0, 0)                                           # rest place of the left hand


def dagger(bone, at, s):
    """Curved blade that lies flat; the edge looks to the middle of the picture. s = 1 right hand, -1 left hand."""
    x, y, z = at
    x_ = lambda a, b: (x + min(a * s, b * s), x + max(a * s, b * s))
    m.cube(bone, "grip", (x - 1.5, y - 1, z - 3), (x + 1.5, y + 2, z + 5), cord(TEAL, 2))
    m.cube(bone, "pommel", (x - 2, y - 1.5, z + 5), (x + 2, y + 2.5, z + 8), plain(BRASS, 2))
    m.cube(bone, "guard", (x - 4, y - 1, z - 5), (x + 4, y + 2, z - 3), plain(BRASS, 2))
    a, b = x_(-5, -4)
    m.cube(bone, "quillon", (a, y - 1, z - 8), (b, y + 2, z - 4), plain(BRASS, 3))
    m.cube(bone, "ricasso", (x - 2, y - .5, z - 7), (x + 2, y + 1.5, z - 5), plain(LACQUER, 2))
    for r, row in enumerate(BLADE):
        k = len(row) - len(row.lstrip("."))
        zz = z - 7 - len(BLADE) + r
        a, b = x_(-3 + k, 2)
        def paint(f, p, u, v, w, hh, row=row):
            c = row[min(4, max(0, int((p[0] - x) * s + 3)))]
            if f in ("up", "down"): return STEEL[4 if c == "." else int(c)]
            return STEEL[4 if f == ("west" if s > 0 else "east") else 1]
        m.cube(bone, f"blade{r}", (a, y, zz), (b, y + 1, zz + 1), paint)


m.bone("right", (0, 0, 0))
m.bone("right_dagger", (0, .5, 1), "right")
dagger("right_dagger", (0, 0, 0), 1)
glove(m, "fp_right_hand", (0, 0, 0), "right", long=34)
m.bone("fp_left", L)
dagger("fp_left", L, -1)
glove(m, "fp_left_hand", L, "fp_left", side=-1, long=34)

# the slot shows both, crossed
m.bone("gui_dagger", (0, 0, -8), rot=(0, 0, 0)); dagger("gui_dagger", (0, 0, 0), 1)
m.bone("gui_dagger2", (0, 0, -8), rot=(0, 90, 0)); dagger("gui_dagger2", (0, -3, 0), -1)

R0, RT = (-1, 2, -7), (38, 30, -8)
L0, LT = (3, -1, -5), (30, -26, 6)


def go(name, seconds, right, left, spin=()):
    c = Clip(m, name, seconds)
    for b, keys in (("right", right), ("fp_left", left)):
        c.pos(b, *((k[0], k[1], *k[3:]) for k in keys)).rot(b, *((k[0], k[2], *k[3:]) for k in keys))
    if spin: c.rot("right_dagger", *spin)
    arms(c.hide("gui_dagger", "gui_dagger2")).done()


go("idle", .1, [(0, R0, RT)], [(0, L0, LT)])
go("draw", .45, [(0, (6, -20, 4), (-20, -40, 60)), (.2, (-3, 4, -9), (52, 40, -14)), (.3, (-.6, 1.4, -6.6), (35, 28, -6)), (.45, R0, RT)],
   [(0, (-6, -20, 4), (-20, 40, -60)), (.08, (-6, -20, 4), (-20, 40, -60)), (.28, (5, 1, -7), (44, -36, 12)), (.36, (2.6, -1.6, -4.6), (27, -24, 4)), (.45, L0, LT)])
# each stroke is out within two ticks; the other hand is pulled back against it
go("strike1", .35, [(0, (-1, 9, -13), (46, 6, -30)), (.05, (-10, 6, -19), (30, 44, 14), "linear"), (.1, (-19, 4, -20), (18, 60, 34), "linear"), (.2, (-16, 1, -15), (26, 54, 16)), (.35, R0, RT)],
   [(0, (1, -3, -3), (32, -30, 8)), (.1, (-1, -4, -1), (34, -34, 10)), (.35, L0, LT)])
go("strike2", .35, [(0, (1, 0, -5), (38, 32, -10)), (.1, (3, -1, -3), (40, 36, -12)), (.35, R0, RT)],
   [(0, (4, 8, -13), (46, -6, 30)), (.05, (13, 6, -19), (30, -44, -14), "linear"), (.1, (22, 4, -20), (18, -60, -34), "linear"), (.2, (19, 1, -15), (26, -54, -16)), (.35, L0, LT)])
# both cut through the middle while the leap carries the player forward
go("strike3", .55, [(0, (-2, 11, -15), (52, 2, -26)), (.05, (-9, 9, -21), (36, 34, 6), "linear"), (.1, (-18, 5, -24), (20, 56, 30), "linear"), (.2, (-20, 3, -23), (16, 60, 34)), (.38, (-3, 0, -8), (40, 36, -4)), (.55, R0, RT)],
   [(0, (5, 10, -18), (52, -2, 26)), (.05, (12, 8, -24), (36, -34, -6), "linear"), (.1, (21, 4, -27), (20, -56, -30), "linear"), (.2, (23, 2, -26), (16, -60, -34)), (.38, (5, -2, -7), (34, -32, 0)), (.55, L0, LT)])
# the right one turns once around the finger, then both blades slide along each other
go("inspect", 2.4, [(0, R0, RT), (.3, (-8, 5, -9), (56, 14, 0)), (.55, (-8, 5.4, -9), (56, 14, 0)), (.8, (-8, 6.6, -9), (60, 14, 0)), (1.1, (-8, 5, -9), (54, 14, 0)), (1.35, (-8, 5, -9), (56, 14, 0)), (1.6, (-9, 5, -12), (30, 52, -8)), (1.9, (-14, 5, -12), (30, 56, -8)), (2.15, (-1, 1.4, -6.6), (35, 29, -7)), (2.4, R0, RT)],
   [(0, L0, LT), (.3, (2, -4, -3), (30, -24, 6)), (1.35, (2, -4, -3), (30, -24, 6)), (1.6, (10, 2, -14), (30, -52, 8)), (1.9, (15, 2, -14), (30, -56, 8)), (2.15, (2.8, -1.4, -4.8), (28, -25, 5)), (2.4, L0, LT)],
   spin=[(0, (0, 0, 0)), (.55, (0, 0, 0)), (1.1, (0, 360, 0), "inout"), (2.4, (0, 360, 0))])

if __name__ == "__main__": m.save(MODELS / "hands_daggers.bbmodel")

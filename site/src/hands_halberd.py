"""River Guard halberd: long and slow, hold the right button to wind up. Clips: idle, draw, inspect, strike1, strike2, charge, smash.

Run: python3 -B hands_halberd.py  ->  ../models/hands_halberd.bbmodel
"""
from hands_craft import *

m = Kit("hands_halberd", density=1)
m.bone("root", (0, 0, 0))
m.bone("halberd", (0, 0, 0), "root")
m.bone("gui_halberd", (0, 0, 0))                             # the slot shows this one: same head, short shaft
m.cube("gui_halberd", "shaft", (-2, -1.5, -39), (2, 2.5, -29), plain(LACQUER, 3))
m.cube("gui_halberd", "foot", (-3, -2.5, -29), (3, 3.5, -25), plain(BRASS, 3))
m.cube("gui_halberd", "ring", (-3.5, -2, -43), (3.5, 3, -39), plain(BRASS, 3))
m.cube("gui_halberd", "neck", (-2.5, -1.5, -55), (2.5, 2.5, -43), plain(STEEL, 2))
m.cube("gui_halberd", "point", (-1.5, -1, -62), (1.5, 2, -55), plain(STEEL, 4))
m.cube("halberd", "shaft", (-1.5, -1, -40), (1.5, 2, 12), bar(LACQUER, 2, [(-34, -33), (-30, -29), (8, 9)], BRASS))
m.cube("halberd", "grip", (-2, -1.5, -24), (2, 2.5, -12), cord(TEAL, 2))
m.cube("halberd", "foot", (-2, -1.5, 11), (2, 2.5, 14), plain(BRASS, 2))
def head(bone):
    m.cube(bone, "collar", (-2.5, -2, -42), (2.5, 3, -38), plain(BRASS, 2))
    m.cube(bone, "socket", (-2, -1.5, -52), (2, 2.5, -42), plain(STEEL, 1))
    m.cube(bone, "spike", (-1, -.5, -64), (1, 1.5, -52), lambda f, p, u, v, w, hh: pick(STEEL, 4 if u == 0 or v == 0 else 3))
    m.cube(bone, "spike_tip", (-.5, 0, -67), (.5, 1, -64), plain(STEEL, 4))


# the blade lies flat, its edge looks to the left: drawn as one picture and raised as a two-unit slab with a cut outline
#   rows run from the tip side (-Z) to the foot side, columns from the edge (-X) to the shaft
AXE = ["......44443",
       "...44433332",
       ".4433322222",
       "44332222222",
       "4332222bb22",
       "4332222bbb2",
       "433222bbbb2",
       "4332222bbb2",
       "4332222bb22",
       "44332222222",
       ".4433322222",
       "...44333222",
       "......44332"]
def blades(bone):
    for r, row in enumerate(AXE):
        a = len(row) - len(row.lstrip("."))
        z = -53 + r
        def paint(f, p, u, v, w, hh, row=row, a=a):
            c = row[min(10, max(0, int(p[0] + 13)))]
            if c == ".": c = "4"
            if f in ("up", "down"): return BRASS[3 if f == "up" else 2] if c == "b" else STEEL[int(c)]
            return STEEL[4 if f == "west" else 1]
        m.cube(bone, f"axe{r}", (-13 + a, -.5, z), (-2, 1.5, z + 1), paint)
    # hook at the back, two stairs and a point
    m.cube(bone, "hook0", (2, -.5, -51), (6, 1.5, -46), blade(STEEL, 0))
    m.cube(bone, "hook1", (6, -.5, -49), (9, 1.5, -45), blade(STEEL, 0))
    m.cube(bone, "hook2", (9, 0, -46), (11, 1, -43), plain(STEEL, 4))


head("halberd")
for b in ("halberd", "gui_halberd"): blades(b)
# tassel under the collar
m.bone("tassel", (0, -2, -38), "halberd")
m.cube("tassel", "knot", (-1.5, -4, -39), (1.5, -2, -36), plain(BRASS, 3))
m.cube("tassel", "silk", (-1, -11, -38.5), (1, -4, -36.5), lambda f, p, u, v, w, hh: pick(TEAL, 1 + (u + (f in ("east", "west"))) % 2 + (v < 2) + (0 if v < hh - 1 else -1)))

glove(m, "fp_right_hand", (0, 0, 0), "root", long=30)
F = (0, 0, -18)
glove(m, "fp_left_hand", F, "root", side=-1, long=46)

REST, LEAN = (-1, -2, -9), (46, 12, 0)


def go(name, seconds, *keys, turn=()):
    """keys = (t, place, turn[, ease]); turn = keys of the shaft turning in the fists"""
    c = Clip(m, name, seconds)
    c.pos("root", *((k[0], k[1], *k[3:]) for k in keys)).rot("root", *((k[0], k[2], *k[3:]) for k in keys))
    c.hide("gui_halberd")
    if turn: c.rot("halberd", *turn)
    arms(c)
    c.dangle("tassel", (0, -11, -38), stiff=70, damp=6, limit=70)
    c.done()


go("idle", .1, (0, REST, LEAN))
go("draw", .7, (0, (8, -34, 0), (20, 60, -50)), (.3, (-1.6, 1, -11), (56, 9, 6)), (.45, (-.8, -3, -8.6), (43, 13, -2)), (.7, REST, LEAN))
# left button: the edge falls from upper right to lower left at once, the way back takes the time
go("strike1", .85, (0, (3, 5, -9), (58, -14, 60)), (.05, (1, 4, -12), (47, 2, 80), "linear"), (.1, (-1, 0, -14), (38, 14, 94), "linear"), (.15, (-2, -1, -16), (32, 20, 100), "linear"),
   (.3, (-2, -2, -15), (30, 22, 100)), (.6, (-2, -5, -10), (37, 18, 26)), (.7, (-1.4, -2.4, -8.8), (44, 12, 4)), (.85, REST, LEAN))
# second blow: a thrust with the spike
go("strike2", .8, (0, (-3, 2, -4), (18, 16, 4)), (.05, (-5, 5, -18), (11, 17, 6), "linear"), (.1, (-6, 5.6, -30), (8, 18, 8), "linear"), (.18, (-6, 5.4, -31), (8, 18, 8)), (.4, (-3, 0, -10), (18, 15, 2)), (.6, (-1.2, -2.4, -8.6), (44, 12, 0)), (.8, REST, LEAN))
# right button: up over the shoulder, then it trembles at the top
TOP, BACK = (2, 1, -8), (74, -12, 58)
shake = [(.8 + k * .05, (2, 1 + (.15 if k % 2 else -.1), -8), (74 + (.8 if k % 2 else -.6), -12, 58)) for k in range(4)]
go("charge", 1.0, (0, REST, LEAN), (.2, (-1, -4, -8), (50, 10, 6)), (.55, (1.6, .4, -8), (71, -11, 54)), (.75, TOP, BACK), *shake, (1.0, TOP, BACK))
go("smash", 1.2, (0, (2, 6, -8), (60, -12, 74)), (.05, (0, 6, -12), (48, 2, 88), "linear"), (.1, (-1, 1, -15), (38, 16, 94), "linear"), (.15, (-3, -1, -18), (34, 21, 96), "linear"), (.2, (-3, .6, -17.6), (35, 18, 95)), (.25, (-3, -1, -18), (34, 21, 96)),
   (.6, (-3, -1.4, -17.6), (34, 22, 95)), (.95, (-2, -4, -8.6), (38, 14, 14)), (1.05, (-1, -2.6, -8.6), (45, 12, 0)), (1.2, REST, LEAN))
go("inspect", 3.0, (0, REST, LEAN), (.45, (-11, -14, -14), (70, 0, 2)), (1.1, (-12, -19, -14), (72, 0, 4)), (2.3, (-11, -18, -14), (71, 0, 3)), (2.7, (-1, -4, -8.6), (42, 13, -3)), (3.0, REST, LEAN),
   turn=[(0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.45, (0, 0, 180)), (1.8, (0, 0, 180)), (2.25, (0, 0, 360)), (3.0, (0, 0, 360))])

if __name__ == "__main__": m.save(MODELS / "hands_halberd.bbmodel")

"""River Guard lance for riders: hold the right button and ride. Clips: idle, draw, inspect, strike1, use.

`use` is the lowering to the couched pose while the right button is held; its last frame stays. The damage comes from the
game itself (component kinetic_weapon).

Run: python3 -B hands_lance.py  ->  ../models/hands_lance.bbmodel
"""
from hands_craft import *

m = Kit("hands_lance", density=1)
m.bone("root", (0, 0, 0))
m.bone("lance", (0, 0, 0), "root")


def spiral(f, p, u, v, w, hh):
    """Wide painted band that winds around the shaft."""
    a = {"up": u, "east": hh - 1 - v + 3, "down": 7 + (w - 1 - u), "west": 10 + v}[f] if f not in ("north", "south") else 0
    on = (p[2] + a + 120) % 14 < 5
    r, x = (TEAL, 2) if on else (LACQUER, 2)
    return pick(r, x + (1 if f == "up" else -1 if f == "down" else 0))


m.cube("lance", "shaft", (-1.5, -1, -62), (1.5, 2, -14), spiral)
m.cube("lance", "butt", (-2, -1.5, 4), (2, 2.5, 20), bar(LACQUER, 2, [(16, 20), (9, 10)], BRASS))
m.cube("lance", "grip", (-1.5, -1, -8), (1.5, 2, 4), cord(TEAL, 2))
# hand guard: eight-sided stairs, brass rim around red lacquer on the side of the holder
def shield(f, p, u, v, w, hh):
    if f != "south": return pick(BRASS, 3 if f == "up" else 1 if f == "down" else 2)
    d = max(abs(p[0]), abs(p[1] - .5), (abs(p[0]) + abs(p[1] - .5)) * .7071)
    return pick(BRASS, 3 if p[1] > .5 else 2) if d > 4.6 else pick(LACQUER, 1 if d > 3.6 else 2 + (p[1] > .5)) if d > 2.4 else BRASS[1]


m.drum("lance", "guard0", (0, .5), 5.5, -10, -8, shield, axis=2)
for k, (r, z0, z1, ramp_) in enumerate(((4.5, -12, -10, STEEL), (3.5, -14, -12, STEEL), (2.5, -16, -14, BRASS)), 1):
    m.drum("lance", f"guard{k}", (0, .5), r, z0, z1, plain(ramp_, 2), axis=2)


def head(bone):
    m.cube(bone, "collar", (-2.5, -2, -65), (2.5, 3, -61), plain(BRASS, 2))
    for k, (w_, h_, z0, z1) in enumerate(((2, 1, -70, -65), (3, 1, -75, -70), (2, 1, -80, -75), (1, 1, -85, -80))):
        m.cube(bone, f"head{k}", (-w_, .5 - h_, z0), (w_, .5 + h_, z1), lambda f, p, u, v, w, hh: pick(STEEL, 4 if f in ("east", "west") or u in (0, w - 1) else 3 if u < w / 2 else 2))
    m.cube(bone, "tip", (-.5, 0, -88), (.5, 1, -85), plain(STEEL, 4))


m.bone("gui_lance", (0, 0, 0))                             # the slot shows this one: same head, short shaft
for k, (w_, z0, z1) in enumerate(((2.5, -73, -71), (4, -77, -73), (3, -81, -77), (1.5, -85, -81))):
    m.cube("gui_lance", f"head{k}", (-w_, -.5, z0), (w_, 1.5, z1), lambda f, p, u, v, w, hh: pick(STEEL, 4 if p[0] > 0 else 3))
m.cube("gui_lance", "shaft", (-2, -1.5, -71), (2, 2.5, -55), lambda f, p, u, v, w, hh: pick(TEAL if (p[2] + p[0] + 80) % 8 < 3 else LACQUER, 3))
m.cube("gui_lance", "flag", (2, 0, -70), (9, 1, -64), lambda f, p, u, v, w, hh: pick(TEAL, 4 if p[0] < 3 else 3))
m.cube("gui_lance", "flag_end", (9, 0, -70), (12, 1, -67), plain(TEAL, 3))
m.cube("gui_lance", "guard", (-7, -4.5, -55), (7, 5.5, -52), plain(BRASS, 3))
m.cube("gui_lance", "guard2", (-4, -3, -57), (4, 4, -55), plain(BRASS, 4))
m.cube("gui_lance", "butt", (-2.5, -2, -52), (2.5, 3, -44), plain(LACQUER, 3))
m.cube("gui_lance", "end", (-3, -2.5, -44), (3, 3.5, -42), plain(BRASS, 3))
head("lance")
# pennant: three pieces that hang behind each other
FLAG = ["cccccccccc", "bbbbbbbbbb", "abbyybbbba", "bbyyyybbb.", "abbyybbbb.", "bbbbbbbb..", "aaaaaaaa.."]
FLAGS = ("flag", "flag2", "flag3")
KEY = {"a": TEAL[1], "b": TEAL[2], "c": TEAL[3], "y": BRASS[3]}
for k, (a, b) in enumerate(((0, 4), (4, 7), (7, 10))):
    m.bone(FLAGS[k], (0, -1, -60 + a), FLAGS[k - 1] if k else "lance")
    rows = [r[a:b] for r in FLAG]
    m.plane(FLAGS[k], "silk", (0, -8, -60 + a), (0, -1, -60 + b), lambda f, p, u, v, w, hh, rows=rows: KEY.get(rows[v][u if f == "west" else w - 1 - u], CLEAR))
glove(m, "fp_right_hand", (0, 0, 0), "root", long=30)

REST, LEAN = (-1, -1, -7), (30, 15, 0)


def go(name, seconds, *keys, turn=()):
    c = Clip(m, name, seconds)
    c.pos("root", *((k[0], k[1], *k[3:]) for k in keys)).rot("root", *((k[0], k[2], *k[3:]) for k in keys))
    c.hide("gui_lance")
    if turn: c.rot("lance", *turn)
    arms(c)
    if seconds > .2:
        for k, tip in enumerate((-56, -53, -50)): c.dangle(FLAGS[k], (0, -4, tip), stiff=60 - 10 * k, damp=6, limit=45)
    c.done()


go("idle", .1, (0, REST, LEAN))
go("draw", .8, (0, (10, -40, 6), (70, 40, -30)), (.4, (-2, 1, -9), (38, 12, 4)), (.55, (-.8, -2, -6.6), (27, 16, -1)), (.8, REST, LEAN))
go("inspect", 2.8, (0, REST, LEAN), (.5, (-12, -8, -8), (58, 6, 4)), (1.0, (-12, -9, -8), (60, 6, 5)), (2.0, (-12, -8.6, -8), (59, 6, 4)), (2.45, (-.8, -2, -6.6), (27, 16, -1)), (2.8, REST, LEAN),
   turn=[(0, (0, 0, 0)), (.9, (0, 0, 0)), (2.0, (0, 0, -360), "inout"), (2.8, (0, 0, -360))])

# left button: a thrust that is out in two ticks
go("strike1", .8, (0, (-2, 3, -4), (14, 14, 2)), (.05, (-4, 5, -20), (7, 13, 3), "linear"), (.1, (-5, 5.4, -30), (5, 13, 4), "linear"), (.18, (-5, 5.2, -31), (5, 13, 4)), (.4, (-3, 1, -12), (14, 14, 1)), (.6, (-1, -1.6, -6.4), (28, 15, 0)), (.8, REST, LEAN))
# right button: tucked under the arm, the point comes down with a small overshoot
go("use", .4, (0, (-1, 1, -6), (24, 14, 0)), (.15, (-2.4, 4.4, -4), (2, 9, 0)), (.25, (-2, 3.6, -3.6), (5, 10, 0)), (.4, (-2, 4, -3.8), (4, 9.5, 0)))

if __name__ == "__main__": m.save(MODELS / "hands_lance.bbmodel")

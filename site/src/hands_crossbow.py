"""River Guard repeating crossbow: six bolts in a box, the left hand works the lever. Clips: idle, draw, inspect, fire, reload.

Run: python3 -B hands_crossbow.py  ->  ../models/hands_crossbow.bbmodel
"""
from hands_craft import *

m = Kit("hands_crossbow", density=1)
m.bone("rig", (0, 0, 0))
m.bone("gun", (0, 0, 0), "rig")
m.cube("gun", "tiller", (-1.5, 3, -24), (1.5, 6, 7), grain(LACQUER, 2, 5))
m.cube("gun", "rail", (-.5, 6, -24), (.5, 7, 1), plain(BRASS, 2))
m.cube("gun", "grip", (-1.5, -6, -1), (1.5, 4, 3), cord(TEAL, 2, axis=1), rot=("x", -14), origin=(0, 3, 1))
m.cube("gun", "butt", (-2, 2, 6), (2, 7, 8), plain(BRASS, 2))
m.cube("gun", "stirrup", (-2.5, 2.5, -27), (2.5, 6.5, -24), plain(BRASS, 2))
m.cube("gun", "guard", (-.5, 0, -7), (.5, 1, -3), plain(BRASS, 2))
m.cube("gun", "guard_front", (-.5, 0, -8), (.5, 3, -7), plain(BRASS, 2))
# steel limbs, each of two straight pieces; the string is two thin rods from tip to rail
TIP = 15
for s, side in ((1, "r"), (-1, "l")):
    x = lambda a, b: (min(a * s, b * s), max(a * s, b * s))
    m.bone(f"limb_{side}", (2 * s, 5, -25), "gun", rot=(0, -14 * s, 0))
    a, b = x(2, 9)
    m.cube(f"limb_{side}", "root", (a, 4, -26), (b, 7, -24), plain(STEEL, 2))
    m.bone(f"limb2_{side}", (9 * s, 5, -25), f"limb_{side}", rot=(0, -14 * s, 0))
    a, b = x(9, 15)
    m.cube(f"limb2_{side}", "end", (a, 4.5, -25.5), (b, 6.5, -24.5), plain(STEEL, 3))
    a, b = x(14, 16)
    m.cube(f"limb2_{side}", "horn", (a, 4, -26), (b, 7, -24), plain(BRASS, 3))
    a, b = x(5, 7)
    m.cube(f"limb_{side}", "wrap", (a, 3.5, -26.5), (b, 7.5, -23.5), cord(TEAL, 2, axis=0))
    m.bone(f"string_{side}", (15 * s, 5.5, -19.5), "gun")          # turned towards the rail by every clip
    a, b = x(0, 15)
    m.cube(f"string_{side}", "string", (a, 5.5, -20), (b, 6.5, -19), plain(BONE, 3))
# the box runs on the rail: back = string drawn
m.bone("box", (0, 7, -8), "gun")
m.cube("box", "body", (-2.5, 7, -15), (2.5, 14, -4), lambda f, p, u, v, w, hh: (
    pick(BRASS, 2 + (v == 0)) if v in (0, hh - 1) or (f in ("east", "west") and u in (0, w - 1)) else
    pick(BONE, 3 if v % 2 else 1) if f in ("east", "west") and 2 <= u <= w - 3 and 2 <= v <= 4 else
    grain(LACQUER, 2, 6, axis=1)(f, p, u, v, w, hh)))
m.bone("lid", (3, 14, -10), "box")
m.cube("lid", "lid", (-3, 14, -16), (3, 15, -3), plain(BRASS, 2))
m.cube("lid", "knob", (-1, 15, -14), (1, 16, -12), plain(TEAL, 3))
# the slide: a bar under the box that sticks out to the left, the left fist pumps it
m.cube("box", "slide", (-10, 4, -11), (3, 6, -9), cord(TEAL, 2, axis=0))
m.cube("box", "slide_end", (-11, 3.5, -11.5), (-10, 6.5, -8.5), plain(BRASS, 3))
m.cube("box", "bracket", (2, 3, -12), (3, 8, -8), plain(STEEL, 2))
m.cube("box", "bracket_l", (-3, 3, -12), (-2, 8, -8), plain(STEEL, 2))
# the bolt that leaves, and the bundle that goes in
m.bone("fp_bolt", (0, 7.5, -24), "gun")
m.cube("fp_bolt", "shaft", (-.5, 7, -32), (.5, 8, -18), grain(LACQUER, 3, 7))
m.cube("fp_bolt", "head", (-1, 6.5, -34), (1, 8.5, -32), plain(STEEL, 3))

glove(m, "fp_hand_r", (0, 0, 0), "rig")
F = (-6.5, 4.5, -10)
glove(m, "fp_hand_l", F, "rig", side=-1, arm=(24, 40, 0), long=46)
m.bone("fp_bundle", F, "fp_hand_l")
for k in range(6):
    x, y = F[0] + 3.5 + k % 3, F[1] - 2 - k // 3
    m.cube("fp_bundle", f"bolt{k}", (x, y, F[2] - 6), (x + 1, y + 1, F[2] + 4), lambda f, p, u, v, w, hh, k=k: pick(STEEL, 3) if p[2] < F[2] - 4 else pick(LACQUER, 3 - k % 2 + (f == "up")))
m.cube("fp_bundle", "tie", (F[0] + 3, F[1] - 3.5, F[2] - 1), (F[0] + 7, F[1] - .5, F[2]), plain(TEAL, 3))

HIP, AIM = (-1.5, .5, -3), (4, 13, 3)
at = lambda x, y, z: (x - F[0], y - F[1], z - F[2])
import math


def works(c, slide, *hand_free):
    """The box position drives string and lever: slide(t) in units, 0 = drawn (back), 9 = at the front."""
    for i, side, s in ((0, "r", 1), (1, "l", -1)):
        def ang(t, s=s):                                            # string end sits just behind the box front
            dz = -(15.5 - 8 * 0) + 19.5 - slide(t)                  # from the tip back to the nock
            return (0, s * math.degrees(math.atan2(dz, 15)), 0)
        c.put(f"string_{side}", "rotation", c._grid(ang))
        c.put(f"limb_{side}", "rotation", c._grid(lambda t, s=s: (0, s * (slide(t) - 9) * .5, 0)))
    c.put("box", "position", c._grid(lambda t: (0, 0, -slide(t))))
    return c


def on_lever(c, slide):
    """The left fist stays on the bar."""
    return lambda t: (0, 0, -slide(t))


def ride(c, slide, keys=None):
    p = on_lever(c, slide)
    if keys is None: c.put("fp_hand_l", "position", c._grid(p))
    else: c.pos("fp_hand_l", *[(k[0], p(k[0]) if k[1] is None else k[1], *k[2:]) for k in keys])


still = lambda t: 0.0
c = Clip(m, "idle", .1); c.pos("rig", (0, HIP)).rot("rig", (0, AIM)); works(c, still); ride(c, still); arms(c.hide("fp_bolt", "fp_bundle")).done()

c = Clip(m, "draw", .55)
c.pos("rig", (0, (6, -24, 6)), (.25, (-2.4, 1, -5)), (.38, (-2, -1.6, -3.4)), (.55, HIP))
c.rot("rig", (0, (-30, 40, -40)), (.25, (10, 11, 6)), (.38, (2, 13, 2)), (.55, AIM))
works(c, still); ride(c, still); arms(c.hide("fp_bolt", "fp_bundle")).done()

# the string snaps in one tick, then the lever goes forward and comes back drawn: ten ticks in all
c = Clip(m, "fire", .5)
go = curve([(0, (4, 0, 0)), (.05, (9, 0, 0), "linear"), (.1, (9, 0, 0)), (.35, (0, 0, 0), "inout"), (.5, (0, 0, 0))])
box = lambda t: float(go(t)[0])
c.pos("rig", (0, (-2, -1, -2.6)), (.05, (-2, -.4, -.4)), (.1, (-2, -.8, -2)), (.2, (-2, -1.8, -4.8)), (.35, (-2, -.6, -3)), (.5, HIP))
c.rot("rig", (0, (6, 13, 3)), (.05, (9, 12.5, 3)), (.2, (1, 13, 5)), (.35, (6, 13, 1.5)), (.5, AIM))
works(c, box); ride(c, box)
c.scale("fp_bolt", (0, 1), (.05, 1), (.1, 0, "hold"), (.5, 0)).pos("fp_bolt", (0, (0, 0, -4)), (.05, (0, 0, -30), "linear"), (.5, (0, 0, -30)))
arms(c.hide("fp_bundle")).done()

# turned on its side, lid open, six bolts in, lid shut with a slap, hand back on the lever
c = Clip(m, "reload", 1.9)
TIP_P, TIP_R = (-7, -3, -7), (16, 24, -26)
c.pos("rig", (0, HIP), (.25, TIP_P), (.95, (-7, -3.2, -7)), (1.0, (-7, -4, -7)), (1.25, TIP_P), (1.32, (-7, -4.6, -6.6)), (1.45, TIP_P), (1.75, (-2, -.4, -4.4)), (1.9, HIP))
c.rot("rig", (0, AIM), (.25, TIP_R), (1.25, TIP_R), (1.32, (12, 24, -22)), (1.45, TIP_R), (1.75, (6, 13, 5)), (1.9, AIM))
c.rot("lid", (0, (0, 0, 0)), (.3, (0, 0, 0)), (.42, (0, 0, -112), "back"), (1.2, (0, 0, -112)), (1.3, (0, 0, 0), "in"), (1.9, (0, 0, 0)))
works(c, still)
LOW = at(-22, -20, -6)
ride(c, still, [(0, None), (.12, None), (.24, at(-6, 12, -16)), (.36, at(-6, 15, -13)), (.56, LOW), (.62, LOW), (.84, at(-6, 20, -9)), (.96, at(-6, 14, -9), "in"), (1.02, at(-6, 15, -9)), (1.14, at(-8, 17, -7)), (1.3, at(-5, 13, -12), "in"), (1.38, at(-6, 14, -12)), (1.6, None), (1.9, None)])
c.show("fp_bundle", (.56, .98), fade=.05); arms(c.hide("fp_bolt"), left=(-62, -16, -2)).done()

c = Clip(m, "inspect", 2.6)
c.pos("rig", (0, HIP), (.4, (-9, 2, -9)), (1.1, (-9.5, 2.5, -9)), (1.5, (-6, -2, -10)), (2.1, (-6, -1.6, -10)), (2.35, (-2, -1.6, -3.4)), (2.6, HIP))
c.rot("rig", (0, AIM), (.4, (14, 62, 6)), (1.1, (17, 68, 8)), (1.5, (40, 4, -14)), (2.1, (44, 2, -17)), (2.35, (2, 14, 2)), (2.6, AIM))
pump = curve([(0, (0, 0, 0)), (.55, (0, 0, 0)), (.72, (5, 0, 0)), (.9, (0, 0, 0)), (2.6, (0, 0, 0))])
slow = lambda t: float(pump(t)[0])
works(c, slow); ride(c, slow); arms(c.hide("fp_bolt", "fp_bundle")).done()

if __name__ == "__main__": m.save(MODELS / "hands_crossbow.bbmodel")

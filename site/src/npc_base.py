"""Shared body, colours and small habits of the five villagers (bear, cat, rabbit, toad, buffalo).

In the scripts every villager has the same bone names, two-part arms and legs solved by IK, eyelids, brows and a mouth,
so clips can be written the same way. Looks, proportions and the tree of the finished file (TREE at the end,
see rig.py) come from each npc_*.py file.
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from model_kit import *  # noqa: E402,F401,F403
from model_kit import CLEAR, SIDES, Clip, Kit, Limb, art, cloth, flat, pick, ramp, soft, tone  # noqa: E402
from rig import arrange  # noqa: E402,F401

MODELS = HERE.parent / "models"
INK = ramp("17121d", "2a2130", "44374a", "655468", "8d7a8c")
WHITE = ramp("a08fa8", "c9bccb", "e8dfe2", "f8f3ee", "ffffff")
CREAM = ramp("b08a5e", "d2ae7e", "ecd2a4", "f8e7c6", "fff8e6")
RED = ramp("6b1a2b", "94252f", "c23a35", "de6145", "f39468")
GOLD = ramp("7a4a1c", "a86c22", "d69a30", "f2c44e", "ffe98c")
WOOD = ramp("452a1f", "633e28", "845632", "a67341", "c99459")
DARKWOOD = ramp("2b1a1a", "3f2723", "57372a", "704a34", "8c6142")
STRAW = ramp("8a5a26", "b57f35", "d9a84a", "efc96c", "fbe59c")
IRON = ramp("252836", "3a4052", "566076", "7c889c", "adb9c6")
BLUSH = ramp("b5555a", "d9777a", "f09c96", "f9bcae", "ffdccd")
FIRE = ramp("c23a1a", "f0701c", "ffa52e", "ffd75a", "fff8c4")


class Act(Clip):
    """Clip with body language: in `bend`, x > 0 leans forward or looks down, y > 0 turns to the own left,
    z > 0 tilts to the own left."""
    def bend(s, bone, *keys):
        return s.rot(bone, *[(k[0], (-k[1][0], k[1][1], k[1][2]), *k[2:]) for k in keys])


class Villager:
    """Skeleton builder. Sizes in units: hip = leg length, chest = height of the shoulders."""

    def __init__(s, name, hip, waist, shoulder, neck, leg=(3.0, 3.6), arm=(4.2, 3.8), reach=(7, 7), stance=3.6,
                 skin=None, sleeve=None, trouser=None, palm=None, foot=None, depth=0.0):
        m = s.m = Kit(name, density=2)
        s.name, s.hip, s.neck, s.shoulder = name, hip, neck, shoulder
        m.bone("root", (0, 0, 0))
        m.bone("body", (0, hip, depth), "root")
        m.bone("chest", (0, waist, depth), "body")
        m.bone("h_head", neck, "chest")
        s.arms, s.legs, s.foot = {}, {}, {}
        a, b = reach
        sx, sy, sz = shoulder
        w, wl = arm[0] / 2, arm[1] / 2
        for d, nm in SIDES:
            x = sx * d
            m.bone(f"arm_{nm}", (x, sy, sz), "chest")
            m.cube(f"arm_{nm}", "upper", (x - w, sy - a - .6, sz - w), (x + w, sy + w * .7, sz + w), sleeve, skip=("down",))
            m.bone(f"fore_{nm}", (x, sy - a, sz), f"arm_{nm}")
            m.cube(f"fore_{nm}", "lower", (x - wl, sy - a - b + .4, sz - wl), (x + wl, sy - a + wl * .8, sz + wl), sleeve)
            wy = sy - a - b
            m.bone(f"hand_{nm}", (x, wy, sz), f"fore_{nm}")
            s.arms[nm] = Limb(f"arm_{nm}", f"fore_{nm}", f"hand_{nm}", (x, wy - 1.8, sz), (d, -.7, .35))
            if palm: palm(m, f"hand_{nm}", x, wy, sz, d)
        w, wl = leg[0] / 2, leg[1] / 2
        for d, nm in SIDES:
            x = stance * d
            knee, ankle = hip * .52, 1.6
            m.bone(f"leg_{nm}", (x, hip, depth), "body")
            m.cube(f"leg_{nm}", "thigh", (x - w, knee - .5, depth - w), (x + w, hip + 1, depth + w), trouser)
            m.bone(f"shin_{nm}", (x, knee, depth), f"leg_{nm}")
            m.cube(f"shin_{nm}", "shin", (x - wl, ankle - .4, depth - wl), (x + wl, knee + .5, depth + wl), trouser)
            m.bone(f"foot_{nm}", (x, ankle, depth), f"shin_{nm}")
            s.legs[nm] = Limb(f"leg_{nm}", f"shin_{nm}", f"foot_{nm}", (x, 0, depth), (d * .25, 0, -1))
            s.foot[nm] = (x, 0, depth)
            if foot: foot(m, f"foot_{nm}", x, depth, d)

    def face(s, z, eyes, lid, brow=None, mouth=None, size=(1.6, 2.2)):
        """Lids, brows and mouth. eyes = (x, y) of the right eye's centre; z = front of the face."""
        m = s.m
        (ex, ey), (w, hh) = eyes, size
        for d, nm in SIDES:
            x = ex * d
            m.bone(f"lid_{nm}", (x, ey + hh / 2 + .2, z - .1), "h_head")
            m.plane(f"lid_{nm}", "lid", (x - w / 2 - .2, ey - hh / 2 - .2, z - .1), (x + w / 2 + .2, ey + hh / 2 + .2, z - .1), lid)
            if brow:
                bw, by, r = brow
                m.bone(f"brow_{nm}", (x, by, z), "h_head")
                m.cube(f"brow_{nm}", "brow", (x - bw / 2, by - .4, z - .5), (x + bw / 2, by + .5, z + .4), flat(r, 2))
        if mouth:
            mx, my, mw, mh, mz = mouth
            m.bone("mouth", (mx, my, mz), "h_head")
            def inside(f, p, u, v, w_, h_):
                if (u in (0, w_ - 1)) and v in (0, h_ - 1): return CLEAR
                return pick(BLUSH, 1) if v >= h_ - max(1, h_ // 3) else (92, 28, 44, 255)
            m.plane("mouth", "mouth", (mx - mw / 2, my - mh, mz), (mx + mw / 2, my, mz), inside)

    def clip(s, name, length, loop=False):
        return Act(s.m, name, length, loop)

    def stand(s, c, **moved):
        """Feet stay on the floor while the body moves. moved: r=[keys] or l=[keys] of (t, (dx, dy, dz)) for steps."""
        c.pos("body", (0, (0, -.7, 0)))               # soft knees: a straight leg cannot give way
        for _, nm in SIDES:
            p = s.foot[nm]
            keys = moved.get(nm) or [(0, (0, 0, 0))]
            c.reach(s.legs[nm], *[(k[0], tuple(a + b for a, b in zip(p, k[1])), None, None, *k[2:3]) for k in keys])

    def save(s, tree, restless=()):
        """tree: how the file is put together, see rig.py. restless: soft parts that may still swing when a clip is over."""
        print("  clips:", *(f"{name} {length}" for name, length in arrange(s.m, tree, restless=restless).items()))
        s.m.save(str(MODELS / f"{s.name}.bbmodel"), names="keep")


def paw(fur, pad=None):
    """Big mitten paw with a thumb; fingers are painted."""
    def build(m, bone, x, wy, z, d):
        def knuckles(f, p, u, v, w, hh):
            if f in ("down", "north", "south") and v > hh - 4 and f != "down" and u in (w // 3, w - 1 - w // 3): return pick(fur, .4)
            if pad and f == ("west" if d > 0 else "east") and 1 < u < w - 2 and 1 < v < hh - 1: return pick(pad, 2)
            return soft(fur, 2.4)(f, p, u, v, w, hh)
        m.cube(bone, "palm", (x - 1.6, wy - 3.4, z - 2), (x + 1.6, wy + .5, z + 2), knuckles)
        m.cube(bone, "thumb", (x - .7 - d * 1.2, wy - 2.2, z - 3), (x + .7 - d * 1.2, wy - .1, z - 1.4), soft(fur, 2.8), rot=("x", 22.5))
    return build


def blob(m, bone, name, c, r, paint, squash=.85, glow=False):
    """Round puff from two crossed cubes and a taller core: smoke, flour, cloud, dough."""
    x, y, z = c
    q = r * squash
    m.cube(bone, name + "_a", (x - r, y - q * .72, z - r * .8), (x + r, y + q * .72, z + r * .8), paint, glow=glow)
    m.cube(bone, name + "_b", (x - r * .8, y - q * .66, z - r), (x + r * .8, y + q * .66, z + r), paint, rot=("y", 22.5), glow=glow)
    m.cube(bone, name + "_c", (x - r * .66, y - q, z - r * .66), (x + r * .66, y + q, z + r * .66), paint, rot=("y", 45), glow=glow)

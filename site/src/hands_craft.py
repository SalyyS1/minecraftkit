"""Shared craft of the River Guard arms: palette, paints, gloves and the camera. One texel per unit in the whole set.

Space: the weapon points north (-Z), +X is right, the right fist sits on the origin. In first person the game
puts that origin low on the right of the eye; EYE is the camera in the same units, so poses are made by looking.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "models"
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402,F401
import numpy as np  # noqa: E402
from model_kit import Clip, Kit, arc, art, between, curve, euler, unit  # noqa: E402,F401

STEEL = ramp("2a3040", "47525f", "6f7e8b", "9fb0b6", "d9e4e0")
BRASS = ramp("55301f", "8a5828", "bf8a37", "e5bc5c", "fbeaa6")
LACQUER = ramp("34131a", "562022", "7f2d28", "a64634", "c96d4a")     # red lacquered wood
TEAL = ramp("14343f", "1d555c", "2b7d7b", "4fa896", "91d3b6")        # silk cord
LEATHER = ramp("33211f", "53362c", "7a513b", "a2744f", "c69a6c")
SLEEVE = ramp("1c2033", "2a314a", "3f4a67", "5d6b88")
BONE = ramp("6d5a4c", "a08a6d", "cdb98f", "efe2bd")
SPARK = ramp("d9541e", "f58f2a", "ffc94f", "fff1a8", "fffdf0")
SMOKE = ramp("5d5f66", "85878c", "b1b2b2", "dcdbd5")
SIDE = ("north", "south", "east", "west")


def plain(r, i=2):
    """Quiet surface: light from above, one lighter top row, one darker bottom row."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"): return pick(r, i + (1 if f == "up" else -1))
        return pick(r, i + (1 if v == 0 and hh > 1 else -1 if v == hh - 1 and hh > 2 else 0))
    return paint


def bar(r, i=2, bands=(), other=None):
    """Long bar along Z: lit upper edge, and rings of another ramp at the given z."""
    def paint(f, p, u, v, w, hh):
        rr = other if any(a <= p[2] < b for a, b in bands) else r
        x = i + (1 if f == "up" else -1 if f == "down" else 1 if v == 0 and hh > 1 else -1 if v == hh - 1 and hh > 1 else 0)
        if f == "up" and w > 2 and u == w - 1: x -= 1
        return pick(rr, x)
    return paint


def grain(r, i=2, seed=0, axis=2):
    """Lacquered wood: long streaks along the piece, never single dots."""
    def paint(f, p, u, v, w, hh):
        a = p[axis]
        c = {"up": p[0], "down": p[0]}.get(f, p[1] if axis != 1 else (p[2] if f in ("east", "west") else p[0]))
        streak = h(seed, int(c + 40), int((a + 60 + 7 * h(seed, int(c + 40))) // 5))
        x = i + (1 if f == "up" else -1 if f == "down" else 0) + (.8 if streak > .78 else -.8 if streak < .2 else 0)
        if f in SIDE and v == 0 and axis != 1: x += .7
        return pick(r, x)
    return paint


def cord(r, i=2, axis=2, step=3):
    """Silk cord wound around a grip."""
    def paint(f, p, u, v, w, hh):
        a = p[axis] + (p[1] if axis != 1 and f in SIDE else p[0]) * .5
        k = int((a + 90) % step)
        return pick(r, i + (1 if k == 0 else -1 if k == step - 1 else 0) - (1 if f == "down" else 0))
    return paint


def blade(r, edge=-1, i=2):
    """Steel with one bright edge: edge = -1 the lower side, 1 the upper side, 0 both."""
    def paint(f, p, u, v, w, hh):
        if f in ("east", "west"):
            if (edge >= 0 and v == 0) or (edge <= 0 and v == hh - 1): return pick(r, 4)
            return pick(r, i + (1 if v == 1 and edge < 0 else 0) - (1 if v == hh // 2 and hh > 4 else 0))
        return pick(r, 4 if f == ("down" if edge < 0 else "up") else i + 1)
    return paint


def glove(m, bone, at, parent=None, side=1, rot=(0, 0, 0), arm=(52, 6, 0), long=16, thumb=True):
    """Fist with cuff and sleeve. `at` is the middle of the fist, `arm` the turn of the forearm. Bones start with fp_,
    so the export leaves them out when others look at the weapon."""
    x, y, z = at
    m.bone(bone, at, parent, rot=rot)
    m.cube(bone, "fist", (x - 2, y - 2, z - 3), (x + 2, y + 3, z + 2), plain(LEATHER, 1))
    lo, hi = (x - 3, x - 2) if side > 0 else (x + 2, x + 3)
    m.cube(bone, "fingers", (lo, y - 2, z - 3), (hi, y + 3, z + 1), lambda f, p, u, v, w, hh: pick(LEATHER, [3, 1, 2, 1, 2][v] if f in SIDE else 3 if f == "up" else 0))
    m.cube(bone, "knuckles", (lo, y - 2, z - 4), (x + 2 if side > 0 else hi, y + 3, z - 3), lambda f, p, u, v, w, hh: pick(LEATHER, [3, 1, 2, 1, 2][v] if f in SIDE else 3 if f == "up" else 0))
    if thumb: m.cube(bone, "thumb", (x - 1 - side, y + 3, z - 4), (x + 1 - side, y + 4, z), plain(LEATHER, 3))
    fore = bone.replace("hand", "arm")
    m.bone(fore, (x, y, z + 2), bone, rot=(arm[0], arm[1] * side, arm[2]))
    m.cube(fore, "cuff", (x - 3, y - 3, z + 1), (x + 3, y + 3, z + 4), by_row(LEATHER, BRASS))
    m.cube(fore, "sleeve", (x - 2.5, y - 2.5, z + 4), (x + 2.5, y + 2.5, z + 4 + long), folds)
    return bone


def by_row(r, trim):
    """Cuff with a stud row at its far edge."""
    def paint(f, p, u, v, w, hh):
        far = u if f == "west" else w - 1 - u if f == "east" else v if f == "down" else hh - 1 - v
        if f in ("up", "down", "east", "west") and far == 0: return pick(trim, 2 if f != "up" else 3)
        return pick(r, 2 if f == "up" else 1)
    return paint


def folds(f, p, u, v, w, hh):
    """Dark cloth sleeve with wide folds across the arm."""
    k = int(p[2] + p[0] * .5 + 60) % 7
    return pick(SLEEVE, (2 if f == "up" else 0 if f == "down" else 1) + (1 if k == 0 else -.6 if k == 6 else 0))


ELBOW = {"right": (9, -26, 14), "left": (-34, -26, 12)}    # where the arms leave the picture, in units from the origin


def arms(c, *hands, left=ELBOW["left"]):
    """Turns every forearm towards its elbow, whatever the fist does. Call it after the fists have moved."""
    for hand in hands or ("fp_right_hand", "fp_left_hand"):
        bone, out = hand.replace("hand", "arm"), []
        if bone not in c.m.bones: continue
        rest, near = np.array(c.m.bones[bone]["rotation"], float), np.zeros(3)
        for i in range(c.n + 1):
            _, turn, at = c.world(hand, i)
            near = euler(between((0, 0, 1), turn.T @ unit(np.array(left if "left" in hand else ELBOW["right"]) - at)), near)
            out.append(near - rest)
        c.ch.pop((bone, "rotation"), None)
        c.put(bone, "rotation", np.array(out))
    return c


def finish(m, name, root="root"):
    """After the last clip: the bone that carries the weapon also holds its cubes, and only what moves or is read by its name
    (fp_, gui_) keeps a bone of its own. Then the file is written."""
    m.join_still(root, keep=[b for b in m.bones if b.startswith(("fp_", "gui_"))])
    m.rename({root: name})
    m.save(MODELS / f"{m.name}.bbmodel")

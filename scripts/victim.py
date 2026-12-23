"""The adventurer who dies in the kill effects: one figure for all of them. Import it: from victim import add_victim.
fit_victim(M) before M.save takes away the joints that the effect does not use."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bbmodel_writer import CLEAR, h, pick, ramp  # noqa: E402

# ---------------------------------------------------------------- colour
SKIN = ramp("9c5a45", "c98363", "e6a981", "f6c9a0")
HAIR = ramp("4a1f1c", "74301f", "a34a24", "cf7430", "eba04a")
VEST = ramp("3b1d26", "5c2c2f", "844036", "ab5b41", "cd8053")
SHIRT = ramp("8d7f86", "b9ab9f", "ddd0b8", "f6edd3")
PANTS = ramp("262a45", "363d5e", "4b5578", "667294")
BOOT = ramp("231a22", "3a2a2c", "573e36", "7b5a44")
SCARF = ramp("8a4a1c", "bd7422", "e3a433", "f8d265")
GOLD = ramp("6b3a1e", "a8642a", "dc9c3c", "f7ce62", "fff2b0")
STEEL = ramp("39415f", "5c6a8c", "8b9cb9", "bccbdc", "eef6fa")
GRIP = ramp("37305c", "574c8a", "7f73b8")
def tone(ramp_, base, f, p, seed=""):
    """Ramp step with a soft top light and small clusters that follow the cloth."""
    row = math.floor(p[1] / 1.5)
    n = h(seed, math.floor(p[0] + row * .5), row, math.floor(p[2]))
    base += {"down": -1, "up": .5}.get(f, 0) + (.8 if n > .86 else -.8 if n < .16 else 0)
    return pick(ramp_, base)


# ---------------------------------------------------------------- body paint, in resting model space
def torso(f, p, *_):
    x, y, z = p
    ax = abs(x)
    if 13 <= y < 14.5:                                             # belt
        if f == "north" and ax < 1:
            return pick(GOLD, 1 if ax < .5 and 13.5 <= y < 14 else 3)
        return pick(BOOT, 2 if y >= 14 else 1)
    if f == "north":
        neck = (y - 19.5) * .45
        if y > 19.5 and ax < neck:                                 # open collar
            return pick(SHIRT, 2.6 if ax < neck - .6 else 1)
        if y < 19.5 and y > 14.5 and ax < .5:                      # lacing
            return pick(SHIRT, 2) if math.floor(y) % 2 else pick(VEST, 0)
    if f in ("north", "south") and 2.5 <= ax < 3:                  # seams
        return pick(VEST, 1)
    if y < 12.5:
        return pick(VEST, 1)
    if f == "south" and ax < 1.5 and 17 < y < 23:                  # back panel
        return pick(VEST, 1.2 if ax > 1 else 2)
    return tone(VEST, 2.4 + (y - 18) * .1, f, p, "v")


def arm(f, p, *_):
    x, y, z = p
    if y < 14:
        return tone(SKIN, 2 - (y < 12.5) * .8, f, p, "s")
    if y < 17.5:                                                   # bracer
        if y < 14.5 or y >= 17:
            return pick(GOLD, 2.4 if y >= 17 else 1.6)
        return pick(BOOT, 1) if math.floor(y * 2 + abs(z)) % 4 == 0 else tone(BOOT, 2.3, f, p, "b")
    fold = math.floor((y + (x + z) * .5) * 2) % 7
    return pick(SHIRT, 1 if fold == 0 else 3 if fold in (1, 2) else 2)


def leg(f, p, *_):
    x, y, z = p
    if y < .5:
        return pick(BOOT, 0)
    if y < 5.5:
        if 3 <= y < 3.5 or (f == "north" and 1.5 < abs(x) < 2.5 and math.floor(y * 2) % 2):
            return pick(BOOT, 1)
        return tone(BOOT, 2 + (y - 3) * .15, f, p, "b")
    if 6.5 < y < 9 and f == "north" and .8 < abs(x) < 3.2:         # knee patch
        return pick(PANTS, 3 if y > 8.5 else 2.4)
    return tone(PANTS, 1.5 + (y - 8) * .12, f, p, "p")


def head(f, p, *_):
    x, y, z = p
    ax = abs(x)
    if f == "north":
        if y < 30 - (h("fr", math.floor(x)) > .5) * .5:
            if 27.5 <= y < 28 and 1 <= ax < 3:                     # closed eyes
                return pick(HAIR, 0)
            if 27 <= y < 27.5 and (2.5 <= ax < 3 or 1 <= ax < 1.5):
                return pick(SKIN, 0)
            if 29 <= y < 29.5 and 1 <= ax < 3:
                return pick(HAIR, 1)
            if 25.5 <= y < 26 and ax < 1:
                return pick(SKIN, 0)
            if 26.5 <= y < 27 and ax < .5:
                return pick(SKIN, 1)
            return pick(SKIN, 1 if y < 24.5 else 1.4 if ax > 3.5 else 3 if 26 <= y < 27 and ax > 1.5 else 2)
    if f == "down" or (f in ("east", "west") and z < 1 and y < 28):
        if f != "down" and -.5 <= z < 1 and 26 <= y < 28:
            return pick(SKIN, 1)
        return pick(SKIN, 1 if f == "down" else 1.7)
    return hair(f, p)


def hair(f, p, *_):
    x, y, z = p
    s = x if f in ("north", "south") else z if f in ("east", "west") else x + math.floor(z / 2)
    lock = h("lock", math.floor(s))
    return pick(HAIR, 1.4 + lock * 1.5 + (y > 30.5) * .8 - (y < 26) * .8 + (30 <= y < 30.5) * .6)


def fringe(low):
    """Hair shell with a jagged lower edge."""
    def paint(f, p, *_):
        s = p[0] if f in ("north", "south") else p[2]
        if f == "down" or (f != "up" and p[1] < low + h("cut", f, math.floor(s)) * 1.8):
            return CLEAR
        return hair(f, p)
    return paint


def flat(ramp_, i, seed="f"):
    return lambda f, p, *_: tone(ramp_, i, f, p, seed)


# ---------------------------------------------------------------- rig
BONES = ("victim", "victim_body", "victim_chest", "victim_head", "victim_scarf", "victim_left_arm", "victim_left_forearm", "victim_right_arm",
         "victim_right_forearm", "victim_left_leg", "victim_left_shin", "victim_right_leg", "victim_right_shin")


def add_victim(M, parent=None):
    """The slain adventurer, 32 units tall, standing at the origin and looking north. Move `victim`, bend the others.

    `victim` has its pivot at the feet (0, 0, 0). In the game the player who died takes this place: there only the
    position, the yaw and the size of `victim` count, so tell the story with those three and use the limbs as a bonus.
    """
    M.bone("victim", (0, 0, 0), parent)
    M.bone("victim_body", (0, 12, 0), "victim")
    M.bone("victim_chest", (0, 16, 0), "victim_body")
    M.bone("victim_head", (0, 24, 0), "victim_chest")
    M.cube("victim_body", "victim_pelvis", (-4, 12, -2), (4, 16, 2), torso, skip=("up",))
    M.cube("victim_chest", "victim_ribs", (-4, 16, -2), (4, 24, 2), torso, skip=("down",))
    M.cube("victim_head", "victim_skull", (-4, 24, -4), (4, 32, 4), head)
    M.cube("victim_head", "victim_hair_top", (-4.5, 28, -4.5), (4.5, 32.5, 4.5), fringe(28.8), skip=("down",))
    M.cube("victim_head", "victim_hair_back", (-4.5, 24.5, 1), (4.5, 28, 4.5), fringe(24.4), skip=("up", "north"))
    tuft = lambda f, p, u, v, w, hh: CLEAR if v > hh * (.35 + .65 * h("tf", u // 2)) else hair(f, p)
    M.cube("victim_head", "victim_hair_tail", (-3.5, 21.5, 4.4), (3.5, 25.5, 4.4), tuft)
    M.cube("victim_chest", "victim_scarf_collar", (-3.2, 22.8, -2.8), (3.2, 25, 2.8), flat(SCARF, 2.2, "sc"))
    M.bone("victim_scarf", (2, 23.5, 2.6), "victim_chest")
    cloth = lambda f, p, u, v, w, hh: CLEAR if v > hh * (.7 + .3 * h("torn", u // 2)) else pick(SCARF, 1 if p[1] % 3 < .5 else 2 + (math.floor(p[0] * 2) % 3 == 0))
    M.cube("victim_scarf", "victim_scarf_tail", (.5, 11, 2.7), (3.5, 24, 2.7), cloth)
    for side, sx in (("right", 1), ("left", -1)):
        def X(a, b):
            return sorted((sx * a, sx * b))
        (a0, a1), (l0, l1) = X(4, 8), X(0, 4)
        M.bone(f"victim_{side}_arm", (sx * 5, 22, 0), "victim_chest")
        M.bone(f"victim_{side}_forearm", (sx * 6, 18, 0), f"victim_{side}_arm")
        M.bone(f"victim_{side}_leg", (sx * 2, 12, 0), "victim_body")
        M.bone(f"victim_{side}_shin", (sx * 2, 6, 0), f"victim_{side}_leg")
        M.cube(f"victim_{side}_arm", "victim_upper_arm", (a0, 18, -2), (a1, 24, 2), arm)
        M.cube(f"victim_{side}_forearm", "victim_forearm", (a0, 12, -2), (a1, 18, 2), arm)
        M.cube(f"victim_{side}_leg", "victim_thigh", (l0, 6, -2), (l1, 12, 2), leg)
        M.cube(f"victim_{side}_shin", "victim_shin", (l0, 0, -2), (l1, 6, 2), leg)
        M.cube(f"victim_{side}_shin", "victim_cuff", (l0 - .4, 4.5, -2.4), (l1 + .4, 6, 2.4), flat(BOOT, 2.8))
        if side == "left":                                              # one shoulder guard breaks the symmetry
            M.cube("victim_left_arm", "victim_pauldron", (-9, 21.5, -2.6), (-4.2, 24.8, 2.6), lambda f, p, *_: pick(GOLD, 2.6) if p[1] < 22 else tone(BOOT, 2.2, f, p, "pd"))


def fit_victim(M):
    """After the last clip: the figure keeps only the joints that this effect bends, everything else becomes one piece with the part
    that carries it. The parts lose their "victim_" where no other part of the model has the short name."""
    M.join_still("victim")
    short = {n: n.removeprefix("victim_") for n in M.bones if n.startswith("victim_")}
    M.rename({n: s for n, s in short.items() if s not in M.bones})
    figure = M.bones["victim"]
    if figure in M.roots:                                               # the effect itself comes first, its stand-in second
        M.roots.remove(figure)
        M.roots.insert(1, figure)

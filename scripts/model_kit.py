"""Build characters, props and furniture from Python: shapes, pixel paint, motion, export.

Sits on top of bbmodel_writer.py. Units: 16 = one block. The front faces north (-Z), so +X is
the creature's own right hand, on the left of a picture taken from the front.

    from model_kit import *
    m = Kit("baker")
    RED = tone("b8433a")                                   # hue-shifted ramp, dark to light
    m.bone("body", (0, 12, 0))
    m.bevel("body", "belly", (-5, 10, -4), (5, 20, 4), 1.5, cloth(RED, "belly"))
    c = Clip(m, "idle", 3, loop=True)
    c.rot("body", (0, (0, 0, 0)), (1.2, (6, 0, 0)), (3, (0, 0, 0)))   # smooth, never overshoots
    c.sway("body", rot=(1, 0, 0), cycles=2)                 # layers add up
    c.dangle("hat_tip", tip=(0, 40, 6))                     # lags behind by itself
    c.done()
    m.hitbox(10, 26, eyes=22)                               # a creature needs one; see also point and folder
    m.save("baker.bbmodel")

The tree follows from what this one thing moves: a bone for every part that a clip turns or a plugin looks up, the rest are cubes
in it. Several cubes with one motion share one bone. Effect pieces hang where they are used, or together under m.folder("vfx").

Order inside a clip: body and head first, then `reach` (arms and legs by IK, so hands stay on
props and feet stay on the floor), then `carry` (props that follow a hand), then `dangle`
(hair, cloth, hats). Each step reads the motion made by the steps before it.

The names in your script are for your script. `save` writes the names people use into the file (see names_kit.py): arm_r becomes
right_arm, tail_1 becomes tail, tail_2 tail2, and cubes are called cube. m.save(path, named=("blade",)) keeps the name of a cube
that somebody has to find. Name the clips yourself after what one sees: idle, roar, tail_swipe, hammer.

A clip ends where its motion ends: c.done(trim=True) cuts what stands still at the end, to the tick.
Clips are sampled at 20 per second and thinned to linear keys, so the game, Blockbench and the
web viewer show the same motion, and every key sits on a server tick.

    python model_kit.py sheet model.bbmodel out.jpg work --frames 9 --view -30:12
"""
from __future__ import annotations

import colorsys
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import names_kit  # noqa: E402
from bbmodel_writer import CLEAR, FACES, Model, h, pick, ramp, wave  # noqa: E402,F401

RATE = 20                       # samples per second = server ticks
SIDES = ((1, "r"), (-1, "l"))   # +X is the creature's right hand when it looks north
VERT = ("north", "south", "east", "west")


# ================================================================ colour
def tone(base, steps=5, contrast=1.0, shift=1.0):
    """Ramp around one colour, dark to light. Lights turn towards yellow, shadows away from it and
    a little richer, as in hand-made pixel art. `base` is the middle step."""
    r, g, b = (int(base.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, sat, val = colorsys.rgb_to_hsv(r, g, b)
    out, mid = [], (steps - 1) / 2
    to_yellow = ((1 / 6 - hue + .5) % 1) - .5            # signed, shortest way round
    pull = max(-1, min(1, to_yellow * 6)) * (0.35 if .5 < hue < .8 else 1)
    for i in range(steps):
        x = (i - mid) / mid if mid else 0
        hh = (hue + pull * x * .028 * shift) % 1
        v = val * (1 + .52 * contrast * x) if x < 0 else val + (1 - val) * .62 * contrast * x
        s = sat * (1 - .16 * x) if x < 0 else sat * (1 - .42 * contrast * x)
        out.append(tuple(round(255 * c) for c in colorsys.hsv_to_rgb(hh, min(1, max(0, s)), min(1, max(0, v)))) + (255,))
    return out


def mix(a, b, x):
    """Blend two RGBA colours."""
    return tuple(round(p + (q - p) * x) for p, q in zip(a, b))


# ================================================================ paint: paint(face, p, u, v, w, h) -> rgba
def across(f, p):
    """Horizontal model coordinate along a side face."""
    return p[2] if f in ("east", "west") else p[0]


def _face(f):
    """Quiet light: tops lighter, undersides darker. The game adds its own shading."""
    return {"up": .6, "down": -1.1}.get(f, 0)


def flat(r, i=2):
    return lambda f, p, u, v, w, hh: pick(r, i + _face(f))


def soft(r, i=2, seed=0):
    """Smooth material (skin, dough, snow): lighter top edge, darker bottom edge, one or two patches."""
    def paint(f, p, u, v, w, hh):
        x = i + _face(f) + (.8 if v == 0 and f in VERT else -.9 if v == hh - 1 and hh > 3 and f in VERT else 0)
        if hh > 5 and h(seed, f, u // 3, v // 3) > .9: x -= .5
        return pick(r, x)
    return paint


def cloth(r, seed=0, i=2, folds=1.2, hem=None, hem_rows=2, top=None):
    """Vertical folds that widen downwards. `hem` and `top` are ramps for a border."""
    def paint(f, p, u, v, w, hh):
        if f in ("up", "down"): return pick(r, i + _face(f))
        if hem and hh - 1 - v < hem_rows: return pick(hem, 3 if hh - 1 - v == hem_rows - 1 else 2)
        if top and v < 2: return pick(top, 3 if v == 0 else 2)
        y = v / hh
        n = math.sin(across(f, p) * folds + h(seed) * 6 + .4 * math.sin(p[1] * .45 + h(seed, 1) * 6))
        x = i + (.85 if n > .66 else -.95 if n < -.5 - .3 * (1 - y) else 0) + .4 - .8 * y
        return pick(r, x)
    return paint


def wood(r, seed=0, axis=0, plank=4.0, i=2):
    """Planks along `axis` (0 x, 1 y, 2 z) with grain, seams and a rare knot."""
    def paint(f, p, u, v, w, hh):
        a, b = [n for n in (0, 1, 2) if n != axis]
        normal = {"up": 1, "down": 1, "north": 2, "south": 2, "east": 0, "west": 0}[f]
        c = p[b] if normal == a else p[a]
        k = math.floor(c / plank + h(seed) * 3)
        frac = c / plank + h(seed) * 3 - k
        if normal != axis and frac * plank < .5: return pick(r, i - 1.7)
        if normal == axis:  # end grain
            return pick(r, i + (.6 if (u // 2 + v // 2) % 2 else -.2))
        run = math.floor(p[axis] / 3.5 + h(seed, k) * 5)
        g = h(seed, k, math.floor(c * 2), run)
        x = i + (h(seed, k, 9) - .5) * .8 + (.8 if g > .8 else -.8 if g < .2 else 0) + (_face(f) if f == "down" else 0)
        if v == 0 and axis != 1 and f in VERT: x += .8
        return pick(r, x)
    return paint


def metal(r, i=2, shine=True):
    """Lit upper left edge, dark lower right edge, one diagonal glint."""
    def paint(f, p, u, v, w, hh):
        x = i + (1.4 if v == 0 or u == 0 else -1 if v == hh - 1 or u == w - 1 else 0)
        if shine and w > 3 and (u + v) % 11 in (4, 5): x += .9
        return pick(r, x + (-.6 if f == "down" else 0))
    return paint


def rock(r, seed=0, i=2, size=(4, 3)):
    """Chipped stone: patches with a lit upper edge."""
    def paint(f, p, u, v, w, hh):
        a, b = u // size[0], v // size[1]
        n = h(seed, f, a, b)
        x = i + (n - .5) * 1.5 + (.5 if v % size[1] == 0 and n > .5 else 0) + _face(f) * .6
        return pick(r, x)
    return paint


def bricks(r, seed=0, i=2, size=(8, 4), joint=0):
    """Running bond. `joint` is the ramp step of the mortar. Sizes in texels."""
    def paint(f, p, u, v, w, hh):
        row = v // size[1]
        uu = u + (size[0] // 2 if row % 2 else 0)
        x, y = uu % size[0], v % size[1]
        if x == size[0] - 1 or y == size[1] - 1: return pick(r, joint)
        n = h(seed, f, row, uu // size[0])
        return pick(r, i + (n - .5) * 1.7 + (.8 if y == 0 else 0) - (.5 if x == size[0] - 2 else 0) + _face(f) * .4)
    return paint


def fur(r, seed=0, i=2, step=3):
    """Short overlapping tufts, each with a dark root and a light tip."""
    def paint(f, p, u, v, w, hh):
        col = u // step
        y = (v + math.floor(h(seed, f, col) * 5)) % 5
        x = i + (1 if y == 3 and u % step == step // 2 else -.8 if y == 4 and u % step != step // 2 else 0)
        return pick(r, x + _face(f) + .3 - .6 * v / hh)
    return paint


def fringe(r, seed=0, i=3, depth=.55, step=3, up=False):
    """Cutout strands with uneven ends (hair, cloth edge, grass with up=True). For planes and shells."""
    def paint(f, p, u, v, w, hh):
        vv = hh - 1 - v if up else v
        k, x = u // step, u % step
        end = hh * (1 - depth * h(seed, k)) - abs(x - (step - 1) / 2) * 1.3
        if vv > end: return CLEAR
        n = h(seed, k, 1)
        return pick(r, i + (.8 if n > .62 else -.7 if n < .3 else 0) + (.5 if x == 0 else 0) - 1.5 * vv / hh)
    return paint


def flame(r, lean=0.0, seed=0):
    """Teardrop with a ragged edge, hot at the base. For crossed planes with glow=True."""
    def paint(f, p, u, v, w, hh):
        y = 1 - (v + .5) / hh
        x = abs((u + .5) / w - .5 - lean * y * y) * 2
        edge = min(1, y * 5 + .45) * (1 - y ** 1.5) * (.86 + .28 * h(seed, v // 2, u > w / 2))
        return CLEAR if x > edge + .06 else pick(r, 4.2 - 2.4 * x - 2.0 * y)
    return paint


def art(rows, key, base=None, faces=("north",), at=(0, 0), center=False):
    """Hand-drawn pixels. `rows` are strings, `key` maps a letter to a colour; '.' shows `base`.
    `at` is the offset from the top left corner in texels; center=True centres the drawing."""
    def paint(f, p, u, v, w, hh):
        if f in faces:
            ox, oy = at
            if center: ox, oy = ox + (w - len(rows[0])) // 2, oy + (hh - len(rows)) // 2
            x, y = u - ox, v - oy
            if 0 <= y < len(rows) and 0 <= x < len(rows[y]):
                c = rows[y][x]
                if c in key: return key[c]
        return base(f, p, u, v, w, hh) if base else CLEAR
    return paint


def by_face(default, **faces):
    """Another paint for some faces: by_face(cloth(R), up=flat(R, 4))."""
    return lambda f, p, u, v, w, hh: faces.get(f, default)(f, p, u, v, w, hh)


def edged(paint, r, i=3, rows=1, sides=("top", "bottom", "left", "right")):
    """Border around every face."""
    def out(f, p, u, v, w, hh):
        if ("top" in sides and v < rows or "bottom" in sides and v >= hh - rows or
                "left" in sides and u < rows or "right" in sides and u >= w - rows):
            return pick(r, i - (1 if v >= hh - rows or u >= w - rows else 0))
        return paint(f, p, u, v, w, hh)
    return out


def stripes(a, b, width=2, slant=1):
    """Diagonal bands of two paints, for candy canes and awnings. slant=0 gives vertical bands."""
    return lambda f, p, u, v, w, hh: (a if ((u + slant * v) // width) % 2 else b)(f, p, u, v, w, hh)


def disc(paint, c, r, axis=1, inner=0.0):
    """Cut a face to a circle (or a ring with `inner`) around model point `c`, seen along `axis`."""
    ax = [n for n in (0, 1, 2) if n != axis]
    def out(f, p, u, v, w, hh):
        d = math.hypot(*(p[n] - c[n] for n in ax))
        return paint(f, p, u, v, w, hh) if inner <= d < r else CLEAR
    return out


# ================================================================ shapes
class Kit(Model):
    """Model with shape builders. Every builder takes the bone, a name and a paint."""

    def save(s, path, extra=None, names="auto", named=()):
        """Write the file. names: "auto" writes plain names, but a file from an earlier run that still has the names of the
        script keeps them, because configs may call them; "plain" renames it too; "keep" writes the names of the script.
        named: cubes that keep their name because somebody has to find them."""
        look = {"outliner": s.roots, "elements": s.cubes, "animations": s.anims}
        before = [(b, b["name"], list(b["children"])) for b in s.bones.values()], [(c, c["name"]) for c in s.cubes], [(a, a["name"]) for clip in s.anims for a in clip["animators"].values()]
        renamed = names_kit.plain_model(look, names_kit.pick(names_kit.seed_of(path)), named) if names != "keep" else []
        kept, hints = names == "auto" and names_kit.old_names(path, renamed), names_kit.check_tree(look)
        def back():
            for b, name, children in before[0]: b["name"], b["children"][:] = name, children
            for thing, name in (*before[1], *before[2]): thing["name"] = name
        if kept: back()
        try: super().save(path, extra)
        finally: back()
        if kept: print("  the file was there with the names of the script, so they stay; save(..., names=\"plain\") changes them")
        elif renamed: print("  groups in the file: " + names_kit.some((f"{a} -> {b}" for a, b in renamed), 6))
        for hint in hints: print(f"  tree: {hint.says} {hint.better}")

    # -------------------------------------------------------- the tree
    def hitbox(s, width, height, eyes=None, name="hitbox", parent=None, at=(0, 0, 0)):
        """The box a server hits and bumps into, in units, around `at` (middle of its underside). ModelEngine needs one called
        `hitbox`; the height of its pivot is the eye height, by default 85 % of the box. Its cube has no picture, so nobody sees it.
        A large creature may have more: m.hitbox(14, 12, name="b_head", parent="head", at=(0, 40, -20))."""
        assert width > 0 and height > 0 and (eyes is None or 0 < eyes <= height), "the eyes lie inside the box, above its underside"
        s.bone(name, (at[0], at[1] + (height * .85 if eyes is None else eyes), at[2]), parent)
        s.cube(name, name, (at[0] - width / 2, at[1], at[2] - width / 2), (at[0] + width / 2, at[1] + height, at[2] + width / 2), None, skip=tuple(FACES))
        return name

    def point(s, name, at, parent=None, rot=(0, 0, 0)):
        """A bone without cubes that a skill or a plugin looks up: fire_point, tag_name, p_seat. It moves with its parent."""
        return s.bone(name, at, parent, rot)

    def folder(s, name="vfx", parent=None):
        """A bone that only keeps pieces together, such as the effects. No clip moves it."""
        return s.bone(name, (0, 0, 0), parent)

    def moved(s):
        """Names of the bones that a finished clip moves, turns or scales."""
        names = {b["uuid"]: n for n, b in s.bones.items()}
        return {names[u] for clip in s.anims for u in clip["animators"]}

    def regroup(s, under):
        """Hang finished bones somewhere else: {"ring": "vfx", "jaw": "head", "victim": None}. Call it after the last clip. The picture
        and the motion stay as they are, so every bone between the old and the new place must stand still and straight."""
        for bone, new in under.items():
            up, moved, line = s.parents(), s.moved(), lambda b: [b, *line(up[b])] if b else []
            old, goal = line(up[bone]), line(new)
            if bone in goal: raise ValueError(f"{bone} cannot hang on {new}, which hangs on it")
            loose = [b for b in {*old} ^ {*goal} if b in moved or any(s.bones[b]["rotation"])]
            if loose: raise ValueError(f"{bone} cannot hang on {new or 'the top'}: {', '.join(sorted(loose))} moves or is turned, so {bone} would move with it, or no longer")
            (s.bones[up[bone]]["children"] if up[bone] else s.roots).remove(s.bones[bone])
            (s.bones[new]["children"] if new else s.roots).append(s.bones[bone])

    def unwrap(s, *bones):
        """Take away bones that only hold others and never move: their children go one step up, to the same place in the row."""
        for name in bones:
            b, home = s.bones[name], s.parents()[name]
            if name in s.moved() or any(b["rotation"]) or any(isinstance(c, str) for c in b["children"]): raise ValueError(f"{name} moves, is turned or holds cubes, so it has a job")
            row = s.bones[home]["children"] if home else s.roots
            at = row.index(b)
            row[at:at + 1] = b["children"]
            del s.bones[name]

    def rename(s, names):
        """Other names for finished bones, in the tree and in every clip: {"victim_head": "head"}."""
        if clash := (set(names.values()) & (set(s.bones) - set(names))) or len(set(names.values())) < len(names): raise ValueError(f"two bones would have the same name: {clash}")
        for name in names: s.bones[name]["name"] = names[name]
        s.bones = {names.get(n, n): b for n, b in s.bones.items()}
        for clip in s.anims:
            for a in clip["animators"].values(): a["name"] = names.get(a["name"], a["name"])

    def join_still(s, under=None, keep=()):
        """Bones that no clip moves become cubes of the bone that carries them; a turned bone hands its turn on to its cubes. Call it
        after the last clip. under: only below this bone. keep: names that a plugin looks up. Points stay, and turned bones that
        carry other bones."""
        up, moved, done = s.parents(), s.moved(), []
        full = lambda b: any(isinstance(c, str) or full(c) for c in b["children"])
        inside = lambda b: under is None or up[b] is not None and (up[b] == under or inside(up[b]))
        for name in reversed(list(up)):
            b, home = s.bones[name], up[name]
            if home is None or not inside(name) or name in moved or name in keep or not full(b) or any(b["rotation"]) and any(isinstance(c, dict) for c in b["children"]) or re.match("hitbox|(h|hi|b|ob|p|tag|seat|mount)_", name): continue
            if any(b["rotation"]):
                turn, o = matrix(b["rotation"]), np.array(b["origin"], float)
                for c in s.cubes:
                    if c["uuid"] not in b["children"]: continue
                    now = np.array(c["origin"], float)
                    move = o + turn @ (now - o) - now
                    c["rotation"] = [round(float(a), 4) for a in euler(turn @ matrix(c["rotation"]), c["rotation"])]
                    for k in ("from", "to", "origin"): c[k] = [round(float(a + d), 4) for a, d in zip(c[k], move)]
            row = s.bones[home]["children"]
            at = row.index(b)
            row[at:at + 1] = b["children"]
            for c in b["children"]:
                if isinstance(c, dict): up[c["name"]] = home
            del s.bones[name], up[name]
            done.append(name)
        return done[::-1]

    def plane(s, bone, name, lo, hi, paint, rot=None, origin=None, glow=False):
        """Cutout plane: one axis of lo and hi must be equal."""
        assert any(abs(a - b) < 1e-6 for a, b in zip(lo, hi)), f"{name}: a plane needs one flat axis"
        s.cube(bone, name, lo, hi, paint, rot=rot, origin=origin, glow=glow)

    def bevel(s, bone, name, lo, hi, b, paint, axis=1, glow=False, skip=()):
        """Box whose four long edges along `axis` are cut at 45 degrees: heads, bellies, posts."""
        i, j = [n for n in (0, 1, 2) if n != axis]
        for k, (n, o) in enumerate(((i, j), (j, i))):
            a, c = list(lo), list(hi)
            a[n] += b; c[n] -= b
            a[axis] += .012 * k; c[axis] -= .012 * k     # crossed caps must not share a depth
            s.cube(bone, f"{name}_{k}", a, c, paint, glow=glow, skip=skip)
        side = b * math.sqrt(2)                          # cut edge, a square post turned by 45 degrees
        for k, (x, y) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            cx = (hi[i] - b if x else lo[i] + b); cy = (hi[j] - b if y else lo[j] + b)
            a, c = list(lo), list(hi)
            a[i], c[i], a[j], c[j] = cx - side / 2, cx + side / 2, cy - side / 2, cy + side / 2
            a[axis] += .024; c[axis] -= .024
            s.cube(bone, f"{name}_edge{k}", a, c, paint, rot=("xyz"[axis], 45), glow=glow, skip=skip)

    def drum(s, bone, name, c, r, lo, hi, paint, axis=1, caps=True, glow=False):
        """Eight-sided cylinder from `lo` to `hi` along `axis`; `c` holds the two other coordinates in x, y, z order."""
        i, j = [n for n in (0, 1, 2) if n != axis]
        e = r * math.tan(math.pi / 8)
        names = {0: ("west", "east"), 1: ("down", "up"), 2: ("north", "south")}
        for k, (hi_, hj, turn) in enumerate(((e, r, 0), (r, e, 0), (e, r, 45), (r, e, 45))):
            a, b = [0, 0, 0], [0, 0, 0]
            a[i], b[i], a[j], b[j] = c[0] - hi_, c[0] + hi_, c[1] - hj, c[1] + hj
            a[axis], b[axis] = lo + .012 * k, hi - .012 * k
            skip = names[i] if hi_ == e else names[j]    # faces buried in the crossing slab
            s.cube(bone, f"{name}_{k}", a, b, paint, rot=("xyz"[axis], turn) if turn else None, glow=glow,
                   skip=skip + (() if caps else names[axis]))

    def ring(s, bone, name, c, r, thick, lo, hi, paint, axis=1, glow=False, sides=8):
        """Hollow ring of 8 or 16 blocks: wheels, wreaths, rims, rails. `c` as in drum."""
        i, j = [n for n in (0, 1, 2) if n != axis]
        half = (r + thick / 2) * math.tan(math.pi / sides)
        steps = [(0, 1), (1, 0), (0, -1), (-1, 0)] if axis == 1 else [(0, 1), (-1, 0), (0, -1), (1, 0)]
        for k in range(sides):
            # quarter turns move the block, the rest (at most 45 degrees) turns it around the ring's centre
            a, b, o = [0, 0, 0], [0, 0, 0], [0, 0, 0]
            angle = k * 360 / sides
            q = math.floor(angle / 90 + .5)
            rest = angle - 90 * q
            x, y = steps[q % 4]
            hw = (half, thick / 2) if x == 0 else (thick / 2, half)
            a[i], b[i] = c[0] + x * r - hw[0], c[0] + x * r + hw[0]
            a[j], b[j] = c[1] + y * r - hw[1], c[1] + y * r + hw[1]
            a[axis], b[axis] = lo + .01 * (k % 2), hi - .01 * (k % 2)
            o[i], o[j], o[axis] = c[0], c[1], (lo + hi) / 2
            s.cube(bone, f"{name}_{k}", a, b, paint, rot=("xyz"[axis], rest) if rest else None, origin=o, glow=glow)

    def skirt(s, bone, name, c, top, bottom, half, paint, angle=22.5, sides=VERT, inner=None):
        """Real taper: four leaning planes cut to trapezoids that meet at the corners. top > bottom flares
        downwards (gown, bell, hat); top < bottom opens upwards (basket, funnel). `half` = (x, z) half size
        at `top`. Paint the inside with `inner`."""
        tall, grow = abs(top - bottom), math.tan(math.radians(angle))
        sign, slope = (-1 if top > bottom else 1), tall / math.cos(math.radians(angle))
        for f in sides:
            ax, d = (2, -1) if f == "north" else (2, 1) if f == "south" else (0, 1) if f == "east" else (0, -1)
            wa = 0 if ax == 2 else 2
            hw, hd = half[0 if wa == 0 else 1], half[0 if ax == 0 else 1]
            full = hw + grow * tall
            a, b = [0, 0, 0], [0, 0, 0]
            a[wa], b[wa] = c[0 if wa == 0 else 1] - full, c[0 if wa == 0 else 1] + full
            a[ax] = b[ax] = c[0 if ax == 0 else 1] + d * hd
            a[1], b[1] = (top - slope, top) if sign < 0 else (top, top + slope)
            mid = c[0 if wa == 0 else 1]
            def cut(ff, p, u, v, w, hh, f=f, mid=mid, hw=hw, wa=wa):
                away = abs(p[1] - top) / slope * tall
                if abs(p[wa] - mid) > hw + grow * away + .2: return CLEAR
                return (paint if ff == f or not inner else inner)(ff, p, u, v, w, hh)
            o = [0, 0, 0]; o[wa], o[ax], o[1] = mid, a[ax], top
            turn = angle * d * (1 if ax == 0 else -1) * (-sign)
            s.cube(bone, f"{name}_{f}", a, b, cut, rot=("z" if ax == 0 else "x", turn), origin=o)

    def cone(s, bone, name, c, top, bottom, r, paint, angle=45, inner=None):
        """Eight-sided taper from eight leaning cutout planes: domes, bells, round roofs. `r` = radius at `top`;
        top > bottom widens downwards. Adds the helper bone <bone>_45 for the diagonal faces."""
        side = f"{bone}_45"
        if side not in s.bones: s.bone(side, (c[0], 0, c[1]), bone, rot=(0, 45, 0))
        tall, t8 = abs(top - bottom), math.tan(math.pi / 8)
        grow, slope, sign = math.tan(math.radians(angle)), tall / math.cos(math.radians(angle)), -1 if top > bottom else 1
        wide = (r + grow * tall) * t8
        for b in (bone, side):
            for f in VERT:
                ax, d = (2, -1) if f == "north" else (2, 1) if f == "south" else (0, 1) if f == "east" else (0, -1)
                wa = 2 - ax
                lo, hi, o = [0, 0, 0], [0, 0, 0], [0, top, 0]
                lo[wa], hi[wa], o[wa] = c[wa // 2] - wide, c[wa // 2] + wide, c[wa // 2]
                lo[ax] = hi[ax] = o[ax] = c[ax // 2] + d * r
                lo[1], hi[1] = (top - slope, top) if sign < 0 else (top, top + slope)
                def cut(ff, p, u, v, w, hh, f=f, wa=wa):
                    if abs(p[wa] - c[wa // 2]) > (r + grow * abs(p[1] - top) / slope * tall) * t8 + .2: return CLEAR
                    return (paint if ff == f or not inner else inner)(ff, p, u, v, w, hh)
                s.cube(b, f"{name}_{f}", lo, hi, cut, rot=("z" if ax == 0 else "x", angle * d * (1 if ax == 0 else -1) * -sign), origin=o)

    def cross(s, bone, name, c, half, y0, y1, paint, glow=False, turn=45):
        """Two crossed planes: flames, grass, sprigs."""
        x, z = c
        for k, a in enumerate((turn, turn - 90)):
            s.cube(bone, f"{name}_{k}", (x - half, y0, z), (x + half, y1, z), paint, rot=("y", a), glow=glow)

    def parents(s):
        """{bone: parent or None}"""
        out = {}
        def walk(nodes, up):
            for n in nodes:
                if isinstance(n, dict): out[n["name"]] = up; walk(n["children"], n["name"])
        walk(s.roots, None)
        return out

    def shift(s, bone, d):
        """Move a finished bone with everything on it."""
        b, cubes = s.bones[bone], {c["uuid"]: c for c in s.cubes}
        b["origin"] = [a + e for a, e in zip(b["origin"], d)]
        for n in b["children"]:
            if isinstance(n, dict): s.shift(n["name"], d); continue
            for k in ("from", "to", "origin"): cubes[n][k] = [a + e for a, e in zip(cubes[n][k], d)]


# ================================================================ rotation maths (Blockbench order: Z * Y * X)
def matrix(deg):
    x, y, z = (math.radians(a) for a in deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array([[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
                     [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx], [-sy, cy * sx, cy * cx]])


def euler(r, near=(0, 0, 0)):
    """Matrix to degrees, choosing the solution closest to `near`."""
    y = math.asin(max(-1, min(1, -r[2, 0])))
    a = np.degrees([math.atan2(r[2, 1], r[2, 2]), y, math.atan2(r[1, 0], r[0, 0])])
    options = [a, np.array([a[0] + 180, 180 - a[1], a[2] + 180])]
    options = [o - 360 * np.round((o - near) / 360) for o in options]
    return min(options, key=lambda o: np.abs(o - near).sum())


def unit(v):
    v = np.array(v, float)
    return v / (np.linalg.norm(v) or 1)


def between(a, b):
    """Smallest rotation that turns direction a into direction b."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -.9999: return -np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def hand(up, fingers):
    """Rotation of a hand whose rest pose hangs down: `fingers` = where the fingers point,
    `up` = where the thumb side points (a stick in the fist runs along it)."""
    z = -unit(up)
    f = np.array(fingers, float)
    y = -unit(f - (f @ z) * z)
    return np.column_stack([np.cross(y, z), y, z])


# ================================================================ motion
EASE = {
    "linear": lambda x: x,
    "in": lambda x: x ** 3,                                          # gathers speed: a drop, a strike
    "out": lambda x: 1 - (1 - x) ** 3,                               # arrives softly: after a strike
    "inout": lambda x: 3 * x * x - 2 * x ** 3,
    "back": lambda x: 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2,   # shoots past, returns
    "elastic": lambda x: 1 if x >= 1 else 1 - math.cos(x * 4.5 * math.pi) * (1 - x) ** 2.2,
    "bounce": lambda x: 1 - abs(math.cos(x * 2.5 * math.pi)) * (1 - x) ** 1.4,
    "hold": lambda x: 0 if x < 1 else 1,
}


def curve(keys, length=None, loop=False):
    """Function of time through keys (t, value[, ease]). The ease tells how the key is REACHED.
    Without an ease the path is a smooth curve that never overshoots, so holds stay still."""
    keys = [(k[0], np.array(k[1] if isinstance(k[1], (tuple, list, np.ndarray)) else (k[1],) * 3, float), k[2] if len(k) > 2 else None)
            for k in sorted(keys, key=lambda k: k[0])]
    if loop and length:
        if keys[0][0] > 1e-6: keys.insert(0, (0.0, keys[0][1], None))
        if keys[-1][0] < length - 1e-6: keys.append((length, keys[0][1], None))
    T = [k[0] for k in keys]
    V = [k[1] for k in keys]
    n = len(keys)
    slope = [(V[i + 1] - V[i]) / max(1e-9, T[i + 1] - T[i]) for i in range(n - 1)]
    tangent = []
    for i in range(n):
        if i in (0, n - 1):
            if not (loop and n > 2): tangent.append(np.zeros(3)); continue
            a, b = slope[-1], slope[0]
        else: a, b = slope[i - 1], slope[i]
        with np.errstate(divide="ignore", invalid="ignore"):         # harmonic mean, zero at turning points
            tangent.append(np.where(a * b > 0, 2 * a * b / (a + b), 0))
    def value(t):
        if n == 1 or t <= T[0]: return V[0]
        if t >= T[-1]: return V[-1]
        i = next(k for k in range(1, n) if T[k] > t) - 1
        d = T[i + 1] - T[i]
        x = (t - T[i]) / d
        if keys[i + 1][2]: return V[i] + (V[i + 1] - V[i]) * EASE[keys[i + 1][2]](x)
        a, b = 2 * x ** 3 - 3 * x * x + 1, x ** 3 - 2 * x * x + x
        return a * V[i] + b * d * tangent[i] + (1 - a) * V[i + 1] + (x ** 3 - x * x) * d * tangent[i + 1]
    return value


def thin(points, tol):
    """Drop samples that a straight line already hits within `tol` (Ramer-Douglas-Peucker over time)."""
    keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    T, V = np.array([p[0] for p in points]), np.array([p[1] for p in points])
    while stack:
        a, b = stack.pop()
        if b - a < 2: continue
        x = ((T[a + 1:b] - T[a]) / (T[b] - T[a]))[:, None]
        err = np.abs(V[a] + (V[b] - V[a]) * x - V[a + 1:b]).max(axis=1)
        k = int(err.argmax())
        if err[k] > tol:
            keep.add(a + 1 + k); stack += [(a, a + 1 + k), (a + 1 + k, b)]
    out = sorted(keep)
    if len(out) == 2 and np.abs(V[out[0]] - V[out[1]]).max() <= 1e-9: out = out[:1]
    return [(float(T[i]), tuple(float(x) for x in V[i])) for i in out]


class Limb:
    """Two-part limb for `Clip.reach`: bones of upper part, lower part and end (hand or foot).
    The limb must hang straight down in the rest pose. `grip` is the point that touches the target,
    in rest coordinates; `pole` is the direction in which elbow or knee points."""
    def __init__(s, upper, lower, end, grip, pole):
        s.bones, s.grip, s.pole = (upper, lower, end), np.array(grip, float), np.array(pole, float)


class Clip:
    """One animation. All rotations are degrees added to the rest pose, positions are offsets in units."""

    def __init__(s, model, name, length, loop=False):
        assert abs(length * RATE - round(length * RATE)) < 1e-6, "clip length must be a multiple of 0.05 s, one tick; give more than enough and let done(trim=True) find the end"
        s.m, s.name, s.length, s.loop = model, name, length, loop
        s.n = round(length * RATE)
        s.times = [i / RATE for i in range(s.n + 1)]
        s.ch = {}               # (bone, channel) -> array of samples
        s.up = model.parents()
        s.cache, s.short = {}, {}

    # -------------------------------------------------------- setting motion
    def _grid(s, f):
        return np.array([f(t) for t in s.times], float)

    def put(s, bone, channel, data):
        """Layer samples on a channel: rotation and position add, scale multiplies."""
        assert bone in s.m.bones, f"no bone {bone}"
        k = (bone, channel)
        if k not in s.ch: s.ch[k] = data.copy()
        elif channel == "scale": s.ch[k] = s.ch[k] * data
        else: s.ch[k] = s.ch[k] + data
        s.cache.clear()

    def _keys(s, bone, channel, keys):
        for b in ([bone] if isinstance(bone, str) else bone):
            s.put(b, channel, s._grid(curve(keys, s.length, s.loop)))
        return s

    def rot(s, bone, *keys): return s._keys(bone, "rotation", keys)
    def pos(s, bone, *keys): return s._keys(bone, "position", keys)
    def scale(s, bone, *keys): return s._keys(bone, "scale", keys)

    def sway(s, bone, rot=None, pos=None, cycles=1, phase=0.0):
        """Sine layer. `phase` 0..1 delays it, so parts do not move together."""
        for channel, amp in (("rotation", rot), ("position", pos)):
            if amp: s.put(bone, channel, s._grid(lambda t: np.array(amp) * math.sin(2 * math.pi * (cycles * t / s.length - phase))))
        return s

    def spin(s, bone, turns, axis=1):
        """Constant rotation; whole turns close a loop."""
        s.put(bone, "rotation", s._grid(lambda t: [360 * turns * t / s.length if n == axis else 0 for n in range(3)]))
        return s

    def hide(s, *bones):
        for b in bones: s.put(b, "scale", np.zeros((s.n + 1, 3)))
        return s

    def show(s, bone, *spans, fade=.1):
        """Visible only inside the spans (t0, t1); grows and shrinks over `fade` seconds."""
        def f(t):
            return [max([min(1, (t - a) / fade + (a <= 0), (b - t) / fade + (b >= s.length)) for a, b in spans if a <= t <= b] or [0])] * 3
        s.put(bone, "scale", s._grid(f))
        return s

    def blink(s, lids, *times, shut=.1):
        """Eyelids are flat plates in front of the eyes, scaled to 0 height while open. `lids` pivots sit on
        the upper edge. Each time closes for `shut` seconds."""
        def f(t):
            y = max([1 - max(0, abs(t - a) - shut / 2) / .05 for a in times] or [0])
            return [1, max(.001, min(1, y)), 1] if y > 0 else [0, 0, 0]
        for b in ([lids] if isinstance(lids, str) else lids): s.put(b, "scale", s._grid(f))
        return s

    # -------------------------------------------------------- reading motion
    def world(s, bone, i):
        """(matrix with scale, pure rotation, pivot) of a bone at sample i."""
        if bone is None: return np.eye(3), np.eye(3), np.zeros(3)
        k = (bone, i)
        if k in s.cache: return s.cache[k]
        par = s.up[bone]
        M, R, P = s.world(par, i)
        b = s.m.bones[bone]
        o = np.array(b["origin"], float)
        last = np.array(s.m.bones[par]["origin"], float) if par else np.zeros(3)
        get = lambda c, d: s.ch[(bone, c)][i] if (bone, c) in s.ch else np.full(3, d)
        turn = matrix(np.array(b["rotation"], float) + get("rotation", 0.0))
        out = (M @ turn @ np.diag(get("scale", 1.0)), R @ turn, P + M @ (o - last + get("position", 0.0)))
        s.cache[k] = out
        return out

    def point(s, bone, p, t):
        """World position of the rest point `p` on a bone at time t."""
        M, _, P = s.world(bone, min(s.n, round(t * RATE)))
        return P + M @ (np.array(p, float) - np.array(s.m.bones[bone]["origin"], float))

    # -------------------------------------------------------- hands, feet, props
    def reach(s, limb, *keys, target=None):
        """Bake a limb by two-bone IK. keys = (t, point, up, fingers[, ease]) in world space, see `hand`.
        For a foot give up=None: it keeps its rest rotation. Or pass target(t) -> (point, matrix).
        A target may also be a callable point: (t, lambda t: ..., up, fingers)."""
        upper, lower, end = limb.bones
        O = [np.array(s.m.bones[b]["origin"], float) for b in limb.bones]
        la, lb = np.linalg.norm(O[1] - O[0]), np.linalg.norm(O[2] - O[1])
        drop = limb.grip - O[2]
        if target is None:
            fix = lambda p, t: tuple(p(t)) if callable(p) else p
            P = curve([(k[0], fix(k[1], k[0]), *k[4:5]) for k in keys], s.length, s.loop)
            if keys[0][2] is not None:
                U = curve([(k[0], k[2], *k[4:5]) for k in keys], s.length, s.loop)
                F = curve([(k[0], k[3], *k[4:5]) for k in keys], s.length, s.loop)
                target = lambda t: (P(t), hand(U(t), F(t)))
            else: target = lambda t: (P(t), np.eye(3))
        out, near, hinge, worst = {b: [] for b in limb.bones}, [np.zeros(3)] * 3, None, (0, 0)
        rest = [np.array(s.m.bones[b]["rotation"], float) for b in limb.bones]
        par = s.up[upper]
        for i, t in enumerate(s.times):
            M, Rp, Pp = s.world(par, i)
            last = np.array(s.m.bones[par]["origin"], float) if par else np.zeros(3)
            S = Pp + M @ (O[0] - last + (s.ch[(upper, "position")][i] if (upper, "position") in s.ch else 0))
            g, Rh = target(t)
            W = np.array(g, float) - Rh @ drop
            d = np.linalg.norm(W - S)
            worst = max(worst, (d - la - lb, t))
            d = max(abs(la - lb) + .05, min(d, la + lb - .02))
            ax = unit(W - S)
            side = limb.pole - (limb.pole @ ax) * ax
            side = unit(side)
            c = (d * d + la * la - lb * lb) / (2 * d)
            E = S + ax * c + side * math.sqrt(max(0, la * la - c * c))
            W = S + ax * d
            yu, yf = -unit(E - S), -unit(W - E)
            x = unit(np.cross(side, ax))
            if hinge is None: hinge = 1 if x[0] >= 0 else -1          # keep one bending direction
            x = x * hinge
            Ru, Rf = np.column_stack([x, yu, np.cross(x, yu)]), np.column_stack([x, yf, np.cross(x, yf)])
            for k, (b, R) in enumerate(zip(limb.bones, (Rp.T @ Ru, Ru.T @ Rf, Rf.T @ Rh))):
                near[k] = euler(R, near[k])
                out[b].append(near[k] - rest[k])
        if worst[0] > .15:
            s.short[end] = round(float(worst[0]), 2)
            print(f"  {s.name}: {end} is {worst[0]:.2f} units short of its target at {worst[1]:.2f} s")
        for b in limb.bones:
            s.ch.pop((b, "rotation"), None)
            s.put(b, "rotation", np.array(out[b]))
        return s

    def grip(s, limb, t):
        """(point, rotation) of the hand at time t."""
        return s.point(limb.bones[2], limb.grip, t), s.world(limb.bones[2], min(s.n, round(t * RATE)))[1]

    def place(s, bone, where):
        """Bake a prop on a top-level bone. where(t) -> (world point of the pivot, rotation matrix or degrees)."""
        still = lambda b: b is None or not any(s.m.bones[b]["rotation"]) and not any(k[0] == b for k in s.ch) and still(s.up[b])
        assert still(s.up[bone]), f"{bone} must stand at the top or in a folder that never moves, to be placed in world space"
        o, rest = np.array(s.m.bones[bone]["origin"], float), np.array(s.m.bones[bone]["rotation"], float)
        pos, rot, near = [], [], rest
        for t in s.times:
            p, R = where(t)
            pos.append(np.array(p, float) - o)
            near = euler(np.array(R, float), near) if np.ndim(R) == 2 else np.array(R, float) + rest
            rot.append(near - rest)
        s.put(bone, "position", np.array(pos)); s.put(bone, "rotation", np.array(rot))
        return s

    def carry(s, bone, limb, *spans):
        """Prop on a top-level bone that rests at its place and follows the hand during (t0, t1) spans.
        It is taken where the hand is at t0 and put down as the hand leaves it at t1."""
        o = np.array(s.m.bones[bone]["origin"], float)
        rest = matrix(s.m.bones[bone]["rotation"])
        state = {}
        def where(t):
            P, R = o, rest
            for a, b in spans:
                if t < a - 1e-6: break
                if (a,) not in state:
                    g, Rh = s.grip(limb, a)
                    state[(a,)] = (Rh.T @ (P - g), Rh.T @ R)
                dp, dr = state[(a,)]
                g, Rh = s.grip(limb, min(t, b))
                P, R = g + Rh @ dp, Rh @ dr
            return P, R
        return s.place(bone, where)

    def dangle(s, bone, tip, stiff=60.0, damp=7.0, gravity=0.0, limit=50.0, gain=1.0):
        """Overlap: the bone behaves like a soft rod from its pivot to the rest point `tip` and lags behind
        whatever its parent does. stiff 25 = limp cloth, 60 = hat tip or hair, 150 = springy feather."""
        o = np.array(s.m.bones[bone]["origin"], float)
        arm = np.array(tip, float) - o
        size = np.linalg.norm(arm)
        base = [s.world(bone, i) for i in range(s.n + 1)]
        O, T = np.array([b[2] for b in base]), np.array([b[2] + b[1] @ arm for b in base])
        x, vel, sub = T[0].copy(), np.zeros(3), 6
        dirs = np.zeros_like(T)
        for lap in range(4 if s.loop else 1):
            for i in range(s.n + 1):
                a = max(0, i - 1)
                for k in range(sub):
                    q = (k + 1) / sub
                    goal, piv = T[a] + (T[i] - T[a]) * q, O[a] + (O[i] - O[a]) * q
                    vel += (stiff * (goal - x) - damp * vel + np.array((0, -gravity, 0))) / (RATE * sub)
                    x = x + vel / (RATE * sub)
                    x = piv + unit(x - piv) * size
                dirs[i] = unit(x - O[i])
        rest, near, out = np.array(s.m.bones[bone]["rotation"], float), None, []
        own = s.ch[(bone, "rotation")] if (bone, "rotation") in s.ch else np.zeros((s.n + 1, 3))
        for i in range(s.n + 1):
            R = base[i][1]
            a, b = unit(R @ arm), dirs[i]
            ang = math.degrees(math.acos(max(-1, min(1, a @ b)))) * gain
            f = min(gain, limit / ang * gain) if ang > limit else gain
            D = between(a, unit(a + (b - a) * f))
            Rp = s.world(s.up[bone], i)[1]
            near = euler(Rp.T @ D @ R, rest + own[i] if near is None else near)
            out.append(near - rest - own[i])
        out = np.array(out)
        if s.loop:                                           # spread the last rounding error over the clip
            out += np.linspace(0, 1, s.n + 1)[:, None] * (out[0] - out[-1])
        s.put(bone, "rotation", out)
        return s

    def ending(s, tol=(.3, .03, .012)):
        """Sample after which nothing moves that can be seen."""
        size = lambda b: (s.ch[b, "scale"].max(axis=1) if (b, "scale") in s.ch else np.ones(s.n + 1)) * (size(s.up[b]) if s.up[b] else 1)
        last = 0
        for (bone, channel), data in s.ch.items():
            off = np.abs(data - data[-1]).max(axis=1) > tol[("rotation", "position", "scale").index(channel)]
            seen = size(bone) > .004
            off &= seen | np.append(seen[1:], False) | np.append(False, seen[:-1])          # what is hidden may still jump
            last = max(last, *(np.flatnonzero(off) + 1), 0)
        return min(s.n, int(last))

    def done(s, tol=(.3, .03, .012), trim=False):
        """Thin the samples and store the clip in the model. tol = degrees, units, scale. trim: a clip that plays once ends
        where its motion ends; s.length is the new length afterwards."""
        end = s.n if s.loop else s.ending()
        if trim and 0 < end < s.n:
            s.n, s.length, s.times = end, round(end / RATE, 2), s.times[:end + 1]
            s.ch = {k: v[:end + 1] for k, v in s.ch.items()}
            s.cache.clear()
        elif 0 < end <= s.n - 5: print(f"  {s.name}: nothing moves after {end / RATE:.2f} s; done(trim=True) ends the clip there")
        tracks, order = {}, {"rotation": 0, "position": 1, "scale": 2}
        for (bone, channel), data in s.ch.items():
            if s.loop:
                gap = np.abs(data[0] - data[-1])
                if channel == "rotation":
                    rest = np.array(s.m.bones[bone]["rotation"], float)
                    # same pose, other angles (x + 180, 180 - y, z + 180): hold the last tick, then write the first key
                    turn = np.abs(matrix(rest + data[0]) - matrix(rest + data[-1])).max() < .01 and gap.max() > .02 and not np.allclose(gap % 360, 0, atol=.02)
                    gap = np.zeros(3) if turn else np.minimum(gap % 360, 360 - gap % 360)
                if gap.max() > .02: print(f"  {s.name}: loop jump of {gap.max():.2f} on {bone} {channel}")
            keys = thin(list(zip(s.times, data)), tol[order[channel]])
            swap = s.loop and channel == "rotation" and turn
            if swap: keys = thin(list(zip(s.times[:-1], data[:-1])), tol[0])
            if len(keys) == 1 and np.allclose(keys[0][1], 1 if channel == "scale" else 0): continue
            track = tracks.setdefault(bone, {})[channel] = [(t, v, "linear") for t, v in keys]
            if swap: track[-1:] = [(*track[-1][:2], "step"), (s.length, tuple(float(x) for x in data[0]), "linear")]
        s.m.clip(s.name, s.length, "loop" if s.loop else "once", tracks)
        return s


def arc(a, b, height, x):
    """Point on a throw from a to b at x = 0..1, `height` units above the straight line."""
    a, b = np.array(a, float), np.array(b, float)
    return a + (b - a) * x + np.array((0, 4 * height * x * (1 - x), 0))


# ================================================================ export to a vanilla item model (1.21.6 or newer)
def item_model(m, bones=None, texture="kit:item/thing", scale=None, center=(0, 0, 0), display=None, skip=(), names="plain"):
    """Static cubes of a finished Kit as Java item model JSON.

    bones: names to export with their children (None = all). center: model point that becomes the middle
    of the model box, so a display entity turns the part around it. A bone name is matched exactly; `skip` leaves bones out. Returns (json dict, factor): the model
    is shrunk to fit the -16..32 box, so scale the item_display by `factor`. Glow cubes get light_emission.
    The cubes carry no names, as in most packs; names="keep" writes the names of the script, to find a part again.
    Bone rest rotations are allowed when bone and cube together turn around one axis; anything else is
    written with the x, y, z form that needs 1.21.11.
    """
    if not hasattr(m, "sheets"): m.sheets = [m.pack(k) for k in range(1 + any(f["texture"] for _, f in m.tiles))]
    cubes = {c["uuid"]: c for c in m.cubes}
    items = []
    def walk(nodes, R, P, last, on):
        for n in nodes:
            if isinstance(n, str):
                if on: items.append((cubes[n], R, P - R @ last))
                continue
            if n["name"] in skip: continue
            o = np.array(n["origin"], float)
            walk(n["children"], R @ matrix(n["rotation"]), P + R @ (o - last), o, on or n["name"] in bones)
    walk(m.roots, np.eye(3), np.zeros(3), np.zeros(3), bones is None)
    if not items: raise ValueError(f"no cubes in {bones}")
    made, center = [], np.array(center, float)
    for c, R, P in items:
        lo, hi = np.array(c["from"], float), np.array(c["to"], float)
        C = matrix(c["rotation"])
        o = np.array(c["origin"], float)
        turn = R @ C
        # keep the size, move the cube's own origin to where the bones put it
        new_o = P + R @ o - center
        made.append((c, lo - o + new_o, hi - o + new_o, new_o, turn))
    reach = max(np.abs(np.array([x for _, a, b, _, _ in made for x in (a, b)])).max(), .01)
    factor = scale or max(1.0, math.ceil(reach / 24 * 1000) / 1000)
    out = []
    for c, lo, hi, o, turn in made:
        e = {**({"name": c["name"]} if names == "keep" else {}), "from": [round(float(v) / factor + 8, 4) for v in np.minimum(lo, hi)],
             "to": [round(float(v) / factor + 8, 4) for v in np.maximum(lo, hi)], "faces": {}}
        ang = euler(turn)
        if np.abs(ang).max() > .01:
            axes = [k for k in range(3) if abs(ang[k]) > .01]
            origin = [round(float(v) / factor + 8, 4) for v in o]
            if len(axes) == 1:
                e["rotation"] = {"origin": origin, "axis": "xyz"[axes[0]], "angle": round(float(ang[axes[0]]), 3)}
            else:
                e["rotation"] = {"origin": origin, **{a: round(float(v), 3) for a, v in zip("xyz", ang)}}
        for f, face in c["faces"].items():
            if face["texture"] is None: continue
            k = face["texture"]
            H, W = m.sheets[k].shape[:2]
            u1, v1, u2, v2 = face["uv"]
            e["faces"][f] = {"uv": [round(x, 4) for x in (u1 * 16 / W, v1 * 16 / H, u2 * 16 / W, v2 * 16 / H)], "texture": f"#{k}"}
            if k: e["light_emission"], e["shade"] = 15, False
        out.append(e)
    used = {f["texture"][1:] for e in out for f in e["faces"].values()}
    tex = {k: texture + ("_e" if k == "1" else "") for k in sorted(used)}
    return {"textures": {**tex, "particle": texture}, "elements": out, **({"display": display} if display else {})}, factor


def flipbook(build, frames, texture, ticks=2, interpolate=False, **kw):
    """Item model whose texture is a film strip: fire, falling snow, blinking lamps. The client plays it, no function
    runs. build(kit, k) adds the same cubes for every frame k and only changes the paint.
    Returns (model json, factor, png bytes, mcmeta dict)."""
    kits = []
    for k in range(frames):
        m = Kit("flip", density=2)
        build(m, k)
        kits.append(m)
    first = kits[0].tiles
    if any([t[0].shape for t in m.tiles] != [t[0].shape for t in first] for m in kits): raise ValueError("frames differ in shape")
    side = 16
    while True:                                            # shelf packing, every tile keeps its own place
        x = y = row = 0
        spots = []
        for img, _ in first:
            hh, w = img.shape[:2]
            if x + w > side: x, y, row = 0, y + row, 0
            spots.append((x, y)); x += w; row = max(row, hh)
        if y + row <= side and max(t[0].shape[1] for t in first) <= side: break
        side *= 2
    strip = np.zeros((side * frames, side, 4), np.uint8)
    for k, m in enumerate(kits):
        for (img, _), (x, y) in zip(m.tiles, spots): strip[k * side + y:k * side + y + img.shape[0], x:x + img.shape[1]] = img
    for (img, face), (x, y) in zip(first, spots): face["uv"] = [x, y, x + img.shape[1], y + img.shape[0]]
    glow = any(f["texture"] for _, f in first)
    kits[0].sheets = [strip[:side], strip[:side]]
    model, factor = item_model(kits[0], texture=texture, **kw)
    if glow: model["textures"] = {k: texture for k in model["textures"]}
    buf = io.BytesIO()
    Image.fromarray(strip).save(buf, "PNG", optimize=True)
    return model, factor, buf.getvalue(), {"animation": {"frametime": ticks, "interpolate": interpolate, "width": side, "height": side}}


def sheet_png(m, layer=0):
    """PNG bytes of one texture layer, for the resource pack."""
    if not hasattr(m, "sheets"): m.sheets = [m.pack(k) for k in range(1 + any(f["texture"] for _, f in m.tiles))]
    buf = io.BytesIO()
    Image.fromarray(m.sheets[layer]).save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ================================================================ looking at the work
def contact_sheet(model, out, clip, frames=9, view="-30:12", size="360x360", fit=None, start=0.0, end=None):
    """Evenly spaced frames of one clip in one JPG under 200 KB (uses model_shots.py)."""
    import subprocess, tempfile
    data = json.loads(Path(model).read_text(encoding="utf-8"))
    length = next(a["length"] for a in data["animations"] if a["name"] == clip)
    end = length if end is None else end
    views = [f"{clip}:{start + (end - start) * i / frames:.2f}:{view}" for i in range(frames)]
    with tempfile.TemporaryDirectory(dir=Path(out).resolve().parent) as tmp:
        png = Path(tmp) / "sheet.png"
        subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("model_shots.py")), str(model), str(png), *views,
                        "--size", size, "--fit", fit or clip], check=True, stdout=subprocess.DEVNULL)
        save_small(Image.open(png).convert("RGB"), out)


def save_small(img, out, limit=195_000):
    """JPG below `limit` bytes: lowers the quality first, then the size."""
    q = 88
    while True:
        img.save(out, quality=q)
        if Path(out).stat().st_size <= limit: return
        if q > 62: q -= 8
        else: img = img.resize((img.width * 9 // 10, img.height * 9 // 10), Image.LANCZOS)


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Contact sheet of one clip")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("model"); p.add_argument("out"); p.add_argument("clip")
    p.add_argument("--frames", type=int, default=9)
    p.add_argument("--view", default="-30:12", help="yaw:pitch[:zoom]")
    p.add_argument("--size", default="360x360")
    p.add_argument("--start", type=float, default=0); p.add_argument("--end", type=float)
    a = ap.parse_args()
    contact_sheet(a.model, a.out, a.clip, a.frames, a.view, a.size, start=a.start, end=a.end)
    print(a.out)


if __name__ == "__main__":
    main()

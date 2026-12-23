#!/usr/bin/env python3
"""Play the clips of .bbmodel files in vanilla Minecraft 1.21.11: writes a resource pack and a data pack, no mod, no plugin.

    clip_pack.py check MODEL.bbmodel [--clips kill]                     what the clip costs and what would look wrong
    clip_pack.py pack OUT MODEL.bbmodel ... [--clips idle,wave] [--namespace clips]
    clip_pack.py kill OUT MODEL.bbmodel ... [--effects effects.json]    kill effects that a killer picks with /trigger

OUT receives NAMESPACE-resourcepack.zip and NAMESPACE-datapack.zip.

How it plays: every bone that moves becomes one item model and one item_display. All displays of one effect ride on one
invisible display, the root, which counts the ticks. A clip is not written tick by tick: for every part the longest straight
stretches are found that stay within `tol` units of the real movement, and only their ends become commands; the client fills
the gap. A part that rests or is hidden costs no command.

`pack` mode: `/execute positioned X Y Z rotated YAW 0 run function NS:play/MODEL/CLIP` plays a clip, looping clips run until
`/function NS:stop` (the nearest) or `NS:stop_all`. MODEL and CLIP are the names in a-z and 0-9; the report prints every id.
A name without such letters becomes "clip", "clip_2"; choose better ones with --clips "走る=run,待機=idle".

Molang in key frames (math.sin(query.anim_time * 90)) is worked out. What cannot be played is named in the report.

`kill` mode: the clip "kill" plays where a player was slain, the bone "victim" is replaced by a mannequin with the skin of the
player who died. Contract for such models and the JSON format: showcase/kill-effects/README.md.

Python: build(films, namespace, kill=False) -> Packs with .resources, .data (path -> content) and .report.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import fnmatch
import io
import json
import math
import operator
import re
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core_shader_kit  # noqa: E402
import mc_versions  # noqa: E402
import names_kit  # noqa: E402
from mckit_project import slug  # noqa: E402
from model_kit import RATE, euler, matrix  # noqa: E402

TOL = .35                       # units (1/16 block) a part may leave its true path between two commands
HIDDEN = .004                   # below this scale a part counts as invisible
SHEAR = 1.0                     # units a corner may be wrong before it is worth a warning; below that nobody sees it
MAX_PARTS = 20
DATE = (2025, 12, 1, 0, 0, 0)
FLIP = np.diag([-1.0, 1.0, -1.0])   # an item display draws its model turned by half a circle
AXES = {"north": (0, 1, 2, -1), "south": (0, 1, 2, 1), "west": (2, 1, 0, -1), "east": (2, 1, 0, 1), "up": (0, 2, 1, 1), "down": (0, 2, 1, -1)}
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west", "up": "down", "down": "up"}


# ================================================================ reading a .bbmodel
def num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


MOLANG = re.compile(r"\s*(\d+\.?\d*(?:e[+-]?\d+)?|\.\d+|[a-z_][a-z0-9_.]*|&&|\|\||[<>=!]=|[-+*/()?:,<>!])")
SIGNS = ({"||": lambda a, b: float(bool(a) or bool(b))}, {"&&": lambda a, b: float(bool(a) and bool(b))}, {"==": operator.eq, "!=": operator.ne},
         {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}, {"+": operator.add, "-": operator.sub}, {"*": operator.mul, "/": lambda a, b: a / b if b else 0.0})
CALLS = {"abs": abs, "sqrt": math.sqrt, "pow": pow, "exp": math.exp, "ln": math.log, "floor": math.floor, "ceil": math.ceil, "round": lambda a: math.floor(a + .5), "trunc": math.trunc,
         "min": min, "max": max, "mod": math.fmod, "clamp": lambda v, a, b: max(a, min(b, v)), "lerp": lambda a, b, x: a + (b - a) * x, "hermite_blend": lambda x: 3 * x * x - 2 * x ** 3,
         "sin": lambda a: math.sin(math.radians(a)), "cos": lambda a: math.cos(math.radians(a)), "asin": lambda a: math.degrees(math.asin(a)), "acos": lambda a: math.degrees(math.acos(a)),
         "atan": lambda a: math.degrees(math.atan(a)), "atan2": lambda a, b: math.degrees(math.atan2(a, b))}


def molang(text):
    """A formula of a key frame as a function of the seconds since the clip began. ValueError for everything that only a running
    game knows (variable.x, query.ground_speed) and for chance, which would differ on every export."""
    text, words, at = text.strip().rstrip(";").lower(), [], 0
    while at < len(text):
        m = MOLANG.match(text, at)
        if not m: raise ValueError(text)
        words.append(m[1])
        at = m.end()
    words.append("")
    take = lambda: words.pop(0)

    def need(word):
        if take() != word: raise ValueError(text)

    def whole():
        ask = level(0)
        if words[0] != "?": return ask
        take()
        yes, no = whole(), lambda t: 0.0
        if words[0] == ":":
            take()
            no = whole()
        return lambda t: yes(t) if ask(t) else no(t)

    def level(k):
        if k == len(SIGNS): return single()
        left = level(k + 1)
        while words[0] in SIGNS[k]:
            left = (lambda f, a, b: lambda t: f(a(t), b(t)))(SIGNS[k][take()], left, level(k + 1))
        return left

    def single():
        word = take()
        if word in ("-", "+", "!"):
            inner = single()
            return {"-": lambda t: -inner(t), "+": inner, "!": lambda t: float(not inner(t))}[word]
        if word == "(":
            inner = whole()
            need(")")
            return inner
        if word[:1].isdigit() or word[:1] == ".": return lambda t: float(word)
        if word in ("query.anim_time", "q.anim_time", "query.life_time", "q.life_time"): return lambda t: t
        if word in ("math.pi", "true", "false"): return lambda t: {"math.pi": math.pi, "true": 1.0, "false": 0.0}[word]
        call = CALLS.get(word.removeprefix("math.")) if word.startswith("math.") else None
        if call is None: raise ValueError(text)
        need("(")
        given = [whole()]
        while words[0] == ",":
            take()
            given.append(whole())
        need(")")
        return lambda t: call(*(g(t) for g in given))
    done = whole()
    if words != [""]: raise ValueError(text)

    def safe(t):
        try:
            v = float(done(t))
        except TypeError:                                      # a wrong number of arguments
            raise ValueError(text) from None
        if not math.isfinite(v): raise ValueError(text)
        return v
    return safe


def _branches(nodes):
    """All groups of an outliner, from the outside in."""
    for n in nodes:
        if isinstance(n, dict):
            yield n
            yield from _branches(n.get("children", []))


@dataclass
class Bone:
    name: str
    parent: str | None          # uuid
    origin: np.ndarray
    rest: np.ndarray
    cubes: list = field(default_factory=list)


class Rig:
    """Bones, cubes, textures and clips of one .bbmodel, all in plain model space: 16 units a block, front to the north."""

    def __init__(s, path):
        raw = path if isinstance(path, dict) else json.loads(Path(path).read_text(encoding="utf-8"))
        s.name = raw.get("name") or "model"
        folder = None if isinstance(path, dict) else Path(path).parent
        # Blockbench 4 stores x and y of rotations and x of positions mirrored, Blockbench 5 does not
        old = num((raw.get("meta") or {}).get("format_version"), 4) < 5
        flips = {"rotation": (-1, -1, 1), "position": (-1, 1, 1)} if old else {}
        cubes = {e["uuid"]: e for e in raw.get("elements", []) if "from" in e}
        meshes = [e for e in raw.get("elements", []) if e.get("type") in ("mesh", "texture_mesh") and e.get("visibility", True) and e.get("export", True)]
        # about the whole model, for every clip of it
        s.notes = [f"whole model: {len(meshes)} mesh{'es stay' if len(meshes) > 1 else ' stays'} out ({', '.join(dict.fromkeys(str(e.get('name')) for e in meshes[:5]))}): Minecraft item models know only cubes. Build these parts from cubes"] if meshes else []
        groups = {g["uuid"]: g for g in raw.get("groups", [])}
        s.bones, s.order = {}, []
        # the box a server hits is no picture: the group "hitbox", and beside one the boxes of single parts, b_head, ob_tail
        named = {str({**groups.get(n.get("uuid"), {}), **n}.get("name", "")).lower() for n in _branches(raw.get("outliner", []))}

        def boxes(uuid):
            name = s.bones[uuid].name.lower() if uuid else ""
            return name == "hitbox" or "hitbox" in named and name.startswith(("b_", "ob_"))

        def walk(nodes, parent):
            for n in nodes:
                if isinstance(n, str):
                    c = cubes.get(n)
                    if c and c.get("visibility", True) and c.get("export", True) and not boxes(parent):
                        if parent is None and "" not in s.bones:       # cubes outside every group
                            s.bones[""] = Bone("", None, np.zeros(3), np.zeros(3))
                            s.order.append("")
                        s.bones[parent or ""].cubes.append(c)
                    continue
                g = {**groups.get(n["uuid"], {}), **n}
                s.bones[n["uuid"]] = Bone(g.get("name", "bone"), parent, np.array(g.get("origin", (0, 0, 0)), float), np.array(g.get("rotation", (0, 0, 0)), float))
                s.order.append(n["uuid"])
                walk(g.get("children", []), n["uuid"])
        walk(raw.get("outliner", []), None)

        worn = {f.get("texture") for b in s.bones.values() for c in b.cubes for f in (c.get("faces") or {}).values() if f} - {None}
        s.textures = [s._texture(t, folder, k in worn) for k, t in enumerate(raw.get("textures", []))]
        if any(not isinstance(k, int) or not 0 <= k < len(s.textures) for k in worn): raise ValueError(f"{s.name}: a cube wears a texture that is not in the file. Open it in Blockbench, give the cube a texture and save")
        s.clips = {}
        for a in raw.get("animations", []):
            tracks, n, bad, curved = {}, max(1, round(num(a.get("length")) * RATE)), {}, 0
            for bone, animator in (a.get("animators") or {}).items():
                if bone not in s.bones:
                    continue
                rows = {}
                for k in animator.get("keyframes", []):
                    ch = k.get("channel")
                    if ch not in ("rotation", "position", "scale"):
                        continue
                    sign, default = flips.get(ch, (1, 1, 1)), 1.0 if ch == "scale" else 0.0
                    # a key with two points jumps: it is reached at the first and left from the last
                    pts = [[s._number(p.get(x), default, m, n, bad.setdefault(s.bones[bone].name, [])) for x, m in zip("xyz", sign)] for p in k["data_points"]]
                    curved += k.get("interpolation") == "bezier"
                    rows.setdefault(ch, []).append((num(k["time"]), pts[0], pts[-1], k.get("interpolation", "linear")))
                for ch, keys in rows.items():
                    keys.sort(key=lambda k: k[0])
                    at = lambda t: [(when, *(np.array([v(t) if callable(v) else v for v in p]) for p in (a, b)), kind) for when, a, b, kind in keys]
                    if any(callable(v) for _, a, b, _ in keys for v in (*a, *b)):      # a formula moves between its keys too: one key per tick
                        tracks[bone, ch] = [(i / RATE, v, v, "linear") for i in range(n + 1) for v in [value(at(i / RATE), i / RATE)]]
                    else:
                        tracks[bone, ch] = at(0)
            notes = [f"{name}: {len(texts)} key value(s) cannot be worked out here and are ignored ({texts[0][:60]}). Write numbers, or bake the animation to key frames in Blockbench"
                     for name, texts in bad.items() if texts]
            if curved: notes.append(f"{curved} bezier keys play as straight lines. For the same curve use smooth keys, or bake the animation to key frames in Blockbench")
            s.clips[a["name"]] = dict(length=num(a.get("length")), loop=a.get("loop") == "loop", tracks=tracks, notes=notes)

    @staticmethod
    def _number(v, default, sign, ticks, bad):
        """A number, or a function of time for a formula. What is neither counts as the default and goes on the list `bad`."""
        text = str(v if v is not None else "").strip()
        try:
            if not text: return default * sign
            if math.isfinite(float(text)): return float(text) * sign
        except ValueError:
            try:
                f = molang(text)
                for i in range(ticks + 1): f(i / RATE)
                return lambda t: f(t) * sign
            except (ValueError, ArithmeticError, RecursionError):
                pass
        bad.append(text)
        return default * sign

    @staticmethod
    def _texture(t, folder, worn):
        name = Path(str(t.get("name") or "texture.png").replace("\\", "/")).name
        try:
            png = base64.b64decode(str(t.get("source") or "").partition(",")[2])
            if not png and folder: png = (folder / name).read_bytes()          # some projects keep the picture as a file next to the model
            img = Image.open(io.BytesIO(png)).convert("RGBA")
        except (OSError, binascii.Error):
            if not worn: return None
            raise ValueError(f"the picture {name} is not inside the model file. Put {name} into the folder of the model, or save the texture into the project in Blockbench") from None
        w, h = t.get("uv_width") or img.width, t.get("uv_height") or img.height
        frames = max(1, round(img.height * w / (img.width * h)))      # taller than its UV area: a film strip
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        return dict(png=buf.getvalue(), glow=t.get("render_mode") == "emissive", w=w, h=h, frames=frames, ticks=max(1, round(num(t.get("frame_time"), 1))))

    def find(s, name):
        return next((u for u in s.order if s.bones[u].name == name), None)

    def chain(s, bone):
        out = []
        while bone is not None:
            out.append(bone)
            bone = s.bones[bone].parent
        return out[::-1]

    def poses(s, clip):
        """{bone uuid: [(matrix, pure rotation, pivot) for every tick]}"""
        n, tracks = ticks_of(clip), clip["tracks"]
        out = {}
        for u in s.order:
            b = s.bones[u]
            up = s.bones[b.parent].origin if b.parent else np.zeros(3)
            rows = []
            for i in range(n + 1):
                M, R, P = out[b.parent][i] if b.parent else (np.eye(3), np.eye(3), np.zeros(3))
                get = lambda ch, d: value(tracks[(u, ch)], i / RATE) if (u, ch) in tracks else np.full(3, d)
                turn = matrix(b.rest + get("rotation", 0.0))
                rows.append((M @ turn @ np.diag(get("scale", 1.0)), R @ turn, P + M @ (b.origin - up + get("position", 0.0))))
            out[u] = rows
        return out


def ticks_of(clip):
    return max(1, round(clip["length"] * RATE))


def value(keys, t):
    """Value of one channel at time t, with the interpolations of Blockbench (bezier is read as a straight line)."""
    i = next((k for k, key in enumerate(keys) if key[0] > t + 1e-6), len(keys))
    if i == 0:
        return keys[0][1]
    if i == len(keys):
        return keys[-1][2]
    a, b = keys[i - 1], keys[i]
    if a[3] == "step":
        return a[2]
    x = (t - a[0]) / (b[0] - a[0])
    if "catmullrom" not in (a[3], b[3]):
        return a[2] + (b[1] - a[2]) * x
    p0, p1, p2, p3 = keys[max(0, i - 2)][2], a[2], b[1], keys[min(len(keys) - 1, i + 1)][1]
    m1, m2 = (p2 - p0) / 2, (p3 - p1) / 2
    return (2 * p1 - 2 * p2 + m1 + m2) * x ** 3 + (-3 * p1 + 3 * p2 - 2 * m1 - m2) * x ** 2 + m1 * x + p1


# ================================================================ parts: bones that share one display
@dataclass
class Part:
    name: str
    anchor: str
    bones: list
    box: np.ndarray = None      # eight corners around the anchor's pivot, in units
    model: dict = None
    factor: float = 1.0


def split(rig, clips, skip=()):
    """Every bone with cubes that moves is a part; a bone that never moves on its own joins the bone that carries it.
    skip: bone names or patterns that are left out together with their children."""
    moving = {u for c in clips for (u, ch) in c["tracks"]}
    out, gone = {}, set()
    for u in rig.order:
        b = rig.bones[u]
        if b.parent in gone or any(fnmatch.fnmatchcase(b.name, p) for p in skip):
            gone.add(u)
            continue
        if not b.cubes:
            continue
        a = u
        while a not in moving and rig.bones[a].parent:
            a = rig.bones[a].parent
        out.setdefault(a, []).append(u)
    names, parts = set(), []
    for a, bones in out.items():
        base = re.sub(r"[^a-z0-9_]+", "_", (rig.bones[a].name or "base").lower()).strip("_") or "part"
        name = next(n for n in (base, *(f"{base}_{k}" for k in range(2, 999))) if n not in names)
        names.add(name)
        parts.append(Part(name, a, bones))
    return parts


def part_model(rig, part, texture):
    """Item model of a part. The pivot of its anchor is the middle of the model box, so the display turns around it."""
    items = []
    for u in part.bones:
        R, P, last = np.eye(3), np.zeros(3), rig.bones[part.anchor].origin
        for b in rig.chain(u)[len(rig.chain(part.anchor)):]:
            o = rig.bones[b].origin
            P, R, last = P + R @ (o - last), R @ matrix(rig.bones[b].rest), o
        items += [(c, R, P - R @ last) for c in rig.bones[u].cubes]
    made, points = [], []
    for c, R, P in items:
        grow = num(c.get("inflate"))
        a, b = np.array(c["from"], float) - grow, np.array(c["to"], float) + grow
        o, turn = np.array(c.get("origin", (0, 0, 0)), float), matrix(c.get("rotation", (0, 0, 0)))
        shift = P + R @ o - o                                  # keep the size, move the cube to where the bones hold it
        made.append((c, a + shift, b + shift, o + shift, R @ turn))
        points += [P + R @ (o + turn @ (np.array(p) - o)) for p in np.array(np.meshgrid(*zip(a, b))).reshape(3, -1).T]
    points = np.array(points)
    lo, hi = points.min(0), points.max(0)
    part.box = np.array(np.meshgrid(*zip(lo, hi))).reshape(3, -1).T
    reach = max(np.abs(np.array([x for _, a, b, _, _ in made for x in (a, b)])).max(), .01)
    part.factor = k = max(1.0, math.ceil(reach / 24 * 1000) / 1000)
    box = lambda v: [round(float(x) / k + 8, 4) for x in v]
    elements, used = [], {}
    for c, a, b, o, turn in made:
        sign = np.where(b < a - 1e-9, -1, 1)
        base = {"name": c.get("name", "cube")}
        ang = euler(turn)
        axes = [n for n in range(3) if abs(ang[n]) > .01]
        if len(axes) == 1:
            base["rotation"] = {"origin": box(o), "axis": "xyz"[axes[0]], "angle": round(float(ang[axes[0]]), 3)}
        elif axes:
            base["rotation"] = {"origin": box(o), **{x: round(float(v), 3) for x, v in zip("xyz", ang)}}
        whole = {}
        for f, face in (c.get("faces") or {}).items():
            if not face or face.get("texture") is None or f not in AXES:
                continue
            tex = rig.textures[face["texture"]]
            wide, high, deep, side = AXES[f]
            u1, v1, u2, v2 = face["uv"]
            if sign[wide] < 0: u1, u2 = u2, u1
            if sign[high] < 0: v1, v2 = v2, v1
            out = {"uv": [round(x, 4) for x in (u1 * 16 / tex["w"], v1 * 16 / tex["h"], u2 * 16 / tex["w"], v2 * 16 / tex["h"])], "texture": f"#{face['texture']}"}
            if num(face.get("rotation")): out["rotation"] = int(num(face["rotation"])) % 360
            used[str(face["texture"])] = f"{texture}_{face['texture']}"
            light = {"light_emission": 15, "shade": False} if tex["glow"] else {}
            if min(sign) > 0:
                whole.setdefault(tex["glow"], (light, {}))[1][f] = out
                continue
            # a cube turned inside out shows the inner side of its walls: write each wall as its own thin sheet
            at = (b if side > 0 else a)[deep]
            low, top = np.minimum(a, b), np.maximum(a, b)
            low[deep] = top[deep] = at
            seen = f if sign[deep] * np.prod(sign) > 0 else OPPOSITE[f]
            if seen != f: out["uv"] = [out["uv"][2], out["uv"][1], out["uv"][0], out["uv"][3]] if deep != 1 else [out["uv"][0], out["uv"][3], out["uv"][2], out["uv"][1]]
            elements.append({**base, "from": box(low), "to": box(top), "faces": {seen: out}, **light})
        for light, faces in whole.values():
            elements.append({**base, "from": box(a), "to": box(b), "faces": faces, **light})
    if not elements:
        return None
    first = next(iter(used.values()))
    part.model = {"textures": {**used, "particle": first}, "elements": elements}
    return part.model


# ================================================================ movement
def quat(r):
    """Rotation matrix to a unit quaternion (x, y, z, w)."""
    m = [r[0, 0] - r[1, 1] - r[2, 2], r[1, 1] - r[0, 0] - r[2, 2], r[2, 2] - r[0, 0] - r[1, 1], r[0, 0] + r[1, 1] + r[2, 2]]
    k = int(np.argmax(m))                                      # the largest component first: safe near half turns
    b = math.sqrt(max(0, m[k] + 1)) / 2
    if k == 3:
        q = [(r[2, 1] - r[1, 2]) / 4 / b, (r[0, 2] - r[2, 0]) / 4 / b, (r[1, 0] - r[0, 1]) / 4 / b, b]
    else:
        i, j = (k + 1) % 3, (k + 2) % 3
        q = [0, 0, 0, (r[j, i] - r[i, j]) / 4 / b]
        q[k], q[i], q[j] = b, (r[i, k] + r[k, i]) / 4 / b, (r[j, k] + r[k, j]) / 4 / b
    q = np.array(q)
    return q / np.linalg.norm(q)


def turned(q, pts):
    """Points turned by a quaternion."""
    v = 2 * np.cross(q[:3], pts)
    return pts + q[3] * v + np.cross(q[:3], v)


def slerp(a, b, x):
    c = float(a @ b)
    if c < 0: b, c = -b, -c                                    # the client takes the short way too
    if c > .9999:
        q = a + (b - a) * x
        return q / np.linalg.norm(q)
    w = math.acos(c)
    return (math.sin((1 - x) * w) * a + math.sin(x * w) * b) / math.sin(w)


def between(p, q, x):
    """What the client shows a fraction x of the way from pose p to pose q."""
    return p[0] + (q[0] - p[0]) * x, slerp(p[1], q[1], x), p[2] + (q[2] - p[2]) * x


def gap(p, q, box):
    """Largest distance between the corners of a part in two poses, in units."""
    if max(p[2].max(), q[2].max()) < HIDDEN:
        return 0.0
    a, b = (t + turned(r, box * k) for t, r, k in (p, q))
    return float(np.linalg.norm(a - b, axis=1).max())


def shear(rows, box):
    """How many units a corner of a part is wrong at the worst moment, because a display can turn and stretch but not shear."""
    return max(float(np.linalg.norm(box @ (M - R * (R * M).sum(axis=0)).T, axis=1).max()) for M, R, _ in rows)


def track(rows, loop=False):
    """Poses (place, quaternion, size) of a part for every tick, None if it is never visible."""
    out = [(P, quat(R), (R * M).sum(axis=0)) for M, R, P in rows]
    seen = [k for k, p in enumerate(out) if np.abs(p[2]).max() >= HIDDEN]
    if not seen:
        return None
    # while a part is hidden it already waits where it shows up next, so it never flies in from its old place
    k = 0
    while k < len(out):
        if np.abs(out[k][2]).max() < HIDDEN:
            end = k
            while end < len(out) and np.abs(out[end][2]).max() < HIDDEN: end += 1
            source = out[end] if end < len(out) else out[seen[0]] if loop else out[k - 1]
            for i in range(k, end): out[i] = (source[0], source[1], np.zeros(3))
            k = end
        k += 1
    return out


def keys_of(poses, box, tol=TOL, longest=40):
    """[(tick, duration, pose)]: at `tick` start moving to `pose` for `duration` ticks. Everything between is the client's work."""
    n, cur, out, a = len(poses) - 1, poses[0], [], 0
    hidden = lambda p: np.abs(p[2]).max() < HIDDEN
    while a < n:
        if hidden(cur) and hidden(poses[a]) and not hidden(poses[a + 1]) and (np.abs(cur[0] - poses[a][0]).max() > 1e-6 or abs(cur[1] @ poses[a][1]) < 1 - 1e-9):
            out.append((a - 1 if a else 0, 0, poses[a]))       # jump to the new place while nobody sees it
            cur = poses[a]
        rest = a
        while rest < n and gap(cur, poses[rest + 1], box) <= tol * .25: rest += 1
        if rest > a:                                           # stands still: no command
            a = rest
            continue
        best = a + 1
        for b in range(a + 2, min(n, a + longest) + 1):
            if abs(cur[1] @ poses[b][1]) < .17: break          # near half a turn nobody knows which way is the short one
            if hidden(poses[b]) and not hidden(poses[b - 1]) and b - 1 > a + 1 and hidden(poses[b - 2]): break
            if any(gap(between(cur, poses[b], (i - a) / (b - a)), poses[i], box) > tol for i in range(a + 1, b)):
                if b > best + 3: break
                continue
            best = b
        out.append((a, best - a, poses[best]))
        cur, a = poses[best], best
    if gap(cur, poses[n], box) > 1e-3 and out:                 # end exactly on the last pose, a loop starts there again
        t, d, _ = out[-1]
        if t + d == n: out[-1] = (t, d, poses[n])
        else: out.append((n - 1, 1, poses[n]))
    return out


def floats(v):
    return ",".join((f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) >= 5e-5 else "0") + "f" for x in v)


def shape(pose, factor):
    """SNBT of one pose for an item display."""
    move, q, size = pose
    turn = np.array([-q[0], q[1], -q[2], q[3]])                # the same rotation seen from the display, half a circle round
    return f"transformation:{{translation:[{floats(FLIP @ move / 16)}],left_rotation:[{floats(turn)}],scale:[{floats(size * factor)}],right_rotation:[0f,0f,0f,1f]}}"


def victim_track(rig, poses, bone, until=None, low=None, pin=None):
    """Where the body stands for every tick: (x, y, z, turn, size) in units and degrees. A mannequin always stands upright,
    so only one point can agree with a leaning model: `pin`, in rest coordinates (default: the pivot of the bone)."""
    u = rig.find(bone)
    if u is None:
        return None
    o, out, yaw = rig.bones[u].origin, [], 0.0
    pin = o if pin is None else np.array(pin, float)
    for i, (M, R, P) in enumerate(poses[u]):
        size = float(np.linalg.norm(M, axis=0).mean())
        if until is not None: size *= min(1, max(0, (until - i / RATE) / .2))
        look = R @ (0, 0, -1.0)
        if math.hypot(look[0], look[2]) > .3: yaw = (math.degrees(math.atan2(-look[0], look[2])) - 180 + 180) % 360 - 180
        x, y, z = P + M @ (pin - o) - pin * size
        out.append((x, y if low is None else max(low, y), z, yaw, size))
    return out


# ================================================================ films: one clip of one model
@dataclass
class Film:
    """One clip to export. id: name in the pack. victim: bone that the mannequin replaces (kill mode)."""
    rig: Rig
    clip: str
    id: str
    number: int = 0
    name: dict = field(default_factory=dict)
    sounds: list = field(default_factory=list)
    particles: list = field(default_factory=list)
    victim: str | None = None
    until: float | None = None      # second at which the body is gone, if the clip does not shrink the bone itself
    low: float | None = None        # the body never sinks below this height, in units
    pin: tuple | None = None        # point of the resting body that must stay in place, when the model leans and the mannequin cannot
    skip: tuple = ()
    light: int | None = None        # block light 0..15 that the displays bring along, so a show at night can be seen; None = light of the place
    parts: list = field(default_factory=list)
    keys: dict = field(default_factory=dict)
    start: dict = field(default_factory=dict)
    body: list | None = None


def measure(film, tol=TOL):
    """Fill parts, keys and the body track. Returns the report of this film."""
    rig = film.rig
    if film.clip not in rig.clips:
        raise ValueError(f"{film.id}: no clip named {film.clip}; the model has {', '.join(rig.clips) or 'none'}")
    clip = rig.clips[film.clip]
    notes = [*rig.notes, *clip["notes"]]
    n, poses = ticks_of(clip), rig.poses(clip)
    film.parts, film.keys, film.start, stay = [], {}, {}, []
    for part in split(rig, [clip], film.skip):
        rows = track(poses[part.anchor], clip["loop"])
        if rows is None or part_model(rig, part, "x:x") is None:
            continue                                           # never visible in this clip
        bent = shear(poses[part.anchor], part.box)
        if bent >= SHEAR: notes.append(f"{part.name}: uneven scale above a turned bone; a display cannot shear, so its corners are up to {bent:.1f} units off (16 units are a block). Scale all three axes alike, or scale the turned bone itself")
        if (np.min([r[2] for r in rows]) < -HIDDEN): notes.append(f"{part.name}: negative scale")
        film.parts.append(part)
        film.start[part.name] = rows[0]
        film.keys[part.name] = keys_of(rows, part.box, tol)
        if not clip["loop"] and np.abs(rows[-1][2]).max() >= .02: stay.append(part.name)
    if stay: notes.append(f"still visible at the end of the clip, then gone at once: {', '.join(stay[:6])}{f' and {len(stay) - 6} more' if len(stay) > 6 else ''}")
    if not film.parts: notes.append("nothing to see in this clip: no cube with a texture is ever visible")
    if len(film.parts) > MAX_PARTS: notes.append(f"{len(film.parts)} moving parts, more than {MAX_PARTS}: group what moves together")
    if film.victim:
        film.body = victim_track(rig, poses, film.victim, film.until, film.low, film.pin)
        if film.body is None: notes.append(f"no bone named {film.victim}: the effect plays without a body")
        elif film.body[-1][4] >= .07: notes.append("the victim is still there at the end of the clip")
    per_tick = [0] * n
    for keys in film.keys.values():
        for t, _, _ in keys: per_tick[t] += 1
    moves = sum(per_tick)
    return dict(id=film.id, clip=film.clip, seconds=n / RATE, parts=len(film.parts), updates=moves, per_tick=round(moves / n, 2),
                busiest=max(per_tick), without_thinning=len(film.parts) * n, notes=notes)


# ================================================================ resource pack
def bright(png):
    """Marks every solid pixel of a glow texture for the item shader of core_shader_kit: full light on all sides. Without
    that shader nothing changes to the eye: vanilla lights glowing item faces like any other, sides and undersides turn darker."""
    img = np.array(Image.open(io.BytesIO(png)).convert("RGBA"))
    img[..., 3][img[..., 3] > 127] = core_shader_kit.ITEM_ALPHA["glow"]
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, "PNG", optimize=True)
    return buf.getvalue()


def resources(films, ns, shader=True):
    files = {"pack.mcmeta": {"pack": {"description": f"Models of {ns}", **mc_versions.drawn("resource")}}}
    for f in films:
        used = set()
        for p in f.parts:
            model = part_model(f.rig, p, f"{ns}:item/{f.id}")
            files[f"assets/{ns}/models/item/{f.id}/{p.name}.json"] = model
            files[f"assets/{ns}/items/{f.id}/{p.name}.json"] = {"model": {"type": "minecraft:model", "model": f"{ns}:item/{f.id}/{p.name}"}}
            used |= {int(k) for k in model["textures"] if k != "particle"}
        for k in sorted(used):
            t = f.rig.textures[k]
            glow = shader and t["glow"]
            files[f"assets/{ns}/textures/item/{f.id}_{k}.png"] = bright(t["png"]) if glow else t["png"]
            if glow and "assets/mck/core-shader-kit.json" not in files: files.update(core_shader_kit.compose(["item_effects"])[0])
            if t["frames"] > 1:
                files[f"assets/{ns}/textures/item/{f.id}_{k}.png.mcmeta"] = {"animation": {"frametime": t["ticks"], "width": int(t["w"]), "height": int(t["h"])}}
    return files


# ================================================================ data pack
def local(x, y, z):
    """Model units to ^left ^up ^forward of a root that looks along its rotation."""
    n = lambda v: "" if abs(v) < 8e-4 else f"{v / 16:.3f}".rstrip("0").rstrip(".")
    return f"^{n(-x)} ^{n(y)} ^{n(-z)}"


def film_functions(film, ns, fn, extras):
    """start, run and one function per tick that has something to do. extras: {tick: [command]}"""
    at, clip = f"film/{film.id}", film.rig.clips[film.clip]
    n, frames = ticks_of(clip), {}
    riders, lit = [], "" if film.light is None else f"brightness:{{sky:15,block:{int(film.light)}}},"
    for p in film.parts:
        riders.append(f'{{id:"minecraft:item_display",Tags:["{ns}","{ns}.part","{ns}.p.{p.name}"],item:{{id:"minecraft:stick",count:1,'
                      f'components:{{"minecraft:item_model":"{ns}:{film.id}/{p.name}"}}}},{lit}{shape(film.start[p.name], p.factor)}}}')
    fn[f"{at}/start"] = [f"# Starts at the place and the turn of the caller. {len(film.parts)} displays ride on one root.",
                         f'summon minecraft:item_display ~ ~ ~ {{Tags:["{ns}","{ns}.root","{ns}.new"],Passengers:[{",".join(riders)}]}}',
                         f"scoreboard players set #film {ns}.t {film.number}",
                         f"execute as @e[type=minecraft:item_display,tag={ns}.new,distance=..1] run function {ns}:adopt"]
    moves = {}
    for p in film.parts:
        for t, d, pose in film.keys[p.name]:
            moves.setdefault(t, []).append((p.name, f"data merge entity @s {{start_interpolation:0,interpolation_duration:{d},{shape(pose, p.factor)}}}"))
    for t, todo in moves.items():
        if len(todo) == 1:
            frames.setdefault(t, []).append(f"execute on passengers if entity @s[tag={ns}.p.{todo[0][0]}] run {todo[0][1]}")
        else:                                                  # one walk over the riders, each stops at its own line
            fn[f"{at}/p{t}"] = [f"execute if entity @s[tag={ns}.p.{name}] run return run {line}" for name, line in todo]
            frames.setdefault(t, []).append(f"execute on passengers run function {ns}:{at}/p{t}")
    for t, lines in extras.items():
        if t < n: frames.setdefault(t, []).extend(lines)
    checks = []
    for t in sorted(frames):
        if len(frames[t]) == 1:
            checks.append((t, f"execute if score @s {ns}.t matches {t} run {frames[t][0]}"))
        else:
            fn[f"{at}/t{t}"] = frames[t]
            checks.append((t, f"execute if score @s {ns}.t matches {t} run return run function {ns}:{at}/t{t}"))
    run = [f"execute if score @s {ns}.t matches {n}.. run " + (f"scoreboard players set @s {ns}.t 0" if clip["loop"] else f"return run function {ns}:clear")]
    if len(checks) <= 14:
        run += [c for _, c in checks]
    else:                                                      # two steps instead of a hundred comparisons
        for k in range(0, len(checks), 10):
            some = checks[k:k + 10]
            fn[f"{at}/r{k // 10}"] = [c for _, c in some]
            run.append(f"execute if score @s {ns}.t matches {some[0][0]}..{some[-1][0]} run return run function {ns}:{at}/r{k // 10}")
    fn[f"{at}/run"] = run


def show_lines(film, ns):
    """Sounds, particles and the body as {tick: [command]}."""
    out = {}
    put = lambda t, line: out.setdefault(max(0, t), []).append(line)
    g = lambda v: f"{num(v):.3f}".rstrip("0").rstrip(".")
    for s in film.sounds:
        put(round(num(s["at"]) * RATE), f"playsound {s['sound']} player @a ~ ~{g(s.get('y', 1))} ~ {g(s.get('volume', 1))} {g(s.get('pitch', 1))}")
    for p in film.particles:
        spread = p.get("spread", 0)
        spread = spread if isinstance(spread, list) else [spread] * 3
        put(round(num(p["at"]) * RATE), f"particle {p['particle']} ~ ~{g(p.get('y', 0))} ~ {' '.join(g(x) for x in spread)} {g(p.get('speed', 0))} {int(p.get('count', 1))}")
    if film.body:
        who = f"execute as @e[type=minecraft:mannequin,tag={ns}.victim,distance=..32] if score @s {ns}.id = #id {ns}.id run "
        before = None
        for t, (x, y, z, yaw, size) in enumerate(film.body):
            if size < .07:                                     # smaller than the scale attribute allows
                put(t, who + f"function {ns}:vanish")
                break
            place = f"tp @s {local(x, y, z)} ~{g(yaw) if abs(yaw) >= .05 else ''} 0"
            scale = f"attribute @s minecraft:scale base set {g(size)}"
            lines = [line for line, old in ((place, before and before[0]), (scale, before and before[1])) if line != old]
            before = (place, scale)
            if t == 0 and place == "tp @s ^ ^ ^ ~ 0" and size == 1: continue
            if len(lines) == 2:
                put(t, who + f"function {ns}:film/{film.id}/v{t}")
                out.setdefault("functions", {})[f"film/{film.id}/v{t}"] = lines
            elif lines: put(t, who + lines[0])
    return out


def data(films, ns, kill=False, most=16):
    """Files of the data pack."""
    fn, files = {}, {"pack.mcmeta": {"pack": {"description": f"Plays the clips of {ns}", **mc_versions.drawn("data")}}}
    longest = max(ticks_of(f.rig.clips[f.clip]) for f in films) + 60
    loops = [f.number for f in films if f.rig.clips[f.clip]["loop"]]
    for f in films:
        extras = show_lines(f, ns)
        fn.update(extras.pop("functions", {}))
        film_functions(f, ns, fn, extras)
    root, now = f"@e[type=minecraft:item_display,tag={ns}.root]", f"execute store result score #now {ns}.t run time query gametime"
    fn["load"] = [*(f"scoreboard objectives add {ns}.{o} dummy" for o in ("t", "film", "at") + (("id", "pick", "gone") if kill else ())),
                  f"execute unless score #most {ns}.t matches 0.. run scoreboard players set #most {ns}.t {most}",
                  "# Whatever was playing before a reload or a restart is older than this number, so it is taken away.",
                  f"execute store result score #loaded {ns}.at run time query gametime", f"function {ns}:sweep"]
    fn["tick"] = [f"execute if score #live {ns}.t matches 1.. run function {ns}:live"]
    fn["live"] = [f"scoreboard players set #live {ns}.t 0", f"execute as {root} at @s run function {ns}:run"]
    fn["run"] = ["# Runs every tick as and at the root of one effect.", f"scoreboard players add #live {ns}.t 1", f"scoreboard players add @s {ns}.t 1",
                 *([f"scoreboard players operation #id {ns}.id = @s {ns}.id"] if kill else []),
                 *(f"execute if score @s {ns}.film matches {f.number} run return run function {ns}:film/{f.id}/run" for f in films)]
    fn["adopt"] = [f"tag @s remove {ns}.new", "rotate @s ~ 0", "execute on passengers run rotate @s ~ 0", f"scoreboard players operation @s {ns}.film = #film {ns}.t",
                   "# Two ticks of patience: the client has to know the displays before they may move smoothly.", f"scoreboard players set @s {ns}.t -2",
                   f"execute store result score @s {ns}.at run time query gametime", f"scoreboard players add #live {ns}.t 1", *([f"scoreboard players set @s {ns}.id 0"] if kill else [])]
    fn["clear"] = ["# As the root: takes the whole effect away.", "execute on passengers run kill @s", "kill @s"]
    fn["stop"] = [f"execute as @e[type=minecraft:item_display,tag={ns}.root,sort=nearest,limit=1,distance=..16] at @s run function {ns}:clear"]
    fn["stop_all"] = [f"execute as {root} at @s run function {ns}:clear"]
    fn["sweep"] = ["# Every five seconds: finds effects that a restart, a reload or an unloaded chunk left behind.", f"schedule function {ns}:sweep 5s", now,
                   f"execute as {root} at @s run function {ns}:sweep/root", f"kill @e[type=minecraft:item_display,tag={ns}.part,predicate=!{ns}:riding]", f"scoreboard players set #live {ns}.t 1"]
    fn["sweep/root"] = [f"execute if score @s {ns}.at < #loaded {ns}.at run return run function {ns}:clear",
                        *(f"execute if score @s {ns}.film matches {k} run return 0" for k in loops),
                        f"scoreboard players operation #age {ns}.t = #now {ns}.t", f"scoreboard players operation #age {ns}.t -= @s {ns}.at",
                        f"execute if score #age {ns}.t matches {longest}.. run function {ns}:clear"]
    files[f"data/{ns}/predicate/riding.json"] = {"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"vehicle": {}}}
    for f in films:
        word = f"play/{f.id}"
        fn[word] = [f"# /execute positioned X Y Z rotated YAW 0 run function {ns}:{word}", f"execute if score #live {ns}.t >= #most {ns}.t run return fail", f"execute rotated ~ 0 run function {ns}:film/{f.id}/start"]
    if kill: kill_functions(films, ns, fn, files, longest)
    for name, lines in fn.items():
        files[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    files["data/minecraft/tags/function/load.json"] = {"values": [f"{ns}:load"]}
    files["data/minecraft/tags/function/tick.json"] = {"values": [f"{ns}:tick"]}
    return files


# ================================================================ kill effects
RANDOM = 99
WORDS = {"title": ("Kill effect", "Hiệu ứng hạ gục"), "body": ("It plays where a player falls to you.", "Hiệu ứng hiện ra ngay chỗ đối thủ bị bạn hạ gục."),
         "none": ("None", "Không dùng"), "random": ("Random", "Ngẫu nhiên"), "close": ("Close", "Đóng"), "chosen": ("Kill effect: %s", "Hiệu ứng hạ gục: %s")}


def say(ns, key, english, **more):
    """Text in the player's language if he has the resource pack, English if not."""
    return {"translate": f"{ns}.{key}", "fallback": english, **more}


def languages(films, ns):
    en, vi = ({f"{ns}.{k}": w[i] for k, w in WORDS.items()} for i in (0, 1))
    for f in films:
        en[f"{ns}.effect.{f.id}"] = f.name.get("en", f.id)
        vi[f"{ns}.effect.{f.id}"] = f.name.get("vi", f.name.get("en", f.id))
    return {f"assets/{ns}/lang/en_us.json": en, f"assets/{ns}/lang/vi_vn.json": vi}


def kill_functions(films, ns, fn, files, longest):
    victim, dead, trigger = f"@e[type=minecraft:mannequin,tag={ns}.victim]", f"@a[tag={ns}.dead,limit=1]", ns
    label = {f.number: say(ns, f"effect.{f.id}", f.name.get("en", f.id)) for f in films}
    label[RANDOM], label[0] = say(ns, "random", WORDS["random"][0]), say(ns, "none", WORDS["none"][0])

    # ---- two hidden advancements: the one who dies is marked first, then the killer acts, all inside the same death
    is_player = [{"condition": "minecraft:entity_properties", "entity": "this", "predicate": {"type": "minecraft:player"}}]
    not_player = [{"condition": "minecraft:inverted", "term": is_player[0]}]
    for name, event, who in (("died", "entity_killed_player", is_player), ("kill", "player_killed_entity", is_player), ("mob", "player_killed_entity", not_player)):
        files[f"data/{ns}/advancement/{name}.json"] = {"criteria": {"hook": {"trigger": f"minecraft:{event}", "conditions": {"entity": who}}}, "rewards": {"function": f"{ns}:hook/{name}"}}
    fn["hook/died"] = ["# As the player who dies, before he leaves the place.", f"advancement revoke @s only {ns}:died", f"tag @s add {ns}.dead"]
    fn["hook/kill"] = ["# As the killer, right after hook/died.", f"advancement revoke @s only {ns}:kill",
                       f"execute if score @s {ns}.pick matches 1.. unless score #live {ns}.t >= #most {ns}.t run function {ns}:kill/start", f"tag @a[tag={ns}.dead] remove {ns}.dead"]
    fn["kill/start"] = [f"scoreboard players operation #film {ns}.pick = @s {ns}.pick", f"execute if score #film {ns}.pick matches {RANDOM} run function {ns}:kill/random",
                        "# An effect that is no longer in the pack: nothing happens.", "execute " + " ".join(f"unless score #film {ns}.pick matches {f.number}" for f in films) + " run return 0",
                        f"tag @s add {ns}.killer", f"execute as {dead} at @s rotated ~ 0 run function {ns}:kill/place", f"tag @s remove {ns}.killer"]
    fn["kill/random"] = [f"execute store result score #roll {ns}.pick run random value 1..{len(films)}",
                         *(f"execute if score #roll {ns}.pick matches {k} run scoreboard players set #film {ns}.pick {f.number}" for k, f in enumerate(films, 1))]
    fn["kill/place"] = ["# As and at the dead player. Below the world nobody would see it: there the effect plays at the height of the killer.",
                        f"scoreboard players set #inside {ns}.t 0", f"execute if block ~ ~ ~ #{ns}:open run scoreboard players set #inside {ns}.t 1",
                        f"execute unless block ~ ~ ~ #{ns}:open run scoreboard players set #inside {ns}.t 1", f"scoreboard players set #fall {ns}.t 32",
                        f"execute if score #inside {ns}.t matches 1 run return run function {ns}:kill/ground",
                        "summon minecraft:marker ~ ~ ~ {Tags:[\"" + ns + ".spot\"]}", f"data modify entity @e[type=minecraft:marker,tag={ns}.spot,limit=1] Pos[1] set from entity @a[tag={ns}.killer,limit=1] Pos[1]",
                        f"execute at @e[type=minecraft:marker,tag={ns}.spot,limit=1] rotated as @s rotated ~ 0 run function {ns}:kill/begin", f"kill @e[type=minecraft:marker,tag={ns}.spot]"]
    fn["kill/ground"] = ["# Most players die in the middle of a jump: look for ground up to four blocks below, else play in the air.", f"scoreboard players remove #fall {ns}.t 1",
                         f"execute if score #fall {ns}.t matches 0.. if block ~ ~-0.125 ~ #{ns}:open positioned ~ ~-0.125 ~ run return run function {ns}:kill/ground",
                         f"execute if score #fall {ns}.t matches ..-1 at @s rotated ~ 0 run return run function {ns}:kill/begin", f"scoreboard players set #fall {ns}.t 8", f"function {ns}:kill/settle"]
    fn["kill/settle"] = ["# The last eighth of a block in small steps.", f"scoreboard players remove #fall {ns}.t 1",
                         f"execute if score #fall {ns}.t matches 0.. if block ~ ~-0.015625 ~ #{ns}:open positioned ~ ~-0.015625 ~ run return run function {ns}:kill/settle", f"function {ns}:kill/begin"]
    fn["kill/begin"] = [f"scoreboard players add #next {ns}.id 1", *(f"execute if score #film {ns}.pick matches {f.number} run function {ns}:film/{f.id}/start" for f in films),
                        f"execute as @e[type=minecraft:item_display,tag={ns}.root,distance=..1] unless score @s {ns}.id matches 1.. run scoreboard players operation @s {ns}.id = #next {ns}.id",
                        "# The body: the loot table writes the profile of the dead player into a head, the mannequin wears that profile.",
                        'summon minecraft:item_display ~ ~ ~ {Tags:["' + ns + '.head"]}', f"loot replace entity @e[type=minecraft:item_display,tag={ns}.head,distance=..1,limit=1] contents loot {ns}:head",
                        f"data remove storage {ns}:body profile", f'data modify storage {ns}:body profile set from entity @e[type=minecraft:item_display,tag={ns}.head,distance=..1,limit=1] item.components."minecraft:profile"',
                        f"data modify storage {ns}:body yaw set from entity @s Rotation[0]", f"kill @e[type=minecraft:item_display,tag={ns}.head]", f"function {ns}:kill/body with storage {ns}:body",
                        "# The real body would lie down in the middle of the show.", "effect give @s minecraft:invisibility 2 0 true",
                        "# Armour and held things stay visible on an invisible body (keep_inventory), so then it also shrinks until he respawns.",
                        *(f"execute if items entity @s {slot} * run function {ns}:kill/shrink" for slot in ("armor.*", "weapon.*"))]
    fn["kill/shrink"] = [f"scoreboard players set @s {ns}.gone 1", f"attribute @s minecraft:scale modifier add {ns}:gone -0.99 add_multiplied_total"]
    fn["kill/grow"] = ["# As a player who is alive again: the modifier survives a respawn.", f"scoreboard players reset @s {ns}.gone", f"attribute @s minecraft:scale modifier remove {ns}:gone"]
    fn["kill/body"] = [f'$summon minecraft:mannequin ~ ~ ~ {{Tags:["{ns}","{ns}.victim","{ns}.new"],Rotation:[$(yaw)f,0f],NoGravity:1b,Invulnerable:1b,Silent:1b,immovable:1b,hide_description:1b,profile:$(profile)}}',
                       f"execute as @e[type=minecraft:mannequin,tag={ns}.new,distance=..1] run function {ns}:kill/dress"]
    fn["kill/dress"] = [f"tag @s remove {ns}.new", f"team join {ns}.victim @s", f"scoreboard players operation @s {ns}.id = #next {ns}.id", f"execute store result score @s {ns}.at run time query gametime"]
    fn["vanish"] = ["# As the mannequin. A killed one lies there for a second, so it is sent far below first.", f"tag @s remove {ns}.victim",
                    "attribute @s minecraft:scale base set 0.0625", "tp @s ~ -400 ~", "kill @s"]
    fn["clear"][1:1] = [f"scoreboard players operation #gone {ns}.id = @s {ns}.id", f"execute as {victim} if score @s {ns}.id = #gone {ns}.id run function {ns}:vanish"]
    fn["sweep"][-1:-1] = [f"execute as {victim} run function {ns}:sweep/body"]
    fn["sweep/body"] = [f"execute if score @s {ns}.at < #loaded {ns}.at run return run function {ns}:vanish", f"scoreboard players operation #age {ns}.t = #now {ns}.t",
                        f"scoreboard players operation #age {ns}.t -= @s {ns}.at", f"execute if score #age {ns}.t matches {longest}.. run function {ns}:vanish"]

    # ---- animals and monsters, only when switched on: they cannot be selected any more, but their experience can
    fn["hook/mob"] = [f"advancement revoke @s only {ns}:mob", f"execute if score #mobs {ns}.t matches 1 if score @s {ns}.pick matches 1.. run tag @s add {ns}.hunter",
                      f"execute if entity @s[tag={ns}.hunter] run schedule function {ns}:kill/mobs 1t"]
    fn["kill/mobs"] = [f"execute as @a[tag={ns}.hunter] at @s run function {ns}:kill/mob"]
    fn["kill/mob"] = [f"tag @s remove {ns}.hunter", f"execute if score #live {ns}.t >= #most {ns}.t run return fail", f"scoreboard players operation #film {ns}.pick = @s {ns}.pick",
                      f"execute if score #film {ns}.pick matches {RANDOM} run function {ns}:kill/random",
                      f"execute as @e[type=minecraft:experience_orb,distance=..64,sort=nearest] at @s run function {ns}:kill/orb"]
    fn["kill/orb"] = ["# The nearest orb that was born in this moment marks the place.", f"execute if score #film {ns}.pick matches 0 run return 0", f"execute store result score #age {ns}.t run data get entity @s Age",
                      f"execute if score #age {ns}.t matches 3.. run return 0", *(f"execute if score #film {ns}.pick matches {f.number} rotated ~ 0 run function {ns}:film/{f.id}/start" for f in films),
                      f"scoreboard players set #film {ns}.pick 0"]
    fn["mobs/on"] = [f"scoreboard players set #mobs {ns}.t 1"]
    fn["mobs/off"] = [f"scoreboard players set #mobs {ns}.t 0"]

    # ---- the menu. The trigger rests at -2: plain /trigger adds one and opens the menu, every other value is a choice
    fn["load"][-1:-1] = [f"scoreboard objectives add {trigger} trigger", f"team add {ns}.victim", f"team modify {ns}.victim collisionRule never", f"team modify {ns}.victim nametagVisibility never"]
    fn["tick"].append(f"execute as @a[scores={{{ns}.gone=1}},nbt=!{{Health:0.0f}}] run function {ns}:kill/grow")
    fn["tick"].append(f"execute as @a unless score @s {trigger} matches -2 run function {ns}:choose")
    told = lambda k: f"title @s actionbar " + json.dumps({"translate": f"{ns}.chosen", "fallback": WORDS["chosen"][0], "with": [{**label[k], "color": "gold"}]}, ensure_ascii=False)
    fn["choose"] = ["# Somebody new has no score yet.", f"execute unless score @s {trigger} matches -2147483648.. run scoreboard players set @s {trigger} -2",
                    f"scoreboard players enable @s {trigger}", f"scoreboard players operation #new {ns}.pick = @s {trigger}",
                    f"scoreboard players set @s {trigger} -2", f"execute if score #new {ns}.pick matches -1 run return run dialog show @s {ns}:menu",
                    *(f"execute if score #new {ns}.pick matches {k} run function {ns}:choose/{k}" for k in label)]
    for k in label:
        fn[f"choose/{k}"] = [f"scoreboard players set @s {ns}.pick {k}", told(k), "playsound minecraft:ui.button.click master @s ~ ~ ~ 0.4 1.4"]
    button = lambda text, k: {"label": text, "width": 150, "action": {"type": "minecraft:run_command", "command": f"trigger {trigger} set {k}"}}
    files[f"data/{ns}/dialog/menu.json"] = {
        "type": "minecraft:multi_action", "title": say(ns, "title", WORDS["title"][0]), "body": [{"type": "minecraft:plain_message", "contents": say(ns, "body", WORDS["body"][0])}],
        "columns": 2, "can_close_with_escape": True, "after_action": "close", "actions": [button(label[k], k) for k in (*(f.number for f in films), RANDOM, 0)],
        "exit_action": {"label": say(ns, "close", WORDS["close"][0]), "width": 150}}
    files[f"data/{ns}/loot_table/head.json"] = {"type": "minecraft:command", "pools": [{"rolls": 1, "entries": [{
        "type": "minecraft:item", "name": "minecraft:player_head", "functions": [{"function": "minecraft:fill_player_head", "entity": "this"}]}]}]}
    files[f"data/{ns}/tags/block/open.json"] = {"values": ["#minecraft:air", "minecraft:short_grass", "minecraft:tall_grass", "minecraft:fern", "minecraft:large_fern", "minecraft:short_dry_grass", "minecraft:tall_dry_grass",
                                                           "minecraft:dead_bush", "minecraft:bush", "minecraft:leaf_litter", "minecraft:vine", "minecraft:light", "minecraft:structure_void", "#minecraft:flowers"]}


# ================================================================ putting it together
@dataclass
class Packs:
    resources: dict
    data: dict
    report: list


def build(films, namespace="clips", kill=False, tol=TOL, shader=True):
    """Films to packs. Films without a number get the next free one. shader: see `bright`."""
    if not re.fullmatch(r"[a-z0-9_]+", namespace): raise ValueError("the namespace may hold a-z, 0-9 and _")
    if not films: raise ValueError("nothing to export")
    taken = {f.number for f in films if f.number}
    for f in films:
        if not re.fullmatch(r"[a-z0-9_/]+", f.id): raise ValueError(f"{f.id}: ids may hold a-z, 0-9 and _")
        if not f.number:
            f.number = next(k for k in range(1, 9999) if k not in taken and k != RANDOM)
            taken.add(f.number)
    if len({f.id for f in films}) < len(films) or len({f.number for f in films}) < len(films):
        same = next((a, b) for k, a in enumerate(films) for b in films[k + 1:] if a.id == b.id or a.number == b.number)
        raise ValueError("%s (%s) and %s (%s) share an id or a number" % (same[0].id, same[0].number, same[1].id, same[1].number))
    report = [measure(f, tol) for f in films]
    if not any(f.parts or f.body for f in films): raise ValueError("nothing to see in any clip: no cube with a texture is ever visible. Paint the model in Blockbench and save it")
    files = resources(films, namespace, shader)
    if kill: files.update(languages(films, namespace))
    return Packs(files, data(films, namespace, kill), report)


def zipped(files):
    """Fixed dates and order: the same input gives the same bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            body = files[name]
            raw = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            z.writestr(zipfile.ZipInfo(name, DATE), raw, zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def short(path):
    """File name to id: kill_effect_gate.bbmodel -> gate"""
    return (slug(Path(path).stem) or "model").removeprefix("kill_effect_")


def clip_films(models, clips=None):
    """Films of the clips of all models. clips: names, or name=id to choose the id. Ids never depend on which clips are chosen."""
    films, taken = [], set()
    for path in models:
        rig, ids = Rig(path), {}
        model = next(m for k in range(1, 9999) if (m := (slug(Path(path).stem) or "model") + (f"_{k}" if k > 1 else "")) not in taken)
        taken.add(model)
        for clip in rig.clips:
            base = slug(clip) or "clip"
            ids[clip] = next(i for k in range(1, 9999) if (i := base + (f"_{k}" if k > 1 else "")) not in ids.values())
        if not ids: raise ValueError(f"{Path(path).name} has no animation. A model that does not move needs no clip: use it as an item model")
        for word in clips or ids:
            clip, _, own = (word, "", "") if word in ids or "=" not in word else word.rpartition("=")
            films.append(Film(rig, clip, f"{model}/{own or ids.get(clip, 'clip')}", skip=("web_*",) + (("victim",) if clip == "kill" else ()), victim="victim" if clip == "kill" else None))
    return films


def called(rig, clips, what):
    """Lets a model keep its own clip names: clips = {"fire": "shoot"} plays the clip shoot of the model where this kit plays fire."""
    if not isinstance(clips, dict): raise ValueError(f"{what}: clips looks like {{\"fire\": \"shoot\"}}, our word first, then the clip of the model")
    if lost := [c for c in clips.values() if c not in rig.clips]: raise ValueError(f"{what}: the model has no clip named {', '.join(map(str, lost))} (it has {', '.join(rig.clips) or 'none'})")
    rig.clips = {**{k: v for k, v in rig.clips.items() if k not in clips.values()}, **{ours: rig.clips[own] for ours, own in clips.items()}}
    return rig


def kill_films(models, effects=()):
    """Films of kill effect models. effects: entries of effects.json; a model without an entry plays silently."""
    known, films = {e["id"]: e for e in effects}, []
    for path in models:
        e = known.get(short(path), {})
        body = e.get("victim") or {}
        bone = body.get("bone", "victim")
        films.append(Film(Rig(path), e.get("clip", "kill"), short(path), e.get("number", 0), e.get("name", {}), e.get("sounds", []), e.get("particles", []), bone, body.get("until"), body.get("min_y"), body.get("pin"),
                          tuple(e.get("skip", [bone])) + ("web_*",), e.get("light", 11)))
    order = list(known)
    return sorted(films, key=lambda f: (order.index(f.id) if f.id in order else 999, f.id))


def tell(report):
    told = set()
    for r in report:
        print(f"{r['id']} ({r['clip']}, {r['seconds']:.2f} s): {r['parts']} displays, {r['updates']} updates, {r['per_tick']} a tick, at most {r['busiest']}; every tick would be {r['without_thinning']}")
        for note in r["notes"]:
            once = (r["id"].split("/")[0], note)
            if note.startswith("whole model:") and once in told: continue      # said at the first clip of this model
            told.add(once)
            print("  !", note)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "pack", "kill"):
        p = sub.add_parser(name)
        if name != "check": p.add_argument("out", type=Path)
        p.add_argument("models", nargs="+", type=Path)
        if name != "kill": p.add_argument("--clips", help="names, comma separated, default all; NAME=ID chooses the id")
        if name != "check": p.add_argument("--namespace", default="kill_effect" if name == "kill" else "clips")
        if name == "kill": p.add_argument("--effects", type=Path, help="names, sounds and particles")
        if name != "check": p.add_argument("--no-shader", action="store_true", help="leave the core shader out: glowing parts get darker sides, but no other shader pack is touched")
        if name != "check": p.add_argument("--names", choices=("auto", "plain", "keep"), default="auto", help="inner names of the pack: auto keeps those of a pack that is there already, plain writes the new ones, keep the old ones")
        p.add_argument("--tol", type=float, default=TOL, help="units a part may leave its true path (default %(default)s)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "kill":
            films = kill_films(a.models, json.loads(a.effects.read_text(encoding="utf-8")) if a.effects else ())
        else:
            films = clip_films(a.models, a.clips and [c.strip() for c in a.clips.split(",") if c.strip()])
        if a.cmd == "check":
            return tell([measure(f, a.tol) for f in films])
        packs = build(films, a.namespace, a.cmd == "kill", a.tol, not a.no_shader)
    except (ValueError, OSError, KeyError) as e:
        raise SystemExit(f"clip_pack: {e}")
    tell(packs.report)
    a.out.mkdir(parents=True, exist_ok=True)
    data, resources = names_kit.export("clip", a.namespace, packs.data, packs.resources, a.out / f"{a.namespace}-datapack.zip", a.names)
    for word, files in (("resourcepack", resources), ("datapack", data)):
        target = a.out / f"{a.namespace}-{word}.zip"
        target.write_bytes(zipped(files))
        print(target, f"{target.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

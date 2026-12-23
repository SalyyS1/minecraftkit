"""The tree of a finished creature: which bone hangs where, what it is called, its hitbox, and which parts a server switches.

The scripts build and animate with their own helper bones. `arrange` is the last step before `save`: it reads the tree as it
should stand in Blockbench and moves everything there. The picture at rest and every clip stay what they were.

    arrange(m, '''
        hitbox [54 80 70]           a box for the server: wide, high, height of the eyes, in units
          b_head [20 18] @ 0 90 -40     a box around one part of a large body, with its middle at this place
        dragon = mover              new name = bone of the script; without "=" it has the same name there
          chest_glow = vein_ribs + vein_pec      several bones become one, with the cubes of all
          eyes = blaze_eyes ?       "?": hidden until a plugin shows it, like the closed eye in Blockbench
          mouth @ 0 60 -30          a point without cubes, to be looked up by a skill
        vfx                         a folder; clips that use nothing in it need one key, not one per piece
          ring = fx_ring
    ''')

A bone that is not named has to be empty: its motion goes over to its children. `~bone` joins a bone although it moved a
little on its own; from then on it moves with the others.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from bbmodel_writer import Model
from names_kit import plain_cubes

FPS = 20
FLIP = {"rotation": (-1, -1, 1), "position": (-1, 1, 1), "scale": (1, 1, 1)}      # the file against plain geometry
TOL = {"rotation": .35, "position": .06, "scale": .012}
STILL = {"rotation": 3.0, "position": 1.0, "scale": .04}                          # so near to the end, the blend into the next clip (4 ticks) does the rest


@dataclass
class Node:
    name: str
    up: "Node | None"
    sources: list = field(default_factory=list)
    loose: set = field(default_factory=set)
    at: tuple | None = None
    box: tuple | None = None
    hidden: bool = False
    children: list = field(default_factory=list)
    folder: bool = False


def matrix(deg):
    x, y, z = (math.radians(a) for a in deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], [-sy, sx * cy, cx * cy]])


def angles(m, near=(0, 0, 0)):
    y = math.asin(max(-1.0, min(1.0, -m[2, 0])))
    x, z = (math.atan2(m[2, 1], m[2, 2]), math.atan2(m[1, 0], m[0, 0])) if abs(m[2, 0]) < .99999 else (0.0, math.atan2(-m[0, 1], m[1, 1]))
    ways = []
    for a in ((x, y, z), (x + math.pi, math.pi - y, z + math.pi)):
        a = np.degrees(a)
        ways.append(a - 360 * np.round((a - near) / 360))
    return min(ways, key=lambda a: np.abs(a - near).sum())


def value(keys, t, rest):
    """A track at the time t; keys = [(time, vector, interpolation)]."""
    if not keys:
        return np.array(rest, float)
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a, how), (t1, b, _) in zip(keys, keys[1:]):
        if t < t1 - 1e-9:
            return a if how == "step" else a + (b - a) * (t - t0) / (t1 - t0)
    return keys[-1][1]


def thin(ts, vs, tol):
    """The few keys that still describe the line."""
    keep, todo = {0, len(ts) - 1}, [(0, len(ts) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        k = (ts[a + 1:b] - ts[a]) / (ts[b] - ts[a])
        off = np.abs(vs[a + 1:b] - (vs[a] + (vs[b] - vs[a]) * k[:, None])).max(1)
        i = int(off.argmax())
        if off[i] > tol:
            keep.add(a + 1 + i)
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return sorted(keep)


def read_tree(text) -> list[Node]:
    top, line_up = [], []
    for line in text.splitlines():
        line = line.split("  #")[0].rstrip()
        if not line.strip():
            continue
        deep, words = len(line) - len(line.lstrip()), line.strip()
        while line_up and line_up[-1][0] >= deep:
            line_up.pop()
        up = line_up[-1][1] if line_up else None
        hidden = words.endswith("?")
        words = words.rstrip("? ")
        box = at = None
        if found := re.search(r"\[(.+)\]$", words):
            box, words = tuple(float(v) for v in found[1].split()), words[:found.start()].strip()
        if found := re.search(r"@ (.+)$", words):
            at, words = tuple(float(v) for v in found[1].split()), words[:found.start()].strip()
        name, _, made = (w.strip() for w in words.partition("="))
        parts = [w.strip() for w in made.split("+")] if made else []
        node = Node(name, up, [p.lstrip("~") for p in parts], {p[1:] for p in parts if p.startswith("~")}, at, box, hidden)
        (up.children if up else top).append(node)
        line_up.append((deep, node))
    return top


def flat(nodes):
    for node in nodes:
        yield node
        yield from flat(node.children)


class Pose:
    """All bones of the script at one moment: turn, place and size in the world."""

    def __init__(s, model, order, up, tracks, t):
        s.R, s.o, s.size = {}, {}, {}
        for b in order:
            bone, p = model.bones[b], up[b]
            chans = tracks.get(b, {})
            R0, o0 = (s.R[p], s.o[p]) if p else (np.eye(3), np.zeros(3))
            off = np.array(bone["origin"], float) - (np.array(model.bones[p]["origin"], float) if p else 0)
            s.R[b] = R0 @ matrix(np.array(bone["rotation"], float) + value(chans.get("rotation"), t, (0, 0, 0)))
            s.o[b] = o0 + R0 @ (off + value(chans.get("position"), t, (0, 0, 0)))
            s.size[b] = value(chans.get("scale"), t, (1, 1, 1))


def tracks_of(model, clip):
    names, out = {b["uuid"]: n for n, b in model.bones.items()}, {}
    for uid, part in clip["animators"].items():
        for k in part["keyframes"]:
            v = np.array([k["data_points"][0][a] for a in "xyz"], float) * FLIP[k["channel"]]
            out.setdefault(names[uid], {}).setdefault(k["channel"], []).append((k["time"], v, k["interpolation"]))
    for chans in out.values():
        for keys in chans.values():
            keys.sort(key=lambda k: k[0])
    return out


def arrange(model, text, trim=True, restless=(), second=()):
    """Returns {clip: length}. trim: clips that play once end where the motion ends. restless = bones that never stand still, such
    as a turning wheel: nobody waits for them. second = clips that only the second form has: every part marked with ? has a key for
    its size there, so a viewer knows that it belongs in the picture. In idle, walk and spawn nobody sees them, so they get no keys."""
    top = read_tree(text)
    up, order = {}, []

    def walk(groups, parent):
        for g in groups:
            if isinstance(g, dict):
                up[g["name"]] = parent
                order.append(g["name"])
                walk(g["children"], g["name"])
    walk(model.roots, None)
    cubes = {c["uuid"]: c for c in model.cubes}
    for c in model.cubes:                                       # the glow layer of the picture is for viewers, this is for the game
        if any(f["texture"] == 1 for f in c["faces"].values()):
            c["light_emission"] = 15
    holds = {b: [c for c in model.bones[b]["children"] if isinstance(c, str)] for b in order}
    nodes = list(flat(top))
    for n in nodes:
        if not n.sources and n.box is None and n.at is None:
            n.sources = [n.name] if n.name in up else []          # a bone that keeps the name it has in the script
            n.folder = not n.sources
        n.hidden = n.hidden or n.up is not None and n.up.hidden
    used = [s for n in nodes for s in n.sources]
    if wrong := [s for s in used if s not in up] + [s for s in used if used.count(s) > 1]:
        raise SystemExit(f"{model.name}: not a bone of the script, or named twice: {', '.join(wrong)}")
    if lost := [b for b in order if b not in used and holds[b]]:
        raise SystemExit(f"{model.name}: these bones have cubes and no place in the tree: {', '.join(lost)}")
    names = [n.name for n in nodes]
    if double := {n for n in names if names.count(n) > 1}:
        raise SystemExit(f"{model.name}: two bones are called {', '.join(sorted(double))}")

    rest = Pose(model, order, up, {}, 0)
    clips = [(clip, tracks_of(model, clip)) for clip in model.anims]
    moved = {b for _, tr in clips for b, chans in tr.items() for keys in chans.values() if any(np.abs(k[1] - keys[0][1]).max() > 1e-6 for k in keys) or np.abs(keys[0][1] - (0, 0, 0)).max() > 1e-6}

    # ---------------------------------------------------------- the bones at rest
    made, turned = {}, {}
    for n in nodes:
        base = n.up and made[n.up.name]
        R0, o0 = turned[n.up.name] if n.up else (np.eye(3), np.zeros(3))
        if n.sources:
            b = model.bones[n.sources[0]]
            R, o = rest.R[n.sources[0]], rest.o[n.sources[0]]
        else:
            spot = n.at or ((0, n.box[2] if len(n.box) > 2 else n.box[1] * .85, 0) if n.box else o0)
            b = dict(name=n.name, origin=list(spot), rotation=[0, 0, 0], uuid=model.id(), export=True, mirror_uv=False, isOpen=True, locked=False, visibility=True, autouv=0, color=0, children=[])
            R, o = R0, np.array(spot, float)                          # it stands straight in the bone that carries it
        turned[n.name] = R, o
        place = (np.array(base["origin"], float) if base else np.zeros(3)) + R0.T @ (o - o0)
        g = dict(b, name=n.name, origin=[round(float(v), 4) + 0.0 for v in place], rotation=[round(float(v), 3) + 0.0 for v in angles(R0.T @ R, b["rotation"])], children=[], isOpen=n.up is None)
        if n.hidden:
            g["visibility"] = False
        made[n.name] = g
        if n.box:
            wide, high = n.box[:2]
            x, y, z = place if n.at else (0, high / 2, 0)
            cube = dict(name="hitbox", box_uv=False, rescale=False, locked=False, light_emission=0, render_order="default", allow_mirror_modeling=True, autouv=0, color=0, type="cube", uuid=model.id(),
                        **{"from": [x - wide / 2, y - high / 2, z - wide / 2], "to": [x + wide / 2, y + high / 2, z + wide / 2]}, origin=[x, y, z], rotation=[0, 0, 0], faces={f: {"uv": [0, 0, 0, 0], "texture": None} for f in ("north", "east", "south", "west", "up", "down")})
            model.cubes.append(cube)
            g["children"].append(cube["uuid"])
        for s in n.sources:
            turn, way = R.T @ rest.R[s], R.T @ (rest.o[s] - o)
            old = np.array(model.bones[s]["origin"], float)
            for uid in holds[s]:
                c = cubes[uid]
                move = place + way - old
                straight = np.abs(turn - np.eye(3)).max() < 1e-4
                if not straight:
                    a = angles(turn)
                    axis = [i for i in range(3) if abs(a[i]) > .01]
                    if len(axis) != 1 or any(abs(v) > .01 for i, v in enumerate(c["rotation"]) if i != axis[0]) or (any(c["rotation"]) and not np.allclose(c["origin"], old)):
                        raise SystemExit(f"{model.name}: {s} is turned on more than one axis against {n.sources[0]}, its cubes cannot go there")
                    c["rotation"] = [round(v + a[i], 3) if i == axis[0] else 0 for i, v in enumerate(c["rotation"])]
                    c["origin"] = list(old)
                for key in ("from", "to", "origin"):
                    c[key] = [round(float(v + q), 4) + 0.0 for v, q in zip(c[key], move)]
                if n.hidden:
                    c["visibility"] = False
                g["children"].append(uid)
        if n.up:
            made[n.up.name]["children"].append(g)

    # ---------------------------------------------------------- the clips
    def same_way(n):
        """True if the bone still hangs on the bone it was made for, with nothing in between that moves or is turned."""
        now = n.up
        while now and not now.sources:
            now = now.up
        old = up[n.sources[0]]
        goal = now.sources[0] if now else None
        while old != goal:
            if old is None or old in moved or any(model.bones[old]["rotation"]):
                return False
            old = up[old]
        return True

    direct = {n.name: same_way(n) for n in nodes if n.sources}
    lengths, final = {}, []
    waits = {*restless, *(n.name for n in nodes if n.hidden)}
    for clip, tracks in clips:
        length = clip["length"]
        count = max(1, round(length * FPS))
        ts = np.arange(count + 1) * length / count
        poses = [Pose(model, order, up, tracks, t) for t in ts]
        out = {}
        for n in nodes:
            if not n.sources:
                continue
            main = n.sources[0]
            for s in n.sources[1:]:
                if s in n.loose:
                    continue
                way, turn = rest.R[main].T @ (rest.o[s] - rest.o[main]), rest.R[main].T @ rest.R[s]
                for p, t in zip(poses, ts):
                    if min(p.size[main].max(), p.size[s].max()) < .01:
                        continue
                    if np.abs(p.R[main].T @ (p.o[s] - p.o[main]) - way).max() > .3 or np.abs(p.R[main].T @ p.R[s] - turn).max() > .03 or np.abs(p.size[main] - p.size[s]).max() > .05:
                        raise SystemExit(f"{model.name} {clip['name']}: {s} moves against {main} at {t:.2f} s; write ~{s} if that may go")
            own = tracks.get(main, {})
            if direct[n.name]:
                if own:
                    out[n.name] = {ch: list(keys) for ch, keys in own.items()}
                continue
            parent = n.up
            while parent and not parent.sources:
                parent = parent.up
            chans, sizes, above = {}, [own["scale"]] if "scale" in own else [], up[main]
            while above is not None and above not in used:                       # a bone that is left out hands its size down
                if "scale" in tracks.get(above, {}):
                    if np.abs(rest.o[above] - rest.o[main]).max() > 12:
                        raise SystemExit(f"{model.name} {clip['name']}: {above} changes its size, so it needs a place in the tree")
                    sizes.append(tracks[above]["scale"])
                above = up[above]
            if len(sizes) == 1:
                chans["scale"] = list(sizes[0])
            elif sizes:
                whole = np.array([np.prod([value(q, t, (1, 1, 1)) for q in sizes], axis=0) for t in ts])
                chans["scale"] = [(float(ts[i]), whole[i], "linear") for i in thin(ts, whole, TOL["scale"])]
            before, turns, places = np.array(made[n.name]["rotation"], float), [], []
            home = np.array(made[n.name]["origin"], float) - (np.array(made[parent.name]["origin"], float) if parent else 0)
            for p in poses:
                R0, o0 = (p.R[parent.sources[0]], p.o[parent.sources[0]]) if parent else (np.eye(3), np.zeros(3))
                before = angles(R0.T @ p.R[main], before)
                turns.append(before - made[n.name]["rotation"])
                places.append(R0.T @ (p.o[main] - o0) - home)
            for ch, vs in (("rotation", np.array(turns)), ("position", np.array(places))):
                if np.abs(vs).max() > TOL[ch] / 3:
                    chans[ch] = [(float(ts[i]), vs[i], "linear") for i in thin(ts, vs, TOL[ch])]
            if chans:
                out[n.name] = chans
        for n in nodes:
            if n.hidden and clip["name"] in ("idle", "walk", "spawn"):
                out.pop(n.name, None)
            elif n.hidden and clip["name"] in second and not (n.up and n.up.hidden):
                out.setdefault(n.name, {}).setdefault("scale", [(0.0, np.ones(3), "linear")])
        fold(top, out)
        end = length
        if trim and clip["loop"] != "loop":
            lying = .8 if clip["name"] == "death" else 0              # a body stays for a moment before the server takes it away
            end = min(length, math.ceil((last_move(out, waits) + lying) * FPS - 1e-6) / FPS)
            if end < length:
                for chans in out.values():
                    for ch, keys in chans.items():
                        chans[ch] = [k for k in keys if k[0] < end - 1e-6] + ([(end, value(keys, end, (0, 0, 0)), "linear")] if keys[-1][0] >= end - 1e-6 else [])
        name = clip["name"]
        lengths[name] = round(end, 2)
        final.append((clip, name, round(end, 4), out))

    model.roots[:] = [made[n.name] for n in top]
    model.bones.clear()
    model.bones.update(made)
    for i, n in enumerate(nodes):
        made[n.name]["color"] = color(n)
    model.anims.clear()
    for clip, name, end, out in final:
        Model.clip(model, name, end, clip["loop"], {b: {ch: [(t, tuple(float(x) for x in v), how) for t, v, how in keys] for ch, keys in chans.items()} for b, chans in out.items()})
        # a bone that this clip leaves alone goes on with the loop below, also in ModelEngine and BetterModel
        model.anims[-1]["override"] = clip["loop"] != "loop"
    for c, name in zip(model.cubes, plain_cubes([c["name"] for c in model.cubes], names, ("hitbox",))):
        c["name"] = name
    return lengths


def color(n):
    """Blockbench shows the colour of a group beside its name: one for the box, one for the effects, one for parts that wait."""
    if n.box or n.at:
        return 2
    if n.hidden:
        return 5
    while n.up:
        n = n.up
    return 3 if n.folder else 0


def gone(chans):
    return bool(chans) and "scale" in chans and all(k[1].max() < .004 for k in chans["scale"])


def fold(nodes, out):
    """In a folder of effects one key at the folder is enough when a clip uses nothing in it."""
    def rest_of(n, effects):
        parts = [rest_of(c, effects) for c in n.children]
        if effects and n.folder and n.children and all(parts):
            for c in n.children:
                out.pop(c.name, None)
            out[n.name] = {"scale": [(0.0, np.zeros(3), "linear")]}
            return True
        if n.folder:
            if effects and n.children:                       # the loop below may have it at 0
                out[n.name] = {"scale": [(0.0, np.ones(3), "linear")]}
            return False
        if gone(out.get(n.name)):
            for c in flat(n.children):
                out.pop(c.name, None)
            out[n.name] = {"scale": [(0.0, np.zeros(3), "linear")]}
            return True
        return False
    for n in nodes:
        rest_of(n, n.folder)
    for chans in out.values():
        for ch, keys in chans.items():
            if all(np.abs(k[1] - keys[0][1]).max() < 1e-4 for k in keys):
                chans[ch] = [(0.0, keys[0][1], "linear")]


def last_move(out, restless):
    """The time after which nothing moves that can be seen."""
    last = 0.0
    for b, chans in out.items():
        if b in restless:
            continue
        size = chans.get("scale")
        for ch, keys in chans.items():
            for k, after in zip(reversed(keys[:-1]), reversed(keys[1:])):
                if np.abs(k[1] - keys[-1][1]).max() > STILL[ch] and not (ch != "scale" and size and value(size, after[0], (1, 1, 1)).max() < .01 and value(size, k[0], (1, 1, 1)).max() < .01):
                    # the moment on the way to the last key at which the rest is too little to see
                    far = np.abs(k[1] - after[1]).max()
                    left = np.abs(after[1] - keys[-1][1]).max()
                    share = 1.0 if left > STILL[ch] or far < 1e-9 or k[2] == "step" else max(0.0, 1 - STILL[ch] / far)
                    last = max(last, k[0] + (after[0] - k[0]) * share)
                    break
    return last


def finish(data, lengths, change="", word="", show=(), hide=()):
    """What the tree and the clips decide, written into the boss file: lengths, and which parts belong to the second form."""
    for one in data["skills"]:
        one["length"] = lengths[one["clip"]]
        if late := [q["at"] for q in one["hits"] if q["at"] > one["length"]]:
            raise SystemExit(f"{data['id']} {one['id']}: the clip ends at {one['length']} s, before the hit at {late[0]} s")
    skills = data.pop("skills")
    if change:
        data.update({"phase2_clip": change, "phase2_clips": word, "phase2_show": list(show), "phase2_hide": list(hide)})
    data["skills"] = skills
    return data

"""Helpers shared by boss_modern.py and boss_beast.py: mirrored cubes, texture pages, paint, and a small motion engine.

Motion is written as pose keys in absolute joint angles. The engine samples them on game ticks, solves
legs and arms by two-bone IK, lets loose parts (tail, ears, chains, cloth) swing on springs, and then
writes only the keys that matter, relative to the rest pose of each bone.
"""
from __future__ import annotations

import base64
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp  # noqa: E402,F401
from rig import arrange, finish  # noqa: E402,F401

TICK = 0.05
PAGE = 256


# ------------------------------------------------------------------ model
def swap_side(name):
    return name[:-2] + "_l" if name.endswith("_r") else name[:-2] + "_r" if name.endswith("_l") else name


class Craft(Model):
    """Model with mirrored pairs and as many 256x256 pages as the paint needs."""

    def __init__(s, name, density=2):
        super().__init__(name, density)
        s.pivot, s.parent, s.stance = {}, {}, {}

    def bone(s, name, origin, parent=None, rot=(0, 0, 0)):
        s.pivot[name], s.parent[name], s.stance[name] = np.array(origin, float), parent, tuple(rot)
        return super().bone(name, origin, parent, rot)

    def pair(s, name, origin, parent=None, rot=(0, 0, 0)):
        """name must end in _r (+X, the creature's right when it faces north is +X)."""
        s.bone(name, origin, parent, rot)
        x, y, z = origin
        up = swap_side(parent) if parent else None
        s.bone(swap_side(name), (-x, y, z), up, (rot[0], -rot[1], -rot[2]))

    def cube(s, bone, name, lo, hi, paint, rot=None, origin=None, glow=False, skip=(), both=False):
        """both=True adds the mirror image on the other side; it reuses the same texels."""
        super().cube(bone, name, lo, hi, paint, rot, origin, glow, skip)
        made = s.cubes[-1]
        made["light_emission"] = 15 if glow else 0
        if not both:
            return
        twin = json.loads(json.dumps(made))
        twin["uuid"] = s.id()
        a, b = made["from"], made["to"]
        twin["from"], twin["to"] = [-b[0], a[1], a[2]], [-a[0], b[1], b[2]]
        twin["origin"][0] *= -1
        twin["rotation"][1] *= -1
        twin["rotation"][2] *= -1
        made["twin"], twin["twin_of"] = twin["uuid"], made["uuid"]
        s.cubes.append(twin)
        s.bones[swap_side(bone)]["children"].append(twin["uuid"])

    def _pages(s, layer):
        unique = {}
        for img, face in s.tiles:
            if face["texture"] == layer:
                unique.setdefault((img.shape, img.tobytes()), (img, []))[1].append(face)
        pages = []
        for img, faces in sorted(unique.values(), key=lambda t: (-t[0].shape[0], -t[0].shape[1])):
            tall, wide = img.shape[:2]
            spot = None
            for page in pages:
                for shelf in page["shelves"]:
                    if shelf[1] >= tall and shelf[2] + wide <= PAGE:
                        spot = (page, shelf)
                        break
                if not spot and page["y"] + tall <= PAGE:
                    shelf = [page["y"], tall, 0]
                    page["shelves"].append(shelf)
                    page["y"] += tall
                    spot = (page, shelf)
                if spot:
                    break
            if not spot:
                page = dict(sheet=np.zeros((PAGE, PAGE, 4), np.uint8), shelves=[[0, tall, 0]], y=tall, faces=[])
                pages.append(page)
                spot = (page, page["shelves"][0])
            page, shelf = spot
            page["sheet"][shelf[0]:shelf[0] + tall, shelf[2]:shelf[2] + wide] = img
            for face in faces:
                face["uv"] = [shelf[2], shelf[0], shelf[2] + wide, shelf[0] + tall]
                page["faces"].append(face)
            shelf[2] += wide
        return pages

    def save(s, path, extra=None):
        textures, number = [], 0
        layers = [s._pages(0), s._pages(1)]
        for layer, pages in enumerate(layers):
            for count, page in enumerate(pages, 1):
                tall = next(n for n in (32, 64, 128, 256) if page["y"] <= n)
                sheet = page["sheet"][:tall]
                buf = io.BytesIO()
                Image.fromarray(sheet).save(buf, "PNG", optimize=True)
                for face in page["faces"]:
                    face["texture"] = number
                textures.append(dict(
                    path="", name=f"{s.name}{'_glow' * layer}{count if count > 1 else ''}{'_e' * layer}.png", folder="", namespace="", id=str(number), width=PAGE, height=tall,
                    uv_width=PAGE, uv_height=tall, particle=False, layers_enabled=False, render_mode="emissive" if layer else "default",
                    render_sides="auto", frame_time=1, visible=True, internal=True, saved=True, uuid=s.id(),
                    source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()))
                number += 1
        by_id = {c["uuid"]: c for c in s.cubes}
        for c in s.cubes:                       # twins read the same texels, mirrored left to right
            if "twin_of" in c:
                made = by_id[c.pop("twin_of")]
                made.pop("twin", None)
                for f, g in (("north", "north"), ("south", "south"), ("up", "up"), ("down", "down"), ("east", "west"), ("west", "east")):
                    face = made["faces"][g]
                    u = face["uv"]
                    c["faces"][f] = dict(uv=[u[2], u[1], u[0], u[3]], texture=face["texture"])
        for clip in s.anims:                    # half the size without fields that Blockbench fills in by itself
            for part in clip["animators"].values():
                for key in part["keyframes"]:
                    key.pop("uuid", None)
                    key.pop("color", None)
        doc = dict(meta=dict(format_version="4.10", model_format="free", box_uv=False), name=s.name, model_identifier="",
                   visible_box=[6, 6, 2], resolution=dict(width=PAGE, height=PAGE), elements=s.cubes, outliner=s.roots,
                   textures=textures, animations=s.anims, **(extra or {}))
        Path(path).write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
        print(path, f"{len(s.cubes)} cubes, {len(s.bones)} bones, textures", [(t["name"], t["height"]) for t in textures],
              f"{Path(path).stat().st_size // 1024} KB, clips", [a["name"] for a in s.anims])


# ------------------------------------------------------------------ rotation maths (matrix = Rz Ry Rx, as Blockbench)
def mat(e):
    x, y, z = (math.radians(a) for a in e)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array([[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
                     [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
                     [-sy, cy * sx, cy * cx]])


def euler(m, near=(0, 0, 0)):
    """Euler angles of m, picking the solution closest to `near` so that tracks stay continuous."""
    y = math.asin(max(-1, min(1, -m[2, 0])))
    if abs(m[2, 0]) < 0.99999:
        x, z = math.atan2(m[2, 1], m[2, 2]), math.atan2(m[1, 0], m[0, 0])
    else:
        x, z = math.atan2(-m[1, 2], m[1, 1]), 0.0
    options = []
    for a in ((x, y, z), (x + math.pi, math.pi - y, z + math.pi)):
        d = [math.degrees(v) for v in a]
        options.append([v - 360 * round((v - n) / 360) for v, n in zip(d, near)])
    return min(options, key=lambda o: sum((v - n) ** 2 for v, n in zip(o, near)))


def flip(pose):
    """Mirror image of a pose: left and right swap, sideways angles change sign."""
    out = {}
    for c, v in pose.items():
        bone, _, kind = c.partition("@")
        if bone.endswith("_at"):
            name, v = swap_side(bone[:-3]) + "_at", (-v[0], v[1], v[2])
        else:
            name = swap_side(bone)
            if kind == "":
                v = (v[0], -v[1], -v[2])
            elif kind == "p":
                v = (-v[0], v[1], v[2])
        out[name + ("@" + kind if kind else "")] = v
    return out


def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def turn_between(a, b):
    """Smallest rotation matrix that takes direction a to direction b."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -0.9999:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


# ------------------------------------------------------------------ easing
def _back(x, s=1.7):
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


EASE = {
    "lin": lambda x: x,
    "io": lambda x: x * x * (3 - 2 * x),
    "io5": lambda x: x ** 3 * (x * (x * 6 - 15) + 10),
    "in": lambda x: x * x,
    "in3": lambda x: x ** 3,
    "out": lambda x: 1 - (1 - x) ** 2,
    "out3": lambda x: 1 - (1 - x) ** 3,
    "back": _back,
    "hold": lambda x: 0.0 if x < 1 else 1.0,
}


class Spring:
    """A loose part: `axis` is the direction from its pivot to its tip in its own space."""

    def __init__(s, bone, axis, length, stiff=60.0, damp=7.0, limit=45.0, gravity=0.0):
        s.bone, s.axis, s.length, s.stiff, s.damp, s.limit, s.gravity = bone, unit(np.array(axis, float)), length, stiff, damp, limit, gravity


class Limb:
    """Two-bone chain modelled straight down; `goal` is the channel with the wrist or ankle position in model space.

    `bend` is where the knee or elbow points. front=True for knees (that side is the front of the leg), False for elbows.
    With space="chest" the goal and the bend move with that bone; "<goal>@grip" (0..1) moves the hand to
    "<goal>@spot", a point given from the pivot of the bone in `Motion.grip`; "<goal>@fix" moves it to "<goal>@pos" in model space.
    """

    def __init__(s, goal, upper, lower, end, bend, front=True, space=None):
        s.goal, s.upper, s.lower, s.end, s.bend, s.front = goal, upper, lower, end, np.array(bend, float), front
        s.space = space


class Motion:
    """Turns pose keys into clips.

    A pose is a dict. "bone": (rx, ry, rz) absolute angles; "bone@p": offset; "bone@s": scale;
    "<goal>": wrist or ankle position; "<end bone>": with IK, the world angles of the hand or foot.
    Channels keep their last value until the next key that names them.
    """

    def __init__(s, model, limbs=(), springs=(), hidden=(), aims=None, floors=(), world=(), grip=None, late=None, tips=None, low=0.0):
        """aims = {bone: axis}: channel "bone@aim" (x, y, z) turns that axis at a point by "bone@aimw" (0..1).
        "bone@at", "bone@turn" and "bone@free" (0..1) place a bone in model space, for thrown and dropped parts.
        floors = [(upper arm, forearm, [bones that may touch the floor])]: the arm is lifted when one of them would sink."""
        s.aims = {b: np.array(a, float) for b, a in (aims or {}).items()}
        s.world, s.grip = set(world), grip          # world = bones whose angles are given in model space
        s.floors = {f[0]: f for f in floors}
        s.tips, s.low = tips or {}, low             # tips = {held bone: points that stay above the floor}; low = lowest wrist height
        s.m, s.limbs, s.springs, s.hidden = model, {l.goal: l for l in limbs}, list(springs), list(hidden)
        s.order = list(model.bones)
        if late:                                    # this arm waits until the bone it grips has been placed
            tail = {late}
            for b in s.order:
                if model.parent[b] in tail:
                    tail.add(b)
            s.order = [b for b in s.order if b not in tail] + [b for b in s.order if b in tail]
        s.base, s.box = {}, {}

    def settle(s, pose):
        """Makes `pose` the rest pose of the model, so that it stands right without a clip."""
        s.base = {**pose}
        got = s.clip("_rest", TICK, [], keep=False)
        for b, chans in got.items():
            turn = tuple(round(a + q, 3) for a, q in zip(chans["rotation"][0][1], s.m.stance[b]))
            s.m.stance[b] = turn
            s.m.bones[b]["rotation"] = list(turn)

    def _default(s, channel):
        if channel in s.base:
            return s.base[channel](0.0) if callable(s.base[channel]) else s.base[channel]
        if channel.endswith("@s"):
            return (0, 0, 0) if channel[:-2] in s.hidden else (1, 1, 1)
        if "@" in channel:
            return (0, 0, 0)
        return s.m.stance[channel]

    def clip(s, name, length, keys, loop="once", layer=None, always=None, warm=3, tol=0.5, loose=1.0, keep=True):
        """keys = [(time, pose, ease)]; layer(t, get) returns additive channel offsets; always = pose fixed for the whole clip."""
        steps = round(length / TICK)
        curves = {c: v for c, v in {**s.base, **(always or {})}.items() if callable(v)}
        tracks = {c: [(0.0, triple(v), "lin")] for c, v in {**s.base, **(always or {})}.items() if not callable(v)}
        for t, pose, *ease in keys:
            for c, v in pose.items():
                v = triple(v)
                line = tracks.setdefault(c, [(0.0, triple(s._default(c)), "lin")])
                if t <= line[0][0] + 1e-9 and len(line) == 1:
                    line[0] = (0.0, v, "lin")
                else:
                    line.append((t, v, ease[0] if ease else "io"))
        for line in tracks.values():
            line.sort(key=lambda key: key[0])
        for b in s.hidden:
            tracks.setdefault(b + "@s", [(0.0, triple(s._default(b + "@s")), "lin")])

        def value(c, t):
            if c in curves:
                return np.array(triple(curves[c](t)))
            line = tracks.get(c)
            if not line:
                return np.array(s._default(c), float)
            if t >= line[-1][0]:
                return np.array(line[-1][1])
            i = next(k for k, x in enumerate(line) if x[0] > t)
            if i == 0:
                return np.array(line[0][1])
            (t0, a, _), (t1, b, e) = line[i - 1], line[i]
            return np.array(a) + (np.array(b) - np.array(a)) * EASE[e]((t - t0) / (t1 - t0))

        closed = loop == "loop"
        rounds = warm if closed else 1
        out = {b: {"rotation": [], "position": [], "scale": []} for b in s.order}
        near = {b: s.m.stance[b] for b in s.order}
        state = {}
        ik = {}
        for limb in s.limbs.values():
            ik[limb.upper] = ("upper", limb)
            ik[limb.lower] = ("lower", limb)
            ik[limb.end] = ("end", limb)
        springs = {}
        for sp in s.springs:
            springs[sp.bone] = sp
        for r in range(rounds):
            for i in range(steps + 1):
                if closed and r < rounds - 1 and i == steps:
                    break
                t = i * TICK
                extra = {c: np.array(v, float) for c, v in (layer(t) if layer else {}).items()}
                get = lambda c: value(c, t) + extra.get(c, 0)
                world, place, solved, held = {}, {}, {}, {}
                last = r == rounds - 1
                for b in s.order:
                    up = s.m.parent[b]
                    pr, pp = (world[up], place[up]) if up else (np.eye(3), np.zeros(3))
                    off = s.m.pivot[b] - (s.m.pivot[up] if up else 0)
                    move, size = get(b + "@p"), get(b + "@s")
                    # The scale of a parent moves its children too, but the rig only scales leaf parts.
                    here = pp + pr @ (off + move)
                    if b in ik and (ik[b][1].goal in tracks or ik[b][1].goal in curves) and (ik[b][0] != "end" or b in tracks or b in curves):
                        kind, limb = ik[b]
                        if kind == "upper":
                            goal, bend = get(limb.goal), limb.bend
                            if limb.space:
                                goal = place[limb.space] + world[limb.space] @ (goal - s.m.pivot[limb.space])
                                bend = world[limb.space] @ bend
                            hold = float(get(limb.goal + "@grip")[0]) if limb.goal + "@grip" in tracks else 0
                            fix = float(get(limb.goal + "@fix")[0]) if limb.goal + "@fix" in tracks else 0
                            if fix > 0:
                                goal = goal + (get(limb.goal + "@pos") - goal) * fix
                            if hold > 0:
                                goal = goal + (place[s.grip] + world[s.grip] @ get(limb.goal + "@spot") - goal) * hold
                            if limb.space:
                                goal[1] = max(goal[1], s.low)
                            solved[limb.goal] = s._solve(limb, here, goal, bend)
                        rot = solved[limb.goal][0] if kind == "upper" else solved[limb.goal][1] if kind == "lower" else mat(get(b))
                        local = pr.T @ rot
                        ang = euler(local, near[b])
                    elif b in s.world:
                        turn = mat(get(b))
                        for _ in range(2):
                            for tip in s.tips.get(b, ()):
                                arm = turn @ np.array(tip, float)
                                lift = -2 - here[1]
                                if arm[1] < lift and tip[1] < 0 and turn[1, 1] > .6:
                                    # the butt of an upright pole stands on the floor: the pole slides up through the hand
                                    slide = turn[:, 1] * min(24, (lift - arm[1]) / turn[1, 1])
                                    here, move = here + slide, move + pr.T @ slide
                                elif arm[1] < lift:
                                    flat = math.hypot(arm[0], arm[2])
                                    reach = math.sqrt(max(arm @ arm - lift * lift, 0)) / max(flat, 1e-6)
                                    turn = turn_between(arm, np.array([arm[0] * reach, lift, arm[2] * reach])) @ turn
                        local = pr.T @ turn
                        ang = euler(local, near[b])
                    elif b in held:
                        local = pr.T @ held.pop(b)
                        ang = euler(local, near[b])
                    else:
                        lifted = s._lift(b, pr, here, get) if b in s.floors else None
                        if lifted:
                            local, held[s.floors[b][1]] = pr.T @ lifted[0], lifted[1]
                        else:
                            local = s._joint(b, pr, here, get)
                        ang = euler(local, near[b]) if lifted or b in s.aims else list(get(b))
                    if b + "@free" in tracks and (pull := float(get(b + "@free")[0])) > 0:
                        spot = here + (get(b + "@at") - here) * pull
                        move = pr.T @ (spot - pp) - off
                        here = spot
                        local = pr.T @ mat(get(b + "@turn")) if pull > .5 else local
                        ang = euler(local, near[b])
                    if b in springs:
                        sp = springs[b]
                        want = unit(pr @ local @ sp.axis)
                        target = here + want * sp.length
                        pos, vel = state.get(b, (target.copy(), np.zeros(3)))
                        for _ in range(4):
                            dt = TICK / 4
                            acc = (target - pos) * sp.stiff - vel * sp.damp + np.array([0, -sp.gravity, 0])
                            vel = vel + acc * dt
                            pos = pos + vel * dt
                        state[b] = (pos, vel)
                        have = unit(pos - here)
                        angle = math.degrees(math.acos(max(-1, min(1, float(want @ have)))))
                        limit = sp.limit
                        if angle > 1e-3:
                            k = min(1.0, limit * math.tanh(angle / limit) / angle) * loose
                            have = unit(want + (have - want) * k)
                        sink = (0.8 - here[1]) / sp.length
                        if have[1] < sink and sink < 0:      # tails and cloth lie down instead of going through the floor
                            side = np.array([have[0], 0, have[2]])
                            side = unit(side) if np.linalg.norm(side) > .05 else unit(pr @ np.array([0, 0, -1.0 if sp.axis[2] <= 0 else 1.0]) * [1, 0, 1])
                            have = side * math.sqrt(max(0, 1 - sink * sink)) + np.array([0, sink, 0])
                            angle = 1
                        if angle > 1e-3:
                            local = pr.T @ turn_between(want, have) @ pr @ local
                            ang = euler(local, near[b])
                    near[b] = ang
                    world[b], place[b] = pr @ mat(ang), here
                    if last:
                        rest = s.m.stance[b]
                        out[b]["rotation"].append((t, tuple(a - q for a, q in zip(ang, rest))))
                        out[b]["position"].append((t, tuple(move)))
                        out[b]["scale"].append((t, tuple(np.maximum(size, 0))))
        if not keep:
            return out
        final = {}
        for b, chans in out.items():
            slim = {}
            for ch, keys_ in chans.items():
                if closed:
                    keys_ = close_loop(keys_)
                eps = {"rotation": tol, "position": 0.05, "scale": 0.02}[ch]
                neutral = 1 if ch == "scale" else 0
                if all(abs(v - neutral) < eps / 4 for _, k in keys_ for v in k):
                    continue
                slim[ch] = [(t, v, "linear") for t, v in thin(keys_, eps)]
            if slim:
                final[b] = slim
        s.m.clip(name, length, loop, final)
        return out

    def _corners(s, bone):
        """Corners of the bone's cubes, relative to its pivot."""
        if bone not in s.box:
            ids, out = set(c for c in s.m.bones[bone]["children"] if isinstance(c, str)), []
            for c in s.m.cubes:
                if c["uuid"] in ids and c["light_emission"] == 0:
                    f, t, o, turn = np.array(c["from"], float), np.array(c["to"], float), np.array(c["origin"], float), mat(c["rotation"])
                    for k in range(8):
                        out.append(turn @ (np.array([(f, t)[k >> n & 1][n] for n in range(3)]) - o) + o - s.m.pivot[bone])
            s.box[bone] = np.array(out)
        return s.box[bone]

    def _joint(s, b, pr, here, get):
        """Local rotation of a bone without IK or springs."""
        local = mat(get(b))
        if b in s.aims and (pull := float(get(b + "@aimw")[0])) > 0:
            now = pr @ local @ s.aims[b]
            goal = unit(unit(now) * (1 - pull) + unit(get(b + "@aim") - here) * pull)
            local = pr.T @ turn_between(now, goal) @ pr @ local
        return local

    def _lift(s, upper, pr, here, get):
        """World rotations of upper arm and forearm that keep the hand above the floor, or None."""
        _, lower, touch = s.floors[upper]
        a = s.m.pivot[lower] - s.m.pivot[upper]
        ru = pr @ s._joint(upper, pr, here, get)
        rl = ru @ s._joint(lower, ru, here + ru @ a, get)
        end = touch[-1]
        c = s.m.pivot[end] - s.m.pivot[lower]
        l1, l2, moved = np.linalg.norm(a), np.linalg.norm(c), False
        for _ in range(8):
            elbow = here + ru @ a
            low = 0.0
            for b in touch:
                rb, pb = rl, elbow
                if b != lower:
                    pb = elbow + rl @ (s.m.pivot[b] - s.m.pivot[lower] + get(b + "@p"))
                    rb = rl @ s._joint(b, rl, pb, get)
                low = min(low, float((rb @ s._corners(b).T)[1].min() + pb[1]))
            if low > -0.15:
                break
            moved = True
            wrist = elbow + rl @ c
            goal = wrist + np.array([0, -low * 1.05, 0])
            line = goal - here
            d = float(np.clip(np.linalg.norm(line), abs(l1 - l2) + .05, (l1 + l2) * .998))
            to = unit(line)
            out = elbow - here
            side = out - to * float(out @ to)
            side = unit(side) if np.linalg.norm(side) > .3 else unit(np.array([0, 0, 1.0]) - to * to[2])
            k = math.acos(max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
            joint = here + to * (l1 * math.cos(k)) + side * (l1 * math.sin(k))
            ru = turn_between(ru @ a, joint - here) @ ru
            rl = turn_between(rl @ c, here + to * d - joint) @ rl
        return (ru, rl) if moved else None

    def _solve(s, limb, hip, goal, bend):
        l1 = np.linalg.norm(s.m.pivot[limb.lower] - s.m.pivot[limb.upper])
        l2 = np.linalg.norm(s.m.pivot[limb.end] - s.m.pivot[limb.lower])
        line = goal - hip
        d = float(np.clip(np.linalg.norm(line), abs(l1 - l2) + 0.05, (l1 + l2) * 0.998))
        to = unit(line)
        side = unit(bend - to * float(bend @ to))
        a = math.acos(max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
        knee = hip + to * (l1 * math.cos(a)) + side * (l1 * math.sin(a))
        ankle = hip + to * d
        side = side if limb.front else -side
        return s._aim(unit(knee - hip), side), s._aim(unit(ankle - knee), side)

    @staticmethod
    def _aim(down, bend):
        """Rotation whose local -Y points along `down` and whose local -Z looks towards `bend`."""
        y = -down
        x = unit(np.cross(y, -unit(bend - down * float(bend @ down))))
        z = np.cross(x, y)
        return np.column_stack([x, y, z])


def triple(v):
    return tuple(float(a) for a in (v if hasattr(v, "__len__") else (v, v, v)))


def ankle(pitch, toe, heel, height):
    """Ankle height that keeps a foot on the floor while it is pitched. toe, heel = distance from the ankle to each end."""
    a = math.radians(pitch)
    return height * math.cos(a) + max(-math.sin(a) * toe, math.sin(a) * heel, 0)


def close_loop(keys):
    """Spreads what is left of the loop error over the clip so that the last key equals the first."""
    first, last, n = np.array(keys[0][1]), np.array(keys[-1][1]), len(keys) - 1
    gap = first - last
    return [(t, tuple(np.array(v) + gap * (i / n) ** 2)) for i, (t, v) in enumerate(keys)]


def thin(keys, eps):
    """Drops keys that a straight line between their neighbours already gives (Douglas-Peucker)."""
    keep = {0, len(keys) - 1}
    stack = [(0, len(keys) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        t0, v0, t1, v1 = keys[a][0], np.array(keys[a][1]), keys[b][0], np.array(keys[b][1])
        worst, at = 0.0, None
        for i in range(a + 1, b):
            k = (keys[i][0] - t0) / (t1 - t0)
            e = float(np.max(np.abs(np.array(keys[i][1]) - v0 - (v1 - v0) * k)))
            if e > worst:
                worst, at = e, i
        if worst > eps:
            keep.add(at)
            stack += [(a, at), (at, b)]
    return [keys[i] for i in sorted(keep)]


def fight(name, *made):
    """The boss file is written by hand; what the tree and the clips decide is brought up to date. made: see rig.finish."""
    path = HERE.parents[1] / "showcase" / "bosses" / "data" / f"{name}.json"
    path.write_text(json.dumps(finish(json.loads(path.read_text(encoding="utf-8")), *made), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

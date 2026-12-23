"""Shared craft for the three bosses: mirrored cubes, a fixed 256x256 sheet per layer, limb IK, springs, clip baking.

Layout space: every limb is laid out straight and unrotated, then posed by the rest rotation of its bone.
Clips are written as sparse keys plus waves, sampled at 20 fps, given spring lag on tails and cloth and
foot locking on legs, and reduced to the few linear keys that still describe the motion.
"""
import base64
import io
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from bbmodel_writer import CLEAR, Model, h, pick, ramp  # noqa: E402,F401
from rig import arrange, finish  # noqa: E402,F401

FLAT = os.environ.get("BOSS_FLAT")           # one flat colour, to judge the silhouette
FPS = 20
sin, cos, pi = math.sin, math.cos, math.pi


# ------------------------------------------------------------------ rotation maths (order ZYX, like Blockbench)
def mat(r):
    x, y, z = (math.radians(a) for a in r)
    cx, sx, cy, sy, cz, sz = cos(x), sin(x), cos(y), sin(y), cos(z), sin(z)
    return np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz],
                     [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz],
                     [-sy, sx * cy, cx * cy]])


def euler(m):
    y = math.asin(max(-1.0, min(1.0, -m[2, 0])))
    if abs(m[2, 0]) > 0.99999:
        return np.array([0.0, math.degrees(y), math.degrees(math.atan2(-m[0, 1], m[1, 1]))])
    return np.degrees([math.atan2(m[2, 1], m[2, 2]), y, math.atan2(m[1, 0], m[0, 0])])


def near(e, ref):
    """The same rotation written with angles closest to ref, so keys never spin the long way round."""
    best = None
    for c in (e, np.array([e[0] + 180, 180 - e[1], e[2] + 180])):
        c = c - 360 * np.round((c - ref) / 360)
        if best is None or np.abs(c - ref).sum() < np.abs(best - ref).sum():
            best = c
    return best


def rotvec(m):
    a = math.acos(max(-1.0, min(1.0, (np.trace(m) - 1) / 2)))
    if a < 1e-5:
        return np.zeros(3)
    return np.degrees(a) / (2 * sin(a)) * np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])


EASE = {
    "lin": lambda k: k, "io": lambda k: k * k * (3 - 2 * k), "in": lambda k: k ** 2.4, "out": lambda k: 1 - (1 - k) ** 2.4,
    "hit": lambda k: k ** 4, "snap": lambda k: 1 - (1 - k) ** 5,
    "back": lambda k: 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2, "hold": lambda k: 0.0 if k < 1 else 1.0,
}


def track(keys, t):
    """keys = [(time, value[, ease into this key])]"""
    if t <= keys[0][0]:
        return np.array(keys[0][1], float)
    for a, b in zip(keys, keys[1:]):
        if t < b[0]:
            k = EASE[b[2] if len(b) > 2 else "io"]((t - a[0]) / (b[0] - a[0]))
            return np.array(a[1], float) * (1 - k) + np.array(b[1], float) * k
    return np.array(keys[-1][1], float)


def reduce_keys(ts, vs, tol):
    keep, stack = {0, len(ts) - 1}, [(0, len(ts) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        k = (ts[a + 1:b] - ts[a]) / (ts[b] - ts[a])
        err = np.abs(vs[a + 1:b] - (vs[a] + (vs[b] - vs[a]) * k[:, None])).max(1)
        i = int(err.argmax())
        if err[i] > tol:
            keep.add(a + 1 + i)
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return sorted(keep)


class Boss(Model):
    def __init__(s, name):
        super().__init__(name, density=1)
        s.par, s.piv, s.rest, s.order = {}, {}, {}, []
        s.boxes, s.legs, s.chains = [], {}, []
        s.fx, s.armour = [], []                  # armour = parts that the second form has lost
        s.shift = (0, 0, 0)                      # moves everything built from now on; paint still sees the drawn position
        s.report, s.flipped, s.resting, s.hanging, s.aims, s.lifted = [], set(), [], {}, [], {}

    # -------------------------------------------------------------- building
    def bone(s, name, origin, parent=None, rot=(0, 0, 0), world=None):
        """world = rest orientation in world space; it is turned into the local rotation."""
        origin = [a + b for a, b in zip(origin, s.shift)]
        s.par[name], s.piv[name] = parent, np.array(origin, float)
        if world is not None:
            rot = euler((s.fk({})[parent][0].T if parent else np.eye(3)) @ mat(world))
        super().bone(name, origin, parent)
        s.order.append(name)
        s.set_rest(name, rot)
        if name.startswith("fx_"):
            s.fx.append(name)
        return name

    def set_rest(s, name, rot):
        s.rest[name] = np.array(rot, float)
        s.bones[name]["rotation"] = [round(float(a), 3) for a in rot]

    def cube(s, bone, name, lo, hi, paint, rot=None, origin=None, glow=False, skip=(), mirror=None):
        """mirror = (bone, name): adds the same cube reflected over X with the same texture rectangle."""
        if any(s.shift):
            off, drawn = s.shift, paint
            lo, hi = [a + b for a, b in zip(lo, off)], [a + b for a, b in zip(hi, off)]
            origin = origin and [a + b for a, b in zip(origin, off)]

            def paint(f, p, *rest):
                return drawn(f, [a - b for a, b in zip(p, off)], *rest)
        if FLAT:
            old = paint
            paint = (lambda *a: CLEAR if old(*a)[3] == 0 else (70, 78, 100, 255))
        first = len(s.tiles)
        super().cube(bone, name, lo, hi, paint, rot, origin, glow, skip)
        s.boxes.append((bone, lo, hi, rot, s.cubes[-1]["origin"]))
        faces = s.cubes[-1]["faces"]
        if not mirror:
            return
        made = {id(f): img for img, f in s.tiles[first:]}
        lo2, hi2 = (-hi[0], *lo[1:]), (-lo[0], *hi[1:])
        o = s.cubes[-1]["origin"]
        rot2 = (rot[0], rot[1] if rot[0] == "x" else -rot[1]) if rot else None
        mark = len(s.tiles)
        super().cube(mirror[0], mirror[1], lo2, hi2, lambda *a: CLEAR, rot2, (-o[0], *o[1:]), glow, skip)
        del s.tiles[mark:]
        for name2, face in s.cubes[-1]["faces"].items():
            source = faces[{"east": "west", "west": "east"}.get(name2, name2)]
            if source["texture"] is not None:
                face["texture"] = source["texture"]
                s.tiles.append((made[id(source)], face))
                s.flipped.add(id(face))
            else:
                face.update(texture=None, uv=[0, 0, 0, 0])
        s.boxes.append((mirror[0], lo2, hi2, rot2, (-o[0], *o[1:])))

    def pair(s, bone, name, lo, hi, paint, **k):
        """Bone name with {} for the side: builds the right cube (+X, the model faces -Z) and its reflection."""
        s.cube(bone.format("r"), name + "_r", lo, hi, paint, mirror=(bone.format("l"), name + "_l"), **k)

    def pack(s, layer):
        """One 256x256 sheet per layer; equal and mirrored tiles share a rectangle."""
        unique = {}
        for img, face in s.tiles:
            if face["texture"] != layer:
                continue
            flip = id(face) in s.flipped
            if (img == img[0, 0]).all():
                img = img[:1, :1]                              # a plain face needs one texel
            a, b = img.tobytes(), img[:, ::-1].tobytes()
            if b < a:
                img, a, flip = img[:, ::-1], b, not flip
            unique.setdefault((img.shape, a), (img, []))[1].append((face, flip))
        tiles = sorted(unique.values(), key=lambda t: (-t[0].shape[0], -t[0].shape[1]))
        W = H = 256
        sheet, shelves, y = np.zeros((H, W, 4), np.uint8), [], 0
        for img, faces in tiles:
            hh, w = img.shape[:2]
            fit = [q for q in shelves if q[1] >= hh and q[2] + w <= W]
            if fit:
                sh = min(fit, key=lambda q: q[1] - hh)
            else:
                sh = [y, hh, 0]
                shelves.append(sh)
                y += hh
                if y > H:
                    raise SystemExit(f"layer {layer} does not fit 256x256: {sum(i.shape[0] * i.shape[1] for i, _ in tiles)} texels")
            sheet[sh[0]:sh[0] + hh, sh[2]:sh[2] + w] = img
            for face, flip in faces:
                u = (sh[2] + w, sh[2]) if flip else (sh[2], sh[2] + w)
                face["uv"] = [u[0], sh[0], u[1], sh[0] + hh]
            sh[2] += w
        s.report.append(f"layer {layer}: {y}/256 rows")
        return sheet

    # -------------------------------------------------------------- kinematics
    def fk(s, pose, only=None):
        """pose {bone: rotation delta} and {bone + '@': position} -> {bone: (R, world pivot)}"""
        out = {}
        for b in s.order:
            if only is not None and b not in only:
                continue
            p = s.par[b]
            R, o = out[p] if p else (np.eye(3), np.zeros(3))
            off = s.piv[b] - (s.piv[p] if p else 0) + np.array(pose.get(b + "@", 0.0))
            out[b] = (R @ mat(s.rest[b] + np.array(pose.get(b, 0.0))), o + R @ off)
        return out

    def leg(s, name, thigh, shin, foot, toe=None, target=(0, 0, 0), pitch=0.0, yaw=0.0, pole=(0, 0, -1)):
        """Registers a leg laid out straight down and poses it so that the sole pivot rests on target."""
        s.legs[name] = dict(thigh=thigh, shin=shin, foot=foot, toe=toe, target=np.array(target, float), pitch=pitch, yaw=yaw, pole=np.array(pole, float))
        up = set()
        for b in (thigh, shin, foot, toe):
            while b:
                up.add(b)
                b = s.par[b]
        s.legs[name]["need"] = up
        d = s.solve(name, {}, np.zeros(5))
        for b, e in d.items():
            s.set_rest(b, s.rest[b] + e)

    def solve(s, name, pose, extra, before=None):
        """extra = target offset x, y, z, foot pitch, foot yaw. Returns rotation deltas for the leg bones."""
        L = s.legs[name]
        th, sh, ft, toe = L["thigh"], L["shin"], L["foot"], L["toe"]
        W = s.fk(pose, L["need"])
        Rp, hip = W[s.par[th]][0], W[th][1]
        ground, o = W["mover"]                    # leaps and spins of the whole body carry the feet
        F = ground @ mat((L["pitch"] + extra[3], L["yaw"] + extra[4], 0))
        T = ground @ (L["target"] + extra[:3] - s.piv["mover"]) + o
        if toe:
            T = T - F @ (s.piv[toe] - s.piv[ft])
        a, b = np.linalg.norm(s.piv[sh] - s.piv[th]), np.linalg.norm(s.piv[ft] - s.piv[sh])
        d = T - hip
        dist = max(abs(a - b) + 0.5, min(a + b - 0.05, np.linalg.norm(d)))
        n = d / np.linalg.norm(d)
        x = (a * a - b * b + dist * dist) / (2 * dist)
        yk = math.sqrt(max(0, a * a - x * x))
        pole = ground @ mat((0, L["yaw"] * 0.7, 0)) @ L["pole"]
        side = np.cross(-n, -pole)
        side /= np.linalg.norm(side)
        knee = hip + n * x + np.cross(side, -n) * -yk
        ankle = hip + n * dist

        def basis(v):
            yy = -v / np.linalg.norm(v)
            zz = np.cross(side, yy)
            return np.stack([side, yy, zz / np.linalg.norm(zz)], 1)
        A, B = basis(knee - hip), basis(ankle - knee)
        out, prev = {}, before or {}
        chain = [(th, Rp.T @ A), (sh, A.T @ B), (ft, B.T @ F)]
        if toe:
            chain.append((toe, F.T @ ground @ mat((0, L["yaw"] + extra[4], 0))))
        for bone, m in chain:
            out[bone] = near(euler(m), s.rest[bone] + prev.get(bone, 0)) - s.rest[bone]
        return out

    # -------------------------------------------------------------- clips
    def chain(s, names, gain=0.6, freq=2.2, damp=0.35, push=1.2, soft=1.35):
        """Bones that lag behind their parent and overshoot. Later links are softer. push reacts to travel."""
        s.chains.append((names, gain, freq, damp, push, soft))

    def clip(s, name, length, loop, keys=None, waves=None, feet=None, phase=1, tol=0.8, springs=1.0, world=None):
        """keys {bone or bone@ or bone%: [(t, value[, ease])]}: rotation, @ position, % scale. waves {same: f(t)}.
        feet {leg: [(t, (x, y, z, pitch, yaw)[, ease])]} or a function of t.
        phase 2 = a clip that only the second form uses: what it has lost has the size 0. Parts that it has gained are
        not keyed here; they are marked with ? in the tree (rig.py) and a server shows them.
        world {bone: [(t, (x, y, z, rx, ry, rz, hold)[, ease])]}: offset and turn in world space from the rest pose, for parts
        that fall or orbit freely; hold 0 = the part still follows its parent, 1 = it is free. With only (rx, ry, rz, hold)
        the part stays in place on its parent and just its direction is given in world space (a held weapon)."""
        keys, waves, feet = keys or {}, waves or {}, feet or {}
        count = round(length * FPS)
        ts = np.arange(count + 1) * length / count
        names = sorted(set(keys) | set(waves))
        for n in names:
            if n.rstrip("@%") not in s.bones:
                raise SystemExit(f"{s.name} {name}: no bone {n}")

        def authored(t):
            t = t % length if loop == "loop" and t != length else t
            out = {}
            for n in names:
                v = np.ones(3) if n.endswith("%") else np.zeros(3)
                if n in keys:
                    v = track(keys[n], t)
                if n in waves:
                    v = v + np.array(waves[n](t), float)
                out[n] = v
            return out
        poses = [authored(t) for t in ts]
        s.lag(poses, length / count, loop == "loop", springs)
        before = {}
        for k, t in enumerate(ts):
            for leg in s.legs:
                spec = feet.get(leg)
                if spec == "free":
                    continue
                extra = np.zeros(5) if spec is None else np.array(spec(t), float) if callable(spec) else track(spec, t)
                before[leg] = s.solve(leg, poses[k], extra, before.get(leg))
                for b, e in before[leg].items():
                    poses[k][b] = e + (poses[k].get(b, 0) if b in names else 0)
        s.free(poses, ts, world or {})
        s.swing(poses, length / count, loop == "loop", ts, world or {})
        s.drape(poses)
        for b, parts in s.lifted.items():
            for p in poses:
                W = s.fk(p)
                low = min(c[1] for q in parts for c in s.corners(q, W))
                if low < 0:                                    # slides up through the hand instead of sinking in
                    p[b + "@"] = p.get(b + "@", np.zeros(3)) + W[s.par[b]][0].T @ np.array([0, -low, 0])
        if loop == "loop":
            last, poses[-1] = poses[-1], dict(poses[0])
            for n, v in last.items():                          # a full turn ends at 360, not back at 0
                if n[-1] not in "@%" and np.abs(v - poses[0][n]).max() > 1 and np.allclose((v - poses[0][n]) % 360, 0, atol=1e-6):
                    poses[-1][n] = v
        s.aim(poses)
        s.floor(name, poses, ts)
        out = {}
        for n in sorted(set().union(*poses)):
            bone, ch = n.rstrip("@%"), {"@": "position", "%": "scale"}.get(n[-1], "rotation")
            v = np.array([p.get(n, np.zeros(3)) for p in poses])
            if np.abs(v - (1 if ch == "scale" else 0)).max() < 1e-3:
                continue
            i = reduce_keys(ts, v, {"position": 0.2, "scale": 0.02, "rotation": tol}[ch])
            out.setdefault(bone, {})[ch] = [(ts[j], tuple(float(a) for a in v[j]), "linear") for j in i]
        for b in s.fx + (s.armour if phase == 2 else []):
            if "scale" not in out.get(b, {}):
                out.setdefault(b, {})["scale"] = [(0, (0, 0, 0), "linear"), (length, (0, 0, 0), "linear")]
        super().clip(name, length, loop, out)

    def lag(s, poses, dt, loop, amount):
        if not s.chains or not amount:
            return
        worlds = [s.fk(p) for p in poses]
        for names, gain, freq, damp, push, soft in s.chains:
            base = s.par[names[0]]
            R0, o0 = s.fk({})[base]
            tip = s.piv[names[0]] - s.piv[base]
            D = []
            for w in worlds:
                R, o = w[base]
                o = o + R @ tip
                move = (o - o0 - R0 @ tip) * push
                back = R0 @ (s.piv[names[-1]] - s.piv[names[0]] + np.array([0, 1e-3, 0]))
                # Travel drags the chain: turn about the axis across the chain and the move.
                D.append(rotvec(R @ R0.T) + np.cross(back / np.linalg.norm(back), -move) * -1)
            D = np.array(D)
            for i, b in enumerate(names):
                x, v, w0 = D[0].copy(), np.zeros(3), 2 * pi * freq / soft ** (i * 3 / len(names))
                S = np.zeros_like(D)
                for turn in range(3 if loop else 1):
                    for k in range(len(D)):
                        for _ in range(4):
                            v += (w0 * w0 * (D[k] - x) - 2 * damp * w0 * v) * dt / 4
                            x += v * dt / 4
                        S[k] = x
                off = np.clip((S - D) * gain * amount / len(names) * (0.6 + 0.8 * i / len(names)), -34, 34)
                if not loop:
                    fade = np.clip((len(D) - 1 - np.arange(len(D))) * dt / 0.3, 0, 1)
                    off *= fade[:, None]
                local = s.fk({})[s.par[b]][0]
                for k, p in enumerate(poses):
                    p[b] = p.get(b, np.zeros(3)) + local.T @ off[k]

    def free(s, poses, ts, world):
        home = s.fk({})
        for b, keys in world.items():
            par = s.par[b]
            for p, t in zip(poses, ts):
                k = np.array(keys(t), float) if callable(keys) else track(keys, t)
                if k[-1] <= 0:
                    continue
                R, o = s.fk(p)[par]
                if len(k) == 4:
                    ref = s.rest[b] + np.array(p.get(b, np.zeros(3)))
                    a = near(euler(R.T @ mat(k[:3]) @ home[b][0]), ref) - s.rest[b]
                    p[b] = p.get(b, np.zeros(3)) * (1 - k[3]) + a * k[3]
                    continue
                pos = R.T @ (home[b][1] + k[:3] - o) - (s.piv[b] - s.piv[par])
                ref = s.rest[b] + np.array(p.get(b, np.zeros(3)))
                rot = near(euler(R.T @ mat(k[3:6]) @ home[b][0]), ref) - s.rest[b]
                p[b] = p.get(b, np.zeros(3)) * (1 - k[6]) + rot * k[6]
                p[b + "@"] = p.get(b + "@", np.zeros(3)) * (1 - k[6]) + pos * k[6]

    def aim(s, poses):
        """aims (upper, lower): the upper bone, laid out along -Y, always points at the pivot of the lower one."""
        home = s.fk({})
        for up, low in s.aims:
            want0 = home[low][1] - home[up][1]
            for p in poses:
                W = s.fk(p)
                a, b = want0 / np.linalg.norm(want0), W[low][1] - W[up][1]
                b = b / np.linalg.norm(b)
                R = s.fk({**p, up: np.zeros(3)})[up][0] @ home[up][0].T
                a = R @ a
                v, c = np.cross(a, b), float(a @ b)
                K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
                turn = np.eye(3) + K + K @ K / max(0.05, 1 + c)
                above = W[s.par[up]][0]
                ref = s.rest[up] + np.array(p.get(up, np.zeros(3)))
                p[up] = near(euler(above.T @ turn @ R @ home[up][0]), ref) - s.rest[up]

    def swing(s, poses, dt, loop, ts, world):
        """Chains and bells: they always hang towards the ground and swing when their hook is moved. hanging {bone: length}"""
        for b, size in s.hanging.items():
            par = s.par[b]
            W = [s.fk(p) for p in poses]
            at = np.array([w[b][1] for w in W])
            n = len(at)
            vel = np.gradient(at, dt, axis=0)
            if loop:
                vel[0] = vel[-1] = (at[1] - at[-2]) / (2 * dt)
            acc = np.clip(np.gradient(vel, dt, axis=0), -900, 900)
            w2, a, v = 340 / size, np.zeros(2), np.zeros(2)
            for _ in range(3 if loop else 1):
                for k in range(n):
                    push = np.array([acc[k][2], -acc[k][0]]) / size
                    for _ in range(4):
                        v += (-w2 * a - 0.5 * math.sqrt(w2) * v + push) * dt / 4
                        a = np.clip(a + v * dt / 4, -1.0, 1.0)
                    R = W[k][par][0]
                    yaw = math.degrees(math.atan2(R[0, 2], R[2, 2]))
                    want = mat((math.degrees(a[0]), 0, math.degrees(a[1]))) @ mat((0, yaw, 0))
                    ref = s.rest[b] + np.array(poses[k].get(b, np.zeros(3)))
                    if b in world and track(world[b], ts[k])[-1] > 0:
                        continue                               # let go of: free() already placed it
                    poses[k][b] = near(euler(R.T @ want), ref) - s.rest[b]

    def corners(s, bone, W, planes=False):
        R, w = W[bone]
        for b, lo, hi, rot, o in s.boxes:
            if b != bone or (not planes and min(abs(q - a) for a, q in zip(lo, hi)) < 1e-6):
                continue
            q = mat([rot[1] if rot and rot[0] == a else 0 for a in "xyz"])
            for c in range(8):
                p = np.array([(lo, hi)[c >> i & 1][i] for i in range(3)], float)
                yield R @ (q @ (p - o) + o - s.piv[bone]) + w

    def drape(s, poses):
        """Lifts tail, neck and wing bones that would dip under the ground, so they lie on it instead."""
        for b in s.resting:
            need, up = set(), b
            while up:
                need.add(up)
                up = s.par[up]
            for p in poses:
                for _ in range(3):
                    W = s.fk(p, need)
                    low = min(s.corners(b, W, b in s.hanging), key=lambda q: q[1], default=None)
                    if low is None or low[1] > -0.25:
                        break
                    arm = low - W[b][1]
                    flat = math.hypot(arm[0], arm[2])
                    if flat < 1:
                        break
                    turn = math.degrees(min(0.7, -low[1] / flat))
                    axis = np.cross([arm[0], 0, arm[2]], [0, 1, 0]) / flat
                    c = math.radians(turn)
                    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
                    lift = np.eye(3) + sin(c) * K + (1 - cos(c)) * K @ K
                    above = W[s.par[b]][0]
                    now = s.rest[b] + np.array(p.get(b, np.zeros(3)))
                    p[b] = near(euler(above.T @ lift @ above @ mat(now)), now) - s.rest[b]

    def floor(s, name, poses, ts):
        """Notes the lowest solid point of the clip; anything under the ground is a defect."""
        low = (0, "", 0)
        for k in range(0, len(poses), 3):
            W = s.fk(poses[k])
            for bone, lo, hi, rot, o in s.boxes:
                if bone in s.fx or (s.par[bone] in s.fx) or bone.startswith("fx") or np.abs(poses[k].get(bone + "%", np.ones(3))).max() < 0.05:
                    continue
                R, w = W[bone]
                q = mat([rot[1] if rot and rot[0] == a else 0 for a in "xyz"])
                for c in range(8):
                    p = np.array([(lo, hi)[c >> i & 1][i] for i in range(3)], float)
                    p = q @ (p - o) + o
                    y = (R @ (p - s.piv[bone]) + w)[1]
                    if y < low[0]:
                        low = (y, bone, ts[k])
        s.report.append(f"{name}: lowest {low[0]:.1f} {low[1]} at {low[2]:.2f}")

    def save(s, path, extra=None):
        super().save(path, extra)
        solid = len(s.cubes)
        print(f"  {solid} cubes, {len(s.bones)} bones, {len(s.anims)} clips, {Path(path).stat().st_size // 1024} KB")
        for line in s.report:
            print("  " + line)


# ------------------------------------------------------------------ helpers for clips
def sway(amp, period, delay=0.0, harmonic=1):
    """Sine that closes on the period; delay is a fraction of the cycle."""
    return lambda t: tuple(a * sin(2 * pi * (harmonic * t / period - delay)) for a in amp)


def whip(names, amp, period, delay=0.08, start=0.0, grow=1.15, harmonic=1):
    return {b: sway(tuple(a * grow ** i for a in amp), period, start + delay * i, harmonic) for i, b in enumerate(names)}


def add(*waves):
    return lambda t: tuple(map(sum, zip(*(w(t) for w in waves))))


def both(keys):
    """Expands bone names holding {} to both sides; the left side mirrors rotation Y, Z and position X."""
    out = {}
    for n, k in keys.items():
        if "{}" not in n:
            out[n] = k
            continue
        out[n.format("r")] = k
        sign = (-1, 1, 1) if n.endswith("@") else (1, 1, 1) if n.endswith("%") else (1, -1, -1)
        if callable(k):
            out[n.format("l")] = lambda t, k=k: tuple(a * g for a, g in zip(k(t), sign))
        elif isinstance(k[0], (int, float)):                   # one value of a pose
            out[n.format("l")] = tuple(a * g for a, g in zip(k, sign))
        else:
            out[n.format("l")] = [(q[0], tuple(a * g for a, g in zip(q[1], sign)), *q[2:]) for q in k]
    return out


def show(start, end, grow=0.15, fade=0.25, size=1.0, burst=1.0):
    """Scale keys for an effect bone: pop in, live, vanish. burst is the size at the end of its life."""
    v = lambda a: a if isinstance(a, tuple) else (a, a, a)  # noqa: E731
    z = (0, 0, 0)
    keys = [(0, z)] if start > 0 else []
    return keys + [(start, z, "hold"), (start + grow, v(size), "out"), (end - fade, v(burst if isinstance(burst, tuple) else size if burst == 1.0 else burst), "lin"), (end, z, "in")]


def stride(length, reach, lift, phase, stance=0.58, curl=28, width=0.0):
    """Foot path of a walk on the spot: steady slide back on the ground, quick lifted swing forward."""
    def path(t):
        k = (t / length + phase) % 1
        if k < stance:
            q = k / stance
            return (0, 0, reach * (2 * q - 1), -curl * 0.6 * max(0, (q - 0.75) / 0.25), 0)
        q = (k - stance) / (1 - stance)
        e = q * q * (3 - 2 * q)
        return (width * sin(pi * q), lift * sin(pi * q) ** 0.8, reach * (1 - 2 * e), -curl * (0.6 * (1 - q) + 0.8 * sin(pi * q) * (1 - q)), 0)
    return path


def mc_speed(reach, stance_time, scale):
    """movement_speed attribute of a mob whose ground speed equals the slide of the planted foot."""
    return round(math.sqrt(2 * reach / stance_time * scale / 16 / 20 * 0.454), 3)


def merge(*maps):
    out = {}
    for one in maps:
        for k, v in one.items():
            out[k] = add(out[k], v) if k in out and callable(v) else v
    return out


def blob(seed, x, y, size=5):
    """Smooth 0..1 noise with patches about `size` texels wide. Thresholds of it give clusters, not grain."""
    x, y = x / size, y / size
    i, j = math.floor(x), math.floor(y)
    a, b = x - i, y - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    n = lambda q, w: h(seed, q, w)  # noqa: E731
    return (n(i, j) * (1 - a) + n(i + 1, j) * a) * (1 - b) + (n(i, j + 1) * (1 - a) + n(i + 1, j + 1) * a) * b


def timeline(*poses):
    """(time, ease, {bone: value}) entries -> tracks. A bone keeps its curve where a pose does not name it; it starts at 0 (scale at 1)."""
    out = {}
    for t, e, pose in poses:
        for b, v in pose.items():
            out.setdefault(b, []).append((t, v, e))
    for b, k in out.items():
        k.sort(key=lambda q: q[0])
        if k[0][0] > 0:
            k.insert(0, (0, (1, 1, 1) if b.endswith("%") else (0, 0, 0), "io"))
    return out


def hit(at, shape, damage, effect, particle, sound, push=0.5, lift=0.0, **size):
    """One hit of a skill in the sidecar file; size = radius, width, length, angle as the shape needs."""
    return {"at": at, "shape": shape, **size, "damage": damage, "push": push, "lift": lift, "effect": effect, "particle": particle, "sound": sound}


def skill(name, en, vi, was, cooldown, reach, phase, hits, charge=None):
    """was = id in earlier versions, still understood by /boss skill. charge = (bone, particle): light that gathers there before the first hit."""
    out = {"id": name, "was": was, "name": {"en": en, "vi": vi}, "clip": name, "length": 0, "cooldown": cooldown, "range": list(reach), "phase": phase}
    if charge:
        out["charge"] = {"from": charge[0], "particle": charge[1]}
    return {**out, "hits": hits}


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

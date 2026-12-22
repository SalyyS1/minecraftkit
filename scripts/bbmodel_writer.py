"""Write animated .bbmodel files (Blockbench "free" format 4.10) from Python.

    m = Model("lamp")                          # units: 16 = one block; front faces north (-Z)
    m.bone("body", (0, 0, 0))                  # name, pivot, parent=None, rot=(0, 0, 0)
    m.cube("body", "post", (-1, 0, -1), (1, 9, 1), paint)          # bone, name, from, to, paint
    m.cube("body", "fire", (-2, 9, 0), (2, 14, 0), flame, glow=True)
    m.clip("idle", 2, "loop", {"body": {"rotation": wave(2, (0, 6, 0))}})
    m.save("lamp.bbmodel")

`paint(face, p, u, v, w, h)` returns an RGBA tuple for one texel. `p` is the texel's model
position before the cube's rotation, `u, v` its column and row, `w, h` the face size in texels.
Return CLEAR to cut a hole. A cube with one zero dimension is a cutout plane.

Clips use plain geometry space: rotation is right-handed degrees added to the bone's rest
rotation, position is an offset in units. The writer applies the sign flips of format 4.10.
A camera for the web viewer is two bones: `camera` (eye) and `camera_target` (look-at point).
"""
from __future__ import annotations

import base64, io, json, math, uuid

import numpy as np
from PIL import Image

NS = uuid.UUID("7c1f7a52-0f7e-4a57-9d3c-0d4f3b0f2b11")

def h(*k):
    """Stable 0..1 hash."""
    n = 2166136261
    for v in k:
        for b in str(v).encode() + b"|":
            n = ((n ^ b) * 16777619) & 0xFFFFFFFF
    n ^= n >> 15; n = (n * 0x2C1B3C6D) & 0xFFFFFFFF; n ^= n >> 12
    n = (n * 0x297A2D39) & 0xFFFFFFFF; n ^= n >> 15
    return n / 0xFFFFFFFF

def ramp(*hexes):
    return [tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + (255,) for s in hexes]

def pick(r, i):
    return r[max(0, min(len(r) - 1, int(math.floor(i + 0.5))))]

CLEAR = (0, 0, 0, 0)
# face -> (width axis, height axis, u sign, v sign); matches Blockbench face orientation
FACES = {"north": (0, 1, -1, -1), "south": (0, 1, 1, -1), "east": (2, 1, -1, -1),
         "west": (2, 1, 1, -1), "up": (0, 2, 1, 1), "down": (0, 2, 1, -1)}
NORMAL = {"north": 2, "south": 2, "east": 0, "west": 0, "up": 1, "down": 1}

class Model:
    def __init__(s, name, density=2):
        """density = texels per unit, the same for the whole model."""
        s.name, s.n, s.density = name, 0, density
        s.cubes, s.roots, s.bones, s.tiles, s.anims = [], [], {}, [], []
    def id(s):
        s.n += 1
        return str(uuid.uuid5(NS, f"{s.name}-{s.n}"))
    def bone(s, name, origin, parent=None, rot=(0, 0, 0)):
        b = dict(name=name, origin=list(origin), rotation=list(rot), uuid=s.id(), export=True,
                 mirror_uv=False, isOpen=True, locked=False, visibility=True, autouv=0, color=len(s.bones) % 8, children=[])
        s.bones[name] = b
        (s.bones[parent]["children"] if parent else s.roots).append(b)
        return name
    def cube(s, bone, name, lo, hi, paint, rot=None, origin=None, glow=False, skip=()):
        """rot = (axis, degrees). paint(face, p, u, v, w, h) -> rgba; p is the unrotated model position.
        glow=True draws at full brightness.
        Swap lo and hi to turn the cube inside out: its faces then show the inner side of a shell. skip names faces that can never be seen."""
        r = [0, 0, 0]
        if rot: r["xyz".index(rot[0])] = rot[1]
        o = list(origin) if origin else [(a + b) / 2 for a, b in zip(lo, hi)]
        c = dict(name=name, box_uv=False, rescale=False, locked=False, light_emission=0, render_order="default",
                 allow_mirror_modeling=True, autouv=0, color=0, type="cube", uuid=s.id(),
                 **{"from": list(lo), "to": list(hi)}, origin=o, rotation=r, faces={})
        size = [b - a for a, b in zip(lo, hi)]
        flat = [i for i in range(3) if abs(size[i]) < 1e-6]
        for f, (wa, ha, su, sv) in FACES.items():
            if f in skip or (flat and NORMAL[f] not in flat):
                c["faces"][f] = {"uv": [0, 0, 0, 0], "texture": None}
                continue
            w, hh = (max(1, round(abs(size[a]) * s.density)) for a in (wa, ha))
            img = np.zeros((hh, w, 4), np.uint8)
            na = NORMAL[f]
            for v in range(hh):
                for u in range(w):
                    p = [0, 0, 0]
                    fu, fv = (u + .5) / w, (v + .5) / hh
                    p[wa] = lo[wa] + size[wa] * (fu if su > 0 else 1 - fu)
                    p[ha] = lo[ha] + size[ha] * (fv if sv > 0 else 1 - fv)
                    p[na] = (hi if f in ("south", "east", "up") else lo)[na]
                    img[v, u] = paint(f, p, u, v, w, hh)
            face = {"uv": None, "texture": int(glow)}
            c["faces"][f] = face
            s.tiles.append((img, face))
        s.cubes.append(c)
        s.bones[bone]["children"].append(c["uuid"])
    def clip(s, name, length, loop, tracks):
        """tracks {bone: {channel: [(t, (x,y,z)[, interp])]}} in geometry space (right-handed, +X east)."""
        an = {}
        for b, chans in tracks.items():
            kfs = []
            for ch, keys in chans.items():
                sg = {"rotation": (-1, -1, 1), "position": (-1, 1, 1), "scale": (1, 1, 1)}[ch]
                for k in keys:
                    x = [round(a * g, 4) + 0.0 for a, g in zip(k[1], sg)]
                    kfs.append(dict(channel=ch, data_points=[dict(zip("xyz", x))], uuid=s.id(), time=round(k[0], 4),
                                    color=-1, interpolation=k[2] if len(k) > 2 else "catmullrom"))
            an[s.bones[b]["uuid"]] = dict(name=b, type="bone", keyframes=kfs)
        s.anims.append(dict(uuid=s.id(), name=name, loop=loop, override=False, length=length, snapping=20,
                            selected=False, anim_time_update="", blend_weight="", start_delay="", loop_delay="", animators=an))
    def pack(s, layer):
        # Identical tiles share one rectangle.
        unique = {}
        for img, face in s.tiles:
            if face["texture"] == layer: unique.setdefault((img.shape, img.tobytes()), (img, []))[1].append(face)
        tiles = sorted(unique.values(), key=lambda t: (-t[0].shape[0], -t[0].shape[1]))
        for W, H in ((64, 64), (128, 64), (128, 128), (256, 128), (256, 256), (512, 256), (512, 512), (1024, 512), (1024, 1024), (2048, 1024), (2048, 2048)):
            sheet, x, y, row, ok = np.zeros((H, W, 4), np.uint8), 0, 0, 0, True
            shelves = []
            for img, faces in tiles:
                hh, w = img.shape[:2]
                for sh in shelves:
                    if sh[1] >= hh and sh[2] + w <= W: break
                else:
                    if y + hh > H or w > W: ok = False; break
                    sh = [y, hh, 0]; shelves.append(sh); y += hh
                sheet[sh[0]:sh[0] + hh, sh[2]:sh[2] + w] = img
                for face in faces: face["uv"] = [sh[2], sh[0], sh[2] + w, sh[0] + hh]
                sh[2] += w
            if ok: return sheet
        raise SystemExit("atlas too big")
    def save(s, path, extra=None):
        texs = []
        for layer in range(1 + any(f["texture"] for _, f in s.tiles)):
            sheet = s.pack(layer); H, W = sheet.shape[:2]
            buf = io.BytesIO(); Image.fromarray(sheet).save(buf, "PNG", optimize=True)
            texs.append(dict(path="", name=f"{s.name}{'_e' * layer}.png", folder="", namespace="", id=str(layer), width=W, height=H,
                             uv_width=W, uv_height=H, particle=False, layers_enabled=False, render_mode="emissive" if layer else "default",
                             render_sides="auto", frame_time=1, visible=True, internal=True, saved=True, uuid=s.id(),
                             source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()))
        W, H = texs[0]["width"], texs[0]["height"]
        d = dict(meta=dict(format_version="4.10", model_format="free", box_uv=False), name=s.name, model_identifier="",
                 visible_box=[3, 3, 1], resolution=dict(width=W, height=H), elements=s.cubes, outliner=s.roots,
                 textures=texs, animations=s.anims, **(extra or {}))
        with open(path, "w", encoding="utf-8") as out: json.dump(d, out, separators=(",", ":"))
        print(path, f"{len(s.cubes)} cubes {len(s.bones)} bones atlas {W}x{H}")

def wave(length, amp, phase=0.0, base=(0, 0, 0), n=4, cycles=1):
    """Sampled sine as smooth keys; closes exactly on the loop."""
    N = n * cycles
    return [(length * i / N, tuple(b + a * math.sin(2 * math.pi * (cycles * i / N - phase)) for a, b in zip(amp, base)))
            for i in range(N + 1)]

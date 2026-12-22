"""Turn a map_builder.Map into a small coloured mesh for the browser viewer.

File layout (gzip): b"MCKM", u32 header length, JSON header, then per quad:
4 corners x 3 u16 (1/16 block), 3 u8 colour, u8 corner light (2 bits each), all quads of one layer after another.
"""

from __future__ import annotations

import gzip
import json
import re
import struct
from pathlib import Path

import numpy as np

COLORS = json.loads((Path(__file__).resolve().parents[1] / "data" / "block-colors.json").read_text(encoding="utf-8"))
# face: (axis, direction, light) ; corners listed counter-clockwise seen from outside, as unit-cube points
FACES = {"up": ((0, 1, 0), 1.0, [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)]), "down": ((0, -1, 0), 0.5, [(0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1)]),
         "north": ((0, 0, -1), 0.78, [(1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0)]), "south": ((0, 0, 1), 0.86, [(0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)]),
         "west": ((-1, 0, 0), 0.68, [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)]), "east": ((1, 0, 0), 0.72, [(1, 1, 1), (1, 0, 1), (1, 0, 0), (1, 1, 0)])}
GLOW = re.compile(r"(lantern|glowstone|shroomlight|froglight|sea_lantern|torch|campfire|candle|lava|beacon|end_rod|lamp|magma|cluster|bud$)")
WATER = {"water", "bubble_column"}


def _hex(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)


def boxes(name, props):
    """Simplified shape in 1/16 blocks: list of boxes, or "cross" for plants."""
    f, half = props.get("facing"), props.get("half")
    if name.endswith("_slab"):
        t = props.get("type")
        return [(0, 8 if t == "top" else 0, 0, 16, 8 if t == "bottom" else 16, 16)]
    if name.endswith("_stairs"):
        y = (8, 16) if half == "top" else (0, 8)
        z = (0, 8) if half == "top" else (8, 16)
        q = {"north": (0, 0, 16, 8), "south": (0, 8, 16, 16), "west": (0, 0, 8, 16), "east": (8, 0, 16, 16)}
        left = {"north": "west", "west": "south", "south": "east", "east": "north"}[f]
        right = {"north": "east", "east": "south", "south": "west", "west": "north"}[f]
        shape = props.get("shape", "straight")
        a = q[f]
        out = [(0, y[0], 0, 16, y[1], 16)]
        side = q[left if shape.endswith("left") else right]
        if shape.startswith("outer"):
            a = (max(a[0], side[0]), max(a[1], side[1]), min(a[2], side[2]), min(a[3], side[3]))
        out.append((a[0], z[0], a[1], a[2], z[1], a[3]))
        if shape.startswith("inner"):
            b = q[{"north": "south", "south": "north", "west": "east", "east": "west"}[f]]
            c = (max(b[0], side[0]), max(b[1], side[1]), min(b[2], side[2]), min(b[3], side[3]))
            out.append((c[0], z[0], c[1], c[2], z[1], c[3]))
        return out
    if name.endswith(("_fence", "_wall", "_pane", "_bars")) and "north" in props:
        t, h = ((6, 10), 16) if name.endswith("_fence") else ((4, 12), 16) if name.endswith("_wall") else ((7, 9), 16)
        r = (5, 11, 14) if name.endswith("_wall") else (7, 9, 15)
        out = [(t[0], 0, t[0], t[1], h, t[1])] if props.get("up", "true") == "true" else []
        for d, b in (("north", (r[0], 0, 0, r[1], r[2], 8)), ("south", (r[0], 0, 8, r[1], r[2], 16)), ("west", (0, 0, r[0], 8, r[2], r[1])), ("east", (8, 0, r[0], 16, r[2], r[1]))):
            if props[d] not in ("false", "none"):
                out.append(b if not name.endswith("_fence") else (b[0], 6, b[2], b[3], 9, b[5]))
                if name.endswith("_fence"):
                    out.append((b[0], 12, b[2], b[3], 15, b[5]))
        return out
    if name.endswith("_trapdoor"):
        if props.get("open") == "true":
            return [{"north": (0, 0, 13, 16, 16, 16), "south": (0, 0, 0, 16, 16, 3), "west": (13, 0, 0, 16, 16, 16), "east": (0, 0, 0, 3, 16, 16)}[f]]
        return [(0, 13, 0, 16, 16, 16) if half == "top" else (0, 0, 0, 16, 3, 16)]
    if name == "snow":
        return [(0, 0, 0, 16, 2 * int(props.get("layers", 1)), 16)]
    if name.endswith("carpet") or name in ("lily_pad", "pink_petals", "wildflowers", "leaf_litter"):
        return [(0, 0, 0, 16, 1, 16)]
    if name.endswith("lantern") and name not in ("sea_lantern", "jack_o_lantern"):
        return [(5, 1 if props.get("hanging") == "true" else 0, 5, 11, 9, 11)]
    if name.endswith(("_fence_gate",)):
        return [(0, 5, 7, 16, 15, 9) if f in ("north", "south") else (7, 5, 0, 9, 15, 16)]
    if "chain" in name or name in ("end_rod", "lightning_rod") or name.endswith("torch"):
        ax = props.get("axis", "y")
        return [(7, 0, 7, 9, 16 if not name.endswith("torch") else 10, 9) if ax == "y" else (0, 7, 7, 16, 9, 9) if ax == "x" else (7, 7, 0, 9, 9, 16)]
    if name.endswith(("button", "lever", "tripwire", "string", "rail", "redstone_wire")) or "pressure" in name:
        return [(3, 0, 3, 13, 1, 13)]
    if name.endswith("_door"):
        return [{"north": (0, 0, 13, 16, 16, 16), "south": (0, 0, 0, 16, 16, 3), "west": (13, 0, 0, 16, 16, 16), "east": (0, 0, 0, 3, 16, 16)}[f]]
    if "banner" in name or "sign" in name or name == "ladder":
        return [(2, 0, 7, 14, 14, 9)]
    if name in ("campfire", "soul_campfire"):
        return [(0, 0, 0, 16, 6, 16)]
    if "candle" in name:
        return [(6, 0, 6, 10, 6, 10)]
    if name.startswith("potted") or name == "flower_pot":
        return [(5, 0, 5, 11, 6, 11)]
    if name in ("dirt_path", "farmland"):
        return [(0, 0, 0, 16, 15, 16)]
    if name.endswith("chest") or name in ("barrel_lid", "decorated_pot"):
        return [(1, 0, 1, 15, 14, 15)]
    if name.endswith(("_head", "_skull")):
        return [(4, 0, 4, 12, 8, 12)]
    from map_builder import _PLANTS
    return "cross" if _PLANTS.search(name) and not name.endswith(("vine", "lichen")) or name in ("cobweb",) or name.endswith(("cluster", "bud")) else None


def write_preview(m, path, tint):
    from map_builder import is_full, parse
    grass, leaf, water = (_hex(tint.get(k, d)) for k, d in (("grass", "#7FB069"), ("leaf", "#5E9A4B"), ("water", "#3F76E4")))
    names = [parse(p) for p in m.palette]
    top = np.zeros((len(names), 3))
    side = np.zeros((len(names), 3))
    solid = np.zeros(len(names), bool)
    leaves = np.zeros(len(names), bool)
    glow = np.zeros(len(names), bool)
    wet = np.zeros(len(names), bool)
    for i, (n, p) in enumerate(names):
        c = np.array(COLORS.get(n, [160, 160, 160] * 2), float)
        top[i], side[i] = c[:3], c[3:]
        if n == "grass_block":
            top[i] = c[:3] / 255 * grass * 1.25
            if p.get("snowy") == "true":
                top[i] = (248, 252, 252)
        elif n in ("short_grass", "tall_grass", "fern", "large_fern", "sugar_cane", "vine", "bush"):
            top[i] = side[i] = c[:3] / 255 * grass * 1.3
        elif n in ("oak_leaves", "jungle_leaves", "acacia_leaves", "dark_oak_leaves", "mangrove_leaves", "birch_leaves", "spruce_leaves", "lily_pad"):
            own = {"birch_leaves": _hex("#80A755"), "spruce_leaves": _hex("#619961")}.get(n, leaf)
            top[i] = side[i] = c[:3] / 255 * own * 1.35
        elif n == "leaf_litter":
            top[i] = side[i] = (150, 96, 52)
        elif n in WATER:
            top[i] = side[i] = water
        solid[i] = is_full(n) and i > 0
        leaves[i] = n.endswith("_leaves")
        glow[i] = bool(GLOW.search(n))
        wet[i] = n in WATER or n in ("seagrass", "tall_seagrass", "kelp", "kelp_plant") or p.get("waterlogged") == "true"
    top, side = np.clip(top, 0, 255), np.clip(side, 0, 255)
    a = np.pad(m.a, 1)
    occ = solid[a] | leaves[a]
    layers = {"solid": [], "glow": [], "water": []}

    def shade(ys, zs, xs, face):
        """Corner light 0..3 from the three neighbours of each corner, one step out of the face."""
        (nx, ny, nz), _, corners = FACES[face]
        out = np.zeros((len(ys), 4), np.uint8)
        for k, c in enumerate(corners):
            s = [2 * v - 1 for v in c]
            axes = [i for i, v in enumerate((nx, ny, nz)) if v == 0]
            d1, d2 = [0, 0, 0], [0, 0, 0]
            d1[axes[0]], d2[axes[1]] = s[axes[0]], s[axes[1]]
            at = lambda d: occ[ys + ny + d[1], zs + nz + d[2], xs + nx + d[0]]  # noqa: E731
            e1, e2, e3 = at(d1), at(d2), at([p + q for p, q in zip(d1, d2)])
            out[:, k] = np.where(e1 & e2, 0, 3 - (e1.astype(int) + e2 + e3))
        return out

    def push(layer, corners, color, light):
        layers[layer].append((np.clip(np.round(corners), 0, 65535).astype("<u2"), np.clip(color, 0, 255).astype(np.uint8), (light[:, 0] | light[:, 1] << 2 | light[:, 2] << 4 | light[:, 3] << 6).astype(np.uint8)))

    cubes = solid | leaves
    wide = np.arange(len(names))
    for face, ((nx, ny, nz), bright, corners) in FACES.items():
        near = np.roll(a, (-ny, -nz, -nx), (0, 1, 2))
        for group, layer in ((cubes & ~glow, "solid"), (cubes & glow, "glow"), (np.isin(wide, [i for i, (n, _) in enumerate(names) if n in WATER]), "water")):
            if layer == "water":
                if face == "down":
                    continue
                mask = group[a] & ~wet[near] & ~solid[near]
            else:
                mask = group[a] & ~solid[near] & ~(leaves[a] & leaves[near])
            ys, zs, xs = np.nonzero(mask)
            if not len(ys):
                continue
            ids = a[ys, zs, xs]
            base = (top if face == "up" else side)[ids]
            if layer != "glow":
                grain = ((xs * 73856093 ^ ys * 19349663 ^ zs * 83492791) & 15) / 15
                base = base * bright * (0.94 + 0.1 * grain)[:, None]
            quad = np.array(corners, float)[None] * 16 + np.stack([xs - 1, ys - 1, zs - 1], 1)[:, None] * 16
            if layer == "water":
                quad[..., 1] -= np.where(quad[..., 1] == (ys[:, None]) * 16, 2, 0)
            push(layer, quad, base, shade(ys, zs, xs, face) if layer != "water" else np.full((len(ys), 4), 3, np.uint8))
    for i, (n, p) in enumerate(names):
        if i == 0 or cubes[i] or n in WATER:
            continue
        shape = boxes(n, p)
        ys, zs, xs = np.nonzero(m.a == i)
        if shape is None or not len(ys):
            continue
        base = np.stack([xs, ys, zs], 1)[:, None] * 16.0
        layer = "glow" if glow[i] else "solid"
        full = np.full((len(ys), 4), 3, np.uint8)
        if shape == "cross":
            tall = 12 if "half" not in p else 16
            for q in ([(2, tall, 2), (2, 0, 2), (14, 0, 14), (14, tall, 14)], [(14, tall, 2), (14, 0, 2), (2, 0, 14), (2, tall, 14)]):
                for order in (q, q[::-1]):
                    push(layer, base + np.array(order, float), np.repeat(side[i][None], len(ys), 0), full)
            continue
        for b in shape:
            for face, ((nx, ny, nz), bright, corners) in FACES.items():
                edge = b[(3 if nx > 0 else 0) + 0] if nx else b[(3 if ny > 0 else 0) + 1] if ny else b[(3 if nz > 0 else 0) + 2]
                seen = ~solid[a[ys + 1 + ny, zs + 1 + nz, xs + 1 + nx]] if edge in (0, 16) else np.ones(len(ys), bool)   # hidden against a full block
                if not seen.any():
                    continue
                quad = np.array([[b[3 * c[0]] if ax == 0 else b[1 + 3 * c[1]] if ax == 1 else b[2 + 3 * c[2]] for ax in range(3)] for c in corners], float)
                color = (top if face == "up" else side)[i] * (1 if layer == "glow" else bright)
                push(layer, base[seen] + quad, np.repeat(color[None], int(seen.sum()), 0), full[seen])
    header, blob = {"size": [m.w, m.h, m.d], "origin": [m.x0, 0, m.z0], "marks": m.marks, "layers": []}, b""
    for name, parts in layers.items():
        if parts:
            c, col, ao = (np.concatenate([q[k] for q in parts]) for k in range(3))
            header["layers"].append({"name": name, "quads": len(c)})
            blob += c.tobytes() + col.tobytes() + ao.tobytes()
    head = json.dumps(header).encode()
    head += b" " * (-(len(head) + 8) % 4)
    Path(path).write_bytes(gzip.compress(b"MCKM" + struct.pack("<I", len(head)) + head + blob, 9, mtime=0))
    return header

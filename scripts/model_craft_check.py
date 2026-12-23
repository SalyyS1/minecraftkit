"""Compare one .bbmodel with aggregate craft statistics from professional Minecraft models.

Usage: python model_craft_check.py model.bbmodel --kind weapon [--target 1.21.4] [--json]

FIX  findings break in the target runtime or read as a defect.
LOOK findings are unusual for the kind; keep them when the design needs them.
A clean report does not mean the model looks good. Render it and look at it.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

PRIORS = Path(__file__).resolve().parents[1] / "data" / "model-craft-priors.json"
KINDS = ("weapon", "furniture", "cosmetic", "pet", "mount", "boss", "npc", "dragon", "vfx")
CREATURES = {"pet", "mount", "boss", "npc", "dragon"}
MAX_BYTES = 90_000_000
# The priors describe single downloads: half of the "vfx" have under 18 cubes, half of the "npc" under 33. Finished models of this
# kit have far more: figures 110-306, furniture 112-162, a bow 190, whole kill effects with their stage 232-765, a long dragon 969.
# So a finding starts above these numbers; between the usual range and here the first line of the report names both.
MANY_CUBES = {"weapon": 200, "furniture": 200, "npc": 310, "boss": 310, "mount": 310, "dragon": 1000, "vfx": 800}
SIDES = {"n": (0, 1), "s": (0, 1), "e": (2, 1), "w": (2, 1), "u": (0, 2), "d": (0, 2)}


def number(value: Any) -> float:
    """Return a finite float; Molang and malformed values count as 0."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return 0.0
    return result if math.isfinite(result) else 0.0


def vector(value: Any) -> list[float]:
    items = list(value) if isinstance(value, (list, tuple)) else []
    return [number(item) for item in (items + [0, 0, 0])[:3]]


def read_bones(model: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Flatten the outliner; Blockbench 5 keeps bone data in a separate `groups` list."""
    groups = {g["uuid"]: g for g in model.get("groups") or [] if isinstance(g, dict) and "uuid" in g}
    bones: dict[str, dict[str, Any]] = {}
    stack = [(node, None) for node in model.get("outliner") or []]
    while stack:
        node, parent = stack.pop()
        if isinstance(node, str):
            if parent:
                bones[parent]["cubes"].append(node)
            continue
        if not isinstance(node, dict):
            continue
        data = {**groups.get(node.get("uuid"), {}), **node}
        key = data.get("uuid") or f"bone-{len(bones)}"
        bones[key] = {"name": str(data.get("name", "")), "parent": parent, "origin": vector(data.get("origin")), "cubes": []}
        stack.extend((child, key) for child in node.get("children") or [])
    return bones


def bounds(cubes: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    corners = np.array([[vector(c["from"]), vector(c["to"])] for c in cubes])
    return corners.min(axis=(0, 1)), corners.max(axis=(0, 1))


def texture_metrics(texture: dict[str, Any]) -> dict[str, float] | None:
    source = str(texture.get("source") or "")
    if not source.startswith("data:image"):
        return None
    try:
        pixels = np.asarray(Image.open(io.BytesIO(base64.b64decode(source.split(",", 1)[1]))).convert("RGBA"))
    except (ValueError, OSError, Image.DecompressionBombError):
        return None
    opaque = pixels[..., 3] > 200
    if opaque.sum() < 60:
        return None
    _, counts = np.unique(pixels[opaque][:, :3], axis=0, return_counts=True)
    share = np.cumsum(np.sort(counts)[::-1]) / counts.sum()
    luma = pixels[..., :3] @ np.array([0.2126, 0.7152, 0.0722]) / 255
    pairs = opaque[:, 1:] & opaque[:, :-1]
    steps = np.abs(np.diff(luma, axis=1))[pairs]
    return {"area": int(opaque.sum()), "colors_90": int(np.searchsorted(share, 0.9) + 1),
            "flat": float((steps < 0.004).mean()) if steps.size else 1.0}


def measure(model: dict[str, Any]) -> dict[str, Any]:
    """Return aggregate craft measurements; never geometry or pixels."""
    cubes = [e for e in model.get("elements") or [] if e.get("type", "cube") == "cube" and e.get("from") and e.get("to")]
    if not cubes:
        raise ValueError("model has no cubes (mesh-only models are not supported)")
    textures, resolution = model.get("textures") or [], model.get("resolution") or {}
    size = np.array([np.abs(np.subtract(vector(c["to"]), vector(c["from"]))) for c in cubes])
    rotated, off_grid, over_45, multi, density = 0, 0, 0, 0, []
    for cube, dims in zip(cubes, size):
        angles = [abs(a) for a in vector(cube.get("rotation")) if abs(a) > 0.01]
        rotated += bool(angles)
        multi += len(angles) > 1
        off_grid += any(abs(a / 22.5 - round(a / 22.5)) > 0.01 for a in angles)
        over_45 += any(a > 45.01 for a in angles)
        for side, face in (cube.get("faces") or {}).items():
            if not isinstance(face, dict) or face.get("texture") is None or len(face.get("uv") or []) != 4 or side[:1] not in SIDES:
                continue
            try:
                texture = textures[int(face["texture"])]
                scale = texture["width"] / (texture.get("uv_width") or resolution.get("width") or texture["width"])
            except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
                scale = 1.0
            u, v = SIDES[side[0]]
            if number(face.get("rotation")) % 180:
                u, v = v, u
            x0, y0, x1, y1 = (number(n) for n in face["uv"])
            density += [abs(d) * scale / dims[a] for a, d in ((u, x1 - x0), (v, y1 - y0)) if dims[a] >= 1 and d]
    low, high = bounds(cubes)
    result: dict[str, Any] = {
        "cubes": len(cubes), "height": float(high[1] - low[1]), "plane_share": float((size.min(1) < 0.06).mean()),
        "rotated_share": rotated / len(cubes), "off_grid": off_grid, "over_45": over_45, "multi_axis": multi,
    }
    if density:
        middle = float(np.median(density))
        result["texel_density"] = middle
        result["density_match"] = float((np.abs(np.array(density) / middle - 1) < 0.15).mean())
    painted = [m for m in map(texture_metrics, textures) if m]
    if painted:
        main = max(painted, key=lambda m: m["area"])
        result.update(colors_90=main["colors_90"], flat=main["flat"])

    by_id, bones = {c.get("uuid"): c for c in cubes}, read_bones(model)
    detached, joined, total = [], 0, 0
    for bone in bones.values():
        own = [by_id[i] for i in bone["cubes"] if i in by_id]
        parent = bones.get(bone["parent"])
        parent_cubes = [by_id[i] for i in parent["cubes"] if i in by_id] if parent else []
        if not own or "hitbox" in bone["name"].lower():
            continue
        origin, (lo, hi) = np.array(bone["origin"]), bounds(own)
        near = bool(((origin >= lo - 0.3) & (origin <= hi + 0.3)).all())
        if parent_cubes:
            plo, phi = bounds(parent_cubes)
            total += 1
            joined += bool((np.minimum(hi, phi) - np.maximum(lo, plo) > 0).all())
            near = near or bool(((origin >= plo - 0.3) & (origin <= phi + 0.3)).all())
        if not near:
            detached.append(bone["name"])
    result.update(bones=len(bones), detached_pivots=detached)
    if total:
        result["joint_overlap"] = joined / total

    clips = []
    for clip in model.get("animations") or []:
        spans, open_tracks, keys = [], 0, 0
        for animator in (clip.get("animators") or {}).values():
            tracks: dict[str, list[tuple[float, list[float]]]] = {}
            for key in animator.get("keyframes") or []:
                if key.get("channel") in {"rotation", "position", "scale"} and key.get("data_points"):
                    point = key["data_points"][0]
                    tracks.setdefault(key["channel"], []).append((number(key.get("time")), [number(point.get(a)) for a in "xyz"]))
                    keys += 1
            for track in tracks.values():
                track.sort(key=lambda item: item[0])
            # Sparks and bubbles restart on purpose: they grow, shrink or hide with scale.
            sizes = np.array([item[1] for item in tracks.get("scale", [])] or [[1.0, 1.0, 1.0]])
            respawns = bool(np.abs(sizes[0] - sizes[-1]).max() > 0.05 or sizes.min() < 0.05)
            for channel, track in tracks.items():
                values = np.array([item[1] for item in track])
                if len(track) > 1:
                    turns = np.abs(values[0] - values[-1])
                    if channel == "rotation":
                        # Rings and halos often turn by one step of their own symmetry.
                        turns = np.minimum(turns % 45, 45 - turns % 45)
                    open_tracks += not respawns and bool(turns.max() > (0.05 if channel == "scale" else 0.6))
                    if channel == "rotation" and np.ptp(values, axis=0).max() > 0.3:
                        spans.append(float(np.ptp(values, axis=0).max()))
        clips.append({"name": str(clip.get("name")), "length": number(clip.get("length")), "loop": clip.get("loop"),
                      "keys": keys, "open_tracks": open_tracks, "swing": float(np.median(spans)) if spans else 0.0})
    result["clips"] = clips
    for name, pattern in (("idle", r"idle"), ("walk", r"walk"), ("attack", r"attack|slash|swing|bite|slam")):
        match = next((c for c in clips if re.search(pattern, c["name"].lower()) and c["keys"]), None)
        if match:
            result[f"{name}_length"], result[f"{name}_swing"] = match["length"], match["swing"]
    return result


ADVICE = {
    "cubes": ("too few shapes for the kind; check the silhouette first", "more cubes than usual; move small detail into the texture"),
    "plane_share": ("no thin cutout planes; use them for fur, feathers, cloth edges, leaves, flames, hair", "mostly planes; check the side view for paper-thin parts"),
    "rotated_share": ("few rotated cubes; tapers and bevels at 22.5/45 break the stair-step look", "most cubes are rotated; keep large masses axis-aligned"),
    "density_match": ("mixed pixel sizes; give every face the same texels per unit", None),
    "colors_90": ("very few colours; add shade and highlight steps", "noise-like texture; paint 3-5 step ramps in clusters"),
    "flat": ("neighbouring pixels almost never match; group pixels into clusters", "large areas have no painting"),
    "joint_overlap": ("child parts do not enter their parent; gaps open when joints bend", None),
    "bones": ("few bones for the kind", None),
    "idle_length": ("idle loop is short and will feel nervous", "idle loop is long"),
    "idle_swing": ("idle is almost still", "idle moves a lot; it should read as rest"),
    "walk_swing": ("walk barely moves", "walk swing is extreme"),
    "attack_length": ("attack is very short; the wind-up may not read", "attack is long; check that the hit is early enough"),
    "attack_swing": ("attack moves little; push the key poses", None),
}


def version_tuple(text: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d+(\.\d+){1,2}", text):
        raise argparse.ArgumentTypeError(f"expected a version such as 1.21.4, got {text!r}")
    return tuple(int(part) for part in text.split("."))


def review(metrics: dict[str, Any], kind: str, priors: dict[str, Any], target: tuple[int, ...]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []

    def add(level: str, metric: str, message: str) -> None:
        found.append({"level": level, "metric": metric, "message": message})

    if target < (1, 21, 6) and metrics["off_grid"]:
        add("FIX", "off_grid", f"{metrics['off_grid']} cubes are off the 22.5 degree grid; before 1.21.6 put free angles on a bone")
    if target < (1, 21, 11):
        if metrics["over_45"]:
            add("FIX", "over_45", f"{metrics['over_45']} cubes rotate past 45 degrees; swap the cube's dimensions or rotate a bone")
        if metrics["multi_axis"]:
            add("FIX", "multi_axis", f"{metrics['multi_axis']} cubes rotate on several axes; before 1.21.11 split the rotation across bones")
    if metrics["detached_pivots"] and kind != "vfx":           # parts of an effect fly and orbit: there it is the normal case
        names = ", ".join(metrics["detached_pivots"][:6])
        add("LOOK", "pivot", f"pivot outside both the part and its parent: {names}; correct only for orbiting parts and effects")
    for clip in metrics["clips"]:
        if clip["loop"] == "loop" and clip["open_tracks"]:
            add("FIX", "loop", f"loop '{clip['name']}' has {clip['open_tracks']} tracks whose last key differs from the first; it will pop")
    if kind in CREATURES and "idle_length" not in metrics:
        add("FIX", "idle", "creature has no idle clip")
    for metric, (low_text, high_text) in ADVICE.items():
        band = priors["kinds"][kind].get(metric)
        value = metrics.get(metric)
        if band is None or value is None:
            continue
        if metric == "cubes" and band["p90"] < value <= MANY_CUBES.get(kind, 0):
            continue
        text = low_text if value < band["p10"] else high_text if value > band["p90"] else None
        if metric == "plane_share" and value == 0 and band["p50"] >= 0.1:
            text = low_text
        if text:
            add("LOOK", metric, f"{value:.2f} (usual {band['p10']:.2f}-{band['p90']:.2f}, middle {band['p50']:.2f}): {text}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", type=Path)
    parser.add_argument("--kind", choices=KINDS, required=True)
    parser.add_argument("--target", type=version_tuple, default=(1, 21, 4), help="oldest Minecraft version to support (default 1.21.4)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.model.stat().st_size > MAX_BYTES:
            raise ValueError("model file is larger than 90 MB")
        metrics = measure(json.loads(args.model.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, AttributeError, TypeError) as error:
        print(f"cannot read {args.model}: {error}", file=sys.stderr)
        return 2
    findings = review(metrics, args.kind, json.loads(PRIORS.read_text(encoding="utf-8")), args.target)
    if args.json:
        print(json.dumps({"kind": args.kind, "metrics": metrics, "findings": findings}, indent=2))
    else:
        usual = json.loads(PRIORS.read_text(encoding="utf-8"))["kinds"][args.kind]["cubes"]
        print(f"{args.model.name}: {metrics['cubes']} cubes (downloads of this kind {usual['p10']:.0f}-{usual['p90']:.0f}, fine up to "
              f"{max(MANY_CUBES.get(args.kind, 0), round(usual['p90']))}), {metrics['bones']} bones, {len(metrics['clips'])} clips")
        for item in findings:
            print(f"{item['level']:4} {item['metric']}: {item['message']}")
        print(f"{sum(f['level'] == 'FIX' for f in findings)} to fix, {sum(f['level'] == 'LOOK' for f in findings)} to look at. Render the model before calling it done.")
    return int(any(f["level"] == "FIX" for f in findings))


if __name__ == "__main__":
    raise SystemExit(main())

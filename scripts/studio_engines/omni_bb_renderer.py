#!/usr/bin/env python3
"""Pure-Python Blockbench (.bbmodel) and Minecraft 3D (.json) keyframe renderer.

Loads Blockbench 4.x/5.x .bbmodel rigs and standard Minecraft 3D .json item/block
models directly, evaluates hierarchical outliner bone transforms and keyframe
animations (rotation, position, scale with linear/catmullrom/step interpolation
and safe AST Molang evaluation), and rasterizes 360-degree turntables, combat
action clips, and multi-stage progression GIFs via vectorized NumPy Z-buffering.
"""

from __future__ import annotations

import argparse
import ast
import base64
from dataclasses import dataclass, field
import io
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


FACE_ORDER: Tuple[str, ...] = ("north", "south", "east", "west", "up", "down")
OPPOSITE_FACE: Dict[str, str] = {
    "north": "south",
    "south": "north",
    "east": "west",
    "west": "east",
    "up": "down",
    "down": "up",
}

SKIP_BONE_EXACT = frozenset({"hitbox", "subhitbox"})
SKIP_BONE_PREFIXES = ("hitbox", "b_", "subhitbox")

_MOLANG_QUERY_RE = re.compile(
    r"\b(?:query|q)\.(?:anim_time|life_time|time)\b", re.IGNORECASE
)
_MOLANG_MATH_RE = re.compile(r"\bMath\.", re.ASCII)


@dataclass
class TextureAsset:
    rgba: np.ndarray
    width: int
    height: int
    uv_width: float
    uv_height: float
    frame_height: int
    frame_count: int
    frametime_ticks: int = 2
    frame_order: Optional[List[int]] = None
    is_emissive: bool = False
    emissive_rgba: Optional[np.ndarray] = None
    name: str = ""

    def frame_offset(self, time_sec: float, frame_idx: Optional[int] = None) -> int:
        if self.frame_count <= 1:
            return 0
        ft = max(1, int(self.frametime_ticks))
        if frame_idx is not None:
            step = max(0, int(frame_idx)) // ft
        else:
            ticks = max(0.0, float(time_sec) * 20.0)
            step = int(ticks // ft)
        if self.frame_order:
            idx = self.frame_order[step % len(self.frame_order)] % self.frame_count
        else:
            idx = step % self.frame_count
        return idx * self.frame_height


@dataclass
class FaceSpec:
    name: str
    uv: Tuple[float, float, float, float]
    rotation: int
    texture_idx: int
    double_sided: bool = False
    alpha_cutout: bool = False


@dataclass
class CubePart:
    uuid: str
    name: str
    from_xyz: Tuple[float, float, float]
    to_xyz: Tuple[float, float, float]
    inflate: float
    origin: Tuple[float, float, float]
    rotation: Tuple[float, float, float]
    faces: List[FaceSpec]
    bone_idx: int = 0
    mc_axis: Optional[str] = None
    mc_angle: float = 0.0
    mc_rescale: bool = False


@dataclass
class BoneNode:
    uuid: str
    name: str
    origin: Tuple[float, float, float]
    rotation: Tuple[float, float, float]
    parent_idx: int = -1
    visible: bool = True


@dataclass
class KeyframeSample:
    time: float
    pre: Tuple[Any, Any, Any]
    post: Tuple[Any, Any, Any]
    interpolation: str = "linear"


@dataclass
class BoneAnimatorData:
    bone_uuid: str
    bone_name: str
    channels: Dict[str, List[KeyframeSample]] = field(default_factory=dict)
    rotation_global: bool = False


@dataclass
class AnimationClip:
    name: str
    length: float
    loop: str
    animators_by_uuid: Dict[str, BoneAnimatorData]
    animators_by_name: Dict[str, BoneAnimatorData]


@dataclass
class LoadedModel:
    name: str
    source_path: str
    is_bbmodel: bool
    resolution: Tuple[float, float]
    textures: List[TextureAsset]
    bones: List[BoneNode]
    cubes: List[CubePart]
    animations: Dict[str, AnimationClip]
    default_clip: Optional[str]
    format_version: Tuple[int, int] = (4, 10)


def _parse_format_version(raw: Any) -> Tuple[int, int]:
    """Parse Blockbench meta.format_version string or sequence into (major, minor)."""
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        try:
            return (int(raw[0]), int(raw[1]))
        except (TypeError, ValueError):
            return (4, 10)
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        major = int(raw)
        minor = int(round((float(raw) - major) * 10.0))
        return (major, max(0, minor))
    if isinstance(raw, str):
        parts = [p for p in re.split(r"[^0-9]+", raw.strip()) if p]
        if len(parts) >= 2:
            return (int(parts[0]), int(parts[1]))
        if len(parts) == 1:
            return (int(parts[0]), 0)
    return (4, 10)


def _safe_molang_eval(expr: Any, anim_time: float) -> float:
    """Safely evaluate numeric values or simple Molang expressions via AST."""
    if isinstance(expr, (int, float)):
        return float(expr)
    if not isinstance(expr, str):
        return 0.0
    s = expr.strip()
    if not s:
        return 0.0
    try:
        return float(s)
    except ValueError:
        pass

    s = _MOLANG_QUERY_RE.sub("__t__", s)
    s = _MOLANG_MATH_RE.sub("math.", s)
    s = s.replace("math.pi", "__pi__").replace("math.PI", "__pi__")
    s = s.replace(";", "")

    try:
        tree = ast.parse(s, mode="eval")
    except SyntaxError:
        return 0.0

    funcs = {
        "sin": lambda x: math.sin(math.radians(x)),
        "cos": lambda x: math.cos(math.radians(x)),
        "tan": lambda x: math.tan(math.radians(x)),
        "asin": lambda x: math.degrees(math.asin(max(-1.0, min(1.0, x)))),
        "acos": lambda x: math.degrees(math.acos(max(-1.0, min(1.0, x)))),
        "atan": lambda x: math.degrees(math.atan(x)),
        "atan2": lambda y, x: math.degrees(math.atan2(y, x)),
        "abs": abs,
        "floor": math.floor,
        "ceil": math.ceil,
        "round": round,
        "sqrt": lambda x: math.sqrt(max(0.0, x)),
        "pow": math.pow,
        "exp": math.exp,
        "ln": lambda x: math.log(max(1e-9, x)),
        "min": min,
        "max": max,
        "mod": lambda a, b: math.fmod(a, b) if abs(b) > 1e-9 else 0.0,
        "clamp": lambda v, lo, hi: max(lo, min(hi, v)),
        "lerp": lambda a, b, u: a + (b - a) * u,
        "hermite_blend": lambda u: 3.0 * u * u - 2.0 * u * u * u,
    }

    def _visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _visit(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return float(node.value)
            return 0.0
        if isinstance(node, ast.Name):
            if node.id == "__t__":
                return float(anim_time)
            if node.id == "__pi__":
                return math.pi
            return 0.0
        if isinstance(node, ast.UnaryOp):
            val = _visit(node.operand)
            if isinstance(node.op, ast.UAdd):
                return val
            if isinstance(node.op, ast.USub):
                return -val
            return 0.0
        if isinstance(node, ast.BinOp):
            lv = _visit(node.left)
            rv = _visit(node.right)
            if isinstance(node.op, ast.Add):
                return lv + rv
            if isinstance(node.op, ast.Sub):
                return lv - rv
            if isinstance(node.op, ast.Mult):
                return lv * rv
            if isinstance(node.op, ast.Div):
                return lv / rv if abs(rv) > 1e-9 else 0.0
            if isinstance(node.op, ast.Mod):
                return math.fmod(lv, rv) if abs(rv) > 1e-9 else 0.0
            if isinstance(node.op, ast.Pow):
                return math.pow(lv, rv)
            return 0.0
        if isinstance(node, ast.Call):
            fn_name = ""
            if isinstance(node.func, ast.Attribute) and isinstance(
                node.func.value, ast.Name
            ):
                if node.func.value.id.lower() == "math":
                    fn_name = node.func.attr.lower()
            elif isinstance(node.func, ast.Name):
                fn_name = node.func.id.lower()
            fn = funcs.get(fn_name)
            if fn is None:
                return 0.0
            args = [_visit(arg) for arg in node.args]
            try:
                return float(fn(*args))
            except Exception:
                return 0.0
        return 0.0

    try:
        res = _visit(tree)
        return res if math.isfinite(res) else 0.0
    except Exception:
        return 0.0


def _eval_vec3(vec: Tuple[Any, Any, Any], anim_time: float) -> np.ndarray:
    return np.array(
        [
            _safe_molang_eval(vec[0], anim_time),
            _safe_molang_eval(vec[1], anim_time),
            _safe_molang_eval(vec[2], anim_time),
        ],
        dtype=np.float64,
    )


def euler_zyx_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """Right-handed ZYX intrinsic Euler rotation matrix R = Rz @ Ry @ Rx."""
    if rx_deg == 0.0 and ry_deg == 0.0 and rz_deg == 0.0:
        return np.eye(3, dtype=np.float64)
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rot_x = np.array(
        [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float64
    )
    rot_y = np.array(
        [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64
    )
    rot_z = np.array(
        [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64
    )
    return rot_z @ rot_y @ rot_x


def _mc_axis_matrix(axis: str, angle_deg: float, rescale: bool) -> np.ndarray:
    rad = math.radians(angle_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    scale = (1.0 / abs(c)) if (rescale and abs(c) > 1e-6) else 1.0
    if axis == "x":
        rot = np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)
        sc = np.diag([1.0, scale, scale])
    elif axis == "y":
        rot = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)
        sc = np.diag([scale, 1.0, scale])
    else:
        rot = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        sc = np.diag([scale, scale, 1.0])
    return rot @ sc


def _make_trs_around_origin(
    origin: Tuple[float, float, float],
    rot3: np.ndarray,
    scale_xyz: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    offset_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> np.ndarray:
    """Build 4x4 matrix T(origin + offset) @ R @ S(scale) @ T(-origin)."""
    ox, oy, oz = origin
    tx, ty, tz = offset_xyz
    sx, sy, sz = scale_xyz
    rs = rot3 * np.array([sx, sy, sz], dtype=np.float64)[None, :]
    origin_vec = np.array([ox, oy, oz], dtype=np.float64)
    shift = origin_vec + np.array([tx, ty, tz], dtype=np.float64) - rs @ origin_vec
    mat = np.eye(4, dtype=np.float64)
    mat[:3, :3] = rs
    mat[:3, 3] = shift
    return mat


def _is_emissive_name(name: str, render_mode: str = "") -> bool:
    if render_mode.lower() == "emissive":
        return True
    low = name.strip().lower()
    if low.endswith("_e.png") or low.endswith("_e"):
        return True
    stem = Path(low).stem
    return stem.endswith("_e")


def _base_key_from_texture_name(name: str) -> str:
    stem = Path(name.strip().lower()).stem
    if stem.endswith("_e"):
        return stem[:-2]
    return stem


def _decode_texture_rgba(
    tex_entry: Dict[str, Any], model_dir: Path, res_w: float, res_h: float
) -> TextureAsset:
    name = str(tex_entry.get("name") or tex_entry.get("path") or "")
    render_mode = str(tex_entry.get("render_mode") or "")
    is_em = _is_emissive_name(name, render_mode)
    img: Optional[Image.Image] = None

    source = tex_entry.get("source")
    if isinstance(source, str) and source.startswith("data:image"):
        comma = source.find(",")
        if comma >= 0:
            raw = base64.b64decode(source[comma + 1 :])
            img = Image.open(io.BytesIO(raw)).convert("RGBA")

    if img is None:
        candidates = []
        for field_key in ("relative_path", "path", "name"):
            val = tex_entry.get(field_key)
            if isinstance(val, str) and val.strip():
                p = Path(val.strip())
                candidates.append(p)
                candidates.append(model_dir / p)
                candidates.append(model_dir / p.name)
        for cand in candidates:
            if cand.is_file():
                img = Image.open(cand).convert("RGBA")
                break

    if img is None:
        arr = np.full((16, 16, 4), (200, 200, 210, 255), dtype=np.uint8)
        return TextureAsset(
            rgba=arr,
            width=16,
            height=16,
            uv_width=res_w,
            uv_height=res_h,
            frame_height=16,
            frame_count=1,
            is_emissive=is_em,
            name=name,
        )

    arr = np.asarray(img, dtype=np.uint8)
    th, tw = arr.shape[:2]
    uv_w = float(tex_entry.get("uv_width") or res_w or tw)
    uv_h = float(tex_entry.get("uv_height") or res_h or th)

    expected_fh = int(round(tw * (uv_h / max(1e-6, uv_w)))) if (uv_w > 0 and uv_h > 0) else tw
    frame_h = th
    frame_count = 1
    meta_frames = tex_entry.get("mcmeta_frames") or tex_entry.get("frame_count")
    if isinstance(meta_frames, (int, float)) and int(meta_frames) >= 2 and th % int(meta_frames) == 0:
        frame_count = int(meta_frames)
        frame_h = th // frame_count
    elif expected_fh > 0 and th > expected_fh and th % expected_fh == 0:
        frame_h = expected_fh
        frame_count = th // expected_fh

    frame_order: Optional[List[int]] = None
    frametime = int(tex_entry.get("frame_time") or tex_entry.get("frametime") or 2)

    # Auto-detect companion *_flipbook.png / *.png.mcmeta strips on disk when embedded texture is 1-frame
    if frame_count == 1 and name:
        stem = Path(name).stem
        flip_candidates = [
            model_dir / f"{stem}_flipbook.png",
            model_dir / f"{stem[:-2]}_flipbook_e.png" if stem.endswith("_e") else model_dir / f"{stem}_flipbook.png",
        ]
        for flip_cand in flip_candidates:
            if flip_cand.is_file():
                flip_arr = np.asarray(Image.open(flip_cand).convert("RGBA"), dtype=np.uint8)
                f_th, f_tw = flip_arr.shape[:2]
                if f_tw == tw and f_th >= th * 2 and f_th % th == 0:
                    arr = flip_arr
                    frame_h = th
                    frame_count = f_th // th
                    th = f_th
                    mc_cand = Path(f"{flip_cand}.mcmeta")
                    if mc_cand.is_file():
                        try:
                            mc_data = json.loads(mc_cand.read_text(encoding="utf-8"))
                            mc_anim = mc_data.get("animation") or {}
                            if isinstance(mc_anim, dict):
                                frametime = max(1, int(mc_anim.get("frametime") or frametime))
                                raw_f = mc_anim.get("frames")
                                if isinstance(raw_f, list) and raw_f:
                                    parsed_f = [
                                        int(it["index"]) if isinstance(it, dict) and "index" in it else int(it)
                                        for it in raw_f
                                        if isinstance(it, int) or (isinstance(it, dict) and "index" in it)
                                    ]
                                    if parsed_f:
                                        frame_order = parsed_f
                        except Exception:
                            pass
                    break

    if name:
        direct_mcmeta = model_dir / f"{Path(name).name}.mcmeta"
        if direct_mcmeta.is_file():
            try:
                mc_data = json.loads(direct_mcmeta.read_text(encoding="utf-8"))
                mc_anim = mc_data.get("animation") or {}
                if isinstance(mc_anim, dict):
                    frametime = max(1, int(mc_anim.get("frametime") or frametime))
                    if "height" in mc_anim and int(mc_anim["height"]) > 0 and th >= int(mc_anim["height"]) * 2:
                        frame_h = int(mc_anim["height"])
                        frame_count = max(1, th // frame_h)
                    raw_f = mc_anim.get("frames")
                    if isinstance(raw_f, list) and raw_f and frame_order is None:
                        parsed_f = [
                            int(it["index"]) if isinstance(it, dict) and "index" in it else int(it)
                            for it in raw_f
                            if isinstance(it, int) or (isinstance(it, dict) and "index" in it)
                        ]
                        if parsed_f:
                            frame_order = parsed_f
            except Exception:
                pass

    raw_order = tex_entry.get("frame_order")
    if isinstance(raw_order, list) and raw_order:
        parsed_order = [int(v) for v in raw_order if isinstance(v, (int, float))]
        if parsed_order:
            frame_order = parsed_order
    elif isinstance(raw_order, str) and raw_order.strip():
        parts = [tok for tok in re.split(r"[\s,]+", raw_order.strip()) if tok]
        parsed_order = []
        for tok in parts:
            try:
                parsed_order.append(int(tok))
            except ValueError:
                pass
        if parsed_order:
            frame_order = parsed_order

    return TextureAsset(
        rgba=arr,
        width=tw,
        height=th,
        uv_width=uv_w,
        uv_height=uv_h,
        frame_height=frame_h,
        frame_count=frame_count,
        frametime_ticks=max(1, frametime),
        frame_order=frame_order,
        is_emissive=is_em,
        name=name,
    )


def _pair_emissive_textures(textures: List[TextureAsset], model_dir: Path) -> None:
    emissive_by_key: Dict[str, TextureAsset] = {}
    for tex in textures:
        if tex.is_emissive:
            emissive_by_key[_base_key_from_texture_name(tex.name)] = tex

    for tex in textures:
        if tex.is_emissive:
            continue
        key = _base_key_from_texture_name(tex.name)
        em = emissive_by_key.get(key)
        if em is not None and em.rgba.shape[:2] == tex.rgba.shape[:2]:
            tex.emissive_rgba = em.rgba
            continue
        if len(emissive_by_key) == 1 and len(textures) == 2:
            only_em = next(iter(emissive_by_key.values()))
            if only_em.rgba.shape[:2] == tex.rgba.shape[:2]:
                tex.emissive_rgba = only_em.rgba
                continue
        if tex.name:
            stem = Path(tex.name).stem
            for cand in (
                model_dir / f"{stem}_flipbook_e.png",
                model_dir / f"{stem}_e.png",
            ):
                if cand.is_file():
                    em_arr = np.asarray(Image.open(cand).convert("RGBA"), dtype=np.uint8)
                    if em_arr.shape[:2] == tex.rgba.shape[:2]:
                        tex.emissive_rgba = em_arr
                        break


def _should_skip_bone(name: str) -> bool:
    low = name.strip().lower()
    if low in SKIP_BONE_EXACT:
        return True
    for pref in SKIP_BONE_PREFIXES:
        if low.startswith(pref):
            return True
    return False


def _box_uv_faces(
    el: Dict[str, Any], default_tex_idx: int
) -> Dict[str, Dict[str, Any]]:
    f_xyz = el.get("from", [0.0, 0.0, 0.0])
    t_xyz = el.get("to", [1.0, 1.0, 1.0])
    uv_off = el.get("uv_offset", [0.0, 0.0])
    u0, v0 = float(uv_off[0]), float(uv_off[1])
    dx = max(0.0, float(t_xyz[0]) - float(f_xyz[0]))
    dy = max(0.0, float(t_xyz[1]) - float(f_xyz[1]))
    dz = max(0.0, float(t_xyz[2]) - float(f_xyz[2]))
    return {
        "north": {"uv": [u0 + dz, v0 + dz, u0 + dz + dx, v0 + dz + dy], "texture": default_tex_idx},
        "south": {"uv": [u0 + dz + dx + dz, v0 + dz, u0 + dz + dx + dz + dx, v0 + dz + dy], "texture": default_tex_idx},
        "east": {"uv": [u0, v0 + dz, u0 + dz, v0 + dz + dy], "texture": default_tex_idx},
        "west": {"uv": [u0 + dz + dx, v0 + dz, u0 + dz + dx + dz, v0 + dz + dy], "texture": default_tex_idx},
        "up": {"uv": [u0 + dz + dx, v0 + dz, u0 + dz, v0], "texture": default_tex_idx},
        "down": {"uv": [u0 + dz + dx + dx, v0, u0 + dz + dx, v0 + dz], "texture": default_tex_idx},
    }


def _load_bbmodel(path: Path) -> LoadedModel:
    data = json.loads(path.read_text(encoding="utf-8"))
    model_dir = path.parent
    res = data.get("resolution") or {}
    res_w = float(res.get("width") or 16)
    res_h = float(res.get("height") or 16)

    textures: List[TextureAsset] = []
    tex_id_map: Dict[str, int] = {}
    for idx, tex_entry in enumerate(data.get("textures") or []):
        asset = _decode_texture_rgba(tex_entry, model_dir, res_w, res_h)
        textures.append(asset)
        tex_id_map[str(idx)] = idx
        if "id" in tex_entry:
            tex_id_map[str(tex_entry["id"])] = idx
        if "uuid" in tex_entry:
            tex_id_map[str(tex_entry["uuid"])] = idx
    _pair_emissive_textures(textures, model_dir)

    if not textures:
        fallback = np.full((16, 16, 4), (200, 200, 210, 255), dtype=np.uint8)
        textures.append(
            TextureAsset(
                rgba=fallback,
                width=16,
                height=16,
                uv_width=res_w,
                uv_height=res_h,
                frame_height=16,
                frame_count=1,
            )
        )

    bones: List[BoneNode] = [
        BoneNode(
            uuid="__world_root__",
            name="__world_root__",
            origin=(0.0, 0.0, 0.0),
            rotation=(0.0, 0.0, 0.0),
            parent_idx=-1,
            visible=True,
        )
    ]

    groups_by_uuid: Dict[str, Dict[str, Any]] = {}
    for grp in data.get("groups") or []:
        if isinstance(grp, dict) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    elem_to_bone: Dict[str, int] = {}
    skipped_elem_uuids: set[str] = set()

    def _walk_outliner(
        nodes: Sequence[Any], parent_idx: int, parent_hidden: bool
    ) -> None:
        for node in nodes:
            if isinstance(node, str):
                if parent_hidden:
                    skipped_elem_uuids.add(node)
                else:
                    elem_to_bone[node] = parent_idx
                continue
            if not isinstance(node, dict):
                continue
            uid = str(node.get("uuid") or "")
            merged = dict(groups_by_uuid.get(uid, {}))
            merged.update(node)
            b_name = str(merged.get("name") or "bone")
            vis = merged.get("visibility", True) is not False
            hidden = parent_hidden or (not vis) or _should_skip_bone(b_name)
            orig_raw = merged.get("origin") or [0.0, 0.0, 0.0]
            rot_raw = merged.get("rotation") or [0.0, 0.0, 0.0]
            b_idx = len(bones)
            bones.append(
                BoneNode(
                    uuid=uid or f"bone_{b_idx}",
                    name=b_name,
                    origin=(float(orig_raw[0]), float(orig_raw[1]), float(orig_raw[2])),
                    rotation=(float(rot_raw[0]), float(rot_raw[1]), float(rot_raw[2])),
                    parent_idx=parent_idx,
                    visible=not hidden,
                )
            )
            _walk_outliner(merged.get("children") or [], b_idx, hidden)

    _walk_outliner(data.get("outliner") or [], 0, False)

    # Pre-scan UV extents per texture to reconcile external .bbmodel per-texture uv_width/uv_height
    tex_max_uv: Dict[int, List[float]] = {i: [0.0, 0.0] for i in range(len(textures))}
    for el in data.get("elements") or []:
        if not isinstance(el, dict):
            continue
        faces_raw_scan = el.get("faces")
        if not isinstance(faces_raw_scan, dict):
            continue
        for f_name in FACE_ORDER:
            f_dict = faces_raw_scan.get(f_name)
            if not isinstance(f_dict, dict):
                continue
            tex_ref = f_dict.get("texture")
            if tex_ref is None or tex_ref is False:
                continue
            t_idx = tex_id_map.get(str(tex_ref), 0)
            if t_idx < 0 or t_idx >= len(textures):
                continue
            uv_raw = f_dict.get("uv")
            if isinstance(uv_raw, (list, tuple)) and len(uv_raw) >= 4:
                tex_max_uv[t_idx][0] = max(tex_max_uv[t_idx][0], float(uv_raw[0]), float(uv_raw[2]))
                tex_max_uv[t_idx][1] = max(tex_max_uv[t_idx][1], float(uv_raw[1]), float(uv_raw[3]))

    for t_idx, tex_asset in enumerate(textures):
        mu, mv = tex_max_uv.get(t_idx, [0.0, 0.0])
        if mu > tex_asset.uv_width * 1.01 and float(tex_asset.width) >= mu * 0.99:
            tex_asset.uv_width = float(tex_asset.width)
        if mv > tex_asset.uv_height * 1.01 and float(tex_asset.frame_height) >= mv * 0.99:
            tex_asset.uv_height = float(tex_asset.frame_height)

    cubes: List[CubePart] = []
    for idx, el in enumerate(data.get("elements") or []):
        if not isinstance(el, dict):
            continue
        if el.get("visibility", True) is False:
            continue
        el_type = str(el.get("type") or "cube").lower()
        if el_type not in ("cube", ""):
            continue
        uid = str(el.get("uuid") or f"cube_{idx}")
        if uid in skipped_elem_uuids:
            continue
        el_name = str(el.get("name") or f"cube_{idx}")
        if _should_skip_bone(el_name):
            continue

        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        from_xyz = (float(f_raw[0]), float(f_raw[1]), float(f_raw[2]))
        to_xyz = (float(t_raw[0]), float(t_raw[1]), float(t_raw[2]))
        inflate = float(el.get("inflate") or 0.0)
        orig_raw = el.get("origin") or [0.0, 0.0, 0.0]
        rot_raw = el.get("rotation") or [0.0, 0.0, 0.0]

        faces_raw = el.get("faces")
        if not isinstance(faces_raw, dict) or el.get("box_uv") is True:
            if not isinstance(faces_raw, dict):
                faces_raw = _box_uv_faces(el, 0)

        dx = abs(to_xyz[0] - from_xyz[0]) + 2.0 * abs(inflate)
        dy = abs(to_xyz[1] - from_xyz[1]) + 2.0 * abs(inflate)
        dz = abs(to_xyz[2] - from_xyz[2]) + 2.0 * abs(inflate)
        is_flat = (dx <= 0.10 + 1e-6) or (dy <= 0.10 + 1e-6) or (dz <= 0.10 + 1e-6)

        parsed_faces: List[FaceSpec] = []
        valid_face_names = set()
        for f_name in FACE_ORDER:
            f_dict = faces_raw.get(f_name)
            if not isinstance(f_dict, dict):
                continue
            tex_ref = f_dict.get("texture")
            if tex_ref is None or tex_ref is False:
                continue
            tex_idx = tex_id_map.get(str(tex_ref), 0)
            if tex_idx < 0 or tex_idx >= len(textures):
                continue
            uv_raw = f_dict.get("uv")
            if not isinstance(uv_raw, (list, tuple)) or len(uv_raw) < 4:
                continue
            tex_asset = textures[tex_idx]
            uw = max(1e-6, tex_asset.uv_width)
            uh = max(1e-6, tex_asset.uv_height)
            uv_norm = (
                float(uv_raw[0]) / uw,
                float(uv_raw[1]) / uh,
                float(uv_raw[2]) / uw,
                float(uv_raw[3]) / uh,
            )
            if is_flat and (abs(uv_norm[2] - uv_norm[0]) < 1e-6 or abs(uv_norm[3] - uv_norm[1]) < 1e-6):
                continue
            f_rot = int(f_dict.get("rotation") or 0)
            valid_face_names.add(f_name)
            parsed_faces.append(
                FaceSpec(
                    name=f_name,
                    uv=uv_norm,
                    rotation=f_rot,
                    texture_idx=tex_idx,
                    double_sided=False,
                    alpha_cutout=is_flat,
                )
            )

        if not parsed_faces:
            continue

        if is_flat:
            for fs in parsed_faces:
                if OPPOSITE_FACE[fs.name] not in valid_face_names:
                    fs.double_sided = True

        bone_idx = elem_to_bone.get(uid, 0)
        cubes.append(
            CubePart(
                uuid=uid,
                name=el_name,
                from_xyz=from_xyz,
                to_xyz=to_xyz,
                inflate=inflate,
                origin=(float(orig_raw[0]), float(orig_raw[1]), float(orig_raw[2])),
                rotation=(float(rot_raw[0]), float(rot_raw[1]), float(rot_raw[2])),
                faces=parsed_faces,
                bone_idx=bone_idx,
            )
        )

    animations: Dict[str, AnimationClip] = {}
    default_clip: Optional[str] = None
    for anim in data.get("animations") or []:
        if not isinstance(anim, dict):
            continue
        a_name = str(anim.get("name") or "anim")
        a_len = float(anim.get("length") or 0.0)
        a_loop = str(anim.get("loop") or "loop").lower()
        by_uuid: Dict[str, BoneAnimatorData] = {}
        by_name: Dict[str, BoneAnimatorData] = {}

        for a_uid, am in (anim.get("animators") or {}).items():
            if not isinstance(am, dict):
                continue
            if str(am.get("type") or "bone").lower() != "bone":
                continue
            b_name = str(am.get("name") or "")
            channels: Dict[str, List[KeyframeSample]] = {}
            for kf in am.get("keyframes") or []:
                if not isinstance(kf, dict):
                    continue
                ch = str(kf.get("channel") or "").lower()
                if ch not in ("rotation", "position", "scale"):
                    continue
                dps = kf.get("data_points") or []
                if not dps:
                    continue
                dp0 = dps[0]
                dp1 = dps[-1]
                default_v = 1.0 if ch == "scale" else 0.0
                pre = (
                    dp0.get("x", default_v),
                    dp0.get("y", default_v),
                    dp0.get("z", default_v),
                )
                post = (
                    dp1.get("x", default_v),
                    dp1.get("y", default_v),
                    dp1.get("z", default_v),
                )
                t_val = float(kf.get("time") or 0.0)
                if t_val > a_len:
                    a_len = t_val
                interp = str(kf.get("interpolation") or "linear").lower()
                channels.setdefault(ch, []).append(
                    KeyframeSample(time=t_val, pre=pre, post=post, interpolation=interp)
                )
            for ch_list in channels.values():
                ch_list.sort(key=lambda s: s.time)
            am_obj = BoneAnimatorData(
                bone_uuid=str(a_uid),
                bone_name=b_name,
                channels=channels,
                rotation_global=bool(am.get("rotation_global", False)),
            )
            by_uuid[str(a_uid)] = am_obj
            if b_name:
                by_name[b_name] = am_obj

        clip_obj = AnimationClip(
            name=a_name,
            length=max(0.0, a_len),
            loop=a_loop,
            animators_by_uuid=by_uuid,
            animators_by_name=by_name,
        )
        animations[a_name] = clip_obj

    if animations:
        best_rank = 99
        for cand_name in animations:
            low = cand_name.lower()
            if low == "idle":
                rank = 0
            elif "idle" in low or "wait" in low or "stand" in low or "breath" in low:
                rank = 1
            elif "walk" in low or "fly" in low or "swim" in low:
                rank = 2
            elif not any(k in low for k in ("death", "die", "spawn", "attack", "slash", "beam")):
                rank = 3
            else:
                rank = 4
            if rank < best_rank:
                best_rank = rank
                default_clip = cand_name

    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    fmt_ver = _parse_format_version(meta.get("format_version"))

    return LoadedModel(
        name=str(data.get("name") or path.stem),
        source_path=str(path),
        is_bbmodel=True,
        resolution=(res_w, res_h),
        textures=textures,
        bones=bones,
        cubes=cubes,
        animations=animations,
        default_clip=default_clip,
        format_version=fmt_ver,
    )


def _find_assets_root(model_path: Path) -> Optional[Path]:
    for parent in model_path.parents:
        if parent.name == "assets":
            return parent
        if (parent / "assets").is_dir():
            return parent / "assets"
    return None


def _resolve_mc_texture_path(
    tex_ref: str, model_path: Path, assets_root: Optional[Path]
) -> Optional[Path]:
    clean = tex_ref.strip()
    if ":" in clean:
        ns, rel = clean.split(":", 1)
    else:
        ns, rel = "minecraft", clean
    rel_png = rel if rel.endswith(".png") else f"{rel}.png"
    candidates: List[Path] = []
    if assets_root is not None:
        candidates.append(assets_root / ns / "textures" / rel_png)
        if ns == "minecraft":
            for ns_dir in sorted(assets_root.iterdir()):
                if ns_dir.is_dir():
                    candidates.append(ns_dir / "textures" / rel_png)
    candidates.append(model_path.parent / rel_png)
    candidates.append(model_path.parent / Path(rel_png).name)
    candidates.append(model_path.parent / f"{model_path.stem}.png")
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _load_mc_texture(path: Path) -> TextureAsset:
    arr = np.asarray(Image.open(path).convert("RGBA"), dtype=np.uint8)
    th, tw = arr.shape[:2]
    frame_h = th
    frame_count = 1
    frametime = 2
    frame_order: Optional[List[int]] = None

    if th > tw and th % tw == 0:
        frame_h = tw
        frame_count = th // tw

    mcmeta_path = Path(f"{path}.mcmeta")
    if mcmeta_path.is_file():
        try:
            meta = json.loads(mcmeta_path.read_text(encoding="utf-8"))
            anim = meta.get("animation") or {}
            if isinstance(anim, dict):
                frametime = max(1, int(anim.get("frametime") or 2))
                if "height" in anim and int(anim["height"]) > 0:
                    frame_h = int(anim["height"])
                    frame_count = max(1, th // frame_h)
                raw_frames = anim.get("frames")
                if isinstance(raw_frames, list) and raw_frames:
                    order: List[int] = []
                    for item in raw_frames:
                        if isinstance(item, int):
                            order.append(item)
                        elif isinstance(item, dict) and "index" in item:
                            order.append(int(item["index"]))
                    if order:
                        frame_order = order
        except Exception:
            pass

    em_arr: Optional[np.ndarray] = None
    em_cand = path.parent / f"{path.stem}_e.png"
    if em_cand.is_file():
        loaded_em = np.asarray(Image.open(em_cand).convert("RGBA"), dtype=np.uint8)
        if loaded_em.shape[:2] == arr.shape[:2]:
            em_arr = loaded_em

    return TextureAsset(
        rgba=arr,
        width=tw,
        height=th,
        uv_width=16.0,
        uv_height=16.0,
        frame_height=frame_h,
        frame_count=frame_count,
        frametime_ticks=frametime,
        frame_order=frame_order,
        is_emissive=path.stem.endswith("_e"),
        emissive_rgba=em_arr,
        name=path.name,
    )


def _auto_mc_uv(
    f_name: str, f_xyz: Tuple[float, float, float], t_xyz: Tuple[float, float, float]
) -> Tuple[float, float, float, float]:
    x0, y0, z0 = f_xyz
    x1, y1, z1 = t_xyz
    if f_name == "north":
        return (16.0 - x1, 16.0 - y1, 16.0 - x0, 16.0 - y0)
    if f_name == "south":
        return (x0, 16.0 - y1, x1, 16.0 - y0)
    if f_name == "east":
        return (16.0 - z1, 16.0 - y1, 16.0 - z0, 16.0 - y0)
    if f_name == "west":
        return (z0, 16.0 - y1, z1, 16.0 - y0)
    if f_name == "up":
        return (x0, z0, x1, z1)
    return (x0, 16.0 - z1, x1, 16.0 - z0)


def _resolve_mc_parent_chain(
    path: Path, assets_root: Optional[Path], depth: int = 0
) -> Tuple[Dict[str, str], List[Dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    textures_map: Dict[str, str] = {}
    elements: List[Dict[str, Any]] = []

    parent_ref = data.get("parent")
    if isinstance(parent_ref, str) and depth < 8:
        p_clean = parent_ref.strip()
        if ":" in p_clean:
            ns, rel = p_clean.split(":", 1)
        else:
            ns, rel = "minecraft", p_clean
        if assets_root is not None:
            p_file = assets_root / ns / "models" / f"{rel}.json"
            if p_file.is_file():
                p_tex, p_els = _resolve_mc_parent_chain(p_file, assets_root, depth + 1)
                textures_map.update(p_tex)
                elements = p_els
        if not elements:
            if rel in ("block/cube_all", "block/cube", "block/cube_column"):
                tex_key = "#all" if rel == "block/cube_all" else "#side"
                elements = [
                    {
                        "from": [0, 0, 0],
                        "to": [16, 16, 16],
                        "faces": {
                            fn: {"uv": [0, 0, 16, 16], "texture": tex_key}
                            for fn in FACE_ORDER
                        },
                    }
                ]
            elif rel in ("block/cross", "block/tinted_cross"):
                elements = [
                    {
                        "from": [0.8, 0, 8],
                        "to": [15.2, 16, 8],
                        "rotation": {"origin": [8, 8, 8], "axis": "y", "angle": 45, "rescale": True},
                        "faces": {
                            "north": {"uv": [0, 0, 16, 16], "texture": "#cross"},
                            "south": {"uv": [0, 0, 16, 16], "texture": "#cross"},
                        },
                    },
                    {
                        "from": [0.8, 0, 8],
                        "to": [15.2, 16, 8],
                        "rotation": {"origin": [8, 8, 8], "axis": "y", "angle": -45, "rescale": True},
                        "faces": {
                            "north": {"uv": [0, 0, 16, 16], "texture": "#cross"},
                            "south": {"uv": [0, 0, 16, 16], "texture": "#cross"},
                        },
                    },
                ]

    if isinstance(data.get("textures"), dict):
        for k, v in data["textures"].items():
            if isinstance(v, str):
                textures_map[str(k)] = v
    if isinstance(data.get("elements"), list) and data["elements"]:
        elements = data["elements"]
    return textures_map, elements


def _load_mc_json(path: Path) -> LoadedModel:
    assets_root = _find_assets_root(path)
    tex_map, elements = _resolve_mc_parent_chain(path, assets_root)

    def _deref(key: str) -> Optional[str]:
        cur = key
        for _ in range(8):
            if cur.startswith("#"):
                nxt = tex_map.get(cur[1:])
                if nxt is None:
                    return None
                cur = nxt
            else:
                return cur
        return None

    textures: List[TextureAsset] = []
    tex_path_to_idx: Dict[str, int] = {}

    def _get_tex_idx(ref: str) -> int:
        resolved_ref = _deref(ref)
        if not resolved_ref:
            return -1
        if resolved_ref in tex_path_to_idx:
            return tex_path_to_idx[resolved_ref]
        t_path = _resolve_mc_texture_path(resolved_ref, path, assets_root)
        if t_path is None:
            return -1
        idx = len(textures)
        textures.append(_load_mc_texture(t_path))
        tex_path_to_idx[resolved_ref] = idx
        return idx

    bones = [
        BoneNode(
            uuid="__world_root__",
            name="__world_root__",
            origin=(8.0, 0.0, 8.0),
            rotation=(0.0, 0.0, 0.0),
            parent_idx=-1,
            visible=True,
        )
    ]

    cubes: List[CubePart] = []
    for idx, el in enumerate(elements):
        if not isinstance(el, dict):
            continue
        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [16.0, 16.0, 16.0]
        from_xyz = (float(f_raw[0]), float(f_raw[1]), float(f_raw[2]))
        to_xyz = (float(t_raw[0]), float(t_raw[1]), float(t_raw[2]))

        rot_obj = el.get("rotation") or {}
        mc_axis: Optional[str] = None
        mc_angle = 0.0
        mc_rescale = False
        orig_xyz = (8.0, 8.0, 8.0)
        if isinstance(rot_obj, dict) and "axis" in rot_obj:
            mc_axis = str(rot_obj.get("axis") or "y").lower()
            mc_angle = float(rot_obj.get("angle") or 0.0)
            mc_rescale = bool(rot_obj.get("rescale", False))
            o_raw = rot_obj.get("origin") or [8.0, 8.0, 8.0]
            orig_xyz = (float(o_raw[0]), float(o_raw[1]), float(o_raw[2]))

        faces_raw = el.get("faces") or {}
        if not isinstance(faces_raw, dict):
            continue
        dx = abs(to_xyz[0] - from_xyz[0])
        dy = abs(to_xyz[1] - from_xyz[1])
        dz = abs(to_xyz[2] - from_xyz[2])
        is_flat = (dx <= 0.10 + 1e-6) or (dy <= 0.10 + 1e-6) or (dz <= 0.10 + 1e-6)

        parsed_faces: List[FaceSpec] = []
        valid_names = set()
        for f_name in FACE_ORDER:
            f_dict = faces_raw.get(f_name)
            if not isinstance(f_dict, dict):
                continue
            tex_ref = str(f_dict.get("texture") or "")
            if not tex_ref:
                continue
            t_idx = _get_tex_idx(tex_ref)
            if t_idx < 0:
                continue
            uv_raw = f_dict.get("uv")
            if isinstance(uv_raw, (list, tuple)) and len(uv_raw) >= 4:
                uv16 = (
                    float(uv_raw[0]),
                    float(uv_raw[1]),
                    float(uv_raw[2]),
                    float(uv_raw[3]),
                )
            else:
                uv16 = _auto_mc_uv(f_name, from_xyz, to_xyz)
            uv_norm = (uv16[0] / 16.0, uv16[1] / 16.0, uv16[2] / 16.0, uv16[3] / 16.0)
            valid_names.add(f_name)
            parsed_faces.append(
                FaceSpec(
                    name=f_name,
                    uv=uv_norm,
                    rotation=int(f_dict.get("rotation") or 0),
                    texture_idx=t_idx,
                    double_sided=False,
                    alpha_cutout=is_flat,
                )
            )
        if not parsed_faces:
            continue
        if is_flat:
            for fs in parsed_faces:
                if OPPOSITE_FACE[fs.name] not in valid_names:
                    fs.double_sided = True

        cubes.append(
            CubePart(
                uuid=f"mc_cube_{idx}",
                name=str(el.get("name") or f"el_{idx}"),
                from_xyz=from_xyz,
                to_xyz=to_xyz,
                inflate=0.0,
                origin=orig_xyz,
                rotation=(0.0, 0.0, 0.0),
                faces=parsed_faces,
                bone_idx=0,
                mc_axis=mc_axis,
                mc_angle=mc_angle,
                mc_rescale=mc_rescale,
            )
        )

    if not textures:
        fallback = np.full((16, 16, 4), (200, 200, 210, 255), dtype=np.uint8)
        textures.append(
            TextureAsset(
                rgba=fallback,
                width=16,
                height=16,
                uv_width=16.0,
                uv_height=16.0,
                frame_height=16,
                frame_count=1,
            )
        )

    return LoadedModel(
        name=path.stem,
        source_path=str(path),
        is_bbmodel=False,
        resolution=(16.0, 16.0),
        textures=textures,
        bones=bones,
        cubes=cubes,
        animations={},
        default_clip=None,
    )


def load_model(model_path: Union[str, Path]) -> LoadedModel:
    path = Path(model_path)
    if not path.is_file():
        raise FileNotFoundError(f"Model file not found: {path}")
    if path.suffix.lower() == ".bbmodel":
        return _load_bbmodel(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if "outliner" in raw or "resolution" in raw:
        return _load_bbmodel(path)
    return _load_mc_json(path)


def _eval_channel(
    samples: List[KeyframeSample],
    t: float,
    clip_length: float,
    is_loop: bool,
    default_vec: np.ndarray,
) -> np.ndarray:
    n = len(samples)
    if n == 0:
        return default_vec.copy()
    if n == 1:
        return _eval_vec3(samples[0].post, t)

    if t <= samples[0].time:
        return _eval_vec3(samples[0].pre, t)
    if t >= samples[-1].time:
        return _eval_vec3(samples[-1].post, t)

    seg = 0
    for i in range(n - 1):
        if samples[i].time <= t <= samples[i + 1].time:
            seg = i
            break

    k1 = samples[seg]
    k2 = samples[seg + 1]
    dt = k2.time - k1.time
    if dt <= 1e-7:
        return _eval_vec3(k2.pre, t)

    u = (t - k1.time) / dt
    mode = k1.interpolation
    if mode == "step":
        return _eval_vec3(k1.post, t)

    p1 = _eval_vec3(k1.post, t)
    p2 = _eval_vec3(k2.pre, t)

    if mode == "catmullrom" and n >= 3:
        if seg > 0:
            p0 = _eval_vec3(samples[seg - 1].post, t)
        elif is_loop and n >= 3 and abs(samples[0].time) < 1e-5 and abs(samples[-1].time - clip_length) < 1e-4:
            p0 = _eval_vec3(samples[-2].post, t)
        else:
            p0 = p1

        if seg + 2 < n:
            p3 = _eval_vec3(samples[seg + 2].pre, t)
        elif is_loop and n >= 3 and abs(samples[0].time) < 1e-5 and abs(samples[-1].time - clip_length) < 1e-4:
            p3 = _eval_vec3(samples[1].pre, t)
        else:
            p3 = p2

        u2 = u * u
        u3 = u2 * u
        return 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * u
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
        )

    return p1 + (p2 - p1) * u


def evaluate_bone_matrices(
    model: LoadedModel, clip: Optional[AnimationClip], time_sec: float
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute world 4x4 transform and non-zero-scale mask for every bone at time_sec."""
    num_bones = len(model.bones)
    world_mats = np.zeros((num_bones, 4, 4), dtype=np.float64)
    active_mask = np.ones(num_bones, dtype=bool)

    zero_vec = np.zeros(3, dtype=np.float64)
    one_vec = np.ones(3, dtype=np.float64)

    t = 0.0
    is_loop = False
    clip_len = 0.0
    if clip is not None and clip.length > 1e-6:
        clip_len = clip.length
        is_loop = clip.loop == "loop"
        if is_loop:
            t = time_sec % clip_len
        else:
            t = max(0.0, min(clip_len, time_sec))

    for i, bone in enumerate(model.bones):
        if i == 0:
            world_mats[0] = np.eye(4, dtype=np.float64)
            continue

        parent_idx = bone.parent_idx
        if not bone.visible or (parent_idx >= 0 and not active_mask[parent_idx]):
            active_mask[i] = False
            world_mats[i] = np.eye(4, dtype=np.float64)
            continue

        anim_rot = zero_vec
        anim_pos = zero_vec
        anim_scale = one_vec
        am: Optional[BoneAnimatorData] = None

        if clip is not None:
            am = clip.animators_by_uuid.get(bone.uuid)
            if am is None:
                am = clip.animators_by_name.get(bone.name)
            if am is not None:
                if "rotation" in am.channels:
                    anim_rot = _eval_channel(
                        am.channels["rotation"], t, clip_len, is_loop, zero_vec
                    )
                if "position" in am.channels:
                    anim_pos = _eval_channel(
                        am.channels["position"], t, clip_len, is_loop, zero_vec
                    )
                if "scale" in am.channels:
                    anim_scale = _eval_channel(
                        am.channels["scale"], t, clip_len, is_loop, one_vec
                    )

        if (
            abs(anim_scale[0]) < 1e-5
            or abs(anim_scale[1]) < 1e-5
            or abs(anim_scale[2]) < 1e-5
        ):
            active_mask[i] = False
            world_mats[i] = np.eye(4, dtype=np.float64)
            continue

        # Blockbench BoneAnimator.displayRotation / displayPosition sign conventions:
        # format_version < (5, 0) uses additive ZYX Euler (-rx, -ry, +rz) and (-px, +py, +pz);
        # format_version >= (5, 0) normalizes keyframes on load to (+rx, +ry, +rz) and (+px, +py, +pz).
        if model.format_version < (5, 0):
            rx = bone.rotation[0] - float(anim_rot[0])
            ry = bone.rotation[1] - float(anim_rot[1])
            rz = bone.rotation[2] + float(anim_rot[2])
            pos_vec = (-float(anim_pos[0]), float(anim_pos[1]), float(anim_pos[2]))
        else:
            rx = bone.rotation[0] + float(anim_rot[0])
            ry = bone.rotation[1] + float(anim_rot[1])
            rz = bone.rotation[2] + float(anim_rot[2])
            pos_vec = (float(anim_pos[0]), float(anim_pos[1]), float(anim_pos[2]))
        rot3 = euler_zyx_matrix(rx, ry, rz)
        if am is not None and am.rotation_global and parent_idx > 0:
            p_rot = world_mats[parent_idx][:3, :3]
            col_norms = np.linalg.norm(p_rot, axis=0)
            col_norms = np.where(col_norms > 1e-9, col_norms, 1.0)
            r_parent_unit = p_rot / col_norms[None, :]
            if float(np.linalg.det(r_parent_unit)) < 0.0:
                r_parent_unit = r_parent_unit.copy()
                r_parent_unit[:, 0] *= -1.0
            rot3 = r_parent_unit.T @ rot3
        local_mat = _make_trs_around_origin(
            bone.origin,
            rot3,
            (float(anim_scale[0]), float(anim_scale[1]), float(anim_scale[2])),
            pos_vec,
        )
        if parent_idx >= 0:
            world_mats[i] = world_mats[parent_idx] @ local_mat
        else:
            world_mats[i] = local_mat

    return world_mats, active_mask


@dataclass
class CompiledMesh:
    """Pre-packed face-corner arrays for single-pass vectorized vertex skinning."""

    local_verts: np.ndarray
    quad_bone_idx: np.ndarray
    quad_uvs: np.ndarray
    quad_tex_idx: np.ndarray
    quad_double_sided: np.ndarray
    num_quads: int
    quad_alpha_cutout: np.ndarray = field(default_factory=lambda: np.zeros((0,), dtype=bool))


def _face_corners_ccw(
    f_name: str,
    x0: float,
    y0: float,
    z0: float,
    x1: float,
    y1: float,
    z1: float,
) -> Tuple[
    Tuple[float, float, float],
    Tuple[float, float, float],
    Tuple[float, float, float],
    Tuple[float, float, float],
]:
    """Return [TL, BL, BR, TR] corners in CCW order when viewed from outside."""
    if f_name == "north":
        return ((x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (x0, y1, z0))
    if f_name == "south":
        return ((x0, y1, z1), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1))
    if f_name == "east":
        return ((x1, y1, z1), (x1, y0, z1), (x1, y0, z0), (x1, y1, z0))
    if f_name == "west":
        return ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    if f_name == "up":
        return ((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0))
    return ((x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1))


def compile_model_mesh(model: LoadedModel) -> CompiledMesh:
    verts_list: List[np.ndarray] = []
    bones_list: List[int] = []
    uvs_list: List[List[Tuple[float, float]]] = []
    tex_list: List[int] = []
    ds_list: List[bool] = []
    cutout_list: List[bool] = []

    for cube in model.cubes:
        inf = cube.inflate
        x0 = min(cube.from_xyz[0], cube.to_xyz[0]) - inf
        x1 = max(cube.from_xyz[0], cube.to_xyz[0]) + inf
        y0 = min(cube.from_xyz[1], cube.to_xyz[1]) - inf
        y1 = max(cube.from_xyz[1], cube.to_xyz[1]) + inf
        z0 = min(cube.from_xyz[2], cube.to_xyz[2]) - inf
        z1 = max(cube.from_xyz[2], cube.to_xyz[2]) + inf

        if cube.mc_axis is not None and abs(cube.mc_angle) > 1e-6:
            c_rot = _mc_axis_matrix(cube.mc_axis, cube.mc_angle, cube.mc_rescale)
            c_mat = _make_trs_around_origin(cube.origin, c_rot)
        elif any(abs(r) > 1e-6 for r in cube.rotation):
            c_rot = euler_zyx_matrix(
                cube.rotation[0], cube.rotation[1], cube.rotation[2]
            )
            c_mat = _make_trs_around_origin(cube.origin, c_rot)
        else:
            c_mat = None

        for face in cube.faces:
            corners = _face_corners_ccw(face.name, x0, y0, z0, x1, y1, z1)
            pts = np.array(corners, dtype=np.float64)
            if c_mat is not None:
                pts = (pts @ c_mat[:3, :3].T) + c_mat[:3, 3]

            u1, v1, u2, v2 = face.uv
            uv_quad = [(u1, v1), (u1, v2), (u2, v2), (u2, v1)]
            steps = (face.rotation // 90) % 4
            if steps:
                uv_quad = uv_quad[steps:] + uv_quad[:steps]

            verts_list.append(pts)
            bones_list.append(cube.bone_idx)
            uvs_list.append(uv_quad)
            tex_list.append(face.texture_idx)
            ds_list.append(face.double_sided)
            cutout_list.append(face.alpha_cutout)

    if not verts_list:
        return CompiledMesh(
            local_verts=np.zeros((0, 4, 3), dtype=np.float64),
            quad_bone_idx=np.zeros((0,), dtype=np.int32),
            quad_uvs=np.zeros((0, 4, 2), dtype=np.float32),
            quad_tex_idx=np.zeros((0,), dtype=np.int32),
            quad_double_sided=np.zeros((0,), dtype=bool),
            num_quads=0,
            quad_alpha_cutout=np.zeros((0,), dtype=bool),
        )

    return CompiledMesh(
        local_verts=np.stack(verts_list, axis=0),
        quad_bone_idx=np.array(bones_list, dtype=np.int32),
        quad_uvs=np.array(uvs_list, dtype=np.float32),
        quad_tex_idx=np.array(tex_list, dtype=np.int32),
        quad_double_sided=np.array(ds_list, dtype=bool),
        num_quads=len(verts_list),
        quad_alpha_cutout=np.array(cutout_list, dtype=bool),
    )


def skin_mesh_vertices(
    mesh: CompiledMesh, world_mats: np.ndarray, active_mask: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Transform all quad vertices into world space in a single vectorized pass."""
    if mesh.num_quads == 0:
        return np.zeros((0, 4, 3), dtype=np.float64), np.zeros((0,), dtype=bool)
    b_idx = mesh.quad_bone_idx
    quad_active = active_mask[b_idx]
    mats = world_mats[b_idx]
    rot_part = mats[:, :3, :3]
    trans_part = mats[:, :3, 3]
    world_verts = np.einsum("qij,qvj->qvi", rot_part, mesh.local_verts) + trans_part[:, None, :]
    return world_verts, quad_active


def _build_camera_basis(
    target: np.ndarray, yaw_deg: float, pitch_deg: float, distance: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (cam_pos, right, up, forward) looking at target; yaw=0 faces -Z front."""
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cp = math.cos(pitch)
    sp = math.sin(pitch)
    cam_dir = np.array(
        [-math.sin(yaw) * cp, sp, -math.cos(yaw) * cp], dtype=np.float64
    )
    cam_pos = target + cam_dir * distance
    forward = target - cam_pos
    forward = forward / max(1e-9, float(np.linalg.norm(forward)))
    world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(forward, world_up)
    r_norm = float(np.linalg.norm(right))
    if r_norm < 1e-6:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        right = right / r_norm
    up = np.cross(right, forward)
    return cam_pos, right, up, forward


_VFX_FRAMING_PREFIXES: Tuple[str, ...] = ("vfx_", "fx_", "ef_")
_VFX_FRAMING_STRUCTURAL_EXEMPT: Tuple[str, ...] = ("spine", "crest", "antler", "branch")
_VFX_FRAMING_TOKENS: Tuple[str, ...] = (
    "vfx",
    "slash",
    "breath",
    "blizzard",
    "venom_bolt",
    "shockwave",
    "projectile",
    "iaido_arc",
    "solar_ring",
    "reap_ring",
    "beam",
)


def _is_vfx_framing_bone(bone_name: str) -> bool:
    """Return True when bone belongs to temporary combat/aura VFX excluded from hero bounds."""
    low = bone_name.strip().lower()
    if any(ex in low for ex in _VFX_FRAMING_STRUCTURAL_EXEMPT):
        return False
    if low.startswith(_VFX_FRAMING_PREFIXES):
        return True
    return any(tok in low for tok in _VFX_FRAMING_TOKENS)


@dataclass
class FramingSpec:
    target: np.ndarray
    distance: float
    fov_deg: float
    floor_y: float
    shadow_rx: float
    shadow_rz: float
    grid_step: float


def compute_auto_framing(
    model: LoadedModel,
    mesh: CompiledMesh,
    clip: Optional[AnimationClip],
    sample_times: Sequence[float],
    yaw_samples: Sequence[float],
    pitch_deg: float,
    fov_deg: float = 34.0,
    fill_ratio: float = 0.80,
    percentile: float = 85.0,
) -> FramingSpec:
    """Compute 85th-percentile hero-centered camera framing across poses and yaws."""
    struct_quad_mask = (
        np.array(
            [not _is_vfx_framing_bone(model.bones[int(bi)].name) for bi in mesh.quad_bone_idx],
            dtype=bool,
        )
        if mesh.num_quads > 0
        else np.zeros((0,), dtype=bool)
    )

    struct_frames: List[np.ndarray] = []
    full_frames: List[np.ndarray] = []
    floor_y_rest = 0.0
    rest_bmin = np.array([-8.0, 0.0, -8.0], dtype=np.float64)
    rest_bmax = np.array([8.0, 16.0, 8.0], dtype=np.float64)

    for s_idx, t in enumerate(sample_times):
        w_mats, a_mask = evaluate_bone_matrices(model, clip, t)
        w_verts, q_active = skin_mesh_vertices(mesh, w_mats, a_mask)
        if not np.any(q_active):
            continue
        pts_all = w_verts[q_active].reshape(-1, 3)
        q_struct = q_active & struct_quad_mask
        pts_struct = w_verts[q_struct].reshape(-1, 3) if np.any(q_struct) else pts_all
        struct_frames.append(pts_struct)
        full_frames.append(pts_all)
        if s_idx == 0:
            rest_bmin = pts_struct.min(axis=0)
            rest_bmax = pts_struct.max(axis=0)
            floor_y_rest = float(rest_bmin[1])

    if not struct_frames:
        fallback_pts = np.array(
            [[-8.0, 0.0, -8.0], [8.0, 16.0, 8.0]], dtype=np.float64
        )
        struct_frames = [fallback_pts]
        full_frames = [fallback_pts]

    # Center camera on median per-frame structural hero center, adding modest top headroom for tall VFX plumes.
    frame_centers = np.array(
        [0.5 * (pts.min(axis=0) + pts.max(axis=0)) for pts in struct_frames],
        dtype=np.float64,
    )
    center = np.median(frame_centers, axis=0)
    rest_ext = np.maximum(rest_bmax - rest_bmin, 1.0)

    struct_top_p85 = float(np.percentile([float(pts[:, 1].max()) for pts in struct_frames], 85.0))
    full_top_p95 = float(np.percentile([float(pts[:, 1].max()) for pts in full_frames], 95.0))
    extra_top_y = max(0.0, full_top_p95 - struct_top_p85)
    has_tall_plume = extra_top_y > max(1.8, float(rest_ext[1]) * 0.08)
    if has_tall_plume:
        center = center.copy()
        center[1] += min(extra_top_y * 0.42, float(rest_ext[1]) * 0.16)

    tan_half = math.tan(math.radians(fov_deg * 0.5))
    min_floor_dist = float(np.linalg.norm(rest_ext)) * 0.55
    pct = max(50.0, min(100.0, float(percentile)))

    def _frame_required_dist(pts: np.ndarray, target_fill: float, top_headroom: float = 0.0) -> float:
        if pts.shape[0] > 384:
            stride = max(1, pts.shape[0] // 384)
            eval_pts = pts[::stride]
        else:
            eval_pts = pts
        rel = eval_pts - center[None, :]
        denom_x = max(0.1, target_fill * tan_half)
        denom_y = max(0.1, max(0.55, target_fill - top_headroom) * tan_half)
        per_yaw: List[float] = []
        for yaw in yaw_samples:
            _, right, up, forward = _build_camera_basis(center, yaw, pitch_deg, 100.0)
            cx = np.abs(rel @ right)
            cy_raw = rel @ up
            cy = np.where(cy_raw > 0.0, cy_raw * (1.0 + top_headroom), np.abs(cy_raw))
            cz = rel @ forward
            req_x = (cx / denom_x) - cz
            req_y = (cy / denom_y) - cz
            per_yaw.append(max(min_floor_dist, float(max(req_x.max(), req_y.max()))))
        if not per_yaw:
            return min_floor_dist
        if len(per_yaw) >= 4 and pct < 100.0:
            return float(np.percentile(per_yaw, pct))
        return float(max(per_yaw))

    struct_dists = [_frame_required_dist(pts, fill_ratio, top_headroom=0.0) for pts in struct_frames]
    if has_tall_plume:
        vfx_fill = min(0.90, fill_ratio + 0.08)
        full_dists = [_frame_required_dist(pts, vfx_fill, top_headroom=0.12) for pts in full_frames]
    else:
        vfx_fill = min(0.94, fill_ratio + 0.14)
        full_dists = [_frame_required_dist(pts, vfx_fill, top_headroom=0.0) for pts in full_frames]

    if pct >= 100.0:
        chosen_dist = max(max(struct_dists), max(full_dists))
    else:
        st_p = float(np.percentile(struct_dists, pct))
        if has_tall_plume:
            full_p = float(np.percentile(full_dists, 95.0))
            chosen_dist = min(max(st_p, full_p), st_p * 1.28)
        else:
            full_p = float(np.percentile(full_dists, pct))
            chosen_dist = min(max(st_p, full_p), st_p * 1.12)

    horiz_span = max(float(rest_ext[0]), float(rest_ext[2]), 6.0)
    shadow_rx = max(float(rest_ext[0]) * 0.52, horiz_span * 0.34)
    shadow_rz = max(float(rest_ext[2]) * 0.52, horiz_span * 0.34)
    grid_step = 8.0 if horiz_span <= 24.0 else 16.0

    return FramingSpec(
        target=center,
        distance=chosen_dist * 1.03,
        fov_deg=fov_deg,
        floor_y=floor_y_rest,
        shadow_rx=shadow_rx,
        shadow_rz=shadow_rz,
        grid_step=grid_step,
    )


def _srgb_u8_oklab_lightness(rgb_u8: np.ndarray) -> np.ndarray:
    """Fast vectorized Oklab perceptual lightness L from uint8 sRGB (..., 3)."""
    rgb = rgb_u8.astype(np.float64) * (1.0 / 255.0)
    lin = np.where(rgb <= 0.04045, rgb * (1.0 / 12.92), np.power((rgb + 0.055) * (1.0 / 1.055), 2.4))
    r = lin[..., 0]
    g = lin[..., 1]
    b = lin[..., 2]
    l_c = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_c = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_c = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return 0.2104542553 * l_c + 0.7936177850 * m_c - 0.0040720468 * s_c


def analyze_studio_backdrop_metrics(model: LoadedModel) -> Dict[str, Any]:
    """Compute Oklab luminance quantiles, emissive coverage, and adaptive studio backdrop."""
    albedo_samples: List[np.ndarray] = []
    opaque_non_em = 0
    opaque_em = 0
    bright_translucent = 0

    for tex in model.textures:
        arr = tex.rgba[: tex.frame_height, : tex.width]
        alpha = arr[:, :, 3]
        op = alpha >= 128
        op_cnt = int(op.sum())
        if tex.is_emissive:
            opaque_em += op_cnt
            continue
        if op_cnt > 0:
            opaque_non_em += op_cnt
            rgb = arr[op][:, :3]
            if rgb.shape[0] > 4096:
                stride = max(1, rgb.shape[0] // 4096)
                rgb = rgb[::stride]
            albedo_samples.append(rgb)
        semi = (alpha >= 24) & (alpha < 224)
        if np.any(semi):
            semi_L = _srgb_u8_oklab_lightness(arr[semi][:, :3])
            bright_translucent += int((semi_L >= 0.72).sum())
        if tex.emissive_rgba is not None:
            em_arr = tex.emissive_rgba[: tex.frame_height, : tex.width]
            em_op = em_arr[:, :, 3] >= 24
            em_cnt = int(em_op.sum())
            if em_cnt > 0:
                em_L = _srgb_u8_oklab_lightness(em_arr[em_op][:, :3])
                opaque_em += int((em_L >= 0.45).sum())

    l_p50 = 0.5
    l_p90 = 0.5
    l_p95 = 0.5
    if albedo_samples:
        merged = np.concatenate(albedo_samples, axis=0)
        l_vals = _srgb_u8_oklab_lightness(merged)
        l_p50, l_p90, l_p95 = [float(v) for v in np.quantile(l_vals, [0.50, 0.90, 0.95])]

    denom = max(1, opaque_non_em)
    em_ratio = float(opaque_em / denom)
    bright_trans_ratio = float(bright_translucent / denom)

    # Switch to dark_slate whenever median albedo is bright, top highlights/rims are pale white,
    # bright emissive accents exist, or pale translucent halos are present.
    needs_dark_slate = bool(
        l_p50 >= 0.70
        or l_p90 >= 0.88
        or l_p95 >= 0.88
        or em_ratio >= 0.06
        or bright_trans_ratio >= 0.005
    )
    resolved = "dark_slate" if needs_dark_slate else "light"
    return {
        "L_p50": round(l_p50, 4),
        "L_p90": round(l_p90, 4),
        "L_p95": round(l_p95, 4),
        "emissive_ratio": round(em_ratio, 4),
        "bright_translucent_ratio": round(bright_trans_ratio, 4),
        "needs_dark_slate": needs_dark_slate,
        "resolved_backdrop": resolved,
    }


def resolve_studio_backdrop(
    model: LoadedModel, backdrop: str = "auto"
) -> str:
    """Resolve 'auto' | 'light' | 'dark_slate' studio backdrop from model albedo lightness and emissives."""
    mode = str(backdrop or "auto").strip().lower()
    if mode in ("light", "dark_slate"):
        return mode
    return str(analyze_studio_backdrop_metrics(model)["resolved_backdrop"])


class StudioRasterizer:
    """Fast vectorized NumPy nearest-neighbor UV Z-buffer rasterizer."""

    def __init__(self, size: int, backdrop: str = "light") -> None:
        self.size = int(size)
        self.backdrop = (
            str(backdrop).strip().lower()
            if str(backdrop).strip().lower() in ("light", "dark_slate")
            else "light"
        )
        self.px_1d = np.arange(self.size, dtype=np.float32) + np.float32(0.5)
        self.py_1d = np.arange(self.size, dtype=np.float32) + np.float32(0.5)

        # Half-resolution coordinates for smooth anti-aliased studio floor & shadow
        self.floor_size = max(64, self.size // 2)
        f_px = np.arange(self.floor_size, dtype=np.float32) + np.float32(0.5)
        self.f_ndc_x = (f_px / float(self.floor_size)) * 2.0 - 1.0
        self.f_ndc_y = 1.0 - (f_px / float(self.floor_size)) * 2.0

        if self.backdrop == "dark_slate":
            # Refined museum studio radial gradient: #232836 center -> #151822 corners
            gx = np.linspace(-1.0, 1.0, self.floor_size, dtype=np.float32)[None, :]
            gy = np.linspace(-0.85, 1.15, self.floor_size, dtype=np.float32)[:, None]
            rad = np.clip(np.sqrt(gx * gx * 0.85 + gy * gy) / 1.32, 0.0, 1.0)
            rad_smooth = rad * rad * (3.0 - 2.0 * rad)
            inner_rgb = np.array([35.0, 40.0, 54.0], dtype=np.float32)[None, None, :]
            outer_rgb = np.array([21.0, 24.0, 34.0], dtype=np.float32)[None, None, :]
            self.floor_backdrop = (
                inner_rgb * (1.0 - rad_smooth[:, :, None])
                + outer_rgb * rad_smooth[:, :, None]
            ).astype(np.float32)
        else:
            t_y = np.linspace(0.0, 1.0, self.floor_size, dtype=np.float32)[:, None, None]
            top_rgb = np.array([250.0, 251.0, 253.0], dtype=np.float32)[None, None, :]
            bot_rgb = np.array([239.0, 241.0, 246.0], dtype=np.float32)[None, None, :]
            grad = top_rgb * (1.0 - t_y) + bot_rgb * t_y
            self.floor_backdrop = np.broadcast_to(
                grad, (self.floor_size, self.floor_size, 3)
            ).copy()

        key = np.array([0.42, 0.74, -0.52], dtype=np.float64)
        self.key_cam = key / np.linalg.norm(key)
        fill = np.array([-0.62, 0.34, -0.71], dtype=np.float64)
        self.fill_cam = fill / np.linalg.norm(fill)

    def _render_studio_floor(
        self,
        cam_pos: np.ndarray,
        right: np.ndarray,
        up: np.ndarray,
        forward: np.ndarray,
        framing: FramingSpec,
    ) -> np.ndarray:
        buf = self.floor_backdrop.copy()
        tan_half = math.tan(math.radians(framing.fov_deg * 0.5))
        if cam_pos[1] > framing.floor_y + 1e-3:
            ry_row = forward[1] + (self.f_ndc_y * tan_half) * up[1]
            max_dx_y = abs(right[1]) * tan_half
            valid_rows = np.where(ry_row - max_dx_y < -1e-4)[0]
            if valid_rows.size > 0:
                y_start = int(valid_rows[0])
                ny = self.f_ndc_y[y_start:] * tan_half
                nx = self.f_ndc_x * tan_half

                dy = (
                    forward[1] + ny[:, None] * up[1] + nx[None, :] * right[1]
                ).astype(np.float32)
                mask = dy < -1e-4
                if np.any(mask):
                    dx = (
                        forward[0] + ny[:, None] * up[0] + nx[None, :] * right[0]
                    ).astype(np.float32)
                    dz = (
                        forward[2] + ny[:, None] * up[2] + nx[None, :] * right[2]
                    ).astype(np.float32)
                    t_hit = np.where(
                        mask,
                        np.float32(framing.floor_y - cam_pos[1])
                        / np.where(mask, dy, -1.0),
                        0.0,
                    )
                    max_dist = np.float32(framing.distance * 4.5)
                    mask = mask & (t_hit > 0.0) & (t_hit < max_dist)
                    if np.any(mask):
                        fx = np.float32(cam_pos[0]) + t_hit * dx
                        fz = np.float32(cam_pos[2]) + t_hit * dz
                        rx_c = fx - np.float32(framing.target[0])
                        rz_c = fz - np.float32(framing.target[2])

                        srx = np.float32(max(2.0, framing.shadow_rx))
                        srz = np.float32(max(2.0, framing.shadow_rz))
                        d2 = (rx_c / srx) ** 2 + (rz_c / srz) ** 2

                        step = np.float32(framing.grid_step)
                        fade_r = np.float32(max(framing.shadow_rx, framing.shadow_rz) * 2.8)
                        radial_fade = np.exp(
                            -((rx_c * rx_c + rz_c * rz_c) / (fade_r * fade_r))
                        )
                        gx = np.abs(
                            ((rx_c + step * np.float32(0.5)) % step)
                            - step * np.float32(0.5)
                        )
                        gz = np.abs(
                            ((rz_c + step * np.float32(0.5)) % step)
                            - step * np.float32(0.5)
                        )
                        line_w = step * np.float32(0.026)
                        on_line = (gx < line_w) | (gz < line_w)

                        if self.backdrop == "dark_slate":
                            # Subtle #323A4D perspective floor grid + deep soft contact shadow
                            grid_rgb = np.array([50.0, 58.0, 77.0], dtype=np.float32)[None, None, :]
                            grid_alpha = np.where(
                                mask & on_line,
                                np.clip(np.float32(0.68) * radial_fade, 0.0, 0.68),
                                np.float32(0.0),
                            )
                            sub_buf = buf[y_start:, :, :]
                            sub_buf = (
                                sub_buf * (np.float32(1.0) - grid_alpha[:, :, None])
                                + grid_rgb * grid_alpha[:, :, None]
                            )
                            shadow = np.float32(0.32) * np.exp(
                                np.float32(-1.45) * d2
                            ) + np.float32(0.24) * np.exp(np.float32(-4.8) * d2)
                            darken = np.where(
                                mask,
                                np.clip(shadow, 0.0, 0.52),
                                np.float32(0.0),
                            )
                            buf[y_start:, :, :] = sub_buf * (np.float32(1.0) - darken[:, :, None])
                        else:
                            shadow = np.float32(0.16) * np.exp(
                                np.float32(-1.45) * d2
                            ) + np.float32(0.09) * np.exp(np.float32(-4.8) * d2)
                            grid_dark = np.where(
                                on_line, np.float32(0.045) * radial_fade, np.float32(0.0)
                            )
                            darken = np.where(
                                mask,
                                np.clip(shadow + grid_dark, 0.0, 0.30),
                                np.float32(0.0),
                            )
                            buf[y_start:, :, :] *= np.float32(1.0) - darken[:, :, None]

        if self.floor_size == self.size:
            return buf
        up_img = Image.fromarray(
            np.clip(buf, 0.0, 255.0).astype(np.uint8), mode="RGB"
        ).resize((self.size, self.size), Image.Resampling.BILINEAR)
        return np.asarray(up_img, dtype=np.float32).copy()

    def render_frame(
        self,
        model: LoadedModel,
        mesh: CompiledMesh,
        clip: Optional[AnimationClip],
        time_sec: float,
        yaw_deg: float,
        pitch_deg: float,
        framing: FramingSpec,
        frame_idx: Optional[int] = None,
    ) -> np.ndarray:
        size = self.size
        cam_pos, right, up, forward = _build_camera_basis(
            framing.target, yaw_deg, pitch_deg, framing.distance
        )
        color_buf = self._render_studio_floor(cam_pos, right, up, forward, framing)
        if mesh.num_quads == 0:
            return np.clip(color_buf, 0, 255).astype(np.uint8)

        w_mats, a_mask = evaluate_bone_matrices(model, clip, time_sec)
        w_verts, q_active = skin_mesh_vertices(mesh, w_mats, a_mask)
        if not np.any(q_active):
            return np.clip(color_buf, 0, 255).astype(np.uint8)

        active_ids = np.nonzero(q_active)[0]
        wv = w_verts[active_ids]
        uvs = mesh.quad_uvs[active_ids]
        tex_ids = mesh.quad_tex_idx[active_ids]
        ds_flags = mesh.quad_double_sided[active_ids]
        cutout_flags = (
            mesh.quad_alpha_cutout[active_ids]
            if mesh.quad_alpha_cutout.size == mesh.num_quads
            else np.zeros(active_ids.shape[0], dtype=bool)
        )

        # Transform world vertices to camera space (cx=right, cy=up, cz=depth>0)
        rel = wv - cam_pos[None, None, :]
        cx = rel @ right
        cy = rel @ up
        cz = rel @ forward

        # Discard quads behind near plane
        in_front = np.all(cz > 0.2, axis=1)
        if not np.any(in_front):
            return np.clip(color_buf, 0, 255).astype(np.uint8)

        wv = wv[in_front]
        cx = cx[in_front]
        cy = cy[in_front]
        cz = cz[in_front]
        uvs = uvs[in_front]
        tex_ids = tex_ids[in_front]
        ds_flags = ds_flags[in_front]
        cutout_flags = cutout_flags[in_front]

        # World and camera face normals from CCW quad corners (v0, v1, v2)
        e1_w = wv[:, 1, :] - wv[:, 0, :]
        e2_w = wv[:, 2, :] - wv[:, 0, :]
        n_w = np.cross(e1_w, e2_w)
        n_len = np.linalg.norm(n_w, axis=1)
        non_deg = n_len > 1e-8
        if not np.any(non_deg):
            return np.clip(color_buf, 0, 255).astype(np.uint8)

        wv = wv[non_deg]
        cx = cx[non_deg]
        cy = cy[non_deg]
        cz = cz[non_deg]
        uvs = uvs[non_deg]
        tex_ids = tex_ids[non_deg]
        ds_flags = ds_flags[non_deg]
        cutout_flags = cutout_flags[non_deg]
        n_w = n_w[non_deg] / n_len[non_deg, None]

        # Camera-space normal: z < 0 faces camera
        n_c = np.stack([n_w @ right, n_w @ up, n_w @ forward], axis=1)

        # View vector from camera to quad center in world space
        q_center = wv.mean(axis=1)
        view_dot = np.einsum("qi,qi->q", n_w, q_center - cam_pos[None, :])
        front_facing = view_dot < 0.0
        keep = front_facing | ds_flags
        if not np.any(keep):
            return np.clip(color_buf, 0, 255).astype(np.uint8)

        cx = cx[keep]
        cy = cy[keep]
        cz = cz[keep]
        uvs = uvs[keep]
        tex_ids = tex_ids[keep]
        cutout_flags = cutout_flags[keep]
        n_w = n_w[keep]
        n_c = n_c[keep]
        flipped = (~front_facing[keep]) & ds_flags[keep]
        if np.any(flipped):
            n_w = np.where(flipped[:, None], -n_w, n_w)
            n_c = np.where(flipped[:, None], -n_c, n_c)

        # Studio 3-point + hemisphere shading in [0.68, 1.05]
        nd_key = np.clip(n_c @ self.key_cam, 0.0, 1.0)
        nd_fill = np.clip(n_c @ self.fill_cam, 0.0, 1.0)
        hemi = 0.5 + 0.5 * n_w[:, 1]
        rim = ((1.0 - np.clip(-n_c[:, 2], 0.0, 1.0)) ** 2) * np.clip(
            n_w[:, 1] + 0.35, 0.0, 1.0
        )
        shades = np.clip(
            0.66 + 0.25 * nd_key + 0.08 * nd_fill + 0.07 * hemi + 0.05 * rim,
            0.68,
            1.05,
        ).astype(np.float32)
        rim_add = (
            np.clip(rim, 0.0, 1.0).astype(np.float32)[:, None]
            * np.array([14.0, 16.0, 20.0], dtype=np.float32)[None, :]
            if self.backdrop == "dark_slate"
            else None
        )

        # Perspective projection to screen pixels
        f_scale = (size * 0.5) / math.tan(math.radians(framing.fov_deg * 0.5))
        inv_z = (1.0 / cz).astype(np.float32)
        sx = (size * 0.5 + cx * inv_z * f_scale).astype(np.float32)
        sy = (size * 0.5 - cy * inv_z * f_scale).astype(np.float32)

        # Precompute per-texture animated frame offsets
        tex_offsets = [tex.frame_offset(time_sec, frame_idx=frame_idx) for tex in model.textures]

        inv_z_buf = np.zeros((size, size), dtype=np.float32)
        emissive_buf = np.zeros((size, size, 3), dtype=np.float32)
        has_emissive_pixels = False

        px_1d = self.px_1d
        py_1d = self.py_1d

        # Rasterize quads front-to-back for early Z rejection
        q_order = np.argsort(cz.mean(axis=1))
        for qi in q_order:
            tex = model.textures[int(tex_ids[qi])]
            tex_rgba = tex.rgba
            em_rgba = tex.emissive_rgba
            tex_is_em = tex.is_emissive
            tw = tex.width
            fh = tex.frame_height
            f_off = tex_offsets[int(tex_ids[qi])]
            shade = shades[qi]
            is_cutout = bool(cutout_flags[qi])
            q_rim = rim_add[qi] if rim_add is not None else None

            qx = sx[qi]
            qy = sy[qi]
            qiz = inv_z[qi]
            quv = uvs[qi]

            # Two triangles per quad: (0, 1, 2) and (0, 2, 3)
            for i0, i1, i2 in ((0, 1, 2), (0, 2, 3)):
                x0, y0 = float(qx[i0]), float(qy[i0])
                x1, y1 = float(qx[i1]), float(qy[i1])
                x2, y2 = float(qx[i2]), float(qy[i2])

                area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
                if abs(area) < 0.25:
                    continue
                if area < 0.0:
                    x1, x2 = x2, x1
                    y1, y2 = y2, y1
                    i1, i2 = i2, i1
                    area = -area

                xmin = max(0, int(math.floor(min(x0, x1, x2))))
                xmax = min(size, int(math.ceil(max(x0, x1, x2))))
                ymin = max(0, int(math.floor(min(y0, y1, y2))))
                ymax = min(size, int(math.ceil(max(y0, y1, y2))))
                if xmin >= xmax or ymin >= ymax:
                    continue

                xs = px_1d[xmin:xmax][None, :]
                ys = py_1d[ymin:ymax][:, None]

                e0 = (x2 - x1) * (ys - y1) - (y2 - y1) * (xs - x1)
                e1 = (x0 - x2) * (ys - y2) - (y0 - y2) * (xs - x2)
                e2 = (x1 - x0) * (ys - y0) - (y1 - y0) * (xs - x0)

                inside = (e0 >= -1e-3) & (e1 >= -1e-3) & (e2 >= -1e-3)
                if not np.any(inside):
                    continue

                iy, ix = np.nonzero(inside)
                inv_area = np.float32(1.0 / area)
                w0_v = e0[iy, ix] * inv_area
                w1_v = e1[iy, ix] * inv_area
                w2_v = e2[iy, ix] * inv_area

                iz0, iz1, iz2 = qiz[i0], qiz[i1], qiz[i2]
                iz_v = w0_v * iz0 + w1_v * iz1 + w2_v * iz2

                gy = iy + ymin
                gx = ix + xmin
                depth_pass = iz_v > inv_z_buf[gy, gx]
                if not np.any(depth_pass):
                    continue

                if not np.all(depth_pass):
                    gy = gy[depth_pass]
                    gx = gx[depth_pass]
                    iz_v = iz_v[depth_pass]
                    w0_v = w0_v[depth_pass]
                    w1_v = w1_v[depth_pass]
                    w2_v = w2_v[depth_pass]

                u0z = quv[i0, 0] * iz0
                u1z = quv[i1, 0] * iz1
                u2z = quv[i2, 0] * iz2
                v0z = quv[i0, 1] * iz0
                v1z = quv[i1, 1] * iz1
                v2z = quv[i2, 1] * iz2

                u_v = (w0_v * u0z + w1_v * u1z + w2_v * u2z) / iz_v
                v_v = (w0_v * v0z + w1_v * v1z + w2_v * v2z) / iz_v

                tx = np.clip(np.floor(u_v * tw).astype(np.int32), 0, tw - 1)
                ty = f_off + np.clip(np.floor(v_v * fh).astype(np.int32), 0, fh - 1)

                samp = tex_rgba[ty, tx]
                opaque = (samp[:, 3] > 128) if is_cutout else (samp[:, 3] >= 24)
                if not np.any(opaque):
                    continue

                if not np.all(opaque):
                    gy = gy[opaque]
                    gx = gx[opaque]
                    iz_v = iz_v[opaque]
                    tx = tx[opaque]
                    ty = ty[opaque]
                    samp = samp[opaque]

                inv_z_buf[gy, gx] = iz_v

                base_rgb = samp[:, :3].astype(np.float32)
                if tex_is_em:
                    color_buf[gy, gx] = base_rgb
                    emissive_buf[gy, gx] = base_rgb
                    has_emissive_pixels = True
                else:
                    shaded = base_rgb * shade
                    if q_rim is not None:
                        shaded = shaded + q_rim
                    if em_rgba is not None:
                        em_s = em_rgba[ty, tx]
                        em_mask = em_s[:, 3] >= 24
                        if np.any(em_mask):
                            em_rgb = em_s[em_mask, :3].astype(np.float32)
                            shaded[em_mask] = em_rgb
                            emissive_buf[gy[em_mask], gx[em_mask]] = em_rgb
                            has_emissive_pixels = True
                    color_buf[gy, gx] = shaded

        if has_emissive_pixels:
            half_sz = max(64, size // 2)
            em_u8 = np.clip(emissive_buf, 0, 255).astype(np.uint8)
            em_img = Image.fromarray(em_u8, mode="RGB").resize(
                (half_sz, half_sz), Image.Resampling.BILINEAR
            )
            g_tight = em_img.filter(ImageFilter.GaussianBlur(radius=1.4)).resize(
                (size, size), Image.Resampling.BILINEAR
            )
            g_wide = em_img.filter(ImageFilter.GaussianBlur(radius=3.2)).resize(
                (size, size), Image.Resampling.BILINEAR
            )
            is_dark = self.backdrop == "dark_slate"
            bloom = (
                np.asarray(g_tight, dtype=np.float32) * np.float32(0.42 if is_dark else 0.36)
                + np.asarray(g_wide, dtype=np.float32) * np.float32(0.26 if is_dark else 0.22)
            )
            # Crisp 1px additive specular halo on bright sheen/star-glint emissive pixels
            bright_em = np.where(emissive_buf.max(axis=2, keepdims=True) >= np.float32(205.0), emissive_buf, np.float32(0.0))
            if bool(np.any(bright_em > np.float32(1.0))):
                sp_img = Image.fromarray(
                    np.clip(bright_em, 0, 255).astype(np.uint8), mode="RGB"
                ).filter(ImageFilter.GaussianBlur(radius=1.0))
                bloom = bloom + np.asarray(sp_img, dtype=np.float32) * np.float32(0.46 if is_dark else 0.34)
            # Saturation-preserving soft-shoulder tone-mapping on bloomed pixels
            bloom_active = (bloom.max(axis=2, keepdims=True) > np.float32(1.0)) | (
                emissive_buf.max(axis=2, keepdims=True) > np.float32(1.0)
            )
            combined = color_buf + bloom
            max_ch = np.maximum(combined.max(axis=2, keepdims=True), np.float32(1e-5))
            knee = np.float32(220.0)
            excess = np.maximum(max_ch - knee, np.float32(0.0))
            shoulder = np.where(
                max_ch > knee,
                knee + np.float32(34.0) * excess / (excess + np.float32(90.0)),
                max_ch,
            )
            tone_mapped = combined * (shoulder / max_ch)
            color_buf = np.where(bloom_active, tone_mapped, color_buf)

        return np.clip(color_buf, 0.0, 255.0).astype(np.uint8)


def _save_contact_sheet(
    frames_rgb: Sequence[np.ndarray], out_png: Union[str, Path], labels: Optional[Sequence[str]] = None
) -> str:
    if not frames_rgb:
        raise ValueError("Cannot build contact sheet from empty frame sequence")
    n = len(frames_rgb)
    pick_indices = [int(round(i * (n - 1) / 5.0)) for i in range(6)] if n >= 6 else list(range(n))
    h, w = frames_rgb[0].shape[:2]
    tile = min(w, 280)
    cols = 3
    rows = 2
    pad = 8
    header_h = 22
    sheet_w = cols * tile + (cols + 1) * pad
    sheet_h = rows * (tile + header_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (244, 245, 248))
    draw = ImageDraw.Draw(canvas)

    for slot, f_idx in enumerate(pick_indices[:6]):
        r = slot // cols
        c = slot % cols
        x0 = pad + c * (tile + pad)
        y0 = pad + r * (tile + header_h + pad)
        img = Image.fromarray(frames_rgb[f_idx], mode="RGB")
        if w != tile or h != tile:
            img = img.resize((tile, tile), Image.Resampling.NEAREST)
        draw.rectangle(
            [x0 - 1, y0 - 1, x0 + tile, y0 + tile + header_h],
            fill=(255, 255, 255),
            outline=(218, 222, 230),
            width=1,
        )
        canvas.paste(img, (x0, y0))
        lbl = labels[f_idx] if (labels and f_idx < len(labels)) else f"Frame {f_idx + 1}/{n}"
        draw.text((x0 + 8, y0 + tile + 4), lbl, fill=(45, 50, 62))

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return str(out_path)


def _encode_gif(frames_rgb: Sequence[np.ndarray], out_gif: Union[str, Path], fps: int) -> int:
    if not frames_rgb:
        raise ValueError("Cannot encode empty frame sequence to GIF")
    pal_frames: List[Image.Image] = []
    for arr in frames_rgb:
        rgb_img = Image.fromarray(arr, mode="RGB")
        pal_frames.append(
            rgb_img.quantize(
                colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE
            )
        )
    out_path = Path(out_gif)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(20, int(round(1000.0 / max(1, int(fps)))))
    pal_frames[0].save(
        out_path,
        format="GIF",
        save_all=True,
        append_images=pal_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
        disposal=2,
    )
    return out_path.stat().st_size


def _resolve_clip(model: LoadedModel, clip_name: Optional[str]) -> Optional[AnimationClip]:
    if clip_name is None:
        return None
    clean = str(clip_name).strip()
    if clean.lower() in ("", "none", "rest", "rest_pose"):
        return None
    if not model.animations:
        return None
    if clean in model.animations:
        return model.animations[clean]
    low = clean.lower()
    for k, v in model.animations.items():
        if k.lower() == low:
            return v
    if low == "idle":
        for kw in ("idle", "wait", "stand", "breath"):
            for k, v in model.animations.items():
                if kw in k.lower():
                    return v
    if low in ("attack", "action"):
        for kw in (
            "slash_glint",
            "attack",
            "action",
            "divine_flare",
            "activate",
            "inspect",
            "walk_sway",
            "skill_cast",
            "harvest_burst",
            "portal_surge",
            "glide",
        ):
            for k, v in model.animations.items():
                if kw in k.lower():
                    return v
    if model.default_clip and model.default_clip in model.animations:
        return model.animations[model.default_clip]
    return next(iter(model.animations.values()))


def render_studio_png(
    model_path: Union[str, Path],
    out_png: Union[str, Path],
    clip: Optional[str] = None,
    time_sec: float = 0.0,
    yaw_deg: float = 35.0,
    pitch_deg: float = 18.0,
    size: int = 512,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Render a single studio-lit PNG frame with contrast-adaptive backdrop selection."""
    t_start = time.perf_counter()
    model = load_model(model_path)
    mesh = compile_model_mesh(model)
    anim_clip = _resolve_clip(model, clip)
    resolved_bg = resolve_studio_backdrop(model, backdrop)

    framing = compute_auto_framing(
        model,
        mesh,
        anim_clip,
        sample_times=[float(time_sec)],
        yaw_samples=[float(yaw_deg)],
        pitch_deg=pitch_deg,
    )
    rasterizer = StudioRasterizer(size, backdrop=resolved_bg)
    frame = rasterizer.render_frame(
        model, mesh, anim_clip, float(time_sec), float(yaw_deg), float(pitch_deg), framing
    )
    out_p = Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(frame, mode="RGB").save(out_p, format="PNG")
    total_ms = (time.perf_counter() - t_start) * 1000.0
    return {
        "model": model.name,
        "out_png": str(out_p),
        "clip": anim_clip.name if anim_clip else None,
        "backdrop": resolved_bg,
        "size": int(size),
        "total_ms": round(total_ms, 2),
    }


def render_turntable_frames(
    model_path: Union[str, Path],
    clip: Optional[str] = "idle",
    frames: int = 36,
    fps: int = 18,
    size: int = 480,
    pitch_deg: float = 18.0,
    start_yaw_deg: float = 35.0,
    backdrop: str = "auto",
) -> Tuple[List[np.ndarray], List[str], Dict[str, Any]]:
    """Render raw RGB turntable frames with native .mcmeta vertical flipbook stepping."""
    model = load_model(model_path)
    mesh = compile_model_mesh(model)
    anim_clip = _resolve_clip(model, clip)
    resolved_bg = resolve_studio_backdrop(model, backdrop)

    n_frames = max(1, int(frames))
    total_dur = (
        anim_clip.length
        if (anim_clip is not None and anim_clip.length > 1e-4)
        else (n_frames / max(1.0, float(fps)))
    )
    times = [(i / float(n_frames)) * total_dur for i in range(n_frames)]
    yaws = [start_yaw_deg + (360.0 * i / float(n_frames)) for i in range(n_frames)]

    sample_step = max(1, n_frames // 12)
    framing = compute_auto_framing(
        model,
        mesh,
        anim_clip,
        sample_times=times[::sample_step],
        yaw_samples=[start_yaw_deg + k * 30.0 for k in range(12)],
        pitch_deg=pitch_deg,
    )

    rasterizer = StudioRasterizer(size, backdrop=resolved_bg)
    t_render0 = time.perf_counter()
    frames_rgb: List[np.ndarray] = []
    labels: List[str] = []
    for i in range(n_frames):
        frame = rasterizer.render_frame(
            model, mesh, anim_clip, times[i], yaws[i], pitch_deg, framing, frame_idx=i
        )
        frames_rgb.append(frame)
        labels.append(f"f{i + 1:02d} yaw={yaws[i] % 360.0:.0f}deg t={times[i]:.2f}s")
    render_ms = (time.perf_counter() - t_render0) * 1000.0
    meta = {
        "model": model.name,
        "clip": anim_clip.name if anim_clip else None,
        "backdrop": resolved_bg,
        "frames": n_frames,
        "fps": int(fps),
        "size": int(size),
        "render_ms": round(render_ms, 2),
        "ms_per_frame": round(render_ms / n_frames, 2),
    }
    return frames_rgb, labels, meta


def render_action_frames(
    model_path: Union[str, Path],
    clip: Optional[str] = "attack",
    frames: int = 36,
    fps: int = 20,
    size: int = 480,
    yaw_deg: float = 38.0,
    pitch_deg: float = 16.0,
    yaw_pan_deg: float = 18.0,
    backdrop: str = "auto",
) -> Tuple[List[np.ndarray], List[str], Dict[str, Any]]:
    """Render raw RGB dynamic-pan action frames with native .mcmeta flipbook stepping."""
    model = load_model(model_path)
    mesh = compile_model_mesh(model)
    anim_clip = _resolve_clip(model, clip)
    resolved_bg = resolve_studio_backdrop(model, backdrop)

    n_frames = max(1, int(frames))
    clip_len = (
        anim_clip.length
        if (anim_clip is not None and anim_clip.length > 1e-4)
        else (n_frames / max(1.0, float(fps)))
    )
    times = [(i / float(n_frames)) * clip_len for i in range(n_frames)]
    yaws = [
        yaw_deg + 0.5 * yaw_pan_deg * math.sin(2.0 * math.pi * i / float(n_frames))
        for i in range(n_frames)
    ]

    sample_step = max(1, n_frames // 14)
    framing = compute_auto_framing(
        model,
        mesh,
        anim_clip,
        sample_times=times[::sample_step],
        yaw_samples=[yaw_deg - 0.5 * yaw_pan_deg, yaw_deg, yaw_deg + 0.5 * yaw_pan_deg],
        pitch_deg=pitch_deg,
    )

    rasterizer = StudioRasterizer(size, backdrop=resolved_bg)
    t_render0 = time.perf_counter()
    frames_rgb: List[np.ndarray] = []
    labels: List[str] = []
    for i in range(n_frames):
        frame = rasterizer.render_frame(
            model, mesh, anim_clip, times[i], yaws[i], pitch_deg, framing, frame_idx=i
        )
        frames_rgb.append(frame)
        labels.append(f"f{i + 1:02d} t={times[i]:.2f}s yaw={yaws[i]:.0f}deg")
    render_ms = (time.perf_counter() - t_render0) * 1000.0
    meta = {
        "model": model.name,
        "clip": anim_clip.name if anim_clip else None,
        "backdrop": resolved_bg,
        "frames": n_frames,
        "fps": int(fps),
        "size": int(size),
        "render_ms": round(render_ms, 2),
        "ms_per_frame": round(render_ms / n_frames, 2),
    }
    return frames_rgb, labels, meta


def render_turntable_gif(
    model_path: Union[str, Path],
    out_gif: Union[str, Path],
    clip: Optional[str] = "idle",
    frames: int = 36,
    fps: int = 18,
    size: int = 480,
    pitch_deg: float = 18.0,
    start_yaw_deg: float = 35.0,
    contact_png: Optional[Union[str, Path]] = None,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Render a smooth 360-degree studio turntable GIF for a .bbmodel or .json model."""
    t_start = time.perf_counter()
    frames_rgb, labels, meta = render_turntable_frames(
        model_path,
        clip=clip,
        frames=frames,
        fps=fps,
        size=size,
        pitch_deg=pitch_deg,
        start_yaw_deg=start_yaw_deg,
        backdrop=backdrop,
    )
    gif_bytes = _encode_gif(frames_rgb, out_gif, fps)
    contact_out = (
        _save_contact_sheet(frames_rgb, contact_png, labels) if contact_png else None
    )
    total_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        **meta,
        "out_gif": str(out_gif),
        "total_ms": round(total_ms, 2),
        "gif_bytes": gif_bytes,
        "contact_png": contact_out,
    }


def render_action_gif(
    model_path: Union[str, Path],
    out_gif: Union[str, Path],
    clip: Optional[str] = "attack",
    frames: int = 36,
    fps: int = 20,
    size: int = 480,
    yaw_deg: float = 38.0,
    pitch_deg: float = 16.0,
    yaw_pan_deg: float = 18.0,
    contact_png: Optional[Union[str, Path]] = None,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Render a 3/4 dynamic-pan combat/skill action GIF evaluating real keyframes."""
    t_start = time.perf_counter()
    frames_rgb, labels, meta = render_action_frames(
        model_path,
        clip=clip,
        frames=frames,
        fps=fps,
        size=size,
        yaw_deg=yaw_deg,
        pitch_deg=pitch_deg,
        yaw_pan_deg=yaw_pan_deg,
        backdrop=backdrop,
    )
    gif_bytes = _encode_gif(frames_rgb, out_gif, fps)
    contact_out = (
        _save_contact_sheet(frames_rgb, contact_png, labels) if contact_png else None
    )
    total_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        **meta,
        "out_gif": str(out_gif),
        "total_ms": round(total_ms, 2),
        "gif_bytes": gif_bytes,
        "contact_png": contact_out,
    }


def render_multi_stage_gif(
    model_paths: Sequence[Union[str, Path]],
    out_gif: Union[str, Path],
    frames_per_stage: int = 10,
    fps: int = 12,
    size: int = 480,
    rotate_360: bool = True,
    pitch_deg: float = 20.0,
    start_yaw_deg: float = 35.0,
    contact_png: Optional[Union[str, Path]] = None,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Render a multi-stage growth/progression GIF with unified framing across stages."""
    if not model_paths:
        raise ValueError("model_paths must contain at least one model path")
    t_start = time.perf_counter()
    loaded = [load_model(p) for p in model_paths]
    meshes = [compile_model_mesh(m) for m in loaded]
    resolved_bg = resolve_studio_backdrop(loaded[-1], backdrop)

    # Compute unified AABB across all stages so growth scale is consistent
    bmin = np.array([1e9, 1e9, 1e9], dtype=np.float64)
    bmax = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
    found_any = False
    for m, mesh in zip(loaded, meshes):
        w_mats, a_mask = evaluate_bone_matrices(m, None, 0.0)
        w_verts, q_active = skin_mesh_vertices(mesh, w_mats, a_mask)
        if not np.any(q_active):
            continue
        pts = w_verts[q_active].reshape(-1, 3)
        bmin = np.minimum(bmin, pts.min(axis=0))
        bmax = np.maximum(bmax, pts.max(axis=0))
        found_any = True

    if not found_any:
        bmin = np.array([0.0, 0.0, 0.0], dtype=np.float64)
        bmax = np.array([16.0, 16.0, 16.0], dtype=np.float64)

    center = 0.5 * (bmin + bmax)
    ext = np.maximum(bmax - bmin, 1.0)
    corners = np.array(
        [
            [x, y, z]
            for x in (bmin[0], bmax[0])
            for y in (bmin[1], bmax[1])
            for z in (bmin[2], bmax[2])
        ],
        dtype=np.float64,
    )
    fov_deg = 34.0
    tan_half = math.tan(math.radians(fov_deg * 0.5))
    max_req = float(np.linalg.norm(ext)) * 1.4
    yaw_check = (
        [start_yaw_deg + k * 30.0 for k in range(12)]
        if rotate_360
        else [start_yaw_deg]
    )
    for yaw in yaw_check:
        _, right, up, forward = _build_camera_basis(center, yaw, pitch_deg, 100.0)
        rel = corners - center[None, :]
        req_x = (np.abs(rel @ right) / (0.76 * tan_half)) - (rel @ forward)
        req_y = (np.abs(rel @ up) / (0.76 * tan_half)) - (rel @ forward)
        max_req = max(max_req, float(max(req_x.max(), req_y.max())))

    horiz = max(float(ext[0]), float(ext[2]), 6.0)
    framing = FramingSpec(
        target=center,
        distance=max_req * 1.04,
        fov_deg=fov_deg,
        floor_y=float(bmin[1]),
        shadow_rx=max(float(ext[0]) * 0.55, horiz * 0.36),
        shadow_rz=max(float(ext[2]) * 0.55, horiz * 0.36),
        grid_step=8.0 if horiz <= 24.0 else 16.0,
    )

    n_per = max(1, int(frames_per_stage))
    total_frames = n_per * len(loaded)
    rasterizer = StudioRasterizer(size, backdrop=resolved_bg)
    t_render0 = time.perf_counter()
    frames_rgb: List[np.ndarray] = []
    labels: List[str] = []

    frame_idx = 0
    for s_idx, (m, mesh) in enumerate(zip(loaded, meshes)):
        clip_obj = _resolve_clip(m, m.default_clip)
        for local_i in range(n_per):
            yaw = (
                start_yaw_deg + (360.0 * frame_idx / float(total_frames))
                if rotate_360
                else start_yaw_deg
            )
            t_sec = frame_idx / max(1.0, float(fps))
            frame = rasterizer.render_frame(
                m, mesh, clip_obj, t_sec, yaw, pitch_deg, framing
            )
            frames_rgb.append(frame)
            labels.append(f"stage {s_idx + 1}/{len(loaded)} yaw={yaw % 360.0:.0f}deg")
            frame_idx += 1
    render_ms = (time.perf_counter() - t_render0) * 1000.0

    gif_bytes = _encode_gif(frames_rgb, out_gif, fps)
    contact_out = (
        _save_contact_sheet(frames_rgb, contact_png, labels) if contact_png else None
    )
    total_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        "stages": len(loaded),
        "out_gif": str(out_gif),
        "backdrop": resolved_bg,
        "frames": total_frames,
        "fps": int(fps),
        "size": int(size),
        "render_ms": round(render_ms, 2),
        "ms_per_frame": round(render_ms / total_frames, 2),
        "total_ms": round(total_ms, 2),
        "gif_bytes": gif_bytes,
        "contact_png": contact_out,
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_bb_renderer",
        description="Pure-Python Blockbench .bbmodel and Minecraft 3D .json GIF renderer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_turn = sub.add_parser("turntable", help="Render 360-degree studio turntable GIF.")
    p_turn.add_argument("model_path", help="Path to .bbmodel or Minecraft 3D .json")
    p_turn.add_argument("out_gif", help="Output .gif path")
    p_turn.add_argument("--clip", default="idle", help="Animation clip name (or 'none' for rest pose)")
    p_turn.add_argument("--frames", type=int, default=36)
    p_turn.add_argument("--fps", type=int, default=18)
    p_turn.add_argument("--size", type=int, default=480)
    p_turn.add_argument("--pitch", type=float, default=18.0)
    p_turn.add_argument("--start-yaw", type=float, default=35.0)
    p_turn.add_argument("--contact-png", default=None)
    p_turn.add_argument("--backdrop", default="auto", choices=("auto", "light", "dark_slate"))

    p_act = sub.add_parser("action", help="Render 3/4 dynamic-pan action clip GIF.")
    p_act.add_argument("model_path", help="Path to .bbmodel or Minecraft 3D .json")
    p_act.add_argument("out_gif", help="Output .gif path")
    p_act.add_argument("--clip", default="attack", help="Animation clip name (or 'none' for rest pose)")
    p_act.add_argument("--frames", type=int, default=36)
    p_act.add_argument("--fps", type=int, default=20)
    p_act.add_argument("--size", type=int, default=480)
    p_act.add_argument("--yaw", type=float, default=38.0)
    p_act.add_argument("--pitch", type=float, default=16.0)
    p_act.add_argument("--yaw-pan", type=float, default=18.0)
    p_act.add_argument("--contact-png", default=None)
    p_act.add_argument("--backdrop", default="auto", choices=("auto", "light", "dark_slate"))

    p_stg = sub.add_parser("stages", help="Render multi-stage growth/progression GIF.")
    p_stg.add_argument("out_gif", help="Output .gif path")
    p_stg.add_argument("model_paths", nargs="+", help="Ordered stage model paths")
    p_stg.add_argument("--frames-per-stage", type=int, default=10)
    p_stg.add_argument("--fps", type=int, default=12)
    p_stg.add_argument("--size", type=int, default=480)
    p_stg.add_argument("--no-rotate", action="store_true")
    p_stg.add_argument("--pitch", type=float, default=20.0)
    p_stg.add_argument("--start-yaw", type=float, default=35.0)
    p_stg.add_argument("--contact-png", default=None)
    p_stg.add_argument("--backdrop", default="auto", choices=("auto", "light", "dark_slate"))

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    if args.command == "turntable":
        res = render_turntable_gif(
            args.model_path,
            args.out_gif,
            clip=args.clip,
            frames=args.frames,
            fps=args.fps,
            size=args.size,
            pitch_deg=args.pitch,
            start_yaw_deg=args.start_yaw,
            contact_png=args.contact_png,
            backdrop=args.backdrop,
        )
    elif args.command == "action":
        res = render_action_gif(
            args.model_path,
            args.out_gif,
            clip=args.clip,
            frames=args.frames,
            fps=args.fps,
            size=args.size,
            yaw_deg=args.yaw,
            pitch_deg=args.pitch,
            yaw_pan_deg=args.yaw_pan,
            contact_png=args.contact_png,
            backdrop=args.backdrop,
        )
    else:
        res = render_multi_stage_gif(
            args.model_paths,
            args.out_gif,
            frames_per_stage=args.frames_per_stage,
            fps=args.fps,
            size=args.size,
            rotate_360=not args.no_rotate,
            pitch_deg=args.pitch,
            start_yaw_deg=args.start_yaw,
            contact_png=args.contact_png,
            backdrop=args.backdrop,
        )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

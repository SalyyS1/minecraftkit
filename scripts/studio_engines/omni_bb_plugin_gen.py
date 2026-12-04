#!/usr/bin/env python3
"""Official Blockbench Desktop plugin generator and GeckoLib 4 / AzureLib exporter.

Provides two standalone capabilities in pure Python (100% ASCII):
1. export_blockbench_plugin(out_js_path): emits omni_studio_bb_plugin.js following
   JannisX11/blockbench-plugins conventions with 5 interactive Blockbench actions.
2. export_geckolib_bundle(bbmodel_path, out_dir): converts Blockbench v4.x/v5.x
   .bbmodel files into GeckoLib 4 / AzureLib / Bedrock geometry (1.12.0),
   animation (1.8.0), and diffuse/emissive PNG textures, with schema validation.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

PLUGIN_ID = "omni_studio_assistant"
PLUGIN_VERSION = "1.0.0"
PLUGIN_FILENAME = "omni_studio_bb_plugin.js"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
VALID_FACES = ("north", "east", "south", "west", "up", "down")
VALID_CHANNELS = ("rotation", "position", "scale")
VALID_LERP_MODES = ("linear", "catmullrom")

PLUGIN_ACTION_IDS: Tuple[str, ...] = (
    "omni_traveling_wave",
    "omni_limb_ik_footplant",
    "omni_uv_bleed_guard",
    "omni_obb_zfight_inspector",
    "omni_preset_importer",
)

_IDENTIFIER_RE = re.compile(r"[^a-z0-9_]+")


def _clean_float(value: float, digits: int = 4) -> float:
    rounded = round(float(value), digits)
    return 0.0 if rounded == 0.0 else rounded


def _sanitize_model_id(raw_name: str) -> str:
    cleaned = _IDENTIFIER_RE.sub("_", raw_name.strip().lower()).strip("_")
    return cleaned or "omni_model"


def _parse_numeric_or_molang(raw: Any) -> Union[float, str]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return _clean_float(float(raw))
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return 0.0
        try:
            return _clean_float(float(text))
        except ValueError:
            return text
    return 0.0


def _negate_scalar_or_molang(val: Union[float, str]) -> Union[float, str]:
    if isinstance(val, (int, float)):
        return _clean_float(-float(val))
    text = str(val).strip()
    if text.startswith("-(") and text.endswith(")"):
        return text[2:-1]
    return f"-({text})"


def bb_pivot_to_bedrock(origin: Sequence[float]) -> List[float]:
    """Convert a Blockbench [x, y, z] pivot/origin to Bedrock/GeckoLib space (negated X)."""
    ox = float(origin[0]) if len(origin) > 0 else 0.0
    oy = float(origin[1]) if len(origin) > 1 else 0.0
    oz = float(origin[2]) if len(origin) > 2 else 0.0
    return [_clean_float(-ox), _clean_float(oy), _clean_float(oz)]


def bb_cube_to_bedrock_origin_size(
    bb_from: Sequence[float],
    bb_to: Sequence[float],
) -> Tuple[List[float], List[float]]:
    """Convert Blockbench cube [from, to] corners into Bedrock [origin, size].

    Because Bedrock flips the X axis relative to Blockbench, the X interval
    [from_x, to_x] maps to [-to_x, -from_x], so origin.x = -max(from_x, to_x).
    """
    fx, fy, fz = float(bb_from[0]), float(bb_from[1]), float(bb_from[2])
    tx, ty, tz = float(bb_to[0]), float(bb_to[1]), float(bb_to[2])
    min_x, max_x = (fx, tx) if fx <= tx else (tx, fx)
    min_y, max_y = (fy, ty) if fy <= ty else (ty, fy)
    min_z, max_z = (fz, tz) if fz <= tz else (tz, fz)
    origin = [_clean_float(-max_x), _clean_float(min_y), _clean_float(min_z)]
    size = [
        _clean_float(max_x - min_x),
        _clean_float(max_y - min_y),
        _clean_float(max_z - min_z),
    ]
    return origin, size


def bb_rotation_to_bedrock(rot: Sequence[float]) -> List[float]:
    """Convert Blockbench Euler rotation [rx, ry, rz] (deg) to Bedrock/GeckoLib [-rx, -ry, rz]."""
    rx = float(rot[0]) if len(rot) > 0 else 0.0
    ry = float(rot[1]) if len(rot) > 1 else 0.0
    rz = float(rot[2]) if len(rot) > 2 else 0.0
    return [_clean_float(-rx), _clean_float(-ry), _clean_float(rz)]


def bb_position_to_bedrock(pos: Sequence[float]) -> List[float]:
    """Convert Blockbench translation [px, py, pz] to Bedrock/GeckoLib [-px, py, pz]."""
    px = float(pos[0]) if len(pos) > 0 else 0.0
    py = float(pos[1]) if len(pos) > 1 else 0.0
    pz = float(pos[2]) if len(pos) > 2 else 0.0
    return [_clean_float(-px), _clean_float(py), _clean_float(pz)]


def _convert_anim_datapoint(channel: str, point: Dict[str, Any]) -> List[Union[float, str]]:
    x = _parse_numeric_or_molang(point.get("x", 0.0))
    y = _parse_numeric_or_molang(point.get("y", 0.0))
    z = _parse_numeric_or_molang(point.get("z", 0.0))
    if channel == "rotation":
        return [_negate_scalar_or_molang(x), _negate_scalar_or_molang(y), z]
    if channel == "position":
        return [_negate_scalar_or_molang(x), y, z]
    return [x, y, z]


def _convert_cube_uv(
    element: Dict[str, Any],
    model_box_uv: bool,
) -> Union[List[float], Dict[str, Dict[str, Any]]]:
    use_box_uv = bool(element.get("box_uv", model_box_uv))
    if use_box_uv and isinstance(element.get("uv_offset"), (list, tuple)) and len(element["uv_offset"]) >= 2:
        u0, v0 = element["uv_offset"][0], element["uv_offset"][1]
        return [_clean_float(float(u0)), _clean_float(float(v0))]

    faces_raw = element.get("faces")
    if isinstance(faces_raw, dict):
        per_face: Dict[str, Dict[str, Any]] = {}
        for face_name in VALID_FACES:
            face = faces_raw.get(face_name)
            if not isinstance(face, dict):
                continue
            if face.get("texture") is None:
                continue
            uv = face.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            u1, v1, u2, v2 = float(uv[0]), float(uv[1]), float(uv[2]), float(uv[3])
            if face_name == "up":
                entry: Dict[str, Any] = {
                    "uv": [_clean_float(u2), _clean_float(v2)],
                    "uv_size": [_clean_float(u1 - u2), _clean_float(v1 - v2)],
                }
            elif face_name == "down":
                entry = {
                    "uv": [_clean_float(u2), _clean_float(v1)],
                    "uv_size": [_clean_float(u1 - u2), _clean_float(v2 - v1)],
                }
            else:
                entry = {
                    "uv": [_clean_float(u1), _clean_float(v1)],
                    "uv_size": [_clean_float(u2 - u1), _clean_float(v2 - v1)],
                }
            face_rot = face.get("rotation")
            if isinstance(face_rot, (int, float)) and int(face_rot) in (90, 180, 270):
                entry["uv_rotation"] = int(face_rot)
            per_face[face_name] = entry
        if per_face:
            return per_face

    if isinstance(element.get("uv_offset"), (list, tuple)) and len(element["uv_offset"]) >= 2:
        return [
            _clean_float(float(element["uv_offset"][0])),
            _clean_float(float(element["uv_offset"][1])),
        ]
    return [0.0, 0.0]


def _decode_texture_png(texture_entry: Dict[str, Any]) -> Optional[bytes]:
    source = texture_entry.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    payload = source.strip()
    if "," in payload and payload.lower().startswith("data:"):
        payload = payload.split(",", 1)[1]
    try:
        raw = base64.b64decode(payload, validate=False)
    except Exception:
        return None
    if not raw.startswith(PNG_SIGNATURE) or len(raw) < 24:
        return None
    return raw


def _read_png_dimensions(raw: bytes) -> Optional[Tuple[int, int]]:
    if not raw.startswith(PNG_SIGNATURE) or len(raw) < 24:
        return None
    if raw[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", raw[16:24])
    return int(width), int(height)


def _is_emissive_texture(texture_entry: Dict[str, Any]) -> bool:
    render_mode = str(texture_entry.get("render_mode", "")).strip().lower()
    if render_mode == "emissive":
        return True
    for key in ("name", "path"):
        val = str(texture_entry.get(key, "")).strip().lower()
        if val.endswith("_e.png") or val.endswith("_emissive.png"):
            return True
    return False


def _format_time_key(t: float) -> str:
    val = _clean_float(t, 4)
    text = f"{val:.4f}".rstrip("0")
    if text.endswith("."):
        text += "0"
    return text


def _build_group_lookup(bbmodel: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    groups_list = bbmodel.get("groups")
    if isinstance(groups_list, list):
        for grp in groups_list:
            if isinstance(grp, dict) and isinstance(grp.get("uuid"), str):
                lookup[grp["uuid"]] = grp
    return lookup


def convert_bbmodel_to_geckolib(
    bbmodel: Dict[str, Any],
    model_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, bytes]]:
    """Convert an in-memory Blockbench .bbmodel dict to GeckoLib 4 / AzureLib artifacts.

    Returns (geo_json_dict, animation_json_dict, textures_by_filename).
    """
    raw_name = (
        model_name
        or str(bbmodel.get("model_identifier") or "").strip()
        or str(bbmodel.get("name") or "").strip()
        or "omni_model"
    )
    model_id = _sanitize_model_id(raw_name)

    meta = bbmodel.get("meta") if isinstance(bbmodel.get("meta"), dict) else {}
    model_box_uv = bool(meta.get("box_uv", False))

    textures_raw = bbmodel.get("textures") if isinstance(bbmodel.get("textures"), list) else []
    textures_out: Dict[str, bytes] = {}
    diffuse_dims: Optional[Tuple[int, int]] = None
    for tex in textures_raw:
        if not isinstance(tex, dict):
            continue
        png_bytes = _decode_texture_png(tex)
        if png_bytes is None:
            continue
        if _is_emissive_texture(tex):
            emissive_key = f"{model_id}_e.png"
            if emissive_key not in textures_out:
                textures_out[emissive_key] = png_bytes
        else:
            diffuse_key = f"{model_id}.png"
            if diffuse_key not in textures_out:
                textures_out[diffuse_key] = png_bytes
                diffuse_dims = _read_png_dimensions(png_bytes)

    res = bbmodel.get("resolution") if isinstance(bbmodel.get("resolution"), dict) else {}
    tex_w = int(res.get("width") or (diffuse_dims[0] if diffuse_dims else 64))
    tex_h = int(res.get("height") or (diffuse_dims[1] if diffuse_dims else 64))
    tex_w = max(1, tex_w)
    tex_h = max(1, tex_h)

    elements_by_uuid: Dict[str, Dict[str, Any]] = {}
    for elem in bbmodel.get("elements", []):
        if not isinstance(elem, dict):
            continue
        elem_type = str(elem.get("type", "cube")).lower()
        if elem_type not in ("cube", ""):
            continue
        uid = elem.get("uuid")
        if isinstance(uid, str):
            elements_by_uuid[uid] = elem

    group_lookup = _build_group_lookup(bbmodel)
    bones: List[Dict[str, Any]] = []
    used_bone_names: set[str] = set()
    uuid_to_bone_name: Dict[str, str] = {}
    raw_name_to_bone_name: Dict[str, str] = {}
    placed_element_uuids: set[str] = set()

    def alloc_bone_name(candidate: str) -> str:
        base = candidate.strip() or "bone"
        if base not in used_bone_names:
            used_bone_names.add(base)
            return base
        idx = 2
        while f"{base}_{idx}" in used_bone_names:
            idx += 1
        final = f"{base}_{idx}"
        used_bone_names.add(final)
        return final

    def convert_cube(elem: Dict[str, Any], bone_pivot_bb: Sequence[float]) -> Dict[str, Any]:
        bb_from = elem.get("from", [0.0, 0.0, 0.0])
        bb_to = elem.get("to", [1.0, 1.0, 1.0])
        origin, size = bb_cube_to_bedrock_origin_size(bb_from, bb_to)
        inflate = _clean_float(float(elem.get("inflate", 0.0) or 0.0))
        cube_rot_bb = elem.get("rotation", [0.0, 0.0, 0.0]) or [0.0, 0.0, 0.0]
        cube_rot = bb_rotation_to_bedrock(cube_rot_bb)
        cube_origin_bb = elem.get("origin", bone_pivot_bb) or bone_pivot_bb
        cube_pivot = bb_pivot_to_bedrock(cube_origin_bb)
        uv = _convert_cube_uv(elem, model_box_uv)

        cube_doc: Dict[str, Any] = {
            "origin": origin,
            "size": size,
            "inflate": inflate,
            "pivot": cube_pivot,
            "rotation": cube_rot,
            "uv": uv,
        }
        if bool(elem.get("mirror_uv", False)) and isinstance(uv, list):
            cube_doc["mirror"] = True
        return cube_doc

    def walk_group(node: Dict[str, Any], parent_name: Optional[str]) -> None:
        raw_bname = str(node.get("name") or "bone")
        bone_name = alloc_bone_name(raw_bname)
        uid = node.get("uuid")
        if isinstance(uid, str):
            uuid_to_bone_name[uid] = bone_name
        raw_name_to_bone_name.setdefault(raw_bname, bone_name)

        origin_bb = node.get("origin", [0.0, 0.0, 0.0]) or [0.0, 0.0, 0.0]
        pivot = bb_pivot_to_bedrock(origin_bb)
        rot_bb = node.get("rotation")
        bone_doc: Dict[str, Any] = {
            "name": bone_name,
            "pivot": pivot,
        }
        if parent_name is not None:
            bone_doc["parent"] = parent_name
        if isinstance(rot_bb, (list, tuple)) and len(rot_bb) >= 3:
            rot_bed = bb_rotation_to_bedrock(rot_bb)
            if any(abs(v) > 1e-6 for v in rot_bed):
                bone_doc["rotation"] = rot_bed

        cubes: List[Dict[str, Any]] = []
        child_groups: List[Dict[str, Any]] = []
        for child in node.get("children", []):
            if isinstance(child, str):
                if child in elements_by_uuid:
                    placed_element_uuids.add(child)
                    cubes.append(convert_cube(elements_by_uuid[child], origin_bb))
                elif child in group_lookup:
                    child_groups.append(group_lookup[child])
            elif isinstance(child, dict):
                if "children" in child or child.get("type") == "group" or "origin" in child:
                    child_groups.append(child)

        bone_doc["cubes"] = cubes
        bones.append(bone_doc)

        for cg in child_groups:
            walk_group(cg, bone_name)

    top_level_cubes: List[Dict[str, Any]] = []
    for entry in bbmodel.get("outliner", []):
        if isinstance(entry, dict):
            walk_group(entry, None)
        elif isinstance(entry, str):
            if entry in elements_by_uuid:
                placed_element_uuids.add(entry)
                top_level_cubes.append(convert_cube(elements_by_uuid[entry], [0.0, 0.0, 0.0]))
            elif entry in group_lookup:
                walk_group(group_lookup[entry], None)

    for uid, elem in elements_by_uuid.items():
        if uid not in placed_element_uuids:
            top_level_cubes.append(convert_cube(elem, [0.0, 0.0, 0.0]))

    if top_level_cubes:
        root_name = alloc_bone_name("root")
        bones.insert(
            0,
            {
                "name": root_name,
                "pivot": [0.0, 0.0, 0.0],
                "cubes": top_level_cubes,
            },
        )
    elif not bones:
        bones.append(
            {
                "name": "root",
                "pivot": [0.0, 0.0, 0.0],
                "cubes": [],
            }
        )

    vb = bbmodel.get("visible_box")
    if isinstance(vb, (list, tuple)) and len(vb) >= 2:
        vb_w = _clean_float(max(1.0, float(vb[0])))
        vb_h = _clean_float(max(1.0, float(vb[1])))
        vb_y_raw = float(vb[2]) if len(vb) >= 3 else 0.0
        vb_offset_y = _clean_float(vb_y_raw if abs(vb_y_raw) > 1e-6 else vb_h / 2.0)
    else:
        vb_w, vb_h, vb_offset_y = 2.0, 2.0, 1.0

    geo_doc: Dict[str, Any] = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{model_id}",
                    "texture_width": tex_w,
                    "texture_height": tex_h,
                    "visible_bounds_width": vb_w,
                    "visible_bounds_height": vb_h,
                    "visible_bounds_offset": [0.0, vb_offset_y, 0.0],
                },
                "bones": bones,
            }
        ],
    }

    animations_out: Dict[str, Any] = {}
    for anim in bbmodel.get("animations", []):
        if not isinstance(anim, dict):
            continue
        raw_anim_name = str(anim.get("name") or "idle").strip()
        if raw_anim_name.startswith("animation."):
            anim_key = raw_anim_name
        else:
            anim_key = f"animation.{model_id}.{_sanitize_model_id(raw_anim_name)}"

        loop_raw = anim.get("loop", "once")
        if loop_raw is True or str(loop_raw).lower() == "loop":
            loop_val: Union[bool, str] = True
        elif str(loop_raw).lower() in ("hold", "hold_on_last_frame"):
            loop_val = "hold_on_last_frame"
        else:
            loop_val = False

        max_time = 0.0
        anim_bones: Dict[str, Dict[str, Dict[str, Any]]] = {}
        animators = anim.get("animators") if isinstance(anim.get("animators"), dict) else {}
        for anim_uid, animator in animators.items():
            if not isinstance(animator, dict):
                continue
            if str(animator.get("type", "bone")).lower() != "bone":
                continue
            bone_name = uuid_to_bone_name.get(str(anim_uid))
            if bone_name is None:
                cand_name = str(animator.get("name") or "").strip()
                bone_name = raw_name_to_bone_name.get(cand_name, cand_name)
            if not bone_name:
                continue

            keyframes = animator.get("keyframes")
            if not isinstance(keyframes, list) or not keyframes:
                continue

            by_channel: Dict[str, List[Tuple[float, Dict[str, Any]]]] = {}
            for kf in keyframes:
                if not isinstance(kf, dict):
                    continue
                channel = str(kf.get("channel") or "").strip().lower()
                if channel not in VALID_CHANNELS:
                    continue
                t = max(0.0, float(kf.get("time", 0.0) or 0.0))
                if t > max_time:
                    max_time = t
                dps = kf.get("data_points")
                if not isinstance(dps, list) or not dps:
                    continue
                interp = str(kf.get("interpolation") or "linear").strip().lower()
                lerp_mode = "catmullrom" if interp in ("catmullrom", "bezier") else "linear"

                if len(dps) >= 2 and isinstance(dps[0], dict) and isinstance(dps[1], dict):
                    kf_payload: Dict[str, Any] = {
                        "pre": _convert_anim_datapoint(channel, dps[0]),
                        "post": _convert_anim_datapoint(channel, dps[1]),
                        "lerp_mode": lerp_mode,
                    }
                elif isinstance(dps[0], dict):
                    kf_payload = {
                        "post": _convert_anim_datapoint(channel, dps[0]),
                        "lerp_mode": lerp_mode,
                    }
                else:
                    continue
                by_channel.setdefault(channel, []).append((t, kf_payload))

            if by_channel:
                bone_channels: Dict[str, Dict[str, Any]] = {}
                for channel_name in VALID_CHANNELS:
                    entries = by_channel.get(channel_name)
                    if not entries:
                        continue
                    entries.sort(key=lambda item: item[0])
                    channel_map: Dict[str, Any] = {}
                    for t_val, payload in entries:
                        channel_map[_format_time_key(t_val)] = payload
                    bone_channels[channel_name] = channel_map
                if bone_channels:
                    anim_bones[bone_name] = bone_channels

        anim_length_raw = anim.get("length")
        anim_length = _clean_float(float(anim_length_raw)) if anim_length_raw is not None else _clean_float(max_time)
        if anim_length <= 0.0 and max_time > 0.0:
            anim_length = _clean_float(max_time)

        animations_out[anim_key] = {
            "loop": loop_val,
            "animation_length": anim_length,
            "bones": anim_bones,
        }

    anim_doc: Dict[str, Any] = {
        "format_version": "1.8.0",
        "animations": animations_out,
    }

    return geo_doc, anim_doc, textures_out


def _is_vec3(val: Any, allow_molang: bool = False) -> bool:
    if not isinstance(val, list) or len(val) != 3:
        return False
    for item in val:
        if isinstance(item, bool):
            return False
        if isinstance(item, (int, float)):
            if not math.isfinite(float(item)):
                return False
        elif allow_molang and isinstance(item, str) and item.strip():
            continue
        else:
            return False
    return True


def validate_geckolib_bundle(
    geo_path: Union[Path, str, Dict[str, Any]],
    anim_path: Optional[Union[Path, str]] = None,
    texture_dir: Optional[Union[Path, str]] = None,
) -> Dict[str, Any]:
    """Programmatically validate GeckoLib 4 / AzureLib .geo.json, .animation.json, and PNGs."""
    errors: List[str] = []
    warnings: List[str] = []

    if isinstance(geo_path, dict):
        bundle = geo_path
        resolved_geo = Path(bundle["geo_path"])
        resolved_anim = Path(bundle["animation_path"]) if bundle.get("animation_path") else None
        resolved_tex_dir = Path(bundle["out_dir"]) if bundle.get("out_dir") else resolved_geo.parent
    else:
        resolved_geo = Path(geo_path)
        resolved_anim = Path(anim_path) if anim_path is not None else None
        resolved_tex_dir = Path(texture_dir) if texture_dir is not None else resolved_geo.parent

    bone_names: set[str] = set()
    bone_count = 0
    cube_count = 0
    animation_count = 0
    keyframe_count = 0
    tex_w = 0
    tex_h = 0
    model_id = ""

    if not resolved_geo.is_file():
        errors.append(f"Missing geometry file: {resolved_geo}")
    else:
        try:
            geo_doc = json.loads(resolved_geo.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {resolved_geo}: {exc}")
            geo_doc = None

        if isinstance(geo_doc, dict):
            if geo_doc.get("format_version") != "1.12.0":
                errors.append(
                    f"Expected geo format_version '1.12.0', got {geo_doc.get('format_version')!r}"
                )
            geoms = geo_doc.get("minecraft:geometry")
            if not isinstance(geoms, list) or not geoms:
                errors.append("minecraft:geometry must be a non-empty list.")
            else:
                for g_idx, geom in enumerate(geoms):
                    if not isinstance(geom, dict):
                        errors.append(f"minecraft:geometry[{g_idx}] must be an object.")
                        continue
                    desc = geom.get("description")
                    if not isinstance(desc, dict):
                        errors.append(f"minecraft:geometry[{g_idx}] missing description object.")
                    else:
                        ident = desc.get("identifier")
                        if not isinstance(ident, str) or not ident.startswith("geometry."):
                            errors.append(f"Invalid geometry identifier: {ident!r}")
                        else:
                            model_id = ident[len("geometry.") :]
                        tw = desc.get("texture_width")
                        th = desc.get("texture_height")
                        if not isinstance(tw, int) or tw <= 0:
                            errors.append(f"texture_width must be positive int, got {tw!r}")
                        else:
                            tex_w = tw
                        if not isinstance(th, int) or th <= 0:
                            errors.append(f"texture_height must be positive int, got {th!r}")
                        else:
                            tex_h = th
                        if not _is_vec3(desc.get("visible_bounds_offset")):
                            errors.append("visible_bounds_offset must be a 3-float vector.")

                    bones = geom.get("bones")
                    if not isinstance(bones, list) or not bones:
                        errors.append(f"minecraft:geometry[{g_idx}] missing non-empty bones list.")
                        continue

                    seen_bones: set[str] = set()
                    for b_idx, bone in enumerate(bones):
                        if not isinstance(bone, dict):
                            errors.append(f"bones[{b_idx}] must be an object.")
                            continue
                        bname = bone.get("name")
                        if not isinstance(bname, str) or not bname.strip():
                            errors.append(f"bones[{b_idx}] missing valid name.")
                            continue
                        if bname in seen_bones:
                            errors.append(f"Duplicate bone name in geometry: {bname!r}")
                        parent = bone.get("parent")
                        if parent is not None:
                            if not isinstance(parent, str) or parent not in seen_bones:
                                errors.append(
                                    f"Bone {bname!r} references parent {parent!r} before definition."
                                )
                        seen_bones.add(bname)
                        bone_names.add(bname)
                        bone_count += 1

                        if not _is_vec3(bone.get("pivot")):
                            errors.append(f"Bone {bname!r} has invalid pivot.")
                        if "rotation" in bone and not _is_vec3(bone["rotation"]):
                            errors.append(f"Bone {bname!r} has invalid rotation.")

                        cubes = bone.get("cubes", [])
                        if not isinstance(cubes, list):
                            errors.append(f"Bone {bname!r} cubes must be a list.")
                            continue
                        for c_idx, cube in enumerate(cubes):
                            if not isinstance(cube, dict):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] must be an object.")
                                continue
                            cube_count += 1
                            if not _is_vec3(cube.get("origin")):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] invalid origin.")
                            size = cube.get("size")
                            if not _is_vec3(size) or any(float(v) < 0.0 for v in size):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] invalid size.")
                            if "inflate" in cube and not isinstance(cube["inflate"], (int, float)):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] invalid inflate.")
                            if "rotation" in cube and not _is_vec3(cube["rotation"]):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] invalid rotation.")
                            if "pivot" in cube and not _is_vec3(cube["pivot"]):
                                errors.append(f"Bone {bname!r} cube[{c_idx}] invalid pivot.")
                            uv = cube.get("uv")
                            if isinstance(uv, list):
                                if len(uv) != 2 or not all(isinstance(v, (int, float)) for v in uv):
                                    errors.append(f"Bone {bname!r} cube[{c_idx}] invalid box UV.")
                            elif isinstance(uv, dict):
                                if not uv:
                                    errors.append(f"Bone {bname!r} cube[{c_idx}] empty face UV dict.")
                                for fk, fv in uv.items():
                                    if fk not in VALID_FACES or not isinstance(fv, dict):
                                        errors.append(
                                            f"Bone {bname!r} cube[{c_idx}] invalid face {fk!r}."
                                        )
                                        continue
                                    f_uv = fv.get("uv")
                                    f_sz = fv.get("uv_size")
                                    if (
                                        not isinstance(f_uv, list)
                                        or len(f_uv) != 2
                                        or not isinstance(f_sz, list)
                                        or len(f_sz) != 2
                                    ):
                                        errors.append(
                                            f"Bone {bname!r} cube[{c_idx}] face {fk!r} missing uv/uv_size."
                                        )
                            else:
                                errors.append(f"Bone {bname!r} cube[{c_idx}] missing uv field.")

    if resolved_anim is not None:
        if not resolved_anim.is_file():
            errors.append(f"Missing animation file: {resolved_anim}")
        else:
            try:
                anim_doc = json.loads(resolved_anim.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"Invalid JSON in {resolved_anim}: {exc}")
                anim_doc = None

            if isinstance(anim_doc, dict):
                if anim_doc.get("format_version") != "1.8.0":
                    errors.append(
                        f"Expected animation format_version '1.8.0', got {anim_doc.get('format_version')!r}"
                    )
                anims = anim_doc.get("animations")
                if not isinstance(anims, dict):
                    errors.append("animations root must be an object.")
                else:
                    for aname, adata in anims.items():
                        animation_count += 1
                        if not isinstance(adata, dict):
                            errors.append(f"Animation {aname!r} must be an object.")
                            continue
                        loop_v = adata.get("loop")
                        if loop_v not in (True, False, "hold_on_last_frame"):
                            errors.append(f"Animation {aname!r} invalid loop value: {loop_v!r}")
                        alen = adata.get("animation_length")
                        if alen is not None and (not isinstance(alen, (int, float)) or float(alen) < 0.0):
                            errors.append(f"Animation {aname!r} invalid animation_length: {alen!r}")
                        abones = adata.get("bones", {})
                        if not isinstance(abones, dict):
                            errors.append(f"Animation {aname!r} bones must be an object.")
                            continue
                        for bname, bchannels in abones.items():
                            if bone_names and bname not in bone_names:
                                warnings.append(
                                    f"Animation {aname!r} references bone {bname!r} absent from geometry."
                                )
                            if not isinstance(bchannels, dict):
                                errors.append(f"Animation {aname!r} bone {bname!r} must be an object.")
                                continue
                            for ch_name, ch_frames in bchannels.items():
                                if ch_name not in VALID_CHANNELS:
                                    errors.append(
                                        f"Animation {aname!r} bone {bname!r} unknown channel {ch_name!r}."
                                    )
                                    continue
                                if not isinstance(ch_frames, dict):
                                    errors.append(
                                        f"Animation {aname!r} bone {bname!r}.{ch_name} must be a keyframe map."
                                    )
                                    continue
                                prev_t = -1.0
                                for t_str, kf_val in ch_frames.items():
                                    keyframe_count += 1
                                    try:
                                        t_num = float(t_str)
                                    except ValueError:
                                        errors.append(
                                            f"Non-numeric keyframe time {t_str!r} in {aname!r}.{bname}.{ch_name}."
                                        )
                                        continue
                                    if t_num < 0.0 or t_num < prev_t - 1e-6:
                                        errors.append(
                                            f"Out-of-order keyframe time {t_str!r} in {aname!r}.{bname}.{ch_name}."
                                        )
                                    prev_t = t_num
                                    if isinstance(kf_val, list):
                                        if not _is_vec3(kf_val, allow_molang=True):
                                            errors.append(
                                                f"Invalid keyframe vector at t={t_str} in {aname!r}.{bname}.{ch_name}."
                                            )
                                    elif isinstance(kf_val, dict):
                                        if not _is_vec3(kf_val.get("post"), allow_molang=True):
                                            errors.append(
                                                f"Invalid post vector at t={t_str} in {aname!r}.{bname}.{ch_name}."
                                            )
                                        if "pre" in kf_val and not _is_vec3(kf_val["pre"], allow_molang=True):
                                            errors.append(
                                                f"Invalid pre vector at t={t_str} in {aname!r}.{bname}.{ch_name}."
                                            )
                                        lm = kf_val.get("lerp_mode")
                                        if lm is not None and lm not in VALID_LERP_MODES:
                                            errors.append(
                                                f"Invalid lerp_mode {lm!r} at t={t_str} in {aname!r}.{bname}.{ch_name}."
                                            )
                                    else:
                                        errors.append(
                                            f"Invalid keyframe entry at t={t_str} in {aname!r}.{bname}.{ch_name}."
                                        )

    verified_textures: List[str] = []
    if model_id and resolved_tex_dir.is_dir():
        for suffix in (".png", "_e.png"):
            tex_file = resolved_tex_dir / f"{model_id}{suffix}"
            if tex_file.is_file():
                raw_png = tex_file.read_bytes()
                dims = _read_png_dimensions(raw_png)
                if dims is None:
                    errors.append(f"Corrupt PNG texture: {tex_file}")
                else:
                    verified_textures.append(tex_file.name)
                    if suffix == ".png" and tex_w > 0 and tex_h > 0:
                        if dims[0] < tex_w or dims[1] < tex_h:
                            warnings.append(
                                f"Diffuse texture {tex_file.name} ({dims[0]}x{dims[1]}) smaller than UV bounds ({tex_w}x{tex_h})."
                            )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "model_id": model_id,
            "bone_count": bone_count,
            "cube_count": cube_count,
            "animation_count": animation_count,
            "keyframe_count": keyframe_count,
            "texture_width": tex_w,
            "texture_height": tex_h,
            "texture_files": verified_textures,
        },
    }


def export_geckolib_bundle(
    bbmodel_path: Union[Path, str],
    out_dir: Union[Path, str],
    model_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Export a Blockbench .bbmodel into a validated GeckoLib 4 / AzureLib bundle."""
    src_path = Path(bbmodel_path)
    if not src_path.is_file():
        raise FileNotFoundError(f"Blockbench model does not exist: {src_path}")

    bbmodel = json.loads(src_path.read_text(encoding="utf-8"))
    if not isinstance(bbmodel, dict):
        raise ValueError(f"Invalid .bbmodel JSON root in {src_path}")

    resolved_name = _sanitize_model_id(
        model_name
        or str(bbmodel.get("model_identifier") or "").strip()
        or str(bbmodel.get("name") or "").strip()
        or src_path.stem
    )

    geo_doc, anim_doc, textures = convert_bbmodel_to_geckolib(bbmodel, model_name=resolved_name)

    dest_dir = Path(out_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    geo_path = dest_dir / f"{resolved_name}.geo.json"
    anim_path = dest_dir / f"{resolved_name}.animation.json"
    geo_path.write_text(json.dumps(geo_doc, indent=2) + "\n", encoding="utf-8")
    anim_path.write_text(json.dumps(anim_doc, indent=2) + "\n", encoding="utf-8")

    diffuse_path: Optional[Path] = None
    emissive_path: Optional[Path] = None
    for filename, png_bytes in textures.items():
        out_tex = dest_dir / filename
        out_tex.write_bytes(png_bytes)
        if filename.endswith("_e.png"):
            emissive_path = out_tex
        else:
            diffuse_path = out_tex

    validation = validate_geckolib_bundle(geo_path, anim_path, dest_dir)
    stats = validation["stats"]
    return {
        "model_name": resolved_name,
        "source_bbmodel": str(src_path),
        "out_dir": str(dest_dir),
        "geo_path": str(geo_path),
        "animation_path": str(anim_path),
        "diffuse_texture": str(diffuse_path) if diffuse_path else None,
        "emissive_texture": str(emissive_path) if emissive_path else None,
        "bone_count": stats["bone_count"],
        "cube_count": stats["cube_count"],
        "animation_count": stats["animation_count"],
        "keyframe_count": stats["keyframe_count"],
        "validation": validation,
    }


_BLOCKBENCH_PLUGIN_JS = r'''(function () {
  "use strict";

  const PLUGIN_ID = "omni_studio_assistant";
  const PLUGIN_VERSION = "1.0.0";
  const DEG_TO_RAD = Math.PI / 180.0;
  const RAD_TO_DEG = 180.0 / Math.PI;
  const FACE_KEYS = ["north", "east", "south", "west", "up", "down"];

  const registeredActions = [];
  const activeDialogs = [];

  function round4(value) {
    const r = Math.round(Number(value) * 10000) / 10000;
    return Object.is(r, -0) ? 0 : r;
  }

  function clamp(value, lo, hi) {
    return Math.max(lo, Math.min(hi, value));
  }

  function vecAdd(a, b) {
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  }

  function vecSub(a, b) {
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  }

  function vecScale(a, s) {
    return [a[0] * s, a[1] * s, a[2] * s];
  }

  function vecDot(a, b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  }

  function vecCross(a, b) {
    return [
      a[1] * b[2] - a[2] * b[1],
      a[2] * b[0] - a[0] * b[2],
      a[0] * b[1] - a[1] * b[0],
    ];
  }

  function vecLen(a) {
    return Math.sqrt(vecDot(a, a));
  }

  function vecNormalize(a) {
    const len = vecLen(a);
    if (len < 1e-9) {
      return null;
    }
    return [a[0] / len, a[1] / len, a[2] / len];
  }

  function eulerToMatrixZYX(rotDeg) {
    const rx = (Number(rotDeg[0]) || 0) * DEG_TO_RAD;
    const ry = (Number(rotDeg[1]) || 0) * DEG_TO_RAD;
    const rz = (Number(rotDeg[2]) || 0) * DEG_TO_RAD;
    const cx = Math.cos(rx);
    const sx = Math.sin(rx);
    const cy = Math.cos(ry);
    const sy = Math.sin(ry);
    const cz = Math.cos(rz);
    const sz = Math.sin(rz);
    return [
      [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
      [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
      [-sy, cy * sx, cy * cx],
    ];
  }

  function mat3MulVec(m, v) {
    return [
      m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
      m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
      m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    ];
  }

  function mat3MulMat3(a, b) {
    const out = [
      [0, 0, 0],
      [0, 0, 0],
      [0, 0, 0],
    ];
    for (let r = 0; r < 3; r += 1) {
      for (let c = 0; c < 3; c += 1) {
        out[r][c] = a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c];
      }
    }
    return out;
  }

  function rotatePointAround(point, origin, mat) {
    return vecAdd(origin, mat3MulVec(mat, vecSub(point, origin)));
  }

  function buildGroupOptions() {
    const options = {};
    const groups = Array.isArray(Group.all) ? Group.all : [];
    for (let i = 0; i < groups.length; i += 1) {
      const grp = groups[i];
      if (!grp || !grp.uuid) {
        continue;
      }
      options[grp.uuid] = grp.name || ("group_" + i);
    }
    return options;
  }

  function findGroupByUuid(uuid) {
    const groups = Array.isArray(Group.all) ? Group.all : [];
    for (let i = 0; i < groups.length; i += 1) {
      if (groups[i] && groups[i].uuid === uuid) {
        return groups[i];
      }
    }
    return null;
  }

  function collectDescendantBoneChain(rootGroup) {
    const chain = [];
    function visit(group, depth) {
      chain.push({ group: group, depth: depth });
      const children = Array.isArray(group.children) ? group.children : [];
      for (let i = 0; i < children.length; i += 1) {
        const child = children[i];
        if (child && child instanceof Group) {
          visit(child, depth + 1);
        }
      }
    }
    visit(rootGroup, 0);
    return chain;
  }

  function clearChannelKeyframes(animator, channel) {
    if (!animator || !Array.isArray(animator[channel])) {
      return;
    }
    const existing = animator[channel].slice();
    for (let i = 0; i < existing.length; i += 1) {
      if (existing[i] && typeof existing[i].remove === "function") {
        existing[i].remove();
      }
    }
  }

  function writeRotationKeyframe(animator, timeSec, rx, ry, rz, interpolation) {
    animator.addKeyframe({
      channel: "rotation",
      time: round4(timeSec),
      interpolation: interpolation || "catmullrom",
      data_points: [
        {
          x: String(round4(rx)),
          y: String(round4(ry)),
          z: String(round4(rz)),
        },
      ],
    });
  }

  function showInfoDialog(id, title, lines) {
    const htmlLines = lines.map(function (line) {
      return "<p style=\"margin:4px 0;font-family:monospace;font-size:12px;\">" +
        String(line)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;") +
        "</p>";
    }).join("");
    const dlg = new Dialog({
      id: id,
      title: title,
      width: 640,
      lines: [
        "<div style=\"max-height:360px;overflow-y:auto;padding:8px;border:1px solid var(--color-border);\">" +
          htmlLines +
          "</div>",
      ],
      buttons: ["dialog.ok"],
    });
    activeDialogs.push(dlg);
    dlg.show();
    return dlg;
  }

  function runTravelingWaveDialog() {
    const anim = Animation.selected;
    if (!anim) {
      Blockbench.showQuickMessage("Select an active animation in Animate mode first.", 2500);
      return;
    }
    const groupOptions = buildGroupOptions();
    const uuids = Object.keys(groupOptions);
    if (uuids.length === 0) {
      Blockbench.showQuickMessage("Project has no bone groups to animate.", 2500);
      return;
    }
    const defaultRoot = (Group.selected && Group.selected.uuid) ? Group.selected.uuid : uuids[0];

    const dialog = new Dialog({
      id: "omni_traveling_wave_dialog",
      title: "OmniStudio: Traveling Wave Generator",
      form: {
        root_group: {
          label: "Root Bone Chain",
          type: "select",
          options: groupOptions,
          value: defaultRoot,
        },
        axis: {
          label: "Wave Axis",
          type: "select",
          options: {
            x: "X (Pitch - Cape / Spine)",
            y: "Y (Yaw - Tail / Swim)",
            z: "Z (Roll - Wing Flap)",
          },
          value: "y",
        },
        frequency: {
          label: "Wave Frequency (cycles)",
          type: "number",
          value: 1.0,
          min: 0.25,
          max: 8.0,
          step: 0.25,
        },
        base_amp: {
          label: "Base Amplitude (deg)",
          type: "number",
          value: 10.0,
          min: 0.0,
          max: 90.0,
          step: 1.0,
        },
        tip_amp: {
          label: "Tip Amplitude (deg)",
          type: "number",
          value: 28.0,
          min: 0.0,
          max: 120.0,
          step: 1.0,
        },
        phase_lag_deg: {
          label: "Phase Lag per Bone (32-45 deg)",
          type: "number",
          value: 38.0,
          min: 32.0,
          max: 45.0,
          step: 1.0,
        },
        samples: {
          label: "Keyframe Samples",
          type: "number",
          value: 12,
          min: 4,
          max: 48,
          step: 1,
        },
        interpolation: {
          label: "Interpolation",
          type: "select",
          options: {
            catmullrom: "Catmull-Rom (Smooth)",
            linear: "Linear",
          },
          value: "catmullrom",
        },
      },
      onConfirm: function (formData) {
        const rootGroup = findGroupByUuid(formData.root_group);
        if (!rootGroup) {
          Blockbench.showQuickMessage("Selected root group no longer exists.", 2500);
          return;
        }
        const chain = collectDescendantBoneChain(rootGroup);
        const maxDepth = chain.reduce(function (acc, item) {
          return Math.max(acc, item.depth);
        }, 0);
        const animLen = Math.max(0.2, Number(anim.length) || 2.0);
        const freq = clamp(Number(formData.frequency) || 1.0, 0.25, 8.0);
        const baseAmp = Number(formData.base_amp) || 0.0;
        const tipAmp = Number(formData.tip_amp) || 0.0;
        const lagDeg = clamp(Number(formData.phase_lag_deg) || 38.0, 32.0, 45.0);
        const samples = Math.max(4, Math.min(48, Math.round(Number(formData.samples) || 12)));
        const interp = formData.interpolation === "linear" ? "linear" : "catmullrom";
        const axis = formData.axis || "y";

        Undo.initEdit({ animations: [anim] });
        let writtenKeyframes = 0;
        for (let i = 0; i < chain.length; i += 1) {
          const item = chain[i];
          const u = maxDepth > 0 ? (item.depth / maxDepth) : 0.0;
          const amp = baseAmp + (tipAmp - baseAmp) * u;
          const phaseRad = item.depth * lagDeg * DEG_TO_RAD;
          const animator = anim.getBoneAnimator(item.group);
          if (!animator) {
            continue;
          }
          clearChannelKeyframes(animator, "rotation");
          for (let k = 0; k <= samples; k += 1) {
            const frac = k / samples;
            const t = frac * animLen;
            const angle = amp * Math.sin(2.0 * Math.PI * freq * frac - phaseRad);
            const rx = axis === "x" ? angle : 0.0;
            const ry = axis === "y" ? angle : 0.0;
            const rz = axis === "z" ? angle : 0.0;
            writeRotationKeyframe(animator, t, rx, ry, rz, interp);
            writtenKeyframes += 1;
          }
        }
        Undo.finishEdit("Generate traveling wave overlap");
        if (typeof Animator !== "undefined" && typeof Animator.preview === "function") {
          Animator.preview();
        }
        Blockbench.showQuickMessage(
          "Traveling wave written: " + chain.length + " bones, " + writtenKeyframes + " keyframes.",
          3000
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function estimateLowerLimbLength(shinGroup, groundY) {
    let minY = shinGroup.origin ? Number(shinGroup.origin[1]) : 0.0;
    const stack = Array.isArray(shinGroup.children) ? shinGroup.children.slice() : [];
    while (stack.length > 0) {
      const node = stack.pop();
      if (!node) {
        continue;
      }
      if (Array.isArray(node.from)) {
        minY = Math.min(minY, Number(node.from[1]));
      }
      if (Array.isArray(node.children)) {
        for (let i = 0; i < node.children.length; i += 1) {
          stack.push(node.children[i]);
        }
      }
    }
    const shinY = shinGroup.origin ? Number(shinGroup.origin[1]) : 6.0;
    const span = shinY - minY;
    if (span > 0.5) {
      return span;
    }
    return Math.max(1.5, Math.abs(shinY - groundY));
  }

  function solveTwoBoneIkYZ(hipY, hipZ, targetY, targetZ, upperLen, lowerLen, bendSign) {
    const dy = targetY - hipY;
    const dz = targetZ - hipZ;
    const rawDist = Math.sqrt(dy * dy + dz * dz);
    const minReach = Math.abs(upperLen - lowerLen) + 1e-4;
    const maxReach = (upperLen + lowerLen) - 1e-4;
    const dist = clamp(rawDist, minReach, maxReach);

    const cosKnee = clamp(
      (upperLen * upperLen + lowerLen * lowerLen - dist * dist) / (2.0 * upperLen * lowerLen),
      -1.0,
      1.0
    );
    const kneeInterior = Math.acos(cosKnee);
    const kneePitchDeg = bendSign * (Math.PI - kneeInterior) * RAD_TO_DEG;

    const cosAlpha = clamp(
      (upperLen * upperLen + dist * dist - lowerLen * lowerLen) / (2.0 * upperLen * dist),
      -1.0,
      1.0
    );
    const alpha = Math.acos(cosAlpha);
    const targetAngle = Math.atan2(dz, -dy);
    const hipPitchDeg = (targetAngle - bendSign * alpha) * RAD_TO_DEG;

    return {
      hipPitchDeg: round4(hipPitchDeg),
      kneePitchDeg: round4(kneePitchDeg),
    };
  }

  function runLimbIkDialog() {
    const anim = Animation.selected;
    if (!anim) {
      Blockbench.showQuickMessage("Select an active animation in Animate mode first.", 2500);
      return;
    }
    const groupOptions = buildGroupOptions();
    const uuids = Object.keys(groupOptions);
    if (uuids.length < 2) {
      Blockbench.showQuickMessage("Project needs at least 2 bone groups (thigh and shin).", 2500);
      return;
    }
    const defaultThigh = (Group.selected && Group.selected.uuid) ? Group.selected.uuid : uuids[0];
    let defaultShin = uuids[1];
    const selObj = findGroupByUuid(defaultThigh);
    if (selObj && Array.isArray(selObj.children)) {
      for (let i = 0; i < selObj.children.length; i += 1) {
        if (selObj.children[i] instanceof Group) {
          defaultShin = selObj.children[i].uuid;
          break;
        }
      }
    }

    const dialog = new Dialog({
      id: "omni_limb_ik_dialog",
      title: "OmniStudio: 2-Bone Limb IK Foot-Planting",
      form: {
        thigh_group: {
          label: "Thigh / Upper Limb Bone",
          type: "select",
          options: groupOptions,
          value: defaultThigh,
        },
        shin_group: {
          label: "Shin / Lower Limb Bone",
          type: "select",
          options: groupOptions,
          value: defaultShin,
        },
        ground_y: {
          label: "Target Ground Height Y",
          type: "number",
          value: 0.0,
          step: 0.25,
        },
        stride_length: {
          label: "Stride Length Z (units)",
          type: "number",
          value: 8.0,
          min: 0.5,
          max: 32.0,
          step: 0.5,
        },
        step_height: {
          label: "Swing Lift Height Y (units)",
          type: "number",
          value: 3.0,
          min: 0.25,
          max: 16.0,
          step: 0.25,
        },
        phase_offset: {
          label: "Gait Phase Offset (0.0-1.0)",
          type: "number",
          value: 0.0,
          min: 0.0,
          max: 1.0,
          step: 0.05,
        },
        bend_sign: {
          label: "Knee Bend Direction",
          type: "select",
          options: {
            "1": "Standard Knee (+1)",
            "-1": "Reverse / Digitigrade (-1)",
          },
          value: "1",
        },
        samples: {
          label: "Keyframe Samples",
          type: "number",
          value: 12,
          min: 4,
          max: 48,
          step: 1,
        },
      },
      onConfirm: function (formData) {
        const thigh = findGroupByUuid(formData.thigh_group);
        const shin = findGroupByUuid(formData.shin_group);
        if (!thigh || !shin || thigh.uuid === shin.uuid) {
          Blockbench.showQuickMessage("Pick two distinct bones for thigh and shin.", 2500);
          return;
        }
        const thighOrigin = Array.isArray(thigh.origin) ? thigh.origin : [0, 12, 0];
        const shinOrigin = Array.isArray(shin.origin) ? shin.origin : [0, 6, 0];
        const groundY = Number(formData.ground_y) || 0.0;
        const stride = Math.max(0.5, Number(formData.stride_length) || 8.0);
        const stepH = Math.max(0.25, Number(formData.step_height) || 3.0);
        const phaseOffset = Number(formData.phase_offset) || 0.0;
        const bendSign = Number(formData.bend_sign) < 0 ? -1.0 : 1.0;
        const samples = Math.max(4, Math.min(48, Math.round(Number(formData.samples) || 12)));
        const animLen = Math.max(0.2, Number(anim.length) || 2.0);

        const rawUpper = vecLen(vecSub(shinOrigin, thighOrigin));
        const upperLen = rawUpper > 0.5 ? rawUpper : 6.0;
        const lowerLen = estimateLowerLimbLength(shin, groundY);

        const thighAnimator = anim.getBoneAnimator(thigh);
        const shinAnimator = anim.getBoneAnimator(shin);
        if (!thighAnimator || !shinAnimator) {
          Blockbench.showQuickMessage("Could not resolve bone animators for selected limb.", 2500);
          return;
        }

        Undo.initEdit({ animations: [anim] });
        clearChannelKeyframes(thighAnimator, "rotation");
        clearChannelKeyframes(shinAnimator, "rotation");

        const stanceDuty = 0.55;
        for (let k = 0; k <= samples; k += 1) {
          const frac = k / samples;
          const phase = (frac + phaseOffset) % 1.0;
          let targetY = groundY;
          let targetZ = Number(thighOrigin[2]);
          if (phase < stanceDuty) {
            const stanceU = phase / stanceDuty;
            targetY = groundY;
            targetZ = Number(thighOrigin[2]) + stride * (0.5 - stanceU);
          } else {
            const swingU = (phase - stanceDuty) / (1.0 - stanceDuty);
            targetY = groundY + stepH * Math.sin(Math.PI * swingU);
            targetZ = Number(thighOrigin[2]) + stride * (-0.5 + swingU);
          }
          const angles = solveTwoBoneIkYZ(
            Number(thighOrigin[1]),
            Number(thighOrigin[2]),
            targetY,
            targetZ,
            upperLen,
            lowerLen,
            bendSign
          );
          const t = frac * animLen;
          writeRotationKeyframe(thighAnimator, t, angles.hipPitchDeg, 0.0, 0.0, "catmullrom");
          writeRotationKeyframe(shinAnimator, t, angles.kneePitchDeg, 0.0, 0.0, "catmullrom");
        }

        Undo.finishEdit("Apply 2-bone limb IK foot-planting");
        if (typeof Animator !== "undefined" && typeof Animator.preview === "function") {
          Animator.preview();
        }
        Blockbench.showQuickMessage(
          "2-Bone IK applied (L1=" + round4(upperLen) + ", L2=" + round4(lowerLen) + ", " +
            (samples + 1) + " frames).",
          3000
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function insetAxisInterval(a, b, marginPx, minSpanPx, snapGrid, maxBound) {
    const flipped = a > b;
    let lo = flipped ? b : a;
    let hi = flipped ? a : b;
    if (snapGrid) {
      const rLo = Math.round(lo);
      const rHi = Math.round(hi);
      if (Math.abs(lo - rLo) <= 0.015) {
        lo = rLo;
      }
      if (Math.abs(hi - rHi) <= 0.015) {
        hi = rHi;
      }
    }
    const span = hi - lo;
    if (span < minSpanPx || span <= marginPx * 2.5) {
      return [a, b, false];
    }
    const newLo = clamp(lo + marginPx, 0.0, maxBound);
    const newHi = clamp(hi - marginPx, 0.0, maxBound);
    if (newHi <= newLo) {
      return [a, b, false];
    }
    return flipped ? [round4(newHi), round4(newLo), true] : [round4(newLo), round4(newHi), true];
  }

  function runUvBleedGuardDialog() {
    const dialog = new Dialog({
      id: "omni_uv_bleed_dialog",
      title: "OmniStudio: Plaster-Safe UV Bleed Guard",
      form: {
        margin_px: {
          label: "Sub-Pixel Inset Margin (0.02-0.1 px)",
          type: "number",
          value: 0.05,
          min: 0.02,
          max: 0.1,
          step: 0.01,
        },
        min_span_px: {
          label: "Minimum Face Span (px)",
          type: "number",
          value: 0.5,
          min: 0.2,
          max: 4.0,
          step: 0.1,
        },
        snap_grid: {
          label: "Snap Integer UV Edges Before Inset",
          type: "checkbox",
          value: true,
        },
        only_selected: {
          label: "Only Selected Cubes",
          type: "checkbox",
          value: false,
        },
      },
      onConfirm: function (formData) {
        const margin = clamp(Number(formData.margin_px) || 0.05, 0.02, 0.1);
        const minSpan = Math.max(0.2, Number(formData.min_span_px) || 0.5);
        const snapGrid = Boolean(formData.snap_grid);
        const pool = formData.only_selected
          ? (Array.isArray(Cube.selected) ? Cube.selected.slice() : [])
          : (Array.isArray(Cube.all) ? Cube.all.slice() : []);

        if (pool.length === 0) {
          Blockbench.showQuickMessage("No target cubes found for UV bleed guard.", 2500);
          return;
        }
        const texW = (typeof Project !== "undefined" && Project.texture_width) ? Project.texture_width : 64;
        const texH = (typeof Project !== "undefined" && Project.texture_height) ? Project.texture_height : 64;

        Undo.initEdit({ elements: pool });
        let adjustedFaces = 0;
        let skippedBoxUv = 0;
        for (let i = 0; i < pool.length; i += 1) {
          const cube = pool[i];
          if (!cube || cube.box_uv) {
            skippedBoxUv += 1;
            continue;
          }
          const faces = cube.faces || {};
          for (let f = 0; f < FACE_KEYS.length; f += 1) {
            const face = faces[FACE_KEYS[f]];
            if (!face || !Array.isArray(face.uv) || face.uv.length < 4 || face.texture === null) {
              continue;
            }
            const uRes = insetAxisInterval(
              Number(face.uv[0]),
              Number(face.uv[2]),
              margin,
              minSpan,
              snapGrid,
              texW
            );
            const vRes = insetAxisInterval(
              Number(face.uv[1]),
              Number(face.uv[3]),
              margin,
              minSpan,
              snapGrid,
              texH
            );
            if (uRes[2] || vRes[2]) {
              face.uv[0] = uRes[0];
              face.uv[1] = vRes[0];
              face.uv[2] = uRes[1];
              face.uv[3] = vRes[1];
              adjustedFaces += 1;
            }
          }
        }
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({ elements: pool, element_aspects: { uv: true } });
        }
        Undo.finishEdit("Apply UV bleed guard");
        Blockbench.showQuickMessage(
          "UV bleed guard inset " + adjustedFaces + " faces (margin=" + margin + "px, box_uv skipped=" +
            skippedBoxUv + ").",
          3500
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function computeCubeWorldObb(cube) {
    const inflate = Number(cube.inflate) || 0.0;
    const fx = Number(cube.from[0]) - inflate;
    const fy = Number(cube.from[1]) - inflate;
    const fz = Number(cube.from[2]) - inflate;
    const tx = Number(cube.to[0]) + inflate;
    const ty = Number(cube.to[1]) + inflate;
    const tz = Number(cube.to[2]) + inflate;

    let center = [(fx + tx) * 0.5, (fy + ty) * 0.5, (fz + tz) * 0.5];
    const half = [
      Math.abs(tx - fx) * 0.5,
      Math.abs(ty - fy) * 0.5,
      Math.abs(tz - fz) * 0.5,
    ];
    let rotMat = [
      [1, 0, 0],
      [0, 1, 0],
      [0, 0, 1],
    ];

    if (Array.isArray(cube.rotation) &&
        (cube.rotation[0] || cube.rotation[1] || cube.rotation[2])) {
      const cOrigin = Array.isArray(cube.origin) ? cube.origin : [0, 0, 0];
      const cMat = eulerToMatrixZYX(cube.rotation);
      center = rotatePointAround(center, cOrigin, cMat);
      rotMat = mat3MulMat3(cMat, rotMat);
    }

    let parent = cube.parent;
    while (parent && parent !== "root" && typeof parent === "object") {
      if (Array.isArray(parent.rotation) &&
          (parent.rotation[0] || parent.rotation[1] || parent.rotation[2])) {
        const pOrigin = Array.isArray(parent.origin) ? parent.origin : [0, 0, 0];
        const pMat = eulerToMatrixZYX(parent.rotation);
        center = rotatePointAround(center, pOrigin, pMat);
        rotMat = mat3MulMat3(pMat, rotMat);
      }
      parent = parent.parent;
    }

    const axes = [
      [rotMat[0][0], rotMat[1][0], rotMat[2][0]],
      [rotMat[0][1], rotMat[1][1], rotMat[2][1]],
      [rotMat[0][2], rotMat[1][2], rotMat[2][2]],
    ];

    const aabbHalf = [0, 0, 0];
    for (let k = 0; k < 3; k += 1) {
      aabbHalf[k] =
        Math.abs(axes[0][k]) * half[0] +
        Math.abs(axes[1][k]) * half[1] +
        Math.abs(axes[2][k]) * half[2];
    }
    return {
      cube: cube,
      name: cube.name || cube.uuid || "cube",
      center: center,
      axes: axes,
      half: half,
      aabbMin: [center[0] - aabbHalf[0], center[1] - aabbHalf[1], center[2] - aabbHalf[2]],
      aabbMax: [center[0] + aabbHalf[0], center[1] + aabbHalf[1], center[2] + aabbHalf[2]],
    };
  }

  function obbProjectRadius(obb, axis) {
    return (
      Math.abs(vecDot(obb.axes[0], axis)) * obb.half[0] +
      Math.abs(vecDot(obb.axes[1], axis)) * obb.half[1] +
      Math.abs(vecDot(obb.axes[2], axis)) * obb.half[2]
    );
  }

  function testObbPairSat15(a, b, overlapEps, zfightEps) {
    if (
      a.aabbMax[0] + zfightEps < b.aabbMin[0] || b.aabbMax[0] + zfightEps < a.aabbMin[0] ||
      a.aabbMax[1] + zfightEps < b.aabbMin[1] || b.aabbMax[1] + zfightEps < a.aabbMin[1] ||
      a.aabbMax[2] + zfightEps < b.aabbMin[2] || b.aabbMax[2] + zfightEps < a.aabbMin[2]
    ) {
      return null;
    }

    const delta = vecSub(b.center, a.center);
    const candidateAxes = [
      a.axes[0], a.axes[1], a.axes[2],
      b.axes[0], b.axes[1], b.axes[2],
    ];
    for (let i = 0; i < 3; i += 1) {
      for (let j = 0; j < 3; j += 1) {
        const crossed = vecCross(a.axes[i], b.axes[j]);
        const norm = vecNormalize(crossed);
        if (norm) {
          candidateAxes.push(norm);
        }
      }
    }

    let minPen = Infinity;
    let bestAxis = [0, 1, 0];
    let zfightCandidate = null;

    for (let i = 0; i < candidateAxes.length; i += 1) {
      const axis = candidateAxes[i];
      const ra = obbProjectRadius(a, axis);
      const rb = obbProjectRadius(b, axis);
      const dist = Math.abs(vecDot(delta, axis));
      const pen = (ra + rb) - dist;

      if (pen < -zfightEps) {
        return null;
      }
      if (pen < minPen) {
        minPen = pen;
        bestAxis = vecDot(delta, axis) >= 0 ? axis : vecScale(axis, -1.0);
      }

      if (i < 6 && Math.abs(pen) <= zfightEps) {
        zfightCandidate = { axis: bestAxis, gap: pen };
      }
    }

    if (minPen > overlapEps) {
      const fixVec = vecScale(bestAxis, minPen + 0.02);
      return {
        kind: "OVERLAP",
        depth: round4(minPen),
        fix: [round4(fixVec[0]), round4(fixVec[1]), round4(fixVec[2])],
      };
    }

    if (zfightCandidate !== null) {
      const shift = vecScale(zfightCandidate.axis, zfightEps + 0.01);
      return {
        kind: "ZFIGHT",
        depth: round4(Math.abs(zfightCandidate.gap)),
        fix: [round4(shift[0]), round4(shift[1]), round4(shift[2])],
      };
    }
    return null;
  }

  function runObbZfightInspectorDialog() {
    const dialog = new Dialog({
      id: "omni_obb_inspector_dialog",
      title: "OmniStudio: 15-Axis OBB Overlap & Z-Fight Inspector",
      form: {
        overlap_eps: {
          label: "Overlap Penetration Threshold (units)",
          type: "number",
          value: 0.05,
          min: 0.001,
          max: 1.0,
          step: 0.01,
        },
        zfight_eps: {
          label: "Coplanar Z-Fight Tolerance (units)",
          type: "number",
          value: 0.02,
          min: 0.001,
          max: 0.2,
          step: 0.005,
        },
        skip_hitboxes: {
          label: "Skip Hitbox Helper Cubes",
          type: "checkbox",
          value: true,
        },
        select_offenders: {
          label: "Select Offending Cubes in Outliner",
          type: "checkbox",
          value: true,
        },
      },
      onConfirm: function (formData) {
        const overlapEps = Math.max(0.001, Number(formData.overlap_eps) || 0.05);
        const zfightEps = Math.max(0.001, Number(formData.zfight_eps) || 0.02);
        const skipHitboxes = Boolean(formData.skip_hitboxes);
        const selectOffenders = Boolean(formData.select_offenders);

        const allCubes = Array.isArray(Cube.all) ? Cube.all : [];
        const obbs = [];
        for (let i = 0; i < allCubes.length; i += 1) {
          const cube = allCubes[i];
          if (!cube || cube.visibility === false) {
            continue;
          }
          const lowerName = String(cube.name || "").toLowerCase();
          if (skipHitboxes && (lowerName.indexOf("hitbox") !== -1 || lowerName.indexOf("ob_") === 0)) {
            continue;
          }
          obbs.push(computeCubeWorldObb(cube));
        }

        const findings = [];
        const offenderMap = {};
        let overlapCount = 0;
        let zfightCount = 0;

        for (let i = 0; i < obbs.length; i += 1) {
          for (let j = i + 1; j < obbs.length; j += 1) {
            const hit = testObbPairSat15(obbs[i], obbs[j], overlapEps, zfightEps);
            if (!hit) {
              continue;
            }
            if (hit.kind === "OVERLAP") {
              overlapCount += 1;
            } else {
              zfightCount += 1;
            }
            offenderMap[obbs[i].cube.uuid || i] = obbs[i].cube;
            offenderMap[obbs[j].cube.uuid || j] = obbs[j].cube;
            findings.push({
              kind: hit.kind,
              a: obbs[i].name,
              b: obbs[j].name,
              depth: hit.depth,
              fix: hit.fix,
            });
          }
        }

        const offenderList = Object.keys(offenderMap).map(function (k) {
          return offenderMap[k];
        });
        if (selectOffenders && offenderList.length > 0 && Array.isArray(Cube.selected)) {
          Cube.selected.length = 0;
          for (let i = 0; i < offenderList.length; i += 1) {
            if (typeof offenderList[i].select === "function") {
              offenderList[i].select();
            } else {
              Cube.selected.push(offenderList[i]);
            }
          }
          if (typeof updateSelection === "function") {
            updateSelection();
          }
        }

        const reportLines = [
          "Scanned visible cubes: " + obbs.length,
          "OBB Overlaps (> " + overlapEps + "): " + overlapCount,
          "Coplanar Z-Fights (<= " + zfightEps + "): " + zfightCount,
          "Offending cubes highlighted: " + offenderList.length,
          "------------------------------------------------------------",
        ];
        if (findings.length === 0) {
          reportLines.push("PASS: Zero OBB overlaps and zero coplanar Z-fights detected.");
        } else {
          const cap = Math.min(findings.length, 40);
          for (let i = 0; i < cap; i += 1) {
            const f = findings[i];
            reportLines.push(
              "[" + f.kind + "] " + f.a + " <-> " + f.b +
                " | depth=" + f.depth +
                " | shift B by [" + f.fix.join(", ") + "]"
            );
          }
          if (findings.length > cap) {
            reportLines.push("... plus " + (findings.length - cap) + " additional pair(s).");
          }
        }
        showInfoDialog("omni_obb_report_dialog", "OmniStudio: OBB & Z-Fight Audit Report", reportLines);
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function runPresetImporterDialog() {
    const dialog = new Dialog({
      id: "omni_preset_importer_dialog",
      title: "OmniStudio: Bilingual Preset & Prompt Importer",
      form: {
        preset: {
          label: "Flagship Preset",
          type: "select",
          options: {
            infernal_elder_dragon: "Infernal Elder Dragon (Boss Rig)",
            abyssal_sovereign_boss: "Abyssal Sovereign (Boss Rig)",
            nine_tail_kitsune_pet: "Nine-Tail Kitsune (Pet Rig)",
            runebound_war_stag_mount: "Runebound War Stag (Mount Rig)",
            valkyrie_seraph_wings: "Valkyrie Seraph Wings (Cosmetic)",
            custom_prompt: "Custom Prompt (EN / VI-ASCII)",
          },
          value: "infernal_elder_dragon",
        },
        prompt_text: {
          label: "Model Prompt (English or ASCII Vietnamese)",
          type: "textarea",
          value: "elder fire dragon boss with articulated wings and glowing molten core",
        },
        export_target: {
          label: "Target Runtime Format",
          type: "select",
          options: {
            geckolib: "GeckoLib 4 / AzureLib (.geo.json + .animation.json)",
            modelengine: "ModelEngine v4 (.bbmodel + emissive _e.png)",
            bbmodel: "Blockbench Project (.bbmodel)",
          },
          value: "geckolib",
        },
        load_local_bbmodel: {
          label: "Open File Picker to Load Local .bbmodel Now",
          type: "checkbox",
          value: false,
        },
      },
      onConfirm: function (formData) {
        if (formData.load_local_bbmodel &&
            typeof Blockbench !== "undefined" &&
            typeof Blockbench.import === "function") {
          Blockbench.import(
            {
              resource_id: "omni_studio_bbmodel",
              extensions: ["bbmodel"],
              type: "Blockbench Model",
            },
            function (files) {
              if (Array.isArray(files) && files.length > 0 && typeof loadModelFile === "function") {
                loadModelFile(files[0]);
                Blockbench.showQuickMessage("Loaded .bbmodel: " + files[0].name, 2500);
              }
            }
          );
          return;
        }

        const presetId = String(formData.preset || "infernal_elder_dragon");
        const promptSafe = String(formData.prompt_text || "").replace(/"/g, "'").trim();
        const target = String(formData.export_target || "geckolib");

        const cliStudio =
          "python3 omni_blockbench_studio.py --preset " + presetId +
          " --prompt \"" + promptSafe + "\" --out-dir ./out_models";
        const cliGecko =
          "python3 omni_bb_plugin_gen.py export-geckolib --input ./out_models/" +
          presetId + ".bbmodel --out-dir ./geckolib_out";
        const mcpHint =
          "minecraftkit MCP -> mc_suite_orchestrate / studio_engines (preset=" +
          presetId + ", target=" + target + ")";

        const lines = [
          "Preset: " + presetId,
          "Target Format: " + target,
          "Prompt: " + promptSafe,
          "------------------------------------------------------------",
          "1) Generate .bbmodel via omni-factory CLI:",
          cliStudio,
          "2) Export GeckoLib 4 / AzureLib bundle:",
          cliGecko,
          "3) Or invoke via minecraftkit MCP:",
          mcpHint,
        ];

        if (typeof Clip !== "undefined" && typeof Clip.setText === "function") {
          Clip.setText(target === "geckolib" ? (cliStudio + "\n" + cliGecko) : cliStudio);
        }
        showInfoDialog("omni_preset_commands_dialog", "OmniStudio: Ready CLI & MCP Instructions", lines);
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function registerAction(config, menuPath) {
    const action = new Action(config.id, {
      name: config.name,
      description: config.description,
      icon: config.icon,
      category: config.category,
      click: config.click,
    });
    MenuBar.addAction(action, menuPath);
    registeredActions.push(action);
    return action;
  }

  BBPlugin.register(PLUGIN_ID, {
    title: "OmniStudio Assistant",
    author: "OmniSMP Studio",
    icon: "view_in_ar",
    description:
      "Traveling-wave overlap keyframes, 2-bone IK foot-planting, UV bleed guard, 15-axis OBB/Z-fight audit, and OmniStudio preset workflow.",
    about:
      "Adds five clean-room technical artist tools to Blockbench Tools and Animation menus for Minecraft Java, Bedrock, ModelEngine, and GeckoLib rigs.",
    tags: ["Animation", "Minecraft: Java Edition", "Minecraft: Bedrock Edition", "Utility"],
    version: PLUGIN_VERSION,
    variant: "both",
    min_version: "4.10.0",

    onload: function () {
      registerAction(
        {
          id: "omni_traveling_wave",
          name: "OmniStudio: Generate Traveling Wave",
          description: "Write catmullrom traveling-wave overlap keyframes across a bone chain.",
          icon: "waves",
          category: "animation",
          click: runTravelingWaveDialog,
        },
        "animation"
      );

      registerAction(
        {
          id: "omni_limb_ik_footplant",
          name: "OmniStudio: 2-Bone Limb IK Foot-Planting",
          description: "Compute Law-of-Cosines thigh and shin pitch keyframes onto target ground Y.",
          icon: "directions_walk",
          category: "animation",
          click: runLimbIkDialog,
        },
        "animation"
      );

      registerAction(
        {
          id: "omni_uv_bleed_guard",
          name: "OmniStudio: Plaster-Safe UV Bleed Guard",
          description: "Inset per-face UV bounds by 0.02-0.1px to stop mipmap seam bleeding.",
          icon: "grid_on",
          category: "tools",
          click: runUvBleedGuardDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_obb_zfight_inspector",
          name: "OmniStudio: 15-Axis OBB & Z-Fight Inspector",
          description: "Detect OBB overlaps and coplanar Z-fighting across visible cubes.",
          icon: "rule",
          category: "tools",
          click: runObbZfightInspectorDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_preset_importer",
          name: "OmniStudio: Preset & Prompt Importer",
          description: "Import .bbmodel assets or build omni-factory / minecraftkit CLI instructions.",
          icon: "library_add",
          category: "tools",
          click: runPresetImporterDialog,
        },
        "tools"
      );
    },

    onunload: function () {
      while (registeredActions.length > 0) {
        const action = registeredActions.pop();
        if (action && typeof action.delete === "function") {
          action.delete();
        }
      }
      while (activeDialogs.length > 0) {
        const dlg = activeDialogs.pop();
        if (dlg && typeof dlg.close === "function") {
          dlg.close();
        }
      }
    },
  });
})();
'''


def render_blockbench_plugin_source() -> str:
    """Return the pure-ASCII ES6 source code of omni_studio_bb_plugin.js."""
    return _BLOCKBENCH_PLUGIN_JS.lstrip("\n")


def export_blockbench_plugin(out_js_path: Union[Path, str]) -> Dict[str, Any]:
    """Write omni_studio_bb_plugin.js to out_js_path (file or directory) and return metadata."""
    target = Path(out_js_path)
    if target.is_dir() or (not target.suffix and not target.exists()):
        target = target / PLUGIN_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)

    source = render_blockbench_plugin_source()
    encoded = source.encode("ascii")
    target.write_bytes(encoded)

    return {
        "path": str(target),
        "plugin_id": PLUGIN_ID,
        "version": PLUGIN_VERSION,
        "bytes": len(encoded),
        "lines": source.count("\n"),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "actions": list(PLUGIN_ACTION_IDS),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_bb_plugin_gen",
        description="Generate official Blockbench Desktop plugin JS and export GeckoLib 4 / AzureLib bundles.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_plugin = sub.add_parser(
        "export-plugin",
        help="Write omni_studio_bb_plugin.js ready for Blockbench Desktop installation.",
    )
    p_plugin.add_argument(
        "--out",
        required=True,
        help="Output .js file path or destination directory.",
    )
    p_plugin.add_argument("--json", action="store_true", help="Emit JSON summary.")

    p_gecko = sub.add_parser(
        "export-geckolib",
        help="Convert a Blockbench .bbmodel into GeckoLib 4 / AzureLib .geo.json, .animation.json, and PNGs.",
    )
    p_gecko.add_argument("--input", required=True, help="Path to source .bbmodel file.")
    p_gecko.add_argument("--out-dir", required=True, help="Output directory for GeckoLib bundle.")
    p_gecko.add_argument("--name", default=None, help="Optional normalized model identifier override.")
    p_gecko.add_argument("--json", action="store_true", help="Emit JSON summary.")

    p_val = sub.add_parser(
        "validate-geckolib",
        help="Validate GeckoLib 4 / AzureLib .geo.json, .animation.json, and extracted PNG textures.",
    )
    p_val.add_argument("--geo", required=True, help="Path to .geo.json file.")
    p_val.add_argument("--anim", default=None, help="Optional path to .animation.json file.")
    p_val.add_argument("--texture-dir", default=None, help="Optional directory containing diffuse/emissive PNGs.")
    p_val.add_argument("--json", action="store_true", help="Emit JSON report.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.command == "export-plugin":
        result = export_blockbench_plugin(args.out)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"[omni_bb_plugin_gen] Exported {result['plugin_id']} v{result['version']} -> "
                f"{result['path']} ({result['bytes']} bytes, {len(result['actions'])} actions)"
            )
        return 0

    if args.command == "export-geckolib":
        result = export_geckolib_bundle(args.input, args.out_dir, model_name=args.name)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            status = "PASS" if result["validation"]["ok"] else "FAIL"
            print(
                f"[omni_bb_plugin_gen] {status} {result['model_name']}: "
                f"bones={result['bone_count']} cubes={result['cube_count']} "
                f"anims={result['animation_count']} keyframes={result['keyframe_count']} -> {result['out_dir']}"
            )
        return 0 if result["validation"]["ok"] else 1

    if args.command == "validate-geckolib":
        report = validate_geckolib_bundle(args.geo, args.anim, args.texture_dir)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            status = "PASS" if report["ok"] else "FAIL"
            print(
                f"[omni_bb_plugin_gen:validate] {status}: "
                f"errors={len(report['errors'])} warnings={len(report['warnings'])}"
            )
            for err in report["errors"]:
                print(f"  ERROR: {err}", file=sys.stderr)
        return 0 if report["ok"] else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())

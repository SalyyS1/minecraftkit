#!/usr/bin/env python3
"""Official Blockbench Desktop plugin generator and GeckoLib 4 / AzureLib exporter.

Provides two standalone capabilities in pure Python (100% ASCII):
1. export_blockbench_plugin(out_js_path): emits omni_studio_bb_plugin.js following
   JannisX11/blockbench-plugins conventions with 11 interactive Blockbench actions.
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
PLUGIN_VERSION = "3.0.0"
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
    "omni_generate_alpha_cutout_plane",
    "omni_embed_ball_socket_joint",
    "omni_oklch_palette_swap",
    "omni_inverted_hull_outline",
    "omni_curve_baker_and_meg_tagger",
    "omni_weld_and_fix_pivots",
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
  const PLUGIN_VERSION = "3.0.0";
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

  const ALPHA_CUTOUT_PALETTES = {
    snow_white: {
      highlight: [246, 250, 255],
      mid: [208, 220, 236],
      shadow: [136, 156, 186],
      rim: [58, 72, 102],
      accent: [178, 212, 248],
    },
    crimson_flame: {
      highlight: [255, 224, 132],
      mid: [236, 92, 48],
      shadow: [152, 32, 34],
      rim: [68, 16, 28],
      accent: [255, 168, 76],
    },
    glacier_cyan: {
      highlight: [220, 252, 255],
      mid: [88, 206, 232],
      shadow: [38, 118, 164],
      rim: [22, 48, 82],
      accent: [156, 244, 255],
    },
    royal_gold: {
      highlight: [255, 244, 178],
      mid: [232, 182, 64],
      shadow: [158, 104, 28],
      rim: [68, 42, 18],
      accent: [255, 218, 116],
    },
    obsidian_violet: {
      highlight: [212, 172, 255],
      mid: [132, 74, 204],
      shadow: [72, 36, 128],
      rim: [36, 20, 64],
      accent: [178, 122, 246],
    },
    sakura_pink: {
      highlight: [255, 236, 244],
      mid: [244, 152, 188],
      shadow: [184, 82, 128],
      rim: [78, 30, 58],
      accent: [255, 198, 220],
    },
  };

  function srgbToLinear(c) {
    const v = c / 255.0;
    return v <= 0.04045 ? (v / 12.92) : Math.pow((v + 0.055) / 1.055, 2.4);
  }

  function linearToSrgb(v) {
    const c = clamp(v, 0.0, 1.0);
    const s = c <= 0.0031308
      ? (12.92 * c)
      : (1.055 * Math.pow(c, 1.0 / 2.4) - 0.055);
    return clamp(Math.round(s * 255.0), 0, 255);
  }

  function rgbToOklab(rgb) {
    const r = srgbToLinear(rgb[0]);
    const g = srgbToLinear(rgb[1]);
    const b = srgbToLinear(rgb[2]);
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [
      0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    ];
  }

  function oklabToRgb(lab) {
    const l = lab[0] + 0.3963377774 * lab[1] + 0.2158037573 * lab[2];
    const m = lab[0] - 0.1055613458 * lab[1] - 0.0638541728 * lab[2];
    const s = lab[0] - 0.0894841775 * lab[1] - 1.2914855480 * lab[2];
    const l3 = l * l * l;
    const m3 = m * m * m;
    const s3 = s * s * s;
    const r = linearToSrgb(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3);
    const g = linearToSrgb(-1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3);
    const b = linearToSrgb(-0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3);
    if (r === 0 && g === 0 && b === 0) {
      return [24, 28, 44];
    }
    return [r, g, b];
  }

  function lerpOklabRgb(rgbA, rgbB, t) {
    const u = clamp(t, 0.0, 1.0);
    const a = rgbToOklab(rgbA);
    const b = rgbToOklab(rgbB);
    return oklabToRgb([
      a[0] + (b[0] - a[0]) * u,
      a[1] + (b[1] - a[1]) * u,
      a[2] + (b[2] - a[2]) * u,
    ]);
  }

  function sampleCutoutProfile(profile, u, v) {
    if (profile === "feather_vane") {
      const dx = Math.abs(u - 0.5) * 2.0;
      const t = clamp((v - 0.05) / 0.86, 0.0, 1.0);
      const env = Math.pow(Math.sin(Math.PI * t), 0.72) * (1.0 - 0.16 * v);
      const notch = 0.06 * Math.sin(v * 26.0 - dx * 6.0);
      const inQuill = v >= 0.78 && v <= 0.96 && dx <= 0.09;
      const inside = (v >= 0.04 && v <= 0.94 && dx <= Math.max(0.0, env - Math.max(0.0, notch))) || inQuill;
      const shade = clamp(0.88 - 0.45 * v - 0.32 * dx, 0.0, 1.0);
      const accent = dx < 0.09 ? 0.85 : (0.12 * Math.max(0.0, Math.sin(v * 22.0 - dx * 8.0)));
      return { inside: inside, shade: shade, accent: accent };
    }

    if (profile === "dragon_membrane") {
      const topY = 0.08 + 0.16 * u * u;
      const scallop = 0.14 * Math.abs(Math.sin(u * Math.PI * 3.0));
      const botY = 0.94 - 0.18 * u - scallop;
      const inside = u >= 0.04 && u <= 0.96 && v >= topY && v <= botY;
      const relV = botY > topY ? clamp((v - topY) / (botY - topY), 0.0, 1.0) : 0.5;
      const d1 = Math.abs((v - 0.10) - 2.2 * (u - 0.05));
      const d2 = Math.abs((v - 0.10) - 1.15 * (u - 0.05));
      const d3 = Math.abs((v - 0.10) - 0.62 * (u - 0.05));
      const vein = (d1 < 0.045 || d2 < 0.045 || d3 < 0.045 || (v - topY) < 0.055) ? 0.78 : 0.0;
      const shade = clamp(0.85 - 0.55 * relV + 0.12 * (1.0 - u), 0.0, 1.0);
      return { inside: inside, shade: shade, accent: vein };
    }

    if (profile === "fur_tuft") {
      const locks = [
        { cx: 0.25, topY: 0.12, tipY: 0.82, hw: 0.20, sway: -0.05 },
        { cx: 0.50, topY: 0.06, tipY: 0.95, hw: 0.24, sway: 0.03 },
        { cx: 0.75, topY: 0.12, tipY: 0.80, hw: 0.20, sway: 0.06 },
      ];
      let inside = v >= 0.06 && v <= 0.30 && Math.abs(u - 0.5) <= 0.40;
      let bestRidge = 0.0;
      for (let i = 0; i < locks.length; i += 1) {
        const lk = locks[i];
        if (v >= lk.topY && v <= lk.tipY) {
          const frac = (v - lk.topY) / (lk.tipY - lk.topY);
          const center = lk.cx + lk.sway * Math.sin(frac * Math.PI);
          const halfW = lk.hw * (1.0 - Math.pow(frac, 1.15));
          const dist = Math.abs(u - center);
          if (dist <= halfW) {
            inside = true;
            const ridge = halfW > 1e-4 ? (1.0 - dist / halfW) : 0.0;
            if (ridge > bestRidge) {
              bestRidge = ridge;
            }
          }
        }
      }
      const shade = clamp(0.86 - 0.55 * v + 0.22 * bestRidge, 0.0, 1.0);
      const accent = bestRidge > 0.72 ? 0.55 : 0.0;
      return { inside: inside, shade: shade, accent: accent };
    }

    if (profile === "blade_edge") {
      const dx = Math.abs(u - 0.5);
      let halfW = 0.0;
      if (v >= 0.05 && v < 0.28) {
        halfW = 0.32 * ((v - 0.05) / 0.23);
      } else if (v >= 0.28 && v <= 0.95) {
        halfW = 0.32 - 0.05 * ((v - 0.28) / 0.67);
      }
      const inside = v >= 0.05 && v <= 0.95 && dx <= halfW;
      const inFuller = dx < 0.065 && v >= 0.24 && v <= 0.88;
      const edgeBevel = halfW > 0.02 && dx >= halfW * 0.62;
      const shade = clamp((inFuller ? 0.28 : 0.66) + 0.28 * (1.0 - v) + (edgeBevel ? 0.25 : 0.0), 0.0, 1.0);
      const accent = edgeBevel ? 0.85 : 0.0;
      return { inside: inside, shade: shade, accent: accent };
    }

    if (profile === "slash_crescent_ribbon") {
      const dOuter = Math.sqrt(Math.pow(u - 0.54, 2) + Math.pow(v - 0.50, 2));
      const dInner = Math.sqrt(Math.pow(u - 0.30, 2) + Math.pow(v - 0.52, 2));
      const inside = dOuter <= 0.45 && dInner >= 0.35;
      const outerEdge = clamp(1.0 - Math.abs(0.45 - dOuter) / 0.18, 0.0, 1.0);
      const shade = clamp(0.32 + 0.65 * outerEdge, 0.0, 1.0);
      const accent = outerEdge > 0.68 ? 0.90 : 0.15;
      return { inside: inside, shade: shade, accent: accent };
    }

    if (profile === "ofuda_talisman") {
      const notchCut = u > 0.76 && v > 0.87;
      const inside = u >= 0.14 && u <= 0.86 && v >= 0.05 && v <= 0.95 && !notchCut;
      const dx = Math.abs(u - 0.5);
      const border =
        (dx >= 0.26 && dx <= 0.31 && v >= 0.11 && v <= 0.89) ||
        (dx <= 0.31 && ((v >= 0.11 && v <= 0.15) || (v >= 0.85 && v <= 0.89)));
      const sealSpine = dx <= 0.035 && v >= 0.22 && v <= 0.78;
      const sealBars =
        dx <= 0.16 &&
        ((v >= 0.28 && v <= 0.33) || (v >= 0.46 && v <= 0.51) || (v >= 0.64 && v <= 0.69));
      const sealRing = Math.abs(Math.sqrt(Math.pow(u - 0.5, 2) + Math.pow(v - 0.48, 2)) - 0.13) < 0.025;
      const accent = (border || sealSpine || sealBars || sealRing) ? 0.92 : 0.0;
      const shade = clamp(0.92 - 0.32 * v - 0.10 * dx, 0.0, 1.0);
      return { inside: inside, shade: shade, accent: accent };
    }

    // butterfly_wing
    const fx = (u - 0.52) / 0.42;
    const fy = (v - 0.32) / 0.26;
    const inFore = (fx * fx + fy * fy) <= 1.0;
    const hx = (u - 0.44) / 0.30;
    const hy = (v - 0.69) / 0.24;
    const inHind = (hx * hx + hy * hy) <= 1.0;
    const inside = (inFore || inHind) && u >= 0.06 && u <= 0.95;
    const eye1 = Math.sqrt(Math.pow(u - 0.64, 2) + Math.pow(v - 0.31, 2));
    const eye2 = Math.sqrt(Math.pow(u - 0.46, 2) + Math.pow(v - 0.68, 2));
    const eyeSpot = (eye1 >= 0.05 && eye1 <= 0.11) || (eye2 >= 0.04 && eye2 <= 0.09);
    const radial = Math.abs(Math.sin(Math.atan2(v - 0.45, u - 0.12) * 5.0));
    const vein = radial < 0.08;
    const shade = clamp(0.84 - 0.38 * v + 0.18 * (1.0 - Math.abs(u - 0.5)), 0.0, 1.0);
    const accent = eyeSpot ? 0.92 : (vein ? 0.48 : 0.0);
    return { inside: inside, shade: shade, accent: accent };
  }

  function rasterizeAlphaCutoutRgba(profile, paletteKey, texW, texH) {
    const pal = ALPHA_CUTOUT_PALETTES[paletteKey] || ALPHA_CUTOUT_PALETTES.snow_white;
    const total = texW * texH;
    const mask = new Uint8Array(total);
    const shades = new Float32Array(total);
    const accents = new Float32Array(total);

    for (let y = 0; y < texH; y += 1) {
      const v = (y + 0.5) / texH;
      for (let x = 0; x < texW; x += 1) {
        const u = (x + 0.5) / texW;
        const sample = sampleCutoutProfile(profile, u, v);
        const idx = y * texW + x;
        if (sample.inside) {
          mask[idx] = 1;
          shades[idx] = sample.shade;
          accents[idx] = sample.accent;
        }
      }
    }

    const rgba = new Uint8ClampedArray(total * 4);
    for (let y = 0; y < texH; y += 1) {
      for (let x = 0; x < texW; x += 1) {
        const idx = y * texW + x;
        const out = idx * 4;
        if (mask[idx] === 0) {
          rgba[out] = 0;
          rgba[out + 1] = 0;
          rgba[out + 2] = 0;
          rgba[out + 3] = 0;
          continue;
        }
        const isEdge =
          x === 0 || x === texW - 1 || y === 0 || y === texH - 1 ||
          mask[idx - 1] === 0 || mask[idx + 1] === 0 ||
          mask[idx - texW] === 0 || mask[idx + texW] === 0;

        let rgb;
        if (isEdge) {
          rgb = pal.rim;
        } else {
          const sh = clamp(shades[idx], 0.0, 1.0);
          rgb = sh < 0.5
            ? lerpOklabRgb(pal.shadow, pal.mid, sh * 2.0)
            : lerpOklabRgb(pal.mid, pal.highlight, (sh - 0.5) * 2.0);
          const acc = clamp(accents[idx], 0.0, 1.0);
          if (acc > 0.01) {
            rgb = lerpOklabRgb(rgb, pal.accent, acc * 0.6);
          }
        }
        rgba[out] = rgb[0];
        rgba[out + 1] = rgb[1];
        rgba[out + 2] = rgb[2];
        rgba[out + 3] = 255;
      }
    }
    return rgba;
  }

  const PNG_CRC_TABLE = (function () {
    const tbl = new Uint32Array(256);
    for (let n = 0; n < 256; n += 1) {
      let c = n;
      for (let k = 0; k < 8; k += 1) {
        c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      }
      tbl[n] = c >>> 0;
    }
    return tbl;
  })();

  function crc32Bytes(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i += 1) {
      c = PNG_CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  function adler32Bytes(bytes) {
    let s1 = 1;
    let s2 = 0;
    for (let i = 0; i < bytes.length; i += 1) {
      s1 = (s1 + bytes[i]) % 65521;
      s2 = (s2 + s1) % 65521;
    }
    return ((s2 << 16) | s1) >>> 0;
  }

  function pushU32BE(arr, val) {
    arr.push((val >>> 24) & 0xff, (val >>> 16) & 0xff, (val >>> 8) & 0xff, val & 0xff);
  }

  function buildPngChunk(tag, dataBytes) {
    const body = new Uint8Array(4 + dataBytes.length);
    for (let i = 0; i < 4; i += 1) {
      body[i] = tag.charCodeAt(i) & 0xff;
    }
    body.set(dataBytes, 4);
    const crc = crc32Bytes(body);
    const out = [];
    pushU32BE(out, dataBytes.length);
    for (let i = 0; i < body.length; i += 1) {
      out.push(body[i]);
    }
    pushU32BE(out, crc);
    return out;
  }

  function bytesToBase64(bytes) {
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let out = "";
    for (let i = 0; i < bytes.length; i += 3) {
      const b0 = bytes[i];
      const has1 = i + 1 < bytes.length;
      const has2 = i + 2 < bytes.length;
      const b1 = has1 ? bytes[i + 1] : 0;
      const b2 = has2 ? bytes[i + 2] : 0;
      const triple = (b0 << 16) | (b1 << 8) | b2;
      out += alphabet[(triple >>> 18) & 63];
      out += alphabet[(triple >>> 12) & 63];
      out += has1 ? alphabet[(triple >>> 6) & 63] : "=";
      out += has2 ? alphabet[triple & 63] : "=";
    }
    return out;
  }

  function encodeRgbaToPngDataUrl(rgba, width, height) {
    const rowStride = width * 4;
    const raw = new Uint8Array((rowStride + 1) * height);
    for (let y = 0; y < height; y += 1) {
      const dst = y * (rowStride + 1);
      raw[dst] = 0;
      raw.set(rgba.subarray(y * rowStride, (y + 1) * rowStride), dst + 1);
    }

    const zlibStream = [0x78, 0x01];
    const maxBlock = 65535;
    for (let pos = 0; pos < raw.length; pos += maxBlock) {
      const end = Math.min(raw.length, pos + maxBlock);
      const len = end - pos;
      const isFinal = end >= raw.length ? 1 : 0;
      const nlen = (~len) & 0xffff;
      zlibStream.push(
        isFinal,
        len & 0xff,
        (len >>> 8) & 0xff,
        nlen & 0xff,
        (nlen >>> 8) & 0xff
      );
      for (let i = pos; i < end; i += 1) {
        zlibStream.push(raw[i]);
      }
    }
    pushU32BE(zlibStream, adler32Bytes(raw));

    const ihdr = [];
    pushU32BE(ihdr, width);
    pushU32BE(ihdr, height);
    ihdr.push(8, 6, 0, 0, 0);

    const png = [137, 80, 78, 71, 13, 10, 26, 10]
      .concat(buildPngChunk("IHDR", new Uint8Array(ihdr)))
      .concat(buildPngChunk("IDAT", new Uint8Array(zlibStream)))
      .concat(buildPngChunk("IEND", new Uint8Array(0)));
    return "data:image/png;base64," + bytesToBase64(png);
  }

  function renderAlphaCutoutDataUrl(rgba, width, height) {
    if (typeof document !== "undefined" && typeof document.createElement === "function") {
      const canvas = document.createElement("canvas");
      if (canvas && typeof canvas.getContext === "function") {
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (ctx && typeof ctx.createImageData === "function" && typeof ctx.putImageData === "function") {
          const imgData = ctx.createImageData(width, height);
          if (imgData && imgData.data && imgData.data.set) {
            imgData.data.set(rgba);
          } else if (imgData && imgData.data) {
            for (let i = 0; i < rgba.length; i += 1) {
              imgData.data[i] = rgba[i];
            }
          }
          ctx.putImageData(imgData, 0, 0);
          if (typeof canvas.toDataURL === "function") {
            const url = canvas.toDataURL("image/png");
            if (typeof url === "string" && url.indexOf("data:image/png") === 0) {
              return url;
            }
          }
        }
      }
    }
    return encodeRgbaToPngDataUrl(rgba, width, height);
  }

  function attachCubeToParent(cube, parentGroup) {
    if (typeof cube.init === "function") {
      cube.init();
    } else if (Array.isArray(Cube.all) && Cube.all.indexOf(cube) === -1) {
      Cube.all.push(cube);
    }
    if (typeof cube.addTo === "function") {
      if (parentGroup) {
        cube.addTo(parentGroup);
      } else {
        cube.addTo();
      }
    } else if (parentGroup && Array.isArray(parentGroup.children)) {
      parentGroup.children.push(cube);
      cube.parent = parentGroup;
    } else {
      cube.parent = "root";
    }
  }

  function runAlphaCutoutPlaneDialog() {
    const dialog = new Dialog({
      id: "omni_alpha_cutout_plane_dialog",
      title: "OmniStudio: RGBA Alpha-Cutout Plane Generator",
      form: {
        profile: {
          label: "Cutout Profile",
          type: "select",
          options: {
            feather_vane: "Feather Vane",
            dragon_membrane: "Dragon Membrane",
            fur_tuft: "Fur Tuft",
            blade_edge: "Blade Edge",
            slash_crescent_ribbon: "Slash Crescent Ribbon",
            ofuda_talisman: "Ofuda Talisman",
            butterfly_wing: "Butterfly Wing",
          },
          value: "feather_vane",
        },
        width: {
          label: "Plane Width (voxels)",
          type: "number",
          value: 6.0,
          min: 1.0,
          max: 32.0,
          step: 0.5,
        },
        height: {
          label: "Plane Height (voxels)",
          type: "number",
          value: 10.0,
          min: 1.0,
          max: 32.0,
          step: 0.5,
        },
        orientation: {
          label: "Plane Orientation",
          type: "select",
          options: {
            XY: "XY (Front / Back Thin Z)",
            YZ: "YZ (Side Thin X)",
            XZ: "XZ (Horizontal Thin Y)",
          },
          value: "XY",
        },
        palette: {
          label: "Oklab Palette",
          type: "select",
          options: {
            snow_white: "Snow White",
            crimson_flame: "Crimson Flame",
            glacier_cyan: "Glacier Cyan",
            royal_gold: "Royal Gold",
            obsidian_violet: "Obsidian Violet",
            sakura_pink: "Sakura Pink",
          },
          value: "snow_white",
        },
      },
      onConfirm: function (formData) {
        const profile = String(formData.profile || "feather_vane");
        const paletteKey = String(formData.palette || "snow_white");
        const orientation = String(formData.orientation || "XY").toUpperCase();
        const width = clamp(Number(formData.width) || 6.0, 1.0, 32.0);
        const height = clamp(Number(formData.height) || 10.0, 1.0, 32.0);
        const halfThick = 0.025;

        const targetGroup = (Group.selected && Group.selected instanceof Group) ? Group.selected : null;
        const anchor = (targetGroup && Array.isArray(targetGroup.origin))
          ? [Number(targetGroup.origin[0]) || 0, Number(targetGroup.origin[1]) || 0, Number(targetGroup.origin[2]) || 0]
          : [0, 0, 0];

        let fromVec;
        let toVec;
        let broadFaces;
        if (orientation === "YZ") {
          fromVec = [round4(anchor[0] - halfThick), round4(anchor[1]), round4(anchor[2] - width * 0.5)];
          toVec = [round4(anchor[0] + halfThick), round4(anchor[1] + height), round4(anchor[2] + width * 0.5)];
          broadFaces = ["east", "west"];
        } else if (orientation === "XZ") {
          fromVec = [round4(anchor[0] - width * 0.5), round4(anchor[1] - halfThick), round4(anchor[2])];
          toVec = [round4(anchor[0] + width * 0.5), round4(anchor[1] + halfThick), round4(anchor[2] + height)];
          broadFaces = ["up", "down"];
        } else {
          fromVec = [round4(anchor[0] - width * 0.5), round4(anchor[1]), round4(anchor[2] - halfThick)];
          toVec = [round4(anchor[0] + width * 0.5), round4(anchor[1] + height), round4(anchor[2] + halfThick)];
          broadFaces = ["north", "south"];
        }

        const texW = clamp(Math.round(width * 4), 16, 128);
        const texH = clamp(Math.round(height * 4), 16, 128);
        const rgba = rasterizeAlphaCutoutRgba(profile, paletteKey, texW, texH);
        const dataUrl = renderAlphaCutoutDataUrl(rgba, texW, texH);

        const uvW = (typeof Project !== "undefined" && Project.texture_width) ? Number(Project.texture_width) : texW;
        const uvH = (typeof Project !== "undefined" && Project.texture_height) ? Number(Project.texture_height) : texH;

        const createdElements = [];
        const createdTextures = [];
        Undo.initEdit({ elements: createdElements, textures: createdTextures, outliner: true });

        let texRef = 0;
        const texName = "omni_" + profile + "_" + paletteKey + ".png";
        if (typeof Texture !== "undefined") {
          const tex = new Texture({
            name: texName,
            mode: "bitmap",
            keep_size: true,
          });
          if (typeof tex.fromDataURL === "function") {
            tex.fromDataURL(dataUrl);
          } else {
            tex.source = dataUrl;
          }
          if (typeof tex.add === "function") {
            tex.add(false);
          }
          tex.width = texW;
          tex.height = texH;
          createdTextures.push(tex);
          texRef = (tex.uuid !== undefined && tex.uuid !== null)
            ? tex.uuid
            : ((tex.id !== undefined && tex.id !== null) ? tex.id : 0);
        }

        const faces = {};
        for (let i = 0; i < FACE_KEYS.length; i += 1) {
          const fk = FACE_KEYS[i];
          if (fk === broadFaces[0]) {
            faces[fk] = { uv: [0, 0, round4(uvW), round4(uvH)], texture: texRef };
          } else if (fk === broadFaces[1]) {
            faces[fk] = { uv: [round4(uvW), 0, 0, round4(uvH)], texture: texRef };
          } else {
            faces[fk] = { uv: [0, 0, 0, 0], texture: null };
          }
        }

        const cube = new Cube({
          name: "omni_" + profile + "_" + orientation.toLowerCase(),
          from: fromVec,
          to: toVec,
          origin: [round4(anchor[0]), round4(anchor[1]), round4(anchor[2])],
          rotation: [0, 0, 0],
          inflate: 0.0,
          box_uv: false,
          autouv: 0,
          faces: faces,
        });
        cube.box_uv = false;
        cube.autouv = 0;
        cube.faces = faces;
        attachCubeToParent(cube, targetGroup);
        createdElements.push(cube);

        Undo.finishEdit("Generate alpha-cutout plane");
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({ elements: createdElements, element_aspects: { geometry: true, uv: true, faces: true } });
        }
        if (typeof updateSelection === "function") {
          updateSelection();
        }
        Blockbench.showQuickMessage(
          "Alpha-cutout plane created: " + profile + " (" + width + "x" + height + "v, 0.05v " + orientation + ", " +
            texW + "x" + texH + "px).",
          3000
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function computeGroupDirectBounds(group) {
    if (!group || !Array.isArray(group.children)) {
      return null;
    }
    let minX = Infinity;
    let minY = Infinity;
    let minZ = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    let maxZ = -Infinity;
    let count = 0;
    for (let i = 0; i < group.children.length; i += 1) {
      const ch = group.children[i];
      if (!ch || !Array.isArray(ch.from) || !Array.isArray(ch.to)) {
        continue;
      }
      const loX = Math.min(Number(ch.from[0]), Number(ch.to[0]));
      const hiX = Math.max(Number(ch.from[0]), Number(ch.to[0]));
      const loY = Math.min(Number(ch.from[1]), Number(ch.to[1]));
      const hiY = Math.max(Number(ch.from[1]), Number(ch.to[1]));
      const loZ = Math.min(Number(ch.from[2]), Number(ch.to[2]));
      const hiZ = Math.max(Number(ch.from[2]), Number(ch.to[2]));
      minX = Math.min(minX, loX);
      maxX = Math.max(maxX, hiX);
      minY = Math.min(minY, loY);
      maxY = Math.max(maxY, hiY);
      minZ = Math.min(minZ, loZ);
      maxZ = Math.max(maxZ, hiZ);
      count += 1;
    }
    if (count === 0) {
      return null;
    }
    return {
      min: [minX, minY, minZ],
      max: [maxX, maxY, maxZ],
      center: [(minX + maxX) * 0.5, (minY + maxY) * 0.5, (minZ + maxZ) * 0.5],
    };
  }

  function dominantCardinalAxis(vec) {
    const ax = Math.abs(vec[0]);
    const ay = Math.abs(vec[1]);
    const az = Math.abs(vec[2]);
    if (ax >= ay && ax >= az) {
      return { index: 0, sign: vec[0] >= 0 ? 1 : -1 };
    }
    if (az >= ax && az >= ay) {
      return { index: 2, sign: vec[2] >= 0 ? 1 : -1 };
    }
    return { index: 1, sign: vec[1] >= 0 ? 1 : -1 };
  }

  function buildAxisAlignedBoxAround(pivot, axisIndex, axisSign, negSpan, posSpan, transRadius) {
    const fromVec = [0, 0, 0];
    const toVec = [0, 0, 0];
    for (let k = 0; k < 3; k += 1) {
      if (k === axisIndex) {
        if (axisSign >= 0) {
          fromVec[k] = round4(pivot[k] - negSpan);
          toVec[k] = round4(pivot[k] + posSpan);
        } else {
          fromVec[k] = round4(pivot[k] - posSpan);
          toVec[k] = round4(pivot[k] + negSpan);
        }
      } else {
        fromVec[k] = round4(pivot[k] - transRadius);
        toVec[k] = round4(pivot[k] + transRadius);
      }
    }
    return { from: fromVec, to: toVec };
  }

  function buildUniformFaces(texRef) {
    const faces = {};
    for (let i = 0; i < FACE_KEYS.length; i += 1) {
      faces[FACE_KEYS[i]] = { uv: [0, 0, 4, 4], texture: texRef };
    }
    return faces;
  }

  function runEmbedBallSocketJointDialog() {
    const groupOptions = buildGroupOptions();
    const uuids = Object.keys(groupOptions);
    if (uuids.length === 0) {
      Blockbench.showQuickMessage("Project has no bone groups to embed a joint.", 2500);
      return;
    }
    const defaultChild = (Group.selected && Group.selected.uuid) ? Group.selected.uuid : uuids[0];

    const dialog = new Dialog({
      id: "omni_embed_ball_socket_dialog",
      title: "OmniStudio: Embed Ball-and-Socket Hinge Joint",
      form: {
        child_group: {
          label: "Child Bone Group",
          type: "select",
          options: groupOptions,
          value: defaultChild,
        },
        embed_depth: {
          label: "Socket Embed Depth (0.5-2.0 voxels)",
          type: "number",
          value: 1.25,
          min: 0.5,
          max: 2.0,
          step: 0.05,
        },
        socket_radius: {
          label: "Socket Cap Radius (0.6-2.5 voxels)",
          type: "number",
          value: 1.25,
          min: 0.6,
          max: 2.5,
          step: 0.05,
        },
        add_inflate_collar: {
          label: "Add +0.18 Inflate Armor / Fur Cuff Collar Trim",
          type: "checkbox",
          value: true,
        },
      },
      onConfirm: function (formData) {
        const childGroup = findGroupByUuid(formData.child_group) || Group.selected;
        if (!childGroup) {
          Blockbench.showQuickMessage("Selected child bone group no longer exists.", 2500);
          return;
        }
        const embedDepth = clamp(Number(formData.embed_depth) || 1.25, 0.5, 2.0);
        const socketRadius = clamp(Number(formData.socket_radius) || 1.25, 0.6, 2.5);
        const addCollar = Boolean(formData.add_inflate_collar);

        const parentGroup = (childGroup.parent && childGroup.parent !== "root" && typeof childGroup.parent === "object")
          ? childGroup.parent
          : null;

        const childOrigin = Array.isArray(childGroup.origin)
          ? [Number(childGroup.origin[0]) || 0, Number(childGroup.origin[1]) || 0, Number(childGroup.origin[2]) || 0]
          : [0, 0, 0];
        const childBounds = computeGroupDirectBounds(childGroup);
        const parentBounds = computeGroupDirectBounds(parentGroup);

        let dirToParent = [0, 1, 0];
        if (parentBounds && childBounds) {
          const d = vecNormalize(vecSub(parentBounds.center, childBounds.center));
          if (d) {
            dirToParent = d;
          }
        } else if (parentGroup && Array.isArray(parentGroup.origin)) {
          const pOrigin = [
            Number(parentGroup.origin[0]) || 0,
            Number(parentGroup.origin[1]) || 0,
            Number(parentGroup.origin[2]) || 0,
          ];
          const d = vecNormalize(vecSub(pOrigin, childOrigin));
          if (d) {
            dirToParent = d;
          }
        }

        const dom = dominantCardinalAxis(dirToParent);
        const pivot = [childOrigin[0], childOrigin[1], childOrigin[2]];
        let insetPivot = 0.0;
        if (parentBounds) {
          for (let k = 0; k < 3; k += 1) {
            pivot[k] = clamp(pivot[k], parentBounds.min[k], parentBounds.max[k]);
          }
          insetPivot = Math.min(embedDepth * 0.35, (parentBounds.max[dom.index] - parentBounds.min[dom.index]) * 0.35);
          pivot[dom.index] = clamp(
            pivot[dom.index] + dom.sign * insetPivot,
            parentBounds.min[dom.index],
            parentBounds.max[dom.index]
          );
        } else if (parentGroup && Array.isArray(parentGroup.origin)) {
          const pOrigin = [
            Number(parentGroup.origin[0]) || 0,
            Number(parentGroup.origin[1]) || 0,
            Number(parentGroup.origin[2]) || 0,
          ];
          const distToParent = vecLen(vecSub(pOrigin, childOrigin));
          insetPivot = Math.min(embedDepth * 0.35, distToParent * 0.25);
          pivot[dom.index] = childOrigin[dom.index] + dom.sign * insetPivot;
        }
        const cleanPivot = [round4(pivot[0]), round4(pivot[1]), round4(pivot[2])];

        // Embedded inner spherical-octagonal socket cap seated <= embedDepth inside parent volume
        const capInwardReach = round4(Math.max(0.25, Math.min(embedDepth - insetPivot, embedDepth * 0.85)));
        const capOutwardReach = round4(Math.min(socketRadius * 0.45, Math.max(0.2, insetPivot || embedDepth * 0.3)));
        const capTransRadius = round4(socketRadius * 0.88);
        const capBox = buildAxisAlignedBoxAround(
          cleanPivot,
          dom.index,
          dom.sign,
          capOutwardReach,
          capInwardReach,
          capTransRadius
        );
        const octaRot = [0, 0, 0];
        octaRot[dom.index] = 45;

        const baseName = String(childGroup.name || "bone").replace(/[^a-zA-Z0-9_]+/g, "_");
        const createdElements = [];
        Undo.initEdit({ groups: [childGroup], elements: createdElements, outliner: true });

        childGroup.origin = cleanPivot.slice();

        const capCube = new Cube({
          name: baseName + "_socket_cap",
          from: capBox.from,
          to: capBox.to,
          origin: cleanPivot.slice(),
          rotation: octaRot,
          inflate: 0.0,
          box_uv: false,
          autouv: 0,
          faces: buildUniformFaces(0),
        });
        capCube.box_uv = false;
        capCube.autouv = 0;
        attachCubeToParent(capCube, childGroup);
        createdElements.push(capCube);

        if (addCollar) {
          const collarCenter = cleanPivot.slice();
          collarCenter[dom.index] = round4(cleanPivot[dom.index] - dom.sign * 0.35);
          const collarHalfAxial = round4(Math.min(0.45, socketRadius * 0.35));
          const collarTrans = round4(socketRadius * 0.94);
          const collarBox = buildAxisAlignedBoxAround(
            collarCenter,
            dom.index,
            dom.sign,
            collarHalfAxial,
            collarHalfAxial,
            collarTrans
          );
          const collarCube = new Cube({
            name: baseName + "_hinge_collar",
            from: collarBox.from,
            to: collarBox.to,
            origin: cleanPivot.slice(),
            rotation: [0, 0, 0],
            inflate: 0.18,
            box_uv: false,
            autouv: 0,
            faces: buildUniformFaces(0),
          });
          collarCube.inflate = 0.18;
          collarCube.box_uv = false;
          collarCube.autouv = 0;
          attachCubeToParent(collarCube, childGroup);
          createdElements.push(collarCube);
        }

        Undo.finishEdit("Embed ball-and-socket hinge joint");
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({ elements: createdElements, groups: [childGroup], element_aspects: { geometry: true } });
        }
        if (typeof updateSelection === "function") {
          updateSelection();
        }
        Blockbench.showQuickMessage(
          "Ball-and-socket joint embedded on " + childGroup.name +
            " (pivot=[" + cleanPivot.join(", ") + "], depth=" + embedDepth +
            ", collar=" + (addCollar ? "+0.18" : "off") + ").",
          3500
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  const CHROMA_SWAP_THEMES = {
    crimson_flame: { label: "Crimson Flame", targetHueDeg: 28.0, chromaScale: 1.08 },
    glacier_frost: { label: "Glacier Frost", targetHueDeg: 228.0, chromaScale: 1.02 },
    jade_celestial: { label: "Jade Celestial", targetHueDeg: 156.0, chromaScale: 1.05 },
    void_amethyst: { label: "Void Amethyst", targetHueDeg: 296.0, chromaScale: 1.10 },
    solar_gold: { label: "Solar Gold", targetHueDeg: 78.0, chromaScale: 1.06 },
    sakura_blossom: { label: "Sakura Blossom", targetHueDeg: 345.0, chromaScale: 0.95 },
  };

  const OUTLINE_TINT_PALETTES = {
    indigo_ink: { label: "Indigo Ink (Cool Cel)", rgb: [26, 22, 48] },
    crimson_umber: { label: "Crimson Umber (Warm Dark)", rgb: [48, 18, 24] },
    glacier_navy: { label: "Glacier Navy (Frost Cel)", rgb: [18, 34, 56] },
    forest_slate: { label: "Forest Slate (Jade Cel)", rgb: [18, 42, 34] },
    violet_dusk: { label: "Violet Dusk (Void Cel)", rgb: [38, 20, 58] },
    warm_espresso: { label: "Warm Espresso (Anime Ink)", rgb: [46, 30, 22] },
  };

  const MEG_BONE_PREFIXES = ["hi_", "segf_", "seg_", "ob_", "h_", "p_", "b_"];

  function oklabToLinearRgbRaw(L, a, b) {
    const l = L + 0.3963377774 * a + 0.2158037573 * b;
    const m = L - 0.1055613458 * a - 0.0638541728 * b;
    const s = L - 0.0894841775 * a - 1.2914855480 * b;
    const l3 = l * l * l;
    const m3 = m * m * m;
    const s3 = s * s * s;
    return [
      4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3,
      -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3,
      -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3,
    ];
  }

  function oklabToRgbGamutSafe(L, a, b) {
    let raw = oklabToLinearRgbRaw(L, a, b);
    if (raw[0] < 0 || raw[0] > 1 || raw[1] < 0 || raw[1] > 1 || raw[2] < 0 || raw[2] > 1) {
      let lo = 0.0;
      let hi = 1.0;
      for (let it = 0; it < 8; it += 1) {
        const mid = 0.5 * (lo + hi);
        const cand = oklabToLinearRgbRaw(L, a * mid, b * mid);
        if (cand[0] >= 0 && cand[0] <= 1 && cand[1] >= 0 && cand[1] <= 1 && cand[2] >= 0 && cand[2] <= 1) {
          lo = mid;
        } else {
          hi = mid;
        }
      }
      raw = oklabToLinearRgbRaw(L, a * lo, b * lo);
    }
    return [
      linearToSrgb(raw[0]),
      linearToSrgb(raw[1]),
      linearToSrgb(raw[2]),
    ];
  }

  function base64ToBytes(b64) {
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const clean = String(b64 || "").replace(/[^A-Za-z0-9+/=]/g, "");
    const out = [];
    for (let i = 0; i < clean.length; i += 4) {
      const c0 = alphabet.indexOf(clean[i]);
      const c1 = alphabet.indexOf(clean[i + 1]);
      const c2 = clean[i + 2] === "=" ? -1 : alphabet.indexOf(clean[i + 2]);
      const c3 = clean[i + 3] === "=" ? -1 : alphabet.indexOf(clean[i + 3]);
      if (c0 < 0 || c1 < 0) {
        break;
      }
      const n = (c0 << 18) | (c1 << 12) | ((c2 >= 0 ? c2 : 0) << 6) | (c3 >= 0 ? c3 : 0);
      out.push((n >>> 16) & 0xff);
      if (c2 >= 0) {
        out.push((n >>> 8) & 0xff);
      }
      if (c3 >= 0) {
        out.push(n & 0xff);
      }
    }
    return new Uint8Array(out);
  }

  function readU32BE(bytes, off) {
    return (
      ((bytes[off] << 24) >>> 0) +
      ((bytes[off + 1] << 16) >>> 0) +
      ((bytes[off + 2] << 8) >>> 0) +
      (bytes[off + 3] >>> 0)
    );
  }

  function decodeStoredPngDataUrl(dataUrl) {
    if (typeof dataUrl !== "string" || dataUrl.indexOf("data:image/png;base64,") !== 0) {
      return null;
    }
    const bytes = base64ToBytes(dataUrl.slice("data:image/png;base64,".length));
    if (bytes.length < 33 || bytes[0] !== 137 || bytes[1] !== 80 || bytes[2] !== 78 || bytes[3] !== 71) {
      return null;
    }
    let pos = 8;
    let width = 0;
    let height = 0;
    let colorType = 6;
    const idatParts = [];
    let totalIdat = 0;
    while (pos + 12 <= bytes.length) {
      const len = readU32BE(bytes, pos);
      const tag = String.fromCharCode(bytes[pos + 4], bytes[pos + 5], bytes[pos + 6], bytes[pos + 7]);
      const start = pos + 8;
      if (start + len > bytes.length) {
        break;
      }
      if (tag === "IHDR" && len >= 13) {
        width = readU32BE(bytes, start);
        height = readU32BE(bytes, start + 4);
        colorType = bytes[start + 9];
      } else if (tag === "IDAT") {
        idatParts.push(bytes.subarray(start, start + len));
        totalIdat += len;
      }
      pos += 12 + len;
    }
    if (width <= 0 || height <= 0 || totalIdat < 6 || (colorType !== 6 && colorType !== 2)) {
      return null;
    }
    const zbuf = new Uint8Array(totalIdat);
    let zoff = 0;
    for (let i = 0; i < idatParts.length; i += 1) {
      zbuf.set(idatParts[i], zoff);
      zoff += idatParts[i].length;
    }
    // Pure-JS stored-block DEFLATE reader (matches encodeRgbaToPngDataUrl output)
    const rawOut = [];
    let zp = 2;
    let decodedOk = true;
    while (zp < zbuf.length - 4) {
      const hdr = zbuf[zp++];
      const bfinal = hdr & 1;
      const btype = (hdr >>> 1) & 3;
      if (btype !== 0 || zp + 4 > zbuf.length) {
        decodedOk = false;
        break;
      }
      const blen = zbuf[zp] | (zbuf[zp + 1] << 8);
      zp += 4;
      if (zp + blen > zbuf.length) {
        decodedOk = false;
        break;
      }
      for (let i = 0; i < blen; i += 1) {
        rawOut.push(zbuf[zp + i]);
      }
      zp += blen;
      if (bfinal) {
        break;
      }
    }
    if (!decodedOk) {
      return null;
    }
    const bpp = colorType === 6 ? 4 : 3;
    const stride = width * bpp;
    if (rawOut.length < height * (stride + 1)) {
      return null;
    }
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let y = 0; y < height; y += 1) {
      const rowStart = y * (stride + 1) + 1;
      for (let x = 0; x < width; x += 1) {
        const src = rowStart + x * bpp;
        const dst = (y * width + x) * 4;
        rgba[dst] = rawOut[src];
        rgba[dst + 1] = rawOut[src + 1];
        rgba[dst + 2] = rawOut[src + 2];
        rgba[dst + 3] = bpp === 4 ? rawOut[src + 3] : 255;
      }
    }
    return { width: width, height: height, rgba: rgba };
  }

  function extractTextureRgba(tex) {
    if (!tex) {
      return null;
    }
    if (tex.ctx && typeof tex.ctx.getImageData === "function") {
      const w = Number(tex.width) || (tex.canvas ? Number(tex.canvas.width) : 0);
      const h = Number(tex.height) || (tex.canvas ? Number(tex.canvas.height) : 0);
      if (w > 0 && h > 0) {
        const imgData = tex.ctx.getImageData(0, 0, w, h);
        if (imgData && imgData.data) {
          return { width: w, height: h, rgba: new Uint8ClampedArray(imgData.data) };
        }
      }
    }
    if (typeof document !== "undefined" && typeof document.createElement === "function" && tex.img) {
      const w = Number(tex.width) || Number(tex.img.width) || 0;
      const h = Number(tex.height) || Number(tex.img.height) || 0;
      if (w > 0 && h > 0) {
        const cv = document.createElement("canvas");
        cv.width = w;
        cv.height = h;
        const ctx = cv.getContext("2d");
        if (ctx && typeof ctx.drawImage === "function" && typeof ctx.getImageData === "function") {
          ctx.drawImage(tex.img, 0, 0, w, h);
          const imgData = ctx.getImageData(0, 0, w, h);
          if (imgData && imgData.data) {
            return { width: w, height: h, rgba: new Uint8ClampedArray(imgData.data) };
          }
        }
      }
    }
    if (typeof tex.source === "string") {
      return decodeStoredPngDataUrl(tex.source);
    }
    return null;
  }

  function applyRgbaToTexture(tex, rgba, width, height) {
    if (tex.ctx && typeof tex.ctx.createImageData === "function" && typeof tex.ctx.putImageData === "function") {
      const imgData = tex.ctx.createImageData(width, height);
      if (imgData && imgData.data && imgData.data.set) {
        imgData.data.set(rgba);
      } else if (imgData && imgData.data) {
        for (let i = 0; i < rgba.length; i += 1) {
          imgData.data[i] = rgba[i];
        }
      }
      tex.ctx.putImageData(imgData, 0, 0);
      if (typeof tex.updateChangesAfterEdit === "function") {
        tex.updateChangesAfterEdit();
      }
    }
    const dataUrl = renderAlphaCutoutDataUrl(rgba, width, height);
    if (typeof tex.fromDataURL === "function") {
      tex.fromDataURL(dataUrl);
    } else {
      tex.source = dataUrl;
    }
    tex.width = width;
    tex.height = height;
  }

  function oklchSwapRgbaBuffer(rgba, targetHueDeg, chromaScale, neutralThresh, preserveDarkOutlines) {
    const out = new Uint8ClampedArray(rgba);
    let sinSum = 0.0;
    let cosSum = 0.0;
    let chromCount = 0;

    for (let i = 0; i < rgba.length; i += 4) {
      if (rgba[i + 3] < 24) {
        continue;
      }
      const lab = rgbToOklab([rgba[i], rgba[i + 1], rgba[i + 2]]);
      const C = Math.sqrt(lab[1] * lab[1] + lab[2] * lab[2]);
      if (C >= neutralThresh && lab[0] >= 0.16) {
        const H = Math.atan2(lab[2], lab[1]);
        const w = C * C;
        sinSum += w * Math.sin(H);
        cosSum += w * Math.cos(H);
        chromCount += 1;
      }
    }
    const domHueRad = chromCount > 0 ? Math.atan2(sinSum, cosSum) : 0.0;
    const deltaRad = targetHueDeg * DEG_TO_RAD - domHueRad;

    let shiftedPixels = 0;
    let preservedNeutral = 0;
    const loC = neutralThresh * 0.7;
    const spanC = Math.max(0.01, neutralThresh * 0.8);

    for (let i = 0; i < rgba.length; i += 4) {
      if (rgba[i + 3] < 24) {
        continue;
      }
      const lab = rgbToOklab([rgba[i], rgba[i + 1], rgba[i + 2]]);
      const L = lab[0];
      const a = lab[1];
      const b = lab[2];
      const C = Math.sqrt(a * a + b * b);

      let w = clamp((C - loC) / spanC, 0.0, 1.0);
      if (preserveDarkOutlines && L < 0.24) {
        w *= clamp((L - 0.12) / 0.12, 0.0, 1.0);
      }
      if (w < 0.02) {
        preservedNeutral += 1;
        continue;
      }
      const H = Math.atan2(b, a) + deltaRad;
      const cNew = clamp(C * chromaScale, 0.0, 0.34);
      const aNew = a * (1.0 - w) + (cNew * Math.cos(H)) * w;
      const bNew = b * (1.0 - w) + (cNew * Math.sin(H)) * w;
      const rgb = oklabToRgbGamutSafe(L, aNew, bNew);
      out[i] = rgb[0];
      out[i + 1] = rgb[1];
      out[i + 2] = rgb[2];
      shiftedPixels += 1;
    }
    return { rgba: out, shiftedPixels: shiftedPixels, preservedNeutral: preservedNeutral };
  }

  function runOklchPaletteSwapDialog() {
    const themeOptions = {};
    const tKeys = Object.keys(CHROMA_SWAP_THEMES);
    for (let i = 0; i < tKeys.length; i += 1) {
      themeOptions[tKeys[i]] = CHROMA_SWAP_THEMES[tKeys[i]].label;
    }

    const dialog = new Dialog({
      id: "omni_oklch_palette_swap_dialog",
      title: "OmniStudio: Oklch Chroma Palette Swap",
      form: {
        theme: {
          label: "Target Chroma Elemental Theme",
          type: "select",
          options: themeOptions,
          value: "crimson_flame",
        },
        neutral_threshold: {
          label: "Neutral Preservation Chroma Threshold (0.01-0.12)",
          type: "number",
          value: 0.032,
          min: 0.01,
          max: 0.12,
          step: 0.004,
        },
        chroma_boost: {
          label: "Chroma Scale Multiplier (0.6-1.4)",
          type: "number",
          value: 1.0,
          min: 0.6,
          max: 1.4,
          step: 0.05,
        },
        preserve_dark_outlines: {
          label: "Preserve Dark Crevice & Outline Stops (L < 0.24)",
          type: "checkbox",
          value: true,
        },
        all_textures: {
          label: "Apply to All Project Textures",
          type: "checkbox",
          value: false,
        },
      },
      onConfirm: function (formData) {
        const themeKey = String(formData.theme || "crimson_flame");
        const theme = CHROMA_SWAP_THEMES[themeKey] || CHROMA_SWAP_THEMES.crimson_flame;
        const neutralThresh = clamp(Number(formData.neutral_threshold) || 0.032, 0.01, 0.12);
        const chromaBoost = clamp(Number(formData.chroma_boost) || 1.0, 0.6, 1.4);
        const preserveDark = Boolean(formData.preserve_dark_outlines);
        const applyAll = Boolean(formData.all_textures);

        const texAll = (typeof Texture !== "undefined" && Array.isArray(Texture.all)) ? Texture.all : [];
        let targets = [];
        if (applyAll) {
          targets = texAll.slice();
        } else if (typeof Texture !== "undefined" && Texture.selected) {
          targets = [Texture.selected];
        } else if (texAll.length > 0) {
          targets = [texAll[0]];
        }

        if (targets.length === 0) {
          Blockbench.showQuickMessage("No active texture found for Oklch palette swap.", 2500);
          return;
        }

        Undo.initEdit({ textures: targets, bitmap: true });
        let swappedTextures = 0;
        let totalShifted = 0;
        let totalNeutrals = 0;
        for (let i = 0; i < targets.length; i += 1) {
          const tex = targets[i];
          const extracted = extractTextureRgba(tex);
          if (!extracted) {
            continue;
          }
          const res = oklchSwapRgbaBuffer(
            extracted.rgba,
            theme.targetHueDeg,
            theme.chromaScale * chromaBoost,
            neutralThresh,
            preserveDark
          );
          applyRgbaToTexture(tex, res.rgba, extracted.width, extracted.height);
          swappedTextures += 1;
          totalShifted += res.shiftedPixels;
          totalNeutrals += res.preservedNeutral;
        }
        Undo.finishEdit("Oklch palette swap (" + themeKey + ")");
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({ textures: targets });
        }
        Blockbench.showQuickMessage(
          "Oklch swap (" + theme.label + "): " + swappedTextures + " texture(s), " +
            totalShifted + " chromatic px shifted, " + totalNeutrals + " neutral px preserved.",
          3500
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function makeSolidColorRgba(rgb, width, height) {
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let i = 0; i < rgba.length; i += 4) {
      rgba[i] = rgb[0];
      rgba[i + 1] = rgb[1];
      rgba[i + 2] = rgb[2];
      rgba[i + 3] = 255;
    }
    return rgba;
  }

  function findOrCreateOutlineGroup(groupName, parentGroup) {
    const groups = Array.isArray(Group.all) ? Group.all : [];
    for (let i = 0; i < groups.length; i += 1) {
      if (groups[i] && groups[i].name === groupName) {
        return { group: groups[i], created: false };
      }
    }
    const grp = new Group({
      name: groupName,
      origin: (parentGroup && Array.isArray(parentGroup.origin)) ? parentGroup.origin.slice() : [0, 0, 0],
      rotation: [0, 0, 0],
      children: [],
    });
    if (!grp.uuid) {
      grp.uuid = "grp-outline-" + groups.length;
    }
    if (typeof grp.init === "function") {
      grp.init();
    } else if (Array.isArray(Group.all) && Group.all.indexOf(grp) === -1) {
      Group.all.push(grp);
    }
    if (typeof grp.addTo === "function") {
      if (parentGroup) {
        grp.addTo(parentGroup);
      } else {
        grp.addTo();
      }
    } else if (parentGroup && Array.isArray(parentGroup.children)) {
      parentGroup.children.push(grp);
      grp.parent = parentGroup;
    } else {
      grp.parent = "root";
    }
    return { group: grp, created: true };
  }

  function runInvertedHullOutlineDialog() {
    const tintOptions = {};
    const pKeys = Object.keys(OUTLINE_TINT_PALETTES);
    for (let i = 0; i < pKeys.length; i += 1) {
      tintOptions[pKeys[i]] = OUTLINE_TINT_PALETTES[pKeys[i]].label;
    }

    const dialog = new Dialog({
      id: "omni_inverted_hull_outline_dialog",
      title: "OmniStudio: Inverted-Hull Cel Outline Generator",
      form: {
        thickness: {
          label: "Outline Shell Thickness (0.15-0.60 voxels)",
          type: "number",
          value: 0.25,
          min: 0.15,
          max: 0.60,
          step: 0.05,
        },
        tint_palette: {
          label: "Dark Chromatic Oklch Tint (Never #000000)",
          type: "select",
          options: tintOptions,
          value: "indigo_ink",
        },
        target_scope: {
          label: "Target Geometry Scope",
          type: "select",
          options: {
            selected_cubes: "Selected Cubes",
            selected_group: "Selected Group Cubes",
            all_visible: "All Visible Structural Cubes",
          },
          value: "selected_cubes",
        },
        group_name: {
          label: "Outline Shell Group Name",
          type: "text",
          value: "outline_shell",
        },
      },
      onConfirm: function (formData) {
        const thickness = clamp(Number(formData.thickness) || 0.25, 0.15, 0.60);
        const tintKey = String(formData.tint_palette || "indigo_ink");
        const tint = OUTLINE_TINT_PALETTES[tintKey] || OUTLINE_TINT_PALETTES.indigo_ink;
        const scope = String(formData.target_scope || "selected_cubes");
        const groupName = String(formData.group_name || "outline_shell").trim() || "outline_shell";

        let rawTargets = [];
        if (scope === "selected_cubes") {
          rawTargets = Array.isArray(Cube.selected) && Cube.selected.length > 0
            ? Cube.selected.slice()
            : (Array.isArray(Cube.all) ? Cube.all.slice() : []);
        } else if (scope === "selected_group" && Group.selected && Array.isArray(Group.selected.children)) {
          const stack = Group.selected.children.slice();
          while (stack.length > 0) {
            const node = stack.pop();
            if (!node) {
              continue;
            }
            if (Array.isArray(node.from) && Array.isArray(node.to)) {
              rawTargets.push(node);
            } else if (Array.isArray(node.children)) {
              for (let k = 0; k < node.children.length; k += 1) {
                stack.push(node.children[k]);
              }
            }
          }
        } else {
          rawTargets = Array.isArray(Cube.all) ? Cube.all.slice() : [];
        }

        const targets = [];
        for (let i = 0; i < rawTargets.length; i += 1) {
          const c = rawTargets[i];
          if (!c || c.visibility === false || !Array.isArray(c.from) || !Array.isArray(c.to)) {
            continue;
          }
          const cname = String(c.name || "").toLowerCase();
          if (cname.indexOf("_outline") !== -1 || cname.indexOf("hitbox") !== -1 || cname.indexOf("ob_") === 0) {
            continue;
          }
          targets.push(c);
        }

        if (targets.length === 0) {
          Blockbench.showQuickMessage("No eligible cubes found for inverted-hull outline.", 2500);
          return;
        }

        const parentGroup = (scope === "selected_group" && Group.selected) ? Group.selected : null;
        const createdElements = [];
        const createdTextures = [];
        const createdGroups = [];

        Undo.initEdit({ elements: createdElements, groups: createdGroups, textures: createdTextures, outliner: true });

        const grpRes = findOrCreateOutlineGroup(groupName, parentGroup);
        const outlineGroup = grpRes.group;
        if (grpRes.created) {
          createdGroups.push(outlineGroup);
        }

        let texRef = 0;
        if (typeof Texture !== "undefined") {
          const texW = 16;
          const texH = 16;
          const rgba = makeSolidColorRgba(tint.rgb, texW, texH);
          const dataUrl = renderAlphaCutoutDataUrl(rgba, texW, texH);
          const tex = new Texture({
            name: "omni_outline_" + tintKey + ".png",
            mode: "bitmap",
            keep_size: true,
          });
          if (typeof tex.fromDataURL === "function") {
            tex.fromDataURL(dataUrl);
          } else {
            tex.source = dataUrl;
          }
          if (typeof tex.add === "function") {
            tex.add(false);
          }
          tex.width = texW;
          tex.height = texH;
          createdTextures.push(tex);
          texRef = (tex.uuid !== undefined && tex.uuid !== null)
            ? tex.uuid
            : ((tex.id !== undefined && tex.id !== null) ? tex.id : 0);
        }

        for (let i = 0; i < targets.length; i += 1) {
          const src = targets[i];
          const loX = Math.min(Number(src.from[0]), Number(src.to[0]));
          const hiX = Math.max(Number(src.from[0]), Number(src.to[0]));
          const loY = Math.min(Number(src.from[1]), Number(src.to[1]));
          const hiY = Math.max(Number(src.from[1]), Number(src.to[1]));
          const loZ = Math.min(Number(src.from[2]), Number(src.to[2]));
          const hiZ = Math.max(Number(src.from[2]), Number(src.to[2]));

          // Negative-scale inverted hull: from > to reverses face winding for cel outline
          const invFrom = [round4(hiX + thickness), round4(hiY + thickness), round4(hiZ + thickness)];
          const invTo = [round4(loX - thickness), round4(loY - thickness), round4(loZ - thickness)];
          const invFaces = {};
          for (let f = 0; f < FACE_KEYS.length; f += 1) {
            invFaces[FACE_KEYS[f]] = { uv: [4, 0, 0, 4], texture: texRef };
          }
          const shell = new Cube({
            name: String(src.name || "cube") + "_outline",
            from: invFrom,
            to: invTo,
            origin: Array.isArray(src.origin) ? src.origin.slice() : [0, 0, 0],
            rotation: Array.isArray(src.rotation) ? src.rotation.slice() : [0, 0, 0],
            inflate: Number(src.inflate) || 0.0,
            box_uv: false,
            autouv: 0,
            faces: invFaces,
          });
          shell.box_uv = false;
          shell.autouv = 0;
          shell.faces = invFaces;
          attachCubeToParent(shell, outlineGroup);
          createdElements.push(shell);
        }

        Undo.finishEdit("Create inverted-hull cel outline");
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({ elements: createdElements, element_aspects: { geometry: true, uv: true, faces: true } });
        }
        if (typeof updateSelection === "function") {
          updateSelection();
        }
        Blockbench.showQuickMessage(
          "Created " + createdElements.length + " inverted-hull outline cube(s) in '" +
            groupName + "' (thickness=" + thickness + "v, tint=" + tint.label + ").",
          3500
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  function stripMegBonePrefix(name) {
    const raw = String(name || "bone").trim();
    const low = raw.toLowerCase();
    for (let i = 0; i < MEG_BONE_PREFIXES.length; i += 1) {
      const pfx = MEG_BONE_PREFIXES[i];
      if (low.indexOf(pfx) === 0 && raw.length > pfx.length) {
        return raw.slice(pfx.length);
      }
    }
    return raw;
  }

  function writeChannelKeyframe(animator, channel, timeSec, vx, vy, vz, interpolation) {
    animator.addKeyframe({
      channel: channel,
      time: round4(timeSec),
      interpolation: interpolation || "catmullrom",
      data_points: [
        {
          x: typeof vx === "string" ? vx : String(round4(vx)),
          y: typeof vy === "string" ? vy : String(round4(vy)),
          z: typeof vz === "string" ? vz : String(round4(vz)),
        },
      ],
    });
  }

  function runCurveBakerAndMegTaggerDialog() {
    const groupOptions = buildGroupOptions();
    const uuids = Object.keys(groupOptions);
    if (uuids.length === 0) {
      Blockbench.showQuickMessage("Project has no bone groups to tag or bake.", 2500);
      return;
    }
    const defaultGroup = (Group.selected && Group.selected.uuid) ? Group.selected.uuid : uuids[0];

    const dialog = new Dialog({
      id: "omni_curve_baker_meg_dialog",
      title: "OmniStudio: Curve Baker & ModelEngine v4 Tagger",
      form: {
        target_group: {
          label: "Target Bone Group",
          type: "select",
          options: groupOptions,
          value: defaultGroup,
        },
        meg_tag: {
          label: "ModelEngine v4 Bone Behavior Tag",
          type: "select",
          options: {
            keep: "Keep Current Name (No Tag Change)",
            h_: "h_ (Head Tracking Bone)",
            hi_: "hi_ (Inherited Head Bone)",
            p_: "p_ (Passenger Mount Seat)",
            ob_: "ob_ (Oriented Sub-Hitbox)",
            seg_: "seg_ (Segmented Tail / Body Chain)",
            b_: "b_ (Bone Behavior / Hitbox Marker)",
            strip: "Strip Existing ModelEngine Prefix",
          },
          value: "keep",
        },
        curve_mode: {
          label: "Animation Curve Baker Mode",
          type: "select",
          options: {
            damped_spring: "Molang Damped-Spring Decay (Landing / Recoil)",
            hitstop_combat: "4-Stage Combat Hitstop (3-Frame Hold + Overshoot)",
            none: "Tag Bone Only (No Keyframe Bake)",
          },
          value: "damped_spring",
        },
        channel: {
          label: "Target Animation Channel",
          type: "select",
          options: {
            rotation: "Rotation (deg)",
            position: "Position (voxels)",
            scale: "Scale (factor)",
          },
          value: "rotation",
        },
        axis: {
          label: "Primary Curve Axis",
          type: "select",
          options: {
            x: "X Axis",
            y: "Y Axis",
            z: "Z Axis",
          },
          value: "x",
        },
        peak_amp: {
          label: "Peak Amplitude (deg or units)",
          type: "number",
          value: 32.0,
          min: -180.0,
          max: 180.0,
          step: 1.0,
        },
        decay_rate: {
          label: "Damped Spring Decay Rate (k)",
          type: "number",
          value: 4.5,
          min: 0.5,
          max: 12.0,
          step: 0.25,
        },
        osc_freq: {
          label: "Spring Oscillation Cycles",
          type: "number",
          value: 2.5,
          min: 0.5,
          max: 6.0,
          step: 0.25,
        },
        hitstop_frames: {
          label: "Combat Hitstop Hold Frames (at 24 FPS)",
          type: "number",
          value: 3,
          min: 1,
          max: 6,
          step: 1,
        },
        samples: {
          label: "Baked Sample Count",
          type: "number",
          value: 16,
          min: 8,
          max: 48,
          step: 1,
        },
        emit_molang: {
          label: "Emit Native Molang Expression (Damped Spring Only)",
          type: "checkbox",
          value: false,
        },
      },
      onConfirm: function (formData) {
        const grp = findGroupByUuid(formData.target_group) || Group.selected;
        if (!grp) {
          Blockbench.showQuickMessage("Selected target bone group no longer exists.", 2500);
          return;
        }
        const megTag = String(formData.meg_tag || "keep");
        const curveMode = String(formData.curve_mode || "damped_spring");
        const channel = String(formData.channel || "rotation");
        const axis = String(formData.axis || "x");
        const peakAmp = clamp(Number(formData.peak_amp) || 32.0, -180.0, 180.0);
        const decayRate = clamp(Number(formData.decay_rate) || 4.5, 0.5, 12.0);
        const oscFreq = clamp(Number(formData.osc_freq) || 2.5, 0.5, 6.0);
        const hitstopFrames = Math.max(1, Math.min(6, Math.round(Number(formData.hitstop_frames) || 3)));
        const samples = Math.max(8, Math.min(48, Math.round(Number(formData.samples) || 16)));
        const emitMolang = Boolean(formData.emit_molang);

        const anim = (typeof Animation !== "undefined" && Animation.selected) ? Animation.selected : null;
        if (curveMode !== "none" && !anim) {
          Blockbench.showQuickMessage("Select an active animation to bake curves, or choose Tag Bone Only.", 2500);
          return;
        }

        const undoSpec = { groups: [grp] };
        if (anim && curveMode !== "none") {
          undoSpec.animations = [anim];
        }
        Undo.initEdit(undoSpec);

        const oldName = String(grp.name || "bone");
        let newName = oldName;
        if (megTag === "strip") {
          newName = stripMegBonePrefix(oldName);
        } else if (megTag !== "keep") {
          newName = megTag + stripMegBonePrefix(oldName);
        }
        grp.name = newName;

        let writtenKfs = 0;
        const baseVal = channel === "scale" ? 1.0 : 0.0;

        if (curveMode !== "none" && anim) {
          const animator = anim.getBoneAnimator(grp);
          const animLen = Math.max(0.4, Number(anim.length) || 1.6);
          if (animator) {
            clearChannelKeyframes(animator, channel);
            if (curveMode === "damped_spring") {
              if (emitMolang) {
                const degPerSec = round4((oscFreq * 360.0) / animLen);
                const expr =
                  (baseVal !== 0.0 ? String(baseVal) + " + " : "") +
                  "math.exp(-q.anim_time * " + round4(decayRate) +
                  ") * math.sin(q.anim_time * " + degPerSec + ") * " + round4(peakAmp);
                const vx = axis === "x" ? expr : baseVal;
                const vy = axis === "y" ? expr : baseVal;
                const vz = axis === "z" ? expr : baseVal;
                writeChannelKeyframe(animator, channel, 0.0, vx, vy, vz, "linear");
                writeChannelKeyframe(animator, channel, animLen, baseVal, baseVal, baseVal, "linear");
                writtenKfs = 2;
              } else {
                for (let i = 0; i <= samples; i += 1) {
                  const u = i / samples;
                  const t = u * animLen;
                  const val = (i === samples)
                    ? baseVal
                    : baseVal + peakAmp * Math.exp(-decayRate * u) * Math.sin(2.0 * Math.PI * oscFreq * u);
                  const vx = axis === "x" ? val : baseVal;
                  const vy = axis === "y" ? val : baseVal;
                  const vz = axis === "z" ? val : baseVal;
                  writeChannelKeyframe(animator, channel, t, vx, vy, vz, "catmullrom");
                  writtenKfs += 1;
                }
              }
            } else if (curveMode === "hitstop_combat") {
              const dtFrame = 1.0 / 24.0;
              const tAntic = animLen * 0.22;
              const tImpact = animLen * 0.36;
              const tHoldEnd = Math.min(animLen * 0.62, tImpact + hitstopFrames * dtFrame);
              const tOvershoot = Math.min(animLen * 0.78, tHoldEnd + 2.5 * dtFrame);
              const tSettle = animLen * 0.90;
              const pts = [
                { t: 0.0, v: baseVal, interp: "catmullrom" },
                { t: tAntic, v: baseVal - peakAmp * 0.35, interp: "catmullrom" },
                { t: tImpact, v: baseVal + peakAmp, interp: "linear" },
                { t: tHoldEnd, v: baseVal + peakAmp, interp: "linear" },
                { t: tOvershoot, v: baseVal + peakAmp * 1.14, interp: "catmullrom" },
                { t: tSettle, v: baseVal - peakAmp * 0.06, interp: "catmullrom" },
                { t: animLen, v: baseVal, interp: "catmullrom" },
              ];
              for (let i = 0; i < pts.length; i += 1) {
                const pt = pts[i];
                const vx = axis === "x" ? pt.v : baseVal;
                const vy = axis === "y" ? pt.v : baseVal;
                const vz = axis === "z" ? pt.v : baseVal;
                writeChannelKeyframe(animator, channel, pt.t, vx, vy, vz, pt.interp);
                writtenKfs += 1;
              }
            }
          }
        }

        Undo.finishEdit("Apply ModelEngine tag and bake curve");
        if (typeof Animator !== "undefined" && typeof Animator.preview === "function") {
          Animator.preview();
        }
        if (typeof updateSelection === "function") {
          updateSelection();
        }
        Blockbench.showQuickMessage(
          "Bone '" + oldName + "' -> '" + newName + "' | curve=" + curveMode +
            " (" + writtenKfs + " keyframe(s)).",
          3500
        );
      },
    });
    activeDialogs.push(dialog);
    dialog.show();
  }

  const WELD_VFX_PREFIXES = ["vfx_", "sparkle_", "orb_", "halo_", "ofuda_"];

  function isVfxOrHitboxName(rawName) {
    const low = String(rawName || "").trim().toLowerCase();
    if (!low) {
      return false;
    }
    if (low.indexOf("hitbox") !== -1) {
      return true;
    }
    for (let i = 0; i < WELD_VFX_PREFIXES.length; i += 1) {
      const pfx = WELD_VFX_PREFIXES[i];
      if (low.indexOf(pfx) === 0 || low.indexOf("_" + pfx) !== -1) {
        return true;
      }
    }
    return false;
  }

  function isNodeInVfxChain(node) {
    let cur = node;
    let guard = 0;
    while (cur && cur !== "root" && typeof cur === "object" && guard < 64) {
      if (isVfxOrHitboxName(cur.name)) {
        return true;
      }
      cur = cur.parent;
      guard += 1;
    }
    return false;
  }

  function isStructuralWeldCube(cube, skipVfx) {
    if (!cube || cube.visibility === false || !Array.isArray(cube.from) || !Array.isArray(cube.to)) {
      return false;
    }
    const cname = String(cube.name || "").toLowerCase();
    if (cname.indexOf("_outline") !== -1) {
      return false;
    }
    const fx = Number(cube.from[0]);
    const fy = Number(cube.from[1]);
    const fz = Number(cube.from[2]);
    const tx = Number(cube.to[0]);
    const ty = Number(cube.to[1]);
    const tz = Number(cube.to[2]);
    if (fx > tx && fy > ty && fz > tz) {
      return false;
    }
    if (Math.abs(tx - fx) < 1e-6 && Math.abs(ty - fy) < 1e-6 && Math.abs(tz - fz) < 1e-6) {
      return false;
    }
    if (skipVfx && (isVfxOrHitboxName(cube.name) || isNodeInVfxChain(cube.parent))) {
      return false;
    }
    return true;
  }

  function getNodeHierarchyDepth(node) {
    let depth = 0;
    let cur = node ? node.parent : null;
    while (cur && cur !== "root" && typeof cur === "object" && depth < 64) {
      depth += 1;
      cur = cur.parent;
    }
    return depth;
  }

  function hasAnyRotationInChain(cube) {
    if (Array.isArray(cube.rotation) &&
        (Math.abs(Number(cube.rotation[0]) || 0) > 1e-4 ||
         Math.abs(Number(cube.rotation[1]) || 0) > 1e-4 ||
         Math.abs(Number(cube.rotation[2]) || 0) > 1e-4)) {
      return true;
    }
    let cur = cube.parent;
    let guard = 0;
    while (cur && cur !== "root" && typeof cur === "object" && guard < 64) {
      if (Array.isArray(cur.rotation) &&
          (Math.abs(Number(cur.rotation[0]) || 0) > 1e-4 ||
           Math.abs(Number(cur.rotation[1]) || 0) > 1e-4 ||
           Math.abs(Number(cur.rotation[2]) || 0) > 1e-4)) {
        return true;
      }
      cur = cur.parent;
      guard += 1;
    }
    return false;
  }

  function computeAabbVolume(aabbMin, aabbMax) {
    const dx = Math.max(0.0, aabbMax[0] - aabbMin[0]);
    const dy = Math.max(0.0, aabbMax[1] - aabbMin[1]);
    const dz = Math.max(0.0, aabbMax[2] - aabbMin[2]);
    return dx * dy * dz;
  }

  function computeAabbAirGap(a, b) {
    const gaps = [0.0, 0.0, 0.0];
    const dirs = [0, 0, 0];
    for (let k = 0; k < 3; k += 1) {
      if (b.aabbMin[k] > a.aabbMax[k]) {
        gaps[k] = b.aabbMin[k] - a.aabbMax[k];
        dirs[k] = 1;
      } else if (a.aabbMin[k] > b.aabbMax[k]) {
        gaps[k] = a.aabbMin[k] - b.aabbMax[k];
        dirs[k] = -1;
      }
    }
    const dist = Math.sqrt(gaps[0] * gaps[0] + gaps[1] * gaps[1] + gaps[2] * gaps[2]);
    return { dist: dist, gaps: gaps, dirs: dirs };
  }

  function refreshWeldEntryObb(entry) {
    const obb = computeCubeWorldObb(entry.cube);
    entry.center = obb.center;
    entry.axes = obb.axes;
    entry.half = obb.half;
    entry.aabbMin = obb.aabbMin;
    entry.aabbMax = obb.aabbMax;
    entry.volume = computeAabbVolume(obb.aabbMin, obb.aabbMax);
  }

  function collectGroupStructuralEntries(group, entryByCube, directOnly) {
    const out = [];
    if (!group || !Array.isArray(group.children)) {
      return out;
    }
    const stack = group.children.slice();
    while (stack.length > 0) {
      const node = stack.pop();
      if (!node) {
        continue;
      }
      if (entryByCube.has(node)) {
        out.push(entryByCube.get(node));
      } else if (!directOnly && Array.isArray(node.children)) {
        for (let i = 0; i < node.children.length; i += 1) {
          stack.push(node.children[i]);
        }
      }
    }
    return out;
  }

  function computeEntriesUnionAabb(entries) {
    if (!entries || entries.length === 0) {
      return null;
    }
    const minV = [Infinity, Infinity, Infinity];
    const maxV = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < entries.length; i += 1) {
      const e = entries[i];
      for (let k = 0; k < 3; k += 1) {
        if (e.aabbMin[k] < minV[k]) {
          minV[k] = e.aabbMin[k];
        }
        if (e.aabbMax[k] > maxV[k]) {
          maxV[k] = e.aabbMax[k];
        }
      }
    }
    return { min: minV, max: maxV };
  }

  function computeSocketOverlapRegion(parentEntries, childEntries) {
    let overlapCount = 0;
    let weightSum = 0.0;
    const weightedCenter = [0.0, 0.0, 0.0];
    const unionMin = [Infinity, Infinity, Infinity];
    const unionMax = [-Infinity, -Infinity, -Infinity];

    for (let i = 0; i < parentEntries.length; i += 1) {
      const p = parentEntries[i];
      for (let j = 0; j < childEntries.length; j += 1) {
        const c = childEntries[j];
        const ovMin = [
          Math.max(p.aabbMin[0], c.aabbMin[0]),
          Math.max(p.aabbMin[1], c.aabbMin[1]),
          Math.max(p.aabbMin[2], c.aabbMin[2]),
        ];
        const ovMax = [
          Math.min(p.aabbMax[0], c.aabbMax[0]),
          Math.min(p.aabbMax[1], c.aabbMax[1]),
          Math.min(p.aabbMax[2], c.aabbMax[2]),
        ];
        if (ovMax[0] >= ovMin[0] - 1e-4 &&
            ovMax[1] >= ovMin[1] - 1e-4 &&
            ovMax[2] >= ovMin[2] - 1e-4) {
          const dx = Math.max(0.0, ovMax[0] - ovMin[0]);
          const dy = Math.max(0.0, ovMax[1] - ovMin[1]);
          const dz = Math.max(0.0, ovMax[2] - ovMin[2]);
          const w = Math.max(1e-4, dx * dy * dz);
          for (let k = 0; k < 3; k += 1) {
            const lo = Math.min(ovMin[k], ovMax[k]);
            const hi = Math.max(ovMin[k], ovMax[k]);
            weightedCenter[k] += ((lo + hi) * 0.5) * w;
            if (lo < unionMin[k]) {
              unionMin[k] = lo;
            }
            if (hi > unionMax[k]) {
              unionMax[k] = hi;
            }
          }
          weightSum += w;
          overlapCount += 1;
        }
      }
    }

    if (overlapCount > 0 && weightSum > 0.0) {
      return {
        centroid: [
          weightedCenter[0] / weightSum,
          weightedCenter[1] / weightSum,
          weightedCenter[2] / weightSum,
        ],
        min: unionMin,
        max: unionMax,
      };
    }

    const pBox = computeEntriesUnionAabb(parentEntries);
    const cBox = computeEntriesUnionAabb(childEntries);
    if (!pBox || !cBox) {
      return null;
    }
    const mid = [0.0, 0.0, 0.0];
    for (let k = 0; k < 3; k += 1) {
      if (cBox.max[k] < pBox.min[k]) {
        mid[k] = (cBox.max[k] + pBox.min[k]) * 0.5;
      } else if (cBox.min[k] > pBox.max[k]) {
        mid[k] = (pBox.max[k] + cBox.min[k]) * 0.5;
      } else {
        mid[k] = (Math.max(pBox.min[k], cBox.min[k]) + Math.min(pBox.max[k], cBox.max[k])) * 0.5;
      }
    }
    return {
      centroid: mid,
      min: mid.slice(),
      max: mid.slice(),
    };
  }

  function runWeldAndFixPivotsDialog() {
    const dialog = new Dialog({
      id: "omni_weld_and_fix_pivots_dialog",
      title: "OmniStudio: Weld Floating Cubes & Snap Joint Pivots",
      form: {
        embed_depth: {
          label: "Neighbor Embed Depth (0.25-1.5 voxels)",
          type: "number",
          value: 0.55,
          min: 0.25,
          max: 1.5,
          step: 0.05,
        },
        anti_zfight_inset: {
          label: "Anti-Z-Fight Cross-Axis Inset (0.01-0.06 voxels)",
          type: "number",
          value: 0.03,
          min: 0.01,
          max: 0.06,
          step: 0.005,
        },
        snap_bone_pivots: {
          label: "Snap Dislocated Child Bone Pivots to Socket Centroids",
          type: "checkbox",
          value: true,
        },
        skip_vfx_bones: {
          label: "Skip VFX / Orb / Halo / Ofuda / Hitbox Bones",
          type: "checkbox",
          value: true,
        },
      },
      onConfirm: function (formData) {
        const embedDepth = clamp(Number(formData.embed_depth) || 0.55, 0.25, 1.5);
        const antiZfightInset = clamp(Number(formData.anti_zfight_inset) || 0.03, 0.01, 0.06);
        const snapBonePivots = formData.snap_bone_pivots !== false;
        const skipVfxBones = formData.skip_vfx_bones !== false;
        const gapThreshold = 0.04;

        const allCubes = Array.isArray(Cube.all) ? Cube.all.slice() : [];
        const entries = [];
        const entryByCube = new Map();
        const structuralCubes = [];

        for (let i = 0; i < allCubes.length; i += 1) {
          const cube = allCubes[i];
          if (!isStructuralWeldCube(cube, skipVfxBones)) {
            continue;
          }
          const obb = computeCubeWorldObb(cube);
          const entry = {
            cube: cube,
            order: i,
            depth: getNodeHierarchyDepth(cube),
            volume: computeAabbVolume(obb.aabbMin, obb.aabbMax),
            center: obb.center,
            axes: obb.axes,
            half: obb.half,
            aabbMin: obb.aabbMin,
            aabbMax: obb.aabbMax,
          };
          entries.push(entry);
          entryByCube.set(cube, entry);
          structuralCubes.push(cube);
        }

        if (entries.length < 2) {
          Blockbench.showQuickMessage("Need at least 2 structural cubes to weld or snap pivots.", 2500);
          return;
        }

        const allGroups = Array.isArray(Group.all) ? Group.all.slice() : [];
        const candidateGroups = [];
        for (let i = 0; i < allGroups.length; i += 1) {
          const grp = allGroups[i];
          if (!grp) {
            continue;
          }
          if (skipVfxBones && isNodeInVfxChain(grp)) {
            continue;
          }
          candidateGroups.push(grp);
        }

        // Process distal and smaller cubes first so floating limbs weld into parent anchors.
        const weldOrder = entries.slice().sort(function (a, b) {
          if (b.depth !== a.depth) {
            return b.depth - a.depth;
          }
          if (Math.abs(a.volume - b.volume) > 1e-4) {
            return a.volume - b.volume;
          }
          return a.order - b.order;
        });

        Undo.initEdit({ elements: structuralCubes, groups: candidateGroups });

        let weldedCount = 0;
        const modifiedCubes = [];

        for (let i = 0; i < weldOrder.length; i += 1) {
          const a = weldOrder[i];
          let bestNeighbor = null;
          let bestInfo = null;
          let bestCenterDist = Infinity;

          for (let j = 0; j < entries.length; j += 1) {
            const b = entries[j];
            if (b === a) {
              continue;
            }
            const info = computeAabbAirGap(a, b);
            const cDist = vecLen(vecSub(a.center, b.center));
            if (
              !bestInfo ||
              info.dist < bestInfo.dist - 1e-5 ||
              (Math.abs(info.dist - bestInfo.dist) <= 1e-5 && cDist < bestCenterDist)
            ) {
              bestNeighbor = b;
              bestInfo = info;
              bestCenterDist = cDist;
            }
          }

          if (!bestNeighbor || !bestInfo || bestInfo.dist <= gapThreshold) {
            continue;
          }

          const cube = a.cube;
          const inflate = Number(cube.inflate) || 0.0;
          const lo = [
            Math.min(Number(cube.from[0]), Number(cube.to[0])),
            Math.min(Number(cube.from[1]), Number(cube.to[1])),
            Math.min(Number(cube.from[2]), Number(cube.to[2])),
          ];
          const hi = [
            Math.max(Number(cube.from[0]), Number(cube.to[0])),
            Math.max(Number(cube.from[1]), Number(cube.to[1])),
            Math.max(Number(cube.from[2]), Number(cube.to[2])),
          ];

          if (!hasAnyRotationInChain(cube)) {
            for (let k = 0; k < 3; k += 1) {
              const bSpan = Math.max(0.0, bestNeighbor.aabbMax[k] - bestNeighbor.aabbMin[k]);
              const maxSafeEmbed = bSpan > antiZfightInset * 2.0 ? (bSpan - antiZfightInset) : (bSpan * 0.5);
              const effEmbed = Math.min(embedDepth, Math.max(0.05, maxSafeEmbed));
              if (bestInfo.dirs[k] === 1) {
                hi[k] = round4(bestNeighbor.aabbMin[k] + effEmbed - inflate);
              } else if (bestInfo.dirs[k] === -1) {
                lo[k] = round4(bestNeighbor.aabbMax[k] - effEmbed + inflate);
              } else if ((hi[k] - lo[k]) > antiZfightInset * 3.0) {
                lo[k] = round4(lo[k] + antiZfightInset);
                hi[k] = round4(hi[k] - antiZfightInset);
              }
            }
          } else {
            const pTarget = [
              clamp(a.center[0], bestNeighbor.aabbMin[0], bestNeighbor.aabbMax[0]),
              clamp(a.center[1], bestNeighbor.aabbMin[1], bestNeighbor.aabbMax[1]),
              clamp(a.center[2], bestNeighbor.aabbMin[2], bestNeighbor.aabbMax[2]),
            ];
            const deltaW = vecSub(pTarget, a.center);
            for (let k = 0; k < 3; k += 1) {
              const proj = vecDot(deltaW, a.axes[k]);
              const reqExt = Math.abs(proj) - a.half[k];
              if (reqExt > 0.01) {
                if (proj >= 0.0) {
                  hi[k] = round4(hi[k] + reqExt + embedDepth);
                } else {
                  lo[k] = round4(lo[k] - (reqExt + embedDepth));
                }
              } else if ((hi[k] - lo[k]) > antiZfightInset * 3.0) {
                lo[k] = round4(lo[k] + antiZfightInset);
                hi[k] = round4(hi[k] - antiZfightInset);
              }
            }
          }

          cube.from = [round4(lo[0]), round4(lo[1]), round4(lo[2])];
          cube.to = [round4(hi[0]), round4(hi[1]), round4(hi[2])];
          refreshWeldEntryObb(a);
          modifiedCubes.push(cube);
          weldedCount += 1;
        }

        let snappedCount = 0;
        if (snapBonePivots) {
          for (let i = 0; i < candidateGroups.length; i += 1) {
            const grp = candidateGroups[i];
            const parentGrp = (grp.parent && grp.parent !== "root" && typeof grp.parent === "object")
              ? grp.parent
              : null;
            if (!parentGrp) {
              continue;
            }
            if (skipVfxBones && isNodeInVfxChain(parentGrp)) {
              continue;
            }

            let childEntries = collectGroupStructuralEntries(grp, entryByCube, true);
            if (childEntries.length === 0) {
              childEntries = collectGroupStructuralEntries(grp, entryByCube, false);
            }
            let parentEntries = collectGroupStructuralEntries(parentGrp, entryByCube, true);
            if (parentEntries.length === 0) {
              let anc = parentGrp.parent;
              let guard = 0;
              while (anc && anc !== "root" && typeof anc === "object" && guard < 32 && parentEntries.length === 0) {
                if (!(skipVfxBones && isNodeInVfxChain(anc))) {
                  parentEntries = collectGroupStructuralEntries(anc, entryByCube, true);
                }
                anc = anc.parent;
                guard += 1;
              }
            }
            if (childEntries.length === 0 || parentEntries.length === 0) {
              continue;
            }

            const socket = computeSocketOverlapRegion(parentEntries, childEntries);
            if (!socket) {
              continue;
            }

            const curOrigin = Array.isArray(grp.origin)
              ? [Number(grp.origin[0]) || 0, Number(grp.origin[1]) || 0, Number(grp.origin[2]) || 0]
              : [0, 0, 0];

            let outSq = 0.0;
            for (let k = 0; k < 3; k += 1) {
              if (curOrigin[k] < socket.min[k]) {
                const d = socket.min[k] - curOrigin[k];
                outSq += d * d;
              } else if (curOrigin[k] > socket.max[k]) {
                const d = curOrigin[k] - socket.max[k];
                outSq += d * d;
              }
            }
            const outsideDist = Math.sqrt(outSq);
            const distToSocket = vecLen(vecSub(curOrigin, socket.centroid));
            const isZeroOrigin =
              Math.abs(curOrigin[0]) < 1e-4 &&
              Math.abs(curOrigin[1]) < 1e-4 &&
              Math.abs(curOrigin[2]) < 1e-4;

            if (outsideDist > 0.35 || (isZeroOrigin && distToSocket > 0.25) || distToSocket > 1.5) {
              grp.origin = [
                round4(socket.centroid[0]),
                round4(socket.centroid[1]),
                round4(socket.centroid[2]),
              ];
              snappedCount += 1;
            }
          }
        }

        Undo.finishEdit("Weld floating cubes and snap joint pivots");
        if (typeof Canvas !== "undefined" && typeof Canvas.updateView === "function") {
          Canvas.updateView({
            elements: modifiedCubes.length > 0 ? modifiedCubes : structuralCubes,
            element_aspects: { geometry: true },
          });
        }
        if (typeof updateSelection === "function") {
          updateSelection();
        }
        Blockbench.showQuickMessage(
          "Welded " + weldedCount + " cubes, snapped " + snappedCount + " pivots.",
          3500
        );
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
    registeredActions.push({ action: action, menuPath: menuPath });
    return action;
  }

  BBPlugin.register(PLUGIN_ID, {
    title: "OmniStudio Assistant",
    author: "OmniSMP Studio",
    icon: "view_in_ar",
    description:
      "11 clean-room technical artist tools: traveling wave, 2-bone IK foot-planting, UV bleed guard, OBB/Z-fight audit, preset importer, alpha-cutout planes, ball-and-socket joints, Oklch palette swap, inverted-hull cel outlines, curve baker / ModelEngine v4 bone tagger, and CSG cube welder / anatomical pivot snapper.",
    about:
      "Adds eleven clean-room technical artist tools to Blockbench Tools and Animation menus for Minecraft Java, Bedrock, ModelEngine v4, and GeckoLib rigs.",
    tags: ["Animation", "Modeling", "Minecraft: Java Edition", "Minecraft: Bedrock Edition", "Utility"],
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

      registerAction(
        {
          id: "omni_generate_alpha_cutout_plane",
          name: "OmniStudio: Generate RGBA Alpha-Cutout Plane",
          description: "Generate a 0.05v alpha-cutout feather, membrane, fur, blade, or cloth plane with Oklab-shaded RGBA texture.",
          icon: "layers",
          category: "tools",
          click: runAlphaCutoutPlaneDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_embed_ball_socket_joint",
          name: "OmniStudio: Embed Ball-and-Socket Hinge Joint",
          description: "Seat a child bone origin into its parent socket pivot with an octagonal socket cap and optional +0.18 inflate cuff collar.",
          icon: "hub",
          category: "tools",
          click: runEmbedBallSocketJointDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_oklch_palette_swap",
          name: "OmniStudio: Oklch Chroma Palette Swap",
          description: "Recolor active texture chroma families in Oklab/Oklch space while preserving lightness L and neutral stops.",
          icon: "palette",
          category: "tools",
          click: runOklchPaletteSwapDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_inverted_hull_outline",
          name: "OmniStudio: Inverted-Hull Cel Outline",
          description: "Generate negative-scale inverted-hull cel-outline shell cubes tinted in dark chromatic Oklch inside outline_shell.",
          icon: "border_outer",
          category: "tools",
          click: runInvertedHullOutlineDialog,
        },
        "tools"
      );

      registerAction(
        {
          id: "omni_curve_baker_and_meg_tagger",
          name: "OmniStudio: Curve Baker & ModelEngine v4 Tagger",
          description: "Apply ModelEngine v4 bone prefixes (h_, hi_, p_, ob_, seg_, b_) and bake Molang damped-spring or 3-frame hitstop combat curves.",
          icon: "auto_fix_high",
          category: "animation",
          click: runCurveBakerAndMegTaggerDialog,
        },
        "animation"
      );

      registerAction(
        {
          id: "omni_weld_and_fix_pivots",
          name: "OmniStudio: Weld Floating Cubes & Snap Joint Pivots",
          description: "Extend floating structural cubes into nearest neighbors with anti-zfight inset and snap dislocated child bone pivots into socket centroids.",
          icon: "build",
          category: "tools",
          click: runWeldAndFixPivotsDialog,
        },
        "tools"
      );
    },

    onunload: function () {
      while (registeredActions.length > 0) {
        const entry = registeredActions.pop();
        if (!entry) {
          continue;
        }
        const action = entry.action;
        if (typeof MenuBar !== "undefined" && typeof MenuBar.removeAction === "function" && action) {
          MenuBar.removeAction(entry.menuPath + "." + action.id);
        }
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

#!/usr/bin/env python3
"""Wave v7.7: 6 R8-Native Alpha-Cutout Feather/Membrane Organic Masterpieces.

Builds 6 commercial-grade 3D Minecraft/Blockbench masterpieces from scratch combining
all Wave v7.1-v7.7 structural, kinematic, alpha-cutout, and texel-density standards:
  - 0.0% floating structural cubes, >= 95% deeply CSG-welded, 0 coplanar z-fights
  - True 0.0v double-sided alpha-cutout detail planes (10%-25%+ of visible elements)
  - Exact Blockbench 4.10 FK animation signs (-rx, -ry, +rz; -px, +py, +pz)
  - R8 motion craft: 0% Molang, 100% 0.05s tick-snapped catmullrom, traveling-wave
    follow-through, 4-phase combat anticipation-strike-hitstop-recovery, root weight
  - Uniform texel density (TD_CV <= 0.10, UV_aniso_p90 <= 1.35)
  - Judge v7.1 human_calibrated_score >= 90.0 and R8 craft_score >= 82.0 across all 6

The 6 masterpieces:
  1. celestial_nine_tailed_empress_boss (bosses)
  2. stormwing_griffin_mount            (pets_mounts_cosmetics)
  3. astral_butterfly_blade_3d          (weapons)
  4. sakura_spirit_lantern_scene        (scenes_dioramas)
  5. phoenix_rebirth_supernova_kfx      (kill_effects)
  6. coral_leviathan_fishing_trophy     (furniture_crops_fishing)
"""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PIL import Image

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_anim_craft as oac
import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as obs
import omni_corpus as oc
import omni_model_judge as omj
import omni_plugin_ecosystem as ope
import omni_weapon_polish as owp


DEFAULT_STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v77_feathered_masters"
)

KfTrack = List[Tuple[str, float, Tuple[float, float, float], str]]
AnimTracks = Dict[str, KfTrack]


@dataclass(frozen=True)
class FeatheredMasterSpec:
    asset_id: str
    family: str
    title: str
    archetype: str
    action_clip: str
    idle_clip: str
    action_label: str
    style_school: str
    default_yaw: float
    default_pitch: float
    prompt_hints: str
    has_mc_json: bool = False
    has_anim_texture: bool = False
    meg_role: Optional[str] = "generic"
    strict_commercial: bool = True


FEATHERED_V77_SPECS: Dict[str, FeatheredMasterSpec] = {
    "celestial_nine_tailed_empress_boss": FeatheredMasterSpec(
        asset_id="celestial_nine_tailed_empress_boss",
        family="bosses",
        title="Celestial Nine-Tailed Empress Boss",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="orbital_spirit_lantern_fan_bloom",
        style_school="ornate_fantasy",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="ornate_fantasy celestial nine-tailed kitsune fox spirit empress shrine robes lanterns",
        meg_role="boss",
        strict_commercial=True,
    ),
    "stormwing_griffin_mount": FeatheredMasterSpec(
        asset_id="stormwing_griffin_mount",
        family="pets_mounts_cosmetics",
        title="Stormwing Griffin Mount",
        archetype="quadruped_mount",
        action_clip="attack",
        idle_clip="idle",
        action_label="diving_talon_swoop_wing_gust_roar",
        style_school="cinematic_boss",
        default_yaw=36.0,
        default_pitch=15.0,
        prompt_hints="cinematic_boss stormwing griffin golden eagle snow lion feathered mount saddle",
        meg_role="pet_mount",
        strict_commercial=True,
    ),
    "astral_butterfly_blade_3d": FeatheredMasterSpec(
        asset_id="astral_butterfly_blade_3d",
        family="weapons",
        title="Astral Butterfly Blade 3D",
        archetype="weapon_3d",
        action_clip="slash_glint_showcase",
        idle_clip="idle_gleam",
        action_label="starlight_butterfly_cleave",
        style_school="ornate_fantasy",
        default_yaw=26.0,
        default_pitch=10.0,
        prompt_hints="ornate_fantasy astral butterfly sapphire gold fantasy longsword blade weapon 3d",
        has_mc_json=True,
        has_anim_texture=True,
        meg_role=None,
        strict_commercial=False,
    ),
    "sakura_spirit_lantern_scene": FeatheredMasterSpec(
        asset_id="sakura_spirit_lantern_scene",
        family="scenes_dioramas",
        title="Sakura Spirit Lantern Scene",
        archetype="furniture_chest",
        action_clip="skill_breeze",
        idle_clip="idle",
        action_label="sakura_shrine_breeze_bloom",
        style_school="ornate_fantasy",
        default_yaw=34.0,
        default_pitch=16.0,
        prompt_hints="ornate_fantasy japanese sakura torii gate cherry blossom koi stone lantern pond shrine",
        meg_role="generic",
        strict_commercial=False,
    ),
    "phoenix_rebirth_supernova_kfx": FeatheredMasterSpec(
        asset_id="phoenix_rebirth_supernova_kfx",
        family="kill_effects",
        title="Phoenix Rebirth Supernova Kill Effect",
        archetype="biped_boss",
        action_clip="spawn",
        idle_clip="idle_preview",
        action_label="phoenix_solar_rebirth_supernova",
        style_school="ornate_fantasy",
        default_yaw=32.0,
        default_pitch=16.0,
        prompt_hints="ornate_fantasy phoenix solar rune fiery feather vortex firebird supernova kill effect",
        meg_role="killeffect",
        strict_commercial=False,
    ),
    "coral_leviathan_fishing_trophy": FeatheredMasterSpec(
        asset_id="coral_leviathan_fishing_trophy",
        family="furniture_crops_fishing",
        title="Coral Leviathan Fishing Trophy",
        archetype="aquatic_fish",
        action_clip="attack",
        idle_clip="idle",
        action_label="bioluminescent_coral_veil_surge",
        style_school="ornate_fantasy",
        default_yaw=34.0,
        default_pitch=15.0,
        prompt_hints="ornate_fantasy iridescent reef sea dragon fishing trophy driftwood crystal coral fins",
        meg_role="generic",
        strict_commercial=False,
    ),
}

FEATHERED_V77_IDS: Tuple[str, ...] = tuple(FEATHERED_V77_SPECS.keys())


# ---------------------------------------------------------------------------
# Shared Exact Blockbench 4.10 FK, Watertight CSG, and 0.0v Alpha-Plane Helpers
# ---------------------------------------------------------------------------


def rot410(wx: float, wy: float, wz: float) -> Tuple[float, float, float]:
    """Convert intuitive world Euler delta (wx, wy, wz) to exact Blockbench 4.10 stored signs."""
    return (round(-float(wx), 3), round(-float(wy), 3), round(float(wz), 3))


def pos410(wx: float, wy: float, wz: float) -> Tuple[float, float, float]:
    """Convert intuitive world translation (wx, wy, wz) to exact Blockbench 4.10 stored signs."""
    return (round(-float(wx), 3), round(float(wy), 3), round(float(wz), 3))


def kf_rot(
    t: float,
    wx: float,
    wy: float,
    wz: float,
    interp: str = "catmullrom",
) -> Tuple[str, float, Tuple[float, float, float], str]:
    return ("rotation", oac.snap_tick(t), rot410(wx, wy, wz), interp)


def kf_pos(
    t: float,
    wx: float,
    wy: float,
    wz: float,
    interp: str = "catmullrom",
) -> Tuple[str, float, Tuple[float, float, float], str]:
    return ("position", oac.snap_tick(t), pos410(wx, wy, wz), interp)


def kf_scale(
    t: float,
    sx: float,
    sy: float,
    sz: float,
    interp: str = "catmullrom",
) -> Tuple[str, float, Tuple[float, float, float], str]:
    return (
        "scale",
        oac.snap_tick(t),
        (round(float(sx), 3), round(float(sy), 3), round(float(sz), 3)),
        interp,
    )


def _xw(sgn: float, a: float, b: float) -> Tuple[float, float]:
    p0, p1 = a * sgn, b * sgn
    return (p0, p1) if p0 <= p1 else (p1, p0)


def _hide_vfx_tracks(vfx_bones: Sequence[str], length: float) -> AnimTracks:
    """Keep transient combat/burst VFX bones strictly at scale=[0,0,0] across idle/walk."""
    out: AnimTracks = {}
    mid = oac.snap_tick(length * 0.5)
    end = oac.snap_tick(length)
    for bn in vfx_bones:
        out[bn] = [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(mid, 0.0, 0.0, 0.0, "step"),
            kf_scale(end, 0.0, 0.0, 0.0, "step"),
        ]
    return out


def _pulse_vfx_track(
    t_on: float,
    t_peak: float,
    t_hold: float,
    t_off: float,
    length: float,
    peak_scale: Tuple[float, float, float] = (1.25, 1.25, 1.25),
    rot_start: Optional[Tuple[float, float, float]] = None,
    rot_end: Optional[Tuple[float, float, float]] = None,
    pos_start: Optional[Tuple[float, float, float]] = None,
    pos_peak: Optional[Tuple[float, float, float]] = None,
) -> KfTrack:
    kfs: KfTrack = [
        kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
        kf_scale(max(0.05, t_on - 0.05), 0.0, 0.0, 0.0, "step"),
        kf_scale(t_peak, peak_scale[0], peak_scale[1], peak_scale[2], "catmullrom"),
        kf_scale(t_hold, peak_scale[0], peak_scale[1], peak_scale[2], "catmullrom"),
        kf_scale(min(length - 0.05, t_off), 0.0, 0.0, 0.0, "step"),
        kf_scale(length, 0.0, 0.0, 0.0, "step"),
    ]
    if rot_start is not None and rot_end is not None:
        mid_rot = (
            0.5 * (rot_start[0] + rot_end[0]),
            0.5 * (rot_start[1] + rot_end[1]),
            0.5 * (rot_start[2] + rot_end[2]),
        )
        kfs.extend(
            [
                kf_rot(0.0, rot_start[0], rot_start[1], rot_start[2], "catmullrom"),
                kf_rot(t_on, rot_start[0], rot_start[1], rot_start[2], "catmullrom"),
                kf_rot(0.5 * (t_peak + t_hold), mid_rot[0], mid_rot[1], mid_rot[2], "catmullrom"),
                kf_rot(t_off, rot_end[0], rot_end[1], rot_end[2], "catmullrom"),
                kf_rot(length, rot_end[0], rot_end[1], rot_end[2], "catmullrom"),
            ]
        )
    if pos_start is not None and pos_peak is not None:
        kfs.extend(
            [
                kf_pos(0.0, pos_start[0], pos_start[1], pos_start[2], "catmullrom"),
                kf_pos(t_on, pos_start[0], pos_start[1], pos_start[2], "catmullrom"),
                kf_pos(t_peak, pos_peak[0], pos_peak[1], pos_peak[2], "catmullrom"),
                kf_pos(t_hold, pos_peak[0], pos_peak[1], pos_peak[2], "catmullrom"),
                kf_pos(t_off, pos_start[0], pos_start[1], pos_start[2], "catmullrom"),
                kf_pos(length, pos_start[0], pos_start[1], pos_start[2], "catmullrom"),
            ]
        )
    return kfs


def _add_octagonal_segment(
    asm: obs.StudioAssembler,
    bone: str,
    prefix: str,
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    mat_core: str,
    mat_bevel: str,
    mat_belly: Optional[str] = None,
    detail: str = "plain",
    bevel_axis: str = "z",
    rot_deg: float = 45.0,
) -> None:
    """Sculpt a de-boxified, deeply CSG-welded octagonal segment with zero coplanar z-fights."""
    asm.add_cube(
        bone,
        f"{prefix}_core",
        [cx - rx, cy - ry, cz - rz],
        [cx + rx, cy + ry, cz + rz],
        origin=[cx, cy, cz],
        material=mat_core,
        detail=detail,
    )
    if bevel_axis == "z":
        bx, by, bz = rx * 0.85, ry * 0.85, max(0.35, rz - 0.36)
        rot = [0.0, 0.0, rot_deg]
    elif bevel_axis == "y":
        bx, by, bz = rx * 0.85, max(0.35, ry - 0.36), rz * 0.85
        rot = [0.0, rot_deg, 0.0]
    else:
        bx, by, bz = max(0.35, rx - 0.36), ry * 0.85, rz * 0.85
        rot = [rot_deg, 0.0, 0.0]

    asm.add_cube(
        bone,
        f"{prefix}_bevel",
        [cx - bx, cy - by, cz - bz],
        [cx + bx, cy + by, cz + bz],
        origin=[cx, cy, cz],
        rotation=rot,
        material=mat_bevel,
        detail=detail,
    )
    if mat_belly:
        asm.add_cube(
            bone,
            f"{prefix}_ventral",
            [cx - rx * 0.66, cy - ry - 0.36, cz - max(0.3, rz - 0.58)],
            [cx + rx * 0.66, cy - ry * 0.16, cz + max(0.3, rz - 0.58)],
            origin=[cx, cy - ry * 0.5, cz],
            material=mat_belly,
        )


def _add_welded_ring(
    asm: obs.StudioAssembler,
    bone: str,
    prefix: str,
    radius: float,
    y_bot: float,
    y_top: float,
    thickness: float,
    segments: int,
    material: str,
    detail: str = "armor_trim",
    cx: float = 0.0,
    cz: float = 0.0,
    chord_overlap: float = 1.24,
) -> None:
    """Build a watertight CSG-welded polygonal ring with staggered Y heights to avoid z-fights."""
    chord = 2.0 * radius * math.sin(math.pi / float(segments)) * chord_overlap
    half_len = max(0.55, chord * 0.5)
    half_th = max(0.32, thickness * 0.5)
    for i in range(segments):
        ang_deg = (360.0 * i) / float(segments)
        ang_rad = math.radians(ang_deg)
        px = cx + radius * math.cos(ang_rad)
        pz = cz + radius * math.sin(ang_rad)
        y_shift = 0.20 if (i % 2 == 1) else 0.0
        yb = y_bot + y_shift
        yt = y_top + y_shift
        ymid = 0.5 * (yb + yt)
        asm.add_cube(
            bone,
            f"{prefix}_{i}",
            [px - half_th, yb, pz - half_len],
            [px + half_th, yt, pz + half_len],
            origin=[px, ymid, pz],
            rotation=[0.0, -ang_deg, 0.0],
            material=material,
            detail=detail,
        )


def _add_staggered_halo_arcs(
    asm: obs.StudioAssembler,
    bone: str,
    prefix: str,
    cx: float,
    cy: float,
    cz: float,
    radius: float,
    plane_axis: str,
    material_a: str,
    material_b: Optional[str] = None,
    count: int = 4,
    step: float = 0.18,
    emissive_tip: bool = True,
) -> None:
    """Place staggered solar_halo_arc cutout planes offset along plane_axis so siblings never z-fight."""
    mb = material_b or material_a
    for idx in range(count):
        ang = idx * (360.0 / float(count))
        off = (idx - 0.5 * (count - 1)) * step
        mat = material_a if (idx % 2 == 0) else mb
        if plane_axis == "y":
            asm.add_cutout_plane(
                bone,
                f"{prefix}_{idx}",
                [cx - radius, cy + off - 0.025, cz - radius],
                [cx + radius, cy + off + 0.025, cz + radius],
                plane_axis="y",
                profile="solar_halo_arc",
                material=mat,
                origin=[cx, cy + off, cz],
                rotation=[0.0, ang, 0.0],
                emissive_tip=emissive_tip,
            )
        elif plane_axis == "z":
            asm.add_cutout_plane(
                bone,
                f"{prefix}_{idx}",
                [cx - radius, cy - radius, cz + off - 0.025],
                [cx + radius, cy + radius, cz + off + 0.025],
                plane_axis="z",
                profile="solar_halo_arc",
                material=mat,
                origin=[cx, cy, cz + off],
                rotation=[0.0, 0.0, ang],
                emissive_tip=emissive_tip,
            )
        else:
            asm.add_cutout_plane(
                bone,
                f"{prefix}_{idx}",
                [cx + off - 0.025, cy - radius, cz - radius],
                [cx + off + 0.025, cy + radius, cz + radius],
                plane_axis="x",
                profile="solar_halo_arc",
                material=mat,
                origin=[cx + off, cy, cz],
                rotation=[ang, 0.0, 0.0],
                emissive_tip=emissive_tip,
            )


def _collapse_cutout_planes_to_zero_v(
    bb_doc: Dict[str, Any],
    asm: obs.StudioAssembler,
) -> int:
    """Collapse all cutout_profile elements in bb_doc to exact 0.0v double-sided alpha-cutout planes."""
    ax_map = {"x": 0, "y": 1, "z": 2}
    axis_by_uid: Dict[str, int] = {}
    for cube in asm.cubes:
        if cube.cutout_profile:
            ax_key = str(cube.cutout_axis or "z").strip().lower()
            axis_by_uid[cube.uuid_str] = ax_map.get(ax_key, 2)

    collapsed = 0
    for el in bb_doc.get("elements") or []:
        if not isinstance(el, dict):
            continue
        uid = str(el.get("uuid") or "")
        if uid not in axis_by_uid:
            continue
        ax_i = axis_by_uid[uid]
        fr = el.get("from")
        to = el.get("to")
        if isinstance(fr, list) and isinstance(to, list) and len(fr) == 3 and len(to) == 3:
            mid = round(0.5 * (float(fr[ax_i]) + float(to[ax_i])), 4)
            fr[ax_i] = mid
            to[ax_i] = mid
            collapsed += 1
    return collapsed


def _extract_texture_bytes(
    bb_doc: Mapping[str, Any],
    fallback_albedo: bytes,
    fallback_emissive: bytes,
) -> Tuple[bytes, bytes]:
    """Decode embedded base64 albedo and emissive PNG textures out of a bbmodel dict."""
    albedo_out = fallback_albedo
    emissive_out = fallback_emissive
    for idx, tex in enumerate(bb_doc.get("textures") or []):
        if not isinstance(tex, Mapping):
            continue
        src = str(tex.get("source") or "")
        if "," not in src:
            continue
        raw = base64.b64decode(src.split(",", 1)[1])
        name = str(tex.get("name") or "").lower()
        is_em = (
            "_e." in name
            or name.endswith("_e")
            or str(tex.get("render_mode") or "").lower() == "emissive"
            or idx == 1
        )
        if is_em:
            emissive_out = raw
        elif idx == 0:
            albedo_out = raw
    return albedo_out, emissive_out


def _pad_bbmodel_textures_square(bb_doc: Dict[str, Any]) -> int:
    """Pad embedded albedo and emissive textures to a square power-of-2 frame without altering UVs."""
    textures = bb_doc.get("textures") or []
    if not textures:
        return 64
    res = bb_doc.get("resolution") or {}
    max_side = max(int(res.get("width", 64) or 64), int(res.get("height", 64) or 64))
    for tex in textures:
        if isinstance(tex, Mapping):
            max_side = max(max_side, int(tex.get("width", 0) or 0), int(tex.get("height", 0) or 0))
    side = 16
    while side < max_side:
        side *= 2

    for tex in textures:
        if not isinstance(tex, dict):
            continue
        src = str(tex.get("source") or "")
        if "," in src:
            raw = base64.b64decode(src.split(",", 1)[1])
            img = Image.open(io.BytesIO(raw)).convert("RGBA")
        else:
            img = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        if img.width != side or img.height != side:
            canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            canvas.paste(img, (0, 0))
            buf = io.BytesIO()
            canvas.save(buf, format="PNG")
            tex["source"] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        tex["width"] = side
        tex["height"] = side
        tex["uv_width"] = side
        tex["uv_height"] = side
    bb_doc["resolution"] = {"width": side, "height": side}
    return side


def _bbmodel_to_mc_item_json(
    bb_doc: Mapping[str, Any],
    texture_ref: str,
    display_transforms: Mapping[str, Any],
) -> Dict[str, Any]:
    """Export a clean Vanilla Minecraft 3D item JSON directly from normalized bb_doc elements."""
    res = bb_doc.get("resolution") or {}
    res_w = max(1.0, float(res.get("width", 64) or 64))
    res_h = max(1.0, float(res.get("height", 64) or 64))
    sx = 16.0 / res_w
    sy = 16.0 / res_h

    mc_elements: List[Dict[str, Any]] = []
    for el in bb_doc.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        fr = [round(float(v), 4) for v in (el.get("from") or [0.0, 0.0, 0.0])]
        to = [round(float(v), 4) for v in (el.get("to") or [0.0, 0.0, 0.0])]
        orig = [round(float(v), 4) for v in (el.get("origin") or [8.0, 8.0, 8.0])]
        rot_raw = el.get("rotation") or [0.0, 0.0, 0.0]

        faces_out: Dict[str, Any] = {}
        for fname, fobj in (el.get("faces") or {}).items():
            if not isinstance(fobj, Mapping):
                continue
            if fobj.get("texture") in (None, ""):
                continue
            uv = fobj.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            u0 = round(max(0.0, min(16.0, float(uv[0]) * sx)), 4)
            v0 = round(max(0.0, min(16.0, float(uv[1]) * sy)), 4)
            u1 = round(max(0.0, min(16.0, float(uv[2]) * sx)), 4)
            v1 = round(max(0.0, min(16.0, float(uv[3]) * sy)), 4)
            f_entry: Dict[str, Any] = {"uv": [u0, v0, u1, v1], "texture": "#0"}
            frot = int(fobj.get("rotation", 0) or 0) % 360
            if frot in (90, 180, 270):
                f_entry["rotation"] = frot
            faces_out[str(fname)] = f_entry

        if not faces_out:
            continue

        mc_el: Dict[str, Any] = {
            "name": str(el.get("name") or "part"),
            "from": fr,
            "to": to,
            "faces": faces_out,
        }
        nz_axes = [(ax, float(rot_raw[i])) for i, ax in enumerate(("x", "y", "z")) if abs(float(rot_raw[i])) > 1e-4]
        if nz_axes:
            axis, raw_ang = max(nz_axes, key=lambda pair: abs(pair[1]))
            snapped = min(obs.VALID_MC_ANGLES, key=lambda cand: abs(cand - raw_ang))
            if abs(snapped) > 1e-4:
                mc_el["rotation"] = {
                    "origin": orig,
                    "axis": axis,
                    "angle": snapped,
                }
        mc_elements.append(mc_el)

    return {
        "credit": "OmniSMP Studio v7.7",
        "texture_size": [int(round(res_w)), int(round(res_h))],
        "textures": {"0": texture_ref, "particle": texture_ref},
        "elements": mc_elements,
        "display": dict(display_transforms),
    }


def validate_mc_3d_item_json(mc_doc: Mapping[str, Any], label: str = "model") -> Dict[str, Any]:
    """Validate Vanilla Minecraft 3D item JSON bounds [-16, 32], angles, UVs, display, and 0 z-fights."""
    errors: List[str] = []
    elements = mc_doc.get("elements") or []
    if not isinstance(elements, list) or not elements:
        errors.append(f"{label}: elements list is empty")
    display = mc_doc.get("display")
    if not isinstance(display, Mapping) or not display:
        errors.append(f"{label}: missing display transforms")
    for idx, el in enumerate(elements):
        for key in ("from", "to"):
            vec = el.get(key)
            if not isinstance(vec, list) or len(vec) != 3:
                errors.append(f"{label}: element[{idx}] invalid {key}")
                continue
            for coord in vec:
                if float(coord) < -16.0 - 1e-5 or float(coord) > 32.0 + 1e-5:
                    errors.append(f"{label}: element[{idx}] {key}={vec} exceeds vanilla [-16, 32]")
                    break
        rot = el.get("rotation")
        if isinstance(rot, dict):
            axis = rot.get("axis")
            angle = float(rot.get("angle", 0.0))
            if axis not in ("x", "y", "z"):
                errors.append(f"{label}: element[{idx}] invalid rotation axis '{axis}'")
            if round(angle, 2) not in obs.VALID_MC_ANGLES:
                errors.append(f"{label}: element[{idx}] invalid vanilla angle {angle}")
        faces = el.get("faces") or {}
        for fn, fobj in faces.items():
            uv = fobj.get("uv")
            if isinstance(uv, list):
                if len(uv) != 4 or any(float(v) < -1e-5 or float(v) > 16.0 + 1e-5 for v in uv):
                    errors.append(f"{label}: element[{idx}] face {fn} UV out of [0,16]: {uv}")
    audit = oc.audit_obb_geometry(mc_doc, model_format="mc_json_3d")
    zf = int(audit.get("coplanar_zfight_pairs", 0))
    if zf != 0:
        errors.append(f"{label}: coplanar_zfight_pairs={zf}")
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "element_count": len(elements),
        "coplanar_zfight_pairs": zf,
    }


# ---------------------------------------------------------------------------
# 1. Celestial Nine-Tailed Empress Boss (Hovering Shrine Kitsune + 9 Feather Tails)
# ---------------------------------------------------------------------------


def build_celestial_nine_tailed_empress_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Snow-white & crimson-gold nine-tailed fox spirit empress with 0.0v flame-feather tips."""
    pal: Dict[str, str] = {
        "kitsune_snow": "#F5F3FA",
        "kitsune_alabaster": "#DADCE8",
        "shrine_crimson": "#B81D38",
        "shrine_vermilion": "#E33B52",
        "empress_gold": "#E6B64A",
        "obsidian_hair": "#252036",
        "skin_porcelain": "#F6DEC9",
        "spirit_amber": "#FFB948",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "celestial_nine_tailed_empress_boss",
        theme="celestial_gold",
        accent_material="empress_gold",
        gem_material="gold_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # Hovering upright at y=4.0..34.0 (zero floor clip across every animation frame)
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("pelvis", [0.0, 14.8, 0.0], parent="root")

    # Sculpted layered crimson shrine hakama waist + concentric gold brocade sash
    _add_octagonal_segment(
        asm, "pelvis", "pelvis_hakama",
        0.0, 14.8, 0.0, 3.3, 2.1, 2.7,
        mat_core="shrine_crimson", mat_bevel="shrine_vermilion",
        detail="armor_plate", bevel_axis="y",
    )
    asm.add_inflate_trim(
        "pelvis", "pelvis_obi_gold",
        [-3.3, 12.7, -2.7], [3.3, 16.9, 2.7],
        inflate=0.25, material="empress_gold", origin=[0.0, 14.8, 0.0], detail="armor_trim",
    )

    # Flowing 2-tier hakama skirt + 0.0v alpha-cutout trailing silk hem curtains
    skirt_panels = [
        ("skirt_front", (0.0, 13.6, -2.2), [-2.75, 7.6, -3.15], [2.75, 14.4, -1.55], [-10.0, 0.0, 0.0], "shrine_crimson"),
        ("skirt_back", (0.0, 13.6, 2.2), [-2.85, 7.2, 1.55], [2.85, 14.4, 3.25], [14.0, 0.0, 0.0], "shrine_crimson"),
        ("skirt_l", (2.7, 13.6, 0.0), [1.75, 7.8, -2.35], [3.55, 14.4, 2.35], [0.0, 0.0, -14.0], "shrine_vermilion"),
        ("skirt_r", (-2.7, 13.6, 0.0), [-3.55, 7.8, -2.35], [-1.75, 14.4, 2.35], [0.0, 0.0, 14.0], "shrine_vermilion"),
    ]
    for sname, piv, fxyz, txyz, srot, smat in skirt_panels:
        asm.add_bone(sname, list(piv), parent="pelvis")
        asm.add_cube(sname, f"{sname}_panel", fxyz, txyz, origin=list(piv), rotation=srot, material=smat)
        if sname in ("skirt_front", "skirt_back"):
            z_mid = -2.45 if sname == "skirt_front" else 2.45
            asm.add_cutout_plane(
                sname, f"{sname}_silk_hem",
                [-2.65, 4.2, z_mid - 0.025], [2.65, 9.2, z_mid + 0.025],
                plane_axis="z", profile="tattered_shroud", material="empress_gold",
                origin=list(piv), rotation=srot, emissive_tip=False,
            )
        else:
            x_mid = 2.75 if sname == "skirt_l" else -2.75
            asm.add_cutout_plane(
                sname, f"{sname}_silk_hem",
                [x_mid - 0.025, 4.4, -2.25], [x_mid + 0.025, 9.4, 2.25],
                plane_axis="x", profile="tattered_shroud", material="kitsune_snow",
                origin=list(piv), rotation=srot, emissive_tip=False,
            )

    # Graceful hovering legs/tabi tucked lightly beneath hakama (zero floor clip)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        lx = 1.45 * sgn
        asm.add_bone(f"leg_{tag}", [lx, 12.6, 0.0], parent="pelvis", rotation=[6.0 if sgn > 0 else -4.0, 0.0, 0.0])
        asm.add_cube(
            f"leg_{tag}", f"leg_hose_{tag}",
            [lx - 1.05, 6.8, -1.15], [lx + 1.05, 13.4, 1.15],
            origin=[lx, 12.6, 0.0], material="kitsune_alabaster",
        )
        asm.add_bone(f"foot_{tag}", [lx, 7.2, 0.0], parent=f"leg_{tag}", rotation=[14.0, 0.0, 0.0])
        asm.add_cube(
            f"foot_{tag}", f"tabi_{tag}",
            [lx - 1.02, 4.3, -1.75], [lx + 1.02, 7.7, 1.25],
            origin=[lx, 7.2, 0.0], material="kitsune_snow",
        )

    # Layered Snow-White & Crimson Shrine Kimono Torso + Gold Obi Bow
    asm.add_bone("torso", [0.0, 16.4, 0.0], parent="pelvis")
    asm.add_cube("torso", "waist_obi", [-2.75, 15.6, -2.15], [2.75, 18.8, 2.15], origin=[0.0, 17.2, 0.0], material="shrine_crimson", detail="armor_plate")
    asm.add_cube("torso", "bodice_lower", [-3.05, 18.2, -2.35], [3.05, 21.5, 2.35], origin=[0.0, 19.85, 0.0], material="kitsune_snow")
    asm.add_cube("torso", "bodice_upper", [-3.25, 20.9, -2.15], [3.25, 23.9, 2.15], origin=[0.0, 22.4, 0.0], material="kitsune_snow")
    asm.add_cube("torso", "kimono_collar_l", [0.0, 20.6, -2.72], [2.65, 23.8, -1.52], origin=[1.3, 22.2, -2.12], rotation=[0.0, 0.0, 24.0], material="shrine_vermilion")
    asm.add_cube("torso", "kimono_collar_r", [-2.65, 20.6, -2.56], [0.0, 23.8, -1.36], origin=[-1.3, 22.2, -1.96], rotation=[0.0, 0.0, -24.0], material="shrine_vermilion")
    asm.add_inflate_trim(
        "torso", "bodice_gold_trim",
        [-2.75, 15.6, -2.15], [2.75, 18.8, 2.15],
        inflate=0.22, material="empress_gold", origin=[0.0, 17.2, 0.0], detail="armor_trim",
    )
    asm.add_inflate_trim(
        "torso", "bodice_upper_trim",
        [-3.05, 18.2, -2.35], [3.05, 21.5, 2.35],
        inflate=0.18, material="shrine_vermilion", origin=[0.0, 19.85, 0.0], detail="armor_trim",
    )
    asm.add_cube("torso", "obi_knot_back", [-1.6, 16.5, 1.55], [1.6, 19.1, 3.25], origin=[0.0, 17.8, 2.4], rotation=[0.0, 0.0, 45.0], material="empress_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bx0, bx1 = _xw(sgn, 0.9, 4.0)
        asm.add_cube("torso", f"obi_bow_{tag}", [bx0, 16.4, 1.85], [bx1, 19.4, 3.15], origin=[2.4 * sgn, 17.9, 2.5], rotation=[0.0, -20.0 * sgn, -16.0 * sgn], material="shrine_vermilion")
        # Shoulder fur mantle tufts (0.0v alpha-cutout fur collars)
        mx0, mx1 = _xw(sgn, 1.8, 4.6)
        asm.add_cube("torso", f"shoulder_mantle_{tag}", [mx0, 22.4, -2.25], [mx1, 24.5, 2.25], origin=[3.2 * sgn, 23.45, 0.0], rotation=[0.0, 0.0, -12.0 * sgn], material="kitsune_snow")

    # Wide Billowing Shrine Kimono Sleeves (arm -> forearm -> sleeve_drape with 0.0v silk curtains)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax = 3.85 * sgn
        asm.add_bone(f"arm_{tag}", [ax, 23.1, 0.0], parent="torso", rotation=[0.0, 0.0, -18.0 * sgn])
        u0, u1 = _xw(sgn, 2.6, 5.1)
        asm.add_cube(f"arm_{tag}", f"arm_up_{tag}", [u0, 18.6, -1.55], [u1, 23.7, 1.55], origin=[ax, 23.1, 0.0], material="kitsune_snow")
        asm.add_bone(f"forearm_{tag}", [ax, 19.0, 0.0], parent=f"arm_{tag}", rotation=[-14.0, 0.0, 0.0])
        asm.add_cube(f"forearm_{tag}", f"arm_lo_{tag}", [u0 + 0.15, 14.8, -1.45], [u1 - 0.15, 19.6, 1.45], origin=[ax, 19.0, 0.0], material="shrine_vermilion")
        asm.add_cube(f"forearm_{tag}", f"hand_{tag}", [u0 + 0.35, 13.0, -1.05], [u1 - 0.35, 15.4, 1.05], origin=[ax, 14.8, 0.0], material="skin_porcelain")
        asm.add_bone(f"cape_sleeve_{tag}", [ax, 18.2, 0.2], parent=f"forearm_{tag}", rotation=[6.0, 0.0, 0.0])
        asm.add_cube(
            f"cape_sleeve_{tag}", f"sleeve_fold_{tag}",
            [u0 + 0.25, 13.4, -0.55], [u1 - 0.25, 18.8, 1.75],
            origin=[ax, 18.2, 0.2], material="shrine_crimson",
        )
        asm.add_cutout_plane(
            f"cape_sleeve_{tag}", f"sleeve_curtain_{tag}",
            [ax - 0.025, 9.6, -1.85], [ax + 0.025, 17.6, 2.35],
            plane_axis="x", profile="tattered_shroud", material="kitsune_snow",
            origin=[ax, 16.0, 0.2], rotation=[0.0, 0.0, -8.0 * sgn], emissive_tip=False,
        )

    # Neck -> Empress Head with Sculpted Kitsune Mask Hairpins, Fox Ears & Flowing Hair
    asm.add_bone("neck", [0.0, 23.7, 0.0], parent="torso")
    asm.add_cube("neck", "neck_core", [-1.3, 22.8, -1.3], [1.3, 25.4, 1.3], origin=[0.0, 23.7, 0.0], material="skin_porcelain")

    asm.add_bone("head", [0.0, 25.0, 0.0], parent="neck")
    asm.add_cube("head", "face_lower", [-2.6, 24.6, -2.65], [2.6, 27.6, 2.45], origin=[0.0, 26.1, -0.1], material="skin_porcelain", detail="visor_face")
    asm.add_cube("head", "face_upper", [-2.72, 27.1, -2.75], [2.72, 30.1, 2.65], origin=[0.0, 28.6, -0.05], material="obsidian_hair")
    asm.add_cube("head", "brow_fringe", [-2.65, 27.7, -3.25], [2.65, 29.7, -1.95], origin=[0.0, 28.7, -2.6], rotation=[10.0, 0.0, 0.0], material="obsidian_hair")
    asm.add_cube("head", "eye_band_shadow", [-2.25, 26.15, -2.95], [2.25, 27.35, -2.25], origin=[0.0, 26.75, -2.6], material="obsidian_hair")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.65, 1.72)
        asm.add_cube("head", f"eye_gold_{tag}", [ex0, 26.35, -3.08], [ex1, 27.18, -2.52], origin=[1.18 * sgn, 26.76, -2.8], material="gold_glow", detail="magma_core")
        gx0, gx1 = _xw(sgn, 0.85, 1.18)
        asm.add_cube("head", f"eye_glint_{tag}", [gx0, 26.82, -3.18], [gx1, 27.12, -2.78], origin=[1.01 * sgn, 26.97, -2.98], material="kitsune_snow")
        # Hime-cut cheek hair locks + ornate gold kanzashi hairpin rods
        hx0, hx1 = _xw(sgn, 2.15, 3.15)
        asm.add_cube("head", f"hair_cheek_{tag}", [hx0, 23.2, -2.55], [hx1, 28.8, -0.65], origin=[2.65 * sgn, 26.0, -1.6], rotation=[0.0, 0.0, -6.0 * sgn], material="obsidian_hair")
        kx0, kx1 = _xw(sgn, 1.9, 5.2)
        asm.add_cube("head", f"hairpin_rod_{tag}", [kx0, 29.1, -0.45], [kx1, 29.85, 0.35], origin=[2.4 * sgn, 29.45, -0.05], rotation=[0.0, 0.0, 24.0 * sgn], material="empress_gold")
        # Fox-mask miniature ornament perched on crown side
        mx0, mx1 = _xw(sgn, 1.5, 3.2)
        asm.add_cube("head", f"fox_mask_pin_{tag}", [mx0, 28.9, -2.55], [mx1, 30.8, -0.95], origin=[2.35 * sgn, 29.85, -1.75], rotation=[12.0, -24.0 * sgn, 16.0 * sgn], material="kitsune_snow")
        # Tall pointed snow-white fox ears with crimson inner ear & 0.0v fur tuft
        asm.add_bone(f"ear_{tag}", [1.85 * sgn, 29.8, -0.2], parent="head", rotation=[8.0, -10.0 * sgn, -16.0 * sgn])
        er0, er1 = _xw(sgn, 0.95, 2.75)
        asm.add_cube(f"ear_{tag}", f"ear_base_{tag}", [er0, 29.2, -1.05], [er1, 32.8, 0.75], origin=[1.85 * sgn, 29.8, -0.2], material="kitsune_snow")
        asm.add_cube(f"ear_{tag}", f"ear_inner_{tag}", [er0 + 0.3, 29.6, -1.25], [er1 - 0.3, 32.2, -0.35], origin=[1.85 * sgn, 30.8, -0.8], material="shrine_vermilion")
        asm.add_cube(f"ear_{tag}", f"ear_tip_{tag}", [er0 + 0.42, 32.2, -0.75], [er1 - 0.42, 34.4, 0.45], origin=[1.85 * sgn, 33.2, -0.15], material="shrine_crimson")
        asm.add_cutout_plane(
            f"ear_{tag}", f"ear_tuft_{tag}",
            [er0 - 0.4, 30.0, -0.225], [er1 + 0.8, 33.6, -0.175],
            plane_axis="z", profile="fur_cheek_ruff", material="kitsune_snow",
            origin=[1.85 * sgn, 31.8, -0.2], rotation=[0.0, -18.0 * sgn, 0.0], flip_u=(sgn < 0),
        )

    # Crown diadem + flowing 2-bone midnight hair cape
    asm.add_cube("head", "crown_diadem", [-1.95, 29.6, -2.55], [1.95, 31.3, -0.75], origin=[0.0, 30.45, -1.65], rotation=[16.0, 0.0, 0.0], material="empress_gold", detail="armor_trim")
    asm.add_cube("head", "crown_sun_gem", [-0.65, 30.2, -2.85], [0.65, 31.9, -1.55], origin=[0.0, 31.05, -2.2], rotation=[0.0, 0.0, 45.0], material="gold_glow", detail="magma_core")
    asm.add_bone("hair_back_1", [0.0, 27.6, 2.3], parent="head", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("hair_back_1", "hair_flow_up", [-2.45, 20.6, 1.55], [2.45, 28.4, 3.15], origin=[0.0, 27.6, 2.3], material="obsidian_hair")
    asm.add_bone("hair_back_2", [0.0, 21.0, 2.5], parent="hair_back_1", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("hair_back_2", "hair_flow_lo", [-2.05, 14.4, 1.85], [2.05, 21.8, 3.25], origin=[0.0, 21.0, 2.5], material="obsidian_hair")
    asm.add_cutout_plane(
        "hair_back_2", "hair_wisp_end",
        [-2.25, 11.4, 2.525], [2.25, 16.0, 2.575],
        plane_axis="z", profile="tattered_shroud", material="obsidian_hair",
        origin=[0.0, 14.8, 2.55],
    )

    # Lush Dorsal Tail-Ruff Hub + 9 Articulated Snow-White Tails fanned wide like a celestial peacock halo!
    asm.add_cube("pelvis", "tail_fan_hub", [-4.2, 12.6, 1.8], [4.2, 17.4, 5.2], origin=[0.0, 15.0, 3.5], material="kitsune_snow")
    fan_angles = [-84.0, -63.0, -42.0, -21.0, 0.0, 21.0, 42.0, 63.0, 84.0]
    tail_roots: List[str] = []
    tail_mids: List[str] = []
    tail_tips: List[str] = []
    for t_idx, fang in enumerate(fan_angles, start=1):
        rad = math.radians(fang)
        elev = 1.0 - abs(fang) / 96.0
        base_x = 3.4 * math.sin(rad)
        base_y = 14.0 + 2.2 * elev + (t_idx % 3) * 0.14
        base_z = 3.6 + 0.55 * math.cos(rad)

        b_a = f"tail_{t_idx}_a"
        b_b = f"tail_{t_idx}_b"
        b_c = f"tail_{t_idx}_c"
        tail_roots.append(b_a)
        tail_mids.append(b_b)
        tail_tips.append(b_c)

        # Wide lateral fan splay so all 9 white-and-crimson tails frame her silhouette from front 3/4 view!
        dx = 1.18 * math.sin(rad)
        dy = 0.58 + 0.44 * elev
        dz = 0.52 * math.cos(rad) + 0.24
        norm = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / norm, dy / norm, dz / norm

        # Segment A (proximal fluffy white base deeply embedded into tail_fan_hub)
        asm.add_bone(b_a, [base_x, base_y, base_z], parent="pelvis")
        ax = base_x + dx * 2.5
        ay = base_y + dy * 2.5
        az = base_z + dz * 2.5
        s_rad = 0.96 + (t_idx % 2) * 0.08
        asm.add_cube(
            b_a, f"{b_a}_socket",
            [base_x - s_rad, base_y - s_rad, base_z - 1.15],
            [base_x + s_rad, base_y + s_rad, base_z + 1.15],
            origin=[base_x, base_y, base_z], rotation=[12.0, fang * 0.4, 0.0],
            material="kitsune_snow",
        )
        asm.add_cube(
            b_a, f"{b_a}_plume",
            [ax - 1.38, ay - 1.38, az - 2.75],
            [ax + 1.38, ay + 1.38, az + 2.75],
            origin=[ax, ay, az], rotation=[22.0 + 10.0 * elev, fang * 0.75, 0.0],
            material="kitsune_snow" if (t_idx % 2 == 1) else "kitsune_alabaster",
        )

        # Segment B (mid sweeping voluminous plume deeply socketed into Segment A!)
        p_b = [base_x + dx * 4.3, base_y + dy * 4.3, base_z + dz * 4.3]
        asm.add_bone(b_b, p_b, parent=b_a)
        asm.add_cube(
            b_b, f"{b_b}_socket",
            [p_b[0] - 1.15, p_b[1] - 1.15, p_b[2] - 1.35],
            [p_b[0] + 1.15, p_b[1] + 1.15, p_b[2] + 1.35],
            origin=p_b, rotation=[20.0, fang * 0.75, 0.0], material="kitsune_snow",
        )
        bx = p_b[0] + dx * 2.4
        by = p_b[1] + dy * 2.4
        bz = p_b[2] + dz * 2.4
        asm.add_cube(
            b_b, f"{b_b}_plume",
            [bx - 1.46, by - 1.46, bz - 2.85],
            [bx + 1.46, by + 1.46, bz + 2.85],
            origin=[bx, by, bz], rotation=[24.0 + 10.0 * elev, fang * 0.82, 0.0],
            material="kitsune_snow",
        )
        asm.add_cutout_plane(
            b_b, f"{b_b}_wisp",
            [bx - 0.025, by - 1.8, bz - 3.2],
            [bx + 0.025, by + 2.6, bz + 3.2],
            plane_axis="x", profile="feather_covert",
            material="kitsune_snow" if (t_idx % 2 == 0) else "shrine_vermilion",
            origin=[bx, by, bz], rotation=[24.0 + 10.0 * elev, fang * 0.82, 0.0],
            emissive_tip=False,
        )

        # Segment C (tapered vermilion-gold tip + dual crossed 0.0v spirit-flame feather tips!)
        p_c = [p_b[0] + dx * 4.2, p_b[1] + dy * 4.2, p_b[2] + dz * 4.2]
        asm.add_bone(b_c, p_c, parent=b_b)
        asm.add_cube(
            b_c, f"{b_c}_socket",
            [p_c[0] - 0.95, p_c[1] - 0.95, p_c[2] - 1.15],
            [p_c[0] + 0.95, p_c[1] + 0.95, p_c[2] + 1.15],
            origin=p_c, rotation=[22.0, fang * 0.85, 0.0], material="shrine_vermilion",
        )
        cx_t = p_c[0] + dx * 2.1
        cy_t = p_c[1] + dy * 2.1
        cz_t = p_c[2] + dz * 2.1
        asm.add_cube(
            b_c, f"{b_c}_tip_core",
            [cx_t - 0.96, cy_t - 0.96, cz_t - 2.35],
            [cx_t + 0.96, cy_t + 0.96, cz_t + 2.35],
            origin=[cx_t, cy_t, cz_t], rotation=[26.0 + 10.0 * elev, fang * 0.88, 0.0],
            material="shrine_vermilion",
        )
        asm.add_cutout_plane(
            b_c, f"{b_c}_flame_v",
            [cx_t + 0.12 - 0.025, cy_t - 1.8, cz_t - 1.2],
            [cx_t + 0.12 + 0.025, cy_t + 3.8, cz_t + 4.4],
            plane_axis="x", profile="tail_flame_tuft", material="spirit_amber",
            origin=[cx_t + 0.12, cy_t, cz_t], rotation=[26.0 + 10.0 * elev, fang * 0.88 + 16.0, 0.0],
            emissive_tip=(t_idx % 2 == 1),
        )
        asm.add_cutout_plane(
            b_c, f"{b_c}_flame_h",
            [cx_t - 2.2, cy_t - 0.025, cz_t - 1.2],
            [cx_t + 2.2, cy_t + 0.025, cz_t + 4.4],
            plane_axis="y", profile="feather_primary", material="empress_gold",
            origin=[cx_t, cy_t, cz_t], rotation=[26.0 + 10.0 * elev, fang * 0.88, 0.0],
            emissive_tip=False,
        )

    # Transient Action VFX: Twin Orbital Spirit-Lantern Foxfire Rings (crown halo above face -> 0 face occlusion!)
    vfx_bones = ["vfx_lantern_ring_a", "vfx_lantern_ring_b"]
    asm.add_bone("vfx_lantern_ring_a", [0.0, 15.6, 0.0], parent="root")
    asm.add_bone("vfx_lantern_ring_b", [0.0, 31.8, 1.2], parent="root")
    _add_welded_ring(
        asm, "vfx_lantern_ring_a", "lantern_orbit_rail",
        radius=12.4, y_bot=15.25, y_top=15.95, thickness=0.65, segments=12,
        material="empress_gold", detail="armor_trim",
    )
    for idx in range(4):
        ang = idx * 90.0
        rad = math.radians(ang)
        lx_p = 12.4 * math.cos(rad)
        lz_p = 12.4 * math.sin(rad)
        asm.add_cube(
            "vfx_lantern_ring_a", f"lantern_frame_{idx}",
            [lx_p - 1.15, 13.8, lz_p - 1.15], [lx_p + 1.15, 17.4, lz_p + 1.15],
            origin=[lx_p, 15.6, lz_p], rotation=[0.0, 45.0, 0.0],
            material="empress_gold", detail="armor_trim",
        )
        asm.add_cube(
            "vfx_lantern_ring_a", f"lantern_core_{idx}",
            [lx_p - 0.78, 14.25, lz_p - 0.78], [lx_p + 0.78, 16.95, lz_p + 0.78],
            origin=[lx_p, 15.6, lz_p], material="gold_glow", detail="magma_core",
        )
    _add_staggered_halo_arcs(
        asm, "vfx_lantern_ring_a", "foxfire_halo_lo", 0.0, 13.0, 0.0, 12.8,
        plane_axis="y", material_a="spirit_amber", material_b="shrine_vermilion", count=4, step=0.18, emissive_tip=False,
    )
    _add_staggered_halo_arcs(
        asm, "vfx_lantern_ring_b", "foxfire_halo_hi", 0.0, 31.8, 1.2, 8.8,
        plane_axis="y", material_a="empress_gold", material_b="spirit_amber", count=4, step=0.18, emissive_tip=False,
    )

    asm.add_bone("hitbox", [0.0, 18.0, 0.0], parent="root")

    # 5 Full Commercial Animations (Exact BB 4.10 signs, 0.05s tick-snapped, traveling-wave 9 tails!)
    # 1. idle (2.4s ethereal hover)
    idle_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 2.4)
    idle_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.6, 0.0, 1.25, 0.0),
        kf_pos(1.2, 0.0, 0.0, 0.0), kf_pos(1.8, 0.0, -0.95, 0.0), kf_pos(2.4, 0.0, 0.0, 0.0),
        kf_rot(0.0, 1.5, -3.0, -1.5), kf_rot(1.2, -1.5, 3.0, 1.5), kf_rot(2.4, 1.5, -3.0, -1.5),
    ]
    idle_t["torso"] = [kf_rot(0.0, -2.0, 3.5, 0.0), kf_rot(1.25, 2.0, -3.5, 0.0), kf_rot(2.4, -2.0, 3.5, 0.0)]
    idle_t["neck"] = [kf_rot(0.0, 1.5, -2.0, 0.0), kf_rot(1.35, -1.5, 2.0, 0.0), kf_rot(2.4, 1.5, -2.0, 0.0)]
    idle_t["head"] = [kf_rot(0.0, 2.5, -4.0, -2.0), kf_rot(1.45, -2.5, 4.0, 2.0), kf_rot(2.4, 2.5, -4.0, -2.0)]
    idle_t["ear_l"] = [kf_rot(0.0, 0.0, 0.0, -4.0), kf_rot(1.3, 0.0, 0.0, 6.0), kf_rot(2.4, 0.0, 0.0, -4.0)]
    idle_t["ear_r"] = [kf_rot(0.0, 0.0, 0.0, 4.0), kf_rot(1.45, 0.0, 0.0, -6.0), kf_rot(2.4, 0.0, 0.0, 4.0)]
    idle_t["hair_back_1"] = [kf_rot(0.0, 4.0, 0.0, 0.0), kf_rot(1.25, 10.0, 0.0, 0.0), kf_rot(2.4, 4.0, 0.0, 0.0)]
    idle_t["hair_back_2"] = [kf_rot(0.0, 6.0, 0.0, 0.0), kf_rot(1.45, 14.0, 0.0, 0.0), kf_rot(2.4, 6.0, 0.0, 0.0)]
    idle_t["arm_l"] = [kf_rot(0.0, -8.0, 0.0, -6.0), kf_rot(1.2, -16.0, 0.0, -12.0), kf_rot(2.4, -8.0, 0.0, -6.0)]
    idle_t["forearm_l"] = [kf_rot(0.0, -10.0, 0.0, 0.0), kf_rot(1.35, -18.0, 0.0, 0.0), kf_rot(2.4, -10.0, 0.0, 0.0)]
    idle_t["cape_sleeve_l"] = [kf_rot(0.0, 4.0, 0.0, -4.0), kf_rot(1.5, 12.0, 0.0, 6.0), kf_rot(2.4, 4.0, 0.0, -4.0)]
    idle_t["arm_r"] = [kf_rot(0.0, -16.0, 0.0, 12.0), kf_rot(1.2, -8.0, 0.0, 6.0), kf_rot(2.4, -16.0, 0.0, 12.0)]
    idle_t["forearm_r"] = [kf_rot(0.0, -18.0, 0.0, 0.0), kf_rot(1.35, -10.0, 0.0, 0.0), kf_rot(2.4, -18.0, 0.0, 0.0)]
    idle_t["cape_sleeve_r"] = [kf_rot(0.0, 12.0, 0.0, 6.0), kf_rot(1.5, 4.0, 0.0, -4.0), kf_rot(2.4, 12.0, 0.0, 6.0)]
    for t_idx in range(9):
        phase_shift = (t_idx % 3) * 0.15
        t_m = oac.snap_tick(1.05 + phase_shift)
        idle_t[tail_roots[t_idx]] = [kf_rot(0.0, -5.0, -4.0, 0.0), kf_rot(t_m, 6.0, 5.0, 0.0), kf_rot(2.4, -5.0, -4.0, 0.0)]
        idle_t[tail_mids[t_idx]] = [kf_rot(0.0, -7.0, -6.0, 0.0), kf_rot(oac.snap_tick(min(2.15, t_m + 0.15)), 8.0, 7.0, 0.0), kf_rot(2.4, -7.0, -6.0, 0.0)]
        idle_t[tail_tips[t_idx]] = [kf_rot(0.0, -9.0, -8.0, 0.0), kf_rot(oac.snap_tick(min(2.25, t_m + 0.30)), 10.0, 9.0, 0.0), kf_rot(2.4, -9.0, -8.0, 0.0)]
    asm.add_animation("idle", "loop", 2.4, idle_t, snapping=20)

    # 2. walk (1.4s floating shrine glide, root_bounce ~ 0.055 * H)
    walk_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.4)
    walk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.35, 0.0, 1.75, 0.0),
        kf_pos(0.70, 0.0, 0.0, 0.0), kf_pos(1.05, 0.0, 1.75, 0.0), kf_pos(1.4, 0.0, 0.0, 0.0),
        kf_rot(0.0, 10.0, -4.0, -2.0), kf_rot(0.7, 12.0, 4.0, 2.0), kf_rot(1.4, 10.0, -4.0, -2.0),
    ]
    walk_t["torso"] = [kf_rot(0.0, -6.0, 4.0, 0.0), kf_rot(0.75, -8.0, -4.0, 0.0), kf_rot(1.4, -6.0, 4.0, 0.0)]
    walk_t["head"] = [kf_rot(0.0, -4.0, -3.0, 0.0), kf_rot(0.85, -4.0, 3.0, 0.0), kf_rot(1.4, -4.0, -3.0, 0.0)]
    walk_t["skirt_back"] = [kf_rot(0.0, 10.0, 0.0, 0.0), kf_rot(0.7, 18.0, 0.0, 0.0), kf_rot(1.4, 10.0, 0.0, 0.0)]
    walk_t["arm_l"] = [kf_rot(0.0, 14.0, 0.0, -14.0), kf_rot(0.7, 22.0, 0.0, -20.0), kf_rot(1.4, 14.0, 0.0, -14.0)]
    walk_t["arm_r"] = [kf_rot(0.0, 22.0, 0.0, 20.0), kf_rot(0.7, 14.0, 0.0, 14.0), kf_rot(1.4, 22.0, 0.0, 20.0)]
    for t_idx in range(9):
        walk_t[tail_roots[t_idx]] = [kf_rot(0.0, -10.0, -6.0, 0.0), kf_rot(0.65, -4.0, 6.0, 0.0), kf_rot(1.4, -10.0, -6.0, 0.0)]
        walk_t[tail_mids[t_idx]] = [kf_rot(0.0, -12.0, -8.0, 0.0), kf_rot(0.80, -4.0, 8.0, 0.0), kf_rot(1.4, -12.0, -8.0, 0.0)]
        walk_t[tail_tips[t_idx]] = [kf_rot(0.0, -14.0, -10.0, 0.0), kf_rot(0.95, -4.0, 10.0, 0.0), kf_rot(1.4, -14.0, -10.0, 0.0)]
    asm.add_animation("walk", "loop", 1.4, walk_t, snapping=20)

    # 3. attack: Orbital Spirit-Lantern Fan Bloom (2.8s, 4-phase anticipation -> bloom -> hitstop -> settle!)
    atk_t: AnimTracks = {}
    atk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(0.80, 0.0, -1.1, 0.0),
        kf_pos(1.10, 0.0, 4.6, 0.0),
        kf_pos(1.60, 0.0, 4.9, 0.0),
        kf_pos(2.25, 0.0, 0.5, 0.0),
        kf_pos(2.8, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, 8.0, -12.0, 0.0),
        kf_rot(1.10, -10.0, 10.0, 0.0),
        kf_rot(1.60, -9.0, 12.0, 0.0),
        kf_rot(2.25, 3.0, -3.0, 0.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["torso"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, 12.0, -14.0, 0.0),
        kf_rot(1.10, -14.0, 16.0, 0.0),
        kf_rot(1.60, -13.0, 15.0, 0.0),
        kf_rot(2.25, 4.0, -4.0, 0.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["head"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.85, 10.0, 8.0, 0.0),
        kf_rot(1.15, -14.0, -6.0, 0.0),
        kf_rot(1.65, -13.0, -5.0, 0.0),
        kf_rot(2.30, 3.0, 2.0, 0.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["arm_l"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, -34.0, 26.0, 18.0),
        kf_rot(1.10, -76.0, -18.0, -52.0),
        kf_rot(1.60, -74.0, -16.0, -50.0),
        kf_rot(2.25, 10.0, 6.0, 8.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["forearm_l"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.85, -24.0, 0.0, 0.0),
        kf_rot(1.15, -12.0, 0.0, -14.0),
        kf_rot(1.65, -12.0, 0.0, -14.0),
        kf_rot(2.35, 6.0, 0.0, 4.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["arm_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, -34.0, -26.0, -18.0),
        kf_rot(1.10, -76.0, 18.0, 52.0),
        kf_rot(1.60, -74.0, 16.0, 50.0),
        kf_rot(2.25, 10.0, -6.0, -8.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    atk_t["forearm_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.85, -24.0, 0.0, 0.0),
        kf_rot(1.15, -12.0, 0.0, 14.0),
        kf_rot(1.65, -12.0, 0.0, 14.0),
        kf_rot(2.35, 6.0, 0.0, -4.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    for t_idx, fang in enumerate(fan_angles):
        fan_sgn = -1.0 if fang < -1.0 else (1.0 if fang > 1.0 else 0.0)
        spread = abs(fang) * 0.24
        atk_t[tail_roots[t_idx]] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.80, -12.0, -fan_sgn * 10.0, 0.0),
            kf_rot(1.10, 18.0, fan_sgn * spread, 0.0),
            kf_rot(1.60, 17.0, fan_sgn * spread, 0.0),
            kf_rot(2.25, -4.0, -fan_sgn * 4.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ]
        atk_t[tail_mids[t_idx]] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.90, -16.0, -fan_sgn * 12.0, 0.0),
            kf_rot(1.25, 22.0, fan_sgn * (spread * 0.8), 0.0),
            kf_rot(1.75, 20.0, fan_sgn * (spread * 0.8), 0.0),
            kf_rot(2.40, -5.0, -fan_sgn * 5.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ]
        atk_t[tail_tips[t_idx]] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(1.00, -18.0, -fan_sgn * 14.0, 0.0),
            kf_rot(1.40, 26.0, fan_sgn * (spread * 0.7), 0.0),
            kf_rot(1.90, 24.0, fan_sgn * (spread * 0.7), 0.0),
            kf_rot(2.55, -6.0, -fan_sgn * 5.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ]
    atk_t["vfx_lantern_ring_a"] = _pulse_vfx_track(
        0.75, 1.05, 1.95, 2.55, 2.8, peak_scale=(1.18, 1.18, 1.18),
        rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 300.0, 0.0),
        pos_start=(0.0, 0.0, 0.0), pos_peak=(0.0, 3.8, 0.0),
    )
    atk_t["vfx_lantern_ring_b"] = _pulse_vfx_track(
        0.85, 1.15, 1.90, 2.50, 2.8, peak_scale=(1.12, 1.12, 1.12),
        rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -260.0, 0.0),
        pos_start=(0.0, 0.0, 0.0), pos_peak=(0.0, 4.4, 0.0),
    )
    asm.add_animation("attack", "loop", 2.8, atk_t, snapping=20)

    # 4. skill_cast (2.2s shrine spirit chant)
    cast_t: AnimTracks = {}
    cast_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.65, 0.0, 2.4, 0.0),
        kf_pos(1.25, 0.0, 2.6, 0.0), kf_pos(2.2, 0.0, 0.0, 0.0),
    ]
    cast_t["torso"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, -8.0, 0.0, 0.0),
        kf_rot(1.25, -8.0, 0.0, 0.0), kf_rot(2.2, 0.0, 0.0, 0.0),
    ]
    cast_t["arm_l"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, -60.0, 24.0, -18.0),
        kf_rot(1.25, -58.0, 22.0, -16.0), kf_rot(2.2, 0.0, 0.0, 0.0),
    ]
    cast_t["arm_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, -60.0, -24.0, 18.0),
        kf_rot(1.25, -58.0, -22.0, 16.0), kf_rot(2.2, 0.0, 0.0, 0.0),
    ]
    cast_t["vfx_lantern_ring_a"] = _pulse_vfx_track(0.35, 0.70, 1.55, 2.00, 2.2, peak_scale=(1.1, 1.1, 1.1), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 240.0, 0.0))
    cast_t["vfx_lantern_ring_b"] = _pulse_vfx_track(0.45, 0.80, 1.50, 1.95, 2.2, peak_scale=(1.05, 1.05, 1.05), rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, -240.0, 0.0))
    asm.add_animation("skill_cast", "loop", 2.2, cast_t, snapping=20)

    # 5. death (1.8s graceful kneel dissolve above y=0)
    death_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.8)
    death_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.9, 0.0, -2.0, 0.0), kf_pos(1.8, 0.0, -3.2, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.9, 12.0, 0.0, 0.0), kf_rot(1.8, 22.0, 0.0, 0.0),
    ]
    death_t["head"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.9, 14.0, 0.0, 0.0), kf_rot(1.8, 24.0, 0.0, 0.0)]
    asm.add_animation("death", "hold_on_last_frame", 1.8, death_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 2. Stormwing Griffin Mount (Golden-Eagle & Snow-Lion Mount + p_seat + 0.0v Wings)
# ---------------------------------------------------------------------------


def build_stormwing_griffin_mount(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Regal golden-eagle & snow-lion mount with p_seat saddle and 0.0v jagged feathered wings."""
    pal: Dict[str, str] = {
        "griffin_snow": "#F2EFE8",
        "griffin_cream": "#D8CEBC",
        "griffin_gold": "#D69C38",
        "griffin_bronze": "#7C5025",
        "griffin_slate": "#394860",
        "griffin_saddle": "#742230",
        "griffin_beak": "#F0B638",
        "griffin_talon": "#2A2B32",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "stormwing_griffin_mount",
        theme="celestial_gold",
        accent_material="griffin_gold",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("pelvis", [0.0, 14.6, 3.2], parent="root")

    # Chamfered Athletic Lion Hindquarters (split fore/aft so max_single_cube <= 6.8%!)
    asm.add_cube("pelvis", "lion_haunch_fore", [-3.8, 11.5, 0.1], [3.8, 17.7, 5.2], origin=[0.0, 14.6, 2.65], material="griffin_gold")
    asm.add_cube("pelvis", "lion_haunch_aft", [-3.55, 11.8, 4.2], [3.55, 17.4, 9.1], origin=[0.0, 14.6, 6.65], material="griffin_gold")
    asm.add_cube("pelvis", "lion_haunch_bevel", [-3.25, 12.0, 0.6], [3.25, 17.2, 8.6], origin=[0.0, 14.6, 4.6], rotation=[0.0, 0.0, 45.0], material="griffin_cream")
    asm.add_cube("pelvis", "lion_haunch_belly", [-2.55, 11.1, 0.8], [2.55, 13.4, 8.4], origin=[0.0, 12.25, 4.6], material="griffin_snow")
    asm.add_inflate_trim(
        "pelvis", "crupper_trim",
        [-3.55, 11.8, 4.2], [3.55, 17.4, 9.1],
        inflate=0.36, material="griffin_slate", origin=[0.0, 14.6, 6.65], detail="armor_trim",
    )

    # Broad Feathered Eagle Torso + Royal Saddle + ModelEngine R4 `p_seat` MOUNT Locator!
    asm.add_bone("torso", [0.0, 15.2, -1.6], parent="pelvis")
    asm.add_cube("torso", "chest_mid_lo", [-4.25, 11.9, -6.2], [4.25, 15.6, 1.4], origin=[0.0, 13.75, -2.4], material="griffin_cream")
    asm.add_cube("torso", "chest_mid_hi", [-4.10, 15.0, -6.0], [4.10, 18.4, 1.2], origin=[0.0, 16.7, -2.4], material="griffin_snow")
    asm.add_cube("torso", "chest_fore", [-3.85, 12.6, -9.8], [3.85, 18.7, -4.6], origin=[0.0, 15.65, -7.2], material="griffin_snow")
    asm.add_cube("torso", "chest_keel", [-3.2, 11.4, -10.5], [3.2, 16.4, -4.2], origin=[0.0, 13.9, -7.35], rotation=[16.0, 0.0, 0.0], material="griffin_cream")
    asm.add_cube("torso", "chest_medallion", [-1.35, 13.8, -11.05], [1.35, 16.5, -9.35], origin=[0.0, 15.15, -10.2], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core")
    asm.add_inflate_trim(
        "torso", "chest_barding_trim",
        [-3.85, 12.6, -9.8], [3.85, 18.7, -4.6],
        inflate=0.34, material="griffin_gold", origin=[0.0, 15.65, -7.2], detail="armor_trim",
    )
    # 0.0v Feathered breast ruff tufts softening eagle chest silhouette
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        rx0, rx1 = _xw(sgn, 2.2, 5.2)
        asm.add_cutout_plane(
            "torso", f"chest_ruff_{tag}",
            [rx0, 11.2, -8.825], [rx1, 16.6, -8.775],
            plane_axis="z", profile="feather_covert", material="griffin_snow",
            origin=[3.6 * sgn, 13.9, -8.8], rotation=[12.0, -24.0 * sgn, -10.0 * sgn],
            flip_u=(sgn < 0),
        )

    # Authentic ModelEngine R4 MOUNT seat (`p_seat`) with crimson saddle & gold pommel
    asm.add_bone("p_seat", [0.0, 18.8, -0.4], parent="torso")
    asm.add_cube("p_seat", "saddle_base", [-3.75, 17.6, -4.2], [3.75, 19.6, 3.2], origin=[0.0, 18.6, -0.5], material="griffin_saddle", detail="armor_plate")
    asm.add_cube("p_seat", "saddle_pommel", [-3.2, 19.1, -4.6], [3.2, 21.1, -2.5], origin=[0.0, 20.1, -3.55], rotation=[-16.0, 0.0, 0.0], material="griffin_gold")
    asm.add_cube("p_seat", "saddle_cantle", [-3.35, 19.0, 1.5], [3.35, 21.3, 3.6], origin=[0.0, 20.15, 2.55], rotation=[18.0, 0.0, 0.0], material="griffin_gold")

    # 4 Articulated Quadruped Legs (Eagle-Talon Forelegs + Muscular Lion Hindlegs, planted at y=0.0)
    leg_defs = [
        ("fl", "torso", 1.0, -6.8, "griffin_snow", "griffin_beak", True),
        ("fr", "torso", -1.0, -6.8, "griffin_snow", "griffin_beak", True),
        ("bl", "pelvis", 1.0, 6.4, "griffin_gold", "griffin_cream", False),
        ("br", "pelvis", -1.0, 6.4, "griffin_gold", "griffin_cream", False),
    ]
    for tag, parent, sgn, lz, mat_up, mat_lo, is_fore in leg_defs:
        lx = (4.2 if is_fore else 3.9) * sgn
        asm.add_bone(f"{tag}_thigh", [lx, 13.8, lz], parent=parent)
        asm.add_cube(
            f"{tag}_thigh", f"{tag}_upper",
            [lx - 1.75, 7.6, lz - 1.95], [lx + 1.75, 14.8, lz + 1.95],
            origin=[lx, 13.8, lz], material=mat_up,
        )
        if is_fore:
            asm.add_cutout_plane(
                f"{tag}_thigh", f"{tag}_leg_feathers",
                [4.42 * sgn - 0.025, 7.2, lz + 0.6], [4.42 * sgn + 0.025, 13.2, lz + 3.6],
                plane_axis="x", profile="feather_covert", material="griffin_snow",
                origin=[4.42 * sgn, 10.2, lz + 1.8], rotation=[10.0, 0.0, 0.0],
            )
        asm.add_bone(f"{tag}_shin", [lx, 8.2, lz], parent=f"{tag}_thigh")
        asm.add_cube(
            f"{tag}_shin", f"{tag}_lower",
            [lx - 1.35, 2.2, lz - 1.45], [lx + 1.35, 8.9, lz + 1.45],
            origin=[lx, 8.2, lz], material=mat_lo,
        )
        asm.add_bone(f"{tag}_foot", [lx, 2.5, lz], parent=f"{tag}_shin")
        asm.add_cube(
            f"{tag}_foot", f"{tag}_paw",
            [lx - 1.75, 0.0, lz - 2.65], [lx + 1.75, 3.0, lz + 1.75],
            origin=[lx, 2.5, lz], material=mat_lo,
        )
        # 3 Curved Talons / Claws
        for c_off in (-1.05, 0.0, 1.05):
            asm.add_cube(
                f"{tag}_foot", f"{tag}_claw_{int(c_off * 10)}",
                [lx + c_off - 0.36, 0.15, lz - 3.95], [lx + c_off + 0.36, 1.55, lz - 2.05],
                origin=[lx + c_off, 0.85, lz - 3.0], rotation=[20.0, 0.0, 0.0],
                material="griffin_talon",
            )

    # S-Curved Feathered Eagle Neck + Sculpted Hooked Beak Head + Swept 0.0v Crest Plumes
    asm.add_bone("neck_1", [0.0, 17.6, -8.4], parent="torso")
    asm.add_cube("neck_1", "neck_base_core", [-2.95, 16.0, -11.4], [2.95, 21.8, -6.8], origin=[0.0, 17.6, -8.4], rotation=[-20.0, 0.0, 0.0], material="griffin_snow")
    asm.add_cutout_plane(
        "neck_1", "neck_hackle_l",
        [2.65, 16.4, -10.8], [2.70, 21.6, -6.8],
        plane_axis="x", profile="feather_covert", material="griffin_snow",
        origin=[2.68, 19.0, -8.8], rotation=[0.0, 0.0, -14.0],
    )
    asm.add_cutout_plane(
        "neck_1", "neck_hackle_r",
        [-2.70, 16.4, -10.8], [-2.65, 21.6, -6.8],
        plane_axis="x", profile="feather_covert", material="griffin_snow",
        origin=[-2.68, 19.0, -8.8], rotation=[0.0, 0.0, 14.0], flip_u=True,
    )

    asm.add_bone("neck_2", [0.0, 21.0, -10.2], parent="neck_1")
    asm.add_cube("neck_2", "neck_upper_core", [-2.45, 19.6, -13.2], [2.45, 25.2, -8.8], origin=[0.0, 21.0, -10.2], rotation=[-12.0, 0.0, 0.0], material="griffin_snow")

    asm.add_bone("head", [0.0, 24.4, -11.8], parent="neck_2")
    asm.add_cube("head", "eagle_skull", [-2.55, 22.8, -16.4], [2.55, 27.6, -10.4], origin=[0.0, 24.4, -11.8], material="griffin_snow", detail="dragon_head")
    asm.add_cube("head", "eagle_brow", [-2.7, 25.8, -17.3], [2.7, 27.4, -12.6], origin=[0.0, 26.6, -14.95], rotation=[14.0, 0.0, 0.0], material="griffin_cream")
    # Curved hooked golden eagle beak (3 overlapping tapered segments!)
    asm.add_cube("head", "beak_bridge", [-1.45, 24.2, -19.8], [1.45, 26.4, -15.6], origin=[0.0, 25.3, -17.7], rotation=[10.0, 0.0, 0.0], material="griffin_beak")
    asm.add_cube("head", "beak_hook_mid", [-1.1, 23.4, -21.4], [1.1, 25.6, -18.4], origin=[0.0, 24.5, -19.9], rotation=[28.0, 0.0, 0.0], material="griffin_beak")
    asm.add_cube("head", "beak_hook_tip", [-0.72, 22.1, -22.2], [0.72, 24.2, -20.2], origin=[0.0, 23.15, -21.2], rotation=[52.0, 0.0, 0.0], material="griffin_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 1.85, 2.75)
        asm.add_cube("head", f"eye_socket_{tag}", [ex0, 24.6, -16.1], [ex1, 26.1, -14.1], origin=[2.3 * sgn, 25.35, -15.1], material="griffin_talon")
        asm.add_cube("head", f"eye_storm_{tag}", [ex0 + 0.12 * sgn, 24.9, -15.9], [ex1 + 0.12 * sgn, 25.85, -14.4], origin=[2.4 * sgn, 25.38, -15.15], material="cyan_glow", detail="magma_core")
        # Articulated swept feathered ear-crest plumes with 0.0v alpha-cutout tips
        asm.add_bone(f"crest_{tag}", [1.85 * sgn, 26.8, -12.0], parent="head")
        cx0, cx1 = _xw(sgn, 1.25, 2.55)
        asm.add_cube(f"crest_{tag}", f"crest_stem_{tag}", [cx0, 26.2, -12.8], [cx1, 28.0, -8.2], origin=[1.85 * sgn, 26.8, -12.0], rotation=[24.0, 14.0 * sgn, -12.0 * sgn], material="griffin_gold")
        asm.add_cutout_plane(
            f"crest_{tag}", f"crest_plume_{tag}",
            [cx0 - 0.1, 26.4, -11.4], [cx1 + 0.1, 30.8, -5.8],
            plane_axis="x", profile="feather_primary", material="griffin_snow",
            origin=[1.85 * sgn, 27.6, -10.0], rotation=[24.0, 16.0 * sgn, -14.0 * sgn],
        )

    asm.add_bone("lower_beak", [0.0, 23.6, -15.2], parent="head")
    asm.add_cube("lower_beak", "beak_jaw", [-1.15, 22.62, -19.2], [1.15, 24.18, -14.8], origin=[0.0, 23.4, -15.2], material="griffin_gold")

    # Hero Multi-Tier Feathered Stormwings (3-bone chain: wing_shoulder -> wing_arm -> wing_wrist, ZERO wrist V-void!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ws_piv = [3.6 * sgn, 17.6, -5.0]
        asm.add_bone(f"wing_shoulder_{tag}", ws_piv, parent="torso", rotation=[0.0, -14.0 * sgn, 16.0 * sgn])
        sx0, sx1 = _xw(sgn, 2.4, 10.6)
        sc0, sc1 = _xw(sgn, 2.75, 10.25)
        asm.add_cube(f"wing_shoulder_{tag}", f"wing_humerus_{tag}", [sx0, 16.5, -6.2], [sx1, 18.8, -3.7], origin=ws_piv, material="griffin_snow")
        asm.add_cube(f"wing_shoulder_{tag}", f"wing_covert_in_{tag}", [sc0, 16.1, -4.4], [sc1, 18.2, 0.8], origin=ws_piv, rotation=[-10.0, 0.0, 0.0], material="griffin_bronze")
        # Layered 0.0v secondary feathers along inner wing
        fx0, fx1 = _xw(sgn, 3.4, 11.2)
        asm.add_cutout_plane(
            f"wing_shoulder_{tag}", f"wing_sec_feathers_{tag}",
            [fx0, 16.8, -2.4], [fx1, 16.85, 6.2],
            plane_axis="y", profile="feather_covert", material="griffin_snow",
            origin=ws_piv, rotation=[-12.0, 0.0, 0.0], flip_u=(sgn < 0),
        )

        wa_piv = [10.0 * sgn, 17.6, -4.9]
        asm.add_bone(f"wing_arm_{tag}", wa_piv, parent=f"wing_shoulder_{tag}", rotation=[0.0, 8.0 * sgn, 12.0 * sgn])
        ax0, ax1 = _xw(sgn, 8.6, 17.8)
        asm.add_cube(f"wing_arm_{tag}", f"wing_radius_{tag}", [ax0, 16.6, -6.0], [ax1, 18.6, -3.8], origin=wa_piv, material="griffin_snow")
        # Wide wrist/elbow overlap gusset sealing joint across every flap angle!
        gx0, gx1 = _xw(sgn, 8.2, 18.2)
        asm.add_cube(f"wing_arm_{tag}", f"wing_covert_mid_{tag}", [gx0, 16.2, -4.5], [gx1, 18.0, 1.4], origin=wa_piv, rotation=[-10.0, 0.0, 0.0], material="griffin_slate")
        asm.add_cutout_plane(
            f"wing_arm_{tag}", f"wing_mid_feathers_{tag}",
            [gx0, 16.75, -2.0], [gx1, 16.80, 8.4],
            plane_axis="y", profile="feather_primary", material="griffin_bronze",
            origin=wa_piv, rotation=[-12.0, 0.0, 0.0], flip_u=(sgn < 0),
        )

        ww_piv = [17.2 * sgn, 17.6, -4.8]
        asm.add_bone(f"wing_wrist_{tag}", ww_piv, parent=f"wing_arm_{tag}", rotation=[0.0, 14.0 * sgn, -16.0 * sgn])
        wx0, wx1 = _xw(sgn, 15.8, 24.4)
        wg0, wg1 = _xw(sgn, 16.15, 23.0)
        asm.add_cube(f"wing_wrist_{tag}", f"wing_hand_spar_{tag}", [wx0, 16.8, -5.6], [wx1, 18.4, -3.9], origin=ww_piv, material="griffin_gold")
        asm.add_cube(f"wing_wrist_{tag}", f"wing_wrist_gusset_{tag}", [wg0, 16.4, -4.3], [wg1, 17.9, 1.2], origin=ww_piv, rotation=[-10.0, 0.0, 0.0], material="griffin_slate")
        # Staggered jagged 0.0v primary flight feathers fanning cleanly off the wrist!
        for f_i, (r_off, y_off, f_mat) in enumerate(((0.0, 0.0, "griffin_snow"), (-14.0, 0.22, "griffin_slate"), (-28.0, -0.22, "griffin_gold"))):
            px0, px1 = _xw(sgn, 16.4, 27.6 - f_i * 1.4)
            asm.add_cutout_plane(
                f"wing_wrist_{tag}", f"wing_primary_{f_i}_{tag}",
                [px0, 17.0 + y_off - 0.025, -4.6 + f_i * 1.4],
                [px1, 17.0 + y_off + 0.025, 4.4 + f_i * 2.2],
                plane_axis="y", profile="feather_primary", material=f_mat,
                origin=ww_piv, rotation=[-10.0, r_off * sgn, 0.0],
                flip_u=(sgn < 0), emissive_tip=(f_i == 2),
            )

    # Articulated Lion Tail (tail_1 -> tail_2 -> tail_3 -> tail_tuft with 0.0v fur wisps)
    tail_segs = [
        ("tail_1", "pelvis", (0.0, 14.8, 8.6), (0.0, 14.2, 10.8), 1.05, 2.4, "griffin_gold"),
        ("tail_2", "tail_1", (0.0, 13.6, 12.6), (0.0, 12.8, 14.8), 0.92, 2.4, "griffin_gold"),
        ("tail_3", "tail_2", (0.0, 12.2, 16.6), (0.0, 12.6, 18.6), 0.85, 2.2, "griffin_cream"),
    ]
    for bname, parent, piv, ctr, rad_t, half_z, tmat in tail_segs:
        asm.add_bone(bname, list(piv), parent=parent)
        asm.add_cube(bname, f"{bname}_seg", [ctr[0] - rad_t, ctr[1] - rad_t, ctr[2] - half_z], [ctr[0] + rad_t, ctr[1] + rad_t, ctr[2] + half_z], origin=list(piv), material=tmat)
    asm.add_bone("tail_tuft", [0.0, 12.9, 20.2], parent="tail_3")
    asm.add_cube("tail_tuft", "tuft_core", [-1.35, 11.7, 19.6], [1.35, 14.3, 23.0], origin=[0.0, 12.9, 20.2], rotation=[10.0, 0.0, 0.0], material="griffin_bronze")
    asm.add_cutout_plane(
        "tail_tuft", "tuft_plume_v",
        [-0.025, 11.0, 20.4], [0.025, 15.6, 25.4],
        plane_axis="x", profile="tail_flame_tuft", material="griffin_gold",
        origin=[0.0, 12.9, 20.2], emissive_tip=False,
    )
    asm.add_cutout_plane(
        "tail_tuft", "tuft_plume_h",
        [-2.0, 12.875, 20.4], [2.0, 12.925, 25.4],
        plane_axis="y", profile="feather_primary", material="griffin_bronze",
        origin=[0.0, 12.9, 20.2], emissive_tip=False,
    )

    # Transient Action VFX: Twin Wing-Gust Wind Crescents (strictly hidden in idle & walk!)
    vfx_bones = ["vfx_wing_gust_l", "vfx_wing_gust_r"]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_bone(f"vfx_wing_gust_{tag}", [9.0 * sgn, 15.0, -9.0], parent="root")
        gx0, gx1 = _xw(sgn, 4.0, 16.0)
        asm.add_cutout_plane(
            f"vfx_wing_gust_{tag}", f"gust_arc_{tag}",
            [gx0, 8.0, -10.525], [gx1, 21.0, -10.475],
            plane_axis="z", profile="slash_crescent_ribbon", material="cyan_glow",
            origin=[9.0 * sgn, 15.0, -10.5], rotation=[16.0, -28.0 * sgn, -18.0 * sgn],
            emissive_tip=True, flip_u=(sgn < 0),
        )

    asm.add_bone("hitbox", [0.0, 14.0, 0.0], parent="root")

    # 5 Full Commercial Animations (Exact BB 4.10 signs, synchronized wrist keyframes -> ZERO V-void!)
    # 1. idle (2.4s proud breathing stance)
    idle_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 2.4)
    idle_t["torso"] = [kf_rot(0.0, -1.5, 0.0, 0.0), kf_rot(1.2, 2.0, 0.0, 0.0), kf_rot(2.4, -1.5, 0.0, 0.0)]
    idle_t["neck_1"] = [kf_rot(0.0, 2.0, -4.0, 0.0), kf_rot(1.3, -2.5, 4.0, 0.0), kf_rot(2.4, 2.0, -4.0, 0.0)]
    idle_t["neck_2"] = [kf_rot(0.0, -2.0, -3.0, 0.0), kf_rot(1.4, 2.5, 3.0, 0.0), kf_rot(2.4, -2.0, -3.0, 0.0)]
    idle_t["head"] = [kf_rot(0.0, 2.0, -6.0, -2.0), kf_rot(1.5, -2.5, 6.0, 2.0), kf_rot(2.4, 2.0, -6.0, -2.0)]
    idle_t["lower_beak"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 6.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"crest_{tag}"] = [kf_rot(0.0, 0.0, 0.0, -4.0 * sgn), kf_rot(1.35, 0.0, 0.0, 6.0 * sgn), kf_rot(2.4, 0.0, 0.0, -4.0 * sgn)]
        idle_t[f"wing_shoulder_{tag}"] = [kf_rot(0.0, 0.0, -10.0 * sgn, 8.0 * sgn), kf_rot(1.2, 0.0, -14.0 * sgn, 14.0 * sgn), kf_rot(2.4, 0.0, -10.0 * sgn, 8.0 * sgn)]
        idle_t[f"wing_arm_{tag}"] = [kf_rot(0.0, 0.0, -8.0 * sgn, 6.0 * sgn), kf_rot(1.35, 0.0, -12.0 * sgn, 10.0 * sgn), kf_rot(2.4, 0.0, -8.0 * sgn, 6.0 * sgn)]
        idle_t[f"wing_wrist_{tag}"] = [kf_rot(0.0, 0.0, 6.0 * sgn, -6.0 * sgn), kf_rot(1.50, 0.0, 10.0 * sgn, -10.0 * sgn), kf_rot(2.4, 0.0, 6.0 * sgn, -6.0 * sgn)]
    for idx, bn in enumerate(("tail_1", "tail_2", "tail_3", "tail_tuft")):
        t_m = oac.snap_tick(1.10 + idx * 0.15)
        amp = 8.0 + idx * 3.0
        idle_t[bn] = [kf_rot(0.0, -3.0, -amp, 0.0), kf_rot(t_m, 4.0, amp, 0.0), kf_rot(2.4, -3.0, -amp, 0.0)]
    asm.add_animation("idle", "loop", 2.4, idle_t, snapping=20)

    # 2. walk (1.2s quadruped diagonal trot with root_bounce ~ 0.055 * H)
    walk_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.2)
    walk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.3, 0.0, 1.55, 0.0),
        kf_pos(0.6, 0.0, 0.0, 0.0), kf_pos(0.9, 0.0, 1.55, 0.0), kf_pos(1.2, 0.0, 0.0, 0.0),
        kf_rot(0.0, 3.0, -3.0, -3.0), kf_rot(0.6, 3.0, 3.0, 3.0), kf_rot(1.2, 3.0, -3.0, -3.0),
    ]
    walk_t["torso"] = [kf_rot(0.0, -2.0, 3.0, 2.0), kf_rot(0.65, -2.0, -3.0, -2.0), kf_rot(1.2, -2.0, 3.0, 2.0)]
    walk_t["neck_1"] = [kf_rot(0.0, 4.0, 0.0, 0.0), kf_rot(0.65, -4.0, 0.0, 0.0), kf_rot(1.2, 4.0, 0.0, 0.0)]
    walk_t["head"] = [kf_rot(0.0, -4.0, 0.0, 0.0), kf_rot(0.75, 4.0, 0.0, 0.0), kf_rot(1.2, -4.0, 0.0, 0.0)]
    for tag, phase in (("fl", 1.0), ("br", 1.0), ("fr", -1.0), ("bl", -1.0)):
        walk_t[f"{tag}_thigh"] = [kf_rot(0.0, -24.0 * phase, 0.0, 0.0), kf_rot(0.6, 22.0 * phase, 0.0, 0.0), kf_rot(1.2, -24.0 * phase, 0.0, 0.0)]
        walk_t[f"{tag}_shin"] = [kf_rot(0.0, 14.0 * phase, 0.0, 0.0), kf_rot(0.7, -10.0 * phase, 0.0, 0.0), kf_rot(1.2, 14.0 * phase, 0.0, 0.0)]
        walk_t[f"{tag}_foot"] = [kf_rot(0.0, 8.0 * phase, 0.0, 0.0), kf_rot(0.8, -8.0 * phase, 0.0, 0.0), kf_rot(1.2, 8.0 * phase, 0.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        walk_t[f"wing_shoulder_{tag}"] = [kf_rot(0.0, 0.0, -10.0 * sgn, 8.0 * sgn), kf_rot(0.6, 0.0, -16.0 * sgn, 18.0 * sgn), kf_rot(1.2, 0.0, -10.0 * sgn, 8.0 * sgn)]
        walk_t[f"wing_arm_{tag}"] = [kf_rot(0.0, 0.0, -6.0 * sgn, 6.0 * sgn), kf_rot(0.7, 0.0, -10.0 * sgn, 12.0 * sgn), kf_rot(1.2, 0.0, -6.0 * sgn, 6.0 * sgn)]
        walk_t[f"wing_wrist_{tag}"] = [kf_rot(0.0, 0.0, 6.0 * sgn, -6.0 * sgn), kf_rot(0.8, 0.0, 10.0 * sgn, -10.0 * sgn), kf_rot(1.2, 0.0, 6.0 * sgn, -6.0 * sgn)]
    for idx, bn in enumerate(("tail_1", "tail_2", "tail_3", "tail_tuft")):
        walk_t[bn] = [kf_rot(0.0, -4.0, -10.0 - idx * 3.0, 0.0), kf_rot(oac.snap_tick(0.55 + idx * 0.10), 4.0, 10.0 + idx * 3.0, 0.0), kf_rot(1.2, -4.0, -10.0 - idx * 3.0, 0.0)]
    asm.add_animation("walk", "loop", 1.2, walk_t, snapping=20)

    # 3. attack: Diving Talon Swoop & Wing-Gust Roar (2.6s: crouch -> majestic rearing roar with wide feathered wings!)
    atk_t: AnimTracks = {}
    atk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(0.75, 0.0, 0.15, 0.6),
        kf_pos(1.05, 0.0, 3.8, -1.2),
        kf_pos(1.50, 0.0, 3.6, -1.0),
        kf_pos(2.10, 0.0, 0.3, 0.0),
        kf_pos(2.6, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.75, -6.0, 0.0, 0.0),
        kf_rot(1.05, 18.0, 0.0, 0.0),
        kf_rot(1.50, 16.0, 0.0, 0.0),
        kf_rot(2.10, -3.0, 0.0, 0.0),
        kf_rot(2.6, 0.0, 0.0, 0.0),
    ]
    atk_t["torso"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.75, -6.0, 0.0, 0.0),
        kf_rot(1.05, 12.0, 0.0, 0.0),
        kf_rot(1.50, 11.0, 0.0, 0.0),
        kf_rot(2.10, -3.0, 0.0, 0.0),
        kf_rot(2.6, 0.0, 0.0, 0.0),
    ]
    atk_t["neck_1"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -10.0, 0.0, 0.0),
        kf_rot(1.05, 16.0, 0.0, 0.0), kf_rot(1.50, 14.0, 0.0, 0.0),
        kf_rot(2.15, -4.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
    ]
    atk_t["head"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, -8.0, 0.0, 0.0),
        kf_rot(1.10, 14.0, 0.0, 0.0), kf_rot(1.55, 12.0, 0.0, 0.0),
        kf_rot(2.20, -3.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
    ]
    atk_t["lower_beak"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 4.0, 0.0, 0.0),
        kf_rot(1.05, 34.0, 0.0, 0.0), kf_rot(1.55, 30.0, 0.0, 0.0),
        kf_rot(2.15, 0.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
    ]
    # Forelegs rake proudly forward-and-up during rear; hindlegs plant solidly!
    for tag, sgn in (("fl", 1.0), ("fr", -1.0)):
        atk_t[f"{tag}_thigh"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -14.0, 0.0, 0.0),
            kf_rot(1.05, 46.0, 0.0, -8.0 * sgn), kf_rot(1.50, 42.0, 0.0, -6.0 * sgn),
            kf_rot(2.10, -5.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
        atk_t[f"{tag}_shin"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, -10.0, 0.0, 0.0),
            kf_rot(1.10, -28.0, 0.0, 0.0), kf_rot(1.55, -24.0, 0.0, 0.0),
            kf_rot(2.15, 4.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
    for tag in ("bl", "br"):
        atk_t[f"{tag}_thigh"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 10.0, 0.0, 0.0),
            kf_rot(1.05, -16.0, 0.0, 0.0), kf_rot(1.50, -14.0, 0.0, 0.0),
            kf_rot(2.10, 3.0, 0.0, 0.0), kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
    # Synchronized 3-bone feathered wing spread & forward gust slam (ZERO V-void, majestic silhouette!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        atk_t[f"wing_shoulder_{tag}"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.75, 4.0, -24.0 * sgn, 26.0 * sgn),
            kf_rot(1.05, -8.0, 18.0 * sgn, -10.0 * sgn),
            kf_rot(1.50, -6.0, 16.0 * sgn, -8.0 * sgn),
            kf_rot(2.10, 3.0, -6.0 * sgn, 6.0 * sgn),
            kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
        atk_t[f"wing_arm_{tag}"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.80, 4.0, -12.0 * sgn, 12.0 * sgn),
            kf_rot(1.10, -6.0, 14.0 * sgn, -10.0 * sgn),
            kf_rot(1.55, -5.0, 12.0 * sgn, -8.0 * sgn),
            kf_rot(2.15, 3.0, -5.0 * sgn, 5.0 * sgn),
            kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
        atk_t[f"wing_wrist_{tag}"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.85, 2.0, -6.0 * sgn, -8.0 * sgn),
            kf_rot(1.15, -4.0, 12.0 * sgn, -8.0 * sgn),
            kf_rot(1.60, -4.0, 10.0 * sgn, -6.0 * sgn),
            kf_rot(2.20, 2.0, -4.0 * sgn, 4.0 * sgn),
            kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
        atk_t[f"vfx_wing_gust_{tag}"] = _pulse_vfx_track(
            0.90, 1.15, 1.65, 2.15, 2.6, peak_scale=(1.15, 1.15, 1.15),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 20.0 * sgn, -12.0 * sgn),
            pos_start=(0.0, 0.0, 0.0), pos_peak=(2.5 * sgn, 3.0, -5.0),
        )
    for idx, bn in enumerate(("tail_1", "tail_2", "tail_3", "tail_tuft")):
        lag = idx * 0.10
        atk_t[bn] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(oac.snap_tick(0.75 + lag), -10.0, 0.0, 0.0),
            kf_rot(oac.snap_tick(1.05 + lag), 16.0, 10.0, 0.0),
            kf_rot(oac.snap_tick(1.50 + lag), 14.0, 8.0, 0.0),
            kf_rot(2.6, 0.0, 0.0, 0.0),
        ]
    asm.add_animation("attack", "loop", 2.6, atk_t, snapping=20)

    # 4. skill_cast (2.0s majestic wing spread roar)
    cast_t: AnimTracks = {}
    cast_t["torso"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, -10.0, 0.0, 0.0), kf_rot(1.30, -10.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    cast_t["head"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -18.0, 0.0, 0.0), kf_rot(1.35, -18.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    cast_t["lower_beak"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 28.0, 0.0, 0.0), kf_rot(1.35, 26.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cast_t[f"wing_shoulder_{tag}"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, 0.0, -18.0 * sgn, 26.0 * sgn), kf_rot(1.30, 0.0, -16.0 * sgn, 24.0 * sgn), kf_rot(2.0, 0.0, 0.0, 0.0)]
        cast_t[f"wing_arm_{tag}"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 0.0, -10.0 * sgn, 14.0 * sgn), kf_rot(1.40, 0.0, -8.0 * sgn, 12.0 * sgn), kf_rot(2.0, 0.0, 0.0, 0.0)]
        cast_t[f"wing_wrist_{tag}"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.90, 0.0, 8.0 * sgn, -10.0 * sgn), kf_rot(1.50, 0.0, 6.0 * sgn, -8.0 * sgn), kf_rot(2.0, 0.0, 0.0, 0.0)]
        cast_t[f"vfx_wing_gust_{tag}"] = _pulse_vfx_track(0.55, 0.85, 1.35, 1.80, 2.0, peak_scale=(1.1, 1.1, 1.1))
    asm.add_animation("skill_cast", "loop", 2.0, cast_t, snapping=20)

    # 5. death (1.6s grounded rest curl staying cleanly above y=0)
    death_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.6)
    death_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.8, 0.0, -0.4, 0.0), kf_pos(1.6, 0.0, -0.9, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.8, 4.0, 0.0, 6.0), kf_rot(1.6, 8.0, 0.0, 12.0),
    ]
    death_t["head"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.8, 12.0, 0.0, 0.0), kf_rot(1.6, 22.0, 0.0, 0.0)]
    asm.add_animation("death", "hold_on_last_frame", 1.6, death_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 3. Astral Butterfly Blade 3D (Razor-Tapered Starlight Longsword + 0.0v Butterfly Guard)
# ---------------------------------------------------------------------------


def build_astral_butterfly_blade_3d(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Sleek razor-tapered starlight-sapphire & gold longsword with 0.0v butterfly-wing crossguard."""
    pal: Dict[str, str] = {
        "astral_steel": "#E3ECFA",
        "astral_steel_mid": "#9FB7DF",
        "astral_sapphire": "#2858B8",
        "astral_starlight": "#6EEBFF",
        "astral_violet": "#7A58D6",
        "astral_gold": "#ECC256",
        "astral_gold_dark": "#B5842A",
        "astral_grip": "#252044",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "astral_butterfly_blade_3d",
        theme="celestial_gold",
        accent_material="astral_gold",
        gem_material="cyan_glow",
        palette_override=pal,
        force_square_atlas=True,
        use_physics_anim=False,
    )

    # Every structural cube uses strictly single-axis rotation in {-45, -22.5, 0, 22.5, 45}
    # and inflate == 0.0, inside Vanilla MC [-16, 32] bounds!
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("weapon", [8.0, 11.0, 8.0], parent="root")
    asm.add_bone("crossguard", [8.0, 10.6, 8.0], parent="weapon")
    asm.add_bone("blade", [8.0, 11.4, 8.0], parent="weapon")
    asm.add_bone("tassel_ribbon_1", [8.0, 1.4, 8.0], parent="weapon")
    asm.add_bone("tassel_ribbon_2", [8.0, -0.4, 8.0], parent="tassel_ribbon_1")

    # 1. Diamond Sapphire Pommel + Articulated Silk Tassel Ribbon (welded, zero floating!)
    asm.add_cube("weapon", "pommel_gem", [7.35, 0.6, 7.35], [8.65, 2.3, 8.65], origin=[8.0, 1.45, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow", detail="magma_core")
    asm.add_cube("weapon", "pommel_cup", [7.08, 1.9, 7.08], [8.92, 3.1, 8.92], origin=[8.0, 2.5, 8.0], rotation=[0.0, 22.5, 0.0], material="astral_gold", detail="armor_trim")
    asm.add_cube("tassel_ribbon_1", "tassel_knot", [7.55, -0.4, 7.55], [8.45, 1.6, 8.45], origin=[8.0, 1.4, 8.0], material="astral_violet")
    asm.add_cutout_plane(
        "tassel_ribbon_1", "tassel_silk_up",
        [7.15, -1.2, 7.975], [8.85, 1.3, 8.025],
        plane_axis="z", profile="tattered_shroud", material="astral_starlight",
        origin=[8.0, 1.4, 8.0], emissive_tip=True,
    )
    asm.add_cube("tassel_ribbon_2", "tassel_bead", [7.62, -2.0, 7.62], [8.38, -0.1, 8.38], origin=[8.0, -0.4, 8.0], material="astral_gold")
    asm.add_cutout_plane(
        "tassel_ribbon_2", "tassel_silk_lo",
        [7.25, -3.4, 8.095], [8.75, -0.3, 8.145],
        plane_axis="z", profile="tail_flame_tuft", material="astral_violet",
        origin=[8.0, -0.4, 8.12], emissive_tip=True,
    )

    # 2. Slender Faceted Royal-Indigo Leather Grip with Gold Wire Rings
    asm.add_cube("weapon", "grip_lo", [7.35, 2.8, 7.35], [8.65, 5.6, 8.65], material="astral_grip", detail="grip_wrap")
    asm.add_cube("weapon", "grip_ring_1", [7.05, 5.1, 7.05], [8.95, 6.1, 8.95], origin=[8.0, 5.6, 8.0], rotation=[0.0, 45.0, 0.0], material="astral_gold")
    asm.add_cube("weapon", "grip_mid", [7.38, 5.7, 7.38], [8.62, 8.3, 8.62], material="astral_grip", detail="grip_wrap")
    asm.add_cube("weapon", "grip_ring_2", [7.02, 7.8, 7.02], [8.98, 8.8, 8.98], origin=[8.0, 8.3, 8.0], rotation=[0.0, 22.5, 0.0], material="astral_gold_dark")
    asm.add_cube("weapon", "grip_hi", [7.32, 8.4, 7.32], [8.68, 10.9, 8.68], material="astral_grip", detail="grip_wrap")

    # 3. Delicate Sculpted Butterfly-Wing Crossguard with 0.0v Translucent Filigree Wings!
    asm.add_cube("crossguard", "guard_heart_frame", [7.24, 10.02, 7.36], [8.76, 11.58, 8.64], origin=[8.0, 10.8, 8.0], rotation=[0.0, 0.0, 45.0], material="astral_gold", detail="armor_trim")
    asm.add_cube("crossguard", "guard_sapphire_gem", [7.35, 10.12, 6.95], [8.65, 11.48, 9.05], origin=[8.0, 10.8, 8.0], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        # Upper golden sweeping wing frame + 0.0v translucent sapphire butterfly upper wing (distinct Z -> 0 z-fight!)
        z_up = 7.88 if sgn > 0 else 8.12
        z_lo = 7.76 if sgn > 0 else 8.24
        ux0, ux1 = _xw(sgn, 0.35, 4.9)
        asm.add_cube(
            "crossguard", f"guard_rib_up_{tag}",
            [8.0 + ux0, 10.55, 7.64], [8.0 + ux1, 11.65, 8.36],
            origin=[8.0 + 0.8 * sgn, 11.1, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="astral_gold", detail="armor_trim",
        )
        wx0, wx1 = _xw(sgn, 0.5, 6.2)
        asm.add_cutout_plane(
            "crossguard", f"butterfly_wing_up_{tag}",
            [8.0 + wx0, 10.6, z_up - 0.025], [8.0 + wx1, 15.2, z_up + 0.025],
            plane_axis="z", profile="feather_primary", material="astral_starlight",
            origin=[8.0 + 1.0 * sgn, 11.2, z_up], rotation=[0.0, 0.0, 22.5 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )
        lx0, lx1 = _xw(sgn, 0.35, 3.8)
        asm.add_cube(
            "crossguard", f"guard_rib_lo_{tag}",
            [8.0 + lx0, 9.65, 7.68], [8.0 + lx1, 10.55, 8.32],
            origin=[8.0 + 0.7 * sgn, 10.1, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="astral_gold_dark",
        )
        hx0, hx1 = _xw(sgn, 0.45, 4.7)
        asm.add_cutout_plane(
            "crossguard", f"butterfly_wing_lo_{tag}",
            [8.0 + hx0, 7.4, z_lo - 0.025], [8.0 + hx1, 10.8, z_lo + 0.025],
            plane_axis="z", profile="sakura_blossom_sprig", material="astral_violet",
            origin=[8.0 + 0.9 * sgn, 10.1, z_lo], rotation=[0.0, 0.0, -22.5 * sgn],
            flip_u=(sgn < 0), flip_v=True, emissive_tip=True,
        )

    # 4. Sleek Razor-Tapered Starlight Longsword Blade (welded into grip_hi -> cmp=1, 0 z-fights!)
    blade_tiers = [
        ("blade_ricasso", 1.16, 10.2, 13.3, 0.44, "astral_steel_mid", "armor_plate"),
        ("blade_lower", 1.08, 12.7, 16.3, 0.39, "astral_steel", "blade_edge"),
        ("blade_mid_lo", 1.00, 15.7, 19.5, 0.34, "astral_steel", "blade_edge"),
        ("blade_mid_hi", 0.90, 18.9, 22.8, 0.29, "astral_steel", "blade_edge"),
        ("blade_upper", 0.76, 22.2, 26.0, 0.24, "astral_steel", "blade_edge"),
        ("blade_taper", 0.58, 25.4, 28.8, 0.20, "astral_steel", "blade_edge"),
        ("blade_tip", 0.36, 28.2, 31.4, 0.16, "astral_starlight", "blade_rune"),
    ]
    for cname, half_x, y0, y1, half_z, bmat, bdet in blade_tiers:
        asm.add_cube(
            "blade", cname,
            [8.0 - half_x, y0, 8.0 - half_z], [8.0 + half_x, y1, 8.0 + half_z],
            origin=[8.0, 0.5 * (y0 + y1), 8.0], material=bmat, detail=bdet,
        )
    asm.add_cube("blade", "fuller_lo", [7.58, 11.4, 7.46], [8.42, 16.0, 8.54], material="astral_sapphire", detail="blade_rune")
    asm.add_cube("blade", "fuller_mid", [7.64, 15.8, 7.50], [8.36, 21.3, 8.50], material="astral_sapphire", detail="blade_rune")
    asm.add_cube("blade", "fuller_hi", [7.72, 20.8, 7.56], [8.28, 26.3, 8.44], material="astral_starlight", detail="blade_rune")
    asm.add_cube("blade", "ricasso_collar", [7.0, 11.2, 7.40], [9.0, 12.5, 8.60], material="astral_gold", detail="armor_trim")

    # True 0.0v alpha-cutout razor edges tapering cleanly BELOW the single needle tip (0 z-fights, sharp point!)
    asm.add_cube(
        "blade", "blade_needle_apex",
        [7.78, 29.8, 7.88], [8.22, 31.8, 8.12],
        origin=[8.0, 30.8, 8.0], rotation=[0.0, 0.0, 45.0],
        material="cyan_glow", detail="magma_core",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        zr_lo = 7.96 if sgn > 0 else 8.04
        zr_hi = 7.88 if sgn > 0 else 8.12
        ex0, ex1 = _xw(sgn, 0.65, 1.72)
        asm.add_cutout_plane(
            "blade", f"razor_edge_lo_{tag}",
            [8.0 + ex0, 12.2, zr_lo - 0.025], [8.0 + ex1, 20.6, zr_lo + 0.025],
            plane_axis="z", profile="blade_razor_edge", material="astral_starlight",
            origin=[8.0 + 1.15 * sgn, 16.4, zr_lo], flip_u=(sgn < 0), emissive_tip=True,
        )
        tx0, tx1 = _xw(sgn, 0.35, 1.28)
        asm.add_cutout_plane(
            "blade", f"razor_edge_hi_{tag}",
            [8.0 + tx0, 20.0, zr_hi - 0.025], [8.0 + tx1, 27.6, zr_hi + 0.025],
            plane_axis="z", profile="blade_razor_edge", material="astral_starlight",
            origin=[8.0 + 0.8 * sgn, 23.8, zr_hi], flip_u=(sgn < 0), emissive_tip=True,
        )

    # Subtle blade-edge star glint (compact 1.6v cards tightly anchored on blade tip & guard heart)
    glint_anchors = [
        (8.0, 31.0, 8.0, 0.0),
        (8.8, 24.2, 8.0, 22.5),
        (8.0, 10.8, 7.12, -45.0),
    ]
    _, sparkle_tracks = owp.add_twinkle_sparkle_glints(
        asm,
        parent_bone="blade",
        anchor_points=glint_anchors,
        palette_rgb=(188, 244, 255),
        card_size=1.55,
        material="cyan_glow",
    )

    # Clean Weapon Animations ONLY: idle_gleam + slash_glint_showcase (4-phase cleave + tassel wave!)
    idle_map: AnimTracks = {
        "weapon": [
            kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.5, 0.0, 0.7, 0.0),
            kf_pos(1.0, 0.0, 1.3, 0.0), kf_pos(1.5, 0.0, 0.7, 0.0), kf_pos(2.0, 0.0, 0.0, 0.0),
            kf_rot(0.0, 0.0, -8.0, -3.0), kf_rot(0.5, 2.5, 4.0, 1.5),
            kf_rot(1.0, -2.5, 10.0, 3.0), kf_rot(1.5, 2.0, -2.0, -1.5), kf_rot(2.0, 0.0, -8.0, -3.0),
        ],
        "tassel_ribbon_1": [kf_rot(0.0, 0.0, 0.0, -10.0), kf_rot(1.05, 0.0, 0.0, 10.0), kf_rot(2.0, 0.0, 0.0, -10.0)],
        "tassel_ribbon_2": [kf_rot(0.0, 0.0, 0.0, -14.0), kf_rot(1.25, 0.0, 0.0, 14.0), kf_rot(2.0, 0.0, 0.0, -14.0)],
    }
    for bn, kfs in sparkle_tracks.get("idle_gleam", {}).items():
        idle_map[bn] = kfs
    asm.add_animation("idle_gleam", "loop", 2.0, idle_map, snapping=20)

    slash_map: AnimTracks = {
        "weapon": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.55, 0.0, 2.0, 1.2),
            kf_pos(0.75, 0.0, 0.4, -2.2),
            kf_pos(1.05, 0.0, 0.5, -2.0),
            kf_pos(1.45, 0.0, 0.9, -0.4),
            kf_pos(1.8, 0.0, 0.0, 0.0),
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.55, 12.0, -34.0, -24.0),
            kf_rot(0.75, -16.0, 44.0, 30.0),
            kf_rot(1.05, -14.0, 42.0, 28.0),
            kf_rot(1.45, 5.0, -8.0, -5.0),
            kf_rot(1.8, 0.0, 0.0, 0.0),
        ],
        "tassel_ribbon_1": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.60, 0.0, 0.0, 26.0),
            kf_rot(0.85, 0.0, 0.0, -36.0), kf_rot(1.20, 0.0, 0.0, -30.0),
            kf_rot(1.8, 0.0, 0.0, 0.0),
        ],
        "tassel_ribbon_2": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, 0.0, 0.0, 34.0),
            kf_rot(0.95, 0.0, 0.0, -46.0), kf_rot(1.30, 0.0, 0.0, -38.0),
            kf_rot(1.8, 0.0, 0.0, 0.0),
        ],
    }
    for bn, kfs in sparkle_tracks.get("slash_glint_showcase", {}).items():
        slash_map[bn] = kfs
    asm.add_animation("slash_glint_showcase", "loop", 1.8, slash_map, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 4. Sakura Spirit Lantern Scene (Front-Facing Torii Gate + Sakura Tree + Koi Pond)
# ---------------------------------------------------------------------------


def build_sakura_spirit_lantern_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Front-facing Japanese torii gate & gnarled cherry blossom tree over a glowing koi stone lantern pond."""
    pal: Dict[str, str] = {
        "torii_vermilion": "#CC2B2B",
        "torii_ebony": "#26212A",
        "sakura_bark": "#523A2E",
        "sakura_pink": "#FFA8CC",
        "sakura_deep": "#E86C9C",
        "moss_stone": "#6E7D6C",
        "stone_dark": "#4B544F",
        "pond_teal": "#2AAEC0",
        "koi_orange": "#FF762E",
        "shrine_gold": "#E6B84C",
        "shrine_white": "#F4F2F6",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "sakura_spirit_lantern_scene",
        theme="celestial_gold",
        accent_material="shrine_gold",
        gem_material="gold_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # All geometry faces -Z so yaw=34 deg displays the inviting shrine arch front!
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("pond_base", [0.0, 1.2, 0.0], parent="root")

    # 1. Sculpted Terraced Moss-Stone Garden Base & Turquoise Koi Pond (staggered Y -> 0 z-fights & max_cube <= 7%)
    asm.add_cube("pond_base", "terrace_west_fore", [-13.5, 0.0, -10.0], [-1.5, 2.2, 0.8], origin=[-7.5, 1.1, -4.6], material="moss_stone")
    asm.add_cube("pond_base", "terrace_west_aft", [-13.3, 0.12, -0.4], [-1.7, 2.34, 10.5], origin=[-7.5, 1.23, 5.05], material="moss_stone")
    asm.add_cube("pond_base", "terrace_east_fore", [1.5, 0.04, -10.0], [13.5, 2.24, 0.8], origin=[7.5, 1.14, -4.6], material="moss_stone")
    asm.add_cube("pond_base", "terrace_east_aft", [1.7, 0.16, -0.4], [13.3, 2.38, 10.5], origin=[7.5, 1.27, 5.05], material="moss_stone")
    asm.add_cube("pond_base", "terrace_back", [-4.5, 0.24, 2.0], [4.5, 2.52, 11.2], origin=[0.0, 1.38, 6.6], material="stone_dark")
    asm.add_cube("pond_base", "terrace_front", [-4.5, 0.20, -10.8], [4.5, 2.02, -5.8], origin=[0.0, 1.11, -8.3], material="stone_dark")
    asm.add_cube("pond_base", "pond_water_surface", [-6.4, 0.85, -6.6], [6.4, 1.88, 3.4], origin=[0.0, 1.36, -1.6], material="pond_teal")
    # Stepping stones bridging front edge (distinct Y offsets -> 0 z-fights)
    for idx, (sx, sz) in enumerate(((-2.4, -7.8), (0.2, -6.2), (2.8, -7.6))):
        yo = idx * 0.08
        asm.add_cube("pond_base", f"step_stone_{idx}", [sx - 1.5, 1.58 + yo, sz - 1.3], [sx + 1.5, 2.52 + yo, sz + 1.3], origin=[sx, 2.05 + yo, sz], rotation=[0.0, 18.0 * idx, 0.0], material="stone_dark")
    # 0.0v Lily pads & floating blossoms on pond surface (cleanly between pond y=1.88 and terrace y=2.20!)
    for idx, (lx, lz) in enumerate(((-3.8, -4.2), (3.6, -3.4), (-2.2, 1.2), (2.4, -0.4))):
        yp = 1.94 + idx * 0.03
        asm.add_cutout_plane(
            "pond_base", f"pond_blossom_{idx}",
            [lx - 1.8, yp - 0.025, lz - 1.8], [lx + 1.8, yp + 0.025, lz + 1.8],
            plane_axis="y", profile="sakura_blossom_sprig", material="sakura_pink" if idx % 2 == 0 else "moss_stone",
            origin=[lx, yp, lz], rotation=[0.0, idx * 65.0, 0.0],
        )

    # 2. Two Articulated Swimming Koi Fish gliding smoothly in the pond!
    for kname, kx, kz, kyaw in (("koi_a", -2.2, -2.6, 24.0), ("koi_b", 2.4, -1.0, -140.0)):
        asm.add_bone(kname, [kx, 1.95, kz], parent="pond_base", rotation=[0.0, kyaw, 0.0])
        asm.add_cube(kname, f"{kname}_body", [kx - 0.72, 1.45, kz - 1.55], [kx + 0.72, 2.45, kz + 1.25], origin=[kx, 1.95, kz], material="koi_orange")
        asm.add_cube(kname, f"{kname}_mark", [kx - 0.52, 2.1, kz - 1.1], [kx + 0.52, 2.6, kz + 0.45], origin=[kx, 2.35, kz - 0.3], material="shrine_white")
        asm.add_bone(f"{kname}_tail", [kx, 1.95, kz + 1.15], parent=kname)
        asm.add_cube(f"{kname}_tail", f"{kname}_tail_stem", [kx - 0.42, 1.62, kz + 0.9], [kx + 0.42, 2.28, kz + 2.15], origin=[kx, 1.95, kz + 1.15], material="koi_orange")
        asm.add_cutout_plane(
            f"{kname}_tail", f"{kname}_tail_fin",
            [kx - 0.025, 1.35, kz + 1.65], [kx + 0.025, 2.75, kz + 3.45],
            plane_axis="x", profile="dorsal_fin_crest", material="shrine_white",
            origin=[kx, 1.95, kz + 1.8],
        )

    # 3. Grand Front-Facing Vermilion Torii Gate (facing -Z!)
    asm.add_bone("torii_arch", [0.0, 2.0, -1.8], parent="pond_base")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px = 7.4 * sgn
        asm.add_cube("torii_arch", f"torii_base_{tag}", [px - 1.85, 1.6, -3.65], [px + 1.85, 4.4, 0.05], origin=[px, 3.0, -1.8], material="torii_ebony")
        asm.add_cube("torii_arch", f"torii_pillar_lo_{tag}", [px - 1.35, 3.8, -3.15], [px + 1.35, 12.2, -0.45], origin=[px, 8.0, -1.8], material="torii_vermilion")
        asm.add_cube("torii_arch", f"torii_pillar_hi_{tag}", [px - 1.25, 11.6, -3.05], [px + 1.25, 20.6, -0.55], origin=[px, 16.1, -1.8], material="torii_vermilion")
        asm.add_cube("torii_arch", f"torii_collar_{tag}", [px - 1.55, 18.8, -3.35], [px + 1.55, 20.2, -0.25], origin=[px, 19.5, -1.8], material="torii_ebony")
    # Lower crossbeam (nuki) + Upper curved lintel (kasagi) + black ebony cap
    asm.add_cube("torii_arch", "torii_nuki_l", [-10.2, 16.4, -2.55], [0.4, 18.2, -1.05], origin=[-4.9, 17.3, -1.8], material="torii_vermilion")
    asm.add_cube("torii_arch", "torii_nuki_r", [-0.4, 16.52, -2.44], [10.2, 18.08, -1.16], origin=[4.9, 17.3, -1.8], material="torii_vermilion")
    asm.add_cube("torii_arch", "torii_kasagi_mid", [-9.2, 20.1, -3.15], [9.2, 21.8, -0.45], origin=[0.0, 20.95, -1.8], material="torii_vermilion")
    asm.add_cube("torii_arch", "torii_cap_mid", [-9.6, 21.3, -3.45], [9.6, 22.8, -0.15], origin=[0.0, 22.05, -1.8], material="torii_ebony")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wx0, wx1 = _xw(sgn, 8.4, 12.6)
        asm.add_cube("torii_arch", f"torii_wing_{tag}", [wx0, 20.5, -3.25], [wx1, 22.6, -0.35], origin=[9.0 * sgn, 21.4, -1.8], rotation=[0.0, 0.0, 16.0 * sgn], material="torii_ebony")
    # Central shrine plaque (gakuzuka) + 0.0v hanging paper shide talismans
    asm.add_cube("torii_arch", "torii_plaque", [-1.65, 17.6, -2.85], [1.65, 20.6, -0.95], origin=[0.0, 19.1, -1.9], material="torii_ebony")
    asm.add_cube("torii_arch", "torii_plaque_gold", [-1.15, 18.1, -3.05], [1.15, 20.1, -2.35], origin=[0.0, 19.1, -2.7], material="shrine_gold", detail="armor_trim")
    for idx, sx in enumerate((-4.2, -2.0, 2.0, 4.2)):
        asm.add_cutout_plane(
            "torii_arch", f"torii_shide_{idx}",
            [sx - 0.85, 13.6, -1.825], [sx + 0.85, 16.9, -1.775],
            plane_axis="z", profile="feather_primary", material="shrine_white",
            origin=[sx, 16.5, -1.8], rotation=[0.0, 0.0, 6.0 if idx % 2 == 0 else -6.0],
        )

    # 4. Glowing Stone Lantern (Toro) on front-right moss bank
    asm.add_bone("toro_lantern", [9.2, 2.0, -6.2], parent="pond_base")
    asm.add_cube("toro_lantern", "toro_foot", [7.3, 1.6, -8.1], [11.1, 3.6, -4.3], origin=[9.2, 2.6, -6.2], rotation=[0.0, 45.0, 0.0], material="stone_dark")
    asm.add_cube("toro_lantern", "toro_post", [8.1, 3.2, -7.3], [10.3, 7.8, -5.1], origin=[9.2, 5.5, -6.2], material="moss_stone")
    asm.add_cube("toro_lantern", "toro_tray", [7.2, 7.2, -8.2], [11.2, 8.8, -4.2], origin=[9.2, 8.0, -6.2], rotation=[0.0, 45.0, 0.0], material="stone_dark")
    asm.add_cube("toro_lantern", "toro_firebox", [7.95, 8.4, -7.45], [10.45, 11.4, -4.95], origin=[9.2, 9.9, -6.2], material="gold_glow", detail="magma_core")
    asm.add_cube("toro_lantern", "toro_roof_lo", [6.8, 11.0, -8.6], [11.6, 12.6, -3.8], origin=[9.2, 11.8, -6.2], rotation=[0.0, 45.0, 0.0], material="moss_stone")
    asm.add_cube("toro_lantern", "toro_roof_hi", [7.8, 12.2, -7.6], [10.6, 13.7, -4.8], origin=[9.2, 12.95, -6.2], material="stone_dark")
    asm.add_cube("toro_lantern", "toro_finial", [8.6, 13.4, -6.8], [9.8, 15.0, -5.6], origin=[9.2, 14.2, -6.2], rotation=[0.0, 45.0, 0.0], material="shrine_gold")

    # 5. Gnarled Cherry Blossom Tree arching over the Torii Gate & Pond + 0.0v Hanging Blossom Streamers!
    asm.add_bone("sakura_trunk", [-8.2, 2.0, 6.2], parent="pond_base")
    asm.add_cube("sakura_trunk", "trunk_root_flare", [-11.2, 1.6, 3.2], [-5.2, 5.2, 9.2], origin=[-8.2, 3.4, 6.2], rotation=[0.0, 30.0, 0.0], material="sakura_bark")
    asm.add_cube("sakura_trunk", "trunk_lower", [-10.2, 4.6, 4.2], [-6.2, 12.4, 8.2], origin=[-8.2, 8.5, 6.2], rotation=[-12.0, 0.0, -14.0], material="sakura_bark")
    asm.add_cube("sakura_trunk", "trunk_upper", [-8.8, 11.4, 2.4], [-4.6, 20.6, 6.4], origin=[-6.7, 16.0, 4.4], rotation=[-16.0, 0.0, -22.0], material="sakura_bark")
    # Sweeping gnarled boughs arching across the skyline
    asm.add_cube("sakura_trunk", "bough_main", [-6.2, 19.2, 0.8], [5.8, 22.8, 4.4], origin=[-0.2, 21.0, 2.6], rotation=[0.0, 12.0, 14.0], material="sakura_bark")
    asm.add_cube("sakura_trunk", "bough_left", [-12.6, 17.8, 1.2], [-5.2, 21.0, 4.6], origin=[-8.9, 19.4, 2.9], rotation=[0.0, -14.0, -18.0], material="sakura_bark")

    # Sculpted layered cherry blossom canopy clouds (balanced cluster volumes <= 7.2%)
    asm.add_bone("canopy_crown", [-2.0, 22.8, 2.4], parent="sakura_trunk")
    canopy_clouds = [
        ("cloud_c_lo", [-6.8, 21.4, -2.0], [1.6, 25.0, 5.4], [0.0, 14.0, 0.0], "sakura_pink"),
        ("cloud_c_hi", [-6.2, 24.4, -1.6], [2.2, 27.8, 5.8], [0.0, -10.0, 0.0], "sakura_deep"),
        ("cloud_l", [-13.8, 19.6, -1.6], [-5.8, 25.4, 5.6], [0.0, -18.0, -8.0], "sakura_deep"),
        ("cloud_r", [0.8, 21.8, -1.4], [9.2, 27.0, 5.2], [0.0, 22.0, 8.0], "sakura_pink"),
        ("cloud_top", [-5.0, 26.4, -0.4], [4.2, 30.6, 4.8], [0.0, 8.0, 0.0], "sakura_pink"),
        ("cloud_fore", [-6.6, 20.8, -5.2], [1.8, 25.2, -0.4], [10.0, 0.0, 0.0], "sakura_deep"),
    ]
    for cname, fxyz, txyz, crot, cmat in canopy_clouds:
        ctr = [0.5 * (fxyz[i] + txyz[i]) for i in range(3)]
        asm.add_cube("canopy_crown", cname, fxyz, txyz, origin=ctr, rotation=crot, material=cmat)

    # 4 Articulated Hanging Sakura Blossom Chains (`sakura_ribbon_1..4_a -> _b`) carrying lush 0.0v sprigs!
    streamer_anchors = [
        (-10.4, 20.6, 1.6),
        (-3.6, 21.6, -3.4),
        (3.8, 22.4, -0.4),
        (7.4, 22.0, 2.4),
    ]
    for s_idx, (sx, sy, sz) in enumerate(streamer_anchors, start=1):
        b_a = f"sakura_ribbon_{s_idx}_a"
        b_b = f"sakura_ribbon_{s_idx}_b"
        asm.add_bone(b_a, [sx, sy, sz], parent="canopy_crown")
        asm.add_cube(b_a, f"{b_a}_twig", [sx - 0.45, sy - 3.8, sz - 0.45], [sx + 0.45, sy + 0.6, sz + 0.45], origin=[sx, sy, sz], material="sakura_bark")
        asm.add_cutout_plane(
            b_a, f"{b_a}_sprig_z",
            [sx - 2.6, sy - 5.2, sz - 0.025], [sx + 2.6, sy + 0.4, sz + 0.025],
            plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
            origin=[sx, sy, sz], rotation=[0.0, 18.0 * s_idx, 0.0], emissive_tip=False,
        )
        asm.add_cutout_plane(
            b_a, f"{b_a}_sprig_x",
            [sx - 0.025, sy - 5.0, sz - 2.6], [sx + 0.025, sy + 0.4, sz + 2.6],
            plane_axis="x", profile="sakura_blossom_sprig", material="sakura_deep",
            origin=[sx, sy, sz], rotation=[0.0, 18.0 * s_idx, 0.0], emissive_tip=False,
        )
        by = sy - 3.6
        asm.add_bone(b_b, [sx, by, sz], parent=b_a)
        asm.add_cube(b_b, f"{b_b}_bud", [sx - 0.38, by - 3.2, sz - 0.38], [sx + 0.38, by + 0.5, sz + 0.38], origin=[sx, by, sz], material="sakura_deep")
        asm.add_cutout_plane(
            b_b, f"{b_b}_cascade_z",
            [sx - 2.4, by - 4.8, sz - 0.025], [sx + 2.4, by + 0.4, sz + 0.025],
            plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
            origin=[sx, by, sz], rotation=[0.0, -24.0 * s_idx, 0.0], emissive_tip=True,
        )
        asm.add_cutout_plane(
            b_b, f"{b_b}_cascade_x",
            [sx - 0.025, by - 4.6, sz - 2.4], [sx + 0.025, by + 0.4, sz + 2.4],
            plane_axis="x", profile="sakura_blossom_sprig", material="sakura_pink",
            origin=[sx, by, sz], rotation=[0.0, -24.0 * s_idx, 0.0], emissive_tip=True,
        )

    # Transient Softly Drifting Sakura Petal Swirl VFX (cascading during skill_breeze!)
    vfx_bones = ["vfx_petal_drift"]
    asm.add_bone("vfx_petal_drift", [0.0, 14.0, -1.0], parent="root")
    for idx in range(4):
        ang = idx * 90.0 + 30.0
        rad = math.radians(ang)
        px = 7.8 * math.cos(rad)
        pz = -1.0 + 6.4 * math.sin(rad)
        py = 8.0 + idx * 3.0
        asm.add_cutout_plane(
            "vfx_petal_drift", f"drifting_petal_{idx}",
            [px - 2.4, py - 2.2, pz - 0.025], [px + 2.4, py + 2.2, pz + 0.025],
            plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
            origin=[px, py, pz], rotation=[12.0, ang, -14.0], emissive_tip=True,
        )

    asm.add_bone("hitbox", [0.0, 14.0, 0.0], parent="root")

    # Animations: idle (2.6s serene spring breeze) + skill_breeze (2.8s 4-phase sakura wind bloom!)
    idle_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 2.6)
    idle_t["canopy_crown"] = [kf_rot(0.0, -1.5, 0.0, -2.5), kf_rot(1.3, 1.5, 0.0, 2.5), kf_rot(2.6, -1.5, 0.0, -2.5)]
    idle_t["koi_a"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.3, 1.2, 0.0, 0.9), kf_pos(2.6, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, -8.0, 0.0), kf_rot(1.3, 0.0, 10.0, 0.0), kf_rot(2.6, 0.0, -8.0, 0.0),
    ]
    idle_t["koi_a_tail"] = [kf_rot(0.0, 0.0, -18.0, 0.0), kf_rot(1.45, 0.0, 18.0, 0.0), kf_rot(2.6, 0.0, -18.0, 0.0)]
    idle_t["koi_b"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.3, -1.1, 0.0, -0.8), kf_pos(2.6, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 8.0, 0.0), kf_rot(1.3, 0.0, -10.0, 0.0), kf_rot(2.6, 0.0, 8.0, 0.0),
    ]
    idle_t["koi_b_tail"] = [kf_rot(0.0, 0.0, 18.0, 0.0), kf_rot(1.45, 0.0, -18.0, 0.0), kf_rot(2.6, 0.0, 18.0, 0.0)]
    for s_idx in range(1, 5):
        t_a = oac.snap_tick(1.15 + (s_idx % 2) * 0.15)
        t_b = oac.snap_tick(t_a + 0.20)
        idle_t[f"sakura_ribbon_{s_idx}_a"] = [kf_rot(0.0, -4.0, 0.0, -7.0), kf_rot(t_a, 5.0, 0.0, 9.0), kf_rot(2.6, -4.0, 0.0, -7.0)]
        idle_t[f"sakura_ribbon_{s_idx}_b"] = [kf_rot(0.0, -6.0, 0.0, -10.0), kf_rot(t_b, 8.0, 0.0, 14.0), kf_rot(2.6, -6.0, 0.0, -10.0)]
    asm.add_animation("idle", "loop", 2.6, idle_t, snapping=20)

    breeze_t: AnimTracks = {}
    breeze_t["canopy_crown"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, -2.0, 0.0, -3.5),
        kf_rot(1.10, 2.5, 0.0, 5.5),
        kf_rot(1.60, 2.0, 0.0, 5.0),
        kf_rot(2.25, -1.0, 0.0, -2.0),
        kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    for s_idx in range(1, 5):
        breeze_t[f"sakura_ribbon_{s_idx}_a"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.80, -6.0, 0.0, -12.0),
            kf_rot(1.10, 12.0, 0.0, 34.0),
            kf_rot(1.60, 11.0, 0.0, 32.0),
            kf_rot(2.25, -4.0, 0.0, -8.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ]
        breeze_t[f"sakura_ribbon_{s_idx}_b"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.95, -8.0, 0.0, -16.0),
            kf_rot(1.25, 16.0, 0.0, 44.0),
            kf_rot(1.75, 14.0, 0.0, 40.0),
            kf_rot(2.40, -5.0, 0.0, -10.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ]
    breeze_t["koi_a"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.90, 1.2, 0.12, 0.6),
        kf_pos(1.40, 2.2, 0.25, 1.4), kf_pos(2.10, 1.0, 0.08, 0.8), kf_pos(2.8, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.05, -6.0, 22.0, 0.0),
        kf_rot(1.60, 6.0, -18.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    breeze_t["koi_a_tail"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.05, 0.0, -28.0, 0.0),
        kf_rot(1.45, 0.0, 28.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    breeze_t["koi_b"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.4, -1.6, 0.1, -1.2), kf_pos(2.8, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.4, 0.0, -18.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0),
    ]
    breeze_t["koi_b_tail"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.55, 0.0, 24.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0)]
    breeze_t["vfx_petal_drift"] = _pulse_vfx_track(
        0.70, 1.05, 2.05, 2.60, 2.8, peak_scale=(1.18, 1.18, 1.18),
        rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 180.0, 0.0),
        pos_start=(0.0, 4.0, 0.0), pos_peak=(0.0, -1.5, 0.0),
    )
    asm.add_animation("skill_breeze", "loop", 2.8, breeze_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 5. Phoenix Rebirth Supernova Kill Effect (MEG R4.2 Dual-Rig + 0.0v Feather Vortex)
# ---------------------------------------------------------------------------


def build_phoenix_rebirth_supernova_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """MEG R4.2 dual-rig Kill Effect: solar rune -> 0.0v fiery feather vortex -> radiant firebird burst."""
    pal: Dict[str, str] = {
        "victim_slate": "#6C7A96",
        "victim_tunic": "#39496E",
        "victim_boot": "#273046",
        "solar_gold": "#F0BC42",
        "solar_amber": "#FF8E24",
        "phoenix_crimson": "#D82B2B",
        "phoenix_flare": "#FFE278",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "phoenix_rebirth_supernova_kfx",
        theme="volcanic_obsidian",
        accent_material="solar_amber",
        gem_material="gold_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # --- RIG A: MEG R4.2 Victim Dummy Root (`body_grey` + `phead_victim`), 100% CSG-welded ---
    asm.add_bone("body_grey", [0.0, 12.0, 0.0], parent=None)
    asm.add_cube("body_grey", "victim_pelvis", [-3.3, 11.2, -1.9], [3.3, 14.4, 1.9], origin=[0.0, 12.8, 0.0], material="victim_tunic")
    asm.add_inflate_trim(
        "body_grey", "victim_belt",
        [-3.3, 11.2, -1.9], [3.3, 14.4, 1.9],
        inflate=0.24, material="solar_gold", origin=[0.0, 12.8, 0.0], detail="armor_trim",
    )

    asm.add_bone("v_torso", [0.0, 14.0, 0.0], parent="body_grey", rotation=[2.0, 0.0, 0.0])
    asm.add_cube("v_torso", "victim_abdomen", [-3.05, 13.4, -1.62], [3.05, 16.4, 1.62], origin=[0.0, 14.9, 0.0], material="victim_tunic")
    asm.add_cube("v_torso", "victim_chest_lo", [-3.55, 15.9, -2.05], [3.55, 18.6, 2.05], origin=[0.0, 17.25, 0.0], material="victim_tunic", detail="armor_plate")
    asm.add_cube("v_torso", "victim_chest_hi", [-3.35, 18.1, -1.92], [3.35, 20.6, 1.92], origin=[0.0, 19.35, 0.0], material="victim_tunic", detail="armor_plate")
    asm.add_inflate_trim(
        "v_torso", "victim_cuirass_trim",
        [-3.05, 13.4, -1.62], [3.05, 16.4, 1.62],
        inflate=0.16, material="solar_gold", origin=[0.0, 14.9, 0.0], detail="armor_trim",
    )
    asm.add_cube("v_torso", "victim_chest_bevel", [-2.7, 16.4, -2.5], [2.7, 19.8, 1.4], origin=[0.0, 18.1, -0.55], rotation=[0.0, 0.0, 45.0], material="victim_slate")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 1.7, 4.3)
        asm.add_cube("v_torso", f"victim_pauldron_{tag}", [px0, 18.6, -2.25], [px1, 21.1, 2.25], origin=[3.0 * sgn, 19.85, 0.0], rotation=[0.0, 0.0, -14.0 * sgn], material="victim_slate", detail="armor_plate")

    # 2-bone Victim Cloak with 0.0v tattered hem
    asm.add_bone("v_cloak_up", [0.0, 19.8, 1.9], parent="v_torso", rotation=[-4.0, 0.0, 0.0])
    asm.add_cube("v_cloak_up", "cloak_up_plate", [-2.85, 12.6, 1.65], [2.85, 20.2, 2.55], origin=[0.0, 19.8, 1.9], rotation=[-8.0, 0.0, 0.0], material="victim_boot")
    asm.add_bone("v_cloak_lo", [0.0, 13.0, 2.9], parent="v_cloak_up", rotation=[-5.0, 0.0, 0.0])
    asm.add_cube("v_cloak_lo", "cloak_lo_plate", [-2.55, 7.0, 2.35], [2.55, 13.8, 3.35], origin=[0.0, 13.0, 2.9], rotation=[-10.0, 0.0, 0.0], material="victim_tunic")
    asm.add_cutout_plane(
        "v_cloak_lo", "cloak_hem_fringe",
        [-2.6, 3.8, 2.825], [2.6, 8.2, 2.875],
        plane_axis="z", profile="tattered_shroud", material="victim_boot",
        origin=[0.0, 7.6, 2.85], rotation=[-10.0, 0.0, 0.0],
    )

    asm.add_bone("v_neck", [0.0, 20.5, 0.0], parent="v_torso", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("v_neck", "victim_neck_plug", [-1.5, 19.6, -1.5], [1.5, 21.8, 1.5], origin=[0.0, 20.5, 0.0], material="warm_skin")

    asm.add_bone("phead_victim", [0.0, 21.4, 0.0], parent="v_neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("phead_victim", "victim_jaw_half", [-2.82, 21.0, -2.75], [2.82, 24.2, 2.82], origin=[0.0, 22.6, 0.04], material="warm_skin", detail="visor_face")
    asm.add_cube("phead_victim", "victim_brow_half", [-2.92, 23.75, -2.85], [2.92, 26.9, 2.92], origin=[0.0, 25.32, 0.04], material="victim_slate", detail="armor_plate")
    asm.add_cube("phead_victim", "victim_brow_ridge", [-2.75, 24.4, -4.25], [2.75, 25.8, -2.5], origin=[0.0, 25.1, -3.38], rotation=[14.0, 0.0, 0.0], material="solar_gold")
    asm.add_cube("phead_victim", "victim_eye_socket", [-2.4, 22.75, -3.15], [2.4, 24.06, -2.35], origin=[0.0, 23.4, -2.75], material="victim_boot")
    asm.add_cube("phead_victim", "victim_helm_cap", [-2.55, 26.0, -2.55], [2.55, 27.9, 2.55], origin=[0.0, 26.95, 0.0], rotation=[0.0, 45.0, 0.0], material="solar_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.78, 1.82)
        asm.add_cube("phead_victim", f"v_eye_{tag}", [ex0, 23.0, -3.32], [ex1, 24.0, -2.65], origin=[1.3 * sgn, 23.5, -2.98], material="gold_glow", detail="magma_core")

    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax = 4.5 * sgn
        asm.add_bone(f"v_arm_{tag}", [ax, 19.4, 0.0], parent="v_torso", rotation=[0.0, 0.0, -8.0 * sgn])
        s0, s1 = _xw(sgn, 3.1, 5.9)
        asm.add_cube(f"v_arm_{tag}", f"v_arm_up_{tag}", [s0, 15.2, -1.45], [s1, 20.1, 1.45], origin=[ax, 19.4, 0.0], material="victim_tunic")
        asm.add_bone(f"v_forearm_{tag}", [ax, 15.5, 0.0], parent=f"v_arm_{tag}", rotation=[-10.0, 0.0, 0.0])
        asm.add_cube(f"v_forearm_{tag}", f"v_arm_lo_{tag}", [s0 + 0.15, 11.7, -1.35], [s1 - 0.15, 16.0, 1.35], origin=[ax, 15.5, 0.0], material="victim_slate")
        asm.add_bone(f"v_hand_{tag}", [ax, 11.9, 0.0], parent=f"v_forearm_{tag}", rotation=[-6.0, 0.0, 0.0])
        asm.add_cube(f"v_hand_{tag}", f"v_gauntlet_{tag}", [s0 + 0.28, 9.8, -1.2], [s1 - 0.28, 12.4, 1.2], origin=[ax, 11.9, 0.0], material="warm_skin")

        lx = 1.85 * sgn
        asm.add_bone(f"v_thigh_{tag}", [lx, 11.8, 0.0], parent="body_grey", rotation=[-4.0, 0.0, 0.0])
        asm.add_cube(f"v_thigh_{tag}", f"v_leg_up_{tag}", [lx - 1.22, 6.2, -1.5], [lx + 1.22, 12.6, 1.5], origin=[lx, 11.8, 0.0], material="victim_slate")
        asm.add_bone(f"v_shin_{tag}", [lx, 6.6, 0.0], parent=f"v_thigh_{tag}", rotation=[6.0, 0.0, 0.0])
        asm.add_cube(f"v_shin_{tag}", f"v_leg_lo_{tag}", [lx - 1.15, 2.0, -1.38], [lx + 1.15, 7.2, 1.38], origin=[lx, 6.6, 0.0], material="victim_boot")
        asm.add_bone(f"v_foot_{tag}", [lx, 2.2, 0.0], parent=f"v_shin_{tag}", rotation=[-2.0, 0.0, 0.0])
        asm.add_cube(f"v_foot_{tag}", f"v_boot_{tag}", [lx - 1.32, 0.0, -2.3], [lx + 1.32, 2.7, 1.65], origin=[lx, 2.2, 0.0], material="victim_boot")

    # --- RIG B: Secondary MEG R4.2 VFX Overlay Root (`phoenix_rebirth_supernova_kfx`) ---
    vfx_root = "phoenix_rebirth_supernova_kfx"
    asm.add_bone(vfx_root, [0.0, 14.0, 0.0], parent=None)

    # Stage 1 (f08): Golden Solar Rune Circle opening beneath the victim
    asm.add_bone("solar_halo_rune", [0.0, 0.9, 0.0], parent=vfx_root)
    _add_welded_ring(
        asm, "solar_halo_rune", "solar_rune_rim",
        radius=10.2, y_bot=0.35, y_top=1.25, thickness=1.2, segments=12,
        material="solar_gold", detail="armor_trim",
    )
    _add_staggered_halo_arcs(
        asm, "solar_halo_rune", "solar_rune_arc", 0.0, 1.15, 0.0, 12.2,
        plane_axis="y", material_a="solar_gold", material_b="solar_amber", count=4, step=0.16, emissive_tip=False,
    )

    # Stage 2 (f15): Twin Continuous Welded 0.0v Fiery Feather Vortex Ribbons spiraling upward!
    for r_tag, y_off, phase0, r_mat in (("a", 0.0, 0.0, "phoenix_crimson"), ("b", 1.8, 180.0, "solar_amber")):
        bn = f"feather_halo_vortex_{r_tag}"
        asm.add_bone(bn, [0.0, 14.0, 0.0], parent=vfx_root)
        for idx in range(7):
            ang = phase0 + idx * 42.0
            rad = math.radians(ang)
            vr = 8.4 - idx * 0.48
            vx = vr * math.cos(rad)
            vz = vr * math.sin(rad)
            vy = 3.6 + y_off + idx * 4.1
            asm.add_cutout_plane(
                bn, f"vortex_feather_{r_tag}_{idx}",
                [vx - 4.6, vy - 4.0, vz - 0.025], [vx + 4.6, vy + 4.0, vz + 0.025],
                plane_axis="z", profile="vortex_flame_plume" if idx % 2 == 0 else "tail_flame_tuft",
                material=r_mat if idx % 2 == 0 else "solar_gold",
                origin=[vx, vy, vz], rotation=[16.0, -ang + 90.0, -24.0], emissive_tip=(idx in (2, 5)),
            )

    # Stage 3 (f22/f29): Miniature Radiant Firebird Silhouette bursting open above the victim!
    fb_y = 30.5
    asm.add_bone("firebird_halo_core", [0.0, fb_y, 0.0], parent=vfx_root)
    asm.add_cube("firebird_halo_core", "fb_thorax", [-2.15, fb_y - 1.9, -3.4], [2.15, fb_y + 2.1, 0.6], origin=[0.0, fb_y, -1.4], material="phoenix_crimson")
    asm.add_cube("firebird_halo_core", "fb_rump", [-1.95, fb_y - 1.7, -0.3], [1.95, fb_y + 1.9, 3.6], origin=[0.0, fb_y, 1.65], material="phoenix_crimson")
    asm.add_cube("firebird_halo_core", "fb_chest_glow", [-1.65, fb_y - 1.4, -4.1], [1.65, fb_y + 1.5, -0.8], origin=[0.0, fb_y, -2.4], material="gold_glow", detail="magma_core")
    asm.add_cube("firebird_halo_core", "fb_head", [-1.45, fb_y + 1.4, -6.4], [1.45, fb_y + 4.4, -2.6], origin=[0.0, fb_y + 2.9, -4.5], material="solar_gold")
    asm.add_cube("firebird_halo_core", "fb_beak", [-0.65, fb_y + 2.0, -8.4], [0.65, fb_y + 3.3, -5.8], origin=[0.0, fb_y + 2.65, -7.1], rotation=[16.0, 0.0, 0.0], material="phoenix_flare")
    asm.add_cutout_plane(
        "firebird_halo_core", "fb_head_crest",
        [-0.025, fb_y + 3.6, -5.2], [0.025, fb_y + 7.8, -0.8],
        plane_axis="x", profile="feather_primary", material="phoenix_flare",
        origin=[0.0, fb_y + 4.2, -3.4], rotation=[20.0, 0.0, 0.0], emissive_tip=True,
    )
    # Radiant firebird wings with layered 0.0v blazing primary feathers
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wb = f"fb_halo_wing_{tag}"
        asm.add_bone(wb, [2.0 * sgn, fb_y + 1.0, -0.5], parent="firebird_halo_core", rotation=[0.0, -12.0 * sgn, 24.0 * sgn])
        wx0, wx1 = _xw(sgn, 1.4, 9.6)
        asm.add_cube(wb, f"fb_spar_{tag}", [wx0, fb_y + 0.3, -1.6], [wx1, fb_y + 2.0, 0.4], origin=[2.0 * sgn, fb_y + 1.0, -0.5], material="solar_gold")
        fx0, fx1 = _xw(sgn, 2.0, 15.6)
        asm.add_cutout_plane(
            wb, f"fb_feathers_hi_{tag}",
            [fx0, fb_y + 0.9, -1.8], [fx1, fb_y + 0.95, 7.6],
            plane_axis="y", profile="tail_flame_tuft", material="phoenix_crimson",
            origin=[2.0 * sgn, fb_y + 1.0, -0.5], rotation=[-12.0, -8.0 * sgn, 0.0], flip_u=(sgn < 0), emissive_tip=False,
        )
        asm.add_cutout_plane(
            wb, f"fb_feathers_lo_{tag}",
            [fx0, fb_y + 0.5, -0.8], [fx1 - 1.5 * sgn, fb_y + 0.55, 9.4],
            plane_axis="y", profile="vortex_flame_plume", material="solar_amber",
            origin=[2.0 * sgn, fb_y + 0.6, -0.5], rotation=[-16.0, -18.0 * sgn, 0.0], flip_u=(sgn < 0), emissive_tip=False,
        )
    # Radiant firebird 3-plume 0.0v tail
    for idx, t_ang in enumerate((-20.0, 0.0, 20.0)):
        asm.add_cutout_plane(
            "firebird_halo_core", f"fb_tail_plume_{idx}",
            [-2.2, fb_y - 0.2 + idx * 0.14 - 0.025, 2.8], [2.2, fb_y - 0.2 + idx * 0.14 + 0.025, 13.8],
            plane_axis="y", profile="tail_flame_tuft", material="phoenix_flare" if idx == 1 else "solar_amber",
            origin=[0.0, fb_y, 3.0], rotation=[-12.0, t_ang, 0.0], emissive_tip=(idx == 1),
        )

    # Golden Supernova Burst Flash Ring (`vfx_supernova_flare`, hidden in idle_preview!)
    asm.add_bone("vfx_supernova_flare", [0.0, 22.0, 0.0], parent=vfx_root)
    _add_staggered_halo_arcs(
        asm, "vfx_supernova_flare", "supernova_ring", 0.0, 22.0, 0.0, 14.2,
        plane_axis="y", material_a="phoenix_flare", material_b="solar_amber", count=4, step=0.18, emissive_tip=False,
    )

    asm.add_bone("hitbox", [0.0, 14.0, 0.0], parent=None)

    # --- Animations: spawn (once, 3.0s, clean f08 -> f15 -> f22/f29 -> f36 [0,0,0] exit!) ---
    spawn_t: AnimTracks = {
        "body_grey": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.55, 0.0, 0.0, 0.0),
            kf_pos(1.25, 0.0, 6.8, 0.0),
            kf_pos(2.05, 0.0, 14.2, 0.0),
            kf_pos(2.70, 0.0, 16.0, 0.0),
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.60, 8.0, -10.0, 0.0),
            kf_rot(1.30, -14.0, 64.0, 0.0),
            kf_rot(2.10, -24.0, 195.0, 0.0),
            kf_rot(2.70, -30.0, 280.0, 0.0),
            kf_scale(0.0, 1.0, 1.0, 1.0),
            kf_scale(2.00, 0.96, 1.04, 0.96),
            kf_scale(2.55, 0.25, 0.35, 0.25),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
        ],
        "v_torso": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, 10.0, 0.0, 0.0), kf_rot(1.40, -14.0, 10.0, 0.0), kf_rot(2.20, -20.0, -10.0, 0.0), kf_rot(2.80, -22.0, 0.0, 0.0)],
        "v_neck": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 8.0, 0.0, 0.0), kf_rot(1.50, -12.0, 0.0, 0.0), kf_rot(2.30, -16.0, 0.0, 0.0), kf_rot(2.80, -18.0, 0.0, 0.0)],
        "phead_victim": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, 10.0, 0.0, 0.0), kf_rot(1.60, -18.0, 0.0, 0.0), kf_rot(2.40, -24.0, 0.0, 0.0), kf_rot(2.80, -26.0, 0.0, 0.0)],
        "v_cloak_up": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 8.0, 0.0, 0.0), kf_rot(1.50, 28.0, 0.0, 0.0), kf_rot(2.35, 44.0, 0.0, 0.0), kf_rot(2.80, 48.0, 0.0, 0.0)],
        "v_cloak_lo": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.90, 12.0, 0.0, 0.0), kf_rot(1.65, 38.0, 0.0, 0.0), kf_rot(2.50, 56.0, 0.0, 0.0), kf_rot(2.80, 60.0, 0.0, 0.0)],
        "v_arm_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, 16.0, 0.0, -12.0), kf_rot(1.35, -96.0, 0.0, -34.0), kf_rot(2.25, -138.0, 0.0, -22.0), kf_rot(2.80, -144.0, 0.0, -18.0)],
        "v_forearm_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 8.0, 0.0, 0.0), kf_rot(1.50, -22.0, 0.0, 0.0), kf_rot(2.40, -32.0, 0.0, 0.0), kf_rot(2.80, -34.0, 0.0, 0.0)],
        "v_arm_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, 16.0, 0.0, 12.0), kf_rot(1.35, -96.0, 0.0, 34.0), kf_rot(2.25, -138.0, 0.0, 22.0), kf_rot(2.80, -144.0, 0.0, 18.0)],
        "v_forearm_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 8.0, 0.0, 0.0), kf_rot(1.50, -22.0, 0.0, 0.0), kf_rot(2.40, -32.0, 0.0, 0.0), kf_rot(2.80, -34.0, 0.0, 0.0)],
        "v_thigh_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.30, 20.0, 0.0, -6.0), kf_rot(2.40, 28.0, 0.0, -4.0), kf_rot(2.80, 30.0, 0.0, 0.0)],
        "v_thigh_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.30, -18.0, 0.0, 6.0), kf_rot(2.40, -24.0, 0.0, 4.0), kf_rot(2.80, -26.0, 0.0, 0.0)],
        vfx_root: [
            kf_scale(0.0, 1.0, 1.0, 1.0),
            kf_scale(2.55, 1.05, 1.05, 1.05),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
        ],
        "solar_halo_rune": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.15, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.45, 1.12, 1.0, 1.12),
            kf_scale(2.40, 1.18, 1.0, 1.18),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.50, 0.0, 180.0, 0.0), kf_rot(2.85, 0.0, 360.0, 0.0),
        ],
        "feather_halo_vortex_a": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.75, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.15, 1.12, 1.15, 1.12),
            kf_scale(2.45, 1.18, 1.22, 1.18),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.80, 0.0, 320.0, 0.0), kf_rot(2.85, 0.0, 580.0, 0.0),
        ],
        "feather_halo_vortex_b": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.80, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.20, 1.08, 1.12, 1.08),
            kf_scale(2.45, 1.14, 1.18, 1.14),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.80, 0.0, -300.0, 0.0), kf_rot(2.85, 0.0, -540.0, 0.0),
        ],
        "firebird_halo_core": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.45, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.85, 1.18, 1.18, 1.18),
            kf_scale(2.45, 1.24, 1.24, 1.24),
            kf_scale(2.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.0, 0.0, 0.0, 0.0, "step"),
            kf_pos(0.0, 0.0, -4.0, 0.0), kf_pos(1.85, 0.0, 2.0, 0.0), kf_pos(2.60, 0.0, 6.5, 0.0),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.85, -14.0, 0.0, 0.0), kf_rot(2.65, -22.0, 24.0, 0.0),
        ],
        "fb_halo_wing_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.85, 0.0, 0.0, 32.0), kf_rot(2.25, 0.0, 0.0, -24.0), kf_rot(2.65, 0.0, 0.0, 28.0)],
        "fb_halo_wing_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.85, 0.0, 0.0, -32.0), kf_rot(2.25, 0.0, 0.0, 24.0), kf_rot(2.65, 0.0, 0.0, -28.0)],
        "vfx_supernova_flare": _pulse_vfx_track(
            1.70, 2.05, 2.45, 2.85, 3.0, peak_scale=(1.42, 1.42, 1.42),
            rot_start=(0.0, 0.0, 0.0), rot_end=(0.0, 220.0, 0.0),
        ),
    }
    asm.add_animation("spawn", "once", 3.0, spawn_t, snapping=20)

    # idle_preview (2.4s loop - grounded victim + solar rune + radiant firebird hovering cleanly)
    idle_t: AnimTracks = _hide_vfx_tracks(["vfx_supernova_flare"], 2.4)
    idle_t["body_grey"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.2, 0.0, 0.18, 0.0), kf_pos(2.4, 0.0, 0.0, 0.0),
        kf_rot(0.0, -2.0, -5.0, 0.0), kf_rot(1.2, -5.0, 5.0, 0.0), kf_rot(2.4, -2.0, -5.0, 0.0),
    ]
    idle_t["v_torso"] = [kf_rot(0.0, -3.0, 4.0, 0.0), kf_rot(1.3, 3.0, -4.0, 0.0), kf_rot(2.4, -3.0, 4.0, 0.0)]
    idle_t["v_neck"] = [kf_rot(0.0, -5.0, 0.0, 0.0), kf_rot(1.4, -10.0, 0.0, 0.0), kf_rot(2.4, -5.0, 0.0, 0.0)]
    idle_t["phead_victim"] = [kf_rot(0.0, -8.0, -4.0, 0.0), kf_rot(1.5, -14.0, 4.0, 0.0), kf_rot(2.4, -8.0, -4.0, 0.0)]
    idle_t["v_cloak_up"] = [kf_rot(0.0, 8.0, 0.0, 0.0), kf_rot(1.25, 20.0, 0.0, 0.0), kf_rot(2.4, 8.0, 0.0, 0.0)]
    idle_t["v_cloak_lo"] = [kf_rot(0.0, 12.0, 0.0, 0.0), kf_rot(1.45, 26.0, 0.0, 0.0), kf_rot(2.4, 12.0, 0.0, 0.0)]
    idle_t["v_arm_l"] = [kf_rot(0.0, -32.0, 0.0, -14.0), kf_rot(1.15, -48.0, 0.0, -20.0), kf_rot(2.4, -32.0, 0.0, -14.0)]
    idle_t["v_forearm_l"] = [kf_rot(0.0, -14.0, 0.0, 0.0), kf_rot(1.35, -26.0, 0.0, 0.0), kf_rot(2.4, -14.0, 0.0, 0.0)]
    idle_t["v_arm_r"] = [kf_rot(0.0, -32.0, 0.0, 14.0), kf_rot(1.15, -48.0, 0.0, 20.0), kf_rot(2.4, -32.0, 0.0, 14.0)]
    idle_t["v_forearm_r"] = [kf_rot(0.0, -14.0, 0.0, 0.0), kf_rot(1.35, -26.0, 0.0, 0.0), kf_rot(2.4, -14.0, 0.0, 0.0)]
    idle_t["solar_halo_rune"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 0.0, 180.0, 0.0), kf_rot(2.4, 0.0, 360.0, 0.0)]
    idle_t["feather_halo_vortex_a"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 0.0, 180.0, 0.0), kf_rot(2.4, 0.0, 360.0, 0.0)]
    idle_t["feather_halo_vortex_b"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 0.0, -180.0, 0.0), kf_rot(2.4, 0.0, -360.0, 0.0)]
    idle_t["firebird_halo_core"] = [kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.2, 0.0, 1.8, 0.0), kf_pos(2.4, 0.0, 0.0, 0.0)]
    idle_t["fb_halo_wing_l"] = [kf_rot(0.0, 0.0, 0.0, 18.0), kf_rot(1.2, 0.0, 0.0, -18.0), kf_rot(2.4, 0.0, 0.0, 18.0)]
    idle_t["fb_halo_wing_r"] = [kf_rot(0.0, 0.0, 0.0, -18.0), kf_rot(1.2, 0.0, 0.0, 18.0), kf_rot(2.4, 0.0, 0.0, -18.0)]
    asm.add_animation("idle_preview", "loop", 2.4, idle_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 6. Coral Leviathan Fishing Trophy (Driftwood Plinth + Iridescent Reef Sea-Dragon)
# ---------------------------------------------------------------------------


def build_coral_leviathan_fishing_trophy(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Iridescent reef sea-dragon fishing trophy over weathered driftwood & sea-crystal plinth."""
    pal: Dict[str, str] = {
        "driftwood_dark": "#4E382A",
        "driftwood_light": "#7D5E47",
        "brass_plaque": "#DBA844",
        "reef_teal": "#158B9E",
        "reef_azure": "#2DC8DB",
        "reef_coral": "#FF6A68",
        "reef_belly": "#E6F6F2",
        "reef_violet": "#7E52D8",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "coral_leviathan_fishing_trophy",
        theme="abyssal_depths",
        accent_material="brass_plaque",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("plinth_base", [0.0, 1.8, 0.0], parent="root")

    # 1. Weathered Driftwood Trophy Plinth + Engraved Brass Nameplate + Sea-Crystal Cluster (split slabs -> max_vol <= 7.5%!)
    asm.add_cube("plinth_base", "plinth_left", [-8.2, 0.0, -5.2], [0.4, 2.55, 5.2], origin=[-3.9, 1.28, 0.0], material="driftwood_dark", detail="wood_planks")
    asm.add_cube("plinth_base", "plinth_right", [-0.4, 0.12, -5.05], [8.2, 2.67, 5.05], origin=[3.9, 1.40, 0.0], material="driftwood_dark", detail="wood_planks")
    asm.add_cube("plinth_base", "plinth_bevel_l", [-7.2, 0.35, -4.4], [-0.2, 2.45, 4.4], origin=[-3.7, 1.4, 0.0], rotation=[0.0, 22.5, 0.0], material="driftwood_light", detail="wood_planks")
    asm.add_cube("plinth_base", "plinth_bevel_r", [0.2, 0.42, -4.4], [7.2, 2.52, 4.4], origin=[3.7, 1.47, 0.0], rotation=[0.0, -22.5, 0.0], material="driftwood_light", detail="wood_planks")
    asm.add_cube("plinth_base", "plinth_tier_l", [-6.8, 2.2, -4.1], [0.25, 3.9, 4.1], origin=[-3.28, 3.05, 0.0], material="driftwood_light", detail="wood_planks")
    asm.add_cube("plinth_base", "plinth_tier_r", [-0.25, 2.32, -3.95], [6.8, 4.02, 3.95], origin=[3.28, 3.17, 0.0], material="driftwood_light", detail="wood_planks")
    asm.add_cube("plinth_base", "brass_nameplate", [-3.8, 0.8, -5.65], [3.8, 2.8, -4.65], origin=[0.0, 1.8, -5.15], rotation=[-12.0, 0.0, 0.0], material="brass_plaque", detail="armor_trim")
    # Sculpted driftwood cradle posts clasping the sea-dragon's body securely (-0.8v CSG weld!)
    asm.add_cube("plinth_base", "cradle_post_fore", [-2.2, 3.4, -3.6], [2.2, 12.6, -0.6], origin=[0.0, 8.0, -2.1], rotation=[-10.0, 0.0, 0.0], material="driftwood_dark")
    asm.add_cube("plinth_base", "cradle_post_aft", [-1.9, 3.4, 1.8], [1.9, 11.4, 4.6], origin=[0.0, 7.4, 3.2], rotation=[12.0, 0.0, 0.0], material="driftwood_dark")
    asm.add_cube("plinth_base", "cradle_clasp_fore", [-2.45, 9.8, -3.9], [2.45, 11.8, -0.4], origin=[0.0, 10.8, -2.15], material="brass_plaque", detail="armor_trim")
    # Glowing aquamarine sea-crystal shards & reef coral branches on plinth corners
    crystal_specs = [
        (-5.8, -2.8, 4.8, 16.0, -18.0, "cyan_glow"),
        (-4.6, -1.8, 3.6, -10.0, -24.0, "reef_azure"),
        (5.6, -2.6, 4.5, 14.0, 20.0, "cyan_glow"),
        (4.8, 2.4, 4.2, -16.0, 16.0, "reef_coral"),
    ]
    for idx, (cx, cz, ch, rx, rz, cmat) in enumerate(crystal_specs):
        asm.add_cube("plinth_base", f"sea_crystal_{idx}", [cx - 0.85, 3.0, cz - 0.85], [cx + 0.85, 3.2 + ch, cz + 0.85], origin=[cx, 3.2, cz], rotation=[rx, 45.0, rz], material=cmat, detail="magma_core" if cmat == "cyan_glow" else "plain")
        asm.add_cutout_plane(
            "plinth_base", f"plinth_coral_fan_{idx}",
            [cx - 2.0, 3.2, cz - 0.025], [cx + 2.0, 7.8, cz + 0.025],
            plane_axis="z", profile="dorsal_fin_crest", material="reef_coral" if idx % 2 == 0 else "reef_violet",
            origin=[cx, 5.4, cz], rotation=[0.0, idx * 42.0, rz * 0.5], emissive_tip=True,
        )

    # 2. Iridescent Reef Sea-Dragon Mounted over Driftwood Cradle (`pelvis` at y=13.2)
    asm.add_bone("pelvis", [0.0, 13.2, 0.0], parent="plinth_base")
    _add_octagonal_segment(
        asm, "pelvis", "dragon_hub",
        0.0, 13.2, 0.0, 2.65, 2.45, 3.6,
        mat_core="reef_teal", mat_bevel="reef_azure",
        mat_belly="reef_belly", detail="plain", bevel_axis="z",
    )
    asm.add_cutout_plane(
        "pelvis", "hub_dorsal_veil",
        [-0.025, 14.8, -3.2], [0.025, 20.6, 3.2],
        plane_axis="x", profile="dorsal_fin_crest", material="reef_coral",
        origin=[0.0, 16.0, 0.0], emissive_tip=True,
    )

    # Twin Articulated Bioluminescent Pectoral Fin Veils (`fin_pect_l/r -> fin_pect_tip_l/r`)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fp_piv = [2.3 * sgn, 12.8, -1.2]
        asm.add_bone(f"wing_pect_{tag}", fp_piv, parent="pelvis")
        px0, px1 = _xw(sgn, 1.6, 4.8)
        asm.add_cube(f"wing_pect_{tag}", f"pect_ray_{tag}", [px0, 12.2, -1.8], [px1, 13.4, -0.5], origin=fp_piv, rotation=[0.0, 16.0 * sgn, -10.0 * sgn], material="reef_azure")
        fx0, fx1 = _xw(sgn, 2.2, 9.4)
        asm.add_cutout_plane(
            f"wing_pect_{tag}", f"pect_veil_in_{tag}",
            [fx0, 9.6, -1.225], [fx1, 15.8, -1.175],
            plane_axis="z", profile="dorsal_fin_crest", material="reef_coral",
            origin=fp_piv, rotation=[12.0, -22.0 * sgn, -10.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        ft_piv = [4.5 * sgn, 12.5, -1.4]
        asm.add_bone(f"wing_pect_tip_{tag}", ft_piv, parent=f"wing_pect_{tag}")
        tx0, tx1 = _xw(sgn, 3.8, 6.8)
        asm.add_cube(f"wing_pect_tip_{tag}", f"pect_tip_ray_{tag}", [tx0, 12.0, -1.85], [tx1, 13.0, -0.95], origin=ft_piv, rotation=[0.0, 20.0 * sgn, -14.0 * sgn], material="brass_plaque")
        tf0, tf1 = _xw(sgn, 4.2, 12.4)
        asm.add_cutout_plane(
            f"wing_pect_tip_{tag}", f"pect_veil_out_{tag}",
            [tf0, 9.2, -1.425], [tf1, 15.6, -1.375],
            plane_axis="z", profile="dorsal_fin_crest", material="reef_violet",
            origin=ft_piv, rotation=[14.0, -26.0 * sgn, -12.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )

    # Anterior S-Curved Neck & Crowned Reef Sea-Dragon Head
    neck_defs = [
        ("neck_1", "pelvis", (0.0, 14.4, -3.2), (0.0, 16.4, -5.6), 2.35, 2.15, 2.95, -24.0, 0.08),
        ("neck_2", "neck_1", (0.0, 17.8, -7.4), (0.0, 20.2, -9.2), 2.05, 1.90, 2.75, -28.0, -0.08),
    ]
    for bname, parent, piv, ctr, rx, ry, rz, pitch, x_off in neck_defs:
        asm.add_bone(bname, list(piv), parent=parent)
        asm.add_cube(bname, f"{bname}_socket", [piv[0] - rx * 0.7, piv[1] - ry * 0.65, piv[2] - 1.2], [piv[0] + rx * 0.7, piv[1] + ry * 0.65, piv[2] + 1.2], origin=list(piv), rotation=[pitch * 0.4, 0.0, 0.0], material="reef_teal")
        _add_octagonal_segment(asm, bname, bname, ctr[0], ctr[1], ctr[2], rx, ry, rz, mat_core="reef_teal", mat_bevel="reef_azure", mat_belly="reef_belly")
        asm.add_cutout_plane(
            bname, f"{bname}_veil",
            [ctr[0] + x_off - 0.025, ctr[1] + ry * 0.45, ctr[2] - rz * 0.75],
            [ctr[0] + x_off + 0.025, ctr[1] + ry + 4.4, ctr[2] + rz * 0.75],
            plane_axis="x", profile="dorsal_fin_crest", material="reef_coral",
            origin=[ctr[0] + x_off, ctr[1] + ry, ctr[2]], rotation=[pitch * 0.35, 0.0, 0.0], emissive_tip=True,
        )

    h_piv = (0.0, 21.6, -10.8)
    asm.add_bone("head", list(h_piv), parent="neck_2")
    asm.add_cube("head", "skull_core", [-2.15, 19.8, -13.4], [2.15, 23.6, -9.4], origin=list(h_piv), material="reef_teal", detail="dragon_head")
    asm.add_cube("head", "snout_upper", [-1.55, 20.6, -17.8], [1.55, 22.8, -12.6], origin=[0.0, 21.7, -15.2], rotation=[8.0, 0.0, 0.0], material="reef_azure")
    asm.add_cube("head", "snout_crest", [-0.95, 22.2, -18.4], [0.95, 23.6, -13.2], origin=[0.0, 22.9, -15.8], rotation=[12.0, 0.0, 0.0], material="brass_plaque")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 1.45, 2.35)
        asm.add_cube("head", f"eye_glow_{tag}", [ex0, 21.6, -15.0], [ex1, 22.8, -13.5], origin=[1.9 * sgn, 22.2, -14.25], material="gold_glow", detail="magma_core")
        hx0, hx1 = _xw(sgn, 1.0, 2.2)
        asm.add_cube("head", f"coral_horn_{tag}", [hx0, 22.8, -12.2], [hx1, 25.4, -7.8], origin=[1.6 * sgn, 23.6, -10.4], rotation=[26.0, 18.0 * sgn, 14.0 * sgn], material="reef_coral")
        cx0, cx1 = _xw(sgn, 1.9, 6.2)
        asm.add_cutout_plane(
            "head", f"cheek_frill_{tag}",
            [cx0, 19.6, -12.225], [cx1, 24.4, -12.175],
            plane_axis="z", profile="dorsal_fin_crest", material="reef_violet",
            origin=[2.0 * sgn, 21.8, -12.2], rotation=[0.0, -32.0 * sgn, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )
    asm.add_bone("lower_jaw", [0.0, 20.4, -12.0], parent="head")
    asm.add_cube("lower_jaw", "jaw_core", [-1.32, 19.4, -17.0], [1.32, 20.9, -11.4], origin=[0.0, 20.4, -12.0], material="reef_belly")

    # Undulating Articulated Reef Sea-Dragon Tail Coils arching dynamically above plinth!
    tail_coils = [
        ("spine_1", "pelvis", (0.0, 12.8, 3.0), (0.0, 12.4, 5.4), 2.35, 2.15, 2.95, "reef_coral"),
        ("spine_2", "spine_1", (0.0, 12.2, 7.6), (0.0, 12.6, 9.8), 2.05, 1.90, 2.75, "reef_violet"),
        ("tail_1", "spine_2", (0.0, 13.0, 11.8), (0.0, 14.2, 13.6), 1.75, 1.65, 2.55, "reef_coral"),
        ("tail_2", "tail_1", (0.0, 15.2, 15.2), (0.0, 16.8, 16.6), 1.45, 1.40, 2.35, "reef_azure"),
        ("tail_3", "tail_2", (0.0, 17.8, 17.8), (0.0, 19.4, 18.8), 1.15, 1.12, 2.15, "reef_violet"),
    ]
    for idx, (bname, parent, piv, ctr, rx, ry, rz, fmat) in enumerate(tail_coils):
        asm.add_bone(bname, list(piv), parent=parent)
        asm.add_cube(bname, f"{bname}_socket", [piv[0] - rx * 0.62, piv[1] - ry * 0.54, piv[2] - 0.95], [piv[0] + rx * 0.62, piv[1] + ry * 0.54, piv[2] + 0.95], origin=list(piv), rotation=[14.0, 0.0, 0.0], material="reef_teal")
        _add_octagonal_segment(asm, bname, bname, ctr[0], ctr[1], ctr[2], rx, ry, rz, mat_core="reef_teal", mat_bevel="reef_azure", mat_belly="reef_belly")
        x_off = 0.08 if idx % 2 == 0 else -0.08
        asm.add_cutout_plane(
            bname, f"{bname}_veil",
            [ctr[0] + x_off - 0.025, ctr[1] + ry * 0.4, ctr[2] - rz * 0.75],
            [ctr[0] + x_off + 0.025, ctr[1] + ry + 4.2 - idx * 0.25, ctr[2] + rz * 0.75],
            plane_axis="x", profile="dorsal_fin_crest", material=fmat,
            origin=[ctr[0] + x_off, ctr[1] + ry, ctr[2]], emissive_tip=True,
        )

    # Grand Sweeping 0.0v Caudal Coral Fin Fan
    asm.add_bone("tail_fin", [0.0, 20.6, 19.6], parent="tail_3")
    asm.add_cube("tail_fin", "tail_fin_stem", [-0.72, 19.8, 18.8], [0.72, 21.4, 22.4], origin=[0.0, 20.6, 19.6], material="brass_plaque")
    asm.add_cutout_plane(
        "tail_fin", "tail_veil_upper",
        [0.14, 20.4, 19.8], [0.19, 27.6, 26.8],
        plane_axis="x", profile="dorsal_fin_crest", material="reef_coral",
        origin=[0.0, 20.6, 19.6], rotation=[-14.0, 0.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "tail_fin", "tail_veil_lower",
        [-0.19, 14.2, 19.8], [-0.14, 20.8, 26.6],
        plane_axis="x", profile="feather_primary", material="reef_violet",
        origin=[0.0, 20.6, 19.6], rotation=[16.0, 0.0, 0.0], flip_v=True, emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 14.0, 0.0], parent="root")

    # Animations: idle (2.4s living-trophy shimmer) + attack (2.4s 4-phase bioluminescent veil surge!)
    tail_chain = ("spine_1", "spine_2", "tail_1", "tail_2", "tail_3", "tail_fin")

    idle_t: AnimTracks = {}
    idle_t["pelvis"] = [kf_rot(0.0, 1.5, -3.5, -1.5), kf_rot(1.2, -1.5, 3.5, 1.5), kf_rot(2.4, 1.5, -3.5, -1.5)]
    idle_t["neck_1"] = [kf_rot(0.0, 3.0, 4.0, 0.0), kf_rot(1.3, -3.0, -4.0, 0.0), kf_rot(2.4, 3.0, 4.0, 0.0)]
    idle_t["neck_2"] = [kf_rot(0.0, -2.5, 5.0, 0.0), kf_rot(1.4, 2.5, -5.0, 0.0), kf_rot(2.4, -2.5, 5.0, 0.0)]
    idle_t["head"] = [kf_rot(0.0, 2.0, -5.0, 0.0), kf_rot(1.5, -3.0, 5.0, 0.0), kf_rot(2.4, 2.0, -5.0, 0.0)]
    idle_t["lower_jaw"] = [kf_rot(0.0, 2.0, 0.0, 0.0), kf_rot(1.2, 10.0, 0.0, 0.0), kf_rot(2.4, 2.0, 0.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"wing_pect_{tag}"] = [kf_rot(0.0, 0.0, -8.0 * sgn, -6.0 * sgn), kf_rot(1.15, 0.0, 12.0 * sgn, 8.0 * sgn), kf_rot(2.4, 0.0, -8.0 * sgn, -6.0 * sgn)]
        idle_t[f"wing_pect_tip_{tag}"] = [kf_rot(0.0, 0.0, -10.0 * sgn, -4.0 * sgn), kf_rot(1.35, 0.0, 14.0 * sgn, 10.0 * sgn), kf_rot(2.4, 0.0, -10.0 * sgn, -4.0 * sgn)]
    for idx, bn in enumerate(tail_chain):
        t_m = oac.snap_tick(1.05 + idx * 0.15)
        amp = 6.0 + idx * 2.5
        idle_t[bn] = [kf_rot(0.0, -2.0, -amp, 0.0), kf_rot(min(2.25, t_m), 2.5, amp, 0.0), kf_rot(2.4, -2.0, -amp, 0.0)]
    asm.add_animation("idle", "loop", 2.4, idle_t, snapping=20)

    atk_t: AnimTracks = {}
    atk_t["pelvis"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, -5.0, -8.0, 0.0),
        kf_rot(0.95, 10.0, 12.0, 0.0), kf_rot(1.35, 9.0, 11.0, 0.0),
        kf_rot(1.90, -3.0, -4.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["neck_1"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, -10.0, 0.0, 0.0),
        kf_rot(0.95, 18.0, 0.0, 0.0), kf_rot(1.35, 16.0, 0.0, 0.0),
        kf_rot(1.90, -4.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["neck_2"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -8.0, 0.0, 0.0),
        kf_rot(1.00, 16.0, 0.0, 0.0), kf_rot(1.40, 14.0, 0.0, 0.0),
        kf_rot(1.95, -4.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["head"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, -8.0, 0.0, 0.0),
        kf_rot(1.05, 14.0, 0.0, 0.0), kf_rot(1.45, 12.0, 0.0, 0.0),
        kf_rot(2.00, -3.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["lower_jaw"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, 4.0, 0.0, 0.0),
        kf_rot(0.95, 36.0, 0.0, 0.0), kf_rot(1.40, 32.0, 0.0, 0.0),
        kf_rot(1.95, 0.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        atk_t[f"wing_pect_{tag}"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, 0.0, -24.0 * sgn, -16.0 * sgn),
            kf_rot(0.95, 0.0, 34.0 * sgn, 26.0 * sgn), kf_rot(1.35, 0.0, 32.0 * sgn, 24.0 * sgn),
            kf_rot(1.90, 0.0, -8.0 * sgn, -6.0 * sgn), kf_rot(2.4, 0.0, 0.0, 0.0),
        ]
        atk_t[f"wing_pect_tip_{tag}"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 0.0, -26.0 * sgn, -18.0 * sgn),
            kf_rot(1.05, 0.0, 38.0 * sgn, 28.0 * sgn), kf_rot(1.45, 0.0, 36.0 * sgn, 26.0 * sgn),
            kf_rot(2.00, 0.0, -8.0 * sgn, -6.0 * sgn), kf_rot(2.4, 0.0, 0.0, 0.0),
        ]
    for idx, bn in enumerate(tail_chain):
        lag = idx * 0.08
        atk_t[bn] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(oac.snap_tick(0.70 + lag), -8.0, -14.0 - idx * 2.0, 0.0),
            kf_rot(oac.snap_tick(0.95 + lag), 12.0, 18.0 + idx * 3.0, 0.0),
            kf_rot(oac.snap_tick(1.35 + lag), 11.0, 16.0 + idx * 3.0, 0.0),
            kf_rot(2.4, 0.0, 0.0, 0.0),
        ]
    asm.add_animation("attack", "loop", 2.4, atk_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# Builder Registry & Export / R8 Craft / Render / Judge Pipeline
# ---------------------------------------------------------------------------


BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], obs.StudioAssembler]] = {
    "celestial_nine_tailed_empress_boss": build_celestial_nine_tailed_empress_boss,
    "stormwing_griffin_mount": build_stormwing_griffin_mount,
    "astral_butterfly_blade_3d": build_astral_butterfly_blade_3d,
    "sakura_spirit_lantern_scene": build_sakura_spirit_lantern_scene,
    "phoenix_rebirth_supernova_kfx": build_phoenix_rebirth_supernova_kfx,
    "coral_leviathan_fishing_trophy": build_coral_leviathan_fishing_trophy,
}


def build_feathered_asset(
    asset_id: str,
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    if asset_id not in BUILDERS:
        raise KeyError(f"Unknown v7.7 feathered asset_id: {asset_id!r}")
    return BUILDERS[asset_id](palette_override)


def generate_feathered_asset(
    asset_id: str,
    out_dir: Path | str,
    *,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
    run_judge: bool = True,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Build, collapse 0.0v alpha planes, apply R8 craft, export, render, and audit."""
    spec = FEATHERED_V77_SPECS[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    asm = build_feathered_asset(asset_id, palette_override=palette_override)
    bb_doc, albedo_bytes, emissive_bytes = asm.build_dict()

    # 1. Collapse all cutout_profile elements into exact 0.0v double-sided alpha-cutout planes!
    collapsed_planes = _collapse_cutout_planes_to_zero_v(bb_doc, asm)

    # 2. Apply R8 Motion Craft & Uniform Texel Density (before flipbook embedding on weapons!)
    is_kfx = spec.meg_role == "killeffect"
    target_td = 2.0 if spec.has_anim_texture else None
    bb_doc = oac.enhance_motion_and_texel_craft(
        bb_doc,
        repack_uvs=True,
        add_follow_through=True,
        add_root_weight=(not is_kfx),
        soften_planes=False,
        target_td=target_td,
    )

    pre_flipbook_craft = oac.audit_motion_and_texel_craft(bb_doc)

    mcmeta_path: Optional[Path] = None
    mc_json_path: Optional[Path] = None
    mc_json_val: Optional[Dict[str, Any]] = None

    if spec.has_anim_texture:
        # Pad normalized atlas to square power-of-2 so MC .mcmeta flipbook frames are strictly square
        _pad_bbmodel_textures_square(bb_doc)
        albedo_bytes, emissive_bytes = _extract_texture_bytes(bb_doc, albedo_bytes, emissive_bytes)

        if spec.has_mc_json:
            tex_ref = f"{obs.NAMESPACE}:item/{asset_id}"
            mc_doc = _bbmodel_to_mc_item_json(bb_doc, tex_ref, obs.WEAPON_DISPLAY_TRANSFORMS)
            mc_json_val = validate_mc_3d_item_json(mc_doc, label=asset_id)
            mc_json_path = base_dir / f"{asset_id}.json"
            mc_json_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

        strip_a, strip_e, mcmeta_bytes = owp.build_glossy_sheen_flipbook(
            albedo_bytes,
            emissive_bytes,
            frames=8,
            sheen_rgb=(210, 248, 255),
            frametime=2,
        )
        bb_doc = owp.embed_flipbook_into_bbmodel(bb_doc, strip_a, strip_e, frames=8, frametime=2)
        albedo_bytes = strip_a
        emissive_bytes = strip_e
        mcmeta_path = base_dir / f"{asset_id}.png.mcmeta"
        mcmeta_path.write_bytes(mcmeta_bytes)
        (base_dir / f"{asset_id}_e.png.mcmeta").write_bytes(mcmeta_bytes)
    else:
        albedo_bytes, emissive_bytes = _extract_texture_bytes(bb_doc, albedo_bytes, emissive_bytes)
        if spec.has_mc_json:
            tex_ref = f"{obs.NAMESPACE}:item/{asset_id}"
            mc_doc = _bbmodel_to_mc_item_json(bb_doc, tex_ref, obs.WEAPON_DISPLAY_TRANSFORMS)
            mc_json_val = validate_mc_3d_item_json(mc_doc, label=asset_id)
            mc_json_path = base_dir / f"{asset_id}.json"
            mc_json_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    craft_audit = oac.audit_motion_and_texel_craft(bb_doc)

    bb_path = base_dir / f"{asset_id}.bbmodel"
    albedo_path = base_dir / f"{asset_id}.png"
    emissive_path = base_dir / f"{asset_id}_e.png"

    bb_path.write_text(json.dumps(bb_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    albedo_path.write_bytes(albedo_bytes)
    emissive_path.write_bytes(emissive_bytes)

    obb = oc.audit_obb_geometry(bb_doc, model_format="bbmodel")
    meg_val: Optional[Dict[str, Any]] = None
    if spec.meg_role:
        meg_val = ope.validate_meg42_blueprint(bb_doc, expected_role=spec.meg_role)

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "family": spec.family,
        "title": spec.title,
        "archetype": spec.archetype,
        "action_clip": spec.action_clip,
        "idle_clip": spec.idle_clip,
        "action_label": spec.action_label,
        "style_school": spec.style_school,
        "bbmodel_path": str(bb_path),
        "albedo_png_path": str(albedo_path),
        "emissive_png_path": str(emissive_path),
        "mcmeta_path": str(mcmeta_path) if mcmeta_path else None,
        "mc_json_path": str(mc_json_path) if mc_json_path else None,
        "mc_json_validation": mc_json_val,
        "meg42_validation": meg_val,
        "obb_audit": obb,
        "collapsed_zero_v_planes": collapsed_planes,
        "pre_flipbook_craft": pre_flipbook_craft,
        "craft_audit": craft_audit,
    }

    if render_gifs:
        tt_gif = base_dir / f"{asset_id}_turntable.gif"
        act_gif = base_dir / f"{asset_id}_action.gif"
        contact_png = base_dir / f"{asset_id}_contact.png"
        tt_info = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip=spec.idle_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop=backdrop,
        )
        act_info = bb_renderer.render_action_gif(
            bb_path,
            act_gif,
            clip=spec.action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=16.0,
            contact_png=contact_png,
            backdrop=backdrop,
        )
        result["render"] = {
            "turntable": tt_info,
            "action": act_info,
            "turntable_gif": str(tt_gif),
            "action_gif": str(act_gif),
            "contact_png": str(contact_png),
        }

    if run_judge:
        result["judge"] = omj.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
            target_style_school=spec.style_school,
            strict_commercial=spec.strict_commercial,
        )

    return result


def stage_v77_feathered_masters(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, render, Judge v7.1 + R8 craft audit, and stage all 6 Wave v7.7 masterpieces."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in FEATHERED_V77_IDS:
        res = generate_feathered_asset(
            asset_id,
            target_dir,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop=backdrop,
            run_judge=True,
        )
        jrep = res.get("judge") or {}
        v71 = jrep.get("v71_watertight_kinematics") or {}
        obb = res.get("obb_audit") or {}
        csg = obb.get("csg_welding_audit") or {}
        meg = res.get("meg42_validation")
        mc_v = res.get("mc_json_validation")
        craft = res.get("craft_audit") or {}
        pre_craft = res.get("pre_flipbook_craft") or craft
        entries.append(
            {
                "asset_id": asset_id,
                "family": res["family"],
                "title": res["title"],
                "archetype": res["archetype"],
                "action_clip": res["action_clip"],
                "idle_clip": res["idle_clip"],
                "action_label": res["action_label"],
                "style_school": res["style_school"],
                "bbmodel_path": res["bbmodel_path"],
                "albedo_png": res["albedo_png_path"],
                "emissive_png": res["emissive_png_path"],
                "mcmeta_path": res["mcmeta_path"],
                "mc_json_path": res["mc_json_path"],
                "turntable_gif": str(target_dir / f"{asset_id}_turntable.gif"),
                "action_gif": str(target_dir / f"{asset_id}_action.gif"),
                "contact_png": str(target_dir / f"{asset_id}_contact.png"),
                "backdrop": backdrop,
                "size": gif_size,
                "judge_version": str(jrep.get("judge_version", "")),
                "judge_score": float(jrep.get("score", 0.0)),
                "judge_grade": str(jrep.get("grade", "")),
                "human_calibrated_score": float(jrep.get("human_calibrated_score", 0.0)),
                "human_grade": str(v71.get("human_grade", "")),
                "floating_cube_ratio": float(v71.get("floating_cube_ratio", csg.get("floating_cube_ratio", 0.0))),
                "welded_cube_ratio": float(v71.get("welded_cube_ratio", csg.get("welded_cube_ratio", 0.0))),
                "coplanar_zfight_pairs": int(v71.get("coplanar_zfight_pairs", obb.get("coplanar_zfight_pairs", 0))),
                "disconnected_components": int(v71.get("disconnected_components", csg.get("disconnected_components", 0))),
                "dynamic_joint_gap_max": float(v71.get("dynamic_joint_gap_max", 0.0)),
                "origin_in_socket_ratio": float(v71.get("origin_in_socket_ratio", 0.0)),
                "max_single_cube_volume_share": float(v71.get("max_single_cube_volume_share", 0.0)),
                "biomech_kinematics_score": float(v71.get("biomech_kinematics_score", 0.0)),
                "craft_score": float(craft.get("craft_score", 0.0)),
                "molang_count": int(craft.get("molang_count", 0)),
                "tick_snapped_pct": float(craft.get("tick_snapped_pct", 0.0)),
                "catmullrom_pct": float(craft.get("catmullrom_pct", 0.0)),
                "td_cv": float(pre_craft.get("td_cv", 0.0)),
                "uv_aniso_p90": float(pre_craft.get("uv_aniso_p90", 0.0)),
                "zero_thickness_plane_pct": float(craft.get("zero_thickness_plane_pct", 0.0)),
                "zero_thickness_plane_count": int(craft.get("zero_thickness_plane_count", 0)),
                "follow_through_positive_lag_pct": float(craft.get("follow_through_positive_lag_pct", 0.0)),
                "combat_4phase_velocity_ratio": float(craft.get("combat_4phase_velocity_ratio", 0.0)),
                "hitstop_plateau_detected": bool(craft.get("hitstop_plateau_detected", False)),
                "meg42_ok": bool(meg["ok"]) if isinstance(meg, Mapping) else None,
                "meg42_errors": list(meg.get("errors") or []) if isinstance(meg, Mapping) else [],
                "mc_json_ok": bool(mc_v["ok"]) if isinstance(mc_v, Mapping) else None,
                "mc_json_errors": list(mc_v.get("errors") or []) if isinstance(mc_v, Mapping) else [],
                "prescription_codes": [str(p.get("code", "")) for p in (jrep.get("prescriptions") or [])],
            }
        )

    h_scores = [e["human_calibrated_score"] for e in entries]
    c_scores = [e["judge_score"] for e in entries]
    r8_scores = [e["craft_score"] for e in entries]
    manifest = {
        "wave": "v7.7",
        "title": "Wave v7.7 6 R8-Native Alpha-Cutout Feather/Membrane Masterpieces",
        "judge_version": omj.JUDGE_VERSION,
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_human_calibrated_score": round(sum(h_scores) / max(1, len(h_scores)), 2),
        "min_human_calibrated_score": round(min(h_scores), 2) if h_scores else 0.0,
        "mean_judge_score": round(sum(c_scores) / max(1, len(c_scores)), 2),
        "min_judge_score": round(min(c_scores), 2) if c_scores else 0.0,
        "mean_craft_score": round(sum(r8_scores) / max(1, len(r8_scores)), 2),
        "min_craft_score": round(min(r8_scores), 2) if r8_scores else 0.0,
        "all_human_90_plus": all(e["human_calibrated_score"] >= 90.0 for e in entries),
        "all_craft_82_plus": all(e["craft_score"] >= 82.0 for e in entries),
        "all_grade_s": all(e["judge_grade"] == "S" for e in entries),
        "all_zero_zfight": all(e["coplanar_zfight_pairs"] == 0 for e in entries),
        "all_watertight": all(e["floating_cube_ratio"] == 0.0 and e["welded_cube_ratio"] >= 0.95 for e in entries),
        "all_dynamic_joint_clean": all(e["dynamic_joint_gap_max"] <= 0.08 for e in entries),
        "all_zero_molang_tick_snapped": all(e["molang_count"] == 0 and e["tick_snapped_pct"] == 100.0 for e in entries),
        "assets": entries,
    }
    manifest_path = target_dir / "manifest_v77_feathered.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Build, render, and audit Wave v7.7 R8 masterpieces.")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_STAGING_DIR)
    ap.add_argument("--size", type=int, default=480)
    ap.add_argument("--frames", type=int, default=36)
    ap.add_argument("--backdrop", type=str, default="auto")
    ap.add_argument("--only", type=str, default="", help="Optional single asset_id to build")
    ap.add_argument("--no-gifs", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.only:
        res = generate_feathered_asset(
            args.only,
            args.out_dir,
            render_gifs=not args.no_gifs,
            gif_size=args.size,
            gif_frames=args.frames,
            backdrop=args.backdrop,
            run_judge=True,
        )
        jrep = res.get("judge") or {}
        print(
            json.dumps(
                {
                    "asset_id": args.only,
                    "judge_score": jrep.get("score"),
                    "judge_grade": jrep.get("grade"),
                    "human_calibrated_score": jrep.get("human_calibrated_score"),
                    "v71": jrep.get("v71_watertight_kinematics"),
                    "craft_audit": res.get("craft_audit"),
                    "pre_flipbook_craft": res.get("pre_flipbook_craft"),
                    "meg42": res.get("meg42_validation"),
                    "mc_json": res.get("mc_json_validation"),
                    "prescriptions": [p.get("code") for p in (jrep.get("prescriptions") or [])],
                },
                indent=2,
            )
        )
        return 0
    manifest = stage_v77_feathered_masters(
        out_dir=args.out_dir,
        gif_size=args.size,
        gif_frames=args.frames,
        backdrop=args.backdrop,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

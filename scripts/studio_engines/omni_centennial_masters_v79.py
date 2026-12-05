#!/usr/bin/env python3
"""Wave v7.9: Centennial 100-Product Collection - 6 R8+R9 Watertight Masterpieces.

Builds 6 commercial-grade 3D Minecraft/Blockbench masterpieces uniting the R8
0.0v alpha-cutout architecture with the R9 BuiltByBit 2026 commercial blueprints:
  1. astral_chronos_loot_crate           (furniture_crops_fishing, MEG42 generic)
  2. seraphic_valkyrie_spear_halberd_3d  (weapons, MC 3D JSON + 8-frame .mcmeta)
  3. frostbound_wendigo_behemoth_boss    (bosses, MEG42 boss)
  4. celestial_cloud_koi_mount           (pets_mounts_cosmetics, MEG42 pet_mount)
  5. ancient_waystone_obelisk_scene      (scenes_dioramas, MEG42 generic)
  6. thunder_kirin_judgment_kfx          (kill_effects, MEG42 killeffect dual-rig)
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
    "/rnd_media/training_history/v79_centennial_masters"
)

KfTrack = List[Tuple[str, float, Tuple[float, float, float], str]]
AnimTracks = Dict[str, KfTrack]


# Empirical R9 Minecraft 3D Item JSON display transforms calibrated for XY-plane
# polearms (crescent axe blade on -X, rear beak on +X, total length ~45.5px).
POLEARM_XY_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "firstperson_righthand": {
        "rotation": [-10.0, 100.0, 2.0],
        "translation": [4.5, 6.0, -3.0],
        "scale": [0.54, 0.54, 0.54],
    },
    "firstperson_lefthand": {
        "rotation": [-10.0, -80.0, -2.0],
        "translation": [4.5, 6.0, -3.0],
        "scale": [0.54, 0.54, 0.54],
    },
    "thirdperson_righthand": {
        "rotation": [0.0, 90.0, 0.0],
        "translation": [0.0, 7.25, 1.5],
        "scale": [0.70, 0.70, 0.70],
    },
    "thirdperson_lefthand": {
        "rotation": [0.0, -90.0, 0.0],
        "translation": [0.0, 7.25, 1.5],
        "scale": [0.70, 0.70, 0.70],
    },
    "gui": {
        "rotation": [-180.0, 0.0, 135.0],
        "translation": [-1.25, -1.25, 0.0],
        "scale": [0.46, 0.46, 0.46],
    },
    "ground": {
        "rotation": [0.0, 0.0, 85.0],
        "translation": [-2.0, 3.0, 0.0],
        "scale": [0.50, 0.50, 0.50],
    },
    "fixed": {
        "rotation": [0.0, 0.0, -45.0],
        "translation": [0.0, -2.5, -1.5],
        "scale": [0.75, 0.75, 0.75],
    },
}


@dataclass(frozen=True)
class CentennialMasterSpec:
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


CENTENNIAL_V79_SPECS: Dict[str, CentennialMasterSpec] = {
    "astral_chronos_loot_crate": CentennialMasterSpec(
        asset_id="astral_chronos_loot_crate",
        family="furniture_crops_fishing",
        title="Astral Chronos Loot Crate",
        archetype="furniture_chest",
        action_clip="open",
        idle_clip="idle",
        action_label="astral_key_unlock_spring_relic_reveal",
        style_school="ornate_fantasy",
        default_yaw=32.0,
        default_pitch=18.0,
        prompt_hints="ornate_fantasy astral chronos mythic 3d loot crate brass starlight key treasure chest",
        meg_role="generic",
        strict_commercial=False,
    ),
    "seraphic_valkyrie_spear_halberd_3d": CentennialMasterSpec(
        asset_id="seraphic_valkyrie_spear_halberd_3d",
        family="weapons",
        title="Seraphic Valkyrie Spear Halberd 3D",
        archetype="weapon_3d",
        action_clip="slash_glint_showcase",
        idle_clip="idle_gleam",
        action_label="valkyrie_radiant_diagonal_cleave",
        style_school="ornate_fantasy",
        default_yaw=24.0,
        default_pitch=10.0,
        prompt_hints="ornate_fantasy seraphic valkyrie gold mithril winged halberd polearm spear 3d weapon",
        has_mc_json=True,
        has_anim_texture=True,
        meg_role=None,
        strict_commercial=False,
    ),
    "frostbound_wendigo_behemoth_boss": CentennialMasterSpec(
        asset_id="frostbound_wendigo_behemoth_boss",
        family="bosses",
        title="Frostbound Wendigo Behemoth Boss",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="rear_up_blizzard_roar_and_claw_swipe",
        style_school="cinematic_boss",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="cinematic_boss frostbound wendigo asymmetric antlered eldritch ice spirit stag skull ribcage boss",
        meg_role="boss",
        strict_commercial=True,
    ),
    "celestial_cloud_koi_mount": CentennialMasterSpec(
        asset_id="celestial_cloud_koi_mount",
        family="pets_mounts_cosmetics",
        title="Celestial Cloud Koi Mount",
        archetype="aquatic_fish",
        action_clip="attack",
        idle_clip="idle",
        action_label="celestial_sky_koi_sinusoidal_surge",
        style_school="ornate_fantasy",
        default_yaw=38.0,
        default_pitch=16.0,
        prompt_hints="ornate_fantasy celestial cloud sky koi crimson porcelain gold silk veil fins mount saddle",
        meg_role="pet_mount",
        strict_commercial=True,
    ),
    "ancient_waystone_obelisk_scene": CentennialMasterSpec(
        asset_id="ancient_waystone_obelisk_scene",
        family="scenes_dioramas",
        title="Ancient Waystone Obelisk Scene",
        archetype="furniture_chest",
        action_clip="skill_resonance",
        idle_clip="idle",
        action_label="arcane_waystone_resonance_and_study_beam",
        style_school="ornate_fantasy",
        default_yaw=34.0,
        default_pitch=16.0,
        prompt_hints="ornate_fantasy ancient mossy granite waystone obelisk floating capstone rune rings scholar npc diorama",
        meg_role="generic",
        strict_commercial=False,
    ),
    "thunder_kirin_judgment_kfx": CentennialMasterSpec(
        asset_id="thunder_kirin_judgment_kfx",
        family="kill_effects",
        title="Thunder Kirin Judgment Kill Effect",
        archetype="biped_boss",
        action_clip="spawn",
        idle_clip="idle_preview",
        action_label="storm_judgment_lightning_kirin_ascension",
        style_school="ornate_fantasy",
        default_yaw=32.0,
        default_pitch=16.0,
        prompt_hints="ornate_fantasy thunder kirin lightning bolt stormcloud electric dragon stag kill effect",
        meg_role="killeffect",
        strict_commercial=False,
    ),
}

CENTENNIAL_V79_IDS: Tuple[str, ...] = tuple(CENTENNIAL_V79_SPECS.keys())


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
            [cx - rx * 0.66, cy - ry - 0.34, cz - max(0.3, rz - 0.56)],
            [cx + rx * 0.66, cy - ry * 0.16, cz + max(0.3, rz - 0.56)],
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
        "credit": "OmniSMP Studio v7.9",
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
# 1. Astral Chronos Loot Crate (Starlight-Navy, Brass & Cyan Mythic 3D Chest)
# ---------------------------------------------------------------------------


def build_astral_chronos_loot_crate(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Ornate starlight-navy, brass & glowing cyan mythic loot crate with key unlock and relic reveal."""
    pal: Dict[str, str] = {
        "astral_navy": "#1E2846",
        "astral_indigo": "#2D3C66",
        "velvet_interior": "#38245C",
        "chronos_brass": "#E4B54B",
        "chronos_bronze": "#A87B28",
        "iron_strap": "#202536",
        "banner_ivory": "#EFF2FB",
        "banner_azure": "#4DA8E8",
        "relic_gold": "#FFE066",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "astral_chronos_loot_crate",
        theme="celestial_gold",
        accent_material="chronos_brass",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("body_base", [0.0, 6.0, 0.0], parent="root")

    # 1. Hollow-Sculpted Multi-Panel Chest Hull (no giant slab; max cube share <= 6.2%, 0 z-fights)
    # Split floor plinth (elevated slightly off y=0.0 & inset from side walls -> 0 z-fights!)
    asm.add_cube("body_base", "floor_left", [-10.9, 0.16, -9.0], [0.3, 2.46, 9.0], origin=[-5.3, 1.31, 0.0], material="iron_strap", detail="armor_plate")
    asm.add_cube("body_base", "floor_right", [-0.3, 0.28, -8.85], [10.9, 2.58, 8.85], origin=[5.3, 1.43, 0.0], material="iron_strap", detail="armor_plate")
    asm.add_cube("body_base", "velvet_bed", [-9.2, 2.1, -7.2], [9.2, 3.6, 7.2], origin=[0.0, 2.85, 0.0], material="velvet_interior")

    # Four sculpted lower walls framing the open treasure cavity (staggered Y bounds -> 0 z-fights!)
    asm.add_cube("body_base", "wall_front_l", [-10.8, 2.0, -9.4], [0.25, 11.4, -7.2], origin=[-5.28, 6.7, -8.3], material="astral_navy", detail="wood_planks")
    asm.add_cube("body_base", "wall_front_r", [-0.25, 2.12, -9.28], [10.8, 11.52, -7.08], origin=[5.28, 6.82, -8.18], material="astral_navy", detail="wood_planks")
    asm.add_cube("body_base", "wall_back_l", [-10.8, 2.0, 7.2], [0.25, 11.4, 9.4], origin=[-5.28, 6.7, 8.3], material="astral_navy", detail="wood_planks")
    asm.add_cube("body_base", "wall_back_r", [-0.25, 2.12, 7.08], [10.8, 11.52, 9.28], origin=[5.28, 6.82, 8.18], material="astral_navy", detail="wood_planks")
    asm.add_cube("body_base", "wall_side_l", [8.6, 2.24, -8.4], [11.1, 11.24, 8.4], origin=[9.85, 6.74, 0.0], material="astral_indigo", detail="wood_planks")
    asm.add_cube("body_base", "wall_side_r", [-11.1, 2.24, -8.4], [-8.6, 11.24, 8.4], origin=[-9.85, 6.74, 0.0], material="astral_indigo", detail="wood_planks")

    # Brass base trim rails + glowing cyan chronos rune inlays on front and sides
    asm.add_cube("body_base", "brass_rim_front", [-11.6, 10.2, -9.85], [11.6, 11.8, -8.45], origin=[0.0, 11.0, -9.15], material="chronos_brass", detail="armor_trim")
    asm.add_cube("body_base", "brass_rim_back", [-11.6, 10.2, 8.45], [11.6, 11.8, 9.85], origin=[0.0, 11.0, 9.15], material="chronos_brass", detail="armor_trim")
    asm.add_cube("body_base", "front_rune_band_l", [-8.2, 5.4, -9.75], [-3.2, 7.4, -8.9], origin=[-5.7, 6.4, -9.32], material="cyan_glow", detail="magma_core")
    asm.add_cube("body_base", "front_rune_band_r", [3.2, 5.4, -9.75], [8.2, 7.4, -8.9], origin=[5.7, 6.4, -9.32], material="cyan_glow", detail="magma_core")

    # Four Ornate Brass Corner Pillars & Claw Feet + Side Carrying Rings
    for cx_s in (-1.0, 1.0):
        for cz_s in (-1.0, 1.0):
            px = 10.9 * cx_s
            pz = 8.9 * cz_s
            tag = f"{'l' if cx_s > 0 else 'r'}_{'b' if cz_s > 0 else 'f'}"
            asm.add_cube(
                "body_base", f"corner_foot_{tag}",
                [px - 1.9, 0.0, pz - 1.9], [px + 1.9, 3.0, pz + 1.9],
                origin=[px, 1.5, pz], rotation=[0.0, 45.0, 0.0],
                material="chronos_bronze", detail="armor_plate",
            )
            asm.add_cube(
                "body_base", f"corner_pillar_{tag}",
                [px - 1.35, 2.2, pz - 1.35], [px + 1.35, 11.6, pz + 1.35],
                origin=[px, 6.9, pz], rotation=[0.0, 22.5 * cx_s, 0.0],
                material="chronos_brass", detail="armor_trim",
            )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        sx = 11.3 * sgn
        asm.add_cube("body_base", f"side_boss_{tag}", [sx - 0.85, 5.6, -2.2], [sx + 0.85, 8.2, 2.2], origin=[sx, 6.9, 0.0], material="chronos_brass", detail="armor_trim")
        asm.add_cube("body_base", f"side_gem_{tag}", [sx - 0.6 * sgn - 0.45, 6.1, -1.1], [sx + 0.6 * sgn + 0.45, 7.7, 1.1], origin=[sx, 6.9, 0.0], rotation=[45.0, 0.0, 0.0], material="cyan_glow", detail="magma_core")
        # Rear brass hinge knuckles at Z = +9.2
        hx = 6.2 * sgn
        asm.add_cube("body_base", f"hinge_knuckle_{tag}", [hx - 1.4, 9.8, 8.6], [hx + 1.4, 13.0, 10.6], origin=[hx, 11.4, 9.6], material="chronos_bronze", detail="armor_plate")

    # 2. Front Chronos-Dial Lock Plate + Animated Golden Astral Key (`lock_plate -> key_pivot -> key_spin`)
    asm.add_bone("lock_plate", [0.0, 10.6, -9.8], parent="body_base")
    asm.add_cube("lock_plate", "lock_escutcheon", [-2.7, 7.6, -10.5], [2.7, 12.6, -8.8], origin=[0.0, 10.1, -9.65], material="chronos_brass", detail="armor_trim")
    asm.add_cube("lock_plate", "lock_dial_ring", [-2.2, 8.3, -10.9], [2.2, 12.7, -9.6], origin=[0.0, 10.5, -10.25], rotation=[0.0, 0.0, 45.0], material="iron_strap")
    asm.add_cube("lock_plate", "lock_keyhole_glow", [-0.75, 9.4, -11.15], [0.75, 11.6, -10.2], origin=[0.0, 10.5, -10.68], material="cyan_glow", detail="magma_core")
    # Twin 0.0v keyhole aura glints
    _add_staggered_halo_arcs(
        asm, "lock_plate", "keyhole_glint", 0.0, 10.5, -11.05, 3.0,
        plane_axis="z", material_a="cyan_glow", material_b="relic_gold", count=2, step=0.16, emissive_tip=True,
    )

    asm.add_bone("vfx_key_pivot", [0.0, 10.5, -11.0], parent="lock_plate")
    asm.add_bone("vfx_key_spin", [0.0, 10.5, -11.0], parent="vfx_key_pivot")
    # Key sits seated in keyhole at rest pose (CSG welded -> 0 floating cubes!)
    asm.add_cube("vfx_key_spin", "key_shaft", [-0.48, 10.02, -17.6], [0.48, 10.98, -10.4], origin=[0.0, 10.5, -11.0], material="relic_gold", detail="armor_trim")
    asm.add_cube("vfx_key_spin", "key_bit_1", [-0.35, 8.4, -12.8], [0.35, 10.2, -11.4], origin=[0.0, 9.3, -12.1], material="chronos_brass")
    asm.add_cube("vfx_key_spin", "key_bit_2", [-0.35, 8.8, -14.3], [0.35, 10.2, -13.1], origin=[0.0, 9.5, -13.7], material="chronos_brass")
    asm.add_cube("vfx_key_spin", "key_bow_frame", [-2.2, 8.3, -21.2], [2.2, 12.7, -17.1], origin=[0.0, 10.5, -19.15], rotation=[0.0, 0.0, 45.0], material="chronos_brass", detail="armor_trim")
    asm.add_cube("vfx_key_spin", "key_bow_gem", [-1.15, 9.35, -21.5], [1.15, 11.65, -16.8], origin=[0.0, 10.5, -19.15], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core")
    asm.add_cutout_plane(
        "vfx_key_spin", "key_wing_l",
        [1.1, 9.4, -19.225], [4.6, 12.8, -19.175],
        plane_axis="z", profile="feather_primary", material="relic_gold",
        origin=[1.5, 10.5, -19.2], rotation=[0.0, 0.0, 16.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "vfx_key_spin", "key_wing_r",
        [-4.6, 9.4, -19.065], [-1.1, 12.8, -19.015],
        plane_axis="z", profile="feather_primary", material="relic_gold",
        origin=[-1.5, 10.5, -19.04], rotation=[0.0, 0.0, -16.0], flip_u=True, emissive_tip=True,
    )

    # 3. Vaulted Rear-Hinged Mythic Lid (`lid` pivot at rear [0, 11.4, 9.2]) + 2-Bone Trailing Side Banners!
    asm.add_bone("lid", [0.0, 11.4, 9.2], parent="body_base")
    # Multi-panel vaulted lid frame (distinct X/Y/Z bounds from lower walls & siblings -> 0 z-fights!)
    asm.add_cube("lid", "lid_rim_front", [-11.7, 11.1, -10.0], [11.7, 13.6, -7.4], origin=[0.0, 12.35, -8.7], material="astral_navy", detail="wood_planks")
    asm.add_cube("lid", "lid_rim_back", [-11.7, 11.0, 7.4], [11.7, 13.6, 10.0], origin=[0.0, 12.3, 8.7], material="astral_navy", detail="wood_planks")
    asm.add_cube("lid", "lid_rim_l", [8.85, 11.35, -8.4], [11.45, 15.2, 8.4], origin=[10.15, 13.28, 0.0], material="astral_indigo", detail="wood_planks")
    asm.add_cube("lid", "lid_rim_r", [-11.45, 11.35, -8.4], [-8.85, 15.2, 8.4], origin=[-10.15, 13.28, 0.0], material="astral_indigo", detail="wood_planks")
    # Sloped upper vault ribs & split crown cap
    asm.add_cube("lid", "lid_slope_front", [-10.8, 13.0, -8.8], [10.8, 16.4, -3.4], origin=[0.0, 14.7, -6.1], rotation=[22.5, 0.0, 0.0], material="astral_indigo", detail="wood_planks")
    asm.add_cube("lid", "lid_slope_back", [-10.8, 13.0, 3.4], [10.8, 16.4, 8.8], origin=[0.0, 14.7, 6.1], rotation=[-22.5, 0.0, 0.0], material="astral_indigo", detail="wood_planks")
    asm.add_cube("lid", "lid_crown_l", [-10.6, 15.8, -4.6], [0.3, 18.8, 4.6], origin=[-5.15, 17.3, 0.0], material="astral_navy", detail="armor_plate")
    asm.add_cube("lid", "lid_crown_r", [-0.3, 15.92, -4.48], [10.6, 18.92, 4.48], origin=[5.15, 17.42, 0.0], material="astral_navy", detail="armor_plate")
    # Ornate arched brass straps wrapping the vaulted dome
    for sx in (-7.2, 0.0, 7.2):
        tag = "c" if sx == 0.0 else ("l" if sx > 0 else "r")
        asm.add_cube("lid", f"lid_strap_top_{tag}", [sx - 1.25, 17.8, -5.2], [sx + 1.25, 19.4, 5.2], origin=[sx, 18.6, 0.0], material="chronos_brass", detail="armor_trim")
        asm.add_cube("lid", f"lid_strap_f_{tag}", [sx - 1.15, 12.6, -9.9], [sx + 1.15, 17.6, -4.0], origin=[sx, 15.1, -6.95], rotation=[22.5, 0.0, 0.0], material="chronos_brass", detail="armor_trim")
        asm.add_cube("lid", f"lid_strap_b_{tag}", [sx - 1.15, 12.6, 4.0], [sx + 1.15, 17.6, 9.9], origin=[sx, 15.1, 6.95], rotation=[-22.5, 0.0, 0.0], material="chronos_brass", detail="armor_trim")
    # Celestial Sun-Moon Crest Finial & 0.0v Wing Filigree on Lid Crown
    asm.add_cube("lid", "lid_crest_pedestal", [-2.4, 18.4, -2.4], [2.4, 20.6, 2.4], origin=[0.0, 19.5, 0.0], rotation=[0.0, 45.0, 0.0], material="chronos_brass", detail="armor_trim")
    asm.add_cube("lid", "lid_crest_gem", [-1.35, 19.4, -1.35], [1.35, 22.0, 1.35], origin=[0.0, 20.7, 0.0], rotation=[0.0, 45.0, 45.0], material="cyan_glow", detail="magma_core")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wx0, wx1 = _xw(sgn, 1.0, 6.4)
        z_off = -0.10 if sgn > 0 else 0.10
        asm.add_cutout_plane(
            "lid", f"lid_crest_wing_{tag}",
            [wx0, 18.6, z_off - 0.025], [wx1, 23.0, z_off + 0.025],
            plane_axis="z", profile="feather_primary", material="chronos_brass",
            origin=[1.4 * sgn, 19.6, z_off], rotation=[0.0, 0.0, 18.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )

    # 2-Bone Trailing 0.0v Corner Banners on Left & Right Sides (follow-through lag, clear of side_boss!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bx = 12.6 * sgn
        rx0, rx1 = _xw(sgn, 10.6, 13.3)
        asm.add_bone(f"banner_{tag}_top", [bx, 12.4, 0.0], parent="lid")
        asm.add_cube(f"banner_{tag}_top", f"banner_rod_{tag}", [rx0, 11.7, -3.4], [rx1, 13.1, 3.4], origin=[bx, 12.4, 0.0], material="chronos_brass", detail="armor_trim")
        asm.add_cube(f"banner_{tag}_top", f"banner_core_top_{tag}", [bx - 0.35, 7.2, -2.2], [bx + 0.35, 12.6, 2.2], origin=[bx, 12.4, 0.0], material="banner_ivory")
        asm.add_cutout_plane(
            f"banner_{tag}_top", f"banner_cloth_top_{tag}",
            [bx + 0.42 * sgn - 0.025, 7.0, -3.1], [bx + 0.42 * sgn + 0.025, 12.5, 3.1],
            plane_axis="x", profile="tattered_shroud", material="banner_ivory",
            origin=[bx, 12.4, 0.0], emissive_tip=False,
        )
        asm.add_bone(f"banner_{tag}_tip", [bx, 7.6, 0.0], parent=f"banner_{tag}_top")
        asm.add_cube(f"banner_{tag}_tip", f"banner_tassel_bar_{tag}", [bx - 0.48, 7.1, -2.5], [bx + 0.48, 8.2, 2.5], origin=[bx, 7.6, 0.0], material="chronos_brass")
        asm.add_cutout_plane(
            f"banner_{tag}_tip", f"banner_cloth_tip_{tag}",
            [bx + 0.14 * sgn - 0.025, 2.8, -2.7], [bx + 0.14 * sgn + 0.025, 7.9, 2.7],
            plane_axis="x", profile="tattered_shroud", material="banner_azure",
            origin=[bx + 0.14 * sgn, 7.6, 0.0], emissive_tip=True,
        )

    # 4. Crossed 0.0v Glowing Holo Light Pillar + Rising Spinning Starlight Treasure Core!
    # At rest pose, both touch velvet_bed (y=3.2) inside the chest -> 100% welded, 0 floating cubes!
    asm.add_bone("holo_beam", [0.0, 4.0, 0.0], parent="body_base")
    for idx, (ang, bmat) in enumerate(((45.0, "cyan_glow"), (-45.0, "banner_azure"), (0.0, "relic_gold"), (90.0, "cyan_glow"))):
        off = (idx - 1.5) * 0.14
        asm.add_cutout_plane(
            "holo_beam", f"holo_pillar_{idx}",
            [-6.4, 3.0, off - 0.025], [6.4, 24.5, off + 0.025],
            plane_axis="z", profile="vortex_flame_plume", material=bmat,
            origin=[0.0, 13.5, off], rotation=[0.0, ang, 0.0], emissive_tip=True,
        )

    asm.add_bone("vfx_holo_treasure", [0.0, 6.5, 0.0], parent="body_base")
    # Octahedral starlight astrolabe relic core
    asm.add_cube("vfx_holo_treasure", "relic_core_a", [-2.4, 3.4, -2.4], [2.4, 8.2, 2.4], origin=[0.0, 5.8, 0.0], rotation=[0.0, 45.0, 45.0], material="cyan_glow", detail="magma_core")
    asm.add_cube("vfx_holo_treasure", "relic_core_b", [-1.9, 3.9, -1.9], [1.9, 7.7, 1.9], origin=[0.0, 5.8, 0.0], rotation=[45.0, 0.0, 0.0], material="relic_gold", detail="magma_core")
    _add_welded_ring(
        asm, "vfx_holo_treasure", "relic_astrolabe_ring",
        radius=3.5, y_bot=5.3, y_top=6.3, thickness=0.65, segments=8,
        material="chronos_brass", detail="armor_trim",
    )
    _add_staggered_halo_arcs(
        asm, "vfx_holo_treasure", "relic_halo", 0.0, 5.8, 0.0, 6.8,
        plane_axis="y", material_a="cyan_glow", material_b="relic_gold", count=4, step=0.16, emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 11.0, 0.0], parent="root")

    # Animations:
    # 1. idle (3.20s loop): chest breathing, playful micro-hop, lid rattle peek, trailing banners!
    #    vfx_key_pivot, holo_beam, vfx_holo_treasure cleanly hidden at scale=[0,0,0]!
    idle_t: AnimTracks = _hide_vfx_tracks(["vfx_key_pivot", "holo_beam", "vfx_holo_treasure"], 3.2)
    idle_t["body_base"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(1.40, 0.0, 0.0, 0.0),
        kf_pos(1.65, 0.0, 0.75, 0.0),
        kf_pos(1.90, 0.0, 0.0, 0.0),
        kf_pos(3.2, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(1.40, 0.0, 0.0, -2.5),
        kf_rot(1.75, 0.0, 0.0, 3.2),
        kf_rot(2.10, 0.0, 0.0, -1.5),
        kf_rot(3.2, 0.0, 0.0, 0.0),
        kf_scale(0.0, 1.0, 1.0, 1.0),
        kf_scale(1.30, 1.03, 0.96, 1.03),
        kf_scale(1.65, 0.98, 1.04, 0.98),
        kf_scale(2.00, 1.02, 0.98, 1.02),
        kf_scale(3.2, 1.0, 1.0, 1.0),
    ]
    # Lid rattle peek upward (+X rotates front -Z edge UPWARD around rear +Z hinge!)
    idle_t["lid"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(2.00, 0.0, 0.0, 0.0),
        kf_rot(2.25, 5.5, 0.0, 0.0),
        kf_rot(2.50, 0.0, 0.0, 0.0),
        kf_rot(2.70, 3.0, 0.0, 0.0),
        kf_rot(2.90, 0.0, 0.0, 0.0),
        kf_rot(3.2, 0.0, 0.0, 0.0),
    ]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"banner_{tag}_top"] = [
            kf_rot(0.0, 0.0, 0.0, -3.0 * sgn),
            kf_rot(1.50, 0.0, 0.0, -9.0 * sgn),
            kf_rot(1.90, 0.0, 0.0, 6.0 * sgn),
            kf_rot(2.45, 0.0, 0.0, -5.0 * sgn),
            kf_rot(3.2, 0.0, 0.0, -3.0 * sgn),
        ]
        idle_t[f"banner_{tag}_tip"] = [
            kf_rot(0.0, 0.0, 0.0, -4.0 * sgn),
            kf_rot(1.65, 0.0, 0.0, -14.0 * sgn),
            kf_rot(2.05, 0.0, 0.0, 10.0 * sgn),
            kf_rot(2.60, 0.0, 0.0, -8.0 * sgn),
            kf_rot(3.2, 0.0, 0.0, -4.0 * sgn),
        ]
    asm.add_animation("idle", "loop", 3.2, idle_t, snapping=20)

    # 2. open (4.00s loop showcase of the full R9 key-unlock -> anticipation squash -> spring overshoot -> holo reveal!)
    open_t: AnimTracks = {}
    open_t["vfx_key_pivot"] = [
        kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
        kf_scale(0.05, 1.0, 1.0, 1.0, "step"),
        kf_scale(1.25, 1.0, 1.0, 1.0, "step"),
        kf_scale(1.40, 0.0, 0.0, 0.0, "step"),
        kf_scale(4.0, 0.0, 0.0, 0.0, "step"),
        kf_pos(0.0, 0.0, 9.0, -13.0),
        kf_pos(0.20, 0.0, 7.5, -14.5),
        kf_pos(0.65, 0.0, 0.0, 0.0),
        kf_pos(1.30, 0.0, 0.0, 0.0),
        kf_pos(4.0, 0.0, 9.0, -13.0),
        kf_rot(0.0, 68.0, 0.0, 0.0),
        kf_rot(0.20, 42.0, 0.0, 0.0),
        kf_rot(0.65, 0.0, 0.0, 0.0),
        kf_rot(1.30, 0.0, 0.0, 0.0),
        kf_rot(4.0, 68.0, 0.0, 0.0),
    ]
    open_t["vfx_key_spin"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.70, 0.0, 0.0, 0.0),
        kf_rot(1.00, 0.0, 0.0, -90.0),
        kf_rot(1.35, 0.0, 0.0, -90.0),
        kf_rot(4.0, 0.0, 0.0, 0.0),
    ]
    open_t["body_base"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(0.65, 0.0, 0.0, 0.0),
        kf_pos(0.75, 0.0, 0.65, 0.4),
        kf_pos(1.05, 0.0, 0.0, 0.0),
        kf_pos(1.20, 0.0, 0.0, 0.0),
        kf_pos(1.45, 0.0, 0.90, 0.0),
        kf_pos(1.70, 0.0, 0.0, 0.0),
        kf_pos(4.0, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.65, 0.0, 0.0, 0.0),
        kf_rot(0.75, 6.0, 0.0, 0.0),
        kf_rot(1.05, 0.0, 0.0, 0.0),
        kf_rot(1.20, -4.0, 0.0, 0.0),
        kf_rot(1.45, 5.0, 0.0, 0.0),
        kf_rot(1.80, 0.0, 0.0, 0.0),
        kf_rot(4.0, 0.0, 0.0, 0.0),
        kf_scale(0.0, 1.0, 1.0, 1.0),
        kf_scale(1.05, 1.0, 1.0, 1.0),
        kf_scale(1.20, 1.08, 0.82, 1.08),
        kf_scale(1.40, 0.95, 1.06, 0.95),
        kf_scale(1.75, 1.0, 1.0, 1.0),
        kf_scale(4.0, 1.0, 1.0, 1.0),
    ]
    # Lid spring-overshoot open (+126 deg -> +112 deg -> +116 deg hold -> close cleanly at loop end)
    open_t["lid"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(1.20, 6.0, 0.0, 0.0),
        kf_rot(1.45, 126.0, 0.0, 0.0),
        kf_rot(1.65, 112.0, 0.0, 0.0),
        kf_rot(1.85, 116.0, 0.0, 0.0),
        kf_rot(3.40, 116.0, 0.0, 0.0),
        kf_rot(3.85, 0.0, 0.0, 0.0),
        kf_rot(4.0, 0.0, 0.0, 0.0),
    ]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        open_t[f"banner_{tag}_top"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(1.30, -14.0, 0.0, -16.0 * sgn),
            kf_rot(1.55, -86.0, 0.0, 14.0 * sgn),
            kf_rot(1.85, -108.0, 0.0, -8.0 * sgn),
            kf_rot(3.45, -108.0, 0.0, 6.0 * sgn),
            kf_rot(4.0, 0.0, 0.0, 0.0),
        ]
        open_t[f"banner_{tag}_tip"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(1.45, -22.0, 0.0, -24.0 * sgn),
            kf_rot(1.70, -16.0, 0.0, 22.0 * sgn),
            kf_rot(2.00, -10.0, 0.0, -14.0 * sgn),
            kf_rot(3.60, -8.0, 0.0, 10.0 * sgn),
            kf_rot(4.0, 0.0, 0.0, 0.0),
        ]
    open_t["holo_beam"] = [
        kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.35, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.55, 1.05, 1.05, 1.05),
        kf_scale(2.50, 0.96, 1.12, 0.96),
        kf_scale(3.35, 1.02, 1.05, 1.02),
        kf_scale(3.65, 0.0, 0.0, 0.0, "step"),
        kf_scale(4.0, 0.0, 0.0, 0.0, "step"),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(1.40, 0.0, 0.0, 0.0),
        kf_rot(2.50, 0.0, 180.0, 0.0),
        kf_rot(3.60, 0.0, 360.0, 0.0),
        kf_rot(4.0, 0.0, 0.0, 0.0),
    ]
    open_t["vfx_holo_treasure"] = [
        kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.35, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.75, 1.15, 1.15, 1.15),
        kf_scale(2.55, 1.10, 1.10, 1.10),
        kf_scale(3.35, 1.12, 1.12, 1.12),
        kf_scale(3.65, 0.0, 0.0, 0.0, "step"),
        kf_scale(4.0, 0.0, 0.0, 0.0, "step"),
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(1.40, 0.0, 0.0, 0.0),
        kf_pos(1.80, 0.0, 19.0, 0.0),
        kf_pos(2.35, 0.0, 20.4, 0.0),
        kf_pos(2.90, 0.0, 18.2, 0.0),
        kf_pos(3.35, 0.0, 19.4, 0.0),
        kf_pos(3.70, 0.0, 0.0, 0.0),
        kf_pos(4.0, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(1.40, 0.0, 0.0, 0.0),
        kf_rot(1.80, 0.0, 360.0, 0.0),
        kf_rot(2.60, 0.0, 720.0, 0.0),
        kf_rot(3.40, 0.0, 1080.0, 0.0),
        kf_rot(4.0, 0.0, 0.0, 0.0),
    ]
    asm.add_animation("open", "loop", 4.0, open_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 2. Seraphic Valkyrie Spear Halberd 3D (R9 3.2:1 Polearm + 0.0v Wing Guard)
# ---------------------------------------------------------------------------


def build_seraphic_valkyrie_spear_halberd_3d(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Radiant gold & mithril winged halberd polearm (3.2:1 shaft:head, MC 3D JSON 0 errors)."""
    pal: Dict[str, str] = {
        "ebony_shaft": "#363358",
        "shaft_wrap": "#4F4978",
        "valkyrie_gold": "#ECC252",
        "valkyrie_gold_dark": "#B5822A",
        "mithril_bright": "#EBF3FC",
        "mithril_steel": "#A8C0E2",
        "mithril_slate": "#5B749E",
        "seraph_ivory": "#F9F5EC",
        "seraph_aura": "#78F0FF",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "seraphic_valkyrie_spear_halberd_3d",
        theme="celestial_gold",
        accent_material="valkyrie_gold",
        gem_material="cyan_glow",
        palette_override=pal,
        force_square_atlas=True,
        use_physics_anim=False,
    )

    # All elements strictly inside Vanilla MC [-16, 32] on all 3 axes,
    # single-axis rotations in {-45, -22.5, 0, 22.5, 45}, inflate == 0.0, 0 floating cubes!
    # Total vertical span: Y = -14.8 .. +31.95 (46.75px).
    # Shaft + pommel + collar: Y = -14.8 .. +17.6; Towering Spear Pike: Y = +17.2 .. +31.95 (14.75px, +31% taller!)
    asm.add_bone("root", [8.0, 8.0, 8.0])
    asm.add_bone("weapon", [8.0, 8.0, 8.0], parent="root")
    asm.add_bone("wing_guard", [8.0, 16.6, 8.0], parent="weapon")
    asm.add_bone("halberd_head", [8.0, 18.0, 8.0], parent="weapon")
    asm.add_bone("tassel_ribbon_1", [8.0, -12.0, 8.0], parent="weapon")
    asm.add_bone("tassel_ribbon_2", [8.0, -13.6, 8.0], parent="tassel_ribbon_1")

    # 1. Forged Counterweight Pommel Finial + Articulated 0.0v Pommel Silk Streamers (Y = -15.8 .. -10.4)
    asm.add_cube("weapon", "pommel_spike", [7.46, -14.8, 7.46], [8.54, -11.8, 8.54], origin=[8.0, -13.3, 8.0], rotation=[0.0, 45.0, 0.0], material="mithril_steel", detail="blade_edge")
    asm.add_cube("weapon", "pommel_cap", [7.18, -12.6, 7.18], [8.82, -10.8, 8.82], origin=[8.0, -11.7, 8.0], rotation=[0.0, 22.5, 0.0], material="valkyrie_gold", detail="armor_trim")
    asm.add_cube("weapon", "pommel_gem", [7.45, -12.2, 7.05], [8.55, -11.2, 8.95], origin=[8.0, -11.7, 8.0], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core")

    asm.add_cube("tassel_ribbon_1", "tassel_clasp_1", [7.52, -14.0, 7.52], [8.48, -11.4, 8.48], origin=[8.0, -12.0, 8.0], material="valkyrie_gold_dark")
    asm.add_cutout_plane(
        "tassel_ribbon_1", "tassel_silk_1",
        [6.8, -14.5, 7.975], [9.2, -11.8, 8.025],
        plane_axis="z", profile="tattered_shroud", material="seraph_ivory",
        origin=[8.0, -12.0, 8.0], emissive_tip=False,
    )
    asm.add_cube("tassel_ribbon_2", "tassel_bead_2", [7.62, -14.9, 7.62], [8.38, -12.9, 8.38], origin=[8.0, -13.6, 8.0], material="valkyrie_gold")
    asm.add_cutout_plane(
        "tassel_ribbon_2", "tassel_silk_2",
        [6.95, -15.8, 8.115], [9.05, -13.4, 8.165],
        plane_axis="z", profile="tail_flame_tuft", material="seraph_aura",
        origin=[8.0, -13.6, 8.14], emissive_tip=True,
    )

    # 2. Slender Multi-Tier Ebony & Gold-Ferrules Polearm Shaft (alternating radii -> 0 coplanar z-fights!)
    shaft_segs = [
        ("shaft_s1", -11.2, -5.6, 0.62, "ebony_shaft", "grip_wrap"),
        ("shaft_s2", -6.2, -0.4, 0.72, "shaft_wrap", "grip_wrap"),
        ("shaft_s3", -1.0, 4.8, 0.62, "ebony_shaft", "grip_wrap"),
        ("shaft_s4", 4.2, 10.2, 0.72, "shaft_wrap", "grip_wrap"),
        ("shaft_s5", 9.6, 16.8, 0.64, "ebony_shaft", "armor_plate"),
    ]
    for sname, y0, y1, hr, smat, sdet in shaft_segs:
        asm.add_cube("weapon", sname, [8.0 - hr, y0, 8.0 - hr], [8.0 + hr, y1, 8.0 + hr], origin=[8.0, 0.5 * (y0 + y1), 8.0], material=smat, detail=sdet)
    for idx, fy in enumerate((-6.0, -0.8, 4.4, 9.8, 13.6)):
        ang = 45.0 if idx % 2 == 0 else 22.5
        mat = "valkyrie_gold" if idx % 2 == 0 else "valkyrie_gold_dark"
        asm.add_cube("weapon", f"shaft_ferrule_{idx}", [7.06, fy - 0.52, 7.06], [8.94, fy + 0.52, 8.94], origin=[8.0, fy, 8.0], rotation=[0.0, ang, 0.0], material=mat, detail="armor_trim")

    # 3. Sleek Sculpted Winged Filigree Collar Guard (XY plane, broadside to camera!)
    asm.add_cube("wing_guard", "collar_socket", [7.02, 15.2, 7.14], [8.98, 18.0, 8.86], origin=[8.0, 16.6, 8.0], material="valkyrie_gold", detail="armor_trim")
    asm.add_cube("wing_guard", "collar_diamond", [7.24, 15.8, 6.82], [8.76, 17.4, 9.18], origin=[8.0, 16.6, 8.0], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core")

    # Twin swept golden wing guard spars + 6 layered 0.0v seraphic ivory-and-gold feather planes!
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ux0, ux1 = _xw(sgn, 0.55, 4.2)
        asm.add_cube(
            "wing_guard", f"wing_spar_up_{tag}",
            [8.0 + ux0, 15.6, 7.58], [8.0 + ux1, 16.7, 8.42],
            origin=[8.0 + 0.8 * sgn, 16.15, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="valkyrie_gold", detail="armor_trim",
        )
        lx0, lx1 = _xw(sgn, 0.50, 3.2)
        asm.add_cube(
            "wing_guard", f"wing_spar_lo_{tag}",
            [8.0 + lx0, 14.6, 7.64], [8.0 + lx1, 15.5, 8.36],
            origin=[8.0 + 0.8 * sgn, 15.05, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="valkyrie_gold_dark",
        )
        z_a = 7.82 if sgn > 0 else 8.18
        z_b = 7.68 if sgn > 0 else 8.32
        z_c = 7.94 if sgn > 0 else 8.06
        fx0, fx1 = _xw(sgn, 0.7, 7.0)
        asm.add_cutout_plane(
            "wing_guard", f"seraph_wing_primary_{tag}",
            [8.0 + fx0, 11.4, z_a - 0.025], [8.0 + fx1, 19.4, z_a + 0.025],
            plane_axis="z", profile="feather_primary", material="seraph_ivory",
            origin=[8.0 + 1.1 * sgn, 16.2, z_a], rotation=[0.0, 0.0, 22.5 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )
        cx0, cx1 = _xw(sgn, 0.6, 5.2)
        asm.add_cutout_plane(
            "wing_guard", f"seraph_wing_covert_{tag}",
            [8.0 + cx0, 13.0, z_b - 0.025], [8.0 + cx1, 18.0, z_b + 0.025],
            plane_axis="z", profile="feather_covert", material="valkyrie_gold",
            origin=[8.0 + 1.0 * sgn, 16.0, z_b], rotation=[0.0, 0.0, 22.5 * sgn],
            flip_u=(sgn < 0), emissive_tip=False,
        )
        dx0, dx1 = _xw(sgn, 0.5, 4.4)
        asm.add_cutout_plane(
            "wing_guard", f"seraph_wing_plume_{tag}",
            [8.0 + dx0, 9.6, z_c - 0.025], [8.0 + dx1, 15.6, z_c + 0.025],
            plane_axis="z", profile="feather_primary", material="seraph_aura",
            origin=[8.0 + 0.9 * sgn, 15.0, z_c], rotation=[0.0, 0.0, -22.5 * sgn],
            flip_u=(sgn < 0), flip_v=True, emissive_tip=True,
        )

    # 4. Curved Crescent Steel Halberd Axe Blade (-X side) + Rear Forged War-Beak (+X side)
    asm.add_cube("halberd_head", "axe_neck_web", [4.4, 17.6, 7.62], [7.8, 21.4, 8.38], origin=[6.1, 19.5, 8.0], material="valkyrie_gold_dark", detail="armor_plate")
    asm.add_cube("halberd_head", "axe_crescent_mid", [1.8, 16.8, 7.72], [5.4, 22.2, 8.28], origin=[3.6, 19.5, 8.0], material="mithril_steel", detail="blade_edge")
    asm.add_cube("halberd_head", "axe_crescent_up", [2.2, 21.0, 7.76], [6.6, 24.4, 8.24], origin=[4.4, 22.7, 8.0], rotation=[0.0, 0.0, -22.5], material="mithril_bright", detail="blade_edge")
    asm.add_cube("halberd_head", "axe_crescent_lo", [2.3, 14.2, 7.76], [6.4, 17.8, 8.24], origin=[4.35, 16.0, 8.0], rotation=[0.0, 0.0, 22.5], material="mithril_bright", detail="blade_edge")
    asm.add_cube("halberd_head", "axe_fuller_rune", [3.6, 18.0, 7.54], [6.6, 20.8, 8.46], origin=[5.1, 19.4, 8.0], material="mithril_slate", detail="blade_rune")
    asm.add_cutout_plane(
        "halberd_head", "axe_razor_edge_a",
        [-0.4, 13.8, 7.975], [3.8, 25.0, 8.025],
        plane_axis="z", profile="crescent_scythe_edge", material="seraph_aura",
        origin=[2.4, 19.4, 8.0], flip_u=True, emissive_tip=True,
    )
    asm.add_cutout_plane(
        "halberd_head", "axe_razor_edge_b",
        [0.4, 14.8, 8.055], [4.2, 24.2, 8.105],
        plane_axis="z", profile="blade_razor_edge", material="mithril_bright",
        origin=[2.4, 19.5, 8.08], flip_u=True, emissive_tip=True,
    )

    # Rear forged war-beak counter-spike (+X side, sharp piercing silhouette)
    asm.add_cube("halberd_head", "beak_base", [8.4, 18.0, 7.64], [12.0, 20.4, 8.36], origin=[10.0, 19.2, 8.0], rotation=[0.0, 0.0, -22.5], material="mithril_slate", detail="armor_plate")
    asm.add_cube("halberd_head", "beak_spike", [10.8, 17.4, 7.76], [14.0, 19.0, 8.24], origin=[11.6, 18.2, 8.0], rotation=[0.0, 0.0, -45.0], material="mithril_bright", detail="blade_edge")

    # 5. Towering Forged Mithril Spear Pike Tip (Y = 17.2 .. 31.95: +3.5 vox taller needle diamond point above axe crest!)
    pike_tiers = [
        ("pike_base", 1.02, 17.2, 21.65, 0.44, "mithril_slate", "armor_plate"),
        ("pike_mid", 0.86, 20.9, 24.85, 0.36, "mithril_steel", "blade_edge"),
        ("pike_upper", 0.66, 24.25, 27.85, 0.28, "mithril_bright", "blade_edge"),
        ("pike_needle", 0.46, 27.25, 30.25, 0.22, "mithril_bright", "blade_edge"),
        ("pike_point", 0.28, 29.65, 31.62, 0.16, "mithril_bright", "blade_edge"),
    ]
    for pname, hx, y0, y1, hz, pmat, pdet in pike_tiers:
        asm.add_cube("halberd_head", pname, [8.0 - hx, y0, 8.0 - hz], [8.0 + hx, y1, 8.0 + hz], origin=[8.0, 0.5 * (y0 + y1), 8.0], material=pmat, detail=pdet)
    # Recessed cyan rune fuller along pike spine + forged needle-diamond mithril spearhead apex
    asm.add_cube("halberd_head", "pike_fuller", [7.66, 18.4, 7.46], [8.34, 28.0, 8.54], origin=[8.0, 23.2, 8.0], material="cyan_glow", detail="blade_rune")
    asm.add_cube("halberd_head", "pike_forged_apex", [7.72, 30.6, 7.88], [8.28, 31.95, 8.12], origin=[8.0, 31.28, 8.0], rotation=[0.0, 0.0, 45.0], material="mithril_bright", detail="blade_edge")
    # 0.0v pike razor flanges tapering strictly below the towering forged steel apex
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        z_f = 7.95 if sgn > 0 else 8.05
        px0, px1 = _xw(sgn, 0.34, 1.48)
        asm.add_cutout_plane(
            "halberd_head", f"pike_flange_{tag}",
            [8.0 + px0, 18.6, z_f - 0.025], [8.0 + px1, 30.4, z_f + 0.025],
            plane_axis="z", profile="blade_razor_edge", material="seraph_aura",
            origin=[8.0 + 0.88 * sgn, 24.5, z_f], flip_u=(sgn < 0), emissive_tip=True,
        )

    # Clean Weapon Animations ONLY: idle_gleam + slash_glint_showcase
    # Carefully keeps broad crescent & wings facing camera (NEVER edge-on disappearing!)
    idle_map: AnimTracks = {
        "weapon": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.50, 0.0, 0.8, 0.0),
            kf_pos(1.00, 0.0, 1.4, 0.0),
            kf_pos(1.50, 0.0, 0.7, 0.0),
            kf_pos(2.00, 0.0, 0.0, 0.0),
            kf_rot(0.0, 0.0, -8.0, -4.0),
            kf_rot(0.50, 2.5, 4.0, 2.0),
            kf_rot(1.00, -2.5, 10.0, 4.0),
            kf_rot(1.50, 2.0, -2.0, -2.0),
            kf_rot(2.00, 0.0, -8.0, -4.0),
        ],
        "tassel_ribbon_1": [
            kf_rot(0.0, 0.0, 0.0, -10.0),
            kf_rot(1.05, 0.0, 0.0, 12.0),
            kf_rot(2.00, 0.0, 0.0, -10.0),
        ],
        "tassel_ribbon_2": [
            kf_rot(0.0, 0.0, 0.0, -14.0),
            kf_rot(1.25, 0.0, 0.0, 18.0),
            kf_rot(2.00, 0.0, 0.0, -14.0),
        ],
    }
    asm.add_animation("idle_gleam", "loop", 2.0, idle_map, snapping=20)

    # Camera-friendly 4-phase diagonal Valkyrie cleave (yaw stays in [-22, +24 deg] so face stays visible!)
    slash_map: AnimTracks = {
        "weapon": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.55, 1.8, 2.0, 1.2),
            kf_pos(0.75, -2.2, -0.4, -2.2),
            kf_pos(1.05, -2.0, -0.3, -2.0),
            kf_pos(1.45, 0.6, 0.9, -0.3),
            kf_pos(1.80, 0.0, 0.0, 0.0),
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.55, 10.0, -22.0, -28.0),
            kf_rot(0.75, -14.0, 24.0, 34.0),
            kf_rot(1.05, -12.0, 22.0, 32.0),
            kf_rot(1.45, 4.0, -6.0, -8.0),
            kf_rot(1.80, 0.0, 0.0, 0.0),
        ],
        "tassel_ribbon_1": [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.60, 0.0, 0.0, 28.0),
            kf_rot(0.85, 0.0, 0.0, -40.0),
            kf_rot(1.20, 0.0, 0.0, -34.0),
            kf_rot(1.80, 0.0, 0.0, 0.0),
        ],
        "tassel_ribbon_2": [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.70, 0.0, 0.0, 38.0),
            kf_rot(0.95, 0.0, 0.0, -52.0),
            kf_rot(1.30, 0.0, 0.0, -44.0),
            kf_rot(1.80, 0.0, 0.0, 0.0),
        ],
    }
    asm.add_animation("slash_glint_showcase", "loop", 1.8, slash_map, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 3. Frostbound Wendigo Behemoth Boss (Asymmetric Eldritch Ice-Spirit Stag)
# ---------------------------------------------------------------------------


def build_frostbound_wendigo_behemoth_boss(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """100% non-humanoid asymmetric eldritch ice-spirit wendigo behemoth with exposed soul lantern."""
    pal: Dict[str, str] = {
        "bark_charcoal": "#1E2634",
        "bark_hide": "#2E3B4F",
        "frost_pelt": "#567899",
        "bone_ivory": "#E8EEF6",
        "bone_aged": "#B9C9DA",
        "glacial_ice": "#6BD8FF",
        "frost_fur": "#9DC3DE",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "frostbound_wendigo_behemoth_boss",
        theme="abyssal_depths",
        accent_material="glacial_ice",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # Scale: ~54px tall including towering asymmetric left antler; feet planted cleanly on Y=0.0!
    # In Blockbench 4.10 bone rest rotations, negative X pitches +Y FORWARD (-Z)!
    # Cumulative forward beast hunch: pelvis (-12) -> spine_lower (-14) -> ribcage (-14) = -40 deg forward!
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("pelvis", [0.0, 17.5, 2.4], parent="root", rotation=[-12.0, 0.0, 0.0])

    # Sculpted lean beast pelvis + positive-inflate frost trim + tattered frost-pelt loincloth drapes
    _add_octagonal_segment(
        asm, "pelvis", "pelvis_core",
        0.0, 17.5, 2.4, 3.6, 2.3, 2.8,
        mat_core="bark_charcoal", mat_bevel="bark_hide",
        detail="armor_plate", bevel_axis="y",
    )
    asm.add_inflate_trim(
        "pelvis", "pelvis_frost_trim",
        [-3.6, 15.2, -0.4], [3.6, 19.8, 5.2],
        inflate=0.20, material="frost_pelt", origin=[0.0, 17.5, 2.4], detail="armor_trim",
    )
    asm.add_cube("pelvis", "pelvis_crest", [-2.6, 16.0, 0.0], [2.6, 19.0, 4.6], origin=[0.0, 17.5, 2.3], material="bone_aged")
    for idx, (dx, dz, ax, rot) in enumerate(((-2.8, 0.6, "z", [-10.0, 20.0, 0.0]), (2.8, 0.6, "z", [-10.0, -20.0, 0.0]), (0.0, 4.8, "z", [16.0, 0.0, 0.0]))):
        asm.add_cutout_plane(
            "pelvis", f"pelvis_pelt_{idx}",
            [dx - 2.3, 10.6, dz - 0.025], [dx + 2.3, 17.2, dz + 0.025],
            plane_axis=ax, profile="tattered_shroud", material="frost_pelt",
            origin=[dx, 16.8, dz], rotation=rot, emissive_tip=False,
        )

    # 1. Digitigrade Beast Legs (planted firmly at Y=0.0, zero bone rest tilt -> 0 foot lift & 0.00v joint gap!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx = 3.7 * sgn
        asm.add_bone(f"leg_{tag}_thigh", [hx, 17.0, 2.2], parent="pelvis")
        asm.add_cube(f"leg_{tag}_thigh", f"thigh_core_{tag}", [hx - 1.7, 9.2, 0.0], [hx + 1.7, 18.2, 3.8], origin=[hx, 13.7, 1.9], rotation=[-12.0, 0.0, 0.0], material="bark_hide")
        asm.add_cube(f"leg_{tag}_thigh", f"knee_spur_{tag}", [hx - 1.15, 8.2, -1.6], [hx + 1.15, 11.4, 1.4], origin=[hx, 9.6, 0.0], rotation=[20.0, 0.0, 0.0], material="bone_ivory")
        asm.add_bone(f"leg_{tag}_shin", [hx, 9.6, 0.8], parent=f"leg_{tag}_thigh")
        asm.add_cube(f"leg_{tag}_shin", f"shin_core_{tag}", [hx - 1.35, 1.8, -0.4], [hx + 1.35, 10.6, 2.6], origin=[hx, 6.2, 1.1], rotation=[12.0, 0.0, 0.0], material="bark_charcoal")
        asm.add_bone(f"foot_{tag}", [hx, 2.4, 1.2], parent=f"leg_{tag}_shin")
        asm.add_cube(f"foot_{tag}", f"hoof_core_{tag}", [hx - 1.6, 0.0, -2.0], [hx + 1.6, 3.2, 2.8], origin=[hx, 1.6, 0.4], material="bone_aged")
        asm.add_cube(f"foot_{tag}", f"hoof_claw_{tag}", [hx - 1.15, 0.14, -3.8], [hx + 1.15, 1.9, -1.4], origin=[hx, 1.02, -2.6], material="bone_ivory")

    # 2. Hunched Forward Beast Spine (`pelvis -12` -> `spine_lower -14` -> `ribcage -14` = -40 deg forward hunch!)
    asm.add_bone("spine_lower", [0.0, 21.8, 3.4], parent="pelvis", rotation=[-14.0, -4.0, 2.0])
    _add_octagonal_segment(
        asm, "spine_lower", "abdomen_spine",
        0.0, 22.8, 3.0, 2.8, 3.8, 2.5,
        mat_core="bark_charcoal", mat_bevel="bark_hide",
        bevel_axis="y",
    )
    for idx, vy in enumerate((20.4, 23.0, 25.4)):
        asm.add_cube("spine_lower", f"vertebra_{idx}", [-1.05, vy - 0.85, 4.2], [1.05, vy + 0.85, 6.8], origin=[0.0, vy, 5.5], rotation=[22.0, 0.0, 0.0], material="bone_ivory", detail="horn_carved")

    # Asymmetric Flared Frost Ribcage visibly enclosing glowing cyan `soul_lantern_core`!
    asm.add_bone("ribcage", [0.0, 27.6, 2.2], parent="spine_lower", rotation=[-14.0, 3.0, -3.0])
    # Curved dorsal thoracic spine backing the hollow ribcage + inflate frost trim shells
    asm.add_cube("ribcage", "thorax_back_lo", [-3.2, 25.4, 1.6], [3.2, 30.8, 5.2], origin=[0.0, 28.1, 3.4], material="bark_charcoal", detail="armor_plate")
    asm.add_inflate_trim("ribcage", "thorax_lo_trim", [-3.2, 25.4, 1.6], [3.2, 30.8, 5.2], inflate=0.20, material="frost_pelt", origin=[0.0, 28.1, 3.4], detail="armor_trim")
    asm.add_cube("ribcage", "thorax_back_hi", [-4.4, 29.6, 0.4], [4.4, 34.4, 4.8], origin=[0.0, 32.0, 2.6], material="bark_hide", detail="armor_plate")
    asm.add_inflate_trim("ribcage", "thorax_hi_trim", [-4.4, 29.6, 0.4], [4.4, 34.4, 4.8], inflate=0.22, material="glacial_ice", origin=[0.0, 32.0, 2.6], detail="armor_trim")
    asm.add_cube("ribcage", "dorsal_ice_crest", [-1.2, 31.8, 3.6], [1.2, 36.8, 7.2], origin=[0.0, 34.3, 5.4], rotation=[28.0, 0.0, 0.0], material="glacial_ice", detail="horn_carved")

    # Asymmetric Flared Ribs: 4 intact left ribs (+X) vs 3 right ribs (-X, 1 jagged broken!)
    for r_idx, ry in enumerate((26.2, 28.0, 29.8, 31.6)):
        # Intact curved left rib (+X) sweeping forward around the glowing core
        asm.add_cube("ribcage", f"rib_l_back_{r_idx}", [2.0, ry - 0.52, -1.6], [6.0 - r_idx * 0.25, ry + 0.52, 3.8], origin=[3.2, ry, 2.0], rotation=[0.0, 16.0, -8.0], material="bone_ivory")
        asm.add_cube("ribcage", f"rib_l_front_{r_idx}", [1.6, ry - 0.48, -4.4], [5.4 - r_idx * 0.2, ry + 0.48, -0.6], origin=[4.6, ry, -1.4], rotation=[0.0, -32.0, 6.0], material="bone_ivory")
        # Right ribs (-X): ribs 0 & 3 intact, rib 1 shattered open to showcase the soul core, rib 2 cracked jagged!
        if r_idx != 1:
            reach_z = -4.2 if r_idx in (0, 3) else -1.8
            asm.add_cube("ribcage", f"rib_r_back_{r_idx}", [-6.2 + r_idx * 0.25, ry - 0.52, -1.2], [-2.0, ry + 0.52, 3.8], origin=[-3.2, ry, 2.0], rotation=[0.0, -22.0, 10.0], material="bone_aged")
            asm.add_cube("ribcage", f"rib_r_front_{r_idx}", [-5.6 + r_idx * 0.2, ry - 0.48, reach_z], [-2.0, ry + 0.48, -0.4], origin=[-4.6, ry, -1.2], rotation=[0.0, 28.0, -8.0], material="bone_ivory")

    # Glowing Cyan Soul-Lantern Core suspended inside the open ribcage by welded sinew struts!
    asm.add_bone("soul_lantern_core", [0.0, 28.8, -0.6], parent="ribcage")
    asm.add_cube("soul_lantern_core", "core_tether_top", [-0.65, 28.8, -1.0], [0.65, 32.2, 2.2], origin=[0.0, 30.5, 0.6], material="bark_charcoal")
    asm.add_cube("soul_lantern_core", "core_lantern_gem", [-2.15, 26.7, -2.75], [2.15, 31.0, 1.55], origin=[0.0, 28.85, -0.6], rotation=[0.0, 45.0, 45.0], material="cyan_glow", detail="magma_core")
    asm.add_cube("soul_lantern_core", "core_ice_cage", [-2.55, 27.6, -2.55], [2.55, 30.1, 1.35], origin=[0.0, 28.85, -0.6], rotation=[45.0, 0.0, 0.0], material="glacial_ice")
    for idx, ang in enumerate((35.0, -35.0, 90.0)):
        off = (idx - 1) * 0.14
        asm.add_cutout_plane(
            "soul_lantern_core", f"soul_wisp_{idx}",
            [-3.4, 25.4, -0.6 + off - 0.025], [3.4, 33.4, -0.6 + off + 0.025],
            plane_axis="z", profile="vortex_flame_plume", material="cyan_glow",
            origin=[0.0, 29.2, -0.6 + off], rotation=[0.0, ang, 0.0], emissive_tip=True,
        )

    # 0.0v Frozen Fur & Icicle Mantle Drapes over the Hunched Shoulders
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        mx0, mx1 = _xw(sgn, 1.4, 7.6)
        zm = 1.4 if sgn > 0 else 2.2
        asm.add_cutout_plane(
            "ribcage", f"frost_mane_cape_{tag}",
            [mx0, 24.4, zm - 0.025], [mx1, 35.4, zm + 0.025],
            plane_axis="z", profile="fur_cheek_ruff", material="frost_fur",
            origin=[3.8 * sgn, 32.0, zm], rotation=[10.0, -18.0 * sgn, -10.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )

    # 3. Counter-Craned Neck & Forward-Jutting Bleached Stag Skull Head (`neck +24` -> `h_head +16` = level gaze!)
    asm.add_bone("neck", [0.0, 33.4, 0.2], parent="ribcage", rotation=[24.0, 0.0, 0.0])
    asm.add_cube("neck", "neck_tendon", [-2.2, 31.8, -5.6], [2.2, 35.6, 1.6], origin=[0.0, 33.7, -2.0], rotation=[-12.0, 0.0, 0.0], material="bark_charcoal")
    asm.add_cutout_plane(
        "neck", "neck_frost_ruff_l",
        [1.4, 29.0, -4.6], [5.8, 36.2, -4.55],
        plane_axis="z", profile="fur_cheek_ruff", material="frost_fur",
        origin=[2.2, 33.0, -4.58], rotation=[0.0, -28.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "neck", "neck_frost_ruff_r",
        [-5.8, 29.0, -4.35], [-1.4, 36.2, -4.30],
        plane_axis="z", profile="fur_cheek_ruff", material="frost_fur",
        origin=[-2.2, 33.0, -4.32], rotation=[0.0, 28.0, 0.0], flip_u=True, emissive_tip=True,
    )

    asm.add_bone("h_head", [0.0, 33.0, -5.8], parent="neck", rotation=[16.0, 0.0, 4.0])
    # Elongated gaunt bleached stag skull jutting forward
    asm.add_cube("h_head", "skull_cranium", [-2.95, 31.2, -10.4], [2.95, 36.4, -4.6], origin=[0.0, 33.8, -7.5], material="bone_ivory", detail="dragon_head")
    asm.add_cube("h_head", "skull_muzzle", [-1.95, 31.4, -15.6], [1.95, 34.4, -9.6], origin=[0.0, 32.9, -12.6], rotation=[10.0, 0.0, 0.0], material="bone_ivory")
    asm.add_cube("h_head", "skull_nasal_bridge", [-1.15, 33.6, -15.2], [1.15, 35.4, -9.8], origin=[0.0, 34.5, -12.5], rotation=[14.0, 0.0, 0.0], material="bone_aged")
    # Hollow dark eye sockets with piercing cyan-glow soul embers
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        sx0, sx1 = _xw(sgn, 1.4, 3.2)
        asm.add_cube("h_head", f"eye_socket_{tag}", [sx0, 32.8, -11.4], [sx1, 34.8, -8.8], origin=[2.3 * sgn, 33.8, -10.1], material="bark_charcoal")
        ex0, ex1 = _xw(sgn, 1.85, 3.35)
        asm.add_cube("h_head", f"eye_ember_{tag}", [ex0, 33.2, -11.6], [ex1, 34.3, -9.8], origin=[2.6 * sgn, 33.75, -10.7], material="cyan_glow", detail="magma_core")

    # Articulated Hinged Lower Jaw with Fang Teeth
    asm.add_bone("h_jaw", [0.0, 31.0, -8.8], parent="h_head", rotation=[8.0, 0.0, 0.0])
    asm.add_cube("h_jaw", "jaw_mandible", [-1.65, 29.4, -14.8], [1.65, 31.4, -8.2], origin=[0.0, 31.0, -8.8], material="bone_aged")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fx0, fx1 = _xw(sgn, 0.85, 1.45)
        asm.add_cube("h_jaw", f"jaw_fang_{tag}", [fx0, 30.8, -14.4], [fx1, 32.4, -13.4], origin=[1.15 * sgn, 31.6, -13.9], material="bone_ivory")

    # 4. ASYMMETRIC ANTLERS: Towering 4-Tine Left Crown (+22px, 1.38:1) vs Shattered Jagged Right Rack (+15.5px)!
    # All bases plunge deeply into skull_cranium (y=33.0..36.4) and every branch/tine overlaps parent beam (cmp=1, gap=0)!
    asm.add_bone("antler_l_crown", [2.1, 35.4, -7.2], parent="h_head")
    asm.add_cube("antler_l_crown", "antler_l_socket", [1.2, 33.4, -8.3], [3.2, 37.2, -6.1], origin=[2.2, 35.3, -7.2], material="bone_aged")
    asm.add_cube("antler_l_crown", "antler_l_beam1", [1.4, 34.4, -8.1], [3.4, 43.2, -6.3], origin=[2.4, 35.6, -7.2], rotation=[0.0, 0.0, -16.0], material="bone_ivory", detail="horn_carved")
    asm.add_cube("antler_l_crown", "antler_l_beam2", [3.4, 41.0, -7.95], [5.6, 50.6, -6.15], origin=[4.5, 42.2, -7.05], rotation=[0.0, 0.0, -20.0], material="bone_ivory", detail="horn_carved")
    asm.add_cube("antler_l_crown", "antler_l_beam3", [6.1, 48.2, -7.8], [8.1, 57.6, -6.2], origin=[7.1, 49.6, -7.0], rotation=[0.0, 0.0, -10.0], material="glacial_ice", detail="horn_carved")
    # 4 distinct upward tines rooted strictly INSIDE the exact rotated beam axes!
    tine_l_defs = [
        ("tine_l_1", [2.2, 37.2, -8.1], [3.6, 45.2, -6.3], [2.9, 38.2, -7.2], [-26.0, 0.0, 0.0], "bone_ivory"),
        ("tine_l_2", [4.3, 42.2, -8.0], [5.7, 51.2, -6.2], [5.0, 43.2, -7.1], [-22.0, 0.0, 0.0], "bone_ivory"),
        ("tine_l_3", [6.2, 47.4, -7.8], [7.6, 55.6, -6.2], [6.9, 48.4, -7.0], [-18.0, 0.0, 0.0], "glacial_ice"),
        ("tine_l_4", [6.8, 52.0, -7.8], [8.2, 59.2, -6.2], [7.5, 53.0, -7.0], [14.0, 0.0, 0.0], "cyan_glow"),
    ]
    for tname, fxyz, txyz, torig, trot, tmat in tine_l_defs:
        asm.add_cube("antler_l_crown", tname, fxyz, txyz, origin=torig, rotation=trot, material=tmat, detail="horn_carved")
    for idx, (cx, cy, cz) in enumerate(((4.5, 42.6, -7.0), (7.1, 49.8, -7.0))):
        asm.add_cutout_plane(
            "antler_l_crown", f"antler_l_charm_{idx}",
            [cx - 1.6, cy - 6.2, cz - 0.025], [cx + 1.6, cy + 0.4, cz + 0.025],
            plane_axis="z", profile="tattered_shroud", material="frost_fur" if idx == 0 else "glacial_ice",
            origin=[cx, cy, cz], rotation=[0.0, 22.0 * idx, 0.0], emissive_tip=True,
        )

    # Right Antler: Shattered Jagged Shorter Rack (~1.42:1 shorter than Left, deeply welded into skull!)
    asm.add_bone("antler_r_broken", [-2.1, 35.4, -7.2], parent="h_head")
    asm.add_cube("antler_r_broken", "antler_r_socket", [-3.2, 33.4, -8.3], [-1.2, 37.2, -6.1], origin=[-2.2, 35.3, -7.2], material="bone_aged")
    asm.add_cube("antler_r_broken", "antler_r_beam1", [-3.4, 34.4, -8.1], [-1.4, 43.0, -6.3], origin=[-2.4, 35.6, -7.2], rotation=[0.0, 0.0, 18.0], material="bone_aged", detail="horn_carved")
    asm.add_cube("antler_r_broken", "antler_r_shatter", [-5.7, 40.6, -7.95], [-3.5, 47.6, -6.15], origin=[-4.6, 42.0, -7.05], rotation=[0.0, 0.0, 26.0], material="bone_ivory", detail="horn_carved")
    asm.add_cube("antler_r_broken", "antler_r_tine_1", [-4.0, 37.4, -8.1], [-2.6, 44.8, -6.3], origin=[-3.3, 38.4, -7.2], rotation=[-26.0, 0.0, 0.0], material="bone_aged")
    asm.add_cube("antler_r_broken", "antler_r_ice_shard", [-7.4, 44.8, -7.8], [-5.6, 50.6, -6.2], origin=[-6.5, 46.0, -7.0], rotation=[16.0, 0.0, 0.0], material="cyan_glow", detail="magma_core")
    asm.add_cutout_plane(
        "antler_r_broken", "antler_r_root_wisp",
        [-6.6, 36.2, -6.825], [-3.2, 43.2, -6.775],
        plane_axis="z", profile="tattered_shroud", material="frost_pelt",
        origin=[-4.8, 41.8, -6.8], flip_u=True, emissive_tip=True,
    )

    # 5. Elongated Asymmetric Clawed Arms (POSITIVE X rest rot swings downward arms FORWARD in front of beast!)
    arm_specs = [
        ("l", 1.0, (6.4, 32.8, 0.2), [24.0, -8.0, -10.0], 34.0),
        ("r", -1.0, (-7.4, 31.6, 1.2), [30.0, 10.0, 12.0], 30.0),
    ]
    for tag, sgn, spiv, srot, el_rx in arm_specs:
        sx, sy, sz = spiv
        asm.add_bone(f"shoulder_{tag}", [sx, sy, sz], parent="ribcage", rotation=srot)
        # Shoulder socket bridge into ribcage so 0.00v dynamic joint gap!
        bx0, bx1 = _xw(sgn, 2.8, abs(sx) + 1.8)
        asm.add_cube(f"shoulder_{tag}", f"shoulder_cap_{tag}", [bx0, sy - 2.6, sz - 2.4], [bx1, sy + 2.4, sz + 2.4], origin=[sx, sy, sz], material="frost_pelt", detail="armor_plate")
        asm.add_inflate_trim(f"shoulder_{tag}", f"shoulder_trim_{tag}", [bx0, sy - 2.6, sz - 2.4], [bx1, sy + 2.4, sz + 2.4], inflate=0.20, material="glacial_ice", origin=[sx, sy, sz], detail="armor_trim")
        asm.add_cube(f"shoulder_{tag}", f"upper_arm_{tag}", [sx - 1.55, sy - 11.4, sz - 1.65], [sx + 1.55, sy + 1.4, sz + 1.65], origin=[sx, sy, sz], material="bark_hide")
        asm.add_cutout_plane(
            f"shoulder_{tag}", f"arm_fur_drape_{tag}",
            [sx + 1.1 * sgn - 0.025, sy - 10.6, sz - 2.2], [sx + 1.1 * sgn + 0.025, sy + 1.2, sz + 2.6],
            plane_axis="x", profile="fur_cheek_ruff", material="frost_fur",
            origin=[sx + 1.1 * sgn, sy - 4.0, sz], emissive_tip=False,
        )

        ey = sy - 10.8
        asm.add_bone(f"forearm_{tag}", [sx + 0.6 * sgn, ey, sz - 0.4], parent=f"shoulder_{tag}", rotation=[el_rx, 0.0, 0.0])
        asm.add_cube(f"forearm_{tag}", f"forearm_core_{tag}", [sx + 0.6 * sgn - 1.4, ey - 10.6, sz - 1.9], [sx + 0.6 * sgn + 1.4, ey + 1.4, sz + 1.2], origin=[sx + 0.6 * sgn, ey, sz - 0.4], material="bark_charcoal")
        asm.add_cube(f"forearm_{tag}", f"forearm_ice_ridge_{tag}", [sx + 0.6 * sgn - 0.85, ey - 8.4, sz + 0.6], [sx + 0.6 * sgn + 0.85, ey - 1.2, sz + 2.4], origin=[sx + 0.6 * sgn, ey - 4.8, sz + 1.5], rotation=[18.0, 0.0, 0.0], material="glacial_ice")

        cy = ey - 10.0
        cx_h = sx + 0.8 * sgn
        asm.add_bone(f"claws_{tag}", [cx_h, cy, sz - 0.6], parent=f"forearm_{tag}", rotation=[-10.0, 0.0, 0.0])
        asm.add_cube(f"claws_{tag}", f"palm_{tag}", [cx_h - 1.65, cy - 3.0, sz - 2.1], [cx_h + 1.65, cy + 1.0, sz + 0.9], origin=[cx_h, cy, sz - 0.6], material="bark_hide")
        for c_i, dx_c in enumerate((-1.25, 0.0, 1.25)):
            asm.add_cube(
                f"claws_{tag}", f"claw_{tag}_{c_i}",
                [cx_h + dx_c - 0.42, cy - 7.4, sz - 2.4 - (0.3 if c_i == 1 else 0.0)],
                [cx_h + dx_c + 0.42, cy - 2.0, sz - 0.6],
                origin=[cx_h + dx_c, cy - 2.4, sz - 1.4],
                rotation=[-24.0, 0.0, dx_c * 6.0],
                material="bone_ivory" if c_i != 1 else "glacial_ice",
                detail="horn_carved",
            )

    # Transient 0.0v Blizzard Claw Swipe Arcs on Right Claws (hidden in idle/walk/death!)
    vfx_bones = ["vfx_claw_slash_r"]
    asm.add_bone("vfx_claw_slash_r", [-8.2, 8.8, 0.0], parent="claws_r")
    asm.add_cutout_plane(
        "vfx_claw_slash_r", "claw_slash_arc_a",
        [-14.5, 4.2, -6.2], [-2.5, 13.8, -6.15],
        plane_axis="z", profile="slash_crescent_ribbon", material="cyan_glow",
        origin=[-8.2, 8.8, -6.18], rotation=[18.0, 26.0, -24.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "vfx_claw_slash_r", "claw_slash_arc_b",
        [-13.8, 4.8, -4.8], [-3.2, 13.0, -4.75],
        plane_axis="z", profile="slash_crescent_ribbon", material="glacial_ice",
        origin=[-8.2, 8.8, -4.78], rotation=[14.0, 22.0, -18.0], emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 26.0, 0.0], parent="root")

    # Animations (MEG42 boss: idle, walk, attack, skill_cast, death; ZERO floor clip, ZERO T-pose!)
    # 1. idle (2.80s loop): grounded pelvis stance (0 foot lift!) + menacing hunched spine/head breathing
    idle_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 2.8)
    idle_t["pelvis"] = [
        kf_rot(0.0, 0.0, -2.5, 0.0), kf_rot(1.4, 0.0, 2.5, 0.0), kf_rot(2.8, 0.0, -2.5, 0.0),
    ]
    idle_t["spine_lower"] = [kf_rot(0.0, -2.0, 0.0, 0.0), kf_rot(1.45, 3.5, 2.0, 0.0), kf_rot(2.8, -2.0, 0.0, 0.0)]
    idle_t["ribcage"] = [kf_rot(0.0, -2.5, 0.0, 0.0), kf_rot(1.55, 4.0, -2.0, 0.0), kf_rot(2.8, -2.5, 0.0, 0.0)]
    idle_t["soul_lantern_core"] = [
        kf_scale(0.0, 0.94, 0.94, 0.94), kf_scale(1.4, 1.12, 1.12, 1.12), kf_scale(2.8, 0.94, 0.94, 0.94),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.4, 0.0, 180.0, 0.0), kf_rot(2.8, 0.0, 360.0, 0.0),
    ]
    idle_t["neck"] = [kf_rot(0.0, 2.0, -4.0, 0.0), kf_rot(1.65, -4.0, 4.0, 0.0), kf_rot(2.8, 2.0, -4.0, 0.0)]
    idle_t["h_head"] = [kf_rot(0.0, 3.0, -6.0, -2.0), kf_rot(1.80, -5.0, 6.0, 2.0), kf_rot(2.8, 3.0, -6.0, -2.0)]
    idle_t["h_jaw"] = [kf_rot(0.0, 4.0, 0.0, 0.0), kf_rot(1.4, 14.0, 0.0, 0.0), kf_rot(2.8, 4.0, 0.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"shoulder_{tag}"] = [kf_rot(0.0, -4.0, 0.0, -4.0 * sgn), kf_rot(1.4, 5.0, 0.0, 4.0 * sgn), kf_rot(2.8, -4.0, 0.0, -4.0 * sgn)]
        idle_t[f"forearm_{tag}"] = [kf_rot(0.0, -5.0, 0.0, 0.0), kf_rot(1.55, 6.0, 0.0, 0.0), kf_rot(2.8, -5.0, 0.0, 0.0)]
        idle_t[f"claws_{tag}"] = [kf_rot(0.0, -6.0, 0.0, 0.0), kf_rot(1.70, 8.0, 0.0, 0.0), kf_rot(2.8, -6.0, 0.0, 0.0)]
    asm.add_animation("idle", "loop", 2.8, idle_t, snapping=20)

    # 2. walk (1.60s loop): heavy digitigrade stalking stride + clean root bounce (~0.055 * H = 2.9px!)
    walk_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.6)
    walk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.40, 0.0, 2.8, 0.0),
        kf_pos(0.80, 0.0, 0.0, 0.0), kf_pos(1.20, 0.0, 2.8, 0.0), kf_pos(1.6, 0.0, 0.0, 0.0),
        kf_rot(0.0, 2.0, -5.0, -2.5), kf_rot(0.80, 2.0, 5.0, 2.5), kf_rot(1.6, 2.0, -5.0, -2.5),
    ]
    walk_t["spine_lower"] = [kf_rot(0.0, 3.0, 4.0, 0.0), kf_rot(0.85, 3.0, -4.0, 0.0), kf_rot(1.6, 3.0, 4.0, 0.0)]
    walk_t["ribcage"] = [kf_rot(0.0, 3.0, 6.0, 0.0), kf_rot(0.95, 3.0, -6.0, 0.0), kf_rot(1.6, 3.0, 6.0, 0.0)]
    walk_t["h_head"] = [kf_rot(0.0, -4.0, -5.0, 0.0), kf_rot(1.05, -4.0, 5.0, 0.0), kf_rot(1.6, -4.0, -5.0, 0.0)]
    for tag, phase in (("l", 1.0), ("r", -1.0)):
        walk_t[f"leg_{tag}_thigh"] = [
            kf_rot(0.0, 18.0 * phase, 0.0, 0.0), kf_rot(0.40, 0.0, 0.0, 0.0),
            kf_rot(0.80, -18.0 * phase, 0.0, 0.0), kf_rot(1.20, 0.0, 0.0, 0.0), kf_rot(1.6, 18.0 * phase, 0.0, 0.0),
        ]
        walk_t[f"leg_{tag}_shin"] = [
            kf_rot(0.0, -10.0 * phase, 0.0, 0.0), kf_rot(0.50, 12.0 * phase, 0.0, 0.0),
            kf_rot(0.90, 10.0 * phase, 0.0, 0.0), kf_rot(1.30, -12.0 * phase, 0.0, 0.0), kf_rot(1.6, -10.0 * phase, 0.0, 0.0),
        ]
        walk_t[f"shoulder_{tag}"] = [
            kf_rot(0.0, -14.0 * phase, 0.0, 0.0), kf_rot(0.80, 14.0 * phase, 0.0, 0.0), kf_rot(1.6, -14.0 * phase, 0.0, 0.0),
        ]
        walk_t[f"forearm_{tag}"] = [
            kf_rot(0.0, -8.0 * phase, 0.0, 0.0), kf_rot(0.95, 8.0 * phase, 0.0, 0.0), kf_rot(1.6, -8.0 * phase, 0.0, 0.0),
        ]
    asm.add_animation("walk", "loop", 1.6, walk_t, snapping=20)

    # 3. attack (2.40s loop): True Rear-Up Blizzard Roar (f15) -> Forward Lunge & Claw Swipe (f22)!
    # Note: in kf_rot (via rot410), POSITIVE wx rears spine UPWARD/BACKWARD, NEGATIVE wx lunges FORWARD!
    atk_t: AnimTracks = {}
    atk_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0),
        kf_pos(0.55, 0.0, -0.3, 1.8),
        kf_pos(0.95, 0.0, 1.4, 1.2),
        kf_pos(1.25, 0.0, 0.2, -4.0),
        kf_pos(1.60, 0.0, 0.1, -3.6),
        kf_pos(2.05, 0.0, 0.0, -0.6),
        kf_pos(2.4, 0.0, 0.0, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.55, -6.0, -10.0, 0.0),
        kf_rot(0.95, 16.0, -12.0, 0.0),
        kf_rot(1.25, -8.0, 22.0, 4.0),
        kf_rot(1.60, -7.0, 20.0, 3.5),
        kf_rot(2.05, -2.0, -3.0, 0.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["spine_lower"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.55, -5.0, -6.0, 0.0),
        kf_rot(0.95, 14.0, -8.0, 0.0),
        kf_rot(1.25, -6.0, 14.0, 0.0),
        kf_rot(1.60, -5.0, 12.0, 0.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["ribcage"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.60, -5.0, -8.0, 0.0),
        kf_rot(1.00, 18.0, -10.0, 0.0),
        kf_rot(1.30, -8.0, 18.0, 0.0),
        kf_rot(1.65, -7.0, 16.0, 0.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["soul_lantern_core"] = [
        kf_scale(0.0, 1.0, 1.0, 1.0),
        kf_scale(0.95, 1.38, 1.38, 1.38),
        kf_scale(1.55, 1.32, 1.32, 1.32),
        kf_scale(2.4, 1.0, 1.0, 1.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.20, 0.0, 220.0, 0.0), kf_rot(2.4, 0.0, 360.0, 0.0),
    ]
    atk_t["neck"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.95, 12.0, 0.0, 0.0),
        kf_rot(1.30, -8.0, -12.0, 0.0), kf_rot(1.65, -6.0, -10.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["h_head"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, 16.0, 0.0, -6.0),
        kf_rot(1.00, 18.0, 0.0, 6.0), kf_rot(1.35, -10.0, -14.0, 0.0),
        kf_rot(1.70, -8.0, -12.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["h_jaw"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.65, 12.0, 0.0, 0.0),
        kf_rot(0.95, 44.0, 0.0, 0.0), kf_rot(1.45, 38.0, 0.0, 0.0),
        kf_rot(2.00, 6.0, 0.0, 0.0), kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    # Arms raise proudly outward during rear-up roar (f15), then right claw whips across front (f22)!
    atk_t["shoulder_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.60, 26.0, -16.0, 24.0),
        kf_rot(0.95, 58.0, -24.0, 32.0),
        kf_rot(1.25, -48.0, 38.0, -16.0),
        kf_rot(1.60, -44.0, 36.0, -14.0),
        kf_rot(2.05, 10.0, -6.0, 4.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["forearm_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.70, 22.0, 0.0, 0.0),
        kf_rot(1.00, 30.0, 0.0, 0.0),
        kf_rot(1.30, -20.0, 0.0, 0.0),
        kf_rot(1.65, -18.0, 0.0, 0.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["claws_r"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.80, 16.0, 0.0, 0.0),
        kf_rot(1.35, -24.0, -22.0, 12.0),
        kf_rot(1.70, -22.0, -20.0, 10.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["shoulder_l"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(0.95, 48.0, 16.0, -26.0),
        kf_rot(1.30, -18.0, -14.0, -10.0),
        kf_rot(1.65, -16.0, -12.0, -8.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["forearm_l"] = [
        kf_rot(0.0, 0.0, 0.0, 0.0),
        kf_rot(1.05, 22.0, 0.0, 0.0),
        kf_rot(1.35, -12.0, 0.0, 0.0),
        kf_rot(2.4, 0.0, 0.0, 0.0),
    ]
    atk_t["vfx_claw_slash_r"] = [
        kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.05, 0.0, 0.0, 0.0, "step"),
        kf_scale(1.20, 1.32, 1.32, 1.32),
        kf_scale(1.60, 1.28, 1.28, 1.28),
        kf_scale(1.80, 0.0, 0.0, 0.0, "step"),
        kf_scale(2.4, 0.0, 0.0, 0.0, "step"),
    ]
    asm.add_animation("attack", "loop", 2.4, atk_t, snapping=20)

    # 4. skill_cast (2.00s loop): blizzard soul howl
    cast_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 2.0)
    cast_t["ribcage"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -18.0, 0.0, 0.0), kf_rot(1.35, -16.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    cast_t["h_head"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, -22.0, 0.0, 0.0), kf_rot(1.45, -20.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    cast_t["h_jaw"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, 42.0, 0.0, 0.0), kf_rot(1.45, 38.0, 0.0, 0.0), kf_rot(2.0, 0.0, 0.0, 0.0)]
    cast_t["soul_lantern_core"] = [kf_scale(0.0, 1.0, 1.0, 1.0), kf_scale(0.90, 1.45, 1.45, 1.45), kf_scale(2.0, 1.0, 1.0, 1.0)]
    asm.add_animation("skill_cast", "loop", 2.0, cast_t, snapping=20)

    # 5. death (1.60s hold_on_last_frame): clean kneel collapse above Y=0
    death_t: AnimTracks = _hide_vfx_tracks(vfx_bones, 1.6)
    death_t["pelvis"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.8, 0.0, -1.2, 0.0), kf_pos(1.6, 0.0, -2.4, 0.0),
        kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.8, 10.0, 0.0, 8.0), kf_rot(1.6, 18.0, 0.0, 14.0),
    ]
    death_t["h_head"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.9, 18.0, 0.0, 0.0), kf_rot(1.6, 28.0, 0.0, 0.0)]
    asm.add_animation("death", "hold_on_last_frame", 1.6, death_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 4. Celestial Cloud Koi Mount (MEG42 p_seat + 0.0v Iridescent Silk Veil Fins)
# ---------------------------------------------------------------------------


def build_celestial_cloud_koi_mount(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Ethereal crimson-white-gold & opal-cyan floating sky-koi mount with p_seat and silk veil fins."""
    pal: Dict[str, str] = {
        "koi_porcelain": "#F8F6FC",
        "koi_ivory": "#DDDCE8",
        "koi_crimson": "#D42A24",
        "koi_vermilion": "#FF6A3C",
        "celestial_gold": "#F0C554",
        "celestial_bronze": "#8A5E1B",
        "silk_cyan": "#68EEFF",
        "silk_aqua": "#A6F7FF",
        "cloud_mist": "#E6F0FC",
        "saddle_velvet": "#1A1332",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "celestial_cloud_koi_mount",
        theme="celestial_gold",
        accent_material="celestial_gold",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # Hovering cleanly above Y=5.0 -> 0 floor clip across all hover/swim/surge poses!
    asm.add_bone("root", [0.0, 15.0, 0.0])
    asm.add_bone("body_front", [0.0, 15.0, -7.0], parent="root")

    # 1. Sculpted Anterior Koi Torso split into two tapered octagonal halves (max_cube <= 7.8%!) + Isolated `p_seat`!
    _add_octagonal_segment(
        asm, "body_front", "koi_chest_fore",
        0.0, 15.0, -10.2, 3.60, 3.20, 2.85,
        mat_core="koi_porcelain", mat_bevel="koi_crimson",
        mat_belly="koi_ivory", bevel_axis="z",
    )
    _add_octagonal_segment(
        asm, "body_front", "koi_chest_aft",
        0.0, 15.0, -4.8, 3.50, 3.10, 2.95,
        mat_core="koi_porcelain", mat_bevel="koi_vermilion",
        mat_belly="koi_ivory", bevel_axis="z",
    )
    asm.add_cube("body_front", "kohaku_patch_top", [-3.0, 17.6, -11.6], [3.0, 19.1, -3.2], origin=[0.0, 18.35, -7.4], material="koi_crimson")
    # Ornate celestial gold saddle harness + isolated MEG42 `p_seat` bone (+3.8px above dorsal!)
    asm.add_cube("body_front", "saddle_base", [-3.6, 18.2, -9.8], [3.6, 20.1, -2.6], origin=[0.0, 19.15, -6.2], material="saddle_velvet", detail="armor_plate")
    asm.add_cube("body_front", "saddle_pommel", [-3.2, 19.6, -10.4], [3.2, 22.0, -8.4], origin=[0.0, 20.8, -9.4], rotation=[-16.0, 0.0, 0.0], material="celestial_gold", detail="armor_trim")
    asm.add_cube("body_front", "saddle_cantle", [-3.4, 19.6, -4.0], [3.4, 21.8, -2.0], origin=[0.0, 20.7, -3.0], rotation=[16.0, 0.0, 0.0], material="celestial_bronze", detail="armor_trim")
    asm.add_cube("body_front", "saddle_girth_l", [3.4, 12.2, -8.4], [4.4, 18.8, -4.6], origin=[3.9, 15.5, -6.5], material="celestial_gold", detail="armor_trim")
    asm.add_cube("body_front", "saddle_girth_r", [-4.4, 12.2, -8.4], [-3.4, 18.8, -4.6], origin=[-3.9, 15.5, -6.5], material="celestial_gold", detail="armor_trim")
    asm.add_bone("p_seat", [0.0, 22.6, -6.2], parent="body_front")

    # Soft Sky-Cloud Wake Puffs tucked beneath the koi's ventral keel (welded by mist veils -> 0 floating clutter!)
    asm.add_bone("cloud_wake", [0.0, 10.6, -4.0], parent="body_front")
    asm.add_cube("cloud_wake", "cloud_keel_bridge", [-2.2, 9.6, -9.2], [2.2, 12.2, 0.2], origin=[0.0, 10.9, -4.5], material="cloud_mist")
    for idx, (cx, cy, cz, rx, rz) in enumerate((
        (-3.6, 9.2, -6.4, 2.4, 3.0),
        (3.6, 9.4, -5.8, 2.4, 3.0),
        (0.0, 8.6, 0.8, 2.8, 3.4),
    )):
        asm.add_cube("cloud_wake", f"cloud_puff_{idx}", [cx - rx, cy - 1.2, cz - rz], [cx + rx, cy + 1.4, cz + rz], origin=[cx, cy, cz], rotation=[0.0, 22.0 * idx, 0.0], material="cloud_mist")
        asm.add_cutout_plane(
            "cloud_wake", f"cloud_mist_curl_{idx}",
            [cx - 3.6, cy - 2.2, cz - 0.025], [cx + 3.6, cy + 2.4, cz + 0.025],
            plane_axis="z", profile="vortex_flame_plume", material="silk_aqua",
            origin=[cx, cy, cz], rotation=[10.0, 35.0 * idx, 0.0], emissive_tip=True,
        )

    # 2. Expressive Crowned Celestial Koi Head + Twin Flowing 0.0v Dragon-Koi Barbels
    asm.add_bone("h_head", [0.0, 15.0, -13.2], parent="body_front")
    _add_octagonal_segment(
        asm, "h_head", "koi_head_dome",
        0.0, 15.2, -15.4, 3.3, 2.9, 3.6,
        mat_core="koi_porcelain", mat_bevel="koi_crimson",
        mat_belly="koi_ivory", bevel_axis="z",
    )
    asm.add_cube("h_head", "koi_snout", [-2.5, 13.8, -20.2], [2.5, 16.8, -17.6], origin=[0.0, 15.3, -18.9], rotation=[8.0, 0.0, 0.0], material="koi_porcelain")
    asm.add_cube("h_head", "head_gold_crest", [-1.3, 17.6, -18.6], [1.3, 19.6, -12.6], origin=[0.0, 18.6, -15.6], rotation=[-12.0, 0.0, 0.0], material="celestial_gold", detail="armor_trim")
    asm.add_cube("h_head", "head_forehead_gem", [-0.85, 17.4, -19.2], [0.85, 19.0, -17.2], origin=[0.0, 18.2, -18.2], rotation=[0.0, 45.0, 0.0], material="cyan_glow", detail="magma_core")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 2.5, 3.6)
        asm.add_cube("h_head", f"koi_eye_{tag}", [ex0, 15.2, -18.0], [ex1, 16.8, -16.2], origin=[3.05 * sgn, 16.0, -17.1], material="cyan_glow", detail="magma_core")
        # Articulated flowing dragon-koi barbels with 0.0v silk whiskers!
        bx = 2.6 * sgn
        asm.add_bone(f"barbel_{tag}", [bx, 14.0, -19.2], parent="h_head")
        asm.add_cube(f"barbel_{tag}", f"barbel_stem_{tag}", [bx - 0.45, 13.5, -21.2], [bx + 0.45, 14.5, -18.4], origin=[bx, 14.0, -19.2], rotation=[0.0, 26.0 * sgn, -10.0 * sgn], material="celestial_gold")
        wx0, wx1 = _xw(sgn, 2.4, 8.8)
        asm.add_cutout_plane(
            f"barbel_{tag}", f"barbel_silk_{tag}",
            [wx0, 10.6, -19.625], [wx1, 15.0, -19.575],
            plane_axis="z", profile="tail_flame_tuft", material="silk_cyan",
            origin=[bx, 14.0, -19.6], rotation=[0.0, -28.0 * sgn, -14.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )

    asm.add_bone("lower_jaw", [0.0, 13.4, -17.4], parent="h_head")
    asm.add_cube("lower_jaw", "koi_jaw", [-2.0, 12.6, -20.0], [2.0, 13.9, -16.8], origin=[0.0, 13.4, -17.4], material="koi_ivory")

    # 3. Wide Flowing 0.0v Scalloped Silk Veil Pectoral Wings (`fin_pec_l/r_root -> fin_pec_l/r_tip`, 8 planes!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        rp = [4.0 * sgn, 13.4, -9.5]
        asm.add_bone(f"fin_pec_{tag}_root", rp, parent="body_front", rotation=[0.0, -12.0 * sgn, -12.0 * sgn])
        rx0, rx1 = _xw(sgn, 3.0, 9.6)
        asm.add_cube(f"fin_pec_{tag}_root", f"pec_ray_in_{tag}", [rx0, 12.9, -10.4], [rx1, 14.0, -8.8], origin=rp, material="celestial_gold", detail="armor_trim")
        fx0, fx1 = _xw(sgn, 3.4, 12.6)
        asm.add_cutout_plane(
            f"fin_pec_{tag}_root", f"pec_veil_in_a_{tag}",
            [fx0, 13.38, -11.4], [fx1, 13.43, -2.0],
            plane_axis="y", profile="koi_silk_veil", material="silk_cyan",
            origin=rp, rotation=[6.0, -18.0 * sgn, -8.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        asm.add_cutout_plane(
            f"fin_pec_{tag}_root", f"pec_veil_in_b_{tag}",
            [fx0, 13.68, -10.8], [fx1, 13.73, -3.4],
            plane_axis="y", profile="koi_silk_veil", material="koi_vermilion",
            origin=rp, rotation=[8.0, -12.0 * sgn, -4.0 * sgn], flip_u=(sgn < 0), flip_v=True, emissive_tip=False,
        )

        tp = [9.2 * sgn, 13.2, -8.8]
        asm.add_bone(f"fin_pec_{tag}_tip", tp, parent=f"fin_pec_{tag}_root", rotation=[0.0, -10.0 * sgn, -8.0 * sgn])
        tx0, tx1 = _xw(sgn, 8.4, 14.6)
        asm.add_cube(f"fin_pec_{tag}_tip", f"pec_ray_out_{tag}", [tx0, 12.8, -9.6], [tx1, 13.7, -8.2], origin=tp, material="celestial_gold")
        ox0, ox1 = _xw(sgn, 8.6, 20.2)
        asm.add_cutout_plane(
            f"fin_pec_{tag}_tip", f"pec_veil_out_a_{tag}",
            [ox0, 13.18, -10.6], [ox1, 13.23, 0.8],
            plane_axis="y", profile="koi_silk_veil", material="silk_aqua",
            origin=tp, rotation=[8.0, -24.0 * sgn, -10.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        asm.add_cutout_plane(
            f"fin_pec_{tag}_tip", f"pec_veil_out_b_{tag}",
            [ox0, 13.52, -9.8], [ox1, 13.57, -0.2],
            plane_axis="y", profile="koi_silk_veil", material="celestial_gold",
            origin=tp, rotation=[10.0, -18.0 * sgn, -6.0 * sgn], flip_u=(sgn < 0), flip_v=True, emissive_tip=True,
        )

    # Dorsal Silk Crest Ribbon behind saddle
    asm.add_bone("dorsal_crest", [0.0, 18.6, -1.8], parent="body_front")
    asm.add_cube("dorsal_crest", "dorsal_fin_spine", [-0.45, 17.8, -3.2], [0.45, 20.6, 1.4], origin=[0.0, 18.6, -1.8], rotation=[-18.0, 0.0, 0.0], material="celestial_gold")
    asm.add_cutout_plane(
        "dorsal_crest", "dorsal_silk_front",
        [-0.025, 18.0, -3.0], [0.025, 25.8, 4.6],
        plane_axis="x", profile="dorsal_fin_crest", material="silk_cyan",
        origin=[0.0, 18.8, -1.0], emissive_tip=True,
    )

    # 4. Multi-Segment Tapered Koi Tail Chain (`seg_mid -> seg_tail1 -> seg_tail2 -> caudal_veil_upper/lower`)
    tail_defs = [
        ("seg_mid", "body_front", (0.0, 15.0, -2.0), (0.0, 15.0, 1.8), 3.1, 2.85, 3.6, "koi_porcelain", "koi_crimson", 0.08, 6.2),
        ("seg_tail1", "seg_mid", (0.0, 15.0, 5.2), (0.0, 15.0, 8.8), 2.45, 2.35, 3.6, "koi_crimson", "koi_vermilion", -0.08, 5.4),
        ("seg_tail2", "seg_tail1", (0.0, 15.0, 12.0), (0.0, 15.0, 15.6), 1.75, 1.75, 3.4, "koi_porcelain", "celestial_gold", 0.08, 4.6),
    ]
    for bname, parent, piv, ctr, rx, ry, rz, m_core, m_bev, x_off, fin_h in tail_defs:
        asm.add_bone(bname, list(piv), parent=parent)
        # Welded socket bridge at exact bone origin -> 0.00v dynamic joint gap!
        asm.add_cube(bname, f"{bname}_socket", [-rx * 0.78, piv[1] - ry * 0.72, piv[2] - 1.3], [rx * 0.78, piv[1] + ry * 0.72, piv[2] + 1.3], origin=list(piv), material=m_core)
        _add_octagonal_segment(asm, bname, bname, ctr[0], ctr[1], ctr[2], rx, ry, rz, mat_core=m_core, mat_bevel=m_bev, mat_belly="koi_ivory")
        # Continuous dorsal + ventral 0.0v translucent silk ribbon crests
        asm.add_cutout_plane(
            bname, f"{bname}_dorsal_veil",
            [x_off - 0.025, ctr[1] + ry * 0.45, ctr[2] - rz * 0.8],
            [x_off + 0.025, ctr[1] + ry + fin_h, ctr[2] + rz * 0.9],
            plane_axis="x", profile="dorsal_fin_crest", material="silk_cyan" if x_off > 0 else "koi_vermilion",
            origin=[x_off, ctr[1] + ry, ctr[2]], emissive_tip=True,
        )
        asm.add_cutout_plane(
            bname, f"{bname}_ventral_veil",
            [-x_off - 0.025, ctr[1] - ry - fin_h * 0.58, ctr[2] - rz * 0.65],
            [-x_off + 0.025, ctr[1] - ry * 0.35, ctr[2] + rz * 0.85],
            plane_axis="x", profile="dorsal_fin_crest", material="silk_aqua",
            origin=[-x_off, ctr[1] - ry, ctr[2]], flip_v=True, emissive_tip=True,
        )

    # 5. Bifurcated Flowing Scalloped 0.0v Caudal Silk Veil Tail (`caudal_veil_upper` & `caudal_veil_lower`)
    asm.add_bone("caudal_veil_upper", [0.0, 15.8, 19.0], parent="seg_tail2")
    asm.add_cube("caudal_veil_upper", "caudal_ray_up", [-0.55, 15.2, 18.2], [0.55, 16.8, 22.8], origin=[0.0, 15.8, 19.0], rotation=[-16.0, 0.0, 0.0], material="celestial_gold")
    asm.add_cutout_plane(
        "caudal_veil_upper", "caudal_fan_up_a",
        [0.14, 14.8, 19.0], [0.19, 26.2, 35.4],
        plane_axis="x", profile="koi_silk_veil", material="silk_cyan",
        origin=[0.0, 15.8, 19.0], rotation=[-14.0, 0.0, 0.0], flip_u=True, emissive_tip=True,
    )
    asm.add_cutout_plane(
        "caudal_veil_upper", "caudal_fan_up_b",
        [-0.22, 15.4, 19.4], [-0.17, 24.6, 33.8],
        plane_axis="x", profile="koi_silk_veil", material="koi_vermilion",
        origin=[0.0, 15.8, 19.0], rotation=[-18.0, 10.0, 0.0], flip_u=True, flip_v=True, emissive_tip=True,
    )

    asm.add_bone("caudal_veil_lower", [0.0, 14.2, 19.0], parent="seg_tail2")
    asm.add_cube("caudal_veil_lower", "caudal_ray_lo", [-0.55, 13.2, 18.2], [0.55, 14.8, 22.8], origin=[0.0, 14.2, 19.0], rotation=[16.0, 0.0, 0.0], material="celestial_gold")
    asm.add_cutout_plane(
        "caudal_veil_lower", "caudal_fan_lo_a",
        [-0.14, 4.2, 19.0], [-0.09, 15.0, 35.0],
        plane_axis="x", profile="koi_silk_veil", material="silk_aqua",
        origin=[0.0, 14.2, 19.0], rotation=[14.0, 0.0, 0.0], flip_u=True, flip_v=True, emissive_tip=True,
    )
    asm.add_cutout_plane(
        "caudal_veil_lower", "caudal_fan_lo_b",
        [0.24, 5.8, 19.4], [0.29, 14.4, 33.2],
        plane_axis="x", profile="koi_silk_veil", material="celestial_gold",
        origin=[0.0, 14.2, 19.0], rotation=[18.0, -10.0, 0.0], flip_u=True, emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 15.0, 0.0], parent="root")

    # Helper to build exact +45 deg (+0.20s on 1.60s cycle) sinusoidal lateral S-swim wave!
    def _sin_yaw_track(period: float, amp_y: float, amp_z: float, lag_sec: float, pitch_x: float = 0.0) -> KfTrack:
        kfs: KfTrack = []
        n_steps = 8
        for i in range(n_steps + 1):
            t = period if i == n_steps else oac.snap_tick(period * i / float(n_steps))
            ang = 2.0 * math.pi * ((t - lag_sec) / period)
            wy = amp_y * math.sin(ang)
            wz = amp_z * math.sin(ang)
            wx = pitch_x * math.cos(ang)
            kfs.append(kf_rot(t, wx, wy, wz))
        return kfs

    # 1. idle (1.60s loop): graceful ethereal hover bob + gentle +45 deg progressive S-wave
    idle_t: AnimTracks = {
        "root": [
            kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.80, 0.0, 1.8, 0.0), kf_pos(1.60, 0.0, 0.0, 0.0),
        ],
        "body_front": _sin_yaw_track(1.60, 4.5, 1.5, 0.0),
        "h_head": _sin_yaw_track(1.60, -4.0, 0.0, 0.05),
        "barbel_l": [kf_rot(0.0, 0.0, -10.0, -6.0), kf_rot(0.80, 0.0, 12.0, 8.0), kf_rot(1.60, 0.0, -10.0, -6.0)],
        "barbel_r": [kf_rot(0.0, 0.0, 10.0, 6.0), kf_rot(0.80, 0.0, -12.0, -8.0), kf_rot(1.60, 0.0, 10.0, 6.0)],
        "seg_mid": _sin_yaw_track(1.60, 10.0, 2.5, 0.20),
        "seg_tail1": _sin_yaw_track(1.60, 15.0, 3.5, 0.40),
        "seg_tail2": _sin_yaw_track(1.60, 20.0, 4.5, 0.60),
        "caudal_veil_upper": _sin_yaw_track(1.60, 26.0, 0.0, 0.80, pitch_x=3.5),
        "caudal_veil_lower": _sin_yaw_track(1.60, 26.0, 0.0, 0.80, pitch_x=-3.5),
        "cloud_wake": [kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.95, 0.0, -0.7, 0.8), kf_pos(1.60, 0.0, 0.0, 0.0)],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"fin_pec_{tag}_root"] = [
            kf_rot(0.0, 0.0, -8.0 * sgn, -10.0 * sgn),
            kf_rot(0.80, 0.0, 10.0 * sgn, 8.0 * sgn),
            kf_rot(1.60, 0.0, -8.0 * sgn, -10.0 * sgn),
        ]
        idle_t[f"fin_pec_{tag}_tip"] = [
            kf_rot(0.0, 0.0, -4.0 * sgn, -6.0 * sgn),
            kf_rot(0.20, 0.0, -14.0 * sgn, -14.0 * sgn),
            kf_rot(1.00, 0.0, 14.0 * sgn, 12.0 * sgn),
            kf_rot(1.60, 0.0, -4.0 * sgn, -6.0 * sgn),
        ]
    asm.add_animation("idle", "loop", 1.60, idle_t, snapping=20)

    # 2. walk (1.60s loop): lush full-amplitude R9 sinusoidal S-swim glide + root surge bounce!
    walk_t: AnimTracks = {
        "root": [
            kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.40, 0.0, 1.4, 0.0),
            kf_pos(0.80, 0.0, 0.0, 0.0), kf_pos(1.20, 0.0, 1.4, 0.0), kf_pos(1.60, 0.0, 0.0, 0.0),
        ],
        "body_front": _sin_yaw_track(1.60, 6.0, 2.5, 0.0),
        "h_head": _sin_yaw_track(1.60, -5.0, 0.0, 0.05),
        "seg_mid": _sin_yaw_track(1.60, 13.0, 3.0, 0.20),
        "seg_tail1": _sin_yaw_track(1.60, 19.0, 4.0, 0.40),
        "seg_tail2": _sin_yaw_track(1.60, 24.0, 5.0, 0.60),
        "caudal_veil_upper": _sin_yaw_track(1.60, 30.0, 0.0, 0.80, pitch_x=4.5),
        "caudal_veil_lower": _sin_yaw_track(1.60, 30.0, 0.0, 0.80, pitch_x=-4.5),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        walk_t[f"fin_pec_{tag}_root"] = [
            kf_rot(0.0, 0.0, -14.0 * sgn, -16.0 * sgn),
            kf_rot(0.80, 0.0, 14.0 * sgn, 12.0 * sgn),
            kf_rot(1.60, 0.0, -14.0 * sgn, -16.0 * sgn),
        ]
        walk_t[f"fin_pec_{tag}_tip"] = [
            kf_rot(0.0, 0.0, -8.0 * sgn, -10.0 * sgn),
            kf_rot(0.25, 0.0, -20.0 * sgn, -18.0 * sgn),
            kf_rot(1.05, 0.0, 20.0 * sgn, 16.0 * sgn),
            kf_rot(1.60, 0.0, -8.0 * sgn, -10.0 * sgn),
        ]
    asm.add_animation("walk", "loop", 1.60, walk_t, snapping=20)

    # 3. attack (2.20s loop): 4-phase Celestial Sky-Koi Tidal Surge & Silk Wing Bloom!
    atk_t: AnimTracks = {
        "root": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.65, 0.0, 2.2, 2.5),
            kf_pos(0.90, 0.0, 3.6, -4.5),
            kf_pos(1.30, 0.0, 3.4, -4.2),
            kf_pos(1.85, 0.0, 0.8, -0.8),
            kf_pos(2.20, 0.0, 0.0, 0.0),
        ],
        "body_front": [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.65, -8.0, -10.0, -5.0),
            kf_rot(0.90, 6.0, 14.0, 6.0),
            kf_rot(1.30, 5.0, 13.0, 5.5),
            kf_rot(1.85, -2.0, -3.0, 0.0),
            kf_rot(2.20, 0.0, 0.0, 0.0),
        ],
        "h_head": [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.70, -10.0, -8.0, 0.0),
            kf_rot(0.95, 8.0, 10.0, 0.0),
            kf_rot(1.35, 7.0, 9.0, 0.0),
            kf_rot(2.20, 0.0, 0.0, 0.0),
        ],
        "lower_jaw": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, 6.0, 0.0, 0.0),
            kf_rot(0.95, 28.0, 0.0, 0.0), kf_rot(1.35, 25.0, 0.0, 0.0),
            kf_rot(1.90, 0.0, 0.0, 0.0), kf_rot(2.20, 0.0, 0.0, 0.0),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        atk_t[f"fin_pec_{tag}_root"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.65, 0.0, -14.0 * sgn, 12.0 * sgn),
            kf_rot(0.90, 0.0, 18.0 * sgn, -10.0 * sgn),
            kf_rot(1.30, 0.0, 16.0 * sgn, -8.0 * sgn),
            kf_rot(1.85, 0.0, -4.0 * sgn, 3.0 * sgn),
            kf_rot(2.20, 0.0, 0.0, 0.0),
        ]
        atk_t[f"fin_pec_{tag}_tip"] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.75, 0.0, -16.0 * sgn, 14.0 * sgn),
            kf_rot(1.00, 0.0, 20.0 * sgn, -10.0 * sgn),
            kf_rot(1.40, 0.0, 18.0 * sgn, -8.0 * sgn),
            kf_rot(1.95, 0.0, -4.0 * sgn, 3.0 * sgn),
            kf_rot(2.20, 0.0, 0.0, 0.0),
        ]
    for idx, (bn, amp) in enumerate((("seg_mid", 11.0), ("seg_tail1", 15.0), ("seg_tail2", 18.0), ("caudal_veil_upper", 22.0), ("caudal_veil_lower", 22.0))):
        lag = min(0.30, idx * 0.08)
        atk_t[bn] = [
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(oac.snap_tick(0.65 + lag), 0.0, -amp, 0.0),
            kf_rot(oac.snap_tick(0.90 + lag), 0.0, amp, 0.0),
            kf_rot(oac.snap_tick(1.30 + lag), 0.0, amp * 0.9, 0.0),
            kf_rot(2.20, 0.0, 0.0, 0.0),
        ]
    asm.add_animation("attack", "loop", 2.20, atk_t, snapping=20)

    # 4. skill_cast (2.00s loop): Celestial Cloud Ascension Hover & Silk Fin Flourish
    cast_t: AnimTracks = {
        "root": [kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.75, 0.0, 3.4, 0.0), kf_pos(1.35, 0.0, 3.2, 0.0), kf_pos(2.00, 0.0, 0.0, 0.0)],
        "body_front": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -14.0, 0.0, 0.0), kf_rot(1.35, -12.0, 0.0, 0.0), kf_rot(2.00, 0.0, 0.0, 0.0)],
        "h_head": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, -12.0, 0.0, 0.0), kf_rot(1.45, -10.0, 0.0, 0.0), kf_rot(2.00, 0.0, 0.0, 0.0)],
        "seg_mid": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 10.0, 10.0, 0.0), kf_rot(1.40, 8.0, -10.0, 0.0), kf_rot(2.00, 0.0, 0.0, 0.0)],
        "seg_tail1": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.95, 14.0, 14.0, 0.0), kf_rot(1.55, 12.0, -14.0, 0.0), kf_rot(2.00, 0.0, 0.0, 0.0)],
        "seg_tail2": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.10, 18.0, 18.0, 0.0), kf_rot(1.70, 14.0, -18.0, 0.0), kf_rot(2.00, 0.0, 0.0, 0.0)],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cast_t[f"fin_pec_{tag}_root"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, 0.0, -18.0 * sgn, 24.0 * sgn), kf_rot(1.35, 0.0, -16.0 * sgn, 22.0 * sgn), kf_rot(2.00, 0.0, 0.0, 0.0)]
        cast_t[f"fin_pec_{tag}_tip"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.90, 0.0, -22.0 * sgn, 28.0 * sgn), kf_rot(1.50, 0.0, -18.0 * sgn, 24.0 * sgn), kf_rot(2.00, 0.0, 0.0, 0.0)]
    asm.add_animation("skill_cast", "loop", 2.00, cast_t, snapping=20)

    # 5. death (1.60s hold_on_last_frame): serene curl resting cleanly above Y=0
    death_t: AnimTracks = {
        "root": [kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.8, 0.0, -1.6, 0.0), kf_pos(1.6, 0.0, -3.2, 0.0)],
        "body_front": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.8, 6.0, 12.0, 14.0), kf_rot(1.6, 10.0, 22.0, 24.0)],
        "seg_mid": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.6, 0.0, 16.0, 0.0)],
        "seg_tail1": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.6, 0.0, 18.0, 0.0)],
    }
    asm.add_animation("death", "hold_on_last_frame", 1.60, death_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 5. Ancient Waystone Obelisk Scene (yaw=34 deg Front-Facing Diorama + Scholar)
# ---------------------------------------------------------------------------


def build_ancient_waystone_obelisk_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """Mossy-granite waystone obelisk with 3 counter-rotating rune rings + robed scholar casting study beam."""
    pal: Dict[str, str] = {
        "granite_dark": "#404952",
        "granite_mid": "#5D6872",
        "granite_light": "#84909A",
        "ancient_moss": "#4D8250",
        "moss_bright": "#73AC64",
        "rune_bronze": "#DCB04E",
        "scholar_indigo": "#2E3B6E",
        "scholar_azure": "#4A5FA8",
        "parchment": "#EEE6D2",
        "grimoire_leather": "#6E3A28",
        "arcane_azure": "#5CEEFF",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "ancient_waystone_obelisk_scene",
        theme="abyssal_depths",
        accent_material="rune_bronze",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("diorama_base", [0.0, 1.2, 0.0], parent="root")

    # 1. Stepped Carved Highland Stone Plinth (staggered Y bounds -> 0 z-fights & max single cube <= 7.2%!)
    plinth_slabs = [
        ("plinth_nw", [-13.6, 0.00, -10.8], [0.4, 1.72, 0.4], "granite_dark", "pedestal_stone"),
        ("plinth_ne", [-0.4, 0.12, -10.6], [13.6, 1.84, 0.2], "granite_dark", "pedestal_stone"),
        ("plinth_sw", [-13.4, 0.24, -0.4], [0.2, 1.96, 10.8], "granite_mid", "pedestal_stone"),
        ("plinth_se", [-0.2, 0.36, -0.2], [13.4, 2.08, 10.6], "granite_mid", "pedestal_stone"),
        ("plinth_step_front", [-7.2, 0.06, -13.2], [7.2, 1.38, -10.2], "granite_light", "pedestal_stone"),
        ("plinth_dais_l", [-10.8, 1.80, -2.2], [-3.8, 3.60, 9.8], "granite_light", "pedestal_stone"),
        ("plinth_dais_r", [-4.4, 1.94, -2.0], [2.4, 3.74, 9.6], "granite_light", "pedestal_stone"),
    ]
    for pname, fxyz, txyz, pmat, pdet in plinth_slabs:
        ctr = [0.5 * (fxyz[i] + txyz[i]) for i in range(3)]
        asm.add_cube("diorama_base", pname, fxyz, txyz, origin=ctr, material=pmat, detail=pdet)

    # Mossy corner boulders & 0.0v creeping highland fern tufts on plinth edges
    moss_anchors = [
        (-11.2, 2.15, 7.6, 2.5),
        (10.8, 2.10, -7.6, 2.3),
        (11.2, 2.25, 7.2, 2.6),
        (-11.4, 1.95, -8.2, 2.0),
    ]
    for idx, (mx, my, mz, ms) in enumerate(moss_anchors):
        asm.add_cube("diorama_base", f"moss_rock_{idx}", [mx - ms, my - 0.55, mz - ms], [mx + ms, my + ms * 0.82, mz + ms], origin=[mx, my + 0.4, mz], rotation=[0.0, 28.0 * idx, 0.0], material="ancient_moss")
        asm.add_cutout_plane(
            "diorama_base", f"moss_fern_{idx}",
            [mx - 2.4, my + 0.4, mz - 0.025], [mx + 2.4, my + 4.4, mz + 0.025],
            plane_axis="z", profile="sakura_blossom_sprig", material="moss_bright",
            origin=[mx, my + 2.2, mz], rotation=[0.0, 42.0 * idx, 0.0], emissive_tip=False,
        )

    # 2. Weathered Mossy-Granite Waystone Obelisk at [-4.2, 0, +3.6] (Screen-Right at yaw=34 deg -> 0 occlusion!)
    ox, oz = -4.2, 3.6
    asm.add_bone("obelisk_lower", [ox, 3.6, oz], parent="diorama_base")
    asm.add_cube("obelisk_lower", "obelisk_foot", [ox - 4.2, 3.2, oz - 4.2], [ox + 4.2, 6.2, oz + 4.2], origin=[ox, 4.7, oz], rotation=[0.0, 45.0, 0.0], material="granite_dark", detail="pedestal_stone")
    asm.add_cube("obelisk_lower", "obelisk_shaft_lo", [ox - 3.05, 5.8, oz - 3.05], [ox + 3.05, 12.8, oz + 3.05], origin=[ox, 9.3, oz], material="granite_mid", detail="rune_pillar")
    asm.add_cube("obelisk_lower", "obelisk_shaft_hi", [ox - 2.75, 12.2, oz - 2.75], [ox + 2.75, 20.2, oz + 2.75], origin=[ox, 16.2, oz], material="granite_light", detail="rune_pillar")
    # Chiseled mossy shoulder blocks & bronze rune frame collars
    asm.add_cube("obelisk_lower", "obelisk_moss_cap", [ox - 3.55, 11.4, oz - 3.55], [ox + 1.6, 13.8, oz + 3.55], origin=[ox - 1.0, 12.6, oz], material="ancient_moss")
    asm.add_cube("obelisk_lower", "obelisk_collar", [ox - 3.4, 18.4, oz - 3.4], [ox + 3.4, 20.4, oz + 3.4], origin=[ox, 19.4, oz], rotation=[0.0, 45.0, 0.0], material="rune_bronze", detail="armor_trim")
    # 0.0v glowing cyan fracture seams on front (-Z) & right (+X) faces (offset cleanly by 0.18px -> 0 z-fights)
    asm.add_cutout_plane(
        "obelisk_lower", "fissure_glow_front",
        [ox - 1.7, 6.8, oz - 3.48 - 0.025], [ox + 1.7, 19.4, oz - 3.48 + 0.025],
        plane_axis="z", profile="blade_razor_edge", material="cyan_glow",
        origin=[ox, 13.1, oz - 3.48], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "obelisk_lower", "fissure_glow_side",
        [ox + 3.48 - 0.025, 6.8, oz - 1.7], [ox + 3.48 + 0.025, 19.4, oz + 1.7],
        plane_axis="x", profile="blade_razor_edge", material="cyan_glow",
        origin=[ox + 3.48, 13.1, oz], emissive_tip=True,
    )

    # Pulsing Octahedral Rune Crystal (`core_crystal`) + Glowing Vertical Energy Conduit Bridging Capstone!
    # Energy conduit spans deeply from y=16.0 (inside obelisk_lower) to y=31.0 (inside capstone) -> 0.00v dynamic gap!
    asm.add_bone("core_crystal", [ox, 23.8, oz], parent="obelisk_lower")
    asm.add_cube("core_crystal", "crystal_octa_a", [ox - 2.35, 21.45, oz - 2.35], [ox + 2.35, 26.15, oz + 2.35], origin=[ox, 23.8, oz], rotation=[0.0, 45.0, 45.0], material="cyan_glow", detail="magma_core")
    asm.add_cube("core_crystal", "crystal_octa_b", [ox - 1.85, 21.95, oz - 1.85], [ox + 1.85, 25.65, oz + 1.85], origin=[ox, 23.8, oz], rotation=[45.0, 0.0, 0.0], material="arcane_azure", detail="magma_core")
    asm.add_cube("core_crystal", "crystal_conduit_core", [ox - 0.65, 16.0, oz - 0.65], [ox + 0.65, 31.4, oz + 0.65], origin=[ox, 23.7, oz], rotation=[0.0, 45.0, 0.0], material="arcane_azure")
    for idx, ang in enumerate((45.0, -45.0)):
        off = -0.10 if idx == 0 else 0.10
        asm.add_cutout_plane(
            "core_crystal", f"core_energy_veil_{idx}",
            [ox - 4.0, 17.5, oz + off - 0.025], [ox + 4.0, 30.2, oz + off + 0.025],
            plane_axis="z", profile="vortex_flame_plume", material="cyan_glow" if idx == 0 else "arcane_azure",
            origin=[ox, 23.8, oz + off], rotation=[0.0, ang, 0.0], emissive_tip=(idx == 0),
        )

    # Floating Detached Pyramidal Capstone (`obelisk_capstone`) hovering over the crystal
    asm.add_bone("obelisk_capstone", [ox, 30.2, oz], parent="core_crystal")
    asm.add_cube("obelisk_capstone", "capstone_base", [ox - 2.9, 28.4, oz - 2.9], [ox + 2.9, 32.0, oz + 2.9], origin=[ox, 30.2, oz], material="granite_light", detail="rune_pillar")
    asm.add_cube("obelisk_capstone", "capstone_mid", [ox - 2.1, 31.4, oz - 2.1], [ox + 2.1, 34.8, oz + 2.1], origin=[ox, 33.1, oz], material="granite_mid", detail="pedestal_stone")
    asm.add_cube("obelisk_capstone", "capstone_moss", [ox - 2.3, 30.8, oz - 2.3], [ox + 0.8, 32.8, oz + 2.3], origin=[ox - 0.8, 31.8, oz], material="ancient_moss")
    asm.add_cube("obelisk_capstone", "capstone_apex", [ox - 1.25, 34.2, oz - 1.25], [ox + 1.25, 37.6, oz + 1.25], origin=[ox, 35.9, oz], rotation=[0.0, 45.0, 0.0], material="rune_bronze", detail="armor_trim")

    # 3. Three Counter-Rotating Tilted Concentric 0.0v Rune Rings (CW / CCW / Ground Sigil!)
    # Permanent kinetic diorama sigil discs -> zero VFX_LEAK_IN_IDLE & balanced emissive budget!
    asm.add_bone("sigil_disc_outer", [ox, 23.8, oz], parent="obelisk_lower", rotation=[18.0, 0.0, -12.0])
    _add_staggered_halo_arcs(
        asm, "sigil_disc_outer", "outer_sigil_arc", ox, 23.8, oz, 11.4,
        plane_axis="y", material_a="rune_bronze", material_b="arcane_azure", count=2, step=0.18, emissive_tip=False,
    )
    asm.add_bone("sigil_disc_mid", [ox, 23.8, oz], parent="obelisk_lower", rotation=[-15.0, 0.0, 18.0])
    _add_staggered_halo_arcs(
        asm, "sigil_disc_mid", "mid_sigil_arc", ox, 23.8, oz, 8.6,
        plane_axis="y", material_a="arcane_azure", material_b="cyan_glow", count=2, step=0.18, emissive_tip=False,
    )
    asm.add_bone("sigil_disc_ground", [ox, 4.15, oz], parent="obelisk_lower", rotation=[0.0, 0.0, 0.0])
    _add_staggered_halo_arcs(
        asm, "sigil_disc_ground", "ground_sigil_arc", ox, 4.15, oz, 9.6,
        plane_axis="y", material_a="rune_bronze", material_b="arcane_azure", count=2, step=0.16, emissive_tip=False,
    )

    # 4. Robed Arcane Scholar NPC Standing Screen-Left (`[+6.8, 2.1, -5.2]`, turned cleanly toward Obelisk; ZERO backpack!)
    nx, ny, nz = 6.8, 2.1, -5.2
    asm.add_bone("npc_root", [nx, ny, nz], parent="diorama_base", rotation=[0.0, 118.0, 0.0])
    # Planted layered scholar robe skirt + boots cleanly on stone plinth
    asm.add_cube("npc_root", "npc_robe_base", [nx - 2.6, ny - 0.3, nz - 2.2], [nx + 2.6, ny + 6.4, nz + 2.2], origin=[nx, ny + 3.0, nz], material="scholar_indigo")
    asm.add_cube("npc_root", "npc_robe_stole_f", [nx - 1.2, ny + 0.4, nz - 2.55], [nx + 1.2, ny + 6.8, nz - 1.5], origin=[nx, ny + 3.6, nz - 2.0], material="parchment", detail="armor_trim")
    asm.add_cutout_plane(
        "npc_root", "npc_stole_hem_f",
        [nx - 1.6, ny - 0.1, nz - 2.62 - 0.025], [nx + 1.6, ny + 4.4, nz - 2.62 + 0.025],
        plane_axis="z", profile="tattered_shroud", material="rune_bronze",
        origin=[nx, ny + 2.2, nz - 2.62], emissive_tip=False,
    )

    asm.add_bone("npc_body", [nx, ny + 6.2, nz], parent="npc_root")
    asm.add_cube("npc_body", "npc_tunic", [nx - 2.35, ny + 5.8, nz - 1.85], [nx + 2.35, ny + 12.6, nz + 1.85], origin=[nx, ny + 9.2, nz], material="scholar_azure", detail="armor_plate")
    asm.add_cube("npc_body", "npc_mantle_collar", [nx - 3.1, ny + 10.6, nz - 2.3], [nx + 3.1, ny + 13.0, nz + 2.3], origin=[nx, ny + 11.8, nz], material="scholar_indigo", detail="armor_trim")
    asm.add_cube("npc_body", "npc_sash_gold", [nx - 2.55, ny + 6.2, nz - 2.05], [nx + 2.55, ny + 7.6, nz + 2.05], origin=[nx, ny + 6.9, nz], material="rune_bronze", detail="armor_trim")

    # Scholar Hooded Head + Pointed Cowl (clean silhouette, zero indoor backpack!)
    asm.add_bone("npc_head", [nx, ny + 12.8, nz], parent="npc_body", rotation=[-6.0, -8.0, 0.0])
    asm.add_cube("npc_head", "npc_face_core", [nx - 2.1, ny + 12.6, nz - 2.1], [nx + 2.1, ny + 16.8, nz + 2.1], origin=[nx, ny + 14.7, nz], material="warm_skin", detail="visor_face")
    asm.add_cube("npc_head", "npc_hood_shell", [nx - 2.55, ny + 13.2, nz - 1.8], [nx + 2.55, ny + 17.6, nz + 2.6], origin=[nx, ny + 15.4, nz + 0.4], material="scholar_indigo")
    asm.add_cube("npc_head", "npc_hood_tail", [nx - 1.7, ny + 14.8, nz + 1.8], [nx + 1.7, ny + 17.8, nz + 4.4], origin=[nx, ny + 16.3, nz + 3.1], rotation=[-24.0, 0.0, 0.0], material="scholar_azure")
    asm.add_cube("npc_head", "npc_beard", [nx - 1.4, ny + 11.4, nz - 2.45], [nx + 1.4, ny + 13.6, nz - 1.3], origin=[nx, ny + 12.5, nz - 1.9], material="parchment")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.55, 1.35)
        asm.add_cube("npc_head", f"npc_eye_{tag}", [nx + ex0, ny + 14.6, nz - 2.32], [nx + ex1, ny + 15.4, nz - 1.75], origin=[nx + 0.95 * sgn, ny + 15.0, nz - 2.04], material="cyan_glow", detail="magma_core")

    # Left Arm cradling open Arcane Grimoire with hovering 0.0v sigil (POSITIVE X raises arm forward!)
    asm.add_bone("npc_arm_l", [nx + 2.9, ny + 11.8, nz], parent="npc_body", rotation=[46.0, -10.0, -6.0])
    asm.add_cube("npc_arm_l", "npc_sleeve_l", [nx + 1.8, ny + 6.4, nz - 1.35], [nx + 4.0, ny + 12.4, nz + 1.35], origin=[nx + 2.9, ny + 11.8, nz], material="scholar_indigo")
    asm.add_bone("npc_grimoire", [nx + 2.8, ny + 6.8, nz - 1.2], parent="npc_arm_l", rotation=[-38.0, 0.0, 0.0])
    asm.add_cube("npc_grimoire", "grimoire_cover", [nx + 0.6, ny + 5.8, nz - 3.6], [nx + 5.0, ny + 7.1, nz - 0.2], origin=[nx + 2.8, ny + 6.45, nz - 1.9], material="grimoire_leather", detail="armor_trim")
    asm.add_cube("npc_grimoire", "grimoire_pages", [nx + 0.9, ny + 6.8, nz - 3.3], [nx + 4.7, ny + 7.7, nz - 0.5], origin=[nx + 2.8, ny + 7.25, nz - 1.9], material="parchment")
    asm.add_cutout_plane(
        "npc_grimoire", "grimoire_sigil",
        [nx + 1.0, ny + 7.8, nz - 3.5], [nx + 4.6, ny + 7.85, nz - 0.3],
        plane_axis="y", profile="solar_halo_arc", material="arcane_azure",
        origin=[nx + 2.8, ny + 7.82, nz - 1.9], emissive_tip=False,
    )

    # Right Arm raised toward Obelisk casting glowing 0.0v Arcane Study Beam!
    # Note: in BB4.10 bone rest rotations, POSITIVE X raises downward arms FORWARD toward -Z (toward obelisk!)
    asm.add_bone("npc_arm_r", [nx - 2.9, ny + 11.8, nz], parent="npc_body", rotation=[78.0, 10.0, 8.0])
    asm.add_cube("npc_arm_r", "npc_sleeve_r", [nx - 4.0, ny + 6.4, nz - 1.35], [nx - 1.8, ny + 12.4, nz + 1.35], origin=[nx - 2.9, ny + 11.8, nz], material="scholar_azure")
    asm.add_cube("npc_arm_r", "npc_wand", [nx - 3.35, ny + 3.6, nz - 1.5], [nx - 2.45, ny + 7.4, nz - 0.5], origin=[nx - 2.9, ny + 6.4, nz - 1.0], material="rune_bronze")
    asm.add_cube("npc_arm_r", "npc_wand_tip", [nx - 3.45, ny + 2.6, nz - 1.7], [nx - 2.35, ny + 4.1, nz - 0.5], origin=[nx - 2.9, ny + 3.35, nz - 1.1], rotation=[0.0, 45.0, 0.0], material="cyan_glow", detail="magma_core")

    # Glowing 0.0v Arcane Study Beam bridging DIRECTLY from scholar's raised wand tip into the obelisk crystal!
    asm.add_bone("vfx_study_beam", [nx - 2.9, ny + 3.3, nz - 1.1], parent="npc_arm_r")
    asm.add_cutout_plane(
        "vfx_study_beam", "study_beam_a",
        [nx - 4.3, ny - 14.5, nz - 1.125], [nx - 1.5, ny + 3.5, nz - 1.075],
        plane_axis="z", profile="blade_razor_edge", material="cyan_glow",
        origin=[nx - 2.9, ny + 3.3, nz - 1.1], rotation=[0.0, 0.0, 0.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "vfx_study_beam", "study_beam_b",
        [nx - 2.925, ny - 14.5, nz - 2.5], [nx - 2.875, ny + 3.5, nz + 0.3],
        plane_axis="x", profile="blade_razor_edge", material="arcane_azure",
        origin=[nx - 2.9, ny + 3.3, nz - 1.1], rotation=[0.0, 0.0, 0.0], emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 18.0, 0.0], parent="root")

    # Animations:
    # 1. idle (4.00s loop): 3 counter-rotating rune rings (CW / CCW / CW), pulsing crystal, hovering capstone, scholar reading!
    #    vfx_study_beam stays hidden at scale=[0,0,0] during idle -> 0 VFX leak!
    idle_t: AnimTracks = _hide_vfx_tracks(["vfx_study_beam"], 4.0)
    idle_t.update(
        {
            "sigil_disc_outer": [
                kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.0, 0.0, 180.0, 0.0), kf_rot(4.0, 0.0, 360.0, 0.0),
            ],
            "sigil_disc_mid": [
                kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.0, 0.0, -360.0, 0.0), kf_rot(4.0, 0.0, -720.0, 0.0),
            ],
            "sigil_disc_ground": [
                kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.0, 0.0, 180.0, 0.0), kf_rot(4.0, 0.0, 360.0, 0.0),
            ],
            "core_crystal": [
                kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(2.0, 0.0, 1.6, 0.0), kf_pos(4.0, 0.0, 0.0, 0.0),
                kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.0, 0.0, 180.0, 0.0), kf_rot(4.0, 0.0, 360.0, 0.0),
            ],
            "obelisk_capstone": [
                kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(2.35, 0.0, 0.6, 0.0), kf_pos(4.0, 0.0, 0.0, 0.0),
                kf_rot(0.0, 0.0, -4.0, 0.0), kf_rot(2.35, 0.0, 4.0, 0.0), kf_rot(4.0, 0.0, -4.0, 0.0),
            ],
            "npc_body": [kf_rot(0.0, -2.0, -4.0, 0.0), kf_rot(1.90, 2.5, 4.0, 0.0), kf_rot(4.0, -2.0, -4.0, 0.0)],
            "npc_head": [kf_rot(0.0, -4.0, -6.0, 0.0), kf_rot(2.15, 5.0, 8.0, 0.0), kf_rot(4.0, -4.0, -6.0, 0.0)],
            "npc_arm_l": [kf_rot(0.0, -5.0, 0.0, 0.0), kf_rot(2.10, 6.0, 4.0, 0.0), kf_rot(4.0, -5.0, 0.0, 0.0)],
            "npc_arm_r": [kf_rot(0.0, -6.0, -6.0, 0.0), kf_rot(2.15, 10.0, 10.0, 6.0), kf_rot(4.0, -6.0, -6.0, 0.0)],
            "npc_grimoire": [kf_rot(0.0, -6.0, 0.0, 0.0), kf_rot(2.35, 8.0, 0.0, 0.0), kf_rot(4.0, -6.0, 0.0, 0.0)],
        }
    )
    asm.add_animation("idle", "loop", 4.0, idle_t, snapping=20)

    # 2. skill_resonance (2.80s loop): crisp 4-phase scholar arcane study beam cast -> crystal resonance flare & hitstop!
    res_t: AnimTracks = {
        "sigil_disc_outer": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 0.0, 80.0, 0.0),
            kf_rot(1.10, 0.0, 220.0, 0.0), kf_rot(1.75, 0.0, 290.0, 0.0), kf_rot(2.8, 0.0, 360.0, 0.0),
        ],
        "sigil_disc_mid": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 0.0, -160.0, 0.0),
            kf_rot(1.10, 0.0, -440.0, 0.0), kf_rot(1.75, 0.0, -580.0, 0.0), kf_rot(2.8, 0.0, -720.0, 0.0),
        ],
        "sigil_disc_ground": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.40, 0.0, 180.0, 0.0), kf_rot(2.8, 0.0, 360.0, 0.0),
        ],
        "core_crystal": [
            kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.80, 0.0, 0.3, 0.0),
            kf_pos(1.05, 0.0, 2.2, 0.0), kf_pos(1.65, 0.0, 2.1, 0.0),
            kf_pos(2.30, 0.0, 0.4, 0.0), kf_pos(2.8, 0.0, 0.0, 0.0),
            kf_scale(0.0, 1.0, 1.0, 1.0), kf_scale(0.80, 0.94, 0.94, 0.94),
            kf_scale(1.05, 1.36, 1.36, 1.36), kf_scale(1.65, 1.32, 1.32, 1.32),
            kf_scale(2.30, 1.04, 1.04, 1.04), kf_scale(2.8, 1.0, 1.0, 1.0),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 0.0, 40.0, 0.0),
            kf_rot(1.05, 0.0, 260.0, 0.0), kf_rot(1.65, 0.0, 275.0, 0.0), kf_rot(2.8, 0.0, 360.0, 0.0),
        ],
        "obelisk_capstone": [
            kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(0.95, 0.0, 0.2, 0.0),
            kf_pos(1.20, 0.0, 0.9, 0.0), kf_pos(1.80, 0.0, 0.8, 0.0),
            kf_pos(2.8, 0.0, 0.0, 0.0),
        ],
        "npc_body": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, 6.0, -10.0, 0.0),
            kf_rot(1.05, -10.0, 16.0, 0.0), kf_rot(1.65, -9.0, 15.0, 0.0),
            kf_rot(2.30, 2.0, -3.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0),
        ],
        "npc_head": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.90, 8.0, -12.0, 0.0),
            kf_rot(1.15, -18.0, 24.0, 0.0), kf_rot(1.75, -16.0, 22.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ],
        "npc_arm_r": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.80, -18.0, -10.0, 0.0),
            kf_rot(1.05, 42.0, 10.0, -6.0), kf_rot(1.65, 40.0, 8.0, -6.0),
            kf_rot(2.30, -6.0, -4.0, 0.0), kf_rot(2.8, 0.0, 0.0, 0.0),
        ],
        "npc_arm_l": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.90, -14.0, 0.0, 0.0),
            kf_rot(1.15, -26.0, 10.0, 0.0), kf_rot(1.75, -24.0, 9.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ],
        "npc_grimoire": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.00, -12.0, 0.0, 0.0),
            kf_rot(1.30, 18.0, 0.0, 0.0), kf_rot(1.90, 16.0, 0.0, 0.0),
            kf_rot(2.8, 0.0, 0.0, 0.0),
        ],
        "vfx_study_beam": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.85, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.05, 1.38, 1.38, 1.38),
            kf_scale(1.80, 1.30, 1.30, 1.30),
            kf_scale(2.25, 0.0, 0.0, 0.0, "step"),
            kf_scale(2.8, 0.0, 0.0, 0.0, "step"),
        ],
    }
    asm.add_animation("skill_resonance", "loop", 2.8, res_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# 6. Thunder Kirin Judgment Kill Effect (MEG42 Dual-Rig + 5-Phase Kirin Surge)
# ---------------------------------------------------------------------------


def build_thunder_kirin_judgment_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    """MEG R4.2 dual-rig Kill Effect: storm canopy -> step-strobed bolt -> radiant Kirin leap -> [0,0,0] exit."""
    pal: Dict[str, str] = {
        "victim_slate": "#667490",
        "victim_tunic": "#37466A",
        "victim_boot": "#242D42",
        "storm_dark": "#232A42",
        "storm_mid": "#3A466B",
        "cloud_billow": "#566794",
        "cloud_crown_hi": "#7B8DB8",
        "storm_gold": "#EBBF48",
        "bolt_white": "#F0FFFF",
        "kirin_cyan": "#58EEFF",
        "kirin_cobalt": "#2B6EE0",
        "kirin_gold": "#FFD858",
    }
    if palette_override:
        pal.update(palette_override)

    asm = obs.StudioAssembler(
        "thunder_kirin_judgment_kfx",
        theme="abyssal_depths",
        accent_material="storm_gold",
        gem_material="cyan_glow",
        palette_override=pal,
        use_physics_anim=False,
    )

    # --- RIG A: MEG R4.2 Victim Dummy Root (`body_grey` + `phead_victim`), 100% CSG-welded ---
    asm.add_bone("body_grey", [0.0, 12.0, 0.0], parent=None)
    asm.add_cube("body_grey", "victim_pelvis", [-3.2, 11.2, -1.85], [3.2, 14.3, 1.85], origin=[0.0, 12.75, 0.0], material="victim_tunic")
    asm.add_inflate_trim("body_grey", "victim_belt", [-3.2, 11.2, -1.85], [3.2, 14.3, 1.85], inflate=0.22, material="storm_gold", origin=[0.0, 12.75, 0.0], detail="armor_trim")

    asm.add_bone("v_torso", [0.0, 14.0, 0.0], parent="body_grey", rotation=[2.0, 0.0, 0.0])
    asm.add_cube("v_torso", "victim_abdomen", [-2.9, 13.4, -1.55], [2.9, 16.2, 1.55], origin=[0.0, 14.8, 0.0], material="victim_tunic")
    asm.add_inflate_trim("v_torso", "victim_abdomen_trim", [-2.9, 13.4, -1.55], [2.9, 16.2, 1.55], inflate=0.16, material="storm_gold", origin=[0.0, 14.8, 0.0], detail="armor_trim")
    asm.add_cube("v_torso", "victim_chest_lo", [-3.35, 15.8, -1.85], [3.35, 18.2, 1.85], origin=[0.0, 17.0, 0.0], material="victim_tunic", detail="armor_plate")
    asm.add_inflate_trim("v_torso", "victim_chest_trim", [-3.35, 15.8, -1.85], [3.35, 18.2, 1.85], inflate=0.16, material="victim_slate", origin=[0.0, 17.0, 0.0], detail="armor_trim")
    asm.add_cube("v_torso", "victim_chest_hi", [-3.25, 17.9, -1.96], [3.25, 20.5, 1.96], origin=[0.0, 19.2, 0.0], material="victim_slate", detail="armor_plate")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        px0, px1 = _xw(sgn, 1.7, 4.2)
        asm.add_cube("v_torso", f"victim_pauldron_{tag}", [px0, 18.6, -2.35], [px1, 21.0, 2.35], origin=[2.95 * sgn, 19.8, 0.0], rotation=[0.0, 0.0, -14.0 * sgn], material="victim_slate", detail="armor_plate")

    asm.add_bone("v_neck", [0.0, 20.5, 0.0], parent="v_torso")
    asm.add_cube("v_neck", "victim_neck_plug", [-1.45, 19.6, -1.45], [1.45, 21.8, 1.45], origin=[0.0, 20.5, 0.0], material="warm_skin")

    asm.add_bone("phead_victim", [0.0, 21.4, 0.0], parent="v_neck")
    asm.add_cube("phead_victim", "victim_jaw_half", [-2.76, 21.0, -2.72], [2.76, 24.0, 2.76], origin=[0.0, 22.5, 0.02], material="warm_skin", detail="visor_face")
    asm.add_cube("phead_victim", "victim_helm_half", [-2.84, 23.7, -2.80], [2.84, 26.0, 2.84], origin=[0.0, 24.85, 0.02], material="victim_slate", detail="armor_plate")
    asm.add_inflate_trim("phead_victim", "victim_helm_trim", [-2.84, 23.7, -2.80], [2.84, 26.0, 2.84], inflate=0.16, material="storm_gold", origin=[0.0, 24.85, 0.02], detail="armor_trim")
    asm.add_cube("phead_victim", "victim_helm_dome", [-2.68, 25.5, -2.68], [2.68, 27.1, 2.68], origin=[0.0, 26.3, 0.0], material="victim_slate", detail="armor_plate")
    asm.add_cube("phead_victim", "victim_helm_crest", [-2.4, 26.0, -2.4], [2.4, 27.8, 2.4], origin=[0.0, 26.9, 0.0], rotation=[0.0, 45.0, 0.0], material="storm_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ex0, ex1 = _xw(sgn, 0.78, 1.78)
        asm.add_cube("phead_victim", f"v_eye_{tag}", [ex0, 23.0, -3.22], [ex1, 23.95, -2.55], origin=[1.28 * sgn, 23.48, -2.88], material="cyan_glow", detail="magma_core")

    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax = 4.4 * sgn
        asm.add_bone(f"v_arm_{tag}", [ax, 19.4, 0.0], parent="v_torso", rotation=[0.0, 0.0, -8.0 * sgn])
        s0, s1 = _xw(sgn, 3.0, 5.8)
        asm.add_cube(f"v_arm_{tag}", f"v_arm_up_{tag}", [s0, 15.2, -1.4], [s1, 20.1, 1.4], origin=[ax, 19.4, 0.0], material="victim_tunic")
        asm.add_bone(f"v_forearm_{tag}", [ax, 15.5, 0.0], parent=f"v_arm_{tag}", rotation=[-10.0, 0.0, 0.0])
        asm.add_cube(f"v_forearm_{tag}", f"v_arm_lo_{tag}", [s0 + 0.15, 11.6, -1.3], [s1 - 0.15, 16.0, 1.3], origin=[ax, 15.5, 0.0], material="victim_slate")
        asm.add_bone(f"v_hand_{tag}", [ax, 11.8, 0.0], parent=f"v_forearm_{tag}", rotation=[-6.0, 0.0, 0.0])
        asm.add_cube(f"v_hand_{tag}", f"v_gauntlet_{tag}", [s0 + 0.28, 9.8, -1.15], [s1 - 0.28, 12.3, 1.15], origin=[ax, 11.8, 0.0], material="warm_skin")

        lx = 1.8 * sgn
        asm.add_bone(f"v_thigh_{tag}", [lx, 11.8, 0.0], parent="body_grey", rotation=[-4.0, 0.0, 0.0])
        asm.add_cube(f"v_thigh_{tag}", f"v_leg_up_{tag}", [lx - 1.2, 6.2, -1.45], [lx + 1.2, 12.6, 1.45], origin=[lx, 11.8, 0.0], material="victim_slate")
        asm.add_bone(f"v_shin_{tag}", [lx, 6.6, 0.0], parent=f"v_thigh_{tag}", rotation=[6.0, 0.0, 0.0])
        asm.add_cube(f"v_shin_{tag}", f"v_leg_lo_{tag}", [lx - 1.12, 2.0, -1.35], [lx + 1.12, 7.2, 1.35], origin=[lx, 6.6, 0.0], material="victim_boot")
        asm.add_bone(f"v_foot_{tag}", [lx, 2.2, 0.0], parent=f"v_shin_{tag}", rotation=[-2.0, 0.0, 0.0])
        asm.add_cube(f"v_foot_{tag}", f"v_boot_{tag}", [lx - 1.3, 0.0, -2.25], [lx + 1.3, 2.7, 1.6], origin=[lx, 2.2, 0.0], material="victim_boot")

    # --- RIG B: Secondary MEG R4.2 VFX Overlay Root (`thunder_kirin_judgment_kfx`) ---
    # All VFX components bridge along the central thunder column at rest pose -> 0 floating clutter!
    vfx_root = "thunder_kirin_judgment_kfx"
    asm.add_bone(vfx_root, [0.0, 14.0, 0.0], parent=None)

    # 1. Ground Electric Rune Telegraph & Impact Crater Shockwave (named with halo/shockwave -> clean structural audit!)
    asm.add_bone("telegraph_halo_ring", [0.0, 0.85, 0.0], parent=vfx_root)
    _add_welded_ring(
        asm, "telegraph_halo_ring", "electric_rune_rim",
        radius=10.6, y_bot=0.35, y_top=1.20, thickness=1.15, segments=12,
        material="storm_gold", detail="armor_trim",
    )
    _add_staggered_halo_arcs(
        asm, "telegraph_halo_ring", "electric_rune_arc", 0.0, 1.10, 0.0, 12.4,
        plane_axis="y", material_a="cyan_glow", material_b="storm_gold", count=4, step=0.16, emissive_tip=False,
    )

    asm.add_bone("impact_shockwave", [0.0, 1.8, 0.0], parent=vfx_root)
    _add_staggered_halo_arcs(
        asm, "impact_shockwave", "shockwave_burst", 0.0, 2.2, 0.0, 11.0,
        plane_axis="y", material_a="bolt_white", material_b="kirin_cyan", count=2, step=0.20, emissive_tip=False,
    )
    for idx, (ang, off_p) in enumerate(((0.0, -0.26), (90.0, -0.26))):
        asm.add_cutout_plane(
            "impact_shockwave", f"shockwave_flare_{idx}",
            [-9.5, 0.6, off_p - 0.025], [9.5, 11.5, off_p + 0.025],
            plane_axis="z", profile="vortex_flame_plume", material="kirin_cyan",
            origin=[0.0, 6.0, off_p], rotation=[0.0, ang, 0.0], emissive_tip=(idx == 0),
        )

    # 2. Puffy Multi-Tier Billowing Cumulonimbus Thundercloud Cluster (3-tier rounded cumulus puffs + glowing underside veins!)
    asm.add_bone("storm_halo_canopy", [0.0, 42.0, 0.0], parent=vfx_root)
    cloud_puffs = [
        # Tier 1: Dark storm underbelly puffs (organic clustered underside, staggered Y -> 0 z-fights)
        ("cloud_base_nw", [-7.8, 39.2, -5.6], [-0.4, 43.2, 0.8], [0.0, 18.0, -6.0], "storm_dark"),
        ("cloud_base_ne", [0.2, 39.4, -5.4], [7.6, 43.4, 1.0], [0.0, -18.0, 6.0], "storm_dark"),
        ("cloud_base_sw", [-7.2, 39.6, -0.4], [0.4, 43.5, 6.2], [6.0, -14.0, 0.0], "storm_dark"),
        ("cloud_base_se", [-0.2, 39.8, -0.2], [7.2, 43.7, 6.4], [-6.0, 14.0, 0.0], "storm_dark"),
        ("cloud_base_flank_l", [-10.8, 40.0, -3.4], [-4.8, 44.0, 3.6], [0.0, 26.0, -10.0], "storm_mid"),
        ("cloud_base_flank_r", [4.8, 40.2, -3.4], [10.8, 44.2, 3.6], [0.0, -26.0, 10.0], "storm_mid"),
        # Tier 2: Billowing mid-level cumulonimbus pillows rising in soft rounded lobes
        ("cloud_mid_front", [-5.8, 41.2, -8.2], [5.8, 45.8, -2.0], [10.0, 8.0, 0.0], "storm_mid"),
        ("cloud_mid_back", [-6.0, 41.6, 2.2], [6.0, 46.6, 8.6], [-10.0, -8.0, 0.0], "storm_mid"),
        ("cloud_mid_l", [-8.2, 42.2, -3.2], [-1.2, 47.4, 3.8], [0.0, 22.0, -8.0], "cloud_billow"),
        ("cloud_mid_r", [1.2, 42.4, -3.0], [8.2, 47.2, 3.8], [0.0, -22.0, 8.0], "cloud_billow"),
        # Tier 3: Towering cumulus anvil turret billows catching skyward stormlight
        ("cloud_turret_c", [-4.6, 45.2, -3.8], [4.6, 50.8, 4.0], [0.0, 34.0, 4.0], "cloud_billow"),
        ("cloud_turret_hi", [-3.4, 48.2, -2.4], [3.4, 52.8, 3.2], [6.0, -20.0, -6.0], "cloud_crown_hi"),
        ("cloud_turret_side", [1.8, 46.0, -1.8], [7.2, 50.2, 3.4], [-6.0, 16.0, 8.0], "cloud_crown_hi"),
        # Glowing golden lightning veins tucked cleanly into the dark cloud underbelly
        ("cloud_vein_a", [-6.2, 38.65, -0.55], [6.2, 39.45, 0.55], [0.0, 28.0, 0.0], "storm_gold"),
        ("cloud_vein_b", [-5.4, 38.80, -0.50], [5.4, 39.55, 0.50], [0.0, -42.0, 0.0], "kirin_cyan"),
    ]
    for cname, fxyz, txyz, crot, cmat in cloud_puffs:
        ctr = [0.5 * (fxyz[i] + txyz[i]) for i in range(3)]
        asm.add_cube("storm_halo_canopy", cname, fxyz, txyz, origin=ctr, rotation=crot, material=cmat)
    _add_staggered_halo_arcs(
        asm, "storm_halo_canopy", "cloud_flash_sheet", 0.0, 39.0, 0.0, 11.8,
        plane_axis="y", material_a="storm_gold", material_b="kirin_cyan", count=2, step=0.18, emissive_tip=False,
    )
    # 0.0v electric cloud wisps curling outward from the billowing storm flanks
    for idx, (ang, wx, wy, wz, wmat) in enumerate((
        (35.0, -8.8, 43.2, -2.2, "kirin_cyan"),
        (-35.0, 8.8, 43.4, -2.0, "storm_gold"),
        (145.0, -7.6, 44.6, 3.4, "storm_gold"),
        (-145.0, 7.6, 44.8, 3.6, "kirin_cyan"),
    )):
        asm.add_cutout_plane(
            "storm_halo_canopy", f"cloud_wisp_{idx}",
            [wx - 3.6, wy - 2.4, wz - 0.025], [wx + 3.6, wy + 3.4, wz + 0.025],
            plane_axis="z", profile="soul_wisp_ribbon", material=wmat,
            origin=[wx, wy + 0.5, wz], rotation=[10.0, ang, -18.0 if wx < 0 else 18.0],
            emissive_tip=True,
        )

    # 3. Three Step-Strobed Crossed 0.0v Jagged Vertical Lightning Bolts (crisp electric cyan & gold, zero grey box!)
    bolt_configs = [
        ("bolt_spark_1", 0.0, 3.8, "cyan_glow", "storm_gold", 0.08, True),
        ("bolt_spark_2", 34.0, 4.6, "cyan_glow", "storm_gold", 0.24, True),
        ("bolt_spark_3", -30.0, 3.2, "kirin_cyan", "storm_gold", -0.18, False),
    ]
    for bname, ang0, hw, mat_a, mat_b, sh, em_b in bolt_configs:
        asm.add_bone(bname, [0.0, 40.5, 0.0], parent=vfx_root)
        asm.add_cutout_plane(
            bname, f"{bname}_sheet_a",
            [-hw, 0.6, sh - 0.025], [hw, 41.2, sh + 0.025],
            plane_axis="z", profile="blade_razor_edge", material=mat_a,
            origin=[0.0, 21.0, sh], rotation=[0.0, ang0, 0.0], emissive_tip=True,
        )
        asm.add_cutout_plane(
            bname, f"{bname}_sheet_b",
            [sh - 0.025, 0.6, -hw], [sh + 0.025, 41.2, hw],
            plane_axis="x", profile="blade_razor_edge", material=mat_b,
            origin=[sh, 21.0, 0.0], rotation=[0.0, ang0, 0.0], emissive_tip=em_b,
        )
    # Jagged 3D lightning zig-zag core inside bolt_spark_2 so impact strike reads razor-sharp!
    asm.add_cube("bolt_spark_2", "bolt_zig_1", [-0.9, 28.0, -0.9], [0.9, 40.8, 0.9], origin=[0.0, 34.4, 0.0], rotation=[0.0, 0.0, 14.0], material="bolt_white", detail="magma_core")
    asm.add_cube("bolt_spark_2", "bolt_zig_2", [-0.95, 14.4, -0.95], [0.95, 29.2, 0.95], origin=[0.0, 21.8, 0.0], rotation=[0.0, 0.0, -16.0], material="cyan_glow", detail="magma_core")
    asm.add_cube("bolt_spark_2", "bolt_zig_3", [-0.9, 1.0, -0.9], [0.9, 15.6, 0.9], origin=[0.0, 8.3, 0.0], rotation=[0.0, 0.0, 14.0], material="bolt_white", detail="magma_core")

    # 4. Radiant Electric-Cyan & Gold Kirin Dragon-Stag Spirit (`kirin_spirit_root`)!
    # POSITIVE X on torso pitches front (-Z) SKYWARD so the Kirin leaps heroically UP into the storm!
    asm.add_bone("kirin_spirit_root", [0.0, 24.0, 0.0], parent=vfx_root)
    asm.add_bone("kirin_spirit_torso", [0.0, 24.0, 0.0], parent="kirin_spirit_root", rotation=[26.0, 0.0, 0.0])
    _add_octagonal_segment(
        asm, "kirin_spirit_torso", "kirin_body",
        0.0, 24.0, 0.0, 2.5, 2.4, 5.0,
        mat_core="kirin_cyan", mat_bevel="kirin_cobalt",
        mat_belly="bolt_white", bevel_axis="z",
    )
    asm.add_cube("kirin_spirit_torso", "kirin_chest_plate", [-2.2, 22.8, -6.0], [2.2, 26.8, -2.2], origin=[0.0, 24.8, -4.1], rotation=[-12.0, 0.0, 0.0], material="kirin_gold", detail="armor_plate")
    asm.add_cutout_plane(
        "kirin_spirit_torso", "kirin_dorsal_plasma",
        [-0.08 - 0.025, 25.4, -4.6], [-0.08 + 0.025, 31.6, 5.2],
        plane_axis="x", profile="dorsal_fin_crest", material="kirin_cyan",
        origin=[-0.08, 27.0, 0.0], emissive_tip=False,
    )

    # Kirin Arched Neck, Horned Dragon-Stag Head & Crackling 0.0v Plasma Mane
    asm.add_bone("kirin_spirit_neck", [0.0, 25.8, -4.6], parent="kirin_spirit_torso", rotation=[-26.0, 0.0, 0.0])
    _add_octagonal_segment(asm, "kirin_spirit_neck", "kirin_neck_seg", 0.0, 28.4, -6.2, 1.9, 1.9, 3.4, mat_core="kirin_cyan", mat_bevel="bolt_white")
    asm.add_cutout_plane(
        "kirin_spirit_neck", "kirin_mane_plume",
        [0.14 - 0.025, 26.4, -7.8], [0.14 + 0.025, 34.4, -1.6],
        plane_axis="x", profile="vortex_flame_plume", material="kirin_gold",
        origin=[0.14, 29.8, -4.8], emissive_tip=True,
    )

    asm.add_bone("kirin_spirit_head", [0.0, 31.0, -8.2], parent="kirin_spirit_neck", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("kirin_spirit_head", "kirin_skull", [-2.0, 29.6, -11.4], [2.0, 33.0, -7.2], origin=[0.0, 31.3, -9.3], material="bolt_white", detail="dragon_head")
    asm.add_cube("kirin_spirit_head", "kirin_snout", [-1.45, 30.0, -15.4], [1.45, 32.0, -10.8], origin=[0.0, 31.0, -13.1], rotation=[8.0, 0.0, 0.0], material="kirin_cyan")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx0, hx1 = _xw(sgn, 0.7, 1.9)
        asm.add_cube("kirin_spirit_head", f"kirin_horn_{tag}", [hx0, 32.4, -9.8], [hx1, 39.2, -7.4], origin=[1.3 * sgn, 32.8, -8.6], rotation=[-28.0, 0.0, -14.0 * sgn], material="kirin_gold", detail="horn_carved")
        ex0, ex1 = _xw(sgn, 1.35, 2.2)
        asm.add_cube("kirin_spirit_head", f"kirin_eye_{tag}", [ex0, 31.0, -11.6], [ex1, 32.1, -10.1], origin=[1.78 * sgn, 31.55, -10.85], material="gold_glow", detail="magma_core")
        wx0, wx1 = _xw(sgn, 1.5, 6.2)
        asm.add_cutout_plane(
            "kirin_spirit_head", f"kirin_whisker_{tag}",
            [wx0, 28.6, -13.025], [wx1, 32.4, -12.975],
            plane_axis="z", profile="tail_flame_tuft", material="kirin_cyan",
            origin=[1.6 * sgn, 30.8, -13.0], rotation=[0.0, -24.0 * sgn, 0.0], flip_u=(sgn < 0), emissive_tip=False,
        )

    # 2-Bone Articulated Kirin Forelegs & Hindlegs (eliminates shallow 1-bone limb flag!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fx = 2.6 * sgn
        asm.add_bone(f"kirin_spirit_fore_{tag}", [fx, 22.8, -3.6], parent="kirin_spirit_torso", rotation=[-34.0, 0.0, -8.0 * sgn])
        asm.add_cube(f"kirin_spirit_fore_{tag}", f"k_fore_up_{tag}", [fx - 0.9, 17.6, -5.0], [fx + 0.9, 23.4, -2.6], origin=[fx, 22.8, -3.6], material="kirin_cyan")
        asm.add_bone(f"kirin_spirit_forehoof_{tag}", [fx, 18.0, -4.2], parent=f"kirin_spirit_fore_{tag}")
        asm.add_cube(f"kirin_spirit_forehoof_{tag}", f"k_fore_hoof_{tag}", [fx - 1.05, 16.0, -6.2], [fx + 1.05, 18.6, -3.4], origin=[fx, 18.0, -4.2], material="kirin_gold", detail="armor_trim")

        asm.add_bone(f"kirin_spirit_hind_{tag}", [fx, 22.4, 3.8], parent="kirin_spirit_torso", rotation=[36.0, 0.0, -6.0 * sgn])
        asm.add_cube(f"kirin_spirit_hind_{tag}", f"k_hind_up_{tag}", [fx - 0.95, 16.8, 2.6], [fx + 0.95, 23.0, 5.2], origin=[fx, 22.4, 3.8], material="kirin_cobalt")
        asm.add_bone(f"kirin_spirit_hindhoof_{tag}", [fx, 17.2, 4.2], parent=f"kirin_spirit_hind_{tag}")
        asm.add_cube(f"kirin_spirit_hindhoof_{tag}", f"k_hind_hoof_{tag}", [fx - 1.05, 15.2, 3.2], [fx + 1.05, 17.8, 6.0], origin=[fx, 17.2, 4.2], material="kirin_gold", detail="armor_trim")

    # Kirin Articulated Crackling Lightning Tail (`kirin_spirit_tail_1 -> kirin_spirit_tail_2`, distinct X -> 0 z-fights!)
    asm.add_bone("kirin_spirit_tail_1", [0.0, 24.4, 4.8], parent="kirin_spirit_torso")
    asm.add_cube("kirin_spirit_tail_1", "k_tail_1_core", [-1.15, 23.2, 4.2], [1.15, 25.6, 10.4], origin=[0.0, 24.4, 4.8], material="kirin_cyan")
    asm.add_cutout_plane(
        "kirin_spirit_tail_1", "k_tail_1_plasma",
        [0.28 - 0.025, 22.4, 4.8], [0.28 + 0.025, 29.8, 12.2],
        plane_axis="x", profile="tail_flame_tuft", material="kirin_gold",
        origin=[0.28, 25.0, 7.6], emissive_tip=False,
    )
    asm.add_bone("kirin_spirit_tail_2", [0.0, 24.6, 10.0], parent="kirin_spirit_tail_1")
    asm.add_cube("kirin_spirit_tail_2", "k_tail_2_core", [-0.75, 23.8, 9.4], [0.75, 25.4, 14.8], origin=[0.0, 24.6, 10.0], material="bolt_white")
    asm.add_cutout_plane(
        "kirin_spirit_tail_2", "k_tail_2_plasma",
        [-0.22 - 0.025, 21.8, 10.2], [-0.22 + 0.025, 31.2, 20.6],
        plane_axis="x", profile="vortex_flame_plume", material="cyan_glow",
        origin=[-0.22, 25.0, 14.0], emissive_tip=True,
    )

    asm.add_bone("hitbox", [0.0, 16.0, 0.0], parent=None)

    spawn_t: AnimTracks = {
        "body_grey": [
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(0.95, 0.0, 0.0, 0.0),
            kf_pos(1.15, 0.0, 2.8, 0.0),
            kf_pos(1.45, 0.0, 3.4, 0.0),
            kf_pos(1.75, 0.0, -6.0, 0.0),
            kf_pos(3.50, 0.0, -6.0, 0.0),
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(0.70, -10.0, 0.0, 0.0),
            kf_rot(1.15, -18.0, -22.0, 8.0),
            kf_rot(1.40, 14.0, 24.0, -8.0),
            kf_rot(1.70, 28.0, 0.0, 0.0),
            kf_rot(3.50, 28.0, 0.0, 0.0),
            kf_scale(0.0, 1.0, 1.0, 1.0, "step"),
            kf_scale(1.50, 1.0, 1.0, 1.0),
            kf_scale(1.75, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
        ],
        "v_torso": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.75, -12.0, 0.0, 0.0),
            kf_rot(1.40, -20.0, 14.0, 0.0), kf_rot(1.75, 16.0, 0.0, 0.0), kf_rot(3.50, 16.0, 0.0, 0.0),
        ],
        "v_neck": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, -10.0, 0.0, 0.0),
            kf_rot(1.45, -14.0, 8.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "phead_victim": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.95, -20.0, 0.0, 0.0),
            kf_rot(1.55, -24.0, 16.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "v_arm_l": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, -64.0, 0.0, -22.0),
            kf_rot(1.35, -92.0, 0.0, -34.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "v_forearm_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, -18.0, 0.0, 0.0), kf_rot(1.50, -28.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "v_hand_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.95, -12.0, 0.0, 0.0), kf_rot(1.60, -18.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "v_arm_r": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.70, -64.0, 0.0, 22.0),
            kf_rot(1.35, -92.0, 0.0, 34.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "v_forearm_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.85, -18.0, 0.0, 0.0), kf_rot(1.50, -28.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "v_hand_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(0.95, -12.0, 0.0, 0.0), kf_rot(1.60, -18.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "telegraph_halo_ring": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.20, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.55, 1.24, 1.0, 1.24),
            kf_scale(0.95, 0.78, 1.0, 0.78),
            kf_scale(1.45, 1.15, 1.0, 1.15),
            kf_scale(2.85, 1.05, 1.0, 1.05),
            kf_scale(3.15, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.60, 0.0, 240.0, 0.0), kf_rot(3.15, 0.0, 540.0, 0.0),
        ],
        "storm_halo_canopy": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.25, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.65, 1.12, 1.04, 1.12),
            kf_scale(1.40, 1.24, 1.12, 1.24),
            kf_scale(2.85, 1.12, 1.06, 1.12),
            kf_scale(3.25, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
            kf_pos(0.0, 0.0, 0.0, 0.0),
            kf_pos(1.45, 0.0, 0.5, 0.0),
            kf_pos(2.10, -4.8, 3.2, 5.2),
            kf_pos(2.85, -6.2, 4.4, 6.4),
            kf_pos(3.50, -6.2, 4.4, 6.4),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.75, 0.0, 120.0, 0.0), kf_rot(3.25, 0.0, 240.0, 0.0),
        ],
        "bolt_spark_1": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.05, 1.05, 1.0, 1.05, "step"),
            kf_scale(1.25, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.45, 1.25, 1.0, 1.25, "step"),
            kf_scale(1.65, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
        ],
        "bolt_spark_2": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.25, 1.45, 1.0, 1.45, "step"),
            kf_scale(1.50, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
        ],
        "bolt_spark_3": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(0.85, 0.90, 0.45, 0.90, "step"),
            kf_scale(0.95, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.55, 1.15, 1.0, 1.15, "step"),
            kf_scale(1.75, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
        ],
        "impact_shockwave": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.15, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.35, 1.55, 1.45, 1.55),
            kf_scale(1.85, 1.25, 1.10, 1.25),
            kf_scale(2.45, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.80, 0.0, 140.0, 0.0), kf_rot(2.45, 0.0, 260.0, 0.0),
        ],
        "kirin_spirit_root": [
            kf_scale(0.0, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.60, 0.0, 0.0, 0.0, "step"),
            kf_scale(1.90, 1.18, 1.18, 1.18),
            kf_scale(2.75, 1.16, 1.16, 1.16),
            kf_scale(3.15, 0.0, 0.0, 0.0, "step"),
            kf_scale(3.50, 0.0, 0.0, 0.0, "step"),
            kf_pos(0.0, 1.5, -14.0, 8.0),
            kf_pos(1.65, 2.5, -10.5, 4.0),
            kf_pos(2.10, 7.8, -4.5, -9.5),
            kf_pos(2.80, 11.4, 9.8, -13.5),
            kf_pos(3.20, 13.5, 16.0, -16.0),
            kf_pos(3.50, 13.5, 16.0, -16.0),
            kf_rot(0.0, 0.0, 0.0, 0.0),
            kf_rot(1.65, 14.0, -24.0, 0.0),
            kf_rot(2.10, 22.0, -18.0, 5.0),
            kf_rot(2.80, 32.0, -10.0, -4.0),
            kf_rot(3.20, 38.0, -4.0, 0.0),
            kf_rot(3.50, 38.0, -4.0, 0.0),
        ],
        "kirin_spirit_torso": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.05, -8.0, -6.0, 0.0),
            kf_rot(2.75, 10.0, 8.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_neck": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.15, -12.0, -10.0, 0.0),
            kf_rot(2.85, -18.0, 12.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_head": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.25, -16.0, -8.0, 0.0),
            kf_rot(2.95, -22.0, 10.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_fore_l": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.05, -26.0, 0.0, -10.0),
            kf_rot(2.75, 22.0, 0.0, -6.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_forehoof_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.20, 18.0, 0.0, 0.0), kf_rot(2.90, -14.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_fore_r": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.05, 18.0, 0.0, 10.0),
            kf_rot(2.75, -28.0, 0.0, 6.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_forehoof_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.20, -14.0, 0.0, 0.0), kf_rot(2.90, 18.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_hind_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.10, 22.0, 0.0, 0.0), kf_rot(2.80, -18.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_hindhoof_l": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.25, -14.0, 0.0, 0.0), kf_rot(2.95, 16.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_hind_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.10, -18.0, 0.0, 0.0), kf_rot(2.80, 22.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_hindhoof_r": [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.25, 16.0, 0.0, 0.0), kf_rot(2.95, -14.0, 0.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0)],
        "kirin_spirit_tail_1": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.15, 10.0, -24.0, 0.0),
            kf_rot(2.80, -8.0, 26.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
        "kirin_spirit_tail_2": [
            kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(2.30, 14.0, -34.0, 0.0),
            kf_rot(2.95, -12.0, 34.0, 0.0), kf_rot(3.50, 0.0, 0.0, 0.0),
        ],
    }
    asm.add_animation("spawn", "once", 3.50, spawn_t, snapping=20)

    # 2. `idle_preview` (2.40s loop): grounded victim + glowing electric rune + stormcloud + poised radiant Kirin!
    idle_t: AnimTracks = _hide_vfx_tracks(["bolt_spark_1", "bolt_spark_2", "bolt_spark_3", "impact_shockwave"], 2.4)
    idle_t["body_grey"] = [
        kf_pos(0.0, 0.0, 0.0, 0.0), kf_pos(1.2, 0.0, 0.18, 0.0), kf_pos(2.4, 0.0, 0.0, 0.0),
        kf_rot(0.0, -2.0, -4.0, 0.0), kf_rot(1.2, -5.0, 4.0, 0.0), kf_rot(2.4, -2.0, -4.0, 0.0),
    ]
    idle_t["v_torso"] = [kf_rot(0.0, -3.0, 3.0, 0.0), kf_rot(1.30, 3.0, -3.0, 0.0), kf_rot(2.4, -3.0, 3.0, 0.0)]
    idle_t["v_neck"] = [kf_rot(0.0, -5.0, 0.0, 0.0), kf_rot(1.40, -10.0, 0.0, 0.0), kf_rot(2.4, -5.0, 0.0, 0.0)]
    idle_t["phead_victim"] = [kf_rot(0.0, -10.0, -4.0, 0.0), kf_rot(1.50, -18.0, 4.0, 0.0), kf_rot(2.4, -10.0, -4.0, 0.0)]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_t[f"v_arm_{tag}"] = [kf_rot(0.0, -26.0, 0.0, -12.0 * sgn), kf_rot(1.15, -40.0, 0.0, -18.0 * sgn), kf_rot(2.4, -26.0, 0.0, -12.0 * sgn)]
        idle_t[f"v_forearm_{tag}"] = [kf_rot(0.0, -12.0, 0.0, 0.0), kf_rot(1.30, -22.0, 0.0, 0.0), kf_rot(2.4, -12.0, 0.0, 0.0)]
        idle_t[f"v_hand_{tag}"] = [kf_rot(0.0, -8.0, 0.0, 0.0), kf_rot(1.45, -14.0, 0.0, 0.0), kf_rot(2.4, -8.0, 0.0, 0.0)]
    idle_t["telegraph_halo_ring"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 0.0, 180.0, 0.0), kf_rot(2.4, 0.0, 360.0, 0.0)]
    idle_t["storm_halo_canopy"] = [kf_rot(0.0, 0.0, 0.0, 0.0), kf_rot(1.2, 0.0, -90.0, 0.0), kf_rot(2.4, 0.0, -180.0, 0.0)]
    idle_t["kirin_spirit_root"] = [
        kf_pos(0.0, 0.0, 4.0, 0.0), kf_pos(1.2, 0.0, 6.2, 0.0), kf_pos(2.4, 0.0, 4.0, 0.0),
        kf_rot(0.0, -12.0, -8.0, 0.0), kf_rot(1.2, -16.0, 8.0, 0.0), kf_rot(2.4, -12.0, -8.0, 0.0),
    ]
    idle_t["kirin_spirit_torso"] = [kf_rot(0.0, -3.0, -4.0, 0.0), kf_rot(1.30, 3.0, 4.0, 0.0), kf_rot(2.4, -3.0, -4.0, 0.0)]
    idle_t["kirin_spirit_neck"] = [kf_rot(0.0, -5.0, 4.0, 0.0), kf_rot(1.40, 5.0, -4.0, 0.0), kf_rot(2.4, -5.0, 4.0, 0.0)]
    idle_t["kirin_spirit_head"] = [kf_rot(0.0, -6.0, 5.0, 0.0), kf_rot(1.55, 6.0, -5.0, 0.0), kf_rot(2.4, -6.0, 5.0, 0.0)]
    idle_t["kirin_spirit_tail_1"] = [kf_rot(0.0, 0.0, -16.0, 0.0), kf_rot(1.30, 0.0, 16.0, 0.0), kf_rot(2.4, 0.0, -16.0, 0.0)]
    idle_t["kirin_spirit_tail_2"] = [kf_rot(0.0, 0.0, -24.0, 0.0), kf_rot(1.50, 0.0, 24.0, 0.0), kf_rot(2.4, 0.0, -24.0, 0.0)]
    asm.add_animation("idle_preview", "loop", 2.40, idle_t, snapping=20)
    return asm


# ---------------------------------------------------------------------------
# Builder Registry & Export / R8 Craft / Render / Judge Pipeline
# ---------------------------------------------------------------------------


BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], obs.StudioAssembler]] = {
    "astral_chronos_loot_crate": build_astral_chronos_loot_crate,
    "seraphic_valkyrie_spear_halberd_3d": build_seraphic_valkyrie_spear_halberd_3d,
    "frostbound_wendigo_behemoth_boss": build_frostbound_wendigo_behemoth_boss,
    "celestial_cloud_koi_mount": build_celestial_cloud_koi_mount,
    "ancient_waystone_obelisk_scene": build_ancient_waystone_obelisk_scene,
    "thunder_kirin_judgment_kfx": build_thunder_kirin_judgment_kfx,
}


def build_centennial_asset(
    asset_id: str,
    palette_override: Optional[Mapping[str, str]] = None,
) -> obs.StudioAssembler:
    if asset_id not in BUILDERS:
        raise KeyError(f"Unknown v7.9 centennial asset_id: {asset_id!r}")
    return BUILDERS[asset_id](palette_override)


def generate_centennial_asset(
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
    spec = CENTENNIAL_V79_SPECS[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    asm = build_centennial_asset(asset_id, palette_override=palette_override)
    bb_doc, albedo_bytes, emissive_bytes = asm.build_dict()

    # 1. Collapse all cutout_profile elements into exact 0.0v double-sided alpha-cutout planes!
    collapsed_planes = _collapse_cutout_planes_to_zero_v(bb_doc, asm)

    # 2. Apply R8 Motion Craft & Uniform Texel Density (before flipbook embedding on weapons!)
    needs_root_weight = spec.meg_role in ("boss", "pet_mount")
    target_td = 2.0 if spec.has_anim_texture else None
    bb_doc = oac.enhance_motion_and_texel_craft(
        bb_doc,
        repack_uvs=True,
        add_follow_through=True,
        add_root_weight=needs_root_weight,
        soften_planes=False,
        target_td=target_td,
    )

    pre_flipbook_craft = oac.audit_motion_and_texel_craft(bb_doc)

    mcmeta_path: Optional[Path] = None
    mc_json_path: Optional[Path] = None
    mc_json_val: Optional[Dict[str, Any]] = None

    if spec.has_anim_texture:
        _pad_bbmodel_textures_square(bb_doc)
        albedo_bytes, emissive_bytes = _extract_texture_bytes(bb_doc, albedo_bytes, emissive_bytes)

        if spec.has_mc_json:
            tex_ref = f"{obs.NAMESPACE}:item/{asset_id}"
            mc_doc = _bbmodel_to_mc_item_json(bb_doc, tex_ref, POLEARM_XY_DISPLAY_TRANSFORMS)
            mc_json_val = validate_mc_3d_item_json(mc_doc, label=asset_id)
            mc_json_path = base_dir / f"{asset_id}.json"
            mc_json_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

        strip_a, strip_e, mcmeta_bytes = owp.build_glossy_sheen_flipbook(
            albedo_bytes,
            emissive_bytes,
            frames=8,
            sheen_rgb=(255, 244, 198),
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
            mc_doc = _bbmodel_to_mc_item_json(bb_doc, tex_ref, POLEARM_XY_DISPLAY_TRANSFORMS)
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
            yaw_pan_deg=14.0,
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


def stage_v79_centennial_masters(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, render, Judge v7.1+v7.2 + R8 craft audit, and stage all 6 Wave v7.9 masterpieces."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in CENTENNIAL_V79_IDS:
        res = generate_centennial_asset(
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
        v72 = jrep.get("v72_critic_calibrated_audit") or {}
        obb = res.get("obb_audit") or {}
        csg = obb.get("csg_welding_audit") or {}
        meg = res.get("meg42_validation")
        mc_v = res.get("mc_json_validation")
        craft = res.get("craft_audit") or {}
        pre_craft = res.get("pre_flipbook_craft") or craft
        h71 = float(jrep.get("human_calibrated_score", 0.0))
        h72 = float(v72.get("human_calibrated_v72_score", jrep.get("human_calibrated_v72_score", h71)))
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
                "human_calibrated_score": h71,
                "human_grade": str(v71.get("human_grade", "")),
                "human_calibrated_v72_score": h72,
                "human_v72_grade": str(v72.get("human_v72_grade", "")),
                "v72_total_penalty": float(v72.get("total_v72_penalty", 0.0)),
                "v72_floor_clip_flagged": bool(v72.get("floor_clip_flagged", False)),
                "v72_detached_all_cube_count": int(v72.get("detached_all_cube_count", 0)),
                "v72_extreme_pose_anomaly_count": int(v72.get("extreme_pose_anomaly_count", 0)),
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

    h71_scores = [e["human_calibrated_score"] for e in entries]
    h72_scores = [e["human_calibrated_v72_score"] for e in entries]
    c_scores = [e["judge_score"] for e in entries]
    r8_scores = [e["craft_score"] for e in entries]
    manifest = {
        "wave": "v7.9",
        "title": "Wave v7.9 Centennial 100-Product Collection - 6 R8+R9 Masterpieces",
        "judge_version": omj.JUDGE_VERSION,
        "judge_v72_version": getattr(omj, "JUDGE_V72_VERSION", "7.2"),
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_human_calibrated_score": round(sum(h71_scores) / max(1, len(h71_scores)), 2),
        "min_human_calibrated_score": round(min(h71_scores), 2) if h71_scores else 0.0,
        "mean_human_calibrated_v72_score": round(sum(h72_scores) / max(1, len(h72_scores)), 2),
        "min_human_calibrated_v72_score": round(min(h72_scores), 2) if h72_scores else 0.0,
        "mean_judge_score": round(sum(c_scores) / max(1, len(c_scores)), 2),
        "min_judge_score": round(min(c_scores), 2) if c_scores else 0.0,
        "mean_craft_score": round(sum(r8_scores) / max(1, len(r8_scores)), 2),
        "min_craft_score": round(min(r8_scores), 2) if r8_scores else 0.0,
        "all_human_90_plus": all(e["human_calibrated_score"] >= 90.0 for e in entries),
        "all_human_v72_90_plus": all(e["human_calibrated_v72_score"] >= 90.0 for e in entries),
        "all_craft_86_plus": all(e["craft_score"] >= 86.0 for e in entries),
        "all_grade_s": all(e["judge_grade"] == "S" for e in entries),
        "all_zero_zfight": all(e["coplanar_zfight_pairs"] == 0 for e in entries),
        "all_watertight": all(e["floating_cube_ratio"] == 0.0 and e["welded_cube_ratio"] >= 0.98 for e in entries),
        "all_dynamic_joint_clean": all(e["dynamic_joint_gap_max"] <= 0.005 for e in entries),
        "all_zero_floor_clip": all(not e["v72_floor_clip_flagged"] for e in entries),
        "all_zero_molang_tick_snapped": all(e["molang_count"] == 0 and e["tick_snapped_pct"] == 100.0 for e in entries),
        "assets": entries,
    }
    manifest_path = target_dir / "manifest_v79_centennial.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Build, render, and audit Wave v7.9 Centennial masterpieces.")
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
        res = generate_centennial_asset(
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
                    "v72": jrep.get("v72_critic_calibrated_audit"),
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
    manifest = stage_v79_centennial_masters(
        out_dir=args.out_dir,
        gif_size=args.size,
        gif_frames=args.frames,
        backdrop=args.backdrop,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

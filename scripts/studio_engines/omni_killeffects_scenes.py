#!/usr/bin/env python3
"""Wave v6.9.4 Clean-Room 3D Animated Kill Effects (6) and Multi-Actor RPG Scenes (4).

Builds 10 ModelEngine R4.2.0-compliant .bbmodel rigs with zero SAT OBB overlaps,
zero coplanar z-fighting, selective Oklab emissive (_e.png) highlights, alpha-cutout
planes, positive-inflate 3D relief trim, and keyframe animations (catmullrom/linear/step):

  Kill Effects (family="kill_effects", dual-rig body_grey + phead_victim + VFX overlay):
    1. celestial_constellation_ascend_kfx
    2. frost_glacier_shatter_kfx
    3. sakura_petal_vortex_kfx
    4. abyssal_reaper_chains_kfx
    5. solar_supernova_pillar_kfx
    6. jade_dragon_spirit_kfx

  Multi-Actor 3D RPG Scenes (family="scenes_dioramas", player + player2 + 6 changepart slots):
    7. emberforge_blacksmith_scene
    8. sakura_lantern_tavern_scene
    9. celestial_class_select_podium_scene
   10. arcane_alchemist_sanctum_scene
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as studio
import omni_corpus
import omni_model_judge as judge
import omni_plugin_ecosystem as ecosystem


SCHEMA_VERSION = "7.0"

KILL_EFFECT_IDS: Tuple[str, ...] = (
    "celestial_constellation_ascend_kfx",
    "frost_glacier_shatter_kfx",
    "sakura_petal_vortex_kfx",
    "abyssal_reaper_chains_kfx",
    "solar_supernova_pillar_kfx",
    "jade_dragon_spirit_kfx",
)

SCENE_DIORAMA_IDS: Tuple[str, ...] = (
    "emberforge_blacksmith_scene",
    "sakura_lantern_tavern_scene",
    "celestial_class_select_podium_scene",
    "arcane_alchemist_sanctum_scene",
)

ALL_V694_ASSET_IDS: Tuple[str, ...] = KILL_EFFECT_IDS + SCENE_DIORAMA_IDS

V694_ASSET_METADATA: Dict[str, Dict[str, Any]] = {
    "celestial_constellation_ascend_kfx": {
        "family": "kill_effects",
        "title": "Celestial Constellation Ascend KFX",
        "action_label": "spawn",
        "style_school": "ornate_fantasy",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 34.0,
        "default_pitch": 18.0,
    },
    "frost_glacier_shatter_kfx": {
        "family": "kill_effects",
        "title": "Frost Glacier Shatter KFX",
        "action_label": "spawn",
        "style_school": "ornate_fantasy",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 36.0,
        "default_pitch": 18.0,
    },
    "sakura_petal_vortex_kfx": {
        "family": "kill_effects",
        "title": "Sakura Petal Vortex KFX",
        "action_label": "spawn",
        "style_school": "anime_figurine",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 34.0,
        "default_pitch": 17.0,
    },
    "abyssal_reaper_chains_kfx": {
        "family": "kill_effects",
        "title": "Abyssal Reaper Chains KFX",
        "action_label": "spawn",
        "style_school": "cinematic_boss",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 35.0,
        "default_pitch": 18.0,
    },
    "solar_supernova_pillar_kfx": {
        "family": "kill_effects",
        "title": "Solar Supernova Pillar KFX",
        "action_label": "spawn",
        "style_school": "ornate_fantasy",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 36.0,
        "default_pitch": 18.0,
    },
    "jade_dragon_spirit_kfx": {
        "family": "kill_effects",
        "title": "Jade Dragon Spirit KFX",
        "action_label": "spawn",
        "style_school": "ornate_fantasy",
        "meg_role": "killeffect",
        "judge_archetype": "biped_boss",
        "default_yaw": 38.0,
        "default_pitch": 18.0,
    },
    "emberforge_blacksmith_scene": {
        "family": "scenes_dioramas",
        "title": "Emberforge Blacksmith Scene",
        "action_label": "action_beat",
        "style_school": "cinematic_boss",
        "meg_role": "multi_actor_scene",
        "judge_archetype": "biped_boss",
        "default_yaw": 34.0,
        "default_pitch": 20.0,
    },
    "sakura_lantern_tavern_scene": {
        "family": "scenes_dioramas",
        "title": "Sakura Lantern Tavern Scene",
        "action_label": "action_beat",
        "style_school": "anime_figurine",
        "meg_role": "multi_actor_scene",
        "judge_archetype": "biped_boss",
        "default_yaw": 34.0,
        "default_pitch": 19.0,
    },
    "celestial_class_select_podium_scene": {
        "family": "scenes_dioramas",
        "title": "Celestial Class-Select Podium Scene",
        "action_label": "action_beat",
        "style_school": "ornate_fantasy",
        "meg_role": "multi_actor_scene",
        "judge_archetype": "biped_boss",
        "default_yaw": 30.0,
        "default_pitch": 18.0,
    },
    "arcane_alchemist_sanctum_scene": {
        "family": "scenes_dioramas",
        "title": "Arcane Alchemist Sanctum Scene",
        "action_label": "action_beat",
        "style_school": "ornate_fantasy",
        "meg_role": "multi_actor_scene",
        "judge_archetype": "biped_boss",
        "default_yaw": 34.0,
        "default_pitch": 20.0,
    },
}

_KFX_BASE_PALETTE: Dict[str, str] = {
    "victim_slate": "#7F8BA3",
    "victim_tunic": "#4F5D7A",
    "victim_boot": "#353D52",
    "marble_dais": "#E2E8F2",
    "celestial_navy": "#2A3E7A",
    "glacier_deep": "#2D78B8",
    "glacier_crystal": "#8ED6F8",
    "sakura_petal": "#F695C5",
    "sakura_deep": "#CC4F8A",
    "abyss_iron": "#241E36",
    "reaper_violet": "#8A45E6",
    "reaper_edge": "#C299FF",
    "reaper_steel": "#7E6EB0",
    "reaper_claw_dark": "#211938",
    "reaper_cyan": "#5CF2FF",
    "solar_bronze": "#C47222",
    "solar_amber": "#F09B24",
    "jade_scale": "#17A57A",
    "jade_dark": "#0E6F52",
    "jade_light": "#6BE5B6",
    "copper_metal": "#D2793E",
    "tavern_cedar": "#9C5B32",
    "forge_stone": "#8A563E",
    "forge_brick": "#6E3F30",
    "forge_cloth": "#C83B26",
    "leather_apron": "#8E5C38",
    "apprentice_shirt": "#355E80",
    "smith_hair": "#3B2820",
    "apprentice_hair": "#6E4B2E",
    "molten_ingot": "#FF9E2C",
    "alchemist_robe": "#433080",
    "potion_cyan": "#28B8DF",
    "potion_rose": "#E0487B",
    "cat_cream": "#F7EBDA",
    "eye_socket": "#181A26",
}


def _merge_palette(
    base_extra: Mapping[str, str],
    palette_override: Optional[Mapping[str, str]],
) -> Dict[str, str]:
    merged = dict(_KFX_BASE_PALETTE)
    merged.update(base_extra)
    if palette_override:
        merged.update(palette_override)
    return merged


def _new_assembler(
    model_name: str,
    theme: str,
    accent_material: str,
    gem_material: str,
    palette_override: Optional[Mapping[str, str]] = None,
    extra_palette: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    return studio.StudioAssembler(
        model_name=model_name,
        theme=theme,
        accent_material=accent_material,
        gem_material=gem_material,
        palette_override=_merge_palette(extra_palette or {}, palette_override),
        use_physics_anim=False,
    )


def _add_ring_segments(
    asm: studio.StudioAssembler,
    bone_name: str,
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
    seg_gap_scale: float = 1.24,
    y_stagger: float = 0.14,
) -> None:
    """Place a watertight staggered-Y polygon ring with zero corner cracks and zero coplanar z-fights."""
    chord = 2.0 * radius * math.sin(math.pi / float(segments)) * seg_gap_scale
    half_len = max(0.65, chord * 0.5)
    half_th = max(0.38, thickness * 0.5)
    for i in range(segments):
        ang_deg = (360.0 * i) / float(segments)
        ang_rad = math.radians(ang_deg)
        px = cx + radius * math.cos(ang_rad)
        pz = cz + radius * math.sin(ang_rad)
        shift = y_stagger if (i % 2 == 1) else 0.0
        yb = y_bot + shift
        yt = y_top + shift
        ymid = 0.5 * (yb + yt)
        asm.add_cube(
            bone_name,
            f"{prefix}_{i}",
            [px - half_th, yb, pz - half_len],
            [px + half_th, yt, pz + half_len],
            origin=[px, ymid, pz],
            rotation=[0.0, -ang_deg, 0.0],
            material=material,
            detail=detail,
        )


def _add_welded_floor_quads(
    asm: studio.StudioAssembler,
    bone_name: str,
    prefix: str,
    half_x: float,
    half_z: float,
    y_top: float,
    mat_a: str,
    mat_b: str,
    detail: str = "plain",
    y_base: float = 0.0,
) -> None:
    """Place 4 overlapping floor tiles with distinct non-coplanar Y/X/Z bounds (0 z-fights, 1 component)."""
    specs = (
        ("nw", -half_x, 0.36, -half_z, 0.36, y_base + 0.00, mat_a),
        ("ne", -0.36, half_x - 0.08, -half_z + 0.08, 0.28, y_base + 0.04, mat_b),
        ("sw", -half_x + 0.08, 0.28, -0.36, half_z - 0.08, y_base + 0.08, mat_b),
        ("se", -0.28, half_x, -0.28, half_z, y_base + 0.12, mat_a),
    )
    thickness = max(1.0, (y_top - y_base) - 0.12)
    for tag, x0, x1, z0, z1, y0, mat in specs:
        asm.add_cube(
            bone_name,
            f"{prefix}_{tag}",
            [x0, y0, z0],
            [x1, y0 + thickness, z1],
            material=mat,
            detail=detail,
        )


def _tangent_euler_zyx(
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
) -> Tuple[float, float, float, Tuple[float, float, float]]:
    """Compute (rx_deg, ry_deg, length, midpoint) aligning local +Z along (p1 - p0) under Blockbench ZYX."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    dz = p1[2] - p0[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist < 1e-6:
        return 0.0, 0.0, 0.0, p0
    vy = max(-1.0, min(1.0, dy / dist))
    rx = math.degrees(-math.asin(vy))
    ry = math.degrees(math.atan2(dx, dz))
    mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2]))
    return rx, ry, dist, mid


def _add_oriented_segment(
    asm: studio.StudioAssembler,
    bone_name: str,
    cube_name: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    half_x: float,
    half_y: float,
    overlap_ext: float,
    material: str,
    detail: str = "armor_trim",
    inflate_trim_mat: Optional[str] = None,
    inflate_amount: float = 0.16,
    trim_detail: str = "armor_trim",
) -> Tuple[float, float, float, Tuple[float, float, float]]:
    """Place a cube aligned from p0 to p1, extending past both ends by overlap_ext for CSG overlap."""
    rx, ry, dist, (mx, my, mz) = _tangent_euler_zyx(p0, p1)
    half_z = 0.5 * dist + overlap_ext
    c_from = [mx - half_x, my - half_y, mz - half_z]
    c_to = [mx + half_x, my + half_y, mz + half_z]
    asm.add_cube(
        bone_name,
        cube_name,
        c_from,
        c_to,
        origin=[mx, my, mz],
        rotation=[rx, ry, 0.0],
        material=material,
        detail=detail,
    )
    if inflate_trim_mat:
        asm.add_inflate_trim(
            bone_name,
            f"{cube_name}_rim",
            c_from,
            c_to,
            inflate=inflate_amount,
            material=inflate_trim_mat,
            origin=[mx, my, mz],
            rotation=[rx, ry, 0.0],
            detail=trim_detail,
        )
    return rx, ry, dist, (mx, my, mz)


def _add_sculpted_head_parts(
    asm: studio.StudioAssembler,
    bone_name: str,
    prefix: str,
    cx: float,
    y_base: float,
    cz: float,
    half_w: float,
    height: float,
    skin_mat: str,
    brow_mat: str,
    eye_glow_mat: str,
    trim_mat: str,
    beard_mat: Optional[str] = None,
) -> None:
    """Sculpt a CSG-welded expressive head with split non-coplanar cranium, brow, sockets, irises, and optional beard."""
    hw = half_w
    y_top = y_base + height
    y_mid = y_base + height * 0.52
    # 1. Split non-coplanar cranium halves (welded by 0.65v, keeping single-cube volume compact)
    asm.add_cube(
        bone_name, f"{prefix}_head_jaw",
        [cx - hw, y_base, cz - hw], [cx + hw, y_mid + 0.35, cz + hw],
        material=skin_mat, detail="plain",
    )
    asm.add_cube(
        bone_name, f"{prefix}_head_upper",
        [cx - hw - 0.08, y_mid - 0.30, cz - hw - 0.08], [cx + hw + 0.08, y_top - 0.95, cz + hw + 0.08],
        material=skin_mat, detail="plain",
    )
    # 2. Brow / crown block welded into upper cranium with concentric inflate visor trim
    asm.add_cube(
        bone_name, f"{prefix}_brow_core",
        [cx - hw + 0.06, y_top - 1.55, cz - hw + 0.06], [cx + hw - 0.06, y_top, cz + hw - 0.06],
        material=brow_mat, detail="plain",
    )
    asm.add_inflate_trim(
        bone_name, f"{prefix}_brow_trim",
        [cx - hw + 0.06, y_top - 1.55, cz - hw + 0.06], [cx + hw - 0.06, y_top, cz + hw - 0.06],
        inflate=0.20, material=trim_mat, detail="armor_trim",
    )
    # 3. Sculpted brow overhang ridge welded into north face
    asm.add_cube(
        bone_name, f"{prefix}_brow_overhang",
        [cx - hw + 0.32, y_base + height * 0.60, cz - hw - 0.62],
        [cx + hw - 0.32, y_base + height * 0.76, cz - hw + 0.45],
        material=brow_mat, detail="armor_trim",
    )
    # 4 & 5. Recessed dark eye sockets + vivid glowing irises welded into cranium
    eye_y0 = y_base + height * 0.32
    eye_y1 = y_base + height * 0.56
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        ex0 = cx + sgn * (hw * 0.30) - (0.95 if sgn < 0 else 0.15)
        ex1 = ex0 + 1.55
        asm.add_cube(
            bone_name, f"{prefix}_eye_sock_{side}",
            [ex0, eye_y0, cz - hw - 0.48], [ex1, eye_y1, cz - hw + 0.45],
            material="eye_socket", detail="plain",
        )
        asm.add_cube(
            bone_name, f"{prefix}_eye_iris_{side}",
            [ex0 + 0.24, eye_y0 + 0.22, cz - hw - 0.88], [ex1 - 0.24, eye_y1 - 0.18, cz - hw - 0.12],
            material=eye_glow_mat, detail="plain",
        )
    # 6. Nose / chin guard (or sculpted smith beard) welded into lower face
    asm.add_cube(
        bone_name, f"{prefix}_nose_bridge",
        [cx - 0.48, y_base + height * 0.22, cz - hw - 0.55],
        [cx + 0.48, y_base + height * 0.46, cz - hw + 0.45],
        material=skin_mat, detail="plain",
    )
    if beard_mat:
        asm.add_cube(
            bone_name, f"{prefix}_beard_jaw",
            [cx - hw * 0.86, y_base - 0.45, cz - hw - 0.72],
            [cx + hw * 0.86, y_base + height * 0.28, cz - hw + 0.55],
            material=beard_mat, detail="plain",
        )
        asm.add_cube(
            bone_name, f"{prefix}_beard_tip",
            [cx - hw * 0.52, y_base - 1.35, cz - hw - 0.58],
            [cx + hw * 0.52, y_base - 0.10, cz - hw + 0.32],
            material=beard_mat, detail="plain",
        )
    else:
        asm.add_cube(
            bone_name, f"{prefix}_chin_guard",
            [cx - hw * 0.54, y_base + 0.10, cz - hw - 0.52],
            [cx + hw * 0.54, y_base + height * 0.22, cz - hw + 0.45],
            material=trim_mat, detail="armor_trim",
        )


def _add_victim_dummy_rig(
    asm: studio.StudioAssembler,
    tunic_mat: str = "victim_tunic",
    trim_mat: str = "gold",
    accent_glow: str = "cyan_glow",
) -> None:
    """Build watertight CSG-welded ModelEngine R4.2.0 victim dummy rig: body_grey + head_pivot -> phead_victim."""
    asm.add_bone("hitbox", [0.0, 27.0, 0.0], parent=None)
    asm.add_cube("hitbox", "kfx_hitbox", [-10.0, 0.0, -10.0], [10.0, 34.0, 10.0], is_hitbox=True)

    # Root victim bone body_grey: split non-coplanar torso plates welded by >= 0.5v for 0 air gaps and compact volume
    asm.add_bone("body_grey", [0.0, 12.2, 0.0], parent=None, rotation=[2.0, 0.0, 0.0])
    asm.add_cube(
        "body_grey", "victim_belt_core", [-3.55, 11.4, -1.90], [3.55, 14.3, 1.90],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        "body_grey", "victim_belt_trim", [-3.55, 11.4, -1.90], [3.55, 14.3, 1.90],
        inflate=0.22, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        "body_grey", "victim_abdomen", [-3.35, 13.8, -1.78], [3.35, 17.6, 1.78],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_cube(
        "body_grey", "victim_chest_lo", [-3.78, 17.0, -2.02], [3.78, 20.8, 2.02],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_cube(
        "body_grey", "victim_chest_hi", [-3.62, 20.2, -1.88], [3.62, 23.9, 1.88],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_cube(
        "body_grey", "victim_chest_sigil", [-1.25, 18.0, -2.42], [1.25, 20.5, -1.55],
        material=accent_glow, detail="plain",
    )

    # Head hierarchy: head_pivot -> phead_victim (socketed deep into upper chest and neck)
    asm.add_bone("head_pivot", [0.0, 23.6, 0.0], parent="body_grey", rotation=[-2.0, 0.0, 0.0])
    asm.add_cube(
        "head_pivot", "victim_neck", [-1.65, 22.9, -1.55], [1.65, 25.1, 1.55],
        material="victim_slate", detail="plain",
    )
    asm.add_bone("phead_victim", [0.0, 24.5, 0.0], parent="head_pivot")
    _add_sculpted_head_parts(
        asm, "phead_victim", "victim", 0.0, 24.45, 0.0,
        half_w=3.35, height=7.1, skin_mat="victim_slate",
        brow_mat=tunic_mat, eye_glow_mat=accent_glow, trim_mat=trim_mat,
    )

    # Articulated 3-segment left arm (deep socket hinges around each pivot)
    asm.add_bone("left_arm", [-4.15, 22.3, 0.0], parent="body_grey", rotation=[0.0, 0.0, -6.0])
    asm.add_cube(
        "left_arm", "victim_l_pauldron_core", [-7.25, 20.9, -1.78], [-3.25, 23.5, 1.78],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        "left_arm", "victim_l_pauldron_trim", [-7.25, 20.9, -1.78], [-3.25, 23.5, 1.78],
        inflate=0.20, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        "left_arm", "victim_l_uarm", [-7.05, 17.1, -1.58], [-4.05, 21.5, 1.58],
        material="victim_slate", detail="plain",
    )
    asm.add_bone("left_forearm", [-5.55, 17.6, 0.0], parent="left_arm", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "left_forearm", "victim_l_farm", [-6.95, 12.9, -1.48], [-4.15, 18.1, 1.48],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_bone("left_hand", [-5.55, 13.4, 0.0], parent="left_forearm", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "left_hand", "victim_l_fist", [-6.75, 11.1, -1.35], [-4.35, 13.9, 1.35],
        material="victim_slate", detail="plain",
    )

    # Articulated 3-segment right arm (deep socket hinges around each pivot)
    asm.add_bone("right_arm", [4.15, 22.3, 0.0], parent="body_grey", rotation=[0.0, 0.0, 6.0])
    asm.add_cube(
        "right_arm", "victim_r_pauldron_core", [3.25, 20.9, -1.78], [7.25, 23.5, 1.78],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        "right_arm", "victim_r_pauldron_trim", [3.25, 20.9, -1.78], [7.25, 23.5, 1.78],
        inflate=0.20, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        "right_arm", "victim_r_uarm", [4.05, 17.1, -1.58], [7.05, 21.5, 1.58],
        material="victim_slate", detail="plain",
    )
    asm.add_bone("right_forearm", [5.55, 17.6, 0.0], parent="right_arm", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "right_forearm", "victim_r_farm", [4.15, 12.9, -1.48], [6.95, 18.1, 1.48],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_bone("right_hand", [5.55, 13.4, 0.0], parent="right_forearm", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "right_hand", "victim_r_fist", [4.35, 11.1, -1.35], [6.75, 13.9, 1.35],
        material="victim_slate", detail="plain",
    )

    # Articulated 3-segment legs (socketed deep into pelvis, knee, and ankle pivots)
    asm.add_bone("left_leg", [-1.85, 11.9, 0.0], parent="body_grey", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "left_leg", "victim_l_thigh", [-3.35, 6.2, -1.62], [-0.35, 12.4, 1.62],
        material=tunic_mat, detail="plain",
    )
    asm.add_bone("left_shin", [-1.85, 6.7, 0.0], parent="left_leg")
    asm.add_cube(
        "left_shin", "victim_l_shin", [-3.25, 1.9, -1.50], [-0.45, 7.2, 1.50],
        material="victim_boot", detail="armor_trim",
    )
    asm.add_bone("left_foot", [-1.85, 2.2, 0.0], parent="left_shin")
    asm.add_cube(
        "left_foot", "victim_l_boot", [-3.42, 0.10, -2.25], [-0.28, 2.65, 1.68],
        material="victim_boot", detail="plain",
    )
    asm.add_inflate_trim(
        "left_foot", "victim_l_boot_trim", [-3.42, 0.10, -2.25], [-0.28, 2.65, 1.68],
        inflate=0.16, material=trim_mat, detail="armor_trim",
    )

    asm.add_bone("right_leg", [1.85, 11.9, 0.0], parent="body_grey", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "right_leg", "victim_r_thigh", [0.35, 6.2, -1.62], [3.35, 12.4, 1.62],
        material=tunic_mat, detail="plain",
    )
    asm.add_bone("right_shin", [1.85, 6.7, 0.0], parent="right_leg")
    asm.add_cube(
        "right_shin", "victim_r_shin", [0.45, 1.9, -1.50], [3.25, 7.2, 1.50],
        material="victim_boot", detail="armor_trim",
    )
    asm.add_bone("right_foot", [1.85, 2.2, 0.0], parent="right_shin")
    asm.add_cube(
        "right_foot", "victim_r_boot", [0.28, 0.10, -2.25], [3.42, 2.65, 1.68],
        material="victim_boot", detail="plain",
    )
    asm.add_inflate_trim(
        "right_foot", "victim_r_boot_trim", [0.28, 0.10, -2.25], [3.42, 2.65, 1.68],
        inflate=0.16, material=trim_mat, detail="armor_trim",
    )


def _add_transient_vfx_burst(
    asm: studio.StudioAssembler,
    parent_bone: str,
    y_center: float,
    radius: float,
    glow_mat: str,
    cx: float = 0.0,
    cz: float = 0.0,
) -> str:
    """Add a transient vfx_spark_burst bone (hidden at scale 0 in idle, pops 0->1.3->0 in spawn/action)."""
    bname = "vfx_spark_burst"
    asm.add_bone(bname, [cx, y_center, cz], parent=parent_bone)
    for idx in range(4):
        ang = idx * 90.0 + 45.0
        rad = math.radians(ang)
        sx = cx + radius * math.cos(rad)
        sz = cz + radius * math.sin(rad)
        sy = y_center + (idx % 2) * 3.0
        asm.add_cutout_plane(
            bname, f"vfx_burst_glint_{idx}",
            [sx - 1.6, sy - 1.6, sz - 0.02], [sx + 1.6, sy + 1.6, sz + 0.02],
            plane_axis="z", profile="star_glint", material=glow_mat,
            origin=[sx, sy, sz], rotation=[0.0, -ang, 0.0], emissive_tip=True,
        )
    return bname


def _victim_spawn_tracks(
    lift_height: float = 11.5,
    spin_deg: float = 150.0,
    recoil_pitch: float = -20.0,
    length: float = 2.8,
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    """Generate authentic 3-phase victim dummy spawn tracks with phase lag and scale-to-0 exit."""
    t_exit = round(length - 0.15, 2)
    return {
        "body_grey": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.30, (0.0, 2.2, 1.4), "catmullrom"),
            ("position", 1.15, (0.4, lift_height * 0.72, 0.4), "catmullrom"),
            ("position", 1.85, (-0.3, lift_height, 0.0), "catmullrom"),
            ("position", t_exit, (0.0, lift_height + 2.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.30, (recoil_pitch, 18.0, -6.0), "catmullrom"),
            ("rotation", 1.20, (recoil_pitch * 0.55, spin_deg * 0.6, 7.0), "catmullrom"),
            ("rotation", 2.00, (8.0, spin_deg, 0.0), "catmullrom"),
            ("rotation", t_exit, (12.0, spin_deg + 30.0, 0.0), "linear"),
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 1.60, (0.96, 1.04, 0.96), "catmullrom"),
            ("scale", 2.20, (0.42, 0.52, 0.42), "catmullrom"),
            ("scale", t_exit, (0.0, 0.0, 0.0), "step"),
        ],
        "head_pivot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-24.0, 10.0, -8.0), "catmullrom"),
            ("rotation", 1.45, (-16.0, -12.0, 10.0), "catmullrom"),
            ("rotation", t_exit, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "phead_victim": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (-10.0, 12.0, -5.0), "catmullrom"),
            ("rotation", 1.60, (-6.0, -10.0, 6.0), "catmullrom"),
            ("rotation", t_exit, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_arm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (-46.0, 0.0, -32.0), "catmullrom"),
            ("rotation", 1.25, (-68.0, -12.0, -44.0), "catmullrom"),
            ("rotation", t_exit, (-30.0, 0.0, -20.0), "catmullrom"),
        ],
        "left_forearm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-28.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.45, (-42.0, 0.0, -16.0), "catmullrom"),
            ("rotation", t_exit, (-15.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-18.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 1.62, (-28.0, 0.0, -10.0), "catmullrom"),
            ("rotation", t_exit, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_arm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (-50.0, 0.0, 34.0), "catmullrom"),
            ("rotation", 1.25, (-64.0, 12.0, 46.0), "catmullrom"),
            ("rotation", t_exit, (-30.0, 0.0, 20.0), "catmullrom"),
        ],
        "right_forearm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-30.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.45, (-44.0, 0.0, 18.0), "catmullrom"),
            ("rotation", t_exit, (-15.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.64, (-18.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.62, (-28.0, 0.0, 10.0), "catmullrom"),
            ("rotation", t_exit, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_leg": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (18.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 1.35, (12.0, 0.0, -10.0), "catmullrom"),
            ("rotation", t_exit, (4.0, 0.0, -4.0), "catmullrom"),
        ],
        "left_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_exit, (8.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.70, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_exit, (6.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_leg": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-14.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 1.35, (14.0, 0.0, 10.0), "catmullrom"),
            ("rotation", t_exit, (4.0, 0.0, 4.0), "catmullrom"),
        ],
        "right_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.52, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_exit, (8.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.70, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_exit, (6.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_spark_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
            ("scale", 0.35, (1.28, 1.28, 1.28), "step"),
            ("scale", 1.25, (0.95, 0.95, 0.95), "catmullrom"),
            ("scale", 1.85, (1.30, 1.30, 1.30), "step"),
            ("scale", 2.40, (0.0, 0.0, 0.0), "step"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", t_exit, (0.0, 240.0, 0.0), "linear"),
        ],
    }


def _victim_idle_preview_tracks(
    length: float = 2.4,
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    """Grounded dramatic idle preview: feet planted at y=0, phase-lagged breathing torso & limbs, vfx_spark_burst hidden."""
    q = length * 0.25
    h = length * 0.50
    q3 = length * 0.75
    return {
        "body_grey": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", q, (0.45, 0.12, 0.20), "catmullrom"),
            ("position", h, (0.0, 0.18, -0.20), "catmullrom"),
            ("position", q3, (-0.45, 0.10, 0.15), "catmullrom"),
            ("position", length, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (-3.0, -5.0, -2.0), "catmullrom"),
            ("rotation", h, (4.0, 5.0, 2.0), "catmullrom"),
            ("rotation", length, (-3.0, -5.0, -2.0), "catmullrom"),
        ],
        "head_pivot": [
            ("rotation", 0.0, (-6.0, -5.0, 0.0), "catmullrom"),
            ("rotation", h + 0.18, (-12.0, 6.0, 3.0), "catmullrom"),
            ("rotation", length, (-6.0, -5.0, 0.0), "catmullrom"),
        ],
        "phead_victim": [
            ("rotation", 0.0, (-2.0, -4.0, 0.0), "catmullrom"),
            ("rotation", h + 0.34, (-6.0, 5.0, 2.0), "catmullrom"),
            ("rotation", length, (-2.0, -4.0, 0.0), "catmullrom"),
        ],
        "left_arm": [
            ("rotation", 0.0, (-14.0, 0.0, -14.0), "catmullrom"),
            ("rotation", h, (-28.0, -6.0, -24.0), "catmullrom"),
            ("rotation", length, (-14.0, 0.0, -14.0), "catmullrom"),
        ],
        "left_forearm": [
            ("rotation", 0.0, (-10.0, 0.0, -5.0), "catmullrom"),
            ("rotation", h + 0.22, (-22.0, 0.0, -10.0), "catmullrom"),
            ("rotation", length, (-10.0, 0.0, -5.0), "catmullrom"),
        ],
        "left_hand": [
            ("rotation", 0.0, (-6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", h + 0.42, (-16.0, 0.0, -8.0), "catmullrom"),
            ("rotation", length, (-6.0, 0.0, -4.0), "catmullrom"),
        ],
        "right_arm": [
            ("rotation", 0.0, (-16.0, 0.0, 14.0), "catmullrom"),
            ("rotation", h, (-30.0, 6.0, 24.0), "catmullrom"),
            ("rotation", length, (-16.0, 0.0, 14.0), "catmullrom"),
        ],
        "right_forearm": [
            ("rotation", 0.0, (-12.0, 0.0, 5.0), "catmullrom"),
            ("rotation", h + 0.22, (-24.0, 0.0, 10.0), "catmullrom"),
            ("rotation", length, (-12.0, 0.0, 5.0), "catmullrom"),
        ],
        "right_hand": [
            ("rotation", 0.0, (-6.0, 0.0, 4.0), "catmullrom"),
            ("rotation", h + 0.42, (-16.0, 0.0, 8.0), "catmullrom"),
            ("rotation", length, (-6.0, 0.0, 4.0), "catmullrom"),
        ],
        "left_leg": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", h, (0.0, -0.18, 0.0), "catmullrom"),
            ("position", length, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (2.0, 0.0, -2.0), "catmullrom"),
            ("rotation", h, (-3.0, 0.0, -2.0), "catmullrom"),
            ("rotation", length, (2.0, 0.0, -2.0), "catmullrom"),
        ],
        "left_shin": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", h + 0.16, (3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", h + 0.30, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_leg": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", h, (0.0, -0.18, 0.0), "catmullrom"),
            ("position", length, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (-2.0, 0.0, 2.0), "catmullrom"),
            ("rotation", h, (3.0, 0.0, 2.0), "catmullrom"),
            ("rotation", length, (-2.0, 0.0, 2.0), "catmullrom"),
        ],
        "right_shin": [
            ("rotation", 0.0, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", h + 0.16, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (2.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_foot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", h + 0.30, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_spark_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
            ("scale", length, (0.0, 0.0, 0.0), "step"),
        ],
    }


def _victim_climax_surge_tracks(
    length: float = 2.0,
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    """Secondary energetic climax loop clip for full animation coverage."""
    h = length * 0.5
    return {
        "body_grey": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", h, (0.3, 4.5, 0.0), "catmullrom"),
            ("position", length, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", h, (-12.0, 22.0, 4.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_arm": [
            ("rotation", 0.0, (-18.0, 0.0, -16.0), "catmullrom"),
            ("rotation", h, (-52.0, -8.0, -38.0), "catmullrom"),
            ("rotation", length, (-18.0, 0.0, -16.0), "catmullrom"),
        ],
        "left_forearm": [
            ("rotation", 0.0, (-12.0, 0.0, -6.0), "catmullrom"),
            ("rotation", h + 0.2, (-32.0, 0.0, -12.0), "catmullrom"),
            ("rotation", length, (-12.0, 0.0, -6.0), "catmullrom"),
        ],
        "right_arm": [
            ("rotation", 0.0, (-18.0, 0.0, 16.0), "catmullrom"),
            ("rotation", h, (-52.0, 8.0, 38.0), "catmullrom"),
            ("rotation", length, (-18.0, 0.0, 16.0), "catmullrom"),
        ],
        "right_forearm": [
            ("rotation", 0.0, (-12.0, 0.0, 6.0), "catmullrom"),
            ("rotation", h + 0.2, (-32.0, 0.0, 12.0), "catmullrom"),
            ("rotation", length, (-12.0, 0.0, 6.0), "catmullrom"),
        ],
        "vfx_spark_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
            ("scale", 0.5, (1.2, 1.2, 1.2), "step"),
            ("scale", 1.5, (0.0, 0.0, 0.0), "step"),
        ],
    }


# ---------------------------------------------------------------------------
# A. 6 Clean-Room 3D Animated Kill Effects (ModelEngine R4.2.0 Dual-Rig)
# ---------------------------------------------------------------------------


def build_celestial_constellation_ascend_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """1. Golden astral floor sigil + 4 sapphire-gold constellation pillars + celestial halo + star motes."""
    asm = _new_assembler(
        "celestial_constellation_ascend_kfx",
        theme="celestial_gold",
        accent_material="royal_gold",
        gem_material="star_berry",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (255, 232, 168)
    _add_victim_dummy_rig(asm, tunic_mat="celestial_navy", trim_mat="royal_gold", accent_glow="star_berry")

    vfx_root = "celestial_constellation_ascend_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Outer golden astral floor plinth (watertight double ring)
    asm.add_bone("astral_floor_dais", [0.0, 0.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "astral_floor_dais", "floor_sigil_seg",
        radius=15.0, y_bot=0.18, y_top=1.45, thickness=1.75, segments=14,
        material="celestial_navy", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "astral_floor_dais", "floor_gold_rim",
        radius=16.5, y_bot=0.35, y_top=1.28, thickness=1.25, segments=14,
        material="royal_gold", detail="armor_trim",
    )

    # 4 rising sapphire-gold star-constellation pillars resting cleanly atop plinth at NE/NW/SE/SW
    asm.add_bone("constellation_pillars", [0.0, 0.2, 0.0], parent=vfx_root)
    for idx, (sx, sz, yaw) in enumerate((
        (11.0, 11.0, 45.0),
        (-11.0, 11.0, -45.0),
        (11.0, -11.0, 135.0),
        (-11.0, -11.0, -135.0),
    )):
        pb = f"star_pillar_{idx}"
        asm.add_bone(pb, [sx, 1.55, sz], parent="constellation_pillars")
        asm.add_cube(
            pb, f"pillar_base_{idx}", [sx - 2.05, 1.54, sz - 2.05], [sx + 2.05, 5.4, sz + 2.05],
            origin=[sx, 3.45, sz], rotation=[0.0, yaw, 0.0],
            material="celestial_navy", detail="armor_trim",
        )
        asm.add_cube(
            pb, f"pillar_shaft_lo_{idx}", [sx - 1.38, 4.7, sz - 1.38], [sx + 1.38, 13.7, sz + 1.38],
            origin=[sx, 9.2, sz], rotation=[0.0, yaw, 0.0],
            material="celestial_indigo", detail="armor_trim",
        )
        asm.add_cube(
            pb, f"pillar_band_core_{idx}", [sx - 1.52, 13.1, sz - 1.52], [sx + 1.52, 15.9, sz + 1.52],
            origin=[sx, 14.5, sz], rotation=[0.0, yaw, 0.0],
            material="celestial_navy", detail="plain",
        )
        asm.add_inflate_trim(
            pb, f"pillar_band_{idx}", [sx - 1.52, 13.1, sz - 1.52], [sx + 1.52, 15.9, sz + 1.52],
            inflate=0.26, material="royal_gold", origin=[sx, 14.5, sz], rotation=[0.0, yaw, 0.0],
        )
        asm.add_cube(
            pb, f"pillar_shaft_hi_{idx}", [sx - 1.32, 15.3, sz - 1.32], [sx + 1.32, 25.0, sz + 1.32],
            origin=[sx, 20.1, sz], rotation=[0.0, yaw, 0.0],
            material="celestial_indigo", detail="armor_trim",
        )
        asm.add_cube(
            pb, f"pillar_crown_{idx}", [sx - 1.15, 24.4, sz - 1.15], [sx + 1.15, 28.0, sz + 1.15],
            origin=[sx, 26.2, sz], rotation=[22.5, yaw, 22.5],
            material="star_berry", detail="plain",
        )

    # Overhead celestial crown ring + ecosystem vfx_bone marker constellation_halo
    asm.add_bone("celestial_crown", [0.0, 36.2, 0.0], parent=vfx_root)
    asm.add_bone("constellation_halo", [0.0, 36.2, 0.0], parent="celestial_crown")
    _add_ring_segments(
        asm, "celestial_crown", "crown_arc",
        radius=11.0, y_bot=35.4, y_top=36.8, thickness=1.0, segments=10,
        material="royal_gold", detail="armor_trim",
    )
    # Non-intersecting opposing celestial solar arcs mounted cleanly into crown ring
    asm.add_cutout_plane(
        "celestial_crown", "crown_solar_arc_n",
        [-8.5, 36.2, -11.4], [8.5, 42.6, -11.36],
        plane_axis="z", profile="solar_halo_arc", material="royal_gold",
        emissive_tip=True,
    )
    asm.add_cutout_plane(
        "celestial_crown", "crown_solar_arc_s",
        [-8.5, 36.2, 11.36], [8.5, 42.6, 11.4],
        plane_axis="z", profile="solar_halo_arc", material="star_berry",
        emissive_tip=True,
    )

    # Orbiting star motes + transient burst bone
    asm.add_bone("celestial_hover_motes", [0.0, 22.0, 0.0], parent=vfx_root)
    for m_idx, (mx, my, mz, rot_y) in enumerate((
        (13.2, 17.0, 0.0, 0.0),
        (-13.2, 22.5, 0.0, 45.0),
        (0.0, 28.0, 12.8, 90.0),
        (0.0, 18.5, -12.8, 135.0),
        (9.5, 31.0, -9.5, 30.0),
        (-9.5, 29.0, 9.5, -30.0),
    )):
        asm.add_cutout_plane(
            "celestial_hover_motes", f"star_mote_{m_idx}",
            [mx - 1.8, my - 1.8, mz - 0.02], [mx + 1.8, my + 1.8, mz + 0.02],
            plane_axis="z", profile="star_glint",
            material="gold_glow" if m_idx % 2 == 0 else "star_berry",
            origin=[mx, my, mz], rotation=[0.0, rot_y, 0.0],
            emissive_tip=True,
        )
    _add_transient_vfx_burst(asm, vfx_root, 20.0, 10.5, "gold_glow")

    spawn_tracks = _victim_spawn_tracks(lift_height=13.0, spin_deg=180.0, recoil_pitch=-20.0, length=2.8)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.25, (1.06, 1.08, 1.06), "catmullrom"),
        ("scale", 0.55, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.15, (1.02, 1.04, 1.02), "catmullrom"),
        ("scale", 2.65, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["astral_floor_dais"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.65, (0.0, 270.0, 0.0), "linear"),
    ]
    spawn_tracks["constellation_pillars"] = [
        ("scale", 0.0, (1.0, 0.05, 1.0), "catmullrom"),
        ("scale", 0.45, (1.0, 1.08, 1.0), "catmullrom"),
        ("scale", 1.80, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.65, (1.0, 0.05, 1.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 2.65, (0.0, -120.0, 0.0), "catmullrom"),
    ]
    spawn_tracks["celestial_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.65, (0.0, 360.0, 0.0), "linear"),
        ("position", 0.0, (0.0, -2.0, 0.0), "catmullrom"),
        ("position", 1.20, (0.0, 3.5, 0.0), "catmullrom"),
        ("position", 2.65, (0.0, 6.0, 0.0), "catmullrom"),
    ]
    spawn_tracks["celestial_hover_motes"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.35, (1.15, 1.15, 1.15), "step"),
        ("scale", 1.75, (1.20, 1.20, 1.20), "catmullrom"),
        ("scale", 2.50, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.65, (0.0, 240.0, 0.0), "linear"),
    ]
    asm.add_animation("spawn", "once", 2.8, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["astral_floor_dais"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 120.0, 0.0), "linear"),
    ]
    idle_tracks["constellation_pillars"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 1.2, (1.0, 1.06, 1.0), "catmullrom"),
        ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    idle_tracks["celestial_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, -180.0, 0.0), "linear"),
    ]
    idle_tracks["celestial_hover_motes"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 1.8, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


def build_frost_glacier_shatter_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """2. Angled crystalline frost spikes + exploding ice-shard fragments + frost seal plinth."""
    asm = _new_assembler(
        "frost_glacier_shatter_kfx",
        theme="frost_glacier",
        accent_material="mithril_silver",
        gem_material="cyan_glow",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (168, 240, 255)
    _add_victim_dummy_rig(asm, tunic_mat="glacier_deep", trim_mat="mithril_silver", accent_glow="cyan_glow")

    vfx_root = "frost_glacier_shatter_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Expanding watertight frost seal plinth
    asm.add_bone("frost_seal_dais", [0.0, 0.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "frost_seal_dais", "frost_base_seg",
        radius=15.0, y_bot=0.18, y_top=1.48, thickness=1.85, segments=12,
        material="glacier_deep", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "frost_seal_dais", "frost_ice_rim",
        radius=16.5, y_bot=0.36, y_top=1.22, thickness=1.25, segments=12,
        material="frost_ice", detail="plain",
    )
    # Inner frost seal collar and radial ice veins keep the glacier dais within 0.05v
    # of the victim boots with zero OBB overlap so rest-pose connectivity stays intact.
    asm.add_cube(
        "frost_seal_dais", "frost_collar_n", [-4.62, 0.22, -3.95], [4.62, 0.78, -2.90],
        material="glacier_deep", detail="armor_trim",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_collar_s", [-4.62, 0.22, 1.92], [4.62, 0.78, 2.98],
        material="glacier_deep", detail="armor_trim",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_collar_w", [-4.68, 0.28, -3.15], [-3.63, 0.84, 2.18],
        material="glacier_deep", detail="armor_trim",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_collar_e", [3.63, 0.28, -3.15], [4.68, 0.84, 2.18],
        material="glacier_deep", detail="armor_trim",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_vein_w", [-14.40, 0.38, -0.76], [-4.35, 0.94, 0.76],
        material="glacier_crystal", detail="plain",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_vein_e", [4.35, 0.38, -0.76], [14.40, 0.94, 0.76],
        material="glacier_crystal", detail="plain",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_vein_n", [-0.76, 0.42, -14.40], [0.76, 0.98, -3.65],
        material="frost_ice", detail="plain",
    )
    asm.add_cube(
        "frost_seal_dais", "frost_vein_s", [-0.76, 0.42, 2.68], [0.76, 0.98, 14.40],
        material="frost_ice", detail="plain",
    )

    # 6 angled crystalline glacier spikes parented on frost_seal_dais (0 overlaps, 0.0% floating!)
    asm.add_bone("glacier_spikes", [0.0, 0.8, 0.0], parent="frost_seal_dais")
    for i in range(6):
        ang = i * 60.0
        rad = math.radians(ang)
        sx = 14.4 * math.cos(rad)
        sz = 14.4 * math.sin(rad)
        sb = f"ice_spike_{i}"
        asm.add_bone(sb, [sx, 0.8, sz], parent="glacier_spikes")
        asm.add_cube(
            sb, f"spike_base_{i}", [sx - 1.85, 0.95, sz - 1.85], [sx + 1.85, 6.0, sz + 1.85],
            origin=[sx, 3.5, sz], rotation=[10.0 * math.sin(rad), -ang, -10.0 * math.cos(rad)],
            material="glacier_deep", detail="plain",
        )
        asm.add_inflate_trim(
            sb, f"spike_trim_{i}", [sx - 1.85, 0.95, sz - 1.85], [sx + 1.85, 6.0, sz + 1.85],
            inflate=0.22, material="mithril_silver",
            origin=[sx, 3.5, sz], rotation=[10.0 * math.sin(rad), -ang, -10.0 * math.cos(rad)],
        )
        mx = 14.9 * math.cos(rad)
        mz = 14.9 * math.sin(rad)
        asm.add_cube(
            sb, f"spike_lower_{i}", [mx - 1.36, 5.2, mz - 1.36], [mx + 1.36, 15.2, mz + 1.36],
            origin=[mx, 10.2, mz], rotation=[13.0 * math.sin(rad), -ang + 15.0, -13.0 * math.cos(rad)],
            material="glacier_crystal", detail="plain",
        )
        ux = 15.2 * math.cos(rad)
        uz = 15.2 * math.sin(rad)
        asm.add_cube(
            sb, f"spike_tip_{i}", [ux - 0.92, 13.4, uz - 0.92], [ux + 0.92, 24.2, uz + 0.92],
            origin=[ux, 18.8, uz], rotation=[15.0 * math.sin(rad), -ang, -15.0 * math.cos(rad)],
            material="frost_ice", detail="plain",
        )

    # Exploding translucent ice-shard fragments (hover bone name for flying shards)
    asm.add_bone("glacier_hover_shards", [0.0, 26.0, 0.0], parent=vfx_root)
    for j in range(8):
        ang = j * 45.0 + 22.5
        rad = math.radians(ang)
        r_sh = 10.2 if j % 2 == 0 else 17.6
        y_sh = 26.8 + (j % 3) * 3.8
        px = r_sh * math.cos(rad)
        pz = r_sh * math.sin(rad)
        asm.add_cube(
            "glacier_hover_shards", f"ice_shard_{j}",
            [px - 0.85, y_sh - 1.5, pz - 0.55], [px + 0.85, y_sh + 1.5, pz + 0.55],
            origin=[px, y_sh, pz], rotation=[25.0, ang, 35.0],
            material="cyan_glow" if j % 3 == 0 else "frost_ice",
            detail="plain",
        )
    # Floating alpha-cutout crystalline frost motes
    asm.add_bone("frost_hover_motes", [0.0, 29.0, 0.0], parent=vfx_root)
    for k, (fx, fy, fz) in enumerate((
        (9.8, 30.0, 9.8), (-9.8, 32.0, 9.8), (9.8, 29.0, -9.8), (-9.8, 31.0, -9.8),
    )):
        asm.add_cutout_plane(
            "frost_hover_motes", f"frost_glint_{k}",
            [fx - 1.6, fy - 1.6, fz - 0.02], [fx + 1.6, fy + 1.6, fz + 0.02],
            plane_axis="z", profile="star_glint", material="cyan_glow",
            origin=[fx, fy, fz], rotation=[0.0, 45.0 * k, 0.0], emissive_tip=True,
        )
    _add_transient_vfx_burst(asm, vfx_root, 18.0, 10.2, "cyan_glow")

    spawn_tracks = _victim_spawn_tracks(lift_height=8.0, spin_deg=80.0, recoil_pitch=-24.0, length=2.6)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.22, (1.08, 1.12, 1.08), "catmullrom"),
        ("scale", 0.65, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.00, (1.05, 0.95, 1.05), "catmullrom"),
        ("scale", 2.48, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["frost_seal_dais"] = [
        ("scale", 0.0, (0.2, 1.0, 0.2), "catmullrom"),
        ("scale", 0.45, (1.1, 1.0, 1.1), "catmullrom"),
        ("scale", 1.85, (1.22, 0.85, 1.22), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.48, (0.0, -180.0, 0.0), "linear"),
    ]
    spawn_tracks["glacier_spikes"] = [
        ("scale", 0.0, (1.0, 0.08, 1.0), "catmullrom"),
        ("scale", 0.30, (1.0, 1.10, 1.0), "catmullrom"),
        ("scale", 1.20, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.48, (1.0, 0.08, 1.0), "catmullrom"),
    ]
    spawn_tracks["glacier_hover_shards"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.35, (0.75, 0.75, 0.75), "catmullrom"),
        ("scale", 0.95, (1.35, 1.35, 1.35), "catmullrom"),
        ("scale", 1.90, (1.55, 1.35, 1.55), "catmullrom"),
        ("scale", 2.40, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.48, (0.0, 260.0, 0.0), "linear"),
    ]
    spawn_tracks["frost_hover_motes"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.40, (1.2, 1.2, 1.2), "step"),
        ("scale", 1.30, (0.9, 0.9, 0.9), "catmullrom"),
        ("scale", 2.25, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("spawn", "once", 2.6, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["frost_seal_dais"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, -90.0, 0.0), "linear"),
    ]
    idle_tracks["glacier_hover_shards"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 2.0, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_tracks["glacier_spikes"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 1.2, (1.0, 1.05, 1.0), "catmullrom"),
        ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


def build_sakura_petal_vortex_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """3. Double-helix cherry-blossom ribbon vortex + fluttering sakura petals + golden wind-chime crown."""
    asm = _new_assembler(
        "sakura_petal_vortex_kfx",
        theme="sakura_shrine",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (255, 196, 228)
    _add_victim_dummy_rig(asm, tunic_mat="sakura_deep", trim_mat="royal_gold", accent_glow="gold_glow")

    vfx_root = "sakura_petal_vortex_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Shrine stone & sakura base dais (watertight)
    asm.add_bone("sakura_base_dais", [0.0, 0.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "sakura_base_dais", "sakura_dais_seg",
        radius=14.4, y_bot=0.2, y_top=1.4, thickness=1.55, segments=14,
        material="sakura_deep", detail="armor_trim",
    )

    # Continuous double-helix spiraling ribbon vortex (named petal_curtain for ecosystem vfx_bone)
    asm.add_bone("petal_curtain", [0.0, 16.0, 0.0], parent=vfx_root)
    for helix in range(2):
        phase_off = helix * 180.0
        mat_rib = "sakura_pink" if helix == 0 else "sakura_petal"
        h_pts: List[Tuple[float, float, float]] = []
        for k in range(11):
            t = k / 10.0
            ang = phase_off + t * 320.0
            rad = math.radians(ang)
            r_k = 13.6 - 2.6 * t
            y_k = 3.2 + 26.0 * t
            h_pts.append((r_k * math.cos(rad), y_k, r_k * math.sin(rad)))
        for step in range(10):
            alt = 0.08 if (step % 2 == 0) else -0.08
            _add_oriented_segment(
                asm, "petal_curtain", f"helix_{helix}_seg_{step}",
                h_pts[step], h_pts[step + 1],
                half_x=0.52 + alt, half_y=0.82 - alt, overlap_ext=0.72,
                material=mat_rib, detail="plain",
            )

    # Fluttering alpha-cutout sakura petals swirling upward
    asm.add_bone("sakura_petals", [0.0, 18.0, 0.0], parent=vfx_root)
    for p_idx in range(10):
        ang = p_idx * 36.0 + 18.0
        rad = math.radians(ang)
        r_p = 16.8 if p_idx % 2 == 0 else 9.6
        y_p = 6.2 + (p_idx % 5) * 5.4
        px = r_p * math.cos(rad)
        pz = r_p * math.sin(rad)
        asm.add_cutout_plane(
            "sakura_petals", f"blossom_sprig_{p_idx}",
            [px - 2.2, y_p - 2.2, pz - 0.02], [px + 2.2, y_p + 2.2, pz + 0.02],
            plane_axis="z", profile="sakura_blossom_sprig",
            material="sakura_pink" if p_idx % 3 != 0 else "shrine_vermilion",
            origin=[px, y_p, pz], rotation=[15.0, -ang, 10.0],
            emissive_tip=(p_idx % 3 == 0),
        )

    # Golden wind-chime crown overhead with hanging vermilion tags
    asm.add_bone("wind_chime_crown", [0.0, 36.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "wind_chime_crown", "chime_arch_seg",
        radius=9.8, y_bot=36.0, y_top=37.4, thickness=1.0, segments=10,
        material="royal_gold", detail="armor_trim",
    )
    for c_idx in range(4):
        ang = c_idx * 90.0 + 45.0
        rad = math.radians(ang)
        cx = 9.8 * math.cos(rad)
        cz = 9.8 * math.sin(rad)
        asm.add_cube(
            "wind_chime_crown", f"chime_bell_{c_idx}",
            [cx - 0.72, 33.8, cz - 0.72], [cx + 0.72, 36.4, cz + 0.72],
            material="gold_glow", detail="plain",
        )
        asm.add_cube(
            "wind_chime_crown", f"chime_tag_{c_idx}",
            [cx - 0.48, 30.8, cz - 0.24], [cx + 0.48, 34.2, cz + 0.24],
            origin=[cx, 33.8, cz], rotation=[0.0, -ang, 8.0],
            material="shrine_vermilion", detail="plain",
        )
    _add_transient_vfx_burst(asm, vfx_root, 35.8, 6.2, "gold_glow")

    spawn_tracks = _victim_spawn_tracks(lift_height=11.0, spin_deg=210.0, recoil_pitch=-16.0, length=2.9)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.30, (1.05, 1.05, 1.05), "catmullrom"),
        ("scale", 0.70, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.25, (1.04, 1.02, 1.04), "catmullrom"),
        ("scale", 2.75, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["petal_curtain"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, 540.0, 0.0), "linear"),
        ("scale", 0.0, (0.6, 0.1, 0.6), "catmullrom"),
        ("scale", 0.55, (1.0, 1.05, 1.0), "catmullrom"),
        ("scale", 2.75, (1.1, 1.1, 1.1), "catmullrom"),
    ]
    spawn_tracks["sakura_petals"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.35, (1.1, 1.1, 1.1), "step"),
        ("scale", 1.40, (1.2, 1.2, 1.2), "catmullrom"),
        ("scale", 2.55, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, -360.0, 0.0), "linear"),
    ]
    spawn_tracks["wind_chime_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, 220.0, 0.0), "linear"),
    ]
    asm.add_animation("spawn", "once", 2.9, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["petal_curtain"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 180.0, 0.0), "linear"),
    ]
    idle_tracks["sakura_petals"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, -180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 2.2, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_tracks["wind_chime_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 120.0, 0.0), "linear"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


def build_abyssal_reaper_chains_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """4. Continuous interlocking violet-edged iron chains + twin curved spectral reaper claws + abyssal seal."""
    asm = _new_assembler(
        "abyssal_reaper_chains_kfx",
        theme="abyssal_void",
        accent_material="reaper_edge",
        gem_material="amethyst_glow",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (196, 128, 255)
    _add_victim_dummy_rig(asm, tunic_mat="abyss_iron", trim_mat="reaper_edge", accent_glow="reaper_cyan")

    vfx_root = "abyssal_reaper_chains_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Unbroken obsidian + bright violet rune seal floor dais
    asm.add_bone("abyss_seal_dais", [0.0, 0.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "abyss_seal_dais", "abyss_dais_seg",
        radius=16.6, y_bot=0.15, y_top=1.35, thickness=1.75, segments=14,
        material="obsidian", detail="armor_trim", seg_gap_scale=1.26, y_stagger=0.14,
    )
    _add_ring_segments(
        asm, "abyss_seal_dais", "abyss_violet_inlay",
        radius=15.0, y_bot=0.45, y_top=1.20, thickness=1.25, segments=14,
        material="reaper_violet", detail="plain", seg_gap_scale=1.26, y_stagger=0.14,
    )

    # 4 curved helical catenary forged-iron chain strands wrapping organically around the victim
    asm.add_bone("reaper_chains", [0.0, 0.2, 0.0], parent="abyss_seal_dais")
    n_links = 11
    for c_idx in range(4):
        ang0 = c_idx * 90.0 + 45.0
        rad0 = math.radians(ang0)
        cb = f"chain_strand_{c_idx}"
        ax = 15.8 * math.cos(rad0)
        az = 15.8 * math.sin(rad0)
        asm.add_bone(cb, [ax, 0.8, az], parent="reaper_chains")
        # Ground obsidian-violet anchor pillar welded into seal dais
        asm.add_cube(
            cb, f"chain_anchor_base_{c_idx}",
            [ax - 1.55, 0.65, az - 1.55], [ax + 1.55, 3.45, az + 1.55],
            origin=[ax, 2.05, az], rotation=[0.0, -ang0, 0.0],
            material="obsidian", detail="armor_trim",
        )
        asm.add_cube(
            cb, f"chain_anchor_cap_{c_idx}",
            [ax - 1.15, 3.05, az - 1.15], [ax + 1.15, 5.15, az + 1.15],
            origin=[ax, 4.10, az], rotation=[0.0, -ang0, 0.0],
            material="reaper_violet", detail="armor_trim",
        )
        # Helical sagging catenary arc sweeping 64 deg around the victim with visible mid-span belly sag
        pts: List[Tuple[float, float, float]] = []
        for k in range(n_links + 1):
            t = k / float(n_links)
            ang_k = ang0 + 64.0 * (t ** 1.12)
            rad_k = math.radians(ang_k)
            r_k = 15.4 + (9.1 - 15.4) * (t ** 1.08) + 3.10 * math.sin(math.pi * t)
            y_k = 4.6 + 16.0 * (t ** 1.32) - 4.75 * math.sin(math.pi * t)
            pts.append((r_k * math.cos(rad_k), max(2.2, y_k), r_k * math.sin(rad_k)))

        for lk in range(n_links):
            # High-contrast alternating 0/90 deg dark forged-iron chain links with metallic rim trim
            taper = 1.0 - 0.024 * lk
            if lk % 2 == 0:
                hx, hy = 0.96 * taper, 0.30 * taper
                mat_lk = "obsidian"
                rim_mat = "reaper_steel"
            else:
                hx, hy = 0.30 * taper, 0.96 * taper
                mat_lk = "abyss_iron"
                rim_mat = "reaper_edge"
            _add_oriented_segment(
                asm,
                cb,
                f"chain_{c_idx}_link_{lk}",
                pts[lk],
                pts[lk + 1],
                half_x=hx,
                half_y=hy,
                overlap_ext=0.56,
                material=mat_lk,
                detail="armor_trim",
                inflate_trim_mat=rim_mat,
                inflate_amount=0.09,
                trim_detail="armor_trim",
            )

    # Twin unmistakable curved spectral reaper claws grasping inward from left (-X) and right (+X)
    asm.add_bone("reaper_claws", [0.0, 23.0, 0.0], parent=vfx_root)
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        claw_bone = f"reaper_claw_{side}"
        wrist_x = sgn * 13.4
        wrist_y = 22.8
        asm.add_bone(claw_bone, [wrist_x, wrist_y, 0.0], parent="reaper_claws")
        # Sleek dark tapered spectral wrist emerging from void
        _add_oriented_segment(
            asm, claw_bone, f"claw_forearm_{side}",
            (sgn * 16.0, 19.4, 0.0), (sgn * 12.6, 24.0, 0.0),
            half_x=0.88, half_y=0.76, overlap_ext=0.55,
            material="reaper_claw_dark", detail="armor_trim",
        )
        # Compact glowing violet shackle ring around tapered wrist
        asm.add_cube(
            claw_bone, f"claw_cuff_{side}",
            [sgn * 13.4 - 1.18, 22.2, -1.18], [sgn * 13.4 + 1.18, 23.6, 1.18],
            origin=[sgn * 13.4, 22.9, 0.0], rotation=[0.0, 0.0, -sgn * 28.0],
            material="reaper_violet", detail="armor_trim",
        )
        # Gaunt angular obsidian palm angled open toward victim
        _add_oriented_segment(
            asm, claw_bone, f"claw_palm_{side}",
            (sgn * 12.8, 23.6, 0.0), (sgn * 10.6, 27.6, 0.0),
            half_x=1.22, half_y=0.68, overlap_ext=0.60,
            material="reaper_claw_dark", detail="armor_trim",
        )
        # Glowing cyan-violet rune core set into palm back
        asm.add_cube(
            claw_bone, f"claw_palm_sigil_{side}",
            [sgn * 11.7 - 0.65, 25.2, -0.65], [sgn * 11.7 + 0.65, 26.6, 0.65],
            origin=[sgn * 11.7, 25.9, 0.0], rotation=[0.0, 45.0, -sgn * 25.0],
            material="reaper_cyan", detail="plain",
        )
        # 3 wide-splayed, dramatically hooked 2-segment talons curving over victim with cyan/violet razor glow
        for f_idx, (z_kn, z_mid, z_tip, y_arch) in enumerate((
            (-1.25, -2.75, -2.15, 0.0),
            (0.0, 0.0, 0.0, 1.35),
            (1.25, 2.75, 2.15, 0.0),
        )):
            knuckle = (sgn * 10.8, 27.2 + y_arch * 0.4, z_kn)
            mid_j = (sgn * 9.0, 32.2 + y_arch, z_mid)
            tip_p = (sgn * 4.2, 29.8 + y_arch * 0.5, z_tip)
            _add_oriented_segment(
                asm, claw_bone, f"claw_talon_{side}_{f_idx}_base",
                knuckle, mid_j,
                half_x=0.50, half_y=0.46, overlap_ext=0.52,
                material="reaper_claw_dark", detail="armor_trim",
                inflate_trim_mat="reaper_violet", inflate_amount=0.10,
            )
            _add_oriented_segment(
                asm, claw_bone, f"claw_talon_{side}_{f_idx}_tip",
                mid_j, tip_p,
                half_x=0.34, half_y=0.32, overlap_ext=0.48,
                material="reaper_cyan" if f_idx == 1 else "amethyst_glow",
                detail="plain",
            )
        # Opposing curved lower thumb talon hooking inward toward victim ribs
        th_base = (sgn * 11.4, 24.4, -1.2)
        th_mid = (sgn * 9.0, 23.4, -3.5)
        th_tip = (sgn * 5.4, 24.8, -2.4)
        _add_oriented_segment(
            asm, claw_bone, f"claw_thumb_{side}_base",
            th_base, th_mid,
            half_x=0.46, half_y=0.44, overlap_ext=0.48,
            material="reaper_claw_dark", detail="armor_trim",
            inflate_trim_mat="reaper_violet", inflate_amount=0.10,
        )
        _add_oriented_segment(
            asm, claw_bone, f"claw_thumb_{side}_tip",
            th_mid, th_tip,
            half_x=0.32, half_y=0.30, overlap_ext=0.44,
            material="reaper_cyan", detail="plain",
        )

    # Sweeping violet-cyan spectral slash arcs placed cleanly outside reaper forearms
    asm.add_bone("reaper_slash_arc", [0.0, 22.0, 0.0], parent=vfx_root)
    for s_idx in range(6):
        ang = -75.0 + s_idx * 30.0
        rad = math.radians(ang)
        sx = 17.6 * math.cos(rad)
        sz = 17.6 * math.sin(rad)
        asm.add_cutout_plane(
            "reaper_slash_arc", f"reap_crescent_{s_idx}",
            [sx - 2.6, 17.5 + s_idx * 0.5, sz - 0.02],
            [sx + 2.6, 21.2 + s_idx * 0.5, sz + 0.02],
            plane_axis="z", profile="slash_crescent_ribbon",
            material="amethyst_glow" if s_idx % 2 == 0 else "reaper_cyan",
            origin=[sx, 19.3 + s_idx * 0.5, sz], rotation=[16.0, -ang + 90.0, 12.0],
            emissive_tip=True,
        )

    # Rising spectral violet-cyan soul wisps curving cleanly from the sigil ring (replaces blocky '+' crosses)
    asm.add_bone("void_hover_plumes", [0.0, 14.0, 0.0], parent=vfx_root)
    for w_idx in range(4):
        ang = w_idx * 90.0 + 18.0
        rad = math.radians(ang)
        wx = 14.4 * math.cos(rad)
        wz = 14.4 * math.sin(rad)
        asm.add_cutout_plane(
            "void_hover_plumes", f"void_plume_{w_idx}",
            [wx - 1.75, 3.6, wz - 0.02], [wx + 1.75, 14.8, wz + 0.02],
            plane_axis="z", profile="soul_wisp_ribbon",
            material="reaper_violet" if w_idx % 2 == 0 else "reaper_cyan",
            origin=[wx, 9.2, wz], rotation=[8.0, -ang + 15.0, 0.0],
            emissive_tip=True,
        )

    asm.add_bone("vfx_spark_burst", [0.0, 14.0, 0.0], parent=vfx_root)
    for w_idx in range(6):
        ang = w_idx * 60.0 + 15.0
        rad = math.radians(ang)
        r_w = 10.2 if (w_idx % 2 == 0) else 13.4
        wx = r_w * math.cos(rad)
        wz = r_w * math.sin(rad)
        y_lo = 3.8 + (w_idx % 3) * 3.6
        y_hi = y_lo + 11.4
        asm.add_cutout_plane(
            "vfx_spark_burst", f"soul_wisp_ribbon_{w_idx}",
            [wx - 1.55, y_lo, wz - 0.02], [wx + 1.55, y_hi, wz + 0.02],
            plane_axis="z", profile="soul_wisp_ribbon",
            material="amethyst_glow" if (w_idx % 2 == 0) else "reaper_cyan",
            origin=[wx, 0.5 * (y_lo + y_hi), wz],
            rotation=[10.0, -ang + 24.0, -8.0 if (w_idx % 2 == 0) else 8.0],
            emissive_tip=True,
        )

    spawn_tracks = _victim_spawn_tracks(lift_height=6.8, spin_deg=-85.0, recoil_pitch=16.0, length=2.7)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.25, (1.06, 1.05, 1.06), "catmullrom"),
        ("scale", 0.75, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.15, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.48, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["abyss_seal_dais"] = [
        ("rotation", 0.0, (0.0, -14.0, 0.0), "catmullrom"),
        ("rotation", 1.55, (0.0, 14.0, 0.0), "catmullrom"),
        ("rotation", 2.48, (0.0, 32.0, 0.0), "linear"),
    ]
    spawn_tracks["reaper_chains"] = [
        ("scale", 0.0, (1.0, 0.35, 1.0), "catmullrom"),
        ("scale", 0.48, (1.0, 0.98, 1.0), "catmullrom"),
        ("scale", 1.15, (1.0, 1.04, 1.0), "catmullrom"),
        ("scale", 1.70, (1.0, 1.04, 1.0), "catmullrom"),
        ("scale", 2.20, (1.0, 0.65, 1.0), "catmullrom"),
        ("scale", 2.48, (1.0, 0.42, 1.0), "catmullrom"),
    ]
    spawn_tracks["reaper_claws"] = [
        ("scale", 0.0, (0.2, 0.2, 0.2), "catmullrom"),
        ("scale", 0.38, (1.06, 1.06, 1.06), "catmullrom"),
        ("scale", 1.50, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.15, (0.55, 0.55, 0.55), "catmullrom"),
        ("scale", 2.48, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["reaper_claw_l"] = [
        ("rotation", 0.0, (0.0, 0.0, -28.0), "catmullrom"),
        ("rotation", 0.45, (0.0, 8.0, -6.0), "catmullrom"),
        ("rotation", 1.45, (4.0, 14.0, 14.0), "catmullrom"),
        ("rotation", 2.40, (8.0, 18.0, 22.0), "catmullrom"),
    ]
    spawn_tracks["reaper_claw_r"] = [
        ("rotation", 0.0, (0.0, 0.0, 28.0), "catmullrom"),
        ("rotation", 0.45, (0.0, -8.0, 6.0), "catmullrom"),
        ("rotation", 1.45, (4.0, -14.0, -14.0), "catmullrom"),
        ("rotation", 2.40, (8.0, -18.0, -22.0), "catmullrom"),
    ]
    spawn_tracks["reaper_slash_arc"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.35, (1.10, 1.10, 1.10), "step"),
        ("scale", 1.85, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.40, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, -90.0, 0.0), "catmullrom"),
        ("rotation", 1.10, (0.0, 195.0, 0.0), "catmullrom"),
        ("rotation", 2.45, (0.0, 360.0, 0.0), "linear"),
    ]
    spawn_tracks["void_hover_plumes"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.30, (1.0, 0.85, 1.0), "catmullrom"),
        ("scale", 1.40, (1.04, 1.18, 1.04), "catmullrom"),
        ("scale", 2.15, (0.95, 1.32, 0.95), "catmullrom"),
        ("scale", 2.48, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.48, (0.0, -180.0, 0.0), "linear"),
    ]
    spawn_tracks["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.85, (0.0, 0.0, 0.0), "step"),
        ("scale", 1.35, (0.88, 0.96, 0.88), "catmullrom"),
        ("scale", 2.08, (1.14, 1.36, 1.14), "catmullrom"),
        ("scale", 2.45, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.85, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.45, (0.0, 210.0, 0.0), "linear"),
    ]
    asm.add_animation("spawn", "once", 2.7, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["reaper_slash_arc"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 2.4, (0.0, 0.0, 0.0), "step"),
    ]
    idle_tracks["void_hover_plumes"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 1.6, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_tracks["reaper_chains"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 1.2, (1.0, 1.03, 1.0), "catmullrom"),
        ("scale", 2.4, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    idle_tracks["reaper_claw_l"] = [
        ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
        ("rotation", 1.2, (0.0, 6.0, 6.0), "catmullrom"),
        ("rotation", 2.4, (0.0, 0.0, -4.0), "catmullrom"),
    ]
    idle_tracks["reaper_claw_r"] = [
        ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
        ("rotation", 1.2, (0.0, -6.0, -6.0), "catmullrom"),
        ("rotation", 2.4, (0.0, 0.0, 4.0), "catmullrom"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


def build_solar_supernova_pillar_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """5. Collapsing golden sun-core + tiered radial solar shockwave hoops + phoenix feather plumes."""
    asm = _new_assembler(
        "solar_supernova_pillar_kfx",
        theme="solar_gold",
        accent_material="royal_gold",
        gem_material="fire_mid",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (255, 212, 128)
    _add_victim_dummy_rig(asm, tunic_mat="solar_bronze", trim_mat="royal_gold", accent_glow="fire_mid")

    vfx_root = "solar_supernova_pillar_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Tiered radial cel-shaded solar shockwave hoops (named solar_monolith for ecosystem vfx_bone)
    asm.add_bone("solar_monolith", [0.0, 0.2, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "solar_monolith", "solar_tier_low",
        radius=16.0, y_bot=0.4, y_top=1.8, thickness=1.65, segments=14,
        material="solar_bronze", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "solar_monolith", "solar_tier_mid",
        radius=14.6, y_bot=13.5, y_top=15.0, thickness=1.35, segments=12,
        material="solar_amber", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "solar_monolith", "solar_tier_hi",
        radius=12.6, y_bot=25.2, y_top=26.6, thickness=1.25, segments=12,
        material="royal_gold", detail="armor_trim",
    )

    # Collapsing golden sun-core hovering cleanly above victim head (token 'hover' avoids idle VFX leak)
    asm.add_bone("solar_hover_core", [0.0, 38.0, 0.0], parent=vfx_root)
    asm.add_cube(
        "solar_hover_core", "sun_core_inner", [-2.6, 35.4, -2.6], [2.6, 40.6, 2.6],
        origin=[0.0, 38.0, 0.0], rotation=[22.5, 45.0, 22.5],
        material="fire_mid", detail="plain",
    )
    asm.add_inflate_trim(
        "solar_hover_core", "sun_core_cage", [-2.6, 35.4, -2.6], [2.6, 40.6, 2.6],
        inflate=0.32, material="royal_gold",
        origin=[0.0, 38.0, 0.0], rotation=[22.5, 45.0, 22.5],
    )
    # 4 radial solar monolith pylons welded cleanly across all 3 tiers
    for p_idx in range(4):
        ang = p_idx * 90.0
        rad = math.radians(ang)
        px = 15.2 * math.cos(rad)
        pz = 15.2 * math.sin(rad)
        asm.add_cube(
            "solar_monolith", f"solar_pylon_{p_idx}",
            [px - 1.25, 1.0, pz - 1.25], [px + 1.25, 25.8, pz + 1.25],
            origin=[px, 13.4, pz], rotation=[0.0, -ang, 0.0],
            material="solar_bronze", detail="armor_trim",
        )
        # Welded upper brace bridging pylon into high tier
        bx = 13.8 * math.cos(rad)
        bz = 13.8 * math.sin(rad)
        asm.add_cube(
            "solar_monolith", f"solar_brace_{p_idx}",
            [bx - 1.8, 24.8, bz - 0.85], [bx + 1.8, 26.2, bz + 0.85],
            origin=[bx, 25.5, bz], rotation=[0.0, -ang, 0.0],
            material="royal_gold", detail="armor_trim",
        )

    # Ascending molten-gold phoenix feather plumes (token 'hover' avoids idle VFX leak)
    asm.add_bone("phoenix_hover_plumes", [0.0, 20.0, 0.0], parent=vfx_root)
    for f_idx in range(8):
        ang = f_idx * 45.0 + 22.5
        rad = math.radians(ang)
        r_f = 15.8 if f_idx % 2 == 0 else 18.0
        y_f = 8.0 + (f_idx % 4) * 6.5
        fx = r_f * math.cos(rad)
        fz = r_f * math.sin(rad)
        asm.add_cutout_plane(
            "phoenix_hover_plumes", f"phoenix_plume_{f_idx}",
            [fx - 1.9, y_f - 2.6, fz - 0.02], [fx + 1.9, y_f + 2.6, fz + 0.02],
            plane_axis="z", profile="vortex_flame_plume",
            material="fire_mid" if f_idx % 3 == 0 else "solar_amber",
            origin=[fx, y_f, fz], rotation=[10.0, -ang, 12.0],
            emissive_tip=True,
        )
    _add_transient_vfx_burst(asm, vfx_root, 20.0, 10.6, "fire_mid")

    spawn_tracks = _victim_spawn_tracks(lift_height=12.0, spin_deg=160.0, recoil_pitch=-22.0, length=2.75)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.25, (1.12, 1.10, 1.12), "catmullrom"),
        ("scale", 0.70, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.15, (1.08, 1.04, 1.08), "catmullrom"),
        ("scale", 2.60, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["solar_hover_core"] = [
        ("scale", 0.0, (1.45, 1.45, 1.45), "catmullrom"),
        ("scale", 0.35, (0.45, 0.45, 0.45), "catmullrom"),
        ("scale", 0.65, (1.40, 1.40, 1.40), "step"),
        ("scale", 1.85, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.50, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.60, (180.0, 360.0, 90.0), "linear"),
    ]
    spawn_tracks["solar_monolith"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.60, (0.0, -240.0, 0.0), "linear"),
        ("scale", 0.0, (0.35, 0.1, 0.35), "catmullrom"),
        ("scale", 0.50, (1.08, 1.05, 1.08), "catmullrom"),
        ("scale", 2.00, (1.18, 1.0, 1.18), "catmullrom"),
    ]
    spawn_tracks["phoenix_hover_plumes"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.35, (0.0, 6.0, 0.0), "catmullrom"),
        ("position", 2.60, (0.0, 11.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.60, (0.0, 300.0, 0.0), "linear"),
    ]
    asm.add_animation("spawn", "once", 2.75, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["solar_hover_core"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (90.0, 180.0, 45.0), "linear"),
    ]
    idle_tracks["solar_monolith"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, -120.0, 0.0), "linear"),
    ]
    idle_tracks["phoenix_hover_plumes"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 2.0, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


def build_jade_dragon_spirit_kfx(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """6. Continuous 16-segment helical emerald-jade eastern dragon spiraling around an unbroken lotus rune ring."""
    asm = _new_assembler(
        "jade_dragon_spirit_kfx",
        theme="jade_celestial",
        accent_material="royal_gold",
        gem_material="emerald_glow",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (138, 255, 206)
    _add_victim_dummy_rig(asm, tunic_mat="jade_scale", trim_mat="royal_gold", accent_glow="emerald_glow")

    vfx_root = "jade_dragon_spirit_kfx"
    asm.add_bone(vfx_root, [0.0, 0.0, 0.0], parent=None)

    # Unbroken double-band jade-and-gold lotus ritual ring (zero corner cracks, zero z-fights)
    asm.add_bone("lotus_sigil_base", [0.0, 0.8, 0.0], parent=vfx_root)
    _add_ring_segments(
        asm, "lotus_sigil_base", "lotus_gold_rim",
        radius=16.2, y_bot=0.18, y_top=1.32, thickness=1.65, segments=16,
        material="royal_gold", detail="armor_trim", seg_gap_scale=1.28, y_stagger=0.14,
    )
    _add_ring_segments(
        asm, "lotus_sigil_base", "lotus_jade_inner",
        radius=14.6, y_bot=0.40, y_top=1.18, thickness=1.55, segments=16,
        material="jade_scale", detail="armor_trim", seg_gap_scale=1.28, y_stagger=0.14,
    )
    # 8 blooming jade-and-gold lotus petals welded directly into the outer/inner ritual circle
    for lp in range(8):
        ang = lp * 45.0
        rad = math.radians(ang)
        lx = 15.2 * math.cos(rad)
        lz = 15.2 * math.sin(rad)
        asm.add_cube(
            "lotus_sigil_base", f"lotus_petal_{lp}",
            [lx - 2.35, 0.85, lz - 1.15], [lx + 2.35, 2.25, lz + 1.15],
            origin=[lx, 1.35, lz], rotation=[0.0, -ang, -18.0],
            material="jade_light" if lp % 2 == 0 else "royal_gold",
            detail="armor_trim",
        )

    # 16-segment continuous helical spline jade dragon + ecosystem vfx_bone jade_orbit_ring
    asm.add_bone("jade_serpent_coil", [0.0, 18.0, 0.0], parent=vfx_root)
    asm.add_bone("jade_orbit_ring", [0.0, 18.0, 0.0], parent="jade_serpent_coil")
    n_segs = 16
    helix_pts: List[Tuple[float, float, float]] = []
    for k in range(n_segs + 1):
        t = k / float(n_segs)
        ang = -120.0 + t * 390.0
        rad = math.radians(ang)
        r_k = 13.8 - 3.0 * t
        y_k = 2.6 + 33.4 * t
        helix_pts.append((r_k * math.cos(rad), y_k, r_k * math.sin(rad)))

    for s in range(n_segs):
        t_mid = (s + 0.5) / float(n_segs)
        # Smooth organic taper: slender tail tip (s=0..3), muscular mid-coil, sleek neck into skull
        if t_mid < 0.25:
            scale_rad = 0.48 + 0.52 * (t_mid / 0.25)
        elif t_mid < 0.82:
            scale_rad = 1.0 + 0.08 * math.sin(math.pi * (t_mid - 0.25) / 0.57)
        else:
            scale_rad = 1.0 - 0.10 * ((t_mid - 0.82) / 0.18)

        # Slight alternating cross-section delta prevents coplanar z-fighting on overlapping neighbors
        alt = 0.14 if (s % 2 == 0) else -0.14
        hx = 1.48 * scale_rad + alt
        hy = 1.38 * scale_rad - alt * 0.6
        p0 = helix_pts[s]
        p1 = helix_pts[s + 1]
        rx, ry, dist, (mx, my, mz) = _add_oriented_segment(
            asm,
            "jade_serpent_coil",
            f"dragon_coil_{s}",
            p0,
            p1,
            half_x=hx,
            half_y=hy,
            overlap_ext=0.95,
            material="jade_emerald" if s % 2 == 0 else "jade_scale",
            detail="armor_trim",
        )
        # Continuous golden dorsal spine ridge welded along the top of every body segment
        if s >= 1:
            ridge_w = max(0.32, 0.48 * scale_rad)
            ridge_h = max(0.45, 0.72 * scale_rad)
            r_half_z = 0.5 * dist + 0.72
            asm.add_cube(
                "jade_serpent_coil",
                f"dragon_ridge_{s}",
                [mx - ridge_w, my + hy - 0.35, mz - r_half_z],
                [mx + ridge_w, my + hy + ridge_h, mz + r_half_z],
                origin=[mx, my, mz],
                rotation=[rx, ry, 0.0],
                material="royal_gold" if s % 3 != 0 else "gold_glow",
                detail="armor_trim",
            )
        if s >= 3 and s % 3 == 0:
            asm.add_cutout_plane(
                "jade_serpent_coil",
                f"dragon_crest_{s}",
                [mx - 0.02, my + hy + 0.25, mz - 1.55],
                [mx + 0.02, my + hy + 2.35, mz + 1.55],
                plane_axis="x",
                profile="dorsal_fin_crest",
                material="royal_gold",
                origin=[mx, my, mz],
                rotation=[rx, ry, 0.0],
                emissive_tip=True,
            )

    # Sculpted Eastern Jade Dragon Head welded directly into top neck segment dragon_coil_15
    head_anchor = helix_pts[n_segs]
    hx0, hy0, hz0 = head_anchor
    asm.add_bone("jade_dragon_head", [hx0, hy0, hz0], parent="jade_serpent_coil")
    # Cranium welded deeply over helix apex (hx0=0.0, hy0=36.0, hz0=-10.8) facing front-right/camera
    asm.add_cube(
        "jade_dragon_head", "jdragon_skull",
        [hx0 - 2.45, hy0 - 1.55, hz0 - 3.65], [hx0 + 2.45, hy0 + 2.35, hz0 + 1.65],
        origin=[hx0, hy0 + 0.4, hz0 - 0.6], rotation=[4.0, -32.0, 0.0],
        material="jade_emerald", detail="eastern_dragon_head",
    )
    asm.add_cube(
        "jade_dragon_head", "jdragon_snout",
        [hx0 - 1.65, hy0 - 0.55, hz0 - 6.85], [hx0 + 1.65, hy0 + 1.45, hz0 - 2.65],
        origin=[hx0, hy0 + 0.4, hz0 - 0.6], rotation=[4.0, -32.0, 0.0],
        material="jade_light", detail="armor_trim",
    )
    asm.add_cube(
        "jade_dragon_head", "jdragon_jaw",
        [hx0 - 1.42, hy0 - 1.75, hz0 - 6.15], [hx0 + 1.42, hy0 - 0.55, hz0 - 2.25],
        origin=[hx0, hy0 + 0.4, hz0 - 0.6], rotation=[16.0, -32.0, 0.0],
        material="jade_dark", detail="plain",
    )
    asm.add_cube(
        "jade_dragon_head", "jdragon_crest_brow",
        [hx0 - 2.25, hy0 + 1.55, hz0 - 3.45], [hx0 + 2.25, hy0 + 2.75, hz0 + 0.65],
        origin=[hx0, hy0 + 0.4, hz0 - 0.6], rotation=[4.0, -32.0, 0.0],
        material="royal_gold", detail="armor_trim",
    )
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        # Glowing dragon eyes welded on skull flanks
        asm.add_cube(
            "jade_dragon_head", f"jdragon_eye_{side}",
            [hx0 + sgn * 1.65 - 0.55, hy0 + 0.55, hz0 - 3.95],
            [hx0 + sgn * 1.65 + 0.55, hy0 + 1.50, hz0 - 2.55],
            origin=[hx0, hy0 + 0.4, hz0 - 0.6], rotation=[4.0, -32.0, 0.0],
            material="gold_glow", detail="plain",
        )
        # Swept golden antlers welded deep into skull crown
        asm.add_cube(
            "jade_dragon_head", f"jdragon_horn_{side}",
            [hx0 + sgn * 1.75 - 0.48, hy0 + 1.55, hz0 - 0.65],
            [hx0 + sgn * 1.75 + 0.48, hy0 + 6.45, hz0 + 0.35],
            origin=[hx0 + sgn * 1.75, hy0 + 1.85, hz0 - 0.15],
            rotation=[-28.0, -32.0, -sgn * 20.0],
            material="royal_gold", detail="armor_trim",
        )
        # Swept golden eastern dragon whiskers welded directly into snout flanks using shared head pivot
        asm.add_cube(
            "jade_dragon_head", f"jdragon_whisker_{side}",
            [hx0 + sgn * 1.45 - 0.36, hy0 - 0.45, hz0 - 5.95],
            [hx0 + sgn * 1.45 + 0.36, hy0 + 0.25, hz0 - 2.15],
            origin=[hx0, hy0 + 0.4, hz0 - 0.6],
            rotation=[4.0, -32.0, 0.0],
            material="gold_glow", detail="plain",
        )

    # Turquoise mist ribbons orbiting the lotus (token 'hover' avoids idle VFX leak & structural float)
    asm.add_bone("jade_hover_mist", [0.0, 15.0, 0.0], parent=vfx_root)
    for w_idx in range(4):
        ang = w_idx * 90.0 + 45.0
        rad = math.radians(ang)
        wx = 15.6 * math.cos(rad)
        wz = 15.6 * math.sin(rad)
        asm.add_cutout_plane(
            "jade_hover_mist", f"jade_mist_{w_idx}",
            [wx - 2.1, 7.0 + w_idx * 2.4, wz - 0.02],
            [wx + 2.1, 14.5 + w_idx * 2.4, wz + 0.02],
            plane_axis="z", profile="venom_stream_ribbon",
            material="emerald_glow" if w_idx % 2 == 0 else "jade_light",
            origin=[wx, 10.7 + w_idx * 2.4, wz], rotation=[0.0, -ang, 0.0],
            emissive_tip=True,
        )
    _add_transient_vfx_burst(asm, vfx_root, 35.5, 6.4, "emerald_glow")

    spawn_tracks = _victim_spawn_tracks(lift_height=10.5, spin_deg=180.0, recoil_pitch=-18.0, length=2.9)
    spawn_tracks[vfx_root] = [
        ("scale", 0.0, (0.05, 0.05, 0.05), "catmullrom"),
        ("scale", 0.30, (1.06, 1.08, 1.06), "catmullrom"),
        ("scale", 0.70, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 2.25, (1.05, 1.05, 1.05), "catmullrom"),
        ("scale", 2.75, (0.0, 0.0, 0.0), "step"),
    ]
    spawn_tracks["lotus_sigil_base"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, -180.0, 0.0), "linear"),
    ]
    spawn_tracks["jade_serpent_coil"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, 420.0, 0.0), "linear"),
        ("scale", 0.0, (0.55, 0.12, 0.55), "catmullrom"),
        ("scale", 0.55, (1.0, 1.04, 1.0), "catmullrom"),
        ("scale", 2.75, (1.05, 1.05, 1.05), "catmullrom"),
    ]
    spawn_tracks["jade_dragon_head"] = [
        ("rotation", 0.0, (10.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.85, (-8.0, 12.0, 0.0), "catmullrom"),
        ("rotation", 1.85, (6.0, -10.0, 0.0), "catmullrom"),
        ("rotation", 2.75, (-4.0, 0.0, 0.0), "catmullrom"),
    ]
    spawn_tracks["jade_hover_mist"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.35, (1.1, 1.1, 1.1), "step"),
        ("scale", 2.50, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.75, (0.0, -240.0, 0.0), "linear"),
    ]
    asm.add_animation("spawn", "once", 2.9, spawn_tracks, snapping=20)

    idle_tracks = _victim_idle_preview_tracks(length=2.4)
    idle_tracks["lotus_sigil_base"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, -90.0, 0.0), "linear"),
    ]
    idle_tracks["jade_serpent_coil"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.4, (0.0, 180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 1.6, 0.0), "catmullrom"),
        ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_tracks["jade_dragon_head"] = [
        ("rotation", 0.0, (-4.0, -6.0, 0.0), "catmullrom"),
        ("rotation", 1.2, (6.0, 6.0, 0.0), "catmullrom"),
        ("rotation", 2.4, (-4.0, -6.0, 0.0), "catmullrom"),
    ]
    asm.add_animation("idle_preview", "loop", 2.4, idle_tracks, snapping=20)
    asm.add_animation("climax_surge", "loop", 2.0, _victim_climax_surge_tracks(2.0), snapping=20)
    return asm


# ---------------------------------------------------------------------------
# B. Standardized Multi-Actor NPC Skeleton & 4 3D Animated RPG Scenes
# ---------------------------------------------------------------------------


def _add_scene_actor(
    asm: studio.StudioAssembler,
    root_name: str,
    pos_xyz: Tuple[float, float, float],
    yaw_deg: float,
    prefix: str,
    canonical_slots: bool,
    tunic_mat: str,
    pant_mat: str,
    boot_mat: str,
    hair_hat_mat: str,
    trim_mat: str,
    skin_mat: str = "warm_skin",
    hat_style: str = "crown",
    back_style: str = "pack",
    r_item_style: str = "hammer",
    l_item_style: str = "tongs",
    accent_glow: str = "gold_glow",
    seated: bool = False,
    height_scale: float = 1.0,
    beard_mat: Optional[str] = None,
    apron_mat: Optional[str] = None,
) -> Dict[str, str]:
    """Build a watertight CSG-welded ModelEngine R4.2.0 modular NPC actor with 6 canonical changepart slots."""
    px, py, pz = pos_xyz
    hs = max(0.75, min(1.15, float(height_scale)))
    ws = 0.88 + 0.12 * hs
    asm.add_bone(root_name, [px, py, pz], parent=None, rotation=[0.0, yaw_deg, 0.0])

    names = {
        "body": "body" if canonical_slots else f"{prefix}_body",
        "head": "head" if canonical_slots else f"{prefix}_head",
        "hat": "h_hat" if canonical_slots else f"h_{prefix}_hat",
        "back": "backpack" if canonical_slots else f"{prefix}_backpack",
        "rarm": "right_arm" if canonical_slots else f"{prefix}_right_arm",
        "rfarm": "right_forearm" if canonical_slots else f"{prefix}_right_forearm",
        "ritem": "right_item" if canonical_slots else f"{prefix}_right_item",
        "larm": "left_arm" if canonical_slots else f"{prefix}_left_arm",
        "lfarm": "left_forearm" if canonical_slots else f"{prefix}_left_forearm",
        "litem": "left_item" if canonical_slots else f"{prefix}_left_item",
        "lleg": "left_leg" if canonical_slots else f"{prefix}_left_leg",
        "lpant": "left_pant" if canonical_slots else f"{prefix}_left_pant",
        "lfoot": "left_foot" if canonical_slots else f"{prefix}_left_foot",
        "rleg": "right_leg" if canonical_slots else f"{prefix}_right_leg",
        "rpant": "right_pant" if canonical_slots else f"{prefix}_right_pant",
        "rfoot": "right_foot" if canonical_slots else f"{prefix}_right_foot",
    }

    # Hip height: seated sits cleanly on stool top, standing scales with height_scale
    y_hip = py + (7.8 if seated else 11.4 * hs)
    tw = 3.50 * ws
    td = 1.82 * ws
    torso_h = 11.2 * hs

    # Split non-coplanar torso plates welded by >= 0.5v (sash bottom at y_hip+0.24 clears hip thighs cleanly!)
    asm.add_bone(names["body"], [px, y_hip, pz], parent=root_name, rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        names["body"], f"{prefix}_sash_core",
        [px - tw, y_hip + 0.24, pz - td], [px + tw, y_hip + 2.35 * hs, pz + td],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        names["body"], f"{prefix}_sash",
        [px - tw, y_hip + 0.24, pz - td], [px + tw, y_hip + 2.35 * hs, pz + td],
        inflate=0.20, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        names["body"], f"{prefix}_torso_lo",
        [px - tw * 0.94, y_hip + 1.85 * hs, pz - td * 0.94],
        [px + tw * 0.94, y_hip + 6.95 * hs, pz + td * 0.94],
        material=tunic_mat, detail="armor_trim",
    )
    asm.add_cube(
        names["body"], f"{prefix}_torso_hi",
        [px - tw * 1.04, y_hip + 6.35 * hs, pz - td * 1.04],
        [px + tw * 1.04, y_hip + torso_h, pz + td * 1.04],
        material=tunic_mat, detail="armor_trim",
    )
    if apron_mat:
        # Distinct sculpted front leather work apron welded into front torso (-Z), clear of thighs
        asm.add_cube(
            names["body"], f"{prefix}_apron_bib",
            [px - tw * 0.78, y_hip + 0.45 * hs, pz - td - 0.48],
            [px + tw * 0.78, y_hip + 9.40 * hs, pz - td + 0.45],
            material=apron_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["body"], f"{prefix}_apron_skirt",
            [px - tw * 0.84, y_hip - 2.30 * hs, pz - td - 0.68],
            [px + tw * 0.84, y_hip + 1.05 * hs, pz - td - 0.14],
            origin=[px, y_hip + 0.8 * hs, pz - td - 0.2], rotation=[10.0, 0.0, 0.0],
            material=apron_mat, detail="plain",
        )

    # Articulated 3-segment legs (thigh top at y_hip+0.10 gives 0.06v sweet-spot contact with sash trim!)
    if seated:
        for side_key, pant_key, foot_key, sgn in (
            ("lleg", "lpant", "lfoot", -1.0),
            ("rleg", "rpant", "rfoot", 1.0),
        ):
            lx0, lx1 = (px - 3.35 * ws, px - 0.25) if sgn < 0 else (px + 0.25, px + 3.35 * ws)
            cx_l = 0.5 * (lx0 + lx1)
            asm.add_bone(names[side_key], [cx_l, y_hip, pz], parent=root_name, rotation=[0.0, 0.0, 0.0])
            asm.add_cube(
                names[side_key], f"{prefix}_{side_key}_thigh",
                [lx0, y_hip - 1.55, pz - 5.25], [lx1, y_hip + 0.10, pz + 0.45],
                material=pant_mat, detail="plain",
            )
            asm.add_bone(names[pant_key], [cx_l, y_hip - 1.35, pz - 3.95], parent=names[side_key])
            asm.add_cube(
                names[pant_key], f"{prefix}_{pant_key}_shin",
                [lx0 + 0.10, py + 1.65, pz - 5.15], [lx1 - 0.10, y_hip - 0.95, pz - 2.55],
                material=pant_mat, detail="armor_trim",
            )
            asm.add_bone(names[foot_key], [cx_l, py + 1.9, pz - 3.85], parent=names[pant_key])
            asm.add_cube(
                names[foot_key], f"{prefix}_{foot_key}_boot",
                [lx0 - 0.06, py - 0.06, pz - 5.85], [lx1 + 0.06, py + 2.25, pz - 2.40],
                material=boot_mat, detail="plain",
            )
    else:
        y_knee = py + 6.1 * hs
        y_ankle = py + 2.1 * hs
        for side_key, pant_key, foot_key, sgn in (
            ("lleg", "lpant", "lfoot", -1.0),
            ("rleg", "rpant", "rfoot", 1.0),
        ):
            lx0, lx1 = (px - 3.25 * ws, px - 0.28) if sgn < 0 else (px + 0.28, px + 3.25 * ws)
            cx_l = 0.5 * (lx0 + lx1)
            asm.add_bone(names[side_key], [cx_l, y_hip, pz], parent=root_name, rotation=[0.0, 0.0, 0.0])
            asm.add_cube(
                names[side_key], f"{prefix}_{side_key}_thigh",
                [lx0, y_knee - 0.45, pz - 1.56 * ws], [lx1, y_hip + 0.10, pz + 1.56 * ws],
                material=pant_mat, detail="plain",
            )
            asm.add_bone(names[pant_key], [cx_l, y_knee, pz], parent=names[side_key])
            asm.add_cube(
                names[pant_key], f"{prefix}_{pant_key}_shin",
                [lx0 + 0.10, y_ankle - 0.40, pz - 1.44 * ws], [lx1 - 0.10, y_knee + 0.45, pz + 1.44 * ws],
                material=boot_mat, detail="armor_trim",
            )
            asm.add_bone(names[foot_key], [cx_l, y_ankle, pz], parent=names[pant_key])
            asm.add_cube(
                names[foot_key], f"{prefix}_{foot_key}_boot",
                [lx0 - 0.08, py - 0.06, pz - 2.18 * ws], [lx1 + 0.08, y_ankle + 0.45, pz + 1.62 * ws],
                material=boot_mat, detail="plain",
            )

    # Sculpted 7-part head + canonical h_hat swap slot (deep neck plug welded into torso & skull)
    y_neck = y_hip + torso_h
    head_hw = 3.25 * ws
    head_h = 6.9 * hs
    asm.add_bone(names["head"], [px, y_neck, pz], parent=names["body"], rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        names["head"], f"{prefix}_neck_plug",
        [px - 1.55 * ws, y_neck - 0.65, pz - 1.45 * ws], [px + 1.55 * ws, y_neck + 0.85, pz + 1.45 * ws],
        material=skin_mat, detail="plain",
    )
    _add_sculpted_head_parts(
        asm, names["head"], prefix, px, y_neck + 0.18, pz,
        half_w=head_hw, height=head_h, skin_mat=skin_mat,
        brow_mat=hair_hat_mat, eye_glow_mat=accent_glow, trim_mat=trim_mat,
        beard_mat=beard_mat,
    )

    y_hat = y_neck + 0.18 + head_h
    asm.add_bone(names["hat"], [px, y_hat - 0.35, pz], parent=names["head"])
    if hat_style == "wizard":
        asm.add_cube(
            names["hat"], f"{prefix}_hat_brim",
            [px - 5.1 * ws, y_hat - 0.55, pz - 5.1 * ws], [px + 5.1 * ws, y_hat + 0.65, pz + 5.1 * ws],
            material=hair_hat_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_hat_cone1",
            [px - 2.95 * ws, y_hat + 0.25, pz - 2.95 * ws], [px + 2.95 * ws, y_hat + 3.65, pz + 2.95 * ws],
            material=hair_hat_mat, detail="armor_trim",
        )
        asm.add_inflate_trim(
            names["hat"], f"{prefix}_hat_band",
            [px - 2.95 * ws, y_hat + 0.25, pz - 2.95 * ws], [px + 2.95 * ws, y_hat + 3.65, pz + 2.95 * ws],
            inflate=0.20, material=trim_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_hat_tip",
            [px - 1.35 * ws, y_hat + 3.15, pz - 1.15 * ws], [px + 1.35 * ws, y_hat + 6.25, pz + 1.45 * ws],
            origin=[px, y_hat + 3.35, pz + 0.15], rotation=[-8.0, 0.0, 6.0],
            material=trim_mat, detail="plain",
        )
    elif hat_style == "crown":
        asm.add_cube(
            names["hat"], f"{prefix}_crown_band",
            [px - head_hw - 0.32, y_hat - 0.65, pz - head_hw - 0.32],
            [px + head_hw + 0.32, y_hat + 1.15, pz + head_hw + 0.32],
            material=trim_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_crown_crest",
            [px - 1.25, y_hat + 0.65, pz - head_hw - 0.20], [px + 1.25, y_hat + 3.05, pz - head_hw + 1.15],
            material=accent_glow, detail="plain",
        )
    elif hat_style == "shrine":
        asm.add_cube(
            names["hat"], f"{prefix}_hair_bun",
            [px - head_hw - 0.04, y_hat - 0.55, pz - head_hw - 0.04],
            [px + head_hw + 0.04, y_hat + 1.32, pz + head_hw + 0.42],
            material=hair_hat_mat, detail="plain",
        )
        asm.add_cutout_plane(
            names["hat"], f"{prefix}_hair_blossom",
            [px + head_hw + 0.1, y_hat - 0.9, pz - 2.1], [px + head_hw + 3.0, y_hat + 2.0, pz - 2.06],
            plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink", emissive_tip=True,
        )
    elif hat_style == "cap":
        # Distinct sloped artisan cloth cap + short front visor (non-coplanar with brow trim)
        asm.add_cube(
            names["hat"], f"{prefix}_cap_crown",
            [px - head_hw - 0.18, y_hat - 0.55, pz - head_hw - 0.18],
            [px + head_hw + 0.18, y_hat + 1.38, pz + head_hw + 0.48],
            origin=[px, y_hat + 0.2, pz], rotation=[-8.0, 0.0, 0.0],
            material=hair_hat_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_cap_band",
            [px - head_hw + 0.15, y_hat - 0.52, pz - head_hw - 0.72],
            [px + head_hw - 0.15, y_hat + 0.26, pz - head_hw + 0.35],
            material=trim_mat, detail="plain",
        )
    else:
        # Forgemaster bandana + dark hair back + brass smithing goggles on forehead
        asm.add_cube(
            names["hat"], f"{prefix}_bandana",
            [px - head_hw - 0.25, y_hat - 0.65, pz - head_hw - 0.25],
            [px + head_hw + 0.25, y_hat + 1.15, pz + head_hw + 0.35],
            material=hair_hat_mat, detail="armor_trim",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_goggle_l",
            [px - 2.35 * ws, y_hat - 0.45, pz - head_hw - 0.85],
            [px - 0.45 * ws, y_hat + 0.95, pz - head_hw + 0.35],
            material="brass", detail="plain",
        )
        asm.add_cube(
            names["hat"], f"{prefix}_goggle_r",
            [px + 0.45 * ws, y_hat - 0.45, pz - head_hw - 0.85],
            [px + 2.35 * ws, y_hat + 0.95, pz - head_hw + 0.35],
            material="brass", detail="plain",
        )

    # Canonical backpack swap slot (apron_tie keeps MEG R4.2 slot with zero bulky indoor backpack!)
    asm.add_bone(names["back"], [px, y_hip + 6.5 * hs, pz + td], parent=names["body"])
    if back_style == "cloak":
        asm.add_cube(
            names["back"], f"{prefix}_cape",
            [px - 2.65 * ws, y_hip + 2.4 * hs, pz + td - 0.15],
            [px + 2.65 * ws, y_hip + 10.2 * hs, pz + td + 0.85],
            origin=[px, y_hip + 10.2 * hs, pz + td], rotation=[-10.0, 0.0, 0.0],
            material=trim_mat, detail="armor_trim",
        )
    elif back_style == "apron_tie":
        # Sleek flush leather apron waist-tie & tool buckle across lower back (zero indoor backpack!)
        asm.add_cube(
            names["back"], f"{prefix}_apron_tie",
            [px - 2.45 * ws, y_hip + 1.8 * hs, pz + td - 0.35],
            [px + 2.45 * ws, y_hip + 3.6 * hs, pz + td + 0.48],
            material=apron_mat or "leather", detail="armor_trim",
        )
    else:
        asm.add_cube(
            names["back"], f"{prefix}_pack_body",
            [px - 2.45 * ws, y_hip + 3.2 * hs, pz + td - 0.35],
            [px + 2.45 * ws, y_hip + 9.2 * hs, pz + td + 2.45],
            material="leather", detail="armor_trim",
        )
        asm.add_cube(
            names["back"], f"{prefix}_pack_roll",
            [px - 2.75 * ws, y_hip + 8.6 * hs, pz + td - 0.15],
            [px + 2.75 * ws, y_hip + 10.5 * hs, pz + td + 2.15],
            material=trim_mat, detail="plain",
        )

    # Right arm -> forearm -> canonical right_item slot (deeply socketed)
    ax_r = px + tw + 1.25 * ws
    y_sh = y_hip + 9.7 * hs
    y_el = y_hip + 5.0 * hs
    asm.add_bone(names["rarm"], [px + tw + 0.25, y_sh, pz], parent=names["body"], rotation=[0.0, 0.0, 4.0])
    asm.add_cube(
        names["rarm"], f"{prefix}_r_pauldron",
        [px + tw - 0.45, y_sh - 1.35 * hs, pz - 1.55 * ws],
        [px + tw + 2.95 * ws, y_sh + 1.15 * hs, pz + 1.55 * ws],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        names["rarm"], f"{prefix}_r_pauldron_trim",
        [px + tw - 0.45, y_sh - 1.35 * hs, pz - 1.55 * ws],
        [px + tw + 2.95 * ws, y_sh + 1.15 * hs, pz + 1.55 * ws],
        inflate=0.18, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        names["rarm"], f"{prefix}_r_uarm",
        [px + tw + 0.15, y_el - 0.35, pz - 1.38 * ws],
        [px + tw + 2.85 * ws, y_sh - 0.55 * hs, pz + 1.38 * ws],
        material=tunic_mat, detail="plain",
    )
    asm.add_bone(names["rfarm"], [ax_r, y_el, pz], parent=names["rarm"], rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        names["rfarm"], f"{prefix}_r_farm",
        [px + tw + 0.25, y_hip + 0.45 * hs, pz - 1.28 * ws],
        [px + tw + 2.75 * ws, y_el + 0.45, pz + 1.28 * ws],
        material=skin_mat, detail="plain",
    )
    y_hand = y_hip + 1.15 * hs
    asm.add_bone(names["ritem"], [ax_r, y_hand, pz - 1.10 * ws], parent=names["rfarm"])
    if r_item_style == "hammer":
        asm.add_cube(
            names["ritem"], f"{prefix}_hammer_shaft",
            [ax_r - 0.52, y_hand - 0.52, pz - 8.2], [ax_r + 0.52, y_hand + 0.52, pz - 0.55],
            material="oak_wood", detail="plain",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_hammer_head",
            [ax_r - 1.65, y_hand - 1.55, pz - 10.6], [ax_r + 1.65, y_hand + 1.55, pz - 7.45],
            material="dark_steel", detail="armor_trim",
        )
    elif r_item_style == "peen_hammer":
        asm.add_cube(
            names["ritem"], f"{prefix}_peen_shaft",
            [ax_r - 0.42, y_hand - 0.42, pz - 6.6], [ax_r + 0.42, y_hand + 0.42, pz - 0.55],
            material="oak_wood", detail="plain",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_peen_head",
            [ax_r - 1.25, y_hand - 1.05, pz - 8.4], [ax_r + 1.25, y_hand + 1.05, pz - 6.0],
            material="steel", detail="armor_trim",
        )
    elif r_item_style == "kettle":
        asm.add_cube(
            names["ritem"], f"{prefix}_kettle_body",
            [ax_r - 1.35, y_hand - 1.55, pz - 5.4], [ax_r + 1.55, y_hand + 1.45, pz - 1.15],
            material="copper_metal", detail="armor_trim",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_kettle_spout",
            [ax_r - 0.42, y_hand - 0.45, pz - 7.5], [ax_r + 0.42, y_hand + 0.45, pz - 4.6],
            material="royal_gold", detail="plain",
        )
    elif r_item_style == "sword":
        asm.add_cube(
            names["ritem"], f"{prefix}_sword_hilt",
            [ax_r - 0.50, y_hand - 0.52, pz - 4.5], [ax_r + 0.50, y_hand + 0.52, pz - 0.55],
            material="royal_gold", detail="armor_trim",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_sword_guard",
            [ax_r - 1.85, y_hand - 0.82, pz - 5.5], [ax_r + 1.85, y_hand + 0.82, pz - 4.0],
            material="royal_gold", detail="armor_trim",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_sword_blade",
            [ax_r - 0.68, y_hand - 0.42, pz - 14.5], [ax_r + 0.68, y_hand + 0.42, pz - 4.9],
            material="mithril_silver", detail="armor_trim",
        )
    elif r_item_style == "ladle":
        asm.add_cube(
            names["ritem"], f"{prefix}_ladle_rod",
            [ax_r - 0.42, y_hand - 0.45, pz - 8.2], [ax_r + 0.42, y_hand + 0.45, pz - 0.55],
            material="oak_wood", detail="plain",
        )
        asm.add_cube(
            names["ritem"], f"{prefix}_ladle_bowl",
            [ax_r - 1.10, y_hand - 1.05, pz - 10.2], [ax_r + 1.10, y_hand + 0.75, pz - 7.6],
            material="emerald_glow", detail="plain",
        )
    elif r_item_style == "cup":
        asm.add_cube(
            names["ritem"], f"{prefix}_tea_cup",
            [ax_r - 0.85, y_hand - 0.80, pz - 3.4], [ax_r + 0.85, y_hand + 1.00, pz - 0.85],
            material="ivory", detail="plain",
        )
    else:
        asm.add_cube(
            names["ritem"], f"{prefix}_flask_r",
            [ax_r - 0.88, y_hand - 0.85, pz - 3.6], [ax_r + 0.88, y_hand + 1.15, pz - 0.65],
            material=accent_glow, detail="plain",
        )

    # Left arm -> forearm -> canonical left_item slot (deeply socketed)
    ax_l = px - tw - 1.25 * ws
    asm.add_bone(names["larm"], [px - tw - 0.25, y_sh, pz], parent=names["body"], rotation=[0.0, 0.0, -4.0])
    asm.add_cube(
        names["larm"], f"{prefix}_l_pauldron",
        [px - tw - 2.95 * ws, y_sh - 1.35 * hs, pz - 1.55 * ws],
        [px - tw + 0.45, y_sh + 1.15 * hs, pz + 1.55 * ws],
        material=tunic_mat, detail="plain",
    )
    asm.add_inflate_trim(
        names["larm"], f"{prefix}_l_pauldron_trim",
        [px - tw - 2.95 * ws, y_sh - 1.35 * hs, pz - 1.55 * ws],
        [px - tw + 0.45, y_sh + 1.15 * hs, pz + 1.55 * ws],
        inflate=0.18, material=trim_mat, detail="armor_trim",
    )
    asm.add_cube(
        names["larm"], f"{prefix}_l_uarm",
        [px - tw - 2.85 * ws, y_el - 0.35, pz - 1.38 * ws],
        [px - tw - 0.15, y_sh - 0.55 * hs, pz + 1.38 * ws],
        material=tunic_mat, detail="plain",
    )
    asm.add_bone(names["lfarm"], [ax_l, y_el, pz], parent=names["larm"], rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        names["lfarm"], f"{prefix}_l_farm",
        [px - tw - 2.75 * ws, y_hip + 0.45 * hs, pz - 1.28 * ws],
        [px - tw - 0.25, y_el + 0.45, pz + 1.28 * ws],
        material=skin_mat, detail="plain",
    )
    asm.add_bone(names["litem"], [ax_l, y_hand, pz - 1.10 * ws], parent=names["lfarm"])
    if l_item_style == "hot_ingot_tongs":
        # Forged tongs gripping a glowing white-hot molten ingot bar
        asm.add_cube(
            names["litem"], f"{prefix}_tongs",
            [ax_l - 0.58, y_hand - 0.42, pz - 7.4], [ax_l + 0.58, y_hand + 0.42, pz - 0.55],
            material="dark_steel", detail="plain",
        )
        asm.add_cube(
            names["litem"], f"{prefix}_hot_ingot",
            [ax_l - 1.45, y_hand - 0.72, pz - 9.6], [ax_l + 1.45, y_hand + 0.72, pz - 6.8],
            material="molten_ingot", detail="plain",
        )
    elif l_item_style == "tongs":
        asm.add_cube(
            names["litem"], f"{prefix}_tongs",
            [ax_l - 0.58, y_hand - 0.42, pz - 7.2], [ax_l + 0.58, y_hand + 0.42, pz - 0.55],
            material="steel", detail="plain",
        )
    elif l_item_style == "tome":
        asm.add_cube(
            names["litem"], f"{prefix}_tome_cover",
            [ax_l - 1.85, y_hand - 0.82, pz - 5.2], [ax_l + 0.95, y_hand + 0.82, pz - 0.85],
            material="celestial_indigo", detail="book_page",
        )
    elif l_item_style == "orb":
        asm.add_cube(
            names["litem"], f"{prefix}_arcane_orb",
            [ax_l - 1.05, y_hand - 0.95, pz - 3.6], [ax_l + 1.05, y_hand + 1.15, pz - 0.65],
            material=accent_glow, detail="plain",
        )
    else:
        asm.add_cube(
            names["litem"], f"{prefix}_tray_cup",
            [ax_l - 1.55, y_hand - 0.52, pz - 4.8], [ax_l + 1.55, y_hand + 0.45, pz - 0.65],
            material="dark_oak", detail="plain",
        )
    return names


def _base_scene_actor_tracks(
    actor_names: Mapping[str, str],
    length: float = 3.2,
    phase: float = 0.0,
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    """Generate living asymmetric anticipation-snap-settle tracks with phase lag."""
    t_a = round(length * 0.18, 3)
    t_b = round(length * 0.36, 3)
    t_c = round(length * 0.64, 3)
    t_d = round(length * 0.84, 3)
    s = 1.0 if phase == 0.0 else -1.0
    return {
        actor_names["body"]: [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", t_a, (-0.15 * s, 0.12, 0.08), "catmullrom"),
            ("position", t_b, (0.45 * s, 0.42, 0.22), "catmullrom"),
            ("position", t_c, (0.15 * s, 0.18, -0.10), "catmullrom"),
            ("position", t_d, (-0.20 * s, 0.06, 0.05), "catmullrom"),
            ("position", length, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (1.0, -3.0 * s, 0.0), "catmullrom"),
            ("rotation", t_a, (-2.0, -7.0 * s, -1.5 * s), "catmullrom"),
            ("rotation", t_b, (8.0, 6.0 * s, 2.0 * s), "catmullrom"),
            ("rotation", t_c, (3.0, 2.0 * s, 0.5 * s), "catmullrom"),
            ("rotation", t_d, (0.0, -4.0 * s, -0.5 * s), "catmullrom"),
            ("rotation", length, (1.0, -3.0 * s, 0.0), "catmullrom"),
        ],
        actor_names["head"]: [
            ("rotation", 0.0, (2.0, -5.0 * s, 0.0), "catmullrom"),
            ("rotation", t_a + 0.12, (-3.0, -10.0 * s, -2.0 * s), "catmullrom"),
            ("rotation", t_b + 0.16, (10.0, 9.0 * s, 3.0 * s), "catmullrom"),
            ("rotation", t_c + 0.14, (4.0, 3.0 * s, 0.0), "catmullrom"),
            ("rotation", length, (2.0, -5.0 * s, 0.0), "catmullrom"),
        ],
        actor_names["hat"]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.28, (4.0, 3.0 * s, 2.0 * s), "catmullrom"),
            ("rotation", t_d, (-2.0, -2.0 * s, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        actor_names["back"]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.15, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_c + 0.15, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        actor_names["rarm"]: [
            ("rotation", 0.0, (-16.0, 4.0, 8.0), "catmullrom"),
            ("rotation", t_a, (-8.0, 6.0, 10.0), "catmullrom"),
            ("rotation", t_b, (-42.0, 8.0, 14.0), "catmullrom"),
            ("rotation", t_c, (-24.0, 5.0, 10.0), "catmullrom"),
            ("rotation", t_d, (-18.0, 4.0, 8.0), "catmullrom"),
            ("rotation", length, (-16.0, 4.0, 8.0), "catmullrom"),
        ],
        actor_names["rfarm"]: [
            ("rotation", 0.0, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_a + 0.12, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.16, (-34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_c + 0.14, (-18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (-14.0, 0.0, 0.0), "catmullrom"),
        ],
        actor_names["ritem"]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.26, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_c + 0.24, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        actor_names["larm"]: [
            ("rotation", 0.0, (-14.0, -4.0, -8.0), "catmullrom"),
            ("rotation", t_a, (-20.0, -6.0, -10.0), "catmullrom"),
            ("rotation", t_b, (-32.0, -8.0, -14.0), "catmullrom"),
            ("rotation", t_c, (-18.0, -5.0, -9.0), "catmullrom"),
            ("rotation", length, (-14.0, -4.0, -8.0), "catmullrom"),
        ],
        actor_names["lfarm"]: [
            ("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.16, (-26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_c + 0.16, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (-12.0, 0.0, 0.0), "catmullrom"),
        ],
        actor_names["litem"]: [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", t_b + 0.26, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", length, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }


def build_emberforge_blacksmith_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """7. Front-facing glowing hearth forge + foreground anvil + weapon rack + bearded master smith & shorter apprentice."""
    asm = _new_assembler(
        "emberforge_blacksmith_scene",
        theme="volcanic_obsidian",
        accent_material="royal_gold",
        gem_material="fire_mid",
        palette_override=palette_override,
    )
    asm._sparkle_glint_rgb = (255, 208, 120)

    asm.add_bone("hitbox", [0.0, 26.0, 0.0], parent=None)
    asm.add_cube("hitbox", "scene_hitbox", [-22.0, 0.0, -22.0], [22.0, 38.0, 22.0], is_hitbox=True)
    asm.add_bone("p_seat_stool", [-15.0, 6.0, -9.0], parent=None)
    asm.add_bone("b_anvil_hitbox", [0.0, 8.0, -7.2], parent=None)
    asm.add_bone("b_bellows_hitbox", [-14.5, 8.0, 7.5], parent=None)

    # Watertight terracotta-stone hearth floor tiles (4 distinct non-coplanar quads -> 0 z-fights)
    asm.add_bone("forge_stage", [0.0, 0.0, 0.0], parent=None)
    asm.add_bone("forge_floor", [0.0, 0.0, 0.0], parent="forge_stage")
    _add_welded_floor_quads(
        asm, "forge_floor", "hearth_tile", 21.8, 16.2, 1.55,
        mat_a="forge_stone", mat_b="forge_brick", detail="plain",
    )

    # Glowing brick-and-copper forge furnace parented on forge_floor (+Z, wide hearth facing -Z camera!)
    asm.add_bone("forge_furnace", [0.0, 1.5, 11.8], parent="forge_floor")
    asm.add_cube("forge_furnace", "furnace_base_l", [-11.4, 1.15, 8.2], [0.45, 11.4, 15.8], material="forge_brick", detail="armor_trim")
    asm.add_cube("forge_furnace", "furnace_base_r", [-0.45, 1.25, 8.32], [11.4, 11.3, 15.68], material="forge_brick", detail="armor_trim")
    asm.add_cube("forge_furnace", "furnace_col_l", [-11.2, 10.8, 8.4], [-7.4, 20.6, 15.0], material="solar_bronze", detail="armor_trim")
    asm.add_cube("forge_furnace", "furnace_col_r", [7.4, 10.8, 8.4], [11.2, 20.6, 15.0], material="solar_bronze", detail="armor_trim")
    asm.add_cube("forge_furnace", "furnace_backwall", [-8.0, 11.0, 13.0], [8.0, 20.3, 15.6], material="forge_brick", detail="plain")
    asm.add_cube("forge_furnace", "furnace_hood", [-10.2, 20.0, 7.9], [10.2, 26.8, 15.3], material="copper_metal", detail="armor_trim")
    asm.add_cube("forge_furnace", "furnace_chimney", [-5.2, 26.2, 9.2], [5.2, 34.8, 14.7], material="forge_stone", detail="plain")
    asm.add_cube("forge_furnace", "ember_bed", [-7.6, 10.9, 8.5], [7.6, 14.2, 13.4], material="magma_glow", detail="plain")
    asm.add_cutout_plane(
        "forge_furnace", "hearth_plume_a", [-6.2, 13.8, 10.4], [6.2, 20.2, 10.44],
        plane_axis="z", profile="vortex_flame_plume", material="fire_mid", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "forge_furnace", "hearth_plume_b", [-4.4, 14.2, 9.5], [4.4, 19.6, 9.54],
        plane_axis="z", profile="vortex_flame_plume", material="gold_glow", emissive_tip=True,
    )

    # Heavy obsidian anvil parented on forge_floor in FOREGROUND (0, 1.4, -7.2) with molten golden sunblade
    asm.add_bone("forge_anvil", [0.0, 1.5, -7.2], parent="forge_floor")
    asm.add_cube("forge_anvil", "anvil_foot", [-4.6, 1.15, -10.6], [4.6, 4.4, -3.8], material="obsidian", detail="armor_trim")
    asm.add_cube("forge_anvil", "anvil_waist", [-2.8, 3.8, -9.6], [2.8, 7.9, -4.8], material="dark_steel", detail="plain")
    asm.add_cube("forge_anvil", "anvil_top", [-6.2, 7.3, -10.2], [6.2, 10.9, -4.2], material="obsidian", detail="armor_trim")
    asm.add_cube("forge_anvil", "anvil_horn", [-9.8, 8.2, -9.1], [-5.4, 10.3, -5.3], origin=[-6.2, 9.2, -7.2], rotation=[0.0, 0.0, 8.0], material="steel", detail="plain")
    asm.add_cube("forge_anvil", "sunblade_blank", [-4.8, 10.5, -8.0], [5.2, 11.7, -6.3], material="fire_mid", detail="plain")
    asm.add_cube("forge_anvil", "sunblade_guard", [4.8, 10.4, -8.8], [5.7, 11.9, -5.5], material="royal_gold", detail="armor_trim")

    # Transient hammer impact sparks centered over anvil (hidden at scale 0 in idle_scene)
    _add_transient_vfx_burst(asm, "forge_stage", 14.5, 2.8, "gold_glow", cx=0.0, cz=-7.2)

    # Animated bellows on LEFT-BACK (-X, +Z) anchored at floor y=1.50 so Y-scale keeps stand planted (0 dyn gap!)
    asm.add_bone("seg_bellows_chain", [-15.2, 1.50, 7.4], parent="forge_floor")
    asm.add_cube("seg_bellows_chain", "bellows_stand", [-18.0, 1.15, 4.8], [-12.6, 7.4, 9.8], material="oak_wood", detail="plain")
    asm.add_cube("seg_bellows_chain", "bellows_bag", [-17.5, 6.8, 5.2], [-12.9, 11.2, 9.4], origin=[-13.2, 7.6, 7.3], rotation=[0.0, 0.0, -14.0], material="forge_cloth", detail="armor_trim")
    asm.add_cube("seg_bellows_chain", "bellows_handle", [-20.0, 9.8, 6.8], [-16.9, 10.8, 7.8], material="royal_gold", detail="plain")

    # Weapon rack on RIGHT flank (+X) parented on forge_floor
    asm.add_bone("weapon_rack", [17.0, 1.5, -1.5], parent="forge_floor")
    asm.add_cube("weapon_rack", "rack_base", [15.8, 1.15, -8.2], [18.6, 2.35, 5.2], material="dark_oak", detail="plain")
    asm.add_cube("weapon_rack", "rack_post_l", [16.4, 1.9, -7.8], [17.8, 15.6, -6.4], material="tavern_cedar", detail="plain")
    asm.add_cube("weapon_rack", "rack_post_r", [16.4, 1.9, 3.4], [17.8, 15.6, 4.8], material="tavern_cedar", detail="plain")
    asm.add_cube("weapon_rack", "rack_bar", [16.5, 11.0, -7.0], [17.7, 12.2, 4.0], material="oak_wood", detail="plain")
    asm.add_cube("weapon_rack", "rack_blade_1", [15.7, 4.2, -4.6], [16.8, 16.4, -3.0], origin=[16.2, 10.3, -3.8], rotation=[8.0, 0.0, 0.0], material="steel", detail="armor_trim")
    asm.add_cube("weapon_rack", "rack_blade_2", [15.7, 4.2, 0.0], [16.8, 15.8, 1.6], origin=[16.2, 10.0, 0.8], rotation=[-8.0, 0.0, 0.0], material="royal_gold", detail="armor_trim")

    # Primary Actor (player): Master Blacksmith framing right side of glowing hearth on SE tile (y_top=1.55)
    p1 = _add_scene_actor(
        asm, "player", (7.4, 1.55, 1.8), yaw_deg=32.0, prefix="smith",
        canonical_slots=True, tunic_mat="forge_cloth", pant_mat="solar_bronze",
        boot_mat="obsidian", hair_hat_mat="smith_hair", trim_mat="royal_gold",
        hat_style="goggles", back_style="apron_tie", r_item_style="hammer",
        l_item_style="tongs", accent_glow="fire_mid",
        height_scale=1.0, beard_mat="smith_hair", apron_mat="forge_brick",
    )
    # Second Actor (player2): Shorter Differentiated Apprentice framing left side of glowing hearth on SW tile (y_top=1.51)
    p2 = _add_scene_actor(
        asm, "player2", (-9.8, 1.51, 1.8), yaw_deg=-32.0, prefix="apprentice",
        canonical_slots=False, tunic_mat="apprentice_shirt", pant_mat="tavern_cedar",
        boot_mat="obsidian", hair_hat_mat="apprentice_hair", trim_mat="copper_metal",
        hat_style="cap", back_style="apron_tie", r_item_style="peen_hammer",
        l_item_style="hot_ingot_tongs", accent_glow="gold_glow",
        height_scale=0.84, apron_mat="leather_apron",
    )

    idle_t = _base_scene_actor_tracks(p1, 3.2, 0.0)
    idle_t.update(_base_scene_actor_tracks(p2, 3.2, 1.0))
    idle_t["seg_bellows_chain"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 1.6, (1.0, 0.85, 1.0), "catmullrom"),
        ("scale", 3.2, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    idle_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 3.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("idle_scene", "loop", 3.2, idle_t, snapping=20)

    act_t = _base_scene_actor_tracks(p1, 2.8, 0.0)
    act_t.update(_base_scene_actor_tracks(p2, 2.8, 1.0))
    # Master Smith heavy rhythmic hammer strikes at t=1.05s and t=2.15s
    act_t["body"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 0.65, (0.0, 0.8, 0.4), "catmullrom"),
        ("position", 1.05, (0.0, -0.35, -0.7), "catmullrom"),
        ("position", 1.75, (0.0, 0.75, 0.4), "catmullrom"),
        ("position", 2.15, (0.0, -0.35, -0.7), "catmullrom"),
        ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (2.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.65, (-12.0, -10.0, 0.0), "catmullrom"),
        ("rotation", 1.05, (16.0, 8.0, 0.0), "catmullrom"),
        ("rotation", 1.75, (-10.0, -8.0, 0.0), "catmullrom"),
        ("rotation", 2.15, (15.0, 8.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (2.0, 0.0, 0.0), "catmullrom"),
    ]
    act_t["right_arm"] = [
        ("rotation", 0.0, (-22.0, 6.0, 10.0), "catmullrom"),
        ("rotation", 0.65, (-92.0, 14.0, 18.0), "catmullrom"),
        ("rotation", 1.05, (-18.0, 8.0, 10.0), "catmullrom"),
        ("rotation", 1.75, (-88.0, 14.0, 18.0), "catmullrom"),
        ("rotation", 2.15, (-18.0, 8.0, 10.0), "catmullrom"),
        ("rotation", 2.8, (-22.0, 6.0, 10.0), "catmullrom"),
    ]
    act_t["right_forearm"] = [
        ("rotation", 0.0, (-14.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.80, (-26.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.20, (-10.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.90, (-24.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 2.30, (-10.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (-14.0, 0.0, 0.0), "catmullrom"),
    ]
    # Apprentice counter-rhythm peening strike at t=0.55s and t=1.65s while presenting glowing ingot
    act_t[p2["rarm"]] = [
        ("rotation", 0.0, (-74.0, -6.0, 12.0), "catmullrom"),
        ("rotation", 0.55, (-16.0, 6.0, 8.0), "catmullrom"),
        ("rotation", 1.15, (-80.0, -8.0, 14.0), "catmullrom"),
        ("rotation", 1.65, (-18.0, 6.0, 8.0), "catmullrom"),
        ("rotation", 2.30, (-78.0, -6.0, 12.0), "catmullrom"),
        ("rotation", 2.8, (-74.0, -6.0, 12.0), "catmullrom"),
    ]
    act_t[p2["larm"]] = [
        ("rotation", 0.0, (-34.0, -10.0, -10.0), "catmullrom"),
        ("rotation", 0.90, (-48.0, -14.0, -12.0), "catmullrom"),
        ("rotation", 1.65, (-30.0, -8.0, -8.0), "catmullrom"),
        ("rotation", 2.8, (-34.0, -10.0, -10.0), "catmullrom"),
    ]
    act_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 1.05, (1.30, 1.30, 1.30), "step"),
        ("scale", 1.45, (0.0, 0.0, 0.0), "step"),
        ("scale", 2.15, (1.25, 1.25, 1.25), "step"),
        ("scale", 2.55, (0.0, 0.0, 0.0), "step"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.8, (0.0, 180.0, 0.0), "linear"),
    ]
    act_t["seg_bellows_chain"] = [
        ("scale", 0.0, (1.0, 1.05, 1.0), "catmullrom"),
        ("scale", 0.90, (1.0, 0.72, 1.0), "catmullrom"),
        ("scale", 1.80, (1.0, 1.08, 1.0), "catmullrom"),
        ("scale", 2.8, (1.0, 1.05, 1.0), "catmullrom"),
    ]
    asm.add_animation("action_beat", "loop", 2.8, act_t, snapping=20)
    asm.add_animation("interact_emote", "once", 2.0, _base_scene_actor_tracks(p1, 2.0, 0.0), snapping=20)
    return asm


def build_sakura_lantern_tavern_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """8. Cedar lantern bar counter + noren banners + copper tea kettle + chibi spirit cat + innkeeper & traveler."""
    asm = _new_assembler(
        "sakura_lantern_tavern_scene",
        theme="sakura_shrine",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
    )

    asm.add_bone("hitbox", [0.0, 26.0, 0.0], parent=None)
    asm.add_cube("hitbox", "scene_hitbox", [-22.0, 0.0, -22.0], [22.0, 42.0, 22.0], is_hitbox=True)
    asm.add_bone("p_seat1", [10.6, 7.5, -13.0], parent=None)
    asm.add_bone("p_seat2", [2.4, 7.5, -13.0], parent=None)
    asm.add_bone("b_mug_hitbox", [-2.8, 12.0, -1.8], parent=None)
    asm.add_bone("b_counter_hitbox", [0.0, 10.0, -0.8], parent=None)

    asm.add_bone("tavern_stage", [0.0, 0.0, 0.0], parent=None)
    asm.add_bone("tavern_deck", [0.0, 0.0, 0.0], parent="tavern_stage")
    _add_welded_floor_quads(
        asm, "tavern_deck", "deck_planks", 21.8, 15.8, 1.55,
        mat_a="tavern_cedar", mat_b="tavern_cedar", detail="plain",
    )

    # Bar counter & elevated carved roof eaves rotated 180 deg around Y to face -Z front-3/4 camera
    asm.add_bone("tavern_counter", [0.0, 1.5, -0.8], parent="tavern_deck")
    asm.add_cube("tavern_counter", "counter_base_l", [-18.0, 1.15, -4.2], [0.42, 11.2, 2.5], material="dark_oak", detail="armor_trim")
    asm.add_cube("tavern_counter", "counter_base_r", [-0.42, 1.25, -4.08], [18.0, 11.1, 2.38], material="dark_oak", detail="armor_trim")
    asm.add_cube("tavern_counter", "counter_top_l", [-19.0, 10.7, -5.0], [0.58, 12.8, 3.2], material="cherry_wood", detail="armor_trim")
    asm.add_cube("tavern_counter", "counter_top_r", [-0.58, 10.82, -4.88], [19.0, 12.68, 3.08], material="cherry_wood", detail="armor_trim")
    asm.add_cube("tavern_counter", "pillar_l", [-18.2, 12.2, -0.2], [-15.8, 38.0, 2.2], material="dark_oak", detail="plain")
    asm.add_cube("tavern_counter", "pillar_r", [15.8, 12.2, -0.2], [18.2, 38.0, 2.2], material="dark_oak", detail="plain")
    asm.add_cube("tavern_counter", "eave_rafter", [-20.5, 37.3, -2.2], [20.5, 40.2, 3.6], material="tavern_cedar", detail="armor_trim")
    asm.add_cube("tavern_counter", "eave_ridge", [-21.2, 39.8, -1.6], [21.2, 41.8, 3.0], material="shrine_vermilion", detail="armor_trim")

    # Swaying crimson noren banners + warm lanterns hung cleanly along front -Z eave above chef's head
    asm.add_bone("seg_lantern_cord", [0.0, 37.3, -1.2], parent="tavern_counter")
    for b_idx, bx in enumerate((-10.5, -3.5, 3.5, 10.5)):
        asm.add_cube(
            "seg_lantern_cord", f"noren_cloth_{b_idx}",
            [bx - 2.6, 32.4, -1.5], [bx + 2.6, 37.32, -0.8],
            origin=[bx, 37.30, -1.1], rotation=[-6.0, 0.0, 0.0],
            material="shrine_vermilion", detail="armor_trim",
        )
    for l_idx, lx in enumerate((-17.0, 17.0)):
        asm.add_cube("seg_lantern_cord", f"lantern_cap_t_{l_idx}", [lx - 1.4, 35.8, -3.8], [lx + 1.4, 37.35, -1.0], material="lacquer_black", detail="plain")
        asm.add_cube("seg_lantern_cord", f"lantern_paper_{l_idx}", [lx - 1.8, 31.4, -4.2], [lx + 1.8, 36.1, -0.6], material="gold_glow", detail="plain")
        asm.add_cube("seg_lantern_cord", f"lantern_cap_b_{l_idx}", [lx - 1.4, 30.4, -3.8], [lx + 1.4, 31.7, -1.0], material="lacquer_black", detail="plain")
    for s_idx, sx in enumerate((-12.4, -6.2, 0.0, 6.2, 12.4)):
        asm.add_cutout_plane(
            "seg_lantern_cord", f"eave_sakura_sprig_{s_idx}",
            [sx - 2.3, 35.8, -2.54], [sx + 2.3, 40.0, -2.50],
            plane_axis="z", profile="sakura_blossom_sprig",
            material="sakura_pink" if s_idx % 2 == 0 else "sakura_petal",
            emissive_tip=(s_idx == 2),
        )

    # Steaming tea service + lacquered ramen & sushi bowls centered cleanly on counter facing camera
    asm.add_bone("tea_service", [-2.8, 12.7, -2.0], parent="tavern_counter")
    asm.add_cube("tea_service", "counter_cup", [-3.9, 12.4, -3.1], [-1.7, 15.2, -0.9], material="ivory", detail="plain")
    asm.add_cube("tea_service", "tea_glow_surface", [-3.5, 14.9, -2.7], [-2.1, 15.6, -1.3], material="gold_glow", detail="plain")
    asm.add_cutout_plane(
        "tea_service", "tea_steam_plume", [-4.0, 15.5, -2.04], [-1.6, 19.8, -2.00],
        plane_axis="z", profile="vortex_flame_plume", material="sakura_pink", emissive_tip=True,
    )
    asm.add_cube("tea_service", "ramen_bowl_base", [1.4, 12.4, -3.6], [5.4, 14.5, 0.2], material="lacquer_black", detail="armor_trim")
    asm.add_cube("tea_service", "ramen_broth_top", [1.9, 14.2, -3.1], [4.9, 14.9, -0.3], material="gold_glow", detail="plain")
    asm.add_cube("tea_service", "sushi_plate", [-9.0, 12.4, -3.4], [-5.4, 13.3, -0.6], material="dark_oak", detail="plain")
    asm.add_cube("tea_service", "sushi_roll_a", [-8.4, 13.1, -2.7], [-7.2, 14.3, -1.3], material="ivory", detail="plain")
    asm.add_cube("tea_service", "sushi_roll_b", [-6.8, 13.1, -2.7], [-5.8, 14.3, -1.3], material="shrine_vermilion", detail="plain")

    # Perched chibi spirit cat sitting cleanly atop viewer-left end of bar counter facing -Z camera
    asm.add_bone("spirit_cat", [11.5, 12.8, -1.2], parent="tavern_counter")
    asm.add_cube("spirit_cat", "cat_body", [9.7, 12.74, -2.8], [13.3, 16.6, 0.4], material="cat_cream", detail="plain")
    asm.add_cube("spirit_cat", "cat_head", [9.5, 16.0, -3.0], [13.5, 20.2, 0.2], material="cat_cream", detail="fox_face")
    asm.add_cube("spirit_cat", "cat_ear_l", [9.6, 19.7, -1.6], [11.0, 22.0, -0.2], origin=[10.3, 20.0, -0.9], rotation=[0.0, 0.0, -14.0], material="shrine_vermilion", detail="plain")
    asm.add_cube("spirit_cat", "cat_ear_r", [12.0, 19.7, -1.6], [13.4, 22.0, -0.2], origin=[12.7, 20.0, -0.9], rotation=[0.0, 0.0, 14.0], material="shrine_vermilion", detail="plain")
    asm.add_cube("spirit_cat", "cat_tail", [10.8, 14.0, 0.2], [12.2, 19.0, 1.8], origin=[11.5, 14.2, 0.8], rotation=[24.0, 0.0, 0.0], material="cat_cream", detail="plain")

    # Traveler's bar stool offset cleanly to viewer-left front flank so counter & chef stay 100% unobstructed
    asm.add_bone("bar_stool", [10.6, 1.47, -13.0], parent="tavern_deck")
    asm.add_cube("bar_stool", "stool_seat", [7.0, 6.2, -16.0], [14.2, 7.6, -11.8], material="cherry_wood", detail="plain")
    asm.add_cube("bar_stool", "stool_leg", [9.5, 1.15, -14.8], [11.7, 6.6, -12.6], material="dark_oak", detail="plain")
    _add_transient_vfx_burst(asm, "tavern_stage", 18.0, 5.2, "gold_glow")

    p1 = _add_scene_actor(
        asm, "player", (2.4, 1.55, 8.8), yaw_deg=0.0, prefix="innkeeper",
        canonical_slots=True, tunic_mat="shrine_vermilion", pant_mat="snow_fur",
        boot_mat="dark_oak", hair_hat_mat="lacquer_black", trim_mat="royal_gold",
        hat_style="shrine", back_style="apron_tie", r_item_style="kettle",
        l_item_style="tray", accent_glow="gold_glow", apron_mat="snow_fur",
    )
    p2 = _add_scene_actor(
        asm, "player2", (10.6, 1.47, -13.0), yaw_deg=162.0, prefix="traveler",
        canonical_slots=False, tunic_mat="celestial_navy", pant_mat="leather",
        boot_mat="dark_oak", hair_hat_mat="oak_wood", trim_mat="royal_gold",
        hat_style="cap", back_style="apron_tie", r_item_style="cup",
        l_item_style="tome", accent_glow="cyan_glow", seated=True,
        height_scale=0.94,
    )

    idle_t = _base_scene_actor_tracks(p1, 3.2, 0.0)
    idle_t.update(_base_scene_actor_tracks(p2, 3.2, 1.0))
    idle_t["seg_lantern_cord"] = [
        ("rotation", 0.0, (-4.0, 0.0, -3.0), "catmullrom"),
        ("rotation", 1.6, (5.0, 0.0, 3.0), "catmullrom"),
        ("rotation", 3.2, (-4.0, 0.0, -3.0), "catmullrom"),
    ]
    idle_t["spirit_cat"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.6, (0.0, 0.8, 0.0), "catmullrom"),
        ("position", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, -8.0, 0.0), "catmullrom"),
        ("rotation", 1.6, (0.0, 10.0, 0.0), "catmullrom"),
        ("rotation", 3.2, (0.0, -8.0, 0.0), "catmullrom"),
    ]
    idle_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 3.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("idle_scene", "loop", 3.2, idle_t, snapping=20)

    act_t = _base_scene_actor_tracks(p1, 2.8, 0.0)
    act_t.update(_base_scene_actor_tracks(p2, 2.8, 1.0))
    act_t["body"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.2, (0.0, 0.4, -0.8), "catmullrom"),
        ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.2, (14.0, 6.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    act_t["right_arm"] = [
        ("rotation", 0.0, (-22.0, 0.0, 6.0), "catmullrom"),
        ("rotation", 0.9, (-68.0, 0.0, 12.0), "catmullrom"),
        ("rotation", 1.8, (-74.0, 0.0, 16.0), "catmullrom"),
        ("rotation", 2.8, (-22.0, 0.0, 6.0), "catmullrom"),
    ]
    act_t["right_item"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.2, (38.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    act_t["traveler_right_arm"] = [
        ("rotation", 0.0, (-20.0, 0.0, 6.0), "catmullrom"),
        ("rotation", 1.4, (-62.0, -8.0, 10.0), "catmullrom"),
        ("rotation", 2.8, (-20.0, 0.0, 6.0), "catmullrom"),
    ]
    act_t["seg_lantern_cord"] = [
        ("rotation", 0.0, (-5.0, 0.0, -4.0), "catmullrom"),
        ("rotation", 1.4, (6.0, 0.0, 4.0), "catmullrom"),
        ("rotation", 2.8, (-5.0, 0.0, -4.0), "catmullrom"),
    ]
    act_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 1.2, (1.15, 1.15, 1.15), "step"),
        ("scale", 2.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("action_beat", "loop", 2.8, act_t, snapping=20)
    asm.add_animation("interact_emote", "once", 2.0, _base_scene_actor_tracks(p1, 2.0, 0.0), snapping=20)
    return asm


def build_celestial_class_select_podium_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """9. R5-inspired octagonal obsidian-and-gold dais + twin runic monoliths + astrolabe crown + Hero + holo-cards."""
    asm = _new_assembler(
        "celestial_class_select_podium_scene",
        theme="celestial_gold",
        accent_material="royal_gold",
        gem_material="star_berry",
        palette_override=palette_override,
    )

    asm.add_bone("hitbox", [0.0, 28.0, 0.0], parent=None)
    asm.add_cube("hitbox", "scene_hitbox", [-24.0, 0.0, -24.0], [24.0, 50.0, 24.0], is_hitbox=True)
    asm.add_bone("p_seat_podium", [0.0, 5.2, 0.0], parent=None)
    asm.add_bone("b_portal_arch", [0.0, 16.0, 14.0], parent=None)
    asm.add_bone("b_astrolabe_core", [0.0, 41.0, 0.0], parent=None)
    asm.add_bone("seg_portal_chain", [0.0, 4.0, 15.0], parent=None)

    asm.add_bone("podium_stage", [0.0, 0.0, 0.0], parent=None)

    # Tiered octagonal obsidian-and-gold celestial dais (watertight non-coplanar tiers)
    asm.add_bone("podium_dais", [0.0, 0.0, 0.0], parent="podium_stage")
    _add_ring_segments(
        asm, "podium_dais", "dais_outer_oct",
        radius=18.2, y_bot=0.0, y_top=2.12, thickness=3.8, segments=10,
        material="obsidian", detail="armor_trim", seg_gap_scale=1.26, y_stagger=0.14,
    )
    _add_welded_floor_quads(
        asm, "podium_dais", "dais_core_t1", 16.6, 16.6, 2.55,
        mat_a="celestial_navy", mat_b="celestial_navy", detail="plain", y_base=0.28,
    )
    asm.add_cube("podium_dais", "dais_core_t2", [-8.2, 2.1, -8.2], [8.2, 4.75, 8.2], material="obsidian", detail="armor_trim")
    _add_ring_segments(
        asm, "podium_dais", "dais_gilt_inlay",
        radius=12.4, y_bot=2.25, y_top=3.30, thickness=1.1, segments=10,
        material="royal_gold", detail="armor_trim",
    )

    # Twin carved celestial runic monoliths parented directly on podium_dais
    asm.add_bone("runic_monoliths", [0.0, 14.0, -5.0], parent="podium_dais")
    for side, sx in (("left", -16.8), ("right", 16.8)):
        asm.add_cube("runic_monoliths", f"monolith_base_{side}", [sx - 2.4, 2.0, -8.4], [sx + 2.4, 7.2, -3.6], material="obsidian", detail="armor_trim")
        asm.add_cube("runic_monoliths", f"monolith_shaft_lo_{side}", [sx - 1.8, 6.6, -7.8], [sx + 1.8, 16.2, -4.2], material="celestial_navy", detail="armor_trim")
        asm.add_cube("runic_monoliths", f"monolith_band_core_{side}", [sx - 1.9, 15.6, -7.9], [sx + 1.9, 19.6, -4.1], material="obsidian", detail="plain")
        asm.add_inflate_trim("runic_monoliths", f"monolith_gilt_{side}", [sx - 1.9, 15.6, -7.9], [sx + 1.9, 19.6, -4.1], inflate=0.26, material="royal_gold", detail="armor_trim")
        asm.add_cube("runic_monoliths", f"monolith_shaft_hi_{side}", [sx - 1.75, 19.0, -7.75], [sx + 1.75, 29.4, -4.25], material="celestial_navy", detail="armor_trim")
        asm.add_cube(
            "runic_monoliths", f"monolith_brazier_{side}",
            [sx - 1.4, 28.8, -7.4], [sx + 1.4, 32.6, -4.6],
            origin=[sx, 30.7, -6.0], rotation=[22.5, 45.0, 22.5],
            material="star_berry", detail="plain",
        )

    # Rotating gilded overhead astrolabe (elevated cleanly above raised class hover cards)
    asm.add_bone("astrolabe_hover_crown", [0.0, 46.0, 0.0], parent="podium_stage")
    asm.add_bone("seg_astrolabe_ring", [0.0, 46.0, 0.0], parent="astrolabe_hover_crown")
    _add_ring_segments(
        asm, "astrolabe_hover_crown", "astrolabe_outer",
        radius=14.0, y_bot=45.1, y_top=46.7, thickness=1.1, segments=12,
        material="royal_gold", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "astrolabe_hover_crown", "astrolabe_inner",
        radius=9.4, y_bot=47.1, y_top=48.3, thickness=0.9, segments=10,
        material="star_berry", detail="plain",
    )

    # 3 floating glowing class-emblem holo-cards elevated cleanly above hero's crown
    asm.add_bone("class_hover_cards", [0.0, 37.0, 0.0], parent="podium_stage")
    for cname, ang, card_mat, glyph_mat in (
        ("sword", 20.0, "crimson_cloth", "fire_mid"),
        ("staff", 160.0, "celestial_indigo", "star_berry"),
        ("bow", 90.0, "jade_scale", "emerald_glow"),
    ):
        rad = math.radians(ang)
        cx = 12.2 * math.cos(rad)
        cz = 12.2 * math.sin(rad)
        asm.add_cube(
            "class_hover_cards", f"holo_frame_{cname}",
            [cx - 2.3, 35.6, cz - 0.5], [cx + 2.3, 41.4, cz + 0.5],
            origin=[cx, 38.5, cz], rotation=[0.0, -ang + 90.0, 0.0],
            material=card_mat, detail="armor_trim",
        )
        asm.add_cutout_plane(
            "class_hover_cards", f"holo_emblem_{cname}",
            [cx - 1.6, 36.4, cz - 0.85], [cx + 1.6, 40.6, cz - 0.81],
            plane_axis="z", profile="star_glint", material=glyph_mat,
            origin=[cx, 38.5, cz], rotation=[0.0, -ang + 90.0, 0.0],
            emissive_tip=True,
        )
    _add_transient_vfx_burst(asm, "podium_stage", 40.5, 8.0, "star_berry")

    # Primary Actor (player): Hero Champion standing proud at center of tiered dais
    p1 = _add_scene_actor(
        asm, "player", (0.0, 4.75, 0.0), yaw_deg=0.0, prefix="champion",
        canonical_slots=True, tunic_mat="celestial_indigo", pant_mat="abyssal_plate",
        boot_mat="royal_gold", hair_hat_mat="celestial_navy", trim_mat="royal_gold",
        hat_style="crown", back_style="cloak", r_item_style="sword",
        l_item_style="orb", accent_glow="star_berry",
    )
    # Second Actor (player2): Council Herald standing on open SE dais flank clear of both pillars & hero sword
    p2 = _add_scene_actor(
        asm, "player2", (14.2, 2.55, 8.8), yaw_deg=26.0, prefix="herald",
        canonical_slots=False, tunic_mat="marble_dais", pant_mat="celestial_navy",
        boot_mat="obsidian", hair_hat_mat="obsidian", trim_mat="royal_gold",
        hat_style="cap", back_style="cloak", r_item_style="ladle",
        l_item_style="tome", accent_glow="star_berry", height_scale=0.92,
    )

    idle_t = _base_scene_actor_tracks(p1, 3.2, 0.0)
    idle_t.update(_base_scene_actor_tracks(p2, 3.2, 1.0))
    idle_t["astrolabe_hover_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 3.2, (0.0, 180.0, 0.0), "linear"),
    ]
    idle_t["class_hover_cards"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 3.2, (0.0, -120.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.6, (0.0, 1.8, 0.0), "catmullrom"),
        ("position", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 3.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("idle_scene", "loop", 3.2, idle_t, snapping=20)

    act_t = _base_scene_actor_tracks(p1, 2.8, 0.0)
    act_t.update(_base_scene_actor_tracks(p2, 2.8, 1.0))
    act_t["body"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 0.9, (0.0, 1.2, -0.6), "catmullrom"),
        ("position", 1.9, (0.0, 0.5, 0.4), "catmullrom"),
        ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.9, (-10.0, -16.0, 0.0), "catmullrom"),
        ("rotation", 1.9, (6.0, 14.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    act_t["right_arm"] = [
        ("rotation", 0.0, (-20.0, 8.0, 12.0), "catmullrom"),
        ("rotation", 0.9, (-86.0, 16.0, 22.0), "catmullrom"),
        ("rotation", 1.9, (-46.0, 10.0, 14.0), "catmullrom"),
        ("rotation", 2.8, (-20.0, 8.0, 12.0), "catmullrom"),
    ]
    act_t["astrolabe_hover_crown"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.8, (0.0, 360.0, 0.0), "linear"),
    ]
    act_t["class_hover_cards"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.8, (0.0, -240.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.4, (0.0, 1.8, 0.0), "catmullrom"),
        ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    act_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 0.9, (1.28, 1.28, 1.28), "step"),
        ("scale", 2.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("action_beat", "loop", 2.8, act_t, snapping=20)
    asm.add_animation("interact_emote", "once", 2.0, _base_scene_actor_tracks(p1, 2.0, 0.0), snapping=20)
    return asm


def build_arcane_alchemist_sanctum_scene(
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    """10. Indigo alchemy table + emerald-cyan cauldron + potion racks + levitating quill & grimoire + Alchemist & Apprentice."""
    asm = _new_assembler(
        "arcane_alchemist_sanctum_scene",
        theme="arcane_indigo",
        accent_material="royal_gold",
        gem_material="emerald_glow",
        palette_override=palette_override,
    )

    asm.add_bone("hitbox", [0.0, 26.0, 0.0], parent=None)
    asm.add_cube("hitbox", "scene_hitbox", [-22.0, 0.0, -22.0], [22.0, 38.0, 22.0], is_hitbox=True)
    asm.add_bone("p_seat_study", [13.0, 6.0, 9.0], parent=None)
    asm.add_bone("b_cauldron_hitbox", [0.0, 9.0, 0.0], parent=None)
    asm.add_bone("b_alembic_hitbox", [-12.0, 16.0, -9.0], parent=None)
    asm.add_bone("seg_chain_root", [0.0, 32.0, 0.0], parent=None)
    asm.add_bone("seg_chain_hook", [0.0, 28.0, 0.0], parent="seg_chain_root")

    asm.add_bone("sanctum_stage", [0.0, 0.0, 0.0], parent=None)
    asm.add_bone("sanctum_floor", [0.0, 0.0, 0.0], parent="sanctum_stage")
    _add_welded_floor_quads(
        asm, "sanctum_floor", "sanctum_tile", 21.8, 15.8, 1.92,
        mat_a="obsidian", mat_b="celestial_navy", detail="armor_trim",
    )
    _add_ring_segments(
        asm, "sanctum_floor", "alchemy_circle",
        radius=10.6, y_bot=1.55, y_top=2.35, thickness=1.05, segments=14,
        material="royal_gold", detail="plain",
    )

    # Bubbling emerald-cyan crystal cauldron parented directly on sanctum_floor
    asm.add_bone("alchemy_cauldron", [0.0, 1.85, 0.0], parent="sanctum_floor")
    asm.add_cube("alchemy_cauldron", "cauldron_base", [-4.6, 1.55, -4.6], [4.6, 4.4, 4.6], material="dark_steel", detail="armor_trim")
    asm.add_cube("alchemy_cauldron", "cauldron_belly", [-6.0, 3.8, -6.0], [6.0, 9.5, 6.0], material="obsidian", detail="armor_trim")
    asm.add_cube("alchemy_cauldron", "cauldron_rim_core", [-5.8, 8.9, -5.8], [5.8, 11.4, 5.8], material="obsidian", detail="plain")
    asm.add_inflate_trim("alchemy_cauldron", "cauldron_gilt_band", [-5.8, 8.9, -5.8], [5.8, 11.4, 5.8], inflate=0.26, material="royal_gold")
    asm.add_cube("alchemy_cauldron", "cauldron_brew", [-5.0, 10.9, -5.0], [5.0, 12.2, 5.0], material="emerald_glow", detail="plain")

    # Compact low-swirling arcane vapor ribbons kept cleanly above cauldron brew & below actor faces
    asm.add_bone("arcane_hover_vapor", [0.0, 14.2, 0.0], parent="sanctum_stage")
    for v_idx in range(4):
        ang = v_idx * 90.0 + 20.0
        rad = math.radians(ang)
        vx = 2.4 * math.cos(rad)
        vz = 2.4 * math.sin(rad)
        asm.add_cutout_plane(
            "arcane_hover_vapor", f"vapor_ribbon_{v_idx}",
            [vx - 1.35, 12.45 + v_idx * 0.7, vz - 0.02],
            [vx + 1.35, 17.85 + v_idx * 0.7, vz + 0.02],
            plane_axis="z", profile="venom_stream_ribbon",
            material="emerald_glow" if v_idx % 2 == 0 else "teal_glow",
            origin=[vx, 15.1, vz], rotation=[0.0, -ang, 8.0],
            emissive_tip=True,
        )

    # Carved indigo alchemy worktable + stacked potion racks parented on sanctum_floor
    asm.add_bone("alchemy_table", [0.0, 1.85, -11.5], parent="sanctum_floor")
    asm.add_cube("alchemy_table", "table_leg_l", [-16.0, 1.55, -14.2], [-13.6, 11.9, -8.8], material="celestial_indigo", detail="armor_trim")
    asm.add_cube("alchemy_table", "table_leg_r", [13.6, 1.55, -14.2], [16.0, 11.9, -8.8], material="celestial_indigo", detail="armor_trim")
    asm.add_cube("alchemy_table", "table_top_l", [-17.2, 11.4, -14.8], [0.42, 13.8, -8.2], material="tavern_cedar", detail="armor_trim")
    asm.add_cube("alchemy_table", "table_top_r", [-0.42, 11.52, -14.68], [17.2, 13.68, -8.32], material="tavern_cedar", detail="armor_trim")
    for p_idx, (px, pmat, ph) in enumerate((
        (-13.5, "potion_cyan", 4.0),
        (-10.5, "potion_rose", 3.4),
        (-7.5, "emerald_glow", 4.4),
        (7.5, "amethyst_glow", 4.2),
        (10.5, "potion_cyan", 3.6),
        (13.5, "gold_glow", 3.8),
    )):
        asm.add_cube("alchemy_table", f"potion_flask_{p_idx}", [px - 1.0, 13.4, -12.6], [px + 1.0, 13.8 + ph, -10.6], material=pmat, detail="plain")
        asm.add_cube("alchemy_table", f"potion_cork_{p_idx}", [px - 0.5, 13.4 + ph, -12.1], [px + 0.5, 14.9 + ph, -11.1], material="oak_wood", detail="plain")
    # Levitating open grimoire + self-writing golden quill + floating sanctum glints (VFX token 'hover')
    asm.add_bone("hover_grimoire", [0.0, 18.2, -11.5], parent="sanctum_stage")
    for g_idx, (gx, gy) in enumerate(((-10.5, 22.0), (10.5, 22.0))):
        asm.add_cutout_plane(
            "hover_grimoire", f"sanctum_glint_{g_idx}",
            [gx - 1.8, gy - 1.8, -11.52], [gx + 1.8, gy + 1.8, -11.48],
            plane_axis="z", profile="star_glint", material="emerald_glow" if g_idx == 0 else "amethyst_glow",
            emissive_tip=True,
        )
    asm.add_cube(
        "hover_grimoire", "grimoire_l", [-4.4, 17.6, -13.6], [-0.45, 18.8, -9.4],
        origin=[-0.45, 18.2, -11.5], rotation=[12.0, 0.0, -14.0],
        material="parchment", detail="book_page",
    )
    asm.add_cube(
        "hover_grimoire", "grimoire_r", [0.45, 17.6, -13.6], [4.4, 18.8, -9.4],
        origin=[0.45, 18.2, -11.5], rotation=[12.0, 0.0, 14.0],
        material="parchment", detail="book_page",
    )
    asm.add_bone("hover_writing_quill", [1.5, 20.0, -11.5], parent="sanctum_stage")
    asm.add_cutout_plane(
        "hover_writing_quill", "quill_plume", [0.5, 20.0, -11.52], [3.6, 25.2, -11.48],
        plane_axis="z", profile="feather_primary", material="gold_glow",
        origin=[1.5, 20.0, -11.5], rotation=[0.0, 15.0, 18.0], emissive_tip=True,
    )
    _add_transient_vfx_burst(asm, "sanctum_stage", 15.8, 3.0, "emerald_glow")

    # Master Alchemist on SW tile (y_top=1.88) and differentiated shorter Scholar Apprentice on SE tile (y_top=1.92)
    p1 = _add_scene_actor(
        asm, "player", (-6.8, 1.88, 12.6), yaw_deg=-16.0, prefix="alchemist",
        canonical_slots=True, tunic_mat="alchemist_robe", pant_mat="celestial_indigo",
        boot_mat="obsidian", hair_hat_mat="alchemist_robe", trim_mat="royal_gold",
        hat_style="wizard", back_style="cloak", r_item_style="ladle",
        l_item_style="tome", accent_glow="emerald_glow",
        height_scale=1.0, beard_mat="smith_hair",
    )
    p2 = _add_scene_actor(
        asm, "player2", (13.6, 1.92, 7.6), yaw_deg=44.0, prefix="scholar",
        canonical_slots=False, tunic_mat="glacier_deep", pant_mat="tavern_cedar",
        boot_mat="obsidian", hair_hat_mat="apprentice_hair", trim_mat="royal_gold",
        hat_style="cap", back_style="apron_tie", r_item_style="flask",
        l_item_style="orb", accent_glow="potion_cyan",
        height_scale=0.86, apron_mat="leather_apron",
    )

    idle_t = _base_scene_actor_tracks(p1, 3.2, 0.0)
    idle_t.update(_base_scene_actor_tracks(p2, 3.2, 1.0))
    idle_t["arcane_hover_vapor"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 3.2, (0.0, 180.0, 0.0), "linear"),
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.6, (0.0, 1.5, 0.0), "catmullrom"),
        ("position", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_t["hover_grimoire"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 1.6, (0.0, 1.4, 0.0), "catmullrom"),
        ("position", 3.2, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    idle_t["hover_writing_quill"] = [
        ("rotation", 0.0, (0.0, 0.0, -10.0), "catmullrom"),
        ("rotation", 0.8, (8.0, 0.0, 12.0), "catmullrom"),
        ("rotation", 1.6, (-6.0, 0.0, -14.0), "catmullrom"),
        ("rotation", 2.4, (6.0, 0.0, 10.0), "catmullrom"),
        ("rotation", 3.2, (0.0, 0.0, -10.0), "catmullrom"),
    ]
    idle_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 3.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("idle_scene", "loop", 3.2, idle_t, snapping=20)

    act_t = _base_scene_actor_tracks(p1, 2.8, 0.0)
    act_t.update(_base_scene_actor_tracks(p2, 2.8, 1.0))
    act_t["body"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 0.7, (0.5, 0.4, -0.4), "catmullrom"),
        ("position", 1.4, (0.0, 0.7, -0.7), "catmullrom"),
        ("position", 2.1, (-0.5, 0.4, -0.4), "catmullrom"),
        ("position", 2.8, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (6.0, -10.0, 0.0), "catmullrom"),
        ("rotation", 1.4, (14.0, 12.0, 0.0), "catmullrom"),
        ("rotation", 2.8, (6.0, -10.0, 0.0), "catmullrom"),
    ]
    act_t["right_arm"] = [
        ("rotation", 0.0, (-42.0, -16.0, 10.0), "catmullrom"),
        ("rotation", 0.7, (-58.0, 14.0, 18.0), "catmullrom"),
        ("rotation", 1.4, (-44.0, 22.0, 6.0), "catmullrom"),
        ("rotation", 2.1, (-32.0, -10.0, 4.0), "catmullrom"),
        ("rotation", 2.8, (-42.0, -16.0, 10.0), "catmullrom"),
    ]
    act_t["arcane_hover_vapor"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("rotation", 2.8, (0.0, 360.0, 0.0), "linear"),
        ("scale", 0.0, (0.92, 0.92, 0.92), "catmullrom"),
        ("scale", 1.4, (1.20, 1.28, 1.20), "catmullrom"),
        ("scale", 2.8, (0.92, 0.92, 0.92), "catmullrom"),
    ]
    act_t["vfx_spark_burst"] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
        ("scale", 1.1, (1.25, 1.25, 1.25), "step"),
        ("scale", 2.2, (0.0, 0.0, 0.0), "step"),
    ]
    asm.add_animation("action_beat", "loop", 2.8, act_t, snapping=20)
    asm.add_animation("interact_emote", "once", 2.0, _base_scene_actor_tracks(p1, 2.0, 0.0), snapping=20)
    return asm


# ---------------------------------------------------------------------------
# Builder Registry & Batch Audit / Render Driver
# ---------------------------------------------------------------------------

V694_BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], studio.StudioAssembler]] = {
    "celestial_constellation_ascend_kfx": build_celestial_constellation_ascend_kfx,
    "frost_glacier_shatter_kfx": build_frost_glacier_shatter_kfx,
    "sakura_petal_vortex_kfx": build_sakura_petal_vortex_kfx,
    "abyssal_reaper_chains_kfx": build_abyssal_reaper_chains_kfx,
    "solar_supernova_pillar_kfx": build_solar_supernova_pillar_kfx,
    "jade_dragon_spirit_kfx": build_jade_dragon_spirit_kfx,
    "emberforge_blacksmith_scene": build_emberforge_blacksmith_scene,
    "sakura_lantern_tavern_scene": build_sakura_lantern_tavern_scene,
    "celestial_class_select_podium_scene": build_celestial_class_select_podium_scene,
    "arcane_alchemist_sanctum_scene": build_arcane_alchemist_sanctum_scene,
}


def build_v694_asset(
    asset_id: str,
    palette_override: Optional[Mapping[str, str]] = None,
) -> studio.StudioAssembler:
    if asset_id not in V694_BUILDERS:
        raise KeyError(f"Unknown v6.9.4 asset_id '{asset_id}'. Valid: {sorted(V694_BUILDERS)}")
    return V694_BUILDERS[asset_id](palette_override)


def generate_and_audit_v694_asset(
    asset_id: str,
    out_dir: Path | str,
    render_media: bool = True,
    gif_size: int = 480,
    gif_frames: int = 24,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Build, OBB-audit, MEG R4.2 validate, Judge v6.4 evaluate, and render one v6.9.4 asset."""
    meta = V694_ASSET_METADATA[asset_id]
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    asm = build_v694_asset(asset_id, palette_override=palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()

    obb = omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel")
    non_sculpt_overlaps = max(
        0,
        int(obb["interpenetrating_pairs"]) - int(obb.get("same_bone_sculpt_pairs", 0)),
    )
    if non_sculpt_overlaps != 0 or obb["coplanar_zfight_pairs"] != 0:
        defects = studio.diagnose_obb_defects(bb_dict)
        raise RuntimeError(
            f"OBB defect in {asset_id}: overlaps={non_sculpt_overlaps} "
            f"zfights={obb['coplanar_zfight_pairs']} details={defects[:8]}"
        )

    meg_role = meta["meg_role"]
    meg_val = ecosystem.validate_meg42_blueprint(bb_dict, expected_role=meg_role)
    if not meg_val["ok"]:
        raise RuntimeError(f"MEG R4.2 validation failed for {asset_id} ({meg_role}): {meg_val['errors']}")

    bb_path = dest / f"{asset_id}.bbmodel"
    png_path = dest / f"{asset_id}.png"
    em_path = dest / f"{asset_id}_e.png"
    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    png_path.write_bytes(albedo_bytes)
    em_path.write_bytes(emissive_bytes)

    j_res = judge.judge_model(bb_path, archetype=meta["judge_archetype"])
    v71_diag = j_res.get("v71_watertight_kinematics") or {}

    render_info: Dict[str, Any] = {}
    if render_media:
        tt_gif = dest / f"{asset_id}_turntable.gif"
        act_gif = dest / f"{asset_id}_action.gif"
        contact_png = dest / f"{asset_id}_contact.png"
        idle_clip = "idle_preview" if meta["family"] == "kill_effects" else "idle_scene"
        action_clip = "spawn" if meta["family"] == "kill_effects" else "action_beat"
        render_info["turntable"] = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip=idle_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=meta["default_pitch"],
            start_yaw_deg=meta["default_yaw"],
            backdrop="auto",
        )
        render_info["action"] = bb_renderer.render_action_gif(
            bb_path,
            act_gif,
            clip=action_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            yaw_deg=meta["default_yaw"],
            pitch_deg=meta["default_pitch"],
            yaw_pan_deg=18.0,
            backdrop="auto",
            contact_png=contact_png,
        )

    return {
        "asset_id": asset_id,
        "family": meta["family"],
        "title": meta["title"],
        "style_school": meta["style_school"],
        "bbmodel_path": str(bb_path),
        "png_path": str(png_path),
        "emissive_png_path": str(em_path),
        "obb_overlaps": int(non_sculpt_overlaps),
        "obb_same_bone_csg_welds": int(obb.get("same_bone_sculpt_pairs", 0)),
        "obb_zfights": int(obb["coplanar_zfight_pairs"]),
        "meg42": {
            "ok": meg_val["ok"],
            "role": meg_val["expected_role"],
            "errors": meg_val["errors"],
            "warnings": meg_val["warnings"],
            "bone_count": meg_val["bone_count"],
            "element_count": meg_val["element_count"],
            "animations": meg_val["animations"],
        },
        "judge_score": float(j_res["score"]),
        "judge_grade": str(j_res["grade"]),
        "judge_archetype": str(j_res["archetype"]),
        "human_calibrated_score": float(j_res.get("human_calibrated_score", 0.0)),
        "floating_cube_ratio": float(v71_diag.get("floating_cube_ratio", 0.0)),
        "prescription_codes": [p["code"] for p in (j_res.get("prescriptions") or [])],
        "render": render_info,
    }


def render_v694_training_archives(
    kfx_out_dir: Path | str,
    scenes_out_dir: Path | str,
    gif_size: int = 480,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Build, audit, and render all 6 Kill Effects and 4 Multi-Actor Scenes into training_history."""
    kfx_dir = Path(kfx_out_dir)
    scn_dir = Path(scenes_out_dir)
    kfx_dir.mkdir(parents=True, exist_ok=True)
    scn_dir.mkdir(parents=True, exist_ok=True)

    kfx_items: List[Dict[str, Any]] = []
    for aid in KILL_EFFECT_IDS:
        kfx_items.append(
            generate_and_audit_v694_asset(
                aid, kfx_dir / aid, render_media=True, gif_size=gif_size, gif_frames=gif_frames
            )
        )

    scn_items: List[Dict[str, Any]] = []
    for aid in SCENE_DIORAMA_IDS:
        scn_items.append(
            generate_and_audit_v694_asset(
                aid, scn_dir / aid, render_media=True, gif_size=gif_size, gif_frames=gif_frames
            )
        )

    kfx_manifest = {
        "schema_version": SCHEMA_VERSION,
        "family": "kill_effects",
        "asset_count": len(kfx_items),
        "min_judge_score": min(i["judge_score"] for i in kfx_items),
        "mean_judge_score": round(sum(i["judge_score"] for i in kfx_items) / len(kfx_items), 2),
        "total_overlaps": sum(i["obb_overlaps"] for i in kfx_items),
        "total_zfights": sum(i["obb_zfights"] for i in kfx_items),
        "assets": kfx_items,
    }
    (kfx_dir / "manifest_v694_killeffects.json").write_text(
        json.dumps(kfx_manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )

    scn_manifest = {
        "schema_version": SCHEMA_VERSION,
        "family": "scenes_dioramas",
        "asset_count": len(scn_items),
        "min_judge_score": min(i["judge_score"] for i in scn_items),
        "mean_judge_score": round(sum(i["judge_score"] for i in scn_items) / len(scn_items), 2),
        "total_overlaps": sum(i["obb_overlaps"] for i in scn_items),
        "total_zfights": sum(i["obb_zfights"] for i in scn_items),
        "assets": scn_items,
    }
    (scn_dir / "manifest_v694_scenes.json").write_text(
        json.dumps(scn_manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return {"killeffects": kfx_manifest, "scenes": scn_manifest}


if __name__ == "__main__":
    base = Path("/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/training_history")
    summary = render_v694_training_archives(base / "v694_killeffects", base / "v694_scenes")
    print(json.dumps({
        "killeffects": {k: v for k, v in summary["killeffects"].items() if k != "assets"},
        "scenes": {k: v for k, v in summary["scenes"].items() if k != "assets"},
    }, indent=2))

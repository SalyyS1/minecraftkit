#!/usr/bin/env python3
"""Procedural Blockbench (.bbmodel), Minecraft 3D (.json), and UI/HUD/Font Studio.

Synthesizes all 5 empirical Minecraft content families from clean-room statistical
priors without copying any third-party assets:
  1. bosses: ModelEngine v4 bosses with MEG bones (h_, hitbox, ob_, ef_, vfx_)
  2. weapons: Animated 3D weapons/tools (.bbmodel + MC 3D .json + .png.mcmeta)
  3. furniture_crops_fishing: Furniture, multi-stage crops, 3D fishing & rod
  4. pets_mounts_cosmetics: Pets, mounts (mount bone), wearable head cosmetics
  5. gui_hud_fonts: Custom 54-slot Chest GUI, BossBar/Skill HUD, Rank Badges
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
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as bb_renderer
import omni_corpus
import omni_pixelpack as pp


NAMESPACE = "omnistudio"
VALID_MC_ANGLES: frozenset[float] = frozenset({-45.0, -22.5, 0.0, 22.5, 45.0})

# Corpus-calibrated display transforms derived from deep_5_families.json medians
WEAPON_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [0, 0, 0], "translation": [0.0, 1.5, 1.0], "scale": [0.7, 0.7, 0.7]},
    "thirdperson_lefthand": {"rotation": [0, 0, 0], "translation": [0.0, 1.5, 1.0], "scale": [0.7, 0.7, 0.7]},
    "firstperson_righthand": {"rotation": [0, 0, 0], "translation": [1.5, 3.25, 0.0], "scale": [0.66, 0.66, 0.66]},
    "firstperson_lefthand": {"rotation": [0, 0, 0], "translation": [2.0, 3.25, 0.0], "scale": [0.6, 0.6, 0.6]},
    "gui": {"rotation": [-12.6, 45.0, 0.0], "translation": [0.0, 0.0, 0.0], "scale": [0.7, 0.7, 0.7]},
    "ground": {"rotation": [0, 0, 0], "translation": [0.0, 5.0, 0.0], "scale": [0.65, 0.65, 0.65]},
    "fixed": {"rotation": [0, -45.0, 0], "translation": [0.0, 0.0, -1.75], "scale": [1.5, 1.5, 1.5]},
    "head": {"rotation": [0, 0, 0], "translation": [0.0, 8.0, 1.75], "scale": [0.6, 0.6, 0.6]},
}

FURNITURE_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [67.5, 0, 0], "translation": [0.0, 1.75, 0.0], "scale": [0.33, 0.33, 0.33]},
    "thirdperson_lefthand": {"rotation": [67.5, 0, 0], "translation": [0.0, 1.75, 0.0], "scale": [0.33, 0.33, 0.33]},
    "firstperson_righthand": {"rotation": [0, 0, 0], "translation": [1.25, 3.0, 0.0], "scale": [0.4, 0.4, 0.4]},
    "firstperson_lefthand": {"rotation": [0, 0, 0], "translation": [1.13, 2.75, 0.0], "scale": [0.4, 0.4, 0.4]},
    "gui": {"rotation": [30.0, 135.0, 0.0], "translation": [0.0, -0.25, 0.0], "scale": [0.55, 0.55, 0.55]},
    "ground": {"rotation": [0, 0, 0], "translation": [0.0, 4.0, 0.0], "scale": [0.5, 0.5, 0.5]},
    "fixed": {"rotation": [-90.0, 0.0, 0.0], "translation": [0.0, 0.0, -16.0], "scale": [2.0, 2.0, 2.0]},
    "head": {"rotation": [0, -180.0, 0], "translation": [0.0, -27.0, 0.0], "scale": [1.6, 1.6, 1.6]},
}

CROP_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [45.0, 45.0, 0.0], "translation": [0.0, 2.5, 0.0], "scale": [0.45, 0.45, 0.45]},
    "gui": {"rotation": [30.0, 135.0, 0.0], "translation": [0.0, 0.0, 0.0], "scale": [0.625, 0.625, 0.625]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 3.0, 0.0], "scale": [0.45, 0.45, 0.45]},
    "fixed": {"rotation": [-90.0, 0.0, 0.0], "translation": [0.0, 0.0, -16.0], "scale": [2.0, 2.0, 2.0]},
}

WINGS_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [55.0, 45.0, 0.0], "translation": [0.0, 1.5, 0.0], "scale": [0.45, 0.45, 0.45]},
    "gui": {"rotation": [22.5, 135.0, 0.0], "translation": [0.0, -1.0, 0.0], "scale": [0.55, 0.55, 0.55]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 4.0, 0.0], "scale": [0.5, 0.5, 0.5]},
    "head": {"rotation": [12.5, 0.0, 0.0], "translation": [0.0, -50.0, 5.0], "scale": [1.8, 1.8, 1.8]},
    "fixed": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 0.0, 0.0], "scale": [1.2, 1.2, 1.2]},
}

BACKPACK_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [57.0, 45.0, 0.0], "translation": [0.0, 0.875, 0.0], "scale": [0.5, 0.5, 0.5]},
    "gui": {"rotation": [25.0, 140.0, 0.0], "translation": [0.0, -0.5, 0.0], "scale": [0.68, 0.68, 0.68]},
    "ground": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 4.0, 0.0], "scale": [0.55, 0.55, 0.55]},
    "head": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, -52.0, 8.25], "scale": [1.9, 1.9, 1.9]},
    "fixed": {"rotation": [0.0, 0.0, 0.0], "translation": [0.0, 0.0, 0.0], "scale": [1.3, 1.3, 1.3]},
}

# Material palette specs: (hex_color, metallic, emissive, dark_anchor, max_L)
STUDIO_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, float, float]] = {
    "dark_steel": ("#363E50", True, False, -0.05, 0.78),
    "steel": ("#6D7B91", True, False, -0.03, 0.83),
    "iron": ("#4E5664", True, False, -0.04, 0.78),
    "obsidian": ("#261E36", False, False, -0.06, 0.70),
    "basalt": ("#414552", False, False, -0.04, 0.76),
    "stone": ("#686C78", False, False, -0.03, 0.79),
    "gold": ("#DEA22C", True, False, -0.02, 0.85),
    "brass": ("#BC8839", True, False, -0.03, 0.81),
    "crimson_cloth": ("#9E2232", False, False, -0.04, 0.77),
    "velvet": ("#7C1C34", False, False, -0.05, 0.74),
    "dark_cloak": ("#242B3E", False, False, -0.05, 0.70),
    "oak_wood": ("#8E5D35", False, False, -0.03, 0.76),
    "dark_oak": ("#54351F", False, False, -0.04, 0.72),
    "leather": ("#7E4B2B", False, False, -0.04, 0.75),
    "leather_light": ("#AB7044", False, False, -0.02, 0.79),
    "bone": ("#D6C7AA", False, False, -0.02, 0.82),
    "ivory": ("#DDD7C8", False, False, -0.01, 0.84),
    "horn_dark": ("#1D2236", False, False, -0.08, 0.68),
    "dragon_scale": ("#3A1F28", False, False, -0.06, 0.72),
    "dragon_belly": ("#6A3530", False, False, -0.04, 0.75),
    "fox_fur": ("#DC742E", False, False, -0.03, 0.80),
    "fox_cream": ("#E5D9C3", False, False, -0.01, 0.84),
    "stag_hide": ("#524662", False, False, -0.04, 0.76),
    "stag_silver": ("#8D98AD", True, False, -0.02, 0.83),
    "white_feather": ("#DCE2EC", False, False, -0.01, 0.85),
    "leaf_green": ("#3B823E", False, False, -0.03, 0.78),
    "stem_green": ("#4B7031", False, False, -0.03, 0.76),
    "soil": ("#4D3626", False, False, -0.04, 0.70),
    "deep_scale": ("#1E3D60", False, False, -0.05, 0.75),
    "fin_blue": ("#2E7394", False, False, -0.03, 0.80),
    "parchment": ("#DBC9A0", False, False, -0.02, 0.82),
    "wax": ("#DDD7CA", False, False, -0.01, 0.83),
    "ruby_glass": ("#C72D45", False, False, -0.03, 0.80),
    "crimson_glow": ("#F2384D", False, True, -0.02, 0.89),
    "magma_glow": ("#FF6B1A", False, True, -0.02, 0.90),
    "fire_core": ("#FFF08A", False, True, 0.0, 0.94),
    "fire_mid": ("#FF9224", False, True, -0.01, 0.91),
    "fire_tip": ("#E0361C", False, True, -0.02, 0.86),
    "amethyst_glow": ("#A855F7", False, True, -0.02, 0.89),
    "teal_glow": ("#22D3C5", False, True, -0.02, 0.90),
    "cyan_glow": ("#38BDF8", False, True, -0.02, 0.90),
    "gold_glow": ("#FACC15", False, True, -0.01, 0.91),
    "star_berry": ("#60A5FA", False, True, -0.01, 0.90),
    "emerald_glow": ("#34D399", False, True, -0.02, 0.89),
}


@dataclass(frozen=True)
class AssetSpec:
    asset_id: str
    family: str
    title: str
    action_label: str
    has_bbmodel: bool
    has_mc_json: bool
    has_anim_texture: bool = False
    is_multi_stage: bool = False
    is_ui_pack: bool = False
    default_yaw: float = 38.0
    default_pitch: float = 16.0


CATALOG: Dict[str, AssetSpec] = {
    # Family 1: ModelEngine Bosses & Creatures
    "abyssal_sovereign_boss": AssetSpec(
        "abyssal_sovereign_boss", "bosses", "Abyssal Sovereign Boss", "cleave_combo",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=15.0,
    ),
    "infernal_elder_dragon": AssetSpec(
        "infernal_elder_dragon", "bosses", "Infernal Elder Dragon", "fire_breath",
        has_bbmodel=True, has_mc_json=False, default_yaw=42.0, default_pitch=18.0,
    ),
    "crystal_colossus_boss": AssetSpec(
        "crystal_colossus_boss", "bosses", "Crystal Colossus Boss", "seismic_smash",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "soul_reaper_wraith": AssetSpec(
        "soul_reaper_wraith", "bosses", "Soul Reaper Wraith", "whirlwind_reap",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=16.0,
    ),
    # Family 2: Animated 3D Weapons & Tools
    "solaris_greatsword_3d": AssetSpec(
        "solaris_greatsword_3d", "weapons", "Solaris Greatsword 3D", "spin_pulse",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=32.0, default_pitch=14.0,
    ),
    "solaris_battleaxe_3d": AssetSpec(
        "solaris_battleaxe_3d", "weapons", "Solaris Battleaxe 3D", "cleave_swing",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=36.0, default_pitch=14.0,
    ),
    "solaris_astral_scythe_3d": AssetSpec(
        "solaris_astral_scythe_3d", "weapons", "Solaris Astral Scythe 3D", "reap_slash",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=36.0, default_pitch=14.0,
    ),
    "solaris_runed_pickaxe_3d": AssetSpec(
        "solaris_runed_pickaxe_3d", "weapons", "Solaris Runed Pickaxe 3D", "mine_strike",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=36.0, default_pitch=14.0,
    ),
    # Family 3: Furniture, Props, Multi-Stage Crops & 3D Fishing
    "arcanist_spell_table": AssetSpec(
        "arcanist_spell_table", "furniture_crops_fishing", "Arcanist Spell Table", "book_levitate",
        has_bbmodel=True, has_mc_json=True, default_yaw=38.0, default_pitch=22.0,
    ),
    "mimic_treasure_chest": AssetSpec(
        "mimic_treasure_chest", "furniture_crops_fishing", "Mimic Treasure Chest", "open_treasure",
        has_bbmodel=True, has_mc_json=True, default_yaw=34.0, default_pitch=22.0,
    ),
    "royal_dragon_throne": AssetSpec(
        "royal_dragon_throne", "furniture_crops_fishing", "Royal Dragon Throne", "banner_sway",
        has_bbmodel=True, has_mc_json=True, default_yaw=34.0, default_pitch=18.0,
    ),
    "starlight_berry_crop": AssetSpec(
        "starlight_berry_crop", "furniture_crops_fishing", "Starlight Berry Crop", "growth_cycle",
        has_bbmodel=True, has_mc_json=True, is_multi_stage=True, default_yaw=35.0, default_pitch=20.0,
    ),
    "abyssal_lanternfish_fishing": AssetSpec(
        "abyssal_lanternfish_fishing", "furniture_crops_fishing", "Abyssal Lanternfish & Rod", "swim_bite",
        has_bbmodel=True, has_mc_json=True, default_yaw=46.0, default_pitch=16.0,
    ),
    # Family 4: Pets, Mounts & Wearable 3D Cosmetics
    "nine_tail_kitsune_pet": AssetSpec(
        "nine_tail_kitsune_pet", "pets_mounts_cosmetics", "Nine-Tail Kitsune Pet", "foxfire_pounce",
        has_bbmodel=True, has_mc_json=False, default_yaw=38.0, default_pitch=18.0,
    ),
    "runebound_war_stag_mount": AssetSpec(
        "runebound_war_stag_mount", "pets_mounts_cosmetics", "Runebound War-Stag Mount", "gallop_rear",
        has_bbmodel=True, has_mc_json=False, default_yaw=44.0, default_pitch=16.0,
    ),
    "valkyrie_seraph_wings": AssetSpec(
        "valkyrie_seraph_wings", "pets_mounts_cosmetics", "Valkyrie Seraph Wings", "wing_flap",
        has_bbmodel=True, has_mc_json=True, default_yaw=28.0, default_pitch=14.0,
    ),
    "wayfarer_adventurer_backpack": AssetSpec(
        "wayfarer_adventurer_backpack", "pets_mounts_cosmetics", "Wayfarer Adventurer Backpack", "lantern_sway",
        has_bbmodel=True, has_mc_json=True, default_yaw=38.0, default_pitch=18.0,
    ),
    # Family 5: Custom GUI, HUD & Negative-Space Fonts
    "ornate_forge_chest_gui": AssetSpec(
        "ornate_forge_chest_gui", "gui_hud_fonts", "Ornate Forge Chest GUI", "gui_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
    "mmorpg_bossbar_skill_hud": AssetSpec(
        "mmorpg_bossbar_skill_hud", "gui_hud_fonts", "MMORPG BossBar & Skill HUD", "hud_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
    "pixel_rank_badges_pack": AssetSpec(
        "pixel_rank_badges_pack", "gui_hud_fonts", "Pixel Rank Badges Pack", "ranks_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
}


def list_assets(family: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return catalog metadata for all 20 flagship studio assets (optionally filtered by family)."""
    out: List[Dict[str, Any]] = []
    for spec in CATALOG.values():
        if family and spec.family != family:
            continue
        out.append(
            {
                "asset_id": spec.asset_id,
                "family": spec.family,
                "title": spec.title,
                "action_label": spec.action_label,
                "has_bbmodel": spec.has_bbmodel,
                "has_mc_json": spec.has_mc_json,
                "has_anim_texture": spec.has_anim_texture,
                "is_multi_stage": spec.is_multi_stage,
                "is_ui_pack": spec.is_ui_pack,
            }
        )
    return out


# ---------------------------------------------------------------------------
# StudioAssembler: Rich Multi-Material Blockbench + MC 3D JSON Compiler
# ---------------------------------------------------------------------------


def _normalize_audit(audit: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(audit)
    out["z_fighting_pairs"] = int(audit.get("coplanar_zfight_pairs", 0))
    return out


def diagnose_obb_defects(model_dict: Mapping[str, Any]) -> List[str]:
    """Return human-readable defect descriptions for any overlapping or z-fighting cube pairs."""
    is_bb = "outliner" in model_dict or "resolution" in model_dict
    if is_bb:
        obbs, _ = omni_corpus.extract_obbs_from_bbmodel(model_dict)
    else:
        obbs, _ = omni_corpus.extract_obbs_from_mc_json(model_dict)
    pairs = omni_corpus._broadphase_candidate_pairs(obbs, margin=0.025)
    issues: List[str] = []
    for i, j in pairs:
        oa, ob = obbs[i], obbs[j]
        pen = omni_corpus._sat_penetration_depth(oa, ob)
        if pen > omni_corpus.PENETRATION_THRESHOLD_VOXELS:
            if not omni_corpus._is_concentric_inflate_pair(oa, ob):
                issues.append(f"OVERLAP({oa.name}, {ob.name}, pen={pen:.3f})")
        if omni_corpus._has_coplanar_zfight(oa, ob):
            issues.append(f"ZFIGHT({oa.name}, {ob.name})")
    return issues


def validate_mc_json_constraints(mc_doc: Mapping[str, Any], label: str = "model") -> Dict[str, Any]:
    """Validate strict vanilla Minecraft 3D JSON bounds, angles, and UVs."""
    errors: List[str] = []
    elements = mc_doc.get("elements") or []
    if not isinstance(elements, list) or not elements:
        errors.append(f"{label}: elements list is empty")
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
            if round(angle, 2) not in VALID_MC_ANGLES:
                errors.append(f"{label}: element[{idx}] invalid vanilla angle {angle}")
        faces = el.get("faces") or {}
        for fn, fobj in faces.items():
            uv = fobj.get("uv")
            if isinstance(uv, list):
                if len(uv) != 4 or any(float(v) < -1e-5 or float(v) > 16.0 + 1e-5 for v in uv):
                    errors.append(f"{label}: element[{idx}] face {fn} UV out of [0,16]: {uv}")

    audit = _normalize_audit(omni_corpus.audit_obb_geometry(mc_doc, model_format="mc_json_3d"))
    if audit["interpenetrating_pairs"] != 0 or audit["coplanar_zfight_pairs"] != 0:
        defects = diagnose_obb_defects(mc_doc)
        errors.append(
            f"{label}: OBB defects overlap={audit['interpenetrating_pairs']} "
            f"zfight={audit['coplanar_zfight_pairs']} {defects[:6]}"
        )
    return {"ok": len(errors) == 0, "errors": errors, "obb_audit": audit}


class StudioAssembler(pp.BbmodelAssembler):
    """Extended Blockbench & Minecraft 3D assembler with rich Oklab multi-material shading."""

    def __init__(
        self,
        model_name: str,
        theme: str = "volcanic_obsidian",
        resolution: Optional[Tuple[int, int]] = None,
        palette_engine: Optional[pp.OklabPaletteEngine] = None,
        namespace: str = NAMESPACE,
        palette_override: Optional[Mapping[str, str]] = None,
        accent_material: str = "gold",
        gem_material: str = "crimson_glow",
        force_square_atlas: bool = False,
    ) -> None:
        super().__init__(
            model_name=model_name,
            theme=theme,
            resolution=resolution,
            palette_engine=palette_engine,
            namespace=namespace,
            compress_png=True,
        )
        self.palette_override: Dict[str, str] = dict(palette_override or {})
        self.accent_material = accent_material
        self.gem_material = gem_material
        self.force_square_atlas = force_square_atlas
        self._last_cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._last_albedo_bytes: bytes = b""
        self._last_emissive_bytes: bytes = b""

    def _build_studio_ramps(self) -> Tuple[Dict[str, List[Tuple[int, int, int]]], set[str]]:
        ramps: Dict[str, List[Tuple[int, int, int]]] = {}
        emissive_set: set[str] = set()
        for mat_name, (hex_col, metallic, emissive, dark_anchor, max_l) in STUDIO_MATERIAL_DEFS.items():
            eff_hex = self.palette_override.get(mat_name, hex_col)
            ramps[mat_name] = self.engine.build_voxel_ramp_8(
                eff_hex,
                metallic=metallic,
                emissive=emissive,
                dark_anchor=dark_anchor,
                max_L=max_l,
            )
            if emissive:
                emissive_set.add(mat_name)
        for mat_name, hex_col in self.palette_override.items():
            if mat_name not in ramps:
                is_em = mat_name.endswith("_glow")
                ramps[mat_name] = self.engine.build_voxel_ramp_8(hex_col, emissive=is_em)
                if is_em:
                    emissive_set.add(mat_name)
        return ramps, emissive_set

    def _paint_studio_detail(
        self,
        atlas: np.ndarray,
        emissive_atlas: np.ndarray,
        uv: Tuple[int, int, int, int],
        face_name: str,
        ramp: List[Tuple[int, int, int]],
        accent_ramp: List[Tuple[int, int, int]],
        gem_ramp: List[Tuple[int, int, int]],
        detail: str,
        seed: int,
        force_emissive: bool,
        outline_col: Tuple[int, int, int],
    ) -> None:
        super()._paint_face(
            atlas,
            emissive_atlas,
            uv,
            face_name,
            ramp,
            accent_ramp,
            gem_ramp,
            detail=detail,
            seed=seed,
            force_emissive=force_emissive,
            outline_col=outline_col,
        )
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        g_hi = gem_ramp[-1]
        g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
        a_hi = accent_ramp[min(5, len(accent_ramp) - 1)]
        dark = outline_col

        def set_px(lx: int, ly: int, col: Tuple[int, int, int], glow: bool = False) -> None:
            if 0 <= lx < fw and 0 <= ly < fh:
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                if glow:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

        if detail == "skull_hood" and face_name == "north" and fw >= 5 and fh >= 5:
            for ly in range(1, fh - 1):
                for lx in range(1, fw - 1):
                    set_px(lx, ly, (14, 16, 24), glow=False)
            eye_y = fh // 2
            set_px(1, eye_y, g_hi, glow=True)
            set_px(2, eye_y, g_mid, glow=True)
            set_px(fw - 2, eye_y, g_hi, glow=True)
            set_px(fw - 3, eye_y, g_mid, glow=True)
        elif detail == "fox_face" and face_name == "north" and fw >= 5 and fh >= 4:
            eye_y = max(1, fh // 2 - 1)
            set_px(1, eye_y, g_hi, glow=True)
            set_px(fw - 2, eye_y, g_hi, glow=True)
            set_px(1, eye_y - 1, dark, glow=False)
            set_px(fw - 2, eye_y - 1, dark, glow=False)
            for lx in range(1, fw - 1):
                set_px(lx, fh - 1, (226, 214, 194), glow=False)
        elif detail == "stag_face" and face_name == "north" and fw >= 4 and fh >= 4:
            eye_y = max(1, fh // 2 - 1)
            set_px(0, eye_y, g_hi, glow=True)
            set_px(fw - 1, eye_y, g_hi, glow=True)
            set_px(fw // 2, 1, g_mid, glow=True)
            if fw >= 5:
                set_px(fw // 2 - 1, 1, a_hi, glow=False)
        elif detail == "fish_face" and face_name == "north" and fw >= 4 and fh >= 4:
            set_px(1, 1, g_hi, glow=True)
            set_px(fw - 2, 1, g_hi, glow=True)
            for lx in range(1, fw - 1, 2):
                set_px(lx, fh - 1, (230, 224, 210), glow=False)
        elif detail == "chest_lock" and face_name == "north" and fw >= 2 and fh >= 3:
            set_px(fw // 2, fh // 2, g_hi, glow=True)
            set_px(0, 0, a_hi, glow=False)
            set_px(fw - 1, 0, a_hi, glow=False)
        elif detail == "book_page" and face_name == "up" and fw >= 3 and fh >= 4:
            for ly in range(1, fh - 1, 2):
                for lx in range(1, fw - 1):
                    set_px(lx, ly, (112, 92, 68), glow=False)
            set_px(fw // 2, fh // 2, g_hi, glow=True)
        elif detail == "vfx_energy":
            for ly in range(fh):
                for lx in range(fw):
                    edge = (lx == 0 or ly == 0 or lx == fw - 1 or ly == fh - 1)
                    col = ramp[2 if edge else min(len(ramp) - 1, 4)]
                    set_px(lx, ly, col, glow=True)

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        ramps, emissive_set = self._build_studio_ramps()
        outline_cols = {k: pp._contour_color(v[3]) for k, v in ramps.items()}
        accent_ramp = ramps.get(self.accent_material, ramps["gold"])
        gem_ramp = ramps.get(self.gem_material, ramps["crimson_glow"])

        cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        face_order = ("north", "east", "south", "west", "up", "down")
        face_jobs: List[Tuple[int, int, int, int, pp.CubePart, str]] = []

        for idx, cube in enumerate(self.cubes):
            if cube.is_hitbox:
                cube_faces[cube.uuid_str] = {
                    f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                }
                continue
            cube_faces[cube.uuid_str] = {}
            dx = max(1, int(round(abs(cube.to_xyz[0] - cube.from_xyz[0]))))
            dy = max(1, int(round(abs(cube.to_xyz[1] - cube.from_xyz[1]))))
            dz = max(1, int(round(abs(cube.to_xyz[2] - cube.from_xyz[2]))))
            face_dims = {
                "north": (dx, dy),
                "south": (dx, dy),
                "east": (dz, dy),
                "west": (dz, dy),
                "up": (dx, dz),
                "down": (dx, dz),
            }
            for f_idx, fname in enumerate(face_order):
                fw, fh = face_dims[fname]
                face_jobs.append((fh, fw, idx, f_idx, cube, fname))

        face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))

        if self.resolution is None:
            res_w, res_h = pp.choose_compact_atlas_resolution([(fw, fh) for fh, fw, *_ in face_jobs])
            if self.force_square_atlas:
                side = max(res_w, res_h)
                res_w, res_h = side, side
            self.resolution = (res_w, res_h)
        else:
            res_w, res_h = self.resolution
            if self.force_square_atlas and res_w != res_h:
                side = max(res_w, res_h)
                res_w, res_h = side, side
                self.resolution = (res_w, res_h)

        # Guarantee SkylinePacker fits cleanly; double resolution if needed
        while True:
            try:
                packer = pp.SkylinePacker(res_w, res_h)
                allocs: List[Tuple[int, int, int, int]] = []
                for fh, fw, *_ in face_jobs:
                    allocs.append(packer.alloc(fw, fh))
                break
            except ValueError:
                res_w *= 2
                res_h *= 2
                self.resolution = (res_w, res_h)

        atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)

        for (fh, fw, idx, f_idx, cube, fname), uv in zip(face_jobs, allocs):
            mat_key = cube.material if cube.material in ramps else "dark_steel"
            ramp = ramps[mat_key]
            force_em = (mat_key in emissive_set) or (cube.detail == "vfx_energy")
            self._paint_studio_detail(
                atlas,
                emissive_atlas,
                uv,
                fname,
                ramp,
                accent_ramp,
                gem_ramp,
                cube.detail,
                seed=idx * 17 + f_idx * 5,
                force_emissive=force_em,
                outline_col=outline_cols[mat_key],
            )
            cube_faces[cube.uuid_str][fname] = {"uv": [uv[0], uv[1], uv[2], uv[3]], "texture": 0}

        self.last_uv_fill_ratio = packer.fill_ratio
        albedo_img = Image.fromarray(atlas, mode="RGBA")
        emissive_img = Image.fromarray(emissive_atlas, mode="RGBA")
        albedo_bytes = pp.encode_compressed_png_bytes(albedo_img, allow_lossy_quantize=False)
        emissive_bytes = pp.encode_compressed_png_bytes(emissive_img, allow_lossy_quantize=False)
        self._last_cube_faces = cube_faces
        self._last_albedo_bytes = albedo_bytes
        self._last_emissive_bytes = emissive_bytes
        return albedo_bytes, emissive_bytes, cube_faces

    def build_mc_json_dict(
        self,
        texture_ref: str,
        display_transforms: Mapping[str, Mapping[str, List[float]]],
        exclude_bone_prefixes: Sequence[str] = ("hitbox", "b_", "ob_", "vfx_", "mount"),
        extra_overrides: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Export non-hitbox/non-VFX cubes to a valid vanilla Minecraft 3D JSON model."""
        if not self._last_cube_faces:
            self._pack_and_bake_atlas()
        res_w, res_h = self.resolution
        sx = 16.0 / float(res_w)
        sy = 16.0 / float(res_h)

        elements_out: List[Dict[str, Any]] = []
        for cube in self.cubes:
            if cube.is_hitbox:
                continue
            b_low = cube.bone_name.lower()
            if any(b_low.startswith(p) or b_low == p for p in exclude_bone_prefixes):
                continue

            f_xyz = [round(min(cube.from_xyz[i], cube.to_xyz[i]), 4) for i in range(3)]
            t_xyz = [round(max(cube.from_xyz[i], cube.to_xyz[i]), 4) for i in range(3)]
            el: Dict[str, Any] = {
                "name": cube.name,
                "from": f_xyz,
                "to": t_xyz,
            }
            rx, ry, rz = cube.rotation
            nz = [(ax, ang) for ax, ang in (("x", rx), ("y", ry), ("z", rz)) if abs(ang) > 1e-5]
            if len(nz) > 1:
                raise ValueError(
                    f"MC 3D JSON cube '{cube.name}' has multi-axis rotation {cube.rotation}; expected single-axis"
                )
            if len(nz) == 1:
                axis, angle = nz[0]
                snapped = min(VALID_MC_ANGLES, key=lambda a: abs(a - angle))
                el["rotation"] = {
                    "origin": [round(float(v), 4) for v in cube.origin],
                    "axis": axis,
                    "angle": snapped,
                }

            faces_out: Dict[str, Any] = {}
            for fn, fobj in self._last_cube_faces[cube.uuid_str].items():
                u1, v1, u2, v2 = fobj["uv"]
                faces_out[fn] = {
                    "uv": [
                        round(u1 * sx, 4),
                        round(v1 * sy, 4),
                        round(u2 * sx, 4),
                        round(v2 * sy, 4),
                    ],
                    "texture": "#0",
                }
            el["faces"] = faces_out
            elements_out.append(el)

        doc: Dict[str, Any] = {
            "credit": "OmniSMP Procedural Blockbench Studio",
            "texture_size": [res_w, res_h],
            "textures": {"0": texture_ref, "particle": texture_ref},
            "elements": elements_out,
            "display": {k: {dk: list(dv) for dk, dv in v.items()} for k, v in display_transforms.items()},
        }
        if extra_overrides:
            doc["overrides"] = extra_overrides
        return doc


def make_animated_strip_png(
    albedo_bytes: bytes,
    emissive_bytes: bytes,
    n_frames: int = 4,
    frametime: int = 2,
) -> Tuple[bytes, bytes, bytes]:
    """Create a 4-frame vertical animated texture strip pulsing glowing pixels + .png.mcmeta."""
    albedo = np.asarray(Image.open(io.BytesIO(albedo_bytes)).convert("RGBA"), dtype=np.uint8)
    emissive = np.asarray(Image.open(io.BytesIO(emissive_bytes)).convert("RGBA"), dtype=np.uint8)
    h, w = albedo.shape[:2]
    glow_mask = emissive[:, :, 3] > 0

    gains = [0.76, 1.00, 1.24, 0.92][:n_frames]
    while len(gains) < n_frames:
        gains.append(1.0)

    albedo_frames: List[np.ndarray] = []
    emissive_frames: List[np.ndarray] = []
    for f_idx, g in enumerate(gains):
        af = albedo.copy()
        ef = emissive.copy()
        if np.any(glow_mask):
            warm = 1.0 + 0.08 * math.sin(2.0 * math.pi * f_idx / float(n_frames))
            cool = 1.0 - 0.06 * math.sin(2.0 * math.pi * f_idx / float(n_frames))
            for ch, mul in ((0, g * warm), (1, g), (2, g * cool)):
                vals = np.clip(np.round(af[glow_mask, ch].astype(np.float64) * mul), 0, 255).astype(np.uint8)
                af[glow_mask, ch] = vals
                ef[glow_mask, ch] = vals
        albedo_frames.append(af)
        emissive_frames.append(ef)

    strip_a = np.concatenate(albedo_frames, axis=0)
    strip_e = np.concatenate(emissive_frames, axis=0)
    bytes_a = pp.encode_compressed_png_bytes(Image.fromarray(strip_a, mode="RGBA"), allow_lossy_quantize=False)
    bytes_e = pp.encode_compressed_png_bytes(Image.fromarray(strip_e, mode="RGBA"), allow_lossy_quantize=False)
    mcmeta = (
        json.dumps({"animation": {"frametime": int(frametime), "interpolate": False}}, indent=2, ensure_ascii=True)
        + "\n"
    ).encode("utf-8")
    return bytes_a, bytes_e, mcmeta


# ---------------------------------------------------------------------------
# Family 1: ModelEngine Bosses & Creatures (4 Bosses)
# ---------------------------------------------------------------------------


def _build_abyssal_sovereign_boss(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "abyssal_sovereign_boss",
        accent_material="gold",
        gem_material="crimson_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-12, 0, -12], [12, 48, 12], is_hitbox=True)
    asm.add_bone("ob_torso", [0, 22, 0], parent="root")

    # Legs (y: 0..17)
    for side, sx in (("left", 1), ("right", -1)):
        b = f"{side}_leg"
        x_lo = 1.2 if sx > 0 else -7.2
        x_hi = 7.2 if sx > 0 else -1.2
        cx = 0.5 * (x_lo + x_hi)
        asm.add_bone(b, [cx, 17, 0], parent="root")
        asm.add_cube(b, f"{side}_sabaton", [x_lo - 0.4, 0, -4.4], [x_hi + 0.4, 3.0, 3.6], material="dark_steel", detail="armor_plate")
        asm.add_cube(b, f"{side}_greave", [x_lo, 3.1, -3.2], [x_hi, 11.2, 3.2], material="dark_steel", detail="armor_plate")
        asm.add_cube(b, f"{side}_knee_guard", [x_lo + 0.4, 11.3, -3.9], [x_hi - 0.4, 14.1, -3.25], material="gold")
        asm.add_cube(b, f"{side}_thigh", [x_lo + 0.2, 11.3, -3.0], [x_hi - 0.2, 17.0, 3.0], material="obsidian", detail="armor_plate")

    # Body / Torso (y: 17.1..35)
    asm.add_bone("body", [0, 17.2, 0], parent="root")
    asm.add_cube("body", "waist_belt", [-7.0, 17.2, -4.2], [7.0, 20.4, 4.2], material="obsidian", detail="armor_plate")
    asm.add_cube("body", "belt_buckle", [-2.2, 17.6, -5.0], [2.2, 20.2, -4.25], material="gold")
    asm.add_cube("body", "left_tasset", [7.15, 13.8, -3.4], [8.5, 19.6, 3.4], material="dark_steel", detail="armor_trim")
    asm.add_cube("body", "right_tasset", [-8.5, 13.8, -3.4], [-7.15, 19.6, 3.4], material="dark_steel", detail="armor_trim")
    asm.add_cube("body", "chest_cuirass", [-8.2, 20.5, -5.0], [8.2, 33.4, 5.0], material="dark_steel", detail="armor_plate")
    asm.add_cube("body", "chest_trim_top", [-8.5, 33.5, -5.2], [8.5, 35.0, 5.2], material="gold")
    asm.add_cube("body", "back_spine_ridge", [-2.0, 21.5, 5.1], [2.0, 32.5, 6.2], material="gold")

    # Glowing crimson chest core (ef_)
    asm.add_bone("ef_chest_core", [0, 27.0, -5.6], parent="body")
    asm.add_cube("ef_chest_core", "core_frame", [-3.4, 24.0, -5.55], [3.4, 30.0, -5.1], material="gold")
    asm.add_cube("ef_chest_core", "core_gem", [-2.2, 25.0, -6.35], [2.2, 29.0, -5.6], material="crimson_glow", detail="magma_core")

    # Flowing tattered crimson cape
    asm.add_bone("cape", [0, 33.4, 6.3], parent="body")
    asm.add_cube("cape", "cape_upper", [-7.2, 22.0, 6.35], [7.2, 33.4, 7.6], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("cape", "cape_mid", [-8.0, 11.4, 6.9], [8.0, 21.9, 8.1], material="crimson_cloth")
    asm.add_cube("cape", "cape_hem_l", [1.0, 4.0, 7.3], [7.6, 11.3, 8.4], material="velvet")
    asm.add_cube("cape", "cape_hem_r", [-7.6, 4.0, 7.3], [-1.0, 11.3, 8.4], material="velvet")
    asm.add_cube("cape", "cape_gold_border", [-6.6, 32.0, 7.65], [6.6, 33.3, 8.2], material="gold")

    # Head & Crown Horns (h_head)
    asm.add_bone("h_head", [0, 35.1, 0], parent="body")
    asm.add_cube("h_head", "helm_skull", [-4.6, 35.2, -4.6], [4.6, 44.2, 4.6], material="obsidian", detail="visor_face")
    asm.add_cube("h_head", "crown_band", [-4.9, 44.3, -4.9], [4.9, 45.8, 4.9], material="gold")
    asm.add_cube("h_head", "crown_spire_mid", [-1.2, 45.9, -4.6], [1.2, 49.4, -2.6], material="gold")
    asm.add_cube("h_head", "horn_l_base", [4.8, 41.2, -1.6], [8.8, 44.0, 1.6], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_l_tip", [7.6, 44.1, -1.3], [10.4, 50.2, 1.3], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_r_base", [-8.8, 41.2, -1.6], [-4.8, 44.0, 1.6], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_r_tip", [-10.4, 44.1, -1.3], [-7.6, 50.2, 1.3], material="horn_dark", detail="horn_carved")

    # Left Arm (shielded gauntlet)
    asm.add_bone("left_arm", [11.2, 31.6, 0], parent="body")
    asm.add_cube("left_arm", "l_pauldron", [8.7, 29.8, -5.0], [15.4, 35.6, 5.0], material="obsidian", detail="armor_plate")
    asm.add_cube("left_arm", "l_pauldron_crest", [11.0, 35.7, -3.4], [14.6, 37.8, 3.4], material="gold")
    asm.add_cube("left_arm", "l_upper_arm", [9.2, 22.8, -2.8], [14.2, 29.6, 2.8], material="dark_steel", detail="armor_plate")
    asm.add_cube("left_arm", "l_gauntlet", [8.9, 15.2, -3.2], [14.5, 22.6, 3.2], material="dark_steel", detail="armor_trim")
    asm.add_cube("left_arm", "l_knuckle_glow", [9.6, 15.8, -3.9], [13.8, 18.2, -3.25], material="crimson_glow")

    # Right Arm + Greatsword
    asm.add_bone("right_arm", [-11.2, 31.6, 0], parent="body")
    asm.add_cube("right_arm", "r_pauldron", [-15.4, 29.8, -5.0], [-8.7, 35.6, 5.0], material="obsidian", detail="armor_plate")
    asm.add_cube("right_arm", "r_pauldron_crest", [-14.6, 35.7, -3.4], [-11.0, 37.8, 3.4], material="gold")
    asm.add_cube("right_arm", "r_upper_arm", [-14.2, 22.8, -2.8], [-9.2, 29.6, 2.8], material="dark_steel", detail="armor_plate")
    asm.add_cube("right_arm", "r_gauntlet", [-14.5, 15.2, -3.2], [-8.9, 22.6, 3.2], material="dark_steel", detail="armor_trim")

    asm.add_bone("sword", [-11.7, 17.5, -3.4], parent="right_arm")
    asm.add_cube("sword", "sw_pommel", [-12.9, 16.3, 3.5], [-10.5, 18.7, 5.9], material="gold")
    asm.add_cube("sword", "sw_grip", [-12.5, 16.7, -8.5], [-10.9, 18.3, -3.4], material="leather", detail="grip_wrap")
    asm.add_cube("sword", "sw_guard", [-16.2, 15.8, -11.0], [-7.2, 19.2, -8.6], material="gold", detail="armor_trim")
    asm.add_cube("sword", "sw_guard_gem", [-12.6, 19.25, -10.6], [-10.8, 20.4, -9.0], material="crimson_glow")
    asm.add_cube("sword", "sw_blade_base", [-14.0, 16.6, -24.0], [-9.4, 18.4, -11.1], material="steel", detail="blade_rune")
    asm.add_cube("sword", "sw_blade_mid", [-13.6, 16.8, -36.5], [-9.8, 18.2, -24.1], material="steel", detail="blade_rune")
    asm.add_cube("sword", "sw_blade_tip", [-12.7, 17.0, -43.0], [-10.7, 18.0, -36.6], material="crimson_glow", detail="blade_edge")

    # VFX Crescent Slash Arc (well clear of body/sword in rest pose, scale=0 in idle)
    asm.add_bone("vfx_slash_arc", [0, 24.0, -18.0], parent="root")
    asm.add_cube("vfx_slash_arc", "vfx_arc_1", [-19.0, 27.5, -24.5], [-11.5, 29.8, -22.8], material="gold_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_2", [-11.0, 24.5, -27.5], [-2.5, 27.5, -25.6], material="crimson_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_3", [-2.0, 21.5, -29.0], [7.0, 24.8, -27.0], material="crimson_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_4", [7.5, 18.2, -27.5], [15.5, 21.2, -25.6], material="gold_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_5", [16.0, 15.2, -24.5], [21.5, 17.6, -22.8], material="crimson_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.1, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (2, -5, 0), "catmullrom"),
                ("rotation", 1.0, (-3, 6, 0), "catmullrom"),
                ("rotation", 2.0, (2, -5, 0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (-12, 0, -4), "catmullrom"),
                ("rotation", 1.0, (-18, 0, -6), "catmullrom"),
                ("rotation", 2.0, (-12, 0, -4), "catmullrom"),
            ],
            "left_arm": [
                ("rotation", 0.0, (-6, 0, 5), "catmullrom"),
                ("rotation", 1.0, (-10, 0, 8), "catmullrom"),
                ("rotation", 2.0, (-6, 0, 5), "catmullrom"),
            ],
            "cape": [
                ("rotation", 0.0, (6, 0, 0), "catmullrom"),
                ("rotation", 1.0, (14, 0, 0), "catmullrom"),
                ("rotation", 2.0, (6, 0, 0), "catmullrom"),
            ],
            "vfx_slash_arc": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 2.0, (0, 0, 0), "linear"),
            ],
        },
    )

    asm.add_animation(
        "attack", "once", 1.6,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-12, -32, 0), "catmullrom"),
                ("rotation", 0.85, (20, 38, 0), "catmullrom"),
                ("rotation", 1.25, (12, 26, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (-12, 0, -4), "catmullrom"),
                ("rotation", 0.45, (-125, -18, -22), "catmullrom"),
                ("rotation", 0.80, (48, 28, 12), "catmullrom"),
                ("rotation", 1.20, (32, 16, 6), "catmullrom"),
                ("rotation", 1.6, (-12, 0, -4), "catmullrom"),
            ],
            "left_arm": [
                ("rotation", 0.0, (-6, 0, 5), "catmullrom"),
                ("rotation", 0.45, (-32, 15, 22), "catmullrom"),
                ("rotation", 0.85, (28, -18, 14), "catmullrom"),
                ("rotation", 1.6, (-6, 0, 5), "catmullrom"),
            ],
            "cape": [
                ("rotation", 0.0, (6, 0, 0), "catmullrom"),
                ("rotation", 0.50, (24, 10, 0), "catmullrom"),
                ("rotation", 0.90, (36, -16, 0), "catmullrom"),
                ("rotation", 1.6, (6, 0, 0), "catmullrom"),
            ],
            "vfx_slash_arc": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.55, (0, 0, 0), "linear"),
                ("scale", 0.72, (1.15, 1.15, 1.15), "linear"),
                ("scale", 1.05, (1.05, 1.05, 1.05), "linear"),
                ("scale", 1.22, (0, 0, 0), "linear"),
                ("scale", 1.6, (0, 0, 0), "linear"),
                ("rotation", 0.55, (0, -28, -24), "linear"),
                ("rotation", 1.05, (0, 26, 18), "linear"),
            ],
        },
    )
    return asm


def _build_infernal_elder_dragon(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "infernal_elder_dragon",
        accent_material="gold",
        gem_material="magma_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-18, 0, -18], [18, 34, 18], is_hitbox=True)
    asm.add_bone("ob_body", [0, 16, 0], parent="root")

    # Quadruped Torso (y: 11..23, z: -12..14)
    asm.add_bone("body", [0, 16, 2], parent="root")
    asm.add_cube("body", "chest_core", [-7.0, 12.0, -12.0], [7.0, 23.0, 1.0], material="dragon_scale", detail="dragon_body")
    asm.add_cube("body", "chest_magma_ribs", [-5.4, 11.1, -11.0], [5.4, 11.95, 0.0], material="magma_glow", detail="magma_core")
    asm.add_cube("body", "hind_torso", [-6.0, 12.6, 1.1], [6.0, 22.0, 14.0], material="dragon_scale", detail="dragon_body")
    asm.add_cube("body", "belly_plate", [-4.6, 11.8, 1.5], [4.6, 12.55, 13.0], material="dragon_belly")

    # Magma spine plates (ef_)
    asm.add_bone("ef_magma_spine", [0, 23.1, 0], parent="body")
    for idx, z0 in enumerate((-10.5, -5.5, -0.5, 4.5, 9.5)):
        asm.add_cube(
            "ef_magma_spine",
            f"spine_plate_{idx}",
            [-1.2, 23.1, z0],
            [1.2, 26.2 - idx * 0.2, z0 + 3.2],
            material="magma_glow" if idx % 2 == 0 else "horn_dark",
            detail="horn_carved" if idx % 2 else "magma_core",
        )

    # 4 Articulated Clawed Legs
    leg_defs = [
        ("fl_leg", 7.3, 12.3, -10.0, -5.0),
        ("fr_leg", -12.3, -7.3, -10.0, -5.0),
        ("bl_leg", 6.3, 11.3, 6.5, 11.5),
        ("br_leg", -11.3, -6.3, 6.5, 11.5),
    ]
    for lname, x0, x1, z0, z1 in leg_defs:
        cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        asm.add_bone(lname, [cx, 15.0, cz], parent="body")
        asm.add_cube(lname, f"{lname}_upper", [x0, 7.6, z0], [x1, 16.5, z1], material="dragon_scale", detail="scales")
        asm.add_cube(lname, f"{lname}_lower", [x0 + 0.4, 2.2, z0 + 0.4], [x1 - 0.4, 7.5, z1 - 0.4], material="obsidian", detail="scales")
        asm.add_cube(lname, f"{lname}_foot", [x0 - 0.2, 0.0, z0 - 1.4], [x1 + 0.2, 2.1, z1 + 0.2], material="horn_dark")

    # Articulated 2-Segment Neck -> Head -> Hinged Jaw
    asm.add_bone("neck_1", [0, 20.0, -12.2], parent="body")
    asm.add_cube("neck_1", "neck_seg_1", [-4.0, 17.5, -19.5], [4.0, 24.5, -12.2], material="dragon_scale", detail="dragon_body")
    asm.add_cube("neck_1", "neck_crest_1", [-0.9, 24.6, -18.5], [0.9, 27.4, -14.0], material="magma_glow")

    asm.add_bone("neck_2", [0, 23.0, -19.7], parent="neck_1")
    asm.add_cube("neck_2", "neck_seg_2", [-3.5, 21.0, -26.2], [3.5, 27.2, -19.7], material="dragon_scale", detail="dragon_body")

    asm.add_bone("h_head", [0, 25.0, -26.4], parent="neck_2")
    asm.add_cube("h_head", "skull_main", [-4.6, 22.8, -34.2], [4.6, 30.2, -26.4], material="dragon_scale", detail="dragon_head")
    asm.add_cube("h_head", "snout_upper", [-3.6, 24.5, -41.4], [3.6, 28.4, -34.3], material="dragon_scale", detail="dragon_snout_upper")
    asm.add_cube("h_head", "horn_l_a", [2.6, 30.3, -30.5], [5.2, 33.8, -25.0], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_l_b", [3.8, 33.9, -27.0], [6.0, 38.2, -21.0], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_r_a", [-5.2, 30.3, -30.5], [-2.6, 33.8, -25.0], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "horn_r_b", [-6.0, 33.9, -27.0], [-3.8, 38.2, -21.0], material="horn_dark", detail="horn_carved")
    asm.add_cube("h_head", "fang_l", [2.2, 23.4, -40.8], [3.2, 24.45, -39.6], material="ivory")
    asm.add_cube("h_head", "fang_r", [-3.2, 23.4, -40.8], [-2.2, 24.45, -39.6], material="ivory")

    asm.add_bone("jaw", [0, 22.6, -34.0], parent="h_head")
    asm.add_cube("jaw", "lower_jaw", [-3.3, 20.6, -40.8], [3.3, 22.6, -33.2], material="dragon_belly", detail="dragon_snout_lower")

    # Swept Articulated Wings (inner + outer per side, well clear of legs/body)
    for side, sgn in (("left", 1), ("right", -1)):
        wi = f"{side}_wing_inner"
        wo = f"{side}_wing_outer"
        x_base = 7.4 if sgn > 0 else -7.4
        asm.add_bone(wi, [x_base, 22.5, -6.5], parent="body")
        x_in0, x_in1 = (7.4, 21.0) if sgn > 0 else (-21.0, -7.4)
        asm.add_cube(wi, f"{side}_wing_arm", [x_in0, 22.0, -8.0], [x_in1, 24.8, -5.2], material="horn_dark", detail="horn_carved")
        asm.add_cube(wi, f"{side}_wing_web_in", [x_in0 + (0.4 if sgn > 0 else 0.0), 17.0, -5.1], [x_in1 - (0.0 if sgn > 0 else 0.4), 23.6, 6.0], material="crimson_cloth", detail="wing_membrane")

        x_out_piv = 21.2 if sgn > 0 else -21.2
        asm.add_bone(wo, [x_out_piv, 23.4, -6.6], parent=wi)
        x_out0, x_out1 = (21.2, 36.0) if sgn > 0 else (-36.0, -21.2)
        asm.add_cube(wo, f"{side}_wing_spar", [x_out0, 22.8, -7.8], [x_out1, 25.0, -5.6], material="horn_dark")
        asm.add_cube(wo, f"{side}_wing_web_out", [x_out0, 17.5, -5.5], [x_out1, 23.8, 4.5], material="crimson_cloth", detail="wing_membrane")
        x_claw0, x_claw1 = (20.2, 22.4) if sgn > 0 else (-22.4, -20.2)
        asm.add_cube(wo, f"{side}_wing_claw", [x_claw0, 25.1, -9.8], [x_claw1, 27.6, -7.85], material="ivory")

    # 3-Segment Articulated Spiked Tail
    asm.add_bone("tail_1", [0, 17.0, 14.2], parent="body")
    asm.add_cube("tail_1", "tail_seg_1", [-4.2, 13.8, 14.2], [4.2, 20.0, 23.0], material="dragon_scale", detail="scales")
    asm.add_bone("tail_2", [0, 16.5, 23.2], parent="tail_1")
    asm.add_cube("tail_2", "tail_seg_2", [-3.0, 14.4, 23.2], [3.0, 19.0, 31.5], material="dragon_scale", detail="scales")
    asm.add_bone("tail_3", [0, 16.2, 31.7], parent="tail_2")
    asm.add_cube("tail_3", "tail_seg_3", [-1.8, 14.8, 31.7], [1.8, 18.0, 39.5], material="obsidian")
    asm.add_cube("tail_3", "tail_spade", [-4.0, 15.6, 39.6], [4.0, 17.2, 44.5], material="magma_glow")

    # Multi-stage Fire Breath VFX (sculpted volumetric flame plumes ahead of jaw)
    asm.add_bone("vfx_fire_core", [0, 23.5, -42.5], parent="h_head")
    asm.add_cube("vfx_fire_core", "fire_core_jet", [-1.8, 22.0, -51.5], [1.8, 25.2, -42.5], material="fire_core", detail="vfx_energy")

    asm.add_bone("vfx_fire_mid", [0, 23.5, -52.2], parent="h_head")
    asm.add_cube("vfx_fire_mid", "fire_mid_core", [-2.8, 21.0, -64.0], [2.8, 26.2, -52.2], material="fire_mid", detail="vfx_energy")
    asm.add_cube("vfx_fire_mid", "fire_mid_lick_u", [-1.6, 26.3, -62.5], [1.6, 28.4, -55.0], material="fire_core", detail="vfx_energy")
    asm.add_cube("vfx_fire_mid", "fire_mid_lick_d", [-1.6, 18.8, -62.5], [1.6, 20.9, -55.0], material="fire_tip", detail="vfx_energy")

    asm.add_bone("vfx_fire_tip", [0, 23.5, -64.8], parent="h_head")
    asm.add_cube("vfx_fire_tip", "fire_tip_center", [-3.2, 20.6, -75.5], [3.2, 26.6, -64.8], material="fire_mid", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_l", [3.3, 21.6, -73.0], [5.8, 25.6, -66.2], material="fire_tip", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_r", [-5.8, 21.6, -73.0], [-3.3, 25.6, -66.2], material="fire_tip", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_spear", [-1.8, 22.0, -81.5], [1.8, 25.2, -75.6], material="fire_tip", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 1.2, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "left_wing_inner": [("rotation", 0.0, (0, 0, 14), "catmullrom"), ("rotation", 1.0, (0, 0, 28), "catmullrom"), ("rotation", 2.0, (0, 0, 14), "catmullrom")],
            "right_wing_inner": [("rotation", 0.0, (0, 0, -14), "catmullrom"), ("rotation", 1.0, (0, 0, -28), "catmullrom"), ("rotation", 2.0, (0, 0, -14), "catmullrom")],
            "neck_1": [("rotation", 0.0, (-4, -4, 0), "catmullrom"), ("rotation", 1.0, (4, 4, 0), "catmullrom"), ("rotation", 2.0, (-4, -4, 0), "catmullrom")],
            "tail_1": [("rotation", 0.0, (0, -10, 0), "catmullrom"), ("rotation", 1.0, (0, 10, 0), "catmullrom"), ("rotation", 2.0, (0, -10, 0), "catmullrom")],
            "tail_2": [("rotation", 0.0, (0, -14, 0), "catmullrom"), ("rotation", 1.0, (0, 14, 0), "catmullrom"), ("rotation", 2.0, (0, -14, 0), "catmullrom")],
            "vfx_fire_core": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_fire_mid": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_fire_tip": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
        },
    )

    asm.add_animation(
        "attack", "once", 2.4,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (-16, 0, 0), "catmullrom"),
                ("rotation", 1.7, (-12, 0, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "left_wing_inner": [
                ("rotation", 0.0, (0, 0, 14), "catmullrom"),
                ("rotation", 0.5, (0, -12, 42), "catmullrom"),
                ("rotation", 1.7, (0, -8, 36), "catmullrom"),
                ("rotation", 2.4, (0, 0, 14), "catmullrom"),
            ],
            "right_wing_inner": [
                ("rotation", 0.0, (0, 0, -14), "catmullrom"),
                ("rotation", 0.5, (0, 12, -42), "catmullrom"),
                ("rotation", 1.7, (0, 8, -36), "catmullrom"),
                ("rotation", 2.4, (0, 0, -14), "catmullrom"),
            ],
            "neck_1": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (-18, 0, 0), "catmullrom"),
                ("rotation", 1.1, (8, -14, 0), "catmullrom"),
                ("rotation", 1.6, (8, 14, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "jaw": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (48, 0, 0), "catmullrom"),
                ("rotation", 1.80, (44, 0, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "vfx_fire_core": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.48, (0, 0, 0), "linear"),
                ("scale", 0.65, (1.0, 1.0, 1.0), "linear"),
                ("scale", 1.25, (1.25, 1.25, 1.15), "linear"),
                ("scale", 1.85, (0, 0, 0), "linear"),
                ("scale", 2.4, (0, 0, 0), "linear"),
            ],
            "vfx_fire_mid": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.60, (0, 0, 0), "linear"),
                ("scale", 0.80, (1.0, 1.0, 1.0), "linear"),
                ("scale", 1.35, (1.25, 1.25, 1.2), "linear"),
                ("scale", 1.95, (0, 0, 0), "linear"),
                ("scale", 2.4, (0, 0, 0), "linear"),
            ],
            "vfx_fire_tip": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.74, (0, 0, 0), "linear"),
                ("scale", 0.96, (1.0, 1.0, 1.0), "linear"),
                ("scale", 1.50, (1.25, 1.25, 1.25), "linear"),
                ("scale", 2.08, (0, 0, 0), "linear"),
                ("scale", 2.4, (0, 0, 0), "linear"),
            ],
        },
    )
    return asm


def _build_crystal_colossus_boss(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "crystal_colossus_boss",
        accent_material="gold",
        gem_material="amethyst_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-15, 0, -15], [15, 44, 15], is_hitbox=True)
    asm.add_bone("ob_core", [0, 24, 0], parent="root")

    # Pillar Legs
    for side, sx in (("left", 1), ("right", -1)):
        b = f"{side}_leg"
        x0, x1 = (2.0, 10.0) if sx > 0 else (-10.0, -2.0)
        asm.add_bone(b, [0.5 * (x0 + x1), 15.0, 0], parent="root")
        asm.add_cube(b, f"{side}_foot", [x0 - 0.6, 0, -5.2], [x1 + 0.6, 4.2, 5.2], material="basalt", detail="pedestal_stone")
        asm.add_cube(b, f"{side}_shin", [x0, 4.3, -4.4], [x1, 14.8, 4.4], material="basalt", detail="pedestal_stone")
        asm.add_cube(b, f"{side}_knee_crys", [x0 + 1.8, 9.0, -5.3], [x1 - 1.8, 13.0, -4.45], material="amethyst_glow")

    # Monolithic Torso
    asm.add_bone("body", [0, 15.0, 0], parent="root")
    asm.add_cube("body", "pelvis_block", [-8.5, 15.0, -5.0], [8.5, 19.8, 5.0], material="basalt", detail="pedestal_stone")
    asm.add_cube("body", "torso_back", [-11.5, 20.0, 0.5], [11.5, 35.5, 7.5], material="basalt", detail="pedestal_stone")
    asm.add_cube("body", "torso_left_rib", [4.8, 20.0, -6.5], [11.5, 35.5, 0.4], material="obsidian", detail="armor_plate")
    asm.add_cube("body", "torso_right_rib", [-11.5, 20.0, -6.5], [-4.8, 35.5, 0.4], material="obsidian", detail="armor_plate")
    asm.add_cube("body", "torso_brow_bar", [-11.8, 32.0, -7.2], [11.8, 36.2, -6.55], material="basalt", detail="rune_pillar")
    asm.add_cube("body", "back_crystal_1", [-3.0, 35.6, 2.0], [3.0, 42.5, 6.2], material="amethyst_glow")
    asm.add_cube("body", "back_crystal_2", [5.2, 35.6, 2.5], [9.0, 40.4, 5.8], material="amethyst_glow")
    asm.add_cube("body", "back_crystal_3", [-9.0, 35.6, 2.5], [-5.2, 40.4, 5.8], material="amethyst_glow")

    # Recessed Glowing Amethyst Core (ef_core)
    asm.add_bone("ef_core", [0, 26.0, -3.0], parent="body")
    asm.add_cube("ef_core", "core_crystal_main", [-3.8, 22.0, -5.8], [3.8, 30.2, -0.2], material="amethyst_glow", detail="magma_core")

    # Monolith Head (h_head)
    asm.add_bone("h_head", [0, 36.2, -1.5], parent="body")
    asm.add_cube("h_head", "head_monolith", [-4.6, 36.3, -5.6], [4.6, 44.0, 1.4], material="basalt", detail="visor_face")
    asm.add_cube("h_head", "head_crest", [-1.6, 44.1, -4.4], [1.6, 48.2, -1.2], material="amethyst_glow")

    # Floating Shoulder Crystals
    asm.add_bone("left_crystal_float", [16.5, 39.5, 0], parent="body")
    asm.add_cube("left_crystal_float", "l_float_shard_a", [14.2, 37.2, -2.2], [18.8, 43.2, 2.2], material="amethyst_glow")
    asm.add_cube("left_crystal_float", "l_float_shard_b", [15.4, 43.3, -1.2], [17.6, 46.2, 1.2], material="cyan_glow")

    asm.add_bone("right_crystal_float", [-16.5, 39.5, 0], parent="body")
    asm.add_cube("right_crystal_float", "r_float_shard_a", [-18.8, 37.2, -2.2], [-14.2, 43.2, 2.2], material="amethyst_glow")
    asm.add_cube("right_crystal_float", "r_float_shard_b", [-17.6, 43.3, -1.2], [-15.4, 46.2, 1.2], material="cyan_glow")

    # Heavy Basalt Gauntlet Arms
    for side, sx in (("left", 1), ("right", -1)):
        b = f"{side}_arm"
        x0, x1 = (12.2, 20.6) if sx > 0 else (-20.6, -12.2)
        cx = 0.5 * (x0 + x1)
        asm.add_bone(b, [cx, 32.5, 0], parent="body")
        asm.add_cube(b, f"{side}_shoulder_boulder", [x0, 28.0, -4.8], [x1, 35.2, 4.8], material="basalt", detail="pedestal_stone")
        asm.add_cube(b, f"{side}_upper_arm", [x0 + 1.0, 20.0, -3.6], [x1 - 1.0, 27.9, 3.6], material="obsidian")
        asm.add_cube(b, f"{side}_gauntlet_heavy", [x0 - 0.8, 8.2, -5.2], [x1 + 0.8, 19.8, 5.2], material="basalt", detail="armor_plate")
        asm.add_cube(b, f"{side}_knuckle_crystal", [x0 + 1.0, 9.2, -6.1], [x1 - 1.0, 14.8, -5.25], material="amethyst_glow")

    # 3 Ground Eruption Spikes (clear in front, scale=0 in idle)
    spike_pos = [
        ("vfx_crystal_spike_1", -11.0, -19.0, 14.0),
        ("vfx_crystal_spike_2", 0.0, -25.0, 18.0),
        ("vfx_crystal_spike_3", 11.0, -19.0, 14.0),
    ]
    for sname, sx, sz, sh in spike_pos:
        asm.add_bone(sname, [sx, 0.0, sz], parent="root")
        asm.add_cube(sname, f"{sname}_base", [sx - 3.0, 0.0, sz - 3.0], [sx + 3.0, sh * 0.55, sz + 3.0], material="amethyst_glow", detail="vfx_energy")
        asm.add_cube(sname, f"{sname}_tip", [sx - 1.8, sh * 0.56, sz - 1.8], [sx + 1.8, sh, sz + 1.8], material="cyan_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 1.0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "left_crystal_float": [
                ("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 3.0, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"), ("rotation", 2.0, (0, 180, 0), "linear"),
            ],
            "right_crystal_float": [
                ("position", 0.0, (0, 2.5, 0), "catmullrom"), ("position", 1.0, (0, -0.5, 0), "catmullrom"), ("position", 2.0, (0, 2.5, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"), ("rotation", 2.0, (0, -180, 0), "linear"),
            ],
            "vfx_crystal_spike_1": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_crystal_spike_2": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_crystal_spike_3": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
        },
    )

    asm.add_animation(
        "attack", "once", 2.2,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-16, 0, 0), "catmullrom"),
                ("rotation", 0.90, (28, 0, 0), "catmullrom"),
                ("rotation", 1.55, (20, 0, 0), "catmullrom"),
                ("rotation", 2.2, (0, 0, 0), "catmullrom"),
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.55, (0, 2.0, 0), "catmullrom"),
                ("position", 0.90, (0, -5.0, -2.0), "catmullrom"),
                ("position", 2.2, (0, 0, 0), "catmullrom"),
            ],
            "left_arm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-145, 0, 12), "catmullrom"),
                ("rotation", 0.90, (32, 0, -6), "catmullrom"),
                ("rotation", 1.60, (24, 0, -4), "catmullrom"),
                ("rotation", 2.2, (0, 0, 0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-145, 0, -12), "catmullrom"),
                ("rotation", 0.90, (32, 0, 6), "catmullrom"),
                ("rotation", 1.60, (24, 0, 4), "catmullrom"),
                ("rotation", 2.2, (0, 0, 0), "catmullrom"),
            ],
            "vfx_crystal_spike_1": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.85, (0, 0, 0), "linear"),
                ("scale", 1.05, (1.0, 1.15, 1.0), "linear"),
                ("scale", 1.60, (1.0, 1.0, 1.0), "linear"),
                ("scale", 1.90, (0, 0, 0), "linear"),
                ("scale", 2.2, (0, 0, 0), "linear"),
            ],
            "vfx_crystal_spike_2": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 1.00, (0, 0, 0), "linear"),
                ("scale", 1.20, (1.1, 1.25, 1.1), "linear"),
                ("scale", 1.75, (1.0, 1.0, 1.0), "linear"),
                ("scale", 2.02, (0, 0, 0), "linear"),
                ("scale", 2.2, (0, 0, 0), "linear"),
            ],
            "vfx_crystal_spike_3": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 1.12, (0, 0, 0), "linear"),
                ("scale", 1.32, (1.0, 1.15, 1.0), "linear"),
                ("scale", 1.85, (1.0, 1.0, 1.0), "linear"),
                ("scale", 2.12, (0, 0, 0), "linear"),
                ("scale", 2.2, (0, 0, 0), "linear"),
            ],
        },
    )
    return asm


def _build_soul_reaper_wraith(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "soul_reaper_wraith",
        accent_material="gold",
        gem_material="teal_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-10, 0, -10], [10, 42, 10], is_hitbox=True)
    asm.add_bone("ob_wraith", [0, 22, 0], parent="root")

    asm.add_bone("body", [0, 18.0, 0], parent="root")
    # Floating cloak tail
    asm.add_bone("cloak_tail", [0, 17.5, 0], parent="body")
    asm.add_cube("cloak_tail", "cloak_mid", [-5.8, 10.0, -4.2], [5.8, 17.5, 4.2], material="dark_cloak")
    asm.add_cube("cloak_tail", "cloak_tatter_c", [-3.2, 4.2, -3.2], [3.2, 9.9, 3.2], material="obsidian")
    asm.add_cube("cloak_tail", "cloak_tatter_l", [3.4, 5.8, -2.5], [5.6, 9.9, 2.5], material="dark_cloak")
    asm.add_cube("cloak_tail", "cloak_tatter_r", [-5.6, 5.8, -2.5], [-3.4, 9.9, 2.5], material="dark_cloak")

    # Spectral torso + exposed luminous ribcage (ef_ribs)
    asm.add_cube("body", "torso_spine", [-3.0, 17.6, 0.2], [3.0, 28.9, 4.4], material="dark_cloak")
    asm.add_cube("body", "mantle_collar", [-7.5, 29.0, -4.8], [7.5, 32.0, 4.8], material="obsidian", detail="armor_trim")
    asm.add_cube("body", "clasp_gold", [-2.2, 29.4, -5.5], [2.2, 31.6, -4.85], material="gold")

    asm.add_bone("ef_ribs", [0, 23.5, -2.2], parent="body")
    asm.add_cube("ef_ribs", "soul_core", [-2.2, 21.0, -2.5], [2.2, 27.2, 0.1], material="teal_glow", detail="magma_core")
    for idx, y0 in enumerate((19.5, 22.5, 25.5)):
        asm.add_cube("ef_ribs", f"rib_l_{idx}", [2.4, y0, -3.6], [5.2, y0 + 1.6, 0.0], material="bone")
        asm.add_cube("ef_ribs", f"rib_r_{idx}", [-5.2, y0, -3.6], [-2.4, y0 + 1.6, 0.0], material="bone")

    # Pointed Cowl Hood (h_head)
    asm.add_bone("h_head", [0, 32.1, 0], parent="body")
    asm.add_cube("h_head", "hood_main", [-4.6, 32.2, -4.6], [4.6, 40.4, 4.6], material="dark_cloak", detail="skull_hood")
    asm.add_cube("h_head", "hood_peak_1", [-3.4, 40.5, -2.5], [3.4, 43.2, 5.2], material="obsidian")
    asm.add_cube("h_head", "hood_peak_2", [-2.0, 41.2, 5.3], [2.0, 43.6, 8.6], material="dark_cloak")

    # Left Arm + Soul Lantern
    asm.add_bone("left_arm", [8.5, 30.0, 0], parent="body")
    asm.add_cube("left_arm", "l_sleeve", [7.6, 20.0, -2.8], [12.0, 31.0, 2.8], material="dark_cloak")
    asm.add_cube("left_arm", "l_hand", [8.2, 17.5, -4.4], [11.4, 19.9, -0.8], material="bone")
    asm.add_bone("lantern", [9.8, 17.4, -3.6], parent="left_arm")
    asm.add_cube("lantern", "lan_chain", [9.4, 14.8, -4.0], [10.2, 17.3, -3.2], material="gold")
    asm.add_cube("lantern", "lan_cap", [8.0, 13.6, -5.4], [11.6, 14.7, -1.8], material="brass")
    asm.add_cube("lantern", "lan_flame", [8.4, 9.6, -5.0], [11.2, 13.5, -2.2], material="teal_glow", detail="magma_core")
    asm.add_cube("lantern", "lan_base", [8.0, 8.4, -5.4], [11.6, 9.5, -1.8], material="brass")

    # Right Arm + Oversized Crescent Scythe
    asm.add_bone("right_arm", [-8.5, 30.0, 0], parent="body")
    asm.add_cube("right_arm", "r_sleeve", [-12.0, 20.0, -2.8], [-7.6, 31.0, 2.8], material="dark_cloak")
    asm.add_cube("right_arm", "r_hand", [-11.4, 17.5, -4.4], [-8.2, 19.9, -0.8], material="bone")

    asm.add_bone("scythe", [-9.8, 18.5, -3.9], parent="right_arm")
    asm.add_cube("scythe", "sc_shaft_low", [-10.7, 5.0, -4.8], [-8.9, 17.4, -3.0], material="dark_oak", detail="grip_wrap")
    asm.add_cube("scythe", "sc_shaft_hi", [-10.7, 20.0, -4.8], [-8.9, 41.5, -3.0], material="dark_oak", detail="grip_wrap")
    asm.add_cube("scythe", "sc_collar", [-11.4, 41.6, -5.6], [-8.2, 44.6, -2.2], material="gold")
    asm.add_cube("scythe", "sc_blade_1", [-10.8, 41.8, -15.4], [-8.8, 45.2, -5.7], material="steel", detail="blade_rune")
    asm.add_cube("scythe", "sc_blade_2", [-10.6, 37.8, -23.1], [-9.0, 42.0, -15.5], material="steel", detail="blade_edge")
    asm.add_cube("scythe", "sc_blade_tip", [-10.4, 32.0, -27.1], [-9.2, 37.7, -23.2], material="teal_glow", detail="blade_edge")
    asm.add_cube("scythe", "sc_edge_glow", [-10.4, 40.8, -15.1], [-9.2, 41.7, -6.1], material="teal_glow")

    # Orbiting Spectral Slash Ring (vfx_reap_ring)
    asm.add_bone("vfx_reap_ring", [0, 22.0, 0], parent="root")
    ring_segs = [
        ("vfx_r1", [-18.0, 20.8, -24.5], [-6.0, 23.2, -22.0]),
        ("vfx_r2", [6.0, 20.8, -24.5], [18.0, 23.2, -22.0]),
        ("vfx_r3", [22.0, 20.8, -12.0], [24.5, 23.2, 12.0]),
        ("vfx_r4", [6.0, 20.8, 22.0], [18.0, 23.2, 24.5]),
        ("vfx_r5", [-18.0, 20.8, 22.0], [-6.0, 23.2, 24.5]),
        ("vfx_r6", [-24.5, 20.8, -12.0], [-22.0, 23.2, 12.0]),
    ]
    for rname, fxyz, txyz in ring_segs:
        asm.add_cube("vfx_reap_ring", rname, fxyz, txyz, material="teal_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 2.8, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "cloak_tail": [("rotation", 0.0, (6, 0, 0), "catmullrom"), ("rotation", 1.0, (16, 0, 0), "catmullrom"), ("rotation", 2.0, (6, 0, 0), "catmullrom")],
            "lantern": [("rotation", 0.0, (-8, 0, 6), "catmullrom"), ("rotation", 1.0, (8, 0, -6), "catmullrom"), ("rotation", 2.0, (-8, 0, 6), "catmullrom")],
            "vfx_reap_ring": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
        },
    )

    asm.add_animation(
        "attack", "once", 1.8,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 0.35, (10, -45, 0), "catmullrom"),
                ("rotation", 1.25, (14, 360, 0), "linear"),
                ("rotation", 1.8, (0, 360, 0), "catmullrom"),
            ],
            "right_arm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.35, (-55, -25, -45), "catmullrom"),
                ("rotation", 1.25, (-70, 25, -80), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "vfx_reap_ring": [
                ("scale", 0.0, (0, 0, 0), "linear"),
                ("scale", 0.35, (0, 0, 0), "linear"),
                ("scale", 0.55, (1.15, 1.15, 1.15), "linear"),
                ("scale", 1.30, (1.10, 1.10, 1.10), "linear"),
                ("scale", 1.55, (0, 0, 0), "linear"),
                ("scale", 1.8, (0, 0, 0), "linear"),
                ("rotation", 0.35, (0, 0, 0), "linear"),
                ("rotation", 1.55, (0, 540, 0), "linear"),
            ],
        },
    )
    return asm


# ---------------------------------------------------------------------------
# Family 2: Animated 3D Weapons & Tools (4 Assets, valid MC [-16, 32])
# ---------------------------------------------------------------------------


def _build_solaris_greatsword_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "solaris_greatsword_3d",
        accent_material="gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("weapon", [8, 4, 8], parent="root")
    # Vertical sculpted greatsword strictly in [-16, 32]
    asm.add_cube("weapon", "pommel_base", [6.6, -7.0, 6.6], [9.4, -4.6, 9.4], material="gold")
    asm.add_cube("weapon", "pommel_gem", [7.2, -8.4, 7.2], [8.8, -7.1, 8.8], material="gold_glow")
    asm.add_cube("weapon", "grip_lower", [7.1, -4.5, 7.1], [8.9, -0.5, 8.9], material="leather", detail="grip_wrap")
    asm.add_cube("weapon", "grip_ring", [6.8, -0.4, 6.8], [9.2, 0.8, 9.2], material="gold")
    asm.add_cube("weapon", "grip_upper", [7.1, 0.9, 7.1], [8.9, 4.4, 8.9], material="leather", detail="grip_wrap")

    # Winged crossguard
    asm.add_cube("weapon", "guard_center", [4.8, 4.5, 6.4], [11.2, 7.2, 9.6], material="gold", detail="armor_trim")
    asm.add_cube("weapon", "guard_core_f", [7.0, 5.0, 5.8], [9.0, 6.7, 6.35], material="crimson_glow")
    asm.add_cube("weapon", "guard_core_b", [7.0, 5.0, 9.65], [9.0, 6.7, 10.2], material="crimson_glow")
    asm.add_cube("weapon", "guard_wing_l1", [11.3, 5.0, 6.8], [14.2, 7.0, 9.2], material="gold")
    asm.add_cube("weapon", "guard_wing_l2", [14.3, 5.8, 7.2], [16.5, 7.8, 8.8], material="gold")
    asm.add_cube("weapon", "guard_wing_r1", [1.8, 5.0, 6.8], [4.7, 7.0, 9.2], material="gold")
    asm.add_cube("weapon", "guard_wing_r2", [-0.5, 5.8, 7.2], [1.7, 7.8, 8.8], material="gold")

    # Multi-layered sculpted blade with recessed fuller & glowing rune inlays
    asm.add_cube("weapon", "ricasso", [5.6, 7.3, 7.1], [10.4, 10.5, 8.9], material="dark_steel", detail="armor_plate")
    asm.add_cube("weapon", "blade_l_1", [9.0, 10.6, 7.3], [10.8, 22.8, 8.7], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "blade_r_1", [5.2, 10.6, 7.3], [7.0, 22.8, 8.7], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "fuller_core", [7.1, 10.6, 7.5], [8.9, 22.8, 8.5], material="gold_glow", detail="blade_rune")
    asm.add_cube("weapon", "blade_mid_l", [8.7, 22.9, 7.4], [10.2, 27.8, 8.6], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "blade_mid_r", [5.8, 22.9, 7.4], [7.3, 27.8, 8.6], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "blade_mid_c", [7.4, 22.9, 7.5], [8.6, 27.8, 8.5], material="crimson_glow")
    asm.add_cube("weapon", "blade_tip_a", [6.6, 27.9, 7.5], [9.4, 30.0, 8.5], material="steel")
    asm.add_cube("weapon", "blade_tip_b", [7.4, 30.1, 7.6], [8.6, 31.8, 8.4], material="gold_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "weapon": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.5, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 2.0, (0, 360, 0), "linear"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 1.6,
        {
            "weapon": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-35, 180, -18), "catmullrom"),
                ("rotation", 0.90, (55, 360, 12), "catmullrom"),
                ("rotation", 1.6, (0, 360, 0), "catmullrom"),
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.45, (0, 4.0, 0), "catmullrom"),
                ("position", 0.90, (0, -2.0, -3.0), "catmullrom"),
                ("position", 1.6, (0, 0, 0), "catmullrom"),
            ]
        },
    )
    return asm


def _build_solaris_battleaxe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "solaris_battleaxe_3d",
        accent_material="gold",
        gem_material="magma_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("weapon", [8, 4, 8], parent="root")

    asm.add_cube("weapon", "pommel", [6.5, -8.0, 6.5], [9.5, -5.2, 9.5], material="brass")
    asm.add_cube("weapon", "haft_1", [7.0, -5.1, 7.0], [9.0, 4.0, 9.0], material="dark_oak", detail="grip_wrap")
    asm.add_cube("weapon", "collar_mid", [6.6, 4.1, 6.6], [9.4, 5.8, 9.4], material="brass")
    asm.add_cube("weapon", "haft_2", [7.0, 5.9, 7.0], [9.0, 15.0, 9.0], material="dark_oak", detail="wood_plank")
    asm.add_cube("weapon", "collar_top", [6.4, 15.1, 6.4], [9.6, 17.0, 9.6], material="gold")
    asm.add_cube("weapon", "axe_hub", [5.6, 17.1, 6.2], [10.4, 24.4, 9.8], material="dark_steel", detail="armor_plate")
    asm.add_cube("weapon", "hub_gem_f", [7.0, 19.2, 5.5], [9.0, 22.2, 6.15], material="magma_glow", detail="magma_core")
    asm.add_cube("weapon", "hub_gem_b", [7.0, 19.2, 9.85], [9.0, 22.2, 10.5], material="magma_glow", detail="magma_core")
    asm.add_cube("weapon", "crown_spike_a", [6.6, 24.5, 7.0], [9.4, 28.0, 9.0], material="gold")
    asm.add_cube("weapon", "crown_spike_b", [7.3, 28.1, 7.4], [8.7, 31.2, 8.6], material="magma_glow")

    # Symmetric double-bearded war-axe blades
    for s_tag, sign in (("l", 1), ("r", -1)):
        if sign > 0:
            asm.add_cube("weapon", f"cheek_{s_tag}", [10.5, 17.8, 6.9], [14.6, 23.8, 9.1], material="dark_steel", detail="armor_plate")
            asm.add_cube("weapon", f"beard_up_{s_tag}", [14.7, 22.0, 7.2], [18.0, 26.8, 8.8], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"beard_mid_{s_tag}", [14.7, 16.5, 7.2], [18.4, 21.9, 8.8], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"beard_low_{s_tag}", [13.2, 12.6, 7.3], [17.4, 16.4, 8.7], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"edge_up_{s_tag}", [18.1, 22.2, 7.5], [19.4, 27.6, 8.5], material="magma_glow")
            asm.add_cube("weapon", f"edge_mid_{s_tag}", [18.5, 16.4, 7.5], [19.8, 22.1, 8.5], material="magma_glow")
            asm.add_cube("weapon", f"edge_low_{s_tag}", [17.5, 11.8, 7.5], [18.8, 16.3, 8.5], material="magma_glow")
        else:
            asm.add_cube("weapon", f"cheek_{s_tag}", [1.4, 17.8, 6.9], [5.5, 23.8, 9.1], material="dark_steel", detail="armor_plate")
            asm.add_cube("weapon", f"beard_up_{s_tag}", [-2.0, 22.0, 7.2], [1.3, 26.8, 8.8], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"beard_mid_{s_tag}", [-2.4, 16.5, 7.2], [1.3, 21.9, 8.8], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"beard_low_{s_tag}", [-1.4, 12.6, 7.3], [2.8, 16.4, 8.7], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"edge_up_{s_tag}", [-3.4, 22.2, 7.5], [-2.1, 27.6, 8.5], material="magma_glow")
            asm.add_cube("weapon", f"edge_mid_{s_tag}", [-3.8, 16.4, 7.5], [-2.5, 22.1, 8.5], material="magma_glow")
            asm.add_cube("weapon", f"edge_low_{s_tag}", [-2.8, 11.8, 7.5], [-1.5, 16.3, 8.5], material="magma_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "weapon": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.4, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 2.0, (0, 360, 0), "linear"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 1.6,
        {
            "weapon": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.48, (-65, -20, -25), "catmullrom"),
                ("rotation", 0.88, (75, 25, 20), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ]
        },
    )
    return asm


def _build_solaris_astral_scythe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "solaris_astral_scythe_3d",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("weapon", [8, 4, 8], parent="root")

    asm.add_cube("weapon", "butt_cap", [6.8, -11.0, 6.8], [9.2, -8.4, 9.2], material="gold")
    asm.add_cube("weapon", "shaft_1", [7.2, -8.3, 7.2], [8.8, 2.0, 8.8], material="obsidian", detail="grip_wrap")
    asm.add_cube("weapon", "ring_1", [6.9, 2.1, 6.9], [9.1, 3.6, 9.1], material="gold")
    asm.add_cube("weapon", "shaft_2", [7.2, 3.7, 7.2], [8.8, 15.0, 8.8], material="dark_steel")
    asm.add_cube("weapon", "ring_2", [6.9, 15.1, 6.9], [9.1, 16.6, 9.1], material="gold")
    asm.add_cube("weapon", "shaft_3", [7.2, 16.7, 7.2], [8.8, 24.4, 8.8], material="dark_steel")
    asm.add_cube("weapon", "socket_head", [5.8, 24.5, 6.4], [10.2, 28.6, 9.6], material="gold", detail="armor_trim")
    asm.add_cube("weapon", "socket_gem", [7.0, 25.5, 5.8], [9.0, 27.6, 6.35], material="cyan_glow")
    asm.add_cube("weapon", "counter_spike", [2.2, 26.2, 7.3], [5.7, 28.2, 8.7], material="steel")
    asm.add_cube("weapon", "top_finial", [7.2, 28.7, 7.2], [8.8, 31.2, 8.8], material="gold")

    # Sweeping crescent astral blade
    asm.add_cube("weapon", "blade_seg_1", [10.3, 25.6, 7.2], [16.8, 29.2, 8.8], material="dark_steel", detail="blade_rune")
    asm.add_cube("weapon", "blade_glow_1", [10.4, 24.5, 7.5], [16.6, 25.5, 8.5], material="cyan_glow")
    asm.add_cube("weapon", "blade_seg_2", [16.9, 22.8, 7.3], [22.4, 27.2, 8.7], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "blade_glow_2", [17.0, 21.6, 7.5], [21.5, 22.7, 8.5], material="cyan_glow")
    asm.add_cube("weapon", "blade_seg_3", [21.6, 17.2, 7.4], [25.6, 22.7, 8.6], material="steel", detail="blade_edge")
    asm.add_cube("weapon", "blade_glow_3", [20.5, 16.6, 7.5], [21.5, 21.5, 8.5], material="cyan_glow")
    asm.add_cube("weapon", "blade_tip", [22.2, 12.2, 7.5], [24.6, 17.1, 8.5], material="cyan_glow", detail="blade_edge")

    # Hanging arcane lantern suspended under blade hook
    asm.add_bone("lantern", [13.5, 24.0, 8.0], parent="weapon")
    asm.add_cube("lantern", "hook_chain", [13.1, 21.4, 7.6], [13.9, 24.4, 8.4], material="gold")
    asm.add_cube("lantern", "lan_top", [12.0, 20.3, 6.5], [15.0, 21.3, 9.5], material="gold")
    asm.add_cube("lantern", "lan_core", [12.4, 17.2, 6.9], [14.6, 20.2, 9.1], material="cyan_glow", detail="magma_core")
    asm.add_cube("lantern", "lan_bot", [12.0, 16.1, 6.5], [15.0, 17.1, 9.5], material="gold")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "weapon": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 1.5, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "lantern": [("rotation", 0.0, (0, 0, -10), "catmullrom"), ("rotation", 1.0, (0, 0, 10), "catmullrom"), ("rotation", 2.0, (0, 0, -10), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 1.6,
        {
            "weapon": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (15, -55, -35), "catmullrom"),
                ("rotation", 0.90, (-20, 75, 45), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "lantern": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.50, (0, 0, 38), "catmullrom"),
                ("rotation", 1.00, (0, 0, -45), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
        },
    )
    return asm


def _build_solaris_runed_pickaxe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "solaris_runed_pickaxe_3d",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("weapon", [8, 4, 8], parent="root")

    asm.add_cube("weapon", "pommel", [6.6, -7.0, 6.6], [9.4, -4.5, 9.4], material="brass")
    asm.add_cube("weapon", "handle_low", [7.1, -4.4, 7.1], [8.9, 5.0, 8.9], material="leather", detail="grip_wrap")
    asm.add_cube("weapon", "strap_1", [6.8, 5.1, 6.8], [9.2, 6.8, 9.2], material="brass")
    asm.add_cube("weapon", "handle_hi", [7.1, 6.9, 7.1], [8.9, 18.0, 8.9], material="oak_wood", detail="wood_plank")
    asm.add_cube("weapon", "strap_2", [6.6, 18.1, 6.6], [9.4, 20.0, 9.4], material="gold")
    asm.add_cube("weapon", "socket", [5.6, 20.1, 6.2], [10.4, 25.0, 9.8], material="dark_steel", detail="armor_plate")
    asm.add_cube("weapon", "socket_gem_f", [7.0, 21.4, 5.6], [9.0, 23.6, 6.15], material="cyan_glow")
    asm.add_cube("weapon", "socket_gem_b", [7.0, 21.4, 9.85], [9.0, 23.6, 10.4], material="cyan_glow")
    asm.add_cube("weapon", "top_spike", [7.0, 25.1, 7.0], [9.0, 28.0, 9.0], material="gold")

    # Dual stepped sweeping crystal-inlaid prongs
    for tag, sign in (("l", 1), ("r", -1)):
        if sign > 0:
            asm.add_cube("weapon", f"prong_a_{tag}", [10.5, 21.0, 6.9], [15.0, 24.4, 9.1], material="steel", detail="armor_plate")
            asm.add_cube("weapon", f"prong_band_{tag}", [13.0, 24.5, 6.8], [15.0, 25.4, 9.2], material="brass")
            asm.add_cube("weapon", f"prong_b_{tag}", [15.1, 19.2, 7.1], [19.4, 23.2, 8.9], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"prong_c_{tag}", [19.5, 16.5, 7.3], [22.8, 20.4, 8.7], material="cyan_glow", detail="blade_edge")
            asm.add_cube("weapon", f"prong_tip_{tag}", [22.9, 13.8, 7.5], [24.8, 17.6, 8.5], material="cyan_glow")
        else:
            asm.add_cube("weapon", f"prong_a_{tag}", [1.0, 21.0, 6.9], [5.5, 24.4, 9.1], material="steel", detail="armor_plate")
            asm.add_cube("weapon", f"prong_band_{tag}", [1.0, 24.5, 6.8], [3.0, 25.4, 9.2], material="brass")
            asm.add_cube("weapon", f"prong_b_{tag}", [-3.4, 19.2, 7.1], [0.9, 23.2, 8.9], material="steel", detail="blade_edge")
            asm.add_cube("weapon", f"prong_c_{tag}", [-6.8, 16.5, 7.3], [-3.5, 20.4, 8.7], material="cyan_glow", detail="blade_edge")
            asm.add_cube("weapon", f"prong_tip_{tag}", [-8.8, 13.8, 7.5], [-6.9, 17.6, 8.5], material="cyan_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "weapon": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.3, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 2.0, (0, 360, 0), "linear"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 1.4,
        {
            "weapon": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.42, (0, 0, -58), "catmullrom"),
                ("rotation", 0.72, (0, 0, 62), "catmullrom"),
                ("rotation", 1.05, (0, 0, 48), "catmullrom"),
                ("rotation", 1.4, (0, 0, 0), "catmullrom"),
            ]
        },
    )
    return asm


# ---------------------------------------------------------------------------
# Family 3: Furniture, Props, Multi-Stage Crops & 3D Fishing (5 Assets)
# ---------------------------------------------------------------------------


def _build_arcanist_spell_table(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "arcanist_spell_table",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("desk", [8, 0, 8], parent="root")

    # 4 Carved oak legs + feet + lower stretcher rail
    for name, x0, z0 in (("fl", -2.0, 1.0), ("fr", 15.0, 1.0), ("bl", -2.0, 12.0), ("br", 15.0, 12.0)):
        asm.add_cube("desk", f"foot_{name}", [x0 - 0.4, 0.0, z0 - 0.4], [x0 + 3.4, 2.0, z0 + 3.4], material="brass")
        asm.add_cube("desk", f"leg_{name}", [x0, 2.1, z0], [x0 + 3.0, 12.4, z0 + 3.0], material="dark_oak", detail="wood_plank")
    asm.add_cube("desk", "stretcher_main", [1.1, 3.2, 7.0], [14.9, 5.0, 9.0], material="dark_oak")
    asm.add_cube("desk", "stretcher_l", [-1.2, 3.2, 4.1], [0.2, 5.0, 11.9], material="dark_oak")
    asm.add_cube("desk", "stretcher_r", [15.8, 3.2, 4.1], [17.2, 5.0, 11.9], material="dark_oak")

    # Tabletop + gilded brass edge trim + drawer
    asm.add_cube("desk", "apron_drawer", [1.1, 9.2, 2.0], [14.9, 12.4, 14.0], material="oak_wood", detail="wood_plank")
    asm.add_cube("desk", "drawer_handle", [6.6, 10.2, 1.2], [9.4, 11.4, 1.95], material="gold")
    asm.add_cube("desk", "tabletop", [-3.5, 12.5, 0.0], [19.5, 14.8, 16.0], material="oak_wood", detail="crate_panel")
    asm.add_cube("desk", "gold_trim_f", [-3.5, 13.0, -0.6], [19.5, 14.4, -0.05], material="gold")
    asm.add_cube("desk", "gold_trim_b", [-3.5, 13.0, 16.05], [19.5, 14.4, 16.6], material="gold")

    # Velvet runner + front/back drapes
    asm.add_cube("desk", "runner_top", [3.6, 14.85, 0.0], [12.4, 15.25, 16.0], material="crimson_cloth")
    asm.add_cube("desk", "runner_front", [3.6, 7.5, -1.1], [12.4, 14.8, -0.65], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("desk", "runner_tassel", [3.6, 6.4, -1.1], [12.4, 7.45, -0.65], material="gold")

    # Twin candles + inkwell + quill
    asm.add_cube("desk", "candle_base_l", [-1.6, 14.9, 10.6], [1.4, 15.7, 13.6], material="brass")
    asm.add_cube("desk", "candle_wax_l", [-1.0, 15.8, 11.2], [0.8, 19.6, 13.0], material="wax")
    asm.add_cube("desk", "candle_flame_l", [-0.5, 19.7, 11.7], [0.3, 21.3, 12.5], material="gold_glow")
    asm.add_cube("desk", "candle_base_r", [14.6, 14.9, 10.6], [17.6, 15.7, 13.6], material="brass")
    asm.add_cube("desk", "candle_wax_r", [15.2, 15.8, 11.2], [17.0, 18.8, 13.0], material="wax")
    asm.add_cube("desk", "candle_flame_r", [15.7, 18.9, 11.7], [16.5, 20.5, 12.5], material="gold_glow")
    asm.add_cube("desk", "inkwell", [14.6, 14.9, 3.0], [16.8, 17.0, 5.2], material="obsidian")
    asm.add_cube("desk", "quill", [15.3, 17.1, 3.7], [16.1, 21.4, 4.5], origin=[15.7, 17.1, 4.1], rotation=[0, 0, -22.5], material="white_feather")

    # Levitating Open Spellbook
    asm.add_bone("spellbook", [8.0, 19.5, 8.0], parent="root")
    asm.add_cube("spellbook", "book_spine", [7.3, 18.8, 4.4], [8.7, 19.8, 11.6], material="velvet")
    asm.add_cube("spellbook", "book_cover_l", [8.8, 18.8, 4.2], [13.2, 19.5, 11.8], origin=[8.8, 19.1, 8.0], rotation=[0, 0, 22.5], material="velvet")
    asm.add_cube("spellbook", "book_page_l", [8.9, 19.6, 4.6], [12.9, 20.3, 11.4], origin=[8.8, 19.1, 8.0], rotation=[0, 0, 22.5], material="parchment", detail="book_page")
    asm.add_cube("spellbook", "book_cover_r", [2.8, 18.8, 4.2], [7.2, 19.5, 11.8], origin=[7.2, 19.1, 8.0], rotation=[0, 0, -22.5], material="velvet")
    asm.add_cube("spellbook", "book_page_r", [3.1, 19.6, 4.6], [7.1, 20.3, 11.4], origin=[7.2, 19.1, 8.0], rotation=[0, 0, -22.5], material="parchment", detail="book_page")
    asm.add_cube("spellbook", "book_rune_sigil", [7.2, 22.8, 7.2], [8.8, 24.4, 8.8], material="cyan_glow", detail="magma_core")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "spellbook": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.6, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, -8, 0), "catmullrom"),
                ("rotation", 1.0, (0, 8, 0), "catmullrom"),
                ("rotation", 2.0, (0, -8, 0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "spellbook": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.65, (0, 5.5, 0), "catmullrom"),
                ("position", 1.40, (0, 4.8, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 1.40, (0, 360, 0), "linear"),
                ("rotation", 2.0, (0, 360, 0), "linear"),
            ]
        },
    )
    return asm


def _build_mimic_treasure_chest(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "mimic_treasure_chest",
        accent_material="gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("base", [8, 0, 8], parent="root")

    # Hollow oak chest walls (bottom + 4 walls) so treasure sits cleanly inside!
    asm.add_cube("base", "floor", [0.0, 0.0, 2.0], [16.0, 2.0, 14.0], material="dark_oak", detail="wood_plank")
    asm.add_cube("base", "wall_front", [0.0, 2.05, 2.0], [16.0, 10.0, 3.6], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_back", [0.0, 2.05, 12.4], [16.0, 10.0, 14.0], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_left", [14.4, 2.05, 3.65], [16.0, 10.0, 12.35], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_right", [0.0, 2.05, 3.65], [1.6, 10.0, 12.35], material="oak_wood", detail="crate_panel")

    # Forged iron corner straps & feet (strictly external to walls/floor)
    asm.add_cube("base", "iron_band_fl", [-0.6, 0.0, 1.35], [1.4, 10.0, 1.95], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_band_fr", [14.6, 0.0, 1.35], [16.6, 10.0, 1.95], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_band_bl", [-0.6, 0.0, 14.05], [1.4, 10.0, 14.65], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_band_br", [14.6, 0.0, 14.05], [16.6, 10.0, 14.65], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_side_l", [16.05, 0.0, 2.0], [16.6, 10.0, 14.0], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_side_r", [-0.6, 0.0, 2.0], [-0.05, 10.0, 14.0], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_band_mid_f", [6.8, 0.2, 1.4], [9.2, 6.2, 1.95], material="dark_steel")
    asm.add_cube("base", "lock_plate", [6.2, 6.3, 1.2], [9.8, 9.9, 1.95], material="gold", detail="chest_lock")

    # Treasure & glowing gems inside chest
    asm.add_bone("treasure", [8.0, 6.0, 8.0], parent="base")
    asm.add_cube("treasure", "coin_mound_a", [2.0, 2.1, 4.0], [14.0, 6.4, 12.0], material="gold")
    asm.add_cube("treasure", "coin_mound_b", [3.6, 6.45, 5.2], [12.4, 8.2, 10.8], material="gold_glow")
    asm.add_cube("treasure", "gem_amethyst", [4.2, 8.25, 6.0], [6.2, 9.8, 8.0], material="amethyst_glow")
    asm.add_cube("treasure", "gem_emerald", [9.6, 8.25, 6.4], [11.6, 9.8, 8.4], material="emerald_glow")
    asm.add_cube("treasure", "gem_cyan", [7.0, 8.25, 7.6], [9.0, 10.1, 9.6], material="cyan_glow")

    # Hinged curved iron-banded oak lid pivoting at rear top edge (y=10.1, z=14.0)
    asm.add_bone("lid", [8.0, 10.1, 14.0], parent="base")
    asm.add_cube("lid", "lid_main", [0.0, 10.15, 2.0], [16.0, 13.6, 14.0], material="oak_wood", detail="wood_plank")
    asm.add_cube("lid", "lid_dome", [0.8, 13.65, 3.2], [15.2, 15.8, 12.8], material="oak_wood", detail="wood_plank")
    asm.add_cube("lid", "lid_band_l", [16.05, 10.15, 2.0], [16.65, 13.6, 14.0], material="dark_steel")
    asm.add_cube("lid", "lid_band_r", [-0.65, 10.15, 2.0], [-0.05, 13.6, 14.0], material="dark_steel")
    asm.add_cube("lid", "lid_strap_l", [15.25, 13.65, 3.2], [15.9, 15.8, 12.8], material="dark_steel")
    asm.add_cube("lid", "lid_strap_r", [0.1, 13.65, 3.2], [0.75, 15.8, 12.8], material="dark_steel")
    asm.add_cube("lid", "lid_strap_top", [1.0, 15.85, 3.2], [15.0, 16.3, 4.6], material="dark_steel")
    asm.add_cube("lid", "lid_clasp_top", [6.6, 10.15, 1.1], [9.4, 12.2, 1.95], material="gold")
    asm.add_cube("lid", "lid_rune_eye", [7.3, 10.6, 0.7], [8.7, 11.7, 1.05], material="crimson_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "lid": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.9, (4, 0, 0), "catmullrom"),
                ("rotation", 1.1, (0, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "lid": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-70, 0, 0), "catmullrom"),
                ("rotation", 1.45, (-70, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "treasure": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.65, (0, 2.6, 0), "catmullrom"),
                ("position", 1.35, (0, 2.6, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
            ],
        },
    )
    return asm


def _build_royal_dragon_throne(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "royal_dragon_throne",
        accent_material="gold",
        gem_material="magma_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("throne", [8, 0, 8], parent="root")

    # Stepped obsidian dais
    asm.add_cube("throne", "dais_low", [-5.0, 0.0, -3.0], [21.0, 2.2, 18.0], material="basalt", detail="pedestal_stone")
    asm.add_cube("throne", "dais_high", [-2.0, 2.25, 0.0], [18.0, 4.4, 16.5], material="obsidian", detail="pedestal_stone")
    asm.add_cube("throne", "carpet_runner", [3.0, 2.25, -3.0], [13.0, 2.75, -0.05], material="crimson_cloth")

    # Seat & Velvet Cushion
    asm.add_cube("throne", "seat_base", [1.0, 4.45, 3.0], [15.0, 9.6, 15.0], material="obsidian", detail="armor_plate")
    asm.add_cube("throne", "seat_cushion", [2.0, 9.65, 3.4], [14.0, 11.8, 13.0], material="velvet")
    asm.add_cube("throne", "seat_trim_f", [1.4, 9.2, 2.4], [14.6, 10.6, 2.95], material="gold")

    # Gilded Armrests with dragon finials
    for tag, x0, x1 in (("l", 15.1, 17.8), ("r", -1.8, 0.9)):
        asm.add_cube("throne", f"arm_post_{tag}", [x0, 4.45, 3.0], [x1, 14.5, 15.0], material="obsidian", detail="armor_plate")
        asm.add_cube("throne", f"arm_cap_{tag}", [x0 - 0.3, 14.55, 2.2], [x1 + 0.3, 16.2, 15.2], material="gold")
        asm.add_cube("throne", f"arm_finial_{tag}", [x0 + 0.2, 16.25, 2.2], [x1 - 0.2, 18.4, 4.8], material="gold")

    # High-backed Obsidian & Gold Throne Frame + Dragon Crest
    asm.add_cube("throne", "back_slab", [1.2, 9.65, 13.2], [14.8, 28.0, 15.4], material="obsidian", detail="armor_plate")
    asm.add_cube("throne", "back_velvet", [2.6, 11.9, 12.1], [13.4, 26.8, 13.15], material="velvet")
    asm.add_cube("throne", "pillar_l", [14.9, 16.25, 12.6], [17.4, 29.8, 15.6], material="gold", detail="rune_pillar")
    asm.add_cube("throne", "pillar_r", [-1.4, 16.25, 12.6], [1.1, 29.8, 15.6], material="gold", detail="rune_pillar")
    asm.add_cube("throne", "crest_base", [1.2, 28.05, 12.8], [14.8, 30.2, 15.4], material="gold")
    asm.add_cube("throne", "crest_horn_l", [10.4, 30.25, 13.2], [13.6, 32.0, 15.0], material="gold")
    asm.add_cube("throne", "crest_horn_r", [2.4, 30.25, 13.2], [5.6, 32.0, 15.0], material="gold")
    asm.add_cube("throne", "crest_gem", [6.6, 28.2, 12.0], [9.4, 31.8, 12.75], material="crimson_glow", detail="magma_core")

    # Twin Flanking Braziers
    for tag, bx in (("l", 20.6), ("r", -4.6)):
        asm.add_cube("throne", f"braz_ped_{tag}", [bx - 1.4, 2.25, 2.0], [bx + 1.4, 10.0, 4.8], material="dark_steel")
        asm.add_cube("throne", f"braz_bowl_{tag}", [bx - 2.2, 10.05, 1.2], [bx + 2.2, 12.2, 5.6], material="dark_steel", detail="armor_trim")
        asm.add_cube("throne", f"braz_coal_{tag}", [bx - 1.5, 12.25, 1.9], [bx + 1.5, 13.8, 4.9], material="magma_glow")
        asm.add_bone(f"flame_{tag}", [bx, 13.85, 3.4], parent="throne")
        asm.add_cube(f"flame_{tag}", f"braz_flame_{tag}", [bx - 0.9, 13.85, 2.5], [bx + 0.9, 16.8, 4.3], material="fire_core")

    # Swaying Royal Back Banner
    asm.add_bone("banner", [8.0, 29.0, 16.0], parent="throne")
    asm.add_cube("banner", "banner_rod", [2.0, 28.4, 15.6], [14.0, 29.6, 16.8], material="gold")
    asm.add_cube("banner", "banner_cloth", [3.2, 12.0, 15.9], [12.8, 28.35, 16.7], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("banner", "banner_trim", [3.2, 10.4, 15.9], [12.8, 11.95, 16.7], material="gold")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "banner": [("rotation", 0.0, (4, 0, 0), "catmullrom"), ("rotation", 1.0, (12, 0, 0), "catmullrom"), ("rotation", 2.0, (4, 0, 0), "catmullrom")],
            "flame_l": [("scale", 0.0, (1.0, 0.9, 1.0), "catmullrom"), ("scale", 1.0, (1.1, 1.25, 1.1), "catmullrom"), ("scale", 2.0, (1.0, 0.9, 1.0), "catmullrom")],
            "flame_r": [("scale", 0.0, (1.1, 1.2, 1.1), "catmullrom"), ("scale", 1.0, (0.95, 0.9, 0.95), "catmullrom"), ("scale", 2.0, (1.1, 1.2, 1.1), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "banner": [
                ("rotation", 0.0, (4, 0, 0), "catmullrom"),
                ("rotation", 0.5, (28, 0, 0), "catmullrom"),
                ("rotation", 1.1, (10, 0, 0), "catmullrom"),
                ("rotation", 1.5, (24, 0, 0), "catmullrom"),
                ("rotation", 2.0, (4, 0, 0), "catmullrom"),
            ],
            "flame_l": [("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"), ("scale", 0.7, (1.3, 1.7, 1.3), "catmullrom"), ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom")],
            "flame_r": [("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"), ("scale", 0.9, (1.3, 1.7, 1.3), "catmullrom"), ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom")],
        },
    )
    return asm


def _build_starlight_berry_stage(stage: int, palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        f"starlight_berry_crop_stage_{stage}",
        accent_material="gold_glow",
        gem_material="star_berry",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("soil_bed", [8, 0, 8], parent="root")
    asm.add_cube("soil_bed", "soil_mound", [1.0, 0.0, 1.0], [15.0, 2.0, 15.0], material="soil", detail="pedestal_stone")

    asm.add_bone("plant", [8, 2.0, 8], parent="root")
    if stage == 0:
        # 4 cubes total: soil + central shoot + 2 cotyledon leaves
        asm.add_cube("plant", "sprout_stem", [7.2, 2.05, 7.2], [8.8, 5.2, 8.8], material="stem_green")
        asm.add_cube("plant", "cotyl_l", [8.9, 4.4, 7.2], [11.4, 5.4, 8.8], origin=[8.9, 4.9, 8.0], rotation=[0, 0, 22.5], material="leaf_green")
        asm.add_cube("plant", "cotyl_r", [4.6, 4.4, 7.2], [7.1, 5.4, 8.8], origin=[7.1, 4.9, 8.0], rotation=[0, 0, -22.5], material="leaf_green")
    elif stage == 1:
        # 6 cubes total: soil + growing stem + 4 splayed leaves
        asm.add_cube("plant", "stem_s1", [7.0, 2.05, 7.0], [9.0, 8.5, 9.0], material="stem_green")
        asm.add_cube("plant", "leaf_n", [6.6, 6.8, 2.8], [9.4, 8.0, 6.6], origin=[8.0, 7.4, 6.6], rotation=[22.5, 0, 0], material="leaf_green")
        asm.add_cube("plant", "leaf_s", [6.6, 6.8, 9.4], [9.4, 8.0, 13.2], origin=[8.0, 7.4, 9.4], rotation=[-22.5, 0, 0], material="leaf_green")
        asm.add_cube("plant", "leaf_e", [9.4, 5.2, 6.6], [13.2, 6.4, 9.4], origin=[9.4, 5.8, 8.0], rotation=[0, 0, 22.5], material="leaf_green")
        asm.add_cube("plant", "leaf_w", [2.8, 5.2, 6.6], [6.6, 6.4, 9.4], origin=[6.6, 5.8, 8.0], rotation=[0, 0, -22.5], material="leaf_green")
    elif stage == 2:
        # 10 cubes total: soil + stem + 2 bush tiers + 4 outer leaf fronds + 2 budding blooms
        asm.add_cube("plant", "stem_s2", [6.8, 2.05, 6.8], [9.2, 6.2, 9.2], material="oak_wood")
        asm.add_cube("plant", "bush_low", [3.5, 6.25, 3.5], [12.5, 11.2, 12.5], material="leaf_green")
        asm.add_cube("plant", "bush_top", [5.0, 11.25, 5.0], [11.0, 14.5, 11.0], material="leaf_green")
        asm.add_cube("plant", "frond_n", [5.5, 7.2, 1.4], [10.5, 9.6, 3.4], material="stem_green")
        asm.add_cube("plant", "frond_s", [5.5, 7.2, 12.6], [10.5, 9.6, 14.6], material="stem_green")
        asm.add_cube("plant", "frond_e", [12.6, 7.2, 5.5], [14.6, 9.6, 10.5], material="stem_green")
        asm.add_cube("plant", "frond_w", [1.4, 7.2, 5.5], [3.4, 9.6, 10.5], material="stem_green")
        asm.add_cube("plant", "bud_l", [11.1, 11.6, 7.0], [12.6, 13.1, 9.0], material="gold_glow")
        asm.add_cube("plant", "bud_r", [3.4, 11.6, 7.0], [4.9, 13.1, 9.0], material="gold_glow")
    else:
        # Stage 3: 16 cubes total - lush flowering starlight berry bush with luminous berries!
        asm.add_cube("plant", "trunk_s3", [6.5, 2.05, 6.5], [9.5, 5.8, 9.5], material="oak_wood", detail="wood_plank")
        asm.add_cube("plant", "canopy_base", [2.4, 5.85, 2.4], [13.6, 12.6, 13.6], material="leaf_green")
        asm.add_cube("plant", "canopy_mid", [3.8, 12.65, 3.8], [12.2, 16.8, 12.2], material="leaf_green")
        asm.add_cube("plant", "canopy_crown", [5.6, 16.85, 5.6], [10.4, 19.2, 10.4], material="stem_green")
        # Outer foliage clusters
        asm.add_cube("plant", "leaf_pad_n", [4.8, 7.5, 0.8], [11.2, 11.2, 2.3], material="stem_green")
        asm.add_cube("plant", "leaf_pad_s", [4.8, 7.5, 13.7], [11.2, 11.2, 15.2], material="stem_green")
        asm.add_cube("plant", "leaf_pad_e", [13.7, 7.5, 4.8], [15.2, 11.2, 11.2], material="stem_green")
        asm.add_cube("plant", "leaf_pad_w", [0.8, 7.5, 4.8], [2.3, 11.2, 11.2], material="stem_green")
        # 7 luminous starlight berries + crown star blossom
        berries = [
            ("berry_1", [5.0, 12.8, 1.8], [7.0, 14.8, 3.7], "star_berry"),
            ("berry_2", [9.2, 13.4, 1.8], [11.2, 15.4, 3.7], "star_berry"),
            ("berry_3", [12.3, 12.8, 6.2], [14.3, 14.8, 8.2], "star_berry"),
            ("berry_4", [1.7, 12.8, 7.8], [3.7, 14.8, 9.8], "star_berry"),
            ("berry_5", [6.8, 13.2, 12.3], [8.8, 15.2, 14.3], "star_berry"),
            ("berry_6", [2.6, 7.6, 0.0], [4.4, 9.4, 1.8], "cyan_glow"),
            ("berry_7", [11.6, 7.6, 0.0], [13.4, 9.4, 1.8], "cyan_glow"),
        ]
        for bname, fxyz, txyz, bmat in berries:
            asm.add_cube("plant", bname, fxyz, txyz, material=bmat, detail="magma_core")
        asm.add_cube("plant", "star_blossom", [7.0, 19.3, 7.0], [9.0, 21.3, 9.0], material="gold_glow", detail="magma_core")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "plant": [
                ("rotation", 0.0, (0, 0, -3), "catmullrom"),
                ("rotation", 1.0, (0, 0, 3), "catmullrom"),
                ("rotation", 2.0, (0, 0, -3), "catmullrom"),
            ]
        },
    )
    asm.add_animation(
        "attack", "once", 1.8,
        {
            "plant": [
                ("scale", 0.0, (0.95, 0.92, 0.95), "catmullrom"),
                ("scale", 0.7, (1.08, 1.12, 1.08), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ]
        },
    )
    return asm


def _build_abyssal_lanternfish(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "abyssal_lanternfish_fishing",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("body", [8, 8, 8], parent="root")

    # Head & hinged fang jaw (front is -Z)
    asm.add_bone("head", [8.0, 8.5, 4.0], parent="body")
    asm.add_cube("head", "head_cranium", [4.2, 6.4, -2.0], [11.8, 12.6, 4.2], material="deep_scale", detail="fish_face")
    asm.add_cube("head", "brow_ridge", [4.8, 12.65, -1.6], [11.2, 13.8, 3.6], material="fin_blue")
    asm.add_cube("head", "upper_fang_l", [10.4, 5.4, -1.8], [11.4, 6.35, -0.8], material="ivory")
    asm.add_cube("head", "upper_fang_r", [4.6, 5.4, -1.8], [5.6, 6.35, -0.8], material="ivory")

    asm.add_bone("jaw", [8.0, 4.5, 3.8], parent="head")
    asm.add_cube("jaw", "lower_jaw", [4.5, 2.8, -2.8], [11.5, 4.5, 3.8], material="deep_scale")
    asm.add_cube("jaw", "lower_fang_l", [9.0, 4.55, -2.5], [9.9, 5.35, -1.6], material="ivory")
    asm.add_cube("jaw", "lower_fang_r", [6.1, 4.55, -2.5], [7.0, 5.35, -1.6], material="ivory")

    # Bioluminescent Angler Lure Stalk & Glowing Bulb
    asm.add_bone("lure_stalk", [8.0, 13.8, -0.8], parent="head")
    asm.add_cube("lure_stalk", "stalk_up", [7.5, 13.85, -1.4], [8.5, 17.8, -0.4], material="fin_blue")
    asm.add_cube("lure_stalk", "stalk_fwd", [7.5, 17.0, -7.2], [8.5, 18.0, -1.45], material="fin_blue")
    asm.add_bone("lure_bulb", [8.0, 16.9, -6.8], parent="lure_stalk")
    asm.add_cube("lure_bulb", "esca_stem", [7.6, 14.6, -7.2], [8.4, 16.9, -6.4], material="gold")
    asm.add_cube("lure_bulb", "esca_orb", [6.6, 11.8, -8.2], [9.4, 14.55, -5.4], material="cyan_glow", detail="magma_core")

    # Mid body + bioluminescent lateral spots + pectoral & dorsal fins
    asm.add_cube("body", "torso_mid", [4.6, 4.6, 4.3], [11.4, 12.2, 12.4], material="deep_scale", detail="scales")
    asm.add_cube("body", "belly_fin", [7.3, 2.2, 5.5], [8.7, 4.55, 10.8], material="fin_blue")
    asm.add_cube("body", "spot_l1", [11.45, 7.6, 5.6], [11.95, 9.2, 7.2], material="cyan_glow")
    asm.add_cube("body", "spot_l2", [11.45, 7.6, 9.0], [11.95, 9.2, 10.6], material="teal_glow")
    asm.add_cube("body", "spot_r1", [4.05, 7.6, 5.6], [4.55, 9.2, 7.2], material="cyan_glow")
    asm.add_cube("body", "spot_r2", [4.05, 7.6, 9.0], [4.55, 9.2, 10.6], material="teal_glow")

    asm.add_bone("dorsal_fin", [8.0, 12.3, 8.0], parent="body")
    asm.add_cube("dorsal_fin", "dorsal_a", [7.4, 12.3, 4.6], [8.6, 16.2, 9.2], material="fin_blue")
    asm.add_cube("dorsal_fin", "dorsal_b", [7.5, 12.3, 9.3], [8.5, 15.0, 12.2], material="teal_glow")

    asm.add_bone("left_fin", [12.0, 6.2, 6.0], parent="body")
    asm.add_cube("left_fin", "pec_fin_l", [12.1, 4.6, 5.0], [16.0, 7.2, 9.6], origin=[12.1, 5.9, 7.0], rotation=[0, 0, -22.5], material="fin_blue")
    asm.add_bone("right_fin", [4.0, 6.2, 6.0], parent="body")
    asm.add_cube("right_fin", "pec_fin_r", [0.0, 4.6, 5.0], [3.9, 7.2, 9.6], origin=[3.9, 5.9, 7.0], rotation=[0, 0, 22.5], material="fin_blue")

    # Articulated Tail
    asm.add_bone("tail_base", [8.0, 8.2, 12.5], parent="body")
    asm.add_cube("tail_base", "tail_peduncle", [5.8, 5.8, 12.5], [10.2, 10.8, 18.2], material="deep_scale", detail="scales")
    asm.add_bone("tail_fin", [8.0, 8.2, 18.3], parent="tail_base")
    asm.add_cube("tail_fin", "caudal_up", [7.4, 8.6, 18.3], [8.6, 14.0, 23.8], material="fin_blue")
    asm.add_cube("tail_fin", "caudal_low", [7.4, 2.8, 18.3], [8.6, 8.2, 23.8], material="fin_blue")
    asm.add_cube("tail_fin", "caudal_glow", [7.5, 6.8, 23.9], [8.5, 10.0, 25.4], material="cyan_glow")

    asm.add_animation(
        "idle", "loop", 1.8,
        {
            "body": [("rotation", 0.0, (0, -6, 0), "catmullrom"), ("rotation", 0.9, (0, 6, 0), "catmullrom"), ("rotation", 1.8, (0, -6, 0), "catmullrom")],
            "tail_base": [("rotation", 0.0, (0, 14, 0), "catmullrom"), ("rotation", 0.9, (0, -14, 0), "catmullrom"), ("rotation", 1.8, (0, 14, 0), "catmullrom")],
            "tail_fin": [("rotation", 0.0, (0, 22, 0), "catmullrom"), ("rotation", 0.9, (0, -22, 0), "catmullrom"), ("rotation", 1.8, (0, 22, 0), "catmullrom")],
            "lure_bulb": [("rotation", 0.0, (-12, 0, 0), "catmullrom"), ("rotation", 0.9, (12, 0, 0), "catmullrom"), ("rotation", 1.8, (-12, 0, 0), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 1.8,
        {
            "body": [
                ("rotation", 0.0, (0, -10, 0), "catmullrom"),
                ("rotation", 0.45, (0, 14, 0), "catmullrom"),
                ("rotation", 0.90, (0, -14, 0), "catmullrom"),
                ("rotation", 1.35, (0, 12, 0), "catmullrom"),
                ("rotation", 1.8, (0, -10, 0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (0, 22, 0), "catmullrom"),
                ("rotation", 0.45, (0, -26, 0), "catmullrom"),
                ("rotation", 0.90, (0, 26, 0), "catmullrom"),
                ("rotation", 1.35, (0, -22, 0), "catmullrom"),
                ("rotation", 1.8, (0, 22, 0), "catmullrom"),
            ],
            "tail_fin": [
                ("rotation", 0.0, (0, 32, 0), "catmullrom"),
                ("rotation", 0.45, (0, -34, 0), "catmullrom"),
                ("rotation", 0.90, (0, 34, 0), "catmullrom"),
                ("rotation", 1.35, (0, -30, 0), "catmullrom"),
                ("rotation", 1.8, (0, 32, 0), "catmullrom"),
            ],
            "jaw": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.50, (42, 0, 0), "catmullrom"),
                ("rotation", 0.72, (-4, 0, 0), "catmullrom"),
                ("rotation", 1.15, (36, 0, 0), "catmullrom"),
                ("rotation", 1.38, (0, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "lure_stalk": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-18, 0, 0), "catmullrom"),
                ("rotation", 1.15, (14, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "left_fin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.6, (0, 24, 0), "catmullrom"), ("rotation", 1.2, (0, -18, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
            "right_fin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.6, (0, -24, 0), "catmullrom"), ("rotation", 1.2, (0, 18, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        },
    )
    return asm


def _build_runed_fishing_rod(cast: bool = False, palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    name = "runed_fishing_rod_cast" if cast else "runed_fishing_rod"
    asm = StudioAssembler(
        name,
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("rod", [8, 0, 8], parent="root")

    asm.add_cube("rod", "butt_cap", [6.8, -4.0, 6.8], [9.2, -2.0, 9.2], material="brass")
    asm.add_cube("rod", "grip", [7.1, -1.9, 7.1], [8.9, 4.0, 8.9], material="leather", detail="grip_wrap")
    asm.add_cube("rod", "reel_mount", [6.8, 4.1, 6.8], [9.2, 6.0, 9.2], material="gold")
    asm.add_cube("rod", "reel_spool", [9.3, 3.8, 6.4], [11.6, 6.4, 9.6], material="brass")
    asm.add_cube("rod", "reel_gem", [11.65, 4.6, 7.4], [12.1, 5.6, 8.6], material="cyan_glow")
    asm.add_cube("rod", "blank_1", [7.3, 6.1, 7.3], [8.7, 15.0, 8.7], material="dark_oak")
    asm.add_cube("rod", "eyelet_1", [7.4, 15.1, 6.0], [8.6, 16.1, 7.2], material="gold")
    asm.add_cube("rod", "blank_2", [7.4, 15.1, 7.4], [8.6, 23.0, 8.6], material="oak_wood")
    asm.add_cube("rod", "eyelet_2", [7.5, 23.1, 6.2], [8.5, 24.0, 7.3], material="gold")
    asm.add_cube("rod", "blank_tip", [7.5, 23.1, 7.5], [8.5, 30.2, 8.5], material="cyan_glow")

    if not cast:
        asm.add_cube("rod", "line_drop", [7.7, 15.5, 4.2], [8.3, 29.8, 4.8], material="ivory")
        asm.add_cube("rod", "bobber_top", [6.8, 12.8, 3.3], [9.2, 15.4, 5.7], material="crimson_glow")
        asm.add_cube("rod", "bobber_bot", [7.0, 11.2, 3.5], [9.0, 12.75, 5.5], material="ivory")
    else:
        asm.add_cube("rod", "cast_spark", [7.4, 30.3, 6.4], [8.6, 31.6, 7.6], material="cyan_glow")
    return asm


# ---------------------------------------------------------------------------
# Family 4: Pets, Mounts & Wearable 3D Cosmetics (4 Assets)
# ---------------------------------------------------------------------------


def _build_nine_tail_kitsune_pet(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "nine_tail_kitsune_pet",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_pet", [-8, 0, -8], [8, 18, 8], is_hitbox=True)
    asm.add_bone("body", [0, 6.0, 0], parent="root")

    # Compact spirit fox torso + crimson-gold scarf
    asm.add_cube("body", "torso_main", [-3.8, 4.6, -5.0], [3.8, 10.6, 5.2], material="fox_cream")
    asm.add_cube("body", "back_fur", [-3.4, 10.65, -4.4], [3.4, 11.6, 4.6], material="fox_fur")
    asm.add_cube("body", "scarf_band", [-4.3, 7.4, -6.2], [4.3, 10.2, -5.05], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("body", "scarf_bell", [-1.1, 5.6, -6.8], [1.1, 7.35, -5.2], material="gold")

    # 4 Nimble Paws
    for tag, x0, z0 in (("fl", 1.4, -4.4), ("fr", -3.6, -4.4), ("bl", 1.4, 2.2), ("br", -3.6, 2.2)):
        asm.add_bone(f"leg_{tag}", [x0 + 1.1, 4.5, z0 + 1.1], parent="body")
        asm.add_cube(f"leg_{tag}", f"paw_{tag}_hi", [x0, 1.8, z0], [x0 + 2.2, 4.55, z0 + 2.2], material="fox_cream")
        asm.add_cube(f"leg_{tag}", f"paw_{tag}_tip", [x0, 0.0, z0 - 0.3], [x0 + 2.2, 1.75, z0 + 2.2], material="fox_fur")

    # Fox Head + Snout + Pointed Ears
    asm.add_bone("h_head", [0, 12.0, -5.2], parent="body")
    asm.add_cube("h_head", "head_main", [-4.0, 11.7, -10.8], [4.0, 18.4, -3.6], material="fox_cream", detail="fox_face")
    asm.add_cube("h_head", "snout", [-2.0, 11.9, -13.4], [2.0, 14.3, -10.85], material="fox_cream")
    asm.add_cube("h_head", "nose", [-0.7, 13.4, -14.0], [0.7, 14.3, -13.45], material="obsidian")
    asm.add_cube("h_head", "ear_l_base", [1.4, 18.45, -7.8], [3.8, 21.8, -5.6], material="fox_cream")
    asm.add_cube("h_head", "ear_l_tip", [1.8, 21.85, -7.4], [3.4, 24.0, -6.0], material="fox_fur")
    asm.add_cube("h_head", "ear_r_base", [-3.8, 18.45, -7.8], [-1.4, 21.8, -5.6], material="fox_cream")
    asm.add_cube("h_head", "ear_r_tip", [-3.4, 21.85, -7.4], [-1.8, 24.0, -6.0], material="fox_fur")

    # 7 Fanned Luminous Spirit Tails (clean non-overlapping attached fan behind rump)
    asm.add_bone("tail_fan", [0, 8.2, 5.4], parent="body")
    asm.add_cube("tail_fan", "tail_root_plume", [-4.2, 6.2, 5.25], [4.2, 10.6, 7.6], material="fox_cream")
    tail_specs = [
        ("tail_c", 0.0, 11.4, 7.7, 0.0),
        ("tail_l1", 2.8, 9.8, 7.7, 14.0),
        ("tail_r1", -2.8, 9.8, 7.7, -14.0),
        ("tail_l2", 5.2, 7.8, 7.7, 26.0),
        ("tail_r2", -5.2, 7.8, 7.7, -26.0),
        ("tail_l3", 3.6, 5.6, 7.7, 34.0),
        ("tail_r3", -3.6, 5.6, 7.7, -34.0),
    ]
    for tname, tx, ty, tz, yaw_d in tail_specs:
        asm.add_bone(tname, [tx, ty, tz], parent="tail_fan")
        asm.add_cube(tname, f"{tname}_base", [tx - 1.0, ty - 1.0, tz], [tx + 1.0, ty + 1.0, tz + 5.6], material="fox_cream")
        asm.add_cube(tname, f"{tname}_tip", [tx - 0.85, ty - 0.85, tz + 5.7], [tx + 0.85, ty + 0.85, tz + 9.2], material="fox_fur")

    # 2 Orbiting Glowing Blue Foxfire Wisps
    asm.add_bone("vfx_foxfire_orbit", [0, 12.0, -2.0], parent="root")
    asm.add_cube("vfx_foxfire_orbit", "foxfire_l", [9.2, 12.0, -5.0], [11.6, 14.4, -2.6], material="cyan_glow", detail="vfx_energy")
    asm.add_cube("vfx_foxfire_orbit", "foxfire_r", [-11.6, 10.5, -1.0], [-9.2, 12.9, 1.4], material="cyan_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 0.8, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "tail_fan": [("rotation", 0.0, (-8, 0, 0), "catmullrom"), ("rotation", 1.0, (8, 0, 0), "catmullrom"), ("rotation", 2.0, (-8, 0, 0), "catmullrom")],
            "vfx_foxfire_orbit": [
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 2.0, (0, 360, 0), "linear"),
            ],
        },
    )
    asm.add_animation(
        "attack", "once", 1.8,
        {
            "body": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.40, (0, -2.2, 1.5), "catmullrom"),
                ("position", 0.85, (0, 7.5, -5.0), "catmullrom"),
                ("position", 1.35, (0, 0.5, -1.0), "catmullrom"),
                ("position", 1.8, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.40, (16, 0, 0), "catmullrom"),
                ("rotation", 0.85, (-22, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "tail_fan": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.85, (-34, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.85, (1.22, 1.22, 1.18), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "vfx_foxfire_orbit": [
                ("rotation", 0.0, (0, 0, 0), "linear"),
                ("rotation", 1.8, (0, 720, 0), "linear"),
                ("scale", 0.0, (0.9, 0.9, 0.9), "catmullrom"),
                ("scale", 0.85, (1.45, 1.45, 1.45), "catmullrom"),
                ("scale", 1.8, (0.9, 0.9, 0.9), "catmullrom"),
            ],
        },
    )
    return asm


def _build_runebound_war_stag_mount(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "runebound_war_stag_mount",
        accent_material="gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_mount", [-12, 0, -12], [12, 34, 12], is_hitbox=True)
    asm.add_bone("body", [0, 18.0, 4.0], parent="root")

    # Celestial Stag Body + Gold Barding + Saddle + Mount Seat Bone
    asm.add_cube("body", "chest_body", [-5.8, 15.0, -11.0], [5.8, 25.0, 12.0], material="stag_hide", detail="scales")
    asm.add_cube("body", "chest_barding", [-6.2, 16.5, -12.0], [6.2, 24.4, -11.05], material="gold", detail="armor_plate")
    asm.add_cube("body", "chest_rune", [-1.8, 19.2, -12.6], [1.8, 22.8, -12.05], material="cyan_glow", detail="magma_core")
    asm.add_cube("body", "flank_plate_l", [5.85, 17.5, -7.5], [6.5, 23.6, 6.0], material="stag_silver", detail="armor_trim")
    asm.add_cube("body", "flank_plate_r", [-6.5, 17.5, -7.5], [-5.85, 23.6, 6.0], material="stag_silver", detail="armor_trim")
    asm.add_cube("body", "saddle_base", [-6.2, 25.05, -5.0], [6.2, 26.8, 5.5], material="leather", detail="armor_trim")
    asm.add_cube("body", "saddle_cantle", [-5.8, 26.85, 3.6], [5.8, 29.4, 5.5], material="gold")
    asm.add_cube("body", "saddle_pommel", [-4.6, 26.85, -5.0], [4.6, 28.6, -3.4], material="gold")
    asm.add_bone("mount", [0.0, 27.0, 0.0], parent="body")

    # Short Stag Tail
    asm.add_bone("tail", [0, 22.5, 12.1], parent="body")
    asm.add_cube("tail", "tail_tuft", [-1.8, 19.5, 12.1], [1.8, 23.8, 15.2], material="ivory")

    # 4 Articulated Two-Segment Armored Legs
    legs = [
        ("fl_leg", 2.6, 5.8, -9.8, -6.6),
        ("fr_leg", -5.8, -2.6, -9.8, -6.6),
        ("bl_leg", 2.6, 5.8, 7.2, 10.4),
        ("br_leg", -5.8, -2.6, 7.2, 10.4),
    ]
    for lname, x0, x1, z0, z1 in legs:
        cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        asm.add_bone(lname, [cx, 15.0, cz], parent="body")
        asm.add_cube(lname, f"{lname}_upper", [x0, 7.6, z0], [x1, 14.95, z1], material="stag_hide")
        asm.add_bone(f"{lname}_low", [cx, 7.5, cz], parent=lname)
        asm.add_cube(f"{lname}_low", f"{lname}_shin", [x0 + 0.3, 2.2, z0 + 0.3], [x1 - 0.3, 7.5, z1 - 0.3], material="stag_silver", detail="armor_plate")
        asm.add_cube(f"{lname}_low", f"{lname}_hoof", [x0 + 0.1, 0.0, z0 - 0.2], [x1 - 0.1, 2.15, z1 + 0.1], material="obsidian")

    # Proud Arched Neck + Stag Head + Branching Crystal Antlers
    asm.add_bone("neck", [0, 22.0, -10.0], parent="body")
    asm.add_cube("neck", "neck_main", [-3.4, 25.05, -13.5], [3.4, 34.5, -7.2], material="stag_hide")
    asm.add_cube("neck", "neck_mane", [-1.4, 25.2, -7.1], [1.4, 34.2, -5.2], material="ivory")

    asm.add_bone("h_head", [0, 34.6, -10.8], parent="neck")
    asm.add_cube("h_head", "head_skull", [-3.6, 34.6, -15.4], [3.6, 40.6, -8.2], material="stag_hide", detail="stag_face")
    asm.add_cube("h_head", "head_muzzle", [-2.4, 34.8, -20.6], [2.4, 38.4, -15.45], material="stag_hide")
    asm.add_cube("h_head", "head_chanfron", [-2.2, 38.45, -19.8], [2.2, 40.7, -15.45], material="gold")
    asm.add_cube("h_head", "ear_l", [3.65, 38.6, -10.8], [6.4, 40.6, -9.2], material="stag_hide")
    asm.add_cube("h_head", "ear_r", [-6.4, 38.6, -10.8], [-3.65, 40.6, -9.2], material="stag_hide")

    # Grand Branching Glowing Crystal Antlers (6 clean branches per side)
    for tag, sgn in (("l", 1), ("r", -1)):
        x_base = 2.4 if sgn > 0 else -2.4
        def _xr(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)
        ax0, ax1 = _xr(1.6, 3.4)
        asm.add_cube("h_head", f"antler_stem_{tag}", [ax0, 40.7, -12.0], [ax1, 46.8, -10.2], material="gold")
        bx0, bx1 = _xr(3.5, 8.8)
        asm.add_cube("h_head", f"antler_beam_{tag}", [bx0, 45.2, -12.0], [bx1, 47.0, -10.2], material="cyan_glow")
        cx0, cx1 = _xr(7.0, 8.8)
        asm.add_cube("h_head", f"antler_tine1_{tag}", [cx0, 47.1, -12.0], [cx1, 53.5, -10.2], material="cyan_glow")
        dx0, dx1 = _xr(8.9, 13.0)
        asm.add_cube("h_head", f"antler_outer_{tag}", [dx0, 48.2, -11.8], [dx1, 50.0, -10.4], material="cyan_glow")
        ex0, ex1 = _xr(11.4, 13.0)
        asm.add_cube("h_head", f"antler_tine2_{tag}", [ex0, 50.1, -11.8], [ex1, 55.6, -10.4], material="cyan_glow")
        fx0, fx1 = _xr(3.8, 5.4)
        asm.add_cube("h_head", f"antler_brow_{tag}", [fx0, 46.0, -15.4], [fx1, 48.4, -12.1], material="cyan_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "neck": [("rotation", 0.0, (-4, 0, 0), "catmullrom"), ("rotation", 1.0, (5, 0, 0), "catmullrom"), ("rotation", 2.0, (-4, 0, 0), "catmullrom")],
            "h_head": [("rotation", 0.0, (2, -6, 0), "catmullrom"), ("rotation", 1.0, (-3, 6, 0), "catmullrom"), ("rotation", 2.0, (2, -6, 0), "catmullrom")],
            "tail": [("rotation", 0.0, (6, 0, 0), "catmullrom"), ("rotation", 1.0, (16, 0, 0), "catmullrom"), ("rotation", 2.0, (6, 0, 0), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-34, 0, 0), "catmullrom"),
                ("rotation", 1.20, (-38, 0, 0), "catmullrom"),
                ("rotation", 1.65, (6, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.85, (0, 5.5, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "fl_leg": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-58, 0, 0), "catmullrom"),
                ("rotation", 1.15, (-38, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "fr_leg": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.65, (-44, 0, 0), "catmullrom"),
                ("rotation", 1.25, (-64, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "fl_leg_low": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.70, (48, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "fr_leg_low": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.90, (52, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "neck": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.85, (18, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
            ],
        },
    )
    return asm


def _build_valkyrie_seraph_wings(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "valkyrie_seraph_wings",
        accent_material="gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("clasp", [8, 12, 8], parent="root")

    # Central gilded backplate clasp (strictly within [-16, 32])
    asm.add_cube("clasp", "backplate", [5.6, 8.0, 6.8], [10.4, 15.6, 9.2], material="gold", detail="armor_plate")
    asm.add_cube("clasp", "clasp_gem", [7.0, 10.6, 6.2], [9.0, 13.4, 6.75], material="cyan_glow", detail="magma_core")
    asm.add_cube("clasp", "clasp_crest", [7.2, 15.65, 7.2], [8.8, 18.2, 8.8], material="gold")

    # Symmetric multi-layered feathered wings (3 tiers of stepped pinions per side)
    for side, sgn in (("left", 1), ("right", -1)):
        wr = f"{side}_wing_root"
        wt = f"{side}_wing_tip"
        piv_x = 10.5 if sgn > 0 else 5.5
        asm.add_bone(wr, [piv_x, 14.0, 8.0], parent="clasp")

        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        x0, x1 = _xb(2.6, 11.2)
        asm.add_cube(wr, f"{side}_spar_in", [x0, 14.2, 7.1], [x1, 16.6, 8.9], material="gold", detail="armor_trim")
        # Inner Tier 1 (upper plumage)
        x0, x1 = _xb(2.8, 6.8)
        asm.add_cube(wr, f"{side}_feath_1a", [x0, 7.0, 7.3], [x1, 14.1, 8.7], material="white_feather", detail="feather_wing")
        x0, x1 = _xb(6.9, 11.0)
        asm.add_cube(wr, f"{side}_feath_1b", [x0, 4.6, 7.3], [x1, 14.1, 8.7], material="white_feather", detail="feather_wing")
        x0, x1 = _xb(3.6, 6.8)
        asm.add_cube(wr, f"{side}_feath_1c", [x0, 2.2, 7.5], [x1, 6.9, 8.5], material="gold")
        x0, x1 = _xb(7.1, 10.8)
        asm.add_cube(wr, f"{side}_feath_1d", [x0, 0.2, 7.5], [x1, 4.5, 8.5], material="gold_glow")

        # Outer Wing Tip Bone
        tip_piv_x = 19.3 if sgn > 0 else -3.3
        asm.add_bone(wt, [tip_piv_x, 15.4, 8.0], parent=wr)
        x0, x1 = _xb(11.3, 19.6)
        asm.add_cube(wt, f"{side}_spar_out", [x0, 15.0, 7.2], [x1, 17.4, 8.8], material="gold")
        x0, x1 = _xb(11.3, 15.6)
        asm.add_cube(wt, f"{side}_pinion_a", [x0, 6.0, 7.4], [x1, 14.9, 8.6], material="white_feather", detail="feather_wing")
        x0, x1 = _xb(15.7, 19.6)
        asm.add_cube(wt, f"{side}_pinion_b", [x0, 8.4, 7.4], [x1, 14.9, 8.6], material="white_feather", detail="feather_wing")
        x0, x1 = _xb(19.7, 23.2)
        asm.add_cube(wt, f"{side}_pinion_c", [x0, 11.4, 7.5], [x1, 18.6, 8.5], material="white_feather", detail="feather_wing")
        x0, x1 = _xb(11.6, 15.2)
        asm.add_cube(wt, f"{side}_tip_gold_a", [x0, 2.8, 7.6], [x1, 5.9, 8.4], material="gold_glow")
        x0, x1 = _xb(15.9, 19.2)
        asm.add_cube(wt, f"{side}_tip_gold_b", [x0, 5.2, 7.6], [x1, 8.3, 8.4], material="gold_glow")
        x0, x1 = _xb(20.0, 22.8)
        asm.add_cube(wt, f"{side}_tip_gold_c", [x0, 18.7, 7.6], [x1, 22.2, 8.4], material="gold_glow")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "left_wing_root": [("rotation", 0.0, (0, -14, 6), "catmullrom"), ("rotation", 1.0, (0, -24, 14), "catmullrom"), ("rotation", 2.0, (0, -14, 6), "catmullrom")],
            "right_wing_root": [("rotation", 0.0, (0, 14, -6), "catmullrom"), ("rotation", 1.0, (0, 24, -14), "catmullrom"), ("rotation", 2.0, (0, 14, -6), "catmullrom")],
            "left_wing_tip": [("rotation", 0.0, (0, -8, 4), "catmullrom"), ("rotation", 1.0, (0, -16, 10), "catmullrom"), ("rotation", 2.0, (0, -8, 4), "catmullrom")],
            "right_wing_tip": [("rotation", 0.0, (0, 8, -4), "catmullrom"), ("rotation", 1.0, (0, 16, -10), "catmullrom"), ("rotation", 2.0, (0, 8, -4), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 1.6,
        {
            "left_wing_root": [
                ("rotation", 0.0, (0, -12, 8), "catmullrom"),
                ("rotation", 0.45, (0, -42, 30), "catmullrom"),
                ("rotation", 0.90, (0, 22, -16), "catmullrom"),
                ("rotation", 1.6, (0, -12, 8), "catmullrom"),
            ],
            "right_wing_root": [
                ("rotation", 0.0, (0, 12, -8), "catmullrom"),
                ("rotation", 0.45, (0, 42, -30), "catmullrom"),
                ("rotation", 0.90, (0, -22, 16), "catmullrom"),
                ("rotation", 1.6, (0, 12, -8), "catmullrom"),
            ],
            "left_wing_tip": [
                ("rotation", 0.0, (0, -6, 6), "catmullrom"),
                ("rotation", 0.55, (0, -28, 22), "catmullrom"),
                ("rotation", 1.05, (0, 28, -18), "catmullrom"),
                ("rotation", 1.6, (0, -6, 6), "catmullrom"),
            ],
            "right_wing_tip": [
                ("rotation", 0.0, (0, 6, -6), "catmullrom"),
                ("rotation", 0.55, (0, 28, -22), "catmullrom"),
                ("rotation", 1.05, (0, -28, 18), "catmullrom"),
                ("rotation", 1.6, (0, 6, -6), "catmullrom"),
            ],
        },
    )
    return asm


def _build_wayfarer_adventurer_backpack(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "wayfarer_adventurer_backpack",
        accent_material="brass",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 0, 8])
    asm.add_bone("pack", [8, 8, 8], parent="root")

    # Main leather backpack body + top flap + twin straps & brass buckles
    asm.add_cube("pack", "bag_main", [2.5, 1.5, 4.5], [13.5, 14.5, 11.8], material="leather", detail="crate_panel")
    asm.add_cube("pack", "bag_bottom_pad", [2.2, 0.0, 4.2], [13.8, 1.45, 12.1], material="dark_oak")
    asm.add_cube("pack", "top_flap", [2.2, 14.55, 3.6], [13.8, 15.85, 12.2], material="leather_light")
    asm.add_cube("pack", "front_pouch", [4.0, 2.2, 2.2], [12.0, 8.6, 4.45], material="leather_light", detail="armor_trim")
    asm.add_cube("pack", "strap_l", [4.6, 8.7, 3.5], [6.2, 14.5, 4.45], material="dark_oak")
    asm.add_cube("pack", "strap_r", [9.8, 8.7, 3.5], [11.4, 14.5, 4.45], material="dark_oak")
    asm.add_cube("pack", "buckle_l", [4.4, 7.6, 1.6], [6.4, 9.6, 2.15], material="brass")
    asm.add_cube("pack", "buckle_r", [9.6, 7.6, 1.6], [11.6, 9.6, 2.15], material="brass")

    # Side pockets + corked potions
    asm.add_cube("pack", "pocket_l", [13.55, 2.4, 5.2], [16.0, 8.6, 11.0], material="leather_light")
    asm.add_cube("pack", "potion_ruby", [14.0, 8.65, 6.0], [15.6, 11.4, 7.6], material="ruby_glass")
    asm.add_cube("pack", "potion_cork_1", [14.3, 11.45, 6.3], [15.3, 12.4, 7.3], material="oak_wood")
    asm.add_cube("pack", "potion_mana", [14.0, 8.65, 8.4], [15.6, 11.4, 10.0], material="cyan_glow")
    asm.add_cube("pack", "potion_cork_2", [14.3, 11.45, 8.7], [15.3, 12.4, 9.7], material="oak_wood")

    asm.add_cube("pack", "pocket_r", [0.0, 2.4, 5.2], [2.45, 8.6, 11.0], material="leather_light")

    # Rolled crimson bedroll strapped across the top (segmented with brass strap rings)
    asm.add_cube("pack", "bedroll_r", [1.0, 15.9, 5.2], [4.15, 20.6, 10.8], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube("pack", "bedroll_strap_r", [4.2, 15.9, 4.7], [5.8, 21.0, 11.3], material="brass")
    asm.add_cube("pack", "bedroll_mid", [5.85, 15.9, 5.2], [10.15, 20.6, 10.8], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube("pack", "bedroll_strap_l", [10.2, 15.9, 4.7], [11.8, 21.0, 11.3], material="brass")
    asm.add_cube("pack", "bedroll_l", [11.85, 15.9, 5.2], [15.0, 20.6, 10.8], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube("pack", "bedroll_end_l", [15.05, 16.4, 5.8], [15.8, 20.1, 10.2], material="parchment")
    asm.add_cube("pack", "bedroll_end_r", [0.2, 16.4, 5.8], [0.95, 20.1, 10.2], material="parchment")

    # Strapped adventurer mini-pickaxe on the back
    asm.add_cube("pack", "tool_handle", [7.3, 3.0, 12.2], [8.7, 14.15, 13.5], material="oak_wood")
    asm.add_cube("pack", "tool_head", [3.6, 14.2, 12.25], [12.4, 15.8, 13.55], material="steel")

    # Swinging glowing adventurer lantern hanging from right-side brass hook
    asm.add_cube("pack", "lan_bracket", [-2.6, 12.2, 7.2], [2.45, 13.4, 8.8], material="brass")
    asm.add_bone("lantern", [-1.9, 12.1, 8.0], parent="pack")
    asm.add_cube("lantern", "lan_ring", [-2.4, 10.6, 7.5], [-1.4, 12.1, 8.5], material="brass")
    asm.add_cube("lantern", "lan_cap", [-3.5, 9.5, 6.4], [-0.3, 10.55, 9.6], material="brass")
    asm.add_cube("lantern", "lan_glow", [-3.1, 6.0, 6.8], [-0.7, 9.45, 9.2], material="gold_glow", detail="magma_core")
    asm.add_cube("lantern", "lan_base", [-3.5, 4.9, 6.4], [-0.3, 5.95, 9.6], material="brass")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "pack": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 0.8, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "lantern": [("rotation", 0.0, (-8, 0, 5), "catmullrom"), ("rotation", 1.0, (8, 0, -5), "catmullrom"), ("rotation", 2.0, (-8, 0, 5), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 1.8,
        {
            "pack": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.45, (0, 2.2, 0), "catmullrom"),
                ("position", 0.90, (0, -0.5, 0), "catmullrom"),
                ("position", 1.35, (0, 2.2, 0), "catmullrom"),
                ("position", 1.8, (0, 0, 0), "catmullrom"),
                ("rotation", 0.0, (0, 0, -4), "catmullrom"),
                ("rotation", 0.90, (0, 0, 4), "catmullrom"),
                ("rotation", 1.8, (0, 0, -4), "catmullrom"),
            ],
            "lantern": [
                ("rotation", 0.0, (-12, 0, 8), "catmullrom"),
                ("rotation", 0.45, (28, 0, -24), "catmullrom"),
                ("rotation", 0.90, (-30, 0, 26), "catmullrom"),
                ("rotation", 1.35, (22, 0, -18), "catmullrom"),
                ("rotation", 1.8, (-12, 0, 8), "catmullrom"),
            ],
        },
    )
    return asm


# ---------------------------------------------------------------------------
# Family 5: Custom GUI, HUD & Negative-Space Fonts (3 Pack Modules)
# ---------------------------------------------------------------------------

# Crisp 3x5 pixel bitmap font for ultra-sharp pixel badges & HUD overlays
PIXEL_FONT_3X5: Dict[str, Tuple[str, ...]] = {
    "A": (".#.", "#.#", "###", "#.#", "#.#"),
    "B": ("##.", "#.#", "##.", "#.#", "##."),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": ("##.", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "###"),
    "F": ("###", "#..", "##.", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "H": ("#.#", "#.#", "###", "#.#", "#.#"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
    "L": ("#..", "#..", "#..", "#..", "###"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#"),
    "N": ("#..#", "##.#", "#.##", "#..#", "#..#"),
    "O": (".#.", "#.#", "#.#", "#.#", ".#."),
    "P": ("##.", "#.#", "##.", "#..", "#.."),
    "Q": (".#.", "#.#", "#.#", "##.", "..#"),
    "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "V": ("#.#", "#.#", "#.#", "#.#", ".#."),
    "W": ("#...#", "#...#", "#.#.#", "##.##", "#...#"),
    "X": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Y": ("#.#", "#.#", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "#..", "###"),
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"),
    "3": ("###", "..#", ".##", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "###"),
    "+": ("...", ".#.", "###", ".#.", "..."),
    "-": ("...", "...", "###", "...", "..."),
    ".": ("...", "...", "...", "...", ".#."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    " ": ("...", "...", "...", "...", "..."),
}


def _measure_pixel_text(text: str, scale: int = 1) -> int:
    total = 0
    for ch in text.upper():
        glyph = PIXEL_FONT_3X5.get(ch, PIXEL_FONT_3X5[" "])
        gw = 2 if ch == " " else len(glyph[0])
        total += (gw + 1) * scale
    return max(0, total - scale)


def _draw_pixel_text(
    img: Image.Image,
    x: int,
    y: int,
    text: str,
    color: Tuple[int, int, int, int],
    shadow: Optional[Tuple[int, int, int, int]] = None,
    scale: int = 1,
) -> int:
    px = img.load()
    w, h = img.size
    cx = x
    for ch in text.upper():
        glyph = PIXEL_FONT_3X5.get(ch, PIXEL_FONT_3X5[" "])
        gw = 2 if ch == " " else len(glyph[0])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit != "#":
                    continue
                for sy in range(scale):
                    for sx in range(scale):
                        if shadow is not None:
                            sx_p = cx + gx * scale + sx + scale
                            sy_p = y + gy * scale + sy + scale
                            if 0 <= sx_p < w and 0 <= sy_p < h:
                                px[sx_p, sy_p] = shadow
                        dx_p = cx + gx * scale + sx
                        dy_p = y + gy * scale + sy
                        if 0 <= dx_p < w and 0 <= dy_p < h:
                            px[dx_p, dy_p] = color
        cx += (gw + 1) * scale
    return cx - x


def _generate_ornate_forge_chest_gui(out_dir: Path, engine: pp.OklabPaletteEngine) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builder = pp.ChestGuiOverlayBuilder(namespace=NAMESPACE, engine=engine)
    overlay_img = builder.render_overlay_png(rows=6, theme="volcanic_obsidian")
    px = overlay_img.load()

    # Customize into Blacksmith Forge Chest theme: ember gold rivets & anvil crest in header
    ember = (255, 146, 36, 255)
    ember_hi = (255, 224, 118, 255)
    iron_dark = (20, 22, 29, 255)
    for x in range(8, 168):
        if x % 12 == 0:
            px[x, 1] = ember_hi
            px[x, 220] = ember
    # Tiny 7x5 forged anvil icon on left header
    anvil_rows = ("#######", ".#####.", "..###..", ".#####.", "#######")
    for dy, row in enumerate(anvil_rows):
        for dx, bit in enumerate(row):
            if bit == "#":
                px[7 + dx, 6 + dy] = ember_hi if dy == 0 else ember
    # Highlight central forge crafting bay (rows 1..3, cols 2..6) with subtle ember trim
    for r in range(1, 4):
        for c in range(2, 7):
            sx, sy = 7 + c * 18, 17 + r * 18
            px[sx + 1, sy + 1] = ember
            px[sx + 16, sy + 1] = ember
            px[sx + 1, sy + 16] = (146, 70, 22, 255)
            px[sx + 16, sy + 16] = (146, 70, 22, 255)

    overlay_bytes = pp.encode_compressed_png_bytes(overlay_img, allow_lossy_quantize=False)
    overlay_name = "ornate_forge_chest_54"
    tex_rel = f"assets/{NAMESPACE}/textures/font/{overlay_name}.png"
    font_rel = f"assets/{NAMESPACE}/font/gui.json"
    (out_dir / tex_rel).parent.mkdir(parents=True, exist_ok=True)
    (out_dir / tex_rel).write_bytes(overlay_bytes)
    (out_dir / f"{overlay_name}.png").write_bytes(overlay_bytes)

    advances, offset_map = pp.build_full_negative_space_advances()
    font_doc = {
        "providers": [
            {"type": "space", "advances": advances},
            {
                "type": "bitmap",
                "file": f"{NAMESPACE}:font/{overlay_name}.png",
                "ascent": 21,
                "height": 256,
                "chars": ["\uE100"],
            },
        ]
    }
    font_path = out_dir / font_rel
    font_path.parent.mkdir(parents=True, exist_ok=True)
    font_path.write_text(json.dumps(font_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # Compose crisp 3x showcase PNG with real procedural 16x16 items placed in slots
    canvas_1x = Image.new("RGBA", (236, 252), (17, 19, 25, 255))
    ox, oy = 30, 15
    canvas_1x.alpha_composite(overlay_img.crop((0, 0, 176, 222)), (ox, oy))
    _draw_pixel_text(canvas_1x, ox + 18, oy + 7, "OMNI FORGE - MASTER SMITHY", (250, 214, 120, 255), shadow=iron_dark)
    _draw_pixel_text(canvas_1x, ox + 8, oy + 129, "INVENTORY", (175, 184, 202, 255), shadow=iron_dark)

    synth = pp.SpriteSynthesizer(palette_engine=engine)
    slot_items = [
        (0, 0, "badge", "solar_gold"),
        (0, 8, "key", "celestial_diamond"),
        (1, 2, "sword", "volcanic_obsidian"),
        (1, 3, "axe", "solar_gold"),
        (1, 4, "scythe", "amethyst_void"),
        (1, 5, "pickaxe", "celestial_diamond"),
        (1, 6, "wand", "emerald_warden"),
        (2, 2, "chestplate", "frost_steel"),
        (2, 3, "shield", "solar_gold"),
        (2, 4, "gem", "volcanic_obsidian"),
        (2, 5, "totem", "solar_gold"),
        (2, 6, "boss_icon", "amethyst_void"),
        (3, 4, "crate_icon", "solar_gold"),
        (5, 0, "gem", "emerald_warden"),
        (5, 4, "badge", "volcanic_obsidian"),
        (5, 8, "gem", "amethyst_void"),
    ]
    for r, c, arch, thm in slot_items:
        sp_img, _ = synth.generate_sprite(arch, theme=thm, size=16, seed=r * 13 + c * 7)
        sx = ox + 8 + c * 18
        sy = oy + 18 + r * 18
        canvas_1x.alpha_composite(sp_img, (sx, sy))

    # Add 5 hotbar items
    hotbar_items = [
        (0, "sword", "solar_gold"),
        (1, "pickaxe", "celestial_diamond"),
        (2, "axe", "volcanic_obsidian"),
        (3, "shield", "frost_steel"),
        (8, "gem", "amethyst_void"),
    ]
    for col, arch, thm in hotbar_items:
        sp_img, _ = synth.generate_sprite(arch, theme=thm, size=16, seed=99 + col * 11)
        canvas_1x.alpha_composite(sp_img, (ox + 8 + col * 18, oy + 197))

    # Upscale 3x crisp nearest-neighbor for showcase preview
    preview_3x = canvas_1x.resize((canvas_1x.width * 3, canvas_1x.height * 3), Image.Resampling.NEAREST)
    preview_path = out_dir / "ornate_forge_chest_gui_preview.png"
    pp.save_compressed_png(preview_3x, preview_path, allow_lossy_quantize=False)

    return {
        "ok": True,
        "overlay_png": str(out_dir / tex_rel),
        "font_json": str(font_path),
        "preview_png": str(preview_path),
        "negative_space_glyphs": len(advances),
        "offset_count": len(offset_map),
        "overlay_height": 256,
        "overlay_ascent": 21,
    }


def _generate_mmorpg_bossbar_skill_hud(out_dir: Path, engine: pp.OklabPaletteEngine) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    font_tex_dir = out_dir / f"assets/{NAMESPACE}/textures/font"
    font_tex_dir.mkdir(parents=True, exist_ok=True)

    # 1. Gilded Dragon BossBar (182x18 texture with 182x5 core health strip)
    bossbar = Image.new("RGBA", (182, 18), (0, 0, 0, 0))
    draw_b = ImageDraw.Draw(bossbar)
    draw_b.rectangle([0, 6, 181, 12], fill=(18, 16, 24, 255), outline=(218, 162, 48, 255))
    draw_b.rectangle([2, 7, 179, 11], fill=(38, 22, 30, 255))
    # 76% crimson-ember boss HP fill (exact 5px tall bar y=7..11)
    fill_w = int(177 * 0.76)
    for x in range(2, 2 + fill_w):
        frac = (x - 2) / max(1.0, float(fill_w))
        r = int(188 + 62 * frac)
        g = int(28 + 84 * frac)
        b = int(38 + 20 * (1.0 - frac))
        draw_b.line([(x, 7), (x, 11)], fill=(r, g, b, 255))
        draw_b.point((x, 7), fill=(min(255, r + 40), min(255, g + 45), min(255, b + 20), 255))
    # Dragon wing endcaps + center crown jewel
    for ex in (0, 1, 180, 181):
        draw_b.line([(ex, 3), (ex, 14)], fill=(238, 186, 62, 255))
    draw_b.rectangle([88, 3, 93, 14], fill=(238, 186, 62, 255), outline=(30, 22, 14, 255))
    draw_b.rectangle([89, 5, 92, 12], fill=(242, 56, 78, 255))
    bossbar_path = font_tex_dir / "hud_dragon_bossbar.png"
    pp.save_compressed_png(bossbar, bossbar_path, allow_lossy_quantize=False)

    # 2. 4-Slot Skill Hotbar (96x27) + 4 procedural 16x16 spell icons
    synth = pp.SpriteSynthesizer(palette_engine=engine)
    skill_specs = [
        ("skill_fireball", "gem", "volcanic_obsidian", "3.2"),
        ("skill_frost", "wand", "celestial_diamond", "RDY"),
        ("skill_slash", "sword", "amethyst_void", "7.5"),
        ("skill_shield", "shield", "solar_gold", "RDY"),
    ]
    hotbar = Image.new("RGBA", (96, 27), (0, 0, 0, 0))
    draw_h = ImageDraw.Draw(hotbar)
    draw_h.rectangle([0, 0, 95, 26], fill=(22, 25, 34, 240), outline=(202, 152, 48, 255))
    for idx, (sname, arch, thm, cd_txt) in enumerate(skill_specs):
        sx = 4 + idx * 23
        sy = 3
        draw_h.rectangle([sx - 1, sy - 1, sx + 16, sy + 16], fill=(14, 16, 23, 255), outline=(92, 104, 128, 255))
        sp_img, _ = synth.generate_sprite(arch, theme=thm, size=16, seed=500 + idx * 19)
        hotbar.alpha_composite(sp_img, (sx, sy))
        if cd_txt != "RDY":
            veil = Image.new("RGBA", (16, 16), (10, 12, 20, 130))
            hotbar.alpha_composite(veil, (sx, sy))
            _draw_pixel_text(hotbar, sx + 2, sy + 6, cd_txt, (255, 236, 130, 255), shadow=(12, 12, 16, 255))
        else:
            draw_h.rectangle([sx - 1, sy - 1, sx + 16, sy + 16], outline=(245, 204, 72, 255))
        _draw_pixel_text(hotbar, sx + 6, sy + 18, str(idx + 1), (220, 226, 240, 255))
    hotbar_path = font_tex_dir / "hud_skill_hotbar.png"
    pp.save_compressed_png(hotbar, hotbar_path, allow_lossy_quantize=False)

    # 3. Resource Bars (HP / Mana / Stamina, 112x22)
    res_bars = Image.new("RGBA", (112, 22), (0, 0, 0, 0))
    draw_r = ImageDraw.Draw(res_bars)
    bar_defs = [
        (1, "HP", 0.84, (218, 44, 62, 255), (255, 108, 120, 255)),
        (8, "MP", 0.68, (46, 146, 242, 255), (124, 204, 255, 255)),
        (15, "SP", 0.92, (46, 196, 118, 255), (128, 242, 176, 255)),
    ]
    for by, label, frac, col_main, col_hi in bar_defs:
        _draw_pixel_text(res_bars, 1, by, label, col_hi, shadow=(10, 12, 16, 255))
        draw_r.rectangle([12, by, 110, by + 5], fill=(16, 18, 26, 255), outline=(112, 122, 146, 255))
        fw = int(96 * frac)
        draw_r.rectangle([13, by + 1, 13 + fw, by + 4], fill=col_main)
        draw_r.line([(13, by + 1), (13 + fw, by + 1)], fill=col_hi)
    res_bars_path = font_tex_dir / "hud_resource_bars.png"
    pp.save_compressed_png(res_bars, res_bars_path, allow_lossy_quantize=False)

    # Emit assets/omnistudio/font/hud.json (height=22, ascent=7)
    advances, _ = pp.build_full_negative_space_advances()
    hud_font_doc = {
        "providers": [
            {"type": "space", "advances": advances},
            {
                "type": "bitmap",
                "file": f"{NAMESPACE}:font/hud_dragon_bossbar.png",
                "ascent": 7,
                "height": 22,
                "chars": ["\uE110"],
            },
            {
                "type": "bitmap",
                "file": f"{NAMESPACE}:font/hud_skill_hotbar.png",
                "ascent": 7,
                "height": 22,
                "chars": ["\uE111"],
            },
            {
                "type": "bitmap",
                "file": f"{NAMESPACE}:font/hud_resource_bars.png",
                "ascent": 7,
                "height": 22,
                "chars": ["\uE112"],
            },
        ]
    }
    hud_font_path = out_dir / f"assets/{NAMESPACE}/font/hud.json"
    hud_font_path.parent.mkdir(parents=True, exist_ok=True)
    hud_font_path.write_text(json.dumps(hud_font_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # Compose crisp 3x HUD Showcase Preview PNG
    scene = Image.new("RGBA", (260, 148), (18, 22, 31, 255))
    s_draw = ImageDraw.Draw(scene)
    # Subtle dark studio viewport grid background
    for gx in range(0, 260, 16):
        s_draw.line([(gx, 0), (gx, 148)], fill=(24, 29, 40, 255))
    for gy in range(0, 148, 16):
        s_draw.line([(0, gy), (260, gy)], fill=(24, 29, 40, 255))
    s_draw.rectangle([2, 2, 257, 145], outline=(60, 68, 86, 255))

    # Top: Dragon BossBar
    _draw_pixel_text(scene, 68, 10, "ABYSSAL SOVEREIGN   LV.80", (255, 224, 130, 255), shadow=(8, 10, 14, 255))
    scene.alpha_composite(bossbar, (39, 18))
    _draw_pixel_text(scene, 104, 38, "HP 15200 / 20000", (236, 178, 186, 255), shadow=(8, 10, 14, 255))

    # Bottom-left: Resource Bars, Bottom-right: Skill Hotbar
    _draw_pixel_text(scene, 14, 96, "VITALS", (184, 198, 222, 255), shadow=(8, 10, 14, 255))
    scene.alpha_composite(res_bars, (14, 106))
    _draw_pixel_text(scene, 148, 96, "ACTIVE SKILLS", (245, 208, 114, 255), shadow=(8, 10, 14, 255))
    scene.alpha_composite(hotbar, (148, 105))

    preview_3x = scene.resize((scene.width * 3, scene.height * 3), Image.Resampling.NEAREST)
    preview_path = out_dir / "mmorpg_bossbar_skill_hud_preview.png"
    pp.save_compressed_png(preview_3x, preview_path, allow_lossy_quantize=False)

    return {
        "ok": True,
        "font_json": str(hud_font_path),
        "bossbar_png": str(bossbar_path),
        "hotbar_png": str(hotbar_path),
        "resource_bars_png": str(res_bars_path),
        "preview_png": str(preview_path),
        "hud_height": 22,
        "hud_ascent": 7,
    }


def _generate_pixel_rank_badges_pack(out_dir: Path, engine: pp.OklabPaletteEngine) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    font_tex_dir = out_dir / f"assets/{NAMESPACE}/textures/font"
    font_tex_dir.mkdir(parents=True, exist_ok=True)

    # 8 crisp bevelled 9px-tall pixel rank badges
    rank_defs = [
        ("owner", "OWNER", "#DC2626", "#FEE2E2", "\uE200"),
        ("admin", "ADMIN", "#EA580C", "#FFEDD5", "\uE201"),
        ("dev", "DEV", "#0284C7", "#E0F2FE", "\uE202"),
        ("mod", "MOD", "#16A34A", "#DCFCE7", "\uE203"),
        ("mvp_plus", "MVP+", "#7C3AED", "#F3E8FF", "\uE204"),
        ("vip", "VIP", "#CA8A04", "#FEF9C3", "\uE205"),
        ("hero", "HERO", "#0D9488", "#CCFBF1", "\uE206"),
        ("member", "MEMBER", "#475569", "#F1F5F9", "\uE207"),
    ]

    providers: List[Dict[str, Any]] = []
    badge_imgs: Dict[str, Image.Image] = {}
    badge_paths: List[str] = []

    for slug, label, base_hex, txt_hex, glyph in rank_defs:
        ramp = engine.build_voxel_ramp_8(base_hex, metallic=False, dark_anchor=-0.05, max_L=0.84)
        txt_rgb = pp.hex_to_rgb(txt_hex)
        border_dark = (*ramp[0], 255)
        fill_bot = (*ramp[2], 255)
        fill_mid = (*ramp[3], 255)
        fill_top = (*ramp[5], 255)
        hi_rim = (*ramp[6], 255)

        text_w = _measure_pixel_text(label, scale=1)
        bw = text_w + 6
        bh = 9
        img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        px = img.load()
        for y in range(bh):
            for x in range(bw):
                is_corner = (x in (0, bw - 1)) and (y in (0, bh - 1))
                if is_corner:
                    continue
                if x == 0 or x == bw - 1 or y == 0 or y == bh - 1:
                    px[x, y] = border_dark
                elif y == 1:
                    px[x, y] = hi_rim if (1 < x < bw - 2) else fill_top
                elif y <= 3:
                    px[x, y] = fill_top
                elif y <= 6:
                    px[x, y] = fill_mid
                else:
                    px[x, y] = fill_bot
        _draw_pixel_text(img, 3, 2, label, (*txt_rgb, 255), shadow=border_dark, scale=1)

        b_path = font_tex_dir / f"rank_{slug}.png"
        pp.save_compressed_png(img, b_path, allow_lossy_quantize=False)
        badge_imgs[slug] = img
        badge_paths.append(str(b_path))
        providers.append(
            {
                "type": "bitmap",
                "file": f"{NAMESPACE}:font/rank_{slug}.png",
                "ascent": 8,
                "height": 9,
                "chars": [glyph],
            }
        )

    default_font_path = out_dir / "assets/minecraft/font/default.json"
    default_font_path.parent.mkdir(parents=True, exist_ok=True)
    default_font_path.write_text(
        json.dumps({"providers": providers}, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )

    # Compose crisp 3x Chat + Tablist Showcase Preview PNG
    scene = Image.new("RGBA", (304, 152), (16, 18, 25, 255))
    sd = ImageDraw.Draw(scene)

    # Left panel: Realistic Minecraft Chat Box
    sd.rectangle([6, 6, 190, 144], fill=(12, 14, 19, 235), outline=(54, 62, 78, 255))
    _draw_pixel_text(scene, 12, 11, "SERVER CHAT PREVIEW", (150, 162, 186, 255))
    chat_rows = [
        ("owner", "ARCADIA:", "WELCOME TO OMNISMP"),
        ("admin", "VEX:", "BOSS EVENT AT SPAWN"),
        ("dev", "KAI:", "PATCH 2.4 DEPLOYED"),
        ("mod", "LYRA:", "KEEP CHAT FRIENDLY"),
        ("mvp_plus", "ORION:", "LFG CRYSTAL RAID"),
        ("vip", "SORA:", "SELLING SOLARIS AXE"),
        ("hero", "NOVA:", "CLEARED ABYSSAL"),
        ("member", "FINN:", "GG EVERYONE"),
    ]
    for idx, (slug, player, msg) in enumerate(chat_rows):
        ry = 23 + idx * 14
        b_img = badge_imgs[slug]
        scene.alpha_composite(b_img, (11, ry))
        nx = 11 + b_img.width + 3
        nx += _draw_pixel_text(scene, nx, ry + 2, player, (242, 245, 252, 255), shadow=(8, 8, 12, 255))
        _draw_pixel_text(scene, nx + 2, ry + 2, msg, (194, 202, 218, 255))

    # Right panel: Realistic Minecraft Tablist
    sd.rectangle([196, 6, 298, 144], fill=(14, 17, 24, 240), outline=(88, 72, 42, 255))
    _draw_pixel_text(scene, 208, 11, "OMNISMP NETWORK", (250, 212, 98, 255), shadow=(8, 8, 12, 255))
    sd.line([(200, 19), (294, 19)], fill=(180, 138, 48, 255))
    tab_names = [
        ("owner", "ARCADIA"),
        ("admin", "VEX"),
        ("dev", "KAI"),
        ("mod", "LYRA"),
        ("mvp_plus", "ORION"),
        ("vip", "SORA"),
        ("hero", "NOVA"),
        ("member", "FINN"),
    ]
    for idx, (slug, pname) in enumerate(tab_names):
        ry = 24 + idx * 14
        sd.rectangle([200, ry - 1, 294, ry + 10], fill=(24, 28, 38, 255))
        b_img = badge_imgs[slug]
        scene.alpha_composite(b_img, (202, ry))
        _draw_pixel_text(scene, 204 + b_img.width + 2, ry + 2, pname, (238, 242, 248, 255))
        # 4-bar green ping indicator on right
        for bar in range(4):
            bx = 284 + bar * 2
            bh_px = 2 + bar
            sd.line([(bx, ry + 8 - bh_px), (bx, ry + 8)], fill=(74, 222, 128, 255))

    preview_3x = scene.resize((scene.width * 3, scene.height * 3), Image.Resampling.NEAREST)
    preview_path = out_dir / "pixel_rank_badges_pack_preview.png"
    pp.save_compressed_png(preview_3x, preview_path, allow_lossy_quantize=False)

    return {
        "ok": True,
        "font_json": str(default_font_path),
        "badge_count": len(badge_paths),
        "badge_pngs": badge_paths,
        "preview_png": str(preview_path),
        "rank_height": 9,
        "rank_ascent": 8,
    }


# ---------------------------------------------------------------------------
# Public Generation, Audit, Rendering & Pack Compilation APIs
# ---------------------------------------------------------------------------

_BUILDER_DISPATCH: Dict[str, Callable[[Optional[Mapping[str, str]]], StudioAssembler]] = {
    "abyssal_sovereign_boss": _build_abyssal_sovereign_boss,
    "infernal_elder_dragon": _build_infernal_elder_dragon,
    "crystal_colossus_boss": _build_crystal_colossus_boss,
    "soul_reaper_wraith": _build_soul_reaper_wraith,
    "solaris_greatsword_3d": _build_solaris_greatsword_3d,
    "solaris_battleaxe_3d": _build_solaris_battleaxe_3d,
    "solaris_astral_scythe_3d": _build_solaris_astral_scythe_3d,
    "solaris_runed_pickaxe_3d": _build_solaris_runed_pickaxe_3d,
    "arcanist_spell_table": _build_arcanist_spell_table,
    "mimic_treasure_chest": _build_mimic_treasure_chest,
    "royal_dragon_throne": _build_royal_dragon_throne,
    "abyssal_lanternfish_fishing": _build_abyssal_lanternfish,
    "nine_tail_kitsune_pet": _build_nine_tail_kitsune_pet,
    "runebound_war_stag_mount": _build_runebound_war_stag_mount,
    "valkyrie_seraph_wings": _build_valkyrie_seraph_wings,
    "wayfarer_adventurer_backpack": _build_wayfarer_adventurer_backpack,
}

_DISPLAY_MAP: Dict[str, Dict[str, Dict[str, List[float]]]] = {
    "solaris_greatsword_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_battleaxe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_astral_scythe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_runed_pickaxe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "arcanist_spell_table": FURNITURE_DISPLAY_TRANSFORMS,
    "mimic_treasure_chest": FURNITURE_DISPLAY_TRANSFORMS,
    "royal_dragon_throne": FURNITURE_DISPLAY_TRANSFORMS,
    "abyssal_lanternfish_fishing": WEAPON_DISPLAY_TRANSFORMS,
    "valkyrie_seraph_wings": WINGS_DISPLAY_TRANSFORMS,
    "wayfarer_adventurer_backpack": BACKPACK_DISPLAY_TRANSFORMS,
}


def generate_asset(
    asset_id: str,
    out_dir: Path | str,
    palette_override: Optional[Mapping[str, str]] = None,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
) -> Dict[str, Any]:
    """Generate, geometry-audit, and optionally render one flagship asset by ID."""
    if asset_id not in CATALOG:
        valid = ", ".join(sorted(CATALOG.keys()))
        raise KeyError(f"Unknown asset_id '{asset_id}'. Available: {valid}")

    spec = CATALOG[asset_id]
    base_dir = Path(out_dir)
    asset_dir = base_dir / spec.family / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    engine = pp.OklabPaletteEngine()

    # Family 5: UI / HUD / Font Packs
    if spec.is_ui_pack:
        if asset_id == "ornate_forge_chest_gui":
            res = _generate_ornate_forge_chest_gui(asset_dir, engine)
        elif asset_id == "mmorpg_bossbar_skill_hud":
            res = _generate_mmorpg_bossbar_skill_hud(asset_dir, engine)
        else:
            res = _generate_pixel_rank_badges_pack(asset_dir, engine)
        return {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "asset_dir": str(asset_dir),
            **res,
        }

    # Special multi-stage crop asset (4 MC JSON stages + combined .bbmodel)
    if spec.is_multi_stage:
        stage_json_paths: List[Path] = []
        stage_audits: List[Dict[str, Any]] = []
        final_bb_path = asset_dir / f"{asset_id}.bbmodel"
        final_bb_audit: Dict[str, Any] = {}

        for st in range(4):
            asm = _build_starlight_berry_stage(st, palette_override=palette_override)
            bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
            if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
                raise RuntimeError(
                    f"OBB geometry defect in {asset_id} stage {st}: {diagnose_obb_defects(bb_dict)}"
                )
            tex_name = f"starlight_berry_crop_stage_{st}"
            (asset_dir / f"{tex_name}.png").write_bytes(albedo_bytes)
            (asset_dir / f"{tex_name}_e.png").write_bytes(emissive_bytes)
            mc_doc = asm.build_mc_json_dict(
                texture_ref=f"{NAMESPACE}:item/{tex_name}",
                display_transforms=CROP_DISPLAY_TRANSFORMS,
            )
            mc_val = validate_mc_json_constraints(mc_doc, label=tex_name)
            if not mc_val["ok"]:
                raise RuntimeError(f"MC JSON validation failed for {tex_name}: {mc_val['errors']}")
            jp = asset_dir / f"{tex_name}.json"
            jp.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
            stage_json_paths.append(jp)
            stage_audits.append(mc_val["obb_audit"])
            if st == 3:
                final_bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
                (asset_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
                (asset_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)
                final_bb_audit = bb_audit

        render_info: Dict[str, Any] = {}
        if render_gifs:
            tt_gif = asset_dir / f"{asset_id}_turntable.gif"
            act_gif = asset_dir / f"{asset_id}_action.gif"
            contact_png = asset_dir / f"{asset_id}_contact.png"
            render_info["turntable"] = bb_renderer.render_turntable_gif(
                stage_json_paths[-1],
                tt_gif,
                clip=None,
                frames=gif_frames,
                fps=18,
                size=gif_size,
                pitch_deg=spec.default_pitch,
                start_yaw_deg=spec.default_yaw,
            )
            render_info["action"] = bb_renderer.render_multi_stage_gif(
                stage_json_paths,
                act_gif,
                frames_per_stage=max(6, gif_frames // 4),
                fps=12,
                size=gif_size,
                rotate_360=True,
                pitch_deg=spec.default_pitch,
                start_yaw_deg=spec.default_yaw,
                contact_png=contact_png,
            )

        return {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(asset_dir),
            "bbmodel_path": str(final_bb_path),
            "stage_json_paths": [str(p) for p in stage_json_paths],
            "obb_audit": final_bb_audit,
            "stage_obb_audits": stage_audits,
            "render": render_info,
            "ok": True,
        }

    # Standard 3D Asset (.bbmodel + optional MC 3D .json + optional animated .png.mcmeta)
    asm = _BUILDER_DISPATCH[asset_id](palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
    if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
        raise RuntimeError(
            f"OBB geometry defect in {asset_id}: overlap={bb_audit['interpenetrating_pairs']} "
            f"zfight={bb_audit['coplanar_zfight_pairs']} details={diagnose_obb_defects(bb_dict)[:8]}"
        )

    bb_path = asset_dir / f"{asset_id}.bbmodel"
    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    (asset_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
    (asset_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "family": spec.family,
        "title": spec.title,
        "action_label": spec.action_label,
        "asset_dir": str(asset_dir),
        "bbmodel_path": str(bb_path),
        "obb_audit": bb_audit,
        "ok": True,
    }

    if spec.has_mc_json:
        tex_ref = f"{NAMESPACE}:item/{asset_id}"
        if spec.has_anim_texture:
            anim_a, anim_e, mcmeta_b = make_animated_strip_png(albedo_bytes, emissive_bytes, n_frames=4, frametime=2)
            (asset_dir / f"{asset_id}_anim.png").write_bytes(anim_a)
            (asset_dir / f"{asset_id}_anim_e.png").write_bytes(anim_e)
            (asset_dir / f"{asset_id}_anim.png.mcmeta").write_bytes(mcmeta_b)
            result["anim_png"] = str(asset_dir / f"{asset_id}_anim.png")
            result["anim_mcmeta"] = str(asset_dir / f"{asset_id}_anim.png.mcmeta")

        mc_doc = asm.build_mc_json_dict(
            texture_ref=tex_ref,
            display_transforms=_DISPLAY_MAP[asset_id],
        )
        mc_val = validate_mc_json_constraints(mc_doc, label=asset_id)
        if not mc_val["ok"]:
            raise RuntimeError(f"MC 3D JSON validation failed for {asset_id}: {mc_val['errors']}")
        mc_path = asset_dir / f"{asset_id}.json"
        mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        result["mc_json_path"] = str(mc_path)
        result["mc_obb_audit"] = mc_val["obb_audit"]

    # Bonus companion Fishing Rod + Cast Fishing Rod JSONs for abyssal_lanternfish_fishing
    if asset_id == "abyssal_lanternfish_fishing":
        rod_paths: List[str] = []
        for is_cast in (False, True):
            r_asm = _build_runed_fishing_rod(cast=is_cast, palette_override=palette_override)
            r_bb, r_alb, r_em = r_asm.build_dict()
            r_name = "runed_fishing_rod_cast" if is_cast else "runed_fishing_rod"
            (asset_dir / f"{r_name}.png").write_bytes(r_alb)
            (asset_dir / f"{r_name}_e.png").write_bytes(r_em)
            overrides = (
                [{"predicate": {"cast": 1}, "model": f"{NAMESPACE}:item/runed_fishing_rod_cast"}]
                if not is_cast
                else None
            )
            r_doc = r_asm.build_mc_json_dict(
                texture_ref=f"{NAMESPACE}:item/{r_name}",
                display_transforms=WEAPON_DISPLAY_TRANSFORMS,
                extra_overrides=overrides,
            )
            r_val = validate_mc_json_constraints(r_doc, label=r_name)
            if not r_val["ok"]:
                raise RuntimeError(f"MC 3D JSON validation failed for {r_name}: {r_val['errors']}")
            rp = asset_dir / f"{r_name}.json"
            rp.write_text(json.dumps(r_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
            rod_paths.append(str(rp))
        result["rod_json_paths"] = rod_paths

    if render_gifs:
        tt_gif = asset_dir / f"{asset_id}_turntable.gif"
        act_gif = asset_dir / f"{asset_id}_action.gif"
        contact_png = asset_dir / f"{asset_id}_contact.png"
        tt_info = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip="idle",
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
        )
        act_info = bb_renderer.render_action_gif(
            bb_path,
            act_gif,
            clip="attack",
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=16.0,
            contact_png=contact_png,
        )
        result["render"] = {"turntable": tt_info, "action": act_info}

    return result


def compile_all_in_one_pack(assets_dir: Path | str, out_zip: Path | str) -> Dict[str, Any]:
    """Compile all generated 3D JSONs, animated textures, fonts, GUIs, and .bbmodel blueprints into a verified ZIP."""
    src_root = Path(assets_dir)
    zip_path = Path(out_zip)
    engine = pp.OklabPaletteEngine()
    compiler = pp.ResourcePackCompiler(
        namespace=NAMESPACE,
        pack_name="OmniStudio-AllInOne-Pack",
        version="1.0.0",
        description="OmniSMP 5-Family Blockbench Studio Pack (MC 1.21.4-26.3+)",
        engine=engine,
    )

    files_map: Dict[str, bytes] = {
        "pack.mcmeta": compiler._pack_mcmeta_bytes("universal"),
        "pack.png": pp._build_pack_icon_png(engine, theme="solar_gold", archetype="gem", compress_png=True),
    }

    # Collect all 3D models, textures, items, blueprints, and UI fonts from generated asset folders
    for spec in CATALOG.values():
        adir = src_root / spec.family / spec.asset_id
        if not adir.is_dir():
            continue

        # Blueprints (.bbmodel)
        bb_file = adir / f"{spec.asset_id}.bbmodel"
        if bb_file.is_file():
            files_map[f"modelengine/blueprints/{spec.asset_id}.bbmodel"] = bb_file.read_bytes()

        # Multi-stage crops
        if spec.is_multi_stage:
            for st in range(4):
                sname = f"starlight_berry_crop_stage_{st}"
                jp = adir / f"{sname}.json"
                tp = adir / f"{sname}.png"
                ep = adir / f"{sname}_e.png"
                if jp.is_file() and tp.is_file():
                    files_map[f"assets/{NAMESPACE}/models/item/{sname}.json"] = jp.read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{sname}.png"] = tp.read_bytes()
                    if ep.is_file():
                        files_map[f"assets/{NAMESPACE}/textures/item/{sname}_e.png"] = ep.read_bytes()
                    item_def = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{sname}"}}
                    files_map[f"assets/{NAMESPACE}/items/{sname}.json"] = (
                        json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
                    ).encode("utf-8")
            continue

        # Standard MC 3D JSON models
        if spec.has_mc_json:
            jp = adir / f"{spec.asset_id}.json"
            if jp.is_file():
                files_map[f"assets/{NAMESPACE}/models/item/{spec.asset_id}.json"] = jp.read_bytes()
                if spec.has_anim_texture and (adir / f"{spec.asset_id}_anim.png").is_file():
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = (
                        adir / f"{spec.asset_id}_anim.png"
                    ).read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png.mcmeta"] = (
                        adir / f"{spec.asset_id}_anim.png.mcmeta"
                    ).read_bytes()
                    if (adir / f"{spec.asset_id}_anim_e.png").is_file():
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = (
                            adir / f"{spec.asset_id}_anim_e.png"
                        ).read_bytes()
                elif (adir / f"{spec.asset_id}.png").is_file():
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = (
                        adir / f"{spec.asset_id}.png"
                    ).read_bytes()
                    if (adir / f"{spec.asset_id}_e.png").is_file():
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = (
                            adir / f"{spec.asset_id}_e.png"
                        ).read_bytes()
                item_def = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{spec.asset_id}"}}
                files_map[f"assets/{NAMESPACE}/items/{spec.asset_id}.json"] = (
                    json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
                ).encode("utf-8")

            # Companion fishing rod + cast rod
            if spec.asset_id == "abyssal_lanternfish_fishing":
                for rname in ("runed_fishing_rod", "runed_fishing_rod_cast"):
                    rjp = adir / f"{rname}.json"
                    rtp = adir / f"{rname}.png"
                    if rjp.is_file() and rtp.is_file():
                        files_map[f"assets/{NAMESPACE}/models/item/{rname}.json"] = rjp.read_bytes()
                        files_map[f"assets/{NAMESPACE}/textures/item/{rname}.png"] = rtp.read_bytes()
                rod_item_def = {
                    "model": {
                        "type": "minecraft:condition",
                        "property": "minecraft:fishing_rod/cast",
                        "on_true": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/runed_fishing_rod_cast"},
                        "on_false": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/runed_fishing_rod"},
                    }
                }
                files_map[f"assets/{NAMESPACE}/items/runed_fishing_rod.json"] = (
                    json.dumps(rod_item_def, indent=2, ensure_ascii=True) + "\n"
                ).encode("utf-8")

        # Family 5: copy all assets/** files cleanly
        if spec.is_ui_pack:
            assets_sub = adir / "assets"
            if assets_sub.is_dir():
                for fpath in sorted(assets_sub.rglob("*")):
                    if fpath.is_file():
                        rel = fpath.relative_to(adir).as_posix()
                        files_map[rel] = fpath.read_bytes()

    pack_info = pp._write_deterministic_zip(files_map, zip_path)
    val = pp.validate_resource_pack(zip_path)
    return {
        "ok": val.ok,
        "zip_path": str(zip_path),
        "file_count": len(files_map),
        "pack_info": pack_info,
        "validation": val.to_dict(),
    }


def generate_all_studio_showcase(
    out_dir: Path | str,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
) -> Dict[str, Any]:
    """Generate, OBB-audit, render, and package all 20 flagship assets across all 5 families."""
    t0 = time.perf_counter()
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)

    results: Dict[str, Dict[str, Any]] = {}
    family_counts: Dict[str, int] = {}
    total_overlaps = 0
    total_zfights = 0
    gif_count = 0
    gif_total_bytes = 0

    for asset_id, spec in CATALOG.items():
        res = generate_asset(
            asset_id,
            out_dir=root,
            render_gifs=render_gifs,
            gif_size=gif_size,
            gif_frames=gif_frames,
        )
        results[asset_id] = res
        family_counts[spec.family] = family_counts.get(spec.family, 0) + 1

        if "obb_audit" in res:
            total_overlaps += int(res["obb_audit"]["interpenetrating_pairs"])
            total_zfights += int(res["obb_audit"]["coplanar_zfight_pairs"])
        if "render" in res:
            for r_key in ("turntable", "action"):
                r_item = res["render"].get(r_key)
                if isinstance(r_item, dict) and r_item.get("gif_bytes"):
                    gif_count += 1
                    gif_total_bytes += int(r_item["gif_bytes"])

    zip_path = root / "OmniStudio-AllInOne-Pack-MC1.21.4-26.3.zip"
    pack_report = compile_all_in_one_pack(root, zip_path)

    elapsed_sec = round(time.perf_counter() - t0, 2)
    manifest = {
        "schema_version": "5.0",
        "namespace": NAMESPACE,
        "total_assets": len(results),
        "family_counts": family_counts,
        "total_3d_models": sum(1 for s in CATALOG.values() if s.has_bbmodel),
        "total_overlaps": total_overlaps,
        "total_z_fights": total_zfights,
        "gif_count": gif_count,
        "gif_total_bytes": gif_total_bytes,
        "elapsed_seconds": elapsed_sec,
        "all_in_one_pack": pack_report,
        "assets": results,
    }
    manifest_path = root / "studio_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_blockbench_studio",
        description="OmniSMP 5-Family Blockbench (.bbmodel), MC 3D (.json), and UI/HUD/Font Studio.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List all 20 flagship studio assets across 5 families.")
    p_list.add_argument("--family", default=None, help="Optional family filter.")

    p_gen = sub.add_parser("generate", help="Generate and audit a single asset by ID.")
    p_gen.add_argument("asset_id", help="Asset ID from catalog.")
    p_gen.add_argument("--out", required=True, help="Output directory.")
    p_gen.add_argument("--no-gifs", action="store_true", help="Skip GIF rendering.")
    p_gen.add_argument("--gif-size", type=int, default=480, help="Square GIF resolution in pixels.")
    p_gen.add_argument("--gif-frames", type=int, default=36, help="Frames per GIF.")

    p_all = sub.add_parser("generate-all", help="Generate, audit, render, and package all 20 assets.")
    p_all.add_argument("--out", required=True, help="Output showcase directory.")
    p_all.add_argument("--no-gifs", action="store_true", help="Skip GIF rendering.")
    p_all.add_argument("--gif-size", type=int, default=480, help="Square GIF resolution in pixels.")
    p_all.add_argument("--gif-frames", type=int, default=36, help="Frames per GIF.")

    p_pack = sub.add_parser("compile-pack", help="Compile generated assets into an all-in-one ZIP pack.")
    p_pack.add_argument("--assets-dir", required=True, help="Directory containing generated studio families.")
    p_pack.add_argument("--out-zip", required=True, help="Output ZIP file path.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.cmd == "list":
        print(json.dumps(list_assets(family=args.family), indent=2, ensure_ascii=True))
        return 0
    if args.cmd == "generate":
        res = generate_asset(
            args.asset_id,
            out_dir=Path(args.out),
            render_gifs=not args.no_gifs,
            gif_size=args.gif_size,
            gif_frames=args.gif_frames,
        )
        print(json.dumps(res, indent=2, ensure_ascii=True))
        return 0
    if args.cmd == "generate-all":
        res = generate_all_studio_showcase(
            out_dir=Path(args.out),
            render_gifs=not args.no_gifs,
            gif_size=args.gif_size,
            gif_frames=args.gif_frames,
        )
        summary = {k: v for k, v in res.items() if k != "assets"}
        print(json.dumps(summary, indent=2, ensure_ascii=True))
        return 0
    if args.cmd == "compile-pack":
        res = compile_all_in_one_pack(Path(args.assets_dir), Path(args.out_zip))
        print(json.dumps(res, indent=2, ensure_ascii=True))
        return 0 if res.get("ok") else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

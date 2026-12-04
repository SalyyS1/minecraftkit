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

import omni_anim_engine as anim_engine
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

# Material palette specs: (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain)
STUDIO_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    # Legacy and core metals & armor
    "dark_steel": ("#363E50", True, False, "metal_dark", "bevel", "metal_brushed"),
    "abyssal_plate": ("#2E374D", True, False, "metal_dark", "bevel", "metal_brushed"),
    "steel": ("#7A8BA3", True, False, "metal_bright", "bevel", "metal_brushed"),
    "iron": ("#596373", True, False, "metal_dark", "bevel", "metal_brushed"),
    "gold": ("#EAB238", True, False, "metal_bright", "bevel", "metal_brushed"),
    "royal_gold": ("#F5C242", True, False, "metal_bright", "bevel", "metal_brushed"),
    "brass": ("#C8943F", True, False, "metal_bright", "bevel", "metal_brushed"),
    "stag_silver": ("#A6B3C9", True, False, "metal_bright", "bevel", "metal_brushed"),
    "mithril_silver": ("#C8D4E6", True, False, "metal_bright", "bevel", "metal_brushed"),
    "lacquer_black": ("#1E202B", True, False, "metal_dark", "bevel", "metal_brushed"),
    # Stone, mineral, obsidian, horn & bone
    "obsidian": ("#261E36", False, False, "metal_dark", "masonry", "stone_chisel"),
    "basalt": ("#464B59", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "basalt_carved": ("#3E4454", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "stone": ("#737885", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "soil": ("#573E2C", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "horn_dark": ("#22283E", False, False, "stone_mineral", "bevel", "stone_chisel"),
    "bone": ("#E8DEC8", False, False, "ivory_light", "borderless", "stone_chisel"),
    "ivory": ("#F2ECE0", False, False, "ivory_light", "borderless", "stone_chisel"),
    "wax": ("#EFEAE0", False, False, "ivory_light", "borderless", "fur_tuft"),
    "parchment": ("#EAD9B2", False, False, "ivory_light", "borderless", "cloth_weave"),
    # Luminous whites, snow fur & seraph plumage
    "snow_fur": ("#FAF7F2", False, False, "snow_fur", "borderless", "fur_tuft"),
    "cream_belly": ("#F3ECE1", False, False, "snow_fur", "borderless", "fur_tuft"),
    "arctic_fur": ("#F2F6FA", False, False, "snow_fur", "borderless", "fur_tuft"),
    "fox_cream": ("#F5EFE4", False, False, "snow_fur", "borderless", "fur_tuft"),
    "seraph_feather": ("#F8FAFC", False, False, "feather_white", "borderless", "feather_barb"),
    "white_feather": ("#F4F7FB", False, False, "feather_white", "borderless", "feather_barb"),
    # Vibrant fabrics, cloaks & silks
    "shrine_vermilion": ("#E03A2E", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "crimson_cloth": ("#B82538", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "velvet": ("#8E1E3A", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "dark_cloak": ("#273047", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "wraith_shroud": ("#252F4A", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "sakura_pink": ("#F9A8D4", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "azure_silk": ("#38BDF8", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "celestial_indigo": ("#3730A3", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    # Organic fur, hide, leather & skin
    "fox_fur": ("#E87A30", False, False, "warm_fur", "borderless", "fur_tuft"),
    "fox_orange": ("#EA7B30", False, False, "warm_fur", "borderless", "fur_tuft"),
    "fox_ear_pink": ("#F4B4C6", False, False, "organic_skin", "borderless", "fur_tuft"),
    "warm_skin": ("#E6B89C", False, False, "organic_skin", "borderless", "fur_tuft"),
    "stag_hide": ("#5D5070", False, False, "warm_fur", "borderless", "fur_tuft"),
    "stag_coat_silver": ("#C4CEDE", False, False, "warm_fur", "borderless", "fur_tuft"),
    "leather": ("#8A5330", False, False, "warm_fur", "bevel", "cloth_weave"),
    "leather_light": ("#BA7D4D", False, False, "warm_fur", "bevel", "cloth_weave"),
    # Dragon & aquatic scales
    "dragon_scale": ("#48232E", False, False, "warm_fur", "borderless", "scale_drake"),
    "dragon_crimson_scale": ("#C83A44", False, False, "warm_fur", "borderless", "scale_drake"),
    "dragon_obsidian_scale": ("#463C5E", False, False, "metal_dark", "borderless", "scale_drake"),
    "dragon_belly": ("#9B564A", False, False, "warm_fur", "borderless", "scale_drake"),
    "deep_scale": ("#1E4670", False, False, "cloth_vibrant", "borderless", "scale_drake"),
    "fin_blue": ("#3488B0", False, False, "crystal_translucent", "borderless", "feather_barb"),
    # Wood & organic foliage
    "oak_wood": ("#9C683C", False, False, "wood_organic", "bevel", "wood_plank"),
    "dark_oak": ("#5C3B23", False, False, "wood_organic", "bevel", "wood_plank"),
    "cherry_wood": ("#B4654A", False, False, "wood_organic", "bevel", "wood_plank"),
    "bamboo_green": ("#65A34E", False, False, "foliage_organic", "borderless", "wood_plank"),
    "leaf_green": ("#3E9444", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    "stem_green": ("#528538", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    "moss_foliage": ("#2F7D3B", False, False, "foliage_organic", "borderless", "foliage_leaf"),
    # Crystals & translucent gems
    "jade_emerald": ("#10B981", False, False, "crystal_translucent", "bevel", "crystal_facet"),
    "frost_ice": ("#BAE6FD", False, False, "crystal_translucent", "bevel", "crystal_facet"),
    "ruby_glass": ("#D9304C", False, False, "crystal_translucent", "bevel", "crystal_facet"),
    # Emissive energy & spirit fire
    "crimson_glow": ("#F43F5E", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "magma_glow": ("#FF6B1A", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "fire_core": ("#FFF394", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "fire_mid": ("#FF9224", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "fire_tip": ("#E0361C", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "amethyst_glow": ("#B060FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "teal_glow": ("#22E0D0", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "cyan_glow": ("#0EA5E9", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "gold_glow": ("#EAB308", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "star_berry": ("#60B0FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "emerald_glow": ("#34E0A1", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "blizzard_glow": ("#0284C7", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "spirit_fire_cyan": ("#0EA5E9", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "spirit_fire_gold": ("#EAB308", False, True, "emissive_vivid", "borderless", "energy_pulse"),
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
        uv_padding: int = 1,
        use_physics_anim: bool = True,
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
        self.uv_padding = max(0, int(uv_padding))
        self.use_physics_anim = bool(use_physics_anim)
        self._last_cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._last_albedo_bytes: bytes = b""
        self._last_emissive_bytes: bytes = b""

    def _build_studio_ramps(
        self,
    ) -> Tuple[
        Dict[str, List[Tuple[int, int, int]]],
        set[str],
        Dict[str, Tuple[str, str]],
    ]:
        crisp_emissives = {
            "cyan_glow",
            "gold_glow",
            "spirit_fire_cyan",
            "spirit_fire_gold",
            "blizzard_glow",
        }
        ramps: Dict[str, List[Tuple[int, int, int]]] = {}
        emissive_set: set[str] = set()
        surface_meta: Dict[str, Tuple[str, str]] = {}
        for mat_name, (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain) in STUDIO_MATERIAL_DEFS.items():
            eff_hex = self.palette_override.get(mat_name, hex_col)
            ramp = self.engine.build_voxel_ramp_8(
                eff_hex,
                metallic=metallic,
                emissive=emissive,
                surface_mode=surface_mode,
            )
            if mat_name in crisp_emissives:
                # Cap top highlight lightness so cyan/gold glow pops crisply on white backdrops.
                tuned: List[Tuple[int, int, int]] = []
                for idx, rgb in enumerate(ramp):
                    lv, cv, hv = pp.rgb_to_oklch(rgb)
                    if idx >= 5:
                        cap_l = 0.78 if mat_name == "blizzard_glow" else (0.82 if "cyan" in mat_name else 0.85)
                        lv = min(lv, cap_l)
                        cv = max(cv, 0.135)
                    tuned.append(pp.clip_oklch_to_srgb(lv, cv, hv))
                ramp = tuned
            ramps[mat_name] = ramp
            surface_meta[mat_name] = (border_mode, surface_grain)
            if emissive:
                emissive_set.add(mat_name)
        for mat_name, hex_col in self.palette_override.items():
            if mat_name not in ramps:
                is_em = mat_name.endswith("_glow")
                s_mode = "emissive_vivid" if is_em else "cloth_vibrant"
                ramps[mat_name] = self.engine.build_voxel_ramp_8(
                    hex_col,
                    emissive=is_em,
                    surface_mode=s_mode,
                )
                surface_meta[mat_name] = ("borderless", "energy_pulse" if is_em else "cloth_weave")
                if is_em:
                    emissive_set.add(mat_name)
        return ramps, emissive_set, surface_meta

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
        border_mode: str = "auto",
        surface_grain: str = "auto",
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
            border_mode=border_mode,
            surface_grain=surface_grain,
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
            vermilion = (224, 58, 46)
            lash = (38, 30, 42)
            # Glowing spirit eyes framed by dark upper lashes and shrine vermilion eye-corner markings.
            set_px(1, eye_y, g_hi, glow=True)
            set_px(fw - 2, eye_y, g_hi, glow=True)
            set_px(0, eye_y, vermilion, glow=False)
            set_px(fw - 1, eye_y, vermilion, glow=False)
            set_px(1, eye_y - 1, lash, glow=False)
            set_px(fw - 2, eye_y - 1, lash, glow=False)
            if fw >= 7 and fh >= 5:
                set_px(fw // 2, 1, vermilion, glow=False)
                set_px(fw // 2 - 1, 1, vermilion, glow=False)
            for lx in range(1, fw - 1):
                set_px(lx, fh - 1, ramp[min(len(ramp) - 2, 5)], glow=False)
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
                set_px(lx, fh - 1, (238, 232, 218), glow=False)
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
                    col = ramp[2 if edge else min(len(ramp) - 1, 5)]
                    set_px(lx, ly, col, glow=True)

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        ramps, emissive_set, surface_meta = self._build_studio_ramps()
        outline_cols = {
            k: (v[1] if surface_meta.get(k, ("auto", "auto"))[0] == "borderless" else pp._contour_color(v[3]))
            for k, v in ramps.items()
        }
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
        pad = max(0, int(self.uv_padding))

        if self.resolution is None:
            res_w, res_h = pp.choose_compact_atlas_resolution(
                [(fw + 2 * pad, fh + 2 * pad) for fh, fw, *_ in face_jobs]
            )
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

        # Guarantee SkylinePacker fits cleanly with gutter padding; double resolution if needed
        while True:
            try:
                packer = pp.SkylinePacker(res_w, res_h)
                allocs: List[Tuple[int, int, int, int]] = []
                for fh, fw, *_ in face_jobs:
                    allocs.append(packer.alloc(fw + 2 * pad, fh + 2 * pad))
                break
            except ValueError:
                res_w *= 2
                res_h *= 2
                self.resolution = (res_w, res_h)

        atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        crisp_emissives = {
            "cyan_glow",
            "gold_glow",
            "spirit_fire_cyan",
            "spirit_fire_gold",
            "blizzard_glow",
        }

        for (fh, fw, idx, f_idx, cube, fname), alloc_uv in zip(face_jobs, allocs):
            ax0, ay0, _ax1, _ay1 = alloc_uv
            uv = (ax0 + pad, ay0 + pad, ax0 + pad + fw, ay0 + pad + fh)
            mat_key = cube.material if cube.material in ramps else "dark_steel"
            ramp = ramps[mat_key]
            b_mode, g_mode = surface_meta.get(mat_key, ("auto", "auto"))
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
                border_mode=b_mode,
                surface_grain=g_mode,
            )
            u1, v1, u2, v2 = uv
            if mat_key in crisp_emissives:
                # Balanced bloom gain keeps cyan/gold glow vivid against light backdrops.
                em_patch = emissive_atlas[v1:v2, u1:u2]
                em_on = em_patch[:, :, 3] > 0
                if bool(np.any(em_on)):
                    em_patch[em_on, :3] = np.clip(
                        em_patch[em_on, :3].astype(np.float32) * 0.92,
                        0.0,
                        255.0,
                    ).astype(np.uint8)
            if pad > 0:
                # Bleed-extrude 1px edge texels into gutter to prevent mipmap/UV seam bleeding.
                for p in range(1, pad + 1):
                    atlas[v1 - p, u1:u2] = atlas[v1, u1:u2]
                    atlas[v2 - 1 + p, u1:u2] = atlas[v2 - 1, u1:u2]
                    emissive_atlas[v1 - p, u1:u2] = emissive_atlas[v1, u1:u2]
                    emissive_atlas[v2 - 1 + p, u1:u2] = emissive_atlas[v2 - 1, u1:u2]
                    atlas[v1 - p : v2 + p, u1 - p] = atlas[v1 - p : v2 + p, u1]
                    atlas[v1 - p : v2 + p, u2 - 1 + p] = atlas[v1 - p : v2 + p, u2 - 1]
                    emissive_atlas[v1 - p : v2 + p, u1 - p] = emissive_atlas[v1 - p : v2 + p, u1]
                    emissive_atlas[v1 - p : v2 + p, u2 - 1 + p] = emissive_atlas[v1 - p : v2 + p, u2 - 1]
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

    def build_dict(self) -> Tuple[Dict[str, Any], bytes, bytes]:
        doc, albedo_bytes, emissive_bytes = super().build_dict()
        if self.use_physics_anim and self.model_name in ASSET_ARCHETYPES:
            doc = _apply_studio_physics_animations(doc, self.model_name)
        return doc, albedo_bytes, emissive_bytes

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
        accent_material="royal_gold",
        gem_material="crimson_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-13, 0, -13], [13, 50, 13], is_hitbox=True)
    asm.add_bone("ob_torso", [0, 22, 0], parent="root")

    # 2-Segment Articulated Legs in a Heroic Wide Warrior Stance (+/-6 deg)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = 4.3 * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        asm.add_bone(th, [cx, 17.4, 0.0], parent="root", rotation=[-5.0, 6.0 * sgn, 6.0 * sgn])
        asm.add_cube(th, f"thigh_{tag}", [cx - 2.7, 11.2, -2.8], [cx + 2.7, 16.8, 2.8], material="obsidian", detail="armor_plate")
        asm.add_cube(
            th, f"knee_guard_{tag}", [cx - 2.2, 11.2, -4.1], [cx + 2.2, 13.8, -3.15],
            origin=[cx, 12.5, -3.6], rotation=[-12.0, 0.0, 0.0], material="royal_gold",
        )

        asm.add_bone(sh, [cx, 10.8, 0.0], parent=th, rotation=[8.0, 0.0, -4.0 * sgn])
        asm.add_cube(sh, f"greave_{tag}", [cx - 2.8, 3.3, -3.0], [cx + 2.8, 10.2, 3.0], material="abyssal_plate", detail="armor_plate")
        asm.add_cube(sh, f"sabaton_{tag}", [cx - 3.2, 0.0, -4.5], [cx + 3.2, 3.1, 3.4], material="dark_steel", detail="armor_plate")

    # Sculpted Armored Torso (y: 17.4..35.4) + Flared Hip Tassets
    asm.add_bone("body", [0, 17.4, 0], parent="root")
    asm.add_cube("body", "waist_belt", [-6.8, 17.6, -4.1], [6.8, 20.6, 4.1], material="obsidian", detail="armor_plate")
    asm.add_cube("body", "belt_buckle", [-2.2, 17.9, -5.0], [2.2, 20.4, -4.2], material="royal_gold")
    asm.add_cube(
        "body", "left_tasset", [7.3, 13.8, -3.3], [8.6, 19.6, 3.3],
        origin=[7.3, 19.6, 0.0], rotation=[0.0, 0.0, 14.0], material="dark_steel", detail="armor_trim",
    )
    asm.add_cube(
        "body", "right_tasset", [-8.6, 13.8, -3.3], [-7.3, 19.6, 3.3],
        origin=[-7.3, 19.6, 0.0], rotation=[0.0, 0.0, -14.0], material="dark_steel", detail="armor_trim",
    )
    asm.add_cube("body", "chest_cuirass", [-8.0, 20.7, -4.9], [8.0, 33.4, 4.9], material="abyssal_plate", detail="armor_plate")
    asm.add_cube("body", "chest_trim_top", [-8.3, 33.5, -5.1], [8.3, 35.1, 5.1], material="royal_gold")
    asm.add_cube("body", "back_spine_ridge", [-1.9, 21.6, 5.05], [1.9, 32.5, 6.0], material="royal_gold")

    # Glowing crimson chest core (ef_)
    asm.add_bone("ef_chest_core", [0, 27.0, -5.6], parent="body")
    asm.add_cube("ef_chest_core", "core_frame", [-3.4, 24.0, -5.55], [3.4, 30.0, -5.05], material="royal_gold")
    asm.add_cube("ef_chest_core", "core_gem", [-2.2, 25.0, -6.4], [2.2, 29.0, -5.65], material="crimson_glow", detail="magma_core")

    # 3-Segment Flowing Royal Crimson Cape draped back at 10 -> 16 -> 22 deg
    asm.add_bone("cape_top", [0.0, 33.4, 6.2], parent="body", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cape_top", "cape_gold_clasp", [-6.8, 32.2, 6.6], [6.8, 33.5, 7.6], material="royal_gold")
    asm.add_cube("cape_top", "cape_upper", [-7.2, 22.8, 6.4], [7.2, 32.1, 7.5], material="shrine_vermilion")

    asm.add_bone("cape_mid", [0.0, 22.4, 6.95], parent="cape_top", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_mid", "cape_middle", [-7.9, 13.0, 6.45], [7.9, 22.2, 7.55], material="crimson_cloth")

    asm.add_bone("cape_hem", [0.0, 12.6, 7.0], parent="cape_mid", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_hem", "cape_hem_l", [2.6, 4.4, 6.5], [7.6, 12.4, 7.55], material="velvet")
    asm.add_cube("cape_hem", "cape_hem_r", [-7.6, 4.4, 6.5], [-2.6, 12.4, 7.55], material="velvet")
    asm.add_cube("cape_hem", "cape_hem_c", [-2.4, 6.2, 6.55], [2.4, 12.4, 7.5], material="crimson_cloth")

    # Head & Tilted Horned Obsidian Crown (h_head)
    asm.add_bone("h_head", [0, 35.2, 0], parent="body")
    asm.add_cube("h_head", "helm_skull", [-4.5, 35.4, -4.5], [4.5, 44.2, 4.5], material="obsidian", detail="visor_face")
    asm.add_cube("h_head", "crown_band", [-4.8, 44.3, -4.8], [4.8, 45.8, 4.8], material="royal_gold")
    asm.add_cube(
        "h_head", "crown_spire_mid", [-1.1, 46.1, -4.8], [1.1, 49.8, -3.1],
        origin=[0.0, 46.1, -3.9], rotation=[-12.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "h_head", "crown_spire_l", [2.4, 46.1, -4.6], [4.2, 48.8, -3.2],
        origin=[3.3, 46.1, -3.9], rotation=[-10.0, 0.0, -14.0], material="royal_gold",
    )
    asm.add_cube(
        "h_head", "crown_spire_r", [-4.2, 46.1, -4.6], [-2.4, 48.8, -3.2],
        origin=[-3.3, 46.1, -3.9], rotation=[-10.0, 0.0, 14.0], material="royal_gold",
    )
    # Angled Curved Obsidian Crown Horns (+/-22 deg flare + swept upward tips)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bx0, bx1 = (5.2, 8.75) if sgn > 0 else (-8.75, -5.2)
        asm.add_cube(
            "h_head", f"horn_{tag}_base", [bx0, 41.6, -1.4], [bx1, 43.9, 1.4],
            origin=[5.2 * sgn, 42.75, 0.0], rotation=[0.0, -10.0 * sgn, 20.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )
        tx0, tx1 = (8.0, 10.2) if sgn > 0 else (-10.2, -8.0)
        asm.add_cube(
            "h_head", f"horn_{tag}_tip", [tx0, 45.3, -1.0], [tx1, 51.2, 1.2],
            origin=[9.1 * sgn, 45.3, 0.1], rotation=[-14.0, 0.0, -14.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    # 2-Segment Articulated Arms with Angled Layered Pauldrons (tight concave elbow pivots)
    # Left Arm (shielded gauntlet)
    asm.add_bone("arm_l_upper", [11.2, 31.8, 0.0], parent="body", rotation=[6.0, 0.0, 10.0])
    asm.add_cube(
        "arm_l_upper", "l_pauldron_main", [9.2, 31.0, -4.8], [15.8, 36.0, 4.8],
        origin=[9.2, 33.5, 0.0], rotation=[0.0, 0.0, -14.0], material="obsidian", detail="armor_plate",
    )
    asm.add_cube(
        "arm_l_upper", "l_pauldron_crest", [11.0, 36.4, -3.4], [14.8, 38.4, 3.4],
        origin=[9.2, 33.5, 0.0], rotation=[0.0, 0.0, -14.0], material="royal_gold",
    )
    asm.add_cube("arm_l_upper", "l_upper_arm", [9.4, 23.2, -2.6], [14.0, 29.2, 2.6], material="dark_steel", detail="armor_plate")

    asm.add_bone("arm_l_forearm", [11.7, 23.1, -2.6], parent="arm_l_upper", rotation=[18.0, 6.0, -8.0])
    asm.add_cube("arm_l_forearm", "l_gauntlet", [9.1, 15.2, -3.0], [14.3, 22.85, 3.0], material="abyssal_plate", detail="armor_trim")
    asm.add_cube("arm_l_forearm", "l_knuckle_glow", [9.8, 15.8, -3.75], [13.6, 18.2, -3.1], material="crimson_glow")

    # Right Arm + Articulated Forearm + Weapon Socket (Greatsword)
    asm.add_bone("arm_r_upper", [-11.2, 31.8, 0.0], parent="body", rotation=[10.0, 0.0, -10.0])
    asm.add_cube(
        "arm_r_upper", "r_pauldron_main", [-15.8, 31.0, -4.8], [-9.2, 36.0, 4.8],
        origin=[-9.2, 33.5, 0.0], rotation=[0.0, 0.0, 14.0], material="obsidian", detail="armor_plate",
    )
    asm.add_cube(
        "arm_r_upper", "r_pauldron_crest", [-14.8, 36.4, -3.4], [-11.0, 38.4, 3.4],
        origin=[-9.2, 33.5, 0.0], rotation=[0.0, 0.0, 14.0], material="royal_gold",
    )
    asm.add_cube("arm_r_upper", "r_upper_arm", [-14.0, 23.2, -2.6], [-9.4, 29.2, 2.6], material="dark_steel", detail="armor_plate")

    asm.add_bone("arm_r_forearm", [-11.7, 23.1, -2.6], parent="arm_r_upper", rotation=[22.0, -6.0, 8.0])
    asm.add_cube("arm_r_forearm", "r_gauntlet", [-14.3, 15.2, -3.0], [-9.1, 22.85, 3.0], material="abyssal_plate", detail="armor_trim")

    asm.add_bone("weapon_socket", [-11.7, 17.5, -3.4], parent="arm_r_forearm", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("weapon_socket", "sw_pommel", [-12.9, 16.3, 3.6], [-10.5, 18.7, 6.0], material="royal_gold")
    asm.add_cube("weapon_socket", "sw_grip", [-12.5, 16.7, -8.5], [-10.9, 18.3, -3.6], material="leather", detail="grip_wrap")
    asm.add_cube("weapon_socket", "sw_guard", [-16.2, 15.8, -11.0], [-7.2, 19.2, -8.6], material="royal_gold", detail="armor_trim")
    asm.add_cube("weapon_socket", "sw_guard_gem", [-12.6, 19.25, -10.6], [-10.8, 20.4, -9.0], material="crimson_glow")
    asm.add_cube("weapon_socket", "sw_blade_base", [-14.0, 16.6, -24.0], [-9.4, 18.4, -11.1], material="mithril_silver", detail="blade_rune")
    asm.add_cube("weapon_socket", "sw_blade_mid", [-13.6, 16.8, -36.5], [-9.8, 18.2, -24.1], material="steel", detail="blade_rune")
    asm.add_cube("weapon_socket", "sw_blade_tip", [-12.7, 17.0, -43.0], [-10.7, 18.0, -36.6], material="crimson_glow", detail="blade_edge")

    # VFX Crescent Slash Arc (well clear of body/sword in rest pose, scale=0 in idle)
    asm.add_bone("vfx_slash_arc", [0, 24.0, -24.0], parent="root")
    asm.add_cube("vfx_slash_arc", "vfx_arc_1", [-19.0, 27.5, -30.5], [-11.5, 29.8, -28.8], material="gold_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_2", [-11.0, 24.5, -33.5], [-2.5, 27.5, -31.6], material="crimson_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_3", [-2.0, 21.5, -35.0], [7.0, 24.8, -33.0], material="crimson_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_4", [7.5, 18.2, -33.5], [15.5, 21.2, -31.6], material="gold_glow", detail="vfx_energy")
    asm.add_cube("vfx_slash_arc", "vfx_arc_5", [16.0, 15.2, -30.5], [21.5, 17.6, -28.8], material="crimson_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 1.0, (0, 1.0, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (2, -5, 0), "catmullrom"),
                ("rotation", 1.0, (-3, 6, 0), "catmullrom"),
                ("rotation", 2.0, (2, -5, 0), "catmullrom"),
            ],
            "arm_r_upper": [
                ("rotation", 0.0, (-4, 0, -2), "catmullrom"),
                ("rotation", 1.0, (-10, 0, -5), "catmullrom"),
                ("rotation", 2.0, (-4, 0, -2), "catmullrom"),
            ],
            "arm_r_forearm": [
                ("rotation", 0.0, (-4, 0, 0), "catmullrom"),
                ("rotation", 1.0, (4, 0, 0), "catmullrom"),
                ("rotation", 2.0, (-4, 0, 0), "catmullrom"),
            ],
            "arm_l_upper": [
                ("rotation", 0.0, (-3, 0, 3), "catmullrom"),
                ("rotation", 1.0, (-7, 0, 6), "catmullrom"),
                ("rotation", 2.0, (-3, 0, 3), "catmullrom"),
            ],
            "arm_l_forearm": [
                ("rotation", 0.0, (-3, 0, 0), "catmullrom"),
                ("rotation", 1.0, (5, 0, 0), "catmullrom"),
                ("rotation", 2.0, (-3, 0, 0), "catmullrom"),
            ],
            "cape_top": [
                ("rotation", 0.0, (3, 0, 0), "catmullrom"),
                ("rotation", 1.0, (9, 0, 0), "catmullrom"),
                ("rotation", 2.0, (3, 0, 0), "catmullrom"),
            ],
            "cape_mid": [
                ("rotation", 0.0, (-3, 0, 0), "catmullrom"),
                ("rotation", 1.0, (8, 0, 0), "catmullrom"),
                ("rotation", 2.0, (-3, 0, 0), "catmullrom"),
            ],
            "cape_hem": [
                ("rotation", 0.0, (-5, 0, 0), "catmullrom"),
                ("rotation", 1.0, (10, 0, 0), "catmullrom"),
                ("rotation", 2.0, (-5, 0, 0), "catmullrom"),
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
                ("rotation", 0.45, (-12, -30, 0), "catmullrom"),
                ("rotation", 0.85, (18, 36, 0), "catmullrom"),
                ("rotation", 1.25, (10, 24, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "arm_r_upper": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-115, -16, -20), "catmullrom"),
                ("rotation", 0.80, (44, 26, 12), "catmullrom"),
                ("rotation", 1.20, (28, 14, 6), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "arm_r_forearm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-24, 0, 0), "catmullrom"),
                ("rotation", 0.80, (14, 0, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "arm_l_upper": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-28, 14, 18), "catmullrom"),
                ("rotation", 0.85, (24, -16, 12), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "arm_l_forearm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (-16, 0, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "cape_top": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.50, (16, 8, 0), "catmullrom"),
                ("rotation", 0.90, (24, -14, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "cape_mid": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.65, (18, 0, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "cape_hem": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.80, (22, 0, 0), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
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
        accent_material="royal_gold",
        gem_material="magma_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-18, 0, -18], [18, 36, 18], is_hitbox=True)
    asm.add_bone("ob_body", [0, 16, 0], parent="root")

    # Sculpted Quadruped Drake Torso (broad chest, tucked waist, muscular haunches)
    asm.add_bone("body", [0, 16.5, 2.0], parent="root")
    asm.add_cube("body", "chest_core", [-6.8, 12.2, -11.6], [6.8, 22.8, 0.8], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube("body", "chest_magma_ribs", [-5.2, 11.2, -10.8], [5.2, 12.1, 0.0], material="magma_glow", detail="magma_core")
    asm.add_cube("body", "waist_core", [-5.2, 13.2, 0.9], [5.2, 21.8, 7.6], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube("body", "hind_torso", [-5.8, 12.8, 7.7], [5.8, 22.2, 14.2], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube("body", "belly_plate", [-4.2, 11.8, 1.4], [4.2, 12.7, 13.2], material="dragon_belly")

    # Swept-back angled dorsal magma spine plates (ef_)
    asm.add_bone("ef_magma_spine", [0, 23.0, 0], parent="body")
    for idx, z0 in enumerate((-10.2, -5.2, -0.2, 4.8, 9.8)):
        asm.add_cube(
            "ef_magma_spine",
            f"spine_plate_{idx}",
            [-1.1, 23.4, z0],
            [1.1, 26.8 - idx * 0.2, z0 + 2.8],
            origin=[0.0, 23.4, z0 + 1.4],
            rotation=[24.0, 0.0, 0.0],
            material="magma_glow" if idx % 2 == 0 else "horn_dark",
            detail="horn_carved" if idx % 2 else "magma_core",
        )

    # 4 Articulated 2-Segment Clawed Legs (thigh -> shin/claw)
    leg_defs = [
        ("fl", 9.6, -7.8, -14.0, 18.0, 8.0),
        ("fr", -9.6, -7.8, -14.0, 18.0, -8.0),
        ("bl", 8.8, 9.8, 16.0, -20.0, 8.0),
        ("br", -8.8, 9.8, 16.0, -20.0, -8.0),
    ]
    for tag, cx, cz, r_th, r_sh, rz_out in leg_defs:
        th = f"{tag}_thigh"
        sh = f"{tag}_shin"
        asm.add_bone(th, [cx, 15.2, cz], parent="body", rotation=[r_th, 0.0, rz_out])
        asm.add_cube(th, f"{tag}_upper", [cx - 2.2, 8.8, cz - 2.3], [cx + 2.2, 16.0, cz + 2.3], material="dragon_crimson_scale", detail="scales")

        asm.add_bone(sh, [cx, 8.2, cz], parent=th, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh, f"{tag}_lower", [cx - 1.8, 2.3, cz - 1.8], [cx + 1.8, 7.6, cz + 1.8], material="dragon_obsidian_scale", detail="scales")
        asm.add_cube(sh, f"{tag}_foot", [cx - 2.2, 0.0, cz - 3.0], [cx + 2.2, 2.15, cz + 2.1], material="horn_dark")
        asm.add_cube(sh, f"{tag}_claw_l", [cx + 0.7, 0.2, cz - 4.4], [cx + 1.7, 1.6, cz - 3.1], material="ivory")
        asm.add_cube(sh, f"{tag}_claw_r", [cx - 1.7, 0.2, cz - 4.4], [cx - 0.7, 1.6, cz - 3.1], material="ivory")

    # 3-Segment S-Curved Articulated Neck (tight concave pivots so segments flow cleanly)
    asm.add_bone("neck_1", [0.0, 22.8, -11.7], parent="body", rotation=[22.0, 0.0, 0.0])
    asm.add_cube("neck_1", "neck_seg_1", [-3.9, 17.2, -19.4], [3.9, 23.2, -12.0], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube(
        "neck_1", "neck_crest_1", [-0.9, 23.8, -18.2], [0.9, 26.8, -14.6],
        origin=[0.0, 23.8, -14.6], rotation=[20.0, 0.0, 0.0], material="magma_glow",
    )

    asm.add_bone("neck_2", [0.0, 17.4, -19.6], parent="neck_1", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("neck_2", "neck_seg_2", [-3.3, 17.8, -26.8], [3.3, 23.4, -19.8], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube(
        "neck_2", "neck_crest_2", [-0.8, 24.0, -25.6], [0.8, 26.6, -22.2],
        origin=[0.0, 24.0, -22.2], rotation=[18.0, 0.0, 0.0], material="horn_dark",
    )

    # Horned Sculpted Elder Dragon Skull + Brow Crests + Swept Horns + Hinged Fang Jaw
    asm.add_bone("h_head", [0.0, 18.0, -27.0], parent="neck_2", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("h_head", "skull_main", [-4.4, 18.4, -35.6], [4.4, 25.4, -27.2], material="dragon_crimson_scale", detail="dragon_head")
    asm.add_cube(
        "h_head", "brow_l", [2.2, 25.85, -35.0], [4.5, 27.1, -30.2],
        origin=[2.2, 25.85, -30.2], rotation=[6.0, 6.0, -8.0], material="horn_dark",
    )
    asm.add_cube(
        "h_head", "brow_r", [-4.5, 25.85, -35.0], [-2.2, 27.1, -30.2],
        origin=[-2.2, 25.85, -30.2], rotation=[6.0, -6.0, 8.0], material="horn_dark",
    )
    asm.add_cube(
        "h_head", "snout_upper", [-3.4, 20.2, -43.2], [3.4, 24.0, -36.0],
        origin=[0.0, 23.8, -36.0], rotation=[-6.0, 0.0, 0.0], material="dragon_crimson_scale", detail="dragon_snout_upper",
    )
    asm.add_cube("h_head", "fang_l", [2.0, 18.2, -42.4], [3.0, 19.4, -41.3], material="ivory")
    asm.add_cube("h_head", "fang_r", [-3.0, 18.2, -42.4], [-2.0, 19.4, -41.3], material="ivory")

    # Swept-back curved dragon horns seated cleanly on skull (+/-22 deg flare)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax0, ax1 = (2.6, 4.8) if sgn > 0 else (-4.8, -2.6)
        asm.add_cube(
            "h_head", f"horn_{tag}_a", [ax0, 25.6, -29.2], [ax1, 29.0, -23.6],
            origin=[3.7 * sgn, 25.6, -29.2], rotation=[-20.0, 18.0 * sgn, -14.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )
        bx0, bx1 = (4.6, 6.4) if sgn > 0 else (-6.4, -4.6)
        asm.add_cube(
            "h_head", f"horn_{tag}_b", [bx0, 29.1, -24.2], [bx1, 32.4, -18.2],
            origin=[5.5 * sgn, 29.1, -24.2], rotation=[-12.0, 22.0 * sgn, -20.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    asm.add_bone("jaw", [0.0, 18.0, -35.2], parent="h_head", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [-3.0, 15.8, -42.4], [3.0, 17.7, -35.2], material="dragon_belly", detail="dragon_snout_lower")
    asm.add_cube("jaw", "lower_fang_l", [1.5, 17.8, -40.6], [2.3, 18.7, -39.7], material="ivory")
    asm.add_cube("jaw", "lower_fang_r", [-2.3, 17.8, -40.6], [-1.5, 18.7, -39.7], material="ivory")

    # Articulated 3-Stage Bat/Dragon Wings (continuous webbed panels + finger ribs)
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wa = f"{side}_wing_arm"
        wh = f"{side}_wing_hand"
        wt = f"{side}_wing_tip"

        def _xw(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        asm.add_bone(wa, [7.2 * sgn, 22.8, -6.5], parent="body", rotation=[-8.0, -10.0 * sgn, 24.0 * sgn])
        x0, x1 = _xw(7.8, 19.6)
        asm.add_cube(wa, f"{side}_wing_humerus", [x0, 22.2, -7.8], [x1, 24.6, -5.2], material="horn_dark", detail="horn_carved")
        wx0, wx1 = _xw(8.6, 18.8)
        asm.add_cube(
            wa, f"{side}_wing_web_in", [wx0, 17.0, -5.0], [wx1, 23.0, 5.2],
            origin=[13.7 * sgn, 23.0, -5.0], rotation=[16.0, 0.0, 0.0],
            material="dragon_crimson_scale", detail="wing_membrane",
        )

        asm.add_bone(wh, [20.0 * sgn, 23.3, -6.5], parent=wa, rotation=[4.0, -8.0 * sgn, -14.0 * sgn])
        x0, x1 = _xw(20.4, 32.0)
        asm.add_cube(wh, f"{side}_wing_radius", [x0, 22.4, -7.6], [x1, 24.6, -5.4], material="horn_dark")
        cx0, cx1 = _xw(19.9, 21.6)
        asm.add_cube(
            wh, f"{side}_wing_thumb", [cx0, 24.8, -10.0], [cx1, 27.4, -8.0],
            origin=[20.75 * sgn, 24.8, -8.0], rotation=[-18.0, 0.0, 0.0], material="ivory",
        )
        fx0, fx1 = _xw(21.2, 22.4)
        asm.add_cube(
            wh, f"{side}_wing_finger1", [fx0, 22.2, -4.8], [fx1, 23.3, 5.4],
            origin=[21.8 * sgn, 22.75, -4.8], rotation=[18.0, 4.0 * sgn, 0.0], material="horn_dark",
        )
        mx0, mx1 = _xw(23.2, 30.6)
        asm.add_cube(
            wh, f"{side}_wing_web_mid", [mx0, 17.4, -4.8], [mx1, 22.9, 4.6],
            origin=[26.9 * sgn, 22.9, -4.8], rotation=[20.0, 0.0, 0.0],
            material="dragon_crimson_scale", detail="wing_membrane",
        )

        asm.add_bone(wt, [32.4 * sgn, 23.5, -6.5], parent=wh, rotation=[6.0, -10.0 * sgn, -18.0 * sgn])
        x0, x1 = _xw(32.8, 43.2)
        asm.add_cube(wt, f"{side}_wing_tip_spar", [x0, 22.8, -7.4], [x1, 24.5, -5.7], material="horn_dark")
        f2x0, f2x1 = _xw(33.5, 34.6)
        asm.add_cube(
            wt, f"{side}_wing_finger2", [f2x0, 22.4, -5.0], [f2x1, 23.3, 3.6],
            origin=[34.05 * sgn, 22.85, -5.0], rotation=[22.0, 4.0 * sgn, 0.0], material="horn_dark",
        )
        tx0, tx1 = _xw(35.3, 43.0)
        asm.add_cube(
            wt, f"{side}_wing_web_tip", [tx0, 18.2, -5.0], [tx1, 22.9, 3.2],
            origin=[39.0 * sgn, 22.9, -5.0], rotation=[24.0, 0.0, 0.0],
            material="shrine_vermilion", detail="wing_membrane",
        )

    # 4-Segment Tapered Swept Tail (tail_1 -> tail_2 -> tail_3 -> tail_tip)
    asm.add_bone("tail_1", [0.0, 17.2, 14.5], parent="body", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("tail_1", "tail_seg_1", [-4.0, 14.0, 15.2], [4.0, 19.8, 23.0], material="dragon_crimson_scale", detail="scales")
    asm.add_cube(
        "tail_1", "tail_fin_1", [-0.7, 20.8, 16.4], [0.7, 23.0, 21.6],
        origin=[0.0, 20.8, 19.0], rotation=[20.0, 0.0, 0.0], material="magma_glow",
    )

    asm.add_bone("tail_2", [0.0, 16.9, 23.4], parent="tail_1", rotation=[-8.0, 6.0, 0.0])
    asm.add_cube("tail_2", "tail_seg_2", [-2.9, 14.6, 24.0], [2.9, 19.0, 31.4], material="dragon_crimson_scale", detail="scales")

    asm.add_bone("tail_3", [0.0, 16.8, 31.8], parent="tail_2", rotation=[-14.0, -10.0, 0.0])
    asm.add_cube("tail_3", "tail_seg_3", [-1.9, 15.0, 32.4], [1.9, 18.2, 39.2], material="dragon_obsidian_scale", detail="scales")

    asm.add_bone("tail_tip", [0.0, 16.6, 39.6], parent="tail_3", rotation=[-10.0, -6.0, 0.0])
    asm.add_cube("tail_tip", "tail_spade_core", [-1.5, 15.6, 40.2], [1.5, 17.6, 46.2], material="magma_glow")
    asm.add_cube(
        "tail_tip", "tail_barb_l", [1.7, 15.9, 40.8], [4.6, 17.3, 44.6],
        origin=[1.7, 16.6, 44.6], rotation=[0.0, -24.0, 0.0], material="magma_glow",
    )
    asm.add_cube(
        "tail_tip", "tail_barb_r", [-4.6, 15.9, 40.8], [-1.7, 17.3, 44.6],
        origin=[-1.7, 16.6, 44.6], rotation=[0.0, 24.0, 0.0], material="magma_glow",
    )

    # Multi-stage Fire Breath VFX (mounted ahead of sculpted jaw)
    asm.add_bone("vfx_fire_core", [0, 20.0, -45.2], parent="h_head")
    asm.add_cube("vfx_fire_core", "fire_core_jet", [-1.8, 18.4, -54.2], [1.8, 21.6, -45.2], material="fire_core", detail="vfx_energy")

    asm.add_bone("vfx_fire_mid", [0, 20.0, -54.9], parent="h_head")
    asm.add_cube("vfx_fire_mid", "fire_mid_core", [-2.8, 17.4, -66.5], [2.8, 22.6, -54.9], material="fire_mid", detail="vfx_energy")
    asm.add_cube("vfx_fire_mid", "fire_mid_lick_u", [-1.6, 22.7, -65.0], [1.6, 24.8, -57.5], material="fire_core", detail="vfx_energy")
    asm.add_cube("vfx_fire_mid", "fire_mid_lick_d", [-1.6, 15.2, -65.0], [1.6, 17.3, -57.5], material="fire_tip", detail="vfx_energy")

    asm.add_bone("vfx_fire_tip", [0, 20.0, -67.3], parent="h_head")
    asm.add_cube("vfx_fire_tip", "fire_tip_center", [-3.2, 17.0, -78.0], [3.2, 23.0, -67.3], material="fire_mid", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_l", [3.3, 18.0, -75.5], [5.8, 22.0, -68.7], material="fire_tip", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_r", [-5.8, 18.0, -75.5], [-3.3, 22.0, -68.7], material="fire_tip", detail="vfx_energy")
    asm.add_cube("vfx_fire_tip", "fire_tip_spear", [-1.8, 18.4, -84.0], [1.8, 21.6, -78.1], material="fire_tip", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 1.1, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "left_wing_arm": [("rotation", 0.0, (0, 0, -6), "catmullrom"), ("rotation", 1.0, (0, 0, 10), "catmullrom"), ("rotation", 2.0, (0, 0, -6), "catmullrom")],
            "right_wing_arm": [("rotation", 0.0, (0, 0, 6), "catmullrom"), ("rotation", 1.0, (0, 0, -10), "catmullrom"), ("rotation", 2.0, (0, 0, 6), "catmullrom")],
            "left_wing_hand": [("rotation", 0.0, (0, 0, -4), "catmullrom"), ("rotation", 1.0, (0, 0, 8), "catmullrom"), ("rotation", 2.0, (0, 0, -4), "catmullrom")],
            "right_wing_hand": [("rotation", 0.0, (0, 0, 4), "catmullrom"), ("rotation", 1.0, (0, 0, -8), "catmullrom"), ("rotation", 2.0, (0, 0, 4), "catmullrom")],
            "neck_1": [("rotation", 0.0, (-4, -4, 0), "catmullrom"), ("rotation", 1.0, (4, 4, 0), "catmullrom"), ("rotation", 2.0, (-4, -4, 0), "catmullrom")],
            "neck_2": [("rotation", 0.0, (3, -3, 0), "catmullrom"), ("rotation", 1.0, (-3, 3, 0), "catmullrom"), ("rotation", 2.0, (3, -3, 0), "catmullrom")],
            "h_head": [("rotation", 0.0, (-2, 4, 0), "catmullrom"), ("rotation", 1.0, (2, -4, 0), "catmullrom"), ("rotation", 2.0, (-2, 4, 0), "catmullrom")],
            "tail_1": [("rotation", 0.0, (0, -8, 0), "catmullrom"), ("rotation", 1.0, (0, 8, 0), "catmullrom"), ("rotation", 2.0, (0, -8, 0), "catmullrom")],
            "tail_2": [("rotation", 0.0, (0, -12, 0), "catmullrom"), ("rotation", 1.0, (0, 12, 0), "catmullrom"), ("rotation", 2.0, (0, -12, 0), "catmullrom")],
            "tail_3": [("rotation", 0.0, (0, -14, 0), "catmullrom"), ("rotation", 1.0, (0, 14, 0), "catmullrom"), ("rotation", 2.0, (0, -14, 0), "catmullrom")],
            "tail_tip": [("rotation", 0.0, (0, -16, 0), "catmullrom"), ("rotation", 1.0, (0, 16, 0), "catmullrom"), ("rotation", 2.0, (0, -16, 0), "catmullrom")],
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
                ("rotation", 0.5, (-14, 0, 0), "catmullrom"),
                ("rotation", 1.7, (-10, 0, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "left_wing_arm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (0, -10, 24), "catmullrom"),
                ("rotation", 1.7, (0, -6, 18), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "right_wing_arm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (0, 10, -24), "catmullrom"),
                ("rotation", 1.7, (0, 6, -18), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "left_wing_hand": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.6, (0, -8, 16), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "right_wing_hand": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.6, (0, 8, -16), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "neck_1": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (-14, 0, 0), "catmullrom"),
                ("rotation", 1.1, (6, -12, 0), "catmullrom"),
                ("rotation", 1.6, (6, 12, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "neck_2": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.5, (-8, 0, 0), "catmullrom"),
                ("rotation", 1.1, (4, -8, 0), "catmullrom"),
                ("rotation", 1.6, (4, 8, 0), "catmullrom"),
                ("rotation", 2.4, (0, 0, 0), "catmullrom"),
            ],
            "jaw": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (42, 0, 0), "catmullrom"),
                ("rotation", 1.80, (38, 0, 0), "catmullrom"),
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
        asm.add_cube(b, f"{side}_foot", [x0 - 0.6, 0, -5.2], [x1 + 0.6, 4.2, 5.2], material="basalt_carved", detail="pedestal_stone")
        asm.add_cube(b, f"{side}_shin", [x0, 4.3, -4.4], [x1, 14.8, 4.4], material="basalt_carved", detail="pedestal_stone")
        asm.add_cube(b, f"{side}_knee_crys", [x0 + 1.8, 9.0, -5.3], [x1 - 1.8, 13.0, -4.45], material="amethyst_glow")

    # Monolithic Torso
    asm.add_bone("body", [0, 15.0, 0], parent="root")
    asm.add_cube("body", "pelvis_block", [-8.5, 15.0, -5.0], [8.5, 19.8, 5.0], material="basalt_carved", detail="pedestal_stone")
    asm.add_cube("body", "torso_back", [-11.5, 20.0, 0.5], [11.5, 35.5, 7.5], material="basalt_carved", detail="pedestal_stone")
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
    asm.add_cube("h_head", "head_monolith", [-4.6, 36.3, -5.6], [4.6, 44.0, 1.4], material="basalt_carved", detail="visor_face")
    asm.add_cube("h_head", "head_crest", [-1.6, 44.1, -4.4], [1.6, 48.2, -1.2], material="amethyst_glow")

    # Floating Shoulder Crystals
    asm.add_bone("left_crystal_float", [16.5, 39.5, 0], parent="body")
    asm.add_cube("left_crystal_float", "l_float_shard_a", [14.2, 37.2, -2.2], [18.8, 43.2, 2.2], material="amethyst_glow")
    asm.add_cube("left_crystal_float", "l_float_shard_b", [15.4, 43.3, -1.2], [17.6, 46.2, 1.2], material="blizzard_glow")

    asm.add_bone("right_crystal_float", [-16.5, 39.5, 0], parent="body")
    asm.add_cube("right_crystal_float", "r_float_shard_a", [-18.8, 37.2, -2.2], [-14.2, 43.2, 2.2], material="amethyst_glow")
    asm.add_cube("right_crystal_float", "r_float_shard_b", [-17.6, 43.3, -1.2], [-15.4, 46.2, 1.2], material="blizzard_glow")

    # Heavy Basalt Gauntlet Arms
    for side, sx in (("left", 1), ("right", -1)):
        b = f"{side}_arm"
        x0, x1 = (12.2, 20.6) if sx > 0 else (-20.6, -12.2)
        cx = 0.5 * (x0 + x1)
        asm.add_bone(b, [cx, 32.5, 0], parent="body")
        asm.add_cube(b, f"{side}_shoulder_boulder", [x0, 28.0, -4.8], [x1, 35.2, 4.8], material="basalt_carved", detail="pedestal_stone")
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
        asm.add_cube(sname, f"{sname}_tip", [sx - 1.8, sh * 0.56, sz - 1.8], [sx + 1.8, sh, sz + 1.8], material="blizzard_glow", detail="vfx_energy")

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
        accent_material="royal_gold",
        gem_material="teal_glow",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-11, 0, -11], [11, 44, 11], is_hitbox=True)
    asm.add_bone("ob_wraith", [0, 22, 0], parent="root")

    asm.add_bone("body", [0, 18.0, 0], parent="root")
    # 3-Segment Flowing Tattered Cloak Strips (cloak_back_1 -> cloak_back_2 -> cloak_back_3)
    asm.add_bone("cloak_back_1", [0.0, 17.5, 0.0], parent="body", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cloak_back_1", "cloak_upper", [-5.4, 12.2, -3.6], [5.4, 17.1, 3.6], material="wraith_shroud")
    asm.add_cube(
        "cloak_back_1", "cloak_side_l", [5.7, 11.4, -2.4], [6.9, 16.8, 2.4],
        origin=[5.7, 16.8, 0.0], rotation=[0.0, 0.0, 14.0], material="dark_cloak",
    )
    asm.add_cube(
        "cloak_back_1", "cloak_side_r", [-6.9, 11.4, -2.4], [-5.7, 16.8, 2.4],
        origin=[-5.7, 16.8, 0.0], rotation=[0.0, 0.0, -14.0], material="dark_cloak",
    )

    asm.add_bone("cloak_back_2", [0.0, 11.8, 0.2], parent="cloak_back_1", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cloak_back_2", "cloak_mid_c", [-3.6, 7.2, -2.4], [3.6, 11.5, 2.8], material="dark_cloak")
    asm.add_cube(
        "cloak_back_2", "cloak_mid_l", [3.9, 7.6, -2.0], [5.8, 11.4, 2.2],
        origin=[3.9, 11.4, 0.0], rotation=[0.0, 0.0, 10.0], material="wraith_shroud",
    )
    asm.add_cube(
        "cloak_back_2", "cloak_mid_r", [-5.8, 7.6, -2.0], [-3.9, 11.4, 2.2],
        origin=[-3.9, 11.4, 0.0], rotation=[0.0, 0.0, -10.0], material="wraith_shroud",
    )

    asm.add_bone("cloak_back_3", [0.0, 6.8, 0.4], parent="cloak_back_2", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cloak_back_3", "cloak_hem_c", [-2.2, 2.2, -1.4], [2.2, 6.4, 1.8], material="wraith_shroud")
    asm.add_cube(
        "cloak_back_3", "cloak_hem_l", [2.5, 3.0, -1.2], [4.1, 6.4, 1.4],
        origin=[2.5, 6.4, 0.0], rotation=[0.0, 0.0, 14.0], material="dark_cloak",
    )
    asm.add_cube(
        "cloak_back_3", "cloak_hem_r", [-4.1, 3.0, -1.2], [-2.5, 6.4, 1.4],
        origin=[-2.5, 6.4, 0.0], rotation=[0.0, 0.0, -14.0], material="dark_cloak",
    )

    # Spectral torso + exposed luminous ribcage (ef_ribs)
    asm.add_cube("body", "torso_spine", [-3.0, 17.8, 0.2], [3.0, 28.9, 4.2], material="wraith_shroud")
    asm.add_cube("body", "mantle_collar", [-7.4, 29.0, -4.6], [7.4, 31.9, 4.6], material="abyssal_plate", detail="armor_trim")
    asm.add_cube("body", "clasp_gold", [-2.2, 29.4, -5.4], [2.2, 31.6, -4.7], material="royal_gold")

    asm.add_bone("ef_ribs", [0, 23.5, -2.2], parent="body")
    asm.add_cube("ef_ribs", "soul_core", [-2.1, 21.0, -2.4], [2.1, 27.2, 0.0], material="teal_glow", detail="magma_core")
    for idx, y0 in enumerate((19.6, 22.5, 25.4)):
        asm.add_cube(
            "ef_ribs", f"rib_l_{idx}", [2.4, y0, -3.5], [5.1, y0 + 1.4, -0.1],
            origin=[2.4, y0 + 0.7, -1.8], rotation=[0.0, 10.0, -6.0], material="bone",
        )
        asm.add_cube(
            "ef_ribs", f"rib_r_{idx}", [-5.1, y0, -3.5], [-2.4, y0 + 1.4, -0.1],
            origin=[-2.4, y0 + 0.7, -1.8], rotation=[0.0, -10.0, 6.0], material="bone",
        )

    # Angled Horned Cowl Hood (h_head)
    asm.add_bone("h_head", [0, 32.1, 0], parent="body")
    asm.add_cube("h_head", "hood_main", [-4.5, 32.3, -4.5], [4.5, 40.3, 4.5], material="wraith_shroud", detail="skull_hood")
    asm.add_cube(
        "h_head", "hood_peak_1", [-3.3, 41.4, -2.4], [3.3, 43.8, 4.8],
        origin=[0.0, 41.4, 1.2], rotation=[14.0, 0.0, 0.0], material="dark_cloak",
    )
    asm.add_cube(
        "h_head", "hood_peak_2", [-1.9, 41.2, 5.4], [1.9, 43.5, 9.0],
        origin=[0.0, 42.3, 5.4], rotation=[20.0, 0.0, 0.0], material="wraith_shroud",
    )
    # Angled spectral hood horns (+/-15 deg flare)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx0, hx1 = (4.8, 6.6) if sgn > 0 else (-6.6, -4.8)
        asm.add_cube(
            "h_head", f"hood_horn_{tag}", [hx0, 38.8, -1.8], [hx1, 44.6, 0.2],
            origin=[5.7 * sgn, 38.8, -0.8], rotation=[-12.0, 12.0 * sgn, -16.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    # 2-Segment Articulated Left Arm + Swinging Soul Lantern (concave elbow pivot)
    asm.add_bone("arm_l_upper", [8.8, 30.2, 0.0], parent="body", rotation=[8.0, 0.0, 10.0])
    asm.add_cube("arm_l_upper", "l_shoulder_drape", [7.9, 24.2, -2.6], [11.9, 30.8, 2.6], material="wraith_shroud")
    asm.add_bone("arm_l_forearm", [9.9, 24.1, -2.4], parent="arm_l_upper", rotation=[24.0, 0.0, -8.0])
    asm.add_cube("arm_l_forearm", "l_sleeve_low", [8.1, 18.4, -2.4], [11.7, 23.9, 2.4], material="dark_cloak")
    asm.add_cube("arm_l_forearm", "l_hand", [8.5, 16.0, -4.1], [11.3, 18.2, -0.8], material="bone")

    asm.add_bone("lantern", [9.9, 15.8, -3.4], parent="arm_l_forearm", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("lantern", "lan_chain", [9.5, 13.4, -3.8], [10.3, 15.6, -3.0], material="royal_gold")
    asm.add_cube("lantern", "lan_cap", [8.1, 12.2, -5.2], [11.7, 13.3, -1.6], material="brass")
    asm.add_cube("lantern", "lan_flame", [8.5, 8.2, -4.8], [11.3, 12.1, -2.0], material="teal_glow", detail="magma_core")
    asm.add_cube("lantern", "lan_base", [8.1, 7.0, -5.2], [11.7, 8.1, -1.6], material="brass")

    # 2-Segment Articulated Right Arm + Curved Crescent Scythe
    asm.add_bone("arm_r_upper", [-8.8, 30.2, 0.0], parent="body", rotation=[10.0, 0.0, -10.0])
    asm.add_cube("arm_r_upper", "r_shoulder_drape", [-11.9, 24.2, -2.6], [-7.9, 30.8, 2.6], material="wraith_shroud")
    asm.add_bone("arm_r_forearm", [-9.9, 24.1, -2.4], parent="arm_r_upper", rotation=[22.0, 0.0, 8.0])
    asm.add_cube("arm_r_forearm", "r_sleeve_low", [-11.7, 18.4, -2.4], [-8.1, 23.9, 2.4], material="dark_cloak")
    asm.add_cube("arm_r_forearm", "r_hand", [-11.3, 16.0, -4.1], [-8.5, 18.2, -0.8], material="bone")

    asm.add_bone("scythe", [-9.9, 17.2, -3.6], parent="arm_r_forearm", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("scythe", "sc_shaft_low", [-10.7, 4.0, -4.6], [-9.1, 15.8, -3.0], material="dark_oak")
    asm.add_cube("scythe", "sc_shaft_hi", [-10.7, 18.6, -4.6], [-9.1, 40.8, -3.0], material="dark_oak")
    asm.add_cube("scythe", "sc_collar", [-11.4, 41.0, -5.4], [-8.4, 43.9, -2.2], material="royal_gold")
    asm.add_cube(
        "scythe", "sc_blade_1", [-10.8, 41.2, -15.4], [-9.0, 44.5, -5.6],
        origin=[-9.9, 41.2, -5.6], rotation=[-8.0, 0.0, 0.0], material="mithril_silver", detail="blade_rune",
    )
    asm.add_cube(
        "scythe", "sc_blade_2", [-10.6, 37.6, -23.0], [-9.2, 41.6, -15.6],
        origin=[-9.9, 39.6, -15.6], rotation=[-20.0, 0.0, 0.0], material="steel", detail="blade_edge",
    )
    asm.add_cube(
        "scythe", "sc_blade_tip", [-10.4, 31.8, -27.2], [-9.4, 36.8, -22.8],
        origin=[-9.9, 36.8, -22.8], rotation=[-32.0, 0.0, 0.0], material="teal_glow", detail="blade_edge",
    )

    # Orbiting Spectral Slash Ring (vfx_reap_ring)
    asm.add_bone("vfx_reap_ring", [0, 22.0, 0], parent="root")
    ring_segs = [
        ("vfx_r1", [-17.0, 21.45, -24.2], [-6.5, 22.55, -22.4]),
        ("vfx_r2", [6.5, 21.45, -24.2], [17.0, 22.55, -22.4]),
        ("vfx_r3", [22.4, 21.45, -11.0], [24.2, 22.55, 11.0]),
        ("vfx_r4", [6.5, 21.45, 22.4], [17.0, 22.55, 24.2]),
        ("vfx_r5", [-17.0, 21.45, 22.4], [-6.5, 22.55, 24.2]),
        ("vfx_r6", [-24.2, 21.45, -11.0], [-22.4, 22.55, 11.0]),
    ]
    for rname, fxyz, txyz in ring_segs:
        asm.add_cube("vfx_reap_ring", rname, fxyz, txyz, material="teal_glow", detail="vfx_energy")

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 2.6, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "cloak_back_1": [("rotation", 0.0, (3, 0, 0), "catmullrom"), ("rotation", 1.0, (10, 0, 0), "catmullrom"), ("rotation", 2.0, (3, 0, 0), "catmullrom")],
            "cloak_back_2": [("rotation", 0.0, (-3, 0, 0), "catmullrom"), ("rotation", 1.0, (12, 0, 0), "catmullrom"), ("rotation", 2.0, (-3, 0, 0), "catmullrom")],
            "cloak_back_3": [("rotation", 0.0, (-6, 0, 0), "catmullrom"), ("rotation", 1.0, (14, 0, 0), "catmullrom"), ("rotation", 2.0, (-6, 0, 0), "catmullrom")],
            "arm_l_upper": [("rotation", 0.0, (-3, 0, 2), "catmullrom"), ("rotation", 1.0, (4, 0, -2), "catmullrom"), ("rotation", 2.0, (-3, 0, 2), "catmullrom")],
            "arm_r_upper": [("rotation", 0.0, (3, 0, -2), "catmullrom"), ("rotation", 1.0, (-4, 0, 2), "catmullrom"), ("rotation", 2.0, (3, 0, -2), "catmullrom")],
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
            "arm_r_upper": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.35, (-50, -22, -40), "catmullrom"),
                ("rotation", 1.25, (-64, 22, -72), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "arm_r_forearm": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.50, (-18, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "cloak_back_1": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.9, (24, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
            "cloak_back_2": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.9, (28, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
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
        asm.add_cube("plant", "trunk_s3", [6.5, 2.05, 6.5], [9.5, 5.8, 9.5], material="oak_wood")
        asm.add_cube("plant", "canopy_base", [2.4, 5.85, 2.4], [13.6, 12.6, 13.6], material="leaf_green")
        asm.add_cube("plant", "canopy_mid", [3.8, 12.65, 3.8], [12.2, 16.8, 12.2], material="moss_foliage")
        asm.add_cube("plant", "canopy_crown", [5.6, 16.85, 5.6], [10.4, 19.2, 10.4], material="stem_green")
        # Outer foliage clusters
        asm.add_cube("plant", "leaf_pad_n", [4.8, 7.5, 0.8], [11.2, 11.2, 2.3], material="stem_green")
        asm.add_cube("plant", "leaf_pad_s", [4.8, 7.5, 13.7], [11.2, 11.2, 15.2], material="stem_green")
        asm.add_cube("plant", "leaf_pad_e", [13.7, 7.5, 4.8], [15.2, 11.2, 11.2], material="moss_foliage")
        asm.add_cube("plant", "leaf_pad_w", [0.8, 7.5, 4.8], [2.3, 11.2, 11.2], material="moss_foliage")
        # 7 luminous starlight berries + crown star blossom
        berries = [
            ("berry_1", [5.0, 12.8, 1.8], [7.0, 14.8, 3.7], "star_berry"),
            ("berry_2", [9.2, 13.4, 1.8], [11.2, 15.4, 3.7], "star_berry"),
            ("berry_3", [12.3, 12.8, 6.2], [14.3, 14.8, 8.2], "star_berry"),
            ("berry_4", [1.7, 12.8, 7.8], [3.7, 14.8, 9.8], "star_berry"),
            ("berry_5", [6.8, 13.2, 12.3], [8.8, 15.2, 14.3], "star_berry"),
            ("berry_6", [2.6, 7.6, 0.0], [4.4, 9.4, 1.8], "blizzard_glow"),
            ("berry_7", [11.6, 7.6, 0.0], [13.4, 9.4, 1.8], "blizzard_glow"),
        ]
        for bname, fxyz, txyz, bmat in berries:
            asm.add_cube("plant", bname, fxyz, txyz, material=bmat, detail="magma_core")
        asm.add_cube("plant", "star_blossom", [7.0, 19.3, 7.0], [9.0, 21.3, 9.0], material="spirit_fire_gold", detail="magma_core")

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
        accent_material="royal_gold",
        gem_material="spirit_fire_cyan",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("body", [8, 8, 8], parent="root")

    # Head & hinged fang jaw (front is -Z; all coords strictly within MC [-16, 32])
    asm.add_bone("head", [8.0, 8.5, 4.0], parent="body")
    asm.add_cube("head", "head_cranium", [4.2, 6.4, -2.0], [11.8, 12.6, 4.2], material="deep_scale", detail="fish_face")
    asm.add_cube("head", "brow_ridge", [4.8, 12.65, -1.6], [11.2, 13.8, 3.6], material="fin_blue")
    asm.add_cube("head", "upper_fang_l", [10.4, 5.4, -1.8], [11.4, 6.35, -0.8], material="ivory")
    asm.add_cube("head", "upper_fang_r", [4.6, 5.4, -1.8], [5.6, 6.35, -0.8], material="ivory")

    asm.add_bone("jaw", [8.0, 4.5, 3.8], parent="head", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [4.5, 2.8, -2.8], [11.5, 4.5, 3.8], material="deep_scale")
    asm.add_cube("jaw", "lower_fang_l", [9.0, 4.55, -2.5], [9.9, 5.35, -1.6], material="ivory")
    asm.add_cube("jaw", "lower_fang_r", [6.1, 4.55, -2.5], [7.0, 5.35, -1.6], material="ivory")

    # Curved 3-Bone Bioluminescent Angler Lure Stalk (lure_base -> lure_tip -> lure_bulb)
    asm.add_bone("lure_base", [8.0, 14.0, -0.6], parent="head", rotation=[-16.0, 0.0, 0.0])
    asm.add_cube(
        "lure_base", "stalk_up", [7.5, 14.2, -1.4], [8.5, 18.2, -0.4],
        origin=[8.0, 14.2, -0.9], rotation=[-22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_bone("lure_tip", [8.0, 18.1, -2.8], parent="lure_base", rotation=[-18.0, 0.0, 0.0])
    asm.add_cube(
        "lure_tip", "stalk_fwd", [7.55, 17.5, -7.8], [8.45, 18.4, -2.9],
        origin=[8.0, 17.95, -2.9], rotation=[22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_bone("lure_bulb", [8.0, 16.2, -7.5], parent="lure_tip", rotation=[24.0, 0.0, 0.0])
    asm.add_cube("lure_bulb", "esca_stem", [7.6, 13.8, -7.9], [8.4, 16.1, -7.1], material="royal_gold")
    asm.add_cube("lure_bulb", "esca_orb", [6.6, 11.0, -8.9], [9.4, 13.7, -6.1], material="spirit_fire_cyan", detail="magma_core")

    # Mid body + bioluminescent lateral spots + angled pectoral & dorsal fins
    asm.add_cube("body", "torso_mid", [4.6, 4.6, 4.3], [11.4, 12.2, 12.4], material="deep_scale", detail="scales")
    asm.add_cube(
        "body", "belly_fin", [7.4, 2.0, 6.2], [8.6, 4.2, 10.6],
        origin=[8.0, 4.2, 6.2], rotation=[22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_cube("body", "spot_l1", [11.45, 7.6, 5.6], [11.95, 9.2, 7.2], material="spirit_fire_cyan")
    asm.add_cube("body", "spot_l2", [11.45, 7.6, 9.0], [11.95, 9.2, 10.6], material="teal_glow")
    asm.add_cube("body", "spot_r1", [4.05, 7.6, 5.6], [4.55, 9.2, 7.2], material="spirit_fire_cyan")
    asm.add_cube("body", "spot_r2", [4.05, 7.6, 9.0], [4.55, 9.2, 10.6], material="teal_glow")

    asm.add_bone("dorsal_fin", [8.0, 12.4, 8.0], parent="body")
    asm.add_cube(
        "dorsal_fin", "dorsal_a", [7.4, 12.6, 5.0], [8.6, 16.6, 8.6],
        origin=[8.0, 12.6, 8.6], rotation=[22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_cube(
        "dorsal_fin", "dorsal_b", [7.5, 12.6, 9.4], [8.5, 15.6, 12.0],
        origin=[8.0, 12.6, 12.0], rotation=[22.5, 0.0, 0.0], material="teal_glow",
    )

    asm.add_bone("left_fin", [12.4, 6.2, 6.0], parent="body", rotation=[0.0, -14.0, -8.0])
    asm.add_cube("left_fin", "pec_fin_l", [12.9, 4.8, 5.2], [17.0, 7.2, 9.4], origin=[12.9, 6.0, 7.2], rotation=[0, 0, -22.5], material="fin_blue")
    asm.add_bone("right_fin", [3.6, 6.2, 6.0], parent="body", rotation=[0.0, 14.0, 8.0])
    asm.add_cube("right_fin", "pec_fin_r", [-1.0, 4.8, 5.2], [3.1, 7.2, 9.4], origin=[3.1, 6.0, 7.2], rotation=[0, 0, 22.5], material="fin_blue")

    # 4-Segment Articulated Fish Spine (body -> tail_mid -> tail_fin -> fin_tip)
    asm.add_bone("tail_mid", [8.0, 8.2, 12.6], parent="body", rotation=[0.0, 10.0, 0.0])
    asm.add_cube("tail_mid", "tail_peduncle", [5.8, 5.8, 13.0], [10.2, 10.6, 17.6], material="deep_scale", detail="scales")

    asm.add_bone("tail_fin", [8.0, 8.2, 17.9], parent="tail_mid", rotation=[0.0, -14.0, 0.0])
    asm.add_cube(
        "tail_fin", "caudal_up", [7.4, 8.8, 18.4], [8.6, 12.6, 22.8],
        origin=[8.0, 8.8, 18.4], rotation=[-22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_cube(
        "tail_fin", "caudal_low", [7.4, 3.8, 18.4], [8.6, 7.6, 22.8],
        origin=[8.0, 7.6, 18.4], rotation=[22.5, 0.0, 0.0], material="fin_blue",
    )

    asm.add_bone("fin_tip", [8.0, 8.2, 22.8], parent="tail_fin", rotation=[0.0, -10.0, 0.0])
    asm.add_cube(
        "fin_tip", "caudal_glow_up", [7.5, 11.1, 22.9], [8.5, 13.5, 26.2],
        origin=[8.0, 11.1, 22.9], rotation=[-22.5, 0.0, 0.0], material="spirit_fire_cyan",
    )
    asm.add_cube(
        "fin_tip", "caudal_glow_low", [7.5, 2.9, 22.9], [8.5, 5.3, 26.2],
        origin=[8.0, 5.3, 22.9], rotation=[22.5, 0.0, 0.0], material="teal_glow",
    )

    asm.add_animation(
        "idle", "loop", 1.8,
        {
            "body": [("rotation", 0.0, (0, -6, 0), "catmullrom"), ("rotation", 0.9, (0, 6, 0), "catmullrom"), ("rotation", 1.8, (0, -6, 0), "catmullrom")],
            "tail_mid": [("rotation", 0.0, (0, 12, 0), "catmullrom"), ("rotation", 0.9, (0, -12, 0), "catmullrom"), ("rotation", 1.8, (0, 12, 0), "catmullrom")],
            "tail_fin": [("rotation", 0.0, (0, 18, 0), "catmullrom"), ("rotation", 0.9, (0, -18, 0), "catmullrom"), ("rotation", 1.8, (0, 18, 0), "catmullrom")],
            "fin_tip": [("rotation", 0.0, (0, 24, 0), "catmullrom"), ("rotation", 0.9, (0, -24, 0), "catmullrom"), ("rotation", 1.8, (0, 24, 0), "catmullrom")],
            "lure_bulb": [("rotation", 0.0, (-12, 0, 0), "catmullrom"), ("rotation", 0.9, (12, 0, 0), "catmullrom"), ("rotation", 1.8, (-12, 0, 0), "catmullrom")],
            "left_fin": [("rotation", 0.0, (0, -6, 0), "catmullrom"), ("rotation", 0.9, (0, 8, 0), "catmullrom"), ("rotation", 1.8, (0, -6, 0), "catmullrom")],
            "right_fin": [("rotation", 0.0, (0, 6, 0), "catmullrom"), ("rotation", 0.9, (0, -8, 0), "catmullrom"), ("rotation", 1.8, (0, 6, 0), "catmullrom")],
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
            "tail_mid": [
                ("rotation", 0.0, (0, 20, 0), "catmullrom"),
                ("rotation", 0.45, (0, -24, 0), "catmullrom"),
                ("rotation", 0.90, (0, 24, 0), "catmullrom"),
                ("rotation", 1.35, (0, -20, 0), "catmullrom"),
                ("rotation", 1.8, (0, 20, 0), "catmullrom"),
            ],
            "tail_fin": [
                ("rotation", 0.0, (0, 28, 0), "catmullrom"),
                ("rotation", 0.45, (0, -30, 0), "catmullrom"),
                ("rotation", 0.90, (0, 30, 0), "catmullrom"),
                ("rotation", 1.35, (0, -26, 0), "catmullrom"),
                ("rotation", 1.8, (0, 28, 0), "catmullrom"),
            ],
            "fin_tip": [
                ("rotation", 0.0, (0, 34, 0), "catmullrom"),
                ("rotation", 0.45, (0, -36, 0), "catmullrom"),
                ("rotation", 0.90, (0, 36, 0), "catmullrom"),
                ("rotation", 1.8, (0, 34, 0), "catmullrom"),
            ],
            "jaw": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.50, (38, 0, 0), "catmullrom"),
                ("rotation", 0.72, (-6, 0, 0), "catmullrom"),
                ("rotation", 1.15, (32, 0, 0), "catmullrom"),
                ("rotation", 1.38, (0, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "lure_base": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-16, 0, 0), "catmullrom"),
                ("rotation", 1.15, (12, 0, 0), "catmullrom"),
                ("rotation", 1.8, (0, 0, 0), "catmullrom"),
            ],
            "left_fin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.6, (0, 22, 0), "catmullrom"), ("rotation", 1.2, (0, -16, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
            "right_fin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.6, (0, -22, 0), "catmullrom"), ("rotation", 1.2, (0, 16, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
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
    asm.add_cube("rod", "reel_mount", [6.8, 4.1, 6.8], [9.2, 6.0, 9.2], material="royal_gold")
    asm.add_cube("rod", "reel_spool", [9.3, 3.8, 6.4], [11.6, 6.4, 9.6], material="brass")
    asm.add_cube("rod", "reel_gem", [11.65, 4.6, 7.4], [12.1, 5.6, 8.6], material="spirit_fire_cyan")
    asm.add_cube("rod", "blank_1", [7.3, 6.1, 7.3], [8.7, 15.0, 8.7], material="cherry_wood")
    asm.add_cube("rod", "eyelet_1", [7.4, 15.1, 6.0], [8.6, 16.1, 7.2], material="royal_gold")
    asm.add_cube("rod", "blank_2", [7.4, 15.1, 7.4], [8.6, 23.0, 8.6], material="oak_wood")
    asm.add_cube("rod", "eyelet_2", [7.5, 23.1, 6.2], [8.5, 24.0, 7.3], material="royal_gold")
    asm.add_cube("rod", "blank_tip", [7.5, 23.1, 7.5], [8.5, 30.2, 8.5], material="spirit_fire_cyan")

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
        accent_material="royal_gold",
        gem_material="spirit_fire_cyan",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_pet", [-9, 0, -9], [9, 20, 9], is_hitbox=True)
    asm.add_bone("body", [0, 8.0, 0], parent="root")

    # Sculpted graceful fox torso: arched chest, slender waist, raised haunches
    asm.add_cube("body", "chest_core", [-3.3, 5.8, -5.0], [3.3, 10.9, -0.4], material="snow_fur")
    asm.add_cube(
        "body", "chest_ruff", [-3.6, 6.2, -6.9], [3.6, 10.6, -5.45],
        origin=[0.0, 8.4, -6.1], rotation=[12.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_cube("body", "waist_mid", [-2.7, 6.2, -0.3], [2.7, 10.5, 3.2], material="snow_fur")
    asm.add_cube("body", "rump_haunch", [-3.2, 6.0, 3.3], [3.2, 11.2, 6.8], material="snow_fur")
    asm.add_cube("body", "belly_fluff", [-1.4, 5.2, -4.2], [1.4, 5.75, 2.8], material="cream_belly")
    asm.add_cube("body", "back_fur_ridge", [-2.2, 11.0, -4.4], [2.2, 11.55, 2.8], material="cream_belly")

    # Shimenawa twisted shrine cord + dangling golden suzu bell (snugly draped on chest)
    asm.add_bone("shrine_collar", [0.0, 9.8, -5.8], parent="body")
    asm.add_cube(
        "shrine_collar", "shimenawa_front", [-3.7, 8.8, -8.1], [3.7, 10.3, -6.9],
        origin=[0.0, 9.55, -7.5], rotation=[14.0, 0.0, 0.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_l", [3.6, 9.0, -5.0], [4.45, 10.5, -2.2],
        origin=[3.6, 9.75, -3.6], rotation=[6.0, 6.0, -8.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_r", [-4.45, 9.0, -5.0], [-3.6, 10.5, -2.2],
        origin=[-3.6, 9.75, -3.6], rotation=[6.0, -6.0, 8.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_knot_l", [2.1, 8.5, -9.0], [3.3, 9.6, -8.3],
        origin=[2.7, 9.05, -8.65], rotation=[0.0, 0.0, -18.0], material="cream_belly",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_knot_r", [-3.3, 8.5, -9.0], [-2.1, 9.6, -8.3],
        origin=[-2.7, 9.05, -8.65], rotation=[0.0, 0.0, 18.0], material="cream_belly",
    )
    asm.add_bone("suzu_bell", [0.0, 8.4, -8.15], parent="shrine_collar", rotation=[10.0, 0.0, 0.0])
    asm.add_cube("suzu_bell", "bell_orb", [-1.0, 6.4, -9.15], [1.0, 8.3, -7.15], material="royal_gold")
    asm.add_cube("suzu_bell", "bell_tassel", [-0.55, 4.9, -8.6], [0.55, 6.25, -7.7], material="shrine_vermilion")

    # 4 Articulated 3-Bone Digitigrade Legs (tight concave joint pivots)
    leg_defs = [
        ("fl", 2.7, -3.4, -12.0, 16.0, -4.0, 4.0),
        ("fr", -2.7, -3.4, -12.0, 16.0, -4.0, -4.0),
        ("bl", 2.7, 4.7, 14.0, -22.0, 8.0, 4.0),
        ("br", -2.7, 4.7, 14.0, -22.0, 8.0, -4.0),
    ]
    for tag, cx, cz, r_th, r_sh, r_pw, rz_out in leg_defs:
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        pw_b = f"leg_{tag}_paw"
        asm.add_bone(th_b, [cx, 5.75, cz], parent="body", rotation=[r_th, 0.0, rz_out])
        asm.add_cube(th_b, f"{tag}_thigh", [cx - 1.05, 3.45, cz - 1.1], [cx + 1.05, 5.48, cz + 1.1], material="snow_fur")

        sh_piv_z = cz - 0.85 if r_sh > 0 else cz + 0.85
        asm.add_bone(sh_b, [cx, 3.4, sh_piv_z], parent=th_b, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh_b, f"{tag}_shin", [cx - 0.85, 1.35, cz - 0.85], [cx + 0.85, 3.3, cz + 0.85], material="snow_fur")

        pw_piv_z = cz - 0.85 if r_pw > 0 else cz + 0.85
        asm.add_bone(pw_b, [cx, 1.3, pw_piv_z], parent=sh_b, rotation=[r_pw, 0.0, 0.0])
        asm.add_cube(pw_b, f"{tag}_paw", [cx - 0.95, 0.0, cz - 1.35], [cx + 0.95, 1.22, cz + 0.85], material="shrine_vermilion")

    # Sculpted Fox Head: flared cheek ruffs, 2-step tapered muzzle, hinged jaw, angled ears
    asm.add_bone("h_head", [0.0, 11.8, -5.4], parent="body")
    asm.add_cube("h_head", "head_skull", [-3.5, 11.8, -10.8], [3.5, 17.7, -4.2], material="snow_fur", detail="fox_face")
    asm.add_cube("h_head", "head_crown", [-2.7, 17.75, -9.9], [2.7, 18.6, -4.9], material="snow_fur")

    # Flared cheek fur tufts (swept outward and back)
    asm.add_cube(
        "h_head", "cheek_l", [3.75, 12.1, -9.0], [5.35, 15.1, -5.2],
        origin=[3.75, 13.6, -9.0], rotation=[0.0, 22.0, -12.0], material="snow_fur",
    )
    asm.add_cube(
        "h_head", "cheek_r", [-5.35, 12.1, -9.0], [-3.75, 15.1, -5.2],
        origin=[-3.75, 13.6, -9.0], rotation=[0.0, -22.0, 12.0], material="snow_fur",
    )

    # 2-Step tapered muzzle + wet nose + slender hinged jaw
    asm.add_cube(
        "h_head", "snout_bridge", [-1.9, 13.0, -13.7], [1.9, 15.1, -11.2],
        origin=[0.0, 15.0, -11.2], rotation=[-8.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_cube(
        "h_head", "snout_tip", [-1.3, 12.7, -15.6], [1.3, 14.3, -13.95],
        origin=[0.0, 13.9, -13.95], rotation=[-6.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_cube("h_head", "wet_nose", [-0.65, 13.35, -16.35], [0.65, 14.15, -15.7], material="lacquer_black")
    asm.add_bone("jaw", [0.0, 12.2, -10.9], parent="h_head", rotation=[6.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [-1.4, 11.4, -14.5], [1.4, 12.3, -11.1], material="cream_belly")

    # Large Angled Pointed Fox Ears (ear_l / ear_r bones with inner pink fluff & vermilion tips)
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        eb = f"ear_{side}"
        ex = 2.4 * sgn
        asm.add_bone(eb, [ex, 18.7, -7.2], parent="h_head", rotation=[-10.0, 14.0 * sgn, -18.0 * sgn])
        x0, x1 = (1.3, 3.5) if sgn > 0 else (-3.5, -1.3)
        asm.add_cube(eb, f"ear_{side}_base", [x0, 19.2, -7.9], [x1, 22.3, -6.2], material="snow_fur")
        ix0, ix1 = (1.7, 3.1) if sgn > 0 else (-3.1, -1.7)
        asm.add_cube(eb, f"ear_{side}_pink", [ix0, 19.5, -8.3], [ix1, 21.9, -7.95], material="fox_ear_pink")
        mx0, mx1 = (1.55, 3.25) if sgn > 0 else (-3.25, -1.55)
        asm.add_cube(eb, f"ear_{side}_mid", [mx0, 22.4, -7.7], [mx1, 24.6, -6.4], material="shrine_vermilion")
        tx0, tx1 = (1.9, 2.9) if sgn > 0 else (-2.9, -1.9)
        asm.add_cube(eb, f"ear_{side}_tip", [tx0, 24.7, -7.45], [tx1, 26.4, -6.65], material="shrine_vermilion")

    # True 9 Lush Curved Multi-Segment Tails (27 tail bones in a 3D celestial lotus arc)
    asm.add_bone("tail_fan", [0.0, 8.8, 7.0], parent="body")
    asm.add_cube("tail_fan", "tail_root_tuft", [-2.6, 7.4, 6.85], [2.6, 10.2, 8.0], material="snow_fur")

    # 9 tails fanned yaw -68..+68 deg, alternating upper/lower elevation for dense lush 3D volume
    tail_layout = [
        # (idx, yaw_deg, base_pitch_deg, root_x, root_y, root_z, mid_pitch, tip_pitch)
        (0, -68.0, -16.0, -3.5, 7.6, 7.7, -14.0, 20.0),
        (1, -51.0, -30.0, -2.8, 9.9, 7.9, -15.0, 22.0),
        (2, -34.0, -18.0, -1.9, 7.4, 8.2, -16.0, 22.0),
        (3, -17.0, -34.0, -1.5, 9.9, 8.2, -16.0, 24.0),
        (4, 0.0, -52.0, 0.0, 11.3, 8.0, -14.0, 26.0),
        (5, 17.0, -34.0, 1.5, 9.9, 8.2, -16.0, 24.0),
        (6, 34.0, -18.0, 1.9, 7.4, 8.2, -16.0, 22.0),
        (7, 51.0, -30.0, 2.8, 9.9, 7.9, -15.0, 22.0),
        (8, 68.0, -16.0, 3.5, 7.6, 7.7, -14.0, 20.0),
    ]
    for tidx, yaw_d, base_rx, rx, ry, rz, mid_rx, tip_rx in tail_layout:
        b_base = f"tail_{tidx}_base"
        b_mid = f"tail_{tidx}_mid"
        b_tip = f"tail_{tidx}_tip"
        asm.add_bone(b_base, [rx, ry, rz], parent="tail_fan", rotation=[base_rx, yaw_d, 0.0])
        asm.add_cube(b_base, f"t{tidx}_seg1", [rx - 0.78, ry - 0.78, rz + 0.75], [rx + 0.78, ry + 0.78, rz + 4.95], material="snow_fur")

        # Concave top pivot for upward mid_rx bend keeps fur seam hairline-tight
        asm.add_bone(b_mid, [rx, ry + 1.0, rz + 5.05], parent=b_base, rotation=[mid_rx, 0.0, 0.0])
        asm.add_cube(b_mid, f"t{tidx}_seg2", [rx - 1.05, ry - 1.05, rz + 5.1], [rx + 1.05, ry + 1.05, rz + 10.6], material="snow_fur")

        # Concave bottom pivot for downward tip_rx curl keeps tip flush
        asm.add_bone(b_tip, [rx, ry - 0.78, rz + 10.7], parent=b_mid, rotation=[tip_rx, 0.0, 0.0])
        asm.add_cube(b_tip, f"t{tidx}_seg3", [rx - 0.78, ry - 0.78, rz + 10.75], [rx + 0.78, ry + 0.78, rz + 15.0], material="shrine_vermilion")
        asm.add_cube(b_tip, f"t{tidx}_point", [rx - 0.45, ry - 0.45, rz + 15.08], [rx + 0.45, ry + 0.45, rz + 16.8], material="cream_belly")

    # 2 Sleek Multi-Tier Sculpted Foxfire Teardrop Wisps
    asm.add_bone("vfx_foxfire_orbit", [0.0, 13.5, -1.0], parent="root")
    for side, wx, wy, wz, sgn in (("l", 11.2, 13.0, -4.0, 1.0), ("r", -11.2, 11.8, -0.5, -1.0)):
        wb = f"wisp_{side}"
        asm.add_bone(wb, [wx, wy, wz], parent="vfx_foxfire_orbit", rotation=[0.0, 0.0, -10.0 * sgn])
        asm.add_cube(
            wb, f"wisp_{side}_drop", [wx - 0.65, wy - 1.9, wz - 0.65], [wx + 0.65, wy - 0.85, wz + 0.65],
            origin=[wx, wy - 1.4, wz], rotation=[0.0, 45.0, 0.0], material="spirit_fire_gold", detail="vfx_energy",
        )
        asm.add_cube(
            wb, f"wisp_{side}_core", [wx - 1.05, wy - 0.75, wz - 1.05], [wx + 1.05, wy + 1.15, wz + 1.05],
            origin=[wx, wy + 0.2, wz], rotation=[0.0, 45.0, 0.0], material="blizzard_glow", detail="vfx_energy",
        )
        asm.add_cube(
            wb, f"wisp_{side}_spire", [wx - 0.6, wy + 1.4, wz - 0.6], [wx + 0.6, wy + 3.5, wz + 0.6],
            origin=[wx, wy + 1.4, wz], rotation=[14.0, 22.0 * sgn, -12.0 * sgn], material="spirit_fire_cyan", detail="vfx_energy",
        )

    # Smooth organic animations driving head, ears, legs, bell, all 9 tails, and wisps
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 0.7, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
        "h_head": [("rotation", 0.0, (2, -5, 0), "catmullrom"), ("rotation", 1.0, (-3, 5, 0), "catmullrom"), ("rotation", 2.0, (2, -5, 0), "catmullrom")],
        "ear_l": [("rotation", 0.0, (0, 0, -3), "catmullrom"), ("rotation", 1.0, (4, 0, 5), "catmullrom"), ("rotation", 2.0, (0, 0, -3), "catmullrom")],
        "ear_r": [("rotation", 0.0, (0, 0, 3), "catmullrom"), ("rotation", 1.0, (4, 0, -5), "catmullrom"), ("rotation", 2.0, (0, 0, 3), "catmullrom")],
        "suzu_bell": [("rotation", 0.0, (-4, 0, 4), "catmullrom"), ("rotation", 1.0, (4, 0, -4), "catmullrom"), ("rotation", 2.0, (-4, 0, 4), "catmullrom")],
        "tail_fan": [("rotation", 0.0, (-4, 0, 0), "catmullrom"), ("rotation", 1.0, (5, 0, 0), "catmullrom"), ("rotation", 2.0, (-4, 0, 0), "catmullrom")],
        "vfx_foxfire_orbit": [("rotation", 0.0, (0, 0, 0), "linear"), ("rotation", 2.0, (0, 360, 0), "linear")],
        "wisp_l": [("position", 0.0, (0, -0.5, 0), "catmullrom"), ("position", 1.0, (0, 0.9, 0), "catmullrom"), ("position", 2.0, (0, -0.5, 0), "catmullrom")],
        "wisp_r": [("position", 0.0, (0, 0.9, 0), "catmullrom"), ("position", 1.0, (0, -0.5, 0), "catmullrom"), ("position", 2.0, (0, 0.9, 0), "catmullrom")],
    }
    for tidx in range(9):
        phase = 1.0 if tidx % 2 == 0 else -1.0
        idle_tracks[f"tail_{tidx}_base"] = [
            ("rotation", 0.0, (3.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (-3.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (3.0 * phase, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"tail_{tidx}_mid"] = [
            ("rotation", 0.0, (-5.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (5.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-5.0 * phase, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"tail_{tidx}_tip"] = [
            ("rotation", 0.0, (7.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (-7.0 * phase, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (7.0 * phase, 0.0, 0.0), "catmullrom"),
        ]
    asm.add_animation("idle", "loop", 2.0, idle_tracks)

    attack_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0, 0, 0), "catmullrom"),
            ("position", 0.40, (0, -2.0, 1.5), "catmullrom"),
            ("position", 0.85, (0, 7.2, -4.8), "catmullrom"),
            ("position", 1.35, (0, 0.4, -0.8), "catmullrom"),
            ("position", 1.8, (0, 0, 0), "catmullrom"),
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.40, (14, 0, 0), "catmullrom"),
            ("rotation", 0.85, (-20, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.40, (-12, 0, 0), "catmullrom"),
            ("rotation", 0.85, (14, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ],
        "jaw": [
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.85, (28, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ],
        "ear_l": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (16, 0, -10), "catmullrom"), ("rotation", 0.85, (-10, 0, 6), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "ear_r": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (16, 0, 10), "catmullrom"), ("rotation", 0.85, (-10, 0, -6), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "leg_fl_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (24, 0, 0), "catmullrom"), ("rotation", 0.85, (-42, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "leg_fr_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (24, 0, 0), "catmullrom"), ("rotation", 0.85, (-42, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "leg_bl_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (-22, 0, 0), "catmullrom"), ("rotation", 0.85, (38, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "leg_br_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.40, (-22, 0, 0), "catmullrom"), ("rotation", 0.85, (38, 0, 0), "catmullrom"), ("rotation", 1.8, (0, 0, 0), "catmullrom")],
        "tail_fan": [
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.85, (-22, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ],
        "vfx_foxfire_orbit": [
            ("rotation", 0.0, (0, 0, 0), "linear"),
            ("rotation", 1.8, (0, 720, 0), "linear"),
            ("scale", 0.0, (0.95, 0.95, 0.95), "catmullrom"),
            ("scale", 0.85, (1.35, 1.35, 1.35), "catmullrom"),
            ("scale", 1.8, (0.95, 0.95, 0.95), "catmullrom"),
        ],
    }
    for tidx in range(9):
        attack_tracks[f"tail_{tidx}_mid"] = [
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.85, (-14, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ]
        attack_tracks[f"tail_{tidx}_tip"] = [
            ("rotation", 0.0, (0, 0, 0), "catmullrom"),
            ("rotation", 0.85, (-12, 0, 0), "catmullrom"),
            ("rotation", 1.8, (0, 0, 0), "catmullrom"),
        ]
    asm.add_animation("attack", "once", 1.8, attack_tracks)
    return asm


def _build_runebound_war_stag_mount(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "runebound_war_stag_mount",
        accent_material="royal_gold",
        gem_material="spirit_fire_cyan",
        palette_override=palette_override,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_mount", [-12, 0, -12], [12, 36, 12], is_hitbox=True)
    asm.add_bone("body", [0, 19.0, 2.0], parent="root")

    # Sculpted Celestial Cervid Torso: deep chest, tucked waist, muscular haunches
    asm.add_cube("body", "chest_front", [-5.4, 15.8, -10.8], [5.4, 25.4, -2.6], material="stag_coat_silver")
    asm.add_cube("body", "waist_mid", [-4.6, 16.6, -2.5], [4.6, 25.0, 5.2], material="stag_coat_silver")
    asm.add_cube("body", "rump_back", [-5.2, 16.2, 5.3], [5.2, 25.2, 12.2], material="stag_coat_silver")
    asm.add_cube(
        "body", "chest_barding", [-5.8, 16.8, -12.6], [5.8, 24.4, -11.55],
        origin=[0.0, 20.6, -12.0], rotation=[10.0, 0.0, 0.0], material="royal_gold", detail="armor_plate",
    )
    asm.add_cube(
        "body", "chest_rune", [-1.8, 19.2, -13.3], [1.8, 22.6, -12.7],
        origin=[0.0, 20.6, -12.0], rotation=[10.0, 0.0, 0.0], material="spirit_fire_cyan", detail="magma_core",
    )
    asm.add_cube(
        "body", "flank_plate_l", [5.6, 18.2, -7.2], [6.4, 23.6, 5.8],
        origin=[5.6, 23.6, -0.7], rotation=[0.0, 0.0, 8.0], material="mithril_silver", detail="armor_trim",
    )
    asm.add_cube(
        "body", "flank_plate_r", [-6.4, 18.2, -7.2], [-5.6, 23.6, 5.8],
        origin=[-5.6, 23.6, -0.7], rotation=[0.0, 0.0, -8.0], material="mithril_silver", detail="armor_trim",
    )
    # Sculpted war saddle + mount seat bone
    asm.add_cube("body", "saddle_base", [-5.4, 25.45, -4.2], [5.4, 27.1, 4.8], material="leather", detail="armor_trim")
    asm.add_cube(
        "body", "saddle_cantle", [-5.0, 27.4, 3.6], [5.0, 30.0, 5.2],
        origin=[0.0, 27.4, 4.4], rotation=[16.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "body", "saddle_pommel", [-4.2, 27.4, -4.4], [4.2, 29.2, -3.0],
        origin=[0.0, 27.4, -3.7], rotation=[-14.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_bone("mount", [0.0, 27.5, 0.4], parent="body")

    # Angled tufted stag tail
    asm.add_bone("tail", [0.0, 22.4, 12.5], parent="body", rotation=[32.0, 0.0, 0.0])
    asm.add_cube("tail", "tail_tuft", [-1.6, 20.6, 13.5], [1.6, 23.2, 17.2], material="snow_fur")

    # 4 Articulated 3-Bone Cervid Legs (thigh -> shin -> hoof)
    leg_specs = [
        ("fl", 3.9, -8.2, -10.0, 14.0, -4.0, 3.0),
        ("fr", -3.9, -8.2, -10.0, 14.0, -4.0, -3.0),
        ("bl", 3.9, 8.8, 16.0, -24.0, 8.0, 3.0),
        ("br", -3.9, 8.8, 16.0, -24.0, 8.0, -3.0),
    ]
    for tag, cx, cz, r_th, r_sh, r_hf, rz_out in leg_specs:
        th = f"{tag}_thigh"
        sh = f"{tag}_shin"
        hf = f"{tag}_hoof"
        asm.add_bone(th, [cx, 15.8, cz], parent="body", rotation=[r_th, 0.0, rz_out])
        asm.add_cube(th, f"{tag}_upper", [cx - 1.5, 9.2, cz - 1.65], [cx + 1.5, 15.4, cz + 1.65], material="stag_coat_silver")

        asm.add_bone(sh, [cx, 9.0, cz], parent=th, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh, f"{tag}_cannon", [cx - 1.1, 2.7, cz - 1.15], [cx + 1.1, 8.5, cz + 1.15], material="mithril_silver", detail="armor_plate")

        asm.add_bone(hf, [cx, 2.5, cz], parent=sh, rotation=[r_hf, 0.0, 0.0])
        asm.add_cube(hf, f"{tag}_hoof_tip", [cx - 1.25, 0.0, cz - 1.55], [cx + 1.25, 2.2, cz + 1.25], material="lacquer_black")

    # 2-Segment Proud Arched Neck (concave pivots for smooth unbroken stag neck curve)
    asm.add_bone("neck_base", [0.0, 25.5, -10.8], parent="body", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("neck_base", "neck_lower", [-3.3, 25.7, -11.4], [3.3, 32.0, -6.0], material="stag_coat_silver")
    asm.add_cube(
        "neck_base", "mane_low", [-1.3, 26.2, -5.4], [1.3, 31.6, -3.7],
        origin=[0.0, 28.9, -4.5], rotation=[10.0, 0.0, 0.0], material="snow_fur",
    )

    asm.add_bone("neck_upper", [0.0, 32.1, -6.2], parent="neck_base", rotation=[12.0, 0.0, 0.0])
    asm.add_cube("neck_upper", "neck_high", [-2.8, 32.2, -11.0], [2.8, 37.8, -6.4], material="stag_coat_silver")
    asm.add_cube(
        "neck_upper", "mane_high", [-1.1, 32.6, -5.8], [1.1, 37.4, -4.3],
        origin=[0.0, 35.0, -5.0], rotation=[12.0, 0.0, 0.0], material="snow_fur",
    )

    # Sculpted Noble Stag Head + Attentive Ears + Branching Swept Crystal Antlers
    asm.add_bone("h_head", [0.0, 38.0, -6.6], parent="neck_upper", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("h_head", "head_skull", [-3.4, 38.1, -14.2], [3.4, 43.9, -7.4], material="stag_coat_silver", detail="stag_face")
    asm.add_cube(
        "h_head", "head_muzzle", [-2.2, 38.6, -19.8], [2.2, 42.0, -14.85],
        origin=[0.0, 42.0, -14.85], rotation=[-10.0, 0.0, 0.0], material="stag_coat_silver",
    )
    asm.add_cube(
        "h_head", "head_chanfron", [-1.9, 42.2, -19.0], [1.9, 44.0, -14.75],
        origin=[0.0, 42.2, -14.75], rotation=[-10.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube("h_head", "stag_nose", [-1.2, 38.6, -20.7], [1.2, 40.1, -19.9], material="lacquer_black")

    # Angled attentive ears
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        eb = f"ear_{side}"
        ex = 3.6 * sgn
        asm.add_bone(eb, [ex, 42.6, -9.2], parent="h_head", rotation=[-12.0, 18.0 * sgn, -36.0 * sgn])
        x0, x1 = (4.05, 5.65) if sgn > 0 else (-5.65, -4.05)
        asm.add_cube(eb, f"ear_{side}_pinna", [x0, 42.2, -10.0], [x1, 46.0, -8.4], material="stag_coat_silver")

    # Swept Branching Glowing Cyan Crystal Antlers (tightly joined beams & crystal tines)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ab = f"antler_{tag}"
        ax = 2.4 * sgn
        asm.add_bone(ab, [ax, 44.2, -10.4], parent="h_head", rotation=[18.0, 14.0 * sgn, -24.0 * sgn])

        def _xr(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        sx0, sx1 = _xr(1.7, 3.2)
        asm.add_cube(ab, f"antler_stem_{tag}", [sx0, 44.7, -11.2], [sx1, 50.2, -9.6], material="royal_gold")

        # Forward-swept glowing brow tine flush at stem
        bx0, bx1 = _xr(2.0, 3.3)
        asm.add_cube(
            ab, f"antler_brow_{tag}", [bx0, 48.6, -15.4], [bx1, 50.0, -11.7],
            origin=[2.65 * sgn, 49.3, -11.7], rotation=[-24.0, 10.0 * sgn, 0.0], material="spirit_fire_cyan",
        )

        # Swept outward main beam
        mx0, mx1 = _xr(3.4, 10.6)
        asm.add_cube(
            ab, f"antler_beam_{tag}", [mx0, 49.4, -11.1], [mx1, 51.0, -9.7],
            origin=[3.4 * sgn, 50.2, -10.4], rotation=[0.0, -10.0 * sgn, 22.0 * sgn], material="spirit_fire_cyan",
        )

        # 3 Angled Glowing Crystal Crown Tines seated closely along main beam
        t1x0, t1x1 = _xr(4.6, 5.9)
        asm.add_cube(
            ab, f"antler_tine1_{tag}", [t1x0, 52.3, -11.0], [t1x1, 58.0, -9.7],
            origin=[5.25 * sgn, 52.3, -10.35], rotation=[-12.0, 0.0, -12.0 * sgn], material="blizzard_glow",
        )
        t2x0, t2x1 = _xr(7.6, 9.0)
        asm.add_cube(
            ab, f"antler_tine2_{tag}", [t2x0, 53.6, -10.4], [t2x1, 60.4, -9.1],
            origin=[8.3 * sgn, 53.6, -9.75], rotation=[12.0, 0.0, -22.0 * sgn], material="blizzard_glow",
        )
        t3x0, t3x1 = _xr(10.0, 11.2)
        asm.add_cube(
            ab, f"antler_tine3_{tag}", [t3x0, 53.4, -9.8], [t3x1, 59.0, -8.6],
            origin=[10.6 * sgn, 53.4, -9.2], rotation=[20.0, 0.0, -34.0 * sgn], material="spirit_fire_cyan",
        )

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 0.7, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "neck_base": [("rotation", 0.0, (-3, 0, 0), "catmullrom"), ("rotation", 1.0, (4, 0, 0), "catmullrom"), ("rotation", 2.0, (-3, 0, 0), "catmullrom")],
            "neck_upper": [("rotation", 0.0, (2, 0, 0), "catmullrom"), ("rotation", 1.0, (-3, 0, 0), "catmullrom"), ("rotation", 2.0, (2, 0, 0), "catmullrom")],
            "h_head": [("rotation", 0.0, (2, -5, 0), "catmullrom"), ("rotation", 1.0, (-3, 5, 0), "catmullrom"), ("rotation", 2.0, (2, -5, 0), "catmullrom")],
            "ear_l": [("rotation", 0.0, (0, 0, -4), "catmullrom"), ("rotation", 1.0, (0, 0, 6), "catmullrom"), ("rotation", 2.0, (0, 0, -4), "catmullrom")],
            "ear_r": [("rotation", 0.0, (0, 0, 4), "catmullrom"), ("rotation", 1.0, (0, 0, -6), "catmullrom"), ("rotation", 2.0, (0, 0, 4), "catmullrom")],
            "tail": [("rotation", 0.0, (-4, 0, 0), "catmullrom"), ("rotation", 1.0, (10, 0, 0), "catmullrom"), ("rotation", 2.0, (-4, 0, 0), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "body": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (-32, 0, 0), "catmullrom"),
                ("rotation", 1.20, (-36, 0, 0), "catmullrom"),
                ("rotation", 1.65, (6, 0, 0), "catmullrom"),
                ("rotation", 2.0, (0, 0, 0), "catmullrom"),
                ("position", 0.0, (0, 0, 0), "catmullrom"),
                ("position", 0.85, (0, 5.2, 0), "catmullrom"),
                ("position", 2.0, (0, 0, 0), "catmullrom"),
            ],
            "fl_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.55, (-52, 0, 0), "catmullrom"), ("rotation", 1.15, (-36, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "fr_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.65, (-38, 0, 0), "catmullrom"), ("rotation", 1.25, (-58, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "fl_shin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.70, (44, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "fr_shin": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.90, (48, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "bl_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.85, (24, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "br_thigh": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.85, (24, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "neck_base": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.85, (14, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "neck_upper": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.85, (10, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
            "h_head": [("rotation", 0.0, (0, 0, 0), "catmullrom"), ("rotation", 0.85, (12, 0, 0), "catmullrom"), ("rotation", 2.0, (0, 0, 0), "catmullrom")],
        },
    )
    return asm


def _build_valkyrie_seraph_wings(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "valkyrie_seraph_wings",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("clasp", [8, 12, 8], parent="root")

    # Central gilded backplate clasp + halo crest (strictly within vanilla [-16, 32])
    asm.add_cube("clasp", "backplate", [5.7, 8.2, 6.8], [10.3, 15.6, 9.2], material="royal_gold", detail="armor_plate")
    asm.add_cube("clasp", "clasp_gem", [7.0, 10.6, 6.1], [9.0, 13.4, 6.7], material="spirit_fire_cyan", detail="magma_core")
    asm.add_cube(
        "clasp", "clasp_crest", [7.2, 15.9, 7.2], [8.8, 18.8, 8.8],
        origin=[8.0, 15.9, 8.0], rotation=[22.5, 0.0, 0.0], material="royal_gold",
    )

    # 3-Bone Articulated Radiant Feathered Seraph Wings (wing_root -> wing_mid -> wing_outer)
    # Single-axis {-45, -22.5, 0, 22.5, 45} feather fan + 12..36 deg swept-back bone camber
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wr = f"{side}_wing_root"
        wm = f"{side}_wing_mid"
        wo = f"{side}_wing_outer"

        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        # Tier 1: Wing Root (upper gilded arch + inner splayed white plumage)
        asm.add_bone(wr, [8.0 + 2.8 * sgn, 14.4, 8.0], parent="clasp", rotation=[0.0, -14.0 * sgn, 12.0 * sgn])
        x0, x1 = _xb(3.4, 9.4)
        asm.add_cube(
            wr, f"{side}_arch_in", [x0, 14.4, 7.1], [x1, 16.2, 8.9],
            origin=[8.0 + 3.4 * sgn, 15.3, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold", detail="armor_trim",
        )
        # Inner splayed radiant feathers + delicate golden feather quills
        x0, x1 = _xb(3.1, 5.7)
        asm.add_cube(
            wr, f"{side}_feath_1a", [x0, 6.2, 7.4], [x1, 13.6, 8.6],
            origin=[8.0 + 4.4 * sgn, 13.6, 8.0], rotation=[0.0, 0.0, 0.0],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(3.6, 5.2)
        asm.add_cube(wr, f"{side}_tip_1a", [x0, 3.8, 7.6], [x1, 6.1, 8.4], material="gold_glow")
        x0, x1 = _xb(6.3, 9.1)
        asm.add_cube(
            wr, f"{side}_feath_1b", [x0, 4.4, 7.4], [x1, 14.4, 8.6],
            origin=[8.0 + 7.7 * sgn, 14.4, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(7.3, 8.1)
        asm.add_cube(
            wr, f"{side}_quill_1b", [x0, 5.4, 6.85], [x1, 14.2, 7.3],
            origin=[8.0 + 7.7 * sgn, 14.4, 7.1], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold",
        )

        # Tier 2: Wing Mid (swept mid harness + soaring mid pinions)
        asm.add_bone(wm, [8.0 + 9.6 * sgn, 16.8, 8.0], parent=wr, rotation=[0.0, -12.0 * sgn, 6.0 * sgn])
        x0, x1 = _xb(9.8, 16.4)
        asm.add_cube(
            wm, f"{side}_arch_mid", [x0, 16.6, 7.2], [x1, 18.3, 8.8],
            origin=[8.0 + 9.8 * sgn, 17.45, 8.0], rotation=[0.0, 0.0, 0.0],
            material="royal_gold", detail="armor_trim",
        )
        x0, x1 = _xb(9.9, 12.8)
        asm.add_cube(
            wm, f"{side}_pinion_2a", [x0, 5.2, 7.4], [x1, 16.3, 8.6],
            origin=[8.0 + 12.8 * sgn, 16.3, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(13.5, 16.2)
        asm.add_cube(
            wm, f"{side}_pinion_2b", [x0, 7.2, 7.4], [x1, 16.3, 8.6],
            origin=[8.0 + 16.2 * sgn, 16.3, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(10.8, 11.9)
        asm.add_cube(
            wm, f"{side}_quill_2a", [x0, 7.0, 6.75], [x1, 16.0, 7.2],
            origin=[8.0 + 12.8 * sgn, 16.3, 7.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold",
        )

        # Tier 3: Wing Outer (dramatic fanned primary flight feathers & golden tips)
        asm.add_bone(wo, [8.0 + 16.8 * sgn, 17.4, 8.0], parent=wm, rotation=[0.0, -10.0 * sgn, -6.0 * sgn])
        x0, x1 = _xb(17.1, 20.0)
        asm.add_cube(
            wo, f"{side}_arch_out", [x0, 17.2, 7.3], [x1, 18.8, 8.7],
            origin=[8.0 + 17.1 * sgn, 18.0, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold",
        )
        x0, x1 = _xb(17.5, 20.2)
        asm.add_cube(
            wo, f"{side}_pinion_3a", [x0, 9.6, 7.45], [x1, 16.9, 8.55],
            origin=[8.0 + 20.2 * sgn, 16.9, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(20.9, 23.2)
        asm.add_cube(
            wo, f"{side}_pinion_3b", [x0, 12.4, 7.5], [x1, 19.6, 8.5],
            origin=[8.0 + 20.9 * sgn, 18.4, 8.0], rotation=[0.0, 0.0, 45.0 * sgn],
            material="seraph_feather", detail="feather_wing",
        )
        x0, x1 = _xb(21.1, 23.2)
        asm.add_cube(
            wo, f"{side}_crest_tip", [x0, 20.9, 7.6], [x1, 24.0, 8.4],
            origin=[8.0 + 21.1 * sgn, 20.9, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="gold_glow",
        )

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "left_wing_root": [("rotation", 0.0, (0, -4, 4), "catmullrom"), ("rotation", 1.0, (0, -14, 12), "catmullrom"), ("rotation", 2.0, (0, -4, 4), "catmullrom")],
            "right_wing_root": [("rotation", 0.0, (0, 4, -4), "catmullrom"), ("rotation", 1.0, (0, 14, -12), "catmullrom"), ("rotation", 2.0, (0, 4, -4), "catmullrom")],
            "left_wing_mid": [("rotation", 0.0, (0, -3, 3), "catmullrom"), ("rotation", 1.0, (0, -10, 8), "catmullrom"), ("rotation", 2.0, (0, -3, 3), "catmullrom")],
            "right_wing_mid": [("rotation", 0.0, (0, 3, -3), "catmullrom"), ("rotation", 1.0, (0, 10, -8), "catmullrom"), ("rotation", 2.0, (0, 3, -3), "catmullrom")],
            "left_wing_outer": [("rotation", 0.0, (0, -4, 2), "catmullrom"), ("rotation", 1.0, (0, -12, 8), "catmullrom"), ("rotation", 2.0, (0, -4, 2), "catmullrom")],
            "right_wing_outer": [("rotation", 0.0, (0, 4, -2), "catmullrom"), ("rotation", 1.0, (0, 12, -8), "catmullrom"), ("rotation", 2.0, (0, 4, -2), "catmullrom")],
        },
    )
    asm.add_animation(
        "attack", "once", 1.6,
        {
            "left_wing_root": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (0, -28, 24), "catmullrom"),
                ("rotation", 0.90, (0, 22, -16), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "right_wing_root": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.45, (0, 28, -24), "catmullrom"),
                ("rotation", 0.90, (0, -22, 16), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "left_wing_mid": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (0, -18, 16), "catmullrom"),
                ("rotation", 1.05, (0, 18, -14), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "right_wing_mid": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.55, (0, 18, -16), "catmullrom"),
                ("rotation", 1.05, (0, -18, 14), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "left_wing_outer": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.60, (0, -20, 14), "catmullrom"),
                ("rotation", 1.10, (0, 22, -16), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
            ],
            "right_wing_outer": [
                ("rotation", 0.0, (0, 0, 0), "catmullrom"),
                ("rotation", 0.60, (0, 20, -14), "catmullrom"),
                ("rotation", 1.10, (0, -22, 16), "catmullrom"),
                ("rotation", 1.6, (0, 0, 0), "catmullrom"),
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
# Physics-Driven Animation Rig Wiring (omni_anim_engine integration)
# ---------------------------------------------------------------------------

ASSET_ARCHETYPES: Dict[str, str] = {
    "abyssal_sovereign_boss": "biped_boss",
    "infernal_elder_dragon": "dragon",
    "crystal_colossus_boss": "biped_boss",
    "soul_reaper_wraith": "wraith",
    "solaris_greatsword_3d": "weapon",
    "solaris_battleaxe_3d": "weapon",
    "solaris_astral_scythe_3d": "weapon",
    "solaris_runed_pickaxe_3d": "weapon",
    "arcanist_spell_table": "prop_furniture",
    "mimic_treasure_chest": "prop_furniture",
    "royal_dragon_throne": "prop_furniture",
    "starlight_berry_crop": "prop_furniture",
    "abyssal_lanternfish_fishing": "aquatic_fish",
    "nine_tail_kitsune_pet": "kitsune_fox",
    "runebound_war_stag_mount": "quadruped_mount",
    "valkyrie_seraph_wings": "wings",
    "wayfarer_adventurer_backpack": "prop_furniture",
}


def _patch_anim_clip(
    bb_doc: Dict[str, Any],
    skel_bones: Mapping[str, Mapping[str, Any]],
    clip_name: str,
    tracks_by_bone: Mapping[str, Sequence[Mapping[str, Any]]],
    duration: Optional[float] = None,
) -> None:
    """Replace selected bone tracks inside a named animation clip in bb_doc."""
    target_anim = None
    for anim in bb_doc.get("animations") or []:
        if str(anim.get("name") or "") == clip_name:
            target_anim = anim
            break
    if target_anim is None:
        return
    if duration is not None:
        target_anim["length"] = round(float(duration), 4)
    animators = target_anim.setdefault("animators", {})
    for b_name, kf_list in tracks_by_bone.items():
        if b_name not in skel_bones:
            continue
        b_uid = str(skel_bones[b_name]["uuid"])
        animators[b_uid] = {
            "name": b_name,
            "type": "bone",
            "keyframes": list(kf_list),
        }


def _hide_vfx_in_clips(
    bb_doc: Dict[str, Any],
    skel_bones: Mapping[str, Mapping[str, Any]],
    vfx_bones: Sequence[str],
    clips: Sequence[str] = ("idle", "walk", "death"),
) -> None:
    """Force burst-attack VFX bones to scale (0,0,0) outside attack clips."""
    for anim in bb_doc.get("animations") or []:
        cname = str(anim.get("name") or "")
        if cname not in clips:
            continue
        dur = float(anim.get("length") or 2.0)
        animators = anim.setdefault("animators", {})
        for v_name in vfx_bones:
            if v_name not in skel_bones:
                continue
            b_uid = str(skel_bones[v_name]["uuid"])
            animators[b_uid] = {
                "name": v_name,
                "type": "bone",
                "keyframes": [
                    anim_engine.make_keyframe("scale", 0.0, (0.0, 0.0, 0.0), "linear", f"{cname}:{v_name}:hide:0"),
                    anim_engine.make_keyframe("scale", dur, (0.0, 0.0, 0.0), "linear", f"{cname}:{v_name}:hide:1"),
                ],
            }


def _apply_studio_physics_animations(bb_dict: Dict[str, Any], asset_id: str) -> Dict[str, Any]:
    """Wire omni_anim_engine physics curves, IK foot-planting, and staggered waves onto a studio rig."""
    archetype = ASSET_ARCHETYPES.get(asset_id)
    if not archetype:
        return bb_dict

    bb_out = anim_engine.apply_physics_animation_rig(
        bb_dict, archetype, clip="all", replace_existing=True
    )
    skel = anim_engine._parse_bb_skeleton(bb_out)
    bones = skel["bones"]

    if asset_id == "nine_tail_kitsune_pet":
        # 9 staggered undulating tails (3 segments/tail with 38 deg intra-tail phase lag + staggered wave)
        for cname, dur, base_a, tip_a, freq in (
            ("idle", 2.0, 9.0, 22.0, 1.0),
            ("walk", 1.2, 13.0, 28.0, 2.0),
            ("attack", 1.8, 16.0, 34.0, 1.0),
        ):
            tail_tracks: Dict[str, List[Dict[str, Any]]] = {}
            for tidx in range(9):
                chain = [f"tail_{tidx}_base", f"tail_{tidx}_mid", f"tail_{tidx}_tip"]
                w_tr = anim_engine.generate_traveling_wave_chain(
                    chain,
                    duration=dur,
                    freq_cycles=freq,
                    base_amp_deg=base_a,
                    tip_amp_deg=tip_a,
                    phase_lag_deg=38.0,
                    axis="y",
                    secondary_axis="x",
                    secondary_scale=0.45,
                    samples=13,
                    initial_phase_deg=-38.0 - tidx * 18.0,
                    anim_name=cname,
                )
                tail_tracks = anim_engine.merge_bone_tracks(tail_tracks, w_tr)
            _patch_anim_clip(bb_out, bones, cname, tail_tracks)

        # Orbiting foxfire wisps in idle + explosive 3-bone IK pounce with planted paws (min_y >= -0.25)
        idle_orb = {
            "vfx_foxfire_orbit": [
                anim_engine.make_keyframe("rotation", 0.0, (0.0, 0.0, 0.0), "linear", "kit:idle:orb:0"),
                anim_engine.make_keyframe("rotation", 1.0, (0.0, 180.0, 0.0), "linear", "kit:idle:orb:1"),
                anim_engine.make_keyframe("rotation", 2.0, (0.0, 360.0, 0.0), "linear", "kit:idle:orb:2"),
            ],
        }
        _patch_anim_clip(bb_out, bones, "idle", idle_orb)

        atk_dur = 1.8
        pounce_tracks: Dict[str, List[Dict[str, Any]]] = {}
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.26,
            strike_frac=0.13,
            hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(0.0, 0.45, 1.4),
            strike_rot=(0.0, 5.8, -3.8),
            overshoot_deg=0.7,
            settle_rot=(0.0, 0.0, 0.0),
            channel="position",
            bone_name="body",
            anim_name="attack",
        )
        body_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.26,
            strike_frac=0.13,
            hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(9.0, 0.0, 0.0),
            strike_rot=(-20.0, 0.0, 0.0),
            overshoot_deg=5.0,
            settle_rot=(0.0, 0.0, 0.0),
            channel="rotation",
            bone_name="body",
            anim_name="attack",
        )
        leg_keys = [
            ("fl", "leg_fl_thigh", "leg_fl_shin", "leg_fl_paw", 2.7, -3.4, False),
            ("fr", "leg_fr_thigh", "leg_fr_shin", "leg_fr_paw", -2.7, -3.4, False),
            ("bl", "leg_bl_thigh", "leg_bl_shin", "leg_bl_paw", 2.7, 4.7, True),
            ("br", "leg_br_thigh", "leg_br_shin", "leg_br_paw", -2.7, 4.7, True),
        ]
        leg_buf: Dict[str, List[Dict[str, Any]]] = {
            b: [] for _, th, sh, pw, _, _, _ in leg_keys for b in (th, sh, pw)
        }
        for s_i, (bp_kf, br_kf) in enumerate(zip(body_pos, body_rot)):
            t_s = float(bp_kf["time"])
            u = t_s / atk_dur
            bp_v = anim_engine._kf_vec3(bp_kf)
            br_v = anim_engine._kf_vec3(br_kf)
            b_dy, b_dz = float(bp_v[1]), float(bp_v[2])
            airborne = max(0.0, min(1.0, (b_dy - 0.8) / 4.8))

            for tag, th, sh, pw, cx, cz, is_hind in leg_keys:
                # 3-bone analytical IK keeps paws planted during coil/landing (min_y >= -0.25)
                hip_pt = (cx, 5.75 + b_dy, cz)
                if airborne > 0.08:
                    foot_pt = (cx, 1.0 + 2.8 * airborne, cz + (2.0 * airborne if is_hind else -2.2 * airborne))
                    paw_ang = 18.0 * airborne if is_hind else -16.0 * airborne
                else:
                    foot_pt = (cx, 0.0, cz + ((0.5 if is_hind else -0.3) if u < 0.35 else 0.0))
                    paw_ang = 0.0
                h_d, k_d, _a_d = anim_engine.solve_three_bone_ik(
                    hip_pt,
                    foot_pt,
                    upper_len=2.55,
                    mid_len=2.45,
                    lower_len=1.25,
                    bend_sign=-1.0 if is_hind else 1.0,
                    paw_pitch_deg=paw_ang,
                )
                clamped_h = max(-34.0, min(34.0, h_d * 0.45))
                clamped_k = max(-28.0, min(28.0, k_d * 0.40))
                clamped_a = max(-22.0, min(22.0, -(clamped_h + clamped_k) * 0.65 + paw_ang * 0.4))
                disp = anim_engine._compute_pelvis_point_displacement(
                    bones["body"]["origin"],
                    bp_v,
                    br_v,
                    (cx, 0.0, cz),
                )
                safe_lift = max(0.0, -float(disp[1]) + abs(clamped_h) * 0.03 + 0.38)
                leg_buf[th].append(anim_engine.make_keyframe("rotation", t_s, (clamped_h, 0.0, 0.0), "catmullrom", f"kit:atk:{th}:r:{s_i}"))
                leg_buf[th].append(anim_engine.make_keyframe("position", t_s, (0.0, safe_lift, 0.0), "catmullrom", f"kit:atk:{th}:p:{s_i}"))
                leg_buf[sh].append(anim_engine.make_keyframe("rotation", t_s, (clamped_k, 0.0, 0.0), "catmullrom", f"kit:atk:{sh}:r:{s_i}"))
                leg_buf[pw].append(anim_engine.make_keyframe("rotation", t_s, (clamped_a, 0.0, 0.0), "catmullrom", f"kit:atk:{pw}:r:{s_i}"))

        pounce_tracks["body"] = body_pos + body_rot
        pounce_tracks.update(leg_buf)
        pounce_tracks["vfx_foxfire_orbit"] = [
            anim_engine.make_keyframe("rotation", 0.0, (0.0, 0.0, 0.0), "linear", "kit:atk:orb:r0"),
            anim_engine.make_keyframe("rotation", 0.45, (0.0, 90.0, 0.0), "catmullrom", "kit:atk:orb:r1"),
            anim_engine.make_keyframe("rotation", 1.05, (0.0, 540.0, 0.0), "catmullrom", "kit:atk:orb:r2"),
            anim_engine.make_keyframe("rotation", 1.8, (0.0, 720.0, 0.0), "linear", "kit:atk:orb:r3"),
            anim_engine.make_keyframe("scale", 0.0, (0.95, 0.95, 0.95), "catmullrom", "kit:atk:orb:s0"),
            anim_engine.make_keyframe("scale", 0.45, (1.05, 1.05, 1.05), "catmullrom", "kit:atk:orb:s1"),
            anim_engine.make_keyframe("scale", 0.85, (1.32, 1.32, 1.32), "catmullrom", "kit:atk:orb:s2"),
            anim_engine.make_keyframe("scale", 1.40, (1.05, 1.05, 1.05), "catmullrom", "kit:atk:orb:s3"),
            anim_engine.make_keyframe("scale", 1.8, (0.95, 0.95, 0.95), "catmullrom", "kit:atk:orb:s4"),
        ]
        _patch_anim_clip(bb_out, bones, "attack", pounce_tracks)

    elif asset_id == "infernal_elder_dragon":
        _hide_vfx_in_clips(bb_out, bones, ("vfx_fire_core", "vfx_fire_mid", "vfx_fire_tip"))
        # Staggered forward fire-breath jet (no backward 180-deg spin) + jaw roar + sweeping S-wave neck
        atk_dur = 2.0
        jaw_kfs = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.22,
            strike_frac=0.14,
            hitstop_frac=0.24,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(-4.0, 0.0, 0.0),
            strike_rot=(42.0, 0.0, 0.0),
            overshoot_deg=5.0,
            settle_rot=(0.0, 0.0, 0.0),
            bone_name="jaw",
            anim_name="attack",
        )
        fire_tracks: Dict[str, List[Dict[str, Any]]] = {"jaw": jaw_kfs}
        for idx, (vname, t_on, t_pk, t_off) in enumerate((
            ("vfx_fire_core", 0.42, 0.72, 1.48),
            ("vfx_fire_mid", 0.52, 0.84, 1.58),
            ("vfx_fire_tip", 0.62, 0.96, 1.68),
        )):
            sc = anim_engine.generate_vfx_pulse_keyframes(
                t_on=t_on, t_peak=t_pk, t_off=t_off, peak_scale=1.24, duration=atk_dur, bone_name=vname, anim_name="attack"
            )
            shimmer = anim_engine.generate_traveling_wave_chain(
                [vname],
                duration=atk_dur,
                freq_cycles=2.0,
                base_amp_deg=5.0,
                tip_amp_deg=5.0,
                phase_lag_deg=36.0,
                axis="z",
                secondary_axis="x",
                secondary_scale=0.35,
                samples=9,
                initial_phase_deg=-idx * 42.0,
                anim_name="attack",
            )[vname]
            fire_tracks[vname] = sc + shimmer
        _patch_anim_clip(bb_out, bones, "attack", fire_tracks, duration=atk_dur)

    elif asset_id == "abyssal_sovereign_boss":
        _hide_vfx_in_clips(bb_out, bones, ("vfx_slash_arc",))
        # Grounded biped idle stance keeps sabatons planted (idle_foot_lift <= 0.12)
        idle_legs: Dict[str, List[Dict[str, Any]]] = {}
        for side in ("l", "r"):
            th = f"leg_{side}_thigh"
            sh = f"leg_{side}_shin"
            idle_legs[th] = anim_engine.generate_traveling_wave_chain(
                [th], duration=2.0, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                samples=9, initial_phase_deg=-40.0, anim_name="idle",
            )[th]
            idle_legs[sh] = anim_engine.generate_traveling_wave_chain(
                [sh], duration=2.0, freq_cycles=1.0, base_amp_deg=0.4, tip_amp_deg=0.4,
                phase_lag_deg=40.0, axis="x", secondary_axis=None, secondary_scale=0.0,
                samples=9, initial_phase_deg=-80.0, anim_name="idle",
            )[sh]
        _patch_anim_clip(bb_out, bones, "idle", idle_legs)

        # Attack clip: biped crouch IK + greatsword cleave + sweeping vfx_slash_arc
        atk_dur = 1.8
        crouch_curve = [
            (0.0, 0.0, 0.0),
            (0.38, -1.2, 0.6),
            (0.56, -0.4, 0.2),
            (0.84, 0.5, -1.0),
            (1.18, 0.2, -0.4),
            (1.8, 0.0, 0.0),
        ]
        biped_ik = anim_engine.generate_biped_stance_ik_tracks(
            pelvis_y_curve=crouch_curve,
            leg_chains={
                "left": {"thigh": "leg_l_thigh", "shin": "leg_l_shin", "hip_pos": (4.3, 17.4, 0.0), "upper_len": 9.2, "lower_len": 9.4},
                "right": {"thigh": "leg_r_thigh", "shin": "leg_r_shin", "hip_pos": (-4.3, 17.4, 0.0), "upper_len": 9.2, "lower_len": 9.4},
            },
            hip_height=17.4,
            upper_len=9.2,
            lower_len=9.4,
            duration=atk_dur,
            ground_y=0.0,
            anim_name="attack",
        )
        # Keep IK angles gently scaled around rest warrior stance so sabatons stay strictly >= -0.25
        scaled_ik: Dict[str, List[Dict[str, Any]]] = {}
        for bname, kfs in biped_ik.items():
            out_k: List[Dict[str, Any]] = []
            for idx, kf in enumerate(kfs):
                v = anim_engine._kf_vec3(kf)
                s_x = max(-14.0, min(14.0, float(v[0]) * 0.28))
                out_k.append(anim_engine.make_keyframe("rotation", float(kf["time"]), (s_x, 0.0, 0.0), "catmullrom", f"sov:ik:{bname}:{idx}"))
                if bname.endswith("_thigh"):
                    out_k.append(anim_engine.make_keyframe("position", float(kf["time"]), (0.0, max(0.0, abs(s_x) * 0.06), 0.0), "catmullrom", f"sov:ikp:{bname}:{idx}"))
            scaled_ik[bname] = out_k
        slash_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.50, t_peak=0.76, t_off=1.22, peak_scale=1.18, duration=atk_dur, bone_name="vfx_slash_arc", anim_name="attack"
        )
        slash_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.14, hitstop_frac=0.14,
            start_rot=(0.0, -28.0, -20.0), windup_rot=(0.0, -34.0, -26.0),
            strike_rot=(0.0, 32.0, 22.0), overshoot_deg=8.0, settle_rot=(0.0, 28.0, 18.0),
            bone_name="vfx_slash_arc", anim_name="attack",
        )
        scaled_ik["vfx_slash_arc"] = slash_sc + slash_rot
        _patch_anim_clip(bb_out, bones, "attack", scaled_ik)

    elif asset_id == "runebound_war_stag_mount":
        # 4-beat cervid IK gallop in walk clip
        stag_legs = {
            "front_left": {"thigh": "fl_thigh", "shin": "fl_shin", "paw": "fl_hoof", "hip_pos": (3.9, 15.8, -8.2), "upper_len": 7.6, "lower_len": 9.2},
            "front_right": {"thigh": "fr_thigh", "shin": "fr_shin", "paw": "fr_hoof", "hip_pos": (-3.9, 15.8, -8.2), "upper_len": 7.6, "lower_len": 9.2},
            "back_left": {"thigh": "bl_thigh", "shin": "bl_shin", "paw": "bl_hoof", "hip_pos": (3.9, 15.8, 8.8), "upper_len": 7.6, "lower_len": 9.2},
            "back_right": {"thigh": "br_thigh", "shin": "br_shin", "paw": "br_hoof", "hip_pos": (-3.9, 15.8, 8.8), "upper_len": 7.6, "lower_len": 9.2},
        }
        gallop_tr = anim_engine.generate_quadruped_gait_tracks(
            stag_legs,
            duration=1.2,
            stride_len=4.2,
            lift_height=3.0,
            gait="gallop",
            samples=13,
            pelvis_bone="body",
            ground_y=0.0,
            anim_name="walk",
        )
        _patch_anim_clip(bb_out, bones, "walk", gallop_tr)

    elif asset_id == "soul_reaper_wraith":
        _hide_vfx_in_clips(bb_out, bones, ("vfx_reap_ring",))
        atk_dur = 1.8
        ring_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.38, t_peak=0.68, t_off=1.42, peak_scale=1.18, duration=atk_dur, bone_name="vfx_reap_ring", anim_name="attack"
        )
        ring_rot = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.24, strike_frac=0.22, hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, -35.0, 0.0),
            strike_rot=(0.0, 390.0, 0.0), overshoot_deg=16.0, settle_rot=(0.0, 360.0, 0.0),
            bone_name="vfx_reap_ring", anim_name="attack",
        )
        _patch_anim_clip(bb_out, bones, "attack", {"vfx_reap_ring": ring_sc + ring_rot})

    elif asset_id == "abyssal_lanternfish_fishing":
        # 4-segment S-curve swimming spine + bobbing 3-bone angler lure
        for cname, dur, base_a, tip_a, freq in (
            ("idle", 2.0, 7.0, 26.0, 1.0),
            ("walk", 1.2, 10.0, 32.0, 2.0),
        ):
            swim = anim_engine.generate_traveling_wave_chain(
                ["body", "tail_mid", "tail_fin", "fin_tip"],
                duration=dur,
                freq_cycles=freq,
                base_amp_deg=base_a,
                tip_amp_deg=tip_a,
                phase_lag_deg=44.0,
                axis="y",
                secondary_axis="z",
                secondary_scale=0.18,
                samples=13,
                initial_phase_deg=0.0,
                anim_name=cname,
            )
            lure = anim_engine.generate_traveling_wave_chain(
                ["lure_base", "lure_tip", "lure_bulb"],
                duration=dur,
                freq_cycles=freq,
                base_amp_deg=8.0,
                tip_amp_deg=20.0,
                phase_lag_deg=42.0,
                axis="x",
                secondary_axis="z",
                secondary_scale=0.25,
                samples=13,
                initial_phase_deg=-44.0,
                anim_name=cname,
            )
            _patch_anim_clip(bb_out, bones, cname, anim_engine.merge_bone_tracks(swim, lure))

        jaw_chomp = anim_engine.generate_combat_arc_keyframes(
            duration=1.8, anticipation_frac=0.24, strike_frac=0.14, hitstop_frac=0.12,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(36.0, 0.0, 0.0),
            strike_rot=(-8.0, 0.0, 0.0), overshoot_deg=6.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="jaw", anim_name="attack",
        )
        _patch_anim_clip(bb_out, bones, "attack", {"jaw": jaw_chomp})

    elif asset_id == "valkyrie_seraph_wings":
        # Graceful asymmetric seraph feather-fold wave (prevents outer pinion over-curling)
        for cname, dur, amp in (("idle", 2.0, 16.0), ("walk", 1.2, 24.0)):
            w_tr = anim_engine.generate_wing_flap_chain(
                {
                    "left": ["left_wing_root", "left_wing_mid", "left_wing_outer"],
                    "right": ["right_wing_root", "right_wing_mid", "right_wing_outer"],
                },
                duration=dur,
                flap_amp_deg=amp,
                fold_lag_deg=44.0,
                sweep_amp_deg=12.0,
                samples=13,
                anim_name=cname,
            )
            _patch_anim_clip(bb_out, bones, cname, w_tr)

        atk_dur = 1.8
        atk_w: Dict[str, List[Dict[str, Any]]] = {}
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            chain = [f"{side}_wing_root", f"{side}_wing_mid", f"{side}_wing_outer"]
            lead = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur,
                anticipation_frac=0.26,
                strike_frac=0.14,
                hitstop_frac=0.14,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(8.0, -18.0 * sgn, -20.0 * sgn),
                strike_rot=(-8.0, 22.0 * sgn, 26.0 * sgn),
                overshoot_deg=6.0,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=chain[0],
                anim_name="attack",
            )
            sp = anim_engine.simulate_damped_spring_chain(
                lead, chain[1:], duration=atk_dur, stiffness=44.0, damping=7.4, gain=0.68, anim_name="attack"
            )
            atk_w[chain[0]] = lead
            atk_w.update(sp)
        _patch_anim_clip(bb_out, bones, "attack", atk_w, duration=atk_dur)

    elif asset_id == "crystal_colossus_boss":
        vfx_names = [b for b in bones if b.lower().startswith("vfx_")]
        if vfx_names:
            _hide_vfx_in_clips(bb_out, bones, vfx_names)

    return bb_out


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

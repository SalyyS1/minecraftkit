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
import struct
import sys
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import zlib

import numpy as np
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_anim_engine as anim_engine
import omni_archetypes_v6 as archetypes_v6
import omni_bb_renderer as bb_renderer
import omni_corpus
import omni_pixelpack as pp
import omni_weapon_polish as weapon_polish


NAMESPACE = "mypack"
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
    "dark_steel": ("#363E50", True, False, "metal_dark", "borderless", "metal_brushed"),
    "abyssal_plate": ("#2E374D", True, False, "metal_dark", "borderless", "metal_brushed"),
    "steel": ("#7A8BA3", True, False, "metal_bright", "borderless", "metal_brushed"),
    "iron": ("#596373", True, False, "metal_dark", "borderless", "metal_brushed"),
    "gold": ("#EAB238", True, False, "metal_bright", "borderless", "metal_brushed"),
    "royal_gold": ("#F5C242", True, False, "metal_bright", "borderless", "metal_brushed"),
    "brass": ("#C8943F", True, False, "metal_bright", "bevel", "metal_brushed"),
    "bronze_dark": ("#6E4822", True, False, "metal_dark", "borderless", "metal_brushed"),
    "stag_silver": ("#A6B3C9", True, False, "metal_bright", "borderless", "metal_brushed"),
    "mithril_silver": ("#C8D4E6", True, False, "metal_bright", "borderless", "metal_brushed"),
    "lacquer_black": ("#1E202B", True, False, "metal_dark", "borderless", "metal_brushed"),
    # Stone, mineral, obsidian, horn & bone
    "obsidian": ("#261E36", False, False, "metal_dark", "borderless", "stone_chisel"),
    "basalt": ("#464B59", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "basalt_carved": ("#3E4454", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "stone": ("#737885", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "soil": ("#573E2C", False, False, "stone_mineral", "masonry", "stone_chisel"),
    "horn_dark": ("#22283E", False, False, "stone_mineral", "borderless", "stone_chisel"),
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
STUDIO_MATERIAL_DEFS.update(archetypes_v6.V61_MATERIAL_DEFS)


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
        "infernal_elder_dragon", "bosses", "Infernal Elder Dragon", "imperial_wingbeat_fire_breath_roar",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
    ),
    "crystal_colossus_boss": AssetSpec(
        "crystal_colossus_boss", "bosses", "Crystal Colossus Boss", "seismic_smash",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "soul_reaper_wraith": AssetSpec(
        "soul_reaper_wraith", "bosses", "Soul Reaper Wraith", "whirlwind_reap",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=16.0,
    ),
    "celestial_serpent_dragon": AssetSpec(
        "celestial_serpent_dragon", "bosses", "Celestial Serpent Dragon", "celestial_coil_breath",
        has_bbmodel=True, has_mc_json=False, default_yaw=44.0, default_pitch=16.0,
    ),
    "crimson_phoenix_boss": AssetSpec(
        "crimson_phoenix_boss", "bosses", "Crimson Phoenix Boss", "solar_nova_soaring_wingbeat",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=12.0,
    ),
    "shogun_samurai_boss": AssetSpec(
        "shogun_samurai_boss", "bosses", "Shogun Samurai Boss", "front_three_quarter_iaido_dash_diagonal_x_cleave",
        has_bbmodel=True, has_mc_json=False, default_yaw=30.0, default_pitch=10.0,
    ),
    "abyssal_arachnid_queen": AssetSpec(
        "abyssal_arachnid_queen", "bosses", "Abyssal Arachnid Queen", "venom_pounce",
        has_bbmodel=True, has_mc_json=False, default_yaw=38.0, default_pitch=22.0,
    ),
    "clockwork_titan_boss": AssetSpec(
        "clockwork_titan_boss", "bosses", "Clockwork Titan Boss", "piston_overdrive",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
    ),
    "kitsune_miko_guardian_hybrid": AssetSpec(
        "kitsune_miko_guardian_hybrid", "bosses", "Kitsune Miko Guardian Hybrid", "spirit_naginata_slash",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=14.0,
    ),
    "oni_shogun_overlord_hybrid": AssetSpec(
        "oni_shogun_overlord_hybrid", "bosses", "Oni Shogun Overlord Hybrid", "dual_odachi_cross_slash",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
    ),
    "astral_archmage_sanctum_hybrid": AssetSpec(
        "astral_archmage_sanctum_hybrid", "bosses", "Astral Archmage Sanctum Hybrid", "arcane_sigil_cast",
        has_bbmodel=True, has_mc_json=False, default_yaw=30.0, default_pitch=14.0,
    ),
    "obsidian_frost_predator_dragon": AssetSpec(
        "obsidian_frost_predator_dragon", "bosses", "Obsidian Frost Predator Dragon", "frost_breath",
        has_bbmodel=True, has_mc_json=False, default_yaw=42.0, default_pitch=18.0,
    ),
    "tempest_blade_samurai_cinematic": AssetSpec(
        "tempest_blade_samurai_cinematic", "bosses", "Tempest Blade Samurai Cinematic", "tempest_slash",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=15.0,
    ),
    "sakura_shrine_maiden_anime": AssetSpec(
        "sakura_shrine_maiden_anime", "bosses", "Sakura Shrine Maiden Anime", "sakura_fan_cast",
        has_bbmodel=True, has_mc_json=False, default_yaw=30.0, default_pitch=14.0,
    ),
    "leviathan_sea_serpent_boss": AssetSpec(
        "leviathan_sea_serpent_boss", "bosses", "Leviathan Sea Serpent Boss", "abyssal_maelstrom_surge",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "valkyrie_celestial_paladin_boss": AssetSpec(
        "valkyrie_celestial_paladin_boss", "bosses", "Valkyrie Celestial Paladin Boss", "soaring_celestial_lance_dive_and_wing_flare",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=10.0,
    ),
    "celestial_nine_tailed_empress_boss": AssetSpec(
        "celestial_nine_tailed_empress_boss", "bosses", "Celestial Nine-Tailed Empress Boss", "orbital_spirit_fan_bloom_nine_tails_unfurl",
        has_bbmodel=True, has_mc_json=False, default_yaw=26.0, default_pitch=10.0,
    ),
    "frostbound_wendigo_behemoth_boss": AssetSpec(
        "frostbound_wendigo_behemoth_boss", "bosses", "Frostbound Wendigo Behemoth Boss", "rear_up_blizzard_roar_and_claw_swipe",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
    ),
    "celestial_blade_dancer_heroine": AssetSpec(
        "celestial_blade_dancer_heroine", "bosses", "Celestial Blade Dancer Heroine", "spinning_crescent_blade_waltz_butterfly_flutter",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=10.0,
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
    "solaris_sunblade_katana_relic": AssetSpec(
        "solaris_sunblade_katana_relic", "weapons", "Solaris Sunblade Katana Relic", "solar_draw",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=32.0, default_pitch=14.0,
    ),
    "astrum_chronos_scythe_3d": AssetSpec(
        "astrum_chronos_scythe_3d", "weapons", "Astrum Chronos Scythe 3D", "chronos_astrolabe_reap",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=28.0, default_pitch=10.0,
    ),
    "astral_butterfly_blade_3d": AssetSpec(
        "astral_butterfly_blade_3d", "weapons", "Astral Butterfly Blade 3D", "starlight_butterfly_cleave",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=26.0, default_pitch=10.0,
    ),
    "seraphic_valkyrie_spear_halberd_3d": AssetSpec(
        "seraphic_valkyrie_spear_halberd_3d", "weapons", "Seraphic Valkyrie Spear Halberd 3D", "valkyrie_radiant_diagonal_cleave",
        has_bbmodel=True, has_mc_json=True, has_anim_texture=True, default_yaw=24.0, default_pitch=10.0,
    ),
    "exotic_warrior_solar_greatsword_3d": AssetSpec(
        "exotic_warrior_solar_greatsword_3d", "weapons", "Exotic Warrior Solar Greatsword 3D", "solar_skill_surge",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=24.0, default_pitch=14.0,
    ),
    "exotic_mage_astral_staff_3d": AssetSpec(
        "exotic_mage_astral_staff_3d", "weapons", "Exotic Mage Astral Staff 3D", "skill_astral_surge",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=26.0, default_pitch=14.0,
    ),
    "exotic_ranger_wind_longbow_3d": AssetSpec(
        "exotic_ranger_wind_longbow_3d", "weapons", "Exotic Ranger Wind Longbow 3D", "skill_gale_shot",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=24.0, default_pitch=14.0,
    ),
    "exotic_rogue_nightblade_daggers_3d": AssetSpec(
        "exotic_rogue_nightblade_daggers_3d", "weapons", "Exotic Rogue Nightblade Daggers 3D", "attack",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=18.0, default_pitch=12.0,
    ),
    "exotic_druid_heartwood_totem_3d": AssetSpec(
        "exotic_druid_heartwood_totem_3d", "weapons", "Exotic Druid Heartwood Totem 3D", "attack",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=24.0, default_pitch=12.0,
    ),
    "exotic_mystic_rift_focus_3d": AssetSpec(
        "exotic_mystic_rift_focus_3d", "weapons", "Exotic Mystic Rift Focus 3D", "attack",
        has_bbmodel=True, has_mc_json=False, has_anim_texture=False, default_yaw=24.0, default_pitch=14.0,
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
    "celestial_runestone_portal": AssetSpec(
        "celestial_runestone_portal", "furniture_crops_fishing", "Celestial Runestone Portal", "portal_surge",
        has_bbmodel=True, has_mc_json=True, default_yaw=28.0, default_pitch=14.0,
    ),
    "starlight_berry_crop": AssetSpec(
        "starlight_berry_crop", "furniture_crops_fishing", "Starlight Berry Crop", "growth_cycle",
        has_bbmodel=True, has_mc_json=True, is_multi_stage=True, default_yaw=35.0, default_pitch=20.0,
    ),
    "lunar_lotus_crop": AssetSpec(
        "lunar_lotus_crop", "furniture_crops_fishing", "Lunar Lotus Crop", "growth_cycle",
        has_bbmodel=True, has_mc_json=True, is_multi_stage=True, default_yaw=36.0, default_pitch=22.0,
    ),
    "abyssal_lanternfish_fishing": AssetSpec(
        "abyssal_lanternfish_fishing", "furniture_crops_fishing", "Abyssal Lanternfish & Rod", "swim_bite",
        has_bbmodel=True, has_mc_json=True, default_yaw=46.0, default_pitch=16.0,
    ),
    "coral_leviathan_fishing_trophy": AssetSpec(
        "coral_leviathan_fishing_trophy", "furniture_crops_fishing", "Coral Leviathan Fishing Trophy", "bioluminescent_coral_veil_surge",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=15.0,
    ),
    "astral_chronos_loot_crate": AssetSpec(
        "astral_chronos_loot_crate", "furniture_crops_fishing", "Astral Chronos Loot Crate", "astral_key_unlock_spring_relic_reveal",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=18.0,
    ),
    "scourge_siege_catapult_prop": AssetSpec(
        "scourge_siege_catapult_prop", "furniture_crops_fishing", "Scourge Siege Catapult Prop", "fire_boulder",
        has_bbmodel=True, has_mc_json=False, default_yaw=38.0, default_pitch=18.0,
    ),
    # Family 4: Pets, Mounts & Wearable 3D Cosmetics
    "nine_tail_kitsune_pet": AssetSpec(
        "nine_tail_kitsune_pet", "pets_mounts_cosmetics", "Nine-Tail Kitsune Pet", "foxfire_pounce_nine_tail_bloom",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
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
    "aqua_slime_spirit_pet": AssetSpec(
        "aqua_slime_spirit_pet", "pets_mounts_cosmetics", "Aqua Slime Spirit Pet", "slime_bounce",
        has_bbmodel=True, has_mc_json=False, default_yaw=26.0, default_pitch=16.0,
    ),
    "starlight_fairy_companion_hybrid": AssetSpec(
        "starlight_fairy_companion_hybrid", "pets_mounts_cosmetics", "Starlight Fairy Companion Hybrid", "starburst_flutter",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=15.0,
    ),
    "plushie_snow_fox_chibi": AssetSpec(
        "plushie_snow_fox_chibi", "pets_mounts_cosmetics", "Plushie Snow Fox Chibi", "elastic_hop",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=16.0,
    ),
    "plushie_moon_bunny_chibi": AssetSpec(
        "plushie_moon_bunny_chibi", "pets_mounts_cosmetics", "Plushie Moon Bunny Chibi", "ear_bounce",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=16.0,
    ),
    "breezy_meadow_lantern_fox_vanilla": AssetSpec(
        "breezy_meadow_lantern_fox_vanilla", "pets_mounts_cosmetics", "Breezy Meadow Lantern Fox Vanilla", "lantern_pounce",
        has_bbmodel=True, has_mc_json=False, default_yaw=36.0, default_pitch=16.0,
    ),
    "seraphim_archangel_wings_ornate": AssetSpec(
        "seraphim_archangel_wings_ornate", "pets_mounts_cosmetics", "Seraphim Archangel Wings Ornate", "radiant_flap",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=14.0,
    ),
    "spirit_blossom_tanuki_pet": AssetSpec(
        "spirit_blossom_tanuki_pet", "pets_mounts_cosmetics", "Spirit Blossom Tanuki Pet", "leaf_umbrella_glide_hop",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "dwarven_runeforge_golem_mount": AssetSpec(
        "dwarven_runeforge_golem_mount", "pets_mounts_cosmetics", "Dwarven Runeforge Golem Mount", "runeforge_piston_overdrive",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=15.0,
    ),
    "stormwing_griffin_mount": AssetSpec(
        "stormwing_griffin_mount", "pets_mounts_cosmetics", "Stormwing Griffin Mount", "diving_talon_swoop_wing_gust_roar",
        has_bbmodel=True, has_mc_json=False, default_yaw=36.0, default_pitch=15.0,
    ),
    "celestial_cloud_koi_mount": AssetSpec(
        "celestial_cloud_koi_mount", "pets_mounts_cosmetics", "Celestial Cloud Koi Mount", "celestial_sky_koi_sinusoidal_surge",
        has_bbmodel=True, has_mc_json=False, default_yaw=38.0, default_pitch=16.0,
    ),
    "silverfang_fenrir_guardian": AssetSpec(
        "silverfang_fenrir_guardian", "pets_mounts_cosmetics", "Silverfang Fenrir Guardian", "rearing_frost_howl_bounding_lunge",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=14.0,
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
    "exotic_pregame_sanctuary_menu_pack": AssetSpec(
        "exotic_pregame_sanctuary_menu_pack", "gui_hud_fonts", "Exotic Pregame Sanctuary Menu Pack", "sanctuary_menu_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
    "exotic_cinematic_hud_dialogue_pack": AssetSpec(
        "exotic_cinematic_hud_dialogue_pack", "gui_hud_fonts", "Exotic Cinematic HUD & Dialogue Pack", "cinematic_hud_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
    "exotic_six_orders_skill_stat_pack": AssetSpec(
        "exotic_six_orders_skill_stat_pack", "gui_hud_fonts", "Exotic Six Orders Skill & Stat Pack", "six_orders_preview",
        has_bbmodel=False, has_mc_json=False, is_ui_pack=True,
    ),
    # Family 6: 3D Animated Kill Effects (ModelEngine R4.2.0 Dual-Rig)
    "celestial_constellation_ascend_kfx": AssetSpec(
        "celestial_constellation_ascend_kfx", "kill_effects", "Celestial Constellation Ascend KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=18.0,
    ),
    "frost_glacier_shatter_kfx": AssetSpec(
        "frost_glacier_shatter_kfx", "kill_effects", "Frost Glacier Shatter KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=36.0, default_pitch=18.0,
    ),
    "sakura_petal_vortex_kfx": AssetSpec(
        "sakura_petal_vortex_kfx", "kill_effects", "Sakura Petal Vortex KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=17.0,
    ),
    "abyssal_reaper_chains_kfx": AssetSpec(
        "abyssal_reaper_chains_kfx", "kill_effects", "Abyssal Reaper Chains KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=35.0, default_pitch=18.0,
    ),
    "solar_supernova_pillar_kfx": AssetSpec(
        "solar_supernova_pillar_kfx", "kill_effects", "Solar Supernova Pillar KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=36.0, default_pitch=18.0,
    ),
    "jade_dragon_spirit_kfx": AssetSpec(
        "jade_dragon_spirit_kfx", "kill_effects", "Jade Dragon Spirit KFX", "spawn",
        has_bbmodel=True, has_mc_json=False, default_yaw=38.0, default_pitch=18.0,
    ),
    "void_eclipse_singularity_kfx": AssetSpec(
        "void_eclipse_singularity_kfx", "kill_effects", "Void Eclipse Singularity Kill Effect", "eclipse_singularity_collapse",
        has_bbmodel=True, has_mc_json=False, default_yaw=30.0, default_pitch=16.0,
    ),
    "phoenix_rebirth_supernova_kfx": AssetSpec(
        "phoenix_rebirth_supernova_kfx", "kill_effects", "Phoenix Rebirth Supernova Kill Effect", "phoenix_solar_rebirth_supernova",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=16.0,
    ),
    "thunder_kirin_judgment_kfx": AssetSpec(
        "thunder_kirin_judgment_kfx", "kill_effects", "Thunder Kirin Judgment Kill Effect", "storm_judgment_lightning_kirin_ascension",
        has_bbmodel=True, has_mc_json=False, default_yaw=32.0, default_pitch=16.0,
    ),
    # Family 7: Multi-Actor 3D Animated RPG Scenes & Dioramas
    "emberforge_blacksmith_scene": AssetSpec(
        "emberforge_blacksmith_scene", "scenes_dioramas", "Emberforge Blacksmith Scene", "action_beat",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=21.0,
    ),
    "sakura_lantern_tavern_scene": AssetSpec(
        "sakura_lantern_tavern_scene", "scenes_dioramas", "Sakura Lantern Tavern Scene", "action_beat",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=19.0,
    ),
    "celestial_class_select_podium_scene": AssetSpec(
        "celestial_class_select_podium_scene", "scenes_dioramas", "Celestial Class-Select Podium Scene", "action_beat",
        has_bbmodel=True, has_mc_json=False, default_yaw=30.0, default_pitch=18.0,
    ),
    "arcane_alchemist_sanctum_scene": AssetSpec(
        "arcane_alchemist_sanctum_scene", "scenes_dioramas", "Arcane Alchemist Sanctum Scene", "action_beat",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=20.0,
    ),
    "sakura_spirit_lantern_scene": AssetSpec(
        "sakura_spirit_lantern_scene", "scenes_dioramas", "Sakura Spirit Lantern Scene", "sakura_shrine_breeze_bloom",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "ancient_waystone_obelisk_scene": AssetSpec(
        "ancient_waystone_obelisk_scene", "scenes_dioramas", "Ancient Waystone Obelisk Scene", "arcane_waystone_resonance_and_study_beam",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=16.0,
    ),
    "primordial_blue_geode_sanctuary_scene": AssetSpec(
        "primordial_blue_geode_sanctuary_scene", "scenes_dioramas", "Primordial Blue Geode Sanctuary Scene", "geode_surge",
        has_bbmodel=True, has_mc_json=False, default_yaw=34.0, default_pitch=20.0,
    ),
    "returned_veyra_infirmary_awakening_scene": AssetSpec(
        "returned_veyra_infirmary_awakening_scene", "scenes_dioramas", "Returned Veyra Infirmary Awakening Scene", "show_glowing_sleeve",
        has_bbmodel=True, has_mc_json=False, default_yaw=28.0, default_pitch=18.0,
    ),
    "ancient_class_awakening_portal_scene": AssetSpec(
        "ancient_class_awakening_portal_scene", "scenes_dioramas", "Ancient Class Awakening Portal Scene", "confirm_surge",
        has_bbmodel=True, has_mc_json=False, default_yaw=26.0, default_pitch=14.0,
    ),
}


def list_assets(family: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return catalog metadata for all 83 flagship studio assets (optionally filtered by family)."""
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

    def add_cutout_plane(
        self,
        bone_name: str,
        name: str,
        from_xyz: Sequence[float],
        to_xyz: Sequence[float],
        plane_axis: str = "z",
        profile: str = "feather_primary",
        material: str = "seraph_feather",
        origin: Optional[Sequence[float]] = None,
        rotation: Optional[Sequence[float]] = None,
        detail: str = "plain",
        flip_u: bool = False,
        flip_v: bool = False,
        emissive_tip: bool = False,
        thickness: float = 0.05,
    ) -> str:
        """Add an ultra-thin (0.04-0.06v) RGBA alpha-cutout sculpted silhouette plane."""
        ax_map = {"x": 0, "y": 1, "z": 2}
        ax_key = str(plane_axis or "z").strip().lower()
        ax_idx = ax_map.get(ax_key, 2)
        f_list = [float(from_xyz[0]), float(from_xyz[1]), float(from_xyz[2])]
        t_list = [float(to_xyz[0]), float(to_xyz[1]), float(to_xyz[2])]
        t_clamped = max(0.04, min(0.08, float(thickness)))
        mid = 0.5 * (f_list[ax_idx] + t_list[ax_idx])
        f_list[ax_idx] = round(mid - 0.5 * t_clamped, 4)
        t_list[ax_idx] = round(mid + 0.5 * t_clamped, 4)
        return self.add_cube(
            bone_name,
            name,
            f_list,
            t_list,
            origin=origin,
            rotation=rotation,
            material=material,
            detail=detail,
            inflate=0.0,
            cutout_profile=str(profile),
            cutout_axis=ax_key,
            cutout_flip_u=bool(flip_u),
            cutout_flip_v=bool(flip_v),
            cutout_emissive_tip=bool(emissive_tip),
        )

    def add_inflate_trim(
        self,
        bone_name: str,
        name: str,
        from_xyz: Sequence[float],
        to_xyz: Sequence[float],
        inflate: float = 0.24,
        material: str = "royal_gold",
        origin: Optional[Sequence[float]] = None,
        rotation: Optional[Sequence[float]] = None,
        detail: str = "armor_trim",
    ) -> str:
        """Add a concentric positive-inflate trim shell (0.15-0.45v) for real 3D relief."""
        inf = max(0.15, min(0.45, float(inflate)))
        return self.add_cube(
            bone_name,
            name,
            from_xyz,
            to_xyz,
            origin=origin,
            rotation=rotation,
            material=material,
            detail=detail,
            inflate=inf,
        )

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
            eye_y = max(1, fh // 2 - 1)
            pp.paint_expressive_eye_catchlight(
                set_px, fw, fh, eye_y, 1, max(3, fw - 3), gem_ramp, socket_col=(10, 12, 18), eye_width=2, glow_iris=True
            )
            # Subtle spectral teeth ridge along lower jaw shadow
            for lx in range(2, fw - 2, 2):
                set_px(lx, fh - 2, (216, 210, 196), glow=False)
        elif detail == "fox_face" and face_name == "north" and fw >= 5 and fh >= 4:
            # Sleek slanted almond fox eyes with clear white nose bridge, crimson eye-corner flicks, and 1px white catchlights
            eye_y = max(1, fh // 2 - 1)
            vermilion = (224, 58, 46)
            lash = (30, 20, 38)
            iris_rim = (18, 48, 86)
            g_deep = gem_ramp[max(0, len(gem_ramp) - 4)]
            # Keep center nose bridge clean snow-white so eyes never merge into ski goggles
            if fw >= 7:
                # Left eye at lx=1..2, right eye at lx=fw-3..fw-2, leaving center 3px white bridge
                # Slanted dark plum upper eyeliner sloping up toward outer corners
                set_px(0, max(0, eye_y - 1), vermilion, glow=False)
                set_px(1, max(0, eye_y - 1), lash, glow=False)
                set_px(2, eye_y, lash, glow=False)
                set_px(fw - 1, max(0, eye_y - 1), vermilion, glow=False)
                set_px(fw - 2, max(0, eye_y - 1), lash, glow=False)
                set_px(fw - 3, eye_y, lash, glow=False)
                # Almond sapphire/cyan iris + dark rim + crisp 1px white upper catchlight
                set_px(1, eye_y, (255, 255, 255), glow=False)
                set_px(fw - 2, eye_y, (255, 255, 255), glow=False)
                if eye_y + 1 < fh:
                    set_px(1, eye_y + 1, g_hi, glow=True)
                    set_px(2, eye_y + 1, g_deep, glow=True)
                    set_px(fw - 2, eye_y + 1, g_hi, glow=True)
                    set_px(fw - 3, eye_y + 1, g_deep, glow=True)
                    set_px(0, eye_y, vermilion, glow=False)
                    set_px(fw - 1, eye_y, vermilion, glow=False)
                # Subtle crimson shrine bindi dot at forehead center
                if fh >= 5:
                    set_px(fw // 2, 0, vermilion, glow=False)
            else:
                pp.paint_expressive_eye_catchlight(
                    set_px, fw, fh, eye_y, 1, max(3, fw - 2), gem_ramp, socket_col=iris_rim, eye_width=1, glow_iris=True
                )
                set_px(0, max(0, eye_y - 1), vermilion, glow=False)
                set_px(fw - 1, max(0, eye_y - 1), vermilion, glow=False)
            for lx in range(1, fw - 1):
                set_px(lx, fh - 1, ramp[min(len(ramp) - 2, 5)], glow=False)
        elif detail == "stag_face" and face_name == "north" and fw >= 4 and fh >= 4:
            eye_y = max(1, fh // 2 - 1)
            pp.paint_expressive_eye_catchlight(
                set_px, fw, fh, eye_y, 1 if fw >= 6 else 0, max(2, fw - 3 if fw >= 6 else fw - 1),
                gem_ramp, socket_col=(28, 26, 38), eye_width=2 if fw >= 6 else 1, glow_iris=True,
            )
            set_px(fw // 2, 1, g_mid, glow=True)
            if fw >= 5:
                set_px(fw // 2 - 1, 1, a_hi, glow=False)
        elif detail == "fish_face" and face_name == "north" and fw >= 4 and fh >= 4:
            set_px(1, 1, (255, 255, 255), glow=False)
            set_px(2, 1, g_hi, glow=True)
            set_px(fw - 2, 1, (255, 255, 255), glow=False)
            set_px(fw - 3, 1, g_hi, glow=True)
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
        elif detail in (
            "eastern_dragon_head",
            "phoenix_head",
            "menpo_face",
            "arachnid_face",
            "venom_abdomen",
        ):
            archetypes_v6.paint_v61_detail(
                set_px, face_name, fw, fh, detail, ramp, accent_ramp, gem_ramp
            )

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
            dx_f = abs(cube.to_xyz[0] - cube.from_xyz[0])
            dy_f = abs(cube.to_xyz[1] - cube.from_xyz[1])
            dz_f = abs(cube.to_xyz[2] - cube.from_xyz[2])
            dx = max(1, int(round(dx_f)))
            dy = max(1, int(round(dy_f)))
            dz = max(1, int(round(dz_f)))
            face_dims = {
                "north": (dx, dy),
                "south": (dx, dy),
                "east": (dz, dy),
                "west": (dz, dy),
                "up": (dx, dz),
                "down": (dx, dz),
            }
            if cube.cutout_profile:
                c_ax = cube.cutout_axis.lower()
                if c_ax == "x":
                    active_faces = ("east", "west")
                elif c_ax == "y":
                    active_faces = ("up", "down")
                else:
                    active_faces = ("north", "south")
                for fname in face_order:
                    if fname not in active_faces:
                        cube_faces[cube.uuid_str][fname] = {"uv": [0, 0, 1, 1], "texture": None}
                for f_idx, fname in enumerate(face_order):
                    if fname not in active_faces:
                        continue
                    fw, fh = face_dims[fname]
                    if str(cube.cutout_profile or "").strip().lower() == "star_glint":
                        face_jobs.append((max(6, fh), max(6, fw), idx, f_idx, cube, fname))
                    else:
                        # Preserve 1:1 texel aspect on thin cutout planes while giving small planes crisp resolution
                        face_jobs.append((max(2, fh), max(2, fw), idx, f_idx, cube, fname))
            else:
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
            except (ValueError, RuntimeError):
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
            if cube.cutout_profile:
                if str(cube.cutout_profile).strip().lower() == "star_glint":
                    glint_rgb = getattr(self, "_sparkle_glint_rgb", (255, 246, 196))
                    weapon_polish.paint_star_sparkle_card(
                        atlas,
                        emissive_atlas,
                        uv,
                        palette_rgb=glint_rgb,
                    )
                else:
                    # Mirror U on back face so asymmetric silhouettes align identically from both sides
                    back_flip = fname in ("south", "west", "down")
                    eff_flip_u = (not cube.cutout_flip_u) if back_flip else cube.cutout_flip_u
                    pp.paint_cutout_plane_mask(
                        atlas,
                        emissive_atlas,
                        uv,
                        profile=cube.cutout_profile,
                        ramp=ramp,
                        accent_ramp=accent_ramp,
                        gem_ramp=gem_ramp,
                        seed=idx * 17 + f_idx * 5,
                        force_emissive=force_em,
                        flip_u=eff_flip_u,
                        flip_v=cube.cutout_flip_v,
                        emissive_tip=cube.cutout_emissive_tip,
                    )
            else:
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
        exclude_bone_prefixes: Sequence[str] = ("hitbox", "b_", "ob_", "vfx_", "mount", "sparkle_glint_", "float_glint_"),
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
            if abs(float(cube.inflate)) > 1e-6:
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
                if fobj.get("texture") is None:
                    continue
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

    # 2-Segment Articulated Socketed Legs in Heroic Wide Warrior Stance
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = 4.3 * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        asm.add_bone(th, [cx, 17.4, 0.0], parent="root", rotation=[-5.0, 6.0 * sgn, 6.0 * sgn])
        asm.add_cube(th, f"thigh_{tag}", [cx - 2.7, 10.6, -2.8], [cx + 2.7, 16.5, 2.8], material="obsidian", detail="armor_plate")
        asm.add_cube(
            th, f"knee_guard_{tag}", [cx - 2.1, 10.9, -4.45], [cx + 2.1, 13.6, -3.5],
            origin=[cx, 12.25, -3.95], rotation=[-12.0, 0.0, 0.0], material="royal_gold",
        )
        asm.add_inflate_trim(
            th, f"knee_guard_trim_{tag}", [cx - 2.1, 10.9, -4.45], [cx + 2.1, 13.6, -3.5],
            inflate=0.22, origin=[cx, 12.25, -3.95], rotation=[-12.0, 0.0, 0.0], material="royal_gold",
        )

        # Socket shin 0.9v inside thigh with perpendicular width step (0 air gap, 0 z-fight)
        asm.add_bone(sh, [cx, 10.8, 0.0], parent=th, rotation=[8.0, 0.0, -4.0 * sgn])
        asm.add_cube(sh, f"greave_{tag}", [cx - 2.5, 3.2, -2.65], [cx + 2.5, 11.5, 2.65], material="abyssal_plate", detail="armor_plate")
        asm.add_cube(sh, f"sabaton_{tag}", [cx - 3.1, 0.0, -4.5], [cx + 3.1, 3.05, 3.3], material="dark_steel", detail="armor_plate")

    # Sculpted Armored Torso + Flared Hip Tassets + Positive Inflate Armor Trims
    asm.add_bone("body", [0, 17.4, 0], parent="root")
    asm.add_cube("body", "waist_belt", [-6.6, 17.4, -4.0], [6.6, 20.3, 4.0], material="obsidian", detail="armor_plate")
    asm.add_inflate_trim("body", "waist_belt_trim", [-6.6, 17.4, -4.0], [6.6, 20.3, 4.0], inflate=0.24, material="dark_steel")
    asm.add_cube("body", "belt_buckle", [-2.2, 17.9, -5.15], [2.2, 20.1, -4.38], material="royal_gold")
    asm.add_cube(
        "body", "left_tasset", [7.3, 13.8, -3.3], [8.6, 19.6, 3.3],
        origin=[7.3, 19.6, 0.0], rotation=[0.0, 0.0, 14.0], material="dark_steel", detail="armor_trim",
    )
    asm.add_cube(
        "body", "right_tasset", [-8.6, 13.8, -3.3], [-7.3, 19.6, 3.3],
        origin=[-7.3, 19.6, 0.0], rotation=[0.0, 0.0, -14.0], material="dark_steel", detail="armor_trim",
    )
    asm.add_cube("body", "chest_cuirass", [-8.0, 20.7, -4.9], [8.0, 33.2, 4.9], material="abyssal_plate", detail="armor_plate")
    asm.add_cube("body", "chest_trim_top", [-8.1, 33.6, -5.0], [8.1, 35.1, 5.0], material="royal_gold")
    asm.add_inflate_trim("body", "chest_trim_shell", [-8.1, 33.6, -5.0], [8.1, 35.1, 5.0], inflate=0.24, material="royal_gold")
    asm.add_cube("body", "back_spine_ridge", [-1.9, 21.6, 5.1], [1.9, 32.5, 6.0], material="royal_gold")

    # Structural Glowing Crimson Chest Emblem (socketed on body) + MEG ef_ emitter anchor
    asm.add_bone("chest_emblem", [0, 27.0, -5.2], parent="body")
    asm.add_cube("chest_emblem", "core_frame", [-3.3, 24.0, -5.55], [3.3, 30.0, -4.45], material="royal_gold")
    asm.add_inflate_trim("chest_emblem", "core_frame_trim", [-3.3, 24.0, -5.55], [3.3, 30.0, -4.45], inflate=0.20, material="royal_gold")
    asm.add_cube("chest_emblem", "core_gem", [-2.1, 25.0, -6.5], [2.1, 29.0, -5.85], material="crimson_glow", detail="magma_core")
    asm.add_bone("ef_chest_core", [0, 27.0, -6.6], parent="chest_emblem")

    # 3-Segment Socketed Royal Crimson Cape + Ragged Alpha-Cutout Shroud Hems
    asm.add_bone("cape_top", [0.0, 33.4, 5.2], parent="body", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cape_top", "cape_gold_clasp", [-6.6, 32.2, 4.4], [6.6, 33.6, 6.8], material="royal_gold")
    asm.add_cube("cape_top", "cape_upper", [-7.1, 22.4, 5.6], [7.1, 32.1, 6.7], material="shrine_vermilion")

    asm.add_bone("cape_mid", [0.0, 22.6, 6.15], parent="cape_top", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_mid", "cape_middle", [-7.6, 12.6, 5.75], [7.6, 23.2, 6.55], material="crimson_cloth")

    asm.add_bone("cape_hem", [0.0, 12.8, 6.15], parent="cape_mid", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("cape_hem", "cape_hem_bar", [-7.4, 11.4, 5.85], [7.4, 13.4, 6.45], material="velvet")
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_l", [2.0, 2.2, 6.15], [7.6, 11.2, 6.15],
        plane_axis="z", profile="tattered_shroud", material="velvet",
    )
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_c", [-2.4, 3.0, 6.28], [2.4, 11.2, 6.28],
        plane_axis="z", profile="tattered_shroud", material="crimson_cloth", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "cape_hem", "cape_tatter_r", [-7.6, 2.2, 6.15], [-2.0, 11.2, 6.15],
        plane_axis="z", profile="tattered_shroud", material="velvet", flip_u=True,
    )

    # Expressive Sculpted Visored Sovereign Helm (socketed 0.7v into collar, >= 11 head parts, deep visor relief)
    asm.add_bone("h_head", [0, 35.0, 0], parent="body")
    asm.add_cube("h_head", "helm_skull", [-4.4, 34.4, -4.4], [4.4, 43.8, 4.4], material="obsidian", detail="visor_face")
    asm.add_cube(
        "h_head", "helm_brow_visor", [-4.6, 40.4, -5.45], [4.6, 42.3, -4.55],
        origin=[0.0, 41.35, -4.55], rotation=[10.0, 0.0, 0.0], material="abyssal_plate", detail="armor_trim",
    )
    asm.add_cube(
        "h_head", "helm_chin_guard", [-3.2, 34.8, -5.25], [3.2, 37.3, -4.52],
        origin=[0.0, 36.0, -4.52], rotation=[-8.0, 0.0, 0.0], material="dark_steel",
    )
    asm.add_cube("h_head", "helm_cheek_l", [4.55, 35.6, -4.8], [5.25, 40.8, -1.6], material="abyssal_plate")
    asm.add_cube("h_head", "helm_cheek_r", [-5.25, 35.6, -4.8], [-4.55, 40.8, -1.6], material="abyssal_plate")
    asm.add_cube("h_head", "crown_band", [-4.7, 43.95, -4.7], [4.7, 45.5, 4.7], material="royal_gold")
    asm.add_inflate_trim("h_head", "crown_band_trim", [-4.7, 43.95, -4.7], [4.7, 45.5, 4.7], inflate=0.20, material="royal_gold")
    asm.add_cube(
        "h_head", "crown_spire_mid", [-1.1, 46.0, -4.7], [1.1, 49.8, -3.1],
        origin=[0.0, 46.0, -3.9], rotation=[-12.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cutout_plane(
        "h_head", "crown_crest_l", [1.6, 45.8, -4.3], [5.4, 51.8, -4.3],
        plane_axis="z", profile="kabuto_crescent", material="royal_gold",
    )
    asm.add_cutout_plane(
        "h_head", "crown_crest_r", [-5.4, 45.8, -4.3], [-1.6, 51.8, -4.3],
        plane_axis="z", profile="kabuto_crescent", material="royal_gold", flip_u=True,
    )
    # Angled Curved Obsidian Crown Horns
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        bx0, bx1 = (5.65, 9.0) if sgn > 0 else (-9.0, -5.65)
        asm.add_cube(
            "h_head", f"horn_{tag}_base", [bx0, 41.6, -1.4], [bx1, 43.9, 1.4],
            origin=[5.65 * sgn, 42.75, 0.0], rotation=[0.0, -10.0 * sgn, 20.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )
        tx0, tx1 = (8.3, 10.4) if sgn > 0 else (-10.4, -8.3)
        asm.add_cube(
            "h_head", f"horn_{tag}_tip", [tx0, 45.3, -1.0], [tx1, 51.2, 1.2],
            origin=[9.35 * sgn, 45.3, 0.1], rotation=[-14.0, 0.0, -14.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    # 3-Segment Socketed Left Arm (upper -> forearm -> hand) with Inflated Pauldrons
    asm.add_bone("arm_l_upper", [8.6, 31.8, 0.0], parent="body", rotation=[6.0, 0.0, 10.0])
    asm.add_cube(
        "arm_l_upper", "l_pauldron_main", [7.2, 30.8, -4.5], [14.8, 35.8, 4.5],
        origin=[8.6, 33.3, 0.0], rotation=[0.0, 0.0, -14.0], material="obsidian", detail="armor_plate",
    )
    asm.add_cube(
        "arm_l_upper", "l_pauldron_crest", [10.4, 36.2, -3.2], [14.2, 38.0, 3.2],
        origin=[8.6, 33.3, 0.0], rotation=[0.0, 0.0, -14.0], material="royal_gold",
    )
    asm.add_inflate_trim(
        "arm_l_upper", "l_pauldron_crest_trim", [10.4, 36.2, -3.2], [14.2, 38.0, 3.2],
        inflate=0.22, origin=[8.6, 33.3, 0.0], rotation=[0.0, 0.0, -14.0], material="royal_gold",
    )
    asm.add_cube("arm_l_upper", "l_upper_arm", [8.8, 22.8, -2.5], [13.2, 29.6, 2.5], material="dark_steel", detail="armor_plate")

    asm.add_bone("arm_l_forearm", [11.0, 23.0, 0.0], parent="arm_l_upper", rotation=[18.0, 6.0, -8.0])
    asm.add_cube("arm_l_forearm", "l_gauntlet", [8.6, 16.0, -2.8], [13.4, 23.7, 2.8], material="abyssal_plate", detail="armor_trim")
    asm.add_inflate_trim("arm_l_forearm", "l_gauntlet_trim", [8.6, 16.0, -2.8], [13.4, 23.7, 2.8], inflate=0.22, material="royal_gold")

    asm.add_bone("arm_l_hand", [11.0, 16.2, 0.0], parent="arm_l_forearm", rotation=[8.0, 0.0, -4.0])
    asm.add_cube("arm_l_hand", "l_fist", [8.9, 13.4, -2.4], [13.1, 16.9, 2.4], material="obsidian", detail="armor_plate")
    asm.add_cube("arm_l_hand", "l_knuckle_glow", [9.4, 14.0, -3.2], [12.6, 16.0, -2.52], material="crimson_glow")

    # Right Arm + Socketed Forearm + Greatsword with Razor Cutout Blade Edges
    asm.add_bone("arm_r_upper", [-8.6, 31.8, 0.0], parent="body", rotation=[10.0, 0.0, -10.0])
    asm.add_cube(
        "arm_r_upper", "r_pauldron_main", [-14.8, 30.8, -4.5], [-7.2, 35.8, 4.5],
        origin=[-8.6, 33.3, 0.0], rotation=[0.0, 0.0, 14.0], material="obsidian", detail="armor_plate",
    )
    asm.add_cube(
        "arm_r_upper", "r_pauldron_crest", [-14.2, 36.2, -3.2], [-10.4, 38.0, 3.2],
        origin=[-8.6, 33.3, 0.0], rotation=[0.0, 0.0, 14.0], material="royal_gold",
    )
    asm.add_inflate_trim(
        "arm_r_upper", "r_pauldron_crest_trim", [-14.2, 36.2, -3.2], [-10.4, 38.0, 3.2],
        inflate=0.22, origin=[-8.6, 33.3, 0.0], rotation=[0.0, 0.0, 14.0], material="royal_gold",
    )
    asm.add_cube("arm_r_upper", "r_upper_arm", [-13.2, 22.8, -2.5], [-8.8, 29.6, 2.5], material="dark_steel", detail="armor_plate")

    asm.add_bone("arm_r_forearm", [-11.0, 23.0, 0.0], parent="arm_r_upper", rotation=[22.0, -6.0, 8.0])
    asm.add_cube("arm_r_forearm", "r_gauntlet", [-13.4, 15.2, -2.8], [-8.6, 23.7, 2.8], material="abyssal_plate", detail="armor_trim")
    asm.add_inflate_trim("arm_r_forearm", "r_gauntlet_trim", [-13.4, 15.2, -2.8], [-8.6, 23.7, 2.8], inflate=0.22, material="royal_gold")

    asm.add_bone("weapon_socket", [-11.0, 17.5, -2.4], parent="arm_r_forearm", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("weapon_socket", "sw_pommel", [-12.2, 16.3, 3.4], [-9.8, 18.7, 5.8], material="royal_gold")
    asm.add_cube("weapon_socket", "sw_grip", [-11.8, 16.7, -8.5], [-10.2, 18.3, -1.8], material="leather", detail="grip_wrap")
    asm.add_cube("weapon_socket", "sw_guard", [-15.5, 15.8, -11.0], [-6.5, 19.2, -8.6], material="royal_gold", detail="armor_trim")
    asm.add_cube("weapon_socket", "sw_guard_gem", [-11.9, 19.3, -10.6], [-10.1, 20.4, -9.0], material="crimson_glow")
    asm.add_cube("weapon_socket", "sw_blade_base", [-12.9, 16.7, -24.0], [-9.1, 18.3, -11.1], material="mithril_silver", detail="blade_rune")
    asm.add_cube("weapon_socket", "sw_blade_mid", [-12.5, 16.9, -36.5], [-9.5, 18.1, -24.1], material="steel", detail="blade_rune")
    asm.add_cube("weapon_socket", "sw_blade_tip", [-11.8, 17.1, -42.5], [-10.2, 17.9, -36.6], material="crimson_glow", detail="blade_edge")
    # Razor-sharp alpha-cutout bevel blade edges flanking the greatsword fuller
    asm.add_cutout_plane(
        "weapon_socket", "sw_edge_l", [-9.0, 17.5, -42.8], [-7.2, 17.5, -11.4],
        plane_axis="y", profile="blade_razor_edge", material="mithril_silver", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "weapon_socket", "sw_edge_r", [-14.8, 17.5, -42.8], [-13.0, 17.5, -11.4],
        plane_axis="y", profile="blade_razor_edge", material="mithril_silver", flip_u=True, emissive_tip=True,
    )

    # VFX Crescent Slash Ribbon (0.05v alpha-cutout curved cross-planes, scale=0 in rest/idle/walk/death)
    asm.add_bone("vfx_slash_arc", [0, 22.0, -34.0], parent="root")
    asm.add_cutout_plane(
        "vfx_slash_arc", "vfx_arc_main", [-23.0, 21.5, -45.0], [23.0, 21.5, -33.0],
        plane_axis="y", profile="slash_crescent_ribbon", material="crimson_glow",
        origin=[0.0, 21.5, -39.0], rotation=[0.0, 0.0, -10.0], emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_slash_arc", "vfx_arc_echo", [-20.0, 23.8, -43.5], [20.0, 23.8, -34.0],
        plane_axis="y", profile="slash_crescent_ribbon", material="gold_glow",
        origin=[0.0, 23.8, -39.0], rotation=[0.0, 0.0, -10.0], flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_slash_arc", "vfx_arc_crest", [-17.0, 19.4, -45.8], [17.0, 25.4, -45.8],
        plane_axis="z", profile="slash_crescent_ribbon", material="gold_glow",
        origin=[0.0, 22.4, -45.8], rotation=[0.0, 0.0, -10.0], emissive_tip=True, thickness=0.05,
    )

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
                ("rotation", 0.45, (-95, -18, -36), "catmullrom"),
                ("rotation", 0.80, (44, 24, -18), "catmullrom"),
                ("rotation", 1.20, (28, 14, -8), "catmullrom"),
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

    # Sculpted Predatory Elder Dragon Torso (elevated broad chest, slender tucked waist, arched haunches)
    asm.add_bone("body", [0, 19.2, 1.0], parent="root")
    asm.add_cube("body", "chest_core", [-6.4, 15.6, -11.0], [6.4, 25.6, 0.2], material="dragon_crimson_scale", detail="dragon_body")
    asm.add_cube("body", "chest_magma_ribs", [-4.8, 14.3, -10.2], [4.8, 15.4, -0.6], material="magma_glow")
    asm.add_inflate_trim("body", "chest_breastplate_trim", [-4.8, 14.3, -10.2], [4.8, 15.4, -0.6], inflate=0.18, material="dragon_obsidian_scale")
    asm.add_cube("body", "waist_core", [-4.0, 17.2, 0.3], [4.0, 23.6, 6.8], material="dragon_crimson_scale")
    asm.add_cube("body", "hind_torso", [-5.4, 15.8, 6.9], [5.4, 24.4, 13.4], material="dragon_crimson_scale")
    asm.add_cube("body", "belly_plate", [-3.2, 14.6, 1.0], [3.2, 15.6, 12.2], material="dragon_belly")

    # Structural Dorsal Spine Crest (socketed onto chest/back) + MEG ef_ emitter anchor
    asm.add_bone("dorsal_crest", [0, 25.0, 0], parent="body")
    asm.add_cube("dorsal_crest", "spine_ridge_base", [-1.5, 24.5, -8.8], [1.5, 25.9, 12.2], material="horn_dark")
    asm.add_cutout_plane(
        "dorsal_crest", "dorsal_fin_front", [0.0, 26.02, -8.6], [0.0, 31.6, -0.8],
        plane_axis="x", profile="dorsal_fin_crest", material="dragon_crimson_scale", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "dorsal_crest", "dorsal_fin_rear", [0.0, 26.02, -0.4], [0.0, 30.8, 11.8],
        plane_axis="x", profile="dorsal_fin_crest", material="dragon_obsidian_scale", emissive_tip=True,
    )
    asm.add_bone("ef_magma_spine", [0, 27.2, 0], parent="dorsal_crest")

    # 4 Athletic Digitigrade Clawed Legs (elevated torso, Z-bent haunches, zero floor clipping!)
    leg_defs = [
        ("fl", 7.0, -7.6, 10.0, -14.0, 6.0, 2.25, 1.65),
        ("fr", -7.0, -7.6, 10.0, -14.0, -6.0, 2.25, 1.65),
        ("bl", 6.6, 8.8, -14.0, 20.0, 7.0, 2.45, 1.60),
        ("br", -6.6, 8.8, -14.0, 20.0, -7.0, 2.45, 1.60),
    ]
    for tag, cx, cz, r_th, r_sh, rz_out, th_r, sh_r in leg_defs:
        th = f"{tag}_thigh"
        sh = f"{tag}_shin"
        asm.add_bone(th, [cx, 18.2, cz], parent="body", rotation=[r_th, 0.0, rz_out])
        asm.add_cube(th, f"{tag}_upper", [cx - th_r, 9.8, cz - th_r], [cx + th_r, 19.6, cz + th_r], material="dragon_crimson_scale")
        asm.add_inflate_trim(th, f"{tag}_scale_guard", [cx - th_r, 9.8, cz - th_r], [cx + th_r, 19.6, cz + th_r], inflate=0.22, material="dragon_obsidian_scale")

        asm.add_bone(sh, [cx, 10.0, cz], parent=th, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh, f"{tag}_lower", [cx - sh_r, 3.0, cz - sh_r], [cx + sh_r, 10.7, cz + sh_r], material="dragon_obsidian_scale")
        asm.add_cube(sh, f"{tag}_foot", [cx - 2.1, 0.9, cz - 3.2], [cx + 2.1, 2.9, cz + 2.0], material="horn_dark")
        asm.add_cube(sh, f"{tag}_claw_l", [cx + 0.7, 1.0, cz - 4.7], [cx + 1.65, 2.4, cz - 3.3], material="ivory")
        asm.add_cube(sh, f"{tag}_claw_c", [cx - 0.45, 1.0, cz - 5.0], [cx + 0.45, 2.4, cz - 3.3], material="ivory")
        asm.add_cube(sh, f"{tag}_claw_r", [cx - 1.65, 1.0, cz - 4.7], [cx - 0.7, 2.4, cz - 3.3], material="ivory")

    # 2-Segment Elevated S-Curved Neck with Cutout Dorsal Crest Fins
    asm.add_bone("neck_1", [0.0, 24.4, -10.8], parent="body", rotation=[28.0, 0.0, 0.0])
    asm.add_cube("neck_1", "neck_seg_1", [-3.5, 20.6, -18.8], [3.5, 26.2, -10.2], material="dragon_crimson_scale")
    asm.add_cutout_plane(
        "neck_1", "neck_fin_1", [0.0, 26.25, -18.2], [0.0, 30.6, -11.6],
        plane_axis="x", profile="dorsal_fin_crest", material="dragon_crimson_scale", emissive_tip=True,
    )

    asm.add_bone("neck_2", [0.0, 22.0, -18.6], parent="neck_1", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("neck_2", "neck_seg_2", [-2.95, 21.4, -26.2], [2.95, 26.4, -18.0], material="dragon_crimson_scale")
    asm.add_cutout_plane(
        "neck_2", "neck_fin_2", [0.0, 26.45, -25.4], [0.0, 30.4, -19.4],
        plane_axis="x", profile="dorsal_fin_crest", material="horn_dark", emissive_tip=True,
    )

    # Fierce Dark-Crimson & Obsidian Angular Elder Dragon Skull (brow ridges, fiery amber eyes, recessed fangs)
    asm.add_bone("h_head", [0.0, 23.2, -25.8], parent="neck_2", rotation=[-16.0, 0.0, 0.0])
    asm.add_cube("h_head", "skull_main", [-3.9, 21.2, -34.8], [3.9, 27.8, -25.2], material="dragon_crimson_scale", detail="dragon_head")
    asm.add_cube(
        "h_head", "brow_l", [1.5, 28.15, -36.0], [4.3, 29.55, -29.2],
        origin=[1.5, 28.15, -29.2], rotation=[6.0, 8.0, -8.0], material="horn_dark",
    )
    asm.add_cube(
        "h_head", "brow_r", [-4.3, 28.15, -36.0], [-1.5, 29.55, -29.2],
        origin=[-1.5, 28.15, -29.2], rotation=[6.0, -8.0, 8.0], material="horn_dark",
    )
    asm.add_cube("h_head", "eye_l", [2.1, 25.4, -35.35], [3.65, 26.7, -34.92], material="magma_glow")
    asm.add_cube("h_head", "eye_r", [-3.65, 25.4, -35.35], [-2.1, 26.7, -34.92], material="magma_glow")
    asm.add_cutout_plane(
        "h_head", "cheek_frill_l", [4.35, 21.6, -31.2], [8.2, 26.4, -31.2],
        plane_axis="z", profile="fur_cheek_ruff", material="horn_dark",
        origin=[4.35, 24.0, -31.2], rotation=[0.0, 22.0, -12.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "h_head", "cheek_frill_r", [-8.2, 21.6, -31.2], [-4.35, 26.4, -31.2],
        plane_axis="z", profile="fur_cheek_ruff", material="horn_dark",
        origin=[-4.35, 24.0, -31.2], rotation=[0.0, -22.0, 12.0], flip_u=True, emissive_tip=True,
    )
    asm.add_cube(
        "h_head", "snout_upper", [-2.4, 22.4, -40.8], [2.4, 25.1, -35.1],
        origin=[0.0, 24.8, -35.1], rotation=[-6.0, 0.0, 0.0], material="dragon_crimson_scale", detail="dragon_snout_upper",
    )
    asm.add_cube(
        "h_head", "snout_tip", [-1.75, 22.2, -44.2], [1.75, 24.4, -41.0],
        origin=[0.0, 24.2, -41.0], rotation=[-8.0, 0.0, 0.0], material="dragon_obsidian_scale", detail="dragon_snout_upper",
    )
    asm.add_cube("h_head", "snout_ridge", [-1.05, 25.2, -43.4], [1.05, 26.4, -35.6], material="horn_dark")
    asm.add_cube("h_head", "fang_l", [1.05, 20.4, -43.2], [1.75, 21.9, -42.1], material="ivory")
    asm.add_cube("h_head", "fang_r", [-1.75, 20.4, -43.2], [-1.05, 21.9, -42.1], material="ivory")

    # Swept-back curved obsidian elder dragon horns
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ax0, ax1 = (2.2, 4.4) if sgn > 0 else (-4.4, -2.2)
        asm.add_cube(
            "h_head", f"horn_{tag}_a", [ax0, 28.0, -28.4], [ax1, 31.8, -21.8],
            origin=[3.3 * sgn, 28.0, -28.4], rotation=[-24.0, 20.0 * sgn, -16.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )
        bx0, bx1 = (4.4, 6.1) if sgn > 0 else (-6.1, -4.4)
        asm.add_cube(
            "h_head", f"horn_{tag}_b", [bx0, 32.0, -22.4], [bx1, 35.8, -14.8],
            origin=[5.25 * sgn, 32.0, -22.4], rotation=[-14.0, 24.0 * sgn, -22.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    asm.add_bone("jaw", [0.0, 21.4, -34.2], parent="h_head", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [-1.95, 19.0, -42.8], [1.95, 21.5, -33.4], material="dragon_obsidian_scale", detail="dragon_snout_lower")
    asm.add_cube("jaw", "lower_fang_l", [0.95, 21.6, -41.4], [1.6, 22.5, -40.5], material="ivory")
    asm.add_cube("jaw", "lower_fang_r", [-1.6, 21.6, -41.4], [-0.95, 22.5, -40.5], material="ivory")

    # Massive >= 2.0x Full-Body / >= 4.5x Torso Wingspan Arched Elder Dragon Wings + Deep Scalloped Bat Membranes
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wa = f"{side}_wing_arm"
        wh = f"{side}_wing_hand"
        wt = f"{side}_wing_tip"

        def _xw(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        # Tier 1: Sweeping upward arched Wing Arm socketed into chest + deep inner bat membrane
        asm.add_bone(wa, [6.2 * sgn, 24.8, -6.2], parent="body", rotation=[-6.0, -6.0 * sgn, 44.0 * sgn])
        x0, x1 = _xw(5.8, 25.0)
        asm.add_cube(wa, f"{side}_wing_humerus", [x0, 24.4, -7.6], [x1, 27.0, -4.8], material="horn_dark", detail="horn_carved")
        wx0, wx1 = _xw(9.4, 24.9)
        asm.add_cutout_plane(
            wa, f"{side}_wing_web_in", [wx0, 10.6, -4.7], [wx1, 24.3, -4.7],
            plane_axis="z", profile="dragon_wing_web", material="dragon_crimson_scale",
            origin=[17.1 * sgn, 24.3, -4.7], rotation=[16.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

        # Tier 2: Sweeping Wing Hand + curved ivory thumb claw + long finger rib + massive mid membrane
        asm.add_bone(wh, [24.8 * sgn, 25.7, -6.2], parent=wa, rotation=[4.0, -7.0 * sgn, -10.0 * sgn])
        x0, x1 = _xw(24.2, 44.6)
        asm.add_cube(wh, f"{side}_wing_radius", [x0, 24.7, -7.3], [x1, 26.8, -5.1], material="horn_dark")
        cx0, cx1 = _xw(24.6, 26.4)
        asm.add_cube(
            wh, f"{side}_wing_thumb", [cx0, 27.0, -9.8], [cx1, 30.6, -7.6],
            origin=[25.5 * sgn, 27.0, -7.6], rotation=[-20.0, 0.0, 0.0], material="ivory",
        )
        fx0, fx1 = _xw(25.0, 26.1)
        asm.add_cube(
            wh, f"{side}_wing_finger1", [fx0, 7.6, -5.2], [fx1, 24.35, -4.2],
            origin=[25.55 * sgn, 24.35, -4.7], rotation=[16.0, 0.0, 0.0], material="horn_dark",
        )
        mx0, mx1 = _xw(26.6, 44.5)
        asm.add_cutout_plane(
            wh, f"{side}_wing_web_mid", [mx0, 7.6, -4.7], [mx1, 24.55, -4.7],
            plane_axis="z", profile="dragon_wing_web", material="dragon_crimson_scale",
            origin=[35.5 * sgn, 24.55, -4.7], rotation=[16.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

        # Tier 3: Wide sweeping Wing Tip spar + finger rib + soaring outer bat membrane
        asm.add_bone(wt, [44.4 * sgn, 25.8, -6.2], parent=wh, rotation=[6.0, -8.0 * sgn, -14.0 * sgn])
        x0, x1 = _xw(43.8, 63.0)
        asm.add_cube(wt, f"{side}_wing_tip_spar", [x0, 25.0, -7.0], [x1, 26.6, -5.4], material="horn_dark")
        f2x0, f2x1 = _xw(44.6, 45.6)
        asm.add_cube(
            wt, f"{side}_wing_finger2", [f2x0, 9.2, -5.1], [f2x1, 24.75, -4.2],
            origin=[45.1 * sgn, 24.75, -4.65], rotation=[20.0, 0.0, 0.0], material="horn_dark",
        )
        tx0, tx1 = _xw(46.0, 62.9)
        asm.add_cutout_plane(
            wt, f"{side}_wing_web_tip", [tx0, 9.2, -4.65], [tx1, 24.85, -4.65],
            plane_axis="z", profile="dragon_wing_web", material="shrine_vermilion",
            origin=[54.4 * sgn, 24.85, -4.65], rotation=[20.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

    # 4-Segment Socketed S-Curved Tapered Tail + Cutout Dorsal Fins & Blade Spade
    asm.add_bone("tail_1", [0.0, 20.0, 13.1], parent="body", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("tail_1", "tail_seg_1", [-3.8, 16.8, 12.6], [3.8, 22.6, 22.8], material="dragon_crimson_scale")
    asm.add_cutout_plane(
        "tail_1", "tail_fin_1", [0.0, 22.65, 14.0], [0.0, 26.8, 22.0],
        plane_axis="x", profile="dorsal_fin_crest", material="dragon_crimson_scale", emissive_tip=True,
    )

    asm.add_bone("tail_2", [0.0, 19.6, 22.6], parent="tail_1", rotation=[-10.0, 8.0, 0.0])
    asm.add_cube("tail_2", "tail_seg_2", [-2.75, 17.3, 22.0], [2.75, 21.7, 31.8], material="dragon_crimson_scale")
    asm.add_cutout_plane(
        "tail_2", "tail_fin_2", [0.0, 21.75, 23.4], [0.0, 25.2, 31.0],
        plane_axis="x", profile="dorsal_fin_crest", material="horn_dark", emissive_tip=True,
    )

    asm.add_bone("tail_3", [0.0, 19.4, 31.6], parent="tail_2", rotation=[-16.0, -12.0, 0.0])
    asm.add_cube("tail_3", "tail_seg_3", [-1.8, 17.6, 31.0], [1.8, 20.8, 40.2], material="dragon_obsidian_scale")

    asm.add_bone("tail_tip", [0.0, 19.2, 40.0], parent="tail_3", rotation=[-12.0, -8.0, 0.0])
    asm.add_cube("tail_tip", "tail_spade_core", [-1.2, 18.2, 39.4], [1.2, 20.2, 47.2], material="magma_glow")
    asm.add_cutout_plane(
        "tail_tip", "tail_barb_l", [1.25, 19.2, 40.6], [5.4, 19.2, 47.2],
        plane_axis="y", profile="blade_razor_edge", material="magma_glow", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "tail_tip", "tail_barb_r", [-5.4, 19.2, 40.6], [-1.25, 19.2, 47.2],
        plane_axis="y", profile="blade_razor_edge", material="magma_glow", flip_u=True, emissive_tip=True,
    )

    # Multi-stage Vortex Flame Breath VFX (0.05v alpha-cutout cross-planes, scale=0 in idle/walk/death)
    breath_y = 20.8
    asm.add_bone("vfx_fire_core", [0.0, breath_y, -44.6], parent="h_head")
    asm.add_cutout_plane(
        "vfx_fire_core", "fire_core_h", [-2.6, breath_y, -54.8], [2.6, breath_y, -44.6],
        plane_axis="y", profile="vortex_flame_plume", material="fire_core",
        flip_v=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_core", "fire_core_vu", [0.0, breath_y + 0.12, -54.8], [0.0, breath_y + 2.6, -44.6],
        plane_axis="x", profile="vortex_flame_plume", material="fire_core",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_core", "fire_core_vd", [0.0, breath_y - 2.6, -54.8], [0.0, breath_y - 0.12, -44.6],
        plane_axis="x", profile="vortex_flame_plume", material="fire_mid",
        flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
    )

    asm.add_bone("vfx_fire_mid", [0.0, breath_y - 0.4, -55.0], parent="h_head")
    asm.add_cutout_plane(
        "vfx_fire_mid", "fire_mid_h", [-4.2, breath_y - 0.4, -66.8], [4.2, breath_y - 0.4, -55.0],
        plane_axis="y", profile="vortex_flame_plume", material="fire_mid",
        flip_v=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_mid", "fire_mid_vu", [0.0, breath_y - 0.28, -66.8], [0.0, breath_y + 3.8, -55.0],
        plane_axis="x", profile="vortex_flame_plume", material="fire_core",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_mid", "fire_mid_vd", [0.0, breath_y - 4.6, -66.8], [0.0, breath_y - 0.52, -55.0],
        plane_axis="x", profile="vortex_flame_plume", material="fire_tip",
        flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
    )

    asm.add_bone("vfx_fire_tip", [0.0, breath_y - 0.8, -67.0], parent="h_head")
    asm.add_cutout_plane(
        "vfx_fire_tip", "fire_tip_h", [-5.4, breath_y - 0.8, -79.2], [5.4, breath_y - 0.8, -67.0],
        plane_axis="y", profile="vortex_flame_plume", material="fire_tip",
        flip_v=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_tip", "fire_tip_vu", [0.0, breath_y - 0.68, -79.2], [0.0, breath_y + 4.4, -67.0],
        plane_axis="x", profile="vortex_flame_plume", material="fire_mid",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_fire_tip", "fire_tip_vd", [0.0, breath_y - 5.8, -79.2], [0.0, breath_y - 0.92, -67.0],
        plane_axis="x", profile="vortex_flame_plume", material="fire_tip",
        flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
    )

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
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-16.0, 0.0, -16.0], [16.0, 50.0, 16.0], is_hitbox=True)
    asm.add_bone("ob_core", [0.0, 24.0, 0.0], parent="root")

    # Articulated Pelvis Root (subtle titan battle stance)
    asm.add_bone("body", [0.0, 17.0, 0.0], parent="root")
    asm.add_cube("body", "pelvis_block", [-8.0, 15.6, -4.6], [8.0, 19.6, 4.6], material="basalt_carved", detail="pedestal_stone")
    asm.add_inflate_trim("body", "pelvis_trim", [-8.0, 15.6, -4.6], [8.0, 19.6, 4.6], inflate=0.20, material="royal_gold")
    asm.add_cube("body", "waist_fauld_f", [-4.2, 13.8, -6.2], [4.2, 18.2, -5.2], origin=[0.0, 18.2, -5.2], rotation=[10.0, 0.0, 0.0], material="obsidian", detail="armor_plate")
    asm.add_cube("body", "waist_fauld_b", [-4.6, 13.8, 5.2], [4.6, 18.2, 6.2], origin=[0.0, 18.2, 5.2], rotation=[-10.0, 0.0, 0.0], material="obsidian", detail="armor_plate")

    # 3-Segment Articulated Pillar Legs (thigh -> shin -> foot) in heroic stance
    for side, sx in (("left", 1.0), ("right", -1.0)):
        cx = 5.6 * sx
        th = f"{side}_thigh"
        sh = f"{side}_shin"
        ft = f"{side}_foot"
        asm.add_bone(th, [cx, 15.2, 0.0], parent="body", rotation=[-6.0, 6.0 * sx, 4.0 * sx])
        asm.add_cube(th, f"{side}_thigh_core", [cx - 3.3, 9.6, -3.6], [cx + 3.3, 15.1, 3.6], material="basalt_carved", detail="pedestal_stone")
        asm.add_cube(th, f"{side}_thigh_plate", [cx - 2.4, 10.6, -4.9], [cx + 2.4, 14.4, -4.1], origin=[cx, 12.5, -4.5], rotation=[8.0, 0.0, 0.0], material="obsidian", detail="armor_plate")

        asm.add_bone(sh, [cx, 9.5, 0.0], parent=th, rotation=[10.0, 0.0, -2.0 * sx])
        asm.add_cube(sh, f"{side}_shin_core", [cx - 3.1, 3.6, -3.4], [cx + 3.1, 9.2, 3.4], material="basalt_carved", detail="pedestal_stone")
        asm.add_cube(sh, f"{side}_knee_shard", [cx - 1.4, 6.4, -4.95], [cx + 1.4, 9.0, -3.95], origin=[cx, 7.7, -4.45], rotation=[12.0, 0.0, 0.0], material="celestial_indigo", detail="armor_plate")

        asm.add_bone(ft, [cx, 3.5, 0.0], parent=sh, rotation=[-4.0, 0.0, -2.0 * sx])
        asm.add_cube(ft, f"{side}_foot_block", [cx - 3.7, 0.0, -4.5], [cx + 3.7, 3.3, 4.2], material="basalt", detail="pedestal_stone")
        asm.add_cube(ft, f"{side}_toe_guard", [cx - 2.8, 0.3, -6.1], [cx + 2.8, 2.5, -4.9], origin=[cx, 1.4, -5.5], rotation=[12.0, 0.0, 0.0], material="obsidian")

    # Monolithic Articulated Upper Chest with Beveled Obsidian Ribs & Non-Emissive Crystal Spires
    asm.add_bone("chest", [0.0, 20.0, 0.0], parent="body", rotation=[4.0, 0.0, 0.0])
    asm.add_cube("chest", "torso_back", [-10.6, 20.2, 1.0], [10.6, 35.4, 7.4], material="basalt_carved", detail="pedestal_stone")
    asm.add_cube("chest", "torso_left_rib", [4.6, 20.2, -5.8], [10.4, 35.2, 0.1], origin=[7.5, 27.7, -2.85], rotation=[0.0, -8.0, 0.0], material="obsidian", detail="armor_plate")
    asm.add_cube("chest", "torso_right_rib", [-10.4, 20.2, -5.8], [-4.6, 35.2, 0.1], origin=[-7.5, 27.7, -2.85], rotation=[0.0, 8.0, 0.0], material="obsidian", detail="armor_plate")
    asm.add_cube("chest", "torso_collar", [-10.6, 32.0, -7.5], [10.6, 35.2, -6.65], material="basalt", detail="rune_pillar")
    asm.add_inflate_trim("chest", "torso_collar_trim", [-10.6, 32.0, -7.5], [10.6, 35.2, -6.65], inflate=0.20, material="royal_gold")

    # Angled crystalline dorsal cluster (rich non-emissive indigo + frost facets, zero blown-out emissive)
    asm.add_cube("chest", "back_crystal_c", [-2.2, 36.2, 3.6], [2.2, 44.4, 7.0], origin=[0.0, 36.2, 5.3], rotation=[14.0, 0.0, 0.0], material="celestial_indigo", detail="armor_plate")
    asm.add_cube("chest", "back_crystal_l", [4.4, 36.4, 3.4], [8.0, 42.8, 6.4], origin=[6.2, 36.4, 4.9], rotation=[16.0, 0.0, 18.0], material="celestial_indigo", detail="armor_plate")
    asm.add_cube("chest", "back_crystal_r", [-8.0, 36.4, 3.4], [-4.4, 42.8, 6.4], origin=[-6.2, 36.4, 4.9], rotation=[16.0, 0.0, -18.0], material="celestial_indigo", detail="armor_plate")
    asm.add_cube("chest", "back_crystal_tip_l", [8.8, 36.6, 4.2], [11.2, 40.8, 6.4], origin=[10.0, 36.6, 5.3], rotation=[18.0, 0.0, 28.0], material="frost_ice")
    asm.add_cube("chest", "back_crystal_tip_r", [-11.2, 36.6, 4.2], [-8.8, 40.8, 6.4], origin=[-10.0, 36.6, 5.3], rotation=[18.0, 0.0, -28.0], material="frost_ice")

    # Recessed Glowing Amethyst Chest Core (selective crisp emissive heart + MEG ef_core)
    asm.add_bone("chest_core", [0.0, 27.6, -2.4], parent="chest")
    asm.add_cube("chest_core", "core_housing", [-3.8, 23.6, -4.4], [3.8, 31.2, 0.94], material="obsidian")
    asm.add_cube("chest_core", "core_crystal_main", [-2.4, 25.0, -5.5], [2.4, 29.8, -4.6], origin=[0.0, 27.4, -5.05], rotation=[0.0, 0.0, 45.0], material="amethyst_glow", detail="magma_core")
    asm.add_bone("ef_core", [0.0, 27.4, -5.7], parent="chest_core")

    # Articulated Neck + Multi-Part Sculpted Monolith Head (10+ parts, recessed glowing eyes, sculpted brow & jaw!)
    asm.add_bone("neck", [0.0, 35.5, -1.2], parent="chest")
    asm.add_cube("neck", "neck_column", [-3.0, 35.44, -3.4], [3.0, 37.52, 0.96], material="obsidian")

    asm.add_bone("h_head", [0.0, 37.4, -1.4], parent="neck", rotation=[-4.0, 0.0, 0.0])
    asm.add_cube("h_head", "head_cranium", [-4.4, 37.58, -4.6], [4.4, 45.0, 1.6], material="basalt_carved", detail="pedestal_stone")
    asm.add_cube("h_head", "head_face_recess", [-3.4, 39.2, -5.4], [3.4, 42.2, -4.75], material="lacquer_black")
    asm.add_cube("h_head", "head_eye_l", [0.85, 40.1, -5.85], [2.75, 41.2, -5.48], material="cyan_glow")
    asm.add_cube("h_head", "head_eye_r", [-2.75, 40.1, -5.85], [-0.85, 41.2, -5.48], material="cyan_glow")
    asm.add_cube("h_head", "head_brow_l", [0.25, 42.5, -6.65], [4.4, 44.2, -5.45], origin=[2.3, 43.35, -6.05], rotation=[8.0, 0.0, -8.0], material="obsidian", detail="armor_plate")
    asm.add_cube("h_head", "head_brow_r", [-4.4, 42.5, -6.65], [-0.25, 44.2, -5.45], origin=[-2.3, 43.35, -6.05], rotation=[8.0, 0.0, 8.0], material="obsidian", detail="armor_plate")
    asm.add_cube("h_head", "head_cheek_l", [4.85, 38.2, -5.4], [5.85, 41.8, -2.6], origin=[5.35, 40.0, -4.0], rotation=[0.0, -12.0, 0.0], material="dark_steel")
    asm.add_cube("h_head", "head_cheek_r", [-5.85, 38.2, -5.4], [-4.85, 41.8, -2.6], origin=[-5.35, 40.0, -4.0], rotation=[0.0, 12.0, 0.0], material="dark_steel")
    asm.add_cube("h_head", "head_crown_c", [-1.2, 45.4, -3.6], [1.2, 49.6, -1.2], origin=[0.0, 45.4, -2.4], rotation=[10.0, 0.0, 0.0], material="celestial_indigo")
    asm.add_cube("h_head", "head_horn_l", [2.6, 45.6, -3.2], [4.4, 49.0, -1.4], origin=[3.5, 45.6, -2.3], rotation=[12.0, 0.0, 20.0], material="royal_gold")
    asm.add_cube("h_head", "head_horn_r", [-4.4, 45.6, -3.2], [-2.6, 49.0, -1.4], origin=[-3.5, 45.6, -2.3], rotation=[12.0, 0.0, -20.0], material="royal_gold")

    asm.add_bone("jaw_guard", [0.0, 38.4, -4.7], parent="h_head")
    asm.add_cube("jaw_guard", "chin_monolith", [-3.2, 36.8, -6.3], [3.2, 38.6, -4.72], origin=[0.0, 37.7, -5.5], rotation=[6.0, 0.0, 0.0], material="basalt", detail="armor_plate")

    # Shoulder socket collars on chest bridging cleanly to arms (0 joint air gap!)
    asm.add_cube("chest", "shoulder_collar_l", [10.66, 30.2, -2.6], [11.95, 34.4, 2.6], material="dark_steel")
    asm.add_cube("chest", "shoulder_collar_r", [-11.95, 30.2, -2.6], [-10.66, 34.4, 2.6], material="dark_steel")

    # Floating Faceted Shoulder Monolith Shards (non-emissive crystal + frost tip)
    for side, sx in (("left", 1.0), ("right", -1.0)):
        cx = 17.5 * sx
        fb = f"{side}_crystal_float"
        asm.add_bone(fb, [cx, 40.5, 0.0], parent="chest", rotation=[0.0, 0.0, 14.0 * sx])
        asm.add_cube(fb, f"{side}_shard_body", [cx - 1.8, 38.2, -1.8], [cx + 1.8, 43.6, 1.8], origin=[cx, 40.9, 0.0], rotation=[0.0, 45.0, 0.0], material="celestial_indigo")
        asm.add_cube(fb, f"{side}_shard_cap", [cx - 1.1, 43.7, -1.1], [cx + 1.1, 46.4, 1.1], origin=[cx, 45.05, 0.0], rotation=[0.0, 45.0, 0.0], material="frost_ice")

    # 3-Segment Heavy Socketed Basalt Gauntlet Arms (wide warrior stance, swung cleanly outward!)
    for side, sx in (("left", 1.0), ("right", -1.0)):
        u_b = f"{side}_arm_upper"
        f_b = f"{side}_forearm"
        g_b = f"{side}_gauntlet"
        x0, x1 = (12.4, 20.4) if sx > 0 else (-20.4, -12.4)
        cx = 0.5 * (x0 + x1)

        asm.add_bone(u_b, [cx, 32.8, 0.0], parent="chest", rotation=[-8.0, 6.0 * sx, 12.0 * sx])
        asm.add_cube(u_b, f"{side}_shoulder_boulder", [x0, 29.4, -4.4], [x1, 35.6, 4.4], origin=[cx, 32.5, 0.0], rotation=[0.0, 0.0, 6.0 * sx], material="basalt_carved", detail="pedestal_stone")
        asm.add_inflate_trim(u_b, f"{side}_shoulder_trim", [x0, 29.4, -4.4], [x1, 35.6, 4.4], inflate=0.22, origin=[cx, 32.5, 0.0], rotation=[0.0, 0.0, 6.0 * sx], material="royal_gold")
        asm.add_cube(u_b, f"{side}_bicep_core", [x0 + 1.1, 22.4, -3.2], [x1 - 1.1, 28.6, 3.2], material="obsidian", detail="armor_plate")

        asm.add_bone(f_b, [cx, 22.2, 0.0], parent=u_b, rotation=[-18.0, 0.0, -4.0 * sx])
        asm.add_cube(f_b, f"{side}_forearm_core", [x0 + 0.4, 15.0, -3.8], [x1 - 0.4, 21.8, 3.8], material="basalt", detail="armor_plate")
        fin_x0 = (x1 + 0.35) if sx > 0 else (x0 - 1.95)
        fin_x1 = (x1 + 1.95) if sx > 0 else (x0 - 0.35)
        asm.add_cube(f_b, f"{side}_forearm_fin", [fin_x0, 16.0, -2.4], [fin_x1, 20.8, 2.4], origin=[0.5 * (fin_x0 + fin_x1), 18.4, 0.0], rotation=[0.0, 0.0, 10.0 * sx], material="celestial_indigo")

        asm.add_bone(g_b, [cx, 14.8, 0.0], parent=f_b, rotation=[-8.0, 0.0, -2.0 * sx])
        asm.add_cube(g_b, f"{side}_gauntlet_heavy", [x0 - 0.4, 8.2, -4.6], [x1 + 0.4, 14.2, 4.6], material="basalt_carved", detail="armor_plate")
        asm.add_inflate_trim(g_b, f"{side}_gauntlet_trim", [x0 - 0.4, 8.2, -4.6], [x1 + 0.4, 14.2, 4.6], inflate=0.20, material="royal_gold")
        asm.add_cube(g_b, f"{side}_knuckle_crystal", [x0 + 1.4, 9.4, -5.85], [x1 - 1.4, 12.6, -5.1], origin=[cx, 11.0, -5.45], rotation=[0.0, 0.0, 45.0], material="frost_ice")

    # Clean Curved Alpha-Cutout Crystalline Shard Ribbon Arcs (scale=0 in idle/walk/death, 0 chunky bricks!)
    asm.add_bone("vfx_crystal_arc_l", [13.0, 15.0, -21.0], parent="root")
    asm.add_cutout_plane(
        "vfx_crystal_arc_l", "arc_l_outer", [7.0, 7.5, -24.0], [21.0, 20.5, -24.0],
        plane_axis="z", profile="slash_crescent_ribbon", material="amethyst_glow",
        origin=[14.0, 14.0, -24.0], rotation=[16.0, -20.0, -14.0], emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_crystal_arc_l", "arc_l_inner", [8.0, 9.0, -19.5], [20.0, 19.5, -19.5],
        plane_axis="z", profile="blade_razor_edge", material="cyan_glow",
        origin=[14.0, 14.2, -19.5], rotation=[10.0, -14.0, -20.0], emissive_tip=True, thickness=0.05,
    )

    asm.add_bone("vfx_crystal_arc_r", [-13.0, 15.0, -21.0], parent="root")
    asm.add_cutout_plane(
        "vfx_crystal_arc_r", "arc_r_outer", [-21.0, 7.5, -24.0], [-7.0, 20.5, -24.0],
        plane_axis="z", profile="slash_crescent_ribbon", material="amethyst_glow",
        origin=[-14.0, 14.0, -24.0], rotation=[16.0, 20.0, 14.0], flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_crystal_arc_r", "arc_r_inner", [-20.0, 9.0, -19.5], [-8.0, 19.5, -19.5],
        plane_axis="z", profile="blade_razor_edge", material="cyan_glow",
        origin=[-14.0, 14.2, -19.5], rotation=[10.0, 14.0, 20.0], flip_u=True, emissive_tip=True, thickness=0.05,
    )

    asm.add_bone("vfx_seismic_wave", [0.0, 2.8, -22.0], parent="root")
    asm.add_cutout_plane(
        "vfx_seismic_wave", "seismic_crescent_y", [-15.0, 2.8, -32.0], [15.0, 2.8, -12.0],
        plane_axis="y", profile="slash_crescent_ribbon", material="cyan_glow",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_seismic_wave", "seismic_crest_z", [-5.5, 4.2, -28.0], [5.5, 16.5, -28.0],
        plane_axis="z", profile="dorsal_fin_crest", material="amethyst_glow",
        origin=[0.0, 4.2, -28.0], rotation=[-14.0, 0.0, 0.0], emissive_tip=True, thickness=0.05,
    )

    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "chest": [("position", 0.0, (0, 0, 0), "catmullrom"), ("position", 1.0, (0, 0.8, 0), "catmullrom"), ("position", 2.0, (0, 0, 0), "catmullrom")],
            "vfx_crystal_arc_l": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_crystal_arc_r": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
            "vfx_seismic_wave": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.0, (0, 0, 0), "linear")],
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
    # 3-Segment Socketed Tattered Spectral Shroud with Alpha-Cutout Ragged Hems
    asm.add_bone("cloak_back_1", [0.0, 17.8, 1.4], parent="body", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cloak_back_1", "cloak_upper", [-5.2, 12.0, -3.2], [5.2, 18.4, 3.6], material="wraith_shroud")
    asm.add_cutout_plane(
        "cloak_back_1", "cloak_side_tatter_l", [5.35, 9.6, -2.0], [7.8, 17.2, -2.0],
        plane_axis="z", profile="tattered_shroud", material="dark_cloak",
        origin=[5.35, 17.2, -2.0], rotation=[0.0, 18.0, 10.0],
    )
    asm.add_cutout_plane(
        "cloak_back_1", "cloak_side_tatter_r", [-7.8, 9.6, -2.0], [-5.35, 17.2, -2.0],
        plane_axis="z", profile="tattered_shroud", material="dark_cloak",
        origin=[-5.35, 17.2, -2.0], rotation=[0.0, -18.0, -10.0], flip_u=True,
    )

    asm.add_bone("cloak_back_2", [0.0, 12.2, 0.4], parent="cloak_back_1", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cloak_back_2", "cloak_mid_c", [-3.8, 6.8, -2.2], [3.8, 12.8, 2.8], material="dark_cloak")
    asm.add_cutout_plane(
        "cloak_back_2", "cloak_mid_tatter_l", [3.95, 5.2, 0.4], [6.8, 12.2, 0.4],
        plane_axis="z", profile="tattered_shroud", material="wraith_shroud",
        origin=[3.95, 12.2, 0.4], rotation=[0.0, 12.0, 12.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "cloak_back_2", "cloak_mid_tatter_r", [-6.8, 5.2, 0.4], [-3.95, 12.2, 0.4],
        plane_axis="z", profile="tattered_shroud", material="wraith_shroud",
        origin=[-3.95, 12.2, 0.4], rotation=[0.0, -12.0, -12.0], flip_u=True, emissive_tip=True,
    )

    asm.add_bone("cloak_back_3", [0.0, 7.0, 0.4], parent="cloak_back_2", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cloak_back_3", "cloak_hem_bar", [-3.2, 5.8, -1.4], [3.2, 7.6, 1.8], material="wraith_shroud")
    asm.add_cutout_plane(
        "cloak_back_3", "cloak_hem_shroud_c", [-3.4, 0.6, 0.4], [3.4, 5.75, 0.4],
        plane_axis="z", profile="tattered_shroud", material="wraith_shroud", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "cloak_back_3", "cloak_hem_shroud_b", [-3.0, 0.9, 1.6], [3.0, 5.75, 1.6],
        plane_axis="z", profile="tattered_shroud", material="dark_cloak", flip_u=True,
    )

    # Spectral Torso + Mantle Collar with Inflate Trims + Structural Ribcage
    asm.add_cube("body", "torso_spine", [-3.0, 17.8, 0.2], [3.0, 28.6, 4.2], material="wraith_shroud")
    asm.add_cube("body", "mantle_collar", [-7.2, 29.0, -4.4], [7.2, 31.8, 4.4], material="abyssal_plate", detail="armor_trim")
    asm.add_inflate_trim("body", "mantle_collar_trim", [-7.2, 29.0, -4.4], [7.2, 31.8, 4.4], inflate=0.24, material="royal_gold")
    asm.add_cube("body", "clasp_gold", [-2.2, 29.3, -5.45], [2.2, 31.5, -4.78], material="royal_gold")

    asm.add_bone("ribcage", [0, 23.5, -1.2], parent="body")
    asm.add_cube("ribcage", "soul_core", [-2.1, 21.0, -2.4], [2.1, 27.2, 0.8], material="teal_glow", detail="magma_core")
    for idx, y0 in enumerate((19.6, 22.5, 25.4)):
        asm.add_cube(
            "ribcage", f"rib_l_{idx}", [2.4, y0, -3.5], [5.1, y0 + 1.4, -0.1],
            origin=[2.4, y0 + 0.7, -1.8], rotation=[0.0, 10.0, -6.0], material="bone",
        )
        asm.add_cube(
            "ribcage", f"rib_r_{idx}", [-5.1, y0, -3.5], [-2.4, y0 + 1.4, -0.1],
            origin=[-2.4, y0 + 0.7, -1.8], rotation=[0.0, -10.0, 6.0], material="bone",
        )
    asm.add_bone("ef_ribs", [0, 23.5, -2.6], parent="ribcage")

    # Expressive Socketed Hooded Reaper Skull (deep cowl brow, sculpted bone cheeks/jaw, 1px white catchlights)
    asm.add_bone("h_head", [0, 31.6, 0], parent="body")
    asm.add_cube("h_head", "hood_main", [-4.5, 31.2, -4.5], [4.5, 40.2, 4.5], material="wraith_shroud", detail="skull_hood")
    asm.add_cube(
        "h_head", "hood_brow_cowl", [-4.8, 38.4, -5.55], [4.8, 40.4, -4.65],
        origin=[0.0, 39.4, -4.65], rotation=[12.0, 0.0, 0.0], material="dark_cloak",
    )
    asm.add_cube("h_head", "skull_cheek_l", [2.6, 33.0, -5.05], [4.2, 36.2, -4.55], material="bone")
    asm.add_cube("h_head", "skull_cheek_r", [-4.2, 33.0, -5.05], [-2.6, 36.2, -4.55], material="bone")
    asm.add_cube("h_head", "skull_jaw_ridge", [-2.4, 31.8, -5.1], [2.4, 33.4, -4.58], material="bone")
    asm.add_cube(
        "h_head", "hood_peak_1", [-3.3, 41.2, -2.4], [3.3, 43.6, 4.8],
        origin=[0.0, 41.2, 1.2], rotation=[14.0, 0.0, 0.0], material="dark_cloak",
    )
    asm.add_cube(
        "h_head", "hood_peak_2", [-1.9, 41.0, 5.4], [1.9, 43.3, 9.0],
        origin=[0.0, 42.1, 5.4], rotation=[20.0, 0.0, 0.0], material="wraith_shroud",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx0, hx1 = (4.8, 6.6) if sgn > 0 else (-6.6, -4.8)
        asm.add_cube(
            "h_head", f"hood_horn_{tag}", [hx0, 38.6, -1.8], [hx1, 44.4, 0.2],
            origin=[5.7 * sgn, 38.6, -0.8], rotation=[-12.0, 12.0 * sgn, -16.0 * sgn],
            material="horn_dark", detail="horn_carved",
        )

    # 2-Segment Socketed Left Arm + Swinging Soul Lantern + Tattered Sleeve
    asm.add_bone("arm_l_upper", [7.6, 30.2, 0.0], parent="body", rotation=[8.0, 0.0, 10.0])
    asm.add_cube("arm_l_upper", "l_shoulder_drape", [6.6, 23.8, -2.5], [10.8, 31.0, 2.5], material="wraith_shroud")
    asm.add_bone("arm_l_forearm", [8.7, 24.0, 0.0], parent="arm_l_upper", rotation=[24.0, 0.0, -8.0])
    asm.add_cube("arm_l_forearm", "l_sleeve_low", [6.9, 18.2, -2.3], [10.5, 24.6, 2.3], material="dark_cloak")
    asm.add_cutout_plane(
        "arm_l_forearm", "l_sleeve_tatter", [7.1, 14.0, 2.45], [10.3, 21.8, 2.45],
        plane_axis="z", profile="tattered_shroud", material="wraith_shroud",
    )
    asm.add_cube("arm_l_forearm", "l_hand", [7.3, 15.8, -4.0], [10.1, 18.0, -0.7], material="bone")

    asm.add_bone("lantern", [8.7, 15.65, -3.4], parent="arm_l_forearm", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("lantern", "lan_chain", [8.3, 13.4, -3.8], [9.1, 15.6, -3.0], material="royal_gold")
    asm.add_cube("lantern", "lan_cap", [7.0, 12.2, -5.1], [10.4, 13.2, -1.7], material="brass")
    asm.add_inflate_trim("lantern", "lan_cap_trim", [7.0, 12.2, -5.1], [10.4, 13.2, -1.7], inflate=0.20, material="royal_gold")
    asm.add_cube("lantern", "lan_flame", [7.3, 8.2, -4.8], [10.1, 11.9, -2.0], material="teal_glow", detail="magma_core")
    asm.add_cube("lantern", "lan_base", [7.0, 7.0, -5.1], [10.4, 8.0, -1.7], material="brass")

    # 2-Segment Socketed Right Arm + Sweeping Crescent Reaper Scythe (alpha-cutout razor crescent blade!)
    asm.add_bone("arm_r_upper", [-7.6, 30.2, 0.0], parent="body", rotation=[10.0, 0.0, -10.0])
    asm.add_cube("arm_r_upper", "r_shoulder_drape", [-10.8, 23.8, -2.5], [-6.6, 31.0, 2.5], material="wraith_shroud")
    asm.add_bone("arm_r_forearm", [-8.7, 24.0, 0.0], parent="arm_r_upper", rotation=[22.0, 0.0, 8.0])
    asm.add_cube("arm_r_forearm", "r_sleeve_low", [-10.5, 18.2, -2.3], [-6.9, 24.6, 2.3], material="dark_cloak")
    asm.add_cutout_plane(
        "arm_r_forearm", "r_sleeve_tatter", [-10.3, 14.0, 2.45], [-7.1, 21.8, 2.45],
        plane_axis="z", profile="tattered_shroud", material="wraith_shroud", flip_u=True,
    )
    asm.add_cube("arm_r_forearm", "r_hand", [-10.1, 15.8, -4.0], [-7.3, 18.0, -0.7], material="bone")

    asm.add_bone("scythe", [-9.5, 17.0, -3.2], parent="arm_r_forearm", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("scythe", "sc_shaft_low", [-10.3, 4.0, -4.2], [-8.7, 16.4, -2.6], material="dark_oak")
    asm.add_cube("scythe", "sc_shaft_hi", [-10.3, 17.4, -4.2], [-8.7, 40.8, -2.6], material="dark_oak")
    asm.add_cube("scythe", "sc_collar", [-10.9, 41.0, -5.0], [-8.1, 43.8, -2.0], material="royal_gold")
    asm.add_inflate_trim("scythe", "sc_collar_trim", [-10.9, 41.0, -5.0], [-8.1, 43.8, -2.0], inflate=0.22, material="royal_gold")
    asm.add_cube("scythe", "sc_spine_base", [-10.1, 42.2, -14.8], [-8.9, 43.8, -5.35], material="abyssal_plate")
    asm.add_cutout_plane(
        "scythe", "sc_crescent_blade_main", [-9.5, 28.4, -28.0], [-9.5, 42.15, -5.35],
        plane_axis="x", profile="crescent_scythe_edge", material="mithril_silver", flip_u=False, emissive_tip=True,
    )
    asm.add_cutout_plane(
        "scythe", "sc_crescent_blade_back", [-9.5, 39.2, -1.7], [-9.5, 45.2, 4.4],
        plane_axis="x", profile="dorsal_fin_crest", material="teal_glow", emissive_tip=True,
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
    return weapon_polish.build_solaris_greatsword_3d(StudioAssembler, palette_override=palette_override)


def _build_solaris_battleaxe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return weapon_polish.build_solaris_battleaxe_3d(StudioAssembler, palette_override=palette_override)


def _build_solaris_astral_scythe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return weapon_polish.build_solaris_astral_scythe_3d(StudioAssembler, palette_override=palette_override)


def _build_solaris_runed_pickaxe_3d(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return weapon_polish.build_solaris_runed_pickaxe_3d(StudioAssembler, palette_override=palette_override)


# ---------------------------------------------------------------------------
# Family 3: Furniture, Props, Multi-Stage Crops & 3D Fishing (5 Assets)
# ---------------------------------------------------------------------------


def _build_arcanist_spell_table(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "arcanist_spell_table",
        accent_material="royal_gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    # Desk stays locked flat on y=0.0 with rotation [0, 0, 0] across every animation frame
    asm.add_bone("desk", [8.0, 0.0, 8.0], parent="root")

    # 4 Carved oak legs + gilded lion-paw plinth feet + lower cross-stretcher + corner brackets
    for name, x0, z0 in (("fl", -2.0, 1.0), ("fr", 15.0, 1.0), ("bl", -2.0, 12.0), ("br", 15.0, 12.0)):
        asm.add_cube("desk", f"foot_{name}", [x0 - 0.5, 0.0, z0 - 0.5], [x0 + 3.5, 2.2, z0 + 3.5], material="royal_gold")
        asm.add_cube("desk", f"leg_low_{name}", [x0, 2.3, z0], [x0 + 3.0, 6.3, z0 + 3.0], material="dark_oak", detail="wood_plank")
        asm.add_cube(
            "desk", f"leg_band_{name}", [x0 - 0.2, 6.4, z0 - 0.2], [x0 + 3.2, 7.6, z0 + 3.2],
            origin=[x0 + 1.5, 7.0, z0 + 1.5], rotation=[0.0, 45.0, 0.0], material="royal_gold",
        )
        asm.add_cube("desk", f"leg_hi_{name}", [x0, 7.7, z0], [x0 + 3.0, 12.3, z0 + 3.0], material="dark_oak", detail="wood_plank")
    asm.add_cube("desk", "stretcher_main", [1.1, 3.2, 7.0], [14.9, 5.0, 9.0], material="dark_oak")
    asm.add_cube("desk", "stretcher_l", [-1.2, 3.2, 4.1], [0.2, 5.0, 11.9], material="dark_oak")
    asm.add_cube("desk", "stretcher_r", [15.8, 3.2, 4.1], [17.2, 5.0, 11.9], material="dark_oak")
    asm.add_cube(
        "desk", "stretcher_medallion", [7.0, 3.1, 6.2], [9.0, 5.1, 6.95],
        origin=[8.0, 4.1, 6.55], rotation=[0.0, 0.0, 45.0], material="royal_gold",
    )

    # Drawer apron + tabletop + gilded trim + crimson velvet runner & tassels
    asm.add_cube("desk", "apron_drawer", [1.1, 9.2, 2.0], [14.9, 12.3, 14.0], material="oak_wood", detail="wood_plank")
    asm.add_cube("desk", "drawer_handle", [6.6, 10.2, 1.0], [9.4, 11.4, 1.9], material="royal_gold")
    asm.add_cube("desk", "tabletop", [-3.5, 12.4, 0.0], [19.5, 14.8, 16.0], material="oak_wood", detail="crate_panel")
    asm.add_cube("desk", "gold_trim_f", [-3.5, 12.9, -0.95], [19.5, 14.4, -0.1], material="royal_gold")
    asm.add_cube("desk", "gold_trim_b", [-3.5, 12.9, 16.1], [19.5, 14.4, 16.95], material="royal_gold")
    asm.add_cube("desk", "gold_trim_l", [19.6, 12.9, 0.0], [20.45, 14.4, 16.0], material="royal_gold")
    asm.add_cube("desk", "gold_trim_r", [-4.45, 12.9, 0.0], [-3.6, 14.4, 16.0], material="royal_gold")

    asm.add_cube("desk", "runner_top", [3.6, 14.85, 0.0], [12.4, 15.65, 16.0], material="crimson_cloth")
    asm.add_cube("desk", "runner_front", [3.6, 7.5, -1.9], [12.4, 14.8, -1.05], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("desk", "runner_tassel_f", [3.6, 6.2, -1.9], [12.4, 7.4, -1.05], material="royal_gold")
    asm.add_cube("desk", "runner_back", [3.6, 8.2, 17.05], [12.4, 14.8, 17.9], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("desk", "runner_tassel_b", [3.6, 7.0, 17.05], [12.4, 8.1, 17.9], material="royal_gold")

    # Twin brass candelabra + wax pillars + inkwell + angled feather quill + parchment scroll
    asm.add_cube("desk", "candle_base_l", [-1.8, 14.9, 10.4], [1.2, 15.9, 13.4], material="royal_gold")
    asm.add_cube("desk", "candle_wax_l", [-1.1, 16.0, 11.1], [0.5, 19.6, 12.7], material="wax")
    asm.add_cube("desk", "candle_base_r", [14.8, 14.9, 10.4], [17.8, 15.9, 13.4], material="royal_gold")
    asm.add_cube("desk", "candle_wax_r", [15.5, 16.0, 11.1], [17.1, 18.8, 12.7], material="wax")
    asm.add_cube("desk", "inkwell", [14.8, 14.9, 2.6], [17.0, 17.0, 4.8], material="celestial_indigo")
    asm.add_cube(
        "desk", "quill", [15.5, 17.2, 3.3], [16.5, 21.6, 4.3],
        origin=[16.0, 17.2, 3.8], rotation=[0.0, 0.0, -22.5], material="white_feather",
    )
    asm.add_cube(
        "desk", "scroll_roll", [-2.2, 14.9, 2.6], [1.6, 16.5, 4.2],
        origin=[-0.3, 15.7, 3.4], rotation=[0.0, 22.5, 0.0], material="parchment",
    )
    asm.add_cube(
        "desk", "scroll_seal", [-0.7, 15.2, 0.9], [0.3, 16.2, 1.7],
        origin=[-0.2, 15.7, 1.3], rotation=[0.0, 0.0, 45.0], material="crimson_glow",
    )

    # Flickering candle wick lights (non-VFX token so zero VFX_LEAK_IN_IDLE)
    asm.add_bone("candle_wicks", [8.0, 19.6, 11.9], parent="desk")
    asm.add_cube(
        "candle_wicks", "candle_wick_l", [-0.8, 19.7, 11.4], [0.2, 21.3, 12.4],
        origin=[-0.3, 20.5, 11.9], rotation=[0.0, 45.0, 0.0], material="gold_glow",
    )
    asm.add_cube(
        "candle_wicks", "candle_wick_r", [15.8, 18.9, 11.4], [16.8, 20.5, 12.4],
        origin=[16.3, 19.7, 11.9], rotation=[0.0, 45.0, 0.0], material="gold_glow",
    )

    # Levitating Open Rune Grimoire with Articulated Left/Right Hinged Pages (float_ prefix = intentional levitation)
    asm.add_bone("float_spellbook", [8.0, 19.2, 8.0], parent="desk")
    asm.add_cube("float_spellbook", "book_spine", [7.2, 18.4, 4.2], [8.8, 19.8, 11.8], material="velvet")
    asm.add_cube("float_spellbook", "book_spine_gold", [7.1, 18.1, 4.1], [8.9, 18.35, 11.9], material="royal_gold")

    asm.add_bone("page_l", [9.1, 19.2, 8.0], parent="float_spellbook")
    asm.add_cube(
        "page_l", "book_cover_l", [9.2, 18.6, 4.2], [13.6, 19.5, 11.8],
        origin=[9.2, 19.0, 8.0], rotation=[0.0, 0.0, 22.5], material="velvet",
    )
    asm.add_cube(
        "page_l", "book_page_l", [9.4, 19.6, 4.6], [13.2, 20.6, 11.4],
        origin=[9.2, 19.0, 8.0], rotation=[0.0, 0.0, 22.5], material="parchment", detail="book_page",
    )

    asm.add_bone("page_r", [6.9, 19.2, 8.0], parent="float_spellbook")
    asm.add_cube(
        "page_r", "book_cover_r", [2.4, 18.6, 4.2], [6.8, 19.5, 11.8],
        origin=[6.8, 19.0, 8.0], rotation=[0.0, 0.0, -22.5], material="velvet",
    )
    asm.add_cube(
        "page_r", "book_page_r", [2.8, 19.6, 4.6], [6.6, 20.6, 11.4],
        origin=[6.8, 19.0, 8.0], rotation=[0.0, 0.0, -22.5], material="parchment", detail="book_page",
    )

    # Floating Arcane Rune Sigil & Twin Orbiting Arcane Crystals
    asm.add_bone("float_arcane_sigil", [8.0, 23.6, 8.0], parent="float_spellbook")
    asm.add_cube(
        "float_arcane_sigil", "book_rune_core", [7.2, 22.8, 7.2], [8.8, 24.4, 8.8],
        origin=[8.0, 23.6, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube(
        "float_arcane_sigil", "book_rune_crown", [7.5, 24.6, 7.5], [8.5, 25.8, 8.5],
        origin=[8.0, 25.2, 8.0], rotation=[0.0, 45.0, 0.0], material="amethyst_glow",
    )

    asm.add_bone("float_crystal_pivot", [8.0, 22.0, 8.0], parent="desk")
    asm.add_bone("float_crystal_l", [14.8, 22.4, 8.0], parent="float_crystal_pivot")
    asm.add_cube(
        "float_crystal_l", "orb_cryst_l", [14.1, 21.4, 7.3], [15.5, 23.8, 8.7],
        origin=[14.8, 22.6, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
    )
    asm.add_cube(
        "float_crystal_l", "orb_cap_l", [14.2, 20.4, 7.4], [15.4, 21.3, 8.6],
        origin=[14.8, 20.85, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_bone("float_crystal_r", [1.2, 22.4, 8.0], parent="float_crystal_pivot")
    asm.add_cube(
        "float_crystal_r", "orb_cryst_r", [0.5, 21.4, 7.3], [1.9, 23.8, 8.7],
        origin=[1.2, 22.6, 8.0], rotation=[0.0, 45.0, 0.0], material="amethyst_glow",
    )
    asm.add_cube(
        "float_crystal_r", "orb_cap_r", [0.6, 20.4, 7.4], [1.8, 21.3, 8.6],
        origin=[1.2, 20.85, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )

    # ONLY idle & activate: desk stays strictly locked at rotation [0,0,0] and position [0,0,0]!
    asm.add_animation(
        "idle", "loop", 2.4,
        {
            "desk": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 2.4, (0.0, 0.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("position", 2.4, (0.0, 0.0, 0.0), "linear"),
            ],
            "float_spellbook": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.9, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 1.6, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.9, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (4.0, -8.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (1.0, 2.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-4.0, 8.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (1.0, -2.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (4.0, -8.0, 0.0), "catmullrom"),
            ],
            "page_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 0.0, 5.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, 11.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 5.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "page_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 0.0, -5.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, -11.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, -5.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_arcane_sigil": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 72.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 180.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 288.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.8, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_crystal_pivot": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (0.0, 80.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 180.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 280.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
            ],
            "float_crystal_l": [
                ("position", 0.0, (0.0, -0.5, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.8, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, -0.5, 0.0), "catmullrom"),
            ],
            "float_crystal_r": [
                ("position", 0.0, (0.0, 0.8, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, -0.5, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.8, 0.0), "catmullrom"),
            ],
            "candle_wicks": [
                ("scale", 0.0, (1.0, 0.96, 1.0), "catmullrom"),
                ("scale", 0.8, (1.04, 1.12, 1.04), "catmullrom"),
                ("scale", 1.6, (0.96, 0.94, 0.96), "catmullrom"),
                ("scale", 2.4, (1.0, 0.96, 1.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        "activate", "once", 2.0,
        {
            "desk": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("position", 2.0, (0.0, 0.0, 0.0), "linear"),
            ],
            "float_spellbook": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.42, (0.0, 0.3, 0.0), "catmullrom"),
                ("position", 0.68, (0.0, 5.4, 0.0), "catmullrom"),
                ("position", 1.18, (0.0, 5.0, 0.0), "catmullrom"),
                ("position", 1.62, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (6.0, -14.0, 0.0), "catmullrom"),
                ("rotation", 0.72, (-18.0, 210.0, 0.0), "catmullrom"),
                ("rotation", 1.18, (-12.0, 330.0, 0.0), "catmullrom"),
                ("rotation", 1.62, (-2.0, 356.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 360.0, 0.0), "catmullrom"),
            ],
            "page_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 0.72, (0.0, 0.0, 28.0), "catmullrom"),
                ("rotation", 1.18, (0.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 1.62, (0.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "page_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 0.72, (0.0, 0.0, -28.0), "catmullrom"),
                ("rotation", 1.18, (0.0, 0.0, 16.0), "catmullrom"),
                ("rotation", 1.62, (0.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_arcane_sigil": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.42, (0.90, 0.90, 0.90), "catmullrom"),
                ("scale", 0.72, (1.46, 1.46, 1.46), "catmullrom"),
                ("scale", 1.25, (1.28, 1.28, 1.28), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, 30.0, 0.0), "catmullrom"),
                ("rotation", 0.80, (0.0, 480.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (0.0, 690.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
            ],
            "float_crystal_pivot": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, 25.0, 0.0), "catmullrom"),
                ("rotation", 0.82, (0.0, 460.0, 0.0), "catmullrom"),
                ("rotation", 1.42, (0.0, 685.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.42, (0.0, -0.3, 0.0), "catmullrom"),
                ("position", 0.78, (0.0, 3.6, 0.0), "catmullrom"),
                ("position", 1.40, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "candle_wicks": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.42, (0.92, 0.90, 0.92), "catmullrom"),
                ("scale", 0.75, (1.24, 1.42, 1.24), "catmullrom"),
                ("scale", 1.40, (1.08, 1.12, 1.08), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
        },
    )
    return asm


def _build_mimic_treasure_chest(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "mimic_treasure_chest",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("base", [8.0, 0.0, 8.0], parent="root")

    # 1. Hollow reinforced oak chest body + sculpted iron straps + golden lockplate (y=0.0..10.0)
    asm.add_cube("base", "floor", [0.0, 0.0, 2.0], [16.0, 2.0, 14.0], material="dark_oak", detail="wood_plank")
    asm.add_inflate_trim("base", "floor_gold_trim", [0.0, 0.0, 2.0], [16.0, 2.0, 14.0], inflate=0.16, material="royal_gold")
    asm.add_cube("base", "wall_front", [0.0, 2.1, 2.0], [16.0, 10.0, 3.6], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_back", [0.0, 2.1, 12.4], [16.0, 10.0, 14.0], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_left", [14.4, 2.1, 3.7], [16.0, 10.0, 12.3], material="oak_wood", detail="crate_panel")
    asm.add_cube("base", "wall_right", [0.0, 2.1, 3.7], [1.6, 10.0, 12.3], material="oak_wood", detail="crate_panel")

    # Forged iron corner guards & side ribs (strictly >= 0.8v thickness for zero UV distortion)
    asm.add_cube("base", "iron_fl", [-0.9, 0.0, 1.1], [1.5, 10.0, 1.9], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_fr", [14.5, 0.0, 1.1], [16.9, 10.0, 1.9], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_bl", [-0.9, 0.0, 14.1], [1.5, 10.0, 14.9], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_br", [14.5, 0.0, 14.1], [16.9, 10.0, 14.9], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_side_l", [16.1, 0.0, 2.0], [16.9, 10.0, 14.0], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_side_r", [-0.9, 0.0, 2.0], [-0.1, 10.0, 14.0], material="dark_steel", detail="armor_plate")
    asm.add_cube("base", "iron_mid_f", [6.8, 0.2, 1.1], [9.2, 6.0, 1.9], material="dark_steel")
    asm.add_cube("base", "lock_plate", [6.2, 6.1, 0.9], [9.8, 9.9, 1.9], material="royal_gold", detail="chest_lock")
    asm.add_cube(
        "base", "lock_gem", [7.5, 7.5, 0.05], [8.5, 8.5, 0.85],
        origin=[8.0, 8.0, 0.45], rotation=[0.0, 0.0, 45.0], material="crimson_glow",
    )

    # Lower serrated gleaming ivory mimic fangs along the front rim (cleanly staggered from upper fangs)
    for f_i, fx in enumerate((2.3, 4.7, 10.1, 12.5)):
        asm.add_cube(
            "base", f"low_fang_{f_i}", [fx, 10.15, 2.3], [fx + 1.0, 11.2, 3.2],
            origin=[fx + 0.5, 10.15, 2.75], rotation=[22.5, 0.0, 0.0], material="ivory",
        )

    # 2. Articulated 2-Bone Curled Crimson Mimic Tongue anchored cleanly at rear throat wall (z=12.32)
    asm.add_bone("tongue_base", [8.0, 9.6, 12.2], parent="base")
    asm.add_cube(
        "tongue_base", "tongue_seg_1", [6.6, 9.2, 6.2], [9.4, 10.2, 12.32],
        origin=[8.0, 9.7, 12.32], rotation=[0.0, 0.0, 0.0], material="shrine_vermilion",
    )
    asm.add_bone("tongue_tip", [8.0, 9.7, 6.0], parent="tongue_base")
    asm.add_cube(
        "tongue_tip", "tongue_seg_2", [6.9, 9.3, 3.8], [9.1, 10.2, 5.95],
        origin=[8.0, 9.75, 5.95], rotation=[22.5, 0.0, 0.0], material="crimson_cloth",
    )

    # 3. Overflowing Gold Coins, Ruby/Emerald/Amethyst Gems & Ambush Coin Burst
    asm.add_bone("treasure", [8.0, 6.0, 8.0], parent="base")
    asm.add_cube("treasure", "coin_mound_a", [2.0, 2.1, 4.0], [14.0, 5.7, 12.0], material="royal_gold")
    asm.add_cube("treasure", "coin_mound_b", [4.4, 5.8, 5.4], [11.6, 7.0, 10.6], material="gold_glow")
    asm.add_cube(
        "treasure", "gem_ruby_l", [4.6, 7.1, 5.8], [6.2, 8.6, 7.4],
        origin=[5.4, 7.85, 6.6], rotation=[0.0, 45.0, 0.0], material="crimson_glow",
    )
    asm.add_cube(
        "treasure", "gem_emerald_r", [9.8, 7.1, 5.8], [11.4, 8.6, 7.4],
        origin=[10.6, 7.85, 6.6], rotation=[0.0, 45.0, 0.0], material="emerald_glow",
    )
    asm.add_cube(
        "treasure", "gem_amethyst_b", [7.1, 7.1, 9.7], [8.9, 8.8, 11.5],
        origin=[8.0, 7.95, 10.6], rotation=[0.0, 45.0, 0.0], material="amethyst_glow",
    )
    asm.add_cube(
        "treasure", "coin_stack_l", [2.1, 5.9, 8.6], [3.7, 8.2, 10.2],
        origin=[2.9, 7.05, 9.4], rotation=[0.0, 22.5, 0.0], material="gold",
    )
    asm.add_cube(
        "treasure", "coin_stack_r", [12.3, 5.9, 8.6], [13.9, 8.2, 10.2],
        origin=[13.1, 7.05, 9.4], rotation=[0.0, -22.5, 0.0], material="gold",
    )

    # Bursting gold coins bone cleanly hovering above gems (float_ prefix = airborne burst, scale=0 in idle)
    asm.add_bone("float_coin_burst", [8.0, 10.2, 8.4], parent="treasure")
    for c_i, (cx, cy, cz, cang) in enumerate((
        (4.2, 9.4, 8.2, 22.5),
        (11.8, 9.4, 8.2, -22.5),
        (8.0, 10.35, 9.6, 45.0),
    )):
        asm.add_cube(
            "float_coin_burst", f"burst_coin_{c_i}", [cx - 0.6, cy, cz - 0.6], [cx + 0.6, cy + 1.0, cz + 0.6],
            origin=[cx, cy + 0.5, cz], rotation=[0.0, cang, 0.0], material="gold_glow",
        )

    # 4. Articulated Hinged Domed Oak & Iron Lid resting slightly ajar (+18 deg) anchored at hinge pin y=10.15!
    asm.add_bone("lid", [8.0, 10.15, 14.0], parent="base", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("lid", "hinge_knuckle_l", [11.6, 10.08, 12.6], [13.4, 11.52, 14.0], material="royal_gold")
    asm.add_cube("lid", "hinge_knuckle_r", [2.6, 10.08, 12.6], [4.4, 11.52, 14.0], material="royal_gold")
    asm.add_cube("lid", "lid_main", [0.0, 11.6, 2.0], [16.0, 14.8, 14.0], material="oak_wood", detail="wood_plank")
    asm.add_cube("lid", "lid_dome", [0.8, 14.9, 3.6], [15.2, 17.0, 12.4], material="oak_wood", detail="wood_plank")
    asm.add_cube(
        "lid", "lid_bevel_f", [0.8, 14.9, 1.9], [15.2, 16.3, 3.1],
        origin=[8.0, 14.9, 3.1], rotation=[22.5, 0.0, 0.0], material="dark_oak",
    )
    asm.add_cube(
        "lid", "lid_bevel_b", [0.8, 14.9, 12.9], [15.2, 16.3, 14.1],
        origin=[8.0, 14.9, 12.9], rotation=[-22.5, 0.0, 0.0], material="dark_oak",
    )
    asm.add_cube("lid", "lid_band_l", [16.1, 11.6, 2.0], [16.9, 14.8, 14.0], material="dark_steel")
    asm.add_cube("lid", "lid_band_r", [-0.9, 11.6, 2.0], [-0.1, 14.8, 14.0], material="dark_steel")
    asm.add_cube("lid", "lid_strap_l", [15.3, 14.9, 3.6], [16.1, 17.0, 12.4], material="dark_steel")
    asm.add_cube("lid", "lid_strap_r", [-0.1, 14.9, 3.6], [0.7, 17.0, 12.4], material="dark_steel")
    asm.add_cube("lid", "lid_crest_top", [1.0, 17.1, 6.8], [15.0, 18.0, 9.2], material="royal_gold")
    asm.add_cube("lid", "lid_clasp_top", [6.4, 11.6, 0.9], [9.6, 13.8, 1.9], material="royal_gold")
    # Twin sinister glowing mimic eyes beneath lid brow
    asm.add_cube(
        "lid", "mimic_eye_l", [10.4, 12.6, 0.9], [12.4, 13.8, 1.85],
        origin=[11.4, 13.2, 1.4], rotation=[0.0, 0.0, -22.5], material="magma_glow",
    )
    asm.add_cube(
        "lid", "mimic_eye_r", [3.6, 12.6, 0.9], [5.6, 13.8, 1.85],
        origin=[4.6, 13.2, 1.4], rotation=[0.0, 0.0, 22.5], material="magma_glow",
    )
    # Upper serrated ivory fangs hanging cleanly beneath lid front edge (staggered between lower fangs!)
    for f_i, fx in enumerate((1.0, 3.5, 11.3, 13.8)):
        asm.add_cube(
            "lid", f"up_fang_{f_i}", [fx, 10.35, 2.3], [fx + 0.95, 11.4, 3.2],
            origin=[fx + 0.48, 11.4, 2.75], rotation=[-22.5, 0.0, 0.0], material="ivory",
        )

    # Proper 5 Mimic Animations: idle, walk (bouncy chest hop), attack (wide-jaw snap + coin burst), skill_cast, death
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "base": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 1.0, (1.02, 0.98, 1.02), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "lid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.05, (-2.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (-16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tongue_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (8.0, 6.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_coin_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
            ],
        },
    )
    asm.add_animation(
        "walk", "loop", 1.2,
        {
            "base": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.22, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.52, (0.0, 4.4, -1.2), "catmullrom"),
                ("position", 0.84, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.22, (4.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.52, (-12.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 0.84, (4.0, 0.0, -3.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.22, (1.10, 0.88, 1.10), "catmullrom"),
                ("scale", 0.52, (0.94, 1.12, 0.94), "catmullrom"),
                ("scale", 0.88, (1.08, 0.90, 1.08), "catmullrom"),
                ("scale", 1.2, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "lid": [
                ("rotation", 0.0, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (-38.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.86, (-4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-6.0, 0.0, 0.0), "catmullrom"),
            ],
            "tongue_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_coin_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 1.2, (0.0, 0.0, 0.0), "linear"),
            ],
        },
    )
    asm.add_animation(
        "attack", "once", 1.8,
        {
            "base": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.36, (0.0, 0.0, 1.2), "catmullrom"),
                ("position", 0.62, (0.0, 3.6, -2.8), "catmullrom"),
                ("position", 0.92, (0.0, 0.0, -1.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.36, (1.12, 0.86, 1.12), "catmullrom"),
                ("scale", 0.62, (0.94, 1.14, 0.94), "catmullrom"),
                ("scale", 0.92, (1.08, 0.92, 1.08), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "lid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.38, (-76.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.64, (-84.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.88, (2.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.20, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tongue_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (38.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.72, (48.0, 14.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (10.0, -8.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tongue_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (-34.0, 16.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (28.0, -18.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "treasure": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.55, (1.04, 1.12, 1.04), "catmullrom"),
                ("scale", 1.15, (1.02, 1.06, 1.02), "catmullrom"),
                ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "float_coin_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.42, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.70, (1.35, 1.35, 1.35), "catmullrom"),
                ("scale", 1.22, (1.10, 1.10, 1.10), "catmullrom"),
                ("scale", 1.55, (0.0, 0.0, 0.0), "linear"),
                ("scale", 1.8, (0.0, 0.0, 0.0), "linear"),
                ("position", 0.42, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.82, (0.0, 6.2, -1.6), "catmullrom"),
                ("position", 1.45, (0.0, 2.0, -2.4), "catmullrom"),
                ("rotation", 0.42, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.55, (0.0, 360.0, 0.0), "linear"),
            ],
        },
    )
    asm.add_animation(
        "skill_cast", "once", 2.0,
        {
            "lid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (-64.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (-64.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "treasure": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.70, (0.0, 3.0, 0.0), "catmullrom"),
                ("position", 1.35, (0.0, 3.0, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "float_coin_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.45, (1.25, 1.25, 1.25), "catmullrom"),
                ("scale", 1.45, (1.25, 1.25, 1.25), "catmullrom"),
                ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 4.8, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 2.0, (0.0, 360.0, 0.0), "linear"),
            ],
        },
    )
    asm.add_animation(
        "death", "hold_on_last_frame", 1.4,
        {
            "base": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.45, (1.08, 0.90, 1.08), "catmullrom"),
                ("scale", 1.0, (1.12, 0.84, 1.12), "catmullrom"),
                ("scale", 1.4, (1.12, 0.84, 1.12), "linear"),
            ],
            "lid": [
                ("rotation", 0.0, (-42.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "linear"),
            ],
            "float_coin_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 1.4, (0.0, 0.0, 0.0), "linear"),
            ],
        },
    )
    return asm


def _build_royal_dragon_throne(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = StudioAssembler(
        "royal_dragon_throne",
        accent_material="royal_gold",
        gem_material="magma_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("throne", [8.0, 0.0, 8.0], parent="root")

    # Stepped obsidian dais firmly planted at y=0.0 with angled gilded corner clasps
    asm.add_cube("throne", "dais_low", [-4.5, 0.0, -2.5], [20.5, 2.2, 17.5], material="basalt", detail="pedestal_stone")
    asm.add_cube("throne", "dais_high", [-1.8, 2.25, 0.2], [17.8, 4.4, 16.2], material="obsidian", detail="pedestal_stone")
    asm.add_cube("throne", "carpet_runner", [3.0, 2.25, -2.5], [13.0, 2.75, 0.12], material="crimson_cloth")
    for ctag, dx, dz, ang in (("fl", 19.2, -1.2, 45.0), ("fr", -3.2, -1.2, 45.0)):
        asm.add_cube(
            "throne", f"dais_clasp_{ctag}", [dx - 0.9, 2.28, dz - 0.9], [dx + 0.9, 3.3, dz + 0.9],
            origin=[dx, 2.79, dz], rotation=[0.0, ang, 0.0], material="royal_gold",
        )

    # Seat & Plush Velvet Cushion + Positive Inflate Gold Trim
    asm.add_cube("throne", "seat_base", [1.2, 4.65, 3.0], [14.8, 9.4, 14.8], material="obsidian", detail="armor_plate")
    asm.add_inflate_trim("throne", "seat_trim_shell", [1.2, 4.65, 3.0], [14.8, 9.4, 14.8], inflate=0.18, material="royal_gold")
    asm.add_cube("throne", "seat_cushion", [2.0, 9.65, 3.4], [14.0, 11.7, 12.8], material="velvet")
    asm.add_cube("throne", "seat_trim_f", [1.6, 9.2, 2.05], [14.4, 10.6, 2.75], material="royal_gold")

    # Gilded Armrests with angled dragon-claw finials (+-22.5 deg vanilla valid)
    for tag, x0, x1, sgn in (("l", 15.1, 17.8, 1.0), ("r", -1.8, 0.9, -1.0)):
        cx = 0.5 * (x0 + x1)
        asm.add_cube("throne", f"arm_post_{tag}", [x0, 4.45, 3.0], [x1, 14.4, 14.8], material="obsidian", detail="armor_plate")
        asm.add_cube("throne", f"arm_cap_{tag}", [x0 - 0.2, 14.45, 2.4], [x1 + 0.2, 16.0, 15.0], material="royal_gold")
        asm.add_cube(
            "throne", f"arm_finial_{tag}", [x0 + 0.15, 16.6, 2.1], [x1 - 0.15, 19.0, 4.7],
            origin=[cx, 16.6, 3.4], rotation=[22.5, 0.0, 0.0], material="royal_gold",
        )

    # High-backed Obsidian & Gold Throne Frame + Angled Dragon Wing Scrolls & Horns
    asm.add_cube("throne", "back_slab", [1.4, 9.65, 13.0], [14.6, 26.2, 15.2], material="obsidian", detail="armor_plate")
    asm.add_cube("throne", "back_velvet", [2.6, 11.8, 11.9], [13.4, 25.0, 12.92], material="velvet")
    asm.add_cube("throne", "pillar_l", [14.8, 16.1, 12.4], [17.3, 27.6, 15.4], material="royal_gold", detail="rune_pillar")
    asm.add_cube("throne", "pillar_r", [-1.3, 16.1, 12.4], [1.2, 27.6, 15.4], material="royal_gold", detail="rune_pillar")
    # Swept angled dragon-wing scroll brackets on backrest flanks
    asm.add_cube(
        "throne", "wing_scroll_l", [17.45, 21.0, 13.1], [20.6, 25.8, 14.7],
        origin=[17.45, 21.0, 13.9], rotation=[0.0, 0.0, -22.5], material="obsidian", detail="armor_plate",
    )
    asm.add_cube(
        "throne", "wing_scroll_r", [-4.6, 21.0, 13.1], [-1.45, 25.8, 14.7],
        origin=[-1.45, 21.0, 13.9], rotation=[0.0, 0.0, 22.5], material="obsidian", detail="armor_plate",
    )
    asm.add_cube("throne", "crest_base", [1.4, 26.28, 12.6], [14.6, 28.0, 15.2], material="royal_gold")
    asm.add_cube(
        "throne", "crest_horn_l", [11.2, 28.6, 13.0], [14.0, 31.8, 14.8],
        origin=[12.6, 28.6, 13.9], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cube(
        "throne", "crest_horn_r", [2.0, 28.6, 13.0], [4.8, 31.8, 14.8],
        origin=[3.4, 28.6, 13.9], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cube(
        "throne", "crest_gem", [6.8, 25.6, 11.4], [9.2, 28.0, 12.45],
        origin=[8.0, 26.8, 11.9], rotation=[0.0, 0.0, 45.0], material="crimson_glow", detail="magma_core",
    )

    # Hovering Royal Rune Crystal seated inside crown arch (strictly <= 31.8v for MC JSON)
    asm.add_bone("float_rune_crystal", [8.0, 29.8, 13.9], parent="throne")
    asm.add_cube(
        "float_rune_crystal", "rune_crystal_core", [6.85, 28.8, 12.75], [9.15, 31.1, 15.05],
        origin=[8.0, 29.95, 13.9], rotation=[0.0, 45.0, 0.0], material="magma_glow", detail="magma_core",
    )

    # Twin Flanking Braziers with ambient structural ember bones (grounded sockets, 0 VFX leak)
    for tag, bx in (("l", 20.0), ("r", -4.0)):
        asm.add_cube("throne", f"braz_ped_{tag}", [bx - 1.3, 2.25, 2.0], [bx + 1.3, 9.8, 4.6], material="dark_steel")
        asm.add_cube("throne", f"braz_bowl_{tag}", [bx - 2.1, 9.85, 1.2], [bx + 2.1, 12.0, 5.4], material="dark_steel", detail="armor_trim")
        asm.add_cube("throne", f"braz_coal_{tag}", [bx - 1.4, 12.05, 1.9], [bx + 1.4, 13.4, 4.7], material="ruby_glass")
        asm.add_bone(f"brazier_ember_{tag}", [bx, 13.3, 3.3], parent="throne")
        asm.add_cube(
            f"brazier_ember_{tag}", f"braz_tip_{tag}", [bx - 0.85, 13.45, 2.45], [bx + 0.85, 15.85, 4.15],
            origin=[bx, 14.65, 3.3], rotation=[0.0, 45.0, 0.0], material="fire_mid",
        )

    # Socketed Swaying Royal Back Banner (0.05v clearance from crest_base for 0 OBB overlap AND 0 detached gap!)
    asm.add_bone("banner", [8.0, 26.8, 15.25], parent="throne")
    asm.add_cube("banner", "banner_mount_l", [11.6, 26.3, 15.25], [13.2, 27.3, 16.0], material="royal_gold")
    asm.add_cube("banner", "banner_mount_r", [2.8, 26.3, 15.25], [4.4, 27.3, 16.0], material="royal_gold")
    asm.add_cube("banner", "banner_rod", [2.0, 26.2, 16.05], [14.0, 27.4, 17.15], material="royal_gold")
    asm.add_cube("banner", "banner_cloth", [3.2, 11.4, 16.25], [12.8, 26.15, 17.0], material="crimson_cloth", detail="armor_trim")
    asm.add_cube("banner", "banner_trim", [3.2, 9.8, 16.25], [12.8, 11.35, 17.0], material="royal_gold")
    asm.add_cutout_plane(
        "banner", "banner_hem_tatter", [3.4, 6.2, 16.6], [12.6, 9.75, 16.6],
        plane_axis="z", profile="tattered_shroud", material="crimson_cloth", thickness=0.05,
    )

    # Burst VFX Royal Crest Flare (excluded from MC JSON; scale=[0,0,0] in idle, pulses in attack/activate)
    asm.add_bone("vfx_royal_flare", [8.0, 29.8, 13.9], parent="throne")
    asm.add_cutout_plane(
        "vfx_royal_flare", "flare_arc_a", [1.5, 25.0, 10.6], [14.5, 34.5, 10.6],
        plane_axis="z", profile="solar_halo_arc", material="gold_glow", emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_royal_flare", "flare_arc_b", [2.5, 26.0, 17.6], [13.5, 34.0, 17.6],
        plane_axis="z", profile="vortex_flame_plume", material="magma_glow", flip_u=True, emissive_tip=True, thickness=0.05,
    )

    # Grounded Idle Animation: root & throne 100% locked flat on floor; gentle breeze, rune hover, brazier flicker
    idle_banner = []
    idle_rune = []
    idle_bl = []
    idle_br = []
    for i in range(9):
        u = i / 8.0
        t = round(u * 2.4, 4)
        s = math.sin(2.0 * math.pi * u)
        c = math.cos(2.0 * math.pi * u)
        idle_banner.append(("rotation", t, (5.5 + 3.5 * s, 0.0, 1.2 * c), "catmullrom"))
        idle_rune.append(("position", t, (0.0, 0.55 * s, 0.0), "catmullrom"))
        idle_rune.append(("rotation", t, (0.0, 360.0 * u, 0.0), "catmullrom"))
        idle_bl.append(("scale", t, (1.0 + 0.06 * s, 1.0 + 0.14 * s, 1.0 + 0.06 * s), "catmullrom"))
        idle_br.append(("scale", t, (1.0 - 0.06 * s, 1.0 - 0.14 * s, 1.0 - 0.06 * s), "catmullrom"))

    asm.add_animation(
        "idle", "loop", 2.4,
        {
            "banner": idle_banner,
            "float_rune_crystal": idle_rune,
            "brazier_ember_l": idle_bl,
            "brazier_ember_r": idle_br,
            "vfx_royal_flare": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.4, (0, 0, 0), "linear")],
        },
    )

    # Grounded Activate / Action Animation: throne stays rock-solid flat on ground; royal flame surge & rune pulse!
    act_banner = [
        ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.25, (2.0, 0.0, -1.5), "catmullrom"),
        ("rotation", 0.50, (24.0, 0.0, 3.5), "catmullrom"),
        ("rotation", 0.78, (18.0, 0.0, -2.5), "catmullrom"),
        ("rotation", 1.12, (22.0, 0.0, 2.0), "catmullrom"),
        ("rotation", 1.50, (9.0, 0.0, -1.0), "catmullrom"),
        ("rotation", 2.0, (4.0, 0.0, 0.0), "catmullrom"),
    ]
    act_rune = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 0.28, (0.0, -0.35, 0.0), "catmullrom"),
        ("position", 0.56, (0.0, 1.85, 0.0), "catmullrom"),
        ("position", 1.05, (0.0, 1.35, 0.0), "catmullrom"),
        ("position", 1.55, (0.0, 0.45, 0.0), "catmullrom"),
        ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.35, (0.0, 45.0, 0.0), "catmullrom"),
        ("rotation", 0.85, (0.0, 405.0, 0.0), "catmullrom"),
        ("rotation", 1.40, (0.0, 640.0, 0.0), "catmullrom"),
        ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
    ]
    act_bl = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 0.30, (0.92, 0.88, 0.92), "catmullrom"),
        ("scale", 0.58, (1.28, 1.62, 1.28), "catmullrom"),
        ("scale", 1.10, (1.16, 1.38, 1.16), "catmullrom"),
        ("scale", 1.55, (1.04, 1.10, 1.04), "catmullrom"),
        ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    act_br = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 0.35, (0.94, 0.90, 0.94), "catmullrom"),
        ("scale", 0.65, (1.28, 1.62, 1.28), "catmullrom"),
        ("scale", 1.18, (1.16, 1.38, 1.16), "catmullrom"),
        ("scale", 1.60, (1.04, 1.10, 1.04), "catmullrom"),
        ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    act_vfx = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("scale", 0.32, (0.0, 0.0, 0.0), "linear"),
        ("scale", 0.56, (1.16, 1.16, 1.16), "catmullrom"),
        ("scale", 1.18, (1.04, 1.04, 1.04), "catmullrom"),
        ("scale", 1.52, (0.0, 0.0, 0.0), "linear"),
        ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
    ]
    asm.add_animation(
        "activate", "once", 2.0,
        {
            "banner": act_banner,
            "float_rune_crystal": act_rune,
            "brazier_ember_l": act_bl,
            "brazier_ember_r": act_br,
            "vfx_royal_flare": act_vfx,
        },
    )
    return asm


def _build_starlight_berry_stage(stage: int, palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    st = max(0, min(3, int(stage)))
    asm = StudioAssembler(
        f"starlight_berry_crop_stage_{st}",
        accent_material="royal_gold",
        gem_material="star_berry",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    cx, cz = 8.0, 8.0
    asm.add_bone("root", [cx, 0.0, cz])

    # Lush garden soil & moss loam bed (grounded at y=0.0, high contrast rim stones)
    asm.add_bone("soil_bed", [cx, 0.0, cz], parent="root")
    asm.add_cube("soil_bed", "soil_base", [1.0, 0.0, 1.0], [15.0, 1.55, 15.0], material="soil", detail="pedestal_stone")
    asm.add_cube("soil_bed", "moss_loam", [2.6, 1.6, 2.6], [13.4, 2.15, 13.4], material="moss_foliage")
    asm.add_cube("soil_bed", "pebble_nw", [1.2, 1.6, 1.2], [2.5, 2.25, 2.5], material="basalt")
    asm.add_cube("soil_bed", "pebble_se", [13.5, 1.6, 13.5], [14.8, 2.25, 14.8], material="basalt")

    asm.add_bone("plant", [cx, 2.2, cz], parent="root")
    if st == 0:
        asm.add_cube("plant", "sprout_stem", [7.3, 2.22, 7.3], [8.7, 5.4, 8.7], material="stem_green")
        asm.add_cube(
            "plant", "cotyl_l", [8.8, 3.8, 6.8], [12.0, 4.6, 9.2],
            origin=[8.8, 4.2, 8.0], rotation=[0.0, 0.0, 22.5], material="leaf_green",
        )
        asm.add_cube(
            "plant", "cotyl_r", [4.0, 3.8, 6.8], [7.2, 4.6, 9.2],
            origin=[7.2, 4.2, 8.0], rotation=[0.0, 0.0, -22.5], material="leaf_green",
        )
        asm.add_cube(
            "plant", "star_seed_bud", [7.15, 5.5, 7.15], [8.85, 7.2, 8.85],
            origin=[8.0, 6.35, 8.0], rotation=[0.0, 45.0, 0.0], material="azure_silk",
        )
    elif st == 1:
        asm.add_cube("plant", "stem_s1", [7.1, 2.22, 7.1], [8.9, 8.6, 8.9], material="oak_wood")
        asm.add_cube(
            "plant", "leaf_n", [5.8, 3.0, 2.0], [10.2, 3.8, 6.8],
            origin=[8.0, 3.4, 6.8], rotation=[22.5, 0.0, 0.0], material="leaf_green",
        )
        asm.add_cube(
            "plant", "leaf_s", [5.8, 3.0, 9.2], [10.2, 3.8, 14.0],
            origin=[8.0, 3.4, 9.2], rotation=[-22.5, 0.0, 0.0], material="leaf_green",
        )
        asm.add_cube(
            "plant", "leaf_e", [9.2, 4.4, 5.8], [14.0, 5.2, 10.2],
            origin=[9.2, 4.8, 8.0], rotation=[0.0, 0.0, 22.5], material="bamboo_green",
        )
        asm.add_cube(
            "plant", "leaf_w", [2.0, 4.4, 5.8], [6.8, 5.2, 10.2],
            origin=[6.8, 4.8, 8.0], rotation=[0.0, 0.0, -22.5], material="bamboo_green",
        )
        asm.add_cube(
            "plant", "upper_leaf_l", [9.25, 7.2, 6.8], [12.5, 8.1, 9.2],
            origin=[9.25, 7.65, 8.0], rotation=[0.0, 0.0, 22.5], material="leaf_green",
        )
        asm.add_cube(
            "plant", "upper_leaf_r", [3.5, 7.2, 6.8], [6.75, 8.1, 9.2],
            origin=[6.75, 7.65, 8.0], rotation=[0.0, 0.0, -22.5], material="leaf_green",
        )
        asm.add_cube(
            "plant", "bud_crown", [6.9, 8.7, 6.9], [9.1, 10.9, 9.1],
            origin=[8.0, 9.8, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
        )
    elif st == 2:
        asm.add_cube("plant", "stem_s2", [6.9, 2.22, 6.9], [9.1, 7.6, 9.1], material="oak_wood")
        # Splayed basal leaf rosette (+-22.5 deg)
        asm.add_cube("plant", "base_leaf_n", [5.2, 2.9, 1.2], [10.8, 3.7, 6.6], origin=[8.0, 3.3, 6.6], rotation=[22.5, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("plant", "base_leaf_s", [5.2, 2.9, 9.4], [10.8, 3.7, 14.8], origin=[8.0, 3.3, 9.4], rotation=[-22.5, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("plant", "base_leaf_e", [9.4, 4.3, 5.2], [14.8, 5.1, 10.8], origin=[9.4, 4.7, 8.0], rotation=[0.0, 0.0, 22.5], material="leaf_green")
        asm.add_cube("plant", "base_leaf_w", [1.2, 4.3, 5.2], [6.6, 5.1, 10.8], origin=[6.6, 4.7, 8.0], rotation=[0.0, 0.0, -22.5], material="leaf_green")
        # Sculpted mid canopy sprays
        asm.add_cube("plant", "mid_hub", [5.2, 7.7, 5.2], [10.8, 12.2, 10.8], material="leaf_green")
        asm.add_cube("plant", "spray_n", [5.6, 8.6, 2.6], [10.4, 12.4, 5.0], origin=[8.0, 8.6, 5.0], rotation=[-22.5, 0.0, 0.0], material="bamboo_green")
        asm.add_cube("plant", "spray_s", [5.6, 8.6, 11.0], [10.4, 12.4, 13.4], origin=[8.0, 8.6, 11.0], rotation=[22.5, 0.0, 0.0], material="bamboo_green")
        asm.add_cube("plant", "spray_e", [11.0, 8.6, 5.6], [13.4, 12.4, 10.4], origin=[11.0, 8.6, 8.0], rotation=[0.0, 0.0, -22.5], material="stem_green")
        asm.add_cube("plant", "spray_w", [2.6, 8.6, 5.6], [5.0, 12.4, 10.4], origin=[5.0, 8.6, 8.0], rotation=[0.0, 0.0, 22.5], material="stem_green")
        # 4 budding starlight berries
        for btag, bx, by, bz in (("n", 8.0, 13.4, 4.6), ("s", 8.0, 13.4, 11.4), ("e", 11.4, 13.4, 8.0), ("w", 4.6, 13.4, 8.0)):
            asm.add_cube(
                "plant", f"bud_berry_{btag}", [bx - 0.85, by - 0.85, bz - 0.85], [bx + 0.85, by + 0.85, bz + 0.85],
                origin=[bx, by, bz], rotation=[0.0, 45.0, 0.0], material="azure_silk",
            )
        asm.add_cube("plant", "crown_bud", [6.8, 12.3, 6.8], [9.2, 14.7, 9.2], origin=[8.0, 13.5, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold")
    else:
        # Stage 3: Lush Multi-Tiered Flowering Starlight Berry Bush (organic angled foliage + crystal berries + gold star crest!)
        asm.add_cube("plant", "rosette_hub", [6.4, 2.22, 6.4], [9.6, 2.8, 9.6], material="moss_foliage")
        asm.add_cube("plant", "rosette_n", [4.6, 2.75, 0.6], [11.4, 3.55, 6.3], origin=[8.0, 3.15, 6.3], rotation=[22.5, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("plant", "rosette_s", [4.6, 2.75, 9.7], [11.4, 3.55, 15.4], origin=[8.0, 3.15, 9.7], rotation=[-22.5, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("plant", "rosette_e", [9.7, 4.45, 4.8], [15.4, 5.25, 11.2], origin=[9.7, 4.85, 8.0], rotation=[0.0, 0.0, 22.5], material="leaf_green")
        asm.add_cube("plant", "rosette_w", [0.6, 4.45, 4.8], [6.3, 5.25, 11.2], origin=[6.3, 4.85, 8.0], rotation=[0.0, 0.0, -22.5], material="leaf_green")

        # Articulated woody berry-vine trunk with concentric gilded moss collar
        asm.add_bone("stem_main", [cx, 2.85, cz], parent="plant")
        asm.add_cube("stem_main", "trunk_low", [6.85, 2.85, 6.85], [9.15, 6.8, 9.15], material="oak_wood")
        asm.add_cube("stem_main", "trunk_collar_base", [6.85, 7.08, 6.85], [9.15, 8.4, 9.15], material="oak_wood")
        asm.add_inflate_trim("stem_main", "trunk_gold_collar", [6.85, 7.08, 6.85], [9.15, 8.4, 9.15], inflate=0.18, material="royal_gold")

        # Sculpted Multi-Tier Bush Canopy (cardinal +-22.5/45 deg sprays + intercardinal 45 deg sprays)
        asm.add_bone("canopy_mid", [cx, 8.65, cz], parent="stem_main")
        asm.add_cube("canopy_mid", "canopy_core", [5.3, 8.68, 5.3], [10.7, 13.4, 10.7], material="leaf_green")

        # Lower splayed botanical boughs (+-45 deg outward, cleanly clear of diagonal tufts & berries)
        asm.add_cube("canopy_mid", "bough_n", [6.0, 8.9, 3.8], [10.0, 13.8, 4.9], origin=[8.0, 8.9, 4.9], rotation=[-45.0, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("canopy_mid", "bough_s", [6.0, 8.9, 11.1], [10.0, 13.8, 12.2], origin=[8.0, 8.9, 11.1], rotation=[45.0, 0.0, 0.0], material="moss_foliage")
        asm.add_cube("canopy_mid", "bough_e", [11.1, 8.9, 6.0], [12.2, 13.8, 10.0], origin=[11.1, 8.9, 8.0], rotation=[0.0, 0.0, -45.0], material="moss_foliage")
        asm.add_cube("canopy_mid", "bough_w", [3.8, 8.9, 6.0], [4.9, 13.8, 10.0], origin=[4.9, 8.9, 8.0], rotation=[0.0, 0.0, 45.0], material="moss_foliage")

        # Upper cupped foliage sprays (+-22.5 deg cleanly above canopy_core)
        asm.add_cube("canopy_mid", "frond_n", [6.1, 13.5, 4.5], [9.9, 16.9, 5.5], origin=[8.0, 13.5, 5.5], rotation=[-22.5, 0.0, 0.0], material="bamboo_green")
        asm.add_cube("canopy_mid", "frond_s", [6.1, 13.5, 10.5], [9.9, 16.9, 11.5], origin=[8.0, 13.5, 10.5], rotation=[22.5, 0.0, 0.0], material="bamboo_green")
        asm.add_cube("canopy_mid", "frond_e", [10.5, 13.5, 6.1], [11.5, 16.9, 9.9], origin=[10.5, 13.5, 8.0], rotation=[0.0, 0.0, -22.5], material="bamboo_green")
        asm.add_cube("canopy_mid", "frond_w", [4.5, 13.5, 6.1], [5.5, 16.9, 9.9], origin=[5.5, 13.5, 8.0], rotation=[0.0, 0.0, 22.5], material="bamboo_green")

        # Diagonal intercardinal foliage tufts + faceted 45-deg Starlight Berries with gilded calyx caps!
        diag_specs = [
            ("ne", 12.2, 3.8, -45.0, "star_berry"),
            ("nw", 3.8, 3.8, 45.0, "azure_silk"),
            ("se", 12.2, 12.2, 45.0, "azure_silk"),
            ("sw", 3.8, 12.2, -45.0, "star_berry"),
        ]
        for ctag, dx, dz, yang, bmat in diag_specs:
            asm.add_cube(
                "canopy_mid", f"diag_leaf_{ctag}", [dx - 1.25, 9.2, dz - 0.50], [dx + 1.25, 12.5, dz + 0.50],
                origin=[dx, 10.85, dz], rotation=[0.0, yang, 0.0], material="stem_green",
            )
            asm.add_cube(
                "canopy_mid", f"berry_diag_{ctag}", [dx - 0.90, 12.75, dz - 0.90], [dx + 0.90, 14.55, dz + 0.90],
                origin=[dx, 13.65, dz], rotation=[0.0, yang, 0.0], material=bmat,
                detail="magma_core" if bmat == "star_berry" else "default",
            )
            asm.add_cube(
                "canopy_mid", f"calyx_diag_{ctag}", [dx - 0.60, 14.65, dz - 0.60], [dx + 0.60, 15.30, dz + 0.60],
                origin=[dx, 14.98, dz], rotation=[0.0, yang, 0.0], material="royal_gold",
            )

        # Front & side hero hanging starlight berries (faceted 45 deg, high chroma contrast)
        for btag, bx, by, bz, bmat in (
            ("front_n", 8.0, 13.6, 1.9, "star_berry"),
            ("front_s", 8.0, 13.6, 14.1, "star_berry"),
            ("side_e", 14.1, 13.6, 8.0, "azure_silk"),
            ("side_w", 1.9, 13.6, 8.0, "azure_silk"),
        ):
            asm.add_cube(
                "canopy_mid", f"berry_{btag}", [bx - 0.90, by - 0.90, bz - 0.90], [bx + 0.90, by + 0.90, bz + 0.90],
                origin=[bx, by, bz], rotation=[0.0, 45.0, 0.0], material=bmat,
                detail="magma_core" if bmat == "star_berry" else "default",
            )

        # Delicate alpha-cutout luminous blossom sprigs flanking crown cleanly
        asm.add_cutout_plane(
            "canopy_mid", "blossom_sprig_a", [5.6, 13.6, 6.7], [10.4, 15.4, 6.7],
            plane_axis="z", profile="sakura_blossom_sprig", material="cyan_glow", emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            "canopy_mid", "blossom_sprig_b", [5.6, 13.6, 9.3], [10.4, 15.4, 9.3],
            plane_axis="z", profile="sakura_blossom_sprig", material="gold_glow", flip_u=True, emissive_tip=True, thickness=0.05,
        )

        # Radiant Golden Star-Blossom Crown + Hovering Starlight Gem
        asm.add_bone("crown_blossom", [cx, 15.6, cz], parent="canopy_mid")
        asm.add_cube("crown_blossom", "star_petal_n", [7.1, 15.8, 5.4], [8.9, 17.6, 6.4], origin=[8.0, 15.8, 6.4], rotation=[-45.0, 0.0, 0.0], material="royal_gold")
        asm.add_cube("crown_blossom", "star_petal_s", [7.1, 15.8, 9.6], [8.9, 17.6, 10.6], origin=[8.0, 15.8, 9.6], rotation=[45.0, 0.0, 0.0], material="royal_gold")
        asm.add_cube("crown_blossom", "star_petal_e", [9.6, 15.8, 7.1], [10.6, 17.6, 8.9], origin=[9.6, 15.8, 8.0], rotation=[0.0, 0.0, -45.0], material="royal_gold")
        asm.add_cube("crown_blossom", "star_petal_w", [5.4, 15.8, 7.1], [6.4, 17.6, 8.9], origin=[6.4, 15.8, 8.0], rotation=[0.0, 0.0, 45.0], material="royal_gold")
        asm.add_cube(
            "crown_blossom", "star_blossom_core", [6.8, 17.4, 6.8], [9.2, 19.8, 9.2],
            origin=[8.0, 18.6, 8.0], rotation=[0.0, 0.0, 45.0], material="gold_glow", detail="magma_core",
        )
        asm.add_cube(
            "crown_blossom", "star_mote_l", [4.8, 18.8, 7.5], [5.8, 19.8, 8.5],
            origin=[5.3, 19.3, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
        )
        asm.add_cube(
            "crown_blossom", "star_mote_r", [10.2, 19.2, 7.5], [11.2, 20.2, 8.5],
            origin=[10.7, 19.7, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
        )

        # Harvest Burst VFX Halo (excluded from MC JSON, strictly scale=[0,0,0] outside harvest_burst)
        asm.add_bone("vfx_harvest_halo", [cx, 20.8, cz], parent="crown_blossom")
        asm.add_cutout_plane(
            "vfx_harvest_halo", "harvest_halo_plane", [cx - 5.4, 20.8, cz - 5.4], [cx + 5.4, 20.8, cz + 5.4],
            plane_axis="y", profile="solar_halo_arc", material="gold_glow", emissive_tip=True, thickness=0.05,
        )

    # Full 7-Clip Crop Physics Suite on mature stage (idle_sway, grow_pop, rustle_n/s/e/w, harvest_burst)
    if st == 3:
        sway_bones = [
            ("plant", 2.2, 0.0),
            ("stem_main", 4.0, -34.0),
            ("canopy_mid", 6.5, -72.0),
            ("crown_blossom", 9.2, -110.0),
        ]
        idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
            "vfx_harvest_halo": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 2.4, (0, 0, 0), "linear")],
        }
        for bname, amp, ph_deg in sway_bones:
            tr = []
            ph = math.radians(ph_deg)
            for i in range(9):
                u = i / 8.0
                t = round(u * 2.4, 4)
                rz = amp * math.sin(2.0 * math.pi * u + ph)
                rx = amp * 0.45 * math.cos(2.0 * math.pi * u + ph)
                tr.append(("rotation", t, (rx, 0.0, rz), "catmullrom"))
            idle_tracks[bname] = tr
        asm.add_animation("idle_sway", "loop", 2.4, idle_tracks)

        # 2. grow_pop (elastic squash-and-stretch growth burst)
        grow_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
            "plant": [
                ("scale", 0.0, (0.45, 0.35, 0.45), "catmullrom"),
                ("scale", 0.14, (1.16, 0.86, 1.16), "catmullrom"),
                ("scale", 0.28, (0.94, 1.16, 0.94), "catmullrom"),
                ("scale", 0.44, (1.04, 0.96, 1.04), "catmullrom"),
                ("scale", 0.65, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "canopy_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.18, (-6.0, 14.0, 5.0), "catmullrom"),
                ("rotation", 0.36, (4.0, -8.0, -4.0), "catmullrom"),
                ("rotation", 0.65, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "crown_blossom": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.22, (0.0, 45.0, -8.0), "catmullrom"),
                ("rotation", 0.44, (0.0, -16.0, 6.0), "catmullrom"),
                ("rotation", 0.65, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "vfx_harvest_halo": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.18, (0.95, 0.95, 0.95), "catmullrom"),
                ("scale", 0.45, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.65, (0.0, 0.0, 0.0), "linear"),
            ],
        }
        asm.add_animation("grow_pop", "once", 0.65, grow_tracks)

        # 3-6. Directional damped-spring rustles (rustle_n, rustle_s, rustle_e, rustle_w)
        rustle_dirs = (
            ("rustle_n", -22.0, 0.0),
            ("rustle_s", 22.0, 0.0),
            ("rustle_e", 0.0, -22.0),
            ("rustle_w", 0.0, 22.0),
        )
        for rname, px, pz in rustle_dirs:
            rtracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
                "vfx_harvest_halo": [("scale", 0.0, (0, 0, 0), "linear"), ("scale", 0.85, (0, 0, 0), "linear")],
            }
            for bname, mult, lag in (
                ("plant", 0.55, 0.0),
                ("stem_main", 0.85, 0.05),
                ("canopy_mid", 1.15, 0.10),
                ("crown_blossom", 1.45, 0.15),
            ):
                tr = []
                for i in range(11):
                    u = i / 10.0
                    t = round(u * 0.85, 4)
                    uu = max(0.0, (u - lag) / max(0.01, 1.0 - lag))
                    env = math.exp(-4.0 * uu) * math.sin(2.5 * math.pi * uu) if (0.0 < uu < 1.0) else 0.0
                    tr.append(("rotation", t, (px * mult * env, 0.0, pz * mult * env), "catmullrom"))
                rtracks[bname] = tr
            asm.add_animation(rname, "once", 0.85, rtracks)

        # 7. harvest_burst (grounded squash-and-pop harvest shimmer + VFX ring burst)
        harvest_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
            "plant": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.14, (1.18, 0.82, 1.18), "catmullrom"),
                ("scale", 0.30, (0.90, 1.24, 0.90), "catmullrom"),
                ("scale", 0.52, (1.05, 0.96, 1.05), "catmullrom"),
                ("scale", 0.85, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "canopy_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.18, (-12.0, 28.0, 10.0), "catmullrom"),
                ("rotation", 0.38, (10.0, 95.0, -8.0), "catmullrom"),
                ("rotation", 0.62, (-5.0, 150.0, 4.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 180.0, 0.0), "catmullrom"),
            ],
            "crown_blossom": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.24, (0.0, 2.8, 0.0), "catmullrom"),
                ("position", 0.55, (0.0, 1.4, 0.0), "catmullrom"),
                ("position", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, 220.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (0.0, 360.0, 0.0), "catmullrom"),
            ],
            "vfx_harvest_halo": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.14, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.34, (1.22, 1.22, 1.22), "catmullrom"),
                ("scale", 0.64, (1.05, 1.05, 1.05), "catmullrom"),
                ("scale", 0.85, (0.0, 0.0, 0.0), "linear"),
            ],
        }
        asm.add_animation("harvest_burst", "once", 0.85, harvest_tracks)
    else:
        asm.add_animation(
            "idle_sway", "loop", 2.0,
            {
                "plant": [
                    ("rotation", 0.0, (0, 0, -3), "catmullrom"),
                    ("rotation", 1.0, (0, 0, 3), "catmullrom"),
                    ("rotation", 2.0, (0, 0, -3), "catmullrom"),
                ]
            },
        )
    return asm


def _build_abyssal_lanternfish(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    """Resculpted multi-segment deep-sea bioluminescent angler leviathan (54 cubes, 15 bones, 0/0 OBB)."""
    asm = StudioAssembler(
        "abyssal_lanternfish_fishing",
        accent_material="royal_gold",
        gem_material="spirit_fire_cyan",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 8.0, 8.0])
    asm.add_bone("body", [8.0, 8.2, 8.0], parent="root")

    # 1. Sculpted Angler Cranium, Armored Brow, Gill Plates & Hinged Fang Jaw (front=-Z)
    asm.add_bone("head", [8.0, 8.5, 4.2], parent="body")
    asm.add_cube("head", "head_cranium", [4.2, 6.4, -1.6], [11.8, 12.4, 4.2], material="deep_scale", detail="fish_face")
    asm.add_cube(
        "head", "brow_crest", [4.8, 12.6, 0.2], [11.2, 13.8, 3.6],
        origin=[8.0, 12.6, 3.6], rotation=[22.5, 0.0, 0.0], material="celestial_indigo",
    )
    asm.add_cube(
        "head", "snout_bevel", [5.0, 7.6, -3.5], [11.0, 11.0, -2.2],
        origin=[8.0, 9.3, -2.2], rotation=[-22.5, 0.0, 0.0], material="deep_scale",
    )
    asm.add_cube(
        "head", "cheek_plate_l", [12.0, 6.4, -0.4], [12.9, 10.6, 3.4],
        origin=[12.0, 6.4, 1.5], rotation=[0.0, 0.0, -22.5], material="fin_blue",
    )
    asm.add_cube(
        "head", "cheek_plate_r", [3.1, 6.4, -0.4], [4.0, 10.6, 3.4],
        origin=[4.0, 6.4, 1.5], rotation=[0.0, 0.0, 22.5], material="fin_blue",
    )
    asm.add_cube("head", "eye_glow_l", [12.1, 9.6, -2.2], [13.0, 11.1, -1.2], material="spirit_fire_cyan")
    asm.add_cube("head", "eye_glow_r", [3.0, 9.6, -2.2], [3.9, 11.1, -1.2], material="spirit_fire_cyan")
    for f_i, fx in enumerate((4.6, 6.4, 8.6, 10.4)):
        asm.add_cube(
            "head", f"upper_fang_{f_i}", [fx, 5.45, -2.2], [fx + 0.9, 6.3, -1.3],
            origin=[fx + 0.45, 6.3, -1.75], rotation=[22.5, 0.0, 0.0], material="ivory",
        )

    asm.add_bone("jaw", [8.0, 6.1, 3.8], parent="head", rotation=[0.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [4.5, 2.4, -2.8], [11.5, 4.3, 3.8], material="deep_scale")
    asm.add_cube("jaw", "jaw_hinge_l", [10.4, 4.35, 2.4], [11.5, 6.32, 3.8], material="deep_scale")
    asm.add_cube("jaw", "jaw_hinge_r", [4.5, 4.35, 2.4], [5.6, 6.32, 3.8], material="deep_scale")
    asm.add_cube(
        "jaw", "chin_keel", [5.6, 1.4, -2.0], [10.4, 2.3, 2.8],
        origin=[8.0, 2.3, 2.8], rotation=[-22.5, 0.0, 0.0], material="celestial_indigo",
    )
    for f_i, fx in enumerate((5.45, 7.25, 9.45, 10.55)):
        asm.add_cube(
            "jaw", f"lower_fang_{f_i}", [fx, 4.4, -2.7], [fx + 0.8, 5.2, -1.85],
            origin=[fx + 0.4, 4.4, -2.28], rotation=[22.5, 0.0, 0.0], material="ivory",
        )

    # 2. Arched 3-Bone Bioluminescent Illicium Stalk & Glowing Cyan Esca Lantern Lure (0.05v seams, 0/0 OBB!)
    asm.add_bone("lure_base", [8.0, 12.45, -0.8], parent="head")
    asm.add_cube("lure_base", "lure_socket", [7.3, 12.46, -1.35], [8.7, 13.75, -0.25], material="royal_gold")
    asm.add_cube(
        "lure_base", "stalk_up", [7.5, 13.95, -1.3], [8.5, 17.5, -0.3],
        origin=[8.0, 13.95, -0.8], rotation=[-22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_bone("lure_mid", [8.0, 17.2, -2.6], parent="lure_base")
    asm.add_cube("lure_mid", "stalk_elbow", [7.45, 16.9, -3.25], [8.55, 17.7, -2.6], material="royal_gold")
    asm.add_cube(
        "lure_mid", "stalk_arch", [7.55, 16.9, -7.2], [8.45, 17.8, -3.5],
        origin=[8.0, 17.35, -3.5], rotation=[-22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_bone("lure_bulb", [8.0, 15.3, -6.9], parent="lure_mid")
    asm.add_cube("lure_bulb", "esca_cage_top", [7.2, 14.0, -7.7], [8.8, 15.2, -6.1], material="royal_gold")
    asm.add_cube(
        "lure_bulb", "esca_orb", [6.6, 11.1, -8.3], [9.4, 13.9, -5.5],
        origin=[8.0, 12.5, -6.9], rotation=[0.0, 45.0, 0.0], material="spirit_fire_cyan", detail="magma_core",
    )
    asm.add_cube(
        "lure_bulb", "esca_drop", [7.4, 9.9, -7.5], [8.6, 11.0, -6.3],
        origin=[8.0, 10.45, -6.9], rotation=[0.0, 45.0, 0.0], material="teal_glow",
    )

    # 3. Torso + Dorsal Crest + Bioluminescent Lateral Lines + Alpha-Cutout Fins
    asm.add_cube("body", "torso_front", [4.6, 4.6, 4.28], [11.4, 12.2, 10.3], material="deep_scale", detail="scales")
    asm.add_cube("body", "back_ridge", [5.8, 12.3, 4.6], [10.2, 13.5, 10.2], material="celestial_indigo")
    asm.add_cube("body", "belly_keel", [5.6, 3.4, 4.6], [10.4, 4.5, 10.1], material="fin_blue")
    for s_i, sz in enumerate((5.2, 7.2, 9.0)):
        mat_s = "spirit_fire_cyan" if s_i % 2 == 0 else "teal_glow"
        asm.add_cube("body", f"spot_l_{s_i}", [11.5, 7.4, sz], [12.3, 8.8, sz + 1.1], material=mat_s)
        asm.add_cube("body", f"spot_r_{s_i}", [3.7, 7.4, sz], [4.5, 8.8, sz + 1.1], material=mat_s)

    # Alpha-cutout dorsal, ventral, and pectoral fins (0/0 OBB + tight seams!)
    asm.add_bone("dorsal_fin", [8.0, 13.55, 7.6], parent="body")
    asm.add_cube(
        "dorsal_fin", "dorsal_spine_1", [7.5, 13.78, 5.2], [8.5, 17.2, 6.2],
        origin=[8.0, 13.78, 5.7], rotation=[22.5, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cutout_plane(
        "dorsal_fin", "dorsal_web_1", [8.0, 13.58, 7.8], [8.0, 18.2, 12.6],
        plane_axis="x", profile="feather_primary", material="fin_blue", emissive_tip=True,
    )

    asm.add_bone("ventral_fin", [8.0, 3.35, 7.6], parent="body")
    asm.add_cutout_plane(
        "ventral_fin", "ventral_web", [8.0, 0.4, 5.8], [8.0, 3.32, 10.6],
        plane_axis="x", profile="feather_covert", material="fin_blue", flip_v=True, emissive_tip=True,
    )

    asm.add_bone("left_fin", [11.45, 6.4, 6.2], parent="body")
    asm.add_cube(
        "left_fin", "pec_rib_l", [11.72, 5.8, 5.3], [16.0, 6.9, 6.3],
        origin=[11.72, 6.35, 5.8], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cutout_plane(
        "left_fin", "pec_web_l", [11.52, 4.4, 6.6], [17.4, 7.2, 10.4],
        plane_axis="y", profile="feather_primary", material="fin_blue", emissive_tip=True,
    )

    asm.add_bone("right_fin", [4.55, 6.4, 6.2], parent="body")
    asm.add_cube(
        "right_fin", "pec_rib_r", [0.0, 5.8, 5.3], [4.28, 6.9, 6.3],
        origin=[4.28, 6.35, 5.8], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cutout_plane(
        "right_fin", "pec_web_r", [-1.4, 4.4, 6.6], [4.48, 7.2, 10.4],
        plane_axis="y", profile="feather_primary", material="fin_blue", flip_u=True, emissive_tip=True,
    )

    # 4. Sleek 4-Segment S-Wave Swimming Spine (zero rest air gaps <= 0.08v!)
    asm.add_bone("body_mid", [8.0, 8.2, 10.35], parent="body")
    asm.add_cube("body_mid", "torso_rear", [5.2, 5.2, 10.38], [10.8, 11.4, 15.1], material="deep_scale", detail="scales")
    asm.add_cube("body_mid", "rear_ridge", [6.4, 11.5, 10.6], [9.6, 12.6, 14.8], material="celestial_indigo")
    asm.add_cube("body_mid", "rear_spot_l", [10.9, 7.6, 12.2], [11.7, 8.8, 13.6], material="spirit_fire_cyan")
    asm.add_cube("body_mid", "rear_spot_r", [4.3, 7.6, 12.2], [5.1, 8.8, 13.6], material="spirit_fire_cyan")

    asm.add_bone("tail_peduncle", [8.0, 8.2, 15.15], parent="body_mid")
    asm.add_cube("tail_peduncle", "peduncle_core", [6.0, 6.0, 15.18], [10.0, 10.4, 19.2], material="deep_scale", detail="scales")
    asm.add_cube(
        "tail_peduncle", "peduncle_fin_up", [7.5, 10.5, 15.6], [8.5, 12.5, 18.0],
        origin=[8.0, 10.5, 18.0], rotation=[22.5, 0.0, 0.0], material="teal_glow",
    )
    asm.add_cube(
        "tail_peduncle", "peduncle_fin_low", [7.5, 3.9, 15.6], [8.5, 5.9, 18.0],
        origin=[8.0, 5.9, 18.0], rotation=[-22.5, 0.0, 0.0], material="teal_glow",
    )

    asm.add_bone("tail_fin", [8.0, 8.2, 19.25], parent="tail_peduncle")
    asm.add_cube("tail_fin", "caudal_root", [7.3, 7.3, 19.28], [8.7, 9.1, 20.1], material="fin_blue")
    asm.add_cube(
        "tail_fin", "caudal_up_rib", [7.4, 9.2, 20.15], [8.6, 12.4, 24.0],
        origin=[8.0, 9.2, 20.15], rotation=[-22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_cube(
        "tail_fin", "caudal_low_rib", [7.4, 4.0, 20.15], [8.6, 7.2, 24.0],
        origin=[8.0, 7.2, 20.15], rotation=[22.5, 0.0, 0.0], material="fin_blue",
    )
    asm.add_cutout_plane(
        "tail_fin", "caudal_web_mid", [8.0, 7.25, 20.2], [8.0, 9.15, 24.05],
        plane_axis="x", profile="feather_covert", material="azure_silk", emissive_tip=True,
    )

    asm.add_bone("fin_tip", [8.0, 8.2, 24.1], parent="tail_fin")
    asm.add_cube("fin_tip", "caudal_tip_mid", [7.55, 7.6, 24.12], [8.45, 8.8, 25.5], material="azure_silk")
    asm.add_cube(
        "fin_tip", "caudal_tip_up", [7.5, 10.9, 24.12], [8.5, 13.4, 27.6],
        origin=[8.0, 10.9, 24.12], rotation=[-22.5, 0.0, 0.0], material="spirit_fire_cyan",
    )
    asm.add_cube(
        "fin_tip", "caudal_tip_low", [7.5, 3.0, 24.12], [8.5, 5.5, 27.6],
        origin=[8.0, 5.5, 24.12], rotation=[22.5, 0.0, 0.0], material="teal_glow",
    )

    # Proper 5 Aquatic Animations ONLY (ZERO land leg-walk!)
    def _build_swim_wave(dur: float, freq: float, amps: Sequence[float], hover_y: float) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
        chain = ("body", "body_mid", "tail_peduncle", "tail_fin", "fin_tip")
        tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
        steps = 12
        for b_idx, bname in enumerate(chain):
            amp = float(amps[b_idx])
            phase = -b_idx * 0.72
            kfs: List[Tuple[str, float, Tuple[float, float, float], str]] = []
            for s in range(steps + 1):
                u = s / float(steps)
                t = round(u * dur, 4)
                ang = amp * math.sin(2.0 * math.pi * freq * u + phase)
                roll = ang * 0.16
                kfs.append(("rotation", t, (0.0, round(ang, 3), round(roll, 3)), "catmullrom"))
            if bname == "body":
                for s in range(steps + 1):
                    u = s / float(steps)
                    t = round(u * dur, 4)
                    dy = hover_y * math.sin(2.0 * math.pi * u)
                    kfs.append(("position", t, (0.0, round(dy, 3), 0.0), "catmullrom"))
            tracks[bname] = kfs
        # Counter-swaying illicium stalk + glowing esca lure
        for l_idx, (lname, lamp) in enumerate((("lure_base", 6.0), ("lure_mid", 10.0), ("lure_bulb", 18.0))):
            lkfs: List[Tuple[str, float, Tuple[float, float, float], str]] = []
            for s in range(9):
                u = s / 8.0
                t = round(u * dur, 4)
                px = lamp * math.sin(2.0 * math.pi * freq * u - l_idx * 0.65)
                pz = lamp * 0.35 * math.cos(2.0 * math.pi * freq * u - l_idx * 0.65)
                lkfs.append(("rotation", t, (round(px, 3), 0.0, round(pz, 3)), "catmullrom"))
            tracks[lname] = lkfs
        # Pectoral fin sculling
        for side, sgn in (("left_fin", 1.0), ("right_fin", -1.0)):
            tracks[side] = [
                ("rotation", 0.0, (0.0, -8.0 * sgn, 4.0 * sgn), "catmullrom"),
                ("rotation", round(dur * 0.5, 4), (0.0, 14.0 * sgn, -8.0 * sgn), "catmullrom"),
                ("rotation", dur, (0.0, -8.0 * sgn, 4.0 * sgn), "catmullrom"),
            ]
        return tracks

    asm.add_animation("idle", "loop", 2.0, _build_swim_wave(2.0, 1.0, (6.0, 11.0, 16.0, 22.0, 28.0), 1.1))
    asm.add_animation("walk", "loop", 1.2, _build_swim_wave(1.2, 2.0, (9.0, 15.0, 22.0, 28.0, 34.0), 0.7))

    # Sharp anticipation -> explosive bite lunge -> settle for crisp aquatic ambush timing
    atk_tracks = _build_swim_wave(1.8, 1.0, (6.0, 10.0, 14.0, 18.0, 24.0), 0.5)
    atk_tracks["body"] = [
        ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("position", 0.44, (0.0, 0.4, 2.2), "catmullrom"),
        ("position", 0.66, (0.0, 1.2, -3.6), "catmullrom"),
        ("position", 1.05, (0.0, 0.6, -1.8), "catmullrom"),
        ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.44, (-10.0, -16.0, 0.0), "catmullrom"),
        ("rotation", 0.66, (12.0, 20.0, 0.0), "catmullrom"),
        ("rotation", 1.10, (4.0, 8.0, 0.0), "catmullrom"),
        ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    atk_tracks["head"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.44, (-18.0, -10.0, 0.0), "catmullrom"),
        ("rotation", 0.66, (16.0, 8.0, 0.0), "catmullrom"),
        ("rotation", 1.25, (-4.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    atk_tracks["jaw"] = [
        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.44, (48.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.64, (-10.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.00, (14.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.40, (0.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
    ]
    atk_tracks["lure_bulb"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 0.44, (1.05, 1.05, 1.05), "catmullrom"),
        ("scale", 0.66, (1.52, 1.52, 1.52), "catmullrom"),
        ("scale", 1.05, (1.18, 1.18, 1.18), "catmullrom"),
        ("scale", 1.8, (1.0, 1.0, 1.0), "catmullrom"),
        ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 0.66, (28.0, 0.0, 0.0), "catmullrom"),
        ("rotation", 1.8, (-8.0, 0.0, 0.0), "catmullrom"),
    ]
    asm.add_animation("attack", "once", 1.8, atk_tracks)

    # Bioluminescent abyssal pulse skill_cast
    skill_tracks = _build_swim_wave(2.0, 1.0, (8.0, 14.0, 20.0, 26.0, 32.0), 1.6)
    skill_tracks["lure_bulb"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 0.50, (1.55, 1.55, 1.55), "catmullrom"),
        ("scale", 1.05, (1.15, 1.15, 1.15), "catmullrom"),
        ("scale", 1.50, (1.48, 1.48, 1.48), "catmullrom"),
        ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    skill_tracks["dorsal_fin"] = [
        ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
        ("scale", 0.75, (1.0, 1.25, 1.15), "catmullrom"),
        ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
    ]
    asm.add_animation("skill_cast", "once", 2.0, skill_tracks)

    # Aquatic belly-up sink death (no terrestrial fall!)
    asm.add_animation(
        "death", "hold_on_last_frame", 1.6,
        {
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (8.0, 12.0, 110.0), "catmullrom"),
                ("rotation", 1.25, (14.0, -6.0, 178.0), "catmullrom"),
                ("rotation", 1.6, (12.0, 0.0, 180.0), "linear"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.25, (0.0, -3.5, 0.0), "catmullrom"),
                ("position", 1.6, (0.0, -4.0, 0.0), "linear"),
            ],
            "jaw": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.1, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.6, (22.0, 0.0, 0.0), "linear"),
            ],
            "tail_fin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (0.0, 24.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (0.0, -6.0, 0.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, 0.0), "linear"),
            ],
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

    # Sculpted graceful vulpine torso: arched chest, sloping shoulder blades, slender waist, raised haunches
    asm.add_cube("body", "chest_core", [-3.3, 5.8, -5.0], [3.3, 10.9, -0.4], material="snow_fur")
    asm.add_cube(
        "body", "chest_ruff", [-3.5, 6.2, -7.4], [3.5, 10.2, -5.75],
        origin=[0.0, 8.2, -6.5], rotation=[10.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_inflate_trim(
        "body", "chest_ruff_fluff", [-3.5, 6.2, -7.4], [3.5, 10.2, -5.75],
        inflate=0.20, origin=[0.0, 8.2, -6.5], rotation=[10.0, 0.0, 0.0], material="cream_belly",
    )
    asm.add_cube(
        "body", "shoulder_blade_l", [3.55, 6.9, -4.6], [4.25, 10.3, -1.6],
        origin=[3.55, 10.3, -3.1], rotation=[0.0, 0.0, 8.0], material="snow_fur",
    )
    asm.add_cube(
        "body", "shoulder_blade_r", [-4.25, 6.9, -4.6], [-3.55, 10.3, -1.6],
        origin=[-3.55, 10.3, -3.1], rotation=[0.0, 0.0, -8.0], material="snow_fur",
    )
    asm.add_cube("body", "waist_mid", [-2.7, 6.2, -0.3], [2.7, 10.5, 3.2], material="snow_fur")
    asm.add_cube("body", "rump_haunch", [-3.2, 6.0, 3.3], [3.2, 11.2, 6.8], material="snow_fur")
    asm.add_cube("body", "belly_fluff", [-1.4, 5.2, -4.2], [1.4, 5.75, 2.8], material="cream_belly")
    asm.add_cube("body", "back_fur_ridge", [-2.1, 11.0, -4.4], [2.1, 11.55, 2.8], material="cream_belly")

    # Shimenawa braided shrine collar (socketed onto chest with inflate braid) + dangling suzu bell
    asm.add_bone("shrine_collar", [0.0, 8.9, -6.4], parent="body")
    asm.add_cube(
        "shrine_collar", "shimenawa_front", [-3.4, 8.1, -8.7], [3.4, 9.4, -7.3],
        origin=[0.0, 8.75, -8.0], rotation=[10.0, 0.0, 0.0], material="shrine_vermilion",
    )
    asm.add_inflate_trim(
        "shrine_collar", "shimenawa_front_braid", [-3.4, 8.1, -8.7], [3.4, 9.4, -7.3],
        inflate=0.20, origin=[0.0, 8.75, -8.0], rotation=[10.0, 0.0, 0.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_l", [3.35, 8.3, -6.4], [4.2, 9.6, -3.6],
        origin=[3.35, 8.95, -5.0], rotation=[6.0, 6.0, -8.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "shrine_collar", "shimenawa_r", [-4.2, 8.3, -6.4], [-3.35, 9.6, -3.6],
        origin=[-3.35, 8.95, -5.0], rotation=[6.0, -6.0, 8.0], material="shrine_vermilion",
    )
    asm.add_bone("suzu_bell", [0.0, 8.1, -8.6], parent="shrine_collar", rotation=[8.0, 0.0, 0.0])
    asm.add_cube("suzu_bell", "bell_orb", [-0.9, 6.2, -9.65], [0.9, 8.2, -8.05], material="royal_gold")
    asm.add_inflate_trim("suzu_bell", "bell_orb_rim", [-0.9, 6.2, -9.65], [0.9, 8.2, -8.05], inflate=0.18, material="royal_gold")
    asm.add_cutout_plane(
        "suzu_bell", "bell_tassel", [-0.85, 4.3, -8.85], [0.85, 5.95, -8.85],
        plane_axis="z", profile="tail_flame_tuft", material="shrine_vermilion",
    )

    # 4 Socketed S-Curved Athletic Digitigrade 3-Bone Legs (0 air gaps across hip/knee/hock!)
    leg_defs = [
        ("fl", 2.55, -3.4, -14.0, 20.0, -6.0, 4.0),
        ("fr", -2.55, -3.4, -14.0, 20.0, -6.0, -4.0),
        ("bl", 2.55, 4.2, 22.0, -34.0, 12.0, 4.0),
        ("br", -2.55, 4.2, 22.0, -34.0, 12.0, -4.0),
    ]
    for tag, cx, cz, r_th, r_sh, r_pw, rz_out in leg_defs:
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        pw_b = f"leg_{tag}_paw"
        asm.add_bone(th_b, [cx, 6.2, cz], parent="body", rotation=[r_th, 0.0, rz_out])
        asm.add_cube(th_b, f"{tag}_thigh", [cx - 1.0, 3.2, cz - 1.05], [cx + 1.0, 6.8, cz + 1.05], material="snow_fur")

        asm.add_bone(sh_b, [cx, 3.5, cz], parent=th_b, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh_b, f"{tag}_shin", [cx - 0.78, 1.0, cz - 0.78], [cx + 0.78, 4.0, cz + 0.78], material="snow_fur")

        asm.add_bone(pw_b, [cx, 1.2, cz], parent=sh_b, rotation=[r_pw, 0.0, 0.0])
        asm.add_cube(pw_b, f"{tag}_paw", [cx - 0.94, 0.0, cz - 1.48], [cx + 0.94, 1.48, cz + 0.86], material="shrine_vermilion")

    # Expressive Sculpted Fox Head (slanted almond fox eyes with 1px white catchlights, slim brow flicks, cheek ruffs)
    asm.add_bone("h_head", [0.0, 10.7, -5.2], parent="body")
    asm.add_cube("h_head", "head_skull", [-3.55, 10.3, -10.8], [3.55, 16.4, -4.3], material="snow_fur", detail="fox_face")
    asm.add_cube("h_head", "head_crown", [-2.6, 16.45, -9.9], [2.6, 17.3, -4.9], material="snow_fur")
    asm.add_cube(
        "h_head", "fox_brow_l", [1.75, 14.55, -11.35], [3.45, 15.0, -11.02],
        origin=[2.6, 14.75, -11.18], rotation=[0.0, 0.0, 14.0], material="shrine_vermilion",
    )
    asm.add_cube(
        "h_head", "fox_brow_r", [-3.45, 14.55, -11.35], [-1.75, 15.0, -11.02],
        origin=[-2.6, 14.75, -11.18], rotation=[0.0, 0.0, -14.0], material="shrine_vermilion",
    )

    # Jagged organic snowy cheek fur ruffs (alpha-cutout planes)
    asm.add_cutout_plane(
        "h_head", "cheek_ruff_l", [3.85, 10.9, -7.8], [7.2, 14.9, -7.8],
        plane_axis="z", profile="fur_cheek_ruff", material="snow_fur",
        origin=[3.85, 12.9, -7.8], rotation=[0.0, 14.0, -6.0],
    )
    asm.add_cutout_plane(
        "h_head", "cheek_ruff_r", [-7.2, 10.9, -7.8], [-3.85, 14.9, -7.8],
        plane_axis="z", profile="fur_cheek_ruff", material="snow_fur",
        origin=[-3.85, 12.9, -7.8], rotation=[0.0, -14.0, 6.0], flip_u=True,
    )
    asm.add_cutout_plane(
        "h_head", "cheek_tuft_low_l", [3.85, 10.7, -5.8], [6.6, 13.7, -5.8],
        plane_axis="z", profile="fur_cheek_ruff", material="cream_belly",
        origin=[3.85, 12.2, -5.8], rotation=[0.0, 18.0, -10.0],
    )
    asm.add_cutout_plane(
        "h_head", "cheek_tuft_low_r", [-6.6, 10.7, -5.8], [-3.85, 13.7, -5.8],
        plane_axis="z", profile="fur_cheek_ruff", material="cream_belly",
        origin=[-3.85, 12.2, -5.8], rotation=[0.0, -18.0, 10.0], flip_u=True,
    )

    # 2-Step Tapered Muzzle + Wet Nose + Socketed Hinged Jaw
    asm.add_cube(
        "h_head", "snout_bridge", [-1.85, 11.7, -13.7], [1.85, 13.8, -11.15],
        origin=[0.0, 13.7, -11.15], rotation=[-7.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_cube(
        "h_head", "snout_tip", [-1.25, 11.4, -15.6], [1.25, 13.0, -13.9],
        origin=[0.0, 12.6, -13.9], rotation=[-6.0, 0.0, 0.0], material="snow_fur",
    )
    asm.add_cube("h_head", "wet_nose", [-0.65, 12.05, -16.3], [0.65, 12.85, -15.68], material="lacquer_black")
    asm.add_bone("jaw", [0.0, 11.1, -10.4], parent="h_head", rotation=[6.0, 0.0, 0.0])
    asm.add_cube("jaw", "lower_jaw", [-1.4, 10.2, -14.4], [1.4, 11.2, -10.2], material="cream_belly")

    # Hollow-Cupped Angled Fox Ears (socketed into cranium with pink inner depth & fur tuft planes)
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        eb = f"ear_{side}"
        ex = 2.35 * sgn
        asm.add_bone(eb, [ex, 16.3, -7.2], parent="h_head", rotation=[-10.0, 14.0 * sgn, -18.0 * sgn])
        x0, x1 = (1.2, 3.5) if sgn > 0 else (-3.5, -1.2)
        asm.add_cube(eb, f"ear_{side}_base", [x0, 15.7, -7.8], [x1, 20.4, -6.1], material="snow_fur")
        ix0, ix1 = (1.6, 3.1) if sgn > 0 else (-3.1, -1.6)
        asm.add_cube(eb, f"ear_{side}_pink", [ix0, 16.9, -8.2], [ix1, 20.0, -7.85], material="fox_ear_pink")
        mx0, mx1 = (1.5, 3.2) if sgn > 0 else (-3.2, -1.5)
        asm.add_cube(eb, f"ear_{side}_mid", [mx0, 20.5, -7.65], [mx1, 22.8, -6.35], material="shrine_vermilion")
        tx0, tx1 = (1.85, 2.85) if sgn > 0 else (-2.85, -1.85)
        asm.add_cube(eb, f"ear_{side}_tip", [tx0, 22.9, -7.4], [tx1, 24.7, -6.6], material="shrine_vermilion")
        fx0, fx1 = (1.1, 3.6) if sgn > 0 else (-3.6, -1.1)
        asm.add_cutout_plane(
            eb, f"ear_{side}_fluff", [fx0, 17.0, -8.35], [fx1, 19.6, -8.35],
            plane_axis="z", profile="fur_cheek_ruff", material="cream_belly", flip_u=(sgn < 0),
        )

    # 9 Smooth 4-Step Teardrop Flame-Plume Tails (1.8v root -> 3.6v mid-plume -> 2.3v upper cuff -> 1.15v flame tip!)
    asm.add_bone("tail_fan", [0.0, 8.6, 6.4], parent="body")
    asm.add_cube("tail_fan", "tail_root_tuft", [-4.8, 6.1, 6.0], [4.8, 12.3, 9.4], material="snow_fur")

    # Wide alternating 3-tier lotus fan keeps all 9 plush 4-step teardrop tail bellies completely non-colliding!
    tail_layout = [
        # (idx, yaw_deg, base_pitch_deg, root_x, root_y, root_z, mid_pitch, tip_pitch)
        (0, -100.0, -4.0, -4.25, 6.8, 8.2, -10.0, 16.0),
        (1, -82.0, -44.0, -4.40, 11.2, 8.4, -12.0, 20.0),
        (2, -52.0, -4.0, -2.05, 6.8, 8.9, -12.0, 18.0),
        (3, -38.0, -44.0, -1.95, 11.2, 8.8, -12.0, 20.0),
        (4, 0.0, -84.0, 0.0, 12.1, 8.0, -8.0, 22.0),
        (5, 38.0, -44.0, 1.95, 11.2, 8.8, -12.0, 20.0),
        (6, 52.0, -4.0, 2.05, 6.8, 8.9, -12.0, 18.0),
        (7, 82.0, -44.0, 4.40, 11.2, 8.4, -12.0, 20.0),
        (8, 100.0, -4.0, 4.25, 6.8, 8.2, -10.0, 16.0),
    ]
    for tidx, yaw_d, base_rx, rx, ry, rz, mid_rx, tip_rx in tail_layout:
        b_base = f"tail_{tidx}_base"
        b_mid = f"tail_{tidx}_mid"
        b_tip = f"tail_{tidx}_tip"
        # Step 1: Slender socketed root (1.76 x 1.76v) cleanly tucked inside tail_root_tuft socket
        asm.add_bone(b_base, [rx, ry, rz], parent="tail_fan", rotation=[base_rx, yaw_d, 0.0])
        asm.add_cube(b_base, f"t{tidx}_seg1", [rx - 0.88, ry - 0.88, rz - 0.25], [rx + 0.88, ry + 0.88, rz + 4.8], material="snow_fur")

        # Step 2: Plush wide mid-plume (3.4 x 3.0v) tucked 0.7v into base + inflate cuff & alpha-cutout fur-tuft wraps
        asm.add_bone(b_mid, [rx, ry, rz + 4.5], parent=b_base, rotation=[mid_rx, 0.0, 0.0])
        asm.add_cube(b_mid, f"t{tidx}_seg2", [rx - 1.70, ry - 1.50, rz + 4.0], [rx + 1.70, ry + 1.50, rz + 9.8], material="snow_fur")
        if tidx in (0, 2, 4, 6, 8):
            asm.add_inflate_trim(
                b_mid, f"t{tidx}_fur_cuff", [rx - 1.70, ry - 1.50, rz + 4.0], [rx + 1.70, ry + 1.50, rz + 9.8],
                inflate=0.18, material="cream_belly",
            )
            asm.add_cutout_plane(
                b_mid, f"t{tidx}_tuft_top", [rx, ry + 1.78, rz + 4.6], [rx, ry + 3.40, rz + 9.5],
                plane_axis="x", profile="dorsal_fin_crest", material="snow_fur", thickness=0.05,
            )

        # Smooth 4-Step Taper: lush white cuff (2.56v) -> tapered cream transition (1.88v) -> vermilion flame core (1.28v) -> wispy plume!
        asm.add_bone(b_tip, [rx, ry, rz + 9.4], parent=b_mid, rotation=[tip_rx, 0.0, 0.0])
        asm.add_cube(b_tip, f"t{tidx}_cuff", [rx - 1.28, ry - 1.16, rz + 9.0], [rx + 1.28, ry + 1.16, rz + 12.1], material="snow_fur")
        asm.add_cube(b_tip, f"t{tidx}_taper_mid", [rx - 0.94, ry - 0.86, rz + 12.18], [rx + 0.94, ry + 0.86, rz + 14.6], material="cream_belly")
        asm.add_cube(b_tip, f"t{tidx}_seg3", [rx - 0.64, ry - 0.60, rz + 14.68], [rx + 0.64, ry + 0.60, rz + 17.0], material="shrine_vermilion")
        asm.add_cutout_plane(
            b_tip, f"t{tidx}_flame_plume", [rx - 1.45, ry, rz + 17.08], [rx + 1.45, ry, rz + 20.8],
            plane_axis="y", profile="tail_flame_tuft", material="shrine_vermilion", emissive_tip=True, thickness=0.05,
        )

    # 2 Alpha-Cutout Foxfire Spirit-Flame Wisps (0.05v crossed cutout planes, strictly scale=0 in idle/walk/death!)
    asm.add_bone("vfx_foxfire_orbit", [0.0, 13.5, -1.0], parent="root")
    for side, wx, wy, wz, sgn in (("l", 11.4, 13.2, -4.0, 1.0), ("r", -11.4, 12.0, -0.5, -1.0)):
        wb = f"wisp_{side}"
        asm.add_bone(wb, [wx, wy, wz], parent="vfx_foxfire_orbit", rotation=[0.0, 0.0, -10.0 * sgn])
        asm.add_cutout_plane(
            wb, f"wisp_{side}_flame_a", [wx - 1.6, wy - 1.8, wz], [wx + 1.6, wy + 3.4, wz],
            plane_axis="z", profile="tail_flame_tuft", material="spirit_fire_cyan",
            flip_v=True, emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            wb, f"wisp_{side}_flame_b", [wx, wy - 1.8, wz + 0.12], [wx, wy + 3.0, wz + 1.7],
            plane_axis="x", profile="tail_flame_tuft", material="blizzard_glow",
            flip_v=True, emissive_tip=True, thickness=0.05,
        )
        asm.add_cutout_plane(
            wb, f"wisp_{side}_flame_c", [wx, wy - 1.8, wz - 1.7], [wx, wy + 3.0, wz - 0.12],
            plane_axis="x", profile="tail_flame_tuft", material="spirit_fire_gold",
            flip_v=True, emissive_tip=True, thickness=0.05,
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
        use_physics_anim=False,
    )
    asm.add_bone("root", [0, 0, 0])
    asm.add_bone("hitbox", [0, 0, 0], parent="root")
    asm.add_cube("hitbox", "hitbox_mount", [-12, 0, -12], [12, 36, 12], is_hitbox=True)
    asm.add_bone("body", [0, 19.0, 2.0], parent="root")

    # Sculpted celestial cervid torso with contiguous segments
    asm.add_cube("body", "chest_front", [-5.4, 15.8, -10.8], [5.4, 25.4, -2.6], material="stag_coat_silver")
    asm.add_cube("body", "waist_mid", [-4.6, 16.6, -2.57], [4.6, 25.0, 5.2], material="stag_coat_silver")
    asm.add_cube("body", "rump_back", [-5.2, 16.2, 5.23], [5.2, 25.2, 12.2], material="stag_coat_silver")

    # Socketed chest and flank war barding
    asm.add_bone("barding", [0.0, 20.0, -10.8], parent="body")
    asm.add_cube(
        "barding", "chest_barding", [-5.6, 16.4, -11.65], [5.6, 22.8, -10.45],
        origin=[0.0, 19.6, -11.0], rotation=[10.0, 0.0, 0.0], material="royal_gold", detail="armor_plate",
    )
    asm.add_inflate_trim(
        "barding", "chest_barding_trim", [-5.6, 16.4, -11.65], [5.6, 22.8, -10.45],
        inflate=0.20, origin=[0.0, 19.6, -11.0], rotation=[10.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "barding", "flank_plate_l", [5.15, 18.4, -7.0], [6.05, 23.4, 5.6],
        origin=[5.4, 23.4, -0.7], rotation=[0.0, 0.0, 8.0], material="mithril_silver", detail="armor_trim",
    )
    asm.add_inflate_trim(
        "barding", "flank_plate_l_trim", [5.15, 18.4, -7.0], [6.05, 23.4, 5.6],
        inflate=0.20, origin=[5.4, 23.4, -0.7], rotation=[0.0, 0.0, 8.0], material="royal_gold",
    )
    asm.add_cube(
        "barding", "flank_plate_r", [-6.05, 18.4, -7.0], [-5.15, 23.4, 5.6],
        origin=[-5.4, 23.4, -0.7], rotation=[0.0, 0.0, -8.0], material="mithril_silver", detail="armor_trim",
    )
    asm.add_inflate_trim(
        "barding", "flank_plate_r_trim", [-6.05, 18.4, -7.0], [-5.15, 23.4, 5.6],
        inflate=0.20, origin=[-5.4, 23.4, -0.7], rotation=[0.0, 0.0, -8.0], material="royal_gold",
    )
    asm.add_bone("barding_crest", [0.0, 19.8, -11.6], parent="barding")
    asm.add_cube(
        "barding_crest", "chest_rune", [-1.7, 18.2, -12.45], [1.7, 21.4, -11.2],
        origin=[0.0, 19.6, -11.0], rotation=[10.0, 0.0, 0.0], material="spirit_fire_cyan", detail="magma_core",
    )

    # Socketed war saddle + mount seat bone
    asm.add_bone("saddle", [0.0, 25.2, 0.3], parent="body")
    asm.add_cube("saddle", "saddle_base", [-5.1, 24.75, -4.1], [5.1, 26.85, 4.7], material="leather", detail="armor_trim")
    asm.add_inflate_trim("saddle", "saddle_base_trim", [-5.1, 24.75, -4.1], [5.1, 26.85, 4.7], inflate=0.20, material="royal_gold")
    asm.add_bone("saddle_back", [0.0, 26.85, 4.2], parent="saddle")
    asm.add_cube(
        "saddle_back", "saddle_cantle", [-4.7, 26.35, 3.4], [4.7, 29.6, 5.0],
        origin=[0.0, 26.85, 4.2], rotation=[16.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_inflate_trim(
        "saddle_back", "saddle_cantle_trim", [-4.7, 26.35, 3.4], [4.7, 29.6, 5.0],
        inflate=0.20, origin=[0.0, 26.85, 4.2], rotation=[16.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_bone("saddle_front", [0.0, 26.85, -3.65], parent="saddle")
    asm.add_cube(
        "saddle_front", "saddle_pommel", [-4.0, 26.35, -4.3], [4.0, 29.0, -3.0],
        origin=[0.0, 26.85, -3.65], rotation=[-14.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_bone("mount", [0.0, 27.2, 0.4], parent="body")

    # 2-segment socketed tufted stag tail
    asm.add_bone("tail_base", [0.0, 22.4, 12.0], parent="body", rotation=[28.0, 0.0, 0.0])
    asm.add_cube("tail_base", "tail_root_seg", [-1.6, 20.8, 11.4], [1.6, 23.2, 15.2], material="snow_fur")
    asm.add_bone("tail_tip", [0.0, 22.0, 15.0], parent="tail_base", rotation=[18.0, 0.0, 0.0])
    asm.add_cube("tail_tip", "tail_tuft", [-1.15, 21.1, 14.4], [1.15, 22.9, 17.4], material="snow_fur")
    asm.add_cutout_plane(
        "tail_tip", "tail_plume_plane", [-1.5, 22.0, 17.43], [1.5, 22.0, 20.6],
        plane_axis="y", profile="tail_flame_tuft", material="snow_fur",
    )

    # 4 socketed 3-bone cervid legs (thigh -> shin -> hoof)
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
        asm.add_cube(th, f"{tag}_upper", [cx - 1.5, 8.8, cz - 1.65], [cx + 1.5, 16.6, cz + 1.65], material="stag_coat_silver")

        asm.add_bone(sh, [cx, 9.0, cz], parent=th, rotation=[r_sh, 0.0, -rz_out])
        asm.add_cube(sh, f"{tag}_cannon", [cx - 1.1, 2.2, cz - 1.15], [cx + 1.1, 9.7, cz + 1.15], material="mithril_silver", detail="armor_plate")

        asm.add_bone(hf, [cx, 2.5, cz], parent=sh, rotation=[r_hf, 0.0, 0.0])
        asm.add_cube(hf, f"{tag}_hoof_tip", [cx - 1.28, 0.0, cz - 1.6], [cx + 1.28, 2.85, cz + 1.3], material="lacquer_black")

    # 2-segment arched neck sealed with tapered fur mane collar cuffs across all 3 joints
    asm.add_bone("neck_base", [0.0, 25.0, -9.2], parent="body", rotation=[-22.0, 0.0, 0.0])
    asm.add_cube("neck_base", "mane_collar_low", [-3.95, 24.0, -11.55], [3.95, 26.6, -5.35], material="snow_fur")
    asm.add_cube("neck_base", "neck_lower", [-3.3, 26.63, -11.3], [3.3, 32.3, -6.0], material="stag_coat_silver")
    asm.add_cutout_plane(
        "neck_base", "mane_low_plane", [0.0, 26.9, -5.97], [0.0, 32.0, -2.7],
        plane_axis="x", profile="fur_cheek_ruff", material="snow_fur",
    )

    asm.add_bone("neck_upper", [0.0, 31.8, -8.4], parent="neck_base", rotation=[12.0, 0.0, 0.0])
    asm.add_cube("neck_upper", "mane_collar_mid", [-3.10, 30.5, -11.15], [3.10, 33.1, -5.75], material="arctic_fur")
    asm.add_cube("neck_upper", "neck_high", [-2.75, 33.13, -10.95], [2.75, 38.3, -6.35], material="stag_coat_silver")
    asm.add_cutout_plane(
        "neck_upper", "mane_high_plane", [0.0, 33.5, -6.32], [0.0, 38.0, -3.2],
        plane_axis="x", profile="fur_cheek_ruff", material="snow_fur",
    )

    # Socketed noble stag head sealed by tapered upper mane collar cuff
    asm.add_bone("h_head", [0.0, 37.8, -8.4], parent="neck_upper", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("h_head", "mane_collar_top", [-3.15, 36.4, -11.20], [3.15, 38.8, -6.10], material="arctic_fur")
    asm.add_cube("h_head", "head_skull", [-3.4, 38.83, -14.2], [3.4, 45.2, -7.2], material="stag_coat_silver", detail="stag_face")

    asm.add_bone("muzzle", [0.0, 41.6, -14.2], parent="h_head", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("muzzle", "head_muzzle", [-2.2, 39.2, -20.0], [2.2, 42.8, -13.6], material="stag_coat_silver")
    asm.add_cube("muzzle", "stag_nose", [-1.2, 39.4, -20.8], [1.2, 40.9, -20.03], material="lacquer_black")
    asm.add_bone("chanfron", [0.0, 42.8, -16.8], parent="muzzle")
    asm.add_cube("chanfron", "head_chanfron", [-1.85, 42.45, -19.2], [1.85, 44.1, -14.6], material="royal_gold")
    asm.add_inflate_trim("chanfron", "head_chanfron_trim", [-1.85, 42.45, -19.2], [1.85, 44.1, -14.6], inflate=0.18, material="royal_gold")

    asm.add_cutout_plane(
        "h_head", "stag_cheek_l", [3.43, 39.4, -11.4], [5.8, 42.8, -11.4],
        plane_axis="z", profile="fur_cheek_ruff", material="snow_fur",
    )
    asm.add_cutout_plane(
        "h_head", "stag_cheek_r", [-5.8, 39.4, -11.4], [-3.43, 42.8, -11.4],
        plane_axis="z", profile="fur_cheek_ruff", material="snow_fur",
        flip_u=True,
    )

    # Socketed hollow-cupped attentive ears
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        eb = f"ear_{side}"
        ex = 3.2 * sgn
        asm.add_bone(eb, [ex, 43.4, -8.0], parent="h_head", rotation=[-12.0, 18.0 * sgn, -34.0 * sgn])
        x0, x1 = (2.8, 4.9) if sgn > 0 else (-4.9, -2.8)
        asm.add_cube(eb, f"ear_{side}_pinna", [x0, 42.8, -8.8], [x1, 47.2, -7.2], material="stag_coat_silver")
        ix0, ix1 = (3.15, 4.55) if sgn > 0 else (-4.55, -3.15)
        asm.add_cube(eb, f"ear_{side}_inner", [ix0, 43.5, -9.08], [ix1, 46.6, -8.83], material="fox_ear_pink")

    # Welded branching glowing cyan crystal antlers (-0.6v to -1.1v socket overlap at every branch junction)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        def _xr(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        ab = f"antler_{tag}"
        asm.add_bone(ab, [2.25 * sgn, 44.8, -11.2], parent="h_head", rotation=[16.0, 12.0 * sgn, -22.0 * sgn])
        sx0, sx1 = _xr(1.45, 3.05)
        asm.add_cube(ab, f"antler_stem_{tag}", [sx0, 44.1, -12.0], [sx1, 50.6, -10.4], material="royal_gold")

        # Forward-swept glowing brow tine socketed into lower antler stem
        br_b = f"antler_brow_{tag}"
        asm.add_bone(br_b, [2.25 * sgn, 47.9, -11.4], parent=ab, rotation=[-28.0, 12.0 * sgn, -6.0 * sgn])
        bx0, bx1 = _xr(1.68, 2.82)
        asm.add_cube(br_b, f"antler_brow_base_{tag}", [bx0, 47.3, -15.4], [bx1, 48.5, -11.0], material="spirit_fire_cyan")
        btx0, btx1 = _xr(1.88, 2.62)
        asm.add_cube(br_b, f"antler_brow_tip_{tag}", [btx0, 47.5, -18.0], [btx1, 48.3, -15.43], material="blizzard_glow")

        # Primary lower sweeping shaft socketed into antler stem
        b1_b = f"antler_shaft_{tag}"
        asm.add_bone(b1_b, [2.55 * sgn, 49.95, -11.2], parent=ab, rotation=[6.0, -10.0 * sgn, 24.0 * sgn])
        m1x0, m1x1 = _xr(1.8, 7.6)
        asm.add_cube(b1_b, f"antler_shaft_seg_{tag}", [m1x0, 49.25, -11.9], [m1x1, 50.7, -10.5], material="spirit_fire_cyan")

        # First upward tapered crystal tine socketed into antler shaft
        t1_b = f"antler_tine1_{tag}"
        asm.add_bone(t1_b, [5.35 * sgn, 50.1, -11.2], parent=b1_b, rotation=[-10.0, 0.0, -14.0 * sgn])
        t1x0, t1x1 = _xr(4.8, 5.95)
        asm.add_cube(t1_b, f"antler_tine1_base_{tag}", [t1x0, 49.5, -11.75], [t1x1, 55.2, -10.65], material="spirit_fire_cyan")
        t1tx0, t1tx1 = _xr(5.0, 5.75)
        asm.add_cube(t1_b, f"antler_tine1_tip_{tag}", [t1tx0, 55.23, -11.55], [t1tx1, 58.8, -10.85], material="blizzard_glow")

        # Outer tapered sweeping branch socketed into antler shaft
        b2_b = f"antler_branch_{tag}"
        asm.add_bone(b2_b, [7.15 * sgn, 50.0, -11.2], parent=b1_b, rotation=[10.0, -12.0 * sgn, 18.0 * sgn])
        m2x0, m2x1 = _xr(6.5, 11.8)
        asm.add_cube(b2_b, f"antler_branch_seg_{tag}", [m2x0, 49.42, -11.78], [m2x1, 50.58, -10.62], material="spirit_fire_cyan")

        # Second tall tapered crystal tine socketed into outer branch
        t2_b = f"antler_tine2_{tag}"
        asm.add_bone(t2_b, [8.8 * sgn, 50.1, -11.2], parent=b2_b, rotation=[6.0, 0.0, -24.0 * sgn])
        t2x0, t2x1 = _xr(8.3, 9.35)
        asm.add_cube(t2_b, f"antler_tine2_base_{tag}", [t2x0, 49.55, -11.68], [t2x1, 55.8, -10.72], material="spirit_fire_cyan")
        t2tx0, t2tx1 = _xr(8.48, 9.17)
        asm.add_cube(t2_b, f"antler_tine2_tip_{tag}", [t2tx0, 55.83, -11.52], [t2tx1, 59.8, -10.88], material="blizzard_glow")

        # Third outer crown spire socketed into outer branch tip
        t3_b = f"antler_tine3_{tag}"
        asm.add_bone(t3_b, [11.35 * sgn, 50.05, -11.2], parent=b2_b, rotation=[14.0, -6.0 * sgn, -34.0 * sgn])
        t3x0, t3x1 = _xr(10.9, 11.82)
        asm.add_cube(t3_b, f"antler_tine3_base_{tag}", [t3x0, 49.52, -11.62], [t3x1, 54.4, -10.78], material="spirit_fire_cyan")
        t3tx0, t3tx1 = _xr(11.06, 11.66)
        asm.add_cube(t3_b, f"antler_tine3_tip_{tag}", [t3tx0, 54.43, -11.48], [t3tx1, 57.6, -10.92], material="blizzard_glow")

    # 1. Idle: regal grounded stance with calm breathing and alert ear/antler survey
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.5, (0.0, 0.35, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.65, 0.0), "catmullrom"),
                ("position", 1.5, (0.0, 0.30, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (-1.8, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "neck_base": [
                ("rotation", 0.0, (-2.5, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (1.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (3.5, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.60, (-0.5, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (-2.5, 0.0, 0.0), "catmullrom"),
            ],
            "neck_upper": [
                ("rotation", 0.0, (2.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (-0.5, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.20, (-3.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.70, (0.5, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (2.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (2.0, -5.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (-1.0, 2.0, 0.0), "catmullrom"),
                ("rotation", 1.30, (-3.0, 5.0, 0.0), "catmullrom"),
                ("rotation", 1.80, (0.5, -2.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (2.0, -5.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 1.15, (0.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, -4.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 1.25, (0.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 4.0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.95, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_tip": [
                ("rotation", 0.0, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (-6.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    # 2. Walk: energetic 4-beat cervid gallop with real knee tuck and stride extension
    asm.add_animation(
        "walk", "loop", 1.2,
        {
            "body": [
                ("position", 0.0, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 0.3, (0.0, 1.4, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 0.1, 0.0), "catmullrom"),
                ("position", 0.9, (0.0, 1.3, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 0.2, 0.0), "catmullrom"),
                ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (5.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-4.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_thigh": [
                ("rotation", 0.0, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-28.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_shin": [
                ("rotation", 0.0, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.3, (36.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (24.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_thigh": [
                ("rotation", 0.0, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (22.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_shin": [
                ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.9, (36.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-8.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_thigh": [
                ("rotation", 0.0, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (24.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_shin": [
                ("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-12.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_thigh": [
                ("rotation", 0.0, (-24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-24.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_shin": [
                ("rotation", 0.0, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (22.0, 0.0, 0.0), "catmullrom"),
            ],
            "neck_base": [
                ("rotation", 0.0, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (6.0, 0.0, 0.0), "catmullrom"),
            ],
            "neck_upper": [
                ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (-4.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    # 3. Attack: coiled crouch -> dramatic front-leg rearing (-52/-56 deg) with tucked shins -> hoof stomp + antler charge
    asm.add_animation(
        "attack", "once", 2.0,
        {
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (-24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.05, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.60, (3.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.35, (0.0, -0.4, 0.6), "catmullrom"),
                ("position", 0.70, (0.0, 3.0, -0.4), "catmullrom"),
                ("position", 1.05, (0.0, 3.6, -0.8), "catmullrom"),
                ("position", 1.35, (0.0, 0.2, -1.6), "catmullrom"),
                ("position", 1.60, (0.0, 0.0, -0.5), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_thigh": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (-52.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 1.05, (-42.0, 0.0, -3.0), "catmullrom"),
                ("rotation", 1.35, (-16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.60, (-4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_thigh": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (-42.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 1.05, (-56.0, 0.0, 5.0), "catmullrom"),
                ("rotation", 1.35, (-14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.60, (-3.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.40, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (62.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (48.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.40, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (50.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (66.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_hoof": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (20.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_hoof": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_thigh": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.05, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_thigh": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.05, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (-6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (-8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "neck_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.40, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.75, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.10, (18.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.40, (26.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.70, (8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "neck_upper": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.80, (8.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.75, (5.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (6.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.20, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.50, (10.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.80, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.35, (-12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.90, (28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (-16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    # 4. Death: dignified kneel-collapse
    asm.add_animation(
        "death", "hold_on_last_frame", 1.5,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.75, (0.0, -5.0, 0.0), "catmullrom"),
                ("position", 1.5, (0.0, -10.5, 0.0), "linear"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.5, (8.0, 0.0, 18.0), "linear"),
            ],
            "fl_thigh": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (-54.0, 0.0, 0.0), "linear")],
            "fr_thigh": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (-48.0, 0.0, 0.0), "linear")],
            "fl_shin": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (76.0, 0.0, 0.0), "linear")],
            "fr_shin": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (72.0, 0.0, 0.0), "linear")],
            "neck_base": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (32.0, 0.0, 0.0), "linear")],
            "h_head": [("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.5, (16.0, 0.0, 0.0), "linear")],
        },
    )
    return asm


def _build_valkyrie_seraph_wings(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    class _ValkyrieSeraphAssembler(StudioAssembler):
        """High-density 3x-texel assembler painting layered covert plumage, fine barbs, and gold filigree."""

        def _paint_valkyrie_feather(
            self,
            atlas: np.ndarray,
            emissive_atlas: np.ndarray,
            uv: Tuple[int, int, int, int],
            is_covert: bool,
            seed: int,
            flip_u: bool,
            emissive_tip: bool,
            ramp: List[Tuple[int, int, int]],
            accent_ramp: List[Tuple[int, int, int]],
            gem_ramp: List[Tuple[int, int, int]],
        ) -> None:
            u1, v1, u2, v2 = uv
            fw = max(1, u2 - u1)
            fh = max(1, v2 - v1)
            ivory_hi = (255, 253, 248)
            ivory_mid = (242, 237, 226)
            ivory_cool = (212, 218, 232)
            ao_shadow = (176, 185, 204)
            ao_deep = (142, 152, 174)
            gold_hi = accent_ramp[min(6, len(accent_ramp) - 1)]
            gold_mid = accent_ramp[min(4, len(accent_ramp) - 1)]
            gold_dark = (128, 86, 32)
            bronze_trim = (82, 52, 22)
            tip_glow = gem_ramp[min(len(gem_ramp) - 1, max(0, len(gem_ramp) - 2))]

            def _lerp(c0: Tuple[int, int, int], c1: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
                tc = max(0.0, min(1.0, t))
                return (
                    int(round(c0[0] + (c1[0] - c0[0]) * tc)),
                    int(round(c0[1] + (c1[1] - c0[1]) * tc)),
                    int(round(c0[2] + (c1[2] - c0[2]) * tc)),
                )

            for ly in range(fh):
                v = (ly + 0.5) / float(fh)
                for lx in range(fw):
                    u_raw = (lx + 0.5) / float(fw)
                    u = (1.0 - u_raw) if flip_u else u_raw
                    jitter = (((lx * 37 + ly * 73 + seed * 19) & 15) / 15.0 - 0.5) * 0.04

                    if is_covert:
                        # 3 staggered silky overlapping covert feather rows + gilded filigree shoulder trim
                        if v < 0.13:
                            filigree_wave = abs(math.sin(u * math.pi * 3.0))
                            if v < 0.045 or (0.055 <= v <= 0.10 and filigree_wave > 0.55):
                                col = gold_hi if ((lx + ly) % 2 == 0) else gold_mid
                            elif v > 0.105:
                                col = bronze_trim
                            else:
                                col = gold_dark
                            atlas[v1 + ly, u1 + lx, :3] = col
                            atlas[v1 + ly, u1 + lx, 3] = 255
                            continue

                        rows = (
                            (0.11, 0.45, 2.0, 0.0),
                            (0.37, 0.72, 2.0, 0.5),
                            (0.63, 0.98, 2.0, 0.0),
                        )
                        hit_row = -1
                        hit_qu = 0.5
                        hit_rv = 0.0
                        hit_edge = 1.0
                        for r_idx, (rv0, rv1, n_f, phase) in enumerate(rows):
                            if v < rv0 or v > rv1:
                                continue
                            rv = (v - rv0) / max(0.05, rv1 - rv0)
                            fu = (u * n_f + phase) % 1.0
                            dist_c = abs(fu - 0.5) * 2.0
                            scallop_v = 0.78 + 0.22 * math.sqrt(max(0.0, 1.0 - min(1.0, dist_c) ** 2.0))
                            if rv <= scallop_v:
                                hit_row = r_idx
                                hit_qu = fu
                                hit_rv = rv / max(0.1, scallop_v)
                                hit_edge = scallop_v - rv

                        if hit_row < 0:
                            continue

                        dist_q = abs(hit_qu - 0.5)
                        is_rachis = dist_q < max(0.06, 0.42 / float(max(3, fw))) and hit_rv < 0.85
                        if is_rachis:
                            col = _lerp(gold_mid, gold_hi, 1.0 - 0.35 * hit_rv)
                        elif hit_edge < 0.11:
                            # Warm golden-ivory trim rim separating each shingled covert row
                            col = _lerp(gold_mid, ivory_mid, 0.45) if hit_row == 2 else _lerp(gold_mid, ao_shadow, 0.35)
                        elif hit_rv < 0.15:
                            # Soft cool slate ambient-occlusion shadow tucked under upper covert row
                            col = _lerp(ao_deep, ivory_cool, hit_rv / 0.15)
                        else:
                            # Silky diagonal feather-barb line shading radiating from central quill
                            barb_line = ((abs(hit_qu - 0.5) * 10.0 + hit_rv * 7.5) % 2.0)
                            barb_delta = -0.07 if barb_line < 0.85 else 0.06
                            side_shade = 0.08 if hit_qu < 0.5 else -0.10
                            t_shade = max(0.0, min(1.0, 0.12 + 0.38 * hit_rv - side_shade - barb_delta + 0.06 * hit_row + jitter))
                            col = _lerp(ivory_hi, ivory_cool, t_shade)
                            if hit_row == 2 and hit_rv > 0.82 and emissive_tip:
                                col = _lerp(col, tip_glow, 0.50)
                                emissive_atlas[v1 + ly, u1 + lx, :3] = col
                                emissive_atlas[v1 + ly, u1 + lx, 3] = 255
                        atlas[v1 + ly, u1 + lx, :3] = col
                        atlas[v1 + ly, u1 + lx, 3] = 255
                    else:
                        # Bold sculptural tapered flight feathers (1 broad iconic plume per panel, 0 comb fringe)
                        n_q = 1 if fw < 13 else 2
                        q_f = u * n_q
                        q_idx = min(n_q - 1, int(q_f))
                        q_u = q_f - q_idx
                        q_len = 0.98 - 0.06 * (q_idx / float(max(1, n_q - 1)))
                        if v > q_len:
                            continue
                        rv = v / max(0.1, q_len)
                        spine = 0.46 + 0.10 * math.sin(rv * math.pi * 0.90)
                        taper = max(0.0, 1.0 - 0.72 * max(0.0, (rv - 0.36) / 0.64) ** 1.45)
                        if 0.54 < rv < 0.61 and q_u > spine:
                            taper *= 0.84
                        hw = 0.48 * taper
                        dist_c = abs(q_u - spine)
                        if rv > 0.24 and dist_c > max(hw, 0.45 / float(max(3, fw // n_q))):
                            continue
                        if rv <= 0.24 and dist_c > 0.48:
                            continue

                        rachis_w = max(0.06, 0.45 / float(max(3, fw // n_q)))
                        is_glow = False
                        if rv < 0.07:
                            col = _lerp(ao_deep, gold_dark, 0.40)
                        elif dist_c <= rachis_w and rv < 0.90:
                            col = _lerp(gold_hi, gold_mid, rv)
                        elif rv >= 0.78 and emissive_tip:
                            t_tip = (rv - 0.78) / 0.22
                            col = _lerp(ivory_hi, tip_glow, 0.35 + 0.55 * t_tip)
                            is_glow = True
                        else:
                            barb_idx = int(round(rv * 18.0 + dist_c * 10.0))
                            barb_mod = 0.07 if (barb_idx % 2 == 0) else -0.09
                            vane_side = -0.10 if q_u < spine else 0.16
                            edge_ao = 0.22 * max(0.0, (dist_c / max(0.08, hw)) - 0.68)
                            t_val = max(0.0, min(1.0, 0.10 + 0.36 * rv + vane_side - barb_mod + edge_ao + jitter))
                            col = _lerp(ivory_hi, ivory_cool if t_val < 0.75 else ao_shadow, t_val)
                        atlas[v1 + ly, u1 + lx, :3] = col
                        atlas[v1 + ly, u1 + lx, 3] = 255
                        if is_glow:
                            emissive_atlas[v1 + ly, u1 + lx, :3] = col
                            emissive_atlas[v1 + ly, u1 + lx, 3] = 255

        def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
            ramps, emissive_set, surface_meta = self._build_studio_ramps()
            outline_cols = {
                k: (v[1] if surface_meta.get(k, ("auto", "auto"))[0] == "borderless" else pp._contour_color(v[3]))
                for k, v in ramps.items()
            }
            accent_ramp = ramps.get(self.accent_material, ramps["gold"])
            gem_ramp = ramps.get(self.gem_material, ramps["gold_glow"])

            cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
            face_order = ("north", "east", "south", "west", "up", "down")
            face_jobs: List[Tuple[int, int, int, int, pp.CubePart, str]] = []
            texel_scale = 3.0

            for idx, cube in enumerate(self.cubes):
                if cube.is_hitbox:
                    cube_faces[cube.uuid_str] = {
                        f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                    }
                    continue
                cube_faces[cube.uuid_str] = {}
                dx_f = abs(cube.to_xyz[0] - cube.from_xyz[0])
                dy_f = abs(cube.to_xyz[1] - cube.from_xyz[1])
                dz_f = abs(cube.to_xyz[2] - cube.from_xyz[2])
                dx = max(2, int(round(dx_f * texel_scale)))
                dy = max(2, int(round(dy_f * texel_scale)))
                dz = max(2, int(round(dz_f * texel_scale)))
                face_dims = {
                    "north": (dx, dy),
                    "south": (dx, dy),
                    "east": (dz, dy),
                    "west": (dz, dy),
                    "up": (dx, dz),
                    "down": (dx, dz),
                }
                if cube.cutout_profile:
                    c_ax = cube.cutout_axis.lower()
                    active_faces = ("east", "west") if c_ax == "x" else (("up", "down") if c_ax == "y" else ("north", "south"))
                    for fname in face_order:
                        if fname not in active_faces:
                            cube_faces[cube.uuid_str][fname] = {"uv": [0, 0, 1, 1], "texture": None}
                    for f_idx, fname in enumerate(face_order):
                        if fname not in active_faces:
                            continue
                        fw, fh = face_dims[fname]
                        face_jobs.append((max(4, fh), max(4, fw), idx, f_idx, cube, fname))
                else:
                    for f_idx, fname in enumerate(face_order):
                        fw, fh = face_dims[fname]
                        face_jobs.append((fh, fw, idx, f_idx, cube, fname))

            face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))
            pad = max(0, int(self.uv_padding))
            res_w, res_h = pp.choose_compact_atlas_resolution(
                [(fw + 2 * pad, fh + 2 * pad) for fh, fw, *_ in face_jobs]
            )
            side = max(256, max(res_w, res_h))
            res_w, res_h = side, side
            self.resolution = (res_w, res_h)

            while True:
                try:
                    packer = pp.SkylinePacker(res_w, res_h)
                    allocs: List[Tuple[int, int, int, int]] = []
                    for fh, fw, *_ in face_jobs:
                        allocs.append(packer.alloc(fw + 2 * pad, fh + 2 * pad))
                    break
                except (ValueError, RuntimeError):
                    res_w *= 2
                    res_h *= 2
                    self.resolution = (res_w, res_h)

            atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
            emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)

            for (fh, fw, idx, f_idx, cube, fname), alloc_uv in zip(face_jobs, allocs):
                ax0, ay0, _ax1, _ay1 = alloc_uv
                uv = (ax0 + pad, ay0 + pad, ax0 + pad + fw, ay0 + pad + fh)
                mat_key = cube.material if cube.material in ramps else "bronze_dark"
                ramp = ramps[mat_key]
                b_mode, g_mode = surface_meta.get(mat_key, ("auto", "auto"))
                force_em = mat_key in emissive_set
                if cube.cutout_profile:
                    back_flip = fname in ("south", "west", "down")
                    eff_flip_u = (not cube.cutout_flip_u) if back_flip else cube.cutout_flip_u
                    is_cov = cube.cutout_profile == "feather_covert"
                    self._paint_valkyrie_feather(
                        atlas,
                        emissive_atlas,
                        uv,
                        is_covert=is_cov,
                        seed=idx * 17 + f_idx * 5,
                        flip_u=eff_flip_u,
                        emissive_tip=cube.cutout_emissive_tip,
                        ramp=ramp,
                        accent_ramp=accent_ramp,
                        gem_ramp=gem_ramp,
                    )
                else:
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
                    # Add crisp dark-gold cathedral filigree edging on wing arches and backplate
                    if ("_arch_" in cube.name or cube.name == "backplate") and fw >= 4 and fh >= 4:
                        u1, v1, u2, v2 = uv
                        gold_edge = accent_ramp[min(6, len(accent_ramp) - 1)]
                        gold_deep = accent_ramp[min(3, len(accent_ramp) - 1)]
                        atlas[v1, u1:u2, :3] = gold_edge
                        atlas[v2 - 1, u1:u2, :3] = gold_deep
                        atlas[v1:v2, u1, :3] = gold_edge
                        atlas[v1:v2, u2 - 1, :3] = gold_deep
                        if fh >= 6 and fw >= 8:
                            mid_y = v1 + fh // 2
                            for lx in range(2, fw - 2, 3):
                                atlas[mid_y, u1 + lx, :3] = gold_edge
                u1, v1, u2, v2 = uv
                if pad > 0:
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

    asm = _ValkyrieSeraphAssembler(
        "valkyrie_seraph_wings",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("clasp", [8, 12, 8], parent="root")

    # Central gilded cathedral backplate clasp + deep bronze filigree trim (0 air gaps)
    asm.add_cube("clasp", "backplate", [5.8, 7.6, 6.8], [10.2, 14.8, 9.2], material="bronze_dark", detail="armor_plate")
    asm.add_inflate_trim("clasp", "backplate_trim", [5.8, 7.6, 6.8], [10.2, 14.8, 9.2], inflate=0.20, material="royal_gold")
    asm.add_cube("clasp", "clasp_pedestal", [6.5, 15.03, 7.0], [9.5, 16.6, 9.0], material="royal_gold")
    asm.add_cube(
        "clasp", "clasp_jewel_crown", [7.2, 16.96, 7.4], [8.8, 18.56, 8.6],
        origin=[8.0, 17.76, 8.0], rotation=[0.0, 0.0, 45.0], material="spirit_fire_cyan", detail="magma_core",
    )
    asm.add_cube("clasp", "clasp_gem", [7.0, 9.8, 5.77], [9.0, 12.6, 6.57], material="spirit_fire_cyan", detail="magma_core")
    asm.add_cube("clasp", "clasp_keel", [6.8, 5.8, 7.1], [9.2, 7.37, 8.9], material="bronze_dark")

    # 3-tier S-curved upward-arching seraph wings with stepped overlapping covert & swept flight feather tiers
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wr = f"{side}_wing_root"
        wm = f"{side}_wing_mid"
        wo = f"{side}_wing_outer"

        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        # Tier 1: Rising +45 deg gilded shoulder arch + shingled upper coverts & swept inner flight feathers
        asm.add_bone(wr, [8.0 + 2.45 * sgn, 13.4, 8.0], parent="clasp", rotation=[0.0, -16.0 * sgn, 10.0 * sgn])
        x0, x1 = _xb(2.50, 9.05)
        asm.add_cube(
            wr, f"{side}_arch_in", [x0, 12.0, 7.3], [x1, 13.5, 8.7],
            origin=[8.0 + 2.50 * sgn, 13.5, 8.0], rotation=[0.0, 0.0, 45.0 * sgn],
            material="bronze_dark", detail="armor_trim",
        )
        asm.add_inflate_trim(
            wr, f"{side}_arch_in_trim", [x0, 12.0, 7.3], [x1, 13.5, 8.7],
            inflate=0.18, origin=[8.0 + 2.50 * sgn, 13.5, 8.0], rotation=[0.0, 0.0, 45.0 * sgn], material="royal_gold",
        )
        for ci, (ca, cb, cz, cy0, cy1) in enumerate((
            (2.5, 5.7, 6.78, 6.4, 13.5),
            (4.5, 7.8, 6.92, 7.4, 15.6),
            (6.4, 9.6, 7.06, 8.6, 17.6),
        )):
            cx0, cx1 = _xb(ca, cb)
            asm.add_cutout_plane(
                wr, f"{side}_cov_1_{ci}", [cx0, cy0, cz], [cx1, cy1, cz],
                plane_axis="z", profile="feather_covert", material="seraph_feather",
                origin=[8.0 + ca * sgn, cy1, cz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0),
            )
        for fi, (fa, fb, fz, fy0, fy1) in enumerate((
            (2.6, 5.7, 8.94, 2.0, 11.4),
            (4.6, 7.8, 9.08, 2.6, 13.0),
            (6.6, 9.8, 9.22, 3.4, 14.8),
        )):
            fx0, fx1 = _xb(fa, fb)
            asm.add_cutout_plane(
                wr, f"{side}_feath_1_{fi}", [fx0, fy0, fz], [fx1, fy1, fz],
                plane_axis="z", profile="feather_primary", material="seraph_feather",
                origin=[8.0 + fb * sgn, fy1, fz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0), emissive_tip=(fi == 1),
            )

        # Tier 2: Soaring +22.5 deg cathedral boom + stepped upper/mid coverts & sweeping secondaries
        asm.add_bone(wm, [8.0 + 7.55 * sgn, 18.2, 8.0], parent=wr, rotation=[0.0, -14.0 * sgn, 4.0 * sgn])
        x0, x1 = _xb(7.65, 14.55)
        asm.add_cube(
            wm, f"{side}_arch_mid", [x0, 17.2, 7.3], [x1, 18.6, 8.7],
            origin=[8.0 + 7.65 * sgn, 18.6, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="bronze_dark", detail="armor_trim",
        )
        asm.add_inflate_trim(
            wm, f"{side}_arch_mid_trim", [x0, 17.2, 7.3], [x1, 18.6, 8.7],
            inflate=0.18, origin=[8.0 + 7.65 * sgn, 18.6, 8.0], rotation=[0.0, 0.0, 22.5 * sgn], material="royal_gold",
        )
        for ci, (ca, cb, cz, cy0, cy1) in enumerate((
            (7.7, 11.0, 6.76, 10.8, 18.2),
            (10.0, 13.3, 6.90, 11.6, 19.3),
            (12.2, 15.5, 7.04, 12.4, 20.1),
        )):
            cx0, cx1 = _xb(ca, cb)
            asm.add_cutout_plane(
                wm, f"{side}_cov_2_{ci}", [cx0, cy0, cz], [cx1, cy1, cz],
                plane_axis="z", profile="feather_covert", material="seraph_feather",
                origin=[8.0 + ca * sgn, cy1, cz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0),
            )
        for mi, (ma, mb, mz, my0, my1) in enumerate((
            (8.2, 11.4, 8.78, 7.4, 16.6),
            (10.8, 14.0, 8.92, 8.4, 17.8),
        )):
            mx0, mx1 = _xb(ma, mb)
            asm.add_cutout_plane(
                wm, f"{side}_midcov_2_{mi}", [mx0, my0, mz], [mx1, my1, mz],
                plane_axis="z", profile="feather_covert", material="seraph_feather",
                origin=[8.0 + mb * sgn, my1, mz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0), emissive_tip=(mi == 1),
            )
        for fi, (fa, fb, fz, fy0, fy1) in enumerate((
            (7.8, 11.0, 9.08, 3.8, 16.4),
            (10.1, 13.4, 9.22, 5.0, 17.6),
            (12.4, 15.7, 9.36, 6.4, 18.6),
        )):
            fx0, fx1 = _xb(fa, fb)
            asm.add_cutout_plane(
                wm, f"{side}_pinion_2_{fi}", [fx0, fy0, fz], [fx1, fy1, fz],
                plane_axis="z", profile="feather_primary", material="seraph_feather",
                origin=[8.0 + fb * sgn, fy1, fz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0), emissive_tip=(fi == 2),
            )

        # Tier 3: Sweeping -22.5 deg S-curve outer wingtip spar + radiant primary pinions
        asm.add_bone(wo, [8.0 + 14.85 * sgn, 21.0, 8.0], parent=wm, rotation=[0.0, -14.0 * sgn, -6.0 * sgn])
        x0, x1 = _xb(14.95, 20.8)
        asm.add_cube(
            wo, f"{side}_arch_out", [x0, 20.2, 7.4], [x1, 21.4, 8.6],
            origin=[8.0 + 14.95 * sgn, 21.4, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="bronze_dark", detail="armor_trim",
        )
        asm.add_inflate_trim(
            wo, f"{side}_arch_out_trim", [x0, 20.2, 7.4], [x1, 21.4, 8.6],
            inflate=0.16, origin=[8.0 + 14.95 * sgn, 21.4, 8.0], rotation=[0.0, 0.0, -22.5 * sgn], material="royal_gold",
        )
        for ci, (ca, cb, cz, cy0, cy1) in enumerate((
            (14.8, 18.0, 6.84, 13.8, 20.0),
            (17.0, 20.2, 7.00, 13.4, 19.0),
        )):
            cx0, cx1 = _xb(ca, cb)
            asm.add_cutout_plane(
                wo, f"{side}_cov_3_{ci}", [cx0, cy0, cz], [cx1, cy1, cz],
                plane_axis="z", profile="feather_covert", material="seraph_feather",
                origin=[8.0 + ca * sgn, cy1, cz], rotation=[0.0, 0.0, 22.5 * sgn],
                flip_u=(sgn < 0),
            )
        for fi, (fa, fb, fz, fy0, fy1, fang) in enumerate((
            (15.0, 18.2, 8.88, 8.2, 19.6, 22.5),
            (16.8, 20.0, 9.02, 9.4, 19.2, 22.5),
            (18.4, 21.5, 9.16, 11.2, 18.8, 45.0),
            (19.6, 22.6, 9.30, 13.4, 18.4, 45.0),
        )):
            fx0, fx1 = _xb(fa, fb)
            asm.add_cutout_plane(
                wo, f"{side}_primary_3_{fi}", [fx0, fy0, fz], [fx1, fy1, fz],
                plane_axis="z", profile="feather_primary",
                material="seraph_feather",
                origin=[8.0 + fa * sgn, fy1, fz], rotation=[0.0, 0.0, fang * sgn],
                flip_u=(sgn < 0), emissive_tip=(fi >= 2),
            )

    # 4 cosmetic wing animations ONLY (idle, glide, divine_flare, fold_tuck)
    def _wing_wave_tracks(dur: float, amp_root: float, amp_mid: float, amp_out: float, sweep_y: float) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
        tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
        steps = 12
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            for b_idx, (suffix, amp, lag) in enumerate((
                ("wing_root", amp_root, 0.0),
                ("wing_mid", amp_mid, 0.72),
                ("wing_outer", amp_out, 1.42),
            )):
                bname = f"{side}_{suffix}"
                kfs: List[Tuple[str, float, Tuple[float, float, float], str]] = []
                for s in range(steps + 1):
                    u = s / float(steps)
                    t = round(u * dur, 4)
                    ph = 2.0 * math.pi * u - lag
                    # Asymmetric bird wingbeat: crisp power downstroke + buoyant glide recovery
                    w = 0.78 * math.sin(ph) + 0.34 * math.sin(2.0 * ph) + 0.14 * math.sin(3.0 * ph)
                    ry = (-sweep_y * (0.6 + 0.25 * b_idx) * w) * sgn
                    rz = (amp * w) * sgn
                    kfs.append(("rotation", t, (0.0, round(ry, 3), round(rz, 3)), "catmullrom"))
                tr[bname] = kfs
        return tr

    asm.add_animation("idle", "loop", 2.0, _wing_wave_tracks(2.0, 12.0, 15.0, 18.0, 8.0))
    asm.add_animation("glide", "loop", 1.6, _wing_wave_tracks(1.6, 18.0, 22.0, 26.0, 14.0))
    asm.add_animation(
        "divine_flare", "once", 1.8,
        {
            "clasp": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.45, (0.0, -0.3, 0.0), "catmullrom"),
                ("position", 0.65, (0.0, 2.4, 0.0), "catmullrom"),
                ("position", 1.15, (0.0, 1.4, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing_root": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (4.0, -20.0, -8.0), "catmullrom"),
                ("rotation", 0.65, (-8.0, 12.0, 26.0), "catmullrom"),
                ("rotation", 1.10, (-5.0, 8.0, 20.0), "catmullrom"),
                ("rotation", 1.50, (2.0, -3.0, -2.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_wing_root": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (4.0, 20.0, 8.0), "catmullrom"),
                ("rotation", 0.65, (-8.0, -12.0, -26.0), "catmullrom"),
                ("rotation", 1.10, (-5.0, -8.0, -20.0), "catmullrom"),
                ("rotation", 1.50, (2.0, 3.0, 2.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (0.0, -16.0, -10.0), "catmullrom"),
                ("rotation", 0.72, (0.0, 10.0, 22.0), "catmullrom"),
                ("rotation", 1.20, (0.0, 6.0, 14.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_wing_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (0.0, 16.0, 10.0), "catmullrom"),
                ("rotation", 0.72, (0.0, -10.0, -22.0), "catmullrom"),
                ("rotation", 1.20, (0.0, -6.0, -14.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "left_wing_outer": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (0.0, -16.0, -10.0), "catmullrom"),
                ("rotation", 0.80, (0.0, 12.0, 20.0), "catmullrom"),
                ("rotation", 1.28, (0.0, 6.0, 12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "right_wing_outer": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (0.0, 16.0, 10.0), "catmullrom"),
                ("rotation", 0.80, (0.0, -12.0, -20.0), "catmullrom"),
                ("rotation", 1.28, (0.0, -6.0, -12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        "fold_tuck", "hold_on_last_frame", 1.2,
        {
            "left_wing_root": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (4.0, -34.0, -22.0), "catmullrom"),
                ("rotation", 1.2, (4.0, -38.0, -26.0), "linear"),
            ],
            "right_wing_root": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (4.0, 34.0, 22.0), "catmullrom"),
                ("rotation", 1.2, (4.0, 38.0, 26.0), "linear"),
            ],
            "left_wing_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, -26.0, -18.0), "catmullrom"),
            ],
            "right_wing_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 26.0, 18.0), "catmullrom"),
            ],
            "left_wing_outer": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, -18.0, -14.0), "catmullrom"),
            ],
            "right_wing_outer": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 18.0, 14.0), "catmullrom"),
            ],
        },
    )
    return asm


def _build_wayfarer_adventurer_backpack(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    """Resculpted Wayfarer Adventurer Backpack (48 cubes, >=45% rotated, 7 bones, cosmetic clips only)."""
    asm = StudioAssembler(
        "wayfarer_adventurer_backpack",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("pack", [8.0, 8.0, 8.0], parent="root")

    # 1. Layered Leather Rucksack Body + Corner Reinforcements + Straps & Brass Buckles
    asm.add_cube("pack", "bag_bottom_pad", [2.2, 0.0, 4.2], [13.8, 1.5, 12.1], material="dark_oak")
    asm.add_inflate_trim("pack", "bag_bottom_trim", [2.2, 0.0, 4.2], [13.8, 1.5, 12.1], inflate=0.16, material="royal_gold")
    asm.add_cube("pack", "bag_main", [2.5, 1.6, 4.5], [13.5, 14.4, 11.8], material="leather", detail="crate_panel")
    asm.add_cutout_plane(
        "pack", "tassel_strap_l", [4.6, 4.2, 0.8], [6.2, 7.0, 0.8],
        plane_axis="z", profile="feather_covert", material="crimson_cloth",
    )
    asm.add_cutout_plane(
        "pack", "tassel_strap_r", [9.8, 4.2, 0.8], [11.4, 7.0, 0.8],
        plane_axis="z", profile="feather_covert", material="crimson_cloth", flip_u=True,
    )
    asm.add_cube(
        "pack", "bag_corner_fl", [1.0, 1.8, 3.0], [1.9, 4.4, 3.9],
        origin=[1.45, 3.1, 3.45], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "pack", "bag_corner_fr", [14.1, 1.8, 3.0], [15.0, 4.4, 3.9],
        origin=[14.55, 3.1, 3.45], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("pack", "front_pouch", [3.8, 2.2, 2.0], [12.2, 8.6, 4.4], material="leather_light", detail="armor_trim")
    asm.add_cube(
        "pack", "front_pouch_flap", [3.8, 8.7, 1.8], [12.2, 10.1, 3.6],
        origin=[8.0, 8.7, 3.6], rotation=[22.5, 0.0, 0.0], material="leather",
    )
    asm.add_cube("pack", "strap_l", [4.6, 10.2, 3.5], [6.2, 14.4, 4.4], material="dark_oak")
    asm.add_cube("pack", "strap_r", [9.8, 10.2, 3.5], [11.4, 14.4, 4.4], material="dark_oak")
    asm.add_cube(
        "pack", "buckle_l", [4.4, 7.2, 1.0], [6.4, 9.2, 1.9],
        origin=[5.4, 8.2, 1.45], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cube(
        "pack", "buckle_r", [9.6, 7.2, 1.0], [11.6, 9.2, 1.9],
        origin=[10.6, 8.2, 1.45], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cube(
        "pack", "front_crest_badge", [7.1, 4.2, 1.0], [8.9, 6.0, 1.9],
        origin=[8.0, 5.1, 1.45], rotation=[0.0, 0.0, 45.0], material="royal_gold",
    )

    # Articulated Top Leather Flap (flush 0.08v seam to bedroll above!)
    asm.add_bone("top_flap", [8.0, 14.5, 11.8], parent="pack")
    asm.add_cube("top_flap", "flap_cap", [2.2, 14.5, 3.6], [13.8, 15.72, 12.2], material="leather_light")
    asm.add_cube(
        "top_flap", "flap_lip_f", [2.6, 13.4, 2.5], [13.4, 14.45, 3.5],
        origin=[8.0, 14.45, 3.5], rotation=[22.5, 0.0, 0.0], material="leather",
    )

    # Side Pockets + Angled Corked Ruby & Mana Potion Flasks
    asm.add_cube("pack", "pocket_l", [13.6, 2.4, 5.2], [16.2, 8.6, 11.0], material="leather_light")
    asm.add_cube(
        "pack", "pocket_buckle_l", [16.3, 6.2, 7.4], [17.1, 7.8, 8.8],
        origin=[16.7, 7.0, 8.1], rotation=[45.0, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "pack", "potion_ruby", [14.2, 9.1, 5.7], [15.8, 11.8, 7.3],
        origin=[15.0, 9.1, 6.5], rotation=[0.0, 0.0, -22.5], material="crimson_glow",
    )
    asm.add_cube(
        "pack", "potion_cork_1", [15.4, 11.7, 6.0], [16.4, 12.7, 7.0],
        origin=[15.9, 12.2, 6.5], rotation=[0.0, 0.0, -22.5], material="oak_wood",
    )
    asm.add_cube(
        "pack", "potion_mana", [14.2, 9.1, 8.7], [15.8, 11.8, 10.3],
        origin=[15.0, 9.1, 9.5], rotation=[0.0, 0.0, -22.5], material="cyan_glow",
    )
    asm.add_cube(
        "pack", "potion_cork_2", [15.4, 11.7, 9.0], [16.4, 12.7, 10.0],
        origin=[15.9, 12.2, 9.5], rotation=[0.0, 0.0, -22.5], material="oak_wood",
    )
    asm.add_cube("pack", "pocket_r", [0.4, 2.4, 5.2], [2.4, 8.6, 11.0], material="leather_light")

    # Dangling Brass Compass Charm attached cleanly flush (0.05v seam) to outer left side of bag_main
    asm.add_bone("compass_charm", [13.55, 12.6, 4.9], parent="pack")
    asm.add_cube("compass_charm", "compass_chain", [13.56, 11.4, 4.55], [14.35, 12.6, 5.25], material="royal_gold")
    asm.add_cube(
        "compass_charm", "compass_body", [13.95, 9.2, 4.3], [15.35, 10.8, 5.5],
        origin=[14.65, 10.0, 4.9], rotation=[0.0, 0.0, 45.0], material="royal_gold",
    )
    asm.add_cube(
        "compass_charm", "compass_face", [14.15, 9.5, 3.4], [15.15, 10.5, 4.15],
        origin=[14.65, 10.0, 3.78], rotation=[0.0, 0.0, 45.0], material="cyan_glow",
    )

    # 2. Faceted Rolled Crimson Bedroll Strapped Across Top (parented to top_flap for tight 0-gap joint!)
    asm.add_bone("bedroll", [8.0, 16.5, 8.0], parent="top_flap")
    asm.add_cube("bedroll", "bedroll_r", [1.0, 15.8, 5.4], [4.1, 20.1, 10.6], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "bedroll", "bedroll_strap_r", [4.2, 16.6, 5.8], [5.8, 20.4, 10.2],
        origin=[5.0, 18.5, 8.0], rotation=[22.5, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube("bedroll", "bedroll_mid", [5.9, 15.8, 5.4], [10.1, 20.1, 10.6], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "bedroll", "bedroll_strap_l", [10.2, 16.6, 5.8], [11.8, 20.4, 10.2],
        origin=[11.0, 18.5, 8.0], rotation=[-22.5, 0.0, 0.0], material="royal_gold",
    )
    asm.add_cube("bedroll", "bedroll_l", [11.9, 15.8, 5.4], [15.0, 20.1, 10.6], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "bedroll", "bedroll_cap_l", [15.1, 16.2, 5.9], [16.0, 19.7, 10.1],
        origin=[15.55, 17.95, 8.0], rotation=[45.0, 0.0, 0.0], material="parchment",
    )
    asm.add_cube(
        "bedroll", "bedroll_cap_r", [0.0, 16.2, 5.9], [0.9, 19.7, 10.1],
        origin=[0.45, 17.95, 8.0], rotation=[45.0, 0.0, 0.0], material="parchment",
    )
    asm.add_cube(
        "bedroll", "bedroll_crown_ridge", [6.1, 20.5, 6.8], [9.9, 21.4, 9.2],
        origin=[8.0, 20.95, 8.0], rotation=[22.5, 0.0, 0.0], material="shrine_vermilion",
    )

    # 3. Strapped Adventurer Mini-Pickaxe & Rolled Map Tube on Back
    asm.add_cube(
        "pack", "tool_handle", [7.3, 2.8, 12.2], [8.7, 13.0, 13.6],
        origin=[8.0, 7.9, 12.9], rotation=[0.0, 0.0, 22.5], material="oak_wood",
    )
    asm.add_cube(
        "pack", "tool_head_l", [8.8, 13.1, 12.2], [12.4, 14.5, 13.6],
        origin=[8.8, 13.8, 12.9], rotation=[0.0, 0.0, -22.5], material="mithril_silver",
    )
    asm.add_cube(
        "pack", "tool_head_r", [2.6, 13.8, 12.2], [5.8, 15.2, 13.6],
        origin=[5.8, 14.5, 12.9], rotation=[0.0, 0.0, 22.5], material="mithril_silver",
    )
    asm.add_cube(
        "pack", "map_scroll_back", [1.6, 3.2, 12.3], [3.6, 10.2, 14.3],
        origin=[2.6, 6.7, 13.3], rotation=[0.0, 45.0, 0.0], material="parchment",
    )

    # 4. Dangling Warm Brass Trail Lantern on Right-Side Curved Hook
    asm.add_bone("lantern_arm", [-0.4, 12.8, 8.0], parent="pack")
    asm.add_cube("lantern_arm", "lan_bracket", [-3.4, 12.4, 7.2], [2.4, 13.6, 8.8], material="royal_gold")
    asm.add_cube(
        "lantern_arm", "lan_bracket_brace", [-0.6, 10.6, 7.4], [1.2, 12.2, 8.6],
        origin=[1.2, 12.2, 8.0], rotation=[0.0, 0.0, 45.0], material="brass",
    )
    asm.add_bone("lantern", [-2.6, 12.2, 8.0], parent="lantern_arm")
    asm.add_cube("lantern", "lan_ring", [-3.1, 10.8, 7.5], [-2.1, 12.3, 8.5], material="royal_gold")
    asm.add_cube(
        "lantern", "lan_cap", [-4.2, 9.6, 6.4], [-1.0, 10.7, 9.6],
        origin=[-2.6, 10.15, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "lantern", "lan_glow", [-3.7, 6.2, 6.9], [-1.5, 9.5, 9.1],
        origin=[-2.6, 7.85, 8.0], rotation=[0.0, 45.0, 0.0], material="gold_glow", detail="magma_core",
    )
    asm.add_cube(
        "lantern", "lan_base", [-4.2, 5.0, 6.4], [-1.0, 6.1, 9.6],
        origin=[-2.6, 5.55, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "lantern", "lan_finial", [-3.1, 3.8, 7.5], [-2.1, 4.9, 8.5],
        origin=[-2.6, 4.35, 8.0], rotation=[0.0, 45.0, 0.0], material="brass",
    )

    # Proper 3 Cosmetic Backpack Animations ONLY: idle, walk_sway, inspect (ZERO attack/death!)
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "pack": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.65, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern": [
                ("rotation", 0.0, (-8.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 1.0, (8.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 2.0, (-8.0, 0.0, 6.0), "catmullrom"),
            ],
            "compass_charm": [
                ("rotation", 0.0, (0.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, -10.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        "walk_sway", "loop", 1.6,
        {
            "pack": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, -4.5), "catmullrom"),
                ("rotation", 0.8, (0.0, 0.0, 4.5), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, -4.5), "catmullrom"),
            ],
            "bedroll": [
                ("rotation", 0.0, (-3.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (-3.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (4.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.6, (-3.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_arm": [
                ("rotation", 0.0, (0.0, 0.0, -5.0), "catmullrom"),
                ("rotation", 0.36, (0.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 0.76, (0.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 1.16, (0.0, 0.0, 7.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, -5.0), "catmullrom"),
            ],
            "lantern": [
                ("rotation", 0.0, (-14.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 0.48, (24.0, 0.0, -24.0), "catmullrom"),
                ("rotation", 0.88, (-24.0, 0.0, 24.0), "catmullrom"),
                ("rotation", 1.28, (20.0, 0.0, -20.0), "catmullrom"),
                ("rotation", 1.6, (-14.0, 0.0, 12.0), "catmullrom"),
            ],
            "compass_charm": [
                ("rotation", 0.0, (0.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 0.4, (8.0, 0.0, 22.0), "catmullrom"),
                ("rotation", 0.8, (-8.0, 0.0, -22.0), "catmullrom"),
                ("rotation", 1.2, (6.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 1.6, (0.0, 0.0, -18.0), "catmullrom"),
            ],
        },
    )
    asm.add_animation(
        "inspect", "once", 1.8,
        {
            "pack": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.42, (0.0, 0.2, 0.0), "catmullrom"),
                ("position", 0.68, (0.0, 2.2, 0.0), "catmullrom"),
                ("position", 1.18, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 1.55, (0.0, 0.3, 0.0), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (2.0, -6.0, 2.0), "catmullrom"),
                ("rotation", 0.68, (-10.0, -28.0, 8.0), "catmullrom"),
                ("rotation", 1.15, (6.0, 24.0, -6.0), "catmullrom"),
                ("rotation", 1.55, (-2.0, 4.0, 2.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "top_flap": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (2.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.72, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.22, (-20.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_arm": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.40, (0.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.66, (0.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 1.06, (0.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.48, (4.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 0.78, (30.0, 0.0, -36.0), "catmullrom"),
                ("rotation", 1.18, (-30.0, 0.0, 34.0), "catmullrom"),
                ("rotation", 1.56, (10.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "compass_charm": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.44, (0.0, -6.0, -6.0), "catmullrom"),
                ("rotation", 0.74, (0.0, 42.0, 34.0), "catmullrom"),
                ("rotation", 1.20, (0.0, -32.0, -28.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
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
    **archetypes_v6.V61_ASSET_ARCHETYPES,
    "celestial_runestone_portal": "prop_furniture",
    "clockwork_titan_boss": "biped_boss",
    "lunar_lotus_crop": "prop_furniture",
    "aqua_slime_spirit_pet": "aquatic_fish",
    "kitsune_miko_guardian_hybrid": "biped_boss",
    "oni_shogun_overlord_hybrid": "biped_boss",
    "astral_archmage_sanctum_hybrid": "wraith",
    "starlight_fairy_companion_hybrid": "wraith",
    "plushie_snow_fox_chibi": "prop_furniture",
    "plushie_moon_bunny_chibi": "prop_furniture",
    "breezy_meadow_lantern_fox_vanilla": "kitsune_fox",
    "seraphim_archangel_wings_ornate": "wings",
    "solaris_sunblade_katana_relic": "weapon",
    "obsidian_frost_predator_dragon": "dragon",
    "tempest_blade_samurai_cinematic": "biped_boss",
    "sakura_shrine_maiden_anime": "biped_boss",
    "celestial_constellation_ascend_kfx": "biped_boss",
    "frost_glacier_shatter_kfx": "biped_boss",
    "sakura_petal_vortex_kfx": "biped_boss",
    "abyssal_reaper_chains_kfx": "biped_boss",
    "solar_supernova_pillar_kfx": "biped_boss",
    "jade_dragon_spirit_kfx": "biped_boss",
    "emberforge_blacksmith_scene": "biped_boss",
    "sakura_lantern_tavern_scene": "biped_boss",
    "celestial_class_select_podium_scene": "biped_boss",
    "arcane_alchemist_sanctum_scene": "biped_boss",
    "leviathan_sea_serpent_boss": "dragon",
    "valkyrie_celestial_paladin_boss": "biped_boss",
    "astrum_chronos_scythe_3d": "weapon",
    "spirit_blossom_tanuki_pet": "kitsune_fox",
    "dwarven_runeforge_golem_mount": "quadruped_mount",
    "void_eclipse_singularity_kfx": "biped_boss",
    "celestial_nine_tailed_empress_boss": "biped_boss",
    "stormwing_griffin_mount": "quadruped_mount",
    "astral_butterfly_blade_3d": "weapon",
    "sakura_spirit_lantern_scene": "prop_furniture",
    "phoenix_rebirth_supernova_kfx": "biped_boss",
    "coral_leviathan_fishing_trophy": "aquatic_fish",
    "astral_chronos_loot_crate": "prop_furniture",
    "seraphic_valkyrie_spear_halberd_3d": "weapon",
    "frostbound_wendigo_behemoth_boss": "biped_boss",
    "celestial_cloud_koi_mount": "aquatic_fish",
    "ancient_waystone_obelisk_scene": "prop_furniture",
    "thunder_kirin_judgment_kfx": "biped_boss",
    "celestial_blade_dancer_heroine": "biped_boss",
    "silverfang_fenrir_guardian": "quadruped_mount",
    "primordial_blue_geode_sanctuary_scene": "prop_furniture",
    "returned_veyra_infirmary_awakening_scene": "biped_boss",
    "ancient_class_awakening_portal_scene": "prop_furniture",
    "scourge_siege_catapult_prop": "prop_furniture",
    "exotic_warrior_solar_greatsword_3d": "weapon",
    "exotic_mage_astral_staff_3d": "weapon",
    "exotic_ranger_wind_longbow_3d": "weapon",
    "exotic_rogue_nightblade_daggers_3d": "weapon",
    "exotic_druid_heartwood_totem_3d": "weapon",
    "exotic_mystic_rift_focus_3d": "weapon",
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
        # Strict VFX hiding in idle/walk/death (0 VFX_LEAK_IN_IDLE!)
        _hide_vfx_in_clips(bb_out, bones, ("vfx_foxfire_orbit", "wisp_l", "wisp_r"), clips=("idle", "walk", "death"))

        # 9 staggered undulating tails in idle/walk (3 segments/tail with 38 deg phase lag)
        for cname, dur, base_a, tip_a, freq in (
            ("idle", 2.0, 9.0, 22.0, 1.0),
            ("walk", 1.2, 13.0, 28.0, 2.0),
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

        # Explosive 3-bone IK pounce + whip-snap spring tails (high crest_factor >= 2.0) + burst foxfire wisps
        atk_dur = 1.8
        pounce_tracks: Dict[str, List[Dict[str, Any]]] = {}
        body_pos = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.26,
            strike_frac=0.12,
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
            strike_frac=0.12,
            hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(12.0, 0.0, 0.0),
            strike_rot=(-24.0, 0.0, 0.0),
            overshoot_deg=6.0,
            settle_rot=(0.0, 0.0, 0.0),
            channel="rotation",
            bone_name="body",
            anim_name="attack",
        )
        # Whip-snap combat arc on all 9 tails driven by damped spring follow-through!
        for tidx in range(9):
            fan_sgn = (tidx - 4) * 3.5
            lead = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur,
                anticipation_frac=0.26,
                strike_frac=0.12,
                hitstop_frac=0.14,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(-14.0, -fan_sgn, 0.0),
                strike_rot=(26.0, fan_sgn * 1.4, 0.0),
                overshoot_deg=7.0,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=f"tail_{tidx}_base",
                anim_name="attack",
            )
            sp = anim_engine.simulate_damped_spring_chain(
                lead,
                [f"tail_{tidx}_mid", f"tail_{tidx}_tip"],
                duration=atk_dur,
                stiffness=46.0,
                damping=6.6,
                gain=1.18,
                samples=13,
                anim_name="attack",
            )
            pounce_tracks[f"tail_{tidx}_base"] = lead
            pounce_tracks.update(sp)

        leg_keys = [
            ("fl", "leg_fl_thigh", "leg_fl_shin", "leg_fl_paw", 2.55, -3.4, False),
            ("fr", "leg_fr_thigh", "leg_fr_shin", "leg_fr_paw", -2.55, -3.4, False),
            ("bl", "leg_bl_thigh", "leg_bl_shin", "leg_bl_paw", 2.55, 4.7, True),
            ("br", "leg_br_thigh", "leg_br_shin", "leg_br_paw", -2.55, 4.7, True),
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
                hip_pt = (cx, 6.0 + b_dy, cz)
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
        orb_sc = anim_engine.generate_vfx_pulse_keyframes(
            t_on=0.35, t_peak=0.72, t_off=1.52, peak_scale=1.32, duration=atk_dur,
            bone_name="vfx_foxfire_orbit", anim_name="attack",
        )
        orb_rot = [
            anim_engine.make_keyframe("rotation", 0.0, (0.0, 0.0, 0.0), "linear", "kit:atk:orb:r0"),
            anim_engine.make_keyframe("rotation", 0.45, (0.0, 90.0, 0.0), "catmullrom", "kit:atk:orb:r1"),
            anim_engine.make_keyframe("rotation", 1.05, (0.0, 540.0, 0.0), "catmullrom", "kit:atk:orb:r2"),
            anim_engine.make_keyframe("rotation", 1.8, (0.0, 720.0, 0.0), "linear", "kit:atk:orb:r3"),
        ]
        pounce_tracks["vfx_foxfire_orbit"] = orb_sc + orb_rot
        for wname in ("wisp_l", "wisp_r"):
            pounce_tracks[wname] = [
                anim_engine.make_keyframe("scale", 0.0, (1.0, 1.0, 1.0), "linear", f"kit:atk:{wname}:s0"),
                anim_engine.make_keyframe("scale", atk_dur, (1.0, 1.0, 1.0), "linear", f"kit:atk:{wname}:s1"),
            ]
        _patch_anim_clip(bb_out, bones, "attack", pounce_tracks)

    elif asset_id in ("infernal_elder_dragon", "glacier_frost_dragon"):
        breath_bones = (
            ("vfx_blizzard_core", "vfx_blizzard_mid", "vfx_blizzard_tip")
            if "vfx_blizzard_core" in bones
            else ("vfx_fire_core", "vfx_fire_mid", "vfx_fire_tip")
        )
        _hide_vfx_in_clips(bb_out, bones, breath_bones)
        # Soaring high-dihedral wing flaps keep huge 115v+ wings cleanly above floor plane (0 FLOOR_CLIPPING!)
        for cname, dur, w_amp in (("idle", 2.0, 12.0), ("walk", 1.2, 16.0)):
            w_tr = anim_engine.generate_wing_flap_chain(
                {
                    "left": ["left_wing_arm", "left_wing_hand", "left_wing_tip"],
                    "right": ["right_wing_arm", "right_wing_hand", "right_wing_tip"],
                },
                duration=dur,
                flap_amp_deg=w_amp,
                fold_lag_deg=38.0,
                sweep_amp_deg=8.0,
                samples=13,
                anim_name=cname,
            )
            _patch_anim_clip(bb_out, bones, cname, w_tr)
        # Staggered forward fire/frost breath jet + jaw roar + lifted S-wave neck (zero FLOOR_CLIPPING!)
        atk_dur = 2.0
        jaw_kfs = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.22,
            strike_frac=0.14,
            hitstop_frac=0.24,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(-4.0, 0.0, 0.0),
            strike_rot=(40.0, 0.0, 0.0),
            overshoot_deg=4.5,
            settle_rot=(0.0, 0.0, 0.0),
            bone_name="jaw",
            anim_name="attack",
        )
        neck_lead = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur,
            anticipation_frac=0.24,
            strike_frac=0.14,
            hitstop_frac=0.22,
            start_rot=(0.0, 0.0, 0.0),
            windup_rot=(-14.0, -10.0, 2.0),
            strike_rot=(5.0, 14.0, -2.0),
            overshoot_deg=2.5,
            settle_rot=(0.0, 0.0, 0.0),
            bone_name="neck_1",
            anim_name="attack",
        )
        fire_tracks: Dict[str, List[Dict[str, Any]]] = {"jaw": jaw_kfs, "neck_1": neck_lead}
        fire_tracks.update(
            anim_engine.simulate_damped_spring_chain(
                neck_lead, ["neck_2", "h_head"], duration=atk_dur, stiffness=44.0, damping=7.6, gain=0.38, anim_name="attack"
            )
        )
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            w_chain = [f"{side}_wing_arm", f"{side}_wing_hand", f"{side}_wing_tip"]
            # Maintain >= 35 deg outward V-dihedral across recovery so wings never form a goalpost arch
            w_lead = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur,
                anticipation_frac=0.24,
                strike_frac=0.16,
                hitstop_frac=0.22,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(4.0, -8.0 * sgn, 14.0 * sgn),
                strike_rot=(-4.0, 10.0 * sgn, -10.0 * sgn),
                overshoot_deg=4.0,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=w_chain[0],
                anim_name="attack",
            )
            fire_tracks[w_chain[0]] = w_lead
            fire_tracks.update(
                anim_engine.simulate_damped_spring_chain(
                    w_lead, w_chain[1:], duration=atk_dur, stiffness=44.0, damping=7.4, gain=0.40, anim_name="attack"
                )
            )
        for idx, (vname, t_on, t_pk, t_off) in enumerate((
            (breath_bones[0], 0.42, 0.72, 1.32),
            (breath_bones[1], 0.50, 0.82, 1.40),
            (breath_bones[2], 0.58, 0.92, 1.48),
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
        # Keep greatsword windup/cleave wide outside crown horns (0 WEAPON_SELF_CLIP!)
        scaled_ik["arm_r_upper"] = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.14, hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-46.0, 22.0, -26.0),
            strike_rot=(36.0, 26.0, -18.0), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="arm_r_upper", anim_name="attack",
        )
        scaled_ik["arm_r_forearm"] = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.30, strike_frac=0.14, hitstop_frac=0.14,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-8.0, 10.0, -10.0),
            strike_rot=(10.0, 6.0, 0.0), overshoot_deg=3.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="arm_r_forearm", anim_name="attack",
        )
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
            _hide_vfx_in_clips(bb_out, bones, vfx_names, clips=("idle", "walk", "death"))
        # Hovering counter-rotating shoulder shards in idle/walk
        for cname, dur in (("idle", 2.0), ("walk", 1.2)):
            sh_tr: Dict[str, List[Dict[str, Any]]] = {}
            for sname, sgn in (("left_crystal_float", 1.0), ("right_crystal_float", -1.0)):
                kfs = []
                for idx in range(9):
                    u = idx / 8.0
                    t = u * dur
                    dy = 2.2 * math.sin(2.0 * math.pi * u + (0.0 if sgn > 0 else math.pi))
                    kfs.append(anim_engine.make_keyframe("position", t, (0.0, dy, 0.0), "catmullrom", f"col:{cname}:{sname}:p:{idx}"))
                    kfs.append(anim_engine.make_keyframe("rotation", t, (0.0, 180.0 * sgn * u, 0.0), "catmullrom", f"col:{cname}:{sname}:r:{idx}"))
                sh_tr[sname] = kfs
            _patch_anim_clip(bb_out, bones, cname, sh_tr)

        # Seismic smash attack: grounded stance + double-arm slam + crisp curved crystalline arc ribbons
        atk_dur = 2.0
        atk_tr: Dict[str, List[Dict[str, Any]]] = {}
        atk_tr["chest"] = anim_engine.generate_combat_arc_keyframes(
            duration=atk_dur, anticipation_frac=0.28, strike_frac=0.14, hitstop_frac=0.16,
            start_rot=(0.0, 0.0, 0.0), windup_rot=(-16.0, 0.0, 0.0),
            strike_rot=(24.0, 0.0, 0.0), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
            bone_name="chest", anim_name="attack",
        )
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            u_kfs = anim_engine.generate_combat_arc_keyframes(
                duration=atk_dur, anticipation_frac=0.28, strike_frac=0.14, hitstop_frac=0.16,
                start_rot=(0.0, 0.0, 0.0), windup_rot=(-108.0, 10.0 * sgn, 14.0 * sgn),
                strike_rot=(32.0, -8.0 * sgn, -10.0 * sgn), overshoot_deg=7.0, settle_rot=(0.0, 0.0, 0.0),
                bone_name=f"{side}_arm_upper", anim_name="attack",
            )
            sp = anim_engine.simulate_damped_spring_chain(
                u_kfs, [f"{side}_forearm", f"{side}_gauntlet"],
                duration=atk_dur, stiffness=46.0, damping=7.2, gain=0.45, anim_name="attack",
            )
            atk_tr[f"{side}_arm_upper"] = u_kfs
            atk_tr.update(sp)
        for vname, t0, tp, t1 in (
            ("vfx_crystal_arc_l", 0.72, 0.94, 1.56),
            ("vfx_crystal_arc_r", 0.72, 0.94, 1.56),
            ("vfx_seismic_wave", 0.78, 1.02, 1.66),
        ):
            if vname in bones:
                sc = anim_engine.generate_vfx_pulse_keyframes(
                    t_on=t0, t_peak=tp, t_off=t1, peak_scale=1.18, duration=atk_dur,
                    bone_name=vname, anim_name="attack",
                )
                rot = anim_engine.generate_combat_arc_keyframes(
                    duration=atk_dur, anticipation_frac=0.32, strike_frac=0.16, hitstop_frac=0.16,
                    start_rot=(0.0, 0.0, 0.0), windup_rot=(0.0, -14.0, 0.0),
                    strike_rot=(0.0, 20.0, 0.0), overshoot_deg=5.0, settle_rot=(0.0, 0.0, 0.0),
                    bone_name=vname, anim_name="attack",
                )
                atk_tr[vname] = sc + rot
        _patch_anim_clip(bb_out, bones, "attack", atk_tr, duration=atk_dur)

    elif asset_id in archetypes_v6.V61_BUILDERS:
        archetypes_v6.apply_v61_physics_animations(
            bb_out, bones, asset_id, _patch_anim_clip, _hide_vfx_in_clips
        )

    bb_out = anim_engine.apply_secondary_spring_pass(bb_out, clip_names=("idle", "walk", "attack"))
    return bb_out


def _build_celestial_serpent_dragon(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return archetypes_v6.build_celestial_serpent_dragon(StudioAssembler, palette_override=palette_override)


def _build_crimson_phoenix_boss(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return archetypes_v6.build_crimson_phoenix_boss(StudioAssembler, palette_override=palette_override)


def _build_shogun_samurai_boss(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return archetypes_v6.build_shogun_samurai_boss(StudioAssembler, palette_override=palette_override)


def _build_abyssal_arachnid_queen(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return archetypes_v6.build_abyssal_arachnid_queen(StudioAssembler, palette_override=palette_override)


def _lazy_marketplace_v66() -> Any:
    import importlib
    return importlib.import_module("omni_marketplace_v66")


def _build_celestial_runestone_portal(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_marketplace_v66().build_celestial_runestone_portal(palette_override=palette_override)
    for anim in asm.animations:
        if str(anim.get("name", "")).strip().lower() == "attack":
            anim["name"] = "activate"
    return asm


def _build_clockwork_titan_boss(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_marketplace_v66().build_clockwork_titan_boss(palette_override=palette_override)
    if "ef_furnace_core" not in asm.bones:
        asm.add_bone("ef_furnace_core", [0.0, 26.5, -5.8], parent="torso")
    return asm


def _attach_lunar_lotus_crop_physics(asm: StudioAssembler) -> None:
    """Attach the full 7-clip Crop Physics suite (zero attack clip) to mature lunar_lotus_crop."""
    asm.use_physics_anim = False
    asm.animations.clear()

    # 1. idle_sway: gentle multi-bone harmonic breeze sway (zero VFX leak)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "vfx_pollen_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.4, (0.0, 0.0, 0.0), "linear"),
        ],
    }
    for bname, amp_z, amp_x, phase in (
        ("plant", 2.4, 1.2, 0.0),
        ("lotus_stalk", 4.6, 2.2, 0.65),
        ("lotus_bloom", 7.4, 3.4, 1.30),
        ("float_stardust", 9.0, 4.2, 1.95),
    ):
        if bname not in asm.bones:
            continue
        tr: List[Tuple[str, float, Tuple[float, float, float], str]] = []
        for i in range(9):
            u = i / 8.0
            t = round(u * 2.4, 4)
            rz = amp_z * math.sin(2.0 * math.pi * u - phase)
            rx = amp_x * math.cos(2.0 * math.pi * u - phase)
            tr.append(("rotation", t, (round(rx, 3), 0.0, round(rz, 3)), "catmullrom"))
        if bname == "float_stardust":
            tr.extend([
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ])
        idle_tracks[bname] = tr
    asm.add_animation("idle_sway", "loop", 2.4, idle_tracks)

    # 2. grow_pop: squash-and-stretch stage growth burst
    grow_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "plant": [
            ("scale", 0.0, (0.58, 0.42, 0.58), "catmullrom"),
            ("scale", 0.16, (1.16, 0.86, 1.16), "catmullrom"),
            ("scale", 0.34, (0.94, 1.18, 0.94), "catmullrom"),
            ("scale", 0.52, (1.03, 0.97, 1.03), "catmullrom"),
            ("scale", 0.65, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "lotus_bloom": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.32, (0.0, 48.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_pollen_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.20, (0.95, 0.95, 0.95), "catmullrom"),
            ("scale", 0.46, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.65, (0.0, 0.0, 0.0), "linear"),
        ],
    }
    asm.add_animation("grow_pop", "once", 0.65, grow_tracks)

    # 3-6. Directional damped-spring rustles (rustle_n, rustle_s, rustle_e, rustle_w)
    for rname, px, pz in (
        ("rustle_n", -22.0, 0.0),
        ("rustle_s", 22.0, 0.0),
        ("rustle_e", 0.0, -22.0),
        ("rustle_w", 0.0, 22.0),
    ):
        rtracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
            "vfx_pollen_burst": [
                ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("scale", 0.85, (0.0, 0.0, 0.0), "linear"),
            ],
        }
        for bname, mult, lag in (
            ("plant", 0.55, 0.0),
            ("lotus_stalk", 0.90, 0.06),
            ("lotus_bloom", 1.25, 0.12),
            ("float_stardust", 1.50, 0.16),
        ):
            if bname not in asm.bones:
                continue
            tr = []
            for i in range(11):
                u = i / 10.0
                t = round(u * 0.85, 4)
                uu = max(0.0, (u - lag) / max(0.01, 1.0 - lag))
                env = math.exp(-4.0 * uu) * math.sin(2.5 * math.pi * uu) if (0.0 < uu < 1.0) else 0.0
                tr.append(("rotation", t, (round(px * mult * env, 3), 0.0, round(pz * mult * env, 3)), "catmullrom"))
            rtracks[bname] = tr
        asm.add_animation(rname, "once", 0.85, rtracks)

    # 7. harvest_burst: grounded squash-and-pop shimmer + pollen burst
    harvest_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "plant": [
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 0.14, (1.16, 0.84, 1.16), "catmullrom"),
            ("scale", 0.32, (0.92, 1.22, 0.92), "catmullrom"),
            ("scale", 0.56, (1.04, 0.96, 1.04), "catmullrom"),
            ("scale", 0.85, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "lotus_bloom": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (0.0, 190.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "float_stardust": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.28, (0.0, 3.2, 0.0), "catmullrom"),
            ("position", 0.60, (0.0, 1.4, 0.0), "catmullrom"),
            ("position", 0.85, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "vfx_pollen_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.14, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.34, (1.24, 1.24, 1.24), "catmullrom"),
            ("scale", 0.64, (1.04, 1.04, 1.04), "catmullrom"),
            ("scale", 0.85, (0.0, 0.0, 0.0), "linear"),
        ],
    }
    asm.add_animation("harvest_burst", "once", 0.85, harvest_tracks)


def _build_lunar_lotus_crop_stage(stage: int, palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_marketplace_v66().build_lunar_lotus_crop_stage(stage, palette_override=palette_override)
    if int(stage) == 3:
        _attach_lunar_lotus_crop_physics(asm)
    return asm


def _build_lunar_lotus_crop(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _build_lunar_lotus_crop_stage(3, palette_override=palette_override)


def _build_aqua_slime_spirit_pet(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_marketplace_v66().build_aqua_slime_spirit_pet(palette_override=palette_override)


def _lazy_hybrid_v67() -> Any:
    import importlib
    return importlib.import_module("omni_hybrid_studio")


def _build_kitsune_miko_guardian_hybrid(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_hybrid_v67().build_kitsune_miko_guardian_hybrid(palette_override=palette_override)
    if "ef_spirit_ofuda" not in asm.bones:
        asm.add_bone("ef_spirit_ofuda", [0.0, 20.0, -5.0], parent="torso")
    return asm


def _build_oni_shogun_overlord_hybrid(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_hybrid_v67().build_oni_shogun_overlord_hybrid(palette_override=palette_override)
    if "ef_flame_crest" not in asm.bones:
        asm.add_bone("ef_flame_crest", [0.0, 24.0, -5.0], parent="torso")
    return asm


def _build_astral_archmage_sanctum_hybrid(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_hybrid_v67().build_astral_archmage_sanctum_hybrid(palette_override=palette_override)
    if "ef_astral_sigil" not in asm.bones:
        asm.add_bone("ef_astral_sigil", [0.0, 22.0, -5.0], parent="torso")
    return asm


def _build_starlight_fairy_companion_hybrid(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_hybrid_v67().build_starlight_fairy_companion_hybrid(palette_override=palette_override)


def _lazy_style_schools_v69() -> Any:
    import importlib
    return importlib.import_module("omni_style_schools")


def _lazy_commercial_pack() -> Any:
    import importlib
    return importlib.import_module("omni_commercial_pack")


def _lazy_bb_plugin_gen() -> Any:
    import importlib
    return importlib.import_module("omni_bb_plugin_gen")


def _lazy_sound_synth() -> Any:
    import importlib
    return importlib.import_module("omni_sound_synth")


def _lazy_killeffects_scenes() -> Any:
    import importlib
    return importlib.import_module("omni_killeffects_scenes")


def _lazy_plugin_ecosystem() -> Any:
    import importlib
    return importlib.import_module("omni_plugin_ecosystem")


def _lazy_dragon_phoenix_v7() -> Any:
    import importlib
    return importlib.import_module("omni_dragon_phoenix_v7")


def _lazy_boss_organic_v7() -> Any:
    import importlib
    return importlib.import_module("omni_boss_organic_v7")


def _lazy_model_remaker() -> Any:
    import importlib
    return importlib.import_module("omni_model_remaker")


def _lazy_nextgen_v74() -> Any:
    import importlib
    return importlib.import_module("omni_nextgen_v74")


def _make_nextgen_v74_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], StudioAssembler]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
        return _lazy_nextgen_v74().BUILDERS[asset_id](palette_override)
    return _builder


def _lazy_feathered_v77() -> Any:
    import importlib
    return importlib.import_module("omni_feathered_masters_v77")


def _make_feathered_v77_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], StudioAssembler]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
        return _lazy_feathered_v77().BUILDERS[asset_id](palette_override)
    return _builder


def _lazy_centennial_v79() -> Any:
    import importlib
    return importlib.import_module("omni_centennial_masters_v79")


def _make_centennial_v79_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], StudioAssembler]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
        return _lazy_centennial_v79().BUILDERS[asset_id](palette_override)
    return _builder


def _lazy_clean_humanoids_v95() -> Any:
    import importlib
    return importlib.import_module("omni_clean_humanoids_v95")


def _lazy_clean_creatures_v95() -> Any:
    import importlib
    return importlib.import_module("omni_clean_creatures_v95")


def _lazy_skin_shader() -> Any:
    import importlib
    return importlib.import_module("omni_skin_shader")


def _lazy_model_judge() -> Any:
    import importlib
    return importlib.import_module("omni_model_judge")


def _lazy_anim_craft() -> Any:
    import importlib
    return importlib.import_module("omni_anim_craft")


def _lazy_exotic_ui_v110() -> Any:
    import importlib
    return importlib.import_module("omni_exotic_cinematic_ui")


def _lazy_exotic_3d_v110() -> Any:
    import importlib
    return importlib.import_module("omni_exotic_cinematic_3d")


def _lazy_exotic_order_weapon(order_name: str) -> Any:
    import importlib
    return importlib.import_module(f"omni_exotic_order_{order_name}")


def _extract_bbmodel_embedded_pngs(
    bb_dict: Mapping[str, Any],
) -> Tuple[Optional[bytes], Optional[bytes]]:
    """Decode embedded diffuse and emissive PNG textures from a Blockbench dict."""
    albedo_b: Optional[bytes] = None
    emissive_b: Optional[bytes] = None
    for tex in bb_dict.get("textures") or []:
        if not isinstance(tex, Mapping):
            continue
        src = str(tex.get("source") or "")
        if "base64," not in src:
            continue
        try:
            raw = base64.b64decode(src.split("base64,", 1)[1])
        except Exception:
            continue
        name = str(tex.get("name") or "").lower()
        if name.endswith("_e.png") or "_emissive" in name:
            emissive_b = raw
        elif albedo_b is None:
            albedo_b = raw
    return albedo_b, emissive_b


def _encode_png_best_filter(base_png: bytes, arr_2d: np.ndarray) -> bytes:
    """Losslessly re-compress a 1-bpp indexed PNG IDAT using the smallest scanline filter."""
    if arr_2d.ndim != 2 or not base_png.startswith(pp.PNG_MAGIC):
        return base_png
    h, _w = arr_2d.shape
    sig = base_png[:8]
    pos = 8
    chunks: List[Tuple[bytes, bytes]] = []
    while pos + 12 <= len(base_png):
        ln = struct.unpack(">I", base_png[pos : pos + 4])[0]
        ct = base_png[pos + 4 : pos + 8]
        cd = base_png[pos + 8 : pos + 8 + ln]
        pos += 12 + ln
        if ct in (b"IHDR", b"PLTE", b"tRNS", b"IEND"):
            chunks.append((ct, cd))
    if not chunks or chunks[-1][0] != b"IEND":
        return base_png

    left = np.zeros_like(arr_2d)
    left[:, 1:] = arr_2d[:, :-1]
    up_prev = np.zeros_like(arr_2d)
    up_prev[1:, :] = arr_2d[:-1, :]
    sub = ((arr_2d.astype(np.int16) - left.astype(np.int16)) & 0xFF).astype(np.uint8)
    up = ((arr_2d.astype(np.int16) - up_prev.astype(np.int16)) & 0xFF).astype(np.uint8)
    f0 = np.concatenate([np.zeros((h, 1), dtype=np.uint8), arr_2d], axis=1).tobytes()
    f1 = np.concatenate([np.full((h, 1), 1, dtype=np.uint8), sub], axis=1).tobytes()
    f2 = np.concatenate([np.full((h, 1), 2, dtype=np.uint8), up], axis=1).tobytes()
    best_idat = min((zlib.compress(p, 9) for p in (f0, f1, f2)), key=len)

    out = bytearray(sig)
    for ct, cd in chunks:
        if ct == b"IEND":
            out.extend(
                struct.pack(">I", len(best_idat))
                + b"IDAT"
                + best_idat
                + struct.pack(">I", zlib.crc32(b"IDAT" + best_idat) & 0xFFFFFFFF)
            )
        out.extend(
            struct.pack(">I", len(cd))
            + ct
            + cd
            + struct.pack(">I", zlib.crc32(ct + cd) & 0xFFFFFFFF)
        )
    cand = bytes(out)
    return cand if len(cand) < len(base_png) else base_png


def _lossless_optimize_png_bytes(raw_png: bytes) -> bytes:
    """Losslessly optimize PNG bytes via palette ordering, compact tRNS, and best scanline filter."""
    if not raw_png or not raw_png.startswith(pp.PNG_MAGIC):
        return raw_png
    try:
        im = Image.open(io.BytesIO(raw_png))
        im.load()
    except Exception:
        return raw_png

    best = raw_png
    if im.mode == "P":
        arr = np.asarray(im, dtype=np.uint8)
        pal_raw = im.getpalette()
        if pal_raw:
            n_pal = len(pal_raw) // 3
            pal = np.array(pal_raw, dtype=np.uint8).reshape(n_pal, 3)
            trns_raw = im.info.get("transparency", None)
            alphas = np.full(n_pal, 255, dtype=np.uint8)
            if isinstance(trns_raw, bytes):
                t_len = min(len(trns_raw), n_pal)
                alphas[:t_len] = np.frombuffer(trns_raw, dtype=np.uint8)[:t_len]
            elif isinstance(trns_raw, int) and 0 <= trns_raw < n_pal:
                alphas[trns_raw] = 0
            used = np.unique(arr)
            if len(used) > 0:
                used_rgb = pal[used]
                used_a = alphas[used]
                luma = 0.299 * used_rgb[:, 0] + 0.587 * used_rgb[:, 1] + 0.114 * used_rgb[:, 2]
                order = np.lexsort((used_rgb[:, 2], used_rgb[:, 1], used_rgb[:, 0], luma, used_a == 255))
                new_used = used[order]
                remap = np.zeros(256, dtype=np.uint8)
                for new_i, old_i in enumerate(new_used):
                    remap[int(old_i)] = new_i
                new_arr = remap[arr]
                new_pal = pal[new_used]
                new_a = alphas[new_used]
                p_im = Image.fromarray(new_arr, mode="P")
                full_pal = np.zeros((256, 3), dtype=np.uint8)
                full_pal[: len(new_pal)] = new_pal
                p_im.putpalette(full_pal.reshape(-1).tolist())
                non_op = np.where(new_a < 255)[0]
                b0 = io.BytesIO()
                if len(non_op) > 0:
                    trns = bytes(new_a[: int(non_op[-1]) + 1].tolist())
                    p_im.save(b0, format="PNG", transparency=trns, optimize=True, compress_level=9)
                else:
                    p_im.save(b0, format="PNG", optimize=True, compress_level=9)
                cand_base = b0.getvalue()
                cand_filt = _encode_png_best_filter(cand_base, new_arr)
                for cand in (cand_base, cand_filt):
                    if len(cand) < len(best):
                        best = cand
        return best

    rgba = im.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8).copy()
    zero_a = arr[:, :, 3] == 0
    if zero_a.any():
        arr[zero_a, :3] = 0
    rgba_clean = Image.fromarray(arr, mode="RGBA")
    b_rgba = io.BytesIO()
    rgba_clean.save(b_rgba, format="PNG", optimize=True, compress_level=9)
    if len(b_rgba.getvalue()) < len(best):
        best = b_rgba.getvalue()
    if not (arr[:, :, 3] < 255).any():
        b_rgb = io.BytesIO()
        rgba_clean.convert("RGB").save(b_rgb, format="PNG", optimize=True, compress_level=9)
        if len(b_rgb.getvalue()) < len(best):
            best = b_rgb.getvalue()

    u32 = np.ascontiguousarray(arr).view(np.uint32).reshape(-1)
    uniq = np.unique(u32)
    if 0 < len(uniq) <= 256:
        uniq_rgba = uniq.view(np.uint8).reshape(-1, 4)
        luma = 0.299 * uniq_rgba[:, 0] + 0.587 * uniq_rgba[:, 1] + 0.114 * uniq_rgba[:, 2]
        order = np.lexsort((uniq_rgba[:, 2], uniq_rgba[:, 1], uniq_rgba[:, 0], luma, uniq_rgba[:, 3] == 255))
        uniq_rgba = uniq_rgba[order]
        uniq_sorted = uniq[order]
        lut = {int(v): i for i, v in enumerate(uniq_sorted)}
        idx = np.fromiter((lut[int(v)] for v in u32), dtype=np.uint8, count=len(u32)).reshape(arr.shape[:2])
        p_im = Image.fromarray(idx, mode="P")
        full_pal = np.zeros((256, 3), dtype=np.uint8)
        full_pal[: len(uniq_rgba)] = uniq_rgba[:, :3]
        p_im.putpalette(full_pal.reshape(-1).tolist())
        non_op = np.where(uniq_rgba[:, 3] < 255)[0]
        b_p = io.BytesIO()
        if len(non_op) > 0:
            trns = bytes(uniq_rgba[: int(non_op[-1]) + 1, 3].tolist())
            p_im.save(b_p, format="PNG", transparency=trns, optimize=True, compress_level=9)
        else:
            p_im.save(b_p, format="PNG", optimize=True, compress_level=9)
        cand_base = b_p.getvalue()
        cand_filt = _encode_png_best_filter(cand_base, idx)
        for cand in (cand_base, cand_filt):
            if len(cand) < len(best):
                best = cand
    return best


def _optimize_png_bytes_for_pack(raw_png: bytes, colors: int = 256) -> bytes:
    """Compact RGBA PNG bytes to 8-bit indexed RGBA when smaller, preserving exact zero-alpha."""
    if not raw_png:
        return raw_png
    best = _lossless_optimize_png_bytes(raw_png)
    if len(best) <= 4096:
        return best
    try:
        im = Image.open(io.BytesIO(raw_png)).convert("RGBA")
    except Exception:
        return best
    arr = np.asarray(im, dtype=np.uint8)
    buf = io.BytesIO()
    if int((arr[:, :, 3] > 0).sum()) == 0:
        q = Image.new("P", im.size, 0)
        q.putpalette([0, 0, 0] * 256)
        q.save(buf, format="PNG", transparency=0, optimize=True, compress_level=9)
    else:
        q = im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=0)
        q.save(buf, format="PNG", optimize=True, compress_level=9)
    opt = _lossless_optimize_png_bytes(buf.getvalue())
    return opt if len(opt) < len(best) else best


def _round_compact_floats(obj: Any, ndigits: int = 3) -> Any:
    if isinstance(obj, float):
        r = round(obj, ndigits)
        return int(r) if r == int(r) else r
    if isinstance(obj, list):
        return [_round_compact_floats(x, ndigits) for x in obj]
    if isinstance(obj, dict):
        return {k: _round_compact_floats(v, ndigits) for k, v in obj.items()}
    return obj


def _compact_bbmodel_for_pack(bb_doc: Mapping[str, Any], colors: int = 256) -> Dict[str, Any]:
    """Return a compact, RFC-4122-valid copy of a bbmodel for ZIP distribution without altering geometry."""
    doc = json.loads(json.dumps(bb_doc))
    for tex in doc.get("textures") or []:
        if not isinstance(tex, dict):
            continue
        src = str(tex.get("source") or "")
        if "base64," in src:
            try:
                raw_p = base64.b64decode(src.split("base64,", 1)[1])
                opt_p = _optimize_png_bytes_for_pack(raw_p, colors=colors)
                tex["source"] = "data:image/png;base64," + base64.b64encode(opt_p).decode("ascii")
            except Exception:
                pass

    uid_map: Dict[str, str] = {}

    def _map_uid(raw_u: str) -> str:
        if raw_u not in uid_map:
            uid_map[raw_u] = f"00000000-0000-4000-8000-{len(uid_map) + 1:012x}"
        return uid_map[raw_u]

    if "elements" in doc and isinstance(doc["elements"], list):
        doc["elements"] = _round_compact_floats(doc["elements"], 3)
        for el in doc["elements"]:
            if isinstance(el, dict) and isinstance(el.get("uuid"), str):
                el["uuid"] = _map_uid(el["uuid"])

    if "groups" in doc and isinstance(doc["groups"], list):
        doc["groups"] = _round_compact_floats(doc["groups"], 3)
        for grp in doc["groups"]:
            if isinstance(grp, dict) and isinstance(grp.get("uuid"), str):
                grp["uuid"] = _map_uid(grp["uuid"])

    def _remap_outliner(nodes: Any) -> Any:
        if not isinstance(nodes, list):
            return nodes
        out: List[Any] = []
        for node in nodes:
            if isinstance(node, str):
                out.append(_map_uid(node))
            elif isinstance(node, dict):
                nd = _round_compact_floats(node, 3)
                if isinstance(nd.get("uuid"), str):
                    nd["uuid"] = _map_uid(nd["uuid"])
                if "children" in nd:
                    nd["children"] = _remap_outliner(nd["children"])
                out.append(nd)
            else:
                out.append(node)
        return out

    if "outliner" in doc:
        doc["outliner"] = _remap_outliner(doc["outliner"])

    for anim in doc.get("animations") or []:
        if not isinstance(anim, dict):
            continue
        if isinstance(anim.get("uuid"), str):
            anim["uuid"] = _map_uid(anim["uuid"])
        if isinstance(anim.get("length"), float):
            rl = round(anim["length"], 3)
            anim["length"] = int(rl) if rl == int(rl) else rl
        raw_animators = anim.get("animators")
        if isinstance(raw_animators, dict):
            new_animators: Dict[str, Any] = {}
            for ak, aval in raw_animators.items():
                nk = _map_uid(ak) if ak in uid_map else ak
                if isinstance(aval, dict):
                    for kf in aval.get("keyframes") or []:
                        if not isinstance(kf, dict):
                            continue
                        kf.pop("uuid", None)
                        if kf.get("color") == -1:
                            kf.pop("color", None)
                        if isinstance(kf.get("time"), float):
                            rt = round(kf["time"], 3)
                            kf["time"] = int(rt) if rt == int(rt) else rt
                        for dp in kf.get("data_points") or []:
                            if not isinstance(dp, dict):
                                continue
                            for ax in ("x", "y", "z"):
                                if ax in dp:
                                    try:
                                        fv = round(float(dp[ax]), 2)
                                        dp[ax] = str(int(fv)) if fv == int(fv) else str(fv)
                                    except Exception:
                                        pass
                new_animators[nk] = aval
            anim["animators"] = new_animators
    return doc


class _CleanSkinDictAdapter:
    """StudioAssembler-compatible wrapper around a pre-built Clean-Skin v9.6 bbmodel dict."""

    def __init__(self, asset_id: str, bb_dict: Dict[str, Any]) -> None:
        self.model_name = asset_id
        self.uv_padding = 1
        self._bb_dict = bb_dict

    def build_dict(self) -> Tuple[Dict[str, Any], bytes, bytes]:
        import base64

        albedo_b = b""
        emissive_b = b""
        for tex in self._bb_dict.get("textures") or []:
            src = str(tex.get("source") or "")
            raw = base64.b64decode(src.split(",", 1)[1]) if "," in src else b""
            name = str(tex.get("name") or "")
            if name.endswith("_e.png"):
                emissive_b = raw
            elif not albedo_b:
                albedo_b = raw
        if not emissive_b and albedo_b:
            w_img, h_img = Image.open(io.BytesIO(albedo_b)).size
            buf = io.BytesIO()
            Image.new("RGBA", (w_img, h_img), (0, 0, 0, 0)).save(buf, format="PNG")
            emissive_b = buf.getvalue()
        return self._bb_dict, albedo_b, emissive_b


def _make_clean_skin_v96_builder(
    asset_id: str,
    kind: str,
) -> Callable[[Optional[Mapping[str, str]]], Any]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> Any:
        del palette_override
        if kind == "humanoid":
            bb_doc = _lazy_clean_humanoids_v95().build_clean_humanoid(asset_id)
        else:
            bb_doc = _lazy_clean_creatures_v95().build_clean_creature(asset_id)
        return _CleanSkinDictAdapter(asset_id, bb_doc)
    return _builder


def build_clean_skin_v96(asset_id: str) -> Dict[str, Any]:
    """Build one of the 8 Wave v9.6 Clean-Skin flagship models directly as a .bbmodel dict."""
    if asset_id in CLEAN_SKIN_V96_HUMANOID_IDS:
        return _lazy_clean_humanoids_v95().build_clean_humanoid(asset_id)
    if asset_id in CLEAN_SKIN_V96_CREATURE_IDS:
        return _lazy_clean_creatures_v95().build_clean_creature(asset_id)
    raise KeyError(f"Unknown Clean-Skin v9.6 asset_id '{asset_id}'")


_EXOTIC_V110_WEAPON_MODULE_MAP: Dict[str, Tuple[str, str]] = {
    "exotic_warrior_solar_greatsword_3d": ("warrior", "build_exotic_warrior_solar_greatsword_3d"),
    "exotic_mage_astral_staff_3d": ("mage", "build_exotic_mage_astral_staff_3d"),
    "exotic_ranger_wind_longbow_3d": ("ranger", "build_exotic_ranger_wind_longbow_3d"),
    "exotic_rogue_nightblade_daggers_3d": ("rogue", "build_exotic_rogue_nightblade_daggers_3d"),
    "exotic_druid_heartwood_totem_3d": ("druid", "build_exotic_druid_heartwood_totem_3d"),
    "exotic_mystic_rift_focus_3d": ("mystic", "build_exotic_mystic_rift_focus_3d"),
}

_EXOTIC_V110_SCENE_BUILDER_MAP: Dict[str, str] = {
    "primordial_blue_geode_sanctuary_scene": "build_primordial_blue_geode_sanctuary_scene",
    "returned_veyra_infirmary_awakening_scene": "build_returned_veyra_infirmary_awakening_scene",
    "ancient_class_awakening_portal_scene": "build_ancient_class_awakening_portal_scene",
    "scourge_siege_catapult_prop": "build_scourge_siege_catapult_prop",
}


def build_exotic_v110_bbmodel(asset_id: str) -> Dict[str, Any]:
    """Build one of the 10 Wave v11.0 Exotic Clean-Skin 3D models directly as a .bbmodel dict."""
    if asset_id in _EXOTIC_V110_SCENE_BUILDER_MAP:
        fn = getattr(_lazy_exotic_3d_v110(), _EXOTIC_V110_SCENE_BUILDER_MAP[asset_id])
        return fn()
    if asset_id in _EXOTIC_V110_WEAPON_MODULE_MAP:
        order_name, fn_name = _EXOTIC_V110_WEAPON_MODULE_MAP[asset_id]
        fn = getattr(_lazy_exotic_order_weapon(order_name), fn_name)
        return fn()
    raise KeyError(f"Unknown Exotic v11.0 3D asset_id '{asset_id}'")


def _make_exotic_v110_3d_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], Any]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> Any:
        del palette_override
        bb_doc = build_exotic_v110_bbmodel(asset_id)
        return _CleanSkinDictAdapter(asset_id, bb_doc)
    return _builder


def _make_dragon_phoenix_v7_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], StudioAssembler]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
        return _lazy_dragon_phoenix_v7().BUILDERS[asset_id](palette_override=palette_override)
    return _builder


def _make_boss_organic_v7_builder(
    asset_id: str,
) -> Callable[[Optional[Mapping[str, str]]], StudioAssembler]:
    def _builder(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
        return _lazy_boss_organic_v7().ORGANIC_BOSS_BUILDERS[asset_id](palette_override=palette_override)
    return _builder


def _build_celestial_constellation_ascend_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_celestial_constellation_ascend_kfx(palette_override=palette_override)


def _build_frost_glacier_shatter_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_frost_glacier_shatter_kfx(palette_override=palette_override)


def _build_sakura_petal_vortex_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_sakura_petal_vortex_kfx(palette_override=palette_override)


def _build_abyssal_reaper_chains_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_abyssal_reaper_chains_kfx(palette_override=palette_override)


def _build_solar_supernova_pillar_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_solar_supernova_pillar_kfx(palette_override=palette_override)


def _build_jade_dragon_spirit_kfx(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_jade_dragon_spirit_kfx(palette_override=palette_override)


def _build_emberforge_blacksmith_scene(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_emberforge_blacksmith_scene(palette_override=palette_override)


def _build_sakura_lantern_tavern_scene(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_sakura_lantern_tavern_scene(palette_override=palette_override)


def _build_celestial_class_select_podium_scene(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_celestial_class_select_podium_scene(palette_override=palette_override)


def _build_arcane_alchemist_sanctum_scene(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_killeffects_scenes().build_arcane_alchemist_sanctum_scene(palette_override=palette_override)


def _build_plushie_snow_fox_chibi(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_style_schools_v69().build_plushie_snow_fox_chibi(palette_override=palette_override)


def _build_plushie_moon_bunny_chibi(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_style_schools_v69().build_plushie_moon_bunny_chibi(palette_override=palette_override)


def _build_breezy_meadow_lantern_fox_vanilla(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_style_schools_v69().build_breezy_meadow_lantern_fox_vanilla(palette_override=palette_override)


def _build_seraphim_archangel_wings_ornate(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_style_schools_v69().build_seraphim_archangel_wings_ornate(palette_override=palette_override)
    for anim in asm.animations:
        if str(anim.get("name", "")).strip().lower() == "attack":
            anim["name"] = "divine_flare"
    existing_names = {str(a.get("name", "")).strip().lower() for a in asm.animations}
    if "glide" not in existing_names:
        glide_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
        for i_bone in asm.bones:
            low = i_bone.lower()
            if ("left" in low or "_l_" in low) and "wing" in low:
                glide_tracks[i_bone] = [
                    ("rotation", 0.0, (-4.0, 20.0, 12.0), "catmullrom"),
                    ("rotation", 0.9, (-1.0, 26.0, 18.0), "catmullrom"),
                    ("rotation", 1.8, (-4.0, 20.0, 12.0), "catmullrom"),
                ]
            elif ("right" in low or "_r_" in low) and "wing" in low:
                glide_tracks[i_bone] = [
                    ("rotation", 0.0, (-4.0, -20.0, -12.0), "catmullrom"),
                    ("rotation", 0.9, (-1.0, -26.0, -18.0), "catmullrom"),
                    ("rotation", 1.8, (-4.0, -20.0, -12.0), "catmullrom"),
                ]
            elif low.startswith("vfx_"):
                glide_tracks[i_bone] = [
                    ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
                    ("scale", 1.8, (0.0, 0.0, 0.0), "linear"),
                ]
        if glide_tracks:
            asm.add_animation("glide", "loop", 1.8, glide_tracks)
    return asm


def _build_solaris_sunblade_katana_relic(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_style_schools_v69().build_solaris_sunblade_katana_relic(palette_override=palette_override)
    anchors = [
        (12.2, 28.4, 8.0, 0.0),
        (3.0, 24.4, 8.0, 45.0),
        (12.0, 18.0, 8.0, -45.0),
        (2.4, 14.2, 8.0, 22.5),
        (8.0, 32.4, 5.8, 0.0),
    ]
    return weapon_polish.polish_existing_weapon_assembler(
        asm,
        parent_bone="hilt",
        anchor_points=anchors,
        palette_rgb=(255, 248, 206),
        material="gold_glow",
        blade_bone="blade",
        charm_bone="solar_runes",
        slash_style="cleave",
        card_size=1.9,
    )


def _build_obsidian_frost_predator_dragon(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    return _lazy_style_schools_v69().build_obsidian_frost_predator_dragon(palette_override=palette_override)


def _build_tempest_blade_samurai_cinematic(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_style_schools_v69().build_tempest_blade_samurai_cinematic(palette_override=palette_override)
    if not any(b.startswith("ef_") for b in asm.bones):
        parent_b = "torso" if "torso" in asm.bones else ("body" if "body" in asm.bones else "root")
        asm.add_bone("ef_tempest_arc", [0.0, 22.0, -5.0], parent=parent_b)
    return asm


def _build_sakura_shrine_maiden_anime(palette_override: Optional[Mapping[str, str]] = None) -> StudioAssembler:
    asm = _lazy_style_schools_v69().build_sakura_shrine_maiden_anime(palette_override=palette_override)
    if not any(b.startswith("ef_") for b in asm.bones):
        parent_b = "torso" if "torso" in asm.bones else ("body" if "body" in asm.bones else "root")
        asm.add_bone("ef_sakura_petals", [0.0, 20.0, -4.5], parent=parent_b)
    return asm


STYLE_SCHOOL_V69_IDS: Tuple[str, ...] = (
    "plushie_snow_fox_chibi",
    "plushie_moon_bunny_chibi",
    "breezy_meadow_lantern_fox_vanilla",
    "seraphim_archangel_wings_ornate",
    "solaris_sunblade_katana_relic",
    "obsidian_frost_predator_dragon",
    "tempest_blade_samurai_cinematic",
    "sakura_shrine_maiden_anime",
)

NEXTGEN_V74_IDS: Tuple[str, ...] = (
    "leviathan_sea_serpent_boss",
    "valkyrie_celestial_paladin_boss",
    "spirit_blossom_tanuki_pet",
    "astrum_chronos_scythe_3d",
    "dwarven_runeforge_golem_mount",
    "void_eclipse_singularity_kfx",
)

FEATHERED_V77_IDS: Tuple[str, ...] = (
    "celestial_nine_tailed_empress_boss",
    "stormwing_griffin_mount",
    "astral_butterfly_blade_3d",
    "sakura_spirit_lantern_scene",
    "phoenix_rebirth_supernova_kfx",
    "coral_leviathan_fishing_trophy",
)

CENTENNIAL_V79_IDS: Tuple[str, ...] = (
    "astral_chronos_loot_crate",
    "seraphic_valkyrie_spear_halberd_3d",
    "frostbound_wendigo_behemoth_boss",
    "celestial_cloud_koi_mount",
    "ancient_waystone_obelisk_scene",
    "thunder_kirin_judgment_kfx",
)

CLEAN_SKIN_V96_HUMANOID_IDS: Tuple[str, ...] = (
    "valkyrie_celestial_paladin_boss",
    "celestial_nine_tailed_empress_boss",
    "shogun_samurai_boss",
    "celestial_blade_dancer_heroine",
)

CLEAN_SKIN_V96_CREATURE_IDS: Tuple[str, ...] = (
    "nine_tail_kitsune_pet",
    "infernal_elder_dragon",
    "crimson_phoenix_boss",
    "silverfang_fenrir_guardian",
)

CLEAN_SKIN_V96_IDS: Tuple[str, ...] = CLEAN_SKIN_V96_HUMANOID_IDS + CLEAN_SKIN_V96_CREATURE_IDS

EXOTIC_V110_UI_IDS: Tuple[str, ...] = (
    "exotic_pregame_sanctuary_menu_pack",
    "exotic_cinematic_hud_dialogue_pack",
    "exotic_six_orders_skill_stat_pack",
)

EXOTIC_V110_SCENE_IDS: Tuple[str, ...] = (
    "primordial_blue_geode_sanctuary_scene",
    "returned_veyra_infirmary_awakening_scene",
    "ancient_class_awakening_portal_scene",
    "scourge_siege_catapult_prop",
)

EXOTIC_V110_WEAPON_IDS: Tuple[str, ...] = (
    "exotic_warrior_solar_greatsword_3d",
    "exotic_mage_astral_staff_3d",
    "exotic_ranger_wind_longbow_3d",
    "exotic_rogue_nightblade_daggers_3d",
    "exotic_druid_heartwood_totem_3d",
    "exotic_mystic_rift_focus_3d",
)

EXOTIC_V110_3D_IDS: Tuple[str, ...] = EXOTIC_V110_SCENE_IDS + EXOTIC_V110_WEAPON_IDS
EXOTIC_V110_IDS: Tuple[str, ...] = EXOTIC_V110_UI_IDS + EXOTIC_V110_3D_IDS

CHROMA_FLAGSHIP_IDS: Tuple[str, ...] = (
    "obsidian_frost_predator_dragon",
    "tempest_blade_samurai_cinematic",
    "astral_archmage_sanctum_hybrid",
    "clockwork_titan_boss",
    "nine_tail_kitsune_pet",
    "plushie_snow_fox_chibi",
    "solaris_sunblade_katana_relic",
    "seraphim_archangel_wings_ornate",
)

CHROMA_ITEM_FLAGSHIP_IDS: Tuple[str, ...] = (
    "solaris_sunblade_katana_relic",
    "seraphim_archangel_wings_ornate",
)

ASSET_STYLE_SCHOOL_MAP: Dict[str, str] = {
    # Family 1: Bosses (15)
    "abyssal_sovereign_boss": "cinematic_boss",
    "infernal_elder_dragon": "cinematic_boss",
    "crystal_colossus_boss": "ornate_fantasy",
    "soul_reaper_wraith": "cinematic_boss",
    "celestial_serpent_dragon": "ornate_fantasy",
    "crimson_phoenix_boss": "ornate_fantasy",
    "shogun_samurai_boss": "cinematic_boss",
    "abyssal_arachnid_queen": "cinematic_boss",
    "clockwork_titan_boss": "ornate_fantasy",
    "kitsune_miko_guardian_hybrid": "anime_figurine",
    "oni_shogun_overlord_hybrid": "cinematic_boss",
    "astral_archmage_sanctum_hybrid": "ornate_fantasy",
    "obsidian_frost_predator_dragon": "ornate_fantasy",
    "tempest_blade_samurai_cinematic": "cinematic_boss",
    "sakura_shrine_maiden_anime": "anime_figurine",
    "leviathan_sea_serpent_boss": "cinematic_boss",
    "valkyrie_celestial_paladin_boss": "ornate_fantasy",
    "celestial_nine_tailed_empress_boss": "ornate_fantasy",
    "frostbound_wendigo_behemoth_boss": "cinematic_boss",
    "celestial_blade_dancer_heroine": "ornate_fantasy",
    # Family 2: Weapons (14)
    "solaris_greatsword_3d": "animated_relic_64x",
    "solaris_battleaxe_3d": "animated_relic_64x",
    "solaris_astral_scythe_3d": "animated_relic_64x",
    "solaris_runed_pickaxe_3d": "animated_relic_64x",
    "solaris_sunblade_katana_relic": "animated_relic_64x",
    "astrum_chronos_scythe_3d": "ornate_fantasy",
    "astral_butterfly_blade_3d": "ornate_fantasy",
    "seraphic_valkyrie_spear_halberd_3d": "ornate_fantasy",
    "exotic_warrior_solar_greatsword_3d": "ornate_fantasy",
    "exotic_mage_astral_staff_3d": "ornate_fantasy",
    "exotic_ranger_wind_longbow_3d": "ornate_fantasy",
    "exotic_rogue_nightblade_daggers_3d": "ornate_fantasy",
    "exotic_druid_heartwood_totem_3d": "ornate_fantasy",
    "exotic_mystic_rift_focus_3d": "ornate_fantasy",
    # Family 3: Furniture, Crops & Fishing (10)
    "arcanist_spell_table": "ornate_fantasy",
    "mimic_treasure_chest": "vanilla_plus",
    "royal_dragon_throne": "ornate_fantasy",
    "celestial_runestone_portal": "ornate_fantasy",
    "starlight_berry_crop": "vanilla_plus",
    "lunar_lotus_crop": "vanilla_plus",
    "abyssal_lanternfish_fishing": "vanilla_plus",
    "coral_leviathan_fishing_trophy": "ornate_fantasy",
    "astral_chronos_loot_crate": "ornate_fantasy",
    "scourge_siege_catapult_prop": "cinematic_boss",
    # Family 4: Pets, Mounts & Cosmetics (14)
    "nine_tail_kitsune_pet": "anime_figurine",
    "runebound_war_stag_mount": "ornate_fantasy",
    "valkyrie_seraph_wings": "ornate_fantasy",
    "wayfarer_adventurer_backpack": "vanilla_plus",
    "aqua_slime_spirit_pet": "chibi_plush",
    "starlight_fairy_companion_hybrid": "anime_figurine",
    "plushie_snow_fox_chibi": "chibi_plush",
    "plushie_moon_bunny_chibi": "chibi_plush",
    "breezy_meadow_lantern_fox_vanilla": "vanilla_plus",
    "seraphim_archangel_wings_ornate": "ornate_fantasy",
    "spirit_blossom_tanuki_pet": "chibi_plush",
    "dwarven_runeforge_golem_mount": "cinematic_boss",
    "stormwing_griffin_mount": "cinematic_boss",
    "celestial_cloud_koi_mount": "ornate_fantasy",
    "silverfang_fenrir_guardian": "cinematic_boss",
    # Family 5: UI / HUD / Font Packs (6)
    "ornate_forge_chest_gui": "ornate_fantasy",
    "mmorpg_bossbar_skill_hud": "ornate_fantasy",
    "pixel_rank_badges_pack": "vanilla_plus",
    "exotic_pregame_sanctuary_menu_pack": "ornate_fantasy",
    "exotic_cinematic_hud_dialogue_pack": "ornate_fantasy",
    "exotic_six_orders_skill_stat_pack": "ornate_fantasy",
    # Family 6: 3D Animated Kill Effects (9)
    "celestial_constellation_ascend_kfx": "ornate_fantasy",
    "frost_glacier_shatter_kfx": "ornate_fantasy",
    "sakura_petal_vortex_kfx": "anime_figurine",
    "abyssal_reaper_chains_kfx": "cinematic_boss",
    "solar_supernova_pillar_kfx": "ornate_fantasy",
    "jade_dragon_spirit_kfx": "ornate_fantasy",
    "void_eclipse_singularity_kfx": "ornate_fantasy",
    "phoenix_rebirth_supernova_kfx": "ornate_fantasy",
    "thunder_kirin_judgment_kfx": "ornate_fantasy",
    # Family 7: Multi-Actor 3D Scenes & Dioramas (9)
    "emberforge_blacksmith_scene": "cinematic_boss",
    "sakura_lantern_tavern_scene": "anime_figurine",
    "celestial_class_select_podium_scene": "ornate_fantasy",
    "arcane_alchemist_sanctum_scene": "ornate_fantasy",
    "sakura_spirit_lantern_scene": "ornate_fantasy",
    "ancient_waystone_obelisk_scene": "ornate_fantasy",
    "primordial_blue_geode_sanctuary_scene": "ornate_fantasy",
    "returned_veyra_infirmary_awakening_scene": "cinematic_boss",
    "ancient_class_awakening_portal_scene": "ornate_fantasy",
    # Voxel 3D-Pixel Models (10)
    "arcane_lantern_staff_3dpixel": "ornate_fantasy",
    "astral_owl_familiar_3dpixel": "chibi_plush",
    "celestial_moon_blade_3dpixel": "animated_relic_64x",
    "jade_dragon_totem_3dpixel": "ornate_fantasy",
    "leviathan_coral_trident_3dpixel": "animated_relic_64x",
    "oni_war_mask_3dpixel": "anime_figurine",
    "royal_crown_halo_3dpixel": "ornate_fantasy",
    "sakura_bonsai_shrine_3dpixel": "anime_figurine",
    "shrine_kitsune_mask_3dpixel": "anime_figurine",
    "snow_bunny_plushie_3dpixel": "chibi_plush",
}


def _build_seraphim_archangel_wings_item(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StudioAssembler:
    """Build a vanilla single-axis compliant 3D wearable item model for seraphim_archangel_wings_ornate."""
    asm = StudioAssembler(
        "seraphim_archangel_wings_ornate",
        accent_material="royal_gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
    )
    asm.add_bone("root", [8, 8, 8])
    asm.add_bone("clasp", [8, 12, 8], parent="root")

    # Ornate cathedral golden harness and radiant cyan archangel halo core
    asm.add_cube("clasp", "harness_plate", [6.0, 7.8, 7.0], [10.0, 14.4, 9.0], material="royal_gold", detail="armor_plate")
    asm.add_cube("clasp", "halo_core_gem", [7.1, 10.0, 6.1], [8.9, 12.6, 6.8], material="cyan_glow", detail="magma_core")
    asm.add_cube("clasp", "halo_crown_top", [6.4, 15.2, 7.3], [9.6, 16.4, 8.7], material="royal_gold", detail="armor_trim")
    asm.add_cube(
        "clasp", "halo_spire", [7.3, 16.9, 7.5], [8.7, 18.3, 8.5],
        origin=[8.0, 17.6, 8.0], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube("clasp", "harness_finial", [7.0, 6.0, 7.3], [9.0, 7.4, 8.7], material="celestial_indigo")

    for side, sgn in (("left", 1.0), ("right", -1.0)):
        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        wb = f"{side}_seraph_wing"
        asm.add_bone(wb, [8.0 + 2.4 * sgn, 13.4, 8.0], parent="clasp")
        x0, x1 = _xb(2.4, 9.2)
        asm.add_cube(
            wb, f"{side}_rib_inner", [x0, 12.2, 7.35], [x1, 13.5, 8.65],
            origin=[8.0 + 2.4 * sgn, 13.5, 8.0], rotation=[0.0, 0.0, 45.0 * sgn],
            material="royal_gold", detail="armor_trim",
        )
        x2, x3 = _xb(8.2, 15.8)
        asm.add_cube(
            wb, f"{side}_rib_outer", [x2, 17.6, 7.35], [x3, 18.9, 8.65],
            origin=[8.0 + 8.2 * sgn, 18.9, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold", detail="armor_trim",
        )
        x4, x5 = _xb(16.2, 22.6)
        asm.add_cube(
            wb, f"{side}_rib_tip", [x4, 21.0, 7.45], [x5, 22.1, 8.55],
            origin=[8.0 + 16.2 * sgn, 22.1, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="royal_gold", detail="armor_trim",
        )

        # Layered alpha-cutout feathered primaries & coverts cleanly separated in Z
        for fi, (fa, fb, fz, fy0, fy1, prof, mat, em_tip) in enumerate((
            (2.6, 5.8, 6.72, 6.0, 14.0, "feather_covert", "seraph_feather", False),
            (5.0, 8.4, 6.86, 7.2, 16.4, "feather_covert", "seraph_feather", False),
            (7.8, 11.4, 7.00, 9.0, 18.6, "feather_covert", "seraph_feather", False),
            (11.0, 14.8, 7.14, 10.6, 20.2, "feather_covert", "seraph_feather", True),
            (2.8, 6.0, 8.96, 1.4, 11.8, "feather_primary", "seraph_feather", False),
            (5.4, 8.8, 9.10, 2.2, 14.2, "feather_primary", "seraph_feather", True),
            (8.4, 12.0, 9.24, 3.8, 16.6, "feather_primary", "seraph_feather", False),
            (11.6, 15.4, 9.38, 5.6, 18.8, "feather_primary", "seraph_feather", True),
            (15.0, 19.2, 9.52, 8.0, 20.2, "feather_primary", "seraph_feather", True),
            (18.6, 22.6, 9.66, 10.8, 19.8, "feather_primary", "cyan_glow", True),
        )):
            fx0, fx1 = _xb(fa, fb)
            asm.add_cutout_plane(
                wb, f"{side}_plumage_{fi}", [fx0, fy0, fz], [fx1, fy1, fz],
                plane_axis="z", profile=prof, material=mat,
                flip_u=(sgn < 0), emissive_tip=em_tip,
            )
    return asm


def _build_crop_seed_icon_png(crop_id: str, engine: pp.OklabPaletteEngine) -> bytes:
    """Synthesize a crisp 16x16 Jappa-shaded RGBA seed item PNG for custom crops."""
    canvas = np.zeros((16, 16, 4), dtype=np.uint8)
    if "starlight" in crop_id:
        shell_ramp = engine.build_voxel_ramp_8("#4D3526", surface_mode="wood_organic")
        seed_ramp = engine.build_voxel_ramp_8("#38BDF8", emissive=True, surface_mode="emissive_vivid")
        leaf_ramp = engine.build_voxel_ramp_8("#34D399", surface_mode="foliage_organic")
    else:
        shell_ramp = engine.build_voxel_ramp_8("#3B2D52", surface_mode="cloth_vibrant")
        seed_ramp = engine.build_voxel_ramp_8("#C084FC", emissive=True, surface_mode="emissive_vivid")
        leaf_ramp = engine.build_voxel_ramp_8("#2DD4BF", surface_mode="foliage_organic")

    def _put(x: int, y: int, rgb: Tuple[int, int, int]) -> None:
        if 0 <= x < 16 and 0 <= y < 16:
            canvas[y, x, :3] = rgb
            canvas[y, x, 3] = 255

    # Seed pouch / botanical pod outline & body (16x16 centered)
    outline = shell_ramp[0]
    body_dark = shell_ramp[2]
    body_mid = shell_ramp[4]
    body_hi = shell_ramp[6]
    pips_mid = seed_ramp[4]
    pips_hi = seed_ramp[7]

    # Rounded seed cluster silhouette
    rows = (
        (4, 6, 9),
        (5, 5, 10),
        (6, 4, 11),
        (7, 3, 12),
        (8, 3, 12),
        (9, 3, 12),
        (10, 4, 11),
        (11, 4, 11),
        (12, 5, 10),
        (13, 6, 9),
    )
    for y, x0, x1 in rows:
        for x in range(x0, x1 + 1):
            if x == x0 or x == x1 or y in (4, 13):
                _put(x, y, outline)
            elif x <= x0 + 2 and y <= 8:
                _put(x, y, body_hi)
            elif y >= 11 or x >= x1 - 1:
                _put(x, y, body_dark)
            else:
                _put(x, y, body_mid)

    # Luminous botanical seeds nestled inside pod
    for sx, sy in ((6, 7), (9, 7), (7, 9), (10, 9), (8, 11)):
        _put(sx, sy, pips_hi)
        _put(sx - 1, sy + 1, pips_mid)

    # Fresh sprout leaves at crown
    for lx, ly, idx in (
        (7, 3, 5), (8, 3, 4), (6, 2, 6), (5, 2, 5), (9, 2, 6), (10, 2, 4), (7, 1, 7),
    ):
        _put(lx, ly, leaf_ramp[idx])

    buf = io.BytesIO()
    Image.fromarray(canvas, mode="RGBA").save(buf, format="PNG")
    return buf.getvalue()


def _recolor_png_bytes_chroma(
    png_bytes: bytes,
    comm: Any,
    vkey: str,
    is_emissive: bool = False,
) -> bytes:
    """Recolor a PNG byte buffer in Oklch space using a Chroma theme."""
    theme = comm.CHROMA_THEMES[vkey]
    rgba = np.asarray(Image.open(io.BytesIO(png_bytes)).convert("RGBA"), dtype=np.uint8)
    target_h = float(theme["emissive_hue_deg"] if is_emissive else theme["primary_hue_deg"])
    recolored, _ = comm.recolor_rgba_oklch_chroma(
        rgba,
        target_hue_deg=target_h,
        chroma_scale=float(theme["chroma_scale"]),
        preserve_dark_outlines=not is_emissive,
    )
    buf = io.BytesIO()
    Image.fromarray(recolored, mode="RGBA").save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Public Generation, Audit, Rendering & Pack Compilation APIs
# ---------------------------------------------------------------------------

_BUILDER_DISPATCH: Dict[str, Callable[[Optional[Mapping[str, str]]], StudioAssembler]] = {
    "abyssal_sovereign_boss": _make_boss_organic_v7_builder("abyssal_sovereign_boss"),
    "infernal_elder_dragon": _make_dragon_phoenix_v7_builder("infernal_elder_dragon"),
    "crystal_colossus_boss": _make_boss_organic_v7_builder("crystal_colossus_boss"),
    "soul_reaper_wraith": _make_boss_organic_v7_builder("soul_reaper_wraith"),
    "celestial_serpent_dragon": _make_dragon_phoenix_v7_builder("celestial_serpent_dragon"),
    "crimson_phoenix_boss": _make_dragon_phoenix_v7_builder("crimson_phoenix_boss"),
    "shogun_samurai_boss": _make_boss_organic_v7_builder("shogun_samurai_boss"),
    "abyssal_arachnid_queen": _make_boss_organic_v7_builder("abyssal_arachnid_queen"),
    "clockwork_titan_boss": _make_boss_organic_v7_builder("clockwork_titan_boss"),
    "kitsune_miko_guardian_hybrid": _build_kitsune_miko_guardian_hybrid,
    "oni_shogun_overlord_hybrid": _make_boss_organic_v7_builder("oni_shogun_overlord_hybrid"),
    "astral_archmage_sanctum_hybrid": _build_astral_archmage_sanctum_hybrid,
    "obsidian_frost_predator_dragon": _make_dragon_phoenix_v7_builder("obsidian_frost_predator_dragon"),
    "tempest_blade_samurai_cinematic": _build_tempest_blade_samurai_cinematic,
    "sakura_shrine_maiden_anime": _build_sakura_shrine_maiden_anime,
    "leviathan_sea_serpent_boss": _make_nextgen_v74_builder("leviathan_sea_serpent_boss"),
    "valkyrie_celestial_paladin_boss": _make_nextgen_v74_builder("valkyrie_celestial_paladin_boss"),
    "celestial_nine_tailed_empress_boss": _make_feathered_v77_builder("celestial_nine_tailed_empress_boss"),
    "frostbound_wendigo_behemoth_boss": _make_centennial_v79_builder("frostbound_wendigo_behemoth_boss"),
    "celestial_blade_dancer_heroine": _make_clean_skin_v96_builder("celestial_blade_dancer_heroine", "humanoid"),
    "solaris_greatsword_3d": _build_solaris_greatsword_3d,
    "solaris_battleaxe_3d": _build_solaris_battleaxe_3d,
    "solaris_astral_scythe_3d": _build_solaris_astral_scythe_3d,
    "solaris_runed_pickaxe_3d": _build_solaris_runed_pickaxe_3d,
    "solaris_sunblade_katana_relic": _build_solaris_sunblade_katana_relic,
    "astrum_chronos_scythe_3d": _make_nextgen_v74_builder("astrum_chronos_scythe_3d"),
    "astral_butterfly_blade_3d": _make_feathered_v77_builder("astral_butterfly_blade_3d"),
    "seraphic_valkyrie_spear_halberd_3d": _make_centennial_v79_builder("seraphic_valkyrie_spear_halberd_3d"),
    "arcanist_spell_table": _build_arcanist_spell_table,
    "mimic_treasure_chest": _build_mimic_treasure_chest,
    "royal_dragon_throne": _build_royal_dragon_throne,
    "celestial_runestone_portal": _build_celestial_runestone_portal,
    "abyssal_lanternfish_fishing": _build_abyssal_lanternfish,
    "coral_leviathan_fishing_trophy": _make_feathered_v77_builder("coral_leviathan_fishing_trophy"),
    "astral_chronos_loot_crate": _make_centennial_v79_builder("astral_chronos_loot_crate"),
    "nine_tail_kitsune_pet": _build_nine_tail_kitsune_pet,
    "runebound_war_stag_mount": _build_runebound_war_stag_mount,
    "valkyrie_seraph_wings": _build_valkyrie_seraph_wings,
    "wayfarer_adventurer_backpack": _build_wayfarer_adventurer_backpack,
    "aqua_slime_spirit_pet": _build_aqua_slime_spirit_pet,
    "starlight_fairy_companion_hybrid": _build_starlight_fairy_companion_hybrid,
    "plushie_snow_fox_chibi": _build_plushie_snow_fox_chibi,
    "plushie_moon_bunny_chibi": _build_plushie_moon_bunny_chibi,
    "breezy_meadow_lantern_fox_vanilla": _build_breezy_meadow_lantern_fox_vanilla,
    "seraphim_archangel_wings_ornate": _build_seraphim_archangel_wings_ornate,
    "spirit_blossom_tanuki_pet": _make_nextgen_v74_builder("spirit_blossom_tanuki_pet"),
    "dwarven_runeforge_golem_mount": _make_nextgen_v74_builder("dwarven_runeforge_golem_mount"),
    "stormwing_griffin_mount": _make_feathered_v77_builder("stormwing_griffin_mount"),
    "celestial_cloud_koi_mount": _make_centennial_v79_builder("celestial_cloud_koi_mount"),
    "silverfang_fenrir_guardian": _make_clean_skin_v96_builder("silverfang_fenrir_guardian", "creature"),
    "celestial_constellation_ascend_kfx": _build_celestial_constellation_ascend_kfx,
    "frost_glacier_shatter_kfx": _build_frost_glacier_shatter_kfx,
    "sakura_petal_vortex_kfx": _build_sakura_petal_vortex_kfx,
    "abyssal_reaper_chains_kfx": _build_abyssal_reaper_chains_kfx,
    "solar_supernova_pillar_kfx": _build_solar_supernova_pillar_kfx,
    "jade_dragon_spirit_kfx": _build_jade_dragon_spirit_kfx,
    "void_eclipse_singularity_kfx": _make_nextgen_v74_builder("void_eclipse_singularity_kfx"),
    "phoenix_rebirth_supernova_kfx": _make_feathered_v77_builder("phoenix_rebirth_supernova_kfx"),
    "thunder_kirin_judgment_kfx": _make_centennial_v79_builder("thunder_kirin_judgment_kfx"),
    "emberforge_blacksmith_scene": _build_emberforge_blacksmith_scene,
    "sakura_lantern_tavern_scene": _build_sakura_lantern_tavern_scene,
    "celestial_class_select_podium_scene": _build_celestial_class_select_podium_scene,
    "arcane_alchemist_sanctum_scene": _build_arcane_alchemist_sanctum_scene,
    "sakura_spirit_lantern_scene": _make_feathered_v77_builder("sakura_spirit_lantern_scene"),
    "ancient_waystone_obelisk_scene": _make_centennial_v79_builder("ancient_waystone_obelisk_scene"),
    "primordial_blue_geode_sanctuary_scene": _make_exotic_v110_3d_builder("primordial_blue_geode_sanctuary_scene"),
    "returned_veyra_infirmary_awakening_scene": _make_exotic_v110_3d_builder("returned_veyra_infirmary_awakening_scene"),
    "ancient_class_awakening_portal_scene": _make_exotic_v110_3d_builder("ancient_class_awakening_portal_scene"),
    "scourge_siege_catapult_prop": _make_exotic_v110_3d_builder("scourge_siege_catapult_prop"),
    "exotic_warrior_solar_greatsword_3d": _make_exotic_v110_3d_builder("exotic_warrior_solar_greatsword_3d"),
    "exotic_mage_astral_staff_3d": _make_exotic_v110_3d_builder("exotic_mage_astral_staff_3d"),
    "exotic_ranger_wind_longbow_3d": _make_exotic_v110_3d_builder("exotic_ranger_wind_longbow_3d"),
    "exotic_rogue_nightblade_daggers_3d": _make_exotic_v110_3d_builder("exotic_rogue_nightblade_daggers_3d"),
    "exotic_druid_heartwood_totem_3d": _make_exotic_v110_3d_builder("exotic_druid_heartwood_totem_3d"),
    "exotic_mystic_rift_focus_3d": _make_exotic_v110_3d_builder("exotic_mystic_rift_focus_3d"),
}

_MULTI_STAGE_BUILDERS: Dict[str, Callable[[int, Optional[Mapping[str, str]]], StudioAssembler]] = {
    "starlight_berry_crop": _build_starlight_berry_stage,
    "lunar_lotus_crop": _build_lunar_lotus_crop_stage,
}

_DISPLAY_MAP: Dict[str, Dict[str, Dict[str, List[float]]]] = {
    "solaris_greatsword_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_battleaxe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_astral_scythe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_runed_pickaxe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "solaris_sunblade_katana_relic": WEAPON_DISPLAY_TRANSFORMS,
    "astrum_chronos_scythe_3d": WEAPON_DISPLAY_TRANSFORMS,
    "astral_butterfly_blade_3d": WEAPON_DISPLAY_TRANSFORMS,
    "seraphic_valkyrie_spear_halberd_3d": WEAPON_DISPLAY_TRANSFORMS,
    "arcanist_spell_table": FURNITURE_DISPLAY_TRANSFORMS,
    "mimic_treasure_chest": FURNITURE_DISPLAY_TRANSFORMS,
    "royal_dragon_throne": FURNITURE_DISPLAY_TRANSFORMS,
    "celestial_runestone_portal": FURNITURE_DISPLAY_TRANSFORMS,
    "abyssal_lanternfish_fishing": WEAPON_DISPLAY_TRANSFORMS,
    "valkyrie_seraph_wings": WINGS_DISPLAY_TRANSFORMS,
    "wayfarer_adventurer_backpack": BACKPACK_DISPLAY_TRANSFORMS,
}


def _remaker_asset_kind_for_spec(spec: AssetSpec) -> str:
    if spec.family == "bosses":
        return "boss"
    if spec.family == "weapons":
        return "weapon"
    if spec.family == "pets_mounts_cosmetics":
        if "wings" in spec.asset_id or "backpack" in spec.asset_id:
            return "prop"
        return "pet"
    return "prop"


def apply_watertight_remake(
    bb_dict: Dict[str, Any],
    spec: AssetSpec,
    mode: str = "full_refactor",
    embed_depth: float = 0.55,
    max_cube_share: float = 0.095,
    normalize_uvs: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Run omni_model_remaker watertight CSG post-pass while preserving signature clip names."""
    mr = _lazy_model_remaker()
    kind = _remaker_asset_kind_for_spec(spec)
    res = mr.remake_bbmodel(
        bb_dict,
        mode=mode,
        asset_kind=kind,
        embed_depth=embed_depth,
        max_cube_share=max_cube_share,
        normalize_uvs=normalize_uvs,
    )
    remade = res["remade_bbmodel"]
    summary = {
        "mode": res["mode"],
        "asset_kind": res["asset_kind"],
        "before_human_score": res["before_diagnosis"]["brutal_human_score"],
        "after_human_score": res["after_diagnosis"]["brutal_human_score"],
        "delta_human_score": res["delta_human_score"],
        "floating_cube_ratio": res["after_diagnosis"]["floating_cube_ratio"],
        "welded_cube_ratio": res["after_diagnosis"]["welded_cube_ratio"],
        "coplanar_zfight_pairs": res["after_diagnosis"]["coplanar_zfight_pairs"],
        "actions_applied": res["actions_applied"],
    }
    return remade, summary


def generate_asset(
    asset_id: str,
    out_dir: Path | str,
    palette_override: Optional[Mapping[str, str]] = None,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    watertight_remake: bool = False,
    remake_mode: str = "full_refactor",
    normalize_uvs: bool = False,
    v10_clean_skin: bool = True,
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
        elif asset_id == "exotic_pregame_sanctuary_menu_pack":
            res = {"ok": True, **_lazy_exotic_ui_v110().generate_pregame_sanctuary_pack(asset_dir)}
        elif asset_id == "exotic_cinematic_hud_dialogue_pack":
            res = {"ok": True, **_lazy_exotic_ui_v110().generate_cinematic_hud_dialogue_pack(asset_dir)}
        elif asset_id == "exotic_six_orders_skill_stat_pack":
            res = {"ok": True, **_lazy_exotic_ui_v110().generate_six_orders_skill_stat_pack(asset_dir)}
        else:
            res = _generate_pixel_rank_badges_pack(asset_dir, engine)
        ui_judge = _lazy_model_judge().judge_ui_pack(asset_dir)
        ui_score = round(float(ui_judge["total_score"]), 2)
        ui_grade = str(ui_judge["grade"])
        ui_wave = "v11.0_exotic" if asset_id in EXOTIC_V110_UI_IDS else "v11.0_exotic_studio_83"
        return {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "asset_dir": str(asset_dir),
            "judge_score": ui_score,
            "judge_grade": ui_grade,
            "human_calibrated_v80_score": ui_score,
            "human_v80_grade": ui_grade,
            "ui_pack_audit": ui_judge,
            "wave_tag": ui_wave,
            **res,
        }

    # Special multi-stage crop asset (4 MC JSON stages + combined .bbmodel)
    if spec.is_multi_stage:
        stage_json_paths: List[Path] = []
        stage_audits: List[Dict[str, Any]] = []
        final_bb_path = asset_dir / f"{asset_id}.bbmodel"
        final_bb_audit: Dict[str, Any] = {}

        stage_builder = _MULTI_STAGE_BUILDERS[asset_id]
        for st in range(4):
            asm = stage_builder(st, palette_override=palette_override)
            bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
            if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
                raise RuntimeError(
                    f"OBB geometry defect in {asset_id} stage {st}: {diagnose_obb_defects(bb_dict)}"
                )
            tex_name = f"{asset_id}_stage_{st}"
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
                remake_info: Optional[Dict[str, Any]] = None
                crop_clean_skin: Optional[Dict[str, Any]] = None
                if watertight_remake:
                    bb_dict, remake_info = apply_watertight_remake(
                        bb_dict, spec, mode=remake_mode, normalize_uvs=normalize_uvs
                    )
                    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
                    if bb_audit["coplanar_zfight_pairs"] != 0:
                        raise RuntimeError(f"Coplanar z-fight after remake in {asset_id}")
                if v10_clean_skin:
                    oss = _lazy_skin_shader()
                    bb_dict = oss.upgrade_bbmodel_to_v10_clean_skin(
                        bb_dict,
                        asset_id=asset_id,
                        archetype=ASSET_ARCHETYPES.get(asset_id, "auto"),
                    )
                    up_alb, up_em = _extract_bbmodel_embedded_pngs(bb_dict)
                    if up_alb:
                        albedo_bytes = up_alb
                    if up_em:
                        emissive_bytes = up_em
                    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
                    if bb_audit["coplanar_zfight_pairs"] != 0:
                        raise RuntimeError(f"Coplanar z-fight after v10 clean-skin upgrade in {asset_id}")
                    crop_clean_skin = oss.audit_clean_topology_and_skin(bb_dict)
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

        crop_out: Dict[str, Any] = {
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
        if crop_clean_skin is not None:
            crop_out["clean_skin_audit"] = crop_clean_skin
            crop_out["wave_tag"] = "v10.2_universal_grade_s"
        return crop_out

    # Wave v11.0 Exotic Clean-Skin Cutscene Scenes, Siege Prop, and 6-Order Weapons
    if asset_id in EXOTIC_V110_3D_IDS:
        ex_asm = _BUILDER_DISPATCH[asset_id](palette_override)
        bb_dict, albedo_bytes, emissive_bytes = ex_asm.build_dict()
        bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight defect in {asset_id}: zfight={bb_audit['coplanar_zfight_pairs']}"
            )
        oss = _lazy_skin_shader()
        ex_clean_skin = oss.audit_clean_topology_and_skin(bb_dict)
        bb_path = asset_dir / f"{asset_id}.bbmodel"
        bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        if albedo_bytes:
            (asset_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
        if emissive_bytes:
            (asset_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)
        ex_render: Dict[str, Any] = {}
        if render_gifs:
            tt_gif = asset_dir / f"{asset_id}_turntable.gif"
            act_gif = asset_dir / f"{asset_id}_action.gif"
            contact_png = asset_dir / f"{asset_id}_contact.png"
            anim_names = [str(a.get("name") or "") for a in (bb_dict.get("animations") or []) if isinstance(a, dict)]
            tt_clip = "idle" if "idle" in anim_names else (anim_names[0] if anim_names else "idle")
            act_clip = spec.action_label if spec.action_label in anim_names else (
                "attack" if "attack" in anim_names else tt_clip
            )
            ex_render["turntable"] = bb_renderer.render_turntable_gif(
                bb_path,
                tt_gif,
                clip=tt_clip,
                frames=gif_frames,
                fps=18,
                size=gif_size,
                pitch_deg=spec.default_pitch,
                start_yaw_deg=spec.default_yaw,
                backdrop="auto",
            )
            ex_render["action"] = bb_renderer.render_action_gif(
                bb_path,
                act_gif,
                clip=act_clip,
                frames=gif_frames,
                fps=20,
                size=gif_size,
                yaw_deg=spec.default_yaw,
                pitch_deg=spec.default_pitch,
                yaw_pan_deg=16.0,
                backdrop="auto",
                contact_png=contact_png,
            )
        ex_out: Dict[str, Any] = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(asset_dir),
            "bbmodel_path": str(bb_path),
            "obb_audit": bb_audit,
            "clean_skin_audit": ex_clean_skin,
            "wave_tag": "v11.0_exotic",
            "ok": True,
        }
        if ex_render:
            ex_out["render"] = ex_render
        return ex_out

    # Wave v9.6 Clean-Skin Flagship Masters (0 cube jams, smooth world-space Oklab skin, macro contact sheet)
    if asset_id in CLEAN_SKIN_V96_IDS:
        if asset_id in CLEAN_SKIN_V96_HUMANOID_IDS:
            cs_res = _lazy_clean_humanoids_v95().generate_clean_humanoid(
                asset_id,
                asset_dir,
                render_gifs=render_gifs,
                gif_size=gif_size,
                gif_frames=gif_frames,
                backdrop="auto",
                run_judge=False,
                render_compare=False,
            )
            bb_path_str = str(cs_res["bbmodel_path"])
            raw_render = cs_res.get("render") or {}
            norm_render = (
                {
                    "turntable": raw_render.get("turntable"),
                    "action": raw_render.get("action"),
                    "macro": raw_render.get("macro"),
                    "macro_contact_png": raw_render.get("macro_contact_png"),
                }
                if raw_render
                else {}
            )
        else:
            cs_res = _lazy_clean_creatures_v95().generate_clean_creature(
                asset_id,
                asset_dir,
                render_gifs=render_gifs,
                gif_size=gif_size,
                gif_frames=gif_frames,
                backdrop="auto",
                run_judge=False,
                render_compare=False,
            )
            bb_path_str = str((cs_res.get("files") or {}).get("bbmodel") or (asset_dir / f"{asset_id}.bbmodel"))
            raw_render = cs_res.get("render") or {}
            norm_render = (
                {
                    "turntable": raw_render.get("turntable_meta"),
                    "action": raw_render.get("action_meta"),
                    "macro": raw_render.get("macro_meta"),
                    "macro_contact_png": raw_render.get("macro_contact_png"),
                }
                if raw_render
                else {}
            )
        bb_audit = _normalize_audit(dict(cs_res["obb_audit"]))
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight defect in {asset_id}: zfight={bb_audit['coplanar_zfight_pairs']}"
            )
        out_res = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(asset_dir),
            "bbmodel_path": bb_path_str,
            "obb_audit": bb_audit,
            "clean_skin_audit": cs_res.get("clean_skin_audit"),
            "wave_tag": "v9.6",
            "ok": True,
        }
        if norm_render:
            out_res["render"] = norm_render
        return out_res

    # Wave v7.7 R8-Native Feathered Masters (0.0v alpha-cutout planes + R8 motion/texel craft)
    if asset_id in FEATHERED_V77_IDS:
        f_res = _lazy_feathered_v77().generate_feathered_asset(
            asset_id,
            asset_dir,
            render_gifs=render_gifs and (not v10_clean_skin),
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop="auto",
            run_judge=False,
            palette_override=palette_override,
        )
        bb_path_f = Path(f_res["bbmodel_path"])
        bb_audit = _normalize_audit(dict(f_res["obb_audit"]))
        f_clean_skin: Optional[Dict[str, Any]] = None
        f_render = (
            {"turntable": f_res["render"]["turntable"], "action": f_res["render"]["action"]}
            if f_res.get("render")
            else None
        )
        if v10_clean_skin:
            oss = _lazy_skin_shader()
            up_bb = oss.upgrade_bbmodel_to_v10_clean_skin(
                bb_path_f,
                asset_id=asset_id,
                archetype=ASSET_ARCHETYPES.get(asset_id, "auto"),
                out_path=bb_path_f,
            )
            up_alb, up_em = _extract_bbmodel_embedded_pngs(up_bb)
            if up_alb:
                (asset_dir / f"{asset_id}.png").write_bytes(up_alb)
                if spec.has_anim_texture:
                    (asset_dir / f"{asset_id}_anim.png").write_bytes(up_alb)
                    (asset_dir / f"{asset_id}_flipbook.png").write_bytes(up_alb)
            if up_em:
                (asset_dir / f"{asset_id}_e.png").write_bytes(up_em)
                if spec.has_anim_texture:
                    (asset_dir / f"{asset_id}_anim_e.png").write_bytes(up_em)
                    (asset_dir / f"{asset_id}_flipbook_e.png").write_bytes(up_em)
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(up_bb, model_format="bbmodel"))
            f_clean_skin = oss.audit_clean_topology_and_skin(up_bb)
            if render_gifs:
                tt_gif = asset_dir / f"{asset_id}_turntable.gif"
                act_gif = asset_dir / f"{asset_id}_action.gif"
                contact_png = asset_dir / f"{asset_id}_contact.png"
                anim_names = [str(a.get("name") or "") for a in (up_bb.get("animations") or []) if isinstance(a, dict)]
                tt_clip = "idle_gleam" if "idle_gleam" in anim_names else ("idle_preview" if "idle_preview" in anim_names else "idle")
                act_clip = next((c for c in ("slash_glint_showcase", "spawn", "attack", "skill_breeze", "open") if c in anim_names), tt_clip)
                f_render = {
                    "turntable": bb_renderer.render_turntable_gif(
                        bb_path_f, tt_gif, clip=tt_clip, frames=gif_frames, fps=18, size=gif_size,
                        pitch_deg=spec.default_pitch, start_yaw_deg=spec.default_yaw, backdrop="auto",
                    ),
                    "action": bb_renderer.render_action_gif(
                        bb_path_f, act_gif, clip=act_clip, frames=gif_frames, fps=20, size=gif_size,
                        yaw_deg=spec.default_yaw, pitch_deg=spec.default_pitch, yaw_pan_deg=16.0,
                        backdrop="auto", contact_png=contact_png,
                    ),
                }
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight defect in {asset_id}: zfight={bb_audit['coplanar_zfight_pairs']}"
            )
        out_res: Dict[str, Any] = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(asset_dir),
            "bbmodel_path": str(bb_path_f),
            "obb_audit": bb_audit,
            "craft_audit": f_res.get("craft_audit"),
            "ok": True,
        }
        if f_clean_skin is not None:
            out_res["clean_skin_audit"] = f_clean_skin
            out_res["wave_tag"] = "v10.2_universal_grade_s"
        if f_res.get("mc_json_path"):
            out_res["mc_json_path"] = str(f_res["mc_json_path"])
            mc_v = f_res.get("mc_json_validation") or {}
            out_res["mc_obb_audit"] = {"coplanar_zfight_pairs": int(mc_v.get("coplanar_zfight_pairs", 0))}
        if f_res.get("mcmeta_path"):
            out_res["anim_png"] = str(f_res["albedo_png_path"])
            out_res["anim_mcmeta"] = str(f_res["mcmeta_path"])
        if f_render:
            out_res["render"] = f_render
        return out_res

    # Wave v7.9 Centennial R8+R9 Masters (0.0v alpha-cutout + R9 commercial anatomy)
    if asset_id in CENTENNIAL_V79_IDS:
        c_res = _lazy_centennial_v79().generate_centennial_asset(
            asset_id,
            asset_dir,
            render_gifs=render_gifs and (not v10_clean_skin),
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop="auto",
            run_judge=False,
            palette_override=palette_override,
        )
        bb_path_c = Path(c_res["bbmodel_path"])
        bb_audit = _normalize_audit(dict(c_res["obb_audit"]))
        c_clean_skin: Optional[Dict[str, Any]] = None
        c_render = (
            {"turntable": c_res["render"]["turntable"], "action": c_res["render"]["action"]}
            if c_res.get("render")
            else None
        )
        if v10_clean_skin:
            oss = _lazy_skin_shader()
            up_bb = oss.upgrade_bbmodel_to_v10_clean_skin(
                bb_path_c,
                asset_id=asset_id,
                archetype=ASSET_ARCHETYPES.get(asset_id, "auto"),
                out_path=bb_path_c,
            )
            up_alb, up_em = _extract_bbmodel_embedded_pngs(up_bb)
            if up_alb:
                (asset_dir / f"{asset_id}.png").write_bytes(up_alb)
                if spec.has_anim_texture:
                    (asset_dir / f"{asset_id}_anim.png").write_bytes(up_alb)
                    (asset_dir / f"{asset_id}_flipbook.png").write_bytes(up_alb)
            if up_em:
                (asset_dir / f"{asset_id}_e.png").write_bytes(up_em)
                if spec.has_anim_texture:
                    (asset_dir / f"{asset_id}_anim_e.png").write_bytes(up_em)
                    (asset_dir / f"{asset_id}_flipbook_e.png").write_bytes(up_em)
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(up_bb, model_format="bbmodel"))
            c_clean_skin = oss.audit_clean_topology_and_skin(up_bb)
            if render_gifs:
                tt_gif = asset_dir / f"{asset_id}_turntable.gif"
                act_gif = asset_dir / f"{asset_id}_action.gif"
                contact_png = asset_dir / f"{asset_id}_contact.png"
                anim_names = [str(a.get("name") or "") for a in (up_bb.get("animations") or []) if isinstance(a, dict)]
                tt_clip = "idle_gleam" if "idle_gleam" in anim_names else ("idle_preview" if "idle_preview" in anim_names else "idle")
                act_clip = next((c for c in ("slash_glint_showcase", "spawn", "attack", "skill_resonance") if c in anim_names), tt_clip)
                c_render = {
                    "turntable": bb_renderer.render_turntable_gif(
                        bb_path_c, tt_gif, clip=tt_clip, frames=gif_frames, fps=18, size=gif_size,
                        pitch_deg=spec.default_pitch, start_yaw_deg=spec.default_yaw, backdrop="auto",
                    ),
                    "action": bb_renderer.render_action_gif(
                        bb_path_c, act_gif, clip=act_clip, frames=gif_frames, fps=20, size=gif_size,
                        yaw_deg=spec.default_yaw, pitch_deg=spec.default_pitch, yaw_pan_deg=16.0,
                        backdrop="auto", contact_png=contact_png,
                    ),
                }
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight defect in {asset_id}: zfight={bb_audit['coplanar_zfight_pairs']}"
            )
        out_res = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(asset_dir),
            "bbmodel_path": str(bb_path_c),
            "obb_audit": bb_audit,
            "craft_audit": c_res.get("craft_audit"),
            "ok": True,
        }
        if c_clean_skin is not None:
            out_res["clean_skin_audit"] = c_clean_skin
            out_res["wave_tag"] = "v10.2_universal_grade_s"
        if c_res.get("mc_json_path"):
            out_res["mc_json_path"] = str(c_res["mc_json_path"])
            mc_v = c_res.get("mc_json_validation") or {}
            out_res["mc_obb_audit"] = {"coplanar_zfight_pairs": int(mc_v.get("coplanar_zfight_pairs", 0))}
        if c_res.get("mcmeta_path"):
            out_res["anim_png"] = str(c_res["albedo_png_path"])
            out_res["anim_mcmeta"] = str(c_res["mcmeta_path"])
        if c_render:
            out_res["render"] = c_render
        return out_res

    # Standard 3D Asset (.bbmodel + optional MC 3D .json + optional animated .png.mcmeta)
    asm = _BUILDER_DISPATCH[asset_id](palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
    if asset_id in NEXTGEN_V74_IDS or spec.family in ("kill_effects", "scenes_dioramas"):
        # Watertight CSG models use intentional non-coplanar joint welding with strict 0 z-fights.
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight defect in {asset_id}: zfight={bb_audit['coplanar_zfight_pairs']}"
            )
    elif bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
        raise RuntimeError(
            f"OBB geometry defect in {asset_id}: overlap={bb_audit['interpenetrating_pairs']} "
            f"zfight={bb_audit['coplanar_zfight_pairs']} details={diagnose_obb_defects(bb_dict)[:8]}"
        )

    remake_summary: Optional[Dict[str, Any]] = None
    if watertight_remake:
        bb_dict, remake_summary = apply_watertight_remake(
            bb_dict, spec, mode=remake_mode, normalize_uvs=normalize_uvs
        )
        bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
        if bb_audit["coplanar_zfight_pairs"] != 0:
            raise RuntimeError(
                f"Coplanar z-fight after watertight remake in {asset_id}: "
                f"zfight={bb_audit['coplanar_zfight_pairs']}"
            )

    bb_path = asset_dir / f"{asset_id}.bbmodel"
    flip_a_bytes: Optional[bytes] = None
    flip_e_bytes: Optional[bytes] = None
    flip_mcmeta_bytes: Optional[bytes] = None
    std_clean_skin: Optional[Dict[str, Any]] = None
    if spec.family == "weapons" and spec.has_anim_texture:
        sheen_rgb = (
            (210, 248, 255)
            if asset_id == "astrum_chronos_scythe_3d"
            else weapon_polish.WEAPON_SHEEN_COLORS.get(asset_id, (255, 250, 224))
        )
        flip_a_bytes, flip_e_bytes, flip_mcmeta_bytes = weapon_polish.build_glossy_sheen_flipbook(
            albedo_bytes,
            emissive_bytes,
            frames=8,
            sheen_rgb=sheen_rgb,
            frametime=2,
        )
        bb_dict = weapon_polish.embed_flipbook_into_bbmodel(
            bb_dict,
            flip_a_bytes,
            flip_e_bytes,
            frames=8,
            frametime=2,
        )
        if v10_clean_skin:
            oss = _lazy_skin_shader()
            bb_dict = oss.upgrade_bbmodel_to_v10_clean_skin(
                bb_dict,
                asset_id=asset_id,
                archetype=ASSET_ARCHETYPES.get(asset_id, "auto"),
            )
            up_alb, up_em = _extract_bbmodel_embedded_pngs(bb_dict)
            if up_alb:
                flip_a_bytes = up_alb
            if up_em:
                flip_e_bytes = up_em
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
            if bb_audit["coplanar_zfight_pairs"] != 0:
                raise RuntimeError(
                    f"Coplanar z-fight after v10 clean-skin upgrade in {asset_id}: "
                    f"zfight={bb_audit['coplanar_zfight_pairs']}"
                )
            std_clean_skin = oss.audit_clean_topology_and_skin(bb_dict)
        (asset_dir / f"{asset_id}.png").write_bytes(flip_a_bytes)
        (asset_dir / f"{asset_id}_e.png").write_bytes(flip_e_bytes)
        (asset_dir / f"{asset_id}.png.mcmeta").write_bytes(flip_mcmeta_bytes)
    else:
        if v10_clean_skin:
            oss = _lazy_skin_shader()
            bb_dict = oss.upgrade_bbmodel_to_v10_clean_skin(
                bb_dict,
                asset_id=asset_id,
                archetype=ASSET_ARCHETYPES.get(asset_id, "auto"),
            )
            up_alb, up_em = _extract_bbmodel_embedded_pngs(bb_dict)
            if up_alb:
                albedo_bytes = up_alb
            if up_em:
                emissive_bytes = up_em
            bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
            if bb_audit["coplanar_zfight_pairs"] != 0:
                raise RuntimeError(
                    f"Coplanar z-fight after v10 clean-skin upgrade in {asset_id}: "
                    f"zfight={bb_audit['coplanar_zfight_pairs']}"
                )
            std_clean_skin = oss.audit_clean_topology_and_skin(bb_dict)
        (asset_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
        (asset_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)

    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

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
    if remake_summary is not None:
        result["watertight_remake"] = remake_summary
    if std_clean_skin is not None:
        result["clean_skin_audit"] = std_clean_skin
        result["wave_tag"] = "v10.2_universal_grade_s"

    if spec.has_mc_json:
        tex_ref = f"{NAMESPACE}:item/{asset_id}"
        if spec.has_anim_texture:
            if flip_a_bytes is not None and flip_e_bytes is not None and flip_mcmeta_bytes is not None:
                anim_a, anim_e, mcmeta_b = flip_a_bytes, flip_e_bytes, flip_mcmeta_bytes
                (asset_dir / f"{asset_id}_flipbook.png").write_bytes(anim_a)
                (asset_dir / f"{asset_id}_flipbook_e.png").write_bytes(anim_e)
                (asset_dir / f"{asset_id}_flipbook.png.mcmeta").write_bytes(mcmeta_b)
                result["flipbook_png"] = str(asset_dir / f"{asset_id}_flipbook.png")
                result["flipbook_emissive_png"] = str(asset_dir / f"{asset_id}_flipbook_e.png")
            else:
                anim_a, anim_e, mcmeta_b = make_animated_strip_png(albedo_bytes, emissive_bytes, n_frames=4, frametime=2)
            (asset_dir / f"{asset_id}_anim.png").write_bytes(anim_a)
            (asset_dir / f"{asset_id}_anim_e.png").write_bytes(anim_e)
            (asset_dir / f"{asset_id}_anim.png.mcmeta").write_bytes(mcmeta_b)
            result["anim_png"] = str(asset_dir / f"{asset_id}_anim.png")
            result["anim_mcmeta"] = str(asset_dir / f"{asset_id}_anim.png.mcmeta")

        disp = (
            _lazy_style_schools_v69().RELIC_64X_DISPLAY_TRANSFORMS
            if asset_id == "solaris_sunblade_katana_relic"
            else _DISPLAY_MAP[asset_id]
        )
        mc_doc = asm.build_mc_json_dict(
            texture_ref=tex_ref,
            display_transforms=disp,
        )
        if asset_id in NEXTGEN_V74_IDS:
            mc_val = _lazy_nextgen_v74().validate_vanilla_mc_json_schema(mc_doc, label=asset_id)
            if not mc_val["ok"]:
                raise RuntimeError(f"MC 3D JSON validation failed for {asset_id}: {mc_val['errors']}")
            mc_path = asset_dir / f"{asset_id}.json"
            mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
            result["mc_json_path"] = str(mc_path)
            result["mc_obb_audit"] = {"coplanar_zfight_pairs": mc_val["coplanar_zfight_pairs"]}
        else:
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
        tt_clip = (
            "idle_preview"
            if spec.family == "kill_effects"
            else (
                "idle_scene"
                if spec.family == "scenes_dioramas"
                else ("idle_gleam" if spec.family == "weapons" else "idle")
            )
        )
        act_clip = (
            "spawn"
            if spec.family == "kill_effects"
            else (
                "action_beat"
                if spec.family == "scenes_dioramas"
                else (
                    "slash_glint_showcase"
                    if spec.family == "weapons"
                    else (
                        "divine_flare"
                        if asset_id in ("valkyrie_seraph_wings", "seraphim_archangel_wings_ornate")
                        else "attack"
                    )
                )
            )
        )
        tt_info = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip=tt_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop="auto",
        )
        act_info = bb_renderer.render_action_gif(
            bb_path,
            act_gif,
            clip=act_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=16.0,
            backdrop="auto",
            contact_png=contact_png,
        )
        result["render"] = {"turntable": tt_info, "action": act_info}

    return result


def _commercial_asset_kind(spec: AssetSpec) -> str:
    """Map a studio AssetSpec into omni_commercial_pack asset_kind."""
    if spec.is_multi_stage:
        return "crop"
    if spec.family == "bosses":
        return "boss"
    if spec.family == "weapons":
        return "weapon"
    if spec.family == "furniture_crops_fishing":
        if spec.asset_id == "abyssal_lanternfish_fishing":
            return "creature"
        return "furniture"
    if spec.family == "pets_mounts_cosmetics":
        if "mount" in spec.asset_id or spec.asset_id == "silverfang_fenrir_guardian":
            return "mount"
        if "wings" in spec.asset_id or "backpack" in spec.asset_id:
            return "relic"
        return "pet"
    if spec.family in ("kill_effects", "scenes_dioramas"):
        return "furniture"
    return "boss"


DEFAULT_EXOTIC_FONT_DIR = Path(
    "mckit-studio-output/exotic_cinematic_dropin_bundle/ui_resourcepack/assets/exotic/font"
)


def _clamp_bitmap_font_png_bytes(
    raw_png: bytes,
    grid_w: int,
    grid_h: int,
    max_cell_px: int = 256,
) -> bytes:
    """Scale oversized bitmap font textures proportionally so each glyph cell fits Minecraft's 256px FontTexture."""
    if grid_w <= 0 or grid_h <= 0:
        return raw_png
    with Image.open(io.BytesIO(raw_png)) as im:
        tw, th = im.size
        cell_w = tw // grid_w
        cell_h = th // grid_h
        if (
            tw % grid_w == 0
            and th % grid_h == 0
            and cell_w <= max_cell_px
            and cell_h <= max_cell_px
        ):
            return raw_png
        scale = min(
            max_cell_px / float(max(1, cell_w)),
            max_cell_px / float(max(1, cell_h)),
            1.0,
        )
        new_cell_w = max(1, min(max_cell_px, int(round(cell_w * scale))))
        new_cell_h = max(1, min(max_cell_px, int(round(cell_h * scale))))
        new_w = new_cell_w * grid_w
        new_h = new_cell_h * grid_h
        rgba = im.convert("RGBA").resize((new_w, new_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgba.save(buf, format="PNG", optimize=True, compress_level=9)
        return buf.getvalue()


def _sanitize_server_runtime_text(text: str) -> str:
    """Ensure bundled server configs and install docs target Paper & Purpur without unverified Folia claims."""
    out = text.replace(
        "Paper / Purpur / Folia 1.21.4 through 26.3",
        "Paper & Purpur 1.21.4 - 26.3",
    )
    out = out.replace(
        "(Paper/Folia 1.21.4-26.3)",
        "(Paper & Purpur 1.21.4 - 26.3)",
    )
    out = out.replace(
        "OmniStudio Enterprise Mega-Pack",
        "OmniStudio v4.0 All-In-One Pack",
    )
    return out


def _build_pack_readme_md(
    *,
    studio_bbmodels: int,
    ui_pack_count: int,
    voxel_3dpixel_models: int,
    sprites32_count: int,
    icons16_count: int,
    pixelfx_vfx_count: int,
    total_products: int,
    chroma_variants: int,
    geckolib_rigs: int,
    custom_sounds: int,
    yaml_config_count: int,
    ecosystem_config_count: int,
    exotic_font_files: Sequence[str],
    exotic_wired_texture_count: int,
    exotic_texture_count: int,
    exotic_orphan_texture_count: int,
    has_bb_plugin: bool,
) -> str:
    """Build the unified ASCII README.md bundled at the root of the OmniStudio v4.0 All-In-One Pack."""
    studio_total = studio_bbmodels + ui_pack_count
    total_visual = total_products + chroma_variants
    total_configs = yaml_config_count + ecosystem_config_count
    exotic_cov = (
        round(100.0 * exotic_wired_texture_count / exotic_texture_count, 2)
        if exotic_texture_count > 0
        else 100.0
    )
    font_names = ", ".join(f"`{Path(p).name}`" for p in exotic_font_files) if exotic_font_files else "none"
    bb_line = "`tools/omni_studio_bb_plugin.js` (included)" if has_bb_plugin else "not bundled"

    lines = [
        "# OmniStudio v4.0 - All-In-One Minecraft Pack",
        "",
        "Unified version: `OmniStudio v4.0`",
        "Supported server runtime: `Paper & Purpur 1.21.4 - 26.3` (Java 21+)",
        "",
        "## Platform Support & Compatibility",
        "",
        "- **Server Plugins (`server_configs/`)**: Built and validated for `Paper & Purpur 1.21.4 - 26.3` with ModelEngine v4 (`R4.0+`), MythicMobs `5.7+`, MCPets `4.x`, Nexo, ItemsAdder `4.x`, CraftEngine `0.0.40+`, CustomCrops `3.6+`, BetterHUD, TAB / LuckPerms, and HMCCosmetics.",
        "- **Important runtime note**: Third-party MythicMobs and ModelEngine server configs target `Paper & Purpur 1.21.4 - 26.3` only; no Folia support is claimed or verified for those plugin configs.",
        f"- **Resource Pack (`pack.mcmeta`)**: Dual-era Minecraft `1.21.4 - 26.3` resource pack supporting vanilla client item definitions (`assets/{NAMESPACE}/items/*.json`) and bitmap font registries.",
        "- **Modloader Rigs (`geckolib/`)**: GeckoLib 4 / AzureLib geometry (`1.12.0`) and animation (`1.8.0`) exports for Fabric, NeoForge, and Forge.",
        "",
        "## Reconciled Asset Inventory",
        "",
        "| Category | Count | Pack Location |",
        "| :--- | ---: | :--- |",
        f"| Studio 3D `.bbmodel` Rigs | {studio_bbmodels} | `modelengine/blueprints/` |",
        f"| Studio UI / HUD / Font Packs | {ui_pack_count} | `assets/{NAMESPACE}/` & `assets/exotic/` |",
        f"| Total Studio Catalog Assets | {studio_total} | 7 studio families |",
        f"| 3D-Pixel Voxel Models | {voxel_3dpixel_models} | `blueprints/voxel_3dpixel/` & `assets/{NAMESPACE}/models/item/voxel3d/` |",
        f"| Animated `32x32` Item Sprites | {sprites32_count} | `assets/{NAMESPACE}/textures/item/sprites32/` |",
        f"| Animated `16x16` Item Icons | {icons16_count} | `assets/{NAMESPACE}/textures/item/icons16/` |",
        f"| Animated `64x64` PixelFX Combat VFX | {pixelfx_vfx_count} | `assets/{NAMESPACE}/textures/item/pixelfx/` |",
        f"| **Total Base Products** | **{total_products}** | Reconciled across all studio & 2D/voxel/VFX tiers |",
        f"| Oklch Chroma Elemental Variants | {chroma_variants} | `blueprints/chroma_variants/` & `assets/{NAMESPACE}/items/` |",
        f"| **Total Visual Products + Variants** | **{total_visual}** | Base products + Chroma variants |",
        f"| GeckoLib 4 / AzureLib Rigs | {geckolib_rigs} | `geckolib/geo/` & `geckolib/animations/` |",
        f"| Procedural `.ogg` Foley Sounds | {custom_sounds} | `assets/{NAMESPACE}/sounds/` & `sounds.json` |",
        f"| Server Plugin Config Files | {total_configs} | `server_configs/` ({yaml_config_count} core + {ecosystem_config_count} ecosystem) |",
        f"| Exotic Font JSON Registries | {len(exotic_font_files)} | `assets/exotic/font/` ({exotic_wired_texture_count}/{exotic_texture_count} PNGs wired, {exotic_cov:.1f}%, {exotic_orphan_texture_count} orphans) |",
        "",
        f"Blockbench desktop plugin: {bb_line}",
        "",
        "## Exotic UI Font Wiring",
        "",
        f"- Bundled font JSONs under `assets/exotic/font/`: {font_names}.",
        f"- Texture coverage: `{exotic_wired_texture_count}/{exotic_texture_count}` (`{exotic_cov:.1f}%`) of PNGs under `assets/exotic/textures/` are wired by `assets/exotic/font/*.json` with `{exotic_orphan_texture_count}` orphan textures.",
        "- All bitmap font glyph cells are clamped to `<= 256px` to satisfy Minecraft's `256x256` `FontTexture` atlas constraint while preserving each provider's declared `height` and `ascent`.",
        "",
        "## Flipbook Animation Specifications",
        "",
        "- Minecraft animates `.png.mcmeta` flipbook texture strips on the vanilla `20 TPS (20 fps max in-game)` tick clock.",
        "- All animated sprites (`sprites32`), icons (`icons16`), PixelFX strips (`pixelfx`), and animated 3D weapon textures use `interpolate: false` for sharp pixel-art frame transitions (`frametime: 1` = 20 fps max, `frametime: 2` = 10 fps, `frametime: 3` = 6.67 fps).",
        "",
        "## Quick Installation",
        "",
        "See `README_INSTALL.txt` in this archive for step-by-step installation commands for ModelEngine v4, MythicMobs, MCPets, Nexo, ItemsAdder, CraftEngine, CustomCrops, BetterHUD, TAB, HMCCosmetics, and GeckoLib 4 on `Paper & Purpur 1.21.4 - 26.3`.",
        "",
        "## OmniSMP Open Showcase & Server Evaluation License",
        "",
        "Copyright (c) OmniSMP. All rights reserved except as explicitly granted below.",
        "",
        "1. **Permitted Evaluation & Showcase Use**: You may download, inspect, audit, and deploy this `OmniStudio v4.0` pack on private, local, or staging `Paper & Purpur 1.21.4 - 26.3` Minecraft servers for technical evaluation, compatibility testing, and showcase review with clear attribution to OmniSMP (`OmniStudio v4.0`).",
        "2. **Commercial Production & Redistribution Restrictions**: You may not resell, sublicense, re-upload, mirror as a standalone pack, or bundle extracted `.bbmodel`, `.geo.json`, `.png`, `.ogg`, font JSON, or YAML config assets into another paid or public marketplace product without a separate commercial license from OmniSMP.",
        "3. **No Warranty**: Assets and plugin configs are provided on an as-is basis. Always back up `plugins/`, resource pack hosting, and server worlds before deploying updates.",
        "",
    ]
    return "\n".join(lines)


def compile_all_in_one_pack(
    assets_dir: Path | str,
    out_zip: Path | str,
    vanilla16_dir: Optional[Path | str] = None,
    voxel3d_dir: Optional[Path | str] = None,
    anim2d_dir: Optional[Path | str] = None,
    exotic2d_dir: Optional[Path | str] = None,
    exotic16_dir: Optional[Path | str] = None,
    pixelfx_dir: Optional[Path | str] = None,
    bb_plugin_path: Optional[Path | str] = None,
    exotic_font_dir: Optional[Path | str] = None,
    include_commercial_extras: bool = True,
) -> Dict[str, Any]:
    """Compile all 83 studio assets, 48 voxel/2D/PixelFX assets (131 total products), 32 Chroma variants,
    77 GeckoLib 4 rigs, 5 Exotic font registries, 46 procedural .ogg Foley sounds, 11 core server plugin
    YAML configs, 40 multi-plugin ecosystem configs, Blockbench desktop plugin, README.md, and
    README_INSTALL.txt into a zero-drift verified ZIP for Paper & Purpur 1.21.4 - 26.3.
    """
    import tempfile
    import yaml

    src_root = Path(assets_dir)
    zip_path = Path(out_zip)
    engine = pp.OklabPaletteEngine()
    compiler = pp.ResourcePackCompiler(
        namespace=NAMESPACE,
        pack_name="OmniStudio-AllInOne-Pack",
        version="4.0.0",
        description=(
            "OmniStudio v4.0: 131-Asset / 163-Variant Sculpted Studio Pack "
            "+ Wired Exotic Fonts, 46 Foley SFX, 77 GeckoLib 4 Rigs & 51 Server Configs (Paper/Purpur 1.21.4-26.3)"
        ),
        engine=engine,
    )
    comm = _lazy_commercial_pack()
    bbgen = _lazy_bb_plugin_gen()
    sfx = _lazy_sound_synth()
    eco = _lazy_plugin_ecosystem()

    files_map: Dict[str, bytes] = {
        "pack.mcmeta": compiler._pack_mcmeta_bytes("universal"),
        "pack.png": pp._build_pack_icon_png(engine, theme="solar_gold", archetype="gem", compress_png=True),
    }

    commercial_bb_cache: Dict[str, Dict[str, Any]] = {}
    packaged_item_models: Dict[str, Dict[str, Any]] = {}
    config_catalog_entries: List[Dict[str, Any]] = []
    studio_bb_count = 0
    ui_pack_count = 0
    geckolib_count = 0

    # 1. Collect all 37 studio .bbmodel blueprints, GeckoLib 4 rigs, MC 3D JSONs, textures, and UI packs
    for spec in CATALOG.values():
        adir = src_root / spec.family / spec.asset_id
        if not adir.is_dir():
            continue

        asset_kind = _commercial_asset_kind(spec)
        style_school = ASSET_STYLE_SCHOOL_MAP.get(spec.asset_id, "cinematic_boss")
        bb_file = adir / f"{spec.asset_id}.bbmodel"
        if bb_file.is_file():
            raw_bb = json.loads(bb_file.read_text(encoding="utf-8"))
            curated_v693_ids = {
                "arcanist_spell_table",
                "mimic_treasure_chest",
                "royal_dragon_throne",
                "celestial_runestone_portal",
                "abyssal_lanternfish_fishing",
                "wayfarer_adventurer_backpack",
                "valkyrie_seraph_wings",
                "seraphim_archangel_wings_ornate",
                "lunar_lotus_crop",
                "starlight_berry_crop",
            }
            if (
                include_commercial_extras
                and spec.family not in ("weapons", "kill_effects", "scenes_dioramas")
                and spec.asset_id not in curated_v693_ids
                and spec.asset_id not in NEXTGEN_V74_IDS
                and spec.asset_id not in FEATHERED_V77_IDS
                and spec.asset_id not in CENTENNIAL_V79_IDS
                and spec.asset_id not in CLEAN_SKIN_V96_IDS
                and spec.asset_id not in EXOTIC_V110_3D_IDS
            ):
                comm_bb = comm.ensure_commercial_animations(raw_bb, asset_kind=asset_kind)
            else:
                comm_bb = raw_bb
            commercial_bb_cache[spec.asset_id] = comm_bb
            compact_bb = _compact_bbmodel_for_pack(comm_bb, colors=256)
            files_map[f"modelengine/blueprints/{spec.asset_id}.bbmodel"] = (
                json.dumps(compact_bb, separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            studio_bb_count += 1

            # Export GeckoLib 4 / AzureLib geometry (1.12.0) and animations (1.8.0)
            geo_doc, anim_doc, _ = bbgen.convert_bbmodel_to_geckolib(comm_bb, model_name=spec.asset_id)
            files_map[f"geckolib/geo/{spec.asset_id}.geo.json"] = (
                json.dumps(_round_compact_floats(geo_doc, 3), separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            files_map[f"geckolib/animations/{spec.asset_id}.animation.json"] = (
                json.dumps(_round_compact_floats(anim_doc, 2), separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            geckolib_count += 1

            # Entity diffuse/emissive atlases for hybrid, style-school, Next-Gen v7.4, Feathered v7.7, Centennial v7.9, KillFX, and Scene rigs
            if (
                spec.asset_id.endswith("_hybrid")
                or (spec.asset_id in STYLE_SCHOOL_V69_IDS and not spec.has_mc_json)
                or (spec.asset_id in NEXTGEN_V74_IDS and not spec.has_mc_json)
                or (spec.asset_id in FEATHERED_V77_IDS and not spec.has_mc_json)
                or (spec.asset_id in CENTENNIAL_V79_IDS and not spec.has_mc_json)
                or (spec.asset_id in CLEAN_SKIN_V96_IDS and not spec.has_mc_json)
                or (spec.asset_id in EXOTIC_V110_3D_IDS and not spec.has_mc_json)
                or spec.family in ("kill_effects", "scenes_dioramas")
            ):
                alb_file = adir / f"{spec.asset_id}.png"
                em_file = adir / f"{spec.asset_id}_e.png"
                if alb_file.is_file():
                    files_map[f"assets/{NAMESPACE}/textures/entity/{spec.asset_id}.png"] = (
                        _optimize_png_bytes_for_pack(alb_file.read_bytes(), colors=256)
                    )
                if em_file.is_file():
                    files_map[f"assets/{NAMESPACE}/textures/entity/{spec.asset_id}_e.png"] = (
                        _optimize_png_bytes_for_pack(em_file.read_bytes(), colors=256)
                    )

            has_item_model = bool(
                spec.has_mc_json
                or spec.is_multi_stage
                or spec.asset_id == "seraphim_archangel_wings_ornate"
            )
            if spec.asset_id == "abyssal_lanternfish_fishing":
                has_item_model = False

            bb_variants = (
                list(comm.DEFAULT_CHROMA_VARIANTS)
                if (include_commercial_extras and spec.asset_id in CHROMA_FLAGSHIP_IDS)
                else []
            )
            item_variants = (
                list(comm.DEFAULT_CHROMA_VARIANTS)
                if (include_commercial_extras and spec.asset_id in CHROMA_ITEM_FLAGSHIP_IDS)
                else []
            )
            config_catalog_entries.append(
                {
                    "asset_id": spec.asset_id,
                    "title": spec.title,
                    "asset_kind": asset_kind,
                    "family": spec.family,
                    "style_school": style_school,
                    "model_subdir": "item",
                    "blueprint_path": f"modelengine/blueprints/{spec.asset_id}.bbmodel",
                    "has_item_model": has_item_model,
                    "stages": 4 if spec.is_multi_stage else 3,
                    "animations": [str(a.get("name") or "") for a in (comm_bb.get("animations") or []) if isinstance(a, dict)],
                    "variants": bb_variants,
                    "item_variants": item_variants,
                }
            )

        # Multi-stage crops (4 stages + crisp 16x16 seed PNG/model/item JSON)
        if spec.is_multi_stage:
            for st in range(4):
                sname = f"{spec.asset_id}_stage_{st}"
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

            seed_id = comm._crop_seed_id(spec.asset_id)
            seed_png = _build_crop_seed_icon_png(spec.asset_id, engine)
            files_map[f"assets/{NAMESPACE}/textures/item/{seed_id}.png"] = seed_png
            seed_model = {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": f"{NAMESPACE}:item/{seed_id}"},
            }
            files_map[f"assets/{NAMESPACE}/models/item/{seed_id}.json"] = (
                json.dumps(seed_model, indent=2, ensure_ascii=True) + "\n"
            ).encode("utf-8")
            seed_item = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{seed_id}"}}
            files_map[f"assets/{NAMESPACE}/items/{seed_id}.json"] = (
                json.dumps(seed_item, indent=2, ensure_ascii=True) + "\n"
            ).encode("utf-8")
            continue

        # Vanilla-compliant 3D wearable item model JSON + textures for seraphim_archangel_wings_ornate
        if spec.asset_id == "seraphim_archangel_wings_ornate":
            w_asm = _build_seraphim_archangel_wings_item()
            _, w_alb, w_em = w_asm.build_dict()
            w_mc = w_asm.build_mc_json_dict(
                texture_ref=f"{NAMESPACE}:item/{spec.asset_id}",
                display_transforms=WINGS_DISPLAY_TRANSFORMS,
            )
            w_val = validate_mc_json_constraints(w_mc, label=spec.asset_id)
            if not w_val["ok"]:
                raise RuntimeError(f"MC 3D JSON validation failed for {spec.asset_id}: {w_val['errors']}")
            files_map[f"assets/{NAMESPACE}/models/item/{spec.asset_id}.json"] = (
                json.dumps(w_mc, indent=2, ensure_ascii=True) + "\n"
            ).encode("utf-8")
            files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = w_alb
            files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = w_em
            w_item = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{spec.asset_id}"}}
            files_map[f"assets/{NAMESPACE}/items/{spec.asset_id}.json"] = (
                json.dumps(w_item, indent=2, ensure_ascii=True) + "\n"
            ).encode("utf-8")
            packaged_item_models[spec.asset_id] = {
                "mc_doc": w_mc,
                "diffuse_bytes": w_alb,
                "emissive_bytes": w_em,
                "mcmeta_bytes": None,
            }

        # Standard MC 3D JSON models (including Solaris Sunblade Katana 8-frame flipbook)
        if spec.has_mc_json:
            jp = adir / f"{spec.asset_id}.json"
            if jp.is_file():
                mc_raw = jp.read_bytes()
                files_map[f"assets/{NAMESPACE}/models/item/{spec.asset_id}.json"] = mc_raw
                flip_png = adir / f"{spec.asset_id}_flipbook.png"
                flip_e = adir / f"{spec.asset_id}_flipbook_e.png"
                flip_meta = adir / f"{spec.asset_id}_flipbook.png.mcmeta"
                anim_png = adir / f"{spec.asset_id}_anim.png"
                anim_e = adir / f"{spec.asset_id}_anim_e.png"
                anim_meta = adir / f"{spec.asset_id}_anim.png.mcmeta"
                used_alb: Optional[bytes] = None
                used_em: Optional[bytes] = None
                used_meta: Optional[bytes] = None
                if spec.has_anim_texture and flip_png.is_file() and flip_meta.is_file():
                    used_alb = flip_png.read_bytes()
                    used_meta = flip_meta.read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = used_alb
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png.mcmeta"] = used_meta
                    if flip_e.is_file():
                        used_em = flip_e.read_bytes()
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = used_em
                elif spec.has_anim_texture and anim_png.is_file() and anim_meta.is_file():
                    used_alb = anim_png.read_bytes()
                    used_meta = anim_meta.read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = used_alb
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png.mcmeta"] = used_meta
                    if anim_e.is_file():
                        used_em = anim_e.read_bytes()
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = used_em
                elif (
                    spec.has_anim_texture
                    and (adir / f"{spec.asset_id}.png").is_file()
                    and (adir / f"{spec.asset_id}.png.mcmeta").is_file()
                ):
                    used_alb = (adir / f"{spec.asset_id}.png").read_bytes()
                    used_meta = (adir / f"{spec.asset_id}.png.mcmeta").read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = used_alb
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png.mcmeta"] = used_meta
                    if (adir / f"{spec.asset_id}_e.png").is_file():
                        used_em = (adir / f"{spec.asset_id}_e.png").read_bytes()
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = used_em
                        if (adir / f"{spec.asset_id}_e.png.mcmeta").is_file():
                            files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png.mcmeta"] = (
                                adir / f"{spec.asset_id}_e.png.mcmeta"
                            ).read_bytes()
                elif (adir / f"{spec.asset_id}.png").is_file():
                    used_alb = (adir / f"{spec.asset_id}.png").read_bytes()
                    files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}.png"] = used_alb
                    if (adir / f"{spec.asset_id}_e.png").is_file():
                        used_em = (adir / f"{spec.asset_id}_e.png").read_bytes()
                        files_map[f"assets/{NAMESPACE}/textures/item/{spec.asset_id}_e.png"] = used_em
                item_def = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{spec.asset_id}"}}
                files_map[f"assets/{NAMESPACE}/items/{spec.asset_id}.json"] = (
                    json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
                ).encode("utf-8")
                if used_alb is not None:
                    packaged_item_models[spec.asset_id] = {
                        "mc_doc": json.loads(mc_raw.decode("utf-8")),
                        "diffuse_bytes": used_alb,
                        "emissive_bytes": used_em,
                        "mcmeta_bytes": used_meta,
                    }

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

        # Family 5: copy all assets/** files cleanly and register UI packs in catalog
        if spec.is_ui_pack:
            ui_pack_count += 1
            assets_sub = adir / "assets"
            if assets_sub.is_dir():
                for fpath in sorted(assets_sub.rglob("*")):
                    if fpath.is_file():
                        rel = fpath.relative_to(adir).as_posix()
                        files_map[rel] = fpath.read_bytes()
            config_catalog_entries.append(
                {
                    "asset_id": spec.asset_id,
                    "title": spec.title,
                    "asset_kind": "ui_pack",
                    "family": spec.family,
                    "style_school": style_school,
                    "has_item_model": False,
                    "variants": [],
                    "item_variants": [],
                }
            )

    # 1b. Bundle all Exotic font JSON registries cleanly into assets/exotic/font/
    ef_root: Optional[Path] = Path(exotic_font_dir) if exotic_font_dir is not None else None
    has_exotic_textures = any(
        k.startswith("assets/exotic/textures/") and k.endswith(".png") for k in files_map
    )
    if ef_root is None and has_exotic_textures and DEFAULT_EXOTIC_FONT_DIR.is_dir():
        ef_root = DEFAULT_EXOTIC_FONT_DIR
    exotic_font_files_bundled: List[str] = []
    if ef_root is not None and ef_root.is_dir() and (has_exotic_textures or exotic_font_dir is not None):
        ef_tex_root = ef_root.parent / "textures"
        wired_exotic_refs: set[str] = set()
        for fjp in sorted(ef_root.glob("*.json")):
            fdoc = json.loads(fjp.read_text(encoding="utf-8"))
            for prov in fdoc.get("providers") or []:
                if not isinstance(prov, dict) or prov.get("type") != "bitmap":
                    continue
                f_ref = str(prov.get("file") or "")
                if f_ref.startswith("exotic:"):
                    sub_path = f_ref[len("exotic:") :]
                    expected_png = f"assets/exotic/textures/{sub_path}"
                    wired_exotic_refs.add(expected_png)
                    if expected_png not in files_map and ef_tex_root.is_dir():
                        src_png = ef_tex_root / sub_path
                        if src_png.is_file():
                            files_map[expected_png] = src_png.read_bytes()
            font_rel = f"assets/exotic/font/{fjp.name}"
            files_map[font_rel] = json.dumps(fdoc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
            exotic_font_files_bundled.append(font_rel)
        # Drop any legacy unreferenced Exotic textures so font wiring stays 100% with 0 orphans
        if wired_exotic_refs:
            for stale_key in [
                k
                for k in list(files_map.keys())
                if k.startswith("assets/exotic/textures/")
                and k.endswith(".png")
                and k not in wired_exotic_refs
            ]:
                del files_map[stale_key]

    # 2. Bundle all 10 v64_voxel_bevel 3D-pixel models (.bbmodel + .png + _e.png + MC .json + 1.21.4+ client items)
    v3d_root: Optional[Path] = Path(voxel3d_dir) if voxel3d_dir is not None else None
    if v3d_root is None:
        sibling_v3d = src_root.parent / "training_history" / "v64_voxel_bevel"
        if sibling_v3d.is_dir():
            v3d_root = sibling_v3d
    voxel3d_count = 0
    if v3d_root is not None and v3d_root.is_dir():
        for bb_path in sorted(v3d_root.glob("*.bbmodel")):
            vid = bb_path.stem
            png_path = v3d_root / f"{vid}.png"
            em_path = v3d_root / f"{vid}_e.png"
            mc_path = v3d_root / f"{vid}.json"
            if not png_path.is_file() or not mc_path.is_file():
                continue
            v_bb_doc = _compact_bbmodel_for_pack(json.loads(bb_path.read_text(encoding="utf-8")), colors=256)
            v_png_opt = _optimize_png_bytes_for_pack(png_path.read_bytes(), colors=256)
            files_map[f"blueprints/voxel_3dpixel/{vid}.bbmodel"] = (
                json.dumps(v_bb_doc, separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            files_map[f"blueprints/voxel_3dpixel/{vid}.png"] = v_png_opt
            v_em_opt = _optimize_png_bytes_for_pack(em_path.read_bytes(), colors=256) if em_path.is_file() else None
            if v_em_opt is not None:
                files_map[f"blueprints/voxel_3dpixel/{vid}_e.png"] = v_em_opt

            mc_doc = json.loads(mc_path.read_text(encoding="utf-8"))
            mc_doc["textures"] = {
                "0": f"{NAMESPACE}:item/voxel3d/{vid}",
                "particle": f"{NAMESPACE}:item/voxel3d/{vid}",
            }
            files_map[f"assets/{NAMESPACE}/models/item/voxel3d/{vid}.json"] = (
                json.dumps(mc_doc, separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            files_map[f"assets/{NAMESPACE}/textures/item/voxel3d/{vid}.png"] = v_png_opt
            if v_em_opt is not None:
                files_map[f"assets/{NAMESPACE}/textures/item/voxel3d/{vid}_e.png"] = v_em_opt
            item_def = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/voxel3d/{vid}"}}
            files_map[f"assets/{NAMESPACE}/items/voxel3d/{vid}.json"] = (
                json.dumps(item_def, separators=(",", ":"), ensure_ascii=True)
            ).encode("utf-8")
            voxel3d_count += 1
            config_catalog_entries.append(
                {
                    "asset_id": vid,
                    "title": vid.replace("_", " ").title(),
                    "asset_kind": "relic",
                    "family": "voxel_3dpixel",
                    "style_school": ASSET_STYLE_SCHOOL_MAP.get(vid, "ornate_fantasy"),
                    "model_subdir": "item/voxel3d",
                    "blueprint_path": f"blueprints/voxel_3dpixel/{vid}.bbmodel",
                    "has_item_model": True,
                    "animations": ["idle", "inspect"],
                    "variants": [],
                    "item_variants": [],
                }
            )

    # 3. Bundle all 32x32 animated sprites (10 v64_anim_2d + 4 v110_exotic_2d = 14)
    a2d_root: Optional[Path] = Path(anim2d_dir) if anim2d_dir is not None else None
    if a2d_root is None:
        sibling_a2d = src_root.parent / "training_history" / "v64_anim_2d"
        if sibling_a2d.is_dir():
            a2d_root = sibling_a2d
    e2d_root: Optional[Path] = Path(exotic2d_dir) if exotic2d_dir is not None else None
    if e2d_root is None:
        sibling_e2d = src_root.parent / "training_history" / "v110_exotic_2d"
        if sibling_e2d.is_dir():
            e2d_root = sibling_e2d
    sprites32_count = 0
    seen_sprites32: set[str] = set()

    def _add_sprite32(sid: str, png_path: Path, mcmeta_path: Path) -> None:
        nonlocal sprites32_count
        if sid in seen_sprites32 or not png_path.is_file() or not mcmeta_path.is_file():
            return
        seen_sprites32.add(sid)
        files_map[f"assets/{NAMESPACE}/textures/item/sprites32/{sid}.png"] = png_path.read_bytes()
        files_map[f"assets/{NAMESPACE}/textures/item/sprites32/{sid}.png.mcmeta"] = mcmeta_path.read_bytes()
        sp_model = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"{NAMESPACE}:item/sprites32/{sid}"},
        }
        files_map[f"assets/{NAMESPACE}/models/item/sprites32/{sid}.json"] = (
            json.dumps(sp_model, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        sp_item = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/sprites32/{sid}"}}
        files_map[f"assets/{NAMESPACE}/items/sprites32/{sid}.json"] = (
            json.dumps(sp_item, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        sprites32_count += 1
        config_catalog_entries.append(
            {
                "asset_id": sid,
                "title": sid.replace("_", " ").title(),
                "asset_kind": "icon_32x32",
                "family": "sprites32",
                "style_school": "animated_relic_64x",
                "model_subdir": "item/sprites32",
                "has_item_model": True,
                "variants": [],
                "item_variants": [],
            }
        )

    if a2d_root is not None and a2d_root.is_dir():
        for mcmeta_path in sorted(a2d_root.glob("*.png.mcmeta")):
            png_name = mcmeta_path.name[: -len(".mcmeta")]
            _add_sprite32(png_name[: -len(".png")], a2d_root / png_name, mcmeta_path)
    if e2d_root is not None and e2d_root.is_dir():
        for sub_dir in sorted(p for p in e2d_root.iterdir() if p.is_dir()):
            sid = sub_dir.name
            _add_sprite32(sid, sub_dir / f"{sid}.png", sub_dir / f"{sid}.png.mcmeta")
        for mcmeta_path in sorted(e2d_root.glob("*.png.mcmeta")):
            png_name = mcmeta_path.name[: -len(".mcmeta")]
            _add_sprite32(png_name[: -len(".png")], e2d_root / png_name, mcmeta_path)

    # 4. Bundle all 16x16 animated RPG/crop icon strips (12 v67_vanilla16_2d + 6 v110_exotic_icons16 = 18)
    v16_root: Optional[Path] = Path(vanilla16_dir) if vanilla16_dir is not None else None
    if v16_root is None:
        sibling_v16 = src_root.parent / "training_history" / "v67_vanilla16_2d"
        if sibling_v16.is_dir():
            v16_root = sibling_v16
    e16_root: Optional[Path] = Path(exotic16_dir) if exotic16_dir is not None else None
    if e16_root is None:
        sibling_e16 = src_root.parent / "training_history" / "v110_exotic_icons16"
        if sibling_e16.is_dir():
            e16_root = sibling_e16
    icons16_count = 0
    seen_icons16: set[str] = set()

    def _add_icon16(icon_id: str, png_path: Path, mcmeta_path: Path) -> None:
        nonlocal icons16_count
        if icon_id in seen_icons16 or not png_path.is_file() or not mcmeta_path.is_file():
            return
        seen_icons16.add(icon_id)
        files_map[f"assets/{NAMESPACE}/textures/item/icons16/{icon_id}.png"] = png_path.read_bytes()
        files_map[f"assets/{NAMESPACE}/textures/item/icons16/{icon_id}.png.mcmeta"] = mcmeta_path.read_bytes()
        icon_model = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"{NAMESPACE}:item/icons16/{icon_id}"},
        }
        files_map[f"assets/{NAMESPACE}/models/item/icons16/{icon_id}.json"] = (
            json.dumps(icon_model, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        icon_item_def = {
            "model": {
                "type": "minecraft:model",
                "model": f"{NAMESPACE}:item/icons16/{icon_id}",
            }
        }
        files_map[f"assets/{NAMESPACE}/items/icons16/{icon_id}.json"] = (
            json.dumps(icon_item_def, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        icons16_count += 1
        config_catalog_entries.append(
            {
                "asset_id": icon_id,
                "title": icon_id.replace("_", " ").title(),
                "asset_kind": "icon_16x16",
                "family": "icons16",
                "style_school": "vanilla_plus",
                "model_subdir": "item/icons16",
                "has_item_model": True,
                "variants": [],
                "item_variants": [],
            }
        )

    if v16_root is not None and v16_root.is_dir():
        for strip_path in sorted(v16_root.glob("*_strip.png")):
            mcmeta_path = v16_root / f"{strip_path.name}.mcmeta"
            icon_id = strip_path.name[: -len("_strip.png")]
            _add_icon16(icon_id, strip_path, mcmeta_path)
    if e16_root is not None and e16_root.is_dir():
        for sub_dir in sorted(p for p in e16_root.iterdir() if p.is_dir()):
            icon_id = sub_dir.name
            _add_icon16(icon_id, sub_dir / f"{icon_id}.png", sub_dir / f"{icon_id}.png.mcmeta")
        for mcmeta_path in sorted(e16_root.glob("*.png.mcmeta")):
            png_name = mcmeta_path.name[: -len(".mcmeta")]
            icon_id = png_name[: -len(".png")]
            _add_icon16(icon_id, e16_root / png_name, mcmeta_path)

    # 4b. Bundle all 6 v115_exotic_pixelfx 64x64 12-frame animated combat VFX strips (.png + .png.mcmeta + models)
    pfx_root: Optional[Path] = Path(pixelfx_dir) if pixelfx_dir is not None else None
    if pfx_root is None:
        sibling_pfx = src_root.parent / "training_history" / "v115_exotic_pixelfx"
        if sibling_pfx.is_dir():
            pfx_root = sibling_pfx
    pixelfx_vfx_count = 0
    seen_pixelfx: set[str] = set()

    def _add_pixelfx(vfx_id: str, png_path: Path, mcmeta_path: Path) -> None:
        nonlocal pixelfx_vfx_count
        if vfx_id in seen_pixelfx or not png_path.is_file() or not mcmeta_path.is_file():
            return
        seen_pixelfx.add(vfx_id)
        files_map[f"assets/{NAMESPACE}/textures/item/pixelfx/{vfx_id}.png"] = png_path.read_bytes()
        files_map[f"assets/{NAMESPACE}/textures/item/pixelfx/{vfx_id}.png.mcmeta"] = mcmeta_path.read_bytes()
        vfx_model = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"{NAMESPACE}:item/pixelfx/{vfx_id}"},
        }
        files_map[f"assets/{NAMESPACE}/models/item/pixelfx/{vfx_id}.json"] = (
            json.dumps(vfx_model, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        vfx_item_def = {
            "model": {
                "type": "minecraft:model",
                "model": f"{NAMESPACE}:item/pixelfx/{vfx_id}",
            }
        }
        files_map[f"assets/{NAMESPACE}/items/pixelfx/{vfx_id}.json"] = (
            json.dumps(vfx_item_def, separators=(",", ":"), ensure_ascii=True)
        ).encode("utf-8")
        pixelfx_vfx_count += 1
        config_catalog_entries.append(
            {
                "asset_id": vfx_id,
                "title": vfx_id.replace("_", " ").title(),
                "asset_kind": "sprite_2d",
                "family": "pixelfx_vfx",
                "style_school": "animated_relic_64x",
                "model_subdir": "item/pixelfx",
                "has_item_model": True,
                "variants": [],
                "item_variants": [],
            }
        )

    if pfx_root is not None and pfx_root.is_dir():
        for sub_dir in sorted(p for p in pfx_root.iterdir() if p.is_dir()):
            vfx_id = sub_dir.name
            _add_pixelfx(vfx_id, sub_dir / f"{vfx_id}.png", sub_dir / f"{vfx_id}.png.mcmeta")
        for mcmeta_path in sorted(pfx_root.glob("*.png.mcmeta")):
            png_name = mcmeta_path.name[: -len(".mcmeta")]
            vfx_id = png_name[: -len(".png")]
            _add_pixelfx(vfx_id, pfx_root / png_name, mcmeta_path)

    # 5. Generate 32 Oklch Chroma Elemental Skin Variants (4 skins x 8 flagship models) + matching item JSONs
    chroma_variant_count = 0
    if include_commercial_extras:
        for cid in CHROMA_FLAGSHIP_IDS:
            base_bb = commercial_bb_cache.get(cid)
            if base_bb is None:
                continue
            variants_map = comm.generate_chroma_variants(
                base_bb,
                variants=comm.DEFAULT_CHROMA_VARIANTS,
            )
            base_item = packaged_item_models.get(cid) if cid in CHROMA_ITEM_FLAGSHIP_IDS else None
            for vkey, vinfo in variants_map.items():
                vid = str(vinfo["model_id"])
                compact_vbb = _compact_bbmodel_for_pack(vinfo["bbmodel"], colors=256)
                files_map[f"blueprints/chroma_variants/{vid}.bbmodel"] = (
                    json.dumps(compact_vbb, separators=(",", ":"), ensure_ascii=True)
                ).encode("utf-8")
                if vinfo.get("diffuse_png_bytes"):
                    files_map[f"blueprints/chroma_variants/{vid}.png"] = _optimize_png_bytes_for_pack(
                        bytes(vinfo["diffuse_png_bytes"]), colors=256
                    )
                if vinfo.get("emissive_png_bytes"):
                    files_map[f"blueprints/chroma_variants/{vid}_e.png"] = _optimize_png_bytes_for_pack(
                        bytes(vinfo["emissive_png_bytes"]), colors=256
                    )
                chroma_variant_count += 1

                # Emit physically baked Chroma item textures, model JSONs, and 1.21.4+ client item JSONs
                if base_item is not None:
                    v_alb = _optimize_png_bytes_for_pack(
                        _recolor_png_bytes_chroma(base_item["diffuse_bytes"], comm, vkey, is_emissive=False),
                        colors=256,
                    )
                    files_map[f"assets/{NAMESPACE}/textures/item/{vid}.png"] = v_alb
                    if base_item.get("mcmeta_bytes"):
                        files_map[f"assets/{NAMESPACE}/textures/item/{vid}.png.mcmeta"] = bytes(
                            base_item["mcmeta_bytes"]
                        )
                    if base_item.get("emissive_bytes"):
                        v_em = _optimize_png_bytes_for_pack(
                            _recolor_png_bytes_chroma(base_item["emissive_bytes"], comm, vkey, is_emissive=True),
                            colors=256,
                        )
                        files_map[f"assets/{NAMESPACE}/textures/item/{vid}_e.png"] = v_em
                    v_mc = json.loads(json.dumps(base_item["mc_doc"]))
                    v_mc["textures"] = {
                        k: f"{NAMESPACE}:item/{vid}" for k in (v_mc.get("textures") or {"0": "", "particle": ""})
                    }
                    files_map[f"assets/{NAMESPACE}/models/item/{vid}.json"] = (
                        json.dumps(v_mc, separators=(",", ":"), ensure_ascii=True)
                    ).encode("utf-8")
                    v_item_def = {"model": {"type": "minecraft:model", "model": f"{NAMESPACE}:item/{vid}"}}
                    files_map[f"assets/{NAMESPACE}/items/{vid}.json"] = (
                        json.dumps(v_item_def, separators=(",", ":"), ensure_ascii=True)
                    ).encode("utf-8")

    # 6. Synthesize & bundle 36 custom procedural .ogg Foley sounds + assets/omnistudio/sounds.json
    custom_sound_count = 0
    if include_commercial_extras:
        sfx_pack = sfx.synthesize_sound_pack(namespace=NAMESPACE)
        for s_rel, s_bytes in sfx_pack["files"].items():
            files_map[s_rel] = s_bytes
        custom_sound_count = int(sfx_pack["count"])

    # 7. Compile all 11 core server plugin YAML configs + 40 multi-plugin ecosystem configs + README_INSTALL.txt
    yaml_config_count = 0
    ecosystem_config_count = 0
    if include_commercial_extras and config_catalog_entries:
        with tempfile.TemporaryDirectory() as cfg_tmp:
            cfg_res = comm.compile_commercial_plugin_configs(
                config_catalog_entries,
                cfg_tmp,
                include_enterprise_configs=True,
                config_prefix="server_configs",
                chroma_variant_count=chroma_variant_count,
                custom_sound_count=custom_sound_count,
                geckolib_rig_count=geckolib_count,
                namespace=NAMESPACE,
            )
            for yitem in cfg_res.get("yaml_files") or []:
                rel_cfg = str(yitem["rel_path"])
                raw_bytes = Path(yitem["abs_path"]).read_bytes()
                # Wire all 10 KillFX & Scene custom Foley sound events into omnistudio_skills.yml
                if rel_cfg == f"server_configs/MythicMobs/Skills/{NAMESPACE}_skills.yml":
                    skills_doc = yaml.safe_load(raw_bytes.decode("utf-8")) or {}
                    for spec_snd in sfx.SOUND_SPECS:
                        if spec_snd.category in ("kill_fx", "scenes"):
                            sk_key = "Omni_" + "".join(
                                part.capitalize() for part in spec_snd.sound_id.split("_")
                            ) + "_FX"
                            skills_doc[sk_key] = {
                                "Skills": [
                                    f"sound{{s={spec_snd.event_name};v={spec_snd.default_volume};p={spec_snd.default_pitch}}} @self",
                                ]
                            }
                    raw_bytes = (
                        yaml.safe_dump(skills_doc, sort_keys=False, allow_unicode=False)
                    ).encode("utf-8")
                else:
                    raw_bytes = _sanitize_server_runtime_text(raw_bytes.decode("utf-8")).encode("utf-8")
                files_map[rel_cfg] = raw_bytes
                yaml_config_count += 1
            readme_fp = Path(cfg_res["readme_path"])
            if readme_fp.is_file():
                clean_install_txt = _sanitize_server_runtime_text(readme_fp.read_text(encoding="utf-8"))
                files_map["README_INSTALL.txt"] = clean_install_txt.encode("ascii")

            eco_dir = Path(cfg_tmp) / "ecosystem"
            eco_res = eco.compile_full_ecosystem_bundle(
                out_dir=eco_dir,
                namespace=NAMESPACE,
            )
            for ef in eco_res.get("files") or []:
                rel_eco = f"server_configs/ecosystem/{ef['rel_path']}"
                files_map[rel_eco] = Path(ef["abs_path"]).read_bytes()
                ecosystem_config_count += 1

    # 8. Bundle Blockbench Desktop Plugin under tools/omni_studio_bb_plugin.js
    bb_plug: Optional[Path] = Path(bb_plugin_path) if bb_plugin_path is not None else None
    if bb_plug is None:
        for cand in (
            _SCRIPT_DIR / "blockbench_plugin" / "omni_studio_bb_plugin.js",
            src_root.parent / "blockbench_plugin" / "omni_studio_bb_plugin.js",
        ):
            if cand.is_file():
                bb_plug = cand
                break
    has_bb_plugin = False
    if bb_plug is not None and bb_plug.is_file():
        files_map["tools/omni_studio_bb_plugin.js"] = bb_plug.read_bytes()
        has_bb_plugin = True

    # 8b. Compute Exotic font wiring stats and emit unified ASCII README.md
    exotic_font_files = sorted(
        k for k in files_map if k.startswith("assets/exotic/font/") and k.endswith(".json")
    )
    exotic_tex_pngs = sorted(
        k for k in files_map if k.startswith("assets/exotic/textures/") and k.endswith(".png")
    )
    exotic_wired_refs: set[str] = set()
    for fkey in exotic_font_files:
        fdoc = json.loads(files_map[fkey].decode("utf-8"))
        for prov in fdoc.get("providers") or []:
            if not isinstance(prov, dict) or prov.get("type") != "bitmap":
                continue
            f_ref = str(prov.get("file") or "")
            if f_ref.startswith("exotic:"):
                expected_png = f"assets/exotic/textures/{f_ref[len('exotic:'):]}"
                if expected_png in files_map:
                    exotic_wired_refs.add(expected_png)
    exotic_orphan_pngs = sorted(set(exotic_tex_pngs) - exotic_wired_refs)
    exotic_font_coverage_pct = (
        round(100.0 * len(exotic_wired_refs) / len(exotic_tex_pngs), 2)
        if exotic_tex_pngs
        else 100.0
    )

    files_map["README.md"] = _build_pack_readme_md(
        studio_bbmodels=studio_bb_count,
        ui_pack_count=ui_pack_count,
        voxel_3dpixel_models=voxel3d_count,
        sprites32_count=sprites32_count,
        icons16_count=icons16_count,
        pixelfx_vfx_count=pixelfx_vfx_count,
        total_products=len(config_catalog_entries),
        chroma_variants=chroma_variant_count,
        geckolib_rigs=geckolib_count,
        custom_sounds=custom_sound_count,
        yaml_config_count=yaml_config_count,
        ecosystem_config_count=ecosystem_config_count,
        exotic_font_files=exotic_font_files,
        exotic_wired_texture_count=len(exotic_wired_refs),
        exotic_texture_count=len(exotic_tex_pngs),
        exotic_orphan_texture_count=len(exotic_orphan_pngs),
        has_bb_plugin=has_bb_plugin,
    ).encode("ascii")

    # 8c. Enforce Minecraft 256px FontTexture bitmap glyph cell compliance across all font JSONs
    for fkey in sorted(k for k in files_map if k.startswith("assets/") and "/font/" in k and k.endswith(".json")):
        try:
            fdoc = json.loads(files_map[fkey].decode("utf-8"))
        except Exception:
            continue
        for prov in fdoc.get("providers") or []:
            if not isinstance(prov, dict) or prov.get("type") != "bitmap":
                continue
            f_ref = str(prov.get("file") or "")
            ns, fpath = f_ref.split(":", 1) if ":" in f_ref else ("minecraft", f_ref)
            if ns == "minecraft":
                continue
            expected_png = f"assets/{ns}/textures/{fpath}"
            if expected_png not in files_map:
                continue
            chars = prov.get("chars") or []
            if not chars or not isinstance(chars[0], str) or not chars[0]:
                continue
            grid_h = len(chars)
            grid_w = len(chars[0])
            files_map[expected_png] = _clamp_bitmap_font_png_bytes(
                files_map[expected_png],
                grid_w=grid_w,
                grid_h=grid_h,
                max_cell_px=256,
            )

    # Compact all JSON/mcmeta payloads and losslessly optimize all PNG textures inside the ZIP
    for fkey in list(files_map.keys()):
        if fkey.endswith(".png"):
            if fkey.startswith(f"assets/{NAMESPACE}/textures/item/") and "/pixelfx/" not in fkey:
                files_map[fkey] = _optimize_png_bytes_for_pack(files_map[fkey], colors=256)
            else:
                files_map[fkey] = _lossless_optimize_png_bytes(files_map[fkey])
        elif fkey.endswith((".json", ".mcmeta")):
            try:
                parsed = json.loads(files_map[fkey].decode("utf-8"))
                if fkey.startswith(f"assets/{NAMESPACE}/models/"):
                    parsed = _round_compact_floats(parsed, 3)
                files_map[fkey] = json.dumps(parsed, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
            except Exception:
                pass

    pack_info = pp._write_deterministic_zip(files_map, zip_path, compresslevel=9)
    val = pp.validate_resource_pack(zip_path)
    return {
        "ok": val.ok,
        "zip_path": str(zip_path),
        "file_count": len(files_map),
        "studio_bbmodels": studio_bb_count,
        "ui_pack_count": ui_pack_count,
        "geckolib_rigs": geckolib_count,
        "voxel_3dpixel_models": voxel3d_count,
        "sprites32_count": sprites32_count,
        "icons16_count": icons16_count,
        "pixelfx_vfx_count": pixelfx_vfx_count,
        "total_products": len(config_catalog_entries),
        "chroma_variants": chroma_variant_count,
        "custom_sounds": custom_sound_count,
        "yaml_config_count": yaml_config_count,
        "ecosystem_config_count": ecosystem_config_count,
        "exotic_font_files": len(exotic_font_files),
        "exotic_texture_count": len(exotic_tex_pngs),
        "exotic_wired_texture_count": len(exotic_wired_refs),
        "exotic_orphan_texture_count": len(exotic_orphan_pngs),
        "exotic_font_coverage_pct": exotic_font_coverage_pct,
        "has_bb_plugin": has_bb_plugin,
        "pack_info": pack_info,
        "validation": val.to_dict(),
    }


def _grade_from_score(score: float) -> str:
    if score >= 90.0:
        return "S"
    if score >= 82.0:
        return "A"
    if score >= 74.0:
        return "B"
    if score >= 65.0:
        return "C"
    if score >= 50.0:
        return "D"
    return "F"


def refresh_studio_catalog_and_manifest(
    studio_root: Path | str,
    pack_report: Optional[Mapping[str, Any]] = None,
    schema_version: str = "11.5",
    wave_tag: str = "v11.0_exotic_studio_83",
    render_size: int = 192,
    anim_frames: int = 24,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Audit all 83 on-disk studio assets live without mutating any .bbmodel/.png/.gif files,
    and write refreshed studio_catalog.json and studio_manifest.json.
    """
    t0 = time.perf_counter()
    root = Path(studio_root)
    omj = _lazy_model_judge()
    oac = _lazy_anim_craft()

    existing_man_path = root / "studio_manifest.json"
    existing_man: Dict[str, Any] = {}
    if existing_man_path.is_file():
        try:
            existing_man = json.loads(existing_man_path.read_text(encoding="utf-8"))
        except Exception:
            existing_man = {}

    if pack_report is None:
        pack_report = existing_man.get("all_in_one_pack") or {}
    pack_report_dict = dict(pack_report)

    catalog_assets: List[Dict[str, Any]] = []
    manifest_assets: Dict[str, Dict[str, Any]] = {}
    family_counts: Dict[str, int] = {}

    judge_scores_all: List[float] = []
    human_scores_all: List[float] = []
    v72_scores_all: List[float] = []
    v80_scores_all: List[float] = []
    clean_skin_scores_3d: List[float] = []
    v96_clean_skin_scores: List[float] = []
    v96_v80_scores: List[float] = []
    r8_scores_3d: List[float] = []
    floating_ratios_3d: List[float] = []
    welded_ratios_3d: List[float] = []
    joint_gaps_3d: List[float] = []

    total_zfights = 0
    total_jams = 0
    total_wipes = 0
    gif_count = 0
    gif_total_bytes = 0
    ui_pack_scores: List[float] = []

    for asset_id, spec in CATALOG.items():
        adir = root / spec.family / asset_id
        rel_dir = f"{spec.family}/{asset_id}"
        family_counts[spec.family] = family_counts.get(spec.family, 0) + 1
        style_school = ASSET_STYLE_SCHOOL_MAP.get(asset_id, "cinematic_boss")

        if spec.is_ui_pack:
            ui_audit = omj.judge_ui_pack(adir)
            u_score = round(float(ui_audit["total_score"]), 2)
            u_grade = str(ui_audit["grade"])
            preview_p = adir / f"{asset_id}_preview.png"
            preview_rel = f"{rel_dir}/{asset_id}_preview.png"
            ui_wave = "v11.0_exotic" if asset_id in EXOTIC_V110_UI_IDS else wave_tag

            cat_entry: Dict[str, Any] = {
                "asset_id": asset_id,
                "family": spec.family,
                "title": spec.title,
                "action_label": spec.action_label,
                "has_bbmodel": False,
                "has_mc_json": False,
                "is_multi_stage": False,
                "is_ui_pack": True,
                "style_school": style_school,
                "rel_dir": rel_dir,
                "preview_png_rel": preview_rel,
                "judge_score": u_score,
                "judge_grade": u_grade,
                "human_calibrated_score": u_score,
                "human_grade": u_grade,
                "human_calibrated_v72_score": u_score,
                "human_v72_grade": u_grade,
                "human_calibrated_v80_score": u_score,
                "human_v80_grade": u_grade,
                "images_audited": int(ui_audit["images_audited"]),
                "ui_sub_scores": dict(ui_audit["sub_scores"]),
                "prescription_codes": [str(rx.get("code") or "") for rx in (ui_audit.get("prescriptions") or [])],
                "wave_tag": ui_wave,
                "has_macro_contact": False,
            }
            man_entry: Dict[str, Any] = {
                "asset_id": asset_id,
                "family": spec.family,
                "title": spec.title,
                "action_label": spec.action_label,
                "asset_dir": str(adir),
                "ok": True,
                "is_ui_pack": True,
                "preview_png": str(preview_p),
                "judge_score": u_score,
                "judge_grade": u_grade,
                "human_calibrated_score": u_score,
                "human_grade": u_grade,
                "human_calibrated_v72_score": u_score,
                "human_v72_grade": u_grade,
                "human_calibrated_v80_score": u_score,
                "human_v80_grade": u_grade,
                "images_audited": int(ui_audit["images_audited"]),
                "wave_tag": ui_wave,
            }
            catalog_assets.append(cat_entry)
            manifest_assets[asset_id] = man_entry
            judge_scores_all.append(u_score)
            human_scores_all.append(u_score)
            v72_scores_all.append(u_score)
            v80_scores_all.append(u_score)
            ui_pack_scores.append(u_score)
            continue

        bb_path = adir / f"{asset_id}.bbmodel"
        bb_doc = json.loads(bb_path.read_text(encoding="utf-8"))
        obb = _normalize_audit(omni_corpus.audit_obb_geometry(bb_doc, model_format="bbmodel"))
        jrep = omj.judge_bbmodel(bb_doc, render_size=render_size, anim_frames=anim_frames)
        r8 = oac.audit_motion_and_texel_craft(bb_doc)
        v80_audit = jrep["v80_clean_skin_audit"]

        j_score = round(float(jrep["score"]), 2)
        j_grade = str(jrep["grade"])
        h_score = round(float(jrep["human_calibrated_score"]), 2)
        h_grade = _grade_from_score(h_score)
        v72_score = round(float(jrep["human_calibrated_v72_score"]), 2)
        v72_grade = _grade_from_score(v72_score)
        v80_score = round(float(jrep["human_calibrated_v80_score"]), 2)
        v80_grade = _grade_from_score(v80_score)

        cs_score = round(float(v80_audit["clean_skin_score"]), 2)
        jams = int(v80_audit["exterior_cube_jam_pairs"])
        zfight = int(obb["coplanar_zfight_pairs"])
        wipes = int(v80_audit.get("opaque_vfx_plane_wipe_count", 0))
        skin_adj_dl = round(float(v80_audit["skin_adj_dl"]), 4)
        face_uv_min = v80_audit.get("face_uv_px_min")
        v71_audit = jrep.get("v71_watertight_kinematics") or {}
        v72_audit = jrep.get("v72_critic_calibrated_audit") or {}
        r8_score = round(float(v72_audit.get("r8_craft_score", r8["craft_score"])), 2)
        welded_ratio = round(float(v71_audit.get("welded_cube_ratio", 1.0)), 4)
        floating_ratio = round(float(v71_audit.get("floating_cube_ratio", 0.0)), 4)
        joint_gap = round(float(v71_audit.get("dynamic_joint_gap_max", 0.0)), 4)

        total_zfights += zfight
        total_jams += jams
        total_wipes += wipes

        for g_suf in ("_turntable.gif", "_action.gif"):
            gp = adir / f"{asset_id}{g_suf}"
            if gp.is_file():
                gif_count += 1
                gif_total_bytes += gp.stat().st_size

        macro_p = adir / f"{asset_id}_macro_contact.png"
        has_macro = macro_p.is_file() and macro_p.stat().st_size > 256
        if asset_id in CLEAN_SKIN_V96_IDS:
            asset_wave = "v9.6_clean_skin"
        elif asset_id in EXOTIC_V110_3D_IDS:
            asset_wave = "v11.0_exotic"
        else:
            asset_wave = wave_tag

        cat_entry = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "has_bbmodel": True,
            "has_mc_json": bool(spec.has_mc_json),
            "is_multi_stage": bool(spec.is_multi_stage),
            "is_ui_pack": False,
            "style_school": style_school,
            "rel_dir": rel_dir,
            "bbmodel_rel": f"{rel_dir}/{asset_id}.bbmodel",
            "turntable_gif_rel": f"{rel_dir}/{asset_id}_turntable.gif",
            "action_gif_rel": f"{rel_dir}/{asset_id}_action.gif",
            "contact_png_rel": f"{rel_dir}/{asset_id}_contact.png",
            "obb_overlaps": int(obb["interpenetrating_pairs"]),
            "obb_zfights": zfight,
            "coplanar_zfight_pairs": zfight,
            "z_fight_pairs": zfight,
            "judge_score": j_score,
            "judge_grade": j_grade,
            "judge_archetype": str(jrep["archetype"]),
            "prescription_codes": [str(rx.get("code") or "") for rx in (jrep.get("prescriptions") or [])],
            "human_calibrated_score": h_score,
            "human_grade": h_grade,
            "human_calibrated_v72_score": v72_score,
            "human_v72_grade": v72_grade,
            "human_calibrated_v80_score": v80_score,
            "human_v80_grade": v80_grade,
            "r8_craft_score": r8_score,
            "welded_cube_ratio": welded_ratio,
            "floating_cube_ratio": floating_ratio,
            "dynamic_joint_gap_max": joint_gap,
            "clean_skin_score": cs_score,
            "exterior_cube_jam_pairs": jams,
            "opaque_vfx_plane_wipe_count": wipes,
            "skin_adj_dl": skin_adj_dl,
            "face_uv_px_min": face_uv_min,
            "wave_tag": asset_wave,
            "has_macro_contact": has_macro,
        }
        if has_macro:
            cat_entry["macro_contact_png_rel"] = f"{rel_dir}/{asset_id}_macro_contact.png"

        man_entry = {
            "asset_id": asset_id,
            "family": spec.family,
            "title": spec.title,
            "action_label": spec.action_label,
            "asset_dir": str(adir),
            "ok": True,
            "bbmodel_path": str(bb_path),
            "obb_audit": {
                "interpenetrating_pairs": int(obb["interpenetrating_pairs"]),
                "coplanar_zfight_pairs": zfight,
            },
            "judge_score": j_score,
            "judge_grade": j_grade,
            "human_calibrated_score": h_score,
            "human_grade": h_grade,
            "human_calibrated_v72_score": v72_score,
            "human_v72_grade": v72_grade,
            "human_calibrated_v80_score": v80_score,
            "human_v80_grade": v80_grade,
            "clean_skin_score": cs_score,
            "exterior_cube_jam_pairs": jams,
            "opaque_vfx_plane_wipe_count": wipes,
            "skin_adj_dl": skin_adj_dl,
            "face_uv_px_min": face_uv_min,
            "wave_tag": asset_wave,
            "has_macro_contact": has_macro,
            "r8_craft_score": r8_score,
            "welded_cube_ratio": welded_ratio,
            "floating_cube_ratio": floating_ratio,
            "dynamic_joint_gap_max": joint_gap,
            "coplanar_zfight_pairs": zfight,
        }
        catalog_assets.append(cat_entry)
        manifest_assets[asset_id] = man_entry

        judge_scores_all.append(j_score)
        human_scores_all.append(h_score)
        v72_scores_all.append(v72_score)
        v80_scores_all.append(v80_score)
        clean_skin_scores_3d.append(cs_score)
        if asset_id in CLEAN_SKIN_V96_IDS:
            v96_clean_skin_scores.append(cs_score)
            v96_v80_scores.append(v80_score)
        r8_scores_3d.append(r8_score)
        floating_ratios_3d.append(floating_ratio)
        welded_ratios_3d.append(welded_ratio)
        joint_gaps_3d.append(joint_gap)

    total_assets = len(catalog_assets)
    total_3d_models = sum(1 for a in catalog_assets if a["has_bbmodel"])
    total_ui_packs = sum(1 for a in catalog_assets if a["is_ui_pack"])
    grade_s_count = sum(1 for a in catalog_assets if a["judge_grade"] == "S")
    v80_grade_s_count = sum(1 for a in catalog_assets if a["human_v80_grade"] == "S")
    ui_grade_s_count = sum(1 for a in catalog_assets if a["is_ui_pack"] and a["judge_grade"] == "S")
    elapsed_sec = round(time.perf_counter() - t0, 2)

    agg_common: Dict[str, Any] = {
        "schema_version": schema_version,
        "wave_tag": wave_tag,
        "namespace": NAMESPACE,
        "total_assets": total_assets,
        "total_3d_models": total_3d_models,
        "total_ui_packs": total_ui_packs,
        "clean_skin_v96_count": len(v96_clean_skin_scores),
        "family_counts": family_counts,
        "total_overlaps": total_jams,
        "total_z_fights": total_zfights,
        "total_exterior_cube_jams": total_jams,
        "total_opaque_vfx_plane_wipes": total_wipes,
        "grade_s_count": grade_s_count,
        "human_v80_grade_s_count": v80_grade_s_count,
        "ui_packs_grade_s_count": ui_grade_s_count,
        "mean_judge_score": round(sum(judge_scores_all) / len(judge_scores_all), 2),
        "min_judge_score": round(min(judge_scores_all), 2),
        "max_judge_score": round(max(judge_scores_all), 2),
        "mean_ui_pack_score": round(sum(ui_pack_scores) / len(ui_pack_scores), 2) if ui_pack_scores else 0.0,
        "mean_human_calibrated_score": round(sum(human_scores_all) / len(human_scores_all), 2),
        "min_human_calibrated_score": round(min(human_scores_all), 2),
        "max_human_calibrated_score": round(max(human_scores_all), 2),
        "mean_human_calibrated_v72_score": round(sum(v72_scores_all) / len(v72_scores_all), 2),
        "min_human_calibrated_v72_score": round(min(v72_scores_all), 2),
        "max_human_calibrated_v72_score": round(max(v72_scores_all), 2),
        "mean_human_calibrated_v80_score": round(sum(v80_scores_all) / len(v80_scores_all), 2),
        "min_human_calibrated_v80_score": round(min(v80_scores_all), 2),
        "max_human_calibrated_v80_score": round(max(v80_scores_all), 2),
        "mean_clean_skin_score": round(sum(clean_skin_scores_3d) / len(clean_skin_scores_3d), 2),
        "min_clean_skin_score": round(min(clean_skin_scores_3d), 2),
        "clean_skin_v96_mean_score": round(sum(v96_clean_skin_scores) / len(v96_clean_skin_scores), 2),
        "clean_skin_v96_mean_v80_score": round(sum(v96_v80_scores) / len(v96_v80_scores), 2),
        "mean_r8_craft_score": round(sum(r8_scores_3d) / len(r8_scores_3d), 2),
        "min_r8_craft_score": round(min(r8_scores_3d), 2),
        "mean_floating_cube_ratio": round(sum(floating_ratios_3d) / len(floating_ratios_3d), 4),
        "mean_welded_cube_ratio": round(sum(welded_ratios_3d) / len(welded_ratios_3d), 4),
        "max_dynamic_joint_gap_max": round(max(joint_gaps_3d), 4),
    }

    catalog_doc: Dict[str, Any] = {
        **agg_common,
        "all_in_one_pack": pack_report_dict,
        "assets": catalog_assets,
    }
    manifest_doc: Dict[str, Any] = {
        **agg_common,
        "gif_count": gif_count,
        "gif_total_bytes": gif_total_bytes,
        "elapsed_seconds": elapsed_sec,
        "all_in_one_pack": pack_report_dict,
        "assets": manifest_assets,
    }

    (root / "studio_catalog.json").write_text(
        json.dumps(catalog_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (root / "studio_manifest.json").write_text(
        json.dumps(manifest_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return catalog_doc, manifest_doc


def generate_all_studio_showcase(
    out_dir: Path | str,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    watertight_remake: bool = False,
    remake_mode: str = "full_refactor",
    v10_clean_skin: bool = True,
) -> Dict[str, Any]:
    """Generate, OBB-audit, render, and package all 83 flagship assets across all 7 families."""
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
            watertight_remake=watertight_remake,
            remake_mode=remake_mode,
            v10_clean_skin=v10_clean_skin,
        )
        results[asset_id] = res
        family_counts[spec.family] = family_counts.get(spec.family, 0) + 1

        if "obb_audit" in res:
            if v10_clean_skin or watertight_remake:
                cs_a = res.get("clean_skin_audit") or {}
                total_overlaps += int(cs_a.get("exterior_cube_jam_pairs", 0))
            elif (
                asset_id not in NEXTGEN_V74_IDS
                and asset_id not in FEATHERED_V77_IDS
                and asset_id not in CENTENNIAL_V79_IDS
                and asset_id not in CLEAN_SKIN_V96_IDS
                and asset_id not in EXOTIC_V110_3D_IDS
                and spec.family not in ("kill_effects", "scenes_dioramas")
            ):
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
        "schema_version": "11.0",
        "wave_tag": "v11.0_exotic_studio_83",
        "namespace": NAMESPACE,
        "total_assets": len(results),
        "family_counts": family_counts,
        "total_3d_models": sum(1 for s in CATALOG.values() if s.has_bbmodel),
        "total_ui_packs": sum(1 for s in CATALOG.values() if s.is_ui_pack),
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


build_all_studio_assets = generate_all_studio_showcase


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_blockbench_studio",
        description="OmniSMP 5-Family Blockbench (.bbmodel), MC 3D (.json), and UI/HUD/Font Studio.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List all 40 flagship studio assets across 5 families.")
    p_list.add_argument("--family", default=None, help="Optional family filter.")

    p_gen = sub.add_parser("generate", help="Generate and audit a single asset by ID.")
    p_gen.add_argument("asset_id", help="Asset ID from catalog.")
    p_gen.add_argument("--out", required=True, help="Output directory.")
    p_gen.add_argument("--no-gifs", action="store_true", help="Skip GIF rendering.")
    p_gen.add_argument("--gif-size", type=int, default=480, help="Square GIF resolution in pixels.")
    p_gen.add_argument("--gif-frames", type=int, default=36, help="Frames per GIF.")

    p_all = sub.add_parser("generate-all", help="Generate, audit, render, and package all 40 assets.")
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

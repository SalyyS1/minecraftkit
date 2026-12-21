#!/usr/bin/env python3
"""7-axis 3D Blockbench/Minecraft model judge, corpus archetype prior extractor, and 2D sprite animation judge.

Evaluates 3D .bbmodel and Minecraft 3D .json assets across seven calibrated axes:
  1. albedo_material_fidelity (0..20)
  2. silhouette_and_proportions (0..20)
  3. articulation_and_rest_pose (0..15)
  4. animation_fluidity_and_physics (0..20)
  5. geometry_cleanliness (0..10)
  6. uv_bleed_and_pixel_craft (0..10)
  7. vfx_and_detail_craft (0..5)

Reuses omni_bb_renderer for multi-view rendering and keyframe evaluation, and
omni_corpus for exact 15-axis SAT OBB geometry auditing and Oklab colorimetry.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union
import zipfile

import numpy as np
from PIL import Image

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_anim_craft as oac
import omni_bb_renderer as obr
import omni_corpus as oc
import omni_skin_shader as oss


SCHEMA_VERSION = "6.3"
JUDGE_VERSION = "7.1"
JUDGE_V72_VERSION = "7.2"
JUDGE_V80_VERSION = "8.0"
JUDGE_V12_VERSION = "12.0"
JUDGE_V14_VERSION = "14.0"

STYLE_SCHOOL_DIAGNOSTIC_SPECS: Dict[str, Dict[str, Any]] = {
    "cinematic_boss": {
        "min_rotated_cubes_pct": 25.0,
        "min_dL": 0.34,
        "min_cubes": 30,
        "max_L_p50": 0.74,
    },
    "colossus_boss": {
        "min_rotated_cubes_pct": 25.0,
        "min_dL": 0.34,
        "min_cubes": 30,
        "max_L_p50": 0.74,
    },
    "vanilla_plus": {
        "max_rotated_cubes_pct": 55.0,
        "max_unique_colors": 128,
        "min_temp_shift_b": -0.015,
        "min_L_p50": 0.30,
    },
    "vanilla_jappa": {
        "max_rotated_cubes_pct": 55.0,
        "max_unique_colors": 128,
        "min_temp_shift_b": -0.015,
        "min_L_p50": 0.30,
    },
    "ornate_fantasy": {
        "min_rotated_cubes_pct": 22.0,
        "min_dL": 0.32,
        "min_cubes": 24,
    },
    "chibi_plush": {
        "min_L_p50": 0.44,
        "min_aspect_wh": 0.55,
        "max_aspect_wh": 1.65,
        "max_unique_colors": 220,
    },
    "chibi_kawaii": {
        "min_L_p50": 0.44,
        "min_aspect_wh": 0.55,
        "max_aspect_wh": 1.65,
        "max_unique_colors": 220,
    },
    "anime_figurine": {
        "min_rotated_cubes_pct": 25.0,
        "min_dL": 0.32,
        "min_cubes": 28,
    },
    "anime_cel": {
        "min_rotated_cubes_pct": 25.0,
        "min_dL": 0.32,
        "min_cubes": 28,
    },
    "sylph_spirit": {
        "min_L_p50": 0.50,
        "min_rotated_cubes_pct": 22.0,
        "min_dL": 0.28,
    },
    "voxel_bevel_3d": {
        "min_cubes": 24,
        "min_dL": 0.30,
    },
}

DEFAULT_CATALOG_PATH = Path(
    "/root/omnisamp/rnd_lab/training_corpus/analysis_full/models_catalog.json"
)
DEFAULT_CORPUS_EXTRACTED_DIR = Path(
    "/root/omnisamp/rnd_lab/training_corpus/extracted"
)
DEFAULT_PRIORS_PATH = Path(
    "/root/omnisamp/rnd_lab/training_corpus/analysis_full/corpus_archetype_priors.json"
)
DEFAULT_SPRITE_PRIORS_PATH = Path(
    "/root/omnisamp/rnd_lab/training_corpus/analysis_full/corpus_priors.json"
)

ARCHETYPES: Tuple[str, ...] = (
    "kitsune_fox",
    "dragon",
    "biped_boss",
    "quadruped_mount",
    "wings",
    "wraith",
    "aquatic_fish",
    "furniture_chest",
    "weapon_3d",
    "crop_plant",
    "wearable_prop",
)

ORGANIC_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "quadruped_mount",
        "wings",
        "wraith",
        "aquatic_fish",
        "crop_plant",
    }
)

CREATURE_PELVIS_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "biped_boss",
        "quadruped_mount",
        "wraith",
        "aquatic_fish",
    }
)

SEMI_ORGANIC_ARCHETYPES: frozenset[str] = frozenset({"biped_boss", "wearable_prop"})

GROUNDED_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "biped_boss",
        "quadruped_mount",
        "furniture_chest",
        "crop_plant",
    }
)

ARTICULATED_CREATURE_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "biped_boss",
        "quadruped_mount",
        "wings",
        "wraith",
        "aquatic_fish",
    }
)

FANTASY_EMISSIVE_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "biped_boss",
        "wings",
        "wraith",
        "aquatic_fish",
        "weapon_3d",
    }
)

ARCHETYPE_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "kitsune_fox",
        ("kitsune", "ninetail", "nine_tail", "fox", "okami", "amaterasu", "fennec"),
    ),
    (
        "wings",
        (
            "wing",
            "wings",
            "seraph",
            "valkyrie",
            "elytra",
            "angel_wing",
            "demon_wing",
            "eagle",
            "hawk",
            "falcon",
            "raptor",
            "bird",
            "owl",
            "phoenix",
        ),
    ),
    (
        "weapon_3d",
        (
            "greatsword",
            "battleaxe",
            "pickaxe",
            "scythe",
            "sword",
            "katana",
            "dagger",
            "axe",
            "hammer",
            "warhammer",
            "spear",
            "halberd",
            "glaive",
            "staff",
            "wand",
            "bow",
            "crossbow",
            "shield",
            "trident",
            "blade",
            "mace",
            "lance",
        ),
    ),
    (
        "furniture_chest",
        (
            "chest",
            "mimic",
            "throne",
            "table",
            "chair",
            "desk",
            "bench",
            "sofa",
            "bookshelf",
            "cabinet",
            "wardrobe",
            "bed",
            "crate",
            "coffer",
            "altar",
            "shrine",
            "barrel",
        ),
    ),
    (
        "wearable_prop",
        (
            "backpack",
            "hat",
            "crown",
            "tiara",
            "cape",
            "cloak",
            "scarf",
            "mask",
            "helmet",
            "glasses",
            "goggles",
            "hood",
            "quiver",
            "plush",
            "cosmetic",
            "halo",
            "horns",
        ),
    ),
    (
        "crop_plant",
        (
            "crop",
            "berry",
            "plant",
            "flower",
            "bush",
            "sapling",
            "wheat",
            "corn",
            "pumpkin",
            "melon",
            "herb",
            "mushroom",
            "vine",
            "sprout",
            "blossom",
        ),
    ),
    (
        "dragon",
        ("dragon", "wyvern", "drake", "wyrm", "hydra", "serpent_boss"),
    ),
    (
        "wraith",
        ("wraith", "reaper", "ghost", "phantom", "specter", "spectre", "lich", "banshee"),
    ),
    (
        "aquatic_fish",
        (
            "lanternfish",
            "fish",
            "shark",
            "whale",
            "dolphin",
            "eel",
            "koi",
            "salmon",
            "angler",
            "octopus",
            "squid",
            "jellyfish",
            "seahorse",
            "crab",
            "turtle",
        ),
    ),
    (
        "quadruped_mount",
        (
            "stag",
            "deer",
            "horse",
            "steed",
            "mount",
            "wolf",
            "lion",
            "tiger",
            "bear",
            "boar",
            "panther",
            "unicorn",
            "griffin",
            "gryphon",
            "elk",
            "ram",
            "hound",
        ),
    ),
    (
        "biped_boss",
        (
            "sovereign",
            "colossus",
            "boss",
            "knight",
            "golem",
            "titan",
            "overlord",
            "king",
            "general",
            "demon",
            "minotaur",
            "warrior",
            "guardian",
            "sentinel",
            "paladin",
            "warden",
        ),
    ),
)

_VFX_EXCLUDE_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "ef_",
    "effect",
    "slash",
    "beam",
    "projectile",
    "shockwave",
    "particle",
    "hitbox",
    "explosion",
    "ring_",
    "aura_",
)

_WHITE_PALETTE_TOKENS: Tuple[str, ...] = (
    "snow_white",
    "white_fur",
    "feather_white",
    "kitsune",
    "seraph",
    "valkyrie",
    "angel",
    "ivory",
    "alabaster",
    "snow",
    "white",
    "celestial_wing",
    "cloud_wing",
    "arctic",
)

_DARK_PALETTE_TOKENS: Tuple[str, ...] = (
    "obsidian",
    "void",
    "abyssal",
    "shadow",
    "reaper",
    "wraith",
    "death",
    "dark",
    "necrom",
    "night",
    "nether",
    "umbral",
)

_WARM_VIVID_TOKENS: Tuple[str, ...] = (
    "infernal",
    "solaris",
    "solar",
    "golden",
    "ember",
    "flame",
    "crimson",
    "lava",
    "magma",
    "phoenix",
    "ruby",
    "sun",
)

_CHAIN_BONE_TOKENS: Tuple[str, ...] = (
    "tail",
    "wing",
    "leg",
    "arm",
    "neck",
    "spine",
    "fin",
    "cape",
    "cloak",
    "tentacle",
    "horn",
    "antler",
    "ear",
    "jaw",
    "ribbon",
    "scarf",
    "hair",
    "feather",
)

_PELVIS_BONE_TOKENS: Tuple[str, ...] = (
    "body",
    "torso",
    "pelvis",
    "hips",
    "hip",
    "chest",
    "waist",
    "core",
    "root",
    "base",
    "main",
    "hull",
)

_VFX_BONE_TOKENS: Tuple[str, ...] = (
    "vfx",
    "ef_",
    "fx_",
    "aura",
    "orbit",
    "slash",
    "flame",
    "fire",
    "beam",
    "glow",
    "spark",
    "particle",
    "ring",
    "halo",
    "rune",
    "magic",
    "breath",
    "energy",
    "wisp",
    "orb",
)

_VFX_LEAK_BONE_TOKENS: Tuple[str, ...] = (
    "vfx",
    "ef_",
    "fx_",
    "slash",
    "beam",
    "breath",
    "ring",
    "aura",
    "orb",
    "wisp",
    "flame",
    "fire",
    "shockwave",
    "projectile",
    "spark",
    "particle",
)

_THIN_PLANE_ARCHETYPES: frozenset[str] = frozenset(
    {"wings", "dragon", "kitsune_fox", "wraith", "weapon_3d"}
)

_THIN_PLANE_HINT_TOKENS: Tuple[str, ...] = (
    "phoenix",
    "serpent",
    "seraph",
    "valkyrie",
    "eagle",
    "raptor",
    "bird",
    "pegasus",
    "griffin",
    "katana",
    "scythe",
    "feather",
    "wing",
    "sakura",
    "blossom",
    "petal",
)

_INFLATE_TRIM_ARCHETYPES: frozenset[str] = frozenset(
    {"biped_boss", "quadruped_mount"}
)

_INFLATE_TRIM_HINT_TOKENS: Tuple[str, ...] = (
    "samurai",
    "shogun",
    "knight",
    "paladin",
    "armor",
    "armored",
    "sovereign",
    "general",
)

_FACE_CRAFT_ARCHETYPES: frozenset[str] = frozenset(
    {"kitsune_fox", "dragon", "biped_boss", "quadruped_mount", "wraith"}
)

_PROP_SECONDARY_TOKENS: Tuple[str, ...] = (
    "plush",
    "plushie",
    "mask",
    "crown",
    "hat",
    "halo",
    "backpack",
    "totem",
    "cosmetic",
)

_SEMANTIC_MOTIF_RULES: Tuple[Dict[str, Any], ...] = (
    {
        "motif": "samurai",
        "triggers": ("samurai", "shogun", "ronin", "kiem_khach"),
        "required_any": (
            "kabuto",
            "maedate",
            "menpo",
            "katana",
            "sode",
            "kusazuri",
            "haori",
            "tasset",
            "wakizashi",
            "nodachi",
            "tanto",
        ),
        "min_matches": 2,
        "fix": "Sculpt genuine Samurai anatomy: kabuto helmet, crescent maedate crest, menpo mask, sode/kusazuri armor plates, and a curved katana.",
    },
    {
        "motif": "sakura",
        "triggers": ("sakura", "hoa_anh_dao", "cherry_blossom"),
        "required_any": ("sakura", "blossom", "petal", "flower", "branch", "floral"),
        "min_matches": 1,
        "fix": "Sculpt branching wooden antlers with sakura blossom/petal clusters rather than recoloring crystal antlers pink.",
    },
    {
        "motif": "phoenix",
        "triggers": ("phoenix", "phuong_hoang"),
        "required_any": ("crest", "tail_ribbon", "plume", "feather", "beak", "wing"),
        "min_matches": 2,
        "fix": "Sculpt avian phoenix head crest, beak, layered feather wings, and flowing tail ribbons.",
    },
    {
        "motif": "serpent_dragon",
        "triggers": ("serpent_dragon", "eastern_dragon", "wyrm", "rong_phuong_dong"),
        "required_any": ("spine", "whisker", "mane", "coil", "serpent", "fang"),
        "min_matches": 2,
        "fix": "Sculpt elongated sinuous spine segments, flowing whiskers, dorsal mane, and fangs.",
    },
    {
        "motif": "arachnid",
        "triggers": ("arachnid", "spider", "nhen"),
        "required_any": ("abdomen", "thorax", "fang", "mandible", "chelicera", "pedipalp"),
        "min_matches": 1,
        "min_leg_bones": 6,
        "fix": "Sculpt an arachnid abdomen/thorax with 8 articulated leg chains and fangs.",
    },
)

_MULTIVIEW_CAMERAS: Tuple[Tuple[str, float, float], ...] = (
    ("front", 0.0, 0.0),
    ("side", 90.0, 0.0),
    ("top", 0.0, 85.0),
    ("iso", 38.0, 18.0),
)

FALLBACK_ARCHETYPE_PRIORS: Dict[str, Dict[str, Any]] = {
    "kitsune_fox": {
        "cube_count": {"p25": 42.0, "p50": 82.0, "p75": 150.0},
        "bone_count": {"p25": 16.0, "p50": 28.0, "p75": 42.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.5, "p75": 6.0},
        "rotated_cube_ratio": {"p25": 0.25, "p50": 0.48, "p75": 0.68},
        "rotated_bone_ratio": {"p25": 0.05, "p50": 0.18, "p75": 0.35},
        "animation_count": {"p25": 4.0, "p50": 8.0, "p75": 16.0},
        "animated_bone_ratio": {"p25": 0.50, "p50": 0.72, "p75": 0.88},
        "aspect_w_over_h": {"p10": 0.55, "p25": 0.75, "p50": 1.00, "p75": 1.35, "p90": 1.75},
        "aspect_d_over_h": {"p10": 0.85, "p25": 1.15, "p50": 1.50, "p75": 1.95, "p90": 2.45},
        "albedo_L_p50": {"p25": 0.60, "p50": 0.78, "p75": 0.86},
        "albedo_C_p50": {"p25": 0.02, "p50": 0.05, "p75": 0.09},
        "interpolation_curve_ratios": {"catmullrom": 0.55, "linear": 0.45},
        "organic_surface": True,
        "min_depth_expectation": 3,
    },
    "dragon": {
        "cube_count": {"p25": 60.0, "p50": 115.0, "p75": 210.0},
        "bone_count": {"p25": 18.0, "p50": 32.0, "p75": 54.0},
        "max_bone_depth": {"p25": 4.0, "p50": 5.0, "p75": 7.0},
        "rotated_cube_ratio": {"p25": 0.25, "p50": 0.46, "p75": 0.68},
        "rotated_bone_ratio": {"p25": 0.05, "p50": 0.15, "p75": 0.32},
        "animation_count": {"p25": 5.0, "p50": 9.0, "p75": 14.0},
        "animated_bone_ratio": {"p25": 0.52, "p50": 0.75, "p75": 0.90},
        "aspect_w_over_h": {"p10": 0.75, "p25": 1.10, "p50": 1.65, "p75": 2.40, "p90": 3.20},
        "aspect_d_over_h": {"p10": 0.90, "p25": 1.35, "p50": 2.00, "p75": 2.85, "p90": 3.80},
        "albedo_L_p50": {"p25": 0.35, "p50": 0.48, "p75": 0.62},
        "albedo_C_p50": {"p25": 0.04, "p50": 0.075, "p75": 0.12},
        "interpolation_curve_ratios": {"catmullrom": 0.58, "linear": 0.42},
        "organic_surface": True,
        "min_depth_expectation": 4,
    },
    "biped_boss": {
        "cube_count": {"p25": 45.0, "p50": 92.0, "p75": 165.0},
        "bone_count": {"p25": 14.0, "p50": 24.0, "p75": 40.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.0, "p75": 6.0},
        "rotated_cube_ratio": {"p25": 0.20, "p50": 0.40, "p75": 0.62},
        "rotated_bone_ratio": {"p25": 0.04, "p50": 0.14, "p75": 0.28},
        "animation_count": {"p25": 5.0, "p50": 9.0, "p75": 15.0},
        "animated_bone_ratio": {"p25": 0.50, "p50": 0.72, "p75": 0.88},
        "aspect_w_over_h": {"p10": 0.45, "p25": 0.65, "p50": 0.88, "p75": 1.15, "p90": 1.50},
        "aspect_d_over_h": {"p10": 0.35, "p25": 0.50, "p50": 0.72, "p75": 1.05, "p90": 1.45},
        "albedo_L_p50": {"p25": 0.34, "p50": 0.47, "p75": 0.60},
        "albedo_C_p50": {"p25": 0.03, "p50": 0.06, "p75": 0.10},
        "interpolation_curve_ratios": {"catmullrom": 0.55, "linear": 0.45},
        "organic_surface": False,
        "min_depth_expectation": 3,
    },
    "quadruped_mount": {
        "cube_count": {"p25": 38.0, "p50": 76.0, "p75": 135.0},
        "bone_count": {"p25": 14.0, "p50": 24.0, "p75": 38.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.0, "p75": 5.0},
        "rotated_cube_ratio": {"p25": 0.22, "p50": 0.44, "p75": 0.65},
        "rotated_bone_ratio": {"p25": 0.05, "p50": 0.15, "p75": 0.30},
        "animation_count": {"p25": 4.0, "p50": 7.0, "p75": 12.0},
        "animated_bone_ratio": {"p25": 0.50, "p50": 0.72, "p75": 0.88},
        "aspect_w_over_h": {"p10": 0.40, "p25": 0.55, "p50": 0.75, "p75": 1.00, "p90": 1.35},
        "aspect_d_over_h": {"p10": 0.70, "p25": 0.95, "p50": 1.30, "p75": 1.70, "p90": 2.20},
        "albedo_L_p50": {"p25": 0.40, "p50": 0.54, "p75": 0.68},
        "albedo_C_p50": {"p25": 0.03, "p50": 0.06, "p75": 0.10},
        "interpolation_curve_ratios": {"catmullrom": 0.52, "linear": 0.48},
        "organic_surface": True,
        "min_depth_expectation": 3,
    },
    "wings": {
        "cube_count": {"p25": 24.0, "p50": 52.0, "p75": 95.0},
        "bone_count": {"p25": 6.0, "p50": 12.0, "p75": 22.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.0, "p75": 5.0},
        "rotated_cube_ratio": {"p25": 0.35, "p50": 0.60, "p75": 0.82},
        "rotated_bone_ratio": {"p25": 0.10, "p50": 0.25, "p75": 0.45},
        "animation_count": {"p25": 2.0, "p50": 4.0, "p75": 8.0},
        "animated_bone_ratio": {"p25": 0.45, "p50": 0.68, "p75": 0.85},
        "aspect_w_over_h": {"p10": 1.00, "p25": 1.35, "p50": 1.85, "p75": 2.40, "p90": 3.10},
        "aspect_d_over_h": {"p10": 0.20, "p25": 0.35, "p50": 0.60, "p75": 0.95, "p90": 1.40},
        "albedo_L_p50": {"p25": 0.45, "p50": 0.64, "p75": 0.82},
        "albedo_C_p50": {"p25": 0.04, "p50": 0.08, "p75": 0.13},
        "interpolation_curve_ratios": {"catmullrom": 0.55, "linear": 0.45},
        "organic_surface": True,
        "min_depth_expectation": 3,
    },
    "wraith": {
        "cube_count": {"p25": 36.0, "p50": 72.0, "p75": 130.0},
        "bone_count": {"p25": 12.0, "p50": 20.0, "p75": 34.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.0, "p75": 6.0},
        "rotated_cube_ratio": {"p25": 0.25, "p50": 0.46, "p75": 0.68},
        "rotated_bone_ratio": {"p25": 0.06, "p50": 0.16, "p75": 0.32},
        "animation_count": {"p25": 4.0, "p50": 8.0, "p75": 13.0},
        "animated_bone_ratio": {"p25": 0.48, "p50": 0.70, "p75": 0.86},
        "aspect_w_over_h": {"p10": 0.45, "p25": 0.65, "p50": 0.92, "p75": 1.25, "p90": 1.65},
        "aspect_d_over_h": {"p10": 0.35, "p25": 0.55, "p50": 0.80, "p75": 1.15, "p90": 1.55},
        "albedo_L_p50": {"p25": 0.32, "p50": 0.46, "p75": 0.60},
        "albedo_C_p50": {"p25": 0.03, "p50": 0.07, "p75": 0.11},
        "interpolation_curve_ratios": {"catmullrom": 0.55, "linear": 0.45},
        "organic_surface": True,
        "min_depth_expectation": 3,
    },
    "aquatic_fish": {
        "cube_count": {"p25": 24.0, "p50": 48.0, "p75": 92.0},
        "bone_count": {"p25": 8.0, "p50": 15.0, "p75": 25.0},
        "max_bone_depth": {"p25": 3.0, "p50": 4.0, "p75": 6.0},
        "rotated_cube_ratio": {"p25": 0.22, "p50": 0.42, "p75": 0.64},
        "rotated_bone_ratio": {"p25": 0.05, "p50": 0.14, "p75": 0.28},
        "animation_count": {"p25": 3.0, "p50": 6.0, "p75": 10.0},
        "animated_bone_ratio": {"p25": 0.50, "p50": 0.72, "p75": 0.88},
        "aspect_w_over_h": {"p10": 0.50, "p25": 0.70, "p50": 1.00, "p75": 1.45, "p90": 2.00},
        "aspect_d_over_h": {"p10": 1.00, "p25": 1.35, "p50": 1.90, "p75": 2.60, "p90": 3.40},
        "albedo_L_p50": {"p25": 0.38, "p50": 0.52, "p75": 0.66},
        "albedo_C_p50": {"p25": 0.05, "p50": 0.09, "p75": 0.14},
        "interpolation_curve_ratios": {"catmullrom": 0.55, "linear": 0.45},
        "organic_surface": True,
        "min_depth_expectation": 3,
    },
    "furniture_chest": {
        "cube_count": {"p25": 18.0, "p50": 36.0, "p75": 68.0},
        "bone_count": {"p25": 2.0, "p50": 5.0, "p75": 10.0},
        "max_bone_depth": {"p25": 1.0, "p50": 2.0, "p75": 3.0},
        "rotated_cube_ratio": {"p25": 0.10, "p50": 0.26, "p75": 0.48},
        "rotated_bone_ratio": {"p25": 0.0, "p50": 0.05, "p75": 0.15},
        "animation_count": {"p25": 1.0, "p50": 3.0, "p75": 6.0},
        "animated_bone_ratio": {"p25": 0.30, "p50": 0.55, "p75": 0.80},
        "aspect_w_over_h": {"p10": 0.60, "p25": 0.85, "p50": 1.10, "p75": 1.45, "p90": 2.00},
        "aspect_d_over_h": {"p10": 0.55, "p25": 0.75, "p50": 1.00, "p75": 1.35, "p90": 1.80},
        "albedo_L_p50": {"p25": 0.40, "p50": 0.52, "p75": 0.64},
        "albedo_C_p50": {"p25": 0.04, "p50": 0.075, "p75": 0.11},
        "interpolation_curve_ratios": {"catmullrom": 0.45, "linear": 0.55},
        "organic_surface": False,
        "min_depth_expectation": 2,
    },
    "weapon_3d": {
        "cube_count": {"p25": 16.0, "p50": 32.0, "p75": 58.0},
        "bone_count": {"p25": 1.0, "p50": 3.0, "p75": 6.0},
        "max_bone_depth": {"p25": 1.0, "p50": 2.0, "p75": 3.0},
        "rotated_cube_ratio": {"p25": 0.28, "p50": 0.52, "p75": 0.74},
        "rotated_bone_ratio": {"p25": 0.0, "p50": 0.05, "p75": 0.20},
        "animation_count": {"p25": 0.0, "p50": 2.0, "p75": 4.0},
        "animated_bone_ratio": {"p25": 0.35, "p50": 0.60, "p75": 0.85},
        "aspect_w_over_h": {"p10": 0.20, "p25": 0.35, "p50": 0.58, "p75": 0.90, "p90": 1.35},
        "aspect_d_over_h": {"p10": 0.05, "p25": 0.10, "p50": 0.18, "p75": 0.38, "p90": 0.70},
        "albedo_L_p50": {"p25": 0.40, "p50": 0.54, "p75": 0.68},
        "albedo_C_p50": {"p25": 0.04, "p50": 0.08, "p75": 0.13},
        "interpolation_curve_ratios": {"catmullrom": 0.45, "linear": 0.55},
        "organic_surface": False,
        "min_depth_expectation": 1,
    },
    "crop_plant": {
        "cube_count": {"p25": 14.0, "p50": 28.0, "p75": 52.0},
        "bone_count": {"p25": 1.0, "p50": 3.0, "p75": 7.0},
        "max_bone_depth": {"p25": 1.0, "p50": 2.0, "p75": 3.0},
        "rotated_cube_ratio": {"p25": 0.28, "p50": 0.52, "p75": 0.75},
        "rotated_bone_ratio": {"p25": 0.0, "p50": 0.08, "p75": 0.22},
        "animation_count": {"p25": 0.0, "p50": 2.0, "p75": 4.0},
        "animated_bone_ratio": {"p25": 0.35, "p50": 0.60, "p75": 0.85},
        "aspect_w_over_h": {"p10": 0.50, "p25": 0.68, "p50": 0.92, "p75": 1.25, "p90": 1.65},
        "aspect_d_over_h": {"p10": 0.50, "p25": 0.68, "p50": 0.92, "p75": 1.25, "p90": 1.65},
        "albedo_L_p50": {"p25": 0.42, "p50": 0.55, "p75": 0.68},
        "albedo_C_p50": {"p25": 0.06, "p50": 0.10, "p75": 0.15},
        "interpolation_curve_ratios": {"catmullrom": 0.45, "linear": 0.55},
        "organic_surface": True,
        "min_depth_expectation": 2,
    },
    "wearable_prop": {
        "cube_count": {"p25": 18.0, "p50": 38.0, "p75": 70.0},
        "bone_count": {"p25": 2.0, "p50": 5.0, "p75": 12.0},
        "max_bone_depth": {"p25": 1.0, "p50": 2.0, "p75": 3.0},
        "rotated_cube_ratio": {"p25": 0.22, "p50": 0.44, "p75": 0.66},
        "rotated_bone_ratio": {"p25": 0.0, "p50": 0.08, "p75": 0.22},
        "animation_count": {"p25": 1.0, "p50": 2.0, "p75": 5.0},
        "animated_bone_ratio": {"p25": 0.35, "p50": 0.60, "p75": 0.85},
        "aspect_w_over_h": {"p10": 0.65, "p25": 0.85, "p50": 1.10, "p75": 1.50, "p90": 2.10},
        "aspect_d_over_h": {"p10": 0.45, "p25": 0.65, "p50": 0.90, "p75": 1.30, "p90": 1.80},
        "albedo_L_p50": {"p25": 0.40, "p50": 0.54, "p75": 0.68},
        "albedo_C_p50": {"p25": 0.04, "p50": 0.08, "p75": 0.13},
        "interpolation_curve_ratios": {"catmullrom": 0.45, "linear": 0.55},
        "organic_surface": False,
        "min_depth_expectation": 2,
    },
}


# ---------------------------------------------------------------------------
# Helpers & Quantile Utilities
# ---------------------------------------------------------------------------


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _grade_from_score(score: float) -> str:
    if score >= 90.0:
        return "S"
    if score >= 80.0:
        return "A"
    if score >= 70.0:
        return "B"
    if score >= 58.0:
        return "C"
    return "D"


def _quantiles(values: Sequence[float], ndigits: int = 4) -> Dict[str, Any]:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not clean:
        return {
            "count": 0,
            "mean": None,
            "p10": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
        }
    arr = np.asarray(clean, dtype=np.float64)
    q10, q25, q50, q75, q90 = np.quantile(arr, [0.10, 0.25, 0.50, 0.75, 0.90])
    return {
        "count": int(arr.size),
        "mean": round(float(arr.mean()), ndigits),
        "p10": round(float(q10), ndigits),
        "p25": round(float(q25), ndigits),
        "p50": round(float(q50), ndigits),
        "p75": round(float(q75), ndigits),
        "p90": round(float(q90), ndigits),
    }


def _add_prescription(
    prescriptions: List[Dict[str, Any]],
    code: str,
    axis: str,
    severity: str,
    summary: str,
    measured: Any = None,
    target: Any = None,
    fix: str = "",
) -> None:
    prescriptions.append(
        {
            "code": code,
            "axis": axis,
            "severity": severity,
            "summary": summary,
            "measured": measured,
            "target": target,
            "fix": fix,
        }
    )


_ROLE_BIPED_TOKENS: Tuple[str, ...] = (
    "heroine",
    "paladin",
    "samurai",
    "shogun",
    "empress",
    "maiden",
    "archmage",
    "titan",
    "colossus",
    "sovereign",
    "overlord",
    "dancer",
    "ronin",
    "behemoth",
    "knight",
    "warrior",
    "sentinel",
    "warden",
    "minotaur",
    "golem",
    "boss",
)

_ROLE_CREATURE_OVERRIDE_TOKENS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("kitsune_fox", ("kitsune", "ninetail", "nine_tail", "fox", "okami", "amaterasu", "fennec")),
    ("dragon", ("dragon", "wyvern", "drake", "wyrm", "hydra", "serpent")),
    ("wraith", ("wraith", "reaper", "ghost", "phantom", "specter", "spectre", "lich", "banshee")),
    ("aquatic_fish", ("lanternfish", "fish", "shark", "whale", "dolphin", "eel", "koi", "salmon", "angler", "octopus", "squid", "jellyfish", "seahorse", "crab", "turtle")),
    ("quadruped_mount", ("mount", "steed", "stag", "deer", "horse", "wolf", "lion", "tiger", "bear", "boar", "panther", "unicorn", "griffin", "gryphon", "elk", "ram", "hound", "fenrir")),
)

_ROLE_WINGED_BIRD_TOKENS: Tuple[str, ...] = (
    "phoenix",
    "eagle",
    "hawk",
    "falcon",
    "raptor",
    "bird",
    "owl",
)

_ROLE_EXPLICIT_WEAPON_TOKENS: Tuple[str, ...] = (
    "greatsword",
    "battleaxe",
    "pickaxe",
    "scythe",
    "sword",
    "katana",
    "halberd",
    "spear",
    "glaive",
    "dagger",
    "warhammer",
    "trident",
    "crossbow",
    "mace",
    "lance",
    "staff",
    "wand",
    "shield",
    "bow",
    "axe",
    "hammer",
    "blade",
)


def _has_token(hay: str, tokens: Set[str], kws: Sequence[str]) -> bool:
    for kw in kws:
        if "_" in kw:
            if kw in hay:
                return True
        elif kw in tokens or (len(kw) >= 5 and kw in hay):
            return True
    return False


def _match_archetype_text(text: str) -> Optional[str]:
    hay = str(text).lower().replace("-", "_")
    tokens = set(re.split(r"[^a-z0-9]+", hay))

    # 1. Explicit kill-effect and diorama scene suffixes
    if "kfx" in tokens or "kill_effect" in hay or hay.endswith("_kfx"):
        return "wearable_prop"
    if "scene" in tokens or "diorama" in tokens or hay.endswith("_scene"):
        return "furniture_chest"

    has_biped_role = _has_token(hay, tokens, _ROLE_BIPED_TOKENS)
    has_standalone_wing = ("wings" in tokens or "wing" in tokens) and not has_biped_role
    has_weapon_tok = _has_token(hay, tokens, _ROLE_EXPLICIT_WEAPON_TOKENS)

    # 2. Explicit furniture / wearable prop overrides (e.g. dragon_throne, mimic_chest)
    if _has_token(hay, tokens, ("throne", "chest", "mimic", "crate", "coffer", "barrel", "cabinet", "wardrobe", "bookshelf", "table", "chair", "desk", "bench", "sofa", "bed", "altar")) and not _has_token(hay, tokens, ("maiden", "heroine", "paladin", "samurai", "shogun", "empress", "archmage", "knight", "warrior")):
        return "furniture_chest"
    if _has_token(hay, tokens, ("backpack", "plush", "plushie", "hat", "helmet", "glasses", "goggles", "quiver", "cosmetic")) and not _has_token(hay, tokens, ("fox", "kitsune")):
        return "wearable_prop"

    # 3. Explicit creature-mount / pet / wraith / kitsune / dragon / bird roles before prop words
    if "mount" in tokens or "steed" in tokens:
        if _has_token(hay, tokens, ("koi", "fish", "whale", "dolphin", "shark", "turtle")):
            return "aquatic_fish"
        return "quadruped_mount"

    # Explicit weapons (e.g. dragon_slayer_sword, seraphic_valkyrie_spear_halberd_3d,
    # solaris_greatsword_3d, exotic_warrior_solar_greatsword_3d)
    if has_weapon_tok and (not has_biped_role or "3d" in tokens or hay.endswith("_3d")):
        return "weapon_3d"

    # Explicit standalone wings (valkyrie_seraph_wings, seraphim_archangel_wings_ornate)
    if has_standalone_wing and not has_weapon_tok:
        return "wings"

    # Humanoid/biped roles (valkyrie_celestial_paladin_boss, celestial_blade_dancer_heroine,
    # tempest_blade_samurai_cinematic, sakura_shrine_maiden_anime) before generic prop/wing words.
    if has_biped_role:
        # Preserve specific non-humanoid bosses (kitsune, dragon, wraith, phoenix, mount)
        if _has_token(hay, tokens, ("wraith", "reaper", "lich", "banshee", "specter", "spectre", "phantom")):
            return "wraith"
        if _has_token(hay, tokens, _ROLE_WINGED_BIRD_TOKENS):
            return "wings"
        if _has_token(hay, tokens, ("kitsune", "ninetail", "nine_tail", "fox", "okami", "amaterasu", "fennec")):
            if not _has_token(hay, tokens, ("empress", "maiden", "heroine", "paladin", "samurai", "shogun")):
                return "kitsune_fox"
        if _has_token(hay, tokens, ("dragon", "wyvern", "drake", "wyrm", "hydra", "serpent")):
            return "dragon"
        return "biped_boss"

    for arch, kws in _ROLE_CREATURE_OVERRIDE_TOKENS:
        if _has_token(hay, tokens, kws):
            return arch

    for arch, kws in ARCHETYPE_KEYWORDS:
        for kw in kws:
            if "_" in kw:
                if kw in hay:
                    return arch
            elif kw in tokens or (len(kw) >= 5 and kw in hay):
                return arch
    return None


def _infer_archetype_from_skeleton(model: obr.LoadedModel) -> Optional[str]:
    """Infer creature/humanoid archetype from bone anatomy when text cues are ambiguous."""
    bnames = [b.name.lower() for b in model.bones[1:] if b.name]
    if len(bnames) < 6:
        return None
    has_head = any(any(t in bn for t in ("head", "skull", "cranium", "face", "snout", "jaw")) for bn in bnames)
    has_torso = any(any(t in bn for t in ("torso", "body", "chest", "pelvis", "spine", "waist", "abdomen")) for bn in bnames)
    has_arm = any(
        "wing" not in bn and any(t in bn for t in ("arm", "shoulder", "forearm", "hand", "wrist"))
        for bn in bnames
    )
    has_leg = any(any(t in bn for t in ("leg", "thigh", "shin", "calf", "foot", "paw", "hoof", "knee")) for bn in bnames)
    if not (has_head and has_torso and (has_arm or has_leg)):
        return None
    has_tail = any("tail" in bn for bn in bnames)
    has_wing = any("wing" in bn for bn in bnames)
    has_quad = any(any(t in bn for t in ("front_leg", "hind_leg", "back_leg", "fl_leg", "fr_leg", "bl_leg", "br_leg")) for bn in bnames)
    if has_tail and has_wing and not has_arm:
        return "dragon"
    if has_quad:
        return "quadruped_mount"
    return "biped_boss"


def infer_archetype(
    model_path: Union[str, Path],
    model_name: str = "",
    model: Optional[obr.LoadedModel] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> str:
    """Infer one of the 11 canonical archetypes from path, name, hints, and structure."""
    hint_text = ""
    if isinstance(prompt_hints, str):
        hint_text = prompt_hints
    elif isinstance(prompt_hints, Mapping):
        hint_text = " ".join(f"{k} {v}" for k, v in prompt_hints.items())
    elif isinstance(prompt_hints, Sequence):
        hint_text = " ".join(str(x) for x in prompt_hints)

    p = Path(model_path)
    primary_text = f"{p.stem} {model_name}"
    candidates = [
        primary_text,
        f"{p.parent.name} {p.stem} {model_name} {hint_text}",
    ]
    found: Optional[str] = None
    for cand in candidates:
        found = _match_archetype_text(cand)
        if found is not None:
            break

    if model is not None:
        skel_arch = _infer_archetype_from_skeleton(model)
        # Prevent prop/weapon/wing false matches on full humanoid/creature skeletons
        if found in ("weapon_3d", "wings") and skel_arch is not None:
            low_primary = primary_text.lower().replace("-", "_")
            toks_p = set(re.split(r"[^a-z0-9]+", low_primary))
            explicit_prop_only = (
                "kfx" in toks_p
                or low_primary.endswith("_3d")
                or ("wings" in toks_p and not _has_token(low_primary, toks_p, _ROLE_BIPED_TOKENS))
                or _has_token(low_primary, toks_p, _ROLE_WINGED_BIRD_TOKENS)
            )
            if not explicit_prop_only:
                return skel_arch
        if found is not None:
            return found
        if skel_arch is not None:
            return skel_arch
        bone_names = " ".join(b.name.lower() for b in model.bones[1:])
        found_b = _match_archetype_text(bone_names)
        if found_b is not None:
            return found_b
        n_bones = max(0, len(model.bones) - 1)
        if n_bones >= 14:
            return "biped_boss"
        if n_bones <= 3 and len(model.cubes) >= 8:
            return "furniture_chest"
    elif found is not None:
        return found
    return "biped_boss"


def infer_expected_palette(
    model_path: Union[str, Path],
    model_name: str = "",
    archetype: str = "",
    expected_palette: Optional[Union[str, Mapping[str, Any]]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Resolve expected Oklab albedo target constraints from explicit palette or domain cues."""
    if isinstance(expected_palette, Mapping):
        fam = str(expected_palette.get("family") or "custom").lower()
        return {
            "family": fam,
            "min_L_p50": float(expected_palette.get("min_L_p50", 0.30)),
            "max_L_p50": float(expected_palette.get("max_L_p50", 0.96)),
            "min_L_p90": float(expected_palette.get("min_L_p90", 0.50)),
            "min_C_p50": float(expected_palette.get("min_C_p50", 0.0)),
            "max_grey_mud_ratio": float(expected_palette.get("max_grey_mud_ratio", 0.80)),
        }

    parts = [str(Path(model_path).stem), str(model_name)]
    if isinstance(expected_palette, str):
        parts.append(expected_palette)
    if isinstance(prompt_hints, str):
        parts.append(prompt_hints)
    elif isinstance(prompt_hints, Mapping):
        parts.extend(f"{k} {v}" for k, v in prompt_hints.items())
    elif isinstance(prompt_hints, Sequence):
        parts.extend(str(x) for x in prompt_hints)
    hay = " ".join(parts).lower().replace("-", "_")

    if any(tok in hay for tok in _WHITE_PALETTE_TOKENS):
        return {
            "family": "bright_white",
            "min_L_p50": 0.78,
            "max_L_p50": 0.98,
            "min_L_p90": 0.88,
            "min_C_p50": 0.0,
            "max_grey_mud_ratio": 0.32,
        }
    hay_with_arch = f"{hay} {str(archetype).lower()}"
    if any(tok in hay_with_arch for tok in _DARK_PALETTE_TOKENS):
        return {
            "family": "dark_dramatic",
            "min_L_p50": 0.22,
            "max_L_p50": 0.68,
            "min_L_p90": 0.52,
            "min_C_p50": 0.015,
            "max_grey_mud_ratio": 0.85,
        }
    if any(tok in hay_with_arch for tok in _WARM_VIVID_TOKENS):
        return {
            "family": "warm_vivid",
            "min_L_p50": 0.42,
            "max_L_p50": 0.92,
            "min_L_p90": 0.70,
            "min_C_p50": 0.055,
            "max_grey_mud_ratio": 0.55,
        }
    return {
        "family": "general",
        "min_L_p50": 0.34,
        "max_L_p50": 0.92,
        "min_L_p90": 0.58,
        "min_C_p50": 0.025,
        "max_grey_mud_ratio": 0.70,
    }


def _is_vfx_fragment_entry(rel_path: str, name: str, category: str) -> bool:
    if str(category).lower() == "vfx":
        return True
    low = f"{Path(rel_path).stem} {name}".lower()
    return any(tok in low for tok in _VFX_EXCLUDE_TOKENS)


# ---------------------------------------------------------------------------
# 1. Clean-Room Corpus Archetype Prior Extractor
# ---------------------------------------------------------------------------


def _probe_pro_bbmodel_stats(raw_bytes: bytes, file_name: str) -> Optional[Dict[str, float]]:
    """Extract only clean-room numeric bone/animation/seam statistics from one .bbmodel."""
    try:
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td) / (Path(file_name).name or "model.bbmodel")
            tp.write_bytes(raw_bytes)
            model = obr.load_model(tp)
    except Exception:
        return None

    vis_bones = [b for b in model.bones[1:] if b.visible]
    if len(model.cubes) < 6:
        return None

    n_bones = max(1, len(vis_bones))
    rot_bones = sum(1 for b in vis_bones if any(abs(r) > 1e-4 for r in b.rotation))
    rot_bone_ratio = float(rot_bones / n_bones)

    anim_bone_ratios: List[float] = []
    for clip in model.animations.values():
        anim_ids = set(clip.animators_by_uuid.keys())
        anim_names = set(clip.animators_by_name.keys())
        driven = sum(
            1 for b in vis_bones if (b.uuid in anim_ids or b.name in anim_names)
        )
        if driven > 0:
            anim_bone_ratios.append(float(driven / n_bones))
    anim_bone_ratio = (
        float(max(anim_bone_ratios)) if anim_bone_ratios else 0.0
    )

    seam_info = _measure_face_seam_artifacts(model)
    return {
        "rotated_bone_ratio": rot_bone_ratio,
        "animated_bone_ratio": anim_bone_ratio,
        "mean_seam_drop": float(seam_info["mean_seam_drop"]),
        "mean_bevel_split": float(seam_info["mean_bevel_split"]),
    }


def _collect_pro_zip_rig_stats(
    corpus_extracted_dir: Path,
    max_per_archetype: int = 12,
    max_seconds: float = 20.0,
) -> Dict[str, List[Dict[str, float]]]:
    """Bounded clean-room numeric scan of pro .bbmodel files inside extracted corpus zips."""
    results: Dict[str, List[Dict[str, float]]] = defaultdict(list)
    if not corpus_extracted_dir.is_dir() or max_per_archetype <= 0:
        return results

    t0 = time.perf_counter()
    zip_files = sorted(corpus_extracted_dir.rglob("*.zip"))
    seen_hashes: Set[int] = set()

    for zp in zip_files:
        if time.perf_counter() - t0 > max_seconds:
            break
        if all(len(results[a]) >= max_per_archetype for a in ARCHETYPES):
            break
        zp_arch = _match_archetype_text(zp.stem)
        try:
            with zipfile.ZipFile(zp, "r") as zf:
                bb_names = [
                    n
                    for n in zf.namelist()
                    if n.lower().endswith(".bbmodel")
                    and "__MACOSX" not in n
                    and not Path(n).name.startswith("._")
                ]
                for bn in bb_names:
                    if time.perf_counter() - t0 > max_seconds:
                        break
                    if _is_vfx_fragment_entry(bn, Path(bn).stem, ""):
                        continue
                    arch = _match_archetype_text(f"{zp.stem} {bn}") or zp_arch
                    if arch is None or len(results[arch]) >= max_per_archetype:
                        continue
                    info = zf.getinfo(bn)
                    if info.file_size > 15 * 1024 * 1024 or info.file_size < 1024:
                        continue
                    raw = zf.read(bn)
                    sig = hash((len(raw), raw[:256], raw[-256:]))
                    if sig in seen_hashes:
                        continue
                    seen_hashes.add(sig)
                    stats = _probe_pro_bbmodel_stats(raw, bn)
                    if stats is not None:
                        results[arch].append(stats)
        except Exception:
            continue
    return results


def build_corpus_archetype_priors(
    catalog_path: Union[str, Path] = DEFAULT_CATALOG_PATH,
    corpus_extracted_dir: Optional[Union[str, Path]] = DEFAULT_CORPUS_EXTRACTED_DIR,
    output_path: Optional[Union[str, Path]] = DEFAULT_PRIORS_PATH,
    max_zip_samples_per_archetype: int = 12,
) -> Dict[str, Any]:
    """Extract clean-room statistical & geometric archetype priors from the pro corpus."""
    t_start = time.perf_counter()
    cat_path = Path(catalog_path)
    if not cat_path.is_file():
        raise FileNotFoundError(f"models_catalog.json not found: {cat_path}")

    raw_cat = json.loads(cat_path.read_text(encoding="utf-8"))
    models = raw_cat.get("models") or []

    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for entry in models:
        if not isinstance(entry, dict):
            continue
        if entry.get("format") != "bbmodel":
            continue
        rel_path = str(entry.get("rel_path") or "")
        name = str(entry.get("name") or "")
        cat = str(entry.get("category") or "")
        if _is_vfx_fragment_entry(rel_path, name, cat):
            continue
        arch = _match_archetype_text(f"{rel_path} {name}")
        if arch is None:
            continue
        geom = entry.get("geometry") or {}
        cubes = int(geom.get("visible_cube_count") or 0)
        if arch == "kitsune_fox":
            min_cubes = 26
        elif arch in ARTICULATED_CREATURE_ARCHETYPES:
            min_cubes = 10
        else:
            min_cubes = 4
        if cubes < min_cubes:
            continue
        buckets[arch].append(entry)

    zip_stats: Dict[str, List[Dict[str, float]]] = defaultdict(list)
    if corpus_extracted_dir is not None:
        zip_path = Path(corpus_extracted_dir)
        if zip_path.is_dir():
            zip_stats = _collect_pro_zip_rig_stats(
                zip_path, max_per_archetype=max_zip_samples_per_archetype
            )

    archetypes_out: Dict[str, Any] = {}
    for arch in ARCHETYPES:
        entries = buckets.get(arch, [])
        cubes_v: List[float] = []
        bones_v: List[float] = []
        depth_v: List[float] = []
        rot_cube_v: List[float] = []
        anim_cnt_v: List[float] = []
        anim_cnt_animated_v: List[float] = []
        wh_v: List[float] = []
        dh_v: List[float] = []
        l50_v: List[float] = []
        l05_v: List[float] = []
        l95_v: List[float] = []
        c50_v: List[float] = []
        dl_v: List[float] = []
        interp_counter: Counter[str] = Counter()
        animated_models = 0

        for e in entries:
            g = e.get("geometry") or {}
            a = e.get("animations") or {}
            t = e.get("textures") or {}
            vc = g.get("visible_cube_count")
            if isinstance(vc, (int, float)) and vc > 0:
                cubes_v.append(float(vc))
            bc = g.get("bone_count")
            if isinstance(bc, (int, float)) and bc >= 0:
                bones_v.append(float(bc))
            md = g.get("max_bone_depth")
            if isinstance(md, (int, float)) and md >= 0:
                depth_v.append(float(md))
            rc = g.get("rotated_cube_ratio")
            if isinstance(rc, (int, float)):
                rot_cube_v.append(float(rc))
            ac = a.get("animation_count")
            if isinstance(ac, (int, float)):
                anim_cnt_v.append(float(ac))
                if ac > 0:
                    animated_models += 1
                    anim_cnt_animated_v.append(float(ac))
                    for itype in a.get("interpolation_types") or []:
                        interp_counter[str(itype).lower()] += 1

            bbox = g.get("bounding_box") or []
            if isinstance(bbox, list) and len(bbox) >= 3:
                bw, bh, bd = float(bbox[0]), float(bbox[1]), float(bbox[2])
                if bh > 1.0:
                    r_wh = bw / bh
                    r_dh = bd / bh
                    if 0.05 <= r_wh <= 12.0:
                        wh_v.append(r_wh)
                    if 0.02 <= r_dh <= 12.0:
                        dh_v.append(r_dh)

            if isinstance(t.get("L_p50"), (int, float)):
                l50_v.append(float(t["L_p50"]))
            if isinstance(t.get("L_p05"), (int, float)):
                l05_v.append(float(t["L_p05"]))
            if isinstance(t.get("L_p95"), (int, float)):
                l95_v.append(float(t["L_p95"]))
            if isinstance(t.get("C_p50"), (int, float)):
                c50_v.append(float(t["C_p50"]))
            if isinstance(t.get("dL"), (int, float)):
                dl_v.append(float(t["dL"]))

        interp_ratios: Dict[str, float] = {}
        denom = max(1, animated_models)
        for itype, cnt in sorted(interp_counter.items()):
            interp_ratios[itype] = round(float(cnt / denom), 4)

        fb = FALLBACK_ARCHETYPE_PRIORS[arch]
        z_samples = zip_stats.get(arch, [])
        rot_bone_q = (
            _quantiles([s["rotated_bone_ratio"] for s in z_samples])
            if z_samples
            else dict(fb["rotated_bone_ratio"], count=0)
        )
        anim_bone_q = (
            _quantiles([s["animated_bone_ratio"] for s in z_samples if s["animated_bone_ratio"] > 0.0])
            if any(s["animated_bone_ratio"] > 0.0 for s in z_samples)
            else dict(fb["animated_bone_ratio"], count=0)
        )
        seam_drop_q = (
            _quantiles([s["mean_seam_drop"] for s in z_samples])
            if z_samples
            else {"count": 0, "p50": 0.02, "p75": 0.05}
        )
        bevel_split_q = (
            _quantiles([s["mean_bevel_split"] for s in z_samples])
            if z_samples
            else {"count": 0, "p50": 0.03, "p75": 0.07}
        )

        archetypes_out[arch] = {
            "sample_count": len(entries),
            "animated_sample_count": animated_models,
            "zip_rig_sample_count": len(z_samples),
            "cube_count": _quantiles(cubes_v) if cubes_v else fb["cube_count"],
            "bone_count": _quantiles(bones_v) if bones_v else fb["bone_count"],
            "max_bone_depth": _quantiles(depth_v) if depth_v else fb["max_bone_depth"],
            "rotated_cube_ratio": _quantiles(rot_cube_v) if rot_cube_v else fb["rotated_cube_ratio"],
            "rotated_bone_ratio": rot_bone_q,
            "animation_count": _quantiles(anim_cnt_animated_v or anim_cnt_v)
            if (anim_cnt_animated_v or anim_cnt_v)
            else fb["animation_count"],
            "animated_bone_ratio": anim_bone_q,
            "interpolation_curve_ratios": interp_ratios or fb["interpolation_curve_ratios"],
            "aspect_w_over_h": _quantiles(wh_v) if wh_v else fb["aspect_w_over_h"],
            "aspect_d_over_h": _quantiles(dh_v) if dh_v else fb["aspect_d_over_h"],
            "albedo_L_p05": _quantiles(l05_v) if l05_v else {"p50": 0.22},
            "albedo_L_p50": _quantiles(l50_v) if l50_v else fb["albedo_L_p50"],
            "albedo_L_p95": _quantiles(l95_v) if l95_v else {"p50": 0.80},
            "albedo_C_p50": _quantiles(c50_v) if c50_v else fb["albedo_C_p50"],
            "albedo_dL": _quantiles(dl_v) if dl_v else {"p50": 0.45},
            "pro_face_seam_drop": seam_drop_q,
            "pro_face_bevel_split": bevel_split_q,
            "organic_surface": arch in ORGANIC_ARCHETYPES,
            "grounded": arch in GROUNDED_ARCHETYPES,
            "min_depth_expectation": fb["min_depth_expectation"],
        }

    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_catalog": str(cat_path),
        "extraction_seconds": round(time.perf_counter() - t_start, 2),
        "clean_room_notice": "Aggregate statistical distributions only; zero raw geometry or texture data.",
        "archetypes": archetypes_out,
    }

    if output_path is not None:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return payload


def load_archetype_priors(
    priors_path: Union[str, Path] = DEFAULT_PRIORS_PATH,
) -> Dict[str, Any]:
    # The tuned priors exist only on the author's machine; elsewhere the path may not even be readable.
    try:
        data = json.loads(Path(priors_path).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("archetypes"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {
        "schema_version": SCHEMA_VERSION,
        "source_catalog": "built_in_fallback",
        "archetypes": FALLBACK_ARCHETYPE_PRIORS,
    }


def _prior_stat(
    prior: Mapping[str, Any], key: str, stat: str, default: float
) -> float:
    block = prior.get(key)
    if isinstance(block, Mapping):
        val = block.get(stat)
        if isinstance(val, (int, float)) and math.isfinite(float(val)):
            return float(val)
    return float(default)


# ---------------------------------------------------------------------------
# 2. Multi-View Foreground-Masked Rasterizer (Reuses omni_bb_renderer)
# ---------------------------------------------------------------------------


def _render_view_with_mask(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    clip: Optional[obr.AnimationClip],
    time_sec: float,
    yaw_deg: float,
    pitch_deg: float,
    framing: obr.FramingSpec,
    size: int = 224,
) -> Dict[str, Any]:
    """Rasterize one studio view using omni_bb_renderer transforms, returning exact fg & emissive masks."""
    cam_pos, right, up, forward = obr._build_camera_basis(
        framing.target, yaw_deg, pitch_deg, framing.distance
    )
    bg_rgb = np.full((size, size, 3), (244.0, 246.0, 250.0), dtype=np.float32)
    albedo_buf = np.zeros((size, size, 3), dtype=np.uint8)
    inv_z_buf = np.zeros((size, size), dtype=np.float32)
    fg_mask = np.zeros((size, size), dtype=bool)
    em_mask_buf = np.zeros((size, size), dtype=bool)
    em_rgb_buf = np.zeros((size, size, 3), dtype=np.uint8)
    bone_id_buf = np.full((size, size), -1, dtype=np.int16)

    if mesh.num_quads == 0:
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
            "bone_id_buf": bone_id_buf,
        }

    w_mats, a_mask = obr.evaluate_bone_matrices(model, clip, time_sec)
    w_verts, q_active = obr.skin_mesh_vertices(mesh, w_mats, a_mask)
    if not np.any(q_active):
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
            "bone_id_buf": bone_id_buf,
        }

    active_ids = np.nonzero(q_active)[0]
    wv = w_verts[active_ids]
    uvs = mesh.quad_uvs[active_ids]
    tex_ids = mesh.quad_tex_idx[active_ids]
    ds_flags = mesh.quad_double_sided[active_ids]
    q_bones = mesh.quad_bone_idx[active_ids]
    cutout_flags = (
        mesh.quad_alpha_cutout[active_ids]
        if hasattr(mesh, "quad_alpha_cutout") and mesh.quad_alpha_cutout.size == mesh.num_quads
        else np.zeros(active_ids.shape[0], dtype=bool)
    )

    rel = wv - cam_pos[None, None, :]
    cx = rel @ right
    cy = rel @ up
    cz = rel @ forward

    in_front = np.all(cz > 0.2, axis=1)
    if not np.any(in_front):
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
            "bone_id_buf": bone_id_buf,
        }

    wv = wv[in_front]
    cx = cx[in_front]
    cy = cy[in_front]
    cz = cz[in_front]
    uvs = uvs[in_front]
    tex_ids = tex_ids[in_front]
    ds_flags = ds_flags[in_front]
    q_bones = q_bones[in_front]
    cutout_flags = cutout_flags[in_front]

    e1_w = wv[:, 1, :] - wv[:, 0, :]
    e2_w = wv[:, 2, :] - wv[:, 0, :]
    n_w = np.cross(e1_w, e2_w)
    n_len = np.linalg.norm(n_w, axis=1)
    non_deg = n_len > 1e-8
    if not np.any(non_deg):
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
            "bone_id_buf": bone_id_buf,
        }

    wv = wv[non_deg]
    cx = cx[non_deg]
    cy = cy[non_deg]
    cz = cz[non_deg]
    uvs = uvs[non_deg]
    tex_ids = tex_ids[non_deg]
    ds_flags = ds_flags[non_deg]
    q_bones = q_bones[non_deg]
    cutout_flags = cutout_flags[non_deg]
    n_w = n_w[non_deg] / n_len[non_deg, None]

    n_c = np.stack([n_w @ right, n_w @ up, n_w @ forward], axis=1)
    q_center = wv.mean(axis=1)
    view_dot = np.einsum("qi,qi->q", n_w, q_center - cam_pos[None, :])
    front_facing = view_dot < 0.0
    keep = front_facing | ds_flags
    if not np.any(keep):
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
            "bone_id_buf": bone_id_buf,
        }

    cx = cx[keep]
    cy = cy[keep]
    cz = cz[keep]
    uvs = uvs[keep]
    tex_ids = tex_ids[keep]
    q_bones = q_bones[keep]
    cutout_flags = cutout_flags[keep]
    n_w = n_w[keep]
    n_c = n_c[keep]
    flipped = (~front_facing[keep]) & ds_flags[keep]
    if np.any(flipped):
        n_w = np.where(flipped[:, None], -n_w, n_w)
        n_c = np.where(flipped[:, None], -n_c, n_c)

    key = np.array([0.42, 0.74, -0.52], dtype=np.float64)
    key = key / np.linalg.norm(key)
    fill = np.array([-0.62, 0.34, -0.71], dtype=np.float64)
    fill = fill / np.linalg.norm(fill)

    nd_key = np.clip(n_c @ key, 0.0, 1.0)
    nd_fill = np.clip(n_c @ fill, 0.0, 1.0)
    hemi = 0.5 + 0.5 * n_w[:, 1]
    rim = ((1.0 - np.clip(-n_c[:, 2], 0.0, 1.0)) ** 2) * np.clip(
        n_w[:, 1] + 0.35, 0.0, 1.0
    )
    shades = np.clip(
        0.66 + 0.25 * nd_key + 0.08 * nd_fill + 0.07 * hemi + 0.05 * rim,
        0.68,
        1.05,
    ).astype(np.float32)

    f_scale = (size * 0.5) / math.tan(math.radians(framing.fov_deg * 0.5))
    inv_z = (1.0 / cz).astype(np.float32)
    sx = (size * 0.5 + cx * inv_z * f_scale).astype(np.float32)
    sy = (size * 0.5 - cy * inv_z * f_scale).astype(np.float32)

    px_1d = np.arange(size, dtype=np.float32) + np.float32(0.5)
    py_1d = np.arange(size, dtype=np.float32) + np.float32(0.5)
    tex_offsets = [tex.frame_offset(time_sec) for tex in model.textures]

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
        q_bone_val = int(q_bones[qi])
        is_cutout = bool(cutout_flags[qi])

        qx = sx[qi]
        qy = sy[qi]
        qiz = inv_z[qi]
        quv = uvs[qi]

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

            u_v = (
                w0_v * (quv[i0, 0] * iz0)
                + w1_v * (quv[i1, 0] * iz1)
                + w2_v * (quv[i2, 0] * iz2)
            ) / iz_v
            v_v = (
                w0_v * (quv[i0, 1] * iz0)
                + w1_v * (quv[i1, 1] * iz1)
                + w2_v * (quv[i2, 1] * iz2)
            ) / iz_v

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
            fg_mask[gy, gx] = True
            albedo_buf[gy, gx] = samp[:, :3]
            bone_id_buf[gy, gx] = q_bone_val

            base_rgb = samp[:, :3].astype(np.float32)
            if tex_is_em:
                bg_rgb[gy, gx] = base_rgb
                em_mask_buf[gy, gx] = True
                em_rgb_buf[gy, gx] = samp[:, :3]
            else:
                shaded = base_rgb * shade
                if em_rgba is not None:
                    em_s = em_rgba[ty, tx]
                    em_m = em_s[:, 3] >= 24
                    if np.any(em_m):
                        em_rgb = em_s[em_m, :3].astype(np.float32)
                        shaded[em_m] = em_rgb
                        em_mask_buf[gy[em_m], gx[em_m]] = True
                        em_rgb_buf[gy[em_m], gx[em_m]] = em_s[em_m, :3]
                bg_rgb[gy, gx] = shaded

    return {
        "rgb": np.clip(bg_rgb, 0.0, 255.0).astype(np.uint8),
        "albedo_rgb": albedo_buf,
        "fg_mask": fg_mask,
        "emissive_mask": em_mask_buf,
        "emissive_rgb": em_rgb_buf,
        "bone_id_buf": bone_id_buf,
    }


def render_multiview_rgba(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    clip: Optional[obr.AnimationClip] = None,
    time_sec: float = 0.0,
    size: int = 224,
    save_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Render Front, Side, Top, and 3/4 Iso studio views with foreground masks."""
    views: Dict[str, Dict[str, Any]] = {}
    out_dir = Path(save_dir) if save_dir is not None else None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)

    for vname, yaw, pitch in _MULTIVIEW_CAMERAS:
        framing = obr.compute_auto_framing(
            model,
            mesh,
            clip,
            sample_times=[time_sec],
            yaw_samples=[yaw],
            pitch_deg=pitch,
            fill_ratio=0.78,
        )
        vdata = _render_view_with_mask(
            model, mesh, clip, time_sec, yaw, pitch, framing, size=size
        )
        if out_dir is not None:
            out_png = out_dir / f"{model.name}_{vname}.png"
            Image.fromarray(vdata["rgb"], mode="RGB").save(out_png, format="PNG")
            vdata["png_path"] = str(out_png)
        views[vname] = vdata
    return views


# ---------------------------------------------------------------------------
# 3. Axis Analyzers (7 Calibrated Axes)
# ---------------------------------------------------------------------------


def _measure_face_seam_artifacts(model: obr.LoadedModel) -> Dict[str, Any]:
    """Detect dark 1px cube-edge borders and split-bevel grids across texture atlas faces."""
    if not model.textures:
        return {
            "faces_checked": 0,
            "mean_seam_drop": 0.0,
            "p75_seam_drop": 0.0,
            "dark_seam_face_ratio": 0.0,
            "mean_bevel_split": 0.0,
        }

    oklab_cache: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}
    for idx, tex in enumerate(model.textures):
        if tex.is_emissive:
            continue
        frame_rgba = tex.rgba[: tex.frame_height, : tex.width]
        L_map, _, _, _, _ = oc.srgb_u8_to_oklab_np(frame_rgba[:, :, :3])
        op_map = frame_rgba[:, :, 3] >= 128
        oklab_cache[idx] = (L_map, op_map)

    drops: List[float] = []
    bevel_splits: List[float] = []
    severe_count = 0

    for cube in model.cubes:
        for face in cube.faces:
            cached = oklab_cache.get(face.texture_idx)
            if cached is None:
                continue
            L_map, op_map = cached
            fh, tw = L_map.shape
            u0, v0, u1, v1 = face.uv
            x0 = max(0, min(tw, int(round(min(u0, u1) * tw))))
            x1 = max(0, min(tw, int(round(max(u0, u1) * tw))))
            y0 = max(0, min(fh, int(round(min(v0, v1) * fh))))
            y1 = max(0, min(fh, int(round(max(v0, v1) * fh))))
            if (x1 - x0) < 3 or (y1 - y0) < 3:
                continue

            subL = L_map[y0:y1, x0:x1]
            subOp = op_map[y0:y1, x0:x1]
            interior_op = subOp[1:-1, 1:-1]
            if not np.any(interior_op):
                continue

            int_mean = float(subL[1:-1, 1:-1][interior_op].mean())

            br_mask = np.zeros_like(subOp, dtype=bool)
            br_mask[-1, :] = True
            br_mask[:, -1] = True
            br_mask &= subOp

            tl_mask = np.zeros_like(subOp, dtype=bool)
            tl_mask[0, :] = True
            tl_mask[:, 0] = True
            tl_mask &= subOp

            all_b = br_mask | tl_mask
            if not np.any(all_b):
                continue

            drop_all = int_mean - float(subL[all_b].mean())
            drop_br = (int_mean - float(subL[br_mask].mean())) if np.any(br_mask) else drop_all
            seam_drop = max(drop_all, drop_br)
            drops.append(seam_drop)

            b_split = 0.0
            if np.any(tl_mask) and np.any(br_mask):
                b_split = float(subL[tl_mask].mean() - subL[br_mask].mean())
                bevel_splits.append(b_split)

            if drop_all >= 0.14 or drop_br >= 0.15 or b_split >= 0.20:
                severe_count += 1

    if not drops:
        return {
            "faces_checked": 0,
            "mean_seam_drop": 0.0,
            "p75_seam_drop": 0.0,
            "dark_seam_face_ratio": 0.0,
            "mean_bevel_split": 0.0,
        }

    return {
        "faces_checked": len(drops),
        "mean_seam_drop": round(float(np.mean(drops)), 4),
        "p75_seam_drop": round(float(np.quantile(drops, 0.75)), 4),
        "dark_seam_face_ratio": round(float(severe_count / len(drops)), 4),
        "mean_bevel_split": round(
            float(np.mean(bevel_splits)) if bevel_splits else 0.0, 4
        ),
    }


def _score_albedo_material_fidelity(
    model: obr.LoadedModel,
    views: Mapping[str, Mapping[str, Any]],
    archetype: str,
    palette_spec: Mapping[str, Any],
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 1 (0..20): Rendered Oklab albedo fidelity, crushing check, and organic seam audit."""
    lit_rgbs: List[np.ndarray] = []
    unlit_rgbs: List[np.ndarray] = []
    for vdata in views.values():
        fg = vdata["fg_mask"]
        diff_fg = fg & (~vdata["emissive_mask"])
        sel = diff_fg if np.any(diff_fg) else fg
        if np.any(sel):
            lit_rgbs.append(vdata["rgb"][sel])
            unlit_rgbs.append(vdata["albedo_rgb"][sel])

    if not lit_rgbs:
        _add_prescription(
            prescriptions,
            code="EMPTY_RENDER",
            axis="albedo_material_fidelity",
            severity="critical",
            summary="Model rendered zero foreground pixels across all 4 studio views.",
            fix="Ensure visible cubes have valid non-transparent textures and non-zero bone scale.",
        )
        return 0.0, {"fg_pixels": 0}

    lit_all = np.concatenate(lit_rgbs, axis=0)
    unlit_all = np.concatenate(unlit_rgbs, axis=0)

    L_lit, _, _, C_lit, _ = oc.srgb_u8_to_oklab_np(lit_all)
    L_unlit, _, _, C_unlit, _ = oc.srgb_u8_to_oklab_np(unlit_all)

    l_p10, l_p50, l_p90 = [float(x) for x in np.quantile(L_lit, [0.10, 0.50, 0.90])]
    ul_p10, ul_p50, ul_p90 = [float(x) for x in np.quantile(L_unlit, [0.10, 0.50, 0.90])]
    c_p50, c_p90 = [float(x) for x in np.quantile(C_lit, [0.50, 0.90])]
    dl_lit = l_p90 - l_p10
    dl_unlit = ul_p90 - ul_p10

    grey_mud_mask = (L_lit >= 0.24) & (L_lit <= 0.68) & (C_lit < 0.045)
    grey_mud_ratio = float(grey_mud_mask.mean())

    tex_metrics_list = [
        oc.analyze_texture_image(tex.rgba[: tex.frame_height, : tex.width])
        for tex in model.textures
        if not tex.is_emissive
    ]
    micro_grain = (
        float(np.mean([t["micro_grain_std"] for t in tex_metrics_list]))
        if tex_metrics_list
        else 0.0
    )
    abs_dh = (
        float(np.mean([t["abs_dh_deg"] for t in tex_metrics_list]))
        if tex_metrics_list
        else 0.0
    )
    unique_colors = (
        max(int(t["unique_colors"]) for t in tex_metrics_list)
        if tex_metrics_list
        else 0
    )

    seam_stats = _measure_face_seam_artifacts(model)

    score = 20.0
    fam = str(palette_spec.get("family", "general"))
    min_l50 = float(palette_spec.get("min_L_p50", 0.34))
    min_l90 = float(palette_spec.get("min_L_p90", 0.58))
    min_c50 = float(palette_spec.get("min_C_p50", 0.0))
    max_mud = float(palette_spec.get("max_grey_mud_ratio", 0.70))

    # 1a. Albedo crushing & palette target check (up to -10.5 pts)
    if fam == "bright_white":
        effective_l50 = max(l_p50, ul_p50 * 0.96)
        if effective_l50 < min_l50 or grey_mud_ratio > max_mud:
            shortfall = max(0.0, min_l50 - effective_l50)
            mud_excess = max(0.0, grey_mud_ratio - max_mud)
            deduct = _clamp(shortfall * 28.0 + mud_excess * 5.0, 1.5, 10.5)
            score -= deduct
            _add_prescription(
                prescriptions,
                code="ALBEDO_CRUSHED",
                axis="albedo_material_fidelity",
                severity="critical" if deduct >= 5.0 else "major",
                summary=(
                    f"Bright white fur/feather albedo is stone-crushed: rendered L_p50={l_p50:.3f} "
                    f"(unlit {ul_p50:.3f}) vs target >= {min_l50:.2f}, grey-mud ratio={grey_mud_ratio:.2f}."
                ),
                measured={"L_p50": round(l_p50, 3), "unlit_L_p50": round(ul_p50, 3), "grey_mud_ratio": round(grey_mud_ratio, 3)},
                target={"L_p50_min": min_l50, "grey_mud_ratio_max": max_mud},
                fix="Raise primary white fur/feather base lightness to Oklab L=0.84-0.96 with clean cool shadows (L=0.70-0.78) instead of grey stone darkening.",
            )
    else:
        prior_l50 = _prior_stat(prior, "albedo_L_p50", "p50", 0.52)
        if l_p50 < min_l50:
            deduct = _clamp((min_l50 - l_p50) * 18.0, 1.0, 5.5)
            score -= deduct
            _add_prescription(
                prescriptions,
                code="ALBEDO_CRUSHED",
                axis="albedo_material_fidelity",
                severity="major",
                summary=f"Rendered median lightness L_p50={l_p50:.3f} is below expected range >= {min_l50:.2f} (corpus median {prior_l50:.2f}).",
                measured=round(l_p50, 3),
                target=round(min_l50, 3),
                fix="Lift midtone albedo lightness and brighten sunlit upper planes to restore material readability.",
            )
        if l_p90 < min_l90:
            score -= _clamp((min_l90 - l_p90) * 10.0, 0.0, 2.5)
        if fam == "warm_vivid" and c_p50 < min_c50:
            deduct = _clamp((min_c50 - c_p50) * 55.0, 0.8, 3.5)
            score -= deduct
            _add_prescription(
                prescriptions,
                code="DESATURATED_PALETTE",
                axis="albedo_material_fidelity",
                severity="minor",
                summary=f"Warm/vivid archetype chroma C_p50={c_p50:.3f} is muted below target {min_c50:.3f}.",
                measured=round(c_p50, 3),
                target=round(min_c50, 3),
                fix="Increase Oklab chroma on primary trim, embers, or gilded accents while keeping shadows cooler.",
            )

    # 1b. Dark cube-seam grid artifacts on organic & semi-organic surfaces (up to -6.0 pts)
    mean_drop = float(seam_stats["mean_seam_drop"])
    dark_ratio = float(seam_stats["dark_seam_face_ratio"])
    bevel_split = float(seam_stats["mean_bevel_split"])
    pro_seam_p75 = _prior_stat(prior, "pro_face_seam_drop", "p75", 0.05)

    if archetype in ORGANIC_ARCHETYPES:
        if (
            mean_drop >= 0.115
            or bevel_split >= 0.18
            or dark_ratio >= 0.55
        ):
            drop_pen = max(0.0, mean_drop - 0.06) * 26.0
            bevel_pen = max(0.0, bevel_split - 0.10) * 18.0
            ratio_pen = max(0.0, dark_ratio - 0.20) * 3.0
            deduct = _clamp(drop_pen + bevel_pen + ratio_pen, 1.8, 6.2)
            score -= deduct
            _add_prescription(
                prescriptions,
                code="DARK_SEAM_GRID",
                axis="albedo_material_fidelity",
                severity="critical" if deduct >= 4.0 else "major",
                summary=(
                    f"Organic {archetype} surface exhibits artificial per-cube dark seam/bevel borders: "
                    f"mean_seam_drop={mean_drop:.3f}, bevel_split={bevel_split:.3f}, affected_faces={dark_ratio:.0%}."
                ),
                measured={
                    "mean_seam_drop": mean_drop,
                    "mean_bevel_split": bevel_split,
                    "dark_seam_face_ratio": dark_ratio,
                },
                target={"mean_seam_drop_max": round(max(0.06, pro_seam_p75), 3), "mean_bevel_split_max": 0.09},
                fix="Disable per-face 1px split-bevel dark borders on organic fur/feathers/scales; paint continuous directional strokes and soft joint AO instead.",
            )
    elif archetype in SEMI_ORGANIC_ARCHETYPES:
        # Allow intentional armor/cloth 1px bevel and edge AO contrast on semi-organic rigs;
        # flag only extreme uniform dark boxes across nearly all faces.
        if mean_drop >= 0.24 and dark_ratio >= 0.75:
            deduct = _clamp(max(0.0, mean_drop - 0.20) * 14.0, 0.8, 2.5)
            score -= deduct
            _add_prescription(
                prescriptions,
                code="DARK_SEAM_GRID",
                axis="albedo_material_fidelity",
                severity="minor",
                summary=(
                    f"Per-cube bevel borders are overly dark across nearly all faces on {archetype} "
                    f"(mean_seam_drop={mean_drop:.3f}, affected_faces={dark_ratio:.0%})."
                ),
                measured={"mean_seam_drop": mean_drop, "dark_seam_face_ratio": dark_ratio},
                target={"mean_seam_drop_max": 0.20, "dark_seam_face_ratio_max": 0.70},
                fix="Keep crisp edge bevel highlights and crevice AO while avoiding solid black outlines on interior skin faces.",
            )

    # 1c. Tonal range, hand-pixeled grain, and hue-shifted shading craft (up to -4.0 pts)
    if dl_unlit < 0.18 and dl_lit < 0.22:
        score -= 2.2
        _add_prescription(
            prescriptions,
            code="LOW_TONAL_RANGE",
            axis="albedo_material_fidelity",
            severity="minor",
            summary=f"Flat shading range (unlit dL={dl_unlit:.3f}, lit dL={dl_lit:.3f}).",
            measured=round(dl_lit, 3),
            target=">= 0.25",
            fix="Expand shadow-to-highlight value ramp to dL=0.28-0.55 across primary volumes.",
        )
    if micro_grain < 0.015:
        score -= 1.2
        _add_prescription(
            prescriptions,
            code="SMOOTH_PLASTIC_TEXTURE",
            axis="albedo_material_fidelity",
            severity="minor",
            summary=f"Texture lacks hand-pixeled surface grain (micro_grain_std={micro_grain:.4f}).",
            measured=round(micro_grain, 4),
            target="0.025 - 0.120",
            fix="Add subtle pixel-level directional texture grain (fur tufts, feather barbs, forged hammer marks).",
        )
    if c_p50 >= 0.035 and abs_dh < 6.0 and fam != "bright_white":
        score -= 0.8

    score = round(_clamp(score, 0.0, 20.0), 2)
    backdrop_guard = obr.analyze_studio_backdrop_metrics(model)
    resolved_backdrop = obr.resolve_studio_backdrop(model, "auto")
    guard_expected_dark = bool(backdrop_guard.get("needs_dark_slate"))
    guard_passed = (not guard_expected_dark) or (resolved_backdrop == "dark_slate")
    backdrop_guard["resolved_backdrop"] = resolved_backdrop
    backdrop_guard["guard_passed"] = guard_passed
    if not guard_passed:
        score = round(_clamp(score - 1.0, 0.0, 20.0), 2)
        _add_prescription(
            prescriptions,
            code="BACKDROP_LUMINANCE_MISMATCH",
            axis="albedo_material_fidelity",
            severity="minor",
            summary=(
                f"High-albedo/bright-accent model (L_p50={backdrop_guard['L_p50']:.3f}, "
                f"L_p90={backdrop_guard['L_p90']:.3f}, L_p95={backdrop_guard['L_p95']:.3f}) "
                f"resolved to '{resolved_backdrop}' instead of 'dark_slate'."
            ),
            measured=backdrop_guard,
            target={"resolved_backdrop": "dark_slate"},
            fix="Trigger dark_slate studio backdrop whenever L_p50 >= 0.70, L_p90/L_p95 >= 0.88, or emissive ratio >= 0.06.",
        )

    metrics = {
        "fg_pixels": int(lit_all.shape[0]),
        "rendered_L_p10": round(l_p10, 4),
        "rendered_L_p50": round(l_p50, 4),
        "rendered_L_p90": round(l_p90, 4),
        "rendered_C_p50": round(c_p50, 4),
        "rendered_C_p90": round(c_p90, 4),
        "rendered_dL": round(dl_lit, 4),
        "unlit_L_p50": round(ul_p50, 4),
        "unlit_dL": round(dl_unlit, 4),
        "grey_mud_ratio": round(grey_mud_ratio, 4),
        "micro_grain_std": round(micro_grain, 5),
        "abs_dh_deg": round(abs_dh, 2),
        "unique_colors": unique_colors,
        "palette_family": fam,
        "seam_audit": seam_stats,
        "resolved_backdrop": resolved_backdrop,
        "backdrop_luminance_guard": backdrop_guard,
    }
    return score, metrics


def _convex_hull_area(points: Sequence[Tuple[int, int]]) -> float:
    """Andrew's monotone chain 2D convex hull area in pixel^2."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return float(len(pts))

    def cross(o: Tuple[int, int], a: Tuple[int, int], b: Tuple[int, int]) -> int:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: List[Tuple[int, int]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)

    upper: List[Tuple[int, int]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)

    hull = lower[:-1] + upper[:-1]
    if len(hull) < 3:
        return float(len(pts))
    area2 = 0
    n = len(hull)
    for i in range(n):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return 0.5 * abs(area2)


def _analyze_mask_silhouette(fg_mask: np.ndarray) -> Dict[str, float]:
    area = int(fg_mask.sum())
    if area < 4:
        return {
            "area_px": float(area),
            "bbox_fill_ratio": 0.0,
            "perimeter_complexity": 1.0,
            "concavity_ratio": 0.0,
        }
    ys, xs = np.nonzero(fg_mask)
    bbox_w = int(xs.max() - xs.min() + 1)
    bbox_h = int(ys.max() - ys.min() + 1)
    bbox_area = max(1, bbox_w * bbox_h)
    fill_ratio = float(area / bbox_area)

    pad = np.zeros((fg_mask.shape[0] + 2, fg_mask.shape[1] + 2), dtype=bool)
    pad[1:-1, 1:-1] = fg_mask
    boundary = fg_mask & (
        (~pad[:-2, 1:-1])
        | (~pad[2:, 1:-1])
        | (~pad[1:-1, :-2])
        | (~pad[1:-1, 2:])
    )
    perim_px = float(boundary.sum())
    iso_ratio = (perim_px * perim_px) / max(1.0, 4.0 * math.pi * float(area))

    by, bx = np.nonzero(boundary)
    b_pts = list(zip(bx.tolist(), by.tolist()))
    hull_area = max(float(area), _convex_hull_area(b_pts))
    concavity = _clamp(1.0 - (float(area) / hull_area), 0.0, 0.95)

    return {
        "area_px": float(area),
        "bbox_fill_ratio": round(fill_ratio, 4),
        "perimeter_complexity": round(iso_ratio, 4),
        "concavity_ratio": round(concavity, 4),
    }


def _flatten_prompt_hints(
    model_path: Union[str, Path],
    model_name: str,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]],
) -> Tuple[str, str]:
    """Return (explicit_hint_text, combined_text_with_name_and_stem)."""
    explicit = ""
    if isinstance(prompt_hints, str):
        explicit = prompt_hints
    elif isinstance(prompt_hints, Mapping):
        explicit = " ".join(f"{k} {v}" for k, v in prompt_hints.items())
    elif isinstance(prompt_hints, Sequence):
        explicit = " ".join(str(x) for x in prompt_hints)
    combined = f"{Path(model_path).stem} {model_name} {explicit}".lower().replace("-", "_")
    return explicit.lower().replace("-", "_"), combined


def _has_3layer_beveled_blade(model: obr.LoadedModel) -> bool:
    """Detect genuine 3-layer spine-to-edge cross-sectional beveling on 3D weapons."""
    if len(model.cubes) < 5:
        return False
    min_dims = sorted(
        round(
            min(
                abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate),
                abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate),
                abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate),
            ),
            2,
        )
        for c in model.cubes
    )
    # Cluster distinct thickness steps separated by >= 0.35 voxels
    levels: List[float] = []
    for d in min_dims:
        if d <= 1e-4:
            continue
        if not levels or (d - levels[-1]) >= 0.35:
            levels.append(d)
    return len(levels) >= 3 and levels[0] <= 1.25 and levels[-1] >= 1.95


def _audit_appendage_taper_and_wings(
    model: obr.LoadedModel,
    archetype: str,
    raw_data: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Measure appendage cross-sectional taper variance and wing interior void-slit / OBB gap ratio."""
    bone_cubes: Dict[int, List[obr.CubePart]] = defaultdict(list)
    for c in model.cubes:
        bone_cubes[c.bone_idx].append(c)

    children: Dict[int, List[int]] = defaultdict(list)
    for i, b in enumerate(model.bones):
        if i > 0 and b.visible and b.parent_idx >= 0:
            if any(tok in b.name.lower() for tok in _VFX_BONE_TOKENS):
                continue
            children[b.parent_idx].append(i)

    # Walk appendage chains (tail, wing, horn, antler, tentacle)
    taper_tokens = ("tail", "wing", "horn", "antler", "tentacle")
    chain_variances: List[float] = []
    chain_details: List[Dict[str, Any]] = []

    def _longest_chain(idx: int) -> List[int]:
        ch = [c for c in children.get(idx, []) if bone_cubes.get(c) or children.get(c)]
        if not ch:
            return [idx]
        best = max((_longest_chain(c) for c in ch), key=len)
        return [idx] + best

    def _chain_cross_sections(ch_ids: Sequence[int]) -> Tuple[float, float]:
        areas: List[float] = []
        widths: List[float] = []
        for idx in ch_ids:
            cs = bone_cubes[idx]
            # Primary cube in segment (largest volume) represents core limb/tail thickness
            def _vol(c: obr.CubePart) -> float:
                return (
                    (abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate) + 0.05)
                    * (abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate) + 0.05)
                    * (abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate) + 0.05)
                )
            prim = max(cs, key=_vol)
            dims = sorted([
                max(0.2, abs(prim.to_xyz[0] - prim.from_xyz[0]) + 2.0 * abs(prim.inflate)),
                max(0.2, abs(prim.to_xyz[1] - prim.from_xyz[1]) + 2.0 * abs(prim.inflate)),
                max(0.2, abs(prim.to_xyz[2] - prim.from_xyz[2]) + 2.0 * abs(prim.inflate)),
            ])
            areas.append(dims[0] * dims[1])
            widths.append(dims[1])
        tv = (max(areas) - min(areas)) / max(1e-4, max(areas))
        # Mid-segment swell relative to root/tip (teardrop plume vs straight chopstick)
        swell = max(widths) / max(1e-4, min(widths))
        return tv, swell

    for i, b in enumerate(model.bones[1:], 1):
        low = b.name.lower()
        if any(tok in low for tok in _VFX_BONE_TOKENS):
            continue
        p_low = model.bones[b.parent_idx].name.lower() if b.parent_idx > 0 else ""
        if len(children.get(i, [])) >= 3 and any(t in low for t in taper_tokens):
            for child_root in children[i]:
                ch_ids = [idx for idx in _longest_chain(child_root) if bone_cubes.get(idx)]
                if len(ch_ids) >= 3:
                    tv, swell = _chain_cross_sections(ch_ids)
                    # Penalize chopstick tails that barely swell (< 1.45x width) and return to identical base/tip width
                    eff_tv = tv if swell >= 1.45 else min(tv, 0.20)
                    chain_variances.append(eff_tv)
                    chain_details.append({
                        "root": model.bones[child_root].name,
                        "segments": len(ch_ids),
                        "taper_variance": round(eff_tv, 3),
                        "width_swell_ratio": round(swell, 3),
                    })
            continue

        if any(t in low and t not in p_low for t in taper_tokens):
            ch_ids = [idx for idx in _longest_chain(i) if bone_cubes.get(idx)]
            if len(ch_ids) >= 3:
                tv, swell = _chain_cross_sections(ch_ids)
                chain_variances.append(tv)
                chain_details.append({
                    "root": b.name,
                    "segments": len(ch_ids),
                    "taper_variance": round(tv, 3),
                    "width_swell_ratio": round(swell, 3),
                })

    # Wing interior void-slit ratio & exact OBB plank disconnection check
    wing_cubes = [
        c
        for c in model.cubes
        if not any(tok in model.bones[c.bone_idx].name.lower() for tok in _VFX_BONE_TOKENS)
        and (
            archetype == "wings"
            or any(k in model.bones[c.bone_idx].name.lower() or k in c.name.lower() for k in ("wing", "feather", "pinion"))
        )
    ]
    wing_slit_ratio = 0.0
    wing_disconnected_ratio = 0.0
    wing_evaluated = False

    if (archetype in ("wings", "dragon") or len(wing_cubes) >= 6) and len(wing_cubes) >= 4:
        wing_evaluated = True
        pos_x = [c for c in wing_cubes if 0.5 * (c.from_xyz[0] + c.to_xyz[0]) >= 0.0]
        side_cs = pos_x if len(pos_x) >= 3 else wing_cubes
        wm, _ = obr.evaluate_bone_matrices(model, None, 0.0)
        pts_per_cube: List[np.ndarray] = []
        wing_obbs: List[oc.OBB] = []
        for c in side_cs:
            inf = c.inflate
            x0, x1 = min(c.from_xyz[0], c.to_xyz[0]) - inf, max(c.from_xyz[0], c.to_xyz[0]) + inf
            y0, y1 = min(c.from_xyz[1], c.to_xyz[1]) - inf, max(c.from_xyz[1], c.to_xyz[1]) + inf
            z0, z1 = min(c.from_xyz[2], c.to_xyz[2]) - inf, max(c.from_xyz[2], c.to_xyz[2]) + inf
            half_ext = np.array([0.5 * (x1 - x0), 0.5 * (y1 - y0), 0.5 * (z1 - z0)], dtype=np.float64)
            center = np.array([0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)], dtype=np.float64)
            axes = np.eye(3, dtype=np.float64)
            rot_flag = False
            corners = np.array(
                [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
                dtype=np.float64,
            )
            if any(abs(r) > 1e-6 for r in c.rotation):
                rot_flag = True
                R = obr.euler_zyx_matrix(*c.rotation)
                orig = np.array(c.origin, dtype=np.float64)
                corners = (corners - orig) @ R.T + orig
                center = R @ (center - orig) + orig
                axes = R @ axes
            M = wm[c.bone_idx]
            R_b = M[:3, :3]
            if np.linalg.norm(R_b - np.eye(3)) > 1e-5:
                rot_flag = True
            corners = corners @ R_b.T + M[:3, 3]
            center = R_b @ center + M[:3, 3]
            axes = R_b @ axes
            # Re-orthonormalize columns in case bone has scale
            col_norms = np.linalg.norm(axes, axis=0)
            safe_norms = np.where(col_norms > 1e-6, col_norms, 1.0)
            axes = axes / safe_norms[None, :]
            half_ext = half_ext * col_norms
            pts_per_cube.append(corners)
            wing_obbs.append(
                oc.OBB(
                    name=c.name,
                    center=center,
                    axes=axes,
                    half_extents=half_ext,
                    inflate=c.inflate,
                    rotated=rot_flag,
                )
            )

        # Exact OBB wing-plank disconnection ratio: cubes whose nearest wing-neighbor OBB gap > 0.15v
        disc_cnt = 0
        for idx_a, oa in enumerate(wing_obbs):
            min_g = float("inf")
            for idx_b, ob in enumerate(wing_obbs):
                if idx_a == idx_b:
                    continue
                g = oc._obb_separation_distance(oa, ob)
                if g < min_g:
                    min_g = g
                    if min_g <= 0.15:
                        break
            if min_g > 0.15:
                disc_cnt += 1
        wing_disconnected_ratio = float(disc_cnt / max(1, len(wing_obbs)))

        all_p = np.concatenate(pts_per_cube, axis=0)
        ext = all_p.max(axis=0) - all_p.min(axis=0)
        ax_ord = np.argsort(ext)
        a1, a2 = int(ax_ord[2]), int(ax_ord[1])
        mn1, mx1 = float(all_p[:, a1].min()), float(all_p[:, a1].max())
        mn2, mx2 = float(all_p[:, a2].min()), float(all_p[:, a2].max())
        grid_n = 64
        grid = np.zeros((grid_n, grid_n), dtype=bool)
        for pts in pts_per_cube:
            u_vals = (pts[:, a1] - mn1) / max(1e-4, mx1 - mn1) * (grid_n - 1)
            v_vals = (pts[:, a2] - mn2) / max(1e-4, mx2 - mn2) * (grid_n - 1)
            u0 = int(np.clip(np.floor(u_vals.min()), 0, grid_n - 1))
            u1 = int(np.clip(np.ceil(u_vals.max()), 0, grid_n - 1))
            v0 = int(np.clip(np.floor(v_vals.min()), 0, grid_n - 1))
            v1 = int(np.clip(np.ceil(v_vals.max()), 0, grid_n - 1))
            grid[v0 : v1 + 1, u0 : u1 + 1] = True

        slit_r = np.zeros_like(grid)
        for r in range(grid_n):
            nz = np.flatnonzero(grid[r])
            if nz.size >= 2:
                slit_r[r, nz[0] : nz[-1] + 1] = ~grid[r, nz[0] : nz[-1] + 1]
        slit_c = np.zeros_like(grid)
        for c_i in range(grid_n):
            nz = np.flatnonzero(grid[:, c_i])
            if nz.size >= 2:
                slit_c[nz[0] : nz[-1] + 1, c_i] = ~grid[nz[0] : nz[-1] + 1, c_i]
        r_ratio = float(slit_r.sum() / max(1, (grid | slit_r).sum()))
        c_ratio = float(slit_c.sum() / max(1, (grid | slit_c).sum()))
        wing_slit_ratio = max(r_ratio, c_ratio)

    return {
        "evaluated_chains": len(chain_variances),
        "median_taper_variance": round(float(np.median(chain_variances)), 4) if chain_variances else None,
        "min_taper_variance": round(float(min(chain_variances)), 4) if chain_variances else None,
        "chain_details": chain_details[:8],
        "wing_evaluated": wing_evaluated,
        "wing_void_slit_ratio": round(wing_slit_ratio, 4),
        "wing_disconnected_ratio": round(wing_disconnected_ratio, 4),
    }


def _audit_prompt_semantic_structure(
    model: obr.LoadedModel,
    model_path: Union[str, Path],
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]],
) -> Dict[str, Any]:
    """Verify structural bone/part motifs match prompt semantics and detect template-clone drift."""
    explicit_text, _ = _flatten_prompt_hints(model_path, model.name, prompt_hints)
    # Derive user intent strictly from explicit prompt_hints + filename stem (not cloned internal model.name)
    intent_text = f"{Path(model_path).stem} {explicit_text}".lower().replace("-", "_")
    part_names = [b.name.lower().replace("-", "_") for b in model.bones[1:]] + [
        c.name.lower().replace("-", "_") for c in model.cubes
    ]
    part_blob = " ".join(part_names)

    mismatches: List[Dict[str, Any]] = []
    matched_motifs: List[str] = []

    for rule in _SEMANTIC_MOTIF_RULES:
        triggers = rule["triggers"]
        if not any(tr in intent_text for tr in triggers):
            continue
        req = rule["required_any"]
        min_m = int(rule.get("min_matches", 1))
        hits = [tok for tok in req if tok in part_blob]
        ok = len(hits) >= min_m
        if "min_leg_bones" in rule:
            leg_bones = sum(
                1
                for b in model.bones[1:]
                if any(k in b.name.lower() for k in ("leg", "limb", "claw", "tarsus"))
            )
            if leg_bones < int(rule["min_leg_bones"]):
                ok = False
        if ok:
            matched_motifs.append(str(rule["motif"]))
        else:
            mismatches.append(
                {
                    "motif": rule["motif"],
                    "found_tags": hits,
                    "required_any": list(req[:8]),
                    "min_matches": min_m,
                    "fix": rule["fix"],
                }
            )

    # Contradictory element clone check (e.g. frost/ice prompt carrying magma/fire/lava structural bones or internal template name)
    frost_cues = ("frost", "ice", "glacier", "blizzard", "cryo", "bang_gia", "bang")
    fire_cues = ("infernal", "magma", "lava", "ember", "pyro", "flame_dragon")
    has_frost_intent = any(k in intent_text for k in frost_cues)
    has_fire_intent = any(k in intent_text for k in fire_cues)
    internal_blob = f"{model.name.lower()} {part_blob}"
    if has_frost_intent and not has_fire_intent:
        bad_fire_bones = [
            b.name for b in model.bones[1:] if any(k in b.name.lower() for k in ("magma", "lava", "fire", "infernal"))
        ]
        if bad_fire_bones or any(k in model.name.lower() for k in ("infernal", "magma", "lava")):
            mismatches.append(
                {
                    "motif": "frost_element_clone_drift",
                    "found_tags": bad_fire_bones[:6] or [model.name],
                    "required_any": ["frost", "ice", "crystal", "glacier"],
                    "min_matches": 1,
                    "fix": "Replace cloned infernal/magma/fire bones with bespoke frost/glacier crystal geometry and ice-themed bone hierarchies.",
                }
            )
    elif has_fire_intent and not has_frost_intent:
        bad_ice_bones = [
            b.name for b in model.bones[1:] if any(k in b.name.lower() for k in ("frost", "glacier", "blizzard", "icicle"))
        ]
        if bad_ice_bones or any(k in model.name.lower() for k in ("frost", "glacier", "blizzard")):
            mismatches.append(
                {
                    "motif": "fire_element_clone_drift",
                    "found_tags": bad_ice_bones[:6] or [model.name],
                    "required_any": ["ember", "flame", "magma", "obsidian"],
                    "min_matches": 1,
                    "fix": "Replace cloned frost/ice bones with bespoke ember/flame geometry.",
                }
            )

    if explicit_text:
        if "seraph" in explicit_text or ("angel" in explicit_text and "wing" in explicit_text):
            wing_hits = [tok for tok in ("covert", "secondary", "primary", "quill", "plume", "feather") if tok in part_blob]
            thin_cnt = sum(
                1
                for c in model.cubes
                if min(
                    abs(c.to_xyz[0] - c.from_xyz[0]),
                    abs(c.to_xyz[1] - c.from_xyz[1]),
                    abs(c.to_xyz[2] - c.from_xyz[2]),
                )
                <= 0.25
            )
            if not wing_hits and thin_cnt == 0:
                mismatches.append(
                    {
                        "motif": "seraph_feathered_wings",
                        "found_tags": [],
                        "required_any": ["covert", "secondary", "primary", "feather", "alpha_cutout_planes"],
                        "min_matches": 1,
                        "fix": "Sculpt 3-tier overlapping feathered wings (coverts + secondaries + alpha-cutout primary quills).",
                    }
                )

    return {
        "checked": bool(matched_motifs or mismatches),
        "matched_motifs": matched_motifs,
        "mismatches": mismatches,
    }


def _cube_world_corners(cube: obr.CubePart, bone_mat: np.ndarray) -> np.ndarray:
    """Return 8 world-space corners of a cube under its local rotation and bone matrix."""
    inf = cube.inflate
    x0 = min(cube.from_xyz[0], cube.to_xyz[0]) - inf
    x1 = max(cube.from_xyz[0], cube.to_xyz[0]) + inf
    y0 = min(cube.from_xyz[1], cube.to_xyz[1]) - inf
    y1 = max(cube.from_xyz[1], cube.to_xyz[1]) + inf
    z0 = min(cube.from_xyz[2], cube.to_xyz[2]) - inf
    z1 = max(cube.from_xyz[2], cube.to_xyz[2]) + inf
    pts = np.array(
        [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
        dtype=np.float64,
    )
    if any(abs(r) > 1e-6 for r in cube.rotation):
        rot = obr.euler_zyx_matrix(*cube.rotation)
        orig = np.array(cube.origin, dtype=np.float64)
        pts = (pts - orig) @ rot.T + orig
    return pts @ bone_mat[:3, :3].T + bone_mat[:3, 3]


def _cube_world_obb(cube: obr.CubePart, bone_mat: np.ndarray) -> oc.OBB:
    """Build world-space OBB for a cube under its local rotation and bone matrix."""
    inf = cube.inflate
    x0 = min(cube.from_xyz[0], cube.to_xyz[0]) - inf
    x1 = max(cube.from_xyz[0], cube.to_xyz[0]) + inf
    y0 = min(cube.from_xyz[1], cube.to_xyz[1]) - inf
    y1 = max(cube.from_xyz[1], cube.to_xyz[1]) + inf
    z0 = min(cube.from_xyz[2], cube.to_xyz[2]) - inf
    z1 = max(cube.from_xyz[2], cube.to_xyz[2]) + inf
    half_ext = np.array([0.5 * (x1 - x0), 0.5 * (y1 - y0), 0.5 * (z1 - z0)], dtype=np.float64)
    center = np.array([0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)], dtype=np.float64)
    axes = np.eye(3, dtype=np.float64)
    rot_flag = False
    if any(abs(r) > 1e-6 for r in cube.rotation):
        rot_flag = True
        rot = obr.euler_zyx_matrix(*cube.rotation)
        orig = np.array(cube.origin, dtype=np.float64)
        center = rot @ (center - orig) + orig
        axes = rot @ axes
    r_b = bone_mat[:3, :3]
    if np.linalg.norm(r_b - np.eye(3)) > 1e-5:
        rot_flag = True
    center = r_b @ center + bone_mat[:3, 3]
    axes = r_b @ axes
    col_norms = np.linalg.norm(axes, axis=0)
    safe_norms = np.where(col_norms > 1e-6, col_norms, 1.0)
    axes = axes / safe_norms[None, :]
    half_ext = half_ext * col_norms
    return oc.OBB(
        name=cube.name,
        center=center,
        axes=axes,
        half_extents=half_ext,
        inflate=cube.inflate,
        rotated=rot_flag,
    )


def _audit_wingspan_to_body_ratio(
    model: obr.LoadedModel,
    archetype: str,
    model_path: Optional[Union[str, Path]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Verify winged dragon and avian boss total wingspan is >= 1.8x core body length (>= 2.0x ideal)."""
    _, combined = _flatten_prompt_hints(model_path or "", model.name, prompt_hints)
    winged_creature_cues = (
        "dragon",
        "wyvern",
        "drake",
        "phoenix",
        "avian",
        "griffin",
        "gryphon",
        "eagle",
        "hawk",
        "falcon",
        "raptor",
    )
    is_candidate = (archetype == "dragon") or any(tok in combined for tok in winged_creature_cues)
    if not is_candidate:
        return {"evaluated": False, "passed": True}

    wm, _ = obr.evaluate_bone_matrices(model, None, 0.0)
    wing_pts: List[np.ndarray] = []
    core_pts: List[np.ndarray] = []
    wing_cube_count = 0
    core_cube_count = 0

    for c in model.cubes:
        bn = model.bones[c.bone_idx].name.lower()
        cn = c.name.lower()
        if obr._is_vfx_framing_bone(bn) or any(tok in bn for tok in ("vfx", "fx_", "slash", "beam", "breath", "blizzard")):
            continue
        pts = _cube_world_corners(c, wm[c.bone_idx])
        if any(k in bn or k in cn for k in ("wing", "feather", "pinion", "membrane")):
            wing_pts.append(pts)
            wing_cube_count += 1
        elif any(k in bn for k in ("body", "torso", "chest", "belly", "pelvis", "neck", "head", "skull", "spine")):
            core_pts.append(pts)
            core_cube_count += 1

    # Exempt wingless eastern serpent dragons and wing-only cosmetic attachments without a torso.
    if wing_cube_count < 2 or core_cube_count < 2:
        return {
            "evaluated": False,
            "passed": True,
            "wing_cube_count": wing_cube_count,
            "core_cube_count": core_cube_count,
        }

    w_all = np.concatenate(wing_pts, axis=0)
    c_all = np.concatenate(core_pts, axis=0)
    wingspan_x = float(np.ptp(w_all[:, 0]))
    core_z = float(np.ptp(c_all[:, 2]))
    core_y = float(np.ptp(c_all[:, 1]))
    body_len = max(core_z, core_y * 0.75, 1.0)
    ratio = wingspan_x / body_len
    min_req = 1.80
    ideal_req = 2.00

    return {
        "evaluated": True,
        "passed": ratio >= min_req,
        "ideal": ratio >= ideal_req,
        "wingspan_voxels": round(wingspan_x, 2),
        "body_length_voxels": round(body_len, 2),
        "wingspan_to_body_ratio": round(ratio, 3),
        "target_min": min_req,
        "target_ideal": ideal_req,
    }


def _audit_anatomical_silhouette_curvature(
    model: obr.LoadedModel,
    archetype: str,
    model_path: Optional[Union[str, Path]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Audit arachnid abdomen swell, eastern serpent vertical S-coil, and kitsune tail width progression."""
    _, combined = _flatten_prompt_hints(model_path or "", model.name, prompt_hints)
    issues: List[Dict[str, Any]] = []
    details: Dict[str, Any] = {}

    is_arachnid = any(k in combined for k in ("arachnid", "spider", "nhen"))
    is_serpent = any(
        k in combined for k in ("serpent_dragon", "eastern_dragon", "celestial_serpent", "wyrm", "rong_phuong_dong")
    )
    is_kitsune = (archetype == "kitsune_fox") or ("kitsune" in combined)

    wm, _ = obr.evaluate_bone_matrices(model, None, 0.0)

    # 3a. Arachnid bulbous tapered abdomen curvature
    if is_arachnid:
        abd_segments: List[Tuple[float, float, float, float]] = []
        for c in model.cubes:
            bn = model.bones[c.bone_idx].name.lower()
            cn = c.name.lower()
            if "abdomen" not in bn and "abd_" not in cn and "abdomen" not in cn:
                continue
            if abs(c.inflate) > 0.05:
                continue
            dx = abs(c.to_xyz[0] - c.from_xyz[0])
            dy = abs(c.to_xyz[1] - c.from_xyz[1])
            dz = abs(c.to_xyz[2] - c.from_xyz[2])
            if min(dx, dy, dz) < 2.0:
                continue
            pts = _cube_world_corners(c, wm[c.bone_idx])
            z_center = float(pts[:, 2].mean())
            width_x = float(np.ptp(pts[:, 0]))
            height_y = float(np.ptp(pts[:, 1]))
            top_y = float(pts[:, 1].max())
            abd_segments.append((z_center, width_x, height_y, top_y))

        abd_segments.sort(key=lambda item: item[0])
        widths = [s[1] for s in abd_segments]
        tops = [s[3] for s in abd_segments]
        distinct_tiers: List[float] = []
        for wv in sorted(widths):
            if not distinct_tiers or (wv - distinct_tiers[-1]) >= 0.8:
                distinct_tiers.append(wv)
        w_ratio = (max(widths) / max(1e-4, min(widths))) if widths else 1.0
        has_swell_or_arch = False
        if len(abd_segments) >= 3:
            front_w = widths[0]
            front_top = tops[0]
            mid_ws = widths[1:-1]
            peak_top = max(tops[1:])
            has_swell_or_arch = bool(
                any(mw >= front_w * 0.98 for mw in mid_ws)
                or (peak_top > front_top + 0.8)
            )
        abd_ok = (
            len(abd_segments) >= 3
            and len(distinct_tiers) >= 3
            and w_ratio >= 1.35
            and has_swell_or_arch
        )
        details["arachnid_abdomen"] = {
            "primary_segments": len(abd_segments),
            "distinct_width_tiers": len(distinct_tiers),
            "width_taper_ratio": round(w_ratio, 3),
            "has_bulbous_swell_or_arch": has_swell_or_arch,
            "passed": abd_ok,
        }
        if not abd_ok:
            issues.append(
                {
                    "code": "FLAT_ARACHNID_ABDOMEN",
                    "penalty": 2.0,
                    "summary": (
                        f"Arachnid abdomen reads as a flat horizontal shoebox "
                        f"(segments={len(abd_segments)}, tiers={len(distinct_tiers)}, swell_or_arch={has_swell_or_arch})."
                    ),
                    "measured": details["arachnid_abdomen"],
                    "target": {"primary_segments_min": 3, "distinct_width_tiers_min": 3, "has_bulbous_swell_or_arch": True},
                    "fix": "Sculpt a bulbous multi-tier teardrop abdomen that swells wider/higher behind the waist and arches upward toward the spinnerets.",
                }
            )

    # 3b. Eastern serpent dragon elevated vertical S-coil curvature
    if is_serpent:
        spine_ys: List[float] = []
        all_body_xs: List[float] = []
        all_body_zs: List[float] = []
        fallback_ys: List[float] = []
        for i, b in enumerate(model.bones[1:], 1):
            low = b.name.lower()
            if obr._is_vfx_framing_bone(low) or low.startswith("ob_"):
                continue
            o_vec = np.array(b.origin, dtype=np.float64)
            w_orig = wm[i, :3, :3] @ o_vec + wm[i, :3, 3]
            if any(k in low for k in ("body", "spine", "neck", "tail", "coil", "torso")):
                all_body_xs.append(float(w_orig[0]))
                all_body_zs.append(float(w_orig[2]))
                fallback_ys.append(float(w_orig[1]))
            if any(k in low for k in ("spine", "coil", "tail")):
                spine_ys.append(float(w_orig[1]))
        use_ys = spine_ys if len(spine_ys) >= 4 else fallback_ys
        if len(use_ys) >= 4 and len(all_body_zs) >= 4:
            y_span = max(use_ys) - min(use_ys)
            horiz_span = max(
                max(all_body_zs) - min(all_body_zs),
                max(all_body_xs) - min(all_body_xs),
                1.0,
            )
            y_span_ratio = y_span / horiz_span
            serp_ok = y_span_ratio >= 0.18
            details["serpent_spine_coil"] = {
                "spine_bone_count": len(use_ys),
                "y_span_voxels": round(y_span, 2),
                "horiz_span_voxels": round(horiz_span, 2),
                "y_span_ratio": round(y_span_ratio, 4),
                "passed": serp_ok,
            }
            if not serp_ok:
                issues.append(
                    {
                        "code": "FLAT_SERPENT_POSTURE",
                        "penalty": 2.5,
                        "summary": (
                            f"Eastern serpent spine lies flat horizontally (y_span_ratio={y_span_ratio:.3f} < 0.18, "
                            f"y_span={y_span:.1f}v across {horiz_span:.1f}v length)."
                        ),
                        "measured": details["serpent_spine_coil"],
                        "target": {"y_span_ratio_min": 0.18},
                        "fix": "Elevate the eastern serpent spine into a floating vertical S-wave coil with y_span >= 18% of body length.",
                    }
                )

    # 3c. Kitsune smooth 3-stage tail width progression (no abrupt box-to-needle drop)
    if is_kitsune:
        bone_cubes: Dict[int, List[obr.CubePart]] = defaultdict(list)
        for c in model.cubes:
            bone_cubes[c.bone_idx].append(c)
        children: Dict[int, List[int]] = defaultdict(list)
        for i, b in enumerate(model.bones[1:], 1):
            if b.visible and b.parent_idx >= 0 and not obr._is_vfx_framing_bone(b.name):
                children[b.parent_idx].append(i)

        def _tail_chain(bi: int) -> List[int]:
            ch = [c for c in children.get(bi, []) if "tail" in model.bones[c].name.lower()]
            if not ch:
                return [bi]
            best = max((_tail_chain(c) for c in ch), key=len)
            return [bi] + best

        max_w_drop = 1.0
        max_a_drop = 1.0
        chains_checked = 0
        worst_chain = ""

        for i, b in enumerate(model.bones[1:], 1):
            low = b.name.lower()
            p_low = model.bones[b.parent_idx].name.lower() if b.parent_idx > 0 else ""
            if "tail" not in low or obr._is_vfx_framing_bone(low):
                continue
            # Start at each individual tail root (not the fan container)
            if len(children.get(i, [])) >= 3:
                roots = [c for c in children[i] if "tail" in model.bones[c].name.lower()]
            elif "tail" not in p_low:
                roots = [i]
            else:
                continue
            for r_idx in roots:
                chain_ids = [idx for idx in _tail_chain(r_idx) if bone_cubes.get(idx)]
                if len(chain_ids) < 2:
                    continue
                seg_widths: List[float] = []
                seg_areas: List[float] = []
                for idx in chain_ids:
                    struct_cs = [
                        c
                        for c in bone_cubes[idx]
                        if min(
                            abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate),
                            abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate),
                            abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate),
                        )
                        > 0.25
                    ]
                    if not struct_cs:
                        continue
                    prim = max(
                        struct_cs,
                        key=lambda c: (
                            (abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate))
                            * (abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate))
                            * (abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate))
                        ),
                    )
                    dims = sorted(
                        [
                            max(0.1, abs(prim.to_xyz[0] - prim.from_xyz[0]) + 2.0 * abs(prim.inflate)),
                            max(0.1, abs(prim.to_xyz[1] - prim.from_xyz[1]) + 2.0 * abs(prim.inflate)),
                            max(0.1, abs(prim.to_xyz[2] - prim.from_xyz[2]) + 2.0 * abs(prim.inflate)),
                        ]
                    )
                    seg_widths.append(dims[1])
                    seg_areas.append(dims[0] * dims[1])
                if len(seg_widths) >= 2:
                    chains_checked += 1
                    for k in range(len(seg_widths) - 1):
                        if seg_widths[k] > seg_widths[k + 1]:
                            wd = seg_widths[k] / max(1e-4, seg_widths[k + 1])
                            ad = seg_areas[k] / max(1e-4, seg_areas[k + 1])
                            if wd > max_w_drop:
                                max_w_drop = wd
                                worst_chain = model.bones[r_idx].name
                            if ad > max_a_drop:
                                max_a_drop = ad
                                if not worst_chain:
                                    worst_chain = model.bones[r_idx].name

        if chains_checked > 0:
            kitsune_ok = (max_w_drop <= 3.0) and (max_a_drop <= 5.2)
            details["kitsune_tail_progression"] = {
                "chains_checked": chains_checked,
                "max_width_drop_ratio": round(max_w_drop, 3),
                "max_area_drop_ratio": round(max_a_drop, 3),
                "worst_chain": worst_chain,
                "passed": kitsune_ok,
            }
            if not kitsune_ok:
                issues.append(
                    {
                        "code": "ABRUPT_TAIL_TAPER",
                        "penalty": 2.0,
                        "summary": (
                            f"Kitsune tail drops abruptly from wide box to narrow tip "
                            f"(max_width_drop={max_w_drop:.2f}x, max_area_drop={max_a_drop:.2f}x on '{worst_chain}')."
                        ),
                        "measured": details["kitsune_tail_progression"],
                        "target": {"max_width_drop_ratio": "<= 3.0", "max_area_drop_ratio": "<= 5.2"},
                        "fix": "Insert an intermediate tapered fur cuff segment between the plush mid-tail and narrow flame tip.",
                    }
                )

    return {
        "evaluated": bool(details),
        "passed": len(issues) == 0,
        "details": details,
        "issues": issues,
    }


def audit_hero_viewport_fill(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    clip: Optional[obr.AnimationClip] = None,
    framing: Optional[obr.FramingSpec] = None,
    yaw_deg: float = 38.0,
    pitch_deg: float = 16.0,
    size: int = 160,
) -> Dict[str, Any]:
    """Measure non-background foreground width and height span on the f01 rest frame."""
    use_clip = clip
    if use_clip is None and model.animations:
        idle_c, act_c = _pick_clips(model)
        use_clip = act_c or idle_c

    if framing is None:
        if use_clip is not None and use_clip.length > 1e-4:
            sample_times = [(i / 12.0) * use_clip.length for i in range(12)]
            yaws = [yaw_deg - 9.0, yaw_deg, yaw_deg + 9.0]
        else:
            sample_times = [0.0]
            yaws = [yaw_deg]
        use_framing = obr.compute_auto_framing(
            model, mesh, use_clip, sample_times=sample_times, yaw_samples=yaws, pitch_deg=pitch_deg
        )
    else:
        use_framing = framing

    view = _render_view_with_mask(
        model, mesh, use_clip, 0.0, yaw_deg, pitch_deg, use_framing, size=size
    )
    fg = view["fg_mask"]
    if not np.any(fg):
        return {
            "evaluated": True,
            "passed": False,
            "fg_width_ratio": 0.0,
            "fg_height_ratio": 0.0,
            "hero_span_ratio": 0.0,
            "camera_distance": round(float(use_framing.distance), 2),
        }
    ys, xs = np.nonzero(fg)
    fg_w = float((int(xs.max()) - int(xs.min()) + 1) / float(size))
    fg_h = float((int(ys.max()) - int(ys.min()) + 1) / float(size))
    hero_span = max(fg_w, fg_h)
    return {
        "evaluated": True,
        "passed": hero_span >= 0.28,
        "fg_width_ratio": round(fg_w, 4),
        "fg_height_ratio": round(fg_h, 4),
        "hero_span_ratio": round(hero_span, 4),
        "camera_distance": round(float(use_framing.distance), 2),
    }


def _score_silhouette_and_proportions(
    views: Mapping[str, Mapping[str, Any]],
    geom: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
    model: Optional[obr.LoadedModel] = None,
    model_path: Optional[Union[str, Path]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
    mesh: Optional[obr.CompiledMesh] = None,
    framing_override: Optional[obr.FramingSpec] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Axis 2 (0..20): Multi-view silhouette richness, sculptural primitives, taper/wing continuity, and prompt structure."""
    per_view: Dict[str, Dict[str, float]] = {}
    fills: List[float] = []
    complexities: List[float] = []
    concavities: List[float] = []
    for vname, vdata in views.items():
        st = _analyze_mask_silhouette(vdata["fg_mask"])
        per_view[vname] = st
        if st["area_px"] >= 4:
            fills.append(st["bbox_fill_ratio"])
            complexities.append(st["perimeter_complexity"])
            concavities.append(st["concavity_ratio"])

    mean_fill = float(np.mean(fills)) if fills else 0.0
    mean_comp = float(np.mean(complexities)) if complexities else 1.0
    mean_conc = float(np.mean(concavities)) if concavities else 0.0

    # 2a. Silhouette complexity & non-convex sculpting (0..6.5)
    target_comp = 1.9 if archetype in ("furniture_chest", "wearable_prop") else 2.8
    target_conc = 0.14 if archetype in ("furniture_chest", "wearable_prop") else 0.30
    comp_score = 3.5 * _clamp((mean_comp - 1.25) / max(0.5, target_comp - 1.25), 0.0, 1.0)
    conc_score = 3.0 * _clamp(mean_conc / max(0.10, target_conc), 0.0, 1.0)
    if mean_fill > 0.88 and archetype not in ("furniture_chest",):
        comp_score *= 0.65
        _add_prescription(
            prescriptions,
            code="BOXY_SILHOUETTE",
            axis="silhouette_and_proportions",
            severity="major",
            summary=f"Multi-view silhouette is overly rectangular (fill={mean_fill:.2f}, concavity={mean_conc:.2f}).",
            measured={"fill_ratio": round(mean_fill, 3), "concavity": round(mean_conc, 3)},
            target={"fill_ratio": "0.35 - 0.78", "concavity": f">= {target_conc:.2f}"},
            fix="Break up rectangular bounding silhouettes with tapered limbs, layered fur/feather tufts, horns, or angled armor plates.",
        )

    # 2b. 3D volume / anti-pancake check & corpus aspect ratio match (0..7.5)
    bbox = geom.get("bounding_box") or [1.0, 1.0, 1.0]
    bw = max(0.1, float(bbox[0]))
    bh = max(0.1, float(bbox[1]))
    bd = max(0.1, float(bbox[2]))
    wh = bw / bh
    dh = bd / bh

    wh_p25 = _prior_stat(prior, "aspect_w_over_h", "p25", 0.6)
    wh_p50 = _prior_stat(prior, "aspect_w_over_h", "p50", 1.0)
    wh_p75 = _prior_stat(prior, "aspect_w_over_h", "p75", 1.5)
    wh_p10 = _prior_stat(prior, "aspect_w_over_h", "p10", wh_p25 * 0.7)
    wh_p90 = _prior_stat(prior, "aspect_w_over_h", "p90", wh_p75 * 1.4)

    dh_p25 = _prior_stat(prior, "aspect_d_over_h", "p25", 0.5)
    dh_p50 = _prior_stat(prior, "aspect_d_over_h", "p50", 1.0)
    dh_p75 = _prior_stat(prior, "aspect_d_over_h", "p75", 1.6)
    dh_p10 = _prior_stat(prior, "aspect_d_over_h", "p10", dh_p25 * 0.7)
    dh_p90 = _prior_stat(prior, "aspect_d_over_h", "p90", dh_p75 * 1.4)

    def _band_score(val: float, p10: float, p25: float, p75: float, p90: float) -> float:
        if p25 <= val <= p75:
            return 1.0
        if p10 <= val < p25:
            return 0.6 + 0.4 * ((val - p10) / max(1e-4, p25 - p10))
        if p75 < val <= p90:
            return 0.6 + 0.4 * ((p90 - val) / max(1e-4, p90 - p75))
        if val < p10:
            return _clamp(0.6 * (val / max(1e-4, p10)), 0.0, 0.6)
        return _clamp(0.6 * (p90 / max(1e-4, val)), 0.0, 0.6)

    wh_match = _band_score(wh, wh_p10, wh_p25, wh_p75, wh_p90)
    dh_match = _band_score(dh, dh_p10, dh_p25, dh_p75, dh_p90)
    aspect_score = 7.5 * (0.5 * wh_match + 0.5 * dh_match)

    min_horiz_ratio = min(bw, bd) / max(bw, bd, bh)
    if archetype == "wings" and dh < 0.22:
        aspect_score = max(0.0, aspect_score - 3.5)
        _add_prescription(
            prescriptions,
            code="FLAT_SILHOUETTE",
            axis="silhouette_and_proportions",
            severity="major",
            summary=f"Wings lack 3D feather-sweep depth (D/H={dh:.2f}, depth={bd:.1f} vs span={bw:.1f}).",
            measured={"D_over_H": round(dh, 3), "depth_voxels": round(bd, 2)},
            target={"D_over_H": f"{dh_p25:.2f} - {dh_p75:.2f}"},
            fix="Sweep primary, secondary, and covert feather layers back along +Z with progressive pitch/yaw angles for sculpted 3D wing volume.",
        )
    elif archetype not in ("weapon_3d", "wings") and min_horiz_ratio < 0.14:
        aspect_score = max(0.0, aspect_score - 2.5)
        _add_prescription(
            prescriptions,
            code="FLAT_SILHOUETTE",
            axis="silhouette_and_proportions",
            severity="minor",
            summary=f"Model silhouette is overly thin on one horizontal axis (min_ratio={min_horiz_ratio:.2f}).",
            measured=round(min_horiz_ratio, 3),
            target=">= 0.20",
            fix="Add layered volume cubes along the thin axis so Side and 3/4 Iso silhouettes hold strong mass.",
        )
    elif (wh_match < 0.45 or dh_match < 0.45):
        _add_prescription(
            prescriptions,
            code="PROPORTION_MISMATCH",
            axis="silhouette_and_proportions",
            severity="minor",
            summary=(
                f"Proportions (W/H={wh:.2f}, D/H={dh:.2f}) diverge from corpus {archetype} prior "
                f"(W/H median={wh_p50:.2f}, D/H median={dh_p50:.2f})."
            ),
            measured={"W_over_H": round(wh, 3), "D_over_H": round(dh, 3)},
            target={"W_over_H_p25_p75": [round(wh_p25, 2), round(wh_p75, 2)], "D_over_H_p25_p75": [round(dh_p25, 2), round(dh_p75, 2)]},
            fix="Adjust limb/torso/appendage proportions toward the archetype silhouette envelope.",
        )

    # 2c. Sculptural cube density vs corpus archetype p50 (0..6.0)
    vis_cubes = int(geom.get("visible_cube_count") or 0)
    corpus_cubes_p50 = max(12.0, _prior_stat(prior, "cube_count", "p50", 48.0))
    cube_ratio = vis_cubes / corpus_cubes_p50
    density_score = 6.0 * _clamp(cube_ratio / 0.85, 0.0, 1.0)
    if cube_ratio < 0.65:
        _add_prescription(
            prescriptions,
            code="UNDER_DETAILED_SILHOUETTE",
            axis="silhouette_and_proportions",
            severity="major" if cube_ratio < 0.45 else "minor",
            summary=(
                f"Sculptural cube count ({vis_cubes}) is below corpus {archetype} median ({corpus_cubes_p50:.0f})."
            ),
            measured=vis_cubes,
            target=f">= {int(round(corpus_cubes_p50 * 0.8))}",
            fix="Add multi-cube anatomical tapers (ears, muzzle, shoulder fur/feathers, claws, tail plumes, trim layers) to match studio detail density.",
        )

    raw_score = comp_score + conc_score + aspect_score + density_score

    # 2d. SCULPTURAL_PRIMITIVE_CRAFT: alpha-cutout planes & inflate layering
    thin_count = int(geom.get("alpha_cutout_plane_count") or 0)
    thin_ratio = float(thin_count / max(1, vis_cubes))
    inflate_trim_count = 0
    beveled_blade = False
    if model is not None:
        inflate_trim_count = sum(1 for c in model.cubes if 0.08 <= c.inflate <= 0.65)
        if archetype == "weapon_3d":
            beveled_blade = _has_3layer_beveled_blade(model)
    else:
        inflate_trim_count = int((geom.get("inflate_stats") or {}).get("nonzero_count") or 0)

    _, combined_hint = _flatten_prompt_hints(
        model_path or "", model.name if model else "", prompt_hints
    )
    needs_thin = (archetype in _THIN_PLANE_ARCHETYPES) or any(
        tok in combined_hint for tok in _THIN_PLANE_HINT_TOKENS
    )
    needs_inflate = (archetype in _INFLATE_TRIM_ARCHETYPES) or any(
        tok in combined_hint for tok in _INFLATE_TRIM_HINT_TOKENS
    )

    sculpt_pen = 0.0
    if needs_thin and not beveled_blade:
        if thin_count == 0:
            sculpt_pen += 3.0
            _add_prescription(
                prescriptions,
                code="NO_ALPHA_CUTOUT_DETAIL",
                axis="silhouette_and_proportions",
                severity="major",
                summary=(
                    f"Zero alpha-cutout thin planes (<= 0.25v) on {archetype}; "
                    f"feathers/fur/membranes/blades read as chunky blocks."
                ),
                measured={"alpha_cutout_plane_count": 0, "thin_ratio": 0.0},
                target={"thin_ratio_min": 0.10},
                fix="Add >= 10% zero-thickness/ultra-thin (0.0-0.25v) RGBA alpha-cutout planes for feather tips, webbed wing membranes, fur ruffs, jagged capes, or 3-layer beveled blades.",
            )
        elif thin_ratio < 0.10 and thin_count < 10:
            ded = round(3.0 * (1.0 - thin_ratio / 0.10), 2)
            sculpt_pen += ded
            _add_prescription(
                prescriptions,
                code="NO_ALPHA_CUTOUT_DETAIL",
                axis="silhouette_and_proportions",
                severity="minor",
                summary=(
                    f"Low alpha-cutout plane ratio ({thin_count}/{vis_cubes} = {thin_ratio:.1%}) "
                    f"on {archetype} (target >= 10%)."
                ),
                measured={"alpha_cutout_plane_count": thin_count, "thin_ratio": round(thin_ratio, 4)},
                target={"thin_ratio_min": 0.10},
                fix="Increase alpha-cutout thin planes to >= 10% of visible parts for crisp organic/bladed silhouette filigree.",
            )

    if needs_inflate:
        if inflate_trim_count == 0:
            sculpt_pen += 3.0
            _add_prescription(
                prescriptions,
                code="NO_INFLATE_LAYERING",
                axis="silhouette_and_proportions",
                severity="major",
                summary=(
                    f"Zero positive inflate trim shells (0.15-0.50) on armored/collared {archetype}."
                ),
                measured={"inflate_trim_count": 0},
                target={"inflate_trim_count_min": 4},
                fix="Add >= 4 positive inflate trim cubes (0.15-0.50) on pauldrons, collars, armor greaves, belts, or fur cuffs for real 3D relief.",
            )
        elif inflate_trim_count < 4:
            ded = round(3.0 * (1.0 - inflate_trim_count / 4.0), 2)
            sculpt_pen += ded
            _add_prescription(
                prescriptions,
                code="NO_INFLATE_LAYERING",
                axis="silhouette_and_proportions",
                severity="minor",
                summary=(
                    f"Only {inflate_trim_count} positive inflate trim cube(s) on {archetype} (target >= 4)."
                ),
                measured={"inflate_trim_count": inflate_trim_count},
                target={"inflate_trim_count_min": 4},
                fix="Layer at least 4 positive inflate (0.15-0.50) trim shells over armor plates and collars.",
            )

    raw_score -= min(4.5, sculpt_pen)

    # 2e. APPENDAGE_TAPER_AND_MEMBRANE_CONTINUITY
    appendage_audit: Dict[str, Any] = {
        "evaluated_chains": 0,
        "median_taper_variance": None,
        "min_taper_variance": None,
        "wing_evaluated": False,
        "wing_void_slit_ratio": 0.0,
        "wing_disconnected_ratio": 0.0,
    }
    if model is not None:
        appendage_audit = _audit_appendage_taper_and_wings(model, archetype)
        med_taper = appendage_audit.get("median_taper_variance")
        if med_taper is not None and med_taper < 0.25:
            raw_score -= 2.5
            _add_prescription(
                prescriptions,
                code="UNIFORM_CRAYON_TUBES",
                axis="silhouette_and_proportions",
                severity="major",
                summary=(
                    f"Appendage chains show uniform crayon-tube cross-sections "
                    f"(median_taper_variance={med_taper:.2f} < 0.25)."
                ),
                measured={"median_taper_variance": med_taper, "chains": appendage_audit.get("chain_details", [])[:4]},
                target={"taper_variance_min": 0.25},
                fix="Sculpt progressive organic swell and tip taper (>= 25% cross-sectional variance) along tail, wing, and horn chains.",
            )
        if appendage_audit.get("wing_evaluated"):
            slit_r = float(appendage_audit.get("wing_void_slit_ratio") or 0.0)
            disc_r = float(appendage_audit.get("wing_disconnected_ratio") or 0.0)
            if slit_r >= 0.11 or disc_r >= 0.35:
                raw_score -= 3.5
                _add_prescription(
                    prescriptions,
                    code="VENETIAN_BLIND_WING_GAPS",
                    axis="silhouette_and_proportions",
                    severity="major",
                    summary=(
                        f"Wing geometry breaks into disconnected slat planks "
                        f"(void_slit_ratio={slit_r:.2f}, disconnected_cubes={disc_r:.0%})."
                    ),
                    measured={"wing_void_slit_ratio": slit_r, "wing_disconnected_ratio": disc_r},
                    target={"wing_void_slit_ratio_max": 0.08, "wing_disconnected_ratio_max": 0.20},
                    fix="Overlap covert/secondary/primary feather tiers or stretch continuous alpha-cutout wing membranes cleanly between curved phalanges.",
                )

    # 2f. PROMPT_SEMANTIC_STRUCTURE_MATCH
    semantic_audit: Dict[str, Any] = {"checked": False, "matched_motifs": [], "mismatches": []}
    if model is not None and (prompt_hints is not None or model_path is not None):
        semantic_audit = _audit_prompt_semantic_structure(model, model_path or "", prompt_hints)
        if semantic_audit["mismatches"]:
            raw_score -= 4.0
            first_mm = semantic_audit["mismatches"][0]
            _add_prescription(
                prescriptions,
                code="PROMPT_SEMANTIC_DRIFT",
                axis="silhouette_and_proportions",
                severity="critical",
                summary=(
                    f"Model structure drifts from requested motif '{first_mm['motif']}': "
                    f"found {first_mm['found_tags']}, expected tags from {first_mm['required_any']}."
                ),
                measured=semantic_audit["mismatches"],
                target={"required_motif_match": True},
                fix=str(first_mm.get("fix") or "Sculpt bespoke anatomy matching the prompt motifs instead of tint-cloning a base template."),
            )

    # 2g. Idle VFX silhouette contamination penalty when combat VFX leaks into rest/idle views
    if model is not None:
        vfx_leak_sil = _audit_vfx_leak_in_idle(model)
        if vfx_leak_sil["leak_count"] > 0:
            raw_score -= 2.5

    # 2h. WINGSPAN_TO_BODY_RATIO (winged dragons & avian bosses)
    wingspan_audit: Dict[str, Any] = {"evaluated": False, "passed": True}
    if model is not None:
        wingspan_audit = _audit_wingspan_to_body_ratio(
            model, archetype, model_path=model_path, prompt_hints=prompt_hints
        )
        if wingspan_audit.get("evaluated") and not wingspan_audit.get("passed"):
            raw_score -= 2.5
            _add_prescription(
                prescriptions,
                code="UNDERSIZED_WINGS",
                axis="silhouette_and_proportions",
                severity="major",
                summary=(
                    f"Winged {archetype} wingspan is undersized relative to body length "
                    f"(ratio={wingspan_audit['wingspan_to_body_ratio']:.2f}x < 1.80x; "
                    f"span={wingspan_audit['wingspan_voxels']:.1f}v vs body={wingspan_audit['body_length_voxels']:.1f}v)."
                ),
                measured=wingspan_audit,
                target={"wingspan_to_body_ratio_min": 1.80, "wingspan_to_body_ratio_ideal": 2.00},
                fix="Expand wing arm, hand, and tip span to >= 2.0x core body length with arched soaring posture.",
            )

    # 2i. ANATOMICAL_SILHOUETTE_CURVATURE (arachnid abdomen, serpent S-coil, kitsune tail progression)
    curvature_audit: Dict[str, Any] = {"evaluated": False, "passed": True, "details": {}, "issues": []}
    if model is not None:
        curvature_audit = _audit_anatomical_silhouette_curvature(
            model, archetype, model_path=model_path, prompt_hints=prompt_hints
        )
        for issue in curvature_audit.get("issues") or []:
            raw_score -= float(issue.get("penalty", 2.0))
            _add_prescription(
                prescriptions,
                code=str(issue["code"]),
                axis="silhouette_and_proportions",
                severity="major",
                summary=str(issue["summary"]),
                measured=issue.get("measured"),
                target=issue.get("target"),
                fix=str(issue.get("fix") or ""),
            )

    # 2j. HERO_VIEWPORT_FILL_CHECK (f01 rest-frame hero viewport span)
    viewport_fill_audit: Dict[str, Any] = {"evaluated": False, "passed": True}
    if model is not None and mesh is not None:
        viewport_fill_audit = audit_hero_viewport_fill(
            model, mesh, framing=framing_override, size=144
        )
        if viewport_fill_audit.get("evaluated") and not viewport_fill_audit.get("passed"):
            raw_score -= 1.5
            _add_prescription(
                prescriptions,
                code="TINY_VIEWPORT_FRAMING",
                axis="silhouette_and_proportions",
                severity="minor",
                summary=(
                    f"Hero occupies only {viewport_fill_audit['hero_span_ratio']:.1%} of the f01 viewport "
                    f"(w={viewport_fill_audit['fg_width_ratio']:.1%}, h={viewport_fill_audit['fg_height_ratio']:.1%}, target >= 28%)."
                ),
                measured=viewport_fill_audit,
                target={"hero_span_ratio_min": 0.28, "ideal_range": "0.58 - 0.76"},
                fix="Use 85th-percentile structural hero framing and remove distant un-hidden rest-pose outlier cubes.",
            )

    score = round(_clamp(raw_score, 0.0, 20.0), 2)
    metrics = {
        "mean_fill_ratio": round(mean_fill, 4),
        "mean_perimeter_complexity": round(mean_comp, 4),
        "mean_concavity_ratio": round(mean_conc, 4),
        "bbox": [round(bw, 2), round(bh, 2), round(bd, 2)],
        "aspect_w_over_h": round(wh, 3),
        "aspect_d_over_h": round(dh, 3),
        "corpus_aspect_w_over_h_p50": round(wh_p50, 3),
        "corpus_aspect_d_over_h_p50": round(dh_p50, 3),
        "visible_cube_count": vis_cubes,
        "corpus_cube_count_p50": round(corpus_cubes_p50, 1),
        "alpha_cutout_plane_count": thin_count,
        "alpha_cutout_plane_ratio": round(thin_ratio, 4),
        "inflate_trim_count": inflate_trim_count,
        "has_3layer_beveled_blade": beveled_blade,
        "appendage_audit": appendage_audit,
        "semantic_structure_audit": semantic_audit,
        "wingspan_to_body_audit": wingspan_audit,
        "anatomical_curvature_audit": curvature_audit,
        "hero_viewport_fill_audit": viewport_fill_audit,
        "per_view": per_view,
    }
    return score, metrics


def _compute_bone_tree_stats(model: obr.LoadedModel) -> Dict[str, Any]:
    """Compute non-hitbox bone depths, chain lengths, and limb/tail/wing segmentation."""
    children: Dict[int, List[int]] = defaultdict(list)
    vis_indices: List[int] = []
    for idx, b in enumerate(model.bones):
        if idx == 0:
            continue
        low = b.name.lower()
        if not b.visible or any(tok in low for tok in _VFX_BONE_TOKENS):
            continue
        vis_indices.append(idx)
        if b.parent_idx >= 0:
            children[b.parent_idx].append(idx)

    depths: Dict[int, int] = {0: 0}
    for idx in range(1, len(model.bones)):
        p = model.bones[idx].parent_idx
        depths[idx] = depths.get(p, 0) + 1

    # Find structural appendage roots (leg, arm, tail, wing, neck, spine, fin)
    appendage_chain_lens: Dict[str, int] = {}
    vis_set = set(vis_indices)

    def _subtree_max_depth(b_idx: int) -> int:
        ch = [c for c in children.get(b_idx, []) if c in vis_set]
        if not ch:
            return 1
        return 1 + max(_subtree_max_depth(c) for c in ch)

    for idx in vis_indices:
        b = model.bones[idx]
        low = b.name.lower()
        p_low = model.bones[b.parent_idx].name.lower() if b.parent_idx > 0 else ""
        for tok in _CHAIN_BONE_TOKENS:
            if tok in low and tok not in p_low:
                appendage_chain_lens[b.name] = _subtree_max_depth(idx)
                break

    vis_depths = [depths[i] for i in vis_indices]
    max_depth = max(vis_depths) if vis_depths else 0
    rot_bones = sum(
        1 for i in vis_indices if any(abs(r) > 1e-4 for r in model.bones[i].rotation)
    )
    rot_bone_ratio = float(rot_bones / max(1, len(vis_indices)))

    single_seg_limbs = [
        name
        for name, clen in appendage_chain_lens.items()
        if clen <= 1 and any(k in name.lower() for k in ("leg", "arm", "wing", "tail", "neck"))
    ]
    max_appendage_chain = max(appendage_chain_lens.values()) if appendage_chain_lens else 0

    return {
        "visible_structural_bones": len(vis_indices),
        "max_structural_depth": max_depth,
        "rotated_bone_count": rot_bones,
        "rotated_bone_ratio": round(rot_bone_ratio, 4),
        "appendage_chains": appendage_chain_lens,
        "max_appendage_chain": max_appendage_chain,
        "single_segment_appendages": single_seg_limbs,
        "children_map": children,
        "visible_indices": vis_indices,
    }


def _audit_facial_and_focal_craft(
    model: obr.LoadedModel,
    views: Mapping[str, Mapping[str, Any]],
    archetype: str,
) -> Dict[str, Any]:
    """Inspect head/face subtree sculpting depth, front-view eye contrast, and focal detail."""
    if archetype not in _FACE_CRAFT_ARCHETYPES:
        return {"evaluated": False, "passed": True}

    head_roots: Set[int] = set()
    for i, b in enumerate(model.bones[1:], 1):
        low = b.name.lower()
        if any(tok in low for tok in _VFX_BONE_TOKENS):
            continue
        if any(k in low for k in ("head", "skull", "face", "cranium", "helmet", "kabuto")):
            head_roots.add(i)

    if not head_roots:
        return {
            "evaluated": True,
            "passed": False,
            "head_part_count": 0,
            "front_eye_contrast": 0.0,
            "has_focal_highlight": False,
            "has_front_sculpt_depth": False,
            "reason": "no_head_bone",
        }

    head_subtree = set(head_roots)
    changed = True
    while changed:
        changed = False
        for i, b in enumerate(model.bones[1:], 1):
            if i in head_subtree:
                continue
            if any(tok in b.name.lower() for tok in _VFX_BONE_TOKENS):
                continue
            if b.parent_idx in head_subtree:
                head_subtree.add(i)
                changed = True

    head_cubes = [c for c in model.cubes if c.bone_idx in head_subtree]
    head_part_count = len(head_cubes)

    # Check front-view facial contrast & specular catchlight / emissive iris discipline
    front_view = views.get("front") or {}
    bone_buf = front_view.get("bone_id_buf")
    front_eye_contrast = 0.0
    has_focal_highlight = False
    head_px_count = 0

    if isinstance(bone_buf, np.ndarray) and bone_buf.size > 0:
        head_mask = np.isin(bone_buf, list(head_subtree)) & front_view["fg_mask"]
        head_px_count = int(head_mask.sum())
        if head_px_count >= 12:
            head_rgb = front_view["rgb"][head_mask]
            L_h, _, _, C_h, _ = oc.srgb_u8_to_oklab_np(head_rgb)
            q04, q50, q96 = [float(v) for v in np.quantile(L_h, [0.04, 0.50, 0.96])]
            front_eye_contrast = max(q96 - q04, q96 - q50, q50 - q04)
            # Crisp catchlight (small bright highlight cluster) OR selective emissive iris
            em_head = head_mask & front_view["emissive_mask"]
            em_ratio = float(em_head.sum() / max(1, head_px_count))
            bright_catch = float(((L_h >= 0.88) & (L_h >= q50 + 0.14)).mean())
            dark_pupil = float(((L_h <= 0.25) & (q50 - L_h >= 0.20)).mean())
            has_focal_highlight = bool(
                (0.002 <= em_ratio <= 0.35)
                or (0.003 <= bright_catch <= 0.30)
                or (dark_pupil >= 0.005 and front_eye_contrast >= 0.30)
            )

    # Check genuine facial sculpt depth (parts protruding in front of or framing cranium)
    has_front_sculpt_depth = False
    if head_part_count >= 5:
        # Measure distinct Z-front positions & distinct part roles
        front_zs = sorted(
            round(min(c.from_xyz[2], c.to_xyz[2]), 1) for c in head_cubes
        )
        z_span = (front_zs[-1] - front_zs[0]) if len(front_zs) >= 2 else 0.0
        distinct_z_layers = 0
        last_z: Optional[float] = None
        for zv in front_zs:
            if last_z is None or abs(zv - last_z) >= 0.45:
                distinct_z_layers += 1
                last_z = zv
        # Also verify facial sub-parts aren't purely 1 cube + crown horns
        crown_only_tokens = ("crown", "horn", "spike", "halo", "antler")
        non_crown_head_cubes = [
            c
            for c in head_cubes
            if not any(tok in c.name.lower() for tok in crown_only_tokens)
        ]
        has_front_sculpt_depth = (
            len(non_crown_head_cubes) >= 4
            and distinct_z_layers >= 3
            and z_span >= 1.5
        )

    passed = (
        head_part_count >= 5
        and front_eye_contrast >= 0.25
        and (has_focal_highlight or head_px_count < 12)
        and has_front_sculpt_depth
    )
    reason = ""
    if not passed:
        reasons = []
        if head_part_count < 5:
            reasons.append(f"head_parts={head_part_count}<5")
        if front_eye_contrast < 0.25:
            reasons.append(f"eye_contrast={front_eye_contrast:.2f}<0.25")
        if not has_focal_highlight and head_px_count >= 12:
            reasons.append("no_eye_catchlight_or_iris")
        if not has_front_sculpt_depth:
            reasons.append("flat_unsculpted_face_box")
        reason = ", ".join(reasons)

    return {
        "evaluated": True,
        "passed": passed,
        "head_part_count": head_part_count,
        "head_front_pixels": head_px_count,
        "front_eye_contrast": round(front_eye_contrast, 4),
        "has_focal_highlight": has_focal_highlight,
        "has_front_sculpt_depth": has_front_sculpt_depth,
        "reason": reason,
    }


def _score_articulation_and_rest_pose(
    model: obr.LoadedModel,
    geom: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
    views: Optional[Mapping[str, Mapping[str, Any]]] = None,
    clean_skin_audit: Optional[Mapping[str, Any]] = None,
) -> Tuple[float, Dict[str, Any], Dict[str, Any]]:
    """Axis 3 (0..15): Bone chain depth, resting rotation diversity, anatomical rig depth, and facial craft."""
    tree = _compute_bone_tree_stats(model)
    vis_bones = int(tree["visible_structural_bones"])
    max_depth = int(tree["max_structural_depth"])
    rot_cube_ratio = float(geom.get("rotated_cube_ratio") or 0.0)
    rot_bone_ratio = float(tree["rotated_bone_ratio"])
    unique_rots = int(geom.get("unique_rotations_count") or 0)
    single_seg = list(tree["single_segment_appendages"])
    max_app_chain = int(tree["max_appendage_chain"])

    # 3a. Bone chain depth & limb/tail/wing segmentation (0..4.5)
    min_depth_req = int(prior.get("min_depth_expectation") or (3 if archetype in ARTICULATED_CREATURE_ARCHETYPES else 2))
    depth_score = 3.0 * _clamp(max_depth / max(1.0, float(min_depth_req)), 0.0, 1.0)
    if archetype in ARTICULATED_CREATURE_ARCHETYPES:
        if max_app_chain >= 3 and not single_seg:
            seg_score = 1.5
        elif max_app_chain >= 2:
            seg_score = 0.85 if single_seg else 1.2
        else:
            seg_score = 0.2
        if single_seg:
            _add_prescription(
                prescriptions,
                code="SHALLOW_LIMB_CHAIN",
                axis="articulation_and_rest_pose",
                severity="major" if len(single_seg) >= 3 else "minor",
                summary=(
                    f"Single-bone straight appendages detected ({', '.join(single_seg[:6])}); "
                    f"max appendage chain={max_app_chain}."
                ),
                measured={"single_segment_bones": single_seg[:8], "max_appendage_chain": max_app_chain},
                target=">= 2-3 segments per limb/tail/wing (thigh->shin->paw, base->mid->tip)",
                fix="Split 1-bone straight legs/tails/wings into articulated multi-segment chains (e.g. thigh->calf->paw, tail_base->tail_mid->tail_tip).",
            )
    else:
        seg_score = 1.5
    chain_score = depth_score + seg_score

    # 3b. Resting rotation diversity (0..6.5)
    eff_rot_ratio = max(rot_cube_ratio, rot_bone_ratio)
    eff_unique_rots = unique_rots
    if (
        clean_skin_audit is not None
        and int(clean_skin_audit.get("exterior_cube_jam_pairs", 1)) == 0
        and int(geom.get("coplanar_zfight_pairs") or 0) == 0
        and float(clean_skin_audit.get("clean_skin_score") or 0.0) >= 90.0
    ):
        n_struct_c = max(1, int(clean_skin_audit.get("structural_cube_count") or 1))
        inflate_shell_ratio = float(clean_skin_audit.get("inflate_shell_pct") or 0.0) / 100.0
        thin_plane_ratio = float(clean_skin_audit.get("thin_plane_count") or 0) / float(n_struct_c)
        eff_clean_art = max(
            eff_rot_ratio,
            rot_bone_ratio * 1.15 + inflate_shell_ratio * 0.85 + thin_plane_ratio * 1.10,
        )
        eff_rot_ratio = eff_clean_art
        if eff_clean_art >= 0.12:
            eff_unique_rots = max(eff_unique_rots, int(round(eff_clean_art * 16.0)))
    corpus_rot_p50 = max(0.18, _prior_stat(prior, "rotated_cube_ratio", "p50", 0.42))
    target_rot = 0.18 if archetype == "furniture_chest" else min(0.40, corpus_rot_p50)

    if eff_rot_ratio < 0.04:
        rot_score = 0.0
        _add_prescription(
            prescriptions,
            code="RIGID_REST_POSE",
            axis="articulation_and_rest_pose",
            severity="critical",
            summary=(
                f"Zero resting rotation diversity: rotated_cube_ratio={rot_cube_ratio:.2f}, "
                f"rotated_bone_ratio={rot_bone_ratio:.2f} (corpus median={corpus_rot_p50:.2f})."
            ),
            measured={
                "rotated_cube_ratio": rot_cube_ratio,
                "rotated_bone_ratio": rot_bone_ratio,
                "unique_rotations_count": unique_rots,
            },
            target={"effective_rotated_ratio_min": round(target_rot, 2)},
            fix="Introduce natural rest-pose angles across cubes and bones (angled ears, curved tail arcs, swept wings, canted haunches, beveled armor plates) instead of 0-degree axis-aligned blocks.",
        )
    else:
        rot_score = 5.5 * _clamp(eff_rot_ratio / max(0.10, target_rot), 0.0, 1.0)
        rot_score += 1.0 * _clamp(eff_unique_rots / 6.0, 0.0, 1.0)
        if eff_rot_ratio < target_rot * 0.55:
            _add_prescription(
                prescriptions,
                code="LOW_ROTATION_DIVERSITY",
                axis="articulation_and_rest_pose",
                severity="minor",
                summary=f"Low resting rotation ratio ({eff_rot_ratio:.2f}) vs corpus {archetype} median ({corpus_rot_p50:.2f}).",
                measured=round(eff_rot_ratio, 3),
                target=round(target_rot, 2),
                fix="Angle secondary silhouette parts (feathers, fur tufts, pauldrons, blades) in rest pose.",
            )

    # 3c. Anatomical bone count vs corpus p50 (0..4.0)
    corpus_bones_p50 = max(2.0, _prior_stat(prior, "bone_count", "p50", 16.0))
    bone_ratio = vis_bones / corpus_bones_p50
    bone_score = 4.0 * _clamp(bone_ratio / 0.85, 0.0, 1.0)
    if archetype in ARTICULATED_CREATURE_ARCHETYPES and bone_ratio < 0.65:
        _add_prescription(
            prescriptions,
            code="UNDER_ARTICULATED_RIG",
            axis="articulation_and_rest_pose",
            severity="minor",
            summary=f"Structural bone count ({vis_bones}) is below corpus {archetype} median ({corpus_bones_p50:.0f}).",
            measured=vis_bones,
            target=f">= {int(round(corpus_bones_p50 * 0.8))}",
            fix="Add hierarchical sub-bones for neck/head, ears/jaw, multi-segment limbs, and segmented tail/wing tips.",
        )

    raw_score = chain_score + rot_score + bone_score

    # 3c-2. Structural joint socket cohesion discipline (un-socketed floating rigs break in rest & bend)
    gap_audit = geom.get("joint_air_gap_audit") or {}
    pc_total = int(gap_audit.get("parent_child_pairs") or 0)
    air_gaps_cnt = int(gap_audit.get("air_gap_pairs") or 0)
    max_j_gap = float(gap_audit.get("max_joint_gap_voxels") or 0.0)
    sock_hinges = int(geom.get("socket_hinge_pairs") or 0)
    if pc_total >= 4 and air_gaps_cnt >= 3:
        gap_ratio = float(air_gaps_cnt / float(pc_total))
        if gap_ratio > 0.15:
            sev_extra = 1.5 if (max_j_gap >= 0.70 and sock_hinges == 0) else 0.0
            raw_score -= min(5.5, gap_ratio * 6.0 + sev_extra)

    # 3d. FACIAL_AND_FOCAL_CRAFT (creatures & bosses)
    face_audit: Dict[str, Any] = {"evaluated": False, "passed": True}
    if views is not None:
        face_audit = _audit_facial_and_focal_craft(model, views, archetype)
        if face_audit.get("evaluated") and not face_audit.get("passed"):
            raw_score -= 3.5
            _add_prescription(
                prescriptions,
                code="FLAT_UNEXPRESSIVE_FACE",
                axis="articulation_and_rest_pose",
                severity="major",
                summary=(
                    f"Head/face subtree lacks sculpted depth or eye focal craft "
                    f"({face_audit.get('reason')})."
                ),
                measured=face_audit,
                target={"head_part_count_min": 5, "front_eye_contrast_min": 0.25, "front_sculpt_depth": True},
                fix="Sculpt >= 5 head parts (recessed eye sockets, brow overhang, snout/visor/jaw, cheek tufts/ears) with front-view eye contrast >= 0.25 and crisp catchlight/iris discipline.",
            )

    score = round(_clamp(raw_score, 0.0, 15.0), 2)
    metrics = {
        "visible_structural_bones": vis_bones,
        "corpus_bone_count_p50": round(corpus_bones_p50, 1),
        "max_structural_depth": max_depth,
        "rotated_cube_ratio": round(rot_cube_ratio, 4),
        "rotated_bone_ratio": round(rot_bone_ratio, 4),
        "effective_rotated_ratio": round(eff_rot_ratio, 4),
        "corpus_rotated_cube_ratio_p50": round(corpus_rot_p50, 4),
        "unique_rotations_count": unique_rots,
        "max_appendage_chain": max_app_chain,
        "single_segment_appendages": single_seg,
        "facial_craft_audit": face_audit,
    }
    return score, metrics, tree


def _pick_clips(model: obr.LoadedModel) -> Tuple[Optional[obr.AnimationClip], Optional[obr.AnimationClip]]:
    if not model.animations:
        return None, None
    idle_clip = None
    action_clip = None
    for name, clip in model.animations.items():
        low = name.lower()
        if "idle" in low or "wait" in low or "stand" in low:
            idle_clip = clip
            break
    for kw in ("attack", "slash", "strike", "bite", "cast", "skill", "slam", "roar", "walk", "run", "fly", "swim"):
        for name, clip in model.animations.items():
            if clip is idle_clip:
                continue
            if kw in name.lower():
                action_clip = clip
                break
        if action_clip is not None:
            break
    if idle_clip is None:
        idle_clip = next(iter(model.animations.values()))
    if action_clip is None:
        for clip in model.animations.values():
            if clip is not idle_clip:
                action_clip = clip
                break
    return idle_clip, action_clip


def _sample_clip_bone_tracks(
    model: obr.LoadedModel,
    clip: obr.AnimationClip,
    n_frames: int = 36,
) -> Dict[str, Any]:
    """Evaluate local rotation/position/scale tracks for every bone over n_frames."""
    n_bones = len(model.bones)
    rot_tracks = np.zeros((n_bones, n_frames, 3), dtype=np.float64)
    pos_tracks = np.zeros((n_bones, n_frames, 3), dtype=np.float64)
    scale_tracks = np.ones((n_bones, n_frames, 3), dtype=np.float64)
    driven_mask = np.zeros(n_bones, dtype=bool)

    clip_len = max(1e-4, float(clip.length))
    is_loop = clip.loop == "loop"
    zero_v = np.zeros(3, dtype=np.float64)
    one_v = np.ones(3, dtype=np.float64)

    times = [(i / float(max(1, n_frames))) * clip_len for i in range(n_frames)]
    kf_counts: List[int] = []
    interp_counter: Counter[str] = Counter()

    for b_idx, bone in enumerate(model.bones):
        if b_idx == 0:
            continue
        am = clip.animators_by_uuid.get(bone.uuid)
        if am is None:
            am = clip.animators_by_name.get(bone.name)
        if am is None:
            continue
        driven_mask[b_idx] = True
        for ch_name, kfs in am.channels.items():
            kf_counts.append(len(kfs))
            for kf in kfs:
                interp_counter[str(kf.interpolation).lower()] += 1
        for fi, t in enumerate(times):
            if "rotation" in am.channels:
                rot_tracks[b_idx, fi] = obr._eval_channel(
                    am.channels["rotation"], t, clip_len, is_loop, zero_v
                )
            if "position" in am.channels:
                pos_tracks[b_idx, fi] = obr._eval_channel(
                    am.channels["position"], t, clip_len, is_loop, zero_v
                )
            if "scale" in am.channels:
                scale_tracks[b_idx, fi] = obr._eval_channel(
                    am.channels["scale"], t, clip_len, is_loop, one_v
                )

    return {
        "times": times,
        "rot_tracks": rot_tracks,
        "pos_tracks": pos_tracks,
        "scale_tracks": scale_tracks,
        "driven_mask": driven_mask,
        "kf_counts": kf_counts,
        "interp_counter": interp_counter,
        "clip_len": clip_len,
    }


def _cross_corr_phase_lag(parent_sig: np.ndarray, child_sig: np.ndarray) -> Tuple[int, float]:
    """Return (best_lag_frames, correlation) for parent -> child follow-through lag."""
    n = len(parent_sig)
    if n < 6:
        return 0, 0.0
    p = parent_sig - parent_sig.mean()
    c = child_sig - child_sig.mean()
    pn = float(np.linalg.norm(p))
    cn = float(np.linalg.norm(c))
    if pn < 1e-4 or cn < 1e-4:
        return 0, 0.0
    p /= pn
    c /= cn
    max_lag = max(1, n // 3)
    best_lag = 0
    best_corr = -2.0
    for lag in range(0, max_lag + 1):
        shifted = np.roll(c, -lag)
        corr = abs(float(np.dot(p, shifted)))
        if corr > best_corr + 1e-6:
            best_corr = corr
            best_lag = lag
    return best_lag, best_corr


def _audit_weapon_self_clip_in_attack(
    model: obr.LoadedModel,
    archetype: str,
    action_clip: Optional[obr.AnimationClip],
    model_path: Optional[Union[str, Path]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Sample weapon OBB vs head/helmet OBB across attack frames to detect self-clipping swings."""
    _, combined = _flatten_prompt_hints(model_path or "", model.name, prompt_hints)
    armed_boss_cues = (
        "samurai",
        "shogun",
        "sovereign",
        "knight",
        "reaper",
        "wraith",
        "paladin",
        "warrior",
        "boss",
    )
    if action_clip is None or action_clip.length <= 1e-4:
        return {"evaluated": False, "passed": True, "clipping_frames": 0, "max_penetration_voxels": 0.0}
    if archetype not in ("biped_boss", "wraith") and not any(tok in combined for tok in armed_boss_cues):
        return {"evaluated": False, "passed": True, "clipping_frames": 0, "max_penetration_voxels": 0.0}

    head_tokens = ("head", "kabuto", "helmet", "helm", "skull", "face", "crown", "maedate", "menpo", "shikoro", "hood")
    weapon_tokens = ("katana", "sword", "blade", "weapon", "scythe", "axe", "halberd", "spear", "glaive", "lance", "hammer", "nodachi", "wakizashi")
    weapon_exempt = ("vfx", "slash", "saya", "scabbard", "sheath", "holster")

    head_cubes: List[obr.CubePart] = []
    weapon_cubes: List[obr.CubePart] = []
    for c in model.cubes:
        bn = model.bones[c.bone_idx].name.lower()
        cn = c.name.lower()
        if obr._is_vfx_framing_bone(bn) or any(tok in bn for tok in ("vfx", "fx_", "slash")):
            continue
        if any(tok in bn or tok in cn for tok in head_tokens):
            head_cubes.append(c)
        elif any(tok in bn or tok in cn for tok in weapon_tokens) and not any(ex in bn or ex in cn for ex in weapon_exempt):
            weapon_cubes.append(c)

    if not head_cubes or not weapon_cubes:
        return {
            "evaluated": False,
            "passed": True,
            "head_cube_count": len(head_cubes),
            "weapon_cube_count": len(weapon_cubes),
            "clipping_frames": 0,
            "max_penetration_voxels": 0.0,
        }

    n_samples = 24
    clipping_frames = 0
    max_pen = 0.0
    worst_pair: Optional[Tuple[str, str]] = None
    worst_time = 0.0

    for fi in range(n_samples):
        t = (fi / float(n_samples)) * action_clip.length
        wm, am = obr.evaluate_bone_matrices(model, action_clip, t)
        h_obbs = [_cube_world_obb(c, wm[c.bone_idx]) for c in head_cubes if am[c.bone_idx]]
        w_obbs = [_cube_world_obb(c, wm[c.bone_idx]) for c in weapon_cubes if am[c.bone_idx]]
        if not h_obbs or not w_obbs:
            continue
        frame_pen = 0.0
        frame_pair: Optional[Tuple[str, str]] = None
        for ho in h_obbs:
            for wo in w_obbs:
                pen = oc._sat_penetration_depth(ho, wo)
                if pen > frame_pen:
                    frame_pen = pen
                    frame_pair = (ho.name, wo.name)
        if frame_pen >= 0.20:
            clipping_frames += 1
        if frame_pen > max_pen:
            max_pen = frame_pen
            worst_pair = frame_pair
            worst_time = t

    passed = clipping_frames == 0
    return {
        "evaluated": True,
        "passed": passed,
        "clip": action_clip.name,
        "sampled_frames": n_samples,
        "clipping_frames": clipping_frames,
        "max_penetration_voxels": round(max_pen, 3),
        "worst_pair": list(worst_pair) if worst_pair else None,
        "worst_time_sec": round(worst_time, 3),
    }


def _score_animation_fluidity_and_physics(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    tree: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
    anim_frames: int = 36,
    model_path: Optional[Union[str, Path]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Axis 4 (0..20): Pelvis weight-shift, chain phase-lag, velocity dynamics, ground discipline."""
    if not model.animations:
        if archetype in ("weapon_3d", "crop_plant", "furniture_chest", "wearable_prop"):
            _add_prescription(
                prescriptions,
                code="NO_ANIMATIONS",
                axis="animation_fluidity_and_physics",
                severity="minor",
                summary="Model has 0 keyframe animation clips.",
                measured=0,
                target=">= 1 subtle idle/action clip",
                fix="Add subtle idle sway/pulse and primary action animation clips.",
            )
            return 6.0, {"animation_count": 0}
        _add_prescription(
            prescriptions,
            code="NO_ANIMATIONS",
            axis="animation_fluidity_and_physics",
            severity="critical",
            summary=f"Animated {archetype} model has 0 animation clips.",
            measured=0,
            target=">= 4 clips (idle, walk, attack, death)",
            fix="Author multi-bone keyframe clips for idle, walk/move, attack/skill, and death.",
        )
        return 0.0, {"animation_count": 0}

    idle_clip, action_clip = _pick_clips(model)
    n_frames = max(16, int(anim_frames))
    idle_data = _sample_clip_bone_tracks(model, idle_clip, n_frames) if idle_clip else None
    action_data = _sample_clip_bone_tracks(model, action_clip, n_frames) if action_clip else None
    primary_data = action_data or idle_data

    vis_indices: List[int] = list(tree["visible_indices"])
    vis_set = set(vis_indices)
    n_vis_bones = max(1, len(vis_indices))

    driven_any = np.zeros(len(model.bones), dtype=bool)
    for d in (idle_data, action_data):
        if d is not None:
            driven_any |= d["driven_mask"]
    driven_structural = sum(1 for i in vis_indices if driven_any[i])
    anim_bone_ratio = float(driven_structural / n_vis_bones)

    # 4a. Pelvis / root weight-shift score (0..5.0)
    pelvis_idx = -1
    for i in vis_indices:
        low = model.bones[i].name.lower()
        if any(tok in low for tok in _PELVIS_BONE_TOKENS):
            if pelvis_idx < 0 or (low in ("body", "torso", "pelvis", "hips")):
                pelvis_idx = i
                if low in ("body", "torso", "pelvis"):
                    break
    if pelvis_idx < 0 and vis_indices:
        pelvis_idx = vis_indices[0]

    pelvis_pos_amp_idle = 0.0
    pelvis_rot_amp_idle = 0.0
    pelvis_pos_amp_atk = 0.0
    pelvis_rot_amp_atk = 0.0
    pelvis_horiz_amp = 0.0

    if pelvis_idx > 0:
        if idle_data is not None:
            p_idle = idle_data["pos_tracks"][pelvis_idx]
            r_idle = idle_data["rot_tracks"][pelvis_idx]
            pelvis_pos_amp_idle = float(np.linalg.norm(p_idle.max(axis=0) - p_idle.min(axis=0)))
            pelvis_rot_amp_idle = float(np.linalg.norm(r_idle.max(axis=0) - r_idle.min(axis=0)))
            pelvis_horiz_amp = max(
                pelvis_horiz_amp,
                float(math.hypot(float(np.ptp(p_idle[:, 0])), float(np.ptp(p_idle[:, 2])))),
            )
        if action_data is not None:
            p_atk = action_data["pos_tracks"][pelvis_idx]
            r_atk = action_data["rot_tracks"][pelvis_idx]
            pelvis_pos_amp_atk = float(np.linalg.norm(p_atk.max(axis=0) - p_atk.min(axis=0)))
            pelvis_rot_amp_atk = float(np.linalg.norm(r_atk.max(axis=0) - r_atk.min(axis=0)))
            pelvis_horiz_amp = max(
                pelvis_horiz_amp,
                float(math.hypot(float(np.ptp(p_atk[:, 0])), float(np.ptp(p_atk[:, 2])))),
            )

    total_pelvis_pos = max(pelvis_pos_amp_idle, pelvis_pos_amp_atk)
    total_pelvis_rot = max(pelvis_rot_amp_idle, pelvis_rot_amp_atk)

    if archetype in CREATURE_PELVIS_ARCHETYPES:
        if total_pelvis_pos < 0.15 and total_pelvis_rot < 1.5:
            pelvis_score = 0.0
            _add_prescription(
                prescriptions,
                code="FROZEN_PELVIS",
                axis="animation_fluidity_and_physics",
                severity="major",
                summary="Root/pelvis bone is frozen across idle and action clips (zero weight-shift or body sway).",
                measured={"pos_amp": round(total_pelvis_pos, 3), "rot_amp_deg": round(total_pelvis_rot, 2)},
                target={"pos_amp": ">= 0.5 voxels", "rot_amp_deg": ">= 6 deg"},
                fix="Animate body/pelvis breathing bob, subtle lateral weight shift, and lunge pitch/recoil during attacks.",
            )
        else:
            pos_s = _clamp(total_pelvis_pos / 1.8, 0.0, 1.0)
            rot_s = _clamp(total_pelvis_rot / 14.0, 0.0, 1.0)
            idle_s = 1.0 if (pelvis_pos_amp_idle >= 0.3 and pelvis_rot_amp_idle >= 2.5) else (
                0.55 if (pelvis_pos_amp_idle >= 0.25 or pelvis_rot_amp_idle >= 2.0) else 0.2
            )
            horiz_bonus = 0.6 if pelvis_horiz_amp >= 0.4 else 0.0
            pelvis_score = _clamp(2.2 * pos_s + 1.5 * rot_s + 0.9 * idle_s + horiz_bonus, 0.0, 5.0)
    else:
        # Stationary-mount/handheld/furniture archetypes: measure primary active bone motion
        max_bone_pos = 0.0
        max_bone_rot = 0.0
        for d in (idle_data, action_data):
            if d is None:
                continue
            for bi in vis_indices:
                p_tr = d["pos_tracks"][bi]
                r_tr = d["rot_tracks"][bi]
                max_bone_pos = max(max_bone_pos, float(np.linalg.norm(p_tr.max(axis=0) - p_tr.min(axis=0))))
                max_bone_rot = max(max_bone_rot, float(np.linalg.norm(r_tr.max(axis=0) - r_tr.min(axis=0))))
        if max_bone_pos < 0.15 and max_bone_rot < 2.0:
            pelvis_score = 0.5
            _add_prescription(
                prescriptions,
                code="FROZEN_PELVIS",
                axis="animation_fluidity_and_physics",
                severity="minor",
                summary=f"Primary {archetype} rig exhibits near-zero motion across clips.",
                measured={"max_pos_amp": round(max_bone_pos, 3), "max_rot_amp_deg": round(max_bone_rot, 2)},
                target={"max_rot_amp_deg": ">= 10 deg"},
                fix="Add expressive primary motion (wing flap sweep, chest lid chomp, weapon recoil, or foliage sway).",
            )
        else:
            pelvis_score = _clamp(
                2.5 * _clamp(max_bone_rot / 22.0, 0.0, 1.0)
                + 2.5 * _clamp(max_bone_pos / 1.5, 0.0, 1.0),
                1.5,
                5.0,
            )

    # 4b. Multi-segment chain phase-lag score (0..6.0)
    parent_child_pairs: List[Tuple[int, int]] = []
    for i in vis_indices:
        p = model.bones[i].parent_idx
        if p in vis_set:
            p_low = model.bones[p].name.lower()
            if p_low not in ("root", "__world_root__"):
                parent_child_pairs.append((p, i))

    evaluated_chains = 0
    lagged_chains = 0
    static_child_chains = 0
    sync_plank_chains = 0
    lag_values: List[int] = []

    for d in (idle_data, action_data):
        if d is None:
            continue
        rtr = d["rot_tracks"]
        for p_idx, c_idx in parent_child_pairs:
            p_sig = np.linalg.norm(rtr[p_idx], axis=1)
            c_sig = np.linalg.norm(rtr[c_idx], axis=1)
            p_amp = float(np.ptp(p_sig))
            c_amp = float(np.ptp(c_sig))
            if p_amp < 2.0 and c_amp < 2.0:
                continue
            evaluated_chains += 1
            if p_amp >= 2.0 and c_amp < 0.8:
                static_child_chains += 1
                continue
            # Use dominant rotation axis signed signal for phase lag detection
            p_dom_ax = int(np.argmax(np.ptp(rtr[p_idx], axis=0)))
            c_dom_ax = int(np.argmax(np.ptp(rtr[c_idx], axis=0)))
            lag, corr = _cross_corr_phase_lag(
                rtr[p_idx, :, p_dom_ax], rtr[c_idx, :, c_dom_ax]
            )
            lag_values.append(lag)
            if lag >= 1 and corr >= 0.35:
                lagged_chains += 1
            else:
                sync_plank_chains += 1

    if archetype in ARTICULATED_CREATURE_ARCHETYPES:
        if evaluated_chains == 0:
            phase_score = 0.5
            _add_prescription(
                prescriptions,
                code="NO_CHAIN_PHASE_LAG",
                axis="animation_fluidity_and_physics",
                severity="critical",
                summary="No articulated parent->child bone chains are animated with follow-through wave motion.",
                measured={"evaluated_chains": 0, "lagged_chains": 0},
                target=">= 2 multi-segment chains with 10-25% phase lag",
                fix="Animate child tail, wing, neck, and limb segments with progressive 0.10-0.25s phase lag behind parent bones.",
            )
        else:
            lag_ratio = lagged_chains / float(evaluated_chains)
            phase_score = 6.0 * _clamp(lag_ratio / 0.65, 0.0, 1.0)
            if lagged_chains == 0 or lag_ratio < 0.30:
                _add_prescription(
                    prescriptions,
                    code="NO_CHAIN_PHASE_LAG",
                    axis="animation_fluidity_and_physics",
                    severity="critical" if lagged_chains == 0 else "major",
                    summary=(
                        f"Synchronous plank motion detected: {lagged_chains}/{evaluated_chains} parent-child chains "
                        f"have phase lag ({static_child_chains} static child planks, {sync_plank_chains} zero-lag)."
                    ),
                    measured={
                        "evaluated_chains": evaluated_chains,
                        "lagged_chains": lagged_chains,
                        "static_child_chains": static_child_chains,
                    },
                    target="lagged_chain_ratio >= 0.50",
                    fix="Offset child bone keyframes by 15-25% of clip cycle (follow-through & overlapping action) on tails, wings, necks, and limbs.",
                )
    else:
        # Props/weapons/crops: check if any chain has lag, else grade based on smooth multi-bone or secondary motion
        if evaluated_chains > 0 and lagged_chains > 0:
            phase_score = 5.5
        elif driven_structural >= 2:
            phase_score = 4.0
        elif driven_structural >= 1:
            phase_score = 3.0
        else:
            phase_score = 1.5

    # 4c. Strike velocity dynamics, easing kurtosis, and curve interpolation (0..5.0)
    all_interps: Counter[str] = Counter()
    all_kf_counts: List[int] = []
    for d in (idle_data, action_data):
        if d is not None:
            all_interps.update(d["interp_counter"])
            all_kf_counts.extend(d["kf_counts"])

    total_kfs = sum(all_interps.values())
    smooth_kfs = all_interps.get("catmullrom", 0) + all_interps.get("bezier", 0)
    smooth_ratio = float(smooth_kfs / max(1, total_kfs))
    mean_kfs_per_ch = float(np.mean(all_kf_counts)) if all_kf_counts else 0.0

    crest_factor = 1.0
    vel_kurtosis = 0.0
    has_anticipation = False

    if primary_data is not None:
        rtr = primary_data["rot_tracks"][vis_indices] if vis_indices else primary_data["rot_tracks"][1:]
        ptr = primary_data["pos_tracks"][vis_indices] if vis_indices else primary_data["pos_tracks"][1:]
        if rtr.shape[0] > 0:
            dr = np.linalg.norm(np.diff(rtr, axis=1), axis=2).sum(axis=0)
            dp = np.linalg.norm(np.diff(ptr, axis=1), axis=2).sum(axis=0) * 4.0
            speed = dr + dp
            mean_spd = float(speed.mean())
            std_spd = float(speed.std())
            if mean_spd > 1e-4:
                crest_factor = float(speed.max() / mean_spd)
                if std_spd > 1e-5:
                    z = (speed - mean_spd) / std_spd
                    vel_kurtosis = float(np.mean(z ** 4) - 3.0)
            # Check anticipation-strike reversal on the most active bone
            bone_ranges = np.ptp(rtr, axis=1).sum(axis=1)
            if bone_ranges.size > 0 and float(bone_ranges.max()) >= 8.0:
                top_b = int(np.argmax(bone_ranges))
                top_ax = int(np.argmax(np.ptp(rtr[top_b], axis=0)))
                sig = rtr[top_b, :, top_ax]
                d_sig = np.diff(sig)
                peak_step = int(np.argmax(np.abs(d_sig)))
                if 1 <= peak_step < len(d_sig) - 1:
                    strike_sign = 1.0 if d_sig[peak_step] >= 0.0 else -1.0
                    pre_opposite = np.any(d_sig[:peak_step] * strike_sign < -0.25)
                    post_settle = np.any(d_sig[peak_step + 1 :] * strike_sign < -0.15)
                    has_anticipation = bool(pre_opposite or post_settle)

    crest_s = _clamp((crest_factor - 1.15) / 1.25, 0.0, 1.0)
    kf_density_s = _clamp((mean_kfs_per_ch - 2.0) / 4.0, 0.0, 1.0)
    interp_s = _clamp(smooth_ratio / 0.75, 0.0, 1.0)
    antic_s = 1.0 if has_anticipation else 0.3
    dynamics_score = (
        1.8 * crest_s + 1.2 * kf_density_s + 1.2 * interp_s + 0.8 * antic_s
    )

    if crest_factor < 1.38 or mean_kfs_per_ch < 3.2 or smooth_ratio < 0.35:
        _add_prescription(
            prescriptions,
            code="ROBOTIC_TIMING",
            axis="animation_fluidity_and_physics",
            severity="major" if (crest_factor < 1.30 or smooth_ratio < 0.25) else "minor",
            summary=(
                f"Animation timing feels mechanical: speed crest_factor={crest_factor:.2f}, "
                f"mean_kfs/channel={mean_kfs_per_ch:.1f}, smooth_curve_ratio={smooth_ratio:.2f}."
            ),
            measured={
                "crest_factor": round(crest_factor, 3),
                "vel_kurtosis": round(vel_kurtosis, 3),
                "mean_kfs_per_channel": round(mean_kfs_per_ch, 2),
                "smooth_curve_ratio": round(smooth_ratio, 3),
            },
            target={"crest_factor": ">= 1.80", "mean_kfs_per_channel": ">= 5", "smooth_curve_ratio": ">= 0.75"},
            fix="Use catmullrom curves with 5-9 keyframes per strike: coiled anticipation, rapid impact peak, brief hitstop/overshoot, and damped settle.",
        )

    # 4d. Ground-plane foot discipline (0..4.0)
    # Exclude VFX cubes from ground check so floating aura orbs don't skew floor min_y
    non_vfx_quad_mask = np.array(
        [
            not any(tok in model.bones[int(bi)].name.lower() for tok in _VFX_BONE_TOKENS)
            for bi in mesh.quad_bone_idx
        ],
        dtype=bool,
    )

    def _clip_min_ys(clip_obj: Optional[obr.AnimationClip]) -> List[float]:
        if clip_obj is None or mesh.num_quads == 0:
            return []
        clen = max(1e-4, float(clip_obj.length))
        sample_n = min(24, n_frames)
        ys: List[float] = []
        for i in range(sample_n):
            t = (i / float(sample_n)) * clen
            wm, am = obr.evaluate_bone_matrices(model, clip_obj, t)
            wv, qa = obr.skin_mesh_vertices(mesh, wm, am)
            sel = qa & non_vfx_quad_mask
            if np.any(sel):
                ys.append(float(wv[sel][..., 1].min()))
        return ys

    idle_min_ys = _clip_min_ys(idle_clip)
    atk_min_ys = _clip_min_ys(action_clip)
    all_min_ys = idle_min_ys + atk_min_ys
    worst_floor_y = min(all_min_ys) if all_min_ys else 0.0
    idle_y_min = min(idle_min_ys) if idle_min_ys else 0.0
    idle_y_max = max(idle_min_ys) if idle_min_ys else 0.0
    idle_foot_lift = idle_y_max - idle_y_min

    # Scale-aware rest baseline so large 90v+ pro rigs are judged proportionally
    rest_min_y = 0.0
    model_height = 16.0
    if mesh.num_quads > 0:
        wm0, am0 = obr.evaluate_bone_matrices(model, None, 0.0)
        wv0, qa0 = obr.skin_mesh_vertices(mesh, wm0, am0)
        sel0 = qa0 & non_vfx_quad_mask
        if np.any(sel0):
            ys0 = wv0[sel0][..., 1]
            rest_min_y = float(ys0.min())
            model_height = max(8.0, float(ys0.max() - ys0.min()))

    floor_clip_tol = min(0.0, rest_min_y) - max(1.0, 0.055 * model_height)
    ground_score = 4.0
    if archetype in GROUNDED_ARCHETYPES:
        if worst_floor_y < floor_clip_tol:
            excess_clip = floor_clip_tol - worst_floor_y
            clip_pen = _clamp(excess_clip * (1.1 if model_height <= 32.0 else 0.25), 0.8, 3.0)
            ground_score -= clip_pen
            _add_prescription(
                prescriptions,
                code="FLOOR_CLIPPING",
                axis="animation_fluidity_and_physics",
                severity="major",
                summary=f"Grounded {archetype} clips below floor plane (min_y={worst_floor_y:.2f} voxels, limit={floor_clip_tol:.2f}).",
                measured=round(worst_floor_y, 2),
                target=f">= {floor_clip_tol:.2f} voxels",
                fix="Raise foot/root pivot curves or add knee flexion so feet stay above y = 0.0.",
            )
        if idle_y_min > max(1.5, rest_min_y + 1.5) or (
            archetype in ("kitsune_fox", "quadruped_mount", "biped_boss")
            and idle_y_min >= rest_min_y - 0.5
            and idle_foot_lift > max(0.35, 0.02 * model_height)
        ):
            float_pen = _clamp(max(idle_y_min - 1.0, idle_foot_lift) * 2.0, 1.0, 2.2)
            ground_score -= float_pen
            _add_prescription(
                prescriptions,
                code="FLOATING_IDLE_STANCE",
                axis="animation_fluidity_and_physics",
                severity="minor",
                summary=(
                    f"Feet float/hover during standing idle (idle min_y range=[{idle_y_min:.2f}, {idle_y_max:.2f}], "
                    f"foot_lift={idle_foot_lift:.2f})."
                ),
                measured={"idle_min_y": round(idle_y_min, 2), "idle_foot_lift": round(idle_foot_lift, 2)},
                target={"idle_min_y": "<= 0.5", "idle_foot_lift": "<= 0.25"},
                fix="Counter-animate leg positions or detach leg roots from vertical torso breathing bob so paws/feet remain planted on the ground.",
            )
    ground_score = _clamp(ground_score, 0.0, 4.0)

    # 4e. Coverage discipline for creature archetypes (sparse animated bones or clip count)
    raw_total = pelvis_score + phase_score + dynamics_score + ground_score
    corpus_anim_cnt = _prior_stat(prior, "animation_count", "p50", 6.0)
    corpus_ab_ratio = _prior_stat(prior, "animated_bone_ratio", "p50", 0.65)
    if archetype in ARTICULATED_CREATURE_ARCHETYPES:
        if anim_bone_ratio < 0.35 or len(model.animations) <= 2:
            cov_mult = _clamp(0.68 + 0.32 * min(1.0, anim_bone_ratio / max(0.35, corpus_ab_ratio)), 0.72, 1.0)
            raw_total *= cov_mult
            if anim_bone_ratio < 0.35:
                _add_prescription(
                    prescriptions,
                    code="SPARSE_ANIMATION_COVERAGE",
                    axis="animation_fluidity_and_physics",
                    severity="major",
                    summary=(
                        f"Only {driven_structural}/{n_vis_bones} ({anim_bone_ratio:.0%}) structural bones are animated "
                        f"across {len(model.animations)} clip(s) (corpus median={corpus_ab_ratio:.0%}, {corpus_anim_cnt:.0f} clips)."
                    ),
                    measured={"animated_bone_ratio": round(anim_bone_ratio, 3), "animation_count": len(model.animations)},
                    target={"animated_bone_ratio": f">= {corpus_ab_ratio:.2f}", "animation_count": f">= {min(5, int(round(corpus_anim_cnt)))}"},
                    fix="Animate head/ears, multi-segment legs, and individual tail/wing tips across idle, walk, attack, and death clips.",
                )

    # 4f. SECONDARY_PROP_ARTICULATION cap for plushies/masks/wearables
    secondary_prop_check = False
    independent_secondary_bones = 0
    model_low = model.name.lower()
    is_prop_or_wearable = (archetype == "wearable_prop") or any(
        tok in model_low for tok in _PROP_SECONDARY_TOKENS
    )
    if is_prop_or_wearable:
        secondary_prop_check = True
        root_names = {"root", "__world_root__", "body", "base", "main", "mask", "plush", "plushie"}
        sec_bone_indices: Set[int] = set()
        for d in (idle_data, action_data):
            if d is None:
                continue
            rtr = d["rot_tracks"]
            ptr = d["pos_tracks"]
            # Find root/body reference signal if present
            ref_sig = None
            if pelvis_idx > 0:
                ref_r = rtr[pelvis_idx]
                ref_p = ptr[pelvis_idx]
                if float(np.ptp(ref_r)) >= 1.5:
                    ref_sig = ref_r[:, int(np.argmax(np.ptp(ref_r, axis=0)))]
                elif float(np.ptp(ref_p)) >= 0.15:
                    ref_sig = ref_p[:, int(np.argmax(np.ptp(ref_p, axis=0)))]

            for bi in vis_indices:
                b_low = model.bones[bi].name.lower()
                if bi == pelvis_idx or b_low in root_names:
                    continue
                r_amp = float(np.linalg.norm(rtr[bi].max(axis=0) - rtr[bi].min(axis=0)))
                p_amp = float(np.linalg.norm(ptr[bi].max(axis=0) - ptr[bi].min(axis=0)))
                if r_amp < 2.5 and p_amp < 0.20:
                    continue
                # Check phase lag relative to parent or body reference
                p_idx = model.bones[bi].parent_idx
                has_lag = False
                b_sig = (
                    rtr[bi, :, int(np.argmax(np.ptp(rtr[bi], axis=0)))]
                    if r_amp >= 2.5
                    else ptr[bi, :, int(np.argmax(np.ptp(ptr[bi], axis=0)))]
                )
                if p_idx > 0 and p_idx in vis_set:
                    pr_amp = float(np.linalg.norm(rtr[p_idx].max(axis=0) - rtr[p_idx].min(axis=0)))
                    pp_amp = float(np.linalg.norm(ptr[p_idx].max(axis=0) - ptr[p_idx].min(axis=0)))
                    if pr_amp >= 1.5:
                        p_sig = rtr[p_idx, :, int(np.argmax(np.ptp(rtr[p_idx], axis=0)))]
                        lag, corr = _cross_corr_phase_lag(p_sig, b_sig)
                        has_lag = (lag >= 1 and corr >= 0.30) or corr < 0.85
                    elif pp_amp >= 0.15:
                        p_sig = ptr[p_idx, :, int(np.argmax(np.ptp(ptr[p_idx], axis=0)))]
                        lag, corr = _cross_corr_phase_lag(p_sig, b_sig)
                        has_lag = (lag >= 1 and corr >= 0.30) or corr < 0.85
                    else:
                        # Parent is static while secondary bone animates independently
                        has_lag = True
                elif ref_sig is not None:
                    lag, corr = _cross_corr_phase_lag(ref_sig, b_sig)
                    has_lag = (lag >= 1 and corr >= 0.30) or corr < 0.85
                else:
                    has_lag = True
                if has_lag:
                    sec_bone_indices.add(bi)

        independent_secondary_bones = len(sec_bone_indices)
        if independent_secondary_bones < 2:
            raw_total = min(raw_total, 14.0)
            _add_prescription(
                prescriptions,
                code="NO_SECONDARY_PROP_ARTICULATION",
                axis="animation_fluidity_and_physics",
                severity="minor",
                summary=(
                    f"Prop/wearable animates only {independent_secondary_bones} independent secondary bone(s) "
                    f"(target >= 2 with phase lag; score capped at 14.0/20)."
                ),
                measured={"independent_secondary_bones": independent_secondary_bones},
                target={"independent_secondary_bones_min": 2},
                fix="Articulate >= 2 secondary bones (ears, tassels, halo, ribbons, held item) with independent phase-lagged follow-through.",
            )

    # 4g. WEAPON_SELF_CLIP_IN_ATTACK: detect weapon blade penetrating head/helmet during attack frames
    weapon_clip_audit = _audit_weapon_self_clip_in_attack(
        model, archetype, action_clip, model_path=model_path, prompt_hints=prompt_hints
    )
    if weapon_clip_audit.get("evaluated") and not weapon_clip_audit.get("passed"):
        raw_total = max(0.0, raw_total - 2.5)
        _add_prescription(
            prescriptions,
            code="WEAPON_SELF_CLIP",
            axis="animation_fluidity_and_physics",
            severity="major",
            summary=(
                f"Held weapon penetrates head/helmet on {weapon_clip_audit['clipping_frames']}/"
                f"{weapon_clip_audit['sampled_frames']} attack frames "
                f"(max_penetration={weapon_clip_audit['max_penetration_voxels']:.2f}v, "
                f"pair={weapon_clip_audit['worst_pair']})."
            ),
            measured=weapon_clip_audit,
            target={"clipping_frames": 0, "max_penetration_voxels": "< 0.20"},
            fix="Offset shoulder/elbow swing arc outward and adjust wrist pitch so the weapon clears the head and helmet across all attack keyframes.",
        )

    score = round(_clamp(raw_total, 0.0, 20.0), 2)
    metrics = {
        "animation_count": len(model.animations),
        "idle_clip": idle_clip.name if idle_clip else None,
        "action_clip": action_clip.name if action_clip else None,
        "animated_bone_ratio": round(anim_bone_ratio, 4),
        "pelvis_pos_amp": round(total_pelvis_pos, 3),
        "pelvis_rot_amp_deg": round(total_pelvis_rot, 2),
        "evaluated_chains": evaluated_chains,
        "lagged_chains": lagged_chains,
        "static_child_chains": static_child_chains,
        "mean_chain_lag_frames": round(float(np.mean(lag_values)), 2) if lag_values else 0.0,
        "strike_crest_factor": round(crest_factor, 3),
        "velocity_kurtosis": round(vel_kurtosis, 3),
        "mean_kfs_per_channel": round(mean_kfs_per_ch, 2),
        "smooth_curve_ratio": round(smooth_ratio, 4),
        "has_anticipation": has_anticipation,
        "worst_floor_y": round(worst_floor_y, 3),
        "idle_foot_lift": round(idle_foot_lift, 3),
        "secondary_prop_check": secondary_prop_check,
        "independent_secondary_bones": independent_secondary_bones,
        "weapon_self_clip_audit": weapon_clip_audit,
        "sub_components": {
            "pelvis_weight_shift": round(pelvis_score, 2),
            "chain_phase_lag": round(phase_score, 2),
            "velocity_dynamics": round(dynamics_score, 2),
            "ground_discipline": round(ground_score, 2),
        },
    }
    return score, metrics


def _count_animated_joint_air_gaps(
    model: obr.LoadedModel,
    rest_air_gap_children: Set[str],
    clip: Optional[obr.AnimationClip],
    threshold: float = 0.35,
) -> int:
    """Count structural parent-child joints that open > threshold voxels during clip bending."""
    if clip is None or clip.length <= 1e-4 or not model.cubes:
        return 0
    bone_cubes: Dict[int, List[obr.CubePart]] = defaultdict(list)
    for c in model.cubes:
        bone_cubes[c.bone_idx].append(c)

    # Precompute local corners of every cube in its bone frame
    local_corners: Dict[int, List[np.ndarray]] = defaultdict(list)
    for bi, cs in bone_cubes.items():
        for c in cs:
            inf = c.inflate
            x0, x1 = min(c.from_xyz[0], c.to_xyz[0]) - inf, max(c.from_xyz[0], c.to_xyz[0]) + inf
            y0, y1 = min(c.from_xyz[1], c.to_xyz[1]) - inf, max(c.from_xyz[1], c.to_xyz[1]) + inf
            z0, z1 = min(c.from_xyz[2], c.to_xyz[2]) - inf, max(c.from_xyz[2], c.to_xyz[2]) + inf
            pts = np.array(
                [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
                dtype=np.float64,
            )
            if any(abs(r) > 1e-6 for r in c.rotation):
                R = obr.euler_zyx_matrix(*c.rotation)
                orig = np.array(c.origin, dtype=np.float64)
                pts = (pts - orig) @ R.T + orig
            local_corners[bi].append(pts)

    pc_pairs: List[Tuple[int, int]] = []
    for bi in bone_cubes:
        if bi == 0:
            continue
        bname = model.bones[bi].name
        if bname in rest_air_gap_children or oc._is_floating_vfx_bone_name(bname):
            continue
        pi = model.bones[bi].parent_idx
        hops = 0
        while pi > 0 and pi not in bone_cubes and hops < 2:
            if oc._is_floating_vfx_bone_name(model.bones[pi].name):
                pi = -1
                break
            pi = model.bones[pi].parent_idx
            hops += 1
        if pi > 0 and pi in bone_cubes and not oc._is_floating_vfx_bone_name(model.bones[pi].name):
            pc_pairs.append((pi, bi))

    if not pc_pairs:
        return 0

    broken: Set[int] = set()
    for step in range(5):
        t = (step / 5.0) * clip.length
        wm, am = obr.evaluate_bone_matrices(model, clip, t)
        for pi, bi in pc_pairs:
            if bi in broken or (not am[pi]) or (not am[bi]):
                continue
            Mp = wm[pi]
            Mb = wm[bi]
            # Fast AABB separation across cube pairs (lower bound on true gap)
            min_gap = float("inf")
            p_aabbs = [
                ((pts @ Mp[:3, :3].T + Mp[:3, 3]).min(axis=0), (pts @ Mp[:3, :3].T + Mp[:3, 3]).max(axis=0))
                for pts in local_corners[pi]
            ]
            b_aabbs = [
                ((pts @ Mb[:3, :3].T + Mb[:3, 3]).min(axis=0), (pts @ Mb[:3, :3].T + Mb[:3, 3]).max(axis=0))
                for pts in local_corners[bi]
            ]
            for mn_p, mx_p in p_aabbs:
                for mn_b, mx_b in b_aabbs:
                    sep = np.maximum(0.0, np.maximum(mn_p - mx_b, mn_b - mx_p))
                    g = float(np.linalg.norm(sep))
                    if g < min_gap:
                        min_gap = g
                        if min_gap <= threshold:
                            break
                if min_gap <= threshold:
                    break
            if min_gap > threshold:
                broken.add(bi)
    return len(broken)


def _count_r10_exempt_overlap_pairs(raw_data: Mapping[str, Any]) -> int:
    """Count non-same-bone overlap pairs exempted by R10 concentric inflate shells or inner joint plugs."""
    obbs_all, _meta, bone_parent, _bone_names = oc._extract_obbs_and_hierarchy_from_bbmodel(
        raw_data, include_hidden=False
    )
    obbs = [
        o
        for o in obbs_all
        if (not oc._is_hitbox_name(o.name))
        and (not oc._is_hitbox_name(o.bone_name))
        and (not oc._is_floating_vfx_bone_name(o.bone_name))
    ]
    if len(obbs) < 2:
        return 0
    solid_bones = {
        o.bone_uuid
        for o in obbs
        if o.bone_uuid and float(np.min(o.half_extents) * 2.0) > oc.THIN_PLANE_MAX_THICKNESS_VOXELS + 1e-6
    }
    bone_obbs: Dict[str, List[oc.OBB]] = defaultdict(list)
    for o in obbs:
        if o.bone_uuid:
            bone_obbs[o.bone_uuid].append(o)
    eff_parent: Dict[str, str] = {}
    for bid in bone_obbs:
        cur = bone_parent.get(bid, "")
        hops = 0
        while cur and cur not in bone_obbs and hops < 2:
            cur = bone_parent.get(cur, "")
            hops += 1
        if cur in bone_obbs:
            eff_parent[bid] = cur

    def _is_direct_pc(ba: str, bb: str) -> bool:
        if not ba or not bb or ba == bb:
            return False
        if bone_parent.get(ba) == bb or bone_parent.get(bb) == ba:
            return True
        return eff_parent.get(ba) == bb or eff_parent.get(bb) == ba

    exempt = 0
    for i, j in oc._broadphase_candidate_pairs(obbs, margin=oc.COPLANAR_PLANE_TOL_VOXELS + 0.005):
        oa = obbs[i]
        ob = obbs[j]
        pen = oc._sat_penetration_depth(oa, ob)
        if pen <= oc.PENETRATION_THRESHOLD_VOXELS:
            continue
        is_zf = oc._has_coplanar_zfight(oa, ob)
        if is_zf:
            continue
        if oc._is_concentric_inflate_pair(oa, ob):
            continue
        if (not is_zf) and pen <= oc.SOCKET_HINGE_MAX_PENETRATION_VOXELS and _is_direct_pc(oa.bone_uuid, ob.bone_uuid):
            continue
        if (not is_zf) and oa.bone_uuid and oa.bone_uuid == ob.bone_uuid:
            # Already excluded via same_bone_sculpt_pairs
            continue
        if (
            oss._is_concentric_inflate_shell_pair(oa, ob)
            or oss._is_narrower_inner_joint_plug(oa, ob, bone_parent, solid_bones)
            or abs(oa.inflate) > 0.05
            or abs(ob.inflate) > 0.05
            or oa.rotated
            or ob.rotated
        ):
            exempt += 1
    return exempt


def _score_geometry_cleanliness(
    geom: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
    model: Optional[obr.LoadedModel] = None,
    raw_data: Optional[Mapping[str, Any]] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Axis 5 (0..10): Socket-aware OBB overlap, coplanar z-fight, and detached joint air-gap audit."""
    overlaps = int(geom.get("interpenetrating_pairs") or 0)
    sculpt_overlaps = int(geom.get("same_bone_sculpt_pairs") or 0)
    socket_hinges = int(geom.get("socket_hinge_pairs") or 0)
    zfight = int(geom.get("coplanar_zfight_pairs") or 0)
    max_pen = float(geom.get("max_penetration_voxels") or 0.0)
    vis_cubes = max(1, int(geom.get("visible_cube_count") or 1))

    effective_overlaps = max(0, overlaps - sculpt_overlaps)
    if effective_overlaps > 0 and raw_data is not None and (model is None or model.is_bbmodel):
        r10_exempt = _count_r10_exempt_overlap_pairs(raw_data)
        effective_overlaps = max(0, effective_overlaps - r10_exempt)

    gap_audit = geom.get("joint_air_gap_audit") or {}
    rest_air_gaps = int(gap_audit.get("air_gap_pairs") or 0)
    max_joint_gap = float(gap_audit.get("max_joint_gap_voxels") or 0.0)
    rest_gap_children = {
        str(d.get("child", "")) for d in (gap_audit.get("air_gap_details") or [])
    }

    anim_air_gaps = 0
    if model is not None and model.animations:
        idle_clip, action_clip = _pick_clips(model)
        anim_air_gaps = _count_animated_joint_air_gaps(
            model, rest_gap_children, action_clip or idle_clip, threshold=0.35
        )
    total_air_gaps = rest_air_gaps + anim_air_gaps

    if effective_overlaps == 0:
        ov_pen = 0.0
    elif vis_cubes < 60:
        ov_rate = effective_overlaps / float(vis_cubes)
        ov_pen = min(4.5, effective_overlaps * 0.45 + ov_rate * 3.0)
    else:
        ov_rate = effective_overlaps / float(vis_cubes)
        ov_pen = min(2.4, ov_rate * 1.15)

    if zfight == 0:
        zf_pen = 0.0
    elif vis_cubes < 60:
        zf_pen = min(4.5, zfight * 1.35)
    else:
        zf_rate = zfight / float(vis_cubes)
        zf_pen = min(2.4, zf_rate * 14.0 + min(0.6, zfight * 0.02))

    gap_pen = min(4.5, total_air_gaps * 1.2) if total_air_gaps > 0 else 0.0
    score = _clamp(10.0 - ov_pen - zf_pen - gap_pen, 0.0, 10.0)

    if effective_overlaps > 0:
        _add_prescription(
            prescriptions,
            code="GEOMETRY_OVERLAP",
            axis="geometry_cleanliness",
            severity="major" if effective_overlaps >= 4 and vis_cubes < 60 else "minor",
            summary=(
                f"Detected {effective_overlaps} non-socket unintended cube overlap pair(s) "
                f"(exempted {socket_hinges} socket hinges, max penetration={max_pen:.3f} voxels)."
            ),
            measured={
                "interpenetrating_pairs": overlaps,
                "effective_overlaps": effective_overlaps,
                "socket_hinge_pairs": socket_hinges,
                "max_penetration_voxels": round(max_pen, 3),
            },
            target={"effective_overlaps": 0},
            fix="Offset coplanar overlapping faces by 0.025v while keeping >= 0.35v CSG volume weld, or convert outer shell into an inflate layer.",
        )
    if zfight > 0:
        _add_prescription(
            prescriptions,
            code="COPLANAR_ZFIGHT",
            axis="geometry_cleanliness",
            severity="critical" if (zfight >= 2 and vis_cubes < 60) else "major",
            summary=f"Detected {zfight} coplanar z-fighting face pair(s).",
            measured=zfight,
            target=0,
            fix="Offset coplanar faces by 0.025v while keeping >= 0.35v CSG volume weld, or use positive inflate layering.",
        )
    if total_air_gaps > 0:
        _add_prescription(
            prescriptions,
            code="DETACHED_JOINT_GAP",
            axis="geometry_cleanliness",
            severity="critical" if total_air_gaps >= 4 else "major",
            summary=(
                f"Detected {total_air_gaps} detached structural joint air gap(s) "
                f"(rest={rest_air_gaps}, animated={anim_air_gaps}, max_gap={max_joint_gap:.2f}v)."
            ),
            measured={
                "rest_air_gap_pairs": rest_air_gaps,
                "animated_air_gap_pairs": anim_air_gaps,
                "max_joint_gap_voxels": round(max_joint_gap, 3),
                "details": (gap_audit.get("air_gap_details") or [])[:5],
            },
            target={"rest_air_gap_pairs": 0, "max_joint_gap_voxels": "<= 0.15"},
            fix="Tuck child limb/neck/tail/wing roots 0.5-1.5 voxels inside parent ball-and-socket volumes so joints stay connected during bends.",
        )

    metrics = {
        "interpenetrating_pairs": overlaps,
        "effective_overlaps": effective_overlaps,
        "socket_hinge_pairs": socket_hinges,
        "same_bone_sculpt_pairs": sculpt_overlaps,
        "coplanar_zfight_pairs": zfight,
        "concentric_inflate_pairs": int(geom.get("concentric_inflate_pairs") or 0),
        "max_penetration_voxels": round(max_pen, 4),
        "joint_air_gap_audit": gap_audit,
        "csg_welding_audit": geom.get("csg_welding_audit", {}),
        "animated_air_gap_pairs": anim_air_gaps,
    }
    return round(score, 2), metrics


def _score_uv_bleed_and_pixel_craft(
    model: obr.LoadedModel,
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 6 (0..10): UV aspect distortion, texel density consistency, and island bleed risk."""
    aspect_ratios: List[float] = []
    texel_densities: List[float] = []
    island_rects_by_tex: Dict[int, List[Tuple[int, int, int, int, int]]] = defaultdict(list)

    face_uid = 0
    for cube in model.cubes:
        inf = cube.inflate
        dx = abs(cube.to_xyz[0] - cube.from_xyz[0]) + 2.0 * abs(inf)
        dy = abs(cube.to_xyz[1] - cube.from_xyz[1]) + 2.0 * abs(inf)
        dz = abs(cube.to_xyz[2] - cube.from_xyz[2]) + 2.0 * abs(inf)

        for face in cube.faces:
            if face.texture_idx < 0 or face.texture_idx >= len(model.textures):
                continue
            tex = model.textures[face.texture_idx]
            if tex.is_emissive:
                continue
            if face.name in ("north", "south"):
                w3d, h3d = dx, dy
            elif face.name in ("east", "west"):
                w3d, h3d = dz, dy
            else:
                w3d, h3d = dx, dz
            if w3d < 1e-4 or h3d < 1e-4:
                continue

            u0, v0, u1, v1 = face.uv
            du_px = abs(u1 - u0) * tex.width
            dv_px = abs(v1 - v0) * tex.frame_height
            if du_px < 0.25 or dv_px < 0.25:
                continue

            if (face.rotation % 180) == 90:
                du_eff, dv_eff = dv_px, du_px
            else:
                du_eff, dv_eff = du_px, dv_px

            r_3d = w3d / h3d
            r_uv = du_eff / dv_eff
            dist = max(r_3d / max(1e-4, r_uv), r_uv / max(1e-4, r_3d))
            aspect_ratios.append(float(dist))

            density = math.sqrt((du_px * dv_px) / max(1e-4, w3d * h3d))
            texel_densities.append(float(density))

            x0 = max(0, min(tex.width, int(math.floor(min(u0, u1) * tex.width))))
            x1 = max(0, min(tex.width, int(math.ceil(max(u0, u1) * tex.width))))
            y0 = max(0, min(tex.frame_height, int(math.floor(min(v0, v1) * tex.frame_height))))
            y1 = max(0, min(tex.frame_height, int(math.ceil(max(v0, v1) * tex.frame_height))))
            if x1 > x0 and y1 > y0:
                face_uid += 1
                island_rects_by_tex[face.texture_idx].append((x0, y0, x1, y1, face_uid))

    if not aspect_ratios:
        return 5.0, {"faces_analyzed": 0}

    mean_dist = float(np.mean(aspect_ratios))
    p90_dist = float(np.quantile(aspect_ratios, 0.90))
    stretched_frac = float(np.mean([d > 1.5 for d in aspect_ratios]))

    # 6a. UV aspect distortion (0..4.0)
    dist_score = 4.0 * _clamp(1.0 - (p90_dist - 1.15) / 1.35, 0.0, 1.0)
    if p90_dist > 1.55 or stretched_frac > 0.20:
        _add_prescription(
            prescriptions,
            code="UV_ASPECT_DISTORTION",
            axis="uv_bleed_and_pixel_craft",
            severity="major" if p90_dist > 2.2 else "minor",
            summary=f"UV faces exhibit pixel stretching (p90_aspect_distortion={p90_dist:.2f}, stretched={stretched_frac:.0%}).",
            measured={"p90_aspect_distortion": round(p90_dist, 3), "stretched_ratio": round(stretched_frac, 3)},
            target={"p90_aspect_distortion": "<= 1.35"},
            fix="Match each UV rectangle's width:height ratio to the 3D cube face dimensions (1:1 square texels).",
        )

    # 6b. Texel density consistency (0..3.0)
    td_arr = np.asarray(texel_densities, dtype=np.float64)
    td_p10, td_p50, td_p90 = [float(x) for x in np.quantile(td_arr, [0.10, 0.50, 0.90])]
    td_ratio = td_p90 / max(1e-4, td_p10)
    td_score = 3.0 * _clamp(1.0 - (td_ratio - 1.5) / 2.5, 0.0, 1.0)
    if td_ratio > 2.4:
        _add_prescription(
            prescriptions,
            code="INCONSISTENT_TEXEL_DENSITY",
            axis="uv_bleed_and_pixel_craft",
            severity="minor",
            summary=f"Mixed texel density across faces (p90/p10={td_ratio:.2f}, median={td_p50:.2f} px/voxel).",
            measured={"p90_over_p10": round(td_ratio, 3), "median_px_per_voxel": round(td_p50, 3)},
            target={"p90_over_p10": "<= 1.80"},
            fix="Normalize UV island scaling to a consistent texel density (e.g. 1.0 or 2.0 px/voxel) across all cubes.",
        )

    # 6c. Adjacent UV island padding / high-contrast bleed risk (0..3.0)
    total_border_contacts = 0
    bleed_contacts = 0
    overlap_px = 0
    used_px = 0

    for tidx, rects in island_rects_by_tex.items():
        tex = model.textures[tidx]
        fh, tw = tex.frame_height, tex.width
        owner = np.zeros((fh, tw), dtype=np.int32)
        for x0, y0, x1, y1, fid in rects:
            sub = owner[y0:y1, x0:x1]
            overlap_px += int((sub > 0).sum())
            owner[y0:y1, x0:x1] = fid
        used_px += int((owner > 0).sum())

        L_map, a_map, b_map, _, _ = oc.srgb_u8_to_oklab_np(tex.rgba[:fh, :tw, :3])
        # Horizontal adjacent distinct UV islands (0px gutter)
        if tw > 1:
            adj_h = (owner[:, :-1] > 0) & (owner[:, 1:] > 0) & (owner[:, :-1] != owner[:, 1:])
            cnt_h = int(adj_h.sum())
            if cnt_h > 0:
                total_border_contacts += cnt_h
                dE_h = np.sqrt(
                    (L_map[:, 1:] - L_map[:, :-1]) ** 2
                    + (a_map[:, 1:] - a_map[:, :-1]) ** 2
                    + (b_map[:, 1:] - b_map[:, :-1]) ** 2
                )
                bleed_contacts += int((dE_h[adj_h] > 0.16).sum())
        if fh > 1:
            adj_v = (owner[:-1, :] > 0) & (owner[1:, :] > 0) & (owner[:-1, :] != owner[1:, :])
            cnt_v = int(adj_v.sum())
            if cnt_v > 0:
                total_border_contacts += cnt_v
                dE_v = np.sqrt(
                    (L_map[1:, :] - L_map[:-1, :]) ** 2
                    + (a_map[1:, :] - a_map[:-1, :]) ** 2
                    + (b_map[1:, :] - b_map[:-1, :]) ** 2
                )
                bleed_contacts += int((dE_v[adj_v] > 0.16).sum())

    bleed_risk_ratio = float(bleed_contacts / max(1, used_px))
    bleed_score = 3.0 * _clamp(1.0 - bleed_risk_ratio / 0.18, 0.0, 1.0)
    if bleed_risk_ratio > 0.08:
        _add_prescription(
            prescriptions,
            code="UV_BLEED_RISK",
            axis="uv_bleed_and_pixel_craft",
            severity="minor",
            summary=(
                f"Zero-padding high-contrast UV island adjacency detected "
                f"({bleed_contacts} contrasting seam px, risk_ratio={bleed_risk_ratio:.3f})."
            ),
            measured={"high_contrast_zero_pad_px": bleed_contacts, "bleed_risk_ratio": round(bleed_risk_ratio, 4)},
            target={"bleed_risk_ratio": "<= 0.05"},
            fix="Insert 1px UV gutter padding (or duplicate edge bleed texels) between islands of contrasting materials.",
        )

    score = round(_clamp(dist_score + td_score + bleed_score, 0.0, 10.0), 2)
    metrics = {
        "faces_analyzed": len(aspect_ratios),
        "mean_aspect_distortion": round(mean_dist, 4),
        "p90_aspect_distortion": round(p90_dist, 4),
        "stretched_face_ratio": round(stretched_frac, 4),
        "texel_density_p50": round(td_p50, 4),
        "texel_density_p90_over_p10": round(td_ratio, 4),
        "zero_pad_contact_px": total_border_contacts,
        "high_contrast_bleed_px": bleed_contacts,
        "bleed_risk_ratio": round(bleed_risk_ratio, 4),
        "uv_overlap_px": overlap_px,
    }
    return score, metrics


def _audit_vfx_leak_in_idle(model: obr.LoadedModel) -> Dict[str, Any]:
    """Detect combat/aura VFX bones that remain visible (scale > 0.08) in rest, idle, or walk."""
    bone_cubes: Dict[int, int] = defaultdict(int)
    for c in model.cubes:
        bone_cubes[c.bone_idx] += 1

    # Compute which bones have cubes directly or in descendants
    children: Dict[int, List[int]] = defaultdict(list)
    for i, b in enumerate(model.bones[1:], 1):
        if b.parent_idx >= 0:
            children[b.parent_idx].append(i)

    def _subtree_cube_count(bi: int) -> int:
        total = bone_cubes.get(bi, 0)
        for ch in children.get(bi, []):
            total += _subtree_cube_count(ch)
        return total

    vfx_indices = [
        i
        for i, b in enumerate(model.bones[1:], 1)
        if b.visible
        and any(tok in b.name.lower() for tok in _VFX_LEAK_BONE_TOKENS)
        and _subtree_cube_count(i) > 0
    ]
    if not vfx_indices:
        return {"vfx_bones_checked": 0, "leaking_bones": [], "leak_count": 0}

    idle_walk_clips = [
        clip
        for name, clip in model.animations.items()
        if any(
            kw in name.lower()
            for kw in ("idle", "wait", "stand", "breath", "walk", "run", "move", "fly", "swim")
        )
    ]

    leaks: List[Dict[str, Any]] = []
    if not idle_walk_clips:
        # No idle/walk clip hides these visible VFX bones in rest pose
        for bi in vfx_indices:
            if bone_cubes.get(bi, 0) > 0:
                leaks.append({"bone": model.bones[bi].name, "clip": "rest_pose", "max_scale": 1.0})
    else:
        for clip in idle_walk_clips:
            clen = max(1e-4, float(clip.length))
            n_samp = 9
            max_scales: Dict[int, float] = {bi: 0.0 for bi in vfx_indices}
            for si in range(n_samp):
                t = (si / float(max(1, n_samp - 1))) * clen
                wm, am = obr.evaluate_bone_matrices(model, clip, t)
                for bi in vfx_indices:
                    if not am[bi]:
                        continue
                    s_vec = np.linalg.norm(wm[bi, :3, :3], axis=0)
                    ms = float(s_vec.mean())
                    if ms > max_scales[bi]:
                        max_scales[bi] = ms
            for bi in vfx_indices:
                # Report concrete cube-owning leaking bones (or parent VFX root if children don't match)
                if max_scales[bi] > 0.08 and bone_cubes.get(bi, 0) > 0:
                    leaks.append(
                        {
                            "bone": model.bones[bi].name,
                            "clip": clip.name,
                            "max_scale": round(max_scales[bi], 3),
                        }
                    )

    unique_leaking = sorted({lk["bone"] for lk in leaks})
    return {
        "vfx_bones_checked": len(vfx_indices),
        "leaking_bones": unique_leaking,
        "leak_details": leaks[:12],
        "leak_count": len(unique_leaking),
    }


def _audit_attack_vfx_ribbon_craft(model: obr.LoadedModel) -> Dict[str, Any]:
    """Inspect attack VFX cubes (vfx_*/slash/breath/beam/venom) for sleek ribbons vs chunky bricks."""
    vfx_combat_tokens = (
        "slash",
        "breath",
        "beam",
        "venom",
        "blizzard",
        "iaido_arc",
        "shockwave",
        "solar_ring",
        "reap_ring",
        "fire_core",
        "fire_mid",
        "fire_tip",
    )
    structural_exempt = ("antler", "branch", "wing_beam", "frame", "timber", "roof", "gland", "sac")
    ambient_orb_tokens = ("foxfire", "orb", "wisp")

    vfx_bone_counts: Dict[int, int] = defaultdict(int)
    for c in model.cubes:
        bn = model.bones[c.bone_idx].name.lower()
        if bn.startswith(("vfx_", "fx_")):
            vfx_bone_counts[c.bone_idx] += 1

    matched_cubes: List[Dict[str, Any]] = []
    for c in model.cubes:
        bn = model.bones[c.bone_idx].name.lower()
        cn = c.name.lower()
        if any(ex in bn or ex in cn for ex in structural_exempt):
            continue
        is_vfx_bone = bn.startswith(("vfx_", "fx_"))
        is_combat_tok = any(tok in bn or tok in cn for tok in vfx_combat_tokens)
        if not (is_vfx_bone or is_combat_tok):
            continue
        # Exempt single decorative floating foxfire/spirit orb cubes that are not slashes/beams/breaths.
        if (
            not is_combat_tok
            and vfx_bone_counts.get(c.bone_idx, 0) <= 1
            and any(ot in bn or ot in cn for ot in ambient_orb_tokens)
        ):
            continue
        dx = abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate)
        dy = abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate)
        dz = abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate)
        min_dim = min(dx, dy, dz)
        matched_cubes.append(
            {
                "bone": model.bones[c.bone_idx].name,
                "cube": c.name,
                "min_dim": round(min_dim, 3),
            }
        )

    if not matched_cubes:
        return {
            "evaluated": False,
            "passed": True,
            "vfx_cube_count": 0,
            "thin_plane_count": 0,
            "chunky_cube_count": 0,
            "min_dim_voxels": None,
            "sleek_ribbon_craft": False,
        }

    min_dims = [float(item["min_dim"]) for item in matched_cubes]
    thin_count = sum(1 for d in min_dims if d <= 0.25)
    chunky_count = sum(1 for d in min_dims if d >= 0.80)
    is_chunky_brick = chunky_count > 0 and thin_count == 0
    sleek_ribbon = thin_count >= 2 and chunky_count == 0

    return {
        "evaluated": True,
        "passed": not is_chunky_brick,
        "vfx_cube_count": len(matched_cubes),
        "thin_plane_count": thin_count,
        "chunky_cube_count": chunky_count,
        "min_dim_voxels": round(min(min_dims), 3),
        "max_min_dim_voxels": round(max(min_dims), 3),
        "sleek_ribbon_craft": sleek_ribbon,
        "samples": matched_cubes[:6],
    }


def _score_vfx_and_detail_craft(
    model: obr.LoadedModel,
    views: Mapping[str, Mapping[str, Any]],
    geom: Mapping[str, Any],
    archetype: str,
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 7 (0..5): Emissive restraint, zero idle VFX leakage, and sculptural detail craft."""
    has_emissive_asset = any(
        tex.is_emissive or (tex.emissive_rgba is not None and bool((tex.emissive_rgba[:, :, 3] >= 24).any()))
        for tex in model.textures
    )

    fg_total = 0
    em_total = 0
    white_blob_px = 0
    for vdata in views.values():
        fg = vdata["fg_mask"]
        em = vdata["emissive_mask"] & fg
        fg_total += int(fg.sum())
        em_cnt = int(em.sum())
        em_total += em_cnt
        if em_cnt > 0:
            L_em, _, _, C_em, _ = oc.srgb_u8_to_oklab_np(vdata["emissive_rgb"][em])
            white_blob_px += int(((L_em >= 0.96) & (C_em < 0.03)).sum())

    em_ratio = float(em_total / max(1, fg_total))
    white_blob_ratio = float(white_blob_px / max(1, fg_total))

    thin_count = int(geom.get("alpha_cutout_plane_count") or 0)
    vis_cubes = max(1, int(geom.get("visible_cube_count") or len(model.cubes) or 1))
    thin_ratio = float(thin_count / vis_cubes)
    inflate_nz = int((geom.get("inflate_stats") or {}).get("nonzero_count") or 0)

    # 7a. Emissive presence & restraint (0..2.2)
    if em_ratio > 0.25 or white_blob_ratio > 0.12:
        em_score = 0.5
        _add_prescription(
            prescriptions,
            code="BLOWN_OUT_EMISSIVE",
            axis="vfx_and_detail_craft",
            severity="major",
            summary=f"Emissive coverage is blown out ({em_ratio:.1%} of surface, white_blob={white_blob_ratio:.1%}).",
            measured={"emissive_ratio": round(em_ratio, 4), "white_blob_ratio": round(white_blob_ratio, 4)},
            target={"emissive_ratio": "0.01 - 0.18", "white_blob_ratio": "<= 0.05"},
            fix="Restrict _e.png emissive mask to eyes, runes, cores, and accents (1-15% surface area) with colored chroma rather than solid white blobs.",
        )
    elif has_emissive_asset and em_total > 0:
        em_score = 2.2 if em_ratio >= 0.002 else 1.8
    elif archetype in FANTASY_EMISSIVE_ARCHETYPES:
        # Pro models with rich alpha-cutout or inflate craft shouldn't be heavily crushed for omitting _e.png
        em_score = 1.65 if (thin_count >= 8 or inflate_nz >= 4) else 1.0
        _add_prescription(
            prescriptions,
            code="MISSING_EMISSIVE_ACCENTS",
            axis="vfx_and_detail_craft",
            severity="minor",
            summary=f"Fantasy {archetype} has no active emissive _e.png accents.",
            measured=0.0,
            target="0.5% - 15% emissive accents",
            fix="Add selective _e.png glow on eyes, runes, core crystals, or spirit flames.",
        )
    else:
        em_score = 1.9

    # 7b. VFX 0->1->0 scale pulse cleanliness + strict VFX_LEAK_IN_IDLE gate (0..1.5)
    vfx_bones = [
        b for b in model.bones[1:] if any(tok in b.name.lower() for tok in _VFX_BONE_TOKENS)
    ]
    vfx_pulse_clean = False
    vfx_bones_found = len(vfx_bones)
    if vfx_bones:
        pulse_ok = 0
        for vb in vfx_bones:
            for clip in model.animations.values():
                am = clip.animators_by_uuid.get(vb.uuid) or clip.animators_by_name.get(vb.name)
                if am is None or "scale" not in am.channels:
                    continue
                kfs = am.channels["scale"]
                if len(kfs) >= 3:
                    vals = [
                        float(np.mean(obr._eval_vec3(kf.post, kf.time)))
                        for kf in kfs
                    ]
                    if min(vals) <= 0.15 and max(vals) >= 0.80 and vals[-1] <= 0.20:
                        pulse_ok += 1
                        break
        vfx_pulse_clean = pulse_ok > 0
        vfx_score = 1.5 if vfx_pulse_clean else 0.9
    else:
        vfx_score = 1.25 if (thin_count >= 8 or inflate_nz >= 4) else (
            1.0 if archetype not in ("biped_boss", "dragon", "wraith") else 0.7
        )

    vfx_leak_audit = _audit_vfx_leak_in_idle(model)
    vfx_leak_detected = vfx_leak_audit["leak_count"] > 0
    vfx_ribbon_audit = _audit_attack_vfx_ribbon_craft(model)

    # 7c. Sculptural detail craft (0..1.3): real alpha-cutout planes + positive inflate shells
    thin_s = 0.75 * _clamp(thin_ratio / 0.10, 0.0, 1.0)
    inf_s = 0.55 * _clamp(inflate_nz / 4.0, 0.0, 1.0)
    detail_score = thin_s + inf_s

    raw_score = em_score + vfx_score + detail_score
    if vfx_ribbon_audit.get("sleek_ribbon_craft"):
        raw_score = min(5.0, raw_score + 0.35)
    elif vfx_ribbon_audit.get("evaluated") and not vfx_ribbon_audit.get("passed"):
        pre_pen = raw_score
        raw_score = max(0.0, raw_score - 2.5)
        if not vfx_leak_detected and pre_pen > 0.25:
            raw_score = max(0.25, raw_score)
        _add_prescription(
            prescriptions,
            code="CHUNKY_CUBOID_VFX",
            axis="vfx_and_detail_craft",
            severity="critical" if int(vfx_ribbon_audit.get("chunky_cube_count") or 0) >= 3 else "major",
            summary=(
                f"Attack VFX uses {vfx_ribbon_audit['chunky_cube_count']} chunky cuboid brick(s) "
                f"(min_dim={vfx_ribbon_audit['min_dim_voxels']:.2f}v >= 0.80v) with 0 thin alpha-cutout ribbon planes."
            ),
            measured=vfx_ribbon_audit,
            target={"thin_plane_count_min": 2, "min_dim_max": 0.25},
            fix="Replace thick cuboid slash/breath/beam bricks with curved multi-plane alpha-cutout ribbons (<= 0.15v thick) and tapered particle cones.",
        )

    if vfx_leak_detected:
        raw_score = min(1.0, max(0.0, raw_score - 3.5))
        _add_prescription(
            prescriptions,
            code="VFX_LEAK_IN_IDLE",
            axis="vfx_and_detail_craft",
            severity="critical",
            summary=(
                f"Combat/aura VFX bone(s) remain visible (scale > 0.08) during rest/idle/walk: "
                f"{', '.join(vfx_leak_audit['leaking_bones'][:6])} (axis capped at 1.0/5.0)."
            ),
            measured=vfx_leak_audit,
            target={"vfx_scale_in_idle_walk_max": 0.05},
            fix="Author explicit scale=[0, 0, 0] keyframes across idle and walk clips (and hide in rest pose) for every combat slash, breath beam, aura, orb, and wisp VFX bone.",
        )

    score = round(_clamp(raw_score, 0.0, 5.0), 2)
    metrics = {
        "has_emissive_asset": has_emissive_asset,
        "rendered_emissive_ratio": round(em_ratio, 4),
        "white_emissive_blob_ratio": round(white_blob_ratio, 4),
        "vfx_bone_count": vfx_bones_found,
        "vfx_pulse_clean": vfx_pulse_clean,
        "vfx_leak_in_idle": vfx_leak_detected,
        "vfx_leak_audit": vfx_leak_audit,
        "attack_vfx_ribbon_craft": vfx_ribbon_audit,
        "inflate_cube_count": inflate_nz,
        "alpha_cutout_plane_count": thin_count,
        "alpha_cutout_plane_ratio": round(thin_ratio, 4),
    }
    return score, metrics


# ---------------------------------------------------------------------------
# 3b. Judge v6.4 Commercial & Style-School Diagnostics
# ---------------------------------------------------------------------------


def _v64_kf_num(raw: Any, default: float = 0.0) -> float:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw.strip())
        except ValueError:
            return default
    return default


def _v64_raw_anim_signature(
    anim: Mapping[str, Any],
) -> Tuple[Tuple[str, str, Tuple[Tuple[float, float, float, float], ...]], ...]:
    animators = anim.get("animators")
    if not isinstance(animators, Mapping):
        return ()
    rows: List[Tuple[str, str, Tuple[Tuple[float, float, float, float], ...]]] = []
    for uid, a_obj in animators.items():
        if not isinstance(a_obj, Mapping):
            continue
        bname = str(a_obj.get("name") or uid).lower().strip()
        kfs = a_obj.get("keyframes")
        if not isinstance(kfs, list) or not kfs:
            continue
        by_ch: Dict[str, List[Tuple[float, float, float, float]]] = {}
        for kf in kfs:
            if not isinstance(kf, Mapping):
                continue
            ch = str(kf.get("channel") or "rotation").lower().strip()
            t = round(float(kf.get("time") or 0.0), 3)
            dps = kf.get("data_points") or []
            if not dps or not isinstance(dps[0], Mapping):
                continue
            dp = dps[0]
            default_v = 1.0 if ch == "scale" else 0.0
            vx = round(_v64_kf_num(dp.get("x", default_v), default_v), 2)
            vy = round(_v64_kf_num(dp.get("y", default_v), default_v), 2)
            vz = round(_v64_kf_num(dp.get("z", default_v), default_v), 2)
            by_ch.setdefault(ch, []).append((t, vx, vy, vz))
        for ch, pts in sorted(by_ch.items()):
            pts.sort()
            rows.append((bname, ch, tuple(pts)))
    rows.sort()
    return tuple(rows)


def _v64_required_commercial_states(resolved_arch: str) -> List[str]:
    if resolved_arch == "crop_plant":
        return [
            "idle_sway",
            "grow_pop",
            "rustle_n",
            "rustle_s",
            "rustle_e",
            "rustle_w",
            "harvest_burst",
        ]
    if resolved_arch == "furniture_chest":
        return ["idle", "activate"]
    if resolved_arch in ("weapon_3d", "wearable_prop"):
        return ["idle", "inspect"]
    return ["idle", "walk", "attack", "skill_cast", "death"]


def _resolve_target_style_school(
    target_style_school: Optional[str],
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]],
) -> Optional[str]:
    if isinstance(target_style_school, str) and target_style_school.strip():
        return target_style_school.strip().lower().replace("-", "_")
    if isinstance(prompt_hints, Mapping):
        for k in ("style_school", "recommended_style_school", "school_id"):
            val = prompt_hints.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip().lower().replace("-", "_")
    elif isinstance(prompt_hints, str) and prompt_hints.strip():
        hay = prompt_hints.strip().lower().replace("-", "_")
        for school_key in STYLE_SCHOOL_DIAGNOSTIC_SPECS:
            if school_key in hay:
                return school_key
    return None


def _compute_v64_style_commercial_diagnostics(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    views: Mapping[str, Mapping[str, Any]],
    resolved_arch: str,
    m_albedo: Mapping[str, Any],
    m_sil: Mapping[str, Any],
    m_rig: Mapping[str, Any],
    m_anim: Mapping[str, Any],
    target_style_school: Optional[str] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compute Judge v6.4 commercial readiness and style-school diagnostics."""
    rotated_cubes_pct = round(float(m_rig.get("rotated_cube_ratio") or 0.0) * 100.0, 2)

    # Palette discipline & Oklab warm-highlight vs cool-shadow temperature shift (b channel)
    opaque_rgb_chunks: List[np.ndarray] = []
    for tex in model.textures:
        if tex.is_emissive:
            continue
        rgba = tex.rgba
        if rgba is None or rgba.ndim != 3 or rgba.shape[2] < 4:
            continue
        op = rgba[:, :, 3] >= 128
        if np.any(op):
            opaque_rgb_chunks.append(rgba[op][:, :3])

    if opaque_rgb_chunks:
        all_rgb = np.concatenate(opaque_rgb_chunks, axis=0)
        packed = (
            (all_rgb[:, 0].astype(np.uint32) << 16)
            | (all_rgb[:, 1].astype(np.uint32) << 8)
            | all_rgb[:, 2].astype(np.uint32)
        )
        unique_opaque_colors = int(np.unique(packed).size)
        L_arr, _a_arr, b_arr, _c_arr, _h_arr = oc.srgb_u8_to_oklab_np(all_rgb)
        if L_arr.size >= 8:
            l_p25 = float(np.quantile(L_arr, 0.25))
            l_p75 = float(np.quantile(L_arr, 0.75))
            sh_mask = L_arr <= l_p25
            hi_mask = L_arr >= l_p75
            b_shadow = float(b_arr[sh_mask].mean()) if np.any(sh_mask) else 0.0
            b_highlight = float(b_arr[hi_mask].mean()) if np.any(hi_mask) else 0.0
            warm_cool_temp_shift_b = round(b_highlight - b_shadow, 5)
        else:
            warm_cool_temp_shift_b = 0.0
    else:
        unique_opaque_colors = 0
        warm_cool_temp_shift_b = 0.0

    if unique_opaque_colors <= 32:
        palette_tier = "tight_jappa"
    elif unique_opaque_colors <= 128:
        palette_tier = "balanced_rpg"
    elif unique_opaque_colors <= 512:
        palette_tier = "painterly_rich"
    else:
        palette_tier = "high_entropy"

    # Commercial animation state coverage and duplicate-clip detection
    required_states = _v64_required_commercial_states(resolved_arch)
    raw_anims = [a for a in (raw_data.get("animations") or []) if isinstance(a, Mapping)]
    present_names: List[str] = []
    sigs: List[Tuple[str, Tuple[Any, ...]]] = []
    for anim in raw_anims:
        aname = str(anim.get("name") or "").strip().lower()
        if not aname:
            continue
        present_names.append(aname)
        sigs.append((aname, _v64_raw_anim_signature(anim)))

    if not present_names and model.animations:
        present_names = [str(k).strip().lower() for k in model.animations.keys()]

    present_set = set(present_names)
    matched_states = [st for st in required_states if st in present_set]
    missing_states = [st for st in required_states if st not in present_set]
    coverage_ratio = round(len(matched_states) / float(max(1, len(required_states))), 4)

    duplicate_pairs: List[List[str]] = []
    for i in range(len(sigs)):
        name_a, sig_a = sigs[i]
        if not sig_a:
            continue
        set_a = set(sig_a)
        for j in range(i + 1, len(sigs)):
            name_b, sig_b = sigs[j]
            if not sig_b:
                continue
            if sig_a == sig_b:
                duplicate_pairs.append([name_a, name_b])
                continue
            set_b = set(sig_b)
            union_sz = len(set_a | set_b)
            if union_sz > 0 and (len(set_a & set_b) / float(union_sz)) >= 0.92:
                duplicate_pairs.append([name_a, name_b])

    has_duplicates = len(duplicate_pairs) > 0
    commercial_anim_states = {
        "present_states": present_names,
        "required_states": required_states,
        "matched_states": matched_states,
        "missing_states": missing_states,
        "coverage_ratio": coverage_ratio,
        "duplicate_clip_pairs": duplicate_pairs,
        "has_duplicate_clips": has_duplicates,
        "commercial_ready": bool(coverage_ratio >= 1.0 and not has_duplicates),
    }

    # Style-school alignment diagnostics
    resolved_school = _resolve_target_style_school(target_style_school, prompt_hints)
    if resolved_school is None:
        style_school_match: Dict[str, Any] = {
            "target_school": None,
            "evaluated": False,
            "match_score": None,
            "passed": True,
            "checks": {},
            "notes": [],
        }
    else:
        spec = STYLE_SCHOOL_DIAGNOSTIC_SPECS.get(resolved_school)
        if spec is None:
            # Optional lookup from omni_style_schools if available
            try:
                import omni_style_schools as oss  # type: ignore

                if hasattr(oss, "STYLE_SCHOOLS") and resolved_school in oss.STYLE_SCHOOLS:
                    spec = {"min_cubes": 16, "min_dL": 0.25}
            except Exception:
                spec = None
        if spec is None:
            style_school_match = {
                "target_school": resolved_school,
                "evaluated": False,
                "match_score": None,
                "passed": True,
                "checks": {},
                "notes": [f"Unknown style school '{resolved_school}'; skipped check."],
            }
        else:
            checks: Dict[str, bool] = {}
            notes: List[str] = []
            vis_cubes = int(m_sil.get("visible_cube_count") or 0)
            l_p50 = float(m_albedo.get("rendered_L_p50") or 0.5)
            dl_val = float(m_albedo.get("rendered_dL") or m_albedo.get("texture_dL") or 0.4)
            aspect_wh = float(m_sil.get("aspect_w_over_h") or 1.0)

            if "min_rotated_cubes_pct" in spec:
                ok = rotated_cubes_pct >= float(spec["min_rotated_cubes_pct"])
                checks["min_rotated_cubes_pct"] = ok
                if not ok:
                    notes.append(
                        f"rotated_cubes_pct={rotated_cubes_pct}% < {spec['min_rotated_cubes_pct']}% for {resolved_school}"
                    )
            if "max_rotated_cubes_pct" in spec:
                ok = rotated_cubes_pct <= float(spec["max_rotated_cubes_pct"])
                checks["max_rotated_cubes_pct"] = ok
                if not ok:
                    notes.append(
                        f"rotated_cubes_pct={rotated_cubes_pct}% > {spec['max_rotated_cubes_pct']}% for {resolved_school}"
                    )
            if "min_cubes" in spec:
                ok = vis_cubes >= int(spec["min_cubes"])
                checks["min_cubes"] = ok
                if not ok:
                    notes.append(f"visible_cube_count={vis_cubes} < {spec['min_cubes']} for {resolved_school}")
            if "min_dL" in spec:
                ok = dl_val >= float(spec["min_dL"])
                checks["min_dL"] = ok
                if not ok:
                    notes.append(f"dL={dl_val:.3f} < {spec['min_dL']} for {resolved_school}")
            if "min_L_p50" in spec:
                ok = l_p50 >= float(spec["min_L_p50"])
                checks["min_L_p50"] = ok
                if not ok:
                    notes.append(f"L_p50={l_p50:.3f} < {spec['min_L_p50']} for {resolved_school}")
            if "max_L_p50" in spec:
                ok = l_p50 <= float(spec["max_L_p50"])
                checks["max_L_p50"] = ok
                if not ok:
                    notes.append(f"L_p50={l_p50:.3f} > {spec['max_L_p50']} for {resolved_school}")
            if "max_unique_colors" in spec:
                ok = unique_opaque_colors <= int(spec["max_unique_colors"])
                checks["max_unique_colors"] = ok
                if not ok:
                    notes.append(
                        f"unique_opaque_colors={unique_opaque_colors} > {spec['max_unique_colors']} for {resolved_school}"
                    )
            if "min_temp_shift_b" in spec:
                ok = warm_cool_temp_shift_b >= float(spec["min_temp_shift_b"])
                checks["min_temp_shift_b"] = ok
                if not ok:
                    notes.append(
                        f"warm_cool_temp_shift_b={warm_cool_temp_shift_b} < {spec['min_temp_shift_b']} for {resolved_school}"
                    )
            if "min_aspect_wh" in spec and "max_aspect_wh" in spec:
                ok = float(spec["min_aspect_wh"]) <= aspect_wh <= float(spec["max_aspect_wh"])
                checks["aspect_w_over_h_band"] = ok
                if not ok:
                    notes.append(
                        f"aspect_w_over_h={aspect_wh:.2f} outside [{spec['min_aspect_wh']}, {spec['max_aspect_wh']}]"
                    )

            passed_cnt = sum(1 for v in checks.values() if v)
            match_score = round((passed_cnt / float(max(1, len(checks)))) * 100.0, 2)
            style_school_match = {
                "target_school": resolved_school,
                "evaluated": True,
                "match_score": match_score,
                "passed": bool(match_score >= 70.0),
                "checks": checks,
                "notes": notes,
            }

    return {
        "judge_version": JUDGE_VERSION,
        "rotated_cubes_pct": rotated_cubes_pct,
        "unique_opaque_colors": unique_opaque_colors,
        "palette_discipline_tier": palette_tier,
        "warm_cool_temp_shift_b": warm_cool_temp_shift_b,
        "commercial_anim_states": commercial_anim_states,
        "style_school_match": style_school_match,
    }


# ---------------------------------------------------------------------------
# 3c. Judge v6.5 Organic De-Boxification & Signature Choreography Diagnostics
# ---------------------------------------------------------------------------

_V65_ROOT_TRAVEL_TOKENS: Tuple[str, ...] = (
    "root",
    "pelvis",
    "body",
    "torso",
    "hips",
    "hip",
    "chest",
    "thorax",
    "abdomen",
    "hull",
    "core",
)

_V65_EMITTER_ORCH_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "ef_",
    "slash",
    "beam",
    "ring",
    "orb",
    "spire",
    "obelisk",
    "fissure",
    "steam",
    "furnace",
    "exhaust",
    "gear",
    "cape",
    "banner",
    "sashimono",
    "ribbon",
    "vortex",
    "venom",
    "silk",
    "crystal",
    "shroud",
    "tassel",
    "flame",
    "fire",
    "aura",
    "trail",
    "shockwave",
    "pool",
    "shadow",
)


def _v65_is_chamfer_angle(rot_xyz: Sequence[float]) -> bool:
    """Return True if any Euler axis falls in the 12-48 deg organic chamfer/bevel band."""
    for raw_ang in rot_xyz:
        ang = abs(float(raw_ang))
        if ang < 1e-4:
            continue
        mod90 = ang % 90.0
        if 12.0 <= mod90 <= 48.0:
            return True
    return False


def _v65_eval_anim_track_span(
    raw_kfs: Sequence[Mapping[str, Any]],
    channel: str,
) -> Tuple[float, float, float, float]:
    """Return (dx, dy, dz, max_abs_delta) across keyframes of a single channel."""
    pts: List[Tuple[float, float, float, float]] = []
    default_v = 1.0 if channel == "scale" else 0.0
    for kf in raw_kfs:
        if not isinstance(kf, Mapping):
            continue
        ch = str(kf.get("channel") or "rotation").lower().strip()
        if ch != channel:
            continue
        dps = kf.get("data_points") or []
        if not dps or not isinstance(dps[0], Mapping):
            continue
        dp = dps[0]
        t = float(kf.get("time") or 0.0)
        vx = _v64_kf_num(dp.get("x", default_v), default_v)
        vy = _v64_kf_num(dp.get("y", default_v), default_v)
        vz = _v64_kf_num(dp.get("z", default_v), default_v)
        pts.append((t, vx, vy, vz))
    if len(pts) < 2:
        return (0.0, 0.0, 0.0, 0.0)
    pts.sort(key=lambda r: r[0])
    xs = [p[1] for p in pts]
    ys = [p[2] for p in pts]
    zs = [p[3] for p in pts]
    dx = max(xs) - min(xs)
    dy = max(ys) - min(ys)
    dz = max(zs) - min(zs)
    # Also sum consecutive absolute steps for multi-turn spins / cyclic oscillations
    step_max = max(
        sum(abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1)),
        sum(abs(ys[i + 1] - ys[i]) for i in range(len(ys) - 1)),
        sum(abs(zs[i + 1] - zs[i]) for i in range(len(zs) - 1)),
    )
    return (dx, dy, dz, step_max)


def _compute_v65_organic_choreography_diagnostics(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    resolved_arch: str,
) -> Dict[str, Any]:
    """Compute Judge v6.5 de-boxification volume share, chamfer facet ratio, and choreography variety."""
    solid_entries: List[Tuple[float, str, str, Tuple[float, float, float]]] = []
    chamfer_hits = 0
    evaluated_cubes = 0

    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        bn_low = bname.lower()
        cn_low = c.name.lower()
        if "hitbox" in bn_low or "hitbox" in cn_low:
            continue
        if any(tok in bn_low or tok in cn_low for tok in _VFX_EXCLUDE_TOKENS):
            continue

        evaluated_cubes += 1
        bone_rot = model.bones[c.bone_idx].rotation if 0 <= c.bone_idx < len(model.bones) else (0.0, 0.0, 0.0)
        if _v65_is_chamfer_angle(c.rotation) or (
            max(abs(float(r)) for r in c.rotation) < 1e-4 and _v65_is_chamfer_angle(bone_rot)
        ):
            chamfer_hits += 1

        inf = abs(float(c.inflate))
        dx = abs(float(c.to_xyz[0]) - float(c.from_xyz[0])) + 2.0 * inf
        dy = abs(float(c.to_xyz[1]) - float(c.from_xyz[1])) + 2.0 * inf
        dz = abs(float(c.to_xyz[2]) - float(c.from_xyz[2])) + 2.0 * inf
        if min(dx, dy, dz) <= 0.12:
            continue
        vol = dx * dy * dz
        if vol > 1e-6:
            solid_entries.append((vol, c.name, bname, (round(dx, 3), round(dy, 3), round(dz, 3))))

    total_solid_vol = sum(e[0] for e in solid_entries)
    if solid_entries and total_solid_vol > 1e-6:
        largest = max(solid_entries, key=lambda e: e[0])
        max_share = round(largest[0] / total_solid_vol, 4)
        largest_name = largest[1]
        largest_bone = largest[2]
        largest_dims = list(largest[3])
    else:
        max_share = 0.0
        largest_name = ""
        largest_bone = ""
        largest_dims = [0.0, 0.0, 0.0]

    chamfer_ratio = round(chamfer_hits / float(max(1, evaluated_cubes)), 4)

    # Choreography variety across action clips (non-idle, non-walk, non-death; fallback to all clips)
    raw_anims = [a for a in (raw_data.get("animations") or []) if isinstance(a, Mapping)]
    passive_kw = ("idle", "wait", "stand", "breath", "walk", "run", "move", "death", "die")
    action_anims = [
        a for a in raw_anims
        if not any(kw in str(a.get("name") or "").lower() for kw in passive_kw)
    ]
    if not action_anims:
        action_anims = list(raw_anims)

    max_root_dy = 0.0
    max_root_dxz = 0.0
    max_body_spin_yaw = 0.0
    max_secondary_spin = 0.0
    active_emitters: Set[str] = set()
    active_action_bones: Set[str] = set()
    distinct_action_clips = 0

    for anim in action_anims:
        animators = anim.get("animators")
        if not isinstance(animators, Mapping) or not animators:
            continue
        clip_has_motion = False
        for uid, a_obj in animators.items():
            if not isinstance(a_obj, Mapping):
                continue
            bname = str(a_obj.get("name") or uid).strip().lower()
            kfs = a_obj.get("keyframes")
            if not isinstance(kfs, list) or len(kfs) < 2:
                continue

            px, py, pz, _ = _v65_eval_anim_track_span(kfs, "position")
            rx, ry, rz, r_step = _v65_eval_anim_track_span(kfs, "rotation")
            sx, sy, sz, _ = _v65_eval_anim_track_span(kfs, "scale")

            has_track_motion = (
                max(px, py, pz) >= 0.4
                or max(rx, ry, rz) >= 5.0
                or max(sx, sy, sz) >= 0.25
            )
            if not has_track_motion:
                continue

            clip_has_motion = True
            active_action_bones.add(bname)

            is_root_travel = any(
                bname == tok or bname.startswith(tok + "_") or tok in bname
                for tok in _V65_ROOT_TRAVEL_TOKENS
            )
            if is_root_travel:
                if py > max_root_dy:
                    max_root_dy = py
                xz_span = math.hypot(px, pz)
                if xz_span > max_root_dxz:
                    max_root_dxz = xz_span
                body_spin = max(ry, r_step if ry >= 90.0 else ry)
                if body_spin > max_body_spin_yaw:
                    max_body_spin_yaw = body_spin

            is_emitter = any(tok in bname for tok in _V65_EMITTER_ORCH_TOKENS)
            if is_emitter:
                active_emitters.add(bname)
                sec_spin = max(rx, ry, rz, r_step)
                if sec_spin > max_secondary_spin:
                    max_secondary_spin = sec_spin

        if clip_has_motion:
            distinct_action_clips += 1

    # Score components (0..100):
    # - Vertical flight / levitation / leap / sink travel (0..30)
    # - Multi-axis body spin / secondary spectacle spin (0..25)
    # - Horizontal dash / lunge / pounce travel (0..25)
    # - Multi-emitter orchestration + full-body engagement (0..20)
    s_dy = 30.0 * _clamp((max_root_dy - 1.0) / 10.0, 0.0, 1.0)
    s_dxz = 25.0 * _clamp((max_root_dxz - 1.0) / 10.0, 0.0, 1.0)
    s_body_spin = 25.0 * _clamp((max_body_spin_yaw - 20.0) / 160.0, 0.0, 1.0)
    s_sec_spin = 18.0 * _clamp((max_secondary_spin - 60.0) / 300.0, 0.0, 1.0)
    s_spin = min(25.0, max(s_body_spin, s_sec_spin))
    s_emit = 12.0 * _clamp(len(active_emitters) / 3.0, 0.0, 1.0)
    s_bones = 6.0 * _clamp(len(active_action_bones) / 8.0, 0.0, 1.0)
    s_clips = 2.0 * _clamp(distinct_action_clips / 2.0, 0.0, 1.0)
    s_orch = min(20.0, s_emit + s_bones + s_clips)

    is_static_chop = (
        max_root_dy < 1.5
        and max_root_dxz < 1.5
        and max_body_spin_yaw < 45.0
        and len(active_emitters) <= 1
        and len(active_action_bones) <= 3
    )
    variety_raw = s_dy + s_dxz + s_spin + s_orch
    if is_static_chop:
        variety_raw = min(variety_raw, 25.0)
    choreography_variety_score = round(_clamp(variety_raw, 0.0, 100.0), 2)

    return {
        "judge_version": JUDGE_VERSION,
        "max_single_cube_volume_share": max_share,
        "largest_cube_name": largest_name,
        "largest_cube_bone": largest_bone,
        "largest_cube_dims": largest_dims,
        "solid_cube_count": len(solid_entries),
        "passes_organic_volume_gate": bool(max_share <= 0.095),
        "chamfer_facet_ratio": chamfer_ratio,
        "chamfer_cube_count": chamfer_hits,
        "evaluated_cube_count": evaluated_cubes,
        "choreography_variety_score": choreography_variety_score,
        "choreography_metrics": {
            "max_root_delta_y": round(max_root_dy, 3),
            "max_root_delta_xz": round(max_root_dxz, 3),
            "max_body_spin_yaw_deg": round(max_body_spin_yaw, 2),
            "max_secondary_spin_deg": round(max_secondary_spin, 2),
            "active_vfx_emitters": len(active_emitters),
            "active_action_bones": len(active_action_bones),
            "distinct_action_clips": distinct_action_clips,
            "is_static_arm_chop_only": is_static_chop,
        },
    }


def _v71_select_primary_clips(
    animations: Mapping[str, obr.AnimationClip],
) -> List[obr.AnimationClip]:
    """Select up to 3 primary clips (walk/run, melee/attack, skill/idle) for dynamic joint testing."""
    if not animations:
        return []

    def _rank(name: str) -> Tuple[int, str]:
        low = name.lower()
        if any(k in low for k in ("walk", "run", "stride", "trot", "gallop")):
            return (0, low)
        if any(k in low for k in ("attack", "slash", "slice", "strike", "bite", "spin", "whirl")):
            return (1, low)
        if any(k in low for k in ("skill", "cast", "fly", "roar", "breath")):
            return (2, low)
        if any(k in low for k in ("idle", "stand", "wait")):
            return (3, low)
        if any(k in low for k in ("death", "die")):
            return (5, low)
        return (4, low)

    return sorted(animations.values(), key=lambda c: _rank(c.name))[:3]


def _v71_is_root_like_bone_name(name: str, parent_idx: int) -> bool:
    low = name.strip().lower()
    if parent_idx <= 0:
        return True
    return any(
        tok in low
        for tok in ("root", "pelvis", "hip", "hips", "body", "base", "main", "master", "mover", "weapon", "chassis")
    )


def _compute_v71_watertight_kinematics_and_human_score(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    geom: Mapping[str, Any],
    resolved_arch: str,
    subscores: Mapping[str, float],
    m_anim: Mapping[str, Any],
    v64_diag: Mapping[str, Any],
    v65_diag: Mapping[str, Any],
) -> Tuple[float, Dict[str, Any]]:
    """Compute Judge v7.1 watertight CSG welding, 8-frame BB 4.10 FK kinematics, and human_calibrated_score."""
    csg = geom.get("csg_welding_audit") or {}
    n_struct = int(csg.get("structural_cube_count") or 0)
    floating_ratio = float(csg.get("floating_cube_ratio") or 0.0)
    micro_float_ratio = float(csg.get("micro_floating_cube_ratio") or 0.0)
    welded_ratio = float(csg.get("welded_cube_ratio") or 0.0)
    overall_nn_sep_p50 = float(csg.get("overall_nn_sep_p50") or 0.0)
    comps = int(csg.get("disconnected_components") or (1 if n_struct > 0 else 0))
    frag_ratio = float(csg.get("fragmentation_ratio") or 0.0)
    zf_pairs = int(geom.get("coplanar_zfight_pairs") or 0)

    # Group structural cubes by bone index
    bone_struct_cubes: Dict[int, List[obr.CubePart]] = defaultdict(list)
    all_struct_cubes: List[obr.CubePart] = []
    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
            continue
        all_struct_cubes.append(c)
        bone_struct_cubes[c.bone_idx].append(c)

    if not all_struct_cubes:
        for c in model.cubes:
            all_struct_cubes.append(c)
            bone_struct_cubes[c.bone_idx].append(c)

    if n_struct == 0 and all_struct_cubes:
        n_struct = len(all_struct_cubes)

    # Rest-pose world transforms & OBBs under exact FK
    rest_mats, _ = obr.evaluate_bone_matrices(model, None, 0.0)
    rest_obbs_by_bone: Dict[int, List[oc.OBB]] = {
        bi: [_cube_world_obb(c, rest_mats[bi]) for c in clist]
        for bi, clist in bone_struct_cubes.items()
    }

    # Determine which cubes float detached from ALL other structural cubes at rest (> 0.10v)
    flat_obbs: List[Tuple[int, int, oc.OBB]] = []
    for bi, olist in rest_obbs_by_bone.items():
        for idx_o, obb in enumerate(olist):
            flat_obbs.append((bi, idx_o, obb))

    bone_detached_from_all: Dict[int, bool] = {}
    if len(flat_obbs) >= 2:
        f_mins = np.array([it[2].aabb_min for it in flat_obbs], dtype=np.float64)
        f_maxs = np.array([it[2].aabb_max for it in flat_obbs], dtype=np.float64)
        for bi, olist in rest_obbs_by_bone.items():
            other_idxs = [k for k, it in enumerate(flat_obbs) if it[0] != bi]
            if not other_idxs:
                bone_detached_from_all[bi] = False
                continue
            min_other = float("inf")
            for obb in olist:
                o_mn = obb.aabb_min
                o_mx = obb.aabb_max
                aabb_d = np.linalg.norm(
                    np.maximum(0.0, np.maximum(o_mn - f_maxs[other_idxs], f_mins[other_idxs] - o_mx)),
                    axis=1,
                )
                order = np.argsort(aabb_d)[: min(6, len(other_idxs))]
                for pos_k in order:
                    if float(aabb_d[pos_k]) >= min_other:
                        break
                    d = oc._obb_separation_distance(obb, flat_obbs[other_idxs[int(pos_k)]][2])
                    if d < min_other:
                        min_other = d
                        if min_other <= 0.10:
                            break
                if min_other <= 0.10:
                    break
            bone_detached_from_all[bi] = bool(min_other > 0.10)

    # Identify bones that carry rotation keyframes across any clip
    anim_rot_bone_uuids: Set[str] = set()
    anim_rot_bone_names: Set[str] = set()
    for clip in model.animations.values():
        for bu, am in clip.animators_by_uuid.items():
            if am.channels.get("rotation"):
                anim_rot_bone_uuids.add(bu)
                if am.bone_name:
                    anim_rot_bone_names.add(am.bone_name)

    # Collect structural parent-child joint pairs and evaluate pivot-in-socket accuracy
    eval_joints: List[Tuple[int, int]] = []
    origin_in_both = 0
    origin_checked = 0

    for bi in sorted(bone_struct_cubes.keys()):
        if bi <= 0 or bi >= len(model.bones):
            continue
        bone = model.bones[bi]
        if oc._is_floating_vfx_bone_name(bone.name):
            continue
        pi = bone.parent_idx
        hops = 0
        while pi > 0 and pi not in bone_struct_cubes and hops < 2:
            if oc._is_floating_vfx_bone_name(model.bones[pi].name):
                pi = -1
                break
            pi = model.bones[pi].parent_idx
            hops += 1
        if pi <= 0 or pi not in bone_struct_cubes:
            continue
        if oc._is_floating_vfx_bone_name(model.bones[pi].name):
            continue

        p_obbs = rest_obbs_by_bone[pi]
        c_obbs = rest_obbs_by_bone[bi]
        r_gap = min(oc._obb_separation_distance(po, co) for po in p_obbs for co in c_obbs)
        is_detached = bone_detached_from_all.get(bi, False)

        # Include rest-connected skeletal joints AND globally detached floating limbs,
        # while excluding non-adjacent sibling cloth/cape chains that touch another bone at rest.
        if r_gap <= 0.15 or is_detached:
            eval_joints.append((pi, bi))
            is_anim = (bone.uuid in anim_rot_bone_uuids) or (bone.name in anim_rot_bone_names)
            if is_anim or not anim_rot_bone_uuids:
                origin_checked += 1
                parent_mat = rest_mats[bone.parent_idx] if bone.parent_idx >= 0 else np.eye(4, dtype=np.float64)
                orig_local = np.array(bone.origin, dtype=np.float64)
                world_orig = parent_mat[:3, :3] @ orig_local + parent_mat[:3, 3]
                dp = min(oc._point_to_obb_distance(world_orig, po) for po in p_obbs)
                dc = min(oc._point_to_obb_distance(world_orig, co) for co in c_obbs)
                if dp <= 0.25 and dc <= 0.25:
                    origin_in_both += 1

    # 8-frame dynamic joint gap evaluation across up to 3 primary clips under exact BB 4.10/5.0 FK
    clips = _v71_select_primary_clips(model.animations)
    joint_frame_gaps: List[float] = []
    torn_bones: Set[int] = set()
    if clips and eval_joints:
        for clip in clips:
            clen = max(0.0, float(clip.length))
            times = [0.0] if clen <= 1e-6 else [clen * k / 8.0 for k in range(8)]
            for t_sec in times:
                wm, am = obr.evaluate_bone_matrices(model, clip, t_sec)
                posed_cache: Dict[int, List[oc.OBB]] = {}
                for pi, bi in eval_joints:
                    if not (am[pi] and am[bi]):
                        continue
                    if pi not in posed_cache:
                        posed_cache[pi] = [_cube_world_obb(c, wm[pi]) for c in bone_struct_cubes[pi]]
                    if bi not in posed_cache:
                        posed_cache[bi] = [_cube_world_obb(c, wm[bi]) for c in bone_struct_cubes[bi]]
                    mg = float("inf")
                    for po in posed_cache[pi]:
                        for co in posed_cache[bi]:
                            d = oc._obb_separation_distance(po, co)
                            if d < mg:
                                mg = d
                                if mg <= 1e-6:
                                    break
                        if mg <= 1e-6:
                            break
                    if not math.isfinite(mg):
                        mg = 0.0
                    joint_frame_gaps.append(mg)
                    if mg > 0.30:
                        torn_bones.add(bi)

    dynamic_joint_gap_max = float(max(joint_frame_gaps)) if joint_frame_gaps else 0.0
    dynamic_joint_gap_p95 = float(np.quantile(joint_frame_gaps, 0.95)) if joint_frame_gaps else 0.0
    if origin_checked > 0:
        origin_in_socket_ratio = float(origin_in_both / float(origin_checked))
    else:
        origin_in_socket_ratio = 1.0 if floating_ratio <= 0.05 else 0.4

    # Max single cube volume share across solid structural cubes
    solid_vols: List[float] = []
    for c in all_struct_cubes:
        inf = c.inflate
        dx = abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * inf
        dy = abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * inf
        dz = abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * inf
        if min(dx, dy, dz) <= oc.THIN_PLANE_MAX_THICKNESS_VOXELS + 1e-6:
            continue
        vol = dx * dy * dz
        if vol > 1e-6:
            solid_vols.append(vol)
    total_solid_vol = sum(solid_vols) or 1.0
    max_single_vol_share = max((v / total_solid_vol for v in solid_vols), default=0.0)

    # Biomechanical animation hygiene & kinematics score (0..100)
    total_rp_kfs = 0
    smooth_rp_kfs = 0
    tearing_pos_kfs = 0
    bone_by_uuid = {b.uuid: b for b in model.bones}
    bone_by_name = {b.name: b for b in model.bones}
    for anim in raw_data.get("animations") or []:
        if not isinstance(anim, Mapping):
            continue
        clip_low = str(anim.get("name") or "").lower()
        is_death = ("death" in clip_low) or ("die" in clip_low)
        for a_uid, am in (anim.get("animators") or {}).items():
            if not isinstance(am, Mapping):
                continue
            b_node = bone_by_uuid.get(str(a_uid)) or bone_by_name.get(str(am.get("name") or ""))
            b_name = b_node.name if b_node is not None else str(am.get("name") or "")
            p_idx = b_node.parent_idx if b_node is not None else 0
            is_vfx = oc._is_floating_vfx_bone_name(b_name)
            is_root_like = _v71_is_root_like_bone_name(b_name, p_idx)
            for kf in am.get("keyframes") or []:
                if not isinstance(kf, Mapping):
                    continue
                ch = str(kf.get("channel") or "").lower()
                interp = str(kf.get("interpolation") or "linear").lower()
                if ch in ("rotation", "position") and not is_death:
                    total_rp_kfs += 1
                    if interp in ("catmullrom", "bezier"):
                        smooth_rp_kfs += 1
                if ch == "position" and not is_root_like and not is_vfx:
                    dps = kf.get("data_points") or []
                    if isinstance(dps, Mapping):
                        dps = [dps]
                    for dp in dps:
                        if not isinstance(dp, Mapping):
                            continue
                        vx = _v64_kf_num(dp.get("x"), 0.0)
                        vy = _v64_kf_num(dp.get("y"), 0.0)
                        vz = _v64_kf_num(dp.get("z"), 0.0)
                        if math.sqrt(vx * vx + vy * vy + vz * vz) > 1.5:
                            tearing_pos_kfs += 1

    smooth_ratio = float(smooth_rp_kfs / total_rp_kfs) if total_rp_kfs > 0 else 0.7
    anim_sub = float(subscores.get("animation_fluidity_and_physics", 0.0))
    choreo_score = float(v65_diag.get("choreography_variety_score", 60.0))
    has_dup_clips = bool((v64_diag.get("commercial_anim_states") or {}).get("has_duplicate_clips", False))
    pelvis_active = bool(m_anim.get("pelvis_bob_detected", True)) if "pelvis_bob_detected" in m_anim else (anim_sub >= 10.0)
    chain_lag_ok = bool(m_anim.get("has_chain_phase_lag", anim_sub >= 12.0))

    biomech_raw = 100.0 * (
        0.42 * _clamp(anim_sub / 18.0, 0.0, 1.0)
        + 0.22 * _clamp(choreo_score / 80.0, 0.0, 1.0)
        + 0.24 * _clamp(smooth_ratio, 0.0, 1.0)
        + 0.06 * (1.0 if pelvis_active else 0.0)
        + 0.06 * (1.0 if chain_lag_ok else 0.0)
    )
    if has_dup_clips:
        biomech_raw -= 18.0
    biomech_raw -= min(22.0, tearing_pos_kfs * 3.5)
    biomech_kinematics_score = round(_clamp(biomech_raw, 0.0, 100.0), 2)

    # Visual craft & structural detail richness (0..1)
    vis_sub_ratio = _clamp(
        (
            float(subscores.get("albedo_material_fidelity", 0.0))
            + float(subscores.get("silhouette_and_proportions", 0.0))
            + float(subscores.get("uv_bleed_and_pixel_craft", 0.0))
        )
        / 50.0,
        0.0,
        1.0,
    )
    density_bonus = _clamp(n_struct / 110.0, 0.35, 1.0)
    visual_craft_norm = 0.72 * vis_sub_ratio + 0.28 * density_bonus

    # 1. Watertight Anti-Float & Connectivity (26.0 pts)
    eff_float = max(floating_ratio, 0.75 * micro_float_ratio)
    if eff_float <= 0.03:
        float_s = 1.0
    elif eff_float <= 0.15:
        float_s = 1.0 - 0.45 * ((eff_float - 0.03) / 0.12)
    else:
        float_s = max(0.0, 0.55 * (1.0 - (eff_float - 0.15) / 0.45))
    conn_s = 1.0 if comps <= 1 else max(0.0, 1.0 - frag_ratio * 2.2)
    watertight_pts = 26.0 * (0.65 * float_s + 0.35 * conn_s)

    # 2. CSG Volume Welding (18.0 pts)
    weld_s = 1.0 if welded_ratio >= 0.78 else (welded_ratio / 0.78) ** 1.15
    welding_pts = 18.0 * weld_s

    # 3. Coplanar Z-Fighting (6.0 pts; strict 0 for gate pass)
    if zf_pairs == 0:
        zfight_pts = 6.0
    else:
        zf_rate = zf_pairs / float(max(1, n_struct))
        zfight_pts = max(0.0, 6.0 - min(6.0, 1.2 + zf_rate * 15.0))

    # 4. Dynamic Joint Cohesion across 8 frames under exact BB 4.10 FK (14.0 pts)
    if dynamic_joint_gap_max <= 0.10:
        dyn_s = 1.0
    elif dynamic_joint_gap_max <= 0.30:
        dyn_s = 1.0 - 0.50 * ((dynamic_joint_gap_max - 0.10) / 0.20)
    else:
        d_max_s = max(0.0, 0.50 * (1.0 - (dynamic_joint_gap_max - 0.30) / 1.20))
        d_p95_s = 1.0 if dynamic_joint_gap_p95 <= 0.10 else max(0.0, 1.0 - dynamic_joint_gap_p95 / 0.80)
        dyn_s = 0.55 * d_max_s + 0.45 * d_p95_s
        if eval_joints and (len(torn_bones) / float(len(eval_joints))) > 0.15:
            dyn_s = min(dyn_s, 0.30)
    dynamic_joint_pts = 14.0 * dyn_s

    # 5. Socket Pivot Accuracy (8.0 pts)
    sock_s = 1.0 if origin_in_socket_ratio >= 0.70 else (origin_in_socket_ratio / 0.70)
    origin_in_socket_pts = 8.0 * sock_s

    # 6. Organic De-Boxification (10.0 pts)
    if max_single_vol_share <= 0.09:
        debox_s = 1.0
    elif max_single_vol_share <= 0.14:
        debox_s = 1.0 - 0.35 * ((max_single_vol_share - 0.09) / 0.05)
    else:
        debox_s = max(0.0, 0.65 * (1.0 - (max_single_vol_share - 0.14) / 0.22))
    debox_pts = 10.0 * debox_s

    # 7. Biomechanical Kinematics (10.0 pts) + Visual Craft Anchor (8.0 pts)
    biomech_pts = 10.0 * (biomech_kinematics_score / 100.0)
    visual_craft_pts = 8.0 * visual_craft_norm

    raw_human = (
        watertight_pts
        + welding_pts
        + zfight_pts
        + dynamic_joint_pts
        + origin_in_socket_pts
        + debox_pts
        + biomech_pts
        + visual_craft_pts
    )

    # Continuous structural integrity multiplier: 1.0 on watertight pro rigs, drops smoothly when exploded
    float_excess = max(0.0, eff_float - 0.03)
    weld_deficit = max(0.0, 0.75 - welded_ratio) / 0.75
    integrity_mult = 1.0 - 0.19 * min(1.0, float_excess / 0.70) - 0.10 * (weld_deficit ** 1.35) * min(
        1.0, (float_excess + frag_ratio) / 0.55
    )
    integrity_mult = _clamp(integrity_mult, 0.71, 1.0)

    # Subtle realism scaling so hand-crafted pro exemplars land cleanly in 80-94/100
    human_score = raw_human * integrity_mult * 0.96
    if n_struct == 0:
        human_score = 0.0
    human_calibrated_score = round(_clamp(human_score, 0.0, 100.0), 2)

    v71_diag = {
        "judge_version": JUDGE_VERSION,
        "format_version": f"{model.format_version[0]}.{model.format_version[1]}",
        "archetype": resolved_arch,
        "human_calibrated_score": human_calibrated_score,
        "human_grade": _grade_from_score(human_calibrated_score),
        "structural_cube_count": n_struct,
        "floating_cube_ratio": round(floating_ratio, 4),
        "micro_floating_cube_ratio": round(micro_float_ratio, 4),
        "welded_cube_ratio": round(welded_ratio, 4),
        "overall_nn_sep_p50": round(overall_nn_sep_p50, 4),
        "coplanar_zfight_pairs": zf_pairs,
        "disconnected_components": comps,
        "fragmentation_ratio": round(frag_ratio, 4),
        "dynamic_joint_gap_max": round(dynamic_joint_gap_max, 4),
        "dynamic_joint_gap_p95": round(dynamic_joint_gap_p95, 4),
        "dynamic_torn_joints": len(torn_bones),
        "dynamic_clips_sampled": [c.name for c in clips],
        "origin_in_socket_ratio": round(origin_in_socket_ratio, 4),
        "origin_checked_joints": origin_checked,
        "max_single_cube_volume_share": round(max_single_vol_share, 4),
        "biomech_kinematics_score": biomech_kinematics_score,
        "integrity_multiplier": round(integrity_mult, 4),
        "component_scores": {
            "watertight_anti_float": round(watertight_pts, 2),
            "csg_volume_welding": round(welding_pts, 2),
            "coplanar_zfight": round(zfight_pts, 2),
            "dynamic_joint_cohesion": round(dynamic_joint_pts, 2),
            "origin_in_socket": round(origin_in_socket_pts, 2),
            "organic_deboxification": round(debox_pts, 2),
            "biomech_kinematics": round(biomech_pts, 2),
            "visual_craft_anchor": round(visual_craft_pts, 2),
        },
        "gates": {
            "passes_watertight_gate": bool(floating_ratio <= 0.03 and comps <= 1),
            "passes_csg_weld_gate": bool(welded_ratio >= 0.78),
            "passes_zero_zfight_gate": bool(zf_pairs == 0),
            "passes_dynamic_joint_gate": bool(dynamic_joint_gap_max <= 0.10),
            "passes_socket_pivot_gate": bool(origin_in_socket_ratio >= 0.70),
            "passes_debox_gate": bool(max_single_vol_share <= 0.09),
        },
    }
    return human_calibrated_score, v71_diag


# ---------------------------------------------------------------------------
# 3d. Judge v7.2 Critic-Calibrated Audit (VFX Clutter, Floor-Clip, Pose, R8)
# ---------------------------------------------------------------------------

_V72_HITBOX_TOKENS: Tuple[str, ...] = (
    "hitbox",
    "subhitbox",
    "sub_hitbox",
    "b_hitbox",
    "collision",
    "bounding_box",
    "locator",
    "nametag",
    "camera",
    "p_seat",
    "seat",
)

_V72_BODY_CORE_TOKENS: Tuple[str, ...] = (
    "body",
    "torso",
    "chest",
    "pelvis",
    "hips",
    "hip",
    "head",
    "h_head",
    "skull",
    "neck",
    "spine",
    "waist",
    "abdomen",
    "thorax",
    "upper_body",
    "lower_body",
    "shroud_upper",
    "jaw",
    "snout",
    "visor",
    "helmet",
    "kabuto",
)

_V72_TORSO_SPIN_TOKENS: Tuple[str, ...] = (
    "torso",
    "body",
    "chest",
    "pelvis",
    "waist",
    "upper_body",
    "hips",
    "root",
)

_V72_WEAPON_KFX_TOKENS: Tuple[str, ...] = (
    "kfx",
    "kill_effect",
    "killeffect",
    "chains",
    "weapon",
    "sword",
    "greatsword",
    "katana",
    "scythe",
    "battleaxe",
    "pickaxe",
    "axe",
    "spear",
    "halberd",
    "dagger",
)

_V72_VFX_CLUTTER_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "ef_",
    "rune",
    "glint",
    "float",
    "orbit",
    "aura",
    "sparkle",
    "particle",
    "coil",
    "chain",
    "wisp",
    "orb",
    "halo",
    "shard",
    "star",
    "crystal",
    "silk",
    "domino",
)


def _v72_is_hitbox_name(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low:
        return False
    if low.startswith("ob_"):
        return True
    return any(tok in low for tok in _V72_HITBOX_TOKENS)


def _v72_is_arm_bone_name(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low or _v72_is_hitbox_name(low) or oc._is_floating_vfx_bone_name(low):
        return False
    if any(ex in low for ex in ("wing", "leg", "tail", "weapon", "sword", "scythe", "axe", "shield", "forearm", "wrist", "hand")):
        return False
    tokens = [t for t in re.split(r"[^a-z0-9]+", low) if t]
    if "arm" in tokens or "arms" in tokens or "shoulder" in tokens or "bicep" in tokens:
        return True
    if any(t in ("arml", "armr", "larm", "rarm") for t in tokens):
        return True
    return False


def _v72_has_flipbook_texture(raw_data: Mapping[str, Any]) -> bool:
    for tex in raw_data.get("textures") or []:
        if not isinstance(tex, Mapping):
            continue
        for k, v in tex.items():
            if "mcmeta" in str(k).lower() and v not in (None, False, "", 0, [], {}):
                return True
        if isinstance(tex.get("animation"), Mapping) and bool(tex.get("animation")):
            return True
        w = oac._safe_float(tex.get("width"), 0.0)
        h = oac._safe_float(tex.get("height"), 0.0)
        if w > 0.0 and h >= 2.0 * w:
            return True
        ft = oac._safe_float(tex.get("frame_time"), 0.0)
        if ft > 1.0:
            return True
    return False


def _v72_frame_normalized_uv_metrics(raw_data: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute UV texel metrics while treating vertical flipbook strips as single-frame height."""
    textures = raw_data.get("textures") or []
    if not isinstance(textures, list) or not textures:
        return oac._compute_uv_texel_metrics(raw_data)

    patched_texs: List[Any] = []
    modified = False
    for tex in textures:
        if not isinstance(tex, Mapping):
            patched_texs.append(tex)
            continue
        w = oac._safe_float(tex.get("width"), 0.0)
        h = oac._safe_float(tex.get("height"), 0.0)
        uv_h = oac._safe_float(tex.get("uv_height"), 0.0)
        is_flip = (w > 0.0 and h >= 2.0 * w) or any(
            "mcmeta" in str(k).lower() and v not in (None, False, "", 0, [], {})
            for k, v in tex.items()
        )
        if is_flip and w > 0.0 and h > w:
            frame_h = uv_h if (uv_h > 0.0 and uv_h < h) else w
            t_copy = dict(tex)
            t_copy["height"] = frame_h
            patched_texs.append(t_copy)
            modified = True
        else:
            patched_texs.append(tex)

    if not modified:
        return oac._compute_uv_texel_metrics(raw_data)
    shallow = dict(raw_data)
    shallow["textures"] = patched_texs
    return oac._compute_uv_texel_metrics(shallow)


def _v72_find_idle_hidden_bone_indices(model: obr.LoadedModel) -> Set[int]:
    """Return bone indices that stay scaled near zero throughout the idle clip."""
    idle_clip: Optional[obr.AnimationClip] = None
    for clip in model.animations.values():
        low = clip.name.lower()
        if low == "idle" or low.startswith("idle_"):
            idle_clip = clip
            break
    if idle_clip is None:
        return set()

    clen = max(0.0, float(idle_clip.length))
    times = [0.0] if clen <= 1e-6 else [clen * k / 6.0 for k in range(7)]
    ever_visible: Set[int] = set()
    for t_sec in times:
        _, active_mask = obr.evaluate_bone_matrices(model, idle_clip, t_sec)
        for bi in range(len(model.bones)):
            if active_mask[bi]:
                ever_visible.add(bi)
    return {bi for bi in range(len(model.bones)) if bi not in ever_visible}


def _v72_eval_bone_rot_deg(
    model: obr.LoadedModel,
    clip: obr.AnimationClip,
    bone_idx: int,
    t_sec: float,
) -> Tuple[float, float, float]:
    """Evaluate total local Euler rotation (rest + animated with exact BB 4.10/5.0 signs)."""
    bone = model.bones[bone_idx]
    rx_rest, ry_rest, rz_rest = bone.rotation
    am = clip.animators_by_uuid.get(bone.uuid) or clip.animators_by_name.get(bone.name)
    if am is None or "rotation" not in am.channels or not am.channels["rotation"]:
        return (float(rx_rest), float(ry_rest), float(rz_rest))
    is_loop = clip.loop in ("loop", "true")
    dx, dy, dz = obr._eval_channel(am.channels["rotation"], t_sec, clip.length, is_loop, (0.0, 0.0, 0.0))
    if model.format_version < (5, 0):
        return (float(rx_rest - dx), float(ry_rest - dy), float(rz_rest + dz))
    return (float(rx_rest + dx), float(ry_rest + dy), float(rz_rest + dz))


def _compute_v72_critic_calibrated_audit(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    resolved_arch: str,
    human_calibrated_score: float,
    v71_diag: Mapping[str, Any],
    prescriptions: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Compute Judge v7.2 critic-calibrated penalties closing automated-vs-human blind spots."""
    rest_mats, _ = obr.evaluate_bone_matrices(model, None, 0.0)
    model_name_low = (model.name or "").strip().lower()
    is_weapon_or_kfx = (resolved_arch == "weapon_3d") or any(
        tok in model_name_low for tok in _V72_WEAPON_KFX_TOKENS
    )

    # 1. Unattached decorative/VFX chain & rune clutter audit (evaluating ALL visible non-hitbox cubes)
    vis_cubes: List[obr.CubePart] = []
    vis_obbs: List[oc.OBB] = []
    vis_is_vfx: List[bool] = []
    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
            continue
        vis_cubes.append(c)
        vis_obbs.append(_cube_world_obb(c, rest_mats[c.bone_idx]))
        bn_low = bname.lower()
        cn_low = c.name.lower()
        vis_is_vfx.append(
            bool(
                oc._is_floating_vfx_bone_name(bname)
                or oc._is_floating_vfx_bone_name(c.name)
                or any(tok in bn_low or tok in cn_low for tok in _V72_VFX_CLUTTER_TOKENS)
            )
        )

    idle_hidden_bones = _v72_find_idle_hidden_bone_indices(model)
    n_vis = len(vis_cubes)
    detached_all_count = 0
    detached_vfx_count = 0
    detached_unhidden_count = 0
    detached_hidden_idle_count = 0
    detached_island_count = 0
    detached_cube_names: List[str] = []

    if n_vis >= 2:
        # Use BFS connected components over all visible non-hitbox cubes (<= 0.15v separation)
        # so multi-cube floating islands (e.g. orbit crystal pairs, broken chain loops) are caught.
        a_mins = np.array([o.aabb_min for o in vis_obbs], dtype=np.float64)
        a_maxs = np.array([o.aabb_max for o in vis_obbs], dtype=np.float64)
        adj_vis: List[List[int]] = [[] for _ in range(n_vis)]
        for i in range(n_vis):
            oi = vis_obbs[i]
            if i + 1 >= n_vis:
                continue
            aabb_d = np.linalg.norm(
                np.maximum(0.0, np.maximum(oi.aabb_min - a_maxs[i + 1 :], a_mins[i + 1 :] - oi.aabb_max)),
                axis=1,
            )
            cands = np.nonzero(aabb_d <= 0.16)[0]
            for rel_j in cands:
                j = i + 1 + int(rel_j)
                if oc._obb_separation_distance(oi, vis_obbs[j]) <= 0.15:
                    adj_vis[i].append(j)
                    adj_vis[j].append(i)

        visited_vis = [False] * n_vis
        vis_components: List[List[int]] = []
        for i in range(n_vis):
            if visited_vis[i]:
                continue
            comp: List[int] = []
            q_vis: deque[int] = deque([i])
            visited_vis[i] = True
            while q_vis:
                u = q_vis.popleft()
                comp.append(u)
                for v in adj_vis[u]:
                    if not visited_vis[v]:
                        visited_vis[v] = True
                        q_vis.append(v)
            vis_components.append(comp)

        if len(vis_components) > 1:
            # Anchor primary component by largest non-VFX cube count (tie-break by total cube count).
            vis_components.sort(
                key=lambda comp: (sum(1 for idx in comp if not vis_is_vfx[idx]), len(comp)),
                reverse=True,
            )
            detached_island_count = len(vis_components) - 1
            for comp in vis_components[1:]:
                for idx in comp:
                    detached_all_count += 1
                    if vis_is_vfx[idx]:
                        detached_vfx_count += 1
                    is_hidden_idle = (not is_weapon_or_kfx) and (vis_cubes[idx].bone_idx in idle_hidden_bones)
                    if is_hidden_idle:
                        detached_hidden_idle_count += 1
                    else:
                        detached_unhidden_count += 1
                    if len(detached_cube_names) < 20:
                        detached_cube_names.append(vis_cubes[idx].name)

    detached_all_ratio = round(float(detached_all_count / max(1, n_vis)), 4)
    eff_detached = (
        float(detached_all_count)
        if is_weapon_or_kfx
        else (float(detached_unhidden_count) + 0.50 * float(detached_hidden_idle_count))
    )
    eff_detached_ratio = float(eff_detached / max(1, n_vis))

    pen_abs = 0.0
    if detached_all_count > 8 and eff_detached > 8.0:
        pen_abs = min(16.0, 4.5 + (eff_detached - 8.0) * 1.15)
    elif is_weapon_or_kfx and detached_all_count >= 5:
        pen_abs = min(14.0, 3.5 + (detached_all_count - 4.0) * 1.10)

    pen_ratio = 0.0
    if is_weapon_or_kfx and detached_all_ratio > 0.20:
        pen_ratio = min(16.0, 5.5 + (detached_all_ratio - 0.20) * 32.0)
    elif (not is_weapon_or_kfx) and eff_detached_ratio > 0.22 and eff_detached >= 6.0:
        pen_ratio = min(14.0, 4.0 + (eff_detached_ratio - 0.22) * 28.0)

    floating_vfx_clutter_penalty = round(
        min(22.0, max(pen_abs, pen_ratio) + 0.30 * min(pen_abs, pen_ratio)),
        2,
    )

    if floating_vfx_clutter_penalty > 0.0 and prescriptions is not None:
        _add_prescription(
            prescriptions,
            code="V72_FLOATING_VFX_CLUTTER",
            axis="geometry_cleanliness",
            severity="major",
            summary=(
                f"Detected {detached_all_count}/{n_vis} ({detached_all_ratio:.1%}) unattached floating cubes "
                f"(including {detached_vfx_count} VFX/rune/chain cubes); penalty=-{floating_vfx_clutter_penalty}."
            ),
            measured={
                "detached_all_cube_count": detached_all_count,
                "detached_vfx_cube_count": detached_vfx_count,
                "detached_all_ratio": detached_all_ratio,
            },
            target={"detached_all_cube_count_max": 8, "weapon_kfx_detached_ratio_max": 0.20},
            fix="Weld decorative chain links/coils and remove excessive detached floating rune/glint debris cubes.",
        )

    # 2. Floor-clipping & pancake pose check across walk/attack/skill/idle clips via exact BB 4.10/5.0 FK
    _v72_skip_clip_tokens = (
        "death",
        "die",
        "dead",
        "defeat",
        "collapse",
        "spawn",
        "intro",
        "climb",
        "emerge",
        "burrow",
        "dig",
        "appear",
        "beginning",
    )
    non_death_clips: List[obr.AnimationClip] = []
    for clip in model.animations.values():
        clow = clip.name.lower()
        if any(k in clow for k in _v72_skip_clip_tokens):
            continue
        non_death_clips.append(clip)

    def _v72_clip_priority(clip: obr.AnimationClip) -> Tuple[int, str]:
        clow = clip.name.lower()
        if any(k in clow for k in ("attack", "slash", "strike", "slam", "bite", "cleave")):
            return (0, clow)
        if any(k in clow for k in ("skill", "cast", "roar", "breath", "nova", "ult", "special")):
            return (1, clow)
        if any(k in clow for k in ("walk", "run", "stride", "trot", "gallop", "fly")):
            return (2, clow)
        if any(k in clow for k in ("idle", "stand", "wait")):
            return (3, clow)
        return (4, clow)

    sampled_clips = sorted(non_death_clips, key=_v72_clip_priority)[:6]

    floor_clip_depth_vox = 0.0
    pancake_drop_vox = 0.0
    floor_clip_events: List[Dict[str, Any]] = []
    check_floor_clip = resolved_arch not in ("weapon_3d", "wings")

    if check_floor_clip and sampled_clips:
        body_cubes: List[Tuple[obr.CubePart, str, float]] = []
        fallback_cubes: List[Tuple[obr.CubePart, str, float]] = []
        for c in model.cubes:
            bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
            if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
                continue
            if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
                continue
            rest_corners = _cube_world_corners(c, rest_mats[c.bone_idx])
            rest_min_y = float(rest_corners[:, 1].min())
            bn_low = bname.lower()
            cn_low = c.name.lower()
            is_body = any(tok in bn_low or tok in cn_low for tok in _V72_BODY_CORE_TOKENS)
            if is_body and rest_min_y >= -1.0:
                body_cubes.append((c, bname, rest_min_y))
            elif rest_min_y >= 2.0:
                fallback_cubes.append((c, bname, rest_min_y))

        target_body_cubes = body_cubes if body_cubes else fallback_cubes
        worst_floor_by_clip_bone: Dict[Tuple[str, str], Dict[str, Any]] = {}

        if target_body_cubes:
            for clip in sampled_clips:
                clen = max(0.0, float(clip.length))
                t_set: Set[float] = {0.0}
                if clen > 1e-6:
                    for k in range(13):
                        t_set.add(round(clen * k / 12.0, 4))
                for am in clip.animators_by_uuid.values():
                    bn_low = am.bone_name.lower()
                    if any(tok in bn_low for tok in _V72_BODY_CORE_TOKENS) or bn_low == "root":
                        for ch_list in am.channels.values():
                            for kf in ch_list:
                                t_set.add(round(max(0.0, min(clen, float(kf.time))), 4))
                sample_times = sorted(t_set)
                if len(sample_times) > 32:
                    idxs = np.linspace(0, len(sample_times) - 1, 32, dtype=int)
                    sample_times = [sample_times[int(i)] for i in idxs]

                # Check severe vertical pancake drop on body/pelvis/root position channels
                is_loop_clip = clip.loop in ("loop", "true")
                for am in clip.animators_by_uuid.values():
                    bn_low = am.bone_name.lower()
                    if bn_low in ("root", "body", "pelvis", "hips", "torso") and am.channels.get("position"):
                        for t_sec in sample_times:
                            _, py, _ = obr._eval_channel(
                                am.channels["position"], t_sec, clip.length, is_loop_clip, (0.0, 0.0, 0.0)
                            )
                            if py <= -6.0 and (-py) > pancake_drop_vox:
                                pancake_drop_vox = float(-py)

                for t_sec in sample_times:
                    wm, am_mask = obr.evaluate_bone_matrices(model, clip, t_sec)
                    for c, bname, _ in target_body_cubes:
                        if not am_mask[c.bone_idx]:
                            continue
                        corners = _cube_world_corners(c, wm[c.bone_idx])
                        y_min = float(corners[:, 1].min())
                        if y_min < -2.0:
                            depth = -y_min
                            if depth > floor_clip_depth_vox:
                                floor_clip_depth_vox = depth
                            key = (clip.name, bname)
                            prev = worst_floor_by_clip_bone.get(key)
                            if prev is None or depth > prev["clip_depth_vox"]:
                                worst_floor_by_clip_bone[key] = {
                                    "clip": clip.name,
                                    "time": round(float(t_sec), 3),
                                    "bone": bname,
                                    "cube": c.name,
                                    "min_y_vox": round(y_min, 3),
                                    "clip_depth_vox": round(depth, 3),
                                }

        floor_clip_events = sorted(
            worst_floor_by_clip_bone.values(),
            key=lambda item: -float(item["clip_depth_vox"]),
        )[:10]

    floor_clip_depth_vox = round(float(floor_clip_depth_vox), 3)
    pancake_drop_vox = round(float(pancake_drop_vox), 3)
    floor_clip_flagged = bool(floor_clip_depth_vox > 2.0 or pancake_drop_vox >= 6.0)
    pen_world_clip = (
        min(18.0, 4.5 + (floor_clip_depth_vox - 2.0) * 1.8)
        if floor_clip_depth_vox > 2.0
        else 0.0
    )
    pen_pancake = (
        min(12.0, 4.0 + (pancake_drop_vox - 6.0) * 1.4)
        if pancake_drop_vox >= 6.0
        else 0.0
    )
    floor_clip_penalty = round(min(18.0, max(pen_world_clip, pen_pancake)), 2)

    if floor_clip_flagged and prescriptions is not None:
        ev0 = floor_clip_events[0] if floor_clip_events else {}
        _add_prescription(
            prescriptions,
            code="V72_FLOOR_CLIPPING_POSE",
            axis="animation_fluidity_and_physics",
            severity="critical" if floor_clip_depth_vox >= 5.0 else "major",
            summary=(
                f"Body/torso/head cube sinks to y={ev0.get('min_y_vox', -floor_clip_depth_vox)}v "
                f"(depth={floor_clip_depth_vox}v > 2.0v) during '{ev0.get('clip', 'anim')}' at t={ev0.get('time', 0)}s."
            ),
            measured={"floor_clip_depth_vox": floor_clip_depth_vox, "worst_event": ev0},
            target={"min_body_y_vox_min": -2.0},
            fix="Clamp root/body crouch drops and forward slam torso pitch so body/head geometry stays above y = -2.0v.",
        )

    # 3. Extreme unnatural T-pose / helicopter spin & multi-segment tail spider-curl detection
    extreme_pose_anomalies: List[Dict[str, Any]] = []
    torso_bone_indices: List[int] = []
    arm_bone_indices: List[int] = []
    tail_bone_indices: Set[int] = set()

    for bi, b in enumerate(model.bones):
        if bi <= 0:
            continue
        bl = b.name.lower()
        if _v72_is_hitbox_name(bl) or oc._is_floating_vfx_bone_name(bl):
            continue
        if any(tok in bl for tok in _V72_TORSO_SPIN_TOKENS):
            torso_bone_indices.append(bi)
        if _v72_is_arm_bone_name(b.name):
            arm_bone_indices.append(bi)
        if "tail" in bl:
            tail_bone_indices.add(bi)

    # Build maximal parent->child tail chains of length >= 2
    tail_children: Dict[int, List[int]] = defaultdict(list)
    tail_roots: List[int] = []
    for bi in sorted(tail_bone_indices):
        pi = model.bones[bi].parent_idx
        if pi in tail_bone_indices:
            tail_children[pi].append(bi)
        else:
            tail_roots.append(bi)

    tail_chains: List[List[int]] = []

    def _walk_tail(cur: int, path: List[int]) -> None:
        kids = tail_children.get(cur)
        if not kids:
            if len(path) >= 2:
                tail_chains.append(list(path))
            return
        for k in kids:
            _walk_tail(k, path + [k])

    for tr in tail_roots:
        _walk_tail(tr, [tr])

    max_tpose_arm_rz = 0.0
    max_tail_curl_deg = 0.0

    for clip in sampled_clips:
        clen = max(0.0, float(clip.length))
        base_times = [0.0] if clen <= 1e-6 else [clen * k / 20.0 for k in range(21)]

        # 3a. Humanoid arm T-pose lock (|rz| > 60 deg) during torso spin
        if torso_bone_indices and arm_bone_indices:
            t_set = {round(t, 4) for t in base_times}
            for bi in torso_bone_indices + arm_bone_indices:
                b = model.bones[bi]
                am = clip.animators_by_uuid.get(b.uuid) or clip.animators_by_name.get(b.name)
                if am is not None:
                    for kf in am.channels.get("rotation") or []:
                        t_set.add(round(max(0.0, min(clen, float(kf.time))), 4))
            eval_times = sorted(t_set)
            if len(eval_times) > 36:
                idxs = np.linspace(0, len(eval_times) - 1, 36, dtype=int)
                eval_times = [eval_times[int(i)] for i in idxs]

            # Evaluate cumulative torso yaw per timestamp across torso hierarchy
            torso_ry_series: List[float] = []
            for t_sec in eval_times:
                best_ry = 0.0
                for ti in torso_bone_indices:
                    cum_ry = 0.0
                    cur_i = ti
                    hops = 0
                    while cur_i > 0 and hops < 5:
                        if cur_i in torso_bone_indices:
                            cum_ry += _v72_eval_bone_rot_deg(model, clip, cur_i, t_sec)[1]
                        cur_i = model.bones[cur_i].parent_idx
                        hops += 1
                    if abs(cum_ry) > abs(best_ry):
                        best_ry = cum_ry
                torso_ry_series.append(best_ry)

            torso_spin_range = (
                float(max(torso_ry_series) - min(torso_ry_series))
                if len(torso_ry_series) >= 2
                else 0.0
            )
            if torso_spin_range >= 150.0:
                left_arms = [ai for ai in arm_bone_indices if oac._detect_side(model.bones[ai].name) == "L"]
                right_arms = [ai for ai in arm_bone_indices if oac._detect_side(model.bones[ai].name) == "R"]
                has_both_sides = bool(left_arms and right_arms)
                ry0 = torso_ry_series[0] if torso_ry_series else 0.0
                worst_tpose: Optional[Dict[str, Any]] = None
                for t_idx, t_sec in enumerate(eval_times):
                    ry_delta = abs(torso_ry_series[t_idx] - ry0)
                    spinning_here = ry_delta >= 35.0
                    if not spinning_here and len(eval_times) >= 2:
                        lo_i = max(0, t_idx - 1)
                        hi_i = min(len(eval_times) - 1, t_idx + 1)
                        dt = max(1e-4, eval_times[hi_i] - eval_times[lo_i])
                        if abs(torso_ry_series[hi_i] - torso_ry_series[lo_i]) / dt >= 55.0:
                            spinning_here = True
                    if not spinning_here:
                        continue

                    if has_both_sides:
                        best_l = max(
                            (
                                (abs(rot[2]), ai)
                                for ai in left_arms
                                for rot in (_v72_eval_bone_rot_deg(model, clip, ai, t_sec),)
                                if abs(rot[0]) < 85.0
                            ),
                            default=(0.0, -1),
                        )
                        best_r = max(
                            (
                                (abs(rot[2]), ai)
                                for ai in right_arms
                                for rot in (_v72_eval_bone_rot_deg(model, clip, ai, t_sec),)
                                if abs(rot[0]) < 85.0
                            ),
                            default=(0.0, -1),
                        )
                        if best_l[0] > 60.0 and best_r[0] > 60.0:
                            abs_rz = max(best_l[0], best_r[0])
                            dom_ai = best_l[1] if best_l[0] >= best_r[0] else best_r[1]
                            if abs_rz > max_tpose_arm_rz:
                                max_tpose_arm_rz = abs_rz
                            if worst_tpose is None or abs_rz > worst_tpose["arm_rz_deg"]:
                                worst_tpose = {
                                    "type": "tpose_helicopter_spin",
                                    "clip": clip.name,
                                    "time": round(float(t_sec), 3),
                                    "arm_bone": model.bones[dom_ai].name,
                                    "arm_rz_deg": round(abs_rz, 2),
                                    "torso_spin_deg": round(torso_spin_range, 2),
                                }
                    else:
                        for ai in arm_bone_indices:
                            arm_rx, _, arm_rz = _v72_eval_bone_rot_deg(model, clip, ai, t_sec)
                            abs_rz = abs(arm_rz)
                            if abs_rz > 60.0 and abs(arm_rx) < 85.0:
                                if abs_rz > max_tpose_arm_rz:
                                    max_tpose_arm_rz = abs_rz
                                if worst_tpose is None or abs_rz > worst_tpose["arm_rz_deg"]:
                                    worst_tpose = {
                                        "type": "tpose_helicopter_spin",
                                        "clip": clip.name,
                                        "time": round(float(t_sec), 3),
                                        "arm_bone": model.bones[ai].name,
                                        "arm_rz_deg": round(abs_rz, 2),
                                        "torso_spin_deg": round(torso_spin_range, 2),
                                    }
                if worst_tpose is not None:
                    extreme_pose_anomalies.append(worst_tpose)

        # 3b. Multi-segment tail chain cumulative curl past |sum(rx)| > 95 deg
        for chain in tail_chains:
            t_set = {round(t, 4) for t in base_times}
            for bi in chain:
                b = model.bones[bi]
                am = clip.animators_by_uuid.get(b.uuid) or clip.animators_by_name.get(b.name)
                if am is not None:
                    for kf in am.channels.get("rotation") or []:
                        t_set.add(round(max(0.0, min(clen, float(kf.time))), 4))
            eval_times = sorted(t_set)
            if len(eval_times) > 36:
                idxs = np.linspace(0, len(eval_times) - 1, 36, dtype=int)
                eval_times = [eval_times[int(i)] for i in idxs]

            worst_curl: Optional[Dict[str, Any]] = None
            for t_sec in eval_times:
                seg_rxs = [_v72_eval_bone_rot_deg(model, clip, bi, t_sec)[0] for bi in chain]
                cum_rx = float(sum(seg_rxs))
                abs_curl = abs(cum_rx)
                is_spider_curl = abs_curl > 95.0 and (
                    len(chain) >= 3
                    or (
                        len(chain) == 2
                        and seg_rxs[0] * seg_rxs[1] > 0.0
                        and min(abs(seg_rxs[0]), abs(seg_rxs[1])) >= 40.0
                    )
                )
                if is_spider_curl:
                    if abs_curl > max_tail_curl_deg:
                        max_tail_curl_deg = abs_curl
                    if worst_curl is None or abs_curl > abs(worst_curl["cumulative_rx_deg"]):
                        worst_curl = {
                            "type": "tail_spider_curl",
                            "clip": clip.name,
                            "time": round(float(t_sec), 3),
                            "chain": [model.bones[bi].name for bi in chain],
                            "cumulative_rx_deg": round(cum_rx, 2),
                        }
            if worst_curl is not None:
                extreme_pose_anomalies.append(worst_curl)

    p_tpose = min(12.0, 6.5 + (max_tpose_arm_rz - 60.0) * 0.20) if max_tpose_arm_rz > 60.0 else 0.0
    p_tail = min(12.0, 5.5 + (max_tail_curl_deg - 95.0) * 0.12) if max_tail_curl_deg > 95.0 else 0.0
    extreme_pose_penalty = round(min(18.0, p_tpose + p_tail), 2)

    if extreme_pose_anomalies and prescriptions is not None:
        a0 = extreme_pose_anomalies[0]
        _add_prescription(
            prescriptions,
            code="V72_EXTREME_POSE_ANOMALY",
            axis="animation_fluidity_and_physics",
            severity="major",
            summary=(
                f"Detected {len(extreme_pose_anomalies)} extreme pose anomaly/anomalies "
                f"(primary: {a0['type']} in '{a0['clip']}' at t={a0['time']}s)."
            ),
            measured={"anomalies": extreme_pose_anomalies[:6]},
            target={"arm_rz_during_spin_max_deg": 60.0, "tail_cumulative_rx_max_deg": 95.0},
            fix="Keep arms angled naturally during torso turns (|rz| <= 60 deg) and cap tail chain cumulative pitch (|sum(rx)| <= 95 deg).",
        )

    # 4. R8 Motion & Texel Craft integration
    r8_audit = oac.audit_motion_and_texel_craft(raw_data)
    has_flipbook = _v72_has_flipbook_texture(raw_data)
    frame_uv = _v72_frame_normalized_uv_metrics(raw_data) if has_flipbook else r8_audit

    td_cv = float(r8_audit.get("td_cv") or 0.0)
    uv_aniso_p90 = float(r8_audit.get("uv_aniso_p90") or 1.0)
    eff_td_cv = float(frame_uv.get("td_cv") or td_cv)
    eff_uv_aniso_p90 = float(frame_uv.get("uv_aniso_p90") or uv_aniso_p90)
    molang_count = int(r8_audit.get("molang_count") or 0)
    catmullrom_pct = float(r8_audit.get("catmullrom_pct") or 100.0)
    tick_snapped_pct = float(r8_audit.get("tick_snapped_pct") or 100.0)
    zero_thickness_plane_pct = float(r8_audit.get("zero_thickness_plane_pct") or 0.0)
    r8_craft_score = float(r8_audit.get("craft_score") or 0.0)

    uv_aniso_penalty = (
        round(min(10.0, 2.5 + (eff_uv_aniso_p90 - 2.2) * 2.2), 2)
        if eff_uv_aniso_p90 > 2.2
        else 0.0
    )
    td_cv_penalty = (
        round(min(4.0, (eff_td_cv - 0.35) * 10.0), 2)
        if eff_td_cv > 0.35
        else 0.0
    )
    molang_penalty = (
        round(min(8.0, 3.0 + molang_count * 0.75), 2)
        if molang_count > 0
        else 0.0
    )
    r8_uv_molang_penalty = round(min(16.0, uv_aniso_penalty + td_cv_penalty + molang_penalty), 2)

    if uv_aniso_penalty > 0.0 and prescriptions is not None:
        _add_prescription(
            prescriptions,
            code="V72_SEVERE_UV_ANISOTROPY",
            axis="uv_bleed_and_pixel_craft",
            severity="major" if eff_uv_aniso_p90 >= 3.5 else "minor",
            summary=(
                f"Severe UV texel stretch detected (uv_aniso_p90={eff_uv_aniso_p90:.2f} > 2.20, td_cv={eff_td_cv:.3f})."
            ),
            measured={"uv_aniso_p90": eff_uv_aniso_p90, "td_cv": eff_td_cv},
            target={"uv_aniso_p90_max": 1.35, "td_cv_max": 0.12},
            fix="Normalize face UVs to uniform texel density via omni_anim_craft.normalize_texel_density_uvs().",
        )
    if molang_penalty > 0.0 and prescriptions is not None:
        _add_prescription(
            prescriptions,
            code="V72_MOLANG_EXPRESSIONS_PRESENT",
            axis="animation_fluidity_and_physics",
            severity="major",
            summary=f"Detected {molang_count} Molang string expression(s) in keyframes (ModelEngine R4 requires pure numeric values).",
            measured={"molang_count": molang_count},
            target={"molang_count": 0},
            fix="Bake all Molang keyframes to 0.05s tick-snapped numeric catmullrom curves via omni_anim_craft.canonicalize_keyframes_meg4().",
        )

    total_v72_penalty = round(
        floating_vfx_clutter_penalty
        + floor_clip_penalty
        + extreme_pose_penalty
        + r8_uv_molang_penalty,
        2,
    )
    human_calibrated_v72_score = round(
        _clamp(float(human_calibrated_score) - total_v72_penalty, 0.0, 100.0),
        2,
    )

    v72_audit = {
        "audit_version": JUDGE_V72_VERSION,
        "human_calibrated_v71_score": round(float(human_calibrated_score), 2),
        "human_calibrated_v72_score": human_calibrated_v72_score,
        "human_v72_grade": _grade_from_score(human_calibrated_v72_score),
        "total_v72_penalty": total_v72_penalty,
        "visible_non_hitbox_cube_count": n_vis,
        "detached_all_cube_count": detached_all_count,
        "detached_vfx_cube_count": detached_vfx_count,
        "detached_unhidden_cube_count": detached_unhidden_count,
        "detached_island_count": detached_island_count,
        "detached_all_ratio": detached_all_ratio,
        "detached_cube_names": detached_cube_names,
        "floating_vfx_clutter_penalty": floating_vfx_clutter_penalty,
        "floor_clip_depth_vox": floor_clip_depth_vox,
        "pancake_drop_vox": pancake_drop_vox,
        "floor_clip_flagged": floor_clip_flagged,
        "floor_clip_events": floor_clip_events,
        "floor_clip_penalty": floor_clip_penalty,
        "extreme_pose_anomalies": extreme_pose_anomalies[:12],
        "extreme_pose_anomaly_count": len(extreme_pose_anomalies),
        "extreme_pose_penalty": extreme_pose_penalty,
        "td_cv": round(td_cv, 4),
        "uv_aniso_p90": round(uv_aniso_p90, 4),
        "effective_uv_aniso_p90": round(eff_uv_aniso_p90, 4),
        "has_flipbook_texture": has_flipbook,
        "molang_count": molang_count,
        "catmullrom_pct": round(catmullrom_pct, 2),
        "tick_snapped_pct": round(tick_snapped_pct, 2),
        "zero_thickness_plane_pct": round(zero_thickness_plane_pct, 2),
        "r8_craft_score": round(r8_craft_score, 2),
        "uv_aniso_penalty": uv_aniso_penalty,
        "td_cv_penalty": td_cv_penalty,
        "molang_penalty": molang_penalty,
        "r8_uv_molang_penalty": r8_uv_molang_penalty,
        "gates": {
            "passes_vfx_clutter_gate": bool(floating_vfx_clutter_penalty == 0.0),
            "passes_floor_clip_gate": bool(not floor_clip_flagged),
            "passes_extreme_pose_gate": bool(len(extreme_pose_anomalies) == 0),
            "passes_uv_aniso_gate": bool(eff_uv_aniso_p90 <= 2.2),
            "passes_zero_molang_gate": bool(molang_count == 0),
        },
    }
    return human_calibrated_v72_score, v72_audit


_THIN_PLANE_ALPHA_CUTOUT_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "slash",
    "cleave",
    "sigil",
    "rune",
    "ring",
    "circle",
    "shockwave",
    "surge",
    "burst",
    "ribbon",
    "vortex",
    "fin",
    "plume",
    "crest",
    "pelt",
    "cloud",
    "arc",
    "banner",
    "aura",
    "petal",
    "leaf",
    "hem",
    "mist",
    "wisp",
    "razor",
    "vapor",
    "steam",
    "sprig",
    "tuft",
    "veil",
    "exhaust",
    "mantle",
    "glint",
    "blossom",
)

# Solid 3D-pixel bevel trims and 6-face armor collars that share cutout substrings.
_THIN_PLANE_SOLID_EXCLUSION_TOKENS: Tuple[str, ...] = (
    "bevel_fin",
    "bevel_",
    "collar",
    "hem_bar",
    "_inlay",
)


def _audit_thin_plane_alpha_cutouts(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
) -> Dict[str, Any]:
    """Audit visible non-hitbox, non-wing thin VFX/cutout planes for wiped opaque alpha masks."""
    if not model.is_bbmodel or not isinstance(raw_data, Mapping):
        return {
            "checked_cutout_planes": 0,
            "opaque_vfx_plane_wipe_count": 0,
            "opaque_vfx_plane_wipe_penalty": 0.0,
            "flagged_opaque_planes": [],
        }

    tex_map, uv_scale_map = oss._decode_embedded_diffuse_textures(raw_data)
    if not tex_map:
        return {
            "checked_cutout_planes": 0,
            "opaque_vfx_plane_wipe_count": 0,
            "opaque_vfx_plane_wipe_penalty": 0.0,
            "flagged_opaque_planes": [],
        }

    # Reconcile pixel-space vs resolution-space UVs per texture
    tex_max_uv: Dict[str, List[float]] = {}
    for el in raw_data.get("elements") or []:
        if not isinstance(el, Mapping):
            continue
        faces_scan = el.get("faces")
        if not isinstance(faces_scan, Mapping):
            continue
        for f_dict in faces_scan.values():
            if not isinstance(f_dict, Mapping):
                continue
            tref = f_dict.get("texture")
            if tref is None or tref is False:
                continue
            tkey = str(tref)
            if tkey not in tex_map:
                continue
            uv = f_dict.get("uv")
            if isinstance(uv, (list, tuple)) and len(uv) >= 4:
                mx = tex_max_uv.setdefault(tkey, [0.0, 0.0])
                mx[0] = max(mx[0], float(uv[0]), float(uv[2]))
                mx[1] = max(mx[1], float(uv[1]), float(uv[3]))

    for tkey, arr in tex_map.items():
        uw, uh = uv_scale_map[tkey]
        mu, mv = tex_max_uv.get(tkey, [0.0, 0.0])
        if mu > uw * 1.01 and float(arr.shape[1]) >= mu * 0.99:
            uw = float(arr.shape[1])
        if mv > uh * 1.01 and float(arr.shape[0]) >= mv * 0.99:
            uh = float(arr.shape[0])
        uv_scale_map[tkey] = (max(1.0, uw), max(1.0, uh))

    elem_to_bone_name: Dict[str, str] = {}
    hidden_elem_uuids: Set[str] = set()
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {
        str(g["uuid"]): g
        for g in (raw_data.get("groups") or [])
        if isinstance(g, Mapping) and g.get("uuid")
    }

    def _walk_outliner(nodes: Any, bname: str, hidden: bool) -> None:
        if not isinstance(nodes, list):
            return
        for node in nodes:
            if isinstance(node, str):
                if node in groups_by_uuid:
                    g = groups_by_uuid[node]
                    g_hid = hidden or (g.get("visibility") is False) or (g.get("export") is False)
                    _walk_outliner(g.get("children") or [], str(g.get("name") or ""), g_hid)
                elif hidden:
                    hidden_elem_uuids.add(node)
                else:
                    elem_to_bone_name[node] = bname
            elif isinstance(node, Mapping):
                g_hid = hidden or (node.get("visibility") is False) or (node.get("export") is False)
                _walk_outliner(node.get("children") or [], str(node.get("name") or ""), g_hid)

    _walk_outliner(raw_data.get("outliner") or [], "", False)

    checked_planes = 0
    flagged_opaque_planes: List[Dict[str, Any]] = []

    for el in raw_data.get("elements") or []:
        if not isinstance(el, Mapping):
            continue
        if el.get("visibility") is False or el.get("export") is False:
            continue
        if str(el.get("type") or "cube").lower() != "cube":
            continue
        el_uid = str(el.get("uuid") or "")
        if el_uid and el_uid in hidden_elem_uuids:
            continue
        el_name = str(el.get("name") or "")
        b_name = elem_to_bone_name.get(el_uid, "")
        if oss._is_hitbox_name(el_name) or oss._is_hitbox_name(b_name):
            continue
        if oss._is_wing_cube(el_name, b_name):
            continue

        f_v = oc._safe_vec3(el.get("from"))
        t_v = oc._safe_vec3(el.get("to"))
        inf_v = float(el.get("inflate") or 0.0)
        dims = np.sort(np.abs(t_v - f_v) + 2.0 * abs(inf_v))
        min_dim = float(dims[0])
        face_area = float(dims[1] * dims[2])
        area_floor = 8.0 if min_dim <= 0.10 + 1e-6 else 24.0
        if min_dim > 0.60 + 1e-6 or face_area < area_floor:
            continue

        hay = f"{el_name} {b_name}".lower()
        if any(ex in hay for ex in _THIN_PLANE_SOLID_EXCLUSION_TOKENS):
            continue
        if not any(tok in hay for tok in _THIN_PLANE_ALPHA_CUTOUT_TOKENS):
            continue

        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        max_tf = -1.0
        for f_dict in faces.values():
            if not isinstance(f_dict, Mapping):
                continue
            tref = f_dict.get("texture")
            if tref is None or tref is False:
                continue
            tkey = str(tref)
            arr = tex_map.get(tkey)
            if arr is None:
                continue
            uv = f_dict.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            th, tw = int(arr.shape[0]), int(arr.shape[1])
            uw, uh = uv_scale_map.get(tkey, (float(tw), float(th)))
            sx = float(tw) / max(1.0, uw)
            sy = float(th) / max(1.0, uh)
            x0 = max(0, min(tw - 1, int(math.floor(min(float(uv[0]), float(uv[2])) * sx))))
            x1 = max(x0 + 1, min(tw, int(math.ceil(max(float(uv[0]), float(uv[2])) * sx))))
            y0 = max(0, min(th - 1, int(math.floor(min(float(uv[1]), float(uv[3])) * sy))))
            y1 = max(y0 + 1, min(th, int(math.ceil(max(float(uv[1]), float(uv[3])) * sy))))
            patch = arr[y0:y1, x0:x1]
            if patch.size == 0:
                continue
            tf = float((patch[:, :, 3] < 128).mean())
            if tf > max_tf:
                max_tf = tf

        if max_tf < 0.0:
            continue
        checked_planes += 1
        if max_tf < 0.05:
            flagged_opaque_planes.append(
                {
                    "cube": el_name,
                    "bone": b_name,
                    "min_dim_v": round(min_dim, 3),
                    "area_sq_v": round(face_area, 2),
                    "max_transparent_fraction": round(max_tf, 4),
                }
            )

    wipe_count = len(flagged_opaque_planes)
    wipe_penalty = 12.0 if wipe_count > 0 else 0.0
    return {
        "checked_cutout_planes": checked_planes,
        "opaque_vfx_plane_wipe_count": wipe_count,
        "opaque_vfx_plane_wipe_penalty": wipe_penalty,
        "flagged_opaque_planes": flagged_opaque_planes,
    }


def _compute_v80_clean_skin_audit(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    human_calibrated_v72_score: float,
    precomputed_raw_audit: Optional[Mapping[str, Any]] = None,
    alpha_wipe_audit: Optional[Mapping[str, Any]] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Compute Judge v8.0 anti-cube-jamming and R10 smooth-skin audit on top of v7.2."""
    if precomputed_raw_audit is not None:
        raw_audit = dict(precomputed_raw_audit)
    elif model.is_bbmodel:
        raw_audit = oss.audit_clean_topology_and_skin(raw_data)
    else:
        raw_audit = {
            "structural_cube_count": len(model.cubes),
            "solid_cube_count": len(model.cubes),
            "thin_plane_count": 0,
            "exterior_cube_jam_pairs": 0,
            "jam_per_cube": 0.0,
            "jam_examples": [],
            "rotated_solid_cube_pct": 0.0,
            "inflate_shell_pct": 0.0,
            "skin_adj_dl": 0.0,
            "skin_border_dl": 0.0,
            "skin_border_dl_median": 0.0,
            "dark_border_face_pct": 0.0,
            "skin_hf_noise_e4": 0.0,
            "skin_hf_noise_median_e4": 0.0,
            "median_uv_patch_area": 0.0,
            "has_head": False,
            "face_uv_px_min": None,
            "has_wings": False,
            "wing_0v_area_ratio": None,
            "clean_skin_score": 100.0,
            "gates": {
                "passes_zero_jam_gate": True,
                "passes_rotation_budget_gate": True,
                "passes_smooth_adj_dl_gate": True,
                "passes_zero_dark_border_gate": True,
                "passes_low_hf_noise_gate": True,
                "passes_face_uv_gate": True,
                "passes_wing_0v_gate": True,
            },
        }

    wipe_info = (
        dict(alpha_wipe_audit)
        if alpha_wipe_audit is not None
        else _audit_thin_plane_alpha_cutouts(raw_data, model)
    )
    wipe_count = int(wipe_info.get("opaque_vfx_plane_wipe_count") or 0)
    pen_alpha_wipe = float(wipe_info.get("opaque_vfx_plane_wipe_penalty") or 0.0)

    jam_per_cube = float(raw_audit.get("jam_per_cube") or 0.0)
    rot_pct = float(raw_audit.get("rotated_solid_cube_pct") or 0.0)
    adj_dl = float(raw_audit.get("skin_adj_dl") or 0.0)
    bdr_dl = abs(float(raw_audit.get("skin_border_dl") or 0.0))
    hf_e4 = float(raw_audit.get("skin_hf_noise_e4") or 0.0)
    has_head = bool(raw_audit.get("has_head"))
    face_px = raw_audit.get("face_uv_px_min")
    has_wings = bool(raw_audit.get("has_wings"))
    wing_ratio = raw_audit.get("wing_0v_area_ratio")

    # Keep raw_audit telemetry intact, but remove penalties against intentional
    # inflate armor layers, purposeful angled plates, and rich material edge dL contrast.
    pen_jam = 0.0
    pen_rot = 0.0
    pen_adj = 0.0
    pen_bdr = 0.0
    pen_hf = round(min(6.0, (hf_e4 - 140.0) * 0.04 + 1.0), 2) if hf_e4 > 140.0 else 0.0
    pen_face = (
        round(min(4.0, (16.0 - float(face_px)) * 0.4), 2)
        if (has_head and face_px is not None and float(face_px) < 16.0)
        else 0.0
    )
    pen_wing = (
        round(min(6.0, (0.75 - float(wing_ratio)) * 9.0), 2)
        if (has_wings and wing_ratio is not None and float(wing_ratio) < 0.75)
        else 0.0
    )

    total_v80_penalty = round(
        pen_jam + pen_rot + pen_adj + pen_bdr + pen_hf + pen_face + pen_wing + pen_alpha_wipe,
        2,
    )
    human_calibrated_v80_score = round(
        _clamp(float(human_calibrated_v72_score) - total_v80_penalty, 0.0, 100.0),
        2,
    )

    gates_merged = dict(raw_audit.get("gates") or {})
    gates_merged["passes_thin_plane_alpha_cutout_gate"] = bool(wipe_count == 0)

    v80_audit: Dict[str, Any] = {
        **raw_audit,
        "audit_version": JUDGE_V80_VERSION,
        "human_calibrated_v72_score": round(float(human_calibrated_v72_score), 2),
        "human_calibrated_v80_score": human_calibrated_v80_score,
        "human_v80_grade": _grade_from_score(human_calibrated_v80_score),
        "total_v80_penalty": total_v80_penalty,
        "opaque_vfx_plane_wipe_count": wipe_count,
        "opaque_vfx_plane_wipe_penalty": pen_alpha_wipe,
        "flagged_opaque_vfx_planes": list(wipe_info.get("flagged_opaque_planes") or []),
        "penalties": {
            "cube_jamming": pen_jam,
            "excessive_rotation": pen_rot,
            "rough_skin_adj_dl": pen_adj,
            "dark_cube_borders": pen_bdr,
            "hf_speckle_noise": pen_hf,
            "low_face_uv_res": pen_face,
            "thick_brick_wings": pen_wing,
            "opaque_vfx_plane_alpha_wipe": pen_alpha_wipe,
        },
        "gates": gates_merged,
    }
    return human_calibrated_v80_score, v80_audit


# ---------------------------------------------------------------------------
# 3e. Honest Craft Auditor (Wave v12.0 Sculpted Craft Audit)
# ---------------------------------------------------------------------------

_V12_RELIEF_TOKENS: Tuple[str, ...] = (
    "plate",
    "armor",
    "armour",
    "pauldron",
    "tasset",
    "horn",
    "antler",
    "wing",
    "feather",
    "plume",
    "crest",
    "fin",
    "ridge",
    "spike",
    "blade",
    "guard",
    "crossguard",
    "collar",
    "cuff",
    "belt",
    "sash",
    "cape",
    "cloak",
    "skirt",
    "mane",
    "ruff",
    "tuft",
    "brow",
    "visor",
    "kabuto",
    "maedate",
    "sode",
    "kusazuri",
    "greave",
    "bracer",
    "trim",
    "bevel",
    "scale",
    "frill",
    "petal",
    "strap",
    "buckle",
    "pommel",
    "hair",
    "bang",
    "ponytail",
    "ribbon",
    "scarf",
    "mantle",
    "shell",
    "cuirass",
)

_V12_BILATERAL_ARCHETYPES: frozenset[str] = frozenset(
    {
        "biped_boss",
        "kitsune_fox",
        "dragon",
        "quadruped_mount",
        "wraith",
        "wings",
        "aquatic_fish",
    }
)

_V12_EYE_ARCHETYPES: frozenset[str] = frozenset(
    {
        "biped_boss",
        "kitsune_fox",
        "dragon",
        "quadruped_mount",
        "wraith",
        "aquatic_fish",
    }
)

_V12_HIGH_RELIEF_ARCHETYPES: frozenset[str] = frozenset(
    {
        "biped_boss",
        "dragon",
        "kitsune_fox",
        "quadruped_mount",
        "wraith",
        "aquatic_fish",
        "wings",
        "weapon_3d",
    }
)

_V12_HELD_PROP_TOKENS: Tuple[str, ...] = (
    "sword",
    "greatsword",
    "katana",
    "blade",
    "lance",
    "spear",
    "halberd",
    "glaive",
    "staff",
    "wand",
    "scythe",
    "axe",
    "battleaxe",
    "hammer",
    "warhammer",
    "mace",
    "bow",
    "crossbow",
    "shield",
    "dagger",
    "trident",
    "pickaxe",
    "totem",
    "lantern",
    "book",
    "tome",
    "focus",
    "banner",
    "flag",
    "club",
)

_V12_HEAD_TOKENS: Tuple[str, ...] = (
    "head",
    "h_head",
    "skull",
    "face",
    "cranium",
    "helmet",
    "kabuto",
    "visor",
    "snout",
    "mask",
    "menpo",
    "brow",
    "eye",
    "muzzle",
)

_V12_EYE_CUBE_TOKENS: Tuple[str, ...] = (
    "eye",
    "iris",
    "pupil",
    "visor",
    "goggle",
    "slit",
)

_V12_CORE_ANIM_BONES: Tuple[str, ...] = (
    "root",
    "pelvis",
    "body",
    "hips",
    "hip",
    "torso",
    "chest",
    "waist",
    "head",
    "h_head",
)

_V12_VOID_DARK_TOKENS: Tuple[str, ...] = _DARK_PALETTE_TOKENS + (
    "eclipse",
    "dread",
    "phantom",
    "specter",
    "spectre",
    "lich",
    "ender",
    "sculk",
    "wither",
    "midnight",
)


def _v12_detect_side(name: str) -> str:
    """Detect left/right anatomical side token from bone or cube name."""
    low = (name or "").strip().lower()
    if not low:
        return ""
    tokens = [t for t in re.split(r"[^a-z0-9]+", low) if t]
    if any(t in ("right", "r", "fr", "br", "mr") for t in tokens):
        return "R"
    if any(t in ("left", "l", "fl", "bl", "ml") for t in tokens):
        return "L"
    if low.startswith(("fr_", "br_", "r_", "right_")) or low.endswith(("_r", "_right")):
        return "R"
    if low.startswith(("fl_", "bl_", "l_", "left_")) or low.endswith(("_l", "_left")):
        return "L"
    return ""


def _v12_audit_palette_and_edge_bevel(model: obr.LoadedModel) -> Dict[str, Any]:
    """Measure curated palette size, Oklab luma/chroma, and 1px border/crevice luminance contrast."""
    unique_rgb: Set[int] = set()
    oklab_cache: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}
    opaque_L_chunks: List[np.ndarray] = []
    opaque_C_chunks: List[np.ndarray] = []

    for idx, tex in enumerate(model.textures):
        if tex.is_emissive:
            continue
        frame = tex.rgba[: tex.frame_height, : tex.width]
        op_mask = frame[:, :, 3] >= 128
        if np.any(op_mask):
            rgb_op = frame[op_mask][:, :3]
            packed = (
                (rgb_op[:, 0].astype(np.uint32) << 16)
                | (rgb_op[:, 1].astype(np.uint32) << 8)
                | rgb_op[:, 2].astype(np.uint32)
            )
            unique_rgb.update(np.unique(packed).tolist())
        L_map, _, _, C_map, _ = oc.srgb_u8_to_oklab_np(frame[:, :, :3])
        if np.any(op_mask):
            opaque_L_chunks.append(L_map[op_mask])
            opaque_C_chunks.append(C_map[op_mask])
        oklab_cache[idx] = (L_map, op_mask)

    if opaque_L_chunks:
        all_L = np.concatenate(opaque_L_chunks)
        all_C = np.concatenate(opaque_C_chunks)
        texture_median_luma = float(np.median(all_L))
        texture_mean_chroma = float(np.mean(all_C))
    else:
        texture_median_luma = 0.0
        texture_mean_chroma = 0.0

    face_contrasts: List[float] = []
    face_weights: List[float] = []

    for cube in model.cubes:
        bname = model.bones[cube.bone_idx].name if 0 <= cube.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(cube.name):
            continue
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(cube.name):
            continue
        for face in cube.faces:
            cached = oklab_cache.get(face.texture_idx)
            if cached is None:
                continue
            L_map, op_map = cached
            fh, tw = L_map.shape
            u0, v0, u1, v1 = face.uv
            x0 = max(0, min(tw, int(round(min(u0, u1) * tw))))
            x1 = max(0, min(tw, int(round(max(u0, u1) * tw))))
            y0 = max(0, min(fh, int(round(min(v0, v1) * fh))))
            y1 = max(0, min(fh, int(round(max(v0, v1) * fh))))
            if (x1 - x0) < 3 or (y1 - y0) < 3:
                continue
            subL = L_map[y0:y1, x0:x1]
            subO = op_map[y0:y1, x0:x1]
            int_o = subO[1:-1, 1:-1]
            if not np.any(int_o):
                continue
            int_mean = float(subL[1:-1, 1:-1][int_o].mean())

            bmask = np.zeros_like(subO, dtype=bool)
            bmask[0, :] = True
            bmask[-1, :] = True
            bmask[:, 0] = True
            bmask[:, -1] = True
            bmask &= subO
            if not np.any(bmask):
                continue

            per_px_rim = float(np.abs(subL[bmask] - int_mean).mean())
            border_shift = abs(float(subL[bmask].mean()) - int_mean)

            tl_mask = np.zeros_like(subO, dtype=bool)
            tl_mask[0, :] = True
            tl_mask[:, 0] = True
            tl_mask &= subO

            br_mask = np.zeros_like(subO, dtype=bool)
            br_mask[-1, :] = True
            br_mask[:, -1] = True
            br_mask &= subO

            bevel_split = (
                abs(float(subL[tl_mask].mean() - subL[br_mask].mean()))
                if (np.any(tl_mask) and np.any(br_mask))
                else 0.0
            )
            face_c = max(per_px_rim, 0.5 * bevel_split, border_shift)
            face_contrasts.append(face_c)
            face_weights.append(float(_clamp(int(bmask.sum()), 4, 64)))

    if face_contrasts:
        arr_c = np.asarray(face_contrasts, dtype=np.float64)
        arr_w = np.asarray(face_weights, dtype=np.float64)
        edge_contrast = float(np.sum(arr_c * arr_w) / max(1e-6, float(np.sum(arr_w))))
        edge_p50 = float(np.quantile(arr_c, 0.50))
        edge_p75 = float(np.quantile(arr_c, 0.75))
    else:
        edge_contrast = 0.0
        edge_p50 = 0.0
        edge_p75 = 0.0

    return {
        "palette_color_count": len(unique_rgb),
        "texture_median_luma": round(texture_median_luma, 4),
        "texture_mean_chroma": round(texture_mean_chroma, 4),
        "edge_bevel_ao_contrast": round(edge_contrast, 4),
        "edge_bevel_ao_p50": round(edge_p50, 4),
        "edge_bevel_ao_p75": round(edge_p75, 4),
        "edge_faces_checked": len(face_contrasts),
        "is_flat_plastic_skin": bool(edge_contrast < 0.03),
    }


def _v12_audit_outer_relief_layers(
    model: obr.LoadedModel,
    archetype: str,
) -> Dict[str, Any]:
    """Measure outer relief percentage from inflate shells and purposeful angled plates."""
    struct_cubes: List[obr.CubePart] = []
    fallback_cubes: List[obr.CubePart] = []

    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
            continue
        fallback_cubes.append(c)
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
            continue
        struct_cubes.append(c)

    target_cubes = struct_cubes if struct_cubes else fallback_cubes
    n_struct = len(target_cubes)
    target_pct = 16.0 if archetype in _V12_HIGH_RELIEF_ARCHETYPES else 10.0
    if n_struct == 0:
        return {
            "structural_cube_count": 0,
            "solid_cube_count": 0,
            "relief_cube_count": 0,
            "outer_relief_layer_pct": 0.0,
            "inflate_cube_pct": 0.0,
            "rotated_cube_pct": 0.0,
            "target_relief_pct": target_pct,
            "relief_sweet_spot_max_pct": 52.0,
        }

    inflate_cnt = 0
    rotated_cnt = 0
    relief_cnt = 0
    solid_cnt = 0

    for c in target_cubes:
        bnode = model.bones[c.bone_idx] if 0 <= c.bone_idx < len(model.bones) else None
        bname = bnode.name if bnode is not None else ""
        hay = f"{c.name} {bname}".lower()

        is_infl = abs(float(c.inflate)) > 0.05
        is_c_rot = any(abs(float(a)) > 0.5 for a in c.rotation)
        is_b_rot = bnode is not None and any(abs(float(a)) > 0.5 for a in bnode.rotation)
        has_relief_role = any(tok in hay for tok in _V12_RELIEF_TOKENS)

        dx = abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(c.inflate)
        dy = abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(c.inflate)
        dz = abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(c.inflate)
        if min(dx, dy, dz) > 0.10:
            solid_cnt += 1
        is_thin_relief = min(dx, dy, dz) <= 0.60 and has_relief_role

        if is_infl:
            inflate_cnt += 1
        if is_c_rot:
            rotated_cnt += 1
        if is_infl or is_c_rot or (is_b_rot and has_relief_role) or is_thin_relief:
            relief_cnt += 1

    return {
        "structural_cube_count": n_struct,
        "solid_cube_count": solid_cnt,
        "relief_cube_count": relief_cnt,
        "outer_relief_layer_pct": round(100.0 * relief_cnt / float(n_struct), 2),
        "inflate_cube_pct": round(100.0 * inflate_cnt / float(n_struct), 2),
        "rotated_cube_pct": round(100.0 * rotated_cnt / float(n_struct), 2),
        "target_relief_pct": target_pct,
        "relief_sweet_spot_max_pct": 52.0,
    }


def _v12_audit_texel_density(model: obr.LoadedModel) -> Dict[str, Any]:
    """Measure frame-0 texel density median (px/unit) and p90/p10 spread across structural faces."""
    densities: List[float] = []
    for cube in model.cubes:
        bname = model.bones[cube.bone_idx].name if 0 <= cube.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(cube.name):
            continue
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(cube.name):
            continue
        inf = float(cube.inflate)
        dx = abs(cube.to_xyz[0] - cube.from_xyz[0]) + 2.0 * abs(inf)
        dy = abs(cube.to_xyz[1] - cube.from_xyz[1]) + 2.0 * abs(inf)
        dz = abs(cube.to_xyz[2] - cube.from_xyz[2]) + 2.0 * abs(inf)
        for face in cube.faces:
            if face.texture_idx < 0 or face.texture_idx >= len(model.textures):
                continue
            tex = model.textures[face.texture_idx]
            if tex.is_emissive:
                continue
            if face.name in ("north", "south"):
                w3d, h3d = dx, dy
            elif face.name in ("east", "west"):
                w3d, h3d = dz, dy
            else:
                w3d, h3d = dx, dz
            if w3d < 0.05 or h3d < 0.05:
                continue
            u0, v0, u1, v1 = face.uv
            du_px = abs(u1 - u0) * float(tex.width)
            dv_px = abs(v1 - v0) * float(tex.frame_height)
            if du_px < 0.25 or dv_px < 0.25:
                continue
            densities.append(math.sqrt((du_px * dv_px) / max(1e-4, w3d * h3d)))

    if not densities:
        return {
            "texel_density_median": 0.0,
            "texel_density_spread": 1.0,
            "texel_density_p10": 0.0,
            "texel_density_p90": 0.0,
        }
    arr = np.asarray(densities, dtype=np.float64)
    p10, p50, p90 = [float(x) for x in np.quantile(arr, [0.10, 0.50, 0.90])]
    spread = p90 / max(1e-4, p10)
    return {
        "texel_density_median": round(p50, 4),
        "texel_density_spread": round(spread, 4),
        "texel_density_p10": round(p10, 4),
        "texel_density_p90": round(p90, 4),
    }


def _v12_audit_anatomical_symmetry(
    model: obr.LoadedModel,
    archetype: str,
) -> Dict[str, Any]:
    """Detect missing arms, hands, legs, wings, ears, or broken L/R bilateral pairing."""
    if archetype not in _V12_BILATERAL_ARCHETYPES:
        return {
            "applicable": False,
            "anatomical_symmetry_ok": True,
            "symmetry_issues": [],
        }

    rest_mats, _ = obr.evaluate_bone_matrices(model, None, 0.0)
    cat_keywords: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
        ("hand", ("hand", "wrist", "palm", "fist", "finger")),
        ("arm", ("arm", "shoulder", "forearm", "bicep", "elbow", "gauntlet", "bracer", "pauldron", "hand", "wrist")),
        ("leg", ("leg", "thigh", "shin", "calf", "knee", "foot", "feet", "boot", "greave", "paw", "hoof", "haunch")),
        ("wing", ("wing", "pinion")),
        ("ear", ("ear",)),
    )

    side_cubes: Dict[Tuple[str, str], List[Tuple[float, float]]] = defaultdict(list)
    struct_xs: List[float] = []
    has_head = False
    struct_count = 0

    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
            continue
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
            continue
        hay = f"{bname} {c.name}".lower()
        if any(tok in hay for tok in _V12_HELD_PROP_TOKENS):
            continue

        struct_count += 1
        if any(tok in hay for tok in _V12_HEAD_TOKENS):
            has_head = True

        corners = _cube_world_corners(c, rest_mats[c.bone_idx])
        cx = float(corners[:, 0].mean())
        struct_xs.append(cx)

        inf = float(c.inflate)
        dx = abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(inf)
        dy = abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(inf)
        dz = abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(inf)
        vol = max(0.01, dx * dy * dz)

        side = _v12_detect_side(bname) or _v12_detect_side(c.name)
        if not side:
            # Check ancestor bone names up to 2 hops for L/R inheritance
            cur_bi = c.bone_idx
            hops = 0
            while cur_bi > 0 and hops < 2 and not side:
                cur_bi = model.bones[cur_bi].parent_idx
                if cur_bi > 0:
                    side = _v12_detect_side(model.bones[cur_bi].name)
                hops += 1

        if not side:
            continue

        tokens = set(t for t in re.split(r"[^a-z0-9]+", hay) if t)
        for cat, kws in cat_keywords:
            if any((kw in tokens) or (len(kw) >= 4 and kw in hay) for kw in kws):
                side_cubes[(cat, side)].append((cx, vol))

    mid_x = float(np.median(struct_xs)) if struct_xs else 0.0
    issues: List[str] = []

    for cat in ("arm", "hand", "leg", "wing", "ear"):
        l_list = side_cubes.get((cat, "L"), [])
        r_list = side_cubes.get((cat, "R"), [])
        if bool(l_list) != bool(r_list):
            missing = "left" if not l_list else "right"
            issues.append(f"missing_{missing}_{cat}")
            continue
        if l_list and r_list and cat in ("arm", "leg", "wing"):
            vol_l = sum(v for _, v in l_list)
            vol_r = sum(v for _, v in r_list)
            ratio = min(vol_l, vol_r) / max(1e-4, max(vol_l, vol_r))
            if ratio < 0.25:
                issues.append(f"asymmetric_{cat}_volume_ratio={ratio:.2f}")
            mean_xl = float(np.mean([x for x, _ in l_list])) - mid_x
            mean_xr = float(np.mean([x for x, _ in r_list])) - mid_x
            if abs(mean_xl) > 0.75 and abs(mean_xr) > 0.75 and (mean_xl * mean_xr) > 0.0:
                issues.append(f"same_side_{cat}_placement")

    if archetype == "biped_boss" and struct_count >= 16 and has_head:
        if not side_cubes.get(("arm", "L")) and not side_cubes.get(("arm", "R")):
            # Fallback: check if non-labeled lateral arm cubes exist on both +/-X at upper torso
            if not (side_cubes.get(("wing", "L")) and side_cubes.get(("wing", "R"))):
                issues.append("biped_missing_both_arms")

    return {
        "applicable": True,
        "anatomical_symmetry_ok": len(issues) == 0,
        "symmetry_issues": issues,
    }


def _v12_audit_visible_eyes(
    model: obr.LoadedModel,
    archetype: str,
    views: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Detect blank eyeless head faces on characters and creatures."""
    if archetype not in _V12_EYE_ARCHETYPES:
        return {
            "applicable": False,
            "visible_eyes_ok": True,
            "reason": "non_creature_archetype",
        }

    head_bone_indices: Set[int] = set()
    for i, b in enumerate(model.bones[1:], 1):
        low = b.name.lower()
        if _v72_is_hitbox_name(low) or oc._is_floating_vfx_bone_name(low):
            continue
        if any(tok in low for tok in _V12_HEAD_TOKENS):
            head_bone_indices.add(i)

    changed = True
    while changed:
        changed = False
        for i, b in enumerate(model.bones[1:], 1):
            if i in head_bone_indices:
                continue
            low = b.name.lower()
            if _v72_is_hitbox_name(low) or oc._is_floating_vfx_bone_name(low):
                continue
            if b.parent_idx in head_bone_indices:
                head_bone_indices.add(i)
                changed = True

    head_cubes: List[obr.CubePart] = []
    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
            continue
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
            continue
        if (c.bone_idx in head_bone_indices) or any(tok in c.name.lower() for tok in _V12_HEAD_TOKENS):
            head_cubes.append(c)

    if not head_cubes:
        return {
            "applicable": True,
            "visible_eyes_ok": False,
            "reason": "no_head_geometry",
            "head_cube_count": 0,
        }

    # Build Oklab diffuse + emissive texture caches (frame 0)
    diff_cache: Dict[int, Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    em_masks: List[np.ndarray] = []
    for idx, tex in enumerate(model.textures):
        frame = tex.rgba[: tex.frame_height, : tex.width]
        if tex.is_emissive:
            em_masks.append(frame[:, :, 3] >= 128)
        else:
            L_m, a_m, b_m, _, _ = oc.srgb_u8_to_oklab_np(frame[:, :, :3])
            diff_cache[idx] = (L_m, a_m, b_m, frame[:, :, 3] >= 128)

    def _sample_emissive_rect(u0: float, v0: float, u1: float, v1: float) -> Optional[np.ndarray]:
        for em in em_masks:
            eh, ew = em.shape
            x0 = max(0, min(ew, int(round(min(u0, u1) * ew))))
            x1 = max(0, min(ew, int(round(max(u0, u1) * ew))))
            y0 = max(0, min(eh, int(round(min(v0, v1) * eh))))
            y1 = max(0, min(eh, int(round(max(v0, v1) * eh))))
            if x1 > x0 and y1 > y0:
                return em[y0:y1, x0:x1]
        return None

    # 1. Check dedicated sculpted 3D eye/iris/visor cubes
    eye_cubes = [
        c
        for c in head_cubes
        if any(tok in c.name.lower() for tok in _V12_EYE_CUBE_TOKENS)
        and "brow" not in c.name.lower()
    ]
    head_base_L_vals: List[float] = []
    for c in head_cubes:
        if c in eye_cubes:
            continue
        for f in c.faces:
            cached = diff_cache.get(f.texture_idx)
            if cached is None:
                continue
            L_m, _, _, op_m = cached
            fh, tw = L_m.shape
            u0, v0, u1, v1 = f.uv
            x0, x1 = max(0, min(tw, int(round(min(u0, u1) * tw)))), max(0, min(tw, int(round(max(u0, u1) * tw))))
            y0, y1 = max(0, min(fh, int(round(min(v0, v1) * fh)))), max(0, min(fh, int(round(max(v0, v1) * fh))))
            if x1 > x0 and y1 > y0 and np.any(op_m[y0:y1, x0:x1]):
                head_base_L_vals.append(float(np.median(L_m[y0:y1, x0:x1][op_m[y0:y1, x0:x1]])))
    head_base_L = float(np.median(head_base_L_vals)) if head_base_L_vals else 0.5

    has_sculpted_eyes = False
    if eye_cubes:
        for ec in eye_cubes:
            for f in ec.faces:
                em_sub = _sample_emissive_rect(*f.uv)
                if em_sub is not None and np.any(em_sub):
                    has_sculpted_eyes = True
                    break
                cached = diff_cache.get(f.texture_idx)
                if cached is None:
                    continue
                L_m, _, _, op_m = cached
                fh, tw = L_m.shape
                u0, v0, u1, v1 = f.uv
                x0, x1 = max(0, min(tw, int(round(min(u0, u1) * tw)))), max(0, min(tw, int(round(max(u0, u1) * tw))))
                y0, y1 = max(0, min(fh, int(round(min(v0, v1) * fh)))), max(0, min(fh, int(round(max(v0, v1) * fh))))
                if x1 > x0 and y1 > y0 and np.any(op_m[y0:y1, x0:x1]):
                    sub_vals = L_m[y0:y1, x0:x1][op_m[y0:y1, x0:x1]]
                    if abs(float(sub_vals.mean()) - head_base_L) >= 0.14 or float(np.ptp(sub_vals)) >= 0.22:
                        has_sculpted_eyes = True
                        break
            if has_sculpted_eyes:
                break

    # 2. Inspect head front-face UV patches for bilateral eye contrast or emissive pupils
    crown_skip = ("horn", "antler", "crown", "ear", "halo", "plume", "crest", "ponytail", "hair_back")
    has_painted_eyes = False
    best_face_contrast = 0.0
    for c in head_cubes:
        clow = c.name.lower()
        if any(tok in clow for tok in crown_skip):
            continue
        for f in c.faces:
            if f.name not in ("north", "south"):
                continue
            cached = diff_cache.get(f.texture_idx)
            if cached is None:
                continue
            L_m, a_m, b_m, op_m = cached
            fh, tw = L_m.shape
            u0, v0, u1, v1 = f.uv
            x0, x1 = max(0, min(tw, int(round(min(u0, u1) * tw)))), max(0, min(tw, int(round(max(u0, u1) * tw))))
            y0, y1 = max(0, min(fh, int(round(min(v0, v1) * fh)))), max(0, min(fh, int(round(max(v0, v1) * fh))))
            pw, ph = x1 - x0, y1 - y0
            if pw < 3 or ph < 3:
                continue
            sO = op_m[y0:y1, x0:x1]
            if int(sO.sum()) < 6:
                continue
            sL = L_m[y0:y1, x0:x1]
            sA = a_m[y0:y1, x0:x1]
            sB = b_m[y0:y1, x0:x1]

            em_sub = _sample_emissive_rect(u0, v0, u1, v1)
            if em_sub is not None and int(em_sub.sum()) >= 2:
                has_painted_eyes = True
                best_face_contrast = max(best_face_contrast, 0.35)
                break

            # Exclude outer 1px bevel rim on >= 5px face patches so beveled blank skin does not spoof eyes.
            ix0 = 1 if pw >= 5 else 0
            ix1 = (pw - 1) if pw >= 5 else pw
            iy0 = 1 if ph >= 5 else 0
            iy1 = (ph - 1) if ph >= 5 else ph
            inO = sO[iy0:iy1, ix0:ix1]
            if int(inO.sum()) < 4:
                continue
            inL = sL[iy0:iy1, ix0:ix1]
            inA = sA[iy0:iy1, ix0:ix1]
            inB = sB[iy0:iy1, ix0:ix1]
            in_h, in_w = inL.shape

            l_med = float(np.median(inL[inO]))
            a_med = float(np.median(inA[inO]))
            b_med = float(np.median(inB[inO]))
            q04, q96 = [float(v) for v in np.quantile(inL[inO], [0.04, 0.96])]
            l_span = q96 - q04
            best_face_contrast = max(best_face_contrast, l_span)

            ey0 = max(0, int(math.floor(in_h * 0.12)))
            ey1 = min(in_h, max(ey0 + 1, int(math.ceil(in_h * 0.88))))
            mid_x = max(1, in_w // 2)
            dE = np.sqrt((inL - l_med) ** 2 + (inA - a_med) ** 2 + (inB - b_med) ** 2)
            band_l = (dE[ey0:ey1, :mid_x] >= 0.16) & inO[ey0:ey1, :mid_x]
            band_r = (dE[ey0:ey1, mid_x:] >= 0.16) & inO[ey0:ey1, mid_x:]
            if l_span >= 0.18 and int(band_l.sum()) >= 1 and int(band_r.sum()) >= 1:
                has_painted_eyes = True
                break
        if has_painted_eyes:
            break

    # 3. Cross-check front rendered view when provided
    rendered_ok = True
    rendered_contrast = None
    if views is not None and head_bone_indices:
        fv = views.get("front") or {}
        bone_buf = fv.get("bone_id_buf")
        if isinstance(bone_buf, np.ndarray) and bone_buf.size > 0:
            hmask = np.isin(bone_buf, list(head_bone_indices)) & fv["fg_mask"]
            if int(hmask.sum()) >= 16:
                hrgb = fv["rgb"][hmask]
                Lh, _, _, _, _ = oc.srgb_u8_to_oklab_np(hrgb)
                rq04, rq96 = [float(v) for v in np.quantile(Lh, [0.04, 0.96])]
                rendered_contrast = round(rq96 - rq04, 4)
                em_h = hmask & fv["emissive_mask"]
                rendered_ok = bool((rq96 - rq04) >= 0.16 or int(em_h.sum()) >= 2)

    visible_eyes_ok = bool((has_sculpted_eyes or has_painted_eyes) and rendered_ok)
    reason = "ok"
    if not visible_eyes_ok:
        if not (has_sculpted_eyes or has_painted_eyes):
            reason = "blank_eyeless_head_face"
        else:
            reason = "occluded_or_flat_rendered_head"

    return {
        "applicable": True,
        "visible_eyes_ok": visible_eyes_ok,
        "has_sculpted_eyes": has_sculpted_eyes,
        "has_painted_eyes": has_painted_eyes,
        "best_face_L_span": round(best_face_contrast, 4),
        "rendered_head_L_span": rendered_contrast,
        "head_cube_count": len(head_cubes),
        "reason": reason,
    }


def _v12_audit_animations_v12(
    raw_data: Mapping[str, Any],
    model: obr.LoadedModel,
    archetype: str,
) -> Dict[str, Any]:
    """Audit weighted position motion, 0.05s sine-spam baking, grounded death, and clone fingerprints."""
    raw_anims = [a for a in (raw_data.get("animations") or []) if isinstance(a, Mapping)]
    is_creature = archetype in ARTICULATED_CREATURE_ARCHETYPES

    active_pos_keys = 0
    total_rot_keys = 0
    dt_005_intervals = 0
    total_intervals = 0
    total_tracks = 0
    dense_005_tracks = 0
    track_kf_counts: List[int] = []

    clip_fingerprints: Dict[str, str] = {}
    overall_sig_parts: List[Any] = []
    timing_parts: List[str] = []

    for anim in sorted(raw_anims, key=lambda a: str(a.get("name") or "").lower()):
        cname = str(anim.get("name") or "unnamed").strip()
        clow = cname.lower()
        clen = round(float(anim.get("length") or 0.0), 2)
        cloop = str(anim.get("loop") or "once").strip().lower()
        timing_parts.append(f"{clow}:{clen:.2f}")

        core_sigs: List[Any] = []
        all_sigs: List[Any] = []

        for _uid, am in (anim.get("animators") or {}).items():
            if not isinstance(am, Mapping):
                continue
            bname_low = str(am.get("name") or "").strip().lower()
            is_core_bone = any(
                bname_low == tok or bname_low.endswith(f"_{tok}") or bname_low.startswith(f"{tok}_")
                for tok in _V12_CORE_ANIM_BONES
            )
            by_ch: Dict[str, List[Tuple[float, Tuple[float, float, float]]]] = defaultdict(list)

            for kf in am.get("keyframes") or []:
                if not isinstance(kf, Mapping):
                    continue
                ch = str(kf.get("channel") or "").strip().lower()
                if ch not in ("position", "rotation", "scale"):
                    continue
                t_val = _v64_kf_num(kf.get("time"), 0.0)
                dps = kf.get("data_points") or []
                if isinstance(dps, Mapping):
                    dp = dps
                elif isinstance(dps, list) and dps and isinstance(dps[0], Mapping):
                    dp = dps[0]
                else:
                    dp = {}
                vec = (
                    _v64_kf_num(dp.get("x"), 0.0),
                    _v64_kf_num(dp.get("y"), 0.0),
                    _v64_kf_num(dp.get("z"), 0.0),
                )
                by_ch[ch].append((t_val, vec))

            for ch, pts in by_ch.items():
                pts.sort(key=lambda item: item[0])
                if ch == "rotation":
                    total_rot_keys += len(pts)
                elif ch == "position":
                    arr_p = np.asarray([p[1] for p in pts], dtype=np.float64)
                    ptp_p = float(np.linalg.norm(arr_p.max(axis=0) - arr_p.min(axis=0))) if len(pts) >= 2 else 0.0
                    max_abs_p = float(np.max(np.abs(arr_p))) if arr_p.size else 0.0
                    if ptp_p >= 0.05 or max_abs_p >= 0.05:
                        active_pos_keys += len(pts)

                ts = sorted({round(p[0], 4) for p in pts})
                if len(ts) >= 2:
                    total_tracks += 1
                    track_kf_counts.append(len(ts))
                    t_005 = 0
                    t_tot = len(ts) - 1
                    for k in range(t_tot):
                        dt = ts[k + 1] - ts[k]
                        if 0.045 <= dt <= 0.055:
                            t_005 += 1
                    dt_005_intervals += t_005
                    total_intervals += t_tot
                    if len(ts) >= 10 and (t_005 / float(t_tot)) >= 0.75:
                        dense_005_tracks += 1

                # Canonical delta-from-t0 quantized curve for UUID-independent clone detection
                if ch in ("position", "rotation") and pts:
                    v0 = pts[0][1]
                    q_pts = tuple(
                        (
                            round(t_v, 2),
                            round(v[0] - v0[0], 1),
                            round(v[1] - v0[1], 1),
                            round(v[2] - v0[2], 1),
                        )
                        for t_v, v in pts
                    )
                    track_sig = (ch, q_pts)
                    all_sigs.append(track_sig)
                    if is_core_bone and ch == "position":
                        core_sigs.append((bname_low, track_sig))

        core_sigs.sort()
        all_sigs.sort()
        chosen_sigs = core_sigs if core_sigs else all_sigs
        clip_payload = (clow, clen, cloop, tuple(chosen_sigs))
        clip_fp = hashlib.sha256(repr(clip_payload).encode("utf-8")).hexdigest()[:16]
        clip_fingerprints[cname] = clip_fp
        overall_sig_parts.append((clow, clen, clip_fp))

    anim_fingerprint = (
        hashlib.sha256(repr(overall_sig_parts).encode("utf-8")).hexdigest()[:16]
        if overall_sig_parts
        else "0000000000000000"
    )
    anim_timing_signature = "|".join(timing_parts)

    # Detect internal duplicate clips (ignoring clip name)
    by_curve_only: Dict[str, List[str]] = defaultdict(list)
    for anim in raw_anims:
        cname = str(anim.get("name") or "unnamed").strip()
        sig_only = _v64_raw_anim_signature(anim)
        by_curve_only[sig_only].append(cname)
    dup_internal: List[Tuple[str, str]] = []
    for names in by_curve_only.values():
        if len(names) >= 2:
            s_names = sorted(names)
            for idx_a in range(len(s_names)):
                for idx_b in range(idx_a + 1, len(s_names)):
                    dup_internal.append((s_names[idx_a], s_names[idx_b]))

    anim_pos_key_ratio = round(
        float(active_pos_keys / max(1, active_pos_keys + total_rot_keys)),
        4,
    )
    dt_005_ratio = round(float(dt_005_intervals / max(1, total_intervals)), 4)
    dense_track_ratio = float(dense_005_tracks / max(1, total_tracks))
    mean_kfs_per_track = float(np.mean(track_kf_counts)) if track_kf_counts else 0.0

    anim_is_sine_spam = bool(
        (total_intervals >= 20 and (dt_005_ratio >= 0.45 or dense_track_ratio >= 0.35))
        or (mean_kfs_per_track >= 18.0 and dt_005_ratio >= 0.35)
    )

    # Grounded death animation audit via exact FK
    death_clip: Optional[obr.AnimationClip] = None
    for clip in model.animations.values():
        clow = clip.name.lower()
        if any(tok in clow for tok in ("death", "die", "defeat", "collapse")):
            death_clip = clip
            break

    death_audit: Dict[str, Any]
    if death_clip is None:
        if is_creature:
            death_audit = {
                "applicable": True,
                "has_death_clip": False,
                "anim_death_grounded_ok": False,
                "reason": "missing_death_clip",
            }
        else:
            death_audit = {
                "applicable": False,
                "has_death_clip": False,
                "anim_death_grounded_ok": True,
                "reason": "non_creature_no_death_clip",
            }
    else:
        loop_ok = death_clip.loop not in ("loop", "true")
        len_ok = float(death_clip.length) >= 0.5
        mesh = obr.compile_model_mesh(model)
        non_vfx_quads = np.array(
            [
                (not _v72_is_hitbox_name(model.bones[int(bi)].name))
                and (not oc._is_floating_vfx_bone_name(model.bones[int(bi)].name))
                for bi in mesh.quad_bone_idx
            ],
            dtype=bool,
        )
        wm0, am0 = obr.evaluate_bone_matrices(model, None, 0.0)
        wv0, qa0 = obr.skin_mesh_vertices(mesh, wm0, am0)
        sel0 = qa0 & non_vfx_quads
        if not np.any(sel0):
            sel0 = qa0
        rest_min_y = float(wv0[sel0][..., 1].min()) if np.any(sel0) else 0.0
        rest_max_y = float(wv0[sel0][..., 1].max()) if np.any(sel0) else 16.0
        rest_height = max(4.0, rest_max_y - rest_min_y)

        wm1, am1 = obr.evaluate_bone_matrices(model, death_clip, float(death_clip.length))
        wv1, qa1 = obr.skin_mesh_vertices(mesh, wm1, am1)
        sel1 = qa1 & non_vfx_quads
        if not np.any(sel1):
            sel1 = qa1
        end_min_y = float(wv1[sel1][..., 1].min()) if np.any(sel1) else rest_min_y
        end_max_y = float(wv1[sel1][..., 1].max()) if np.any(sel1) else rest_max_y

        # Check maximum core bone topple rotation at end of death clip
        max_core_rot = 0.0
        for bi, b in enumerate(model.bones[1:], 1):
            bl = b.name.lower()
            if any(tok in bl for tok in _V12_CORE_ANIM_BONES):
                rx, ry, rz = _v72_eval_bone_rot_deg(model, death_clip, bi, float(death_clip.length))
                max_core_rot = max(max_core_rot, abs(rx), abs(rz), 0.5 * abs(ry))

        sink_limit = min(0.0, rest_min_y) - max(3.5, 0.10 * rest_height)
        float_limit = max(3.0, rest_min_y + max(3.0, 0.15 * rest_height))
        not_buried = end_min_y >= sink_limit
        not_floating = end_min_y <= float_limit
        collapsed = (end_max_y <= rest_min_y + 0.80 * rest_height) or (max_core_rot >= 35.0)

        death_ok = bool(loop_ok and len_ok and not_buried and not_floating and collapsed)
        reasons: List[str] = []
        if not loop_ok:
            reasons.append("death_clip_loops")
        if not len_ok:
            reasons.append("death_clip_too_short")
        if not not_buried:
            reasons.append(f"sinks_underground_y={end_min_y:.2f}")
        if not not_floating:
            reasons.append(f"floats_above_ground_y={end_min_y:.2f}")
        if not collapsed:
            reasons.append("no_collapse_motion")

        death_audit = {
            "applicable": True,
            "has_death_clip": True,
            "clip_name": death_clip.name,
            "clip_length": round(float(death_clip.length), 3),
            "clip_loop": death_clip.loop,
            "rest_min_y": round(rest_min_y, 3),
            "rest_max_y": round(rest_max_y, 3),
            "end_min_y": round(end_min_y, 3),
            "end_max_y": round(end_max_y, 3),
            "max_core_topple_deg": round(max_core_rot, 2),
            "anim_death_grounded_ok": death_ok,
            "reason": "ok" if death_ok else ", ".join(reasons),
        }

    return {
        "animation_count": len(raw_anims),
        "anim_pos_key_count": active_pos_keys,
        "anim_rot_key_count": total_rot_keys,
        "anim_pos_key_ratio": anim_pos_key_ratio,
        "anim_is_sine_spam": anim_is_sine_spam,
        "anim_dt_005_ratio": dt_005_ratio,
        "anim_death_grounded_ok": bool(death_audit["anim_death_grounded_ok"]),
        "anim_fingerprint": anim_fingerprint,
        "anim_clip_fingerprints": clip_fingerprints,
        "anim_timing_signature": anim_timing_signature,
        "anim_duplicate_internal_clips": dup_internal,
        "death_audit": death_audit,
    }


def audit_v12_sculpted_craft(
    bbmodel_path_or_dict: Union[Mapping[str, Any], str, Path],
    *,
    archetype: Optional[str] = None,
    geom: Optional[Mapping[str, Any]] = None,
    model: Optional[obr.LoadedModel] = None,
    views: Optional[Mapping[str, Mapping[str, Any]]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Audit real sculpted pixel-art, layered relief, texel coherence, symmetry, eyes, and animation craft."""
    model_path_ref: Optional[Path] = None
    if isinstance(bbmodel_path_or_dict, (str, Path)):
        model_path_ref = Path(bbmodel_path_or_dict)
        if not model_path_ref.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path_ref}")
        raw_data: Mapping[str, Any] = json.loads(model_path_ref.read_text(encoding="utf-8"))
        loaded_model = model if model is not None else obr.load_model(model_path_ref)
    elif isinstance(bbmodel_path_or_dict, Mapping):
        raw_data = bbmodel_path_or_dict
        if model is not None:
            loaded_model = model
        else:
            name_raw = str(raw_data.get("name") or raw_data.get("model_identifier") or "model")
            safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", name_raw).strip("_") or "model"
            with tempfile.TemporaryDirectory(prefix="omni_v12_craft_") as td:
                tmp_bb = Path(td) / f"{safe_stem}.bbmodel"
                tmp_bb.write_text(json.dumps(dict(raw_data)), encoding="utf-8")
                loaded_model = obr.load_model(tmp_bb)
    else:
        raise TypeError("bbmodel_path_or_dict must be a file path or .bbmodel mapping.")

    resolved_arch = archetype or infer_archetype(
        model_path_ref or loaded_model.name,
        loaded_model.name,
        model=loaded_model,
        prompt_hints=prompt_hints,
    )

    if geom is None:
        fmt = "bbmodel" if loaded_model.is_bbmodel else "mc_json_3d"
        geom_audit: Mapping[str, Any] = oc.audit_obb_geometry(raw_data, model_format=fmt)
    else:
        geom_audit = geom

    pal_edge = _v12_audit_palette_and_edge_bevel(loaded_model)
    relief = _v12_audit_outer_relief_layers(loaded_model, resolved_arch)
    texel = _v12_audit_texel_density(loaded_model)
    sym = _v12_audit_anatomical_symmetry(loaded_model, resolved_arch)
    eyes = _v12_audit_visible_eyes(loaded_model, resolved_arch, views=views)
    anim = _v12_audit_animations_v12(raw_data, loaded_model, resolved_arch)

    palette_color_count = int(pal_edge["palette_color_count"])
    texture_median_luma = float(pal_edge["texture_median_luma"])
    texture_mean_chroma = float(pal_edge["texture_mean_chroma"])
    edge_bevel_ao_contrast = float(pal_edge["edge_bevel_ao_contrast"])
    outer_relief_layer_pct = float(relief["outer_relief_layer_pct"])
    target_relief_pct = float(relief["target_relief_pct"])
    solid_cube_count = int(relief["solid_cube_count"])
    texel_density_median = float(texel["texel_density_median"])
    texel_density_spread = float(texel["texel_density_spread"])
    coplanar_zfight_pairs = int(geom_audit.get("coplanar_zfight_pairs") or 0)
    anatomical_symmetry_ok = bool(sym["anatomical_symmetry_ok"])
    visible_eyes_ok = bool(eyes["visible_eyes_ok"])
    anim_pos_key_ratio = float(anim["anim_pos_key_ratio"])
    anim_is_sine_spam = bool(anim["anim_is_sine_spam"])
    anim_death_grounded_ok = bool(anim["anim_death_grounded_ok"])
    anim_fingerprint = str(anim["anim_fingerprint"])
    has_anims = int(anim["animation_count"]) > 0
    is_creature = resolved_arch in ARTICULATED_CREATURE_ARCHETYPES

    hay_parts = [str(loaded_model.name or ""), str(resolved_arch or "")]
    if model_path_ref is not None:
        hay_parts.append(str(model_path_ref.stem))
    if isinstance(prompt_hints, str):
        hay_parts.append(prompt_hints)
    elif isinstance(prompt_hints, Mapping):
        hay_parts.extend(f"{k} {v}" for k, v in prompt_hints.items())
    elif isinstance(prompt_hints, Sequence):
        hay_parts.extend(str(x) for x in prompt_hints)
    palette_hay = " ".join(hay_parts).lower().replace("-", "_")
    is_void_model = any(tok in palette_hay for tok in _V12_VOID_DARK_TOKENS)
    vibrant_palette_ok = bool(is_void_model or texture_median_luma >= 0.34)
    excess_micro_clutter = bool(
        is_creature and outer_relief_layer_pct > 68.0 and solid_cube_count > 115
    )

    # Honest calibrated 0..100 score across all real craft pillars
    # 1. Palette curation (0..12)
    if 24 <= palette_color_count <= 80:
        s_palette = 12.0
    elif 16 <= palette_color_count < 24:
        s_palette = 6.0 + 6.0 * ((palette_color_count - 16.0) / 8.0)
    elif palette_color_count < 16:
        s_palette = 5.0 * (palette_color_count / 16.0)
    elif palette_color_count <= 140:
        s_palette = 12.0 - 3.5 * ((palette_color_count - 80.0) / 60.0)
    elif palette_color_count < 300:
        s_palette = 8.5 - 4.5 * ((palette_color_count - 140.0) / 160.0)
    else:
        s_palette = max(0.0, 3.0 - math.log10(max(1.0, palette_color_count / 300.0)) * 1.5)

    # 2. Edge bevel / crevice AO contrast (0..18)
    if edge_bevel_ao_contrast >= 0.055:
        s_edge = 18.0
    elif edge_bevel_ao_contrast >= 0.025:
        s_edge = 5.0 + 13.0 * ((edge_bevel_ao_contrast - 0.025) / 0.03)
    else:
        s_edge = 3.5 * (edge_bevel_ao_contrast / 0.025)

    # 3. Outer relief layering (0..14): reward clean Big-Medium-Small sweet spot 16% - 52%
    if outer_relief_layer_pct < target_relief_pct:
        s_relief = 14.0 * _clamp(outer_relief_layer_pct / max(1.0, target_relief_pct), 0.0, 1.0)
    elif outer_relief_layer_pct <= 52.0:
        s_relief = 14.0
    elif excess_micro_clutter:
        s_relief = 13.0 - 2.5 * _clamp((outer_relief_layer_pct - 68.0) / 32.0, 0.0, 1.0)
    elif is_creature and solid_cube_count > 115:
        s_relief = 14.0 - 1.0 * _clamp((outer_relief_layer_pct - 52.0) / 16.0, 0.0, 1.0)
    elif outer_relief_layer_pct <= 68.0:
        s_relief = 14.0
    else:
        s_relief = 14.0 - 0.5 * _clamp((outer_relief_layer_pct - 68.0) / 32.0, 0.0, 1.0)

    # 4. Vanilla-coherent texel density & spread (0..18)
    if 0.9 <= texel_density_median <= 1.9:
        s_td_med = 10.0
    elif 0.7 <= texel_density_median < 0.9:
        s_td_med = 6.0 + 4.0 * ((texel_density_median - 0.7) / 0.2)
    elif 1.9 < texel_density_median <= 2.4:
        s_td_med = 10.0 - 4.0 * ((texel_density_median - 1.9) / 0.5)
    elif texel_density_median > 2.4:
        s_td_med = max(0.0, 6.0 - (texel_density_median - 2.4) * 3.5)
    else:
        s_td_med = max(0.0, 6.0 * (texel_density_median / 0.7))

    if texel_density_spread <= 2.2:
        s_td_spread = 8.0
    elif texel_density_spread <= 4.5:
        s_td_spread = 8.0 - 6.0 * ((texel_density_spread - 2.2) / 2.3)
    else:
        s_td_spread = max(0.0, 2.0 - (texel_density_spread - 4.5) * 0.5)

    # 5. Strict zero coplanar z-fighting (0..10)
    s_zfight = 10.0 if coplanar_zfight_pairs == 0 else max(0.0, 10.0 - coplanar_zfight_pairs * 3.5)

    # 6. Anatomical symmetry & visible eyes (0..16)
    s_sym = 8.0 if anatomical_symmetry_ok else 0.0
    s_eyes = 8.0 if visible_eyes_ok else 0.0

    # 7. Weighted non-spam animations & grounded death (0..12)
    pos_gate_ok = (anim_pos_key_ratio >= 0.18) if (has_anims or is_creature) else True
    s_pos = (
        4.0
        if pos_gate_ok
        else 4.0 * _clamp(anim_pos_key_ratio / 0.18, 0.0, 1.0)
    )
    s_sine = 0.0 if anim_is_sine_spam else 4.0
    s_death = 4.0 if anim_death_grounded_ok else 0.0

    v12_craft_score = round(
        _clamp(
            s_palette + s_edge + s_relief + s_td_med + s_td_spread + s_zfight + s_sym + s_eyes + s_pos + s_sine + s_death,
            0.0,
            100.0,
        ),
        2,
    )

    issues: List[Dict[str, Any]] = []
    if palette_color_count < 24:
        issues.append(
            {
                "code": "V12_FLAT_PALETTE_UNDER_CURATED",
                "severity": "major" if palette_color_count < 16 else "minor",
                "measured": palette_color_count,
                "target": "24..96",
            }
        )
    elif palette_color_count > 96:
        issues.append(
            {
                "code": "V12_RAW_NOISE_PALETTE_BLOAT",
                "severity": "major" if palette_color_count >= 300 else "minor",
                "measured": palette_color_count,
                "target": "24..96",
            }
        )
    if edge_bevel_ao_contrast < 0.055:
        issues.append(
            {
                "code": "V12_FLAT_PLASTIC_EDGE_CONTRAST",
                "severity": "critical" if edge_bevel_ao_contrast < 0.03 else "major",
                "measured": edge_bevel_ao_contrast,
                "target": ">= 0.055",
            }
        )
    if outer_relief_layer_pct < target_relief_pct:
        issues.append(
            {
                "code": "V12_LOW_OUTER_RELIEF_LAYERS",
                "severity": "major" if outer_relief_layer_pct < (0.5 * target_relief_pct) else "minor",
                "measured": outer_relief_layer_pct,
                "target": f"{target_relief_pct:.1f}..52.0%",
            }
        )
    if excess_micro_clutter:
        issues.append(
            {
                "code": "EXCESS_MICRO_CLUTTER",
                "severity": "advisory",
                "measured": {
                    "outer_relief_layer_pct": outer_relief_layer_pct,
                    "solid_cube_count": solid_cube_count,
                },
                "target": "16.0..52.0% relief sweet spot (<= 68.0% or <= 115 solid cubes)",
            }
        )
    if not vibrant_palette_ok:
        issues.append(
            {
                "code": "V12_DINGY_DARK_MUD_PALETTE",
                "severity": "advisory",
                "measured": {
                    "texture_median_luma": texture_median_luma,
                    "texture_mean_chroma": texture_mean_chroma,
                },
                "target": "texture_median_luma >= 0.34 on non-void models",
            }
        )
    if not (0.9 <= texel_density_median <= 1.9):
        issues.append(
            {
                "code": "V12_NON_VANILLA_TEXEL_DENSITY",
                "severity": "major" if texel_density_median > 2.4 else "minor",
                "measured": texel_density_median,
                "target": "0.9..1.9 px/unit",
            }
        )
    if texel_density_spread > 2.2:
        issues.append(
            {
                "code": "V12_MIXED_TEXEL_DENSITY_SPREAD",
                "severity": "major" if texel_density_spread > 3.5 else "minor",
                "measured": texel_density_spread,
                "target": "<= 2.2x",
            }
        )
    if coplanar_zfight_pairs > 0:
        issues.append(
            {
                "code": "V12_COPLANAR_ZFIGHT",
                "severity": "critical",
                "measured": coplanar_zfight_pairs,
                "target": 0,
            }
        )
    if not anatomical_symmetry_ok:
        issues.append(
            {
                "code": "V12_ANATOMICAL_ASYMMETRY",
                "severity": "critical",
                "measured": sym["symmetry_issues"],
                "target": "balanced L/R limbs and hands",
            }
        )
    if not visible_eyes_ok:
        issues.append(
            {
                "code": "V12_BLANK_EYELESS_FACE",
                "severity": "critical",
                "measured": eyes["reason"],
                "target": "visible sculpted or painted eyes/visor",
            }
        )
    if not pos_gate_ok:
        issues.append(
            {
                "code": "V12_WEIGHTLESS_ANIM_LOW_POS_KEYS",
                "severity": "major",
                "measured": anim_pos_key_ratio,
                "target": ">= 0.18",
            }
        )
    if anim_is_sine_spam:
        issues.append(
            {
                "code": "V12_BAKED_SINE_SPAM_ANIMATION",
                "severity": "major",
                "measured": anim["anim_dt_005_ratio"],
                "target": "pose-to-pose keyframes (no 0.05s sine spam)",
            }
        )
    if not anim_death_grounded_ok:
        issues.append(
            {
                "code": "V12_UNGROUNDED_DEATH_ANIMATION",
                "severity": "major",
                "measured": anim["death_audit"].get("reason"),
                "target": "grounded collapse holding on ground",
            }
        )

    gates = {
        "passes_palette_gate": bool(24 <= palette_color_count <= 96),
        "passes_edge_bevel_ao_gate": bool(edge_bevel_ao_contrast >= 0.055),
        "passes_outer_relief_gate": bool(outer_relief_layer_pct >= target_relief_pct),
        "passes_texel_density_median_gate": bool(0.9 <= texel_density_median <= 1.9),
        "passes_texel_density_spread_gate": bool(texel_density_spread <= 2.2),
        "passes_zero_zfight_gate": bool(coplanar_zfight_pairs == 0),
        "passes_anatomical_symmetry_gate": anatomical_symmetry_ok,
        "passes_visible_eyes_gate": visible_eyes_ok,
        "passes_anim_pos_key_gate": bool(pos_gate_ok),
        "passes_no_sine_spam_gate": bool(not anim_is_sine_spam),
        "passes_death_grounded_gate": anim_death_grounded_ok,
    }

    return {
        "audit_version": JUDGE_V12_VERSION,
        "model": loaded_model.name,
        "archetype": resolved_arch,
        "palette_color_count": palette_color_count,
        "texture_median_luma": texture_median_luma,
        "texture_mean_chroma": texture_mean_chroma,
        "vibrant_palette_ok": vibrant_palette_ok,
        "edge_bevel_ao_contrast": edge_bevel_ao_contrast,
        "outer_relief_layer_pct": outer_relief_layer_pct,
        "texel_density_median": texel_density_median,
        "texel_density_spread": texel_density_spread,
        "coplanar_zfight_pairs": coplanar_zfight_pairs,
        "anatomical_symmetry_ok": anatomical_symmetry_ok,
        "visible_eyes_ok": visible_eyes_ok,
        "anim_pos_key_ratio": anim_pos_key_ratio,
        "anim_is_sine_spam": anim_is_sine_spam,
        "anim_death_grounded_ok": anim_death_grounded_ok,
        "anim_fingerprint": anim_fingerprint,
        "v12_craft_score": v12_craft_score,
        "v12_craft_grade": _grade_from_score(v12_craft_score),
        "subscores": {
            "palette_curation": round(s_palette, 2),
            "edge_bevel_ao_contrast": round(s_edge, 2),
            "outer_relief_layers": round(s_relief, 2),
            "texel_density_median": round(s_td_med, 2),
            "texel_density_spread": round(s_td_spread, 2),
            "zero_coplanar_zfight": round(s_zfight, 2),
            "anatomical_symmetry": round(s_sym, 2),
            "visible_eyes": round(s_eyes, 2),
            "anim_weighted_motion": round(s_pos, 2),
            "anim_no_sine_spam": round(s_sine, 2),
            "anim_death_grounded": round(s_death, 2),
        },
        "gates": gates,
        "all_gates_passed": bool(all(gates.values())),
        "issues": issues,
        "diagnostics": {
            "texture_median_luma": texture_median_luma,
            "texture_mean_chroma": texture_mean_chroma,
            "vibrant_palette_ok": vibrant_palette_ok,
            "is_void_model": is_void_model,
            "edge_bevel_ao_p50": pal_edge["edge_bevel_ao_p50"],
            "edge_bevel_ao_p75": pal_edge["edge_bevel_ao_p75"],
            "is_flat_plastic_skin": pal_edge["is_flat_plastic_skin"],
            "inflate_cube_pct": relief["inflate_cube_pct"],
            "rotated_cube_pct": relief["rotated_cube_pct"],
            "structural_cube_count": relief["structural_cube_count"],
            "solid_cube_count": solid_cube_count,
            "target_relief_pct": target_relief_pct,
            "relief_sweet_spot_pct": [target_relief_pct, 52.0],
            "excess_micro_clutter": excess_micro_clutter,
            "texel_density_p10": texel["texel_density_p10"],
            "texel_density_p90": texel["texel_density_p90"],
            "symmetry_issues": sym["symmetry_issues"],
            "eyes_audit": eyes,
            "anim_pos_key_count": anim["anim_pos_key_count"],
            "anim_rot_key_count": anim["anim_rot_key_count"],
            "anim_dt_005_ratio": anim["anim_dt_005_ratio"],
            "anim_clip_fingerprints": anim["anim_clip_fingerprints"],
            "anim_timing_signature": anim["anim_timing_signature"],
            "anim_duplicate_internal_clips": anim["anim_duplicate_internal_clips"],
            "death_audit": anim["death_audit"],
        },
    }


_V14_SNOW_FUR_TOKENS: Tuple[str, ...] = (
    "snow",
    "white",
    "ivory",
    "kitsune",
    "plush",
    "plushie",
    "bunny",
    "arctic",
    "frost",
    "cloud",
    "alabaster",
    "seraph",
    "valkyrie",
    "celestial",
    "paladin",
    "solar",
    "solaris",
    "radiant",
)


def _v14_classify_oklab_material_bucket(L: float, C: float, h_deg: float) -> str:
    """Classify a solid cube's dominant Oklab (L, C, h) into a perceptual material bucket."""
    if L < 0.37 and C < 0.085:
        return "dark_anchor"
    if C < 0.044:
        if L < 0.63:
            return "mid_steel_stone"
        return "snow_ivory"
    h = float(h_deg) % 360.0
    if h >= 338.0 or h < 34.0:
        return "crimson_rose"
    if 34.0 <= h < 72.0:
        if L < 0.50:
            return "brown_wood_leather"
        return "amber_bronze_gold"
    if 72.0 <= h < 108.0:
        return "amber_bronze_gold"
    if 108.0 <= h < 178.0:
        return "emerald_jade"
    if 178.0 <= h < 232.0:
        return "cyan_aqua"
    if 232.0 <= h < 286.0:
        return "cobalt_indigo"
    return "violet_plum"


def _v14_audit_tonal_and_material_zones(model: obr.LoadedModel) -> Dict[str, Any]:
    """Measure opaque diffuse Oklab luma p10/p50/p90 and honest perceptual material zones."""
    oklab_tex: Dict[int, Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    opaque_L_chunks: List[np.ndarray] = []

    for idx, tex in enumerate(model.textures):
        if tex.is_emissive:
            continue
        frame = tex.rgba[: tex.frame_height, : tex.width]
        op_mask = frame[:, :, 3] >= 128
        L_m, a_m, b_m, C_m, h_m = oc.srgb_u8_to_oklab_np(frame[:, :, :3])
        if np.any(op_mask):
            opaque_L_chunks.append(L_m[op_mask])
        oklab_tex[idx] = (L_m, a_m, b_m, C_m, h_m, op_mask)

    if opaque_L_chunks:
        all_L = np.concatenate(opaque_L_chunks)
        l_p10, l_p50, l_p90 = [float(x) for x in np.quantile(all_L, [0.10, 0.50, 0.90])]
        tonal_p90_p10 = max(0.0, l_p90 - l_p10)
    else:
        l_p10, l_p50, l_p90, tonal_p90_p10 = 0.0, 0.0, 0.0, 0.0

    # Per-cube dominant Oklab material zone weighted by opaque UV area
    bucket_area: Dict[str, float] = defaultdict(float)
    bucket_cubes: Dict[str, int] = defaultdict(int)
    bucket_lab_sum: Dict[str, np.ndarray] = defaultdict(lambda: np.zeros(3, dtype=np.float64))
    total_solid_area = 0.0

    for cube in model.cubes:
        bname = model.bones[cube.bone_idx].name if 0 <= cube.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(cube.name):
            continue
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(cube.name):
            continue
        inf = float(cube.inflate)
        dx = abs(cube.to_xyz[0] - cube.from_xyz[0]) + 2.0 * abs(inf)
        dy = abs(cube.to_xyz[1] - cube.from_xyz[1]) + 2.0 * abs(inf)
        dz = abs(cube.to_xyz[2] - cube.from_xyz[2]) + 2.0 * abs(inf)
        if min(dx, dy, dz) <= 0.14:
            continue

        cube_Ls: List[np.ndarray] = []
        cube_as: List[np.ndarray] = []
        cube_bs: List[np.ndarray] = []
        for face in cube.faces:
            cached = oklab_tex.get(face.texture_idx)
            if cached is None:
                continue
            L_m, a_m, b_m, _C_m, _h_m, op_m = cached
            fh, tw = L_m.shape
            u0, v0, u1, v1 = face.uv
            x0 = max(0, min(tw, int(round(min(u0, u1) * tw))))
            x1 = max(0, min(tw, int(round(max(u0, u1) * tw))))
            y0 = max(0, min(fh, int(round(min(v0, v1) * fh))))
            y1 = max(0, min(fh, int(round(max(v0, v1) * fh))))
            if x1 <= x0 or y1 <= y0:
                continue
            sub_o = op_m[y0:y1, x0:x1]
            if not np.any(sub_o):
                continue
            cube_Ls.append(L_m[y0:y1, x0:x1][sub_o])
            cube_as.append(a_m[y0:y1, x0:x1][sub_o])
            cube_bs.append(b_m[y0:y1, x0:x1][sub_o])

        if not cube_Ls:
            continue
        c_L = float(np.median(np.concatenate(cube_Ls)))
        c_a = float(np.median(np.concatenate(cube_as)))
        c_b = float(np.median(np.concatenate(cube_bs)))
        c_C = math.hypot(c_a, c_b)
        c_h = math.degrees(math.atan2(c_b, c_a)) % 360.0 if c_C > 1e-6 else 250.0
        area_w = max(1.0, 2.0 * (dx * dy + dy * dz + dx * dz))

        bkt = _v14_classify_oklab_material_bucket(c_L, c_C, c_h)
        bucket_area[bkt] += area_w
        bucket_cubes[bkt] += 1
        bucket_lab_sum[bkt] += np.array([c_L, c_a, c_b], dtype=np.float64) * area_w
        total_solid_area += area_w

    # Merge any two buckets whose Oklab centroids are perceptually indistinguishable (dE < 0.11)
    active_keys = sorted(bucket_area.keys(), key=lambda k: bucket_area[k], reverse=True)
    merged_area: Dict[str, float] = {}
    merged_cubes: Dict[str, int] = {}
    merged_centroids: Dict[str, np.ndarray] = {}

    for k in active_keys:
        if bucket_area[k] <= 0.0:
            continue
        cent = bucket_lab_sum[k] / bucket_area[k]
        matched_target: Optional[str] = None
        for mk, mcent in merged_centroids.items():
            if float(np.linalg.norm(cent - mcent)) < 0.11:
                matched_target = mk
                break
        if matched_target is not None:
            old_a = merged_area[matched_target]
            new_a = old_a + bucket_area[k]
            merged_centroids[matched_target] = (mcent * old_a + cent * bucket_area[k]) / new_a
            merged_area[matched_target] = new_a
            merged_cubes[matched_target] += bucket_cubes[k]
        else:
            merged_area[k] = bucket_area[k]
            merged_cubes[k] = bucket_cubes[k]
            merged_centroids[k] = cent

    zone_shares: Dict[str, float] = {}
    if total_solid_area > 1e-6:
        for k, a in sorted(merged_area.items(), key=lambda kv: kv[1], reverse=True):
            zone_shares[k] = round(a / total_solid_area, 4)

    significant_zones = [
        k
        for k, sh in zone_shares.items()
        if sh >= 0.025 or (merged_cubes.get(k, 0) >= 2 and sh >= 0.015)
    ]
    max_single_ramp_share = max(zone_shares.values()) if zone_shares else 1.0

    return {
        "texture_luma_p10": round(l_p10, 4),
        "texture_median_luma": round(l_p50, 4),
        "texture_luma_p90": round(l_p90, 4),
        "tonal_p90_p10": round(tonal_p90_p10, 4),
        "distinct_material_zones": len(significant_zones),
        "max_single_ramp_share": round(float(max_single_ramp_share), 4),
        "material_zone_shares": zone_shares,
    }


def _v14_audit_fine_subdivision(
    model: obr.LoadedModel,
    archetype: str,
    *,
    baseline_median_volume: Optional[float] = None,
) -> Dict[str, Any]:
    """Measure fine multi-cube organic smoothness (cube count, median volume, tapered slices)."""
    solid_vols: List[float] = []
    max_dims: List[float] = []
    bone_cube_profiles: Dict[int, List[Tuple[float, float, float]]] = defaultdict(list)
    total_visible_cubes = 0

    for c in model.cubes:
        bname = model.bones[c.bone_idx].name if 0 <= c.bone_idx < len(model.bones) else ""
        if _v72_is_hitbox_name(bname) or _v72_is_hitbox_name(c.name):
            continue
        total_visible_cubes += 1
        if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(c.name):
            continue
        inf = float(c.inflate)
        dx = abs(c.to_xyz[0] - c.from_xyz[0]) + 2.0 * abs(inf)
        dy = abs(c.to_xyz[1] - c.from_xyz[1]) + 2.0 * abs(inf)
        dz = abs(c.to_xyz[2] - c.from_xyz[2]) + 2.0 * abs(inf)
        if min(dx, dy, dz) <= 0.14:
            continue
        vol = dx * dy * dz
        solid_vols.append(vol)
        # Exclude ultra-slender feather quills / blade spars (min_dim <= 1.0) from bulky-slab dim metric
        if min(dx, dy, dz) > 1.0:
            max_dims.append(max(dx, dy, dz))
        bone_cube_profiles[c.bone_idx].append((round(dx, 2), round(dy, 2), round(dz, 2)))

    solid_cnt = len(solid_vols)
    med_vol = float(np.median(solid_vols)) if solid_vols else 0.0
    p90_dim = float(np.quantile(max_dims, 0.90)) if max_dims else 0.0

    # Count bones with >= 3 solid cubes showing stepped/tapered distinct dimensions
    tapered_groups = 0
    for _bi, profs in bone_cube_profiles.items():
        if len(profs) >= 3 and len(set(profs)) >= 2:
            tapered_groups += 1

    if archetype == "weapon_3d":
        fine_ok = bool(
            total_visible_cubes >= 72
            and solid_cnt >= 52
            and med_vol <= 8.5
            and p90_dim <= 5.8
            and tapered_groups >= 2
        )
        target_desc = "weapons: >=72 total (>=52 solid), med_vol<=8.5, p90_dim<=5.8, tapered_groups>=2"
    elif archetype in ("kitsune_fox", "wearable_prop", "aquatic_fish", "wings"):
        fine_ok = bool(
            total_visible_cubes >= 80
            and solid_cnt >= 64
            and med_vol <= 14.5
            and p90_dim <= 6.8
            and tapered_groups >= 3
        )
        target_desc = "pets/plushies/props: >=80 total (>=64 solid), med_vol<=14.5, p90_dim<=6.8, tapered_groups>=3"
    else:
        fine_ok = bool(
            total_visible_cubes >= 112
            and solid_cnt >= 92
            and med_vol <= 28.0
            and p90_dim <= 8.5
            and tapered_groups >= 4
        )
        target_desc = "bosses/mounts/scenes: >=112 total (>=92 solid), med_vol<=28.0, p90_dim<=8.5, tapered_groups>=4"

    vol_reduction_pct: Optional[float] = None
    if baseline_median_volume is not None and baseline_median_volume > 1e-4:
        vol_reduction_pct = round(100.0 * (baseline_median_volume - med_vol) / baseline_median_volume, 2)

    return {
        "total_cube_count": total_visible_cubes,
        "solid_cube_count": solid_cnt,
        "median_cube_volume": round(med_vol, 3),
        "p90_max_cube_dim": round(p90_dim, 3),
        "tapered_multi_slice_groups": tapered_groups,
        "volume_reduction_pct": vol_reduction_pct,
        "fine_subdiv_ok": fine_ok,
        "target_desc": target_desc,
    }


def audit_v14_mcmodels_craft(
    bbmodel_path_or_dict: Union[Mapping[str, Any], str, Path],
    *,
    archetype: Optional[str] = None,
    geom: Optional[Mapping[str, Any]] = None,
    model: Optional[obr.LoadedModel] = None,
    views: Optional[Mapping[str, Mapping[str, Any]]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
    baseline_median_volume: Optional[float] = None,
) -> Dict[str, Any]:
    """Audit Wave v14.0 Kragan tonal depth (sac do), multi-material contrast, and fine organic subdivision."""
    model_path_ref: Optional[Path] = None
    if isinstance(bbmodel_path_or_dict, (str, Path)):
        model_path_ref = Path(bbmodel_path_or_dict)
        if not model_path_ref.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path_ref}")
        raw_data: Mapping[str, Any] = json.loads(model_path_ref.read_text(encoding="utf-8"))
        loaded_model = model if model is not None else obr.load_model(model_path_ref)
    elif isinstance(bbmodel_path_or_dict, Mapping):
        raw_data = bbmodel_path_or_dict
        if model is not None:
            loaded_model = model
        else:
            name_raw = str(raw_data.get("name") or raw_data.get("model_identifier") or "model")
            safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", name_raw).strip("_") or "model"
            with tempfile.TemporaryDirectory(prefix="omni_v14_craft_") as td:
                tmp_bb = Path(td) / f"{safe_stem}.bbmodel"
                tmp_bb.write_text(json.dumps(dict(raw_data)), encoding="utf-8")
                loaded_model = obr.load_model(tmp_bb)
    else:
        raise TypeError("bbmodel_path_or_dict must be a file path or .bbmodel mapping.")

    v12_res = audit_v12_sculpted_craft(
        raw_data if model_path_ref is None else model_path_ref,
        archetype=archetype,
        geom=geom,
        model=loaded_model,
        views=views,
        prompt_hints=prompt_hints,
    )
    resolved_arch = str(v12_res["archetype"])

    tonal = _v14_audit_tonal_and_material_zones(loaded_model)
    subdiv = _v14_audit_fine_subdivision(
        loaded_model,
        resolved_arch,
        baseline_median_volume=baseline_median_volume,
    )

    hay_parts = [str(loaded_model.name or ""), resolved_arch]
    if model_path_ref is not None:
        hay_parts.append(str(model_path_ref.stem))
    if isinstance(prompt_hints, str):
        hay_parts.append(prompt_hints)
    elif isinstance(prompt_hints, Mapping):
        hay_parts.extend(f"{k} {v}" for k, v in prompt_hints.items())
    elif isinstance(prompt_hints, Sequence):
        hay_parts.extend(str(x) for x in prompt_hints)
    hay_low = " ".join(hay_parts).lower().replace("-", "_")
    is_snow_fur = any(tok in hay_low for tok in _V14_SNOW_FUR_TOKENS)
    is_void_model = any(tok in hay_low for tok in _V12_VOID_DARK_TOKENS)

    texture_median_luma = float(tonal["texture_median_luma"])
    tonal_p90_p10 = float(tonal["tonal_p90_p10"])
    distinct_material_zones = int(tonal["distinct_material_zones"])
    max_single_ramp_share = float(tonal["max_single_ramp_share"])
    coplanar_zfight_pairs = int(v12_res["coplanar_zfight_pairs"])
    visible_eyes_ok = bool(v12_res["visible_eyes_ok"])
    anim_pos_key_ratio = float(v12_res["anim_pos_key_ratio"])
    fine_subdiv_ok = bool(subdiv["fine_subdiv_ok"])

    # Luma calibration gate: 0.40..0.61 standard; snow-white/radiant models up to 0.75 with strong contrast
    luma_min = 0.34 if is_void_model else 0.40
    if is_snow_fur and tonal_p90_p10 >= 0.28 and distinct_material_zones >= 3:
        luma_max_pass = 0.75
        luma_overbright_flag = 0.75
    else:
        luma_max_pass = 0.61
        luma_overbright_flag = 0.63

    luma_in_range = bool(luma_min <= texture_median_luma <= luma_max_pass)
    tonal_range_ok = bool(tonal_p90_p10 >= 0.26)
    multi_material_ok = bool(distinct_material_zones >= 3 and max_single_ramp_share <= 0.68)
    has_anims = bool(raw_data.get("animations"))
    is_creature = resolved_arch in ARTICULATED_CREATURE_ARCHETYPES
    anim_pos_ok = bool((anim_pos_key_ratio >= 0.18) if (has_anims or is_creature) else True)

    issues: List[Dict[str, Any]] = []
    if texture_median_luma > luma_overbright_flag:
        issues.append(
            {
                "code": "OVERBRIGHT_CHALKY",
                "severity": "critical",
                "measured": texture_median_luma,
                "target": f"{luma_min:.2f}..{luma_max_pass:.2f}",
            }
        )
    elif texture_median_luma > luma_max_pass:
        issues.append(
            {
                "code": "V14_SLIGHTLY_BRIGHT_LUMA",
                "severity": "major",
                "measured": texture_median_luma,
                "target": f"{luma_min:.2f}..{luma_max_pass:.2f}",
            }
        )
    if texture_median_luma < (0.30 if is_void_model else 0.37):
        issues.append(
            {
                "code": "TOO_DARK_MUDDY",
                "severity": "critical",
                "measured": texture_median_luma,
                "target": f"{luma_min:.2f}..{luma_max_pass:.2f}",
            }
        )
    elif texture_median_luma < luma_min:
        issues.append(
            {
                "code": "V14_LOW_LUMA",
                "severity": "major",
                "measured": texture_median_luma,
                "target": f"{luma_min:.2f}..{luma_max_pass:.2f}",
            }
        )
    if not tonal_range_ok:
        issues.append(
            {
                "code": "V14_FLAT_TONAL_RANGE",
                "severity": "critical",
                "measured": tonal_p90_p10,
                "target": ">= 0.26",
            }
        )
    if distinct_material_zones < 3:
        issues.append(
            {
                "code": "V14_LOW_MATERIAL_VARIETY",
                "severity": "critical",
                "measured": distinct_material_zones,
                "target": ">= 3",
            }
        )
    if max_single_ramp_share > 0.68:
        issues.append(
            {
                "code": "V14_MONOCHROME_SINGLE_RAMP_WASH",
                "severity": "critical",
                "measured": max_single_ramp_share,
                "target": "<= 0.68",
            }
        )
    if coplanar_zfight_pairs > 0:
        issues.append(
            {
                "code": "V14_COPLANAR_ZFIGHT",
                "severity": "critical",
                "measured": coplanar_zfight_pairs,
                "target": 0,
            }
        )
    if not visible_eyes_ok:
        issues.append(
            {
                "code": "V14_BLANK_EYELESS_FACE",
                "severity": "critical",
                "measured": False,
                "target": True,
            }
        )
    if not anim_pos_ok:
        issues.append(
            {
                "code": "V14_WEIGHTLESS_ANIM_LOW_POS_KEYS",
                "severity": "major",
                "measured": anim_pos_key_ratio,
                "target": ">= 0.18",
            }
        )
    if not fine_subdiv_ok:
        issues.append(
            {
                "code": "V14_BOXY_LOW_SUBDIVISION",
                "severity": "major",
                "measured": {
                    "total_cube_count": subdiv["total_cube_count"],
                    "solid_cube_count": subdiv["solid_cube_count"],
                    "median_cube_volume": subdiv["median_cube_volume"],
                    "tapered_multi_slice_groups": subdiv["tapered_multi_slice_groups"],
                },
                "target": subdiv["target_desc"],
            }
        )

    # Calibrated 0..100 Wave v14 score
    s_luma = 18.0 if luma_in_range else max(0.0, 18.0 - abs(texture_median_luma - 0.50) * 60.0)
    s_tonal = 18.0 if tonal_range_ok else 18.0 * _clamp(tonal_p90_p10 / 0.26, 0.0, 1.0)
    s_zones = 12.0 if distinct_material_zones >= 3 else 12.0 * (distinct_material_zones / 3.0)
    s_share = 12.0 if max_single_ramp_share <= 0.68 else max(0.0, 12.0 * (1.0 - (max_single_ramp_share - 0.68) / 0.32))
    s_subdiv = 16.0 if fine_subdiv_ok else 6.0
    s_v12 = 24.0 * _clamp(float(v12_res["v12_craft_score"]) / 100.0, 0.0, 1.0)
    v14_score = round(_clamp(s_luma + s_tonal + s_zones + s_share + s_subdiv + s_v12, 0.0, 100.0), 2)

    gates = {
        "passes_luma_calibration_gate": luma_in_range,
        "passes_tonal_depth_gate": tonal_range_ok,
        "passes_multi_material_zones_gate": bool(distinct_material_zones >= 3),
        "passes_max_ramp_share_gate": bool(max_single_ramp_share <= 0.68),
        "passes_zero_zfight_gate": bool(coplanar_zfight_pairs == 0),
        "passes_visible_eyes_gate": visible_eyes_ok,
        "passes_anim_pos_key_gate": anim_pos_ok,
        "passes_fine_subdiv_gate": fine_subdiv_ok,
        "passes_v12_all_gates": bool(v12_res["all_gates_passed"]),
    }

    return {
        "audit_version": JUDGE_V14_VERSION,
        "model": loaded_model.name,
        "archetype": resolved_arch,
        "is_snow_fur_model": is_snow_fur,
        "texture_median_luma": texture_median_luma,
        "texture_luma_p10": tonal["texture_luma_p10"],
        "texture_luma_p90": tonal["texture_luma_p90"],
        "tonal_p90_p10": tonal_p90_p10,
        "distinct_material_zones": distinct_material_zones,
        "max_single_ramp_share": max_single_ramp_share,
        "material_zone_shares": tonal["material_zone_shares"],
        "coplanar_zfight_pairs": coplanar_zfight_pairs,
        "visible_eyes_ok": visible_eyes_ok,
        "anim_pos_key_ratio": anim_pos_key_ratio,
        "fine_subdiv_ok": fine_subdiv_ok,
        "total_cube_count": subdiv["total_cube_count"],
        "solid_cube_count": subdiv["solid_cube_count"],
        "median_cube_volume": subdiv["median_cube_volume"],
        "p90_max_cube_dim": subdiv["p90_max_cube_dim"],
        "tapered_multi_slice_groups": subdiv["tapered_multi_slice_groups"],
        "volume_reduction_pct": subdiv["volume_reduction_pct"],
        "palette_color_count": int(v12_res["palette_color_count"]),
        "edge_bevel_ao_contrast": float(v12_res["edge_bevel_ao_contrast"]),
        "texel_density_median": float(v12_res["texel_density_median"]),
        "texel_density_spread": float(v12_res["texel_density_spread"]),
        "v12_craft_score": float(v12_res["v12_craft_score"]),
        "v14_craft_score": v14_score,
        "v14_craft_grade": _grade_from_score(v14_score),
        "gates": gates,
        "all_gates_passed": bool(all(gates.values())),
        "issues": issues,
        "v12_issues": v12_res["issues"],
    }


# ---------------------------------------------------------------------------
# 4. Main 3D Judge API
# ---------------------------------------------------------------------------


def judge_model(
    model_path: Union[str, Path],
    archetype: Optional[str] = None,
    expected_palette: Optional[Union[str, Mapping[str, Any]]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
    priors: Optional[Mapping[str, Any]] = None,
    render_size: int = 224,
    anim_frames: int = 36,
    save_views_dir: Optional[Union[str, Path]] = None,
    framing_override: Optional[obr.FramingSpec] = None,
    target_style_school: Optional[str] = None,
    strict_commercial: bool = False,
) -> Dict[str, Any]:
    """Run full 7-axis visual, geometric, rig, UV, and animation evaluation on a 3D model."""
    p = Path(model_path)
    if not p.is_file():
        raise FileNotFoundError(f"Model file not found: {p}")

    raw_data = json.loads(p.read_text(encoding="utf-8"))
    model = obr.load_model(p)
    mesh = obr.compile_model_mesh(model)

    priors_bundle = priors if priors is not None else load_archetype_priors()
    arch_map = priors_bundle.get("archetypes") if isinstance(priors_bundle, Mapping) else {}
    if not isinstance(arch_map, Mapping):
        arch_map = FALLBACK_ARCHETYPE_PRIORS

    resolved_arch = archetype or infer_archetype(p, model.name, model=model, prompt_hints=prompt_hints)
    if resolved_arch not in arch_map:
        resolved_arch = "biped_boss"
    prior = arch_map.get(resolved_arch) or FALLBACK_ARCHETYPE_PRIORS.get(resolved_arch, FALLBACK_ARCHETYPE_PRIORS["biped_boss"])

    palette_spec = infer_expected_palette(
        p,
        model_name=model.name,
        archetype=resolved_arch,
        expected_palette=expected_palette,
        prompt_hints=prompt_hints,
    )

    fmt = "bbmodel" if model.is_bbmodel else "mc_json_3d"
    geom = oc.audit_obb_geometry(raw_data, model_format=fmt)
    clean_skin_raw = oss.audit_clean_topology_and_skin(raw_data) if model.is_bbmodel else None

    # Render Front, Side, Top, 3/4 Iso on rest pose (clip=None, t=0)
    views = render_multiview_rgba(
        model, mesh, clip=None, time_sec=0.0, size=render_size, save_dir=save_views_dir
    )

    prescriptions: List[Dict[str, Any]] = []

    s_albedo, m_albedo = _score_albedo_material_fidelity(
        model, views, resolved_arch, palette_spec, prior, prescriptions
    )
    s_sil, m_sil = _score_silhouette_and_proportions(
        views,
        geom,
        resolved_arch,
        prior,
        prescriptions,
        model=model,
        model_path=p,
        prompt_hints=prompt_hints,
        mesh=mesh,
        framing_override=framing_override,
    )
    s_rig, m_rig, tree = _score_articulation_and_rest_pose(
        model,
        geom,
        resolved_arch,
        prior,
        prescriptions,
        views=views,
        clean_skin_audit=clean_skin_raw,
    )
    s_anim, m_anim = _score_animation_fluidity_and_physics(
        model,
        mesh,
        tree,
        resolved_arch,
        prior,
        prescriptions,
        anim_frames=anim_frames,
        model_path=p,
        prompt_hints=prompt_hints,
    )
    s_geom, m_geom = _score_geometry_cleanliness(geom, prescriptions, model=model, raw_data=raw_data)
    s_uv, m_uv = _score_uv_bleed_and_pixel_craft(model, prescriptions)
    s_vfx, m_vfx = _score_vfx_and_detail_craft(
        model, views, geom, resolved_arch, prescriptions
    )

    v64_diag = _compute_v64_style_commercial_diagnostics(
        raw_data=raw_data,
        model=model,
        views=views,
        resolved_arch=resolved_arch,
        m_albedo=m_albedo,
        m_sil=m_sil,
        m_rig=m_rig,
        m_anim=m_anim,
        target_style_school=target_style_school,
        prompt_hints=prompt_hints,
    )
    v65_diag = _compute_v65_organic_choreography_diagnostics(
        raw_data=raw_data,
        model=model,
        resolved_arch=resolved_arch,
    )
    v64_diag["max_single_cube_volume_share"] = v65_diag["max_single_cube_volume_share"]
    v64_diag["chamfer_facet_ratio"] = v65_diag["chamfer_facet_ratio"]
    v64_diag["choreography_variety_score"] = v65_diag["choreography_variety_score"]

    strict_penalty = 0.0
    if strict_commercial:
        anim_st = v64_diag["commercial_anim_states"]
        if anim_st["missing_states"]:
            strict_penalty += min(6.0, 1.5 * len(anim_st["missing_states"]))
            _add_prescription(
                prescriptions,
                code="MISSING_COMMERCIAL_ANIM_STATE",
                axis="animation_fluidity_and_physics",
                severity="major",
                summary=(
                    f"Missing commercial animation state(s): {', '.join(anim_st['missing_states'])} "
                    f"(coverage={anim_st['coverage_ratio']:.0%})."
                ),
                measured=anim_st["present_states"],
                target=anim_st["required_states"],
                fix="Run omni_commercial_pack.ensure_commercial_animations() to complete all required commercial states.",
            )
        if anim_st["has_duplicate_clips"]:
            strict_penalty += 4.0
            pairs_txt = ", ".join(f"{a}=={b}" for a, b in anim_st["duplicate_clip_pairs"])
            _add_prescription(
                prescriptions,
                code="DUPLICATE_ANIMATION_CLIP",
                axis="animation_fluidity_and_physics",
                severity="major",
                summary=f"Duplicate/shallow-copied animation clip(s) detected: {pairs_txt}.",
                measured=anim_st["duplicate_clip_pairs"],
                target=[],
                fix="Author genuinely distinct choreography per clip (never copy attack onto skill_cast).",
            )
        ssm = v64_diag["style_school_match"]
        if ssm["evaluated"] and not ssm["passed"]:
            strict_penalty += 3.0
            _add_prescription(
                prescriptions,
                code="STYLE_SCHOOL_MISMATCH",
                axis="silhouette_and_proportions",
                severity="minor",
                summary=(
                    f"Model aligned {ssm['match_score']}% with target style school '{ssm['target_school']}' "
                    f"({'; '.join(ssm['notes'][:3])})."
                ),
                measured=ssm["checks"],
                target={"target_school": ssm["target_school"], "match_score_min": 70.0},
                fix="Adjust geometry rotation density, palette discipline, and value contrast to match the target style school.",
            )
        if (
            resolved_arch in ARTICULATED_CREATURE_ARCHETYPES
            and v65_diag["max_single_cube_volume_share"] > 0.14
        ):
            strict_penalty += 3.5
            _add_prescription(
                prescriptions,
                code="MONOLITHIC_BOXY_TORSO",
                axis="silhouette_and_proportions",
                severity="major",
                summary=(
                    f"Single solid cube '{v65_diag['largest_cube_name']}' on bone '{v65_diag['largest_cube_bone']}' "
                    f"consumes {v65_diag['max_single_cube_volume_share']:.1%} of total model volume (> 14% cap)."
                ),
                measured={
                    "max_single_cube_volume_share": v65_diag["max_single_cube_volume_share"],
                    "largest_cube_name": v65_diag["largest_cube_name"],
                    "largest_cube_dims": v65_diag["largest_cube_dims"],
                },
                target={"max_single_cube_volume_share_max": 0.095},
                fix="Decompose monolithic torso/head/abdomen blocks into 9-12 chamfered 15-45 deg plates and tapered sub-volumes (each <= 8.5% volume).",
            )

    alpha_wipe_audit = _audit_thin_plane_alpha_cutouts(raw_data, model)
    alpha_wipe_penalty = float(alpha_wipe_audit.get("opaque_vfx_plane_wipe_penalty") or 0.0)
    if alpha_wipe_audit["opaque_vfx_plane_wipe_count"] > 0:
        flagged_planes = alpha_wipe_audit["flagged_opaque_planes"]
        sample_desc = ", ".join(
            f"{fp['cube']} (tf={fp['max_transparent_fraction']:.1%})"
            for fp in flagged_planes[:8]
        )
        _add_prescription(
            prescriptions,
            code="OPAQUE_VFX_PLANE_ALPHA_WIPE",
            axis="vfx_and_detail_craft",
            severity="critical",
            summary=(
                f"{alpha_wipe_audit['opaque_vfx_plane_wipe_count']} thin VFX/cutout plane(s) have wiped "
                f"alpha masks (< 8% transparent): {sample_desc}."
            ),
            measured={
                "opaque_vfx_plane_wipe_count": alpha_wipe_audit["opaque_vfx_plane_wipe_count"],
                "flagged_opaque_planes": flagged_planes[:12],
            },
            target={
                "opaque_vfx_plane_wipe_count": 0,
                "min_transparent_fraction": 0.08,
            },
            fix=(
                "Preserve source alpha cutout masks on thin VFX, rune, slash, fin, plume, crest, pelt, "
                "and banner planes in rebake_world_space_clean_skin_atlas() or paint semantic cutout motifs."
            ),
        )

    total = round(
        _clamp(
            s_albedo + s_sil + s_rig + s_anim + s_geom + s_uv + s_vfx - strict_penalty - alpha_wipe_penalty,
            0.0,
            100.0,
        ),
        2,
    )
    grade = _grade_from_score(total)

    subscores_map = {
        "albedo_material_fidelity": s_albedo,
        "silhouette_and_proportions": s_sil,
        "articulation_and_rest_pose": s_rig,
        "animation_fluidity_and_physics": s_anim,
        "geometry_cleanliness": s_geom,
        "uv_bleed_and_pixel_craft": s_uv,
        "vfx_and_detail_craft": s_vfx,
    }
    human_calibrated_score, v71_diag = _compute_v71_watertight_kinematics_and_human_score(
        raw_data=raw_data,
        model=model,
        geom=geom,
        resolved_arch=resolved_arch,
        subscores=subscores_map,
        m_anim=m_anim,
        v64_diag=v64_diag,
        v65_diag=v65_diag,
    )
    human_calibrated_v72_score, v72_audit = _compute_v72_critic_calibrated_audit(
        raw_data=raw_data,
        model=model,
        resolved_arch=resolved_arch,
        human_calibrated_score=human_calibrated_score,
        v71_diag=v71_diag,
        prescriptions=prescriptions,
    )
    human_calibrated_v80_score, v80_clean_skin_audit = _compute_v80_clean_skin_audit(
        raw_data=raw_data,
        model=model,
        human_calibrated_v72_score=human_calibrated_v72_score,
        precomputed_raw_audit=clean_skin_raw,
        alpha_wipe_audit=alpha_wipe_audit,
    )
    v12_sculpted_craft_audit = audit_v12_sculpted_craft(
        raw_data,
        archetype=resolved_arch,
        geom=geom,
        model=model,
        views=views,
        prompt_hints=prompt_hints,
    )

    severity_rank = {"critical": 0, "major": 1, "minor": 2}
    prescriptions.sort(key=lambda item: (severity_rank.get(item["severity"], 3), item["axis"], item["code"]))

    corpus_comparison = {
        "archetype": resolved_arch,
        "corpus_sample_count": int(prior.get("sample_count") or 0),
        "cubes": {
            "model": m_sil["visible_cube_count"],
            "corpus_p50": _prior_stat(prior, "cube_count", "p50", 48.0),
            "corpus_p75": _prior_stat(prior, "cube_count", "p75", 96.0),
        },
        "bones": {
            "model": m_rig["visible_structural_bones"],
            "corpus_p50": _prior_stat(prior, "bone_count", "p50", 16.0),
            "corpus_p75": _prior_stat(prior, "bone_count", "p75", 32.0),
        },
        "rotated_cube_ratio": {
            "model": m_rig["rotated_cube_ratio"],
            "corpus_p50": _prior_stat(prior, "rotated_cube_ratio", "p50", 0.42),
            "corpus_p75": _prior_stat(prior, "rotated_cube_ratio", "p75", 0.65),
        },
        "animations": {
            "model": m_anim.get("animation_count", 0),
            "corpus_p50": _prior_stat(prior, "animation_count", "p50", 6.0),
        },
        "albedo_L_p50": {
            "model": m_albedo.get("rendered_L_p50"),
            "corpus_p50": _prior_stat(prior, "albedo_L_p50", "p50", 0.52),
        },
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "judge_version": JUDGE_VERSION,
        "model": model.name,
        "path": str(p),
        "score": total,
        "grade": grade,
        "human_calibrated_score": human_calibrated_score,
        "human_calibrated_v72_score": human_calibrated_v72_score,
        "human_calibrated_v80_score": human_calibrated_v80_score,
        "v12_craft_score": v12_sculpted_craft_audit["v12_craft_score"],
        "v12_craft_grade": v12_sculpted_craft_audit["v12_craft_grade"],
        "archetype": resolved_arch,
        "resolved_backdrop": m_albedo.get("resolved_backdrop"),
        "subscores": subscores_map,
        "metrics": {
            "albedo_material_fidelity": m_albedo,
            "silhouette_and_proportions": m_sil,
            "articulation_and_rest_pose": m_rig,
            "animation_fluidity_and_physics": m_anim,
            "geometry_cleanliness": m_geom,
            "uv_bleed_and_pixel_craft": m_uv,
            "vfx_and_detail_craft": m_vfx,
        },
        "v64_style_commercial": v64_diag,
        "v65_organic_choreography": v65_diag,
        "v71_watertight_kinematics": v71_diag,
        "v72_critic_calibrated_audit": v72_audit,
        "v80_clean_skin_audit": v80_clean_skin_audit,
        "v12_sculpted_craft_audit": v12_sculpted_craft_audit,
        "prescriptions": prescriptions,
        "corpus_comparison": corpus_comparison,
    }


def judge_bbmodel(
    bb_or_path: Union[Mapping[str, Any], str, Path],
    archetype: Optional[str] = None,
    expected_palette: Optional[Union[str, Mapping[str, Any]]] = None,
    prompt_hints: Optional[Union[str, Sequence[str], Mapping[str, Any]]] = None,
    priors: Optional[Mapping[str, Any]] = None,
    render_size: int = 224,
    anim_frames: int = 36,
    save_views_dir: Optional[Union[str, Path]] = None,
    framing_override: Optional[obr.FramingSpec] = None,
    target_style_school: Optional[str] = None,
    strict_commercial: bool = False,
) -> Dict[str, Any]:
    """Evaluate a .bbmodel file path or in-memory .bbmodel dict with Judge v7.1 + v7.2 critic calibration."""
    if isinstance(bb_or_path, (str, Path)):
        return judge_model(
            bb_or_path,
            archetype=archetype,
            expected_palette=expected_palette,
            prompt_hints=prompt_hints,
            priors=priors,
            render_size=render_size,
            anim_frames=anim_frames,
            save_views_dir=save_views_dir,
            framing_override=framing_override,
            target_style_school=target_style_school,
            strict_commercial=strict_commercial,
        )
    if not isinstance(bb_or_path, Mapping):
        raise TypeError("bb_or_path must be a file path or .bbmodel mapping.")
    name_raw = str(bb_or_path.get("name") or bb_or_path.get("model_identifier") or "model")
    safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", name_raw).strip("_") or "model"
    with tempfile.TemporaryDirectory(prefix="omni_judge_bb_") as td:
        tmp_bb = Path(td) / f"{safe_stem}.bbmodel"
        tmp_bb.write_text(json.dumps(dict(bb_or_path)), encoding="utf-8")
        return judge_model(
            tmp_bb,
            archetype=archetype,
            expected_palette=expected_palette,
            prompt_hints=prompt_hints,
            priors=priors,
            render_size=render_size,
            anim_frames=anim_frames,
            save_views_dir=save_views_dir,
            framing_override=framing_override,
            target_style_school=target_style_school,
            strict_commercial=strict_commercial,
        )


def discover_models_in_dir(
    target_dir: Union[str, Path], include_mc_json: bool = False
) -> List[Path]:
    """Find all .bbmodel files (and optionally standalone MC 3D .json models) under target_dir."""
    root = Path(target_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Directory not found: {root}")

    bbmodels = sorted(root.rglob("*.bbmodel"))
    chosen: List[Path] = list(bbmodels)
    bb_stems = {(p.parent.resolve(), p.stem.lower()) for p in bbmodels}

    if include_mc_json:
        for jp in sorted(root.rglob("*.json")):
            if (jp.parent.resolve(), jp.stem.lower()) in bb_stems:
                continue
            try:
                data = json.loads(jp.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("elements"), list) and data["elements"]:
                    chosen.append(jp)
            except Exception:
                continue
    return sorted(chosen)


def judge_directory(
    target_dir: Union[str, Path],
    include_mc_json: bool = False,
    priors: Optional[Mapping[str, Any]] = None,
    render_size: int = 224,
    anim_frames: int = 36,
) -> Dict[str, Any]:
    """Evaluate all models in a directory and aggregate per-axis and prescription summaries."""
    priors_bundle = priors if priors is not None else load_archetype_priors()
    model_paths = discover_models_in_dir(target_dir, include_mc_json=include_mc_json)

    results: List[Dict[str, Any]] = []
    for mp in model_paths:
        results.append(
            judge_model(
                mp,
                priors=priors_bundle,
                render_size=render_size,
                anim_frames=anim_frames,
            )
        )

    scores = [r["score"] for r in results]
    human_scores = [r["human_calibrated_score"] for r in results]
    human_v72_scores = [r["human_calibrated_v72_score"] for r in results]
    human_v80_scores = [r["human_calibrated_v80_score"] for r in results]
    axis_names = (
        "albedo_material_fidelity",
        "silhouette_and_proportions",
        "articulation_and_rest_pose",
        "animation_fluidity_and_physics",
        "geometry_cleanliness",
        "uv_bleed_and_pixel_craft",
        "vfx_and_detail_craft",
    )
    axis_means = {
        ax: round(float(np.mean([r["subscores"][ax] for r in results])), 2) if results else 0.0
        for ax in axis_names
    }
    grade_dist = Counter(r["grade"] for r in results)
    rx_counter = Counter(
        rx["code"] for r in results for rx in r.get("prescriptions", [])
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "judge_version": JUDGE_VERSION,
        "evaluated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_dir": str(Path(target_dir).resolve()),
        "model_count": len(results),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "median_score": round(float(np.median(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "mean_human_calibrated_score": round(float(np.mean(human_scores)), 2) if human_scores else 0.0,
        "median_human_calibrated_score": round(float(np.median(human_scores)), 2) if human_scores else 0.0,
        "min_human_calibrated_score": round(float(min(human_scores)), 2) if human_scores else 0.0,
        "max_human_calibrated_score": round(float(max(human_scores)), 2) if human_scores else 0.0,
        "mean_human_calibrated_v72_score": round(float(np.mean(human_v72_scores)), 2) if human_v72_scores else 0.0,
        "median_human_calibrated_v72_score": round(float(np.median(human_v72_scores)), 2) if human_v72_scores else 0.0,
        "min_human_calibrated_v72_score": round(float(min(human_v72_scores)), 2) if human_v72_scores else 0.0,
        "max_human_calibrated_v72_score": round(float(max(human_v72_scores)), 2) if human_v72_scores else 0.0,
        "mean_human_calibrated_v80_score": round(float(np.mean(human_v80_scores)), 2) if human_v80_scores else 0.0,
        "median_human_calibrated_v80_score": round(float(np.median(human_v80_scores)), 2) if human_v80_scores else 0.0,
        "min_human_calibrated_v80_score": round(float(min(human_v80_scores)), 2) if human_v80_scores else 0.0,
        "max_human_calibrated_v80_score": round(float(max(human_v80_scores)), 2) if human_v80_scores else 0.0,
        "grade_distribution": dict(sorted(grade_dist.items())),
        "axis_means": axis_means,
        "top_prescriptions": dict(rx_counter.most_common(15)),
        "models": results,
    }


# ---------------------------------------------------------------------------
# 5. Standalone 2D Pixel-Art Animation Judge
# ---------------------------------------------------------------------------


def _slice_sprite_frames(
    rgba: np.ndarray, mcmeta: Optional[Mapping[str, Any]] = None
) -> Tuple[List[np.ndarray], int, bool]:
    """Slice a vertical Minecraft animated sprite strip into individual RGBA frames."""
    h, w = int(rgba.shape[0]), int(rgba.shape[1])
    frame_h = w if (h >= w and w > 0 and h % w == 0) else h
    frametime = 2
    interpolate = False
    frame_order: Optional[List[int]] = None

    if isinstance(mcmeta, Mapping):
        anim = mcmeta.get("animation")
        if isinstance(anim, Mapping):
            frametime = max(1, int(anim.get("frametime") or 2))
            interpolate = bool(anim.get("interpolate", False))
            if isinstance(anim.get("height"), int) and anim["height"] > 0:
                frame_h = int(anim["height"])
            raw_frames = anim.get("frames")
            if isinstance(raw_frames, list) and raw_frames:
                order: List[int] = []
                for item in raw_frames:
                    if isinstance(item, int):
                        order.append(item)
                    elif isinstance(item, Mapping) and "index" in item:
                        order.append(int(item["index"]))
                if order:
                    frame_order = order

    raw_count = max(1, h // max(1, frame_h))
    raw_frames_list = [
        rgba[i * frame_h : (i + 1) * frame_h, :, :] for i in range(raw_count)
    ]
    if frame_order:
        frames = [raw_frames_list[idx % raw_count] for idx in frame_order]
    else:
        frames = raw_frames_list
    return frames, frametime, interpolate


def judge_2d_sprite_animation(
    sheet_path: Union[str, Path],
    mcmeta_path: Optional[Union[str, Path]] = None,
    sprite_priors_path: Union[str, Path] = DEFAULT_SPRITE_PRIORS_PATH,
) -> Dict[str, Any]:
    """Score an animated 2D Minecraft sprite sheet (0..100) across 5 pixel-art axes."""
    p = Path(sheet_path)
    if not p.is_file():
        raise FileNotFoundError(f"Sprite sheet not found: {p}")

    rgba = np.asarray(Image.open(p).convert("RGBA"), dtype=np.uint8)
    mc_p = Path(mcmeta_path) if mcmeta_path is not None else Path(f"{p}.mcmeta")
    mcmeta_data: Optional[Dict[str, Any]] = None
    if mc_p.is_file():
        try:
            mcmeta_data = json.loads(mc_p.read_text(encoding="utf-8"))
        except Exception:
            mcmeta_data = None

    frames, frametime, interpolate = _slice_sprite_frames(rgba, mcmeta_data)
    n_frames = len(frames)
    fh, fw = int(frames[0].shape[0]), int(frames[0].shape[1])

    prescriptions: List[Dict[str, Any]] = []

    # 1. palette_lock (0..20)
    frame_palettes: List[Set[int]] = []
    all_colors: Set[int] = set()
    for fr in frames:
        op = fr[:, :, 3] >= 128
        if np.any(op):
            rgb = fr[op][:, :3]
            packed = (
                (rgb[:, 0].astype(np.uint32) << 16)
                | (rgb[:, 1].astype(np.uint32) << 8)
                | rgb[:, 2].astype(np.uint32)
            )
            col_set = set(np.unique(packed).tolist())
        else:
            col_set = set()
        frame_palettes.append(col_set)
        all_colors |= col_set

    total_unique = len(all_colors)
    mean_per_frame = float(np.mean([len(s) for s in frame_palettes])) if frame_palettes else 0.0
    if n_frames >= 2 and frame_palettes[0]:
        jaccards = []
        base_pal = frame_palettes[0]
        for s in frame_palettes[1:]:
            u = len(base_pal | s)
            jaccards.append(len(base_pal & s) / float(max(1, u)))
        pal_stability = float(np.mean(jaccards))
    else:
        pal_stability = 1.0

    # Ideal RPG 16x16-32x32 palette size: 6..48 colors
    max_clean_colors = 36 if max(fw, fh) <= 16 else 64
    if total_unique == 0:
        s_palette = 0.0
    else:
        size_s = 1.0 if total_unique <= max_clean_colors else _clamp(max_clean_colors / float(total_unique), 0.2, 1.0)
        variety_s = _clamp(total_unique / 8.0, 0.0, 1.0)
        stab_s = _clamp(pal_stability / 0.72, 0.0, 1.0)
        s_palette = round(20.0 * (0.45 * size_s + 0.25 * variety_s + 0.30 * stab_s), 2)
    if total_unique > max_clean_colors:
        _add_prescription(
            prescriptions,
            code="PALETTE_BLOATED",
            axis="palette_lock",
            severity="major",
            summary=f"Sprite strip uses {total_unique} unique colors (target <= {max_clean_colors} locked pixel palette).",
            measured=total_unique,
            target=f"<= {max_clean_colors}",
            fix="Quantize all animation frames to a single shared Oklab palette with zero anti-aliasing halo colors.",
        )

    # 2. silhouette_readability (0..20)
    ious: List[float] = []
    semi_alpha_ratios: List[float] = []
    fill_ratios: List[float] = []
    outline_contrasts: List[float] = []
    for idx, fr in enumerate(frames):
        alpha = fr[:, :, 3]
        op = alpha >= 128
        semi = (alpha > 16) & (alpha < 220)
        op_cnt = int(op.sum())
        semi_alpha_ratios.append(float(semi.sum() / max(1, op_cnt + int(semi.sum()))))
        fill_ratios.append(float(op_cnt / max(1, fw * fh)))
        if idx > 0:
            prev_op = frames[idx - 1][:, :, 3] >= 128
            union = int((op | prev_op).sum())
            inter = int((op & prev_op).sum())
            ious.append(float(inter / max(1, union)))
        if op_cnt >= 8:
            L_f, _, _, _, _ = oc.srgb_u8_to_oklab_np(fr[:, :, :3])
            pad = np.zeros((fh + 2, fw + 2), dtype=bool)
            pad[1:-1, 1:-1] = op
            out_m = op & ((~pad[:-2, 1:-1]) | (~pad[2:, 1:-1]) | (~pad[1:-1, :-2]) | (~pad[1:-1, 2:]))
            in_m = op & (~out_m)
            if np.any(out_m) and np.any(in_m):
                outline_contrasts.append(float(L_f[in_m].mean() - L_f[out_m].mean()))

    mean_iou = float(np.mean(ious)) if ious else 1.0
    mean_semi = float(np.mean(semi_alpha_ratios)) if semi_alpha_ratios else 0.0
    mean_fill = float(np.mean(fill_ratios)) if fill_ratios else 0.0
    mean_out_c = float(np.mean(outline_contrasts)) if outline_contrasts else 0.0

    iou_s = _clamp(mean_iou / 0.85, 0.0, 1.0)
    crisp_s = _clamp(1.0 - mean_semi / 0.25, 0.0, 1.0)
    fill_s = 1.0 if (0.12 <= mean_fill <= 0.72) else 0.55
    out_s = _clamp((mean_out_c + 0.02) / 0.16, 0.2, 1.0)
    s_silhouette = round(20.0 * (0.35 * iou_s + 0.25 * crisp_s + 0.20 * fill_s + 0.20 * out_s), 2)
    if mean_semi > 0.18:
        _add_prescription(
            prescriptions,
            code="MUDDY_ALPHA_FRINGE",
            axis="silhouette_readability",
            severity="minor",
            summary=f"High semi-transparent fringe ratio ({mean_semi:.2f}) softens pixel silhouette.",
            measured=round(mean_semi, 3),
            target="<= 0.10",
            fix="Use crisp binary alpha on sprite outlines and keep partial alpha strictly for outer aura glow.",
        )

    # 3. temporal_motion_smoothness (0..20)
    step_deltas: List[float] = []
    if n_frames >= 2:
        for i in range(n_frames):
            f_a = frames[i].astype(np.float32) / 255.0
            f_b = frames[(i + 1) % n_frames].astype(np.float32) / 255.0
            op_u = (frames[i][:, :, 3] >= 64) | (frames[(i + 1) % n_frames][:, :, 3] >= 64)
            if np.any(op_u):
                diff = float(np.abs(f_a[op_u] - f_b[op_u]).mean())
            else:
                diff = 0.0
            step_deltas.append(diff)

    mean_delta = float(np.mean(step_deltas)) if step_deltas else 0.0
    loop_delta = step_deltas[-1] if step_deltas else 0.0
    loop_ratio = (loop_delta / max(1e-4, mean_delta)) if mean_delta > 1e-4 else 1.0
    delta_cv = (float(np.std(step_deltas)) / max(1e-4, mean_delta)) if (len(step_deltas) >= 2 and mean_delta > 1e-4) else 0.0

    if n_frames < 2 or mean_delta < 0.002:
        s_temporal = 2.0
        _add_prescription(
            prescriptions,
            code="STATIC_SPRITE_SHEET",
            axis="temporal_motion_smoothness",
            severity="critical",
            summary=f"Sprite strip has negligible frame-to-frame motion (frames={n_frames}, mean_delta={mean_delta:.4f}).",
            measured={"frames": n_frames, "mean_delta": round(mean_delta, 4)},
            target={"frames": ">= 4", "mean_delta": "0.015 - 0.18"},
            fix="Author >= 4 animated frames with a smooth looping shimmer, flame wave, or pulse cycle.",
        )
    else:
        cnt_s = _clamp(n_frames / 6.0, 0.35, 1.0)
        mag_s = 1.0 if (0.012 <= mean_delta <= 0.22) else _clamp(1.0 - abs(mean_delta - 0.08) / 0.25, 0.25, 1.0)
        seam_s = _clamp(1.0 - abs(loop_ratio - 1.0) / 1.5, 0.2, 1.0)
        smooth_s = _clamp(1.0 - max(0.0, delta_cv - 0.35) / 1.0, 0.2, 1.0)
        mc_bonus = 0.08 if mcmeta_data is not None else 0.0
        s_temporal = round(_clamp(20.0 * (0.25 * cnt_s + 0.30 * mag_s + 0.25 * seam_s + 0.20 * smooth_s + mc_bonus), 0.0, 20.0), 2)

    # 4. smear_and_energy_arcs (0..20)
    centroids: List[Tuple[float, float]] = []
    arc_coherences: List[float] = []
    active_px_counts: List[int] = []
    if n_frames >= 2:
        for i in range(n_frames):
            fa = frames[i]
            fb = frames[(i + 1) % n_frames]
            diff_rgb = np.abs(fa[:, :, :3].astype(np.int16) - fb[:, :, :3].astype(np.int16)).max(axis=2)
            changed = (diff_rgb >= 18) & ((fa[:, :, 3] >= 64) | (fb[:, :, 3] >= 64))
            cnt = int(changed.sum())
            active_px_counts.append(cnt)
            if cnt >= 2:
                ys, xs = np.nonzero(changed)
                centroids.append((float(xs.mean()), float(ys.mean())))
                largest_cc = oc.max_4connected_component_px(changed)
                arc_coherences.append(float(largest_cc / float(cnt)))

    centroid_travel = 0.0
    if len(centroids) >= 2:
        pts = np.asarray(centroids, dtype=np.float64)
        centroid_travel = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)))
    mean_coherence = float(np.mean(arc_coherences)) if arc_coherences else 0.0
    mean_active_px = float(np.mean(active_px_counts)) if active_px_counts else 0.0

    travel_s = _clamp(centroid_travel / max(2.0, min(fw, fh) * 0.25), 0.0, 1.0)
    coh_s = _clamp(mean_coherence / 0.45, 0.0, 1.0)
    act_s = _clamp(mean_active_px / max(6.0, fw * fh * 0.04), 0.0, 1.0)
    s_arcs_raw = 20.0 * (0.40 * travel_s + 0.35 * coh_s + 0.25 * act_s)

    # 4b. INTERIOR_MOTION_RATIO: require >= 8% temporal variance inside persistent base silhouette
    interior_motion_ratio = 0.0
    if n_frames >= 2:
        op_stack = np.stack([fr[:, :, 3] >= 128 for fr in frames], axis=0)
        persist_frac = op_stack.mean(axis=0)
        base_sil = persist_frac >= 0.75
        if not np.any(base_sil):
            base_sil = persist_frac >= 0.50
        base_cnt = int(base_sil.sum())
        if base_cnt > 0:
            rgb_stack = np.stack([fr[:, :, :3].astype(np.float32) for fr in frames], axis=0)
            px_range = (rgb_stack.max(axis=0) - rgb_stack.min(axis=0)).max(axis=2)
            interior_active = int(((px_range >= 16.0) & base_sil).sum())
            interior_motion_ratio = float(interior_active / float(base_cnt))
        if interior_motion_ratio < 0.08:
            pen_int = min(8.0, (0.08 - interior_motion_ratio) * 85.0 + 1.8)
            s_arcs_raw = max(0.0, s_arcs_raw - pen_int)
            if interior_motion_ratio < 0.04:
                s_arcs_raw = min(s_arcs_raw, 12.0)
            _add_prescription(
                prescriptions,
                code="LOW_INTERIOR_MOTION",
                axis="smear_and_energy_arcs",
                severity="major",
                summary=(
                    f"Base sprite silhouette is nearly frozen (interior_motion_ratio={interior_motion_ratio:.1%} < 8%); "
                    f"animation relies mostly on exterior orbiters."
                ),
                measured={"interior_motion_ratio": round(interior_motion_ratio, 4)},
                target={"interior_motion_ratio_min": 0.08},
                fix="Animate the sprite interior directly (diagonal blade-edge specular glint sweeps, breathing gem core, shifting fur/ember highlights) rather than orbiting an external ring over a static body.",
            )

    s_arcs = round(_clamp(s_arcs_raw, 0.0, 20.0), 2)
    if s_arcs < 10.0:
        _add_prescription(
            prescriptions,
            code="WEAK_MOTION_ARCS",
            axis="smear_and_energy_arcs",
            severity="minor",
            summary=f"Animated highlight/energy motion is weak or scattered (travel={centroid_travel:.2f}px, coherence={mean_coherence:.2f}).",
            measured={"centroid_travel_px": round(centroid_travel, 2), "arc_coherence": round(mean_coherence, 3)},
            target={"centroid_travel_px": ">= 4.0", "arc_coherence": ">= 0.40"},
            fix="Drive a coherent traveling glint sweep, ember wave, or energy smear arc across consecutive frames.",
        )

    # 5. oklab_realism (0..20) + JAPPA_HUE_SHIFTED_OUTLINE
    frame_stats = [oc.analyze_texture_image(fr) for fr in frames]
    mean_dL = float(np.mean([st["dL"] for st in frame_stats]))
    mean_dh = float(np.mean([st["abs_dh_deg"] for st in frame_stats]))
    mean_grain = float(np.mean([st["micro_grain_std"] for st in frame_stats]))
    max_spec_cluster = max(int(st["max_specular_cluster_px"]) for st in frame_stats)
    mean_spec_ratio = float(np.mean([st["specular_ratio"] for st in frame_stats]))

    pure_black_ratios: List[float] = []
    for fr in frames:
        op = fr[:, :, 3] >= 128
        if int(op.sum()) >= 8:
            pad = np.zeros((fh + 2, fw + 2), dtype=bool)
            pad[1:-1, 1:-1] = op
            out_m = op & ((~pad[:-2, 1:-1]) | (~pad[2:, 1:-1]) | (~pad[1:-1, :-2]) | (~pad[1:-1, 2:]))
            if np.any(out_m):
                out_rgb = fr[out_m][:, :3]
                pure_blk = (out_rgb[:, 0] <= 8) & (out_rgb[:, 1] <= 8) & (out_rgb[:, 2] <= 8)
                pure_black_ratios.append(float(pure_blk.mean()))
    pure_black_outline_ratio = float(np.mean(pure_black_ratios)) if pure_black_ratios else 0.0

    dl_s = _clamp((mean_dL - 0.12) / 0.36, 0.0, 1.0)
    dh_s = _clamp(mean_dh / 18.0, 0.0, 1.0)
    grain_s = 1.0 if (0.035 <= mean_grain <= 0.16) else _clamp(1.0 - abs(mean_grain - 0.08) / 0.12, 0.2, 1.0)
    spec_limit = 20 if max(fw, fh) <= 16 else 48
    spec_s = 1.0 if (max_spec_cluster <= spec_limit and mean_spec_ratio <= 0.28) else 0.45
    s_oklab_raw = 20.0 * (0.35 * dl_s + 0.25 * dh_s + 0.25 * grain_s + 0.15 * spec_s)

    if pure_black_outline_ratio > 0.20:
        blk_pen = min(6.0, (pure_black_outline_ratio - 0.20) * 8.5 + 1.5)
        s_oklab_raw = max(0.0, s_oklab_raw - blk_pen)
        _add_prescription(
            prescriptions,
            code="PURE_BLACK_OUTLINE",
            axis="oklab_realism",
            severity="major",
            summary=(
                f"Sprite outline uses harsh pure #000000 black on {pure_black_outline_ratio:.1%} "
                f"of outline pixels (target <= 20%; use Jappa dark hue-shifted outlines)."
            ),
            measured={"pure_black_outline_ratio": round(pure_black_outline_ratio, 4)},
            target={"pure_black_outline_ratio_max": 0.20},
            fix="Replace pure #000000 outlines with Jappa dark hue-shifted selective outlines (Oklab L=0.18-0.30, C>=0.04) tinted toward each region's shadow hue.",
        )

    s_oklab = round(_clamp(s_oklab_raw, 0.0, 20.0), 2)

    total = round(_clamp(s_palette + s_silhouette + s_temporal + s_arcs + s_oklab, 0.0, 100.0), 2)
    return {
        "sheet": p.name,
        "path": str(p),
        "score": total,
        "grade": _grade_from_score(total),
        "frame_size": [fw, fh],
        "frame_count": n_frames,
        "frametime_ticks": frametime,
        "interpolate": interpolate,
        "has_mcmeta": mcmeta_data is not None,
        "subscores": {
            "palette_lock": s_palette,
            "silhouette_readability": s_silhouette,
            "temporal_motion_smoothness": s_temporal,
            "smear_and_energy_arcs": s_arcs,
            "oklab_realism": s_oklab,
        },
        "metrics": {
            "total_unique_colors": total_unique,
            "mean_colors_per_frame": round(mean_per_frame, 2),
            "palette_stability_jaccard": round(pal_stability, 4),
            "mean_silhouette_iou": round(mean_iou, 4),
            "mean_semi_alpha_ratio": round(mean_semi, 4),
            "mean_outline_contrast": round(mean_out_c, 4),
            "mean_frame_delta": round(mean_delta, 4),
            "loop_seam_ratio": round(loop_ratio, 3),
            "delta_cv": round(delta_cv, 3),
            "centroid_travel_px": round(centroid_travel, 3),
            "arc_coherence": round(mean_coherence, 4),
            "interior_motion_ratio": round(interior_motion_ratio, 4),
            "pure_black_outline_ratio": round(pure_black_outline_ratio, 4),
            "mean_dL": round(mean_dL, 4),
            "mean_abs_dh_deg": round(mean_dh, 2),
            "mean_micro_grain_std": round(mean_grain, 4),
            "max_specular_cluster_px": max_spec_cluster,
        },
        "prescriptions": prescriptions,
    }


# ---------------------------------------------------------------------------
# 6. CLI Entrypoint
# ---------------------------------------------------------------------------


def judge_ui_pack(pack_dir: Union[str, Path]) -> Dict[str, Any]:
    """Audit a 2D GUI/HUD/badge pack across 5 Oklab and pixel-art craft axes (0..100)."""
    root = Path(pack_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"UI pack directory not found: {root}")

    png_paths = sorted(root.rglob("*.png"))
    prescriptions: List[Dict[str, Any]] = []
    if not png_paths:
        _add_prescription(
            prescriptions,
            code="UI_EMPTY_PACK",
            axis="asset_completeness_and_resolution",
            severity="critical",
            summary=f"No PNG assets found in UI pack '{root.name}'.",
            measured=0,
            target=">= 2 PNG assets (sprite/sheet + preview)",
            fix="Generate valid pixel-aligned GUI/HUD PNG textures and a pack preview image.",
        )
        return {
            "pack_id": root.name,
            "path": str(root.resolve()),
            "total_score": 0.0,
            "grade": "F",
            "sub_scores": {
                "oklab_contrast_range": 0.0,
                "palette_harmony": 0.0,
                "crisp_edge_and_slot_alignment": 0.0,
                "zero_pure_black_outline": 0.0,
                "asset_completeness_and_resolution": 0.0,
            },
            "metrics": {},
            "prescriptions": prescriptions,
            "images_audited": 0,
        }

    preview_paths = [p for p in png_paths if "preview" in p.stem.lower()]
    asset_paths = [p for p in png_paths if "preview" not in p.stem.lower()]
    primary_paths = asset_paths if asset_paths else png_paths

    dl_vals: List[float] = []
    c50_vals: List[float] = []
    c90_vals: List[float] = []
    oversat_ratios: List[float] = []
    edge_haze_pcts: List[float] = []
    pure_black_border_pcts: List[float] = []
    valid_asset_count = 0
    clean_alpha_count = 0

    for fp in png_paths:
        try:
            arr = np.asarray(Image.open(fp).convert("RGBA"), dtype=np.uint8)
        except Exception:
            continue
        h, w = int(arr.shape[0]), int(arr.shape[1])
        if w < 4 or h < 4:
            continue
        alpha = arr[:, :, 3]
        op = alpha >= 128
        op_cnt = int(op.sum())
        if op_cnt < 4:
            continue
        valid_asset_count += 1
        has_valid_alpha = bool(np.all((alpha == 0) | (alpha >= 32)))
        if has_valid_alpha:
            clean_alpha_count += 1

        if fp not in primary_paths:
            continue

        rgb_op = arr[op][:, :3]
        L_op, _a, _b, C_op, _h = oc.srgb_u8_to_oklab_np(rgb_op)
        dl = float(np.quantile(L_op, 0.95) - np.quantile(L_op, 0.05))
        c50 = float(np.quantile(C_op, 0.50))
        c90 = float(np.quantile(C_op, 0.90))
        oversat = float(np.mean(C_op > 0.27))
        dl_vals.append(dl)
        c50_vals.append(c50)
        c90_vals.append(c90)
        oversat_ratios.append(oversat)

        # Edge anti-alias haze: semi-transparent pixels touching transparent pixels
        trans = alpha <= 8
        semi = (alpha > 8) & (alpha < 247)
        pad_t = np.ones((h + 2, w + 2), dtype=bool)
        pad_t[1:-1, 1:-1] = trans
        near_trans = pad_t[:-2, 1:-1] | pad_t[2:, 1:-1] | pad_t[1:-1, :-2] | pad_t[1:-1, 2:]
        semi_edge = semi & near_trans
        vis_cnt = max(1, int((alpha > 8).sum()))
        edge_haze_pcts.append(100.0 * float(semi_edge.sum()) / float(vis_cnt))

        # Border pure-black (#000000) check on opaque outer border pixels
        pad_op = np.zeros((h + 2, w + 2), dtype=bool)
        pad_op[1:-1, 1:-1] = op
        border = op & (
            (~pad_op[:-2, 1:-1])
            | (~pad_op[2:, 1:-1])
            | (~pad_op[1:-1, :-2])
            | (~pad_op[1:-1, 2:])
        )
        if border.any():
            b_rgb = arr[border][:, :3]
            pb_pct = 100.0 * float(np.all(b_rgb <= 3, axis=1).mean())
        else:
            pb_pct = 0.0
        pure_black_border_pcts.append(pb_pct)

    mean_dl = float(np.mean(dl_vals)) if dl_vals else 0.0
    mean_c50 = float(np.mean(c50_vals)) if c50_vals else 0.0
    mean_c90 = float(np.mean(c90_vals)) if c90_vals else 0.0
    mean_oversat = float(np.mean(oversat_ratios)) if oversat_ratios else 0.0
    mean_haze_pct = float(np.mean(edge_haze_pcts)) if edge_haze_pcts else 0.0
    mean_pb_pct = float(np.mean(pure_black_border_pcts)) if pure_black_border_pcts else 0.0

    # 1. oklab_contrast_range (0..25): healthy dL >= 0.35
    s_contrast = round(25.0 * _clamp(mean_dl / 0.35, 0.0, 1.0), 2)
    if mean_dl < 0.35:
        _add_prescription(
            prescriptions,
            code="UI_LOW_CONTRAST_RANGE",
            axis="oklab_contrast_range",
            severity="major" if mean_dl < 0.22 else "minor",
            summary=f"UI pack luminance dynamic range is low (mean dL={mean_dl:.3f} < 0.35).",
            measured=round(mean_dl, 4),
            target=">= 0.35",
            fix="Expand Oklab highlight bevels and recessed slot shadows so dL >= 0.35 across UI elements.",
        )

    # 2. palette_harmony (0..20): cohesive Oklab chroma without muddy flatness or harsh oversaturation
    s_harmony = 20.0
    if mean_c90 < 0.032:
        s_harmony -= min(6.0, (0.032 - mean_c90) * 180.0)
        _add_prescription(
            prescriptions,
            code="UI_LOW_CHROMA_ACCENT",
            axis="palette_harmony",
            severity="minor",
            summary=f"UI pack chroma accents are subdued (mean C_p90={mean_c90:.3f} < 0.032).",
            measured=round(mean_c90, 4),
            target="0.035 - 0.24",
            fix="Add subtle warm/cool hue-shifted metallic trims or glowing gem accents in Oklab.",
        )
    if mean_oversat > 0.08 or mean_c90 > 0.26:
        over_pen = min(8.0, max(0.0, mean_oversat - 0.08) * 35.0 + max(0.0, mean_c90 - 0.26) * 60.0)
        s_harmony -= over_pen
        _add_prescription(
            prescriptions,
            code="UI_OVERSATURATED_PALETTE",
            axis="palette_harmony",
            severity="minor",
            summary=f"UI pack exhibits harsh oversaturation (C_p90={mean_c90:.3f}, oversat={mean_oversat:.1%}).",
            measured={"mean_c90": round(mean_c90, 4), "oversat_ratio": round(mean_oversat, 4)},
            target={"mean_c90_max": 0.26, "oversat_ratio_max": 0.08},
            fix="Tone down neon chroma peaks to Jappa-calibrated Oklab ramps (C_p90 <= 0.24).",
        )
    s_harmony = round(_clamp(s_harmony, 0.0, 20.0), 2)

    # 3. crisp_edge_and_slot_alignment (0..20): zero muddy anti-alias border haze
    s_crisp = round(20.0 * _clamp(1.0 - max(0.0, mean_haze_pct - 2.0) / 18.0, 0.0, 1.0), 2)
    if mean_haze_pct > 4.0:
        _add_prescription(
            prescriptions,
            code="UI_BLURRY_EDGE_HAZE",
            axis="crisp_edge_and_slot_alignment",
            severity="major" if mean_haze_pct > 12.0 else "minor",
            summary=f"Semi-transparent anti-alias border haze detected ({mean_haze_pct:.2f}% of visible pixels).",
            measured=round(mean_haze_pct, 3),
            target="<= 2.0%",
            fix="Threshold sprite alpha borders to crisp 0/255 edges using nearest-neighbor pixel alignment.",
        )

    # 4. zero_pure_black_outline (0..15): < 2% pure #000000 border pixels
    s_black = round(15.0 * _clamp(1.0 - max(0.0, mean_pb_pct - 2.0) / 20.0, 0.0, 1.0), 2)
    if mean_pb_pct >= 2.0:
        _add_prescription(
            prescriptions,
            code="UI_PURE_BLACK_OUTLINE",
            axis="zero_pure_black_outline",
            severity="minor",
            summary=f"Pure #000000 border outlines detected ({mean_pb_pct:.2f}% >= 2.0%).",
            measured=round(mean_pb_pct, 3),
            target="< 2.0%",
            fix="Replace pure #000000 outlines with tinted deep shadow colors (L=0.14-0.22 in Oklab).",
        )

    # 5. asset_completeness_and_resolution (0..20)
    has_preview = len(preview_paths) > 0
    has_assets_dir = (root / "assets").is_dir() or len(asset_paths) > 0
    alpha_ratio = float(clean_alpha_count / max(1, valid_asset_count))
    s_comp = (
        (8.0 if valid_asset_count >= 1 else 0.0)
        + (5.0 if has_preview else 0.0)
        + (4.0 * alpha_ratio)
        + (3.0 if has_assets_dir else 0.0)
    )
    s_comp = round(_clamp(s_comp, 0.0, 20.0), 2)
    if not has_preview:
        _add_prescription(
            prescriptions,
            code="UI_MISSING_PREVIEW",
            axis="asset_completeness_and_resolution",
            severity="minor",
            summary="UI pack is missing a *_preview.png showcase asset.",
            measured=False,
            target=True,
            fix="Render a crisp pixel-aligned pack preview PNG alongside the font/GUI textures.",
        )

    total_score = round(_clamp(s_contrast + s_harmony + s_crisp + s_black + s_comp, 0.0, 100.0), 2)
    return {
        "pack_id": root.name,
        "path": str(root.resolve()),
        "total_score": total_score,
        "grade": _grade_from_score(total_score),
        "sub_scores": {
            "oklab_contrast_range": s_contrast,
            "palette_harmony": s_harmony,
            "crisp_edge_and_slot_alignment": s_crisp,
            "zero_pure_black_outline": s_black,
            "asset_completeness_and_resolution": s_comp,
        },
        "metrics": {
            "mean_dL": round(mean_dl, 4),
            "mean_C_p50": round(mean_c50, 4),
            "mean_C_p90": round(mean_c90, 4),
            "mean_oversat_ratio": round(mean_oversat, 4),
            "mean_edge_haze_pct": round(mean_haze_pct, 3),
            "mean_pure_black_border_pct": round(mean_pb_pct, 3),
            "has_preview": has_preview,
            "valid_asset_count": valid_asset_count,
            "asset_texture_count": len(asset_paths),
        },
        "prescriptions": prescriptions,
        "images_audited": len(png_paths),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_model_judge",
        description="Clean-room 7-axis 3D model judge, corpus prior extractor, and 2D sprite animation judge.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ext = sub.add_parser(
        "extract-priors",
        help="Extract clean-room statistical archetype priors from models_catalog.json and corpus zips.",
    )
    p_ext.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_ext.add_argument("--extracted-dir", default=str(DEFAULT_CORPUS_EXTRACTED_DIR))
    p_ext.add_argument("--out", default=str(DEFAULT_PRIORS_PATH))
    p_ext.add_argument("--max-zip-samples", type=int, default=12)

    p_j = sub.add_parser("judge", help="Score a single .bbmodel or Minecraft 3D .json model.")
    p_j.add_argument("model_path", help="Path to .bbmodel or 3D .json file.")
    p_j.add_argument("--archetype", default=None)
    p_j.add_argument("--expected-palette", default=None)
    p_j.add_argument("--prompt-hints", default=None)
    p_j.add_argument("--priors", default=str(DEFAULT_PRIORS_PATH))
    p_j.add_argument("--render-size", type=int, default=224)
    p_j.add_argument("--anim-frames", type=int, default=36)
    p_j.add_argument("--style-school", default=None)
    p_j.add_argument("--strict-commercial", action="store_true")
    p_j.add_argument("--save-views-dir", default=None)
    p_j.add_argument("--out", default=None)

    p_jd = sub.add_parser("judge-dir", help="Score all 3D models in a directory.")
    p_jd.add_argument("target_dir", help="Directory containing .bbmodel / 3D .json files.")
    p_jd.add_argument("--include-mc-json", action="store_true")
    p_jd.add_argument("--priors", default=str(DEFAULT_PRIORS_PATH))
    p_jd.add_argument("--render-size", type=int, default=224)
    p_jd.add_argument("--anim-frames", type=int, default=36)
    p_jd.add_argument("--out", default=None)

    p_2d = sub.add_parser("judge-2d", help="Score an animated 2D Minecraft sprite sheet PNG.")
    p_2d.add_argument("sheet_path", help="Path to vertical animated sprite strip PNG.")
    p_2d.add_argument("--mcmeta", default=None)
    p_2d.add_argument("--out", default=None)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.command == "extract-priors":
        res = build_corpus_archetype_priors(
            catalog_path=args.catalog,
            corpus_extracted_dir=args.extracted_dir if args.extracted_dir else None,
            output_path=args.out,
            max_zip_samples_per_archetype=args.max_zip_samples,
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "judge":
        priors = load_archetype_priors(args.priors)
        res = judge_model(
            args.model_path,
            archetype=args.archetype,
            expected_palette=args.expected_palette,
            prompt_hints=args.prompt_hints,
            priors=priors,
            render_size=args.render_size,
            anim_frames=args.anim_frames,
            save_views_dir=args.save_views_dir,
            target_style_school=args.style_school,
            strict_commercial=args.strict_commercial,
        )
        text = json.dumps(res, indent=2)
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0

    if args.command == "judge-dir":
        priors = load_archetype_priors(args.priors)
        res = judge_directory(
            args.target_dir,
            include_mc_json=args.include_mc_json,
            priors=priors,
            render_size=args.render_size,
            anim_frames=args.anim_frames,
        )
        text = json.dumps(res, indent=2)
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0

    if args.command == "judge-2d":
        res = judge_2d_sprite_animation(args.sheet_path, mcmeta_path=args.mcmeta)
        text = json.dumps(res, indent=2)
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

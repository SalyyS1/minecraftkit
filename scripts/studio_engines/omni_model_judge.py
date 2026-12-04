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
from collections import Counter, defaultdict
from datetime import datetime, timezone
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

import omni_bb_renderer as obr
import omni_corpus as oc


SCHEMA_VERSION = "5.1"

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
        ("wing", "wings", "seraph", "valkyrie", "elytra", "angel_wing", "demon_wing"),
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


def _match_archetype_text(text: str) -> Optional[str]:
    hay = str(text).lower().replace("-", "_")
    tokens = set(re.split(r"[^a-z0-9]+", hay))
    for arch, kws in ARCHETYPE_KEYWORDS:
        for kw in kws:
            if "_" in kw:
                if kw in hay:
                    return arch
            elif kw in tokens or (len(kw) >= 5 and kw in hay):
                return arch
    return None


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
    candidates = [
        f"{p.stem} {model_name}",
        f"{p.parent.name} {p.stem} {model_name} {hint_text}",
    ]
    for cand in candidates:
        found = _match_archetype_text(cand)
        if found is not None:
            return found

    if model is not None:
        bone_names = " ".join(b.name.lower() for b in model.bones[1:])
        found_b = _match_archetype_text(bone_names)
        if found_b is not None:
            return found_b
        n_bones = max(0, len(model.bones) - 1)
        if n_bones >= 14:
            return "biped_boss"
        if n_bones <= 3 and len(model.cubes) >= 8:
            return "furniture_chest"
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

    parts = [str(Path(model_path).stem), str(model_name), str(archetype)]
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
    if any(tok in hay for tok in _DARK_PALETTE_TOKENS):
        return {
            "family": "dark_dramatic",
            "min_L_p50": 0.22,
            "max_L_p50": 0.68,
            "min_L_p90": 0.52,
            "min_C_p50": 0.015,
            "max_grey_mud_ratio": 0.85,
        }
    if any(tok in hay for tok in _WARM_VIVID_TOKENS):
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
    p = Path(priors_path)
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("archetypes"), dict):
                return data
        except Exception:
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

    if mesh.num_quads == 0:
        return {
            "rgb": bg_rgb.astype(np.uint8),
            "albedo_rgb": albedo_buf,
            "fg_mask": fg_mask,
            "emissive_mask": em_mask_buf,
            "emissive_rgb": em_rgb_buf,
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
        }

    active_ids = np.nonzero(q_active)[0]
    wv = w_verts[active_ids]
    uvs = mesh.quad_uvs[active_ids]
    tex_ids = mesh.quad_tex_idx[active_ids]
    ds_flags = mesh.quad_double_sided[active_ids]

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
        }

    wv = wv[in_front]
    cx = cx[in_front]
    cy = cy[in_front]
    cz = cz[in_front]
    uvs = uvs[in_front]
    tex_ids = tex_ids[in_front]
    ds_flags = ds_flags[in_front]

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
        }

    wv = wv[non_deg]
    cx = cx[non_deg]
    cy = cy[non_deg]
    cz = cz[non_deg]
    uvs = uvs[non_deg]
    tex_ids = tex_ids[non_deg]
    ds_flags = ds_flags[non_deg]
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
        }

    cx = cx[keep]
    cy = cy[keep]
    cz = cz[keep]
    uvs = uvs[keep]
    tex_ids = tex_ids[keep]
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
            opaque = samp[:, 3] >= 24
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
            mean_drop >= 0.095
            or bevel_split >= 0.14
            or dark_ratio >= 0.28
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
        if mean_drop >= 0.13 or bevel_split >= 0.18:
            deduct = _clamp(
                max(0.0, mean_drop - 0.10) * 18.0 + max(0.0, bevel_split - 0.15) * 12.0,
                1.0,
                3.2,
            )
            score -= deduct
            _add_prescription(
                prescriptions,
                code="DARK_SEAM_GRID",
                axis="albedo_material_fidelity",
                severity="minor",
                summary=(
                    f"Per-cube bevel borders are overly uniform on {archetype} "
                    f"(mean_seam_drop={mean_drop:.3f}, bevel_split={bevel_split:.3f})."
                ),
                measured={"mean_seam_drop": mean_drop, "mean_bevel_split": bevel_split},
                target={"mean_seam_drop_max": 0.10, "mean_bevel_split_max": 0.14},
                fix="Soften per-cube bevel borders on limbs/robes and reserve crisp dark seams only for armor plate joints.",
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


def _score_silhouette_and_proportions(
    views: Mapping[str, Mapping[str, Any]],
    geom: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 2 (0..20): Multi-view silhouette richness, concavity, 3D volume, and corpus proportion match."""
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
    # Boxy rectangle has iso_ratio ~1.27 and concavity ~0.0.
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

    # Check pancake/flat plank depth on wings/creatures/wearables (weapons can naturally be thin)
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

    score = round(_clamp(comp_score + conc_score + aspect_score + density_score, 0.0, 20.0), 2)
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


def _score_articulation_and_rest_pose(
    model: obr.LoadedModel,
    geom: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any], Dict[str, Any]]:
    """Axis 3 (0..15): Bone chain depth, resting rotation diversity, and anatomical rig depth."""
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
        rot_score += 1.0 * _clamp(unique_rots / 6.0, 0.0, 1.0)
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

    score = round(_clamp(chain_score + rot_score + bone_score, 0.0, 15.0), 2)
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


def _score_animation_fluidity_and_physics(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    tree: Mapping[str, Any],
    archetype: str,
    prior: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
    anim_frames: int = 36,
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

    ground_score = 4.0
    if archetype in GROUNDED_ARCHETYPES:
        if worst_floor_y < -1.0:
            clip_pen = _clamp((-1.0 - worst_floor_y) * 1.1, 1.0, 3.0)
            ground_score -= clip_pen
            _add_prescription(
                prescriptions,
                code="FLOOR_CLIPPING",
                axis="animation_fluidity_and_physics",
                severity="major",
                summary=f"Grounded {archetype} clips below floor plane (min_y={worst_floor_y:.2f} voxels).",
                measured=round(worst_floor_y, 2),
                target=">= -1.0 voxels",
                fix="Raise foot/root pivot curves or add knee flexion so feet stay above y = 0.0.",
            )
        if idle_y_min > 1.5 or (
            archetype in ("kitsune_fox", "quadruped_mount", "biped_boss") and idle_foot_lift > 0.35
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
        "sub_components": {
            "pelvis_weight_shift": round(pelvis_score, 2),
            "chain_phase_lag": round(phase_score, 2),
            "velocity_dynamics": round(dynamics_score, 2),
            "ground_discipline": round(ground_score, 2),
        },
    }
    return score, metrics


def _score_geometry_cleanliness(
    geom: Mapping[str, Any],
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 5 (0..10): Rest-pose 15-axis SAT interpenetration and coplanar z-fight check."""
    overlaps = int(geom.get("interpenetrating_pairs") or 0)
    zfight = int(geom.get("coplanar_zfight_pairs") or 0)
    max_pen = float(geom.get("max_penetration_voxels") or 0.0)
    vis_cubes = max(1, int(geom.get("visible_cube_count") or 1))

    if overlaps == 0 and zfight == 0:
        score = 10.0
    else:
        ov_rate = overlaps / float(vis_cubes)
        ov_pen = min(6.0, overlaps * 0.45 + ov_rate * 4.0) if overlaps > 0 else 0.0
        zf_pen = min(5.0, zfight * 1.5) if zfight > 0 else 0.0
        score = _clamp(10.0 - ov_pen - zf_pen, 0.0, 10.0)
        if overlaps > 0:
            _add_prescription(
                prescriptions,
                code="GEOMETRY_OVERLAP",
                axis="geometry_cleanliness",
                severity="major" if overlaps >= 4 else "minor",
                summary=f"Detected {overlaps} unintended cube overlap pair(s) (max penetration={max_pen:.3f} voxels).",
                measured={"interpenetrating_pairs": overlaps, "max_penetration_voxels": round(max_pen, 3)},
                target={"interpenetrating_pairs": 0},
                fix="Separate intersecting cubes by >= 0.08 voxels or convert outer shell into an inflate layer.",
            )
        if zfight > 0:
            _add_prescription(
                prescriptions,
                code="COPLANAR_ZFIGHT",
                axis="geometry_cleanliness",
                severity="critical" if zfight >= 2 else "major",
                summary=f"Detected {zfight} coplanar z-fighting face pair(s).",
                measured=zfight,
                target=0,
                fix="Offset coplanar faces by >= 0.05 voxels or use positive inflate layering.",
            )

    metrics = {
        "interpenetrating_pairs": overlaps,
        "coplanar_zfight_pairs": zfight,
        "concentric_inflate_pairs": int(geom.get("concentric_inflate_pairs") or 0),
        "max_penetration_voxels": round(max_pen, 4),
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


def _score_vfx_and_detail_craft(
    model: obr.LoadedModel,
    views: Mapping[str, Mapping[str, Any]],
    geom: Mapping[str, Any],
    archetype: str,
    prescriptions: List[Dict[str, Any]],
) -> Tuple[float, Dict[str, Any]]:
    """Axis 7 (0..5): Emissive restraint, VFX 0->1->0 pulse cleanliness, and detail diversity."""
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

    # 7a. Emissive presence & restraint (0..2.5)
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
        em_score = 2.5 if em_ratio >= 0.002 else 2.0
    elif archetype in FANTASY_EMISSIVE_ARCHETYPES:
        em_score = 1.0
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
        em_score = 2.0

    # 7b. VFX 0->1->0 scale pulse cleanliness (0..1.5)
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
        vfx_score = 1.0 if archetype not in ("biped_boss", "dragon", "wraith") else 0.6

    # 7c. Detail diversity (0..1.0): inflate shells + fine detail cubes
    inflate_nz = int((geom.get("inflate_stats") or {}).get("nonzero_count") or 0)
    fine_cubes = 0
    for c in model.cubes:
        dims = [
            abs(c.to_xyz[0] - c.from_xyz[0]),
            abs(c.to_xyz[1] - c.from_xyz[1]),
            abs(c.to_xyz[2] - c.from_xyz[2]),
        ]
        if min(dims) <= 2.0:
            fine_cubes += 1
    fine_ratio = float(fine_cubes / max(1, len(model.cubes)))
    detail_score = (0.5 if inflate_nz > 0 else 0.15) + 0.5 * _clamp(fine_ratio / 0.35, 0.0, 1.0)

    score = round(_clamp(em_score + vfx_score + detail_score, 0.0, 5.0), 2)
    metrics = {
        "has_emissive_asset": has_emissive_asset,
        "rendered_emissive_ratio": round(em_ratio, 4),
        "white_emissive_blob_ratio": round(white_blob_ratio, 4),
        "vfx_bone_count": vfx_bones_found,
        "vfx_pulse_clean": vfx_pulse_clean,
        "inflate_cube_count": inflate_nz,
        "fine_detail_cube_ratio": round(fine_ratio, 4),
    }
    return score, metrics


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

    # Render Front, Side, Top, 3/4 Iso on rest pose (clip=None, t=0)
    views = render_multiview_rgba(
        model, mesh, clip=None, time_sec=0.0, size=render_size, save_dir=save_views_dir
    )

    prescriptions: List[Dict[str, Any]] = []

    s_albedo, m_albedo = _score_albedo_material_fidelity(
        model, views, resolved_arch, palette_spec, prior, prescriptions
    )
    s_sil, m_sil = _score_silhouette_and_proportions(
        views, geom, resolved_arch, prior, prescriptions
    )
    s_rig, m_rig, tree = _score_articulation_and_rest_pose(
        model, geom, resolved_arch, prior, prescriptions
    )
    s_anim, m_anim = _score_animation_fluidity_and_physics(
        model, mesh, tree, resolved_arch, prior, prescriptions, anim_frames=anim_frames
    )
    s_geom, m_geom = _score_geometry_cleanliness(geom, prescriptions)
    s_uv, m_uv = _score_uv_bleed_and_pixel_craft(model, prescriptions)
    s_vfx, m_vfx = _score_vfx_and_detail_craft(
        model, views, geom, resolved_arch, prescriptions
    )

    total = round(
        _clamp(s_albedo + s_sil + s_rig + s_anim + s_geom + s_uv + s_vfx, 0.0, 100.0),
        2,
    )
    grade = _grade_from_score(total)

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
        "model": model.name,
        "path": str(p),
        "score": total,
        "grade": grade,
        "archetype": resolved_arch,
        "subscores": {
            "albedo_material_fidelity": s_albedo,
            "silhouette_and_proportions": s_sil,
            "articulation_and_rest_pose": s_rig,
            "animation_fluidity_and_physics": s_anim,
            "geometry_cleanliness": s_geom,
            "uv_bleed_and_pixel_craft": s_uv,
            "vfx_and_detail_craft": s_vfx,
        },
        "metrics": {
            "albedo_material_fidelity": m_albedo,
            "silhouette_and_proportions": m_sil,
            "articulation_and_rest_pose": m_rig,
            "animation_fluidity_and_physics": m_anim,
            "geometry_cleanliness": m_geom,
            "uv_bleed_and_pixel_craft": m_uv,
            "vfx_and_detail_craft": m_vfx,
        },
        "prescriptions": prescriptions,
        "corpus_comparison": corpus_comparison,
    }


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
        "evaluated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_dir": str(Path(target_dir).resolve()),
        "model_count": len(results),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "median_score": round(float(np.median(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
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
    s_arcs = round(20.0 * (0.40 * travel_s + 0.35 * coh_s + 0.25 * act_s), 2)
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

    # 5. oklab_realism (0..20)
    frame_stats = [oc.analyze_texture_image(fr) for fr in frames]
    mean_dL = float(np.mean([st["dL"] for st in frame_stats]))
    mean_dh = float(np.mean([st["abs_dh_deg"] for st in frame_stats]))
    mean_grain = float(np.mean([st["micro_grain_std"] for st in frame_stats]))
    max_spec_cluster = max(int(st["max_specular_cluster_px"]) for st in frame_stats)
    mean_spec_ratio = float(np.mean([st["specular_ratio"] for st in frame_stats]))

    dl_s = _clamp((mean_dL - 0.12) / 0.36, 0.0, 1.0)
    dh_s = _clamp(mean_dh / 18.0, 0.0, 1.0)
    grain_s = 1.0 if (0.035 <= mean_grain <= 0.16) else _clamp(1.0 - abs(mean_grain - 0.08) / 0.12, 0.2, 1.0)
    spec_limit = 20 if max(fw, fh) <= 16 else 48
    spec_s = 1.0 if (max_spec_cluster <= spec_limit and mean_spec_ratio <= 0.28) else 0.45
    s_oklab = round(20.0 * (0.35 * dl_s + 0.25 * dh_s + 0.25 * grain_s + 0.15 * spec_s), 2)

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

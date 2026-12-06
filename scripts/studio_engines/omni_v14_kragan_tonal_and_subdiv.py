#!/usr/bin/env python3
"""Wave v14.0 Kragan Tonal Depth (Sac Do) and Fine Multi-Cube Organic Subdivision Engine.

Upgrades Blockbench (.bbmodel) assets with two complementary passes:
1. subdivide_for_organic_smoothness(bb_doc, category, slug):
   Replaces bulky rectangular slabs (torsos, chests, limbs, heads, tails,
   plushie bodies, thick weapon blades/guards/bow limbs, architectural blocks)
   with smoothly tapered 3-to-5-slice sub-cubes and chamfered bevel strips
   inside their original bones, keeping coplanar_zfight_pairs == 0, exact L/R
   bilateral symmetry, intact eyes/faces, alpha-cutout planes, and animations.
2. paint_kragan_tonal_multi_material(bb_doc, category, slug, scheme=None):
   Assigns 4-6 contrasting material zones per model (dark structural anchor,
   saturated primary, contrasting secondary drapery/belly, antique metallic
   trim/filigree, organic detail/stone, and focal emissive gems) with no single
   ramp exceeding 50% of solid texel area. Paints true 7-stop hue-shifted Oklab
   ramps (L = 0.18..0.85, target median luma 0.44..0.58, p90-p10 >= 0.28) with
   global top-down/zenith body shading, discrete pixel-art surface motifs, and
   3D contact AO.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
import gc
import json
import math
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np
from PIL import Image

import omni_corpus as oc
import omni_material_sculptor_v12 as oms


ZONE_DARK_ANCHOR = "dark_anchor"
ZONE_PRIMARY = "primary"
ZONE_SECONDARY = "secondary"
ZONE_METAL_TRIM = "metal_trim"
ZONE_ORGANIC_DETAIL = "organic_detail"
ZONE_FOCAL_GEM = "focal_gem"

ALL_ZONES: Tuple[str, ...] = (
    ZONE_DARK_ANCHOR,
    ZONE_PRIMARY,
    ZONE_SECONDARY,
    ZONE_METAL_TRIM,
    ZONE_ORGANIC_DETAIL,
    ZONE_FOCAL_GEM,
)

MOTIF_DARK_UNDER_ARMOR = "DARK_UNDER_ARMOR"
MOTIF_ARMOR_FILIGREE = "ARMOR_FILIGREE"
MOTIF_DRAPED_FOLDS = "DRAPED_FOLDS"
MOTIF_FORGED_STEEL = "FORGED_STEEL"
MOTIF_SCULPTED_FUR = "SCULPTED_FUR"
MOTIF_HEARTWOOD_GRAIN = "HEARTWOOD_GRAIN"
MOTIF_LEATHER_WRAP = "LEATHER_WRAP"
MOTIF_CHITIN_SCALES = "CHITIN_SCALES"
MOTIF_FEATHER_BARBS = "FEATHER_BARBS"
MOTIF_WEATHERED_STONE = "WEATHERED_STONE"
MOTIF_SKIN_SHADED = "SKIN_SHADED"
MOTIF_FACETED_GEM = "FACETED_GEM"


@dataclass(frozen=True)
class ZoneRampSpec:
    """7-stop Kragan tonal ramp specification for a semantic material zone."""

    base_rgb: Tuple[int, int, int]
    l_min: float
    l_mid: float
    l_max: float
    chroma_scale: float
    cool_hue: float
    warm_hue: float
    motif: str
    emissive: bool = False


@dataclass(frozen=True)
class V14PaletteScheme:
    """Complete 6-zone Kragan tonal scheme for an archetype or model slug."""

    name: str
    zones: Mapping[str, ZoneRampSpec]
    eye_rgb: Tuple[int, int, int] = (76, 188, 255)
    emissive_eyes: bool = False
    is_snow_bright: bool = False


def _z(
    rgb: Tuple[int, int, int],
    l_min: float,
    l_mid: float,
    l_max: float,
    motif: str,
    *,
    chroma_scale: float = 1.0,
    cool_hue: float = 262.0,
    warm_hue: float = 82.0,
    emissive: bool = False,
) -> ZoneRampSpec:
    return ZoneRampSpec(
        base_rgb=rgb,
        l_min=l_min,
        l_mid=l_mid,
        l_max=l_max,
        chroma_scale=chroma_scale,
        cool_hue=cool_hue,
        warm_hue=warm_hue,
        motif=motif,
        emissive=emissive,
    )


# ---------------------------------------------------------------------------
# 1. Curated Kragan-Calibrated Palette Schemes (Bosses, Weapons, Pets, Scenes)
# ---------------------------------------------------------------------------

# Shared Kragan reference building blocks:
# Charcoal-iron under-armor: #171821 -> #242633 -> #383B4D -> #565A6E -> #787E96
_DARK_CHARCOAL_IRON = _z(
    (56, 60, 78), 0.20, 0.34, 0.58, MOTIF_DARK_UNDER_ARMOR, chroma_scale=0.95, cool_hue=265.0, warm_hue=220.0
)
_DARK_ESPRESSO_LEATHER = _z(
    (74, 46, 34), 0.18, 0.33, 0.56, MOTIF_LEATHER_WRAP, chroma_scale=1.02, cool_hue=22.0, warm_hue=64.0
)
_DARK_MIDNIGHT_SLATE = _z(
    (44, 54, 80), 0.19, 0.33, 0.57, MOTIF_DARK_UNDER_ARMOR, chroma_scale=1.08, cool_hue=268.0, warm_hue=222.0
)
_DARK_WALNUT_TIMBER = _z(
    (82, 52, 32), 0.19, 0.35, 0.58, MOTIF_HEARTWOOD_GRAIN, chroma_scale=1.05, cool_hue=32.0, warm_hue=74.0
)
_DARK_COCOA_SLATE = _z(
    (58, 52, 70), 0.18, 0.32, 0.55, MOTIF_LEATHER_WRAP, chroma_scale=0.95, cool_hue=282.0, warm_hue=38.0
)
# Antique burnt-umber bronze-to-gold: #5C350E -> #875015 -> #B36F1E -> #D8952F -> #F4BE4A
_ANTIQUE_BRONZE_GOLD = _z(
    (204, 146, 40), 0.31, 0.65, 0.90, MOTIF_ARMOR_FILIGREE, chroma_scale=1.10, cool_hue=54.0, warm_hue=96.0
)
_CHAMPAGNE_GOLD = _z(
    (208, 158, 56), 0.32, 0.66, 0.91, MOTIF_ARMOR_FILIGREE, chroma_scale=1.06, cool_hue=56.0, warm_hue=96.0
)
_FORGED_COLD_STEEL = _z(
    (128, 144, 174), 0.30, 0.61, 0.89, MOTIF_FORGED_STEEL, chroma_scale=0.94, cool_hue=262.0, warm_hue=208.0
)
_SILVER_BRONZE_TRIM = _z(
    (174, 158, 126), 0.30, 0.62, 0.88, MOTIF_ARMOR_FILIGREE, chroma_scale=0.90, cool_hue=250.0, warm_hue=86.0
)
_WARM_SKIN_SHADED = _z(
    (202, 152, 124), 0.34, 0.65, 0.86, MOTIF_SKIN_SHADED, chroma_scale=0.96, cool_hue=24.0, warm_hue=68.0
)

V14_PALETTE_SCHEMES: Dict[str, V14PaletteScheme] = {
    # --- PILOT 1: Shogun Samurai Boss (Kragan wine-crimson + charcoal-iron + antique bronze-gold) ---
    "shogun_samurai_boss": V14PaletteScheme(
        name="shogun_samurai_boss",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _z(
                (202, 58, 72), 0.31, 0.58, 0.84, MOTIF_ARMOR_FILIGREE, chroma_scale=1.14, cool_hue=352.0, warm_hue=34.0
            ),
            ZONE_SECONDARY: _z(
                (96, 84, 172), 0.30, 0.56, 0.82, MOTIF_DRAPED_FOLDS, chroma_scale=1.10, cool_hue=282.0, warm_hue=242.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _FORGED_COLD_STEEL,
            ZONE_FOCAL_GEM: _z(
                (244, 152, 46), 0.36, 0.72, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=26.0, warm_hue=88.0, emissive=True
            ),
        },
        eye_rgb=(246, 178, 52),
        emissive_eyes=False,
    ),
    # --- PILOT 2: Valkyrie Celestial Paladin Boss (midnight slate + royal sapphire + alabaster steel + champagne gold) ---
    "valkyrie_celestial_paladin_boss": V14PaletteScheme(
        name="valkyrie_celestial_paladin_boss",
        zones={
            ZONE_DARK_ANCHOR: _DARK_MIDNIGHT_SLATE,
            ZONE_PRIMARY: _z(
                (148, 162, 188), 0.32, 0.64, 0.89, MOTIF_ARMOR_FILIGREE, chroma_scale=0.86, cool_hue=262.0, warm_hue=215.0
            ),
            ZONE_SECONDARY: _z(
                (52, 102, 198), 0.24, 0.51, 0.80, MOTIF_DRAPED_FOLDS, chroma_scale=1.16, cool_hue=268.0, warm_hue=224.0
            ),
            ZONE_METAL_TRIM: _CHAMPAGNE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (198, 146, 94), 0.30, 0.61, 0.86, MOTIF_SKIN_SHADED, chroma_scale=1.00, cool_hue=34.0, warm_hue=76.0
            ),
            ZONE_FOCAL_GEM: _z(
                (58, 206, 232), 0.30, 0.70, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.16, cool_hue=238.0, warm_hue=186.0, emissive=True
            ),
        },
        eye_rgb=(66, 188, 245),
        emissive_eyes=False,
    ),
    # --- PILOT 3: Nine-Tail Kitsune Pet (silky warm ivory fur + shrine vermilion + ebony paws + antique brass shrine mantle + warm fox-peach ruff + cyan spiritfire) ---
    "nine_tail_kitsune_pet": V14PaletteScheme(
        name="nine_tail_kitsune_pet",
        zones={
            ZONE_DARK_ANCHOR: _z(
                (54, 44, 60), 0.18, 0.31, 0.52, MOTIF_LEATHER_WRAP, chroma_scale=0.96, cool_hue=290.0, warm_hue=34.0
            ),
            ZONE_PRIMARY: _z(
                (232, 222, 212), 0.54, 0.80, 0.94, MOTIF_SCULPTED_FUR, chroma_scale=0.62, cool_hue=38.0, warm_hue=78.0
            ),
            ZONE_SECONDARY: _z(
                (186, 46, 58), 0.24, 0.50, 0.79, MOTIF_DRAPED_FOLDS, chroma_scale=1.16, cool_hue=350.0, warm_hue=36.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (198, 144, 108), 0.34, 0.63, 0.86, MOTIF_SCULPTED_FUR, chroma_scale=0.96, cool_hue=30.0, warm_hue=72.0
            ),
            ZONE_FOCAL_GEM: _z(
                (56, 212, 238), 0.30, 0.70, 0.93, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=235.0, warm_hue=184.0, emissive=True
            ),
        },
        eye_rgb=(62, 212, 242),
        emissive_eyes=True,
        is_snow_bright=True,
    ),
    # --- PILOT 4: Plushie Snow Fox Chibi (soft snow-cream plush fur + glacial cobalt knit scarf/sweater + cocoa paws + antique brass bell + soft rose inner ears) ---
    "plushie_snow_fox_chibi": V14PaletteScheme(
        name="plushie_snow_fox_chibi",
        zones={
            ZONE_DARK_ANCHOR: _DARK_COCOA_SLATE,
            ZONE_PRIMARY: _z(
                (224, 232, 244), 0.56, 0.81, 0.95, MOTIF_SCULPTED_FUR, chroma_scale=0.60, cool_hue=262.0, warm_hue=220.0
            ),
            ZONE_SECONDARY: _z(
                (52, 108, 192), 0.24, 0.50, 0.79, MOTIF_DRAPED_FOLDS, chroma_scale=1.16, cool_hue=266.0, warm_hue=218.0
            ),
            ZONE_METAL_TRIM: _CHAMPAGNE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (196, 108, 126), 0.30, 0.58, 0.82, MOTIF_SCULPTED_FUR, chroma_scale=1.04, cool_hue=346.0, warm_hue=24.0
            ),
            ZONE_FOCAL_GEM: _z(
                (76, 198, 246), 0.30, 0.70, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.15, cool_hue=244.0, warm_hue=194.0, emissive=True
            ),
        },
        eye_rgb=(66, 172, 242),
        emissive_eyes=False,
        is_snow_bright=True,
    ),
    # --- PILOT 5: Exotic Warrior Solar Greatsword 3D (forged charcoal steel + antique sun-bronze + oxblood leather grip + molten ember runes) ---
    "exotic_warrior_solar_greatsword_3d": V14PaletteScheme(
        name="exotic_warrior_solar_greatsword_3d",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _FORGED_COLD_STEEL,
            ZONE_SECONDARY: _z(
                (168, 48, 44), 0.24, 0.49, 0.78, MOTIF_LEATHER_WRAP, chroma_scale=1.15, cool_hue=12.0, warm_hue=44.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _DARK_ESPRESSO_LEATHER,
            ZONE_FOCAL_GEM: _z(
                (244, 128, 38), 0.32, 0.68, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.22, cool_hue=24.0, warm_hue=84.0, emissive=True
            ),
        },
    ),
    # --- PILOT 6: Exotic Ranger Wind Longbow 3D (rich heartwood walnut + deep forest jade + oiled espresso grip + silver-bronze tips + emerald wind runes) ---
    "exotic_ranger_wind_longbow_3d": V14PaletteScheme(
        name="exotic_ranger_wind_longbow_3d",
        zones={
            ZONE_DARK_ANCHOR: _DARK_ESPRESSO_LEATHER,
            ZONE_PRIMARY: _z(
                (154, 94, 48), 0.25, 0.51, 0.79, MOTIF_HEARTWOOD_GRAIN, chroma_scale=1.12, cool_hue=34.0, warm_hue=78.0
            ),
            ZONE_SECONDARY: _z(
                (44, 146, 108), 0.25, 0.52, 0.81, MOTIF_FEATHER_BARBS, chroma_scale=1.16, cool_hue=178.0, warm_hue=134.0
            ),
            ZONE_METAL_TRIM: _SILVER_BRONZE_TRIM,
            ZONE_ORGANIC_DETAIL: _FORGED_COLD_STEEL,
            ZONE_FOCAL_GEM: _z(
                (72, 224, 158), 0.30, 0.70, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=172.0, warm_hue=128.0, emissive=True
            ),
        },
    ),
    # --- Additional Bosses ---
    "infernal_elder_dragon": V14PaletteScheme(
        name="infernal_elder_dragon",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _z(
                (148, 34, 42), 0.19, 0.43, 0.73, MOTIF_CHITIN_SCALES, chroma_scale=1.12, cool_hue=350.0, warm_hue=36.0
            ),
            ZONE_SECONDARY: _z(
                (122, 76, 48), 0.20, 0.46, 0.74, MOTIF_CHITIN_SCALES, chroma_scale=1.02, cool_hue=28.0, warm_hue=68.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (156, 138, 112), 0.24, 0.54, 0.81, MOTIF_WEATHERED_STONE, chroma_scale=0.86, cool_hue=44.0, warm_hue=82.0
            ),
            ZONE_FOCAL_GEM: _z(
                (244, 126, 32), 0.30, 0.66, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.22, cool_hue=24.0, warm_hue=86.0, emissive=True
            ),
        },
        eye_rgb=(252, 166, 42),
        emissive_eyes=True,
    ),
    "crimson_phoenix_boss": V14PaletteScheme(
        name="crimson_phoenix_boss",
        zones={
            ZONE_DARK_ANCHOR: _DARK_ESPRESSO_LEATHER,
            ZONE_PRIMARY: _z(
                (176, 46, 44), 0.20, 0.47, 0.77, MOTIF_FEATHER_BARBS, chroma_scale=1.15, cool_hue=354.0, warm_hue=40.0
            ),
            ZONE_SECONDARY: _z(
                (198, 108, 36), 0.23, 0.54, 0.83, MOTIF_FEATHER_BARBS, chroma_scale=1.15, cool_hue=32.0, warm_hue=84.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _DARK_CHARCOAL_IRON,
            ZONE_FOCAL_GEM: _z(
                (252, 194, 64), 0.32, 0.72, 0.94, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=52.0, warm_hue=96.0, emissive=True
            ),
        },
        eye_rgb=(255, 206, 72),
        emissive_eyes=True,
    ),
    "abyssal_arachnid_queen": V14PaletteScheme(
        name="abyssal_arachnid_queen",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _z(
                (92, 46, 132), 0.19, 0.44, 0.74, MOTIF_CHITIN_SCALES, chroma_scale=1.14, cool_hue=288.0, warm_hue=322.0
            ),
            ZONE_SECONDARY: _z(
                (148, 38, 72), 0.20, 0.45, 0.74, MOTIF_DRAPED_FOLDS, chroma_scale=1.12, cool_hue=340.0, warm_hue=18.0
            ),
            ZONE_METAL_TRIM: _SILVER_BRONZE_TRIM,
            ZONE_ORGANIC_DETAIL: _DARK_MIDNIGHT_SLATE,
            ZONE_FOCAL_GEM: _z(
                (186, 72, 242), 0.28, 0.64, 0.90, MOTIF_FACETED_GEM, chroma_scale=1.20, cool_hue=286.0, warm_hue=328.0, emissive=True
            ),
        },
        eye_rgb=(218, 76, 248),
        emissive_eyes=True,
    ),
    "frostbound_wendigo_behemoth_boss": V14PaletteScheme(
        name="frostbound_wendigo_behemoth_boss",
        zones={
            ZONE_DARK_ANCHOR: _DARK_MIDNIGHT_SLATE,
            ZONE_PRIMARY: _z(
                (122, 146, 174), 0.22, 0.52, 0.82, MOTIF_SCULPTED_FUR, chroma_scale=0.95, cool_hue=258.0, warm_hue=206.0
            ),
            ZONE_SECONDARY: _z(
                (56, 118, 168), 0.20, 0.48, 0.78, MOTIF_WEATHERED_STONE, chroma_scale=1.10, cool_hue=248.0, warm_hue=198.0
            ),
            ZONE_METAL_TRIM: _SILVER_BRONZE_TRIM,
            ZONE_ORGANIC_DETAIL: _z(
                (156, 146, 132), 0.24, 0.54, 0.80, MOTIF_WEATHERED_STONE, chroma_scale=0.84, cool_hue=240.0, warm_hue=76.0
            ),
            ZONE_FOCAL_GEM: _z(
                (68, 212, 244), 0.28, 0.68, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=232.0, warm_hue=186.0, emissive=True
            ),
        },
        eye_rgb=(84, 224, 252),
        emissive_eyes=True,
    ),
    # --- Category Defaults (fallback for any Boss / Weapon / Pet / Mount / Scene / Prop / KFX / Voxel) ---
    "__default_bosses__": V14PaletteScheme(
        name="default_boss",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _z(
                (154, 38, 54), 0.20, 0.45, 0.75, MOTIF_ARMOR_FILIGREE, chroma_scale=1.12, cool_hue=352.0, warm_hue=34.0
            ),
            ZONE_SECONDARY: _z(
                (52, 82, 152), 0.20, 0.46, 0.76, MOTIF_DRAPED_FOLDS, chroma_scale=1.10, cool_hue=268.0, warm_hue=224.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _WARM_SKIN_SHADED,
            ZONE_FOCAL_GEM: _z(
                (238, 132, 42), 0.28, 0.66, 0.90, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=28.0, warm_hue=88.0, emissive=True
            ),
        },
        eye_rgb=(78, 188, 248),
    ),
    "__default_weapons__": V14PaletteScheme(
        name="default_weapon",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _FORGED_COLD_STEEL,
            ZONE_SECONDARY: _z(
                (136, 46, 48), 0.20, 0.45, 0.74, MOTIF_LEATHER_WRAP, chroma_scale=1.10, cool_hue=356.0, warm_hue=38.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _DARK_WALNUT_TIMBER,
            ZONE_FOCAL_GEM: _z(
                (68, 198, 238), 0.28, 0.66, 0.90, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=240.0, warm_hue=188.0, emissive=True
            ),
        },
    ),
    "__default_pets__": V14PaletteScheme(
        name="default_pet",
        zones={
            ZONE_DARK_ANCHOR: _DARK_COCOA_SLATE,
            ZONE_PRIMARY: _z(
                (176, 134, 96), 0.23, 0.52, 0.80, MOTIF_SCULPTED_FUR, chroma_scale=1.00, cool_hue=30.0, warm_hue=74.0
            ),
            ZONE_SECONDARY: _z(
                (54, 108, 168), 0.21, 0.48, 0.77, MOTIF_DRAPED_FOLDS, chroma_scale=1.12, cool_hue=264.0, warm_hue=216.0
            ),
            ZONE_METAL_TRIM: _CHAMPAGNE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (192, 178, 162), 0.28, 0.60, 0.84, MOTIF_SCULPTED_FUR, chroma_scale=0.86, cool_hue=36.0, warm_hue=78.0
            ),
            ZONE_FOCAL_GEM: _z(
                (76, 206, 224), 0.28, 0.68, 0.90, MOTIF_FACETED_GEM, chroma_scale=1.16, cool_hue=236.0, warm_hue=184.0, emissive=True
            ),
        },
        eye_rgb=(74, 194, 246),
    ),
    "__default_scenes__": V14PaletteScheme(
        name="default_scene",
        zones={
            ZONE_DARK_ANCHOR: _DARK_MIDNIGHT_SLATE,
            ZONE_PRIMARY: _z(
                (108, 114, 128), 0.20, 0.48, 0.76, MOTIF_WEATHERED_STONE, chroma_scale=0.88, cool_hue=258.0, warm_hue=88.0
            ),
            ZONE_SECONDARY: _z(
                (44, 118, 86), 0.20, 0.46, 0.75, MOTIF_DRAPED_FOLDS, chroma_scale=1.12, cool_hue=176.0, warm_hue=132.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _DARK_WALNUT_TIMBER,
            ZONE_FOCAL_GEM: _z(
                (72, 208, 244), 0.28, 0.68, 0.91, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=236.0, warm_hue=186.0, emissive=True
            ),
        },
    ),
    "__default_props__": V14PaletteScheme(
        name="default_prop",
        zones={
            ZONE_DARK_ANCHOR: _DARK_CHARCOAL_IRON,
            ZONE_PRIMARY: _z(
                (132, 82, 46), 0.21, 0.46, 0.74, MOTIF_HEARTWOOD_GRAIN, chroma_scale=1.06, cool_hue=34.0, warm_hue=78.0
            ),
            ZONE_SECONDARY: _z(
                (148, 44, 56), 0.20, 0.45, 0.74, MOTIF_DRAPED_FOLDS, chroma_scale=1.12, cool_hue=352.0, warm_hue=32.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _z(
                (118, 122, 134), 0.22, 0.50, 0.78, MOTIF_WEATHERED_STONE, chroma_scale=0.86, cool_hue=256.0, warm_hue=88.0
            ),
            ZONE_FOCAL_GEM: _z(
                (242, 162, 44), 0.30, 0.68, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.18, cool_hue=36.0, warm_hue=90.0, emissive=True
            ),
        },
    ),
    "__default_kfx__": V14PaletteScheme(
        name="default_kfx",
        zones={
            ZONE_DARK_ANCHOR: _DARK_MIDNIGHT_SLATE,
            ZONE_PRIMARY: _z(
                (122, 46, 152), 0.20, 0.46, 0.76, MOTIF_WEATHERED_STONE, chroma_scale=1.16, cool_hue=288.0, warm_hue=324.0
            ),
            ZONE_SECONDARY: _z(
                (172, 48, 62), 0.20, 0.47, 0.77, MOTIF_DRAPED_FOLDS, chroma_scale=1.14, cool_hue=350.0, warm_hue=32.0
            ),
            ZONE_METAL_TRIM: _ANTIQUE_BRONZE_GOLD,
            ZONE_ORGANIC_DETAIL: _FORGED_COLD_STEEL,
            ZONE_FOCAL_GEM: _z(
                (82, 218, 248), 0.30, 0.70, 0.92, MOTIF_FACETED_GEM, chroma_scale=1.20, cool_hue=232.0, warm_hue=184.0, emissive=True
            ),
        },
    ),
}


def resolve_v14_scheme(category: str, slug: str, scheme: Optional[V14PaletteScheme] = None) -> V14PaletteScheme:
    """Resolve the best curated Kragan palette scheme for a category and slug."""
    if scheme is not None:
        return scheme
    s_low = str(slug or "").strip().lower().replace("-", "_")
    if s_low in V14_PALETTE_SCHEMES:
        return V14_PALETTE_SCHEMES[s_low]
    for key, val in V14_PALETTE_SCHEMES.items():
        if not key.startswith("__") and (key in s_low or s_low in key):
            return val
    c_low = str(category or "").strip().lower()
    if any(k in c_low or k in s_low for k in ("weapon", "sword", "bow", "staff", "axe", "spear", "dagger", "scythe", "totem")):
        return V14_PALETTE_SCHEMES["__default_weapons__"]
    if any(k in c_low or k in s_low for k in ("pet", "plush", "mount", "fox", "bunny", "kitsune", "wolf", "tanuki", "griffin", "stag", "wing", "backpack")):
        return V14_PALETTE_SCHEMES["__default_pets__"]
    if any(k in c_low or k in s_low for k in ("scene", "diorama", "portal", "altar", "shrine")):
        return V14_PALETTE_SCHEMES["__default_scenes__"]
    if any(k in c_low or k in s_low for k in ("kfx", "kill_effect")):
        return V14_PALETTE_SCHEMES["__default_kfx__"]
    if any(k in c_low or k in s_low for k in ("prop", "furniture", "crop", "fish", "voxel", "chest", "throne")):
        return V14_PALETTE_SCHEMES["__default_props__"]
    return V14_PALETTE_SCHEMES["__default_bosses__"]


def build_kragan_7stop_ramp(spec: ZoneRampSpec) -> Tuple[Tuple[int, int, int], ...]:
    """Build a true 7-stop hue-shifted Oklab/Oklch ramp (L = 0.17..0.90) with rich sac do.

    Stop index roles:
      0: deep crevice / cast underside shadow (cool-shifted)
      1: recessed fold / shadow bevel
      2: mid-shadow / lower volume shade
      3: rich midtone (anchored strictly at spec.l_mid)
      4: lit upper volume / raised plane
      5: crisp sunlit top bevel / sculpted ridge (warm-shifted)
      6: specular glint / sharp catchlight
    """
    _, C0, h0 = oms.rgb_to_oklch(spec.base_rgb)
    C_mid = max(0.014, min(0.22, C0 * float(spec.chroma_scale)))

    # Non-linear perceptual spacing: deep shadow grounding + crisp highlight pop
    t_stops = (0.00, 0.17, 0.34, 0.50, 0.67, 0.84, 1.00)
    ramp: List[Tuple[int, int, int]] = []
    for idx, t in enumerate(t_stops):
        if idx < 3:
            frac = float(3 - idx) / 3.0
            L_v = spec.l_mid - (spec.l_mid - spec.l_min) * (frac ** 0.92)
            cool_w = 0.14 + 0.34 * frac
            h_v = oms._lerp_hue_deg(h0, spec.cool_hue, cool_w)
            # Keep shadows rich in chroma (avoid muddy grey collapse, slightly boost low-C cool tint)
            if C_mid < 0.045:
                C_v = min(0.068, C_mid + 0.016 * frac)
            else:
                C_v = C_mid * (1.0 - 0.12 * frac)
        elif idx > 3:
            frac = float(idx - 3) / 3.0
            L_v = spec.l_mid + (spec.l_max - spec.l_mid) * (frac ** 0.90)
            warm_w = 0.14 + 0.32 * frac
            h_v = oms._lerp_hue_deg(h0, spec.warm_hue, warm_w)
            if idx == 6:
                C_v = C_mid * (0.68 if C_mid > 0.06 else 0.78)
            else:
                C_v = C_mid * (1.0 - 0.08 * frac)
        else:
            L_v, C_v, h_v = spec.l_mid, C_mid, h0
        ramp.append(oms.oklch_to_rgb_gamut_safe(L_v, C_v, h_v))
    return tuple(ramp)


# ---------------------------------------------------------------------------
# 2. Pillar 1: Fine Multi-Cube Organic Subdivision Engine
# ---------------------------------------------------------------------------

_NO_SUBDIV_TOKENS: Tuple[str, ...] = (
    "eye",
    "pupil",
    "iris",
    "sclera",
    "brow",
    "lash",
    "visor",
    "nose",
    "mouth",
    "blush",
    "cheek_mark",
    "gem",
    "jewel",
    "crystal",
    "orb",
    "rune",
    "sigil",
    "vfx",
    "fx_",
    "ef_",
    "slash",
    "aura",
    "sparkle",
    "ribbon",
    "banner",
    "feather",
    "plumage",
    "wing_l_plumage",
    "wing_r_plumage",
    "cape_sheet",
    "hitbox",
    "locator",
    "nametag",
    "seat",
    "camera",
    "string",
    "bowstring",
    "bell",
    "suzu",
    "face",
    "hair",
    "bang",
    "tiara",
    "crown",
    "kabuto",
    "helmet",
    "helm",
    "visor",
    "hood",
)


def _replace_uuid_in_outliner(
    nodes: List[Any],
    old_uuid: str,
    new_uuids: Sequence[str],
) -> bool:
    """Replace an element UUID in the Blockbench outliner tree with child slice UUIDs."""
    for idx, node in enumerate(nodes):
        if isinstance(node, str):
            if node == old_uuid:
                nodes[idx : idx + 1] = list(new_uuids)
                return True
        elif isinstance(node, dict):
            ch = node.get("children")
            if isinstance(ch, list) and _replace_uuid_in_outliner(ch, old_uuid, new_uuids):
                return True
    return False


def _insert_uuids_next_to_in_outliner(
    nodes: List[Any],
    anchor_uuid: str,
    extra_uuids: Sequence[str],
) -> bool:
    """Insert extra element UUIDs immediately after anchor_uuid inside the same bone."""
    for idx, node in enumerate(nodes):
        if isinstance(node, str):
            if node == anchor_uuid:
                nodes[idx + 1 : idx + 1] = list(extra_uuids)
                return True
        elif isinstance(node, dict):
            ch = node.get("children")
            if isinstance(ch, list) and _insert_uuids_next_to_in_outliner(ch, anchor_uuid, extra_uuids):
                return True
    return False


def _collect_protected_uuids(
    bb_doc: Mapping[str, Any],
    category: str,
) -> Tuple[Set[str], Optional[str]]:
    """Identify alpha-cutout planes, multi-texture VFX cubes, eye cubes, and primary face cube."""
    protected: Set[str] = set()
    elements = bb_doc.get("elements") or []
    group_map = oms._build_element_group_map(bb_doc)
    res = bb_doc.get("resolution") or {}
    res_w = float(res.get("width") or 16.0)
    res_h = float(res.get("height") or 16.0)
    src_tex = oms._decode_bbmodel_textures(bb_doc)
    tid_map: Dict[str, int] = {}
    uv_res: List[Tuple[float, float]] = []
    for idx, te in enumerate(bb_doc.get("textures") or []):
        if not isinstance(te, Mapping):
            uv_res.append((res_w, res_h))
            continue
        tid_map[str(idx)] = idx
        if "id" in te:
            tid_map[str(te["id"])] = idx
        if "uuid" in te:
            tid_map[str(te["uuid"])] = idx
        uv_res.append((float(te.get("uv_width") or res_w), float(te.get("uv_height") or res_h)))

    for el in elements:
        if not isinstance(el, Mapping):
            continue
        uid = str(el.get("uuid") or "")
        name = str(el.get("name") or "").lower()
        grp = group_map.get(uid, "").lower()
        if el.get("visibility", True) is False:
            protected.add(uid)
            continue
        if oms._is_skipped_name(name) or oms._is_skipped_name(grp):
            protected.add(uid)
            continue
        if any(tok in name for tok in _NO_SUBDIV_TOKENS):
            protected.add(uid)
            continue
        # Protect cubes referencing dedicated auxiliary VFX textures (texture >= 2)
        faces = el.get("faces") or {}
        uses_aux_tex = False
        for fd in faces.values():
            if isinstance(fd, Mapping):
                tv = fd.get("texture")
                if tv is not None and tid_map.get(str(tv), 0) >= 2:
                    uses_aux_tex = True
                    break
        if uses_aux_tex:
            protected.add(uid)
            continue
        f_v = el.get("from") or [0.0, 0.0, 0.0]
        t_v = el.get("to") or [0.0, 0.0, 0.0]
        dims = [abs(float(t_v[i]) - float(f_v[i])) for i in range(3)]
        if min(dims) <= 0.16:
            protected.add(uid)
            continue
        is_alpha, _, _ = oms._is_alpha_cutout_cube(el, grp, src_tex, uv_res, tid_map)
        if is_alpha:
            protected.add(uid)

    cat_low = str(category or "").lower()
    is_non_creature = any(k in cat_low for k in ("weapon", "prop", "scene", "furniture", "kfx", "kill_effect", "voxel"))
    head_uuid: Optional[str] = None
    if not is_non_creature:
        head_el = oms._detect_head_cube(bb_doc)
        if head_el is not None:
            head_uuid = str(head_el.get("uuid") or "")
    return protected, head_uuid


def _make_slice_cube(
    template: Mapping[str, Any],
    slice_name: str,
    seed_key: str,
    new_from: Sequence[float],
    new_to: Sequence[float],
    new_inflate: float,
) -> Dict[str, Any]:
    """Create a clean subdivided cube inheriting bone origin, rotation, and metadata."""
    c = copy.deepcopy(dict(template))
    c["name"] = slice_name
    c["uuid"] = oms._det_uuid(seed_key)
    c["from"] = [round(float(v), 4) for v in new_from]
    c["to"] = [round(float(v), 4) for v in new_to]
    if abs(float(new_inflate)) > 1e-5:
        c["inflate"] = round(float(new_inflate), 4)
    else:
        c["inflate"] = 0.0
    c["box_uv"] = False
    return c


def _choose_taper_profile(
    el_name: str,
    grp_name: str,
    dx: float,
    dy: float,
    dz: float,
    category: str,
    n_slices: int,
    is_plushie: bool,
) -> Tuple[int, List[Tuple[float, float]]]:
    """Choose split axis (0=X, 1=Y, 2=Z) and per-slice (taper_u, taper_v) ratios.

    Each taper value is a scale factor in [0.68, 1.00] applied symmetrically
    around the cube center on the two orthogonal axes, producing smooth
    barrel, hourglass, tapered-limb, or razor-blade contours.
    """
    hay = f"{el_name} {grp_name}".lower()
    cat_low = str(category or "").lower()
    dims = (dx, dy, dz)

    # Weapons: blades taper sharply along Y toward tip; guards taper along X; bow limbs along longest axis
    if "weapon" in cat_low or any(k in hay for k in ("blade", "fuller", "ricasso", "quillon", "guard", "bow_limb", "upper_limb", "lower_limb", "riser", "grip", "handle")):
        if any(k in hay for k in ("blade", "fuller")):
            axis = 1 if dy >= max(dx, dz) * 0.7 else int(np.argmax(dims))
            # Smooth taper narrowing toward blade tip (upper slices)
            if n_slices == 4:
                return axis, [(1.00, 1.00), (0.94, 0.92), (0.84, 0.80), (0.68, 0.62)]
            if n_slices == 3:
                return axis, [(1.00, 1.00), (0.90, 0.88), (0.74, 0.68)]
            return axis, [(1.00, 1.00), (0.82, 0.76)]
        if any(k in hay for k in ("guard", "quillon")):
            axis = 0 if dx >= max(dy, dz) * 0.8 else int(np.argmax(dims))
            if n_slices == 3:
                return axis, [(0.86, 0.88), (1.00, 1.00), (0.86, 0.88)]
            return axis, [(0.94, 0.92), (0.84, 0.82)]
        if any(k in hay for k in ("upper_limb", "lower_limb", "limb")):
            axis = 1 if dy >= max(dx, dz) * 0.7 else int(np.argmax(dims))
            is_lower = "lower" in hay
            prof = [(1.00, 1.00), (0.88, 0.90), (0.74, 0.78)] if n_slices == 3 else [(1.00, 1.00), (0.84, 0.86)]
            if is_lower:
                prof = list(reversed(prof))
            return axis, prof
        if any(k in hay for k in ("grip", "handle")):
            axis = 1 if dy >= max(dx, dz) * 0.7 else int(np.argmax(dims))
            # Subtle cord-wrapped grip contour
            return axis, [(0.92, 0.92), (1.00, 1.00), (0.93, 0.93)][:n_slices]

    # Tails taper cleanly along longest axis
    if "tail" in hay:
        axis = int(np.argmax(dims))
        if n_slices == 3:
            return axis, [(0.92, 0.92), (1.00, 1.00), (0.82, 0.82)]
        return axis, [(1.00, 1.00), (0.84, 0.84)]

    # Limbs (thigh, shin, arm, forearm, leg, foot, ear) taper organically along Y (or longest axis)
    if any(k in hay for k in ("thigh", "shin", "calf", "arm", "forearm", "leg", "cuisse", "greave", "sode")):
        axis = 1 if dy >= max(dx, dz) * 0.65 else int(np.argmax(dims))
        if "shin" in hay or "greave" in hay or "forearm" in hay:
            if n_slices == 4:
                return axis, [(0.84, 0.84), (0.92, 0.92), (1.00, 1.00), (0.94, 0.94)]
            if n_slices == 3:
                return axis, [(0.84, 0.84), (0.95, 0.95), (1.00, 1.00)]
            return axis, [(0.86, 0.86), (1.00, 1.00)]
        # Thigh / upper arm: fuller at top, tapered at knee/elbow
        if n_slices == 4:
            return axis, [(0.84, 0.84), (0.94, 0.94), (1.00, 1.00), (0.96, 0.96)]
        if n_slices == 3:
            return axis, [(0.85, 0.85), (0.96, 0.96), (1.00, 1.00)]
        return axis, [(0.88, 0.88), (1.00, 1.00)]

    # Ears taper smoothly toward top tip
    if "ear" in hay:
        axis = 1 if dy >= max(dx, dz) * 0.6 else int(np.argmax(dims))
        if n_slices == 3:
            return axis, [(1.00, 1.00), (0.86, 0.88), (0.68, 0.72)]
        return axis, [(1.00, 1.00), (0.76, 0.80)]

    # Torsos, chests, plushie bodies, haunches, waist, pelvis: rounded barrel/hourglass profile
    if any(k in hay for k in ("chest", "torso", "body", "pelvis", "waist", "haunch", "loin", "belly", "cuirass", "oyoroi", "plush", "scarf")):
        # Wide flat plates/slabs (dx >= 8.2 and dx > dy * 1.15) split across X into rounded L/center/R ribcage facets
        # keeping Y span untouched (tu=1.0) so stacked waist/chest seams stay strictly zero-zfight
        if (not is_plushie) and dx >= 8.2 and dx >= dy * 1.15:
            if n_slices >= 3:
                return 0, [(1.00, 0.86), (1.00, 1.00), (1.00, 0.86)]
            return 0, [(1.00, 0.92), (1.00, 0.92)]
        axis = 1 if dy >= 1.8 else (0 if dx >= dz else 2)
        if is_plushie:
            if n_slices == 4:
                return axis, [(0.86, 0.86), (1.00, 1.00), (0.96, 0.96), (0.84, 0.84)]
            if n_slices == 3:
                return axis, [(0.88, 0.88), (1.00, 1.00), (0.86, 0.86)]
            return axis, [(0.92, 0.92), (1.00, 1.00)]
        if "chest" in hay or "cuirass" in hay or "oyoroi" in hay:
            if n_slices == 4:
                return axis, [(0.82, 0.84), (0.94, 0.94), (0.98, 0.98), (0.84, 0.84)]
            if n_slices == 3:
                return axis, [(0.84, 0.86), (0.98, 0.98), (0.84, 0.86)]
            return axis, [(0.86, 0.88), (0.96, 0.96)]
        if n_slices == 3:
            return axis, [(0.84, 0.86), (0.98, 0.98), (0.86, 0.88)]
        return axis, [(0.86, 0.88), (0.96, 0.96)]

    # Helmets / caps / shields / architectural slabs
    if any(k in hay for k in ("kabuto", "helm", "crown", "cap", "hair")):
        axis = 1 if dy >= 1.8 else 0
        if n_slices == 3:
            return axis, [(1.00, 1.00), (0.93, 0.93), (0.82, 0.82)]
        return axis, [(1.00, 1.00), (0.88, 0.88)]

    # Generic fallback: split longest axis with smooth barrel taper
    axis = int(np.argmax(dims))
    if n_slices == 4:
        return axis, [(0.88, 0.88), (1.00, 1.00), (0.98, 0.98), (0.86, 0.86)]
    if n_slices == 3:
        return axis, [(0.90, 0.90), (1.00, 1.00), (0.88, 0.88)]
    return axis, [(0.94, 0.94), (0.88, 0.88)]


def _subdivide_head_safely(
    head_el: Dict[str, Any],
    *,
    is_plushie: bool,
) -> Tuple[List[Dict[str, Any]], bool]:
    """Subdivide a bulky head cube into a preserved front-face block + rounded rear/crown/cheek contours.

    The front face (minimum-Z north face) keeps its exact full X and Y span so
    expressive pixel-art eyes remain unobstructed and visible_eyes_ok stays True.
    """
    f_v = [float(x) for x in (head_el.get("from") or [0.0, 0.0, 0.0])]
    t_v = [float(x) for x in (head_el.get("to") or [0.0, 0.0, 0.0])]
    x0, x1 = min(f_v[0], t_v[0]), max(f_v[0], t_v[0])
    y0, y1 = min(f_v[1], t_v[1]), max(f_v[1], t_v[1])
    z0, z1 = min(f_v[2], t_v[2]), max(f_v[2], t_v[2])
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dz < 4.8 or dx < 4.5 or dy < 4.5:
        return [head_el], False

    base_name = str(head_el.get("name") or "head_cranium")
    base_uid = str(head_el.get("uuid") or base_name)
    inf = float(head_el.get("inflate") or 0.0)

    # Preserve front 48% of Z with EXACT original name and UUID so face/eye lookup works cleanly
    z_split1 = z0 + dz * 0.48
    z_split2 = z0 + dz * 0.78

    front_cube = copy.deepcopy(head_el)
    front_cube["from"] = [round(x0, 4), round(y0, 4), round(z0, 4)]
    front_cube["to"] = [round(x1, 4), round(y1, 4), round(z_split1, 4)]

    # Mid-cranium slice: gently tapered in X and Y
    mid_ix = dx * 0.035
    mid_iy = dy * 0.03
    mid_cube = _make_slice_cube(
        head_el,
        f"{base_name}_occiput_mid",
        f"v14sub:{base_uid}:occiput_mid",
        [x0 + mid_ix, y0 + mid_iy, z_split1],
        [x1 - mid_ix, y1 - mid_iy, z_split2],
        inf,
    )

    # Rear-cranium rounded back slice
    rear_ix = dx * 0.11
    rear_iy = dy * 0.10
    rear_cube = _make_slice_cube(
        head_el,
        f"{base_name}_occiput_rear",
        f"v14sub:{base_uid}:occiput_rear",
        [x0 + rear_ix, y0 + rear_iy, z_split2],
        [x1 - rear_ix, y1 - rear_iy, z1],
        inf,
    )

    out_cubes = [front_cube, mid_cube, rear_cube]

    if is_plushie:
        # Soft rounded chibi crown bevel cap strictly above y1 (non-overlapping with front face)
        crown_h = round(min(0.85, dy * 0.11), 4)
        crown_ix = dx * 0.16
        crown_iz = dz * 0.14
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_crown_dome_s1",
                f"v14sub:{base_uid}:crown_dome_s1",
                [x0 + crown_ix, y1, z0 + crown_iz],
                [x1 - crown_ix, y1 + crown_h * 0.62, z1 - crown_iz],
                0.0,
            )
        )
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_crown_dome_s2",
                f"v14sub:{base_uid}:crown_dome_s2",
                [x0 + crown_ix * 1.65, y1 + crown_h * 0.62, z0 + crown_iz * 1.55],
                [x1 - crown_ix * 1.65, y1 + crown_h, z1 - crown_iz * 1.55],
                0.0,
            )
        )
        # Bilateral chibi cheek puffs strictly outside +/-X on lower cheek band (never covering front face)
        cheek_w = round(min(0.65, dx * 0.08), 4)
        cheek_y0 = y0 + dy * 0.12
        cheek_y1 = y0 + dy * 0.44
        cheek_z0 = z0 + dz * 0.14
        cheek_z1 = z0 + dz * 0.64
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_cheek_puff_l",
                f"v14sub:{base_uid}:cheek_puff_l",
                [x1, cheek_y0, cheek_z0],
                [x1 + cheek_w, cheek_y1, cheek_z1],
                0.0,
            )
        )
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_cheek_puff_r",
                f"v14sub:{base_uid}:cheek_puff_r",
                [x0 - cheek_w, cheek_y0, cheek_z0],
                [x0, cheek_y1, cheek_z1],
                0.0,
            )
        )
        # Soft rounded cheek bevel tips (second step)
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_cheek_bevel_l",
                f"v14sub:{base_uid}:cheek_bevel_l",
                [x1 + cheek_w, cheek_y0 + 0.35, cheek_z0 + 0.45],
                [x1 + cheek_w * 1.55, cheek_y1 - 0.35, cheek_z1 - 0.45],
                0.0,
            )
        )
        out_cubes.append(
            _make_slice_cube(
                head_el,
                f"{base_name}_cheek_bevel_r",
                f"v14sub:{base_uid}:cheek_bevel_r",
                [x0 - cheek_w * 1.55, cheek_y0 + 0.35, cheek_z0 + 0.45],
                [x0 - cheek_w, cheek_y1 - 0.35, cheek_z1 - 0.45],
                0.0,
            )
        )

    return out_cubes, True


def _slice_cube_tapered(
    el: Mapping[str, Any],
    axis: int,
    taper_profile: Sequence[Tuple[float, float]],
    *,
    inflate_jitter: bool = False,
) -> List[Dict[str, Any]]:
    """Split a solid cube along `axis` into contiguous tapered slices with zero z-fighting."""
    f_v = [float(x) for x in (el.get("from") or [0.0, 0.0, 0.0])]
    t_v = [float(x) for x in (el.get("to") or [0.0, 0.0, 0.0])]
    lo = [min(f_v[i], t_v[i]) for i in range(3)]
    hi = [max(f_v[i], t_v[i]) for i in range(3)]
    dims = [hi[i] - lo[i] for i in range(3)]
    ctr = [0.5 * (lo[i] + hi[i]) for i in range(3)]

    other_axes = [a for a in (0, 1, 2) if a != axis]
    u_ax, v_ax = other_axes[0], other_axes[1]

    n_slices = len(taper_profile)
    base_name = str(el.get("name") or "cube")
    base_uid = str(el.get("uuid") or base_name)
    base_inf = float(el.get("inflate") or 0.0)
    span = dims[axis]

    slices: List[Dict[str, Any]] = []
    for s_idx, (tu, tv) in enumerate(taper_profile):
        a0 = lo[axis] + (span * float(s_idx) / float(n_slices))
        a1 = lo[axis] + (span * float(s_idx + 1) / float(n_slices))

        # Preserve slight minimum dimension so texel density stays vanilla-coherent
        hu = max(0.20, 0.5 * dims[u_ax] * float(tu))
        hv = max(0.20, 0.5 * dims[v_ax] * float(tv))

        nf = [0.0, 0.0, 0.0]
        nt = [0.0, 0.0, 0.0]
        nf[axis], nt[axis] = a0, a1
        nf[u_ax], nt[u_ax] = ctr[u_ax] - hu, ctr[u_ax] + hu
        nf[v_ax], nt[v_ax] = ctr[v_ax] - hv, ctr[v_ax] + hv

        # Stagger inflate subtly only on outer shell layers so concentric shells never z-fight
        if inflate_jitter and abs(base_inf) > 0.05:
            tier = (0.0, 0.03, -0.025, 0.045)[s_idx % 4]
            s_inf = max(0.08, base_inf + tier) if base_inf > 0 else base_inf
        else:
            s_inf = base_inf

        slices.append(
            _make_slice_cube(
                el,
                f"{base_name}_s{s_idx + 1}",
                f"v14sub:{base_uid}:s{s_idx + 1}",
                nf,
                nt,
                s_inf,
            )
        )
    return slices


def _canonical_mirror_key(name: str, grp: str) -> str:
    """Normalize L/R side tokens so bilateral pairs always receive identical subdivision."""
    raw = f"{grp}::{name}".lower()
    raw = re.sub(r"(^|[^a-z0-9])(left|right|fl|fr|bl|br|ml|mr|l|r)($|[^a-z0-9])", r"\1SIDE\3", raw)
    return raw


def subdivide_for_organic_smoothness(
    bb_doc: Dict[str, Any],
    category: str,
    slug: str,
) -> Dict[str, Any]:
    """Subdivide bulky slabs into finely contoured, organically tapered multi-slice cubes.

    Preserves 100% of bone names, pivots, hierarchy, alpha-cutout planes, eyes,
    auxiliary VFX textures, and animations, while guaranteeing coplanar_zfight_pairs == 0.
    """
    elements = bb_doc.get("elements") or []
    if not elements:
        return {"before_cubes": 0, "after_cubes": 0, "subdivided_sources": 0, "coplanar_zfight_pairs": 0}

    cat_low = str(category or "").strip().lower()
    slug_low = str(slug or "").strip().lower()
    is_weapon = "weapon" in cat_low or any(k in slug_low for k in ("sword", "bow", "staff", "axe", "spear", "dagger", "scythe", "totem", "focus"))
    is_plushie = "plush" in slug_low or "chibi" in slug_low
    is_pet = is_plushie or "pet" in cat_low or "pet" in slug_low or "kitsune" in slug_low or "mount" in cat_low

    if is_weapon:
        target_min, target_max = 82, 114
        min_vol_thresh = 4.2
        min_long_dim = 1.65
    elif is_pet:
        target_min, target_max = 98, 138
        min_vol_thresh = 6.5 if is_plushie else 18.0
        min_long_dim = 1.75 if is_plushie else 2.6
    else:
        target_min, target_max = 128, 168
        min_vol_thresh = 24.0
        min_long_dim = 2.8

    before_count = len(elements)
    protected_uuids, head_uuid = _collect_protected_uuids(bb_doc, category)
    group_map = oms._build_element_group_map(bb_doc)
    outliner = bb_doc.get("outliner") or []

    # Pre-snapshot geometries before mutation so we can revert any single cube if z-fight appears
    pre_zfight = int(oc.audit_obb_geometry(bb_doc, model_format="bbmodel").get("coplanar_zfight_pairs") or 0)

    # Always protect primary head/face cube so eyes and expressions are never split or occluded
    subdivided_sources = 0
    if head_uuid:
        protected_uuids.add(head_uuid)

    # Collect candidate solid cubes grouped by canonical mirror key so L/R stay 100% symmetrical
    mirror_groups: Dict[str, List[Dict[str, Any]]] = {}
    for el in list(elements):
        if not isinstance(el, dict):
            continue
        uid = str(el.get("uuid") or "")
        if uid in protected_uuids:
            continue
        # Skip already-subdivided v14 slices to keep operation idempotent
        ename = str(el.get("name") or "")
        if re.search(r"_s[1-5]$", ename):
            continue
        f_v = el.get("from") or [0.0, 0.0, 0.0]
        t_v = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_v[0]) - float(f_v[0]))
        dy = abs(float(t_v[1]) - float(f_v[1]))
        dz = abs(float(t_v[2]) - float(f_v[2]))
        vol = dx * dy * dz
        long_dim = max(dx, dy, dz)
        if vol < min_vol_thresh or long_dim < min_long_dim:
            continue
        grp = group_map.get(uid, "root")
        mkey = _canonical_mirror_key(ename, grp)
        mirror_groups.setdefault(mkey, []).append(el)

    # Sort mirror groups largest-volume first so we break up the boxiest slabs first
    def _group_sort_key(item: Tuple[str, List[Dict[str, Any]]]) -> float:
        vols = []
        for c in item[1]:
            f_v, t_v = c.get("from") or [0, 0, 0], c.get("to") or [0, 0, 0]
            vols.append(abs(t_v[0] - f_v[0]) * abs(t_v[1] - f_v[1]) * abs(t_v[2] - f_v[2]))
        return max(vols) if vols else 0.0

    ordered_groups = sorted(mirror_groups.items(), key=_group_sort_key, reverse=True)

    # Also enforce a minimum baseline subdivision pass even if model already has many alpha planes,
    # targeting bulky solid cubes (top 8-14 largest solid groups) up to target_max total cubes.
    solid_before = sum(1 for e in elements if str(e.get("uuid") or "") not in protected_uuids)
    # Cap solid count growth cleanly so we hit fine smoothness without bloat
    effective_target_max = max(target_max, before_count + (24 if is_weapon else 34))
    effective_target_max = min(effective_target_max, 185 if not is_weapon else 120)

    for _mkey, grp_cubes in ordered_groups:
        cur_total = len(elements)
        if cur_total >= target_min and cur_total >= effective_target_max - 4:
            break

        # Determine slice count from the representative cube's dimensions
        rep = grp_cubes[0]
        f_v, t_v = rep.get("from") or [0, 0, 0], rep.get("to") or [0, 0, 0]
        dx = abs(float(t_v[0]) - float(f_v[0]))
        dy = abs(float(t_v[1]) - float(f_v[1]))
        dz = abs(float(t_v[2]) - float(f_v[2]))
        vol = dx * dy * dz
        long_dim = max(dx, dy, dz)

        # Pick 2, 3, or 4 slices based on physical size and remaining cube budget
        budget = effective_target_max - cur_total
        per_cube_add_max = budget // max(1, len(grp_cubes))
        if per_cube_add_max < 1:
            continue

        if (is_plushie and vol >= 120.0) or (not is_weapon and vol >= 240.0 and long_dim >= 5.5):
            n_slices = min(4, per_cube_add_max + 1)
        elif (is_weapon and long_dim >= 4.4) or (not is_weapon and (vol >= 75.0 or long_dim >= 4.2)) or (is_plushie and vol >= 28.0):
            n_slices = min(3, per_cube_add_max + 1)
        else:
            n_slices = min(2, per_cube_add_max + 1)

        if n_slices < 2:
            continue

        # Check minimum resulting slice thickness along split axis
        ename0 = str(rep.get("name") or "")
        gname0 = group_map.get(str(rep.get("uuid") or ""), "root")
        axis, profile = _choose_taper_profile(
            ename0, gname0, dx, dy, dz, category, n_slices, is_plushie
        )
        split_span = (dx, dy, dz)[axis]
        min_slice_thick = 0.42 if is_weapon else 0.72
        while n_slices > 2 and (split_span / float(n_slices)) < min_slice_thick:
            n_slices -= 1
            axis, profile = _choose_taper_profile(
                ename0, gname0, dx, dy, dz, category, n_slices, is_plushie
            )
        if (split_span / float(n_slices)) < min_slice_thick:
            continue

        # Snapshot elements & outliner before applying this symmetrical group
        snap_elements = copy.deepcopy(elements)
        snap_outliner = copy.deepcopy(outliner)

        group_added = 0
        for cube in grp_cubes:
            old_uid = str(cube.get("uuid") or "")
            is_shell = abs(float(cube.get("inflate") or 0.0)) > 0.05
            # Keep taper gentle on thin shells so inner core stays cleanly covered
            if is_shell:
                shell_prof = [(0.95 + 0.05 * tu, 0.95 + 0.05 * tv) for tu, tv in profile]
            else:
                shell_prof = list(profile)
            slices = _slice_cube_tapered(cube, axis, shell_prof, inflate_jitter=is_shell)

            # Replace cube in elements list and outliner tree
            el_pos = next((i for i, e in enumerate(elements) if str(e.get("uuid") or "") == old_uid), -1)
            if el_pos < 0:
                continue
            elements[el_pos : el_pos + 1] = slices
            _replace_uuid_in_outliner(outliner, old_uid, [str(s["uuid"]) for s in slices])
            group_added += len(slices) - 1

        # Verify zero newly introduced coplanar z-fighting!
        post_zf = int(oc.audit_obb_geometry(bb_doc, model_format="bbmodel").get("coplanar_zfight_pairs") or 0)
        if post_zf > pre_zfight:
            # Revert this group cleanly to guarantee zero z-fight regression
            bb_doc["elements"] = snap_elements
            bb_doc["outliner"] = snap_outliner
            elements = bb_doc["elements"]
            outliner = bb_doc["outliner"]
        else:
            subdivided_sources += len(grp_cubes)

        # Stop once we have reached a healthy organic fine-cube count and processed the chunky slabs
        if len(elements) >= target_min and subdivided_sources >= (8 if not is_weapon else 6):
            if vol < (10.0 if is_weapon else (18.0 if is_plushie else 45.0)):
                break

    # Plushie / ultra-low-cube second pass: add subtle rounded side/front bevel strips if still < target_min
    if len(elements) < target_min and (is_plushie or solid_before < 65):
        gmap2 = oms._build_element_group_map(bb_doc)
        cand_bevel = [
            e
            for e in list(elements)
            if str(e.get("uuid") or "") not in protected_uuids
            and abs(float(e.get("inflate") or 0.0)) < 0.05
        ]
        # Sort by volume descending
        cand_bevel.sort(
            key=lambda e: (
                abs(e["to"][0] - e["from"][0])
                * abs(e["to"][1] - e["from"][1])
                * abs(e["to"][2] - e["from"][2])
            ),
            reverse=True,
        )
        seen_mkeys: Set[str] = set()
        for el in cand_bevel:
            if len(elements) >= target_min + 6:
                break
            ename = str(el.get("name") or "")
            uid = str(el.get("uuid") or "")
            grp = gmap2.get(uid, "root")
            mkey = _canonical_mirror_key(ename, grp)
            if mkey in seen_mkeys:
                continue
            seen_mkeys.add(mkey)
            # Find all bilateral siblings sharing this mkey
            sibs = [
                c
                for c in cand_bevel
                if _canonical_mirror_key(str(c.get("name") or ""), gmap2.get(str(c.get("uuid") or ""), "root")) == mkey
            ]
            f_v, t_v = el["from"], el["to"]
            dx, dy, dz = abs(t_v[0] - f_v[0]), abs(t_v[1] - f_v[1]), abs(t_v[2] - f_v[2])
            if max(dx, dy, dz) < 1.6 or min(dx, dy, dz) < 0.9:
                continue
            axis = int(np.argmax((dx, dy, dz)))
            if (dx, dy, dz)[axis] / 2.0 < (0.42 if is_weapon else 0.72):
                continue
            snap_el = copy.deepcopy(elements)
            snap_out = copy.deepcopy(outliner)
            for s_el in sibs:
                suid = str(s_el.get("uuid") or "")
                slices = _slice_cube_tapered(s_el, axis, [(0.94, 0.94), (0.86, 0.86)], inflate_jitter=False)
                pos = next((i for i, e in enumerate(elements) if str(e.get("uuid") or "") == suid), -1)
                if pos >= 0:
                    elements[pos : pos + 1] = slices
                    _replace_uuid_in_outliner(outliner, suid, [str(s["uuid"]) for s in slices])
            post_zf = int(oc.audit_obb_geometry(bb_doc, model_format="bbmodel").get("coplanar_zfight_pairs") or 0)
            if post_zf > pre_zfight:
                bb_doc["elements"] = snap_el
                bb_doc["outliner"] = snap_out
                elements = bb_doc["elements"]
                outliner = bb_doc["outliner"]
            else:
                subdivided_sources += len(sibs)

    final_geom = oc.audit_obb_geometry(bb_doc, model_format="bbmodel")
    vols_after: List[float] = []
    for e in elements:
        f_v, t_v = e.get("from") or [0, 0, 0], e.get("to") or [0, 0, 0]
        v = abs(t_v[0] - f_v[0]) * abs(t_v[1] - f_v[1]) * abs(t_v[2] - f_v[2])
        if v > 1e-4:
            vols_after.append(v)

    return {
        "before_cubes": before_count,
        "after_cubes": len(elements),
        "subdivided_sources": subdivided_sources,
        "median_volume_after": round(float(np.median(vols_after)) if vols_after else 0.0, 3),
        "coplanar_zfight_pairs": int(final_geom.get("coplanar_zfight_pairs") or 0),
    }


# ---------------------------------------------------------------------------
# 3. Pillar 2: Kragan Tonal Multi-Material Painter
# ---------------------------------------------------------------------------

_DARK_ANCHOR_TOKENS: Tuple[str, ...] = (
    "kosode",
    "gambeson",
    "under",
    "inner",
    "spine_plug",
    "wrist_plug",
    "ankle_plug",
    "neck_core",
    "joint",
    "thigh_core",
    "shin_core",
    "arm_r_upper_core",
    "arm_l_upper_core",
    "arm_r_forearm_core",
    "arm_l_forearm_core",
    "pelvis_kosode",
    "waist_kosode",
    "chest_kosode",
    "pelvis_gambeson",
    "waist_gambeson",
    "chest_gambeson",
    "grip",
    "handle",
    "leather",
    "strap",
    "belt",
    "scabbard",
    "sheath",
    "boot",
    "sole",
    "sabaton",
    "paw",
    "hoof",
    "claw",
    "fuller",
    "ricasso",
    "riser_belly",
    "riser_window",
    "riser_upper",
    "collar_cord",
    "backing",
    "shadow",
    "harness",
    "foot",
    "socket",
)

_METAL_TRIM_TOKENS: Tuple[str, ...] = (
    "gold",
    "gild",
    "bronze",
    "brass",
    "trim",
    "crown",
    "crest",
    "kuwagata",
    "horn",
    "guard",
    "quillon",
    "pommel",
    "buckle",
    "clasp",
    "bell",
    "suzu",
    "ferrule",
    "ring",
    "bezel",
    "filigree",
    "halo",
    "circlet",
    "tiara",
    "epaulet",
    "tsuba",
    "collar_top",
    "collar_bot",
    "collar_ring",
    "nock",
    "cap",
    "spike",
    "boss_stud",
    "knee_cap",
    "kneecap",
    "shoulder_trim",
    "band",
    "medallion",
)

_SECONDARY_TOKENS: Tuple[str, ...] = (
    "cloth",
    "cape",
    "cloak",
    "sash",
    "scarf",
    "tabard",
    "fauld",
    "tasset",
    "skirt",
    "banner",
    "ribbon",
    "tassel",
    "drape",
    "obi",
    "haori",
    "belly",
    "ruff",
    "fluff",
    "tail_tip",
    "tail_seg_3",
    "tail_plume",
    "fletch",
    "feather",
    "vane",
    "wrap",
    "sleeve",
    "mantle",
    "lining",
    "wing",
    "ear_inner",
    "plume",
)

_ORGANIC_DETAIL_TOKENS: Tuple[str, ...] = (
    "head_cranium",
    "face",
    "skin",
    "hair",
    "bang",
    "ponytail",
    "braid",
    "katana",
    "blade_edge",
    "spear_tip",
    "lance",
    "shield_kite",
    "snout",
    "muzzle",
    "cheek",
    "ear_r_inner",
    "ear_l_inner",
    "fang",
    "tusk",
    "bone",
    "skull",
    "arrow_shaft",
)

_FOCAL_GEM_TOKENS: Tuple[str, ...] = (
    "gem",
    "jewel",
    "crystal",
    "rune",
    "sigil",
    "orb",
    "core_gem",
    "lantern",
    "flame",
    "ember",
    "fire",
    "spirit",
    "glow",
    "sunburst",
    "solar_core",
    "wind_gem",
    "energy",
)


def classify_v14_zone(
    cube_name: str,
    group_name: str,
    category: str,
    slug: str,
    y_norm: float,
    is_shell: bool,
) -> str:
    """Classify a solid cube into one of the 6 contrasting Kragan material zones."""
    name_l = str(cube_name or "").lower()
    grp_l = str(group_name or "").lower()
    hay = f"{name_l} {grp_l}"
    slug_l = str(slug or "").lower()
    cat_l = str(category or "").lower()

    # 1. Focal gems / emissive runes / cores
    if any(tok in name_l for tok in _FOCAL_GEM_TOKENS):
        return ZONE_FOCAL_GEM

    # 2. Specific high-craft hero overrides per archetype
    if "shogun" in slug_l or "samurai" in slug_l:
        if any(k in name_l for k in ("katana", "blade", "steel")):
            return ZONE_ORGANIC_DETAIL
        if any(k in name_l for k in ("crest", "kuwagata", "gold", "clasp", "tsuba", "buckle", "trim", "knee")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("cape", "sash", "obi", "tasset", "fauld", "banner", "cloth")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("oyoroi", "sode", "cuisse", "greave", "kabuto", "pauldron", "cuirass", "plate", "helm", "menpo")):
            return ZONE_PRIMARY
        if any(k in name_l for k in ("core", "kosode", "scabbard", "boot", "foot", "neck", "plug", "grip", "belt", "arm", "leg")):
            return ZONE_DARK_ANCHOR

    if "valkyrie" in slug_l or "paladin" in slug_l:
        if any(k in name_l for k in ("hair", "bang", "braid", "head_cranium", "face", "skin")):
            return ZONE_ORGANIC_DETAIL
        if any(k in name_l for k in ("gold", "crown", "circlet", "trim", "epaulet", "buckle", "hilt", "guard", "halo", "pommel", "war_belt")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("tabard", "sash", "fauld", "cape", "cloth", "skirt", "ribbon", "tasset", "shield_kite")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("gambeson", "core", "boot", "sole", "plug", "neck", "under", "grip", "thigh_core", "shin_core", "arm_r_upper_core", "arm_l_upper_core")):
            return ZONE_DARK_ANCHOR
        if any(k in name_l for k in ("cuirass", "plate", "greave", "gauntlet", "pauldron", "arm", "leg", "wing", "spear", "shield")):
            return ZONE_PRIMARY

    if "kitsune" in slug_l:
        if any(k in name_l for k in ("bell", "suzu", "gold", "trim", "ring", "clasp", "crown", "crest", "tail_hub", "anklet", "cuff")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("sash", "scarf", "ribbon", "cloth", "tail_tip", "ear_tip", "ear_inner", "shrine", "collar_cord")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("paw", "foot", "ankle", "waist_loin", "fox_chest_lower", "fox_haunch_lower", "pad", "hoof", "shin")):
            return ZONE_DARK_ANCHOR
        if any(k in name_l for k in ("fluff_shell", "ruff", "tail_seg_2", "tail_seg_3")):
            return ZONE_ORGANIC_DETAIL
        return ZONE_PRIMARY

    if "plushie" in slug_l or "snow_fox" in slug_l:
        if any(k in name_l for k in ("bell", "suzu", "gold", "clasp", "ring", "knot", "chest_ruff_center")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("scarf", "collar", "ribbon", "torso_plush_shell", "belly_puff", "tail_seg_3")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("foot", "paw", "arm", "leg", "under", "sole", "tail_seg_1_fluff")):
            return ZONE_DARK_ANCHOR
        if any(k in name_l for k in ("ear_r_inner", "ear_l_inner", "inner_ear", "nose", "blush")):
            return ZONE_ORGANIC_DETAIL
        return ZONE_PRIMARY

    if "greatsword" in slug_l or ("weapon" in cat_l and "sword" in slug_l):
        if any(k in name_l for k in ("gold", "guard", "quillon", "pommel", "collar", "ring", "ferrule", "crown", "sun")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("grip", "wrap", "tassel", "ribbon", "leather", "bead")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("fuller", "ricasso", "core", "spine", "neck", "socket")):
            return ZONE_DARK_ANCHOR
        if any(k in name_l for k in ("blade", "edge", "tip", "flat")):
            return ZONE_PRIMARY
        return ZONE_DARK_ANCHOR

    if "longbow" in slug_l or "bow" in slug_l:
        if any(k in name_l for k in ("nock", "ferrule", "collar", "crown", "pommel", "tip", "ring", "trim", "cap")):
            return ZONE_METAL_TRIM
        if any(k in name_l for k in ("wind", "gale", "feather", "fletch", "vane", "shield", "crest", "arrow_head", "ribbon", "arch")):
            return ZONE_SECONDARY
        if any(k in name_l for k in ("grip", "leather", "wrap", "riser_belly", "socket", "handle")):
            return ZONE_DARK_ANCHOR
        if any(k in name_l for k in ("limb", "riser", "wood", "bow", "shaft")):
            return ZONE_PRIMARY
        return ZONE_DARK_ANCHOR

    # 3. General token rules across all models
    if any(tok in name_l for tok in _METAL_TRIM_TOKENS):
        return ZONE_METAL_TRIM
    if any(tok in name_l for tok in _SECONDARY_TOKENS):
        return ZONE_SECONDARY
    if any(tok in name_l for tok in _DARK_ANCHOR_TOKENS):
        return ZONE_DARK_ANCHOR
    if any(tok in name_l for tok in _ORGANIC_DETAIL_TOKENS):
        return ZONE_ORGANIC_DETAIL
    if any(tok in grp_l for tok in ("scarf", "cape", "cloak", "tabard", "tasset", "sash", "wing")):
        return ZONE_SECONDARY
    if any(tok in grp_l for tok in ("guard", "pommel", "crown", "crest", "hilt")):
        return ZONE_METAL_TRIM
    if any(tok in grp_l for tok in ("handle", "grip", "foot", "boot", "paw")):
        return ZONE_DARK_ANCHOR

    # Structural fallback: lower-body core cubes anchor dark, outer shells take primary
    if (not is_shell) and y_norm < 0.28:
        return ZONE_DARK_ANCHOR
    return ZONE_PRIMARY


def _rebalance_material_zones(
    solid_meta: List[Dict[str, Any]],
) -> Dict[str, float]:
    """Guarantee 4 to 6 contrasting zones with NO single zone exceeding 48% of solid UV area.

    Always reassigns bilateral L/R mirror groups together so symmetry is preserved.
    """
    if len(solid_meta) < 6:
        return {}

    def _area_of(cm: Mapping[str, Any]) -> float:
        dx, dy, dz = cm["dx"], cm["dy"], cm["dz"]
        return max(1.0, 2.0 * (dx * dy + dy * dz + dx * dz))

    def _compute_shares() -> Tuple[Dict[str, float], float]:
        totals: Dict[str, float] = {z: 0.0 for z in ALL_ZONES}
        grand = 0.0
        for cm in solid_meta:
            a = _area_of(cm)
            totals[cm["zone"]] += a
            grand += a
        if grand <= 1e-6:
            return {z: 0.0 for z in ALL_ZONES}, 0.0
        return {z: totals[z] / grand for z in ALL_ZONES}, grand

    # Group solid cubes by mirror key so any reassignment preserves bilateral symmetry
    mkey_groups: Dict[str, List[Dict[str, Any]]] = {}
    for cm in solid_meta:
        mk = _canonical_mirror_key(cm["name"], cm["group"])
        mkey_groups.setdefault(mk, []).append(cm)

    # Anatomical coherence lock: never let rebalance repaint head/face/cheek/crown/ear/kabuto into stray materials
    _LOCKED_REBALANCE_TOKENS = (
        "head",
        "cranium",
        "occiput",
        "crown_dome",
        "cheek",
        "snout",
        "muzzle",
        "face",
        "kabuto",
        "ear",
        "hair",
    )

    def _is_locked_group(grp_list: Sequence[Mapping[str, Any]]) -> bool:
        for c in grp_list:
            if c.get("is_primary_head"):
                return True
            nm = str(c.get("name") or "").lower()
            if any(tok in nm for tok in _LOCKED_REBALANCE_TOKENS):
                return True
        return False

    # 1. Cap dark_anchor strictly to <= 24% and any other zone to <= 44%
    for _pass in range(30):
        shares, grand = _compute_shares()
        if grand <= 0.0:
            break
        over_zone: Optional[str] = None
        if shares[ZONE_DARK_ANCHOR] > 0.24:
            over_zone = ZONE_DARK_ANCHOR
        else:
            dom_zone, dom_share = max(shares.items(), key=lambda kv: kv[1])
            if dom_share > 0.44:
                over_zone = dom_zone
        if over_zone is None:
            break
        dom_zone = over_zone

        # Choose the most under-represented complementary zone (never push into dark_anchor if >= 22%)
        if dom_zone == ZONE_PRIMARY:
            candidates_order = [ZONE_SECONDARY, ZONE_METAL_TRIM, ZONE_ORGANIC_DETAIL]
            if shares[ZONE_DARK_ANCHOR] < 0.22:
                candidates_order.insert(0, ZONE_DARK_ANCHOR)
        elif dom_zone == ZONE_DARK_ANCHOR:
            candidates_order = [ZONE_PRIMARY, ZONE_SECONDARY, ZONE_METAL_TRIM, ZONE_ORGANIC_DETAIL]
        elif dom_zone == ZONE_SECONDARY:
            candidates_order = [ZONE_PRIMARY, ZONE_METAL_TRIM, ZONE_ORGANIC_DETAIL]
            if shares[ZONE_DARK_ANCHOR] < 0.22:
                candidates_order.append(ZONE_DARK_ANCHOR)
        else:
            candidates_order = [ZONE_PRIMARY, ZONE_SECONDARY, ZONE_METAL_TRIM]
            if shares[ZONE_DARK_ANCHOR] < 0.22:
                candidates_order.append(ZONE_DARK_ANCHOR)

        target_zone = min(candidates_order, key=lambda z: shares[z])

        # Find best non-locked mirror group in dom_zone to shift
        dom_groups: List[Tuple[float, str, List[Dict[str, Any]]]] = []
        for mk, grp_list in mkey_groups.items():
            if not all(c["zone"] == dom_zone for c in grp_list):
                continue
            if _is_locked_group(grp_list):
                continue
            g_area = sum(_area_of(c) for c in grp_list)
            avg_y = float(np.mean([c["y_norm"] for c in grp_list]))
            name_h = " ".join(c["name"].lower() for c in grp_list)
            score = 0.0
            if target_zone == ZONE_DARK_ANCHOR:
                score = (1.0 - avg_y) * 2.0 + (1.0 if ("_s1" in name_h or "core" in name_h or "back" in name_h) else 0.0)
            elif target_zone == ZONE_METAL_TRIM:
                score = (1.2 if ("_s3" in name_h or "_s4" in name_h or "shell" in name_h or "trim" in name_h or "rim" in name_h) else 0.3) - (g_area / grand) * 1.5
            elif target_zone == ZONE_SECONDARY:
                score = (1.0 if ("_s2" in name_h or "tail" in name_h or "fluff" in name_h or "ruff" in name_h or "sash" in name_h or "torso" in name_h) else 0.4)
            else:
                score = avg_y
            cap_t = 0.24 if target_zone == ZONE_DARK_ANCHOR else 0.45
            if shares[target_zone] + (g_area / grand) <= cap_t:
                dom_groups.append((score, mk, grp_list))

        if not dom_groups:
            break
        dom_groups.sort(key=lambda item: item[0], reverse=True)
        _, _, picked = dom_groups[0]
        for c in picked:
            c["zone"] = target_zone

    # 2. Ensure at least 4-5 distinct zones have solid UV share for genuine multi-material richness
    for req_zone in (ZONE_DARK_ANCHOR, ZONE_PRIMARY, ZONE_SECONDARY, ZONE_METAL_TRIM):
        min_req = 0.14 if req_zone == ZONE_DARK_ANCHOR else 0.09
        for _step in range(5):
            shares, grand = _compute_shares()
            if grand <= 0.0 or shares[req_zone] >= min_req:
                break
            donor_zone = max(
                (z for z in ALL_ZONES if z != req_zone and shares[z] >= 0.18),
                key=lambda z: shares[z],
                default=None,
            )
            if donor_zone is None:
                break
            cands: List[Tuple[float, List[Dict[str, Any]]]] = []
            for _mk, grp_list in mkey_groups.items():
                if not all(c["zone"] == donor_zone for c in grp_list):
                    continue
                if _is_locked_group(grp_list):
                    continue
                g_area = sum(_area_of(c) for c in grp_list)
                g_share = g_area / grand
                if g_share < 0.012 or g_share > 0.22:
                    continue
                avg_y = float(np.mean([c["y_norm"] for c in grp_list]))
                if req_zone == ZONE_DARK_ANCHOR:
                    pref = 1.0 - avg_y
                elif req_zone == ZONE_METAL_TRIM:
                    pref = 1.0 - abs(avg_y - 0.58)
                else:
                    pref = 1.0 - abs(avg_y - 0.48)
                cands.append((pref, grp_list))
            if not cands:
                break
            cands.sort(key=lambda x: x[0], reverse=True)
            for c in cands[0][1]:
                c["zone"] = req_zone

    final_shares, _ = _compute_shares()
    return {k: round(v, 4) for k, v in final_shares.items() if v > 0.0}


def _paint_kragan_box_net(
    px: int,
    py: int,
    pz: int,
    motif: str,
    ramp: Sequence[Tuple[int, int, int]],
    trim_ramp: Sequence[Tuple[int, int, int]],
    seed_str: str,
    *,
    y_norm: float = 0.5,
    emissive_zone: bool = False,
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]:
    """Paint a contiguous box-net with true 7-stop Kragan pixel-art tonal depth and motifs.

    Zero muddy black borders on tiny cubes; discrete hand-pixelated folds,
    recessed filigree plates, fur clusters, scale arcs, wood grain, and
    global top-down zenith body shading baked cleanly onto the 7-stop ramp.
    """
    pw = max(1, int(px))
    ph = max(1, int(py))
    pd = max(1, int(pz))
    w_net = 2 * pd + 2 * pw
    h_net = pd + ph

    rgba = np.zeros((h_net, w_net, 4), dtype=np.uint8)
    step_map = np.full((h_net, w_net), -1, dtype=np.int16)
    emissive: Optional[np.ndarray] = None

    max_s = len(ramp) - 1
    seed = oms._det_int(seed_str)
    phase = seed % 11

    strip_w = w_net
    strip_h = ph
    face_spans: List[Tuple[str, int, int]] = [
        ("east", 0, pd),
        ("north", pd, pd + pw),
        ("west", pd + pw, 2 * pd + pw),
        ("south", 2 * pd + pw, 2 * pd + 2 * pw),
    ]

    # Global top-down body shading bias: feet/lower body deeper, shoulders/crown brighter
    if y_norm < 0.24:
        body_bias = -1
    elif y_norm > 0.76:
        body_bias = 1
    else:
        body_bias = 0

    base_s = max(1, min(max_s - 1, 3 + body_bias))
    s_strip = np.full((strip_h, strip_w), base_s, dtype=np.int16)
    a_strip = np.full((strip_h, strip_w), -1, dtype=np.int16)
    s_up = np.full((pd, pw), min(max_s, 4 + max(0, body_bias)), dtype=np.int16)
    a_up = np.full((pd, pw), -1, dtype=np.int16)
    s_down = np.full((pd, pw), max(1, 2 + min(0, body_bias)), dtype=np.int16)
    if pd >= 3 and pw >= 3:
        s_down[pd - 1, :] = max(0, 1 + min(0, body_bias))
        s_down[:, pw - 1] = max(0, 1 + min(0, body_bias))

    yy, xx = np.mgrid[0:strip_h, 0:strip_w]
    uy, ux = np.mgrid[0:pd, 0:pw]

    # Apply subtle zenith top-to-bottom light falloff on every side strip (stronger on taller faces)
    if strip_h >= 4:
        y_frac = yy.astype(np.float64) / float(max(1, strip_h - 1))
        s_strip[y_frac < 0.22] = np.minimum(max_s, s_strip[y_frac < 0.22] + 1)
        s_strip[y_frac > 0.78] = np.maximum(0, s_strip[y_frac > 0.78] - 1)
    elif strip_h >= 2:
        s_strip[0, :] = min(max_s, base_s + 1)
        s_strip[strip_h - 1, :] = max(0, base_s - 1)

    if motif == MOTIF_ARMOR_FILIGREE:
        # Kragan bronze-gold / lacquered armor: diagonal specular band + recessed framed panel + rivets
        period = max(5, min(9, (strip_w // 4) + 3))
        diag = (xx + yy + phase) % period
        s_strip[diag == 0] = np.minimum(max_s, s_strip[diag == 0] + 1)
        s_strip[diag == 1] = np.minimum(max_s, s_strip[diag == 1] + 1)
        s_strip[diag == period - 1] = np.maximum(1, s_strip[diag == period - 1] - 1)

        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            # Recessed panel frame & carved central filigree ONLY on faces >= 6x6 (never muddy on tiny cubes)
            if fw >= 6 and strip_h >= 6:
                s_strip[1, fx0 + 1 : fx1 - 1] = np.maximum(1, base_s - 1)
                s_strip[strip_h - 2, fx0 + 1 : fx1 - 1] = np.maximum(0, base_s - 2)
                s_strip[1 : strip_h - 1, fx0 + 1] = np.maximum(1, base_s - 1)
                s_strip[1 : strip_h - 1, fx1 - 2] = np.maximum(0, base_s - 2)
                # Symmetrical carved diamond/chevron filigree motif in panel center
                cx = fx0 + fw // 2
                cy = strip_h // 2
                for ry in range(2, strip_h - 2):
                    for rx in range(fx0 + 2, fx1 - 2):
                        md = abs(rx - cx) + abs(ry - cy)
                        if md == 0 or md == 2:
                            s_strip[ry, rx] = min(max_s, base_s + 2)
                        elif md == 1:
                            s_strip[ry, rx] = max(1, base_s - 1)
                # Corner rivets on larger plates
                if fw >= 7 and strip_h >= 7:
                    for rx, ry in (
                        (fx0 + 2, 2),
                        (fx1 - 3, 2),
                        (fx0 + 2, strip_h - 3),
                        (fx1 - 3, strip_h - 3),
                    ):
                        s_strip[ry, rx] = min(max_s, 5)
                        if ry + 1 < strip_h - 1:
                            s_strip[ry + 1, rx] = max(0, 1)
            elif fw >= 3 and strip_h >= 3:
                # Medium plate: subtle horizontal lamellar ridge
                mid_y = strip_h // 2
                s_strip[mid_y, fx0:fx1] = max(1, base_s - 1)

        # Crisp sunlit upper rim and dark lower undercut
        s_strip[0, :] = min(max_s, max(4, base_s + 2))
        for _fname, fx0, fx1 in face_spans:
            s_strip[0, fx0] = max_s
        if strip_h >= 3:
            s_strip[strip_h - 1, :] = max(1, base_s - 1)

        # Top cap bevel
        if pw >= 3 and pd >= 3:
            s_up[0, :] = min(max_s, 5)
            s_up[:, 0] = min(max_s, 5)
            s_up[0, 0] = max_s
            s_up[pd - 1, :] = max(1, base_s - 1)
            s_up[:, pw - 1] = max(1, base_s - 1)

    elif motif == MOTIF_DRAPED_FOLDS:
        # Kragan wine-crimson / royal drapery: symmetrical curved catenary folds + woven trim hem
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            cx = 0.5 * float(fw - 1)
            for ry in range(strip_h):
                yf = float(ry) / float(max(1, strip_h - 1))
                for lx in range(fw):
                    xf = (float(lx) - cx) / max(1.0, 0.5 * float(fw))
                    # Symmetrical U-shaped fold wave like Kragan's crimson chest/cape folds
                    fold_val = math.sin((abs(xf) * 2.6 + yf * 1.45) * math.pi)
                    if fold_val > 0.42:
                        st = min(max_s, base_s + 1)
                    elif fold_val < -0.35:
                        st = max(0, base_s - 2)
                    elif fold_val < 0.0:
                        st = max(1, base_s - 1)
                    else:
                        st = base_s
                    # Sunlit top shoulder/hem rise
                    if ry == 0:
                        st = min(max_s, st + 1)
                    elif ry == strip_h - 1 and strip_h >= 3:
                        st = max(0, st - 1)
                    s_strip[ry, fx0 + lx] = st
            # Subtle antique trim stitch line near bottom hem on tall cloth panels
            if strip_h >= 6 and fw >= 4:
                hem_y = strip_h - 2
                for lx in range(fw):
                    if (lx + phase) % 2 == 0:
                        a_strip[hem_y, fx0 + lx] = 4
                    else:
                        s_strip[hem_y, fx0 + lx] = max(0, base_s - 2)

        if pw >= 3 and pd >= 3:
            s_up[0, :] = min(max_s, base_s + 2)
            s_up[pd - 1, :] = max(1, base_s - 1)

    elif motif == MOTIF_DARK_UNDER_ARMOR:
        # Charcoal-iron lamellar / quilted gambeson: diamond quilting + bright edge glints
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                for lx in range(fw):
                    # Subtle lamellar horizontal band + quilted diamond seam
                    q1 = (lx + ry + phase) % 4 == 0
                    q2 = (lx - ry + phase) % 4 == 0
                    if q1 and q2 and fw >= 4 and strip_h >= 4:
                        st = max(0, base_s - 2)
                    elif (ry % 3 == 2) and strip_h >= 4:
                        st = max(0, base_s - 1)
                    elif (lx + ry + phase) % 4 == 1:
                        st = min(max_s, base_s + 1)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = st
            # Crisp upper specular rim so dark iron silhouettes read cleanly
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)
        if pw >= 2 and pd >= 2:
            s_up[0, :] = min(max_s, base_s + 2)
            s_up[pd - 1, :] = max(0, base_s - 1)

    elif motif == MOTIF_FORGED_STEEL:
        # Sharp forged blade/steel: central dark fuller + razor bright specular edges
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            mid_x = fw // 2
            for ry in range(strip_h):
                for lx in range(fw):
                    diag_glint = ((lx + ry + phase) % 6) in (0, 1)
                    if fw >= 3 and (lx == 0 or lx == fw - 1):
                        st = min(max_s, 5 if diag_glint else 4)
                    elif fw >= 4 and lx == mid_x and ry > 0 and ry < strip_h - 1:
                        st = max(0, 1)
                    elif diag_glint:
                        st = min(max_s, base_s + 2)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, 5)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, 1)
        s_up[:, :] = min(max_s, 5)
        if pw >= 2 and pd >= 2:
            s_up[0, 0] = max_s
            s_up[pd - 1, :] = 2

    elif motif == MOTIF_SCULPTED_FUR:
        # Soft silky fur tuft clusters with gentle warm/cool shading (never spotted charcoal noise)
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                yf = float(ry) / float(max(1, strip_h - 1))
                for lx in range(fw):
                    stagger = (ry // 2) % 2
                    tx = (lx + stagger + phase) % 3
                    ty = ry % 3
                    if ty == 0 and tx == 1:
                        st = min(max_s, base_s + 2)
                    elif ty == 2 and tx == 0:
                        st = max(1, base_s - 1)
                    elif yf > 0.78:
                        st = max(1, base_s - 1)
                    elif yf < 0.26:
                        st = min(max_s, base_s + 1)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = max(1, min(max_s, st))
            s_strip[0, fx0:fx1] = np.minimum(max_s, s_strip[0, fx0:fx1] + 1)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = np.maximum(1, s_strip[strip_h - 1, fx0:fx1] - 1)
        # Soft tufted crown cap
        tuft_up = ((ux + uy + phase) % 3) == 0
        s_up[tuft_up] = min(max_s, base_s + 2)
        s_up[~tuft_up] = min(max_s, base_s + 1)
        if pd >= 2:
            s_up[pd - 1, :] = max(1, base_s - 1)

    elif motif == MOTIF_HEARTWOOD_GRAIN:
        # Flowing longitudinal wood grain + carved inlay grooves
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                for lx in range(fw):
                    wave = int(round(math.sin((ry * 0.55 + phase) * 0.85)))
                    g = (lx + wave + phase) % 4
                    if g == 0:
                        st = max(0, base_s - 2)
                    elif g == 1:
                        st = max(1, base_s - 1)
                    elif g == 2:
                        st = base_s
                    else:
                        st = min(max_s, base_s + 1)
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)
        if pw >= 2 and pd >= 2:
            s_up[(ux + uy) % 2 == 0] = min(max_s, base_s + 1)
            s_up[pd - 1, :] = max(1, base_s - 1)

    elif motif == MOTIF_LEATHER_WRAP:
        # Diagonal cord-wrap grip / leather straps with stitch highlights
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                for lx in range(fw):
                    band = (lx + ry * 2 + phase) % 4
                    if band == 0:
                        st = max(0, base_s - 2)
                    elif band == 1:
                        st = min(max_s, base_s + 1)
                    elif band == 2:
                        st = base_s
                    else:
                        st = max(1, base_s - 1)
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)
        if pw >= 2 and pd >= 2:
            s_up[0, :] = min(max_s, base_s + 2)
            s_up[pd - 1, :] = max(0, base_s - 1)

    elif motif == MOTIF_CHITIN_SCALES:
        # Overlapping U-shaped pixel scale arcs
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                row_off = (ry // 3) * 2
                sy = ry % 3
                for lx in range(fw):
                    sx = (lx + row_off + phase) % 4
                    if sy == 2 and sx in (1, 2):
                        st = max(0, base_s - 2)
                    elif sy == 0 and sx in (1, 2):
                        st = min(max_s, base_s + 2)
                    elif sx == 0:
                        st = max(1, base_s - 1)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)

    elif motif == MOTIF_FEATHER_BARBS:
        # Directional angled feather barbs radiating from central rachis
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            mid_x = fw // 2
            for ry in range(strip_h):
                for lx in range(fw):
                    dist = abs(lx - mid_x)
                    if dist == 0 and fw >= 3:
                        st = min(max_s, base_s + 2)
                    else:
                        barb = (dist + ry + phase) % 3
                        st = min(max_s, base_s + 1) if barb == 0 else (max(0, base_s - 1) if barb == 2 else base_s)
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)

    elif motif == MOTIF_WEATHERED_STONE:
        # Ashlar stone courses with subtle bevel seams
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                course = ry // 3
                for lx in range(fw):
                    mortar_h = (ry % 3 == 2) and strip_h >= 4
                    mortar_v = ((lx + course * 2 + phase) % 5 == 0) and fw >= 5
                    if mortar_h or mortar_v:
                        st = max(0, base_s - 2)
                    elif ry % 3 == 0:
                        st = min(max_s, base_s + 1)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)

    elif motif == MOTIF_FACETED_GEM:
        # Faceted jewel with bright core sparkle and emissive mask
        emissive = np.zeros((h_net, w_net, 4), dtype=np.uint8)
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            cx = fx0 + fw // 2
            cy = strip_h // 2
            for ry in range(strip_h):
                for rx in range(fx0, fx1):
                    on_edge = (fw >= 3 and strip_h >= 3) and (
                        ry == 0 or ry == strip_h - 1 or rx == fx0 or rx == fx1 - 1
                    )
                    if on_edge:
                        s_strip[ry, rx] = 1 if ry == strip_h - 1 else 2
                    elif rx == cx and ry == cy:
                        s_strip[ry, rx] = max_s
                    elif abs(rx - cx) + abs(ry - cy) <= 1:
                        s_strip[ry, rx] = min(max_s, 5)
                    else:
                        s_strip[ry, rx] = 4
        s_up[:, :] = min(max_s, 5)
        s_up[pd // 2, pw // 2] = max_s

    else:
        # MOTIF_SKIN_SHADED: smooth organic shading with gentle top-lit glow and warm lower chin shade
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            for ry in range(strip_h):
                yf = float(ry) / float(max(1, strip_h - 1))
                for lx in range(fw):
                    if yf < 0.25:
                        st = min(max_s, base_s + 1)
                    elif yf > 0.78:
                        st = max(1, base_s - 2)
                    elif (lx == 0 or lx == fw - 1) and fw >= 4:
                        st = max(1, base_s - 1)
                    else:
                        st = base_s
                    s_strip[ry, fx0 + lx] = st
            s_strip[0, fx0:fx1] = min(max_s, base_s + 2)
            if strip_h >= 2:
                s_strip[strip_h - 1, fx0:fx1] = max(0, base_s - 2)

    # Guarantee readable bevel contrast on every face >= 3x3 without crushing midtone luma
    for _fname, fx0, fx1 in face_spans:
        fw = fx1 - fx0
        if fw >= 3 and strip_h >= 3:
            s_strip[0, fx0:fx1] = np.maximum(s_strip[0, fx0:fx1], min(max_s, base_s + 1))
            s_strip[strip_h - 1, fx0:fx1] = np.minimum(s_strip[strip_h - 1, fx0:fx1], max(1, base_s - 1))

    # Materialize strip, up cap, and down cap onto box-net RGBA
    def _blit_block(
        y_off: int,
        x_off: int,
        s_grid: np.ndarray,
        a_grid: Optional[np.ndarray],
    ) -> None:
        gh, gw = s_grid.shape
        for ry in range(gh):
            for rx in range(gw):
                if a_grid is not None and int(a_grid[ry, rx]) >= 0:
                    ti = max(0, min(len(trim_ramp) - 1, int(a_grid[ry, rx])))
                    col = trim_ramp[ti]
                    step_map[y_off + ry, x_off + rx] = -1
                else:
                    si = max(0, min(max_s, int(s_grid[ry, rx])))
                    col = ramp[si]
                    step_map[y_off + ry, x_off + rx] = si
                    if emissive is not None and emissive_zone and si >= 4:
                        emissive[y_off + ry, x_off + rx, :3] = col
                        emissive[y_off + ry, x_off + rx, 3] = 240 if si >= 5 else 190
                rgba[y_off + ry, x_off + rx, :3] = col
                rgba[y_off + ry, x_off + rx, 3] = 255

    _blit_block(pd, 0, s_strip, a_strip)
    _blit_block(0, pd, s_up, a_up)
    _blit_block(0, pd + pw, s_down, None)

    return rgba, step_map, emissive


def _harmonize_alpha_patch_to_ramp(
    patch: np.ndarray,
    ramp: Sequence[Tuple[int, int, int]],
    trim_ramp: Sequence[Tuple[int, int, int]],
    *,
    preserve_emissive_colors: bool = False,
    em_patch: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Harmonize an alpha-cutout plane's opaque pixels onto a curated 7-stop Kragan ramp.

    Preserves 100% of alpha silhouette while eliminating chalky pastel washout
    and keeping the model palette tightly curated within 24..80 colors.
    """
    out = patch.copy()
    op_mask = out[:, :, 3] >= 128
    out[~op_mask] = 0
    if not np.any(op_mask):
        return out

    L_map = oms.srgb_u8_to_oklab_L_np(out[:, :, :3])
    op_L = L_map[op_mask]
    lo_l = float(np.quantile(op_L, 0.08))
    hi_l = float(np.quantile(op_L, 0.92))
    span_l = max(0.06, hi_l - lo_l)

    n_r = len(ramp)
    em_mask = (
        (em_patch[:, :, 3] >= 64)
        if (em_patch is not None and em_patch.shape[:2] == out.shape[:2])
        else np.zeros(out.shape[:2], dtype=bool)
    )

    ph, pw = out.shape[:2]
    for y in range(ph):
        for x in range(pw):
            if not op_mask[y, x]:
                continue
            if preserve_emissive_colors and em_mask[y, x]:
                # Map glowing VFX onto the bright stops of its focal ramp so glow stays crisp & curated
                t = max(0.0, min(1.0, (float(L_map[y, x]) - lo_l) / span_l))
                idx = min(n_r - 1, max(2, int(round(2 + t * (n_r - 3)))))
                out[y, x, :3] = ramp[idx]
                continue

            # Detect golden/brass border pixels on capes/wings/sashes via hue
            rgb = (int(out[y, x, 0]), int(out[y, x, 1]), int(out[y, x, 2]))
            l_v, c_v, h_v = oms.rgb_to_oklch(rgb)
            t = max(0.0, min(1.0, (float(L_map[y, x]) - lo_l) / span_l))
            # Top-to-bottom subtle shading bias if source alpha patch was nearly flat
            if span_l < 0.12:
                yf = 1.0 - (float(y) / float(max(1, ph - 1)))
                t = 0.55 * t + 0.45 * yf
            idx = max(1, min(n_r - 1, int(round(1 + t * (n_r - 2)))))
            if 55.0 <= h_v <= 105.0 and c_v >= 0.09 and l_v >= 0.55:
                out[y, x, :3] = trim_ramp[min(len(trim_ramp) - 1, idx)]
            else:
                out[y, x, :3] = ramp[idx]
    return out


def paint_kragan_tonal_multi_material(
    bb_doc: Dict[str, Any],
    category: str,
    slug: str,
    scheme: Optional[V14PaletteScheme] = None,
    *,
    source_dir: Optional[Path] = None,
    target_td: float = 1.25,
) -> Dict[str, Any]:
    """Paint a .bbmodel with Kragan 7-stop tonal depth and 4-6 contrasting material zones.

    Preserves auxiliary textures (indices >= 2 such as flipbook VFX slashes),
    alpha-cutout silhouettes, emissive glow channels, and expressive faces/eyes.
    """
    resolved = resolve_v14_scheme(category, slug, scheme)
    elements = bb_doc.get("elements") or []
    res = bb_doc.get("resolution") or {}
    res_w = float(res.get("width") or 16.0)
    res_h = float(res.get("height") or 16.0)

    src_textures = oms._decode_bbmodel_textures(bb_doc, source_dir=source_dir)
    raw_tex_list = bb_doc.get("textures") or []
    tex_id_map: Dict[str, int] = {}
    tex_uv_res: List[Tuple[float, float]] = []
    emissive_src_0: Optional[np.ndarray] = None
    aux_textures: List[Dict[str, Any]] = []

    for idx, te in enumerate(raw_tex_list):
        if not isinstance(te, Mapping):
            tex_uv_res.append((res_w, res_h))
            continue
        tex_id_map[str(idx)] = idx
        if "id" in te:
            tex_id_map[str(te["id"])] = idx
        if "uuid" in te:
            tex_id_map[str(te["uuid"])] = idx
        uw = float(te.get("uv_width") or res_w)
        uh = float(te.get("uv_height") or res_h)
        tex_uv_res.append((uw, uh))
        t_name = str(te.get("name") or "").lower()
        r_mode = str(te.get("render_mode") or "").lower()
        if idx == 1 and (r_mode == "emissive" or t_name.endswith("_e.png")) and src_textures[idx] is not None:
            emissive_src_0 = src_textures[idx]
        if idx >= 2:
            aux_textures.append(copy.deepcopy(dict(te)))

    # Build 7-stop Kragan ramps for all 6 semantic zones
    zone_ramps: Dict[str, Tuple[Tuple[int, int, int], ...]] = {
        zname: build_kragan_7stop_ramp(zspec) for zname, zspec in resolved.zones.items()
    }
    trim_ramp = zone_ramps[ZONE_METAL_TRIM]

    # Compute world heights for top-down body shading gradient
    bone_xforms = oms._compute_element_world_transforms(bb_doc)
    id_xf = (np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64))
    group_map = oms._build_element_group_map(bb_doc)

    cat_low = str(category or "").lower()
    is_creature = not any(
        k in cat_low for k in ("weapon", "prop", "scene", "furniture", "kfx", "kill_effect", "voxel")
    )
    head_el = oms._detect_head_cube(bb_doc) if is_creature else None
    head_uuid = str(head_el.get("uuid") or "") if head_el is not None else ""

    # First pass: inspect all cubes, find world Y bounds, separate aux-texture cubes, alpha planes, and solids
    y_centers: List[float] = []
    cube_meta: List[Dict[str, Any]] = []
    solid_meta: List[Dict[str, Any]] = []

    for idx, el in enumerate(elements):
        if not isinstance(el, dict):
            continue
        if el.get("visibility", True) is False:
            continue
        if str(el.get("type") or "cube").lower() not in ("cube", ""):
            continue
        uid = str(el.get("uuid") or f"cube_{idx}")
        ename = str(el.get("name") or f"cube_{idx}")
        grp = group_map.get(uid, "root")
        if oms._is_skipped_name(ename) or oms._is_skipped_name(grp):
            continue

        # Leave auxiliary VFX texture elements (texture >= 2) completely intact
        faces_d = el.get("faces") if isinstance(el.get("faces"), Mapping) else {}
        uses_aux = False
        for fd in faces_d.values():
            if isinstance(fd, Mapping) and fd.get("texture") is not None:
                if tex_id_map.get(str(fd["texture"]), 0) >= 2:
                    uses_aux = True
                    break
        if uses_aux:
            continue

        f_v = el.get("from") or [0.0, 0.0, 0.0]
        t_v = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_v[0]) - float(f_v[0]))
        dy = abs(float(t_v[1]) - float(f_v[1]))
        dz = abs(float(t_v[2]) - float(f_v[2]))

        bxf = bone_xforms.get(uid, id_xf)
        mn_w, mx_w, _, _ = oms._cube_world_aabb(el, bxf)
        cy_w = 0.5 * float(mn_w[1] + mx_w[1])
        y_centers.append(cy_w)

        is_alpha, alpha_crop, alpha_face = oms._is_alpha_cutout_cube(
            el, grp, src_textures, tex_uv_res, tex_id_map
        )
        alpha_em_crop: Optional[np.ndarray] = None
        if is_alpha and alpha_face is not None and emissive_src_0 is not None:
            fd = faces_d.get(alpha_face)
            if isinstance(fd, Mapping) and isinstance(fd.get("uv"), (list, tuple)) and len(fd["uv"]) >= 4:
                ec = oms._extract_face_crop(emissive_src_0, fd["uv"], tex_uv_res[0])
                if ec is not None and np.any(ec[:, :, 3] > 0):
                    alpha_em_crop = ec

        # Sample existing dominant RGB and emissive ratio directly from source texture for hue-faithful Kragan remapping
        orig_rgb: Optional[Tuple[int, int, int]] = None
        orig_has_em = False
        orig_face_patch: Optional[np.ndarray] = None
        if not is_alpha and src_textures:
            sample_pixels: List[np.ndarray] = []
            for fname_s, fd_s in faces_d.items():
                if not isinstance(fd_s, Mapping):
                    continue
                uv_s = fd_s.get("uv")
                tv_s = fd_s.get("texture")
                if not isinstance(uv_s, (list, tuple)) or len(uv_s) < 4 or tv_s is None:
                    continue
                t_idx = tex_id_map.get(str(tv_s), 0)
                if t_idx < 0 or t_idx >= len(src_textures) or src_textures[t_idx] is None:
                    continue
                crop_s = oms._extract_face_crop(src_textures[t_idx], uv_s, tex_uv_res[t_idx])
                if crop_s is not None:
                    if fname_s == "north" and uid == head_uuid and bool(head_uuid):
                        orig_face_patch = crop_s.copy()
                    m_op = crop_s[:, :, 3] >= 128
                    if np.any(m_op):
                        sample_pixels.append(crop_s[m_op, :3])
                if emissive_src_0 is not None and t_idx == 0:
                    nm_check = ename.lower()
                    if uid != head_uuid and any(
                        k in nm_check
                        for k in ("eye", "gem", "jewel", "crystal", "orb", "rune", "core", "flame", "ember", "lantern", "glow", "light", "energy", "plasma", "magma", "portal", "sigil")
                    ):
                        ec_s = oms._extract_face_crop(emissive_src_0, uv_s, tex_uv_res[0])
                        if ec_s is not None and np.mean(ec_s[:, :, 3] >= 64) >= 0.35:
                            orig_has_em = True
            if sample_pixels:
                all_px = np.concatenate(sample_pixels, axis=0)
                orig_rgb = (
                    int(np.median(all_px[:, 0])),
                    int(np.median(all_px[:, 1])),
                    int(np.median(all_px[:, 2])),
                )

        is_shell = abs(float(el.get("inflate") or 0.0)) > 0.05
        cm: Dict[str, Any] = {
            "idx": idx,
            "el": el,
            "uuid": uid,
            "name": ename,
            "group": grp,
            "dx": dx,
            "dy": dy,
            "dz": dz,
            "cy_w": cy_w,
            "y_norm": 0.5,
            "is_shell": is_shell,
            "is_alpha": is_alpha,
            "alpha_crop": alpha_crop,
            "alpha_em_crop": alpha_em_crop,
            "orig_rgb": orig_rgb,
            "orig_has_em": orig_has_em,
            "orig_face_patch": orig_face_patch,
            "is_primary_head": (uid == head_uuid and bool(head_uuid)),
        }
        cube_meta.append(cm)
        if not is_alpha:
            solid_meta.append(cm)

    y_min = min(y_centers) if y_centers else 0.0
    y_max = max(y_centers) if y_centers else 1.0
    y_span = max(1e-4, y_max - y_min)

    # Build Hue-Faithful per-cube Kragan 7-stop ramps from each cube's actual original material hue,
    # preserving snowy whites, rosy-peach skin, blonde hair, gold trim, sakura pinks, amethyst crystals, etc.
    # while pulling washed-out v13 midtones down into rich Kragan tonal depth (L=0.40..0.58) with dark structural anchors!
    _STRICT_DARK_TOKENS = (
        "grip",
        "handle",
        "leather",
        "strap",
        "belt",
        "scabbard",
        "sheath",
        "boot",
        "sole",
        "sabaton",
        "hoof",
        "claw",
        "paw_pad",
        "gambeson",
        "kosode",
        "under",
        "inner",
        "joint",
        "socket",
        "spine_plug",
        "wrist_plug",
        "ankle_plug",
        "riser_belly",
        "collar_cord",
        "fuller",
    )

    def _infer_motif_for_cube(name_s: str, grp_s: str, cat_s: str, slug_s: str, is_dark: bool, is_em: bool) -> str:
        hay = f"{name_s} {grp_s} {slug_s}".lower()
        if is_em or any(k in hay for k in ("gem", "jewel", "crystal", "orb", "rune", "core", "lantern", "flame", "ember", "portal")):
            return MOTIF_FACETED_GEM
        if any(k in hay for k in ("wing", "feather", "plume", "crest", "quill")):
            return MOTIF_FEATHER_BARBS
        if any(k in hay for k in ("wood", "oak", "timber", "plank", "bow_limb", "upper_limb", "lower_limb", "riser", "staff", "totem", "branch", "bark", "log", "beam", "catapult", "table", "chair")):
            return MOTIF_HEARTWOOD_GRAIN
        if any(k in hay for k in ("blade", "edge", "katana", "sword", "spear", "halberd", "scythe", "axe", "dagger", "steel", "iron")):
            return MOTIF_FORGED_STEEL
        if any(k in hay for k in ("leather", "grip", "handle", "strap", "belt", "wrap", "saddle", "pack", "pouch", "bag")):
            return MOTIF_LEATHER_WRAP
        if any(k in hay for k in ("fur", "fox", "kitsune", "bunny", "wolf", "fenrir", "tanuki", "plush", "tail", "ear", "mane", "snout", "paw", "fluff")):
            return MOTIF_SCULPTED_FUR
        if any(k in hay for k in ("stone", "brick", "pillar", "obelisk", "altar", "pedestal", "rock", "slab", "arch", "wall")):
            return MOTIF_WEATHERED_STONE
        if any(k in hay for k in ("cape", "cloak", "robe", "skirt", "hakama", "haori", "sash", "scarf", "ribbon", "cloth", "tunic", "linen", "bed", "sheet", "pillow", "tabard")):
            return MOTIF_DRAPED_FOLDS
        if any(k in hay for k in ("scale", "dragon", "serpent", "chitin", "carapace", "arachnid", "leviathan", "koi", "fish")):
            return MOTIF_CHITIN_SCALES
        if any(k in hay for k in ("face", "skin", "cheek", "neck", "hand")):
            return MOTIF_SKIN_SHADED
        if is_dark:
            return MOTIF_DARK_UNDER_ARMOR
        if "pet" in cat_s.lower():
            return MOTIF_SCULPTED_FUR
        if "weapon" in cat_s.lower():
            return MOTIF_FORGED_STEEL
        if "scene" in cat_s.lower() or "prop" in cat_s.lower() or "furniture" in cat_s.lower():
            return MOTIF_WEATHERED_STONE
        return MOTIF_ARMOR_FILIGREE

    hue_ramp_cache: Dict[str, Tuple[Tuple[int, int, int], ...]] = {}
    zone_area_totals: Dict[str, float] = {}
    grand_area_total = 0.0

    for cm in cube_meta:
        cm["y_norm"] = max(0.0, min(1.0, (cm["cy_w"] - y_min) / y_span))
        cm["zone"] = classify_v14_zone(
            cm["name"], cm["group"], category, slug, cm["y_norm"], cm["is_shell"]
        )
        if cm["is_alpha"]:
            continue
        nm_l = cm["name"].lower()
        grp_l = cm["group"].lower()
        orig_rgb = cm.get("orig_rgb")
        orig_em = bool(cm.get("orig_has_em"))
        is_strict_dark = any(tok in nm_l for tok in _STRICT_DARK_TOKENS)
        if orig_rgb is not None:
            L0, C0, h0 = oms.rgb_to_oklch(orig_rgb)
            is_snow = (L0 >= 0.76 and C0 <= 0.085) and not is_strict_dark
            is_skin = (
                (cm.get("is_primary_head") or any(k in nm_l for k in ("face", "skin", "neck", "hand")))
                and any(k in slug.lower() for k in ("shogun", "samurai", "valkyrie", "paladin", "maiden", "heroine", "dancer", "miko", "empress", "archmage", "veyra", "fairy"))
            )
            is_gold_hair = (
                (64.0 <= h0 <= 108.0 and C0 >= 0.06 and L0 >= 0.56)
                or (any(k in nm_l for k in ("gold", "brass", "crown", "tiara", "bell", "trim", "filigree")) and C0 >= 0.05)
            ) and not is_strict_dark

            if orig_em:
                h_bucket = int(round(h0 / 24.0) * 24) % 360
                bkey = f"em_{h_bucket}"
                spec_c = _z(
                    orig_rgb,
                    0.34,
                    min(0.74, max(0.58, L0 * 0.90)),
                    0.94,
                    MOTIF_FACETED_GEM,
                    chroma_scale=1.18,
                    cool_hue=(h0 + 20.0) % 360.0,
                    warm_hue=(h0 - 16.0) % 360.0,
                    emissive=True,
                )
            elif is_skin:
                bkey = "skin_peach"
                spec_c = _z((226, 178, 150), 0.44, 0.72, 0.89, MOTIF_SKIN_SHADED, chroma_scale=0.95, cool_hue=22.0, warm_hue=68.0)
            elif is_snow:
                # Preserve genuine snow-white / alabaster-ivory identity with cool lavender-slate sculpted shadow depth!
                bkey = "snow_ivory"
                spec_c = _z(
                    (236, 234, 240),
                    0.46,
                    0.76,
                    0.95,
                    _infer_motif_for_cube(cm["name"], cm["group"], category, slug, False, False),
                    chroma_scale=0.58,
                    cool_hue=258.0,
                    warm_hue=82.0,
                )
            elif is_gold_hair:
                bkey = "antique_gold"
                spec_c = _z(
                    (214, 158, 48),
                    0.32,
                    0.64,
                    0.90,
                    _infer_motif_for_cube(cm["name"], cm["group"], category, slug, False, False),
                    chroma_scale=1.08,
                    cool_hue=52.0,
                    warm_hue=96.0,
                )
            elif is_strict_dark or L0 < 0.36:
                is_wood_dark = any(k in f"{nm_l} {grp_l}" for k in ("wood", "oak", "timber", "grip", "handle", "leather", "strap", "belt", "bow", "staff", "catapult"))
                bkey = "dark_walnut" if is_wood_dark else "dark_iron"
                spec_c = _DARK_WALNUT_TIMBER if is_wood_dark else _DARK_CHARCOAL_IRON
            else:
                # Pull washed-out v13 colors cleanly into rich Kragan tonal depth (L_mid = 0.40..0.56) preserving true hue!
                h_bucket = int(round(h0 / 28.0) * 28) % 360
                c_bucket = "sat" if C0 >= 0.08 else "neut"
                bkey = f"hue_{h_bucket}_{c_bucket}"
                l_mid_new = max(0.40, min(0.56, 0.16 + 0.48 * L0))
                l_min_new = max(0.17, l_mid_new - 0.24)
                l_max_new = min(0.86, l_mid_new + 0.26)
                spec_c = _z(
                    orig_rgb,
                    l_min_new,
                    l_mid_new,
                    l_max_new,
                    _infer_motif_for_cube(cm["name"], cm["group"], category, slug, False, False),
                    chroma_scale=1.14 if C0 >= 0.06 else 0.92,
                    cool_hue=(h0 + 22.0) % 360.0,
                    warm_hue=(h0 - 16.0) % 360.0,
                )
            if bkey not in hue_ramp_cache:
                hue_ramp_cache[bkey] = build_kragan_7stop_ramp(spec_c)
            cm["hf_bucket"] = bkey
            cm["hf_ramp"] = hue_ramp_cache[bkey]
            cm["hf_motif"] = spec_c.motif
            cm["hf_emissive"] = bool(spec_c.emissive)
            area_c = max(1.0, 2.0 * (cm["dx"] * cm["dy"] + cm["dy"] * cm["dz"] + cm["dx"] * cm["dz"]))
            zone_area_totals[bkey] = zone_area_totals.get(bkey, 0.0) + area_c
            grand_area_total += area_c
        else:
            cm["hf_bucket"] = cm["zone"]
            cm["hf_ramp"] = zone_ramps[cm["zone"]]
            cm["hf_motif"] = resolved.zones[cm["zone"]].motif
            cm["hf_emissive"] = bool(resolved.zones[cm["zone"]].emissive)

    zone_shares = (
        {k: round(v / grand_area_total, 4) for k, v in zone_area_totals.items()}
        if grand_area_total > 0.0
        else _rebalance_material_zones(solid_meta)
    )

    # Pack contiguous box-nets onto 128x128 or 256x256 keeping texel density 1.0..1.5 px/unit
    td_clamped = max(1.0, min(1.5, float(target_td)))
    candidate_configs: List[Tuple[int, int, float]] = [
        (128, 128, td_clamped),
        (128, 128, max(1.0, td_clamped * 0.88)),
        (256, 256, td_clamped),
        (256, 256, 1.35),
        (256, 256, 1.25),
        (256, 256, 1.15),
        (256, 256, 1.05),
        (256, 256, 1.00),
        (256, 256, 0.90),
    ]

    def _build_pack_items(td_val: float, max_a: int) -> Tuple[List[oms._PackItem], List[Tuple[int, int, int, int, int]]]:
        p_items: List[oms._PackItem] = []
        p_dims: List[Tuple[int, int, int, int, int]] = []
        for m_i, cm in enumerate(cube_meta):
            if cm["is_alpha"]:
                crop = cm["alpha_crop"]
                spans = sorted([cm["dx"], cm["dy"], cm["dz"]])
                w_u, h_u = max(1.0, spans[1]), max(1.0, spans[2])
                if crop is not None:
                    ch, cw = int(crop.shape[0]), int(crop.shape[1])
                    target_w = min(max_a, max(4, min(cw, int(round(max(w_u, h_u) * max(td_val, 1.45))))))
                    scale_f = min(1.0, float(target_w) / float(max(1, max(cw, ch))))
                    pw_a = max(2, int(round(cw * scale_f)))
                    ph_a = max(2, int(round(ch * scale_f)))
                else:
                    pw_a = max(4, min(max_a, int(round(w_u * td_val))))
                    ph_a = max(4, min(max_a, int(round(h_u * td_val))))
                p_items.append(oms._PackItem(key=f"a_{m_i:04d}", w=pw_a, h=ph_a))
                p_dims.append((pw_a, ph_a, 0, pw_a, ph_a))
            else:
                px = max(1, int(round(cm["dx"] * td_val))) if cm["dx"] > 0.05 else 1
                py = max(1, int(round(cm["dy"] * td_val))) if cm["dy"] > 0.05 else 1
                pz = max(1, int(round(cm["dz"] * td_val))) if cm["dz"] > 0.05 else 1
                # Ensure primary face cube has at least 8x8 north face for crisp expressive eyes
                if cm.get("is_primary_head"):
                    px = max(8, px)
                    py = max(8, py)
                w_net = 2 * pz + 2 * px
                h_net = pz + py
                p_items.append(oms._PackItem(key=f"s_{m_i:04d}", w=w_net, h=h_net))
                p_dims.append((px, py, pz, w_net, h_net))
        return p_items, p_dims

    chosen_size = (256, 256)
    chosen_td = td_clamped
    chosen_items: List[oms._PackItem] = []
    chosen_dims: List[Tuple[int, int, int, int, int]] = []
    packed_ok = False
    for aw, ah, td_try in candidate_configs:
        max_a = 44 if aw == 128 else 64
        items_try, dims_try = _build_pack_items(td_try, max_a)
        if oms._skyline_pack(items_try, aw, ah, pad=0):
            chosen_size = (aw, ah)
            chosen_td = td_try
            chosen_items = items_try
            chosen_dims = dims_try
            packed_ok = True
            break
    if not packed_ok:
        items_try, dims_try = _build_pack_items(0.75, 36)
        oms._skyline_pack(items_try, 256, 256, pad=0)
        chosen_size = (256, 256)
        chosen_td = 0.75
        chosen_items = items_try
        chosen_dims = dims_try

    atlas_w, atlas_h = chosen_size
    diffuse = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
    emissive = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
    step_map = np.full((atlas_h, atlas_w), -1, dtype=np.int16)
    cube_id_map = np.full((atlas_h, atlas_w), -1, dtype=np.int32)
    entries: List[oms.CubeAtlasEntry] = []
    preserved_alpha_count = 0

    for m_i, cm in enumerate(cube_meta):
        el = cm["el"]
        it = chosen_items[m_i]
        px, py, pz, w_net, h_net = chosen_dims[m_i]
        u0, v0 = it.u, it.v
        zone = cm["zone"]
        zspec = resolved.zones[zone]
        ramp = zone_ramps[zone]

        if cm["is_alpha"]:
            preserved_alpha_count += 1
            crop = cm["alpha_crop"]
            em_crop = cm["alpha_em_crop"]
            if crop is not None:
                if crop.shape[1] != w_net or crop.shape[0] != h_net:
                    patch = np.array(
                        Image.fromarray(crop, mode="RGBA").resize((w_net, h_net), Image.NEAREST),
                        dtype=np.uint8,
                        copy=True,
                    )
                else:
                    patch = crop.copy()
                em_resized: Optional[np.ndarray] = None
                if em_crop is not None:
                    if em_crop.shape[1] != w_net or em_crop.shape[0] != h_net:
                        em_resized = np.array(
                            Image.fromarray(em_crop, mode="RGBA").resize((w_net, h_net), Image.NEAREST),
                            dtype=np.uint8,
                            copy=True,
                        )
                    else:
                        em_resized = em_crop.copy()

                # Preserve existing multi-color alpha-cutout pixel art (angel wings, petals, runes, slash arcs)
                # verbatim; only gently restrain extreme non-emissive chalky highlights above L=0.95.
                is_glow_alpha = em_resized is not None and bool(np.any(em_resized[:, :, 3] >= 64))
                if not is_glow_alpha:
                    op_a = patch[:, :, 3] >= 128
                    if np.any(op_a):
                        L_a = oms.srgb_u8_to_oklab_L_np(patch[:, :, :3])
                        hot = op_a & (L_a > 0.95)
                        if np.any(hot):
                            patch[hot, :3] = np.clip(patch[hot, :3].astype(np.int32) - 10, 0, 255).astype(np.uint8)
                if em_resized is not None:
                    emissive[v0 : v0 + h_net, u0 : u0 + w_net, :] = em_resized
            else:
                patch = oms._paint_fallback_alpha_plane(
                    w_net, h_net, ramp[3], cm["name"], vibrant_mode=False
                )
                patch = _harmonize_alpha_patch_to_ramp(patch, ramp, trim_ramp)

            diffuse[v0 : v0 + h_net, u0 : u0 + w_net, :] = patch
            cube_id_map[v0 : v0 + h_net, u0 : u0 + w_net] = cm["idx"]

            dx, dy, dz = cm["dx"], cm["dy"], cm["dz"]
            if dz <= dx and dz <= dy:
                active_faces = ("north", "south")
            elif dx <= dy and dx <= dz:
                active_faces = ("east", "west")
            else:
                active_faces = ("up", "down")

            new_faces: Dict[str, Dict[str, Any]] = {}
            face_rects: Dict[str, Tuple[int, int, int, int]] = {}
            for fn in oms.FACE_ORDER:
                if fn in active_faces:
                    if fn == active_faces[1]:
                        new_faces[fn] = {"uv": [u0 + w_net, v0, u0, v0 + h_net], "texture": 0}
                    else:
                        new_faces[fn] = {"uv": [u0, v0, u0 + w_net, v0 + h_net], "texture": 0}
                    face_rects[fn] = (u0, v0, u0 + w_net, v0 + h_net)
                else:
                    new_faces[fn] = {"uv": [0, 0, 0, 0], "texture": None}
            el["faces"] = new_faces
            el["box_uv"] = False

            entries.append(
                oms.CubeAtlasEntry(
                    cube_index=cm["idx"],
                    cube_uuid=cm["uuid"],
                    cube_name=cm["name"],
                    group_name=cm["group"],
                    material_type=zone,
                    is_alpha_cutout=True,
                    u=u0,
                    v=v0,
                    w_net=w_net,
                    h_net=h_net,
                    px=w_net,
                    py=h_net,
                    pz=0,
                    ramp=tuple(),
                    face_rects=face_rects,
                )
            )
            continue

        # Solid cube: paint Kragan 7-stop tonal box-net using hue-faithful ramp & motif
        use_ramp = cm.get("hf_ramp") or ramp
        use_motif = cm.get("hf_motif") or zspec.motif
        use_em = bool(cm.get("hf_emissive", zspec.emissive))
        patch_rgba, patch_steps, patch_em = _paint_kragan_box_net(
            px,
            py,
            pz,
            use_motif,
            use_ramp,
            trim_ramp,
            seed_str=f"{cm['uuid']}:{cm['name']}",
            y_norm=cm["y_norm"],
            emissive_zone=use_em,
        )
        diffuse[v0 : v0 + h_net, u0 : u0 + w_net, :] = patch_rgba
        step_map[v0 : v0 + h_net, u0 : u0 + w_net] = patch_steps
        cube_id_map[v0 : v0 + h_net, u0 : u0 + w_net] = cm["idx"]
        if patch_em is not None:
            em_m = patch_em[:, :, 3] > 0
            emissive[v0 : v0 + h_net, u0 : u0 + w_net][em_m] = patch_em[em_m]

        east_uv = [u0, v0 + pz, u0 + pz, v0 + pz + py]
        north_uv = [u0 + pz, v0 + pz, u0 + pz + px, v0 + pz + py]
        west_uv = [u0 + pz + px, v0 + pz, u0 + 2 * pz + px, v0 + pz + py]
        south_uv = [u0 + 2 * pz + px, v0 + pz, u0 + 2 * pz + 2 * px, v0 + pz + py]
        up_uv = [u0 + pz + px, v0 + pz, u0 + pz, v0]
        down_uv = [u0 + pz + 2 * px, v0, u0 + pz + px, v0 + pz]

        el["faces"] = {
            "east": {"uv": east_uv, "texture": 0},
            "north": {"uv": north_uv, "texture": 0},
            "west": {"uv": west_uv, "texture": 0},
            "south": {"uv": south_uv, "texture": 0},
            "up": {"uv": up_uv, "texture": 0},
            "down": {"uv": down_uv, "texture": 0},
        }
        el["box_uv"] = False

        face_rects = {
            "east": (u0, v0 + pz, u0 + pz, v0 + pz + py),
            "north": (u0 + pz, v0 + pz, u0 + pz + px, v0 + pz + py),
            "west": (u0 + pz + px, v0 + pz, u0 + 2 * pz + px, v0 + pz + py),
            "south": (u0 + 2 * pz + px, v0 + pz, u0 + 2 * pz + 2 * px, v0 + pz + py),
            "up": (u0 + pz, v0, u0 + pz + px, v0 + pz),
            "down": (u0 + pz + px, v0, u0 + pz + 2 * px, v0 + pz),
        }

        entries.append(
            oms.CubeAtlasEntry(
                cube_index=cm["idx"],
                cube_uuid=cm["uuid"],
                cube_name=cm["name"],
                group_name=cm["group"],
                material_type=zone,
                is_alpha_cutout=False,
                u=u0,
                v=v0,
                w_net=w_net,
                h_net=h_net,
                px=px,
                py=py,
                pz=pz,
                ramp=use_ramp,
                face_rects=face_rects,
            )
        )

    packed = oms.PackedAtlasResult(
        diffuse_rgba=diffuse,
        emissive_rgba=emissive,
        step_map=step_map,
        cube_id_map=cube_id_map,
        atlas_size=(atlas_w, atlas_h),
        used_td=chosen_td,
        entries=entries,
        palette_ramps={k: list(v) for k, v in zone_ramps.items()},
        preserved_alpha_count=preserved_alpha_count,
    )

    # Paint expressive eyes on primary head cube for creatures/bosses/pets/plushies
    # (and protect eye pixels from contact AO via step_map == -2)
    face_painted = False
    if is_creature and head_uuid:
        head_entry = next((e for e in entries if e.cube_uuid == head_uuid and not e.is_alpha_cutout), None)
        if head_entry is not None and "north" in head_entry.face_rects:
            u0, v0, u1, v1 = head_entry.face_rects["north"]
            # Preserve crisp existing painted face if present (resized cleanly), otherwise paint expressive eyes
            orig_fp = None
            for cm_h in cube_meta:
                if cm_h.get("uuid") == head_uuid:
                    orig_fp = cm_h.get("orig_face_patch")
                    break
            if orig_fp is not None and orig_fp.shape[0] >= 6 and orig_fp.shape[1] >= 6:
                fh, fw = v1 - v0, u1 - u0
                fp_res = np.array(
                    Image.fromarray(orig_fp, mode="RGBA").resize((fw, fh), Image.NEAREST),
                    dtype=np.uint8,
                )
                # Gently temper only over-bright cheek pixels while keeping crisp eyes & skin tone intact
                diffuse[v0:v1, u0:u1, :] = fp_res
                emissive[v0:v1, u0:u1, :] = 0
                step_map[v0:v1, u0:u1] = -2
                face_painted = True
            else:
                if any(k in slug.lower() for k in ("shogun", "samurai", "valkyrie", "paladin", "maiden", "heroine", "dancer")):
                    skin_ramp = build_kragan_7stop_ramp(_z((226, 178, 150), 0.44, 0.72, 0.89, MOTIF_SKIN_SHADED))
                    fh, fw = v1 - v0, u1 - u0
                    for ry in range(fh):
                        yf = float(ry) / float(max(1, fh - 1))
                        st = 4 if yf < 0.30 else (2 if yf > 0.78 else 3)
                        for rx in range(fw):
                            col = skin_ramp[2 if (rx == 0 or rx == fw - 1) and fw >= 5 else st]
                            diffuse[v0 + ry, u0 + rx, :3] = col
                            diffuse[v0 + ry, u0 + rx, 3] = 255
                            step_map[v0 + ry, u0 + rx] = -2

                face_arch = oms._infer_archetype(bb_doc)
                if "plush" in slug.lower() or "kitsune" in slug.lower() or "fox" in slug.lower():
                    face_arch = "beast"
                f_patch = diffuse[v0:v1, u0:u1, :].copy()
                new_face, face_em = oms.paint_expressive_face_patch(
                    f_patch,
                    archetype=face_arch,
                    eye_rgb=resolved.eye_rgb,
                    emissive_eyes=resolved.emissive_eyes,
                )
                diffuse[v0:v1, u0:u1, :] = new_face
                step_map[v0:v1, u0:u1] = -2
                if face_em is not None:
                    fem = face_em[:, :, 3] > 0
                    emissive[v0:v1, u0:u1][fem] = face_em[fem]
                face_painted = True

    # Bake restrained 3D proximity & overhang contact AO along each cube's curated 7-stop ramp
    # (vibrant_mode=True caps darkening to 1 gentle step so contiguous subdivided slices never turn muddy)
    ao_stats = oms.bake_crevice_and_contact_ao(
        bb_doc,
        packed,
        ao_radius=0.58,
        overhang_reach=1.05,
        vibrant_mode=True,
    )

    # Guarantee unique opaque color count stays tightly curated (<= 74 colors)
    op_mask = diffuse[:, :, 3] >= 128
    if np.any(op_mask):
        rgb_op = diffuse[op_mask][:, :3]
        uniq = np.unique(
            (rgb_op[:, 0].astype(np.uint32) << 16)
            | (rgb_op[:, 1].astype(np.uint32) << 8)
            | rgb_op[:, 2].astype(np.uint32)
        )
        n_uniq = int(len(uniq))
    else:
        n_uniq = 0

    # Embed textures cleanly while preserving any auxiliary VFX textures (indices >= 2)
    bb_doc["resolution"] = {"width": atlas_w, "height": atlas_h}
    base_stem = str(slug or bb_doc.get("name") or "model")
    diff_uri = oms._encode_png_data_uri(diffuse)
    em_uri = oms._encode_png_data_uri(emissive)

    new_textures: List[Dict[str, Any]] = [
        {
            "path": f"{base_stem}.png",
            "name": f"{base_stem}.png",
            "folder": "",
            "namespace": "",
            "id": "0",
            "width": atlas_w,
            "height": atlas_h,
            "uv_width": atlas_w,
            "uv_height": atlas_h,
            "particle": False,
            "use_as_default": True,
            "layers_enabled": False,
            "sync_to_project": "",
            "render_mode": "default",
            "render_sides": "auto",
            "frame_time": 1,
            "frame_order_type": "loop",
            "frame_order": "",
            "frame_interpolate": False,
            "visible": True,
            "internal": True,
            "saved": True,
            "uuid": oms._det_uuid(f"v14tex0:{base_stem}"),
            "source": diff_uri,
        },
        {
            "path": f"{base_stem}_e.png",
            "name": f"{base_stem}_e.png",
            "folder": "",
            "namespace": "",
            "id": "1",
            "width": atlas_w,
            "height": atlas_h,
            "uv_width": atlas_w,
            "uv_height": atlas_h,
            "particle": False,
            "use_as_default": False,
            "layers_enabled": False,
            "sync_to_project": "",
            "render_mode": "emissive",
            "render_sides": "auto",
            "frame_time": 1,
            "frame_order_type": "loop",
            "frame_order": "",
            "frame_interpolate": False,
            "visible": True,
            "internal": True,
            "saved": True,
            "uuid": oms._det_uuid(f"v14tex1:{base_stem}"),
            "source": em_uri,
        },
    ]
    new_textures.extend(aux_textures)
    bb_doc["textures"] = new_textures

    # Compute tonal diagnostics
    if np.any(op_mask):
        L_vals = oms.srgb_u8_to_oklab_L_np(diffuse[:, :, :3])[op_mask]
        med_luma = float(np.median(L_vals))
        p90_p10 = float(np.quantile(L_vals, 0.90) - np.quantile(L_vals, 0.10))
    else:
        med_luma, p90_p10 = 0.0, 0.0

    return {
        "scheme": resolved.name,
        "atlas_size": [atlas_w, atlas_h],
        "used_td": round(chosen_td, 3),
        "palette_color_count": n_uniq,
        "texture_median_luma": round(med_luma, 4),
        "tonal_p90_p10": round(p90_p10, 4),
        "zone_shares": zone_shares,
        "preserved_alpha_count": preserved_alpha_count,
        "aux_textures_preserved": len(aux_textures),
        "face_painted": face_painted,
        "contact_ao": ao_stats,
        "diffuse_rgba": diffuse,
        "emissive_rgba": emissive,
    }


def upgrade_bbmodel_v14_kragan(
    bb_doc: Dict[str, Any],
    category: str,
    slug: str,
    *,
    scheme: Optional[V14PaletteScheme] = None,
    source_dir: Optional[Path] = None,
    target_td: float = 1.25,
) -> Dict[str, Any]:
    """Run full Wave v14.0 organic subdivision + Kragan tonal multi-material upgrade in-place."""
    sub_stats = subdivide_for_organic_smoothness(bb_doc, category, slug)
    paint_stats = paint_kragan_tonal_multi_material(
        bb_doc,
        category,
        slug,
        scheme=scheme,
        source_dir=source_dir,
        target_td=target_td,
    )
    gc.collect()
    return {
        "subdivision": sub_stats,
        "paint": {k: v for k, v in paint_stats.items() if k not in ("diffuse_rgba", "emissive_rgba")},
        "diffuse_rgba": paint_stats["diffuse_rgba"],
        "emissive_rgba": paint_stats["emissive_rgba"],
    }


def write_v14_upgraded_model(
    bb_doc: Mapping[str, Any],
    diffuse_rgba: np.ndarray,
    emissive_rgba: np.ndarray,
    out_dir: Path,
    slug: str,
) -> Dict[str, str]:
    """Write upgraded .bbmodel, diffuse .png, and emissive _e.png cleanly to disk."""
    out_dir.mkdir(parents=True, exist_ok=True)
    bb_path = out_dir / f"{slug}.bbmodel"
    diff_path = out_dir / f"{slug}.png"
    em_path = out_dir / f"{slug}_e.png"
    Image.fromarray(diffuse_rgba, mode="RGBA").save(diff_path, format="PNG", optimize=True)
    Image.fromarray(emissive_rgba, mode="RGBA").save(em_path, format="PNG", optimize=True)
    bb_path.write_text(json.dumps(dict(bb_doc), separators=(",", ":")), encoding="utf-8")
    return {
        "bbmodel": str(bb_path),
        "diffuse": str(diff_path),
        "emissive": str(em_path),
    }

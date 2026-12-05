#!/usr/bin/env python3
"""Wave v6.7b Hybrid 3D-Pixel + Articulated Skeleton Rig Studio.

Unites greedy 3D-pixel sculpted sub-assemblies (omni_voxel_sculptor.VoxelCanvas
+ greedy_decompose_voxels + continuous 3D Voxel AO) with articulated ball-and-socket
Blockbench skeletons, positive inflate armor/cloth trims, double-sided 0.05v RGBA
alpha-cutout planes, and smooth multi-bone Catmull-Rom animations in one unified
atlas and .bbmodel pipeline.

Four flagship hybrid rigs:
  1. kitsune_miko_guardian_hybrid     (Shrine Maiden Boss / NPC Companion)
  2. oni_shogun_overlord_hybrid       (Armored Samurai Warlord Boss)
  3. astral_archmage_sanctum_hybrid   (Floating Mystic Spellcaster / Shrine)
  4. starlight_fairy_companion_hybrid (Chibi Cosmetic Pet / Companion)
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as obs
import omni_corpus
import omni_model_judge as model_judge
import omni_pixelpack as pp
import omni_voxel_sculptor as ovs


NAMESPACE = obs.NAMESPACE

DEFAULT_STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v67_hybrid"
)


# ---------------------------------------------------------------------------
# Hybrid Material Palette (Oklab 8-stop ramps)
# ---------------------------------------------------------------------------
# Format: (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain)

HYBRID_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    # 1. Kitsune Miko Guardian
    "miko_porcelain": ("#FFFDF9", False, False, "snow_fur", "borderless", "fur_tuft"),
    "miko_silk_white": ("#FCF9F4", False, False, "snow_fur", "borderless", "cloth_weave"),
    "miko_vermilion": ("#F05A54", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "miko_crimson_dark": ("#C83A44", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "miko_gold": ("#F2BD3A", True, False, "metal_bright", "borderless", "metal_brushed"),
    "miko_hair_ink": ("#22263C", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "ofuda_cyan_glow": ("#2CE0F5", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "ofuda_paper": ("#F2EBDC", False, False, "ivory_light", "borderless", "cloth_weave"),
    "naginata_shaft": ("#4A2622", False, False, "wood_organic", "borderless", "wood_plank"),
    # 2. Oni Shogun Overlord
    "shogun_lacquer": ("#212966", True, False, "metal_dark", "borderless", "metal_brushed"),
    "shogun_iron": ("#384282", True, False, "metal_dark", "borderless", "metal_brushed"),
    "shogun_crimson": ("#EE2638", True, False, "cloth_vibrant", "borderless", "metal_brushed"),
    "shogun_gold": ("#FBC434", True, False, "metal_bright", "borderless", "metal_brushed"),
    "shogun_horn_ivory": ("#EFE4CA", False, False, "ivory_light", "borderless", "stone_chisel"),
    "shogun_flame_glow": ("#FF5A26", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "shogun_ember_gold": ("#FFBA2E", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "shogun_banner_cloth": ("#B81E2B", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    # 3. Astral Archmage Sanctum
    "astral_indigo": ("#262E68", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "astral_royal_blue": ("#3A4AA0", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "astral_gold": ("#F2BE3C", True, False, "metal_bright", "borderless", "metal_brushed"),
    "astral_cyan_glow": ("#32D8FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "astral_star_glow": ("#FFD644", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "grimoire_leather": ("#4A2C5E", False, False, "warm_fur", "borderless", "cloth_weave"),
    "grimoire_page": ("#F1E6CC", False, False, "ivory_light", "borderless", "cloth_weave"),
    "owl_feather_indigo": ("#34427D", False, False, "cloth_vibrant", "borderless", "feather_barb"),
    "owl_belly_cream": ("#EFE9DB", False, False, "snow_fur", "borderless", "fur_tuft"),
    "owl_eye_gold": ("#FFB824", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    # 4. Starlight Fairy Companion
    "fairy_skin_peach": ("#F7CEB8", False, False, "organic_skin", "borderless", "fur_tuft"),
    "fairy_blush": ("#F796AE", False, False, "organic_skin", "borderless", "fur_tuft"),
    "fairy_hair_lavender": ("#B892F8", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "fairy_hair_deep": ("#7A54C8", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "fairy_eye_sapphire": ("#0D1230", False, False, "metal_dark", "borderless", "crystal_facet"),
    "fairy_lash_ink": ("#0A0D1E", False, False, "metal_dark", "borderless", "stone_chisel"),
    "fairy_dress_aqua": ("#54C8F2", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "fairy_petal_rose": ("#F48AC4", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "fairy_wing_cyan": ("#68E4FA", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "fairy_wing_lavender": ("#C89CFF", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "fairy_gold": ("#F7C848", True, False, "metal_bright", "borderless", "metal_brushed"),
    "fairy_star_glow": ("#FFE45E", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "fairy_spark_cyan": ("#4EE8FF", False, True, "emissive_vivid", "borderless", "energy_pulse"),
}

BRIGHT_WHITE_MATS: frozenset[str] = frozenset(
    {
        "porcelain_white",
        "snow_plush",
        "snow_fur",
        "cream_belly",
        "arctic_fur",
        "fox_cream",
        "seraph_feather",
        "white_feather",
        "miko_porcelain",
        "miko_silk_white",
        "owl_belly_cream",
        "ofuda_paper",
        "grimoire_page",
    }
)


@dataclass(frozen=True)
class HybridAssetSpec:
    asset_id: str
    title: str
    archetype: str
    action_clip: str
    action_label: str
    default_yaw: float = 34.0
    default_pitch: float = 15.0
    default_backdrop: str = "auto"
    prompt_hints: str = ""


HYBRID_V67_CATALOG: Dict[str, HybridAssetSpec] = {
    "kitsune_miko_guardian_hybrid": HybridAssetSpec(
        asset_id="kitsune_miko_guardian_hybrid",
        title="Kitsune Miko Guardian Hybrid",
        archetype="biped_boss",
        action_clip="attack",
        action_label="spirit_naginata_slash",
        default_yaw=32.0,
        default_pitch=14.0,
        default_backdrop="auto",
        prompt_hints=(
            "shrine maiden guardian boss porcelain kitsune fox mask vermilion white hakama "
            "naginata polearm glowing cyan ofuda talismans spirit slash"
        ),
    ),
    "oni_shogun_overlord_hybrid": HybridAssetSpec(
        asset_id="oni_shogun_overlord_hybrid",
        title="Oni Shogun Overlord Hybrid",
        archetype="biped_boss",
        action_clip="attack",
        action_label="dual_odachi_cross_slash",
        default_yaw=34.0,
        default_pitch=14.0,
        default_backdrop="auto",
        prompt_hints=(
            "armored samurai shogun overlord boss horned crimson gold oni mask kabuto "
            "dual katana odachi sode pauldrons kusazuri tassets sashimono banner flame slash"
        ),
    ),
    "astral_archmage_sanctum_hybrid": HybridAssetSpec(
        asset_id="astral_archmage_sanctum_hybrid",
        title="Astral Archmage Sanctum Hybrid",
        archetype="wraith",
        action_clip="attack",
        action_label="arcane_sigil_cast",
        default_yaw=30.0,
        default_pitch=14.0,
        default_backdrop="auto",
        prompt_hints=(
            "floating mystic astral archmage spellcaster royal indigo gold starlight cloak "
            "arcane lantern staff levitating rune grimoire astral owl familiar star sigil"
        ),
    ),
    "starlight_fairy_companion_hybrid": HybridAssetSpec(
        asset_id="starlight_fairy_companion_hybrid",
        title="Starlight Fairy Companion Hybrid",
        archetype="wraith",
        action_clip="action",
        action_label="starburst_flutter",
        default_yaw=28.0,
        default_pitch=15.0,
        default_backdrop="auto",
        prompt_hints=(
            "cute chibi starlight fairy companion pet big eyes twin hair buns golden tiara "
            "star wand iridescent butterfly wings starburst ribbon"
        ),
    ),
}


# ---------------------------------------------------------------------------
# Custom Hybrid RGBA Alpha-Cutout Silhouettes
# ---------------------------------------------------------------------------

HYBRID_CUTOUT_PROFILES: frozenset[str] = frozenset(
    {
        "ofuda_talisman",
        "shrine_sleeve_ribbon",
        "sashimono_banner",
        "arcane_star_sigil",
        "butterfly_wing_upper",
        "butterfly_wing_lower",
        "owl_wing_feathers",
        "starburst_ribbon",
    }
)


def paint_hybrid_cutout_mask(
    atlas: np.ndarray,
    emissive_atlas: np.ndarray,
    uv: Tuple[int, int, int, int],
    profile: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
    seed: int = 0,
    force_emissive: bool = False,
    flip_u: bool = False,
    flip_v: bool = False,
    emissive_tip: bool = False,
) -> None:
    """Paint high-craft bespoke RGBA alpha-cutout planes for Wave v6.7b hybrid rigs."""
    u1, v1, u2, v2 = uv
    fw = max(1, u2 - u1)
    fh = max(1, v2 - v1)
    n_r = len(ramp)
    acc_max = len(accent_ramp) - 1
    gem_max = len(gem_ramp) - 1
    prof = str(profile or "").strip().lower()

    def pick_r(r: Sequence[Tuple[int, int, int]], idx_f: float, lo: float = 0.0) -> Tuple[int, int, int]:
        return r[int(round(pp.clamp(idx_f, lo, float(len(r) - 1))))]

    atlas[v1:v2, u1:u2, :] = 0
    emissive_atlas[v1:v2, u1:u2, :] = 0

    opaque_count = 0
    for ly in range(fh):
        v_raw = (ly + 0.5) / float(fh)
        v = (1.0 - v_raw) if flip_v else v_raw
        for lx in range(fw):
            u_raw = (lx + 0.5) / float(fw)
            u = (1.0 - u_raw) if flip_u else u_raw
            hval = ((lx * 37 + ly * 91 + seed * 17) & 15) / 15.0 - 0.5

            inside = False
            col = ramp[min(4, n_r - 1)]
            is_glow = force_emissive

            if prof == "ofuda_talisman":
                # Rectangular shrine talisman with slightly notched corners, glowing cyan rim,
                # vermilion shrine stamp at top, and central calligraphy strokes.
                margin_u = 0.08
                margin_v = 0.05
                corner_cut = (abs(u - 0.5) > 0.36 and (v < 0.11 or v > 0.89))
                if margin_u <= u <= 1.0 - margin_u and margin_v <= v <= 1.0 - margin_v and not corner_cut:
                    inside = True
                    near_edge = (
                        u < margin_u + 0.10
                        or u > 1.0 - margin_u - 0.10
                        or v < margin_v + 0.07
                        or v > 1.0 - margin_v - 0.07
                    )
                    if near_edge:
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True
                    elif 0.16 <= v <= 0.30 and 0.34 <= u <= 0.66:
                        # Vermilion shrine seal stamp
                        col = (218, 44, 42)
                        is_glow = False
                    elif 0.35 <= v <= 0.84 and (
                        abs(u - 0.50) <= 0.08
                        or (abs(u - 0.50) <= 0.24 and (int(v * 14.0) % 2 == 0))
                    ):
                        # Mystical glowing cyan brush calligraphy
                        col = gem_ramp[min(gem_max, max(0, gem_max - 2))]
                        is_glow = True
                    else:
                        stop = 5.4 - 0.8 * v + hval * 0.35
                        col = pick_r(ramp, stop, lo=2.0)
                        is_glow = False

            elif prof == "shrine_sleeve_ribbon":
                # Flowing flared shrine sleeve / hair ribbon with scalloped swallowtail hem & gold border.
                sway = 0.08 * math.sin(v * math.pi * 1.4)
                half_w = 0.44 - 0.10 * (v ** 1.3)
                notch = 0.14 * (1.0 - min(1.0, abs(u - 0.5) / 0.26))
                hem_v = 0.96 - notch
                if abs(u - (0.50 + sway)) <= half_w and v <= hem_v:
                    inside = True
                    edge_d = half_w - abs(u - (0.50 + sway))
                    hem_d = hem_v - v
                    if edge_d < 0.085 or hem_d < 0.08:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = False
                    elif hem_d < 0.17 and emissive_tip:
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True
                    else:
                        fold = 0.55 * math.sin((u * 3.0 + v * 0.6) * math.pi)
                        stop = 4.6 - 1.1 * v + fold + hval * 0.35
                        col = pick_r(ramp, stop, lo=1.2)

            elif prof == "sashimono_banner":
                # Tall samurai war-banner with top pole sleeve, lacquered gold borders,
                # circular imperial gold mon crest in upper half, and notched swallowtail bottom.
                sway = 0.05 * math.sin(v * math.pi * 2.0)
                hw = 0.45
                notch = 0.12 * (1.0 - min(1.0, abs(u - 0.5) / 0.24))
                hem_v = 0.97 - notch
                if abs(u - (0.50 + sway)) <= hw and 0.02 <= v <= hem_v:
                    inside = True
                    edge_u = hw - abs(u - (0.50 + sway))
                    du = (u - (0.50 + sway)) / 0.30
                    dv = (v - 0.36) / 0.16
                    r_mon = math.hypot(du, dv)
                    if edge_u < 0.09 or v < 0.08 or (hem_v - v) < 0.08:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = False
                    elif 0.58 <= r_mon <= 0.98 or r_mon <= 0.30:
                        # Imperial ring-and-dot clan mon emblem
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = emissive_tip and r_mon <= 0.30
                    elif 0.60 <= v <= 0.80 and abs(u - (0.50 + sway)) <= 0.11:
                        # Vertical glowing flame kanji accent
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True
                    else:
                        pleat = 0.45 * math.sin((u * 4.0 - v * 0.8) * math.pi)
                        stop = 4.2 - 1.0 * v + pleat + hval * 0.35
                        col = pick_r(ramp, stop, lo=1.0)

            elif prof == "arcane_star_sigil":
                # Expanding radial 8-pointed celestial magic circle with twin rune rings.
                dx = (u - 0.5) * 2.0
                dy = (v - 0.5) * 2.0
                r = math.hypot(dx, dy)
                ang = math.atan2(dy, dx)
                star8 = 0.52 + 0.38 * (abs(math.cos(4.0 * ang)) ** 1.45)
                in_outer_ring = 0.80 <= r <= 0.94
                in_inner_ring = 0.36 <= r <= 0.45
                in_star = r <= star8 and abs(math.sin(4.0 * ang)) < 0.20
                in_core = r <= 0.17
                if in_outer_ring or in_inner_ring or in_star or in_core:
                    inside = True
                    if in_core or (in_star and r > 0.64):
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    elif in_outer_ring:
                        rune_tick = (int((ang + math.pi) * 6.0) % 2 == 0)
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))] if rune_tick else accent_ramp[min(5, acc_max)]
                        is_glow = rune_tick
                    else:
                        col = pick_r(ramp, 5.0 - 1.2 * r + hval * 0.3, lo=2.0)
                        is_glow = emissive_tip and in_inner_ring

            elif prof == "butterfly_wing_upper":
                # Lush curved Monarch/Morpho butterfly forewing (attached at u=0 near v=0.68,
                # sweeping dramatically up and out to a rounded apex lobe at (u=0.82, v=0.22)).
                # Parametric rounded butterfly forewing lobe via 2 overlapping smooth ellipses + scalloped outer edge.
                e_top = ((u - 0.56) / 0.44) ** 2 + ((v - 0.34) / 0.31) ** 2
                e_mid = ((u - 0.42) / 0.44) ** 2 + ((v - 0.58) / 0.30) ** 2
                e_root = ((u - 0.14) / 0.18) ** 2 + ((v - 0.62) / 0.24) ** 2
                scallop = 0.05 * math.sin(v * math.pi * 6.0) if u > 0.62 else 0.0
                d_shape = min(e_top, e_mid, e_root) + scallop
                if d_shape <= 1.0 and u >= 0.02 and v >= 0.03 and v <= 0.96:
                    inside = True
                    is_border = d_shape >= 0.80
                    # Delicate radiating stained-glass butterfly wing veins from root (u=0, v=0.64)
                    ang = math.atan2((v - 0.64), max(0.04, u + 0.03))
                    vein_ray = abs(math.sin(ang * 5.2))
                    cross_vein = abs(math.hypot((u - 0.05) * 1.1, (v - 0.62) * 1.1) - 0.54) < 0.035
                    is_vein = (vein_ray < 0.11 and u > 0.12) or cross_vein
                    # Luminous starlight eyespots inside outer wing cells
                    spot1 = math.hypot((u - 0.74) / 0.085, (v - 0.28) / 0.095) <= 1.0
                    spot2 = math.hypot((u - 0.68) / 0.070, (v - 0.54) / 0.080) <= 1.0
                    spot3 = math.hypot((u - 0.52) / 0.055, (v - 0.24) / 0.065) <= 1.0
                    if spot1 or spot2 or spot3:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    elif is_border:
                        # Deep royal gold & violet wing margin with tiny jewel dots
                        dot = ((int(v * 14.0) + int(u * 10.0)) % 3 == 0) and u > 0.68
                        col = accent_ramp[min(6, acc_max)] if dot else ramp[min(1, n_r - 1)]
                        is_glow = False
                    elif is_vein:
                        col = accent_ramp[min(5, acc_max)]
                        is_glow = False
                    else:
                        # Iridescent cyan-to-lavender-to-rose stained-glass gradient
                        blend = pp.clamp(0.40 * u + 0.60 * v, 0.0, 1.0)
                        c_a = pick_r(ramp, 5.5 - 1.5 * v + hval * 0.35, lo=2.0)
                        c_b = pick_r(gem_ramp, 4.9 - 1.1 * u + hval * 0.35, lo=2.0)
                        col = (
                            int(round(c_a[0] * (1.0 - 0.42 * blend) + c_b[0] * (0.42 * blend))),
                            int(round(c_a[1] * (1.0 - 0.42 * blend) + c_b[1] * (0.42 * blend))),
                            int(round(c_a[2] * (1.0 - 0.42 * blend) + c_b[2] * (0.42 * blend))),
                        )
                        is_glow = False

            elif prof == "butterfly_wing_lower":
                # Rounded scalloped swallowtail fairy hindwing (attached at u=0 near v=0.28).
                e_body = ((u - 0.44) / 0.44) ** 2 + ((v - 0.42) / 0.36) ** 2
                e_tail = ((u - 0.54) / 0.16) ** 2 + ((v - 0.78) / 0.21) ** 2
                e_root = ((u - 0.16) / 0.20) ** 2 + ((v - 0.32) / 0.22) ** 2
                scallop = 0.05 * math.sin(u * math.pi * 6.0) if v > 0.55 else 0.0
                d_shape = min(e_body, e_tail, e_root) + scallop
                if d_shape <= 1.0 and u >= 0.02 and v >= 0.04 and v <= 0.97:
                    inside = True
                    is_border = d_shape >= 0.80
                    ang = math.atan2((v - 0.24), max(0.04, u + 0.03))
                    is_vein = (abs(math.sin(ang * 4.5)) < 0.12) and u > 0.10
                    spot = math.hypot((u - 0.50) / 0.09, (v - 0.48) / 0.10) <= 1.0
                    if spot:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    elif is_border:
                        col = ramp[min(1, n_r - 1)]
                        is_glow = False
                    elif is_vein:
                        col = accent_ramp[min(5, acc_max)]
                        is_glow = False
                    else:
                        stop = 5.4 - 1.5 * v + 0.4 * u + hval * 0.35
                        col = pick_r(ramp, stop, lo=2.0)
                        is_glow = False

            elif prof == "owl_wing_feathers":
                # Layered curved astral owl wing with serrated primary feather tips & gold star flecks.
                top_env = 0.06 + 0.18 * (u ** 1.5)
                serration = 0.11 * abs(math.sin(u * math.pi * 4.0))
                bot_env = 0.88 - 0.16 * ((1.0 - u) ** 1.4) + serration
                if 0.02 <= u <= 0.97 and top_env <= v <= min(0.98, bot_env):
                    inside = True
                    d_bot = min(0.98, bot_env) - v
                    if d_bot < 0.12 and emissive_tip:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    elif ((lx + ly * 2) % 7 == 0) and v > 0.25 and v < 0.78:
                        # Starry speckle dot on astral owl plumage
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    else:
                        barb = 0.45 if ((lx + ly) % 2 == 0) else -0.35
                        stop = 4.9 - 1.5 * v + barb + hval * 0.3
                        col = pick_r(ramp, stop, lo=1.2)

            elif prof == "starburst_ribbon":
                # Sleek tapered crescent fairy starlight ribbon with 4-point star sparkles.
                cx = 0.50
                cy = 0.68
                r = math.hypot((u - cx) * 1.05, (v - cy) * 1.25)
                ang = math.atan2(v - cy, u - cx)
                taper = math.sin(pp.clamp((-ang - 0.20) / 2.74, 0.0, 1.0) * math.pi)
                band_w = 0.14 * taper + 0.03
                in_arc = (-2.94 <= ang <= -0.20) and (abs(r - 0.62) <= band_w)
                s1 = (abs(u - 0.22) + abs(v - 0.24)) <= 0.10
                s2 = (abs(u - 0.78) + abs(v - 0.22)) <= 0.10
                s3 = (abs(u - 0.50) + abs(v - 0.12)) <= 0.08
                if in_arc or s1 or s2 or s3:
                    inside = True
                    if s1 or s2 or s3 or abs(r - 0.62) < 0.045:
                        col = accent_ramp[min(6, acc_max)]
                        is_glow = True
                    else:
                        col = gem_ramp[min(gem_max, max(0, gem_max - 1))]
                        is_glow = True

            if inside:
                opaque_count += 1
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                if is_glow:
                    em_col = (
                        int(round(col[0] * 0.90)),
                        int(round(col[1] * 0.90)),
                        int(round(col[2] * 0.90)),
                    )
                    emissive_atlas[v1 + ly, u1 + lx, :3] = em_col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    if opaque_count == 0:
        cx = fw // 2
        cy = fh // 2
        atlas[v1 + cy, u1 + cx, :3] = ramp[min(4, n_r - 1)]
        atlas[v1 + cy, u1 + cx, 3] = 255


def paint_hybrid_detail(
    set_px: Callable[[int, int, Tuple[int, int, int], bool], None],
    face_name: str,
    fw: int,
    fh: int,
    detail: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
) -> None:
    """Paint specialized surface embroidery, armor lacing, and hooded eyes on hybrid rigs."""
    g_hi = gem_ramp[-1]
    g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
    a_hi = accent_ramp[min(6, len(accent_ramp) - 1)]
    a_mid = accent_ramp[min(4, len(accent_ramp) - 1)]
    dark = ramp[0]
    shade = ramp[min(2, len(ramp) - 1)]
    mid = ramp[min(3, len(ramp) - 1)]
    hi = ramp[min(5, len(ramp) - 1)]

    if detail == "miko_hakama":
        if face_name in ("north", "south", "east", "west") and fw >= 4 and fh >= 4:
            # Vertical pleated hakama folds + golden hem embroidery
            for lx in range(1, fw - 1, 2):
                for ly in range(1, fh - 2):
                    set_px(lx, ly, shade, False)
            for lx in range(0, fw):
                set_px(lx, fh - 2, a_hi, False)
                if lx % 2 == 0 and fh >= 5:
                    set_px(lx, fh - 3, a_mid, False)
    elif detail == "shogun_lacquer":
        if face_name in ("north", "south", "east", "west") and fw >= 4 and fh >= 4:
            # Crisp horizontal Japanese kozane lamellar lacquer bands + continuous crimson silk odoshi rows (zero 1px moire)
            crimson_lace = (228, 34, 48)
            crimson_hi = (244, 62, 68)
            for ly in range(1, fh - 1):
                band = (ly - 1) % 4
                if band == 0:
                    # Top specular bevel ridge of each obsidian lacquer lamel row
                    for lx in range(1, fw - 1):
                        set_px(lx, ly, hi if (lx > 1 and lx < fw - 2) else mid, False)
                elif band == 1:
                    # Deep glossy obsidian lacquer plate body
                    for lx in range(1, fw - 1):
                        set_px(lx, ly, dark, False)
                elif band == 2:
                    # Continuous saturated crimson silk odoshi cord lacing row
                    for lx in range(1, fw - 1):
                        set_px(lx, ly, crimson_hi if (lx == fw // 2) else crimson_lace, False)
                else:
                    # Recessed shadow groove between lamellar tiers
                    for lx in range(1, fw - 1):
                        set_px(lx, ly, shade, False)
            # Corner gilded armor rivets
            set_px(1, 1, a_hi, False)
            set_px(fw - 2, 1, a_hi, False)
            set_px(1, fh - 2, a_hi, False)
            set_px(fw - 2, fh - 2, a_hi, False)
    elif detail == "archmage_robe":
        if face_name in ("north", "south", "east", "west") and fw >= 4 and fh >= 4:
            # Golden constellation embroidery + glowing cyan arcane hem rune
            for lx in range(0, fw):
                set_px(lx, fh - 2, a_hi, False)
            cx = fw // 2
            for ly in range(2, fh - 2, 3):
                set_px(cx, ly, g_hi, True)
                if cx - 1 >= 1 and ly + 1 < fh - 2:
                    set_px(cx - 1, ly + 1, a_mid, False)
                if cx + 1 < fw - 1 and ly + 1 < fh - 2:
                    set_px(cx + 1, ly + 1, a_mid, False)
    elif detail == "archmage_hood_face":
        if face_name == "north" and fw >= 6 and fh >= 6:
            # Deep shadowed mystic hood interior with twin glowing cyan eyes + 1px white catchlights
            for ly in range(1, fh - 1):
                for lx in range(1, fw - 1):
                    set_px(lx, ly, (14, 16, 34), False)
            ey = max(2, fh // 2 - 1)
            lx_e = max(1, fw // 4)
            rx_e = min(fw - 3, fw - 1 - fw // 4 - 1)
            # Left eye
            set_px(lx_e, ey, (255, 255, 255), False)
            set_px(lx_e + 1, ey, g_hi, True)
            if ey + 1 < fh - 1:
                set_px(lx_e, ey + 1, g_hi, True)
                set_px(lx_e + 1, ey + 1, g_mid, True)
            # Right eye
            set_px(rx_e, ey, (255, 255, 255), False)
            set_px(rx_e + 1, ey, g_hi, True)
            if ey + 1 < fh - 1:
                set_px(rx_e, ey + 1, g_hi, True)
                set_px(rx_e + 1, ey + 1, g_mid, True)
            # Golden hood trim edge
            for lx in range(fw):
                set_px(lx, 0, a_hi, False)
            for ly in range(fh):
                set_px(0, ly, a_hi, False)
                set_px(fw - 1, ly, a_hi, False)
    elif detail == "fairy_bodice":
        if face_name in ("north", "south") and fw >= 4 and fh >= 4:
            # Delicate golden corset ribbon lacing + glowing star brooch at collar
            cx = fw // 2
            set_px(cx, 1, g_hi, True)
            for ly in range(2, fh - 1):
                if cx - 1 >= 1:
                    set_px(cx - 1, ly, a_hi if ly % 2 == 0 else a_mid, False)
                if cx + 1 < fw - 1:
                    set_px(cx + 1, ly, a_hi if ly % 2 == 0 else a_mid, False)


# ---------------------------------------------------------------------------
# HybridStudioAssembler: Unifies Greedy 3D-Pixel + Articulated Skeletons
# ---------------------------------------------------------------------------


@dataclass
class _HybridVoxelMeta:
    cuboid: ovs.GreedyCuboid
    canvas: ovs.VoxelCanvas
    texels_per_voxel: int
    voxel_scale: float
    bone_name: str
    group_name: str


class HybridStudioAssembler(obs.StudioAssembler):
    """Unified Blockbench assembler mixing greedy 3D-pixel sculpts with articulated rigs.

    All three paradigms share ONE compact, 1px-gutter-padded square texture atlas at a
    consistent texel density (`px_per_voxel`):
      1. Greedy-decomposed 3D-pixel voxel sub-assemblies with continuous 3D Voxel AO,
         global directional shading, and 1px sub-voxel specular texel highlights.
      2. Articulated ball-and-socket skeleton cubes + concentric positive-inflate trims.
      3. Double-sided 0.05v RGBA alpha-cutout planes (wings, sleeves, banners, charms, VFX).
    """

    def __init__(
        self,
        model_name: str,
        accent_material: str = "miko_gold",
        gem_material: str = "ofuda_cyan_glow",
        palette_override: Optional[Mapping[str, str]] = None,
        px_per_voxel: float = 2.0,
        uv_padding: int = 1,
        force_square_atlas: bool = True,
    ) -> None:
        super().__init__(
            model_name=model_name,
            accent_material=accent_material,
            gem_material=gem_material,
            palette_override=palette_override,
            force_square_atlas=force_square_atlas,
            uv_padding=max(1, int(uv_padding)),
            use_physics_anim=False,
        )
        self.px_per_voxel = max(1.0, float(px_per_voxel))
        self._voxel_meta_by_uuid: Dict[str, _HybridVoxelMeta] = {}
        self.hybrid_voxel_cuboids: int = 0
        self.hybrid_sculpt_groups: Dict[str, int] = {}

    def _build_studio_ramps(
        self,
    ) -> Tuple[
        Dict[str, List[Tuple[int, int, int]]],
        set[str],
        Dict[str, Tuple[str, str]],
    ]:
        ramps, emissive_set, surface_meta = super()._build_studio_ramps()
        merged_extra: Dict[str, Tuple[str, bool, bool, str, str, str]] = {}
        merged_extra.update(ovs.VOXEL_MATERIAL_DEFS)
        merged_extra.update(HYBRID_MATERIAL_DEFS)
        for mat_name, (hex_col, metallic, emissive, surface_mode, border_mode, surface_grain) in merged_extra.items():
            eff_hex = self.palette_override.get(mat_name, hex_col)
            ramp = self.engine.build_voxel_ramp_8(
                eff_hex,
                metallic=metallic,
                emissive=emissive,
                surface_mode=surface_mode,
            )
            if emissive:
                tuned: List[Tuple[int, int, int]] = []
                for idx, rgb in enumerate(ramp):
                    lv, cv, hv = pp.rgb_to_oklch(rgb)
                    if idx >= 5:
                        lv = min(lv, 0.84)
                        cv = max(cv, 0.135)
                    tuned.append(pp.clip_oklch_to_srgb(lv, cv, hv))
                ramp = tuned
                emissive_set.add(mat_name)
            ramps[mat_name] = ramp
            surface_meta[mat_name] = (border_mode, surface_grain)
        return ramps, emissive_set, surface_meta

    def add_voxel_sculpt(
        self,
        bone_name: str,
        group_prefix: str,
        canvas: ovs.VoxelCanvas,
        anchor_bb: Sequence[float],
        *,
        voxel_scale: float = 0.5,
        pivot_voxel: Optional[Sequence[float]] = None,
        texels_per_voxel: Optional[int] = None,
    ) -> List[str]:
        """Decompose a 3D VoxelCanvas via exact greedy meshing and mount it onto an articulated bone.

        Maps voxel coordinates `pivot_voxel` (defaulting to canvas bottom-center `(W/2, 0, D/2)`)
        to `anchor_bb` in Blockbench world space at scale `voxel_scale`.
        """
        cuboids = ovs.greedy_decompose_voxels(canvas)
        if not cuboids:
            return []
        if pivot_voxel is None:
            pvx, pvy, pvz = 0.5 * canvas.width, 0.0, 0.5 * canvas.depth
        else:
            pvx, pvy, pvz = float(pivot_voxel[0]), float(pivot_voxel[1]), float(pivot_voxel[2])

        ax, ay, az = float(anchor_bb[0]), float(anchor_bb[1]), float(anchor_bb[2])
        sc = float(voxel_scale)
        tpv = (
            max(1, int(texels_per_voxel))
            if texels_per_voxel is not None
            else max(1, int(round(self.px_per_voxel * sc)))
        )

        uuids: List[str] = []
        for idx, cub in enumerate(cuboids):
            f_xyz = [
                round(ax + (cub.x0 - pvx) * sc, 4),
                round(ay + (cub.y0 - pvy) * sc, 4),
                round(az + (cub.z0 - pvz) * sc, 4),
            ]
            t_xyz = [
                round(ax + (cub.x1 - pvx) * sc, 4),
                round(ay + (cub.y1 - pvy) * sc, 4),
                round(az + (cub.z1 - pvz) * sc, 4),
            ]
            uid = self.add_cube(
                bone_name,
                f"{group_prefix}_v{idx:02d}",
                f_xyz,
                t_xyz,
                material=cub.material,
                detail="plain",
            )
            self._voxel_meta_by_uuid[uid] = _HybridVoxelMeta(
                cuboid=cub,
                canvas=canvas,
                texels_per_voxel=tpv,
                voxel_scale=sc,
                bone_name=bone_name,
                group_name=group_prefix,
            )
            uuids.append(uid)

        self.hybrid_voxel_cuboids += len(uuids)
        self.hybrid_sculpt_groups[group_prefix] = self.hybrid_sculpt_groups.get(group_prefix, 0) + len(uuids)
        return uuids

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
        outline_col: Optional[Tuple[int, int, int]] = None,
        border_mode: str = "auto",
        surface_grain: str = "auto",
    ) -> None:
        hybrid_details = {
            "miko_hakama",
            "shogun_lacquer",
            "archmage_robe",
            "archmage_hood_face",
            "fairy_bodice",
        }
        base_detail = "plain" if detail in hybrid_details else detail
        super()._paint_studio_detail(
            atlas=atlas,
            emissive_atlas=emissive_atlas,
            uv=uv,
            face_name=face_name,
            ramp=ramp,
            accent_ramp=accent_ramp,
            gem_ramp=gem_ramp,
            detail=base_detail,
            seed=seed,
            force_emissive=force_emissive,
            outline_col=outline_col,
            border_mode=border_mode,
            surface_grain=surface_grain,
        )
        if detail not in hybrid_details:
            return
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        if fw <= 0 or fh <= 0:
            return

        def set_px(lx: int, ly: int, rgb: Tuple[int, int, int], glow: bool = False) -> None:
            if 0 <= lx < fw and 0 <= ly < fh:
                atlas[v1 + ly, u1 + lx, :3] = rgb
                atlas[v1 + ly, u1 + lx, 3] = 255
                if glow:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = rgb
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

        paint_hybrid_detail(set_px, face_name, fw, fh, detail, ramp, accent_ramp, gem_ramp)

    def _paint_hybrid_voxel_face(
        self,
        atlas: np.ndarray,
        emissive_atlas: np.ndarray,
        uv: Tuple[int, int, int, int],
        face_name: str,
        ramp: List[Tuple[int, int, int]],
        meta: _HybridVoxelMeta,
        force_emissive: bool,
        surface_grain: str,
        is_bright_white: bool,
    ) -> None:
        """Continuous 3D Voxel AO + global directional lighting for greedy 3D-pixel sub-assemblies."""
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1
        tpv = meta.texels_per_voxel
        cuboid = meta.cuboid
        g_canvas = meta.canvas
        gw = max(1.0, float(g_canvas.width - 1))
        gh = max(1.0, float(g_canvas.height - 1))
        gd = max(1.0, float(g_canvas.depth - 1))

        if is_bright_white:
            face_bias = {
                "up": 0.85,
                "north": 0.45,
                "west": 0.25,
                "east": 0.05,
                "south": -0.25,
                "down": -0.75,
            }.get(face_name, 0.0)
            base_anchor = 4.95
            ao_strength = 1.45
            floor_idx = 1.6
        elif force_emissive:
            face_bias = {
                "up": 0.40,
                "north": 0.28,
                "west": 0.16,
                "east": 0.10,
                "south": 0.0,
                "down": -0.25,
            }.get(face_name, 0.0)
            base_anchor = 4.10
            ao_strength = 0.90
            floor_idx = 1.8
        else:
            face_bias = {
                "up": 1.05,
                "north": 0.42,
                "west": 0.28,
                "east": -0.18,
                "south": -0.45,
                "down": -1.05,
            }.get(face_name, 0.0)
            base_anchor = 4.20
            ao_strength = 2.05
            floor_idx = 0.2

        n_stops = len(ramp)
        max_idx = float(n_stops - 2) if (force_emissive and n_stops >= 4) else float(n_stops - 1)
        core_em_col = ramp[min(4, n_stops - 1)]

        for ly in range(fh):
            v_vox = min(cuboid.vy - 1 if face_name not in ("up", "down") else cuboid.vz - 1, ly // tpv)
            sub_y = ly % tpv
            for lx in range(fw):
                u_vox = min(cuboid.vx - 1 if face_name not in ("east", "west") else cuboid.vz - 1, lx // tpv)
                sub_x = lx % tpv
                vx, vy, vz, normal = ovs.VoxelStudioAssembler._voxel_coord_for_face_texel(
                    cuboid, face_name, u_vox, v_vox
                )
                hl_rgb = g_canvas.get_texel_highlight(vx, vy, vz, face_name, sub_x, sub_y)
                if hl_rgb is not None:
                    atlas[v1 + ly, u1 + lx, :3] = hl_rgb
                    atlas[v1 + ly, u1 + lx, 3] = 255
                    continue

                ao = ovs.VoxelStudioAssembler._compute_voxel_ao(g_canvas, vx, vy, vz, normal)
                h_norm = float(vy) / gh
                x_norm = float(vx) / gw
                z_norm = float(vz) / gd
                global_grad = (h_norm - 0.45) * 1.10 + (0.5 - z_norm) * 0.38 + (0.5 - x_norm) * 0.20

                gx = vx * tpv + sub_x
                gy = vy * tpv + sub_y
                gz = vz * tpv + (sub_x ^ sub_y)
                hval = ((gx * 37 + gy * 91 + gz * 53) & 15) / 15.0 - 0.5
                grain = hval * (0.28 if is_bright_white else 0.44)
                if surface_grain == "wood_plank" and (gy % 3 == 0):
                    grain -= 0.25
                elif surface_grain == "crystal_facet" and ((gx + gy + gz) % 4 == 0):
                    grain += 0.35
                elif surface_grain == "metal_brushed" and ((gy + gz) % 3 == 0):
                    grain += 0.22
                elif surface_grain == "fur_tuft" and ((gx * 5 + gy * 3) % 7 == 0):
                    grain += 0.22

                rim_boost = 0.0
                if not g_canvas.is_occupied(vx, vy + 1, vz) and face_name in ("north", "east", "west", "south"):
                    rim_boost = 0.30 if sub_y == 0 else 0.12

                idx_f = base_anchor + face_bias + global_grad + rim_boost + grain - ao * ao_strength
                stop_idx = int(round(pp.clamp(idx_f, floor_idx, max_idx)))
                col = ramp[stop_idx]
                if force_emissive:
                    col = ovs.VoxelStudioAssembler._tone_map_emissive_rgb(col, core_em_col)
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                if force_emissive:
                    em_col = (
                        int(round(col[0] * 0.90)),
                        int(round(col[1] * 0.90)),
                        int(round(col[2] * 0.90)),
                    )
                    emissive_atlas[v1 + ly, u1 + lx, :3] = em_col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        ramps, emissive_set, surface_meta = self._build_studio_ramps()
        outline_cols = {
            k: (v[1] if surface_meta.get(k, ("auto", "auto"))[0] == "borderless" else pp._contour_color(v[3]))
            for k, v in ramps.items()
        }
        accent_ramp = ramps.get(self.accent_material, ramps["gold"])
        gem_ramp = ramps.get(self.gem_material, ramps["cyan_glow"])

        cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        face_order = ("north", "east", "south", "west", "up", "down")
        face_jobs: List[Tuple[int, int, int, int, pp.CubePart, str, Optional[_HybridVoxelMeta]]] = []
        ppu = self.px_per_voxel

        for idx, cube in enumerate(self.cubes):
            if cube.is_hitbox:
                cube_faces[cube.uuid_str] = {
                    f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                }
                continue
            cube_faces[cube.uuid_str] = {}
            meta = self._voxel_meta_by_uuid.get(cube.uuid_str)
            if meta is not None:
                tpv = meta.texels_per_voxel
                dx = max(1, meta.cuboid.vx * tpv)
                dy = max(1, meta.cuboid.vy * tpv)
                dz = max(1, meta.cuboid.vz * tpv)
            else:
                dx_f = abs(cube.to_xyz[0] - cube.from_xyz[0])
                dy_f = abs(cube.to_xyz[1] - cube.from_xyz[1])
                dz_f = abs(cube.to_xyz[2] - cube.from_xyz[2])
                dx = max(1, int(round(dx_f * ppu)))
                dy = max(1, int(round(dy_f * ppu)))
                dz = max(1, int(round(dz_f * ppu)))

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
                    face_jobs.append((max(4, fh), max(4, fw), idx, f_idx, cube, fname, None))
            else:
                for f_idx, fname in enumerate(face_order):
                    fw, fh = face_dims[fname]
                    face_jobs.append((fh, fw, idx, f_idx, cube, fname, meta))

        face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))
        pad = max(1, int(self.uv_padding))

        padded_sizes = [(fw + 2 * pad, fh + 2 * pad) for fh, fw, *_ in face_jobs]
        res_w, res_h = pp.choose_compact_atlas_resolution(padded_sizes)
        if self.force_square_atlas:
            side = max(res_w, res_h)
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

        for (fh, fw, idx, f_idx, cube, fname, meta), alloc_uv in zip(face_jobs, allocs):
            ax0, ay0, _ax1, _ay1 = alloc_uv
            uv = (ax0 + pad, ay0 + pad, ax0 + pad + fw, ay0 + pad + fh)
            mat_key = cube.material if cube.material in ramps else "dark_steel"
            ramp = ramps[mat_key]
            b_mode, g_mode = surface_meta.get(mat_key, ("borderless", "auto"))
            force_em = (mat_key in emissive_set) or (cube.detail == "vfx_energy")

            if cube.cutout_profile:
                back_flip = fname in ("south", "west", "down")
                eff_flip_u = (not cube.cutout_flip_u) if back_flip else cube.cutout_flip_u
                prof_low = cube.cutout_profile.strip().lower()
                if prof_low in HYBRID_CUTOUT_PROFILES:
                    paint_hybrid_cutout_mask(
                        atlas,
                        emissive_atlas,
                        uv,
                        profile=prof_low,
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
                    pp.paint_cutout_plane_mask(
                        atlas,
                        emissive_atlas,
                        uv,
                        profile=prof_low,
                        ramp=ramp,
                        accent_ramp=accent_ramp,
                        gem_ramp=gem_ramp,
                        seed=idx * 17 + f_idx * 5,
                        force_emissive=force_em,
                        flip_u=eff_flip_u,
                        flip_v=cube.cutout_flip_v,
                        emissive_tip=cube.cutout_emissive_tip,
                    )
            elif meta is not None:
                self._paint_hybrid_voxel_face(
                    atlas=atlas,
                    emissive_atlas=emissive_atlas,
                    uv=uv,
                    face_name=fname,
                    ramp=ramp,
                    meta=meta,
                    force_emissive=force_em,
                    surface_grain=g_mode,
                    is_bright_white=(mat_key in BRIGHT_WHITE_MATS),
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


def _xw(sgn: float, a: float, b: float) -> Tuple[float, float]:
    return (a, b) if sgn > 0 else (-b, -a)


def _hide_vfx_track(length: float) -> List[Tuple[str, float, Tuple[float, float, float], str]]:
    return [
        ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("scale", round(length * 0.5, 3), (0.0, 0.0, 0.0), "linear"),
        ("scale", round(length, 3), (0.0, 0.0, 0.0), "linear"),
    ]


# ---------------------------------------------------------------------------
# Reusable 3D-Pixel Voxel Sculptors for Hybrid Sub-Assemblies
# ---------------------------------------------------------------------------


def _sculpt_kitsune_mask_canvas() -> ovs.VoxelCanvas:
    """Sculpt a 3-layer porcelain white-and-vermilion Kitsune fox mask with pointed ears."""
    c = ovs.VoxelCanvas(14, 15, 6)
    # Curved porcelain faceplate tapering gracefully down to a pointed fox muzzle
    for y in range(1, 10):
        t = (y - 1) / 8.0
        half_w = 2.4 + 3.6 * math.sin(min(1.0, t * 1.15) * math.pi * 0.68)
        for x in range(14):
            dx = abs((x + 0.5) - 7.0)
            if dx <= half_w:
                # Curved depth profile: center muzzle projects forward (z=1..4), cheeks taper to z=3..5
                curve = dx / max(1.0, half_w)
                z_front = 1 if (y <= 5 and curve < 0.45) else (2 if curve < 0.72 else 3)
                z_back = 5 if curve < 0.85 else 6
                for z in range(z_front, min(6, z_back)):
                    c.set(x, y, z, "miko_porcelain")

    # Pointed twin fox ears rising from upper crown (y=9..14)
    for side in (-1, 1):
        for dy in range(6):
            ey = 9 + dy
            ear_cx = 7.0 + side * (3.6 + 0.25 * dy)
            ear_hw = max(0.7, 2.2 - 0.34 * dy)
            for x in range(14):
                if abs((x + 0.5) - ear_cx) <= ear_hw:
                    is_inner = (abs((x + 0.5) - ear_cx) <= ear_hw * 0.48) and dy in (1, 2, 3)
                    c.set(x, ey, 3, "miko_vermilion" if is_inner else "miko_porcelain")
                    c.set(x, ey, 4, "miko_porcelain")
                    if dy >= 4:
                        c.set(x, ey, 3, "miko_vermilion")

    # Sculpted crimson shrine markings: forehead sun crest + cheek whisker streaks + nose tip
    c.set(6, 8, 2, "miko_vermilion")
    c.set(7, 8, 2, "miko_vermilion")
    c.set(6, 7, 2, "miko_gold")
    c.set(7, 7, 2, "miko_gold")
    c.set(6, 1, 1, "miko_hair_ink")
    c.set(7, 1, 1, "miko_hair_ink")
    for sx in (2, 3, 10, 11):
        c.set(sx, 4, 2, "miko_vermilion")
        c.set(sx, 3, 3, "miko_vermilion")

    # Recessed slanted almond eyes with glowing cyan irises and crisp 1px white catchlights
    for ex_outer, ex_inner in ((3, 4), (10, 9)):
        c.set(ex_outer, 6, 2, "miko_vermilion")
        c.set(ex_outer, 5, 2, "miko_hair_ink")
        c.set(ex_inner, 5, 2, "ofuda_cyan_glow")
        c.add_texel_highlight(ex_inner, 5, 2, "north", 0, 0, (255, 255, 255))

    return c


def _sculpt_beveled_naginata_canvas() -> ovs.VoxelCanvas:
    """Sculpt a 3-layer beveled shrine naginata polearm with curved steel blade and crimson tassel."""
    # X: width (0..8), Y: vertical pole+blade (0..38), Z: blade bevel thickness (0..5)
    c = ovs.VoxelCanvas(9, 38, 5)
    zc = 2

    # Crimson braided butt tassel (y=0..4) + gold endcap (y=5)
    c.fill_box(3, 0, zc - 1, 6, 4, zc + 2, "miko_vermilion")
    c.fill_box(4, 0, zc, 5, 3, zc + 1, "miko_crimson_dark")
    c.fill_box(3, 4, zc - 1, 6, 6, zc + 2, "miko_gold")

    # Lacquered wooden pole shaft (y=6..23)
    c.fill_box(4, 6, zc, 5, 23, zc + 1, "naginata_shaft")
    # Decorative gold shaft bands
    for by in (10, 17):
        c.fill_box(4, by, zc, 5, by + 1, zc + 1, "miko_gold")

    # Sculpted gilded collar guard (tsuba + habaki, y=22..25)
    c.fill_box(2, 22, zc - 1, 7, 24, zc + 2, "miko_gold")
    c.fill_box(3, 24, zc - 1, 6, 25, zc + 2, "miko_vermilion")

    # 3-layer beveled curved naginata blade (y=25..37) via carve_beveled_blade
    blade_mask = np.zeros((c.width, c.height), dtype=bool)
    spine_mask = np.zeros((c.width, c.height), dtype=bool)
    for y in range(25, 38):
        t = (y - 25) / 12.0
        # Sweeps gracefully backward/outward toward tip
        cx_curve = 4.2 + 2.2 * (t ** 1.55)
        width_r = 1.65 + 0.55 * math.sin(t * math.pi * 0.82) - 1.25 * (t ** 2.4)
        for x in range(c.width):
            if abs((x + 0.5) - cx_curve) <= max(0.55, width_r):
                blade_mask[x, y] = True
                if abs((x + 0.5) - (cx_curve - 0.55 * width_r)) <= 0.65 and y <= 35:
                    spine_mask[x, y] = True

    ovs.carve_beveled_blade(
        c,
        blade_mask,
        spine_mask,
        z_center=zc,
        edge_material="blade_edge_bright",
        bevel_material="moon_silver",
        spine_material="celestial_navy",
        bevel_threshold=1.05,
        spine_threshold=1.85,
    )
    # Glowing cyan spirit-rune inlay along lower fuller
    c.set(4, 27, zc - 1, "ofuda_cyan_glow")
    c.set(4, 27, zc + 1, "ofuda_cyan_glow")
    c.set(5, 30, zc - 1, "ofuda_cyan_glow")
    c.set(5, 30, zc + 1, "ofuda_cyan_glow")
    return c


def _sculpt_oni_war_mask_canvas() -> ovs.VoxelCanvas:
    """Sculpt a fierce horned crimson-and-gold 3D-pixel Oni war mask."""
    c = ovs.VoxelCanvas(14, 13, 6)

    # Compact contoured crimson lacquered Oni war mask faceplate (y=1..9)
    c.fill_box(2, 2, 2, 12, 9, 5, "shogun_crimson")
    c.fill_box(3, 1, 1, 11, 9, 3, "shogun_crimson")
    c.fill_box(4, 1, 1, 10, 3, 2, "shogun_crimson")

    # Furrowed gold brow ridge + gold cheek flanges
    c.fill_box(2, 7, 1, 12, 9, 3, "shogun_gold")
    c.fill_box(5, 6, 1, 9, 8, 2, "shogun_lacquer")
    c.fill_box(2, 3, 2, 3, 7, 4, "shogun_gold")
    c.fill_box(11, 3, 2, 12, 7, 4, "shogun_gold")

    # Recessed fierce glowing amber-flame eyes + crisp 1px white catchlights
    for ex0 in (3, 9):
        c.fill_box(ex0, 5, 1, ex0 + 2, 7, 2, "shogun_lacquer")
        c.set(ex0, 5, 1, "shogun_ember_gold")
        c.set(ex0 + 1, 5, 1, "shogun_flame_glow")
        c.add_texel_highlight(ex0, 5, 1, "north", 0, 0, (255, 255, 255))

    # Snarling grimace mouth + jutting ivory-gold Oni fangs
    c.fill_box(4, 2, 1, 10, 4, 2, "shogun_lacquer")
    for fx in (4, 9):
        c.set(fx, 3, 1, "shogun_horn_ivory")
        c.set(fx, 4, 1, "shogun_horn_ivory")
    c.set(6, 2, 1, "shogun_gold")
    c.set(7, 2, 1, "shogun_gold")

    # Sweeping curved stepped twin ivory-and-gold Oni horns rising from brow (y=9..12)
    for bx_base, dx_step in ((3, -1), (9, 1)):
        c.fill_box(bx_base, 9, 2, bx_base + 2, 10, 4, "shogun_gold")
        c.fill_box(bx_base + dx_step, 10, 1, bx_base + dx_step + 2, 11, 3, "shogun_horn_ivory")
        c.fill_box(bx_base + 2 * dx_step, 11, 1, bx_base + 2 * dx_step + 2, 13, 2, "shogun_horn_ivory")

    return c


def _sculpt_beveled_katana_canvas(total_h: int = 32, curve_dir: float = 1.0) -> ovs.VoxelCanvas:
    """Sculpt a 3-layer beveled curved odachi/katana blade with gilded tsuba and crimson hilt."""
    c = ovs.VoxelCanvas(8, total_h, 5)
    zc = 2

    # Pommel cap (kashira) + diamond-wrapped crimson tsuka hilt (y=0..8)
    c.fill_box(3, 0, zc - 1, 5, 1, zc + 2, "shogun_gold")
    for y in range(1, 8):
        mat = "shogun_crimson" if (y % 2 == 1) else "shogun_lacquer"
        c.fill_box(3, y, zc, 5, y + 1, zc + 1, mat)

    # Sculpted circular gilded tsuba handguard (y=8..10)
    c.fill_box(1, 8, zc - 1, 7, 10, zc + 2, "shogun_gold")
    c.fill_box(2, 10, zc - 1, 6, 11, zc + 2, "shogun_crimson")

    # 3-layer beveled curved odachi/katana blade (y=11..total_h-1)
    blade_mask = np.zeros((c.width, c.height), dtype=bool)
    spine_mask = np.zeros((c.width, c.height), dtype=bool)
    span = max(1.0, float(total_h - 12))
    for y in range(11, total_h):
        t = (y - 11) / span
        cx_curve = 3.8 + curve_dir * 2.0 * (t ** 1.65)
        hw = 1.45 - 0.85 * (t ** 2.6)
        for x in range(c.width):
            if abs((x + 0.5) - cx_curve) <= max(0.55, hw):
                blade_mask[x, y] = True
                if abs((x + 0.5) - (cx_curve - curve_dir * 0.55 * hw)) <= 0.65 and y <= total_h - 3:
                    spine_mask[x, y] = True

    ovs.carve_beveled_blade(
        c,
        blade_mask,
        spine_mask,
        z_center=zc,
        edge_material="blade_edge_bright",
        bevel_material="moon_silver",
        spine_material="shogun_lacquer",
        bevel_threshold=1.0,
        spine_threshold=1.8,
    )
    # Glowing crimson-ember rune streaks along fuller
    for gy in (14, 18, 22):
        if gy < total_h - 3:
            c.set(3 if curve_dir > 0 else 4, gy, zc - 1, "shogun_flame_glow")
            c.set(3 if curve_dir > 0 else 4, gy, zc + 1, "shogun_flame_glow")
    return c


def _sculpt_arcane_lantern_staff_canvas() -> ovs.VoxelCanvas:
    """Sculpt an ornate 3D-pixel arcane lantern staff with gold filigree cage and cyan crystal core."""
    c = ovs.VoxelCanvas(11, 34, 11)
    cx, cz = 5, 5

    # Bottom gold finial + dark walnut/indigo runeshaft (y=0..20)
    c.fill_box(4, 0, 4, 7, 2, 7, "astral_gold")
    c.fill_box(5, 2, 5, 6, 21, 6, "dark_walnut")
    for by in (6, 12, 18):
        c.fill_box(4, by, 4, 7, by + 1, 7, "astral_gold")

    # Stepped gold lantern base tray (y=21..23)
    c.fill_box(3, 21, 3, 8, 22, 8, "astral_indigo")
    c.fill_box(2, 22, 2, 9, 23, 9, "astral_gold")

    # 4 corner curved gold filigree lantern pillars (hollow open cage!)
    for px in (2, 8):
        for pz in (2, 8):
            c.fill_box(px, 23, pz, px + 1, 30, pz + 1, "astral_gold")
    # Mid filigree horizontal crossbar accents
    c.fill_box(3, 26, 2, 8, 27, 3, "astral_gold")
    c.fill_box(3, 26, 8, 8, 27, 9, "astral_gold")

    # Floating luminous faceted cyan crystal core suspended inside the cage (y=24..29)
    c.fill_box(4, 25, 4, 7, 28, 7, "astral_cyan_glow")
    c.set(cx, 24, cz, "astral_star_glow")
    c.set(cx, 28, cz, "astral_star_glow")
    c.add_texel_highlight(4, 27, 4, "north", 0, 0, (255, 255, 255))

    # Stepped royal-indigo & gold lantern canopy roof + pointed star spire (y=30..33)
    c.fill_box(2, 30, 2, 9, 31, 9, "astral_gold")
    c.fill_box(3, 31, 3, 8, 32, 8, "astral_indigo")
    c.fill_box(4, 32, 4, 7, 33, 7, "astral_gold")
    c.set(cx, 33, cz, "astral_star_glow")
    return c


def _sculpt_open_rune_grimoire_canvas() -> ovs.VoxelCanvas:
    """Sculpt a levitating open 3D-pixel rune grimoire with layered pages and golden clasp."""
    c = ovs.VoxelCanvas(14, 7, 10)
    # Spine base in center (x=6..8, y=0..2)
    c.fill_box(6, 0, 1, 8, 2, 9, "astral_gold")
    # Left & right open V-angled leather covers stepping upward outward
    for step in range(1, 6):
        ly = 0 if step <= 2 else (1 if step <= 4 else 2)
        c.fill_box(6 - step, ly, 1, 7 - step, ly + 1, 9, "grimoire_leather")
        c.fill_box(7 + step, ly, 1, 8 + step, ly + 1, 9, "grimoire_leather")
        # Layered parchment pages resting cleanly above cover
        if step <= 5:
            c.fill_box(6 - step, ly + 1, 2, 7 - step, ly + 3, 8, "grimoire_page")
            c.fill_box(7 + step, ly + 1, 2, 8 + step, ly + 3, 8, "grimoire_page")

    # Gold corner clasps on outer covers
    for ox in (1, 12):
        for oz in (1, 8):
            c.set(ox, 2, oz, "astral_gold")
    # Glowing cyan arcane rune glyphs inscribed across the open pages
    for rx, ry, rz in ((3, 3, 4), (4, 3, 5), (3, 3, 6), (9, 3, 4), (10, 3, 5), (9, 3, 6)):
        c.set(rx, ry, rz, "astral_cyan_glow")
    # Center bookmark gem
    c.fill_box(6, 2, 2, 8, 3, 8, "grimoire_page")
    c.set(6, 3, 4, "astral_star_glow")
    c.set(7, 3, 4, "astral_star_glow")
    return c


def _sculpt_astral_owl_canvas() -> ovs.VoxelCanvas:
    """Sculpt a perched/hovering mini 3D-pixel Astral Owl familiar."""
    c = ovs.VoxelCanvas(10, 11, 9)
    # Plump indigo owl body + cream breast plumage
    c.fill_ellipsoid(5.0, 4.6, 4.6, 3.8, 4.2, 3.4, "owl_feather_indigo")
    c.fill_ellipsoid(5.0, 3.8, 2.2, 2.6, 2.8, 1.5, "owl_belly_cream", only_empty=False)
    # Flat tail stub at rear
    c.fill_box(3, 1, 7, 7, 3, 9, "owl_feather_indigo")
    c.fill_box(4, 1, 8, 6, 2, 9, "astral_gold")
    # Crown & tufted owl ear horns (y=8..10)
    c.fill_box(2, 8, 2, 4, 11, 5, "owl_feather_indigo")
    c.fill_box(6, 8, 2, 8, 11, 5, "owl_feather_indigo")
    c.set(2, 10, 2, "astral_gold")
    c.set(7, 10, 2, "astral_gold")
    # Golden beak + twin large luminous golden owl eyes + crisp 1px white catchlights
    c.set(4, 5, 1, "astral_gold")
    c.set(5, 5, 1, "astral_gold")
    for ex in (3, 6):
        c.set(ex, 6, 1, "owl_eye_gold")
        c.set(ex, 7, 1, "owl_eye_gold")
        c.add_texel_highlight(ex, 7, 1, "north", 0, 0, (255, 255, 255))
    # Tiny golden talons at bottom
    c.fill_box(3, 0, 3, 4, 1, 5, "astral_gold")
    c.fill_box(6, 0, 3, 7, 1, 5, "astral_gold")
    return c


def _sculpt_chibi_fairy_head_canvas() -> ovs.VoxelCanvas:
    """Sculpt an adorable 3D-pixel chibi head with big eyes, twin hair buns, and miniature gold tiara."""
    c = ovs.VoxelCanvas(14, 14, 11)

    # Crisp layered chibi peach head core (rounded chamfered silhouette -> clean greedy cuboids!)
    c.fill_box(3, 1, 2, 11, 9, 9, "fairy_skin_peach")
    c.fill_box(2, 2, 3, 12, 8, 8, "fairy_skin_peach")
    c.fill_box(4, 1, 1, 10, 8, 2, "fairy_skin_peach")

    # Flowing pastel-lavender hair cap (back, top, side locks & cute bangs)
    c.fill_box(2, 2, 8, 12, 10, 10, "fairy_hair_lavender")
    c.fill_box(3, 1, 9, 11, 9, 11, "fairy_hair_deep")
    c.fill_box(2, 8, 2, 12, 11, 9, "fairy_hair_lavender")
    c.fill_box(3, 10, 3, 11, 11, 8, "fairy_hair_lavender")
    # Sweeping side hair locks framing rosy cheeks
    c.fill_box(1, 2, 3, 3, 9, 8, "fairy_hair_lavender")
    c.fill_box(11, 2, 3, 13, 9, 8, "fairy_hair_lavender")
    # Cute front hair bangs over forehead
    c.fill_box(3, 8, 1, 11, 10, 2, "fairy_hair_lavender")
    c.fill_box(4, 7, 1, 6, 8, 2, "fairy_hair_lavender")
    c.fill_box(8, 7, 1, 10, 8, 2, "fairy_hair_lavender")

    # Twin sculpted starlight hair buns perched on top-left and top-right (y=10..14)
    for bx0 in (1, 10):
        c.fill_box(bx0, 10, 4, bx0 + 3, 11, 8, "fairy_gold")
        c.fill_box(bx0, 11, 4, bx0 + 3, 14, 8, "fairy_hair_lavender")
        c.fill_box(bx0 + 1, 11, 3, bx0 + 2, 13, 9, "fairy_hair_lavender")

    # Miniature sculpted golden 3-point tiara crown nestled between twin hair buns
    c.fill_box(5, 10, 2, 9, 12, 4, "fairy_gold")
    c.fill_box(6, 12, 2, 8, 14, 4, "fairy_gold")
    c.set(6, 12, 2, "fairy_spark_cyan")
    c.set(7, 12, 2, "fairy_spark_cyan")

    # Expressive huge anime/chibi eyes (3x3 voxels each) with dark lash rim & crisp 1px white catchlights!
    for ex0 in (3, 8):
        c.fill_box(ex0, 4, 1, ex0 + 3, 7, 2, "fairy_eye_sapphire")
        c.fill_box(ex0, 6, 1, ex0 + 3, 7, 2, "fairy_lash_ink")
        c.set(ex0 + 1, 4, 1, "fairy_spark_cyan")
        c.set(ex0 + 2, 4, 1, "fairy_spark_cyan")
        c.add_texel_highlight(ex0, 6, 1, "north", 0, 0, (255, 255, 255))
        c.add_texel_highlight(ex0 + 1, 5, 1, "north", 0, 0, (255, 255, 255))

    # Rosy coral blush cheeks + tiny happy smile accent
    c.set(2, 3, 1, "fairy_blush")
    c.set(11, 3, 1, "fairy_blush")
    c.set(6, 2, 1, "fairy_blush")
    c.set(7, 2, 1, "fairy_blush")
    return c


def _sculpt_star_wand_canvas() -> ovs.VoxelCanvas:
    """Sculpt a tiny 3D-pixel star-wand with a 3-layer beveled glowing starlight star tip."""
    c = ovs.VoxelCanvas(9, 18, 5)
    zc = 2

    # Slender golden-white wand handle (y=0..10)
    c.fill_box(4, 0, zc, 5, 2, zc + 1, "fairy_gold")
    c.fill_box(4, 2, zc, 5, 10, zc + 1, "miko_porcelain")
    c.fill_box(3, 9, zc - 1, 6, 11, zc + 2, "fairy_gold")

    # 3-layer sculpted 5-point starlight star head (y=11..17)
    star_mask = np.zeros((c.width, c.height), dtype=bool)
    spine_mask = np.zeros((c.width, c.height), dtype=bool)
    for y in range(11, 18):
        for x in range(c.width):
            dx = (x + 0.5) - 4.5
            dy = (y + 0.5) - 14.0
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            star_r = 2.15 + 1.55 * (abs(math.cos(2.5 * (ang - math.pi * 0.5))) ** 1.35)
            if r <= star_r:
                star_mask[x, y] = True
                if r <= 1.35:
                    spine_mask[x, y] = True

    ovs.carve_beveled_blade(
        c,
        star_mask,
        spine_mask,
        z_center=zc,
        edge_material="fairy_gold",
        bevel_material="fairy_star_glow",
        spine_material="fairy_spark_cyan",
        bevel_threshold=0.95,
        spine_threshold=1.65,
    )
    c.add_texel_highlight(4, 14, zc - 1, "north", 0, 0, (255, 255, 255))
    return c


# ---------------------------------------------------------------------------
# Hybrid Rig 1: Kitsune Miko Guardian Hybrid (Shrine Maiden Boss / NPC)
# ---------------------------------------------------------------------------


def build_kitsune_miko_guardian_hybrid(
    palette_override: Optional[Mapping[str, str]] = None,
) -> HybridStudioAssembler:
    """Build Shrine Maiden Guardian combining 3D-pixel Kitsune mask & naginata with articulated robes."""
    asm = HybridStudioAssembler(
        "kitsune_miko_guardian_hybrid",
        accent_material="miko_gold",
        gem_material="ofuda_cyan_glow",
        palette_override=palette_override,
        px_per_voxel=2.0,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-14.0, 0.0, -14.0], [14.0, 36.0, 14.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 19.0, 0.0], parent="root")

    # Pelvis & flared vermilion hakama waist with concentric gold obijime inflate sash
    asm.add_bone("pelvis", [0.0, 14.5, 0.0], parent="root")
    asm.add_cube("pelvis", "pelvis_hakama_core", [-4.6, 13.0, -3.1], [4.6, 15.2, 3.1], material="miko_vermilion")
    asm.add_cube("pelvis", "obijime_base", [-4.8, 15.48, -3.2], [4.8, 16.85, 3.2], material="miko_crimson_dark")
    asm.add_inflate_trim(
        "pelvis", "obijime_gold_sash", [-4.8, 15.48, -3.2], [4.8, 16.85, 3.2],
        inflate=0.22, material="miko_gold",
    )
    asm.add_cube("pelvis", "obi_knot_front", [-1.3, 15.1, -4.15], [1.3, 16.9, -3.48], material="miko_gold")

    # Articulated flared hakama panels (+X rotates bottom forward -Z; -X rotates bottom backward +Z)
    asm.add_bone("hakama_front", [0.0, 13.8, -3.1], parent="pelvis", rotation=[14.0, 0.0, 0.0])
    asm.add_cube(
        "hakama_front", "hakama_panel_f", [-3.8, 7.0, -4.15], [3.8, 14.0, -3.25],
        material="miko_vermilion", detail="miko_hakama",
    )
    asm.add_cube("hakama_front", "hakama_hem_base_f", [-3.8, 5.6, -4.15], [3.8, 6.72, -3.25], material="miko_silk_white")
    asm.add_inflate_trim(
        "hakama_front", "hakama_hem_trim_f", [-3.8, 5.6, -4.15], [3.8, 6.72, -3.25],
        inflate=0.16, material="miko_gold",
    )

    asm.add_bone("hakama_back", [0.0, 13.8, 3.1], parent="pelvis", rotation=[-14.0, 0.0, 0.0])
    asm.add_cube(
        "hakama_back", "hakama_panel_b", [-4.0, 7.0, 3.25], [4.0, 14.0, 4.15],
        material="miko_vermilion", detail="miko_hakama",
    )
    asm.add_cube("hakama_back", "hakama_hem_base_b", [-4.0, 5.6, 3.25], [4.0, 6.72, 4.15], material="miko_silk_white")
    asm.add_inflate_trim(
        "hakama_back", "hakama_hem_trim_b", [-4.0, 5.6, 3.25], [4.0, 6.72, 4.15],
        inflate=0.16, material="miko_gold",
    )

    # 2-segment articulated legs with flared hakama trousers + grounded white tabi & zori sandals at y=0
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx = 2.75 * sgn
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        ft_b = f"leg_{tag}_foot"

        asm.add_bone(th_b, [hx, 13.4, 0.0], parent="pelvis", rotation=[-4.0, 4.0 * sgn, 4.0 * sgn])
        tx0, tx1 = _xw(sgn, 1.05, 4.55)
        asm.add_cube(
            th_b, f"hakama_thigh_{tag}", [tx0, 7.6, -2.0], [tx1, 13.9, 2.0],
            material="miko_vermilion", detail="miko_hakama",
        )

        asm.add_bone(sh_b, [hx, 7.8, 0.0], parent=th_b, rotation=[6.0, 0.0, -3.0 * sgn])
        sx0, sx1 = _xw(sgn, 1.25, 4.35)
        asm.add_cube(
            sh_b, f"hakama_shin_{tag}", [sx0, 2.1, -1.85], [sx1, 8.3, 1.85],
            material="miko_vermilion", detail="miko_hakama",
        )

        asm.add_bone(ft_b, [hx, 2.2, 0.0], parent=sh_b, rotation=[-2.0, 4.0 * sgn, -1.0 * sgn])
        fx0, fx1 = _xw(sgn, 1.35, 4.25)
        asm.add_cube(ft_b, f"tabi_sock_{tag}", [fx0, 0.9, -2.4], [fx1, 2.6, 1.8], material="miko_silk_white")
        asm.add_cube(ft_b, f"zori_sandal_{tag}", [fx0 - 0.15, 0.0, -2.9], [fx1 + 0.15, 0.84, 2.1], material="naginata_shaft")

    # Crisp Snow-White Chihaya Kimono Torso + Narrow Vermilion Shoulder Collar Trim
    asm.add_bone("torso", [0.0, 16.6, 0.0], parent="pelvis", rotation=[3.0, 0.0, 0.0])
    asm.add_cube("torso", "kimono_waist", [-4.3, 16.3, -2.85], [4.3, 19.6, 2.85], material="miko_silk_white")
    asm.add_cube("torso", "kimono_chest", [-5.0, 19.86, -3.25], [5.0, 24.85, 3.25], material="miko_silk_white")
    asm.add_cube("torso", "kimono_yoke_base", [-5.0, 25.12, -3.25], [5.0, 26.2, 3.25], material="miko_silk_white")
    asm.add_inflate_trim(
        "torso", "kimono_chest_trim", [-5.0, 25.12, -3.25], [5.0, 26.2, 3.25],
        inflate=0.18, material="miko_vermilion",
    )
    # Vermilion V-lapel & glowing cyan magatama amulet on crisp white kimono chest
    asm.add_cube("torso", "kimono_collar", [-2.4, 24.1, -3.72], [2.4, 24.85, -3.32], material="miko_vermilion")
    asm.add_cube("torso", "chest_jade_magatama", [-0.95, 22.1, -3.82], [0.95, 23.7, -3.35], material="ofuda_cyan_glow")

    # Rear tied vermilion obi bow + 2-segment flowing cutout ribbon tails (positioned cleanly above obijime sash)
    asm.add_bone("obi_bow", [0.0, 18.4, 3.4], parent="torso", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("obi_bow", "obi_knot_back", [-1.5, 17.5, 3.05], [1.5, 19.7, 4.45], material="miko_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wx0, wx1 = _xw(sgn, 1.92, 5.1)
        asm.add_cube(
            "obi_bow", f"obi_wing_{tag}", [wx0, 17.6, 3.35], [wx1, 20.0, 4.55],
            origin=[2.0 * sgn, 18.8, 3.95], rotation=[0.0, -14.0 * sgn, 8.0 * sgn],
            material="miko_vermilion",
        )
        rb_b = f"obi_ribbon_{tag}"
        asm.add_bone(rb_b, [2.3 * sgn, 17.6, 4.4], parent="obi_bow", rotation=[-8.0, 0.0, 5.0 * sgn])
        asm.add_cutout_plane(
            rb_b, f"obi_ribbon_plane_{tag}",
            [2.3 * sgn - 1.5, 9.6, 4.55], [2.3 * sgn + 1.5, 18.0, 4.55],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="miko_vermilion",
            emissive_tip=False, thickness=0.05,
        )

    # Luminous white chihaya outer shrine mantle drapes cleanly behind shoulders
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "torso", f"chihaya_drape_{tag}",
            [2.8 * sgn - 1.4, 18.2, 3.55], [2.8 * sgn + 1.4, 25.4, 3.55],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="miko_silk_white",
            emissive_tip=False, thickness=0.05,
        )

    # Neck + Head + Dark-Indigo Hair Bun + Swaying Hair Ribbons + 3D-PIXEL KITSUNE MASK!
    asm.add_bone("neck", [0.0, 26.0, 0.0], parent="torso")
    asm.add_cube("neck", "neck_core", [-1.5, 25.6, -1.5], [1.5, 27.6, 1.5], material="miko_porcelain")

    asm.add_bone("h_head", [0.0, 27.2, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("h_head", "head_cranium", [-2.9, 27.0, -2.85], [2.9, 32.8, 2.85], material="miko_hair_ink")
    asm.add_cube("h_head", "hair_bun_back", [-1.85, 29.5, 2.95], [1.85, 32.6, 5.2], material="miko_hair_ink")
    asm.add_cube("h_head", "kanzashi_pin_l", [1.96, 30.8, 3.7], [3.95, 31.45, 4.35], material="miko_gold")
    asm.add_cube("h_head", "kanzashi_pin_r", [-3.95, 30.8, 3.7], [-1.96, 31.45, 4.35], material="miko_gold")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hr_b = f"hair_ribbon_{tag}"
        asm.add_bone(hr_b, [2.1 * sgn, 29.9, 4.9], parent="h_head", rotation=[-8.0, 0.0, 7.0 * sgn])
        asm.add_cutout_plane(
            hr_b, f"hair_ribbon_cloth_{tag}",
            [2.1 * sgn - 1.2, 22.8, 5.05], [2.1 * sgn + 1.2, 30.2, 5.05],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="miko_vermilion",
            emissive_tip=False, thickness=0.05,
        )

    # 3D-Pixel Sculpted Porcelain Kitsune Fox Mask mounted cleanly on front of h_head!
    asm.add_bone("kitsune_mask", [0.0, 29.5, -2.9], parent="h_head")
    mask_canvas = _sculpt_kitsune_mask_canvas()
    # Anchor back of mask (z=5.5 in voxel space) at z=-2.55 so it embeds 0.30v into head_cranium (socket hinge!)
    asm.add_voxel_sculpt(
        "kitsune_mask",
        "kitsune_mask",
        mask_canvas,
        anchor_bb=[0.0, 26.8, -2.55],
        voxel_scale=0.48,
        pivot_voxel=[7.0, 0.0, 5.5],
        texels_per_voxel=1,
    )

    # 3-Bone Articulated Arms + Wide Flowing Alpha-Cutout Shrine Sleeves + 3D-Pixel Beveled Naginata
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        ha_b = f"arm_{tag}_hand"
        sl_b = f"sleeve_{tag}"

        shx = 6.2 * sgn
        # Right arm (-X) holds naginata forward-outward in proud guard; left arm (+X) holds graceful spell poise
        up_rot = [20.0, 0.0, -22.0] if sgn < 0 else [12.0, 0.0, 18.0]
        asm.add_bone(up_b, [shx, 24.8, 0.0], parent="torso", rotation=up_rot)
        jx0, jx1 = _xw(sgn, 4.4, 6.22)
        asm.add_cube(up_b, f"shoulder_socket_{tag}", [jx0, 23.2, -1.55], [jx1, 25.7, 1.55], material="miko_silk_white")
        ux0, ux1 = _xw(sgn, 6.25, 8.75)
        asm.add_cube(up_b, f"upper_arm_{tag}", [ux0, 19.1, -1.68], [ux1, 25.6, 1.68], material="miko_silk_white")

        # Wide hanging alpha-cutout shrine sleeve socketed via upper silk cuff
        asm.add_bone(sl_b, [8.85 * sgn, 22.0, 0.0], parent=up_b, rotation=[4.0, 0.0, 6.0 * sgn])
        scx0, scx1 = _xw(sgn, 8.30, 9.25)
        asm.add_cube(sl_b, f"sleeve_cuff_cap_{tag}", [scx0, 21.2, -1.45], [scx1, 22.8, 1.45], material="miko_silk_white")
        asm.add_cutout_plane(
            sl_b, f"shrine_sleeve_plane_{tag}",
            [9.34 * sgn, 14.2, -2.7], [9.34 * sgn, 22.6, 2.7],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="miko_silk_white",
            emissive_tip=False, thickness=0.05,
        )

        # Plush overlapping kimono elbow sleeve cuff (-0.7v/+0.75v across elbow pivot) prevents wide-arm crease
        fo_rot = [26.0, 0.0, 6.0] if sgn < 0 else [18.0, 0.0, 4.0]
        asm.add_bone(fo_b, [7.5 * sgn, 19.8, 0.0], parent=up_b, rotation=fo_rot)
        ex0, ex1 = _xw(sgn, 6.10, 8.90)
        asm.add_cube(fo_b, f"elbow_sleeve_cuff_{tag}", [ex0, 18.6, -1.84], [ex1, 20.55, 1.84], material="miko_silk_white")
        fx0, fx1 = _xw(sgn, 6.32, 8.68)
        asm.add_cube(fo_b, f"forearm_{tag}", [fx0, 16.25, -1.52], [fx1, 18.57, 1.52], material="miko_silk_white")
        wx0, wx1 = _xw(sgn, 6.38, 8.62)
        asm.add_cube(fo_b, f"wrist_base_{tag}", [wx0, 14.8, -1.42], [wx1, 16.0, 1.42], material="miko_silk_white")
        asm.add_inflate_trim(
            fo_b, f"wrist_cuff_{tag}", [wx0, 14.8, -1.42], [wx1, 16.0, 1.42],
            inflate=0.16, material="miko_vermilion",
        )

        asm.add_bone(ha_b, [7.5 * sgn, 15.0, 0.0], parent=fo_b, rotation=[8.0, 0.0, 0.0])
        hx0, hx1 = _xw(sgn, 6.65, 8.35)
        asm.add_cube(ha_b, f"hand_{tag}", [hx0, 12.6, -1.15], [hx1, 15.4, 1.15], material="miko_porcelain")

    # 3D-Pixel 3-Layer Beveled Shrine Naginata Polearm poised UPWARD & OUTWARD beside right shoulder!
    asm.add_bone("naginata_weapon", [-7.7, 13.4, -1.55], parent="arm_r_hand", rotation=[-60.0, 0.0, 56.0])
    naginata_canvas = _sculpt_beveled_naginata_canvas()
    # Pivot at voxel (4.5, 13.5, 2.5) = mid grip shaft so it embeds cleanly inside hand_r!
    asm.add_voxel_sculpt(
        "naginata_weapon",
        "naginata",
        naginata_canvas,
        anchor_bb=[-7.7, 13.4, -1.55],
        voxel_scale=0.52,
        pivot_voxel=[4.5, 13.5, 2.5],
        texels_per_voxel=1,
    )

    # 3 Orbiting Glowing Cyan Ofuda Paper-Charms (hover_ prefix -> exempt from air-gap & idle-leak!)
    asm.add_bone("hover_talisman_carousel", [0.0, 23.5, 0.0], parent="root")
    for idx in range(3):
        ang_deg = idx * 120.0 + 30.0
        rad = math.radians(ang_deg)
        ox = math.cos(rad) * 14.8
        oz = math.sin(rad) * 14.2
        oy = 24.5 + (idx - 1) * 1.8
        tb = f"hover_ofuda_{idx + 1}"
        asm.add_bone(tb, [ox, oy, oz], parent="hover_talisman_carousel", rotation=[0.0, -ang_deg, 10.0])
        asm.add_cutout_plane(
            tb, f"ofuda_charm_{idx + 1}",
            [ox - 1.5, oy - 2.6, oz], [ox + 1.5, oy + 2.6, oz],
            plane_axis="z", profile="ofuda_talisman", material="ofuda_paper",
            emissive_tip=True, thickness=0.05,
        )

    # Curved Crescent Spirit-Slash VFX (0.05v alpha-cutout ribbons clear of rest pose, aligned to forward sweep!)
    asm.add_bone("vfx_spirit_slash", [-1.5, 19.5, -16.5], parent="root")
    asm.add_cutout_plane(
        "vfx_spirit_slash", "spirit_slash_outer",
        [-13.5, 17.5, -23.0], [10.5, 17.5, -11.5],
        plane_axis="y", profile="slash_crescent_ribbon", material="ofuda_cyan_glow",
        origin=[-1.5, 17.5, -17.2], rotation=[-12.0, 0.0, 10.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_spirit_slash", "spirit_slash_inner",
        [-11.5, 22.0, -22.0], [8.5, 22.0, -12.5],
        plane_axis="y", profile="slash_crescent_ribbon", material="miko_vermilion",
        origin=[-1.5, 22.0, -17.2], rotation=[-8.0, 0.0, -8.0],
        flip_u=True, emissive_tip=True, thickness=0.05,
    )

    # Animations: idle (grounded feet y=0, graceful breathing, orbiting ofuda, hidden vfx)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, -0.25, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.12, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -0.20, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -2.5, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.5, 2.5, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -2.5, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.75, (2.5, 3.0, 1.0), "catmullrom"),
            ("rotation", 1.55, (-1.8, -3.0, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (2.0, 4.0, 1.5), "catmullrom"),
            ("rotation", 1.7, (-1.5, -4.5, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, -3.0, 0.0), "catmullrom"),
        ],
        "hakama_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-4.5, 0.0, 1.5), "catmullrom"),
            ("rotation", 1.75, (3.0, 0.0, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hakama_back": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.95, (5.0, 0.0, -1.5), "catmullrom"),
            ("rotation", 1.85, (-3.0, 0.0, 1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "obi_bow": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (4.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hover_talisman_carousel": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.2, (0.0, 180.0, 0.0), "linear"),
            ("rotation", 2.4, (0.0, 360.0, 0.0), "linear"),
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 1.1, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "naginata_weapon": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (3.5, 0.0, -2.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_spirit_slash": _hide_vfx_track(2.4),
    }
    for idx in range(3):
        phase = idx * 0.6
        idle_tracks[f"hover_ofuda_{idx + 1}"] = [
            ("position", 0.0, (0.0, 0.4 * math.sin(phase), 0.0), "catmullrom"),
            ("position", 1.2, (0.0, -0.4 * math.sin(phase + 1.0), 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.4 * math.sin(phase), 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 1.2, (6.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -5.0), "catmullrom"),
        ]
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-2.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_foot"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-2.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-5.0 * sgn, 0.0, -3.5 * sgn), "catmullrom"),
            ("rotation", 1.5, (4.5 * sgn, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-7.5 * sgn, 0.0, 2.0 * sgn), "catmullrom"),
            ("rotation", 1.7, (6.5 * sgn, 0.0, -2.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"sleeve_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
            ("rotation", 1.0, (8.0, 0.0, 6.0 * sgn), "catmullrom"),
            ("rotation", 1.9, (-6.0, 0.0, -5.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"hair_ribbon_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, -3.0 * sgn), "catmullrom"),
            ("rotation", 1.1, (10.0, 0.0, 6.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -3.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"obi_ribbon_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 1.25, (9.0, 0.0, -6.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 3.0 * sgn), "catmullrom"),
        ]

    # Walk animation
    walk_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.15, 0.0), "catmullrom"),
            ("position", 0.35, (0.0, -0.35, 0.0), "catmullrom"),
            ("position", 0.70, (0.0, 0.15, 0.0), "catmullrom"),
            ("position", 1.05, (0.0, -0.35, 0.0), "catmullrom"),
            ("position", 1.40, (0.0, 0.15, 0.0), "catmullrom"),
            ("rotation", 0.0, (2.0, -4.5, -1.5), "catmullrom"),
            ("rotation", 0.70, (2.0, 4.5, 1.5), "catmullrom"),
            ("rotation", 1.40, (2.0, -4.5, -1.5), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (3.0, 5.0, 1.5), "catmullrom"),
            ("rotation", 0.70, (3.0, -5.0, -1.5), "catmullrom"),
            ("rotation", 1.40, (3.0, 5.0, 1.5), "catmullrom"),
        ],
        "hover_talisman_carousel": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 1.4, (0.0, 360.0, 0.0), "linear"),
        ],
        "vfx_spirit_slash": _hide_vfx_track(1.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        walk_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (-15.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (15.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-15.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (10.0 if sgn > 0 else 20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (20.0 if sgn > 0 else 10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (10.0 if sgn > 0 else 20.0, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (12.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-12.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (12.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]

    # Attack animation: synchronized naginata-arm forward sweep through twin cyan spirit-slash arc!
    attack_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.38, (0.0, -0.9, 0.6), "catmullrom"),
            ("position", 0.80, (0.0, -0.5, -1.2), "catmullrom"),
            ("position", 1.32, (0.0, -0.3, -0.5), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (4.0, 20.0, 0.0), "catmullrom"),
            ("rotation", 0.80, (8.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 1.24, (5.0, -28.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-6.0, 24.0, 5.0), "catmullrom"),
            ("rotation", 0.80, (10.0, -28.0, -6.0), "catmullrom"),
            ("rotation", 1.24, (7.0, -32.0, -4.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (3.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 0.82, (-4.0, 22.0, 0.0), "catmullrom"),
            ("rotation", 1.26, (-3.0, 24.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            # Windup wide outward-high, then drive weapon arm forward & across front right along slash arc!
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (18.0, 14.0, -32.0), "catmullrom"),
            ("rotation", 0.78, (-66.0, -26.0, 24.0), "catmullrom"),
            ("rotation", 1.20, (-56.0, -36.0, 32.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (12.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 0.80, (-18.0, -14.0, 14.0), "catmullrom"),
            ("rotation", 1.22, (-12.0, -18.0, 16.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "naginata_weapon": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-12.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 0.78, (56.0, -22.0, -76.0), "catmullrom"),
            ("rotation", 1.20, (48.0, -26.0, -84.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            # Empty left arm pulls back cleanly for balance so weapon arm owns the forward strike zone
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-24.0, -16.0, 20.0), "catmullrom"),
            ("rotation", 0.80, (28.0, 24.0, 24.0), "catmullrom"),
            ("rotation", 1.24, (22.0, 18.0, 18.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-14.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 0.85, (10.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hover_talisman_carousel": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (0.0, 120.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (0.0, 560.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 720.0, 0.0), "catmullrom"),
            ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
            ("scale", 0.85, (1.28, 1.15, 1.28), "catmullrom"),
            ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
        ],
        "vfx_spirit_slash": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.56, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.78, (1.24, 1.24, 1.24), "catmullrom"),
            ("scale", 1.18, (1.32, 1.26, 1.32), "catmullrom"),
            ("scale", 1.44, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.56, (0.0, 32.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (0.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 1.22, (0.0, -56.0, 0.0), "catmullrom"),
            ("rotation", 1.44, (0.0, -78.0, 0.0), "linear"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        attack_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (-12.0, 0.0, 4.0 * sgn), "catmullrom"),
            ("rotation", 0.85, (-16.0 if sgn > 0 else 10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"sleeve_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.55, (14.0, 0.0, 12.0 * sgn), "catmullrom"),
            ("rotation", 1.08, (-18.0, 0.0, -14.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"hair_ribbon_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (8.0, 8.0 * sgn, 8.0 * sgn), "catmullrom"),
            ("rotation", 1.15, (12.0, -8.0 * sgn, -8.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"obi_ribbon_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (8.0, 0.0, -8.0 * sgn), "catmullrom"),
            ("rotation", 1.22, (12.0, 0.0, 8.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.4, idle_tracks)
    asm.add_animation("walk", "loop", 1.4, walk_tracks)
    asm.add_animation("attack", "once", 2.0, attack_tracks)
    return asm


# ---------------------------------------------------------------------------
# Hybrid Rig 2: Oni Shogun Overlord Hybrid (Armored Samurai Warlord Boss)
# ---------------------------------------------------------------------------


def build_oni_shogun_overlord_hybrid(
    palette_override: Optional[Mapping[str, str]] = None,
) -> HybridStudioAssembler:
    """Build Armored Samurai Warlord combining 3D-pixel Oni mask & dual odachi with articulated armor."""
    asm = HybridStudioAssembler(
        "oni_shogun_overlord_hybrid",
        accent_material="shogun_gold",
        gem_material="shogun_flame_glow",
        palette_override=palette_override,
        px_per_voxel=2.0,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-16.0, 0.0, -16.0], [16.0, 40.0, 16.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 21.0, 0.0], parent="root")

    # Pelvis & gold-trimmed waist armor + hanging articulated kusazuri tasset plates
    asm.add_bone("pelvis", [0.0, 15.0, 0.0], parent="root")
    asm.add_cube(
        "pelvis", "pelvis_armor", [-5.4, 13.4, -3.5], [5.4, 15.4, 3.5],
        material="shogun_lacquer", detail="shogun_lacquer",
    )
    asm.add_cube("pelvis", "obi_belt_base", [-5.6, 15.7, -3.65], [5.6, 17.0, 3.65], material="shogun_crimson")
    asm.add_inflate_trim(
        "pelvis", "obi_belt_gold_trim", [-5.6, 15.7, -3.65], [5.6, 17.0, 3.65],
        inflate=0.22, material="shogun_gold",
    )
    asm.add_cube("pelvis", "belt_mon_buckle", [-1.6, 15.2, -4.55], [1.6, 17.1, -3.95], material="shogun_gold")

    # Articulated kusazuri tassets (glossy black lacquer plates + narrow bottom gold trim bars!)
    asm.add_bone("kusazuri_front", [0.0, 14.4, -3.5], parent="pelvis", rotation=[-16.0, 0.0, 0.0])
    asm.add_cube(
        "kusazuri_front", "kusazuri_plate_f", [-3.0, 12.0, -4.55], [3.0, 14.6, -3.65],
        material="shogun_lacquer", detail="shogun_lacquer",
    )
    asm.add_cube("kusazuri_front", "kusazuri_bar_f", [-3.0, 11.0, -4.55], [3.0, 11.72, -3.65], material="shogun_lacquer")
    asm.add_inflate_trim(
        "kusazuri_front", "kusazuri_trim_f", [-3.0, 11.0, -4.55], [3.0, 11.72, -3.65],
        inflate=0.18, material="shogun_gold",
    )
    asm.add_cutout_plane(
        "kusazuri_front", "kusazuri_fringe_f", [-2.9, 8.2, -4.65], [2.9, 10.75, -4.65],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
        emissive_tip=False, thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        kb = f"kusazuri_{tag}"
        asm.add_bone(kb, [5.85 * sgn, 14.8, 0.0], parent="pelvis", rotation=[0.0, 0.0, 20.0 * sgn])
        stx0, stx1 = _xw(sgn, 5.15, 5.90)
        asm.add_cube(kb, f"kusazuri_strap_{tag}", [stx0, 15.35, -1.5], [stx1, 16.05, 1.5], material="shogun_gold")
        kx0, kx1 = _xw(sgn, 5.95, 6.85)
        asm.add_cube(
            kb, f"kusazuri_plate_{tag}", [kx0, 11.5, -3.1], [kx1, 15.0, 3.1],
            material="shogun_lacquer", detail="shogun_lacquer",
        )
        asm.add_cube(kb, f"kusazuri_bar_{tag}", [kx0, 10.2, -3.1], [kx1, 11.2, 3.1], material="shogun_lacquer")
        asm.add_inflate_trim(
            kb, f"kusazuri_trim_{tag}", [kx0, 10.2, -3.1], [kx1, 11.2, 3.1],
            inflate=0.18, material="shogun_gold",
        )
        asm.add_cutout_plane(
            kb, f"kusazuri_fringe_{tag}", [7.15 * sgn, 7.6, -2.6], [7.15 * sgn, 10.0, 2.6],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            emissive_tip=False, thickness=0.05,
        )

    # 2-segment heavy armored samurai legs (grounded cleanly at y=0.0)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx = 3.5 * sgn
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        ft_b = f"leg_{tag}_foot"

        asm.add_bone(th_b, [hx, 14.0, 0.0], parent="pelvis", rotation=[-5.0, 6.0 * sgn, 4.0 * sgn])
        tx0, tx1 = _xw(sgn, 1.6, 5.4)
        asm.add_cube(
            th_b, f"haidate_thigh_{tag}", [tx0, 8.2, -2.1], [tx1, 14.5, 2.1],
            material="shogun_iron", detail="shogun_lacquer",
        )
        asm.add_cube(
            th_b, f"knee_poleyn_{tag}", [tx0 + 0.3, 8.2, -3.2], [tx1 - 0.3, 10.6, -2.35],
            material="shogun_gold",
        )

        asm.add_bone(sh_b, [hx, 8.2, 0.0], parent=th_b, rotation=[8.0, 0.0, -3.0 * sgn])
        sx0, sx1 = _xw(sgn, 1.8, 5.2)
        asm.add_cube(
            sh_b, f"suneate_shin_{tag}", [sx0, 2.5, -2.0], [sx1, 7.2, 2.0],
            material="shogun_lacquer", detail="shogun_lacquer",
        )
        asm.add_cube(sh_b, f"suneate_cuff_base_{tag}", [sx0, 7.5, -2.0], [sx1, 8.7, 2.0], material="shogun_lacquer")
        asm.add_inflate_trim(
            sh_b, f"suneate_trim_{tag}", [sx0, 7.5, -2.0], [sx1, 8.7, 2.0],
            inflate=0.20, material="shogun_gold",
        )

        asm.add_bone(ft_b, [hx, 2.6, 0.0], parent=sh_b, rotation=[-3.0, 5.0 * sgn, -1.0 * sgn])
        fx0, fx1 = _xw(sgn, 1.4, 5.6)
        asm.add_cube(ft_b, f"waraji_boot_{tag}", [fx0, 0.0, -3.2], [fx1, 2.9, 2.5], material="shogun_lacquer")
        asm.add_cube(ft_b, f"boot_toecap_{tag}", [fx0 + 0.3, 0.15, -4.05], [fx1 - 0.3, 1.9, -3.28], material="shogun_gold")

    # Broad Obsidian-Black Lacquered O-Yoroi Torso Cuirass + Narrow Gold Shoulder Collar Trim!
    asm.add_bone("torso", [0.0, 16.8, 0.0], parent="pelvis", rotation=[4.0, 0.0, 0.0])
    asm.add_cube("torso", "do_abdomen", [-4.9, 16.5, -3.1], [4.9, 19.8, 3.1], material="shogun_iron", detail="shogun_lacquer")
    asm.add_cube("torso", "do_cuirass", [-6.6, 20.1, -4.1], [6.6, 27.3, 4.1], material="shogun_lacquer", detail="shogun_lacquer")
    asm.add_cube("torso", "do_collar_base", [-6.6, 27.6, -4.1], [6.6, 28.8, 4.1], material="shogun_lacquer")
    asm.add_inflate_trim(
        "torso", "do_cuirass_gold_rim", [-6.6, 27.6, -4.1], [6.6, 28.8, 4.1],
        inflate=0.22, material="shogun_gold",
    )
    asm.add_cube("torso", "chest_oni_crest", [-2.2, 22.8, -4.75], [2.2, 26.6, -4.18], material="shogun_crimson")
    asm.add_cube("torso", "chest_ember_core", [-1.1, 23.8, -5.15], [1.1, 25.6, -4.8], material="shogun_flame_glow")

    # Tall Back Sashimono War-Banner (+X tilts pole top cleanly BACKWARD +Z away from helmet!)
    asm.add_bone("sashimono_pole", [0.0, 25.5, 4.4], parent="torso", rotation=[14.0, 0.0, 0.0])
    asm.add_cube("sashimono_pole", "banner_socket", [-1.4, 24.0, 3.8], [1.4, 27.4, 6.3], material="shogun_gold")
    asm.add_cube("sashimono_pole", "banner_vertical_pole", [-0.45, 27.48, 5.65], [0.45, 41.15, 6.4], material="shogun_lacquer")
    asm.add_cube("sashimono_pole", "banner_crossbar", [-3.9, 41.22, 5.65], [3.9, 41.95, 6.4], material="shogun_gold")
    asm.add_bone("sashimono_flag_top", [0.0, 41.1, 6.45], parent="sashimono_pole", rotation=[-12.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "sashimono_flag_top", "sashimono_cloth_top",
        [-3.7, 34.4, 6.55], [3.7, 41.1, 6.55],
        plane_axis="z", profile="sashimono_banner", material="shogun_banner_cloth",
        emissive_tip=True, thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "sashimono_flag_top", f"pennant_streamer_{tag}",
            [4.15 * sgn - 0.9, 34.8, 6.75], [4.15 * sgn + 0.9, 41.1, 6.75],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            emissive_tip=False, thickness=0.05,
        )
    asm.add_bone("sashimono_flag_bot", [0.0, 34.5, 6.55], parent="sashimono_flag_top", rotation=[-10.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "sashimono_flag_bot", "sashimono_cloth_bot",
        [-3.5, 28.0, 6.6], [3.5, 34.5, 6.6],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_banner_cloth",
        emissive_tip=False, thickness=0.05,
    )
    # Traditional back agemaki war-cord tassels hanging cleanly off rear cuirass
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "torso", f"agemaki_tassel_{tag}",
            [3.2 * sgn - 1.3, 19.6, 4.65], [3.2 * sgn + 1.3, 25.8, 4.65],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            emissive_tip=False, thickness=0.05,
        )

    # Neck + Dark Lacquered Kabuto Helmet + Golden Crescent Maedate + 3D-PIXEL ONI WAR MASK!
    asm.add_bone("neck", [0.0, 28.6, 0.0], parent="torso")
    asm.add_cube("neck", "nodowa_gorget", [-2.4, 28.2, -2.3], [2.4, 30.2, 2.3], material="shogun_iron")

    asm.add_bone("h_head", [0.0, 29.8, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube("h_head", "kabuto_helm", [-3.5, 29.5, -3.5], [3.5, 34.4, 3.5], material="shogun_lacquer", detail="shogun_lacquer")
    asm.add_cube("h_head", "kabuto_crown_base", [-3.5, 34.7, -3.5], [3.5, 35.8, 3.5], material="shogun_lacquer")
    asm.add_inflate_trim(
        "h_head", "kabuto_gold_ribs", [-3.5, 34.7, -3.5], [3.5, 35.8, 3.5],
        inflate=0.18, material="shogun_gold",
    )
    # Flared kabuto neck guard (shikoro): -X rotates bottom BACKWARD +Z cleanly clear of helmet!
    asm.add_cube(
        "h_head", "kabuto_shikoro", [-4.4, 29.6, 3.95], [4.4, 32.9, 4.95],
        origin=[0.0, 32.9, 3.95], rotation=[-22.0, 0.0, 0.0], material="shogun_lacquer", detail="shogun_lacquer",
    )
    # Golden crescent maedate crest alpha-cutout atop brow + side helmet fukigaeshi ear-wings
    asm.add_cutout_plane(
        "h_head", "maedate_crest", [-6.2, 35.4, -4.3], [6.2, 40.8, -4.3],
        plane_axis="z", profile="kabuto_crescent", material="shogun_gold",
        emissive_tip=False, thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "h_head", f"kabuto_ear_wing_{tag}",
            [4.05 * sgn, 30.2, -2.6], [4.05 * sgn, 34.4, 1.4],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="shogun_gold",
            emissive_tip=False, thickness=0.05,
        )

    # 3D-Pixel Sculpted Horned Crimson-and-Gold Oni War Mask mounted on front of kabuto!
    asm.add_bone("menpo_oni_mask", [0.0, 32.2, -3.4], parent="h_head")
    oni_mask_canvas = _sculpt_oni_war_mask_canvas()
    # Anchor back (z=5.0) at z=-3.36 with y=29.42 so zero coplanar faces with kabuto_gold_ribs (-3.68)!
    asm.add_voxel_sculpt(
        "menpo_oni_mask",
        "menpo_oni",
        oni_mask_canvas,
        anchor_bb=[0.0, 29.42, -3.36],
        voxel_scale=0.45,
        pivot_voxel=[7.0, 0.0, 5.0],
        texels_per_voxel=1,
    )

    # Layered Sode Pauldrons + 3-Bone Articulated Arms + Dual 3D-Pixel Beveled Odachi/Katana Blades
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        pld_b = f"sode_pauldron_{tag}"
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        ha_b = f"arm_{tag}_hand"

        shx = 8.8 * sgn
        asm.add_bone(pld_b, [shx, 28.8, 0.0], parent="torso", rotation=[0.0, 0.0, -14.0 * sgn])
        px0, px1 = _xw(sgn, 6.4, 12.4)
        asm.add_cube(
            pld_b, f"sode_guard_{tag}", [px0, 29.0, -3.4], [px1, 31.6, 3.4],
            origin=[shx, 29.6, 0.0], rotation=[0.0, 0.0, -14.0 * sgn],
            material="shogun_lacquer", detail="shogun_lacquer",
        )
        asm.add_cube(
            pld_b, f"sode_rim_base_{tag}", [px0, 27.8, -3.4], [px1, 28.68, 3.4],
            origin=[shx, 29.6, 0.0], rotation=[0.0, 0.0, -14.0 * sgn],
            material="shogun_lacquer",
        )
        asm.add_inflate_trim(
            pld_b, f"sode_trim_{tag}", [px0, 27.8, -3.4], [px1, 28.68, 3.4],
            inflate=0.20, origin=[shx, 29.6, 0.0], rotation=[0.0, 0.0, -14.0 * sgn],
            material="shogun_gold",
        )
        asm.add_cutout_plane(
            pld_b, f"sode_fringe_{tag}", [13.0 * sgn, 23.6, -2.5], [13.0 * sgn, 27.1, 2.5],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="shogun_crimson",
            emissive_tip=False, thickness=0.05,
        )

        asm.add_bone(up_b, [shx, 25.4, 0.0], parent="torso", rotation=[14.0, 0.0, 14.0 * sgn])
        jx0, jx1 = _xw(sgn, 6.0, 8.2)
        asm.add_cube(up_b, f"shoulder_socket_{tag}", [jx0, 23.4, -1.5], [jx1, 25.5, 1.5], material="shogun_iron")
        ux0, ux1 = _xw(sgn, 8.26, 10.9)
        asm.add_cube(
            up_b, f"kote_upper_{tag}", [ux0, 19.2, -1.65], [ux1, 25.3, 1.65],
            material="shogun_iron", detail="shogun_lacquer",
        )

        asm.add_bone(fo_b, [9.5 * sgn, 19.4, 0.0], parent=up_b, rotation=[18.0, 0.0, 4.0 * sgn])
        fx0, fx1 = _xw(sgn, 8.0, 11.0)
        asm.add_cube(
            fo_b, f"kote_forearm_{tag}", [fx0, 15.3, -1.75], [fx1, 19.9, 1.75],
            material="shogun_lacquer", detail="shogun_lacquer",
        )
        asm.add_cube(fo_b, f"kote_cuff_base_{tag}", [fx0, 13.6, -1.75], [fx1, 14.95, 1.75], material="shogun_lacquer")
        asm.add_inflate_trim(
            fo_b, f"kote_cuff_{tag}", [fx0, 13.6, -1.75], [fx1, 14.95, 1.75],
            inflate=0.20, material="shogun_gold",
        )

        asm.add_bone(ha_b, [9.5 * sgn, 13.8, 0.0], parent=fo_b, rotation=[6.0, 0.0, 0.0])
        gx0, gx1 = _xw(sgn, 8.2, 10.8)
        asm.add_cube(ha_b, f"gauntlet_hand_{tag}", [gx0, 11.0, -1.6], [gx1, 14.3, 1.6], material="shogun_iron")

    # Grand 3-Layer Beveled 3D-Pixel Odachi (right, +38% reach) and Katana (left) poised UPWARD, FORWARD & OUTWARD!
    asm.add_bone("katana_r", [-9.65, 11.45, -1.95], parent="arm_r_hand", rotation=[-58.0, -18.0, 58.0])
    odachi_r = _sculpt_beveled_katana_canvas(total_h=46, curve_dir=1.0)
    asm.add_voxel_sculpt(
        "katana_r",
        "odachi_r",
        odachi_r,
        anchor_bb=[-9.65, 11.45, -1.95],
        voxel_scale=0.52,
        pivot_voxel=[4.0, 5.0, 2.5],
        texels_per_voxel=1,
    )

    asm.add_bone("katana_l", [9.5, 11.75, -1.45], parent="arm_l_hand", rotation=[-68.0, 14.0, -38.0])
    katana_l = _sculpt_beveled_katana_canvas(total_h=36, curve_dir=-1.0)
    asm.add_voxel_sculpt(
        "katana_l",
        "katana_l",
        katana_l,
        anchor_bb=[9.5, 11.75, -1.45],
        voxel_scale=0.52,
        pivot_voxel=[4.0, 5.0, 2.5],
        texels_per_voxel=1,
    )

    # Dual Cross-Slash Curved Flame/Crimson Alpha-Cutout Ribbon VFX (staggered in Z -> 0 overlap!)
    asm.add_bone("vfx_cross_slash", [0.0, 18.0, -14.5], parent="root")
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_a",
        [-11.5, 13.0, -13.6], [11.5, 22.8, -13.6],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_flame_glow",
        origin=[0.0, 18.0, -13.6], rotation=[0.0, 0.0, 28.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_b",
        [-11.5, 13.0, -15.6], [11.5, 22.8, -15.6],
        plane_axis="z", profile="slash_crescent_ribbon", material="shogun_ember_gold",
        origin=[0.0, 18.0, -15.6], rotation=[0.0, 0.0, -28.0],
        flip_u=True, emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_ember_a",
        [-10.0, 13.8, -12.0], [10.0, 13.8, -6.5],
        plane_axis="y", profile="slash_crescent_ribbon", material="shogun_flame_glow",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_cross_slash", "cross_slash_ember_b",
        [-9.2, 23.2, -12.0], [9.2, 23.2, -6.5],
        plane_axis="y", profile="slash_crescent_ribbon", material="shogun_ember_gold",
        flip_u=True, emissive_tip=True, thickness=0.05,
    )

    # Animations: idle (grounded wide stance, organic sashimono banner wave, hidden vfx)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, -0.30, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.12, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -0.25, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -2.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.5, 2.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -2.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.75, (3.0, 2.5, 1.0), "catmullrom"),
            ("rotation", 1.55, (-2.0, -2.5, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, -3.5, 0.0), "catmullrom"),
            ("rotation", 0.9, (2.0, 4.5, 1.0), "catmullrom"),
            ("rotation", 1.7, (-1.5, -4.5, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -3.5, 0.0), "catmullrom"),
        ],
        "kusazuri_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-4.5, 0.0, 1.0), "catmullrom"),
            ("rotation", 1.8, (3.0, 0.0, -1.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_top": [
            ("rotation", 0.0, (-4.0, -5.0, -2.0), "catmullrom"),
            ("rotation", 0.8, (6.0, 6.0, 3.0), "catmullrom"),
            ("rotation", 1.6, (-6.0, -4.0, -3.0), "catmullrom"),
            ("rotation", 2.4, (-4.0, -5.0, -2.0), "catmullrom"),
        ],
        "sashimono_flag_bot": [
            ("rotation", 0.0, (4.0, 4.0, 2.0), "catmullrom"),
            ("rotation", 0.28, (-6.0, -7.0, -3.0), "catmullrom"),
            ("rotation", 1.08, (9.0, 8.0, 4.0), "catmullrom"),
            ("rotation", 1.88, (-8.0, -6.0, -4.0), "catmullrom"),
            ("rotation", 2.4, (4.0, 4.0, 2.0), "catmullrom"),
        ],
        "vfx_cross_slash": _hide_vfx_track(2.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-2.8, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.2, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (-2.2, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (5.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-2.2, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (4.4, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_foot"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-2.7, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (1.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-5.5 * sgn, 0.0, -3.0 * sgn), "catmullrom"),
            ("rotation", 1.5, (5.0 * sgn, 0.0, 2.5 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (-7.0 * sgn, 0.0, 2.0 * sgn), "catmullrom"),
            ("rotation", 1.7, (6.0 * sgn, 0.0, -2.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"sode_pauldron_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
            ("rotation", 1.75, (0.0, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    # Walk animation
    walk_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.15, 0.0), "catmullrom"),
            ("position", 0.35, (0.0, -0.45, 0.0), "catmullrom"),
            ("position", 0.70, (0.0, 0.15, 0.0), "catmullrom"),
            ("position", 1.05, (0.0, -0.45, 0.0), "catmullrom"),
            ("position", 1.40, (0.0, 0.15, 0.0), "catmullrom"),
            ("rotation", 0.0, (2.0, -5.0, -1.5), "catmullrom"),
            ("rotation", 0.70, (2.0, 5.0, 1.5), "catmullrom"),
            ("rotation", 1.40, (2.0, -5.0, -1.5), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (4.0, 6.0, 2.0), "catmullrom"),
            ("rotation", 0.70, (4.0, -6.0, -2.0), "catmullrom"),
            ("rotation", 1.40, (4.0, 6.0, 2.0), "catmullrom"),
        ],
        "sashimono_flag_top": [
            ("rotation", 0.0, (10.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 0.70, (16.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 1.40, (10.0, -6.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_bot": [
            ("rotation", 0.0, (14.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 0.70, (20.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 1.40, (14.0, 6.0, 0.0), "catmullrom"),
        ],
        "vfx_cross_slash": _hide_vfx_track(1.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        walk_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (-16.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (16.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-16.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (12.0 if sgn > 0 else 22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (22.0 if sgn > 0 else 12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (12.0 if sgn > 0 else 22.0, 0.0, 0.0), "catmullrom"),
        ]
        walk_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (14.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.7, (-14.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (14.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]

    # Attack animation: wide outward dual-blade windup -> forward X-cross cleave (ZERO head self-clip!)
    attack_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.42, (0.0, -1.2, 0.9), "catmullrom"),
            ("position", 0.88, (0.0, -0.9, -1.4), "catmullrom"),
            ("position", 1.45, (0.0, -0.4, -0.4), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.88, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.88, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.42, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.98, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.55, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "sashimono_flag_bot": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (-20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.12, (34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.65, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_cross_slash": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.58, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.82, (1.28, 1.24, 1.28), "catmullrom"),
            ("scale", 1.16, (1.42, 1.32, 1.42), "catmullrom"),
            ("scale", 1.48, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.58, (0.0, 0.0, -18.0), "catmullrom"),
            ("rotation", 1.00, (0.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 1.48, (0.0, 0.0, 26.0), "catmullrom"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        # Arms open WIDE laterally in windup (+42*sgn Z-abduction), then cleave cleanly forward-down!
        attack_tracks[f"sode_pauldron_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (0.0, 0.0, 18.0 * sgn), "catmullrom"),
            ("rotation", 0.88, (0.0, 0.0, -14.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (16.0, 22.0 * sgn, 44.0 * sgn), "catmullrom"),
            ("rotation", 0.84, (-44.0, -18.0 * sgn, 24.0 * sgn), "catmullrom"),
            ("rotation", 1.38, (-28.0, -12.0 * sgn, 14.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-12.0, 0.0, 14.0 * sgn), "catmullrom"),
            ("rotation", 0.88, (-24.0, -8.0 * sgn, -6.0 * sgn), "catmullrom"),
            ("rotation", 1.42, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"katana_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (12.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 0.84, (-26.0, 0.0, -24.0 * sgn), "catmullrom"),
            ("rotation", 1.40, (-12.0, 0.0, -10.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.88, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        attack_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (22.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.4, idle_tracks)
    asm.add_animation("walk", "loop", 1.4, walk_tracks)
    asm.add_animation("attack", "once", 2.0, attack_tracks)
    return asm


# ---------------------------------------------------------------------------
# Hybrid Rig 3: Astral Archmage Sanctum Hybrid (Floating Spellcaster / Shrine)
# ---------------------------------------------------------------------------


def build_astral_archmage_sanctum_hybrid(
    palette_override: Optional[Mapping[str, str]] = None,
) -> HybridStudioAssembler:
    """Build Floating Astral Archmage combining 3D-pixel lantern staff, grimoire & owl familiar."""
    asm = HybridStudioAssembler(
        "astral_archmage_sanctum_hybrid",
        accent_material="astral_gold",
        gem_material="astral_cyan_glow",
        palette_override=palette_override,
        px_per_voxel=2.0,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-16.0, 0.0, -16.0], [16.0, 38.0, 16.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 21.0, 0.0], parent="root")

    # Hovering Pelvis & 3-Segment Flowing Royal-Indigo Starlight Cloak Tail + Ragged Cutout Hems
    asm.add_bone("pelvis", [0.0, 16.0, 0.0], parent="root")
    asm.add_cube(
        "pelvis", "robe_pelvis", [-4.6, 14.0, -3.2], [4.6, 16.8, 3.2],
        material="astral_indigo", detail="archmage_robe",
    )
    asm.add_cube("pelvis", "star_sash_base", [-4.8, 17.08, -3.35], [4.8, 18.2, 3.35], material="astral_royal_blue")
    asm.add_inflate_trim(
        "pelvis", "star_sash_gold", [-4.8, 17.08, -3.35], [4.8, 18.2, 3.35],
        inflate=0.22, material="astral_gold",
    )

    # 3-segment articulated hovering robe tail (cloak_tail_1 -> cloak_tail_2 -> cloak_tail_3)
    asm.add_bone("cloak_tail_1", [0.0, 14.4, 0.0], parent="pelvis", rotation=[6.0, 0.0, 0.0])
    asm.add_cube(
        "cloak_tail_1", "robe_skirt_1", [-4.2, 9.6, -2.9], [4.2, 14.8, 2.9],
        material="astral_indigo", detail="archmage_robe",
    )
    asm.add_cutout_plane(
        "cloak_tail_1", "robe_drape_l", [-4.4, 8.8, -2.5], [-4.4, 14.4, 2.5],
        plane_axis="x", profile="tattered_shroud", material="astral_royal_blue",
        emissive_tip=False, thickness=0.05,
    )
    asm.add_cutout_plane(
        "cloak_tail_1", "robe_drape_r", [4.4, 8.8, -2.5], [4.4, 14.4, 2.5],
        plane_axis="x", profile="tattered_shroud", material="astral_royal_blue",
        emissive_tip=False, thickness=0.05,
    )

    asm.add_bone("cloak_tail_2", [0.0, 9.8, 0.3], parent="cloak_tail_1", rotation=[10.0, 0.0, 0.0])
    asm.add_cube(
        "cloak_tail_2", "robe_skirt_2", [-3.4, 5.4, -2.2], [3.4, 10.2, 2.5],
        material="astral_indigo", detail="archmage_robe",
    )

    asm.add_bone("cloak_tail_3", [0.0, 5.6, 0.6], parent="cloak_tail_2", rotation=[14.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "cloak_tail_3", "robe_hem_front", [-3.2, 1.4, -1.6], [3.2, 6.0, -1.6],
        plane_axis="z", profile="tattered_shroud", material="astral_indigo",
        emissive_tip=False, thickness=0.05,
    )
    asm.add_cutout_plane(
        "cloak_tail_3", "robe_hem_back", [-3.4, 1.2, 1.6], [3.4, 6.0, 1.6],
        plane_axis="z", profile="tattered_shroud", material="astral_royal_blue",
        flip_u=True, emissive_tip=False, thickness=0.05,
    )

    # Royal-Indigo Starlight Torso Mantle + Narrow Gold Shoulder Yoke & Star Collar Rim!
    asm.add_bone("torso", [0.0, 18.0, 0.0], parent="pelvis", rotation=[3.0, 0.0, 0.0])
    asm.add_cube("torso", "mantle_abdomen", [-4.5, 17.8, -3.0], [4.5, 20.6, 3.0], material="astral_indigo", detail="archmage_robe")
    asm.add_cube("torso", "mantle_chest", [-5.4, 20.9, -3.6], [5.4, 26.1, 3.6], material="astral_indigo", detail="archmage_robe")
    asm.add_cube("torso", "mantle_yoke_base", [-5.4, 26.4, -3.6], [5.4, 27.6, 3.6], material="astral_royal_blue")
    asm.add_inflate_trim(
        "torso", "mantle_gold_trim", [-5.4, 26.4, -3.6], [5.4, 27.6, 3.6],
        inflate=0.22, material="astral_gold",
    )
    # Raised royal star collar (+X tilts top cleanly BACKWARD +Z away from hood!)
    asm.add_cube(
        "torso", "star_collar_back", [-5.6, 28.05, 4.45], [5.6, 30.95, 5.35],
        origin=[0.0, 28.05, 4.5], rotation=[24.0, 0.0, 0.0], material="astral_royal_blue",
    )
    asm.add_cube(
        "torso", "star_collar_rim_base", [-5.6, 31.22, 4.45], [5.6, 32.1, 5.35],
        origin=[0.0, 28.05, 4.5], rotation=[24.0, 0.0, 0.0], material="astral_royal_blue",
    )
    asm.add_inflate_trim(
        "torso", "star_collar_trim", [-5.6, 31.22, 4.45], [5.6, 32.1, 5.35],
        inflate=0.18, origin=[0.0, 28.05, 4.5], rotation=[24.0, 0.0, 0.0], material="astral_gold",
    )
    asm.add_cube("torso", "chest_astrolabe_gem", [-1.5, 22.8, -4.15], [1.5, 25.4, -3.68], material="astral_cyan_glow")

    # Flowing 2-segment Rear Starlight Mantle Cloak
    asm.add_bone("cape_top", [0.0, 26.8, 3.6], parent="torso", rotation=[-10.0, 0.0, 0.0])
    asm.add_cube("cape_top", "cape_upper_panel", [-5.2, 18.0, 3.9], [5.2, 27.1, 4.7], material="astral_royal_blue", detail="archmage_robe")
    asm.add_bone("cape_bot", [0.0, 18.2, 4.3], parent="cape_top", rotation=[-8.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "cape_bot", "cape_star_hem", [-5.4, 8.8, 4.35], [5.4, 18.5, 4.35],
        plane_axis="z", profile="tattered_shroud", material="astral_indigo",
        emissive_tip=False, thickness=0.05,
    )

    # Neck + Sculpted Shadowed Mystic Hood (>= 9 sculpted head parts!) + Glowing Cyan Eyes + Golden Circlet
    asm.add_bone("neck", [0.0, 27.4, 0.0], parent="torso")
    asm.add_cube("neck", "neck_shadow", [-1.8, 27.0, -1.8], [1.8, 28.8, 1.8], material="astral_indigo")

    asm.add_bone("h_head", [0.0, 28.4, 0.0], parent="neck", rotation=[-3.0, 0.0, 0.0])
    asm.add_cube(
        "h_head", "hood_head", [-3.3, 28.2, -3.3], [3.3, 33.15, 3.3],
        material="astral_indigo", detail="archmage_hood_face",
    )
    asm.add_cube("h_head", "hood_crown_base", [-3.3, 33.42, -3.3], [3.3, 34.4, 3.3], material="astral_indigo")
    asm.add_inflate_trim(
        "h_head", "hood_gold_trim", [-3.3, 33.42, -3.3], [3.3, 34.4, 3.3],
        inflate=0.18, material="astral_gold",
    )
    # Sculpted 3D hood brow cowl, side lapels, chin shadow, and twin recessed glowing eyes
    asm.add_cube(
        "h_head", "hood_brow_cowl", [-3.4, 32.4, -4.35], [3.4, 33.2, -3.4],
        origin=[0.0, 32.8, -3.9], rotation=[14.0, 0.0, 0.0], material="astral_royal_blue",
    )
    asm.add_cube("h_head", "hood_chin_cowl", [-2.6, 28.2, -4.15], [2.6, 29.3, -3.4], material="astral_royal_blue")
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx0, cx1 = _xw(sgn, 2.35, 3.35)
        asm.add_cube("h_head", f"hood_cheek_{tag}", [cx0, 29.4, -4.15], [cx1, 32.3, -3.4], material="astral_royal_blue")
        ex0, ex1 = _xw(sgn, 0.75, 1.95)
        asm.add_cube("h_head", f"eye_crystal_{tag}", [ex0, 30.5, -3.82], [ex1, 31.7, -3.4], material="astral_cyan_glow")
    asm.add_cube(
        "h_head", "hood_tail_peak", [-2.2, 32.0, 3.90], [2.2, 35.2, 6.45],
        origin=[0.0, 33.6, 3.90], rotation=[-18.0, 0.0, 0.0], material="astral_indigo",
    )
    asm.add_cube("h_head", "crown_star_diadem", [-2.4, 34.65, -3.0], [2.4, 36.1, -1.6], material="astral_gold")
    asm.add_cube("h_head", "crown_star_gem", [-0.7, 35.1, -3.55], [0.7, 36.4, -3.05], material="astral_star_glow")

    # 3-Bone Articulated Spellcaster Arms + Wide Alpha-Cutout Wizard Sleeves
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        ha_b = f"arm_{tag}_hand"
        sl_b = f"wizard_sleeve_{tag}"

        shx = 6.8 * sgn
        up_rot = [-22.0, 0.0, -22.0] if sgn < 0 else [-14.0, 0.0, 14.0]
        asm.add_bone(up_b, [shx, 26.2, 0.0], parent="torso", rotation=up_rot)
        jx0, jx1 = _xw(sgn, 4.8, 6.8)
        asm.add_cube(up_b, f"shoulder_socket_{tag}", [jx0, 24.6, -1.5], [jx1, 27.0, 1.5], material="astral_royal_blue")
        ux0, ux1 = _xw(sgn, 6.86, 9.1)
        asm.add_cube(up_b, f"upper_arm_{tag}", [ux0, 20.4, -1.55], [ux1, 26.8, 1.55], material="astral_indigo")

        asm.add_bone(sl_b, [9.2 * sgn, 24.4, 0.0], parent=up_b, rotation=[4.0, 0.0, 8.0 * sgn])
        scx0, scx1 = _xw(sgn, 8.75, 9.5)
        asm.add_cube(sl_b, f"sleeve_cuff_cap_{tag}", [scx0, 24.2, -1.3], [scx1, 25.6, 1.3], material="astral_royal_blue")
        asm.add_cutout_plane(
            sl_b, f"sleeve_drape_{tag}", [9.62 * sgn, 15.2, -1.5], [9.62 * sgn, 24.6, 2.8],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="astral_royal_blue",
            emissive_tip=False, thickness=0.05,
        )

        fo_rot = [-36.0, 0.0, -6.0] if sgn < 0 else [-44.0, -14.0, 8.0]
        asm.add_bone(fo_b, [8.0 * sgn, 20.6, 0.0], parent=up_b, rotation=fo_rot)
        fx0, fx1 = _xw(sgn, 6.9, 9.1)
        asm.add_cube(fo_b, f"forearm_{tag}", [fx0, 17.2, -1.35], [fx1, 21.0, 1.35], material="astral_indigo")
        asm.add_cube(fo_b, f"cuff_base_{tag}", [fx0, 15.6, -1.35], [fx1, 16.9, 1.35], material="astral_indigo")
        asm.add_inflate_trim(
            fo_b, f"cuff_gold_{tag}", [fx0, 15.6, -1.35], [fx1, 16.9, 1.35],
            inflate=0.18, material="astral_gold",
        )

        asm.add_bone(ha_b, [8.0 * sgn, 15.8, 0.0], parent=fo_b, rotation=[-8.0, 0.0, 0.0])
        gx0, gx1 = _xw(sgn, 7.1, 8.9)
        asm.add_cube(ha_b, f"hand_{tag}", [gx0, 13.5, -1.2], [gx1, 16.2, 1.2], material="astral_gold")

    # 3D-Pixel Ornate Arcane Lantern Staff towering UPWARD, FORWARD & OUTWARD beside right shoulder!
    asm.add_bone("archmage_staff", [-8.3, 14.2, -1.95], parent="arm_r_hand", rotation=[-48.0, 0.0, 36.0])
    staff_canvas = _sculpt_arcane_lantern_staff_canvas()
    # Pivot at voxel (5.5, 11.5, 5.5) = mid shaft embedded cleanly inside hand_r!
    asm.add_voxel_sculpt(
        "archmage_staff",
        "lantern_staff",
        staff_canvas,
        anchor_bb=[-8.3, 14.2, -1.95],
        voxel_scale=0.52,
        pivot_voxel=[5.5, 11.5, 5.5],
        texels_per_voxel=1,
    )

    # 3D-Pixel Levitating Open Rune Grimoire floating prominently beside left hand!
    asm.add_bone("float_grimoire", [8.6, 19.2, -7.2], parent="root", rotation=[36.0, 24.0, -10.0])
    grimoire_canvas = _sculpt_open_rune_grimoire_canvas()
    asm.add_voxel_sculpt(
        "float_grimoire",
        "grimoire",
        grimoire_canvas,
        anchor_bb=[8.6, 19.2, -7.2],
        voxel_scale=0.48,
        pivot_voxel=[7.0, 3.0, 5.0],
        texels_per_voxel=1,
    )

    # 3D-Pixel Hovering Astral Owl Familiar + 2-Bone Articulated Alpha-Cutout Owl Wings!
    asm.add_bone("hover_owl_body", [11.6, 28.5, -2.5], parent="root", rotation=[6.0, 18.0, 0.0])
    owl_canvas = _sculpt_astral_owl_canvas()
    asm.add_voxel_sculpt(
        "hover_owl_body",
        "astral_owl",
        owl_canvas,
        anchor_bb=[11.6, 26.2, -2.5],
        voxel_scale=0.45,
        pivot_voxel=[5.0, 0.0, 4.5],
        texels_per_voxel=1,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wb1 = f"owl_wing_{tag}_1"
        wb2 = f"owl_wing_{tag}_2"
        wx = 11.6 + sgn * 1.92
        asm.add_bone(wb1, [wx, 28.6, -2.4], parent="hover_owl_body", rotation=[0.0, -10.0 * sgn, 12.0 * sgn])
        w1_from = wx + 0.02 if sgn > 0 else wx - 2.65
        w1_to = wx + 2.65 if sgn > 0 else wx - 0.02
        asm.add_cutout_plane(
            wb1, f"owl_wing_inner_{tag}",
            [w1_from, 26.9, -2.4], [w1_to, 30.0, -2.4],
            plane_axis="z", profile="owl_wing_feathers", material="owl_feather_indigo",
            flip_u=(sgn < 0), emissive_tip=False, thickness=0.05,
        )
        wx2 = wx + sgn * 2.55
        asm.add_bone(wb2, [wx2, 28.5, -2.45], parent=wb1, rotation=[0.0, -14.0 * sgn, 8.0 * sgn])
        w2_from = wx2 - 0.25 if sgn > 0 else wx2 - 2.9
        w2_to = wx2 + 2.9 if sgn > 0 else wx2 + 0.25
        asm.add_cutout_plane(
            wb2, f"owl_wing_outer_{tag}",
            [w2_from, 26.7, -2.52], [w2_to, 29.9, -2.52],
            plane_axis="z", profile="owl_wing_feathers", material="owl_feather_indigo",
            flip_u=(sgn < 0), emissive_tip=True, thickness=0.05,
        )

    # Expanding Radial Arcane Star-Sigil Alpha-Cutout Halo Burst (compact rest pose, scales to 2.0x in cast!)
    asm.add_bone("vfx_arcane_halo_burst", [0.0, 23.0, -10.2], parent="root")
    asm.add_cutout_plane(
        "vfx_arcane_halo_burst", "arcane_sigil_front",
        [-5.2, 17.8, -10.2], [5.2, 28.2, -10.2],
        plane_axis="z", profile="arcane_star_sigil", material="astral_royal_blue",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_arcane_halo_burst", "arcane_sigil_ground",
        [-6.0, 0.45, -6.0], [6.0, 0.45, 6.0],
        plane_axis="y", profile="arcane_star_sigil", material="astral_royal_blue",
        emissive_tip=True, thickness=0.05,
    )

    # Animations: idle (ethereal hover, 3-segment robe wave, flapping owl, levitating grimoire, hidden VFX)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 1.25, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.25, 0.0), "catmullrom"),
            ("position", 1.8, (0.0, -0.85, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (-2.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (2.5, 3.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (-2.0, -3.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (3.0, 3.5, 1.5), "catmullrom"),
            ("rotation", 1.6, (-2.5, -3.5, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 0.9, (3.0, 5.0, 1.5), "catmullrom"),
            ("rotation", 1.7, (-2.5, -5.0, -1.5), "catmullrom"),
            ("rotation", 2.4, (0.0, -4.0, 0.0), "catmullrom"),
        ],
        "cloak_tail_1": [
            ("rotation", 0.0, (-4.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.2, (6.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.4, (-4.0, 0.0, -2.0), "catmullrom"),
        ],
        "cloak_tail_2": [
            ("rotation", 0.0, (4.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 0.35, (-7.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.55, (9.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 2.4, (4.0, 0.0, 2.0), "catmullrom"),
        ],
        "cloak_tail_3": [
            ("rotation", 0.0, (6.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 0.65, (-10.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.85, (12.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (6.0, 0.0, 3.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (-3.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_bot": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.4, (-7.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.5, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "float_grimoire": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.8, (0.0, 1.4, -0.4), "catmullrom"),
            ("position", 1.6, (0.0, -0.9, 0.3), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -6.0, -4.0), "catmullrom"),
            ("rotation", 1.2, (5.0, 8.0, 5.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -6.0, -4.0), "catmullrom"),
        ],
        "hover_owl_body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.6, (0.5, 1.8, -0.5), "catmullrom"),
            ("position", 1.2, (0.0, 0.2, 0.2), "catmullrom"),
            ("position", 1.8, (-0.5, 1.6, -0.3), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -8.0, -4.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 10.0, 4.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -8.0, -4.0), "catmullrom"),
        ],
        "vfx_arcane_halo_burst": _hide_vfx_track(2.4),
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        idle_tracks[f"owl_wing_{tag}_1"] = [
            ("rotation", 0.0, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 0.3, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 0.6, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 0.9, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 1.2, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 1.5, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 2.1, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"owl_wing_{tag}_2"] = [
            ("rotation", 0.0, (0.0, 0.0, 10.0 * sgn), "catmullrom"),
            ("rotation", 0.12, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 0.42, (0.0, 0.0, 28.0 * sgn), "catmullrom"),
            ("rotation", 0.72, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 1.02, (0.0, 0.0, 28.0 * sgn), "catmullrom"),
            ("rotation", 1.32, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 1.62, (0.0, 0.0, 28.0 * sgn), "catmullrom"),
            ("rotation", 1.92, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 2.22, (0.0, 0.0, 24.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 10.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (-5.0 * sgn, 0.0, -3.5 * sgn), "catmullrom"),
            ("rotation", 1.65, (4.5 * sgn, 0.0, 3.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (-6.5 * sgn, 0.0, 2.5 * sgn), "catmullrom"),
            ("rotation", 1.8, (5.5 * sgn, 0.0, -2.5 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"wizard_sleeve_{tag}"] = [
            ("rotation", 0.0, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
            ("rotation", 1.15, (9.0, 0.0, 6.0 * sgn), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
        ]

    # Attack / Cast animation: raises lantern staff, grimoire surges forward, radial star-sigil expands!
    cast_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.45, (0.0, -0.8, 0.6), "catmullrom"),
            ("position", 0.92, (0.0, 3.2, -1.0), "catmullrom"),
            ("position", 1.48, (0.0, 1.8, -0.4), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (10.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (-14.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (-6.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (8.0, 10.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-12.0, -10.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            # Raise lantern staff outward & forward-high without touching head
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-16.0, 0.0, -16.0), "catmullrom"),
            ("rotation", 0.90, (-62.0, -14.0, -24.0), "catmullrom"),
            ("rotation", 1.45, (-38.0, -8.0, -12.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (-18.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 0.94, (-26.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-24.0, 12.0, 18.0), "catmullrom"),
            ("rotation", 0.92, (-56.0, -18.0, 26.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "float_grimoire": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.48, (-1.2, 2.2, -1.5), "catmullrom"),
            ("position", 0.96, (-3.0, 4.4, -3.2), "catmullrom"),
            ("position", 1.52, (-1.2, 2.0, -1.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-14.0, 360.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 360.0, 0.0), "catmullrom"),
        ],
        "hover_owl_body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.52, (1.5, 3.6, -1.8), "catmullrom"),
            ("position", 1.05, (2.2, 5.2, -3.0), "catmullrom"),
            ("position", 1.58, (0.8, 2.2, -1.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cloak_tail_1": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.00, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cloak_tail_2": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cloak_tail_3": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_arcane_halo_burst": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.48, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.78, (1.75, 1.75, 1.75), "catmullrom"),
            ("scale", 1.24, (2.15, 2.15, 2.15), "catmullrom"),
            ("scale", 1.62, (0.0, 0.0, 0.0), "linear"),
            ("scale", 2.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.48, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (0.0, 0.0, 140.0), "catmullrom"),
            ("rotation", 1.62, (0.0, 0.0, 240.0), "catmullrom"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cast_tracks[f"owl_wing_{tag}_1"] = [
            ("rotation", 0.0, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
            ("rotation", 0.25, (0.0, 0.0, 32.0 * sgn), "catmullrom"),
            ("rotation", 0.50, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 0.75, (0.0, 0.0, 34.0 * sgn), "catmullrom"),
            ("rotation", 1.00, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 1.25, (0.0, 0.0, 32.0 * sgn), "catmullrom"),
            ("rotation", 1.50, (0.0, 0.0, -18.0 * sgn), "catmullrom"),
            ("rotation", 1.75, (0.0, 0.0, 26.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -16.0 * sgn), "catmullrom"),
        ]
        cast_tracks[f"owl_wing_{tag}_2"] = [
            ("rotation", 0.0, (0.0, 0.0, 12.0 * sgn), "catmullrom"),
            ("rotation", 0.10, (0.0, 0.0, -24.0 * sgn), "catmullrom"),
            ("rotation", 0.35, (0.0, 0.0, 36.0 * sgn), "catmullrom"),
            ("rotation", 0.60, (0.0, 0.0, -26.0 * sgn), "catmullrom"),
            ("rotation", 0.85, (0.0, 0.0, 38.0 * sgn), "catmullrom"),
            ("rotation", 1.10, (0.0, 0.0, -26.0 * sgn), "catmullrom"),
            ("rotation", 1.35, (0.0, 0.0, 34.0 * sgn), "catmullrom"),
            ("rotation", 1.65, (0.0, 0.0, -22.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 12.0 * sgn), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.4, idle_tracks)
    asm.add_animation("attack", "once", 2.0, cast_tracks)
    asm.add_animation("cast", "once", 2.0, cast_tracks)
    return asm


# ---------------------------------------------------------------------------
# Hybrid Rig 4: Starlight Fairy Companion Hybrid (Chibi Pet / Companion)
# ---------------------------------------------------------------------------


def build_starlight_fairy_companion_hybrid(
    palette_override: Optional[Mapping[str, str]] = None,
) -> HybridStudioAssembler:
    """Build Chibi Fairy Companion with 3D-pixel chibi head, star-wand, and 4 butterfly wings."""
    asm = HybridStudioAssembler(
        "starlight_fairy_companion_hybrid",
        accent_material="fairy_gold",
        gem_material="fairy_spark_cyan",
        palette_override=palette_override,
        px_per_voxel=2.0,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-12.0, 0.0, -12.0], [12.0, 26.0, 12.0], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 12.0, 0.0], parent="root")

    # Hovering Petite Fairy Pelvis + Layered Aqua/Rose Petal Skirt + Narrow Gold Waist Sash!
    asm.add_bone("pelvis", [0.0, 8.8, 0.0], parent="root")
    asm.add_cube("pelvis", "petal_skirt_core", [-3.0, 8.15, -2.5], [3.0, 9.3, 2.5], material="fairy_dress_aqua")
    asm.add_cube("pelvis", "petal_ruffle_base", [-3.0, 7.0, -2.5], [3.0, 7.85, 2.5], material="fairy_dress_aqua")
    asm.add_inflate_trim(
        "pelvis", "petal_skirt_trim", [-3.0, 7.0, -2.5], [3.0, 7.85, 2.5],
        inflate=0.20, material="fairy_petal_rose",
    )
    asm.add_cube("pelvis", "waist_gold_ribbon", [-2.35, 9.45, -1.8], [2.35, 10.35, 1.8], material="fairy_gold")

    # 4 Articulated Flared Fairy Petal Skirt Frills (+X rotates front bottom forward -Z; -X rotates back bottom backward +Z)
    asm.add_bone("skirt_petal_f", [0.0, 8.2, -2.5], parent="pelvis", rotation=[26.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "skirt_petal_f", "petal_frill_f", [-3.0, 4.6, -2.85], [3.0, 8.5, -2.85],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="fairy_petal_rose",
        emissive_tip=False, thickness=0.05,
    )
    asm.add_bone("skirt_petal_b", [0.0, 8.2, 2.5], parent="pelvis", rotation=[-8.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "skirt_petal_b", "petal_frill_b", [-3.0, 5.2, 2.75], [3.0, 8.5, 2.75],
        plane_axis="z", profile="shrine_sleeve_ribbon", material="fairy_dress_aqua",
        emissive_tip=False, thickness=0.05,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "pelvis", f"petal_frill_side_{tag}",
            [3.35 * sgn, 4.8, -2.0], [3.35 * sgn, 8.6, 2.0],
            plane_axis="x", profile="shrine_sleeve_ribbon", material="fairy_petal_rose",
            emissive_tip=False, thickness=0.05,
        )
        asm.add_cutout_plane(
            "pelvis", f"waist_ribbon_{tag}",
            [1.35 * sgn - 0.85, 6.2, 3.65], [1.35 * sgn + 0.85, 9.8, 3.65],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="fairy_gold",
            emissive_tip=False, thickness=0.05,
        )

    # Petite 2-Segment Articulated Dangling Fairy Legs (tucked lightly under hovering dress)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        lx = 1.45 * sgn
        th_b = f"leg_{tag}_thigh"
        sh_b = f"leg_{tag}_shin"
        asm.add_bone(th_b, [lx, 7.4, 0.0], parent="pelvis", rotation=[12.0 if sgn > 0 else -6.0, 0.0, 6.0 * sgn])
        tx0, tx1 = _xw(sgn, 0.7, 2.2)
        asm.add_cube(th_b, f"fairy_thigh_{tag}", [tx0, 4.6, -0.8], [tx1, 7.8, 0.8], material="fairy_skin_peach")

        asm.add_bone(sh_b, [lx, 4.8, 0.0], parent=th_b, rotation=[22.0 if sgn > 0 else 12.0, 0.0, 0.0])
        sx0, sx1 = _xw(sgn, 0.75, 2.15)
        asm.add_cube(sh_b, f"fairy_shin_{tag}", [sx0, 2.3, -0.75], [sx1, 5.1, 0.75], material="fairy_skin_peach")
        asm.add_cube(sh_b, f"fairy_slipper_{tag}", [sx0 - 0.1, 1.4, -1.1], [sx1 + 0.1, 2.24, 0.85], material="fairy_gold")

    # Petite Fairy Torso Bodice (sparkling aqua bodice + narrow gold empire-waist sash!)
    asm.add_bone("torso", [0.0, 10.2, 0.0], parent="pelvis", rotation=[4.0, 0.0, 0.0])
    asm.add_cube(
        "torso", "fairy_bodice", [-2.6, 11.15, -2.0], [2.6, 14.5, 2.0],
        material="fairy_dress_aqua", detail="fairy_bodice",
    )
    asm.add_cube("torso", "fairy_sash_base", [-2.6, 10.0, -2.0], [2.6, 10.85, 2.0], material="fairy_dress_aqua")
    asm.add_inflate_trim(
        "torso", "fairy_bodice_trim", [-2.6, 10.0, -2.0], [2.6, 10.85, 2.0],
        inflate=0.18, material="fairy_gold",
    )

    # 4 Iridescent RGBA Alpha-Cutout Butterfly Wings (Upper + Lower pairs!) cleanly behind hair & skirt!
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        wm_b = f"wing_mount_{tag}"
        wu_b = f"wing_upper_{tag}"
        wl_b = f"wing_lower_{tag}"
        mx = 1.6 * sgn
        asm.add_bone(wm_b, [mx, 13.0, 2.2], parent="torso")
        mx0, mx1 = _xw(sgn, 0.85, 2.35)
        asm.add_cube(wm_b, f"wing_clasp_{tag}", [mx0, 11.8, 1.6], [mx1, 14.0, 5.25], material="fairy_gold")

        # Large sweeping Upper Forewing (12v wide x 10.2v tall! Stained-glass cyan-lavender-gold!)
        asm.add_bone(wu_b, [2.25 * sgn, 13.2, 3.8], parent=wm_b, rotation=[-6.0, -24.0 * sgn, 8.0 * sgn])
        ux0 = 2.15 if sgn > 0 else -14.2
        ux1 = 14.2 if sgn > 0 else -2.15
        asm.add_cutout_plane(
            wu_b, f"butterfly_forewing_{tag}",
            [ux0, 11.2, 3.85], [ux1, 21.6, 3.85],
            plane_axis="z", profile="butterfly_wing_upper", material="fairy_wing_cyan",
            flip_u=(sgn < 0), emissive_tip=False, thickness=0.05,
        )

        # Delicate teardrop Lower Hindwing (9.2v wide x 8.0v tall, socketed cleanly into rear of wing_clasp!)
        asm.add_bone(wl_b, [2.25 * sgn, 12.1, 5.05], parent=wm_b, rotation=[10.0, -30.0 * sgn, -10.0 * sgn])
        lx0 = 2.15 if sgn > 0 else -11.4
        lx1 = 11.4 if sgn > 0 else -2.15
        asm.add_cutout_plane(
            wl_b, f"butterfly_hindwing_{tag}",
            [lx0, 5.0, 5.1], [lx1, 13.0, 5.1],
            plane_axis="z", profile="butterfly_wing_lower", material="fairy_wing_lavender",
            flip_u=(sgn < 0), emissive_tip=False, thickness=0.05,
        )

    # Neck + ADORABLE 3D-PIXEL SCULPTED CHIBI HEAD (big eyes + 1px catchlights + twin buns + tiara!)
    asm.add_bone("neck", [0.0, 14.4, 0.0], parent="torso")
    asm.add_cube("neck", "fairy_neck", [-1.2, 14.0, -1.2], [1.2, 15.8, 1.2], material="fairy_skin_peach")

    asm.add_bone("h_head", [0.0, 15.4, 0.0], parent="neck", rotation=[-4.0, 0.0, 0.0])
    chibi_head_canvas = _sculpt_chibi_fairy_head_canvas()
    # Pivot at (7.0, 1.4, 5.5) -> sits at y=15.3 so neck embeds 0.5v cleanly into chibi chin!
    asm.add_voxel_sculpt(
        "h_head",
        "chibi_head",
        chibi_head_canvas,
        anchor_bb=[0.0, 15.3, 0.0],
        voxel_scale=0.50,
        pivot_voxel=[7.0, 1.4, 5.5],
        texels_per_voxel=1,
    )
    # Trailing starlight hair ribbons fluttering from the twin hair buns
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        asm.add_cutout_plane(
            "h_head", f"hair_bun_ribbon_{tag}",
            [3.2 * sgn - 0.9, 15.6, 2.7], [3.2 * sgn + 0.9, 20.6, 2.7],
            plane_axis="z", profile="shrine_sleeve_ribbon", material="fairy_petal_rose",
            emissive_tip=False, thickness=0.05,
        )

    # Delicate 2-Segment Articulated Fairy Arms + Raised 3D-Pixel Star-Wand!
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        up_b = f"arm_{tag}_upper"
        fo_b = f"arm_{tag}_fore"
        shx = 3.2 * sgn
        # Raise wand arm (-X) cleanly outward-upward so the glowing star-wand reads unmistakably in idle!
        up_rot = [24.0, -8.0, -38.0] if sgn < 0 else [10.0, 0.0, 24.0]
        asm.add_bone(up_b, [shx, 13.8, 0.0], parent="torso", rotation=up_rot)
        ux0, ux1 = _xw(sgn, 2.3, 4.1)
        # Split upper arm around exact concentric puff-sleeve inflate trim (0 overlap!)
        asm.add_cube(up_b, f"fairy_puff_base_{tag}", [ux0, 12.6, -0.82], [ux1, 14.2, 0.82], material="fairy_dress_aqua")
        asm.add_inflate_trim(
            up_b, f"fairy_puff_sleeve_{tag}", [ux0, 12.6, -0.82], [ux1, 14.2, 0.82],
            inflate=0.18, material="fairy_petal_rose",
        )
        asm.add_cube(up_b, f"fairy_arm_up_{tag}", [ux0 + 0.1, 10.8, -0.72], [ux1 - 0.1, 12.35, 0.72], material="fairy_skin_peach")

        fo_rot = [12.0, 0.0, -18.0] if sgn < 0 else [18.0, 0.0, 6.0]
        asm.add_bone(fo_b, [3.2 * sgn, 11.0, 0.0], parent=up_b, rotation=fo_rot)
        fx0, fx1 = _xw(sgn, 2.5, 3.9)
        asm.add_cube(fo_b, f"fairy_forearm_{tag}", [fx0, 8.5, -0.72], [fx1, 11.4, 0.72], material="fairy_skin_peach")

    # 3D-Pixel Star-Wand held proudly UPWARD & OUTWARD to right of chibi face in arm_r_fore!
    asm.add_bone("star_wand", [-3.4, 9.2, -1.2], parent="arm_r_fore", rotation=[-38.0, 0.0, 82.0])
    wand_canvas = _sculpt_star_wand_canvas()
    asm.add_voxel_sculpt(
        "star_wand",
        "star_wand",
        wand_canvas,
        anchor_bb=[-3.4, 9.2, -1.2],
        voxel_scale=0.46,
        pivot_voxel=[4.5, 3.5, 2.5],
        texels_per_voxel=1,
    )

    # Sparkling Starburst Ribbon Arc VFX anchored cleanly at the raised star-wand tip on torso!
    asm.add_bone("vfx_starburst_arc", [-6.2, 16.4, -7.8], parent="torso")
    asm.add_cutout_plane(
        "vfx_starburst_arc", "starburst_ribbon_a",
        [-11.2, 13.4, -7.4], [-1.2, 19.4, -7.4],
        plane_axis="z", profile="starburst_ribbon", material="fairy_wing_cyan",
        origin=[-6.2, 16.4, -7.4], rotation=[0.0, 12.0, -14.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_starburst_arc", "starburst_ribbon_b",
        [-10.8, 13.8, -8.8], [-1.6, 19.0, -8.8],
        plane_axis="z", profile="starburst_ribbon", material="fairy_wing_lavender",
        origin=[-6.2, 16.4, -8.8], rotation=[0.0, 12.0, 18.0],
        flip_u=True, emissive_tip=True, thickness=0.05,
    )

    # Idle animation: joyous buoyant hover + high-frequency harmonic butterfly wing flutter (phase-lagged hindwings!)
    idle_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.5, (0.0, 1.45, -0.2), "catmullrom"),
            ("position", 1.0, (0.0, 0.25, 0.1), "catmullrom"),
            ("position", 1.5, (0.0, 1.35, -0.2), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (-3.0, -4.0, -3.0), "catmullrom"),
            ("rotation", 1.0, (3.0, 4.0, 3.0), "catmullrom"),
            ("rotation", 2.0, (-3.0, -4.0, -3.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (3.5, 4.0, 2.5), "catmullrom"),
            ("rotation", 1.35, (-2.5, -4.0, -2.5), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (-2.0, -5.0, -4.0), "catmullrom"),
            ("rotation", 0.75, (3.5, 6.0, 5.0), "catmullrom"),
            ("rotation", 1.45, (-3.0, -5.5, -4.5), "catmullrom"),
            ("rotation", 2.0, (-2.0, -5.0, -4.0), "catmullrom"),
        ],
        "skirt_petal_f": [
            ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-4.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_petal_b": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "star_wand": [
            ("rotation", 0.0, (0.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 1.0, (8.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -5.0), "catmullrom"),
        ],
        "vfx_starburst_arc": _hide_vfx_track(2.0),
    }
    # High-frequency harmonic wing flutter (4 beats per 2.0s cycle, hindwings lag by 0.08s!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        u_kfs: List[Tuple[str, float, Tuple[float, float, float], str]] = []
        l_kfs: List[Tuple[str, float, Tuple[float, float, float], str]] = []
        for step in range(9):
            t = round(step * 0.25, 3)
            up = (step % 2 == 0)
            y_ang = (28.0 if up else -24.0) * sgn
            z_ang = (10.0 if up else -8.0) * sgn
            u_kfs.append(("rotation", t, (0.0, y_ang, z_ang), "catmullrom"))
            # Hindwings lag smoothly behind forewings
            t_lag = round(min(2.0, t + 0.08), 3) if step < 8 else 2.0
            y_lag = (24.0 if up else -20.0) * sgn
            z_lag = (-6.0 if up else 8.0) * sgn
            if step == 0:
                l_kfs.append(("rotation", 0.0, (0.0, 12.0 * sgn, 0.0), "catmullrom"))
            l_kfs.append(("rotation", t_lag, (0.0, y_lag, z_lag), "catmullrom"))
        idle_tracks[f"wing_upper_{tag}"] = u_kfs
        idle_tracks[f"wing_lower_{tag}"] = l_kfs

        idle_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (-8.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (10.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-8.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (8.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-12.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (14.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (8.0 * sgn, 0.0, 0.0), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_upper"] = [
            ("rotation", 0.0, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
            ("rotation", 1.0, (-8.0, 0.0, 8.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -4.0 * sgn), "catmullrom"),
        ]
        idle_tracks[f"arm_{tag}_fore"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (-10.0, 0.0, 6.0 * sgn), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    # Action clip: playful swoop twirl + wand flourish + sparkling starburst ribbon arc!
    action_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "pelvis": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.35, (0.0, -1.0, 0.5), "catmullrom"),
            ("position", 0.85, (0.0, 3.8, -1.2), "catmullrom"),
            ("position", 1.40, (0.0, 1.8, -0.4), "catmullrom"),
            ("position", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (8.0, 14.0, 5.0), "catmullrom"),
            ("rotation", 0.90, (-10.0, -18.0, -6.0), "catmullrom"),
            ("rotation", 1.40, (-4.0, -8.0, -3.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "torso": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (6.0, 12.0, 4.0), "catmullrom"),
            ("rotation", 0.88, (-10.0, -16.0, -6.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (6.0, -10.0, 6.0), "catmullrom"),
            ("rotation", 0.95, (-8.0, 12.0, -8.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (12.0, 12.0, -16.0), "catmullrom"),
            ("rotation", 0.82, (-32.0, -12.0, -24.0), "catmullrom"),
            ("rotation", 1.35, (-16.0, -6.0, -12.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_fore": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (8.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 0.88, (-18.0, -8.0, -6.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "star_wand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (12.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 0.86, (-14.0, -10.0, 12.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-22.0, -10.0, 22.0), "catmullrom"),
            ("rotation", 1.05, (14.0, 12.0, 16.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "vfx_starburst_arc": [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.50, (0.0, 0.0, 0.0), "linear"),
            ("scale", 0.78, (1.22, 1.22, 1.22), "catmullrom"),
            ("scale", 1.16, (1.32, 1.28, 1.32), "catmullrom"),
            ("scale", 1.44, (0.0, 0.0, 0.0), "linear"),
            ("scale", 1.80, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.50, (0.0, 18.0, -18.0), "catmullrom"),
            ("rotation", 0.96, (0.0, -12.0, 16.0), "catmullrom"),
            ("rotation", 1.44, (0.0, -34.0, 42.0), "linear"),
        ],
    }
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        u_kfs = []
        l_kfs = []
        for step in range(9):
            t = round(step * 0.225, 3)
            up = (step % 2 == 0)
            u_kfs.append(("rotation", t, (0.0, (36.0 if up else -32.0) * sgn, (14.0 if up else -10.0) * sgn), "catmullrom"))
            t_lag = round(min(1.80, t + 0.07), 3) if step < 8 else 1.80
            if step == 0:
                l_kfs.append(("rotation", 0.0, (0.0, 16.0 * sgn, 0.0), "catmullrom"))
            l_kfs.append(("rotation", t_lag, (0.0, (32.0 if up else -28.0) * sgn, (-8.0 if up else 10.0) * sgn), "catmullrom"))
        action_tracks[f"wing_upper_{tag}"] = u_kfs
        action_tracks[f"wing_lower_{tag}"] = l_kfs
        action_tracks[f"leg_{tag}_thigh"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.55, (22.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.15, (-18.0 * sgn, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        action_tracks[f"leg_{tag}_shin"] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.28, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    asm.add_animation("idle", "loop", 2.0, idle_tracks)
    asm.add_animation("action", "once", 1.8, action_tracks)
    asm.add_animation("attack", "once", 1.8, action_tracks)
    return asm


# ---------------------------------------------------------------------------
# Generation, Geometry Audit, Rendering, Judging & Staging Pipeline
# ---------------------------------------------------------------------------


_HYBRID_BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], HybridStudioAssembler]] = {
    "kitsune_miko_guardian_hybrid": build_kitsune_miko_guardian_hybrid,
    "oni_shogun_overlord_hybrid": build_oni_shogun_overlord_hybrid,
    "astral_archmage_sanctum_hybrid": build_astral_archmage_sanctum_hybrid,
    "starlight_fairy_companion_hybrid": build_starlight_fairy_companion_hybrid,
}


def _normalize_audit(audit: Mapping[str, Any]) -> Dict[str, Any]:
    out = dict(audit)
    out["z_fighting_pairs"] = int(audit.get("coplanar_zfight_pairs", 0))
    return out


def generate_hybrid_asset(
    asset_id: str,
    out_dir: Path | str,
    palette_override: Optional[Mapping[str, str]] = None,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: Optional[str] = None,
    run_judge: bool = True,
) -> Dict[str, Any]:
    """Build, OBB-audit, render, and Judge v6.3 score one Wave v6.7b hybrid rig."""
    if asset_id not in HYBRID_V67_CATALOG:
        valid = ", ".join(sorted(HYBRID_V67_CATALOG.keys()))
        raise KeyError(f"Unknown v6.7b hybrid asset_id '{asset_id}'. Available: {valid}")

    spec = HYBRID_V67_CATALOG[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    eff_backdrop = backdrop if backdrop is not None else spec.default_backdrop

    asm = _HYBRID_BUILDERS[asset_id](palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    bb_audit = _normalize_audit(omni_corpus.audit_obb_geometry(bb_dict, model_format="bbmodel"))
    if bb_audit["interpenetrating_pairs"] != 0 or bb_audit["coplanar_zfight_pairs"] != 0:
        raise RuntimeError(
            f"OBB geometry defect in {asset_id}: overlap={bb_audit['interpenetrating_pairs']} "
            f"zfight={bb_audit['coplanar_zfight_pairs']} details={obs.diagnose_obb_defects(bb_dict)[:10]}"
        )

    bb_path = base_dir / f"{asset_id}.bbmodel"
    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    (base_dir / f"{asset_id}.png").write_bytes(albedo_bytes)
    (base_dir / f"{asset_id}_e.png").write_bytes(emissive_bytes)

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "title": spec.title,
        "archetype": spec.archetype,
        "action_clip": spec.action_clip,
        "action_label": spec.action_label,
        "bbmodel_path": str(bb_path),
        "albedo_png_path": str(base_dir / f"{asset_id}.png"),
        "emissive_png_path": str(base_dir / f"{asset_id}_e.png"),
        "hybrid_voxel_cuboids": int(asm.hybrid_voxel_cuboids),
        "hybrid_sculpt_groups": dict(asm.hybrid_sculpt_groups),
        "obb_audit": bb_audit,
        "ok": True,
    }

    if render_gifs:
        tt_gif = base_dir / f"{asset_id}_turntable.gif"
        act_gif = base_dir / f"{asset_id}_action.gif"
        contact_png = base_dir / f"{asset_id}_contact.png"
        tt_info = bb_renderer.render_turntable_gif(
            bb_path,
            tt_gif,
            clip="idle",
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop=eff_backdrop,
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
            backdrop=eff_backdrop,
        )
        result["render"] = {"turntable": tt_info, "action": act_info}

    if run_judge:
        result["judge"] = model_judge.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
        )

    return result


def stage_v67_hybrid_showcase(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, render, Judge v6.3 audit, and stage all 4 Wave v6.7b hybrid rigs."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in HYBRID_V67_CATALOG:
        res = generate_hybrid_asset(
            asset_id,
            target_dir,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop=backdrop,
            run_judge=True,
        )
        jrep = res.get("judge") or {}
        obb = res.get("obb_audit") or {}
        gap_au = obb.get("joint_air_gap_audit") or {}
        axes = jrep.get("subscores") or {}
        entries.append(
            {
                "asset_id": asset_id,
                "title": res["title"],
                "archetype": res["archetype"],
                "action_clip": res["action_clip"],
                "action_label": res["action_label"],
                "bbmodel_path": res["bbmodel_path"],
                "albedo_png": res["albedo_png_path"],
                "emissive_png": res["emissive_png_path"],
                "turntable_gif": str(target_dir / f"{asset_id}_turntable.gif"),
                "action_gif": str(target_dir / f"{asset_id}_action.gif"),
                "contact_png": str(target_dir / f"{asset_id}_contact.png"),
                "backdrop": backdrop,
                "size": gif_size,
                "hybrid_voxel_cuboids": int(res["hybrid_voxel_cuboids"]),
                "hybrid_sculpt_groups": dict(res["hybrid_sculpt_groups"]),
                "obb_interpenetrating_pairs": int(obb.get("interpenetrating_pairs", 0)),
                "obb_coplanar_zfight_pairs": int(obb.get("coplanar_zfight_pairs", 0)),
                "joint_air_gap_pairs": int(gap_au.get("air_gap_pairs", 0)),
                "socket_hinge_pairs": int(obb.get("socket_hinge_pairs", 0)),
                "alpha_cutout_plane_count": int(obb.get("alpha_cutout_plane_count", 0)),
                "inflate_nonzero_count": int((obb.get("inflate_stats") or {}).get("nonzero_count", 0)),
                "judge_score": float(jrep.get("score", 0.0)),
                "judge_grade": str(jrep.get("grade", "")),
                "axis_scores": {
                    k: float(v["score"] if isinstance(v, dict) else v)
                    for k, v in axes.items()
                },
                "prescription_codes": [str(p.get("code", "")) for p in (jrep.get("prescriptions") or [])],
            }
        )

    scores = [e["judge_score"] for e in entries]
    mean_score = round(sum(scores) / max(1, len(scores)), 2)
    min_score = round(min(scores), 2) if scores else 0.0
    manifest = {
        "wave": "v6.7b",
        "title": "Wave v6.7b Hybrid 3D-Pixel + Articulated Skeleton Rigs",
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_judge_score": mean_score,
        "min_judge_score": min_score,
        "all_grade_s": all(e["judge_grade"] == "S" and e["judge_score"] >= 94.0 for e in entries),
        "all_obb_zero_zero": all(
            e["obb_interpenetrating_pairs"] == 0 and e["obb_coplanar_zfight_pairs"] == 0
            for e in entries
        ),
        "assets": entries,
    }
    manifest_path = target_dir / "manifest_v67_hybrid.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Wave v6.7b Hybrid 3D-Pixel + Articulated Skeleton Rig Studio")
    p.add_argument("--stage", action="store_true", help="Build, render, judge, and stage all 4 hybrid rigs.")
    p.add_argument("--asset", default=None, help="Generate a single hybrid asset ID.")
    p.add_argument("--out-dir", default=str(DEFAULT_STAGING_DIR), help="Output directory for staged assets.")
    p.add_argument("--size", type=int, default=480, help="Square render resolution in pixels.")
    p.add_argument("--frames", type=int, default=36, help="Frame count per turntable/action GIF.")
    p.add_argument("--backdrop", default="auto", choices=("auto", "light", "dark_slate"))
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.stage:
        manifest = stage_v67_hybrid_showcase(
            out_dir=Path(args.out_dir),
            gif_size=int(args.size),
            gif_frames=int(args.frames),
            backdrop=str(args.backdrop),
        )
        print(json.dumps(manifest, indent=2, ensure_ascii=True))
        return 0
    if args.asset:
        res = generate_hybrid_asset(
            str(args.asset),
            out_dir=Path(args.out_dir),
            render_gifs=True,
            gif_size=int(args.size),
            gif_frames=int(args.frames),
            backdrop=str(args.backdrop),
            run_judge=True,
        )
        print(json.dumps(res, indent=2, ensure_ascii=True))
        return 0
    print("Catalog:", ", ".join(HYBRID_V67_CATALOG.keys()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

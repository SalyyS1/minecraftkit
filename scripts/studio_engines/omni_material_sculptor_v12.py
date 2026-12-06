#!/usr/bin/env python3
"""Sculpted pixel-art material shaders, box-net UV atlas packing, 3D contact AO,
and layered relief helpers for Blockbench (.bbmodel) assets.

Key design invariants:
- Vanilla-coherent texel density of 1.0-1.5 px/unit (16-24 px/block) on a 128x128
  or 256x256 atlas with <= 1.8x intra-model density spread.
- Contiguous box-net UV layout per solid cube (east-north-west-south horizontal
  strip with up/down top row) so belts, drapery folds, scale rows, wood grain,
  and mortar courses wrap cleanly across corners.
- Curated 32-64 color palette per model built from 7-step Oklab ramps shifting
  warm in highlights and cool-indigo in shadows, with minimum dark ink (18, 16, 26)
  and zero pure #000000 black pixels.
- Preserves existing alpha-cutout thin_plane / 0.0v textures (wings, feathers,
  VFX, blades, banners) verbatim without wiping transparency.
"""

from __future__ import annotations

import base64
import copy
from dataclasses import dataclass, field
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union
import uuid

import numpy as np
from PIL import Image


FACE_ORDER: Tuple[str, ...] = ("north", "south", "east", "west", "up", "down")

MIN_DARK_INK: Tuple[int, int, int] = (18, 16, 26)

MATERIAL_FORGED_METAL = "FORGED_METAL"
MATERIAL_GILDED_PLATE = "GILDED_PLATE"
MATERIAL_DRAPED_CLOTH = "DRAPED_CLOTH"
MATERIAL_CHITIN_SCALES = "CHITIN_SCALES"
MATERIAL_LAYERED_FUR = "LAYERED_FUR"
MATERIAL_WEATHERED_STONE = "WEATHERED_STONE"
MATERIAL_HEARTWOOD_TIMBER = "HEARTWOOD_TIMBER"
MATERIAL_LEATHER_STRAP = "LEATHER_STRAP"
MATERIAL_FEATHER_PLUMAGE = "FEATHER_PLUMAGE"
MATERIAL_SKIN_ORGANIC = "SKIN_ORGANIC"

ALL_MATERIAL_TYPES: Tuple[str, ...] = (
    MATERIAL_FORGED_METAL,
    MATERIAL_GILDED_PLATE,
    MATERIAL_DRAPED_CLOTH,
    MATERIAL_CHITIN_SCALES,
    MATERIAL_LAYERED_FUR,
    MATERIAL_WEATHERED_STONE,
    MATERIAL_HEARTWOOD_TIMBER,
    MATERIAL_LEATHER_STRAP,
    MATERIAL_FEATHER_PLUMAGE,
)

_DEFAULT_MATERIAL_RGB: Dict[str, Tuple[int, int, int]] = {
    MATERIAL_FORGED_METAL: (116, 126, 146),
    MATERIAL_GILDED_PLATE: (212, 162, 58),
    MATERIAL_DRAPED_CLOTH: (154, 48, 56),
    MATERIAL_CHITIN_SCALES: (74, 118, 102),
    MATERIAL_LAYERED_FUR: (158, 134, 110),
    MATERIAL_WEATHERED_STONE: (112, 118, 128),
    MATERIAL_HEARTWOOD_TIMBER: (132, 92, 58),
    MATERIAL_LEATHER_STRAP: (112, 74, 52),
    MATERIAL_FEATHER_PLUMAGE: (238, 148, 66),
    MATERIAL_SKIN_ORGANIC: (218, 178, 150),
}

_AVIAN_CONTEXT_TOKENS: Tuple[str, ...] = (
    "avian",
    "bird",
    "phoenix",
    "griffin",
    "gryphon",
    "owl",
    "eagle",
    "hawk",
    "falcon",
    "raven",
    "crow",
    "seraph",
    "angel",
    "harpy",
    "pegasus",
    "swan",
    "peacock",
    "parrot",
    "dove",
    "crane",
    "roc",
    "cockatrice",
    "valkyrie",
    "feather",
    "plumage",
    "plume",
    "pinion",
    "beak",
)

_NON_FEATHER_WING_TOKENS: Tuple[str, ...] = (
    "dragon",
    "wyvern",
    "drake",
    "bat",
    "demon",
    "gargoyle",
    "mech",
    "metal",
    "steel",
    "iron",
    "bone",
    "skeletal",
    "chitin",
    "insect",
    "bee",
    "wasp",
    "moth",
    "beetle",
    "butterfly",
    "membrane",
)

_SKIP_BONE_TOKENS: Tuple[str, ...] = (
    "hitbox",
    "subhitbox",
    "sub_hitbox",
    "b_hitbox",
    "collision",
    "bounding_box",
    "locator",
    "nametag",
    "seat",
    "camera",
)

_ALPHA_PLANE_TOKENS: Tuple[str, ...] = (
    "thin_plane",
    "0.0v",
    "wing",
    "feather",
    "pinion",
    "plumage",
    "membrane",
    "vfx",
    "fx_",
    "ef_",
    "sparkle",
    "aura",
    "halo",
    "flame",
    "slash",
    "petal",
    "banner",
    "pennant",
    "ribbon",
    "veil",
    "wisp",
    "leaf",
    "leaves",
    "frond",
    "blade_edge",
    "fin_membrane",
)

_HEAD_INCLUDE_TOKENS: Tuple[str, ...] = ("head", "skull", "face", "cranium")
_HEAD_EXCLUDE_TOKENS: Tuple[str, ...] = (
    "hair",
    "bang",
    "hat",
    "hood",
    "helm",
    "crown",
    "tiara",
    "horn",
    "ear",
    "halo",
    "jaw",
    "snout",
    "nose",
    "brow",
    "lash",
    "eye",
    "beard",
    "crest",
    "veil",
    "ribbon",
    "plume",
    "collar",
    "neck",
    "mane",
    "shell",
    "plate",
    "visor",
    "fang",
    "tusk",
)

_EMISSIVE_CUBE_TOKENS: Tuple[str, ...] = (
    "rune",
    "glyph",
    "crystal",
    "gem",
    "core",
    "orb",
    "flame",
    "ember",
    "lava",
    "magma",
    "glow",
    "portal",
    "lantern",
    "eye",
    "visor_glow",
    "sigil",
    "arcane",
)


# ---------------------------------------------------------------------------
# 1. Exact Oklab / Oklch Colorimetry & Ramp Construction
# ---------------------------------------------------------------------------


def _srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _cbrt(v: float) -> float:
    return -((-v) ** (1.0 / 3.0)) if v < 0.0 else (v ** (1.0 / 3.0))


def rgb_to_oklab(rgb: Sequence[float]) -> Tuple[float, float, float]:
    """Convert 8-bit sRGB (0..255) to Oklab (L, a, b)."""
    r = _srgb_to_linear(max(0.0, min(1.0, float(rgb[0]) / 255.0)))
    g = _srgb_to_linear(max(0.0, min(1.0, float(rgb[1]) / 255.0)))
    b = _srgb_to_linear(max(0.0, min(1.0, float(rgb[2]) / 255.0)))

    l_c = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_c = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_c = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_r = _cbrt(l_c)
    m_r = _cbrt(m_c)
    s_r = _cbrt(s_c)

    L = 0.2104542553 * l_r + 0.7936177850 * m_r - 0.0040720468 * s_r
    a = 1.9779984951 * l_r - 2.4285922050 * m_r + 0.4505937099 * s_r
    b_ok = 0.0259040371 * l_r + 0.7827717662 * m_r - 0.8086757660 * s_r
    return (float(L), float(a), float(b_ok))


def rgb_to_oklch(rgb: Sequence[float]) -> Tuple[float, float, float]:
    """Convert 8-bit sRGB to Oklch (L, C, h_deg)."""
    L, a, b = rgb_to_oklab(rgb)
    C = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-6 else 250.0
    return (L, C, h)


def enforce_min_dark_ink(rgb: Sequence[int]) -> Tuple[int, int, int]:
    """Clamp sRGB above MIN_DARK_INK (18, 16, 26) so zero #000000 exists."""
    return (
        max(MIN_DARK_INK[0], min(255, int(rgb[0]))),
        max(MIN_DARK_INK[1], min(255, int(rgb[1]))),
        max(MIN_DARK_INK[2], min(255, int(rgb[2]))),
    )


def _oklab_to_linear_rgb(L: float, a: float, b: float) -> Tuple[float, float, float]:
    l_r = L + 0.3963377774 * a + 0.2158037573 * b
    m_r = L - 0.1055613458 * a - 0.0638541728 * b
    s_r = L - 0.0894841775 * a - 1.2914855480 * b

    l_c = l_r * l_r * l_r
    m_c = m_r * m_r * m_r
    s_c = s_r * s_r * s_r

    r_lin = +4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c
    g_lin = -1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c
    b_lin = -0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c
    return (r_lin, g_lin, b_lin)


def oklab_to_rgb(L: float, a: float, b: float) -> Tuple[int, int, int]:
    """Convert Oklab (L, a, b) to clamped 8-bit sRGB enforcing MIN_DARK_INK."""
    Lc = max(0.0, min(1.0, float(L)))
    r_lin, g_lin, b_lin = _oklab_to_linear_rgb(Lc, a, b)

    r_u8 = int(round(_linear_to_srgb(r_lin) * 255.0))
    g_u8 = int(round(_linear_to_srgb(g_lin) * 255.0))
    b_u8 = int(round(_linear_to_srgb(b_lin) * 255.0))
    return enforce_min_dark_ink((r_u8, g_u8, b_u8))


def oklch_to_rgb(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    """Convert Oklch (L, C, h_deg) to clamped 8-bit sRGB enforcing MIN_DARK_INK."""
    hr = math.radians(float(h_deg))
    Cc = max(0.0, float(C))
    return oklab_to_rgb(L, Cc * math.cos(hr), Cc * math.sin(hr))


def oklch_to_rgb_gamut_safe(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    """Convert Oklch (L, C, h_deg) to sRGB with chroma binary-search clamping to preserve L and hue."""
    Lc = max(0.0, min(1.0, float(L)))
    Cc = max(0.0, float(C))
    hr = math.radians(float(h_deg))
    ch, sh = math.cos(hr), math.sin(hr)

    r_lin, g_lin, b_lin = _oklab_to_linear_rgb(Lc, Cc * ch, Cc * sh)
    eps = 1e-4
    if -eps <= r_lin <= 1.0 + eps and -eps <= g_lin <= 1.0 + eps and -eps <= b_lin <= 1.0 + eps:
        return enforce_min_dark_ink(
            (
                int(round(_linear_to_srgb(r_lin) * 255.0)),
                int(round(_linear_to_srgb(g_lin) * 255.0)),
                int(round(_linear_to_srgb(b_lin) * 255.0)),
            )
        )

    lo = 0.0
    hi = Cc
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        rl, gl, bl = _oklab_to_linear_rgb(Lc, mid * ch, mid * sh)
        if 0.0 <= rl <= 1.0 and 0.0 <= gl <= 1.0 and 0.0 <= bl <= 1.0:
            lo = mid
        else:
            hi = mid

    rl, gl, bl = _oklab_to_linear_rgb(Lc, lo * ch, lo * sh)
    return enforce_min_dark_ink(
        (
            int(round(_linear_to_srgb(rl) * 255.0)),
            int(round(_linear_to_srgb(gl) * 255.0)),
            int(round(_linear_to_srgb(bl) * 255.0)),
        )
    )


def _lerp_hue_deg(h_from: float, h_to: float, weight: float) -> float:
    """Shortest-arc angular blend in degrees."""
    diff = ((h_to - h_from + 180.0) % 360.0) - 180.0
    return (h_from + diff * weight) % 360.0


def oklab_distance(rgb_a: Sequence[int], rgb_b: Sequence[int]) -> float:
    La, aa, ba = rgb_to_oklab(rgb_a)
    Lb, ab, bb = rgb_to_oklab(rgb_b)
    return math.sqrt((La - Lb) ** 2 + (aa - ab) ** 2 + (ba - bb) ** 2)


def srgb_u8_to_oklab_L_np(rgb_u8: np.ndarray) -> np.ndarray:
    """Vectorized Oklab L computation for an (..., 3) uint8 array."""
    s = rgb_u8.astype(np.float64) / 255.0
    lin = np.where(s <= 0.04045, s / 12.92, np.power((s + 0.055) / 1.055, 2.4))
    r = lin[..., 0]
    g = lin[..., 1]
    b = lin[..., 2]
    l_c = np.maximum(0.0, 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_c = np.maximum(0.0, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_c = np.maximum(0.0, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * np.cbrt(l_c)
        + 0.7936177850 * np.cbrt(m_c)
        - 0.0040720468 * np.cbrt(s_c)
    )


def _refine_vibrant_hue_targets(h0: float, C0: float) -> Tuple[float, float, float]:
    """Return (h_mid, warm_h, cool_h) tuned for clean luminous jewel/sunlit color families."""
    if C0 < 0.035:
        return (h0, 92.0, 260.0)
    h_mod = h0 % 360.0
    if h_mod <= 42.0 or h_mod >= 342.0:
        # Vibrant ruby / vermilion (never muddy brown)
        return (_lerp_hue_deg(h_mod, 26.0, 0.25), 52.0, 352.0)
    if 42.0 < h_mod < 54.0:
        # Luminous sunlit amber / tangerine
        return (_lerp_hue_deg(h_mod, 50.0, 0.22), 82.0, 26.0)
    if 54.0 <= h_mod <= 104.0:
        # Warm sunlit honey-gold (never muddy brown or olive)
        return (_lerp_hue_deg(h_mod, 86.0, 0.28), 98.0, 64.0)
    if 104.0 < h_mod <= 178.0:
        # Bright spring-jade / emerald-teal
        return (_lerp_hue_deg(h_mod, 156.0, 0.30), 132.0, 192.0)
    if 178.0 < h_mod <= 268.0:
        # Luminous cerulean / azure
        return (_lerp_hue_deg(h_mod, 242.0, 0.22), 208.0, 266.0)
    # 268 < h_mod < 342: vivid orchid / amethyst
    return (_lerp_hue_deg(h_mod, 306.0, 0.25), 332.0, 278.0)


def _build_vibrant_oklab_ramp(
    base_rgb: Sequence[int],
    mat: str,
    n_steps: int,
) -> Tuple[Tuple[int, int, int], ...]:
    """Build a luminous vibrant Oklab/Oklch ramp with lifted midtones, clean chroma boost,
    and gamut-safe sRGB clamping.
    """
    L0, C0, h0 = rgb_to_oklch(base_rgb)

    is_white_silver = C0 < 0.036 and L0 >= 0.68
    is_deep_dark = (
        L0 < 0.36
        and C0 < 0.055
        and mat in (MATERIAL_FORGED_METAL, MATERIAL_WEATHERED_STONE, MATERIAL_LEATHER_STRAP)
    )

    # Lightness lift (+0.13 to +0.18) with high-clarity shadow floor
    l_lift = 0.175 if L0 < 0.48 else (0.155 if L0 < 0.66 else 0.135)
    c_boost = 1.34

    if is_white_silver and mat != MATERIAL_GILDED_PLATE:
        # Fresh white/silver with sky-periwinkle shadows (#B8CCF0 hue ~262, never dirty grey)
        L_mid = max(0.76, min(0.85, L0 * 0.90 if L0 > 0.88 else L0 + 0.08))
        C_mid = max(0.010, min(0.024, C0 * 1.30 + 0.004))
        h_mid = 256.0
        warm_h, cool_h = 94.0, 262.0
        L_shadow_floor = 0.54
        L_hi_target = 0.97
    elif is_deep_dark:
        # Deep armor / obsidian stays rich indigo-slate (L >= 0.30, never black mud)
        L_mid = max(0.48, min(0.64, L0 + 0.18))
        C_mid = max(0.044, min(0.088, C0 * 1.40 + 0.026))
        h_mid = h0 if (225.0 <= h0 <= 315.0 and C0 >= 0.02) else 262.0
        warm_h, cool_h = 216.0, 268.0
        L_shadow_floor = 0.30
        L_hi_target = 0.90
    elif mat == MATERIAL_GILDED_PLATE:
        # Warm sunlit honey-gold (never muddy brown)
        L_mid = max(0.74, min(0.84, L0 + (0.15 if L0 < 0.66 else 0.08)))
        C_mid = max(0.145, min(0.21, (C0 if C0 > 0.05 else 0.135) * 1.34))
        h_mid = _lerp_hue_deg(h0, 86.0, 0.35) if (54.0 <= h0 <= 104.0 and C0 > 0.05) else 85.0
        warm_h, cool_h = 98.0, 64.0
        L_shadow_floor = 0.46
        L_hi_target = 0.97
    elif mat == MATERIAL_FEATHER_PLUMAGE:
        h_mid, warm_h, cool_h = _refine_vibrant_hue_targets(h0 if C0 > 0.03 else 58.0, max(C0, 0.08))
        l_cap = 0.84 if (70.0 <= h_mid <= 108.0 or C0 < 0.05) else 0.76
        L_mid = max(0.68, min(l_cap, L0 + (l_lift if L0 < 0.62 else 0.07)))
        C_mid = max(0.115, min(0.23, (C0 if C0 > 0.03 else 0.135) * 1.36))
        L_shadow_floor = 0.44
        L_hi_target = 0.96
    elif mat == MATERIAL_FORGED_METAL:
        L_mid = max(0.64, min(0.82, L0 + l_lift))
        C_mid = max(0.030, min(0.082, (C0 if C0 < 0.075 else 0.042) * 1.36))
        h_mid = h0 if (0.028 <= C0 <= 0.085) else 248.0
        warm_h, cool_h = 206.0, 262.0
        L_shadow_floor = 0.40
        L_hi_target = 0.95
    elif mat == MATERIAL_DRAPED_CLOTH:
        h_mid, warm_h, cool_h = _refine_vibrant_hue_targets(h0, C0)
        l_cap = 0.84 if (70.0 <= h_mid <= 108.0 or C0 < 0.05) else 0.75
        L_mid = max(0.64, min(l_cap, L0 + l_lift))
        C_mid = max(0.095, min(0.24, C0 * 1.36 if C0 >= 0.035 else 0.095))
        L_shadow_floor = 0.41
        L_hi_target = 0.94
    elif mat == MATERIAL_CHITIN_SCALES:
        h_mid, warm_h, cool_h = _refine_vibrant_hue_targets(h0, C0)
        l_cap = 0.82 if (70.0 <= h_mid <= 170.0 or C0 < 0.05) else 0.75
        L_mid = max(0.64, min(l_cap, L0 + l_lift))
        C_mid = max(0.095, min(0.23, C0 * 1.36 if C0 >= 0.035 else 0.095))
        L_shadow_floor = 0.40
        L_hi_target = 0.95
    elif mat == MATERIAL_LAYERED_FUR:
        L_mid = max(0.65, min(0.84, L0 + l_lift))
        C_mid = max(0.052, min(0.185, C0 * 1.32 if C0 >= 0.03 else 0.055))
        h_mid, warm_h, cool_h = _refine_vibrant_hue_targets(h0, C0)
        L_shadow_floor = 0.42
        L_hi_target = 0.95
    elif mat == MATERIAL_WEATHERED_STONE:
        L_mid = max(0.64, min(0.78, L0 + l_lift))
        C_mid = max(0.026, min(0.068, C0 * 1.32 if C0 > 0.015 else 0.030))
        h_mid = h0 if C0 > 0.025 else 248.0
        warm_h, cool_h = 92.0, 262.0
        L_shadow_floor = 0.40
        L_hi_target = 0.93
    elif mat == MATERIAL_HEARTWOOD_TIMBER:
        L_mid = max(0.64, min(0.77, L0 + l_lift))
        C_mid = max(0.088, min(0.165, (C0 if C0 > 0.03 else 0.084) * c_boost))
        h_mid = _lerp_hue_deg(h0, 64.0, 0.25) if (30.0 <= h0 <= 88.0 and C0 > 0.03) else 62.0
        warm_h, cool_h = 86.0, 42.0
        L_shadow_floor = 0.40
        L_hi_target = 0.93
    elif mat == MATERIAL_LEATHER_STRAP:
        L_mid = max(0.64, min(0.76, L0 + 0.175))
        C_mid = max(0.080, min(0.155, (C0 if C0 > 0.025 else 0.076) * c_boost))
        h_mid = _lerp_hue_deg(h0, 56.0, 0.25) if (24.0 <= h0 <= 82.0 and C0 > 0.025) else 54.0
        warm_h, cool_h = 80.0, 34.0
        L_shadow_floor = 0.40
        L_hi_target = 0.92
    else:
        # SKIN_ORGANIC
        L_mid = max(0.72, min(0.85, L0 + 0.135))
        C_mid = max(0.052, min(0.105, C0 * 1.28))
        h_mid = h0 if C0 > 0.015 else 54.0
        warm_h, cool_h = 72.0, 22.0
        L_shadow_floor = 0.48
        L_hi_target = 0.96

    mid_idx = n_steps // 2
    n_lo = max(1, mid_idx)
    n_hi = max(1, n_steps - 1 - mid_idx)

    # Guarantee strong sunlit-top vs colored-bottom separation while keeping shadows clean
    L_lo_end = max(L_shadow_floor, min(L_mid - 0.22, L_mid - 0.24))
    L_hi_end = max(0.88 if not is_deep_dark else 0.85, min(0.97, max(L_hi_target, L_mid + 0.20)))
    if L_hi_end - L_lo_end < 0.38:
        L_lo_end = max(L_shadow_floor, L_hi_end - 0.38)

    ramp: List[Tuple[int, int, int]] = []
    for idx in range(n_steps):
        if idx < mid_idx:
            # 1 step below midtone (idx == mid_idx - 1) sits at -0.062 L (soft colored shade)
            # Deeper steps progress cleanly to L_lo_end (>= 0.40 colorful, >= 0.30 deep armor)
            dist = mid_idx - idx
            if dist == 1:
                L_v = max(L_lo_end + 0.075, L_mid - 0.062)
            else:
                t_rem = float(dist - 1) / float(max(1, n_lo - 1))
                L_start = max(L_lo_end + 0.075, L_mid - 0.062)
                L_v = L_start + (L_lo_end - L_start) * t_rem
            t = float(dist) / float(n_lo)
            cool_w = 0.14 + 0.32 * t
            h_v = _lerp_hue_deg(h_mid, cool_h, cool_w)
            if is_white_silver and mat != MATERIAL_GILDED_PLATE:
                # Fresh sky-periwinkle shadow tint (#B8CCF0 style, never grey mud)
                C_v = 0.048 + 0.026 * t
                h_v = 262.0
            else:
                C_v = max(0.036, C_mid * (1.02 + 0.08 * t))
        elif idx > mid_idx:
            dist = idx - mid_idx
            t = float(dist) / float(n_hi)
            hi_span = max(0.10, L_hi_end - L_mid)
            if dist == 1:
                L_v = min(L_hi_end - 0.075, L_mid + min(0.062, max(0.050, hi_span * 0.28)))
            elif dist == n_hi - 1:
                # Warm sunlit top/left bevel (+0.10 to +0.12 L above midtone; ~0.058 above step 4)
                L_v = min(L_hi_end - 0.035, max(L_mid + 0.102, L_mid + min(0.125, hi_span * 0.56)))
            else:
                L_v = L_hi_end
            warm_w = 0.16 + 0.32 * t
            h_v = _lerp_hue_deg(h_mid, warm_h, warm_w)
            if idx == n_steps - 1 and mat in (
                MATERIAL_FORGED_METAL,
                MATERIAL_GILDED_PLATE,
                MATERIAL_CHITIN_SCALES,
                MATERIAL_WEATHERED_STONE,
                MATERIAL_FEATHER_PLUMAGE,
            ):
                C_v = C_mid * 0.65
            else:
                C_v = C_mid * (1.0 - 0.14 * t)
        else:
            L_v, C_v, h_v = L_mid, C_mid, h_mid

        ramp.append(oklch_to_rgb_gamut_safe(L_v, C_v, h_v))

    return tuple(ramp)


def build_oklab_material_ramp(
    base_rgb: Sequence[int],
    material_type: str,
    steps: int = 7,
    vibrant_mode: bool = True,
) -> Tuple[Tuple[int, int, int], ...]:
    """Build a curated 6-8 step Oklab ramp shifting warm in highlights and cool-indigo in shadows.

    Step indices for 7-step ramp:
      0: deepest shadow / crevice / bottom-right corner
      1: shadow bevel / dark trough / recessed socket
      2: mid-shadow / soft colored bottom shade
      3: base midtone
      4: raised lit mid-high
      5: bright warm top/left bevel
      6: specular glint / sharp rim highlight
    """
    n_steps = max(6, min(8, int(steps)))
    mat = str(material_type or MATERIAL_FORGED_METAL).upper()
    if vibrant_mode:
        return _build_vibrant_oklab_ramp(base_rgb, mat, n_steps)

    L0, C0, h0 = rgb_to_oklch(base_rgb)

    # Keep ramp anchor centered enough that both top bevel and bottom bevel
    # preserve strong perceptual separation (dL >= 0.14 across bevels).
    if mat == MATERIAL_GILDED_PLATE:
        L_mid = max(0.60, min(0.74, L0 if C0 > 0.06 else 0.70))
        C_mid = max(0.12, min(0.165, C0 if C0 > 0.06 else 0.145))
        h_mid = h0 if (50.0 <= h0 <= 96.0 and C0 > 0.06) else 78.0
        warm_h, cool_h = 94.0, 46.0
        dl_lo, dl_hi = -0.34, +0.24
    elif mat == MATERIAL_FEATHER_PLUMAGE:
        L_mid = max(0.52, min(0.74, L0))
        C_mid = max(0.075, min(0.18, C0 if C0 > 0.04 else 0.12))
        h_mid = h0 if C0 > 0.04 else 58.0
        warm_h, cool_h = 88.0, 275.0
        dl_lo, dl_hi = -0.24, +0.24
    elif mat == MATERIAL_FORGED_METAL:
        L_mid = max(0.46, min(0.66, L0))
        C_mid = max(0.016, min(0.055, C0 if C0 < 0.07 else 0.028))
        h_mid = h0 if (0.025 <= C0 <= 0.075) else 248.0
        warm_h, cool_h = 210.0, 260.0
        dl_lo, dl_hi = -0.24, +0.30
    elif mat == MATERIAL_DRAPED_CLOTH:
        L_mid = max(0.40, min(0.68, L0))
        C_mid = max(0.055, min(0.18, C0))
        h_mid = h0
        warm_h, cool_h = 68.0, 275.0
        dl_lo, dl_hi = -0.22, +0.24
    elif mat == MATERIAL_CHITIN_SCALES:
        L_mid = max(0.38, min(0.62, L0))
        C_mid = max(0.055, min(0.16, C0))
        h_mid = h0
        warm_h, cool_h = 88.0, 265.0
        dl_lo, dl_hi = -0.22, +0.28
    elif mat == MATERIAL_LAYERED_FUR:
        L_mid = max(0.42, min(0.72, L0))
        C_mid = max(0.025, min(0.13, C0))
        h_mid = h0
        warm_h, cool_h = 78.0, 265.0
        dl_lo, dl_hi = -0.24, +0.22
    elif mat == MATERIAL_WEATHERED_STONE:
        L_mid = max(0.42, min(0.62, L0))
        C_mid = max(0.014, min(0.045, C0))
        h_mid = h0 if C0 > 0.01 else 245.0
        warm_h, cool_h = 88.0, 262.0
        dl_lo, dl_hi = -0.23, +0.24
    elif mat == MATERIAL_HEARTWOOD_TIMBER:
        L_mid = max(0.42, min(0.60, L0))
        C_mid = max(0.055, min(0.115, C0 if C0 > 0.03 else 0.082))
        h_mid = h0 if (28.0 <= h0 <= 85.0 and C0 > 0.03) else 56.0
        warm_h, cool_h = 78.0, 285.0
        dl_lo, dl_hi = -0.23, +0.24
    elif mat == MATERIAL_LEATHER_STRAP:
        L_mid = max(0.38, min(0.56, L0))
        C_mid = max(0.045, min(0.105, C0 if C0 > 0.02 else 0.072))
        h_mid = h0 if (22.0 <= h0 <= 78.0 and C0 > 0.02) else 48.0
        warm_h, cool_h = 74.0, 290.0
        dl_lo, dl_hi = -0.21, +0.25
    else:
        # SKIN_ORGANIC
        L_mid = max(0.54, min(0.80, L0))
        C_mid = max(0.035, min(0.085, C0))
        h_mid = h0 if C0 > 0.015 else 52.0
        warm_h, cool_h = 68.0, 345.0
        dl_lo, dl_hi = -0.22, +0.16

    mid_idx = n_steps // 2
    ramp: List[Tuple[int, int, int]] = []
    for idx in range(n_steps):
        if idx < mid_idx:
            t = float(mid_idx - idx) / float(mid_idx)
            L_v = max(0.19, L_mid + dl_lo * (t ** 0.95))
            # Cool-indigo shadow shift
            cool_w = 0.16 + 0.34 * t
            h_v = _lerp_hue_deg(h_mid, cool_h, cool_w)
            # Keep shadow chroma vivid enough to avoid grey mud
            C_v = max(0.022, C_mid * (0.88 + 0.18 * t))
            if mat == MATERIAL_GILDED_PLATE and idx == 0:
                h_v = _lerp_hue_deg(h_v, 36.0, 0.35)
        elif idx > mid_idx:
            t = float(idx - mid_idx) / float(max(1, n_steps - 1 - mid_idx))
            L_v = min(0.96, L_mid + dl_hi * (t ** 0.92))
            warm_w = 0.18 + 0.36 * t
            h_v = _lerp_hue_deg(h_mid, warm_h, warm_w)
            # Specular top stop desaturates slightly for crisp metal/rim shine
            if idx == n_steps - 1 and mat in (
                MATERIAL_FORGED_METAL,
                MATERIAL_GILDED_PLATE,
                MATERIAL_CHITIN_SCALES,
                MATERIAL_WEATHERED_STONE,
                MATERIAL_FEATHER_PLUMAGE,
            ):
                C_v = C_mid * 0.58
            else:
                C_v = C_mid * (1.0 - 0.18 * t)
        else:
            L_v, C_v, h_v = L_mid, C_mid, h_mid

        ramp.append(oklch_to_rgb(L_v, C_v, h_v))

    return tuple(ramp)


def _accent_ramp_for_material(
    material_type: str,
    vibrant_mode: bool = True,
) -> Tuple[Tuple[int, int, int], ...]:
    """Return a compact 4-step accent ramp (gold trim, iron band, moss/rune, brass buckle)."""
    mat = str(material_type or MATERIAL_FORGED_METAL).upper()
    if vibrant_mode:
        if mat in (MATERIAL_DRAPED_CLOTH, MATERIAL_LEATHER_STRAP):
            # Sunlit honey-gold stitch & buckle trim
            return (
                oklch_to_rgb_gamut_safe(0.56, 0.125, 70.0),
                oklch_to_rgb_gamut_safe(0.72, 0.155, 82.0),
                oklch_to_rgb_gamut_safe(0.85, 0.155, 90.0),
                oklch_to_rgb_gamut_safe(0.95, 0.095, 96.0),
            )
        if mat == MATERIAL_HEARTWOOD_TIMBER:
            # Clean indigo-steel iron band & rivet
            return (
                oklch_to_rgb_gamut_safe(0.40, 0.042, 260.0),
                oklch_to_rgb_gamut_safe(0.54, 0.038, 252.0),
                oklch_to_rgb_gamut_safe(0.70, 0.032, 242.0),
                oklch_to_rgb_gamut_safe(0.88, 0.022, 215.0),
            )
        if mat == MATERIAL_WEATHERED_STONE:
            # Bright spring-jade moss / carved rune accent
            return (
                oklch_to_rgb_gamut_safe(0.50, 0.105, 160.0),
                oklch_to_rgb_gamut_safe(0.64, 0.135, 152.0),
                oklch_to_rgb_gamut_safe(0.78, 0.140, 144.0),
                oklch_to_rgb_gamut_safe(0.90, 0.110, 134.0),
            )
        if mat == MATERIAL_FEATHER_PLUMAGE:
            # Sunlit golden plume / ember tip accent
            return (
                oklch_to_rgb_gamut_safe(0.60, 0.145, 68.0),
                oklch_to_rgb_gamut_safe(0.74, 0.165, 80.0),
                oklch_to_rgb_gamut_safe(0.86, 0.155, 88.0),
                oklch_to_rgb_gamut_safe(0.96, 0.085, 96.0),
            )
        return (
            oklch_to_rgb_gamut_safe(0.48, 0.065, 262.0),
            oklch_to_rgb_gamut_safe(0.66, 0.115, 82.0),
            oklch_to_rgb_gamut_safe(0.82, 0.140, 88.0),
            oklch_to_rgb_gamut_safe(0.94, 0.075, 94.0),
        )

    if mat in (MATERIAL_DRAPED_CLOTH, MATERIAL_LEATHER_STRAP):
        # Warm brass/gold stitch & buckle trim
        return (
            oklch_to_rgb(0.36, 0.085, 52.0),
            oklch_to_rgb(0.56, 0.125, 72.0),
            oklch_to_rgb(0.76, 0.135, 84.0),
            oklch_to_rgb(0.90, 0.095, 92.0),
        )
    if mat == MATERIAL_HEARTWOOD_TIMBER:
        # Dark forged iron band & rivet
        return (
            oklch_to_rgb(0.22, 0.025, 266.0),
            oklch_to_rgb(0.36, 0.022, 255.0),
            oklch_to_rgb(0.54, 0.018, 245.0),
            oklch_to_rgb(0.76, 0.014, 90.0),
        )
    if mat == MATERIAL_WEATHERED_STONE:
        # Weathered moss / carved stone rune accent
        return (
            oklch_to_rgb(0.30, 0.065, 152.0),
            oklch_to_rgb(0.46, 0.095, 146.0),
            oklch_to_rgb(0.64, 0.105, 138.0),
            oklch_to_rgb(0.80, 0.090, 128.0),
        )
    return (
        oklch_to_rgb(0.30, 0.04, 265.0),
        oklch_to_rgb(0.52, 0.08, 78.0),
        oklch_to_rgb(0.74, 0.11, 84.0),
        oklch_to_rgb(0.92, 0.05, 88.0),
    )


# ---------------------------------------------------------------------------
# 2. Deterministic Hashing, Blockbench Hierarchy, and Material Classifier
# ---------------------------------------------------------------------------


def _det_uuid(seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return str(uuid.UUID(bytes=digest[:16]))


def _det_int(seed: str) -> int:
    digest = hashlib.md5(seed.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "little")


def _euler_zyx_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """Right-handed ZYX intrinsic Euler rotation matrix matching Blockbench."""
    if abs(rx_deg) < 1e-9 and abs(ry_deg) < 1e-9 and abs(rz_deg) < 1e-9:
        return np.eye(3, dtype=np.float64)
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float64)
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    Rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    return Rz @ Ry @ Rx


def _is_skipped_name(name: str) -> bool:
    low = str(name or "").strip().lower()
    if low.startswith("b_"):
        return True
    return any(tok in low for tok in _SKIP_BONE_TOKENS)


def classify_cube_material(
    cube_name: str,
    group_name: str = "",
    base_rgb: Optional[Sequence[int]] = None,
    model_name: str = "",
) -> str:
    """Classify a cube into one of the sculpted v12 material shaders."""
    text = f"{cube_name or ''} {group_name or ''}".lower()
    full_ctx = f"{text} {model_name or ''}".lower()

    # Explicit material tag override if embedded in cube name
    for mat_id in ALL_MATERIAL_TYPES + (MATERIAL_SKIN_ORGANIC,):
        if mat_id.lower() in text:
            return mat_id

    # Route feather/plume/avian wings and avian crests to FEATHER_PLUMAGE (never metal runes on wings)
    if any(tok in text for tok in ("feather", "plumage", "plume", "pinion", "quill", "barb")):
        return MATERIAL_FEATHER_PLUMAGE
    is_avian_ctx = any(tok in full_ctx for tok in _AVIAN_CONTEXT_TOKENS)
    if "wing" in text:
        if is_avian_ctx or not any(tok in full_ctx for tok in _NON_FEATHER_WING_TOKENS):
            return MATERIAL_FEATHER_PLUMAGE
    if "crest" in text and is_avian_ctx:
        return MATERIAL_FEATHER_PLUMAGE

    if any(
        tok in text
        for tok in (
            "gold",
            "gild",
            "crown",
            "tiara",
            "brass",
            "bronze",
            "filigree",
            "ornament",
            "emblem",
            "crest",
            "chalice",
            "trophy",
            "buckle",
            "medallion",
            "halo",
            "trim",
            "bezel",
            "aureole",
            "sun_plate",
        )
    ):
        return MATERIAL_GILDED_PLATE

    if any(
        tok in text
        for tok in (
            "fur",
            "mane",
            "ruff",
            "pelt",
            "fluff",
            "fleece",
            "wool",
            "beard",
            "fox",
            "wolf",
            "bear",
            "yeti",
            "tuft",
            "whisker",
            "tail_fluff",
        )
    ):
        return MATERIAL_LAYERED_FUR

    if any(
        tok in text
        for tok in (
            "scale",
            "chitin",
            "carapace",
            "dragon",
            "wyvern",
            "serpent",
            "reptile",
            "lizard",
            "shell_bio",
            "claw",
            "talon",
            "fang",
            "horn",
            "tusk",
            "spike_bio",
            "spine_ridge",
            "snout",
            "jaw",
        )
    ):
        return MATERIAL_CHITIN_SCALES

    if any(
        tok in text
        for tok in (
            "stone",
            "rock",
            "brick",
            "pillar",
            "plinth",
            "pedestal",
            "ruin",
            "obsidian",
            "marble",
            "statue",
            "altar",
            "portal",
            "golem",
            "cobble",
            "slab",
            "monolith",
            "arch",
            "column",
            "masonry",
            "basalt",
            "granite",
            "floor",
            "wall",
            "base_block",
            "geode",
        )
    ):
        return MATERIAL_WEATHERED_STONE

    if any(
        tok in text
        for tok in (
            "wood",
            "timber",
            "plank",
            "log",
            "haft",
            "shaft",
            "staff",
            "handle",
            "catapult",
            "barrel",
            "crate",
            "mast",
            "branch",
            "bark",
            "tree_root",
            "totem",
            "beam",
            "frame_wood",
            "crossbow",
            "bow_limb",
            "furniture",
            "table",
            "chair",
            "shelf",
            "bed_frame",
            "chest_body",
        )
    ):
        return MATERIAL_HEARTWOOD_TIMBER

    if any(
        tok in text
        for tok in (
            "leather",
            "strap",
            "belt",
            "pouch",
            "boot",
            "shoe",
            "glove",
            "grip",
            "harness",
            "saddle",
            "holster",
            "quiver",
            "wrap",
            "bracer_leather",
            "cuff_leather",
            "satchel",
            "bag",
            "scabbard",
        )
    ):
        return MATERIAL_LEATHER_STRAP

    if any(
        tok in text
        for tok in (
            "cloth",
            "robe",
            "cloak",
            "cape",
            "tunic",
            "skirt",
            "tabard",
            "banner",
            "sash",
            "hood",
            "scarf",
            "dress",
            "sleeve",
            "pant",
            "trouser",
            "curtain",
            "fabric",
            "drape",
            "loincloth",
            "mantle",
            "shroud",
            "garment",
            "coat",
            "vest",
            "shirt",
            "flag",
            "tent",
            "bedding",
            "pillow",
        )
    ):
        return MATERIAL_DRAPED_CLOTH

    if any(
        tok in text
        for tok in (
            "metal",
            "armor",
            "armour",
            "plate",
            "steel",
            "iron",
            "blade",
            "sword",
            "axe",
            "spear",
            "halberd",
            "mace",
            "hammer",
            "helm",
            "helmet",
            "visor",
            "pauldron",
            "cuirass",
            "breastplate",
            "greave",
            "gauntlet",
            "sabaton",
            "shield",
            "chain",
            "rivet",
            "anvil",
            "gear",
            "vambrace",
            "tasset",
            "gorget",
            "pauldr",
            "bracer",
            "shin",
            "knee",
            "shoulder",
            "guard",
            "pommel",
            "weapon",
        )
    ):
        return MATERIAL_FORGED_METAL

    if any(tok in text for tok in ("face", "head", "skin", "neck", "cheek", "hand")):
        if base_rgb is not None:
            L_v, C_v, h_v = rgb_to_oklch(base_rgb)
            if 22.0 <= h_v <= 78.0 and 0.025 <= C_v <= 0.12 and L_v >= 0.45:
                return MATERIAL_SKIN_ORGANIC

    # Colorimetric fallback when cube/group names are generic (e.g. "cube_12")
    if base_rgb is not None:
        L_v, C_v, h_v = rgb_to_oklch(base_rgb)
        if 56.0 <= h_v <= 98.0 and C_v >= 0.085 and L_v >= 0.48:
            return MATERIAL_GILDED_PLATE
        if 28.0 <= h_v <= 68.0 and 0.032 <= C_v <= 0.115 and L_v < 0.56:
            return MATERIAL_LEATHER_STRAP if L_v < 0.37 else MATERIAL_HEARTWOOD_TIMBER
        if C_v < 0.045:
            return MATERIAL_FORGED_METAL if L_v >= 0.46 else MATERIAL_WEATHERED_STONE
        if 105.0 <= h_v <= 180.0 and C_v >= 0.065:
            return MATERIAL_CHITIN_SCALES
        if C_v >= 0.085:
            return MATERIAL_DRAPED_CLOTH

    return MATERIAL_FORGED_METAL


# ---------------------------------------------------------------------------
# 3. Seven Hand-Ramped Pixel Material Shaders (Contiguous Box-Net Painters)
# ---------------------------------------------------------------------------


def _paint_box_net_material(
    px: int,
    py: int,
    pz: int,
    material_type: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    seed_str: str = "cube",
    emissive_rune: bool = False,
    vibrant_mode: bool = True,
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]:
    """Paint a cube's contiguous box-net (2*pz + 2*px) x (pz + py).

    Returns:
      rgba: (H_net, W_net, 4) uint8 array
      step_map: (H_net, W_net) int16 ramp step index (-1 for transparent/accent)
      emissive: optional (H_net, W_net, 4) uint8 array if rune/core pixels glow
    """
    pw = max(1, int(px))
    ph = max(1, int(py))
    pd = max(1, int(pz))
    w_net = 2 * pd + 2 * pw
    h_net = pd + ph

    rgba = np.zeros((h_net, w_net, 4), dtype=np.uint8)
    step_map = np.full((h_net, w_net), -1, dtype=np.int16)
    emissive: Optional[np.ndarray] = None

    n_ramp = len(ramp)
    max_s = n_ramp - 1
    seed = _det_int(seed_str)
    mat = str(material_type or MATERIAL_FORGED_METAL).upper()

    # Horizontal perimeter strip indices: [east(pd), north(pw), west(pd), south(pw)]
    strip_w = w_net
    strip_h = ph
    face_spans: List[Tuple[str, int, int]] = [
        ("east", 0, pd),
        ("north", pd, pd + pw),
        ("west", pd + pw, 2 * pd + pw),
        ("south", 2 * pd + pw, 2 * pd + 2 * pw),
    ]

    # Allocate strip step grid and optional accent override grid
    s_strip = np.full((strip_h, strip_w), 3, dtype=np.int16)
    a_strip = np.full((strip_h, strip_w), -1, dtype=np.int16)

    # Top and bottom cap step grids
    s_up = np.full((pd, pw), min(max_s, 4), dtype=np.int16)
    a_up = np.full((pd, pw), -1, dtype=np.int16)
    s_down = np.full((pd, pw), 2 if vibrant_mode else 1, dtype=np.int16)

    yy, xx = np.mgrid[0:strip_h, 0:strip_w]
    uy, ux = np.mgrid[0:pd, 0:pw]
    phase = seed % 13
    deep_shadow = 2 if vibrant_mode else 1
    dark_notch = 1 if vibrant_mode else 0

    if mat == MATERIAL_FORGED_METAL:
        # Clean diagonal metallic sheen running continuously around perimeter
        diag = (xx + yy + phase) % max(5, min(9, (strip_w // 4) + 3))
        s_strip[:, :] = 3
        s_strip[diag == 0] = 4
        s_strip[diag == 1] = 5
        s_strip[diag == 2] = 4
        s_strip[diag == 4] = 2

        # Inner bevel and rivets: in vibrant mode reserve for medium/large plates (>= 7px / >= 9px)
        min_panel = 7 if vibrant_mode else 5
        min_rivet = 9 if vibrant_mode else 5
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            if fw >= min_panel and strip_h >= min_panel:
                s_strip[1, fx0 + 1 : fx1 - 1] = np.minimum(s_strip[1, fx0 + 1 : fx1 - 1], 2)
                s_strip[strip_h - 2, fx0 + 1 : fx1 - 1] = 2
                s_strip[1 : strip_h - 1, fx0 + 1] = np.minimum(s_strip[1 : strip_h - 1, fx0 + 1], 2)
                s_strip[1 : strip_h - 1, fx1 - 2] = deep_shadow
                if fw >= min_rivet and strip_h >= min_rivet:
                    for rx, ry in (
                        (fx0 + 1, 1),
                        (fx1 - 2, 1),
                        (fx0 + 1, strip_h - 2),
                        (fx1 - 2, strip_h - 2),
                    ):
                        s_strip[ry, rx] = 5 if ry == 1 else 4
                        if ry + 1 < strip_h - 1:
                            s_strip[ry + 1, rx] = deep_shadow
            if not vibrant_mode and fw >= 3:
                s_strip[:, fx0] = np.maximum(s_strip[:, fx0], 4)
                s_strip[:, fx1 - 1] = np.minimum(s_strip[:, fx1 - 1], 1)

        # Crisp 1px bright top bevel & bottom bevel
        s_strip[0, :] = 5
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            s_strip[0, fx0] = max_s
            if not vibrant_mode and fw >= 4:
                chip_x = fx0 + 1 + ((seed + fx0) % max(1, fw - 2))
                s_strip[0, chip_x] = 2
                if chip_x + 1 < fx1:
                    s_strip[0, chip_x + 1] = max_s
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = deep_shadow
            if not vibrant_mode:
                for _fname, fx0, fx1 in face_spans:
                    s_strip[strip_h - 1, fx1 - 1] = 0

        # Top face: bright plate with diagonal sheen & crisp bevel rim
        u_diag = (ux + uy + phase) % max(4, min(7, pw + 1))
        s_up[:, :] = 4
        s_up[u_diag == 0] = 5
        s_up[u_diag == 2] = 3
        if pw >= 4 and pd >= 4:
            s_up[1 : pd - 1, 1 : pw - 1] = np.where(u_diag[1 : pd - 1, 1 : pw - 1] == 0, 5, 3)
        s_up[0, :] = 5
        s_up[:, 0] = 5
        s_up[pd - 1, :] = max_s
        if pw >= 2 and pd >= 2:
            s_up[:, pw - 1] = 2
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0
            s_down[pd - 1, :] = 0

    elif mat == MATERIAL_GILDED_PLATE:
        # Sunlit honey-gold plate with clean engraved filigree on large plates
        s_strip[:, :] = 3
        if strip_h >= 3:
            v_norm = yy / float(max(1, strip_h - 1))
            s_strip[v_norm < 0.38] = 4
            s_strip[v_norm > 0.72] = 2

        min_socket = 7 if vibrant_mode else 4
        min_filigree = 8 if vibrant_mode else 5
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            if fw >= min_socket and strip_h >= min_socket:
                s_strip[1, fx0 + 1 : fx1 - 1] = deep_shadow
                s_strip[strip_h - 2, fx0 + 1 : fx1 - 1] = deep_shadow
                s_strip[1 : strip_h - 1, fx0 + 1] = 2
                s_strip[1 : strip_h - 1, fx1 - 2] = deep_shadow
            if fw >= min_filigree and strip_h >= min_filigree:
                cx = fx0 + fw // 2
                cy = strip_h // 2
                rad = min((fw - 3) // 2, (strip_h - 3) // 2)
                for dy_r in range(-rad, rad + 1):
                    for dx_r in range(-rad, rad + 1):
                        man = abs(dx_r) + abs(dy_r)
                        ry = cy + dy_r
                        rx = cx + dx_r
                        if 1 <= ry < strip_h - 1 and fx0 + 1 <= rx < fx1 - 1:
                            if man == rad:
                                s_strip[ry, rx] = deep_shadow
                            elif man == max(0, rad - 1):
                                s_strip[ry, rx] = 5 if dy_r <= 0 else 4
                s_strip[cy, cx] = max_s
                if cy + 1 < strip_h - 1:
                    s_strip[cy + 1, cx] = deep_shadow
            if not vibrant_mode and fw >= 3:
                s_strip[:, fx0] = np.maximum(s_strip[:, fx0], 4)
                s_strip[:, fx1 - 1] = np.minimum(s_strip[:, fx1 - 1], 1)

        s_strip[0, :] = 5
        for _fname, fx0, fx1 in face_spans:
            s_strip[0, fx0] = max_s
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = deep_shadow if vibrant_mode else 0

        s_up[:, :] = 4
        if pw >= 4 and pd >= 4:
            s_up[1 : pd - 1, 1 : pw - 1] = 3
            s_up[pd // 2, 1 : pw - 1] = deep_shadow
            s_up[1 : pd - 1, pw // 2] = deep_shadow
            s_up[pd // 2, pw // 2] = max_s
        s_up[0, :] = 5
        s_up[pd - 1, :] = max_s
        s_up[:, 0] = 5
        if pw >= 2:
            s_up[:, pw - 1] = 2
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0

    elif mat == MATERIAL_FEATHER_PLUMAGE:
        # Clean overlapping sunlit bird/flame feather barbs (never metal frames or square runes)
        col_w = 4 if strip_w >= 16 else 3
        feather_h = 5 if strip_h >= 10 else 4
        row_i = yy // feather_h
        ly = yy % feather_h
        lx = (xx + (row_i % 2) * (col_w // 2) + phase) % col_w
        mid_x = col_w // 2
        dist_mid = np.abs(lx - mid_x)

        # Smooth sunlit barb chevron: bright central rachis + angled overlapping vane barbs
        s_strip[:, :] = 3
        diag_barb = (ly + dist_mid) % feather_h
        s_strip[diag_barb <= 1] = 4
        # Central sunlit feather rachis shaft
        s_strip[(lx == mid_x) & (ly < feather_h - 1)] = 5
        # Soft scalloped feather tip overlap at bottom of each vane
        is_notch = (ly == feather_h - 1) & (dist_mid >= 1)
        s_strip[is_notch] = 2
        if not vibrant_mode:
            s_strip[(ly == feather_h - 1) & (dist_mid >= 2)] = 1
        elif strip_h >= 7:
            s_strip[(ly == feather_h - 1) & (dist_mid >= 2)] = 1
        # Upper feather tip sunlit glint
        s_strip[(ly == 0) & (lx == mid_x)] = max_s

        # Optional glowing flame-feather tips on emissive phoenix wings
        if emissive_rune and strip_h >= 7:
            if emissive is None:
                emissive = np.zeros((h_net, w_net, 4), dtype=np.uint8)
            tip_col = accent_ramp[-1] if accent_ramp else oklch_to_rgb_gamut_safe(0.92, 0.14, 86.0)
            tip_mask = (ly == 0) & (lx == mid_x) & (yy < strip_h - 1)
            em_y, em_x = np.where(tip_mask)
            for ty, tx in zip(em_y.tolist(), em_x.tolist()):
                emissive[pd + ty, tx] = (tip_col[0], tip_col[1], tip_col[2], 215)

        # Sunlit top crest & soft colored trailing feather edge
        s_strip[0, :] = np.where(lx[0, :] == mid_x, max_s, 5)
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = 2 if vibrant_mode else 1

        # Top cap: layered overlapping shoulder covert feathers
        u_row = uy // max(2, feather_h - 1)
        u_ly = uy % max(2, feather_h - 1)
        u_lx = (ux + (u_row % 2) * (col_w // 2)) % col_w
        s_up[:, :] = 4
        s_up[u_lx == mid_x] = 5
        s_up[(u_ly == max(2, feather_h - 1) - 1) & (u_lx != mid_x)] = 3
        s_up[0, :] = 5
        s_up[pd - 1, :] = max_s
        s_down[:, :] = 2 if vibrant_mode else 1

    elif mat == MATERIAL_DRAPED_CLOTH:
        # Continuous top-to-bottom drapery fold valleys across the full perimeter strip
        fold_period = max(3.0, min(5.5, float(strip_w) / max(4.0, round(strip_w / 4.2))))
        sway = 0.55 * np.sin((yy.astype(np.float64) / max(1.0, float(strip_h))) * math.pi)
        fold_wave = np.sin((xx.astype(np.float64) + sway + phase * 0.5) * (2.0 * math.pi / fold_period))
        s_strip[:, :] = 3
        s_strip[fold_wave < -0.52] = 1 if (not vibrant_mode or strip_h >= 7) else 2
        s_strip[(fold_wave >= -0.52) & (fold_wave < -0.15)] = 2
        s_strip[(fold_wave >= 0.25) & (fold_wave < 0.70)] = 4
        s_strip[fold_wave >= 0.70] = 5

        # Subtle linen weave in midtones
        if not vibrant_mode or strip_h >= 7:
            weave_mask = (s_strip == 3) & (((xx + yy * 2) % 4) == 0)
            s_strip[weave_mask] = 2

        # Stitched 1px gold/accent hem border along bottom on medium/large cloth pieces
        hem_min_h = 7 if vibrant_mode else 4
        if strip_h >= hem_min_h:
            hem_y = strip_h - 2
            a_strip[hem_y, :] = np.where((xx[hem_y, :] % 2) == 0, 2, 1)
            if hem_y - 1 >= 1:
                s_strip[hem_y - 1, :] = np.minimum(s_strip[hem_y - 1, :], 2)

        # Lit top bevel & shadowed folded bottom bevel
        s_strip[0, :] = np.where(fold_wave[0, :] > 0.0, max_s, 5)
        if strip_h >= 2:
            if vibrant_mode:
                s_strip[strip_h - 1, :] = 2
            else:
                s_strip[strip_h - 1, :] = np.where(fold_wave[strip_h - 1, :] < 0.0, 0, 1)

        s_up[:, :] = 4
        if pw >= 4 and pd >= 4:
            s_up[1 : pd - 1, 1 : pw - 1] = np.where(((ux[1 : pd - 1, 1 : pw - 1] + uy[1 : pd - 1, 1 : pw - 1]) % 3) == 0, 3, 4)
        s_up[0, :] = 5
        s_up[pd - 1, :] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0

    elif mat == MATERIAL_CHITIN_SCALES:
        # Overlapping imbricated U-shaped / diamond scale shingles wrapping continuously
        cell_w = 3 if strip_w < 24 else 4
        cell_h = 3 if strip_h < 10 else 4
        row_idx = yy // cell_h
        ly = yy % cell_h
        x_shift = (xx + (row_idx % 2) * (cell_w // 2) + phase) % cell_w
        cx_cell = (cell_w - 1) * 0.5

        s_strip[:, :] = 3
        is_bottom_row = ly == (cell_h - 1)
        is_side_edge = (x_shift == 0) | (x_shift == cell_w - 1)
        is_u_crevice = is_bottom_row | ((ly == cell_h - 2) & is_side_edge)
        s_strip[is_u_crevice] = deep_shadow
        s_strip[is_bottom_row & (np.abs(x_shift - cx_cell) <= 0.6)] = dark_notch

        is_tip = (ly == 0) & (np.abs(x_shift - cx_cell) <= 0.6)
        is_ridge = (ly == 1) & (np.abs(x_shift - cx_cell) <= 1.0)
        s_strip[is_ridge] = 4
        s_strip[is_tip] = 5
        if strip_h >= 4:
            s_strip[is_tip & (yy < strip_h // 2)] = max_s

        s_strip[0, :] = np.maximum(s_strip[0, :], 5)
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = np.minimum(s_strip[strip_h - 1, :], deep_shadow)

        u_row = uy // max(2, cell_h - 1)
        u_ly = uy % max(2, cell_h - 1)
        u_xs = (ux + (u_row % 2) * (cell_w // 2)) % cell_w
        s_up[:, :] = 4
        s_up[u_ly == max(2, cell_h - 1) - 1] = 2
        s_up[(u_ly == 0) & (np.abs(u_xs - cx_cell) <= 0.6)] = max_s
        s_up[pd - 1, :] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[(uy % 2) == 0] = 0

    elif mat == MATERIAL_LAYERED_FUR:
        # Directional downward V-tuft fur clusters (never horizontal stripes)
        tuft_w = 4 if strip_w >= 16 else 3
        tuft_h = 4 if strip_h >= 8 else 3
        row_i = yy // tuft_h
        ly = yy % tuft_h
        lx = (xx + (row_i % 2) * (tuft_w // 2) + phase) % tuft_w
        mid_x = tuft_w // 2
        dist_mid = np.abs(lx - mid_x)

        s_strip[:, :] = 3
        v_limit = np.maximum(0, (tuft_h - 1 - ly))
        inside_tuft = dist_mid <= v_limit
        s_strip[~inside_tuft] = deep_shadow
        tip_shadow = (ly == tuft_h - 1) & (dist_mid >= 1)
        s_strip[tip_shadow] = dark_notch
        s_strip[inside_tuft & (dist_mid == 0)] = 4
        s_strip[inside_tuft & (dist_mid == 0) & (ly <= 1)] = 5
        s_strip[(ly == tuft_h - 2) & (dist_mid == 0) & ((row_i + (xx // tuft_w)) % 2 == 0)] = 5

        s_strip[0, :] = np.where((xx[0, :] % 2) == 0, 5, 4)
        if strip_h >= 2:
            if vibrant_mode:
                s_strip[strip_h - 1, :] = 2
            else:
                s_strip[strip_h - 1, :] = np.where(dist_mid[strip_h - 1, :] == 0, 1, 0)

        u_lx = (ux + (uy // 2)) % tuft_w
        s_up[:, :] = 4
        s_up[u_lx == 0] = 2
        s_up[u_lx == mid_x] = 5
        s_up[0, :] = 5
        s_up[pd - 1, :] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[((ux + uy) % 3) == 0] = 0

    elif mat == MATERIAL_WEATHERED_STONE:
        # Ashlar stone masonry bricks wrapping continuously across corners
        course_h = 4 if strip_h >= 8 else max(2, strip_h // 2)
        brick_w = 5 if strip_w >= 20 else 4
        row_i = yy // course_h
        ly = yy % course_h
        x_off = (xx + (row_i % 2) * (brick_w // 2) + phase)
        bx = x_off % brick_w
        brick_id = (row_i * 31 + (x_off // brick_w) * 17 + seed) % 5

        s_strip[:, :] = 3
        s_strip[brick_id == 0] = 2
        s_strip[brick_id == 4] = 4

        if course_h >= 3:
            s_strip[ly == 1] = np.minimum(max_s, s_strip[ly == 1] + 1)
            s_strip[ly == course_h - 1] = np.maximum(deep_shadow, s_strip[ly == course_h - 1] - 1)

        mortar_h = (ly == 0) & (yy > 0)
        mortar_v = bx == 0
        s_strip[mortar_h | mortar_v] = deep_shadow
        s_strip[mortar_h & mortar_v] = dark_notch

        min_crack = 7 if vibrant_mode else 5
        min_rune = 7 if vibrant_mode else 6
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            if fw >= min_crack and strip_h >= min_crack:
                ck_x0 = fx0 + 1 + ((seed + fx0) % max(1, fw - 3))
                ck_y0 = 1 + (seed % max(1, strip_h - 3))
                for k in range(min(3, fw - 2, strip_h - 2)):
                    cy_k = min(strip_h - 2, ck_y0 + k)
                    cx_k = min(fx1 - 2, ck_x0 + k)
                    s_strip[cy_k, cx_k] = dark_notch
                    if cx_k + 1 < fx1 - 1:
                        s_strip[cy_k, cx_k + 1] = 5

            if fw >= min_rune and strip_h >= min_rune:
                rx = fx0 + fw // 2
                ry = strip_h // 2
                if emissive_rune:
                    if emissive is None:
                        emissive = np.zeros((h_net, w_net, 4), dtype=np.uint8)
                    rune_rgb = oklch_to_rgb_gamut_safe(0.86, 0.17, 205.0)
                    for drx, dry in ((0, -1), (0, 0), (0, 1), (-1, 0), (1, 0)):
                        px_r = rx + drx
                        py_r = ry + dry
                        if fx0 + 1 <= px_r < fx1 - 1 and 1 <= py_r < strip_h - 1:
                            emissive[pd + py_r, px_r] = (rune_rgb[0], rune_rgb[1], rune_rgb[2], 235)
                            s_strip[py_r, px_r] = max_s
                else:
                    a_strip[1, fx0 + 1] = 2
                    if fx0 + 2 < fx1 - 1:
                        a_strip[1, fx0 + 2] = 1

        s_strip[0, :] = 5
        s_strip[0, (xx[0, :] % brick_w) == 0] = 3
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = deep_shadow if vibrant_mode else 0

        s_up[:, :] = 4
        if pw >= 4 and pd >= 4:
            s_up[(uy % 3) == 0] = 2
            s_up[(ux % 4) == 0] = 2
        s_up[0, :] = 5
        s_up[pd - 1, :] = max_s
        s_up[:, 0] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0

    elif mat == MATERIAL_HEARTWOOD_TIMBER:
        # Continuous longitudinal wood grain with organic knots + iron reinforcement bands
        grain_wave = np.sin(xx.astype(np.float64) * 1.35 + 0.45 * np.sin(yy.astype(np.float64) * 0.65) + phase)
        s_strip[:, :] = 3
        s_strip[grain_wave < -0.45] = 2
        s_strip[grain_wave > 0.48] = 4

        if strip_w >= 8:
            plank_seam = ((xx + phase) % 5) == 0
            s_strip[plank_seam] = deep_shadow
            s_strip[((xx + phase) % 5) == 1] = np.minimum(max_s, s_strip[((xx + phase) % 5) == 1] + 1)

        min_knot = 7 if vibrant_mode else 5
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            if fw >= min_knot and strip_h >= min_knot:
                kx = fx0 + 2 + ((seed + fx0) % max(1, fw - 3))
                ky = 2 + ((seed // 3) % max(1, strip_h - 4))
                s_strip[ky, kx] = deep_shadow
                if ky - 1 >= 1:
                    s_strip[ky - 1, kx] = 2
                if kx + 1 < fx1 - 1:
                    s_strip[ky, kx + 1] = 4

        band_min_h = 8 if vibrant_mode else 6
        if strip_h >= band_min_h:
            band_y = 2
            a_strip[band_y, :] = np.where((xx[band_y, :] % 3) == 0, 3, 1)
            if band_y + 1 < strip_h - 1:
                s_strip[band_y + 1, :] = deep_shadow if vibrant_mode else 0
            if strip_h >= 10:
                band_y2 = strip_h - 3
                a_strip[band_y2, :] = np.where((xx[band_y2, :] % 3) == 0, 2, 1)
                if band_y2 + 1 < strip_h - 1:
                    s_strip[band_y2 + 1, :] = deep_shadow if vibrant_mode else 0

        s_strip[0, :] = 5
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = deep_shadow

        cx_u = (pw - 1) * 0.5
        cy_u = (pd - 1) * 0.5
        ring_r = np.hypot(ux - cx_u, uy - cy_u)
        s_up[:, :] = np.where((np.rint(ring_r).astype(np.int32) % 2) == 0, 4, 3)
        s_up[0, :] = 5
        s_up[pd - 1, :] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0

    elif mat == MATERIAL_LEATHER_STRAP:
        # Fine pebbled leather grain + tan saddle stitching + brass buckle
        pebble = ((xx * 3 + yy * 5 + phase) % 7)
        s_strip[:, :] = 3
        s_strip[pebble == 0] = 2
        s_strip[pebble == 3] = 4

        stitch_min_h = 7 if vibrant_mode else 4
        if strip_h >= stitch_min_h:
            stitch_y = 1
            s_strip[stitch_y, :] = np.where((xx[stitch_y, :] % 2) == 0, 5, 2)
            s_strip[strip_h - 2, :] = np.where((xx[strip_h - 2, :] % 2) == 0, 4, deep_shadow)

        _, nx0, nx1 = face_spans[1]
        nfw = nx1 - nx0
        buckle_min = 7 if vibrant_mode else 3
        if nfw >= max(4, buckle_min) and strip_h >= buckle_min:
            bx0 = nx0 + max(1, (nfw - 2) // 2)
            bx1 = min(nx1 - 1, bx0 + 2)
            by0 = max(0, (strip_h - 2) // 2)
            by1 = min(strip_h - 1, by0 + 2)
            a_strip[by0:by1, bx0:bx1] = 2
            a_strip[by0, bx0] = 3
            if by1 < strip_h:
                s_strip[by1, bx0:bx1] = deep_shadow if vibrant_mode else 0

        s_strip[0, :] = 5
        if strip_h >= 2:
            s_strip[strip_h - 1, :] = deep_shadow if vibrant_mode else 0

        s_up[:, :] = 4
        s_up[0, :] = 5
        s_up[pd - 1, :] = 5
        s_down[:, :] = deep_shadow
        if not vibrant_mode:
            s_down[0, :] = 0

    else:
        # SKIN_ORGANIC: clean warm pixel skin with gentle top light and lower chin/jaw contour
        s_strip[:, :] = 3
        if strip_h >= 3:
            s_strip[0, :] = 5
            s_strip[1, :] = 4
            s_strip[strip_h - 1, :] = deep_shadow
            if strip_h >= 5:
                s_strip[strip_h - 2, :] = 2
        s_up[:, :] = 4
        s_up[0, :] = 5
        s_down[:, :] = deep_shadow

    # Anti-clutter smart beveling pass (vibrant_mode=True)
    if vibrant_mode:
        for _fname, fx0, fx1 in face_spans:
            fw = fx1 - fx0
            if min(fw, strip_h) < 7:
                # Small face (< 7px): NO dark 1px cage borders or accent clutter.
                # Clean 2-3 tone sunlit top -> vibrant mid -> soft colored bottom gradient.
                a_strip[:, fx0:fx1] = -1
                if strip_h == 1:
                    s_strip[0, fx0:fx1] = 4
                elif strip_h == 2:
                    s_strip[0, fx0:fx1] = 5
                    s_strip[1, fx0:fx1] = 2
                else:
                    upper_end = max(1, (strip_h * 2) // 5)
                    s_strip[0, fx0:fx1] = 5
                    s_strip[1:upper_end, fx0:fx1] = 4
                    s_strip[upper_end : strip_h - 1, fx0:fx1] = 3
                    s_strip[strip_h - 1, fx0:fx1] = 2
            else:
                # Medium/large plate (>= 7px): crisp warm sunlit 1px top/left rim (+0.09..0.11 L)
                # + soft saturated colored bottom/right shade (-0.06..0.07 L), zero black cages.
                s_strip[:, fx0:fx1] = np.maximum(s_strip[:, fx0:fx1], 1)
                s_strip[0, fx0:fx1] = np.maximum(s_strip[0, fx0:fx1], 5)
                s_strip[0, fx0] = max_s
                if strip_h >= 3:
                    s_strip[1 : strip_h - 1, fx0] = np.maximum(s_strip[1 : strip_h - 1, fx0], 4)
                    s_strip[1 : strip_h - 1, fx1 - 1] = np.minimum(s_strip[1 : strip_h - 1, fx1 - 1], 2)
                    s_strip[1 : strip_h - 1, fx1 - 1] = np.maximum(s_strip[1 : strip_h - 1, fx1 - 1], 2)
                if strip_h >= 2:
                    s_strip[strip_h - 1, fx0:fx1] = 2

        if min(pw, pd) < 7:
            a_up[:, :] = -1
            s_up[:, :] = 4
            s_up[0, :] = 5
            s_up[pd - 1, :] = 5
            s_down[:, :] = 2
        else:
            s_up[:, :] = np.maximum(s_up, 2)
            s_up[0, :] = 5
            s_up[:, 0] = 5
            s_up[pd - 1, :] = max_s
            s_down[:, :] = np.maximum(s_down, 2)

    # Write horizontal strip into rgba[pd:pd+ph, 0:w_net]
    ramp_arr = np.array(ramp, dtype=np.uint8)
    acc_arr = np.array(accent_ramp, dtype=np.uint8)

    s_strip_c = np.clip(s_strip, 0, max_s)
    strip_rgb = ramp_arr[s_strip_c]
    acc_mask = a_strip >= 0
    if np.any(acc_mask):
        strip_rgb[acc_mask] = acc_arr[np.clip(a_strip[acc_mask], 0, len(accent_ramp) - 1)]
    rgba[pd : pd + ph, 0:w_net, :3] = strip_rgb
    rgba[pd : pd + ph, 0:w_net, 3] = 255
    step_map[pd : pd + ph, 0:w_net] = np.where(acc_mask, -1, s_strip_c)

    # Write up face into rgba[0:pd, pd:pd+pw]
    s_up_c = np.clip(s_up, 0, max_s)
    up_rgb = ramp_arr[s_up_c]
    u_acc_mask = a_up >= 0
    if np.any(u_acc_mask):
        up_rgb[u_acc_mask] = acc_arr[np.clip(a_up[u_acc_mask], 0, len(accent_ramp) - 1)]
    rgba[0:pd, pd : pd + pw, :3] = up_rgb
    rgba[0:pd, pd : pd + pw, 3] = 255
    step_map[0:pd, pd : pd + pw] = np.where(u_acc_mask, -1, s_up_c)

    # Write down face into rgba[0:pd, pd+pw:pd+2*pw]
    s_down_c = np.clip(s_down, 0, max_s)
    rgba[0:pd, pd + pw : pd + 2 * pw, :3] = ramp_arr[s_down_c]
    rgba[0:pd, pd + pw : pd + 2 * pw, 3] = 255
    step_map[0:pd, pd + pw : pd + 2 * pw] = s_down_c

    return rgba, step_map, emissive


# ---------------------------------------------------------------------------
# 4. Blockbench Model Inspection, Texture Extraction, and Palette Curation
# ---------------------------------------------------------------------------


def _decode_bbmodel_textures(
    bbmodel: Mapping[str, Any],
    source_dir: Optional[Path] = None,
) -> List[Optional[np.ndarray]]:
    """Decode embedded data-URI or sidecar PNG textures from a .bbmodel dict."""
    out: List[Optional[np.ndarray]] = []
    for tex in bbmodel.get("textures") or []:
        if not isinstance(tex, Mapping):
            out.append(None)
            continue
        arr: Optional[np.ndarray] = None
        src = str(tex.get("source") or "")
        if src.startswith("data:image") and "," in src:
            try:
                raw = base64.b64decode(src.split(",", 1)[1])
                arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"), dtype=np.uint8)
            except Exception:
                arr = None
        if arr is None and source_dir is not None:
            for key in ("path", "name"):
                rel = str(tex.get(key) or "").strip()
                if not rel:
                    continue
                cand = source_dir / Path(rel).name
                if cand.is_file():
                    try:
                        arr = np.asarray(Image.open(cand).convert("RGBA"), dtype=np.uint8)
                        break
                    except Exception:
                        pass
        out.append(arr)
    return out


def _encode_png_data_uri(rgba: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _build_element_group_map(bbmodel: Mapping[str, Any]) -> Dict[str, str]:
    """Map every element UUID to its enclosing bone/group name."""
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {}
    for grp in bbmodel.get("groups") or []:
        if isinstance(grp, Mapping) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    mapping: Dict[str, str] = {}

    def _walk(nodes: Sequence[Any], current_group: str) -> None:
        for node in nodes:
            if isinstance(node, str):
                mapping[node] = current_group
            elif isinstance(node, Mapping):
                uid = str(node.get("uuid") or "")
                g_name = str(node.get("name") or groups_by_uuid.get(uid, {}).get("name") or current_group)
                _walk(node.get("children") or [], g_name)

    _walk(bbmodel.get("outliner") or [], "root")
    return mapping


def _compute_element_world_transforms(
    bbmodel: Mapping[str, Any],
) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """Compute rest-pose world (R_3x3, t_3) per element UUID from outliner hierarchy."""
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {}
    for grp in bbmodel.get("groups") or []:
        if isinstance(grp, Mapping) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    elem_bone_xform: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}

    def _walk(nodes: Sequence[Any], R_p: np.ndarray, t_p: np.ndarray) -> None:
        for node in nodes:
            if isinstance(node, str):
                elem_bone_xform[node] = (R_p, t_p)
            elif isinstance(node, Mapping):
                uid = str(node.get("uuid") or "")
                merged = dict(groups_by_uuid.get(uid, {}))
                merged.update(node)
                rot = merged.get("rotation") or [0.0, 0.0, 0.0]
                orig = merged.get("origin") or [0.0, 0.0, 0.0]
                if any(abs(float(v)) > 1e-6 for v in rot):
                    R_loc = _euler_zyx_matrix(float(rot[0]), float(rot[1]), float(rot[2]))
                    o_v = np.array([float(orig[0]), float(orig[1]), float(orig[2])], dtype=np.float64)
                    t_loc = o_v - R_loc @ o_v
                else:
                    R_loc = np.eye(3, dtype=np.float64)
                    t_loc = np.zeros(3, dtype=np.float64)
                R_w = R_p @ R_loc
                t_w = R_p @ t_loc + t_p
                _walk(merged.get("children") or [], R_w, t_w)

    _walk(bbmodel.get("outliner") or [], np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64))
    return elem_bone_xform


def _cube_world_aabb(
    el: Mapping[str, Any],
    bone_xform: Tuple[np.ndarray, np.ndarray],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (aabb_min, aabb_max, R_total, t_total) for a Blockbench cube."""
    f_raw = el.get("from") or [0.0, 0.0, 0.0]
    t_raw = el.get("to") or [0.0, 0.0, 0.0]
    inf = float(el.get("inflate") or 0.0)
    x0 = min(float(f_raw[0]), float(t_raw[0])) - inf
    x1 = max(float(f_raw[0]), float(t_raw[0])) + inf
    y0 = min(float(f_raw[1]), float(t_raw[1])) - inf
    y1 = max(float(f_raw[1]), float(t_raw[1])) + inf
    z0 = min(float(f_raw[2]), float(t_raw[2])) - inf
    z1 = max(float(f_raw[2]), float(t_raw[2])) + inf

    R_b, t_b = bone_xform
    rot = el.get("rotation") or [0.0, 0.0, 0.0]
    if any(abs(float(v)) > 1e-6 for v in rot):
        R_c = _euler_zyx_matrix(float(rot[0]), float(rot[1]), float(rot[2]))
        orig = el.get("origin") or [0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)]
        o_v = np.array([float(orig[0]), float(orig[1]), float(orig[2])], dtype=np.float64)
        t_c = o_v - R_c @ o_v
        R_tot = R_b @ R_c
        t_tot = R_b @ t_c + t_b
    else:
        R_tot = R_b
        t_tot = t_b

    corners = np.array(
        [
            [x0, y0, z0],
            [x1, y0, z0],
            [x0, y1, z0],
            [x1, y1, z0],
            [x0, y0, z1],
            [x1, y0, z1],
            [x0, y1, z1],
            [x1, y1, z1],
        ],
        dtype=np.float64,
    )
    w_corners = (corners @ R_tot.T) + t_tot
    return w_corners.min(axis=0), w_corners.max(axis=0), R_tot, t_tot


def _extract_face_crop(
    tex_rgba: np.ndarray,
    uv_raw: Sequence[float],
    uv_res: Tuple[float, float],
) -> Optional[np.ndarray]:
    """Extract an RGBA crop corresponding to a Blockbench face UV rectangle."""
    th, tw = tex_rgba.shape[:2]
    uw = max(1e-6, float(uv_res[0]))
    uh = max(1e-6, float(uv_res[1]))
    u1 = float(uv_raw[0]) * tw / uw
    v1 = float(uv_raw[1]) * th / uh
    u2 = float(uv_raw[2]) * tw / uw
    v2 = float(uv_raw[3]) * th / uh
    flip_x = u2 < u1
    flip_y = v2 < v1
    x0 = max(0, min(tw - 1, int(math.floor(min(u1, u2)))))
    x1 = max(x0 + 1, min(tw, int(math.ceil(max(u1, u2)))))
    y0 = max(0, min(th - 1, int(math.floor(min(v1, v2)))))
    y1 = max(y0 + 1, min(th, int(math.ceil(max(v1, v2)))))
    crop = tex_rgba[y0:y1, x0:x1, :].copy()
    if crop.size == 0:
        return None
    if flip_x:
        crop = crop[:, ::-1, :]
    if flip_y:
        crop = crop[::-1, :, :]
    return crop


def _is_alpha_cutout_cube(
    el: Mapping[str, Any],
    group_name: str,
    textures: Sequence[Optional[np.ndarray]],
    tex_uv_res: Sequence[Tuple[float, float]],
    tex_id_map: Mapping[str, int],
) -> Tuple[bool, Optional[np.ndarray], Optional[str]]:
    """Detect alpha-cutout thin_plane / 0.0v cubes and extract their best source crop."""
    f_raw = el.get("from") or [0.0, 0.0, 0.0]
    t_raw = el.get("to") or [0.0, 0.0, 0.0]
    inf = float(el.get("inflate") or 0.0)
    dx = abs(float(t_raw[0]) - float(f_raw[0])) + 2.0 * abs(inf)
    dy = abs(float(t_raw[1]) - float(f_raw[1])) + 2.0 * abs(inf)
    dz = abs(float(t_raw[2]) - float(f_raw[2])) + 2.0 * abs(inf)
    is_thin = (dx <= 0.12) or (dy <= 0.12) or (dz <= 0.12)

    el_name = str(el.get("name") or "").lower()
    grp_low = str(group_name or "").lower()
    has_token = any(tok in el_name or tok in grp_low for tok in _ALPHA_PLANE_TOKENS)

    faces = el.get("faces") if isinstance(el.get("faces"), Mapping) else {}
    best_crop: Optional[np.ndarray] = None
    best_face: Optional[str] = None
    best_area = -1
    has_transparency = False

    for fn in FACE_ORDER:
        fd = faces.get(fn)
        if not isinstance(fd, Mapping):
            continue
        t_ref = fd.get("texture")
        if t_ref is None or t_ref is False:
            continue
        t_idx = tex_id_map.get(str(t_ref), 0)
        if t_idx < 0 or t_idx >= len(textures) or textures[t_idx] is None:
            continue
        uv_raw = fd.get("uv")
        if not isinstance(uv_raw, (list, tuple)) or len(uv_raw) < 4:
            continue
        if abs(float(uv_raw[2]) - float(uv_raw[0])) < 1e-4 or abs(float(uv_raw[3]) - float(uv_raw[1])) < 1e-4:
            continue
        crop = _extract_face_crop(textures[t_idx], uv_raw, tex_uv_res[t_idx])
        if crop is None:
            continue
        area = int(crop.shape[0] * crop.shape[1])
        alpha_ch = crop[:, :, 3]
        trans_frac = float(np.mean(alpha_ch < 128))
        opaque_frac = float(np.mean(alpha_ch >= 128))
        if trans_frac > 0.04 and opaque_frac > 0.01:
            has_transparency = True
            if area > best_area:
                best_area = area
                best_crop = crop
                best_face = fn
        elif is_thin and area > best_area and best_crop is None:
            best_area = area
            best_crop = crop
            best_face = fn

    if is_thin and (has_transparency or has_token or best_crop is not None):
        return True, best_crop, best_face
    if has_transparency and has_token:
        return True, best_crop, best_face
    return False, None, None


def _sample_cube_dominant_rgb(
    el: Mapping[str, Any],
    textures: Sequence[Optional[np.ndarray]],
    tex_uv_res: Sequence[Tuple[float, float]],
    tex_id_map: Mapping[str, int],
) -> Optional[Tuple[int, int, int]]:
    """Sample median opaque RGB from a cube's existing texture faces."""
    override_rgb = el.get("_v12_color_rgb")
    if isinstance(override_rgb, (list, tuple)) and len(override_rgb) >= 3:
        return enforce_min_dark_ink((int(override_rgb[0]), int(override_rgb[1]), int(override_rgb[2])))

    faces = el.get("faces") if isinstance(el.get("faces"), Mapping) else {}
    samples: List[np.ndarray] = []
    for fn in FACE_ORDER:
        fd = faces.get(fn)
        if not isinstance(fd, Mapping):
            continue
        t_ref = fd.get("texture")
        if t_ref is None or t_ref is False:
            continue
        t_idx = tex_id_map.get(str(t_ref), 0)
        if t_idx < 0 or t_idx >= len(textures) or textures[t_idx] is None:
            continue
        uv_raw = fd.get("uv")
        if not isinstance(uv_raw, (list, tuple)) or len(uv_raw) < 4:
            continue
        crop = _extract_face_crop(textures[t_idx], uv_raw, tex_uv_res[t_idx])
        if crop is None:
            continue
        op = crop[crop[:, :, 3] >= 128][:, :3]
        if op.shape[0] > 0:
            samples.append(op)
    if not samples:
        return None
    all_px = np.concatenate(samples, axis=0)
    med = np.median(all_px, axis=0)
    return enforce_min_dark_ink((int(round(med[0])), int(round(med[1])), int(round(med[2]))))


# ---------------------------------------------------------------------------
# 5. Skyline 2D Bin Packer & Vanilla-Coherent Box-Net Atlas Packer
# ---------------------------------------------------------------------------


@dataclass
class _PackItem:
    key: str
    w: int
    h: int
    u: int = 0
    v: int = 0


def _skyline_pack(items: List[_PackItem], atlas_w: int, atlas_h: int, pad: int = 0) -> bool:
    """Deterministic skyline bottom-left bin packer. Mutates item.u, item.v on success."""
    order = sorted(range(len(items)), key=lambda i: (-items[i].h, -items[i].w, items[i].key))
    # Skyline nodes as list of [x, y, width]
    skyline: List[List[int]] = [[0, 0, atlas_w]]

    for idx in order:
        it = items[idx]
        rw = it.w + pad
        rh = it.h + pad
        if rw > atlas_w or rh > atlas_h:
            return False

        best_y = atlas_h + 1
        best_x = atlas_w + 1
        best_i = -1

        for i in range(len(skyline)):
            x = skyline[i][0]
            if x + rw > atlas_w:
                continue
            y = skyline[i][1]
            width_left = rw
            j = i
            valid = True
            while width_left > 0:
                if j >= len(skyline):
                    valid = False
                    break
                y = max(y, skyline[j][1])
                if y + rh > atlas_h:
                    valid = False
                    break
                width_left -= skyline[j][2]
                j += 1
            if valid and (y < best_y or (y == best_y and x < best_x)):
                best_y = y
                best_x = x
                best_i = i

        if best_i < 0:
            return False

        it.u = best_x
        it.v = best_y

        new_node = [best_x, best_y + rh, rw]
        skyline.insert(best_i, new_node)

        k = best_i + 1
        while k < len(skyline):
            prev_end = skyline[k - 1][0] + skyline[k - 1][2]
            if skyline[k][0] < prev_end:
                shrink = prev_end - skyline[k][0]
                skyline[k][0] += shrink
                skyline[k][2] -= shrink
                if skyline[k][2] <= 0:
                    skyline.pop(k)
                    continue
            else:
                break
            k += 1

        # Merge adjacent skyline segments of identical height
        m = 0
        while m + 1 < len(skyline):
            if skyline[m][1] == skyline[m + 1][1]:
                skyline[m][2] += skyline[m + 1][2]
                skyline.pop(m + 1)
            else:
                m += 1

    return True


@dataclass
class CubeAtlasEntry:
    cube_index: int
    cube_uuid: str
    cube_name: str
    group_name: str
    material_type: str
    is_alpha_cutout: bool
    u: int
    v: int
    w_net: int
    h_net: int
    px: int
    py: int
    pz: int
    ramp: Tuple[Tuple[int, int, int], ...]
    face_rects: Dict[str, Tuple[int, int, int, int]] = field(default_factory=dict)


@dataclass
class PackedAtlasResult:
    diffuse_rgba: np.ndarray
    emissive_rgba: np.ndarray
    step_map: np.ndarray
    cube_id_map: np.ndarray
    atlas_size: Tuple[int, int]
    used_td: float
    entries: List[CubeAtlasEntry]
    palette_ramps: Dict[str, Tuple[Tuple[int, int, int], ...]]
    preserved_alpha_count: int


def _curate_model_ramps(
    cube_specs: Sequence[Tuple[str, Tuple[int, int, int]]],
    max_palette_colors: int = 64,
    vibrant_mode: bool = True,
) -> Tuple[List[Tuple[Tuple[int, int, int], ...]], Dict[str, Tuple[Tuple[int, int, int], ...]]]:
    """Cluster per-cube base colors by material into a curated 32-64 color palette."""
    # Reserve ~14 slots for shared accents & expressive eyes so solid ramps stay <= 64 colors
    max_ramps = max(4, min(7, (int(max_palette_colors) - 14) // 7))
    clusters: List[Tuple[str, Tuple[int, int, int], Tuple[Tuple[int, int, int], ...]]] = []
    assigned: List[Tuple[Tuple[int, int, int], ...]] = []
    registry: Dict[str, Tuple[Tuple[int, int, int], ...]] = {}

    for mat_type, base_rgb in cube_specs:
        # Try matching an existing cluster of the same material within Oklab distance
        best_idx = -1
        best_dist = 999.0
        for idx, (c_mat, c_rgb, _c_ramp) in enumerate(clusters):
            if c_mat != mat_type:
                continue
            d = oklab_distance(base_rgb, c_rgb)
            if d < best_dist:
                best_dist = d
                best_idx = idx

        merge_thresh = 0.14 if len(clusters) < max_ramps else 999.0
        if best_idx >= 0 and best_dist <= merge_thresh:
            assigned.append(clusters[best_idx][2])
        else:
            if len(clusters) >= max_ramps:
                # Merge into closest existing cluster of same material, or closest overall
                if best_idx >= 0:
                    assigned.append(clusters[best_idx][2])
                else:
                    nearest = min(
                        range(len(clusters)),
                        key=lambda i: oklab_distance(base_rgb, clusters[i][1]),
                    )
                    assigned.append(clusters[nearest][2])
            else:
                ramp = build_oklab_material_ramp(base_rgb, mat_type, steps=7, vibrant_mode=vibrant_mode)
                clusters.append((mat_type, base_rgb, ramp))
                registry[f"{mat_type}_{len(clusters)}"] = ramp
                assigned.append(ramp)

    return assigned, registry


def pack_v12_material_atlas(
    bbmodel: Dict[str, Any],
    *,
    target_td: float = 1.25,
    source_dir: Optional[Path] = None,
    max_palette_colors: int = 64,
    palette_overrides: Optional[Mapping[str, Tuple[int, int, int]]] = None,
    material_overrides: Optional[Mapping[str, str]] = None,
    vibrant_mode: bool = True,
) -> PackedAtlasResult:
    """Pack a vanilla-coherent 128x128 or 256x256 box-net atlas and paint sculpted materials.

    Preserves existing alpha-cutout thin_plane / 0.0v textures without wiping transparency
    and updates all element UVs in-place on `bbmodel`.
    """
    elements = bbmodel.get("elements") or []
    res = bbmodel.get("resolution") or {}
    res_w = float(res.get("width") or 16.0)
    res_h = float(res.get("height") or 16.0)

    src_textures = _decode_bbmodel_textures(bbmodel, source_dir=source_dir)
    tex_id_map: Dict[str, int] = {}
    tex_uv_res: List[Tuple[float, float]] = []
    emissive_src_by_idx: Dict[int, np.ndarray] = {}

    raw_tex_list = bbmodel.get("textures") or []
    for idx, tex_entry in enumerate(raw_tex_list):
        if not isinstance(tex_entry, Mapping):
            tex_uv_res.append((res_w, res_h))
            continue
        tex_id_map[str(idx)] = idx
        if "id" in tex_entry:
            tex_id_map[str(tex_entry["id"])] = idx
        if "uuid" in tex_entry:
            tex_id_map[str(tex_entry["uuid"])] = idx
        uw = float(tex_entry.get("uv_width") or res_w)
        uh = float(tex_entry.get("uv_height") or res_h)
        tex_uv_res.append((uw, uh))

    # Pair any existing emissive source texture (id 1 or *_e.png)
    for idx, tex_entry in enumerate(raw_tex_list):
        if not isinstance(tex_entry, Mapping):
            continue
        t_name = str(tex_entry.get("name") or "").lower()
        r_mode = str(tex_entry.get("render_mode") or "").lower()
        if (r_mode == "emissive" or t_name.endswith("_e.png")) and src_textures[idx] is not None:
            emissive_src_by_idx[0] = src_textures[idx]

    group_map = _build_element_group_map(bbmodel)
    mat_ov = {str(k).lower(): str(v).upper() for k, v in (material_overrides or {}).items()}
    pal_ov = {str(k).upper(): enforce_min_dark_ink(v) for k, v in (palette_overrides or {}).items()}

    # Inspect every cube: separate solid cubes from preserved alpha-cutout thin planes
    cube_meta: List[Dict[str, Any]] = []
    solid_specs_for_palette: List[Tuple[str, Tuple[int, int, int]]] = []
    solid_indices: List[int] = []

    for idx, el in enumerate(elements):
        if not isinstance(el, dict):
            continue
        if el.get("visibility", True) is False:
            continue
        el_type = str(el.get("type") or "cube").lower()
        if el_type not in ("cube", ""):
            continue
        uid = str(el.get("uuid") or f"cube_{idx}")
        el_name = str(el.get("name") or f"cube_{idx}")
        grp_name = group_map.get(uid, "root")
        if _is_skipped_name(el_name) or _is_skipped_name(grp_name):
            continue

        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_raw[0]) - float(f_raw[0]))
        dy = abs(float(t_raw[1]) - float(f_raw[1]))
        dz = abs(float(t_raw[2]) - float(f_raw[2]))

        is_alpha, alpha_crop, alpha_face = _is_alpha_cutout_cube(
            el, grp_name, src_textures, tex_uv_res, tex_id_map
        )
        # Extract matching emissive crop if present on alpha-cutout plane
        alpha_em_crop: Optional[np.ndarray] = None
        if is_alpha and alpha_face is not None and 0 in emissive_src_by_idx:
            faces_d = el.get("faces") if isinstance(el.get("faces"), Mapping) else {}
            fd = faces_d.get(alpha_face) if isinstance(faces_d, Mapping) else None
            if isinstance(fd, Mapping) and isinstance(fd.get("uv"), (list, tuple)) and len(fd["uv"]) >= 4:
                ec = _extract_face_crop(emissive_src_by_idx[0], fd["uv"], tex_uv_res[0])
                if ec is not None and np.any(ec[:, :, 3] > 0):
                    alpha_em_crop = ec

        sampled_rgb = _sample_cube_dominant_rgb(el, src_textures, tex_uv_res, tex_id_map)
        explicit_mat = el.get("_v12_material") or mat_ov.get(el_name.lower()) or mat_ov.get(uid.lower())
        if explicit_mat:
            mat_type = str(explicit_mat).upper()
        else:
            mat_type = classify_cube_material(
                el_name,
                grp_name,
                sampled_rgb,
                model_name=str(bbmodel.get("name") or ""),
            )

        base_rgb = pal_ov.get(mat_type) or sampled_rgb or _DEFAULT_MATERIAL_RGB.get(mat_type, (128, 134, 148))
        base_rgb = enforce_min_dark_ink(base_rgb)

        cube_meta.append(
            {
                "idx": idx,
                "el": el,
                "uuid": uid,
                "name": el_name,
                "group": grp_name,
                "dx": dx,
                "dy": dy,
                "dz": dz,
                "is_alpha": is_alpha,
                "alpha_crop": alpha_crop,
                "alpha_em_crop": alpha_em_crop,
                "alpha_face": alpha_face,
                "material": mat_type,
                "base_rgb": base_rgb,
            }
        )
        if not is_alpha:
            solid_indices.append(len(cube_meta) - 1)
            solid_specs_for_palette.append((mat_type, base_rgb))

    assigned_ramps, palette_registry = _curate_model_ramps(
        solid_specs_for_palette,
        max_palette_colors=max_palette_colors,
        vibrant_mode=vibrant_mode,
    )
    for local_i, meta_i in enumerate(solid_indices):
        cube_meta[meta_i]["ramp"] = assigned_ramps[local_i]

    # Try packing cleanly onto 128x128 first, then 256x256, staying within 1.0-1.5 px/unit.
    td_clamped = max(1.0, min(1.5, float(target_td)))
    candidate_configs: List[Tuple[int, int, float]] = [
        (128, 128, td_clamped),
        (128, 128, max(1.0, td_clamped * 0.88)),
        (256, 256, td_clamped),
        (256, 256, 1.35),
        (256, 256, 1.25),
        (256, 256, 1.15),
        (256, 256, 1.05),
        (256, 256, 1.0),
        (256, 256, 0.90),
        (256, 256, 0.80),
    ]

    chosen_size = (256, 256)
    chosen_td = td_clamped
    chosen_items: List[_PackItem] = []
    chosen_dims: List[Tuple[int, int, int, int, int]] = []

    def _compute_pack_items(td_val: float, max_alpha_dim: int) -> Tuple[List[_PackItem], List[Tuple[int, int, int, int, int]]]:
        p_items: List[_PackItem] = []
        p_dims: List[Tuple[int, int, int, int, int]] = []
        for m_i, cm in enumerate(cube_meta):
            if cm["is_alpha"]:
                crop = cm["alpha_crop"]
                # Preserve alpha-cutout aspect ratio at vanilla-coherent scale
                spans = sorted([cm["dx"], cm["dy"], cm["dz"]])
                w_u, h_u = max(1.0, spans[1]), max(1.0, spans[2])
                if crop is not None:
                    ch, cw = int(crop.shape[0]), int(crop.shape[1])
                    # Keep native crop if already vanilla-sized, otherwise scale cleanly to td
                    target_w = min(max_alpha_dim, max(4, min(cw, int(round(max(w_u, h_u) * max(td_val, 1.5))))))
                    scale_f = min(1.0, float(target_w) / float(max(1, max(cw, ch))))
                    pw_a = max(2, int(round(cw * scale_f)))
                    ph_a = max(2, int(round(ch * scale_f)))
                else:
                    pw_a = max(4, min(max_alpha_dim, int(round(w_u * td_val))))
                    ph_a = max(4, min(max_alpha_dim, int(round(h_u * td_val))))
                p_items.append(_PackItem(key=f"a_{m_i:04d}", w=pw_a, h=ph_a))
                p_dims.append((pw_a, ph_a, 0, pw_a, ph_a))
            else:
                px = max(1, int(round(cm["dx"] * td_val))) if cm["dx"] > 0.05 else 1
                py = max(1, int(round(cm["dy"] * td_val))) if cm["dy"] > 0.05 else 1
                pz = max(1, int(round(cm["dz"] * td_val))) if cm["dz"] > 0.05 else 1
                w_net = 2 * pz + 2 * px
                h_net = pz + py
                p_items.append(_PackItem(key=f"s_{m_i:04d}", w=w_net, h=h_net))
                p_dims.append((px, py, pz, w_net, h_net))
        return p_items, p_dims

    packed_ok = False
    for aw, ah, td_try in candidate_configs:
        max_a = 48 if aw == 128 else 64
        items_try, dims_try = _compute_pack_items(td_try, max_a)
        if _skyline_pack(items_try, aw, ah, pad=0):
            chosen_size = (aw, ah)
            chosen_td = td_try
            chosen_items = items_try
            chosen_dims = dims_try
            packed_ok = True
            break

    if not packed_ok:
        # Last-resort compact packing inside 256x256
        items_try, dims_try = _compute_pack_items(0.65, 32)
        _skyline_pack(items_try, 256, 256, pad=0)
        chosen_size = (256, 256)
        chosen_td = 0.65
        chosen_items = items_try
        chosen_dims = dims_try

    atlas_w, atlas_h = chosen_size
    diffuse = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
    emissive = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
    step_map = np.full((atlas_h, atlas_w), -1, dtype=np.int16)
    cube_id_map = np.full((atlas_h, atlas_w), -1, dtype=np.int32)

    entries: List[CubeAtlasEntry] = []
    preserved_alpha_count = 0

    for m_i, cm in enumerate(cube_meta):
        el = cm["el"]
        it = chosen_items[m_i]
        px, py, pz, w_net, h_net = chosen_dims[m_i]
        u0, v0 = it.u, it.v

        if cm["is_alpha"]:
            preserved_alpha_count += 1
            crop = cm["alpha_crop"]
            if crop is not None:
                if crop.shape[1] != w_net or crop.shape[0] != h_net:
                    patch = np.array(
                        Image.fromarray(crop, mode="RGBA").resize((w_net, h_net), Image.NEAREST),
                        dtype=np.uint8,
                        copy=True,
                    )
                else:
                    patch = crop.copy()
                # Preserve exact transparency; enforce MIN_DARK_INK only on opaque pixels
                op_m = patch[:, :, 3] >= 128
                if np.any(op_m):
                    patch[op_m, 0] = np.maximum(patch[op_m, 0], MIN_DARK_INK[0])
                    patch[op_m, 1] = np.maximum(patch[op_m, 1], MIN_DARK_INK[1])
                    patch[op_m, 2] = np.maximum(patch[op_m, 2], MIN_DARK_INK[2])
                patch[~op_m] = 0
            else:
                # Fresh alpha-cutout feathered/blade silhouette with clean transparency
                patch = _paint_fallback_alpha_plane(
                    w_net,
                    h_net,
                    cm["base_rgb"],
                    cm["name"],
                    vibrant_mode=vibrant_mode,
                )

            diffuse[v0 : v0 + h_net, u0 : u0 + w_net, :] = patch
            cube_id_map[v0 : v0 + h_net, u0 : u0 + w_net] = cm["idx"]

            em_crop = cm["alpha_em_crop"]
            if em_crop is not None:
                if em_crop.shape[1] != w_net or em_crop.shape[0] != h_net:
                    em_p = np.asarray(
                        Image.fromarray(em_crop, mode="RGBA").resize((w_net, h_net), Image.NEAREST),
                        dtype=np.uint8,
                    )
                else:
                    em_p = em_crop
                emissive[v0 : v0 + h_net, u0 : u0 + w_net, :] = em_p

            # Determine active flat face pair
            dx, dy, dz = cm["dx"], cm["dy"], cm["dz"]
            if dz <= dx and dz <= dy:
                active_faces = ("north", "south")
            elif dx <= dy and dx <= dz:
                active_faces = ("east", "west")
            else:
                active_faces = ("up", "down")

            new_faces: Dict[str, Dict[str, Any]] = {}
            face_rects: Dict[str, Tuple[int, int, int, int]] = {}
            for fn in FACE_ORDER:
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
                CubeAtlasEntry(
                    cube_index=cm["idx"],
                    cube_uuid=cm["uuid"],
                    cube_name=cm["name"],
                    group_name=cm["group"],
                    material_type=cm["material"],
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

        # Solid cube: paint contiguous box-net with material shader
        ramp = cm["ramp"]
        acc_ramp = _accent_ramp_for_material(cm["material"], vibrant_mode=vibrant_mode)
        low_name = f"{cm['name']} {cm['group']}".lower()
        em_rune = any(tok in low_name for tok in _EMISSIVE_CUBE_TOKENS)

        patch_rgba, patch_steps, patch_em = _paint_box_net_material(
            px,
            py,
            pz,
            cm["material"],
            ramp,
            acc_ramp,
            seed_str=f"{cm['uuid']}:{cm['name']}",
            emissive_rune=em_rune,
            vibrant_mode=vibrant_mode,
        )
        diffuse[v0 : v0 + h_net, u0 : u0 + w_net, :] = patch_rgba
        step_map[v0 : v0 + h_net, u0 : u0 + w_net] = patch_steps
        cube_id_map[v0 : v0 + h_net, u0 : u0 + w_net] = cm["idx"]
        if patch_em is not None:
            em_mask = patch_em[:, :, 3] > 0
            emissive[v0 : v0 + h_net, u0 : u0 + w_net][em_mask] = patch_em[em_mask]
        elif em_rune and any(tok in low_name for tok in ("crystal", "gem", "core", "orb", "flame", "ember", "portal", "lantern", "glow")):
            # Glowing solid crystal/core accent on bright pixels (ramp step >= 4)
            bright_m = patch_steps >= 4
            if np.any(bright_m):
                em_sub = emissive[v0 : v0 + h_net, u0 : u0 + w_net]
                em_sub[bright_m, :3] = patch_rgba[bright_m, :3]
                em_sub[bright_m, 3] = 220

        # Assign exact contiguous box-net face UVs
        east_uv = [u0, v0 + pz, u0 + pz, v0 + pz + py]
        north_uv = [u0 + pz, v0 + pz, u0 + pz + px, v0 + pz + py]
        west_uv = [u0 + pz + px, v0 + pz, u0 + 2 * pz + px, v0 + pz + py]
        south_uv = [u0 + 2 * pz + px, v0 + pz, u0 + 2 * pz + 2 * px, v0 + pz + py]
        # Flipped up/down UVs match Blockbench box-UV seam alignment across north/up edge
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
            CubeAtlasEntry(
                cube_index=cm["idx"],
                cube_uuid=cm["uuid"],
                cube_name=cm["name"],
                group_name=cm["group"],
                material_type=cm["material"],
                is_alpha_cutout=False,
                u=u0,
                v=v0,
                w_net=w_net,
                h_net=h_net,
                px=px,
                py=py,
                pz=pz,
                ramp=ramp,
                face_rects=face_rects,
            )
        )

    bbmodel["resolution"] = {"width": atlas_w, "height": atlas_h}

    return PackedAtlasResult(
        diffuse_rgba=diffuse,
        emissive_rgba=emissive,
        step_map=step_map,
        cube_id_map=cube_id_map,
        atlas_size=(atlas_w, atlas_h),
        used_td=chosen_td,
        entries=entries,
        palette_ramps=palette_registry,
        preserved_alpha_count=preserved_alpha_count,
    )


def _paint_fallback_alpha_plane(
    w: int,
    h: int,
    base_rgb: Tuple[int, int, int],
    name: str,
    vibrant_mode: bool = True,
) -> np.ndarray:
    """Paint a crisp alpha-cutout silhouette for an untextured thin_plane."""
    pw, ph = max(2, int(w)), max(2, int(h))
    low = name.lower()
    mat_kind = (
        MATERIAL_FEATHER_PLUMAGE
        if any(tok in low for tok in ("wing", "feather", "pinion", "plume"))
        else MATERIAL_DRAPED_CLOTH
    )
    ramp = build_oklab_material_ramp(base_rgb, mat_kind, steps=7, vibrant_mode=vibrant_mode)
    rgba = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    if any(tok in low for tok in ("wing", "feather", "pinion", "plume")):
        # Sweeping wing/feather contour with scalloped trailing edge
        top_edge = 0.08 + 0.25 * (u ** 1.6)
        bot_edge = 0.90 - 0.14 * np.abs(np.sin(u * math.pi * 4.0)) - 0.18 * (u ** 1.8)
        keep = (v >= top_edge) & (v <= bot_edge) & (u >= 0.04) & (u <= 0.96)
    elif any(tok in low for tok in ("banner", "cape", "ribbon", "pennant")):
        # Swallowtail banner cutout
        notch = 0.18 * (1.0 - np.abs(2.0 * u - 1.0))
        keep = (u >= 0.08) & (u <= 0.92) & (v >= 0.04) & (v <= 0.96 - notch)
    else:
        # Tapered blade/leaf/flame silhouette
        half_w = 0.44 * np.sin(v * math.pi)
        keep = np.abs(u - 0.5) <= half_w

    bot_idx = 2 if vibrant_mode else 1
    for py_i in range(ph):
        for px_i in range(pw):
            if not keep[py_i, px_i]:
                continue
            if py_i == 0 or not keep[max(0, py_i - 1), px_i]:
                col = ramp[5]
            elif py_i == ph - 1 or not keep[min(ph - 1, py_i + 1), px_i]:
                col = ramp[bot_idx]
            else:
                col = ramp[4 if v[py_i, px_i] < 0.45 else 3]
            rgba[py_i, px_i] = (col[0], col[1], col[2], 255)
    return rgba


# ---------------------------------------------------------------------------
# 6. 3D Proximity Contact Ambient Occlusion
# ---------------------------------------------------------------------------


def _face_world_grid(
    f_name: str,
    el: Mapping[str, Any],
    R_tot: np.ndarray,
    t_tot: np.ndarray,
    pw: int,
    ph: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute world-space 3D sample points (ph, pw, 3) and outward unit normal for a face."""
    f_raw = el.get("from") or [0.0, 0.0, 0.0]
    t_raw = el.get("to") or [0.0, 0.0, 0.0]
    inf = float(el.get("inflate") or 0.0)
    x0 = min(float(f_raw[0]), float(t_raw[0])) - inf
    x1 = max(float(f_raw[0]), float(t_raw[0])) + inf
    y0 = min(float(f_raw[1]), float(t_raw[1])) - inf
    y1 = max(float(f_raw[1]), float(t_raw[1])) + inf
    z0 = min(float(f_raw[2]), float(t_raw[2])) - inf
    z1 = max(float(f_raw[2]), float(t_raw[2])) + inf

    # Match _face_corners_ccw in omni_bb_renderer.py: [TL, BL, BR, TR]
    if f_name == "north":
        tl, bl, br, tr = (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (x0, y1, z0)
        n_loc = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    elif f_name == "south":
        tl, bl, br, tr = (x0, y1, z1), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1)
        n_loc = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    elif f_name == "east":
        tl, bl, br, tr = (x1, y1, z1), (x1, y0, z1), (x1, y0, z0), (x1, y1, z0)
        n_loc = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    elif f_name == "west":
        tl, bl, br, tr = (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)
        n_loc = np.array([-1.0, 0.0, 0.0], dtype=np.float64)
    elif f_name == "up":
        # Box-net up face has inverted u and v relative to TL->BR
        tl, bl, br, tr = (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (x0, y1, z1)
        n_loc = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    else:
        tl, bl, br, tr = (x1, y0, z1), (x1, y0, z0), (x0, y0, z0), (x0, y0, z1)
        n_loc = np.array([0.0, -1.0, 0.0], dtype=np.float64)

    u = (np.arange(pw, dtype=np.float64) + 0.5) / float(max(1, pw))
    v = (np.arange(ph, dtype=np.float64) + 0.5) / float(max(1, ph))
    ug, vg = np.meshgrid(u, v)

    p_tl = np.array(tl, dtype=np.float64)
    p_bl = np.array(bl, dtype=np.float64)
    p_br = np.array(br, dtype=np.float64)
    p_tr = np.array(tr, dtype=np.float64)

    top = p_tl[None, None, :] * (1.0 - ug[:, :, None]) + p_tr[None, None, :] * ug[:, :, None]
    bot = p_bl[None, None, :] * (1.0 - ug[:, :, None]) + p_br[None, None, :] * ug[:, :, None]
    pts_loc = top * (1.0 - vg[:, :, None]) + bot * vg[:, :, None]

    pts_w = np.einsum("ij,hwj->hwi", R_tot, pts_loc) + t_tot[None, None, :]
    n_w = R_tot @ n_loc
    n_len = float(np.linalg.norm(n_w))
    if n_len > 1e-9:
        n_w = n_w / n_len
    return pts_w, n_w


def bake_crevice_and_contact_ao(
    bbmodel: Mapping[str, Any],
    packed: PackedAtlasResult,
    *,
    ao_radius: float = 1.25,
    overhang_reach: float = 1.65,
    vibrant_mode: bool = True,
) -> Dict[str, Any]:
    """Bake 3D proximity contact ambient occlusion into the packed diffuse atlas.

    Computes 3D AABB proximity between every solid cube and neighboring/overlying
    cubes, then darkens and shifts 1-2px contact shadow bands along each cube's
    curated Oklab ramp. In vibrant_mode, caps occlusion to a subtle ~6% crevice
    tint (max 1 gentle ramp step, never pushing pixels into dark step 0).
    """
    elements = bbmodel.get("elements") or []
    bone_xforms = _compute_element_world_transforms(bbmodel)
    id_xf = (np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64))

    solid_entries = [e for e in packed.entries if not e.is_alpha_cutout and e.ramp]
    if len(solid_entries) < 2:
        return {"pixels_occluded": 0, "mean_ao_dl": 0.0, "occluded_pairs": 0}

    # Precompute world AABB and transform for every solid cube
    aabbs_min: List[np.ndarray] = []
    aabbs_max: List[np.ndarray] = []
    xforms: List[Tuple[np.ndarray, np.ndarray]] = []
    centers: List[np.ndarray] = []
    volumes: List[float] = []

    for ent in solid_entries:
        el = elements[ent.cube_index]
        bxf = bone_xforms.get(ent.cube_uuid, id_xf)
        mn, mx, R_tot, t_tot = _cube_world_aabb(el, bxf)
        aabbs_min.append(mn)
        aabbs_max.append(mx)
        xforms.append((R_tot, t_tot))
        centers.append(0.5 * (mn + mx))
        ext = np.maximum(0.05, mx - mn)
        volumes.append(float(ext[0] * ext[1] * ext[2]))

    diffuse = packed.diffuse_rgba
    emissive = packed.emissive_rgba
    step_map = packed.step_map

    pixels_occluded = 0
    total_dl_drop = 0.0
    occluded_pairs_set: Set[Tuple[int, int]] = set()
    margin = max(ao_radius, overhang_reach) + 0.5

    for i, ent in enumerate(solid_entries):
        mn_i = aabbs_min[i]
        mx_i = aabbs_max[i]
        R_i, t_i = xforms[i]
        el_i = elements[ent.cube_index]
        ramp_i = ent.ramp
        ramp_L = [rgb_to_oklab(c)[0] for c in ramp_i]

        # Broad-phase neighbor candidates
        neighbors: List[int] = []
        for j in range(len(solid_entries)):
            if j == i:
                continue
            if (
                aabbs_max[j][0] + margin < mn_i[0]
                or aabbs_min[j][0] - margin > mx_i[0]
                or aabbs_max[j][1] + margin < mn_i[1]
                or aabbs_min[j][1] - margin > mx_i[1]
                or aabbs_max[j][2] + margin < mn_i[2]
                or aabbs_min[j][2] - margin > mx_i[2]
            ):
                continue
            # Skip tiny interior cubes fully enclosed inside cube i
            if (
                aabbs_min[j][0] >= mn_i[0] + 0.05
                and aabbs_max[j][0] <= mx_i[0] - 0.05
                and aabbs_min[j][1] >= mn_i[1] + 0.05
                and aabbs_max[j][1] <= mx_i[1] - 0.05
                and aabbs_min[j][2] >= mn_i[2] + 0.05
                and aabbs_max[j][2] <= mx_i[2] - 0.05
            ):
                continue
            neighbors.append(j)

        if not neighbors:
            continue

        for fn, (u0, v0, u1, v1) in ent.face_rects.items():
            pw = u1 - u0
            ph = v1 - v0
            if pw <= 0 or ph <= 0:
                continue

            pts_w, n_w = _face_world_grid(fn, el_i, R_i, t_i, pw, ph)
            # Probe slightly outside the surface along the outward normal
            p_probe = pts_w + 0.35 * n_w[None, None, :]
            # Overhead probe for gravity overhang (pauldrons over arms, belt over robe, head over neck)
            p_over = pts_w + np.array([0.0, 0.70, 0.0], dtype=np.float64)[None, None, :] + 0.20 * n_w[None, None, :]

            ao_grid = np.zeros((ph, pw), dtype=np.float64)
            best_j_mask = np.full((ph, pw), -1, dtype=np.int32)

            for j in neighbors:
                mn_j = aabbs_min[j]
                mx_j = aabbs_max[j]

                # Check if neighbor j is a concentric wrapping shell enclosing cube i
                ov_min = np.maximum(mn_i, mn_j)
                ov_max = np.minimum(mx_i, mx_j)
                ov_ext = np.maximum(0.0, ov_max - ov_min)
                ov_vol = float(ov_ext[0] * ov_ext[1] * ov_ext[2])
                is_wrapping_shell = (ov_vol > 0.35 * min(volumes[i], volumes[j]))

                # Distance from outward probe to neighbor AABB
                clamped = np.clip(p_probe, mn_j[None, None, :], mx_j[None, None, :])
                diff = p_probe - clamped
                dist = np.linalg.norm(diff, axis=-1)

                # Directional filter: neighbor must sit in front of or immediately bordering the face
                rel = clamped - pts_w
                dot_n = rel[:, :, 0] * n_w[0] + rel[:, :, 1] * n_w[1] + rel[:, :, 2] * n_w[2]
                in_front_or_touch = dot_n >= -0.25

                if is_wrapping_shell:
                    # For wrapping armor shells (e.g. cuirass/belt over torso), only cast a crisp
                    # 1-2px shadow band immediately OUTSIDE the shell edge, not across covered interior.
                    prox_ao = np.where(
                        in_front_or_touch & (dist > 0.02) & (dist < ao_radius),
                        0.90 * (1.0 - (dist / ao_radius)),
                        0.0,
                    )
                else:
                    prox_ao = np.where(
                        in_front_or_touch & (dist < ao_radius),
                        1.0 - (dist / ao_radius),
                        0.0,
                    )

                # Overhang occlusion: neighbor cube hangs directly above this exposed pixel
                clamped_ov = np.clip(p_over, mn_j[None, None, :], mx_j[None, None, :])
                dist_ov = np.linalg.norm(p_over - clamped_ov, axis=-1)
                above_flag = (mn_j[1] >= pts_w[:, :, 1] - 0.35) & (mx_j[1] > pts_w[:, :, 1] + 0.25) & (n_w[1] < 0.65)
                over_ao = np.where(
                    above_flag & (dist_ov < overhang_reach * 0.70),
                    0.85 * (1.0 - dist_ov / (overhang_reach * 0.70)),
                    0.0,
                )

                combined = np.maximum(prox_ao, over_ao)
                improved = combined > ao_grid
                ao_grid = np.where(improved, combined, ao_grid)
                best_j_mask = np.where(improved, j, best_j_mask)

            # Quantize AO into ramp step darkening (subtle max 1 gentle step in vibrant mode)
            sub_steps = step_map[v0:v1, u0:u1]
            sub_rgba = diffuse[v0:v1, u0:u1]
            sub_em = emissive[v0:v1, u0:u1]
            ao_thresh = 0.36 if vibrant_mode else 0.34
            min_step_floor = 1 if vibrant_mode else 0

            for py_i in range(ph):
                for px_i in range(pw):
                    ao_v = float(ao_grid[py_i, px_i])
                    if ao_v < ao_thresh:
                        continue
                    if sub_rgba[py_i, px_i, 3] < 128 or sub_em[py_i, px_i, 3] > 0:
                        continue
                    drop_steps = 1 if vibrant_mode else (2 if ao_v >= 0.66 else 1)
                    cur_s = int(sub_steps[py_i, px_i])
                    if cur_s == -2:
                        # Protected expressive eye/catchlight pixel
                        continue
                    if cur_s >= 0:
                        new_s = max(min_step_floor, cur_s - drop_steps)
                        if new_s < cur_s:
                            dl_step = max(0.0, ramp_L[cur_s] - ramp_L[new_s])
                            new_col = ramp_i[new_s]
                            sub_rgba[py_i, px_i, :3] = new_col
                            sub_steps[py_i, px_i] = new_s
                            pixels_occluded += 1
                            total_dl_drop += dl_step
                            nj = int(best_j_mask[py_i, px_i])
                            if nj >= 0:
                                occluded_pairs_set.add((min(i, nj), max(i, nj)))
                    else:
                        # Accent pixel: step gently onto a slightly darker ramp tone without adding stray colors
                        orig_rgb = tuple(int(v) for v in sub_rgba[py_i, px_i, :3])
                        oL = rgb_to_oklab(orig_rgb)[0]
                        if vibrant_mode:
                            # Pick highest ramp step >= 1 that is 0.02..0.09 darker than accent
                            target_s = -1
                            for cand_s in range(len(ramp_i) - 1, 0, -1):
                                diff_l = oL - ramp_L[cand_s]
                                if 0.02 <= diff_l <= 0.09:
                                    target_s = cand_s
                                    break
                            if target_s < 0:
                                continue
                        else:
                            target_s = 0 if drop_steps >= 2 else 1
                        new_col = ramp_i[target_s]
                        nL = ramp_L[target_s]
                        if nL < oL - 0.02:
                            sub_rgba[py_i, px_i, :3] = new_col
                            sub_steps[py_i, px_i] = target_s
                            pixels_occluded += 1
                            total_dl_drop += max(0.0, oL - nL)
                            nj = int(best_j_mask[py_i, px_i])
                            if nj >= 0:
                                occluded_pairs_set.add((min(i, nj), max(i, nj)))

    mean_dl = total_dl_drop / float(pixels_occluded) if pixels_occluded > 0 else 0.0
    return {
        "pixels_occluded": pixels_occluded,
        "mean_ao_dl": round(mean_dl, 4),
        "occluded_pairs": len(occluded_pairs_set),
    }


# ---------------------------------------------------------------------------
# 7. 3D Layered Relief Sculptor Helpers
# ---------------------------------------------------------------------------


def _find_bone_node_containing(
    outliner: List[Any],
    target_uuid: str,
) -> Optional[Dict[str, Any]]:
    for node in outliner:
        if isinstance(node, dict):
            children = node.get("children") or []
            if target_uuid in children:
                return node
            found = _find_bone_node_containing(children, target_uuid)
            if found is not None:
                return found
    return None


def _find_bone_node_by_name_or_uuid(
    outliner: List[Any],
    key: str,
) -> Optional[Dict[str, Any]]:
    low = key.strip().lower()
    for node in outliner:
        if isinstance(node, dict):
            if str(node.get("uuid") or "") == key or str(node.get("name") or "").strip().lower() == low:
                return node
            found = _find_bone_node_by_name_or_uuid(node.get("children") or [], key)
            if found is not None:
                return found
    return None


def _find_element_by_name_or_uuid(
    bbmodel: Mapping[str, Any],
    key: str,
) -> Optional[Dict[str, Any]]:
    low = key.strip().lower()
    for el in bbmodel.get("elements") or []:
        if not isinstance(el, dict):
            continue
        if str(el.get("uuid") or "") == key or str(el.get("name") or "").strip().lower() == low:
            return el
    return None


def add_layered_armor_shell(
    bbmodel: Dict[str, Any],
    target_cube_uuid_or_name: str,
    shell_name: str,
    *,
    inflate: float = 0.42,
    y_range: Tuple[float, float] = (0.0, 1.0),
    x_range: Tuple[float, float] = (0.0, 1.0),
    z_range: Tuple[float, float] = (0.0, 1.0),
    material_hint: Optional[str] = None,
    rotation: Optional[Sequence[float]] = None,
    color_rgb: Optional[Tuple[int, int, int]] = None,
) -> Dict[str, Any]:
    """Generate a non-Z-fighting outer armor/cuff/greave/pauldron/belt/collar/fur-ruff shell.

    Wraps the target cube with `inflate` in [0.30, 0.65] (clamped) and offsets sibling
    shells on the same target to prevent coplanar face overlap.
    """
    target = _find_element_by_name_or_uuid(bbmodel, target_cube_uuid_or_name)
    if target is None:
        raise ValueError(f"Target cube not found: {target_cube_uuid_or_name!r}")

    f_raw = target.get("from") or [0.0, 0.0, 0.0]
    t_raw = target.get("to") or [0.0, 0.0, 0.0]
    tx0, tx1 = min(float(f_raw[0]), float(t_raw[0])), max(float(f_raw[0]), float(t_raw[0]))
    ty0, ty1 = min(float(f_raw[1]), float(t_raw[1])), max(float(f_raw[1]), float(t_raw[1]))
    tz0, tz1 = min(float(f_raw[2]), float(t_raw[2])), max(float(f_raw[2]), float(t_raw[2]))

    dx, dy, dz = max(0.2, tx1 - tx0), max(0.2, ty1 - ty0), max(0.2, tz1 - tz0)
    xr0, xr1 = max(0.0, min(1.0, float(x_range[0]))), max(0.0, min(1.0, float(x_range[1])))
    yr0, yr1 = max(0.0, min(1.0, float(y_range[0]))), max(0.0, min(1.0, float(y_range[1])))
    zr0, zr1 = max(0.0, min(1.0, float(z_range[0]))), max(0.0, min(1.0, float(z_range[1])))
    if xr1 <= xr0:
        xr0, xr1 = 0.0, 1.0
    if yr1 <= yr0:
        yr0, yr1 = 0.0, 1.0
    if zr1 <= zr0:
        zr0, zr1 = 0.0, 1.0

    # Target inflate strictly in [0.30, 0.65] relative to target cube's base inflate
    base_inf = float(target.get("inflate") or 0.0)
    req_inf = max(0.30, min(0.65, float(inflate)))
    final_inf = round(base_inf + req_inf, 4)

    sx0, sx1 = tx0 + dx * xr0, tx0 + dx * xr1
    sy0, sy1 = ty0 + dy * yr0, ty0 + dy * yr1
    sz0, sz1 = tz0 + dz * zr0, tz0 + dz * zr1

    # Check existing elements for coplanar inflated shell collisions and nudge inflate cleanly
    elements = bbmodel.setdefault("elements", [])
    existing_infs = [
        float(e.get("inflate") or 0.0)
        for e in elements
        if isinstance(e, Mapping) and str(e.get("name") or "").startswith(f"{target.get('name', '')}_")
    ]
    while any(abs(final_inf - ei) < 0.04 for ei in existing_infs):
        final_inf = round(min(base_inf + 0.65, final_inf + 0.08), 4)
        if final_inf >= base_inf + 0.65 - 1e-4:
            sy0 += 0.06
            sy1 -= 0.06
            break

    rot_out = (
        [round(float(rotation[0]), 4), round(float(rotation[1]), 4), round(float(rotation[2]), 4)]
        if rotation is not None
        else list(target.get("rotation") or [0.0, 0.0, 0.0])
    )
    orig_out = list(
        target.get("origin")
        or [round(0.5 * (sx0 + sx1), 4), round(0.5 * (sy0 + sy1), 4), round(0.5 * (sz0 + sz1), 4)]
    )

    uid = _det_uuid(f"{bbmodel.get('name', 'model')}:shell:{shell_name}:{len(elements)}")
    shell_cube: Dict[str, Any] = {
        "name": str(shell_name),
        "box_uv": False,
        "rescale": False,
        "locked": False,
        "from": [round(sx0, 4), round(sy0, 4), round(sz0, 4)],
        "to": [round(sx1, 4), round(sy1, 4), round(sz1, 4)],
        "inflate": final_inf,
        "origin": orig_out,
        "rotation": rot_out,
        "color": 0,
        "uuid": uid,
        "type": "cube",
        "faces": {fn: {"uv": [0, 0, 2, 2], "texture": 0} for fn in FACE_ORDER},
    }
    if material_hint:
        shell_cube["_v12_material"] = str(material_hint).upper()
    if color_rgb is not None:
        shell_cube["_v12_color_rgb"] = list(enforce_min_dark_ink(color_rgb))

    elements.append(shell_cube)

    # Attach to the exact same outliner bone as the target cube
    outliner = bbmodel.setdefault("outliner", [])
    parent_bone = _find_bone_node_containing(outliner, str(target.get("uuid") or ""))
    if parent_bone is not None:
        parent_bone.setdefault("children", []).append(uid)
    else:
        outliner.append(uid)

    return shell_cube


def add_angled_plate(
    bbmodel: Dict[str, Any],
    bone_name_or_uuid: str,
    plate_name: str,
    from_xyz: Sequence[float],
    to_xyz: Sequence[float],
    rotation: Sequence[float],
    *,
    origin: Optional[Sequence[float]] = None,
    inflate: float = 0.0,
    material_hint: Optional[str] = None,
    color_rgb: Optional[Tuple[int, int, int]] = None,
) -> Dict[str, Any]:
    """Add an angled 3D relief plate, horn, tasset, shoulder fin, or wing spar to a bone."""
    fx = [
        min(float(from_xyz[0]), float(to_xyz[0])),
        min(float(from_xyz[1]), float(to_xyz[1])),
        min(float(from_xyz[2]), float(to_xyz[2])),
    ]
    tx = [
        max(float(from_xyz[0]), float(to_xyz[0])),
        max(float(from_xyz[1]), float(to_xyz[1])),
        max(float(from_xyz[2]), float(to_xyz[2])),
    ]
    orig = (
        [round(float(origin[0]), 4), round(float(origin[1]), 4), round(float(origin[2]), 4)]
        if origin is not None
        else [round(0.5 * (fx[i] + tx[i]), 4) for i in range(3)]
    )
    rot = [round(float(rotation[0]), 4), round(float(rotation[1]), 4), round(float(rotation[2]), 4)]

    elements = bbmodel.setdefault("elements", [])
    uid = _det_uuid(f"{bbmodel.get('name', 'model')}:plate:{plate_name}:{len(elements)}")
    plate: Dict[str, Any] = {
        "name": str(plate_name),
        "box_uv": False,
        "rescale": False,
        "locked": False,
        "from": [round(v, 4) for v in fx],
        "to": [round(v, 4) for v in tx],
        "inflate": round(float(inflate), 4),
        "origin": orig,
        "rotation": rot,
        "color": 0,
        "uuid": uid,
        "type": "cube",
        "faces": {fn: {"uv": [0, 0, 2, 2], "texture": 0} for fn in FACE_ORDER},
    }
    if material_hint:
        plate["_v12_material"] = str(material_hint).upper()
    if color_rgb is not None:
        plate["_v12_color_rgb"] = list(enforce_min_dark_ink(color_rgb))

    elements.append(plate)

    outliner = bbmodel.setdefault("outliner", [])
    bone = _find_bone_node_by_name_or_uuid(outliner, bone_name_or_uuid)
    if bone is not None:
        bone.setdefault("children", []).append(uid)
    elif outliner and isinstance(outliner[0], dict):
        outliner[0].setdefault("children", []).append(uid)
    else:
        outliner.append(uid)

    return plate


# ---------------------------------------------------------------------------
# 8. Expressive Head Sculptor & Pixel-Art Eye Painter
# ---------------------------------------------------------------------------


def _detect_head_cube(bbmodel: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Find the primary head/skull/face solid cube in a .bbmodel."""
    group_map = _build_element_group_map(bbmodel)
    best_el: Optional[Dict[str, Any]] = None
    best_score = -1.0

    for el in bbmodel.get("elements") or []:
        if not isinstance(el, dict) or el.get("visibility", True) is False:
            continue
        uid = str(el.get("uuid") or "")
        el_name = str(el.get("name") or "").lower()
        grp_name = group_map.get(uid, "").lower()
        if _is_skipped_name(el_name) or _is_skipped_name(grp_name):
            continue
        if any(tok in el_name for tok in _HEAD_EXCLUDE_TOKENS):
            continue
        if not (any(tok in el_name for tok in _HEAD_INCLUDE_TOKENS) or any(tok in grp_name for tok in _HEAD_INCLUDE_TOKENS)):
            continue
        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_raw[0]) - float(f_raw[0]))
        dy = abs(float(t_raw[1]) - float(f_raw[1]))
        dz = abs(float(t_raw[2]) - float(f_raw[2]))
        if min(dx, dy, dz) < 1.5:
            continue
        vol = dx * dy * dz
        name_bonus = 500.0 if any(tok in el_name for tok in _HEAD_INCLUDE_TOKENS) else 0.0
        score = vol + name_bonus
        if score > best_score:
            best_score = score
            best_el = el

    return best_el


def _infer_archetype(bbmodel: Mapping[str, Any]) -> str:
    name_blob = str(bbmodel.get("name") or "").lower()
    for el in bbmodel.get("elements") or []:
        if isinstance(el, Mapping):
            name_blob += " " + str(el.get("name") or "").lower()
    if any(t in name_blob for t in ("dragon", "wyvern", "drake", "wyrm", "hydra")):
        return "dragon"
    if any(t in name_blob for t in ("golem", "titan", "colossus", "sentinel", "automaton", "construct")):
        return "golem"
    if any(t in name_blob for t in ("wraith", "lich", "phantom", "specter", "reaper", "shadow", "void", "demon")):
        return "wraith"
    if any(t in name_blob for t in ("wolf", "fox", "kitsune", "bear", "lion", "tiger", "beast", "hound", "boar", "griffin", "cat", "owl")):
        return "beast"
    if any(t in name_blob for t in ("knight", "paladin", "warlord", "samurai", "gladiator", "guard", "crusader", "king")):
        return "knight"
    return "humanoid"


def paint_expressive_face_patch(
    face_rgba: np.ndarray,
    *,
    archetype: str = "humanoid",
    eye_rgb: Tuple[int, int, int] = (75, 185, 255),
    emissive_eyes: Optional[bool] = None,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint unmistakable handcrafted pixel-art eyes, brows, and facial accents onto a face patch.

    Works cleanly at vanilla-coherent resolutions (6x6 up to 32x32):
    - Multi-pixel sclera, iris, dark pupil, 1px dark upper brow/lash, crisp white catchlight.
    - Generates _e.png emissive glow pixels for beasts, dragons, golems, and wraiths.
    """
    out = face_rgba.copy()
    ph, pw = int(out.shape[0]), int(out.shape[1])
    if pw < 5 or ph < 5:
        return out, None

    arch = str(archetype or "humanoid").strip().lower()
    is_glow = (
        bool(emissive_eyes)
        if emissive_eyes is not None
        else arch in ("beast", "dragon", "golem", "wraith", "spirit")
    )
    em_out = np.zeros((ph, pw, 4), dtype=np.uint8) if is_glow else None

    # Curated eye colors (never pure #000000)
    eL, eC, eh = rgb_to_oklch(eye_rgb)
    iris_mid = oklch_to_rgb(max(0.56, min(0.76, eL)), max(0.13, min(0.20, eC)), eh)
    iris_hi = oklch_to_rgb(min(0.92, eL + 0.18), max(0.08, eC * 0.85), (eh + 10.0) % 360.0)
    pupil_col = enforce_min_dark_ink(oklch_to_rgb(0.21, 0.04, 268.0))
    brow_col = enforce_min_dark_ink(oklch_to_rgb(0.25, 0.045, 265.0))
    sclera_col = (242, 240, 236)
    catchlight_col = (255, 253, 246)

    # Eye vertical band: sits at 42%-62% down from top so 3D brow/bangs above never occlude it
    eye_y0 = max(2, int(round(ph * 0.44)))
    eye_h = 2 if ph < 11 else (3 if ph < 18 else 4)
    if eye_y0 + eye_h >= ph:
        eye_y0 = max(1, ph - eye_h - 1)
    eye_w = 2 if pw < 9 else (3 if pw < 15 else 4)

    # Symmetric left & right eye boxes
    gap = 1 if pw < 9 else max(2, int(round(pw * 0.22)))
    if pw - (2 * eye_w + gap) < 2:
        gap = max(1, pw - 2 * eye_w - 2)
    margin = max(1, (pw - (2 * eye_w + gap)) // 2)
    left_x0 = margin
    right_x0 = pw - margin - eye_w

    def _put(y: int, x: int, col: Tuple[int, int, int], glow: bool = False) -> None:
        if 0 <= y < ph and 0 <= x < pw:
            out[y, x, :3] = col
            out[y, x, 3] = 255
            if glow and em_out is not None:
                em_out[y, x, :3] = col
                em_out[y, x, 3] = 240

    # Paint both eyes + dark upper brow/lash
    for side, x0 in ((-1, left_x0), (1, right_x0)):
        # 1px dark upper brow/lash directly above each eye (angled inward for beasts/warriors)
        brow_y = max(0, eye_y0 - 1)
        for dx_i in range(eye_w):
            px_i = x0 + dx_i
            is_inner = (dx_i == eye_w - 1) if side < 0 else (dx_i == 0)
            by = brow_y
            if arch in ("dragon", "beast", "knight", "wraith") and is_inner and eye_h >= 3:
                by = min(eye_y0, brow_y + 1)
            _put(by, px_i, brow_col, glow=False)

        # Eye interior: sclera + iris + dark pupil + white catchlight
        for dy_i in range(eye_h):
            py_i = eye_y0 + dy_i
            for dx_i in range(eye_w):
                px_i = x0 + dx_i
                is_outer = (dx_i == 0) if side < 0 else (dx_i == eye_w - 1)
                is_inner = (dx_i == eye_w - 1) if side < 0 else (dx_i == 0)

                if arch in ("golem", "wraith"):
                    # Intense glowing visor/socket eyes with bright core & dark socket rim
                    if dy_i == 0 and is_outer:
                        col, gl = catchlight_col, True
                    elif is_inner and dy_i == eye_h - 1:
                        col, gl = iris_hi, True
                    else:
                        col, gl = iris_mid, True
                    _put(py_i, px_i, col, glow=gl)
                elif eye_w == 2:
                    # Compact 2x2 Minecraft-style expressive eye: sclera outer, iris/pupil inner
                    if is_outer:
                        _put(py_i, px_i, catchlight_col if dy_i == 0 else sclera_col, glow=False)
                    else:
                        _put(py_i, px_i, pupil_col if dy_i == 0 else iris_mid, glow=is_glow)
                else:
                    # 3px+ wide eye: outer sclera, center pupil+iris, lower luminous iris, crisp catchlight
                    if is_outer and arch not in ("dragon",):
                        _put(py_i, px_i, sclera_col, glow=False)
                    elif dy_i == 0 and ((side < 0 and dx_i == 1) or (side > 0 and dx_i == eye_w - 2)):
                        _put(py_i, px_i, catchlight_col, glow=is_glow)
                    elif dy_i == eye_h - 1:
                        _put(py_i, px_i, iris_hi if not is_outer else sclera_col, glow=is_glow)
                    elif (side < 0 and dx_i == eye_w - 1) or (side > 0 and dx_i == 0):
                        _put(py_i, px_i, pupil_col if arch != "dragon" else iris_hi, glow=(arch == "dragon" and is_glow))
                    else:
                        _put(py_i, px_i, pupil_col if (arch == "dragon" and dy_i == 1) else iris_mid, glow=is_glow)

        # Ensure unmistakable white catchlight pixel on every eye
        cl_x = x0 + (1 if eye_w >= 3 else 0) if side < 0 else (x0 + eye_w - (2 if eye_w >= 3 else 1))
        _put(eye_y0, cl_x, catchlight_col, glow=is_glow)

    # Subtle nose/mouth/snout contour below eyes (never harsh black)
    mouth_y = min(ph - 1, eye_y0 + eye_h + max(1, ph // 8))
    mid_x = pw // 2
    if mouth_y < ph and mouth_y > eye_y0 + eye_h:
        sample_skin = tuple(int(v) for v in out[min(ph - 1, eye_y0 + eye_h), mid_x, :3])
        sL, sC, sh = rgb_to_oklch(sample_skin)
        contour_col = oklch_to_rgb(max(0.24, sL - 0.14), max(0.03, sC), sh)
        if arch in ("dragon", "beast"):
            # Dual nostrils
            _put(mouth_y - 1, max(1, mid_x - 1), brow_col, glow=False)
            _put(mouth_y - 1, min(pw - 2, mid_x + (0 if pw % 2 == 0 else 1)), brow_col, glow=False)
        else:
            # Subtle noble mouth / jaw line
            for mx in range(max(1, mid_x - 1), min(pw - 1, mid_x + 1)):
                _put(mouth_y, mx, contour_col, glow=False)

    return out, em_out


def sculpt_expressive_head_v12(
    bbmodel: Dict[str, Any],
    head_cube_uuid_or_name: Optional[str] = None,
    *,
    archetype: Optional[str] = None,
    eye_rgb: Optional[Tuple[int, int, int]] = None,
    emissive_eyes: Optional[bool] = None,
    add_3d_features: bool = True,
    packed: Optional[PackedAtlasResult] = None,
) -> Dict[str, Any]:
    """Sculpt 3D framing head features (brow ridge, snout/jaw, horns, or bangs) and paint expressive eyes.

    All 3D features are placed strictly above or flanking the eye band so they frame
    and never cover the eyes.
    """
    head_el = (
        _find_element_by_name_or_uuid(bbmodel, head_cube_uuid_or_name)
        if head_cube_uuid_or_name
        else _detect_head_cube(bbmodel)
    )
    if head_el is None:
        return {"head_found": False, "added_features": [], "eyes_painted": False}

    arch = str(archetype or _infer_archetype(bbmodel)).strip().lower()
    default_eye_by_arch: Dict[str, Tuple[int, int, int]] = {
        "dragon": (255, 168, 38),
        "beast": (245, 192, 46),
        "golem": (76, 224, 248),
        "wraith": (182, 92, 255),
        "spirit": (96, 232, 212),
        "knight": (86, 178, 242),
        "humanoid": (76, 168, 236),
    }
    chosen_eye_rgb = enforce_min_dark_ink(eye_rgb or default_eye_by_arch.get(arch, (76, 168, 236)))

    f_raw = head_el.get("from") or [0.0, 0.0, 0.0]
    t_raw = head_el.get("to") or [0.0, 0.0, 0.0]
    hx0, hx1 = min(float(f_raw[0]), float(t_raw[0])), max(float(f_raw[0]), float(t_raw[0]))
    hy0, hy1 = min(float(f_raw[1]), float(t_raw[1])), max(float(f_raw[1]), float(t_raw[1]))
    hz0, hz1 = min(float(f_raw[2]), float(t_raw[2])), max(float(f_raw[2]), float(t_raw[2]))
    dx, dy, dz = max(1.0, hx1 - hx0), max(1.0, hy1 - hy0), max(1.0, hz1 - hz0)
    cx = 0.5 * (hx0 + hx1)

    head_uid = str(head_el.get("uuid") or "")
    outliner = bbmodel.setdefault("outliner", [])
    parent_bone = _find_bone_node_containing(outliner, head_uid)
    bone_key = str(parent_bone.get("uuid") or parent_bone.get("name") or "root") if parent_bone else "root"

    existing_names = {str(e.get("name") or "").lower() for e in (bbmodel.get("elements") or []) if isinstance(e, Mapping)}
    added_features: List[str] = []

    if add_3d_features:
        # 1. Sculpted 3D brow ridge strictly above eye band (y >= hy0 + 0.68 * dy)
        brow_name = f"{head_el.get('name', 'head')}_brow_ridge"
        if brow_name.lower() not in existing_names and not any("brow" in n for n in existing_names):
            brow_mat = (
                MATERIAL_CHITIN_SCALES
                if arch in ("dragon",)
                else (MATERIAL_WEATHERED_STONE if arch == "golem" else (MATERIAL_FORGED_METAL if arch == "knight" else MATERIAL_LAYERED_FUR))
            )
            add_angled_plate(
                bbmodel,
                bone_key,
                brow_name,
                from_xyz=[hx0 - 0.25, hy0 + dy * 0.72, hz0 - 0.55],
                to_xyz=[hx1 + 0.25, hy0 + dy * 0.88, hz0 + 0.15],
                rotation=[-12.0, 0.0, 0.0],
                origin=[cx, hy0 + dy * 0.80, hz0],
                material_hint=brow_mat,
            )
            added_features.append(brow_name)

        # 2. Archetype-specific framing geometry (horns / snout / framing hair crown)
        if arch in ("dragon", "beast"):
            snout_name = f"{head_el.get('name', 'head')}_snout_jaw"
            if snout_name.lower() not in existing_names and not any("snout" in n or "muzzle" in n for n in existing_names):
                snout_mat = MATERIAL_CHITIN_SCALES if arch == "dragon" else MATERIAL_LAYERED_FUR
                # Snout sits strictly BELOW eye band (y <= hy0 + 0.36 * dy) so eyes stay 100% clear
                add_angled_plate(
                    bbmodel,
                    bone_key,
                    snout_name,
                    from_xyz=[cx - dx * 0.32, hy0 + dy * 0.04, hz0 - dz * 0.42],
                    to_xyz=[cx + dx * 0.32, hy0 + dy * 0.34, hz0 + 0.10],
                    rotation=[6.0, 0.0, 0.0],
                    origin=[cx, hy0 + dy * 0.20, hz0],
                    material_hint=snout_mat,
                )
                added_features.append(snout_name)

        if arch in ("dragon", "wraith", "knight"):
            for side_tag, sign in (("l", -1.0), ("r", 1.0)):
                horn_name = f"{head_el.get('name', 'head')}_horn_{side_tag}"
                if horn_name.lower() not in existing_names and not any(f"horn_{side_tag}" in n for n in existing_names):
                    hx_base = cx + sign * (dx * 0.38)
                    horn_mat = MATERIAL_GILDED_PLATE if arch == "knight" else MATERIAL_CHITIN_SCALES
                    add_angled_plate(
                        bbmodel,
                        bone_key,
                        horn_name,
                        from_xyz=[hx_base - 0.65, hy1 - 0.4, hz0 + dz * 0.28],
                        to_xyz=[hx_base + 0.65, hy1 + dy * 0.46, hz0 + dz * 0.56],
                        rotation=[-24.0, 0.0, sign * 22.0],
                        origin=[hx_base, hy1, hz0 + dz * 0.42],
                        material_hint=horn_mat,
                    )
                    added_features.append(horn_name)

        if arch in ("humanoid", "knight"):
            # Framing side locks / helm cheek guards strictly outside eye X span
            for side_tag, sign in (("l", -1.0), ("r", 1.0)):
                guard_name = f"{head_el.get('name', 'head')}_frame_{side_tag}"
                if guard_name.lower() not in existing_names:
                    gx0 = (hx0 - 0.55) if sign < 0 else (hx1 - 0.25)
                    gx1 = (hx0 + 0.25) if sign < 0 else (hx1 + 0.55)
                    add_angled_plate(
                        bbmodel,
                        bone_key,
                        guard_name,
                        from_xyz=[gx0, hy0 + dy * 0.18, hz0 - 0.25],
                        to_xyz=[gx1, hy1 + 0.25, hz0 + dz * 0.48],
                        rotation=[0.0, sign * 8.0, sign * 6.0],
                        origin=[0.5 * (gx0 + gx1), hy1, hz0 + dz * 0.2],
                        material_hint=MATERIAL_GILDED_PLATE if arch == "knight" else MATERIAL_LAYERED_FUR,
                    )
                    added_features.append(guard_name)

    # Record eye painting spec on head element for deferred painting
    head_el["_v12_eye_spec"] = {
        "archetype": arch,
        "eye_rgb": list(chosen_eye_rgb),
        "emissive_eyes": emissive_eyes,
    }

    eyes_painted = False
    if packed is not None:
        for ent in packed.entries:
            if ent.cube_uuid == head_uid and "north" in ent.face_rects:
                u0, v0, u1, v1 = ent.face_rects["north"]
                patch = packed.diffuse_rgba[v0:v1, u0:u1, :]
                painted, em_patch = paint_expressive_face_patch(
                    patch,
                    archetype=arch,
                    eye_rgb=chosen_eye_rgb,
                    emissive_eyes=emissive_eyes,
                )
                packed.diffuse_rgba[v0:v1, u0:u1, :] = painted
                # Protect modified eye pixels (-2) so contact AO keeps sclera/catchlights sharp
                changed_m = np.any(painted[:, :, :3] != patch[:, :, :3], axis=-1)
                packed.step_map[v0:v1, u0:u1][changed_m] = -2
                if em_patch is not None:
                    em_m = em_patch[:, :, 3] > 0
                    packed.emissive_rgba[v0:v1, u0:u1][em_m] = em_patch[em_m]
                eyes_painted = True
                break

    return {
        "head_found": True,
        "head_uuid": head_uid,
        "archetype": arch,
        "added_features": added_features,
        "eyes_painted": eyes_painted,
    }


# ---------------------------------------------------------------------------
# 9. Automatic Layered Relief Enhancement & Quantitative Atlas Metrics
# ---------------------------------------------------------------------------


def _auto_enhance_3d_relief(bbmodel: Dict[str, Any]) -> Dict[str, int]:
    """Ensure model has genuine 3D silhouette depth (20-35% inflate shells + 15-35% angled plates)."""
    elements = bbmodel.get("elements") or []
    group_map = _build_element_group_map(bbmodel)

    solid_cubes: List[Dict[str, Any]] = []
    inflate_count = 0
    angled_count = 0
    for el in elements:
        if not isinstance(el, dict) or el.get("visibility", True) is False:
            continue
        uid = str(el.get("uuid") or "")
        el_name = str(el.get("name") or "")
        grp_name = group_map.get(uid, "")
        if _is_skipped_name(el_name) or _is_skipped_name(grp_name):
            continue
        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_raw[0]) - float(f_raw[0]))
        dy = abs(float(t_raw[1]) - float(f_raw[1]))
        dz = abs(float(t_raw[2]) - float(f_raw[2]))
        if min(dx, dy, dz) <= 0.12:
            continue
        solid_cubes.append(el)
        if abs(float(el.get("inflate") or 0.0)) >= 0.15:
            inflate_count += 1
        rot = el.get("rotation") or [0.0, 0.0, 0.0]
        if any(abs(float(r)) >= 2.0 for r in rot):
            angled_count += 1

    n_solid = len(solid_cubes)
    if n_solid == 0:
        return {"shells_added": 0, "plates_added": 0}

    head_el = _detect_head_cube(bbmodel)
    head_uid = str(head_el.get("uuid") or "") if head_el else ""

    shells_added = 0
    plates_added = 0

    # Target 24-30% inflate shells in final cube count (accounting for added shells + plates)
    # Solve (inflate_count + add) / (n_solid + add + est_plates) >= 0.25 => target ~ 0.36 * n_solid
    target_inflate = max(1, int(math.ceil(n_solid * 0.36)))
    if inflate_count < target_inflate:
        # Prefer wrapping torso, limbs, arms, legs, pillars (skip head, tiny accents, & already inflated)
        candidates = [
            el
            for el in solid_cubes
            if str(el.get("uuid") or "") != head_uid
            and abs(float(el.get("inflate") or 0.0)) < 0.15
            and not any(tok in str(el.get("name") or "").lower() for tok in ("brow", "horn", "frame_", "snout"))
        ]
        # Prioritize larger structural cubes
        def _vol(e: Mapping[str, Any]) -> float:
            fr = e.get("from") or [0, 0, 0]
            tr = e.get("to") or [0, 0, 0]
            return abs(float(tr[0]) - float(fr[0])) * abs(float(tr[1]) - float(fr[1])) * abs(float(tr[2]) - float(fr[2]))

        candidates.sort(key=_vol, reverse=True)
        for el in candidates:
            if inflate_count + shells_added >= target_inflate:
                break
            en = str(el.get("name") or "part")
            low = f"{en} {group_map.get(str(el.get('uuid') or ''), '')}".lower()
            if any(k in low for k in ("torso", "chest", "body")):
                add_layered_armor_shell(
                    bbmodel,
                    str(el.get("uuid")),
                    f"{en}_cuirass_shell",
                    inflate=0.45,
                    y_range=(0.35, 0.96),
                    material_hint=MATERIAL_FORGED_METAL,
                )
            elif any(k in low for k in ("arm", "shoulder")):
                add_layered_armor_shell(
                    bbmodel,
                    str(el.get("uuid")),
                    f"{en}_pauldron_shell",
                    inflate=0.48,
                    y_range=(0.55, 1.0),
                    material_hint=MATERIAL_GILDED_PLATE,
                )
            elif any(k in low for k in ("leg", "shin", "thigh")):
                add_layered_armor_shell(
                    bbmodel,
                    str(el.get("uuid")),
                    f"{en}_greave_shell",
                    inflate=0.40,
                    y_range=(0.08, 0.62),
                    material_hint=MATERIAL_FORGED_METAL,
                )
            else:
                add_layered_armor_shell(
                    bbmodel,
                    str(el.get("uuid")),
                    f"{en}_relief_band",
                    inflate=0.38,
                    y_range=(0.15, 0.55),
                    material_hint=MATERIAL_LEATHER_STRAP,
                )
            shells_added += 1

    # Target ~18% angled relief plates when flat
    total_now = n_solid + shells_added
    target_angled = max(1, int(math.ceil(total_now * 0.18)))
    if angled_count < target_angled:
        outliner = bbmodel.get("outliner") or []
        candidates = [
            el for el in solid_cubes if str(el.get("uuid") or "") != head_uid
        ]
        for idx_c, el in enumerate(candidates):
            if angled_count + plates_added >= target_angled:
                break
            f_raw = el.get("from") or [0.0, 0.0, 0.0]
            t_raw = el.get("to") or [0.0, 0.0, 0.0]
            x0, x1 = min(float(f_raw[0]), float(t_raw[0])), max(float(f_raw[0]), float(t_raw[0]))
            y0, y1 = min(float(f_raw[1]), float(t_raw[1])), max(float(f_raw[1]), float(t_raw[1]))
            z0, z1 = min(float(f_raw[2]), float(t_raw[2])), max(float(f_raw[2]), float(t_raw[2]))
            dx, dy, dz = max(1.0, x1 - x0), max(1.0, y1 - y0), max(1.0, z1 - z0)
            sign = -1.0 if (idx_c % 2 == 0) else 1.0
            en = str(el.get("name") or f"part_{idx_c}")
            parent_b = _find_bone_node_containing(outliner, str(el.get("uuid") or ""))
            b_key = str(parent_b.get("uuid") or parent_b.get("name") or "root") if parent_b else "root"

            px_center = x0 - 0.4 if sign < 0 else x1 + 0.4
            add_angled_plate(
                bbmodel,
                b_key,
                f"{en}_tasset_plate_{idx_c}",
                from_xyz=[px_center - 0.55, y0 + dy * 0.15, z0 + dz * 0.15],
                to_xyz=[px_center + 0.55, y0 + dy * 0.68, z1 - dz * 0.15],
                rotation=[0.0, sign * 10.0, sign * 16.0],
                origin=[px_center, y0 + dy * 0.65, 0.5 * (z0 + z1)],
                material_hint=MATERIAL_GILDED_PLATE if (idx_c % 2 == 0) else MATERIAL_FORGED_METAL,
            )
            plates_added += 1

    return {"shells_added": shells_added, "plates_added": plates_added}


DEFAULT_PRUNE_KEEP_KEYWORDS: Tuple[str, ...] = (
    "eye",
    "pupil",
    "brow",
    "horn",
    "jaw",
    "fang",
    "crown",
    "pauldron",
    "belt",
    "sash",
    "cape",
    "wing",
    "tail",
    "weapon",
    "blade",
    "gem",
    "lantern",
    "saddle",
    "ear",
)

_MICRO_CLUTTER_TOKENS: Tuple[str, ...] = (
    "rivet",
    "stud",
    "bolt",
    "nail",
    "scrap",
    "micro",
    "chip",
    "speck",
    "pin",
    "tiny",
    "dust",
    "shard",
    "buckle_pin",
)

_RELIEF_DETAIL_TOKENS: Tuple[str, ...] = (
    "relief_band",
    "tasset_plate",
    "trim",
    "strip",
    "overlay",
    "shell",
    "plate_",
    "accent",
    "guard_",
    "band_",
    "armor_scrap",
    "scrap_armor",
)

_PRIMARY_STRUCTURAL_TOKENS: Tuple[str, ...] = (
    "head",
    "face",
    "skull",
    "snout",
    "muzzle",
    "beak",
    "mouth",
    "nose",
    "torso",
    "chest",
    "body",
    "pelvis",
    "waist",
    "neck",
    "arm",
    "leg",
    "thigh",
    "shin",
    "foot",
    "feet",
    "hand",
    "forearm",
    "shoulder",
    "base",
    "pillar",
    "handle",
    "shaft",
    "staff",
    "hilt",
)

_FOCAL_ARMOR_CLOTH_TOKENS: Tuple[str, ...] = (
    "cuirass",
    "breastplate",
    "greave",
    "robe",
    "cloak",
    "mantle",
    "collar",
    "ruff",
    "tabard",
    "skirt",
    "tunic",
    "bracer",
    "gauntlet",
    "shield",
    "helm",
    "helmet",
    "visor",
    "armor",
    "armour",
    "cloth",
    "drape",
    "tasset",
    "fur",
    "mane",
)


def _remove_uuids_from_outliner(nodes: List[Any], removed_uuids: Set[str]) -> None:
    """Recursively remove pruned element UUID strings from outliner while preserving all bones."""
    kept: List[Any] = []
    for node in nodes:
        if isinstance(node, str):
            if node not in removed_uuids:
                kept.append(node)
        elif isinstance(node, dict):
            children = node.get("children")
            if isinstance(children, list):
                _remove_uuids_from_outliner(children, removed_uuids)
            kept.append(node)
        else:
            kept.append(node)
    nodes[:] = kept


def prune_excess_clutter_cubes(
    bb: Dict[str, Any],
    max_relief_ratio: float = 0.36,
    keep_keywords: Sequence[str] = DEFAULT_PRUNE_KEEP_KEYWORDS,
    *,
    max_solid_cubes: int = 100,
) -> Dict[str, Any]:
    """Prune redundant tiny inflate, micro-rivet, and scrap-armor cubes when a model
    exceeds `max_relief_ratio` or `max_solid_cubes`, preserving all primary bones,
    eyes, faces, wings, weapons, keep_keywords, and 4-8 key medium armor/cloth
    focal pieces for a clean Big-Medium-Small silhouette hierarchy.
    """
    elements = bb.get("elements")
    if not isinstance(elements, list) or not elements:
        return {
            "triggered": False,
            "pruned_count": 0,
            "pruned_uuids": [],
            "pruned_names": [],
            "solid_before": 0,
            "solid_after": 0,
            "relief_ratio_before": 0.0,
            "relief_ratio_after": 0.0,
        }

    group_map = _build_element_group_map(bb)
    keep_kw_low = tuple(str(k).strip().lower() for k in keep_keywords if str(k).strip())
    head_el = _detect_head_cube(bb)
    head_uid = str(head_el.get("uuid") or "") if head_el is not None else ""

    solid_records: List[Dict[str, Any]] = []
    largest_by_group: Dict[str, Tuple[float, str]] = {}

    for idx, el in enumerate(elements):
        if not isinstance(el, dict) or el.get("visibility", True) is False:
            continue
        el_type = str(el.get("type") or "cube").lower()
        if el_type not in ("cube", ""):
            continue
        uid = str(el.get("uuid") or f"cube_{idx}")
        el_name = str(el.get("name") or f"cube_{idx}")
        grp_name = group_map.get(uid, "root")
        if _is_skipped_name(el_name) or _is_skipped_name(grp_name):
            continue

        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_raw[0]) - float(f_raw[0]))
        dy = abs(float(t_raw[1]) - float(f_raw[1]))
        dz = abs(float(t_raw[2]) - float(f_raw[2]))
        if min(dx, dy, dz) <= 0.12:
            continue

        vol = dx * dy * dz
        min_dim = min(dx, dy, dz)
        inflate_v = abs(float(el.get("inflate") or 0.0))
        is_inflated = inflate_v >= 0.15
        low_name = el_name.lower()
        low_grp = grp_name.lower()

        is_micro = (
            any(tok in low_name for tok in _MICRO_CLUTTER_TOKENS)
            or vol < 4.0
            or min_dim < 0.8
        )
        is_detail_named = any(tok in low_name for tok in _RELIEF_DETAIL_TOKENS)
        is_keep_kw = any(kw in low_name for kw in keep_kw_low)
        is_keep_group = (
            any(kw in low_grp for kw in ("wing", "weapon", "blade", "tail", "eye", "lantern", "saddle", "crown", "horn", "ear"))
            and not any(tok in low_name for tok in _MICRO_CLUTTER_TOKENS)
        )
        is_relief = is_inflated or (
            (is_micro or is_detail_named) and not is_keep_kw
        )

        rec = {
            "idx": idx,
            "uid": uid,
            "name": el_name,
            "low_name": low_name,
            "group": grp_name,
            "low_grp": low_grp,
            "vol": vol,
            "min_dim": min_dim,
            "inflate": inflate_v,
            "is_inflated": is_inflated,
            "is_micro": is_micro,
            "is_detail_named": is_detail_named,
            "is_keep_kw": is_keep_kw,
            "is_keep_group": is_keep_group,
            "is_relief": is_relief,
        }
        solid_records.append(rec)

        # Track largest non-micro structural cube per bone so every primary bone stays intact
        if not is_inflated and not any(tok in low_name for tok in _MICRO_CLUTTER_TOKENS):
            prev = largest_by_group.get(grp_name)
            if prev is None or vol > prev[0]:
                largest_by_group[grp_name] = (vol, uid)

    n_solid_before = len(solid_records)
    n_relief_before = sum(1 for r in solid_records if r["is_relief"])
    relief_before = n_relief_before / float(max(1, n_solid_before))
    max_ratio = max(0.05, min(0.95, float(max_relief_ratio)))
    max_cubes = max(12, int(max_solid_cubes))

    if relief_before <= max_ratio and n_solid_before <= max_cubes:
        return {
            "triggered": False,
            "pruned_count": 0,
            "pruned_uuids": [],
            "pruned_names": [],
            "solid_before": n_solid_before,
            "solid_after": n_solid_before,
            "relief_ratio_before": round(relief_before, 4),
            "relief_ratio_after": round(relief_before, 4),
        }

    # Build protected set: primary bones, eyes/faces, keep_keywords, structural cores, and 4-8 focal pieces
    protected_uids: Set[str] = set()
    if head_uid:
        protected_uids.add(head_uid)
    for _g, (_v, primary_uid) in largest_by_group.items():
        protected_uids.add(primary_uid)

    for r in solid_records:
        ln = r["low_name"]
        if r["is_keep_kw"] or r["is_keep_group"]:
            protected_uids.add(r["uid"])
            continue
        if any(tok in ln for tok in ("head", "face", "skull", "snout", "muzzle", "beak", "mouth", "nose")):
            protected_uids.add(r["uid"])
            continue
        if (
            not r["is_inflated"]
            and not r["is_micro"]
            and not r["is_detail_named"]
            and any(tok in ln for tok in _PRIMARY_STRUCTURAL_TOKENS)
        ):
            protected_uids.add(r["uid"])

    # Preserve 4-8 key medium armor/cloth focal pieces for Big-Medium-Small hierarchy
    focal_candidates = [
        r
        for r in solid_records
        if r["uid"] not in protected_uids
        and not any(tok in r["low_name"] for tok in _MICRO_CLUTTER_TOKENS)
        and r["vol"] >= 6.0
        and r["min_dim"] >= 0.8
        and (
            any(tok in r["low_name"] for tok in _FOCAL_ARMOR_CLOTH_TOKENS)
            or any(tok in r["low_grp"] for tok in _FOCAL_ARMOR_CLOTH_TOKENS)
        )
    ]
    focal_candidates.sort(key=lambda r: (-r["vol"], r["name"]))
    non_relief_prot = sum(1 for r in solid_records if r["uid"] in protected_uids and not r["is_relief"])
    relief_prot = sum(1 for r in solid_records if r["uid"] in protected_uids and r["is_relief"])
    desired_focal = max(4, min(8, max(4, non_relief_prot // 3)))
    max_relief_budget = int(math.floor((max_ratio * max(1, non_relief_prot)) / max(1e-6, 1.0 - max_ratio)))
    budget_focal = max(4, max_relief_budget - relief_prot)
    focal_keep_target = min(desired_focal, budget_focal)
    for r in focal_candidates[:focal_keep_target]:
        protected_uids.add(r["uid"])

    # Rank remaining prunable cubes from highest clutter to lowest clutter
    prunable: List[Tuple[int, float, str, Dict[str, Any]]] = []
    for r in solid_records:
        if r["uid"] in protected_uids:
            continue
        if r["is_micro"] or any(tok in r["low_name"] for tok in _MICRO_CLUTTER_TOKENS):
            tier = 0
        elif r["is_inflated"]:
            tier = 1
        elif r["is_detail_named"]:
            tier = 2
        else:
            tier = 3
        prunable.append((tier, r["vol"], r["name"], r))

    prunable.sort(key=lambda item: (item[0], item[1], item[2]))

    removed_uuids: List[str] = []
    removed_names: List[str] = []
    removed_set: Set[str] = set()
    cur_solid = n_solid_before
    cur_relief = n_relief_before

    for tier, _vol, _name, r in prunable:
        cur_ratio = cur_relief / float(max(1, cur_solid))
        if cur_ratio <= max_ratio and cur_solid <= max_cubes:
            break
        # If only relief_ratio is over budget (not total cube count), skip non-relief cubes
        if cur_solid <= max_cubes and not r["is_relief"]:
            continue
        removed_uuids.append(r["uid"])
        removed_names.append(r["name"])
        removed_set.add(r["uid"])
        cur_solid -= 1
        if r["is_relief"]:
            cur_relief -= 1

    if removed_set:
        bb["elements"] = [
            el
            for el in elements
            if not (isinstance(el, Mapping) and str(el.get("uuid") or "") in removed_set)
        ]
        outliner = bb.get("outliner")
        if isinstance(outliner, list):
            _remove_uuids_from_outliner(outliner, removed_set)

    relief_after = cur_relief / float(max(1, cur_solid))
    return {
        "triggered": True,
        "pruned_count": len(removed_uuids),
        "pruned_uuids": removed_uuids,
        "pruned_names": removed_names,
        "solid_before": n_solid_before,
        "solid_after": cur_solid,
        "relief_ratio_before": round(relief_before, 4),
        "relief_ratio_after": round(relief_after, 4),
    }


def compute_v12_atlas_metrics(
    bbmodel: Mapping[str, Any],
    packed: PackedAtlasResult,
    ao_stats: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Measure palette count, bevel contrast dL, texel density spread, and 3D relief ratios."""
    diffuse = packed.diffuse_rgba
    op_mask = diffuse[:, :, 3] >= 128
    if np.any(op_mask):
        op_rgb = diffuse[op_mask][:, :3]
        uniq = np.unique(op_rgb.reshape(-1, 3), axis=0)
        palette_count = int(uniq.shape[0])
        pure_black = int(np.sum((op_rgb[:, 0] == 0) & (op_rgb[:, 1] == 0) & (op_rgb[:, 2] == 0)))
    else:
        palette_count = 0
        pure_black = 0

    elements = bbmodel.get("elements") or []
    td_samples: List[float] = []
    bevel_dls: List[float] = []
    mat_counts: Dict[str, int] = {}

    L_atlas = srgb_u8_to_oklab_L_np(diffuse[:, :, :3])

    for ent in packed.entries:
        mat_counts[ent.material_type] = mat_counts.get(ent.material_type, 0) + 1
        if ent.is_alpha_cutout:
            continue
        el = elements[ent.cube_index]
        f_raw = el.get("from") or [0.0, 0.0, 0.0]
        t_raw = el.get("to") or [0.0, 0.0, 0.0]
        dx = abs(float(t_raw[0]) - float(f_raw[0]))
        dy = abs(float(t_raw[1]) - float(f_raw[1]))
        dz = abs(float(t_raw[2]) - float(f_raw[2]))

        if dx >= 1.0:
            td_samples.append(float(ent.px) / dx)
        if dy >= 1.0:
            td_samples.append(float(ent.py) / dy)
        if dz >= 1.0:
            td_samples.append(float(ent.pz) / dz)

        # Measure top-bevel vs bottom-bevel perceptual L contrast across side faces
        for fn in ("north", "south", "east", "west"):
            if fn not in ent.face_rects:
                continue
            u0, v0, u1, v1 = ent.face_rects[fn]
            if v1 - v0 >= 3 and u1 - u0 >= 2:
                top_L = float(np.mean(L_atlas[v0, u0:u1]))
                bot_L = float(np.mean(L_atlas[v1 - 1, u0:u1]))
                bevel_dls.append(abs(top_L - bot_L))

    td_median = float(np.median(td_samples)) if td_samples else packed.used_td
    td_spread = (
        float(np.max(td_samples)) / max(1e-6, float(np.min(td_samples)))
        if len(td_samples) >= 2
        else 1.0
    )
    mean_bevel_dl = float(np.mean(bevel_dls)) if bevel_dls else 0.0

    # Geometry relief ratios across solid cubes
    solid_n = 0
    inf_n = 0
    ang_n = 0
    for el in elements:
        if not isinstance(el, Mapping) or el.get("visibility", True) is False:
            continue
        fr = el.get("from") or [0, 0, 0]
        tr = el.get("to") or [0, 0, 0]
        if min(abs(float(tr[0]) - float(fr[0])), abs(float(tr[1]) - float(fr[1])), abs(float(tr[2]) - float(fr[2]))) <= 0.12:
            continue
        solid_n += 1
        if abs(float(el.get("inflate") or 0.0)) >= 0.15:
            inf_n += 1
        rot = el.get("rotation") or [0, 0, 0]
        if any(abs(float(r)) >= 2.0 for r in rot):
            ang_n += 1

    return {
        "palette_color_count": palette_count,
        "pure_black_pixels": pure_black,
        "atlas_size": list(packed.atlas_size),
        "texel_density_median": round(td_median, 4),
        "texel_density_spread": round(td_spread, 4),
        "mean_bevel_dl": round(mean_bevel_dl, 4),
        "ao_pixels_darkened": int((ao_stats or {}).get("pixels_occluded", 0)),
        "ao_mean_dl_drop": float((ao_stats or {}).get("mean_ao_dl", 0.0)),
        "inflate_ratio": round(inf_n / float(max(1, solid_n)), 4),
        "angled_ratio": round(ang_n / float(max(1, solid_n)), 4),
        "preserved_alpha_planes": packed.preserved_alpha_count,
        "material_counts": mat_counts,
    }


# ---------------------------------------------------------------------------
# 10. Unified Pipeline Helper
# ---------------------------------------------------------------------------


def upgrade_bbmodel_v12_sculpted(
    bbmodel: Union[Dict[str, Any], str, Path],
    out_dir: Optional[Union[str, Path]] = None,
    model_name: Optional[str] = None,
    *,
    target_td: float = 1.25,
    enhance_3d_layers: bool = True,
    enhance_head: bool = True,
    archetype: Optional[str] = None,
    eye_rgb: Optional[Tuple[int, int, int]] = None,
    emissive_eyes: Optional[bool] = None,
    bake_ao: bool = True,
    max_palette_colors: int = 64,
    palette_overrides: Optional[Mapping[str, Tuple[int, int, int]]] = None,
    material_overrides: Optional[Mapping[str, str]] = None,
    vibrant_mode: bool = True,
    prune_clutter: bool = True,
    max_relief_ratio: float = 0.36,
) -> Dict[str, Any]:
    """Upgrade a .bbmodel with 3D layered relief, expressive eyes, sculpted material atlas,
    proximity contact AO, and _e.png emissive mask.

    Writes `<name>.bbmodel`, `<name>.png`, and `<name>_e.png` when `out_dir` is given.
    """
    source_dir: Optional[Path] = None
    if isinstance(bbmodel, (str, Path)):
        src_path = Path(bbmodel)
        source_dir = src_path.parent
        data = json.loads(src_path.read_text(encoding="utf-8"))
        name_stem = model_name or str(data.get("name") or src_path.stem)
    else:
        data = copy.deepcopy(bbmodel)
        name_stem = model_name or str(data.get("name") or "sculpted_model")

    data["name"] = name_stem
    if "model_identifier" not in data:
        data["model_identifier"] = name_stem

    # 1. Add 3D framing head features (brow ridge, snout, horns, framing bangs) first
    head_pre = (
        sculpt_expressive_head_v12(
            data,
            archetype=archetype,
            eye_rgb=eye_rgb,
            emissive_eyes=emissive_eyes,
            add_3d_features=True,
            packed=None,
        )
        if enhance_head
        else {"head_found": False, "added_features": [], "eyes_painted": False}
    )

    # 2. Enhance 3D layered relief (inflate shells + angled plates) to hit 20-35% inflate & 15-35% angled
    relief_stats = _auto_enhance_3d_relief(data) if enhance_3d_layers else {"shells_added": 0, "plates_added": 0}

    # 2b. Prune excess clutter if relief exceeds max_relief_ratio or boss exceeds 100 solid cubes
    prune_stats = (
        prune_excess_clutter_cubes(data, max_relief_ratio=max_relief_ratio)
        if prune_clutter
        else {
            "triggered": False,
            "pruned_count": 0,
            "pruned_uuids": [],
            "pruned_names": [],
            "solid_before": 0,
            "solid_after": 0,
            "relief_ratio_before": 0.0,
            "relief_ratio_after": 0.0,
        }
    )

    # 3. Pack vanilla-coherent 128x128 or 256x256 box-net atlas & paint sculpted material shaders
    packed = pack_v12_material_atlas(
        data,
        target_td=target_td,
        source_dir=source_dir,
        max_palette_colors=max_palette_colors,
        palette_overrides=palette_overrides,
        material_overrides=material_overrides,
        vibrant_mode=vibrant_mode,
    )

    # 4. Paint expressive eyes onto packed head north face + _e.png emissive glow
    head_post = dict(head_pre)
    if enhance_head and head_pre.get("head_found"):
        head_post = sculpt_expressive_head_v12(
            data,
            head_cube_uuid_or_name=head_pre.get("head_uuid"),
            archetype=head_pre.get("archetype"),
            eye_rgb=eye_rgb,
            emissive_eyes=emissive_eyes,
            add_3d_features=False,
            packed=packed,
        )
        head_post["added_features"] = head_pre.get("added_features", [])

    # 5. Bake 3D proximity contact ambient occlusion
    ao_stats = (
        bake_crevice_and_contact_ao(data, packed, vibrant_mode=vibrant_mode)
        if bake_ao
        else {"pixels_occluded": 0, "mean_ao_dl": 0.0, "occluded_pairs": 0}
    )

    # Strip internal temporary metadata keys before serializing .bbmodel
    for el in data.get("elements") or []:
        if isinstance(el, dict):
            for tmp_key in ("_v12_material", "_v12_color_rgb", "_v12_eye_spec"):
                el.pop(tmp_key, None)

    # 6. Embed diffuse + emissive textures cleanly into Blockbench .bbmodel format
    atlas_w, atlas_h = packed.atlas_size
    any_emissive = bool(np.any(packed.emissive_rgba[:, :, 3] > 0))
    textures_out: List[Dict[str, Any]] = [
        {
            "path": f"{name_stem}.png",
            "name": f"{name_stem}.png",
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
            "uuid": _det_uuid(f"{name_stem}:v12:tex:0"),
            "source": _encode_png_data_uri(packed.diffuse_rgba),
        }
    ]
    if any_emissive:
        textures_out.append(
            {
                "path": f"{name_stem}_e.png",
                "name": f"{name_stem}_e.png",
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
                "uuid": _det_uuid(f"{name_stem}:v12:tex:1"),
                "source": _encode_png_data_uri(packed.emissive_rgba),
            }
        )

    data["textures"] = textures_out
    data["resolution"] = {"width": atlas_w, "height": atlas_h}
    meta = data.setdefault("meta", {})
    meta.setdefault("format_version", "4.10")
    meta.setdefault("model_format", "free")
    meta["box_uv"] = False

    written_files: Dict[str, str] = {}
    if out_dir is not None:
        dest_dir = Path(out_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        bb_path = dest_dir / f"{name_stem}.bbmodel"
        png_path = dest_dir / f"{name_stem}.png"
        em_path = dest_dir / f"{name_stem}_e.png"

        bb_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        Image.fromarray(packed.diffuse_rgba, mode="RGBA").save(png_path, format="PNG", optimize=True)
        Image.fromarray(packed.emissive_rgba, mode="RGBA").save(em_path, format="PNG", optimize=True)

        written_files = {
            "bbmodel": str(bb_path),
            "png": str(png_path),
            "emissive_png": str(em_path),
        }

    metrics = compute_v12_atlas_metrics(data, packed, ao_stats)
    metrics["relief_added"] = relief_stats
    metrics["clutter_pruned"] = prune_stats
    metrics["head_sculpt"] = head_post
    metrics["has_emissive"] = any_emissive
    metrics["vibrant_mode"] = bool(vibrant_mode)

    return {
        "bbmodel": data,
        "diffuse_rgba": packed.diffuse_rgba,
        "emissive_rgba": packed.emissive_rgba,
        "atlas_size": packed.atlas_size,
        "metrics": metrics,
        "written_files": written_files,
    }


__all__ = [
    "ALL_MATERIAL_TYPES",
    "CubeAtlasEntry",
    "DEFAULT_PRUNE_KEEP_KEYWORDS",
    "FACE_ORDER",
    "MATERIAL_CHITIN_SCALES",
    "MATERIAL_DRAPED_CLOTH",
    "MATERIAL_FEATHER_PLUMAGE",
    "MATERIAL_FORGED_METAL",
    "MATERIAL_GILDED_PLATE",
    "MATERIAL_HEARTWOOD_TIMBER",
    "MATERIAL_LAYERED_FUR",
    "MATERIAL_LEATHER_STRAP",
    "MATERIAL_SKIN_ORGANIC",
    "MATERIAL_WEATHERED_STONE",
    "MIN_DARK_INK",
    "PackedAtlasResult",
    "add_angled_plate",
    "add_layered_armor_shell",
    "bake_crevice_and_contact_ao",
    "build_oklab_material_ramp",
    "classify_cube_material",
    "compute_v12_atlas_metrics",
    "enforce_min_dark_ink",
    "oklab_distance",
    "oklab_to_rgb",
    "oklch_to_rgb",
    "oklch_to_rgb_gamut_safe",
    "pack_v12_material_atlas",
    "paint_expressive_face_patch",
    "prune_excess_clutter_cubes",
    "rgb_to_oklab",
    "rgb_to_oklch",
    "sculpt_expressive_head_v12",
    "srgb_u8_to_oklab_L_np",
    "upgrade_bbmodel_v12_sculpted",
]

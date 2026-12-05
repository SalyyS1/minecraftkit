#!/usr/bin/env python3
"""Wave v9.0 world-space smooth Oklab skin shader, macro part renderer, and clean-topology auditor.

Provides:
  1. Exact sRGB <-> Oklab / Oklch colorimetry helpers (rgb_to_oklab, oklab_to_rgb, shift_oklab).
  2. CleanSkinAssembler: standalone Blockbench 4.10 .bbmodel builder with per-role texel-density
     skyline UV packing, continuous world-space Oklab shading, 5 master facial pixel-art painters,
     and 4 continuous 0.0v alpha-cutout master wing canvas painters.
  3. render_macro_part_sheet: tight 78%-fill 6-panel close-up renderer built on omni_bb_renderer.
  4. audit_clean_topology_and_skin: quantitative anti-cube-jamming and smooth-skin forensic audit.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import io
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union
import uuid

import numpy as np
from PIL import Image, ImageDraw

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_corpus as oc


FACE_NAMES: Tuple[str, ...] = ("north", "east", "south", "west", "up", "down")

# Key light direction (+0.35, +0.75, -0.55) normalized for soft world-space Oklab lighting.
_KEY_LIGHT_RAW = np.array([0.35, 0.75, -0.55], dtype=np.float64)
_KEY_LIGHT_DIR = _KEY_LIGHT_RAW / float(np.linalg.norm(_KEY_LIGHT_RAW))

_LOCAL_FACE_NORMALS: Dict[str, np.ndarray] = {
    "north": np.array([0.0, 0.0, -1.0], dtype=np.float64),
    "south": np.array([0.0, 0.0, 1.0], dtype=np.float64),
    "east": np.array([1.0, 0.0, 0.0], dtype=np.float64),
    "west": np.array([-1.0, 0.0, 0.0], dtype=np.float64),
    "up": np.array([0.0, 1.0, 0.0], dtype=np.float64),
    "down": np.array([0.0, -1.0, 0.0], dtype=np.float64),
}

_HITBOX_TOKENS: Tuple[str, ...] = (
    "hitbox",
    "subhitbox",
    "sub_hitbox",
    "b_hitbox",
    "collision",
    "bounding_box",
    "seat",
    "camera",
    "nametag",
    "locator",
)

_VFX_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "ef_",
    "sparkle",
    "glint",
    "orb",
    "halo",
    "ofuda",
    "petal",
    "mote",
    "holo",
    "cloud",
    "dust",
    "ember",
    "aura",
    "orbit",
    "wisp",
    "particle",
    "shockwave",
    "projectile",
    "blossom",
    "flame_tip",
    "slash_arc",
)

_HEAD_INCLUDE_TOKENS: Tuple[str, ...] = ("head", "face", "skull", "cranium")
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
    "eye_l",
    "eye_r",
    "left_eye",
    "right_eye",
    "beard",
    "crest",
    "veil",
    "ribbon",
    "bow",
    "plume",
    "collar",
    "neck",
    "mane",
)

_WING_TOKENS: Tuple[str, ...] = (
    "wing",
    "feather",
    "pinion",
    "plumage",
    "membrane",
    "covert",
    "patagium",
)


# ---------------------------------------------------------------------------
# 1. Exact Oklab / Oklch Colorimetry Engine
# ---------------------------------------------------------------------------


def _srgb_channel_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb_channel(c: float) -> float:
    c = max(0.0, min(1.0, c))
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _cbrt_scalar(v: float) -> float:
    if v < 0.0:
        return -((-v) ** (1.0 / 3.0))
    return v ** (1.0 / 3.0)


def rgb_to_oklab(rgb: Sequence[float]) -> Tuple[float, float, float]:
    """Convert sRGB (0..255 ints/floats, or 0..1 unit floats) to Oklab (L, a, b)."""
    r_in, g_in, b_in = float(rgb[0]), float(rgb[1]), float(rgb[2])
    all_int = all(isinstance(v, (int, np.integer)) for v in rgb[:3])
    if all_int or max(r_in, g_in, b_in) > 1.0:
        r_s = max(0.0, min(1.0, r_in / 255.0))
        g_s = max(0.0, min(1.0, g_in / 255.0))
        b_s = max(0.0, min(1.0, b_in / 255.0))
    else:
        r_s = max(0.0, min(1.0, r_in))
        g_s = max(0.0, min(1.0, g_in))
        b_s = max(0.0, min(1.0, b_in))

    r = _srgb_channel_to_linear(r_s)
    g = _srgb_channel_to_linear(g_s)
    b = _srgb_channel_to_linear(b_s)

    l_cone = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_cone = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_cone = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_r = _cbrt_scalar(l_cone)
    m_r = _cbrt_scalar(m_cone)
    s_r = _cbrt_scalar(s_cone)

    L = 0.2104542553 * l_r + 0.7936177850 * m_r - 0.0040720468 * s_r
    a = 1.9779984951 * l_r - 2.4285922050 * m_r + 0.4505937099 * s_r
    b_ok = 0.0259040371 * l_r + 0.7827717662 * m_r - 0.8086757660 * s_r
    return (float(L), float(a), float(b_ok))


def oklab_to_rgb(L: float, a: float, b: float) -> Tuple[int, int, int]:
    """Convert Oklab (L, a, b) to clamped 8-bit sRGB (R, G, B)."""
    Lc = max(0.0, min(1.0, float(L)))
    l_r = Lc + 0.3963377774 * a + 0.2158037573 * b
    m_r = Lc - 0.1055613458 * a - 0.0638541728 * b
    s_r = Lc - 0.0894841775 * a - 1.2914855480 * b

    l_c = l_r * l_r * l_r
    m_c = m_r * m_r * m_r
    s_c = s_r * s_r * s_r

    r_lin = +4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c
    g_lin = -1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c
    b_lin = -0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c

    r_u8 = int(round(_linear_to_srgb_channel(r_lin) * 255.0))
    g_u8 = int(round(_linear_to_srgb_channel(g_lin) * 255.0))
    b_u8 = int(round(_linear_to_srgb_channel(b_lin) * 255.0))
    return (
        max(0, min(255, r_u8)),
        max(0, min(255, g_u8)),
        max(0, min(255, b_u8)),
    )


def oklch_to_rgb(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    """Convert Oklch (L, C, hue_deg) to clamped 8-bit sRGB (R, G, B)."""
    h_rad = math.radians(float(h_deg))
    c_clamped = max(0.0, float(C))
    return oklab_to_rgb(L, c_clamped * math.cos(h_rad), c_clamped * math.sin(h_rad))


def shift_oklab(
    rgb: Sequence[float],
    dL: float = 0.0,
    dC: float = 0.0,
    dh_deg: float = 0.0,
) -> Tuple[int, int, int]:
    """Shift an sRGB color in Oklch perceptual space by (dL, dC, dh_deg)."""
    L, a, b = rgb_to_oklab(rgb)
    C = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-6 else 0.0
    L_new = max(0.0, min(1.0, L + float(dL)))
    C_new = max(0.0, C + float(dC))
    h_new = (h + float(dh_deg)) % 360.0
    return oklch_to_rgb(L_new, C_new, h_new)


def _oklab_to_rgb_np(L: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Vectorized Oklab -> 8-bit sRGB array of shape (..., 3)."""
    Lc = np.clip(L, 0.0, 1.0)
    l_r = Lc + 0.3963377774 * a + 0.2158037573 * b
    m_r = Lc - 0.1055613458 * a - 0.0638541728 * b
    s_r = Lc - 0.0894841775 * a - 1.2914855480 * b

    l_c = l_r * l_r * l_r
    m_c = m_r * m_r * m_r
    s_c = s_r * s_r * s_r

    r_lin = np.clip(+4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c, 0.0, 1.0)
    g_lin = np.clip(-1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c, 0.0, 1.0)
    b_lin = np.clip(-0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c, 0.0, 1.0)

    def _enc(ch: np.ndarray) -> np.ndarray:
        return np.where(ch <= 0.0031308, 12.92 * ch, 1.055 * np.power(np.maximum(ch, 1e-12), 1.0 / 2.4) - 0.055)

    out = np.stack([_enc(r_lin), _enc(g_lin), _enc(b_lin)], axis=-1)
    return np.clip(np.rint(out * 255.0), 0.0, 255.0).astype(np.uint8)


def _oklch_to_rgb_np(L: np.ndarray, C: np.ndarray, h_deg: np.ndarray) -> np.ndarray:
    """Vectorized Oklch -> 8-bit sRGB array of shape (..., 3)."""
    h_rad = np.radians(h_deg)
    Cc = np.maximum(C, 0.0)
    return _oklab_to_rgb_np(L, Cc * np.cos(h_rad), Cc * np.sin(h_rad))


# ---------------------------------------------------------------------------
# 2. Smooth Material Presets & World-Space Continuous Oklab Shader
# ---------------------------------------------------------------------------


MATERIAL_PRESETS: Dict[str, Dict[str, Any]] = {
    "smooth_skin": {"base_rgb": oklch_to_rgb(0.83, 0.050, 48.0), "style": "smooth_skin", "subsurface": 0.010},
    "porcelain_skin": {"base_rgb": oklch_to_rgb(0.85, 0.044, 48.0), "style": "smooth_skin", "subsurface": 0.011},
    "warm_skin": {"base_rgb": oklch_to_rgb(0.77, 0.062, 50.0), "style": "smooth_skin", "subsurface": 0.012},
    "silky_hair": {"base_rgb": oklch_to_rgb(0.78, 0.110, 82.0), "style": "silky_hair", "subsurface": 0.006},
    "silky_hair_gold": {"base_rgb": oklch_to_rgb(0.81, 0.120, 84.0), "style": "silky_hair", "subsurface": 0.006},
    "silky_hair_silver": {"base_rgb": oklch_to_rgb(0.84, 0.018, 250.0), "style": "silky_hair", "subsurface": 0.004},
    "silky_hair_crimson": {"base_rgb": oklch_to_rgb(0.50, 0.155, 26.0), "style": "silky_hair", "subsurface": 0.008},
    "silky_hair_obsidian": {"base_rgb": oklch_to_rgb(0.26, 0.025, 265.0), "style": "silky_hair", "subsurface": 0.003},
    "soft_fur": {"base_rgb": oklch_to_rgb(0.92, 0.016, 72.0), "style": "soft_fur", "subsurface": 0.008},
    "soft_fur_snow": {"base_rgb": oklch_to_rgb(0.93, 0.014, 70.0), "style": "soft_fur", "subsurface": 0.008},
    "soft_fur_fox": {"base_rgb": oklch_to_rgb(0.68, 0.140, 48.0), "style": "soft_fur", "subsurface": 0.010},
    "silk_cloth": {"base_rgb": oklch_to_rgb(0.86, 0.026, 78.0), "style": "silk_cloth", "subsurface": 0.007},
    "silk_cloth_ivory": {"base_rgb": oklch_to_rgb(0.90, 0.024, 82.0), "style": "silk_cloth", "subsurface": 0.006},
    "silk_cloth_crimson": {"base_rgb": oklch_to_rgb(0.50, 0.160, 25.0), "style": "silk_cloth", "subsurface": 0.009},
    "silk_cloth_azure": {"base_rgb": oklch_to_rgb(0.52, 0.130, 248.0), "style": "silk_cloth", "subsurface": 0.006},
    "silk_cloth_royal": {"base_rgb": oklch_to_rgb(0.42, 0.125, 275.0), "style": "silk_cloth", "subsurface": 0.006},
    "brushed_metal": {"base_rgb": oklch_to_rgb(0.76, 0.015, 245.0), "style": "brushed_metal", "subsurface": 0.0},
    "brushed_metal_gold": {"base_rgb": oklch_to_rgb(0.79, 0.130, 82.0), "style": "brushed_metal", "subsurface": 0.0},
    "brushed_metal_silver": {"base_rgb": oklch_to_rgb(0.80, 0.014, 245.0), "style": "brushed_metal", "subsurface": 0.0},
    "brushed_metal_obsidian": {"base_rgb": oklch_to_rgb(0.30, 0.024, 270.0), "style": "brushed_metal", "subsurface": 0.0},
    "dragon_scales": {"base_rgb": oklch_to_rgb(0.42, 0.125, 26.0), "style": "dragon_scales", "subsurface": 0.005},
    "dragon_scales_crimson": {"base_rgb": oklch_to_rgb(0.44, 0.145, 24.0), "style": "dragon_scales", "subsurface": 0.006},
    "dragon_scales_obsidian": {"base_rgb": oklch_to_rgb(0.28, 0.028, 268.0), "style": "dragon_scales", "subsurface": 0.003},
    "dragon_scales_emerald": {"base_rgb": oklch_to_rgb(0.48, 0.125, 158.0), "style": "dragon_scales", "subsurface": 0.006},
    "leather_dark": {"base_rgb": oklch_to_rgb(0.36, 0.048, 48.0), "style": "silk_cloth", "subsurface": 0.004},
    "feather_ivory": {"base_rgb": oklch_to_rgb(0.91, 0.025, 84.0), "style": "soft_fur", "subsurface": 0.006},
}


def resolve_material_spec(material: Any) -> Dict[str, Any]:
    """Normalize a preset name, RGB tuple, or material dict into a full shader spec."""
    if isinstance(material, str):
        key = material.strip().lower()
        if key in MATERIAL_PRESETS:
            return dict(MATERIAL_PRESETS[key])
        return dict(MATERIAL_PRESETS["smooth_skin"])
    if isinstance(material, (tuple, list)) and len(material) >= 3:
        rgb = (int(material[0]), int(material[1]), int(material[2]))
        return {"base_rgb": rgb, "style": "smooth_skin", "subsurface": 0.008}
    if isinstance(material, Mapping):
        style_key = str(material.get("preset") or material.get("style") or "smooth_skin").strip().lower()
        base = dict(MATERIAL_PRESETS.get(style_key, MATERIAL_PRESETS["smooth_skin"]))
        if "base_rgb" in material and material["base_rgb"] is not None:
            rgb_in = material["base_rgb"]
            base["base_rgb"] = (int(rgb_in[0]), int(rgb_in[1]), int(rgb_in[2]))
        elif "rgb" in material and material["rgb"] is not None:
            rgb_in = material["rgb"]
            base["base_rgb"] = (int(rgb_in[0]), int(rgb_in[1]), int(rgb_in[2]))
        if "style" in material and material["style"]:
            base["style"] = str(material["style"]).strip().lower()
        if "subsurface" in material:
            base["subsurface"] = float(material["subsurface"])
        if "emissive" in material:
            base["emissive"] = bool(material["emissive"])
        return base
    return dict(MATERIAL_PRESETS["smooth_skin"])


@dataclass
class AOCreaseZone:
    """Analytical concave crease ambient-occlusion zone in world space."""

    center: Tuple[float, float, float]
    radius: Tuple[float, float, float]
    strength: float = 0.055
    surface_group: Optional[str] = None


def _shade_world_point(
    wx: float,
    wy: float,
    wz: float,
    nx: float,
    ny: float,
    nz: float,
    material: Any,
    group_y_bounds: Tuple[float, float] = (0.0, 24.0),
    ao_zones: Optional[Sequence[AOCreaseZone]] = None,
    surface_group: str = "default",
) -> Tuple[int, int, int]:
    """Compute continuous world-space Oklab shading for a single 3D surface point."""
    arr = _shade_world_grid(
        np.array([[wx]], dtype=np.float64),
        np.array([[wy]], dtype=np.float64),
        np.array([[wz]], dtype=np.float64),
        (nx, ny, nz),
        material,
        group_y_bounds=group_y_bounds,
        ao_zones=ao_zones,
        surface_group=surface_group,
    )
    return (int(arr[0, 0, 0]), int(arr[0, 0, 1]), int(arr[0, 0, 2]))


def _shade_world_grid(
    wx: np.ndarray,
    wy: np.ndarray,
    wz: np.ndarray,
    normal_xyz: Tuple[float, float, float],
    material: Any,
    group_y_bounds: Tuple[float, float] = (0.0, 24.0),
    ao_zones: Optional[Sequence[AOCreaseZone]] = None,
    surface_group: str = "default",
) -> np.ndarray:
    """Vectorized continuous world-space Oklab shading over a 2D grid of texels.

    Produces smooth gradients across abutting cubes with zero per-cube 1px dark borders
    and zero high-frequency procedural speckle noise.
    """
    spec = resolve_material_spec(material)
    base_rgb = spec["base_rgb"]
    style = str(spec.get("style") or "smooth_skin").lower()
    subsurface = float(spec.get("subsurface", 0.008))

    L0, a0, b0 = rgb_to_oklab(base_rgb)
    C0 = math.hypot(a0, b0)
    h0 = math.degrees(math.atan2(b0, a0)) % 360.0 if C0 > 1e-6 else 48.0

    y_min, y_max = float(group_y_bounds[0]), float(group_y_bounds[1])
    y_span = max(2.0, y_max - y_min)
    y_norm = np.clip((wy - y_min) / y_span, 0.0, 1.0)

    # Continuous zenith-to-base Oklab luminance gradient (+0.055 top -> -0.045 bottom)
    dL_zenith = -0.045 + 0.100 * y_norm

    # Soft directional key light from (+0.35, +0.75, -0.55) with warm highlight / cool shadow hue shift
    n_vec = np.array(normal_xyz, dtype=np.float64)
    n_len = float(np.linalg.norm(n_vec))
    if n_len > 1e-8:
        n_vec = n_vec / n_len
    ndotl = float(np.dot(n_vec, _KEY_LIGHT_DIR))
    dL_key = 0.045 * ndotl
    dh_key = 6.0 * max(0.0, ndotl) - 8.0 * max(0.0, -ndotl)

    # Subtle continuous wrap curvature across world X/Z so flat faces feel gently rounded
    wrap_phase = 0.008 * np.cos(wx * 0.28) * np.cos(wz * 0.28)

    dL_mat = np.zeros_like(wx, dtype=np.float64)
    dC_mat = np.zeros_like(wx, dtype=np.float64)
    dh_mat = np.zeros_like(wx, dtype=np.float64)

    if style == "smooth_skin":
        # Warm subsurface blush on organic grazing/mid-lit regions
        sss_weight = max(0.0, 1.0 - abs(ndotl)) * subsurface
        dC_mat += sss_weight
        dh_mat -= 4.0 * max(0.0, 1.0 - abs(ndotl))
        dL_mat += wrap_phase * 0.65
    elif style == "silky_hair":
        # Smooth anisotropic specular sheen halo across upper crown + soft vertical locks
        crown_band = np.exp(-np.square((y_norm - 0.72) / 0.14))
        sec_band = np.exp(-np.square((y_norm - 0.38) / 0.18)) * 0.30
        flow = 0.011 * np.sin(wx * 1.15 + wz * 0.95)
        dL_mat += 0.055 * crown_band + 0.025 * sec_band + flow
        dC_mat -= 0.012 * crown_band
    elif style == "soft_fur":
        # Gentle continuous directional fur flow (zero salt-and-pepper noise)
        fur_wave = 0.012 * np.sin(wy * 0.75 + 0.55 * np.cos(wx * 0.65 + wz * 0.65))
        dL_mat += fur_wave + wrap_phase * 0.5
        dC_mat += subsurface * 0.6
    elif style == "silk_cloth":
        # Smooth vertical drapery fold waves
        drape = 0.016 * np.sin(wx * 0.95 + wz * 0.65 + 0.25 * np.sin(wy * 0.35))
        dL_mat += drape + 0.010 * (y_norm - 0.5)
        dC_mat += 0.004 * np.clip(-drape * 30.0, 0.0, 1.0)
    elif style == "brushed_metal":
        # Crisp diagonal specular sheen band + gentle upward sheen, zero random noise
        diag_coord = (wx * 0.55 + wy * 0.72 - wz * 0.40) * 0.26
        sheen = np.exp(-np.square(np.sin(diag_coord)) / 0.16)
        up_sheen = 0.025 * max(0.0, float(n_vec[1]))
        dL_mat += 0.060 * sheen + up_sheen - 0.018
        dC_mat -= 0.010 * sheen
    elif style == "dragon_scales":
        # Smooth overlapping tonal scale bands (continuous harmonic waves, zero busy checkerboard)
        row_phase = wy * 0.85
        col_phase = (wx + wz) * 0.70 + 0.5 * np.sin(row_phase)
        scale_band = 0.014 * np.sin(row_phase) + 0.008 * np.cos(col_phase)
        dL_mat += scale_band + wrap_phase * 0.4
        dh_mat += 3.0 * np.sin(row_phase)

    # Analytical ambient occlusion strictly near concave joint creases (never free outer edges)
    dL_ao = np.zeros_like(wx, dtype=np.float64)
    if ao_zones:
        for z in ao_zones:
            if z.surface_group is not None and z.surface_group != surface_group:
                continue
            rx = max(0.25, float(z.radius[0]))
            ry = max(0.25, float(z.radius[1]))
            rz = max(0.25, float(z.radius[2]))
            d2 = (
                np.square((wx - z.center[0]) / rx)
                + np.square((wy - z.center[1]) / ry)
                + np.square((wz - z.center[2]) / rz)
            )
            dL_ao -= float(z.strength) * np.exp(-1.5 * d2)

    L_final = np.clip(L0 + dL_zenith + dL_key + dL_mat + dL_ao, 0.06, 0.98)
    # Slightly richer chroma in shadows, cleaner highlights
    C_final = np.clip(C0 + dC_mat + np.where(dL_zenith + dL_key < 0.0, 0.008, -0.004), 0.0, 0.32)
    h_final = (h0 + dh_key + dh_mat) % 360.0

    return _oklch_to_rgb_np(L_final, C_final, h_final)


# ---------------------------------------------------------------------------
# 3. High-Resolution Master Facial Painters (R10 Oklab Pixel-Art Ground Truth)
# ---------------------------------------------------------------------------


def _blend_pixel_oklab(
    L_buf: np.ndarray,
    C_buf: np.ndarray,
    h_buf: np.ndarray,
    y: int,
    x: int,
    target_L: float,
    target_C: float,
    target_h: float,
    weight: float,
) -> None:
    """Blend a pixel smoothly in Oklch space (circular hue interpolation)."""
    h_img, w_img = L_buf.shape
    if y < 0 or y >= h_img or x < 0 or x >= w_img:
        return
    w = max(0.0, min(1.0, float(weight)))
    if w <= 1e-6:
        return
    L_buf[y, x] = L_buf[y, x] * (1.0 - w) + target_L * w
    C_buf[y, x] = C_buf[y, x] * (1.0 - w) + target_C * w
    dh = ((target_h - h_buf[y, x] + 180.0) % 360.0) - 180.0
    h_buf[y, x] = (h_buf[y, x] + dh * w) % 360.0


def _fill_smooth_ellipse(
    L_buf: np.ndarray,
    C_buf: np.ndarray,
    h_buf: np.ndarray,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    tL: float,
    tC: float,
    th: float,
    strength: float = 0.85,
) -> None:
    """Soft Gaussian-feathered elliptical tint (cheek blush, soft shadow) in Oklch."""
    hh, ww = L_buf.shape
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float64)
    d2 = np.square((xx + 0.5 - cx) / max(0.5, rx)) + np.square((yy + 0.5 - cy) / max(0.5, ry))
    w = np.clip(np.exp(-1.8 * d2) * strength, 0.0, 1.0)
    mask = w > 0.03
    if not np.any(mask):
        return
    L_buf[mask] = L_buf[mask] * (1.0 - w[mask]) + tL * w[mask]
    C_buf[mask] = C_buf[mask] * (1.0 - w[mask]) + tC * w[mask]
    dh = ((th - h_buf[mask] + 180.0) % 360.0) - 180.0
    h_buf[mask] = (h_buf[mask] + dh * w[mask]) % 360.0


def paint_master_face(
    w: int,
    h: int,
    style: str = "anime_valkyrie",
    base_rgb: Optional[Tuple[int, int, int]] = None,
    eye_rgb: Optional[Tuple[int, int, int]] = None,
    hair_rgb: Optional[Tuple[int, int, int]] = None,
    blush_rgb: Optional[Tuple[int, int, int]] = None,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint an R10-calibrated high-resolution facial texture (24x24 to 32x32 px ideal).

    Supported styles:
      - anime_valkyrie / anime_serene
      - samurai_ronin / heroic_knight
      - kitsune_spirit_fox
      - imperial_dragon
      - chibi_plush

    Returns (rgba_u8, emissive_rgba_u8_or_none).
    """
    pw = max(8, int(w))
    ph = max(8, int(h))
    st = style.strip().lower()

    # Resolve skin base in Oklch
    if base_rgb is not None:
        sL, sa, sb = rgb_to_oklab(base_rgb)
        sC = math.hypot(sa, sb)
        sh = math.degrees(math.atan2(sb, sa)) % 360.0 if sC > 1e-6 else 48.0
    elif st in ("kitsune_spirit_fox", "kitsune"):
        sL, sC, sh = 0.93, 0.015, 70.0
    elif st in ("imperial_dragon", "dragon"):
        sL, sC, sh = 0.42, 0.135, 25.0
    elif st in ("samurai_ronin", "heroic_knight"):
        sL, sC, sh = 0.79, 0.056, 50.0
    elif st in ("chibi_plush", "chibi"):
        sL, sC, sh = 0.85, 0.048, 48.0
    else:
        # anime_valkyrie / anime_serene porcelain-peach
        sL, sC, sh = 0.83, 0.050, 48.0

    # Resolve eye hue & chroma
    if eye_rgb is not None:
        _, ea, eb = rgb_to_oklab(eye_rgb)
        eC = max(0.14, min(0.20, math.hypot(ea, eb)))
        eh = math.degrees(math.atan2(eb, ea)) % 360.0
    elif st == "anime_serene":
        eC, eh = 0.165, 185.0
    elif st in ("samurai_ronin", "heroic_knight"):
        eC, eh = 0.175, 74.0
    elif st in ("kitsune_spirit_fox", "kitsune"):
        eC, eh = 0.170, 205.0
    elif st in ("imperial_dragon", "dragon"):
        eC, eh = 0.190, 78.0
    elif st in ("chibi_plush", "chibi"):
        eC, eh = 0.175, 255.0
    else:
        # anime_valkyrie sapphire gem
        eC, eh = 0.175, 248.0

    # Resolve brow/hair hue
    if hair_rgb is not None:
        hL_in, ha, hb = rgb_to_oklab(hair_rgb)
        hC = math.hypot(ha, hb)
        hh_deg = math.degrees(math.atan2(hb, ha)) % 360.0 if hC > 1e-6 else 42.0
    elif st in ("samurai_ronin", "heroic_knight"):
        hL_in, hC, hh_deg = 0.30, 0.045, 42.0
    elif st in ("kitsune_spirit_fox", "kitsune"):
        hL_in, hC, hh_deg = 0.55, 0.180, 26.0
    elif st in ("imperial_dragon", "dragon"):
        hL_in, hC, hh_deg = 0.26, 0.040, 24.0
    else:
        hL_in, hC, hh_deg = 0.56, 0.065, 58.0

    # Normalized grid: u in [0, 1] left->right, v in [0, 1] top->bottom, y_chin = 1 - v
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    y_chin = 1.0 - v
    u_sym = np.abs(u - 0.5) * 2.0  # 0 at center nose bridge, 1 at side edges

    # Smooth base skin canvas (gentle vertical & soft cheek rounding, ZERO dark 1px border!)
    L_buf = np.full((ph, pw), sL, dtype=np.float64)
    C_buf = np.full((ph, pw), sC, dtype=np.float64)
    h_buf = np.full((ph, pw), sh, dtype=np.float64)

    # Velvety smooth lighting gradient across face (keeps |bdr_dL| < 0.010 and adj_dL < 0.015!)
    L_buf += 0.018 * (y_chin - 0.45) - 0.012 * np.square(u_sym)
    C_buf += 0.005 * (1.0 - y_chin)
    h_buf -= 2.5 * (1.0 - y_chin)

    emissive = np.zeros((ph, pw, 4), dtype=np.uint8)
    has_emissive = False

    if st in ("imperial_dragon", "dragon"):
        # Sculpted dragon brow ridge + snout contour + glowing slitted molten-gold eyes
        # Soft scale contour along upper brow and central snout bridge
        brow_ridge = np.exp(-np.square((y_chin - 0.68) / 0.11))
        L_buf += 0.065 * brow_ridge - 0.055 * np.exp(-np.square((y_chin - 0.58) / 0.06))
        snout_ridge = np.exp(-np.square(u_sym / 0.22)) * np.clip((0.55 - y_chin) * 2.2, 0.0, 1.0)
        L_buf += 0.045 * snout_ridge
        # Gentle cheek armor/scale shade
        L_buf -= 0.040 * np.clip((u_sym - 0.68) * 2.5, 0.0, 1.0) * (1.0 - brow_ridge)

        eye_w = max(5, int(round(pw * 0.25)))
        eye_h = max(4, int(round(ph * 0.21)))
        eye_y0 = int(round(ph * 0.35))
        cx_l = int(round(pw * 0.27))
        cx_r = pw - 1 - cx_l

        for side_sign, cx in ((-1, cx_l), (1, cx_r)):
            x0 = max(1, cx - eye_w // 2)
            x1 = min(pw - 2, x0 + eye_w - 1)
            for ry in range(eye_h):
                py = eye_y0 + ry
                if py < 1 or py >= ph - 1:
                    continue
                v_eye = ry / max(1.0, float(eye_h - 1))
                for px in range(x0, x1 + 1):
                    # Fierce angled reptilian eye aperture
                    u_rel = (px - x0) / max(1.0, float(x1 - x0))
                    inner_slope = u_rel if side_sign < 0 else (1.0 - u_rel)
                    if ry == 0 and inner_slope > 0.65:
                        L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.18, 0.03, 24.0
                        continue
                    # Outer dark lash / heavy dragon eyelid rim
                    if ry == 0 or (ry == 1 and inner_slope > 0.82):
                        L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.20, 0.04, 26.0
                    else:
                        # Molten gold iris with dark vertical slit pupil
                        dist_slit = abs(u_rel - 0.5)
                        if dist_slit < 0.15:
                            L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.13, 0.02, 28.0
                        else:
                            iris_L = 0.66 + 0.17 * v_eye
                            iris_h = (eh + 8.0 * v_eye) % 360.0
                            L_buf[py, px], C_buf[py, px], h_buf[py, px] = iris_L, eC, iris_h
                            rgb_e = oklch_to_rgb(min(0.94, iris_L + 0.12), eC, iris_h)
                            emissive[py, px] = (rgb_e[0], rgb_e[1], rgb_e[2], 215)
                            has_emissive = True

        # Subtle sculpted nostrils / lower jaw shadow line
        ny = int(round(ph * 0.78))
        for nx_off in (int(round(pw * 0.36)), int(round(pw * 0.64))):
            _blend_pixel_oklab(L_buf, C_buf, h_buf, ny, nx_off, max(0.16, sL - 0.18), sC, sh, 0.75)

    else:
        # Humanoid / Anime / Samurai / Kitsune / Chibi faces
        # 1. Soft curved bangs shadow at top forehead (y_chin in 0.78..1.00)
        if st not in ("kitsune_spirit_fox", "kitsune"):
            bang_depth = 0.16 + 0.06 * np.square(u_sym) + 0.035 * np.cos(u * math.pi * 4.0)
            bang_mask = np.clip((bang_depth - v) / 0.06, 0.0, 1.0)
            L_buf -= 0.085 * bang_mask
            C_buf += 0.012 * bang_mask
            h_buf -= 2.0 * bang_mask

        # 2. Kitsune forehead vermilion shrine crest
        if st in ("kitsune_spirit_fox", "kitsune"):
            crest_cy = ph * 0.18
            crest_cx = pw * 0.50
            cr_r = max(1.5, pw * 0.085)
            d_man = np.abs(xx + 0.5 - crest_cx) / cr_r + np.abs(yy + 0.5 - crest_cy) / (cr_r * 1.35)
            cm = np.clip(1.3 - d_man, 0.0, 1.0)
            mask_c = cm > 0.15
            L_buf[mask_c] = L_buf[mask_c] * (1.0 - cm[mask_c]) + 0.54 * cm[mask_c]
            C_buf[mask_c] = C_buf[mask_c] * (1.0 - cm[mask_c]) + 0.19 * cm[mask_c]
            h_buf[mask_c] = 26.0

        # 3. Eye geometry sizing calibrated to resolution (6x6 at 24px, 7x7 at 32px)
        is_warrior = st in ("samurai_ronin", "heroic_knight")
        is_chibi = st in ("chibi_plush", "chibi")
        is_kitsune = st in ("kitsune_spirit_fox", "kitsune")

        if is_chibi:
            eye_w = max(5, int(round(pw * 0.25)))
            eye_h = max(5, int(round(ph * 0.25)))
            eye_top_y = int(round(ph * 0.42))
            eye_cx_frac = 0.26
        elif is_warrior:
            eye_w = max(5, int(round(pw * 0.22)))
            eye_h = max(4, int(round(ph * 0.15)))
            eye_top_y = int(round(ph * 0.43))
            eye_cx_frac = 0.27
        elif is_kitsune:
            eye_w = max(5, int(round(pw * 0.23)))
            eye_h = max(4, int(round(ph * 0.18)))
            eye_top_y = int(round(ph * 0.43))
            eye_cx_frac = 0.27
        else:
            # anime_valkyrie / anime_serene
            eye_w = max(5, int(round(pw * 0.24)))
            eye_h = max(5, int(round(ph * 0.23)))
            eye_top_y = int(round(ph * 0.40))
            eye_cx_frac = 0.26

        cx_l = int(round(pw * eye_cx_frac))
        cx_r = pw - 1 - cx_l

        # 4. Soft cheek blush BEFORE eyes so eyes stay razor-crisp on top
        if blush_rgb is not None:
            bL, ba, bb = rgb_to_oklab(blush_rgb)
            bC = math.hypot(ba, bb)
            bh = math.degrees(math.atan2(bb, ba)) % 360.0
        elif is_warrior:
            # Subtle warm cheekbone contour rather than rosy blush on samurai/knight
            bL = max(0.55, sL - 0.075)
            bC = min(0.11, sC + 0.020)
            bh = (sh - 5.0) % 360.0
        else:
            bL = max(0.55, sL - 0.13)
            bC = min(0.16, sC + 0.085)
            bh = (sh - 22.0) % 360.0

        blush_strength = 0.24 if is_warrior else (0.78 if is_chibi else (0.52 if is_kitsune else 0.62))
        blush_y = ph * (0.73 if is_chibi else 0.72)
        blush_rx = max(2.2, pw * 0.12)
        blush_ry = max(1.2, ph * 0.055)
        _fill_smooth_ellipse(L_buf, C_buf, h_buf, pw * 0.20, blush_y, blush_rx, blush_ry, bL, bC, bh, blush_strength)
        _fill_smooth_ellipse(L_buf, C_buf, h_buf, pw * 0.80, blush_y, blush_rx, blush_ry, bL, bC, bh, blush_strength)

        # 5. Subtle eyebrows (y_chin ~ 0.65..0.71, never pitch black!)
        brow_L = max(0.28, min(0.60, sL - 0.23))
        brow_C = max(0.035, min(0.08, hC))
        brow_y = max(2, eye_top_y - max(2, int(round(ph * 0.09))))
        for side_sign, cx in ((-1, cx_l), (1, cx_r)):
            bx0 = max(1, cx - eye_w // 2)
            bx1 = min(pw - 2, bx0 + eye_w - 1)
            for px in range(bx0, bx1 + 1):
                t_b = (px - bx0) / max(1.0, float(bx1 - bx0))
                inner_t = t_b if side_sign < 0 else (1.0 - t_b)
                if is_warrior:
                    # Determined inward-angled warrior brow
                    dy_b = int(round((inner_t - 0.35) * 1.1))
                else:
                    # Delicate gentle arch
                    dy_b = -1 if (0.25 <= t_b <= 0.75 and ph >= 24) else 0
                _blend_pixel_oklab(L_buf, C_buf, h_buf, brow_y + dy_b, px, brow_L, brow_C, hh_deg, 0.82)

        # 6. Paint symmetrical high-craft 3-stop jewel eyes
        lash_L, lash_C, lash_h = (0.20, 0.030, 34.0) if is_warrior else (0.22, 0.032, 26.0)
        sclera_L, sclera_C, sclera_h = 0.96, 0.008, 65.0

        for side_sign, cx in ((-1, cx_l), (1, cx_r)):
            x0 = max(1, cx - eye_w // 2)
            x1 = min(pw - 2, x0 + eye_w - 1)
            ew_actual = x1 - x0 + 1
            # Iris sits centered/slightly inward inside sclera aperture
            iris_pad_outer = 1 if ew_actual >= 5 else 0
            iris_pad_inner = 1 if ew_actual >= 6 else 0
            if side_sign < 0:
                ix0 = x0 + iris_pad_outer
                ix1 = x1 - iris_pad_inner
            else:
                ix0 = x0 + iris_pad_inner
                ix1 = x1 - iris_pad_outer

            for ry in range(eye_h):
                py = eye_top_y + ry
                if py < 1 or py >= ph - 1:
                    continue
                for px in range(x0, x1 + 1):
                    # Arched upper lash line (ry == 0)
                    if ry == 0:
                        is_outer_corner = (px == x0) if side_sign < 0 else (px == x1)
                        is_inner_corner = (px == x1) if side_sign < 0 else (px == x0)
                        if is_inner_corner and not is_warrior:
                            _blend_pixel_oklab(L_buf, C_buf, h_buf, py, px, lash_L + 0.14, lash_C, lash_h, 0.65)
                        else:
                            L_buf[py, px], C_buf[py, px], h_buf[py, px] = lash_L, lash_C, lash_h
                        if is_outer_corner and is_kitsune:
                            # Crimson shrine eyeliner flick sweeping outward & up
                            fx = px + side_sign
                            _blend_pixel_oklab(L_buf, C_buf, h_buf, py, fx, 0.54, 0.20, 26.0, 0.95)
                            _blend_pixel_oklab(L_buf, C_buf, h_buf, py - 1, fx + side_sign, 0.56, 0.19, 26.0, 0.85)
                        elif is_outer_corner and ph >= 24:
                            # Gentle outer lash wing
                            _blend_pixel_oklab(L_buf, C_buf, h_buf, py + 1, px + side_sign, lash_L + 0.08, lash_C, lash_h, 0.55)
                        continue

                    # Bottom soft lash accent
                    if ry == eye_h - 1 and (px < ix0 or px > ix1):
                        L_buf[py, px], C_buf[py, px], h_buf[py, px] = sclera_L - 0.04, sclera_C, sclera_h
                        continue

                    # Sclera vs 3-stop Iris
                    if px < ix0 or px > ix1:
                        # Subtle top sclera shadow right beneath upper lash
                        sc_L = sclera_L - 0.06 if ry == 1 else sclera_L
                        L_buf[py, px], C_buf[py, px], h_buf[py, px] = sc_L, sclera_C, sclera_h
                    else:
                        iris_rows = max(2, eye_h - 1)
                        v_ir = (ry - 1) / max(1.0, float(iris_rows - 1))
                        u_ir = (px - ix0) / max(1.0, float(ix1 - ix0))

                        # 3-stop vertical iris gradient (R10 exact values)
                        if v_ir <= 0.26:
                            # Stop 1: Upper lash-shadowed deep iris
                            iL, iC, ih = 0.23, max(0.08, eC * 0.65), (eh - 5.0) % 360.0
                        elif v_ir <= 0.72:
                            # Stop 2: Vibrant mid iris with centered dark pupil
                            if 0.26 <= u_ir <= 0.74 and 0.30 <= v_ir <= 0.68:
                                iL, iC, ih = 0.15, 0.04, eh
                            else:
                                iL, iC, ih = 0.52, eC, eh
                        else:
                            # Stop 3: Luminous bright lower gem catchlight rim (+7 deg warmer!)
                            iL = 0.68 if not is_warrior else 0.70
                            iC = min(0.20, eC + 0.015)
                            ih = (eh + 8.0) % 360.0
                            if is_kitsune:
                                rgb_e = oklch_to_rgb(0.76, iC, ih)
                                emissive[py, px] = (rgb_e[0], rgb_e[1], rgb_e[2], 145)
                                has_emissive = True

                        L_buf[py, px], C_buf[py, px], h_buf[py, px] = iL, iC, ih

            # Crisp 2x2 upper-left white specular catchlight (on upper-left of each iris!)
            sp_y = eye_top_y + 1
            sp_x = ix0
            spec_sz = 2 if (eye_h >= 6 and (ix1 - ix0 + 1) >= 4) else 1
            for dy_s in range(spec_sz):
                for dx_s in range(spec_sz):
                    if sp_y + dy_s < eye_top_y + eye_h and sp_x + dx_s <= ix1:
                        L_buf[sp_y + dy_s, sp_x + dx_s] = 0.99
                        C_buf[sp_y + dy_s, sp_x + dx_s] = 0.004
                        h_buf[sp_y + dy_s, sp_x + dx_s] = 70.0
            # Secondary lower-right micro sparkle
            if eye_h >= 5 and (ix1 - ix0 + 1) >= 3:
                L_buf[eye_top_y + eye_h - 1, ix1] = 0.95
                C_buf[eye_top_y + eye_h - 1, ix1] = 0.010

        # 7. Tiny subtle nose shadow (y_chin ~ 0.19; omitted on kitsune because 3D muzzle mounts here)
        if not is_chibi and not is_kitsune:
            nose_y = int(round(ph * 0.78))
            nose_x = pw // 2
            _blend_pixel_oklab(L_buf, C_buf, h_buf, nose_y, nose_x, max(0.50, sL - 0.13), sC + 0.015, sh - 3.0, 0.72)
            if pw >= 28:
                _blend_pixel_oklab(L_buf, C_buf, h_buf, nose_y, nose_x - 1, max(0.54, sL - 0.09), sC + 0.010, sh - 2.0, 0.45)

        # 8. Subtle cheek scar for samurai_ronin
        if st == "samurai_ronin":
            scar_y0 = int(round(ph * 0.64))
            scar_x0 = int(round(pw * 0.67))
            for k in range(max(3, pw // 6)):
                _blend_pixel_oklab(L_buf, C_buf, h_buf, scar_y0 + k, scar_x0 + k // 2, sL - 0.17, sC + 0.04, 24.0, 0.66)

        # 9. Gentle rose smile / noble mouth (y_chin ~ 0.08..0.11, low contrast, never harsh black!)
        if not is_kitsune:
            mouth_y = int(round(ph * (0.87 if is_chibi else 0.89)))
            mouth_half = max(1, int(round(pw * (0.09 if is_chibi else 0.10))))
            mouth_L = max(0.55, sL - 0.13)
            mouth_C = 0.10 if not is_warrior else 0.05
            mouth_h = 22.0
            mid_x = pw // 2
            for px in range(mid_x - mouth_half, mid_x + mouth_half + 1):
                dist_m = abs(px - mid_x)
                if is_chibi:
                    # Cute tiny 'w' cat/plush smile
                    dy_m = -1 if dist_m == mouth_half else (0 if dist_m == 0 else 1)
                    _blend_pixel_oklab(L_buf, C_buf, h_buf, min(ph - 2, mouth_y + dy_m), px, mouth_L, mouth_C, mouth_h, 0.78)
                else:
                    dy_m = -1 if (dist_m == mouth_half and not is_warrior and ph >= 24) else 0
                    wt_m = 0.72 if dist_m < mouth_half else 0.45
                    _blend_pixel_oklab(L_buf, C_buf, h_buf, min(ph - 2, mouth_y + dy_m), px, mouth_L, mouth_C, mouth_h, wt_m)

    rgb = _oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, np.full((ph, pw, 1), 255, dtype=np.uint8)], axis=-1)
    return rgba, (emissive if has_emissive else None)


# ---------------------------------------------------------------------------
# 4. High-Resolution Continuous 0.0v Master Wing Canvas Painters
# ---------------------------------------------------------------------------


def paint_master_wing_sheet(
    w: int,
    h: int,
    style: str = "feathered_seraph",
    primary_rgb: Optional[Tuple[int, int, int]] = None,
    secondary_rgb: Optional[Tuple[int, int, int]] = None,
    accent_rgb: Optional[Tuple[int, int, int]] = None,
    side: str = "right",
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a smooth, alpha-carved (45%-65% transparent) 0.0v master wing canvas.

    Supported styles:
      - feathered_seraph
      - phoenix_flame_plume
      - dragon_bat_membrane
      - celestial_butterfly

    Coordinates: u in [0, 1] from wing root to wing tip; v in [0, 1] from upper leading
    edge to lower trailing edge. Flipped horizontally when side == 'left'.
    Returns (rgba_u8, emissive_rgba_u8_or_none).
    """
    pw = max(16, int(w))
    ph = max(16, int(h))
    st = style.strip().lower()

    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    C_buf = np.zeros((ph, pw), dtype=np.float64)
    h_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.zeros((ph, pw), dtype=np.uint8)
    emissive = np.zeros((ph, pw, 4), dtype=np.uint8)
    has_emissive = False

    def _to_lch(rgb_opt: Optional[Tuple[int, int, int]], default_lch: Tuple[float, float, float]) -> Tuple[float, float, float]:
        if rgb_opt is None:
            return default_lch
        L_v, a_v, b_v = rgb_to_oklab(rgb_opt)
        C_v = math.hypot(a_v, b_v)
        h_v = math.degrees(math.atan2(b_v, a_v)) % 360.0 if C_v > 1e-6 else default_lch[2]
        return (L_v, C_v, h_v)

    if st in ("feathered_seraph", "phoenix_flame_plume"):
        is_phoenix = st == "phoenix_flame_plume"
        cov_lch = _to_lch(primary_rgb, (0.64, 0.17, 34.0) if is_phoenix else (0.91, 0.038, 84.0))
        sec_lch = _to_lch(secondary_rgb, (0.70, 0.18, 48.0) if is_phoenix else (0.86, 0.028, 78.0))
        tip_lch = _to_lch(accent_rgb, (0.85, 0.17, 78.0) if is_phoenix else (0.95, 0.055, 86.0))

        # Sweeping arched upper leading edge
        v_top = 0.06 + 0.22 * np.power(np.maximum(0.0, u - 0.12), 1.65) - 0.04 * np.sin(u * math.pi)
        # Main wing body trailing envelope before individual feather scallops
        v_cov_end = v_top + 0.20 * (1.0 - 0.45 * u) + 0.025 * np.sin(u * math.pi * 6.0)
        v_sec_end = v_top + 0.40 * (1.0 - 0.25 * u) + 0.045 * np.sin(u * math.pi * 7.0)

        # Paint 7 overlapping curved primary flight pinions radiating cleanly outward & downward
        n_primaries = 7
        primary_mask = np.zeros((ph, pw), dtype=bool)
        primary_t = np.zeros((ph, pw), dtype=np.float64)
        primary_shaft = np.zeros((ph, pw), dtype=np.float64)

        for k in range(n_primaries):
            f_frac = k / float(n_primaries - 1)  # 0 inner -> 1 outermost pinion
            # Feather root along upper spar arch, curving smoothly down & outward
            u0 = 0.08 + 0.46 * f_frac
            v0 = 0.12 + 0.08 * f_frac
            # Outer primary feathers are longer and sweep more horizontally
            ang = math.radians(66.0 - 44.0 * f_frac)
            length = 0.50 + 0.24 * math.sin(f_frac * math.pi * 0.88 + 0.22)
            half_w = 0.055 + 0.012 * (1.0 - f_frac)

            dx = u - u0
            dy = v - v0
            ca, sa = math.cos(ang), math.sin(ang)
            along = dx * ca + dy * sa
            across = -dx * sa + dy * ca
            # Gentle graceful feather curve
            t_along = along / max(1e-4, length)
            curve_off = 0.042 * np.square(np.clip(t_along, 0.0, 1.2))
            across_c = across - curve_off

            # Tapered feather blade silhouette (rounded base, pointed quill tip)
            width_profile = half_w * np.sin(np.clip(t_along, 0.0, 1.0) * math.pi * 0.86 + 0.14)
            width_profile *= np.clip((1.0 - t_along) * 3.4, 0.0, 1.0)
            inside = (t_along >= 0.0) & (t_along <= 1.0) & (np.abs(across_c) <= width_profile)
            if np.any(inside):
                primary_mask |= inside
                primary_t[inside] = np.clip(t_along[inside], 0.0, 1.0)
                shaft_val = np.exp(-np.square(across_c[inside] / max(0.008, half_w * 0.22)))
                primary_shaft[inside] = np.maximum(primary_shaft[inside], shaft_val)

        # Covert and secondary overlapping feather layers
        in_sec = (v >= v_top) & (v <= v_sec_end) & (u >= 0.03) & (u <= 0.84)
        in_cov = (v >= v_top) & (v <= v_cov_end) & (u >= 0.02) & (u <= 0.72)

        solid_mask = primary_mask | in_sec | in_cov
        alpha[solid_mask] = 255

        # Layer 1: Primary pinions (smooth base -> tip Oklab gradient + luminous rachis shaft)
        if np.any(primary_mask):
            pt = primary_t[primary_mask]
            sh_w = primary_shaft[primary_mask]
            L_buf[primary_mask] = sec_lch[0] * (1.0 - pt) + tip_lch[0] * pt + 0.028 * sh_w - 0.025 * (1.0 - sh_w)
            C_buf[primary_mask] = sec_lch[1] * (1.0 - pt) + tip_lch[1] * pt
            dh_p = ((tip_lch[2] - sec_lch[2] + 180.0) % 360.0) - 180.0
            h_buf[primary_mask] = (sec_lch[2] + dh_p * pt) % 360.0

        # Layer 2: Secondary plumage (gentle smooth overlapping vanes)
        if np.any(in_sec):
            vt = np.clip((v[in_sec] - v_top[in_sec]) / np.maximum(0.05, v_sec_end[in_sec] - v_top[in_sec]), 0.0, 1.0)
            vane = 0.012 * np.sin(u[in_sec] * math.pi * 12.0 + vt * 1.4)
            L_buf[in_sec] = sec_lch[0] + 0.025 * (1.0 - vt) - 0.030 * np.power(vt, 2.2) + vane
            C_buf[in_sec] = sec_lch[1] + 0.008 * vt
            h_buf[in_sec] = sec_lch[2]

        # Layer 3: Upper golden-ivory / fiery shoulder coverts
        if np.any(in_cov):
            vc = np.clip((v[in_cov] - v_top[in_cov]) / np.maximum(0.05, v_cov_end[in_cov] - v_top[in_cov]), 0.0, 1.0)
            L_buf[in_cov] = cov_lch[0] + 0.025 * (1.0 - vc) - 0.022 * np.power(vc, 2.0)
            C_buf[in_cov] = cov_lch[1]
            h_buf[in_cov] = cov_lch[2]

        # Luminous trailing edge / fiery tips emissive map
        tip_glow = primary_mask & (primary_t > 0.68)
        if np.any(tip_glow):
            glow_rgb = _oklch_to_rgb_np(
                np.clip(L_buf[tip_glow] + 0.06, 0.0, 0.99),
                np.clip(C_buf[tip_glow] + 0.02, 0.0, 0.25),
                h_buf[tip_glow],
            )
            glow_a = np.clip((primary_t[tip_glow] - 0.68) / 0.32 * (230.0 if is_phoenix else 120.0), 0.0, 235.0).astype(np.uint8)
            emissive[tip_glow, :3] = glow_rgb
            emissive[tip_glow, 3] = glow_a
            has_emissive = True

    elif st == "dragon_bat_membrane":
        bone_lch = _to_lch(primary_rgb, (0.28, 0.045, 22.0))
        web_lch = _to_lch(secondary_rgb, (0.48, 0.145, 28.0))
        glow_lch = _to_lch(accent_rgb, (0.64, 0.180, 48.0))

        # Upper leading wing-arm arch + 4 radiating bat finger tips
        v_lead = 0.08 + 0.10 * np.sin(u * math.pi * 0.90) + 0.12 * np.square(np.maximum(0.0, u - 0.45))
        # Define 4 finger tip positions (u_tip, v_tip) anchored from carpal joint (0.46, 0.14)
        carpal_u, carpal_v = 0.44, 0.15
        finger_tips = [
            (0.14, 0.72),
            (0.42, 0.86),
            (0.72, 0.80),
            (0.95, 0.42),
        ]

        # Build concave scalloped trailing boundary v_bot(u) connecting root -> tips with deep bat arches
        # Piecewise parabolic concave scallops between consecutive finger tips
        anchors = [(0.02, 0.50)] + finger_tips + [(0.97, 0.24)]
        v_bot = np.zeros_like(u)
        arch_depth_map = np.zeros_like(u)
        for idx_a in range(len(anchors) - 1):
            u_a, v_a = anchors[idx_a]
            u_b, v_b = anchors[idx_a + 1]
            seg = (u >= u_a) & (u <= u_b + 1e-6)
            if not np.any(seg):
                continue
            t_s = np.clip((u[seg] - u_a) / max(1e-4, u_b - u_a), 0.0, 1.0)
            linear_v = v_a * (1.0 - t_s) + v_b * t_s
            # Concave arch bows UPWARD (smaller v) by 0.22..0.28 between finger tips
            arch_lift = (0.24 if idx_a < 3 else 0.16) * np.sin(t_s * math.pi)
            v_bot[seg] = linear_v - arch_lift
            arch_depth_map[seg] = np.sin(t_s * math.pi)

        in_wing = (u >= 0.02) & (u <= 0.96) & (v >= v_lead) & (v <= v_bot)
        alpha[in_wing] = 255

        # Distance from nearest bone spar (leading edge + radiating phalanges)
        min_rib_dist = np.abs(v - v_lead)
        for tip_u, tip_v in finger_tips:
            sx, sy = tip_u - carpal_u, tip_v - carpal_v
            slen2 = max(1e-6, sx * sx + sy * sy)
            proj = np.clip(((u - carpal_u) * sx + (v - carpal_v) * sy) / slen2, 0.0, 1.0)
            px_r = carpal_u + proj * sx
            py_r = carpal_v + proj * sy
            d_r = np.hypot(u - px_r, v - py_r)
            min_rib_dist = np.minimum(min_rib_dist, d_r)

        # Backlit translucent mid-membrane glow (+0.12 Oklab L brighter away from ribs and trailing rim!)
        rim_dist = np.maximum(0.0, v_bot - v)
        backlit = np.clip(min_rib_dist / 0.12, 0.0, 1.0) * np.clip(rim_dist / 0.10, 0.0, 1.0)
        rim_band = np.exp(-np.square(rim_dist / 0.032))
        rib_band = np.exp(-np.square(min_rib_dist / 0.022))

        if np.any(in_wing):
            bl = backlit[in_wing]
            rb = rib_band[in_wing]
            rm = rim_band[in_wing]
            L_web = web_lch[0] + 0.14 * bl - 0.065 * rm
            C_web = web_lch[1] + 0.035 * bl
            dh_g = ((glow_lch[2] - web_lch[2] + 180.0) % 360.0) - 180.0
            h_web = (web_lch[2] + dh_g * bl) % 360.0

            L_buf[in_wing] = L_web * (1.0 - rb) + bone_lch[0] * rb
            C_buf[in_wing] = C_web * (1.0 - rb) + bone_lch[1] * rb
            h_buf[in_wing] = h_web * (1.0 - rb) + bone_lch[2] * rb

        ember_mask = in_wing & (backlit > 0.45) & (rib_band < 0.35)
        if np.any(ember_mask):
            em_rgb = _oklch_to_rgb_np(
                np.clip(L_buf[ember_mask] + 0.08, 0.0, 0.95),
                np.clip(C_buf[ember_mask] + 0.02, 0.0, 0.25),
                h_buf[ember_mask],
            )
            em_a = np.clip((backlit[ember_mask] - 0.45) / 0.55 * 145.0, 0.0, 160.0).astype(np.uint8)
            emissive[ember_mask, :3] = em_rgb
            emissive[ember_mask, 3] = em_a
            has_emissive = True

    else:
        # celestial_butterfly: rounded forewing + hindwing lobes, stained-glass cyan/violet/gold + filigree veins
        c1_lch = _to_lch(primary_rgb, (0.72, 0.145, 205.0))
        c2_lch = _to_lch(secondary_rgb, (0.58, 0.165, 295.0))
        c3_lch = _to_lch(accent_rgb, (0.86, 0.140, 82.0))

        # Upper forewing lobe (sweeping ellipse tilted slightly upward)
        fu = (u - 0.50) * math.cos(-0.28) - (v - 0.30) * math.sin(-0.28)
        fv = (u - 0.50) * math.sin(-0.28) + (v - 0.30) * math.cos(-0.28)
        d_fore = np.square(fu / 0.45) + np.square(fv / 0.23)

        # Lower hindwing lobe (graceful teardrop)
        hu = (u - 0.38) * math.cos(0.32) - (v - 0.68) * math.sin(0.32)
        hv = (u - 0.38) * math.sin(0.32) + (v - 0.68) * math.cos(0.32)
        d_hind = np.square(hu / 0.33) + np.square(hv / 0.21)

        in_fore = d_fore <= 1.0
        in_hind = d_hind <= 1.0
        in_wing = (in_fore | in_hind) & (u >= 0.02)
        alpha[in_wing] = 255

        rad = np.clip(np.hypot(u - 0.06, v - 0.46) / 0.92, 0.0, 1.0)
        border_dist = np.minimum(np.maximum(0.0, 1.0 - d_fore), np.maximum(0.0, 1.0 - d_hind))
        border_rim = np.exp(-np.square(border_dist / 0.10))

        # Filigree radial veins
        ang_v = np.arctan2(v - 0.45, np.maximum(0.01, u - 0.04))
        vein_wave = np.exp(-np.square(np.sin(ang_v * 5.0 + rad * 1.4)) / 0.015)

        if np.any(in_wing):
            r_w = rad[in_wing]
            L_grad = c1_lch[0] * (1.0 - r_w) + c2_lch[0] * r_w
            C_grad = c1_lch[1] * (1.0 - r_w) + c2_lch[1] * r_w
            dh_b = ((c2_lch[2] - c1_lch[2] + 180.0) % 360.0) - 180.0
            h_grad = (c1_lch[2] + dh_b * r_w) % 360.0

            filigree = np.clip(0.55 * vein_wave[in_wing] + 0.65 * border_rim[in_wing], 0.0, 0.85)
            L_buf[in_wing] = L_grad * (1.0 - filigree) + 0.22 * filigree
            C_buf[in_wing] = C_grad * (1.0 - filigree) + 0.06 * filigree
            h_buf[in_wing] = h_grad

        # Luminous iridescent golden spots on forewing & hindwing
        for su, sv, sr in ((0.72, 0.24, 0.065), (0.54, 0.34, 0.050), (0.50, 0.72, 0.055)):
            d_sp = np.hypot(u - su, v - sv)
            sp_w = np.exp(-np.square(d_sp / sr))
            sp_m = in_wing & (sp_w > 0.20)
            if np.any(sp_m):
                w_s = sp_w[sp_m]
                L_buf[sp_m] = L_buf[sp_m] * (1.0 - w_s) + c3_lch[0] * w_s
                C_buf[sp_m] = C_buf[sp_m] * (1.0 - w_s) + c3_lch[1] * w_s
                h_buf[sp_m] = c3_lch[2]
                em_rgb = _oklch_to_rgb_np(L_buf[sp_m], C_buf[sp_m], h_buf[sp_m])
                emissive[sp_m, :3] = em_rgb
                emissive[sp_m, 3] = np.clip(w_s * 220.0, 0.0, 235.0).astype(np.uint8)
                has_emissive = True

    rgb = _oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    # Zero out RGB in transparent pixels for clean PNG compression and zero bleed
    rgba[alpha == 0] = 0

    if side.strip().lower() == "left":
        rgba = np.ascontiguousarray(rgba[:, ::-1, :])
        if has_emissive:
            emissive = np.ascontiguousarray(emissive[:, ::-1, :])

    return rgba, (emissive if has_emissive else None)


# ---------------------------------------------------------------------------
# 5. CleanSkinAssembler: Standalone Blockbench 4.10 .bbmodel Builder
# ---------------------------------------------------------------------------


@dataclass
class _BoneDef:
    name: str
    uuid: str
    parent: Optional[str]
    origin: Tuple[float, float, float]
    rotation: Tuple[float, float, float]


@dataclass
class _CubeDef:
    name: str
    uuid: str
    bone: str
    from_xyz: Tuple[float, float, float]
    to_xyz: Tuple[float, float, float]
    material: Any
    inflate: float = 0.0
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    origin: Optional[Tuple[float, float, float]] = None
    role: str = "body"
    face_style: Optional[str] = None
    td_override: Optional[float] = None
    is_alpha_plane: bool = False
    plane_axis: str = "z"
    wing_style: Optional[str] = None
    wing_side: str = "right"
    emissive: bool = False
    surface_group: str = "default"
    face_kwargs: Dict[str, Any] = field(default_factory=dict)
    wing_kwargs: Dict[str, Any] = field(default_factory=dict)
    bang_cutout: bool = False
    cutout_style: Optional[str] = None
    custom_face_painters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class _UVPatchReq:
    patch_id: str
    cube_idx: int
    face_name: str
    pw: int
    ph: int
    u: int = 0
    v: int = 0


def _det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"omnisamp.v90.{seed}"))


def _pack_skyline_rects(
    patches: List[_UVPatchReq],
    pad: int = 1,
    candidate_sizes: Sequence[int] = (128, 256, 512, 1024),
) -> Tuple[int, int]:
    """Non-overlapping shelf/skyline UV packer onto compact power-of-2 atlas."""
    order = sorted(range(len(patches)), key=lambda i: (-patches[i].ph, -patches[i].pw, i))

    for atlas_dim in candidate_sizes:
        # Shelf-skyline packing with 1px padding between patches
        x_cur = pad
        y_cur = pad
        shelf_h = 0
        fits = True
        placements: Dict[int, Tuple[int, int]] = {}

        for idx in order:
            p = patches[idx]
            if p.pw + 2 * pad > atlas_dim or p.ph + 2 * pad > atlas_dim:
                fits = False
                break
            if x_cur + p.pw + pad > atlas_dim:
                x_cur = pad
                y_cur += shelf_h + pad
                shelf_h = 0
            if y_cur + p.ph + pad > atlas_dim:
                fits = False
                break
            placements[idx] = (x_cur, y_cur)
            x_cur += p.pw + pad
            shelf_h = max(shelf_h, p.ph)

        if fits:
            for idx, (ux, vy) in placements.items():
                patches[idx].u = ux
                patches[idx].v = vy
            return (atlas_dim, atlas_dim)

    raise ValueError("UV patches exceed maximum 1024x1024 atlas capacity.")


def _encode_png_data_uri(rgba: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _active_plane_faces(plane_axis: str) -> Tuple[str, str]:
    ax = plane_axis.strip().lower()
    if ax == "x":
        return ("east", "west")
    if ax == "y":
        return ("up", "down")
    return ("north", "south")


def _face_voxel_uv_dims(face_name: str, dx: float, dy: float, dz: float) -> Tuple[float, float]:
    if face_name in ("north", "south"):
        return (dx, dy)
    if face_name in ("east", "west"):
        return (dz, dy)
    return (dx, dz)


def _role_texel_density(role: str, face_name: str, face_style: Optional[str], is_alpha_plane: bool, td_override: Optional[float], default_td: float) -> float:
    if td_override is not None and td_override > 0.0:
        return float(td_override)
    rl = role.strip().lower()
    if rl == "face" or (face_style is not None and face_name == "north"):
        return 3.5
    if rl == "wing_sheet" or is_alpha_plane:
        return 3.0
    if rl in ("torso", "limb", "hair", "armor", "body", "head", "tail", "weapon", "wing_spar"):
        return 2.0
    return float(default_td)


class CleanSkinAssembler:
    """Standalone Blockbench 4.10 .bbmodel builder for zero-cube-jam, smooth-skin rigs."""

    def __init__(
        self,
        name: str,
        format_version: str = "4.10",
        default_td: float = 2.0,
    ) -> None:
        self.name = str(name)
        self.format_version = str(format_version)
        self.default_td = float(default_td)
        self._bones: Dict[str, _BoneDef] = {}
        self._bone_order: List[str] = []
        self._cubes: List[_CubeDef] = []
        self._animations: List[Dict[str, Any]] = []
        self._ao_creases: List[AOCreaseZone] = []

    def add_bone(
        self,
        name: str,
        parent: Optional[str] = None,
        origin: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Optional[Sequence[float]] = None,
    ) -> str:
        """Register a named bone in the skeleton hierarchy."""
        bname = str(name)
        if bname in self._bones:
            raise ValueError(f"Duplicate bone name: {bname!r}")
        if parent is not None and parent not in self._bones:
            raise ValueError(f"Unknown parent bone {parent!r} for bone {bname!r}")
        orig = (float(origin[0]), float(origin[1]), float(origin[2]))
        rot = (
            (float(rotation[0]), float(rotation[1]), float(rotation[2]))
            if rotation is not None
            else (0.0, 0.0, 0.0)
        )
        uid = _det_uuid(f"{self.name}:bone:{bname}")
        self._bones[bname] = _BoneDef(name=bname, uuid=uid, parent=parent, origin=orig, rotation=rot)
        self._bone_order.append(bname)
        return uid

    def add_ao_crease(
        self,
        center: Sequence[float],
        radius: Sequence[float],
        strength: float = 0.055,
        surface_group: Optional[str] = None,
    ) -> None:
        """Register an analytical concave contact AO zone (under chin, armpit, belt)."""
        self._ao_creases.append(
            AOCreaseZone(
                center=(float(center[0]), float(center[1]), float(center[2])),
                radius=(float(radius[0]), float(radius[1]), float(radius[2])),
                strength=float(strength),
                surface_group=surface_group,
            )
        )

    def add_cube(
        self,
        bone: str,
        name: str,
        from_xyz: Sequence[float],
        to_xyz: Sequence[float],
        material: Any = "smooth_skin",
        inflate: float = 0.0,
        rotation: Optional[Sequence[float]] = None,
        origin: Optional[Sequence[float]] = None,
        role: str = "body",
        face_style: Optional[str] = None,
        td_override: Optional[float] = None,
        is_alpha_plane: bool = False,
        plane_axis: str = "z",
        wing_style: Optional[str] = None,
        wing_side: str = "right",
        emissive: bool = False,
        surface_group: str = "default",
        face_kwargs: Optional[Mapping[str, Any]] = None,
        wing_kwargs: Optional[Mapping[str, Any]] = None,
        bang_cutout: bool = False,
        cutout_style: Optional[str] = None,
        custom_face_painters: Optional[Mapping[str, Any]] = None,
    ) -> str:
        """Add a clean solid cube or 0.0v alpha-cutout sheet to a bone."""
        bname = str(bone)
        if bname not in self._bones:
            raise ValueError(f"Unknown bone {bname!r} for cube {name!r}")
        fxyz = (
            min(float(from_xyz[0]), float(to_xyz[0])),
            min(float(from_xyz[1]), float(to_xyz[1])),
            min(float(from_xyz[2]), float(to_xyz[2])),
        )
        txyz = (
            max(float(from_xyz[0]), float(to_xyz[0])),
            max(float(from_xyz[1]), float(to_xyz[1])),
            max(float(from_xyz[2]), float(to_xyz[2])),
        )
        if is_alpha_plane:
            ax = plane_axis.strip().lower()
            if ax == "x":
                mx = 0.5 * (fxyz[0] + txyz[0])
                fxyz = (mx, fxyz[1], fxyz[2])
                txyz = (mx, txyz[1], txyz[2])
            elif ax == "y":
                my = 0.5 * (fxyz[1] + txyz[1])
                fxyz = (fxyz[0], my, fxyz[2])
                txyz = (txyz[0], my, txyz[2])
            else:
                mz = 0.5 * (fxyz[2] + txyz[2])
                fxyz = (fxyz[0], fxyz[1], mz)
                txyz = (txyz[0], txyz[1], mz)

        rot = (
            (float(rotation[0]), float(rotation[1]), float(rotation[2]))
            if rotation is not None
            else (0.0, 0.0, 0.0)
        )
        orig = (
            (float(origin[0]), float(origin[1]), float(origin[2]))
            if origin is not None
            else None
        )
        idx = len(self._cubes)
        uid = _det_uuid(f"{self.name}:cube:{idx}:{bname}:{name}")
        self._cubes.append(
            _CubeDef(
                name=str(name),
                uuid=uid,
                bone=bname,
                from_xyz=fxyz,
                to_xyz=txyz,
                material=material,
                inflate=float(inflate),
                rotation=rot,
                origin=orig,
                role=str(role),
                face_style=face_style,
                td_override=td_override,
                is_alpha_plane=bool(is_alpha_plane),
                plane_axis=str(plane_axis).lower(),
                wing_style=wing_style,
                wing_side=str(wing_side).lower(),
                emissive=bool(emissive),
                surface_group=str(surface_group),
                face_kwargs=dict(face_kwargs or {}),
                wing_kwargs=dict(wing_kwargs or {}),
                bang_cutout=bool(bang_cutout),
                cutout_style=cutout_style,
                custom_face_painters=dict(custom_face_painters or {}),
            )
        )
        return uid

    def add_animation(
        self,
        name: str,
        length: float,
        loop: str = "loop",
        bone_tracks: Optional[Mapping[str, Mapping[str, Sequence[Tuple[float, Sequence[float]]]]]] = None,
    ) -> None:
        """Add a numeric catmullrom Blockbench 4.10 animation clip."""
        animators: Dict[str, Dict[str, Any]] = {}
        for bname, channels in (bone_tracks or {}).items():
            if bname not in self._bones:
                continue
            bdef = self._bones[bname]
            kfs: List[Dict[str, Any]] = []
            for ch_name, samples in channels.items():
                ch_low = str(ch_name).lower()
                if ch_low not in ("rotation", "position", "scale"):
                    continue
                for s_idx, (t_val, vec) in enumerate(samples):
                    kfs.append(
                        {
                            "channel": ch_low,
                            "data_points": [
                                {
                                    "x": str(round(float(vec[0]), 4)),
                                    "y": str(round(float(vec[1]), 4)),
                                    "z": str(round(float(vec[2]), 4)),
                                }
                            ],
                            "uuid": _det_uuid(f"{self.name}:kf:{name}:{bname}:{ch_low}:{s_idx}"),
                            "time": round(float(t_val), 4),
                            "color": -1,
                            "interpolation": "catmullrom",
                        }
                    )
            if kfs:
                animators[bdef.uuid] = {
                    "name": bdef.name,
                    "type": "bone",
                    "keyframes": kfs,
                }

        self._animations.append(
            {
                "uuid": _det_uuid(f"{self.name}:anim:{name}"),
                "name": str(name),
                "loop": str(loop),
                "override": False,
                "length": round(float(length), 4),
                "snapping": 20,
                "selected": False,
                "anim_time_update": "",
                "blend_weight": "",
                "start_delay": "",
                "loop_delay": "",
                "animators": animators,
            }
        )

    def _compute_bone_rest_transforms(self) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
        """Compute rest-pose world (R, t) per bone matching Blockbench ZYX hierarchy."""
        transforms: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        for bname in self._bone_order:
            bdef = self._bones[bname]
            if bdef.parent is not None:
                R_p, t_p = transforms[bdef.parent]
            else:
                R_p, t_p = np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64)

            if any(abs(v) > 1e-6 for v in bdef.rotation):
                R_loc = oc.euler_zyx_matrix(bdef.rotation[0], bdef.rotation[1], bdef.rotation[2])
                orig = np.array(bdef.origin, dtype=np.float64)
                t_loc = orig - R_loc @ orig
            else:
                R_loc = np.eye(3, dtype=np.float64)
                t_loc = np.zeros(3, dtype=np.float64)

            R_w = R_p @ R_loc
            t_w = R_p @ t_loc + t_p
            transforms[bname] = (R_w, t_w)
        return transforms

    def _cube_world_transform(
        self,
        cdef: _CubeDef,
        bone_xforms: Mapping[str, Tuple[np.ndarray, np.ndarray]],
    ) -> Tuple[np.ndarray, np.ndarray]:
        R_b, t_b = bone_xforms[cdef.bone]
        if any(abs(v) > 1e-6 for v in cdef.rotation):
            R_c = oc.euler_zyx_matrix(cdef.rotation[0], cdef.rotation[1], cdef.rotation[2])
            if cdef.origin is not None:
                orig = np.array(cdef.origin, dtype=np.float64)
            else:
                orig = np.array(
                    [
                        0.5 * (cdef.from_xyz[0] + cdef.to_xyz[0]),
                        0.5 * (cdef.from_xyz[1] + cdef.to_xyz[1]),
                        0.5 * (cdef.from_xyz[2] + cdef.to_xyz[2]),
                    ],
                    dtype=np.float64,
                )
            t_c = orig - R_c @ orig
            return (R_b @ R_c, R_b @ t_c + t_b)
        return (R_b, t_b)

    def build(self, out_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        """Compile geometry, pack per-role UVs, shade world-space Oklab atlas, and emit .bbmodel dict."""
        bone_xforms = self._compute_bone_rest_transforms()

        # 1. Precompute world transforms and continuous surface_group Y bounds
        cube_xforms: List[Tuple[np.ndarray, np.ndarray]] = []
        group_y_min: Dict[str, float] = {}
        group_y_max: Dict[str, float] = {}

        for cdef in self._cubes:
            R_w, t_w = self._cube_world_transform(cdef, bone_xforms)
            cube_xforms.append((R_w, t_w))
            inf = cdef.inflate
            xs = (cdef.from_xyz[0] - inf, cdef.to_xyz[0] + inf)
            ys = (cdef.from_xyz[1] - inf, cdef.to_xyz[1] + inf)
            zs = (cdef.from_xyz[2] - inf, cdef.to_xyz[2] + inf)
            corners = np.array(
                [[x, y, z] for x in xs for y in ys for z in zs],
                dtype=np.float64,
            )
            w_pts = (corners @ R_w.T) + t_w[None, :]
            y_lo = float(w_pts[:, 1].min())
            y_hi = float(w_pts[:, 1].max())
            sg = cdef.surface_group
            group_y_min[sg] = min(group_y_min.get(sg, y_lo), y_lo)
            group_y_max[sg] = max(group_y_max.get(sg, y_hi), y_hi)

        # 2. Collect UV patch requests per visible face
        patches: List[_UVPatchReq] = []
        cube_face_patch: Dict[Tuple[int, str], Tuple[_UVPatchReq, bool]] = {}

        for c_idx, cdef in enumerate(self._cubes):
            dx = abs(cdef.to_xyz[0] - cdef.from_xyz[0]) + 2.0 * abs(cdef.inflate)
            dy = abs(cdef.to_xyz[1] - cdef.from_xyz[1]) + 2.0 * abs(cdef.inflate)
            dz = abs(cdef.to_xyz[2] - cdef.from_xyz[2]) + 2.0 * abs(cdef.inflate)

            if cdef.is_alpha_plane:
                primary_f, back_f = _active_plane_faces(cdef.plane_axis)
                vw, vh = _face_voxel_uv_dims(primary_f, dx, dy, dz)
                td = _role_texel_density(cdef.role, primary_f, cdef.face_style, True, cdef.td_override, self.default_td)
                pw = max(2, int(round(vw * td)))
                ph = max(2, int(round(vh * td)))
                req = _UVPatchReq(patch_id=f"{c_idx}:{primary_f}", cube_idx=c_idx, face_name=primary_f, pw=pw, ph=ph)
                patches.append(req)
                cube_face_patch[(c_idx, primary_f)] = (req, False)
                # Mirror back face horizontally onto the same UV rect so both sides align cleanly
                cube_face_patch[(c_idx, back_f)] = (req, True)
            else:
                for fn in FACE_NAMES:
                    vw, vh = _face_voxel_uv_dims(fn, dx, dy, dz)
                    if vw < 1e-4 or vh < 1e-4:
                        continue
                    td = _role_texel_density(cdef.role, fn, cdef.face_style, False, cdef.td_override, self.default_td)
                    pw = max(2, int(round(vw * td)))
                    ph = max(2, int(round(vh * td)))
                    if cdef.face_style is not None and fn == "north":
                        pw = max(24, pw)
                        ph = max(24, ph)
                    req = _UVPatchReq(patch_id=f"{c_idx}:{fn}", cube_idx=c_idx, face_name=fn, pw=pw, ph=ph)
                    patches.append(req)
                    cube_face_patch[(c_idx, fn)] = (req, False)

        # 3. Pack non-overlapping UVs onto compact power-of-2 atlas
        atlas_w, atlas_h = _pack_skyline_rects(patches, pad=1, candidate_sizes=(128, 256, 512, 1024))
        diffuse = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
        any_emissive = False

        # 4. Paint every packed patch in continuous world-space Oklab or master face/wing painter
        for req in patches:
            cdef = self._cubes[req.cube_idx]
            R_w, t_w = cube_xforms[req.cube_idx]
            pw, ph = req.pw, req.ph

            patch_em: Optional[np.ndarray] = None
            if cdef.face_style is not None and req.face_name == "north":
                mat_spec = resolve_material_spec(cdef.material)
                f_kw = dict(cdef.face_kwargs)
                if "base_rgb" not in f_kw and cdef.material not in ("smooth_skin", None):
                    f_kw["base_rgb"] = mat_spec["base_rgb"]
                patch_rgba, patch_em = paint_master_face(pw, ph, style=cdef.face_style, **f_kw)
            elif cdef.wing_style is not None and cdef.is_alpha_plane:
                w_kw = dict(cdef.wing_kwargs)
                patch_rgba, patch_em = paint_master_wing_sheet(
                    pw, ph, style=cdef.wing_style, side=cdef.wing_side, **w_kw
                )
            else:
                inf = cdef.inflate
                x0 = cdef.from_xyz[0] - inf
                x1 = cdef.to_xyz[0] + inf
                y0 = cdef.from_xyz[1] - inf
                y1 = cdef.to_xyz[1] + inf
                z0 = cdef.from_xyz[2] - inf
                z1 = cdef.to_xyz[2] + inf

                tl, bl, br, tr = obr._face_corners_ccw(req.face_name, x0, y0, z0, x1, y1, z1)
                p_tl = np.array(tl, dtype=np.float64)
                p_bl = np.array(bl, dtype=np.float64)
                p_tr = np.array(tr, dtype=np.float64)

                # Bilinear texel centers (u along TL->TR, v along TL->BL)
                us = (np.arange(pw, dtype=np.float64) + 0.5) / float(pw)
                vs = (np.arange(ph, dtype=np.float64) + 0.5) / float(ph)
                u_g, v_g = np.meshgrid(us, vs)
                du = p_tr - p_tl
                dv = p_bl - p_tl
                local_pts = p_tl[None, None, :] + u_g[:, :, None] * du[None, None, :] + v_g[:, :, None] * dv[None, None, :]
                world_pts = np.einsum("ij,hwj->hwi", R_w, local_pts) + t_w[None, None, :]

                w_norm = R_w @ _LOCAL_FACE_NORMALS[req.face_name]
                sg = cdef.surface_group
                y_b = (group_y_min.get(sg, 0.0), group_y_max.get(sg, 24.0))
                rgb_grid = _shade_world_grid(
                    world_pts[:, :, 0],
                    world_pts[:, :, 1],
                    world_pts[:, :, 2],
                    (float(w_norm[0]), float(w_norm[1]), float(w_norm[2])),
                    cdef.material,
                    group_y_bounds=y_b,
                    ao_zones=self._ao_creases,
                    surface_group=sg,
                )
                alpha_grid = np.full((ph, pw, 1), 255, dtype=np.uint8)

                # Optional outer hair/helmet shell cutout on front north face
                cut_mode = cdef.cutout_style
                if cut_mode is None and cdef.bang_cutout:
                    cut_mode = "anime_bangs"
                if cut_mode and req.face_name == "north":
                    cm_low = str(cut_mode).strip().lower()
                    if cm_low == "kabuto_open_face":
                        # Curved obsidian-iron helmet brow rim with unobstructed open face window
                        v_brow = 0.21 - 0.03 * np.cos((u_g - 0.5) * math.pi * 2.0)
                        side_rim = ((u_g < 0.085) | (u_g > 0.915)) & (v_g <= 0.44)
                        keep = (v_g <= v_brow) | side_rim
                    else:
                        # Sculpted parted wispy anime bangs framing forehead cleanly above eyes + cheek locks
                        u_edge = np.minimum(u_g, 1.0 - u_g)
                        # Sweeping center-parted bangs with 3 delicate tapered tips staying strictly above v=0.36
                        center_wisp = 0.08 * np.exp(-np.square((u_g - 0.50) / 0.055))
                        mid_arch = 0.055 * np.exp(-np.square((u_edge - 0.28) / 0.09))
                        side_sweep = 0.095 * np.exp(-np.square((u_edge - 0.12) / 0.09))
                        v_bang = 0.24 + center_wisp - mid_arch + side_sweep
                        side_w = 0.135 * np.clip(1.0 - np.maximum(0.0, v_g - 0.26) / 0.54, 0.0, 1.0)
                        side_lock = (u_edge <= side_w) & (v_g <= 0.78)
                        keep = (v_g <= v_bang) | side_lock
                    alpha_grid[:, :, 0] = np.where(keep, 255, 0).astype(np.uint8)
                    rgb_grid[~keep] = 0

                patch_rgba = np.concatenate([rgb_grid, alpha_grid], axis=-1)
                if cdef.emissive:
                    patch_em = patch_rgba.copy()

            # Optional per-face custom overlay painter (works on both solid faces and 0.0v alpha planes)
            painter_fn = cdef.custom_face_painters.get(req.face_name) or cdef.custom_face_painters.get("*")
            if callable(painter_fn):
                p_out = painter_fn(pw, ph, patch_rgba)
                if isinstance(p_out, tuple) and len(p_out) == 2:
                    patch_rgba, custom_em = p_out
                    if custom_em is not None:
                        patch_em = custom_em
                else:
                    patch_rgba = p_out

            diffuse[req.v : req.v + ph, req.u : req.u + pw, :] = patch_rgba
            if patch_em is not None and np.any(patch_em[:, :, 3] > 0):
                emissive_atlas[req.v : req.v + ph, req.u : req.u + pw, :] = patch_em
                any_emissive = True

        # 5. Assemble Blockbench 4.10 elements, outliner, textures, and animations
        elements: List[Dict[str, Any]] = []
        bone_elem_uuids: Dict[str, List[str]] = {b: [] for b in self._bone_order}

        for c_idx, cdef in enumerate(self._cubes):
            faces_dict: Dict[str, Dict[str, Any]] = {}
            for fn in FACE_NAMES:
                entry = cube_face_patch.get((c_idx, fn))
                if entry is None:
                    faces_dict[fn] = {"uv": [0, 0, 0, 0], "texture": None}
                else:
                    req, flip_h = entry
                    if flip_h:
                        uv = [req.u + req.pw, req.v, req.u, req.v + req.ph]
                    else:
                        uv = [req.u, req.v, req.u + req.pw, req.v + req.ph]
                    faces_dict[fn] = {"uv": uv, "texture": 0}

            if cdef.origin is not None:
                c_orig = [round(cdef.origin[0], 4), round(cdef.origin[1], 4), round(cdef.origin[2], 4)]
            else:
                c_orig = [
                    round(0.5 * (cdef.from_xyz[0] + cdef.to_xyz[0]), 4),
                    round(0.5 * (cdef.from_xyz[1] + cdef.to_xyz[1]), 4),
                    round(0.5 * (cdef.from_xyz[2] + cdef.to_xyz[2]), 4),
                ]

            el_dict: Dict[str, Any] = {
                "name": cdef.name,
                "box_uv": False,
                "rescale": False,
                "locked": False,
                "from": [round(v, 4) for v in cdef.from_xyz],
                "to": [round(v, 4) for v in cdef.to_xyz],
                "inflate": round(cdef.inflate, 4),
                "origin": c_orig,
                "rotation": [round(v, 4) for v in cdef.rotation],
                "color": 0,
                "uuid": cdef.uuid,
                "type": "cube",
                "faces": faces_dict,
            }
            elements.append(el_dict)
            bone_elem_uuids[cdef.bone].append(cdef.uuid)

        child_bones: Dict[Optional[str], List[str]] = {None: []}
        for bname in self._bone_order:
            child_bones[bname] = []
        for bname in self._bone_order:
            parent_b = self._bones[bname].parent
            child_bones.setdefault(parent_b, []).append(bname)

        def _build_outliner_node(bname: str) -> Dict[str, Any]:
            bdef = self._bones[bname]
            children: List[Any] = list(bone_elem_uuids.get(bname, []))
            for cb in child_bones.get(bname, []):
                children.append(_build_outliner_node(cb))
            return {
                "name": bdef.name,
                "origin": [round(v, 4) for v in bdef.origin],
                "rotation": [round(v, 4) for v in bdef.rotation],
                "color": 0,
                "uuid": bdef.uuid,
                "export": True,
                "mirror_uv": False,
                "isOpen": True,
                "locked": False,
                "visibility": True,
                "autouv": 0,
                "children": children,
            }

        outliner = [_build_outliner_node(rb) for rb in child_bones.get(None, [])]

        textures: List[Dict[str, Any]] = [
            {
                "path": f"{self.name}.png",
                "name": f"{self.name}.png",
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
                "uuid": _det_uuid(f"{self.name}:tex:0"),
                "source": _encode_png_data_uri(diffuse),
            }
        ]
        if any_emissive:
            textures.append(
                {
                    "path": f"{self.name}_e.png",
                    "name": f"{self.name}_e.png",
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
                    "uuid": _det_uuid(f"{self.name}:tex:1"),
                    "source": _encode_png_data_uri(emissive_atlas),
                }
            )

        bbmodel: Dict[str, Any] = {
            "meta": {
                "format_version": self.format_version,
                "model_format": "free",
                "box_uv": False,
            },
            "name": self.name,
            "model_identifier": self.name,
            "visible_box": [1, 1, 0],
            "variable_placeholders": "",
            "variable_placeholder_buttons": [],
            "timeline_setups": [],
            "unhandled_root_fields": {},
            "resolution": {"width": atlas_w, "height": atlas_h},
            "elements": elements,
            "outliner": outliner,
            "textures": textures,
            "animations": self._animations,
        }

        if out_path is not None:
            dest = Path(out_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(bbmodel, indent=2), encoding="utf-8")

        return bbmodel


# ---------------------------------------------------------------------------
# 6. Macro Close-Up Part Renderer (6-Panel Static + Animated Sheet)
# ---------------------------------------------------------------------------


def _collect_focus_bone_indices(
    model: obr.LoadedModel,
    focus_bones: Optional[Sequence[str]],
) -> Set[int]:
    """Return bone indices matching focus_bones (plus all descendants), or all visible structural bones."""
    if not focus_bones:
        return {
            i
            for i, b in enumerate(model.bones)
            if i > 0 and b.visible and not obr._is_vfx_framing_bone(b.name)
        }

    targets = [s.strip().lower() for s in focus_bones if str(s).strip()]
    matched: Set[int] = set()
    for i, b in enumerate(model.bones):
        if i == 0:
            continue
        low = b.name.strip().lower()
        if any(t == low or t in low for t in targets):
            matched.add(i)

    # Expand to all descendants of matched bones
    changed = True
    while changed:
        changed = False
        for i, b in enumerate(model.bones):
            if i not in matched and b.parent_idx in matched:
                matched.add(i)
                changed = True

    if not matched:
        return {
            i
            for i, b in enumerate(model.bones)
            if i > 0 and b.visible and not obr._is_vfx_framing_bone(b.name)
        }
    return matched


def _compute_tight_macro_framing(
    model: obr.LoadedModel,
    mesh: obr.CompiledMesh,
    focus_bone_indices: Set[int],
    clip: Optional[obr.AnimationClip],
    sample_times: Sequence[float],
    views_yaw_pitch: Sequence[Tuple[float, float]],
    fov_deg: float = 30.0,
    fill_ratio: float = 0.78,
) -> obr.FramingSpec:
    """Compute a tight FramingSpec around focus_bone_indices so the part fills ~78% of each panel."""
    focus_mask = (
        np.array([int(bi) in focus_bone_indices for bi in mesh.quad_bone_idx], dtype=bool)
        if mesh.num_quads > 0
        else np.zeros((0,), dtype=bool)
    )
    if not np.any(focus_mask):
        focus_mask = np.ones((mesh.num_quads,), dtype=bool)

    pts_list: List[np.ndarray] = []
    rest_bmin = np.array([-4.0, 0.0, -4.0], dtype=np.float64)
    rest_bmax = np.array([4.0, 8.0, 4.0], dtype=np.float64)

    for idx_t, t_val in enumerate(sample_times):
        w_mats, a_mask = obr.evaluate_bone_matrices(model, clip if idx_t > 0 else None, t_val)
        w_verts, q_active = obr.skin_mesh_vertices(mesh, w_mats, a_mask)
        sel = q_active & focus_mask
        if not np.any(sel):
            sel = q_active
        if not np.any(sel):
            continue
        pts = w_verts[sel].reshape(-1, 3)
        pts_list.append(pts)
        if idx_t == 0:
            rest_bmin = pts.min(axis=0)
            rest_bmax = pts.max(axis=0)

    if not pts_list:
        center = np.array([0.0, 4.0, 0.0], dtype=np.float64)
        return obr.FramingSpec(
            target=center,
            distance=24.0,
            fov_deg=fov_deg,
            floor_y=0.0,
            shadow_rx=4.0,
            shadow_rz=4.0,
            grid_step=4.0,
        )

    rest_pts = pts_list[0]
    center = 0.5 * (rest_bmin + rest_bmax)
    ext = np.maximum(rest_bmax - rest_bmin, 0.5)
    tan_half = math.tan(math.radians(fov_deg * 0.5))
    denom = max(0.15, float(fill_ratio) * tan_half)

    req_dists: List[float] = []
    for pts in pts_list:
        rel = pts - center[None, :]
        for yaw_d, pitch_d in views_yaw_pitch:
            _, right, up, forward = obr._build_camera_basis(center, yaw_d, pitch_d, 100.0)
            cx = np.abs(rel @ right)
            cy = np.abs(rel @ up)
            cz = rel @ forward
            rx = (cx / denom) - cz
            ry = (cy / denom) - cz
            req_dists.append(float(max(rx.max(), ry.max())))

    distance = max(float(np.linalg.norm(ext)) * 0.55, max(req_dists) if req_dists else 18.0)
    floor_y = float(rest_bmin[1]) - max(0.2, float(ext[1]) * 0.04)
    return obr.FramingSpec(
        target=center,
        distance=distance,
        fov_deg=fov_deg,
        floor_y=floor_y,
        shadow_rx=max(1.5, float(ext[0]) * 0.55),
        shadow_rz=max(1.5, float(ext[2]) * 0.55),
        grid_step=max(2.0, float(max(ext[0], ext[2])) * 0.25),
    )


def render_macro_part_sheet(
    bbmodel: Union[Mapping[str, Any], str, Path],
    out_png: Union[str, Path],
    focus_bones: Optional[Sequence[str]] = None,
    views: Optional[Sequence[Tuple[str, float, float]]] = None,
    anim_clip: Optional[str] = None,
    size: int = 480,
    backdrop: str = "auto",
    fill_ratio: float = 0.78,
) -> Dict[str, Any]:
    """Render a 6-panel (2x3) macro inspection contact sheet with ~78% frame fill.

    Row 1: Static multi-angle sculpt inspection (Front, Hero 3/4, Side Profile by default).
    Row 2: 3 animated frames (25%, 55%, 85% of clip) or 3 alternate macro views if static.
    """
    tmp_file: Optional[Path] = None
    try:
        if isinstance(bbmodel, Mapping):
            with tempfile.NamedTemporaryFile(mode="w", suffix=".bbmodel", delete=False, encoding="utf-8") as tf:
                json.dump(bbmodel, tf)
                tmp_file = Path(tf.name)
            model = obr.load_model(tmp_file)
        else:
            model = obr.load_model(bbmodel)

        mesh = obr.compile_model_mesh(model)
        clip = obr._resolve_clip(model, anim_clip)
        resolved_bg = obr.resolve_studio_backdrop(model, backdrop)

        row1_views: List[Tuple[str, float, float]] = (
            list(views)[:3]
            if views and len(views) >= 3
            else [
                ("Front (0 deg)", 0.0, 6.0),
                ("Hero 3/4 (28 deg)", 28.0, 12.0),
                ("Side Profile (68 deg)", 68.0, 10.0),
            ]
        )

        has_anim = clip is not None and clip.length > 1e-4
        if has_anim and clip is not None:
            anim_times = [clip.length * 0.25, clip.length * 0.55, clip.length * 0.85]
            row2_specs: List[Tuple[str, Optional[obr.AnimationClip], float, float, float]] = [
                (f"{clip.name} 25% (t={anim_times[0]:.2f}s)", clip, anim_times[0], 22.0, 11.0),
                (f"{clip.name} 55% (t={anim_times[1]:.2f}s)", clip, anim_times[1], 22.0, 11.0),
                (f"{clip.name} 85% (t={anim_times[2]:.2f}s)", clip, anim_times[2], 22.0, 11.0),
            ]
            sample_times = [0.0] + anim_times
        else:
            row2_specs = [
                ("Opposite 3/4 (-30 deg)", None, 0.0, -30.0, 12.0),
                ("Back 3/4 (150 deg)", None, 0.0, 150.0, 14.0),
                ("High 3/4 (22 deg)", None, 0.0, 22.0, 38.0),
            ]
            sample_times = [0.0]

        all_yp = [(v[1], v[2]) for v in row1_views] + [(s[3], s[4]) for s in row2_specs]
        focus_idx = _collect_focus_bone_indices(model, focus_bones)
        framing = _compute_tight_macro_framing(
            model,
            mesh,
            focus_idx,
            clip,
            sample_times=sample_times,
            views_yaw_pitch=all_yp,
            fov_deg=30.0,
            fill_ratio=fill_ratio,
        )

        panel_sz = max(128, int(size))
        rasterizer = obr.StudioRasterizer(panel_sz, backdrop=resolved_bg)

        panels: List[Tuple[str, np.ndarray]] = []
        for label, yaw_d, pitch_d in row1_views:
            img_arr = rasterizer.render_frame(model, mesh, None, 0.0, yaw_d, pitch_d, framing)
            panels.append((label, img_arr))
        for label, c_obj, t_val, yaw_d, pitch_d in row2_specs:
            img_arr = rasterizer.render_frame(model, mesh, c_obj, t_val, yaw_d, pitch_d, framing)
            panels.append((label, img_arr))

        # Composite onto crisp White Bento sheet (#FFFFFF cards on #F4F4F6 background, 1px borders)
        gap = 12
        label_h = 26
        header_h = 34
        cell_w = panel_sz
        cell_h = panel_sz + label_h
        sheet_w = gap * 4 + cell_w * 3
        sheet_h = header_h + gap * 3 + cell_h * 2

        canvas = Image.new("RGB", (sheet_w, sheet_h), (244, 244, 246))
        draw = ImageDraw.Draw(canvas)

        focus_txt = ",".join(focus_bones) if focus_bones else "full_part"
        title_txt = f"Macro Part Sheet: {model.name} | focus={focus_txt} | backdrop={resolved_bg}"
        draw.text((gap, 10), title_txt, fill=(17, 17, 17))

        for idx_p, (lbl, arr) in enumerate(panels):
            row = idx_p // 3
            col = idx_p % 3
            x0 = gap + col * (cell_w + gap)
            y0 = header_h + gap + row * (cell_h + gap)
            # White Bento card frame
            draw.rectangle([x0 - 1, y0 - 1, x0 + cell_w, y0 + cell_h], fill=(255, 255, 255), outline=(216, 218, 224))
            draw.text((x0 + 8, y0 + 6), lbl, fill=(34, 34, 34))
            canvas.paste(Image.fromarray(arr, mode="RGB"), (x0, y0 + label_h))

        out_p = Path(out_png)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_p, format="PNG", optimize=True)

        return {
            "model": model.name,
            "out_png": str(out_p),
            "sheet_size": [sheet_w, sheet_h],
            "panel_size": panel_sz,
            "backdrop": resolved_bg,
            "focus_bones": list(focus_bones) if focus_bones else None,
            "clip": clip.name if clip else None,
            "panel_labels": [p[0] for p in panels],
            "framing_distance": round(float(framing.distance), 3),
        }
    finally:
        if tmp_file is not None and tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# 7. Anti-Cube-Jamming & Smooth-Skin Forensic Auditor (Judge v8.0 Core)
# ---------------------------------------------------------------------------


def _is_hitbox_name(name: str) -> bool:
    low = name.strip().lower()
    if not low:
        return False
    return any(tok in low for tok in _HITBOX_TOKENS) or oc._is_hitbox_name(low)


def _is_vfx_name(name: str) -> bool:
    low = name.strip().lower()
    if not low:
        return False
    return any(tok in low for tok in _VFX_TOKENS)


def _is_head_face_cube(cube_name: str, bone_name: str) -> bool:
    cl = cube_name.strip().lower()
    bl = bone_name.strip().lower()
    if not (any(t in cl for t in _HEAD_INCLUDE_TOKENS) or any(t in bl for t in _HEAD_INCLUDE_TOKENS)):
        return False
    # Exclude hair shells, hats, ears, horns, jaw, and floating eye tiles
    if any(t in cl for t in _HEAD_EXCLUDE_TOKENS):
        return False
    if any(t in bl for t in ("hair", "hat", "horn", "ear", "jaw", "crown", "halo", "eye", "brow", "mane")):
        return False
    return True


def _is_wing_cube(cube_name: str, bone_name: str) -> bool:
    cl = cube_name.strip().lower()
    bl = bone_name.strip().lower()
    return any(t in cl for t in _WING_TOKENS) or any(t in bl for t in _WING_TOKENS)


def _decode_embedded_diffuse_textures(bb: Mapping[str, Any]) -> Tuple[Dict[str, np.ndarray], Dict[str, Tuple[float, float]]]:
    """Decode all non-emissive embedded base64 PNG textures in a .bbmodel dict."""
    res = bb.get("resolution") if isinstance(bb.get("resolution"), Mapping) else {}
    res_w = float(res.get("width") or 16.0)
    res_h = float(res.get("height") or 16.0)

    tex_by_key: Dict[str, np.ndarray] = {}
    uv_scale_by_key: Dict[str, Tuple[float, float]] = {}

    for idx, tex in enumerate(bb.get("textures") or []):
        if not isinstance(tex, Mapping):
            continue
        tname = str(tex.get("name") or f"tex_{idx}").lower()
        rmode = str(tex.get("render_mode") or "").lower()
        if rmode == "emissive" or tname.endswith("_e.png") or tname.endswith("_emissive.png"):
            continue
        src = str(tex.get("source") or "")
        if "base64," not in src:
            continue
        try:
            raw_b = base64.b64decode(src.split("base64,", 1)[1])
            arr = np.asarray(Image.open(io.BytesIO(raw_b)).convert("RGBA"), dtype=np.uint8)
        except Exception:
            continue

        uv_w = float(tex.get("uv_width") or res_w or arr.shape[1])
        uv_h = float(tex.get("uv_height") or res_h or arr.shape[0])
        keys = [str(idx)]
        if tex.get("id") is not None:
            keys.append(str(tex["id"]))
        if tex.get("uuid") is not None:
            keys.append(str(tex["uuid"]))
        for k in keys:
            tex_by_key[k] = arr
            uv_scale_by_key[k] = (uv_w, uv_h)

    return tex_by_key, uv_scale_by_key


def _axis_alignment_score(axes_a: np.ndarray, axes_b: np.ndarray) -> float:
    """Return min over i of max_j |dot(A_i, B_j)| in [0, 1]; 1.0 means cardinal-aligned."""
    M = np.abs(axes_a.T @ axes_b)
    return float(np.min(np.max(M, axis=1)))


def _is_concentric_inflate_shell_pair(a: oc.OBB, b: oc.OBB) -> bool:
    """Return True when one OBB cleanly wraps the other as a full or cuff concentric inflate shell."""
    if _axis_alignment_score(a.axes, b.axes) < 0.985:
        return False

    center_dist = float(np.linalg.norm(a.center - b.center))
    dims_a = np.sort(a.half_extents * 2.0)
    dims_b = np.sort(b.half_extents * 2.0)

    if center_dist <= 0.35:
        a_wraps_b = bool(np.all(dims_a >= dims_b - 1e-4) and int(np.sum(dims_a >= dims_b + 0.06)) >= 2)
        b_wraps_a = bool(np.all(dims_b >= dims_a - 1e-4) and int(np.sum(dims_b >= dims_a + 0.06)) >= 2)
        if a_wraps_b or b_wraps_a:
            return True
        if abs(a.inflate - b.inflate) >= 0.05:
            return True

    # Partial-height concentric inflate cuff/cuirass shell (e.g. chestplate over torso, cuff over forearm):
    # one cube has explicit inflate > 0.05, wraps the core on 2 cross-section axes, and spans within the 3rd axis.
    for shell, core in ((a, b), (b, a)):
        if shell.inflate <= 0.05 or shell.inflate <= core.inflate + 0.04:
            continue
        # Express shell center and extents in core's local axis frame
        rel_c = core.axes.T @ (shell.center - core.center)
        # Map shell half_extents onto core axes (axes are aligned >= 0.985)
        rot_abs = np.abs(core.axes.T @ shell.axes)
        shell_ext_in_core = rot_abs @ shell.half_extents
        core_ext = core.half_extents

        wrapped_axes = 0
        contained_axis = 0
        for ax_i in range(3):
            c_diff = abs(float(rel_c[ax_i]))
            s_e = float(shell_ext_in_core[ax_i])
            k_e = float(core_ext[ax_i])
            if c_diff <= 0.35 and s_e >= k_e + 0.04:
                wrapped_axes += 1
            elif (
                float(rel_c[ax_i]) - s_e >= -k_e - shell.inflate - 0.15
                and float(rel_c[ax_i]) + s_e <= k_e + shell.inflate + 0.15
            ):
                contained_axis += 1
        if wrapped_axes >= 2 and (wrapped_axes + contained_axis) == 3:
            return True

    return False


def _is_parent_child_bone_pair(
    bone_a: str,
    bone_b: str,
    bone_parent: Mapping[str, str],
    solid_bones: Set[str],
) -> Optional[Tuple[str, str]]:
    """Return (parent_bone, child_bone) if a/b are adjacent structural parent-child bones."""
    if not bone_a or not bone_b or bone_a == bone_b:
        return None

    def _eff_parent(bid: str) -> str:
        cur = bone_parent.get(bid, "")
        hops = 0
        while cur and cur not in solid_bones and hops < 2:
            cur = bone_parent.get(cur, "")
            hops += 1
        return cur if cur in solid_bones else ""

    if _eff_parent(bone_b) == bone_a:
        return (bone_a, bone_b)
    if _eff_parent(bone_a) == bone_b:
        return (bone_b, bone_a)
    return None


def _is_narrower_inner_joint_plug(
    a: oc.OBB,
    b: oc.OBB,
    bone_parent: Mapping[str, str],
    solid_bones: Set[str],
) -> bool:
    """Return True when child cube is a narrower hidden inner joint plug tucked inside parent."""
    rel = _is_parent_child_bone_pair(a.bone_uuid, b.bone_uuid, bone_parent, solid_bones)
    if rel is None:
        return False
    parent_b, _child_b = rel
    parent_obb = a if a.bone_uuid == parent_b else b
    child_obb = b if a.bone_uuid == parent_b else a
    p_dims = np.sort(parent_obb.half_extents * 2.0)
    c_dims = np.sort(child_obb.half_extents * 2.0)
    return float(c_dims[0]) <= float(p_dims[0]) - 0.35 + 1e-6


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def audit_clean_topology_and_skin(
    bb_or_path: Union[Mapping[str, Any], str, Path],
) -> Dict[str, Any]:
    """Run Wave v9.0 anti-cube-jamming and R10 smooth-skin forensic audit on a .bbmodel."""
    if isinstance(bb_or_path, (str, Path)):
        bb = json.loads(Path(bb_or_path).read_text(encoding="utf-8"))
    else:
        bb = bb_or_path

    obbs_all, _meta, bone_parent, bone_names = oc._extract_obbs_and_hierarchy_from_bbmodel(
        bb, include_hidden=False
    )

    # Filter out hitbox and VFX cubes
    struct_obbs: List[oc.OBB] = []
    solid_obbs: List[oc.OBB] = []
    thin_obbs: List[oc.OBB] = []

    for o in obbs_all:
        if _is_hitbox_name(o.name) or _is_hitbox_name(o.bone_name):
            continue
        if _is_vfx_name(o.name) or _is_vfx_name(o.bone_name):
            continue
        struct_obbs.append(o)
        min_dim = float(np.min(o.half_extents) * 2.0)
        if min_dim <= oc.THIN_PLANE_MAX_THICKNESS_VOXELS + 1e-6:
            thin_obbs.append(o)
        else:
            solid_obbs.append(o)

    n_struct = len(struct_obbs)
    n_solid = len(solid_obbs)
    solid_bones = {o.bone_uuid for o in solid_obbs if o.bone_uuid}

    rotated_solid_cnt = sum(1 for o in solid_obbs if o.rotated)
    rotated_solid_cube_pct = round(100.0 * rotated_solid_cnt / max(1, n_solid), 2)
    inflate_shell_cnt = sum(1 for o in struct_obbs if abs(o.inflate) > 0.05)
    inflate_shell_pct = round(100.0 * inflate_shell_cnt / max(1, n_struct), 2)

    # 1. Exterior cube jamming pairs (OBB SAT penetration > 0.25v, excluding inflate shells & joint plugs)
    jam_pairs = 0
    jam_examples: List[Dict[str, Any]] = []
    if n_solid >= 2:
        cand_pairs = oc._broadphase_candidate_pairs(solid_obbs, margin=0.0)
        for i, j in cand_pairs:
            a = solid_obbs[i]
            b = solid_obbs[j]
            pen = float(oc._sat_penetration_depth(a, b))
            if pen <= 0.25:
                continue
            if _is_concentric_inflate_shell_pair(a, b):
                continue
            if _is_narrower_inner_joint_plug(a, b, bone_parent, solid_bones):
                continue

            align = _axis_alignment_score(a.axes, b.axes)
            is_oblique = (align < 0.985) or a.rotated or b.rotated
            is_same_bone = bool(a.bone_uuid and a.bone_uuid == b.bone_uuid)
            if is_oblique or is_same_bone:
                jam_pairs += 1
                if len(jam_examples) < 12:
                    jam_examples.append(
                        {
                            "cube_a": a.name,
                            "cube_b": b.name,
                            "bone_a": a.bone_name,
                            "bone_b": b.bone_name,
                            "penetration_v": round(pen, 3),
                            "oblique": bool(is_oblique),
                            "same_bone": bool(is_same_bone),
                        }
                    )

    jam_per_cube = round(float(jam_pairs) / max(1, n_solid), 4)

    # 2. Wing 0.0v alpha-cutout area ratio
    wing_total_area = 0.0
    wing_0v_area = 0.0
    wing_cube_count = 0
    for o in struct_obbs:
        if not _is_wing_cube(o.name, o.bone_name):
            continue
        wing_cube_count += 1
        dims = np.sort(o.half_extents * 2.0)
        is_0v = float(dims[0]) <= oc.THIN_PLANE_MAX_THICKNESS_VOXELS + 1e-6
        if is_0v:
            area = 2.0 * float(dims[1] * dims[2])
            wing_0v_area += area
            wing_total_area += area
        else:
            area = 2.0 * float(dims[0] * dims[1] + dims[1] * dims[2] + dims[0] * dims[2])
            wing_total_area += area

    has_wings = wing_cube_count > 0 and wing_total_area > 1e-4
    wing_0v_area_ratio: Optional[float] = (
        round(float(wing_0v_area / wing_total_area), 4) if has_wings else None
    )

    # 3. Texture skin smoothness & face UV resolution audit (exact R10 formulas)
    tex_map, uv_scale_map = _decode_embedded_diffuse_textures(bb)

    # Map element UUID -> owning bone name for head/face detection
    elem_to_bone_name: Dict[str, str] = {}
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {
        str(g["uuid"]): g
        for g in (bb.get("groups") or [])
        if isinstance(g, Mapping) and g.get("uuid")
    }

    def _walk_out(nodes: Any, bname: str, hidden: bool) -> None:
        if not isinstance(nodes, list):
            return
        for node in nodes:
            if isinstance(node, str):
                if node in groups_by_uuid:
                    g = groups_by_uuid[node]
                    g_hid = hidden or (g.get("visibility") is False) or (g.get("export") is False)
                    _walk_out(g.get("children") or [], str(g.get("name") or ""), g_hid)
                elif not hidden:
                    elem_to_bone_name[node] = bname
            elif isinstance(node, Mapping):
                g_hid = hidden or (node.get("visibility") is False) or (node.get("export") is False)
                _walk_out(node.get("children") or [], str(node.get("name") or ""), g_hid)

    _walk_out(bb.get("outliner") or [], "", False)

    # Pre-scan max UV extent per texture to reconcile pixel-space vs resolution-space UVs
    tex_max_uv: Dict[str, List[float]] = {}
    for el in bb.get("elements") or []:
        if not isinstance(el, Mapping):
            continue
        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        for f_dict in faces.values():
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

    # Precompute Oklab L for each decoded texture once
    tex_L_map: Dict[str, np.ndarray] = {}
    for tkey, arr in tex_map.items():
        L_img, _, _, _, _ = oc.srgb_u8_to_oklab_np(arr[:, :, :3])
        tex_L_map[tkey] = L_img.astype(np.float64)

    adj_dls: List[float] = []
    adj_weights: List[int] = []
    border_dls: List[float] = []
    hf_vars: List[float] = []
    hf_weights: List[int] = []
    patch_areas: List[float] = []
    dark_border_faces = 0
    checked_border_faces = 0
    seen_rects: Set[Tuple[str, int, int, int, int]] = set()

    head_face_dims: List[int] = []

    for el in bb.get("elements") or []:
        if not isinstance(el, Mapping):
            continue
        if el.get("visibility") is False or el.get("export") is False:
            continue
        if str(el.get("type") or "cube").lower() != "cube":
            continue
        el_name = str(el.get("name") or "")
        el_uid = str(el.get("uuid") or "")
        b_name = elem_to_bone_name.get(el_uid, "")
        if _is_hitbox_name(el_name) or _is_hitbox_name(b_name) or _is_vfx_name(el_name) or _is_vfx_name(b_name):
            continue

        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        is_head_cube = _is_head_face_cube(el_name, b_name)

        for fn, f_dict in faces.items():
            if not isinstance(f_dict, Mapping):
                continue
            tref = f_dict.get("texture")
            if tref is None or tref is False:
                continue
            tkey = str(tref)
            if tkey not in tex_map:
                continue
            uv = f_dict.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue

            arr = tex_map[tkey]
            th, tw = int(arr.shape[0]), int(arr.shape[1])
            uw, uh = uv_scale_map[tkey]
            sx = float(tw) / max(1.0, uw)
            sy = float(th) / max(1.0, uh)

            x0 = int(round(min(float(uv[0]), float(uv[2])) * sx))
            x1 = int(round(max(float(uv[0]), float(uv[2])) * sx))
            y0 = int(round(min(float(uv[1]), float(uv[3])) * sy))
            y1 = int(round(max(float(uv[1]), float(uv[3])) * sy))
            x0 = max(0, min(tw, x0))
            x1 = max(0, min(tw, x1))
            y0 = max(0, min(th, y0))
            y1 = max(0, min(th, y1))

            pw = x1 - x0
            ph = y1 - y0
            if pw < 2 or ph < 2:
                continue

            if is_head_cube and str(fn).lower() == "north":
                head_face_dims.append(min(pw, ph))

            patch_areas.append(float(pw * ph))
            rect_key = (tkey, x0, y0, x1, y1)
            if rect_key in seen_rects:
                continue
            seen_rects.add(rect_key)

            alpha_p = arr[y0:y1, x0:x1, 3]
            op = alpha_p >= 128
            op_cnt = int(op.sum())
            if op_cnt < 6:
                continue

            L_p = tex_L_map[tkey][y0:y1, x0:x1]

            # Skip high-contrast painted anime eye/face front patch from skin-noise average ONLY
            # if it is the main head front face AND other body/head faces exist; otherwise include all
            is_painted_face_front = is_head_cube and str(fn).lower() == "north" and pw >= 16 and ph >= 16

            if pw >= 3 and ph >= 3:
                h_ok = op[:, :-1] & op[:, 1:]
                v_ok = op[:-1, :] & op[1:, :]
                n_pairs = int(h_ok.sum()) + int(v_ok.sum())
                if n_pairs > 0 and not is_painted_face_front:
                    diff_sum = 0.0
                    if np.any(h_ok):
                        diff_sum += float(np.abs(L_p[:, 1:][h_ok] - L_p[:, :-1][h_ok]).sum())
                    if np.any(v_ok):
                        diff_sum += float(np.abs(L_p[1:, :][v_ok] - L_p[:-1, :][v_ok]).sum())
                    adj_dls.append(diff_sum / float(n_pairs))
                    adj_weights.append(n_pairs)

            if pw >= 4 and ph >= 4 and not is_painted_face_front:
                # 1px border vs interior Oklab L delta (catches per-cube dark bevel outlines)
                b_mask = np.zeros((ph, pw), dtype=bool)
                b_mask[0, :] = True
                b_mask[-1, :] = True
                b_mask[:, 0] = True
                b_mask[:, -1] = True
                b_op = b_mask & op
                i_op = (~b_mask) & op
                if int(b_op.sum()) >= 4 and int(i_op.sum()) >= 4:
                    b_delta = float(L_p[b_op].mean() - L_p[i_op].mean())
                    border_dls.append(b_delta)
                    checked_border_faces += 1
                    if b_delta < -0.035:
                        dark_border_faces += 1

                # High-frequency pixel noise: var(L_interior - blur3x3(L_interior)) * 1e4
                op_3x3 = (
                    op[:-2, :-2] & op[:-2, 1:-1] & op[:-2, 2:]
                    & op[1:-1, :-2] & op[1:-1, 1:-1] & op[1:-1, 2:]
                    & op[2:, :-2] & op[2:, 1:-1] & op[2:, 2:]
                )
                if int(op_3x3.sum()) >= 4:
                    blur3 = (
                        L_p[:-2, :-2] + L_p[:-2, 1:-1] + L_p[:-2, 2:]
                        + L_p[1:-1, :-2] + L_p[1:-1, 1:-1] + L_p[1:-1, 2:]
                        + L_p[2:, :-2] + L_p[2:, 1:-1] + L_p[2:, 2:]
                    ) / 9.0
                    resid = L_p[1:-1, 1:-1][op_3x3] - blur3[op_3x3]
                    hf_vars.append(float(np.var(resid) * 1e4))
                    hf_weights.append(int(op_3x3.sum()))

    # Fallback if model only had 1 painted face patch and zero other faces
    if not adj_dls and tex_map:
        for tkey, arr in tex_map.items():
            op = arr[:, :, 3] >= 128
            L_img = tex_L_map[tkey]
            h_ok = op[:, :-1] & op[:, 1:]
            v_ok = op[:-1, :] & op[1:, :]
            n_pairs = int(h_ok.sum()) + int(v_ok.sum())
            if n_pairs > 0:
                d_s = float(np.abs(L_img[:, 1:][h_ok] - L_img[:, :-1][h_ok]).sum()) + float(
                    np.abs(L_img[1:, :][v_ok] - L_img[:-1, :][v_ok]).sum()
                )
                adj_dls.append(d_s / float(n_pairs))
                adj_weights.append(n_pairs)

    if adj_dls and sum(adj_weights) > 0:
        skin_adj_dl = round(
            float(np.average(adj_dls, weights=adj_weights)),
            4,
        )
    else:
        skin_adj_dl = 0.0

    skin_border_dl = round(float(np.mean(border_dls)), 4) if border_dls else 0.0
    skin_border_dl_median = round(float(np.median(border_dls)), 4) if border_dls else 0.0
    dark_border_face_pct = round(100.0 * dark_border_faces / max(1, checked_border_faces), 2)
    skin_hf_noise_e4 = (
        round(float(np.average(hf_vars, weights=hf_weights)), 2)
        if (hf_vars and sum(hf_weights) > 0)
        else 0.0
    )
    skin_hf_noise_median_e4 = round(float(np.median(hf_vars)), 2) if hf_vars else 0.0
    median_uv_patch_area = round(float(np.median(patch_areas)), 2) if patch_areas else 0.0

    has_head = len(head_face_dims) > 0
    face_uv_px_min: Optional[int] = int(max(head_face_dims)) if has_head else None

    # 4. Compute composite clean_skin_score (0..100) across all 7 R10 axes
    # Active weights normalized to 100 so standalone heads or wings can cleanly score >= 90
    s_jam = _clamp01(1.0 - (jam_per_cube / 0.85))
    if jam_pairs == 0:
        s_jam = 1.0
    elif jam_per_cube > 0.25:
        s_jam = min(s_jam, _clamp01(0.75 - (jam_per_cube - 0.25) * 0.55))

    s_rot = 1.0 if rotated_solid_cube_pct <= 38.0 else _clamp01(1.0 - (rotated_solid_cube_pct - 38.0) / 48.0)
    s_adj = 1.0 if skin_adj_dl <= 0.028 else _clamp01(1.0 - (skin_adj_dl - 0.028) / 0.055)
    eff_bdr = max(abs(skin_border_dl), abs(skin_border_dl_median))
    s_bdr = 1.0 if eff_bdr <= 0.015 else _clamp01(1.0 - (eff_bdr - 0.015) / 0.065)
    s_hf = 1.0 if skin_hf_noise_e4 <= 18.0 else _clamp01(1.0 - (skin_hf_noise_e4 - 18.0) / 72.0)

    weighted_parts: List[Tuple[float, float]] = [
        (25.0, s_jam),
        (10.0, s_rot),
        (18.0, s_adj),
        (18.0, s_bdr),
        (15.0, s_hf),
    ]
    if has_head and face_uv_px_min is not None:
        s_face = 1.0 if face_uv_px_min >= 20 else _clamp01((face_uv_px_min - 6.0) / 14.0)
        weighted_parts.append((7.0, s_face))
    if has_wings and wing_0v_area_ratio is not None:
        s_wing = 1.0 if wing_0v_area_ratio >= 0.80 else _clamp01(wing_0v_area_ratio / 0.80)
        weighted_parts.append((7.0, s_wing))

    total_w = sum(w for w, _ in weighted_parts)
    clean_skin_score = round(
        100.0 * sum(w * s for w, s in weighted_parts) / max(1e-6, total_w),
        2,
    )

    return {
        "structural_cube_count": n_struct,
        "solid_cube_count": n_solid,
        "thin_plane_count": len(thin_obbs),
        "exterior_cube_jam_pairs": jam_pairs,
        "jam_per_cube": jam_per_cube,
        "jam_examples": jam_examples,
        "rotated_solid_cube_pct": rotated_solid_cube_pct,
        "inflate_shell_pct": inflate_shell_pct,
        "skin_adj_dl": skin_adj_dl,
        "skin_border_dl": skin_border_dl,
        "skin_border_dl_median": skin_border_dl_median,
        "dark_border_face_pct": dark_border_face_pct,
        "skin_hf_noise_e4": skin_hf_noise_e4,
        "skin_hf_noise_median_e4": skin_hf_noise_median_e4,
        "median_uv_patch_area": median_uv_patch_area,
        "has_head": has_head,
        "face_uv_px_min": face_uv_px_min,
        "has_wings": has_wings,
        "wing_0v_area_ratio": wing_0v_area_ratio,
        "clean_skin_score": clean_skin_score,
        "gates": {
            "passes_zero_jam_gate": bool(jam_pairs == 0),
            "passes_rotation_budget_gate": bool(rotated_solid_cube_pct <= 38.0),
            "passes_smooth_adj_dl_gate": bool(skin_adj_dl <= 0.028),
            "passes_zero_dark_border_gate": bool(abs(skin_border_dl) <= 0.015),
            "passes_low_hf_noise_gate": bool(skin_hf_noise_e4 <= 18.0),
            "passes_face_uv_gate": bool((not has_head) or (face_uv_px_min is not None and face_uv_px_min >= 20)),
            "passes_wing_0v_gate": bool((not has_wings) or (wing_0v_area_ratio is not None and wing_0v_area_ratio >= 0.80)),
        },
    }

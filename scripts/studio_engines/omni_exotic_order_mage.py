#!/usr/bin/env python3
"""Clean-Skin 3D weapon builder for Exotic: The Returned (Astral Archivist Staff).

Builds and stages `exotic_mage_astral_staff_3d` using CleanSkinAssembler:
  - Archivist staff crowned with a levitating blue geode prism and 0.0v astral rune rings
  - Articulated weapon rig (root -> weapon_handle -> weapon_guard -> astral_geode / astrolabe_gimbal
    plus 2-link secondary astral_ribbon_1 -> astral_ribbon_2 chain with 0.08s phase lag)
  - 100% 0.05s tick-snapped numeric catmullrom keyframes (0 Molang) across idle + 4-phase attack
"""

from __future__ import annotations

import argparse
import base64
import math
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_model_judge as omj
import omni_skin_shader as oss


SLUG = "exotic_mage_astral_staff_3d"
TITLE = "Astral Archivist Staff"

STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/weapons/exotic_mage_astral_staff_3d"
)
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)

# Requested palette RGB anchors and harmonious intermediate tones
PALETTE_PRIMARY: Tuple[int, int, int] = (90, 180, 255)
PALETTE_ACCENT: Tuple[int, int, int] = (210, 240, 255)
PALETTE_DARK: Tuple[int, int, int] = (34, 42, 66)

COLOR_DARK_METAL: Tuple[int, int, int] = (50, 62, 94)
COLOR_STEEL_MID: Tuple[int, int, int] = (94, 118, 156)
COLOR_SILVER_TRIM: Tuple[int, int, int] = (178, 214, 242)
COLOR_GRIP_WRAP: Tuple[int, int, int] = (56, 70, 108)
COLOR_GEODE_DEEP: Tuple[int, int, int] = (52, 134, 232)
COLOR_GEODE_CORE: Tuple[int, int, int] = (144, 214, 255)
COLOR_RIBBON_BODY: Tuple[int, int, int] = (64, 112, 184)


# ---------------------------------------------------------------------------
# 1. Shared Math, Material, and Keyframe Helpers
# ---------------------------------------------------------------------------


def _snap(t: float) -> float:
    """Snap a keyframe timestamp strictly to the 0.05s (20 TPS) Bedrock grid."""
    val = round(round(float(t) / 0.05) * 0.05, 2)
    return 0.0 if abs(val) < 1e-6 else val


def _mat(
    rgb: Tuple[int, int, int],
    style: str = "brushed_metal",
    subsurface: float = 0.0,
) -> Dict[str, Any]:
    return {
        "base_rgb": (int(rgb[0]), int(rgb[1]), int(rgb[2])),
        "style": str(style),
        "subsurface": float(subsurface),
    }


def _wave_track(
    length: float,
    step: float,
    amp_xyz: Tuple[float, float, float],
    base_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    phase_lag_sec: float = 0.0,
    cycles: float = 1.0,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Generate a closed-loop periodic sinusoidal track snapped to 0.05s ticks."""
    n_steps = max(4, int(round(length / step)))
    out: List[Tuple[float, Tuple[float, float, float]]] = []
    omega = 2.0 * math.pi * float(cycles) / float(length)
    for i in range(n_steps + 1):
        t = _snap(min(length, i * step))
        s = math.sin(omega * (t - phase_lag_sec))
        out.append(
            (
                t,
                (
                    round(base_xyz[0] + amp_xyz[0] * s, 3),
                    round(base_xyz[1] + amp_xyz[1] * s, 3),
                    round(base_xyz[2] + amp_xyz[2] * s, 3),
                ),
            )
        )
    return out


def _eval_piecewise_linear(
    samples: Sequence[Tuple[float, Tuple[float, float, float]]],
    t: float,
) -> Tuple[float, float, float]:
    """Evaluate a piecewise linear keyframe curve with clamped endpoints."""
    if not samples:
        return (0.0, 0.0, 0.0)
    if t <= samples[0][0]:
        return samples[0][1]
    if t >= samples[-1][0]:
        return samples[-1][1]
    for i in range(len(samples) - 1):
        t0, v0 = samples[i]
        t1, v1 = samples[i + 1]
        if t0 <= t <= t1:
            span = max(1e-6, t1 - t0)
            u = (t - t0) / span
            return (
                v0[0] + (v1[0] - v0[0]) * u,
                v0[1] + (v1[1] - v0[1]) * u,
                v0[2] + (v1[2] - v0[2]) * u,
            )
    return samples[-1][1]


def _sample_lagged_track(
    base_samples: Sequence[Tuple[float, Tuple[float, float, float]]],
    length: float,
    step: float,
    lag_sec: float,
    gain_xyz: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    offset_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Sample a continuous action curve at 0.05s ticks with exact lag_sec delay."""
    n_steps = max(4, int(round(length / step)))
    out: List[Tuple[float, Tuple[float, float, float]]] = []
    for i in range(n_steps + 1):
        t = _snap(min(length, i * step))
        vx, vy, vz = _eval_piecewise_linear(base_samples, t - lag_sec)
        out.append(
            (
                t,
                (
                    round(offset_xyz[0] + vx * gain_xyz[0], 3),
                    round(offset_xyz[1] + vy * gain_xyz[1], 3),
                    round(offset_xyz[2] + vz * gain_xyz[2], 3),
                ),
            )
        )
    return out


def _uv_grid(pw: int, ph: int) -> Tuple[np.ndarray, np.ndarray]:
    us = (np.arange(pw, dtype=np.float64) + 0.5) / float(max(1, pw))
    vs = (np.arange(ph, dtype=np.float64) + 0.5) / float(max(1, ph))
    return np.meshgrid(us, vs)


def _blank_rgba(pw: int, ph: int) -> np.ndarray:
    return np.zeros((ph, pw, 4), dtype=np.uint8)


def _set_color(
    arr: np.ndarray,
    mask: np.ndarray,
    rgb: Tuple[int, int, int],
    alpha: int = 255,
) -> None:
    arr[mask, 0] = int(rgb[0])
    arr[mask, 1] = int(rgb[1])
    arr[mask, 2] = int(rgb[2])
    arr[mask, 3] = int(alpha)


# ---------------------------------------------------------------------------
# 2. Custom Alpha-Cutout and Emissive Surface Painters
# ---------------------------------------------------------------------------


def _paint_astral_rune_ring(
    variant: str = "outer",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint concentric 0.0v astral rune rings with selective rune glow (low emissive area)."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (v - 0.5) * 2.0
        r = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        if variant == "outer":
            ring_outer = (r >= 0.84) & (r <= 0.94)
            ring_inner = (r >= 0.68) & (r <= 0.74)
            rune_band = (r >= 0.74) & (r <= 0.84)
            sector = np.floor(((ang + math.pi) / (2.0 * math.pi)) * 24.0).astype(np.int32)
            rune_glyph = rune_band & (sector % 3 == 0)
            cardinal = (r >= 0.62) & (r <= 0.97) & (np.abs(np.sin(ang * 4.0)) < 0.065)

            _set_color(rgba, ring_outer | ring_inner, COLOR_SILVER_TRIM)
            _set_color(rgba, rune_glyph, PALETTE_PRIMARY)
            _set_color(rgba, cardinal, PALETTE_ACCENT)

            # Restrict emissive mask strictly to glowing rune glyphs and cardinal nodes
            _set_color(em, rune_glyph, PALETTE_PRIMARY)
            _set_color(em, cardinal, PALETTE_ACCENT)

        elif variant == "inner":
            ring_main = (r >= 0.76) & (r <= 0.89)
            hex_a = np.cos(ang * 3.0) * r
            hex_b = np.cos((ang + math.pi / 3.0) * 3.0) * r
            tri_bars = (
                (r >= 0.42)
                & (r <= 0.78)
                & ((np.abs(hex_a - 0.44) < 0.055) | (np.abs(hex_b - 0.44) < 0.055))
            )
            nodes = (r >= 0.86) & (r <= 0.96) & (np.abs(np.sin(ang * 3.0)) < 0.12)

            _set_color(rgba, ring_main, COLOR_STEEL_MID)
            _set_color(rgba, tri_bars, PALETTE_PRIMARY)
            _set_color(rgba, nodes, PALETTE_ACCENT)

            _set_color(em, nodes, PALETTE_ACCENT)

        else:
            # Meridian astrolabe ring framing the levitating prism from front/back views
            arc_outer = (r >= 0.85) & (r <= 0.94)
            arc_ticks = (r >= 0.76) & (r <= 0.85) & (np.abs(np.sin(ang * 12.0)) < 0.18)
            star_pts = (r >= 0.84) & (r <= 0.97) & (np.abs(np.sin(ang * 2.0)) < 0.075)

            _set_color(rgba, arc_outer, COLOR_SILVER_TRIM)
            _set_color(rgba, arc_ticks, PALETTE_PRIMARY)
            _set_color(rgba, star_pts, PALETTE_ACCENT)

            _set_color(em, star_pts, PALETTE_PRIMARY)

        return rgba, em

    return _fn


def _paint_astral_crest_halo(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint a crescent-star archivist crown halo floating above the geode apex."""
    u, v = _uv_grid(pw, ph)
    dx = (u - 0.5) * 2.0
    dy = (v - 0.62) * 2.0
    r_outer = np.hypot(dx, dy)
    r_inner = np.hypot(dx, dy + 0.28)

    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    crescent = (r_outer <= 0.86) & (r_inner >= 0.62) & (dy <= 0.28)
    star_dx = np.abs(u - 0.5)
    star_dy = np.abs(v - 0.26)
    star_core = (
        (star_dx + star_dy <= 0.18)
        | ((star_dx <= 0.042) & (star_dy <= 0.23))
        | ((star_dy <= 0.050) & (star_dx <= 0.19))
    )

    _set_color(rgba, crescent, COLOR_SILVER_TRIM)
    _set_color(rgba, star_core, PALETTE_ACCENT)
    _set_color(em, star_core, PALETTE_PRIMARY)
    return rgba, em


def _paint_cradle_filigree(
    side: str = "left",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint ornate archivist scroll filigree tucked inside the crescent cradle."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        ux = (1.0 - u) if side == "left" else u
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        curve_y = 0.86 - 0.68 * np.power(np.clip(ux, 0.0, 1.0), 0.78)
        outer_arc = (np.abs(v - curve_y) < 0.085) & (ux >= 0.06) & (ux <= 0.94)
        inner_y = 0.74 - 0.42 * np.sin(ux * math.pi * 0.85)
        inner_arc = (np.abs(v - inner_y) < 0.062) & (ux >= 0.14) & (ux <= 0.86)
        gem_node = np.hypot(ux - 0.50, v - 0.44) <= 0.10

        _set_color(rgba, outer_arc, COLOR_SILVER_TRIM)
        _set_color(rgba, inner_arc, PALETTE_PRIMARY)
        _set_color(rgba, gem_node, PALETTE_ACCENT)
        _set_color(em, gem_node, PALETTE_PRIMARY)
        return rgba, em

    return _fn


def _paint_pommel_fin(
    side: str = "left",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a sculpted lateral archivist fin flanking the staff pommel."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        ux = (1.0 - u) if side == "left" else u
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        width = np.where(
            v < 0.48,
            0.18 + 0.72 * (v / 0.48),
            0.90 * np.clip(1.0 - (v - 0.48) / 0.50, 0.0, 1.0),
        )
        body = (ux <= width) & (v >= 0.06) & (v <= 0.94)
        cutout = (ux >= 0.18) & (ux <= width * 0.62) & (v >= 0.30) & (v <= 0.68)
        rim = body & (~cutout)
        accent = rim & (np.abs(ux - width * 0.78) < 0.11)

        _set_color(rgba, rim, COLOR_STEEL_MID)
        _set_color(rgba, accent, PALETTE_PRIMARY)
        _set_color(em, accent & (v >= 0.35) & (v <= 0.60), PALETTE_PRIMARY)
        return rgba, em

    return _fn


def _paint_geode_veins(
    pw: int, ph: int, base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Add focused emissive crystalline veins onto the core blue geode prism."""
    u, v = _uv_grid(pw, ph)
    rgba = base.copy()
    em = _blank_rgba(pw, ph)

    ridge = (np.abs(u - 0.5) < 0.14) & (v >= 0.20) & (v <= 0.80)
    _set_color(em, ridge, PALETTE_PRIMARY)
    return rgba, em


def _paint_ribbon_cloth(
    lower_tail: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint smooth Oklab-consistent archivist silk ribbon with crisp alpha cutout."""

    def _fn(pw: int, ph: int, base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        if lower_tail:
            half_w = 0.36 - 0.08 * np.clip(v, 0.0, 1.0)
            notch = (v > 0.62) & (np.abs(u - 0.5) < (v - 0.62) * 1.10)
            body = (np.abs(u - 0.5) <= half_w) & (v >= 0.0) & (v <= 0.96) & (~notch)
            glyph = body & ((np.abs(u - 0.5) * 1.50 + np.abs(v - 0.38)) < 0.17)
        else:
            half_w = 0.38 - 0.06 * np.clip(v, 0.0, 1.0)
            body = (np.abs(u - 0.5) <= half_w) & (v >= 0.0) & (v <= 1.0)
            glyph = body & ((np.abs(u - 0.5) < 0.085) & (v >= 0.26) & (v <= 0.76))

        rgba[body, :3] = base[body, :3]
        rgba[body, 3] = 255

        trim = body & (np.abs(np.abs(u - 0.5) - half_w) < 0.070)
        rgba[trim, 0] = np.clip(base[trim, 0].astype(np.int32) + 26, 0, 255).astype(np.uint8)
        rgba[trim, 1] = np.clip(base[trim, 1].astype(np.int32) + 30, 0, 255).astype(np.uint8)
        rgba[trim, 2] = np.clip(base[trim, 2].astype(np.int32) + 22, 0, 255).astype(np.uint8)

        rgba[glyph, 0] = np.clip(base[glyph, 0].astype(np.int32) + 34, 0, 255).astype(np.uint8)
        rgba[glyph, 1] = np.clip(base[glyph, 1].astype(np.int32) + 42, 0, 255).astype(np.uint8)
        rgba[glyph, 2] = np.clip(base[glyph, 2].astype(np.int32) + 32, 0, 255).astype(np.uint8)

        _set_color(em, glyph, PALETTE_PRIMARY)
        return rgba, em

    return _fn


# ---------------------------------------------------------------------------
# 3. Weapon Geometry & Articulated Animation Builder
# ---------------------------------------------------------------------------


def build_exotic_mage_astral_staff_3d(
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build the CleanSkinAssembler Blockbench 4.10 model for exotic_mage_astral_staff_3d."""
    asm = oss.CleanSkinAssembler(SLUG, format_version="4.10", default_td=2.0)

    # Materials
    m_dark = _mat(PALETTE_DARK, "brushed_metal")
    m_dark_metal = _mat(COLOR_DARK_METAL, "brushed_metal")
    m_steel = _mat(COLOR_STEEL_MID, "brushed_metal")
    m_silver = _mat(COLOR_SILVER_TRIM, "brushed_metal")
    m_grip = _mat(COLOR_GRIP_WRAP, "silk_cloth", subsurface=0.004)
    m_primary = _mat(PALETTE_PRIMARY, "brushed_metal")
    m_accent = _mat(PALETTE_ACCENT, "brushed_metal")
    m_geode_deep = _mat(COLOR_GEODE_DEEP, "brushed_metal")
    m_geode_core = _mat(COLOR_GEODE_CORE, "brushed_metal")
    m_ribbon = _mat(COLOR_RIBBON_BODY, "silk_cloth", subsurface=0.005)

    # Skeleton hierarchy (7 bones, max depth = 3)
    asm.add_bone("root", parent=None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("weapon_handle", parent="root", origin=(0.0, 14.0, 0.0))
    asm.add_bone("weapon_guard", parent="weapon_handle", origin=(0.0, 23.07, 0.0))
    asm.add_bone("astral_geode", parent="weapon_guard", origin=(0.0, 26.73, 0.0))
    asm.add_bone("astrolabe_gimbal", parent="weapon_guard", origin=(0.0, 31.8, 0.0))
    asm.add_bone("astral_ribbon_1", parent="weapon_handle", origin=(0.0, 22.42, 1.30))
    asm.add_bone("astral_ribbon_2", parent="astral_ribbon_1", origin=(0.0, 17.60, 1.60))

    # Concave AO creases at major architectural transitions
    asm.add_ao_crease((0.0, 23.0, 0.0), (2.4, 0.8, 1.8), strength=0.045, surface_group="staff_metal")
    asm.add_ao_crease((0.0, 11.2, 0.0), (1.4, 0.7, 1.4), strength=0.040, surface_group="staff_metal")
    asm.add_ao_crease((0.0, 17.4, 0.0), (1.4, 0.7, 1.4), strength=0.040, surface_group="staff_metal")

    # ------------------------------------------------------------------
    # A. weapon_handle: clean 0.14v CSG-welded axial stack (0 jams, 0 z-fight)
    # ------------------------------------------------------------------
    asm.add_cube(
        "weapon_handle",
        "pommel_tip_spike",
        (-0.55, 0.00, -0.55),
        (0.55, 2.14, 0.55),
        material=m_silver,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "pommel_housing_low",
        (-1.10, 2.00, -1.10),
        (1.10, 3.34, 1.10),
        material=m_dark_metal,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "pommel_azure_band",
        (-1.35, 3.20, -1.35),
        (1.35, 4.54, 1.35),
        material=m_primary,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    asm.add_cube(
        "weapon_handle",
        "pommel_collar",
        (-1.03, 4.52, -1.03),
        (1.03, 5.22, 1.03),
        material=m_silver,
        inflate=0.12,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "shaft_lower",
        (-0.80, 5.20, -0.80),
        (0.80, 11.34, 0.80),
        material=m_dark,
        role="weapon",
        surface_group="staff_metal",
    )
    # Sculpted silver archivist astrolabe studs welded 0.14v onto lower shaft
    asm.add_cube(
        "weapon_handle",
        "shaft_stud_low_f",
        (-0.45, 7.50, -1.50),
        (0.45, 9.00, -0.66),
        material=m_silver,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "shaft_stud_low_b",
        (-0.45, 7.50, 0.66),
        (0.45, 9.00, 1.50),
        material=m_silver,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "grip_ferrule_low",
        (-1.03, 11.32, -1.03),
        (1.03, 12.12, 1.03),
        material=m_silver,
        inflate=0.12,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "grip_wrap_low",
        (-0.95, 12.10, -0.95),
        (0.95, 13.94, 0.95),
        material=m_grip,
        role="weapon",
        surface_group="staff_grip",
    )
    asm.add_cube(
        "weapon_handle",
        "grip_center_band",
        (-1.20, 13.80, -1.20),
        (1.20, 14.94, 1.20),
        material=m_primary,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    asm.add_cube(
        "weapon_handle",
        "grip_wrap_high",
        (-0.95, 14.80, -0.95),
        (0.95, 16.64, 0.95),
        material=m_grip,
        role="weapon",
        surface_group="staff_grip",
    )
    asm.add_cube(
        "weapon_handle",
        "grip_ferrule_high",
        (-1.03, 16.62, -1.03),
        (1.03, 17.42, 1.03),
        material=m_silver,
        inflate=0.12,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_handle",
        "shaft_upper",
        (-0.85, 17.40, -0.85),
        (0.85, 21.94, 0.85),
        material=m_dark_metal,
        role="weapon",
        surface_group="staff_metal",
    )
    # Upper shaft astral conduit nodes welded 0.14v onto shaft_upper
    asm.add_cube(
        "weapon_handle",
        "shaft_node_hi_l",
        (-1.55, 19.00, -0.46),
        (-0.71, 20.40, 0.46),
        material=m_primary,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "weapon_handle",
        "shaft_node_hi_r",
        (0.71, 19.00, -0.46),
        (1.55, 20.40, 0.46),
        material=m_primary,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "weapon_handle",
        "collar_neck",
        (-1.30, 21.80, -1.30),
        (1.30, 23.14, 1.30),
        material=m_steel,
        role="weapon",
        surface_group="staff_metal",
    )

    # Lateral 0.0v alpha-cutout pommel fins (0 overlap, 0.03v contact)
    asm.add_cube(
        "weapon_handle",
        "pommel_fin_aura_l",
        (-2.65, 0.50, 0.0),
        (-1.38, 4.90, 0.0),
        material=m_steel,
        rotation=(0.0, 10.0, 0.0),
        origin=(-1.38, 2.70, 0.0),
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_pommel_fin("left")},
    )
    asm.add_cube(
        "weapon_handle",
        "pommel_fin_aura_r",
        (1.38, 0.50, 0.0),
        (2.65, 4.90, 0.0),
        material=m_steel,
        rotation=(0.0, -10.0, 0.0),
        origin=(1.38, 2.70, 0.0),
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_pommel_fin("right")},
    )

    # ------------------------------------------------------------------
    # B. weapon_guard: ornate archivist crescent astrolabe cradle
    # ------------------------------------------------------------------
    asm.add_cube(
        "weapon_guard",
        "guard_plinth_low",
        (-2.20, 23.00, -1.50),
        (2.20, 23.94, 1.50),
        material=m_dark_metal,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_guard",
        "guard_plinth_high",
        (-2.00, 23.80, -1.35),
        (2.00, 24.74, 1.35),
        material=m_steel,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_guard",
        "guard_trim_cap",
        (-1.68, 24.72, -1.08),
        (1.68, 25.52, 1.08),
        material=m_silver,
        inflate=0.12,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "weapon_guard",
        "conduit_focus_cup",
        (-1.10, 25.50, -1.10),
        (1.10, 26.80, 1.10),
        material=m_primary,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    asm.add_cube(
        "weapon_guard",
        "guard_front_emblem",
        (-0.80, 23.20, -1.95),
        (0.80, 24.40, -1.36),
        material=m_accent,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "weapon_guard",
        "guard_back_emblem",
        (-0.80, 23.20, 1.36),
        (0.80, 24.40, 1.95),
        material=m_accent,
        role="weapon",
        surface_group="geode_crystal",
    )
    # 4 silver archivist corner rivets welded 0.14v onto guard_plinth_low
    for r_tag, rx_sign, rz_sign in (("fl", -1.0, -1.0), ("fr", 1.0, -1.0), ("bl", -1.0, 1.0), ("br", 1.0, 1.0)):
        rx0 = min(rx_sign * 1.15, rx_sign * 2.05)
        rx1 = max(rx_sign * 1.15, rx_sign * 2.05)
        rz0 = min(rz_sign * 1.36, rz_sign * 2.20)
        rz1 = max(rz_sign * 1.36, rz_sign * 2.20)
        asm.add_cube(
            "weapon_guard",
            f"guard_rivet_{r_tag}",
            (rx0, 23.08, rz0),
            (rx1, 23.92, rz1),
            material=m_silver,
            role="weapon",
            surface_group="staff_metal",
        )

    # Symmetric Left (-1) and Right (+1) crescent cradle arms (0.14v welds, 0 coplanar)
    for side_tag, sx in (("l", -1.0), ("r", 1.0)):
        def _xpair(x_in: float, x_out: float) -> Tuple[float, float]:
            a = sx * x_in
            b = sx * x_out
            return (min(a, b), max(a, b))

        xa, xb = _xpair(2.06, 4.40)
        asm.add_cube(
            "weapon_guard",
            f"cradle_arm_base_{side_tag}",
            (xa, 23.16, -1.00),
            (xb, 24.36, 1.00),
            material=m_steel,
            role="weapon",
            surface_group="staff_metal",
        )
        xa, xb = _xpair(4.26, 5.65)
        asm.add_cube(
            "weapon_guard",
            f"cradle_elbow_{side_tag}",
            (xa, 23.45, -0.85),
            (xb, 26.54, 0.85),
            material=m_dark_metal,
            role="weapon",
            surface_group="staff_metal",
        )
        xa, xb = _xpair(5.25, 6.65)
        asm.add_cube(
            "weapon_guard",
            f"cradle_pillar_{side_tag}",
            (xa, 26.40, -0.70),
            (xb, 31.74, 0.70),
            material=m_dark_metal,
            role="weapon",
            surface_group="staff_metal",
        )
        xa, xb = _xpair(6.51, 7.45)
        asm.add_cube(
            "weapon_guard",
            f"cradle_bevel_trim_{side_tag}",
            (xa, 27.60, -0.50),
            (xb, 30.60, 0.50),
            material=m_silver,
            role="weapon",
            surface_group="staff_metal",
        )
        xa, xb = _xpair(6.54, 7.52)
        asm.add_cube(
            "weapon_guard",
            f"cradle_crystal_spur_{side_tag}",
            (xa, 30.66, -0.40),
            (xb, 32.85, 0.40),
            material=m_primary,
            rotation=(0.0, 0.0, -14.0 * sx),
            origin=(sx * 6.54, 30.66, 0.0),
            role="weapon",
            surface_group="geode_crystal",
        )
        xa, xb = _xpair(4.80, 6.00)
        asm.add_cube(
            "weapon_guard",
            f"cradle_upper_hook_{side_tag}",
            (xa, 31.60, -0.58),
            (xb, 34.48, 0.58),
            material=m_steel,
            role="weapon",
            surface_group="staff_metal",
        )
        xa, xb = _xpair(4.02, 4.96)
        asm.add_cube(
            "weapon_guard",
            f"cradle_crown_tip_{side_tag}",
            (xa, 34.34, -0.44),
            (xb, 36.12, 0.44),
            material=m_accent,
            rotation=(0.0, 0.0, 12.0 * sx),
            origin=(sx * 4.82, 34.34, 0.0),
            role="weapon",
            surface_group="geode_crystal",
        )

    # 0.0v filigree arches inside crescent arms (strictly clear of halos and geode)
    asm.add_cube(
        "weapon_guard",
        "cradle_filigree_aura_l",
        (-5.20, 26.60, 0.0),
        (-2.22, 31.55, 0.0),
        material=m_primary,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_cradle_filigree("left")},
    )
    asm.add_cube(
        "weapon_guard",
        "cradle_filigree_aura_r",
        (2.22, 26.60, 0.0),
        (5.20, 31.55, 0.0),
        material=m_primary,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_cradle_filigree("right")},
    )

    # ------------------------------------------------------------------
    # C. astral_geode: levitating faceted blue geode prism (45-deg diamond cluster)
    # ------------------------------------------------------------------
    g_orig = (0.0, 31.8, 0.0)
    g_rot = (0.0, 45.0, 0.0)

    # Slender luminous energy keel welded 0.14v into conduit_focus_cup (0 dynamic joint gap)
    asm.add_cube(
        "astral_geode",
        "geode_keel_tip",
        (-0.44, 26.66, -0.44),
        (0.44, 28.34, 0.44),
        material=m_accent,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_keel_lower",
        (-1.05, 28.20, -1.05),
        (1.05, 30.04, 1.05),
        material=m_geode_deep,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_core_low",
        (-1.42, 29.90, -1.42),
        (1.42, 31.72, 1.42),
        material=m_primary,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    asm.add_cube(
        "astral_geode",
        "geode_core_high",
        (-1.32, 31.58, -1.32),
        (1.32, 33.40, 1.32),
        material=m_primary,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    asm.add_cube(
        "astral_geode",
        "geode_crown_upper",
        (-1.02, 33.26, -1.02),
        (1.02, 35.04, 1.02),
        material=m_geode_core,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_apex_tip",
        (-0.55, 34.90, -0.55),
        (0.55, 36.14, 0.55),
        material=m_accent,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
        custom_face_painters={"*": _paint_geode_veins},
    )
    # 4 outer crystal prism plates welded 0.14v into geode core (max radius <= 1.98v)
    asm.add_cube(
        "astral_geode",
        "geode_prism_l",
        (-2.10, 30.65, -0.64),
        (-1.28, 32.85, 0.64),
        material=m_geode_deep,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_prism_r",
        (1.28, 30.65, -0.64),
        (2.10, 32.85, 0.64),
        material=m_geode_core,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_prism_front",
        (-0.64, 30.65, -2.10),
        (0.64, 32.85, -1.28),
        material=m_accent,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )
    asm.add_cube(
        "astral_geode",
        "geode_prism_back",
        (-0.64, 30.65, 1.28),
        (0.64, 32.85, 2.10),
        material=m_geode_deep,
        rotation=g_rot,
        origin=g_orig,
        role="weapon",
        surface_group="geode_crystal",
    )

    # ------------------------------------------------------------------
    # D. astrolabe_gimbal: non-intersecting 0.0v astral rune rings
    # ------------------------------------------------------------------
    # Upper wide concentric rune ring crowning geode apex (36.14) and cradle tips (36.12)
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_upper",
        (-7.60, 36.22, -7.60),
        (7.60, 36.22, 7.60),
        material=m_primary,
        rotation=(0.0, -15.0, 0.0),
        origin=(0.0, 36.22, 0.0),
        role="weapon",
        is_alpha_plane=True,
        plane_axis="y",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_rune_ring("outer")},
    )
    # Back vertical astrolabe meridian ring (z=+2.10, strictly behind geode |z|<=1.98)
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_meridian_b",
        (-5.05, 27.04, 2.10),
        (5.05, 36.14, 2.10),
        material=m_silver,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_rune_ring("meridian")},
    )
    # Front vertical astrolabe meridian ring (z=-2.10, strictly ahead of geode |z|<=1.98)
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_meridian_f",
        (-5.05, 27.04, -2.10),
        (5.05, 36.14, -2.10),
        material=m_silver,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_rune_ring("meridian")},
    )
    # Lateral inner hexagram rune rings flanking the geode prism on +/-X (0 overlap)
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_inner_e",
        (2.10, 27.20, -2.02),
        (2.10, 36.04, 2.02),
        material=m_accent,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_rune_ring("inner")},
    )
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_inner_w",
        (-2.10, 27.20, -2.02),
        (-2.10, 36.04, 2.02),
        material=m_accent,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_rune_ring("inner")},
    )
    # Crescent-star archivist crest floating cleanly above upper rune ring
    asm.add_cube(
        "astrolabe_gimbal",
        "astral_rune_halo_crest",
        (-4.40, 36.32, 0.0),
        (4.40, 40.10, 0.0),
        material=m_accent,
        rotation=(0.0, 12.0, 0.0),
        origin=(0.0, 38.21, 0.0),
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        custom_face_painters={"*": _paint_astral_crest_halo},
    )

    # ------------------------------------------------------------------
    # E. 2-link secondary archivist ribbon chain (0.08s phase lag)
    # ------------------------------------------------------------------
    asm.add_cube(
        "astral_ribbon_1",
        "ribbon_clasp_pin",
        (-0.85, 22.00, 1.16),
        (0.85, 22.85, 1.85),
        material=m_silver,
        role="weapon",
        surface_group="staff_metal",
    )
    asm.add_cube(
        "astral_ribbon_1",
        "ribbon_upper_cloth",
        (-1.45, 17.60, 1.60),
        (1.45, 22.00, 1.60),
        material=m_ribbon,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        surface_group="archivist_ribbon",
        custom_face_painters={"*": _paint_ribbon_cloth(lower_tail=False)},
    )
    asm.add_cube(
        "astral_ribbon_2",
        "ribbon_lower_tail",
        (-1.35, 12.60, 1.60),
        (1.35, 17.60, 1.60),
        material=m_ribbon,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.0,
        surface_group="archivist_ribbon",
        custom_face_painters={"*": _paint_ribbon_cloth(lower_tail=True)},
    )

    # ------------------------------------------------------------------
    # F. Animations: 100% 0.05s tick-snapped catmullrom, 0 Molang
    # ------------------------------------------------------------------
    idle_len = 2.40
    asm.add_animation(
        "idle",
        length=idle_len,
        loop="loop",
        bone_tracks={
            "root": {
                "position": _wave_track(
                    idle_len,
                    0.20,
                    (0.0, 0.45, 0.0),
                    base_xyz=(0.0, 0.55, 0.0),
                ),
                "rotation": _wave_track(idle_len, 0.20, (0.0, 3.0, 0.0)),
            },
            "weapon_handle": {
                "rotation": _wave_track(idle_len, 0.15, (3.2, 0.0, 2.2), phase_lag_sec=0.05),
            },
            "weapon_guard": {
                "rotation": _wave_track(idle_len, 0.15, (1.8, 2.4, 1.6), phase_lag_sec=0.12),
            },
            "astral_geode": {
                "rotation": _wave_track(idle_len, 0.15, (3.2, 36.0, 3.2), phase_lag_sec=0.20),
                "scale": _wave_track(
                    idle_len,
                    0.20,
                    (0.04, 0.06, 0.04),
                    base_xyz=(1.0, 1.0, 1.0),
                    phase_lag_sec=0.20,
                ),
            },
            "astrolabe_gimbal": {
                "rotation": _wave_track(idle_len, 0.15, (-6.5, -44.0, 5.5), phase_lag_sec=0.24),
            },
            "astral_ribbon_1": {
                "rotation": _wave_track(
                    idle_len,
                    0.10,
                    (10.0, 0.0, 5.5),
                    base_xyz=(10.0, 0.0, 0.0),
                    phase_lag_sec=0.13,
                ),
            },
            "astral_ribbon_2": {
                "rotation": _wave_track(
                    idle_len,
                    0.10,
                    (15.0, 0.0, 8.0),
                    base_xyz=(8.0, 0.0, 0.0),
                    phase_lag_sec=0.21,
                ),
            },
        },
    )

    # 4-phase attack clip:
    #   Phase 1 (0.00..0.45s): slow coiled windup
    #   Phase 2 (0.45..0.55s): rapid burst strike (>= 3.5x windup angular velocity)
    #   Phase 3 (0.55..0.70s): hitstop plateau at strike apex (>= 0.12s dwell within <= 8 deg)
    #   Phase 4 (0.70..1.20s): damped follow-through settle back to rest
    atk_len = 1.20
    handle_atk_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.15, (-7.5, -2.5, -1.5)),
        (0.30, (-16.0, -5.5, -3.5)),
        (0.45, (-24.0, -8.5, -5.0)),
        (0.55, (52.0, 14.0, 8.0)),
        (0.60, (55.0, 15.0, 8.5)),
        (0.65, (55.0, 15.0, 8.5)),
        (0.70, (53.0, 14.0, 8.0)),
        (0.85, (14.0, 4.0, 2.0)),
        (1.00, (-5.0, -1.5, -1.0)),
        (1.10, (-1.5, -0.5, 0.0)),
        (1.20, (0.0, 0.0, 0.0)),
    ]

    ribbon_driver: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.20, (-5.0, 0.0, -3.0)),
        (0.45, (-10.0, 0.0, -5.0)),
        (0.55, (28.0, 0.0, 10.0)),
        (0.65, (32.0, 0.0, 12.0)),
        (0.80, (16.0, 0.0, 6.0)),
        (0.95, (-6.0, 0.0, -3.0)),
        (1.10, (2.0, 0.0, 1.0)),
        (1.20, (0.0, 0.0, 0.0)),
    ]

    asm.add_animation(
        "attack",
        length=atk_len,
        loop="once",
        bone_tracks={
            "root": {
                "position": [
                    (0.00, (0.0, 0.55, 0.0)),
                    (0.30, (0.0, 1.65, 1.4)),
                    (0.45, (0.0, 2.25, 2.2)),
                    (0.55, (0.0, 0.85, -3.2)),
                    (0.70, (0.0, 0.90, -3.0)),
                    (0.95, (0.0, 0.65, -0.5)),
                    (1.20, (0.0, 0.55, 0.0)),
                ],
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.40, (-8.0, -18.0, 0.0)),
                    (0.50, (12.0, 26.0, 0.0)),
                    (0.65, (12.0, 26.0, 0.0)),
                    (0.95, (-2.0, -4.0, 0.0)),
                    (1.20, (0.0, 0.0, 0.0)),
                ],
            },
            "weapon_handle": {
                "rotation": handle_atk_rot,
            },
            "weapon_guard": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.50, (-6.0, -4.0, -2.0)),
                    (0.60, (14.0, 8.0, 4.0)),
                    (0.70, (15.0, 9.0, 4.0)),
                    (0.75, (14.0, 8.0, 4.0)),
                    (1.00, (-3.0, -2.0, -1.0)),
                    (1.20, (0.0, 0.0, 0.0)),
                ],
            },
            "astral_geode": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.55, (-5.0, -30.0, -4.0)),
                    (0.65, (8.0, 95.0, 6.0)),
                    (0.80, (9.0, 102.0, 6.0)),
                    (1.05, (-3.0, 18.0, -2.0)),
                    (1.20, (0.0, 0.0, 0.0)),
                ],
                "scale": [
                    (0.00, (1.0, 1.0, 1.0)),
                    (0.50, (0.95, 0.96, 0.95)),
                    (0.60, (1.14, 1.18, 1.14)),
                    (0.70, (1.16, 1.20, 1.16)),
                    (0.75, (1.14, 1.16, 1.14)),
                    (1.00, (1.02, 1.02, 1.02)),
                    (1.20, (1.0, 1.0, 1.0)),
                ],
            },
            "astrolabe_gimbal": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.55, (-10.0, -45.0, 8.0)),
                    (0.65, (16.0, 120.0, -12.0)),
                    (0.80, (18.0, 128.0, -12.0)),
                    (1.05, (-5.0, 22.0, 4.0)),
                    (1.20, (0.0, 0.0, 0.0)),
                ],
                "scale": [
                    (0.00, (1.0, 1.0, 1.0)),
                    (0.50, (0.92, 0.92, 0.92)),
                    (0.60, (1.12, 1.12, 1.12)),
                    (0.75, (1.14, 1.14, 1.14)),
                    (1.00, (1.02, 1.02, 1.02)),
                    (1.20, (1.0, 1.0, 1.0)),
                ],
            },
            "astral_ribbon_1": {
                "rotation": _sample_lagged_track(
                    ribbon_driver,
                    length=atk_len,
                    step=0.05,
                    lag_sec=0.08,
                    gain_xyz=(1.0, 1.0, 1.0),
                    offset_xyz=(10.0, 0.0, 0.0),
                ),
            },
            "astral_ribbon_2": {
                "rotation": _sample_lagged_track(
                    ribbon_driver,
                    length=atk_len,
                    step=0.05,
                    lag_sec=0.16,
                    gain_xyz=(1.32, 1.0, 1.35),
                    offset_xyz=(8.0, 0.0, 0.0),
                ),
            },
        },
    )

    # Distinct 3rd clip: skill_astral_surge (archivist channeling & geode nova release)
    skill_len = 1.60
    skill_handle_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.20, (-5.0, 12.0, -6.0)),
        (0.45, (-12.0, 26.0, -14.0)),
        (0.65, (-18.0, 36.0, -18.0)),
        (0.75, (28.0, -48.0, 22.0)),
        (0.80, (30.0, -52.0, 24.0)),
        (0.85, (30.0, -52.0, 24.0)),
        (0.90, (28.0, -50.0, 22.0)),
        (1.15, (6.0, -10.0, 5.0)),
        (1.35, (-3.0, 4.0, -2.0)),
        (1.60, (0.0, 0.0, 0.0)),
    ]
    skill_ribbon_driver: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.30, (6.0, 0.0, -8.0)),
        (0.65, (14.0, 0.0, -16.0)),
        (0.80, (34.0, 0.0, 24.0)),
        (0.95, (30.0, 0.0, 20.0)),
        (1.20, (10.0, 0.0, -6.0)),
        (1.40, (-4.0, 0.0, 3.0)),
        (1.60, (0.0, 0.0, 0.0)),
    ]
    asm.add_animation(
        "skill_astral_surge",
        length=skill_len,
        loop="once",
        bone_tracks={
            "root": {
                "position": [
                    (0.00, (0.0, 0.55, 0.0)),
                    (0.40, (0.6, 3.80, 1.2)),
                    (0.65, (1.1, 5.40, 1.8)),
                    (0.75, (-1.2, 2.20, -2.8)),
                    (0.90, (-1.1, 2.35, -2.6)),
                    (1.25, (-0.2, 1.05, -0.4)),
                    (1.60, (0.0, 0.55, 0.0)),
                ],
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.25, (-3.0, 14.0, -2.0)),
                    (0.45, (-6.0, 28.0, -5.0)),
                    (0.65, (-10.0, 44.0, -8.0)),
                    (0.80, (12.0, 276.0, 8.0)),
                    (0.85, (12.0, 280.0, 8.0)),
                    (0.95, (11.0, 281.0, 7.0)),
                    (1.25, (-2.0, 342.0, -2.0)),
                    (1.60, (0.0, 360.0, 0.0)),
                ],
            },
            "weapon_handle": {
                "rotation": skill_handle_rot,
            },
            "weapon_guard": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.70, (-8.0, 16.0, -6.0)),
                    (0.80, (16.0, -28.0, 10.0)),
                    (0.95, (16.0, -26.0, 10.0)),
                    (1.25, (-3.0, 5.0, -2.0)),
                    (1.60, (0.0, 0.0, 0.0)),
                ],
            },
            "astral_geode": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (6.0, 90.0, -4.0)),
                    (0.75, (-8.0, 180.0, 8.0)),
                    (0.90, (-8.0, 195.0, 8.0)),
                    (1.25, (3.0, 320.0, -2.0)),
                    (1.60, (0.0, 360.0, 0.0)),
                ],
                "scale": [
                    (0.00, (1.0, 1.0, 1.0)),
                    (0.65, (0.90, 0.92, 0.90)),
                    (0.80, (1.24, 1.28, 1.24)),
                    (0.95, (1.22, 1.26, 1.22)),
                    (1.30, (1.03, 1.03, 1.03)),
                    (1.60, (1.0, 1.0, 1.0)),
                ],
            },
            "astrolabe_gimbal": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.50, (-12.0, -110.0, 10.0)),
                    (0.80, (18.0, -240.0, -16.0)),
                    (0.95, (18.0, -255.0, -16.0)),
                    (1.30, (-4.0, -335.0, 4.0)),
                    (1.60, (0.0, -360.0, 0.0)),
                ],
                "scale": [
                    (0.00, (1.0, 1.0, 1.0)),
                    (0.65, (0.94, 0.94, 0.94)),
                    (0.80, (1.20, 1.20, 1.20)),
                    (0.95, (1.20, 1.20, 1.20)),
                    (1.30, (1.04, 1.04, 1.04)),
                    (1.60, (1.0, 1.0, 1.0)),
                ],
            },
            "astral_ribbon_1": {
                "rotation": _sample_lagged_track(
                    skill_ribbon_driver,
                    length=skill_len,
                    step=0.05,
                    lag_sec=0.08,
                    gain_xyz=(1.0, 1.0, 1.0),
                    offset_xyz=(10.0, 0.0, 0.0),
                ),
            },
            "astral_ribbon_2": {
                "rotation": _sample_lagged_track(
                    skill_ribbon_driver,
                    length=skill_len,
                    step=0.05,
                    lag_sec=0.16,
                    gain_xyz=(1.30, 1.0, 1.32),
                    offset_xyz=(8.0, 0.0, 0.0),
                ),
            },
        },
    )

    return asm.build(out_path=out_path)


# ---------------------------------------------------------------------------
# 4. Texture Extraction, Hard-Gate Verification, and Staging
# ---------------------------------------------------------------------------


def _export_embedded_textures(
    bbmodel: Mapping[str, Any],
    out_dir: Path,
    slug: str,
) -> Dict[str, str]:
    """Extract embedded diffuse (.png) and emissive (_e.png) atlases to disk."""
    saved: Dict[str, str] = {}
    for tex in bbmodel.get("textures") or []:
        if not isinstance(tex, Mapping):
            continue
        src = str(tex.get("source") or "")
        if "base64," not in src:
            continue
        raw = base64.b64decode(src.split("base64,", 1)[1])
        rmode = str(tex.get("render_mode") or "").lower()
        tname = str(tex.get("name") or "")
        if rmode == "emissive" or tname.endswith("_e.png"):
            dest = out_dir / f"{slug}_e.png"
            dest.write_bytes(raw)
            saved["emissive_png"] = str(dest)
        else:
            dest = out_dir / f"{slug}.png"
            dest.write_bytes(raw)
            saved["diffuse_png"] = str(dest)
    return saved


def _extract_gate_metrics(res: Mapping[str, Any]) -> Dict[str, Any]:
    v80a = res.get("v80_clean_skin_audit") or {}
    v72a = res.get("v72_critic_calibrated_audit") or {}
    gc = (res.get("metrics") or {}).get("geometry_cleanliness") or {}
    return {
        "archetype": str(res.get("archetype") or ""),
        "grade": str(res.get("grade") or ""),
        "judge_score": round(float(res.get("score") or 0.0), 2),
        "human_calibrated_v72_score": round(float(res.get("human_calibrated_v72_score") or 0.0), 2),
        "human_calibrated_v80_score": round(float(res.get("human_calibrated_v80_score") or 0.0), 2),
        "clean_skin_score": round(float(v80a.get("clean_skin_score") or 0.0), 2),
        "r8_craft_score": round(float(v72a.get("r8_craft_score") or 0.0), 2),
        "exterior_cube_jam_pairs": int(v80a.get("exterior_cube_jam_pairs") or 0),
        "coplanar_zfight_pairs": int(gc.get("coplanar_zfight_pairs") or 0),
        "opaque_vfx_plane_wipe_count": int(v80a.get("opaque_vfx_plane_wipe_count") or 0),
        "floating_vfx_clutter_penalty": round(float(v72a.get("floating_vfx_clutter_penalty") or 0.0), 2),
        "detached_all_cube_count": int(v72a.get("detached_all_cube_count") or 0),
        "tick_snapped_pct": round(float(v72a.get("tick_snapped_pct") or 0.0), 2),
        "catmullrom_pct": round(float(v72a.get("catmullrom_pct") or 0.0), 2),
        "molang_count": int(v72a.get("molang_count") or 0),
        "zero_thickness_plane_pct": round(float(v72a.get("zero_thickness_plane_pct") or 0.0), 2),
        "rotated_solid_cube_pct": round(float(v80a.get("rotated_solid_cube_pct") or 0.0), 2),
        "skin_adj_dl": round(float(v80a.get("skin_adj_dl") or 0.0), 4),
        "skin_border_dl": round(float(v80a.get("skin_border_dl") or 0.0), 4),
        "skin_hf_noise_e4": round(float(v80a.get("skin_hf_noise_e4") or 0.0), 2),
        "prescriptions": [str(p.get("code") or "") for p in (res.get("prescriptions") or [])],
    }


def _passes_hard_gates(m: Mapping[str, Any]) -> bool:
    return (
        float(m["clean_skin_score"]) == 100.0
        and int(m["exterior_cube_jam_pairs"]) == 0
        and int(m["coplanar_zfight_pairs"]) == 0
        and int(m["opaque_vfx_plane_wipe_count"]) == 0
        and float(m["judge_score"]) >= 94.0
        and str(m["grade"]) == "S"
        and float(m["human_calibrated_v80_score"]) >= 93.5
        and float(m["r8_craft_score"]) >= 92.0
        and float(m["zero_thickness_plane_pct"]) >= 14.0
        and int(m["molang_count"]) == 0
        and float(m["tick_snapped_pct"]) == 100.0
        and float(m["catmullrom_pct"]) == 100.0
    )


def stage_exotic_mage_astral_staff_3d(render_media: bool = True) -> Dict[str, Any]:
    """Build, stage, copy drop-in bundle, audit, and render exotic_mage_astral_staff_3d."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    bb_path = STAGING_DIR / f"{SLUG}.bbmodel"
    bbmodel = build_exotic_mage_astral_staff_3d(out_path=bb_path)
    tex_paths = _export_embedded_textures(bbmodel, STAGING_DIR, SLUG)

    # Copy .bbmodel, .png, and _e.png to Exotic drop-in bundle
    shutil.copy2(bb_path, DROPIN_MODELS_DIR / f"{SLUG}.bbmodel")
    for key in ("diffuse_png", "emissive_png"):
        if key in tex_paths:
            src_p = Path(tex_paths[key])
            shutil.copy2(src_p, DROPIN_MODELS_DIR / src_p.name)

    judge_res = omj.judge_bbmodel(bb_path)
    metrics = _extract_gate_metrics(judge_res)
    passed = _passes_hard_gates(metrics)

    renders: Dict[str, str] = {}
    if render_media:
        tt_gif = STAGING_DIR / f"{SLUG}_turntable.gif"
        contact_png = STAGING_DIR / f"{SLUG}_contact.png"
        act_gif = STAGING_DIR / f"{SLUG}_action.gif"

        obr.render_turntable_gif(
            bb_path,
            tt_gif,
            clip="idle",
            frames=36,
            fps=18,
            size=480,
            pitch_deg=14.0,
            start_yaw_deg=26.0,
            contact_png=contact_png,
            backdrop="dark_slate",
        )
        obr.render_action_gif(
            bb_path,
            act_gif,
            clip="attack",
            frames=36,
            fps=20,
            size=480,
            yaw_deg=34.0,
            pitch_deg=14.0,
            yaw_pan_deg=18.0,
            backdrop="dark_slate",
        )
        renders["turntable_gif"] = str(tt_gif)
        renders["action_gif"] = str(act_gif)
        renders["contact_png"] = str(contact_png)

    return {
        "slug": SLUG,
        "title": TITLE,
        "bbmodel_path": str(bb_path),
        "dropin_bbmodel_path": str(DROPIN_MODELS_DIR / f"{SLUG}.bbmodel"),
        "textures": tex_paths,
        "renders": renders,
        "element_count": len(bbmodel.get("elements") or []),
        "metrics": metrics,
        "passed_hard_gates": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build, audit, and render exotic_mage_astral_staff_3d."
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip GIF/contact PNG rendering for rapid geometry/score iteration.",
    )
    args = parser.parse_args()

    result = stage_exotic_mage_astral_staff_3d(render_media=not args.no_render)
    m = result["metrics"]
    print(
        f"{result['slug']} | pass={result['passed_hard_gates']} | "
        f"arch={m['archetype']} | judge={m['judge_score']} ({m['grade']}) | "
        f"v80={m['human_calibrated_v80_score']} | clean={m['clean_skin_score']} | "
        f"r8={m['r8_craft_score']} | jam={m['exterior_cube_jam_pairs']} | "
        f"zf={m['coplanar_zfight_pairs']} | wipe={m['opaque_vfx_plane_wipe_count']} | "
        f"clutter={m['floating_vfx_clutter_penalty']} (det={m['detached_all_cube_count']}) | "
        f"z0={m['zero_thickness_plane_pct']}% | rot_solid={m['rotated_solid_cube_pct']}% | "
        f"rx={m['prescriptions']}"
    )
    return 0 if result["passed_hard_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

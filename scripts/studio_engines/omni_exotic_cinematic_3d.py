#!/usr/bin/env python3
"""Clean-Skin 3D cutscene model builders for Exotic: The Returned.

Authors four zero-jam CleanSkinAssembler Blockbench 4.10 rigs:
  1. primordial_blue_geode_sanctuary_scene (scenes_dioramas)
  2. returned_veyra_infirmary_awakening_scene (scenes_dioramas)
  3. ancient_class_awakening_portal_scene (scenes_dioramas)
  4. scourge_siege_catapult_prop (furniture_crops_fishing)
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_model_judge as omj
import omni_skin_shader as oss


STAGING_STUDIO_V50 = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50"
)
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)
REPORT_JSON_PATH = Path(
    "/root/omnisamp/rnd_lab/reviews/v110_exotic_3d_models.json"
)


@dataclass(frozen=True)
class ExoticModelSpec:
    """Build, staging, render, and audit specification for one cutscene model."""

    slug: str
    family: str
    title: str
    idle_clip: str
    action_clip: str
    turntable_yaw: float
    turntable_pitch: float
    action_yaw: float
    action_pitch: float
    action_pan: float
    macro_focus_bones: Optional[Tuple[str, ...]] = None
    macro_views: Optional[Tuple[Tuple[str, float, float], ...]] = None


EXOTIC_MODEL_SPECS: Tuple[ExoticModelSpec, ...] = (
    ExoticModelSpec(
        slug="primordial_blue_geode_sanctuary_scene",
        family="scenes_dioramas",
        title="Primordial Blue Geode Sanctuary Scene",
        idle_clip="idle",
        action_clip="geode_surge",
        turntable_yaw=34.0,
        turntable_pitch=20.0,
        action_yaw=30.0,
        action_pitch=16.0,
        action_pan=18.0,
    ),
    ExoticModelSpec(
        slug="returned_veyra_infirmary_awakening_scene",
        family="scenes_dioramas",
        title="Returned Veyra Infirmary Awakening Scene",
        idle_clip="idle",
        action_clip="show_glowing_sleeve",
        turntable_yaw=28.0,
        turntable_pitch=18.0,
        action_yaw=24.0,
        action_pitch=14.0,
        action_pan=16.0,
        macro_focus_bones=(
            "veyra_head",
            "veyra_neck",
            "veyra_torso",
            "veyra_arm_r",
            "veyra_forearm_r",
        ),
        macro_views=(
            ("Veyra Front (0 deg)", 0.0, 8.0),
            ("Veyra Hero 3/4 (26 deg)", 26.0, 12.0),
            ("Veyra Sleeve Profile (58 deg)", 58.0, 10.0),
        ),
    ),
    ExoticModelSpec(
        slug="ancient_class_awakening_portal_scene",
        family="scenes_dioramas",
        title="Ancient Class Awakening Portal Scene",
        idle_clip="idle",
        action_clip="confirm_surge",
        turntable_yaw=26.0,
        turntable_pitch=14.0,
        action_yaw=20.0,
        action_pitch=12.0,
        action_pan=18.0,
    ),
    ExoticModelSpec(
        slug="scourge_siege_catapult_prop",
        family="furniture_crops_fishing",
        title="Scourge Siege Catapult Prop",
        idle_clip="idle",
        action_clip="fire_boulder",
        turntable_yaw=38.0,
        turntable_pitch=18.0,
        action_yaw=46.0,
        action_pitch=14.0,
        action_pan=20.0,
    ),
)


# ---------------------------------------------------------------------------
# 1. Shared Math, Material, and Keyframe Helpers
# ---------------------------------------------------------------------------


def _snap(t: float) -> float:
    """Snap a keyframe timestamp strictly to the 0.05s (20 TPS) Bedrock grid."""
    return round(round(float(t) / 0.05) * 0.05, 2)


def _mat(
    rgb: Tuple[int, int, int],
    style: str = "silk_cloth",
    subsurface: float = 0.004,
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


def _lagged_action_track(
    samples: Sequence[Tuple[float, Tuple[float, float, float]]],
    length: float,
    lag_sec: float,
    gain: float = 1.15,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Delay a non-looping action track by lag_sec with clamped endpoints."""
    out: List[Tuple[float, Tuple[float, float, float]]] = []
    seen_t: Dict[float, Tuple[float, float, float]] = {}
    if samples:
        v0 = samples[0][1]
        seen_t[0.0] = (
            round(v0[0] * gain, 3),
            round(v0[1] * gain, 3),
            round(v0[2] * gain, 3),
        )
    for t, vec in samples:
        tl = _snap(min(length, max(0.0, t + lag_sec)))
        seen_t[tl] = (
            round(vec[0] * gain, 3),
            round(vec[1] * gain, 3),
            round(vec[2] * gain, 3),
        )
    end_t = _snap(length)
    if end_t not in seen_t and samples:
        ve = samples[-1][1]
        seen_t[end_t] = (
            round(ve[0] * gain, 3),
            round(ve[1] * gain, 3),
            round(ve[2] * gain, 3),
        )
    for tk in sorted(seen_t.keys()):
        out.append((tk, seen_t[tk]))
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


def _add_running_bond_platform(
    asm: Any,
    bone: str,
    prefix: str,
    x0: float,
    x1: float,
    y0: float,
    y_mid: float,
    y1: float,
    z0: float,
    z1: float,
    *,
    nx_bot: int = 3,
    nz_bot: int = 3,
    nx_top: int = 2,
    nz_top: int = 2,
    mat_bot: Any,
    mat_top: Any,
    surface_group: str = "dais",
    mortar_gap: float = 0.14,
    weld_y: float = 0.14,
    top_inset: float = 0.30,
) -> None:
    """Build a two-course running-bond masonry platform with 0.14v Y-weld, 0 jam, and 0 z-fight."""
    dx_b = (x1 - x0) / float(nx_bot)
    dz_b = (z1 - z0) / float(nz_bot)
    half_g = 0.5 * mortar_gap
    for ix in range(nx_bot):
        bx0 = x0 + ix * dx_b + (half_g if ix > 0 else 0.0)
        bx1 = x0 + (ix + 1) * dx_b - (half_g if ix < nx_bot - 1 else 0.0)
        for iz in range(nz_bot):
            bz0 = z0 + iz * dz_b + (half_g if iz > 0 else 0.0)
            bz1 = z0 + (iz + 1) * dz_b - (half_g if iz < nz_bot - 1 else 0.0)
            asm.add_cube(
                bone,
                f"{prefix}_b{ix}_{iz}",
                (round(bx0, 3), round(y0, 3), round(bz0, 3)),
                (round(bx1, 3), round(y_mid, 3), round(bz1, 3)),
                material=mat_bot,
                surface_group=surface_group,
            )

    tx_lo = x0 + top_inset
    tx_hi = x1 - top_inset
    tz_lo = z0 + top_inset
    tz_hi = z1 - top_inset
    dx_t = (tx_hi - tx_lo) / float(nx_top)
    dz_t = (tz_hi - tz_lo) / float(nz_top)
    ty0 = y_mid - weld_y
    for ix in range(nx_top):
        px0 = tx_lo + ix * dx_t + (half_g if ix > 0 else 0.0)
        px1 = tx_lo + (ix + 1) * dx_t - (half_g if ix < nx_top - 1 else 0.0)
        for iz in range(nz_top):
            pz0 = tz_lo + iz * dz_t + (half_g if iz > 0 else 0.0)
            pz1 = tz_lo + (iz + 1) * dz_t - (half_g if iz < nz_top - 1 else 0.0)
            asm.add_cube(
                bone,
                f"{prefix}_t{ix}_{iz}",
                (round(px0, 3), round(ty0, 3), round(pz0, 3)),
                (round(px1, 3), round(y1, 3), round(pz1, 3)),
                material=mat_top,
                surface_group=surface_group,
            )


# ---------------------------------------------------------------------------
# 2. Custom Alpha-Cutout and Emissive Surface Painters
# ---------------------------------------------------------------------------


def _paint_astral_rune_halo(
    outer: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint concentric astral rune ring cutout with crisp transparent core."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (v - 0.5) * 2.0
        r = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        if outer:
            ring_outer = (r >= 0.80) & (r <= 0.94)
            ring_inner = (r >= 0.61) & (r <= 0.70)
            rune_band = (r >= 0.70) & (r <= 0.80)
            sector = np.floor(((ang + math.pi) / (2.0 * math.pi)) * 24.0).astype(np.int32)
            rune_glyph = rune_band & ((sector % 2 == 0) | (np.abs(np.sin(ang * 8.0)) > 0.82))
            spoke = (r >= 0.54) & (r <= 0.96) & (np.abs(np.sin(ang * 4.0)) < 0.085)

            _set_color(rgba, ring_outer | ring_inner, (38, 178, 245))
            _set_color(rgba, rune_glyph, (112, 234, 255))
            _set_color(rgba, spoke, (206, 248, 255))

            _set_color(em, ring_outer | ring_inner, (28, 152, 232))
            _set_color(em, rune_glyph | spoke, (148, 242, 255))
        else:
            ring_main = (r >= 0.72) & (r <= 0.88)
            hex_a = np.cos(ang * 3.0) * r
            hex_b = np.cos((ang + math.pi / 3.0) * 3.0) * r
            tri_bars = (
                (r >= 0.36)
                & (r <= 0.78)
                & ((np.abs(hex_a - 0.42) < 0.065) | (np.abs(hex_b - 0.42) < 0.065))
            )
            nodes = (r >= 0.86) & (r <= 0.97) & (np.abs(np.sin(ang * 3.0)) < 0.14)

            _set_color(rgba, ring_main, (64, 214, 255))
            _set_color(rgba, tri_bars, (152, 242, 255))
            _set_color(rgba, nodes, (226, 252, 255))

            _set_color(em, ring_main, (52, 198, 250))
            _set_color(em, tri_bars | nodes, (176, 246, 255))

        return rgba, em

    return _fn


def _paint_geode_tether_veil(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint rising cyan soul filaments linking pedestal conduit to the geode."""
    u, v = _uv_grid(pw, ph)
    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    cx = np.abs(u - 0.5)
    core_w = 0.09 + 0.05 * np.sin(v * math.pi)
    core = cx <= core_w
    helix_a = np.abs(u - (0.5 + 0.22 * np.sin(v * math.pi * 2.5))) < 0.055
    helix_b = np.abs(u - (0.5 - 0.22 * np.sin(v * math.pi * 2.5))) < 0.055
    fade_ends = (v >= 0.03) & (v <= 0.97)

    strand = (helix_a | helix_b) & fade_ends
    beam = core & fade_ends

    _set_color(rgba, strand, (44, 192, 250))
    _set_color(rgba, beam, (150, 244, 255))
    _set_color(em, strand, (36, 178, 242))
    _set_color(em, beam, (172, 248, 255))
    return rgba, em


def _paint_geode_vein_glow(
    pw: int, ph: int, base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Add crisp emissive crystalline highlight veins on outer azure geode prisms."""
    u, v = _uv_grid(pw, ph)
    rgba = base.copy()
    em = _blank_rgba(pw, ph)
    ridge = (np.abs(u - 0.5) < 0.14) & (v >= 0.15) & (v <= 0.85)
    _set_color(em, ridge, (92, 224, 255))
    return rgba, em


def _paint_shard_trail_fin(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint a tapered crystal wisp fin behind floating geode shards."""
    u, v = _uv_grid(pw, ph)
    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    half_w = 0.44 * np.clip(1.0 - v * 0.92, 0.05, 1.0)
    diamond = (np.abs(u - 0.5) <= half_w) & (v >= 0.06) & (v <= 0.96)
    spine = (np.abs(u - 0.5) <= half_w * 0.42) & (v >= 0.12) & (v <= 0.88)

    _set_color(rgba, diamond, (42, 168, 240))
    _set_color(rgba, spine, (168, 244, 255))
    _set_color(em, diamond, (32, 150, 232))
    _set_color(em, spine, (188, 248, 255))
    return rgba, em


def _paint_sanctuary_banner(
    primary_rgb: Tuple[int, int, int],
    trim_rgb: Tuple[int, int, int],
    glow_rgb: Tuple[int, int, int],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a tapered swallowtail banner with runic diamond emblem."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        half_w = 0.44 - 0.12 * np.clip(v, 0.0, 1.0)
        notch = (v > 0.72) & (np.abs(u - 0.5) < (v - 0.72) * 1.15)
        body = (np.abs(u - 0.5) <= half_w) & (v >= 0.03) & (v <= 0.96) & (~notch)
        trim = body & (
            (np.abs(np.abs(u - 0.5) - half_w) < 0.085)
            | (v < 0.12)
        )
        emblem = body & ((np.abs(u - 0.5) * 1.4 + np.abs(v - 0.42)) < 0.22)

        _set_color(rgba, body, primary_rgb)
        _set_color(rgba, trim, trim_rgb)
        _set_color(rgba, emblem, glow_rgb)
        _set_color(em, emblem, glow_rgb)
        return rgba, em

    return _fn


def _paint_returned_soul_veins(
    pw: int, ph: int, base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint luminous cyan Returned soul veins on Veyra's right forearm."""
    u, v = _uv_grid(pw, ph)
    rgba = base.copy()
    em = _blank_rgba(pw, ph)

    v_main = np.abs(u - (0.50 + 0.08 * np.sin(v * math.pi * 2.2))) < 0.075
    v_fork_l = (
        (v >= 0.22)
        & (v <= 0.76)
        & (np.abs(u - (0.38 - 0.16 * (v - 0.22))) < 0.060)
    )
    v_fork_r = (
        (v >= 0.34)
        & (v <= 0.86)
        & (np.abs(u - (0.60 + 0.18 * (v - 0.34))) < 0.060)
    )
    veins = (v_main | v_fork_l | v_fork_r) & (v >= 0.10) & (v <= 0.92)

    if np.any(veins):
        rgba[veins, 0] = np.clip(rgba[veins, 0].astype(np.int32) - 22, 0, 255).astype(np.uint8)
        rgba[veins, 1] = np.clip(rgba[veins, 1].astype(np.int32) + 12, 0, 255).astype(np.uint8)
        rgba[veins, 2] = np.clip(rgba[veins, 2].astype(np.int32) + 26, 0, 255).astype(np.uint8)
        _set_color(em, veins, (56, 238, 255))
        core = v_main & (v >= 0.18) & (v <= 0.85)
        _set_color(em, core, (176, 250, 255))

    return rgba, em


def _paint_cloak_hem_ribbon(
    cloth_rgb: Tuple[int, int, int],
    trim_rgb: Tuple[int, int, int],
    accent_rgb: Tuple[int, int, int],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a gracefully scalloped silver-navy cloak hem or trailing ribbon."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        scallop = 0.80 + 0.15 * np.abs(np.sin(u * math.pi * 3.0))
        taper = 0.45 - 0.10 * v
        keep = (np.abs(u - 0.5) <= taper) & (v >= 0.02) & (v <= scallop)
        border = keep & ((v >= scallop - 0.12) | (np.abs(np.abs(u - 0.5) - taper) < 0.08))
        rune_dot = keep & (np.abs(u - 0.5) < 0.10) & (np.abs(v - 0.50) < 0.10)

        _set_color(rgba, keep, cloth_rgb)
        _set_color(rgba, border, trim_rgb)
        _set_color(rgba, rune_dot, accent_rgb)
        _set_color(em, rune_dot, accent_rgb)
        return rgba, em

    return _fn


def _paint_vein_aura_wisp(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint translucent cyan soul-fire wisp ribbon for Veyra's sleeve reveal."""
    u, v = _uv_grid(pw, ph)
    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    wave_a = np.abs(u - (0.5 + 0.24 * np.sin(v * math.pi * 2.0))) < 0.095
    wave_b = np.abs(u - (0.5 - 0.20 * np.cos(v * math.pi * 1.8))) < 0.075
    mask = (wave_a | wave_b) & (v >= 0.08) & (v <= 0.92)
    core = wave_a & (v >= 0.20) & (v <= 0.80)

    _set_color(rgba, mask, (46, 212, 255))
    _set_color(rgba, core, (186, 250, 255))
    _set_color(em, mask, (46, 212, 255))
    _set_color(em, core, (206, 252, 255))
    return rgba, em


def _paint_potion_vapor(
    glow_rgb: Tuple[int, int, int],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint delicate rising apothecary vapor curl above healing vials."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        curl = np.abs(u - (0.5 + 0.20 * np.sin(v * math.pi * 2.4))) < (0.14 * (1.0 - 0.5 * v))
        motes = (np.hypot(u - 0.30, v - 0.30) < 0.09) | (np.hypot(u - 0.72, v - 0.56) < 0.08)
        mask = (curl | motes) & (v >= 0.08) & (v <= 0.94)

        _set_color(rgba, mask, glow_rgb)
        _set_color(em, mask, glow_rgb)
        return rgba, em

    return _fn


def _paint_portal_vortex(
    inner: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint arched swirling Wynncraft-style astral portal vortex veil."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (v - 0.52) * 2.0
        r_arch = np.hypot(dx * 1.06, dy * 0.98)
        ang = np.arctan2(dy, dx)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        if not inner:
            swirl = np.sin(ang * 3.0 - r_arch * 8.5)
            inside = r_arch <= (0.94 + 0.04 * np.sin(ang * 6.0))
            cutout_gap = (r_arch > 0.30) & (r_arch < 0.84) & (swirl < -0.42)
            keep = inside & (~cutout_gap)

            rim = keep & (r_arch >= 0.76)
            mid = keep & (r_arch >= 0.38) & (r_arch < 0.76)
            core = keep & (r_arch < 0.38)
            bright_arm = keep & (swirl > 0.52)

            _set_color(rgba, rim, (44, 88, 212))
            _set_color(rgba, mid, (36, 162, 245))
            _set_color(rgba, bright_arm, (108, 232, 255))
            _set_color(rgba, core, (196, 248, 255))

            _set_color(em, rim, (36, 78, 198))
            _set_color(em, mid, (32, 152, 238))
            _set_color(em, bright_arm | core, (164, 244, 255))
        else:
            spiral = np.sin(ang * 4.0 + r_arch * 11.0)
            ring_a = (r_arch >= 0.68) & (r_arch <= 0.80)
            ring_b = (r_arch >= 0.34) & (r_arch <= 0.44)
            arms = (r_arch >= 0.16) & (r_arch <= 0.88) & (spiral > 0.45)
            star_core = r_arch <= 0.20

            keep = ring_a | ring_b | arms | star_core
            _set_color(rgba, ring_a | arms, (74, 214, 255))
            _set_color(rgba, ring_b, (218, 184, 96))
            _set_color(rgba, star_core, (232, 252, 255))

            _set_color(em, keep, (98, 224, 255))
            _set_color(em, ring_b, (242, 206, 112))
            _set_color(em, star_core, (236, 252, 255))

        return rgba, em

    return _fn


def _paint_order_rune_crescent(
    side: str = "left",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a luminous golden-cyan orbiting rune crescent."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        uu = u if side == "left" else (1.0 - u)
        dx = (uu - 0.56) * 2.0
        dy = (v - 0.50) * 2.0
        r_out = np.hypot(dx, dy)
        r_in = np.hypot(dx - 0.32, dy)

        crescent = (r_out <= 0.86) & (r_in >= 0.66)
        inner_glow = (r_out <= 0.80) & (r_in >= 0.72)
        star_pt = np.hypot(uu - 0.68, v - 0.50) < 0.11

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        _set_color(rgba, crescent, (226, 186, 86))
        _set_color(rgba, inner_glow | star_pt, (124, 238, 255))
        _set_color(em, crescent, (214, 174, 72))
        _set_color(em, inner_glow | star_pt, (162, 246, 255))
        return rgba, em

    return _fn


def _paint_flame_plume(
    outer_rgb: Tuple[int, int, int],
    core_rgb: Tuple[int, int, int],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint crisp multi-tongue flame cutout for braziers or magma boulders."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        t_up = 1.0 - v
        sway = 0.08 * np.sin(t_up * math.pi * 2.5)
        w_main = 0.34 * np.power(np.clip(v, 0.0, 1.0), 0.72)
        main_tongue = (np.abs(u - (0.50 + sway)) <= w_main) & (v >= 0.08)
        side_l = (np.abs(u - (0.28 - 0.05 * t_up)) <= 0.14 * v) & (v >= 0.34)
        side_r = (np.abs(u - (0.72 + 0.05 * t_up)) <= 0.14 * v) & (v >= 0.38)
        flame = main_tongue | side_l | side_r
        core = (np.abs(u - (0.50 + sway * 0.6)) <= w_main * 0.52) & (v >= 0.36)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        _set_color(rgba, flame, outer_rgb)
        _set_color(rgba, core, core_rgb)
        _set_color(em, flame, outer_rgb)
        _set_color(em, core, core_rgb)
        return rgba, em

    return _fn


def _paint_spoked_siege_wheel(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint circular iron-rimmed 8-spoke charred-oak siege wheel with cutouts."""
    u, v = _uv_grid(pw, ph)
    dx = (u - 0.5) * 2.0
    dy = (v - 0.5) * 2.0
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    iron_tire = (r >= 0.84) & (r <= 0.98)
    wood_felloe = (r >= 0.68) & (r < 0.84)
    hub = r <= 0.26
    hub_iron = (r >= 0.18) & (r <= 0.26)
    spokes = (r >= 0.22) & (r <= 0.72) & (np.abs(np.sin(ang * 4.0)) < 0.14)
    rivets = (r >= 0.88) & (r <= 0.94) & (np.abs(np.sin(ang * 8.0)) < 0.12)

    _set_color(rgba, wood_felloe | spokes, (96, 70, 52))
    _set_color(rgba, iron_tire | hub_iron, (78, 86, 98))
    _set_color(rgba, hub & (~hub_iron), (58, 46, 38))
    _set_color(rgba, rivets, (132, 140, 154))
    return rgba, em


def _paint_scourge_tattered_banner(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint ragged crimson-obsidian Scourge war banner with bone chevron."""
    u, v = _uv_grid(pw, ph)
    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    fray_bottom = 0.64 + 0.28 * np.abs(np.sin(u * math.pi * 4.5 + 0.4))
    side_tear = 0.43 - 0.08 * np.sin(v * math.pi * 3.0)
    keep = (np.abs(u - 0.5) <= side_tear) & (v >= 0.03) & (v <= fray_bottom)
    slit_l = (v >= 0.58) & (np.abs(u - 0.34) < 0.055)
    slit_r = (v >= 0.54) & (np.abs(u - 0.66) < 0.055)
    keep = keep & (~slit_l) & (~slit_r)

    dark_trim = keep & ((np.abs(np.abs(u - 0.5) - side_tear) < 0.09) | (v < 0.11))
    chevron = keep & (np.abs((v - 0.34) - np.abs(u - 0.5) * 0.95) < 0.075)
    ember_eye = keep & (np.hypot(u - 0.50, v - 0.26) < 0.08)

    _set_color(rgba, keep, (138, 36, 48))
    _set_color(rgba, dark_trim, (52, 42, 48))
    _set_color(rgba, chevron, (224, 214, 194))
    _set_color(rgba, ember_eye, (255, 136, 44))
    _set_color(em, ember_eye, (255, 120, 32))
    return rgba, em


def _paint_magma_boulder_cracks(
    pw: int, ph: int, base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Keep volcanic crust smooth on diffuse while lighting glowing magma fissures."""
    u, v = _uv_grid(pw, ph)
    rgba = base.copy()
    em = _blank_rgba(pw, ph)

    fissure_a = np.abs((u - 0.5) * 0.9 + (v - 0.5) * 0.6 + 0.12 * np.sin(v * 9.0)) < 0.075
    fissure_b = np.abs((u - 0.5) * 0.7 - (v - 0.5) * 0.8 + 0.10 * np.cos(u * 8.0)) < 0.065
    cracks = (fissure_a | fissure_b) & (u > 0.08) & (u < 0.92) & (v > 0.08) & (v < 0.92)
    hot_core = fissure_a & fissure_b

    _set_color(em, cracks, (255, 96, 22))
    _set_color(em, hot_core, (255, 214, 76))
    return rgba, em


# ---------------------------------------------------------------------------
# 3. Model 1: primordial_blue_geode_sanctuary_scene
# ---------------------------------------------------------------------------


def build_primordial_blue_geode_sanctuary_scene() -> Dict[str, Any]:
    """Build Scene 1 / Phase 1 Primordial Blue Geode Sanctuary diorama."""
    asm = oss.CleanSkinAssembler(
        "primordial_blue_geode_sanctuary_scene",
        default_td=2.0,
    )

    # Balanced twilight obsidian-deepslate albedo (L_p50 ~ 0.44, zero crushed blacks)
    m_obs_dark = _mat((62, 74, 104), "brushed_metal", 0.0)
    m_slate_mid = _mat((86, 102, 138), "brushed_metal", 0.0)
    m_slate_hi = _mat((114, 132, 168), "brushed_metal", 0.0)
    m_gold_trim = _mat((208, 176, 104), "brushed_metal", 0.0)
    m_bronze = _mat((148, 118, 82), "brushed_metal", 0.0)
    m_geode_deep = _mat((42, 126, 228), "brushed_metal", 0.012)
    m_geode_mid = _mat((68, 198, 250), "brushed_metal", 0.014)
    m_geode_core = _mat((164, 244, 255), "brushed_metal", 0.016)
    m_soul_flame = _mat((82, 232, 255), "brushed_metal", 0.015)

    asm.add_bone("root", None, (0.0, 0.0, 0.0))
    asm.add_bone("dais_base", "root", (0.0, 0.0, 0.0))

    # Running-bond interlocking stone dais tiers (0.14v Y-weld, 0 z-fight, 0 jam, max vol < 5%)
    _add_running_bond_platform(
        asm, "dais_base", "dais_t1",
        -13.5, 13.5, 0.0, 1.50, 2.86, -13.5, 13.5,
        nx_bot=3, nz_bot=3, nx_top=2, nz_top=2,
        mat_bot=m_obs_dark, mat_top=m_slate_mid, surface_group="dais",
    )
    _add_running_bond_platform(
        asm, "dais_base", "dais_t2",
        -8.7, 8.7, 2.72, 3.92, 5.08, -8.7, 8.7,
        nx_bot=3, nz_bot=3, nx_top=2, nz_top=2,
        mat_bot=m_slate_mid, mat_top=m_obs_dark, surface_group="dais",
    )
    _add_running_bond_platform(
        asm, "dais_base", "dais_t3",
        -6.0, 6.0, 4.94, 6.08, 7.14, -6.0, 6.0,
        nx_bot=3, nz_bot=3, nx_top=2, nz_top=2,
        mat_bot=m_obs_dark, mat_top=m_slate_hi, surface_group="dais",
    )

    asm.add_cube(
        "dais_base", "conduit_pedestal", (-3.5, 7.00, -3.5), (3.5, 9.00, 3.5),
        material=m_slate_hi, surface_group="dais",
    )
    for tag, fx, tx, fz, tz in (
        ("n", -1.0, 1.0, -4.36, -3.36),
        ("s", -1.0, 1.0, 3.36, 4.36),
        ("w", -4.36, -3.36, -1.0, 1.0),
        ("e", 3.36, 4.36, -1.0, 1.0),
    ):
        asm.add_cube(
            "dais_base", f"conduit_rib_{tag}", (fx, 7.25, fz), (tx, 8.75, tz),
            material=m_gold_trim, surface_group="trim",
        )
    asm.add_cube(
        "dais_base", "conduit_rune_cap", (-2.5, 8.86, -2.5), (2.5, 10.00, 2.5),
        material=m_geode_core, emissive=True, surface_group="conduit",
    )

    # 4 cardinal 2-step sanctuary stairs (step_low flush at dais edge -> 0 zf; step_high 0.14v welded)
    stair_specs = (
        ("north", (-3.5, 0.0, -16.0), (3.5, 1.15, -13.50), (-3.0, 1.01, -14.8), (3.0, 2.30, -13.36)),
        ("south", (-3.5, 0.0, 13.50), (3.5, 1.15, 16.0), (-3.0, 1.01, 13.36), (3.0, 2.30, 14.8)),
        ("west", (-16.0, 0.0, -3.5), (-13.50, 1.15, 3.5), (-14.8, 1.01, -3.0), (-13.36, 2.30, 3.0)),
        ("east", (13.50, 0.0, -3.5), (16.0, 1.15, 3.5), (13.36, 1.01, -3.0), (14.8, 2.30, 3.0)),
    )
    for tag, lo_f, lo_t, hi_f, hi_t in stair_specs:
        asm.add_cube(
            "dais_base", f"step_low_{tag}", lo_f, lo_t,
            material=m_slate_mid, surface_group="dais",
        )
        asm.add_cube(
            "dais_base", f"step_high_{tag}", hi_f, hi_t,
            material=m_slate_hi, surface_group="dais",
        )

    # Gold corner inlay accents welded 0.14v into tier 2 and tier 3 tops
    for tag, sx, sz in (("nw", -1, -1), ("ne", 1, -1), ("sw", -1, 1), ("se", 1, 1)):
        cx = sx * 7.1
        cz = sz * 7.1
        asm.add_cube(
            "dais_base", f"dais_gold_trim_{tag}",
            (cx - 1.0, 4.94, cz - 1.0), (cx + 1.0, 5.94, cz + 1.0),
            material=m_gold_trim, surface_group="trim",
        )
        bx = sx * 4.5
        bz = sz * 4.5
        asm.add_cube(
            "dais_base", f"dais_t3_stud_{tag}",
            (bx - 0.75, 7.00, bz - 0.75), (bx + 0.75, 8.00, bz + 0.75),
            material=m_bronze, surface_group="trim",
        )

    # 4 corner soul-lantern pylons seated cleanly on dais tier 1 (welded 0.14v each step)
    pylon_coords = (
        ("nw", -11.0, -11.0, -1.0),
        ("ne", 11.0, -11.0, -1.0),
        ("sw", -11.0, 11.0, 1.0),
        ("se", 11.0, 11.0, 1.0),
    )
    banner_painter = _paint_sanctuary_banner(
        (42, 66, 114), (206, 178, 108), (84, 232, 255)
    )
    for tag, px, pz, z_out in pylon_coords:
        asm.add_cube(
            "dais_base", f"pylon_foot_{tag}",
            (px - 1.6, 2.72, pz - 1.6), (px + 1.6, 4.72, pz + 1.6),
            material=m_slate_mid, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_plinth_{tag}",
            (px - 1.3, 4.58, pz - 1.3), (px + 1.3, 5.58, pz + 1.3),
            material=m_bronze, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_shaft_low_{tag}",
            (px - 1.0, 5.44, pz - 1.0), (px + 1.0, 9.94, pz + 1.0),
            material=m_obs_dark, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_mid_band_{tag}",
            (px - 1.3, 9.80, pz - 1.3), (px + 1.3, 10.80, pz + 1.3),
            material=m_gold_trim, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_shaft_high_{tag}",
            (px - 1.0, 10.66, pz - 1.0), (px + 1.0, 14.16, pz + 1.0),
            material=m_obs_dark, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_collar_{tag}",
            (px - 1.5, 14.02, pz - 1.5), (px + 1.5, 15.02, pz + 1.5),
            material=m_bronze, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_soul_core_{tag}",
            (px - 1.0, 14.88, pz - 1.0), (px + 1.0, 17.88, pz + 1.0),
            material=m_soul_flame, emissive=True, surface_group="lanterns",
        )
        asm.add_cube(
            "dais_base", f"pylon_cap_{tag}",
            (px - 1.5, 17.74, pz - 1.5), (px + 1.5, 19.24, pz + 1.5),
            material=m_slate_hi, surface_group="pylons",
        )
        asm.add_cube(
            "dais_base", f"pylon_spire_{tag}",
            (px - 1.0, 19.10, pz - 1.0), (px + 1.0, 21.10, pz + 1.0),
            material=m_gold_trim, surface_group="pylons",
        )
        # Banner bracket arm welded 0.14v into pylon_collar
        arm_z_in = pz + z_out * 1.36
        arm_z_out = pz + z_out * 2.50
        asm.add_cube(
            "dais_base", f"pylon_banner_arm_{tag}",
            (px - 0.5, 14.06, min(arm_z_in, arm_z_out)),
            (px + 0.5, 15.00, max(arm_z_in, arm_z_out)),
            material=m_gold_trim, surface_group="pylons",
        )
        # 2-link hanging banner touching bracket arm at 0.00v with natural wind rest drape
        bz = arm_z_out
        b1 = f"pylon_banner_{tag}1"
        b2 = f"pylon_banner_{tag}2"
        asm.add_bone(b1, "dais_base", (px, 14.06, bz), rotation=(z_out * -4.0, 0.0, 2.0 if px < 0 else -2.0))
        asm.add_bone(b2, b1, (px, 10.06, bz), rotation=(z_out * -3.0, 0.0, 1.5 if px < 0 else -1.5))
        asm.add_cube(
            b1, f"sanctuary_banner_upper_{tag}",
            (px - 1.5, 10.06, bz), (px + 1.5, 14.06, bz),
            material=m_obs_dark, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": banner_painter},
            surface_group="banners",
        )
        asm.add_cube(
            b2, f"sanctuary_banner_lower_{tag}",
            (px - 1.5, 6.06, bz), (px + 1.5, 10.06, bz),
            material=m_obs_dark, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": banner_painter},
            surface_group="banners",
        )

    # Luminous crystal conduit stem linking pedestal to geode keel (0.14v welded both ends)
    asm.add_bone("geode_tether", "dais_base", (0.0, 9.93, 0.0))
    asm.add_cube(
        "geode_tether", "conduit_crystal_stem",
        (-1.0, 9.86, -1.0), (1.0, 14.86, 1.0),
        material=m_geode_mid, emissive=True, surface_group="tether",
    )
    asm.add_cube(
        "geode_tether", "geode_tether_veil_front",
        (-2.5, 10.0, -1.035), (2.5, 14.7, -1.035),
        material=m_geode_core, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_geode_tether_veil},
        surface_group="tether",
    )
    asm.add_cube(
        "geode_tether", "geode_tether_veil_back",
        (-2.5, 10.0, 1.035), (2.5, 14.7, 1.035),
        material=m_geode_core, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_geode_tether_veil},
        surface_group="tether",
    )

    # Central Primordial Blue Geode crystalline cluster seated cleanly on conduit stem
    asm.add_bone("geode_core", "geode_tether", (0.0, 14.79, 0.0))
    asm.add_cube(
        "geode_core", "geode_keel_tip", (-1.5, 14.72, -1.5), (1.5, 16.72, 1.5),
        material=m_geode_deep,
        custom_face_painters={"*": _paint_geode_vein_glow},
        surface_group="geode",
    )
    asm.add_cube(
        "geode_core", "geode_heart_prism", (-2.5, 16.58, -2.5), (2.5, 22.58, 2.5),
        material=m_geode_core, emissive=True, surface_group="geode",
    )
    asm.add_cube(
        "geode_core", "geode_crown_tip", (-1.5, 22.44, -1.5), (1.5, 25.44, 1.5),
        material=m_geode_mid,
        custom_face_painters={"*": _paint_geode_vein_glow},
        surface_group="geode",
    )
    asm.add_cube(
        "geode_core", "geode_apex_needle", (-1.0, 25.30, -1.0), (1.0, 27.30, 1.0),
        material=m_geode_core, emissive=True, surface_group="geode",
    )
    # 4 outer crystal prisms anchored cleanly to geode_heart_prism via crystal spurs (0.14v weld, 0 jam)
    spur_prism_specs = (
        ("n", (-0.75, 18.8, -3.50), (0.75, 20.3, -2.36), (-1.0, 17.5, -5.36), (1.0, 21.5, -3.36), "z", -5.36),
        ("s", (-0.75, 18.8, 2.36), (0.75, 20.3, 3.50), (-1.0, 17.5, 3.36), (1.0, 21.5, 5.36), "z", 5.36),
        ("w", (-3.50, 18.8, -0.75), (-2.36, 20.3, 0.75), (-5.36, 17.5, -1.0), (-3.36, 21.5, 1.0), "x", -5.36),
        ("e", (2.36, 18.8, -0.75), (3.50, 20.3, 0.75), (3.36, 17.5, -1.0), (5.36, 21.5, 1.0), "x", 5.36),
    )
    for tag, sf, st, pf, pt, fin_ax, fin_pos in spur_prism_specs:
        asm.add_cube(
            "geode_core", f"geode_spur_{tag}", sf, st,
            material=m_geode_deep, surface_group="geode",
        )
        asm.add_cube(
            "geode_core", f"geode_prism_{tag}", pf, pt,
            material=m_geode_mid,
            custom_face_painters={"*": _paint_geode_vein_glow},
            surface_group="geode",
        )
        if fin_ax == "z":
            asm.add_cube(
                "geode_core", f"geode_crest_fin_{tag}",
                (-1.0, 21.5, fin_pos), (1.0, 24.5, fin_pos),
                material=m_geode_core, is_alpha_plane=True, plane_axis="z",
                custom_face_painters={"*": _paint_shard_trail_fin},
                surface_group="geode",
            )
        else:
            asm.add_cube(
                "geode_core", f"geode_crest_fin_{tag}",
                (fin_pos, 21.5, -1.0), (fin_pos, 24.5, 1.0),
                material=m_geode_core, is_alpha_plane=True, plane_axis="x",
                custom_face_painters={"*": _paint_shard_trail_fin},
                surface_group="geode",
            )

    # Dual counter-rotating 0.0v alpha-cutout astral rune halo rings (halo token -> ambient VFX)
    asm.add_bone("blue_geode_halo_outer", "geode_core", (0.0, 15.10, 0.0), rotation=(3.0, 15.0, -2.0))
    asm.add_cube(
        "blue_geode_halo_outer", "blue_geode_halo_outer_sigil",
        (-9.5, 15.10, -9.5), (9.5, 15.10, 9.5),
        material=m_geode_core, is_alpha_plane=True, plane_axis="y",
        custom_face_painters={"*": _paint_astral_rune_halo(outer=True)},
        surface_group="halos",
    )

    asm.add_bone("blue_geode_halo_inner", "geode_core", (0.0, 26.20, 0.0), rotation=(-3.0, 30.0, 2.0))
    asm.add_cube(
        "blue_geode_halo_inner", "blue_geode_halo_inner_sigil",
        (-6.5, 26.20, -6.5), (6.5, 26.20, 6.5),
        material=m_geode_core, is_alpha_plane=True, plane_axis="y",
        custom_face_painters={"*": _paint_astral_rune_halo(outer=False)},
        surface_group="halos",
    )

    # Floating crystal wisp ribbons anchored on outer halo rim (halo token -> ambient VFX, 0 idle leak)
    for side, sx in (("l", -7.5), ("r", 7.5)):
        s1 = f"halo_shard_{side}1"
        s2 = f"halo_shard_{side}2"
        asm.add_bone(s1, "blue_geode_halo_outer", (sx, 15.10, 0.0), rotation=(0.0, 0.0, 5.0 if sx < 0 else -5.0))
        asm.add_bone(s2, s1, (sx, 18.60, 0.0), rotation=(0.0, 0.0, 4.0 if sx < 0 else -4.0))
        asm.add_cube(
            s1, f"halo_shard_fin_lower_{side}",
            (sx - 1.2, 15.10, 0.0), (sx + 1.2, 18.60, 0.0),
            material=m_geode_core, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": _paint_shard_trail_fin},
            surface_group="shards",
        )
        asm.add_cube(
            s2, f"halo_shard_fin_upper_{side}",
            (sx - 1.0, 18.60, 0.0), (sx + 1.0, 22.10, 0.0),
            material=m_geode_core, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": _paint_shard_trail_fin},
            surface_group="shards",
        )

    asm.add_ao_crease((0.0, 2.8, 0.0), (11.0, 1.0, 11.0), strength=0.040, surface_group="dais")
    asm.add_ao_crease((0.0, 7.0, 0.0), (4.5, 0.9, 4.5), strength=0.040, surface_group="dais")

    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "geode_tether": {
            "scale": [
                (0.0, (1.0, 1.0, 1.0)),
                (1.0, (1.04, 1.02, 1.04)),
                (2.0, (0.98, 1.00, 0.98)),
                (3.0, (1.04, 1.02, 1.04)),
                (4.0, (1.0, 1.0, 1.0)),
            ],
        },
        "geode_core": {
            "rotation": [
                (0.0, (0.0, 0.0, 0.0)),
                (1.0, (2.0, 90.0, -2.0)),
                (2.0, (0.0, 180.0, 0.0)),
                (3.0, (-2.0, 270.0, 2.0)),
                (4.0, (0.0, 360.0, 0.0)),
            ],
            "scale": [
                (0.0, (1.0, 1.0, 1.0)),
                (1.0, (1.04, 1.05, 1.04)),
                (2.0, (0.98, 0.98, 0.98)),
                (3.0, (1.04, 1.05, 1.04)),
                (4.0, (1.0, 1.0, 1.0)),
            ],
        },
        "blue_geode_halo_outer": {
            "rotation": [
                (0.0, (0.0, 0.0, 0.0)),
                (1.0, (2.5, 90.0, -2.0)),
                (2.0, (0.0, 180.0, 0.0)),
                (3.0, (-2.5, 270.0, 2.0)),
                (4.0, (0.0, 360.0, 0.0)),
            ],
        },
        "blue_geode_halo_inner": {
            "rotation": [
                (0.0, (0.0, 0.0, 0.0)),
                (1.0, (-3.0, -180.0, 2.5)),
                (2.0, (0.0, -360.0, 0.0)),
                (3.0, (3.0, -540.0, -2.5)),
                (4.0, (0.0, -720.0, 0.0)),
            ],
        },
        "halo_shard_l1": {
            "rotation": _wave_track(4.0, 0.25, (6.0, 0.0, 9.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "halo_shard_l2": {
            "rotation": _wave_track(4.0, 0.25, (9.0, 0.0, 13.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "halo_shard_r1": {
            "rotation": _wave_track(4.0, 0.25, (-6.0, 0.0, -9.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "halo_shard_r2": {
            "rotation": _wave_track(4.0, 0.25, (-9.0, 0.0, -13.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "pylon_banner_nw1": {
            "rotation": _wave_track(4.0, 0.25, (8.0, 0.0, 3.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "pylon_banner_nw2": {
            "rotation": _wave_track(4.0, 0.25, (12.0, 0.0, 4.5), phase_lag_sec=0.10, cycles=2.0),
        },
        "pylon_banner_ne1": {
            "rotation": _wave_track(4.0, 0.25, (8.0, 0.0, -3.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "pylon_banner_ne2": {
            "rotation": _wave_track(4.0, 0.25, (12.0, 0.0, -4.5), phase_lag_sec=0.10, cycles=2.0),
        },
        "pylon_banner_sw1": {
            "rotation": _wave_track(4.0, 0.25, (-8.0, 0.0, 3.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "pylon_banner_sw2": {
            "rotation": _wave_track(4.0, 0.25, (-12.0, 0.0, 4.5), phase_lag_sec=0.10, cycles=2.0),
        },
        "pylon_banner_se1": {
            "rotation": _wave_track(4.0, 0.25, (-8.0, 0.0, -3.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "pylon_banner_se2": {
            "rotation": _wave_track(4.0, 0.25, (-12.0, 0.0, -4.5), phase_lag_sec=0.10, cycles=2.0),
        },
    }
    asm.add_animation("idle", 4.0, "loop", idle_tracks)

    shard_l1_surge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.50, (-6.0, 0.0, -14.0)),
        (0.85, (12.0, 0.0, 28.0)),
        (1.20, (12.0, 0.0, 28.0)),
        (1.75, (-4.0, 0.0, -6.0)),
        (2.40, (0.0, 0.0, 0.0)),
    ]
    shard_r1_surge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.50, (6.0, 0.0, 14.0)),
        (0.85, (-12.0, 0.0, -28.0)),
        (1.20, (-12.0, 0.0, -28.0)),
        (1.75, (4.0, 0.0, 6.0)),
        (2.40, (0.0, 0.0, 0.0)),
    ]
    banner_n_surge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.50, (-10.0, 0.0, 0.0)),
        (0.85, (28.0, 0.0, 6.0)),
        (1.20, (28.0, 0.0, 6.0)),
        (1.75, (-6.0, 0.0, -2.0)),
        (2.40, (0.0, 0.0, 0.0)),
    ]
    banner_s_surge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.50, (10.0, 0.0, 0.0)),
        (0.85, (-28.0, 0.0, -6.0)),
        (1.20, (-28.0, 0.0, -6.0)),
        (1.75, (6.0, 0.0, 2.0)),
        (2.40, (0.0, 0.0, 0.0)),
    ]
    surge_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "geode_tether": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.50, (0.90, 0.95, 0.90)),
                (0.85, (1.20, 1.12, 1.20)),
                (1.20, (1.20, 1.12, 1.20)),
                (2.40, (1.0, 1.0, 1.0)),
            ],
        },
        "geode_core": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (0.0, -28.0, 0.0)),
                (0.85, (4.0, 210.0, -3.0)),
                (1.20, (4.0, 218.0, -3.0)),
                (1.80, (0.0, 330.0, 0.0)),
                (2.40, (0.0, 360.0, 0.0)),
            ],
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.50, (0.92, 0.92, 0.92)),
                (0.85, (1.22, 1.26, 1.22)),
                (1.20, (1.22, 1.26, 1.22)),
                (1.80, (1.03, 1.03, 1.03)),
                (2.40, (1.0, 1.0, 1.0)),
            ],
        },
        "blue_geode_halo_outer": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (-5.0, -35.0, 0.0)),
                (0.85, (9.0, 290.0, 6.0)),
                (1.20, (9.0, 300.0, 6.0)),
                (2.40, (0.0, 360.0, 0.0)),
            ],
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.50, (0.88, 1.0, 0.88)),
                (0.85, (1.18, 1.0, 1.18)),
                (1.20, (1.18, 1.0, 1.18)),
                (2.40, (1.0, 1.0, 1.0)),
            ],
        },
        "blue_geode_halo_inner": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (6.0, 45.0, -5.0)),
                (0.85, (-12.0, -390.0, 10.0)),
                (1.20, (-12.0, -400.0, 10.0)),
                (2.40, (0.0, -360.0, 0.0)),
            ],
        },
        "halo_shard_l1": {"rotation": shard_l1_surge},
        "halo_shard_l2": {"rotation": _lagged_action_track(shard_l1_surge, 2.40, 0.10, 1.20)},
        "halo_shard_r1": {"rotation": shard_r1_surge},
        "halo_shard_r2": {"rotation": _lagged_action_track(shard_r1_surge, 2.40, 0.10, 1.20)},
        "pylon_banner_nw1": {"rotation": banner_n_surge},
        "pylon_banner_nw2": {"rotation": _lagged_action_track(banner_n_surge, 2.40, 0.10, 1.25)},
        "pylon_banner_ne1": {"rotation": banner_n_surge},
        "pylon_banner_ne2": {"rotation": _lagged_action_track(banner_n_surge, 2.40, 0.10, 1.25)},
        "pylon_banner_sw1": {"rotation": banner_s_surge},
        "pylon_banner_sw2": {"rotation": _lagged_action_track(banner_s_surge, 2.40, 0.10, 1.25)},
        "pylon_banner_se1": {"rotation": banner_s_surge},
        "pylon_banner_se2": {"rotation": _lagged_action_track(banner_s_surge, 2.40, 0.10, 1.25)},
    }
    asm.add_animation("geode_surge", 2.4, "once", surge_tracks)

    return asm.build()


# ---------------------------------------------------------------------------
# 4. Model 2: returned_veyra_infirmary_awakening_scene
# ---------------------------------------------------------------------------


def build_returned_veyra_infirmary_awakening_scene() -> Dict[str, Any]:
    """Build Prologue Scene 5 Infirmary Awakening diorama with Returned Leader Veyra."""
    asm = oss.CleanSkinAssembler(
        "returned_veyra_infirmary_awakening_scene",
        default_td=2.0,
    )

    m_oak_dark = _mat((118, 84, 54), "silk_cloth", 0.004)
    m_birch = _mat((202, 170, 128), "silk_cloth", 0.005)
    m_stone_floor = _mat((126, 130, 140), "brushed_metal", 0.0)
    m_ivory_linen = _mat((238, 234, 224), "silk_cloth", 0.006)
    m_navy_blanket = _mat((44, 66, 108), "silk_cloth", 0.005)
    m_rug_navy = _mat((52, 70, 104), "silk_cloth", 0.005)
    m_rug_trim = _mat((178, 152, 104), "silk_cloth", 0.005)
    m_brass = _mat((202, 172, 98), "brushed_metal", 0.0)
    m_cyan_vial = _mat((56, 228, 255), "brushed_metal", 0.015)
    m_amber_vial = _mat((255, 174, 58), "brushed_metal", 0.015)
    m_herb_green = _mat((84, 176, 118), "silk_cloth", 0.005)
    m_mortar = _mat((162, 166, 174), "brushed_metal", 0.0)

    m_veyra_cloak = _mat((46, 64, 98), "silk_cloth", 0.006)
    m_veyra_tunic = _mat((62, 82, 118), "silk_cloth", 0.006)
    m_veyra_silver = _mat((204, 216, 234), "brushed_metal", 0.0)
    m_veyra_boots = _mat((50, 56, 72), "silk_cloth", 0.004)
    m_veyra_hair = _mat((212, 218, 238), "silky_hair", 0.005)

    asm.add_bone("root", None, (0.0, 0.0, 0.0))
    asm.add_bone("infirmary_floor", "root", (0.0, 0.0, 0.0))

    # Running-bond two-course stone & birch floor (0.14v Y-weld, 0 z-fight, max vol < 8%)
    _add_running_bond_platform(
        asm, "infirmary_floor", "floor_tile",
        -16.0, 16.0, 0.0, 1.60, 2.50, -11.5, 11.5,
        nx_bot=4, nz_bot=3, nx_top=5, nz_top=4,
        mat_bot=m_stone_floor, mat_top=m_birch, surface_group="floor",
    )
    # 4 oak baseboard trim moldings + rear wainscot plinth welded 0.14v along floor perimeter
    asm.add_cube(
        "infirmary_floor", "floor_trim_n", (-15.0, 2.36, -11.3), (15.0, 3.20, -10.5),
        material=m_oak_dark, surface_group="floor",
    )
    asm.add_cube(
        "infirmary_floor", "floor_trim_s", (-15.0, 2.36, 10.5), (15.0, 3.60, 11.3),
        material=m_oak_dark, surface_group="floor",
    )
    # Low infirmary wainscot backing wall along rear edge (+Z) for richer diorama framing & volume balance
    for idx, wx0, wx1 in (
        (0, -14.8, -7.8),
        (1, -7.4, -0.4),
        (2, 0.0, 7.0),
        (3, 7.4, 14.8),
    ):
        asm.add_cube(
            "infirmary_floor", f"wainscot_panel_{idx}",
            (wx0, 3.46, 10.55), (wx1, 8.20, 11.45),
            material=m_birch, surface_group="floor",
        )
    asm.add_cube(
        "infirmary_floor", "wainscot_cap_rail", (-15.0, 8.06, 10.35), (15.0, 9.06, 11.55),
        material=m_oak_dark, surface_group="floor",
    )
    asm.add_cube(
        "infirmary_floor", "floor_trim_w", (-15.8, 2.36, -10.3), (-15.0, 3.10, 10.3),
        material=m_oak_dark, surface_group="floor",
    )
    asm.add_cube(
        "infirmary_floor", "floor_trim_e", (15.0, 2.36, -10.3), (15.8, 3.10, 10.3),
        material=m_oak_dark, surface_group="floor",
    )

    # 3-panel woven bedside rug welded 0.14v into birch floor (strictly clear of seams & stand x <= 8.0)
    asm.add_cube(
        "infirmary_floor", "bedside_rug_center", (-1.0, 2.38, -4.5), (7.7, 3.50, 1.0),
        material=m_rug_navy, surface_group="rug",
    )
    asm.add_cube(
        "infirmary_floor", "bedside_rug_trim_n", (-0.6, 2.30, -6.5), (7.3, 3.34, -4.36),
        material=m_rug_trim, surface_group="rug",
    )
    asm.add_cube(
        "infirmary_floor", "bedside_rug_trim_s", (-0.6, 2.30, 0.86), (7.3, 3.34, 3.0),
        material=m_rug_trim, surface_group="rug",
    )

    # --- Citadel Infirmary Bed on viewer-left (welded 0.14v into floor) ---
    asm.add_bone("infirmary_bed", "infirmary_floor", (-7.5, 2.43, 0.5))
    bed_posts = (
        ("fl", -13.0, -7.0, 9.0),
        ("fr", -2.5, -7.0, 9.0),
        ("bl", -13.0, 8.0, 12.0),
        ("br", -2.5, 8.0, 12.0),
    )
    for tag, bx, bz, top_y in bed_posts:
        asm.add_cube(
            "infirmary_bed", f"bed_post_{tag}",
            (bx - 0.5, 2.36, bz - 0.5), (bx + 0.5, top_y, bz + 0.5),
            material=m_oak_dark, surface_group="bed_wood",
        )
        asm.add_cube(
            "infirmary_bed", f"bed_finial_{tag}",
            (bx - 0.65, top_y - 0.14, bz - 0.65), (bx + 0.65, top_y + 0.86, bz + 0.65),
            material=m_brass, surface_group="bed_wood",
        )
    # Headboard rails & slats welded 0.14v into back posts (inset in Z so zero z-fight)
    asm.add_cube(
        "infirmary_bed", "bed_head_rail_low", (-12.64, 5.40, 7.58), (-2.86, 6.60, 8.42),
        material=m_oak_dark, surface_group="bed_wood",
    )
    asm.add_cube(
        "infirmary_bed", "bed_head_rail_top", (-12.64, 10.60, 7.58), (-2.86, 11.80, 8.42),
        material=m_oak_dark, surface_group="bed_wood",
    )
    for idx, sx in enumerate((-10.8, -7.75, -4.7)):
        asm.add_cube(
            "infirmary_bed", f"bed_head_slat_{idx}",
            (sx - 0.8, 6.46, 7.64), (sx + 0.8, 10.74, 8.36),
            material=m_birch, surface_group="bed_wood",
        )
    # Footboard panel welded 0.14v into front posts
    asm.add_cube(
        "infirmary_bed", "bed_footboard_panel", (-12.64, 5.50, -7.42), (-2.86, 8.50, -6.58),
        material=m_birch, surface_group="bed_wood",
    )
    # Side bed rails + 2-part frame platform welded 0.14v into posts
    asm.add_cube(
        "infirmary_bed", "bed_rail_west", (-13.3, 4.00, -6.54), (-12.46, 5.50, 7.54),
        material=m_oak_dark, surface_group="bed_wood",
    )
    asm.add_cube(
        "infirmary_bed", "bed_rail_east", (-3.04, 4.00, -6.54), (-2.2, 5.50, 7.54),
        material=m_oak_dark, surface_group="bed_wood",
    )
    asm.add_cube(
        "infirmary_bed", "bed_frame_front", (-12.60, 4.14, -6.60), (-2.90, 5.36, 0.50),
        material=m_oak_dark, surface_group="bed_wood",
    )
    asm.add_cube(
        "infirmary_bed", "bed_frame_back", (-12.50, 4.24, 0.36), (-3.00, 5.46, 7.60),
        material=m_oak_dark, surface_group="bed_wood",
    )
    # 2-part quilted mattress (welded 0.14v into frame & each other, max vol < 5%)
    asm.add_cube(
        "infirmary_bed", "bed_mattress_foot", (-12.10, 5.22, -6.10), (-3.40, 7.90, 0.60),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_mattress_head", (-11.96, 5.32, 0.46), (-3.54, 8.00, 7.10),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    # Twin pillows + navy blanket + folded cuff welded 0.14v into mattress
    asm.add_cube(
        "infirmary_bed", "bed_pillow_l", (-11.4, 7.86, 3.6), (-8.0, 9.40, 6.8),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_pillow_r", (-7.5, 7.86, 3.6), (-4.1, 9.40, 6.8),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_navy_blanket", (-11.6, 7.76, -5.9), (-3.9, 9.00, 1.5),
        material=m_navy_blanket, surface_group="bed_blanket",
    )
    asm.add_cube(
        "infirmary_bed", "bed_blanket_fold", (-11.4, 7.86, 1.36), (-4.1, 9.40, 2.9),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    # 0.0v lace bedskirts hanging strictly below bed rails (y=2.5..4.0 -> 0.00v touch, 0 z-fight!)
    valence_painter = _paint_cloak_hem_ribbon(
        (228, 224, 214), (176, 184, 202), (96, 218, 248)
    )
    asm.add_cube(
        "infirmary_bed", "bed_lace_hem_east",
        (-2.2, 2.5, -6.0), (-2.2, 4.0, 7.0),
        material=m_ivory_linen, is_alpha_plane=True, plane_axis="x",
        td_override=2.2,
        custom_face_painters={"*": valence_painter},
        surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_lace_hem_west",
        (-13.3, 2.5, -6.0), (-13.3, 4.0, 7.0),
        material=m_ivory_linen, is_alpha_plane=True, plane_axis="x",
        td_override=2.2,
        custom_face_painters={"*": valence_painter},
        surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_lace_hem_south",
        (-12.0, 2.5, -6.6), (-3.5, 4.0, -6.6),
        material=m_ivory_linen, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": valence_painter},
        surface_group="bed_linen",
    )
    asm.add_cube(
        "infirmary_bed", "bed_lace_hem_north",
        (-12.0, 2.5, 7.55), (-3.5, 4.0, 7.55),
        material=m_ivory_linen, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": valence_painter},
        surface_group="bed_linen",
    )

    # --- Apothecary Medical Stand on rear-right (strictly x >= 8.5, welded 0.14v) ---
    asm.add_bone("medical_stand", "infirmary_floor", (11.5, 2.43, 5.5))
    for tag, sx, sz in (("fl", 9.5, 3.5), ("fr", 13.5, 3.5), ("bl", 9.5, 7.5), ("br", 13.5, 7.5)):
        asm.add_cube(
            "medical_stand", f"stand_leg_{tag}",
            (sx - 0.5, 2.36, sz - 0.5), (sx + 0.5, 11.64, sz + 0.5),
            material=m_oak_dark, surface_group="stand",
        )
    asm.add_cube(
        "medical_stand", "stand_lower_shelf", (9.86, 5.50, 3.86), (13.14, 6.50, 7.14),
        material=m_birch, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "stand_towel_bot", (10.2, 6.36, 4.3), (12.4, 7.16, 6.5),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    asm.add_cube(
        "medical_stand", "stand_towel_top", (10.4, 7.02, 4.5), (12.2, 7.72, 6.3),
        material=m_navy_blanket, surface_group="bed_blanket",
    )
    asm.add_cube(
        "medical_stand", "stand_herb_jar", (12.5, 6.36, 5.6), (13.5, 8.20, 6.6),
        material=m_herb_green, surface_group="vials",
    )
    asm.add_cube(
        "medical_stand", "stand_herb_cork", (12.65, 8.06, 5.75), (13.35, 8.86, 6.45),
        material=m_oak_dark, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "stand_table_top", (8.5, 11.50, 2.5), (14.5, 12.50, 8.5),
        material=m_birch, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "stand_drawer_front", (9.8, 9.60, 2.8), (13.2, 11.64, 3.64),
        material=m_oak_dark, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "stand_drawer_knob", (11.1, 10.2, 2.2), (11.9, 11.0, 2.94),
        material=m_brass, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "apothecary_mortar", (12.0, 12.36, 5.5), (14.0, 14.00, 7.5),
        material=m_mortar, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "apothecary_pestle", (12.5, 13.86, 6.0), (13.5, 16.36, 7.0),
        material=m_oak_dark, surface_group="stand",
    )
    # Bedside brass candle holder & wax taper welded 0.14v onto tabletop
    asm.add_cube(
        "medical_stand", "candle_saucer", (12.7, 12.36, 3.3), (14.1, 13.06, 4.7),
        material=m_brass, surface_group="stand",
    )
    asm.add_cube(
        "medical_stand", "candle_taper", (12.9, 12.92, 3.5), (13.9, 15.02, 4.5),
        material=m_ivory_linen, surface_group="bed_linen",
    )
    asm.add_cube(
        "medical_stand", "candle_ember_tip", (13.0, 14.88, 3.6), (13.8, 15.70, 4.4),
        material=m_amber_vial, emissive=True, surface_group="vials",
    )
    candle_flame_painter = _paint_flame_plume((255, 174, 52), (255, 244, 180))
    asm.add_cube(
        "medical_stand", "candle_flame_plume", (12.6, 15.70, 3.96), (14.2, 17.70, 3.96),
        material=m_amber_vial, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": candle_flame_painter},
        surface_group="vials",
    )
    asm.add_cube(
        "medical_stand", "candle_flame_plume_b", (12.6, 15.70, 4.04), (14.2, 17.80, 4.04),
        material=m_amber_vial, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": candle_flame_painter},
        surface_group="vials",
    )

    asm.add_bone("vial_cyan_group", "medical_stand", (9.75, 12.43, 4.25))
    asm.add_cube(
        "vial_cyan_group", "healing_vial_cyan", (9.0, 12.36, 3.5), (10.5, 15.50, 5.0),
        material=m_cyan_vial, emissive=True, surface_group="vials",
    )
    asm.add_cube(
        "vial_cyan_group", "healing_vial_cyan_cork", (9.25, 15.36, 3.75), (10.25, 16.50, 4.75),
        material=m_oak_dark, surface_group="vials",
    )
    asm.add_cube(
        "vial_cyan_group", "vial_cyan_vapor_wisp", (8.75, 16.50, 4.25), (10.75, 19.50, 4.25),
        material=m_cyan_vial, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": _paint_potion_vapor((74, 232, 255))},
        surface_group="vials",
    )

    asm.add_bone("vial_amber_group", "medical_stand", (11.75, 12.43, 4.25))
    asm.add_cube(
        "vial_amber_group", "healing_vial_amber", (11.0, 12.36, 3.5), (12.5, 15.00, 5.0),
        material=m_amber_vial, emissive=True, surface_group="vials",
    )
    asm.add_cube(
        "vial_amber_group", "healing_vial_amber_cork", (11.25, 14.86, 3.75), (12.25, 16.00, 4.75),
        material=m_oak_dark, surface_group="vials",
    )
    asm.add_cube(
        "vial_amber_group", "vial_amber_vapor_wisp", (10.75, 16.00, 4.25), (12.75, 18.50, 4.25),
        material=m_amber_vial, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": _paint_potion_vapor((255, 188, 72))},
        surface_group="vials",
    )

    # --- Returned Leader Veyra standing bedside on rug (y = 3.50, boots touch rug at 0.00v!) ---
    vx = 3.5
    vz = -2.0
    vy0 = 3.5

    asm.add_bone("veyra_pelvis", "root", (vx, vy0 + 10.0, vz))
    asm.add_cube(
        "veyra_pelvis", "veyra_hips",
        (vx - 3.0, vy0 + 9.40, vz - 1.6), (vx + 3.0, vy0 + 11.20, vz + 1.6),
        material=m_veyra_cloak, surface_group="veyra_body",
    )

    # Grounded legs flush on bedside_rug_center (y=3.50) and socket-plugged into veyra_hips
    asm.add_bone("veyra_leg_l", "veyra_pelvis", (vx + 1.75, vy0 + 9.55, vz))
    asm.add_cube(
        "veyra_leg_l", "veyra_thigh_l",
        (vx + 0.60, vy0 + 4.40, vz - 1.35), (vx + 2.90, vy0 + 9.75, vz + 1.35),
        material=m_veyra_cloak, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_leg_l", "veyra_boot_l",
        (vx + 0.45, vy0, vz - 1.50), (vx + 3.05, vy0 + 4.54, vz + 1.50),
        material=m_veyra_boots, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_leg_l", "veyra_boot_cuff_l",
        (vx + 0.45, vy0 + 3.55, vz - 1.50), (vx + 3.05, vy0 + 4.30, vz + 1.50),
        material=m_veyra_silver, inflate=0.18, surface_group="veyra_body",
    )

    asm.add_bone("veyra_leg_r", "veyra_pelvis", (vx - 1.75, vy0 + 9.55, vz))
    asm.add_cube(
        "veyra_leg_r", "veyra_thigh_r",
        (vx - 2.90, vy0 + 4.40, vz - 1.35), (vx - 0.60, vy0 + 9.75, vz + 1.35),
        material=m_veyra_cloak, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_leg_r", "veyra_boot_r",
        (vx - 3.05, vy0, vz - 1.50), (vx - 0.45, vy0 + 4.54, vz + 1.50),
        material=m_veyra_boots, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_leg_r", "veyra_boot_cuff_r",
        (vx - 3.05, vy0 + 3.55, vz - 1.50), (vx - 0.45, vy0 + 4.30, vz + 1.50),
        material=m_veyra_silver, inflate=0.18, surface_group="veyra_body",
    )

    # Torso & fitted silver-navy citadel tunic + belt clasp (narrower waist plug into hips)
    asm.add_bone("veyra_torso", "veyra_pelvis", (vx, vy0 + 11.05, vz))
    asm.add_cube(
        "veyra_torso", "veyra_waist_belt",
        (vx - 2.75, vy0 + 10.85, vz - 1.40), (vx + 2.75, vy0 + 12.60, vz + 1.40),
        material=m_veyra_silver, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_torso", "veyra_belt_buckle",
        (vx - 0.80, vy0 + 11.10, vz - 1.80), (vx + 0.80, vy0 + 12.30, vz - 1.26),
        material=m_brass, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_torso", "veyra_chest_tunic",
        (vx - 3.00, vy0 + 12.46, vz - 2.00), (vx + 3.00, vy0 + 19.64, vz + 2.00),
        material=m_veyra_tunic, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_torso", "veyra_collar_brooch",
        (vx - 0.85, vy0 + 17.80, vz - 2.50), (vx + 0.85, vy0 + 19.10, vz - 1.86),
        material=m_veyra_silver, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_torso", "veyra_shoulder_mantle",
        (vx - 3.60, vy0 + 19.50, vz - 2.15), (vx + 3.60, vy0 + 21.14, vz + 2.15),
        material=m_veyra_cloak, surface_group="veyra_cloak",
    )
    # Solid rear cloak clasps anchoring ribbons cleanly with 0.00v air gap
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        cx = vx + sgn * 2.90
        asm.add_cube(
            "veyra_torso", f"veyra_cloak_clasp_{side}",
            (cx - 0.50, vy0 + 18.60, vz + 1.86), (cx + 0.50, vy0 + 19.60, vz + 2.60),
            material=m_veyra_silver, surface_group="veyra_cloak",
        )

    # 2-link flowing silver-navy cloak hem + twin cloak ribbons (0.00v touch on mantle/clasps)
    cloak_painter = _paint_cloak_hem_ribbon((42, 60, 94), (198, 212, 232), (68, 226, 255))
    ribbon_painter = _paint_cloak_hem_ribbon((48, 70, 112), (208, 222, 240), (86, 238, 255))

    asm.add_bone("veyra_cloak_back_1", "veyra_torso", (vx, vy0 + 19.50, vz + 2.15), rotation=(4.0, 0.0, 0.0))
    asm.add_bone("veyra_cloak_back_2", "veyra_cloak_back_1", (vx, vy0 + 11.50, vz + 2.15), rotation=(3.0, 0.0, 0.0))
    asm.add_cube(
        "veyra_cloak_back_1", "veyra_cloak_upper_drape",
        (vx - 3.5, vy0 + 11.50, vz + 2.15), (vx + 3.5, vy0 + 19.50, vz + 2.15),
        material=m_veyra_cloak, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": cloak_painter},
        surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_cloak_back_2", "veyra_cloak_lower_hem",
        (vx - 4.0, vy0 + 3.50, vz + 2.15), (vx + 4.0, vy0 + 11.50, vz + 2.15),
        material=m_veyra_cloak, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": cloak_painter},
        surface_group="veyra_cloak",
    )

    for side, sgn in (("l", 1.0), ("r", -1.0)):
        rx = vx + sgn * 2.90
        r1 = f"veyra_ribbon_{side}1"
        r2 = f"veyra_ribbon_{side}2"
        asm.add_bone(r1, "veyra_torso", (rx, vy0 + 18.60, vz + 2.60), rotation=(4.0, 0.0, sgn * 2.0))
        asm.add_bone(r2, r1, (rx, vy0 + 13.50, vz + 2.60), rotation=(3.0, 0.0, sgn * 2.0))
        asm.add_cube(
            r1, f"veyra_cloak_ribbon_{side}_upper",
            (rx - 1.0, vy0 + 13.50, vz + 2.60), (rx + 1.0, vy0 + 18.60, vz + 2.60),
            material=m_veyra_cloak, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": ribbon_painter},
            surface_group="veyra_cloak",
        )
        asm.add_cube(
            r2, f"veyra_cloak_ribbon_{side}_tip",
            (rx - 1.0, vy0 + 8.00, vz + 2.60), (rx + 1.0, vy0 + 13.50, vz + 2.60),
            material=m_veyra_cloak, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": ribbon_painter},
            surface_group="veyra_cloak",
        )
    # Two delicate hip sash alpha ribbons offset 0.035v from hip outer face (0 z-fight, <=0.04v connected)
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        sx = vx + sgn * 3.035
        asm.add_cube(
            "veyra_torso", f"veyra_waist_sash_{side}",
            (sx, vy0 + 7.50, vz - 1.40), (sx, vy0 + 12.46, vz + 1.40),
            material=m_veyra_cloak, is_alpha_plane=True, plane_axis="x",
            td_override=2.2,
            custom_face_painters={"*": ribbon_painter},
            surface_group="veyra_cloak",
        )

    # Neck and Head with 32x32 expressive anime portrait via paint_master_face
    asm.add_bone("veyra_neck", "veyra_torso", (vx, vy0 + 21.05, vz))
    asm.add_cube(
        "veyra_neck", "veyra_neck_col",
        (vx - 1.0, vy0 + 20.80, vz - 1.0), (vx + 1.0, vy0 + 22.80, vz + 1.0),
        material="porcelain_skin", surface_group="veyra_head",
    )

    asm.add_bone("veyra_head", "veyra_neck", (vx, vy0 + 22.62, vz))
    hy0 = vy0 + 22.45
    hy1 = hy0 + 7.00
    asm.add_cube(
        "veyra_head", "head_cranium",
        (vx - 3.25, hy0, vz - 3.25), (vx + 3.25, hy1, vz + 3.25),
        material="porcelain_skin",
        role="face",
        face_style="anime_serene",
        td_override=2.8,
        surface_group="veyra_head",
        face_kwargs={
            "eye_rgb": (48, 214, 255),
            "hair_rgb": (196, 204, 228),
        },
    )
    asm.add_cube(
        "veyra_head", "head_hair_shell",
        (vx - 3.25, hy0, vz - 3.25), (vx + 3.25, hy1, vz + 3.25),
        material=m_veyra_hair,
        inflate=0.30,
        bang_cutout=True,
        surface_group="veyra_hair",
    )
    # Silver-navy hood cowl welded 0.14v cleanly together and anchored to rear hair crown
    asm.add_cube(
        "veyra_head", "veyra_hood_crown",
        (vx - 4.15, hy1 + 0.18, vz - 3.15), (vx + 4.15, hy1 + 1.38, vz + 4.35),
        material=m_veyra_cloak, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_head", "veyra_hood_back",
        (vx - 3.95, hy0 + 0.10, vz + 3.60), (vx + 3.95, hy1 + 0.32, vz + 4.65),
        material=m_veyra_cloak, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_head", "veyra_hood_side_l",
        (vx + 3.60, hy0 + 0.50, vz - 2.15), (vx + 4.65, hy1 + 0.32, vz + 3.74),
        material=m_veyra_cloak, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_head", "veyra_hood_side_r",
        (vx - 4.65, hy0 + 0.50, vz - 2.15), (vx - 3.60, hy1 + 0.32, vz + 3.74),
        material=m_veyra_cloak, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_head", "veyra_hood_trim_brow",
        (vx - 3.85, hy1 + 0.32, vz - 3.65), (vx + 3.85, hy1 + 1.22, vz - 3.01),
        material=m_veyra_silver, surface_group="veyra_cloak",
    )

    # Left Arm (narrower inner socket plug into shoulder mantle, 0 jam, 0 dynamic gap)
    asm.add_bone("veyra_arm_l", "veyra_torso", (vx + 3.55, vy0 + 19.30, vz), rotation=(0.0, 0.0, -4.0))
    asm.add_cube(
        "veyra_arm_l", "veyra_upper_arm_l",
        (vx + 3.30, vy0 + 14.50, vz - 1.40), (vx + 5.40, vy0 + 19.65, vz + 1.40),
        material=m_veyra_cloak, surface_group="veyra_body",
    )
    asm.add_bone("veyra_forearm_l", "veyra_arm_l", (vx + 4.35, vy0 + 14.65, vz), rotation=(-6.0, 0.0, 0.0))
    asm.add_cube(
        "veyra_forearm_l", "veyra_lower_arm_l",
        (vx + 3.50, vy0 + 10.00, vz - 1.00), (vx + 5.20, vy0 + 14.80, vz + 1.00),
        material=m_veyra_tunic, surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_forearm_l", "veyra_hand_l",
        (vx + 3.60, vy0 + 8.50, vz - 0.90), (vx + 5.10, vy0 + 10.14, vz + 0.90),
        material="porcelain_skin", surface_group="veyra_body",
    )

    # Right Arm (HERO articulated sleeve reveal with glowing cyan Returned soul veins)
    asm.add_bone("veyra_arm_r", "veyra_torso", (vx - 3.55, vy0 + 19.30, vz), rotation=(0.0, 0.0, 4.0))
    asm.add_cube(
        "veyra_arm_r", "veyra_upper_arm_r",
        (vx - 5.40, vy0 + 14.50, vz - 1.40), (vx - 3.30, vy0 + 19.65, vz + 1.40),
        material=m_veyra_cloak, surface_group="veyra_body",
    )
    asm.add_bone("veyra_forearm_r", "veyra_arm_r", (vx - 4.35, vy0 + 14.65, vz), rotation=(-8.0, 0.0, 0.0))
    asm.add_cube(
        "veyra_forearm_r", "veyra_rolled_cuff_r",
        (vx - 5.20, vy0 + 13.40, vz - 1.00), (vx - 3.50, vy0 + 14.35, vz + 1.00),
        material=m_veyra_silver, inflate=0.25, surface_group="veyra_cloak",
    )
    asm.add_cube(
        "veyra_forearm_r", "veyra_veined_forearm_r",
        (vx - 5.20, vy0 + 9.50, vz - 1.00), (vx - 3.50, vy0 + 14.80, vz + 1.00),
        material="porcelain_skin",
        custom_face_painters={"*": _paint_returned_soul_veins},
        surface_group="veyra_body",
    )
    asm.add_cube(
        "veyra_forearm_r", "veyra_hand_r",
        (vx - 5.10, vy0 + 8.00, vz - 0.90), (vx - 3.60, vy0 + 9.64, vz + 0.90),
        material="porcelain_skin", surface_group="veyra_body",
    )
    # Action-only luminous cyan Returned soul-vein wisp strictly clear of torso & cuff (hidden in idle)
    asm.add_bone("vein_aura_vfx", "veyra_forearm_r", (vx - 4.65, vy0 + 11.50, vz - 2.15))
    asm.add_cube(
        "vein_aura_vfx", "vein_aura_wisp_front",
        (vx - 5.90, vy0 + 9.50, vz - 2.15), (vx - 3.55, vy0 + 13.50, vz - 2.15),
        material=m_cyan_vial, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": _paint_vein_aura_wisp},
        surface_group="vfx",
    )

    asm.add_ao_crease((vx, hy0, vz), (2.2, 0.8, 2.2), strength=0.050, surface_group="veyra_head")
    asm.add_ao_crease((vx, vy0 + 11.0, vz), (3.5, 0.9, 2.2), strength=0.045, surface_group="veyra_body")

    # Animations: 100% 0.05s tick-snapped catmullrom, 0 Molang
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "veyra_pelvis": {
            "rotation": _wave_track(3.2, 0.40, (0.0, 1.5, 0.0), base_xyz=(0.0, -10.0, 0.0)),
        },
        "veyra_torso": {
            "rotation": _wave_track(3.2, 0.20, (2.4, 0.0, 0.9), phase_lag_sec=0.0),
        },
        "veyra_neck": {
            "rotation": _wave_track(3.2, 0.20, (2.8, 3.8, 1.2), base_xyz=(3.0, -6.0, 0.0), phase_lag_sec=0.0),
        },
        "veyra_head": {
            "rotation": _wave_track(3.2, 0.20, (3.4, 4.8, 1.6), base_xyz=(2.0, -4.0, 0.0), phase_lag_sec=0.10),
        },
        "veyra_arm_l": {
            "rotation": _wave_track(3.2, 0.20, (3.5, 0.0, 2.2), base_xyz=(-6.0, 0.0, -4.0), phase_lag_sec=0.0),
        },
        "veyra_forearm_l": {
            "rotation": _wave_track(3.2, 0.20, (4.5, 0.0, 1.5), base_xyz=(-8.0, 0.0, 0.0), phase_lag_sec=0.10),
        },
        "veyra_arm_r": {
            "rotation": _wave_track(3.2, 0.20, (-3.2, 0.0, -2.0), base_xyz=(-12.0, 0.0, 5.0), phase_lag_sec=0.0),
        },
        "veyra_forearm_r": {
            "rotation": _wave_track(3.2, 0.20, (-4.2, 0.0, 0.0), base_xyz=(-14.0, 0.0, 0.0), phase_lag_sec=0.10),
        },
        "veyra_cloak_back_1": {
            "rotation": _wave_track(3.2, 0.20, (4.5, 0.0, 1.5), base_xyz=(4.0, 0.0, 0.0), phase_lag_sec=0.0),
        },
        "veyra_cloak_back_2": {
            "rotation": _wave_track(3.2, 0.20, (7.0, 0.0, 2.2), base_xyz=(3.0, 0.0, 0.0), phase_lag_sec=0.10),
        },
        "veyra_ribbon_l1": {
            "rotation": _wave_track(3.2, 0.20, (6.0, 0.0, 3.0), base_xyz=(4.0, 0.0, 0.0), phase_lag_sec=0.0),
        },
        "veyra_ribbon_l2": {
            "rotation": _wave_track(3.2, 0.20, (9.0, 0.0, 4.5), base_xyz=(3.0, 0.0, 0.0), phase_lag_sec=0.10),
        },
        "veyra_ribbon_r1": {
            "rotation": _wave_track(3.2, 0.20, (6.0, 0.0, -3.0), base_xyz=(4.0, 0.0, 0.0), phase_lag_sec=0.0),
        },
        "veyra_ribbon_r2": {
            "rotation": _wave_track(3.2, 0.20, (9.0, 0.0, -4.5), base_xyz=(3.0, 0.0, 0.0), phase_lag_sec=0.10),
        },
        "vial_cyan_group": {
            "scale": [
                (0.0, (1.0, 1.0, 1.0)),
                (1.6, (1.03, 1.04, 1.03)),
                (3.2, (1.0, 1.0, 1.0)),
            ],
        },
        "vial_amber_group": {
            "scale": [
                (0.0, (1.0, 1.0, 1.0)),
                (1.6, (1.02, 1.03, 1.02)),
                (3.2, (1.0, 1.0, 1.0)),
            ],
        },
        "vein_aura_vfx": {
            "scale": [(0.0, (0.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0))],
        },
    }
    asm.add_animation("idle", 3.2, "loop", idle_tracks)

    neck_reveal = [
        (0.00, (3.0, -6.0, 0.0)),
        (0.50, (8.0, -14.0, -3.0)),
        (0.90, (-3.0, -2.0, 5.0)),
        (1.50, (-3.0, -2.0, 5.0)),
        (2.05, (4.0, -7.0, 0.0)),
        (2.60, (3.0, -6.0, 0.0)),
    ]
    cloak1_reveal = [
        (0.00, (4.0, 0.0, 0.0)),
        (0.50, (-6.0, 0.0, -4.0)),
        (0.90, (20.0, 0.0, 8.0)),
        (1.50, (20.0, 0.0, 8.0)),
        (2.05, (0.0, 0.0, -1.0)),
        (2.60, (4.0, 0.0, 0.0)),
    ]
    ribbon1_reveal = [
        (0.00, (4.0, 0.0, 0.0)),
        (0.50, (-8.0, 0.0, -6.0)),
        (0.90, (26.0, 0.0, 12.0)),
        (1.50, (26.0, 0.0, 12.0)),
        (2.05, (-2.0, 0.0, -2.0)),
        (2.60, (4.0, 0.0, 0.0)),
    ]
    arm_l_reveal = [
        (0.00, (-6.0, 0.0, -4.0)),
        (0.50, (-18.0, -12.0, -10.0)),
        (0.90, (-52.0, -30.0, -20.0)),
        (1.50, (-52.0, -30.0, -20.0)),
        (2.05, (-16.0, -8.0, -6.0)),
        (2.60, (-6.0, 0.0, -4.0)),
    ]
    reveal_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "veyra_pelvis": {
            "rotation": [
                (0.00, (0.0, -10.0, 0.0)),
                (0.50, (0.0, -14.0, 0.0)),
                (0.90, (0.0, -6.0, 0.0)),
                (1.50, (0.0, -6.0, 0.0)),
                (2.60, (0.0, -10.0, 0.0)),
            ],
        },
        "veyra_torso": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (6.0, -12.0, 3.0)),
                (0.90, (-5.0, 14.0, -4.0)),
                (1.50, (-5.0, 14.0, -4.0)),
                (2.05, (2.0, -2.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "veyra_neck": {"rotation": neck_reveal},
        "veyra_head": {"rotation": _lagged_action_track(neck_reveal, 2.60, 0.10, 1.15)},
        "veyra_arm_r": {
            "rotation": [
                (0.00, (-12.0, 0.0, 5.0)),
                (0.50, (16.0, -10.0, 14.0)),
                (0.90, (-84.0, 20.0, 18.0)),
                (1.50, (-84.0, 20.0, 18.0)),
                (2.05, (-28.0, 4.0, 8.0)),
                (2.60, (-12.0, 0.0, 5.0)),
            ],
        },
        "veyra_forearm_r": {
            "rotation": [
                (0.00, (-14.0, 0.0, 0.0)),
                (0.50, (-6.0, 0.0, 0.0)),
                (0.90, (-38.0, 28.0, -14.0)),
                (1.50, (-38.0, 28.0, -14.0)),
                (2.05, (-18.0, 6.0, -2.0)),
                (2.60, (-14.0, 0.0, 0.0)),
            ],
        },
        "veyra_arm_l": {"rotation": arm_l_reveal},
        "veyra_forearm_l": {"rotation": _lagged_action_track(arm_l_reveal, 2.60, 0.10, 0.55)},
        "veyra_cloak_back_1": {"rotation": cloak1_reveal},
        "veyra_cloak_back_2": {"rotation": _lagged_action_track(cloak1_reveal, 2.60, 0.10, 1.25)},
        "veyra_ribbon_l1": {"rotation": ribbon1_reveal},
        "veyra_ribbon_l2": {"rotation": _lagged_action_track(ribbon1_reveal, 2.60, 0.10, 1.25)},
        "veyra_ribbon_r1": {"rotation": ribbon1_reveal},
        "veyra_ribbon_r2": {"rotation": _lagged_action_track(ribbon1_reveal, 2.60, 0.10, 1.25)},
        "vein_aura_vfx": {
            "scale": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.60, (0.0, 0.0, 0.0)),
                (0.90, (1.20, 1.24, 1.20)),
                (1.50, (1.24, 1.28, 1.24)),
                (2.05, (0.35, 0.35, 0.35)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
    }
    asm.add_animation("show_glowing_sleeve", 2.6, "once", reveal_tracks)

    return asm.build()


# ---------------------------------------------------------------------------
# 5. Model 3: ancient_class_awakening_portal_scene
# ---------------------------------------------------------------------------


def build_ancient_class_awakening_portal_scene() -> Dict[str, Any]:
    """Build Phase 4 / Scene 7 Grand Citadel Wynncraft-Style 3D Class Awakening Portal."""
    asm = oss.CleanSkinAssembler(
        "ancient_class_awakening_portal_scene",
        default_td=2.0,
    )

    m_stone_dark = _mat((58, 68, 94), "brushed_metal", 0.0)
    m_stone_mid = _mat((84, 96, 128), "brushed_metal", 0.0)
    m_stone_hi = _mat((112, 126, 160), "brushed_metal", 0.0)
    m_gold = _mat((216, 180, 92), "brushed_metal", 0.0)
    m_brazier_coal = _mat((68, 218, 255), "brushed_metal", 0.015)

    az = 3.0
    order_gems: Tuple[Tuple[str, Tuple[int, int, int], float, float, float], ...] = (
        ("warrior_amber", (245, 162, 24), -9.0, 12.5, az - 1.8),
        ("ranger_emerald", (24, 206, 134), -9.0, 21.0, az - 1.8),
        ("druid_verdant", (138, 218, 34), -6.0, 29.0, az - 2.0),
        ("mage_cyan", (38, 218, 248), 9.0, 12.5, az - 1.8),
        ("rogue_crimson", (238, 64, 72), 9.0, 21.0, az - 1.8),
        ("mystic_amethyst", (174, 92, 248), 6.0, 29.0, az - 2.0),
    )

    asm.add_bone("root", None, (0.0, 0.0, 0.0))
    asm.add_bone("pedestal_base", "root", (0.0, 0.0, 0.0))

    # Running-bond stepped sanctuary pedestal (0.14v Y-weld, 0 z-fight, max vol < 5%)
    _add_running_bond_platform(
        asm, "pedestal_base", "ped_s1",
        -16.0, 16.0, 0.0, 1.10, 2.06, -10.5, 10.5,
        nx_bot=4, nz_bot=3, nx_top=3, nz_top=2,
        mat_bot=m_stone_dark, mat_top=m_stone_mid, surface_group="pedestal",
    )
    _add_running_bond_platform(
        asm, "pedestal_base", "ped_s2",
        -11.4, 11.4, 1.92, 2.92, 3.78, -6.4, 8.4,
        nx_bot=4, nz_bot=3, nx_top=3, nz_top=2,
        mat_bot=m_stone_mid, mat_top=m_stone_dark, surface_group="pedestal",
    )
    _add_running_bond_platform(
        asm, "pedestal_base", "ped_s3",
        -9.6, 9.6, 3.64, 4.54, 5.30, -4.8, 6.4,
        nx_bot=3, nz_bot=2, nx_top=2, nz_top=3,
        mat_bot=m_stone_dark, mat_top=m_stone_mid, surface_group="pedestal",
    )

    # Front approach stairs (step_low flush at ped_s1 edge -> 0 zf; step_high 0.14v welded)
    asm.add_cube(
        "pedestal_base", "approach_step_low", (-4.5, 0.0, -13.0), (4.5, 1.00, -10.50),
        material=m_stone_mid, surface_group="pedestal",
    )
    asm.add_cube(
        "pedestal_base", "approach_step_high", (-3.8, 0.86, -11.8), (3.8, 1.86, -10.36),
        material=m_stone_hi, surface_group="pedestal",
    )

    # Central summoning gold dais & arcane sigil welded 0.14v into step 3
    asm.add_cube(
        "pedestal_base", "summoning_gold_dais", (-4.5, 5.16, -3.5), (4.5, 6.16, 0.8),
        material=m_gold, surface_group="gold_trim",
    )
    asm.add_cube(
        "pedestal_base", "summoning_center_sigil", (-3.0, 6.02, -2.5), (3.0, 7.02, -0.2),
        material=m_brazier_coal, emissive=True, surface_group="portal_fx",
    )
    for tag, sx, sz in (("fl", -4.1, -3.1), ("fr", 4.1, -3.1), ("bl", -4.1, 0.4), ("br", 4.1, 0.4)):
        asm.add_cube(
            "pedestal_base", f"dais_corner_pin_{tag}",
            (sx - 0.5, 6.02, sz - 0.5), (sx + 0.5, 6.80, sz + 0.5),
            material=m_stone_hi, surface_group="pedestal",
        )

    # Dual flanking front arcane braziers + rear sentinel obelisks welded 0.14v into step 1 top
    brazier_flame = _paint_flame_plume((48, 178, 255), (228, 248, 255))
    for side, bx in (("l", -13.5), ("r", 13.5)):
        bz = -8.0
        asm.add_cube(
            "pedestal_base", f"brazier_foot_{side}",
            (bx - 1.6, 1.92, bz - 1.6), (bx + 1.6, 3.92, bz + 1.6),
            material=m_stone_mid, surface_group="braziers",
        )
        asm.add_cube(
            "pedestal_base", f"brazier_collar_low_{side}",
            (bx - 1.3, 3.78, bz - 1.3), (bx + 1.3, 4.78, bz + 1.3),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "pedestal_base", f"brazier_stem_{side}",
            (bx - 1.0, 4.64, bz - 1.0), (bx + 1.0, 8.64, bz + 1.0),
            material=m_stone_dark, surface_group="braziers",
        )
        asm.add_cube(
            "pedestal_base", f"brazier_bowl_{side}",
            (bx - 2.0, 8.50, bz - 2.0), (bx + 2.0, 10.50, bz + 2.0),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "pedestal_base", f"brazier_core_{side}",
            (bx - 1.0, 10.36, bz - 1.0), (bx + 1.0, 11.50, bz + 1.0),
            material=m_brazier_coal, emissive=True, surface_group="portal_fx",
        )
        fb = f"brazier_plume_{side}"
        asm.add_bone(fb, "pedestal_base", (bx, 11.50, bz))
        asm.add_cube(
            fb, f"brazier_plume_front_{side}",
            (bx - 1.5, 11.50, bz - 0.5), (bx + 1.5, 16.00, bz - 0.5),
            material=m_brazier_coal, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": brazier_flame},
            surface_group="portal_fx",
        )
        asm.add_cube(
            fb, f"brazier_plume_back_{side}",
            (bx - 1.5, 11.50, bz + 0.5), (bx + 1.5, 16.50, bz + 0.5),
            material=m_brazier_coal, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": brazier_flame},
            surface_group="portal_fx",
        )
        # Rear sentinel obelisk flanking archway at z=+7.0
        oz = 7.0
        asm.add_cube(
            "pedestal_base", f"sentinel_base_{side}",
            (bx - 1.5, 1.92, oz - 1.5), (bx + 1.5, 3.92, oz + 1.5),
            material=m_stone_mid, surface_group="braziers",
        )
        asm.add_cube(
            "pedestal_base", f"sentinel_shaft_{side}",
            (bx - 1.0, 3.78, oz - 1.0), (bx + 1.0, 11.20, oz + 1.0),
            material=m_stone_dark, surface_group="braziers",
        )
        asm.add_cube(
            "pedestal_base", f"sentinel_band_{side}",
            (bx - 1.3, 11.06, oz - 1.3), (bx + 1.3, 12.16, oz + 1.3),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "pedestal_base", f"sentinel_crystal_{side}",
            (bx - 0.85, 12.02, oz - 0.85), (bx + 0.85, 14.50, oz + 0.85),
            material=m_brazier_coal, emissive=True, surface_group="portal_fx",
        )
        # Rear sentinel banner bracket & 2-link banner (0.00v touch, extra follow-through & 0.0v plane ratio)
        asm.add_cube(
            "pedestal_base", f"sentinel_banner_arm_{side}",
            (bx - 0.45, 11.16, oz + 1.16), (bx + 0.45, 12.02, oz + 2.30),
            material=m_gold, surface_group="gold_trim",
        )
        sb1 = f"sentinel_banner_{side}1"
        sb2 = f"sentinel_banner_{side}2"
        asm.add_bone(sb1, "pedestal_base", (bx, 11.16, oz + 2.30), rotation=(-4.0, 0.0, 2.0 if bx < 0 else -2.0))
        asm.add_bone(sb2, sb1, (bx, 7.66, oz + 2.30), rotation=(-3.0, 0.0, 1.5 if bx < 0 else -1.5))
        asm.add_cube(
            sb1, f"sentinel_banner_top_{side}",
            (bx - 1.2, 7.66, oz + 2.30), (bx + 1.2, 11.16, oz + 2.30),
            material=m_stone_dark, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": _paint_sanctuary_banner((44, 58, 108), (222, 184, 92), (82, 226, 255))},
            surface_group="banners",
        )
        asm.add_cube(
            sb2, f"sentinel_banner_tail_{side}",
            (bx - 1.2, 4.16, oz + 2.30), (bx + 1.2, 7.66, oz + 2.30),
            material=m_stone_dark, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": _paint_sanctuary_banner((44, 58, 108), (222, 184, 92), (82, 226, 255))},
            surface_group="banners",
        )

    # Towering sculpted deepslate-and-gold runic stone archway (z centered at +3.0, welded 0.14v)
    asm.add_bone("portal_arch", "pedestal_base", (0.0, 5.23, az))

    for side, sgn in (("l", -1.0), ("r", 1.0)):
        px = sgn * 9.0
        asm.add_cube(
            "portal_arch", f"arch_plinth_{side}",
            (px - 2.2, 5.16, az - 2.2), (px + 2.2, 8.16, az + 2.2),
            material=m_stone_hi, surface_group="arch",
        )
        asm.add_cube(
            "portal_arch", f"arch_pillar_low_{side}",
            (px - 1.8, 8.02, az - 1.8), (px + 1.8, 16.64, az + 1.8),
            material=m_stone_dark, surface_group="arch",
        )
        asm.add_cube(
            "portal_arch", f"arch_gold_band_{side}",
            (px - 2.3, 16.50, az - 2.3), (px + 2.3, 18.00, az + 2.3),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "portal_arch", f"arch_pillar_high_{side}",
            (px - 1.8, 17.86, az - 1.8), (px + 1.8, 25.64, az + 1.8),
            material=m_stone_mid, surface_group="arch",
        )
        asm.add_cube(
            "portal_arch", f"arch_capital_{side}",
            (px - 2.4, 25.50, az - 2.4), (px + 2.4, 27.64, az + 2.4),
            material=m_gold, surface_group="gold_trim",
        )
        sx = sgn * 6.0
        asm.add_cube(
            "portal_arch", f"arch_shoulder_{side}",
            (sx - 2.5, 27.50, az - 2.0), (sx + 2.5, 31.14, az + 2.0),
            material=m_stone_dark, surface_group="arch",
        )
        # Stepped golden crown fin welded 0.14v cleanly into arch shoulder (0 jam, 0 detach)
        asm.add_cube(
            "portal_arch", f"arch_crest_base_{side}",
            (sx - 1.3, 31.00, az - 1.3), (sx + 1.3, 32.50, az + 1.3),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "portal_arch", f"arch_crest_fin_{side}",
            (sx - 0.85, 32.36, az - 0.85), (sx + 0.85, 35.36, az + 0.85),
            material=m_gold, surface_group="gold_trim",
        )

    # Lintel crown welded 0.14v into both arch shoulders (x = -3.64..3.64, inset in Z -> 0 z-fight!)
    asm.add_cube(
        "portal_arch", "arch_lintel_crown", (-3.64, 28.50, az - 1.8), (3.64, 33.14, az + 1.8),
        material=m_stone_hi, surface_group="arch",
    )
    asm.add_cube(
        "portal_arch", "arch_crown_gold_cap", (-4.1, 33.00, az - 2.2), (4.1, 34.64, az + 2.2),
        material=m_gold, surface_group="gold_trim",
    )
    asm.add_cube(
        "portal_arch", "arch_apex_spire", (-1.5, 34.50, az - 1.5), (1.5, 38.00, az + 1.5),
        material=m_gold, surface_group="gold_trim",
    )

    # 6 Colored Order Keystone Gems welded 0.14v into front arch faces
    for gname, grgb, gx, gy, front_z in order_gems:
        asm.add_cube(
            "portal_arch", f"order_bezel_{gname}",
            (gx - 1.4, gy - 1.4, front_z - 1.00), (gx + 1.4, gy + 1.4, front_z + 0.14),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_cube(
            "portal_arch", f"order_gem_{gname}",
            (gx - 1.0, gy - 1.0, front_z - 1.90), (gx + 1.0, gy + 1.0, front_z - 0.86),
            material=_mat(grgb, "brushed_metal", 0.015),
            emissive=True, surface_group="gems",
        )

    # Twin 2-link Order banners + front-facing sentinel banners touching gold arms at 0.00v
    order_banner_painter = _paint_sanctuary_banner(
        (44, 58, 108), (222, 184, 92), (82, 226, 255)
    )
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        arm_in = sgn * 11.26
        arm_out = sgn * 15.0
        bx = sgn * 13.5
        b1 = f"order_banner_{side}1"
        b2 = f"order_banner_{side}2"
        asm.add_cube(
            "portal_arch", f"banner_arm_{side}",
            (min(arm_in, arm_out), 26.0, az - 0.5), (max(arm_in, arm_out), 27.0, az + 0.5),
            material=m_gold, surface_group="gold_trim",
        )
        asm.add_bone(b1, "portal_arch", (bx, 26.0, az), rotation=(4.0, 0.0, sgn * -2.0))
        asm.add_bone(b2, b1, (bx, 20.0, az), rotation=(3.0, 0.0, sgn * -1.5))
        asm.add_cube(
            b1, f"order_banner_top_{side}",
            (bx - 1.5, 20.0, az), (bx + 1.5, 26.0, az),
            material=m_stone_dark, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": order_banner_painter},
            surface_group="banners",
        )
        asm.add_cube(
            b2, f"order_banner_tail_{side}",
            (bx - 1.5, 14.0, az), (bx + 1.5, 20.0, az),
            material=m_stone_dark, is_alpha_plane=True, plane_axis="z",
            custom_face_painters={"*": order_banner_painter},
            surface_group="banners",
        )

    # Multi-layer 0.0v alpha-cutout swirling astral portal veil (halo token -> ambient VFX, 0 idle leak)
    asm.add_bone("portal_halo_outer", "portal_arch", (0.0, 16.5, az + 0.4), rotation=(0.0, 0.0, 4.0))
    asm.add_cube(
        "portal_halo_outer", "portal_halo_outer_swirl",
        (-7.0, 5.40, az + 0.4), (7.0, 27.5, az + 0.4),
        material=m_brazier_coal, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_portal_vortex(inner=False)},
        surface_group="portal_fx",
    )

    asm.add_bone("portal_halo_inner", "portal_halo_outer", (0.0, 16.5, az - 0.15), rotation=(0.0, 0.0, -8.0))
    asm.add_cube(
        "portal_halo_inner", "portal_halo_inner_swirl",
        (-6.0, 7.0, az - 0.15), (6.0, 26.0, az - 0.15),
        material=m_brazier_coal, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_portal_vortex(inner=True)},
        surface_group="portal_fx",
    )

    # Orbiting 0.0v alpha-cutout rune crescents cleanly inside aperture (halo token -> 0 idle leak)
    asm.add_bone("halo_crescent_l", "portal_halo_inner", (-4.5, 16.5, az - 0.80), rotation=(0.0, 6.0, 4.0))
    asm.add_cube(
        "halo_crescent_l", "halo_rune_crescent_l",
        (-6.0, 12.0, az - 0.80), (-3.0, 21.0, az - 0.80),
        material=m_gold, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_order_rune_crescent("left")},
        surface_group="portal_fx",
    )
    asm.add_bone("halo_crescent_r", "portal_halo_inner", (4.5, 16.5, az - 0.80), rotation=(0.0, -6.0, -4.0))
    asm.add_cube(
        "halo_crescent_r", "halo_rune_crescent_r",
        (3.0, 12.0, az - 0.80), (6.0, 21.0, az - 0.80),
        material=m_gold, is_alpha_plane=True, plane_axis="z",
        custom_face_painters={"*": _paint_order_rune_crescent("right")},
        surface_group="portal_fx",
    )

    asm.add_ao_crease((0.0, 5.2, az), (11.0, 1.2, 3.0), strength=0.045, surface_group="arch")

    # Animations: idle (4.0s), class_emerge (1.6s), confirm_surge (2.2s)
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "portal_halo_outer": {
            "scale": [
                (0.0, (1.0, 1.0, 1.0)),
                (1.0, (1.03, 1.02, 1.0)),
                (2.0, (0.98, 0.99, 1.0)),
                (3.0, (1.03, 1.02, 1.0)),
                (4.0, (1.0, 1.0, 1.0)),
            ],
            "rotation": _wave_track(4.0, 0.50, (0.0, 0.0, 3.5)),
        },
        "portal_halo_inner": {
            "rotation": [
                (0.0, (0.0, 0.0, 0.0)),
                (1.0, (0.0, 0.0, -90.0)),
                (2.0, (0.0, 0.0, -180.0)),
                (3.0, (0.0, 0.0, -270.0)),
                (4.0, (0.0, 0.0, -360.0)),
            ],
        },
        "halo_crescent_l": {
            "rotation": _wave_track(4.0, 0.50, (0.0, 8.0, 6.0)),
        },
        "halo_crescent_r": {
            "rotation": _wave_track(4.0, 0.50, (0.0, -8.0, -6.0)),
        },
        "brazier_plume_l": {
            "scale": _wave_track(4.0, 0.25, (0.06, 0.14, 0.06), base_xyz=(1.0, 1.0, 1.0), cycles=3.0),
        },
        "brazier_plume_r": {
            "scale": _wave_track(4.0, 0.25, (-0.06, -0.14, -0.06), base_xyz=(1.0, 1.0, 1.0), cycles=3.0),
        },
        "order_banner_l1": {
            "rotation": _wave_track(4.0, 0.25, (7.0, 0.0, 2.5), phase_lag_sec=0.0, cycles=2.0),
        },
        "order_banner_l2": {
            "rotation": _wave_track(4.0, 0.25, (11.0, 0.0, 4.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "order_banner_r1": {
            "rotation": _wave_track(4.0, 0.25, (7.0, 0.0, -2.5), phase_lag_sec=0.0, cycles=2.0),
        },
        "order_banner_r2": {
            "rotation": _wave_track(4.0, 0.25, (11.0, 0.0, -4.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "sentinel_banner_l1": {
            "rotation": _wave_track(4.0, 0.25, (-6.0, 0.0, 2.5), phase_lag_sec=0.0, cycles=2.0),
        },
        "sentinel_banner_l2": {
            "rotation": _wave_track(4.0, 0.25, (-10.0, 0.0, 4.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "sentinel_banner_r1": {
            "rotation": _wave_track(4.0, 0.25, (-6.0, 0.0, -2.5), phase_lag_sec=0.0, cycles=2.0),
        },
        "sentinel_banner_r2": {
            "rotation": _wave_track(4.0, 0.25, (-10.0, 0.0, -4.0), phase_lag_sec=0.10, cycles=2.0),
        },
    }
    asm.add_animation("idle", 4.0, "loop", idle_tracks)

    banner_emerge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.35, (-12.0, 0.0, -3.0)),
        (0.65, (32.0, 0.0, 7.0)),
        (1.00, (32.0, 0.0, 7.0)),
        (1.30, (-6.0, 0.0, -2.0)),
        (1.60, (0.0, 0.0, 0.0)),
    ]
    emerge_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "portal_halo_outer": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.35, (0.88, 0.90, 1.0)),
                (0.65, (1.14, 1.12, 1.0)),
                (1.00, (1.14, 1.12, 1.0)),
                (1.60, (1.0, 1.0, 1.0)),
            ],
        },
        "portal_halo_inner": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.35, (0.80, 0.80, 1.0)),
                (0.65, (1.20, 1.20, 1.0)),
                (1.00, (1.20, 1.20, 1.0)),
                (1.60, (1.0, 1.0, 1.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.35, (0.0, 0.0, 32.0)),
                (0.65, (0.0, 0.0, -240.0)),
                (1.00, (0.0, 0.0, -252.0)),
                (1.60, (0.0, 0.0, -360.0)),
            ],
        },
        "halo_crescent_l": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.35, (0.0, -18.0, -12.0)),
                (0.65, (0.0, 28.0, 22.0)),
                (1.00, (0.0, 28.0, 22.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "halo_crescent_r": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.35, (0.0, 18.0, 12.0)),
                (0.65, (0.0, -28.0, -22.0)),
                (1.00, (0.0, -28.0, -22.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "brazier_plume_l": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.35, (0.88, 0.88, 0.88)),
                (0.65, (1.28, 1.45, 1.28)),
                (1.00, (1.28, 1.45, 1.28)),
                (1.60, (1.0, 1.0, 1.0)),
            ],
        },
        "brazier_plume_r": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.35, (0.88, 0.88, 0.88)),
                (0.65, (1.28, 1.45, 1.28)),
                (1.00, (1.28, 1.45, 1.28)),
                (1.60, (1.0, 1.0, 1.0)),
            ],
        },
        "order_banner_l1": {"rotation": banner_emerge},
        "order_banner_l2": {"rotation": _lagged_action_track(banner_emerge, 1.60, 0.10, 1.25)},
        "order_banner_r1": {"rotation": banner_emerge},
        "order_banner_r2": {"rotation": _lagged_action_track(banner_emerge, 1.60, 0.10, 1.25)},
        "sentinel_banner_l1": {"rotation": banner_emerge},
        "sentinel_banner_l2": {"rotation": _lagged_action_track(banner_emerge, 1.60, 0.10, 1.25)},
        "sentinel_banner_r1": {"rotation": banner_emerge},
        "sentinel_banner_r2": {"rotation": _lagged_action_track(banner_emerge, 1.60, 0.10, 1.25)},
    }
    asm.add_animation("class_emerge", 1.6, "once", emerge_tracks)

    banner_surge = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.45, (-16.0, 0.0, -4.0)),
        (0.80, (38.0, 0.0, 9.0)),
        (1.25, (38.0, 0.0, 9.0)),
        (1.75, (-8.0, 0.0, -2.0)),
        (2.20, (0.0, 0.0, 0.0)),
    ]
    confirm_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "portal_halo_outer": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.45, (0.86, 0.88, 1.0)),
                (0.80, (1.16, 1.14, 1.0)),
                (1.25, (1.16, 1.14, 1.0)),
                (2.20, (1.0, 1.0, 1.0)),
            ],
        },
        "portal_halo_inner": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.45, (0.78, 0.78, 1.0)),
                (0.80, (1.24, 1.24, 1.0)),
                (1.25, (1.24, 1.24, 1.0)),
                (2.20, (1.0, 1.0, 1.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.45, (0.0, 0.0, 42.0)),
                (0.80, (0.0, 0.0, -340.0)),
                (1.25, (0.0, 0.0, -352.0)),
                (2.20, (0.0, 0.0, -360.0)),
            ],
        },
        "halo_crescent_l": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.45, (0.0, -24.0, -14.0)),
                (0.80, (0.0, 32.0, 26.0)),
                (1.25, (0.0, 32.0, 26.0)),
                (2.20, (0.0, 0.0, 0.0)),
            ],
        },
        "halo_crescent_r": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.45, (0.0, 24.0, 14.0)),
                (0.80, (0.0, -32.0, -26.0)),
                (1.25, (0.0, -32.0, -26.0)),
                (2.20, (0.0, 0.0, 0.0)),
            ],
        },
        "brazier_plume_l": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.45, (0.85, 0.85, 0.85)),
                (0.80, (1.35, 1.55, 1.35)),
                (1.25, (1.35, 1.55, 1.35)),
                (2.20, (1.0, 1.0, 1.0)),
            ],
        },
        "brazier_plume_r": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.45, (0.85, 0.85, 0.85)),
                (0.80, (1.35, 1.55, 1.35)),
                (1.25, (1.35, 1.55, 1.35)),
                (2.20, (1.0, 1.0, 1.0)),
            ],
        },
        "order_banner_l1": {"rotation": banner_surge},
        "order_banner_l2": {"rotation": _lagged_action_track(banner_surge, 2.20, 0.10, 1.25)},
        "order_banner_r1": {"rotation": banner_surge},
        "order_banner_r2": {"rotation": _lagged_action_track(banner_surge, 2.20, 0.10, 1.25)},
        "sentinel_banner_l1": {"rotation": banner_surge},
        "sentinel_banner_l2": {"rotation": _lagged_action_track(banner_surge, 2.20, 0.10, 1.25)},
        "sentinel_banner_r1": {"rotation": banner_surge},
        "sentinel_banner_r2": {"rotation": _lagged_action_track(banner_surge, 2.20, 0.10, 1.25)},
    }
    asm.add_animation("confirm_surge", 2.2, "once", confirm_tracks)

    return asm.build()


# ---------------------------------------------------------------------------
# 6. Model 4: scourge_siege_catapult_prop
# ---------------------------------------------------------------------------


def build_scourge_siege_catapult_prop() -> Dict[str, Any]:
    """Build Act 3 Scourge Siege Catapult prop with spoked wheels, bone prow, and magma boulder."""
    asm = oss.CleanSkinAssembler(
        "scourge_siege_catapult_prop",
        default_td=2.0,
    )

    m_oak_char = _mat((78, 58, 48), "silk_cloth", 0.004)
    m_oak_mid = _mat((104, 78, 60), "silk_cloth", 0.004)
    m_iron = _mat((80, 88, 100), "brushed_metal", 0.0)
    m_iron_hi = _mat((114, 124, 140), "brushed_metal", 0.0)
    m_bone = _mat((220, 210, 188), "silk_cloth", 0.006)
    m_bone_dark = _mat((182, 170, 148), "silk_cloth", 0.005)
    m_rope = _mat((172, 144, 100), "silk_cloth", 0.004)
    m_volcanic = _mat((64, 46, 46), "brushed_metal", 0.0)
    m_ember = _mat((255, 118, 32), "brushed_metal", 0.015)

    asm.add_bone("root", None, (0.0, 0.0, 0.0))
    # Historical term 'siege_bed_chassis' cleanly routes archetype inference to furniture_chest
    asm.add_bone("siege_bed_chassis", "root", (0.0, 4.0, 0.0))

    # Subdivided charred-oak siege rails (3 segments + iron splice bands per side, 0.14v weld, max vol < 5%)
    for side, x0, x1 in (("l", -8.0, -5.5), ("r", 5.5, 8.0)):
        asm.add_cube(
            "siege_bed_chassis", f"rail_front_{side}",
            (x0, 4.0, -11.5), (x1, 7.0, -3.8),
            material=m_oak_char, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"rail_mid_{side}",
            (x0 + 0.12, 4.12, -3.94), (x1 - 0.12, 6.88, 3.94),
            material=m_oak_char, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"rail_rear_{side}",
            (x0, 4.0, 3.8), (x1, 7.0, 11.5),
            material=m_oak_char, surface_group="chassis",
        )
        # Outer iron splice plates welded 0.14v cleanly into rail outer face (clear of towers, 0 jam)
        out_x0 = (x0 - 0.50) if side == "l" else (x1 - 0.14)
        out_x1 = (x0 + 0.14) if side == "l" else (x1 + 0.50)
        for idx, sz in enumerate((-5.80, 3.87)):
            asm.add_cube(
                "siege_bed_chassis", f"rail_iron_strap_{side}_{idx}",
                (out_x0, 4.40, sz - 0.65), (out_x1, 6.60, sz + 0.65),
                material=m_iron_hi, surface_group="iron",
            )

    # 3 heavy transverse timber spars welded 0.14v into side rails (no 'beam' substring!)
    asm.add_cube(
        "siege_bed_chassis", "timber_spar_front", (-5.64, 4.20, -11.0), (5.64, 6.60, -8.5),
        material=m_oak_mid, surface_group="chassis",
    )
    asm.add_cube(
        "siege_bed_chassis", "timber_spar_torsion", (-5.52, 4.25, -4.6), (5.52, 6.65, -2.4),
        material=m_oak_mid, surface_group="chassis",
    )
    asm.add_cube(
        "siege_bed_chassis", "timber_spar_mid", (-5.52, 4.25, -1.2), (5.52, 6.65, 1.4),
        material=m_oak_mid, surface_group="chassis",
    )
    asm.add_cube(
        "siege_bed_chassis", "timber_spar_rear", (-5.64, 4.20, 8.5), (5.64, 6.60, 11.0),
        material=m_oak_mid, surface_group="chassis",
    )
    # Central iron torsion saddle connecting chassis to catapult_arm socket (0.14v weld, 0 jam)
    asm.add_cube(
        "siege_bed_chassis", "torsion_saddle_base", (-1.8, 6.51, -4.1), (1.8, 7.26, -2.9),
        material=m_iron, surface_group="iron",
    )
    # Reinforced oak floor decking slats spanning between spars (0.14v Y-weld, 0 z-fight)
    for idx, dx0, dx1 in (
        (0, -4.6, -2.4),
        (1, -1.4, 1.4),
        (2, 2.4, 4.6),
    ):
        asm.add_cube(
            "siege_bed_chassis", f"deck_plank_front_{idx}",
            (dx0, 6.46, -8.64), (dx1, 7.20, -4.46),
            material=m_oak_char, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"deck_plank_rear_{idx}",
            (dx0, 6.46, 1.26), (dx1, 7.20, 8.64),
            material=m_oak_char, surface_group="chassis",
        )

    # Forged iron axles welded 0.14v under rails and 0.14v into wheel hubs (rear axle at z=5.50 clear of winch)
    asm.add_cube(
        "siege_bed_chassis", "axle_front", (-8.64, 3.00, -7.50), (8.64, 4.14, -6.00),
        material=m_iron, surface_group="iron",
    )
    asm.add_cube(
        "siege_bed_chassis", "axle_rear", (-8.64, 3.00, 4.75), (8.64, 4.14, 6.25),
        material=m_iron, surface_group="iron",
    )

    # Bone-plated side armor welded 0.14v outside mid rails (strictly between front/rear wheels)
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        bx0 = -8.90 if sgn < 0 else 7.74
        bx1 = -7.74 if sgn < 0 else 8.90
        asm.add_cube(
            "siege_bed_chassis", f"bone_side_plate_{side}",
            (bx0, 4.50, -2.40), (bx1, 6.50, 2.40),
            material=m_bone, surface_group="bone",
        )
        sx0 = -9.60 if sgn < 0 else 8.76
        sx1 = -8.76 if sgn < 0 else 9.60
        asm.add_cube(
            "siege_bed_chassis", f"bone_side_stud_{side}",
            (sx0, 5.00, -0.80), (sx1, 6.00, 0.80),
            material=m_bone_dark, surface_group="bone",
        )

    # Front bone skull-prow crest & horned tusks welded 0.14v onto front timber spar (-Z)
    asm.add_cube(
        "siege_bed_chassis", "prow_iron_mount", (-4.0, 4.30, -12.50), (4.0, 6.50, -10.86),
        material=m_iron, surface_group="iron",
    )
    asm.add_cube(
        "siege_bed_chassis", "prow_bone_crest", (-2.5, 4.50, -14.50), (2.5, 8.50, -12.36),
        material=m_bone, surface_group="bone",
    )
    asm.add_cube(
        "siege_bed_chassis", "prow_bone_mandible", (-2.0, 3.00, -14.00), (2.0, 4.64, -12.46),
        material=m_bone_dark, surface_group="bone",
    )
    asm.add_cube(
        "siege_bed_chassis", "prow_ember_eye_l", (-2.0, 6.00, -15.40), (-1.0, 7.00, -14.36),
        material=m_ember, emissive=True, surface_group="ember",
    )
    asm.add_cube(
        "siege_bed_chassis", "prow_ember_eye_r", (1.0, 6.00, -15.40), (2.0, 7.00, -14.36),
        material=m_ember, emissive=True, surface_group="ember",
    )
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        b0 = -3.80 if sgn < 0 else 2.36
        b1 = -2.36 if sgn < 0 else 3.80
        t0 = -4.80 if sgn < 0 else 3.66
        t1 = -3.66 if sgn < 0 else 4.80
        asm.add_cube(
            "siege_bed_chassis", f"prow_tusk_base_{side}",
            (b0, 6.20, -14.20), (b1, 7.60, -12.60),
            material=m_bone, surface_group="bone",
        )
        asm.add_cube(
            "siege_bed_chassis", f"prow_tusk_tip_{side}",
            (t0, 6.90, -15.20), (t1, 8.20, -13.60),
            material=m_bone, surface_group="bone",
        )

    # Upright A-frame torsion towers + stepped rear buttresses (0.14v weld, 0 jam)
    for side, x0, x1 in (("l", -8.0, -5.5), ("r", 5.5, 8.0)):
        asm.add_cube(
            "siege_bed_chassis", f"tower_post_low_{side}",
            (x0 + 0.20, 6.86, -4.60), (x1 - 0.20, 12.20, -2.40),
            material=m_oak_char, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"tower_mid_band_{side}",
            (x0 + 0.05, 12.06, -4.80), (x1 - 0.05, 13.06, -2.20),
            material=m_iron, surface_group="iron",
        )
        asm.add_cube(
            "siege_bed_chassis", f"tower_post_high_{side}",
            (x0 + 0.20, 12.92, -4.60), (x1 - 0.20, 16.64, -2.40),
            material=m_oak_char, surface_group="chassis",
        )
        # 2-tier stepped oak rear buttress welded cleanly to rail & tower post
        asm.add_cube(
            "siege_bed_chassis", f"tower_buttress_low_{side}",
            (x0 + 0.40, 6.74, -2.54), (x1 - 0.40, 10.20, 0.20),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"tower_buttress_high_{side}",
            (x0 + 0.55, 10.06, -2.54), (x1 - 0.55, 12.18, -0.90),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            "siege_bed_chassis", f"tower_iron_cap_{side}",
            (x0, 16.50, -5.00), (x1, 17.64, -2.00),
            material=m_iron_hi, surface_group="iron",
        )
    asm.add_cube(
        "siege_bed_chassis", "stop_crossbar", (-5.84, 14.50, -4.40), (5.84, 16.50, -2.60),
        material=m_oak_mid, surface_group="chassis",
    )
    asm.add_cube(
        "siege_bed_chassis", "stop_pad_cushion", (-2.50, 14.70, -2.74), (2.50, 16.30, -1.60),
        material=m_rope, surface_group="rope",
    )

    # 4 Reinforced Iron-Rimmed Spoked Wheels welded 0.14v onto axles, pivot inside axle-hub socket
    wheel_specs = (
        ("fl", -9.5, -6.75, -8.58),
        ("fr", 9.5, -6.75, 8.58),
        ("bl", -9.5, 5.50, -8.58),
        ("br", 9.5, 5.50, 8.58),
    )
    for tag, wx, wz, sock_x in wheel_specs:
        wb = f"wheel_{tag}"
        asm.add_bone(wb, "siege_bed_chassis", (sock_x, 3.55, wz))
        asm.add_cube(
            wb, f"wheel_hub_{tag}",
            (wx - 1.00, 2.55, wz - 1.00), (wx + 1.00, 4.55, wz + 1.00),
            material=m_iron_hi, surface_group="iron",
        )
        # 4 radial oak spokes welding hub outer faces to all 4 rim treads by exactly 0.14v (0 jam!)
        asm.add_cube(
            wb, f"wheel_spoke_dn_{tag}",
            (wx - 0.50, 0.86, wz - 0.50), (wx + 0.50, 2.69, wz + 0.50),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            wb, f"wheel_spoke_up_{tag}",
            (wx - 0.50, 4.41, wz - 0.50), (wx + 0.50, 6.34, wz + 0.50),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            wb, f"wheel_spoke_fr_{tag}",
            (wx - 0.50, 3.05, wz - 2.74), (wx + 0.50, 4.05, wz - 0.86),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            wb, f"wheel_spoke_bk_{tag}",
            (wx - 0.50, 3.05, wz + 0.86), (wx + 0.50, 4.05, wz + 2.74),
            material=m_oak_mid, surface_group="chassis",
        )
        asm.add_cube(
            wb, f"wheel_tread_bot_{tag}",
            (wx - 0.75, 0.00, wz - 1.50), (wx + 0.75, 1.00, wz + 1.50),
            material=m_iron, surface_group="iron",
        )
        asm.add_cube(
            wb, f"wheel_tread_top_{tag}",
            (wx - 0.75, 6.20, wz - 1.50), (wx + 0.75, 7.20, wz + 1.50),
            material=m_iron, surface_group="iron",
        )
        asm.add_cube(
            wb, f"wheel_tread_front_{tag}",
            (wx - 0.75, 2.20, wz - 3.60), (wx + 0.75, 4.90, wz - 2.60),
            material=m_iron, surface_group="iron",
        )
        asm.add_cube(
            wb, f"wheel_tread_back_{tag}",
            (wx - 0.75, 2.20, wz + 2.60), (wx + 0.75, 4.90, wz + 3.60),
            material=m_iron, surface_group="iron",
        )
        # Dual circular spoked wheel discs offset 0.035v from hub (0 z-fight, <=0.04v connected!)
        asm.add_cube(
            wb, f"wheel_spokes_out_{tag}",
            (wx - 1.035, 0.15, wz - 3.45), (wx - 1.035, 7.05, wz + 3.45),
            material=m_oak_mid, is_alpha_plane=True, plane_axis="x",
            td_override=2.2,
            custom_face_painters={"*": _paint_spoked_siege_wheel},
            surface_group="wheels",
        )
        asm.add_cube(
            wb, f"wheel_spokes_in_{tag}",
            (wx + 1.035, 0.15, wz - 3.45), (wx + 1.035, 7.05, wz + 3.45),
            material=m_oak_mid, is_alpha_plane=True, plane_axis="x",
            td_override=2.2,
            custom_face_painters={"*": _paint_spoked_siege_wheel},
            surface_group="wheels",
        )

    # Rear Tension Winch Drum welded 0.14v onto timber_spar_rear (origin right in weld socket!)
    asm.add_bone("winch_drum", "siege_bed_chassis", (0.0, 6.53, 9.75))
    asm.add_cube(
        "winch_drum", "winch_roller", (-5.50, 6.46, 8.95), (5.50, 8.50, 10.75),
        material=m_rope, surface_group="rope",
    )
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        sx0 = -7.60 if sgn < 0 else 5.36
        sx1 = -5.36 if sgn < 0 else 7.60
        hx0 = -8.40 if sgn < 0 else 7.46
        hx1 = -7.46 if sgn < 0 else 8.40
        asm.add_cube(
            "winch_drum", f"winch_spindle_{side}",
            (sx0, 7.00, 9.35), (sx1, 8.00, 10.35),
            material=m_iron, surface_group="iron",
        )
        asm.add_cube(
            "winch_drum", f"winch_handle_{side}",
            (hx0, 6.90, 9.25), (hx1, 10.50, 10.45),
            material=m_iron_hi, surface_group="iron",
        )

    # Articulated Torsion Catapult Arm (negative X rest rotation tilts +Z UPWARD clear of axles!)
    asm.add_bone("catapult_arm", "siege_bed_chassis", (0.0, 7.22, -3.50), rotation=(-12.0, 0.0, 0.0))
    asm.add_cube(
        "catapult_arm", "torsion_skein", (-5.44, 7.22, -4.50), (5.44, 9.22, -2.50),
        material=m_rope, surface_group="rope",
    )
    asm.add_cube(
        "catapult_arm", "arm_shaft_front", (-1.00, 7.35, -2.64), (1.00, 9.05, 4.50),
        material=m_oak_char, surface_group="arm",
    )
    asm.add_cube(
        "catapult_arm", "arm_shaft_rear", (-0.86, 7.48, 4.36), (0.86, 9.05, 11.64),
        material=m_oak_char, surface_group="arm",
    )
    asm.add_cube(
        "catapult_arm", "arm_iron_collar", (-1.00, 7.35, 1.60), (1.00, 9.05, 3.10),
        material=m_iron_hi, inflate=0.16, surface_group="iron",
    )
    asm.add_cube(
        "catapult_arm", "arm_bone_spine", (-0.65, 8.92, 3.35), (0.65, 9.92, 9.80),
        material=m_bone, surface_group="bone",
    )

    asm.add_bone("sling_cup", "catapult_arm", (0.0, 8.20, 11.57))
    asm.add_cube(
        "sling_cup", "cup_base", (-2.50, 7.20, 11.50), (2.50, 8.20, 16.50),
        material=m_iron, surface_group="iron",
    )
    asm.add_cube(
        "sling_cup", "cup_rim_back", (-2.36, 8.06, 15.50), (2.36, 10.50, 16.40),
        material=m_bone_dark, surface_group="bone",
    )
    asm.add_cube(
        "sling_cup", "cup_rim_l", (-2.40, 8.06, 11.60), (-1.50, 10.00, 15.64),
        material=m_bone_dark, surface_group="bone",
    )
    asm.add_cube(
        "sling_cup", "cup_rim_r", (1.50, 8.06, 11.60), (2.40, 10.00, 15.64),
        material=m_bone_dark, surface_group="bone",
    )

    # Glowing magma-rock flaming boulder welded 0.14v cleanly inside sling_cup
    asm.add_bone("magma_boulder", "sling_cup", (0.0, 8.13, 13.50))
    asm.add_cube(
        "magma_boulder", "boulder_core", (-1.50, 8.06, 12.00), (1.50, 11.50, 15.00),
        material=m_volcanic,
        custom_face_painters={"*": _paint_magma_boulder_cracks},
        surface_group="boulder",
    )
    asm.add_cube(
        "magma_boulder", "boulder_crust_cap", (-1.00, 11.36, 12.50), (1.00, 12.50, 14.50),
        material=m_volcanic,
        custom_face_painters={"*": _paint_magma_boulder_cracks},
        surface_group="boulder",
    )
    magma_flame_painter = _paint_flame_plume((255, 108, 24), (255, 224, 88))
    asm.add_cube(
        "magma_boulder", "boulder_plume_front",
        (-2.0, 12.50, 13.0), (2.0, 16.50, 13.0),
        material=m_ember, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": magma_flame_painter},
        surface_group="ember",
    )
    asm.add_cube(
        "magma_boulder", "boulder_plume_back",
        (-2.0, 12.50, 14.0), (2.0, 17.00, 14.0),
        material=m_ember, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": magma_flame_painter},
        surface_group="ember",
    )

    # Action-only launching magma fireball trail (parented to magma_boulder, above cap, scaled 0 in idle)
    asm.add_bone("vfx_projectile_fireball", "magma_boulder", (0.0, 12.60, 13.50))
    asm.add_cube(
        "vfx_projectile_fireball", "vfx_fireball_plume_a",
        (-2.4, 12.60, 12.60), (2.4, 17.60, 12.60),
        material=m_ember, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": magma_flame_painter},
        surface_group="ember",
    )
    asm.add_cube(
        "vfx_projectile_fireball", "vfx_fireball_plume_b",
        (-2.4, 12.60, 14.40), (2.4, 17.60, 14.40),
        material=m_ember, is_alpha_plane=True, plane_axis="z",
        td_override=2.2,
        custom_face_painters={"*": magma_flame_painter},
        surface_group="ember",
    )

    # Twin 2-link Tattered Scourge War Banners anchored cleanly on rear bracket arms (0.00v gap!)
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        px = sgn * 6.75
        asm.add_cube(
            "siege_bed_chassis", f"banner_pole_{side}",
            (px - 0.50, 17.50, -4.00), (px + 0.50, 25.14, -3.00),
            material=m_iron_hi, surface_group="iron",
        )
        asm.add_cube(
            "siege_bed_chassis", f"banner_crossrod_{side}",
            (px - 2.00, 25.00, -4.10), (px + 2.00, 26.00, -2.90),
            material=m_bone, surface_group="bone",
        )
        asm.add_cube(
            "siege_bed_chassis", f"banner_rear_arm_{side}",
            (px - 0.40, 24.40, -3.14), (px + 0.40, 25.10, -1.60),
            material=m_iron, surface_group="iron",
        )
        b1 = f"scourge_banner_{side}1"
        b2 = f"scourge_banner_{side}2"
        asm.add_bone(b1, "siege_bed_chassis", (px, 24.40, -1.60), rotation=(4.0, 0.0, sgn * -2.0))
        asm.add_bone(b2, b1, (px, 20.40, -1.60), rotation=(3.0, 0.0, sgn * -1.5))
        asm.add_cube(
            b1, f"scourge_war_banner_top_{side}",
            (px - 1.50, 20.40, -1.60), (px + 1.50, 24.40, -1.60),
            material=m_oak_char, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": _paint_scourge_tattered_banner},
            surface_group="banners",
        )
        asm.add_cube(
            b2, f"scourge_war_banner_tail_{side}",
            (px - 1.50, 16.40, -1.60), (px + 1.50, 20.40, -1.60),
            material=m_oak_char, is_alpha_plane=True, plane_axis="z",
            td_override=2.2,
            custom_face_painters={"*": _paint_scourge_tattered_banner},
            surface_group="banners",
        )

    asm.add_ao_crease((0.0, 5.5, -3.5), (6.0, 1.4, 2.2), strength=0.050, surface_group="chassis")

    # Animations: idle (3.2s) and fire_boulder (2.6s)
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "catapult_arm": {
            "rotation": _wave_track(3.2, 0.20, (2.2, 0.0, 0.0), cycles=2.0),
        },
        "sling_cup": {
            "rotation": _wave_track(3.2, 0.20, (3.2, 0.0, 0.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "winch_drum": {
            "rotation": _wave_track(3.2, 0.40, (6.0, 0.0, 0.0), cycles=2.0),
        },
        "magma_boulder": {
            "scale": _wave_track(3.2, 0.40, (0.04, 0.05, 0.04), base_xyz=(1.0, 1.0, 1.0), cycles=2.0),
        },
        "vfx_projectile_fireball": {
            "scale": [(0.0, (0.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0))],
        },
        "scourge_banner_l1": {
            "rotation": _wave_track(3.2, 0.20, (11.0, 0.0, 4.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "scourge_banner_l2": {
            "rotation": _wave_track(3.2, 0.20, (16.0, 0.0, 6.0), phase_lag_sec=0.10, cycles=2.0),
        },
        "scourge_banner_r1": {
            "rotation": _wave_track(3.2, 0.20, (11.0, 0.0, -4.0), phase_lag_sec=0.0, cycles=2.0),
        },
        "scourge_banner_r2": {
            "rotation": _wave_track(3.2, 0.20, (16.0, 0.0, -6.0), phase_lag_sec=0.10, cycles=2.0),
        },
    }
    asm.add_animation("idle", 3.2, "loop", idle_tracks)

    banner_fire = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.75, (-14.0, 0.0, -4.0)),
        (1.05, (44.0, 0.0, 10.0)),
        (1.30, (44.0, 0.0, 10.0)),
        (1.85, (-12.0, 0.0, -4.0)),
        (2.60, (0.0, 0.0, 0.0)),
    ]
    arm_fire = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.75, (-8.0, 0.0, 0.0)),
        (1.05, (56.0, 0.0, 0.0)),
        (1.30, (56.0, 0.0, 0.0)),
        (1.85, (10.0, 0.0, 0.0)),
        (2.60, (0.0, 0.0, 0.0)),
    ]
    fire_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "siege_bed_chassis": {
            # Lift cleanly during recoil so wheels and prow stay strictly >= y=0.0
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (0.0, 0.2, 0.4)),
                (1.05, (0.0, 1.4, 2.0)),
                (1.30, (0.0, 1.4, 2.0)),
                (1.75, (0.0, 0.3, 0.6)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (0.0, 0.0, 0.0)),
                (1.05, (-3.0, 0.0, 0.0)),
                (1.30, (-3.0, 0.0, 0.0)),
                (1.75, (0.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "winch_drum": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (24.0, 0.0, 0.0)),
                (1.05, (-8.0, 0.0, 0.0)),
                (1.30, (-8.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "catapult_arm": {"rotation": arm_fire},
        "sling_cup": {"rotation": _lagged_action_track(arm_fire, 2.60, 0.10, 0.25)},
        "magma_boulder": {
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.75, (1.06, 1.06, 1.06)),
                (1.05, (1.16, 1.16, 1.16)),
                (1.30, (0.12, 0.12, 0.12)),
                (1.85, (0.12, 0.12, 0.12)),
                (2.25, (0.90, 0.90, 0.90)),
                (2.60, (1.0, 1.0, 1.0)),
            ],
        },
        "vfx_projectile_fireball": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.95, (0.0, 0.0, 0.0)),
                (1.25, (0.0, 10.0, -14.0)),
                (1.65, (0.0, 12.0, -22.0)),
                (2.00, (0.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
            "scale": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.95, (0.0, 0.0, 0.0)),
                (1.10, (1.28, 1.28, 1.28)),
                (1.55, (1.15, 1.15, 1.15)),
                (1.90, (0.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "wheel_fl": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (-4.0, 0.0, 0.0)),
                (1.05, (-14.0, 0.0, 0.0)),
                (1.30, (-14.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "wheel_fr": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (-4.0, 0.0, 0.0)),
                (1.05, (-14.0, 0.0, 0.0)),
                (1.30, (-14.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "wheel_bl": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (-4.0, 0.0, 0.0)),
                (1.05, (-14.0, 0.0, 0.0)),
                (1.30, (-14.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "wheel_br": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.75, (-4.0, 0.0, 0.0)),
                (1.05, (-14.0, 0.0, 0.0)),
                (1.30, (-14.0, 0.0, 0.0)),
                (2.60, (0.0, 0.0, 0.0)),
            ],
        },
        "scourge_banner_l1": {"rotation": banner_fire},
        "scourge_banner_l2": {"rotation": _lagged_action_track(banner_fire, 2.60, 0.10, 1.25)},
        "scourge_banner_r1": {"rotation": banner_fire},
        "scourge_banner_r2": {"rotation": _lagged_action_track(banner_fire, 2.60, 0.10, 1.25)},
    }
    asm.add_animation("fire_boulder", 2.6, "once", fire_tracks)

    return asm.build()


# ---------------------------------------------------------------------------
# 7. Export, Judge Audit, Rendering, and Report Driver
# ---------------------------------------------------------------------------


MODEL_BUILDERS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "primordial_blue_geode_sanctuary_scene": build_primordial_blue_geode_sanctuary_scene,
    "returned_veyra_infirmary_awakening_scene": build_returned_veyra_infirmary_awakening_scene,
    "ancient_class_awakening_portal_scene": build_ancient_class_awakening_portal_scene,
    "scourge_siege_catapult_prop": build_scourge_siege_catapult_prop,
}


def _export_embedded_textures(bbmodel: Mapping[str, Any], out_dir: Path, slug: str) -> Dict[str, str]:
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
    vfx = (res.get("metrics") or {}).get("vfx_and_detail_craft") or {}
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
        "floor_clip_penalty": round(float(v72a.get("floor_clip_penalty") or 0.0), 2),
        "vfx_leak_in_idle": bool(vfx.get("vfx_leak_in_idle") or False),
        "tick_snapped_pct": round(float(v72a.get("tick_snapped_pct") or 0.0), 2),
        "catmullrom_pct": round(float(v72a.get("catmullrom_pct") or 0.0), 2),
        "molang_count": int(v72a.get("molang_count") or 0),
        "td_cv": round(float(v72a.get("td_cv") or 0.0), 4),
        "uv_aniso_p90": round(float(v72a.get("effective_uv_aniso_p90") or 0.0), 3),
        "zero_thickness_plane_pct": round(float(v72a.get("zero_thickness_plane_pct") or 0.0), 2),
        "rotated_solid_cube_pct": round(float(v80a.get("rotated_solid_cube_pct") or 0.0), 2),
        "skin_adj_dl": round(float(v80a.get("skin_adj_dl") or 0.0), 4),
        "skin_border_dl": round(float(v80a.get("skin_border_dl") or 0.0), 4),
        "skin_hf_noise_e4": round(float(v80a.get("skin_hf_noise_e4") or 0.0), 2),
        "face_uv_px_min": v80a.get("face_uv_px_min"),
        "prescriptions": [str(p.get("code") or "") for p in (res.get("prescriptions") or [])],
    }


def _passes_hard_gates(m: Mapping[str, Any]) -> bool:
    return (
        float(m["clean_skin_score"]) == 100.0
        and int(m["exterior_cube_jam_pairs"]) == 0
        and int(m["coplanar_zfight_pairs"]) == 0
        and int(m["opaque_vfx_plane_wipe_count"]) == 0
        and float(m["judge_score"]) >= 95.0
        and str(m["grade"]) == "S"
        and float(m["human_calibrated_v80_score"]) >= 94.0
        and float(m["r8_craft_score"]) >= 93.0
        and float(m["floor_clip_penalty"]) == 0.0
        and float(m["floating_vfx_clutter_penalty"]) == 0.0
        and int(m["molang_count"]) == 0
        and float(m["tick_snapped_pct"]) == 100.0
        and float(m["catmullrom_pct"]) == 100.0
    )


def build_and_verify_all(
    slugs: Optional[Sequence[str]] = None,
    render_media: bool = True,
) -> Dict[str, Any]:
    """Build, stage, copy drop-in bundle, audit, and render all Exotic 3D cutscene models."""
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)

    wanted = set(slugs) if slugs else {s.slug for s in EXOTIC_MODEL_SPECS}
    assets_report: List[Dict[str, Any]] = []
    all_passed = True

    for spec in EXOTIC_MODEL_SPECS:
        if spec.slug not in wanted:
            continue

        builder = MODEL_BUILDERS[spec.slug]
        bbmodel = builder()

        stage_dir = STAGING_STUDIO_V50 / spec.family / spec.slug
        stage_dir.mkdir(parents=True, exist_ok=True)
        bb_path = stage_dir / f"{spec.slug}.bbmodel"
        bb_path.write_text(json.dumps(bbmodel, indent=2), encoding="utf-8")
        tex_paths = _export_embedded_textures(bbmodel, stage_dir, spec.slug)

        shutil.copy2(bb_path, DROPIN_MODELS_DIR / f"{spec.slug}.bbmodel")
        for key in ("diffuse_png", "emissive_png"):
            if key in tex_paths:
                src_p = Path(tex_paths[key])
                shutil.copy2(src_p, DROPIN_MODELS_DIR / src_p.name)

        judge_res = omj.judge_bbmodel(bb_path)
        metrics = _extract_gate_metrics(judge_res)
        passed = _passes_hard_gates(metrics)
        if not passed:
            all_passed = False

        renders: Dict[str, str] = {}
        if render_media:
            tt_gif = stage_dir / f"{spec.slug}_turntable.gif"
            contact_png = stage_dir / f"{spec.slug}_contact.png"
            act_gif = stage_dir / f"{spec.slug}_action.gif"

            obr.render_turntable_gif(
                bb_path,
                tt_gif,
                clip=spec.idle_clip,
                frames=36,
                fps=18,
                size=480,
                pitch_deg=spec.turntable_pitch,
                start_yaw_deg=spec.turntable_yaw,
                contact_png=contact_png,
                backdrop="dark_slate",
            )
            obr.render_action_gif(
                bb_path,
                act_gif,
                clip=spec.action_clip,
                frames=36,
                fps=20,
                size=480,
                yaw_deg=spec.action_yaw,
                pitch_deg=spec.action_pitch,
                yaw_pan_deg=spec.action_pan,
                backdrop="dark_slate",
            )
            renders["turntable_gif"] = str(tt_gif)
            renders["action_gif"] = str(act_gif)
            renders["contact_png"] = str(contact_png)

            if spec.macro_focus_bones:
                macro_png = stage_dir / f"{spec.slug}_macro_contact.png"
                oss.render_macro_part_sheet(
                    bb_path,
                    macro_png,
                    focus_bones=list(spec.macro_focus_bones),
                    views=list(spec.macro_views) if spec.macro_views else None,
                    anim_clip=spec.action_clip,
                    size=480,
                    backdrop="dark_slate",
                    fill_ratio=0.78,
                )
                renders["macro_contact_png"] = str(macro_png)

        assets_report.append(
            {
                "slug": spec.slug,
                "family": spec.family,
                "title": spec.title,
                "bbmodel_path": str(bb_path),
                "dropin_bbmodel_path": str(DROPIN_MODELS_DIR / f"{spec.slug}.bbmodel"),
                "textures": tex_paths,
                "renders": renders,
                "element_count": len(bbmodel.get("elements") or []),
                "clip_names": [str(a.get("name") or "") for a in (bbmodel.get("animations") or [])],
                "metrics": metrics,
                "passed_hard_gates": passed,
            }
        )

    report = {
        "wave_version": "v11.0",
        "engineer": "E2",
        "project": "Exotic: The Returned",
        "all_hard_gates_passed": all_passed,
        "model_count": len(assets_report),
        "dropin_models_dir": str(DROPIN_MODELS_DIR),
        "models": assets_report,
    }
    REPORT_JSON_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build, audit, and render Exotic: The Returned Clean-Skin 3D cutscene models."
    )
    parser.add_argument(
        "--slug",
        action="append",
        dest="slugs",
        help="Optional slug filter (repeatable).",
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip GIF/contact PNG rendering for rapid geometry/score iteration.",
    )
    args = parser.parse_args()

    report = build_and_verify_all(
        slugs=args.slugs,
        render_media=not args.no_render,
    )
    for item in report["models"]:
        m = item["metrics"]
        print(
            f"{item['slug']} | pass={item['passed_hard_gates']} | "
            f"judge={m['judge_score']} ({m['grade']}) | v80={m['human_calibrated_v80_score']} | "
            f"clean={m['clean_skin_score']} | r8={m['r8_craft_score']} | "
            f"jam={m['exterior_cube_jam_pairs']} | zf={m['coplanar_zfight_pairs']} | "
            f"wipe={m['opaque_vfx_plane_wipe_count']} | clutter={m['floating_vfx_clutter_penalty']} | "
            f"floor={m['floor_clip_penalty']} | rx={m['prescriptions']}"
        )
    return 0 if report["all_hard_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

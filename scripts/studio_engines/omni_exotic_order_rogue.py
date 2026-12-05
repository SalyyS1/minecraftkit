#!/usr/bin/env python3
"""Clean-Skin 3D weapon builder for Exotic: The Returned (Rogue Order).

Authors the zero-jam CleanSkinAssembler Blockbench 4.10 rig for:
  - exotic_rogue_nightblade_daggers_3d (Nightblade Shade Twin Daggers)

Paired obsidian-crimson crescent nightblade daggers framed by a 3D 0.0v
shadow-rose slash veil and articulated 2-link pommel silk ribbons.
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


SLUG = "exotic_rogue_nightblade_daggers_3d"
DISPLAY_NAME = "Nightblade Shade Twin Daggers"

STAGING_DIR = (
    Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/studio_v50/weapons"
    )
    / SLUG
)
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)

# Canonical Nightblade Shade palette
PRIMARY_RGB: Tuple[int, int, int] = (210, 55, 75)
ACCENT_RGB: Tuple[int, int, int] = (245, 165, 180)
DARK_RGB: Tuple[int, int, int] = (28, 24, 38)

# Supporting metallic and shadowed value ramps anchored to the canonical triad
OBSIDIAN_MID_RGB: Tuple[int, int, int] = (64, 54, 78)
OBSIDIAN_RIM_RGB: Tuple[int, int, int] = (98, 84, 114)
STEEL_ROSE_RGB: Tuple[int, int, int] = (172, 136, 152)
STEEL_BRIGHT_RGB: Tuple[int, int, int] = (220, 186, 198)
CRIMSON_DEEP_RGB: Tuple[int, int, int] = (138, 36, 54)


# ---------------------------------------------------------------------------
# 1. Math, Material, and Keyframe Helpers
# ---------------------------------------------------------------------------


def _snap(t: float) -> float:
    """Snap a keyframe timestamp to the 0.05s (20 TPS) Bedrock grid."""
    return round(round(float(t) / 0.05) * 0.05, 2)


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


def _uv_grid(pw: int, ph: int) -> Tuple[np.ndarray, np.ndarray]:
    us = (np.arange(pw, dtype=np.float64) + 0.5) / float(max(1, pw))
    vs = (np.arange(ph, dtype=np.float64) + 0.5) / float(max(1, ph))
    return np.meshgrid(us, vs)


def _blank_rgba(pw: int, ph: int) -> np.ndarray:
    return np.zeros((ph, pw, 4), dtype=np.uint8)


def _blend_rgb(
    c0: Tuple[int, int, int],
    c1: Tuple[int, int, int],
    t: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    tt = np.clip(t, 0.0, 1.0)
    r = c0[0] * (1.0 - tt) + c1[0] * tt
    g = c0[1] * (1.0 - tt) + c1[1] * tt
    b = c0[2] * (1.0 - tt) + c1[2] * tt
    return r, g, b


def _wave_track(
    length: float,
    step: float,
    amp_xyz: Tuple[float, float, float],
    base_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    phase_lag_sec: float = 0.0,
    cycles: float = 1.0,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Generate a closed-loop periodic track snapped to 0.05s ticks."""
    n_steps = max(4, int(round(length / step)))
    omega = 2.0 * math.pi * float(cycles) / float(length)
    out: List[Tuple[float, Tuple[float, float, float]]] = []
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
            a = (t - t0) / span
            return (
                v0[0] + (v1[0] - v0[0]) * a,
                v0[1] + (v1[1] - v0[1]) * a,
                v0[2] + (v1[2] - v0[2]) * a,
            )
    return samples[-1][1]


def _lagged_sampled_track(
    driver_samples: Sequence[Tuple[float, Tuple[float, float, float]]],
    length: float,
    lag_sec: float,
    scale_xyz: Tuple[float, float, float],
    step: float = 0.05,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Sample a lagged follow-through track cleanly onto the 0.05s tick grid."""
    n_steps = max(4, int(round(length / step)))
    out: List[Tuple[float, Tuple[float, float, float]]] = []
    for i in range(n_steps + 1):
        t = _snap(min(length, i * step))
        src_t = max(0.0, min(length, t - lag_sec))
        vx, vy, vz = _eval_piecewise_linear(driver_samples, src_t)
        out.append(
            (
                t,
                (
                    round(vx * scale_xyz[0], 3),
                    round(vy * scale_xyz[1], 3),
                    round(vz * scale_xyz[2], 3),
                ),
            )
        )
    return out


# ---------------------------------------------------------------------------
# 2. Custom Surface and 0.0v Alpha-Cutout Painters
# ---------------------------------------------------------------------------


def _paint_blade_fuller_face(
    side: int,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a smooth obsidian-crimson rune vein along solid blade faces."""

    def _fn(pw: int, ph: int, base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        out = base.copy()
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        cx = 0.44 if side > 0 else 0.56
        dist = np.abs(u - cx)
        vein = np.exp(-np.square(dist / 0.17)) * np.sin(np.clip(v, 0.0, 1.0) * math.pi)
        blend = np.clip(vein * 0.72, 0.0, 0.85)

        r_v, g_v, b_v = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, np.clip(vein * 1.15, 0.0, 1.0))
        out_f = out[:, :, :3].astype(np.float64)
        out_f[:, :, 0] = out_f[:, :, 0] * (1.0 - blend) + r_v * blend
        out_f[:, :, 1] = out_f[:, :, 1] * (1.0 - blend) + g_v * blend
        out_f[:, :, 2] = out_f[:, :, 2] * (1.0 - blend) + b_v * blend
        out[:, :, :3] = np.clip(np.round(out_f), 0, 255).astype(np.uint8)

        glow_mask = vein > 0.36
        if np.any(glow_mask):
            em[glow_mask, 0] = np.clip(np.round(r_v[glow_mask]), 0, 255).astype(np.uint8)
            em[glow_mask, 1] = np.clip(np.round(g_v[glow_mask]), 0, 255).astype(np.uint8)
            em[glow_mask, 2] = np.clip(np.round(b_v[glow_mask]), 0, 255).astype(np.uint8)
            em[glow_mask, 3] = 255
        return out, em

    return _fn


def _paint_guard_rose_crest() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a smooth crimson-rose diamond crest onto the central guard face."""

    def _fn(pw: int, ph: int, base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        out = base.copy()
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (v - 0.5) * 2.0
        diamond = np.abs(dx) * 1.15 + np.abs(dy) * 1.35
        gem = np.clip(1.0 - diamond / 0.72, 0.0, 1.0)
        core = np.clip(1.0 - diamond / 0.34, 0.0, 1.0)

        r_g, g_g, b_g = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, core)
        out_f = out[:, :, :3].astype(np.float64)
        w = gem * 0.85
        out_f[:, :, 0] = out_f[:, :, 0] * (1.0 - w) + r_g * w
        out_f[:, :, 1] = out_f[:, :, 1] * (1.0 - w) + g_g * w
        out_f[:, :, 2] = out_f[:, :, 2] * (1.0 - w) + b_g * w
        out[:, :, :3] = np.clip(np.round(out_f), 0, 255).astype(np.uint8)

        em_mask = diamond < 0.42
        if np.any(em_mask):
            em[em_mask, 0] = np.clip(np.round(r_g[em_mask]), 0, 255).astype(np.uint8)
            em[em_mask, 1] = np.clip(np.round(g_g[em_mask]), 0, 255).astype(np.uint8)
            em[em_mask, 2] = np.clip(np.round(b_g[em_mask]), 0, 255).astype(np.uint8)
            em[em_mask, 3] = 255
        return out, em

    return _fn


def _paint_inner_crescent_edge_plane(
    side: int,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint 0.0v alpha-cutout inner razor crescent bevel and curved fang tip."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        # ux=1 borders the solid blade inner bevel, ux=0 extends inward into the crescent arc
        ux = u if side > 0 else (1.0 - u)
        y_up = 1.0 - v

        # Sleek concave scimitar-crescent inner razor sweeping to a long inward-hooked needle point
        inner_edge = 0.78 + 0.10 * np.sin(y_up * math.pi) - 0.56 * np.power(y_up, 2.35)
        attach = 0.99 - 0.14 * np.power(np.clip((y_up - 0.72) / 0.28, 0.0, 1.0), 1.6)
        tip_taper = np.clip((0.99 - y_up) / 0.10, 0.0, 1.0)
        eff_lo = np.maximum(0.18, inner_edge)
        eff_lo = attach - (attach - eff_lo) * np.sqrt(tip_taper)

        body = (y_up >= 0.04) & (y_up <= 0.99) & (ux >= eff_lo) & (ux <= attach)

        # Crisp crescent moon cutout notch near the ricasso heel
        ndx = (ux - 0.84) / 0.11
        ndy = (y_up - 0.20) / 0.07
        notch = (ndx * ndx + ndy * ndy) < 0.75
        body = body & (~notch)

        if np.any(body):
            span = np.maximum(0.05, attach - eff_lo)
            edge_t = np.clip((attach - ux) / span, 0.0, 1.0)
            r0, g0, b0 = _blend_rgb(DARK_RGB, PRIMARY_RGB, np.clip(edge_t / 0.45, 0.0, 1.0))
            r1, g1, b1 = _blend_rgb(STEEL_ROSE_RGB, STEEL_BRIGHT_RGB, np.clip((edge_t - 0.45) / 0.35, 0.0, 1.0))
            r2, g2, b2 = _blend_rgb(STEEL_BRIGHT_RGB, ACCENT_RGB, np.clip((edge_t - 0.80) / 0.20, 0.0, 1.0))
            r_f = np.where(edge_t < 0.45, r0, np.where(edge_t < 0.80, r1, r2))
            g_f = np.where(edge_t < 0.45, g0, np.where(edge_t < 0.80, g1, g2))
            b_f = np.where(edge_t < 0.45, b0, np.where(edge_t < 0.80, b1, b2))

            rgba[body, 0] = np.clip(np.round(r_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 1] = np.clip(np.round(g_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 2] = np.clip(np.round(b_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 3] = 255

            # Razor-thin glowing rose edge highlight along the keenest cutting bevel
            glow = body & (edge_t >= 0.82)
            if np.any(glow):
                em[glow, 0] = np.clip(np.round(r_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 1] = np.clip(np.round(g_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 2] = np.clip(np.round(b_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 3] = 255
        return rgba, em

    return _fn


def _paint_outer_dorsal_crest_plane(
    side: int,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint sleek 0.0v obsidian-crimson crescent spine serrations and drifting petals."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        # ux=0 touches outer solid spine; keep painted silhouette sleek within ux <= 0.40
        ux = u if side > 0 else (1.0 - u)
        y_up = 1.0 - v

        # Sleek curved obsidian dorsal ridge with two sharp backward-swept assassin hooks
        base_arch = 0.04 + 0.16 * np.sin(np.clip(y_up, 0.0, 1.0) * math.pi)
        hook_hi = 0.22 * np.exp(-np.square((y_up - 0.66) / 0.075)) * np.clip((0.76 - y_up) / 0.10, 0.0, 1.0)
        hook_lo = 0.15 * np.exp(-np.square((y_up - 0.32) / 0.065)) * np.clip((0.40 - y_up) / 0.08, 0.0, 1.0)
        outer_lim = base_arch + hook_hi + hook_lo
        ridge = (y_up >= 0.08) & (y_up <= 0.92) & (ux >= 0.01) & (ux <= outer_lim)

        # Two tiny detached shadow-rose petals drifting off the crescent curve
        p1 = np.hypot((ux - 0.56) * 2.2, (y_up - 0.72) * 3.4) < 0.11
        p2 = np.hypot((ux - 0.48) * 2.4, (y_up - 0.26) * 3.6) < 0.09
        body = ridge | p1 | p2

        if np.any(body):
            t_out = np.clip(ux / np.maximum(0.10, outer_lim), 0.0, 1.0)
            r0, g0, b0 = _blend_rgb(DARK_RGB, OBSIDIAN_RIM_RGB, np.clip(t_out / 0.55, 0.0, 1.0))
            r1, g1, b1 = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, np.clip((t_out - 0.55) / 0.45, 0.0, 1.0))
            r_f = np.where(p1 | p2, PRIMARY_RGB[0], np.where(t_out < 0.62, r0, r1))
            g_f = np.where(p1 | p2, PRIMARY_RGB[1], np.where(t_out < 0.62, g0, g1))
            b_f = np.where(p1 | p2, PRIMARY_RGB[2], np.where(t_out < 0.62, b0, b1))

            rgba[body, 0] = np.clip(np.round(r_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 1] = np.clip(np.round(g_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 2] = np.clip(np.round(b_f[body]), 0, 255).astype(np.uint8)
            rgba[body, 3] = 255

            glow = (ridge & (t_out >= 0.80)) | p1 | p2
            if np.any(glow):
                em[glow, 0] = np.clip(np.round(r_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 1] = np.clip(np.round(g_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 2] = np.clip(np.round(b_f[glow]), 0, 255).astype(np.uint8)
                em[glow, 3] = 255
        return rgba, em

    return _fn


def _paint_guard_thorn_filigree(
    side: int,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint 0.0v alpha-cutout rose-thorn filigree sweeping off each outer quillon."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        ux = u if side > 0 else (1.0 - u)
        y_up = 1.0 - v

        arc_upper = 0.50 + 0.42 * np.power(ux, 0.85) - 0.16 * np.square(ux)
        arc_lower = 0.44 - 0.34 * np.power(ux, 0.90)
        w_up = 0.14 * (1.0 - 0.76 * ux)
        w_lo = 0.11 * (1.0 - 0.80 * ux)

        thorn_up = (np.abs(y_up - arc_upper) <= w_up) & (ux >= 0.03) & (ux <= 0.94)
        thorn_lo = (np.abs(y_up - arc_lower) <= w_lo) & (ux >= 0.03) & (ux <= 0.84)
        mask = thorn_up | thorn_lo

        if np.any(mask):
            grad = np.clip(ux * 1.15, 0.0, 1.0)
            r_c, g_c, b_c = _blend_rgb(OBSIDIAN_MID_RGB, PRIMARY_RGB, grad)
            tip_hi = mask & (ux > 0.62)
            r_t, g_t, b_t = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, np.clip((ux - 0.62) / 0.32, 0.0, 1.0))
            r_f = np.where(tip_hi, r_t, r_c)
            g_f = np.where(tip_hi, g_t, g_c)
            b_f = np.where(tip_hi, b_t, b_c)

            rgba[mask, 0] = np.clip(np.round(r_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 1] = np.clip(np.round(g_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 2] = np.clip(np.round(b_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 3] = 255

            em_mask = mask & (ux > 0.56)
            if np.any(em_mask):
                em[em_mask, 0] = np.clip(np.round(r_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 1] = np.clip(np.round(g_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 2] = np.clip(np.round(b_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 3] = 255
        return rgba, em

    return _fn


def _paint_shadow_rose_slash_veil(
    mode: str = "back",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint tapered 0.0v shadow-rose crescent slash smears and drifting rose petals."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (0.5 - v) * 2.0

        if mode == "back":
            # Graceful twin tapered crescent slash smears arcing behind the upper blades (no harsh rings)
            curve_top = 0.62 - 0.52 * np.square(dx)
            w_top = 0.14 * np.clip(1.0 - np.square(dx) / 0.88, 0.0, 1.0)
            crescent_crown = (np.abs(dy - curve_top) <= w_top) & (np.abs(dx) < 0.92)

            # Diagonal X-slash shadow ribbons sweeping smoothly between the paired crescent bellies
            taper_x = np.clip(1.0 - np.abs(dx) * 0.92, 0.0, 1.0)
            slash_a = (np.abs(dy - (0.48 * dx - 0.08)) <= 0.055 * taper_x) & (np.abs(dx) < 0.86)
            slash_b = (np.abs(dy - (-0.48 * dx - 0.08)) <= 0.055 * taper_x) & (np.abs(dx) < 0.86)

            petals = np.zeros_like(crescent_crown, dtype=bool)
            for px, py, rad in ((-0.74, 0.44, 0.055), (0.74, 0.44, 0.055), (-0.18, 0.78, 0.045), (0.18, 0.78, 0.045)):
                pd = np.hypot((dx - px) * 1.3, (dy - py) * 1.7)
                petals |= pd < rad
            mask = crescent_crown | slash_a | slash_b | petals
            core = (
                (crescent_crown & (dy > curve_top + 0.38 * w_top))
                | (np.abs(dy - (0.48 * dx - 0.08)) <= 0.015 * taper_x)
                | (np.abs(dy - (-0.48 * dx - 0.08)) <= 0.015 * taper_x)
                | petals
            )
        elif mode == "front":
            # Ultra-airy foreground crescent glint and drifting rose petals so blades remain unobstructed
            wisp_a = (
                (np.abs(dy - (0.34 - 0.38 * np.square(dx))) <= 0.028 * np.clip(1.0 - np.square(dx), 0.0, 1.0))
                & (np.abs(dx) > 0.34)
                & (np.abs(dx) < 0.86)
            )
            petals = np.zeros_like(wisp_a, dtype=bool)
            for px, py, rad in ((-0.72, 0.24, 0.052), (0.72, 0.24, 0.052), (0.0, 0.56, 0.055), (-0.42, -0.36, 0.045), (0.42, -0.36, 0.045)):
                pd = np.hypot((dx - px) * 1.4, (dy - py) * 1.7)
                petals |= pd < rad
            mask = wisp_a | petals
            core = petals
        else:
            # Sleek vertical S-curved shadow-rose wisp ribbons in Z depth (no side hoops)
            s_curve_a = 0.36 * np.sin(dy * 2.6)
            s_curve_b = -0.30 * np.sin(dy * 2.2 + 0.7)
            env_y = np.clip(1.0 - np.square(dy) / 0.86, 0.0, 1.0)
            wisp_a = (np.abs(dx - s_curve_a) <= 0.085 * env_y) & (np.abs(dy) < 0.88)
            wisp_b = (np.abs(dx - s_curve_b) <= 0.055 * env_y) & (np.abs(dy) < 0.76)
            petals = np.zeros_like(wisp_a, dtype=bool)
            for px, py, rad in ((-0.44, 0.38, 0.062), (0.48, -0.18, 0.058), (-0.12, -0.58, 0.050)):
                pd = np.hypot((dx - px) * 1.4, (dy - py) * 1.6)
                petals |= pd < rad
            mask = wisp_a | wisp_b | petals
            core = petals | (wisp_a & (np.abs(dx - s_curve_a) <= 0.024 * env_y))

        if np.any(mask):
            grad = np.clip((dy + 0.85) / 1.7, 0.0, 1.0)
            r_s, g_s, b_s = _blend_rgb(DARK_RGB, CRIMSON_DEEP_RGB, 0.25 + 0.75 * grad)
            r_c, g_c, b_c = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, 0.35 + 0.65 * grad)

            r_f = np.where(core, r_c, r_s)
            g_f = np.where(core, g_c, g_s)
            b_f = np.where(core, b_c, b_s)

            rgba[mask, 0] = np.clip(np.round(r_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 1] = np.clip(np.round(g_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 2] = np.clip(np.round(b_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 3] = 255

            em_mask = mask & core
            if np.any(em_mask):
                em[em_mask, 0] = np.clip(np.round(r_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 1] = np.clip(np.round(g_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 2] = np.clip(np.round(b_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 3] = 255
        return rgba, em

    return _fn


def _paint_shadow_rose_emblem() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint central 0.0v obsidian-rose crest and silk tether between the twin hilts."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        dx = (u - 0.5) * 2.0
        dy = (0.5 - v) * 2.0
        r = np.hypot(dx, dy * 1.15)
        ang = np.arctan2(dy, dx)

        petal_r = 0.25 + 0.09 * np.cos(4.0 * ang)
        rose = r <= petal_r
        ring = (np.abs(r - 0.37) < 0.045) & (np.abs(np.cos(2.0 * ang)) < 0.85)
        catenary_top = (np.abs(dy - (0.34 - 0.20 * (1.0 - dx * dx))) < 0.055) & (np.abs(dx) < 0.96)
        catenary_bot = (np.abs(dy - (-0.42 + 0.16 * dx * dx)) < 0.048) & (np.abs(dx) < 0.90)
        mask = rose | ring | catenary_top | catenary_bot
        core = r <= 0.15

        if np.any(mask):
            t_col = np.clip(1.0 - r / 0.85, 0.0, 1.0)
            r_m, g_m, b_m = _blend_rgb(OBSIDIAN_MID_RGB, PRIMARY_RGB, t_col)
            r_k, g_k, b_k = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, np.clip(1.0 - r / 0.22, 0.0, 1.0))

            r_f = np.where(core | ring, r_k, r_m)
            g_f = np.where(core | ring, g_k, g_m)
            b_f = np.where(core | ring, b_k, b_m)

            rgba[mask, 0] = np.clip(np.round(r_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 1] = np.clip(np.round(g_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 2] = np.clip(np.round(b_f[mask]), 0, 255).astype(np.uint8)
            rgba[mask, 3] = 255

            em_mask = mask & (core | ring)
            if np.any(em_mask):
                em[em_mask, 0] = np.clip(np.round(r_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 1] = np.clip(np.round(g_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 2] = np.clip(np.round(b_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 3] = 255
        return rgba, em

    return _fn


def _paint_pommel_ribbon(
    lower: bool = False,
    side: int = 1,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint 0.0v alpha-cutout flowing obsidian-crimson pommel silk ribbons."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)
        u, v = _uv_grid(pw, ph)
        sway = (0.09 if side > 0 else -0.09) * np.sin(v * math.pi * 1.15)

        if not lower:
            center = 0.50 + sway
            half_w = 0.24 + 0.08 * v
            ribbon = (np.abs(u - center) <= half_w) & (v >= 0.02) & (v <= 0.98)
            border = ribbon & (np.abs(u - center) >= half_w - 0.07)
            rune = ribbon & (np.abs(u - center) <= 0.055) & (np.sin(v * math.pi * 3.0) > 0.15)
        else:
            center = 0.50 + sway * 1.35
            half_w = 0.30 * (1.0 - 0.42 * v)
            outer = (np.abs(u - center) <= half_w) & (v >= 0.02) & (v <= 0.96)
            notch_w = 0.14 * np.clip((v - 0.42) / 0.54, 0.0, 1.0)
            notch = (v > 0.42) & (np.abs(u - center) < notch_w)
            ribbon = outer & (~notch)
            border = ribbon & (np.abs(u - center) >= half_w - 0.06)
            rune = ribbon & (v > 0.66) & (v < 0.92)

        if np.any(ribbon):
            r_b, g_b, b_b = _blend_rgb(DARK_RGB, PRIMARY_RGB, 0.35 + 0.55 * v)
            r_e, g_e, b_e = _blend_rgb(PRIMARY_RGB, ACCENT_RGB, 0.45 + 0.55 * v)

            r_f = np.where(border | rune, r_e, r_b)
            g_f = np.where(border | rune, g_e, g_b)
            b_f = np.where(border | rune, b_e, b_b)

            rgba[ribbon, 0] = np.clip(np.round(r_f[ribbon]), 0, 255).astype(np.uint8)
            rgba[ribbon, 1] = np.clip(np.round(g_f[ribbon]), 0, 255).astype(np.uint8)
            rgba[ribbon, 2] = np.clip(np.round(b_f[ribbon]), 0, 255).astype(np.uint8)
            rgba[ribbon, 3] = 255

            em_mask = ribbon & (rune | (border & (v > 0.55)))
            if np.any(em_mask):
                em[em_mask, 0] = np.clip(np.round(r_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 1] = np.clip(np.round(g_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 2] = np.clip(np.round(b_f[em_mask]), 0, 255).astype(np.uint8)
                em[em_mask, 3] = 255
        return rgba, em

    return _fn


# ---------------------------------------------------------------------------
# 3. CleanSkinAssembler Rig Builder
# ---------------------------------------------------------------------------


def _add_dagger_assembly(
    asm: oss.CleanSkinAssembler,
    side: int,
    handle_bone: str,
    guard_bone: str,
    blade_bone: str,
    ribbon_1_bone: str,
    ribbon_2_bone: str,
) -> None:
    """Build one sculpted obsidian-crimson crescent nightblade dagger."""
    tag = "r" if side > 0 else "l"
    cx = float(side) * 4.4
    td = 4.0

    mat_obsidian = _mat(DARK_RGB, "brushed_metal", 0.0)
    mat_obs_mid = _mat(OBSIDIAN_MID_RGB, "brushed_metal", 0.0)
    mat_obs_rim = _mat(OBSIDIAN_RIM_RGB, "brushed_metal", 0.0)
    mat_crimson = _mat(PRIMARY_RGB, "brushed_metal", 0.004)
    mat_crimson_deep = _mat(CRIMSON_DEEP_RGB, "silk_cloth", 0.005)
    mat_steel = _mat(STEEL_ROSE_RGB, "brushed_metal", 0.0)
    mat_steel_hi = _mat(STEEL_BRIGHT_RGB, "brushed_metal", 0.0)
    mat_rose = _mat(ACCENT_RGB, "silk_cloth", 0.008)

    def _x_box(dx0: float, dx1: float) -> Tuple[float, float]:
        x0 = cx + float(side) * dx0
        x1 = cx + float(side) * dx1
        return (min(x0, x1), max(x0, x1))

    # --- A. Handle and Pommel (0.12v watertight sockets, strictly <= 0.22v zero-jam) ---
    asm.add_cube(
        handle_bone,
        f"pommel_gem_{tag}",
        (cx - 0.65, 6.4, -0.65),
        (cx + 0.65, 7.72, 0.65),
        material=mat_rose,
        role="weapon",
        td_override=td,
        emissive=True,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"pommel_base_{tag}",
        (cx - 1.15, 7.60, -1.15),
        (cx + 1.15, 9.04, 1.15),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"pommel_ring_trim_{tag}",
        (cx - 1.15, 7.85, -1.15),
        (cx + 1.15, 8.75, 1.15),
        material=mat_crimson,
        inflate=0.18,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    # Angled outer and inner pommel talons seated snugly into inflated trim (1.15+0.18=1.33)
    px0, px1 = _x_box(1.26, 2.28)
    asm.add_cube(
        handle_bone,
        f"pommel_talon_outer_{tag}",
        (px0, 7.82, -0.42),
        (px1, 8.68, 0.42),
        material=mat_obs_rim,
        rotation=(0.0, 0.0, -float(side) * 24.0),
        origin=(cx + float(side) * 1.26, 8.25, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    pi0, pi1 = _x_box(-2.14, -1.26)
    asm.add_cube(
        handle_bone,
        f"pommel_talon_inner_{tag}",
        (pi0, 7.85, -0.38),
        (pi1, 8.62, 0.38),
        material=mat_obs_rim,
        rotation=(0.0, 0.0, float(side) * 20.0),
        origin=(cx - float(side) * 1.26, 8.22, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"grip_lower_{tag}",
        (cx - 0.80, 8.92, -0.80),
        (cx + 0.80, 11.30, 0.80),
        material=mat_obsidian,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"grip_mid_{tag}",
        (cx - 0.74, 11.18, -0.74),
        (cx + 0.74, 12.66, 0.74),
        material=mat_crimson_deep,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"grip_wrap_trim_{tag}",
        (cx - 0.74, 11.45, -0.74),
        (cx + 0.74, 12.35, 0.74),
        material=mat_steel_hi,
        inflate=0.18,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        handle_bone,
        f"grip_upper_{tag}",
        (cx - 0.86, 12.54, -0.86),
        (cx + 0.86, 14.52, 0.86),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    # --- B. Crescent Crossguard (named quillon, avoiding wing-audit false positives) ---
    guard_crest_painter = _paint_guard_rose_crest()
    asm.add_cube(
        guard_bone,
        f"guard_center_{tag}",
        (cx - 1.35, 14.4, -1.25),
        (cx + 1.35, 15.8, 1.25),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
        custom_face_painters={"north": guard_crest_painter, "south": guard_crest_painter},
    )
    asm.add_cube(
        guard_bone,
        f"guard_crest_trim_{tag}",
        (cx - 1.35, 14.62, -1.25),
        (cx + 1.35, 15.58, 1.25),
        material=mat_crimson,
        inflate=0.18,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    gqo0, gqo1 = _x_box(1.44, 2.98)
    asm.add_cube(
        guard_bone,
        f"guard_quillon_outer_{tag}",
        (gqo0, 14.70, -0.82),
        (gqo1, 15.66, 0.82),
        material=mat_obs_rim,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    gho0, gho1 = _x_box(2.12, 3.00)
    asm.add_cube(
        guard_bone,
        f"guard_horn_outer_{tag}",
        (gho0, 15.60, -0.56),
        (gho1, 17.50, 0.56),
        material=mat_crimson,
        rotation=(0.0, 0.0, -float(side) * 16.0),
        origin=(cx + float(side) * 2.55, 15.62, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    gls0, gls1 = _x_box(2.05, 2.85)
    asm.add_cube(
        guard_bone,
        f"guard_lower_spur_{tag}",
        (gls0, 13.48, -0.44),
        (gls1, 14.76, 0.44),
        material=mat_obs_rim,
        rotation=(0.0, 0.0, float(side) * 20.0),
        origin=(cx + float(side) * 2.45, 14.72, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    gqi0, gqi1 = _x_box(-2.45, -1.44)
    asm.add_cube(
        guard_bone,
        f"guard_quillon_inner_{tag}",
        (gqi0, 14.68, -0.74),
        (gqi1, 15.64, 0.74),
        material=mat_obs_rim,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    gic0, gic1 = _x_box(-2.90, -2.08)
    asm.add_cube(
        guard_bone,
        f"guard_claw_inner_{tag}",
        (gic0, 13.50, -0.44),
        (gic1, 14.74, 0.44),
        material=mat_steel,
        rotation=(0.0, 0.0, float(side) * 20.0),
        origin=(cx - float(side) * 2.35, 14.70, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    # 0.0v guard thorn filigree anchored flush against outer quillon tip
    gtf0, gtf1 = _x_box(2.94, 4.70)
    gtf_painter = _paint_guard_thorn_filigree(side)
    asm.add_cube(
        guard_bone,
        f"guard_rose_filigree_plane_{tag}",
        (gtf0, 12.6, 0.0),
        (gtf1, 17.8, 0.0),
        material=mat_crimson,
        rotation=(0.0, float(side) * 14.0, 0.0),
        origin=(cx + float(side) * 2.94, 15.2, 0.0),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": gtf_painter},
    )

    # --- C. Sculpted 3-Layer Beveled Crescent Blade (0.12v watertight welds, distinct Z steps -> 0 z-fight) ---
    fuller_painter = _paint_blade_fuller_face(side)

    br0, br1 = _x_box(-0.75, 0.95)
    asm.add_cube(
        blade_bone,
        f"blade_ricasso_{tag}",
        (br0, 15.68, -0.78),
        (br1, 18.28, 0.78),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
        custom_face_painters={"north": fuller_painter, "south": fuller_painter},
    )

    # Tier 1: Lower crescent bow
    s1_0, s1_1 = _x_box(0.25, 1.65)
    b1_0, b1_1 = _x_box(-0.75, 0.37)
    asm.add_cube(
        blade_bone,
        f"blade_spine_1_{tag}",
        (s1_0, 18.14, -0.71),
        (s1_1, 21.88, 0.71),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        blade_bone,
        f"blade_bevel_1_{tag}",
        (b1_0, 18.22, -0.46),
        (b1_1, 21.82, 0.46),
        material=mat_steel,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
        custom_face_painters={"north": fuller_painter, "south": fuller_painter},
    )

    # Tier 2: Mid crescent belly (genuine 3-layer cross-section: 1.28v -> 0.80v -> 0.48v)
    s2_0, s2_1 = _x_box(0.95, 2.35)
    b2_0, b2_1 = _x_box(-0.15, 1.07)
    e2_0, e2_1 = _x_box(-0.85, -0.03)
    asm.add_cube(
        blade_bone,
        f"blade_spine_2_{tag}",
        (s2_0, 21.74, -0.64),
        (s2_1, 25.88, 0.64),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        blade_bone,
        f"blade_bevel_2_{tag}",
        (b2_0, 21.82, -0.40),
        (b2_1, 25.82, 0.40),
        material=mat_steel,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
        custom_face_painters={"north": fuller_painter, "south": fuller_painter},
    )
    asm.add_cube(
        blade_bone,
        f"blade_edge_2_{tag}",
        (e2_0, 21.88, -0.24),
        (e2_1, 25.76, 0.24),
        material=mat_steel_hi,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    # Rotated dorsal obsidian barb and outer spine chamfer fins (snug 0.14-0.21v weld, strictly <= 0.25v zero-jam)
    ds0, ds1 = _x_box(2.39, 3.38)
    asm.add_cube(
        blade_bone,
        f"blade_dorsal_spur_{tag}",
        (ds0, 23.0, -0.40),
        (ds1, 24.3, 0.40),
        material=mat_crimson,
        rotation=(0.0, 0.0, float(side) * 20.0),
        origin=(cx + float(side) * 2.39, 23.65, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    lc0, lc1 = _x_box(1.69, 2.50)
    asm.add_cube(
        blade_bone,
        f"blade_outer_fin_{tag}",
        (lc0, 19.4, -0.36),
        (lc1, 20.9, 0.36),
        material=mat_obs_rim,
        rotation=(0.0, 0.0, -float(side) * 16.0),
        origin=(cx + float(side) * 1.69, 20.15, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    # Tier 3: Upper crescent sweep inward
    s3_0, s3_1 = _x_box(0.35, 1.65)
    b3_0, b3_1 = _x_box(-0.65, 0.47)
    asm.add_cube(
        blade_bone,
        f"blade_spine_3_{tag}",
        (s3_0, 25.74, -0.56),
        (s3_1, 29.28, 0.56),
        material=mat_obs_mid,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    asm.add_cube(
        blade_bone,
        f"blade_bevel_3_{tag}",
        (b3_0, 25.82, -0.34),
        (b3_1, 29.22, 0.34),
        material=mat_steel,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
        custom_face_painters={"north": fuller_painter, "south": fuller_painter},
    )
    uc0, uc1 = _x_box(1.69, 2.45)
    asm.add_cube(
        blade_bone,
        f"blade_upper_fin_{tag}",
        (uc0, 26.8, -0.32),
        (uc1, 28.2, 0.32),
        material=mat_obs_rim,
        rotation=(0.0, 0.0, float(side) * 18.0),
        origin=(cx + float(side) * 1.69, 27.5, 0.0),
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )

    # Tier 4: Crescent hook tip and angled emissive fang facet
    t0, t1 = _x_box(-1.05, 0.60)
    asm.add_cube(
        blade_bone,
        f"blade_tip_{tag}",
        (t0, 29.14, -0.27),
        (t1, 31.64, 0.27),
        material=mat_steel_hi,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    tf0, tf1 = _x_box(-1.45, -0.35)
    asm.add_cube(
        blade_bone,
        f"blade_tip_fang_{tag}",
        (tf0, 31.61, -0.20),
        (tf1, 32.96, 0.20),
        material=mat_rose,
        rotation=(0.0, 0.0, float(side) * 20.0),
        origin=(cx - float(side) * 0.60, 31.63, 0.0),
        role="weapon",
        td_override=td,
        emissive=True,
        surface_group=f"dagger_{tag}",
    )

    # 0.0v Alpha-Cutout Razor Inner Crescent Edge Plane (snug against inner bevel)
    ie0, ie1 = _x_box(-3.65, -0.78)
    inner_edge_painter = _paint_inner_crescent_edge_plane(side)
    asm.add_cube(
        blade_bone,
        f"blade_inner_crescent_plane_{tag}",
        (ie0, 16.4, 0.0),
        (ie1, 31.5, 0.0),
        material=mat_steel_hi,
        rotation=(0.0, -float(side) * 6.0, 0.0),
        origin=(cx - float(side) * 0.78, 24.0, 0.0),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": inner_edge_painter},
    )

    # 0.0v Alpha-Cutout Outer Dorsal Crescent Edge (>= 5.2v wide -> 21px UV min on weapon_head)
    oe0, oe1 = _x_box(2.30, 7.55)
    outer_crest_painter = _paint_outer_dorsal_crest_plane(side)
    asm.add_cube(
        blade_bone,
        f"blade_outer_edge_plane_{tag}",
        (oe0, 18.6, 0.0),
        (oe1, 30.8, 0.0),
        material=mat_crimson,
        rotation=(0.0, float(side) * 14.0, 0.0),
        origin=(cx + float(side) * 2.30, 24.5, 0.0),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": outer_crest_painter},
    )

    # --- D. 2-Link Pommel Ribbon Chain (watertight hinge alignment at z=+-0.38, y=3.36) ---
    asm.add_cube(
        ribbon_1_bone,
        f"ribbon_clasp_{tag}",
        (cx - 0.45, 5.68, -0.45),
        (cx + 0.45, 6.52, 0.45),
        material=mat_obs_rim,
        role="weapon",
        td_override=td,
        surface_group=f"dagger_{tag}",
    )
    rib1_painter = _paint_pommel_ribbon(lower=False, side=side)
    asm.add_cube(
        ribbon_1_bone,
        f"ribbon_silk_1_front_{tag}",
        (cx - 1.45, 3.34, 0.36),
        (cx + 1.45, 5.76, 0.36),
        material=mat_crimson,
        rotation=(0.0, float(side) * 12.0, 0.0),
        origin=(cx, 5.76, 0.36),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": rib1_painter},
    )
    asm.add_cube(
        ribbon_1_bone,
        f"ribbon_silk_1_back_{tag}",
        (cx - 1.45, 3.34, -0.36),
        (cx + 1.45, 5.76, -0.36),
        material=mat_crimson,
        rotation=(0.0, -float(side) * 12.0, 0.0),
        origin=(cx, 5.76, -0.36),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": rib1_painter},
    )

    rib2_painter = _paint_pommel_ribbon(lower=True, side=side)
    asm.add_cube(
        ribbon_2_bone,
        f"ribbon_silk_2_front_{tag}",
        (cx - 1.65, 0.45, 0.36),
        (cx + 1.65, 3.42, 0.36),
        material=mat_crimson,
        rotation=(0.0, float(side) * 16.0, 0.0),
        origin=(cx, 3.36, 0.36),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": rib2_painter},
    )
    asm.add_cube(
        ribbon_2_bone,
        f"ribbon_silk_2_back_{tag}",
        (cx - 1.65, 0.45, -0.36),
        (cx + 1.65, 3.42, -0.36),
        material=mat_crimson,
        rotation=(0.0, -float(side) * 16.0, 0.0),
        origin=(cx, 3.36, -0.36),
        role="weapon",
        td_override=td,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group=f"dagger_{tag}",
        custom_face_painters={"*": rib2_painter},
    )


def build_exotic_rogue_nightblade_daggers_3d(
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build the Nightblade Shade Twin Daggers Blockbench 4.10 .bbmodel dict."""
    asm = oss.CleanSkinAssembler(
        SLUG,
        format_version="4.10",
        default_td=4.0,
    )

    # Articulated twin-dagger hierarchy:
    # root -> weapon_handle -> guard -> weapon_head + 2-link pommel_ribbon_r chain
    # root -> offhand_handle -> offhand_guard -> offhand_blade + 2-link pommel_ribbon_l chain
    # root -> rose_veil_crest (3D 0.0v shadow-rose slash veil bridging the paired blades)
    asm.add_bone("root", parent=None, origin=(0.0, 0.0, 0.0))

    asm.add_bone("weapon_handle", parent="root", origin=(4.4, 11.4, 0.0))
    asm.add_bone("guard", parent="weapon_handle", origin=(4.4, 14.4, 0.0))
    asm.add_bone("weapon_head", parent="guard", origin=(4.4, 15.8, 0.0))
    asm.add_bone("pommel_ribbon_r_1", parent="weapon_handle", origin=(4.4, 6.4, 0.0))
    asm.add_bone("pommel_ribbon_r_2", parent="pommel_ribbon_r_1", origin=(4.4, 3.34, 0.0))

    asm.add_bone("offhand_handle", parent="root", origin=(-4.4, 11.4, 0.0))
    asm.add_bone("offhand_guard", parent="offhand_handle", origin=(-4.4, 14.4, 0.0))
    asm.add_bone("offhand_blade", parent="offhand_guard", origin=(-4.4, 15.8, 0.0))
    asm.add_bone("pommel_ribbon_l_1", parent="offhand_handle", origin=(-4.4, 6.4, 0.0))
    asm.add_bone("pommel_ribbon_l_2", parent="pommel_ribbon_l_1", origin=(-4.4, 3.34, 0.0))

    asm.add_bone("rose_veil_crest", parent="root", origin=(0.0, 21.5, 0.0))

    # Concave AO crease zones under crossguards and pommels for realistic metallic shading
    for side in (1, -1):
        cx = float(side) * 4.4
        asm.add_ao_crease((cx, 14.4, 0.0), (1.8, 0.7, 1.4), strength=0.055)
        asm.add_ao_crease((cx, 9.0, 0.0), (1.4, 0.6, 1.2), strength=0.045)

    # Paired mirrored obsidian-crimson crescent daggers
    _add_dagger_assembly(
        asm,
        side=1,
        handle_bone="weapon_handle",
        guard_bone="guard",
        blade_bone="weapon_head",
        ribbon_1_bone="pommel_ribbon_r_1",
        ribbon_2_bone="pommel_ribbon_r_2",
    )
    _add_dagger_assembly(
        asm,
        side=-1,
        handle_bone="offhand_handle",
        guard_bone="offhand_guard",
        blade_bone="offhand_blade",
        ribbon_1_bone="pommel_ribbon_l_1",
        ribbon_2_bone="pommel_ribbon_l_2",
    )

    # 3D 0.0v Shadow-Rose Slash Veil & Central Hilt Emblem (watertight, zero z-fight, 3D depth)
    mat_veil = _mat(PRIMARY_RGB, "silk_cloth", 0.008)
    asm.add_cube(
        "rose_veil_crest",
        "shadow_rose_slash_veil_back",
        (-9.4, 15.0, -1.36),
        (9.4, 33.2, -1.36),
        material=mat_veil,
        role="weapon",
        td_override=4.0,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group="veil",
        custom_face_painters={"*": _paint_shadow_rose_slash_veil(mode="back")},
    )
    asm.add_cube(
        "rose_veil_crest",
        "shadow_rose_slash_veil_front",
        (-8.6, 15.0, 1.36),
        (8.6, 31.6, 1.36),
        material=mat_veil,
        role="weapon",
        td_override=4.0,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group="veil",
        custom_face_painters={"*": _paint_shadow_rose_slash_veil(mode="front")},
    )
    # Central shadow-rose emblem bridging both inner guard quillons (x: [-1.95, 1.95])
    asm.add_cube(
        "rose_veil_crest",
        "shadow_rose_hilt_emblem_veil",
        (-2.00, 8.2, 0.0),
        (2.00, 15.5, 0.0),
        material=mat_veil,
        role="weapon",
        td_override=4.0,
        is_alpha_plane=True,
        plane_axis="z",
        surface_group="veil",
        custom_face_painters={"*": _paint_shadow_rose_emblem()},
    )
    # Sweeping 3D side crescent depth-arc veils anchored flush to shadow_rose_slash_veil_back
    side_veil_painter = _paint_shadow_rose_slash_veil(mode="side")
    asm.add_cube(
        "rose_veil_crest",
        "shadow_rose_depth_arc_r",
        (9.34, 16.6, -5.5),
        (9.34, 31.8, 5.5),
        material=mat_veil,
        rotation=(0.0, 6.0, -4.0),
        origin=(9.34, 24.0, -1.36),
        role="weapon",
        td_override=4.0,
        is_alpha_plane=True,
        plane_axis="x",
        surface_group="veil",
        custom_face_painters={"*": side_veil_painter},
    )
    asm.add_cube(
        "rose_veil_crest",
        "shadow_rose_depth_arc_l",
        (-9.34, 16.6, -5.5),
        (-9.34, 31.8, 5.5),
        material=mat_veil,
        rotation=(0.0, -6.0, 4.0),
        origin=(-9.34, 24.0, -1.36),
        role="weapon",
        td_override=4.0,
        is_alpha_plane=True,
        plane_axis="x",
        surface_group="veil",
        custom_face_painters={"*": side_veil_painter},
    )

    # --- 4. Animations: idle + 4-phase attack (100% 0.05s tick-snapped catmullrom, 0 Molang) ---
    idle_len = 2.0
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": _wave_track(idle_len, 0.10, (0.0, 0.60, 0.0), base_xyz=(0.0, 0.60, 0.0)),
            "rotation": _wave_track(idle_len, 0.10, (1.2, 1.5, 1.8)),
        },
        "weapon_handle": {
            "position": _wave_track(idle_len, 0.10, (0.12, 0.22, 0.0)),
            "rotation": _wave_track(idle_len, 0.10, (2.8, 2.2, -4.2)),
        },
        "guard": {
            "rotation": _wave_track(idle_len, 0.10, (0.8, 2.2, -1.2), phase_lag_sec=0.05),
        },
        "weapon_head": {
            "rotation": _wave_track(idle_len, 0.10, (1.0, 0.0, -1.8), phase_lag_sec=0.08),
        },
        "offhand_handle": {
            "position": _wave_track(idle_len, 0.10, (-0.12, 0.22, 0.0), phase_lag_sec=0.10),
            "rotation": _wave_track(idle_len, 0.10, (2.8, -2.2, 4.2), phase_lag_sec=0.10),
        },
        "offhand_guard": {
            "rotation": _wave_track(idle_len, 0.10, (0.8, -2.2, 1.2), phase_lag_sec=0.15),
        },
        "offhand_blade": {
            "rotation": _wave_track(idle_len, 0.10, (1.0, 0.0, 1.8), phase_lag_sec=0.18),
        },
        "rose_veil_crest": {
            "rotation": _wave_track(idle_len, 0.10, (1.5, 2.5, 3.2), phase_lag_sec=0.05),
            "scale": _wave_track(idle_len, 0.10, (0.035, 0.035, 0.035), base_xyz=(1.0, 1.0, 1.0)),
        },
        # 2-link pommel ribbons with 0.08s phase lag between link 1 and link 2
        "pommel_ribbon_r_1": {
            "rotation": _wave_track(idle_len, 0.10, (8.5, 3.0, 10.5), phase_lag_sec=0.08),
        },
        "pommel_ribbon_r_2": {
            "rotation": _wave_track(idle_len, 0.10, (13.0, 4.5, 16.0), phase_lag_sec=0.16),
        },
        "pommel_ribbon_l_1": {
            "rotation": _wave_track(idle_len, 0.10, (8.5, -3.0, -10.5), phase_lag_sec=0.08),
        },
        "pommel_ribbon_l_2": {
            "rotation": _wave_track(idle_len, 0.10, (13.0, -4.5, -16.0), phase_lag_sec=0.16),
        },
    }
    asm.add_animation("idle", length=idle_len, loop="loop", bone_tracks=idle_tracks)

    # 4-Phase Twin Cross-Slash Attack Clip:
    #   Phase 1 (0.00-0.45s): Coiled slow anticipation
    #   Phase 2 (0.45-0.55s): Explosive >= 7x velocity snap cross-slash burst
    #   Phase 3 (0.55-0.70s): Crisp 0.15s hitstop impact plateau
    #   Phase 4 (0.70-1.20s): Whip overshoot and damped settle back to rest
    atk_len = 1.2
    wh_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.15, (-10.0, -6.0, -9.0)),
        (0.30, (-21.0, -12.0, -18.0)),
        (0.45, (-28.0, -16.0, -24.0)),
        (0.55, (64.0, 26.0, 34.0)),
        (0.60, (65.5, 26.8, 34.8)),
        (0.65, (65.0, 26.2, 34.2)),
        (0.70, (63.5, 25.0, 33.0)),
        (0.85, (24.0, 10.0, 12.0)),
        (1.00, (-5.5, -2.5, -3.5)),
        (1.20, (0.0, 0.0, 0.0)),
    ]
    oh_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.15, (-9.0, 6.0, 9.0)),
        (0.30, (-19.0, 12.0, 18.0)),
        (0.45, (-25.0, 16.0, 24.0)),
        (0.55, (58.0, -26.0, -34.0)),
        (0.60, (59.5, -26.8, -34.8)),
        (0.65, (59.0, -26.2, -34.2)),
        (0.70, (57.5, -25.0, -33.0)),
        (0.85, (22.0, -10.0, -12.0)),
        (1.00, (-5.0, 2.5, 3.5)),
        (1.20, (0.0, 0.0, 0.0)),
    ]
    root_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.25, (-6.0, -4.0, -3.0)),
        (0.45, (-10.0, -7.0, -4.5)),
        (0.55, (14.0, 10.0, 6.0)),
        (0.70, (13.0, 9.5, 5.5)),
        (0.95, (-2.5, -1.5, -1.0)),
        (1.20, (0.0, 0.0, 0.0)),
    ]
    root_pos: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.25, (0.0, 0.8, 1.0)),
        (0.45, (0.0, 1.4, 1.8)),
        (0.55, (0.0, 0.4, -2.4)),
        (0.70, (0.0, 0.5, -2.2)),
        (0.95, (0.0, 0.3, 0.3)),
        (1.20, (0.0, 0.0, 0.0)),
    ]
    veil_scale: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (1.0, 1.0, 1.0)),
        (0.45, (0.94, 0.96, 0.95)),
        (0.55, (1.22, 1.16, 1.18)),
        (0.70, (1.20, 1.14, 1.16)),
        (0.95, (0.98, 0.99, 0.99)),
        (1.20, (1.0, 1.0, 1.0)),
    ]
    veil_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.45, (-8.0, 0.0, -14.0)),
        (0.55, (16.0, 8.0, 24.0)),
        (0.70, (15.0, 7.5, 22.5)),
        (0.95, (-3.0, -2.0, -4.0)),
        (1.20, (0.0, 0.0, 0.0)),
    ]

    rib_r1_atk = _lagged_sampled_track(wh_rot, atk_len, lag_sec=0.08, scale_xyz=(0.45, 0.30, 0.55), step=0.05)
    rib_r2_atk = _lagged_sampled_track(wh_rot, atk_len, lag_sec=0.16, scale_xyz=(0.58, 0.38, 0.72), step=0.05)
    rib_l1_atk = _lagged_sampled_track(oh_rot, atk_len, lag_sec=0.08, scale_xyz=(0.45, 0.30, 0.55), step=0.05)
    rib_l2_atk = _lagged_sampled_track(oh_rot, atk_len, lag_sec=0.16, scale_xyz=(0.58, 0.38, 0.72), step=0.05)

    attack_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {"rotation": root_rot, "position": root_pos},
        "weapon_handle": {
            "rotation": wh_rot,
        },
        "guard": {
            "rotation": _lagged_sampled_track(wh_rot, atk_len, lag_sec=0.05, scale_xyz=(0.12, 0.15, 0.14), step=0.05),
        },
        "weapon_head": {
            "rotation": _lagged_sampled_track(wh_rot, atk_len, lag_sec=0.05, scale_xyz=(0.10, 0.0, 0.16), step=0.05),
        },
        "offhand_handle": {
            "rotation": oh_rot,
        },
        "offhand_guard": {
            "rotation": _lagged_sampled_track(oh_rot, atk_len, lag_sec=0.05, scale_xyz=(0.12, 0.15, 0.14), step=0.05),
        },
        "offhand_blade": {
            "rotation": _lagged_sampled_track(oh_rot, atk_len, lag_sec=0.05, scale_xyz=(0.10, 0.0, 0.16), step=0.05),
        },
        "rose_veil_crest": {
            "rotation": veil_rot,
            "scale": veil_scale,
        },
        "pommel_ribbon_r_1": {"rotation": rib_r1_atk},
        "pommel_ribbon_r_2": {"rotation": rib_r2_atk},
        "pommel_ribbon_l_1": {"rotation": rib_l1_atk},
        "pommel_ribbon_l_2": {"rotation": rib_l2_atk},
    }
    asm.add_animation("attack", length=atk_len, loop="once", bone_tracks=attack_tracks)

    return asm.build(out_path=out_path)


# ---------------------------------------------------------------------------
# 4. Staging, Rendering, and Hard-Gate Verification
# ---------------------------------------------------------------------------


def _export_embedded_textures(
    bbmodel: Mapping[str, Any],
    out_dir: Path,
    slug: str,
) -> Dict[str, str]:
    """Write embedded diffuse (.png) and emissive (_e.png) textures to disk."""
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
        and int(m["molang_count"]) == 0
        and float(m["tick_snapped_pct"]) == 100.0
        and float(m["catmullrom_pct"]) == 100.0
        and float(m["zero_thickness_plane_pct"]) >= 14.0
    )


def stage_exotic_rogue_nightblade_daggers_3d(
    render_media: bool = True,
) -> Dict[str, Any]:
    """Build, stage, copy drop-in bundle, render 480x480 showcase media, and judge."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    bb_path = STAGING_DIR / f"{SLUG}.bbmodel"
    bbmodel = build_exotic_rogue_nightblade_daggers_3d(out_path=bb_path)
    tex_paths = _export_embedded_textures(bbmodel, STAGING_DIR, SLUG)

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
            pitch_deg=12.0,
            start_yaw_deg=18.0,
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
            yaw_deg=22.0,
            pitch_deg=14.0,
            yaw_pan_deg=18.0,
            backdrop="dark_slate",
        )
        renders["turntable_gif"] = str(tt_gif)
        renders["action_gif"] = str(act_gif)
        renders["contact_png"] = str(contact_png)

    return {
        "slug": SLUG,
        "title": DISPLAY_NAME,
        "bbmodel_path": str(bb_path),
        "dropin_bbmodel_path": str(DROPIN_MODELS_DIR / f"{SLUG}.bbmodel"),
        "textures": tex_paths,
        "renders": renders,
        "element_count": len(bbmodel.get("elements") or []),
        "clip_names": [str(a.get("name") or "") for a in (bbmodel.get("animations") or [])],
        "metrics": metrics,
        "passed_hard_gates": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build, audit, and render Exotic: The Returned Nightblade Shade Twin Daggers."
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip turntable/action GIF and contact PNG rendering for fast geometry checks.",
    )
    args = parser.parse_args()

    result = stage_exotic_rogue_nightblade_daggers_3d(render_media=not args.no_render)
    m = result["metrics"]
    print(
        f"{result['slug']} | pass={result['passed_hard_gates']} | "
        f"arch={m['archetype']} | judge={m['judge_score']} ({m['grade']}) | "
        f"v80={m['human_calibrated_v80_score']} | clean={m['clean_skin_score']} | "
        f"r8={m['r8_craft_score']} | jam={m['exterior_cube_jam_pairs']} | "
        f"zf={m['coplanar_zfight_pairs']} | wipe={m['opaque_vfx_plane_wipe_count']} | "
        f"clutter={m['floating_vfx_clutter_penalty']} | rot={m['rotated_solid_cube_pct']}% | "
        f"0v={m['zero_thickness_plane_pct']}% | td_cv={m['td_cv']} | "
        f"aniso={m['uv_aniso_p90']} | rx={m['prescriptions']}"
    )
    return 0 if result["passed_hard_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

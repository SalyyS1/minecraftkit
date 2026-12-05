#!/usr/bin/env python3
"""Clean-Skin 3D weapon builder for exotic_ranger_wind_longbow_3d (Old Road Warden Longbow).

Builds an articulated recurved heartwood wind longbow with gilded nocks,
luminous emerald bowstring, 0.0v gale-feather arrow, and a 2-link trailing
warden wind-ribbon tassel using omni_skin_shader.CleanSkinAssembler.
"""

from __future__ import annotations

import argparse
import base64
import json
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


SLUG = "exotic_ranger_wind_longbow_3d"
TITLE = "Old Road Warden Longbow"

STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/weapons"
) / SLUG
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)

# Palette anchors for Old Road Warden Longbow
RGB_PRIMARY = (120, 220, 110)
RGB_ACCENT = (235, 224, 170)
RGB_DARK = (54, 42, 34)

# Derived harmonious wood, metal, cloth, and gale-emerald shades
RGB_HEARTWOOD = (102, 74, 52)
RGB_HEARTWOOD_LIGHT = (120, 88, 62)
RGB_GOLD_AGED = (212, 194, 138)
RGB_EMERALD_DEEP = (62, 146, 68)
RGB_EMERALD_MID = (92, 186, 88)
RGB_EMERALD_BRIGHT = (186, 246, 178)

UNIFORM_TD = 4.0


# ---------------------------------------------------------------------------
# 1. Shared Math, Material, and Keyframe Helpers
# ---------------------------------------------------------------------------


def _snap(t: float) -> float:
    """Snap a keyframe timestamp to the 0.05s (20 TPS) Bedrock grid."""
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


def _uv_grid(pw: int, ph: int) -> Tuple[np.ndarray, np.ndarray]:
    us = (np.arange(pw, dtype=np.float64) + 0.5) / float(max(1, pw))
    vs = (np.arange(ph, dtype=np.float64) + 0.5) / float(max(1, ph))
    return np.meshgrid(us, vs)


def _blank_rgba(pw: int, ph: int) -> np.ndarray:
    return np.zeros((ph, pw, 4), dtype=np.uint8)


def _lerp_rgb(
    c0: Tuple[int, int, int],
    c1: Tuple[int, int, int],
    t: np.ndarray,
) -> np.ndarray:
    tt = np.clip(t, 0.0, 1.0)[:, :, None]
    a = np.array(c0, dtype=np.float64)[None, None, :]
    b = np.array(c1, dtype=np.float64)[None, None, :]
    return np.clip(np.round(a * (1.0 - tt) + b * tt), 0, 255).astype(np.uint8)


def _paint_masked_gradient(
    rgba: np.ndarray,
    mask: np.ndarray,
    c0: Tuple[int, int, int],
    c1: Tuple[int, int, int],
    t: np.ndarray,
    alpha: int = 255,
) -> None:
    grad = _lerp_rgb(c0, c1, t)
    rgba[mask, 0] = grad[mask, 0]
    rgba[mask, 1] = grad[mask, 1]
    rgba[mask, 2] = grad[mask, 2]
    rgba[mask, 3] = int(alpha)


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
    gain: float = 1.25,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Evaluate a delayed non-looping track on 0.05s ticks for follow-through lag."""
    ts = np.array([float(s[0]) for s in samples], dtype=np.float64)
    vs = np.array([s[1] for s in samples], dtype=np.float64)
    grid_ts = [_snap(i * 0.05) for i in range(int(round(length / 0.05)) + 1)]
    out: List[Tuple[float, Tuple[float, float, float]]] = []
    for t in grid_ts:
        t_src = max(0.0, min(float(ts[-1]), t - lag_sec))
        vx = float(np.interp(t_src, ts, vs[:, 0])) * gain
        vy = float(np.interp(t_src, ts, vs[:, 1])) * gain
        vz = float(np.interp(t_src, ts, vs[:, 2])) * gain
        out.append((t, (round(vx, 3), round(vy, 3), round(vz, 3))))
    return out


# ---------------------------------------------------------------------------
# 2. Custom Alpha-Cutout Surface Painters (0.0v Planes)
# ---------------------------------------------------------------------------


def _paint_gale_feather(
    flip_v: bool = False,
    horizontal: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a smooth, notched emerald-and-gold gale feather fletching plane."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        if horizontal:
            s_along = 1.0 - u
            d_perp = np.abs(v - 0.5) * 2.0
            inset = (s_along >= 0.06) & (s_along <= 0.94) & (d_perp <= 0.92)
            env = 0.86 * np.sin(np.clip(s_along, 0.0, 1.0) * math.pi * 0.92) ** 0.72
            notch = 0.22 * np.exp(-np.square((s_along - 0.62) / 0.055))
            shape = inset & (d_perp <= np.maximum(0.0, env - notch))
            spine = shape & (d_perp <= 0.14)
            edge_glow = shape & (d_perp >= np.maximum(0.0, env - notch - 0.14))
            grad_t = np.clip(0.30 + 0.65 * s_along - 0.18 * d_perp, 0.0, 1.0)
        else:
            s_along = u
            v_base = v if flip_v else (1.0 - v)
            inset = (s_along >= 0.06) & (s_along <= 0.94) & (v_base >= 0.04) & (v_base <= 0.94)
            arch = 0.88 * np.sin(np.clip(s_along, 0.0, 1.0) * math.pi * 0.88) ** 0.65
            notch_a = 0.18 * np.exp(-np.square((s_along - 0.56) / 0.055))
            notch_b = 0.14 * np.exp(-np.square((s_along - 0.78) / 0.045))
            height = np.maximum(0.0, arch - notch_a - notch_b)
            under_cut = 0.32 * np.clip((s_along - 0.58) / 0.36, 0.0, 1.0)
            shape = inset & (v_base <= height) & (v_base >= under_cut)
            spine = shape & (v_base <= under_cut + 0.16)
            edge_glow = shape & (v_base >= height - 0.14)
            grad_t = np.clip(0.25 + 0.60 * s_along + 0.20 * v_base, 0.0, 1.0)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        _paint_masked_gradient(rgba, shape, RGB_EMERALD_DEEP, RGB_PRIMARY, grad_t)
        _paint_masked_gradient(rgba, edge_glow, RGB_PRIMARY, RGB_EMERALD_BRIGHT, grad_t)
        _paint_masked_gradient(rgba, spine, RGB_GOLD_AGED, RGB_ACCENT, s_along)

        tip_em = edge_glow & (s_along >= 0.55)
        _paint_masked_gradient(em, tip_em, RGB_EMERALD_MID, RGB_PRIMARY, grad_t)
        return rgba, em

    return _fn


def _paint_arrow_blade(
    horizontal: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a barbed emerald-and-gold wind broadpoint blade cutout."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        s_tip = u if horizontal else (1.0 - u)
        d = np.abs(v - 0.5) * 2.0
        inset = (s_tip >= 0.06) & (s_tip <= 0.94) & (d <= 0.92)

        front_edge = np.clip((0.94 - s_tip) / 0.70, 0.0, 1.0) ** 0.80 * 0.88
        rear_barb = np.clip((s_tip - 0.06) / 0.24, 0.0, 1.0) * 0.88
        barb_cut = np.where(s_tip < 0.30, 0.36 * np.clip((0.30 - s_tip) / 0.22, 0.0, 1.0), 0.0)
        outer_w = np.minimum(front_edge, rear_barb)
        shape = inset & (d <= outer_w) & (d >= barb_cut)
        gold_ridge = shape & (d <= 0.24) & (s_tip <= 0.78)
        edge_bevel = shape & (d >= outer_w - 0.16)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        grad_t = np.clip(0.25 + 0.70 * s_tip, 0.0, 1.0)
        _paint_masked_gradient(rgba, shape, RGB_EMERALD_MID, RGB_PRIMARY, grad_t)
        _paint_masked_gradient(rgba, edge_bevel, RGB_PRIMARY, RGB_EMERALD_BRIGHT, grad_t)
        _paint_masked_gradient(rgba, gold_ridge, RGB_GOLD_AGED, RGB_ACCENT, grad_t)

        _paint_masked_gradient(em, edge_bevel, RGB_EMERALD_MID, RGB_PRIMARY, grad_t)
        return rgba, em

    return _fn


def _paint_wind_crest_vane(
    flip_v: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a curved heartwood-and-gold wind-leaf guard or limb crest."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        s_out = 1.0 - u
        yv = (1.0 - v) if flip_v else v
        inset = (s_out >= 0.06) & (s_out <= 0.94) & (yv >= 0.06) & (yv <= 0.94)

        center_curve = 0.22 + 0.62 * (1.0 - s_out) ** 1.15
        half_thick = 0.26 * np.sin(np.clip(s_out, 0.0, 1.0) * math.pi) ** 0.72 + 0.06
        dist = np.abs(yv - center_curve)
        main_leaf = inset & (dist <= half_thick)

        scroll_curve = center_curve + 0.20 * (1.0 - s_out)
        scroll_rib = inset & (s_out <= 0.68) & (np.abs(yv - scroll_curve) <= 0.085)

        shape = main_leaf | scroll_rib
        gold_edge = shape & ((dist >= half_thick - 0.09) | scroll_rib)
        emerald_vein = main_leaf & (dist <= half_thick * 0.28)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        grad_t = np.clip(0.20 + 0.75 * s_out, 0.0, 1.0)
        _paint_masked_gradient(rgba, shape, RGB_EMERALD_DEEP, RGB_PRIMARY, grad_t)
        _paint_masked_gradient(rgba, emerald_vein, RGB_PRIMARY, RGB_EMERALD_BRIGHT, grad_t)
        _paint_masked_gradient(rgba, gold_edge, RGB_GOLD_AGED, RGB_ACCENT, grad_t)
        return rgba, em

    return _fn


def _paint_nock_gale_ribbon(
    flip_v: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a delicate curved emerald gale-wisp trailing off a gilded recurve nock."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        s = 1.0 - u
        yv = (1.0 - v) if flip_v else v
        inset = (s >= 0.06) & (s <= 0.94) & (yv >= 0.06) & (yv <= 0.94)

        curve_a = 0.38 + 0.22 * np.sin(s * math.pi * 1.15)
        w_a = 0.20 * np.sin(np.clip(s, 0.0, 1.0) * math.pi) ** 0.70
        strand_a = inset & (np.abs(yv - curve_a) <= w_a)

        curve_b = 0.64 + 0.14 * np.sin((s + 0.20) * math.pi * 1.10)
        w_b = 0.13 * np.sin(np.clip((s - 0.12) / 0.84, 0.0, 1.0) * math.pi) ** 0.75
        strand_b = inset & (s >= 0.14) & (np.abs(yv - curve_b) <= w_b)

        shape = strand_a | strand_b
        gold_trim = strand_a & (np.abs(yv - curve_a) >= np.maximum(0.0, w_a - 0.055))
        core_glow = strand_a & (np.abs(yv - curve_a) <= w_a * 0.35)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        grad_t = np.clip(0.25 + 0.70 * s, 0.0, 1.0)
        _paint_masked_gradient(rgba, shape, RGB_EMERALD_MID, RGB_EMERALD_BRIGHT, grad_t)
        _paint_masked_gradient(rgba, gold_trim, RGB_GOLD_AGED, RGB_ACCENT, grad_t)
        _paint_masked_gradient(em, core_glow, RGB_EMERALD_MID, RGB_PRIMARY, grad_t)
        return rgba, em

    return _fn


def _paint_warden_tassel_ribbon(
    swallowtail: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a flowing emerald warden silk ribbon with gilded border and swallowtail tips."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        inset = (u >= 0.07) & (u <= 0.93) & (v >= 0.05) & (v <= 0.94)
        sway = 0.50 + 0.10 * np.sin(v * math.pi * 1.25)
        half_w = 0.24 + 0.12 * v if swallowtail else (0.28 - 0.04 * v)
        d = np.abs(u - sway)

        shape = inset & (d <= half_w)
        if swallowtail:
            notch_depth = 0.30 * np.clip(1.0 - d / 0.24, 0.0, 1.0)
            shape = shape & (v <= (0.94 - notch_depth))

        gold_border = shape & (d >= (half_w - 0.075))
        rune_center = shape & (d <= 0.065) & (v >= 0.20) & (v <= 0.64)

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        grad_t = np.clip(0.15 + 0.75 * v, 0.0, 1.0)
        _paint_masked_gradient(rgba, shape, RGB_EMERALD_DEEP, RGB_EMERALD_MID, grad_t)
        _paint_masked_gradient(rgba, gold_border, RGB_GOLD_AGED, RGB_ACCENT, grad_t)
        _paint_masked_gradient(rgba, rune_center, RGB_PRIMARY, RGB_EMERALD_BRIGHT, grad_t)

        _paint_masked_gradient(em, rune_center, RGB_EMERALD_MID, RGB_PRIMARY, grad_t)
        return rgba, em

    return _fn


# ---------------------------------------------------------------------------
# 3. Model Builder: exotic_ranger_wind_longbow_3d
# ---------------------------------------------------------------------------


def build_exotic_ranger_wind_longbow_3d(
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build the Clean-Skin Blockbench 4.10 .bbmodel for Old Road Warden Longbow."""
    asm = oss.CleanSkinAssembler(SLUG, default_td=UNIFORM_TD)

    def add_part(
        bone: str,
        name: str,
        from_xyz: Sequence[float],
        to_xyz: Sequence[float],
        **kwargs: Any,
    ) -> str:
        kwargs.setdefault("td_override", UNIFORM_TD)
        return asm.add_cube(bone, name, from_xyz, to_xyz, **kwargs)

    # Material definitions using the exact ranger palette anchors
    mat_dark_leather = _mat(RGB_DARK, style="silk_cloth", subsurface=0.004)
    mat_heartwood = _mat(RGB_HEARTWOOD, style="silk_cloth", subsurface=0.004)
    mat_heartwood_lt = _mat(RGB_HEARTWOOD_LIGHT, style="silk_cloth", subsurface=0.004)
    mat_gold = _mat(RGB_ACCENT, style="brushed_metal", subsurface=0.0)
    mat_gold_aged = _mat(RGB_GOLD_AGED, style="brushed_metal", subsurface=0.0)
    mat_emerald_gem = _mat(RGB_PRIMARY, style="brushed_metal", subsurface=0.0)
    mat_emerald_cloth = _mat(RGB_EMERALD_DEEP, style="silk_cloth", subsurface=0.005)
    mat_emerald_wrap = _mat(RGB_EMERALD_MID, style="silk_cloth", subsurface=0.005)

    # Articulated weapon rig hierarchy (no VFX/head tokens on structural bones)
    asm.add_bone("root", parent=None, origin=(0.0, 17.25, 0.0))
    asm.add_bone("weapon_handle", parent="root", origin=(2.0, 15.5, 0.0))
    asm.add_bone("weapon_guard", parent="weapon_handle", origin=(3.0, 17.5, 0.0))
    asm.add_bone("bow_limb_upper", parent="weapon_guard", origin=(3.0, 22.75, 0.0))
    asm.add_bone("bow_limb_lower", parent="weapon_guard", origin=(3.0, 11.75, 0.0))
    asm.add_bone("draw_cord_nock", parent="weapon_guard", origin=(-2.5, 18.625, 0.25))
    asm.add_bone("ribbon_tassel_1", parent="weapon_guard", origin=(6.25, 11.75, 0.0))
    asm.add_bone("ribbon_tassel_2", parent="ribbon_tassel_1", origin=(6.25, 8.25, 0.0))

    # Concave ambient occlusion creases around riser joints and grip collars
    asm.add_ao_crease(center=(3.0, 17.5, 0.0), radius=(1.8, 1.4, 1.6), strength=0.045)
    asm.add_ao_crease(center=(3.0, 22.2, 0.0), radius=(1.6, 1.2, 1.5), strength=0.045)
    asm.add_ao_crease(center=(3.0, 12.2, 0.0), radius=(1.6, 1.2, 1.5), strength=0.045)

    # ------------------------------------------------------------------
    # A. weapon_handle: mortise-tucked stepped leather & gilded grip rings
    # ------------------------------------------------------------------
    add_part(
        "weapon_handle",
        "grip_collar_top",
        (0.75, 16.75, -1.0),
        (2.98, 17.42, 1.0),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "weapon_handle",
        "grip_leather_upper",
        (1.0, 15.1, -0.75),
        (2.98, 16.9, 0.75),
        material=mat_dark_leather,
        surface_group="grip",
    )
    add_part(
        "weapon_handle",
        "grip_wrap_mid",
        (0.75, 14.35, -1.0),
        (3.15, 15.2, 1.0),
        material=mat_emerald_wrap,
        surface_group="cloth",
    )
    add_part(
        "weapon_handle",
        "grip_leather_lower",
        (1.0, 13.9, -0.75),
        (2.98, 14.5, 0.75),
        material=mat_dark_leather,
        surface_group="grip",
    )
    add_part(
        "weapon_handle",
        "grip_collar_bot",
        (0.75, 13.25, -1.0),
        (2.98, 14.0, 1.0),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "weapon_handle",
        "grip_pommel_cap",
        (1.0, 12.15, -0.75),
        (1.82, 13.4, 0.75),
        material=mat_gold_aged,
        surface_group="metal",
    )

    # ------------------------------------------------------------------
    # B. weapon_guard: center-shot arrow window, gilded warden crest, wind-gem
    # ------------------------------------------------------------------
    add_part(
        "weapon_guard",
        "riser_belly_bot",
        (3.0, 12.9, -1.25),
        (4.75, 15.4, 1.25),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "weapon_guard",
        "riser_belly_shelf",
        (3.08, 15.25, -1.125),
        (4.85, 17.6, 1.125),
        material=mat_heartwood_lt,
        surface_group="wood",
    )
    # Offset sight-window arch on -Z leaving z in [-0.50, +1.25] open for arrow
    add_part(
        "weapon_guard",
        "riser_window_arch",
        (1.4, 17.45, -1.15),
        (4.35, 19.9, -0.5),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "weapon_guard",
        "riser_upper_block",
        (1.25, 19.75, -1.25),
        (4.5, 21.65, 1.25),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "weapon_guard",
        "guard_shield_front",
        (4.65, 14.0, -1.0),
        (6.25, 17.5, 1.0),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_wind_gem",
        (6.1, 14.75, -0.75),
        (7.25, 16.75, 0.75),
        material=mat_emerald_gem,
        emissive=True,
        surface_group="gem",
    )
    add_part(
        "weapon_guard",
        "guard_gem_bezel_top",
        (6.12, 16.65, -0.875),
        (7.0, 17.35, 0.875),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_gem_bezel_bot",
        (6.12, 14.15, -0.875),
        (7.0, 14.85, 0.875),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_crown_upper",
        (4.35, 19.85, -1.0),
        (6.0, 21.35, 1.0),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_crown_ridge",
        (5.85, 20.1, -0.625),
        (6.75, 21.1, 0.625),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_rest_flange_l",
        (3.15, 16.5, 1.02),
        (5.0, 17.5, 2.25),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_rest_flange_r",
        (3.15, 16.5, -2.25),
        (5.0, 17.5, -1.02),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_socket_upper",
        (1.75, 21.5, -1.5),
        (4.65, 22.85, 1.5),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_socket_lower",
        (1.85, 11.65, -1.5),
        (4.5, 13.05, 1.5),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "weapon_guard",
        "guard_tassel_lug",
        (4.35, 11.75, -0.5),
        (6.75, 12.75, 0.5),
        material=mat_gold,
        surface_group="metal",
    )

    # 0.0v carved emerald-gold wind crests flanking the guard (offset z=0.05 to avoid z-fight)
    add_part(
        "weapon_guard",
        "guard_wind_crest_top",
        (5.0, 19.75, 0.05),
        (9.5, 23.0, 0.05),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, -8.0),
        origin=(5.25, 20.75, 0.05),
        custom_face_painters={"*": _paint_wind_crest_vane(flip_v=False)},
        surface_group="crest",
    )
    add_part(
        "weapon_guard",
        "guard_wind_crest_bot",
        (5.25, 13.0, 0.05),
        (9.75, 16.75, 0.05),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, 8.0),
        origin=(5.5, 15.0, 0.05),
        custom_face_painters={"*": _paint_wind_crest_vane(flip_v=True)},
        surface_group="crest",
    )

    # ------------------------------------------------------------------
    # C. bow_limb_upper: recurved heartwood arch + gilded nock + 0.0v vanes
    # ------------------------------------------------------------------
    add_part(
        "bow_limb_upper",
        "upper_limb_base",
        (2.0, 22.7, -1.0),
        (4.0, 25.85, 1.0),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "bow_limb_upper",
        "upper_limb_spine_inlay",
        (3.88, 23.25, -0.625),
        (4.5, 25.5, 0.625),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "bow_limb_upper",
        "upper_limb_mid",
        (0.5, 25.7, -0.75),
        (2.5, 28.6, 0.75),
        material=mat_heartwood_lt,
        surface_group="wood",
    )
    add_part(
        "bow_limb_upper",
        "upper_limb_clasp",
        (0.5, 26.5, -0.75),
        (2.5, 27.5, 0.75),
        material=mat_gold,
        inflate=0.16,
        surface_group="metal",
    )
    add_part(
        "bow_limb_upper",
        "upper_limb_arch",
        (0.5, 28.75, -0.75),
        (1.75, 31.75, 0.75),
        material=mat_heartwood_lt,
        rotation=(0.0, 0.0, 28.0),
        origin=(1.125, 28.75, 0.0),
        surface_group="wood",
    )
    add_part(
        "bow_limb_upper",
        "upper_nock_horn",
        (-1.0, 31.65, -0.5),
        (0.25, 34.15, 0.5),
        material=mat_gold,
        rotation=(0.0, 0.0, -26.0),
        origin=(-0.375, 31.65, 0.0),
        surface_group="metal",
    )
    add_part(
        "bow_limb_upper",
        "upper_nock_gem",
        (-1.8, 31.5, -0.375),
        (-0.8, 32.5, 0.375),
        material=mat_emerald_gem,
        emissive=True,
        surface_group="gem",
    )
    add_part(
        "bow_limb_upper",
        "upper_limb_wind_vane",
        (1.25, 23.25, 0.0),
        (5.5, 30.0, 0.0),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, 14.0),
        origin=(2.5, 25.5, 0.0),
        custom_face_painters={"*": _paint_wind_crest_vane(flip_v=False)},
        surface_group="crest",
    )
    add_part(
        "bow_limb_upper",
        "upper_nock_gale_ribbon",
        (0.0, 31.5, 0.0),
        (4.5, 35.0, 0.0),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, -14.0),
        origin=(0.5, 32.5, 0.0),
        custom_face_painters={"*": _paint_nock_gale_ribbon(flip_v=False)},
        surface_group="crest",
    )

    # ------------------------------------------------------------------
    # D. bow_limb_lower: symmetrical recurved heartwood arch + gilded nock
    # ------------------------------------------------------------------
    add_part(
        "bow_limb_lower",
        "lower_limb_base",
        (2.0, 8.65, -1.0),
        (4.0, 11.8, 1.0),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "bow_limb_lower",
        "lower_limb_spine_inlay",
        (3.88, 9.0, -0.625),
        (4.5, 11.25, 0.625),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "bow_limb_lower",
        "lower_limb_mid",
        (0.5, 5.9, -0.75),
        (2.5, 8.8, 0.75),
        material=mat_heartwood_lt,
        surface_group="wood",
    )
    add_part(
        "bow_limb_lower",
        "lower_limb_clasp",
        (0.5, 7.0, -0.75),
        (2.5, 8.0, 0.75),
        material=mat_gold,
        inflate=0.16,
        surface_group="metal",
    )
    add_part(
        "bow_limb_lower",
        "lower_limb_arch",
        (0.5, 2.75, -0.75),
        (1.75, 5.75, 0.75),
        material=mat_heartwood_lt,
        rotation=(0.0, 0.0, -28.0),
        origin=(1.125, 5.75, 0.0),
        surface_group="wood",
    )
    add_part(
        "bow_limb_lower",
        "lower_nock_horn",
        (-1.0, 0.35, -0.5),
        (0.25, 2.85, 0.5),
        material=mat_gold,
        rotation=(0.0, 0.0, 26.0),
        origin=(-0.375, 2.85, 0.0),
        surface_group="metal",
    )
    add_part(
        "bow_limb_lower",
        "lower_nock_gem",
        (-1.8, 2.0, -0.375),
        (-0.8, 3.0, 0.375),
        material=mat_emerald_gem,
        emissive=True,
        surface_group="gem",
    )
    add_part(
        "bow_limb_lower",
        "lower_limb_wind_vane",
        (1.0, 4.5, 0.0),
        (4.0, 11.25, 0.0),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, -12.0),
        origin=(2.0, 8.75, 0.0),
        custom_face_painters={"*": _paint_wind_crest_vane(flip_v=True)},
        surface_group="crest",
    )
    add_part(
        "bow_limb_lower",
        "lower_nock_gale_ribbon",
        (0.0, 0.25, 0.0),
        (4.5, 3.75, 0.0),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 0.0, 14.0),
        origin=(0.5, 2.5, 0.0),
        custom_face_painters={"*": _paint_nock_gale_ribbon(flip_v=True)},
        surface_group="crest",
    )

    # ------------------------------------------------------------------
    # E. draw_cord_nock: luminous emerald bowstring + 0.0v gale-feather arrow
    # ------------------------------------------------------------------
    add_part(
        "draw_cord_nock",
        "cord_nock_clasp",
        (-3.0, 18.25, -0.25),
        (-2.0, 19.25, 0.75),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "draw_cord_nock",
        "cord_upper",
        (-2.75, 19.1, 0.0),
        (-2.25, 31.42, 0.5),
        material=mat_emerald_gem,
        emissive=True,
        rotation=(0.0, 0.0, -6.2),
        origin=(-2.5, 19.1, 0.25),
        surface_group="cord",
    )
    add_part(
        "draw_cord_nock",
        "cord_lower",
        (-2.75, 3.08, 0.0),
        (-2.25, 18.4, 0.5),
        material=mat_emerald_gem,
        emissive=True,
        rotation=(0.0, 0.0, 5.1),
        origin=(-2.5, 18.4, 0.25),
        surface_group="cord",
    )
    add_part(
        "draw_cord_nock",
        "arrow_shaft_tail",
        (-6.25, 18.25, -0.125),
        (-4.65, 19.0, 0.625),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "draw_cord_nock",
        "arrow_fletch_band",
        (-4.75, 18.125, -0.25),
        (-4.0, 19.125, 0.75),
        material=mat_gold_aged,
        surface_group="metal",
    )
    add_part(
        "draw_cord_nock",
        "arrow_shaft_rear",
        (-4.1, 18.25, -0.125),
        (-2.85, 19.0, 0.625),
        material=mat_heartwood,
        surface_group="wood",
    )
    add_part(
        "draw_cord_nock",
        "arrow_nock_cap",
        (-7.0, 18.125, -0.25),
        (-6.12, 19.125, 0.75),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "draw_cord_nock",
        "arrow_shaft_front",
        (-2.15, 18.25, -0.125),
        (6.9, 19.0, 0.625),
        material=mat_heartwood_lt,
        surface_group="wood",
    )
    add_part(
        "draw_cord_nock",
        "arrow_ferrule_collar",
        (6.75, 18.0, -0.25),
        (7.75, 19.25, 0.75),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "draw_cord_nock",
        "arrow_point_spine",
        (7.6, 18.25, -0.125),
        (9.75, 19.0, 0.625),
        material=mat_emerald_gem,
        emissive=True,
        surface_group="gem",
    )

    # 0.0v gale-feather fletching vanes (3-plane 3D helical fletch) + barbed broadpoint planes
    add_part(
        "draw_cord_nock",
        "arrow_gale_feather_top",
        (-7.5, 19.0, 0.25),
        (-2.5, 21.75, 0.25),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(12.0, 0.0, 0.0),
        origin=(-5.0, 19.0, 0.25),
        custom_face_painters={"*": _paint_gale_feather(flip_v=False, horizontal=False)},
        surface_group="feather",
    )
    add_part(
        "draw_cord_nock",
        "arrow_gale_feather_bot",
        (-7.5, 15.5, 0.25),
        (-2.5, 18.25, 0.25),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(-12.0, 0.0, 0.0),
        origin=(-5.0, 18.25, 0.25),
        custom_face_painters={"*": _paint_gale_feather(flip_v=True, horizontal=False)},
        surface_group="feather",
    )
    add_part(
        "draw_cord_nock",
        "arrow_gale_feather_lat",
        (-7.5, 18.625, -2.25),
        (-2.5, 18.625, 2.75),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="y",
        rotation=(0.0, 0.0, 4.0),
        origin=(-5.0, 18.625, 0.25),
        custom_face_painters={"*": _paint_gale_feather(flip_v=False, horizontal=True)},
        surface_group="feather",
    )
    add_part(
        "draw_cord_nock",
        "arrow_point_edge_v",
        (7.25, 17.0, 0.25),
        (11.75, 20.25, 0.25),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(8.0, 0.0, 0.0),
        origin=(9.5, 18.625, 0.25),
        custom_face_painters={"*": _paint_arrow_blade(horizontal=False)},
        surface_group="blade",
    )
    add_part(
        "draw_cord_nock",
        "arrow_point_edge_h",
        (7.25, 18.625, -1.5),
        (11.75, 18.625, 2.0),
        material=mat_emerald_gem,
        is_alpha_plane=True,
        plane_axis="y",
        rotation=(-8.0, 0.0, 0.0),
        origin=(9.5, 18.625, 0.25),
        custom_face_painters={"*": _paint_arrow_blade(horizontal=True)},
        surface_group="blade",
    )

    # ------------------------------------------------------------------
    # F. 2-Link Secondary Tassel/Ribbon Chain (ribbon_tassel_1 -> ribbon_tassel_2)
    # ------------------------------------------------------------------
    add_part(
        "ribbon_tassel_1",
        "tassel_clasp_loop",
        (5.75, 10.75, -0.375),
        (6.625, 11.75, 0.375),
        material=mat_gold,
        surface_group="metal",
    )
    add_part(
        "ribbon_tassel_1",
        "tassel_ribbon_upper_core",
        (5.875, 8.25, -0.25),
        (6.5, 10.88, 0.25),
        material=mat_emerald_cloth,
        surface_group="cloth",
    )
    add_part(
        "ribbon_tassel_1",
        "tassel_ribbon_upper_plane",
        (4.75, 8.38, 0.0),
        (7.75, 11.5, 0.0),
        material=mat_emerald_cloth,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, 14.0, 0.0),
        origin=(6.25, 9.75, 0.0),
        custom_face_painters={"*": _paint_warden_tassel_ribbon(swallowtail=False)},
        surface_group="cloth",
    )

    add_part(
        "ribbon_tassel_2",
        "tassel_gem_bead",
        (5.75, 7.25, -0.5),
        (6.75, 8.25, 0.5),
        material=mat_emerald_gem,
        emissive=True,
        surface_group="gem",
    )
    add_part(
        "ribbon_tassel_2",
        "tassel_ribbon_lower_plane",
        (4.5, 2.5, 0.0),
        (8.0, 7.25, 0.0),
        material=mat_emerald_cloth,
        is_alpha_plane=True,
        plane_axis="z",
        rotation=(0.0, -14.0, 0.0),
        origin=(6.25, 5.0, 0.0),
        custom_face_painters={"*": _paint_warden_tassel_ribbon(swallowtail=True)},
        surface_group="cloth",
    )
    add_part(
        "ribbon_tassel_2",
        "tassel_ribbon_lower_cross",
        (6.25, 2.75, -1.75),
        (6.25, 7.25, 1.75),
        material=mat_emerald_cloth,
        is_alpha_plane=True,
        plane_axis="x",
        rotation=(0.0, 12.0, 0.0),
        origin=(6.25, 5.0, 0.0),
        custom_face_painters={"*": _paint_warden_tassel_ribbon(swallowtail=True)},
        surface_group="cloth",
    )

    # ------------------------------------------------------------------
    # G. Animations: idle (loop, 2.0s) and attack (once, 1.2s, 4-stage)
    # ------------------------------------------------------------------
    idle_len = 2.0
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": _wave_track(idle_len, 0.10, (0.0, 0.40, 0.0)),
            "rotation": _wave_track(idle_len, 0.10, (1.2, 2.2, 1.8)),
        },
        "weapon_handle": {
            "rotation": _wave_track(idle_len, 0.10, (1.8, 2.4, 2.0), phase_lag_sec=0.05),
        },
        "weapon_guard": {
            "rotation": _wave_track(idle_len, 0.10, (1.0, 1.4, -1.2), phase_lag_sec=0.10),
        },
        "bow_limb_upper": {
            "rotation": _wave_track(
                idle_len, 0.10, (0.0, 0.0, 2.6), base_xyz=(0.0, 0.0, 1.4), phase_lag_sec=0.05
            ),
        },
        "bow_limb_lower": {
            "rotation": _wave_track(
                idle_len, 0.10, (0.0, 0.0, -2.6), base_xyz=(0.0, 0.0, -1.4), phase_lag_sec=0.05
            ),
        },
        "draw_cord_nock": {
            "position": _wave_track(idle_len, 0.10, (-0.32, 0.0, 0.0), base_xyz=(-0.16, 0.0, 0.0)),
            "rotation": _wave_track(idle_len, 0.10, (2.0, 0.0, 0.0)),
        },
        "ribbon_tassel_1": {
            "rotation": _wave_track(
                idle_len, 0.05, (4.5, 3.0, 12.0), base_xyz=(0.0, 0.0, 5.0), phase_lag_sec=0.0
            ),
        },
        "ribbon_tassel_2": {
            "rotation": _wave_track(
                idle_len, 0.05, (6.0, 4.0, 16.0), base_xyz=(0.0, 0.0, 7.0), phase_lag_sec=0.08
            ),
        },
    }
    asm.add_animation("idle", length=idle_len, loop="loop", bone_tracks=idle_tracks)

    # Four-stage archery draw -> snap-release burst (>4.5x speed) -> hitstop dwell -> recovery
    atk_len = 1.20
    tassel_1_atk: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 4.0)),
        (0.25, (-3.0, -2.0, -8.0)),
        (0.50, (-5.0, -4.0, -14.0)),
        (0.60, (12.0, 6.0, 38.0)),
        (0.75, (10.0, 5.0, 34.0)),
        (0.95, (-2.0, -1.0, -6.0)),
        (1.20, (0.0, 0.0, 4.0)),
    ]
    tassel_2_atk = _lagged_action_track(tassel_1_atk, atk_len, lag_sec=0.08, gain=1.30)

    attack_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (-0.35, 0.25, 0.0)),
                (0.50, (-0.70, 0.55, 0.0)),
                (0.60, (0.95, -0.20, 0.0)),
                (0.75, (0.85, -0.15, 0.0)),
                (1.00, (0.15, 0.05, 0.0)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (-2.0, -4.0, 4.0)),
                (0.50, (-3.5, -8.0, 8.0)),
                (0.60, (5.5, 6.0, -12.0)),
                (0.75, (5.0, 5.5, -11.0)),
                (1.00, (1.0, 1.0, -2.0)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "weapon_handle": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (-2.0, -4.0, 6.0)),
                (0.50, (-4.0, -8.0, 12.0)),
                (0.60, (10.0, 8.0, -32.0)),
                (0.65, (9.5, 7.5, -31.0)),
                (0.70, (9.0, 7.0, -30.0)),
                (0.75, (8.5, 6.5, -29.0)),
                (0.95, (2.0, 2.0, -6.0)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "weapon_guard": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (0.0, -3.0, 4.0)),
                (0.60, (4.0, 4.0, -10.0)),
                (0.75, (3.5, 3.5, -9.0)),
                (1.00, (0.5, 0.5, -1.5)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "bow_limb_upper": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (0.0, 0.0, 8.0)),
                (0.50, (0.0, 0.0, 16.0)),
                (0.60, (0.0, 0.0, -12.0)),
                (0.65, (0.0, 0.0, -11.0)),
                (0.70, (0.0, 0.0, -10.5)),
                (0.75, (0.0, 0.0, -10.0)),
                (0.95, (0.0, 0.0, 2.5)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "bow_limb_lower": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (0.0, 0.0, -8.0)),
                (0.50, (0.0, 0.0, -16.0)),
                (0.60, (0.0, 0.0, 12.0)),
                (0.65, (0.0, 0.0, 11.0)),
                (0.70, (0.0, 0.0, 10.5)),
                (0.75, (0.0, 0.0, 10.0)),
                (0.95, (0.0, 0.0, -2.5)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "draw_cord_nock": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (-0.75, 0.0, 0.0)),
                (0.50, (-1.35, 0.0, 0.0)),
                (0.60, (1.15, 0.0, 0.0)),
                (0.75, (0.95, 0.0, 0.0)),
                (0.95, (-0.20, 0.0, 0.0)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.50, (0.0, 0.0, 6.0)),
                (0.60, (8.0, 0.0, -10.0)),
                (0.75, (7.0, 0.0, -9.0)),
                (1.00, (1.0, 0.0, -1.5)),
                (1.20, (0.0, 0.0, 0.0)),
            ],
        },
        "ribbon_tassel_1": {
            "rotation": tassel_1_atk,
        },
        "ribbon_tassel_2": {
            "rotation": tassel_2_atk,
        },
    }
    asm.add_animation("attack", length=atk_len, loop="once", bone_tracks=attack_tracks)

    # Third clip: charged gale volley with diagonal tilt, deep recurve draw, and trailing whip
    skill_len = 1.50
    tassel_1_skill: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 5.0)),
        (0.30, (-6.0, -8.0, -12.0)),
        (0.65, (-10.0, -14.0, -22.0)),
        (0.75, (16.0, 12.0, 46.0)),
        (0.95, (14.0, 10.0, 42.0)),
        (1.20, (-4.0, -3.0, -10.0)),
        (1.50, (0.0, 0.0, 5.0)),
    ]
    tassel_2_skill = _lagged_action_track(tassel_1_skill, skill_len, lag_sec=0.08, gain=1.32)

    skill_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (-2.2, 2.8, 1.5)),
                (0.65, (-3.6, 5.2, 2.4)),
                (0.75, (2.4, 1.8, -1.6)),
                (0.95, (2.0, 1.4, -1.2)),
                (1.25, (0.4, 0.4, -0.2)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (8.0, -75.0, 8.0)),
                (0.65, (14.0, -165.0, 14.0)),
                (0.75, (-8.0, -345.0, -18.0)),
                (0.95, (-7.0, -352.0, -16.0)),
                (1.25, (-1.5, -358.0, -3.0)),
                (1.50, (0.0, -360.0, 0.0)),
            ],
        },
        "weapon_handle": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (4.0, -6.0, 8.0)),
                (0.65, (8.0, -12.0, 16.0)),
                (0.75, (-12.0, 14.0, -36.0)),
                (0.80, (-11.5, 13.5, -35.0)),
                (0.85, (-11.0, 13.0, -34.0)),
                (0.95, (-10.0, 12.0, -32.0)),
                (1.25, (-2.0, 2.5, -6.0)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
        },
        "weapon_guard": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.65, (4.0, -5.0, 6.0)),
                (0.75, (-6.0, 8.0, -12.0)),
                (0.95, (-5.0, 7.0, -10.5)),
                (1.25, (-1.0, 1.5, -2.0)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
        },
        "bow_limb_upper": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (0.0, 0.0, 10.0)),
                (0.65, (0.0, 0.0, 20.0)),
                (0.75, (0.0, 0.0, -14.0)),
                (0.80, (0.0, 0.0, -13.0)),
                (0.90, (0.0, 0.0, -12.0)),
                (1.20, (0.0, 0.0, 3.0)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
        },
        "bow_limb_lower": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (0.0, 0.0, -10.0)),
                (0.65, (0.0, 0.0, -20.0)),
                (0.75, (0.0, 0.0, 14.0)),
                (0.80, (0.0, 0.0, 13.0)),
                (0.90, (0.0, 0.0, 12.0)),
                (1.20, (0.0, 0.0, -3.0)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
        },
        "draw_cord_nock": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (-0.75, 0.0, 0.0)),
                (0.65, (-1.40, 0.0, 0.0)),
                (0.75, (1.20, 0.0, 0.0)),
                (0.95, (1.00, 0.0, 0.0)),
                (1.25, (-0.20, 0.0, 0.0)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.65, (4.0, 0.0, 8.0)),
                (0.75, (-8.0, 0.0, -12.0)),
                (0.95, (-7.0, 0.0, -10.0)),
                (1.25, (-1.0, 0.0, -1.5)),
                (1.50, (0.0, 0.0, 0.0)),
            ],
        },
        "ribbon_tassel_1": {
            "rotation": tassel_1_skill,
        },
        "ribbon_tassel_2": {
            "rotation": tassel_2_skill,
        },
    }
    asm.add_animation("skill_gale_shot", length=skill_len, loop="once", bone_tracks=skill_tracks)

    return asm.build(out_path=out_path)


# ---------------------------------------------------------------------------
# 4. Staging, Texture Extraction, Rendering, and Gate Verification
# ---------------------------------------------------------------------------


def _export_embedded_textures(
    bbmodel: Mapping[str, Any],
    out_dir: Path,
    slug: str,
) -> Dict[str, str]:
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
        "rotated_solid_cube_pct": round(float(v80a.get("rotated_solid_cube_pct") or 0.0), 2),
        "zero_thickness_plane_pct": round(float(v72a.get("zero_thickness_plane_pct") or 0.0), 2),
        "tick_snapped_pct": round(float(v72a.get("tick_snapped_pct") or 0.0), 2),
        "catmullrom_pct": round(float(v72a.get("catmullrom_pct") or 0.0), 2),
        "molang_count": int(v72a.get("molang_count") or 0),
        "td_cv": round(float(v72a.get("td_cv") or 0.0), 4),
        "uv_aniso_p90": round(float(v72a.get("effective_uv_aniso_p90") or 0.0), 3),
        "skin_adj_dl": round(float(v80a.get("skin_adj_dl") or 0.0), 4),
        "skin_border_dl": round(float(v80a.get("skin_border_dl") or 0.0), 4),
        "skin_hf_noise_e4": round(float(v80a.get("skin_hf_noise_e4") or 0.0), 2),
        "floating_vfx_clutter_penalty": round(float(v72a.get("floating_vfx_clutter_penalty") or 0.0), 2),
        "floor_clip_penalty": round(float(v72a.get("floor_clip_penalty") or 0.0), 2),
        "jam_examples": list(v80a.get("jam_examples") or []),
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
    )


def stage_exotic_ranger_wind_longbow_3d(render_media: bool = True) -> Dict[str, Any]:
    """Build, stage, copy to drop-in bundle, render media, and audit the longbow."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    bb_path = STAGING_DIR / f"{SLUG}.bbmodel"
    bbmodel = build_exotic_ranger_wind_longbow_3d(out_path=bb_path)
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
            pitch_deg=14.0,
            start_yaw_deg=24.0,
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
            yaw_deg=20.0,
            pitch_deg=12.0,
            yaw_pan_deg=14.0,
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
        description="Build, render, and audit exotic_ranger_wind_longbow_3d."
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip GIF/contact PNG rendering for rapid geometry/score iteration.",
    )
    args = parser.parse_args()

    result = stage_exotic_ranger_wind_longbow_3d(render_media=not args.no_render)
    m = result["metrics"]
    print(
        f"{SLUG} | pass={result['passed_hard_gates']} | "
        f"arch={m['archetype']} | judge={m['judge_score']} ({m['grade']}) | "
        f"v80={m['human_calibrated_v80_score']} | clean={m['clean_skin_score']} | "
        f"r8={m['r8_craft_score']} | jam={m['exterior_cube_jam_pairs']} | "
        f"zf={m['coplanar_zfight_pairs']} | wipe={m['opaque_vfx_plane_wipe_count']} | "
        f"rot_solid={m['rotated_solid_cube_pct']}% | zero_pl={m['zero_thickness_plane_pct']}% | "
        f"adj_dl={m['skin_adj_dl']} | bdr_dl={m['skin_border_dl']} | hf={m['skin_hf_noise_e4']} | "
        f"td_cv={m['td_cv']} | aniso={m['uv_aniso_p90']} | rx={m['prescriptions']}"
    )
    if m["jam_examples"]:
        print("JAM_EXAMPLES:", json.dumps(m["jam_examples"], indent=2))
    return 0 if result["passed_hard_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

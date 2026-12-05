#!/usr/bin/env python3
"""Wave v9.3 Lab 3: Torso, Pelvis, and Smooth Continuous Outer Skin Mastery.

Builds, audits, exports, and macro-renders 4 master anatomical torso rigs using
CleanSkinAssembler with flush 0.00v axial spine stacking, concentric inflate
clothing/armor shells, zero cube jamming, and continuous world-space Oklab
outer skin shading:
  1. torso_01_slender_hourglass_shrine_robe
  2. torso_02_heroic_v_taper_cuirass
  3. torso_03_lithe_fox_quadruped_body
  4. torso_04_arched_dragon_thorax
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_anatomy_studio as oas
import omni_bb_renderer as obr
import omni_corpus as oc
import omni_skin_shader as oss


LAB_3_ID = "v93_torsos_lab"
MANIFEST_FILENAME = "manifest_v93_torsos.json"


# ---------------------------------------------------------------------------
# Smooth Oklab Torso Surface & 0.0v Alpha-Cutout Painters
# ---------------------------------------------------------------------------


def _paint_transparent_face(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Transparent cap for open-ended concentric inflate garment/armor shells."""
    return np.zeros((ph, pw, 4), dtype=np.uint8), None


def _paint_shrine_skirt_hem(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add soft hakama pleats and a smooth brushed-gold lower hem band."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    pleat = 0.045 * np.sin(u * math.pi * 6.0)
    rgb_f = np.clip(rgb_f * (1.0 + pleat[:, :, None]), 0.0, 255.0)

    w_gold = np.exp(-np.square((v - 0.84) / 0.068)) * 0.72
    w_thin = np.exp(-np.square((v - 0.72) / 0.042)) * 0.34
    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.125, 84.0), dtype=np.float64)
    w_tot = np.clip(w_gold + w_thin, 0.0, 0.80)
    rgb_f = rgb_f * (1.0 - w_tot[:, :, None]) + gold_rgb[None, None, :] * w_tot[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_obi_brocade_band(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a smooth crimson-and-gold shrine obi waist sash with central obijime cord."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.84, 0.128, 84.0), dtype=np.float64)
    ivory_rgb = np.array(oss.oklch_to_rgb(0.92, 0.022, 80.0), dtype=np.float64)

    w_edges = (
        np.exp(-np.square((v - 0.14) / 0.075)) * 0.56
        + np.exp(-np.square((v - 0.86) / 0.075)) * 0.56
    )
    w_cord = np.exp(-np.square((v - 0.50) / 0.090)) * 0.80
    w_knot = np.exp(-(np.square((u - 0.50) / 0.11) + np.square((v - 0.50) / 0.20))) * 0.72

    rgb_f = rgb_f * (1.0 - w_edges[:, :, None]) + gold_rgb[None, None, :] * w_edges[:, :, None]
    rgb_f = rgb_f * (1.0 - w_cord[:, :, None]) + ivory_rgb[None, None, :] * w_cord[:, :, None]
    rgb_f = rgb_f * (1.0 - w_knot[:, :, None]) + gold_rgb[None, None, :] * w_knot[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_shrine_chest_inner_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint smooth porcelain V-neck collarbone and crimson-bordered inner kimono wrap."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    # Graceful porcelain V-neck descending from collarbone (v=0) to v=0.35 at center u=0.50
    v_neck = 0.35 - 1.18 * np.abs(u - 0.50)
    skin_w = np.clip((v_neck - v) / 0.08, 0.0, 1.0)

    skin_L = 0.855 + 0.014 * (0.25 - v) - 0.010 * np.exp(-np.square((v - 0.14) / 0.06)) * np.cos((u - 0.5) * 8.0)
    skin_C = np.full_like(v, 0.044)
    skin_h = np.full_like(v, 48.0)
    skin_rgb = oss._oklch_to_rgb_np(skin_L, skin_C, skin_h).astype(np.float64)

    collar_dist = np.abs(v - (v_neck + 0.065))
    collar_w = np.exp(-np.square(collar_dist / 0.055)) * np.clip((0.55 - v) / 0.12, 0.0, 1.0) * 0.86
    crimson_rgb = np.array(oss.oklch_to_rgb(0.50, 0.165, 25.0), dtype=np.float64)

    cross_u = 0.50 + 0.24 * np.clip(v - 0.35, 0.0, 0.65)
    cross_w = np.exp(-np.square((u - cross_u) / 0.042)) * np.clip((v - 0.33) / 0.08, 0.0, 1.0) * 0.44

    rgb_f = rgb_f * (1.0 - collar_w[:, :, None]) + crimson_rgb[None, None, :] * collar_w[:, :, None]
    rgb_f = rgb_f * (1.0 - cross_w[:, :, None]) + crimson_rgb[None, None, :] * cross_w[:, :, None]
    rgb_f = rgb_f * (1.0 - skin_w[:, :, None]) + skin_rgb * skin_w[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_shrine_haori_open_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Alpha-carve the front of the snow-white silk shrine haori cleanly open in the center."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    du_center = np.abs(u - 0.50)
    half_open = 0.22 + 0.055 * np.sin(v * math.pi * 0.85)
    keep = du_center >= half_open

    edge_dist = np.maximum(0.0, du_center - half_open)
    w_crimson = np.exp(-np.square(edge_dist / 0.052)) * 0.84
    w_gold = np.exp(-np.square((edge_dist - 0.068) / 0.030)) * 0.60
    crimson_rgb = np.array(oss.oklch_to_rgb(0.50, 0.165, 25.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.125, 84.0), dtype=np.float64)

    rgb_f = rgb_f * (1.0 - w_crimson[:, :, None]) + crimson_rgb[None, None, :] * w_crimson[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_shrine_haori_back_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add a refined crimson-and-gold back collar trim and lower hem accent to the snow-white haori."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    crimson_rgb = np.array(oss.oklch_to_rgb(0.50, 0.165, 25.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.125, 84.0), dtype=np.float64)

    w_top = np.exp(-np.square((v - 0.10) / 0.06)) * 0.62
    w_hem = np.exp(-np.square((v - 0.88) / 0.06)) * 0.56
    d_crest = np.abs(u - 0.50) / 0.11 + np.abs(v - 0.36) / 0.14
    w_crest = np.clip(1.25 - d_crest, 0.0, 1.0) * 0.72

    rgb_f = rgb_f * (1.0 - w_top[:, :, None]) + crimson_rgb[None, None, :] * w_top[:, :, None]
    rgb_f = rgb_f * (1.0 - w_hem[:, :, None]) + crimson_rgb[None, None, :] * w_hem[:, :, None]
    rgb_f = rgb_f * (1.0 - w_crest[:, :, None]) + gold_rgb[None, None, :] * w_crest[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_shrine_ribbon_tail(
    side: str = "right",
    is_side_tassel: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a graceful 0.0v alpha-carved crimson-and-gold silk ribbon tail sweeping from top to bottom."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        # v=0 is top attachment at waist obi; v=1 is fluttering lower swallowtail tip
        s = u if side == "right" else (1.0 - u)

        if is_side_tassel:
            # Slender graceful gold-edged crimson tassel ribbon hanging smoothly from obi waist
            center_s = 0.50 + 0.12 * np.sin(v * math.pi * 0.90)
            half_w = 0.17 + 0.07 * v
        else:
            # Wide sweeping obi back bow tail curving outward to frame the hourglass silhouette
            center_s = 0.26 + 0.42 * np.power(v, 1.05)
            half_w = 0.22 + 0.11 * v

        dist = np.abs(s - center_s)
        notch_v = 0.97 - 0.13 * np.clip(1.0 - dist / np.maximum(0.05, half_w * 0.65), 0.0, 1.0)
        inside = (dist <= half_w) & (v <= notch_v) & (v >= 0.01)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        C_buf = np.zeros((ph, pw), dtype=np.float64)
        h_buf = np.zeros((ph, pw), dtype=np.float64)
        alpha = np.where(inside, 255, 0).astype(np.uint8)

        if np.any(inside):
            vi = v[inside]
            rel_d = dist[inside] / np.maximum(0.05, half_w[inside])
            w_edge_gold = np.exp(-np.square((rel_d - 0.84) / 0.17)) * 0.78
            w_hem_gold = np.exp(-np.square((vi - 0.83) / 0.085)) * 0.84
            w_gold = np.clip(w_edge_gold + w_hem_gold, 0.0, 0.90)

            if is_side_tassel:
                # Deep shrine crimson ribbon with warm gold knot at top & gilded swallowtail tip
                top_gold = np.exp(-np.square((vi - 0.08) / 0.07)) * 0.72
                w_gold = np.clip(w_gold + top_gold, 0.0, 0.90)
                base_L = 0.50 - 0.05 * vi + 0.02 * np.cos(rel_d * math.pi)
                base_C = np.full_like(vi, 0.162)
                base_h = np.full_like(vi, 25.0)
            else:
                base_L = 0.53 - 0.06 * vi + 0.024 * np.cos(rel_d * math.pi)
                base_C = np.full_like(vi, 0.165)
                base_h = np.full_like(vi, 25.0)

            L_buf[inside] = base_L * (1.0 - w_gold) + 0.84 * w_gold
            C_buf[inside] = base_C * (1.0 - w_gold) + 0.128 * w_gold
            dh = ((84.0 - base_h + 180.0) % 360.0) - 180.0
            h_buf[inside] = (base_h + dh * w_gold) % 360.0

        rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


def _paint_cuirass_front_crest(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sculpted ivory-and-gold breastplate contours and a radiant sapphire chest crest."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.132, 83.0), dtype=np.float64)
    ivory_hi = np.array(oss.oklch_to_rgb(0.95, 0.016, 82.0), dtype=np.float64)
    ivory_sh = np.array(oss.oklch_to_rgb(0.77, 0.020, 245.0), dtype=np.float64)

    # Sculpted pectoral bevels + subtle sternum centerline highlight
    pec_hi = np.exp(-np.square((v - 0.30) / 0.18)) * np.exp(-np.square((np.abs(u - 0.50) - 0.24) / 0.14)) * 0.34
    pec_sh = np.exp(-np.square((v - 0.62) / 0.16)) * 0.22
    rgb_f = rgb_f * (1.0 - pec_hi[:, :, None]) + ivory_hi[None, None, :] * pec_hi[:, :, None]
    rgb_f = rgb_f * (1.0 - pec_sh[:, :, None]) + ivory_sh[None, None, :] * pec_sh[:, :, None]

    # Refined architectural gold trim: clean collar arch, lower V-taper hem, and slender side filigree
    v_collar = 0.08 + 0.11 * np.exp(-np.square((u - 0.50) / 0.24))
    w_collar = np.exp(-np.square((v - v_collar) / 0.038)) * 0.84
    v_lower = 0.91 - 0.16 * np.abs(u - 0.50) * 2.0
    w_lower = np.exp(-np.square((v - v_lower) / 0.040)) * 0.82
    # Clean lateral V-chevron framing the central crest without clutter
    v_rib = 0.44 + 0.26 * (np.abs(u - 0.50) - 0.14)
    w_rib = (
        np.exp(-np.square((v - v_rib) / 0.032))
        * np.clip((np.abs(u - 0.50) - 0.15) / 0.08, 0.0, 1.0)
        * 0.58
    )

    w_gold = np.clip(w_collar + w_lower + w_rib, 0.0, 0.88)
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    # Sculpted golden bezel + radiant sapphire diamond chest crest at (u=0.50, v=0.39)
    d_gem = np.abs(u - 0.50) / 0.092 + np.abs(v - 0.39) / 0.155
    bezel_w = np.exp(-np.square((d_gem - 1.12) / 0.22)) * 0.90
    rgb_f = rgb_f * (1.0 - bezel_w[:, :, None]) + gold_rgb[None, None, :] * bezel_w[:, :, None]

    gem_mask = d_gem <= 1.0
    if np.any(gem_mask):
        t_rad = np.clip(d_gem[gem_mask], 0.0, 1.0)
        L_g = 0.84 - 0.32 * t_rad
        C_g = 0.178 + 0.018 * (1.0 - t_rad)
        h_g = 216.0 + 32.0 * t_rad
        gem_rgb = oss._oklch_to_rgb_np(L_g, C_g, h_g)
        rgb_f[gem_mask] = gem_rgb.astype(np.float64)
        em_rgb = oss._oklch_to_rgb_np(np.clip(L_g + 0.08, 0.0, 0.98), C_g, h_g)
        em[gem_mask, :3] = em_rgb
        em[gem_mask, 3] = np.clip((1.0 - 0.42 * t_rad) * 215.0, 0.0, 225.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, em


def _paint_cuirass_back_plate(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint clean backplate spine contour and golden shoulder-blade trim."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.130, 83.0), dtype=np.float64)
    w_spine = np.exp(-np.square((u - 0.50) / 0.052)) * 0.72
    w_top = np.exp(-np.square((v - 0.10) / 0.050)) * 0.76
    w_bot = np.exp(-np.square((v - 0.89) / 0.050)) * 0.74
    w_gold = np.clip(w_spine + w_top + w_bot, 0.0, 0.86)
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_cuirass_side_armhole(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Carve a clean upper armhole opening on cuirass sides so quilted gambeson shows through."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    d_arm = np.square((u - 0.50) / 0.34) + np.square((v - 0.28) / 0.28)
    keep = d_arm >= 1.0

    rim_w = np.exp(-np.square((np.sqrt(np.maximum(0.0, d_arm)) - 1.12) / 0.16)) * 0.78
    bot_w = np.exp(-np.square((v - 0.89) / 0.055)) * 0.72
    gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.130, 83.0), dtype=np.float64)
    w_g = np.clip(rim_w + bot_w, 0.0, 0.86)
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_plackart_waist_guard(
    is_front: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint articulated ivory-gold plackart waist plates with smooth horizontal lame bands."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        rgb_f = out[:, :, :3].astype(np.float64)

        gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.130, 83.0), dtype=np.float64)
        lame = np.exp(-np.square((v - 0.52) / 0.072)) * 0.42
        if is_front:
            v_chev = 0.24 + 0.48 * np.abs(u - 0.50) * 2.0
            w_chev = np.exp(-np.square((v - v_chev) / 0.070)) * 0.70
        else:
            w_chev = np.exp(-np.square((u - 0.50) / 0.068)) * 0.56

        w_gold = np.clip(lame + w_chev, 0.0, 0.84)
        rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_war_belt_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a smooth brushed-gold paladin buckle centered on the dark leather war belt."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.82, 0.132, 83.0), dtype=np.float64)
    in_buckle = (np.abs(u - 0.50) <= 0.12) & (np.abs(v - 0.50) <= 0.34)
    w_b = np.where(in_buckle, 0.90, 0.0)
    w_trim = (
        np.exp(-np.square((v - 0.15) / 0.08)) * 0.46
        + np.exp(-np.square((v - 0.85) / 0.08)) * 0.46
    )
    w_g = np.clip(w_b + w_trim, 0.0, 0.92)
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_tasset_plate(
    is_tabard: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint smooth ivory-gold armored hip tasset or royal-blue front tabard banner."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        rgb_f = out[:, :, :3].astype(np.float64)

        gold_rgb = np.array(oss.oklch_to_rgb(0.82, 0.130, 83.0), dtype=np.float64)
        if is_tabard:
            w_l = np.exp(-np.square((u - 0.12) / 0.055)) * 0.78
            w_r = np.exp(-np.square((u - 0.88) / 0.055)) * 0.78
            w_b = np.exp(-np.square((v - 0.86) / 0.060)) * 0.80
            d_star = np.abs(u - 0.50) / 0.16 + np.abs(v - 0.44) / 0.16
            w_star = np.clip(1.20 - d_star, 0.0, 1.0) * 0.75
            w_g = np.clip(w_l + w_r + w_b + w_star, 0.0, 0.88)
        else:
            w_mid = np.exp(-np.square((v - 0.48) / 0.070)) * 0.52
            w_bot = np.exp(-np.square((v - 0.85) / 0.072)) * 0.78
            w_g = np.clip(w_mid + w_bot, 0.0, 0.86)

        rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_fox_chest_ruff_front(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a plush 0.0v alpha-carved snow-white kitsune chest mane ruff with soft layered fur tufts."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    uc = u - 0.50

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    C_buf = np.zeros((ph, pw), dtype=np.float64)
    h_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.zeros((ph, pw), dtype=np.uint8)

    # 5 sweeping plush snow-white fur plumes forming a sculpted V-shaped kitsune chest mane
    tufts = [
        (0.00, 0.04, 0.92, 0.22, False),
        (-0.18, 0.06, 0.80, 0.18, False),
        (0.18, 0.06, 0.80, 0.18, False),
        (-0.34, 0.10, 0.62, 0.15, True),
        (0.34, 0.10, 0.62, 0.15, True),
    ]
    for cx, v0, length, half_w, crimson_accent in tufts:
        dv = v - v0
        t = dv / max(1e-4, length)
        curve = np.sign(cx) * 0.065 * np.square(np.clip(t, 0.0, 1.0))
        du = (uc - cx) - curve
        w_prof = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.76 + 0.24)
        w_prof *= np.clip((1.0 - t) * 2.5, 0.0, 1.0)
        inside = (t >= 0.0) & (t <= 1.0) & (np.abs(du) <= w_prof)
        if np.any(inside):
            ti = np.clip(t[inside], 0.0, 1.0)
            alpha[inside] = 255
            L_w = 0.955 - 0.055 * ti - 0.018 * np.abs(du[inside] / np.maximum(0.04, w_prof[inside]))
            C_w = 0.013 + 0.006 * ti
            h_w = np.full_like(ti, 70.0)
            if crimson_accent:
                cw = np.clip((ti - 0.68) / 0.32, 0.0, 1.0) * 0.85
                L_w = L_w * (1.0 - cw) + 0.54 * cw
                C_w = C_w * (1.0 - cw) + 0.175 * cw
                h_w = h_w * (1.0 - cw) + 25.0 * cw
            L_buf[inside] = L_w
            C_buf[inside] = C_w
            h_buf[inside] = h_w

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, None


def _paint_fox_shoulder_ruff(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint backward-swept 0.0v plush snow-white fox shoulder mane (plane_axis='x': u=1 front -> u=0 back)."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    s = 1.0 - u

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    C_buf = np.zeros((ph, pw), dtype=np.float64)
    h_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.zeros((ph, pw), dtype=np.uint8)

    plumes = [
        (0.04, 0.22, 14.0, 0.84, 0.145, False),
        (0.04, 0.46, 22.0, 0.92, 0.155, True),
        (0.06, 0.70, 28.0, 0.74, 0.135, False),
    ]
    for s0, v0, ang_deg, length, half_w, crimson_tip in plumes:
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        ds = s - s0
        dv = v - v0
        along = ds * ca + dv * sa
        across = -ds * sa + dv * ca
        t = along / max(1e-4, length)
        curve = 0.04 * np.square(np.clip(t, 0.0, 1.1))
        ac = across - curve
        w_prof = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.78 + 0.22)
        w_prof *= np.clip((1.0 - t) * 2.8, 0.0, 1.0)
        inside = (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_prof)
        if np.any(inside):
            ti = np.clip(t[inside], 0.0, 1.0)
            alpha[inside] = 255
            L_w = 0.945 - 0.05 * ti - 0.022 * v[inside]
            C_w = 0.014 + 0.005 * ti
            h_w = np.full_like(ti, 70.0)
            if crimson_tip:
                cw = np.clip((ti - 0.70) / 0.30, 0.0, 1.0) * 0.85
                L_w = L_w * (1.0 - cw) + 0.54 * cw
                C_w = C_w * (1.0 - cw) + 0.175 * cw
                h_w = h_w * (1.0 - cw) + 25.0 * cw
            L_buf[inside] = L_w
            C_buf[inside] = C_w
            h_buf[inside] = h_w

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, None


def _paint_fox_shrine_waist_cord(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Carve a slender crimson-and-gold shrine cord sash band across the midsection of the fox waist shell."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    keep = (u >= 0.30) & (u <= 0.70)
    gold_rgb = np.array(oss.oklch_to_rgb(0.84, 0.130, 84.0), dtype=np.float64)
    braid = np.exp(-np.square((u - 0.50) / 0.075)) * (0.45 + 0.32 * np.sin(v * math.pi * 6.0))
    edges = (
        np.exp(-np.square((u - 0.35) / 0.035)) * 0.58
        + np.exp(-np.square((u - 0.65) / 0.035)) * 0.58
    )
    w_g = np.clip(braid + edges, 0.0, 0.85)
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_fox_shrine_cord_top(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Carve the matching dorsal top/bottom strap of the crimson-and-gold fox shrine sash."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    keep = (v >= 0.30) & (v <= 0.70)
    gold_rgb = np.array(oss.oklch_to_rgb(0.84, 0.130, 84.0), dtype=np.float64)
    w_mid = np.exp(-np.square((v - 0.50) / 0.075)) * 0.72
    rgb_f = rgb_f * (1.0 - w_mid[:, :, None]) + gold_rgb[None, None, :] * w_mid[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_fox_collar_braid(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add smooth braided gold-and-ivory shimenawa rope sheen to the upright fox shrine collar cord."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.84, 0.128, 84.0), dtype=np.float64)
    twist = 0.5 + 0.5 * np.sin((u * 5.0 + v * 2.0) * math.pi)
    w_g = np.clip(twist * 0.48, 0.0, 0.58)
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_dragon_ventral_scutes(
    scute_count: float = 4.0,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint smooth broad ivory-gold dragon ventral belly scute grooves."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        rgb_f = out[:, :, :3].astype(np.float64)

        wave = np.sin(v * math.pi * scute_count * 2.0)
        shade_rgb = np.array(oss.oklch_to_rgb(0.68, 0.092, 76.0), dtype=np.float64)
        hi_rgb = np.array(oss.oklch_to_rgb(0.92, 0.052, 86.0), dtype=np.float64)

        keel = np.exp(-np.square((u - 0.50) / 0.34))
        w_sh = np.clip(-wave, 0.0, 1.0) * 0.34
        w_hi = np.clip(wave, 0.0, 1.0) * 0.28 * keel
        rgb_f = rgb_f * (1.0 - w_sh[:, :, None]) + shade_rgb[None, None, :] * w_sh[:, :, None]
        rgb_f = rgb_f * (1.0 - w_hi[:, :, None]) + hi_rgb[None, None, :] * w_hi[:, :, None]

        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_dragon_neck_collar_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint an imperial golden dragon collar with a luminous jade medallion centered on the throat."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    # Jade filigree band running across the collar center
    jade_rgb = np.array(oss.oklch_to_rgb(0.55, 0.145, 160.0), dtype=np.float64)
    w_band = np.exp(-np.square((v - 0.50) / 0.18)) * 0.45
    rgb_f = rgb_f * (1.0 - w_band[:, :, None]) + jade_rgb[None, None, :] * w_band[:, :, None]

    # Glowing jade diamond medallion centered on throat
    d_gem = np.abs(u - 0.50) / 0.15 + np.abs(v - 0.50) / 0.32
    gem_mask = d_gem <= 1.0
    if np.any(gem_mask):
        t_rad = np.clip(d_gem[gem_mask], 0.0, 1.0)
        L_g = 0.80 - 0.24 * t_rad
        C_g = np.full_like(t_rad, 0.165)
        h_g = 152.0 + 18.0 * t_rad
        gem_rgb = oss._oklch_to_rgb_np(L_g, C_g, h_g)
        rgb_f[gem_mask] = gem_rgb.astype(np.float64)
        em_rgb = oss._oklch_to_rgb_np(np.clip(L_g + 0.08, 0.0, 0.96), C_g, h_g)
        em[gem_mask, :3] = em_rgb
        em[gem_mask, 3] = np.clip((1.0 - 0.40 * t_rad) * 210.0, 0.0, 220.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, em


def _paint_dragon_pectoral_harness_side(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Carve a swept imperial golden-jade flank harness strap around the dragon thorax."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    band_center = 0.48 + 0.22 * (v - 0.50)
    dist = np.abs(u - band_center)
    keep = dist <= 0.26

    jade_rgb = np.array(oss.oklch_to_rgb(0.56, 0.145, 160.0), dtype=np.float64)
    w_jade = np.exp(-np.square(dist / 0.10)) * 0.72
    rgb_f = rgb_f * (1.0 - w_jade[:, :, None]) + jade_rgb[None, None, :] * w_jade[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_dragon_dorsal_crest_fin(
    spine_count: int = 3,
    sweep_back: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a sweeping 0.0v golden-jade dragon dorsal spine crest fin (plane_axis='x': u=1 front -> u=0 back)."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        s = (1.0 - u) if sweep_back else u
        h_up = 1.0 - v

        # Continuous sweeping imperial dragon crest fin with scalloped jade membrane & swept-back golden spines
        n_sp = max(2, int(spine_count))
        spine_roots = [0.06 + 0.68 * (i / max(1.0, float(n_sp - 1))) for i in range(n_sp)]
        spine_tips = [
            (min(0.97, r + 0.26), 0.90 - 0.12 * (i / max(1.0, float(n_sp - 1))))
            for i, r in enumerate(spine_roots)
        ]

        # Build continuous flowing dorsal sail profile across full segment [0.02 .. 0.97]
        in_fin = np.zeros((ph, pw), dtype=bool)
        # Rising prow into first spine tip
        s_first, h_first = spine_tips[0]
        lead_seg = (s >= 0.02) & (s <= s_first)
        if np.any(lead_seg):
            t_l = np.clip((s[lead_seg] - 0.02) / max(1e-4, s_first - 0.02), 0.0, 1.0)
            h_lead = h_first * np.power(t_l, 0.72)
            in_fin[lead_seg] |= (h_up[lead_seg] <= h_lead) & (h_up[lead_seg] >= 0.01)

        # Concave scalloped webbing between consecutive swept-back golden spines
        for idx in range(n_sp - 1):
            s0, h0 = spine_tips[idx]
            s1, h1 = spine_tips[idx + 1]
            seg = (s >= s0) & (s <= s1)
            if not np.any(seg):
                continue
            t_s = np.clip((s[seg] - s0) / max(1e-4, s1 - s0), 0.0, 1.0)
            h_lin = h0 * (1.0 - t_s) + h1 * t_s
            h_max = h_lin * (1.0 - 0.28 * np.sin(t_s * math.pi))
            in_fin[seg] |= (h_up[seg] <= h_max) & (h_up[seg] >= 0.01)

        # Trailing taper behind final spine tip
        s_last, h_last = spine_tips[-1]
        if s_last < 0.98:
            trail_seg = (s >= s_last) & (s <= 0.98)
            if np.any(trail_seg):
                t_tr = np.clip((s[trail_seg] - s_last) / max(1e-4, 0.98 - s_last), 0.0, 1.0)
                h_tr = h_last * (1.0 - 0.55 * t_tr)
                in_fin[trail_seg] |= (h_up[trail_seg] <= h_tr) & (h_up[trail_seg] >= 0.01)

        # Distance to golden swept-back dorsal fin rays
        min_ray = np.full((ph, pw), 10.0, dtype=np.float64)
        for r0, (ts, th) in zip(spine_roots, spine_tips):
            ds_r = ts - r0
            dh_r = th
            l2 = max(1e-6, ds_r * ds_r + dh_r * dh_r)
            proj = np.clip(((s - r0) * ds_r + h_up * dh_r) / l2, 0.0, 1.0)
            d_r = np.hypot(s - (r0 + proj * ds_r), h_up - (proj * dh_r))
            min_ray = np.minimum(min_ray, d_r)

        in_fin |= (min_ray <= 0.042) & (h_up >= 0.01)
        ray_w = np.exp(-np.square(min_ray / 0.056))

        alpha = np.where(in_fin, 255, 0).astype(np.uint8)
        L_buf = np.zeros((ph, pw), dtype=np.float64)
        C_buf = np.zeros((ph, pw), dtype=np.float64)
        h_buf = np.zeros((ph, pw), dtype=np.float64)

        if np.any(in_fin):
            hi = np.clip(h_up[in_fin], 0.0, 1.0)
            rw = ray_w[in_fin]
            L_web = 0.48 + 0.26 * hi
            C_web = 0.140 + 0.022 * hi
            h_web = 162.0 - 22.0 * hi
            L_ray = 0.80 + 0.11 * hi
            C_ray = 0.132
            h_ray = 83.0

            L_buf[in_fin] = L_web * (1.0 - rw) + L_ray * rw
            C_buf[in_fin] = C_web * (1.0 - rw) + C_ray * rw
            dh = ((h_ray - h_web + 180.0) % 360.0) - 180.0
            h_buf[in_fin] = (h_web + dh * rw) % 360.0

        rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


# ---------------------------------------------------------------------------
# Lab 3 (v93_torsos_lab): 4 Master Torso Builders
# ---------------------------------------------------------------------------


def build_torso_01_slender_hourglass_shrine_robe() -> Dict[str, Any]:
    """Master Torso 1: 4-tier hourglass shrine robe with inflate obi, open haori jacket, and ribbons."""
    asm = oss.CleanSkinAssembler("torso_01_slender_hourglass_shrine_robe")
    snow_silk = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.92, 0.016, 78.0), "subsurface": 0.006}
    shrine_crimson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.49, 0.162, 25.0), "subsurface": 0.008}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))

    # Tier 1: Pelvis / hip hakama skirt (W=7.80, H=4.60, D=4.40; hip/waist = 7.80/6.30 = 1.238)
    asm.add_bone("pelvis", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_hakama_core",
        (-3.90, 0.00, -2.20),
        (3.90, 4.60, 2.20),
        material=shrine_crimson,
        role="torso",
        surface_group="shrine_lower",
    )
    asm.add_cube(
        "pelvis",
        "pelvis_hakama_shell",
        (-3.90, 0.32, -2.20),
        (3.90, 4.05, 2.20),
        material=shrine_crimson,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="shrine_lower",
        custom_face_painters={
            "north": _paint_shrine_skirt_hem,
            "south": _paint_shrine_skirt_hem,
            "east": _paint_shrine_skirt_hem,
            "west": _paint_shrine_skirt_hem,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    # Tier 2: Slender cinched hourglass waist (W=6.30, H=3.60, D=3.60; exact 0.00v flush at y=4.60)
    asm.add_bone("waist", "pelvis", origin=(0.0, 4.60, 0.0))
    asm.add_cube(
        "waist",
        "waist_kosode_core",
        (-3.15, 4.60, -1.80),
        (3.15, 8.20, 1.80),
        material=snow_silk,
        role="torso",
        surface_group="shrine_silk",
    )
    # Concentric inflate=+0.25 crimson-and-gold obi waist sash strictly inside waist [4.65..8.15]
    asm.add_cube(
        "waist",
        "obi_waist_sash",
        (-3.15, 4.95, -1.80),
        (3.15, 7.85, 1.80),
        material=shrine_crimson,
        inflate=0.25,
        role="armor",
        td_override=3.0,
        surface_group="obi",
        custom_face_painters={
            "north": _paint_obi_brocade_band,
            "south": _paint_obi_brocade_band,
            "east": _paint_obi_brocade_band,
            "west": _paint_obi_brocade_band,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # Flush rear obi musubi bow knot behind inflated obi (z = 1.80 + 0.25 = 2.05)
    asm.add_cube(
        "waist",
        "obi_knot_center",
        (-1.35, 5.45, 2.05),
        (1.35, 7.35, 3.20),
        material=shrine_crimson,
        role="armor",
        td_override=2.5,
        surface_group="obi",
        custom_face_painters={"south": _paint_obi_brocade_band},
    )
    asm.add_cube(
        "waist",
        "obi_bow_loop_r",
        (-2.95, 5.60, 2.10),
        (-1.35, 7.20, 3.00),
        material=shrine_crimson,
        role="armor",
        surface_group="obi",
    )
    asm.add_cube(
        "waist",
        "obi_bow_loop_l",
        (1.35, 5.60, 2.10),
        (2.95, 7.20, 3.00),
        material=shrine_crimson,
        role="armor",
        surface_group="obi",
    )

    # Flowing 0.0v golden-hemmed ribbon tails sweeping wide behind obi bow & flanking the hips
    asm.add_bone("ribbon_back_r", "waist", origin=(-1.30, 5.45, 3.20))
    asm.add_cube(
        "ribbon_back_r",
        "obi_ribbon_back_r",
        (-4.75, -0.35, 3.26),
        (-0.35, 5.45, 3.26),
        material=shrine_crimson,
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.5,
        surface_group="obi",
        custom_face_painters={"*": _paint_shrine_ribbon_tail("right", is_side_tassel=False)},
    )
    asm.add_bone("ribbon_back_l", "waist", origin=(1.30, 5.45, 3.20))
    asm.add_cube(
        "ribbon_back_l",
        "obi_ribbon_back_l",
        (0.35, -0.35, 3.26),
        (4.75, 5.45, 3.26),
        material=shrine_crimson,
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.5,
        surface_group="obi",
        custom_face_painters={"*": _paint_shrine_ribbon_tail("left", is_side_tassel=False)},
    )
    asm.add_bone("ribbon_side_r", "waist", origin=(-4.24, 5.50, 0.0))
    asm.add_cube(
        "ribbon_side_r",
        "obi_ribbon_side_r",
        (-4.24, 0.15, -1.45),
        (-4.24, 5.50, 1.45),
        material=shrine_crimson,
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="obi",
        custom_face_painters={"*": _paint_shrine_ribbon_tail("right", is_side_tassel=True)},
    )
    asm.add_bone("ribbon_side_l", "waist", origin=(4.24, 5.50, 0.0))
    asm.add_cube(
        "ribbon_side_l",
        "obi_ribbon_side_l",
        (4.24, 0.15, -1.45),
        (4.24, 5.50, 1.45),
        material=shrine_crimson,
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="obi",
        custom_face_painters={"*": _paint_shrine_ribbon_tail("left", is_side_tassel=True)},
    )

    # Tier 3: Sculpted chest/bust (W=7.60, H=5.60, D=4.30; chest/waist = 7.60/6.30 = 1.206; flush at y=8.20)
    asm.add_bone("chest", "waist", origin=(0.0, 8.20, 0.0))
    asm.add_cube(
        "chest",
        "chest_kosode_core",
        (-3.80, 8.20, -2.15),
        (3.80, 13.80, 2.15),
        material=snow_silk,
        role="torso",
        td_override=3.0,
        surface_group="shrine_silk",
        custom_face_painters={"north": _paint_shrine_chest_inner_front},
    )
    # Concentric inflate=+0.40 snow-white silk shrine haori jacket cleanly open in center front
    asm.add_cube(
        "chest",
        "haori_jacket_shell",
        (-3.80, 8.66, -2.15),
        (3.80, 13.34, 2.15),
        material=snow_silk,
        inflate=0.40,
        role="armor",
        td_override=3.0,
        surface_group="shrine_haori",
        custom_face_painters={
            "north": _paint_shrine_haori_open_front,
            "south": _paint_shrine_haori_back_trim,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    # Tier 4: Slender porcelain collarbone and neck (0.00v exact flush at y=13.80 and y=14.55)
    asm.add_bone("neck", "chest", origin=(0.0, 13.80, 0.0))
    asm.add_cube(
        "neck",
        "collarbone_plinth",
        (-2.35, 13.80, -1.55),
        (2.35, 14.55, 1.55),
        material="porcelain_skin",
        role="torso",
        surface_group="skin",
    )
    asm.add_cube(
        "neck",
        "neck_column",
        (-1.45, 14.55, -1.35),
        (1.45, 16.80, 1.35),
        material="porcelain_skin",
        role="torso",
        surface_group="skin",
    )

    asm.add_ao_crease(center=(0.0, 4.65, 0.0), radius=(4.0, 0.75, 2.6), strength=0.042, surface_group="shrine_lower")
    asm.add_ao_crease(center=(0.0, 8.20, 0.0), radius=(3.6, 0.70, 2.2), strength=0.036, surface_group="shrine_silk")
    asm.add_ao_crease(center=(0.0, 14.55, -1.1), radius=(1.9, 0.60, 1.5), strength=0.032, surface_group="skin")

    # Graceful breathing chest rise (zero waist-seam split), serene torso sway, and ribbon follow-through
    asm.add_animation(
        "breathe",
        2.4,
        "loop",
        {
            "waist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [-1.5, 6.0, 2.4]),
                    (1.20, [0.8, 0.0, 0.0]),
                    (1.80, [-1.5, -6.0, -2.4]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "chest": {
                "scale": [
                    (0.00, [1.0, 1.0, 1.0]),
                    (0.60, [1.02, 1.03, 1.04]),
                    (1.20, [1.0, 1.0, 1.0]),
                    (1.80, [1.02, 1.03, 1.04]),
                    (2.40, [1.0, 1.0, 1.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [-3.0, 5.0, 1.8]),
                    (1.20, [1.0, -1.0, 0.0]),
                    (1.80, [-3.2, -5.0, -1.8]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
            },
            "neck": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [2.2, -4.0, -2.0]),
                    (1.20, [-0.5, 0.5, 0.0]),
                    (1.80, [2.2, 4.0, 2.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "ribbon_back_r": {
                "rotation": [
                    (0.00, [4.0, 0.0, -2.5]),
                    (0.75, [11.5, -5.0, -8.5]),
                    (1.35, [3.0, 3.0, 1.5]),
                    (1.95, [10.0, 5.0, 4.5]),
                    (2.40, [4.0, 0.0, -2.5]),
                ]
            },
            "ribbon_back_l": {
                "rotation": [
                    (0.00, [4.0, 0.0, 2.5]),
                    (0.75, [10.0, -5.0, -4.5]),
                    (1.35, [3.0, 3.0, -1.5]),
                    (1.95, [11.5, 5.0, 8.5]),
                    (2.40, [4.0, 0.0, 2.5]),
                ]
            },
            "ribbon_side_r": {
                "rotation": [
                    (0.00, [0.0, 0.0, 3.0]),
                    (0.70, [4.0, 0.0, 10.5]),
                    (1.30, [-2.0, 0.0, 2.5]),
                    (1.90, [-4.0, 0.0, 9.0]),
                    (2.40, [0.0, 0.0, 3.0]),
                ]
            },
            "ribbon_side_l": {
                "rotation": [
                    (0.00, [0.0, 0.0, -3.0]),
                    (0.70, [-4.0, 0.0, -9.0]),
                    (1.30, [2.0, 0.0, -2.5]),
                    (1.90, [4.0, 0.0, -10.5]),
                    (2.40, [0.0, 0.0, -3.0]),
                ]
            },
        },
    )
    return asm.build()


def build_torso_02_heroic_v_taper_cuirass() -> Dict[str, Any]:
    """Master Torso 2: Noble V-tapered paladin torso (chest/waist = 1.22) with inflate cuirass & tassets."""
    asm = oss.CleanSkinAssembler("torso_02_heroic_v_taper_cuirass")
    ivory_plate = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.89, 0.022, 84.0), "subsurface": 0.0}
    royal_gambeson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.39, 0.125, 266.0), "subsurface": 0.005}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))

    # Tier 1: Pelvis & war belt + 4 clean flush-hinged armored hip tassets (W=8.10, H=4.00, D=4.60)
    asm.add_bone("pelvis", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_gambeson_core",
        (-4.05, 0.00, -2.30),
        (4.05, 4.00, 2.30),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "pelvis",
        "war_belt_shell",
        (-4.05, 2.95, -2.30),
        (4.05, 3.68, 2.30),
        material="leather_dark",
        inflate=0.25,
        role="armor",
        td_override=3.0,
        surface_group="belt",
        custom_face_painters={
            "north": _paint_war_belt_front,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    # Flush-hinged slim armored hip tassets below war belt (y = 2.70) and strictly outside pelvis
    asm.add_bone("tasset_r", "pelvis", origin=(-4.30, 2.70, 0.0))
    asm.add_cube(
        "tasset_r",
        "tasset_plate_r",
        (-4.88, -0.05, -1.95),
        (-4.30, 2.70, 1.95),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"west": _paint_tasset_plate(is_tabard=False)},
    )
    asm.add_bone("tasset_l", "pelvis", origin=(4.30, 2.70, 0.0))
    asm.add_cube(
        "tasset_l",
        "tasset_plate_l",
        (4.30, -0.05, -1.95),
        (4.88, 2.70, 1.95),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"east": _paint_tasset_plate(is_tabard=False)},
    )
    asm.add_bone("tasset_front", "pelvis", origin=(0.0, 2.70, -2.55))
    asm.add_cube(
        "tasset_front",
        "fauld_tabard_front",
        (-2.15, -0.35, -3.08),
        (2.15, 2.70, -2.55),
        material=royal_gambeson,
        role="armor",
        td_override=3.0,
        surface_group="gambeson",
        custom_face_painters={"north": _paint_tasset_plate(is_tabard=True)},
    )
    asm.add_bone("tasset_back", "pelvis", origin=(0.0, 2.70, 2.55))
    asm.add_cube(
        "tasset_back",
        "fauld_plate_back",
        (-2.30, 0.05, 2.55),
        (2.30, 2.70, 3.08),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"south": _paint_tasset_plate(is_tabard=False)},
    )

    # Tier 2: Tapered athletic waist (W=7.60, H=3.40, D=4.40; 0.00v flush at y=4.00)
    asm.add_bone("waist", "pelvis", origin=(0.0, 4.00, 0.0))
    asm.add_cube(
        "waist",
        "waist_gambeson_core",
        (-3.80, 4.00, -2.20),
        (3.80, 7.40, 2.20),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "waist",
        "waist_plackart_shell",
        (-3.80, 4.30, -2.20),
        (3.80, 7.10, 2.20),
        material=ivory_plate,
        inflate=0.24,
        role="armor",
        td_override=3.0,
        surface_group="cuirass",
        custom_face_painters={
            "north": _paint_plackart_waist_guard(is_front=True),
            "south": _paint_plackart_waist_guard(is_front=False),
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    # Tier 3: Broad heroic V-taper chest (W=9.28, H=6.20, D=5.20; chest/waist = 9.28/7.60 = 1.221)
    asm.add_bone("chest", "waist", origin=(0.0, 7.40, 0.0))
    asm.add_cube(
        "chest",
        "chest_gambeson_core",
        (-4.64, 7.40, -2.60),
        (4.64, 13.60, 2.60),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    # Concentric inflate=+0.30 sculpted ivory-and-gold breastplate cuirass with glowing sapphire crest
    asm.add_cube(
        "chest",
        "chest_cuirass_shell",
        (-4.64, 7.75, -2.60),
        (4.64, 13.25, 2.60),
        material=ivory_plate,
        inflate=0.30,
        role="armor",
        td_override=3.5,
        surface_group="cuirass",
        custom_face_painters={
            "north": _paint_cuirass_front_crest,
            "south": _paint_cuirass_back_plate,
            "east": _paint_cuirass_side_armhole,
            "west": _paint_cuirass_side_armhole,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    asm.add_cube(
        "chest",
        "shoulder_epaulet_r",
        (-5.18, 13.60, -2.30),
        (-2.35, 14.35, 2.30),
        material="brushed_metal_gold",
        role="armor",
        surface_group="gold_trim",
    )
    asm.add_cube(
        "chest",
        "shoulder_epaulet_l",
        (2.35, 13.60, -2.30),
        (5.18, 14.35, 2.30),
        material="brushed_metal_gold",
        role="armor",
        surface_group="gold_trim",
    )

    # Tier 4: Neck and concentric gold gorget collar (0.00v flush at y=13.60)
    asm.add_bone("neck", "chest", origin=(0.0, 13.60, 0.0))
    asm.add_cube(
        "neck",
        "neck_core",
        (-2.05, 13.60, -1.85),
        (2.05, 16.50, 1.85),
        material="warm_skin",
        role="torso",
        surface_group="skin",
    )
    asm.add_cube(
        "neck",
        "gorget_collar_shell",
        (-2.05, 13.90, -1.85),
        (2.05, 14.95, 1.85),
        material="brushed_metal_gold",
        inflate=0.22,
        role="armor",
        surface_group="gold_trim",
        custom_face_painters={
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    asm.add_ao_crease(center=(0.0, 4.00, 0.0), radius=(4.2, 0.70, 2.6), strength=0.045, surface_group="gambeson")
    asm.add_ao_crease(center=(0.0, 7.45, 0.0), radius=(4.6, 0.75, 2.8), strength=0.045, surface_group="cuirass")
    asm.add_ao_crease(center=(0.0, 15.20, -1.2), radius=(2.4, 0.70, 2.0), strength=0.040, surface_group="skin")

    # Heroic breath chest swell (zero seam split) + armored torso battle twist & hip tasset sway
    asm.add_animation(
        "battle_twist",
        2.4,
        "loop",
        {
            "waist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [2.5, -12.0, -2.0]),
                    (1.15, [-2.0, 4.0, 1.0]),
                    (1.75, [2.8, 13.0, 2.2]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "chest": {
                "scale": [
                    (0.00, [1.0, 1.0, 1.0]),
                    (0.60, [1.02, 1.03, 1.04]),
                    (1.20, [1.0, 1.0, 1.0]),
                    (1.80, [1.02, 1.03, 1.04]),
                    (2.40, [1.0, 1.0, 1.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [-2.5, -16.0, -2.5]),
                    (1.15, [-3.8, 6.0, 1.0]),
                    (1.75, [-2.5, 17.5, 2.5]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
            },
            "neck": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [2.0, 14.0, 2.0]),
                    (1.15, [2.2, -5.0, -1.0]),
                    (1.75, [2.0, -15.0, -2.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "tasset_r": {
                "rotation": [
                    (0.00, [0.0, 0.0, 2.0]),
                    (0.60, [0.0, 0.0, 9.5]),
                    (1.20, [0.0, 0.0, 3.0]),
                    (1.80, [0.0, 0.0, 11.0]),
                    (2.40, [0.0, 0.0, 2.0]),
                ]
            },
            "tasset_l": {
                "rotation": [
                    (0.00, [0.0, 0.0, -2.0]),
                    (0.60, [0.0, 0.0, -11.0]),
                    (1.20, [0.0, 0.0, -3.0]),
                    (1.80, [0.0, 0.0, -9.5]),
                    (2.40, [0.0, 0.0, -2.0]),
                ]
            },
            "tasset_front": {
                "rotation": [
                    (0.00, [-2.0, 0.0, 0.0]),
                    (0.60, [-9.0, 0.0, 0.0]),
                    (1.20, [-3.5, 0.0, 0.0]),
                    (1.80, [-10.0, 0.0, 0.0]),
                    (2.40, [-2.0, 0.0, 0.0]),
                ]
            },
            "tasset_back": {
                "rotation": [
                    (0.00, [2.0, 0.0, 0.0]),
                    (0.60, [7.5, 0.0, 0.0]),
                    (1.20, [3.0, 0.0, 0.0]),
                    (1.80, [8.5, 0.0, 0.0]),
                    (2.40, [2.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


def build_torso_03_lithe_fox_quadruped_body() -> Dict[str, Any]:
    """Master Torso 3: Lithe quadruped kitsune body (ribcage/loin = 1.28) with snow-white fur & chest ruff."""
    asm = oss.CleanSkinAssembler("torso_03_lithe_fox_quadruped_body")
    shrine_crimson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.50, 0.168, 25.0), "subsurface": 0.008}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))

    # Central tucked waist / loin anchor (W=6.00, H=6.00, L=5.20)
    asm.add_bone("waist", "root", origin=(0.0, 8.45, 1.00))
    asm.add_cube(
        "waist",
        "fox_waist_loin",
        (-3.00, 5.45, -1.60),
        (3.00, 11.45, 3.60),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    # Concentric inflate=+0.24 crimson-and-gold shrine waist cord sash strictly inside waist Z/Y
    asm.add_cube(
        "waist",
        "fox_shrine_waist_sash",
        (-3.00, 5.75, -1.25),
        (3.00, 11.15, 3.25),
        material=shrine_crimson,
        inflate=0.24,
        role="armor",
        td_override=3.0,
        surface_group="shrine_cord",
        custom_face_painters={
            "east": _paint_fox_shrine_waist_cord,
            "west": _paint_fox_shrine_waist_cord,
            "up": _paint_fox_shrine_cord_top,
            "down": _paint_fox_shrine_cord_top,
            "north": _paint_transparent_face,
            "south": _paint_transparent_face,
        },
    )

    # Segment 1 (Front): Deep fox chest / ribcage (W=7.70, H=7.68, L=6.40; ribcage/loin = 7.68/6.00 = 1.280)
    # Exact 0.00v flush Z-abutment at z = -1.60
    asm.add_bone("chest", "waist", origin=(0.0, 8.45, -1.60))
    asm.add_cube(
        "chest",
        "fox_chest_ribcage",
        (-3.85, 4.00, -8.00),
        (3.85, 11.68, -1.60),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    # Lush 0.0v alpha-carved snow-white chest mane ruff + backward-swept shoulder fur plumes
    asm.add_cube(
        "chest",
        "fox_chest_ruff_front",
        (-4.55, 2.15, -8.08),
        (4.55, 10.85, -8.08),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.5,
        surface_group="fox_body",
        custom_face_painters={"*": _paint_fox_chest_ruff_front},
    )
    asm.add_cube(
        "chest",
        "fox_shoulder_ruff_r",
        (-3.92, 3.10, -8.15),
        (-3.92, 10.90, -3.00),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="fox_body",
        custom_face_painters={"*": _paint_fox_shoulder_ruff},
    )
    asm.add_cube(
        "chest",
        "fox_shoulder_ruff_l",
        (3.92, 3.10, -8.15),
        (3.92, 10.90, -3.00),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="fox_body",
        custom_face_painters={"*": _paint_fox_shoulder_ruff},
    )

    # Proud upright ascending kitsune neck flush atop front chest (0.00v flush at y = 11.68)
    asm.add_bone("neck", "chest", origin=(0.0, 11.68, -6.20))
    asm.add_cube(
        "neck",
        "fox_neck_base",
        (-2.35, 11.68, -8.25),
        (2.35, 15.35, -4.35),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    # Concentric inflate=+0.26 braided crimson shrine collar cord wrapping upright neck
    asm.add_cube(
        "neck",
        "shrine_collar_cord",
        (-2.35, 12.10, -8.25),
        (2.35, 13.40, -4.35),
        material=shrine_crimson,
        inflate=0.26,
        role="armor",
        td_override=3.0,
        surface_group="shrine_cord",
        custom_face_painters={
            "north": _paint_fox_collar_braid,
            "south": _paint_fox_collar_braid,
            "east": _paint_fox_collar_braid,
            "west": _paint_fox_collar_braid,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # Flush golden suzu shrine bell suspended at front of crimson collar (z = -8.25 - 0.26 = -8.51)
    asm.add_cube(
        "neck",
        "shrine_collar_bell",
        (-0.80, 11.75, -9.65),
        (0.80, 13.15, -8.51),
        material="brushed_metal_gold",
        role="armor",
        surface_group="gold_accents",
    )

    # Segment 3 (Rear): Rounded kitsune haunch & lifted flush tail root (W=7.10, H=6.90, L=5.80; flush at z=3.60)
    asm.add_bone("haunch", "waist", origin=(0.0, 8.45, 3.60))
    asm.add_cube(
        "haunch",
        "fox_haunch_pelvis",
        (-3.55, 4.65, 3.60),
        (3.55, 11.55, 9.40),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_bone("tail_base", "haunch", origin=(0.0, 10.60, 9.40))
    asm.add_cube(
        "tail_base",
        "fox_tail_stub",
        (-1.80, 9.25, 9.40),
        (1.80, 12.35, 12.30),
        material="soft_fur_snow",
        role="tail",
        surface_group="fox_body",
    )

    asm.add_ao_crease(center=(0.0, 5.30, 1.00), radius=(3.2, 0.90, 2.8), strength=0.032, surface_group="fox_body")
    asm.add_ao_crease(center=(0.0, 11.80, -6.20), radius=(2.6, 0.70, 2.4), strength=0.030, surface_group="fox_body")

    # Feline/fox spine arch, breathing ribcage, playful front crouch, and happy tail-base wag
    asm.add_animation(
        "arch_crouch",
        2.4,
        "loop",
        {
            "waist": {
                "position": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [0.0, -0.50, 0.0]),
                    (1.30, [0.0, 0.42, 0.0]),
                    (1.90, [0.0, -0.18, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [8.0, 4.0, 0.0]),
                    (1.30, [-7.0, -4.0, 0.0]),
                    (1.90, [3.0, 2.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
            },
            "chest": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [10.0, 5.0, 0.0]),
                    (1.30, [-8.5, -4.5, 0.0]),
                    (1.90, [3.5, 2.5, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "neck": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [-14.0, -6.0, 0.0]),
                    (1.30, [8.5, 6.0, 0.0]),
                    (1.90, [-5.5, -3.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "haunch": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [-10.5, -5.0, 0.0]),
                    (1.30, [8.0, 4.5, 0.0]),
                    (1.90, [-3.0, -2.5, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "tail_base": {
                "rotation": [
                    (0.00, [8.0, 0.0, 0.0]),
                    (0.65, [18.0, 14.0, 0.0]),
                    (1.30, [4.0, -14.0, 0.0]),
                    (1.90, [14.0, 10.0, 0.0]),
                    (2.40, [8.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


def build_torso_04_arched_dragon_thorax() -> Dict[str, Any]:
    """Master Torso 4: 4-segment imperial dragon thorax -> waist -> tail-base with ventral plates & dorsal fins."""
    asm = oss.CleanSkinAssembler("torso_04_arched_dragon_thorax")
    ivory_gold_belly = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.84, 0.088, 84.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))

    # Segment 1: Deep proud imperial dragon thorax (W=10.0, H=8.4, L=6.8)
    asm.add_bone("thorax", "root", origin=(0.0, 10.20, -5.40))
    asm.add_cube(
        "thorax",
        "dragon_thorax_core",
        (-5.00, 6.20, -9.00),
        (5.00, 14.60, -2.20),
        material="dragon_scales_crimson",
        role="torso",
        surface_group="dragon_body",
    )
    # Flush ivory-gold ventral belly plates on bottom (y=5.20..6.20) & full sternal chest keel (z=-9.95..-9.00)
    asm.add_cube(
        "thorax",
        "dragon_thorax_belly",
        (-3.60, 5.20, -8.80),
        (3.60, 6.20, -2.20),
        material=ivory_gold_belly,
        role="armor",
        td_override=2.5,
        surface_group="dragon_belly",
        custom_face_painters={"down": _paint_dragon_ventral_scutes(4.0)},
    )
    asm.add_cube(
        "thorax",
        "dragon_sternal_keel",
        (-3.40, 6.20, -9.95),
        (3.40, 14.60, -9.00),
        material=ivory_gold_belly,
        role="armor",
        td_override=3.0,
        surface_group="dragon_belly",
        custom_face_painters={"north": _paint_dragon_ventral_scutes(4.5)},
    )
    # Concentric inflate=+0.22 imperial golden-jade flank harness wrapping thorax X/Y cleanly (zero jam)
    asm.add_cube(
        "thorax",
        "dragon_pectoral_harness",
        (-5.00, 6.20, -8.35),
        (5.00, 14.60, -5.45),
        material="brushed_metal_gold",
        inflate=0.22,
        role="armor",
        td_override=3.0,
        surface_group="dragon_gold",
        custom_face_painters={
            "east": _paint_dragon_pectoral_harness_side,
            "west": _paint_dragon_pectoral_harness_side,
            "north": _paint_transparent_face,
            "south": _paint_transparent_face,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    # Proud upright ascending dragon neck flush atop front thorax (0.00v flush at y=14.60)
    asm.add_bone("neck", "thorax", origin=(0.0, 14.60, -6.70))
    asm.add_cube(
        "neck",
        "dragon_neck_base",
        (-2.90, 14.60, -9.00),
        (2.90, 19.20, -4.40),
        material="dragon_scales_crimson",
        role="torso",
        surface_group="dragon_body",
    )
    # Concentric inflate=+0.28 imperial gold-and-jade dragon neck collar with visible glowing jade medallion
    asm.add_cube(
        "neck",
        "dragon_neck_collar",
        (-2.90, 14.96, -9.00),
        (2.90, 16.82, -4.40),
        material="brushed_metal_gold",
        inflate=0.28,
        role="armor",
        td_override=3.5,
        surface_group="dragon_gold",
        custom_face_painters={
            "north": _paint_dragon_neck_collar_front,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # Flush upper anterior ivory-gold throat plates strictly above inflated neck collar (y >= 17.15)
    asm.add_cube(
        "neck",
        "dragon_neck_belly",
        (-2.15, 17.15, -9.75),
        (2.15, 19.10, -9.00),
        material=ivory_gold_belly,
        role="armor",
        td_override=2.5,
        surface_group="dragon_belly",
        custom_face_painters={"north": _paint_dragon_ventral_scutes(2.0)},
    )
    # Sweeping 0.0v dorsal crest fin trailing off the back of rising neck cleanly ahead of mid crest
    asm.add_cube(
        "neck",
        "dorsal_crest_neck",
        (0.0, 14.60, -4.10),
        (0.0, 19.80, -2.25),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="dragon_crest",
        custom_face_painters={"*": _paint_dragon_dorsal_crest_fin(spine_count=2)},
    )

    # Segment 2: Tapered mid-ribcage (W=8.4, H=7.0, L=5.6; exact 0.00v flush at z=-2.20)
    asm.add_bone("mid_torso", "thorax", origin=(0.0, 10.20, -2.20))
    asm.add_cube(
        "mid_torso",
        "dragon_mid_core",
        (-4.20, 6.80, -2.20),
        (4.20, 13.80, 3.40),
        material="dragon_scales_crimson",
        role="torso",
        surface_group="dragon_body",
    )
    asm.add_cube(
        "mid_torso",
        "dragon_mid_belly",
        (-2.95, 5.90, -2.20),
        (2.95, 6.80, 3.40),
        material=ivory_gold_belly,
        role="armor",
        td_override=2.5,
        surface_group="dragon_belly",
        custom_face_painters={"down": _paint_dragon_ventral_scutes(3.5)},
    )
    asm.add_cube(
        "mid_torso",
        "dorsal_crest_mid",
        (0.0, 13.80, -2.20),
        (0.0, 18.20, 3.40),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="dragon_crest",
        custom_face_painters={"*": _paint_dragon_dorsal_crest_fin(spine_count=3)},
    )

    # Segment 3: Narrow athletic dragon waist (W=6.5, H=5.4, L=4.8; exact 0.00v flush at z=3.40)
    asm.add_bone("waist", "mid_torso", origin=(0.0, 10.10, 3.40))
    asm.add_cube(
        "waist",
        "dragon_waist_core",
        (-3.25, 7.40, 3.40),
        (3.25, 12.80, 8.20),
        material="dragon_scales_crimson",
        role="torso",
        surface_group="dragon_body",
    )
    asm.add_cube(
        "waist",
        "dragon_waist_belly",
        (-2.25, 6.65, 3.40),
        (2.25, 7.40, 8.20),
        material=ivory_gold_belly,
        role="armor",
        td_override=2.5,
        surface_group="dragon_belly",
        custom_face_painters={"down": _paint_dragon_ventral_scutes(3.0)},
    )
    asm.add_cube(
        "waist",
        "dorsal_crest_waist",
        (0.0, 12.80, 3.40),
        (0.0, 16.60, 8.20),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="dragon_crest",
        custom_face_painters={"*": _paint_dragon_dorsal_crest_fin(spine_count=3)},
    )

    # Segment 4: Tapered dragon tail-base (W=5.2, H=4.2, L=4.8; exact 0.00v flush at z=8.20)
    asm.add_bone("tail_base", "waist", origin=(0.0, 9.70, 8.20))
    asm.add_cube(
        "tail_base",
        "dragon_tailbase_core",
        (-2.60, 7.60, 8.20),
        (2.60, 11.80, 13.00),
        material="dragon_scales_crimson",
        role="tail",
        surface_group="dragon_body",
    )
    asm.add_cube(
        "tail_base",
        "dragon_tailbase_belly",
        (-1.80, 6.95, 8.20),
        (1.80, 7.60, 13.00),
        material=ivory_gold_belly,
        role="armor",
        td_override=2.5,
        surface_group="dragon_belly",
        custom_face_painters={"down": _paint_dragon_ventral_scutes(3.0)},
    )
    asm.add_cube(
        "tail_base",
        "dorsal_crest_tail",
        (0.0, 11.80, 8.20),
        (0.0, 15.00, 12.90),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=3.5,
        surface_group="dragon_crest",
        custom_face_painters={"*": _paint_dragon_dorsal_crest_fin(spine_count=3)},
    )

    asm.add_ao_crease(center=(0.0, 6.50, -5.5), radius=(4.5, 1.0, 3.2), strength=0.042, surface_group="dragon_body")
    asm.add_ao_crease(center=(0.0, 14.70, -6.7), radius=(3.2, 0.8, 2.8), strength=0.036, surface_group="dragon_body")

    # Proud inhaling chest swell and serpentine torso coil
    asm.add_animation(
        "coil_breath",
        2.4,
        "loop",
        {
            "thorax": {
                "position": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [0.0, 0.42, 0.0]),
                    (1.20, [0.0, 0.08, 0.0]),
                    (1.80, [0.0, 0.45, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [-5.0, 6.0, 0.0]),
                    (1.20, [2.0, -3.0, 0.0]),
                    (1.80, [-5.5, -6.5, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
            },
            "neck": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [-10.0, 8.0, 0.0]),
                    (1.20, [4.0, -4.0, 0.0]),
                    (1.80, [-11.5, -8.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "mid_torso": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [4.5, -10.5, 0.0]),
                    (1.20, [-2.5, 5.5, 0.0]),
                    (1.80, [5.0, 11.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "waist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [4.0, -14.0, 0.0]),
                    (1.25, [-3.0, 9.0, 0.0]),
                    (1.85, [4.0, 14.5, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "tail_base": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.75, [3.5, -16.0, 0.0]),
                    (1.35, [-3.5, 12.0, 0.0]),
                    (1.95, [3.5, 16.5, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Lab 3 Registry, Hard Gates, and Unified Export / Macro-Render Runner
# ---------------------------------------------------------------------------


LAB_3_TORSOS: Tuple[oas.AnatomyAssetSpec, ...] = (
    oas.AnatomyAssetSpec(
        name="torso_01_slender_hourglass_shrine_robe",
        lab_id=LAB_3_ID,
        builder=build_torso_01_slender_hourglass_shrine_robe,
        focus_bones=("pelvis", "waist", "chest", "neck"),
        anim_clip="breathe",
        backdrop="auto",
        description="4-tier flush hourglass shrine robe with inflate obi sash, open snow-white haori, and ribbon tails.",
    ),
    oas.AnatomyAssetSpec(
        name="torso_02_heroic_v_taper_cuirass",
        lab_id=LAB_3_ID,
        builder=build_torso_02_heroic_v_taper_cuirass,
        focus_bones=("pelvis", "waist", "chest", "neck"),
        anim_clip="battle_twist",
        backdrop="auto",
        description="Heroic V-tapered paladin torso (chest/waist=1.22) with inflate ivory-gold cuirass, sapphire crest, and tassets.",
    ),
    oas.AnatomyAssetSpec(
        name="torso_03_lithe_fox_quadruped_body",
        lab_id=LAB_3_ID,
        builder=build_torso_03_lithe_fox_quadruped_body,
        focus_bones=("waist", "chest", "haunch", "neck"),
        anim_clip="arch_crouch",
        backdrop="auto",
        description="Graceful quadruped kitsune body (ribcage/loin=1.28) with continuous snow-white fur, 0.0v chest ruff, and shrine cord.",
    ),
    oas.AnatomyAssetSpec(
        name="torso_04_arched_dragon_thorax",
        lab_id=LAB_3_ID,
        builder=build_torso_04_arched_dragon_thorax,
        focus_bones=("thorax", "mid_torso", "waist", "tail_base", "neck"),
        anim_clip="coil_breath",
        backdrop="auto",
        description="4-segment flush imperial dragon thorax to tail-base with ivory-gold belly plates and golden-jade dorsal crest fins.",
    ),
)


def evaluate_torso_hard_gates(
    clean_audit: Mapping[str, Any],
    obb_audit: Mapping[str, Any],
) -> Dict[str, bool]:
    """Check Wave v9.3 Lab 3 strict quantitative gates for torso topology and smooth outer skin."""
    return {
        "zero_cube_jams": int(clean_audit.get("exterior_cube_jam_pairs", 999)) == 0,
        "zero_jam_per_cube": float(clean_audit.get("jam_per_cube", 999.0)) == 0.0,
        "rotated_solid_le_20pct": float(clean_audit.get("rotated_solid_cube_pct", 999.0)) <= 20.0,
        "skin_adj_dl_le_0025": float(clean_audit.get("skin_adj_dl", 999.0)) <= 0.025,
        "skin_border_dl_le_0015": abs(float(clean_audit.get("skin_border_dl", 999.0))) <= 0.015,
        "skin_hf_noise_le_15": float(clean_audit.get("skin_hf_noise_e4", 999.0)) <= 15.0,
        "clean_skin_score_ge_92": float(clean_audit.get("clean_skin_score", 0.0)) >= 92.0,
        "zero_coplanar_zfights": int(obb_audit.get("coplanar_zfight_pairs", 999)) == 0,
    }


def build_and_render_torso_asset(
    spec: oas.AnatomyAssetSpec,
    out_dir: Union[str, Path],
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Build, audit, export, and render macro torso contact sheet and GIFs for one torso asset."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    bb = spec.builder()
    clean_audit = oss.audit_clean_topology_and_skin(bb)
    obb_audit = oc.audit_obb_geometry(bb)
    hard_gates = evaluate_torso_hard_gates(clean_audit, obb_audit)

    exported = oas.export_bbmodel_and_textures(bb, dest, spec.name)
    bb_path = Path(str(exported["bbmodel"]))

    contact_png = dest / f"{spec.name}_contact.png"
    contact_meta = oss.render_macro_part_sheet(
        bb_path,
        contact_png,
        focus_bones=spec.focus_bones,
        anim_clip=spec.anim_clip,
        size=int(render_size),
        backdrop=spec.backdrop,
        fill_ratio=0.78,
    )

    turntable_gif: Optional[str] = None
    action_gif: Optional[str] = None
    if render_gifs:
        tt_path = dest / f"{spec.name}_turntable.gif"
        obr.render_turntable_gif(
            bb_path,
            tt_path,
            clip=spec.anim_clip,
            frames=int(gif_frames),
            fps=16,
            size=int(render_size),
            pitch_deg=12.0,
            start_yaw_deg=28.0,
            backdrop=spec.backdrop,
        )
        turntable_gif = str(tt_path)

        act_path = dest / f"{spec.name}_action.gif"
        obr.render_action_gif(
            bb_path,
            act_path,
            clip=spec.anim_clip,
            frames=int(gif_frames),
            fps=18,
            size=int(render_size),
            yaw_deg=26.0,
            pitch_deg=10.0,
            yaw_pan_deg=14.0,
            backdrop=spec.backdrop,
        )
        action_gif = str(act_path)

    return {
        "name": spec.name,
        "lab_id": spec.lab_id,
        "description": spec.description,
        "anim_clip": spec.anim_clip,
        "files": {
            **exported,
            "contact_png": str(contact_png),
            "turntable_gif": turntable_gif,
            "action_gif": action_gif,
        },
        "contact_meta": contact_meta,
        "clean_skin_audit": clean_audit,
        "obb_audit": {
            "cube_count": obb_audit.get("cube_count"),
            "coplanar_zfight_pairs": obb_audit.get("coplanar_zfight_pairs"),
            "interpenetrating_pairs": obb_audit.get("interpenetrating_pairs"),
            "disconnected_components": (obb_audit.get("csg_welding_audit") or {}).get("disconnected_components"),
            "alpha_cutout_plane_count": obb_audit.get("alpha_cutout_plane_count"),
        },
        "hard_gates": hard_gates,
        "all_hard_gates_passed": all(hard_gates.values()),
    }


def run_torsos_lab(
    out_dir: Optional[Union[str, Path]] = None,
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Execute Lab 3 (v93_torsos_lab) across all 4 master torsos and emit manifest_v93_torsos.json."""
    target_dir = Path(out_dir) if out_dir is not None else (oas.DEFAULT_TRAINING_ROOT / LAB_3_ID)
    target_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    for spec in LAB_3_TORSOS:
        results.append(
            build_and_render_torso_asset(
                spec,
                target_dir,
                render_size=render_size,
                render_gifs=render_gifs,
                gif_frames=gif_frames,
            )
        )

    manifest: Dict[str, Any] = {
        "lab_id": LAB_3_ID,
        "asset_count": len(results),
        "all_passed": all(r["all_hard_gates_passed"] for r in results),
        "assets": results,
    }
    manifest_path = target_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OmniFactory Wave v9.3 Lab 3: Master Torsos & Smooth Outer Skin")
    parser.add_argument("--out-dir", default=None, help="Override output directory.")
    parser.add_argument("--size", type=int, default=480, help="Panel/GIF resolution in pixels.")
    parser.add_argument("--no-gifs", action="store_true", help="Skip turntable and action GIF export.")
    parser.add_argument("--gif-frames", type=int, default=24, help="Frames per rendered GIF.")
    args = parser.parse_args(argv)

    manifest = run_torsos_lab(
        out_dir=args.out_dir,
        render_size=args.size,
        render_gifs=not args.no_gifs,
        gif_frames=args.gif_frames,
    )
    for item in manifest["assets"]:
        ca = item["clean_skin_audit"]
        ob = item["obb_audit"]
        print(
            f"[{item['name']}] pass={item['all_hard_gates_passed']} "
            f"score={ca['clean_skin_score']} jam={ca['exterior_cube_jam_pairs']} "
            f"rot={ca['rotated_solid_cube_pct']}% inflate={ca['inflate_shell_pct']}% "
            f"adj_dL={ca['skin_adj_dl']} bdr_dL={ca['skin_border_dl']} "
            f"hf={ca['skin_hf_noise_e4']} zfight={ob['coplanar_zfight_pairs']}"
        )
    print(f"Manifest saved: {manifest['manifest_path']}")
    return 0 if manifest["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

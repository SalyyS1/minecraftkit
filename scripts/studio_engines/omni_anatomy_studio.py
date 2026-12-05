#!/usr/bin/env python3
"""Part-by-part anatomical mastery studio built on CleanSkinAssembler (Wave v9.1+).

Structured by modular lab stages so each anatomical part can be sculpted,
audited, and macro-inspected independently before full-body integration:
  - Lab 1 (v91_heads_lab): Heads & Faces (4 master portraits)
  - Future Labs 2-4 plug into ANATOMY_LABS using the same build/audit/render runner.
"""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_corpus as oc
import omni_skin_shader as oss


DEFAULT_TRAINING_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/training_history"
)


@dataclass(frozen=True)
class AnatomyAssetSpec:
    """Metadata and builder entry for a single anatomical lab asset."""

    name: str
    lab_id: str
    builder: Callable[[], Dict[str, Any]]
    focus_bones: Tuple[str, ...]
    anim_clip: str
    backdrop: str = "auto"
    description: str = ""


# ---------------------------------------------------------------------------
# Smooth Oklab Custom Face & 0.0v Cutout Painters (Zero Noise / Zero Dark Border)
# ---------------------------------------------------------------------------


def _paint_valkyrie_circlet_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a graceful alpha-carved V-dip gold diadem tiara with a glowing sapphire teardrop."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    # Graceful thin gold band along upper forehead curving down into a central tiara V-dip
    center_dip = np.exp(-np.square((u - 0.50) / 0.14))
    v_top = 0.24 - 0.14 * center_dip
    v_bot = 0.56 + 0.34 * center_dip
    in_tiara = (v >= v_top) & (v <= v_bot)

    ridge = np.exp(-np.square((v - 0.5 * (v_top + v_bot)) / 0.16)) * 0.24
    gold_hi = np.array(oss.oklch_to_rgb(0.91, 0.115, 86.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - ridge[:, :, None]) + gold_hi[None, None, :] * ridge[:, :, None]

    # Centered sapphire teardrop gem inset with luminous cyan core
    du = (u - 0.50) / 0.068
    dv = (v - 0.52) / 0.26
    d2 = du * du + dv * dv
    gem_mask = d2 <= 1.0
    if np.any(gem_mask):
        t_rad = np.sqrt(np.clip(d2[gem_mask], 0.0, 1.0))
        L_g = 0.80 - 0.34 * t_rad
        C_g = 0.175 + 0.02 * (1.0 - t_rad)
        h_g = 214.0 + 30.0 * t_rad
        gem_rgb = oss._oklch_to_rgb_np(L_g, C_g, h_g)
        rgb_f[gem_mask] = gem_rgb.astype(np.float64)
        em_rgb = oss._oklch_to_rgb_np(np.clip(L_g + 0.08, 0.0, 0.98), C_g, h_g)
        em[gem_mask, :3] = em_rgb
        em[gem_mask, 3] = np.clip((1.0 - 0.45 * t_rad) * 200.0, 0.0, 215.0).astype(np.uint8)
        in_tiara |= gem_mask

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(in_tiara, 255, 0).astype(np.uint8)
    out[~in_tiara] = 0
    return out, em


def _paint_valkyrie_circlet_band_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Carve slender side/rear circlet band strip so pale-gold hair shows cleanly above and below."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    keep = (v >= 0.24) & (v <= 0.56)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, None


def _paint_transparent_face(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Return a clean transparent face for hidden inner caps of open tiara rings."""
    return np.zeros((ph, pw, 4), dtype=np.uint8), None


def _paint_valkyrie_temple_wing(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v gold-and-ivory winged circlet accent (plane_axis='x': u=1 front -> u=0 back)."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    # Coordinate s in [0, 1] going from front temple root (u=1.0) toward rear wing tips (u=0.0)
    s = 1.0 - u
    L_buf = np.zeros((ph, pw), dtype=np.float64)
    C_buf = np.zeros((ph, pw), dtype=np.float64)
    h_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.zeros((ph, pw), dtype=np.uint8)

    # 4 tiered curved golden-ivory valkyrie wing blades (crisp non-bloom silhouette)
    blades = [
        (0.03, 0.78, -38.0, 0.96, 0.095, True),
        (0.05, 0.80, -25.0, 0.86, 0.088, False),
        (0.08, 0.83, -12.0, 0.70, 0.082, False),
        (0.11, 0.86, 0.0, 0.52, 0.074, True),
    ]
    for s0, v0, ang_deg, length, half_w, is_gold in blades:
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        ds = s - s0
        dv = v - v0
        along = ds * ca + dv * sa
        across = -ds * sa + dv * ca
        t = along / max(1e-4, length)
        curve = -0.055 * np.square(np.clip(t, 0.0, 1.1))
        ac = across - curve
        w_prof = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.84 + 0.16)
        w_prof *= np.clip((1.0 - t) * 3.2, 0.0, 1.0)
        inside = (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_prof)
        if np.any(inside):
            ti = np.clip(t[inside], 0.0, 1.0)
            shaft = np.exp(-np.square(ac[inside] / max(0.01, half_w * 0.28)))
            alpha[inside] = 255
            if is_gold:
                L_buf[inside] = 0.76 + 0.14 * ti + 0.03 * shaft
                C_buf[inside] = 0.135 - 0.015 * ti
                h_buf[inside] = 84.0 + 4.0 * ti
            else:
                L_buf[inside] = 0.87 + 0.08 * ti + 0.02 * shaft
                C_buf[inside] = 0.042 + 0.020 * ti
                h_buf[inside] = 82.0

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, None


def _paint_maedate_crescent(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a sweeping 0.0v golden samurai crescent moon crest (kuwagata / maedate) with razor-sharp tips."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    # Outer ellipse minus slightly larger offset inner ellipse gives refined tapering kuwagata horns
    cx, cy_out = 0.50, 0.44
    rx_out, ry_out = 0.46, 0.48
    d_out = np.square((u - cx) / rx_out) + np.square((v - cy_out) / ry_out)

    cy_in = 0.26
    rx_in, ry_in = 0.38, 0.46
    d_in = np.square((u - cx) / rx_in) + np.square((v - cy_in) / ry_in)

    crescent = (d_out <= 1.0) & (d_in >= 0.88) & (v <= 0.94)
    alpha = np.where(crescent, 255, 0).astype(np.uint8)

    # Smooth brushed-gold sheen along crescent arc (zero bloom halo on light studio backdrop)
    arc_h = np.clip(1.0 - v, 0.0, 1.0)
    center_bevel = np.exp(-np.square((np.sqrt(np.maximum(0.0, d_out)) - 0.85) / 0.14))
    L_buf = 0.72 + 0.16 * arc_h + 0.045 * center_bevel
    C_buf = 0.138 - 0.015 * arc_h
    h_buf = 80.0 + 7.0 * arc_h

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, None


def _paint_maedate_clasp_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a gold helmet clasp with a smooth vermilion clan emblem medallion."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    d2 = np.square((u - 0.5) / 0.26) + np.square((v - 0.5) / 0.26)
    mon_w = np.exp(-2.6 * d2)
    mask = mon_w > 0.15
    if np.any(mask):
        crimson = np.array(oss.oklch_to_rgb(0.48, 0.175, 25.0), dtype=np.float64)
        rgb_f = out[:, :, :3].astype(np.float64)
        w = np.clip(mon_w[mask] * 1.15, 0.0, 1.0)[:, None]
        rgb_f[mask] = rgb_f[mask] * (1.0 - w) + crimson[None, :] * w
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_shikoro_lacing(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Overlay smooth horizontal crimson-and-gold odoshi armor lacing onto obsidian shikoro plates."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)

    rgb_f = out[:, :, :3].astype(np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.76, 0.125, 82.0), dtype=np.float64)
    crimson_rgb = np.array(oss.oklch_to_rgb(0.45, 0.145, 25.0), dtype=np.float64)

    # Gentle horizontal gold trim near bottom rim + subtle crimson odoshi band across mid-plate
    w_gold = np.exp(-np.square((v - 0.82) / 0.09)) * 0.65
    w_crim = np.exp(-np.square((v - 0.44) / 0.11)) * 0.50
    rgb_f = rgb_f * (1.0 - w_crim[:, :, None]) + crimson_rgb[None, None, :] * w_crim[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_kabuto_visor_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add a smooth brushed-gold lower lip bevel on the obsidian kabuto visor."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    w_gold = np.exp(-np.square((v - 0.80) / 0.14)) * 0.72
    gold_rgb = np.array(oss.oklch_to_rgb(0.80, 0.13, 83.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_fox_muzzle_nose(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a crisp glossy dark-plum fox nose tip on the front of the tapered snow-white muzzle."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    # Rounded inverted-triangle nose button on upper-center of snout tip
    t_tri = np.clip((v - 0.10) / 0.52, 0.0, 1.0)
    half_w = 0.28 * (1.0 - 0.55 * t_tri)
    d_nose = np.square((u - 0.50) / np.maximum(0.08, half_w)) + np.square((v - 0.34) / 0.25)
    w_nose = np.clip(1.6 - 1.3 * d_nose, 0.0, 1.0)

    nose_base = np.array(oss.oklch_to_rgb(0.24, 0.032, 24.0), dtype=np.float64)
    nose_hi = np.array(oss.oklch_to_rgb(0.56, 0.025, 32.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)

    mask = w_nose > 0.08
    if np.any(mask):
        w = w_nose[mask][:, None]
        rgb_f[mask] = rgb_f[mask] * (1.0 - w) + nose_base[None, :] * w

    # Tiny soft glossy specular sheen on upper-left of fox nose
    d_spec = np.square((u - 0.42) / 0.09) + np.square((v - 0.24) / 0.08)
    w_spec = np.exp(-2.2 * d_spec) * 0.72
    sp_m = (w_spec > 0.10) & (w_nose > 0.40)
    if np.any(sp_m):
        ws = w_spec[sp_m][:, None]
        rgb_f[sp_m] = rgb_f[sp_m] * (1.0 - ws) + nose_hi[None, :] * ws

    # Soft faint philtrum dip below nose
    d_phil = np.square((u - 0.50) / 0.05) + np.square((v - 0.72) / 0.16)
    w_phil = np.exp(-2.0 * d_phil) * 0.28
    warm_sh = np.array(oss.oklch_to_rgb(0.76, 0.024, 34.0), dtype=np.float64)
    rgb_f = rgb_f * (1.0 - w_phil[:, :, None]) + warm_sh[None, None, :] * w_phil[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_fox_inner_ear(
    crimson_blend_top: float = 0.0,
    pink_width: float = 0.30,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Return a smooth painter for kitsune inner-ear coral-pink concavity and optional crimson upper dip."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)

        rgb_f = out[:, :, :3].astype(np.float64)

        # Smooth crimson gradient dipping down from the top of the mid-ear segment
        if crimson_blend_top > 0.0:
            w_crim = np.clip((crimson_blend_top - v) / max(0.25, crimson_blend_top), 0.0, 1.0)
            w_crim = np.power(w_crim, 1.25)
            crim_rgb = np.array(oss.oklch_to_rgb(0.52, 0.175, 25.0), dtype=np.float64)
            rgb_f = rgb_f * (1.0 - w_crim[:, :, None]) + crim_rgb[None, None, :] * w_crim[:, :, None]

        # Soft concave warm coral-pink inner ear center (tapers gracefully toward tip)
        w_taper = pink_width * (0.55 + 0.55 * v)
        d_in = np.square((u - 0.50) / np.maximum(0.08, w_taper)) + np.square((v - 0.62) / 0.44)
        w_pink = np.exp(-1.8 * d_in) * 0.78
        pink_rgb = np.array(oss.oklch_to_rgb(0.76, 0.085, 20.0), dtype=np.float64)
        rgb_f = rgb_f * (1.0 - w_pink[:, :, None]) + pink_rgb[None, None, :] * w_pink[:, :, None]

        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_fox_ear_crimson_fade(
    fade_start_v: float = 0.55,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Smooth snow-white to shrine-crimson gradient for outer faces of mid fox ear."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        v = (yy + 0.5) / float(ph)
        w_crim = np.clip((fade_start_v - v) / max(0.20, fade_start_v), 0.0, 1.0)
        crim_rgb = np.array(oss.oklch_to_rgb(0.52, 0.175, 25.0), dtype=np.float64)
        rgb_f = out[:, :, :3].astype(np.float64)
        rgb_f = rgb_f * (1.0 - w_crim[:, :, None]) + crim_rgb[None, None, :] * w_crim[:, :, None]
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_fox_tongue_top(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a soft warm-pink tongue on the upper inner surface of the hinged fox jaw."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    d2 = np.square((u - 0.50) / 0.30) + np.square((v - 0.52) / 0.36)
    w = np.exp(-2.2 * d2) * 0.85
    pink = np.array(oss.oklch_to_rgb(0.70, 0.115, 18.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - w[:, :, None]) + pink[None, None, :] * w[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_fox_cheek_tuft(side: str) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v alpha-carved 3-tuft snow-white fox cheek ruff with subtle crimson accent tip.

    For plane_axis='z' (north face):
      - side='right' (-X): root attaches at x1 -> u=0.0, tips sweep outward to u=1.0
      - side='left'  (+X): root attaches at x0 -> u=1.0, tips sweep outward to u=0.0
    """

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        s = u if side == "right" else (1.0 - u)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        C_buf = np.zeros((ph, pw), dtype=np.float64)
        h_buf = np.zeros((ph, pw), dtype=np.float64)
        alpha = np.zeros((ph, pw), dtype=np.uint8)

        # 3 plush sweeping fur tufts fanning slightly upward/outward/downward
        tufts = [
            (0.02, 0.28, -14.0, 0.88, 0.155, False),
            (0.02, 0.52, 4.0, 0.94, 0.165, True),
            (0.02, 0.76, 20.0, 0.72, 0.140, False),
        ]
        for s0, v0, ang_deg, length, half_w, crimson_tip in tufts:
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            ds = s - s0
            dv = v - v0
            along = ds * ca + dv * sa
            across = -ds * sa + dv * ca
            t = along / max(1e-4, length)
            curve = -0.045 * np.square(np.clip(t, 0.0, 1.1))
            ac = across - curve
            w_prof = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.78 + 0.22)
            w_prof *= np.clip((1.0 - t) * 2.8, 0.0, 1.0)
            inside = (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_prof)
            if np.any(inside):
                ti = np.clip(t[inside], 0.0, 1.0)
                alpha[inside] = 255
                # Smooth velvety snow-white fur with delicate warm crimson tip on middle tuft
                L_w = 0.94 - 0.04 * (1.0 - ti) - 0.03 * v[inside]
                C_w = 0.015 + 0.006 * (1.0 - ti)
                h_w = np.full_like(ti, 70.0)
                if crimson_tip:
                    c_wt = np.clip((ti - 0.66) / 0.34, 0.0, 1.0)
                    L_w = L_w * (1.0 - c_wt) + 0.56 * c_wt
                    C_w = C_w * (1.0 - c_wt) + 0.17 * c_wt
                    h_w = h_w * (1.0 - c_wt) + 26.0 * c_wt
                L_buf[inside] = L_w
                C_buf[inside] = C_w
                h_buf[inside] = h_w

        rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


def _paint_dragon_snout_nostrils(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sculpted dark dragon nostril vents and subtle warm golden upper fang sheen."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    dark_nostril = np.array(oss.oklch_to_rgb(0.18, 0.04, 22.0), dtype=np.float64)
    for nu in (0.28, 0.72):
        du = (u - nu) / 0.095
        dv = (v - 0.42) / 0.13
        w = np.exp(-2.2 * (du * du + dv * dv)) * 0.88
        rgb_f = rgb_f * (1.0 - w[:, :, None]) + dark_nostril[None, None, :] * w[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_dragon_mouth_interior(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a rich warm-crimson inner dragon mouth and ember-lit throat on upper jaw face."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)

    d_center = np.square((u - 0.50) / 0.34) + np.square((v - 0.45) / 0.40)
    w_mouth = np.exp(-1.5 * d_center) * 0.85
    mouth_rgb = np.array(oss.oklch_to_rgb(0.34, 0.125, 18.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - w_mouth[:, :, None]) + mouth_rgb[None, None, :] * w_mouth[:, :, None]

    # Subtle glowing golden-amber inner breath ember at rear throat
    d_ember = np.square((u - 0.50) / 0.20) + np.square((v - 0.25) / 0.20)
    w_emb = np.exp(-2.2 * d_ember)
    emb_m = w_emb > 0.25
    if np.any(emb_m):
        emb_rgb = oss._oklch_to_rgb_np(
            0.74 + 0.14 * w_emb[emb_m],
            np.full(int(emb_m.sum()), 0.185),
            np.full(int(emb_m.sum()), 64.0),
        )
        rgb_f[emb_m] = rgb_f[emb_m] * 0.35 + emb_rgb.astype(np.float64) * 0.65
        em[emb_m, :3] = emb_rgb
        em[emb_m, 3] = np.clip(w_emb[emb_m] * 195.0, 0.0, 210.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, em


def _paint_dragon_frill_fin(side: str) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v imperial dragon ear/cheek frill fin (golden rays + jade-emerald translucent web)."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        s = u if side == "right" else (1.0 - u)

        # Anchor at cheek root (s=0.02, v=0.52), 4 radiating golden fin spines + concave jade web
        root_s, root_v = 0.02, 0.54
        tips = [
            (0.92, 0.10),
            (0.96, 0.38),
            (0.84, 0.68),
            (0.60, 0.90),
        ]

        # Build smooth outer scalloped silhouette between radiating spine rays
        ang = np.arctan2(v - root_v, np.maximum(1e-4, s - root_s))
        rad = np.hypot(s - root_s, v - root_v)
        tip_angs = [math.atan2(tv - root_v, ts - root_s) for ts, tv in tips]
        tip_rads = [math.hypot(ts - root_s, tv - root_v) for ts, tv in tips]

        in_fin = np.zeros((ph, pw), dtype=bool)
        for idx in range(len(tips) - 1):
            a0, a1 = tip_angs[idx], tip_angs[idx + 1]
            r0, r1 = tip_rads[idx], tip_rads[idx + 1]
            seg = (ang >= a0 - 0.04) & (ang <= a1 + 0.04) & (s >= 0.01)
            if not np.any(seg):
                continue
            t_a = np.clip((ang[seg] - a0) / max(1e-4, a1 - a0), 0.0, 1.0)
            r_lin = r0 * (1.0 - t_a) + r1 * t_a
            # Concave scallop between golden fin spines
            r_max = r_lin * (1.0 - 0.22 * np.sin(t_a * math.pi))
            in_fin[seg] |= rad[seg] <= r_max

        # Distance to nearest golden fin ray
        min_ray_d = np.full((ph, pw), 10.0, dtype=np.float64)
        for ts, tv in tips:
            dx, dy = ts - root_s, tv - root_v
            l2 = max(1e-6, dx * dx + dy * dy)
            proj = np.clip(((s - root_s) * dx + (v - root_v) * dy) / l2, 0.0, 1.0)
            d_r = np.hypot(s - (root_s + proj * dx), v - (root_v + proj * dy))
            min_ray_d = np.minimum(min_ray_d, d_r)

        ray_w = np.exp(-np.square(min_ray_d / 0.042))
        in_fin |= (min_ray_d <= 0.036) & (s >= 0.01)

        alpha = np.where(in_fin, 255, 0).astype(np.uint8)
        L_buf = np.zeros((ph, pw), dtype=np.float64)
        C_buf = np.zeros((ph, pw), dtype=np.float64)
        h_buf = np.zeros((ph, pw), dtype=np.float64)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(in_fin):
            r_n = np.clip(rad[in_fin] / 0.95, 0.0, 1.0)
            rw = ray_w[in_fin]
            # Luminous backlit imperial jade-emerald webbing transitioning to golden-jade tips
            L_web = 0.54 + 0.20 * r_n
            C_web = 0.140 + 0.025 * r_n
            h_web = 160.0 - 20.0 * r_n
            # Polished golden fin rays
            L_ray = 0.82 + 0.09 * r_n
            C_ray = 0.135
            h_ray = 82.0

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
# Lab 1 (v91_heads_lab): 4 Master Head Builders
# ---------------------------------------------------------------------------


def build_head_01_anime_valkyrie() -> Dict[str, Any]:
    """Master Head 1: Porcelain anime valkyrie with parted golden bangs, ponytail, and winged circlet."""
    asm = oss.CleanSkinAssembler("head_01_anime_valkyrie")
    pale_gold_hair = {"style": "silky_hair", "base_rgb": oss.oklch_to_rgb(0.84, 0.095, 86.0), "subsurface": 0.006}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("neck", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "neck",
        "neck_stub",
        (-2.0, 0.0, -1.8),
        (2.0, 2.5, 2.2),
        material="porcelain_skin",
        role="body",
        surface_group="head",
    )
    asm.add_cube(
        "neck",
        "collar_trim",
        (-2.0, 0.0, -1.8),
        (2.0, 0.85, 2.2),
        material="silk_cloth_azure",
        inflate=0.16,
        role="armor",
        surface_group="head",
    )
    # Soft under-chin contact AO crease strictly beneath the jawline
    asm.add_ao_crease(center=(0.0, 2.45, -1.5), radius=(2.4, 0.85, 2.2), strength=0.055, surface_group="head")

    asm.add_bone("head", "neck", origin=(0.0, 2.5, 0.0))
    asm.add_cube(
        "head",
        "head_cranium",
        (-4.0, 2.5, -4.0),
        (4.0, 10.5, 4.0),
        material="porcelain_skin",
        role="face",
        face_style="anime_valkyrie",
        td_override=4.0,
        surface_group="head",
        face_kwargs={"hair_rgb": pale_gold_hair["base_rgb"]},
    )
    asm.add_cube(
        "head",
        "head_hair_shell",
        (-4.0, 2.5, -4.0),
        (4.0, 10.5, 4.0),
        material=pale_gold_hair,
        inflate=0.38,
        role="hair",
        td_override=3.0,
        surface_group="hair",
        cutout_style="anime_bangs",
    )
    # Flush cheek-framing tapered side hair locks abutting hair shell at x = +/-4.38
    asm.add_cube(
        "head",
        "hair_lock_r_upper",
        (-5.05, 3.35, -3.75),
        (-4.38, 7.85, -1.85),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_cube(
        "head",
        "hair_lock_r_tip",
        (-4.88, 1.35, -3.55),
        (-4.38, 3.35, -2.25),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_cube(
        "head",
        "hair_lock_l_upper",
        (4.38, 3.35, -3.75),
        (5.05, 7.85, -1.85),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_cube(
        "head",
        "hair_lock_l_tip",
        (4.38, 1.35, -3.55),
        (4.88, 3.35, -2.25),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    # Slender concentric alpha-carved V-dip golden valkyrie tiara (inflate=0.48 > 0.38)
    asm.add_cube(
        "head",
        "circlet_band",
        (-4.0, 9.10, -4.0),
        (4.0, 9.70, 4.0),
        material="brushed_metal_gold",
        inflate=0.48,
        role="armor",
        td_override=4.0,
        surface_group="circlet",
        custom_face_painters={
            "north": _paint_valkyrie_circlet_front,
            "east": _paint_valkyrie_circlet_band_trim,
            "west": _paint_valkyrie_circlet_band_trim,
            "south": _paint_valkyrie_circlet_band_trim,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # Sleek 0.0v alpha-carved valkyrie temple wing accents offset cleanly outside circlet (x = +/-4.56, 0 z-fight)
    asm.add_cube(
        "head",
        "circlet_wing_r",
        (-4.56, 8.65, -3.4),
        (-4.56, 13.55, 3.8),
        material="brushed_metal_gold",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=4.0,
        surface_group="circlet",
        custom_face_painters={"*": _paint_valkyrie_temple_wing},
    )
    asm.add_cube(
        "head",
        "circlet_wing_l",
        (4.56, 8.65, -3.4),
        (4.56, 13.55, 3.8),
        material="brushed_metal_gold",
        role="armor",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=4.0,
        surface_group="circlet",
        custom_face_painters={"*": _paint_valkyrie_temple_wing},
    )

    # Flush articulated ponytail & back hair drape behind hair shell (z = 4.38)
    asm.add_bone("hair_ponytail", "head", origin=(0.0, 8.8, 4.38))
    asm.add_cube(
        "hair_ponytail",
        "ponytail_ribbon_tie",
        (-1.75, 7.6, 4.38),
        (1.75, 9.5, 5.45),
        material="silk_cloth_azure",
        role="armor",
        surface_group="hair",
    )
    asm.add_cube(
        "hair_ponytail",
        "ponytail_drape_upper",
        (-2.85, 3.5, 5.45),
        (2.85, 9.1, 7.45),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_bone("hair_ponytail_tip", "hair_ponytail", origin=(0.0, 3.5, 6.45))
    asm.add_cube(
        "hair_ponytail_tip",
        "ponytail_drape_lower",
        (-2.15, -0.3, 5.75),
        (2.15, 3.5, 7.25),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )

    # Serene idle animation (0.05s snapped catmullrom: head tilt + gaze + trailing ponytail sway)
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [3.0, 11.0, 4.0]),
                    (1.20, [-2.0, 2.0, -1.5]),
                    (1.80, [2.5, -11.0, -4.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "hair_ponytail": {
                "rotation": [
                    (0.00, [4.0, 0.0, 0.0]),
                    (0.65, [7.5, -6.0, -5.0]),
                    (1.25, [3.0, 2.0, 2.0]),
                    (1.85, [8.0, 6.0, 5.0]),
                    (2.40, [4.0, 0.0, 0.0]),
                ]
            },
            "hair_ponytail_tip": {
                "rotation": [
                    (0.00, [3.0, 0.0, 0.0]),
                    (0.75, [9.0, -5.0, -7.0]),
                    (1.35, [2.0, 3.0, 3.0]),
                    (1.95, [9.5, 5.0, 7.0]),
                    (2.40, [3.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


def build_head_02_samurai_ronin() -> Dict[str, Any]:
    """Master Head 2: Sculpted samurai warrior with obsidian kabuto, gold crescent maedate, and shikoro."""
    asm = oss.CleanSkinAssembler("head_02_samurai_ronin")
    lacquered_iron = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.27, 0.024, 262.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("neck", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "neck",
        "neck_stub",
        (-2.25, 0.0, -1.95),
        (2.25, 2.5, 2.25),
        material="warm_skin",
        role="body",
        surface_group="head",
    )
    asm.add_cube(
        "neck",
        "robe_collar",
        (-2.25, 0.0, -1.95),
        (2.25, 0.95, 2.25),
        material="silk_cloth_crimson",
        inflate=0.20,
        role="armor",
        surface_group="armor",
    )
    asm.add_ao_crease(center=(0.0, 2.45, -1.6), radius=(2.6, 0.85, 2.2), strength=0.06, surface_group="head")

    asm.add_bone("head", "neck", origin=(0.0, 2.5, 0.0))
    asm.add_cube(
        "head",
        "head_cranium",
        (-4.0, 2.5, -4.0),
        (4.0, 10.5, 4.0),
        material="warm_skin",
        role="face",
        face_style="samurai_ronin",
        td_override=4.0,
        surface_group="head",
    )
    # Concentric lacquered obsidian-iron kabuto dome with open face cutout
    asm.add_cube(
        "head",
        "kabuto_helm_shell",
        (-4.0, 2.5, -4.0),
        (4.0, 10.5, 4.0),
        material=lacquered_iron,
        inflate=0.35,
        role="armor",
        td_override=3.0,
        surface_group="kabuto",
        cutout_style="kabuto_open_face",
    )
    # Flush stepped upper dome cap & golden tehen finial (y = 10.5 + 0.35 = 10.85)
    asm.add_cube(
        "head",
        "kabuto_crown_dome",
        (-3.55, 10.85, -3.55),
        (3.55, 12.15, 3.55),
        material=lacquered_iron,
        role="armor",
        surface_group="kabuto",
    )
    asm.add_cube(
        "head",
        "kabuto_tehen_finial",
        (-1.15, 12.15, -1.15),
        (1.15, 12.90, 1.15),
        material="brushed_metal_gold",
        role="armor",
        surface_group="kabuto",
    )
    # Flush brow visor brim (mabizashi) cleanly above the brow line (z = -4.35)
    asm.add_cube(
        "head",
        "kabuto_visor_brim",
        (-4.35, 9.15, -5.25),
        (4.35, 10.10, -4.35),
        material=lacquered_iron,
        role="armor",
        td_override=3.0,
        surface_group="kabuto",
        custom_face_painters={"north": _paint_kabuto_visor_trim},
    )
    # Flush golden maedate clasp + sweeping 0.0v golden crescent moon crest
    asm.add_cube(
        "head",
        "maedate_clasp",
        (-1.10, 9.65, -5.85),
        (1.10, 11.45, -5.25),
        material="brushed_metal_gold",
        role="armor",
        td_override=4.0,
        surface_group="kabuto",
        custom_face_painters={"north": _paint_maedate_clasp_front},
    )
    asm.add_cube(
        "head",
        "maedate_crescent_crest",
        (-7.4, 10.35, -5.88),
        (7.4, 16.55, -5.88),
        material="brushed_metal_gold",
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.5,
        surface_group="kabuto",
        custom_face_painters={"*": _paint_maedate_crescent},
    )

    # Layered flush shikoro neck-guard plates behind & flanking the jaw (0 jammed bricks)
    asm.add_cube(
        "head",
        "shikoro_back_upper",
        (-4.65, 4.35, 4.35),
        (4.65, 6.45, 5.55),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={
            "south": _paint_shikoro_lacing,
            "east": _paint_shikoro_lacing,
            "west": _paint_shikoro_lacing,
        },
    )
    asm.add_cube(
        "head",
        "shikoro_back_lower",
        (-5.25, 2.05, 5.55),
        (5.25, 4.35, 6.85),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={
            "south": _paint_shikoro_lacing,
            "east": _paint_shikoro_lacing,
            "west": _paint_shikoro_lacing,
        },
    )
    asm.add_cube(
        "head",
        "shikoro_side_r",
        (-5.35, 2.35, 0.25),
        (-4.35, 6.45, 4.35),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={"west": _paint_shikoro_lacing, "north": _paint_shikoro_lacing},
    )
    asm.add_cube(
        "head",
        "shikoro_side_l",
        (4.35, 2.35, 0.25),
        (5.35, 6.45, 4.35),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={"east": _paint_shikoro_lacing, "north": _paint_shikoro_lacing},
    )

    # Warrior glance + resolute head-nod animation
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [3.5, 16.0, 0.0]),
                    (1.05, [-2.5, 12.0, -1.5]),
                    (1.75, [4.0, -15.0, 1.5]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            }
        },
    )
    return asm.build()


def build_head_03_kitsune_spirit_fox() -> Dict[str, Any]:
    """Master Head 3: Snow-white spirit fox with flush tapered muzzle, hinged jaw, cheek fluff, and tall ears."""
    asm = oss.CleanSkinAssembler("head_03_kitsune_spirit_fox")
    shrine_crimson = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.52, 0.175, 25.0), "subsurface": 0.008}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("neck", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "neck",
        "neck_fur",
        (-2.55, 0.0, -1.95),
        (2.55, 2.5, 2.55),
        material="soft_fur_snow",
        role="body",
        surface_group="fox",
    )
    asm.add_cube(
        "neck",
        "shrine_ribbon_collar",
        (-2.55, 0.0, -1.95),
        (2.55, 1.0, 2.55),
        material="silk_cloth_crimson",
        inflate=0.22,
        role="armor",
        surface_group="collar",
    )
    # Small flush golden shrine bell at front of crimson collar (z = -1.95 - 0.22 = -2.17)
    asm.add_cube(
        "neck",
        "shrine_collar_bell",
        (-0.68, 0.12, -2.95),
        (0.68, 1.28, -2.17),
        material="brushed_metal_gold",
        role="armor",
        surface_group="collar",
    )
    asm.add_ao_crease(center=(0.0, 2.45, -1.6), radius=(2.8, 0.85, 2.4), strength=0.048, surface_group="fox")

    asm.add_bone("head", "neck", origin=(0.0, 2.5, 0.4))
    asm.add_cube(
        "head",
        "head_cranium",
        (-4.0, 2.5, -3.5),
        (4.0, 9.5, 3.5),
        material="soft_fur_snow",
        role="face",
        face_style="kitsune_spirit_fox",
        td_override=4.0,
        surface_group="fox",
    )
    # Flush 0.00v tapered white upper muzzle sitting cleanly below the eyes (eyes bottom ~ y=5.23)
    asm.add_cube(
        "head",
        "fox_snout_upper",
        (-1.95, 3.65, -6.05),
        (1.95, 5.05, -3.5),
        material="soft_fur_snow",
        role="head",
        surface_group="fox",
    )
    asm.add_cube(
        "head",
        "fox_snout_tip",
        (-1.32, 3.85, -7.25),
        (1.32, 4.88, -6.05),
        material="soft_fur_snow",
        role="head",
        td_override=4.5,
        surface_group="fox",
        custom_face_painters={"north": _paint_fox_muzzle_nose},
    )

    # Hinged lower jaw cleanly tucked flush beneath upper muzzle at y = 3.65, z = -3.5
    asm.add_bone("jaw", "head", origin=(0.0, 3.65, -3.5))
    asm.add_cube(
        "jaw",
        "fox_jaw_lower",
        (-1.52, 2.78, -6.45),
        (1.52, 3.65, -3.5),
        material="soft_fur_snow",
        role="head",
        td_override=3.0,
        surface_group="fox",
        custom_face_painters={"up": _paint_fox_tongue_top},
    )

    # 0.0v soft snow-white cheek fur tufts flush on cranium sides (x = +/-4.0)
    asm.add_cube(
        "head",
        "fox_cheek_tuft_r",
        (-6.85, 2.55, -0.35),
        (-4.0, 6.55, -0.35),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=4.0,
        surface_group="fox",
        custom_face_painters={"*": _paint_fox_cheek_tuft("right")},
    )
    asm.add_cube(
        "head",
        "fox_cheek_tuft_l",
        (4.0, 2.55, -0.35),
        (6.85, 6.55, -0.35),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=4.0,
        surface_group="fox",
        custom_face_painters={"*": _paint_fox_cheek_tuft("left")},
    )

    # 2 clean tall crimson-tipped fox ears with sleek asymmetric triangular taper (0 rotated cubes, 0 jams)
    for side_tag, sx in (("r", -1.0), ("l", 1.0)):
        ebone = f"ear_{side_tag}"
        cx = sx * 2.45
        asm.add_bone(ebone, "head", origin=(cx, 9.5, 0.25))
        # Outer ear edge tracks near +/-3.85 while inner edge tapers diagonally to a refined fox point
        tiers = [
            ("base", 1.05, 3.80, 9.50, 11.75, -0.85, 1.35, "soft_fur_snow", True, 0.0, 0.34),
            ("mid", 1.65, 3.78, 11.75, 13.75, -0.65, 1.15, "soft_fur_snow", True, 0.0, 0.29),
            ("upper", 2.25, 3.68, 13.75, 15.25, -0.45, 0.95, "soft_fur_snow", True, 0.72, 0.20),
            ("tip", 2.75, 3.50, 15.25, 16.25, -0.30, 0.72, shrine_crimson, False, 1.0, 0.0),
        ]
        for t_name, x_in_abs, x_out_abs, y0, y1, z0, z1, mat, has_inner, crim_top, pink_w in tiers:
            xa, xb = sx * x_in_abs, sx * x_out_abs
            painters: Dict[str, Any] = {}
            if has_inner:
                painters["north"] = _paint_fox_inner_ear(crimson_blend_top=crim_top, pink_width=pink_w)
                if crim_top > 0.0:
                    fade_fn = _paint_fox_ear_crimson_fade(min(0.95, crim_top + 0.12))
                    painters["south"] = fade_fn
                    painters["east"] = fade_fn
                    painters["west"] = fade_fn
            asm.add_cube(
                ebone,
                f"ear_{side_tag}_{t_name}",
                (min(xa, xb), y0, z0),
                (max(xa, xb), y1, z1),
                material=mat,
                role="head",
                td_override=3.5 if has_inner else 2.5,
                surface_group="fox_tips" if not has_inner else "fox",
                custom_face_painters=painters if painters else None,
            )

    # Alert ear twitch, curious sniffing head tilt, and subtle happy jaw pant
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [-4.0, 10.0, 6.0]),
                    (1.15, [3.0, -4.0, -3.0]),
                    (1.75, [-3.0, -10.0, -6.5]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "ear_r": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.45, [4.0, 0.0, -10.0]),
                    (0.75, [-3.0, 0.0, 4.0]),
                    (1.60, [2.0, 0.0, -6.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "ear_l": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [-2.0, 0.0, 5.0]),
                    (1.30, [5.0, 0.0, 12.0]),
                    (1.65, [-3.0, 0.0, -3.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "jaw": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [11.0, 0.0, 0.0]),
                    (1.10, [3.0, 0.0, 0.0]),
                    (1.75, [13.5, 0.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


def build_head_04_imperial_dragon() -> Dict[str, Any]:
    """Master Head 4: Axial imperial dragon with flush snout, articulated toothy jaw, swept horns, and jade frills."""
    asm = oss.CleanSkinAssembler("head_04_imperial_dragon")
    ivory_horn = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.88, 0.055, 86.0), "subsurface": 0.0}
    brow_crimson = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.36, 0.135, 23.0), "subsurface": 0.005}
    ventral_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.80, 0.105, 82.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("neck", "root", origin=(0.0, 0.0, 0.0))
    asm.add_cube(
        "neck",
        "neck_core",
        (-3.2, 0.0, -2.2),
        (3.2, 3.0, 3.2),
        material="dragon_scales_crimson",
        role="body",
        surface_group="dragon",
    )
    asm.add_cube(
        "neck",
        "neck_belly_plates",
        (-2.25, 0.0, -2.90),
        (2.25, 2.85, -2.2),
        material=ventral_gold,
        role="armor",
        surface_group="gold",
    )
    asm.add_cube(
        "neck",
        "neck_dorsal_spine",
        (-0.65, 0.45, 3.2),
        (0.65, 2.55, 4.45),
        material=ventral_gold,
        role="armor",
        surface_group="gold",
    )
    asm.add_ao_crease(center=(0.0, 2.95, -1.8), radius=(3.6, 0.9, 2.8), strength=0.055, surface_group="dragon")

    asm.add_bone("head", "neck", origin=(0.0, 3.0, 0.5))
    asm.add_cube(
        "head",
        "head_cranium",
        (-4.5, 3.0, -3.5),
        (4.5, 10.0, 4.5),
        material="dragon_scales_crimson",
        role="face",
        face_style="imperial_dragon",
        td_override=4.0,
        surface_group="dragon",
    )
    # Sculpted axial brow ridges + imperial golden crown crest flush on y = 10.0
    asm.add_cube(
        "head",
        "brow_ridge_r",
        (-4.45, 10.0, -4.35),
        (-1.15, 11.15, 2.75),
        material=brow_crimson,
        role="head",
        surface_group="dragon",
    )
    asm.add_cube(
        "head",
        "brow_ridge_l",
        (1.15, 10.0, -4.35),
        (4.45, 11.15, 2.75),
        material=brow_crimson,
        role="head",
        surface_group="dragon",
    )
    asm.add_cube(
        "head",
        "crown_crest_ridge",
        (-0.75, 10.0, -1.6),
        (0.75, 11.65, 4.35),
        material=ventral_gold,
        role="armor",
        surface_group="gold",
    )

    # Flush 0.00v tapered upper snout & nostril bridge cleanly below glowing eyes (eyes y ~ 5.80..7.06)
    asm.add_cube(
        "head",
        "dragon_snout_base",
        (-3.15, 4.25, -7.80),
        (3.15, 5.68, -3.50),
        material="dragon_scales_crimson",
        role="head",
        surface_group="dragon",
    )
    # Slim central nasal bridge between the eyes (|x| <= 1.05 leaves eyes 100% unobstructed)
    asm.add_cube(
        "head",
        "dragon_snout_bridge",
        (-1.05, 5.68, -7.45),
        (1.05, 6.45, -3.50),
        material=brow_crimson,
        role="head",
        surface_group="dragon",
    )
    asm.add_cube(
        "head",
        "dragon_snout_tip",
        (-2.35, 4.35, -10.40),
        (2.35, 5.68, -7.80),
        material="dragon_scales_crimson",
        role="head",
        td_override=3.5,
        surface_group="dragon",
        custom_face_painters={"north": _paint_dragon_snout_nostrils},
    )
    asm.add_cube(
        "head",
        "dragon_nose_horn",
        (-0.42, 5.68, -10.10),
        (0.42, 6.50, -9.05),
        material=ivory_horn,
        role="armor",
        surface_group="ivory",
    )
    # Flush upper ivory fangs cleanly outside the lower jaw tip width (|x| in 1.82..2.22)
    asm.add_cube(
        "head",
        "dragon_upper_fang_r",
        (-2.22, 3.85, -9.55),
        (-1.82, 4.35, -9.05),
        material=ivory_horn,
        role="head",
        surface_group="ivory",
    )
    asm.add_cube(
        "head",
        "dragon_upper_fang_l",
        (1.82, 3.85, -9.55),
        (2.22, 4.35, -9.05),
        material=ivory_horn,
        role="head",
        surface_group="ivory",
    )
    # Flush sculptural cheek armor plates framing the rear jaw sides (x = +/-4.5)
    asm.add_cube(
        "head",
        "cheek_crest_r",
        (-5.25, 3.35, -1.2),
        (-4.50, 5.65, 3.6),
        material=brow_crimson,
        role="head",
        surface_group="dragon",
    )
    asm.add_cube(
        "head",
        "cheek_crest_l",
        (4.50, 3.35, -1.2),
        (5.25, 5.65, 3.6),
        material=brow_crimson,
        role="head",
        surface_group="dragon",
    )

    # Articulated hinged lower toothy jaw cleanly nested beneath upper snout (0 rest overlap)
    asm.add_bone("jaw", "head", origin=(0.0, 4.05, -3.50))
    asm.add_cube(
        "jaw",
        "dragon_jaw_base",
        (-2.65, 2.75, -7.60),
        (2.65, 4.05, -3.50),
        material="dragon_scales_crimson",
        role="head",
        td_override=3.0,
        surface_group="dragon",
        custom_face_painters={"up": _paint_dragon_mouth_interior},
    )
    asm.add_cube(
        "jaw",
        "dragon_jaw_tip",
        (-1.72, 2.90, -9.85),
        (1.72, 3.92, -7.60),
        material=ventral_gold,
        role="head",
        td_override=3.0,
        surface_group="gold",
        custom_face_painters={"up": _paint_dragon_mouth_interior},
    )
    # Flush ivory lower canines sitting inside the upper fangs with zero rest overlap
    asm.add_cube(
        "jaw",
        "dragon_fang_r",
        (-1.42, 3.92, -9.45),
        (-0.98, 4.35, -8.95),
        material=ivory_horn,
        role="head",
        surface_group="ivory",
    )
    asm.add_cube(
        "jaw",
        "dragon_fang_l",
        (0.98, 3.92, -9.45),
        (1.42, 4.35, -8.95),
        material=ivory_horn,
        role="head",
        surface_group="ivory",
    )

    # 2 backward-swept 4-tier tapered axial ivory-gold horns flush behind brow ridges
    for side_tag, sx in (("r", -1.0), ("l", 1.0)):
        horn_segs = [
            ("base", 2.15, 3.95, 10.00, 12.10, 2.75, 4.50),
            ("mid1", 2.55, 4.20, 11.45, 13.20, 4.50, 6.75),
            ("mid2", 2.95, 4.40, 12.60, 14.05, 6.75, 9.00),
            ("tip", 3.40, 4.50, 13.55, 14.65, 9.00, 11.15),
        ]
        for h_name, xi, xo, y0, y1, z0, z1 in horn_segs:
            xa, xb = sx * xi, sx * xo
            asm.add_cube(
                "head",
                f"horn_{side_tag}_{h_name}",
                (min(xa, xb), y0, z0),
                (max(xa, xb), y1, z1),
                material=ivory_horn,
                role="armor",
                surface_group="ivory",
            )

    # 0.0v flowing golden-jade cheek/ear frill fins on articulated flare bones
    asm.add_bone("frill_r", "head", origin=(-4.5, 6.8, 2.15))
    asm.add_cube(
        "frill_r",
        "dragon_frill_r",
        (-10.4, 3.55, 2.15),
        (-4.5, 10.45, 2.15),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=4.0,
        surface_group="frill",
        custom_face_painters={"*": _paint_dragon_frill_fin("right")},
    )
    asm.add_bone("frill_l", "head", origin=(4.5, 6.8, 2.15))
    asm.add_cube(
        "frill_l",
        "dragon_frill_l",
        (4.5, 3.55, 2.15),
        (10.4, 10.45, 2.15),
        material="dragon_scales_emerald",
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=4.0,
        surface_group="frill",
        custom_face_painters={"*": _paint_dragon_frill_fin("left")},
    )

    # Proud dragon roar animation (jaw opens +28 deg, head tilts back, frill fins flare)
    asm.add_animation(
        "roar",
        2.4,
        "loop",
        {
            "head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.45, [-6.0, 6.0, 0.0]),
                    (1.10, [-16.0, -4.0, 0.0]),
                    (1.65, [-12.0, 5.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "jaw": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.45, [10.0, 0.0, 0.0]),
                    (1.10, [28.0, 0.0, 0.0]),
                    (1.65, [22.0, 0.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "frill_r": {
                "rotation": [
                    (0.00, [0.0, -14.0, 0.0]),
                    (0.45, [0.0, 8.0, 0.0]),
                    (1.10, [0.0, 26.0, 0.0]),
                    (1.65, [0.0, 18.0, 0.0]),
                    (2.40, [0.0, -14.0, 0.0]),
                ]
            },
            "frill_l": {
                "rotation": [
                    (0.00, [0.0, 14.0, 0.0]),
                    (0.45, [0.0, -8.0, 0.0]),
                    (1.10, [0.0, -26.0, 0.0]),
                    (1.65, [0.0, -18.0, 0.0]),
                    (2.40, [0.0, 14.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Lab Registry & Unified Export / Audit / Macro-Render Runner
# ---------------------------------------------------------------------------


LAB_1_HEADS: Tuple[AnatomyAssetSpec, ...] = (
    AnatomyAssetSpec(
        name="head_01_anime_valkyrie",
        lab_id="v91_heads_lab",
        builder=build_head_01_anime_valkyrie,
        focus_bones=("head", "neck"),
        anim_clip="idle",
        backdrop="auto",
        description="Porcelain anime valkyrie portrait with parted pale-gold bangs, ponytail, and winged sapphire circlet.",
    ),
    AnatomyAssetSpec(
        name="head_02_samurai_ronin",
        lab_id="v91_heads_lab",
        builder=build_head_02_samurai_ronin,
        focus_bones=("head", "neck"),
        anim_clip="idle",
        backdrop="auto",
        description="Sculpted samurai warrior with lacquered obsidian kabuto, gold crescent maedate, and layered shikoro.",
    ),
    AnatomyAssetSpec(
        name="head_03_kitsune_spirit_fox",
        lab_id="v91_heads_lab",
        builder=build_head_03_kitsune_spirit_fox,
        focus_bones=("head", "neck"),
        anim_clip="idle",
        backdrop="auto",
        description="Snow-white shrine kitsune spirit fox with flush muzzle, hinged jaw, cheek fur tufts, and crimson-tipped ears.",
    ),
    AnatomyAssetSpec(
        name="head_04_imperial_dragon",
        lab_id="v91_heads_lab",
        builder=build_head_04_imperial_dragon,
        focus_bones=("head", "neck"),
        anim_clip="roar",
        backdrop="auto",
        description="Axial imperial dragon with glowing golden eyes, flush snout, toothy roaring jaw, ivory horns, and jade frills.",
    ),
)

ANATOMY_LABS: Dict[str, Tuple[AnatomyAssetSpec, ...]] = {
    "v91_heads_lab": LAB_1_HEADS,
}


def export_bbmodel_and_textures(
    bbmodel: Mapping[str, Any],
    out_dir: Union[str, Path],
    stem: str,
) -> Dict[str, Optional[str]]:
    """Write .bbmodel plus extracted diffuse .png and optional emissive _e.png."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    bb_path = dest / f"{stem}.bbmodel"
    bb_path.write_text(json.dumps(bbmodel, indent=2), encoding="utf-8")

    diffuse_path: Optional[str] = None
    emissive_path: Optional[str] = None
    for idx, tex in enumerate(bbmodel.get("textures") or []):
        if not isinstance(tex, Mapping):
            continue
        src = str(tex.get("source") or "")
        if "base64," not in src:
            continue
        raw = base64.b64decode(src.split("base64,", 1)[1])
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        rmode = str(tex.get("render_mode") or "").lower()
        tname = str(tex.get("name") or "").lower()
        if rmode == "emissive" or tname.endswith("_e.png"):
            ep = dest / f"{stem}_e.png"
            img.save(ep, format="PNG", optimize=True)
            emissive_path = str(ep)
        elif idx == 0 or diffuse_path is None:
            dp = dest / f"{stem}.png"
            img.save(dp, format="PNG", optimize=True)
            diffuse_path = str(dp)

    if emissive_path is None:
        stale_em = dest / f"{stem}_e.png"
        if stale_em.exists():
            stale_em.unlink()

    return {
        "bbmodel": str(bb_path),
        "diffuse_png": diffuse_path,
        "emissive_png": emissive_path,
    }


def evaluate_head_hard_gates(
    clean_audit: Mapping[str, Any],
    obb_audit: Mapping[str, Any],
) -> Dict[str, bool]:
    """Check Lab 1 strict quantitative gates."""
    face_px = clean_audit.get("face_uv_px_min")
    return {
        "zero_cube_jams": int(clean_audit.get("exterior_cube_jam_pairs", 999)) == 0,
        "zero_jam_per_cube": float(clean_audit.get("jam_per_cube", 999.0)) == 0.0,
        "rotated_solid_le_25pct": float(clean_audit.get("rotated_solid_cube_pct", 999.0)) <= 25.0,
        "skin_adj_dl_le_0025": float(clean_audit.get("skin_adj_dl", 999.0)) <= 0.025,
        "skin_border_dl_le_0015": abs(float(clean_audit.get("skin_border_dl", 999.0))) <= 0.015,
        "skin_hf_noise_le_15": float(clean_audit.get("skin_hf_noise_e4", 999.0)) <= 15.0,
        "face_uv_px_ge_24": face_px is not None and int(face_px) >= 24,
        "clean_skin_score_ge_92": float(clean_audit.get("clean_skin_score", 0.0)) >= 92.0,
        "zero_coplanar_zfights": int(obb_audit.get("coplanar_zfight_pairs", 999)) == 0,
    }


def build_and_render_anatomy_asset(
    spec: AnatomyAssetSpec,
    out_dir: Union[str, Path],
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Build, audit, export, and render macro portrait contact sheet + GIFs for one asset."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    bb = spec.builder()
    clean_audit = oss.audit_clean_topology_and_skin(bb)
    obb_audit = oc.audit_obb_geometry(bb)
    hard_gates = evaluate_head_hard_gates(clean_audit, obb_audit)

    exported = export_bbmodel_and_textures(bb, dest, spec.name)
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
            start_yaw_deg=25.0,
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
            yaw_deg=24.0,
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


def run_anatomy_lab(
    lab_id: str = "v91_heads_lab",
    out_dir: Optional[Union[str, Path]] = None,
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Execute an entire anatomical mastery lab and emit its manifest JSON."""
    if lab_id not in ANATOMY_LABS:
        raise KeyError(f"Unknown anatomy lab: {lab_id!r}. Available: {sorted(ANATOMY_LABS)}")

    target_dir = Path(out_dir) if out_dir is not None else (DEFAULT_TRAINING_ROOT / lab_id)
    target_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    for spec in ANATOMY_LABS[lab_id]:
        results.append(
            build_and_render_anatomy_asset(
                spec,
                target_dir,
                render_size=render_size,
                render_gifs=render_gifs,
                gif_frames=gif_frames,
            )
        )

    manifest_name = "manifest_v91_heads.json" if lab_id == "v91_heads_lab" else f"manifest_{lab_id}.json"
    manifest: Dict[str, Any] = {
        "lab_id": lab_id,
        "asset_count": len(results),
        "all_passed": all(r["all_hard_gates_passed"] for r in results),
        "assets": results,
    }
    manifest_path = target_dir / manifest_name
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OmniFactory Part-by-Part Anatomy Studio (Wave v9.1+)")
    parser.add_argument("--lab", default="v91_heads_lab", choices=sorted(ANATOMY_LABS.keys()))
    parser.add_argument("--out-dir", default=None, help="Override output directory.")
    parser.add_argument("--size", type=int, default=480, help="Panel/GIF resolution in pixels.")
    parser.add_argument("--no-gifs", action="store_true", help="Skip turntable and action GIF export.")
    parser.add_argument("--gif-frames", type=int, default=24, help="Frames per rendered GIF.")
    args = parser.parse_args(argv)

    manifest = run_anatomy_lab(
        lab_id=args.lab,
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
            f"rot={ca['rotated_solid_cube_pct']}% adj_dL={ca['skin_adj_dl']} "
            f"bdr_dL={ca['skin_border_dl']} hf={ca['skin_hf_noise_e4']} "
            f"face_px={ca['face_uv_px_min']} zfight={ob['coplanar_zfight_pairs']}"
        )
    print(f"Manifest saved: {manifest['manifest_path']}")
    return 0 if manifest["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

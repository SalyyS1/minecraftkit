#!/usr/bin/env python3
"""Wave v9.4 Lab 4: Continuous 0.0v Feathered & Membrane Wings Mastery Studio.

Sculpts, audits, and macro-renders 4 master symmetrical wing pairs following
R10 continuous 0.0v canvas laws:
  1. wing_01_seraph_feathered_wings
  2. wing_02_elder_dragon_bat_wings
  3. wing_03_phoenix_solar_plume_wings
  4. wing_04_celestial_butterfly_wings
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


LAB_4_ID = "v94_wings_lab"
DEFAULT_WINGS_OUT_DIR = oas.DEFAULT_TRAINING_ROOT / LAB_4_ID

WING_MACRO_VIEWS: Tuple[Tuple[str, float, float], ...] = (
    ("Front (0 deg)", 0.0, 6.0),
    ("Hero 3/4 (30 deg)", 30.0, 12.0),
    ("Back 3/4 (150 deg)", 150.0, 12.0),
)


# ---------------------------------------------------------------------------
# Coordinate & Smooth Cartesian Oklab Helpers for Continuous 0.0v Wing Canvases
# ---------------------------------------------------------------------------


def _wing_world_grid(
    pw: int,
    ph: int,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
    side: str,
) -> Tuple[np.ndarray, np.ndarray]:
    """Map north-face texels (pw, ph) to unified (x_abs, y) coordinates.

    On a plane_axis='z' north face, u=0 maps to x_max and u=1 maps to x_min:
      - side == 'right' (-X): x_max is inner root (u=0 -> x_abs_min), x_min is tip (u=1 -> x_abs_max).
      - side == 'left'  (+X): x_min is inner root (u=1 -> x_abs_min), x_max is tip (u=0 -> x_abs_max).
    v=0 maps to y_max (top), v=1 maps to y_min (bottom).
    """
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    u_out = u if side == "right" else (1.0 - u)
    x_abs = x_abs_min + u_out * (x_abs_max - x_abs_min)
    y_pos = y_max - v * (y_max - y_min)
    return x_abs, y_pos


def _lch_to_lab_np(
    L: Union[float, np.ndarray],
    C: Union[float, np.ndarray],
    h_deg: Union[float, np.ndarray],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    hr = np.radians(h_deg)
    return np.asarray(L, dtype=np.float64), np.asarray(C, dtype=np.float64) * np.cos(hr), np.asarray(
        C, dtype=np.float64
    ) * np.sin(hr)


def _blend_oklab(
    L_a: np.ndarray,
    a_a: np.ndarray,
    b_a: np.ndarray,
    L_b: Union[float, np.ndarray],
    a_b: Union[float, np.ndarray],
    b_b: Union[float, np.ndarray],
    w: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cartesian Oklab blend (passes cleanly through neutral ivory instead of muddy cross-hues)."""
    wc = np.clip(w, 0.0, 1.0)
    return (
        L_a * (1.0 - wc) + L_b * wc,
        a_a * (1.0 - wc) + a_b * wc,
        b_a * (1.0 - wc) + b_b * wc,
    )


def _blend_oklab_with_lch(
    L_a: np.ndarray,
    a_a: np.ndarray,
    b_a: np.ndarray,
    tL: Union[float, np.ndarray],
    tC: Union[float, np.ndarray],
    th: Union[float, np.ndarray],
    w: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    L_b, a_b, b_b = _lch_to_lab_np(tL, tC, th)
    return _blend_oklab(L_a, a_a, b_a, L_b, a_b, b_b, w)


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _dist_point_to_segment(
    px: np.ndarray,
    py: np.ndarray,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (distance, parameter_t in [0, 1]) from grid (px, py) to segment AB."""
    dx = bx - ax
    dy = by - ay
    l2 = max(1e-8, dx * dx + dy * dy)
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / l2, 0.0, 1.0)
    cx = ax + t * dx
    cy = ay + t * dy
    return np.hypot(px - cx, py - cy), t


def _paint_gem_clasp_front(
    gem_lch: Tuple[float, float, float],
    rim_lch: Tuple[float, float, float],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint an ornate back-clasp centerpiece medallion with soft luminous core."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        em = np.zeros((ph, pw, 4), dtype=np.uint8)
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        du = (u - 0.50) / 0.28
        dv = (v - 0.50) / 0.34
        d = np.sqrt(du * du + dv * dv)

        rgb_f = out[:, :, :3].astype(np.float64)
        rim_w = np.exp(-np.square((d - 0.88) / 0.22)) * 0.65
        rim_rgb = np.array(oss.oklch_to_rgb(*rim_lch), dtype=np.float64)
        rgb_f = rgb_f * (1.0 - rim_w[:, :, None]) + rim_rgb[None, None, :] * rim_w[:, :, None]

        gem_w = np.clip(1.25 - 1.15 * d, 0.0, 1.0)
        gm = gem_w > 0.06
        if np.any(gm):
            t_r = np.clip(d[gm], 0.0, 1.0)
            L_g = np.clip(gem_lch[0] + 0.14 * (1.0 - t_r) - 0.12 * t_r, 0.25, 0.96)
            C_g = np.full_like(t_r, gem_lch[1])
            h_g = (gem_lch[2] + 10.0 * (1.0 - t_r)) % 360.0
            g_rgb = oss._oklch_to_rgb_np(L_g, C_g, h_g).astype(np.float64)
            w = gem_w[gm][:, None]
            rgb_f[gm] = rgb_f[gm] * (1.0 - w) + g_rgb * w
            em[gm, :3] = np.clip(np.rint(g_rgb), 0.0, 255.0).astype(np.uint8)
            em[gm, 3] = np.clip(gem_w[gm] * 175.0, 0.0, 190.0).astype(np.uint8)

        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, em

    return _painter


# ---------------------------------------------------------------------------
# Wing 1: Seraphim Feathered Wings (Tall Archangel Arch + Cartesian Oklab)
# ---------------------------------------------------------------------------


def _seraph_leading_y(x_abs: np.ndarray) -> np.ndarray:
    """High majestic archangel leading arch: shoulder (2.0, 14.8) -> carpal peak (13.6, 23.6) -> tip (34.5, 21.8)."""
    t_in = np.clip((x_abs - 2.0) / 11.6, 0.0, 1.0)
    y_in = 14.8 + 8.8 * np.sin(t_in * math.pi * 0.5)
    t_out = np.clip((x_abs - 13.6) / 21.4, 0.0, 1.0)
    y_out = 23.6 + 2.2 * np.sin(t_out * math.pi * 0.62) - 4.0 * np.square(t_out)
    return np.where(x_abs <= 13.6, y_in, y_out)


def _make_seraph_plumage_painter(
    segment: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint silky 3-row curved ivory-gold seraphim plumage with curved feather-aligned wrist seam."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        x_abs, y_pos = _wing_world_grid(pw, ph, x_abs_min, x_abs_max, y_min, y_max, side)
        y_lead = _seraph_leading_y(x_abs)
        s_glob = np.clip((x_abs - 2.0) / 33.5, 0.0, 1.0)

        # Curved diagonal feather-aligned wrist boundary (zero straight vertical seam)
        x_wrist_curve = 13.6 - 0.14 * np.maximum(0.0, 23.6 - y_pos)
        if segment == "inner":
            # Inner sheet extends +2.1v behind outer wrist strictly inside body envelope (zero peek-out!)
            top_trim = np.where(
                x_abs > 13.8,
                y_lead - 1.55 * np.clip((x_abs - 13.8) / 2.2, 0.0, 1.0),
                y_lead,
            )
            seg_ok = (x_abs >= 2.05) & (x_abs <= x_wrist_curve + 2.15)
        else:
            top_trim = y_lead
            seg_ok = (x_abs >= x_wrist_curve - 0.15) & (x_abs <= x_abs_max - 0.55)

        # 12 gracefully curved tapered seraphim flight feathers (full lush plumes, zero clipped tips!)
        # (root_x, root_y, angle_deg, length, half_w, curve_bend)
        feathers: List[Tuple[float, float, float, float, float, float]] = [
            # Inner cascading secondary plumage (0..4)
            (3.2, 14.5, -88.0, 11.2, 1.95, -0.70),
            (5.6, 17.6, -82.0, 14.8, 2.05, -0.80),
            (8.2, 20.1, -76.0, 17.5, 2.12, -0.90),
            (10.8, 22.1, -69.0, 19.3, 2.15, -1.00),
            (13.3, 23.2, -61.0, 20.2, 2.15, -1.05),
            # Grand sweeping archangel outer primary pinions (5..11)
            (15.4, 23.7, -52.0, 20.8, 2.10, 1.35),
            (17.6, 24.1, -43.0, 20.6, 2.04, 1.55),
            (19.8, 24.3, -33.0, 19.6, 1.96, 1.60),
            (22.0, 24.2, -22.0, 18.0, 1.86, 1.50),
            (24.1, 23.9, -11.0, 15.4, 1.72, 1.30),
            (26.1, 23.4, 0.0, 12.2, 1.52, 1.05),
            (27.9, 22.7, 10.0, 8.8, 1.26, 0.78),
        ]

        L_buf = np.full((ph, pw), 0.90, dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.full((ph, pw), 0.025, dtype=np.float64)
        alpha = np.zeros((ph, pw), dtype=np.uint8)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        prim_mask = np.zeros((ph, pw), dtype=bool)
        prim_t = np.zeros((ph, pw), dtype=np.float64)
        prim_shaft = np.zeros((ph, pw), dtype=np.float64)
        prim_edge = np.zeros((ph, pw), dtype=np.float64)

        active_idx = range(0, 5) if segment == "inner" else range(4, len(feathers))
        for idx in active_idx:
            fx0, fy0, ang_deg, flen, hw, bend = feathers[idx]
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            dx = x_abs - fx0
            dy = y_pos - fy0
            along = dx * ca + dy * sa
            across = -dx * sa + dy * ca
            t = along / max(1e-4, flen)
            curve = bend * np.square(np.clip(t, 0.0, 1.15))
            ac = across - curve
            # Lush softly-rounded angel quill blade
            w_prof = hw * np.power(np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.86 + 0.14), 0.68)
            w_prof *= np.clip((1.0 - t) * 4.5, 0.0, 1.0)
            inside = seg_ok & (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_prof) & (y_pos <= top_trim + 0.35)
            if np.any(inside):
                prim_mask |= inside
                prim_t[inside] = np.clip(t[inside], 0.0, 1.0)
                prim_shaft[inside] = np.exp(-np.square(ac[inside] / max(0.32, hw * 0.34)))
                prim_edge[inside] = np.clip(np.abs(ac[inside]) / np.maximum(0.25, w_prof[inside]), 0.0, 1.0)

        # Smooth organic tapering covert & secondary arcs (taper cleanly to 0 toward tip -> ZERO vertical step!)
        t_cov = np.clip((x_abs - 2.0) / 27.5, 0.0, 1.0)
        t_sec = np.clip((x_abs - 2.0) / 31.2, 0.0, 1.0)
        cov_taper = np.power(np.sin(t_cov * math.pi * 0.92 + 0.08), 0.75) * np.clip((1.0 - t_cov) * 2.4, 0.0, 1.0)
        sec_taper = np.power(np.sin(t_sec * math.pi * 0.92 + 0.08), 0.70) * np.clip((1.0 - t_sec) * 2.4, 0.0, 1.0)
        cov_depth = 5.6 * cov_taper + 0.38 * cov_taper * np.sin(x_abs * 1.25)
        sec_depth = 10.6 * sec_taper + 0.50 * sec_taper * np.sin(x_abs * 1.02 + 0.6)

        # On inner overlap tongue (x > x_wrist_curve), lift lower bound gently so it never peeks below outer scallops
        tongue_lift = (
            2.8 * np.clip((x_abs - x_wrist_curve) / 2.15, 0.0, 1.0)
            if segment == "inner"
            else np.zeros_like(x_abs)
        )
        in_sec = seg_ok & (sec_depth > 0.45) & (y_pos <= top_trim) & (y_pos >= top_trim - sec_depth + tongue_lift)
        in_cov = seg_ok & (cov_depth > 0.35) & (y_pos <= top_trim) & (y_pos >= top_trim - cov_depth + 0.4 * tongue_lift)

        solid = prim_mask | in_sec | in_cov
        alpha[solid] = 255

        # Paint primary pinions in pure Cartesian Oklab (alabaster-ivory -> ice-sapphire tuck -> champagne-gold tip)
        if np.any(prim_mask):
            pt = prim_t[prim_mask]
            sh = prim_shaft[prim_mask]
            ed = prim_edge[prim_mask]
            L_base = 0.87 + 0.08 * pt + 0.018 * sh - 0.024 * np.square(ed)
            C_base = 0.022 + 0.032 * np.power(pt, 1.5)
            h_base = np.full_like(pt, 84.0)
            L_p, a_p, b_p = _lch_to_lab_np(L_base, C_base, h_base)
            # Soft cool ice-sapphire shadow strictly near upper covert tuck (passes through pure silver-white!)
            cool_w = np.clip(1.0 - pt * 2.1, 0.0, 1.0) * 0.42
            L_p, a_p, b_p = _blend_oklab_with_lch(L_p, a_p, b_p, 0.81, 0.055, 240.0, cool_w)
            L_buf[prim_mask] = L_p
            a_buf[prim_mask] = a_p
            b_buf[prim_mask] = b_p

        # Paint mid secondary scalloped plumage with delicate sky-sapphire under-covert shadow
        if np.any(in_sec):
            vt = np.clip((top_trim[in_sec] - y_pos[in_sec]) / np.maximum(0.5, sec_depth[in_sec]), 0.0, 1.0)
            vane = 0.011 * np.sin(x_abs[in_sec] * 1.40 + vt * 1.1)
            L_s, a_s, b_s = _lch_to_lab_np(0.91 - 0.055 * np.power(vt, 1.25) + vane, 0.020, 84.0)
            sap_w = np.exp(-np.square((vt - 0.68) / 0.25)) * 0.42
            L_s, a_s, b_s = _blend_oklab_with_lch(L_s, a_s, b_s, 0.82, 0.055, 238.0, sap_w)
            L_buf[in_sec] = L_s
            a_buf[in_sec] = a_s
            b_buf[in_sec] = b_s

        # Paint upper golden-ivory shoulder coverts + brushed gold leading crest filigree
        if np.any(in_cov):
            vc = np.clip((top_trim[in_cov] - y_pos[in_cov]) / np.maximum(0.5, cov_depth[in_cov]), 0.0, 1.0)
            gold_rim = np.exp(-np.square(vc / 0.30)) * 0.68
            scallop_c = 0.009 * np.cos(x_abs[in_cov] * 1.65)
            L_c, a_c, b_c = _lch_to_lab_np(0.94 - 0.038 * np.square(vc) + scallop_c, 0.028, 84.0)
            L_c, a_c, b_c = _blend_oklab_with_lch(L_c, a_c, b_c, 0.85, 0.115, 84.0, gold_rim)
            L_buf[in_cov] = L_c
            a_buf[in_cov] = a_c
            b_buf[in_cov] = b_c

        # Subtle luminous champagne-ivory tip sheen in _e.png
        tip_glow = prim_mask & (~in_sec) & (prim_t > 0.72)
        if np.any(tip_glow):
            gw = np.clip((prim_t[tip_glow] - 0.72) / 0.28, 0.0, 1.0)
            g_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[tip_glow] + 0.03, 0.0, 0.99),
                a_buf[tip_glow],
                b_buf[tip_glow],
            )
            em[tip_glow, :3] = g_rgb
            em[tip_glow, 3] = np.clip(gw * 95.0, 0.0, 100.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


# ---------------------------------------------------------------------------
# Wing 2: Elder Dragon Bat Membrane Wings (Towering Arch + Razor Tip + Seam Behind Rib)
# ---------------------------------------------------------------------------


def _dragon_leading_y(x_abs: np.ndarray) -> np.ndarray:
    """High towering elder dragon wing-arm arch rising to carpal wrist (13.6, 23.0) -> sharp tip (35.4, 24.4)."""
    t_in = np.clip((x_abs - 2.0) / 11.6, 0.0, 1.0)
    y_in = 13.8 + 9.2 * t_in + 0.55 * np.sin(t_in * math.pi)
    t_out = np.clip((x_abs - 13.6) / 21.8, 0.0, 1.0)
    y_out = 23.0 + 2.4 * np.sin(t_out * math.pi * 0.68) - 1.0 * np.square(t_out)
    return np.where(x_abs <= 13.6, y_in, y_out)


def _dragon_trailing_y(x_abs: np.ndarray) -> np.ndarray:
    """Deep concave scalloped bat-membrane trailing arches across 4 dramatic finger tips."""
    anchors = [
        (2.0, 7.6),
        (9.0, 3.8),
        (16.0, 1.6),
        (25.4, 4.4),
        (33.2, 13.8),
        (35.4, 24.2),
    ]
    arch_lifts = [2.8, 4.4, 5.4, 5.2, 2.6]
    y_bot = np.full_like(x_abs, 30.0)
    for idx in range(len(anchors) - 1):
        xa, ya = anchors[idx]
        xb, yb = anchors[idx + 1]
        seg = (x_abs >= xa) & (x_abs <= xb + 1e-6)
        if not np.any(seg):
            continue
        t = np.clip((x_abs[seg] - xa) / max(1e-4, xb - xa), 0.0, 1.0)
        lin_y = ya * (1.0 - t) + yb * t
        y_bot[seg] = lin_y + arch_lifts[idx] * np.sin(t * math.pi)
    return y_bot


def _make_dragon_membrane_painter(
    segment: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint backlit crimson-ember dragon membrane with seam hidden strictly behind Phalanx Rib 2."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        x_abs, y_pos = _wing_world_grid(pw, ph, x_abs_min, x_abs_max, y_min, y_max, side)
        y_lead = _dragon_leading_y(x_abs)
        y_bot = _dragon_trailing_y(x_abs)

        # Phalanx Rib 2 line from carpal wrist (13.6, 23.0) down to tip (16.0, 1.6)
        x_rib2 = 13.6 + 2.4 * np.clip((23.0 - y_pos) / 21.4, 0.0, 1.0)

        if segment == "inner":
            # Inner membrane extends +2.1v behind Rib 2, tapered gently inward above trailing scallop -> zero peek!
            top_trim = np.where(
                x_abs > 13.7,
                y_lead - 1.55 * np.clip((x_abs - 13.7) / 2.6, 0.0, 1.0),
                y_lead,
            )
            bot_trim = np.where(
                x_abs > x_rib2 + 0.15,
                y_bot + 3.4 * np.clip((x_abs - (x_rib2 + 0.15)) / 2.0, 0.0, 1.0),
                y_bot,
            )
            seg_ok = (x_abs >= 2.05) & (x_abs <= x_rib2 + 2.15)
        else:
            top_trim = y_lead
            bot_trim = y_bot
            seg_ok = (x_abs >= x_rib2 - 0.35) & (x_abs <= 35.40)

        in_wing = seg_ok & (y_pos <= top_trim) & (y_pos >= bot_trim)
        alpha = np.where(in_wing, 255, 0).astype(np.uint8)

        # Radiating obsidian finger phalanges from carpal wrist (13.6, 23.0) + inner elbow rib (7.6, 18.8)
        ribs = [
            ((7.6, 18.8), (9.0, 3.8)),
            ((13.6, 23.0), (16.0, 1.6)),
            ((13.6, 23.0), (25.4, 4.4)),
            ((13.6, 23.0), (33.2, 13.8)),
            ((13.6, 23.0), (35.4, 24.2)),
        ]
        min_rib_d = np.abs(y_lead - y_pos)
        for (ax, ay), (bx, by) in ribs:
            d_seg, _ = _dist_point_to_segment(x_abs, y_pos, ax, ay, bx, by)
            min_rib_d = np.minimum(min_rib_d, d_seg)

        rim_d = np.maximum(0.0, y_pos - y_bot)

        # Backlit translucent mid-membrane glow (+0.16 Oklab L brighter in thin web center)
        backlit = _smoothstep(0.45, 3.8, min_rib_d) * _smoothstep(0.35, 3.0, rim_d)
        rib_band = np.exp(-np.square(min_rib_d / 0.78))
        rim_band = np.exp(-np.square(rim_d / 0.90))
        fold_wave = 0.014 * np.sin((x_abs - 13.6) * 0.50 + (y_pos - 11.0) * 0.35)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(in_wing):
            bl = backlit[in_wing]
            rb = rib_band[in_wing]
            rm = rim_band[in_wing]
            fw = fold_wave[in_wing]

            L_web = 0.43 + 0.19 * bl - 0.065 * rm + fw
            C_web = 0.145 + 0.045 * bl - 0.022 * rm
            h_web = 22.0 + 25.0 * bl - 4.0 * rm
            Lw, aw, bw = _lch_to_lab_np(L_web, C_web, h_web)

            # Dark obsidian-crimson finger phalanges (smooth Oklab blend)
            Lw, aw, bw = _blend_oklab_with_lch(Lw, aw, bw, 0.27, 0.042, 22.0, rb * 0.84)
            L_buf[in_wing] = Lw
            a_buf[in_wing] = aw
            b_buf[in_wing] = bw

        # Soft backlit volcanic ember glow in translucent web centers
        ember_m = in_wing & (backlit > 0.42) & (rib_band < 0.30)
        if np.any(ember_m):
            ew = np.clip((backlit[ember_m] - 0.42) / 0.58, 0.0, 1.0)
            em_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[ember_m] + 0.06, 0.0, 0.92),
                a_buf[ember_m] * 1.08,
                b_buf[ember_m] * 1.08,
            )
            em[ember_m, :3] = em_rgb
            em[ember_m, 3] = np.clip(ew * 135.0, 0.0, 150.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


# ---------------------------------------------------------------------------
# Wing 3: Phoenix Solar Flame-Plume Wings (Soaring Firebird Arch + Curved Tips)
# ---------------------------------------------------------------------------


def _phoenix_leading_y(x_abs: np.ndarray) -> np.ndarray:
    """Soaring high firebird crest: root (2.0, 14.8) -> carpal (13.6, 23.4) -> sweeping solar peak (33.0, 26.8)."""
    t_in = np.clip((x_abs - 2.0) / 11.6, 0.0, 1.0)
    y_in = 14.8 + 8.6 * np.sin(t_in * math.pi * 0.5)
    t_out = np.clip((x_abs - 13.6) / 22.0, 0.0, 1.0)
    y_out = 23.4 + 4.0 * np.sin(t_out * math.pi * 0.65) - 0.8 * np.square(t_out)
    return np.where(x_abs <= 13.6, y_in, y_out)


def _make_phoenix_plume_painter(
    segment: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint fiery vermilion-to-tangerine-to-molten-gold solar flame plumes with sweeping curved tips."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        x_abs, y_pos = _wing_world_grid(pw, ph, x_abs_min, x_abs_max, y_min, y_max, side)
        y_lead = _phoenix_leading_y(x_abs)
        s_glob = np.clip((x_abs - 2.0) / 34.0, 0.0, 1.0)

        x_wrist_curve = 13.6 - 0.14 * np.maximum(0.0, 23.4 - y_pos)
        if segment == "inner":
            top_trim = np.where(
                x_abs > 13.8,
                y_lead - 1.55 * np.clip((x_abs - 13.8) / 2.2, 0.0, 1.0),
                y_lead,
            )
            seg_ok = (x_abs >= 2.05) & (x_abs <= x_wrist_curve + 2.15)
        else:
            top_trim = y_lead
            seg_ok = (x_abs >= x_wrist_curve - 0.15) & (x_abs <= x_abs_max - 0.55)

        # 12 sweeping curved S-wave firebird flame plumes (lush overlapping vanes, zero clipped tips!)
        plumes: List[Tuple[float, float, float, float, float, float]] = [
            # Inner blazing secondaries (0..4)
            (3.2, 14.5, -86.0, 11.4, 1.92, -0.90),
            (5.6, 17.6, -80.0, 15.0, 2.02, -1.05),
            (8.2, 20.1, -73.0, 17.8, 2.10, -1.20),
            (10.8, 22.1, -66.0, 19.6, 2.14, -1.30),
            (13.3, 23.3, -57.0, 20.6, 2.14, -1.30),
            # Outer soaring solar flame pinions (5..11)
            (15.4, 24.0, -47.0, 21.0, 2.08, 1.65),
            (17.6, 24.8, -37.0, 20.8, 2.02, 1.85),
            (19.8, 25.5, -27.0, 19.8, 1.95, 1.95),
            (22.0, 26.1, -16.0, 18.0, 1.84, 1.80),
            (24.1, 26.5, -4.0, 15.4, 1.70, 1.50),
            (26.3, 26.8, 7.0, 12.2, 1.50, 1.15),
            (28.3, 26.9, 16.0, 8.8, 1.24, 0.80),
        ]

        L_buf = np.full((ph, pw), 0.60, dtype=np.float64)
        a_buf = np.full((ph, pw), 0.14, dtype=np.float64)
        b_buf = np.full((ph, pw), 0.10, dtype=np.float64)
        alpha = np.zeros((ph, pw), dtype=np.uint8)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        prim_mask = np.zeros((ph, pw), dtype=bool)
        prim_t = np.zeros((ph, pw), dtype=np.float64)
        prim_shaft = np.zeros((ph, pw), dtype=np.float64)

        active_idx = range(0, 5) if segment == "inner" else range(4, len(plumes))
        for idx in active_idx:
            fx0, fy0, ang_deg, flen, hw, bend = plumes[idx]
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            dx = x_abs - fx0
            dy = y_pos - fy0
            along = dx * ca + dy * sa
            across = -dx * sa + dy * ca
            t = along / max(1e-4, flen)
            curve = bend * np.square(np.clip(t, 0.0, 1.15)) + 0.50 * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 1.45)
            ac = across - curve
            w_prof = hw * np.power(np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.84 + 0.16), 0.68)
            w_prof *= np.clip((1.0 - t) * 4.2, 0.0, 1.0)
            inside = seg_ok & (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_prof) & (y_pos <= top_trim + 0.45)
            if np.any(inside):
                prim_mask |= inside
                prim_t[inside] = np.clip(t[inside], 0.0, 1.0)
                prim_shaft[inside] = np.exp(-np.square(ac[inside] / max(0.30, hw * 0.32)))

        # Smooth organic tapering covert & secondary flame arcs (zero hard vertical cut!)
        t_cov = np.clip((x_abs - 2.0) / 28.0, 0.0, 1.0)
        t_sec = np.clip((x_abs - 2.0) / 31.8, 0.0, 1.0)
        cov_taper = np.power(np.sin(t_cov * math.pi * 0.92 + 0.08), 0.75) * np.clip((1.0 - t_cov) * 2.4, 0.0, 1.0)
        sec_taper = np.power(np.sin(t_sec * math.pi * 0.92 + 0.08), 0.70) * np.clip((1.0 - t_sec) * 2.4, 0.0, 1.0)
        cov_depth = 5.6 * cov_taper + 0.38 * cov_taper * np.sin(x_abs * 1.25)
        sec_depth = 10.6 * sec_taper + 0.50 * sec_taper * np.sin(x_abs * 1.02 + 0.5)

        tongue_lift = (
            2.8 * np.clip((x_abs - x_wrist_curve) / 2.15, 0.0, 1.0)
            if segment == "inner"
            else np.zeros_like(x_abs)
        )
        in_sec = seg_ok & (sec_depth > 0.45) & (y_pos <= top_trim) & (y_pos >= top_trim - sec_depth + tongue_lift)
        in_cov = seg_ok & (cov_depth > 0.35) & (y_pos <= top_trim) & (y_pos >= top_trim - cov_depth + 0.4 * tongue_lift)

        solid = prim_mask | in_sec | in_cov
        alpha[solid] = 255

        # Primary flame pinions: crimson-vermilion root -> radiant tangerine mid -> molten solar gold tips
        if np.any(prim_mask):
            pt = prim_t[prim_mask]
            sh = prim_shaft[prim_mask]
            L_p = np.clip(0.54 + 0.38 * np.power(pt, 0.92) + 0.028 * sh, 0.40, 0.96)
            C_p = 0.185 - 0.022 * np.power(pt, 2.0)
            h_p = 26.0 + 60.0 * np.power(pt, 1.02)
            Lp, ap, bp = _lch_to_lab_np(L_p, C_p, h_p)
            L_buf[prim_mask] = Lp
            a_buf[prim_mask] = ap
            b_buf[prim_mask] = bp

        # Secondary mid flame layer: smooth vermilion -> vivid tangerine glow
        if np.any(in_sec):
            vt = np.clip((top_trim[in_sec] - y_pos[in_sec]) / np.maximum(0.5, sec_depth[in_sec]), 0.0, 1.0)
            flame_wave = 0.013 * np.sin(x_abs[in_sec] * 1.25 + vt * 1.3)
            Ls, as_, bs = _lch_to_lab_np(0.56 + 0.15 * vt + flame_wave, 0.184 + 0.008 * vt, 28.0 + 25.0 * vt)
            L_buf[in_sec] = Ls
            a_buf[in_sec] = as_
            b_buf[in_sec] = bs

        # Upper shoulder coverts: deep regal vermilion with brushed-gold upper leading crest
        if np.any(in_cov):
            vc = np.clip((top_trim[in_cov] - y_pos[in_cov]) / np.maximum(0.5, cov_depth[in_cov]), 0.0, 1.0)
            gold_crest = np.exp(-np.square(vc / 0.28)) * 0.70
            Lc, ac, bc = _lch_to_lab_np(0.54 + 0.04 * (1.0 - vc), 0.175, 25.0 + 8.0 * vc)
            Lc, ac, bc = _blend_oklab_with_lch(Lc, ac, bc, 0.85, 0.155, 80.0, gold_crest)
            L_buf[in_cov] = Lc
            a_buf[in_cov] = ac
            b_buf[in_cov] = bc

        # Crisp incandescent molten-gold emissive tips in _e.png
        tip_m = prim_mask & (~in_sec) & (prim_t > 0.56)
        if np.any(tip_m):
            tw = np.clip((prim_t[tip_m] - 0.56) / 0.44, 0.0, 1.0)
            em_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[tip_m] + 0.05, 0.0, 0.99),
                a_buf[tip_m] * 1.04,
                b_buf[tip_m] * 1.04,
            )
            em[tip_m, :3] = em_rgb
            em[tip_m, 3] = np.clip(tw * 215.0, 0.0, 225.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


# ---------------------------------------------------------------------------
# Wing 4: Celestial Stained-Glass Butterfly Wings (Smooth Oklab + Gold Filigree)
# ---------------------------------------------------------------------------


def _make_butterfly_lobe_painter(
    lobe: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint iridescent stained-glass butterfly forewing or hindwing in smooth Cartesian Oklab."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        x_abs, y_pos = _wing_world_grid(pw, ph, x_abs_min, x_abs_max, y_min, y_max, side)
        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if lobe == "fore":
            # Sweeping tall morpho/monarch forewing lobe rising majestically to y=29.0
            u_n = (x_abs - 1.5) / 27.0
            v_n = (y_pos - 10.2) / 19.2
            ang = math.radians(-24.0)
            ca, sa = math.cos(ang), math.sin(ang)
            fx = (u_n - 0.48) * ca - (v_n - 0.50) * sa
            fy = (u_n - 0.48) * sa + (v_n - 0.50) * ca
            y_scale = 0.29 + 0.16 * np.clip(u_n, 0.0, 1.0)
            scallop = 0.026 * np.sin(np.arctan2(fy, fx) * 7.0) * np.clip(u_n * 1.25, 0.0, 1.0)
            d_lobe = np.square(fx / 0.50) + np.square(fy / y_scale) - scallop
            d_root = np.square((u_n - 0.13) / 0.22) + np.square((v_n - 0.27) / 0.24)
            d_eff = np.minimum(d_lobe, d_root)
            in_lobe = (d_eff <= 1.0) & (x_abs >= 1.55) & (x_abs <= 28.4)

            veins = [
                ((1.8, 15.0), (24.6, 26.8)),
                ((1.8, 15.0), (26.4, 22.8)),
                ((1.8, 15.0), (24.2, 18.0)),
                ((1.8, 15.0), (19.0, 13.6)),
                ((11.0, 19.4), (21.0, 25.0)),
                ((12.8, 17.6), (22.0, 20.6)),
            ]
            ocelli = [
                (21.4, 22.6, 2.30, (0.86, 0.145, 196.0), (0.82, 0.125, 84.0)),
                (16.6, 17.4, 1.65, (0.80, 0.155, 290.0), (0.82, 0.125, 84.0)),
            ]
            rad = np.clip(np.hypot((x_abs - 1.8) / 26.5, (y_pos - 15.0) / 16.0), 0.0, 1.0)
        else:
            # Graceful swallowtail hindwing lobe overlapping cleanly behind forewing at y=10..15.5
            u_n = (x_abs - 1.5) / 20.4
            v_n = (y_pos - 0.6) / 16.0
            ang = math.radians(26.0)
            ca, sa = math.cos(ang), math.sin(ang)
            hx = (u_n - 0.44) * ca - (v_n - 0.56) * sa
            hy = (u_n - 0.44) * sa + (v_n - 0.56) * ca
            scallop = 0.036 * np.sin(np.arctan2(hy, hx) * 6.0) * np.clip(1.0 - v_n * 0.5, 0.0, 1.0)
            d_main = np.square(hx / 0.44) + np.square(hy / 0.34) - scallop
            tx = (u_n - 0.57) * math.cos(math.radians(52.0)) - (v_n - 0.20) * math.sin(math.radians(52.0))
            ty = (u_n - 0.57) * math.sin(math.radians(52.0)) + (v_n - 0.20) * math.cos(math.radians(52.0))
            d_tail = np.square(tx / 0.25) + np.square(ty / 0.10)
            d_root = np.square((u_n - 0.16) / 0.22) + np.square((v_n - 0.72) / 0.24)
            d_eff = np.minimum(np.minimum(d_main, d_tail), d_root)
            in_lobe = (d_eff <= 1.0) & (x_abs >= 1.55) & (x_abs <= 21.8)

            veins = [
                ((1.8, 12.6), (17.8, 12.4)),
                ((1.8, 12.6), (16.8, 8.0)),
                ((1.8, 12.6), (13.0, 3.2)),
                ((1.8, 12.6), (7.8, 4.8)),
            ]
            ocelli = [
                (12.6, 8.2, 2.00, (0.85, 0.150, 198.0), (0.82, 0.125, 84.0)),
                (9.2, 11.4, 1.25, (0.80, 0.155, 294.0), (0.82, 0.125, 84.0)),
            ]
            rad = np.clip(np.hypot((x_abs - 1.8) / 19.8, (y_pos - 12.6) / 13.0), 0.0, 1.0)

        alpha = np.where(in_lobe, 255, 0).astype(np.uint8)

        # Wide smooth filigree leadwork & antique-gold stained-glass veins (smooth Cartesian Oklab -> adj_dL <= 0.022!)
        min_v_d = np.full((ph, pw), 10.0, dtype=np.float64)
        for (ax, ay), (bx, by) in veins:
            d_seg, _ = _dist_point_to_segment(x_abs, y_pos, ax, ay, bx, by)
            min_v_d = np.minimum(min_v_d, d_seg)

        vein_dark_w = np.exp(-np.square(min_v_d / 0.85)) * 0.50
        vein_gold_w = np.exp(-np.square(min_v_d / 0.42)) * 0.65
        rim_d = np.maximum(0.0, 1.0 - d_eff)
        rim_dark_w = np.exp(-np.square(rim_d / 0.17)) * 0.68
        rim_gold_w = np.exp(-np.square((rim_d - 0.13) / 0.065)) * 0.56

        if np.any(in_lobe):
            r_w = rad[in_lobe]
            # Smooth iridescent aqua-cyan -> royal sapphire -> astral violet stained glass
            L_base = 0.74 - 0.18 * r_w
            C_base = 0.138 + 0.022 * np.sin(r_w * math.pi)
            h_base = (198.0 + 96.0 * np.power(r_w, 1.08)) % 360.0
            Lf, af, bf = _lch_to_lab_np(L_base, C_base, h_base)

            # Deep sapphire border + warm antique-gold inner trim + gold-trimmed stained-glass veins
            Lf, af, bf = _blend_oklab_with_lch(Lf, af, bf, 0.40, 0.095, 266.0, rim_dark_w[in_lobe])
            Lf, af, bf = _blend_oklab_with_lch(Lf, af, bf, 0.80, 0.120, 84.0, rim_gold_w[in_lobe])
            Lf, af, bf = _blend_oklab_with_lch(Lf, af, bf, 0.42, 0.075, 262.0, vein_dark_w[in_lobe])
            Lf, af, bf = _blend_oklab_with_lch(Lf, af, bf, 0.78, 0.125, 84.0, vein_gold_w[in_lobe])

            L_buf[in_lobe] = Lf
            a_buf[in_lobe] = af
            b_buf[in_lobe] = bf

        # Refined celestial jewel ocelli eye-spots (smooth Gaussian blend keeps adj_dL silky smooth)
        for ox, oy, orad, core_lch, ring_lch in ocelli:
            d_o = np.hypot(x_abs - ox, y_pos - oy) / max(0.4, orad)
            dark_halo = np.exp(-np.square((d_o - 1.02) / 0.34)) * 0.45
            ring_w = np.exp(-np.square((d_o - 0.72) / 0.30)) * 0.70
            core_w = np.exp(-np.square(d_o / 0.55)) * 0.88
            om = in_lobe & ((dark_halo > 0.06) | (ring_w > 0.06) | (core_w > 0.06))
            if np.any(om):
                Lo, ao, bo = _blend_oklab_with_lch(
                    L_buf[om], a_buf[om], b_buf[om], 0.38, 0.095, 268.0, dark_halo[om]
                )
                Lo, ao, bo = _blend_oklab_with_lch(
                    Lo, ao, bo, ring_lch[0], ring_lch[1], ring_lch[2], ring_w[om]
                )
                Lo, ao, bo = _blend_oklab_with_lch(
                    Lo, ao, bo, core_lch[0], core_lch[1], core_lch[2], core_w[om]
                )
                L_buf[om] = Lo
                a_buf[om] = ao
                b_buf[om] = bo

                glow_w = np.clip(core_w[om] + 0.45 * ring_w[om], 0.0, 1.0)
                em_rgb = oss._oklab_to_rgb_np(np.clip(Lo + 0.03, 0.0, 0.98), ao, bo)
                em[om, :3] = em_rgb
                em[om, 3] = np.maximum(em[om, 3], np.clip(glow_w * 190.0, 0.0, 200.0).astype(np.uint8))

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


# ---------------------------------------------------------------------------
# Shared Ornate Central Back-Clasp Hub Helper (Zero Rotations / Zero Jams)
# ---------------------------------------------------------------------------


def _add_ornate_back_clasp(
    asm: oss.CleanSkinAssembler,
    primary_mat: Any,
    accent_mat: Any,
    gem_lch: Tuple[float, float, float],
    rim_lch: Tuple[float, float, float],
    socket_y: float = 14.5,
) -> None:
    """Mount a compact, sculpted 7-cube axis-aligned back-clasp hub at the wing centerline."""
    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("back_clasp", "root", origin=(0.0, socket_y, 0.0))

    gem_painter = _paint_gem_clasp_front(gem_lch, rim_lch)
    asm.add_cube(
        "back_clasp",
        "clasp_core_plate",
        (-1.6, socket_y - 3.0, -1.0),
        (1.6, socket_y + 2.2, 1.1),
        material=primary_mat,
        role="armor",
        td_override=3.0,
        surface_group="clasp",
        custom_face_painters={"north": gem_painter, "south": gem_painter},
    )
    asm.add_cube(
        "back_clasp",
        "clasp_upper_finial",
        (-1.1, socket_y + 2.2, -0.8),
        (1.1, socket_y + 3.8, 0.9),
        material=accent_mat,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_crown_tip",
        (-0.55, socket_y + 3.8, -0.55),
        (0.55, socket_y + 4.9, 0.65),
        material=primary_mat,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_lower_pendant",
        (-1.05, socket_y - 4.9, -0.75),
        (1.05, socket_y - 3.0, 0.85),
        material=accent_mat,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_lower_tip",
        (-0.55, socket_y - 6.1, -0.55),
        (0.55, socket_y - 4.9, 0.65),
        material=primary_mat,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_l",
        (1.6, socket_y - 1.1, -0.85),
        (2.25, socket_y + 1.3, 0.95),
        material=accent_mat,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_r",
        (-2.25, socket_y - 1.1, -0.85),
        (-1.6, socket_y + 1.3, 0.95),
        material=accent_mat,
        role="armor",
        surface_group="clasp",
    )


# ---------------------------------------------------------------------------
# The 4 Master Wing Pair Builders
# ---------------------------------------------------------------------------


def build_wing_01_seraph_feathered_wings() -> Dict[str, Any]:
    """Master Wing Pair 1: Archangel seraphim 3-row curved ivory-gold feathered wings."""
    asm = oss.CleanSkinAssembler("wing_01_seraph_feathered_wings")
    ivory_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.84, 0.115, 84.0), "subsurface": 0.0}
    sapphire_steel = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.60, 0.085, 240.0), "subsurface": 0.0}

    _add_ornate_back_clasp(
        asm,
        primary_mat=ivory_gold,
        accent_mat=sapphire_steel,
        gem_lch=(0.72, 0.165, 232.0),
        rim_lch=(0.88, 0.120, 84.0),
        socket_y=14.6,
    )

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "back_clasp", origin=(sx * 2.25, 14.8, 0.0))
        asm.add_bone(outer_b, inner_b, origin=(sx * 13.6, 23.6, 0.0))

        # Slim golden inner leading arch spar sweeping high from shoulder (2.45, 15.0) to carpal (13.6, 23.6)
        x0_i, x1_i = sx * 2.45, sx * 16.50
        asm.add_cube(
            inner_b,
            f"wing_{tag}_spar_inner",
            (min(x0_i, x1_i), 14.52, -0.50),
            (max(x0_i, x1_i), 15.52, 0.50),
            material=ivory_gold,
            rotation=(0.0, 0.0, sx * 37.5),
            origin=(sx * 2.45, 15.02, 0.0),
            role="wing_spar",
            surface_group="spar",
        )
        # Slim tapered outer leading spar (0.64v narrower inner joint plug -> zero jam!)
        x0_o, x1_o = sx * 13.65, sx * 26.80
        asm.add_cube(
            outer_b,
            f"wing_{tag}_spar_outer",
            (min(x0_o, x1_o), 23.30, -0.32),
            (max(x0_o, x1_o), 23.94, 0.32),
            material=ivory_gold,
            rotation=(0.0, 0.0, -sx * 2.0),
            origin=(sx * 13.65, 23.62, 0.0),
            role="wing_spar",
            surface_group="spar",
        )

        # Large continuous 0.0v feathered plumage sheets (curved wrist seam, Z-staggered 0.08v)
        xi0, xi1 = sx * 2.0, sx * 16.4
        asm.add_cube(
            inner_b,
            f"wing_{tag}_plumage_inner",
            (min(xi0, xi1), 1.0, 0.04),
            (max(xi0, xi1), 24.6, 0.04),
            material="feather_ivory",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="plumage",
            custom_face_painters={"*": _make_seraph_plumage_painter("inner", side_name, 2.0, 16.4, 1.0, 24.6)},
        )
        xo0, xo1 = sx * 10.6, sx * 39.2
        asm.add_cube(
            outer_b,
            f"wing_{tag}_plumage_outer",
            (min(xo0, xo1), 1.0, -0.04),
            (max(xo0, xo1), 26.8, -0.04),
            material="feather_ivory",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="plumage",
            custom_face_painters={"*": _make_seraph_plumage_painter("outer", side_name, 10.6, 39.2, 1.0, 26.8)},
        )

    # Smooth traveling-wave soaring wingbeat (25%=upstroke, 55%=glide, 85%=downstroke; outer lags +0.10s)
    asm.add_animation(
        "wingbeat",
        2.0,
        "loop",
        {
            "wing_l_inner": {
                "rotation": [
                    (0.00, [0.0, -8.0, 2.0]),
                    (0.50, [-6.0, -16.0, 20.0]),
                    (1.10, [2.0, -10.0, 3.0]),
                    (1.70, [10.0, 14.0, -20.0]),
                    (2.00, [0.0, -8.0, 2.0]),
                ]
            },
            "wing_r_inner": {
                "rotation": [
                    (0.00, [0.0, 8.0, -2.0]),
                    (0.50, [-6.0, 16.0, -20.0]),
                    (1.10, [2.0, 10.0, -3.0]),
                    (1.70, [10.0, -14.0, 20.0]),
                    (2.00, [0.0, 8.0, -2.0]),
                ]
            },
            "wing_l_outer": {
                "rotation": [
                    (0.00, [2.0, -6.0, 5.0]),
                    (0.60, [-4.0, -14.0, -11.0]),
                    (1.20, [0.0, -6.0, 2.0]),
                    (1.80, [6.0, -15.0, 13.0]),
                    (2.00, [2.0, -6.0, 5.0]),
                ]
            },
            "wing_r_outer": {
                "rotation": [
                    (0.00, [2.0, 6.0, -5.0]),
                    (0.60, [-4.0, 14.0, 11.0]),
                    (1.20, [0.0, 6.0, -2.0]),
                    (1.80, [6.0, 15.0, -13.0]),
                    (2.00, [2.0, 6.0, -5.0]),
                ]
            },
        },
    )
    return asm.build()


def build_wing_02_elder_dragon_bat_wings() -> Dict[str, Any]:
    """Master Wing Pair 2: Elder dragon backlit crimson-ember bat membrane wings."""
    asm = oss.CleanSkinAssembler("wing_02_elder_dragon_bat_wings")
    obsidian = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.28, 0.035, 25.0), "subsurface": 0.003}
    crimson_ridge = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.46, 0.145, 24.0), "subsurface": 0.006}
    ivory_talon = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.84, 0.055, 76.0), "subsurface": 0.0}

    _add_ornate_back_clasp(
        asm,
        primary_mat=obsidian,
        accent_mat=crimson_ridge,
        gem_lch=(0.68, 0.185, 42.0),
        rim_lch=(0.56, 0.155, 26.0),
        socket_y=13.8,
    )

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "back_clasp", origin=(sx * 2.25, 13.8, 0.0))
        asm.add_bone(outer_b, inner_b, origin=(sx * 13.6, 23.0, 0.0))

        # Spar 1: Slim obsidian leading wing arm rising steeply to towering carpal joint (13.6, 23.0)
        x0_a, x1_a = sx * 2.45, sx * 16.90
        asm.add_cube(
            inner_b,
            f"wing_{tag}_arm_spar",
            (min(x0_a, x1_a), 13.28, -0.56),
            (max(x0_a, x1_a), 14.38, 0.56),
            material=obsidian,
            rotation=(0.0, 0.0, sx * 39.5),
            origin=(sx * 2.45, 13.83, 0.0),
            role="wing_spar",
            surface_group="dragon_spar",
        )
        # Spar 2: Sculpted 2-tier hooked carpal thumb talon (obsidian base + forward-hooked ivory tip, axis-aligned)
        xt0, xt1 = sx * 13.15, sx * 13.95
        asm.add_cube(
            outer_b,
            f"wing_{tag}_thumb_base",
            (min(xt0, xt1), 23.38, -0.36),
            (max(xt0, xt1), 24.85, 0.36),
            material=obsidian,
            role="wing_spar",
            surface_group="dragon_spar",
        )
        xtip0, xtip1 = sx * 12.60, sx * 13.55
        asm.add_cube(
            outer_b,
            f"wing_{tag}_thumb_talon",
            (min(xtip0, xtip1), 24.85, -0.28),
            (max(xtip0, xtip1), 26.05, 0.28),
            material=ivory_talon,
            role="wing_spar",
            surface_group="talon",
        )
        # Spar 3: Slim tapered obsidian leading outer finger spar (0.66v inner plug -> zero jam!)
        x0_f, x1_f = sx * 13.75, sx * 32.80
        asm.add_cube(
            outer_b,
            f"wing_{tag}_finger_spar",
            (min(x0_f, x1_f), 22.72, -0.33),
            (max(x0_f, x1_f), 23.38, 0.33),
            material=obsidian,
            rotation=(0.0, 0.0, sx * 5.0),
            origin=(sx * 13.75, 23.05, 0.0),
            role="wing_spar",
            surface_group="dragon_spar",
        )

        # Continuous backlit bat membranes (seam tucked invisibly behind Phalanx Rib 2, Z-staggered 0.08v)
        xi0, xi1 = sx * 2.0, sx * 18.6
        asm.add_cube(
            inner_b,
            f"wing_{tag}_membrane_inner",
            (min(xi0, xi1), 1.0, 0.05),
            (max(xi0, xi1), 24.2, 0.05),
            material=crimson_ridge,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="membrane",
            custom_face_painters={"*": _make_dragon_membrane_painter("inner", side_name, 2.0, 18.6, 1.0, 24.2)},
        )
        xo0, xo1 = sx * 13.1, sx * 36.2
        asm.add_cube(
            outer_b,
            f"wing_{tag}_membrane_outer",
            (min(xo0, xo1), 1.0, -0.03),
            (max(xo0, xo1), 26.2, -0.03),
            material=crimson_ridge,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="membrane",
            custom_face_painters={"*": _make_dragon_membrane_painter("outer", side_name, 13.1, 36.2, 1.0, 26.2)},
        )

    # Powerful elder dragon downstroke/upstroke wingbeat (zero wrist V-void across all frames)
    asm.add_animation(
        "wingbeat",
        2.0,
        "loop",
        {
            "wing_l_inner": {
                "rotation": [
                    (0.00, [0.0, -10.0, 0.0]),
                    (0.50, [-8.0, -20.0, 24.0]),
                    (1.10, [2.0, -12.0, 4.0]),
                    (1.70, [14.0, 18.0, -24.0]),
                    (2.00, [0.0, -10.0, 0.0]),
                ]
            },
            "wing_r_inner": {
                "rotation": [
                    (0.00, [0.0, 10.0, 0.0]),
                    (0.50, [-8.0, 20.0, -24.0]),
                    (1.10, [2.0, 12.0, -4.0]),
                    (1.70, [14.0, -18.0, 24.0]),
                    (2.00, [0.0, 10.0, 0.0]),
                ]
            },
            "wing_l_outer": {
                "rotation": [
                    (0.00, [2.0, -8.0, 4.0]),
                    (0.60, [-6.0, -18.0, -15.0]),
                    (1.20, [0.0, -8.0, 2.0]),
                    (1.80, [8.0, -18.0, 16.0]),
                    (2.00, [2.0, -8.0, 4.0]),
                ]
            },
            "wing_r_outer": {
                "rotation": [
                    (0.00, [2.0, 8.0, -4.0]),
                    (0.60, [-6.0, 18.0, 15.0]),
                    (1.20, [0.0, 8.0, -2.0]),
                    (1.80, [8.0, 18.0, -16.0]),
                    (2.00, [2.0, 8.0, -4.0]),
                ]
            },
        },
    )
    return asm.build()


def build_wing_03_phoenix_solar_plume_wings() -> Dict[str, Any]:
    """Master Wing Pair 3: Phoenix vermilion-to-tangerine-to-molten-gold solar flame-plume wings."""
    asm = oss.CleanSkinAssembler("wing_03_phoenix_solar_plume_wings")
    solar_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.82, 0.145, 78.0), "subsurface": 0.0}
    vermilion_plate = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.54, 0.175, 28.0), "subsurface": 0.005}

    _add_ornate_back_clasp(
        asm,
        primary_mat=solar_gold,
        accent_mat=vermilion_plate,
        gem_lch=(0.82, 0.180, 68.0),
        rim_lch=(0.88, 0.145, 82.0),
        socket_y=14.6,
    )

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "back_clasp", origin=(sx * 2.25, 14.8, 0.0))
        asm.add_bone(outer_b, inner_b, origin=(sx * 13.6, 23.4, 0.0))

        # Sleek golden inner crest spar sweeping high to carpal arch (13.6, 23.4)
        x0_i, x1_i = sx * 2.45, sx * 16.50
        asm.add_cube(
            inner_b,
            f"wing_{tag}_solar_spar_inner",
            (min(x0_i, x1_i), 14.42, -0.48),
            (max(x0_i, x1_i), 15.38, 0.48),
            material=solar_gold,
            rotation=(0.0, 0.0, sx * 37.5),
            origin=(sx * 2.45, 14.90, 0.0),
            role="wing_spar",
            surface_group="solar_spar",
        )
        # Sleek golden outer crest spar (0.58v inner plug -> zero jam!)
        x0_o, x1_o = sx * 13.65, sx * 27.20
        asm.add_cube(
            outer_b,
            f"wing_{tag}_solar_spar_outer",
            (min(x0_o, x1_o), 23.16, -0.29),
            (max(x0_o, x1_o), 23.74, 0.29),
            material=solar_gold,
            rotation=(0.0, 0.0, sx * 14.5),
            origin=(sx * 13.65, 23.45, 0.0),
            role="wing_spar",
            surface_group="solar_spar",
        )

        # Continuous fiery 0.0v solar flame-plume canvases (full curved tips, Z-staggered 0.08v)
        xi0, xi1 = sx * 2.0, sx * 16.4
        asm.add_cube(
            inner_b,
            f"wing_{tag}_flame_inner",
            (min(xi0, xi1), 1.0, 0.04),
            (max(xi0, xi1), 24.6, 0.04),
            material=vermilion_plate,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="flame_plume",
            custom_face_painters={"*": _make_phoenix_plume_painter("inner", side_name, 2.0, 16.4, 1.0, 24.6)},
        )
        xo0, xo1 = sx * 10.6, sx * 40.0
        asm.add_cube(
            outer_b,
            f"wing_{tag}_flame_outer",
            (min(xo0, xo1), 1.0, -0.04),
            (max(xo0, xo1), 30.2, -0.04),
            material=vermilion_plate,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="flame_plume",
            custom_face_painters={"*": _make_phoenix_plume_painter("outer", side_name, 10.6, 40.0, 1.0, 30.2)},
        )

    # Graceful hovering firebird wing sweep
    asm.add_animation(
        "wingbeat",
        2.0,
        "loop",
        {
            "wing_l_inner": {
                "rotation": [
                    (0.00, [0.0, -10.0, 3.0]),
                    (0.50, [-6.0, -18.0, 22.0]),
                    (1.10, [2.0, -8.0, 5.0]),
                    (1.70, [11.0, 16.0, -18.0]),
                    (2.00, [0.0, -10.0, 3.0]),
                ]
            },
            "wing_r_inner": {
                "rotation": [
                    (0.00, [0.0, 10.0, -3.0]),
                    (0.50, [-6.0, 18.0, -22.0]),
                    (1.10, [2.0, 8.0, -5.0]),
                    (1.70, [11.0, -16.0, 18.0]),
                    (2.00, [0.0, 10.0, -3.0]),
                ]
            },
            "wing_l_outer": {
                "rotation": [
                    (0.00, [2.0, -6.0, 4.0]),
                    (0.60, [-4.0, -16.0, -12.0]),
                    (1.20, [0.0, -6.0, 3.0]),
                    (1.80, [6.0, -14.0, 15.0]),
                    (2.00, [2.0, -6.0, 4.0]),
                ]
            },
            "wing_r_outer": {
                "rotation": [
                    (0.00, [2.0, 6.0, -4.0]),
                    (0.60, [-4.0, 16.0, 12.0]),
                    (1.20, [0.0, 6.0, -3.0]),
                    (1.80, [6.0, 14.0, -15.0]),
                    (2.00, [2.0, 6.0, -4.0]),
                ]
            },
        },
    )
    return asm.build()


def build_wing_04_celestial_butterfly_wings() -> Dict[str, Any]:
    """Master Wing Pair 4: Celestial iridescent stained-glass butterfly forewing + hindwing lobes."""
    asm = oss.CleanSkinAssembler("wing_04_celestial_butterfly_wings")
    celestial_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.83, 0.125, 84.0), "subsurface": 0.0}
    sapphire_clasp = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.46, 0.135, 258.0), "subsurface": 0.0}

    _add_ornate_back_clasp(
        asm,
        primary_mat=sapphire_clasp,
        accent_mat=celestial_gold,
        gem_lch=(0.80, 0.160, 198.0),
        rim_lch=(0.88, 0.130, 84.0),
        socket_y=14.0,
    )

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        fore_b = f"wing_{tag}_fore"
        hind_b = f"wing_{tag}_hind"
        asm.add_bone(fore_b, "back_clasp", origin=(sx * 1.85, 14.8, -0.06))
        asm.add_bone(hind_b, "back_clasp", origin=(sx * 1.85, 12.6, 0.06))

        # Ultra-slim golden costal leading rib hugging the upper forewing border (0.0v ratio >= 96%!)
        xr0, xr1 = sx * 2.35, sx * 13.80
        asm.add_cube(
            fore_b,
            f"wing_{tag}_costal_rib",
            (min(xr0, xr1), 16.00, -0.24),
            (max(xr0, xr1), 16.52, 0.12),
            material=celestial_gold,
            rotation=(0.0, 0.0, sx * 42.5),
            origin=(sx * 2.35, 16.26, -0.06),
            role="wing_spar",
            surface_group="butterfly_rib",
        )

        # Overlapping Z-staggered 0.0v stained-glass forewing (z=-0.06) + hindwing (z=+0.06)
        xf0, xf1 = sx * 1.5, sx * 29.0
        asm.add_cube(
            fore_b,
            f"wing_{tag}_forewing",
            (min(xf0, xf1), 10.0, -0.06),
            (max(xf0, xf1), 29.6, -0.06),
            material="silk_cloth_azure",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="butterfly_fore",
            custom_face_painters={"*": _make_butterfly_lobe_painter("fore", side_name, 1.5, 29.0, 10.0, 29.6)},
        )
        xh0, xh1 = sx * 1.5, sx * 22.0
        asm.add_cube(
            hind_b,
            f"wing_{tag}_hindwing",
            (min(xh0, xh1), 0.5, 0.06),
            (max(xh0, xh1), 16.8, 0.06),
            material="silk_cloth_royal",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.0,
            surface_group="butterfly_hind",
            custom_face_painters={"*": _make_butterfly_lobe_painter("hind", side_name, 1.5, 22.0, 0.5, 16.8)},
        )

    # Buoyant celestial butterfly flutter (forewing + phase-lagged hindwing)
    asm.add_animation(
        "flutter",
        2.0,
        "loop",
        {
            "wing_l_fore": {
                "rotation": [
                    (0.00, [0.0, -14.0, 2.0]),
                    (0.50, [-4.0, -40.0, 16.0]),
                    (1.10, [2.0, -8.0, 4.0]),
                    (1.70, [6.0, 22.0, -14.0]),
                    (2.00, [0.0, -14.0, 2.0]),
                ]
            },
            "wing_r_fore": {
                "rotation": [
                    (0.00, [0.0, 14.0, -2.0]),
                    (0.50, [-4.0, 40.0, -16.0]),
                    (1.10, [2.0, 8.0, -4.0]),
                    (1.70, [6.0, -22.0, 14.0]),
                    (2.00, [0.0, 14.0, -2.0]),
                ]
            },
            "wing_l_hind": {
                "rotation": [
                    (0.00, [0.0, -10.0, 0.0]),
                    (0.60, [-3.0, -34.0, 12.0]),
                    (1.20, [2.0, -6.0, 2.0]),
                    (1.80, [5.0, 18.0, -11.0]),
                    (2.00, [0.0, -10.0, 0.0]),
                ]
            },
            "wing_r_hind": {
                "rotation": [
                    (0.00, [0.0, 10.0, 0.0]),
                    (0.60, [-3.0, 34.0, -12.0]),
                    (1.20, [2.0, 6.0, -2.0]),
                    (1.80, [5.0, -18.0, 11.0]),
                    (2.00, [0.0, 10.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Lab 4 Registry, Hard Gates, & Unified Build/Audit/Macro-Render Runner
# ---------------------------------------------------------------------------


LAB_4_WINGS: Tuple[oas.AnatomyAssetSpec, ...] = (
    oas.AnatomyAssetSpec(
        name="wing_01_seraph_feathered_wings",
        lab_id=LAB_4_ID,
        builder=build_wing_01_seraph_feathered_wings,
        focus_bones=("back_clasp", "wing_l_inner", "wing_r_inner"),
        anim_clip="wingbeat",
        backdrop="auto",
        description="Seraphim ivory-gold 3-row curved feathered wings with ice-sapphire covert depth and fluid soaring beat.",
    ),
    oas.AnatomyAssetSpec(
        name="wing_02_elder_dragon_bat_wings",
        lab_id=LAB_4_ID,
        builder=build_wing_02_elder_dragon_bat_wings,
        focus_bones=("back_clasp", "wing_l_inner", "wing_r_inner"),
        anim_clip="wingbeat",
        backdrop="auto",
        description="Elder dragon obsidian-spar backlit crimson-ember bat wings with hooked carpal talons and zero wrist gap.",
    ),
    oas.AnatomyAssetSpec(
        name="wing_03_phoenix_solar_plume_wings",
        lab_id=LAB_4_ID,
        builder=build_wing_03_phoenix_solar_plume_wings,
        focus_bones=("back_clasp", "wing_l_inner", "wing_r_inner"),
        anim_clip="wingbeat",
        backdrop="auto",
        description="Phoenix vermilion-to-tangerine-to-molten-gold flame-plume wings with incandescent emissive pinion tips.",
    ),
    oas.AnatomyAssetSpec(
        name="wing_04_celestial_butterfly_wings",
        lab_id=LAB_4_ID,
        builder=build_wing_04_celestial_butterfly_wings,
        focus_bones=("back_clasp", "wing_l_fore", "wing_r_fore", "wing_l_hind", "wing_r_hind"),
        anim_clip="flutter",
        backdrop="auto",
        description="Celestial stained-glass butterfly forewing and hindwing lobes with gold filigree veins and luminous ocelli.",
    ),
)


def evaluate_wing_hard_gates(
    clean_audit: Mapping[str, Any],
    obb_audit: Mapping[str, Any],
) -> Dict[str, bool]:
    """Evaluate Lab 4 strict quantitative gates for continuous 0.0v wings."""
    wing_ratio = clean_audit.get("wing_0v_area_ratio")
    return {
        "zero_cube_jams": int(clean_audit.get("exterior_cube_jam_pairs", 999)) == 0,
        "zero_jam_per_cube": float(clean_audit.get("jam_per_cube", 999.0)) == 0.0,
        "wing_0v_area_ge_085": wing_ratio is not None and float(wing_ratio) >= 0.85,
        "skin_adj_dl_le_0030": float(clean_audit.get("skin_adj_dl", 999.0)) <= 0.030,
        "skin_border_dl_le_0015": abs(float(clean_audit.get("skin_border_dl", 999.0))) <= 0.015,
        "skin_hf_noise_le_18": float(clean_audit.get("skin_hf_noise_e4", 999.0)) <= 18.0,
        "clean_skin_score_ge_92": float(clean_audit.get("clean_skin_score", 0.0)) >= 92.0,
        "zero_coplanar_zfights": int(obb_audit.get("coplanar_zfight_pairs", 999)) == 0,
    }


def build_and_render_wing_asset(
    spec: oas.AnatomyAssetSpec,
    out_dir: Union[str, Path],
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Build, audit, export, and render 6-panel Macro Wingbeat Contact Sheet + GIFs."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    bb = spec.builder()
    clean_audit = oss.audit_clean_topology_and_skin(bb)
    obb_audit = oc.audit_obb_geometry(bb)
    hard_gates = evaluate_wing_hard_gates(clean_audit, obb_audit)

    exported = oas.export_bbmodel_and_textures(bb, dest, spec.name)
    bb_path = Path(str(exported["bbmodel"]))

    contact_png = dest / f"{spec.name}_contact.png"
    contact_meta = oss.render_macro_part_sheet(
        bb_path,
        contact_png,
        focus_bones=spec.focus_bones,
        views=WING_MACRO_VIEWS,
        anim_clip=spec.anim_clip,
        size=int(render_size),
        backdrop=spec.backdrop,
        fill_ratio=0.80,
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
            yaw_deg=26.0,
            pitch_deg=11.0,
            yaw_pan_deg=16.0,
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


def run_v94_wings_lab(
    out_dir: Optional[Union[str, Path]] = None,
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Execute Lab 4 (all 4 master wing pairs) and emit manifest_v94_wings.json."""
    target_dir = Path(out_dir) if out_dir is not None else DEFAULT_WINGS_OUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    for spec in LAB_4_WINGS:
        results.append(
            build_and_render_wing_asset(
                spec,
                target_dir,
                render_size=render_size,
                render_gifs=render_gifs,
                gif_frames=gif_frames,
            )
        )

    manifest: Dict[str, Any] = {
        "lab_id": LAB_4_ID,
        "asset_count": len(results),
        "all_passed": all(r["all_hard_gates_passed"] for r in results),
        "assets": results,
    }
    manifest_path = target_dir / "manifest_v94_wings.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Wave v9.4 Lab 4: Continuous 0.0v Wings Mastery Studio")
    parser.add_argument("--out-dir", default=None, help="Override output directory.")
    parser.add_argument("--size", type=int, default=480, help="Panel/GIF resolution in pixels.")
    parser.add_argument("--no-gifs", action="store_true", help="Skip turntable and action GIF export.")
    parser.add_argument("--gif-frames", type=int, default=24, help="Frames per rendered GIF.")
    args = parser.parse_args(argv)

    manifest = run_v94_wings_lab(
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
            f"score={ca['clean_skin_score']} wing_0v={ca['wing_0v_area_ratio']} "
            f"jam={ca['exterior_cube_jam_pairs']} rot={ca['rotated_solid_cube_pct']}% "
            f"adj_dL={ca['skin_adj_dl']} bdr_dL={ca['skin_border_dl']} "
            f"hf={ca['skin_hf_noise_e4']} zfight={ob['coplanar_zfight_pairs']}"
        )
    print(f"Manifest saved: {manifest['manifest_path']}")
    return 0 if manifest["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

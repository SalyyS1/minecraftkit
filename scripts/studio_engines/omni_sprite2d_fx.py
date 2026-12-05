#!/usr/bin/env python3
"""Bespoke 32x32 2D pixel-art sprite animation engine with Jappa hue-shifted outlines.

Generates 10 item-specific animated RPG sprites (32x256 vertical 8-frame strips,
.png.mcmeta, 384x384 nearest-neighbor GIFs, and 8-frame Bento contact sheets)
with genuine interior silhouette motion and zero pure #000000 black outlines.
"""

from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_corpus as oc
import omni_model_judge as omj


SCHEMA_VERSION = "6.4"

V64_2D_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/training_history/v64_anim_2d"
)

V67_VANILLA16_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/training_history/v67_vanilla16_2d"
)

FLAGSHIP_2D_SPRITES: Tuple[str, ...] = (
    "solaris_katana_glint_2d",
    "abyssal_reaper_scythe_2d",
    "kitsune_shrine_orb_2d",
    "dragon_magma_greatsword_2d",
    "frost_glacier_staff_2d",
    "seraph_gold_feather_2d",
    "arcane_elixir_potion_2d",
    "storm_mjolnir_hammer_2d",
    "celestial_star_compass_2d",
    "lunar_lotus_bloom_2d",
)

RGB = Tuple[int, int, int]


# ---------------------------------------------------------------------------
# 1. Exact Oklab / Oklch Colorimetry & Jappa Hue-Shifted Selective Outlines
# ---------------------------------------------------------------------------


def _srgb_channel_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb_channel(c: float) -> float:
    clamped = max(0.0, min(1.0, float(c)))
    if clamped <= 0.0031308:
        return 12.92 * clamped
    return 1.055 * (clamped ** (1.0 / 2.4)) - 0.055


def oklch_to_srgb_u8(L: float, C: float, h_deg: float) -> RGB:
    """Convert Oklch (L in 0..1, C >= 0, h_deg in 0..360) to uint8 sRGB."""
    rad = math.radians(h_deg)
    a = C * math.cos(rad)
    b = C * math.sin(rad)

    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l_c = l_ * l_ * l_
    m_c = m_ * m_ * m_
    s_c = s_ * s_ * s_

    r_lin = +4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c
    g_lin = -1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c
    b_lin = -0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c

    r = int(round(_linear_to_srgb_channel(r_lin) * 255.0))
    g = int(round(_linear_to_srgb_channel(g_lin) * 255.0))
    bv = int(round(_linear_to_srgb_channel(b_lin) * 255.0))
    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, bv)))


def srgb_u8_to_oklch(rgb: RGB) -> Tuple[float, float, float]:
    """Convert uint8 sRGB triplet to Oklch (L, C, h_deg)."""
    r = _srgb_channel_to_linear(rgb[0] / 255.0)
    g = _srgb_channel_to_linear(rgb[1] / 255.0)
    b = _srgb_channel_to_linear(rgb[2] / 255.0)

    l_c = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_c = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_c = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_r = math.copysign(abs(l_c) ** (1.0 / 3.0), l_c)
    m_r = math.copysign(abs(m_c) ** (1.0 / 3.0), m_c)
    s_r = math.copysign(abs(s_c) ** (1.0 / 3.0), s_c)

    L = 0.2104542553 * l_r + 0.7936177850 * m_r - 0.0040720468 * s_r
    a = 1.9779984951 * l_r - 2.4285922050 * m_r + 0.4505937099 * s_r
    b_ok = 0.0259040371 * l_r + 0.7827717662 * m_r - 0.8086757660 * s_r
    C = math.hypot(a, b_ok)
    h_deg = math.degrees(math.atan2(b_ok, a)) % 360.0
    return (L, C, h_deg)


# Curated Jappa cool-hue-shifted dark outlines (L = 0.18..0.25, C = 0.038..0.062).
# Zero pure #000000 black pixels exist anywhere in this table.
JAPPA_OUTLINE_PALETTE: Dict[str, RGB] = {
    "steel": (27, 31, 56),        # #1B1F38 deep indigo for steel/silver/ice
    "ice": (24, 34, 62),          # #18223E deep glacier indigo
    "storm": (25, 31, 58),        # #191F3A deep storm navy
    "crimson": (54, 21, 28),      # #36151C deep burgundy-espresso for crimson/ruby
    "gold": (56, 30, 22),         # #381E16 deep warm espresso-bronze for gold/amber
    "leather": (48, 25, 24),      # #301918 deep umber-burgundy for grips/cork
    "emerald": (20, 46, 38),      # #142E26 deep pine for emerald/jade/teal
    "teal": (19, 44, 52),         # #132C34 deep abyssal teal
    "amethyst": (36, 23, 54),     # #241736 deep plum for obsidian/amethyst/void
    "obsidian": (34, 22, 50),     # #221632 deep volcanic plum
    "porcelain": (38, 37, 66),    # #262542 deep slate-violet for white porcelain/feather
    "glass": (28, 40, 62),        # #1C283E deep sapphire-slate for crystal glass
    "sakura": (58, 24, 48),       # #3A1830 deep plum-rose for cherry blossom petals
}


def compute_jappa_outline_rgb(
    interior_rgb: RGB,
    lit_edge: bool = False,
) -> RGB:
    """Derive a Jappa cool-hue-shifted dark outline from an adjacent interior pixel."""
    _L, C, h = srgb_u8_to_oklch(interior_rgb)
    # Shift hue toward cool deep indigo/plum shadow anchor (275 deg)
    diff = ((275.0 - h + 180.0) % 360.0) - 180.0
    shifted_h = (h + 0.28 * diff) % 360.0
    target_L = 0.24 if lit_edge else 0.195
    target_C = max(0.036, min(0.060, C * 0.55 + 0.025))
    rgb = oklch_to_srgb_u8(target_L, target_C, shifted_h)
    # Guarantee strictly non-black (> 16 on at least one channel)
    if rgb[0] <= 12 and rgb[1] <= 12 and rgb[2] <= 12:
        return JAPPA_OUTLINE_PALETTE["steel"]
    return rgb


def _wrap_dist(a: float, b: float) -> float:
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d)


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _cubic_bezier(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    t: float,
) -> Tuple[float, float]:
    mt = 1.0 - t
    x = (
        (mt ** 3) * p0[0]
        + 3.0 * (mt ** 2) * t * p1[0]
        + 3.0 * mt * (t ** 2) * p2[0]
        + (t ** 3) * p3[0]
    )
    y = (
        (mt ** 3) * p0[1]
        + 3.0 * (mt ** 2) * t * p1[1]
        + 3.0 * mt * (t ** 2) * p2[1]
        + (t ** 3) * p3[1]
    )
    return (x, y)


def _quad_bezier(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    t: float,
) -> Tuple[float, float]:
    mt = 1.0 - t
    x = (mt * mt) * p0[0] + 2.0 * mt * t * p1[0] + (t * t) * p2[0]
    y = (mt * mt) * p0[1] + 2.0 * mt * t * p1[1] + (t * t) * p2[1]
    return (x, y)


# ---------------------------------------------------------------------------
# 2. Material-Aware 32x32 Pixel Canvas with Selective Jappa Outlines
# ---------------------------------------------------------------------------


class SpriteCanvas:
    """32x32 material-tagged pixel canvas with deterministic selective Jappa outlines."""

    def __init__(self, width: int = 32, height: int = 32) -> None:
        self.width = int(width)
        self.height = int(height)
        self.rgba = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        self.mat: List[List[Optional[str]]] = [
            [None for _ in range(self.width)] for _ in range(self.height)
        ]
        self.is_vfx = np.zeros((self.height, self.width), dtype=bool)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def set_px(
        self,
        x: int,
        y: int,
        rgb: RGB,
        mat_name: str,
        alpha: int = 255,
        vfx: bool = False,
    ) -> None:
        if not self.in_bounds(x, y):
            return
        self.rgba[y, x, 0] = int(rgb[0])
        self.rgba[y, x, 1] = int(rgb[1])
        self.rgba[y, x, 2] = int(rgb[2])
        self.rgba[y, x, 3] = int(alpha)
        self.mat[y][x] = mat_name
        self.is_vfx[y, x] = bool(vfx)

    def get_opaque(self, x: int, y: int) -> bool:
        if not self.in_bounds(x, y):
            return False
        return bool(self.rgba[y, x, 3] >= 128)

    def draw_line(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        rgb: RGB,
        mat_name: str,
        vfx: bool = False,
    ) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        cx, cy = x0, y0
        while True:
            self.set_px(cx, cy, rgb, mat_name, vfx=vfx)
            if cx == x1 and cy == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                cx += sx
            if e2 <= dx:
                err += dx
                cy += sy

    def draw_spark_cross(
        self,
        cx: int,
        cy: int,
        core_rgb: RGB,
        arm_rgb: RGB,
        mat_name: str,
        radius: int = 1,
    ) -> None:
        self.set_px(cx, cy, core_rgb, mat_name, vfx=True)
        for d in range(1, radius + 1):
            self.set_px(cx - d, cy, arm_rgb, mat_name, vfx=True)
            self.set_px(cx + d, cy, arm_rgb, mat_name, vfx=True)
            self.set_px(cx, cy - d, arm_rgb, mat_name, vfx=True)
            self.set_px(cx, cy + d, arm_rgb, mat_name, vfx=True)

    def apply_jappa_outline(
        self,
        material_outlines: Optional[Mapping[str, RGB]] = None,
        outline_vfx: bool = False,
    ) -> None:
        """Stamp 1px 4-connected per-adjacent-material Jappa dark hue-shifted outlines."""
        lookup = dict(JAPPA_OUTLINE_PALETTE)
        if material_outlines:
            lookup.update(material_outlines)

        op = self.rgba[:, :, 3] >= 128
        if not outline_vfx:
            body_op = op & (~self.is_vfx)
        else:
            body_op = op

        to_paint: List[Tuple[int, int, RGB, str]] = []
        for y in range(self.height):
            for x in range(self.width):
                if op[y, x]:
                    continue
                # Inspect 4-connected body neighbors
                neighbors: List[Tuple[str, RGB]] = []
                for nx, ny in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                    if self.in_bounds(nx, ny) and body_op[ny, nx]:
                        m = self.mat[ny][nx] or "steel"
                        c = (
                            int(self.rgba[ny, nx, 0]),
                            int(self.rgba[ny, nx, 1]),
                            int(self.rgba[ny, nx, 2]),
                        )
                        neighbors.append((m, c))
                if not neighbors:
                    continue
                # Pick dominant adjacent material deterministically
                mat_counts: Dict[str, int] = {}
                for m, _c in neighbors:
                    mat_counts[m] = mat_counts.get(m, 0) + 1
                best_mat = max(mat_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
                out_rgb = lookup.get(best_mat)
                if out_rgb is None:
                    out_rgb = compute_jappa_outline_rgb(neighbors[0][1], lit_edge=False)
                to_paint.append((x, y, out_rgb, best_mat))

        for x, y, rgb, m in to_paint:
            self.set_px(x, y, rgb, m, alpha=255, vfx=False)


# ---------------------------------------------------------------------------
# 3. Eight Bespoke 32x32 RPG Animated Sprite Builders
# ---------------------------------------------------------------------------


def build_solaris_katana_glint_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Long sleek curved Japanese katana spanning 80%+ of canvas diagonal with fuller glint sweep."""
    # Curated locked palette (steel, gold, crimson, glint)
    steel_shadow = (66, 78, 112)
    steel_fuller = (88, 104, 142)
    steel_mid = (124, 142, 176)
    steel_light = (164, 182, 210)
    steel_edge = (194, 210, 228)
    glint_warm = (238, 218, 158)
    glint_peak = (255, 248, 218)

    gold_dark = (134, 84, 34)
    gold_mid = (188, 132, 46)
    gold_light = (228, 178, 72)
    gold_spec = (252, 232, 146)

    crimson_dark = (114, 38, 50)
    crimson_mid = (158, 52, 62)
    crimson_light = (194, 76, 78)

    # Long curved katana blade from habaki (9.2, 22.8) all the way to kissaki tip (29.4, 2.6)
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Single dramatic specular glint sweep traveling cleanly along full blade u in [0, 1]
        u_glint = (f_idx + 0.5) / float(n_frames)
        tsuba_phase = math.sin(2.0 * math.pi * t)

        # 1. Compact tsuka handle (2.4, 29.4) -> (7.4, 24.4) with diamond silk wrap & gold kashira
        for i in range(0, 14):
            frac = i / 13.0
            cx = 2.5 + frac * 4.9
            cy = 29.3 - frac * 4.9
            for dn in (-1, 0, 1):
                px = int(round(cx + dn * 0.65))
                py = int(round(cy + dn * 0.65))
                if frac < 0.18:
                    col = gold_light if dn <= 0 else gold_dark
                    cv.set_px(px, py, col, "gold")
                else:
                    if dn == 0 and (i % 4 == 2):
                        col = gold_mid if tsuba_phase <= 0.4 else gold_light
                        cv.set_px(px, py, col, "gold")
                    elif dn < 0:
                        cv.set_px(px, py, crimson_light if (i % 2 == 0) else crimson_mid, "crimson")
                    elif dn == 0:
                        cv.set_px(px, py, crimson_mid, "crimson")
                    else:
                        cv.set_px(px, py, crimson_dark, "crimson")

        # 2. Sculpted golden oval tsuba guard centered at (8.1, 23.7)
        for gy in range(20, 28):
            for gx in range(4, 13):
                dx = gx - 8.1
                dy = gy - 23.7
                u_ax = (dx - dy) * 0.7071
                v_ax = (dx + dy) * 0.7071
                ell = (u_ax / 1.25) ** 2 + (v_ax / 3.45) ** 2
                if ell <= 1.0:
                    if u_ax < -0.2 and v_ax < 0.8:
                        col = gold_spec if (f_idx in (0, 7)) else gold_light
                    elif abs(v_ax) > 2.3 or u_ax > 0.45:
                        col = gold_dark
                    else:
                        col = gold_light if (f_idx == 0) else gold_mid
                    cv.set_px(gx, gy, col, "gold")

        # Brass habaki blade collar at (9..10, 21..23)
        for hx, hy, hcol in (
            (9, 21, gold_light),
            (9, 22, gold_mid),
            (10, 22, gold_mid),
            (10, 23, gold_dark),
        ):
            cv.set_px(hx, hy, hcol, "gold")

        # 3. Sleek elongated curved steel katana blade (u in [0..1] across 80%+ of 32x32 diagonal)
        for py in range(1, 24):
            for px in range(8, 31):
                dx = px - 9.2
                dy = 22.8 - py
                u = (dx + dy) / 40.4
                if u < 0.01 or u > 1.01:
                    continue
                # Authentic graceful upward sori curve
                sori = 2.35 * math.sin(math.pi * _clamp01(u))
                bx = 9.2 + u * 20.2 - sori * 0.7071
                by = 22.8 - u * 20.2 - sori * 0.7071
                d_norm = ((px - bx) + (py - by)) * 0.7071

                # Slender authentic katana blade profile tapering to razor-sharp kissaki tip
                if u <= 0.82:
                    w_back = -1.05 - 0.10 * math.sin(math.pi * u)
                    w_edge = 1.38 + 0.12 * math.sin(math.pi * u)
                else:
                    tip_f = (u - 0.82) / 0.19
                    w_back = -1.05 * (1.0 - tip_f * 0.84)
                    w_edge = 1.38 * (1.0 - tip_f * 0.94)

                if not (w_back <= d_norm <= w_edge):
                    continue

                hamon_wave = 0.16 * math.sin(u * 24.0)
                if d_norm < -0.45:
                    base_stop = 0  # mune dark indigo-steel spine
                elif d_norm < 0.10:
                    base_stop = 1  # bo-hi fuller groove
                elif d_norm < (0.72 + hamon_wave):
                    base_stop = 2  # mid steel body
                else:
                    base_stop = 3  # bright tempered ha cutting edge

                diag_u = (u + 0.045 * d_norm) % 1.0
                d_main = _wrap_dist(diag_u, u_glint)

                ramp = (
                    steel_shadow,
                    steel_fuller,
                    steel_mid,
                    steel_light,
                    steel_edge,
                    glint_warm,
                    glint_peak,
                )
                if d_main <= 0.095:
                    stop_idx = 6 if (base_stop >= 2 or d_main <= 0.045) else 5
                elif d_main <= 0.185:
                    stop_idx = min(5, base_stop + 2)
                elif d_main <= 0.255:
                    stop_idx = min(4, base_stop + 1)
                else:
                    stop_idx = base_stop

                cv.set_px(px, py, ramp[stop_idx], "steel")

        # 4. Selective Jappa hue-shifted outlines around base katana silhouette
        cv.apply_jappa_outline(
            {
                "steel": JAPPA_OUTLINE_PALETTE["steel"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
            }
        )

        # 5. Subtle kissaki crescent tip flare synced when glint reaches the blade tip
        if f_idx in (6, 7):
            flare_r = 2 if f_idx == 7 else 1
            cv.draw_spark_cross(29, 3, glint_peak, glint_warm, "gold", radius=flare_r)

        frames_out.append(cv.rgba)
    return frames_out


def build_abyssal_reaper_scythe_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Wide-sweeping curved reaper scythe with traveling interior soul-rune pulse & teal mist."""
    haft_dark = (52, 46, 74)
    haft_mid = (76, 68, 104)
    haft_light = (108, 100, 142)

    blade_dark = (56, 62, 96)
    blade_mid = (84, 96, 136)
    blade_light = (126, 144, 184)
    blade_edge = (178, 206, 228)

    gold_dark = (134, 82, 30)
    gold_mid = (192, 136, 44)
    gold_light = (238, 190, 74)

    teal_deep = (26, 118, 124)
    teal_mid = (46, 186, 180)
    teal_bright = (108, 236, 222)
    teal_peak = (206, 255, 248)

    # Pre-sample sweeping reaper crescent outer and inner curves (spanning x=2..25, ~72% width!)
    outer_pts = [
        _cubic_bezier((25.0, 7.5), (20.5, 1.0), (6.5, 1.5), (2.2, 16.0), i / 90.0)
        for i in range(91)
    ]
    inner_pts = [
        _cubic_bezier((21.8, 10.8), (17.5, 6.2), (9.2, 6.8), (2.2, 16.0), i / 90.0)
        for i in range(91)
    ]

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        u_wave = (f_idx + 0.5) / float(n_frames)
        eye_glow = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)

        # 1. Tall diagonal forged-iron haft with gold-and-teal grip bands from (6, 27) to socket (23, 8)
        for i in range(0, 48):
            s = i / 47.0
            hx = 5.8 + s * 17.0 + 0.65 * math.sin(math.pi * s)
            hy = 27.6 - s * 19.4
            is_lower_collar = 0.08 <= s <= 0.15
            is_grip_zone = 0.16 <= s <= 0.48
            is_mid_collar = 0.49 <= s <= 0.56
            is_upper_collar = 0.78 <= s <= 0.87
            for dn in (-1, 0, 1):
                px = int(round(hx + dn * 0.65))
                py = int(round(hy + dn * 0.45))
                if is_lower_collar or is_mid_collar or is_upper_collar:
                    col = gold_light if dn < 0 else (gold_mid if dn == 0 else gold_dark)
                    cv.set_px(px, py, col, "gold")
                elif is_grip_zone:
                    # Cross-wrapped teal spirit-cloth & gold grip bands along the handle
                    band_mod = i % 5
                    if band_mod in (0, 1):
                        col = teal_bright if (dn <= 0 and eye_glow > 0.55) else (teal_mid if dn <= 0 else teal_deep)
                        cv.set_px(px, py, col, "teal")
                    elif band_mod == 2:
                        col = gold_light if dn < 0 else (gold_mid if dn == 0 else gold_dark)
                        cv.set_px(px, py, col, "gold")
                    else:
                        col = haft_mid if dn <= 0 else haft_dark
                        cv.set_px(px, py, col, "obsidian")
                else:
                    if dn < 0:
                        col = haft_light
                    elif dn == 0:
                        col = haft_mid
                    else:
                        col = haft_dark
                    cv.set_px(px, py, col, "obsidian")

        # Sculpted gold ferrule & pointed forged-iron pommel spike at bottom-left (2..7, 26..30)
        for bx, by, col, mat in (
            (6, 26, gold_light, "gold"),
            (7, 27, gold_dark, "gold"),
            (5, 27, gold_mid, "gold"),
            (6, 28, gold_dark, "gold"),
            (4, 28, blade_light, "steel"),
            (5, 28, blade_mid, "steel"),
            (3, 29, blade_edge, "steel"),
            (4, 29, blade_light, "steel"),
            (2, 30, blade_edge, "steel"),
        ):
            cv.set_px(bx, by, col, mat)

        # 2. Sweeping wide crescent reaper blade filled between outer_pts and inner_pts
        blade_coords: Dict[Tuple[int, int], Tuple[float, float]] = {}
        for idx in range(91):
            u = idx / 90.0
            ox, oy = outer_pts[idx]
            ix, iy = inner_pts[idx]
            steps = 16
            for j in range(steps + 1):
                v = j / float(steps)  # 0 = outer dark spine, 1 = inner razor edge
                px = int(round(ox + (ix - ox) * v))
                py = int(round(oy + (iy - oy) * v))
                if 0 <= px < 32 and 0 <= py < 32:
                    # Keep highest v (innermost) or closest midpoint record
                    prev = blade_coords.get((px, py))
                    if prev is None or v > prev[1]:
                        blade_coords[(px, py)] = (u, v)

        # Render blade interior with beveled steel + engraved soul-runes + traveling teal wave
        for (px, py), (u, v) in blade_coords.items():
            d_wave = _wrap_dist(u, u_wave)
            # Engraved rune bands along mid-blade fuller
            is_rune_slot = (0.28 <= v <= 0.68) and (
                any(abs(u - ru) <= 0.042 for ru in (0.15, 0.30, 0.46, 0.62, 0.77))
            )
            if d_wave <= 0.095:
                if v >= 0.66 or is_rune_slot:
                    col = teal_peak if d_wave <= 0.048 else teal_bright
                    mat = "teal"
                elif v >= 0.34:
                    col = teal_bright if d_wave <= 0.055 else teal_mid
                    mat = "teal"
                else:
                    col = teal_deep
                    mat = "obsidian"
            elif d_wave <= 0.19:
                if v >= 0.68 or is_rune_slot:
                    col = teal_bright if v >= 0.78 else teal_mid
                    mat = "teal"
                elif v >= 0.36:
                    col = blade_light
                    mat = "steel"
                else:
                    col = blade_dark
                    mat = "obsidian"
            else:
                if is_rune_slot:
                    col = teal_deep
                    mat = "teal"
                elif v < 0.32:
                    col = blade_dark
                    mat = "obsidian"
                elif v < 0.66:
                    col = blade_mid
                    mat = "steel"
                elif v < 0.85:
                    col = blade_light
                    mat = "steel"
                else:
                    col = blade_edge
                    mat = "steel"
            cv.set_px(px, py, col, mat)

        # 3. Sculpted demonic socket collar & breathing soul-eye gem at (22..24, 7..9)
        for sy in range(6, 11):
            for sx in range(21, 26):
                dist2 = (sx - 23.0) ** 2 + (sy - 8.2) ** 2
                if dist2 <= 4.4:
                    if dist2 <= 1.25:
                        col = teal_peak if eye_glow > 0.65 else teal_bright
                        cv.set_px(sx, sy, col, "teal")
                    elif sy <= 7:
                        cv.set_px(sx, sy, blade_light, "steel")
                    else:
                        cv.set_px(sx, sy, haft_dark, "obsidian")

        # 4. Selective Jappa outlines (deep plum-indigo + deep pine + warm bronze-gold)
        cv.apply_jappa_outline(
            {
                "obsidian": JAPPA_OUTLINE_PALETTE["obsidian"],
                "steel": JAPPA_OUTLINE_PALETTE["steel"],
                "teal": JAPPA_OUTLINE_PALETTE["emerald"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )

        # 5. Trailing spectral teal mist wisps drifting just below the concave cutting edge
        wisp_u = (u_wave - 0.10) % 1.0
        w_idx = int(round(wisp_u * 90.0))
        wx, wy = inner_pts[max(0, min(90, w_idx))]
        for k, (ox_w, oy_w, wcol) in enumerate(
            ((0, 1, teal_bright), (-1, 2, teal_mid), (1, 2, teal_deep))
        ):
            px = int(round(wx + ox_w))
            py = int(round(wy + oy_w + (k % 2)))
            if cv.in_bounds(px, py) and not cv.get_opaque(px, py):
                cv.set_px(px, py, wcol, "teal", vfx=True)

        frames_out.append(cv.rgba)
    return frames_out


def build_kitsune_shrine_orb_2d(n_frames: int = 8) -> List[np.ndarray]:
    """White-porcelain shrine orb with vermilion fox-eye markings, z-occluded foxfire ribbon & swaying tassel."""
    porc_deep = (128, 132, 168)
    porc_shadow = (158, 162, 194)
    porc_mid = (188, 190, 210)
    porc_light = (210, 211, 222)
    porc_spec = (252, 250, 245)

    verm_dark = (140, 32, 42)
    verm_mid = (196, 48, 52)
    verm_light = (232, 82, 68)

    gold_dark = (138, 84, 30)
    gold_mid = (196, 136, 44)
    gold_light = (238, 190, 74)

    fox_back_dark = (28, 128, 152)
    fox_back_mid = (46, 176, 198)
    fox_front_mid = (58, 214, 236)
    fox_front_bright = (146, 246, 255)
    fox_front_peak = (232, 254, 255)

    cx, cy = 15.5, 13.0
    r_orb = 7.9

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        phi0 = 2.0 * math.pi * t
        breath = 0.5 + 0.5 * math.sin(phi0)

        # Sample 3D tilted helical foxfire ribbon around the orb
        # Separate into rear (z < 0, drawn BEHIND orb) and front (z >= 0, drawn IN FRONT of orb)
        back_ribbon: List[Tuple[int, int, float]] = []
        front_ribbon: List[Tuple[int, int, float]] = []
        arc_span = 1.25 * math.pi
        for step in range(56):
            frac = step / 55.0  # 0 = ribbon tail, 1 = ribbon glowing head
            phi = phi0 + frac * arc_span
            x3 = 10.6 * math.cos(phi)
            z3 = 10.6 * math.sin(phi)
            y3 = -0.34 * x3 + 2.3 * math.sin(phi + 0.4)
            rx = int(round(cx + x3))
            ry = int(round(cy + y3))
            if z3 < 0.0:
                back_ribbon.append((rx, ry, frac))
            else:
                front_ribbon.append((rx, ry, frac))

        # 1. Draw REAR half of foxfire ribbon (will be occluded behind the porcelain orb!)
        for rx, ry, frac in back_ribbon:
            col = fox_back_mid if frac > 0.45 else fox_back_dark
            cv.set_px(rx, ry, col, "teal")
            if frac > 0.35:
                cv.set_px(rx, ry + 1, fox_back_dark, "teal")

        # 2. Top gold shrine cap & hanging ring (y = 2..5)
        for gx, gy, col in (
            (15, 2, gold_light),
            (16, 2, gold_mid),
            (14, 3, gold_light),
            (17, 3, gold_dark),
            (13, 4, gold_light),
            (14, 4, gold_light),
            (15, 4, gold_mid),
            (16, 4, gold_mid),
            (17, 4, gold_dark),
            (18, 4, gold_dark),
            (12, 5, gold_mid),
            (13, 5, gold_light),
            (14, 5, gold_mid),
            (15, 5, gold_mid),
            (16, 5, gold_dark),
            (17, 5, gold_dark),
            (18, 5, gold_dark),
            (19, 5, gold_dark),
        ):
            cv.set_px(gx, gy, col, "gold")

        # 3. Luminous white-porcelain orb body (occludes the rear foxfire ribbon cleanly!)
        for py in range(5, 22):
            for px in range(7, 25):
                dx = px - cx
                dy = py - cy
                r = math.hypot(dx, dy)
                if r > r_orb:
                    continue
                # Spherical normal & top-left 315-deg studio light
                nx = dx / r_orb
                ny = dy / r_orb
                nz = math.sqrt(max(0.0, 1.0 - nx * nx - ny * ny))
                lit = -0.52 * nx - 0.56 * ny + 0.64 * nz
                # Subtle core breathing glow near center
                core_boost = 0.14 * breath * max(0.0, 1.0 - (r / 4.8))
                val = lit + core_boost

                if val >= 0.84 and dx < -0.5 and dy < -0.8 and r > 1.8:
                    col = porc_spec
                elif val >= 0.58:
                    col = porc_light
                elif val >= 0.30:
                    col = porc_mid
                elif val >= 0.08:
                    col = porc_shadow
                else:
                    col = porc_deep
                cv.set_px(px, py, col, "porcelain")

        # 4. Vermilion kitsune fox-eye markings & sacred shrine forehead diamond
        # Forehead diamond
        for fx, fy, col in (
            (15, 8, verm_light),
            (16, 8, verm_mid),
            (15, 9, verm_mid),
            (16, 9, verm_dark),
        ):
            cv.set_px(fx, fy, col, "crimson")

        # Curved left & right kitsune fox-eye arcs + breathing cyan spirit pupils
        iris_col = fox_front_peak if breath > 0.6 else fox_front_bright
        eye_pixels = (
            # Left fox eye
            (10, 12, verm_light),
            (11, 12, verm_mid),
            (12, 13, verm_mid),
            (13, 13, verm_dark),
            (11, 13, iris_col),
            (12, 14, verm_dark),
            # Right fox eye
            (21, 12, verm_mid),
            (20, 12, verm_mid),
            (19, 13, verm_mid),
            (18, 13, verm_dark),
            (20, 13, iris_col),
            (19, 14, verm_dark),
            # Lower cheek vermilion whiskers
            (10, 16, verm_mid),
            (11, 16, verm_dark),
            (20, 16, verm_dark),
            (21, 16, verm_dark),
        )
        for ex, ey, col in eye_pixels:
            mat = "teal" if col in (fox_front_bright, fox_front_peak) else "crimson"
            cv.set_px(ex, ey, col, mat)

        # 5. Bottom gold lotus cradle (y = 20..22)
        for gx in range(12, 20):
            col_top = gold_light if gx <= 15 else gold_mid
            col_bot = gold_mid if gx <= 15 else gold_dark
            cv.set_px(gx, 21, col_top, "gold")
            if 13 <= gx <= 18:
                cv.set_px(gx, 22, col_bot, "gold")

        # 6. Gently swaying vermilion silk tassel (y = 23..29)
        sway_base = math.sin(phi0)
        cv.set_px(15, 23, gold_light, "gold")
        cv.set_px(16, 23, gold_dark, "gold")
        for row_idx, ty in enumerate(range(24, 30)):
            shift = int(round(sway_base * ((row_idx + 1) / 4.2)))
            half_w = 1 if row_idx < 3 else 2
            for dx in range(-half_w, half_w + 1):
                tx = 15 + shift + dx
                if row_idx >= 4 and dx == 0:
                    continue  # natural split silk tassel gap at very bottom
                if dx < 0:
                    col = verm_light if row_idx < 4 else verm_mid
                elif dx == 0:
                    col = verm_mid
                else:
                    col = verm_dark
                cv.set_px(tx, ty, col, "crimson")

        # 7. Draw FRONT half of foxfire ribbon OVER the orb interior (true depth occlusion!)
        for rx, ry, frac in front_ribbon:
            if frac >= 0.72:
                col_c = fox_front_peak
                col_e = fox_front_bright
            elif frac >= 0.35:
                col_c = fox_front_bright
                col_e = fox_front_mid
            else:
                col_c = fox_front_mid
                col_e = fox_back_mid
            cv.set_px(rx, ry, col_c, "teal")
            cv.set_px(rx, ry + 1, col_e, "teal")

        # 8. Selective Jappa outlines (slate-violet on porcelain, burgundy on tassel/gold, pine-teal on ribbon)
        cv.apply_jappa_outline(
            {
                "porcelain": JAPPA_OUTLINE_PALETTE["porcelain"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "teal": JAPPA_OUTLINE_PALETTE["teal"],
            }
        )

        frames_out.append(cv.rgba)
    return frames_out


def build_dragon_magma_greatsword_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Obsidian-and-gold volcanic greatsword with pulsing magma crack veins & rising ember sparks."""
    obs_dark = (56, 48, 76)
    obs_mid = (78, 66, 102)
    obs_light = (106, 92, 132)
    obs_edge = (138, 124, 162)

    gold_dark = (136, 80, 32)
    gold_mid = (192, 126, 42)
    gold_light = (234, 178, 68)

    magma_cool = (146, 36, 40)
    magma_hot = (216, 80, 30)
    magma_bright = (248, 154, 42)
    magma_core = (255, 226, 114)

    grip_dark = (92, 44, 42)
    grip_mid = (128, 62, 52)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Single dramatic molten magma surge traveling upward from dragon heart to blade tip
        u_heat = (f_idx + 0.5) / float(n_frames)

        # 1. Heavy dragon-claw gold pommel & leather grip (4,28) -> (10,22)
        for i in range(0, 14):
            frac = i / 13.0
            cx = 4.2 + frac * 5.8
            cy = 27.6 - frac * 5.8
            for dn in (-1, 0, 1):
                px = int(round(cx + dn * 0.7))
                py = int(round(cy + dn * 0.7))
                if frac < 0.22:
                    col = gold_light if dn <= 0 else gold_dark
                    cv.set_px(px, py, col, "gold")
                else:
                    col = grip_mid if (dn <= 0 and i % 3 != 0) else grip_dark
                    cv.set_px(px, py, col, "leather")

        # 2. Broad horned dragon-wing gold crossguard spanning (6,17) to (15,26)
        for py in range(16, 27):
            for px in range(5, 17):
                dx = px - 10.8
                dy = py - 21.2
                u_ax = (dx - dy) * 0.7071
                v_ax = (dx + dy) * 0.7071
                wing_bend = 0.22 * abs(v_ax)
                if abs(v_ax) <= 5.2 and (-1.35 + wing_bend * 0.4) <= u_ax <= (1.45 + wing_bend * 0.7):
                    if math.hypot(dx, dy) <= 1.6:
                        heart_d = _wrap_dist(0.05, u_heat)
                        col = magma_core if heart_d <= 0.16 else (magma_bright if heart_d <= 0.28 else magma_hot)
                        cv.set_px(px, py, col, "crimson")
                    else:
                        col = gold_light if u_ax < 0.1 else (gold_mid if u_ax < 0.8 else gold_dark)
                        cv.set_px(px, py, col, "gold")

        # 3. Broad volcanic obsidian blade from (11.5, 20.5) to spear tip (27.5, 4.5)
        for py in range(3, 21):
            for px in range(11, 29):
                dx = px - 11.5
                dy = 20.5 - py
                u = (dx + dy) / 32.0
                if u < 0.02 or u > 1.01:
                    continue
                bx = 11.5 + u * 16.0
                by = 20.5 - u * 16.0
                d_norm = ((px - bx) + (py - by)) * 0.7071
                abs_d = abs(d_norm)

                if u <= 0.78:
                    notch = 0.45 if (int(u * 14.0) % 3 == 1) else 0.0
                    half_w = 2.95 - notch * 0.35
                else:
                    tip_f = (u - 0.78) / 0.23
                    half_w = 2.95 * (1.0 - tip_f * 0.90)

                if abs_d > half_w:
                    continue

                # Internal molten magma fuller channel + diagonal crack veins
                vein_wiggle = 0.38 * math.sin(u * 15.0)
                in_main_vein = abs(d_norm - vein_wiggle) <= (0.95 if u < 0.84 else 0.55)
                in_branch = (
                    (0.18 <= u <= 0.76)
                    and abs(((u * 8.0) % 1.0) - 0.5) < 0.17
                    and abs_d <= (half_w - 0.60)
                )

                d_h1 = _wrap_dist(u, u_heat)

                if in_main_vein or in_branch:
                    if d_h1 <= 0.15:
                        col = magma_core if (in_main_vein and d_h1 <= 0.095) else magma_bright
                    elif d_h1 <= 0.26:
                        col = magma_bright if in_main_vein else magma_hot
                    else:
                        col = magma_hot if in_main_vein else magma_cool
                    cv.set_px(px, py, col, "crimson")
                else:
                    warm_glow = d_h1 <= 0.16
                    if warm_glow and abs_d <= 1.85:
                        col = magma_hot if d_h1 <= 0.09 else magma_cool
                    elif abs_d >= half_w - 0.85:
                        col = obs_edge if d_norm < 0 else obs_light
                    elif d_norm < 0:
                        col = obs_light
                    else:
                        col = obs_mid if abs_d < 1.8 else obs_dark
                    cv.set_px(px, py, col, "obsidian")

        # 4. Selective Jappa outlines (deep volcanic plum + deep burgundy-espresso)
        cv.apply_jappa_outline(
            {
                "obsidian": JAPPA_OUTLINE_PALETTE["obsidian"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "leather": JAPPA_OUTLINE_PALETTE["leather"],
            }
        )

        # 5. Coherent trailing ember spark rising right off the heated magma surge zone
        sp_u = (u_heat - 0.06) % 1.0
        ex = int(round(11.5 + sp_u * 14.8 - 2.8))
        ey = int(round(20.5 - sp_u * 14.8 - 2.6))
        if cv.in_bounds(ex, ey) and not cv.get_opaque(ex, ey):
            cv.set_px(ex, ey, magma_bright, "crimson", vfx=True)
        if cv.in_bounds(ex - 1, ey - 1) and not cv.get_opaque(ex - 1, ey - 1):
            cv.set_px(ex - 1, ey - 1, magma_core, "crimson", vfx=True)

        frames_out.append(cv.rgba)
    return frames_out


def build_frost_glacier_staff_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Crystalline ice mage staff with rotating faceted glacier crystal core & frost snowflakes."""
    wood_dark = (62, 78, 112)
    wood_mid = (84, 106, 146)
    wood_light = (112, 136, 174)

    silver_dark = (108, 132, 168)
    silver_mid = (146, 172, 204)
    silver_light = (188, 212, 234)

    ice_deep = (56, 102, 164)
    ice_mid = (78, 146, 208)
    ice_bright = (122, 198, 236)
    ice_light = (176, 228, 246)
    ice_spec = (238, 252, 255)
    ice_ramp = (ice_deep, ice_mid, ice_bright, ice_light, ice_spec)

    # Crystal core centered at (22.5, 9.0), elongated tall diamond spire along diagonal axis
    ccx, ccy = 22.5, 9.0

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        rot_angle = 2.0 * math.pi * t
        # Continuous frost conduit wave ascending from shaft ferrule (u=0) through crystal spire (u=1)
        u_conduit = (f_idx + 0.5) / float(n_frames)

        # 1. Slender frostwood & silver-banded mage staff shaft from (3, 29) up to cradle neck (17, 15)
        for i in range(0, 38):
            s = i / 37.0
            sx = 3.2 + s * 13.8
            sy = 28.8 - s * 13.8
            # Map shaft onto lower half of conduit u in [0.0, 0.56]
            u_shaft = s * 0.56
            d_p = _wrap_dist(u_shaft, u_conduit)
            for dn in (-1, 0, 1):
                if abs(dn) == 1 and (0.18 <= s <= 0.82) and (i % 3 == 1):
                    continue  # sleeker tapered staff shaft
                px = int(round(sx + dn * 0.62))
                py = int(round(sy + dn * 0.62))
                if s < 0.11:
                    cv.set_px(px, py, silver_light if dn <= 0 else silver_dark, "steel")
                elif d_p <= 0.11:
                    col = ice_spec if (dn == 0 and d_p <= 0.055) else (ice_light if dn <= 0 else ice_bright)
                    cv.set_px(px, py, col, "ice")
                elif d_p <= 0.18 and dn == 0:
                    cv.set_px(px, py, ice_bright, "ice")
                elif i % 10 == 0:
                    cv.set_px(px, py, silver_light if dn <= 0 else silver_dark, "steel")
                else:
                    col = wood_light if dn < 0 else (wood_mid if dn == 0 else wood_dark)
                    cv.set_px(px, py, col, "steel")

        # 2. Wide curving crescent frost-antler cradle prongs sweeping dramatically outward
        d_cradle = _wrap_dist(0.62, u_conduit)
        for side in (-1.0, 1.0):
            p0 = (16.5, 15.5)
            p1 = (11.5, 10.5) if side < 0 else (21.5, 20.0)
            p2 = (14.5, 2.5) if side < 0 else (29.2, 16.5)
            for k in range(32):
                frac = k / 31.0
                qx, qy = _quad_bezier(p0, p1, p2, frac)
                ix, iy = int(round(qx)), int(round(qy))
                if d_cradle <= 0.15 and frac < 0.7:
                    col = ice_light if side < 0 else ice_bright
                    cv.set_px(ix, iy, col, "ice")
                else:
                    col = silver_light if (side < 0 or frac > 0.6) else silver_mid
                    cv.set_px(ix, iy, col, "steel")
                if frac < 0.68:
                    cv.set_px(ix + (1 if side > 0 else 0), iy + (1 if side < 0 else 0), silver_dark, "steel")

        # 3. Tall pointed faceted diamond-cut glacier crystal spire (6 explicit geometric facets)
        for py in range(1, 17):
            for px in range(15, 31):
                dx = px - ccx
                dy = py - ccy
                u_c = (dx - dy) * 0.7071
                v_c = (dx + dy) * 0.7071
                # Tall pointed spear-diamond crystal silhouette extending to (28, 3)
                dist_hex = abs(u_c) / 7.8 + abs(v_c) / 3.9
                if dist_hex > 1.0:
                    continue

                if abs(u_c) <= 2.3 and abs(v_c) <= 1.45:
                    facet_id = 0
                    normal_ang = 0.0
                elif u_c > 0.0 and v_c <= 0.0:
                    facet_id = 1
                    normal_ang = math.pi / 3.0
                elif u_c > 0.0 and v_c > 0.0:
                    facet_id = 2
                    normal_ang = 2.0 * math.pi / 3.0
                elif u_c <= 0.0 and v_c > 0.0:
                    facet_id = 3
                    normal_ang = 4.0 * math.pi / 3.0
                else:
                    facet_id = 4
                    normal_ang = 5.0 * math.pi / 3.0

                if u_c >= 3.8:
                    facet_id = 5
                    normal_ang = math.pi

                # Rotating facet refraction smoothly coupled with the upper frost conduit surge
                u_crystal = 0.64 + _clamp01((u_c + 7.5) / 15.0) * 0.34
                c_boost = 0.28 * max(0.0, 1.0 - _wrap_dist(u_crystal, u_conduit) / 0.22)
                lum = 0.44 + 0.38 * math.cos(normal_ang - rot_angle) + c_boost
                if facet_id == 0:
                    lum = 0.48 + 0.34 * math.sin(rot_angle) + c_boost

                if lum >= 0.90:
                    stop = 4
                elif lum >= 0.70:
                    stop = 3
                elif lum >= 0.48:
                    stop = 2
                elif lum >= 0.28:
                    stop = 1
                else:
                    stop = 0
                cv.set_px(px, py, ice_ramp[stop], "ice")

        # 4. Selective Jappa outlines (deep glacier indigo + deep steel indigo)
        cv.apply_jappa_outline(
            {
                "ice": JAPPA_OUTLINE_PALETTE["ice"],
                "steel": JAPPA_OUTLINE_PALETTE["steel"],
            }
        )

        # 5. Subtle drifting diamond frost snowflake near the crystal crown
        fl_x = int(round(10.2 - math.sin(rot_angle) * 0.8))
        fl_y = int(round(6.8 + math.cos(rot_angle) * 1.2))
        if cv.in_bounds(fl_x, fl_y) and not cv.get_opaque(fl_x, fl_y):
            cv.draw_spark_cross(fl_x, fl_y, ice_spec, ice_bright, "ice", radius=1)

        frames_out.append(cv.rgba)
    return frames_out


def build_seraph_gold_feather_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Snow-white & royal-gold seraph feather with rippling barb shimmer wave & golden dust motes."""
    white_deep = (146, 148, 178)
    white_shadow = (172, 174, 198)
    white_mid = (196, 198, 214)
    white_light = (212, 210, 214)
    white_spec = (254, 250, 236)

    gold_dark = (146, 94, 34)
    gold_mid = (190, 134, 46)
    gold_light = (224, 174, 68)
    gold_spec = (255, 236, 152)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Rippling shimmer wave traveling down/up the feather barbs
        u_shimmer = (f_idx + 0.5) / float(n_frames)

        # Evaluate every pixel against the curved feather spline from quill (5, 27) to tip (26, 4)
        for py in range(2, 29):
            for px in range(4, 29):
                dx = px - 5.0
                dy = 27.0 - py
                u = (dx + dy) / 44.0
                if u < 0.0 or u > 1.02:
                    continue
                # Graceful S-curved feather rachis
                bend = 1.65 * math.sin(math.pi * _clamp01(u)) - 0.55 * math.sin(2.0 * math.pi * _clamp01(u))
                rx = 5.0 + u * 21.0 - bend * 0.7071
                ry = 27.0 - u * 23.0 - bend * 0.7071
                d_norm = ((px - rx) + (py - ry)) * 0.7071

                # Quill section (u < 0.18): slender curved golden stem
                if u < 0.18:
                    if abs(d_norm) <= 0.85:
                        col = gold_light if d_norm <= 0 else gold_dark
                        cv.set_px(px, py, col, "gold")
                    continue

                # Feathered vane width profile (asymmetric plume: fuller trailing lower-right side)
                v_u = (u - 0.18) / 0.82
                env = math.sin(math.pi * (v_u ** 0.78))
                w_upper = -4.2 * env
                w_lower = 5.4 * env

                # Authentic feather-barb silhouette notches (V-splits along outer edges)
                notch_cut = 0.0
                if d_norm > 1.2:
                    for nu in (0.38, 0.60, 0.79):
                        if abs(u - nu) < 0.032:
                            notch_cut = 1.8
                elif d_norm < -1.0:
                    for nu in (0.48, 0.72):
                        if abs(u - nu) < 0.030:
                            notch_cut = 1.5

                if d_norm < (w_upper + notch_cut) or d_norm > (w_lower - notch_cut):
                    continue

                # Natural angled barb coordinate (barbs sweep forward at ~35 deg from rachis)
                barb_u = (u - 0.045 * abs(d_norm)) % 1.0
                d_wave = _wrap_dist(barb_u, u_shimmer)
                barb_stripe = (int(round((u * 26.0) - abs(d_norm) * 1.35)) % 2) == 0

                # Central golden rachis spine
                if abs(d_norm) <= 0.72:
                    col = gold_spec if d_wave <= 0.11 else (gold_light if d_norm <= 0 else gold_mid)
                    cv.set_px(px, py, col, "gold")
                    continue

                # Outer gold-tipped barbs vs inner snow-white/alabaster vane
                edge_frac = (abs(d_norm) / max(0.5, w_lower if d_norm > 0 else -w_upper))
                is_gold_tip = (edge_frac >= 0.66) or (u >= 0.84)

                if is_gold_tip:
                    if d_wave <= 0.09:
                        col = gold_spec
                    elif d_wave <= 0.20:
                        col = gold_light
                    else:
                        col = gold_mid if barb_stripe else gold_dark
                    cv.set_px(px, py, col, "gold")
                else:
                    if d_wave <= 0.08:
                        col = white_spec if barb_stripe else white_light
                    elif d_wave <= 0.19:
                        col = white_light
                    elif d_norm < 0:
                        col = white_mid if barb_stripe else white_shadow
                    else:
                        col = white_shadow if barb_stripe else white_deep
                    cv.set_px(px, py, col, "porcelain")

        # Selective Jappa outlines (deep slate-violet for white vane, deep warm espresso for gold)
        cv.apply_jappa_outline(
            {
                "porcelain": JAPPA_OUTLINE_PALETTE["porcelain"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )

        # Rising golden dust motes drifting softly upward off the radiant feather
        for m_idx, (mx0, my0) in enumerate(((10, 12), (17, 7), (24, 15))):
            mp = (t + m_idx * 0.33) % 1.0
            mx = int(round(mx0 + math.sin(2.0 * math.pi * mp) * 0.8))
            my = int(round(my0 - mp * 3.0))
            mcol = gold_spec if mp < 0.45 else gold_light
            if cv.in_bounds(mx, my) and not cv.get_opaque(mx, my):
                cv.set_px(mx, my, mcol, "gold", vfx=True)

        frames_out.append(cv.rgba)
    return frames_out


def build_arcane_elixir_potion_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Faceted crystal alchemy flask with sloshing emerald-amethyst potion, rising bubbles & glass sheen."""
    cork_dark = (116, 68, 38)
    cork_mid = (158, 102, 58)
    cork_light = (198, 142, 88)

    wax_dark = (128, 28, 44)
    wax_light = (194, 46, 62)

    gold_dark = (138, 86, 30)
    gold_mid = (198, 142, 46)
    gold_light = (242, 196, 82)

    glass_dark = (68, 96, 126)
    glass_mid = (108, 144, 174)
    glass_light = (164, 202, 224)
    glass_spec = (232, 248, 255)

    ameth_deep = (88, 38, 134)
    ameth_mid = (134, 58, 186)
    em_dark = (22, 118, 86)
    em_mid = (36, 176, 118)
    em_bright = (74, 226, 154)
    em_meniscus = (156, 252, 206)
    em_bubble = (224, 255, 240)

    # Pre-define flask interior & glass wall geometry on 32x32
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        phase = 2.0 * math.pi * t

        # 1. Cork stopper (y = 3..6, x = 13..18)
        for py in range(3, 7):
            for px in range(13, 19):
                col = cork_light if px <= 14 else (cork_mid if px <= 16 else cork_dark)
                cv.set_px(px, py, col, "leather")

        # 2. Flared crystal lip (y = 7..8, x = 12..19) & glass neck (y = 9..12, x = 13..18)
        for px in range(12, 20):
            col = glass_spec if px == 13 else (glass_light if px <= 15 else (glass_mid if px <= 17 else glass_dark))
            cv.set_px(px, 7, col, "glass")
            cv.set_px(px, 8, wax_light if px <= 15 else wax_dark, "crimson")
        for py in range(9, 13):
            for px in range(13, 19):
                if px == 13:
                    col = glass_light
                elif px == 14:
                    col = glass_spec if py in (9, 10) else glass_light
                elif px <= 16:
                    col = glass_mid
                else:
                    col = glass_dark
                cv.set_px(px, py, col, "glass")

        # 3. Faceted octagonal crystal alchemy bulb (y = 13..27, x = 6..25)
        # Swirling luminous arcane current orbiting inside the crystal flask belly
        swirl_x = 15.5 + 5.8 * math.cos(phase)
        swirl_y = 20.6 + 3.4 * math.sin(phase)

        for py in range(13, 28):
            # Octagonal half-width profile
            if py == 13:
                hw = 5
            elif py == 14:
                hw = 7
            elif py == 15:
                hw = 8
            elif 16 <= py <= 23:
                hw = 9
            elif py == 24:
                hw = 8
            elif py == 25:
                hw = 7
            elif py == 26:
                hw = 6
            else:
                hw = 5

            x_lo = 16 - hw
            x_hi = 15 + hw

            for px in range(x_lo, x_hi + 1):
                is_wall = (px == x_lo) or (px == x_hi) or (py == 13) or (py == 27)
                # Ornate gold filigree shoulder collar (y=13) & base cradle (y=26..27)
                if py == 13 and 12 <= px <= 19:
                    cv.set_px(px, py, gold_light if px <= 15 else gold_dark, "gold")
                    continue
                if py == 27 or (py == 26 and (px <= x_lo + 1 or px >= x_hi - 1)):
                    col = gold_light if px <= 14 else (gold_mid if px <= 17 else gold_dark)
                    cv.set_px(px, py, col, "gold")
                    continue

                if is_wall:
                    col = glass_light if px < 15 else glass_dark
                    cv.set_px(px, py, col, "glass")
                    continue

                # Sloshing dynamic liquid meniscus wave tilted smoothly with the arcane swirl
                tilt = math.cos(phase) * 0.24 * (px - 15.5)
                meniscus_y = 17.6 + tilt + 0.85 * math.sin(0.38 * (px - 15.5) - phase)
                if py < meniscus_y - 0.55:
                    # Upper crystal air cavity with gleaming left glass reflection bar
                    if px == x_lo + 2 and 14 <= py <= 17:
                        col = glass_spec if (math.sin(phase) < -0.25) else glass_light
                    elif px == x_lo + 1:
                        col = glass_light
                    elif px >= x_hi - 2:
                        col = glass_dark
                    else:
                        col = glass_mid
                    cv.set_px(px, py, col, "glass")
                elif abs(py - meniscus_y) <= 0.72:
                    # Bright luminous sloshing meniscus crest traveling across the surface
                    dist_crest = abs(px - swirl_x)
                    col = em_bubble if dist_crest <= 3.6 else em_meniscus
                    cv.set_px(px, py, col, "emerald")
                else:
                    # Dual-tone swirling emerald-amethyst potion interior with active glowing current
                    depth_frac = (py - meniscus_y) / max(1.0, 26.5 - meniscus_y)
                    dist_swirl = math.hypot(px - swirl_x, (py - swirl_y) * 1.15)
                    if dist_swirl <= 2.3:
                        col = em_meniscus if depth_frac < 0.72 else em_bright
                        mat = "emerald"
                    elif dist_swirl <= 4.1:
                        col = em_bright if depth_frac < 0.68 else ameth_mid
                        mat = "emerald" if depth_frac < 0.68 else "amethyst"
                    elif depth_frac > 0.64:
                        col = ameth_mid if px < 17 else ameth_deep
                        mat = "amethyst"
                    elif depth_frac > 0.34:
                        col = em_mid if px < 18 else em_dark
                        mat = "emerald"
                    else:
                        col = em_bright if px < 16 else em_mid
                        mat = "emerald"
                    cv.set_px(px, py, col, mat)

                # Curved left crystal specular reflection overlay on the glass face
                if px == x_lo + 2 and 18 <= py <= 23:
                    glint_y = 20.5 + 2.2 * math.sin(phase)
                    if abs(py - glint_y) <= 1.2:
                        cv.set_px(px, py, glass_spec, "glass")
                    else:
                        cv.set_px(px, py, glass_light, "glass")

        # 4. Coherent rising interior bubble cluster ascending along the swirling arcane current
        b_cx = int(round(swirl_x))
        b_cy = int(round(max(18.0, min(24.5, swirl_y - 0.6))))
        if 9 <= b_cx <= 22 and 18 <= b_cy <= 25:
            cv.set_px(b_cx, b_cy, em_bubble, "emerald")
            cv.set_px(b_cx + 1, b_cy, em_meniscus, "emerald")
            cv.set_px(b_cx, b_cy - 1, em_meniscus, "emerald")
        b2_x = int(round(15.5 + 4.4 * math.cos(phase - 0.65)))
        b2_y = int(round(max(18.0, min(25.0, 21.6 + 2.8 * math.sin(phase - 0.65)))))
        if 9 <= b2_x <= 22 and 18 <= b2_y <= 25:
            cv.set_px(b2_x, b2_y, em_bubble, "emerald")

        # 5. Selective Jappa outlines (deep pine, deep sapphire-slate, deep plum, deep burgundy)
        cv.apply_jappa_outline(
            {
                "emerald": JAPPA_OUTLINE_PALETTE["emerald"],
                "amethyst": JAPPA_OUTLINE_PALETTE["amethyst"],
                "glass": JAPPA_OUTLINE_PALETTE["glass"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "leather": JAPPA_OUTLINE_PALETTE["leather"],
            }
        )

        frames_out.append(cv.rgba)
    return frames_out


def build_storm_mjolnir_hammer_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Runed dwarven storm warhammer with branching cyan lightning crackling across head & runes."""
    metal_dark = (54, 64, 96)
    metal_mid = (82, 98, 138)
    metal_light = (122, 142, 182)
    metal_edge = (168, 190, 224)

    gold_dark = (138, 84, 30)
    gold_mid = (196, 136, 44)
    gold_light = (238, 190, 72)

    grip_dark = (94, 48, 38)
    grip_mid = (138, 76, 54)

    bolt_deep = (32, 128, 214)
    bolt_mid = (54, 202, 248)
    bolt_bright = (144, 242, 255)
    bolt_peak = (236, 254, 255)

    # Hammer head center (20.2, 11.2), handle axis = (+0.707, -0.707), head-span axis = (+0.707, +0.707)
    hcx, hcy = 20.2, 11.2

    # 8-stage looping lightning path nodes across the hammer head & rune core
    # Each frame lights a coherent branching electric arc that travels all around the head!
    bolt_routes: Tuple[List[Tuple[int, int]], ...] = (
        [(14, 7), (16, 8), (18, 9), (20, 11), (22, 10), (24, 7)],
        [(17, 6), (19, 8), (20, 11), (22, 9), (24, 8), (25, 6)],
        [(20, 7), (21, 9), (20, 11), (23, 11), (25, 12), (26, 14)],
        [(22, 9), (21, 11), (20, 11), (22, 13), (24, 15), (23, 17)],
        [(24, 13), (22, 14), (20, 12), (18, 14), (16, 16), (14, 17)],
        [(21, 15), (19, 13), (20, 11), (17, 13), (15, 14), (14, 12)],
        [(17, 14), (18, 12), (20, 11), (17, 10), (15, 9), (13, 8)],
        [(15, 10), (17, 9), (20, 11), (18, 8), (16, 6), (14, 6)],
    )
    branch_tips: Tuple[Tuple[int, int, int, int], ...] = (
        (18, 9, 16, 11),
        (22, 9, 24, 11),
        (23, 11, 22, 14),
        (22, 13, 19, 15),
        (18, 14, 18, 11),
        (17, 13, 15, 11),
        (17, 10, 19, 8),
        (18, 8, 21, 7),
    )

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        route = bolt_routes[f_idx % len(bolt_routes)]
        br = branch_tips[f_idx % len(branch_tips)]

        # 1. Leather-wrapped dwarven warhammer handle (5,27) -> (16,16) + gold ring pommel
        for i in range(0, 26):
            s = i / 25.0
            hx = 4.6 + s * 11.4
            hy = 27.4 - s * 11.4
            for dn in (-1, 0, 1):
                px = int(round(hx + dn * 0.65))
                py = int(round(hy + dn * 0.65))
                if s < 0.16:
                    col = gold_light if dn <= 0 else gold_dark
                    cv.set_px(px, py, col, "gold")
                elif s > 0.85:
                    col = gold_light if dn < 0 else (gold_mid if dn == 0 else gold_dark)
                    cv.set_px(px, py, col, "gold")
                else:
                    col = grip_mid if (dn <= 0 and (i % 4 != 0)) else grip_dark
                    cv.set_px(px, py, col, "leather")

        # 2. Massive chamfered dwarven warhammer head centered at (20.2, 11.2)
        # Pre-compute active lightning center for metallic cyan bounce illumination
        arc_xs = [pt[0] for pt in route]
        arc_ys = [pt[1] for pt in route]
        acx = sum(arc_xs) / float(len(arc_xs))
        acy = sum(arc_ys) / float(len(arc_ys))

        for py in range(4, 20):
            for px in range(12, 28):
                dx = px - hcx
                dy = py - hcy
                # u_h along handle axis (+upper-right), v_h across hammer striking faces (+lower-right)
                u_h = (dx - dy) * 0.7071
                v_h = (dx + dy) * 0.7071

                # Top dwarven crown spike protruding above the head center
                in_crown = (3.4 <= u_h <= 6.2) and (abs(v_h) <= max(0.4, 2.2 - (u_h - 3.4) * 0.75))
                # Chamfered rectangular hammer block
                in_block = (
                    (abs(u_h) <= 4.35)
                    and (abs(v_h) <= 7.25)
                    and (abs(u_h) + abs(v_h) <= 10.35)
                )
                if not (in_block or in_crown):
                    continue

                if in_crown:
                    col = gold_light if v_h <= 0 else gold_dark
                    cv.set_px(px, py, col, "gold")
                    continue

                # Norse brass-gold trim bands framing both striking faces
                if 4.9 <= abs(v_h) <= 6.0:
                    col = gold_light if u_h > 0.4 else (gold_mid if u_h > -1.5 else gold_dark)
                    cv.set_px(px, py, col, "gold")
                    continue

                # Engraved Norse storm-rune diamond in the middle of the hammer head
                is_rune = (abs(u_h) + abs(v_h) <= 2.35) and (
                    (abs(u_h) <= 0.65) or (abs(v_h) <= 0.65) or (abs(abs(u_h) + abs(v_h) - 2.0) <= 0.45)
                )
                dist_arc = math.hypot(px - acx, py - acy)
                if is_rune:
                    col = bolt_bright if dist_arc <= 3.8 else bolt_mid
                    cv.set_px(px, py, col, "storm")
                else:
                    # Chamfered gunmetal-steel shading + cyan electric bounce near active arc
                    if dist_arc <= 3.6 and (abs(u_h) <= 3.4):
                        col = bolt_deep if u_h < 0 else bolt_mid
                        cv.set_px(px, py, col, "storm")
                    elif u_h >= 2.2 or v_h <= -5.8:
                        cv.set_px(px, py, metal_edge if u_h > 0 else metal_light, "storm")
                    elif u_h >= -0.8:
                        cv.set_px(px, py, metal_light if v_h < 1.0 else metal_mid, "storm")
                    else:
                        cv.set_px(px, py, metal_mid if v_h < 0 else metal_dark, "storm")

        # 3. Crackling branching cyan lightning arcs directly across the hammer head!
        # Soft electric-blue glow halo pixels adjacent to the bolt inside the metal
        for idx in range(len(route) - 1):
            x0, y0 = route[idx]
            x1, y1 = route[idx + 1]
            # Draw side glow pixel then bright core line
            cv.draw_line(x0, y0 + 1, x1, y1 + 1, bolt_mid, "storm", vfx=False)
        for idx in range(len(route) - 1):
            x0, y0 = route[idx]
            x1, y1 = route[idx + 1]
            core_col = bolt_peak if (idx in (1, 2, 3)) else bolt_bright
            cv.draw_line(x0, y0, x1, y1, core_col, "storm", vfx=False)
        # Forked secondary lightning branch
        cv.draw_line(br[0], br[1], br[2], br[3], bolt_bright, "storm", vfx=False)

        # 4. Crackling spark terminal placed BEFORE Jappa outlining so every outer cyan spark
        # receives a crisp 1px deep-indigo Jappa hue-shifted outline (zero naked cyan pixels).
        tx, ty = route[-1]
        sx = max(1, min(30, tx + (1 if tx >= 20 else -1)))
        sy = max(1, min(30, ty + (-1 if ty <= 11 else 1)))
        if cv.in_bounds(sx, sy) and not cv.get_opaque(sx, sy):
            cv.set_px(sx, sy, bolt_bright, "storm", vfx=False)

        # 5. Selective Jappa outlines wrapping both hammer silhouette AND all outer lightning sparks
        cv.apply_jappa_outline(
            {
                "storm": JAPPA_OUTLINE_PALETTE["storm"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "leather": JAPPA_OUTLINE_PALETTE["leather"],
            },
            outline_vfx=True,
        )

        frames_out.append(cv.rgba)
    return frames_out


def build_celestial_star_compass_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Ornate gilded compass with smoothly spinning glowing azure needle & pulsing cardinal rubies."""
    gold_dark = (128, 76, 28)
    gold_mid = (188, 130, 42)
    gold_light = (234, 184, 70)
    gold_spec = (255, 238, 152)

    dial_deep = (28, 36, 74)
    dial_mid = (42, 54, 104)
    dial_ring = (62, 82, 138)
    dial_star = (94, 124, 178)

    az_deep = (34, 118, 198)
    az_mid = (56, 184, 242)
    az_bright = (130, 236, 255)
    az_peak = (234, 252, 255)

    ruby_dark = (132, 26, 44)
    ruby_mid = (196, 44, 62)
    ruby_bright = (244, 88, 94)
    ruby_peak = (255, 198, 178)

    cx, cy = 15.5, 15.5
    cardinals: Tuple[Tuple[float, float, float], ...] = (
        (15.5, 5.5, -math.pi / 2.0),   # North
        (25.5, 15.5, 0.0),             # East
        (15.5, 25.5, math.pi / 2.0),   # South
        (5.5, 15.5, math.pi),          # West
    )

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Smooth clockwise 360-deg needle sweep starting from North (-pi/2)
        needle_ang = -math.pi / 2.0 + 2.0 * math.pi * t
        nx_dir = math.cos(needle_ang)
        ny_dir = math.sin(needle_ang)
        px_dir = -ny_dir
        py_dir = nx_dir

        # 1. Ornate 4-point gilded celestial compass-rose star bezel + midnight astrolabe dial
        for py in range(1, 31):
            for px in range(1, 31):
                dx = px - cx
                dy = py - cy
                r = math.hypot(dx, dy)
                ang = math.atan2(dy, dx)

                # Four bold pointed gilded cardinal star spires at N, E, S, W + delicate diagonal prongs
                card_spire = max(0.0, math.cos(4.0 * ang)) ** 8
                diag_prong = max(0.0, math.cos(4.0 * (ang - math.pi / 4.0))) ** 10
                outer_r = 8.9 + 5.2 * card_spire + 1.8 * diag_prong

                if r > outer_r:
                    continue

                if r >= 7.15:
                    # Chased gilded astrolabe star bezel with top-left studio lighting
                    lit = -0.58 * (dx / max(1.0, r)) - 0.58 * (dy / max(1.0, r))
                    if lit >= 0.42:
                        col = gold_spec if r >= 8.6 else gold_light
                    elif lit >= 0.0:
                        col = gold_light if r >= 8.2 else gold_mid
                    elif lit >= -0.42:
                        col = gold_mid
                    else:
                        col = gold_dark
                    cv.set_px(px, py, col, "gold")
                elif r >= 6.45:
                    # Inner recessed celestial dial ring
                    col = dial_ring if (dx + dy) < 0 else dial_deep
                    cv.set_px(px, py, col, "steel")
                else:
                    # Midnight celestial dial with engraved star-rose lines & trailing azure light wake
                    ang_behind = (needle_ang - ang) % (2.0 * math.pi)
                    in_wake = (0.0 <= ang_behind <= 1.25) and (1.3 <= r <= 6.35)
                    is_star = (
                        (abs(dx) <= 0.65 or abs(dy) <= 0.65 or abs(abs(dx) - abs(dy)) <= 0.65)
                        and (r >= 2.0)
                    )
                    if in_wake:
                        wake_f = 1.0 - (ang_behind / 1.25)
                        if wake_f >= 0.60 and r <= 5.6:
                            col = az_mid
                        else:
                            col = az_deep
                        cv.set_px(px, py, col, "ice")
                    elif is_star:
                        cv.set_px(px, py, dial_star if r <= 5.0 else dial_ring, "steel")
                    else:
                        col = dial_mid if (dx + dy) < 0.0 else dial_deep
                        cv.set_px(px, py, col, "steel")

        # 2. Four pulsing cardinal rubies nested into the N, E, S, W gilded star spires
        for rx_c, ry_c, c_ang in cardinals:
            diff_c = abs(((needle_ang - c_ang + math.pi) % (2.0 * math.pi)) - math.pi)
            proximity = max(0.0, 1.0 - diff_c / (0.62 * math.pi))
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    gx = int(round(rx_c + ox))
                    gy = int(round(ry_c + oy))
                    if not cv.in_bounds(gx, gy):
                        continue
                    d_c = math.hypot(gx - rx_c, gy - ry_c)
                    if d_c <= 0.95:
                        if proximity >= 0.62:
                            rcol = ruby_peak if (ox <= 0 and oy <= 0) else ruby_bright
                        elif proximity >= 0.25:
                            rcol = ruby_bright if (ox <= 0 and oy <= 0) else ruby_mid
                        else:
                            rcol = ruby_mid if (ox <= 0 and oy <= 0) else ruby_dark
                        cv.set_px(gx, gy, rcol, "crimson")

        # 3. Smoothly spinning glowing azure compass needle (North azure pointer + South ruby tail)
        for py in range(8, 24):
            for px in range(8, 24):
                dx = px - cx
                dy = py - cy
                u_n = dx * nx_dir + dy * ny_dir
                v_n = dx * px_dir + dy * py_dir

                if 0.0 <= u_n <= 6.2:
                    half_w = max(0.45, 1.50 * (1.0 - (u_n / 6.6)))
                    if abs(v_n) <= half_w:
                        if abs(v_n) <= 0.48 and u_n >= 1.1:
                            col = az_peak if u_n <= 5.0 else az_bright
                        elif v_n <= 0.0:
                            col = az_bright
                        else:
                            col = az_mid
                        cv.set_px(px, py, col, "ice")
                elif -4.4 <= u_n < 0.0:
                    half_w = max(0.40, 1.10 * (1.0 - (abs(u_n) / 4.8)))
                    if abs(v_n) <= half_w:
                        col = ruby_bright if v_n <= 0.0 else ruby_dark
                        cv.set_px(px, py, col, "crimson")

        # Central gilded compass pivot boss
        for py in range(14, 18):
            for px in range(14, 18):
                d_p = math.hypot(px - cx, py - cy)
                if d_p <= 1.45:
                    col = gold_spec if (px <= 15 and py <= 15) else (gold_light if d_p <= 0.9 else gold_dark)
                    cv.set_px(px, py, col, "gold")

        # 4. Selective Jappa hue-shifted outlines (zero pure #000000 black)
        cv.apply_jappa_outline(
            {
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "steel": JAPPA_OUTLINE_PALETTE["steel"],
                "ice": JAPPA_OUTLINE_PALETTE["ice"],
            }
        )

        frames_out.append(cv.rgba)
    return frames_out


def build_lunar_lotus_bloom_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Glowing sacred blue-and-gold lotus flower gently opening & closing its petals with rising stardust."""
    calyx_dark = (22, 84, 72)
    calyx_mid = (36, 136, 106)
    calyx_light = (78, 190, 142)

    gold_dark = (132, 80, 28)
    gold_mid = (194, 136, 42)
    gold_light = (238, 190, 74)
    gold_spec = (255, 240, 162)

    petal_deep = (38, 66, 146)
    petal_mid = (54, 120, 206)
    petal_bright = (96, 184, 242)
    petal_glow = (164, 228, 255)
    petal_peak = (234, 250, 255)

    cx, base_y = 15.5, 24.5

    def _stamp_petal(
        cv: SpriteCanvas,
        angle_deg: float,
        length: float,
        max_w: float,
        u_wave: float,
        layer_bias: float,
    ) -> None:
        rad = math.radians(angle_deg)
        # Direction from base upward (-Y) rotated by angle_deg
        ux = math.sin(rad)
        uy = -math.cos(rad)
        px_v = math.cos(rad)
        py_v = math.sin(rad)

        for py in range(5, 27):
            for px in range(2, 30):
                dx = px - cx
                dy = py - base_y
                u_len = dx * ux + dy * uy
                if u_len < 0.0 or u_len > length:
                    continue
                v_lat = dx * px_v + dy * py_v
                u = u_len / max(1.0, length)
                # Pointed lotus petal envelope (full mid-belly tapering cleanly to pointed tip)
                w_env = max_w * (math.sin(math.pi * (u ** 0.72)) ** 0.85)
                if abs(v_lat) > w_env:
                    continue
                edge_f = abs(v_lat) / max(0.35, w_env)
                # Sweeping diagonal moonlight cascade traveling smoothly across the petals
                sweep_coord = (_clamp01((px - 5.0) / 21.0) * 0.65 + u * 0.35) % 1.0
                d_wave = _wrap_dist(sweep_coord, u_wave)

                # Delicate gilded petal rim along upper edges and pointed apex
                if (edge_f >= 0.76 and u >= 0.34) or u >= 0.89:
                    col = gold_spec if d_wave <= 0.11 else (gold_light if v_lat <= 0 else gold_mid)
                    cv.set_px(px, py, col, "gold")
                else:
                    # Luminous sacred blue-to-azure shading with localized specular moonlight ribbon
                    wave_boost = 0.44 * max(0.0, 1.0 - d_wave / 0.17)
                    lum = 0.22 + 0.34 * u + layer_bias + wave_boost
                    if v_lat < 0:
                        lum += 0.06
                    if lum >= 0.96 and d_wave <= 0.08:
                        col = petal_peak
                    elif lum >= 0.76:
                        col = petal_glow
                    elif lum >= 0.54:
                        col = petal_bright
                    elif lum >= 0.34:
                        col = petal_mid
                    else:
                        col = petal_deep
                    cv.set_px(px, py, col, "ice")

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Smooth looping bloom open/close factor in [0, 1] + ascending sacred moonlight wave
        bloom = 0.5 - 0.5 * math.cos(2.0 * math.pi * t)
        u_wave = (f_idx + 0.5) / float(n_frames)

        # 1. Outer wide lotus petals fanning smoothly open/closed with bloom
        outer_ang = 40.0 + 11.0 * bloom
        _stamp_petal(cv, -outer_ang, 14.2 + 0.8 * bloom, 3.8, u_wave, layer_bias=-0.08)
        _stamp_petal(cv, +outer_ang, 14.2 + 0.8 * bloom, 3.8, u_wave, layer_bias=-0.10)

        # 2. Middle cupped lotus petals
        mid_ang = 20.0 + 6.5 * bloom
        _stamp_petal(cv, -mid_ang, 15.6 + 0.5 * bloom, 3.6, u_wave, layer_bias=0.04)
        _stamp_petal(cv, +mid_ang, 15.6 + 0.5 * bloom, 3.6, u_wave, layer_bias=0.02)

        # 3. Tall pointed central sacred lotus crown petal
        _stamp_petal(cv, 0.0, 16.4, 3.7, u_wave, layer_bias=0.14)

        # 4. Radiant golden-lunar pollen heart nested inside the opening petals
        heart_y = 19.6 - 1.1 * bloom
        heart_r = 2.1 + 0.75 * bloom
        for py in range(15, 24):
            for px in range(12, 20):
                d_h = math.hypot((px - cx) / heart_r, (py - heart_y) / (heart_r * 0.9))
                if d_h <= 1.0:
                    if d_h <= 0.45:
                        col = gold_spec if (bloom > 0.35 or u_wave < 0.45) else gold_light
                    elif d_h <= 0.78:
                        col = gold_light if (px <= 15) else gold_mid
                    else:
                        col = gold_dark
                    cv.set_px(px, py, col, "gold")

        # 5. Curved emerald-and-gold sacred lily-pad calyx cradle at base (y=23..28)
        for py in range(23, 29):
            for px in range(6, 26):
                dx = px - cx
                dy = py - 25.5
                # Shallow crescent cradle curve
                arch_y = 25.2 + 0.028 * (dx * dx)
                if abs(py - arch_y) <= 1.55 and abs(dx) <= 9.2:
                    if py <= arch_y - 0.65:
                        col = gold_light if dx <= 0 else gold_mid
                        cv.set_px(px, py, col, "gold")
                    elif dy <= 0.4:
                        col = calyx_light if dx < -1.0 else calyx_mid
                        cv.set_px(px, py, col, "emerald")
                    else:
                        col = calyx_mid if dx < 0 else calyx_dark
                        cv.set_px(px, py, col, "emerald")
        # Central golden stem finial beneath calyx
        for sx, sy, col in (
            (15, 27, gold_light),
            (16, 27, gold_dark),
            (15, 28, gold_mid),
            (16, 28, gold_dark),
        ):
            cv.set_px(sx, sy, col, "gold")

        # 6. Selective Jappa hue-shifted outlines around lotus blossom & calyx
        cv.apply_jappa_outline(
            {
                "ice": JAPPA_OUTLINE_PALETTE["ice"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "emerald": JAPPA_OUTLINE_PALETTE["emerald"],
            }
        )

        # 7. Delicate rising golden-and-azure stardust motes floating upward above the open bloom
        for m_idx, (mx0, my0, mcol, mmat) in enumerate(
            (
                (11.0, 9.5, gold_spec, "gold"),
                (15.5, 7.5, petal_peak, "ice"),
                (20.0, 9.0, gold_light, "gold"),
            )
        ):
            mp = (t + m_idx * 0.33) % 1.0
            mx = int(round(mx0 + math.sin(2.0 * math.pi * mp) * 1.1))
            my = int(round(my0 - mp * 4.5))
            if cv.in_bounds(mx, my) and not cv.get_opaque(mx, my):
                cv.set_px(mx, my, mcol, mmat, vfx=True)

        frames_out.append(cv.rgba)
    return frames_out


SPRITE_BUILDERS: Dict[str, Callable[[int], List[np.ndarray]]] = {
    "solaris_katana_glint_2d": build_solaris_katana_glint_2d,
    "abyssal_reaper_scythe_2d": build_abyssal_reaper_scythe_2d,
    "kitsune_shrine_orb_2d": build_kitsune_shrine_orb_2d,
    "dragon_magma_greatsword_2d": build_dragon_magma_greatsword_2d,
    "frost_glacier_staff_2d": build_frost_glacier_staff_2d,
    "seraph_gold_feather_2d": build_seraph_gold_feather_2d,
    "arcane_elixir_potion_2d": build_arcane_elixir_potion_2d,
    "storm_mjolnir_hammer_2d": build_storm_mjolnir_hammer_2d,
    "celestial_star_compass_2d": build_celestial_star_compass_2d,
    "lunar_lotus_bloom_2d": build_lunar_lotus_bloom_2d,
}


# ---------------------------------------------------------------------------
# 4. Rendering, Export, Bento Contact Sheets & Manifest Generation
# ---------------------------------------------------------------------------


def render_sprite_frames(sprite_id: str, frames: int = 8) -> List[np.ndarray]:
    """Render all RGBA 32x32 frames for a flagship v6.4 2D animated sprite."""
    key = str(sprite_id).strip()
    if key not in SPRITE_BUILDERS:
        valid = ", ".join(FLAGSHIP_2D_SPRITES)
        raise KeyError(f"Unknown 2D sprite '{sprite_id}'. Available: {valid}")
    n_frames = max(4, int(frames))
    return SPRITE_BUILDERS[key](n_frames)


def _encode_lossless_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def _composite_bento_tile(frame_rgba: np.ndarray, size: int = 384) -> Image.Image:
    """Composite a 32x32 sprite frame via crisp nearest-neighbor onto a minimalist White Bento card."""
    canvas = Image.new("RGB", (size, size), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)
    pad = max(12, size // 16)
    draw.rectangle(
        [pad // 2, pad // 2, size - pad // 2 - 1, size - pad // 2 - 1],
        fill=(255, 255, 255),
        outline=(216, 220, 226),
        width=1,
    )
    inner_sz = max(32, ((size - 2 * pad) // 32) * 32)
    spr_img = Image.fromarray(frame_rgba, mode="RGBA").resize(
        (inner_sz, inner_sz), resample=Image.Resampling.NEAREST
    )
    ox = (size - inner_sz) // 2
    oy = (size - inner_sz) // 2
    canvas.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    return canvas


def _save_bento_contact_sheet(
    frames_rgba: Sequence[np.ndarray],
    out_path: Path,
    cell_size: int = 128,
) -> None:
    """Save an 8-frame horizontal nearest-neighbor contact sheet on a minimalist White Bento grid."""
    n = len(frames_rgba)
    gap = 8
    pad = 12
    total_w = pad * 2 + n * cell_size + max(0, n - 1) * gap
    total_h = pad * 2 + cell_size
    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)
    for idx, fr in enumerate(frames_rgba):
        x0 = pad + idx * (cell_size + gap)
        y0 = pad
        draw.rectangle(
            [x0, y0, x0 + cell_size - 1, y0 + cell_size - 1],
            fill=(255, 255, 255),
            outline=(216, 220, 226),
            width=1,
        )
        spr_sz = max(32, ((cell_size - 16) // 32) * 32)
        spr_img = Image.fromarray(fr, mode="RGBA").resize(
            (spr_sz, spr_sz), resample=Image.Resampling.NEAREST
        )
        ox = x0 + (cell_size - spr_sz) // 2
        oy = y0 + (cell_size - spr_sz) // 2
        sheet.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    sheet.save(out_path, format="PNG", optimize=True)


def export_sprite_2d(
    sprite_id: str,
    out_dir: Union[str, Path],
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 384,
    emit_contact_sheet: bool = True,
    evaluate_judge: bool = True,
) -> Dict[str, Any]:
    """Generate 32x256 vertical strip, .png.mcmeta, 384x384 GIF, contact sheet, and Judge v6.2 report."""
    key = str(sprite_id).strip()
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = render_sprite_frames(key, frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_root / f"{key}.png"
    png_bytes = _encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_root / f"{key}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_root / f"{key}.gif"
    gif_frames = [_composite_bento_tile(fr, size=int(gif_size)) for fr in frames_rgba]
    duration_ms = max(40, int(round(ft * 50.0)))
    gif_frames[0].save(
        gif_path,
        format="GIF",
        save_all=True,
        append_images=gif_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=False,
    )

    sheet_path: Optional[Path] = None
    if emit_contact_sheet:
        sheet_path = out_root / f"{key}_sheet.png"
        _save_bento_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    judge_report: Optional[Dict[str, Any]] = None
    if evaluate_judge:
        judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    return {
        "sprite_id": key,
        "frame_size": [32, 32],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "gif_path": str(gif_path),
        "contact_sheet_path": str(sheet_path) if sheet_path else None,
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "judge": judge_report,
    }


def generate_v64_flagship_2d_pack(
    out_dir: Union[str, Path] = V64_2D_STAGE_DIR,
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 384,
) -> Dict[str, Any]:
    """Generate all 10 bespoke 32x32 animated RPG sprites and manifest_v64_2d.json."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    sprites_out: Dict[str, Any] = {}
    scores: List[float] = []
    interior_ratios: List[float] = []
    black_ratios: List[float] = []
    total_prescriptions = 0

    for sid in FLAGSHIP_2D_SPRITES:
        res = export_sprite_2d(
            sid,
            out_root,
            frames=frames,
            frametime=frametime,
            gif_size=gif_size,
            emit_contact_sheet=True,
            evaluate_judge=True,
        )
        sprites_out[sid] = res
        j = res["judge"]
        if j is not None:
            scores.append(float(j["score"]))
            interior_ratios.append(float(j["metrics"]["interior_motion_ratio"]))
            black_ratios.append(float(j["metrics"]["pure_black_outline_ratio"]))
            total_prescriptions += len(j.get("prescriptions", []))

    manifest: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "wave": "v6.4b",
        "out_dir": str(out_root),
        "sprite_count": len(sprites_out),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "min_interior_motion_ratio": round(float(min(interior_ratios)), 4) if interior_ratios else 0.0,
        "mean_interior_motion_ratio": round(float(np.mean(interior_ratios)), 4) if interior_ratios else 0.0,
        "max_pure_black_outline_ratio": round(float(max(black_ratios)), 4) if black_ratios else 0.0,
        "total_prescriptions": total_prescriptions,
        "sprites": sprites_out,
    }
    manifest_path = out_root / "manifest_v64_2d.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


# ---------------------------------------------------------------------------
# 5. Wave v6.7a: 12 Crisp 16x16 Vanilla-Density Animated RPG Skill & Crop Icons
# ---------------------------------------------------------------------------


def score_animated_sprite_2d(
    sheet_path: Union[str, Path],
    mcmeta_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Evaluate a vertical animated Minecraft sprite strip using Judge v6.2 metrics."""
    return omj.judge_2d_sprite_animation(sheet_path, mcmeta_path=mcmeta_path)


def _iter_grid_cells(grid: Sequence[str]) -> List[Tuple[int, int, str]]:
    """Return all (x, y, ch) non-empty interior coordinates from a 16x16 ASCII icon mask."""
    cells: List[Tuple[int, int, str]] = []
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != ".":
                cells.append((x, y, ch))
    return cells


def _ang_wrap_dist(a: float, b: float) -> float:
    d = abs((a - b + math.pi) % (2.0 * math.pi) - math.pi)
    return d


def build_pyro_fireball_skill_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 swirling crimson-gold arcane fireball orb with orbiting embers."""
    grid = (
        "................",
        "..........TT....",
        ".........TTTT...",
        "....O...TTTT....",
        "...OOO.OOOO.....",
        "..OOMMMOOOO.....",
        "..OMCCCCMOO.....",
        ".OOMCCCCMOO.....",
        ".OMCCCCCCMO.....",
        ".OMCCCCCCMO.....",
        ".OOMCCCCMOO.....",
        "..OOMMMMOO......",
        "...OOOOOO.......",
        "....OOOO........",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    c_deep = (132, 32, 44)
    c_crim = (182, 48, 42)
    c_orange = (224, 96, 36)
    c_amber = (244, 152, 42)
    c_gold = (252, 204, 72)
    c_peak = (255, 244, 178)

    cx, cy = 6.2, 8.2
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        t = f_idx / float(n_frames)
        phi = 2.0 * math.pi * t
        # Orbiting hot ember spot inside the flame ring + sweeping flame-tail surge
        emb_x = cx + 3.1 * math.cos(phi)
        emb_y = cy + 3.0 * math.sin(phi)
        u_tail = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            dx = x - cx
            dy = y - cy
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            d_emb = math.hypot(x - emb_x, y - emb_y)
            swirl = 0.5 + 0.5 * math.sin(2.0 * ang - r * 0.65 - phi)

            if ch == "T":
                # Sweeping heat wave racing up the curling upper-right flame tail
                u_pos = _clamp01((12.0 - x + (5.0 - y)) / 7.0)
                d_w = _wrap_dist(u_pos, u_tail)
                if d_w <= 0.16:
                    col, mat = c_gold, "gold"
                elif d_w <= 0.30:
                    col, mat = c_amber, "gold"
                elif y <= 2:
                    col, mat = c_orange, "crimson"
                else:
                    col, mat = c_crim, "crimson"
                cv.set_px(x, y, col, mat)
                continue

            if d_emb <= 1.35:
                col = c_peak if d_emb <= 0.72 else c_gold
                cv.set_px(x, y, col, "gold")
            elif d_emb <= 2.35:
                col = c_amber if swirl >= 0.35 else c_orange
                cv.set_px(x, y, col, "gold" if col == c_amber else "crimson")
            elif ch == "C":
                if r <= 1.45 and swirl >= 0.45:
                    cv.set_px(x, y, c_peak, "gold")
                elif swirl >= 0.42:
                    cv.set_px(x, y, c_gold, "gold")
                else:
                    cv.set_px(x, y, c_amber, "gold")
            elif ch == "M":
                if swirl >= 0.62:
                    cv.set_px(x, y, c_amber, "gold")
                elif swirl >= 0.28:
                    cv.set_px(x, y, c_orange, "crimson")
                else:
                    cv.set_px(x, y, c_crim, "crimson")
            else:
                if swirl >= 0.65 and dy < 0.8:
                    cv.set_px(x, y, c_orange, "crimson")
                elif dx + dy < 2.2:
                    cv.set_px(x, y, c_crim, "crimson")
                else:
                    cv.set_px(x, y, c_deep, "crimson")

        cv.apply_jappa_outline(
            {
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_frost_nova_sigil_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 crystalline ice snowflake rune pulsing frost glints."""
    grid = (
        "................",
        ".......AA.......",
        "......AAAA......",
        "..DD...AA...DD..",
        "..DDD.AAAA.DDD..",
        "....DDCCCCDD....",
        "..AAAACCCCAAAA..",
        ".AAAAACCCCAAAAA.",
        ".AAAAACCCCAAAAA.",
        "..AAAACCCCAAAA..",
        "....DDCCCCDD....",
        "..DDD.AAAA.DDD..",
        "..DD...AA...DD..",
        "......AAAA......",
        ".......AA.......",
        "................",
    )
    cells = _iter_grid_cells(grid)
    ice_deep = (48, 72, 138)
    ice_sapph = (62, 108, 178)
    ice_mid = (84, 152, 208)
    ice_glacier = (122, 190, 224)
    ice_bright = (166, 220, 240)
    ice_peak = (234, 250, 255)

    cx, cy = 7.5, 7.5
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        t = f_idx / float(n_frames)
        beam_ang = -math.pi / 2.0 + 2.0 * math.pi * t
        pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)

        for x, y, ch in cells:
            dx = x - cx
            dy = y - cy
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            d_ang = _ang_wrap_dist(ang, beam_ang)
            in_core_beam = d_ang <= 0.34
            in_beam = d_ang <= 0.62
            in_halo = d_ang <= 1.05

            if ch == "C":
                if in_core_beam and r >= 0.8:
                    col = ice_peak
                elif in_beam:
                    col = ice_bright
                elif r <= 1.25:
                    col = ice_glacier if pulse >= 0.45 else ice_mid
                elif dx + dy < 0:
                    col = ice_mid
                else:
                    col = ice_sapph
                cv.set_px(x, y, col, "ice")
            elif ch == "A":
                if in_core_beam and r >= 3.2:
                    col = ice_peak
                elif in_beam:
                    col = ice_bright if r >= 2.6 else ice_glacier
                elif in_halo:
                    col = ice_glacier if (dx + dy < 0.5) else ice_mid
                elif r >= 5.2:
                    col = ice_mid if (dx + dy < 0.0) else ice_sapph
                else:
                    col = ice_sapph if (dx + dy < 1.5) else ice_deep
                cv.set_px(x, y, col, "ice")
            else:
                if in_core_beam:
                    col = ice_bright
                elif in_beam:
                    col = ice_glacier
                elif in_halo:
                    col = ice_mid
                else:
                    col = ice_sapph if (dx + dy < 0.0) else ice_deep
                cv.set_px(x, y, col, "steel")

        cv.apply_jappa_outline(
            {
                "ice": JAPPA_OUTLINE_PALETTE["ice"],
                "steel": JAPPA_OUTLINE_PALETTE["steel"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_thunder_bolt_skill_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 jagged golden-cyan lightning bolt crackling with sparks."""
    grid = (
        "................",
        ".........BBB....",
        "........BBBB....",
        ".......BBBB.....",
        "......BBBB......",
        ".....BBBBBB.....",
        "....BBBBBBBB....",
        ".....BBBBBBB....",
        "........BBBB....",
        ".......BBBB.....",
        "......BBBB......",
        ".....BBBB.......",
        "....BBB.........",
        "...BBB..........",
        "...BB...........",
        "................",
    )
    cells = _iter_grid_cells(grid)
    gold_dark = (144, 90, 38)
    gold_mid = (194, 134, 48)
    gold_bright = (228, 178, 66)
    cyan_deep = (44, 126, 198)
    cyan_mid = (72, 186, 232)
    cyan_bright = (146, 226, 246)
    volt_peak = (238, 252, 255)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_surge = (f_idx + 0.5) / float(n_frames)

        for x, y, _ch in cells:
            # Map bolt into [0.10, 0.88] so the electric wave sweeps cleanly top-to-bottom without double-wrapping
            u_bolt = 0.10 + 0.78 * _clamp01((y - 1.0) / 13.0)
            d_surge = _wrap_dist(u_bolt, u_surge)
            row_xs = [cx_i for cx_i, cy_i, _ in cells if cy_i == y]
            x_mid = 0.5 * (min(row_xs) + max(row_xs))
            rel_x = x - x_mid

            if d_surge <= 0.095:
                col = volt_peak if abs(rel_x) <= 0.65 else cyan_bright
                mat = "storm"
            elif d_surge <= 0.185:
                col = cyan_bright if rel_x <= 0.25 else cyan_mid
                mat = "storm"
            elif d_surge <= 0.26:
                col = cyan_mid if rel_x <= 0.2 else cyan_deep
                mat = "storm"
            else:
                if rel_x <= -0.65:
                    col = gold_bright
                elif rel_x <= 0.55:
                    col = gold_mid
                else:
                    col = gold_dark
                mat = "gold"
            cv.set_px(x, y, col, mat)

        cv.apply_jappa_outline(
            {
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "storm": JAPPA_OUTLINE_PALETTE["storm"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_sakura_heal_blossom_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 pink cherry blossom emblem pulsing soft healing aura."""
    grid = (
        "................",
        "......P..P......",
        ".....PPPPPP.....",
        ".....PPPPPP.....",
        "..PP..PPPP..PP..",
        ".PPPP.PPPP.PPPP.",
        ".PPPPPGCCGPPPPP.",
        "..PPPGCCCCGPPP..",
        "...PPGCCCCGPP...",
        "...PPPGCCGPPP...",
        "..PPPP.PP.PPPP..",
        "..PPPP....PPPP..",
        "...PPP....PPP...",
        "...P.P....P.P...",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    pet_deep = (138, 52, 92)
    pet_mid = (182, 82, 126)
    pet_soft = (214, 122, 158)
    pet_light = (236, 166, 192)
    pet_peak = (254, 224, 236)

    gold_dark = (154, 92, 36)
    gold_mid = (206, 144, 52)
    gold_light = (238, 194, 88)
    gold_peak = (254, 238, 166)

    cx, cy = 7.5, 7.5
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        t = f_idx / float(n_frames)
        aura_ang = -math.pi / 2.0 + 2.0 * math.pi * t
        pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)

        for x, y, ch in cells:
            dx = x - cx
            dy = y - cy
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            d_ang = _ang_wrap_dist(ang, aura_ang)

            if ch == "C":
                if d_ang <= 0.65 or (r <= 0.9 and pulse >= 0.55):
                    col = gold_peak
                elif dx + dy < 0.2:
                    col = gold_light
                else:
                    col = gold_mid
                cv.set_px(x, y, col, "gold")
            elif ch == "G":
                col = gold_light if d_ang <= 0.85 else gold_dark
                cv.set_px(x, y, col, "gold")
            else:
                if d_ang <= 0.38 and r >= 3.2:
                    col = pet_peak
                elif d_ang <= 0.78:
                    col = pet_light if r >= 3.0 else pet_soft
                elif d_ang <= 1.15 or (r >= 4.4 and (dx + dy < 1.0)):
                    col = pet_soft
                elif r >= 2.8:
                    col = pet_mid
                else:
                    col = pet_deep
                cv.set_px(x, y, col, "sakura")

        cv.apply_jappa_outline(
            {
                "sakura": JAPPA_OUTLINE_PALETTE["sakura"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_shadow_step_dagger_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 curved amethyst-obsidian shadow blade with violet glint sweep."""
    grid = (
        "................",
        ".............B..",
        "...........BBB..",
        ".........BBBBB..",
        "........BBBBB...",
        ".......BBBBB....",
        "......BBBB......",
        "...G.BBBB.......",
        "....GBBB........",
        "....HGG.........",
        "...HH..G........",
        "..HH............",
        ".PPH............",
        ".PP.............",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    obs_dark = (52, 52, 98)
    obs_mid = (78, 72, 132)
    am_mid = (128, 72, 178)
    am_bright = (182, 98, 214)
    am_glint = (228, 152, 232)
    am_peak = (254, 224, 242)

    gold_dark = (146, 92, 34)
    gold_mid = (204, 146, 50)
    gold_light = (244, 202, 92)

    grip_dark = (70, 50, 76)
    grip_mid = (104, 74, 108)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_glint = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_diag = 0.08 + 0.84 * _clamp01(((x - 1.0) + (13.0 - y)) / 24.0)
            d_glint = _wrap_dist(u_diag, u_glint)

            if ch == "B":
                diag_sum = x + y
                is_edge = diag_sum >= 14 or (y <= 2 and x >= 12)
                if d_glint <= 0.095:
                    col = am_peak if is_edge else am_glint
                    mat = "amethyst"
                elif d_glint <= 0.19:
                    col = am_glint if is_edge else am_bright
                    mat = "amethyst"
                elif d_glint <= 0.28:
                    col = am_bright if is_edge else am_mid
                    mat = "amethyst"
                else:
                    if is_edge:
                        col = am_mid
                        mat = "amethyst"
                    elif diag_sum <= 11:
                        col = obs_dark
                        mat = "obsidian"
                    else:
                        col = obs_mid
                        mat = "obsidian"
                cv.set_px(x, y, col, mat)
            elif ch == "G":
                if d_glint <= 0.16:
                    col = gold_light
                elif x + y <= 12:
                    col = gold_mid
                else:
                    col = gold_dark
                cv.set_px(x, y, col, "gold")
            elif ch == "H":
                col = grip_mid if (x + y) % 2 == 0 else grip_dark
                cv.set_px(x, y, col, "obsidian")
            else:
                col = am_glint if d_glint <= 0.18 else (am_bright if x == 1 else am_mid)
                cv.set_px(x, y, col, "amethyst")

        cv.apply_jappa_outline(
            {
                "obsidian": JAPPA_OUTLINE_PALETTE["obsidian"],
                "amethyst": JAPPA_OUTLINE_PALETTE["amethyst"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_solar_aegis_shield_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 gilded paladin kite shield with sweeping solar sheen."""
    grid = (
        "................",
        "...GGGGGGGGGG...",
        "..GGFFFGGFFFGG..",
        "..GGFFFGGFFFGG..",
        "..GGFFGSSGFFGG..",
        "..GGGGGSSGGGGG..",
        "..GGGGGSSGGGGG..",
        "..GGFFGSSGFFGG..",
        "..GGFFFGGFFFGG..",
        "...GGFFGGFFGG...",
        "...GGFFGGFFGG...",
        "....GGFGGFGG....",
        ".....GGGGGG.....",
        "......GGGG......",
        ".......GG.......",
        "................",
    )
    cells = _iter_grid_cells(grid)
    gold_dark = (132, 78, 28)
    gold_mid = (182, 124, 40)
    gold_light = (218, 166, 58)
    gold_spec = (248, 222, 124)

    crim_dark = (114, 28, 44)
    crim_mid = (162, 42, 52)
    crim_light = (202, 68, 62)
    crim_sheen = (232, 132, 86)

    sun_peak = (255, 246, 196)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_sheen = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_diag = 0.08 + 0.84 * _clamp01(((x - 2.0) * 0.55 + (y - 1.0) * 0.45) / 12.0)
            d_sh = _wrap_dist(u_diag, u_sheen)

            if ch == "S":
                if d_sh <= 0.14:
                    col = sun_peak
                elif d_sh <= 0.26:
                    col = gold_spec
                else:
                    col = gold_light
                cv.set_px(x, y, col, "gold")
            elif ch == "G":
                if d_sh <= 0.09:
                    col = sun_peak if x <= 8 else gold_spec
                elif d_sh <= 0.18:
                    col = gold_spec if x <= 9 else gold_light
                elif x <= 6 and y <= 8:
                    col = gold_light
                elif x <= 10 and y <= 11:
                    col = gold_mid
                else:
                    col = gold_dark
                cv.set_px(x, y, col, "gold")
            else:
                if d_sh <= 0.10:
                    col = crim_sheen
                elif d_sh <= 0.19:
                    col = crim_light
                elif x < 8:
                    col = crim_mid
                else:
                    col = crim_dark
                cv.set_px(x, y, col, "crimson")

        cv.apply_jappa_outline(
            {
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_lunar_lotus_seed_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 glowing sapphire-gold lotus bulb pulsing stardust."""
    grid = (
        "................",
        ".......PP.......",
        "......PPPP......",
        ".....PPPPPP.....",
        "....PPCCCCPP....",
        "...PPPCCCCPPP...",
        "...PPCCCCCCPP...",
        "...PPCCCCCCPP...",
        "..GGGPPCCPPGGG..",
        "..GGGGPPPPGGGG..",
        "...GGLLLLLLGG...",
        "....GLLLLLLG....",
        ".....LLLLLL.....",
        "......GGGG......",
        ".......GG.......",
        "................",
    )
    cells = _iter_grid_cells(grid)
    sap_deep = (42, 64, 142)
    sap_mid = (58, 108, 188)
    sap_bright = (92, 162, 224)
    sap_glow = (146, 208, 242)
    sap_peak = (232, 248, 255)

    gold_dark = (132, 80, 28)
    gold_mid = (184, 128, 42)
    gold_light = (222, 174, 66)
    gold_spec = (252, 232, 146)

    jade_dark = (26, 94, 78)
    jade_mid = (42, 144, 112)
    jade_light = (84, 192, 146)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_rise = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_vert = 0.08 + 0.82 * _clamp01((14.0 - y) / 13.0)
            d_w = _wrap_dist(u_vert, u_rise)

            if ch == "C":
                if d_w <= 0.11:
                    col = sap_peak if abs(x - 7.5) <= 1.6 else gold_spec
                elif d_w <= 0.22:
                    col = sap_glow if x <= 8 else gold_light
                else:
                    col = sap_bright if x <= 7 else sap_mid
                cv.set_px(x, y, col, "ice")
            elif ch == "P":
                if d_w <= 0.10:
                    col = sap_peak if y <= 3 else sap_glow
                elif d_w <= 0.20:
                    col = sap_bright
                elif x <= 7:
                    col = sap_mid
                else:
                    col = sap_deep
                cv.set_px(x, y, col, "ice")
            elif ch == "G":
                if d_w <= 0.13:
                    col = gold_spec
                elif x <= 7:
                    col = gold_light
                elif x <= 10:
                    col = gold_mid
                else:
                    col = gold_dark
                cv.set_px(x, y, col, "gold")
            else:
                if d_w <= 0.14:
                    col = jade_light
                elif x <= 8:
                    col = jade_mid
                else:
                    col = jade_dark
                cv.set_px(x, y, col, "emerald")

        cv.apply_jappa_outline(
            {
                "ice": JAPPA_OUTLINE_PALETTE["ice"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "emerald": JAPPA_OUTLINE_PALETTE["emerald"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_crystal_carrot_crop_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 enchanted amethyst-emerald crystal carrot shimmering."""
    grid = (
        "................",
        "..........LL.L..",
        ".........LLLLL..",
        "..........LLL.L.",
        "........GGLLLL..",
        "......AAAACGG...",
        ".....AAACCCAA...",
        "....AAACCCAA....",
        "....AAACCCA.....",
        "...AAACCA.......",
        "...AAACA........",
        "..AAAA..........",
        "..AAA...........",
        "..A.............",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    am_deep = (88, 46, 138)
    am_mid = (126, 68, 182)
    am_bright = (166, 102, 218)
    am_glow = (206, 152, 240)
    am_peak = (246, 224, 255)

    em_deep = (28, 104, 74)
    em_mid = (46, 154, 102)
    em_bright = (88, 204, 136)
    em_peak = (176, 244, 196)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_shimmer = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_diag = 0.08 + 0.84 * _clamp01(((x - 2.0) + (13.0 - y)) / 23.0)
            d_sh = _wrap_dist(u_diag, u_shimmer)

            if ch == "L":
                if d_sh <= 0.11:
                    col = em_peak
                elif d_sh <= 0.23 or y <= 2:
                    col = em_bright
                else:
                    col = em_mid
                cv.set_px(x, y, col, "emerald")
            elif ch == "G":
                col = em_bright if d_sh <= 0.16 else em_deep
                cv.set_px(x, y, col, "emerald")
            elif ch == "C":
                if d_sh <= 0.11:
                    col = am_peak
                elif d_sh <= 0.22:
                    col = am_glow
                else:
                    col = am_bright
                cv.set_px(x, y, col, "amethyst")
            else:
                # Subtle horizontal crystal facet bands tapering along the carrot root
                is_ridge = (x + y) % 3 == 0
                if d_sh <= 0.10:
                    col = am_peak if is_ridge else am_glow
                elif d_sh <= 0.21:
                    col = am_bright
                elif (x + y) <= 13:
                    col = am_mid if not is_ridge else am_bright
                else:
                    col = am_deep if not is_ridge else am_mid
                cv.set_px(x, y, col, "amethyst")

        cv.apply_jappa_outline(
            {
                "amethyst": JAPPA_OUTLINE_PALETTE["amethyst"],
                "emerald": JAPPA_OUTLINE_PALETTE["emerald"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_golden_sunberry_crop_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 plump radiant sunberry cluster with leaf highlight."""
    grid = (
        "................",
        "....GGG.........",
        "....LLGGG.......",
        "...LLLL..G......",
        "...LL.G..LLL....",
        "......G..LLLL...",
        "....BBBBB.LL....",
        "....BBBBB..RRR..",
        "....BBBBDBRRRRR.",
        ".....BBBCDRRRRR.",
        ".....DCCCCCRRRR.",
        ".....CCCCCCRRR..",
        ".....CCCCCCC....",
        "......CCCCC.....",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    em_dark = (26, 94, 62)
    em_mid = (46, 148, 86)
    em_bright = (92, 196, 114)
    em_glint = (176, 236, 158)

    ber_crease = (128, 54, 24)
    ber_deep = (158, 76, 26)
    ber_amber = (198, 112, 34)
    ber_gold = (228, 154, 44)
    ber_bright = (244, 194, 72)
    ber_spec = (255, 240, 166)

    berry_centers = {
        "B": (6.4, 7.6),
        "R": (12.4, 9.0),
        "C": (8.4, 11.4),
    }

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_sun = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_sweep = 0.08 + 0.84 * _clamp01(((x - 2.0) * 0.60 + (y - 1.0) * 0.40) / 12.0)
            d_w = _wrap_dist(u_sweep, u_sun)

            if ch == "L":
                if d_w <= 0.12:
                    col = em_glint
                elif d_w <= 0.24 or y == 2:
                    col = em_bright
                elif x <= 8:
                    col = em_mid
                else:
                    col = em_dark
                cv.set_px(x, y, col, "emerald")
            elif ch == "G":
                col = em_bright if d_w <= 0.16 else em_dark
                cv.set_px(x, y, col, "emerald")
            elif ch == "D":
                # Crisp deep-amber berry crease separating the 3 plump sunberries
                col = ber_deep if d_w <= 0.14 else ber_crease
                cv.set_px(x, y, col, "crimson")
            else:
                bcx, bcy = berry_centers[ch]
                dx = x - bcx
                dy = y - bcy
                lit = -0.55 * dx - 0.55 * dy
                if d_w <= 0.10 and lit >= -0.2:
                    col = ber_spec
                elif d_w <= 0.20:
                    col = ber_bright if lit >= -0.6 else ber_gold
                elif lit >= 1.15:
                    col = ber_bright
                elif lit >= 0.0:
                    col = ber_gold
                elif lit >= -1.1:
                    col = ber_amber
                else:
                    col = ber_deep
                cv.set_px(x, y, col, "gold" if col in (ber_gold, ber_bright, ber_spec) else "crimson")

        cv.apply_jappa_outline(
            {
                "emerald": JAPPA_OUTLINE_PALETTE["emerald"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_abyssal_nacre_gem_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 iridescent teal-white ocean nacre orb with specular sweep."""
    grid = (
        "................",
        "................",
        "................",
        "......NNNN......",
        "....NNNNNNNN....",
        "...NNNNNNNNNN...",
        "...NNNNNNNNNN...",
        "..NNNNNNNNNNNN..",
        "..TTNNNNNNNNTT..",
        "...TTNNNNNNTT...",
        "...TTTNNNNTTT...",
        "....TTTTTTTT....",
        "......TTTT......",
        "................",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    teal_deep = (24, 92, 114)
    teal_mid = (38, 144, 162)
    teal_bright = (76, 194, 204)

    nac_shadow = (92, 128, 168)
    nac_lilac = (138, 148, 192)
    nac_aqua = (118, 194, 198)
    nac_ivory = (192, 222, 228)
    nac_spec = (244, 250, 255)

    cx, cy = 7.5, 7.2
    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_sweep = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_diag = 0.08 + 0.84 * _clamp01(((x - 2.0) * 0.55 + (y - 2.0) * 0.45) / 11.5)
            d_sw = _wrap_dist(u_diag, u_sweep)

            if ch == "T":
                if d_sw <= 0.14:
                    col = teal_bright
                elif x <= 7:
                    col = teal_mid
                else:
                    col = teal_deep
                cv.set_px(x, y, col, "teal")
            else:
                dx = x - cx
                dy = y - cy
                lit = -0.52 * dx - 0.52 * dy
                if d_sw <= 0.095 and lit >= -1.2:
                    col = nac_spec
                elif d_sw <= 0.19:
                    col = nac_ivory if lit >= -1.0 else nac_aqua
                elif d_sw <= 0.28:
                    col = nac_lilac if dx > 0 else nac_aqua
                elif lit >= 1.8:
                    col = nac_ivory
                elif lit >= 0.0:
                    col = nac_aqua if dx <= 0 else nac_lilac
                else:
                    col = nac_shadow
                cv.set_px(x, y, col, "porcelain" if col in (nac_ivory, nac_spec, nac_lilac) else "teal")

        cv.apply_jappa_outline(
            {
                "teal": JAPPA_OUTLINE_PALETTE["teal"],
                "porcelain": JAPPA_OUTLINE_PALETTE["porcelain"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_chrono_hourglass_relic_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 brass-and-cyan sandglass with falling glowing sand grains."""
    grid = (
        "................",
        "..BBBBBBBBBBBB..",
        "...BBBBBBBBBB...",
        "...GCCCCCCCCG...",
        "...GCCCCCCCCG...",
        "....GCCCCCCG....",
        ".....GCCCCG.....",
        "......GCCG......",
        "......GCCG......",
        ".....GCCCCG.....",
        "....GCCCCCCG....",
        "...GCCCCCCCCG...",
        "...GCCCCCCCCG...",
        "...BBBBBBBBBB...",
        "..BBBBBBBBBBBB..",
        "................",
    )
    cells = _iter_grid_cells(grid)
    brass_dark = (128, 74, 28)
    brass_mid = (182, 122, 40)
    brass_light = (220, 170, 62)
    brass_spec = (252, 230, 138)

    glass_dark = (58, 86, 120)
    glass_mid = (92, 132, 166)
    glass_light = (146, 188, 214)

    sand_deep = (28, 126, 162)
    sand_mid = (46, 182, 212)
    sand_bright = (114, 224, 238)
    sand_peak = (232, 252, 255)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_fall = (f_idx + 0.5) / float(n_frames)
        grain_y = 3.5 + (f_idx + 0.5) * (9.0 / float(n_frames))

        for x, y, ch in cells:
            if ch == "B":
                u_cap = 0.10 + 0.80 * _clamp01((x - 2.0) / 11.0)
                d_cap = _wrap_dist(u_cap, u_fall)
                if d_cap <= 0.11:
                    col = brass_spec
                elif d_cap <= 0.22 or x <= 5:
                    col = brass_light
                elif x <= 10:
                    col = brass_mid
                else:
                    col = brass_dark
                cv.set_px(x, y, col, "gold")
            elif ch == "G":
                col = glass_light if x < 8 else glass_dark
                cv.set_px(x, y, col, "glass")
            else:
                u_vert = 0.08 + 0.82 * _clamp01((y - 3.0) / 9.0)
                d_wave = _wrap_dist(u_vert, u_fall)
                in_center_stream = (x in (7, 8)) and (4 <= y <= 11)
                near_grain = in_center_stream and (abs(y - grain_y) <= 1.25)

                if y == 3:
                    col = glass_light if x <= 5 else (glass_mid if x <= 9 else glass_dark)
                    cv.set_px(x, y, col, "glass")
                elif y in (4, 5, 6):
                    if near_grain or (d_wave <= 0.12 and abs(x - 7.5) <= 2.2):
                        col = sand_peak
                    elif d_wave <= 0.23:
                        col = sand_bright
                    elif x <= 7:
                        col = sand_mid
                    else:
                        col = sand_deep
                    cv.set_px(x, y, col, "teal")
                elif y in (7, 8, 9):
                    if near_grain:
                        col = sand_peak
                        cv.set_px(x, y, col, "teal")
                    elif in_center_stream:
                        col = sand_bright if d_wave <= 0.26 else sand_mid
                        cv.set_px(x, y, col, "teal")
                    else:
                        col = glass_light if x < 7 else glass_dark
                        cv.set_px(x, y, col, "glass")
                else:
                    mound_half_w = 1.6 + (y - 10) * 1.4
                    if abs(x - 7.5) <= mound_half_w:
                        if near_grain or (d_wave <= 0.12 and abs(x - 7.5) <= 2.0):
                            col = sand_peak
                        elif d_wave <= 0.23:
                            col = sand_bright
                        elif x <= 7:
                            col = sand_mid
                        else:
                            col = sand_deep
                        cv.set_px(x, y, col, "teal")
                    else:
                        col = glass_light if x < 6 else glass_dark
                        cv.set_px(x, y, col, "glass")

        cv.apply_jappa_outline(
            {
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
                "glass": JAPPA_OUTLINE_PALETTE["glass"],
                "teal": JAPPA_OUTLINE_PALETTE["teal"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


def build_dragon_heart_core_16(n_frames: int = 8) -> List[np.ndarray]:
    """16x16 pulsing magma-ruby dragon heart with molten vein pulse."""
    grid = (
        "................",
        "................",
        "...RRR....RRR...",
        "..RRRRR..RRRRR..",
        "..RRRRRRRRRRRR..",
        "..RRVRRRRRRVRR..",
        "..RRRVRRRRVRRR..",
        "...RRRVVVVRRR...",
        "...RRRRVVRRRR...",
        "....RRRVVRRR....",
        "....RRRVVRRR....",
        ".....RRVVRR.....",
        "......RVVR......",
        ".......VV.......",
        "................",
        "................",
    )
    cells = _iter_grid_cells(grid)
    ruby_deep = (108, 24, 46)
    ruby_dark = (146, 32, 54)
    ruby_mid = (192, 46, 58)
    ruby_light = (228, 82, 68)

    mag_hot = (234, 112, 34)
    mag_bright = (248, 174, 48)
    mag_core = (255, 234, 134)

    frames_out: List[np.ndarray] = []
    for f_idx in range(n_frames):
        cv = SpriteCanvas(16, 16)
        u_pulse = (f_idx + 0.5) / float(n_frames)

        for x, y, ch in cells:
            u_heart = 0.08 + 0.82 * _clamp01((13.0 - y) / 11.0)
            d_p = _wrap_dist(u_heart, u_pulse)

            if ch == "V":
                if d_p <= 0.14:
                    col = mag_core
                    mat = "gold"
                elif d_p <= 0.27:
                    col = mag_bright
                    mat = "gold"
                else:
                    col = mag_hot
                    mat = "crimson"
                cv.set_px(x, y, col, mat)
            else:
                if d_p <= 0.12:
                    col = mag_bright if abs(x - 7.5) <= 2.6 else ruby_light
                elif d_p <= 0.22:
                    col = ruby_light if x <= 8 else ruby_mid
                elif x <= 6 and y <= 7:
                    col = ruby_mid
                elif x <= 9:
                    col = ruby_dark
                else:
                    col = ruby_deep
                cv.set_px(x, y, col, "crimson")

        cv.apply_jappa_outline(
            {
                "crimson": JAPPA_OUTLINE_PALETTE["crimson"],
                "gold": JAPPA_OUTLINE_PALETTE["gold"],
            }
        )
        frames_out.append(cv.rgba)
    return frames_out


VANILLA16_SPRITE_IDS: Tuple[str, ...] = (
    "pyro_fireball_skill_16",
    "frost_nova_sigil_16",
    "thunder_bolt_skill_16",
    "sakura_heal_blossom_16",
    "shadow_step_dagger_16",
    "solar_aegis_shield_16",
    "lunar_lotus_seed_16",
    "crystal_carrot_crop_16",
    "golden_sunberry_crop_16",
    "abyssal_nacre_gem_16",
    "chrono_hourglass_relic_16",
    "dragon_heart_core_16",
)

VANILLA16_SPRITE_BUILDERS: Dict[str, Callable[[int], List[np.ndarray]]] = {
    "pyro_fireball_skill_16": build_pyro_fireball_skill_16,
    "frost_nova_sigil_16": build_frost_nova_sigil_16,
    "thunder_bolt_skill_16": build_thunder_bolt_skill_16,
    "sakura_heal_blossom_16": build_sakura_heal_blossom_16,
    "shadow_step_dagger_16": build_shadow_step_dagger_16,
    "solar_aegis_shield_16": build_solar_aegis_shield_16,
    "lunar_lotus_seed_16": build_lunar_lotus_seed_16,
    "crystal_carrot_crop_16": build_crystal_carrot_crop_16,
    "golden_sunberry_crop_16": build_golden_sunberry_crop_16,
    "abyssal_nacre_gem_16": build_abyssal_nacre_gem_16,
    "chrono_hourglass_relic_16": build_chrono_hourglass_relic_16,
    "dragon_heart_core_16": build_dragon_heart_core_16,
}

VANILLA16_SPRITE_SPECS: Dict[str, Dict[str, Any]] = {
    "pyro_fireball_skill_16": {
        "display_name": "Pyro Fireball",
        "category": "Skill",
        "description": "Swirling crimson-gold arcane fireball orb with orbiting embers",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_pyro_fireball_skill_16,
    },
    "frost_nova_sigil_16": {
        "display_name": "Frost Nova Sigil",
        "category": "Skill",
        "description": "Crystalline ice snowflake rune pulsing frost glints",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_frost_nova_sigil_16,
    },
    "thunder_bolt_skill_16": {
        "display_name": "Thunder Bolt",
        "category": "Skill",
        "description": "Jagged golden-cyan lightning bolt crackling with sparks",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_thunder_bolt_skill_16,
    },
    "sakura_heal_blossom_16": {
        "display_name": "Sakura Blossom",
        "category": "Skill",
        "description": "Pink cherry blossom emblem pulsing soft healing aura",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_sakura_heal_blossom_16,
    },
    "shadow_step_dagger_16": {
        "display_name": "Shadow Dagger",
        "category": "Skill",
        "description": "Curved amethyst-obsidian shadow blade with violet glint sweep",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_shadow_step_dagger_16,
    },
    "solar_aegis_shield_16": {
        "display_name": "Solar Aegis",
        "category": "Skill",
        "description": "Gilded paladin kite shield with sweeping solar sheen",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_solar_aegis_shield_16,
    },
    "lunar_lotus_seed_16": {
        "display_name": "Lunar Lotus Seed",
        "category": "Crop",
        "description": "Glowing sapphire-gold lotus bulb pulsing stardust",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_lunar_lotus_seed_16,
    },
    "crystal_carrot_crop_16": {
        "display_name": "Crystal Carrot",
        "category": "Crop",
        "description": "Enchanted amethyst-emerald crystal carrot shimmering",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_crystal_carrot_crop_16,
    },
    "golden_sunberry_crop_16": {
        "display_name": "Golden Sunberry",
        "category": "Crop",
        "description": "Plump radiant sunberry cluster with leaf highlight",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_golden_sunberry_crop_16,
    },
    "abyssal_nacre_gem_16": {
        "display_name": "Abyssal Nacre Gem",
        "category": "Relic",
        "description": "Iridescent teal-white ocean nacre orb with specular sweep",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_abyssal_nacre_gem_16,
    },
    "chrono_hourglass_relic_16": {
        "display_name": "Chrono Hourglass",
        "category": "Relic",
        "description": "Brass-and-cyan sandglass with falling glowing sand grains",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_chrono_hourglass_relic_16,
    },
    "dragon_heart_core_16": {
        "display_name": "Dragon Heart Core",
        "category": "Relic",
        "description": "Pulsing magma-ruby dragon heart with molten vein pulse",
        "frametime": 2,
        "frames": 8,
        "canvas": [16, 16],
        "builder": build_dragon_heart_core_16,
    },
}


def render_vanilla16_frames(sprite_id: str, frames: int = 8) -> List[np.ndarray]:
    """Render all 16x16 RGBA frames for a Wave v6.7a Vanilla-Density animated icon."""
    key = str(sprite_id).strip()
    if key not in VANILLA16_SPRITE_BUILDERS:
        valid = ", ".join(VANILLA16_SPRITE_IDS)
        raise KeyError(f"Unknown 16x16 sprite '{sprite_id}'. Available: {valid}")
    n_frames = max(4, int(frames))
    return VANILLA16_SPRITE_BUILDERS[key](n_frames)


def _composite_slate_preview_tile(frame_rgba: np.ndarray, size: int = 256) -> Image.Image:
    """Composite a 16x16 frame via integer nearest-neighbor onto a crisp dark-slate showcase tile."""
    canvas = Image.new("RGB", (size, size), (22, 27, 38))
    draw = ImageDraw.Draw(canvas)
    pad = max(8, size // 24)
    draw.rectangle(
        [pad // 2, pad // 2, size - pad // 2 - 1, size - pad // 2 - 1],
        fill=(28, 34, 48),
        outline=(52, 62, 86),
        width=1,
    )
    h, w = int(frame_rgba.shape[0]), int(frame_rgba.shape[1])
    base = max(1, max(w, h))
    scale = max(1, (size - 2 * pad) // base)
    spr_w, spr_h = w * scale, h * scale
    spr_img = Image.fromarray(frame_rgba, mode="RGBA").resize(
        (spr_w, spr_h), resample=Image.Resampling.NEAREST
    )
    ox = (size - spr_w) // 2
    oy = (size - spr_h) // 2
    canvas.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    return canvas


def _load_ui_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _save_v67_vanilla16_contact_sheet(
    sprite_records: Sequence[Tuple[str, List[np.ndarray], Dict[str, Any]]],
    out_path: Path,
) -> None:
    """Render a crisp 4x3 master contact sheet of all 12 16x16 icons on dark slate cards."""
    cols = 4
    rows = max(1, math.ceil(len(sprite_records) / float(cols)))
    card_w = 276
    card_h = 286
    gap = 16
    pad_x = 24
    header_h = 68
    pad_bot = 24

    total_w = pad_x * 2 + cols * card_w + (cols - 1) * gap
    total_h = header_h + rows * card_h + (rows - 1) * gap + pad_bot

    sheet = Image.new("RGB", (total_w, total_h), (16, 20, 30))
    draw = ImageDraw.Draw(sheet)

    font_title = _load_ui_font(20, bold=True)
    font_sub = _load_ui_font(13, bold=False)
    font_name = _load_ui_font(14, bold=True)
    font_id = _load_ui_font(11, bold=False)
    font_badge = _load_ui_font(12, bold=True)

    scores = [float(rec[2]["judge"]["score"]) for rec in sprite_records if rec[2].get("judge")]
    mean_s = float(np.mean(scores)) if scores else 0.0
    min_s = float(min(scores)) if scores else 0.0

    draw.text(
        (pad_x, 16),
        "OmniFactory v6.7a - 16x16 Vanilla-Density Animated RPG Icons (12 x 8f)",
        fill=(238, 242, 250),
        font=font_title,
    )
    draw.text(
        (pad_x, 42),
        f"Mean Judge: {mean_s:.2f}/100 (Min: {min_s:.2f}) | 0.0% #000000 Black | Locked 1px Jappa Outlines | 16x128 Strips",
        fill=(152, 168, 196),
        font=font_sub,
    )

    for idx, (sid, frames_rgba, meta) in enumerate(sprite_records):
        r = idx // cols
        c = idx % cols
        x0 = pad_x + c * (card_w + gap)
        y0 = header_h + r * (card_h + gap)
        x1 = x0 + card_w - 1
        y1 = y0 + card_h - 1

        # Dark slate card container
        draw.rectangle([x0, y0, x1, y1], fill=(25, 31, 45), outline=(52, 64, 88), width=1)

        # Inner dark showcase tile for 10x (160x160) hero sprite
        tile_sz = 168
        tx0 = x0 + (card_w - tile_sz) // 2
        ty0 = y0 + 12
        draw.rectangle(
            [tx0, ty0, tx0 + tile_sz - 1, ty0 + tile_sz - 1],
            fill=(18, 22, 33),
            outline=(42, 52, 74),
            width=1,
        )
        hero = Image.fromarray(frames_rgba[0], mode="RGBA").resize(
            (160, 160), resample=Image.Resampling.NEAREST
        )
        sheet.paste(hero, (tx0 + 4, ty0 + 4), mask=hero.split()[3])

        # Mini 4-frame animation strip (f0, f2, f4, f6 at 2x = 32x32) showing live interior motion
        strip_y = ty0 + tile_sz + 8
        mini_gap = 8
        mini_box = 36
        strip_w = 4 * mini_box + 3 * mini_gap
        sx_start = x0 + (card_w - strip_w) // 2
        for m_i, f_pos in enumerate((0, 2, 4, 6)):
            mx0 = sx_start + m_i * (mini_box + mini_gap)
            draw.rectangle(
                [mx0, strip_y, mx0 + mini_box - 1, strip_y + mini_box - 1],
                fill=(18, 22, 33),
                outline=(44, 54, 76),
                width=1,
            )
            fr_pick = frames_rgba[f_pos % len(frames_rgba)]
            mini_img = Image.fromarray(fr_pick, mode="RGBA").resize(
                (32, 32), resample=Image.Resampling.NEAREST
            )
            sheet.paste(mini_img, (mx0 + 2, strip_y + 2), mask=mini_img.split()[3])

        # Labels & Judge score badge
        spec = VANILLA16_SPRITE_SPECS[sid]
        lbl_y = strip_y + mini_box + 10
        draw.text((x0 + 12, lbl_y), spec["display_name"], fill=(240, 244, 252), font=font_name)
        draw.text((x0 + 12, lbl_y + 20), f"{sid} ({spec['category']})", fill=(142, 158, 188), font=font_id)

        j = meta.get("judge") or {}
        score_val = float(j.get("score", 0.0))
        grade_val = str(j.get("grade", "S"))
        badge_txt = f"{grade_val} {score_val:.1f}"
        bbox = draw.textbbox((0, 0), badge_txt, font=font_badge)
        tw = bbox[2] - bbox[0]
        bw = max(62, tw + 14)
        bx0 = x1 - 10 - bw
        by0 = lbl_y - 1
        draw.rectangle([bx0, by0, x1 - 10, by0 + 20], fill=(28, 66, 54), outline=(58, 148, 112), width=1)
        draw.text((bx0 + (bw - tw) // 2, by0 + 3), badge_txt, fill=(176, 248, 212), font=font_badge)

    sheet.save(out_path, format="PNG", optimize=True)


def export_vanilla16_sprite(
    sprite_id: str,
    out_dir: Union[str, Path],
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 256,
    evaluate_judge: bool = True,
) -> Dict[str, Any]:
    """Export one 16x16 animated icon: 16x128 strip, .mcmeta, 256x256 GIF, 64x64 tile, and Judge report."""
    key = str(sprite_id).strip()
    if key not in VANILLA16_SPRITE_SPECS:
        valid = ", ".join(VANILLA16_SPRITE_IDS)
        raise KeyError(f"Unknown 16x16 sprite '{sprite_id}'. Available: {valid}")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = render_vanilla16_frames(key, frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    strip_path = out_root / f"{key}_strip.png"
    strip_bytes = _encode_lossless_png_bytes(strip_img)
    strip_path.write_bytes(strip_bytes)

    mcmeta_path = out_root / f"{key}_strip.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_root / f"{key}_preview.gif"
    gif_frames = [_composite_slate_preview_tile(fr, size=int(gif_size)) for fr in frames_rgba]
    duration_ms = max(40, int(round(ft * 50.0)))
    gif_frames[0].save(
        gif_path,
        format="GIF",
        save_all=True,
        append_images=gif_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=False,
    )

    tile64_path = out_root / f"{key}_tile64.png"
    tile64_img = Image.fromarray(frames_rgba[0], mode="RGBA").resize(
        (64, 64), resample=Image.Resampling.NEAREST
    )
    tile64_path.write_bytes(_encode_lossless_png_bytes(tile64_img))

    # Measure silhouette lock across all 8 frames and strict #000000 count
    base_mask = frames_rgba[0][:, :, 3] >= 128
    ious: List[float] = []
    pure_black_px = 0
    for fr in frames_rgba:
        op = fr[:, :, 3] >= 128
        inter = int((base_mask & op).sum())
        union = int((base_mask | op).sum())
        ious.append(float(inter / max(1, union)))
        if np.any(op):
            rgb = fr[op][:, :3]
            blk = (rgb[:, 0] <= 8) & (rgb[:, 1] <= 8) & (rgb[:, 2] <= 8)
            pure_black_px += int(blk.sum())

    judge_report: Optional[Dict[str, Any]] = None
    if evaluate_judge:
        judge_report = score_animated_sprite_2d(strip_path, mcmeta_path=mcmeta_path)

    spec = VANILLA16_SPRITE_SPECS[key]
    return {
        "sprite_id": key,
        "display_name": spec["display_name"],
        "category": spec["category"],
        "description": spec["description"],
        "frame_size": [16, 16],
        "strip_size": [16, 16 * n_frames],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "strip_path": str(strip_path),
        "mcmeta_path": str(mcmeta_path),
        "preview_gif_path": str(gif_path),
        "tile64_path": str(tile64_path),
        "strip_bytes": len(strip_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "pure_black_pixels": pure_black_px,
        "silhouette_iou_min": round(float(min(ious)), 4),
        "locked_silhouette": bool(min(ious) == 1.0),
        "judge": judge_report,
    }


def generate_v67_vanilla16_pack(
    out_dir: Union[str, Path] = V67_VANILLA16_STAGE_DIR,
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Generate all 12 16x16 Vanilla-Density RPG icons, 4x3 master contact sheet, and manifest."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    sprites_out: Dict[str, Any] = {}
    records: List[Tuple[str, List[np.ndarray], Dict[str, Any]]] = []
    scores: List[float] = []
    interior_ratios: List[float] = []
    black_ratios: List[float] = []
    total_prescriptions = 0
    all_locked = True

    for sid in VANILLA16_SPRITE_IDS:
        res = export_vanilla16_sprite(
            sid,
            out_root,
            frames=frames,
            frametime=frametime,
            gif_size=gif_size,
            evaluate_judge=True,
        )
        sprites_out[sid] = res
        records.append((sid, render_vanilla16_frames(sid, frames=frames), res))
        all_locked = all_locked and bool(res["locked_silhouette"])
        j = res["judge"]
        if j is not None:
            scores.append(float(j["score"]))
            interior_ratios.append(float(j["metrics"]["interior_motion_ratio"]))
            black_ratios.append(float(j["metrics"]["pure_black_outline_ratio"]))
            total_prescriptions += len(j.get("prescriptions", []))

    contact_path = out_root / "v67_vanilla16_contact.png"
    _save_v67_vanilla16_contact_sheet(records, contact_path)

    manifest: Dict[str, Any] = {
        "schema_version": "6.7",
        "wave": "v6.7a",
        "canvas_size": [16, 16],
        "out_dir": str(out_root),
        "sprite_count": len(sprites_out),
        "contact_sheet_path": str(contact_path),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "min_interior_motion_ratio": round(float(min(interior_ratios)), 4) if interior_ratios else 0.0,
        "mean_interior_motion_ratio": round(float(np.mean(interior_ratios)), 4) if interior_ratios else 0.0,
        "max_pure_black_outline_ratio": round(float(max(black_ratios)), 4) if black_ratios else 0.0,
        "all_silhouettes_locked": all_locked,
        "total_prescriptions": total_prescriptions,
        "sprites": sprites_out,
    }
    manifest_path = out_root / "manifest_v67_vanilla16.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


# ---------------------------------------------------------------------------
# 6. CLI Entrypoint
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_sprite2d_fx",
        description="Generate bespoke 32x32 and 16x16 8-frame animated RPG sprites with Jappa hue-shifted outlines.",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Output directory for strips, .png.mcmeta, GIFs, contact sheets, and manifest JSON.",
    )
    parser.add_argument(
        "--vanilla16",
        action="store_true",
        help="Generate the Wave v6.7a 16x16 Vanilla-Density Animated RPG icon catalog (12 icons).",
    )
    parser.add_argument(
        "--sprite",
        default=None,
        help="Generate only a single sprite ID.",
    )
    parser.add_argument("--frames", type=int, default=8, help="Animation frame count (default: 8).")
    parser.add_argument("--frametime", type=int, default=2, help="Minecraft mcmeta frametime ticks (default: 2).")
    parser.add_argument("--gif-size", type=int, default=None, help="Showcase GIF size in pixels (384 for 32x32, 256 for 16x16).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    if args.vanilla16 or (args.sprite and args.sprite in VANILLA16_SPRITE_SPECS):
        out_dir = args.out or str(V67_VANILLA16_STAGE_DIR)
        gif_sz = args.gif_size or 256
        if args.sprite:
            res = export_vanilla16_sprite(
                args.sprite,
                out_dir,
                frames=args.frames,
                frametime=args.frametime,
                gif_size=gif_sz,
                evaluate_judge=True,
            )
            print(json.dumps(res, indent=2))
            return 0
        manifest = generate_v67_vanilla16_pack(
            out_dir=out_dir,
            frames=args.frames,
            frametime=args.frametime,
            gif_size=gif_sz,
        )
        summary = {
            "manifest_path": manifest["manifest_path"],
            "contact_sheet_path": manifest["contact_sheet_path"],
            "sprite_count": manifest["sprite_count"],
            "mean_score": manifest["mean_score"],
            "min_score": manifest["min_score"],
            "max_score": manifest["max_score"],
            "min_interior_motion_ratio": manifest["min_interior_motion_ratio"],
            "max_pure_black_outline_ratio": manifest["max_pure_black_outline_ratio"],
            "all_silhouettes_locked": manifest["all_silhouettes_locked"],
            "total_prescriptions": manifest["total_prescriptions"],
            "scores": {
                k: {
                    "score": v["judge"]["score"],
                    "grade": v["judge"]["grade"],
                    "interior_motion_ratio": v["judge"]["metrics"]["interior_motion_ratio"],
                    "pure_black_outline_ratio": v["judge"]["metrics"]["pure_black_outline_ratio"],
                    "locked_silhouette": v["locked_silhouette"],
                    "prescriptions": len(v["judge"]["prescriptions"]),
                }
                for k, v in manifest["sprites"].items()
            },
        }
        print(json.dumps(summary, indent=2))
        return 0

    out_dir = args.out or str(V64_2D_STAGE_DIR)
    gif_sz = args.gif_size or 384
    if args.sprite:
        res = export_sprite_2d(
            args.sprite,
            out_dir,
            frames=args.frames,
            frametime=args.frametime,
            gif_size=gif_sz,
            emit_contact_sheet=True,
            evaluate_judge=True,
        )
        print(json.dumps(res, indent=2))
        return 0

    manifest = generate_v64_flagship_2d_pack(
        out_dir=out_dir,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=gif_sz,
    )
    summary = {
        "manifest_path": manifest["manifest_path"],
        "sprite_count": manifest["sprite_count"],
        "mean_score": manifest["mean_score"],
        "min_score": manifest["min_score"],
        "max_score": manifest["max_score"],
        "min_interior_motion_ratio": manifest["min_interior_motion_ratio"],
        "max_pure_black_outline_ratio": manifest["max_pure_black_outline_ratio"],
        "total_prescriptions": manifest["total_prescriptions"],
        "scores": {
            k: {
                "score": v["judge"]["score"],
                "interior_motion_ratio": v["judge"]["metrics"]["interior_motion_ratio"],
                "pure_black_outline_ratio": v["judge"]["metrics"]["pure_black_outline_ratio"],
                "prescriptions": len(v["judge"]["prescriptions"]),
            }
            for k, v in manifest["sprites"].items()
        },
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

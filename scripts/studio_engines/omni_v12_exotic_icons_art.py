#!/usr/bin/env python3
"""Hand-shaded RPG pixel-art icon painter for Exotic Orders, Skills, Relics, and Stats.

Implements true 6-step Oklab/Oklch hue-shifted material ramps, directional top-left
warm rim lighting with deep cool bottom-right shadows, split-bevel blade/crystal
normals, volumetric metaball clouds, dark-ink (#141013) outer silhouette outlining,
strict binary alpha (zero semi-transparent edge haze), and zero pure-black (#000000).

Produces 35 handcrafted RPG pixel-art icons:
- 18 signature 32x32 RPG skill icons (15 playable Order skills + 3 Mystic lore skills)
- 6 24x24 shaded metallic beveled Order emblems
- 6 32x32 shaded starter weapon relics at 32x32 Jappa detail
- 5 16x16 shaded stat badges (DMG, DEF, ARC, AGI, VIT)
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]
Point2 = Tuple[float, float]

INK_OUTLINE_RGB: RGB = (20, 16, 19)  # #141013
INK_OUTLINE_RGBA: RGBA = (20, 16, 19, 255)
INK_CREASE_RGB: RGB = (30, 23, 33)

# 4x4 Bayer matrix normalized to [-0.5, +0.5] for crisp ordered pixel-art dithering
BAYER_4X4 = (
    np.array(
        [
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ],
        dtype=np.float32,
    )
    / 16.0
    - 0.46875
)

# Directional light: warm top-left key light + cool bottom-right shadow falloff
LIGHT_DIR = np.array([-0.68, -0.68, 0.275], dtype=np.float32)
LIGHT_DIR /= float(np.linalg.norm(LIGHT_DIR))


# ---------------------------------------------------------------------------
# Oklab / Oklch 6-Step Hue-Shifted Material Ramp Generator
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


def hex_to_rgb(hex_str: str) -> RGB:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def srgb_to_oklab(rgb: RGB) -> Tuple[float, float, float]:
    r = _srgb_to_linear(rgb[0] / 255.0)
    g = _srgb_to_linear(rgb[1] / 255.0)
    b = _srgb_to_linear(rgb[2] / 255.0)

    l_val = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_val = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_val = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_c = math.copysign(abs(l_val) ** (1.0 / 3.0), l_val)
    m_c = math.copysign(abs(m_val) ** (1.0 / 3.0), m_val)
    s_c = math.copysign(abs(s_val) ** (1.0 / 3.0), s_val)

    L = 0.2104542553 * l_c + 0.7936177850 * m_c - 0.0040720468 * s_c
    a = 1.9779984951 * l_c - 2.4285922050 * m_c + 0.4505937099 * s_c
    b_o = 0.0259040371 * l_c + 0.7827717662 * m_c - 0.8086757660 * s_c
    return (L, a, b_o)


def oklab_to_srgb(L: float, a: float, b_o: float) -> RGB:
    l_c = L + 0.3963377774 * a + 0.2158037573 * b_o
    m_c = L - 0.1055613458 * a - 0.0638541728 * b_o
    s_c = L - 0.0894841775 * a - 1.2914855480 * b_o

    l_val = l_c * l_c * l_c
    m_val = m_c * m_c * m_c
    s_val = s_c * s_c * s_c

    r = +4.0767416621 * l_val - 3.3077115913 * m_val + 0.2309699292 * s_val
    g = -1.2684380046 * l_val + 2.6097574011 * m_val - 0.3413193965 * s_val
    b = -0.0041960863 * l_val - 0.7034186147 * m_val + 1.7076147010 * s_val

    ri = int(round(_linear_to_srgb(r) * 255.0))
    gi = int(round(_linear_to_srgb(g) * 255.0))
    bi = int(round(_linear_to_srgb(b) * 255.0))
    # Never emit pure black #000000
    if ri < 20 and gi < 16 and bi < 19:
        return INK_OUTLINE_RGB
    return (max(0, min(255, ri)), max(0, min(255, gi)), max(0, min(255, bi)))


def _lerp_angle_deg(h0: float, h1: float, t: float) -> float:
    diff = (h1 - h0 + 180.0) % 360.0 - 180.0
    return (h0 + diff * t) % 360.0


def build_oklab_ramp_6(
    base_hex: str,
    l_min: float = 0.26,
    l_max: float = 0.92,
    shadow_hue_deg: float = 278.0,
    highlight_hue_deg: float = 88.0,
    shadow_pull: float = 0.44,
    highlight_pull: float = 0.28,
    chroma_scale: Tuple[float, float, float, float, float, float] = (
        0.72,
        0.94,
        1.04,
        1.00,
        0.84,
        0.48,
    ),
    min_chroma: float = 0.015,
) -> Tuple[RGB, RGB, RGB, RGB, RGB, RGB]:
    """Generate a 6-step perceptual Oklab/Oklch ramp with cool shadow and warm highlight hue shifts."""
    base_L, base_a, base_b = srgb_to_oklab(hex_to_rgb(base_hex))
    base_C = max(min_chroma, math.hypot(base_a, base_b))
    base_H = math.degrees(math.atan2(base_b, base_a)) % 360.0

    # Non-linear perceptual luminance stops: rich dark contrast, crisp specular peak
    fracs = (0.0, 0.21, 0.43, 0.65, 0.84, 1.0)
    stops: List[RGB] = []
    for idx, f in enumerate(fracs):
        L = l_min + (l_max - l_min) * f
        if idx < 3:
            pull = shadow_pull * ((2.5 - idx) / 2.5)
            H = _lerp_angle_deg(base_H, shadow_hue_deg, pull)
        elif idx > 3:
            pull = highlight_pull * ((idx - 3.0) / 2.0)
            H = _lerp_angle_deg(base_H, highlight_hue_deg, pull)
        else:
            H = base_H
        C = base_C * chroma_scale[idx]
        rad = math.radians(H)
        rgb = oklab_to_srgb(L, C * math.cos(rad), C * math.sin(rad))
        stops.append(rgb)
    return (stops[0], stops[1], stops[2], stops[3], stops[4], stops[5])


def build_material_ramps() -> Dict[str, Tuple[RGB, RGB, RGB, RGB, RGB, RGB]]:
    """Curated library of 6-step Oklab hue-shifted RPG material ramps."""
    return {
        # Metals
        "steel": build_oklab_ramp_6(
            "#8E9CB4", l_min=0.28, l_max=0.95, shadow_hue_deg=264.0, highlight_hue_deg=76.0,
            shadow_pull=0.52, highlight_pull=0.22, chroma_scale=(0.85, 1.00, 0.96, 0.85, 0.56, 0.26),
        ),
        "dark_steel": build_oklab_ramp_6(
            "#545E74", l_min=0.22, l_max=0.78, shadow_hue_deg=270.0, highlight_hue_deg=220.0,
            shadow_pull=0.50, highlight_pull=0.18, chroma_scale=(0.90, 1.00, 0.95, 0.85, 0.68, 0.42),
        ),
        "obsidian": build_oklab_ramp_6(
            "#3F3752", l_min=0.20, l_max=0.72, shadow_hue_deg=288.0, highlight_hue_deg=325.0,
            shadow_pull=0.45, highlight_pull=0.25, chroma_scale=(0.85, 1.05, 1.05, 0.92, 0.72, 0.48),
        ),
        "gold": build_oklab_ramp_6(
            "#E2A634", l_min=0.31, l_max=0.96, shadow_hue_deg=28.0, highlight_hue_deg=96.0,
            shadow_pull=0.55, highlight_pull=0.32, chroma_scale=(0.76, 0.98, 1.08, 1.04, 0.84, 0.42),
        ),
        "bronze": build_oklab_ramp_6(
            "#B97A42", l_min=0.26, l_max=0.88, shadow_hue_deg=18.0, highlight_hue_deg=88.0,
            shadow_pull=0.48, highlight_pull=0.30, chroma_scale=(0.75, 0.96, 1.04, 0.98, 0.78, 0.45),
        ),
        "silver": build_oklab_ramp_6(
            "#B6BDD2", l_min=0.32, l_max=0.97, shadow_hue_deg=274.0, highlight_hue_deg=86.0,
            shadow_pull=0.56, highlight_pull=0.20, chroma_scale=(0.95, 1.05, 0.95, 0.78, 0.48, 0.20),
        ),
        "tarnished_silver": build_oklab_ramp_6(
            "#8A87A6", l_min=0.26, l_max=0.91, shadow_hue_deg=286.0, highlight_hue_deg=78.0,
            shadow_pull=0.48, highlight_pull=0.22, chroma_scale=(0.90, 1.02, 0.98, 0.86, 0.62, 0.30),
        ),
        # Wood, leather, bone, stone
        "wood": build_oklab_ramp_6(
            "#9A6238", l_min=0.24, l_max=0.80, shadow_hue_deg=16.0, highlight_hue_deg=74.0,
            shadow_pull=0.48, highlight_pull=0.28, chroma_scale=(0.72, 0.92, 1.04, 1.00, 0.84, 0.56),
        ),
        "dark_bark": build_oklab_ramp_6(
            "#6B4630", l_min=0.21, l_max=0.70, shadow_hue_deg=350.0, highlight_hue_deg=72.0,
            shadow_pull=0.42, highlight_pull=0.26, chroma_scale=(0.74, 0.92, 1.02, 0.96, 0.80, 0.52),
        ),
        "leather": build_oklab_ramp_6(
            "#7D4234", l_min=0.22, l_max=0.72, shadow_hue_deg=340.0, highlight_hue_deg=60.0,
            shadow_pull=0.46, highlight_pull=0.28, chroma_scale=(0.78, 0.96, 1.04, 0.98, 0.82, 0.54),
        ),
        "bone": build_oklab_ramp_6(
            "#D8CCB2", l_min=0.34, l_max=0.97, shadow_hue_deg=285.0, highlight_hue_deg=92.0,
            shadow_pull=0.40, highlight_pull=0.18, chroma_scale=(0.70, 0.92, 1.00, 0.90, 0.64, 0.28),
        ),
        "stone": build_oklab_ramp_6(
            "#767D8A", l_min=0.25, l_max=0.84, shadow_hue_deg=258.0, highlight_hue_deg=85.0,
            shadow_pull=0.45, highlight_pull=0.20, chroma_scale=(0.82, 0.96, 0.92, 0.80, 0.58, 0.30),
        ),
        # Warrior / Rogue fire & crimson
        "crimson": build_oklab_ramp_6(
            "#D8364C", l_min=0.25, l_max=0.90, shadow_hue_deg=328.0, highlight_hue_deg=52.0,
            shadow_pull=0.52, highlight_pull=0.34, chroma_scale=(0.74, 0.96, 1.06, 1.04, 0.84, 0.44),
        ),
        "ruby": build_oklab_ramp_6(
            "#E83A5E", l_min=0.26, l_max=0.94, shadow_hue_deg=320.0, highlight_hue_deg=34.0,
            shadow_pull=0.54, highlight_pull=0.30, chroma_scale=(0.78, 1.00, 1.10, 1.06, 0.80, 0.36),
        ),
        "solar_fire": build_oklab_ramp_6(
            "#F08A28", l_min=0.32, l_max=0.97, shadow_hue_deg=18.0, highlight_hue_deg=98.0,
            shadow_pull=0.60, highlight_pull=0.38, chroma_scale=(0.78, 1.02, 1.12, 1.06, 0.82, 0.36),
        ),
        # Mage sapphire / arcane
        "sapphire": build_oklab_ramp_6(
            "#3B82EE", l_min=0.26, l_max=0.94, shadow_hue_deg=278.0, highlight_hue_deg=198.0,
            shadow_pull=0.48, highlight_pull=0.36, chroma_scale=(0.78, 0.98, 1.08, 1.02, 0.78, 0.34),
        ),
        "arcane_cyan": build_oklab_ramp_6(
            "#46C8F4", l_min=0.32, l_max=0.97, shadow_hue_deg=254.0, highlight_hue_deg=176.0,
            shadow_pull=0.52, highlight_pull=0.26, chroma_scale=(0.82, 1.02, 1.08, 1.00, 0.72, 0.28),
        ),
        "ice_glass": build_oklab_ramp_6(
            "#82B8DC", l_min=0.32, l_max=0.97, shadow_hue_deg=262.0, highlight_hue_deg=190.0,
            shadow_pull=0.45, highlight_pull=0.20, chroma_scale=(0.80, 0.96, 0.96, 0.86, 0.56, 0.22),
        ),
        # Ranger / Druid emerald, gale, moss, sap
        "emerald": build_oklab_ramp_6(
            "#3AC46E", l_min=0.26, l_max=0.93, shadow_hue_deg=202.0, highlight_hue_deg=116.0,
            shadow_pull=0.52, highlight_pull=0.36, chroma_scale=(0.76, 0.98, 1.08, 1.02, 0.82, 0.40),
        ),
        "wind_mint": build_oklab_ramp_6(
            "#5EE2A6", l_min=0.32, l_max=0.97, shadow_hue_deg=208.0, highlight_hue_deg=134.0,
            shadow_pull=0.54, highlight_pull=0.28, chroma_scale=(0.78, 1.00, 1.06, 0.98, 0.72, 0.30),
        ),
        "moss": build_oklab_ramp_6(
            "#54A24B", l_min=0.24, l_max=0.88, shadow_hue_deg=194.0, highlight_hue_deg=104.0,
            shadow_pull=0.48, highlight_pull=0.38, chroma_scale=(0.74, 0.96, 1.06, 1.00, 0.84, 0.46),
        ),
        "amber_sap": build_oklab_ramp_6(
            "#E6B83A", l_min=0.32, l_max=0.97, shadow_hue_deg=34.0, highlight_hue_deg=102.0,
            shadow_pull=0.48, highlight_pull=0.30, chroma_scale=(0.76, 0.98, 1.08, 1.04, 0.80, 0.36),
        ),
        # Rogue shadow & smoke
        "shadow_plum": build_oklab_ramp_6(
            "#563E6C", l_min=0.21, l_max=0.78, shadow_hue_deg=284.0, highlight_hue_deg=332.0,
            shadow_pull=0.42, highlight_pull=0.28, chroma_scale=(0.82, 1.02, 1.04, 0.94, 0.74, 0.44),
        ),
        "ash_smoke": build_oklab_ramp_6(
            "#7B6E8C", l_min=0.24, l_max=0.86, shadow_hue_deg=282.0, highlight_hue_deg=342.0,
            shadow_pull=0.46, highlight_pull=0.24, chroma_scale=(0.86, 1.00, 0.96, 0.84, 0.62, 0.34),
        ),
        # Mystic amethyst & void
        "amethyst": build_oklab_ramp_6(
            "#9E58EA", l_min=0.26, l_max=0.95, shadow_hue_deg=274.0, highlight_hue_deg=334.0,
            shadow_pull=0.48, highlight_pull=0.34, chroma_scale=(0.78, 1.00, 1.10, 1.04, 0.78, 0.36),
        ),
        "void_violet": build_oklab_ramp_6(
            "#673AA4", l_min=0.22, l_max=0.86, shadow_hue_deg=270.0, highlight_hue_deg=324.0,
            shadow_pull=0.44, highlight_pull=0.30, chroma_scale=(0.82, 1.02, 1.08, 0.98, 0.76, 0.42),
        ),
        "starlight": build_oklab_ramp_6(
            "#D8B8FF", l_min=0.40, l_max=0.98, shadow_hue_deg=286.0, highlight_hue_deg=76.0,
            shadow_pull=0.42, highlight_pull=0.22, chroma_scale=(0.88, 1.00, 0.96, 0.82, 0.54, 0.20),
        ),
    }


RAMPS = build_material_ramps()


# ---------------------------------------------------------------------------
# Hand-Shaded Pixel-Art Sculpting Canvas (Zero ImageDraw, Binary Alpha)
# ---------------------------------------------------------------------------


def _sample_bezier(p0: Point2, p1: Point2, p2: Point2, steps: int = 48) -> List[Point2]:
    pts: List[Point2] = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _sample_cubic(
    p0: Point2, p1: Point2, p2: Point2, p3: Point2, steps: int = 56
) -> List[Point2]:
    pts: List[Point2] = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        x = (
            mt * mt * mt * p0[0]
            + 3.0 * mt * mt * t * p1[0]
            + 3.0 * mt * t * t * p2[0]
            + t * t * t * p3[0]
        )
        y = (
            mt * mt * mt * p0[1]
            + 3.0 * mt * mt * t * p1[1]
            + 3.0 * mt * t * t * p2[1]
            + t * t * t * p3[1]
        )
        pts.append((x, y))
    return pts


def _point_in_poly(px: float, py: float, verts: Sequence[Point2]) -> bool:
    inside = False
    n = len(verts)
    j = n - 1
    for i in range(n):
        xi, yi = verts[i]
        xj, yj = verts[j]
        if ((yi > py) != (yj > py)) and (
            px < (xj - xi) * (py - yi) / ((yj - yi) + 1e-12) + xi
        ):
            inside = not inside
        j = i
    return inside


def _dist_point_seg(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> Tuple[float, float, float, float]:
    """Return (dist, t_along, foot_x, foot_y)."""
    vx = bx - ax
    vy = by - ay
    seg_len2 = vx * vx + vy * vy
    if seg_len2 < 1e-12:
        return math.hypot(px - ax, py - ay), 0.0, ax, ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / seg_len2))
    fx = ax + t * vx
    fy = ay + t * vy
    return math.hypot(px - fx, py - fy), t, fx, fy


class PixelCanvas:
    """Layered RPG pixel-art buffer with surface normals, depth, creases, and Oklab ramps."""

    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.filled = np.zeros((height, width), dtype=bool)
        self.z = np.full((height, width), -1e6, dtype=np.float32)
        self.tone = np.full((height, width), 2.5, dtype=np.float32)
        self.nx = np.zeros((height, width), dtype=np.float32)
        self.ny = np.zeros((height, width), dtype=np.float32)
        self.nz = np.ones((height, width), dtype=np.float32)
        self.emissive = np.zeros((height, width), dtype=bool)
        self.direct_tone = np.zeros((height, width), dtype=bool)
        self.ink = np.zeros((height, width), dtype=bool)
        self.mat: List[List[str]] = [["" for _ in range(width)] for _ in range(height)]
        self.layer_id = np.zeros((height, width), dtype=np.int32)
        self._next_layer = 1

    def _alloc_layer(self) -> int:
        lid = self._next_layer
        self._next_layer += 1
        return lid

    def put_px(
        self,
        x: int,
        y: int,
        mat: str,
        tone: float,
        z: float = 0.0,
        nx: float = 0.0,
        ny: float = 0.0,
        nz: float = 1.0,
        emissive: bool = False,
        direct: bool = True,
        ink: bool = False,
        layer: Optional[int] = None,
    ) -> None:
        if x < 0 or x >= self.w or y < 0 or y >= self.h:
            return
        if self.filled[y, x] and z < self.z[y, x] - 1e-4:
            return
        self.filled[y, x] = True
        self.z[y, x] = z
        self.mat[y][x] = mat
        self.tone[y, x] = tone
        self.nx[y, x] = nx
        self.ny[y, x] = ny
        self.nz[y, x] = nz
        self.emissive[y, x] = emissive
        self.direct_tone[y, x] = direct
        self.ink[y, x] = ink
        if layer is not None:
            self.layer_id[y, x] = layer

    def paint_ribbon(
        self,
        pts: Sequence[Point2],
        width_fn: Callable[[float], float],
        mat: str,
        z: float = 0.0,
        mode: str = "round",
        tone_bias: float = 0.0,
        emissive: bool = False,
        z_slope: float = 0.0,
        fuller: bool = False,
        edge_mat: Optional[str] = None,
    ) -> None:
        """Sweep a tapered calligraphic or blade stroke along a polyline with directional shading.

        mode:
        - "round": cylindrical 3D cross-section (staff, handle, root, bow limb, ring)
        - "ridge": split-bevel sword/dagger blade with crisp lit top facet and cool lower facet
        - "crescent": swept slash/wind energy arc with bright leading edge and fading tail
        - "flat": flat metallic band with subtle longitudinal gradient
        """
        n_seg = len(pts) - 1
        if n_seg < 1:
            return
        lid = self._alloc_layer()

        # Precompute cumulative arclength parameter u in [0, 1]
        lens = [0.0]
        for i in range(n_seg):
            lens.append(
                lens[-1] + math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            )
        total_len = max(1e-6, lens[-1])
        u_pts = [v / total_len for v in lens]

        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        max_r = max(width_fn(i / 20.0) for i in range(21)) + 1.5
        x0 = max(1, int(math.floor(min(xs) - max_r)))
        x1 = min(self.w - 2, int(math.ceil(max(xs) + max_r)))
        y0 = max(1, int(math.floor(min(ys) - max_r)))
        y1 = min(self.h - 2, int(math.ceil(max(ys) + max_r)))

        for py in range(y0, y1 + 1):
            cy = py + 0.5
            for px in range(x0, x1 + 1):
                cx = px + 0.5
                best_d = 1e9
                best_u = 0.0
                best_side = 0.0
                best_nx = 0.0
                best_ny = 0.0

                for i in range(n_seg):
                    ax, ay = pts[i]
                    bx, by = pts[i + 1]
                    d, seg_t, fx, fy = _dist_point_seg(cx, cy, ax, ay, bx, by)
                    if d < best_d:
                        best_d = d
                        best_u = u_pts[i] + seg_t * (u_pts[i + 1] - u_pts[i])
                        tx = bx - ax
                        ty = by - ay
                        tlen = max(1e-6, math.hypot(tx, ty))
                        tx /= tlen
                        ty /= tlen
                        # Perpendicular pointing toward left of stroke direction
                        pnx = -ty
                        pny = tx
                        signed = (cx - fx) * pnx + (cy - fy) * pny
                        best_side = signed
                        best_nx = pnx
                        best_ny = pny

                rad = width_fn(best_u)
                if rad <= 0.15 or best_d > rad:
                    continue

                norm_s = max(-1.0, min(1.0, best_side / max(0.25, rad)))
                # Ensure the "lit" side normal points consistently away from center
                nx = best_nx * norm_s
                ny = best_ny * norm_s
                nz = math.sqrt(max(0.08, 1.0 - 0.72 * norm_s * norm_s))

                use_mat = mat
                pz = z + z_slope * best_u + (1.0 - abs(norm_s)) * 0.12

                if mode == "ridge":
                    # Split-bevel weapon blade: crisp left/right planes meeting at center ridge
                    side_sign = 1.0 if best_side >= 0.0 else -1.0
                    nx = best_nx * side_sign * 0.82
                    ny = best_ny * side_sign * 0.82
                    nz = 0.45
                    # Light dot determines upper-lit bevel vs cool-shadowed bevel
                    lit = nx * LIGHT_DIR[0] + ny * LIGHT_DIR[1] + nz * LIGHT_DIR[2]
                    t_val = 2.65 + lit * 2.15 + (best_u - 0.35) * 0.55 + tone_bias
                    if abs(norm_s) > 0.72 and lit > 0.25:
                        t_val += 0.65  # razor edge highlight
                    if fuller and abs(norm_s) < 0.24 and 0.12 < best_u < 0.76:
                        t_val = 1.05 + tone_bias * 0.4
                    if edge_mat is not None and abs(norm_s) > 0.52:
                        use_mat = edge_mat
                    self.put_px(
                        px, py, use_mat, t_val, z=pz, nx=nx, ny=ny, nz=nz,
                        emissive=emissive, direct=True, layer=lid,
                    )
                elif mode == "crescent":
                    # Swept spell/slash arc: blazing leading edge, smooth trailing fade
                    lead = 0.5 + 0.5 * norm_s
                    t_val = 1.0 + lead * 3.5 + math.sin(best_u * math.pi) * 0.85 + tone_bias
                    if edge_mat is not None and lead < 0.35:
                        use_mat = edge_mat
                    self.put_px(
                        px, py, use_mat, t_val, z=pz, nx=nx, ny=ny, nz=nz,
                        emissive=emissive, direct=True, layer=lid,
                    )
                elif mode == "flat":
                    t_val = 2.55 + (0.5 - best_u) * 0.7 + tone_bias
                    self.put_px(
                        px, py, use_mat, t_val, z=pz, nx=nx * 0.4, ny=ny * 0.4, nz=0.92,
                        emissive=emissive, direct=False, layer=lid,
                    )
                else:
                    # "round": full volumetric cylinder shading
                    t_val = 2.45 + tone_bias + (best_u - 0.4) * 0.25
                    self.put_px(
                        px, py, use_mat, t_val, z=pz, nx=nx, ny=ny, nz=nz,
                        emissive=emissive, direct=False, layer=lid,
                    )

    def paint_polygon(
        self,
        verts: Sequence[Point2],
        mat: str,
        z: float = 0.0,
        facet_mode: str = "plate",
        center: Optional[Point2] = None,
        tone_bias: float = 0.0,
        emissive: bool = False,
        rim_mat: Optional[str] = None,
        rim_width: float = 1.25,
    ) -> None:
        """Rasterize a sculpted polygon with bevels, crystal facets, shield ridge, or leaf veins."""
        if len(verts) < 3:
            return
        lid = self._alloc_layer()
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        cx0 = center[0] if center is not None else sum(xs) / float(len(xs))
        cy0 = center[1] if center is not None else sum(ys) / float(len(ys))
        span = max(1.5, max(max(xs) - min(xs), max(ys) - min(ys)) * 0.5)

        x0 = max(1, int(math.floor(min(xs))))
        x1 = min(self.w - 2, int(math.ceil(max(xs))))
        y0 = max(1, int(math.floor(min(ys))))
        y1 = min(self.h - 2, int(math.ceil(max(ys))))
        n = len(verts)

        for py in range(y0, y1 + 1):
            cy = py + 0.5
            for px in range(x0, x1 + 1):
                cx = px + 0.5
                if not _point_in_poly(cx, cy, verts):
                    continue

                # Distance to nearest polygon edge for bevel relief
                min_edge_d = 1e9
                edge_nx = 0.0
                edge_ny = 0.0
                for i in range(n):
                    ax, ay = verts[i]
                    bx, by = verts[(i + 1) % n]
                    d, _, fx, fy = _dist_point_seg(cx, cy, ax, ay, bx, by)
                    if d < min_edge_d:
                        min_edge_d = d
                        vx = fx - cx
                        vy = fy - cy
                        vl = max(1e-6, math.hypot(vx, vy))
                        edge_nx = vx / vl
                        edge_ny = vy / vl

                rx = (cx - cx0) / span
                ry = (cy - cy0) / span
                use_mat = mat
                is_rim = rim_mat is not None and min_edge_d <= rim_width
                if is_rim:
                    use_mat = rim_mat

                if facet_mode == "crystal":
                    # Crisp 4-quadrant faceted gem/crystal lighting
                    quad_nx = -0.65 if rx < 0.0 else 0.65
                    quad_ny = -0.65 if ry < 0.0 else 0.65
                    # Inner table facet catches crisp light
                    if math.hypot(rx, ry) < 0.36:
                        quad_nx = -0.35
                        quad_ny = -0.35
                    lit = quad_nx * LIGHT_DIR[0] + quad_ny * LIGHT_DIR[1] + 0.55 * LIGHT_DIR[2]
                    t_val = 2.6 + lit * 2.3 + tone_bias
                    if min_edge_d < 1.15 and rx + ry < -0.15:
                        t_val += 0.65  # top-left bright facet rim
                    self.put_px(
                        px, py, use_mat, t_val, z=z + (0.05 if is_rim else 0.0),
                        nx=quad_nx, ny=quad_ny, nz=0.55,
                        emissive=emissive, direct=True, layer=lid,
                    )
                elif facet_mode == "shield":
                    # Heraldic beveled shield with vertical central ridge
                    ridge_nx = -0.58 if rx < 0.0 else 0.58
                    ridge_ny = ry * 0.38
                    if min_edge_d < 1.7:
                        ridge_nx = ridge_nx * 0.35 + edge_nx * 0.65
                        ridge_ny = ridge_ny * 0.35 + edge_ny * 0.65
                    t_val = 2.55 + (0.25 if is_rim else 0.0) + tone_bias
                    self.put_px(
                        px, py, use_mat, t_val, z=z + (0.12 if is_rim else 0.0),
                        nx=ridge_nx, ny=ridge_ny, nz=0.65,
                        emissive=emissive, direct=False, layer=lid,
                    )
                elif facet_mode == "leaf":
                    # Curved organic leaf with glowing top edge and spine crease
                    nx = rx * 0.65
                    ny = ry * 0.65
                    t_val = 2.6 + tone_bias
                    if abs(rx + ry * 0.15) < 0.14:
                        t_val += 0.55  # bright central leaf vein
                    self.put_px(
                        px, py, use_mat, t_val, z=z, nx=nx, ny=ny, nz=0.72,
                        emissive=emissive, direct=False, layer=lid,
                    )
                elif facet_mode == "dome":
                    r2 = min(0.95, rx * rx + ry * ry)
                    nz = math.sqrt(max(0.08, 1.0 - r2))
                    self.put_px(
                        px, py, use_mat, 2.55 + tone_bias, z=z,
                        nx=rx * 0.85, ny=ry * 0.85, nz=nz,
                        emissive=emissive, direct=False, layer=lid,
                    )
                else:
                    # "plate": beveled metallic/stone armor plate
                    if min_edge_d < 1.8:
                        nx = edge_nx * 0.78
                        ny = edge_ny * 0.78
                        nz = 0.58
                    else:
                        nx = rx * 0.36
                        ny = ry * 0.36
                        nz = 0.88
                    self.put_px(
                        px, py, use_mat, 2.5 + tone_bias + (0.2 if is_rim else 0.0),
                        z=z + (0.08 if is_rim else 0.0), nx=nx, ny=ny, nz=nz,
                        emissive=emissive, direct=False, layer=lid,
                    )

    def paint_volumetric_mass(
        self,
        lobes: Sequence[Tuple[float, float, float, float]],
        mat: str,
        z: float = 0.0,
        tone_bias: float = 0.0,
        threshold: float = 1.0,
        emissive: bool = False,
        rim_mat: Optional[str] = None,
    ) -> None:
        """Render an organic metaball volume (smoke billow, glowing orb, potion bulb, vine cluster).

        Uses an analytical metaball field and gradient normals so overlapping lobes fuse into
        one cohesive hand-shaded pixel cluster rather than flat separate circles.
        """
        lid = self._alloc_layer()
        for py in range(1, self.h - 1):
            cy = py + 0.5
            for px in range(1, self.w - 1):
                cx = px + 0.5
                field = 0.0
                gx = 0.0
                gy = 0.0
                for lx, ly, rx, ry in lobes:
                    dx = (cx - lx) / max(0.3, rx)
                    dy = (cy - ly) / max(0.3, ry)
                    d2 = dx * dx + dy * dy
                    val = math.exp(-d2 * 1.15)
                    field += val
                    gx += val * (2.3 * dx / max(0.3, rx))
                    gy += val * (2.3 * dy / max(0.3, ry))
                if field < threshold:
                    continue
                glen = math.hypot(gx, gy)
                # Outward normal of the implicit surface
                if glen > 1e-6:
                    scale = min(1.0, 1.0 / (0.65 + (field - threshold) * 1.1))
                    nx = (gx / glen) * scale * 0.85
                    ny = (gy / glen) * scale * 0.85
                else:
                    nx, ny = 0.0, 0.0
                nz = math.sqrt(max(0.12, 1.0 - min(0.88, nx * nx + ny * ny)))
                use_mat = mat
                if rim_mat is not None and field < threshold + 0.28:
                    use_mat = rim_mat
                self.put_px(
                    px, py, use_mat, 2.55 + tone_bias, z=z + (field - threshold) * 0.15,
                    nx=nx, ny=ny, nz=nz, emissive=emissive, direct=False, layer=lid,
                )

    def paint_sparkle(
        self, cx: int, cy: int, mat: str, arm: int = 2, z: float = 5.0
    ) -> None:
        """Hand-placed pixel-art 4-point star glint (never a blurry dot)."""
        self.put_px(cx, cy, mat, 5.0, z=z, emissive=True, direct=True)
        for d in range(1, arm + 1):
            t = 4.2 if d == 1 else 2.8
            self.put_px(cx - d, cy, mat, t, z=z, emissive=True, direct=True)
            self.put_px(cx + d, cy, mat, t, z=z, emissive=True, direct=True)
            self.put_px(cx, cy - d, mat, t, z=z, emissive=True, direct=True)
            self.put_px(cx, cy + d, mat, t, z=z, emissive=True, direct=True)

    def paint_grid(
        self,
        rows: Sequence[str],
        legend: Dict[str, Tuple[str, float, bool]],
        ox: int = 0,
        oy: int = 0,
        z: float = 3.0,
    ) -> None:
        """Stamp hand-authored ASCII pixel details onto the canvas.

        legend maps char -> (material_name, tone_0_to_5, emissive_flag).
        Use '#' in legend or as key for interior dark crease ink.
        """
        lid = self._alloc_layer()
        for r_idx, row in enumerate(rows):
            py = oy + r_idx
            for c_idx, ch in enumerate(row):
                if ch == "." or ch == " ":
                    continue
                px = ox + c_idx
                if ch == "#":
                    self.put_px(
                        px, py, "obsidian", 0.0, z=z, emissive=False,
                        direct=True, ink=True, layer=lid,
                    )
                    continue
                spec = legend.get(ch)
                if spec is None:
                    continue
                mat_name, tone_val, is_em = spec
                self.put_px(
                    px, py, mat_name, tone_val, z=z, emissive=is_em,
                    direct=True, layer=lid,
                )

    def paint_contact_shadows(self) -> None:
        """Darken lower-z pixels touching higher-z foreground layers (ambient occlusion crease)."""
        for y in range(1, self.h - 1):
            for x in range(1, self.w - 1):
                if not self.filled[y, x] or self.emissive[y, x] or self.ink[y, x]:
                    continue
                my_z = self.z[y, x]
                my_l = self.layer_id[y, x]
                # Check top-left neighbors casting shadow onto bottom-right lower layers
                occluded = False
                for dx, dy in ((-1, 0), (0, -1), (-1, -1)):
                    nx_i = x + dx
                    ny_i = y + dy
                    if (
                        self.filled[ny_i, nx_i]
                        and self.layer_id[ny_i, nx_i] != my_l
                        and self.z[ny_i, nx_i] > my_z + 0.35
                    ):
                        occluded = True
                        break
                if occluded:
                    self.tone[y, x] -= 1.05

    def paint_layer_crease(self, z_threshold: float, crease_z: Optional[float] = None) -> None:
        """Draw crisp 1px interior dark-ink separation around foreground pixels with z >= z_threshold."""
        fg = self.filled & (self.z >= z_threshold) & (~self.ink)
        cz = z_threshold - 0.08 if crease_z is None else crease_z
        to_ink: List[Tuple[int, int]] = []
        for y in range(1, self.h - 1):
            for x in range(1, self.w - 1):
                if fg[y, x] or not self.filled[y, x]:
                    continue
                if self.z[y, x] >= z_threshold:
                    continue
                if fg[y - 1, x] or fg[y + 1, x] or fg[y, x - 1] or fg[y, x + 1]:
                    to_ink.append((x, y))
        for x, y in to_ink:
            self.put_px(x, y, "obsidian", 0.0, z=max(self.z[y, x] + 0.02, cz), direct=True, ink=True)

    def finalize(
        self,
        outline: bool = True,
        dither_strength: float = 0.24,
        rim_highlight: bool = True,
    ) -> Image.Image:
        """Resolve Oklab tones, apply top-left rim highlights, and stroke #141013 outer outline."""
        self.paint_contact_shadows()

        rgba = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        resolved_tone = np.zeros((self.h, self.w), dtype=np.float32)

        for y in range(self.h):
            for x in range(self.w):
                if not self.filled[y, x]:
                    continue
                if self.ink[y, x]:
                    rgba[y, x] = (INK_CREASE_RGB[0], INK_CREASE_RGB[1], INK_CREASE_RGB[2], 255)
                    continue

                if self.direct_tone[y, x]:
                    t_val = float(self.tone[y, x])
                else:
                    ndotl = (
                        float(self.nx[y, x]) * float(LIGHT_DIR[0])
                        + float(self.ny[y, x]) * float(LIGHT_DIR[1])
                        + float(self.nz[y, x]) * float(LIGHT_DIR[2])
                    )
                    # Subtle global top-left-to-bottom-right light slope across sprite
                    grad = ((self.w * 0.5 - x) / float(self.w) + (self.h * 0.5 - y) / float(self.h)) * 0.45
                    t_val = float(self.tone[y, x]) + ndotl * 2.15 + grad

                # Emissive glow slightly lifts nearby material pixels
                if not self.emissive[y, x]:
                    dith = float(BAYER_4X4[y & 3, x & 3]) * dither_strength
                    t_val += dith
                resolved_tone[y, x] = t_val

        # Subtle top-left warm rim highlight & deep cool bottom-right shadow along silhouette interior
        if rim_highlight:
            for y in range(1, self.h - 1):
                for x in range(1, self.w - 1):
                    if not self.filled[y, x] or self.ink[y, x] or self.emissive[y, x]:
                        continue
                    open_tl = (not self.filled[y - 1, x]) or (not self.filled[y, x - 1])
                    open_br = (not self.filled[y + 1, x]) or (not self.filled[y, x + 1])
                    if open_tl and not open_br:
                        resolved_tone[y, x] += 0.52
                    elif open_br and not open_tl:
                        resolved_tone[y, x] -= 0.48

        # Quantize to 6-step Oklab ramps
        for y in range(self.h):
            for x in range(self.w):
                if not self.filled[y, x] or self.ink[y, x]:
                    continue
                ramp = RAMPS[self.mat[y][x]]
                idx = int(round(resolved_tone[y, x]))
                idx = max(0, min(5, idx))
                col = ramp[idx]
                rgba[y, x] = (col[0], col[1], col[2], 255)

        # Crisp 1px 4-connected #141013 dark-ink outer silhouette outline
        if outline:
            out_mask = np.zeros((self.h, self.w), dtype=bool)
            for y in range(self.h):
                for x in range(self.w):
                    if self.filled[y, x]:
                        continue
                    has_card = False
                    if y > 0 and self.filled[y - 1, x]:
                        has_card = True
                    elif y + 1 < self.h and self.filled[y + 1, x]:
                        has_card = True
                    elif x > 0 and self.filled[y, x - 1]:
                        has_card = True
                    elif x + 1 < self.w and self.filled[y, x + 1]:
                        has_card = True
                    if has_card:
                        out_mask[y, x] = True

            # Fill concave 1px corner pinches so silhouette never leaks gaps
            for y in range(1, self.h - 1):
                for x in range(1, self.w - 1):
                    if out_mask[y, x]:
                        rgba[y, x] = INK_OUTLINE_RGBA
            # Also apply border pixels if silhouette reached 1px from edge
            for x in range(self.w):
                if out_mask[0, x]:
                    rgba[0, x] = INK_OUTLINE_RGBA
                if out_mask[self.h - 1, x]:
                    rgba[self.h - 1, x] = INK_OUTLINE_RGBA
            for y in range(self.h):
                if out_mask[y, 0]:
                    rgba[y, 0] = INK_OUTLINE_RGBA
                if out_mask[y, self.w - 1]:
                    rgba[y, self.w - 1] = INK_OUTLINE_RGBA

        return Image.fromarray(rgba, mode="RGBA")


# ---------------------------------------------------------------------------
# Reusable Sculpted Sub-Parts (Diagonal Swords, Arrows, Gems, Shields, Rings)
# ---------------------------------------------------------------------------


def _draw_diagonal_sword(
    cv: PixelCanvas,
    p_pommel: Point2,
    p_tip: Point2,
    blade_w: float,
    blade_mat: str = "steel",
    guard_mat: str = "gold",
    grip_mat: str = "leather",
    gem_mat: str = "ruby",
    z_base: float = 1.0,
    fuller: bool = True,
    edge_mat: Optional[str] = None,
) -> None:
    dx = p_tip[0] - p_pommel[0]
    dy = p_tip[1] - p_pommel[1]
    length = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / length, dy / length
    px_n, py_n = -uy, ux

    p_guard = (p_pommel[0] + dx * 0.25, p_pommel[1] + dy * 0.25)
    p_mid = (p_pommel[0] + dx * 0.62, p_pommel[1] + dy * 0.62)

    # Split-bevel blade
    blade_pts = _sample_bezier(p_guard, p_mid, p_tip, steps=44)

    def _w_blade(u: float) -> float:
        if u > 0.78:
            return blade_w * max(0.28, (1.0 - u) / 0.22)
        return blade_w * (1.04 - 0.14 * u)

    cv.paint_ribbon(
        blade_pts, _w_blade, blade_mat, z=z_base, mode="ridge",
        fuller=fuller, edge_mat=edge_mat,
    )

    # Leather-wrapped grip
    grip_pts = _sample_bezier(p_pommel, (p_pommel[0] + dx * 0.12, p_pommel[1] + dy * 0.12), p_guard, steps=20)
    cv.paint_ribbon(grip_pts, lambda u: max(1.1, blade_w * 0.45), grip_mat, z=z_base + 0.4, mode="round")
    # Diagonal wrap ridges on grip
    for frac in (0.08, 0.14, 0.20):
        gx = p_pommel[0] + dx * frac
        gy = p_pommel[1] + dy * frac
        cv.put_px(int(round(gx)), int(round(gy)), grip_mat, 4.0, z=z_base + 0.55, direct=True)

    # Swept winged crossguard
    span = blade_w * 2.15
    g_left = (p_guard[0] + px_n * span + ux * 1.4, p_guard[1] + py_n * span + uy * 1.4)
    g_right = (p_guard[0] - px_n * span + ux * 1.4, p_guard[1] - py_n * span + uy * 1.4)
    g_ctrl = (p_guard[0] - ux * 1.2, p_guard[1] - uy * 1.2)
    guard_pts = _sample_bezier(g_left, g_ctrl, g_right, steps=32)
    cv.paint_ribbon(
        guard_pts,
        lambda u: max(0.85, blade_w * 0.58 * (0.62 + 0.52 * math.sin(u * math.pi))),
        guard_mat, z=z_base + 1.0, mode="round", tone_bias=0.25,
    )

    # Faceted pommel and guard inset gem
    cv.paint_volumetric_mass(
        [(p_pommel[0], p_pommel[1], max(1.4, blade_w * 0.72), max(1.4, blade_w * 0.72))],
        guard_mat, z=z_base + 1.1, threshold=0.62, tone_bias=0.2,
    )
    cv.paint_volumetric_mass(
        [(p_guard[0], p_guard[1], max(1.1, blade_w * 0.55), max(1.1, blade_w * 0.55))],
        gem_mat, z=z_base + 1.5, threshold=0.68, emissive=True, tone_bias=0.5,
    )
    cv.put_px(int(round(p_guard[0] - 0.5)), int(round(p_guard[1] - 0.5)), gem_mat, 5.0, z=z_base + 1.8, emissive=True, direct=True)


def _draw_arrow(
    cv: PixelCanvas,
    p_tail: Point2,
    p_head: Point2,
    shaft_mat: str = "wood",
    head_mat: str = "silver",
    fletch_mat: str = "emerald",
    z: float = 2.0,
    scale: float = 1.0,
) -> None:
    dx = p_head[0] - p_tail[0]
    dy = p_head[1] - p_tail[1]
    length = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux

    # Shaft
    shaft_end = (p_head[0] - ux * 3.0 * scale, p_head[1] - uy * 3.0 * scale)
    cv.paint_ribbon([p_tail, shaft_end], lambda u: 0.92 * scale, shaft_mat, z=z, mode="round")

    # Sculpted barbed bodkin arrowhead polygon
    tip = p_head
    base = (p_head[0] - ux * 4.4 * scale, p_head[1] - uy * 4.4 * scale)
    left_barb = (p_head[0] - ux * 5.8 * scale + nx * 2.9 * scale, p_head[1] - uy * 5.8 * scale + ny * 2.9 * scale)
    right_barb = (p_head[0] - ux * 5.8 * scale - nx * 2.9 * scale, p_head[1] - uy * 5.8 * scale - ny * 2.9 * scale)
    cv.paint_polygon([tip, left_barb, base, right_barb], head_mat, z=z + 0.5, facet_mode="crystal", tone_bias=0.35)

    # Swept layered feather fletching (two distinct feathered wings)
    for side in (-1.0, 1.0):
        f0 = (p_tail[0] + ux * 1.0 * scale, p_tail[1] + uy * 1.0 * scale)
        f1 = (p_tail[0] + ux * 5.4 * scale, p_tail[1] + uy * 5.4 * scale)
        f2 = (p_tail[0] + ux * 2.4 * scale + side * nx * 3.3 * scale, p_tail[1] + uy * 2.4 * scale + side * ny * 3.3 * scale)
        f3 = (p_tail[0] - ux * 1.2 * scale + side * nx * 2.6 * scale, p_tail[1] - uy * 1.2 * scale + side * ny * 2.6 * scale)
        cv.paint_polygon([f0, f1, f2, f3], fletch_mat, z=z + 0.35, facet_mode="leaf", tone_bias=0.2)


def _draw_crystal_gem(
    cv: PixelCanvas,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    mat: str,
    z: float = 2.0,
    angle_deg: float = 0.0,
    emissive: bool = True,
    rim_mat: Optional[str] = None,
) -> None:
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def _rot(x: float, y: float) -> Point2:
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)

    # 6-sided faceted RPG crystal silhouette
    verts = [
        _rot(0.0, -ry),
        _rot(rx * 0.85, -ry * 0.35),
        _rot(rx * 0.85, ry * 0.35),
        _rot(0.0, ry),
        _rot(-rx * 0.85, ry * 0.35),
        _rot(-rx * 0.85, -ry * 0.35),
    ]
    cv.paint_polygon(
        verts, mat, z=z, facet_mode="crystal", center=(cx, cy),
        tone_bias=0.25, emissive=emissive, rim_mat=rim_mat, rim_width=1.0,
    )
    # Crisp top-left specular gleam
    gx, gy = _rot(-rx * 0.28, -ry * 0.35)
    cv.put_px(int(round(gx)), int(round(gy)), mat, 5.0, z=z + 0.4, emissive=True, direct=True)


# ---------------------------------------------------------------------------
# GROUP A: 18 Signature 32x32 RPG Skill Icons
# ---------------------------------------------------------------------------


def render_skill_aegis_charge() -> Image.Image:
    """Warrior - Aegis Charge: charging diagonal steel-and-gold kite shield with molten rush wake."""
    cv = PixelCanvas(32, 32)
    # Roaring kinetic solar-flame rush streaks trailing bottom-left behind the charging shield
    wake1 = _sample_bezier((2.8, 23.5), (8.2, 18.0), (14.5, 11.8))
    cv.paint_ribbon(wake1, lambda u: 2.35 * math.sin(u * math.pi) + 0.4, "solar_fire", z=0.4, mode="crescent", emissive=True)
    wake2 = _sample_bezier((4.8, 28.0), (11.5, 22.8), (18.5, 17.0))
    cv.paint_ribbon(wake2, lambda u: 2.15 * math.sin(u * math.pi) + 0.4, "gold", z=0.5, mode="crescent", emissive=True)
    wake3 = _sample_bezier((2.8, 17.5), (7.5, 12.8), (13.0, 8.2))
    cv.paint_ribbon(wake3, lambda u: 1.55 * math.sin(u * math.pi) + 0.3, "crimson", z=0.3, mode="crescent", emissive=True)

    # Heavy forward-angled steel & solar-gold kite shield surging top-right
    shield_verts = [
        (13.2, 4.8),
        (24.8, 4.0),
        (28.2, 12.2),
        (25.8, 21.8),
        (17.2, 27.0),
        (11.4, 19.2),
        (10.6, 11.0),
    ]
    cv.paint_polygon(
        shield_verts, "steel", z=2.0, facet_mode="shield",
        center=(19.5, 14.5), rim_mat="gold", rim_width=2.0,
    )
    # Crisp dark-ink silhouette crease separating charging shield from trailing flames
    cv.paint_layer_crease(2.0)

    # Inner deep crimson enameled shield field for strong material contrast
    inner_verts = [
        (15.2, 8.0),
        (23.0, 7.6),
        (25.0, 13.2),
        (23.2, 19.0),
        (17.8, 22.8),
        (13.8, 17.2),
        (13.6, 11.6),
    ]
    cv.paint_polygon(inner_verts, "crimson", z=2.4, facet_mode="shield", center=(19.5, 14.5), tone_bias=-0.4)

    # Raised bright steel & gold sunburst cross + solar core boss
    cv.paint_ribbon([(15.4, 19.2), (23.4, 9.6)], lambda u: 1.35, "steel", z=3.0, mode="ridge", tone_bias=0.3)
    cv.paint_ribbon([(16.0, 10.6), (22.6, 18.4)], lambda u: 1.15, "gold", z=2.9, mode="ridge")
    _draw_crystal_gem(cv, 19.4, 14.5, 2.8, 3.1, "solar_fire", z=3.5, angle_deg=18.0, rim_mat="gold")

    cv.paint_sparkle(27, 6, "gold", arm=2, z=4.5)
    cv.paint_sparkle(6, 26, "solar_fire", arm=1, z=4.0)
    return cv.finalize()


def render_skill_sundering_cleave() -> Image.Image:
    """Warrior - Sundering Cleave: roaring molten greatsword arc shattering an iron armor plate."""
    cv = PixelCanvas(32, 32)
    # Cracked dark-steel armor pauldron at lower-right split apart by the cleave
    plate_upper = [(18.2, 17.2), (26.8, 14.2), (28.6, 19.8), (22.2, 21.8)]
    plate_lower = [(15.2, 23.2), (22.4, 24.0), (26.0, 28.2), (16.4, 28.6), (12.8, 25.6)]
    cv.paint_polygon(plate_upper, "dark_steel", z=1.2, facet_mode="plate", rim_mat="steel", rim_width=1.2, tone_bias=-0.2)
    cv.paint_polygon(plate_lower, "dark_steel", z=1.1, facet_mode="plate", rim_mat="steel", rim_width=1.2, tone_bias=-0.2)
    # Blazing molten fissure between split armor plates
    crack = _sample_bezier((15.2, 22.0), (21.6, 22.2), (28.0, 21.0))
    cv.paint_ribbon(crack, lambda u: 1.45, "solar_fire", z=1.8, mode="crescent", emissive=True, tone_bias=0.4)

    # Massive curved molten-gold & crimson greatsword sweep arc
    arc_outer = _sample_cubic((3.8, 21.2), (5.5, 6.2), (17.5, 2.8), (27.8, 9.2), steps=64)
    cv.paint_ribbon(
        arc_outer,
        lambda u: 4.1 * (math.sin(u * math.pi) ** 0.72) + 0.55,
        "solar_fire", z=2.5, mode="crescent", emissive=True, edge_mat="crimson",
    )
    arc_core = _sample_cubic((5.8, 19.2), (8.0, 8.0), (18.0, 5.0), (26.6, 9.5), steps=56)
    cv.paint_ribbon(
        arc_core,
        lambda u: 1.8 * (math.sin(u * math.pi) ** 0.7) + 0.3,
        "gold", z=3.0, mode="crescent", emissive=True, tone_bias=0.95,
    )

    # Bright steel greatsword slashing diagonally through the arc
    _draw_diagonal_sword(
        cv, (5.2, 26.8), (24.8, 7.6), blade_w=2.35,
        blade_mat="silver", guard_mat="gold", grip_mat="leather", gem_mat="solar_fire",
        z_base=3.5, fuller=True,
    )
    cv.paint_layer_crease(3.5)

    cv.paint_sparkle(26, 15, "solar_fire", arm=2, z=5.0)
    cv.paint_sparkle(13, 8, "gold", arm=1, z=4.8)
    cv.put_px(27, 25, "steel", 4.6, z=4.5)
    return cv.finalize()


def render_skill_bastion_stance() -> Image.Image:
    """Warrior - Bastion Stance: fortified tower shield & paladin crest wrapped in golden ward."""
    cv = PixelCanvas(32, 32)
    for side in (-1.0, 1.0):
        wing = _sample_bezier(
            (16.0 + side * 4.5, 25.0),
            (16.0 + side * 12.8, 17.5),
            (16.0 + side * 11.2, 6.2),
        )
        cv.paint_ribbon(
            wing, lambda u: 2.25 * math.sin(u * math.pi) + 0.45,
            "solar_fire", z=0.6, mode="crescent", emissive=True, edge_mat="gold",
        )

    tower_verts = [
        (7.5, 6.5),
        (16.0, 4.2),
        (24.5, 6.5),
        (24.0, 21.5),
        (16.0, 28.5),
        (8.0, 21.5),
    ]
    cv.paint_polygon(
        tower_verts, "steel", z=2.0, facet_mode="shield",
        center=(16.0, 15.5), rim_mat="gold", rim_width=2.0,
    )
    cv.paint_layer_crease(2.0)

    inner_verts = [
        (10.2, 9.2),
        (16.0, 7.6),
        (21.8, 9.2),
        (21.2, 20.0),
        (16.0, 24.8),
        (10.8, 20.0),
    ]
    cv.paint_polygon(inner_verts, "crimson", z=2.4, facet_mode="shield", center=(16.0, 15.5), tone_bias=-0.45)

    cv.paint_ribbon([(16.0, 7.2), (16.0, 25.2)], lambda u: 1.5, "gold", z=3.0, mode="ridge")
    cv.paint_ribbon([(9.8, 14.5), (22.2, 14.5)], lambda u: 1.4, "gold", z=3.0, mode="ridge")
    _draw_crystal_gem(cv, 16.0, 14.5, 2.8, 3.2, "solar_fire", z=3.6, rim_mat="gold")

    for cx in (10, 16, 22):
        cv.paint_volumetric_mass([(cx, 5.8, 1.35, 1.35)], "gold", z=3.4, threshold=0.62, tone_bias=0.35)
    for rx, ry in ((11, 10), (21, 10), (11, 19), (21, 19)):
        cv.put_px(rx, ry, "steel", 4.8, z=3.7, direct=True)
    cv.paint_sparkle(6, 9, "gold", arm=1, z=4.5)
    cv.paint_sparkle(26, 9, "gold", arm=1, z=4.5)
    return cv.finalize()


def render_skill_arcane_lance() -> Image.Image:
    """Mage - Arcane Lance: piercing diagonal crystalline beam of ordered sapphire light."""
    cv = PixelCanvas(32, 32)
    s1 = _sample_cubic((4.0, 25.0), (10.5, 26.5), (14.5, 10.5), (24.5, 9.5), steps=56)
    s2 = _sample_cubic((6.5, 28.0), (16.5, 22.0), (11.5, 14.0), (22.0, 5.5), steps=56)
    cv.paint_ribbon(s1, lambda u: 1.3 * math.sin(u * math.pi) + 0.35, "sapphire", z=0.8, mode="crescent", emissive=True)
    cv.paint_ribbon(s2, lambda u: 1.2 * math.sin(u * math.pi) + 0.35, "arcane_cyan", z=1.1, mode="crescent", emissive=True)

    beam_pts = _sample_bezier((3.5, 28.0), (14.5, 17.0), (23.8, 7.8), steps=44)
    cv.paint_ribbon(
        beam_pts, lambda u: 2.2 + 0.8 * u,
        "sapphire", z=1.8, mode="ridge", emissive=True, edge_mat="arcane_cyan",
    )
    cv.paint_ribbon(
        beam_pts, lambda u: 0.95 + 0.3 * u,
        "arcane_cyan", z=2.3, mode="crescent", emissive=True, tone_bias=1.1,
    )

    # Sharp faceted diamond spearhead lance tip at upper-right
    tip_verts = [
        (29.2, 2.8),
        (25.2, 13.6),
        (19.6, 12.4),
        (18.4, 6.8),
    ]
    cv.paint_polygon(
        tip_verts, "arcane_cyan", z=3.3, facet_mode="crystal",
        center=(23.4, 8.6), emissive=True, rim_mat="starlight", rim_width=0.95,
    )
    cv.paint_layer_crease(3.3)

    # Ornate brass focusing collar rings wrapping the beam
    for frac in (0.34, 0.57):
        cx = 3.5 + 20.5 * frac
        cy = 28.0 - 20.5 * frac
        ring = _sample_bezier((cx - 3.6, cy - 3.6), (cx - 0.5, cy + 0.5), (cx + 3.6, cy + 3.6), steps=20)
        cv.paint_ribbon(ring, lambda u: 0.95, "gold", z=2.9, mode="round", tone_bias=0.35)

    cv.paint_sparkle(26, 6, "starlight", arm=2, z=4.8)
    cv.paint_sparkle(9, 13, "gold", arm=1, z=4.5)
    cv.paint_sparkle(19, 23, "arcane_cyan", arm=1, z=4.5)
    return cv.finalize()


def render_skill_runic_nova() -> Image.Image:
    """Mage - Runic Nova: detonating faceted arcane starburst with sharp golden rune brackets."""
    cv = PixelCanvas(32, 32)
    cx, cy = 16.0, 16.0

    # Four razor-sharp sculpted gold rune-chevrons orbiting the detonation
    for k in range(4):
        ang = math.radians(k * 90.0 + 45.0)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        p0 = (cx + ux * 10.6 - nx * 3.8, cy + uy * 10.6 - ny * 3.8)
        p1 = (cx + ux * 13.2, cy + uy * 13.2)
        p2 = (cx + ux * 10.6 + nx * 3.8, cy + uy * 10.6 + ny * 3.8)
        cv.paint_ribbon([p0, p1, p2], lambda u: 1.15 * math.sin(u * math.pi) + 0.35, "gold", z=1.4, mode="ridge", tone_bias=0.3)

    # 8-pointed crystalline starburst (4 long cardinal rays + 4 diagonal sapphire shards)
    for idx in range(8):
        ang = math.radians(idx * 45.0)
        is_card = (idx % 2 == 0)
        r_tip = 13.4 if is_card else 9.6
        r_base = 3.2
        half_w = 2.4 if is_card else 1.9
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        verts = [
            (cx + ux * r_tip, cy + uy * r_tip),
            (cx + ux * r_base + nx * half_w, cy + uy * r_base + ny * half_w),
            (cx, cy),
            (cx + ux * r_base - nx * half_w, cy + uy * r_base - ny * half_w),
        ]
        mat = "arcane_cyan" if is_card else "sapphire"
        cv.paint_polygon(
            verts, mat, z=2.3 if is_card else 1.8, facet_mode="crystal",
            center=(cx + ux * 4.5, cy + uy * 4.5), emissive=True,
        )

    _draw_crystal_gem(cv, cx, cy, 4.2, 4.2, "sapphire", z=3.3, angle_deg=45.0, rim_mat="starlight")
    cv.paint_sparkle(16, 16, "starlight", arm=2, z=4.5)
    return cv.finalize()


def render_skill_aether_ward() -> Image.Image:
    """Mage - Aether Ward: 3D multi-faceted hexagonal sapphire crystal barrier with gold clasps."""
    cv = PixelCanvas(32, 32)
    cx, cy = 16.0, 16.0
    # Outer ornate hexagonal gold frame
    hex_verts = [
        (cx + 12.8 * math.cos(math.radians(k * 60.0 - 90.0)), cy + 12.8 * math.sin(math.radians(k * 60.0 - 90.0)))
        for k in range(6)
    ]
    cv.paint_polygon(
        hex_verts, "sapphire", z=1.5, facet_mode="shield",
        center=(cx, cy), rim_mat="gold", rim_width=2.1, tone_bias=-0.6,
    )

    # 6 distinct individually shaded triangular prism facets for unmistakable 3D cut-crystal look
    facet_specs = [
        ("arcane_cyan", 1.05),   # top-right-upper
        ("sapphire", 0.15),      # mid-right
        ("sapphire", -1.15),     # bottom-right (deep cool shadow)
        ("sapphire", -0.65),     # bottom-left
        ("arcane_cyan", 0.55),   # mid-left
        ("arcane_cyan", 1.35),   # top-left (brightest lit facet)
    ]
    inner_pts = [
        (cx + 10.4 * math.cos(math.radians(k * 60.0 - 90.0)), cy + 10.4 * math.sin(math.radians(k * 60.0 - 90.0)))
        for k in range(6)
    ]
    for k in range(6):
        p_a = inner_pts[k]
        p_b = inner_pts[(k + 1) % 6]
        fmat, fbias = facet_specs[k]
        cv.paint_polygon(
            [(cx, cy), p_a, p_b], fmat, z=2.2 + k * 0.01, facet_mode="plate",
            center=((cx + p_a[0] + p_b[0]) / 3.0, (cy + p_a[1] + p_b[1]) / 3.0),
            tone_bias=fbias, emissive=(fbias > 0.4),
        )

    # Crisp thin crystalline ridge ribs & gold corner finials
    for k in range(6):
        ang = math.radians(k * 60.0 - 90.0)
        vx = cx + 10.2 * math.cos(ang)
        vy = cy + 10.2 * math.sin(ang)
        cv.paint_ribbon([(cx, cy), (vx, vy)], lambda u: 0.55, "starlight", z=2.7, mode="flat", emissive=True, tone_bias=0.4)
        cv.paint_volumetric_mass(
            [(cx + 12.2 * math.cos(ang), cy + 12.2 * math.sin(ang), 1.45, 1.45)],
            "gold", z=3.2, threshold=0.62, tone_bias=0.35,
        )

    # Central faceted crystal core diamond
    _draw_crystal_gem(cv, cx, cy, 4.0, 4.8, "arcane_cyan", z=3.6, rim_mat="starlight")
    cv.paint_layer_crease(3.6)
    cv.paint_sparkle(13, 12, "starlight", arm=2, z=4.6)
    return cv.finalize()


def render_skill_piercing_shot() -> Image.Image:
    """Ranger - Piercing Shot: crisp diagonal silver-tipped war arrow punching through wind ribbons."""
    cv = PixelCanvas(32, 32)
    # Clean sweeping mint-emerald vortex ribbons framing the arrow path
    w1 = _sample_cubic((3.8, 20.5), (10.5, 25.0), (14.5, 9.5), (24.5, 13.5), steps=56)
    w2 = _sample_cubic((8.0, 27.8), (18.5, 24.5), (12.0, 12.0), (19.5, 4.2), steps=56)
    cv.paint_ribbon(w1, lambda u: 1.85 * math.sin(u * math.pi) + 0.35, "wind_mint", z=0.9, mode="crescent", emissive=True, edge_mat="emerald")
    cv.paint_ribbon(w2, lambda u: 1.55 * math.sin(u * math.pi) + 0.3, "emerald", z=1.1, mode="crescent", emissive=True)

    # Crisp diagonal war arrow with high-contrast silver head & dark-ink foreground crease
    _draw_arrow(cv, (4.6, 27.4), (28.2, 3.8), shaft_mat="wood", head_mat="silver", fletch_mat="emerald", z=2.4, scale=1.32)
    cv.paint_layer_crease(2.4)

    # Mach shock-ring crossing just behind the arrowhead
    cone = _sample_bezier((15.5, 7.2), (21.5, 11.2), (24.8, 17.0), steps=28)
    cv.paint_ribbon(cone, lambda u: 1.35 * math.sin(u * math.pi) + 0.3, "wind_mint", z=3.3, mode="crescent", emissive=True, tone_bias=0.9)
    cv.paint_sparkle(26, 6, "starlight", arm=2, z=4.5)
    return cv.finalize()


def render_skill_gale_volley() -> Image.Image:
    """Ranger - Gale Volley: three cleanly separated diagonal arrows plunging through a gale sweep."""
    cv = PixelCanvas(32, 32)
    # Single clean sweeping turquoise gale wind crescent behind the top-left of the volley
    gale = _sample_cubic((3.2, 16.5), (6.5, 5.2), (17.5, 2.8), (27.2, 7.8), steps=56)
    cv.paint_ribbon(gale, lambda u: 2.75 * math.sin(u * math.pi) + 0.4, "wind_mint", z=0.7, mode="crescent", emissive=True, edge_mat="emerald")
    gale_tail = _sample_bezier((4.2, 23.0), (9.5, 15.5), (16.5, 11.0), steps=32)
    cv.paint_ribbon(gale_tail, lambda u: 1.45 * math.sin(u * math.pi) + 0.3, "emerald", z=0.8, mode="crescent", emissive=True)

    # Three cleanly spaced parallel plunging arrows with crisp ink separation
    _draw_arrow(cv, (13.8, 4.8), (27.8, 18.8), shaft_mat="wood", head_mat="silver", fletch_mat="wind_mint", z=2.2, scale=0.92)
    _draw_arrow(cv, (7.6, 8.8), (22.6, 23.8), shaft_mat="wood", head_mat="silver", fletch_mat="emerald", z=2.6, scale=0.96)
    _draw_arrow(cv, (4.0, 15.6), (17.4, 28.2), shaft_mat="wood", head_mat="silver", fletch_mat="moss", z=2.4, scale=0.88)
    cv.paint_layer_crease(2.2)

    cv.paint_sparkle(27, 18, "wind_mint", arm=2, z=4.5)
    cv.paint_sparkle(22, 23, "starlight", arm=1, z=4.5)
    return cv.finalize()


def render_skill_horizon_step() -> Image.Image:
    """Ranger - Horizon Step: agile emerald winged boot vaulting over swirling wind currents."""
    cv = PixelCanvas(32, 32)
    g1 = _sample_cubic((3.5, 27.0), (11.5, 29.0), (21.5, 25.5), (28.0, 19.0), steps=56)
    g2 = _sample_cubic((4.0, 22.5), (10.5, 24.5), (18.0, 22.5), (24.5, 16.0), steps=48)
    cv.paint_ribbon(g1, lambda u: 2.25 * math.sin(u * math.pi) + 0.45, "wind_mint", z=0.8, mode="crescent", emissive=True, edge_mat="emerald")
    cv.paint_ribbon(g2, lambda u: 1.45 * math.sin(u * math.pi) + 0.3, "emerald", z=1.1, mode="crescent", emissive=True)

    boot_verts = [
        (11.0, 9.0),
        (17.5, 10.0),
        (18.5, 17.0),
        (25.5, 18.5),
        (25.0, 22.2),
        (14.5, 22.8),
        (10.0, 18.0),
    ]
    cv.paint_polygon(boot_verts, "leather", z=2.0, facet_mode="plate", center=(16.5, 16.5), rim_mat="wood", rim_width=1.3)
    cv.paint_layer_crease(2.0)

    cuff_verts = [(9.8, 7.5), (18.8, 8.8), (18.2, 12.6), (10.2, 11.6)]
    cv.paint_polygon(cuff_verts, "emerald", z=2.5, facet_mode="plate", rim_mat="gold", rim_width=1.0)
    cv.paint_ribbon([(12.5, 17.5), (19.5, 18.2)], lambda u: 1.0, "gold", z=2.7, mode="round")

    # Three crisp layered wind-wing feathers with dark-ink separation
    feathers = [
        _sample_bezier((11.5, 14.2), (7.0, 9.2), (3.8, 4.2)),
        _sample_bezier((11.2, 16.5), (6.5, 13.5), (3.2, 9.8)),
        _sample_bezier((11.5, 18.8), (7.5, 17.5), (4.5, 15.2)),
    ]
    for idx, fpts in enumerate(feathers):
        fz = 3.3 - idx * 0.25
        cv.paint_ribbon(
            fpts, lambda u, k=idx: (2.1 - 0.3 * k) * (1.0 - 0.55 * u),
            "wind_mint" if idx == 0 else "emerald",
            z=fz, mode="ridge", emissive=(idx == 0),
        )
    cv.paint_layer_crease(3.1)
    cv.paint_sparkle(26, 13, "wind_mint", arm=2, z=4.5)
    cv.paint_sparkle(7, 6, "gold", arm=1, z=4.5)
    return cv.finalize()


def render_skill_shadowstep() -> Image.Image:
    """Rogue - Shadowstep: sharp-peaked hooded assassin dashing through shadow smoke with flashing blade."""
    cv = PixelCanvas(32, 32)
    # Diagonal shadow-blink motion wisps trailing bottom-left
    w1 = _sample_cubic((3.2, 24.5), (8.2, 20.5), (12.0, 14.5), (16.5, 10.0), steps=44)
    w2 = _sample_cubic((4.8, 28.0), (11.5, 25.0), (16.0, 21.0), (20.0, 17.5), steps=44)
    cv.paint_ribbon(w1, lambda u: 2.3 * math.sin(u * math.pi) + 0.45, "shadow_plum", z=0.5, mode="crescent", edge_mat="obsidian")
    cv.paint_ribbon(w2, lambda u: 1.9 * math.sin(u * math.pi) + 0.35, "crimson", z=0.7, mode="crescent", emissive=True)

    # Dramatic sharp-peaked medieval assassin cowl & windswept shoulder cloak
    hood_verts = [
        (16.2, 3.6),   # sharp dramatic hood peak pointing upper-left
        (23.5, 7.0),
        (26.8, 12.8),
        (27.8, 21.5),
        (23.2, 25.8),
        (14.5, 24.8),
        (11.0, 19.2),
        (12.2, 11.2),
        (14.0, 6.2),
    ]
    cv.paint_polygon(
        hood_verts, "obsidian", z=1.8, facet_mode="shield",
        center=(19.2, 14.8), rim_mat="shadow_plum", rim_width=1.8,
    )
    cv.paint_layer_crease(1.8)

    # Angular dark shadow cowl recess under the pointed hood brim
    face_verts = [
        (18.8, 8.2),
        (23.8, 11.2),
        (23.6, 16.5),
        (19.4, 18.2),
        (15.2, 16.2),
        (15.4, 11.0),
    ]
    cv.paint_polygon(face_verts, "obsidian", z=2.3, facet_mode="plate", tone_bias=-2.2)

    # Crimson assassin scarf & bronze clasp
    scarf = _sample_bezier((12.4, 18.0), (19.5, 20.8), (26.4, 17.6), steps=28)
    cv.paint_ribbon(scarf, lambda u: 1.65, "crimson", z=2.7, mode="round", tone_bias=-0.1)
    cv.paint_volumetric_mass([(19.6, 20.6, 1.35, 1.35)], "gold", z=3.0, threshold=0.62)

    # Sharp slanted glowing crimson eye slits
    for ex, ey, tv in ((17, 12, 4.0), (18, 13, 5.0), (22, 12, 4.0), (21, 13, 5.0)):
        cv.put_px(ex, ey, "ruby", tv, z=3.4, emissive=True, direct=True)

    # Razor-sharp curved steel nightblade flashing across the lower foreground
    dag = _sample_cubic((9.5, 26.8), (15.5, 25.2), (22.5, 23.0), (28.4, 17.8), steps=36)
    cv.paint_ribbon(dag, lambda u: 1.85 * (1.0 - 0.55 * u) + 0.3, "silver", z=3.6, mode="ridge", edge_mat="crimson")
    cv.paint_layer_crease(3.6)

    cv.paint_sparkle(27, 17, "ruby", arm=2, z=4.8)
    cv.paint_sparkle(8, 11, "crimson", arm=1, z=4.5)
    return cv.finalize()


def render_skill_twin_fang() -> Image.Image:
    """Rogue - Twin Fang: crossed crimson-edged dual-blade slashes tearing a glowing X."""
    cv = PixelCanvas(32, 32)
    cv.paint_volumetric_mass(
        [(16.0, 16.0, 7.6, 7.6), (11.8, 12.2, 4.5, 4.5), (20.2, 19.8, 4.5, 4.5)],
        "shadow_plum", z=0.4, threshold=0.88, tone_bias=-0.7,
    )
    # Sweeping curved crimson-and-steel fang slash 1 (bottom-left -> top-right)
    s1 = _sample_cubic((4.0, 26.8), (9.2, 17.2), (17.5, 9.2), (28.0, 4.2), steps=56)
    cv.paint_ribbon(
        s1, lambda u: 3.3 * (math.sin(u * math.pi) ** 0.65) + 0.45,
        "crimson", z=1.8, mode="crescent", emissive=True, edge_mat="ruby",
    )
    cv.paint_ribbon(
        s1, lambda u: 1.45 * (math.sin(u * math.pi) ** 0.7) + 0.25,
        "silver", z=2.2, mode="ridge", tone_bias=0.65,
    )

    # Sweeping curved crimson-and-steel fang slash 2 (top-left -> bottom-right)
    s2 = _sample_cubic((4.2, 4.4), (14.5, 9.2), (22.5, 17.5), (27.8, 27.4), steps=56)
    cv.paint_ribbon(
        s2, lambda u: 3.3 * (math.sin(u * math.pi) ** 0.65) + 0.45,
        "ruby", z=2.7, mode="crescent", emissive=True, edge_mat="crimson",
    )
    cv.paint_ribbon(
        s2, lambda u: 1.45 * (math.sin(u * math.pi) ** 0.7) + 0.25,
        "silver", z=3.1, mode="ridge", tone_bias=0.75,
    )
    cv.paint_layer_crease(2.7)

    # Twin tapered fang slash-echo sparks flanking the X
    echo1 = _sample_bezier((6.5, 14.5), (10.0, 12.0), (13.0, 8.5), steps=18)
    echo2 = _sample_bezier((25.5, 17.5), (22.0, 20.0), (19.0, 23.5), steps=18)
    cv.paint_ribbon(echo1, lambda u: 0.95 * math.sin(u * math.pi) + 0.25, "ruby", z=3.6, mode="crescent", emissive=True)
    cv.paint_ribbon(echo2, lambda u: 0.95 * math.sin(u * math.pi) + 0.25, "ruby", z=3.6, mode="crescent", emissive=True)
    cv.paint_sparkle(16, 16, "starlight", arm=3, z=4.8)
    return cv.finalize()


def render_skill_smoke_veil() -> Image.Image:
    """Rogue - Smoke Veil: billowing layered ash-violet smoke clouds erupting from an iron smoke bomb."""
    cv = PixelCanvas(32, 32)
    # Upper-right sweeping dark-plum background smoke plume
    back_plume = [
        (21.5, 8.2, 5.2, 4.6),
        (25.2, 13.0, 4.2, 3.8),
        (16.0, 6.8, 4.4, 4.0),
    ]
    cv.paint_volumetric_mass(back_plume, "shadow_plum", z=1.0, threshold=0.68, tone_bias=0.05)

    # Mid billowing bright ash-lavender main smoke cloud with crisp layered folds
    mid_puff = [
        (14.5, 11.8, 4.8, 4.4),
        (20.2, 13.2, 5.2, 4.6),
        (23.5, 17.5, 3.8, 3.4),
        (16.8, 16.8, 3.8, 3.4),
    ]
    cv.paint_volumetric_mass(mid_puff, "ash_smoke", z=1.8, threshold=0.70, rim_mat="shadow_plum", tone_bias=0.25)
    cv.paint_layer_crease(1.8)

    # Fresh bright curl of smoke puffing straight out of the bomb nozzle
    nozzle_puff = [
        (14.2, 17.8, 2.8, 2.6),
        (18.0, 19.2, 2.6, 2.4),
    ]
    cv.paint_volumetric_mass(nozzle_puff, "ash_smoke", z=2.4, threshold=0.65, tone_bias=0.55)
    cv.paint_layer_crease(2.4)

    # Bold spherical iron-and-brass ninja smoke bomb at bottom-left
    cv.paint_volumetric_mass([(9.2, 22.8, 5.4, 5.4)], "dark_steel", z=3.2, threshold=0.48, rim_mat="obsidian", tone_bias=-0.15)
    cv.paint_layer_crease(3.2)
    # Crisp metallic specular glint on top-left of iron bomb sphere
    cv.put_px(7, 20, "steel", 4.8, z=3.5, direct=True)
    cv.put_px(8, 20, "steel", 3.8, z=3.5, direct=True)
    cv.put_px(7, 21, "steel", 3.8, z=3.5, direct=True)
    # Brass collar nozzle angled toward the billowing smoke
    cv.paint_ribbon([(10.6, 17.8), (13.4, 20.6)], lambda u: 1.35, "gold", z=3.6, mode="round", tone_bias=0.25)
    cv.paint_ribbon([(5.6, 23.6), (9.2, 24.8), (12.8, 23.4)], lambda u: 0.9, "bronze", z=3.5, mode="round", tone_bias=0.2)

    # Glowing crimson ember fuse spark + tiny sparks swirling inside the smoke veil
    cv.paint_sparkle(13, 18, "ruby", arm=2, z=4.5)
    cv.paint_sparkle(22, 10, "crimson", arm=1, z=4.5)
    cv.put_px(18, 13, "ruby", 4.6, z=4.0, emissive=True)
    return cv.finalize()


def render_skill_verdant_mend() -> Image.Image:
    """Druid - Verdant Mend: sacred emerald leaves cradling a luminous golden-green dewdrop."""
    cv = PixelCanvas(32, 32)
    left_leaf = [
        (3.8, 11.8),
        (9.5, 13.5),
        (15.2, 22.5),
        (14.5, 27.5),
        (8.0, 24.5),
        (4.5, 18.5),
    ]
    right_leaf = [
        (28.2, 11.8),
        (27.5, 18.5),
        (24.0, 24.5),
        (17.5, 27.5),
        (16.8, 22.5),
        (22.5, 13.5),
    ]
    cv.paint_polygon(left_leaf, "emerald", z=1.6, facet_mode="leaf", center=(9.5, 19.5), rim_mat="moss", rim_width=1.1)
    cv.paint_polygon(right_leaf, "emerald", z=1.6, facet_mode="leaf", center=(22.5, 19.5), rim_mat="moss", rim_width=1.1)
    cv.paint_ribbon([(16.0, 28.5), (16.0, 23.0)], lambda u: 1.7 - 0.3 * u, "wood", z=2.0, mode="round")

    drop_verts = [
        (16.0, 5.0),
        (21.4, 13.5),
        (21.2, 18.8),
        (16.0, 22.4),
        (10.8, 18.8),
        (10.6, 13.5),
    ]
    cv.paint_polygon(
        drop_verts, "wind_mint", z=2.8, facet_mode="crystal",
        center=(16.0, 14.8), emissive=True, rim_mat="emerald", rim_width=1.2,
    )
    cv.paint_layer_crease(2.8)
    _draw_crystal_gem(cv, 16.0, 15.8, 3.0, 3.6, "amber_sap", z=3.4, emissive=True)

    cv.paint_sparkle(8, 7, "amber_sap", arm=2, z=4.5)
    cv.paint_sparkle(24, 8, "wind_mint", arm=2, z=4.5)
    cv.paint_sparkle(16, 4, "amber_sap", arm=1, z=4.5)
    return cv.finalize()


def render_skill_earthen_grasp() -> Image.Image:
    """Druid - Earthen Grasp: rising gnarled oak root-claw clutching upward from mossy stone."""
    cv = PixelCanvas(32, 32)
    # Cracked mossy stone ground slab at bottom
    stone_verts = [
        (4.5, 24.8),
        (10.5, 22.4),
        (21.5, 22.4),
        (27.5, 24.8),
        (26.5, 28.6),
        (5.5, 28.6),
    ]
    cv.paint_polygon(stone_verts, "stone", z=1.1, facet_mode="plate", center=(16.0, 25.5), rim_mat="moss", rim_width=1.2)

    # Gnarled palm trunk surging up out of the earth
    palm_verts = [
        (10.8, 25.5),
        (9.2, 19.2),
        (13.5, 16.5),
        (19.0, 16.8),
        (22.6, 19.5),
        (21.0, 25.5),
    ]
    cv.paint_polygon(palm_verts, "dark_bark", z=1.9, facet_mode="dome", center=(16.0, 21.0), rim_mat="wood", rim_width=1.2)

    # Four splayed, jagged grasping root-claws curling inward with clean open gaps between fingers
    claws = [
        _sample_cubic((10.0, 20.5), (5.2, 16.5), (4.2, 10.5), (7.6, 6.2), steps=36),
        _sample_cubic((13.0, 18.2), (10.2, 12.2), (10.5, 7.2), (13.6, 4.2), steps=36),
        _sample_cubic((18.6, 18.2), (21.5, 12.2), (21.5, 7.2), (18.4, 4.2), steps=36),
        _sample_cubic((21.8, 20.5), (26.8, 16.5), (27.8, 10.5), (24.4, 6.2), steps=36),
    ]
    for idx, cpts in enumerate(claws):
        cv.paint_ribbon(
            cpts, lambda u: 2.15 * (1.0 - 0.72 * u) + 0.35,
            "wood" if idx in (1, 2) else "dark_bark",
            z=2.3 + (0.2 if idx in (1, 2) else 0.0), mode="ridge",
        )

    # Vibrant emerald thorny vine winding around the root-wrist + glowing trapped nature rune
    vine = _sample_cubic((7.2, 22.8), (13.5, 18.5), (18.5, 23.2), (24.5, 19.5), steps=40)
    cv.paint_ribbon(vine, lambda u: 1.25, "emerald", z=3.0, mode="round", tone_bias=0.3)
    _draw_crystal_gem(cv, 16.0, 12.2, 2.6, 3.0, "wind_mint", z=3.3, emissive=True, rim_mat="amber_sap")
    for lx, ly in ((6, 12), (26, 12), (11, 24), (21, 24)):
        cv.paint_volumetric_mass([(lx, ly, 1.35, 1.2)], "emerald", z=3.4, threshold=0.65)
    cv.paint_sparkle(16, 12, "amber_sap", arm=1, z=4.5)
    return cv.finalize()


def render_skill_thorn_barrier() -> Image.Image:
    """Druid - Thorn Barrier: armored heartwood kite shield wrapped in thorny briar vines."""
    cv = PixelCanvas(32, 32)
    # Six proud curved ivory-bone thorns jutting dynamically off the shield perimeter
    thorn_specs = [
        ((8.5, 8.2), (5.0, 5.5), (3.4, 3.6)),
        ((23.5, 8.2), (27.0, 5.5), (28.6, 3.6)),
        ((7.8, 15.5), (4.2, 15.0), (2.8, 13.0)),
        ((24.2, 15.5), (27.8, 15.0), (29.2, 13.0)),
        ((9.5, 22.2), (6.0, 24.0), (4.2, 26.2)),
        ((22.5, 22.2), (26.0, 24.0), (27.8, 26.2)),
    ]
    for p0, p1, p2 in thorn_specs:
        tpts = _sample_bezier(p0, p1, p2, steps=20)
        cv.paint_ribbon(tpts, lambda u: 1.85 * (1.0 - 0.72 * u) + 0.25, "bone", z=1.5, mode="ridge")

    # Classic armored heartwood bark kite shield body
    shield_verts = [
        (7.8, 6.2),
        (16.0, 4.2),
        (24.2, 6.2),
        (23.8, 19.2),
        (16.0, 28.0),
        (8.2, 19.2),
    ]
    cv.paint_polygon(
        shield_verts, "dark_bark", z=2.1, facet_mode="shield",
        center=(16.0, 15.5), rim_mat="wood", rim_width=2.0,
    )
    cv.paint_layer_crease(2.1)

    # Diagonal living emerald briar vines wrapping the bark shield with small bright thorns
    v1 = _sample_cubic((7.8, 11.5), (13.0, 15.5), (19.0, 11.0), (24.0, 16.2), steps=36)
    v2 = _sample_cubic((9.0, 20.5), (14.5, 17.5), (18.5, 22.5), (22.5, 19.5), steps=32)
    cv.paint_ribbon(v1, lambda u: 1.45, "emerald", z=2.9, mode="round", tone_bias=0.25)
    cv.paint_ribbon(v2, lambda u: 1.35, "moss", z=2.8, mode="round", tone_bias=0.25)

    # Glowing golden-emerald living heartstone embedded at shield center
    _draw_crystal_gem(cv, 16.0, 15.0, 3.2, 3.8, "emerald", z=3.5, rim_mat="amber_sap")
    cv.paint_layer_crease(3.5)
    cv.paint_sparkle(15, 14, "amber_sap", arm=1, z=4.5)
    return cv.finalize()


def render_skill_rift_bolt() -> Image.Image:
    """Mystic - Rift Bolt: jagged amethyst lightning tearing out of an obsidian dimensional fissure."""
    cv = PixelCanvas(32, 32)
    # Dark obsidian dimensional tear backdrop at bottom-left
    rift_verts = [
        (3.8, 28.0),
        (4.8, 19.2),
        (11.8, 15.8),
        (15.2, 22.2),
        (11.2, 28.4),
    ]
    cv.paint_polygon(rift_verts, "obsidian", z=1.1, facet_mode="crystal", center=(9.5, 22.5), rim_mat="void_violet", rim_width=1.5)

    bolt_main = [(8.5, 23.5), (12.5, 17.0), (16.5, 18.8), (21.5, 11.2), (24.0, 12.6), (28.2, 4.2)]
    cv.paint_ribbon(bolt_main, lambda u: 2.35 * (1.0 - 0.35 * u), "amethyst", z=2.4, mode="crescent", emissive=True)
    cv.paint_ribbon(bolt_main, lambda u: 1.05 * (1.0 - 0.25 * u), "starlight", z=2.9, mode="crescent", emissive=True, tone_bias=0.9)

    fork1 = [(12.5, 17.0), (11.2, 10.5), (15.5, 6.2)]
    fork2 = [(16.5, 18.8), (23.2, 20.5), (27.2, 16.2)]
    cv.paint_ribbon(fork1, lambda u: 1.25 * (1.0 - 0.55 * u), "amethyst", z=2.2, mode="crescent", emissive=True)
    cv.paint_ribbon(fork2, lambda u: 1.15 * (1.0 - 0.55 * u), "void_violet", z=2.1, mode="crescent", emissive=True)

    cv.paint_polygon([(5.0, 11.5), (8.2, 9.0), (8.8, 13.2)], "obsidian", z=2.6, facet_mode="crystal", rim_mat="amethyst", rim_width=0.9)
    cv.paint_polygon([(20.5, 24.5), (24.2, 23.2), (23.0, 27.0)], "obsidian", z=2.6, facet_mode="crystal", rim_mat="amethyst", rim_width=0.9)
    cv.paint_sparkle(27, 6, "starlight", arm=2, z=4.5)
    cv.paint_sparkle(10, 22, "amethyst", arm=2, z=4.5)
    return cv.finalize()


def render_skill_astral_tether() -> Image.Image:
    """Mystic - Astral Tether: S-curved glowing chain links binding two radiant amethyst star-prisms."""
    cv = PixelCanvas(32, 32)
    # Sweeping S-curved spectral violet energy stream connecting the two anchor prisms
    tether_pts = _sample_cubic((7.2, 24.8), (6.5, 12.5), (25.5, 19.5), (24.8, 7.2), steps=56)
    cv.paint_ribbon(tether_pts, lambda u: 1.15, "void_violet", z=0.9, mode="crescent", emissive=True)

    # Three clearly separated hollow metallic silver/gold chain links along the S-curve
    link_specs = [
        (10.8, 19.8, -58.0, "tarnished_silver", 2.0),
        (16.0, 16.0, -28.0, "silver", 2.6),
        (21.2, 12.2, -58.0, "tarnished_silver", 2.2),
    ]
    for lx, ly, ang_deg, lmat, lz in link_specs:
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        ring_pts = []
        for s in range(29):
            th = (s / 28.0) * 2.0 * math.pi
            px = 4.2 * math.cos(th)
            py = 2.6 * math.sin(th)
            ring_pts.append((lx + px * ca - py * sa, ly + px * sa + py * ca))
        cv.paint_ribbon(ring_pts, lambda u: 0.92, lmat, z=lz, mode="round", tone_bias=0.35)
    cv.paint_layer_crease(2.0)

    # Twin radiant faceted amethyst star-prism anchors at bottom-left and top-right
    _draw_crystal_gem(cv, 7.2, 24.8, 4.2, 4.6, "amethyst", z=3.4, angle_deg=-35.0, rim_mat="starlight")
    _draw_crystal_gem(cv, 24.8, 7.2, 4.2, 4.6, "amethyst", z=3.4, angle_deg=-35.0, rim_mat="starlight")
    cv.paint_layer_crease(3.4)
    cv.paint_sparkle(7, 25, "starlight", arm=2, z=4.5)
    cv.paint_sparkle(25, 7, "starlight", arm=2, z=4.5)
    return cv.finalize()


def render_skill_veil_collapse() -> Image.Image:
    """Mystic - Veil Collapse: imploding amethyst singularity eye with crisp silver eclipse crescents."""
    cv = PixelCanvas(32, 32)
    cx, cy = 16.0, 16.0

    for k in range(3):
        base_a = math.radians(k * 120.0 + 15.0)
        pts = []
        for s in range(32):
            t = s / 31.0
            r = 13.0 * (1.0 - 0.72 * t)
            ang = base_a + t * 2.35
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        cv.paint_ribbon(
            pts, lambda u: 2.1 * math.sin(u * math.pi) + 0.35,
            "void_violet" if k != 0 else "amethyst",
            z=1.0 + k * 0.15, mode="crescent", emissive=True,
        )

    for side in (-1.0, 1.0):
        cpts = []
        for s in range(24):
            ang = math.radians(-58.0 + (s / 23.0) * 116.0) + (0.0 if side > 0 else math.pi)
            cpts.append((cx + 9.4 * math.cos(ang), cy + 9.6 * math.sin(ang)))
        cv.paint_ribbon(
            cpts, lambda u: 1.55 * math.sin(u * math.pi) + 0.35,
            "tarnished_silver", z=2.3, mode="ridge", tone_bias=0.25,
        )

    eye_verts = [
        (7.2, 16.0),
        (11.8, 11.4),
        (16.0, 10.4),
        (20.2, 11.4),
        (24.8, 16.0),
        (20.2, 20.6),
        (16.0, 21.6),
        (11.8, 20.6),
    ]
    cv.paint_polygon(eye_verts, "amethyst", z=2.9, facet_mode="crystal", center=(cx, cy), emissive=True, rim_mat="starlight", rim_width=1.05)
    cv.paint_layer_crease(2.9)

    pupil = [(16.0, 12.2), (17.8, 16.0), (16.0, 19.8), (14.2, 16.0)]
    cv.paint_polygon(pupil, "obsidian", z=3.5, facet_mode="plate", tone_bias=-1.8)
    cv.paint_sparkle(16, 16, "starlight", arm=2, z=4.5)
    return cv.finalize()


# ---------------------------------------------------------------------------
# GROUP B: 6 24x24 Shaded Order Emblems (Metallic Beveled Crests)
# ---------------------------------------------------------------------------


def _paint_emblem_crest_base(
    cv: PixelCanvas,
    shape: str,
    fill_mat: str,
    rim_mat: str,
    fill_bias: float = -0.65,
) -> None:
    """Paint a metallic beveled heraldic crest silhouette inside 24x24."""
    if shape == "heater":
        verts = [(3.5, 3.5), (12.0, 2.2), (20.5, 3.5), (20.0, 14.5), (12.0, 21.6), (4.0, 14.5)]
    elif shape == "arch":
        verts = [(12.0, 2.0), (19.8, 6.2), (20.2, 16.2), (12.0, 21.8), (3.8, 16.2), (4.2, 6.2)]
    elif shape == "leaf":
        verts = [(12.0, 2.0), (18.8, 5.8), (20.6, 12.8), (17.5, 19.0), (12.0, 21.8), (6.5, 19.0), (3.4, 12.8), (5.2, 5.8)]
    elif shape == "diamond":
        verts = [(12.0, 2.0), (21.5, 12.0), (12.0, 21.8), (2.5, 12.0)]
    else:
        verts = [(4.2, 4.2), (19.8, 4.2), (19.8, 19.8), (4.2, 19.8)]

    cv.paint_polygon(
        verts, fill_mat, z=1.0, facet_mode="shield",
        center=(12.0, 12.0), rim_mat=rim_mat, rim_width=2.0, tone_bias=fill_bias,
    )


def render_emblem_warrior() -> Image.Image:
    """24x24 Warrior Order Emblem: solar-gold heater crest with crisp steel broadsword."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "heater", "crimson", "gold", fill_bias=-1.05)
    # Upright split-bevel bright silver-steel greatsword with dark-ink interior separation
    cv.paint_ribbon([(12.0, 14.2), (12.0, 4.5)], lambda u: 1.85 * (1.0 - 0.45 * u), "silver", z=2.3, mode="ridge", fuller=True, tone_bias=0.35)
    cv.paint_ribbon([(12.0, 18.8), (12.0, 14.2)], lambda u: 0.95, "leather", z=2.4, mode="round")
    cv.paint_ribbon([(7.2, 13.8), (12.0, 14.8), (16.8, 13.8)], lambda u: 1.15, "gold", z=2.8, mode="round", tone_bias=0.35)
    cv.paint_volumetric_mass([(12.0, 19.2, 1.35, 1.35)], "gold", z=2.9, threshold=0.62)
    cv.paint_layer_crease(2.3)
    cv.put_px(12, 14, "solar_fire", 5.0, z=3.4, emissive=True)
    cv.paint_sparkle(12, 6, "silver", arm=1, z=3.6)
    return cv.finalize()


def render_emblem_mage() -> Image.Image:
    """24x24 Mage Order Emblem: gold-trimmed gothic arch crest with sapphire star & crescent."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "arch", "dark_steel", "gold", fill_bias=-0.85)
    c_pts = []
    for s in range(20):
        ang = math.radians(25.0 + (s / 19.0) * 195.0)
        c_pts.append((12.0 + 5.2 * math.cos(ang), 12.2 + 5.2 * math.sin(ang)))
    cv.paint_ribbon(c_pts, lambda u: 1.25 * math.sin(u * math.pi) + 0.3, "sapphire", z=2.0, mode="crescent", emissive=True)
    for k in range(4):
        ang = math.radians(k * 90.0)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        verts = [
            (12.0 + ux * 6.4, 11.4 + uy * 6.4),
            (12.0 + ux * 1.8 + nx * 1.8, 11.4 + uy * 1.8 + ny * 1.8),
            (12.0, 11.4),
            (12.0 + ux * 1.8 - nx * 1.8, 11.4 + uy * 1.8 - ny * 1.8),
        ]
        cv.paint_polygon(verts, "arcane_cyan", z=2.6, facet_mode="crystal", center=(12.0, 11.4), emissive=True)
    cv.paint_sparkle(12, 11, "starlight", arm=2, z=3.8)
    return cv.finalize()


def render_emblem_ranger() -> Image.Image:
    """24x24 Ranger Order Emblem: forest-bronze leaf crest with recurved yew bow & silver arrow."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "leaf", "moss", "bronze", fill_bias=-1.0)
    bow = _sample_cubic((8.0, 6.0), (16.8, 7.0), (16.8, 17.0), (8.0, 18.0), steps=36)
    cv.paint_ribbon(bow, lambda u: 1.35 * (0.7 + 0.4 * math.sin(u * math.pi)), "gold", z=2.3, mode="round", tone_bias=0.1)
    cv.paint_ribbon([(8.2, 6.5), (8.2, 17.5)], lambda u: 0.55, "bone", z=2.1, mode="flat", tone_bias=0.7)
    _draw_arrow(cv, (6.2, 12.0), (18.6, 12.0), shaft_mat="wood", head_mat="silver", fletch_mat="wind_mint", z=2.8, scale=0.76)
    cv.paint_layer_crease(2.3)
    cv.put_px(18, 12, "wind_mint", 5.0, z=3.6, emissive=True)
    return cv.finalize()


def render_emblem_rogue() -> Image.Image:
    """24x24 Rogue Order Emblem: gunmetal diamond crest with crossed bright-silver & crimson daggers."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "diamond", "obsidian", "steel", fill_bias=-1.15)
    b1 = _sample_bezier((6.8, 17.2), (11.0, 12.5), (17.0, 6.8), steps=28)
    b2 = _sample_bezier((17.2, 17.2), (13.0, 12.5), (7.0, 6.8), steps=28)
    cv.paint_ribbon(b1, lambda u: 1.4 * (1.0 - 0.42 * u), "silver", z=2.3, mode="ridge", edge_mat="crimson", tone_bias=0.3)
    cv.paint_ribbon(b2, lambda u: 1.4 * (1.0 - 0.42 * u), "silver", z=2.7, mode="ridge", edge_mat="ruby", tone_bias=0.35)
    cv.paint_ribbon([(6.8, 14.4), (9.6, 17.2)], lambda u: 0.85, "gold", z=3.1, mode="round")
    cv.paint_ribbon([(17.2, 14.4), (14.4, 17.2)], lambda u: 0.85, "gold", z=3.1, mode="round")
    cv.paint_layer_crease(2.3)
    _draw_crystal_gem(cv, 12.0, 12.0, 2.2, 2.4, "ruby", z=3.6, emissive=True)
    return cv.finalize()


def render_emblem_druid() -> Image.Image:
    """24x24 Druid Order Emblem: bronze-rimmed heartwood crest with twin antlers & emerald sprout."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "leaf", "dark_bark", "bronze")
    # Twin branching ivory antlers curving up the left and right edges
    for side in (-1.0, 1.0):
        a_main = _sample_cubic(
            (12.0 + side * 1.2, 18.2),
            (12.0 + side * 6.5, 15.5),
            (12.0 + side * 6.8, 9.5),
            (12.0 + side * 4.5, 5.2),
            steps=32,
        )
        cv.paint_ribbon(a_main, lambda u: 1.35 * (1.0 - 0.45 * u), "bone", z=2.2, mode="round")
        tine = _sample_bezier(
            (12.0 + side * 5.8, 11.2),
            (12.0 + side * 3.8, 9.5),
            (12.0 + side * 2.5, 7.2),
            steps=16,
        )
        cv.paint_ribbon(tine, lambda u: 0.9 * (1.0 - 0.4 * u), "bone", z=2.3, mode="round")

    # Central glowing emerald sprout gem
    _draw_crystal_gem(cv, 12.0, 12.8, 2.8, 3.6, "emerald", z=3.0, rim_mat="wind_mint")
    cv.put_px(11, 11, "amber_sap", 5.0, z=3.6, emissive=True)
    return cv.finalize()


def render_emblem_mystic() -> Image.Image:
    """24x24 Mystic Order Emblem: tarnished-silver diamond crest with faceted astral eye."""
    cv = PixelCanvas(24, 24)
    _paint_emblem_crest_base(cv, "diamond", "void_violet", "tarnished_silver")
    # Faceted almond astral eye
    eye = [
        (5.5, 12.0),
        (9.2, 8.6),
        (12.0, 8.0),
        (14.8, 8.6),
        (18.5, 12.0),
        (14.8, 15.4),
        (12.0, 16.0),
        (9.2, 15.4),
    ]
    cv.paint_polygon(eye, "amethyst", z=2.4, facet_mode="crystal", center=(12.0, 12.0), emissive=True, rim_mat="starlight", rim_width=0.95)
    pupil = [(12.0, 9.4), (13.4, 12.0), (12.0, 14.6), (10.6, 12.0)]
    cv.paint_polygon(pupil, "obsidian", z=3.0, facet_mode="plate", tone_bias=-1.5)
    cv.paint_sparkle(12, 12, "starlight", arm=1, z=3.6)
    return cv.finalize()


# ---------------------------------------------------------------------------
# GROUP C: 6 32x32 Shaded Starter Weapon Relics (Jappa 32x32 HD Detail)
# ---------------------------------------------------------------------------


def render_relic_warrior() -> Image.Image:
    """32x32 Vanguard Greatsword: diagonal split-bevel greatsword with winged solar guard & ruby gem."""
    cv = PixelCanvas(32, 32)
    _draw_diagonal_sword(
        cv, (4.8, 27.2), (27.8, 4.2), blade_w=2.95,
        blade_mat="silver", guard_mat="gold", grip_mat="leather", gem_mat="ruby",
        z_base=1.5, fuller=True,
    )
    for frac in (0.42, 0.54, 0.66):
        rx = int(round(4.8 + 23.0 * frac))
        ry = int(round(27.2 - 23.0 * frac))
        cv.put_px(rx, ry, "solar_fire", 4.6, z=2.2, emissive=True, direct=True)
    cv.paint_sparkle(26, 6, "silver", arm=2, z=4.2)
    cv.paint_sparkle(10, 22, "gold", arm=1, z=4.2)
    return cv.finalize()


def render_relic_mage() -> Image.Image:
    """32x32 Archivist Runestaff: diagonal carved ironwood staff, gold crescent cradle & levitating sapphire."""
    cv = PixelCanvas(32, 32)
    shaft = _sample_bezier((4.5, 27.5), (12.5, 19.5), (20.2, 11.8), steps=44)
    cv.paint_ribbon(shaft, lambda u: 1.55 + 0.35 * u, "wood", z=1.4, mode="round")

    for frac in (0.14, 0.24, 0.34, 0.72, 0.90):
        px = 4.5 + 15.7 * frac
        py = 27.5 - 15.7 * frac
        mat = "sapphire" if frac in (0.24, 0.34) else "gold"
        band = _sample_bezier((px - 1.5, py - 1.5), (px, py), (px + 1.5, py + 1.5), steps=12)
        cv.paint_ribbon(band, lambda u: 0.95, mat, z=2.0, mode="round", tone_bias=0.3)

    cv.paint_volumetric_mass([(4.5, 27.5, 1.8, 1.8)], "bronze", z=2.1, threshold=0.62)

    left_claw = _sample_cubic((19.5, 12.5), (15.5, 9.5), (16.5, 4.5), (22.5, 3.8), steps=32)
    right_claw = _sample_cubic((19.5, 12.5), (22.5, 16.5), (27.5, 15.5), (28.2, 9.5), steps=32)
    cv.paint_ribbon(left_claw, lambda u: 1.65 * (1.0 - 0.42 * u), "gold", z=2.4, mode="ridge", tone_bias=0.25)
    cv.paint_ribbon(right_claw, lambda u: 1.65 * (1.0 - 0.42 * u), "gold", z=2.4, mode="ridge", tone_bias=0.15)

    _draw_crystal_gem(cv, 23.8, 8.2, 3.8, 4.5, "sapphire", z=3.2, angle_deg=-45.0, rim_mat="arcane_cyan")
    cv.paint_layer_crease(3.2)
    cv.paint_sparkle(23, 8, "starlight", arm=2, z=4.5)
    cv.paint_sparkle(15, 7, "arcane_cyan", arm=1, z=4.2)
    cv.paint_sparkle(26, 15, "arcane_cyan", arm=1, z=4.2)
    return cv.finalize()


def render_relic_ranger() -> Image.Image:
    """32x32 Old Road Longbow: recurved laminated yew-and-horn longbow with nocked wind-arrow."""
    cv = PixelCanvas(32, 32)
    cv.paint_ribbon([(7.5, 5.2), (12.2, 19.8), (26.8, 24.5)], lambda u: 0.65, "bone", z=1.1, mode="flat", tone_bias=0.75)

    upper_limb = _sample_cubic((17.5, 14.5), (20.5, 7.0), (14.5, 3.8), (7.2, 4.8), steps=40)
    lower_limb = _sample_cubic((17.5, 14.5), (25.0, 11.5), (28.2, 17.5), (27.2, 24.8), steps=40)
    cv.paint_ribbon(upper_limb, lambda u: 1.95 * (1.0 - 0.42 * u), "wood", z=2.0, mode="round")
    cv.paint_ribbon(lower_limb, lambda u: 1.95 * (1.0 - 0.42 * u), "wood", z=2.0, mode="round")

    for tx, ty in ((7.2, 4.8), (27.2, 24.8)):
        cv.paint_volumetric_mass([(tx, ty, 1.5, 1.5)], "bone", z=2.4, threshold=0.62)
    cv.paint_volumetric_mass([(17.5, 14.5, 2.3, 2.3)], "emerald", z=2.5, threshold=0.62)
    cv.paint_ribbon([(16.0, 13.0), (19.0, 16.0)], lambda u: 1.4, "gold", z=2.7, mode="round")

    _draw_arrow(cv, (7.0, 25.0), (26.5, 5.5), shaft_mat="wood", head_mat="silver", fletch_mat="emerald", z=3.2, scale=1.12)
    cv.paint_layer_crease(3.2)
    cv.paint_sparkle(25, 7, "wind_mint", arm=2, z=4.5)
    return cv.finalize()


def render_relic_rogue() -> Image.Image:
    """32x32 Nightblade Daggers: crossed curved obsidian-and-crimson twin assassin daggers."""
    cv = PixelCanvas(32, 32)
    # Left-to-right curved dagger
    b1 = _sample_cubic((9.5, 22.5), (13.5, 14.0), (18.5, 9.0), (27.2, 4.8), steps=44)
    b1_edge = _sample_cubic((10.4, 21.6), (14.5, 14.5), (19.2, 9.7), (26.4, 5.6), steps=44)
    cv.paint_ribbon(b1, lambda u: 2.35 * (1.0 - 0.50 * u) + 0.35, "dark_steel", z=1.6, mode="ridge")
    cv.paint_ribbon(b1_edge, lambda u: 1.0 * (1.0 - 0.40 * u) + 0.2, "crimson", z=1.9, mode="crescent", emissive=True)
    g1 = _sample_bezier((4.8, 27.2), (7.2, 24.8), (9.8, 22.2), steps=18)
    cv.paint_ribbon(g1, lambda u: 1.35, "shadow_plum", z=2.0, mode="round")
    cv.paint_ribbon([(7.2, 19.6), (12.4, 24.8)], lambda u: 1.25 * math.sin(u * math.pi) + 0.5, "gold", z=2.3, mode="round")
    cv.paint_volumetric_mass([(4.8, 27.2, 1.5, 1.5)], "gold", z=2.3, threshold=0.62)
    cv.put_px(10, 22, "ruby", 5.0, z=2.6, emissive=True)

    # Right-to-left curved dagger overlapping in front with crisp crease separation
    b2 = _sample_cubic((22.5, 22.5), (18.5, 14.0), (13.5, 9.0), (4.8, 4.8), steps=44)
    b2_edge = _sample_cubic((21.6, 21.6), (17.5, 14.5), (12.8, 9.7), (5.6, 5.6), steps=44)
    cv.paint_ribbon(b2, lambda u: 2.35 * (1.0 - 0.50 * u) + 0.35, "steel", z=2.9, mode="ridge")
    cv.paint_ribbon(b2_edge, lambda u: 1.0 * (1.0 - 0.40 * u) + 0.2, "ruby", z=3.2, mode="crescent", emissive=True)
    g2 = _sample_bezier((27.2, 27.2), (24.8, 24.8), (22.2, 22.2), steps=18)
    cv.paint_ribbon(g2, lambda u: 1.35, "shadow_plum", z=3.3, mode="round")
    cv.paint_ribbon([(24.8, 19.6), (19.6, 24.8)], lambda u: 1.25 * math.sin(u * math.pi) + 0.5, "gold", z=3.5, mode="round")
    cv.paint_volumetric_mass([(27.2, 27.2, 1.5, 1.5)], "gold", z=3.5, threshold=0.62)
    cv.paint_layer_crease(2.9)
    cv.put_px(22, 22, "ruby", 5.0, z=3.9, emissive=True)

    cv.paint_sparkle(6, 6, "ruby", arm=2, z=4.5)
    cv.paint_sparkle(26, 6, "crimson", arm=1, z=4.5)
    return cv.finalize()


def render_relic_druid() -> Image.Image:
    """32x32 Heartwood Totem: carved ancient oak totem crowned with bone antlers & glowing heartstone."""
    cv = PixelCanvas(32, 32)
    body = _sample_cubic((15.5, 28.5), (16.5, 22.5), (15.5, 16.5), (16.0, 12.2), steps=36)
    cv.paint_ribbon(body, lambda u: 3.15 - 0.4 * math.sin(u * math.pi), "dark_bark", z=1.6, mode="round")

    cv.paint_ribbon([(12.5, 24.4), (19.5, 24.4)], lambda u: 1.05, "bronze", z=2.1, mode="round", tone_bias=0.2)
    cv.paint_ribbon([(12.8, 17.0), (19.2, 17.0)], lambda u: 1.0, "bronze", z=2.1, mode="round", tone_bias=0.2)
    vine = _sample_cubic((13.0, 26.8), (20.2, 22.5), (12.0, 19.2), (19.5, 14.5), steps=36)
    cv.paint_ribbon(vine, lambda u: 1.1, "emerald", z=2.5, mode="round", tone_bias=0.25)

    for side in (-1.0, 1.0):
        main_a = _sample_cubic(
            (16.0 + side * 2.0, 13.5),
            (16.0 + side * 9.5, 12.8),
            (16.0 + side * 11.8, 7.8),
            (16.0 + side * 8.8, 3.8),
            steps=36,
        )
        cv.paint_ribbon(main_a, lambda u: 1.75 * (1.0 - 0.55 * u) + 0.3, "bone", z=2.2, mode="round")
        tine1 = _sample_bezier(
            (16.0 + side * 8.4, 9.8),
            (16.0 + side * 6.5, 7.2),
            (16.0 + side * 5.2, 4.5),
            steps=20,
        )
        tine2 = _sample_bezier(
            (16.0 + side * 10.6, 8.2),
            (16.0 + side * 12.2, 6.2),
            (16.0 + side * 12.6, 4.2),
            steps=16,
        )
        cv.paint_ribbon(tine1, lambda u: 1.1 * (1.0 - 0.5 * u), "bone", z=2.3, mode="round")
        cv.paint_ribbon(tine2, lambda u: 0.95 * (1.0 - 0.5 * u), "bone", z=2.3, mode="round")

    # Carved glowing totem spirit-eyes & rune chevron on the oak pillar
    for rx, ry in ((14, 20), (18, 20), (16, 22)):
        cv.put_px(rx, ry, "amber_sap", 5.0, z=2.9, emissive=True)

    _draw_crystal_gem(cv, 16.0, 9.2, 3.6, 4.4, "emerald", z=3.2, rim_mat="wind_mint")
    cv.paint_layer_crease(3.2)
    cv.paint_sparkle(16, 9, "amber_sap", arm=2, z=4.5)
    return cv.finalize()


def render_relic_mystic() -> Image.Image:
    """32x32 Returned Focus: tilted tarnished-silver & gold astrolabe orbiting a faceted amethyst crystal."""
    cv = PixelCanvas(32, 32)
    cx, cy = 16.0, 16.0

    # Back halves of rings behind crystal (z=1.5), front halves sweeping in front (z=3.6)
    rad1 = math.radians(-32.0)
    c1, s1 = math.cos(rad1), math.sin(rad1)
    ring1_back = []
    ring1_front = []
    for k in range(49):
        th = (k / 48.0) * 2.0 * math.pi
        px = 11.6 * math.cos(th)
        py = 7.2 * math.sin(th)
        pt = (cx + px * c1 - py * s1, cy + px * s1 + py * c1)
        if th <= math.pi:
            ring1_front.append(pt)
        else:
            ring1_back.append(pt)
    cv.paint_ribbon(ring1_back, lambda u: 1.3, "tarnished_silver", z=1.5, mode="round", tone_bias=0.1)

    rad2 = math.radians(48.0)
    c2, s2 = math.cos(rad2), math.sin(rad2)
    ring2_pts = []
    for k in range(49):
        th = (k / 48.0) * 2.0 * math.pi
        px = 10.8 * math.cos(th)
        py = 5.4 * math.sin(th)
        ring2_pts.append((cx + px * c2 - py * s2, cy + px * s2 + py * c2))
    cv.paint_ribbon(ring2_pts, lambda u: 1.15, "gold", z=2.0, mode="round", tone_bias=0.2)

    for px, py in ((16.0, 3.5), (16.0, 28.5), (3.8, 16.0), (28.2, 16.0)):
        cv.paint_volumetric_mass([(px, py, 1.5, 1.5)], "gold", z=2.5, threshold=0.62, tone_bias=0.35)

    # Central multifaceted amethyst rift crystal
    _draw_crystal_gem(cv, cx, cy, 5.0, 6.2, "amethyst", z=3.0, angle_deg=-22.0, rim_mat="starlight")
    cv.paint_layer_crease(3.0)

    # Front sweeping silver orbital arc passing cleanly in front of the amethyst crystal
    cv.paint_ribbon(ring1_front, lambda u: 1.3, "silver", z=3.6, mode="round", tone_bias=0.25)

    _draw_crystal_gem(cv, 7.2, 8.2, 1.9, 2.5, "void_violet", z=3.2, angle_deg=-40.0, rim_mat="amethyst")
    _draw_crystal_gem(cv, 25.0, 23.8, 1.9, 2.5, "void_violet", z=3.2, angle_deg=-40.0, rim_mat="amethyst")
    cv.paint_sparkle(14, 14, "starlight", arm=2, z=4.5)
    return cv.finalize()


# ---------------------------------------------------------------------------
# GROUP D: 5 16x16 Shaded Stat Badges (Hand-Pixelled Crisp 16x16 RPG Icons)
# ---------------------------------------------------------------------------


def render_stat_dmg() -> Image.Image:
    """16x16 DMG Stat Badge: diagonal crimson-fuller greatsword with gold crossguard."""
    cv = PixelCanvas(16, 16)
    # Hand-crafted 16x16 pixel silhouette with Oklab material & tone precision
    grid = (
        "................",
        "...........SS...",
        "..........SSs...",
        ".........SRss...",
        "........SRss....",
        ".......SRss.....",
        "......SRss......",
        ".....SRss.......",
        "...G.Rss........",
        "....Gss.........",
        "...LGg..........",
        "..LLg.G.........",
        ".GG.............",
        ".Gg.............",
        "................",
        "................",
    )
    legend = {
        "S": ("steel", 4.8, False),
        "s": ("steel", 2.2, False),
        "R": ("ruby", 4.5, True),
        "G": ("gold", 4.5, False),
        "g": ("gold", 1.8, False),
        "L": ("leather", 2.8, False),
    }
    cv.paint_grid(grid, legend, ox=0, oy=0, z=2.0)
    return cv.finalize(dither_strength=0.0, rim_highlight=False)


def render_stat_def() -> Image.Image:
    """16x16 DEF Stat Badge: beveled steel kite shield with gold trim and central boss."""
    cv = PixelCanvas(16, 16)
    grid = (
        "................",
        ".....GGGGGG.....",
        "...GGSSssddGG...",
        "..GSSssSdddgG...",
        "..GSLsSSddsdG...",
        "..GSLSGgddsdG...",
        "..GSSsgGddsdG...",
        "..GssSSdddddG...",
        "...GsSSddddgG...",
        "...GssddddgG....",
        "....GsdddgG.....",
        ".....GddgG......",
        "......GgG.......",
        ".......G........",
        "................",
        "................",
    )
    legend = {
        "G": ("gold", 4.3, False),
        "g": ("gold", 1.7, False),
        "L": ("steel", 5.0, False),
        "S": ("steel", 4.2, False),
        "s": ("steel", 3.1, False),
        "d": ("dark_steel", 1.6, False),
    }
    cv.paint_grid(grid, legend, ox=0, oy=0, z=2.0)
    return cv.finalize(dither_strength=0.0, rim_highlight=False)


def render_stat_arc() -> Image.Image:
    """16x16 ARC Stat Badge: faceted 4-point sapphire crystal star with cyan specular & gold sparks."""
    cv = PixelCanvas(16, 16)
    grid = (
        "................",
        ".......C........",
        "......CCs.......",
        "..G...CBs.......",
        ".....CCBs.......",
        "....CCWBs.......",
        "..CCWWBBssS.....",
        ".CCWWBBBBssS....",
        "..ssBBBBBddS....",
        "....ssBBddd.....",
        ".....sBBdd......",
        "......sBd...G...",
        "......sBd.......",
        ".......d........",
        "................",
        "................",
    )
    legend = {
        "W": ("starlight", 5.0, True),
        "C": ("arcane_cyan", 4.7, True),
        "B": ("sapphire", 3.6, True),
        "s": ("sapphire", 2.3, False),
        "d": ("sapphire", 1.0, False),
        "S": ("sapphire", 0.6, False),
        "G": ("gold", 4.6, True),
    }
    cv.paint_grid(grid, legend, ox=0, oy=0, z=2.0)
    return cv.finalize(dither_strength=0.0, rim_highlight=False)


def render_stat_agi() -> Image.Image:
    """16x16 AGI Stat Badge: sweeping emerald wind wing/feather with gold quill shaft."""
    cv = PixelCanvas(16, 16)
    grid = (
        "................",
        ".........MMm....",
        ".......MMMEee...",
        "......MMEEee....",
        ".....MMEGEe.....",
        "....MMEGEee.....",
        "...MMEGEe.......",
        "...MEGEee.......",
        "..MEGEe.........",
        "..EGEee.........",
        "...GEEe.........",
        "..GgE...........",
        ".Gg.............",
        ".g..............",
        "................",
        "................",
    )
    legend = {
        "M": ("wind_mint", 4.9, True),
        "m": ("wind_mint", 3.5, False),
        "E": ("emerald", 3.8, False),
        "e": ("emerald", 1.7, False),
        "G": ("gold", 4.5, False),
        "g": ("gold", 2.0, False),
    }
    cv.paint_grid(grid, legend, ox=0, oy=0, z=2.0)
    return cv.finalize(dither_strength=0.0, rim_highlight=False)


def render_stat_vit() -> Image.Image:
    """16x16 VIT Stat Badge: faceted ruby heart elixir vial with gold stopper and crisp glint."""
    cv = PixelCanvas(16, 16)
    grid = (
        "................",
        "......GGg.......",
        ".....GGgg.......",
        "......IIi.......",
        "...IIR..RII.....",
        "..IWRRRrRRrI....",
        "..IRWRRrRRdI....",
        "..IRRRRrrrdd....",
        "..IRRRrrrrdd....",
        "...IRrrrrdd.....",
        "....IRrrdd......",
        ".....IRdd.......",
        "......Id........",
        "................",
        "................",
        "................",
    )
    legend = {
        "G": ("gold", 4.6, False),
        "g": ("gold", 2.0, False),
        "I": ("ice_glass", 4.4, False),
        "i": ("ice_glass", 2.2, False),
        "W": ("ruby", 5.0, True),
        "R": ("ruby", 3.9, True),
        "r": ("crimson", 2.4, False),
        "d": ("crimson", 0.9, False),
    }
    cv.paint_grid(grid, legend, ox=0, oy=0, z=2.0)
    return cv.finalize(dither_strength=0.0, rim_highlight=False)


# ---------------------------------------------------------------------------
# Public Registries & Unified Icon Accessors
# ---------------------------------------------------------------------------

SKILL_BUILDERS: Dict[str, Tuple[str, str, Callable[[], Image.Image]]] = {
    "aegis_charge": ("warrior", "Aegis Charge", render_skill_aegis_charge),
    "sundering_cleave": ("warrior", "Sundering Cleave", render_skill_sundering_cleave),
    "bastion_stance": ("warrior", "Bastion Stance", render_skill_bastion_stance),
    "arcane_lance": ("mage", "Arcane Lance", render_skill_arcane_lance),
    "runic_nova": ("mage", "Runic Nova", render_skill_runic_nova),
    "aether_ward": ("mage", "Aether Ward", render_skill_aether_ward),
    "piercing_shot": ("ranger", "Piercing Shot", render_skill_piercing_shot),
    "gale_volley": ("ranger", "Gale Volley", render_skill_gale_volley),
    "horizon_step": ("ranger", "Horizon Step", render_skill_horizon_step),
    "shadowstep": ("rogue", "Shadowstep", render_skill_shadowstep),
    "twin_fang": ("rogue", "Twin Fang", render_skill_twin_fang),
    "smoke_veil": ("rogue", "Smoke Veil", render_skill_smoke_veil),
    "verdant_mend": ("druid", "Verdant Mend", render_skill_verdant_mend),
    "earthen_grasp": ("druid", "Earthen Grasp", render_skill_earthen_grasp),
    "thorn_barrier": ("druid", "Thorn Barrier", render_skill_thorn_barrier),
    "rift_bolt": ("mystic", "Rift Bolt", render_skill_rift_bolt),
    "astral_tether": ("mystic", "Astral Tether", render_skill_astral_tether),
    "veil_collapse": ("mystic", "Veil Collapse", render_skill_veil_collapse),
}

EMBLEM_BUILDERS: Dict[str, Tuple[str, Callable[[], Image.Image]]] = {
    "warrior": ("Warrior Crest", render_emblem_warrior),
    "mage": ("Mage Crest", render_emblem_mage),
    "ranger": ("Ranger Crest", render_emblem_ranger),
    "rogue": ("Rogue Crest", render_emblem_rogue),
    "druid": ("Druid Crest", render_emblem_druid),
    "mystic": ("Mystic Crest", render_emblem_mystic),
}

RELIC_BUILDERS: Dict[str, Tuple[str, Callable[[], Image.Image]]] = {
    "warrior": ("Vanguard Greatsword", render_relic_warrior),
    "mage": ("Archivist Runestaff", render_relic_mage),
    "ranger": ("Old Road Longbow", render_relic_ranger),
    "rogue": ("Nightblade Daggers", render_relic_rogue),
    "druid": ("Heartwood Totem", render_relic_druid),
    "mystic": ("Returned Astrolabe", render_relic_mystic),
}

STAT_BUILDERS: Dict[str, Tuple[str, Callable[[], Image.Image]]] = {
    "DMG": ("DMG", render_stat_dmg),
    "DEF": ("DEF", render_stat_def),
    "ARC": ("ARC", render_stat_arc),
    "AGI": ("AGI", render_stat_agi),
    "VIT": ("VIT", render_stat_vit),
}


def render_all_icons() -> Dict[str, Dict[str, Image.Image]]:
    """Render all 35 icons grouped by category."""
    return {
        "skills": {k: fn() for k, (_, _, fn) in SKILL_BUILDERS.items()},
        "emblems": {k: fn() for k, (_, fn) in EMBLEM_BUILDERS.items()},
        "relics": {k: fn() for k, (_, fn) in RELIC_BUILDERS.items()},
        "stats": {k: fn() for k, (_, fn) in STAT_BUILDERS.items()},
    }


def audit_icon(img: Image.Image) -> Dict[str, Any]:
    """Audit a single RGBA pixel-art icon for binary alpha, zero #000000, and outline integrity."""
    arr = np.array(img.convert("RGBA"), dtype=np.uint8)
    a = arr[:, :, 3]
    opaque = a == 255
    semi_haze = int(np.count_nonzero((a > 0) & (a < 240)))
    near_haze = int(np.count_nonzero((a >= 240) & (a < 255)))
    rgb = arr[:, :, :3]
    pure_black = int(
        np.count_nonzero(opaque & (rgb[:, :, 0] == 0) & (rgb[:, :, 1] == 0) & (rgb[:, :, 2] == 0))
    )
    ink_px = int(
        np.count_nonzero(
            opaque
            & (rgb[:, :, 0] == INK_OUTLINE_RGB[0])
            & (rgb[:, :, 1] == INK_OUTLINE_RGB[1])
            & (rgb[:, :, 2] == INK_OUTLINE_RGB[2])
        )
    )
    unique_cols = len(set(map(tuple, rgb[opaque].tolist()))) if np.any(opaque) else 0
    return {
        "size": [int(img.width), int(img.height)],
        "opaque_px": int(np.count_nonzero(opaque)),
        "coverage_pct": round(100.0 * float(np.count_nonzero(opaque)) / float(img.width * img.height), 2),
        "semi_haze_px": semi_haze,
        "near_haze_px": near_haze,
        "pure_black_px": pure_black,
        "ink_outline_px": ink_px,
        "unique_colors": unique_cols,
        "passed": (semi_haze == 0 and near_haze == 0 and pure_black == 0 and ink_px >= 12),
    }


# ---------------------------------------------------------------------------
# Crisp 5x7 Pixel Bitmap Font (Zero TTF, Pure ASCII, Zero ImageDraw)
# ---------------------------------------------------------------------------

FONT_5X7: Dict[str, Tuple[str, ...]] = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    ":": (".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    ".": (".....", ".....", ".....", ".....", ".....", "..#..", "..#.."),
    "(": ("..#..", ".#...", "#....", "#....", "#....", ".#...", "..#.."),
    ")": ("..#..", "...#.", "....#", "....#", "....#", "...#.", "..#.."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "#": (".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."),
    "%": ("##..#", "##.#.", "..#..", ".#...", "#.##.", "#..##", "....."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}


def _draw_bitmap_text(
    buf: np.ndarray,
    text: str,
    x: int,
    y: int,
    color: RGB,
    scale: int = 1,
) -> None:
    h, w, _ = buf.shape
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit != "#":
                    continue
                px0 = cx + rx * scale
                py0 = y + ry * scale
                px1 = min(w, px0 + scale)
                py1 = min(h, py0 + scale)
                if px0 < w and py0 < h and px1 > 0 and py1 > 0:
                    buf[max(0, py0):py1, max(0, px0):px1, :3] = color
                    buf[max(0, py0):py1, max(0, px0):px1, 3] = 255
        cx += 6 * scale


def _fill_rect(
    buf: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: RGB
) -> None:
    h, w, _ = buf.shape
    ax0, ay0 = max(0, x0), max(0, y0)
    ax1, ay1 = min(w, x1), min(h, y1)
    if ax1 > ax0 and ay1 > ay0:
        buf[ay0:ay1, ax0:ax1, :3] = color
        buf[ay0:ay1, ax0:ax1, 3] = 255


def _stroke_rect(
    buf: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: RGB, thick: int = 1
) -> None:
    _fill_rect(buf, x0, y0, x1, y0 + thick, color)
    _fill_rect(buf, x0, y1 - thick, x1, y1, color)
    _fill_rect(buf, x0, y0, x0 + thick, y1, color)
    _fill_rect(buf, x1 - thick, y0, x1, y1, color)


def _blit_rgba(dst: np.ndarray, src_img: Image.Image, x: int, y: int) -> None:
    src = np.array(src_img.convert("RGBA"), dtype=np.uint8)
    sh, sw, _ = src.shape
    dh, dw, _ = dst.shape
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(dw, x + sw)
    y1 = min(dh, y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    sx0 = x0 - x
    sy0 = y0 - y
    sx1 = sx0 + (x1 - x0)
    sy1 = sy0 + (y1 - y0)
    region = src[sy0:sy1, sx0:sx1]
    mask = region[:, :, 3] >= 128
    dst_slice = dst[y0:y1, x0:x1]
    dst_slice[mask] = region[mask]


# ---------------------------------------------------------------------------
# 4x Nearest-Neighbor Proof Sheet + 1x Readability Strip
# ---------------------------------------------------------------------------


def render_proof_sheet(out_path: Path, scale: int = 4) -> Dict[str, Any]:
    """Render all 35 icons at 4x nearest-neighbor alongside 1x actual-size verification tiles."""
    icons = render_all_icons()

    audits: Dict[str, Dict[str, Any]] = {}
    all_passed = True
    total_black = 0
    total_haze = 0

    for cat, group in icons.items():
        for name, img in group.items():
            key = f"{cat}/{name}"
            rep = audit_icon(img)
            audits[key] = rep
            total_black += rep["pure_black_px"]
            total_haze += rep["semi_haze_px"] + rep["near_haze_px"]
            if not rep["passed"]:
                all_passed = False

    # Layout dimensions
    bg_outer: RGB = (22, 26, 36)
    card_bg: RGB = (34, 40, 54)
    card_border: RGB = (64, 74, 98)
    gold_hdr: RGB = (236, 194, 102)
    text_main: RGB = (232, 236, 246)
    text_dim: RGB = (154, 166, 192)
    slot_bg: RGB = (26, 31, 44)

    order_accent: Dict[str, RGB] = {
        "warrior": (236, 174, 78),
        "mage": (96, 186, 252),
        "ranger": (92, 224, 146),
        "rogue": (240, 92, 118),
        "druid": (122, 220, 114),
        "mystic": (186, 126, 250),
    }

    pad = 24
    cols = 6
    cell_w = 186
    skill_cell_h = 178
    emblem_cell_h = 148
    relic_cell_h = 182
    stat_cell_h = 120

    W = pad * 2 + cols * cell_w + (cols - 1) * 14
    H = (
        76  # top header
        + 30 + 3 * skill_cell_h + 2 * 12  # 18 skills (3 rows x 6 cols)
        + 36 + emblem_cell_h  # 6 emblems
        + 36 + relic_cell_h  # 6 relics
        + 36 + stat_cell_h  # 5 stat badges + 1x strip summary
        + pad
    )

    canvas = np.zeros((H, W, 4), dtype=np.uint8)
    _fill_rect(canvas, 0, 0, W, H, bg_outer)

    # Top Title & Audit Summary
    _draw_bitmap_text(
        canvas,
        "OMNI V12 EXOTIC RPG PIXEL-ART ICONS (4X NEAREST-NEIGHBOR + 1X ACTUAL)",
        pad, 16, gold_hdr, scale=2,
    )
    status_line = (
        f"35 ICONS | OKLAB 6-STEP RAMPS | #141013 INK OUTLINE | "
        f"PURE BLACK: {total_black} | EDGE HAZE: {total_haze} | AUDIT: {'PASS' if all_passed else 'FAIL'}"
    )
    _draw_bitmap_text(canvas, status_line, pad, 42, text_dim, scale=1)
    _fill_rect(canvas, pad, 58, W - pad, 60, card_border)

    # Section 1: 18 Skill Icons (3 rows x 6 columns, arranged by Order per column)
    y_cur = 74
    _draw_bitmap_text(
        canvas,
        "18 SIGNATURE 32X32 SKILL ICONS (5 PLAYABLE ORDERS + MYSTIC LORE)",
        pad, y_cur, gold_hdr, scale=1,
    )
    y_cur += 18

    order_list = ["warrior", "mage", "ranger", "rogue", "druid", "mystic"]
    skills_by_order: Dict[str, List[str]] = {o: [] for o in order_list}
    for sid, (order_id, _, _) in SKILL_BUILDERS.items():
        skills_by_order[order_id].append(sid)

    for row_idx in range(3):
        for col_idx, order_id in enumerate(order_list):
            sid = skills_by_order[order_id][row_idx]
            _, label, _ = SKILL_BUILDERS[sid]
            img = icons["skills"][sid]
            cx = pad + col_idx * (cell_w + 14)
            cy = y_cur + row_idx * (skill_cell_h + 12)
            _fill_rect(canvas, cx, cy, cx + cell_w, cy + skill_cell_h, card_bg)
            _stroke_rect(canvas, cx, cy, cx + cell_w, cy + skill_cell_h, order_accent[order_id], thick=1)
            # Icon 4x tile
            sx = cx + 12
            sy = cy + 12
            _fill_rect(canvas, sx - 2, sy - 2, sx + 128 + 2, sy + 128 + 2, slot_bg)
            img4 = img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
            _blit_rgba(canvas, img4, sx, sy)
            # Actual 1x preview tile at top-right of card
            ox1 = cx + cell_w - 40
            oy1 = cy + 12
            _fill_rect(canvas, ox1 - 2, oy1 - 2, ox1 + 32 + 2, oy1 + 32 + 2, slot_bg)
            _blit_rgba(canvas, img, ox1, oy1)
            _draw_bitmap_text(canvas, "1X", ox1 + 10, oy1 + 38, text_dim, scale=1)
            # Labels
            _draw_bitmap_text(canvas, order_id.upper(), cx + 10, cy + 146, order_accent[order_id], scale=1)
            _draw_bitmap_text(canvas, label[:22], cx + 10, cy + 160, text_main, scale=1)

    y_cur += 3 * skill_cell_h + 2 * 12 + 20

    # Section 2: 6 Order Emblems (24x24)
    _draw_bitmap_text(canvas, "6 SHADED 24X24 METALLIC BEVELED ORDER EMBLEMS", pad, y_cur, gold_hdr, scale=1)
    y_cur += 16
    for col_idx, order_id in enumerate(order_list):
        label, _ = EMBLEM_BUILDERS[order_id]
        img = icons["emblems"][order_id]
        cx = pad + col_idx * (cell_w + 14)
        cy = y_cur
        _fill_rect(canvas, cx, cy, cx + cell_w, cy + emblem_cell_h, card_bg)
        _stroke_rect(canvas, cx, cy, cx + cell_w, cy + emblem_cell_h, order_accent[order_id], thick=1)
        sx = cx + 18
        sy = cy + 14
        _fill_rect(canvas, sx - 2, sy - 2, sx + 96 + 2, sy + 96 + 2, slot_bg)
        img4 = img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
        _blit_rgba(canvas, img4, sx, sy)
        # 1x preview
        ox1 = cx + cell_w - 40
        oy1 = cy + 18
        _fill_rect(canvas, ox1 - 2, oy1 - 2, ox1 + 24 + 2, oy1 + 24 + 2, slot_bg)
        _blit_rgba(canvas, img, ox1, oy1)
        _draw_bitmap_text(canvas, "1X", ox1 + 6, oy1 + 30, text_dim, scale=1)
        _draw_bitmap_text(canvas, label[:22], cx + 10, cy + 124, text_main, scale=1)

    y_cur += emblem_cell_h + 20

    # Section 3: 6 Starter Weapon Relics (32x32)
    _draw_bitmap_text(canvas, "6 SHADED 32X32 STARTER WEAPON RELICS (JAPPA 32X32 DETAIL)", pad, y_cur, gold_hdr, scale=1)
    y_cur += 16
    for col_idx, order_id in enumerate(order_list):
        label, _ = RELIC_BUILDERS[order_id]
        img = icons["relics"][order_id]
        cx = pad + col_idx * (cell_w + 14)
        cy = y_cur
        _fill_rect(canvas, cx, cy, cx + cell_w, cy + relic_cell_h, card_bg)
        _stroke_rect(canvas, cx, cy, cx + cell_w, cy + relic_cell_h, order_accent[order_id], thick=1)
        sx = cx + 12
        sy = cy + 12
        _fill_rect(canvas, sx - 2, sy - 2, sx + 128 + 2, sy + 128 + 2, slot_bg)
        img4 = img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
        _blit_rgba(canvas, img4, sx, sy)
        ox1 = cx + cell_w - 40
        oy1 = cy + 12
        _fill_rect(canvas, ox1 - 2, oy1 - 2, ox1 + 32 + 2, oy1 + 32 + 2, slot_bg)
        _blit_rgba(canvas, img, ox1, oy1)
        _draw_bitmap_text(canvas, "1X", ox1 + 10, oy1 + 38, text_dim, scale=1)
        _draw_bitmap_text(canvas, order_id.upper(), cx + 10, cy + 148, order_accent[order_id], scale=1)
        _draw_bitmap_text(canvas, label[:22], cx + 10, cy + 162, text_main, scale=1)

    y_cur += relic_cell_h + 20

    # Section 4: 5 Stat Badges (16x16)
    _draw_bitmap_text(canvas, "5 SHADED 16X16 STAT BADGES (DMG / DEF / ARC / AGI / VIT)", pad, y_cur, gold_hdr, scale=1)
    y_cur += 16
    stat_colors: Dict[str, RGB] = {
        "DMG": (240, 92, 112),
        "DEF": (150, 186, 232),
        "ARC": (96, 198, 252),
        "AGI": (96, 226, 152),
        "VIT": (246, 98, 134),
    }
    for col_idx, stat_id in enumerate(("DMG", "DEF", "ARC", "AGI", "VIT")):
        img = icons["stats"][stat_id]
        cx = pad + col_idx * (cell_w + 14)
        cy = y_cur
        _fill_rect(canvas, cx, cy, cx + cell_w, cy + stat_cell_h, card_bg)
        _stroke_rect(canvas, cx, cy, cx + cell_w, cy + stat_cell_h, stat_colors[stat_id], thick=1)
        sx = cx + 22
        sy = cy + 18
        _fill_rect(canvas, sx - 2, sy - 2, sx + 64 + 2, sy + 64 + 2, slot_bg)
        img4 = img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
        _blit_rgba(canvas, img4, sx, sy)
        # 1x preview
        ox1 = cx + 114
        oy1 = cy + 28
        _fill_rect(canvas, ox1 - 2, oy1 - 2, ox1 + 16 + 2, oy1 + 16 + 2, slot_bg)
        _blit_rgba(canvas, img, ox1, oy1)
        _draw_bitmap_text(canvas, "1X", ox1 + 2, oy1 + 22, text_dim, scale=1)
        _draw_bitmap_text(canvas, stat_id, cx + 22, cy + 96, stat_colors[stat_id], scale=2)

    # 6th slot: Quality Gate Summary Card
    cx = pad + 5 * (cell_w + 14)
    cy = y_cur
    _fill_rect(canvas, cx, cy, cx + cell_w, cy + stat_cell_h, card_bg)
    _stroke_rect(canvas, cx, cy, cx + cell_w, cy + stat_cell_h, gold_hdr, thick=1)
    _draw_bitmap_text(canvas, "QUALITY GATES", cx + 12, cy + 14, gold_hdr, scale=1)
    _draw_bitmap_text(canvas, "SKILLS:  18 X 32PX", cx + 12, cy + 32, text_main, scale=1)
    _draw_bitmap_text(canvas, "EMBLEMS:  6 X 24PX", cx + 12, cy + 46, text_main, scale=1)
    _draw_bitmap_text(canvas, "RELICS:   6 X 32PX", cx + 12, cy + 60, text_main, scale=1)
    _draw_bitmap_text(canvas, "STATS:    5 X 16PX", cx + 12, cy + 74, text_main, scale=1)
    _draw_bitmap_text(canvas, f"000000: {total_black}  HAZE: {total_haze}", cx + 12, cy + 92, (112, 232, 148), scale=1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(canvas, mode="RGBA").save(out_path, format="PNG")

    return {
        "proof_path": str(out_path),
        "total_icons": len(audits),
        "all_passed": all_passed,
        "total_pure_black_px": total_black,
        "total_semi_haze_px": total_haze,
        "audits": audits,
    }


def export_icon_pack(out_dir: Path) -> Dict[str, str]:
    """Export all 35 icons as individual PNGs into out_dir."""
    icons = render_all_icons()
    written: Dict[str, str] = {}
    for cat, group in icons.items():
        sub = out_dir / cat
        sub.mkdir(parents=True, exist_ok=True)
        for name, img in group.items():
            fp = sub / f"{name.lower()}.png"
            img.save(fp, format="PNG")
            written[f"{cat}/{name}"] = str(fp)
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render hand-shaded Exotic RPG pixel-art icons and 4x proof sheet."
    )
    parser.add_argument(
        "--proof",
        type=Path,
        default=Path("/root/omnisamp/rnd_lab/reviews/ex_v12_icons_proof_4x.png"),
        help="Path for the 4x nearest-neighbor proof sheet PNG.",
    )
    parser.add_argument(
        "--export-dir",
        type=Path,
        default=None,
        help="Optional directory to also export all 35 individual icon PNGs.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit full audit JSON to stdout.",
    )
    args = parser.parse_args(argv)

    report = render_proof_sheet(args.proof, scale=4)
    if args.export_dir is not None:
        report["exported"] = export_icon_pack(args.export_dir)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"[exotic_icons_art] Rendered {report['total_icons']} icons -> {report['proof_path']} "
            f"(passed={report['all_passed']}, pure_black={report['total_pure_black_px']}, "
            f"haze={report['total_semi_haze_px']})"
        )
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

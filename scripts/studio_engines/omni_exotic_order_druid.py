#!/usr/bin/env python3
"""Clean-Skin 3D weapon builder for Exotic: The Returned: Heartwood Keeper Stag Totem.

Builds and stages `exotic_druid_heartwood_totem_3d` using omni_skin_shader.CleanSkinAssembler:
  - Living heartwood crozier totem with 3D sweeping stag-antler crown, glowing emerald
    seed core, and 0.0v alpha-cutout glowing vine leaves and druid rune halo.
  - Articulated rig: root -> weapon_handle -> staff_guard -> weapon_head, plus 2-link
    tassel_ribbon_1 -> tassel_ribbon_2 chain with >= 0.08s phase lag follow-through.
  - Pure 0.05s tick-snapped catmullrom clips (idle + 4-phase attack with >= 3.5x burst
    velocity and hitstop plateau, 0 Molang).
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple, Union

import numpy as np

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_model_judge as omj
import omni_skin_shader as oss


SLUG = "exotic_druid_heartwood_totem_3d"
TITLE = "Heartwood Keeper Stag Totem"

STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/weapons/exotic_druid_heartwood_totem_3d"
)
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)

# Canonical palette anchors: primary=(70, 190, 95), accent=(218, 196, 128), dark=(58, 44, 34)
RGB_PRIMARY = (70, 190, 95)
RGB_ACCENT = (218, 196, 128)
RGB_DARK = (58, 44, 34)

# Uniform texel density across all solid cubes and 0.0v cutout planes (gives >=20px on seed core)
UNIFORM_TD = 5.0


def _snap(t: float) -> float:
    """Snap a keyframe timestamp strictly to the 0.05s (20 TPS) grid."""
    val = round(round(float(t) / 0.05) * 0.05, 2)
    return 0.0 if abs(val) < 1e-6 else val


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


def _blend_rgb(
    c0: Tuple[int, int, int],
    c1: Tuple[int, int, int],
    t: np.ndarray,
) -> np.ndarray:
    tt = np.clip(t, 0.0, 1.0)[..., None]
    a = np.array(c0, dtype=np.float64)[None, None, :]
    b = np.array(c1, dtype=np.float64)[None, None, :]
    return np.clip(np.round(a * (1.0 - tt) + b * tt), 0.0, 255.0).astype(np.uint8)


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


# ---------------------------------------------------------------------------
# Custom Smooth Oklab Alpha-Cutout & Emissive Painters
# ---------------------------------------------------------------------------


def _paint_emerald_seed_face(
    pw: int, ph: int, _base_rgba: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint smooth luminous emerald seed heart with subtle golden vein accents."""
    u, v = _uv_grid(pw, ph)
    dx = (u - 0.5) * 2.0
    dy = (v - 0.52) * 1.95
    r = np.hypot(dx * 1.15, dy)

    core_t = np.clip(1.0 - r * 0.90, 0.0, 1.0)
    vein_band = np.exp(-np.square(dx / 0.26)) * np.exp(-np.square((dy + 0.05) / 0.65))
    glow_t = np.clip(core_t * 0.72 + vein_band * 0.40, 0.0, 1.0)

    rgb = _blend_rgb((46, 138, 68), (154, 242, 166), glow_t)
    gold_t = np.clip(
        np.exp(-np.square((np.abs(dy) - 0.74) / 0.17)) * np.exp(-np.square(dx / 0.55)),
        0.0,
        1.0,
    )
    gold_rgb = np.array(RGB_ACCENT, dtype=np.float64)[None, None, :]
    rgb = np.clip(
        np.round(
            rgb.astype(np.float64) * (1.0 - 0.34 * gold_t[..., None])
            + gold_rgb * (0.34 * gold_t[..., None])
        ),
        0.0,
        255.0,
    ).astype(np.uint8)

    rgba = np.empty((ph, pw, 4), dtype=np.uint8)
    rgba[:, :, :3] = rgb
    rgba[:, :, 3] = 255

    em = _blank_rgba(pw, ph)
    em_mask = glow_t > 0.28
    em_rgb = _blend_rgb(RGB_PRIMARY, (196, 252, 204), np.clip((glow_t - 0.28) / 0.72, 0.0, 1.0))
    em[em_mask, :3] = em_rgb[em_mask]
    em[em_mask, 3] = 255
    return rgba, em


def _paint_druid_rune_halo(
    pw: int, ph: int, _base: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Paint concentric druid heartwood rune halo cutout with transparent interior and corners."""
    u, v = _uv_grid(pw, ph)
    dx = (u - 0.5) * 2.0
    dy = (v - 0.5) * 2.0
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    rgba = _blank_rgba(pw, ph)
    em = _blank_rgba(pw, ph)

    ring_outer = (r >= 0.78) & (r <= 0.90)
    ring_inner = (r >= 0.60) & (r <= 0.68)
    rune_arc = (r >= 0.68) & (r <= 0.78) & (np.abs(np.sin(ang * 6.0)) > 0.54)
    leaf_nodes = (r >= 0.87) & (r <= 0.96) & (np.abs(np.cos(ang * 4.0)) > 0.78)

    grad_t = np.clip(0.5 + 0.5 * np.sin(ang * 2.0 + 0.6), 0.0, 1.0)
    gold_grad = _blend_rgb((186, 162, 98), (232, 214, 152), grad_t)
    em_grad = _blend_rgb(RGB_PRIMARY, (150, 244, 164), grad_t)

    rgba[ring_outer, :3] = gold_grad[ring_outer]
    rgba[ring_outer, 3] = 255
    rgba[ring_inner, :3] = em_grad[ring_inner]
    rgba[ring_inner, 3] = 255
    rgba[rune_arc, :3] = em_grad[rune_arc]
    rgba[rune_arc, 3] = 255
    rgba[leaf_nodes, :3] = em_grad[leaf_nodes]
    rgba[leaf_nodes, 3] = 255

    glow_mask = ring_inner | rune_arc | leaf_nodes
    em[glow_mask, :3] = em_grad[glow_mask]
    em[glow_mask, 3] = 255
    return rgba, em


def _paint_vine_leaf_spray(
    flip_u: bool = False,
    flip_v: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint an arching living vine with sculpted glowing emerald leaves (0.0v cutout)."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        if flip_u:
            u = 1.0 - u
        if flip_v:
            v = 1.0 - v

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        stem_v = 0.82 - 0.66 * np.power(np.clip(u, 0.0, 1.0), 0.85) + 0.08 * np.sin(u * math.pi * 1.4)
        stem_mask = (u >= 0.05) & (u <= 0.92) & (np.abs(v - stem_v) <= 0.044)

        leaf_specs = (
            (0.24, 0.56, 0.18, 0.10, -0.55),
            (0.46, 0.42, 0.21, 0.11, -0.35),
            (0.68, 0.30, 0.20, 0.10, -0.25),
            (0.56, 0.66, 0.19, 0.095, 0.48),
        )
        leaf_mask = np.zeros((ph, pw), dtype=bool)
        vein_mask = np.zeros((ph, pw), dtype=bool)
        tip_glow = np.zeros((ph, pw), dtype=np.float64)

        for cx, cy, rx, ry, ang in leaf_specs:
            ca = math.cos(ang)
            sa = math.sin(ang)
            du = u - cx
            dv = v - cy
            lu = (du * ca + dv * sa) / rx
            lv = (-du * sa + dv * ca) / ry
            taper = np.maximum(0.0, 1.0 - np.square(lu))
            in_leaf = (np.abs(lu) <= 0.98) & (np.abs(lv) <= taper * 0.95)
            leaf_mask |= in_leaf
            vein_mask |= in_leaf & (np.abs(lv) <= 0.22) & (lu >= -0.75)
            local_t = np.clip(0.5 * (lu + 1.0), 0.0, 1.0)
            tip_glow = np.where(in_leaf, np.maximum(tip_glow, local_t), tip_glow)

        stem_rgb = _blend_rgb(RGB_DARK, (92, 74, 52), u)
        rgba[stem_mask, :3] = stem_rgb[stem_mask]
        rgba[stem_mask, 3] = 255

        leaf_rgb = _blend_rgb((48, 140, 70), (144, 238, 158), tip_glow)
        rgba[leaf_mask, :3] = leaf_rgb[leaf_mask]
        rgba[leaf_mask, 3] = 255

        vein_rgb = _blend_rgb(RGB_PRIMARY, (206, 252, 206), np.clip(tip_glow * 0.8 + 0.2, 0.0, 1.0))
        rgba[vein_mask, :3] = vein_rgb[vein_mask]

        em_mask = vein_mask | (leaf_mask & (tip_glow >= 0.56))
        em[em_mask, :3] = vein_rgb[em_mask]
        em[em_mask, 3] = 255
        return rgba, em

    return _fn


def _paint_hanging_vine_tendril(
    mirror: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a vertical S-curved druid vine tendril with glowing emerald leaves and gold buds."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        if mirror:
            u = 1.0 - u

        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        center_u = 0.50 + 0.17 * np.sin(v * math.pi * 2.1)
        stem = (v >= 0.04) & (v <= 0.94) & (np.abs(u - center_u) <= 0.055)

        leaf_mask = np.zeros((ph, pw), dtype=bool)
        vein_mask = np.zeros((ph, pw), dtype=bool)
        bud_mask = np.zeros((ph, pw), dtype=bool)
        glow_w = np.zeros((ph, pw), dtype=np.float64)

        nodes = (
            (0.32, 0.22, -0.55),
            (0.68, 0.44, 0.55),
            (0.34, 0.66, -0.48),
            (0.54, 0.86, 0.15),
        )
        for cx, cy, ang in nodes:
            ca = math.cos(ang)
            sa = math.sin(ang)
            du = u - cx
            dv = v - cy
            lu = (du * ca + dv * sa) / 0.20
            lv = (-du * sa + dv * ca) / 0.11
            taper = np.maximum(0.0, 1.0 - np.square(lu))
            in_l = (np.abs(lu) <= 0.96) & (np.abs(lv) <= taper * 0.95)
            leaf_mask |= in_l
            vein_mask |= in_l & (np.abs(lv) <= 0.24)
            glow_w = np.where(in_l, np.maximum(glow_w, np.clip(0.5 * (lu + 1.0), 0.0, 1.0)), glow_w)
            bud_mask |= np.hypot((u - cx) / 0.06, (v - (cy - 0.07)) / 0.04) <= 1.0

        stem_rgb = _blend_rgb(RGB_DARK, (90, 72, 50), v)
        rgba[stem, :3] = stem_rgb[stem]
        rgba[stem, 3] = 255

        leaf_rgb = _blend_rgb((52, 146, 74), (146, 240, 160), glow_w)
        rgba[leaf_mask, :3] = leaf_rgb[leaf_mask]
        rgba[leaf_mask, 3] = 255

        rgba[bud_mask, :3] = np.array(RGB_ACCENT, dtype=np.uint8)
        rgba[bud_mask, 3] = 255

        em_mask = vein_mask | (leaf_mask & (glow_w >= 0.54)) | bud_mask
        em_rgb = _blend_rgb(RGB_PRIMARY, (214, 250, 198), np.clip(glow_w * 0.75 + 0.25, 0.0, 1.0))
        em[em_mask, :3] = em_rgb[em_mask]
        em[em_mask, 3] = 255
        return rgba, em

    return _fn


def _paint_vine_tassel_ribbon(
    emissive_tip: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint braided gold-and-emerald druid cloth tassel splitting into twin glowing leaf tips."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        rgba = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        half_w = 0.24 + 0.14 * np.sin(np.clip(v, 0.0, 1.0) * math.pi)
        outer_ok = (v >= 0.04) & (v <= 0.96) & (np.abs(u - 0.5) <= half_w)
        notch = (v >= 0.62) & (np.abs(u - 0.5) <= (v - 0.62) * 0.52)
        sil = outer_ok & (~notch)

        edge_dist = half_w - np.abs(u - 0.5)
        border = sil & (edge_dist <= 0.075)
        rune_stripe = sil & (np.abs(u - 0.5) <= 0.055) & (v <= 0.58)
        tip_zone = sil & (v >= 0.66)

        cloth_rgb = _blend_rgb((184, 160, 102), RGB_ACCENT, 1.0 - v * 0.5)
        vine_rgb = _blend_rgb(RGB_PRIMARY, (152, 244, 166), np.clip(v, 0.0, 1.0))

        rgba[sil, :3] = cloth_rgb[sil]
        rgba[sil, 3] = 255
        rgba[border | rune_stripe, :3] = vine_rgb[border | rune_stripe]
        if emissive_tip:
            rgba[tip_zone, :3] = vine_rgb[tip_zone]
            em_mask = tip_zone | rune_stripe
            em[em_mask, :3] = vine_rgb[em_mask]
            em[em_mask, 3] = 255
        return rgba, em

    return _fn


# ---------------------------------------------------------------------------
# 3D Weapon Builder: Heartwood Keeper Stag Totem
# ---------------------------------------------------------------------------


def build_exotic_druid_heartwood_totem_3d(
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build CleanSkinAssembler Blockbench 4.10 rig for exotic_druid_heartwood_totem_3d."""
    asm = oss.CleanSkinAssembler(
        name=SLUG,
        format_version="4.10",
        default_td=UNIFORM_TD,
    )

    # Material palette anchored to primary=(70, 190, 95), accent=(218, 196, 128), dark=(58, 44, 34)
    mat_bark = _mat(RGB_DARK, style="silk_cloth", subsurface=0.004)
    mat_root = _mat((46, 35, 27), style="silk_cloth", subsurface=0.003)
    mat_grain = _mat((84, 65, 48), style="silk_cloth", subsurface=0.005)
    mat_moss = _mat((48, 118, 66), style="silk_cloth", subsurface=0.006)
    mat_gold = _mat((200, 174, 104), style="brushed_metal", subsurface=0.0)
    mat_antler = _mat(RGB_ACCENT, style="smooth_skin", subsurface=0.008)
    mat_antler_tip = _mat((232, 214, 158), style="smooth_skin", subsurface=0.009)
    mat_seed = _mat(RGB_PRIMARY, style="smooth_skin", subsurface=0.010)
    mat_seed_bright = _mat((116, 224, 136), style="smooth_skin", subsurface=0.010)

    # Articulated weapon skeleton:
    # root -> weapon_handle -> staff_guard -> weapon_head
    #                       -> tassel_ribbon_1 -> tassel_ribbon_2
    # Every child bone origin sits cleanly inside its parent-child socket weld.
    asm.add_bone("root", parent=None, origin=(8.0, 5.0, 8.0))
    asm.add_bone("weapon_handle", parent="root", origin=(8.0, 5.0, 8.0))
    asm.add_bone("staff_guard", parent="weapon_handle", origin=(8.0, 13.0, 8.0))
    asm.add_bone("weapon_head", parent="staff_guard", origin=(8.0, 15.6, 8.0))
    asm.add_bone("tassel_ribbon_1", parent="weapon_handle", origin=(8.0, -7.8, 8.0))
    asm.add_bone("tassel_ribbon_2", parent="tassel_ribbon_1", origin=(8.0, -10.3, 8.0))

    # Subtle concave contact AO creases at collar, chalice, and pommel transitions
    asm.add_ao_crease(center=(8.0, 13.0, 8.0), radius=(2.6, 1.3, 2.2), strength=0.030)
    asm.add_ao_crease(center=(8.0, 17.8, 8.0), radius=(2.2, 1.1, 2.0), strength=0.026)
    asm.add_ao_crease(center=(8.0, -5.2, 8.0), radius=(1.8, 1.1, 1.8), strength=0.024)

    # Helper enforcing uniform td_override=4.0 across all elements for near-zero td_cv
    def add_solid(
        bone: str,
        name: str,
        fxyz: Tuple[float, float, float],
        txyz: Tuple[float, float, float],
        material: Dict[str, Any],
        origin: Optional[Tuple[float, float, float]] = None,
        rotation: Optional[Tuple[float, float, float]] = None,
        emissive: bool = False,
        custom_face_painters: Optional[Mapping[str, Any]] = None,
        surface_group: str = "default",
    ) -> None:
        asm.add_cube(
            bone,
            name,
            fxyz,
            txyz,
            material=material,
            origin=origin,
            rotation=rotation,
            td_override=UNIFORM_TD,
            emissive=emissive,
            custom_face_painters=custom_face_painters,
            surface_group=surface_group,
        )

    def add_plane(
        bone: str,
        name: str,
        fxyz: Tuple[float, float, float],
        txyz: Tuple[float, float, float],
        plane_axis: str,
        painter: Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]],
        material: Dict[str, Any],
        origin: Optional[Tuple[float, float, float]] = None,
        rotation: Optional[Tuple[float, float, float]] = None,
        surface_group: str = "vines",
    ) -> None:
        asm.add_cube(
            bone,
            name,
            fxyz,
            txyz,
            material=material,
            origin=origin,
            rotation=rotation,
            td_override=UNIFORM_TD,
            is_alpha_plane=True,
            plane_axis=plane_axis,
            custom_face_painters={"*": painter},
            surface_group=surface_group,
        )

    # 1. Pommel Root-Knot & Multi-Tier Living Heartwood Shaft (weapon_handle)
    # Adjacent tiers weld by exact 0.16v (>= 0.05v CSG weld, <= 0.24v zero jam) with
    # alternating cross-section widths (>= 0.20v delta) for zero coplanar z-fights.
    shaft_tiers: Tuple[Tuple[str, float, float, float, Dict[str, Any]], ...] = (
        ("pommel_root_tip", -7.88, -6.22, 0.72, mat_root),
        ("pommel_gold_band", -6.38, -5.22, 1.12, mat_gold),
        ("pommel_heartwood_knot", -5.38, -3.52, 0.92, mat_grain),
        ("shaft_lower_bark", -3.68, 0.48, 0.72, mat_bark),
        ("shaft_ferrule_low", 0.32, 1.28, 1.08, mat_gold),
        ("shaft_grip_moss", 1.12, 5.48, 0.84, mat_moss),
        ("shaft_ferrule_mid", 5.32, 6.28, 1.12, mat_gold),
        ("shaft_upper_bark", 6.12, 10.48, 0.74, mat_bark),
        ("shaft_neck_grain", 10.32, 13.08, 0.96, mat_grain),
    )
    for cname, y0, y1, hr, cmat in shaft_tiers:
        add_solid(
            "weapon_handle",
            cname,
            (8.0 - hr, y0, 8.0 - hr),
            (8.0 + hr, y1, 8.0 + hr),
            material=cmat,
            surface_group="shaft",
        )

    # 0.0v climbing glowing vine tendrils welded to outer edges of gold ferrules (zero plane crossing)
    add_plane(
        "weapon_handle",
        "shaft_vine_leaf_front",
        (7.15, -3.2, 6.98),
        (8.85, 11.8, 6.98),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=False),
        material=mat_seed,
    )
    add_plane(
        "weapon_handle",
        "shaft_vine_leaf_back",
        (7.15, -3.2, 9.02),
        (8.85, 11.8, 9.02),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=True),
        material=mat_seed,
    )
    add_plane(
        "weapon_handle",
        "shaft_vine_leaf_east",
        (9.02, -3.0, 7.15),
        (9.02, 11.6, 8.85),
        plane_axis="x",
        painter=_paint_hanging_vine_tendril(mirror=False),
        material=mat_seed,
    )
    add_plane(
        "weapon_handle",
        "shaft_vine_leaf_west",
        (6.98, -3.0, 7.15),
        (6.98, 11.6, 8.85),
        plane_axis="x",
        painter=_paint_hanging_vine_tendril(mirror=True),
        material=mat_seed,
    )

    # 2. Articulated 2-Link Druid Vine & Gold Rune Tassel Chain (tassel_ribbon_1 -> tassel_ribbon_2)
    add_solid(
        "tassel_ribbon_1",
        "tassel_gold_clasp",
        (7.44, -8.88, 7.44),
        (8.56, -7.72, 8.56),
        material=mat_gold,
        surface_group="tassel",
    )
    add_solid(
        "tassel_ribbon_1",
        "tassel_cord_stem",
        (7.72, -10.38, 7.72),
        (8.28, -8.72, 8.28),
        material=mat_moss,
        surface_group="tassel",
    )
    add_plane(
        "tassel_ribbon_1",
        "tassel_vine_ribbon_1",
        (6.9, -10.5, 7.62),
        (9.1, -8.0, 7.62),
        plane_axis="z",
        painter=_paint_vine_tassel_ribbon(emissive_tip=False),
        material=mat_antler,
        surface_group="tassel",
    )
    add_plane(
        "tassel_ribbon_1",
        "tassel_vine_back_1",
        (6.9, -10.5, 8.38),
        (9.1, -8.0, 8.38),
        plane_axis="z",
        painter=_paint_vine_tassel_ribbon(emissive_tip=False),
        material=mat_antler,
        surface_group="tassel",
    )
    add_solid(
        "tassel_ribbon_2",
        "tassel_acorn_charm",
        (7.48, -11.38, 7.48),
        (8.52, -10.22, 8.52),
        material=mat_seed,
        emissive=True,
        surface_group="tassel",
    )
    add_plane(
        "tassel_ribbon_2",
        "tassel_vine_ribbon_2",
        (6.95, -13.1, 7.56),
        (9.05, -10.45, 7.56),
        plane_axis="z",
        painter=_paint_vine_tassel_ribbon(emissive_tip=True),
        material=mat_seed,
        surface_group="tassel",
    )
    add_plane(
        "tassel_ribbon_2",
        "tassel_vine_back_2",
        (6.95, -13.1, 8.44),
        (9.05, -10.45, 8.44),
        plane_axis="z",
        painter=_paint_vine_tassel_ribbon(emissive_tip=True),
        material=mat_seed,
        surface_group="tassel",
    )

    # 3. Sculpted Living-Bough Crozier Guard (staff_guard, origin=(8.0, 13.0, 8.0))
    add_solid(
        "staff_guard",
        "guard_collar_bark",
        (5.9, 12.92, 6.75),
        (10.1, 14.48, 9.25),
        material=mat_bark,
        surface_group="guard",
    )
    add_solid(
        "staff_guard",
        "guard_rune_band",
        (5.3, 14.32, 6.45),
        (10.7, 15.68, 9.55),
        material=mat_gold,
        surface_group="guard",
    )
    # Front and rear sculpted bough spurs adding natural 3D depth to guard collar
    add_solid(
        "staff_guard",
        "guard_spur_front",
        (7.2, 14.52, 4.35),
        (8.8, 15.48, 6.60),
        material=mat_grain,
        surface_group="guard",
    )
    add_solid(
        "staff_guard",
        "guard_spur_back",
        (7.2, 14.52, 9.40),
        (8.8, 15.48, 11.65),
        material=mat_grain,
        surface_group="guard",
    )
    # Twin swept heartwood side boughs welded ~0.16v into guard_rune_band (zero jam)
    add_solid(
        "staff_guard",
        "guard_bough_l",
        (10.72, 14.58, 7.42),
        (14.02, 15.52, 8.58),
        origin=(10.72, 15.05, 8.0),
        rotation=(0.0, 0.0, -22.5),
        material=mat_grain,
        surface_group="guard",
    )
    add_solid(
        "staff_guard",
        "guard_bough_r",
        (1.98, 14.58, 7.42),
        (5.28, 15.52, 8.58),
        origin=(5.28, 15.05, 8.0),
        rotation=(0.0, 0.0, 22.5),
        material=mat_grain,
        surface_group="guard",
    )
    # 0.0v glowing vine-leaf fronds mounted cleanly to outer guard boughs (zero head/side clipping)
    add_plane(
        "staff_guard",
        "guard_leaf_frond_l",
        (11.3, 9.8, 7.50),
        (16.2, 14.9, 7.50),
        plane_axis="z",
        painter=_paint_vine_leaf_spray(flip_u=False, flip_v=True),
        material=mat_seed,
    )
    add_plane(
        "staff_guard",
        "guard_leaf_frond_r",
        (-0.2, 9.8, 8.50),
        (4.7, 14.9, 8.50),
        plane_axis="z",
        painter=_paint_vine_leaf_spray(flip_u=True, flip_v=True),
        material=mat_seed,
    )
    add_plane(
        "staff_guard",
        "guard_leaf_front_drape",
        (6.4, 10.6, 4.45),
        (9.6, 15.2, 4.45),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=False),
        material=mat_seed,
    )
    add_plane(
        "staff_guard",
        "guard_leaf_back_drape",
        (6.4, 10.6, 11.55),
        (9.6, 15.2, 11.55),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=True),
        material=mat_seed,
    )

    # 4. Living Heartwood Crozier Cradle & Glowing Emerald Seed Core (weapon_head)
    # Parented to staff_guard with origin (8.0, 15.6, 8.0) embedded in socket weld!
    add_solid(
        "weapon_head",
        "cradle_pedestal",
        (6.75, 15.52, 6.95),
        (9.25, 17.78, 9.05),
        material=mat_bark,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "seed_chalice_gold",
        (6.15, 17.62, 6.65),
        (9.85, 18.48, 9.35),
        material=mat_gold,
        surface_group="head",
    )
    # Central Emerald Seed Core: 4.0v x 4.05v x 1.08v => 20x20 px north UV at td=5.0, vol=17.5v^3 (< 8% share)
    add_solid(
        "weapon_head",
        "emerald_seed_core",
        (6.0, 18.32, 7.46),
        (10.0, 22.37, 8.54),
        material=mat_seed,
        emissive=True,
        custom_face_painters={
            "north": _paint_emerald_seed_face,
            "south": _paint_emerald_seed_face,
        },
        surface_group="seed",
    )
    add_solid(
        "weapon_head",
        "emerald_seed_bud",
        (6.75, 22.22, 7.56),
        (9.25, 23.78, 8.44),
        material=mat_seed_bright,
        emissive=True,
        surface_group="seed",
    )
    add_solid(
        "weapon_head",
        "emerald_seed_spire",
        (7.42, 23.62, 7.68),
        (8.58, 25.06, 8.32),
        material=mat_seed_bright,
        emissive=True,
        surface_group="seed",
    )

    # Twin living heartwood crozier arches framing the glowing emerald seed with clean open halo window
    add_solid(
        "weapon_head",
        "crozier_pillar_l",
        (10.12, 15.54, 7.20),
        (11.52, 20.08, 8.80),
        material=mat_bark,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_pillar_r",
        (4.48, 15.54, 7.20),
        (5.88, 20.08, 8.80),
        material=mat_bark,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_bend_l",
        (10.22, 19.92, 7.36),
        (11.48, 23.48, 8.64),
        material=mat_grain,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_bend_r",
        (4.52, 19.92, 7.36),
        (5.78, 23.48, 8.64),
        material=mat_grain,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_arch_l",
        (9.42, 23.32, 7.12),
        (11.28, 25.08, 8.88),
        material=mat_bark,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_arch_r",
        (4.72, 23.32, 7.12),
        (6.58, 25.08, 8.88),
        material=mat_bark,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_crown_bridge",
        (6.42, 24.92, 6.94),
        (9.58, 26.18, 9.06),
        material=mat_gold,
        surface_group="head",
    )
    add_solid(
        "weapon_head",
        "crozier_crest_finial",
        (7.15, 26.02, 7.34),
        (8.85, 27.62, 8.66),
        material=mat_antler,
        surface_group="antlers",
    )

    # 5. Majestic 3D Sweeping Stag-Antler Crown (weapon_head, warm ivory-gold accent)
    # Every child tine welds ~0.14v into its parent branch (strictly >= 0.05v welded, <= 0.24v zero jam).
    # Primary outward-sweeping antler branches (rotated +-22.5 around Z):
    add_solid(
        "weapon_head",
        "antler_branch_l",
        (11.30, 23.80, 7.46),
        (15.70, 24.78, 8.54),
        origin=(11.30, 24.29, 8.0),
        rotation=(0.0, 0.0, 22.5),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_branch_r",
        (0.30, 23.80, 7.46),
        (4.70, 24.78, 8.54),
        origin=(4.70, 24.29, 8.0),
        rotation=(0.0, 0.0, -22.5),
        material=mat_antler,
        surface_group="antlers",
    )

    # Outer ascending antler crown tips anchored at branch tips (~15.36, 25.97) / (~0.64, 25.97)
    add_solid(
        "weapon_head",
        "antler_outer_l",
        (15.36, 25.60, 7.58),
        (19.56, 26.38, 8.42),
        origin=(15.36, 25.99, 8.0),
        rotation=(0.0, 0.0, 45.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_outer_r",
        (-3.56, 25.60, 7.58),
        (0.64, 26.38, 8.42),
        origin=(0.64, 25.99, 8.0),
        rotation=(0.0, 0.0, -45.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )

    # Mid royal tines anchored atop antler_branch_l/r (axis-aligned for <= 38% rotation budget)
    add_solid(
        "weapon_head",
        "antler_tine_mid_l",
        (13.20, 25.78, 7.60),
        (14.00, 29.05, 8.40),
        material=mat_antler_tip,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_tine_mid_r",
        (2.00, 25.78, 7.60),
        (2.80, 29.05, 8.40),
        material=mat_antler_tip,
        surface_group="antlers",
    )

    # Inner royal tines anchored atop crozier_arch shoulders (Y=25.08)
    add_solid(
        "weapon_head",
        "antler_tine_inner_l",
        (9.95, 25.10, 7.56),
        (10.78, 28.75, 8.44),
        origin=(10.36, 25.10, 8.0),
        rotation=(0.0, 0.0, -22.5),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_tine_inner_r",
        (5.22, 25.10, 7.56),
        (6.05, 28.75, 8.44),
        origin=(5.64, 25.10, 8.0),
        rotation=(0.0, 0.0, 22.5),
        material=mat_antler,
        surface_group="antlers",
    )

    # Sweeping 3D forward brow antlers (-Z) and rear royal forks (+Z) from crozier_arch
    add_solid(
        "weapon_head",
        "antler_brow_l",
        (10.05, 23.78, 4.02),
        (10.82, 24.54, 7.12),
        origin=(10.44, 24.16, 7.12),
        rotation=(-22.5, 0.0, 0.0),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_brow_r",
        (5.18, 23.78, 4.02),
        (5.95, 24.54, 7.12),
        origin=(5.56, 24.16, 7.12),
        rotation=(-22.5, 0.0, 0.0),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_brow_tip_l",
        (10.12, 22.66, 1.38),
        (10.76, 23.34, 4.16),
        origin=(10.44, 23.00, 4.16),
        rotation=(22.5, 0.0, 0.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_brow_tip_r",
        (5.24, 22.66, 1.38),
        (5.88, 23.34, 4.16),
        origin=(5.56, 23.00, 4.16),
        rotation=(22.5, 0.0, 0.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_rear_l",
        (10.05, 23.78, 8.88),
        (10.82, 24.54, 11.98),
        origin=(10.44, 24.16, 8.88),
        rotation=(22.5, 0.0, 0.0),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_rear_r",
        (5.18, 23.78, 8.88),
        (5.95, 24.54, 11.98),
        origin=(5.56, 24.16, 8.88),
        rotation=(22.5, 0.0, 0.0),
        material=mat_antler,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_rear_tip_l",
        (10.12, 22.66, 11.84),
        (10.76, 23.34, 14.62),
        origin=(10.44, 23.00, 11.84),
        rotation=(-22.5, 0.0, 0.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )
    add_solid(
        "weapon_head",
        "antler_rear_tip_r",
        (5.24, 22.66, 11.84),
        (5.88, 23.34, 14.62),
        origin=(5.56, 23.00, 11.84),
        rotation=(-22.5, 0.0, 0.0),
        material=mat_antler_tip,
        surface_group="antlers",
    )

    # 6. 0.0v Druid Rune Halo & Glowing Crown Vine Leaves (weapon_head)
    add_plane(
        "weapon_head",
        "seed_aura_rune_halo",
        (3.4, 15.8, 8.98),
        (12.6, 25.0, 8.98),
        plane_axis="z",
        painter=_paint_druid_rune_halo,
        material=mat_seed,
    )
    add_plane(
        "weapon_head",
        "crown_vine_leaf_l",
        (11.35, 22.8, 7.64),
        (18.25, 28.6, 7.64),
        plane_axis="z",
        painter=_paint_vine_leaf_spray(flip_u=False, flip_v=False),
        material=mat_seed,
    )
    add_plane(
        "weapon_head",
        "crown_vine_leaf_r",
        (-2.25, 22.8, 8.36),
        (4.65, 28.6, 8.36),
        plane_axis="z",
        painter=_paint_vine_leaf_spray(flip_u=True, flip_v=False),
        material=mat_seed,
    )
    add_plane(
        "weapon_head",
        "crown_vine_drape_l",
        (10.95, 17.0, 8.74),
        (14.55, 24.4, 8.74),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=False),
        material=mat_seed,
    )
    add_plane(
        "weapon_head",
        "crown_vine_drape_r",
        (1.45, 17.0, 7.26),
        (5.05, 24.4, 7.26),
        plane_axis="z",
        painter=_paint_hanging_vine_tendril(mirror=True),
        material=mat_seed,
    )

    # -----------------------------------------------------------------------
    # 7. Articulated Animations (100% 0.05s tick-snapped catmullrom, 0 Molang)
    # -----------------------------------------------------------------------

    idle_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": _wave_track(2.0, 0.10, (0.0, 0.45, 0.0), (0.0, 0.25, 0.0), phase_lag_sec=0.0),
            "rotation": _wave_track(2.0, 0.10, (0.0, 3.0, 0.0), (0.0, 0.0, 0.0), phase_lag_sec=0.0),
        },
        "weapon_handle": {
            "position": _wave_track(2.0, 0.10, (0.0, 0.30, 0.0), (0.0, 0.10, 0.0), phase_lag_sec=0.05),
            "rotation": _wave_track(2.0, 0.10, (2.2, 5.5, 3.0), (0.0, 0.0, 0.0), phase_lag_sec=0.0),
        },
        "staff_guard": {
            "rotation": _wave_track(2.0, 0.10, (1.0, 1.8, 2.0), (0.0, 0.0, 0.0), phase_lag_sec=0.05),
        },
        "weapon_head": {
            "rotation": _wave_track(2.0, 0.10, (2.2, 3.4, 3.2), (0.0, 0.0, 0.0), phase_lag_sec=0.10),
            "scale": _wave_track(2.0, 0.10, (0.022, 0.022, 0.022), (1.01, 1.01, 1.01), phase_lag_sec=0.10),
        },
        "tassel_ribbon_1": {
            "rotation": _wave_track(2.0, 0.10, (4.5, 0.0, 11.5), (0.0, 0.0, 0.0), phase_lag_sec=0.05),
        },
        "tassel_ribbon_2": {
            "rotation": _wave_track(2.0, 0.10, (6.5, 0.0, 16.5), (0.0, 0.0, 0.0), phase_lag_sec=0.15),
        },
    }
    asm.add_animation("idle", length=2.0, loop="loop", bone_tracks=idle_tracks)

    # 4-phase living-totem cleave/slam:
    #   Phase 1 (0.00 -> 0.55): coiled anticipation wind-up
    #   Phase 2 (0.55 -> 0.70): rapid snap-strike burst (> 8x windup angular velocity)
    #   Phase 3 (0.70 -> 0.95): hitstop impact plateau (0.25s dwell within <= 2.5 deg)
    #   Phase 4 (0.95 -> 1.60): damped overshoot and clean settle
    attack_tracks: Dict[str, Dict[str, List[Tuple[float, Tuple[float, float, float]]]]] = {
        "root": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (0.35, 0.65, 0.35)),
                (0.55, (0.75, 1.45, 0.85)),
                (0.70, (-1.25, -0.75, -1.45)),
                (0.80, (-1.35, -0.85, -1.55)),
                (0.95, (-1.20, -0.70, -1.40)),
                (1.25, (0.25, 0.35, 0.20)),
                (1.45, (-0.10, -0.10, -0.10)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (1.5, -4.0, -2.0)),
                (0.55, (3.0, -9.5, -4.5)),
                (0.70, (-6.0, 11.5, 8.0)),
                (0.80, (-6.5, 12.2, 8.6)),
                (0.95, (-5.8, 11.2, 7.8)),
                (1.25, (1.5, -2.5, -2.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "weapon_handle": {
            "position": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.55, (0.15, 0.25, 0.15)),
                (0.70, (-0.30, -0.20, -0.30)),
                (0.95, (-0.25, -0.15, -0.25)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.25, (2.8, -3.0, -5.0)),
                (0.55, (6.5, -6.5, -12.0)),
                (0.70, (-18.0, 14.0, 28.0)),
                (0.80, (-19.0, 14.8, 29.2)),
                (0.95, (-17.6, 13.8, 27.6)),
                (1.25, (3.2, -2.5, -4.5)),
                (1.45, (-1.0, 1.0, 1.4)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "staff_guard": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.60, (1.8, -2.5, -3.5)),
                (0.75, (-4.2, 5.2, 7.0)),
                (1.00, (-3.8, 4.8, 6.4)),
                (1.30, (1.2, -1.2, -1.8)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "weapon_head": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.65, (4.2, -5.0, -7.0)),
                (0.80, (-8.5, 8.5, 12.0)),
                (1.05, (-7.8, 8.0, 11.2)),
                (1.35, (2.2, -2.2, -3.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
            "scale": [
                (0.00, (1.0, 1.0, 1.0)),
                (0.55, (0.98, 0.98, 0.98)),
                (0.75, (1.08, 1.08, 1.08)),
                (0.95, (1.06, 1.06, 1.06)),
                (1.30, (1.01, 1.01, 1.01)),
                (1.60, (1.0, 1.0, 1.0)),
            ],
        },
        "tassel_ribbon_1": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.30, (-3.5, 0.0, -9.5)),
                (0.60, (7.5, 0.0, 21.0)),
                (0.75, (-11.5, 0.0, -32.0)),
                (1.00, (-9.5, 0.0, -26.0)),
                (1.30, (4.5, 0.0, 11.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
        "tassel_ribbon_2": {
            "rotation": [
                (0.00, (0.0, 0.0, 0.0)),
                (0.10, (0.0, 0.0, 0.0)),
                (0.40, (-4.5, 0.0, -12.5)),
                (0.70, (10.0, 0.0, 28.0)),
                (0.85, (-15.0, 0.0, -42.0)),
                (1.10, (-12.5, 0.0, -34.0)),
                (1.40, (6.0, 0.0, 15.0)),
                (1.60, (0.0, 0.0, 0.0)),
            ],
        },
    }
    asm.add_animation("attack", length=1.6, loop="once", bone_tracks=attack_tracks)

    return asm.build(out_path=out_path)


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
        "floor_clip_penalty": round(float(v72a.get("floor_clip_penalty") or 0.0), 2),
        "tick_snapped_pct": round(float(v72a.get("tick_snapped_pct") or 0.0), 2),
        "catmullrom_pct": round(float(v72a.get("catmullrom_pct") or 0.0), 2),
        "molang_count": int(v72a.get("molang_count") or 0),
        "zero_thickness_plane_pct": round(float(v72a.get("zero_thickness_plane_pct") or 0.0), 2),
        "rotated_solid_cube_pct": round(float(v80a.get("rotated_solid_cube_pct") or 0.0), 2),
        "td_cv": round(float(v72a.get("td_cv") or 0.0), 4),
        "uv_aniso_p90": round(float(v72a.get("effective_uv_aniso_p90") or 0.0), 3),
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
        and float(m["judge_score"]) >= 94.0
        and str(m["grade"]) == "S"
        and float(m["human_calibrated_v80_score"]) >= 93.5
        and float(m["r8_craft_score"]) >= 92.0
        and int(m["molang_count"]) == 0
        and float(m["tick_snapped_pct"]) == 100.0
        and float(m["catmullrom_pct"]) == 100.0
        and float(m["zero_thickness_plane_pct"]) >= 14.0
    )


def stage_exotic_druid_heartwood_totem_3d(render_media: bool = True) -> Dict[str, Any]:
    """Build, stage, copy drop-in bundle, judge, and render 480x480 showcase media."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    bb_path = STAGING_DIR / f"{SLUG}.bbmodel"
    bbmodel = build_exotic_druid_heartwood_totem_3d(out_path=bb_path)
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
        act_gif = STAGING_DIR / f"{SLUG}_action.gif"
        contact_png = STAGING_DIR / f"{SLUG}_contact.png"

        obr.render_turntable_gif(
            bb_path,
            tt_gif,
            clip="idle",
            frames=36,
            fps=18,
            size=480,
            pitch_deg=12.0,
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
            pitch_deg=10.0,
            yaw_pan_deg=16.0,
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
        description="Build, audit, and render exotic_druid_heartwood_totem_3d."
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip 480x480 GIF/contact rendering for rapid geometry/score checks.",
    )
    args = parser.parse_args()

    res = stage_exotic_druid_heartwood_totem_3d(render_media=not args.no_render)
    m = res["metrics"]
    print(
        f"{res['slug']} | pass={res['passed_hard_gates']} | arch={m['archetype']} | "
        f"judge={m['judge_score']} ({m['grade']}) | v80={m['human_calibrated_v80_score']} | "
        f"clean={m['clean_skin_score']} | r8={m['r8_craft_score']} | "
        f"jam={m['exterior_cube_jam_pairs']} | zf={m['coplanar_zfight_pairs']} | "
        f"wipe={m['opaque_vfx_plane_wipe_count']} | rot={m['rotated_solid_cube_pct']}% | "
        f"0v={m['zero_thickness_plane_pct']}% | td_cv={m['td_cv']} | aniso={m['uv_aniso_p90']} | "
        f"rx={m['prescriptions']}"
    )
    return 0 if res["passed_hard_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

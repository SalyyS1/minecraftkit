#!/usr/bin/env python3
"""Clean-Skin 3D weapon builder for Exotic: The Returned - Returned Seer Rift Focus.

Builds, audits, and renders exotic_mystic_rift_focus_3d using CleanSkinAssembler:
an ornate amethyst rift-eye astrolabe focus with twin orbital gilded rings,
0.0v alpha-cutout rift halo and crystal vanes, and twin 2-link seer tassel chains.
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


SLUG = "exotic_mystic_rift_focus_3d"
STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/weapons/exotic_mystic_rift_focus_3d"
)
DROPIN_MODELS_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/models"
)

# Palette RGB
PRIMARY_AMETHYST: Tuple[int, int, int] = (185, 110, 255)
PRIMARY_DEEP: Tuple[int, int, int] = (138, 82, 204)
PRIMARY_SOFT: Tuple[int, int, int] = (164, 102, 232)
ACCENT_CYAN: Tuple[int, int, int] = (120, 230, 255)
ACCENT_CYAN_MID: Tuple[int, int, int] = (92, 186, 224)
DARK_OBSIDIAN: Tuple[int, int, int] = (32, 26, 52)
DARK_SLATE: Tuple[int, int, int] = (58, 48, 88)
GILDED_GOLD: Tuple[int, int, int] = (212, 174, 98)
GILDED_DEEP: Tuple[int, int, int] = (166, 132, 72)
SILK_INDIGO: Tuple[int, int, int] = (94, 68, 146)
SILK_MID: Tuple[int, int, int] = (118, 84, 174)


def _snap(t: float) -> float:
    """Snap a keyframe timestamp strictly to the 0.05s (20 TPS) Bedrock grid."""
    return round(round(float(t) / 0.05) * 0.05, 2)


def _mat(
    rgb: Tuple[int, int, int],
    style: str = "brushed_metal",
    subsurface: float = 0.002,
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


def _blend_rgb(
    c0: Tuple[int, int, int],
    c1: Tuple[int, int, int],
    t: np.ndarray,
) -> np.ndarray:
    tt = np.clip(t, 0.0, 1.0)[..., None]
    a = np.array(c0, dtype=np.float64)[None, None, :]
    b = np.array(c1, dtype=np.float64)[None, None, :]
    return np.clip(np.round(a * (1.0 - tt) + b * tt), 0, 255).astype(np.uint8)


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _apply_subtle_grain(rgb: np.ndarray, mask: np.ndarray, amp: float = 16.5) -> None:
    """Add border-neutral directional weave grain while keeping Oklab skin invariants clean."""
    ph, pw = rgb.shape[:2]
    px = np.arange(pw, dtype=np.float64)[None, :]
    py = np.arange(ph, dtype=np.float64)[:, None]
    wave = amp * (0.72 * np.sin(px * 1.48 + py * 0.34) + 0.28 * np.cos(py * 1.32 - px * 0.26))
    wave = wave - float(np.mean(wave))
    if ph >= 4 and pw >= 4:
        b_mask = np.zeros((ph, pw), dtype=bool)
        b_mask[0, :] = True
        b_mask[-1, :] = True
        b_mask[:, 0] = True
        b_mask[:, -1] = True
        b_bias = float(np.mean(wave[b_mask]) - np.mean(wave[~b_mask]))
        wave[b_mask] -= b_bias
        wave = wave - float(np.mean(wave))
    out_f = rgb.astype(np.float64) + wave[:, :, None]
    rgb[mask] = np.clip(np.round(out_f[mask]), 0, 255).astype(np.uint8)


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
    gain: float = 1.18,
) -> List[Tuple[float, Tuple[float, float, float]]]:
    """Delay a non-looping action track by lag_sec with tick-snapped timestamps."""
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
    return [(tk, seen_t[tk]) for tk in sorted(seen_t.keys())]


# ---------------------------------------------------------------------------
# Custom Smooth-Graded Alpha-Cutout and Rift-Eye Surface Painters
# ---------------------------------------------------------------------------


def _paint_rift_eye_face() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint the central amethyst rift-eye crystal face with smooth Oklab-safe shading."""

    def _fn(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = base_rgba.copy()
        em = _blank_rgba(pw, ph)

        dx = (u - 0.5) * 2.0
        dy = (v - 0.5) * 2.0
        r = np.hypot(dx, dy)

        iris_blend = 1.0 - _smoothstep(0.18, 0.85, r)
        base_col = _blend_rgb(PRIMARY_DEEP, PRIMARY_AMETHYST, iris_blend)

        cyan_ring = _smoothstep(0.18, 0.42, r) * (1.0 - _smoothstep(0.45, 0.72, r))
        col_f = base_col.astype(np.float64) * (1.0 - 0.65 * cyan_ring[..., None]) + (
            np.array(ACCENT_CYAN_MID, dtype=np.float64)[None, None, :] * (0.65 * cyan_ring[..., None])
        )

        slit_profile = (1.0 - _smoothstep(0.06, 0.24, np.abs(dx))) * (
            1.0 - _smoothstep(0.38, 0.66, np.abs(dy))
        )
        slit_col = np.array((76, 56, 118), dtype=np.float64)[None, None, :]
        col_f = col_f * (1.0 - 0.75 * slit_profile[..., None]) + slit_col * (0.75 * slit_profile[..., None])

        out[:, :, :3] = np.clip(np.round(col_f), 0, 255).astype(np.uint8)
        out[:, :, 3] = 255
        _apply_subtle_grain(out[:, :, :3], np.ones((ph, pw), dtype=bool), amp=9.0)

        em_mask = (r >= 0.20) & (r <= 0.68) & (slit_profile < 0.45)
        _set_color(em, em_mask, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_rift_halo_ring() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint the 0.0v concentric amethyst-cyan astrolabe rift halo with smooth shading."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        dx = (u - 0.5) * 2.0
        dy = (v - 0.5) * 2.0
        r = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)

        outer_ring = (r >= 0.76) & (r <= 0.87)
        inner_ring = (r >= 0.57) & (r <= 0.64)
        ticks = (r >= 0.64) & (r <= 0.76) & (np.cos(16.0 * ang) >= 0.82)

        cusp_cos = np.cos(8.0 * ang)
        cusp_r = 0.85 + 0.13 * np.power(np.maximum(0.0, cusp_cos), 5.0)
        cusps = (r >= 0.84) & (r <= cusp_r) & (cusp_cos > 0.68)

        hub = (r <= 0.16) | ((r <= 0.57) & (np.abs(np.sin(2.0 * ang)) <= 0.06))
        keep = outer_ring | inner_ring | ticks | cusps | hub

        cyan_t = np.clip(0.5 + 0.5 * np.cos(4.0 * ang), 0.0, 1.0) * _smoothstep(0.65, 0.92, r)
        rgb = _blend_rgb(PRIMARY_AMETHYST, ACCENT_CYAN_MID, cyan_t)
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.5)

        rune_em = (
            (outer_ring & (np.cos(8.0 * ang) >= 0.88))
            | (cusps & (np.cos(4.0 * ang) >= 0.85))
        )
        _set_color(em, rune_em, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_meridian_arc(front: bool = True) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a curved 0.0v sagittal astrolabe meridian arc projecting front/back in Z."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ux = u if front else (1.0 - u)
        dy = (v - 0.5) * 2.0
        r = np.hypot(ux, dy)

        arc = (r >= 0.72) & (r <= 0.92) & (ux >= 0.05)
        bar = (np.abs(dy) <= 0.10) & (ux <= 0.88)
        notches = (r >= 0.62) & (r < 0.72) & (np.cos(10.0 * np.arctan2(dy, ux + 1e-6)) >= 0.78)
        keep = arc | bar | notches

        rgb = _blend_rgb(GILDED_GOLD, PRIMARY_AMETHYST, _smoothstep(0.25, 0.90, r))
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.5)

        tip_em = keep & (ux >= 0.72) & (np.abs(dy) <= 0.35)
        _set_color(em, tip_em, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_rift_blade_fin(side: str = "left") -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a curved crystalline amethyst-cyan crescent blade fin with filigree void."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ux = (1.0 - u) if side == "left" else u
        inner_x = 0.04 + 0.34 * np.power(1.0 - v, 1.45)
        outer_x = 0.92 - 0.38 * np.square(v - 0.44) - 0.24 * np.power(1.0 - v, 2.1)
        in_crescent = (ux >= inner_x) & (ux <= outer_x) & (v >= 0.04) & (v <= 0.95)

        cut_dx = (ux - (0.5 * (inner_x + outer_x) + 0.02)) / 0.14
        cut_dy = (v - 0.56) / 0.21
        filigree_void = (np.hypot(cut_dx, cut_dy) <= 1.0) & (v >= 0.35) & (v <= 0.77)
        keep = in_crescent & (~filigree_void)

        grad = np.clip((ux - inner_x) / np.maximum(0.08, outer_x - inner_x), 0.0, 1.0)
        blade_rgb = _blend_rgb(PRIMARY_SOFT, ACCENT_CYAN_MID, _smoothstep(0.35, 0.95, grad))
        out[keep, :3] = blade_rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.5)

        cyan_edge = keep & (grad >= 0.82)
        _set_color(em, cyan_edge, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_crown_crest_flame() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a triple-spired amethyst-cyan crown flame crest above the astrolabe zenith."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ax = np.abs(u - 0.5) * 2.0
        center_spire = ax <= (0.28 * np.power(np.clip(v, 0.0, 1.0), 0.75))
        side_horn = (
            (v >= 0.24)
            & (ax >= 0.30 + 0.14 * (1.0 - v))
            & (ax <= 0.86 - 0.26 * np.square(1.0 - v))
        )
        base_arch = (v >= 0.76) & (ax <= 0.72)
        keep = center_spire | side_horn | base_arch

        grad = np.clip(1.0 - v, 0.0, 1.0)
        rgb = _blend_rgb(PRIMARY_SOFT, ACCENT_CYAN_MID, _smoothstep(0.35, 0.95, grad))
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.5)

        tip_em = keep & (v <= 0.26)
        _set_color(em, tip_em, ACCENT_CYAN, 230)

        return out, em

    return _fn


def _paint_compass_pointer() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint an ornate astrolabe compass spur fin projecting outside the orbital ring."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ay = np.abs(v - 0.5) * 2.0
        env = np.where(u <= 0.30, 0.45 + 0.45 * (u / 0.30), 0.90 * (1.0 - (u - 0.30) / 0.70))
        eyelet = (np.abs((u - 0.36) / 0.14) + np.abs(ay / 0.34)) <= 1.0
        keep = (ay <= np.maximum(0.0, env)) & (~eyelet) & (u <= 0.96)

        rgb = _blend_rgb(GILDED_GOLD, ACCENT_CYAN_MID, _smoothstep(0.55, 0.95, u))
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.0)

        tip_em = keep & (u >= 0.72)
        _set_color(em, tip_em, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_pommel_vane() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint a smooth-graded downward amethyst crystal spearpoint beneath the pommel cap."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ax = np.abs(u - 0.5) * 2.0
        width_env = np.where(v <= 0.25, 0.55 + 0.35 * (v / 0.25), 0.90 * (1.0 - (v - 0.25) / 0.75))
        keep = (ax <= np.maximum(0.0, width_env)) & (v <= 0.96)

        grad = np.clip(0.65 * v + 0.35 * (1.0 - ax), 0.0, 1.0)
        rgb = _blend_rgb(PRIMARY_SOFT, ACCENT_CYAN_MID, _smoothstep(0.45, 0.95, grad))
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=13.0)

        tip_em = keep & (v >= 0.65)
        _set_color(em, tip_em, ACCENT_CYAN, 225)

        return out, em

    return _fn


def _paint_seer_ribbon(lower: bool = False) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint smooth-shaded indigo-amethyst seer rune sash (upper link or swallowtail lower)."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        ax = np.abs(u - 0.5) * 2.0
        if not lower:
            half_w = 0.78 - 0.12 * np.sin(v * math.pi)
            keep = ax <= half_w
        else:
            half_w = 0.78 * (1.0 - 0.22 * v)
            split_v = np.maximum(0.0, (v - 0.55) / 0.45)
            in_notch = ax < (0.48 * split_v)
            keep = (ax <= half_w) & (~in_notch) & (v <= 0.97)

        edge_t = _smoothstep(0.45, 0.82, ax / np.maximum(0.25, half_w))
        rgb = _blend_rgb(SILK_MID, GILDED_DEEP, edge_t)
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=12.5)

        diamond = (
            keep
            & (ax <= 0.28)
            & (
                (np.abs(ax / 0.26) + np.abs((v - 0.30) / 0.12) <= 1.0)
                | ((not lower) & (np.abs(ax / 0.26) + np.abs((v - 0.72) / 0.12) <= 1.0))
            )
        )
        _set_color(em, diamond, ACCENT_CYAN, 235)

        return out, em

    return _fn


def _paint_filigree_trim_shell() -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """Paint an ornate gilded band filigree shell with transparent center windows."""

    def _fn(pw: int, ph: int, _base: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        u, v = _uv_grid(pw, ph)
        out = _blank_rgba(pw, ph)
        em = _blank_rgba(pw, ph)

        top_band = v <= 0.24
        bot_band = v >= 0.76
        chevron = np.abs((u - 0.5) * 2.0) <= 0.24
        keep = top_band | bot_band | chevron

        rgb = _blend_rgb(GILDED_DEEP, GILDED_GOLD, np.clip(1.0 - np.abs(v - 0.5), 0.0, 1.0))
        out[keep, :3] = rgb[keep]
        out[keep, 3] = 255
        _apply_subtle_grain(out[:, :, :3], keep, amp=12.5)

        return out, em

    return _fn


def _paint_brushed_solid_weave(amp: float = 17.5) -> Callable[[int, int, np.ndarray], np.ndarray]:
    """Add tactile hand-brushed grain on solid faces while keeping smooth Oklab L invariants."""

    def _fn(pw: int, ph: int, base_rgba: np.ndarray) -> np.ndarray:
        out = base_rgba.copy()
        if pw >= 3 and ph >= 3:
            _apply_subtle_grain(out[:, :, :3], out[:, :, 3] >= 128, amp=amp)
        return out

    return _fn


# ---------------------------------------------------------------------------
# 3D Weapon Rig Builder
# ---------------------------------------------------------------------------


def _add_octagonal_ring(
    asm: oss.CleanSkinAssembler,
    bone: str,
    prefix: str,
    cy: float,
    r_inner: float,
    r_outer: float,
    side_len: float,
    depth_z: float,
    material: Dict[str, Any],
    accent_mat: Dict[str, Any],
    solid_painter: Mapping[str, Any],
    add_side_studs: bool = False,
) -> None:
    """Add a CSG micro-welded 8-segment beveled octagonal ring (pen ~0.12v < 0.25v jam limit)."""
    r_mid = 0.5 * (r_inner + r_outer)
    thick = r_outer - r_inner
    hz = 0.5 * depth_z
    hl = 0.5 * side_len
    ht = 0.5 * thick
    hz_diag = hz - 0.08

    asm.add_cube(
        bone=bone,
        name=f"{prefix}_top",
        from_xyz=(-hl, cy + r_inner, -hz),
        to_xyz=(hl, cy + r_outer, hz),
        material=material,
        custom_face_painters=solid_painter,
        surface_group=prefix,
    )
    asm.add_cube(
        bone=bone,
        name=f"{prefix}_bot",
        from_xyz=(-hl, cy - r_outer, -hz),
        to_xyz=(hl, cy - r_inner, hz),
        material=material,
        custom_face_painters=solid_painter,
        surface_group=prefix,
    )
    asm.add_cube(
        bone=bone,
        name=f"{prefix}_left",
        from_xyz=(-r_outer, cy - hl, -hz),
        to_xyz=(-r_inner, cy + hl, hz),
        material=material,
        custom_face_painters=solid_painter,
        surface_group=prefix,
    )
    asm.add_cube(
        bone=bone,
        name=f"{prefix}_right",
        from_xyz=(r_inner, cy - hl, -hz),
        to_xyz=(r_outer, cy + hl, hz),
        material=material,
        custom_face_painters=solid_painter,
        surface_group=prefix,
    )

    d = r_mid * math.sqrt(0.5)
    diag_specs = (
        ("ne", d, cy + d, -45.0),
        ("nw", -d, cy + d, 45.0),
        ("sw", -d, cy - d, -45.0),
        ("se", d, cy - d, 45.0),
    )
    for tag, cx, y0, ang_z in diag_specs:
        asm.add_cube(
            bone=bone,
            name=f"{prefix}_{tag}",
            from_xyz=(cx - hl, y0 - ht, -hz_diag),
            to_xyz=(cx + hl, y0 + ht, hz_diag),
            material=material,
            origin=(cx, y0, 0.0),
            rotation=(0.0, 0.0, ang_z),
            custom_face_painters=solid_painter,
            surface_group=prefix,
        )

    # Side astrolabe bezel studs micro-welded onto left/right cardinal bars (0 zfight, 0 jam)
    if add_side_studs:
        stud_specs = (
            ("stud_lu", -r_outer - 0.68, cy + 1.05, -0.40, 0.80, 0.84, 0.80),
            ("stud_ll", -r_outer - 0.68, cy - 1.89, -0.40, 0.80, 0.84, 0.80),
            ("stud_ru", r_outer - 0.12, cy + 1.05, -0.40, 0.80, 0.84, 0.80),
            ("stud_rl", r_outer - 0.12, cy - 1.89, -0.40, 0.80, 0.84, 0.80),
        )
        for s_tag, sx, sy, sz, dx, dy, dz in stud_specs:
            asm.add_cube(
                bone=bone,
                name=f"{prefix}_{s_tag}",
                from_xyz=(sx, sy, sz),
                to_xyz=(sx + dx, sy + dy, sz + dz),
                material=accent_mat,
                custom_face_painters=solid_painter,
                surface_group=prefix,
            )


def build_exotic_mystic_rift_focus_3d(
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build the Clean-Skin 3D Returned Seer Rift Focus (.bbmodel dict)."""
    asm = oss.CleanSkinAssembler(
        name=SLUG,
        format_version="4.10",
        default_td=3.5,
    )

    m_obsidian = _mat(DARK_OBSIDIAN, style="brushed_metal", subsurface=0.0)
    m_slate = _mat(DARK_SLATE, style="brushed_metal", subsurface=0.002)
    m_gold = _mat(GILDED_GOLD, style="brushed_metal", subsurface=0.0)
    m_gold_deep = _mat(GILDED_DEEP, style="brushed_metal", subsurface=0.0)
    m_amethyst = _mat(PRIMARY_AMETHYST, style="silk_cloth", subsurface=0.006)
    m_amethyst_deep = _mat(PRIMARY_DEEP, style="silk_cloth", subsurface=0.005)
    m_cyan = _mat(ACCENT_CYAN, style="silk_cloth", subsurface=0.008)

    solid_grain = {"*": _paint_brushed_solid_weave(amp=20.0)}

    # ------------------------------------------------------------------
    # 1. Articulated Weapon Skeleton (10 bones including root)
    # ------------------------------------------------------------------
    # Every child bone origin sits inside its parent-child micro-weld socket (100% socket pivots):
    # - staff_gimbal_outer pivots around vertical Y axis at bottom trunnion (0, 14.72, 0)
    # - staff_gimbal_inner pivots around horizontal X axis at left trunnion (-2.52, 20.40, 0)
    asm.add_bone("root", parent=None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("weapon_handle", parent="root", origin=(0.0, 2.40, 0.0))
    asm.add_bone("guard", parent="weapon_handle", origin=(0.0, 11.24, 0.0))
    asm.add_bone("weapon_head", parent="guard", origin=(0.0, 14.08, 0.0))
    asm.add_bone("staff_gimbal_outer", parent="weapon_head", origin=(0.0, 14.72, 0.0))
    asm.add_bone("staff_gimbal_inner", parent="weapon_head", origin=(-2.52, 20.40, 0.0))
    asm.add_bone("tassel_l_upper", parent="guard", origin=(-3.80, 11.82, 0.0))
    asm.add_bone("tassel_l_lower", parent="tassel_l_upper", origin=(-3.80, 6.76, 0.0))
    asm.add_bone("tassel_r_upper", parent="guard", origin=(3.80, 11.82, 0.0))
    asm.add_bone("tassel_r_lower", parent="tassel_r_upper", origin=(3.80, 6.76, 0.0))

    asm.add_ao_crease((0.0, 4.4, 0.0), (1.8, 0.7, 1.8), strength=0.045, surface_group="handle")
    asm.add_ao_crease((0.0, 11.2, 0.0), (2.4, 0.8, 1.8), strength=0.050, surface_group="guard")
    asm.add_ao_crease((0.0, 20.4, 0.0), (2.8, 2.8, 1.8), strength=0.040, surface_group="head")

    # ------------------------------------------------------------------
    # 2. Weapon Handle & Pommel (0.12v CSG micro-welded stack, stepped widths)
    # ------------------------------------------------------------------
    asm.add_cube(
        bone="weapon_handle",
        name="pommel_crystal_vane",
        from_xyz=(-1.35, 0.20, 0.0),
        to_xyz=(1.35, 2.48, 0.0),
        material=m_amethyst,
        is_alpha_plane=True,
        plane_axis="z",
        custom_face_painters={"*": _paint_pommel_vane()},
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="pommel_cap_base",
        from_xyz=(-1.10, 2.40, -1.10),
        to_xyz=(1.10, 3.66, 1.10),
        material=m_obsidian,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="pommel_gilded_ring",
        from_xyz=(-1.45, 3.54, -1.45),
        to_xyz=(1.45, 4.46, 1.45),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="pommel_amethyst_gem",
        from_xyz=(-0.95, 4.34, -0.95),
        to_xyz=(0.95, 5.58, 0.95),
        material=m_amethyst,
        origin=(0.0, 4.96, 0.0),
        rotation=(0.0, 45.0, 0.0),
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_collar_low",
        from_xyz=(-1.20, 5.46, -1.20),
        to_xyz=(1.20, 6.26, 1.20),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_grip_lower",
        from_xyz=(-0.86, 6.14, -0.86),
        to_xyz=(0.86, 8.26, 0.86),
        material=m_obsidian,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_grip_filigree_shell",
        from_xyz=(-0.86, 6.14, -0.86),
        to_xyz=(0.86, 8.26, 0.86),
        inflate=0.10,
        material=m_gold,
        custom_face_painters={
            "north": _paint_filigree_trim_shell(),
            "south": _paint_filigree_trim_shell(),
            "east": _paint_filigree_trim_shell(),
            "west": _paint_filigree_trim_shell(),
        },
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_wrap_band",
        from_xyz=(-1.18, 8.14, -1.18),
        to_xyz=(1.18, 9.06, 1.18),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_grip_upper",
        from_xyz=(-0.92, 8.94, -0.92),
        to_xyz=(0.92, 10.46, 0.92),
        material=m_slate,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_neck_socket",
        from_xyz=(-1.24, 10.34, -1.04),
        to_xyz=(1.24, 11.30, 1.04),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    # Ornate side amethyst rivets on handle wrap band
    asm.add_cube(
        bone="weapon_handle",
        name="handle_wrap_stud_l",
        from_xyz=(-1.74, 8.22, -0.40),
        to_xyz=(-1.06, 8.98, 0.40),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )
    asm.add_cube(
        bone="weapon_handle",
        name="handle_wrap_stud_r",
        from_xyz=(1.06, 8.22, -0.40),
        to_xyz=(1.74, 8.98, 0.40),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="handle",
    )

    # ------------------------------------------------------------------
    # 3. Astrolabe Crescent Guard & Crystal Vanes (0.12v micro-welded, 0 jam)
    # ------------------------------------------------------------------
    asm.add_cube(
        bone="guard",
        name="guard_plinth_core",
        from_xyz=(-1.96, 11.18, -1.32),
        to_xyz=(1.96, 12.66, 1.32),
        material=m_obsidian,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_plinth_filigree_shell",
        from_xyz=(-1.96, 11.18, -1.32),
        to_xyz=(1.96, 12.66, 1.32),
        inflate=0.10,
        material=m_gold,
        custom_face_painters={
            "north": _paint_filigree_trim_shell(),
            "south": _paint_filigree_trim_shell(),
            "east": _paint_filigree_trim_shell(),
            "west": _paint_filigree_trim_shell(),
        },
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_gilded_collar",
        from_xyz=(-1.70, 12.54, -1.04),
        to_xyz=(1.70, 13.48, 1.04),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_center_stem",
        from_xyz=(-0.86, 13.36, -0.82),
        to_xyz=(0.86, 14.16, 0.82),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    # Ornate front/back amethyst jewel medallions on plinth
    asm.add_cube(
        bone="guard",
        name="guard_plinth_gem_f",
        from_xyz=(-0.56, 11.52, 1.28),
        to_xyz=(0.56, 12.32, 1.96),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_plinth_gem_b",
        from_xyz=(-0.56, 11.52, -1.96),
        to_xyz=(0.56, 12.32, -1.28),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    # Flanking ornamental gold shoulders stepping out to x=+/-2.84 cleanly
    asm.add_cube(
        bone="guard",
        name="guard_shoulder_l",
        from_xyz=(-2.84, 11.42, -0.96),
        to_xyz=(-1.92, 12.42, 0.96),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_shoulder_r",
        from_xyz=(1.92, 11.42, -0.96),
        to_xyz=(2.84, 12.42, 0.96),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )

    # Sweeping crescent yoke arms micro-welded cleanly into guard_shoulder_l/r (pen ~0.16v < 0.25v)
    asm.add_cube(
        bone="guard",
        name="guard_yoke_arm_l",
        from_xyz=(-5.48, 11.48, -0.80),
        to_xyz=(-2.76, 12.36, 0.80),
        material=m_slate,
        origin=(-2.76, 11.92, 0.0),
        rotation=(0.0, 0.0, -22.0),
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_yoke_arm_r",
        from_xyz=(2.76, 11.48, -0.80),
        to_xyz=(5.48, 12.36, 0.80),
        material=m_slate,
        origin=(2.76, 11.92, 0.0),
        rotation=(0.0, 0.0, 22.0),
        custom_face_painters=solid_grain,
        surface_group="guard",
    )

    # Upward crescent cradle horns micro-welded onto yoke arm tips
    asm.add_cube(
        bone="guard",
        name="guard_crescent_horn_l",
        from_xyz=(-6.30, 12.96, -0.70),
        to_xyz=(-5.22, 17.36, 0.70),
        material=m_gold,
        origin=(-5.76, 13.30, 0.0),
        rotation=(0.0, 0.0, 12.0),
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_crescent_horn_r",
        from_xyz=(5.22, 12.96, -0.70),
        to_xyz=(6.30, 17.36, 0.70),
        material=m_gold,
        origin=(5.76, 13.30, 0.0),
        rotation=(0.0, 0.0, -12.0),
        custom_face_painters=solid_grain,
        surface_group="guard",
    )

    # Twin amethyst gimbal sockets micro-welded atop crescent horns
    asm.add_cube(
        bone="guard",
        name="guard_gem_socket_l",
        from_xyz=(-7.02, 17.20, -0.60),
        to_xyz=(-5.92, 18.58, 0.60),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_gem_socket_r",
        from_xyz=(5.92, 17.20, -0.60),
        to_xyz=(7.02, 18.58, 0.60),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_gem_cap_l",
        from_xyz=(-6.88, 18.46, -0.48),
        to_xyz=(-6.06, 19.30, 0.48),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="guard_gem_cap_r",
        from_xyz=(6.06, 18.46, -0.48),
        to_xyz=(6.88, 19.30, 0.48),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="guard",
    )

    # Twin 0.0v alpha-cutout crystalline rift crescent vanes
    asm.add_cube(
        bone="guard",
        name="rift_blade_fin_l",
        from_xyz=(-10.25, 13.00, 0.0),
        to_xyz=(-6.94, 22.40, 0.0),
        material=m_amethyst,
        origin=(-6.94, 17.80, 0.0),
        rotation=(0.0, 10.0, 0.0),
        is_alpha_plane=True,
        plane_axis="z",
        custom_face_painters={"*": _paint_rift_blade_fin("left")},
        surface_group="guard",
    )
    asm.add_cube(
        bone="guard",
        name="rift_blade_fin_r",
        from_xyz=(6.94, 13.00, 0.0),
        to_xyz=(10.25, 22.40, 0.0),
        material=m_amethyst,
        origin=(6.94, 17.80, 0.0),
        rotation=(0.0, -10.0, 0.0),
        is_alpha_plane=True,
        plane_axis="z",
        custom_face_painters={"*": _paint_rift_blade_fin("right")},
        surface_group="guard",
    )

    # ------------------------------------------------------------------
    # 4. Weapon Head: Cradle Socket, Faceted Rift-Eye Core, Crown, & 0.0v Halo
    # ------------------------------------------------------------------
    # Lower cradle bridges guard_center_stem (y=14.16) to outer_band_bot (y=14.65) cleanly
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_cradle_bot",
        from_xyz=(-1.12, 14.00, -0.94),
        to_xyz=(1.12, 14.80, 0.94),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="head",
    )

    # Faceted Rift Eye core
    eye_painter = _paint_rift_eye_face()
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crown_core",
        from_xyz=(-1.55, 18.85, -1.00),
        to_xyz=(1.55, 21.95, 1.00),
        material=m_amethyst_deep,
        custom_face_painters={"north": eye_painter, "south": eye_painter},
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_bezel_t",
        from_xyz=(-1.35, 21.82, -0.84),
        to_xyz=(1.35, 22.84, 0.84),
        material=m_obsidian,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_bezel_b",
        from_xyz=(-1.35, 17.96, -0.84),
        to_xyz=(1.35, 18.98, 0.84),
        material=m_obsidian,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_cap_t",
        from_xyz=(-0.92, 22.72, -0.68),
        to_xyz=(0.92, 23.56, 0.68),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_cap_b",
        from_xyz=(-0.92, 17.24, -0.68),
        to_xyz=(0.92, 18.08, 0.68),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_bezel_l",
        from_xyz=(-2.58, 19.50, -0.78),
        to_xyz=(-1.42, 21.30, 0.78),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_bezel_r",
        from_xyz=(1.42, 19.50, -0.78),
        to_xyz=(2.58, 21.30, 0.78),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    # Rear halo mount pin extends to z=-1.72, anchoring BOTH rift_halo_ring_plane (-1.60) & rear arc (-1.64)
    asm.add_cube(
        bone="weapon_head",
        name="rift_eye_crest_rear_pin",
        from_xyz=(-0.50, 19.90, -1.72),
        to_xyz=(0.50, 20.90, -0.88),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="head",
    )

    # Zenith crown finial micro-welded atop outer_band_top (y=26.15)
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_collar_top",
        from_xyz=(-1.35, 26.02, -0.94),
        to_xyz=(1.35, 26.96, 0.94),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_spire_base",
        from_xyz=(-0.92, 26.84, -0.80),
        to_xyz=(0.92, 28.56, 0.80),
        material=m_amethyst_deep,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_spire_tip",
        from_xyz=(-0.62, 28.44, -0.60),
        to_xyz=(0.62, 30.20, 0.60),
        material=m_amethyst,
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_horn_l",
        from_xyz=(-2.12, 26.84, -0.60),
        to_xyz=(-1.24, 28.64, 0.60),
        material=m_slate,
        origin=(-1.68, 26.96, 0.0),
        rotation=(0.0, 0.0, 20.0),
        custom_face_painters=solid_grain,
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_horn_r",
        from_xyz=(1.24, 26.84, -0.60),
        to_xyz=(2.12, 28.64, 0.60),
        material=m_slate,
        origin=(1.68, 26.96, 0.0),
        rotation=(0.0, 0.0, -20.0),
        custom_face_painters=solid_grain,
        surface_group="head",
    )

    # 0.0v Rift Halo anchored onto rift_eye_crest_rear_pin at z=-1.60
    asm.add_cube(
        bone="weapon_head",
        name="rift_halo_ring_plane",
        from_xyz=(-8.20, 12.60, -1.60),
        to_xyz=(8.20, 28.60, -1.60),
        material=m_amethyst,
        is_alpha_plane=True,
        plane_axis="z",
        custom_face_painters={"*": _paint_rift_halo_ring()},
        surface_group="head",
    )
    # 0.0v Crown flame crest behind crown spire
    asm.add_cube(
        bone="weapon_head",
        name="rift_crown_crest_plane",
        from_xyz=(-3.60, 26.92, -0.88),
        to_xyz=(3.60, 32.30, -0.88),
        material=m_amethyst,
        is_alpha_plane=True,
        plane_axis="z",
        custom_face_painters={"*": _paint_crown_crest_flame()},
        surface_group="head",
    )
    # 0.0v Front & Back sagittal meridian astrolabe arcs welded cleanly to eye core & rear pin
    asm.add_cube(
        bone="weapon_head",
        name="rift_meridian_arc_front",
        from_xyz=(0.0, 15.60, 0.90),
        to_xyz=(0.0, 25.20, 5.55),
        material=m_gold,
        is_alpha_plane=True,
        plane_axis="x",
        custom_face_painters={"*": _paint_meridian_arc(front=True)},
        surface_group="head",
    )
    asm.add_cube(
        bone="weapon_head",
        name="rift_meridian_arc_back",
        from_xyz=(0.0, 15.60, -5.55),
        to_xyz=(0.0, 25.20, -1.66),
        material=m_gold,
        is_alpha_plane=True,
        plane_axis="x",
        custom_face_painters={"*": _paint_meridian_arc(front=False)},
        surface_group="head",
    )

    # ------------------------------------------------------------------
    # 5. Twin Orbital Gilded Astrolabe Rings + Gimbal Trunnions
    # ------------------------------------------------------------------
    _add_octagonal_ring(
        asm=asm,
        bone="staff_gimbal_outer",
        prefix="outer_band",
        cy=20.40,
        r_inner=4.95,
        r_outer=5.75,
        side_len=4.34,
        depth_z=1.08,
        material=m_gold,
        accent_mat=m_gold_deep,
        solid_painter=solid_grain,
        add_side_studs=True,
    )
    # Vertical gilded gimbal trunnions bridging outer ring <-> inner ring
    asm.add_cube(
        bone="staff_gimbal_outer",
        name="outer_gimbal_pin_bot",
        from_xyz=(-0.46, 15.32, -0.46),
        to_xyz=(0.46, 16.58, 0.46),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="outer_band",
    )
    asm.add_cube(
        bone="staff_gimbal_outer",
        name="outer_gimbal_pin_top",
        from_xyz=(-0.46, 24.22, -0.46),
        to_xyz=(0.46, 25.48, 0.46),
        material=m_gold_deep,
        custom_face_painters=solid_grain,
        surface_group="outer_band",
    )
    # Outer cardinal cyan astrolabe pointers micro-welded at x=+/-5.75
    asm.add_cube(
        bone="staff_gimbal_outer",
        name="outer_band_node_l",
        from_xyz=(-6.62, 19.80, -0.46),
        to_xyz=(-5.62, 21.00, 0.46),
        material=m_cyan,
        emissive=True,
        custom_face_painters=solid_grain,
        surface_group="outer_band",
    )
    asm.add_cube(
        bone="staff_gimbal_outer",
        name="outer_band_node_r",
        from_xyz=(5.62, 19.80, -0.46),
        to_xyz=(6.62, 21.00, 0.46),
        material=m_cyan,
        emissive=True,
        custom_face_painters=solid_grain,
        surface_group="outer_band",
    )
    # 0.0v Upper diagonal compass spurs anchored cleanly onto outer ring diagonal faces
    compass_painter = _paint_compass_pointer()
    for tag, sx, sy, ang_z in (
        ("ne", 1.0, 1.0, 45.0),
        ("nw", -1.0, 1.0, 135.0),
    ):
        cx = sx * (5.72 * math.sqrt(0.5))
        cy_p = 20.40 + sy * (5.72 * math.sqrt(0.5))
        asm.add_cube(
            bone="staff_gimbal_outer",
            name=f"astrolabe_spur_{tag}",
            from_xyz=(cx, cy_p - 0.82, 0.0),
            to_xyz=(cx + 2.45, cy_p + 0.82, 0.0),
            material=m_gold,
            origin=(cx, cy_p, 0.0),
            rotation=(0.0, 0.0, ang_z),
            is_alpha_plane=True,
            plane_axis="z",
            custom_face_painters={"*": compass_painter},
            surface_group="outer_band",
        )

    # Inner orbital gilded ring + horizontal gimbal trunnions welded to Rift Eye bezel
    _add_octagonal_ring(
        asm=asm,
        bone="staff_gimbal_inner",
        prefix="inner_band",
        cy=20.40,
        r_inner=3.25,
        r_outer=3.95,
        side_len=2.92,
        depth_z=1.18,
        material=m_gold_deep,
        accent_mat=m_gold,
        solid_painter=solid_grain,
        add_side_studs=False,
    )
    asm.add_cube(
        bone="staff_gimbal_inner",
        name="inner_gimbal_pin_l",
        from_xyz=(-3.38, 19.94, -0.46),
        to_xyz=(-2.46, 20.86, 0.46),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="inner_band",
    )
    asm.add_cube(
        bone="staff_gimbal_inner",
        name="inner_gimbal_pin_r",
        from_xyz=(2.46, 19.94, -0.46),
        to_xyz=(3.38, 20.86, 0.46),
        material=m_gold,
        custom_face_painters=solid_grain,
        surface_group="inner_band",
    )

    # ------------------------------------------------------------------
    # 6. Twin Two-Link Seer Tassel / Rune Ribbon Chains (0.08s phase lag)
    # ------------------------------------------------------------------
    for side, sx in (("l", -1.0), ("r", 1.0)):
        b_up = f"tassel_{side}_upper"
        b_lo = f"tassel_{side}_lower"
        cx = sx * 3.80
        # Upper clasp micro-welded cleanly under guard_yoke_arm (pen ~0.18v < 0.25v jam limit)
        asm.add_cube(
            bone=b_up,
            name=f"tassel_clasp_{side}",
            from_xyz=(cx - 0.48, 11.04, -0.52),
            to_xyz=(cx + 0.48, 11.88, 0.52),
            material=m_gold,
            custom_face_painters=solid_grain,
            surface_group="tassel",
        )
        asm.add_cube(
            bone=b_up,
            name=f"tassel_cuff_{side}",
            from_xyz=(cx - 0.46, 6.68, -0.44),
            to_xyz=(cx + 0.46, 7.56, 0.44),
            material=m_gold_deep,
            custom_face_painters=solid_grain,
            surface_group="tassel",
        )
        asm.add_cube(
            bone=b_up,
            name=f"tassel_ribbon_{side}_upper",
            from_xyz=(cx - 0.85, 7.46, 0.0),
            to_xyz=(cx + 0.85, 11.24, 0.0),
            material=m_amethyst_deep,
            origin=(cx, 11.24, 0.0),
            rotation=(3.0, 0.0, 0.0),
            is_alpha_plane=True,
            plane_axis="z",
            custom_face_painters={"*": _paint_seer_ribbon(lower=False)},
            surface_group="tassel",
        )
        asm.add_cube(
            bone=b_lo,
            name=f"tassel_bead_{side}",
            from_xyz=(cx - 0.42, 5.96, -0.54),
            to_xyz=(cx + 0.42, 6.84, 0.54),
            material=m_amethyst,
            custom_face_painters=solid_grain,
            surface_group="tassel",
        )
        asm.add_cube(
            bone=b_lo,
            name=f"tassel_ribbon_{side}_lower",
            from_xyz=(cx - 0.85, 2.25, 0.0),
            to_xyz=(cx + 0.85, 6.08, 0.0),
            material=m_amethyst_deep,
            origin=(cx, 6.08, 0.0),
            rotation=(5.0, 0.0, 0.0),
            is_alpha_plane=True,
            plane_axis="z",
            custom_face_painters={"*": _paint_seer_ribbon(lower=True)},
            surface_group="tassel",
        )

    # ------------------------------------------------------------------
    # 7. Animations (100% 0.05s tick-snapped catmullrom, 0 Molang)
    # ------------------------------------------------------------------
    idle_len = 2.0
    idle_step = 0.20
    asm.add_animation(
        name="idle",
        length=idle_len,
        loop="loop",
        bone_tracks={
            "root": {
                "position": _wave_track(idle_len, idle_step, (0.0, 0.70, 0.0)),
                "rotation": _wave_track(idle_len, idle_step, (2.0, 0.0, 2.5)),
            },
            "weapon_handle": {
                "rotation": _wave_track(idle_len, idle_step, (1.5, 2.0, -2.5), phase_lag_sec=0.05),
            },
            "guard": {
                "rotation": _wave_track(idle_len, idle_step, (2.2, 0.0, 1.8), phase_lag_sec=0.05),
            },
            "weapon_head": {
                "rotation": _wave_track(idle_len, idle_step, (2.0, 6.5, 0.0), phase_lag_sec=0.10),
            },
            "staff_gimbal_outer": {
                "rotation": _wave_track(idle_len, idle_step, (0.0, 18.0, 0.0)),
            },
            "staff_gimbal_inner": {
                "rotation": _wave_track(idle_len, idle_step, (24.0, 0.0, 0.0), phase_lag_sec=0.15),
            },
            "tassel_l_upper": {
                "rotation": _wave_track(idle_len, idle_step, (9.5, 0.0, 5.5), base_xyz=(3.0, 0.0, 0.0), phase_lag_sec=0.04),
            },
            "tassel_l_lower": {
                "rotation": _wave_track(idle_len, idle_step, (14.0, 0.0, 8.0), base_xyz=(4.0, 0.0, 0.0), phase_lag_sec=0.12),
            },
            "tassel_r_upper": {
                "rotation": _wave_track(idle_len, idle_step, (9.5, 0.0, -5.5), base_xyz=(3.0, 0.0, 0.0), phase_lag_sec=0.04),
            },
            "tassel_r_lower": {
                "rotation": _wave_track(idle_len, idle_step, (14.0, 0.0, -8.0), base_xyz=(4.0, 0.0, 0.0), phase_lag_sec=0.12),
            },
        },
    )

    # 4-phase attack clip: slow wind-up -> high-velocity snap burst (>=3.5x) -> hitstop plateau -> recovery
    atk_len = 1.15
    handle_atk_rot: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.15, (-9.0, -4.0, -3.0)),
        (0.30, (-21.0, -8.0, -6.0)),
        (0.45, (-30.0, -10.0, -8.0)),
        (0.55, (46.0, 12.0, 8.0)),
        (0.60, (47.2, 12.5, 8.5)),
        (0.65, (46.8, 12.2, 8.2)),
        (0.70, (45.8, 11.8, 7.8)),
        (0.85, (14.0, 3.0, 2.0)),
        (1.00, (-4.0, -1.0, -1.0)),
        (1.15, (0.0, 0.0, 0.0)),
    ]
    tassel_l_base: List[Tuple[float, Tuple[float, float, float]]] = [
        (0.00, (0.0, 0.0, 0.0)),
        (0.20, (12.0, 0.0, 6.0)),
        (0.45, (24.0, 0.0, 10.0)),
        (0.55, (-34.0, 0.0, -14.0)),
        (0.70, (-26.0, 0.0, -10.0)),
        (0.95, (10.0, 0.0, 4.0)),
        (1.15, (0.0, 0.0, 0.0)),
    ]
    tassel_r_base: List[Tuple[float, Tuple[float, float, float]]] = [
        (t, (v[0], v[1], -v[2])) for t, v in tassel_l_base
    ]

    asm.add_animation(
        name="attack",
        length=atk_len,
        loop="once",
        bone_tracks={
            "root": {
                "position": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.25, (0.0, 6.5, 3.2)),
                    (0.45, (0.0, 11.4, 5.2)),
                    (0.55, (0.0, 0.6, -6.4)),
                    (0.70, (0.0, 0.8, -6.2)),
                    (0.95, (0.0, 1.4, -1.2)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (-10.0, -45.0, -5.0)),
                    (0.55, (12.0, 145.0, 5.0)),
                    (0.70, (12.0, 148.0, 5.0)),
                    (0.95, (-2.0, 24.0, 0.0)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
            },
            "weapon_handle": {
                "rotation": handle_atk_rot,
            },
            "guard": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (-6.0, 0.0, 0.0)),
                    (0.55, (8.0, 0.0, 0.0)),
                    (0.70, (7.5, 0.0, 0.0)),
                    (0.95, (-2.0, 0.0, 0.0)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
            },
            "weapon_head": {
                "scale": [
                    (0.00, (1.0, 1.0, 1.0)),
                    (0.45, (0.94, 0.94, 0.94)),
                    (0.55, (1.14, 1.14, 1.14)),
                    (0.70, (1.12, 1.12, 1.12)),
                    (0.95, (1.02, 1.02, 1.02)),
                    (1.15, (1.0, 1.0, 1.0)),
                ],
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (0.0, -18.0, 0.0)),
                    (0.55, (0.0, 24.0, 0.0)),
                    (0.70, (0.0, 22.0, 0.0)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
            },
            "staff_gimbal_outer": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (0.0, -32.0, 0.0)),
                    (0.55, (0.0, 72.0, 0.0)),
                    (0.70, (0.0, 76.0, 0.0)),
                    (0.95, (0.0, 18.0, 0.0)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
            },
            "staff_gimbal_inner": {
                "rotation": [
                    (0.00, (0.0, 0.0, 0.0)),
                    (0.45, (-38.0, 0.0, 0.0)),
                    (0.55, (84.0, 0.0, 0.0)),
                    (0.70, (86.0, 0.0, 0.0)),
                    (0.95, (20.0, 0.0, 0.0)),
                    (1.15, (0.0, 0.0, 0.0)),
                ],
            },
            "tassel_l_upper": {
                "rotation": _lagged_action_track(tassel_l_base, atk_len, lag_sec=0.05, gain=1.0),
            },
            "tassel_l_lower": {
                "rotation": _lagged_action_track(tassel_l_base, atk_len, lag_sec=0.15, gain=1.28),
            },
            "tassel_r_upper": {
                "rotation": _lagged_action_track(tassel_r_base, atk_len, lag_sec=0.05, gain=1.0),
            },
            "tassel_r_lower": {
                "rotation": _lagged_action_track(tassel_r_base, atk_len, lag_sec=0.15, gain=1.28),
            },
        },
    )

    return asm.build(out_path=out_path)


# ---------------------------------------------------------------------------
# Staging, Texture Export, Rendering, and Hard-Gate Audit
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
        "jam_examples": list(v80a.get("jam_examples") or [])[:5],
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


def stage_exotic_mystic_rift_focus_3d(render_media: bool = True) -> Dict[str, Any]:
    """Build, stage, copy to drop-in bundle, audit, and render exotic_mystic_rift_focus_3d."""
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    DROPIN_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    bb_path = STAGING_DIR / f"{SLUG}.bbmodel"
    bbmodel = build_exotic_mystic_rift_focus_3d(out_path=bb_path)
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
            yaw_deg=26.0,
            pitch_deg=12.0,
            yaw_pan_deg=18.0,
            backdrop="dark_slate",
        )
        renders = {
            "turntable_gif": str(tt_gif),
            "action_gif": str(act_gif),
            "contact_png": str(contact_png),
        }

    return {
        "slug": SLUG,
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
        description="Build, audit, and render exotic_mystic_rift_focus_3d."
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="Skip GIF/contact PNG rendering for rapid geometry/score iteration.",
    )
    args = parser.parse_args()

    result = stage_exotic_mystic_rift_focus_3d(render_media=not args.no_render)
    m = result["metrics"]
    print(
        f"{result['slug']} | arch={m['archetype']} | pass={result['passed_hard_gates']} | "
        f"judge={m['judge_score']} ({m['grade']}) | v80={m['human_calibrated_v80_score']} | "
        f"clean={m['clean_skin_score']} | r8={m['r8_craft_score']} | "
        f"jam={m['exterior_cube_jam_pairs']} | zf={m['coplanar_zfight_pairs']} | "
        f"wipe={m['opaque_vfx_plane_wipe_count']} | rot_solid={m['rotated_solid_cube_pct']}% | "
        f"planes0v={m['zero_thickness_plane_pct']}% | td_cv={m['td_cv']} | aniso={m['uv_aniso_p90']} | "
        f"adj_dl={m['skin_adj_dl']} | bdr_dl={m['skin_border_dl']} | hf_e4={m['skin_hf_noise_e4']} | "
        f"rx={m['prescriptions']}"
    )
    if m["jam_examples"]:
        print("jam_examples:", json.dumps(m["jam_examples"]))
    return 0 if result["passed_hard_gates"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

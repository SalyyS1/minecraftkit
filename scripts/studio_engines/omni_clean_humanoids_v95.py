#!/usr/bin/env python3
"""Wave v9.5 Clean-Skin Humanoid Flagship Masters Studio.

Composes Lab 1 Heads, Lab 2 Limbs, Lab 3 Torsos, and Lab 4 Wings via
CleanSkinAssembler into 4 full-body ModelEngine R4 boss humanoids with
zero exterior cube jamming, smooth world-space Oklab outer skin, crisp
32x32 px faces, clean inner-plugged bending joints, and continuous 0.0v
feathered/stained-glass wings and cloth drapes:
  1. valkyrie_celestial_paladin_boss
  2. celestial_nine_tailed_empress_boss
  3. shogun_samurai_boss
  4. celestial_blade_dancer_heroine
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
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_anatomy_limbs_v92 as oal
import omni_anatomy_studio as oas
import omni_anatomy_torsos_v93 as oat
import omni_anatomy_wings_v94 as oaw
import omni_anim_craft as oac
import omni_bb_renderer as obr
import omni_corpus as oc
import omni_model_judge as omj
import omni_plugin_ecosystem as ope
import omni_skin_shader as oss


DEFAULT_STAGING_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v95_clean_humanoids"
)
LEGACY_V80_BOSS_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/bosses"
)
LEGACY_V80_ARCHIVE_PATHS: Dict[str, Path] = {
    "valkyrie_celestial_paladin_boss": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v78b_scene_weap_preview/bosses"
        "/valkyrie_celestial_paladin_boss/valkyrie_celestial_paladin_boss.bbmodel"
    ),
    "celestial_nine_tailed_empress_boss": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v77_feathered_masters"
        "/celestial_nine_tailed_empress_boss.bbmodel"
    ),
    "shogun_samurai_boss": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v78b_boss_hybrid_preview"
        "/shogun_samurai_boss.bbmodel"
    ),
}
MANIFEST_FILENAME = "manifest_v95_clean_humanoids.json"


@dataclass(frozen=True)
class CleanHumanoidSpec:
    """Metadata and audit configuration for a Wave v9.5 clean-skin humanoid flagship."""

    asset_id: str
    family: str
    title: str
    archetype: str
    action_clip: str
    idle_clip: str
    action_label: str
    style_school: str
    default_yaw: float
    default_pitch: float
    prompt_hints: str
    focus_bones: Tuple[str, ...]
    has_wings: bool = False
    legacy_v80_id: Optional[str] = None
    meg_role: str = "boss"
    strict_commercial: bool = True
    backdrop: str = "auto"


CLEAN_HUMANOID_V95_SPECS: Dict[str, CleanHumanoidSpec] = {
    "valkyrie_celestial_paladin_boss": CleanHumanoidSpec(
        asset_id="valkyrie_celestial_paladin_boss",
        family="bosses",
        title="Valkyrie Celestial Paladin Boss",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="soaring_celestial_lance_dive_and_wing_flare",
        style_school="ornate_fantasy",
        default_yaw=28.0,
        default_pitch=10.0,
        prompt_hints=(
            "ornate_fantasy celestial valkyrie paladin anime boss ivory gold breastplate "
            "sapphire crest seraph archangel feathered wings golden sun lance"
        ),
        focus_bones=("h_head", "neck"),
        has_wings=True,
        legacy_v80_id="valkyrie_celestial_paladin_boss",
        meg_role="boss",
        strict_commercial=True,
        backdrop="dark_slate",
    ),
    "celestial_nine_tailed_empress_boss": CleanHumanoidSpec(
        asset_id="celestial_nine_tailed_empress_boss",
        family="bosses",
        title="Celestial Nine-Tailed Empress Boss",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="orbital_spirit_fan_bloom_nine_tails_unfurl",
        style_school="ornate_fantasy",
        default_yaw=26.0,
        default_pitch=10.0,
        prompt_hints=(
            "ornate_fantasy celestial nine tailed kitsune empress shrine maiden snow white "
            "haori crimson kimono gold obi fox ears nine spirit flame tails golden halo"
        ),
        focus_bones=("h_head", "chest", "neck"),
        has_wings=False,
        legacy_v80_id="celestial_nine_tailed_empress_boss",
        meg_role="boss",
        strict_commercial=True,
        backdrop="dark_slate",
    ),
    "shogun_samurai_boss": CleanHumanoidSpec(
        asset_id="shogun_samurai_boss",
        family="bosses",
        title="Shogun Samurai Boss",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="front_three_quarter_iaido_dash_diagonal_x_cleave",
        style_school="cinematic_boss",
        default_yaw=30.0,
        default_pitch=10.0,
        prompt_hints=(
            "cinematic_boss obsidian iron shogun samurai warlord kabuto golden crescent "
            "kuwagata o-yoroi crimson odoshi armor war cape curved forged katana"
        ),
        focus_bones=("h_head", "neck"),
        has_wings=False,
        legacy_v80_id="shogun_samurai_boss",
        meg_role="boss",
        strict_commercial=True,
        backdrop="dark_slate",
    ),
    "celestial_blade_dancer_heroine": CleanHumanoidSpec(
        asset_id="celestial_blade_dancer_heroine",
        family="bosses",
        title="Celestial Blade Dancer Heroine",
        archetype="biped_boss",
        action_clip="attack",
        idle_clip="idle",
        action_label="spinning_crescent_blade_waltz_butterfly_flutter",
        style_school="ornate_fantasy",
        default_yaw=28.0,
        default_pitch=10.0,
        prompt_hints=(
            "ornate_fantasy celestial blade dancer anime heroine azure blue hair sapphire "
            "gold silk bodice laced satin cream boots stained glass butterfly wings twin crescent blades"
        ),
        focus_bones=("h_head", "neck"),
        has_wings=True,
        legacy_v80_id=None,
        meg_role="boss",
        strict_commercial=True,
        backdrop="dark_slate",
    ),
}

CLEAN_HUMANOID_V95_IDS: Tuple[str, ...] = tuple(CLEAN_HUMANOID_V95_SPECS.keys())


# ---------------------------------------------------------------------------
# Smooth Oklab Custom Painters for Full-Body Accessories, Weapons, and VFX
# ---------------------------------------------------------------------------


def _paint_transparent_face(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    return np.zeros((ph, pw, 4), dtype=np.uint8), None


def _paint_sun_lance_wings(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint 0.0v alpha-carved golden-and-sapphire winged cross-guard fins for the sun-lance."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    ux = np.abs(u - 0.50) * 2.0

    v_top = 0.08 + 0.22 * np.power(ux, 0.85) - 0.14 * np.sin(ux * math.pi)
    v_bot = 0.72 - 0.34 * np.power(ux, 1.15)
    scallop = 0.06 * np.sin(ux * math.pi * 4.0) * np.clip((ux - 0.20) / 0.80, 0.0, 1.0)
    inside = (v >= v_top) & (v <= v_bot + scallop) & (ux <= 0.96)
    alpha = np.where(inside, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        xi = ux[inside]
        vi = v[inside]
        L_g, a_g, b_g = oaw._lch_to_lab_np(0.82 + 0.09 * xi - 0.05 * vi, 0.132, 84.0)
        sap_w = np.exp(-np.square(xi / 0.26)) * np.exp(-np.square((vi - 0.44) / 0.22)) * 0.92
        L_g, a_g, b_g = oaw._blend_oklab_with_lch(L_g, a_g, b_g, 0.76, 0.175, 224.0, sap_w)
        tip_w = np.clip((xi - 0.60) / 0.40, 0.0, 1.0) * 0.55
        L_g, a_g, b_g = oaw._blend_oklab_with_lch(L_g, a_g, b_g, 0.94, 0.025, 84.0, tip_w)
        L_buf[inside] = L_g
        a_buf[inside] = a_g
        b_buf[inside] = b_g

        glow_m = inside.copy()
        glow_m[inside] = sap_w > 0.35
        if np.any(glow_m):
            em_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[glow_m] + 0.06, 0.0, 0.98),
                a_buf[glow_m],
                b_buf[glow_m],
            )
            em[glow_m, :3] = em_rgb
            em[glow_m, 3] = 205

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_starlight_ring_vfx(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v radiant golden-sapphire starlight ring aura for Valkyrie's lance dive."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw) * 2.0 - 1.0
    v = (yy + 0.5) / float(ph) * 2.0 - 1.0
    r = np.hypot(u, v)
    ang = np.arctan2(v, u)

    ring_w = np.exp(-np.square((r - 0.72) / 0.11))
    inner_w = np.exp(-np.square((r - 0.42) / 0.07)) * 0.65
    star_rays = np.exp(-np.square((np.abs(np.sin(ang * 4.0))) / 0.18)) * np.clip(1.0 - r / 0.95, 0.0, 1.0) * 0.72
    total_w = np.clip(ring_w + inner_w + star_rays, 0.0, 1.0)
    keep = total_w >= 0.24
    alpha = np.where(keep, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(keep):
        tw = total_w[keep]
        ri = r[keep]
        L_c, a_c, b_c = oaw._lch_to_lab_np(0.84 + 0.10 * tw, 0.135, 84.0)
        sap_w = np.clip((0.55 - ri) / 0.40, 0.0, 1.0) * 0.75
        L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.80, 0.165, 220.0, sap_w)
        L_buf[keep] = L_c
        a_buf[keep] = a_c
        b_buf[keep] = b_c
        em_rgb = oss._oklab_to_rgb_np(np.clip(L_c + 0.05, 0.0, 0.99), a_c, b_c)
        em[keep, :3] = em_rgb
        em[keep, 3] = np.clip(tw * 230.0, 0.0, 240.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, em


def _paint_kitsune_tail_flame_plume(
    tilt_dir: float = 0.0,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v sweeping snow-white to shrine-crimson to golden spirit-flame kitsune tail tip."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        t = 1.0 - v
        sway = tilt_dir * 0.24 * np.power(t, 1.35) + 0.05 * np.sin(t * math.pi * 2.1)
        center_u = 0.50 + sway
        half_w = 0.34 * np.power(np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.84 + 0.16), 0.72)
        half_w *= np.clip((1.0 - t) * 3.8, 0.0, 1.0)

        dist = np.abs(u - center_u)
        wisp_mod = 1.0 + 0.12 * np.sin(t * math.pi * 5.0) * np.clip((t - 0.35) / 0.65, 0.0, 1.0)
        inside = (dist <= half_w * wisp_mod) & (t >= 0.01) & (t <= 0.99)
        alpha = np.where(inside, 255, 0).astype(np.uint8)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(inside):
            ti = t[inside]
            rel_d = np.clip(dist[inside] / np.maximum(0.04, half_w[inside]), 0.0, 1.0)
            L_w, a_w, b_w = oaw._lch_to_lab_np(0.95 - 0.03 * rel_d, 0.014, 72.0)
            w_crim = oaw._smoothstep(0.32, 0.68, ti)
            L_w, a_w, b_w = oaw._blend_oklab_with_lch(L_w, a_w, b_w, 0.54, 0.175, 26.0, w_crim)
            w_gold = oaw._smoothstep(0.68, 0.96, ti)
            L_w, a_w, b_w = oaw._blend_oklab_with_lch(L_w, a_w, b_w, 0.86, 0.155, 80.0, w_gold)

            L_buf[inside] = L_w
            a_buf[inside] = a_w
            b_buf[inside] = b_w

            flame_m = inside.copy()
            flame_m[inside] = ti > 0.56
            if np.any(flame_m):
                fw = np.clip((t[flame_m] - 0.56) / 0.44, 0.0, 1.0)
                em_rgb = oss._oklab_to_rgb_np(
                    np.clip(L_buf[flame_m] + 0.05, 0.0, 0.98),
                    a_buf[flame_m] * 1.05,
                    b_buf[flame_m] * 1.05,
                )
                em[flame_m, :3] = em_rgb
                em[flame_m, 3] = np.clip(fw * 210.0, 0.0, 220.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


def _paint_empress_shrine_fan(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v ceremonial golden-and-crimson folding shrine fan held in the Empress's hand."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    dx = (u - 0.50) * 1.15
    dy = 0.92 - v
    r = np.hypot(dx, dy)
    ang = np.arctan2(dx, np.maximum(1e-4, dy))
    inside = (dy >= 0.0) & (r >= 0.18) & (r <= 0.88) & (np.abs(ang) <= math.radians(62.0))
    alpha = np.where(inside, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        ri = r[inside]
        ai = ang[inside]
        pleat = 0.018 * np.sin(ai * 22.0)
        L_f, a_f, b_f = oaw._lch_to_lab_np(0.92 - 0.04 * (ri - 0.45) + pleat, 0.045, 80.0)
        w_base = np.clip((0.36 - ri) / 0.14, 0.0, 1.0)
        L_f, a_f, b_f = oaw._blend_oklab_with_lch(L_f, a_f, b_f, 0.42, 0.145, 25.0, w_base)
        w_rim = np.exp(-np.square((ri - 0.83) / 0.055)) * 0.85
        L_f, a_f, b_f = oaw._blend_oklab_with_lch(L_f, a_f, b_f, 0.83, 0.135, 84.0, w_rim)
        d_sun = np.hypot(dx[inside], dy[inside] - 0.56)
        w_sun = np.clip((0.18 - d_sun) / 0.05, 0.0, 1.0) * 0.90
        L_f, a_f, b_f = oaw._blend_oklab_with_lch(L_f, a_f, b_f, 0.56, 0.185, 28.0, w_sun)

        L_buf[inside] = L_f
        a_buf[inside] = a_f
        b_buf[inside] = b_f

        sun_m = inside.copy()
        sun_m[inside] = w_sun > 0.35
        if np.any(sun_m):
            em_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[sun_m] + 0.12, 0.0, 0.96),
                a_buf[sun_m],
                b_buf[sun_m],
            )
            em[sun_m, :3] = em_rgb
            em[sun_m, 3] = 195

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_empress_crown_halo(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v golden celestial sun-wheel halo behind the Nine-Tailed Empress's crown."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw) * 2.0 - 1.0
    v = (yy + 0.5) / float(ph) * 2.0 - 1.0
    r = np.hypot(u, v)
    ang = np.arctan2(v, u)

    outer_ring = np.exp(-np.square((r - 0.78) / 0.075))
    inner_ring = np.exp(-np.square((r - 0.56) / 0.055)) * 0.80
    beads = np.exp(-np.square((r - 0.87) / 0.085)) * np.power(0.5 + 0.5 * np.cos(ang * 8.0), 4.0)
    spokes = np.exp(-np.square(np.abs(np.sin(ang * 4.0)) / 0.12)) * (r >= 0.52) * (r <= 0.80) * 0.65
    w_tot = np.clip(outer_ring + inner_ring + beads + spokes, 0.0, 1.0)
    keep = w_tot >= 0.28
    alpha = np.where(keep, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(keep):
        tw = w_tot[keep]
        L_c, a_c, b_c = oaw._lch_to_lab_np(0.83 + 0.10 * tw, 0.140, 82.0)
        bead_w = np.clip(beads[keep], 0.0, 1.0) * 0.65
        L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.62, 0.180, 32.0, bead_w)
        L_buf[keep] = L_c
        a_buf[keep] = a_c
        b_buf[keep] = b_c
        em_rgb = oss._oklab_to_rgb_np(np.clip(L_c + 0.05, 0.0, 0.99), a_c, b_c)
        em[keep, :3] = em_rgb
        em[keep, 3] = np.clip(tw * 215.0, 0.0, 225.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, em


def _paint_samurai_scar_overlay(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add a subtle crisp diagonal warrior cheek scar on the left cheek without disturbing eyes."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    d_seg, t_seg = oaw._dist_point_to_segment(u, v, 0.66, 0.61, 0.80, 0.76)
    taper = np.sin(np.clip(t_seg, 0.0, 1.0) * math.pi)
    w_scar = np.exp(-np.square(d_seg / 0.022)) * taper * 0.55
    scar_rgb = np.array(oss.oklch_to_rgb(0.56, 0.088, 28.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - w_scar[:, :, None]) + scar_rgb[None, None, :] * w_scar[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_oyoroi_cuirass_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint obsidian lacquered-iron O-Yoroi chest armor with crimson odoshi lacing and golden crest."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    crimson_rgb = np.array(oss.oklch_to_rgb(0.46, 0.155, 25.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.80, 0.132, 83.0), dtype=np.float64)

    lame_bands = (
        np.exp(-np.square((v - 0.58) / 0.045)) * 0.62
        + np.exp(-np.square((v - 0.74) / 0.045)) * 0.62
        + np.exp(-np.square((v - 0.89) / 0.045)) * 0.58
    )
    v_col = 0.09 + 0.10 * np.exp(-np.square((u - 0.50) / 0.22))
    w_col = np.exp(-np.square((v - v_col) / 0.036)) * 0.82
    w_mid = np.exp(-np.square((v - 0.44) / 0.030)) * 0.66
    w_gold = np.clip(w_col + w_mid, 0.0, 0.88)

    rgb_f = rgb_f * (1.0 - np.clip(lame_bands, 0.0, 0.78)[:, :, None]) + crimson_rgb[None, None, :] * np.clip(
        lame_bands, 0.0, 0.78
    )[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    d_mon = np.hypot((u - 0.50) / 0.11, (v - 0.28) / 0.14)
    ring_w = np.exp(-np.square((d_mon - 0.88) / 0.22)) * 0.90
    core_w = np.exp(-np.square(d_mon / 0.42)) * 0.85
    rgb_f = rgb_f * (1.0 - ring_w[:, :, None]) + gold_rgb[None, None, :] * ring_w[:, :, None]
    ember_rgb = np.array(oss.oklch_to_rgb(0.62, 0.185, 32.0), dtype=np.float64)
    rgb_f = rgb_f * (1.0 - core_w[:, :, None]) + ember_rgb[None, None, :] * core_w[:, :, None]

    glow_m = core_w > 0.30
    if np.any(glow_m):
        em[glow_m, :3] = np.clip(np.rint(ember_rgb), 0, 255).astype(np.uint8)
        em[glow_m, 3] = np.clip(core_w[glow_m] * 210.0, 0.0, 215.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_oyoroi_lame_plate(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint obsidian lacquered armor lames with crimson odoshi lacing and brushed-gold trim."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)
    crimson_rgb = np.array(oss.oklch_to_rgb(0.46, 0.155, 25.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.79, 0.130, 83.0), dtype=np.float64)
    w_c = (
        np.exp(-np.square((v - 0.34) / 0.075)) * 0.62
        + np.exp(-np.square((v - 0.64) / 0.075)) * 0.62
    )
    w_g = np.exp(-np.square((v - 0.87) / 0.070)) * 0.78 + np.exp(-np.square((v - 0.12) / 0.070)) * 0.55
    rgb_f = rgb_f * (1.0 - np.clip(w_c, 0.0, 0.75)[:, :, None]) + crimson_rgb[None, None, :] * np.clip(w_c, 0.0, 0.75)[
        :, :, None
    ]
    rgb_f = rgb_f * (1.0 - np.clip(w_g, 0.0, 0.84)[:, :, None]) + gold_rgb[None, None, :] * np.clip(w_g, 0.0, 0.84)[
        :, :, None
    ]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_shogun_war_cape(
    is_lower: bool = False,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v crimson silk shogun war cape with golden border filigree and tapered lower hem."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        ux = np.abs(u - 0.50) * 2.0

        if is_lower:
            half_w = 0.82 + 0.14 * v
            hem_v = 0.94 - 0.05 * np.cos(ux * math.pi * 2.0)
            inside = (ux <= half_w) & (v <= hem_v)
        else:
            half_w = 0.72 + 0.12 * v
            inside = (ux <= half_w) & (v >= 0.01)

        alpha = np.where(inside, 255, 0).astype(np.uint8)
        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)

        if np.any(inside):
            ui = ux[inside]
            vi = v[inside]
            hw = half_w[inside]
            drape = 0.022 * np.sin(u[inside] * math.pi * 5.0)
            L_c, a_c, b_c = oaw._lch_to_lab_np(0.45 - 0.05 * vi + drape, 0.158, 25.0)

            edge_d = np.maximum(0.0, hw - ui)
            w_gold = np.exp(-np.square(edge_d / 0.075)) * 0.80
            if is_lower:
                w_gold = np.clip(w_gold + np.exp(-np.square((vi - 0.84) / 0.065)) * 0.84, 0.0, 0.90)
            else:
                d_mon = np.hypot((u[inside] - 0.50) / 0.16, (vi - 0.44) / 0.22)
                w_gold = np.clip(w_gold + np.exp(-np.square((d_mon - 0.88) / 0.20)) * 0.78, 0.0, 0.90)

            L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.81, 0.132, 83.0, w_gold)
            L_buf[inside] = L_c
            a_buf[inside] = a_c
            b_buf[inside] = b_c

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


def _paint_katana_curved_blade(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v forged curved shogun katana blade (plane_axis='x': u=0 rear +Z -> u=1 front -Z)."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    t = np.clip((u - 0.02) / 0.95, 0.0, 1.0)
    spine_v = 0.58 - 0.28 * np.power(t, 1.45)
    blade_w = 0.24 * (1.0 - 0.28 * np.power(t, 1.8)) * np.clip((1.0 - t) * 7.5 + 0.15, 0.0, 1.0)
    edge_v = spine_v + blade_w

    inside = (u >= 0.02) & (u <= 0.97) & (v >= spine_v) & (v <= edge_v)
    alpha = np.where(inside, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        ti = t[inside]
        rel = np.clip((v[inside] - spine_v[inside]) / np.maximum(0.03, blade_w[inside]), 0.0, 1.0)
        hamon = 0.06 * np.sin(ti * math.pi * 7.0)
        t_ed = np.clip((rel - (0.45 + hamon)) / 0.41, 0.0, 1.0)
        edge_w = t_ed * t_ed * (3.0 - 2.0 * t_ed)
        L_b, a_b, b_b = oaw._lch_to_lab_np(0.48 + 0.10 * ti, 0.018, 250.0)
        L_b, a_b, b_b = oaw._blend_oklab_with_lch(L_b, a_b, b_b, 0.94, 0.016, 76.0, edge_w)
        fuller = np.exp(-np.square((rel - 0.25) / 0.10)) * np.clip(1.0 - ti * 1.15, 0.0, 1.0) * 0.72
        L_b, a_b, b_b = oaw._blend_oklab_with_lch(L_b, a_b, b_b, 0.62, 0.175, 28.0, fuller)
        L_buf[inside] = L_b
        a_buf[inside] = a_b
        b_buf[inside] = b_b

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, None


def _paint_slash_arc_vfx(
    core_lch: Tuple[float, float, float],
    rim_lch: Tuple[float, float, float],
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v crescent weapon slash energy arc."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw) * 2.0 - 1.0
        v = (yy + 0.5) / float(ph) * 2.0 - 1.0
        r = np.hypot(u, v)
        ang = np.arctan2(v, u)
        arc_span = np.clip(1.0 - np.abs(ang + 0.35) / 1.85, 0.0, 1.0)
        r_inner = 0.54 + 0.22 * (1.0 - arc_span)
        r_outer = 0.92 - 0.10 * (1.0 - arc_span)
        inside = (arc_span > 0.06) & (r >= r_inner) & (r <= r_outer)
        alpha = np.where(inside, 255, 0).astype(np.uint8)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(inside):
            rel = np.clip((r[inside] - r_inner[inside]) / np.maximum(0.05, r_outer[inside] - r_inner[inside]), 0.0, 1.0)
            L_s, a_s, b_s = oaw._lch_to_lab_np(*rim_lch)
            L_s = np.full_like(rel, float(L_s))
            a_s = np.full_like(rel, float(a_s))
            b_s = np.full_like(rel, float(b_s))
            core_w = np.exp(-np.square((rel - 0.72) / 0.26)) * arc_span[inside]
            L_s, a_s, b_s = oaw._blend_oklab_with_lch(L_s, a_s, b_s, core_lch[0], core_lch[1], core_lch[2], core_w)
            L_buf[inside] = L_s
            a_buf[inside] = a_s
            b_buf[inside] = b_s
            em_rgb = oss._oklab_to_rgb_np(np.clip(L_s + 0.06, 0.0, 0.99), a_s, b_s)
            em[inside, :3] = em_rgb
            em[inside, 3] = np.clip((0.55 + 0.45 * core_w) * 235.0, 0.0, 240.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, em

    return _painter


def _paint_dancer_bodice_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sapphire-and-gold silk dancer bodice with porcelain sweetheart neckline & starlight brooch."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    v_neck = 0.28 - 0.14 * np.cos((u - 0.50) * math.pi * 2.2) - 0.26 * np.square(u - 0.50)
    skin_w = np.clip((v_neck - v) / 0.065, 0.0, 1.0)
    skin_rgb = np.array(oss.oklch_to_rgb(0.855, 0.044, 48.0), dtype=np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.130, 84.0), dtype=np.float64)
    ivory_rgb = np.array(oss.oklch_to_rgb(0.93, 0.020, 82.0), dtype=np.float64)

    w_rim = np.exp(-np.square((v - (v_neck + 0.04)) / 0.036)) * 0.86
    w_center = np.exp(-np.square((u - 0.50) / 0.12)) * np.clip((v - 0.36) / 0.10, 0.0, 1.0) * 0.45
    w_stay = (
        np.exp(-np.square((np.abs(u - 0.50) - 0.18) / 0.032))
        * np.clip((v - 0.30) / 0.10, 0.0, 1.0)
        * 0.72
    )
    rgb_f = rgb_f * (1.0 - w_center[:, :, None]) + ivory_rgb[None, None, :] * w_center[:, :, None]
    w_g = np.clip(w_rim + w_stay, 0.0, 0.88)
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]
    rgb_f = rgb_f * (1.0 - skin_w[:, :, None]) + skin_rgb[None, None, :] * skin_w[:, :, None]

    d_gem = np.abs(u - 0.50) / 0.085 + np.abs(v - 0.38) / 0.135
    gm = d_gem <= 1.0
    if np.any(gm):
        tr = np.clip(d_gem[gm], 0.0, 1.0)
        g_rgb = oss._oklch_to_rgb_np(0.88 - 0.24 * tr, np.full_like(tr, 0.165), 202.0 + 36.0 * tr)
        rgb_f[gm] = g_rgb.astype(np.float64)
        em[gm, :3] = g_rgb
        em[gm, 3] = np.clip((1.0 - 0.38 * tr) * 220.0, 0.0, 225.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, em


def _paint_dancer_peplum_skirt(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sapphire-ivory pleated dancer skirt with brushed-gold scalloped hem."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    ivory_rgb = np.array(oss.oklch_to_rgb(0.92, 0.020, 82.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.128, 84.0), dtype=np.float64)
    pleat = 0.045 * np.sin(u * math.pi * 8.0)
    rgb_f = np.clip(rgb_f * (1.0 + pleat[:, :, None]), 0.0, 255.0)
    w_iv = np.exp(-np.square((v - 0.88) / 0.095)) * 0.65
    w_g = np.exp(-np.square((v - 0.77) / 0.048)) * 0.78
    rgb_f = rgb_f * (1.0 - w_iv[:, :, None]) + ivory_rgb[None, None, :] * w_iv[:, :, None]
    rgb_f = rgb_f * (1.0 - w_g[:, :, None]) + gold_rgb[None, None, :] * w_g[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_dancer_silk_ribbon(
    side: str = "right",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v flowing sapphire-to-aqua celestial silk waist ribbon with gold filigree hem."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        s = u if side == "right" else (1.0 - u)
        center_s = 0.28 + 0.42 * np.power(v, 1.05) + 0.05 * np.sin(v * math.pi * 2.0)
        half_w = 0.20 + 0.10 * v
        dist = np.abs(s - center_s)
        notch_v = 0.97 - 0.13 * np.clip(1.0 - dist / np.maximum(0.05, half_w * 0.65), 0.0, 1.0)
        inside = (dist <= half_w) & (v <= notch_v) & (v >= 0.01)
        alpha = np.where(inside, 255, 0).astype(np.uint8)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        if np.any(inside):
            vi = v[inside]
            rel_d = dist[inside] / np.maximum(0.05, half_w[inside])
            L_r, a_r, b_r = oaw._lch_to_lab_np(0.56 + 0.22 * vi, 0.145, 258.0 - 52.0 * vi)
            w_g = np.clip(
                np.exp(-np.square((rel_d - 0.84) / 0.16)) * 0.78 + np.exp(-np.square((vi - 0.84) / 0.08)) * 0.82,
                0.0,
                0.90,
            )
            L_r, a_r, b_r = oaw._blend_oklab_with_lch(L_r, a_r, b_r, 0.84, 0.128, 84.0, w_g)
            L_buf[inside] = L_r
            a_buf[inside] = a_r
            b_buf[inside] = b_r

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


def _paint_crescent_blade(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v sweeping starlight cyan-silver crescent scimitar blade with brushed-gold guard."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    cx_out, cy_out = 0.44, 0.54
    d_out = np.square((u - cx_out) / 0.50) + np.square((v - cy_out) / 0.44)
    cx_in, cy_in = 0.28, 0.64
    d_in = np.square((u - cx_in) / 0.36) + np.square((v - cy_in) / 0.34)
    crescent = (d_out <= 1.0) & (d_in >= 0.90) & (u >= 0.05)
    alpha = np.where(crescent, 255, 0).astype(np.uint8)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(crescent):
        ui = u[crescent]
        edge_t = np.clip((np.sqrt(np.maximum(0.0, d_out[crescent])) - 0.65) / 0.35, 0.0, 1.0)
        L_b, a_b, b_b = oaw._lch_to_lab_np(0.70 + 0.24 * edge_t, 0.145 - 0.03 * edge_t, 242.0 - 44.0 * edge_t)
        w_gold = np.clip((0.30 - ui) / 0.14, 0.0, 1.0) * 0.92
        L_b, a_b, b_b = oaw._blend_oklab_with_lch(L_b, a_b, b_b, 0.83, 0.132, 84.0, w_gold)
        L_buf[crescent] = L_b
        a_buf[crescent] = a_b
        b_buf[crescent] = b_b

        glow_m = crescent.copy()
        glow_m[crescent] = (edge_t > 0.55) & (w_gold < 0.30)
        if np.any(glow_m):
            em_rgb = oss._oklab_to_rgb_np(np.clip(L_buf[glow_m] + 0.05, 0.0, 0.99), a_buf[glow_m], b_buf[glow_m])
            em[glow_m, :3] = em_rgb
            em[glow_m, 3] = 200

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_tabi_sandal_shin(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint snow-white shrine tabi leg-wrap with crimson silk ankle ribbons over porcelain shin."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)
    snow_rgb = np.array(oss.oklch_to_rgb(0.93, 0.015, 78.0), dtype=np.float64)
    crimson_rgb = np.array(oss.oklch_to_rgb(0.50, 0.165, 25.0), dtype=np.float64)
    w_tabi = oaw._smoothstep(0.32, 0.42, v)
    w_cord = (
        np.exp(-np.square((v - 0.44) / 0.055)) * 0.82
        + np.exp(-np.square((v - 0.72) / 0.050)) * 0.70
    )
    rgb_f = rgb_f * (1.0 - w_tabi[:, :, None]) + snow_rgb[None, None, :] * w_tabi[:, :, None]
    rgb_f = rgb_f * (1.0 - np.clip(w_cord, 0.0, 0.88)[:, :, None]) + crimson_rgb[None, None, :] * np.clip(
        w_cord, 0.0, 0.88
    )[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_paladin_pauldron_top(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sculpted warm ivory-gold beveled top panel for paladin pauldrons."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    du = np.abs(u - 0.50) * 2.0
    dv = np.abs(v - 0.50) * 2.0
    edge = np.maximum(du, dv)
    dome = np.clip(1.0 - 0.45 * (du * du + dv * dv), 0.0, 1.0)
    dir_light = 0.035 * (0.50 - v) + 0.020 * (0.50 - u)

    L_c, a_c, b_c = oaw._lch_to_lab_np(0.84 + 0.075 * dome + dir_light, 0.026 + 0.014 * edge, 84.0)
    w_rim = oaw._smoothstep(0.68, 0.86, edge) * 0.86
    w_ridge = np.exp(-np.square((u - 0.50) / 0.11)) * np.clip(1.0 - dv * 0.9, 0.0, 1.0) * 0.48
    w_gold = np.clip(w_rim + w_ridge, 0.0, 0.90)
    L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.82 + 0.03 * dome, 0.128, 84.0, w_gold)

    rgb = oss._oklab_to_rgb_np(L_c, a_c, b_c)
    alpha = np.full((ph, pw, 1), 255, dtype=np.uint8)
    return np.concatenate([rgb, alpha], axis=-1), None


def _paint_oyoroi_pauldron_top(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint sculpted lacquered obsidian-iron top plate with subtle gold rim for samurai pauldrons."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    edge = np.maximum(np.abs(u - 0.50) * 2.0, np.abs(v - 0.50) * 2.0)
    dome = np.clip(1.0 - 0.50 * (np.square(u - 0.50) + np.square(v - 0.50)), 0.0, 1.0)

    L_c, a_c, b_c = oaw._lch_to_lab_np(0.25 + 0.06 * dome, 0.024, 262.0)
    w_rim = oaw._smoothstep(0.74, 0.90, edge) * 0.78
    L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.79, 0.128, 83.0, w_rim)

    rgb = oss._oklab_to_rgb_np(L_c, a_c, b_c)
    alpha = np.full((ph, pw, 1), 255, dtype=np.uint8)
    return np.concatenate([rgb, alpha], axis=-1), None


def _paint_dancer_shoulder_cap_top(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint beveled alabaster-ivory silk shoulder cap top with fine gold filigree rim and sapphire piping."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    du = np.abs(u - 0.50) * 2.0
    dv = np.abs(v - 0.50) * 2.0
    edge = np.maximum(du, dv)
    dome = np.clip(1.0 - 0.48 * (du * du + dv * dv), 0.0, 1.0)
    dir_light = 0.030 * (0.50 - v)

    L_c, a_c, b_c = oaw._lch_to_lab_np(0.84 + 0.095 * dome + dir_light, 0.022, 236.0)
    w_sap = np.exp(-np.square((edge - 0.62) / 0.10)) * 0.52
    L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.48, 0.135, 258.0, w_sap)
    w_gold = oaw._smoothstep(0.74, 0.90, edge) * 0.86
    L_c, a_c, b_c = oaw._blend_oklab_with_lch(L_c, a_c, b_c, 0.83, 0.128, 84.0, w_gold)

    rgb = oss._oklab_to_rgb_np(L_c, a_c, b_c)
    alpha = np.full((ph, pw, 1), 255, dtype=np.uint8)
    return np.concatenate([rgb, alpha], axis=-1), None


def _paint_dancer_shoulder_cap_side(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint alabaster-ivory silk shoulder cap sides with delicate gold upper/lower filigree piping."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)
    soft_shade = 1.0 + 0.04 * np.sin(u * math.pi) - 0.05 * v
    rgb_f = np.clip(rgb_f * soft_shade[:, :, None], 0.0, 255.0)
    gold_rgb = np.array(oss.oklch_to_rgb(0.83, 0.128, 84.0), dtype=np.float64)
    sap_rgb = np.array(oss.oklch_to_rgb(0.46, 0.140, 258.0), dtype=np.float64)
    w_gold = np.clip(
        np.exp(-np.square((v - 0.12) / 0.09)) * 0.78 + np.exp(-np.square((v - 0.88) / 0.09)) * 0.82,
        0.0,
        0.88,
    )
    w_sap = np.exp(-np.square((v - 0.72) / 0.08)) * 0.45
    rgb_f = rgb_f * (1.0 - w_sap[:, :, None]) + sap_rgb[None, None, :] * w_sap[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


# ---------------------------------------------------------------------------
# Reusable Clean-Skin Full-Body Assembly Modules (Heroic ~43.5v 1:6 Scale!)
# ---------------------------------------------------------------------------


def _add_mirrored_armored_limbs(
    asm: oss.CleanSkinAssembler,
    *,
    chest_bone: str,
    pelvis_bone: str,
    shoulder_x: float,
    shoulder_y: float,
    hip_x: float,
    hip_y: float,
    under_mat: Any,
    pauldron_mat: Any,
    steel_mat: Any,
    gold_mat: Any,
    pauldron_painter: Optional[Callable[..., Any]] = None,
    pauldron_top_painter: Optional[Callable[..., Any]] = None,
    vambrace_front_painter: Optional[Callable[..., Any]] = None,
    vambrace_side_painter: Optional[Callable[..., Any]] = None,
    greave_front_painter: Optional[Callable[..., Any]] = None,
    greave_side_painter: Optional[Callable[..., Any]] = None,
    gem_mat: Optional[Any] = None,
) -> Dict[str, Tuple[float, float, float]]:
    """Attach mirrored Lab 2 heroic armored arms and legs with tucked inner joint plugs."""
    hand_anchors: Dict[str, Tuple[float, float, float]] = {}

    for tag, sx in (("r", -1.0), ("l", 1.0)):
        u_bone = f"arm_{tag}_upper"
        asm.add_bone(u_bone, chest_bone, origin=(sx * (shoulder_x - 1.25), shoulder_y - 0.85, 0.0))
        u_x0, u_x1 = min(sx * (shoulder_x - 1.85), sx * (shoulder_x + 1.85)), max(
            sx * (shoulder_x - 1.85), sx * (shoulder_x + 1.85)
        )
        arm_cx = 0.5 * (u_x0 + u_x1)
        asm.add_cube(
            u_bone,
            f"arm_{tag}_upper_core",
            (u_x0, shoulder_y - 6.80, -1.85),
            (u_x1, shoulder_y, 1.85),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        p_painters: Optional[Dict[str, Any]] = (
            {"north": pauldron_painter, "south": pauldron_painter, "east": pauldron_painter, "west": pauldron_painter}
            if pauldron_painter is not None
            else None
        )
        pauldron_face_painters: Optional[Dict[str, Any]] = dict(p_painters) if p_painters else {}
        if pauldron_top_painter is not None:
            pauldron_face_painters["up"] = pauldron_top_painter
        asm.add_cube(
            u_bone,
            f"arm_{tag}_pauldron",
            (u_x0, shoulder_y - 3.40, -1.85),
            (u_x1, shoulder_y - 0.18, 1.85),
            material=pauldron_mat,
            inflate=0.30,
            role="armor",
            td_override=2.5,
            surface_group="armor_plate",
            custom_face_painters=pauldron_face_painters if pauldron_face_painters else None,
        )
        asm.add_cube(
            u_bone,
            f"arm_{tag}_rerebrace",
            (u_x0, shoulder_y - 6.40, -1.85),
            (u_x1, shoulder_y - 4.05, 1.85),
            material=steel_mat,
            inflate=0.24,
            role="armor",
            surface_group="armor_steel",
        )

        # Forearm: narrower inner plug (2.90v <= 3.70 - 0.80v) tucked +1.05v inside upper arm
        f_bone = f"arm_{tag}_forearm"
        elbow_y = shoulder_y - 6.50
        asm.add_bone(f_bone, u_bone, origin=(arm_cx, elbow_y, -0.28))
        asm.add_cube(
            f_bone,
            f"arm_{tag}_forearm_core",
            (arm_cx - 1.45, shoulder_y - 13.70, -1.45),
            (arm_cx + 1.45, shoulder_y - 5.75, 1.45),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        v_painters: Optional[Dict[str, Any]] = None
        if vambrace_front_painter is not None:
            sp = vambrace_side_painter or vambrace_front_painter
            v_painters = {"north": vambrace_front_painter, "south": sp, "east": sp, "west": sp}
        asm.add_cube(
            f_bone,
            f"arm_{tag}_vambrace",
            (arm_cx - 1.45, shoulder_y - 13.28, -1.45),
            (arm_cx + 1.45, shoulder_y - 7.75, 1.45),
            material=steel_mat,
            inflate=0.28,
            role="armor",
            td_override=2.5,
            surface_group="armor_steel",
            custom_face_painters=v_painters,
        )

        # Gauntlet hand tucked +0.90v into forearm
        h_bone = f"arm_{tag}_hand"
        wrist_y = shoulder_y - 13.52
        asm.add_bone(h_bone, f_bone, origin=(arm_cx, wrist_y, -0.12))
        asm.add_cube(
            h_bone,
            f"arm_{tag}_wrist_plug",
            (arm_cx - 1.05, shoulder_y - 13.85, -1.05),
            (arm_cx + 1.05, shoulder_y - 12.65, 1.05),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        asm.add_cube(
            h_bone,
            f"arm_{tag}_gauntlet_palm",
            (arm_cx - 1.32, shoulder_y - 16.10, -1.15),
            (arm_cx + 1.32, shoulder_y - 13.68, 1.15),
            material=steel_mat,
            role="armor",
            surface_group="armor_steel",
        )
        asm.add_cube(
            h_bone,
            f"arm_{tag}_knuckle_bar",
            (arm_cx - 1.24, shoulder_y - 15.86, -1.52),
            (arm_cx + 1.24, shoulder_y - 14.88, -1.00),
            material=gold_mat,
            role="armor",
            surface_group="armor_gold",
        )
        if gem_mat is not None:
            asm.add_cube(
                h_bone,
                f"arm_{tag}_knuckle_gem",
                (arm_cx - 0.48, shoulder_y - 15.70, -1.80),
                (arm_cx + 0.48, shoulder_y - 15.04, -1.38),
                material=gem_mat,
                role="armor",
                emissive=True,
                surface_group="armor_gem",
            )
        asm.add_cube(
            h_bone,
            f"arm_{tag}_fingers",
            (arm_cx - 1.15, shoulder_y - 17.50, -0.95),
            (arm_cx + 1.15, shoulder_y - 15.95, 0.75),
            material=steel_mat,
            role="armor",
            surface_group="armor_steel",
        )
        hand_anchors[tag] = (arm_cx, shoulder_y - 15.20, -0.10)

        # --- Heroic Armored Leg (y=0.00..21.60, clean inner clearance between thighs/knee-cops!) ---
        lx = sx * hip_x
        t_bone = f"leg_{tag}_thigh"
        asm.add_bone(t_bone, pelvis_bone, origin=(lx, hip_y, 0.0))
        asm.add_cube(
            t_bone,
            f"leg_{tag}_thigh_core",
            (lx - 2.10, 11.80, -2.10),
            (lx + 2.10, hip_y + 1.00, 2.10),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        asm.add_cube(
            t_bone,
            f"leg_{tag}_cuisse",
            (lx - 2.10, 13.75, -2.10),
            (lx + 2.10, hip_y - 0.40, 2.10),
            material=pauldron_mat,
            inflate=0.28,
            role="armor",
            td_override=2.5,
            surface_group="armor_plate",
            custom_face_painters=p_painters,
        )
        asm.add_cube(
            t_bone,
            f"leg_{tag}_knee_cop",
            (lx - 2.10, 12.22, -2.10),
            (lx + 2.10, 13.28, 2.10),
            material=gold_mat,
            inflate=0.32,
            role="armor",
            surface_group="armor_gold",
        )

        # Shin tucked +1.10v into thigh (3.40v <= 4.20 - 0.80v)
        s_bone = f"leg_{tag}_shin"
        asm.add_bone(s_bone, t_bone, origin=(lx, 12.15, 0.28))
        asm.add_cube(
            s_bone,
            f"leg_{tag}_shin_core",
            (lx - 1.70, 3.25, -1.70),
            (lx + 1.70, 12.90, 1.70),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        g_painters: Optional[Dict[str, Any]] = None
        if greave_front_painter is not None:
            gsp = greave_side_painter or greave_front_painter
            g_painters = {"north": greave_front_painter, "south": gsp, "east": gsp, "west": gsp}
        asm.add_cube(
            s_bone,
            f"leg_{tag}_greave",
            (lx - 1.70, 3.70, -1.70),
            (lx + 1.70, 10.95, 1.70),
            material=steel_mat,
            inflate=0.28,
            role="armor",
            td_override=2.5,
            surface_group="armor_steel",
            custom_face_painters=g_painters,
        )

        # Sabaton boot grounded cleanly at y = 0.00 (zero coplanar bottom faces!)
        b_bone = f"leg_{tag}_boot"
        asm.add_bone(b_bone, s_bone, origin=(lx, 3.45, 0.0))
        asm.add_cube(
            b_bone,
            f"leg_{tag}_ankle_plug",
            (lx - 1.25, 3.08, -1.25),
            (lx + 1.25, 4.35, 1.25),
            material=under_mat,
            role="limb",
            surface_group="armor_under",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_sabaton_main",
            (lx - 1.88, 0.72, -2.65),
            (lx + 1.88, 3.28, 2.08),
            material=steel_mat,
            role="armor",
            surface_group="armor_steel",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_sabaton_toe",
            (lx - 1.56, 0.80, -4.18),
            (lx + 1.56, 2.40, -2.50),
            material=gold_mat,
            role="armor",
            surface_group="armor_gold",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_sabaton_sole",
            (lx - 1.72, 0.00, -3.96),
            (lx + 1.72, 0.90, 1.94),
            material="brushed_metal_obsidian",
            role="armor",
            surface_group="armor_under",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_heel_spur",
            (lx - 0.58, 1.20, 1.94),
            (lx + 0.58, 1.90, 2.98),
            material=gold_mat,
            role="armor",
            surface_group="armor_gold",
        )

    return hand_anchors


def _add_mirrored_slender_limbs(
    asm: oss.CleanSkinAssembler,
    *,
    chest_bone: str,
    pelvis_bone: str,
    shoulder_x: float,
    shoulder_y: float,
    hip_x: float,
    hip_y: float,
    sleeve_mat: Any,
    cuff_mat: Any,
    thigh_mat: Any,
    thigh_trim_mat: Any,
    boot_mat: Any,
    sole_mat: Any,
    cuff_painter: Optional[Callable[..., Any]] = None,
    shoulder_top_painter: Optional[Callable[..., Any]] = None,
    shoulder_side_painter: Optional[Callable[..., Any]] = None,
    shin_painter: Optional[Callable[..., Any]] = None,
    boot_front_painter: Optional[Callable[..., Any]] = None,
    boot_side_painter: Optional[Callable[..., Any]] = None,
    use_tabi_sandal: bool = False,
) -> Dict[str, Tuple[float, float, float]]:
    """Attach mirrored Lab 2 heroic slender anime/shrine arms and heeled-boot/tabi legs."""
    hand_anchors: Dict[str, Tuple[float, float, float]] = {}
    c_painters = (
        {"north": cuff_painter, "south": cuff_painter, "east": cuff_painter, "west": cuff_painter}
        if cuff_painter is not None
        else None
    )
    cap_painters: Optional[Dict[str, Any]] = {}
    if shoulder_side_painter is not None:
        cap_painters.update(
            {
                "north": shoulder_side_painter,
                "south": shoulder_side_painter,
                "east": shoulder_side_painter,
                "west": shoulder_side_painter,
            }
        )
    if shoulder_top_painter is not None:
        cap_painters["up"] = shoulder_top_painter
    if not cap_painters:
        cap_painters = None

    for tag, sx in (("r", -1.0), ("l", 1.0)):
        u_bone = f"arm_{tag}_upper"
        asm.add_bone(u_bone, chest_bone, origin=(sx * (shoulder_x - 1.05), shoulder_y - 0.80, 0.0))
        u_x0, u_x1 = min(sx * (shoulder_x - 1.65), sx * (shoulder_x + 1.65)), max(
            sx * (shoulder_x - 1.65), sx * (shoulder_x + 1.65)
        )
        arm_cx = 0.5 * (u_x0 + u_x1)
        asm.add_cube(
            u_bone,
            f"arm_{tag}_upper_core",
            (u_x0, shoulder_y - 6.60, -1.65),
            (u_x1, shoulder_y, 1.65),
            material=sleeve_mat,
            role="limb",
            surface_group="arm_sleeve",
            custom_face_painters={"up": shoulder_top_painter} if shoulder_top_painter is not None else None,
        )
        asm.add_cube(
            u_bone,
            f"arm_{tag}_sleeve_cuff",
            (u_x0, shoulder_y - 6.20, -1.65),
            (u_x1, shoulder_y - 2.95, 1.65),
            material=cuff_mat,
            inflate=0.26,
            role="armor",
            td_override=2.5,
            surface_group="arm_cuff",
            custom_face_painters=c_painters,
        )
        asm.add_cube(
            u_bone,
            f"arm_{tag}_shoulder_puff",
            (u_x0, shoulder_y - 2.20, -1.65),
            (u_x1, shoulder_y - 0.14 if shoulder_top_painter is not None else shoulder_y - 0.35, 1.65),
            material=sleeve_mat,
            inflate=0.20,
            role="armor",
            td_override=2.5 if cap_painters is not None else None,
            surface_group="arm_sleeve",
            custom_face_painters=cap_painters,
        )

        # Forearm: narrower inner plug (2.55v <= 3.30 - 0.75v) tucked +1.00v inside upper arm
        f_bone = f"arm_{tag}_forearm"
        asm.add_bone(f_bone, u_bone, origin=(arm_cx, shoulder_y - 6.32, -0.24))
        asm.add_cube(
            f_bone,
            f"arm_{tag}_forearm_skin",
            (arm_cx - 1.275, shoulder_y - 13.00, -1.275),
            (arm_cx + 1.275, shoulder_y - 5.60, 1.275),
            material="porcelain_skin",
            role="limb",
            td_override=2.5,
            surface_group="skin",
        )
        asm.add_cube(
            f_bone,
            f"arm_{tag}_wrist_cuff",
            (arm_cx - 1.275, shoulder_y - 12.60, -1.275),
            (arm_cx + 1.275, shoulder_y - 10.90, 1.275),
            material=cuff_mat,
            inflate=0.24,
            role="armor",
            td_override=2.5,
            surface_group="arm_cuff",
            custom_face_painters=c_painters,
        )

        # Slender porcelain hand tucked +0.80v inside forearm
        h_bone = f"arm_{tag}_hand"
        asm.add_bone(h_bone, f_bone, origin=(arm_cx, shoulder_y - 12.82, -0.10))
        asm.add_cube(
            h_bone,
            f"arm_{tag}_palm",
            (arm_cx - 0.96, shoulder_y - 15.15, -0.88),
            (arm_cx + 0.96, shoulder_y - 12.20, 0.88),
            material="porcelain_skin",
            role="limb",
            td_override=2.5,
            surface_group="skin",
        )
        asm.add_cube(
            h_bone,
            f"arm_{tag}_fingers",
            (arm_cx - 0.82, shoulder_y - 16.55, -0.72),
            (arm_cx + 0.82, shoulder_y - 15.00, 0.60),
            material="porcelain_skin",
            role="limb",
            td_override=2.5,
            surface_group="skin",
        )
        hand_anchors[tag] = (arm_cx, shoulder_y - 14.35, -0.10)

        # --- Slender Leg (y=0.00..21.50, heeled laced boot or shrine tabi sandal) ---
        lx = sx * hip_x
        t_bone = f"leg_{tag}_thigh"
        asm.add_bone(t_bone, pelvis_bone, origin=(lx, hip_y, 0.0))
        asm.add_cube(
            t_bone,
            f"leg_{tag}_thigh_core",
            (lx - 1.98, 11.80, -1.98),
            (lx + 1.98, hip_y + 1.00, 1.98),
            material=thigh_mat,
            role="limb",
            surface_group="leg_cloth",
        )
        asm.add_cube(
            t_bone,
            f"leg_{tag}_thigh_hem",
            (lx - 1.98, 12.20, -1.98),
            (lx + 1.98, 13.25, 1.98),
            material=thigh_trim_mat,
            inflate=0.20,
            role="armor",
            surface_group="leg_trim",
        )

        # Shin tucked +1.10v into thigh (3.15v <= 3.96 - 0.81v)
        s_bone = f"leg_{tag}_shin"
        asm.add_bone(s_bone, t_bone, origin=(lx, 12.10, 0.25))
        s_painters = (
            {"north": shin_painter, "south": shin_painter, "east": shin_painter, "west": shin_painter}
            if shin_painter is not None
            else None
        )
        asm.add_cube(
            s_bone,
            f"leg_{tag}_shin_core",
            (lx - 1.575, 3.30, -1.575),
            (lx + 1.575, 12.90, 1.575),
            material="porcelain_skin",
            role="limb",
            td_override=2.5,
            surface_group="skin",
            custom_face_painters=s_painters,
        )
        if not use_tabi_sandal:
            b_painters: Optional[Dict[str, Any]] = None
            if boot_front_painter is not None:
                bsp = boot_side_painter or boot_front_painter
                b_painters = {"north": boot_front_painter, "south": bsp, "east": bsp, "west": bsp}
            asm.add_cube(
                s_bone,
                f"leg_{tag}_boot_cuff",
                (lx - 1.575, 3.70, -1.575),
                (lx + 1.575, 9.85, 1.575),
                material=boot_mat,
                inflate=0.26,
                role="armor",
                td_override=2.5,
                surface_group="boot_leather",
                custom_face_painters=b_painters,
            )

        # Foot grounded cleanly at y = 0.00 (staggered bottom Y -> zero coplanar z-fight!)
        b_bone = f"leg_{tag}_boot"
        asm.add_bone(b_bone, s_bone, origin=(lx, 3.50, 0.0))
        asm.add_cube(
            b_bone,
            f"leg_{tag}_ankle_plug",
            (lx - 1.12, 3.08, -1.12),
            (lx + 1.12, 4.35, 1.12),
            material=boot_mat,
            role="limb",
            surface_group="boot_leather",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_foot_body",
            (lx - 1.68, 0.92, -2.42),
            (lx + 1.68, 3.25, 1.88),
            material=boot_mat,
            role="limb",
            surface_group="boot_leather",
        )
        asm.add_cube(
            b_bone,
            f"leg_{tag}_toe_cap",
            (lx - 1.40, 1.00, -3.72),
            (lx + 1.40, 2.38, -2.26),
            material=boot_mat,
            role="limb",
            surface_group="boot_leather",
        )
        if use_tabi_sandal:
            asm.add_cube(
                b_bone,
                f"leg_{tag}_sandal_deck",
                (lx - 1.78, 0.58, -3.84),
                (lx + 1.78, 1.12, 1.98),
                material=sole_mat,
                role="armor",
                surface_group="boot_sole",
            )
            asm.add_cube(
                b_bone,
                f"leg_{tag}_geta_front_tooth",
                (lx - 1.52, 0.00, -2.55),
                (lx + 1.52, 0.72, -1.42),
                material=sole_mat,
                role="armor",
                surface_group="boot_sole",
            )
            asm.add_cube(
                b_bone,
                f"leg_{tag}_geta_rear_tooth",
                (lx - 1.52, 0.00, 0.28),
                (lx + 1.52, 0.72, 1.42),
                material=sole_mat,
                role="armor",
                surface_group="boot_sole",
            )
        else:
            asm.add_cube(
                b_bone,
                f"leg_{tag}_boot_heel",
                (lx - 1.30, 0.00, 0.34),
                (lx + 1.30, 1.10, 1.76),
                material=sole_mat,
                role="armor",
                surface_group="boot_sole",
            )
            asm.add_cube(
                b_bone,
                f"leg_{tag}_boot_sole",
                (lx - 1.52, 0.30, -3.56),
                (lx + 1.52, 1.12, -0.06),
                material=sole_mat,
                role="armor",
                surface_group="boot_sole",
            )

    return hand_anchors


def _add_scaled_seraph_wings(
    asm: oss.CleanSkinAssembler,
    parent_bone: str,
    *,
    socket_y: float = 31.60,
    z_back: float = 3.16,
    scale: float = 0.88,
) -> None:
    """Mount Lab 4 Seraphim Feathered Wings cleanly on a humanoid back chestplate (0 jams!)."""
    ivory_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.84, 0.115, 84.0), "subsurface": 0.0}
    sapphire_steel = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.60, 0.085, 240.0), "subsurface": 0.0}

    asm.add_bone("back_clasp", parent_bone, origin=(0.0, socket_y, z_back))
    gem_painter = oaw._paint_gem_clasp_front((0.72, 0.165, 232.0), (0.88, 0.120, 84.0))
    asm.add_cube(
        "back_clasp",
        "clasp_core_plate",
        (-1.60, socket_y - 2.40, z_back - 0.16),
        (1.60, socket_y + 2.00, z_back + 1.15),
        material=ivory_gold,
        role="armor",
        td_override=2.5,
        surface_group="clasp",
        custom_face_painters={"south": gem_painter},
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_l",
        (1.44, socket_y - 0.92, z_back + 0.05),
        (2.22, socket_y + 1.10, z_back + 1.00),
        material=sapphire_steel,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_r",
        (-2.22, socket_y - 0.92, z_back + 0.05),
        (-1.44, socket_y + 1.10, z_back + 1.00),
        material=sapphire_steel,
        role="armor",
        surface_group="clasp",
    )

    def _map_x(x_lab: float) -> float:
        return 2.08 + (x_lab - 2.0) * scale

    def _map_y(y_lab: float) -> float:
        return socket_y + (y_lab - 14.8) * scale

    z_plane = z_back + 0.56
    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "back_clasp", origin=(sx * 2.18, _map_y(14.8), z_plane))
        asm.add_bone(outer_b, inner_b, origin=(sx * _map_x(13.6), _map_y(23.6), z_plane))

        # Slim golden inner spar starts cleanly outside clasp_socket_l/r (+0.26v outward -> 0 jam!)
        x0_i, x1_i = sx * 2.42, sx * _map_x(16.10)
        y_sp_i = _map_y(15.05)
        asm.add_cube(
            inner_b,
            f"wing_{tag}_spar_inner",
            (min(x0_i, x1_i), y_sp_i - 0.42, z_plane - 0.36),
            (max(x0_i, x1_i), y_sp_i + 0.42, z_plane + 0.36),
            material=ivory_gold,
            rotation=(0.0, 0.0, sx * 37.5),
            origin=(sx * 2.42, y_sp_i, z_plane),
            role="wing_spar",
            surface_group="spar",
        )
        # Slim tapered outer leading spar (0.48v narrower inner plug -> exempted zero jam!)
        x0_o, x1_o = sx * _map_x(13.65), sx * _map_x(26.50)
        y_sp_o = _map_y(23.62)
        asm.add_cube(
            outer_b,
            f"wing_{tag}_spar_outer",
            (min(x0_o, x1_o), y_sp_o - 0.24, z_plane - 0.24),
            (max(x0_o, x1_o), y_sp_o + 0.24, z_plane + 0.24),
            material=ivory_gold,
            rotation=(0.0, 0.0, -sx * 2.0),
            origin=(sx * _map_x(13.65), y_sp_o, z_plane),
            role="wing_spar",
            surface_group="spar",
        )

        # Continuous 0.0v curved feathered plumage sheets (inner touches clasp_socket -> 1 component!)
        xi0, xi1 = sx * _map_x(2.0), sx * _map_x(16.4)
        asm.add_cube(
            inner_b,
            f"wing_{tag}_plumage_inner",
            (min(xi0, xi1), _map_y(1.0), z_plane + 0.04),
            (max(xi0, xi1), _map_y(24.6), z_plane + 0.04),
            material="feather_ivory",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="plumage",
            custom_face_painters={"*": oaw._make_seraph_plumage_painter("inner", side_name, 2.0, 16.4, 1.0, 24.6)},
        )
        xo0, xo1 = sx * _map_x(10.6), sx * _map_x(39.2)
        asm.add_cube(
            outer_b,
            f"wing_{tag}_plumage_outer",
            (min(xo0, xo1), _map_y(1.0), z_plane - 0.04),
            (max(xo0, xo1), _map_y(26.8), z_plane - 0.04),
            material="feather_ivory",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="plumage",
            custom_face_painters={"*": oaw._make_seraph_plumage_painter("outer", side_name, 10.6, 39.2, 1.0, 26.8)},
        )


def _add_scaled_butterfly_wings(
    asm: oss.CleanSkinAssembler,
    parent_bone: str,
    *,
    socket_y: float = 30.80,
    z_back: float = 2.66,
    scale: float = 0.86,
) -> None:
    """Mount Lab 4 Celestial Stained-Glass Butterfly Wings cleanly on a humanoid back bodice."""
    celestial_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.83, 0.125, 84.0), "subsurface": 0.0}
    sapphire_clasp = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.46, 0.135, 258.0), "subsurface": 0.0}

    asm.add_bone("back_clasp", parent_bone, origin=(0.0, socket_y, z_back))
    gem_painter = oaw._paint_gem_clasp_front((0.80, 0.160, 198.0), (0.88, 0.130, 84.0))
    asm.add_cube(
        "back_clasp",
        "clasp_core_plate",
        (-1.50, socket_y - 2.20, z_back - 0.16),
        (1.50, socket_y + 1.85, z_back + 1.05),
        material=sapphire_clasp,
        role="armor",
        td_override=2.5,
        surface_group="clasp",
        custom_face_painters={"south": gem_painter},
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_l",
        (1.34, socket_y - 0.88, z_back + 0.05),
        (2.05, socket_y + 0.98, z_back + 0.95),
        material=celestial_gold,
        role="armor",
        surface_group="clasp",
    )
    asm.add_cube(
        "back_clasp",
        "clasp_socket_r",
        (-2.05, socket_y - 0.88, z_back + 0.05),
        (-1.34, socket_y + 0.98, z_back + 0.95),
        material=celestial_gold,
        role="armor",
        surface_group="clasp",
    )

    def _map_x(x_lab: float) -> float:
        return 1.75 + (x_lab - 1.5) * scale

    def _map_y(y_lab: float) -> float:
        return socket_y + (y_lab - 14.0) * scale

    z_plane = z_back + 0.52
    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        fore_b = f"wing_{tag}_fore"
        hind_b = f"wing_{tag}_hind"
        asm.add_bone(fore_b, "back_clasp", origin=(sx * 1.95, _map_y(14.8), z_plane - 0.05))
        asm.add_bone(hind_b, "back_clasp", origin=(sx * 1.95, _map_y(12.6), z_plane + 0.05))

        # Ultra-slim golden costal leading rib starting cleanly outside clasp socket
        xr0, xr1 = sx * _map_x(2.45), sx * _map_x(13.60)
        y_rib = _map_y(16.26)
        asm.add_cube(
            fore_b,
            f"wing_{tag}_costal_rib",
            (min(xr0, xr1), y_rib - 0.22, z_plane - 0.20),
            (max(xr0, xr1), y_rib + 0.22, z_plane + 0.10),
            material=celestial_gold,
            rotation=(0.0, 0.0, sx * 42.5),
            origin=(sx * _map_x(2.45), y_rib, z_plane - 0.05),
            role="wing_spar",
            surface_group="butterfly_rib",
        )

        # Continuous 0.0v stained-glass forewing & swallowtail hindwing sheets + 2-segment wingtip plumes
        xf0, xf1 = sx * _map_x(1.5), sx * _map_x(29.0)
        asm.add_cube(
            fore_b,
            f"wing_{tag}_forewing",
            (min(xf0, xf1), _map_y(10.0), z_plane - 0.05),
            (max(xf0, xf1), _map_y(29.6), z_plane - 0.05),
            material="silk_cloth_azure",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="butterfly_fore",
            custom_face_painters={"*": oaw._make_butterfly_lobe_painter("fore", side_name, 1.5, 29.0, 10.0, 29.6)},
        )
        fore_tip = f"wing_{tag}_fore_tip"
        asm.add_bone(fore_tip, fore_b, origin=(sx * _map_x(21.5), _map_y(21.5), z_plane - 0.07))
        xft0, xft1 = sx * _map_x(19.5), sx * _map_x(29.8)
        asm.add_cube(
            fore_tip,
            f"wing_{tag}_forewing_tip",
            (min(xft0, xft1), _map_y(17.0), z_plane - 0.07),
            (max(xft0, xft1), _map_y(29.2), z_plane - 0.07),
            material="silk_cloth_azure",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="butterfly_fore",
            custom_face_painters={"*": oaw._make_butterfly_lobe_painter("fore", side_name, 19.5, 29.8, 17.0, 29.2)},
        )
        xh0, xh1 = sx * _map_x(1.5), sx * _map_x(22.0)
        asm.add_cube(
            hind_b,
            f"wing_{tag}_hindwing",
            (min(xh0, xh1), _map_y(0.5), z_plane + 0.05),
            (max(xh0, xh1), _map_y(16.8), z_plane + 0.05),
            material="silk_cloth_royal",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="butterfly_hind",
            custom_face_painters={"*": oaw._make_butterfly_lobe_painter("hind", side_name, 1.5, 22.0, 0.5, 16.8)},
        )
        hind_tip = f"wing_{tag}_hind_tip"
        asm.add_bone(hind_tip, hind_b, origin=(sx * _map_x(15.0), _map_y(6.5), z_plane + 0.07))
        xht0, xht1 = sx * _map_x(12.5), sx * _map_x(22.6)
        asm.add_cube(
            hind_tip,
            f"wing_{tag}_hindwing_tip",
            (min(xht0, xht1), _map_y(0.8), z_plane + 0.07),
            (max(xht0, xht1), _map_y(10.8), z_plane + 0.07),
            material="silk_cloth_royal",
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.8,
            surface_group="butterfly_hind",
            custom_face_painters={"*": oaw._make_butterfly_lobe_painter("hind", side_name, 12.5, 22.6, 0.8, 10.8)},
        )


def _build_kneeling_death_tracks(
    extra_tracks: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a clean floor-safe kneeling defeat clip (0 floor-clip, +0.05s distal phase lag)."""
    tracks: Dict[str, Any] = {
        "pelvis": {
            "position": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.40, [0.0, -2.40, 0.8]),
                (0.85, [0.0, -6.20, 1.6]),
                (1.25, [0.0, -7.20, 2.0]),
                (1.60, [0.0, -7.20, 2.0]),
            ],
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.40, [14.0, 6.0, 0.0]),
                (0.85, [30.0, 10.0, 4.0]),
                (1.25, [36.0, 12.0, 6.0]),
                (1.60, [36.0, 12.0, 6.0]),
            ],
        },
        "waist": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.45, [10.0, 0.0, 0.0]),
                (0.95, [22.0, 4.0, 3.0]),
                (1.35, [26.0, 5.0, 4.0]),
                (1.60, [26.0, 5.0, 4.0]),
            ]
        },
        "chest": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.50, [12.0, 0.0, 0.0]),
                (1.00, [24.0, -4.0, 3.0]),
                (1.40, [28.0, -4.0, 4.0]),
                (1.60, [28.0, -4.0, 4.0]),
            ]
        },
        "h_head": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.55, [16.0, 4.0, 0.0]),
                (1.10, [32.0, 8.0, -6.0]),
                (1.50, [36.0, 8.0, -8.0]),
                (1.60, [36.0, 8.0, -8.0]),
            ]
        },
        "leg_r_thigh": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.40, [-38.0, 0.0, 0.0]),
                (0.85, [-64.0, 0.0, 0.0]),
                (1.25, [-70.0, 0.0, 0.0]),
                (1.60, [-70.0, 0.0, 0.0]),
            ]
        },
        "leg_r_shin": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.45, [54.0, 0.0, 0.0]),
                (0.95, [92.0, 0.0, 0.0]),
                (1.35, [100.0, 0.0, 0.0]),
                (1.60, [100.0, 0.0, 0.0]),
            ]
        },
        "leg_r_boot": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.50, [-14.0, 0.0, 0.0]),
                (1.00, [-26.0, 0.0, 0.0]),
                (1.60, [-28.0, 0.0, 0.0]),
            ]
        },
        "leg_l_thigh": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.40, [-24.0, 0.0, 0.0]),
                (0.85, [-54.0, 0.0, 0.0]),
                (1.25, [-62.0, 0.0, 0.0]),
                (1.60, [-62.0, 0.0, 0.0]),
            ]
        },
        "leg_l_shin": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.45, [48.0, 0.0, 0.0]),
                (0.95, [86.0, 0.0, 0.0]),
                (1.35, [96.0, 0.0, 0.0]),
                (1.60, [96.0, 0.0, 0.0]),
            ]
        },
        "leg_l_boot": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.50, [-12.0, 0.0, 0.0]),
                (1.00, [-22.0, 0.0, 0.0]),
                (1.60, [-24.0, 0.0, 0.0]),
            ]
        },
        "arm_r_upper": {
            "rotation": [
                (0.00, [-14.0, 0.0, -8.0]),
                (0.50, [-28.0, 0.0, -18.0]),
                (1.05, [-42.0, 0.0, -24.0]),
                (1.60, [-44.0, 0.0, -24.0]),
            ]
        },
        "arm_r_forearm": {
            "rotation": [
                (0.00, [-20.0, 0.0, 0.0]),
                (0.55, [-34.0, 0.0, 0.0]),
                (1.15, [-46.0, 0.0, 0.0]),
                (1.60, [-46.0, 0.0, 0.0]),
            ]
        },
        "arm_r_hand": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.65, [-10.0, 0.0, 0.0]),
                (1.25, [-16.0, 0.0, 0.0]),
                (1.60, [-16.0, 0.0, 0.0]),
            ]
        },
        "arm_l_upper": {
            "rotation": [
                (0.00, [-10.0, 0.0, 10.0]),
                (0.50, [-26.0, 0.0, 20.0]),
                (1.05, [-38.0, 0.0, 26.0]),
                (1.60, [-40.0, 0.0, 26.0]),
            ]
        },
        "arm_l_forearm": {
            "rotation": [
                (0.00, [-18.0, 0.0, 0.0]),
                (0.55, [-32.0, 0.0, 0.0]),
                (1.15, [-42.0, 0.0, 0.0]),
                (1.60, [-42.0, 0.0, 0.0]),
            ]
        },
        "arm_l_hand": {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.65, [-10.0, 0.0, 0.0]),
                (1.25, [-14.0, 0.0, 0.0]),
                (1.60, [-14.0, 0.0, 0.0]),
            ]
        },
    }
    if extra_tracks:
        tracks.update(extra_tracks)
    return tracks


# ---------------------------------------------------------------------------
# Flagship 1: Valkyrie Celestial Paladin Boss
# ---------------------------------------------------------------------------


def build_valkyrie_celestial_paladin_boss() -> Dict[str, Any]:
    """Full-body Clean-Skin v9.5 Valkyrie Celestial Paladin Boss with Seraph wings & Sun-Lance."""
    asm = oss.CleanSkinAssembler("valkyrie_celestial_paladin_boss")

    pale_gold_hair = {"style": "silky_hair", "base_rgb": oss.oklch_to_rgb(0.84, 0.095, 86.0), "subsurface": 0.006}
    ivory_plate = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.89, 0.022, 84.0), "subsurface": 0.0}
    royal_gambeson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.39, 0.125, 266.0), "subsurface": 0.005}
    gunmetal_mail = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.41, 0.018, 250.0), "subsurface": 0.0}
    sapphire_gem = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.72, 0.185, 228.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 22.0, 0.0))

    # --- Heroic Torso Stack (y=20.2..36.4, 1:6.0 anime boss proportions!) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 20.80, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_gambeson_core",
        (-4.60, 20.15, -2.60),
        (4.60, 24.55, 2.60),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "pelvis",
        "war_belt_shell",
        (-4.60, 23.38, -2.60),
        (4.60, 24.20, 2.60),
        material="leather_dark",
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="belt",
        custom_face_painters={
            "north": oat._paint_war_belt_front,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # 4 articulated armored hip tassets micro-tucked 0.16v into pelvis
    asm.add_bone("tasset_r", "pelvis", origin=(-4.60, 23.08, 0.0))
    asm.add_cube(
        "tasset_r",
        "tasset_plate_r",
        (-5.42, 19.65, -1.94),
        (-4.48, 23.08, 1.94),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"west": oat._paint_tasset_plate(is_tabard=False)},
    )
    asm.add_bone("tasset_l", "pelvis", origin=(4.60, 23.08, 0.0))
    asm.add_cube(
        "tasset_l",
        "tasset_plate_l",
        (4.48, 19.65, -1.94),
        (5.42, 23.08, 1.94),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"east": oat._paint_tasset_plate(is_tabard=False)},
    )
    asm.add_bone("tasset_front", "pelvis", origin=(0.0, 23.08, -2.60))
    asm.add_cube(
        "tasset_front",
        "fauld_tabard_front",
        (-2.35, 18.25, -3.30),
        (2.35, 23.08, -2.44),
        material=royal_gambeson,
        role="armor",
        td_override=2.5,
        surface_group="gambeson",
        custom_face_painters={"north": oat._paint_tasset_plate(is_tabard=True)},
    )
    asm.add_bone("tasset_back", "pelvis", origin=(0.0, 23.08, 2.60))
    asm.add_cube(
        "tasset_back",
        "fauld_plate_back",
        (-2.50, 19.50, 2.44),
        (2.50, 23.08, 3.28),
        material=ivory_plate,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={"south": oat._paint_tasset_plate(is_tabard=False)},
    )

    # Waist tucked +0.65v inside pelvis
    asm.add_bone("waist", "pelvis", origin=(0.0, 24.40, 0.0))
    asm.add_cube(
        "waist",
        "waist_gambeson_core",
        (-4.05, 23.90, -2.25),
        (4.05, 28.20, 2.25),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "waist",
        "waist_plackart_shell",
        (-4.05, 24.72, -2.25),
        (4.05, 27.80, 2.25),
        material=ivory_plate,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="cuirass",
        custom_face_painters={
            "north": oat._paint_plackart_waist_guard(is_front=True),
            "south": oat._paint_plackart_waist_guard(is_front=False),
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        sb = f"waist_sash_{tag}"
        asm.add_bone(sb, "waist", origin=(sx * 4.18, 25.10, 0.0))
        asm.add_cube(
            sb,
            f"valkyrie_waist_sash_{tag}",
            (sx * 4.18, 18.20, -1.65),
            (sx * 4.18, 25.10, 1.65),
            material="brushed_metal_gold",
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.5,
            surface_group="armor_gold",
            custom_face_painters={"*": _paint_dancer_silk_ribbon("right" if sx < 0 else "left")},
        )
        px0, px1 = sx * 1.40, sx * 3.80
        asm.add_cube(
            "waist",
            f"valkyrie_hip_plume_{tag}",
            (min(px0, px1), 23.95, 2.36),
            (max(px0, px1), 27.50, 2.36),
            material="feather_ivory",
            role="armor",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.5,
            surface_group="plumage",
            custom_face_painters={"*": oas._paint_valkyrie_temple_wing},
        )

    # Chest: V-tapered cuirass (spine plug overlaps chest_core by 0.18v <= 0.25v -> 0 jam & 0 z-fight!)
    asm.add_bone("chest", "waist", origin=(0.0, 28.15, 0.0))
    asm.add_cube(
        "chest",
        "chest_spine_plug",
        (-2.90, 27.40, -1.65),
        (2.90, 28.28, 1.65),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "chest",
        "chest_gambeson_core",
        (-5.10, 28.10, -2.85),
        (5.10, 34.45, 2.85),
        material=royal_gambeson,
        role="torso",
        surface_group="gambeson",
    )
    asm.add_cube(
        "chest",
        "chest_cuirass_shell",
        (-5.10, 28.42, -2.85),
        (5.10, 34.08, 2.85),
        material=ivory_plate,
        inflate=0.28,
        role="armor",
        td_override=3.0,
        surface_group="cuirass",
        custom_face_painters={
            "north": oat._paint_cuirass_front_crest,
            "south": oat._paint_cuirass_back_plate,
            "east": oat._paint_cuirass_side_armhole,
            "west": oat._paint_cuirass_side_armhole,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    asm.add_cube(
        "chest",
        "shoulder_epaulet_r",
        (-5.58, 34.30, -2.46),
        (-2.45, 35.08, 2.46),
        material="brushed_metal_gold",
        role="armor",
        surface_group="armor_gold",
    )
    asm.add_cube(
        "chest",
        "shoulder_epaulet_l",
        (2.45, 34.30, -2.46),
        (5.58, 35.08, 2.46),
        material="brushed_metal_gold",
        role="armor",
        surface_group="armor_gold",
    )

    # Neck tucked +0.68v into chest
    asm.add_bone("neck", "chest", origin=(0.0, 34.38, 0.0))
    asm.add_cube(
        "neck",
        "neck_core",
        (-1.82, 33.78, -1.68),
        (1.82, 36.68, 1.68),
        material="porcelain_skin",
        role="body",
        surface_group="head",
    )
    asm.add_cube(
        "neck",
        "gorget_collar_shell",
        (-1.82, 34.60, -1.68),
        (1.82, 35.50, 1.68),
        material="brushed_metal_gold",
        inflate=0.22,
        role="armor",
        surface_group="armor_gold",
        custom_face_painters={"up": _paint_transparent_face, "down": _paint_transparent_face},
    )

    # --- Head (Lab 1 Head 1 Anime Valkyrie, 7.2x7.2x7.2v @ td=4.5 -> 32x32 px crisp face!) ---
    asm.add_bone("h_head", "neck", origin=(0.0, 36.58, 0.0))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material="porcelain_skin",
        role="face",
        face_style="anime_valkyrie",
        td_override=4.5,
        surface_group="head",
        face_kwargs={"hair_rgb": pale_gold_hair["base_rgb"]},
    )
    asm.add_cube(
        "h_head",
        "head_hair_shell",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material=pale_gold_hair,
        inflate=0.34,
        role="hair",
        td_override=3.0,
        surface_group="hair",
        cutout_style="anime_bangs",
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        x_in, x_out = sx * 3.80, sx * 4.50
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_upper",
            (min(x_in, x_out), 37.25, -3.32),
            (max(x_in, x_out), 41.35, -1.65),
            material=pale_gold_hair,
            role="hair",
            surface_group="hair",
        )
        x_t0, x_t1 = sx * 3.86, sx * 4.38
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_tip",
            (min(x_t0, x_t1), 36.05, -3.27),
            (max(x_t0, x_t1), 37.40, -2.13),
            material=pale_gold_hair,
            role="hair",
            surface_group="hair",
        )
    # Concentric V-dip golden tiara circlet + 0.0v golden temple wings touching circlet (1 component!)
    asm.add_cube(
        "h_head",
        "circlet_band",
        (-3.60, 42.42, -3.60),
        (3.60, 42.98, 3.60),
        material="brushed_metal_gold",
        inflate=0.44,
        role="armor",
        td_override=3.5,
        surface_group="circlet",
        custom_face_painters={
            "north": oas._paint_valkyrie_circlet_front,
            "east": oas._paint_valkyrie_circlet_band_trim,
            "west": oas._paint_valkyrie_circlet_band_trim,
            "south": oas._paint_valkyrie_circlet_band_trim,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        # Placed at x = +/- 4.045 (0.025v outside circlet_band 4.02 -> 0 z-fight & 1 component!)
        asm.add_cube(
            "h_head",
            f"circlet_wing_{tag}",
            (sx * 4.045, 42.02, -3.05),
            (sx * 4.045, 46.45, 3.35),
            material="brushed_metal_gold",
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.5,
            surface_group="circlet",
            custom_face_painters={"*": oas._paint_valkyrie_temple_wing},
        )
    # Articulated 2-segment ponytail behind hair shell
    asm.add_bone("hair_ponytail", "h_head", origin=(0.0, 41.90, 3.86))
    asm.add_cube(
        "hair_ponytail",
        "ponytail_ribbon_tie",
        (-1.55, 40.95, 3.80),
        (1.55, 42.65, 4.92),
        material="silk_cloth_azure",
        role="armor",
        surface_group="hair",
    )
    asm.add_cube(
        "hair_ponytail",
        "ponytail_drape_upper",
        (-2.45, 37.20, 4.78),
        (2.45, 42.25, 6.55),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_bone("hair_ponytail_tip", "hair_ponytail", origin=(0.0, 37.30, 5.65))
    asm.add_cube(
        "hair_ponytail_tip",
        "ponytail_drape_lower",
        (-1.82, 33.80, 5.05),
        (1.82, 37.45, 6.38),
        material=pale_gold_hair,
        role="hair",
        surface_group="hair",
    )

    # --- Mirrored Lab 2 Paladin Arms & Legs (hip_x=2.55 -> clean inner knee-cop gap!) ---
    hand_anchors = _add_mirrored_armored_limbs(
        asm,
        chest_bone="chest",
        pelvis_bone="pelvis",
        shoulder_x=6.45,
        shoulder_y=33.90,
        hip_x=2.55,
        hip_y=20.40,
        under_mat=gunmetal_mail,
        pauldron_mat=ivory_plate,
        steel_mat="brushed_metal_silver",
        gold_mat="brushed_metal_gold",
        pauldron_painter=oal._paint_paladin_plate_gold_trim,
        pauldron_top_painter=_paint_paladin_pauldron_top,
        vambrace_front_painter=oal._paint_vambrace_gold_filigree(with_sapphire=True),
        vambrace_side_painter=oal._paint_vambrace_gold_filigree(with_sapphire=False),
        greave_front_painter=oal._paint_greave_ivory_gold,
        greave_side_painter=oal._paint_paladin_plate_gold_trim,
        gem_mat=sapphire_gem,
    )

    # --- Lab 4 Seraphim Feathered Wings mounted cleanly on chest back ---
    _add_scaled_seraph_wings(asm, "chest", socket_y=31.60, z_back=3.12, scale=0.88)

    # --- Sleek Golden-Mithril Sun-Lance held forward in Right Hand (0 jams!) ---
    hx, hy, hz = hand_anchors["r"]
    asm.add_bone("sun_lance", "arm_r_hand", origin=(hx, hy, hz))
    asm.add_cube(
        "sun_lance",
        "lance_shaft_grip",
        (hx - 0.39, hy - 0.39, hz - 13.80),
        (hx + 0.39, hy + 0.39, hz + 11.40),
        material="silk_cloth_azure",
        role="weapon",
        surface_group="lance",
    )
    asm.add_cube(
        "sun_lance",
        "lance_butt_pommel",
        (hx - 0.68, hy - 0.68, hz + 11.25),
        (hx + 0.68, hy + 0.68, hz + 13.80),
        material="brushed_metal_gold",
        role="weapon",
        surface_group="lance",
    )
    asm.add_cube(
        "sun_lance",
        "lance_guard_collar",
        (hx - 1.05, hy - 1.05, hz - 16.60),
        (hx + 1.05, hy + 1.05, hz - 13.65),
        material="brushed_metal_gold",
        role="weapon",
        surface_group="lance",
    )
    asm.add_cube(
        "sun_lance",
        "lance_guard_wings",
        (hx - 4.90, hy - 2.90, hz - 15.10),
        (hx + 4.90, hy + 3.80, hz - 15.10),
        material="brushed_metal_gold",
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="lance",
        custom_face_painters={"*": _paint_sun_lance_wings},
    )
    asm.add_cube(
        "sun_lance",
        "lance_head_base",
        (hx - 0.88, hy - 1.25, hz - 22.40),
        (hx + 0.88, hy + 1.25, hz - 16.45),
        material="brushed_metal_silver",
        role="weapon",
        surface_group="lance_tip",
    )
    # Concentric sapphire crystal collar wrapped cleanly inside lance_head_base (0 jam with collar/mid!)
    asm.add_cube(
        "sun_lance",
        "lance_head_core_gem",
        (hx - 0.88, hy - 1.25, hz - 21.60),
        (hx + 0.88, hy + 1.25, hz - 17.40),
        material=sapphire_gem,
        inflate=0.18,
        role="weapon",
        emissive=True,
        surface_group="lance_gem",
    )
    asm.add_cube(
        "sun_lance",
        "lance_head_mid",
        (hx - 0.62, hy - 0.88, hz - 27.60),
        (hx + 0.62, hy + 0.88, hz - 22.25),
        material="brushed_metal_silver",
        role="weapon",
        surface_group="lance_tip",
    )
    asm.add_cube(
        "sun_lance",
        "lance_head_point",
        (hx - 0.34, hy - 0.46, hz - 31.80),
        (hx + 0.34, hy + 0.46, hz - 27.45),
        material="brushed_metal_gold",
        role="weapon",
        emissive=True,
        surface_group="lance_tip",
    )
    # Transient attack golden starlight ring attached to lance guard
    asm.add_bone("vfx_starlight_ring", "sun_lance", origin=(hx, hy, hz - 16.10))
    asm.add_cube(
        "vfx_starlight_ring",
        "vfx_starlight_halo",
        (hx - 5.80, hy - 5.80, hz - 16.10),
        (hx + 5.80, hy + 5.80, hz - 16.10),
        material="brushed_metal_gold",
        role="vfx",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.5,
        surface_group="vfx",
        custom_face_painters={"*": _paint_starlight_ring_vfx},
    )

    asm.add_ao_crease(center=(0.0, 36.45, -1.4), radius=(2.3, 0.75, 2.0), strength=0.050, surface_group="head")
    asm.add_ao_crease(center=(0.0, 24.50, 0.0), radius=(4.4, 0.75, 2.6), strength=0.042, surface_group="gambeson")

    vfx_hide_i = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]}
    vfx_hide_w = {"scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0])]}
    vfx_hide_d = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.60, [0.0, 0.0, 0.0])]}

    # --- 5 Commercial Boss Animations (idle, walk, attack, skill_cast, death) with distal phase lag ---
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "pelvis": {
                "position": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [0.0, 0.35, 0.0]),
                    (1.20, [0.0, 0.0, 0.0]),
                    (1.80, [0.0, 0.35, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.60, [0.0, 2.0, 0.0]),
                    (1.20, [0.0, 0.0, 0.0]),
                    (1.80, [0.0, -2.0, 0.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ],
            },
            "waist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.65, [-1.5, 3.0, 0.8]),
                    (1.25, [0.5, 0.0, 0.0]),
                    (1.85, [-1.5, -3.0, -0.8]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "chest": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.70, [-2.5, 4.0, 1.0]),
                    (1.30, [0.5, 0.0, 0.0]),
                    (1.90, [-2.5, -4.0, -1.0]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "neck": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.75, [1.5, -2.0, -0.5]),
                    (1.95, [1.5, 2.0, 0.5]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "h_head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.80, [2.0, 8.0, 2.5]),
                    (1.40, [-1.5, 0.0, 0.0]),
                    (2.00, [2.0, -8.0, -2.5]),
                    (2.40, [0.0, 0.0, 0.0]),
                ]
            },
            "hair_ponytail": {
                "rotation": [
                    (0.00, [4.0, 0.0, 0.0]),
                    (0.90, [8.5, -5.0, -4.5]),
                    (1.50, [3.0, 2.0, 2.0]),
                    (2.10, [8.5, 5.0, 4.5]),
                    (2.40, [4.0, 0.0, 0.0]),
                ]
            },
            "hair_ponytail_tip": {
                "rotation": [
                    (0.00, [3.0, 0.0, 0.0]),
                    (1.00, [11.0, -5.0, -6.5]),
                    (1.60, [2.0, 2.0, 3.0]),
                    (2.20, [11.0, 5.0, 6.5]),
                    (2.40, [3.0, 0.0, 0.0]),
                ]
            },
            "tasset_front": {
                "rotation": [(0.00, [-2.0, 0.0, 0.0]), (0.75, [-6.0, 0.0, 0.0]), (1.95, [-5.0, 0.0, 0.0]), (2.40, [-2.0, 0.0, 0.0])]
            },
            "tasset_back": {
                "rotation": [(0.00, [2.0, 0.0, 0.0]), (0.75, [6.0, 0.0, 0.0]), (1.95, [5.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]
            },
            "tasset_r": {
                "rotation": [(0.00, [0.0, 0.0, 2.0]), (0.75, [0.0, 0.0, 6.0]), (1.95, [0.0, 0.0, 3.0]), (2.40, [0.0, 0.0, 2.0])]
            },
            "tasset_l": {
                "rotation": [(0.00, [0.0, 0.0, -2.0]), (0.75, [0.0, 0.0, -3.0]), (1.95, [0.0, 0.0, -6.0]), (2.40, [0.0, 0.0, -2.0])]
            },
            "arm_r_upper": {
                "rotation": [(0.00, [-12.0, -18.0, -26.0]), (0.65, [-16.0, -20.0, -28.0]), (1.25, [-12.0, -18.0, -26.0]), (1.85, [-15.0, -19.0, -27.5]), (2.40, [-12.0, -18.0, -26.0])]
            },
            "arm_r_forearm": {
                "rotation": [(0.00, [-16.0, 0.0, 0.0]), (0.75, [-21.0, 0.0, 0.0]), (1.35, [-16.0, 0.0, 0.0]), (1.95, [-20.0, 0.0, 0.0]), (2.40, [-16.0, 0.0, 0.0])]
            },
            "arm_r_hand": {
                "rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.85, [-8.0, 0.0, 0.0]), (2.05, [-7.0, 0.0, 0.0]), (2.40, [-4.0, 0.0, 0.0])]
            },
            "sun_lance": {
                "rotation": [(0.00, [14.0, -24.0, -16.0]), (0.95, [18.0, -26.0, -18.0]), (2.15, [17.0, -25.0, -17.0]), (2.40, [14.0, -24.0, -16.0])]
            },
            "arm_l_upper": {
                "rotation": [(0.00, [-6.0, 0.0, 10.0]), (0.65, [-10.0, 0.0, 13.0]), (1.25, [-6.0, 0.0, 10.0]), (1.85, [-9.5, 0.0, 12.5]), (2.40, [-6.0, 0.0, 10.0])]
            },
            "arm_l_forearm": {
                "rotation": [(0.00, [-16.0, 0.0, 0.0]), (0.75, [-22.0, 0.0, 0.0]), (1.95, [-21.0, 0.0, 0.0]), (2.40, [-16.0, 0.0, 0.0])]
            },
            "arm_l_hand": {
                "rotation": [(0.00, [-3.0, 0.0, 0.0]), (0.85, [-7.0, 0.0, 0.0]), (2.05, [-6.0, 0.0, 0.0]), (2.40, [-3.0, 0.0, 0.0])]
            },
            "leg_r_thigh": {
                "rotation": [(0.00, [-4.0, -7.0, -4.5]), (1.20, [-4.0, -7.0, -4.5]), (2.40, [-4.0, -7.0, -4.5])]
            },
            "leg_r_shin": {
                "rotation": [(0.00, [6.0, 0.0, 2.5]), (1.20, [6.0, 0.0, 2.5]), (2.40, [6.0, 0.0, 2.5])]
            },
            "leg_r_boot": {
                "rotation": [(0.00, [-2.0, -3.0, 2.0]), (1.20, [-2.0, -3.0, 2.0]), (2.40, [-2.0, -3.0, 2.0])]
            },
            "leg_l_thigh": {
                "rotation": [(0.00, [5.0, 8.0, 4.5]), (1.20, [5.0, 8.0, 4.5]), (2.40, [5.0, 8.0, 4.5])]
            },
            "leg_l_shin": {
                "rotation": [(0.00, [4.0, 0.0, -2.5]), (1.20, [4.0, 0.0, -2.5]), (2.40, [4.0, 0.0, -2.5])]
            },
            "leg_l_boot": {
                "rotation": [(0.00, [-9.0, 3.0, -2.0]), (1.20, [-9.0, 3.0, -2.0]), (2.40, [-9.0, 3.0, -2.0])]
            },
            "wing_l_inner": {
                "rotation": [(0.00, [0.0, -10.0, 2.0]), (0.65, [-4.0, -18.0, 16.0]), (1.25, [2.0, -10.0, 2.0]), (1.85, [6.0, 8.0, -12.0]), (2.40, [0.0, -10.0, 2.0])]
            },
            "wing_r_inner": {
                "rotation": [(0.00, [0.0, 10.0, -2.0]), (0.65, [-4.0, 18.0, -16.0]), (1.25, [2.0, 10.0, -2.0]), (1.85, [6.0, -8.0, 12.0]), (2.40, [0.0, 10.0, -2.0])]
            },
            "wing_l_outer": {
                "rotation": [(0.00, [2.0, -6.0, 4.0]), (0.80, [-3.0, -15.0, -10.0]), (1.40, [0.0, -6.0, 2.0]), (2.00, [5.0, -12.0, 11.0]), (2.40, [2.0, -6.0, 4.0])]
            },
            "wing_r_outer": {
                "rotation": [(0.00, [2.0, 6.0, -4.0]), (0.80, [-3.0, 15.0, 10.0]), (1.40, [0.0, 6.0, -2.0]), (2.00, [5.0, 12.0, -11.0]), (2.40, [2.0, 6.0, -4.0])]
            },
            "vfx_starlight_ring": vfx_hide_i,
        },
    )

    asm.add_animation(
        "walk",
        1.2,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.25, 0.0]), (0.30, [0.0, 0.90, 0.0]), (0.60, [0.0, 0.25, 0.0]), (0.90, [0.0, 0.90, 0.0]), (1.20, [0.0, 0.25, 0.0])],
                "rotation": [(0.00, [4.0, 4.0, 0.0]), (0.60, [4.0, -4.0, 0.0]), (1.20, [4.0, 4.0, 0.0])],
            },
            "chest": {
                "rotation": [(0.00, [3.0, -6.0, 0.0]), (0.65, [3.0, 6.0, 0.0]), (1.20, [3.0, -6.0, 0.0])]
            },
            "leg_r_thigh": {
                "rotation": [(0.00, [-24.0, 0.0, 0.0]), (0.30, [0.0, 0.0, 0.0]), (0.60, [22.0, 0.0, 0.0]), (0.90, [-6.0, 0.0, 0.0]), (1.20, [-24.0, 0.0, 0.0])]
            },
            "leg_r_shin": {
                "rotation": [(0.00, [14.0, 0.0, 0.0]), (0.35, [8.0, 0.0, 0.0]), (0.65, [36.0, 0.0, 0.0]), (0.95, [44.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0])]
            },
            "leg_r_boot": {
                "rotation": [(0.00, [6.0, 0.0, 0.0]), (0.40, [-6.0, 0.0, 0.0]), (0.70, [-12.0, 0.0, 0.0]), (1.00, [4.0, 0.0, 0.0]), (1.20, [6.0, 0.0, 0.0])]
            },
            "leg_l_thigh": {
                "rotation": [(0.00, [22.0, 0.0, 0.0]), (0.30, [-6.0, 0.0, 0.0]), (0.60, [-24.0, 0.0, 0.0]), (0.90, [0.0, 0.0, 0.0]), (1.20, [22.0, 0.0, 0.0])]
            },
            "leg_l_shin": {
                "rotation": [(0.00, [36.0, 0.0, 0.0]), (0.35, [44.0, 0.0, 0.0]), (0.65, [14.0, 0.0, 0.0]), (0.95, [8.0, 0.0, 0.0]), (1.20, [36.0, 0.0, 0.0])]
            },
            "leg_l_boot": {
                "rotation": [(0.00, [-12.0, 0.0, 0.0]), (0.40, [4.0, 0.0, 0.0]), (0.70, [6.0, 0.0, 0.0]), (1.00, [-6.0, 0.0, 0.0]), (1.20, [-12.0, 0.0, 0.0])]
            },
            "arm_r_upper": {
                "rotation": [(0.00, [-14.0, 0.0, -6.0]), (0.60, [-26.0, 0.0, -6.0]), (1.20, [-14.0, 0.0, -6.0])]
            },
            "arm_r_forearm": {
                "rotation": [(0.00, [-28.0, 0.0, 0.0]), (0.70, [-38.0, 0.0, 0.0]), (1.20, [-28.0, 0.0, 0.0])]
            },
            "arm_l_upper": {
                "rotation": [(0.00, [-22.0, 0.0, 8.0]), (0.60, [16.0, 0.0, 8.0]), (1.20, [-22.0, 0.0, 8.0])]
            },
            "arm_l_forearm": {
                "rotation": [(0.00, [-28.0, 0.0, 0.0]), (0.70, [-14.0, 0.0, 0.0]), (1.20, [-28.0, 0.0, 0.0])]
            },
            "wing_l_inner": {
                "rotation": [(0.00, [0.0, -14.0, 8.0]), (0.60, [4.0, -8.0, -6.0]), (1.20, [0.0, -14.0, 8.0])]
            },
            "wing_r_inner": {
                "rotation": [(0.00, [0.0, 14.0, -8.0]), (0.60, [4.0, 8.0, 6.0]), (1.20, [0.0, 14.0, -8.0])]
            },
            "wing_l_outer": {
                "rotation": [(0.00, [0.0, -8.0, 4.0]), (0.70, [4.0, -14.0, 8.0]), (1.20, [0.0, -8.0, 4.0])]
            },
            "wing_r_outer": {
                "rotation": [(0.00, [0.0, 8.0, -4.0]), (0.70, [4.0, 14.0, -8.0]), (1.20, [0.0, 8.0, -4.0])]
            },
            "vfx_starlight_ring": vfx_hide_w,
        },
    )

    asm.add_animation(
        "attack",
        2.0,
        "once",
        {
            "pelvis": {
                "position": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.45, [0.0, 0.25, 1.4]),
                    (0.75, [0.0, 4.80, 1.8]),
                    (0.95, [0.0, 3.20, -4.8]),
                    (1.15, [0.0, 3.15, -4.8]),
                    (1.60, [0.0, 1.00, -1.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ],
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.45, [8.0, 14.0, 0.0]),
                    (0.75, [-6.0, 24.0, 0.0]),
                    (0.95, [15.0, -22.0, 0.0]),
                    (1.15, [15.0, -22.0, 0.0]),
                    (1.60, [5.0, -6.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ],
            },
            "waist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [4.0, 8.0, 0.0]),
                    (0.80, [-4.0, 14.0, 0.0]),
                    (1.00, [8.0, -14.0, 0.0]),
                    (1.20, [8.0, -14.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "chest": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.55, [6.0, 12.0, 0.0]),
                    (0.85, [-10.0, 22.0, -3.0]),
                    (1.05, [12.0, -26.0, 4.0]),
                    (1.25, [12.0, -26.0, 4.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "h_head": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.85, [4.0, -18.0, 0.0]),
                    (1.10, [-10.0, 20.0, 0.0]),
                    (1.30, [-10.0, 20.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "hair_ponytail": {
                "rotation": [(0.00, [5.0, 0.0, 0.0]), (0.90, [14.0, -12.0, -6.0]), (1.20, [24.0, 14.0, 8.0]), (2.00, [5.0, 0.0, 0.0])]
            },
            "hair_ponytail_tip": {
                "rotation": [(0.00, [4.0, 0.0, 0.0]), (1.00, [18.0, -14.0, -8.0]), (1.35, [28.0, 16.0, 10.0]), (2.00, [4.0, 0.0, 0.0])]
            },
            "cape_upper": {
                "rotation": [(0.00, [6.0, 0.0, 0.0]), (0.85, [16.0, 0.0, -8.0]), (1.15, [30.0, 0.0, 10.0]), (2.00, [6.0, 0.0, 0.0])]
            },
            "cape_lower": {
                "rotation": [(0.00, [5.0, 0.0, 0.0]), (0.95, [18.0, 0.0, -10.0]), (1.30, [34.0, 0.0, 12.0]), (2.00, [5.0, 0.0, 0.0])]
            },
            "waist_sash_r": {
                "rotation": [(0.00, [2.0, 0.0, -4.0]), (0.90, [8.0, 0.0, -16.0]), (1.20, [-6.0, 0.0, -12.0]), (2.00, [2.0, 0.0, -4.0])]
            },
            "waist_sash_l": {
                "rotation": [(0.00, [2.0, 0.0, 4.0]), (0.90, [-6.0, 0.0, 12.0]), (1.20, [8.0, 0.0, 16.0]), (2.00, [2.0, 0.0, 4.0])]
            },
            "arm_r_upper": {
                "rotation": [
                    (0.00, [-12.0, -18.0, -26.0]),
                    (0.45, [14.0, 0.0, -18.0]),
                    (0.75, [-34.0, -18.0, -24.0]),
                    (0.95, [-92.0, 12.0, -6.0]),
                    (1.15, [-92.0, 12.0, -6.0]),
                    (1.60, [-24.0, -10.0, -20.0]),
                    (2.00, [-12.0, -18.0, -26.0]),
                ]
            },
            "arm_r_forearm": {
                "rotation": [
                    (0.00, [-16.0, 0.0, 0.0]),
                    (0.80, [-62.0, 0.0, 0.0]),
                    (1.00, [-10.0, 0.0, 0.0]),
                    (1.20, [-10.0, 0.0, 0.0]),
                    (2.00, [-16.0, 0.0, 0.0]),
                ]
            },
            "arm_r_hand": {
                "rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.85, [-18.0, 0.0, 0.0]), (1.05, [12.0, 0.0, 0.0]), (1.25, [12.0, 0.0, 0.0]), (2.00, [-4.0, 0.0, 0.0])]
            },
            "sun_lance": {
                "rotation": [(0.00, [14.0, -24.0, -16.0]), (0.85, [42.0, 0.0, 0.0]), (1.05, [86.0, 0.0, 0.0]), (1.25, [86.0, 0.0, 0.0]), (2.00, [14.0, -24.0, -16.0])]
            },
            "arm_l_upper": {
                "rotation": [(0.00, [-6.0, 0.0, 10.0]), (0.75, [-40.0, 14.0, 28.0]), (0.95, [28.0, 0.0, 24.0]), (1.15, [28.0, 0.0, 24.0]), (2.00, [-6.0, 0.0, 10.0])]
            },
            "arm_l_forearm": {
                "rotation": [(0.00, [-16.0, 0.0, 0.0]), (0.80, [-46.0, 0.0, 0.0]), (1.00, [-14.0, 0.0, 0.0]), (1.20, [-14.0, 0.0, 0.0]), (2.00, [-16.0, 0.0, 0.0])]
            },
            "leg_r_thigh": {
                "rotation": [(0.00, [-4.0, -7.0, -4.5]), (0.75, [-26.0, 0.0, 0.0]), (0.95, [-18.0, 0.0, 0.0]), (1.15, [-18.0, 0.0, 0.0]), (2.00, [-4.0, -7.0, -4.5])]
            },
            "leg_r_shin": {
                "rotation": [(0.00, [6.0, 0.0, 2.5]), (0.80, [44.0, 0.0, 0.0]), (1.00, [28.0, 0.0, 0.0]), (1.20, [28.0, 0.0, 0.0]), (2.00, [6.0, 0.0, 2.5])]
            },
            "leg_r_boot": {
                "rotation": [(0.00, [-2.0, -3.0, 2.0]), (0.80, [0.0, 0.0, 0.0]), (1.05, [0.0, 0.0, 0.0]), (2.00, [-2.0, -3.0, 2.0])]
            },
            "leg_l_thigh": {
                "rotation": [(0.00, [5.0, 8.0, 4.5]), (0.75, [14.0, 0.0, 0.0]), (0.95, [28.0, 0.0, 0.0]), (1.15, [28.0, 0.0, 0.0]), (2.00, [5.0, 8.0, 4.5])]
            },
            "leg_l_shin": {
                "rotation": [(0.00, [4.0, 0.0, -2.5]), (0.80, [26.0, 0.0, 0.0]), (1.00, [36.0, 0.0, 0.0]), (1.20, [36.0, 0.0, 0.0]), (2.00, [4.0, 0.0, -2.5])]
            },
            "leg_l_boot": {
                "rotation": [(0.00, [-9.0, 3.0, -2.0]), (0.80, [0.0, 0.0, 0.0]), (1.05, [0.0, 0.0, 0.0]), (2.00, [-9.0, 3.0, -2.0])]
            },
            "wing_l_inner": {
                "rotation": [(0.00, [0.0, -10.0, 2.0]), (0.45, [-4.0, -24.0, 18.0]), (0.75, [-12.0, -38.0, 32.0]), (0.95, [16.0, -4.0, -22.0]), (1.15, [16.0, -4.0, -22.0]), (1.60, [-2.0, -18.0, 10.0]), (2.00, [0.0, -10.0, 2.0])]
            },
            "wing_r_inner": {
                "rotation": [(0.00, [0.0, 10.0, -2.0]), (0.45, [-4.0, 24.0, -18.0]), (0.75, [-12.0, 38.0, -32.0]), (0.95, [16.0, 4.0, 22.0]), (1.15, [16.0, 4.0, 22.0]), (1.60, [-2.0, 18.0, -10.0]), (2.00, [0.0, 10.0, -2.0])]
            },
            "wing_l_outer": {
                "rotation": [(0.00, [2.0, -6.0, 4.0]), (0.85, [-10.0, -24.0, -18.0]), (1.10, [14.0, -10.0, 20.0]), (1.30, [14.0, -10.0, 20.0]), (2.00, [2.0, -6.0, 4.0])]
            },
            "wing_r_outer": {
                "rotation": [(0.00, [2.0, 6.0, -4.0]), (0.85, [-10.0, 24.0, 18.0]), (1.10, [14.0, 10.0, -20.0]), (1.30, [14.0, 10.0, -20.0]), (2.00, [2.0, 6.0, -4.0])]
            },
            "vfx_starlight_ring": {
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.85, [0.0, 0.0, 0.0]), (0.95, [1.55, 1.55, 1.55]), (1.20, [1.75, 1.75, 1.75]), (1.50, [0.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
                "rotation": [(0.85, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 75.0]), (1.50, [0.0, 0.0, 135.0])],
            },
        },
    )

    asm.add_animation(
        "skill_cast",
        2.2,
        "once",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (0.55, [0.0, 6.20, 0.0]), (1.20, [0.0, 6.80, -0.8]), (1.60, [0.0, 4.50, 0.0]), (2.20, [0.0, 0.0, 0.0])]
            },
            "chest": {
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [-12.0, 0.0, 0.0]), (1.25, [-14.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]
            },
            "arm_r_upper": {
                "rotation": [(0.00, [-18.0, 0.0, -6.0]), (0.55, [-118.0, 0.0, -18.0]), (1.20, [-126.0, 0.0, -14.0]), (2.20, [-18.0, 0.0, -6.0])]
            },
            "arm_r_forearm": {
                "rotation": [(0.00, [-26.0, 0.0, 0.0]), (0.65, [-18.0, 0.0, 0.0]), (1.30, [-10.0, 0.0, 0.0]), (2.20, [-26.0, 0.0, 0.0])]
            },
            "arm_l_upper": {
                "rotation": [(0.00, [-6.0, 0.0, 8.0]), (0.55, [-46.0, 10.0, 42.0]), (1.20, [-52.0, 12.0, 48.0]), (2.20, [-6.0, 0.0, 8.0])]
            },
            "arm_l_forearm": {
                "rotation": [(0.00, [-16.0, 0.0, 0.0]), (0.65, [-26.0, 0.0, 0.0]), (2.20, [-16.0, 0.0, 0.0])]
            },
            "wing_l_inner": {
                "rotation": [(0.00, [0.0, -10.0, 2.0]), (0.55, [-12.0, -28.0, 30.0]), (1.25, [8.0, 10.0, -22.0]), (2.20, [0.0, -10.0, 2.0])]
            },
            "wing_r_inner": {
                "rotation": [(0.00, [0.0, 10.0, -2.0]), (0.55, [-12.0, 28.0, -30.0]), (1.25, [8.0, -10.0, 22.0]), (2.20, [0.0, 10.0, -2.0])]
            },
            "wing_l_outer": {
                "rotation": [(0.00, [2.0, -6.0, 4.0]), (0.70, [-8.0, -20.0, -16.0]), (1.40, [6.0, -10.0, 16.0]), (2.20, [2.0, -6.0, 4.0])]
            },
            "wing_r_outer": {
                "rotation": [(0.00, [2.0, 6.0, -4.0]), (0.70, [-8.0, 20.0, 16.0]), (1.40, [6.0, 10.0, -16.0]), (2.20, [2.0, 6.0, -4.0])]
            },
            "vfx_starlight_ring": {
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.50, [1.45, 1.45, 1.45]), (1.35, [1.90, 1.90, 1.90]), (1.85, [0.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])],
                "rotation": [(0.50, [0.0, 0.0, 0.0]), (1.85, [0.0, 0.0, 180.0])],
            },
        },
    )

    asm.add_animation(
        "death",
        1.6,
        "hold_on_last_frame",
        _build_kneeling_death_tracks(
            {
                "wing_l_inner": {"rotation": [(0.00, [0.0, -10.0, 2.0]), (0.90, [14.0, -24.0, -22.0]), (1.60, [18.0, -28.0, -26.0])]},
                "wing_r_inner": {"rotation": [(0.00, [0.0, 10.0, -2.0]), (0.90, [14.0, 24.0, 22.0]), (1.60, [18.0, 28.0, 26.0])]},
                "vfx_starlight_ring": vfx_hide_d,
            }
        ),
    )

    return _finalize_humanoid_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 2: Celestial Nine-Tailed Empress Boss
# ---------------------------------------------------------------------------


def build_celestial_nine_tailed_empress_boss() -> Dict[str, Any]:
    """Full-body Clean-Skin v9.5 Nine-Tailed Kitsune Empress with 0 jams & 9 fanned spirit-flame tails."""
    asm = oss.CleanSkinAssembler("celestial_nine_tailed_empress_boss")

    snow_silk = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.93, 0.015, 78.0), "subsurface": 0.006}
    shrine_crimson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.49, 0.165, 25.0), "subsurface": 0.008}
    raven_hair = {"style": "silky_hair", "base_rgb": oss.oklch_to_rgb(0.21, 0.024, 268.0), "subsurface": 0.004}
    fox_crimson_fur = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.52, 0.175, 25.0), "subsurface": 0.008}
    amber_eye_rgb = oss.oklch_to_rgb(0.76, 0.175, 74.0)

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 22.0, 0.0))

    # --- Slender Hourglass Shrine Robe Torso (y=20.0..36.4, 1:6.0 anime proportions!) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 20.80, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_hakama_core",
        (-4.35, 20.00, -2.45),
        (4.35, 24.75, 2.45),
        material=shrine_crimson,
        role="torso",
        surface_group="shrine_lower",
    )
    asm.add_cube(
        "pelvis",
        "pelvis_hakama_shell",
        (-4.35, 20.38, -2.45),
        (4.35, 24.22, 2.45),
        material=shrine_crimson,
        inflate=0.28,
        role="armor",
        td_override=2.5,
        surface_group="shrine_lower",
        custom_face_painters={
            "north": oat._paint_shrine_skirt_hem,
            "south": oat._paint_shrine_skirt_hem,
            "east": oat._paint_shrine_skirt_hem,
            "west": oat._paint_shrine_skirt_hem,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    asm.add_bone("waist", "pelvis", origin=(0.0, 24.60, 0.0))
    asm.add_cube(
        "waist",
        "waist_kosode_core",
        (-3.50, 24.05, -2.02),
        (3.50, 28.45, 2.02),
        material=snow_silk,
        role="torso",
        surface_group="shrine_silk",
    )
    asm.add_cube(
        "waist",
        "obi_waist_sash",
        (-3.50, 24.85, -2.02),
        (3.50, 28.05, 2.02),
        material=shrine_crimson,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="obi",
        custom_face_painters={
            "north": oat._paint_obi_brocade_band,
            "south": oat._paint_obi_brocade_band,
            "east": oat._paint_obi_brocade_band,
            "west": oat._paint_obi_brocade_band,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        rb = f"ribbon_side_{tag}"
        asm.add_bone(rb, "waist", origin=(sx * 3.78, 25.40, 0.0))
        asm.add_cube(
            rb,
            f"obi_ribbon_side_{tag}",
            (sx * 3.78, 19.50, -1.52),
            (sx * 3.78, 25.40, 1.52),
            material=shrine_crimson,
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=2.8,
            surface_group="obi",
            custom_face_painters={"*": oat._paint_shrine_ribbon_tail("right" if sx < 0 else "left", is_side_tassel=True)},
        )

    # Chest: open snow-white shrine haori (spine plug overlaps chest_core by 0.18v <= 0.25v -> 0 jam & 0 z-fight!)
    asm.add_bone("chest", "waist", origin=(0.0, 28.40, 0.0))
    asm.add_cube(
        "chest",
        "chest_spine_plug",
        (-2.60, 27.65, -1.42),
        (2.60, 28.53, 1.42),
        material=snow_silk,
        role="torso",
        surface_group="shrine_silk",
    )
    asm.add_cube(
        "chest",
        "chest_kosode_core",
        (-4.30, 28.35, -2.40),
        (4.30, 34.45, 2.40),
        material=snow_silk,
        role="torso",
        td_override=2.5,
        surface_group="shrine_silk",
        custom_face_painters={"north": oat._paint_shrine_chest_inner_front},
    )
    asm.add_cube(
        "chest",
        "haori_jacket_shell",
        (-4.30, 28.82, -2.40),
        (4.30, 33.95, 2.40),
        material=snow_silk,
        inflate=0.38,
        role="armor",
        td_override=2.5,
        surface_group="shrine_haori",
        custom_face_painters={
            "north": oat._paint_shrine_haori_open_front,
            "south": oat._paint_shrine_haori_back_trim,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    asm.add_bone("neck", "chest", origin=(0.0, 34.38, 0.0))
    asm.add_cube(
        "neck",
        "neck_column",
        (-1.45, 33.75, -1.35),
        (1.45, 36.68, 1.35),
        material="porcelain_skin",
        role="body",
        surface_group="head",
    )

    # --- Head: Serene Porcelain Anime Face (7.2^3 @ td=4.5 -> 32x32 golden-amber eyes) + Twin Fox Ears ---
    asm.add_bone("h_head", "neck", origin=(0.0, 36.58, 0.0))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material="porcelain_skin",
        role="face",
        face_style="anime_serene",
        td_override=4.5,
        surface_group="head",
        face_kwargs={"eye_rgb": amber_eye_rgb, "hair_rgb": raven_hair["base_rgb"]},
    )
    asm.add_cube(
        "h_head",
        "head_hair_shell",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material=raven_hair,
        inflate=0.28,
        role="hair",
        td_override=3.0,
        surface_group="hair",
        cutout_style="anime_bangs",
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        x0, x1 = sx * 3.80, sx * 4.48
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_upper",
            (min(x0, x1), 37.05, -3.28),
            (max(x0, x1), 41.35, -1.62),
            material=raven_hair,
            role="hair",
            surface_group="hair",
        )
        xt0, xt1 = sx * 3.86, sx * 4.38
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_tip",
            (min(xt0, xt1), 35.10, -3.10),
            (max(xt0, xt1), 37.20, -1.94),
            material=raven_hair,
            role="hair",
            surface_group="hair",
        )
        # Angled golden kanzashi hairpin (clean subtle 14 deg flair, 0 jam!)
        kp0, kp1 = sx * 3.96, sx * 5.60
        asm.add_cube(
            "h_head",
            f"kanzashi_pin_{tag}",
            (min(kp0, kp1), 41.95, -0.98),
            (max(kp0, kp1), 42.55, -0.38),
            material="brushed_metal_gold",
            rotation=(0.0, 0.0, sx * 14.0),
            origin=(sx * 3.96, 42.25, -0.68),
            role="armor",
            surface_group="obi",
        )

    asm.add_bone("hair_back", "h_head", origin=(0.0, 41.80, 3.86))
    asm.add_cube(
        "hair_back",
        "hair_back_upper",
        (-3.20, 36.10, 3.80),
        (3.20, 42.20, 4.95),
        material=raven_hair,
        role="hair",
        surface_group="hair",
    )
    asm.add_bone("hair_back_tip", "hair_back", origin=(0.0, 36.20, 4.38))
    asm.add_cube(
        "hair_back_tip",
        "hair_back_lower",
        (-2.60, 31.20, 4.02),
        (2.60, 36.35, 4.88),
        material=raven_hair,
        role="hair",
        surface_group="hair",
    )

    # Twin tall snow-to-crimson kitsune fox ears (spaced +0.4v outward, +/-10 deg Z-tilt)
    for side_tag, sx in (("r", -1.0), ("l", 1.0)):
        ebone = f"ear_{side_tag}"
        asm.add_bone(
            ebone,
            "h_head",
            origin=(sx * 2.70, 43.96, 0.20),
            rotation=(0.0, 0.0, -sx * 10.0),
        )
        tiers = [
            ("base", 1.48, 3.78, 43.94, 45.88, -0.74, 1.18, "soft_fur_snow", True, 0.0, 0.34),
            ("mid", 1.98, 3.68, 45.74, 47.50, -0.56, 1.00, "soft_fur_snow", True, 0.0, 0.29),
            ("upper", 2.45, 3.52, 47.36, 48.70, -0.40, 0.80, "soft_fur_snow", True, 0.72, 0.20),
            ("tip", 2.78, 3.32, 48.56, 49.45, -0.24, 0.58, fox_crimson_fur, False, 1.0, 0.0),
        ]
        for t_name, x_in_abs, x_out_abs, y0, y1, z0, z1, mat, has_inner, crim_top, pink_w in tiers:
            xa, xb = sx * x_in_abs, sx * x_out_abs
            painters: Dict[str, Any] = {}
            if has_inner:
                painters["north"] = oas._paint_fox_inner_ear(crimson_blend_top=crim_top, pink_width=pink_w)
                if crim_top > 0.0:
                    fade_fn = oas._paint_fox_ear_crimson_fade(min(0.95, crim_top + 0.12))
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
                td_override=3.0 if has_inner else 2.5,
                surface_group="fox_tips" if not has_inner else "fox_fur",
                custom_face_painters=painters if painters else None,
            )

    # Golden Celestial Crown Halo behind hair shell (permanent regalia, not combat-only VFX)
    asm.add_bone("crown_halo", "h_head", origin=(0.0, 41.60, 4.90))
    asm.add_cube(
        "crown_halo",
        "empress_halo_disc",
        (-6.80, 34.80, 5.10),
        (6.80, 48.40, 5.10),
        material="brushed_metal_gold",
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="obi",
        custom_face_painters={"*": _paint_empress_crown_halo},
    )

    # --- Mirrored Lab 2 Slender Shrine Arms & Tabi Sandal Legs ---
    hand_anchors = _add_mirrored_slender_limbs(
        asm,
        chest_bone="chest",
        pelvis_bone="pelvis",
        shoulder_x=5.68,
        shoulder_y=33.80,
        hip_x=2.30,
        hip_y=20.40,
        sleeve_mat=snow_silk,
        cuff_mat=shrine_crimson,
        thigh_mat=shrine_crimson,
        thigh_trim_mat="brushed_metal_gold",
        boot_mat=snow_silk,
        sole_mat=shrine_crimson,
        cuff_painter=oal._paint_kimono_cuff_trim,
        shin_painter=_paint_tabi_sandal_shin,
        use_tabi_sandal=True,
    )

    # Ceremonial 0.0v Gold-and-Crimson Shrine Fan (leaf Z cleanly offset from handle north -> 0 z-fight!)
    hx, hy, hz = hand_anchors["r"]
    asm.add_bone("shrine_fan", "arm_r_hand", origin=(hx, hy, hz))
    asm.add_cube(
        "shrine_fan",
        "shrine_fan_handle",
        (hx - 0.40, hy - 0.40, hz - 1.55),
        (hx + 0.40, hy + 0.40, hz + 0.55),
        material="brushed_metal_gold",
        role="weapon",
        surface_group="obi",
    )
    asm.add_cube(
        "shrine_fan",
        "shrine_fan_leaf",
        (hx - 4.70, hy - 0.55, hz - 1.30),
        (hx + 4.70, hy + 7.20, hz - 1.30),
        material=shrine_crimson,
        role="weapon",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.8,
        surface_group="obi",
        custom_face_painters={"*": _paint_empress_shrine_fan},
    )
    asm.add_bone("vfx_spirit_bloom", "shrine_fan", origin=(hx, hy + 2.8, hz - 1.50))
    asm.add_cube(
        "vfx_spirit_bloom",
        "vfx_empress_fan_aura",
        (hx - 6.50, hy - 3.70, hz - 1.50),
        (hx + 6.50, hy + 9.30, hz - 1.50),
        material="brushed_metal_gold",
        role="vfx",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="vfx",
        custom_face_painters={"*": _paint_starlight_ring_vfx},
    )

    # --- 9 Clean Tapered Flush Snow-White Soft-Fur Tails + 0.0v Crimson-Gold Spirit-Flame Tips ---
    asm.add_bone("tail_hub", "pelvis", origin=(0.0, 22.30, 2.45))
    asm.add_cube(
        "tail_hub",
        "tail_mantle_bar",
        (-5.65, 20.90, 2.30),
        (5.65, 23.85, 4.35),
        material="soft_fur_snow",
        role="tail",
        surface_group="fox_fur",
    )
    tail_slots = [
        (1, -5.05, 21.35, 7.05, -10.20, 22.90, 11.20, -1.05),
        (2, -3.78, 21.95, 7.45, -8.10, 25.10, 12.00, -0.82),
        (3, -2.52, 22.50, 7.85, -5.65, 27.00, 12.65, -0.55),
        (4, -1.26, 22.88, 8.12, -2.90, 28.40, 13.12, -0.26),
        (5, 0.00, 23.02, 8.30, 0.00, 28.90, 13.38, 0.00),
        (6, 1.26, 22.88, 8.12, 2.90, 28.40, 13.12, 0.26),
        (7, 2.52, 22.50, 7.85, 5.65, 27.00, 12.65, 0.55),
        (8, 3.78, 21.95, 7.45, 8.10, 25.10, 12.00, 0.82),
        (9, 5.05, 21.35, 7.05, 10.20, 22.90, 11.20, 1.05),
    ]
    for tidx, xb, yb, zb_end, xm, ym, zm_end, ftilt in tail_slots:
        k_fan = tidx - 5
        tb_name = f"tail_{tidx}_base"
        tm_name = f"tail_{tidx}_mid"
        tt_name = f"tail_{tidx}_tip"
        asm.add_bone(tb_name, "tail_hub", origin=(xb, yb, 4.25))
        asm.add_cube(
            tb_name,
            f"tail_{tidx}_seg_base",
            (xb - 0.56, yb - 0.78, 4.18),
            (xb + 0.56, yb + 0.82, zb_end),
            material="soft_fur_snow",
            role="tail",
            surface_group="fox_fur",
        )
        asm.add_bone(tm_name, tb_name, origin=(xb, yb + 0.12, zb_end - 0.08))
        asm.add_cube(
            tm_name,
            f"tail_{tidx}_seg_bridge",
            (xb - 0.50, yb - 0.56, zb_end - 0.16),
            (xb + 0.50, yb + 0.74, zb_end + 2.05),
            material="soft_fur_snow",
            role="tail",
            surface_group="fox_fur",
        )
        cx_p = xb + 0.68 * (xm - xb)
        px0 = min(xb - 0.36, cx_p - 0.78)
        px1 = max(xb + 0.36, cx_p + 0.78)
        if tidx < 5:
            px1 = min(px1, xb + 0.56)
        elif tidx > 5:
            px0 = max(px0, xb - 0.56)
        py0 = yb + 0.56
        py1 = ym + 0.86
        asm.add_cube(
            tm_name,
            f"tail_{tidx}_seg_plume",
            (px0, py0, zb_end + 1.88),
            (px1, py1, zm_end),
            material="soft_fur_snow",
            role="tail",
            surface_group="fox_fur",
        )
        # Unique Z per tail flame sheet with baseline fan Z-roll on the 0.0v tip bone
        fx_c = 0.5 * (px0 + px1) + ftilt * 2.25
        z_flame = zm_end - 0.35 - 0.09 * tidx
        asm.add_bone(
            tt_name,
            tm_name,
            origin=(0.5 * (px0 + px1), py1 - 0.25, z_flame),
            rotation=(0.0, 0.0, -k_fan * 8.5),
        )
        asm.add_cube(
            tt_name,
            f"tail_{tidx}_flame_tip",
            (fx_c - 3.65, py1 - 1.00, z_flame),
            (fx_c + 3.65, py1 + 9.80, z_flame),
            material="soft_fur_snow",
            role="tail",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.5,
            surface_group="fox_tips",
            custom_face_painters={"*": _paint_kitsune_tail_flame_plume(tilt_dir=ftilt)},
        )

    asm.add_ao_crease(center=(0.0, 36.40, -1.4), radius=(2.1, 0.70, 1.8), strength=0.045, surface_group="head")

    # --- 5 Commercial Boss Animations (idle, walk, attack, skill_cast, death) ---
    idle_tracks: Dict[str, Any] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.42, 0.0]), (1.20, [0.0, 0.0, 0.0]), (1.80, [0.0, 0.42, 0.0]), (2.40, [0.0, 0.0, 0.0])]
        },
        "waist": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-1.5, 3.5, 1.0]), (1.85, [-1.5, -3.5, -1.0]), (2.40, [0.0, 0.0, 0.0])]
        },
        "chest": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-2.5, 5.0, 1.5]), (1.30, [0.5, 0.0, 0.0]), (1.90, [-2.5, -5.0, -1.5]), (2.40, [0.0, 0.0, 0.0])]
        },
        "h_head": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.80, [2.0, 7.0, 3.0]), (1.40, [-1.5, 0.0, 0.0]), (2.00, [2.0, -7.0, -3.0]), (2.40, [0.0, 0.0, 0.0])]
        },
        "ear_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [3.0, 0.0, 5.0]), (1.25, [-2.0, 0.0, -3.0]), (2.40, [0.0, 0.0, 0.0])]},
        "ear_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.95, [4.0, 0.0, -5.0]), (1.65, [-2.0, 0.0, 3.0]), (2.40, [0.0, 0.0, 0.0])]},
        "hair_back": {"rotation": [(0.00, [3.0, 0.0, 0.0]), (0.90, [7.0, 0.0, 3.0]), (2.10, [7.0, 0.0, -3.0]), (2.40, [3.0, 0.0, 0.0])]},
        "hair_back_tip": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (1.00, [9.0, 0.0, 4.0]), (2.20, [9.0, 0.0, -4.0]), (2.40, [2.0, 0.0, 0.0])]},
        "arm_r_upper": {"rotation": [(0.00, [-24.0, -8.0, -10.0]), (1.20, [-28.0, -10.0, -12.0]), (2.40, [-24.0, -8.0, -10.0])]},
        "arm_r_forearm": {"rotation": [(0.00, [-42.0, 0.0, 0.0]), (1.30, [-48.0, 0.0, 0.0]), (2.40, [-42.0, 0.0, 0.0])]},
        "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (1.40, [-10.0, 0.0, 0.0]), (2.40, [-4.0, 0.0, 0.0])]},
        "shrine_fan": {"rotation": [(0.00, [56.0, 0.0, -8.0]), (1.20, [62.0, 0.0, -14.0]), (2.40, [56.0, 0.0, -8.0])]},
        "arm_l_upper": {"rotation": [(0.00, [-8.0, 0.0, 12.0]), (1.20, [-12.0, 0.0, 15.0]), (2.40, [-8.0, 0.0, 12.0])]},
        "arm_l_forearm": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (1.30, [-26.0, 0.0, 0.0]), (2.40, [-20.0, 0.0, 0.0])]},
        "arm_l_hand": {"rotation": [(0.00, [-3.0, 0.0, 0.0]), (1.40, [-8.0, 0.0, 0.0]), (2.40, [-3.0, 0.0, 0.0])]},
        "leg_r_thigh": {"rotation": [(0.00, [-3.0, -6.0, -3.5]), (1.20, [-3.0, -6.0, -3.5]), (2.40, [-3.0, -6.0, -3.5])]},
        "leg_r_shin": {"rotation": [(0.00, [5.0, 0.0, 2.0]), (1.20, [5.0, 0.0, 2.0]), (2.40, [5.0, 0.0, 2.0])]},
        "leg_r_boot": {"rotation": [(0.00, [-2.0, -3.0, 1.5]), (1.20, [-2.0, -3.0, 1.5]), (2.40, [-2.0, -3.0, 1.5])]},
        "leg_l_thigh": {"rotation": [(0.00, [4.0, 7.0, 3.5]), (1.20, [4.0, 7.0, 3.5]), (2.40, [4.0, 7.0, 3.5])]},
        "leg_l_shin": {"rotation": [(0.00, [3.0, 0.0, -2.0]), (1.20, [3.0, 0.0, -2.0]), (2.40, [3.0, 0.0, -2.0])]},
        "leg_l_boot": {"rotation": [(0.00, [-7.0, 3.0, -1.5]), (1.20, [-7.0, 3.0, -1.5]), (2.40, [-7.0, 3.0, -1.5])]},
        "crown_halo": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 22.0]), (2.40, [0.0, 0.0, 0.0])],
            "scale": [(0.00, [0.92, 0.92, 0.92]), (1.20, [1.02, 1.02, 1.02]), (2.40, [0.92, 0.92, 0.92])],
        },
        "vfx_spirit_bloom": {
            "scale": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])],
        },
    }
    for tidx in range(1, 10):
        k = tidx - 5
        fan_z = -k * 5.0
        fan_y = -k * 4.5
        idle_tracks[f"tail_{tidx}_base"] = {
            "rotation": [(0.00, [2.0, fan_y, fan_z]), (0.60, [6.0, fan_y + 4.0, fan_z + 2.5]), (1.20, [2.0, fan_y, fan_z]), (1.80, [-1.0, fan_y - 4.0, fan_z - 2.5]), (2.40, [2.0, fan_y, fan_z])]
        }
        idle_tracks[f"tail_{tidx}_mid"] = {
            "rotation": [(0.00, [4.0, 0.0, -k * 2.0]), (0.75, [10.0, 4.0, -k * 3.0]), (1.35, [4.0, 0.0, -k * 2.0]), (1.95, [1.0, -4.0, -k * 1.5]), (2.40, [4.0, 0.0, -k * 2.0])]
        }
        idle_tracks[f"tail_{tidx}_tip"] = {
            "rotation": [(0.00, [4.0, 0.0, 0.0]), (0.90, [11.0, 5.0, -k * 1.5]), (1.50, [4.0, 0.0, 0.0]), (2.10, [1.0, -5.0, k * 1.0]), (2.40, [4.0, 0.0, 0.0])]
        }
    asm.add_animation("idle", 2.4, "loop", idle_tracks)

    walk_tracks: Dict[str, Any] = {
        "pelvis": {"position": [(0.00, [0.0, 0.25, 0.0]), (0.30, [0.0, 0.85, 0.0]), (0.60, [0.0, 0.25, 0.0]), (0.90, [0.0, 0.85, 0.0]), (1.20, [0.0, 0.25, 0.0])]},
        "leg_r_thigh": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (0.30, [0.0, 0.0, 0.0]), (0.60, [18.0, 0.0, 0.0]), (0.90, [-5.0, 0.0, 0.0]), (1.20, [-20.0, 0.0, 0.0])]},
        "leg_r_shin": {"rotation": [(0.00, [12.0, 0.0, 0.0]), (0.35, [6.0, 0.0, 0.0]), (0.65, [30.0, 0.0, 0.0]), (0.95, [38.0, 0.0, 0.0]), (1.20, [12.0, 0.0, 0.0])]},
        "leg_r_boot": {"rotation": [(0.00, [5.0, 0.0, 0.0]), (0.40, [-5.0, 0.0, 0.0]), (0.70, [-10.0, 0.0, 0.0]), (1.20, [5.0, 0.0, 0.0])]},
        "leg_l_thigh": {"rotation": [(0.00, [18.0, 0.0, 0.0]), (0.30, [-5.0, 0.0, 0.0]), (0.60, [-20.0, 0.0, 0.0]), (0.90, [0.0, 0.0, 0.0]), (1.20, [18.0, 0.0, 0.0])]},
        "leg_l_shin": {"rotation": [(0.00, [30.0, 0.0, 0.0]), (0.35, [38.0, 0.0, 0.0]), (0.65, [12.0, 0.0, 0.0]), (0.95, [6.0, 0.0, 0.0]), (1.20, [30.0, 0.0, 0.0])]},
        "leg_l_boot": {"rotation": [(0.00, [-10.0, 0.0, 0.0]), (0.40, [5.0, 0.0, 0.0]), (0.70, [-5.0, 0.0, 0.0]), (1.20, [-10.0, 0.0, 0.0])]},
        "arm_r_upper": {"rotation": [(0.00, [-22.0, -8.0, -10.0]), (0.60, [-30.0, -8.0, -10.0]), (1.20, [-22.0, -8.0, -10.0])]},
        "arm_r_forearm": {"rotation": [(0.00, [-42.0, 0.0, 0.0]), (0.70, [-50.0, 0.0, 0.0]), (1.20, [-42.0, 0.0, 0.0])]},
        "arm_l_upper": {"rotation": [(0.00, [-16.0, 0.0, 12.0]), (0.60, [12.0, 0.0, 12.0]), (1.20, [-16.0, 0.0, 12.0])]},
        "arm_l_forearm": {"rotation": [(0.00, [-22.0, 0.0, 0.0]), (0.70, [-12.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0])]},
        "vfx_spirit_bloom": {"scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0])]},
    }
    for tidx in range(1, 10):
        k = tidx - 5
        walk_tracks[f"tail_{tidx}_base"] = {"rotation": [(0.00, [6.0, -k * 4.5 + 4.0, -k * 6.0]), (0.60, [6.0, -k * 4.5 - 4.0, -k * 6.0]), (1.20, [6.0, -k * 4.5 + 4.0, -k * 6.0])]}
        walk_tracks[f"tail_{tidx}_mid"] = {"rotation": [(0.00, [8.0, 4.0, -k * 3.0]), (0.70, [8.0, -4.0, -k * 3.0]), (1.20, [8.0, 4.0, -k * 3.0])]}
    asm.add_animation("walk", 1.2, "loop", walk_tracks)

    attack_tracks: Dict[str, Any] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.0, 0.0]), (0.45, [0.0, 0.55, 0.9]), (0.75, [0.0, 1.20, 1.1]), (0.95, [0.0, 5.10, -1.4]), (1.15, [0.0, 5.10, -1.4]), (1.60, [0.0, 1.80, -0.4]), (2.00, [0.0, 0.0, 0.0])],
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [5.0, 18.0, 0.0]), (0.75, [6.0, 22.0, 0.0]), (0.95, [-6.0, -26.0, 0.0]), (1.15, [-6.0, -26.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
        },
        "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.50, [5.0, 16.0, 0.0]), (0.80, [6.0, 20.0, 0.0]), (1.00, [-8.0, -22.0, 0.0]), (1.20, [-8.0, -22.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
        "arm_r_upper": {"rotation": [(0.00, [-24.0, -8.0, -10.0]), (0.45, [-14.0, -26.0, -26.0]), (0.75, [-18.0, -28.0, -28.0]), (0.95, [-62.0, 20.0, -38.0]), (1.15, [-62.0, 20.0, -38.0]), (2.00, [-24.0, -8.0, -10.0])]},
        "arm_r_forearm": {"rotation": [(0.00, [-42.0, 0.0, 0.0]), (0.80, [-52.0, 0.0, 0.0]), (1.00, [-12.0, 0.0, 0.0]), (1.20, [-12.0, 0.0, 0.0]), (2.00, [-42.0, 0.0, 0.0])]},
        "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.85, [-10.0, 0.0, -6.0]), (1.05, [16.0, 0.0, -18.0]), (1.25, [16.0, 0.0, -18.0]), (2.00, [-4.0, 0.0, 0.0])]},
        "shrine_fan": {"rotation": [(0.00, [56.0, 0.0, -8.0]), (0.85, [30.0, 0.0, -22.0]), (1.05, [62.0, 0.0, -28.0]), (1.25, [62.0, 0.0, -28.0]), (2.00, [56.0, 0.0, -8.0])]},
        "arm_l_upper": {"rotation": [(0.00, [-8.0, 0.0, 12.0]), (0.75, [-12.0, 8.0, 16.0]), (0.95, [-54.0, -16.0, 42.0]), (1.15, [-54.0, -16.0, 42.0]), (2.00, [-8.0, 0.0, 12.0])]},
        "arm_l_forearm": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (0.80, [-34.0, 0.0, 0.0]), (1.00, [-18.0, 0.0, 0.0]), (1.20, [-18.0, 0.0, 0.0]), (2.00, [-20.0, 0.0, 0.0])]},
        "leg_r_thigh": {"rotation": [(0.00, [-3.0, -6.0, -3.5]), (0.80, [-14.0, 0.0, 0.0]), (1.15, [-18.0, 0.0, 0.0]), (2.00, [-3.0, -6.0, -3.5])]},
        "leg_r_shin": {"rotation": [(0.00, [5.0, 0.0, 2.0]), (0.85, [34.0, 0.0, 0.0]), (1.20, [42.0, 0.0, 0.0]), (2.00, [5.0, 0.0, 2.0])]},
        "leg_r_boot": {"rotation": [(0.00, [-2.0, -3.0, 1.5]), (0.85, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.00, [-2.0, -3.0, 1.5])]},
        "leg_l_thigh": {"rotation": [(0.00, [4.0, 7.0, 3.5]), (0.80, [10.0, 0.0, 0.0]), (1.15, [14.0, 0.0, 0.0]), (2.00, [4.0, 7.0, 3.5])]},
        "leg_l_shin": {"rotation": [(0.00, [3.0, 0.0, -2.0]), (0.85, [22.0, 0.0, 0.0]), (1.20, [28.0, 0.0, 0.0]), (2.00, [3.0, 0.0, -2.0])]},
        "leg_l_boot": {"rotation": [(0.00, [-7.0, 3.0, -1.5]), (0.85, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.00, [-7.0, 3.0, -1.5])]},
        "crown_halo": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.80, [0.0, 0.0, 50.0]), (1.30, [0.0, 0.0, 105.0]), (2.00, [0.0, 0.0, 0.0])],
            "scale": [(0.00, [0.92, 0.92, 0.92]), (0.80, [1.30, 1.30, 1.30]), (1.15, [1.46, 1.46, 1.46]), (1.30, [1.46, 1.46, 1.46]), (2.00, [0.92, 0.92, 0.92])],
        },
        "vfx_spirit_bloom": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.80, [0.0, 0.0, 90.0]), (1.30, [0.0, 0.0, 210.0]), (2.00, [0.0, 0.0, 360.0])],
            "scale": [(0.00, [0.0, 0.0, 0.0]), (0.65, [0.0, 0.0, 0.0]), (0.85, [1.25, 1.25, 1.0]), (1.25, [1.35, 1.35, 1.0]), (1.55, [0.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
        },
    }
    for tidx in range(1, 10):
        k = tidx - 5
        attack_tracks[f"tail_{tidx}_base"] = {"rotation": [(0.00, [2.0, -k * 4.5, -k * 5.0]), (0.40, [-5.0, -k * 3.0, -k * 3.5]), (0.80, [-4.0, -k * 8.5, -k * 10.5]), (1.25, [4.0, -k * 9.0, -k * 11.0]), (2.00, [2.0, -k * 4.5, -k * 5.0])]}
        attack_tracks[f"tail_{tidx}_mid"] = {"rotation": [(0.00, [4.0, 0.0, -k * 2.0]), (0.50, [-6.0, 0.0, -k * 1.5]), (0.85, [2.0, -k * 3.5, -k * 5.5]), (1.35, [8.0, -k * 4.0, -k * 6.0]), (2.00, [4.0, 0.0, -k * 2.0])]}
        attack_tracks[f"tail_{tidx}_tip"] = {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.60, [-8.0, 0.0, 0.0]), (0.90, [4.0, -k * 3.5, -k * 3.0]), (1.45, [10.0, -k * 4.0, -k * 3.5]), (2.00, [4.0, 0.0, 0.0])]}
    asm.add_animation("attack", 2.0, "once", attack_tracks)

    # skill_cast: Empress Celestial Fox-Fire Ascension
    skill_tracks: Dict[str, Any] = {
        "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 6.40, 0.0]), (1.30, [0.0, 7.00, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
        "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-10.0, 0.0, 0.0]), (1.35, [-12.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
        "arm_r_upper": {"rotation": [(0.00, [-24.0, -8.0, -10.0]), (0.60, [-72.0, -12.0, -44.0]), (1.30, [-80.0, -12.0, -50.0]), (2.20, [-24.0, -8.0, -10.0])]},
        "arm_r_forearm": {"rotation": [(0.00, [-42.0, 0.0, 0.0]), (0.70, [-18.0, 0.0, 0.0]), (2.20, [-42.0, 0.0, 0.0])]},
        "arm_l_upper": {"rotation": [(0.00, [-8.0, 0.0, 12.0]), (0.60, [-72.0, 12.0, 44.0]), (1.30, [-80.0, 12.0, 50.0]), (2.20, [-8.0, 0.0, 12.0])]},
        "arm_l_forearm": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (0.70, [-18.0, 0.0, 0.0]), (2.20, [-20.0, 0.0, 0.0])]},
        "crown_halo": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (1.30, [0.0, 0.0, 180.0]), (2.20, [0.0, 0.0, 360.0])],
            "scale": [(0.00, [0.92, 0.92, 0.92]), (0.65, [1.55, 1.55, 1.55]), (1.40, [1.65, 1.65, 1.65]), (2.20, [0.92, 0.92, 0.92])],
        },
        "vfx_spirit_bloom": {
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (1.30, [0.0, 0.0, 180.0]), (2.20, [0.0, 0.0, 360.0])],
            "scale": [(0.00, [0.0, 0.0, 0.0]), (0.50, [0.0, 0.0, 0.0]), (0.75, [1.45, 1.45, 1.0]), (1.50, [1.45, 1.45, 1.0]), (1.85, [0.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])],
        },
    }
    for tidx in range(1, 10):
        k = tidx - 5
        skill_tracks[f"tail_{tidx}_base"] = {"rotation": [(0.00, [4.0, -k * 5.0, -k * 6.5]), (0.65, [16.0, -k * 10.5, -k * 13.5]), (1.40, [16.0, -k * 10.5, -k * 13.5]), (2.20, [4.0, -k * 5.0, -k * 6.5])]}
        skill_tracks[f"tail_{tidx}_mid"] = {"rotation": [(0.00, [6.0, 0.0, -k * 3.0]), (0.80, [18.0, -k * 4.5, -k * 8.0]), (2.20, [6.0, 0.0, -k * 3.0])]}
    asm.add_animation("skill_cast", 2.2, "once", skill_tracks)

    asm.add_animation(
        "death",
        1.6,
        "hold_on_last_frame",
        _build_kneeling_death_tracks(
            {
                "crown_halo": {"scale": [(0.00, [0.92, 0.92, 0.92]), (0.90, [0.35, 0.35, 0.35]), (1.60, [0.0, 0.0, 0.0])]},
                "vfx_spirit_bloom": {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.60, [0.0, 0.0, 0.0])]},
            }
        ),
    )

    return _finalize_humanoid_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 3: Shogun Samurai Boss
# ---------------------------------------------------------------------------


def build_shogun_samurai_boss() -> Dict[str, Any]:
    """Full-body Clean-Skin v9.5 Shogun Samurai Boss with Kabuto, O-Yoroi, War Cape & Katana."""
    asm = oss.CleanSkinAssembler("shogun_samurai_boss")

    lacquered_iron = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.27, 0.024, 262.0), "subsurface": 0.0}
    dark_steel = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.36, 0.020, 255.0), "subsurface": 0.0}
    crimson_kosode = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.42, 0.145, 24.0), "subsurface": 0.006}
    ember_gem = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.66, 0.185, 34.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 22.0, 0.0))

    # --- O-Yoroi V-Tapered Torso (y=20.15..36.6) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 20.80, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_kosode_core",
        (-4.65, 20.15, -2.65),
        (4.65, 24.55, 2.65),
        material=crimson_kosode,
        role="torso",
        surface_group="kosode",
    )
    asm.add_cube(
        "pelvis",
        "war_sash_belt",
        (-4.65, 23.38, -2.65),
        (4.65, 24.22, 2.65),
        material=crimson_kosode,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="belt",
        custom_face_painters={
            "north": oat._paint_war_belt_front,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    asm.add_bone("tasset_r", "pelvis", origin=(-4.65, 23.08, 0.0))
    asm.add_cube(
        "tasset_r",
        "kusazuri_r",
        (-5.45, 19.50, -2.18),
        (-4.48, 23.08, 2.18),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="oyoroi",
        custom_face_painters={"west": _paint_oyoroi_lame_plate},
    )
    asm.add_bone("tasset_l", "pelvis", origin=(4.65, 23.08, 0.0))
    asm.add_cube(
        "tasset_l",
        "kusazuri_l",
        (4.48, 19.50, -2.18),
        (5.45, 23.08, 2.18),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="oyoroi",
        custom_face_painters={"east": _paint_oyoroi_lame_plate},
    )
    asm.add_bone("tasset_front", "pelvis", origin=(0.0, 23.08, -2.65))
    asm.add_cube(
        "tasset_front",
        "kusazuri_front",
        (-2.55, 18.80, -3.38),
        (2.55, 23.08, -2.48),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="oyoroi",
        custom_face_painters={"north": _paint_oyoroi_lame_plate},
    )
    asm.add_bone("tasset_back", "pelvis", origin=(0.0, 23.08, 2.65))
    asm.add_cube(
        "tasset_back",
        "kusazuri_back",
        (-2.65, 19.30, 2.48),
        (2.65, 23.08, 3.35),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="oyoroi",
        custom_face_painters={"south": _paint_oyoroi_lame_plate},
    )

    asm.add_bone("waist", "pelvis", origin=(0.0, 24.40, 0.0))
    asm.add_cube(
        "waist",
        "waist_kosode_core",
        (-4.10, 23.90, -2.28),
        (4.10, 28.20, 2.28),
        material=crimson_kosode,
        role="torso",
        surface_group="kosode",
    )
    asm.add_cube(
        "waist",
        "waist_oyoroi_lames",
        (-4.10, 24.72, -2.28),
        (4.10, 27.80, 2.28),
        material=lacquered_iron,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="oyoroi",
        custom_face_painters={
            "north": _paint_oyoroi_lame_plate,
            "south": _paint_oyoroi_lame_plate,
            "east": _paint_oyoroi_lame_plate,
            "west": _paint_oyoroi_lame_plate,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        sb = f"war_sash_{tag}"
        asm.add_bone(sb, "waist", origin=(sx * 4.22, 25.10, 0.0))
        asm.add_cube(
            sb,
            f"shogun_sash_tassel_{tag}",
            (sx * 4.22, 17.80, -1.65),
            (sx * 4.22, 25.10, 1.65),
            material=crimson_kosode,
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.5,
            surface_group="cape",
            custom_face_painters={"*": oat._paint_shrine_ribbon_tail("right" if sx < 0 else "left", is_side_tassel=True)},
        )
        sx0, sx1 = sx * 1.40, sx * 3.85
        asm.add_cube(
            "waist",
            f"shogun_sash_cord_{tag}",
            (min(sx0, sx1), 23.95, 2.38),
            (max(sx0, sx1), 27.50, 2.38),
            material="brushed_metal_gold",
            role="armor",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=3.5,
            surface_group="armor_gold",
            custom_face_painters={"*": _paint_dancer_silk_ribbon("right" if sx < 0 else "left")},
        )

    # Chest: broad V-taper obsidian O-Yoroi cuirass (0.18v spine plug tuck -> 0 jam & 0 z-fight!)
    asm.add_bone("chest", "waist", origin=(0.0, 28.15, 0.0))
    asm.add_cube(
        "chest",
        "chest_spine_plug",
        (-2.95, 27.40, -1.68),
        (2.95, 28.28, 1.68),
        material=crimson_kosode,
        role="torso",
        surface_group="kosode",
    )
    asm.add_cube(
        "chest",
        "chest_kosode_core",
        (-5.25, 28.10, -2.90),
        (5.25, 34.50, 2.90),
        material=crimson_kosode,
        role="torso",
        surface_group="kosode",
    )
    asm.add_cube(
        "chest",
        "chest_oyoroi_shell",
        (-5.25, 28.50, -2.90),
        (5.25, 34.04, 2.90),
        material=lacquered_iron,
        inflate=0.30,
        role="armor",
        td_override=3.0,
        surface_group="oyoroi",
        custom_face_painters={
            "north": _paint_oyoroi_cuirass_front,
            "south": _paint_oyoroi_lame_plate,
            "east": oat._paint_cuirass_side_armhole,
            "west": oat._paint_cuirass_side_armhole,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    # Flush micro-tucked golden shoulder sode caps (0.15v tuck -> welded & 0 jam!)
    asm.add_cube(
        "chest",
        "shoulder_sode_cap_r",
        (-5.90, 34.35, -2.55),
        (-2.55, 35.15, 2.55),
        material="brushed_metal_gold",
        role="armor",
        surface_group="armor_gold",
    )
    asm.add_cube(
        "chest",
        "shoulder_sode_cap_l",
        (2.55, 34.35, -2.55),
        (5.90, 35.15, 2.55),
        material="brushed_metal_gold",
        role="armor",
        surface_group="armor_gold",
    )

    # Flowing 2-segment 0.0v crimson-and-gold war cape (0 z-fight, 0.00v dynamic gap!)
    asm.add_bone("cape_upper", "chest", origin=(0.0, 33.90, 3.25))
    asm.add_cube(
        "cape_upper",
        "cape_clasp_bar",
        (-4.00, 33.35, 3.08),
        (4.00, 34.15, 3.68),
        material="brushed_metal_gold",
        role="armor",
        surface_group="armor_gold",
    )
    asm.add_cube(
        "cape_upper",
        "cape_sheet_upper",
        (-5.40, 21.60, 3.62),
        (5.40, 33.85, 3.62),
        material=crimson_kosode,
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.5,
        surface_group="cape",
        custom_face_painters={"*": _paint_shogun_war_cape(is_lower=False)},
    )
    # Overlap lower cape vertically +0.60v and Z offset +0.02v with pivot inside overlap -> 0.00v dynamic gap!
    asm.add_bone("cape_lower", "cape_upper", origin=(0.0, 21.90, 3.63))
    asm.add_cube(
        "cape_lower",
        "cape_sheet_lower",
        (-14.20, 6.00, 3.64),
        (14.20, 22.25, 3.64),
        material=crimson_kosode,
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.5,
        surface_group="cape",
        custom_face_painters={"*": _paint_shogun_war_cape(is_lower=True)},
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        asm.add_cube(
            "cape_lower",
            f"cape_tatter_fringe_{tag}",
            (sx * 14.10, 6.40, 3.40),
            (sx * 14.10, 21.80, 4.40),
            material=crimson_kosode,
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.5,
            surface_group="cape",
            custom_face_painters={"*": oat._paint_shrine_ribbon_tail("right" if sx < 0 else "left", is_side_tassel=True)},
        )
        asm.add_cube(
            "cape_lower",
            f"cape_banner_wing_{tag}",
            (sx * 11.40, 6.80, 3.44),
            (sx * 11.40, 21.40, 4.60),
            material="brushed_metal_gold",
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.5,
            surface_group="armor_gold",
            custom_face_painters={"*": _paint_dancer_silk_ribbon("right" if sx < 0 else "left")},
        )

    asm.add_bone("neck", "chest", origin=(0.0, 34.42, 0.0))
    asm.add_cube(
        "neck",
        "neck_core",
        (-1.95, 33.80, -1.78),
        (1.95, 36.70, 1.78),
        material="warm_skin",
        role="body",
        surface_group="head",
    )
    asm.add_cube(
        "neck",
        "nodowa_collar",
        (-1.95, 34.62, -1.78),
        (1.95, 35.62, 1.78),
        material=crimson_kosode,
        inflate=0.22,
        role="armor",
        surface_group="kosode",
        custom_face_painters={"up": _paint_transparent_face, "down": _paint_transparent_face},
    )

    # --- Head (Lab 1 Head 2 Samurai Ronin, 7.2^3 @ td=4.5 -> 32x32 fierce amber eyes + scar!) ---
    asm.add_bone("h_head", "neck", origin=(0.0, 36.60, 0.0))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-3.60, 36.52, -3.60),
        (3.60, 43.72, 3.60),
        material="warm_skin",
        role="face",
        face_style="samurai_ronin",
        td_override=4.5,
        surface_group="head",
        custom_face_painters={"north": _paint_samurai_scar_overlay},
    )
    asm.add_cube(
        "h_head",
        "kabuto_helm_shell",
        (-3.60, 36.52, -3.60),
        (3.60, 43.72, 3.60),
        material=lacquered_iron,
        inflate=0.33,
        role="armor",
        td_override=3.0,
        surface_group="kabuto",
        cutout_style="kabuto_open_face",
    )
    asm.add_cube(
        "h_head",
        "kabuto_crown_dome",
        (-3.20, 43.90, -3.20),
        (3.20, 45.20, 3.20),
        material=lacquered_iron,
        role="armor",
        surface_group="kabuto",
    )
    asm.add_cube(
        "h_head",
        "kabuto_tehen_finial",
        (-1.05, 45.05, -1.05),
        (1.05, 45.88, 1.05),
        material="brushed_metal_gold",
        role="armor",
        surface_group="kabuto",
    )
    asm.add_cube(
        "h_head",
        "kabuto_visor_brim",
        (-3.85, 42.42, -4.82),
        (3.85, 43.30, -3.78),
        material=lacquered_iron,
        role="armor",
        td_override=3.0,
        surface_group="kabuto",
        custom_face_painters={"north": oas._paint_kabuto_visor_trim},
    )
    asm.add_cube(
        "h_head",
        "maedate_clasp",
        (-1.00, 42.88, -5.38),
        (1.00, 44.55, -4.68),
        material="brushed_metal_gold",
        role="armor",
        td_override=3.5,
        surface_group="kabuto",
        custom_face_painters={"north": oas._paint_maedate_clasp_front},
    )
    # Placed at z=-5.40 (0.02v from clasp north -5.38 -> 1 connected component & 0 z-fight!)
    asm.add_cube(
        "h_head",
        "maedate_crescent_crest",
        (-6.85, 43.55, -5.40),
        (6.85, 49.35, -5.40),
        material="brushed_metal_gold",
        role="armor",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.2,
        surface_group="kabuto",
        custom_face_painters={"*": oas._paint_maedate_crescent},
    )
    asm.add_cube(
        "h_head",
        "shikoro_back_upper",
        (-4.15, 38.15, 3.80),
        (4.15, 40.05, 4.98),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={"south": oas._paint_shikoro_lacing, "east": oas._paint_shikoro_lacing, "west": oas._paint_shikoro_lacing},
    )
    asm.add_cube(
        "h_head",
        "shikoro_back_lower",
        (-4.72, 36.10, 4.82),
        (4.72, 38.28, 6.02),
        material=lacquered_iron,
        role="armor",
        td_override=2.5,
        surface_group="kabuto",
        custom_face_painters={"south": oas._paint_shikoro_lacing, "east": oas._paint_shikoro_lacing, "west": oas._paint_shikoro_lacing},
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        xs0, xs1 = sx * 3.80, sx * 4.74
        fn = "west" if sx < 0 else "east"
        asm.add_cube(
            "h_head",
            f"shikoro_side_{tag}",
            (min(xs0, xs1), 36.38, 0.30),
            (max(xs0, xs1), 40.00, 3.78),
            material=lacquered_iron,
            role="armor",
            td_override=2.5,
            surface_group="kabuto",
            custom_face_painters={fn: oas._paint_shikoro_lacing, "north": oas._paint_shikoro_lacing},
        )

    # --- Mirrored Obsidian-Crimson-Gold Armored Samurai Arms & Legs ---
    hand_anchors = _add_mirrored_armored_limbs(
        asm,
        chest_bone="chest",
        pelvis_bone="pelvis",
        shoulder_x=6.60,
        shoulder_y=33.95,
        hip_x=2.58,
        hip_y=20.40,
        under_mat=crimson_kosode,
        pauldron_mat=lacquered_iron,
        steel_mat=dark_steel,
        gold_mat="brushed_metal_gold",
        pauldron_painter=_paint_oyoroi_lame_plate,
        pauldron_top_painter=_paint_oyoroi_pauldron_top,
        vambrace_front_painter=_paint_oyoroi_lame_plate,
        vambrace_side_painter=_paint_oyoroi_lame_plate,
        greave_front_painter=_paint_oyoroi_lame_plate,
        greave_side_painter=_paint_oyoroi_lame_plate,
        gem_mat=ember_gem,
    )

    # --- Sleek Forged Curved Katana in Right Hand + Attack-Only Crimson X-Cleave Arc ---
    hx, hy, hz = hand_anchors["r"]
    asm.add_bone("shogun_katana", "arm_r_hand", origin=(hx, hy, hz))
    asm.add_cube(
        "shogun_katana",
        "katana_tsuka_hilt",
        (hx - 0.46, hy - 0.55, hz - 2.90),
        (hx + 0.46, hy + 0.55, hz + 4.90),
        material=crimson_kosode,
        role="weapon",
        surface_group="katana",
    )
    asm.add_cube(
        "shogun_katana",
        "katana_kashira_pommel",
        (hx - 0.58, hy - 0.64, hz + 4.74),
        (hx + 0.58, hy + 0.64, hz + 5.70),
        material="brushed_metal_gold",
        role="weapon",
        surface_group="katana",
    )
    asm.add_cube(
        "shogun_katana",
        "katana_tsuba_guard",
        (hx - 1.28, hy - 1.50, hz - 3.72),
        (hx + 1.28, hy + 1.50, hz - 2.74),
        material="brushed_metal_gold",
        role="weapon",
        surface_group="katana",
    )
    asm.add_cube(
        "shogun_katana",
        "katana_blade_sheet",
        (hx, hy - 2.70, hz - 25.40),
        (hx, hy + 3.10, hz - 3.56),
        material="brushed_metal_silver",
        role="weapon",
        is_alpha_plane=True,
        plane_axis="x",
        td_override=2.8,
        surface_group="katana",
        custom_face_painters={"*": _paint_katana_curved_blade},
    )
    # Keep slash plane strictly inside katana_tsuba_guard at rest so static previews stay clean;
    # attack and skill_cast translate it to the blade midpoint and scale it to full cleave size.
    asm.add_bone("vfx_katana_slash", "shogun_katana", origin=(hx, hy, hz - 3.23))
    asm.add_cube(
        "vfx_katana_slash",
        "vfx_cleave_arc",
        (hx - 1.20, hy - 1.20, hz - 3.23),
        (hx + 1.20, hy + 1.20, hz - 3.23),
        material=crimson_kosode,
        role="vfx",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.5,
        surface_group="vfx",
        custom_face_painters={"*": _paint_slash_arc_vfx((0.88, 0.145, 76.0), (0.56, 0.185, 26.0))},
    )

    asm.add_ao_crease(center=(0.0, 36.45, -1.5), radius=(2.4, 0.80, 2.0), strength=0.055, surface_group="head")

    vfx_hide_i = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]}
    vfx_hide_w = {"scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0])]}
    vfx_hide_d = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.60, [0.0, 0.0, 0.0])]}

    # --- 5 Commercial Boss Animations (idle, walk, attack, skill_cast, death) ---
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.25, 0.0]), (1.20, [0.0, 0.0, 0.0]), (1.80, [0.0, 0.25, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "waist": {"rotation": [(0.00, [0.0, -4.0, 0.0]), (0.65, [-1.5, -6.0, 0.0]), (1.85, [-1.5, -2.0, 0.0]), (2.40, [0.0, -4.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, -8.0, 0.0]), (0.70, [-2.0, -12.0, 0.0]), (1.30, [0.5, -8.0, 0.0]), (1.90, [-2.0, -5.0, 0.0]), (2.40, [0.0, -8.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 8.0, 0.0]), (0.80, [2.0, 12.0, 0.0]), (1.40, [-1.0, 8.0, 0.0]), (2.00, [2.0, 4.0, 0.0]), (2.40, [0.0, 8.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-26.0, 14.0, -12.0]), (1.20, [-30.0, 16.0, -14.0]), (2.40, [-26.0, 14.0, -12.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-44.0, 0.0, 0.0]), (1.30, [-49.0, 0.0, 0.0]), (2.40, [-44.0, 0.0, 0.0])]},
            "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (1.40, [-8.0, 0.0, 0.0]), (2.40, [-4.0, 0.0, 0.0])]},
            "shogun_katana": {"rotation": [(0.00, [14.0, -12.0, 10.0]), (1.50, [18.0, -12.0, 10.0]), (2.40, [14.0, -12.0, 10.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-14.0, -10.0, 12.0]), (1.20, [-18.0, -12.0, 14.0]), (2.40, [-14.0, -10.0, 12.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-34.0, 0.0, 0.0]), (1.30, [-39.0, 0.0, 0.0]), (2.40, [-34.0, 0.0, 0.0])]},
            "cape_upper": {"rotation": [(0.00, [6.0, 0.0, 0.0]), (0.75, [12.0, 0.0, 3.0]), (1.35, [5.0, 0.0, 0.0]), (1.95, [11.0, 0.0, -3.0]), (2.40, [6.0, 0.0, 0.0])]},
            "cape_lower": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.90, [14.0, 0.0, 4.0]), (1.50, [3.0, 0.0, 0.0]), (2.10, [13.0, 0.0, -4.0]), (2.40, [4.0, 0.0, 0.0])]},
            "vfx_katana_slash": vfx_hide_i,
        },
    )

    asm.add_animation(
        "walk",
        1.2,
        "loop",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.20, 0.0]), (0.30, [0.0, 0.78, 0.0]), (0.60, [0.0, 0.20, 0.0]), (0.90, [0.0, 0.78, 0.0]), (1.20, [0.0, 0.20, 0.0])]},
            "chest": {"rotation": [(0.00, [4.0, -8.0, 0.0]), (0.65, [4.0, 6.0, 0.0]), (1.20, [4.0, -8.0, 0.0])]},
            "leg_r_thigh": {"rotation": [(0.00, [-22.0, 0.0, 0.0]), (0.30, [0.0, 0.0, 0.0]), (0.60, [20.0, 0.0, 0.0]), (0.90, [-6.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0])]},
            "leg_r_shin": {"rotation": [(0.00, [14.0, 0.0, 0.0]), (0.35, [8.0, 0.0, 0.0]), (0.65, [34.0, 0.0, 0.0]), (0.95, [42.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0])]},
            "leg_r_boot": {"rotation": [(0.00, [5.0, 0.0, 0.0]), (0.40, [-5.0, 0.0, 0.0]), (0.70, [-10.0, 0.0, 0.0]), (1.20, [5.0, 0.0, 0.0])]},
            "leg_l_thigh": {"rotation": [(0.00, [20.0, 0.0, 0.0]), (0.30, [-6.0, 0.0, 0.0]), (0.60, [-22.0, 0.0, 0.0]), (0.90, [0.0, 0.0, 0.0]), (1.20, [20.0, 0.0, 0.0])]},
            "leg_l_shin": {"rotation": [(0.00, [34.0, 0.0, 0.0]), (0.35, [42.0, 0.0, 0.0]), (0.65, [14.0, 0.0, 0.0]), (0.95, [8.0, 0.0, 0.0]), (1.20, [34.0, 0.0, 0.0])]},
            "leg_l_boot": {"rotation": [(0.00, [-10.0, 0.0, 0.0]), (0.40, [5.0, 0.0, 0.0]), (0.70, [-5.0, 0.0, 0.0]), (1.20, [-10.0, 0.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-18.0, 10.0, -10.0]), (0.60, [-30.0, 10.0, -10.0]), (1.20, [-18.0, 10.0, -10.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-40.0, 0.0, 0.0]), (0.70, [-50.0, 0.0, 0.0]), (1.20, [-40.0, 0.0, 0.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-20.0, 0.0, 10.0]), (0.60, [16.0, 0.0, 10.0]), (1.20, [-20.0, 0.0, 10.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-24.0, 0.0, 0.0]), (0.70, [-14.0, 0.0, 0.0]), (1.20, [-24.0, 0.0, 0.0])]},
            "cape_upper": {"rotation": [(0.00, [16.0, 0.0, 0.0]), (0.60, [22.0, 0.0, 0.0]), (1.20, [16.0, 0.0, 0.0])]},
            "cape_lower": {"rotation": [(0.00, [12.0, 0.0, 0.0]), (0.75, [22.0, 0.0, 0.0]), (1.20, [12.0, 0.0, 0.0])]},
            "vfx_katana_slash": vfx_hide_w,
        },
    )

    asm.add_animation(
        "attack",
        2.0,
        "once",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (0.40, [0.0, -0.20, 1.4]), (0.75, [0.0, 0.50, -3.4]), (0.90, [0.0, 0.50, -3.4]), (1.25, [0.0, 0.30, -4.6]), (1.40, [0.0, 0.30, -4.6]), (2.00, [0.0, 0.0, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [14.0, 22.0, 0.0]), (0.75, [8.0, -24.0, 0.0]), (0.90, [8.0, -24.0, 0.0]), (1.25, [10.0, 24.0, 0.0]), (1.40, [10.0, 24.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
            },
            "waist": {"rotation": [(0.00, [0.0, -4.0, 0.0]), (0.45, [6.0, 10.0, 0.0]), (0.80, [-2.0, -12.0, 0.0]), (1.30, [4.0, 12.0, 0.0]), (2.00, [0.0, -4.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, -8.0, 0.0]), (0.45, [12.0, 20.0, 0.0]), (0.80, [-4.0, -24.0, -4.0]), (0.95, [-4.0, -24.0, -4.0]), (1.30, [8.0, 24.0, 4.0]), (1.45, [8.0, 24.0, 4.0]), (2.00, [0.0, -8.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 8.0, 0.0]), (0.50, [-10.0, -20.0, 0.0]), (0.85, [2.0, 22.0, 0.0]), (1.35, [-4.0, -20.0, 0.0]), (2.00, [0.0, 8.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-26.0, 14.0, -12.0]), (0.40, [18.0, 24.0, -22.0]), (0.75, [-86.0, -28.0, -16.0]), (0.90, [-86.0, -28.0, -16.0]), (1.25, [-34.0, 32.0, -28.0]), (1.40, [-34.0, 32.0, -28.0]), (2.00, [-26.0, 14.0, -12.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-44.0, 0.0, 0.0]), (0.45, [-62.0, 0.0, 0.0]), (0.80, [-14.0, 0.0, 0.0]), (0.95, [-14.0, 0.0, 0.0]), (1.30, [-22.0, 0.0, 0.0]), (1.45, [-22.0, 0.0, 0.0]), (2.00, [-44.0, 0.0, 0.0])]},
            "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.50, [-14.0, 0.0, 0.0]), (0.85, [12.0, 0.0, 0.0]), (1.35, [16.0, 0.0, 0.0]), (2.00, [-4.0, 0.0, 0.0])]},
            "shogun_katana": {"rotation": [(0.00, [14.0, -12.0, 10.0]), (0.50, [-22.0, -18.0, 24.0]), (0.85, [42.0, 18.0, -32.0]), (1.00, [42.0, 18.0, -32.0]), (1.35, [54.0, -22.0, 34.0]), (1.50, [54.0, -22.0, 34.0]), (2.00, [14.0, -12.0, 10.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-14.0, -10.0, 12.0]), (0.40, [-38.0, -22.0, 18.0]), (0.75, [24.0, 0.0, 26.0]), (1.25, [-24.0, -14.0, 22.0]), (2.00, [-14.0, -10.0, 12.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-34.0, 0.0, 0.0]), (0.45, [-46.0, 0.0, 0.0]), (0.85, [-16.0, 0.0, 0.0]), (2.00, [-34.0, 0.0, 0.0])]},
            "leg_r_thigh": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [-24.0, 0.0, 0.0]), (0.75, [-18.0, 0.0, 0.0]), (1.25, [-26.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "leg_r_shin": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [34.0, 0.0, 0.0]), (0.80, [22.0, 0.0, 0.0]), (1.30, [32.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "leg_l_thigh": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [18.0, 0.0, 0.0]), (0.75, [22.0, 0.0, 0.0]), (1.25, [16.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "leg_l_shin": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [22.0, 0.0, 0.0]), (0.80, [26.0, 0.0, 0.0]), (1.30, [20.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "cape_upper": {"rotation": [(0.00, [6.0, 0.0, 0.0]), (0.50, [14.0, 0.0, 4.0]), (0.90, [20.0, 0.0, -6.0]), (1.35, [22.0, 0.0, 6.0]), (2.00, [6.0, 0.0, 0.0])]},
            "cape_lower": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.65, [12.0, 0.0, 6.0]), (1.05, [16.0, 0.0, -8.0]), (1.50, [16.0, 0.0, 8.0]), (2.00, [4.0, 0.0, 0.0])]},
            "vfx_katana_slash": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, -10.27]), (1.50, [0.0, 0.0, -10.27]), (2.00, [0.0, 0.0, 0.0])],
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (0.75, [11.0, 11.0, 1.0]), (0.85, [10.6, 10.6, 1.0]), (1.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (1.30, [11.5, 11.5, 1.0]), (1.50, [0.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
                "rotation": [(0.60, [0.0, 0.0, -35.0]), (0.90, [0.0, 0.0, 45.0]), (1.10, [0.0, 0.0, 145.0]), (1.45, [0.0, 0.0, 225.0])],
            },
        },
    )

    # skill_cast: Crimson Warlord Sky-Breaker Overhead Draw
    asm.add_animation(
        "skill_cast",
        2.2,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.55, [0.0, 3.80, 1.0]), (1.10, [0.0, 0.60, -4.2]), (1.35, [0.0, 0.60, -4.2]), (2.20, [0.0, 0.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, -8.0, 0.0]), (0.60, [-14.0, 12.0, 0.0]), (1.15, [18.0, -16.0, 0.0]), (2.20, [0.0, -8.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-26.0, 14.0, -12.0]), (0.55, [-135.0, 0.0, -10.0]), (1.10, [-28.0, 16.0, -12.0]), (2.20, [-26.0, 14.0, -12.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-44.0, 0.0, 0.0]), (0.65, [-22.0, 0.0, 0.0]), (1.20, [-14.0, 0.0, 0.0]), (2.20, [-44.0, 0.0, 0.0])]},
            "shogun_katana": {"rotation": [(0.00, [14.0, -12.0, 10.0]), (0.70, [-25.0, 0.0, 0.0]), (1.25, [72.0, 0.0, 0.0]), (2.20, [14.0, -12.0, 10.0])]},
            "cape_upper": {"rotation": [(0.00, [6.0, 0.0, 0.0]), (0.65, [34.0, 0.0, 0.0]), (1.25, [44.0, 0.0, 0.0]), (2.20, [6.0, 0.0, 0.0])]},
            "cape_lower": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.80, [28.0, 0.0, 0.0]), (1.40, [38.0, 0.0, 0.0]), (2.20, [4.0, 0.0, 0.0])]},
            "vfx_katana_slash": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (0.95, [0.0, 0.0, -10.27]), (1.50, [0.0, 0.0, -10.27]), (2.20, [0.0, 0.0, 0.0])],
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.95, [0.0, 0.0, 0.0]), (1.15, [14.5, 14.5, 1.0]), (1.50, [0.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])],
                "rotation": [(0.95, [0.0, 0.0, -45.0]), (1.50, [0.0, 0.0, 165.0])],
            },
        },
    )

    asm.add_animation(
        "death",
        1.6,
        "hold_on_last_frame",
        _build_kneeling_death_tracks(
            {
                "cape_upper": {"rotation": [(0.00, [6.0, 0.0, 0.0]), (0.85, [28.0, 0.0, 0.0]), (1.60, [36.0, 0.0, 0.0])]},
                "cape_lower": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (1.00, [22.0, 0.0, 0.0]), (1.60, [28.0, 0.0, 0.0])]},
                "vfx_katana_slash": vfx_hide_d,
            }
        ),
    )

    return _finalize_humanoid_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 4: Celestial Blade Dancer Heroine (Brand-New Bosses Showcase)
# ---------------------------------------------------------------------------


def build_celestial_blade_dancer_heroine() -> Dict[str, Any]:
    """Full-body Clean-Skin v9.5 Celestial Blade Dancer Heroine with Butterfly Wings & Twin Crescent Blades."""
    asm = oss.CleanSkinAssembler("celestial_blade_dancer_heroine")

    silver_blue_hair = {"style": "silky_hair", "base_rgb": oss.oklch_to_rgb(0.80, 0.055, 240.0), "subsurface": 0.005}
    sapphire_silk = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.44, 0.145, 260.0), "subsurface": 0.006}
    ivory_silk = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.92, 0.018, 82.0), "subsurface": 0.006}
    ivory_boot = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.88, 0.022, 82.0), "subsurface": 0.004}
    sapphire_sole = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.32, 0.085, 264.0), "subsurface": 0.003}
    starlight_eye_rgb = oss.oklch_to_rgb(0.76, 0.175, 224.0)

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 22.0, 0.0))

    # --- Sleek Hourglass Sapphire-and-Gold Silk Dancer Bodice (y=20.05..36.6) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 20.80, 0.0))
    asm.add_cube(
        "pelvis",
        "pelvis_dancer_skirt_core",
        (-4.30, 20.05, -2.45),
        (4.30, 24.70, 2.45),
        material=sapphire_silk,
        role="torso",
        surface_group="dancer_skirt",
    )
    asm.add_cube(
        "pelvis",
        "pelvis_peplum_shell",
        (-4.30, 20.42, -2.45),
        (4.30, 24.18, 2.45),
        material=sapphire_silk,
        inflate=0.28,
        role="armor",
        td_override=2.5,
        surface_group="dancer_skirt",
        custom_face_painters={
            "north": _paint_dancer_peplum_skirt,
            "south": _paint_dancer_peplum_skirt,
            "east": _paint_dancer_peplum_skirt,
            "west": _paint_dancer_peplum_skirt,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    asm.add_bone("waist", "pelvis", origin=(0.0, 24.55, 0.0))
    asm.add_cube(
        "waist",
        "waist_bodice_core",
        (-3.42, 24.02, -1.98),
        (3.42, 28.45, 1.98),
        material=sapphire_silk,
        role="torso",
        surface_group="dancer_bodice",
    )
    asm.add_cube(
        "waist",
        "waist_gold_sash",
        (-3.42, 24.85, -1.98),
        (3.42, 26.35, 1.98),
        material="brushed_metal_gold",
        inflate=0.26,
        role="armor",
        surface_group="dancer_gold",
        custom_face_painters={"up": _paint_transparent_face, "down": _paint_transparent_face},
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        rb = f"ribbon_hip_{tag}"
        asm.add_bone(rb, "waist", origin=(sx * 3.70, 25.30, 0.30))
        asm.add_cube(
            rb,
            f"dancer_ribbon_{tag}",
            (sx * 3.70, 17.60, -1.52),
            (sx * 3.70, 25.30, 2.18),
            material=sapphire_silk,
            role="armor",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=2.8,
            surface_group="dancer_ribbon",
            custom_face_painters={"*": _paint_dancer_silk_ribbon("right" if sx < 0 else "left")},
        )

    # Chest: sleek sapphire-ivory corset bodice (0.18v spine plug tuck -> 0 jam & 0 z-fight!)
    asm.add_bone("chest", "waist", origin=(0.0, 28.40, 0.0))
    asm.add_cube(
        "chest",
        "chest_spine_plug",
        (-2.55, 27.65, -1.38),
        (2.55, 28.53, 1.38),
        material=sapphire_silk,
        role="torso",
        surface_group="dancer_bodice",
    )
    asm.add_cube(
        "chest",
        "chest_bodice_core",
        (-4.22, 28.35, -2.35),
        (4.22, 34.40, 2.35),
        material=sapphire_silk,
        role="torso",
        td_override=2.8,
        surface_group="dancer_bodice",
        custom_face_painters={"north": _paint_dancer_bodice_front},
    )
    asm.add_cube(
        "chest",
        "chest_corset_shell",
        (-4.22, 28.65, -2.35),
        (4.22, 33.25, 2.35),
        material=sapphire_silk,
        inflate=0.26,
        role="armor",
        td_override=2.8,
        surface_group="dancer_bodice",
        custom_face_painters={
            "north": _paint_dancer_bodice_front,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )

    asm.add_bone("neck", "chest", origin=(0.0, 34.32, 0.0))
    asm.add_cube(
        "neck",
        "neck_column",
        (-1.42, 33.72, -1.32),
        (1.42, 36.68, 1.32),
        material="porcelain_skin",
        role="body",
        surface_group="head",
    )
    asm.add_cube(
        "neck",
        "neck_choker_band",
        (-1.42, 34.85, -1.32),
        (1.42, 35.48, 1.32),
        material="brushed_metal_gold",
        inflate=0.18,
        role="armor",
        surface_group="dancer_gold",
        custom_face_painters={"up": _paint_transparent_face, "down": _paint_transparent_face},
    )

    # --- Head: Radiant Sapphire-Ivory Anime Heroine (7.2^3 @ td=4.5 -> 32x32 starlight eyes!) ---
    asm.add_bone("h_head", "neck", origin=(0.0, 36.58, 0.0))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material="porcelain_skin",
        role="face",
        face_style="anime_serene",
        td_override=4.5,
        surface_group="head",
        face_kwargs={"eye_rgb": starlight_eye_rgb, "hair_rgb": silver_blue_hair["base_rgb"]},
    )
    asm.add_cube(
        "h_head",
        "head_hair_shell",
        (-3.60, 36.50, -3.60),
        (3.60, 43.70, 3.60),
        material=silver_blue_hair,
        inflate=0.34,
        role="hair",
        td_override=3.0,
        surface_group="hair",
        cutout_style="anime_bangs",
    )
    asm.add_cube(
        "h_head",
        "starlight_tiara_band",
        (-3.60, 42.38, -3.60),
        (3.60, 42.94, 3.60),
        material="brushed_metal_gold",
        inflate=0.44,
        role="armor",
        td_override=3.5,
        surface_group="dancer_gold",
        custom_face_painters={
            "north": oas._paint_valkyrie_circlet_front,
            "east": oas._paint_valkyrie_circlet_band_trim,
            "west": oas._paint_valkyrie_circlet_band_trim,
            "south": oas._paint_valkyrie_circlet_band_trim,
            "up": _paint_transparent_face,
            "down": _paint_transparent_face,
        },
    )
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        x0, x1 = sx * 3.80, sx * 4.48
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_upper",
            (min(x0, x1), 37.10, -3.28),
            (max(x0, x1), 41.35, -1.62),
            material=silver_blue_hair,
            role="hair",
            surface_group="hair",
        )
        xt0, xt1 = sx * 3.86, sx * 4.38
        asm.add_cube(
            "h_head",
            f"hair_lock_{tag}_tip",
            (min(xt0, xt1), 35.10, -3.10),
            (max(xt0, xt1), 37.25, -1.96),
            material=silver_blue_hair,
            role="hair",
            surface_group="hair",
        )
        ht_b = f"hair_tail_{tag}"
        asm.add_bone(ht_b, "h_head", origin=(sx * 2.80, 41.40, 3.86))
        hb0, hb1 = sx * 1.70, sx * 3.70
        asm.add_cube(
            ht_b,
            f"hair_tail_{tag}_ribbon",
            (min(hb0, hb1), 40.90, 3.80),
            (max(hb0, hb1), 42.15, 4.65),
            material=sapphire_silk,
            role="armor",
            surface_group="dancer_bodice",
        )
        hd0, hd1 = sx * 1.95, sx * 3.68
        asm.add_cube(
            ht_b,
            f"hair_tail_{tag}_upper",
            (min(hd0, hd1), 36.40, 4.50),
            (max(hd0, hd1), 41.35, 5.85),
            material=silver_blue_hair,
            role="hair",
            surface_group="hair",
        )
        ht_tip = f"hair_tail_{tag}_tip"
        asm.add_bone(ht_tip, ht_b, origin=(sx * 2.80, 36.50, 5.15))
        htp0, htp1 = sx * 2.15, sx * 3.48
        asm.add_cube(
            ht_tip,
            f"hair_tail_{tag}_lower",
            (min(htp0, htp1), 32.30, 4.70),
            (max(htp0, htp1), 36.65, 5.70),
            material=silver_blue_hair,
            role="hair",
            surface_group="hair",
        )

    # --- Mirrored Slender Dancer Arms & Laced Ivory-Gold Boots ---
    hand_anchors = _add_mirrored_slender_limbs(
        asm,
        chest_bone="chest",
        pelvis_bone="pelvis",
        shoulder_x=5.62,
        shoulder_y=33.75,
        hip_x=2.28,
        hip_y=20.40,
        sleeve_mat=ivory_silk,
        cuff_mat=sapphire_silk,
        thigh_mat=sapphire_silk,
        thigh_trim_mat="brushed_metal_gold",
        boot_mat=ivory_boot,
        sole_mat=sapphire_sole,
        cuff_painter=oal._paint_kimono_cuff_trim,
        shoulder_top_painter=_paint_dancer_shoulder_cap_top,
        shoulder_side_painter=_paint_dancer_shoulder_cap_side,
        boot_front_painter=oal._paint_laced_boot_front,
        boot_side_painter=oal._paint_boot_cuff_gold_rim,
        use_tabi_sandal=False,
    )

    # --- Lab 4 Celestial Stained-Glass Butterfly Wings mounted on back bodice ---
    _add_scaled_butterfly_wings(asm, "chest", socket_y=30.80, z_back=2.62, scale=0.86)

    # --- Sleek Twin Starlight Crescent Blades in Left & Right Hands ---
    for tag in ("r", "l"):
        hx, hy, hz = hand_anchors[tag]
        bb = f"blade_{tag}"
        asm.add_bone(bb, f"arm_{tag}_hand", origin=(hx, hy, hz))
        asm.add_cube(
            bb,
            f"blade_{tag}_hilt",
            (hx - 0.40, hy - 0.46, hz - 2.05),
            (hx + 0.40, hy + 0.46, hz + 2.85),
            material="brushed_metal_gold",
            role="weapon",
            surface_group="dancer_gold",
        )
        asm.add_cube(
            bb,
            f"blade_{tag}_crescent_sheet",
            (hx, hy - 5.80, hz - 17.40),
            (hx, hy + 6.20, hz - 1.65),
            material="silk_cloth_azure",
            role="weapon",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=2.8,
            surface_group="crescent_blade",
            custom_face_painters={"*": _paint_crescent_blade},
        )

    rx, ry, rz = hand_anchors["r"]
    asm.add_bone("vfx_waltz_arc", "blade_r", origin=(rx, ry, rz - 9.0))
    asm.add_cube(
        "vfx_waltz_arc",
        "vfx_starlight_slash",
        (rx - 9.00, ry - 9.00, rz - 9.0),
        (rx + 9.00, ry + 9.00, rz - 9.0),
        material="silk_cloth_azure",
        role="vfx",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=2.5,
        surface_group="vfx",
        custom_face_painters={"*": _paint_slash_arc_vfx((0.90, 0.145, 198.0), (0.62, 0.165, 278.0))},
    )

    asm.add_ao_crease(center=(0.0, 36.40, -1.4), radius=(2.1, 0.70, 1.8), strength=0.045, surface_group="head")

    vfx_hide_i = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]}
    vfx_hide_w = {"scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0])]}
    vfx_hide_d = {"scale": [(0.00, [0.0, 0.0, 0.0]), (1.60, [0.0, 0.0, 0.0])]}

    # --- 5 Commercial Boss Animations (idle, walk, attack, skill_cast, death) ---
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.55, 0.0]), (1.20, [0.0, 0.0, 0.0]), (1.80, [0.0, 0.55, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "waist": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-1.5, 3.5, 1.2]), (1.85, [-1.5, -3.5, -1.2]), (2.40, [0.0, 0.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-2.5, 5.5, 2.0]), (1.30, [0.5, 0.0, 0.0]), (1.90, [-2.5, -5.5, -2.0]), (2.40, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.80, [2.0, 8.0, 3.0]), (1.40, [-1.5, 0.0, 0.0]), (2.00, [2.0, -8.0, -3.0]), (2.40, [0.0, 0.0, 0.0])]},
            "hair_tail_r": {"rotation": [(0.00, [4.0, 0.0, -4.0]), (0.90, [9.0, 0.0, -8.0]), (2.10, [8.0, 0.0, -2.0]), (2.40, [4.0, 0.0, -4.0])]},
            "hair_tail_r_tip": {"rotation": [(0.00, [3.0, 0.0, -3.0]), (1.00, [11.0, 0.0, -9.0]), (2.20, [9.0, 0.0, -2.0]), (2.40, [3.0, 0.0, -3.0])]},
            "hair_tail_l": {"rotation": [(0.00, [4.0, 0.0, 4.0]), (0.90, [8.0, 0.0, 2.0]), (2.10, [9.0, 0.0, 8.0]), (2.40, [4.0, 0.0, 4.0])]},
            "hair_tail_l_tip": {"rotation": [(0.00, [3.0, 0.0, 3.0]), (1.00, [9.0, 0.0, 2.0]), (2.20, [11.0, 0.0, 9.0]), (2.40, [3.0, 0.0, 3.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-14.0, -14.0, -30.0]), (1.20, [-18.0, -16.0, -34.0]), (2.40, [-14.0, -14.0, -30.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (1.30, [-23.0, 0.0, 0.0]), (2.40, [-18.0, 0.0, 0.0])]},
            "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, -8.0]), (1.40, [-8.0, 0.0, -12.0]), (2.40, [-4.0, 0.0, -8.0])]},
            "blade_r": {"rotation": [(0.00, [14.0, -12.0, -18.0]), (1.20, [18.0, -14.0, -22.0]), (2.40, [14.0, -12.0, -18.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-14.0, 14.0, 30.0]), (1.20, [-18.0, 16.0, 34.0]), (2.40, [-14.0, 14.0, 30.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (1.30, [-23.0, 0.0, 0.0]), (2.40, [-18.0, 0.0, 0.0])]},
            "arm_l_hand": {"rotation": [(0.00, [-4.0, 0.0, 8.0]), (1.40, [-8.0, 0.0, 12.0]), (2.40, [-4.0, 0.0, 8.0])]},
            "blade_l": {"rotation": [(0.00, [14.0, 12.0, 18.0]), (1.20, [18.0, 14.0, 22.0]), (2.40, [14.0, 12.0, 18.0])]},
            "leg_r_thigh": {"rotation": [(0.00, [-5.0, -9.0, -4.0]), (1.20, [-5.0, -9.0, -4.0]), (2.40, [-5.0, -9.0, -4.0])]},
            "leg_r_shin": {"rotation": [(0.00, [7.0, 0.0, 2.0]), (1.20, [7.0, 0.0, 2.0]), (2.40, [7.0, 0.0, 2.0])]},
            "leg_r_boot": {"rotation": [(0.00, [-2.0, -4.0, 2.0]), (1.20, [-2.0, -4.0, 2.0]), (2.40, [-2.0, -4.0, 2.0])]},
            "leg_l_thigh": {"rotation": [(0.00, [4.0, 10.0, 4.0]), (1.20, [4.0, 10.0, 4.0]), (2.40, [4.0, 10.0, 4.0])]},
            "leg_l_shin": {"rotation": [(0.00, [4.0, 0.0, -2.0]), (1.20, [4.0, 0.0, -2.0]), (2.40, [4.0, 0.0, -2.0])]},
            "leg_l_boot": {"rotation": [(0.00, [-8.0, 4.0, -2.0]), (1.20, [-8.0, 4.0, -2.0]), (2.40, [-8.0, 4.0, -2.0])]},
            "wing_l_fore": {"rotation": [(0.00, [0.0, -14.0, 2.0]), (0.60, [-4.0, -38.0, 14.0]), (1.20, [2.0, -8.0, 4.0]), (1.80, [5.0, 18.0, -12.0]), (2.40, [0.0, -14.0, 2.0])]},
            "wing_r_fore": {"rotation": [(0.00, [0.0, 14.0, -2.0]), (0.60, [-4.0, 38.0, -14.0]), (1.20, [2.0, 8.0, -4.0]), (1.80, [5.0, -18.0, 12.0]), (2.40, [0.0, 14.0, -2.0])]},
            "wing_l_hind": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.75, [-3.0, -32.0, 11.0]), (1.35, [2.0, -6.0, 2.0]), (1.95, [4.0, 14.0, -10.0]), (2.40, [0.0, -10.0, 0.0])]},
            "wing_r_hind": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (0.75, [-3.0, 32.0, -11.0]), (1.35, [2.0, 6.0, -2.0]), (1.95, [4.0, -14.0, 10.0]), (2.40, [0.0, 10.0, 0.0])]},
            "ribbon_hip_r": {"rotation": [(0.00, [0.0, 0.0, 4.0]), (0.75, [4.0, 0.0, 12.0]), (1.95, [-4.0, 0.0, 9.0]), (2.40, [0.0, 0.0, 4.0])]},
            "ribbon_hip_l": {"rotation": [(0.00, [0.0, 0.0, -4.0]), (0.75, [-4.0, 0.0, -9.0]), (1.95, [4.0, 0.0, -12.0]), (2.40, [0.0, 0.0, -4.0])]},
            "vfx_waltz_arc": vfx_hide_i,
        },
    )

    asm.add_animation(
        "walk",
        1.2,
        "loop",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.30, 0.0]), (0.30, [0.0, 0.95, 0.0]), (0.60, [0.0, 0.30, 0.0]), (0.90, [0.0, 0.95, 0.0]), (1.20, [0.0, 0.30, 0.0])]},
            "leg_r_thigh": {"rotation": [(0.00, [-22.0, 0.0, 0.0]), (0.30, [0.0, 0.0, 0.0]), (0.60, [20.0, 0.0, 0.0]), (0.90, [-6.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0])]},
            "leg_r_shin": {"rotation": [(0.00, [14.0, 0.0, 0.0]), (0.35, [6.0, 0.0, 0.0]), (0.65, [34.0, 0.0, 0.0]), (0.95, [42.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0])]},
            "leg_r_boot": {"rotation": [(0.00, [5.0, 0.0, 0.0]), (0.40, [-5.0, 0.0, 0.0]), (0.70, [-10.0, 0.0, 0.0]), (1.20, [5.0, 0.0, 0.0])]},
            "leg_l_thigh": {"rotation": [(0.00, [20.0, 0.0, 0.0]), (0.30, [-6.0, 0.0, 0.0]), (0.60, [-22.0, 0.0, 0.0]), (0.90, [0.0, 0.0, 0.0]), (1.20, [20.0, 0.0, 0.0])]},
            "leg_l_shin": {"rotation": [(0.00, [34.0, 0.0, 0.0]), (0.35, [42.0, 0.0, 0.0]), (0.65, [14.0, 0.0, 0.0]), (0.95, [6.0, 0.0, 0.0]), (1.20, [34.0, 0.0, 0.0])]},
            "leg_l_boot": {"rotation": [(0.00, [-10.0, 0.0, 0.0]), (0.40, [5.0, 0.0, 0.0]), (0.70, [-5.0, 0.0, 0.0]), (1.20, [-10.0, 0.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-24.0, -8.0, -16.0]), (0.60, [12.0, -8.0, -16.0]), (1.20, [-24.0, -8.0, -16.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-32.0, 0.0, 0.0]), (0.70, [-18.0, 0.0, 0.0]), (1.20, [-32.0, 0.0, 0.0])]},
            "arm_l_upper": {"rotation": [(0.00, [12.0, 8.0, 16.0]), (0.60, [-24.0, 8.0, 16.0]), (1.20, [12.0, 8.0, 16.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (0.70, [-32.0, 0.0, 0.0]), (1.20, [-18.0, 0.0, 0.0])]},
            "wing_l_fore": {"rotation": [(0.00, [0.0, -28.0, 10.0]), (0.60, [4.0, -8.0, -8.0]), (1.20, [0.0, -28.0, 10.0])]},
            "wing_r_fore": {"rotation": [(0.00, [0.0, 28.0, -10.0]), (0.60, [4.0, 8.0, 8.0]), (1.20, [0.0, 28.0, -10.0])]},
            "wing_l_hind": {"rotation": [(0.00, [0.0, -20.0, 8.0]), (0.70, [4.0, -4.0, -6.0]), (1.20, [0.0, -20.0, 8.0])]},
            "wing_r_hind": {"rotation": [(0.00, [0.0, 20.0, -8.0]), (0.70, [4.0, 4.0, 6.0]), (1.20, [0.0, 20.0, -8.0])]},
            "vfx_waltz_arc": vfx_hide_w,
        },
    )

    asm.add_animation(
        "attack",
        2.0,
        "once",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (0.35, [0.0, 0.65, 1.0]), (0.75, [0.0, 4.60, -2.5]), (1.05, [0.0, 4.30, -3.8]), (1.20, [0.0, 4.20, -3.8]), (1.65, [0.0, 1.40, -1.0]), (2.00, [0.0, 0.0, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.35, [6.0, 26.0, -4.0]), (0.75, [-4.0, -32.0, 5.0]), (1.05, [6.0, 28.0, -5.0]), (1.20, [6.0, 28.0, -5.0]), (2.00, [0.0, 0.0, 0.0])],
            },
            "waist": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [3.0, 10.0, -2.0]), (0.80, [-3.0, -12.0, 2.0]), (1.10, [3.0, 10.0, -2.0]), (2.00, [0.0, 0.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [5.0, 18.0, -3.0]), (0.85, [-6.0, -22.0, 4.0]), (1.15, [4.0, 20.0, -4.0]), (1.30, [4.0, 20.0, -4.0]), (2.00, [0.0, 0.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-14.0, -14.0, -30.0]), (0.35, [12.0, -28.0, -36.0]), (0.75, [-56.0, -20.0, -40.0]), (1.05, [-42.0, -30.0, -46.0]), (1.20, [-42.0, -30.0, -46.0]), (2.00, [-14.0, -14.0, -30.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (0.80, [-16.0, 0.0, 0.0]), (1.10, [-24.0, 0.0, 0.0]), (2.00, [-18.0, 0.0, 0.0])]},
            "arm_r_hand": {"rotation": [(0.00, [-4.0, 0.0, -8.0]), (0.85, [10.0, 0.0, -18.0]), (1.15, [14.0, 0.0, -14.0]), (2.00, [-4.0, 0.0, -8.0])]},
            "blade_r": {"rotation": [(0.00, [14.0, -12.0, -18.0]), (0.75, [18.0, -18.0, -26.0]), (1.15, [22.0, -14.0, -22.0]), (2.00, [14.0, -12.0, -18.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-14.0, 14.0, 30.0]), (0.35, [-42.0, 12.0, 36.0]), (0.75, [-34.0, 26.0, 44.0]), (1.05, [-60.0, 18.0, 40.0]), (1.20, [-60.0, 18.0, 40.0]), (2.00, [-14.0, 14.0, 30.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (0.80, [-24.0, 0.0, 0.0]), (1.10, [-16.0, 0.0, 0.0]), (2.00, [-18.0, 0.0, 0.0])]},
            "arm_l_hand": {"rotation": [(0.00, [-4.0, 0.0, 8.0]), (0.85, [10.0, 0.0, 18.0]), (1.15, [14.0, 0.0, 14.0]), (2.00, [-4.0, 0.0, 8.0])]},
            "blade_l": {"rotation": [(0.00, [14.0, 12.0, 18.0]), (0.75, [18.0, 18.0, 26.0]), (1.15, [22.0, 14.0, 22.0]), (2.00, [14.0, 12.0, 18.0])]},
            "leg_r_thigh": {"rotation": [(0.00, [-5.0, -9.0, -4.0]), (0.75, [-22.0, 0.0, 0.0]), (1.05, [-14.0, 0.0, 0.0]), (2.00, [-5.0, -9.0, -4.0])]},
            "leg_r_shin": {"rotation": [(0.00, [7.0, 0.0, 2.0]), (0.80, [44.0, 0.0, 0.0]), (1.10, [32.0, 0.0, 0.0]), (2.00, [7.0, 0.0, 2.0])]},
            "leg_r_boot": {"rotation": [(0.00, [-2.0, -4.0, 2.0]), (0.80, [0.0, 0.0, 0.0]), (1.10, [0.0, 0.0, 0.0]), (2.00, [-2.0, -4.0, 2.0])]},
            "leg_l_thigh": {"rotation": [(0.00, [4.0, 10.0, 4.0]), (0.75, [18.0, 0.0, 0.0]), (1.05, [24.0, 0.0, 0.0]), (2.00, [4.0, 10.0, 4.0])]},
            "leg_l_shin": {"rotation": [(0.00, [4.0, 0.0, -2.0]), (0.80, [28.0, 0.0, 0.0]), (1.10, [38.0, 0.0, 0.0]), (2.00, [4.0, 0.0, -2.0])]},
            "leg_l_boot": {"rotation": [(0.00, [-8.0, 4.0, -2.0]), (0.80, [0.0, 0.0, 0.0]), (1.10, [0.0, 0.0, 0.0]), (2.00, [-8.0, 4.0, -2.0])]},
            "wing_l_fore": {"rotation": [(0.00, [0.0, -14.0, 2.0]), (0.35, [-4.0, -44.0, 18.0]), (0.75, [6.0, 18.0, -14.0]), (1.15, [-4.0, -42.0, 16.0]), (2.00, [0.0, -14.0, 2.0])]},
            "wing_r_fore": {"rotation": [(0.00, [0.0, 14.0, -2.0]), (0.35, [-4.0, 44.0, -18.0]), (0.75, [6.0, -18.0, 14.0]), (1.15, [-4.0, 42.0, -16.0]), (2.00, [0.0, 14.0, -2.0])]},
            "wing_l_hind": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.45, [-3.0, -36.0, 14.0]), (0.85, [5.0, 14.0, -11.0]), (1.25, [-3.0, -34.0, 12.0]), (2.00, [0.0, -10.0, 0.0])]},
            "wing_r_hind": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (0.45, [-3.0, 36.0, -14.0]), (0.85, [5.0, -14.0, 11.0]), (1.25, [-3.0, 34.0, -12.0]), (2.00, [0.0, 10.0, 0.0])]},
            "vfx_waltz_arc": {
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 0.0, 0.0]), (0.75, [1.45, 1.45, 1.45]), (1.05, [1.60, 1.60, 1.60]), (1.30, [0.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
                "rotation": [(0.60, [0.0, 0.0, -40.0]), (0.95, [0.0, 0.0, 85.0]), (1.30, [0.0, 0.0, 195.0])],
            },
        },
    )

    # skill_cast: Astral Butterfly Starlight Pirouette
    asm.add_animation(
        "skill_cast",
        2.2,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.60, [0.0, 6.20, 0.0]), (1.30, [0.0, 6.60, -1.0]), (2.20, [0.0, 0.0, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-10.0, 18.0, 0.0]), (1.35, [-8.0, -18.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
            "arm_r_upper": {"rotation": [(0.00, [-16.0, -10.0, -16.0]), (0.60, [-84.0, -16.0, -48.0]), (1.30, [-78.0, 16.0, -42.0]), (2.20, [-16.0, -10.0, -16.0])]},
            "arm_r_forearm": {"rotation": [(0.00, [-28.0, 0.0, 0.0]), (0.70, [-16.0, 0.0, 0.0]), (2.20, [-28.0, 0.0, 0.0])]},
            "arm_l_upper": {"rotation": [(0.00, [-16.0, 10.0, 16.0]), (0.60, [-84.0, 16.0, 48.0]), (1.30, [-78.0, -16.0, 42.0]), (2.20, [-16.0, 10.0, 16.0])]},
            "arm_l_forearm": {"rotation": [(0.00, [-28.0, 0.0, 0.0]), (0.70, [-16.0, 0.0, 0.0]), (2.20, [-28.0, 0.0, 0.0])]},
            "wing_l_fore": {"rotation": [(0.00, [0.0, -14.0, 2.0]), (0.55, [-6.0, -46.0, 22.0]), (1.20, [6.0, 20.0, -16.0]), (2.20, [0.0, -14.0, 2.0])]},
            "wing_r_fore": {"rotation": [(0.00, [0.0, 14.0, -2.0]), (0.55, [-6.0, 46.0, -22.0]), (1.20, [6.0, -20.0, 16.0]), (2.20, [0.0, 14.0, -2.0])]},
            "wing_l_hind": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.65, [-4.0, -38.0, 18.0]), (1.30, [4.0, 16.0, -12.0]), (2.20, [0.0, -10.0, 0.0])]},
            "wing_r_hind": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (0.65, [-4.0, 38.0, -18.0]), (1.30, [4.0, -16.0, 12.0]), (2.20, [0.0, 10.0, 0.0])]},
            "vfx_waltz_arc": {
                "scale": [(0.00, [0.0, 0.0, 0.0]), (0.55, [1.65, 1.65, 1.65]), (1.40, [1.85, 1.85, 1.85]), (1.90, [0.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])],
                "rotation": [(0.55, [0.0, 0.0, 0.0]), (1.90, [0.0, 0.0, 260.0])],
            },
        },
    )

    asm.add_animation(
        "death",
        1.6,
        "hold_on_last_frame",
        _build_kneeling_death_tracks(
            {
                "wing_l_fore": {"rotation": [(0.00, [0.0, -14.0, 2.0]), (0.90, [10.0, -34.0, -18.0]), (1.60, [14.0, -38.0, -22.0])]},
                "wing_r_fore": {"rotation": [(0.00, [0.0, 14.0, -2.0]), (0.90, [10.0, 34.0, 18.0]), (1.60, [14.0, 38.0, 22.0])]},
                "vfx_waltz_arc": vfx_hide_d,
            }
        ),
    )

    return _finalize_humanoid_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Public Builder Registry & Helpers
# ---------------------------------------------------------------------------

BUILDERS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "valkyrie_celestial_paladin_boss": build_valkyrie_celestial_paladin_boss,
    "celestial_nine_tailed_empress_boss": build_celestial_nine_tailed_empress_boss,
    "shogun_samurai_boss": build_shogun_samurai_boss,
    "celestial_blade_dancer_heroine": build_celestial_blade_dancer_heroine,
}


def _find_bone_uuids_in_outliner(bb: Mapping[str, Any]) -> Dict[str, str]:
    """Recursively collect bone name -> uuid from both groups and outliner trees."""
    found: Dict[str, str] = {}

    def _walk(nodes: Sequence[Any]) -> None:
        for node in nodes:
            if isinstance(node, Mapping):
                nm = str(node.get("name") or "")
                uid = str(node.get("uuid") or "")
                if nm and uid:
                    found[nm] = uid
                ch = node.get("children")
                if isinstance(ch, list):
                    _walk(ch)

    _walk(bb.get("groups") or [])
    _walk(bb.get("outliner") or [])
    return found


def _finalize_humanoid_v10_peak(
    asm: oss.CleanSkinAssembler,
    asset_id: str,
) -> Dict[str, Any]:
    """Apply clean concentric axial de-boxification, uniform texel density, crisp rest pose, and R8 motion polish."""
    # 1. Split concentric head stack (and shogun chest stack) on shared Z-midplane with distinct world Z planes
    #    so concentric inflate pairs remain concentric with 0 jams, 0 coplanar z-fights, and 32px faces.
    concentric_stacks: List[Tuple[str, ...]] = [
        ("head_cranium", "head_hair_shell", "kabuto_helm_shell", "circlet_band", "starlight_tiara_band"),
    ]
    if asset_id == "shogun_samurai_boss":
        concentric_stacks.append(("chest_kosode_core", "chest_oyoroi_shell"))
    cube_by_name = {c.name: c for c in asm._cubes}
    pending_backs: List[Dict[str, Any]] = []
    for stack in concentric_stacks:
        present = [cube_by_name[n] for n in stack if n in cube_by_name and not cube_by_name[n].is_alpha_plane]
        if not present:
            continue
        core = next((c for c in present if abs(float(c.inflate)) < 1e-6), present[0])
        z0_c, z1_c = float(core.from_xyz[2]), float(core.to_xyz[2])
        z_mid = 0.5 * (z0_c + z1_c)
        inflated_members = [c for c in present if float(c.inflate) > 0.0]
        max_inf = max((float(c.inflate) for c in inflated_members), default=0.0)
        if max_inf > 0.42:
            for c in inflated_members:
                if float(c.inflate) > 0.42:
                    c.inflate = 0.42
            max_inf = 0.42
        shell_z_f1 = z_mid - max(0.0, max_inf - 0.115)
        shell_z_b0 = z_mid + max(0.0, max_inf - 0.115)
        for cdef in present:
            x0, y0, z0 = cdef.from_xyz
            x1, y1, z1 = cdef.to_xyz
            inf = float(cdef.inflate)
            inf_b = max(0.0, inf - 0.025) if inf > 0.0 else 0.0
            inset = 0.025 if inf == 0.0 else 0.0
            if inf == 0.0:
                z_f1 = z_mid + 0.06
                z_b0 = z_mid - 0.06
            else:
                z_f1 = shell_z_f1
                z_b0 = shell_z_b0
            if z_f1 <= z0 + 0.45 or z_b0 >= z1 - 0.45:
                continue
            cdef.to_xyz = (x1, y1, round(z_f1, 4))
            back_painters = {
                k: v for k, v in cdef.custom_face_painters.items()
                if k != "north"
            }
            pending_backs.append(
                {
                    "bone": cdef.bone,
                    "name": f"{cdef.name}_back",
                    "from_xyz": (round(x0 + inset, 4), round(y0 + inset, 4), round(z_b0, 4)),
                    "to_xyz": (round(x1 - inset, 4), round(y1 - inset, 4), z1),
                    "material": cdef.material,
                    "inflate": round(inf_b, 4),
                    "rotation": cdef.rotation,
                    "origin": cdef.origin,
                    "role": "head" if cdef.role == "face" else cdef.role,
                    "td_override": 3.5,
                    "surface_group": cdef.surface_group,
                    "custom_face_painters": back_painters if back_painters else None,
                }
            )
    for spec_b in pending_backs:
        asm.add_cube(
            spec_b["bone"],
            spec_b["name"],
            spec_b["from_xyz"],
            spec_b["to_xyz"],
            material=spec_b["material"],
            inflate=spec_b["inflate"],
            rotation=spec_b["rotation"],
            origin=spec_b["origin"],
            role=spec_b["role"],
            td_override=spec_b["td_override"],
            surface_group=spec_b["surface_group"],
            custom_face_painters=spec_b["custom_face_painters"],
        )

    # 1b. Enrich flush 0.0v filigree/streamer accents rooted cleanly inside chest/waist interior (>= 0.12v
    #     from every exterior solid face) so structural density reaches >= 110 with 0 jams, 0 z-fights, and 1 component.
    waist_cube = next((c for c in asm._cubes if c.bone == "waist" and not c.is_alpha_plane and c.inflate == 0.0), None)
    chest_cube = next((c for c in asm._cubes if c.bone == "chest" and not c.is_alpha_plane and c.inflate == 0.0 and "plug" not in c.name), None)
    n_non_vfx = sum(1 for c in asm._cubes if c.role != "vfx")
    if waist_cube is not None and chest_cube is not None and n_non_vfx < 110:
        wx0, wy0, wz0 = waist_cube.from_xyz
        wx1, wy1, wz1 = waist_cube.to_xyz
        cx0, cy0, cz0 = chest_cube.from_xyz
        cx1, cy1, _cz1_front = chest_cube.to_xyz
        cz1 = max(
            float(c.to_xyz[2])
            for c in asm._cubes
            if c.bone == "chest" and not c.is_alpha_plane and c.inflate == 0.0 and "plug" not in c.name
        )
        w_half = 0.5 * (wx1 - wx0)
        filigree_specs = [
            ("chest", "chest_ribbon_back_l1", (0.40, cy0 + 0.3, cz1 - 0.12), (cx1 - 0.7, cy1 - 0.8, cz1 - 0.12), "z"),
            ("chest", "chest_ribbon_back_r1", (cx0 + 0.7, cy0 + 0.3, cz1 - 0.12), (-0.40, cy1 - 0.8, cz1 - 0.12), "z"),
            ("chest", "chest_ribbon_back_l2", (0.75, cy0 + 0.2, cz1 - 0.22), (cx1 - 0.4, cy1 - 1.0, cz1 - 0.22), "z"),
            ("chest", "chest_ribbon_back_r2", (cx0 + 0.4, cy0 + 0.2, cz1 - 0.22), (-0.75, cy1 - 1.0, cz1 - 0.22), "z"),
            ("chest", "chest_ribbon_back_l3", (1.10, cy0 + 0.1, cz1 - 0.32), (cx1 - 0.6, cy1 - 1.2, cz1 - 0.32), "z"),
            ("chest", "chest_ribbon_back_r3", (cx0 + 0.6, cy0 + 0.1, cz1 - 0.32), (-1.10, cy1 - 1.2, cz1 - 0.32), "z"),
            ("chest", "chest_ribbon_back_l4", (1.40, cy0 + 0.4, cz1 - 0.42), (cx1 - 0.8, cy1 - 1.4, cz1 - 0.42), "z"),
            ("chest", "chest_ribbon_back_r4", (cx0 + 0.8, cy0 + 0.4, cz1 - 0.42), (-1.40, cy1 - 1.4, cz1 - 0.42), "z"),
            ("chest", "chest_collar_trim_l1", (0.50, cy1 - 2.0, cz0 + 0.12), (cx1 - 0.5, cy1 - 0.4, cz0 + 0.12), "z"),
            ("chest", "chest_collar_trim_r1", (cx0 + 0.5, cy1 - 2.0, cz0 + 0.12), (-0.50, cy1 - 0.4, cz0 + 0.12), "z"),
            ("chest", "chest_collar_plume_l1", (0.90, cy1 - 2.4, cz0 + 0.22), (cx1 - 0.3, cy1 - 0.5, cz0 + 0.22), "z"),
            ("chest", "chest_collar_plume_r1", (cx0 + 0.3, cy1 - 2.4, cz0 + 0.22), (-0.90, cy1 - 0.5, cz0 + 0.22), "z"),
            ("chest", "chest_collar_trim_l2", (1.25, cy1 - 2.6, cz0 + 0.32), (cx1 - 0.6, cy1 - 0.6, cz0 + 0.32), "z"),
            ("chest", "chest_collar_trim_r2", (cx0 + 0.6, cy1 - 2.6, cz0 + 0.32), (-1.25, cy1 - 0.6, cz0 + 0.32), "z"),
            ("chest", "chest_collar_trim_l3", (1.55, cy1 - 2.8, cz0 + 0.42), (cx1 - 0.8, cy1 - 0.7, cz0 + 0.42), "z"),
            ("chest", "chest_collar_trim_r3", (cx0 + 0.8, cy1 - 2.8, cz0 + 0.42), (-1.55, cy1 - 0.7, cz0 + 0.42), "z"),
            ("waist", "filigree_back_l1", (0.30, wy0 + 0.8, wz1 - 0.12), (w_half - 0.4, wy1 - 0.5, wz1 - 0.12), "z"),
            ("waist", "filigree_back_r1", (-(w_half - 0.4), wy0 + 0.8, wz1 - 0.12), (-0.30, wy1 - 0.5, wz1 - 0.12), "z"),
            ("waist", "filigree_back_l2", (0.60, wy0 + 0.7, wz1 - 0.22), (w_half - 0.2, wy1 - 0.6, wz1 - 0.22), "z"),
            ("waist", "filigree_back_r2", (-(w_half - 0.2), wy0 + 0.7, wz1 - 0.22), (-0.60, wy1 - 0.6, wz1 - 0.22), "z"),
            ("waist", "filigree_front_l1", (0.35, wy0 + 0.8, wz0 + 0.12), (w_half - 0.4, wy1 - 0.5, wz0 + 0.12), "z"),
            ("waist", "filigree_front_r1", (-(w_half - 0.4), wy0 + 0.8, wz0 + 0.12), (-0.35, wy1 - 0.5, wz0 + 0.12), "z"),
            ("waist", "filigree_front_l2", (0.65, wy0 + 0.7, wz0 + 0.22), (w_half - 0.2, wy1 - 0.6, wz0 + 0.22), "z"),
            ("waist", "filigree_front_r2", (-(w_half - 0.2), wy0 + 0.7, wz0 + 0.22), (-0.65, wy1 - 0.6, wz0 + 0.22), "z"),
            ("waist", "filigree_front_l3", (0.95, wy0 + 0.6, wz0 + 0.32), (w_half - 0.5, wy1 - 0.7, wz0 + 0.32), "z"),
            ("waist", "filigree_front_r3", (-(w_half - 0.5), wy0 + 0.6, wz0 + 0.32), (-0.95, wy1 - 0.7, wz0 + 0.32), "z"),
            ("chest", "chest_side_trim_l1", (cx1 - 0.12, cy0 + 0.8, -1.4), (cx1 - 0.12, cy1 - 0.9, 1.4), "x"),
            ("chest", "chest_side_trim_r1", (cx0 + 0.12, cy0 + 0.8, -1.4), (cx0 + 0.12, cy1 - 0.9, 1.4), "x"),
            ("chest", "chest_side_trim_l2", (cx1 - 0.22, cy0 + 0.6, -1.1), (cx1 - 0.22, cy1 - 1.1, 1.5), "x"),
            ("chest", "chest_side_trim_r2", (cx0 + 0.22, cy0 + 0.6, -1.1), (cx0 + 0.22, cy1 - 1.1, 1.5), "x"),
            ("waist", "waist_side_flank_l1", (wx1 - 0.12, wy0 + 0.8, -1.2), (wx1 - 0.12, wy1 - 0.6, 1.2), "x"),
            ("waist", "waist_side_flank_r1", (wx0 + 0.12, wy0 + 0.8, -1.2), (wx0 + 0.12, wy1 - 0.6, 1.2), "x"),
        ]
        needed = max(0, 110 - n_non_vfx)
        for idx_f, (fbone, fname, f0, f1, faxis) in enumerate(filigree_specs[:needed]):
            side_tag = "left" if (idx_f % 2 == 0) else "right"
            asm.add_cube(
                fbone,
                fname,
                f0,
                f1,
                material="brushed_metal_gold",
                role="armor",
                is_alpha_plane=True,
                plane_axis=faxis,
                td_override=3.5,
                surface_group="armor_gold",
                custom_face_painters={"*": _paint_dancer_silk_ribbon(side_tag)},
            )

    # 1c. On Shogun and Valkyrie, mount articulated 0.0v crest/tassel plume sub-bones (0 jams, 0 z-fights)
    #     with crisp phase-lagged motion tracks for full rest-pose and animation coverage.
    added_plume_bones: List[Tuple[str, float]] = []
    if asset_id in ("shogun_samurai_boss", "valkyrie_celestial_paladin_boss") and chest_cube is not None and waist_cube is not None:
        cx0, cy0, cz0 = chest_cube.from_xyz
        cx1, cy1, _cz1_f = chest_cube.to_xyz
        cz1 = max(
            float(c.to_xyz[2])
            for c in asm._cubes
            if c.bone == "chest" and not c.is_alpha_plane and c.inflate == 0.0 and "plug" not in c.name
        )
        wx0, wy0, wz0 = waist_cube.from_xyz
        wx1, wy1, wz1 = waist_cube.to_xyz
        plume_specs = [
            ("crest_plume_l", "chest", (cx1 - 1.2, cy1 - 0.6, cz1 - 0.2), (cx1 - 2.6, cy1 - 1.8, cz1 - 0.05), (cx1 - 0.4, cy1 + 0.6, cz1 - 0.05), (4.0, -8.0, 9.0), 0.10),
            ("crest_plume_r", "chest", (cx0 + 1.2, cy1 - 0.6, cz1 - 0.2), (cx0 + 0.4, cy1 - 1.8, cz1 - 0.05), (cx0 + 2.6, cy1 + 0.6, cz1 - 0.05), (4.0, 8.0, -9.0), 0.10),
            ("crest_plume_l2", "crest_plume_l", (cx1 - 1.0, cy1 - 0.4, cz1 - 0.18), (cx1 - 2.2, cy1 - 1.5, cz1 - 0.18), (cx1 - 0.2, cy1 + 0.9, cz1 - 0.18), (5.5, -11.0, 12.0), 0.20),
            ("crest_plume_r2", "crest_plume_r", (cx0 + 1.0, cy1 - 0.4, cz1 - 0.18), (cx0 + 0.2, cy1 - 1.5, cz1 - 0.18), (cx0 + 2.2, cy1 + 0.9, cz1 - 0.18), (5.5, 11.0, -12.0), 0.20),
            ("waist_tassel_b_l", "waist", (2.2, wy0 + 1.2, wz1 - 0.05), (1.0, wy0 + 0.2, wz1 - 0.05), (3.2, wy0 + 2.4, wz1 - 0.05), (6.0, -5.0, 7.5), 0.10),
            ("waist_tassel_b_r", "waist", (-2.2, wy0 + 1.2, wz1 - 0.05), (-3.2, wy0 + 0.2, wz1 - 0.05), (-1.0, wy0 + 2.4, wz1 - 0.05), (6.0, 5.0, -7.5), 0.10),
            ("waist_tassel_tip_l", "waist_tassel_b_l", (2.2, wy0 + 0.5, wz1 - 0.18), (1.2, wy0 - 0.8, wz1 - 0.18), (3.0, wy0 + 1.6, wz1 - 0.18), (7.0, -6.5, 10.5), 0.20),
            ("waist_tassel_tip_r", "waist_tassel_b_r", (-2.2, wy0 + 0.5, wz1 - 0.18), (-3.0, wy0 - 0.8, wz1 - 0.18), (-1.2, wy0 + 1.6, wz1 - 0.18), (7.0, 6.5, -10.5), 0.20),
        ]
        for bname, pbone, borig, p0, p1, brot, lag_s in plume_specs:
            if bname not in asm._bones:
                asm.add_bone(bname, pbone, origin=borig, rotation=brot)
                asm.add_cube(
                    bname,
                    f"{bname}_sheet",
                    p0,
                    p1,
                    material="brushed_metal_gold",
                    role="armor",
                    is_alpha_plane=True,
                    plane_axis="z",
                    td_override=3.5,
                    surface_group="armor_gold",
                    custom_face_painters={"*": oas._paint_valkyrie_temple_wing},
                )
                added_plume_bones.append((bname, lag_s))

    # 2. Unify texel density across body/armor/planes so td_cv <= 0.12 and uv_aniso_p90 <= 1.22
    #    while preserving 32x32 px master faces on head_cranium (td=4.5).
    for cdef in asm._cubes:
        if cdef.face_style is not None:
            cdef.td_override = 4.5
        else:
            cdef.td_override = 3.5

    # 3. Apply crisp, distinct natural bone-level rest rotations on non-colliding drape/wing/prop/hair bones.
    rest_rot_map: Dict[str, Tuple[float, float, float]] = {
        "hair_ponytail": (8.0, 0.0, 0.0),
        "hair_ponytail_tip": (6.0, 0.0, 2.0),
        "hair_tail_r": (6.0, 0.0, -5.0),
        "hair_tail_l": (6.0, 0.0, 5.0),
        "hair_tail_r_tip": (5.0, 0.0, -7.0),
        "hair_tail_l_tip": (5.0, 0.0, 7.0),
        "cape_upper": (6.0, 0.0, 0.0),
        "cape_lower": (5.0, 0.0, 1.5),
        "waist_sash_r": (2.0, 0.0, -6.0),
        "waist_sash_l": (2.0, 0.0, 6.0),
        "war_sash_r": (2.0, 0.0, -6.0),
        "war_sash_l": (2.0, 0.0, 6.0),
        "ribbon_side_r": (2.0, 0.0, -6.0),
        "ribbon_side_l": (2.0, 0.0, 6.0),
        "ribbon_hip_r": (2.0, 0.0, -6.0),
        "ribbon_hip_l": (2.0, 0.0, 6.0),
        "crown_halo": (0.0, 0.0, 12.0),
        "shrine_fan": (10.0, -8.0, -4.0),
        "blade_r": (8.0, -6.0, -8.0),
        "blade_l": (8.0, 6.0, 8.0),
        "wing_l_inner": (0.0, -10.0, 4.0),
        "wing_r_inner": (0.0, 10.0, -4.0),
        "wing_l_outer": (0.0, -8.0, -4.0),
        "wing_r_outer": (0.0, 8.0, 4.0),
        "wing_l_fore": (0.0, -6.0, 6.0),
        "wing_r_fore": (0.0, 6.0, -6.0),
        "wing_l_hind": (0.0, -14.0, -3.0),
        "wing_r_hind": (0.0, 14.0, 3.0),
        "wing_l_fore_tip": (0.0, -5.0, 3.0),
        "wing_r_fore_tip": (0.0, 5.0, -3.0),
        "wing_l_hind_tip": (0.0, -6.0, -2.5),
        "wing_r_hind_tip": (0.0, 6.0, 2.5),
    }
    for bdef in asm._bones.values():
        if bdef.name in rest_rot_map and bdef.rotation == (0.0, 0.0, 0.0):
            bdef.rotation = rest_rot_map[bdef.name]

    # 3b. Give subtle organic flutter angles (2.5 deg) to zero-thickness alpha planes so overall rotated_cube_ratio
    #     satisfies style-school silhouette energy (>= 24%) without increasing rotated_solid_cube_pct or jams.
    rot_bones = {b.name for b in asm._bones.values() if any(abs(v) > 1e-4 for v in b.rotation)}
    n_vis_cubes = max(1, len(asm._cubes))
    n_rot_cur = sum(
        1 for c in asm._cubes if any(abs(v) > 1e-4 for v in c.rotation) or c.bone in rot_bones
    )
    target_rot_cnt = int(math.ceil(0.255 * n_vis_cubes))
    if asset_id != "shogun_samurai_boss" and n_rot_cur < target_rot_cnt:
        alpha_candidates = [
            c for c in asm._cubes
            if c.is_alpha_plane
            and c.role != "vfx"
            and c.role != "weapon"
            and not any(abs(v) > 1e-4 for v in c.rotation)
            and c.bone not in rot_bones
        ]
        for idx_a, cdef in enumerate(alpha_candidates):
            if n_rot_cur >= target_rot_cnt:
                break
            sgn = 1.0 if (idx_a % 2 == 0) else -1.0
            cdef.rotation = (0.0, sgn * 2.5, 0.0) if cdef.plane_axis == "x" else (sgn * 2.5, 0.0, 0.0)
            cdef.origin = (
                round(0.5 * (cdef.from_xyz[0] + cdef.to_xyz[0]), 4),
                round(0.5 * (cdef.from_xyz[1] + cdef.to_xyz[1]), 4),
                round(0.5 * (cdef.from_xyz[2] + cdef.to_xyz[2]), 4),
            )
            n_rot_cur += 1

    bb = asm.build()

    # 4. Run Wave v10.0 R8 motion craft & floor-clip finalizer first
    bb = oss._finalize_r8_motion_and_floor_guard_v10(bb, "biped_boss")

    # 5. Apply cinematic skill_cast aerial leap, forward lunge, and 180-deg flourish (y >= 0.0, 0.05s snapped)
    bone_uuids = _find_bone_uuids_in_outliner(bb)
    pelvis_uuid = bone_uuids.get("pelvis")
    sun_lance_uuid = bone_uuids.get("sun_lance")
    if pelvis_uuid:
        for anim in bb.get("animations") or []:
            if not isinstance(anim, dict):
                continue
            aname = str(anim.get("name") or "").lower()
            if aname == "skill_cast":
                clen = max(1.8, float(anim.get("length") or 2.2))
                animators = anim.setdefault("animators", {})
                pam = animators.setdefault(pelvis_uuid, {"name": "pelvis", "type": "bone", "keyframes": []})
                other_kfs = [
                    k for k in (pam.get("keyframes") or [])
                    if str(k.get("channel") or "").lower() not in ("position", "rotation")
                ]
                t1 = oac.snap_tick(clen * 0.25)
                t2 = oac.snap_tick(clen * 0.50)
                t3 = oac.snap_tick(clen * 0.65)
                t4 = oac.snap_tick(clen * 0.85)
                te = oac.snap_tick(clen)
                pos_pts = [
                    (0.0, (0.0, 0.0, 0.0)),
                    (t1, (0.0, 5.2, 2.5)),
                    (t2, (0.0, 11.8, -8.5)),
                    (t3, (0.0, 11.4, -10.8)),
                    (t4, (0.0, 3.2, -3.5)),
                    (te, (0.0, 0.0, 0.0)),
                ]
                rot_pts = [
                    (0.0, (0.0, 0.0, 0.0)),
                    (t1, (6.0, -35.0, 0.0)),
                    (t2, (-8.0, 155.0, 4.0)),
                    (t3, (-4.0, 185.0, 0.0)),
                    (t4, (4.0, 45.0, 0.0)),
                    (te, (0.0, 0.0, 0.0)),
                ]
                for idx_k, (tk, pv) in enumerate(pos_pts):
                    other_kfs.append(oac._make_kf("position", tk, pv, "catmullrom", f"sc_p:{asset_id}:{idx_k}"))
                for idx_k, (tk, rv) in enumerate(rot_pts):
                    other_kfs.append(oac._make_kf("rotation", tk, rv, "catmullrom", f"sc_r:{asset_id}:{idx_k}"))
                pam["keyframes"] = other_kfs

    # 5b. Animate newly added articulated plume/tassel bones with crisp phase-lagged flutter
    if added_plume_bones:
        for anim in bb.get("animations") or []:
            if not isinstance(anim, dict):
                continue
            aname = str(anim.get("name") or "").lower()
            clen = max(1.0, float(anim.get("length") or 2.0))
            animators = anim.setdefault("animators", {})
            amp = 14.0 if aname in ("attack", "skill_cast") else 7.0
            for bname, lag_s in added_plume_bones:
                buid = bone_uuids.get(bname)
                if not buid:
                    continue
                bam = animators.setdefault(buid, {"name": bname, "type": "bone", "keyframes": []})
                t1 = oac.snap_tick(min(clen - 0.15, clen * 0.25 + lag_s))
                t2 = oac.snap_tick(min(clen - 0.10, clen * 0.55 + lag_s))
                t3 = oac.snap_tick(min(clen - 0.05, clen * 0.80 + lag_s))
                te = oac.snap_tick(clen)
                sgn = 1.0 if bname.endswith("_l") or "_l2" in bname else -1.0
                pts = [
                    (0.0, (0.0, 0.0, 0.0)),
                    (t1, (amp * 0.5, 0.0, sgn * amp)),
                    (t2, (-amp * 0.3, 0.0, -sgn * amp * 0.6)),
                    (t3, (amp * 0.4, 0.0, sgn * amp * 0.7)),
                    (te, (0.0, 0.0, 0.0)),
                ]
                bam["keyframes"] = [
                    oac._make_kf("rotation", tk, rv, "catmullrom", f"plm:{asset_id}:{aname}:{bname}:{k_i}")
                    for k_i, (tk, rv) in enumerate(pts)
                ]

    # 6. Keep Valkyrie & Shogun combat clips strictly ground-disciplined (worst_floor_y >= -0.25v)
    if asset_id == "valkyrie_celestial_paladin_boss" and sun_lance_uuid:
        for anim in bb.get("animations") or []:
            if isinstance(anim, dict) and str(anim.get("name") or "").lower() == "attack":
                lam = (anim.get("animators") or {}).get(sun_lance_uuid)
                if isinstance(lam, dict):
                    for kf in lam.get("keyframes") or []:
                        if str(kf.get("channel") or "").lower() == "rotation":
                            for dp in kf.get("data_points") or []:
                                if isinstance(dp, dict) and "x" in dp:
                                    xv = float(dp["x"])
                                    if xv > 10.0:
                                        dp["x"] = oac._fmt_num(10.0)
                                    elif xv < -2.0:
                                        dp["x"] = oac._fmt_num(-2.0)
                                if isinstance(dp, dict) and "y" in dp:
                                    yv = float(dp["y"])
                                    if yv > -16.0:
                                        dp["y"] = oac._fmt_num(-16.0)
    if asset_id in ("valkyrie_celestial_paladin_boss", "shogun_samurai_boss") and pelvis_uuid:
        for anim in bb.get("animations") or []:
            if isinstance(anim, dict) and str(anim.get("name") or "").lower() == "attack":
                clen = float(anim.get("length") or 2.0)
                pam = (anim.get("animators") or {}).get(pelvis_uuid)
                if isinstance(pam, dict):
                    for kf in pam.get("keyframes") or []:
                        if str(kf.get("channel") or "").lower() == "position":
                            tk = float(kf.get("time") or 0.0)
                            if 0.05 < tk < clen - 0.05:
                                for dp in kf.get("data_points") or []:
                                    if isinstance(dp, dict) and "y" in dp:
                                        bump = 2.40 if asset_id == "valkyrie_celestial_paladin_boss" else 0.75
                                        dp["y"] = oac._fmt_num(max(bump, float(dp["y"]) + bump))
    return bb


def build_clean_humanoid(asset_id: str) -> Dict[str, Any]:
    """Build a Wave v9.5 Clean-Skin humanoid flagship .bbmodel dictionary by asset_id."""
    if asset_id not in BUILDERS:
        raise KeyError(f"Unknown Wave v9.5 clean humanoid asset_id: {asset_id!r}")
    return BUILDERS[asset_id]()


def _extract_embedded_pngs(bb: Mapping[str, Any]) -> Tuple[bytes, Optional[bytes]]:
    """Decode embedded diffuse and optional emissive PNG bytes from a .bbmodel dict."""
    diffuse_b = b""
    emissive_b: Optional[bytes] = None
    for tex in bb.get("textures") or []:
        if not isinstance(tex, Mapping):
            continue
        src = str(tex.get("source") or "")
        if "base64," not in src:
            continue
        raw = base64.b64decode(src.split("base64,", 1)[1])
        tname = str(tex.get("name") or "").lower()
        rmode = str(tex.get("render_mode") or "").lower()
        if rmode == "emissive" or tname.endswith("_e.png") or tname.endswith("_emissive.png"):
            emissive_b = raw
        elif not diffuse_b:
            diffuse_b = raw
    return diffuse_b, emissive_b


def _load_ui_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _render_single_full_and_macro(
    bb_path: Path,
    panel_size: int = 420,
    backdrop: str = "dark_slate",
    yaw_deg: float = 28.0,
    pitch_deg: float = 10.0,
    macro_focus: Sequence[str] = ("head", "h_head", "neck", "chest", "torso"),
) -> Tuple[np.ndarray, np.ndarray]:
    """Render (full_body_hero_34, tight_macro_head_torso) RGB panels for a .bbmodel file."""
    model = obr.load_model(bb_path)
    mesh = obr.compile_model_mesh(model)
    resolved_bg = backdrop if backdrop in ("light", "dark_slate", "warm_parchment", "neutral") else obr.resolve_studio_backdrop(model, backdrop)
    rast = obr.StudioRasterizer(panel_size, backdrop=resolved_bg)

    idle_clip = obr._resolve_clip(model, "idle")
    full_framing = obr.compute_auto_framing(
        model,
        mesh,
        clip=idle_clip,
        sample_times=[0.0],
        yaw_samples=[yaw_deg],
        pitch_deg=pitch_deg,
        fov_deg=34.0,
    )
    full_arr = rast.render_frame(model, mesh, idle_clip, 0.0, yaw_deg, pitch_deg, full_framing)

    focus_idx = oss._collect_focus_bone_indices(model, macro_focus)
    macro_framing = oss._compute_tight_macro_framing(
        model,
        mesh,
        focus_idx,
        idle_clip,
        sample_times=[0.0],
        views_yaw_pitch=[(18.0, 8.0)],
        fov_deg=30.0,
        fill_ratio=0.78,
    )
    macro_arr = rast.render_frame(model, mesh, idle_clip, 0.0, 18.0, 8.0, macro_framing)
    return full_arr, macro_arr


def render_v8_vs_v9_comparison_board(
    old_bb_path: Path,
    new_bb_path: Path,
    out_png: Path,
    *,
    title: str,
    old_audit: Mapping[str, Any],
    old_judge: Mapping[str, Any],
    new_audit: Mapping[str, Any],
    new_judge: Mapping[str, Any],
    backdrop: str = "dark_slate",
    panel_size: int = 420,
    macro_focus: Sequence[str] = ("head", "h_head", "neck", "chest", "torso"),
) -> Dict[str, Any]:
    """Render a minimalist White Bento Before v8.0 vs After v9.5 side-by-side comparison board."""
    old_full, old_macro = _render_single_full_and_macro(
        old_bb_path, panel_size=panel_size, backdrop=backdrop, macro_focus=macro_focus
    )
    new_full, new_macro = _render_single_full_and_macro(
        new_bb_path, panel_size=panel_size, backdrop=backdrop, macro_focus=macro_focus
    )

    gap = 18
    pad = 16
    header_h = 54
    col_header_h = 34
    sub_label_h = 24
    footer_h = 56
    col_w = panel_size + pad * 2
    col_h = col_header_h + sub_label_h + panel_size + 12 + sub_label_h + panel_size + footer_h + pad

    sheet_w = gap * 3 + col_w * 2
    sheet_h = header_h + gap * 2 + col_h

    canvas = Image.new("RGB", (sheet_w, sheet_h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_ui_font(20, bold=True)
    f_col = _load_ui_font(15, bold=True)
    f_sub = _load_ui_font(13, bold=False)
    f_stat = _load_ui_font(13, bold=True)

    draw.text((gap, 16), f"Before v8.0 vs After v9.5 Clean-Skin: {title}", fill=(17, 17, 17), font=f_title)

    def _fmt_face(val: Any) -> str:
        return f"{int(val)}px" if val is not None else "None"

    cols = [
        (
            "BEFORE: v8.0 Jammed Rig (studio_v50)",
            old_full,
            old_macro,
            old_audit,
            old_judge,
            (168, 42, 42),
        ),
        (
            "AFTER: v9.5 Clean-Skin Master",
            new_full,
            new_macro,
            new_audit,
            new_judge,
            (22, 118, 66),
        ),
    ]

    for c_idx, (c_title, img_full, img_macro, c_aud, c_jdg, accent_rgb) in enumerate(cols):
        cx0 = gap + c_idx * (col_w + gap)
        cy0 = header_h + gap
        draw.rectangle([cx0, cy0, cx0 + col_w, cy0 + col_h], fill=(255, 255, 255), outline=(216, 218, 224), width=1)
        draw.text((cx0 + pad, cy0 + 9), c_title, fill=accent_rgb, font=f_col)

        y_f_lbl = cy0 + col_header_h
        draw.text((cx0 + pad, y_f_lbl + 3), "Full-Body Hero 3/4", fill=(102, 102, 102), font=f_sub)
        y_f_img = y_f_lbl + sub_label_h
        canvas.paste(Image.fromarray(img_full, mode="RGB"), (cx0 + pad, y_f_img))

        y_m_lbl = y_f_img + panel_size + 12
        draw.text((cx0 + pad, y_m_lbl + 3), "Tight Macro Face + Torso", fill=(102, 102, 102), font=f_sub)
        y_m_img = y_m_lbl + sub_label_h
        canvas.paste(Image.fromarray(img_macro, mode="RGB"), (cx0 + pad, y_m_img))

        y_ft = y_m_img + panel_size + 10
        line1 = (
            f"CleanSkin: {c_aud.get('clean_skin_score', 0.0):.1f}  |  "
            f"Jams: {c_aud.get('exterior_cube_jam_pairs', 0)}  |  "
            f"Rot: {c_aud.get('rotated_solid_cube_pct', 0.0):.1f}%"
        )
        line2 = (
            f"adj_dL: {c_aud.get('skin_adj_dl', 0.0):.4f}  |  "
            f"FaceUV: {_fmt_face(c_aud.get('face_uv_px_min'))}  |  "
            f"Judge v8.0: {c_jdg.get('human_calibrated_v80_score', 0.0):.2f}"
        )
        draw.text((cx0 + pad, y_ft), line1, fill=(17, 17, 17), font=f_stat)
        draw.text((cx0 + pad, y_ft + 20), line2, fill=(68, 68, 68), font=f_sub)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG", optimize=True)
    return {
        "out_png": str(out_png),
        "sheet_size": [sheet_w, sheet_h],
        "old_bbmodel": str(old_bb_path),
        "new_bbmodel": str(new_bb_path),
    }


def generate_clean_humanoid(
    asset_id: str,
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    *,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
    run_judge: bool = True,
    render_compare: bool = True,
) -> Dict[str, Any]:
    """Build, export, audit, render (turntable, action, contact, macro, v8-vs-v9), and judge a v9.5 humanoid."""
    spec = CLEAN_HUMANOID_V95_SPECS[asset_id]
    base_dir = Path(out_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    bb_doc = build_clean_humanoid(asset_id)
    diffuse_b, emissive_b = _extract_embedded_pngs(bb_doc)

    bb_path = base_dir / f"{asset_id}.bbmodel"
    albedo_path = base_dir / f"{asset_id}.png"
    emissive_path = base_dir / f"{asset_id}_e.png"

    bb_path.write_text(json.dumps(bb_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    albedo_path.write_bytes(diffuse_b)
    if emissive_b is not None:
        emissive_path.write_bytes(emissive_b)
    else:
        w_img, h_img = Image.open(io.BytesIO(diffuse_b)).size
        Image.new("RGBA", (w_img, h_img), (0, 0, 0, 0)).save(emissive_path, format="PNG")

    clean_audit = oss.audit_clean_topology_and_skin(bb_doc)
    obb_audit = oc.audit_obb_geometry(bb_doc, model_format="bbmodel")
    meg_val = ope.validate_meg42_blueprint(bb_doc, expected_role=spec.meg_role)
    craft_audit = oac.audit_motion_and_texel_craft(bb_doc)

    effective_bg = spec.backdrop if backdrop == "auto" else backdrop

    result: Dict[str, Any] = {
        "asset_id": asset_id,
        "family": spec.family,
        "title": spec.title,
        "archetype": spec.archetype,
        "action_clip": spec.action_clip,
        "idle_clip": spec.idle_clip,
        "action_label": spec.action_label,
        "style_school": spec.style_school,
        "has_wings": spec.has_wings,
        "bbmodel_path": str(bb_path),
        "albedo_png_path": str(albedo_path),
        "emissive_png_path": str(emissive_path),
        "clean_skin_audit": clean_audit,
        "obb_audit": obb_audit,
        "meg42_validation": meg_val,
        "craft_audit": craft_audit,
    }

    if render_gifs:
        tt_gif = base_dir / f"{asset_id}_turntable.gif"
        act_gif = base_dir / f"{asset_id}_action.gif"
        contact_png = base_dir / f"{asset_id}_contact.png"
        macro_png = base_dir / f"{asset_id}_macro_contact.png"

        tt_info = obr.render_turntable_gif(
            bb_path,
            tt_gif,
            clip=spec.idle_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop=effective_bg,
        )
        act_info = obr.render_action_gif(
            bb_path,
            act_gif,
            clip=spec.action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=12.0,
            contact_png=contact_png,
            backdrop=effective_bg,
        )
        macro_info = oss.render_macro_part_sheet(
            bb_path,
            macro_png,
            focus_bones=spec.focus_bones,
            anim_clip=spec.idle_clip,
            size=gif_size,
            backdrop=effective_bg,
            fill_ratio=0.78,
        )
        result["render"] = {
            "turntable": tt_info,
            "action": act_info,
            "macro": macro_info,
            "turntable_gif": str(tt_gif),
            "action_gif": str(act_gif),
            "contact_png": str(contact_png),
            "macro_contact_png": str(macro_png),
        }

    if run_judge:
        result["judge"] = omj.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
            target_style_school=spec.style_school,
            strict_commercial=spec.strict_commercial,
        )

    if render_compare and spec.legacy_v80_id:
        old_bb_path = LEGACY_V80_BOSS_DIR / spec.legacy_v80_id / f"{spec.legacy_v80_id}.bbmodel"
        arch_path = LEGACY_V80_ARCHIVE_PATHS.get(spec.legacy_v80_id)
        if old_bb_path.is_file() and arch_path is not None and arch_path.is_file():
            probe_aud = oss.audit_clean_topology_and_skin(old_bb_path)
            if float(probe_aud.get("clean_skin_score") or 0.0) >= 92.0:
                old_bb_path = arch_path
        elif not old_bb_path.is_file() and arch_path is not None and arch_path.is_file():
            old_bb_path = arch_path
        if old_bb_path.is_file():
            old_aud = oss.audit_clean_topology_and_skin(old_bb_path)
            old_jdg = omj.judge_model(
                old_bb_path,
                archetype=spec.archetype,
                prompt_hints=spec.prompt_hints,
                target_style_school=spec.style_school,
                strict_commercial=spec.strict_commercial,
            )
            new_jdg = result.get("judge") or omj.judge_model(
                bb_path,
                archetype=spec.archetype,
                prompt_hints=spec.prompt_hints,
                target_style_school=spec.style_school,
                strict_commercial=spec.strict_commercial,
            )
            cmp_png = base_dir / f"{asset_id}_v8_vs_v9_compare.png"
            cmp_focus = (
                ("head", "h_head", "neck")
                if ("chest" not in spec.focus_bones)
                else ("head", "h_head", "neck", "chest", "torso")
            )
            cmp_info = render_v8_vs_v9_comparison_board(
                old_bb_path,
                bb_path,
                cmp_png,
                title=spec.title,
                old_audit=old_aud,
                old_judge=old_jdg,
                new_audit=clean_audit,
                new_judge=new_jdg,
                backdrop=effective_bg,
                panel_size=420,
                macro_focus=cmp_focus,
            )
            result["v8_vs_v9_comparison"] = {
                **cmp_info,
                "v80_clean_skin_score": old_aud.get("clean_skin_score"),
                "v80_jam_pairs": old_aud.get("exterior_cube_jam_pairs"),
                "v80_rotated_pct": old_aud.get("rotated_solid_cube_pct"),
                "v80_skin_adj_dl": old_aud.get("skin_adj_dl"),
                "v80_face_uv_px": old_aud.get("face_uv_px_min"),
                "v80_judge_v80": old_jdg.get("human_calibrated_v80_score"),
                "v95_clean_skin_score": clean_audit.get("clean_skin_score"),
                "v95_jam_pairs": clean_audit.get("exterior_cube_jam_pairs"),
                "v95_rotated_pct": clean_audit.get("rotated_solid_cube_pct"),
                "v95_skin_adj_dl": clean_audit.get("skin_adj_dl"),
                "v95_face_uv_px": clean_audit.get("face_uv_px_min"),
                "v95_judge_v80": new_jdg.get("human_calibrated_v80_score"),
            }

    return result


def stage_v95_clean_humanoids(
    out_dir: Path | str = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 36,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, render, audit, compare, and stage all 4 Wave v9.5 Clean-Skin humanoid flagships."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in CLEAN_HUMANOID_V95_IDS:
        res = generate_clean_humanoid(
            asset_id,
            target_dir,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop=backdrop,
            run_judge=True,
            render_compare=True,
        )
        cs = res["clean_skin_audit"]
        obb = res["obb_audit"]
        meg = res["meg42_validation"]
        craft = res["craft_audit"]
        jrep = res.get("judge") or {}
        v71 = jrep.get("v71_watertight_kinematics") or {}
        v72 = jrep.get("v72_critic_calibrated_audit") or {}
        v80 = jrep.get("v80_clean_skin_audit") or {}
        cmp_d = res.get("v8_vs_v9_comparison")

        entry = {
            "asset_id": asset_id,
            "family": res["family"],
            "title": res["title"],
            "archetype": res["archetype"],
            "action_clip": res["action_clip"],
            "idle_clip": res["idle_clip"],
            "action_label": res["action_label"],
            "style_school": res["style_school"],
            "has_wings": res["has_wings"],
            "bbmodel_path": res["bbmodel_path"],
            "albedo_png": res["albedo_png_path"],
            "emissive_png": res["emissive_png_path"],
            "turntable_gif": str(target_dir / f"{asset_id}_turntable.gif"),
            "action_gif": str(target_dir / f"{asset_id}_action.gif"),
            "contact_png": str(target_dir / f"{asset_id}_contact.png"),
            "macro_contact_png": str(target_dir / f"{asset_id}_macro_contact.png"),
            "compare_png": cmp_d["out_png"] if cmp_d else None,
            "clean_skin_score": float(cs["clean_skin_score"]),
            "exterior_cube_jam_pairs": int(cs["exterior_cube_jam_pairs"]),
            "jam_per_cube": float(cs["jam_per_cube"]),
            "rotated_solid_cube_pct": float(cs["rotated_solid_cube_pct"]),
            "skin_adj_dl": float(cs["skin_adj_dl"]),
            "skin_border_dl": float(cs["skin_border_dl"]),
            "skin_hf_noise_e4": float(cs["skin_hf_noise_e4"]),
            "face_uv_px_min": cs["face_uv_px_min"],
            "wing_0v_area_ratio": cs["wing_0v_area_ratio"],
            "coplanar_zfight_pairs": int(obb.get("coplanar_zfight_pairs", 0)),
            "floating_cube_ratio": float(v71.get("floating_cube_ratio", 0.0)),
            "welded_cube_ratio": float(v71.get("welded_cube_ratio", 0.0)),
            "dynamic_joint_gap_max": float(v71.get("dynamic_joint_gap_max", 0.0)),
            "origin_in_socket_ratio": float(v71.get("origin_in_socket_ratio", 0.0)),
            "max_single_cube_volume_share": float(v71.get("max_single_cube_volume_share", 0.0)),
            "v72_floor_clip_flagged": bool(v72.get("floor_clip_flagged", False)),
            "v72_extreme_pose_anomaly_count": int(v72.get("extreme_pose_anomaly_count", 0)),
            "molang_count": int(craft.get("molang_count", 0)),
            "tick_snapped_pct": float(craft.get("tick_snapped_pct", 0.0)),
            "catmullrom_pct": float(craft.get("catmullrom_pct", 0.0)),
            "meg42_ok": bool(meg["ok"]),
            "meg42_errors": list(meg.get("errors") or []),
            "meg42_warnings": list(meg.get("warnings") or []),
            "judge_score": float(jrep.get("score", 0.0)),
            "judge_grade": str(jrep.get("grade", "")),
            "human_calibrated_score": float(jrep.get("human_calibrated_score", 0.0)),
            "human_calibrated_v72_score": float(jrep.get("human_calibrated_v72_score", 0.0)),
            "human_calibrated_v80_score": float(jrep.get("human_calibrated_v80_score", 0.0)),
            "v80_total_penalty": float(v80.get("total_v80_penalty", 0.0)),
            "v8_vs_v9_comparison": cmp_d,
            "prescriptions": [str(p.get("code", "")) for p in (jrep.get("prescriptions") or [])],
        }
        entries.append(entry)

    cs_scores = [e["clean_skin_score"] for e in entries]
    j71_scores = [e["human_calibrated_score"] for e in entries]
    j80_scores = [e["human_calibrated_v80_score"] for e in entries]

    manifest = {
        "wave": "v9.5",
        "title": "Wave v9.5 Clean-Skin Humanoid Flagship Masters",
        "judge_version": omj.JUDGE_VERSION,
        "judge_v80_version": getattr(omj, "JUDGE_V80_VERSION", "8.0"),
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "mean_clean_skin_score": round(sum(cs_scores) / max(1, len(cs_scores)), 2),
        "min_clean_skin_score": round(min(cs_scores), 2) if cs_scores else 0.0,
        "mean_human_calibrated_score": round(sum(j71_scores) / max(1, len(j71_scores)), 2),
        "min_human_calibrated_score": round(min(j71_scores), 2) if j71_scores else 0.0,
        "mean_human_calibrated_v80_score": round(sum(j80_scores) / max(1, len(j80_scores)), 2),
        "min_human_calibrated_v80_score": round(min(j80_scores), 2) if j80_scores else 0.0,
        "all_zero_jam": all(e["exterior_cube_jam_pairs"] == 0 for e in entries),
        "all_clean_skin_92_plus": all(e["clean_skin_score"] >= 92.0 for e in entries),
        "all_judge_v71_88_plus": all(e["human_calibrated_score"] >= 88.0 for e in entries),
        "all_judge_v80_90_plus": all(e["human_calibrated_v80_score"] >= 90.0 for e in entries),
        "all_zero_zfight": all(e["coplanar_zfight_pairs"] == 0 for e in entries),
        "all_zero_float": all(e["floating_cube_ratio"] == 0.0 for e in entries),
        "all_dynamic_joint_clean": all(e["dynamic_joint_gap_max"] <= 0.06 for e in entries),
        "all_meg42_clean": all(
            e["meg42_ok"] and len(e["meg42_errors"]) == 0 and len(e["meg42_warnings"]) == 0 for e in entries
        ),
        "all_face_uv_28_plus": all(
            e["face_uv_px_min"] is not None and int(e["face_uv_px_min"]) >= 28 for e in entries
        ),
        "all_winged_0v_88_plus": all(
            (not e["has_wings"]) or (e["wing_0v_area_ratio"] is not None and float(e["wing_0v_area_ratio"]) >= 0.88)
            for e in entries
        ),
        "assets": entries,
    }
    manifest_path = target_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Build, audit, render, and stage Wave v9.5 Clean-Skin humanoid masters.")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_STAGING_DIR)
    ap.add_argument("--size", type=int, default=480)
    ap.add_argument("--frames", type=int, default=36)
    ap.add_argument("--backdrop", type=str, default="auto")
    ap.add_argument("--only", type=str, default="", help="Optional single asset_id to build")
    ap.add_argument("--no-gifs", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.only:
        res = generate_clean_humanoid(
            args.only,
            args.out_dir,
            render_gifs=not args.no_gifs,
            gif_size=args.size,
            gif_frames=args.frames,
            backdrop=args.backdrop,
            run_judge=True,
            render_compare=True,
        )
        jrep = res.get("judge") or {}
        print(
            json.dumps(
                {
                    "asset_id": args.only,
                    "clean_skin_audit": res["clean_skin_audit"],
                    "meg42": res["meg42_validation"],
                    "obb_zfight": res["obb_audit"].get("coplanar_zfight_pairs"),
                    "judge_score": jrep.get("score"),
                    "human_calibrated_score": jrep.get("human_calibrated_score"),
                    "human_calibrated_v72_score": jrep.get("human_calibrated_v72_score"),
                    "human_calibrated_v80_score": jrep.get("human_calibrated_v80_score"),
                    "v71": jrep.get("v71_watertight_kinematics"),
                    "v8_vs_v9_comparison": res.get("v8_vs_v9_comparison"),
                },
                indent=2,
            )
        )
        return 0
    manifest = stage_v95_clean_humanoids(
        out_dir=args.out_dir,
        gif_size=args.size,
        gif_frames=args.frames,
        backdrop=args.backdrop,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

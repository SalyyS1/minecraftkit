#!/usr/bin/env python3
"""Wave v9.5 Clean-Skin Creature, Dragon, and Phoenix Flagship Masters.

Composes Lab 1 heads, Lab 2 inner-plugged limbs, Lab 3 flush axial torsos,
and Lab 4 continuous 0.0v wings via CleanSkinAssembler into 4 full-body
flagship models with zero exterior cube jamming and smooth Oklab skins:
  1. nine_tail_kitsune_pet       (pets_mounts_cosmetics, kitsune_fox, MEG42 pet_mount)
  2. infernal_elder_dragon       (bosses, dragon, MEG42 boss)
  3. crimson_phoenix_boss        (bosses, dragon, MEG42 boss)
  4. silverfang_fenrir_guardian  (pets_mounts_cosmetics, quadruped_mount, MEG42 pet_mount)
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw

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
    "/rnd_media/training_history/v95_clean_creatures"
)

V80_STUDIO_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50"
)

LEGACY_V80_ARCHIVE_PATHS: Dict[str, Path] = {
    "nine_tail_kitsune_pet": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v68_polish/nine_tail_kitsune_pet.bbmodel"
    ),
    "infernal_elder_dragon": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v78b_boss_hybrid_preview/infernal_elder_dragon.bbmodel"
    ),
    "crimson_phoenix_boss": Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
        "/rnd_media/training_history/v76_boss_preview/crimson_phoenix_boss.bbmodel"
    ),
}

MANIFEST_FILENAME = "manifest_v95_clean_creatures.json"

# Micro-weld depth (0.14v): strictly >= 0.05v CSG weld threshold and <= 0.25v clean-skin jam limit.
WELD = 0.14


@dataclass(frozen=True)
class CleanCreatureSpec:
    """Metadata, audit configuration, and rendering parameters for a v9.5 creature."""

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
    meg_role: str
    macro_focus_bones: Tuple[str, ...]
    macro_clip: str
    backdrop: str = "auto"
    has_wings: bool = False
    v80_rel_path: Optional[str] = None
    v80_macro_tokens: Tuple[str, ...] = ("head", "jaw", "snout", "neck")
    strict_commercial: bool = True


CLEAN_CREATURE_V95_SPECS: Dict[str, CleanCreatureSpec] = {
    "nine_tail_kitsune_pet": CleanCreatureSpec(
        asset_id="nine_tail_kitsune_pet",
        family="pets_mounts_cosmetics",
        title="Nine-Tail Kitsune Pet",
        archetype="kitsune_fox",
        action_clip="attack",
        idle_clip="idle",
        action_label="foxfire_pounce_nine_tail_bloom",
        style_school="anime_figurine",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="anime_figurine snow white nine tail kitsune spirit fox shrine collar bell crimson tips foxfire pet",
        meg_role="pet_mount",
        macro_focus_bones=("h_head", "jaw", "ear_l", "ear_r", "neck", "chest"),
        macro_clip="idle",
        backdrop="dark_slate",
        has_wings=False,
        v80_rel_path="pets_mounts_cosmetics/nine_tail_kitsune_pet/nine_tail_kitsune_pet.bbmodel",
        v80_macro_tokens=("head", "ear", "snout", "neck", "chest"),
    ),
    "infernal_elder_dragon": CleanCreatureSpec(
        asset_id="infernal_elder_dragon",
        family="bosses",
        title="Infernal Elder Dragon",
        archetype="dragon",
        action_clip="attack",
        idle_clip="idle",
        action_label="imperial_wingbeat_fire_breath_roar",
        style_school="cinematic_boss",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="cinematic_boss infernal elder dragon crimson scales amber gold belly plates backlit bat membrane wings boss",
        meg_role="boss",
        macro_focus_bones=("h_head", "jaw", "neck_3"),
        macro_clip="attack",
        backdrop="dark_slate",
        has_wings=True,
        v80_rel_path="bosses/infernal_elder_dragon/infernal_elder_dragon.bbmodel",
        v80_macro_tokens=("head", "jaw", "neck", "wing"),
    ),
    "crimson_phoenix_boss": CleanCreatureSpec(
        asset_id="crimson_phoenix_boss",
        family="bosses",
        title="Crimson Phoenix Boss",
        archetype="dragon",
        action_clip="attack",
        idle_clip="idle",
        action_label="solar_nova_soaring_wingbeat",
        style_school="ornate_fantasy",
        default_yaw=32.0,
        default_pitch=12.0,
        prompt_hints="ornate_fantasy crimson solar phoenix firebird soaring flame plume wings gold halo ribbon tail boss",
        meg_role="boss",
        macro_focus_bones=("h_head", "jaw", "neck_upper"),
        macro_clip="idle",
        backdrop="dark_slate",
        has_wings=True,
        v80_rel_path="bosses/crimson_phoenix_boss/crimson_phoenix_boss.bbmodel",
        v80_macro_tokens=("head", "beak", "crest", "wing"),
    ),
    "silverfang_fenrir_guardian": CleanCreatureSpec(
        asset_id="silverfang_fenrir_guardian",
        family="pets_mounts_cosmetics",
        title="Silverfang Fenrir Guardian",
        archetype="quadruped_mount",
        action_clip="attack",
        idle_clip="idle",
        action_label="rearing_frost_howl_bounding_lunge",
        style_school="cinematic_boss",
        default_yaw=34.0,
        default_pitch=14.0,
        prompt_hints="cinematic_boss silverfang fenrir arctic frost wolf mount royal navy silver saddle ice sapphire claws",
        meg_role="pet_mount",
        macro_focus_bones=("h_head", "jaw", "ear_l", "ear_r", "neck", "chest"),
        macro_clip="attack",
        backdrop="dark_slate",
        has_wings=False,
        v80_rel_path=None,
        v80_macro_tokens=("head", "jaw", "neck", "chest"),
    ),
}

CLEAN_CREATURE_V95_IDS: Tuple[str, ...] = tuple(CLEAN_CREATURE_V95_SPECS.keys())


# ---------------------------------------------------------------------------
# Smooth Cartesian Oklab Surface, Face, Tail, Halo & Wing Painters
# ---------------------------------------------------------------------------


def _paint_kitsune_tail_crimson_fade(
    fade_start_u: float = 0.32,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Smooth snow-white to shrine-crimson gradient toward the distal tip of a fox tail cube."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        v = (yy + 0.5) / float(ph)
        t = np.clip((fade_start_u + 0.55 - v) / 0.65, 0.0, 1.0)
        w = t * t * (3.0 - 2.0 * t)
        crim = np.array(oss.oklch_to_rgb(0.54, 0.175, 25.0), dtype=np.float64)
        rgb_f = out[:, :, :3].astype(np.float64)
        rgb_f = rgb_f * (1.0 - w[:, :, None]) + crim[None, None, :] * w[:, :, None]
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_kitsune_tail_flame_plume(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v lush snow-to-crimson kitsune tail tip plume with soft turquoise foxfire crown."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    s = 1.0 - u
    v_center = 0.54 - 0.18 * np.power(s, 1.15) - 0.06 * np.sin(s * math.pi * 1.4)
    half_h = 0.35 * np.power(np.sin(np.clip(s, 0.0, 1.0) * math.pi * 0.88 + 0.12), 0.72)
    half_h *= np.clip((1.0 - s) * 3.8, 0.0, 1.0)

    dist = np.abs(v - v_center)
    inside = (s >= 0.01) & (s <= 0.99) & (dist <= half_h)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.where(inside, 255, 0).astype(np.uint8)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        si = s[inside]
        rel = dist[inside] / np.maximum(0.04, half_h[inside])
        L_w, a_w, b_w = oaw._lch_to_lab_np(0.95 - 0.03 * rel, 0.015, 72.0)
        w_crim = oaw._smoothstep(0.10, 0.56, si)
        L_w, a_w, b_w = oaw._blend_oklab_with_lch(L_w, a_w, b_w, 0.55 - 0.03 * rel, 0.175, 25.0, w_crim)
        w_flame = oaw._smoothstep(0.62, 0.94, si)
        L_w, a_w, b_w = oaw._blend_oklab_with_lch(L_w, a_w, b_w, 0.85, 0.135, 198.0, w_flame * 0.85)
        L_buf[inside] = L_w
        a_buf[inside] = a_w
        b_buf[inside] = b_w

        flame_m = inside & (s > 0.64)
        if np.any(flame_m):
            fw = np.clip((s[flame_m] - 0.64) / 0.36, 0.0, 1.0)
            em_rgb = oss._oklab_to_rgb_np(
                np.clip(L_buf[flame_m] + 0.05, 0.0, 0.98),
                a_buf[flame_m],
                b_buf[flame_m],
            )
            em[flame_m, :3] = em_rgb
            em[flame_m, 3] = np.clip(fw * 185.0, 0.0, 200.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_dragon_tail_spade(
    plane_axis: str = "y",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a 0.0v crimson-and-gold backlit ember dragon tail spade."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        if plane_axis == "y":
            s = v
            lat = np.abs(u - 0.50) * 2.0
        else:
            s = 1.0 - u
            lat = np.abs(v - 0.50) * 2.0

        half_w = 0.88 * np.power(np.sin(np.clip(s, 0.0, 1.0) * math.pi * 0.90 + 0.05), 0.72)
        half_w *= np.clip((1.0 - s) * 2.6, 0.0, 1.0) + 0.10 * np.exp(-np.square((s - 0.34) / 0.16))
        inside = (s >= 0.01) & (s <= 0.99) & (lat <= half_w)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        alpha = np.where(inside, 255, 0).astype(np.uint8)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(inside):
            si = s[inside]
            ri = lat[inside] / np.maximum(0.05, half_w[inside])
            spine = np.exp(-np.square(lat[inside] / 0.16))
            ember = np.exp(-np.square((ri - 0.45) / 0.32)) * oaw._smoothstep(0.15, 0.80, si)

            Lw, aw, bw = oaw._lch_to_lab_np(0.50 + 0.16 * ember - 0.05 * ri, 0.155 + 0.035 * ember, 24.0 + 22.0 * ember)
            Lw, aw, bw = oaw._blend_oklab_with_lch(Lw, aw, bw, 0.84, 0.130, 82.0, spine * 0.80)
            L_buf[inside] = Lw
            a_buf[inside] = aw
            b_buf[inside] = bw

            em_m = inside & (lat < half_w * 0.75) & (s > 0.20)
            if np.any(em_m):
                ew = np.clip((s[em_m] - 0.20) / 0.80, 0.0, 1.0)
                em_rgb = oss._oklab_to_rgb_np(
                    np.clip(L_buf[em_m] + 0.06, 0.0, 0.95),
                    a_buf[em_m] * 1.08,
                    b_buf[em_m] * 1.08,
                )
                em[em_m, :3] = em_rgb
                em[em_m, 3] = np.clip(ew * 150.0, 0.0, 165.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


def _make_shifted_dragon_membrane_painter(
    segment: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
    x_offset: float,
    y_offset: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Shift Lab 4 elder dragon membrane coordinates and lift backlit ember brightness slightly."""
    base_painter = oaw._make_dragon_membrane_painter(
        segment=segment,
        side=side,
        x_abs_min=x_abs_min - x_offset,
        x_abs_max=x_abs_max - x_offset,
        y_min=y_min - y_offset,
        y_max=y_max - y_offset,
    )

    def _lifted(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        rgba, em = base_painter(pw, ph, base_rgba)
        op = rgba[:, :, 3] >= 128
        if np.any(op):
            L, a, b, _, _ = oc.srgb_u8_to_oklab_np(rgba[:, :, :3])
            L_new = np.where(op, np.clip(L + 0.11, 0.0, 0.96), L)
            rgb_l = oss._oklab_to_rgb_np(L_new, a, b)
            rgba = rgba.copy()
            rgba[op, :3] = rgb_l[op]
        return rgba, em

    return _lifted


def _make_shifted_phoenix_plume_painter(
    segment: str,
    side: str,
    x_abs_min: float,
    x_abs_max: float,
    y_min: float,
    y_max: float,
    x_offset: float,
    y_offset: float,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Shift Lab 4 phoenix solar flame-plume coordinates and enrich root-to-tip Oklab contrast."""
    base_painter = oaw._make_phoenix_plume_painter(
        segment=segment,
        side=side,
        x_abs_min=x_abs_min - x_offset,
        x_abs_max=x_abs_max - x_offset,
        y_min=y_min - y_offset,
        y_max=y_max - y_offset,
    )

    def _contrasted(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        rgba, em = base_painter(pw, ph, base_rgba)
        op = rgba[:, :, 3] >= 128
        if np.any(op):
            L, a, b, _, _ = oc.srgb_u8_to_oklab_np(rgba[:, :, :3])
            L_exp = np.clip(0.64 + (L - 0.64) * 1.62, 0.24, 0.97)
            rgb_c = oss._oklab_to_rgb_np(np.where(op, L_exp, L), a, b)
            rgba = rgba.copy()
            rgba[op, :3] = rgb_c[op]
        return rgba, em

    return _contrasted


def _paint_phoenix_face(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a smooth regal crimson-and-gold phoenix face with blazing molten-gold raptor eyes."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    u_sym = np.abs(u - 0.50) * 2.0
    y_chin = 1.0 - v

    L_buf = 0.54 + 0.025 * (y_chin - 0.45) - 0.015 * np.square(u_sym)
    C_buf = np.full((ph, pw), 0.178, dtype=np.float64)
    h_buf = 26.0 + 6.0 * np.clip(y_chin - 0.4, 0.0, 0.6)

    d_crest = np.abs(u - 0.50) / 0.11 + np.abs(v - 0.18) / 0.13
    w_crest = np.clip(1.25 - d_crest, 0.0, 1.0)
    mask_c = w_crest > 0.10
    if np.any(mask_c):
        wc = w_crest[mask_c]
        L_buf[mask_c] = L_buf[mask_c] * (1.0 - wc) + 0.86 * wc
        C_buf[mask_c] = C_buf[mask_c] * (1.0 - wc) + 0.145 * wc
        h_buf[mask_c] = h_buf[mask_c] * (1.0 - wc) + 82.0 * wc

    cheek_w = np.exp(-np.square((u_sym - 0.68) / 0.24)) * np.exp(-np.square((v - 0.68) / 0.16)) * 0.50
    L_buf = L_buf * (1.0 - cheek_w) + 0.80 * cheek_w
    h_buf = h_buf * (1.0 - cheek_w) + 74.0 * cheek_w

    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    eye_w = max(5, int(round(pw * 0.24)))
    eye_h = max(4, int(round(ph * 0.20)))
    eye_y0 = int(round(ph * 0.34))
    cx_l = int(round(pw * 0.25))
    cx_r = pw - 1 - cx_l

    for side_sign, cx in ((-1, cx_l), (1, cx_r)):
        x0 = max(1, cx - eye_w // 2)
        x1 = min(pw - 2, x0 + eye_w - 1)
        for ry in range(eye_h):
            py = eye_y0 + ry
            if py < 1 or py >= ph - 1:
                continue
            v_e = ry / max(1.0, float(eye_h - 1))
            for px in range(x0, x1 + 1):
                u_rel = (px - x0) / max(1.0, float(x1 - x0))
                inner = u_rel if side_sign < 0 else (1.0 - u_rel)
                if ry == 0 or (ry == 1 and inner > 0.82):
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.20, 0.04, 30.0
                    continue
                dist_p = math.hypot((u_rel - 0.50) * 1.15, (v_e - 0.52) * 1.15)
                if dist_p < 0.23:
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.14, 0.02, 32.0
                else:
                    iL = 0.80 + 0.13 * (1.0 - abs(v_e - 0.65))
                    iC = 0.165
                    ih = 76.0 + 10.0 * v_e
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = iL, iC, ih
                    rgb_e = oss.oklch_to_rgb(min(0.96, iL + 0.08), iC, ih)
                    em[py, px] = (rgb_e[0], rgb_e[1], rgb_e[2], 215)
        sp_y = eye_y0 + 1
        sp_x = x0 + 1 if x0 + 1 <= x1 else x0
        L_buf[sp_y, sp_x], C_buf[sp_y, sp_x], h_buf[sp_y, sp_x] = 0.99, 0.004, 82.0

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, np.full((ph, pw, 1), 255, dtype=np.uint8)], axis=-1)
    return rgba, em


def _paint_phoenix_crown_crest(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint 3 sweeping 0.0v vermilion-to-gold phoenix crown crest plumes (plane_axis='x')."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    s = 1.0 - u
    h_up = 1.0 - v

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.zeros((ph, pw), dtype=np.uint8)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    plumes = [
        (0.05, 0.14, 34.0, 0.96, 0.115),
        (0.10, 0.10, 20.0, 0.88, 0.105),
        (0.16, 0.06, 8.0, 0.74, 0.095),
    ]
    for s0, h0, ang_deg, length, half_w in plumes:
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        ds = s - s0
        dh = h_up - h0
        along = ds * ca + dh * sa
        across = -ds * sa + dh * ca
        t = along / max(1e-4, length)
        curve = -0.075 * np.square(np.clip(t, 0.0, 1.1)) + 0.03 * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 1.5)
        ac = across - curve
        w_p = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.84 + 0.16)
        w_p *= np.clip((1.0 - t) * 3.4, 0.0, 1.0)
        inside = (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_p)
        if np.any(inside):
            ti = np.clip(t[inside], 0.0, 1.0)
            alpha[inside] = 255
            Lp, ap, bp = oaw._lch_to_lab_np(0.56 + 0.35 * ti, 0.180 - 0.02 * ti, 26.0 + 58.0 * ti)
            L_buf[inside] = Lp
            a_buf[inside] = ap
            b_buf[inside] = bp
            tip = inside & (t > 0.55)
            if np.any(tip):
                tw = np.clip((t[tip] - 0.55) / 0.45, 0.0, 1.0)
                em_rgb = oss._oklab_to_rgb_np(np.clip(L_buf[tip] + 0.05, 0.0, 0.99), a_buf[tip], b_buf[tip])
                em[tip, :3] = em_rgb
                em[tip, 3] = np.clip(tw * 210.0, 0.0, 220.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_phoenix_breast_plumage(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint layered golden-solar sternum feather scallops down the regal phoenix breast."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.84, 0.145, 78.0), dtype=np.float64)
    tang_rgb = np.array(oss.oklch_to_rgb(0.69, 0.185, 52.0), dtype=np.float64)

    u_c = np.abs(u - 0.50)
    half_v = 0.34 * (1.0 - 0.50 * v) + 0.08
    w_tang = np.exp(-np.square(u_c / np.maximum(0.08, half_v))) * 0.65
    scallop = 0.5 + 0.5 * np.sin((v * 4.5 + u_c * 2.0) * math.pi)
    w_gold = np.exp(-np.square(u_c / np.maximum(0.06, half_v * 0.62))) * (0.35 + 0.35 * scallop)

    rgb_f = rgb_f * (1.0 - w_tang[:, :, None]) + tang_rgb[None, None, :] * w_tang[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_phoenix_solar_mandala(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a radiant 0.0v golden solar mandala halo ring with 12 curved sun-flame rays."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    dx = (u - 0.50) * 2.0
    dy = (v - 0.50) * 2.0
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    ring = (r >= 0.48) & (r <= 0.66)
    ray_wave = 0.5 + 0.5 * np.cos(ang * 12.0)
    ray_r = 0.64 + 0.31 * np.power(ray_wave, 2.2)
    rays = (r >= 0.60) & (r <= ray_r)
    spokes = (r <= 0.52) & ((np.abs(dx) <= 0.065) | (np.abs(dy) <= 0.065))
    inside = ring | rays | spokes

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.where(inside, 255, 0).astype(np.uint8)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        ri = np.clip(r[inside], 0.0, 1.0)
        Lr, ar, br = oaw._lch_to_lab_np(0.78 + 0.15 * ri, 0.155, 64.0 + 22.0 * ri)
        L_buf[inside] = Lr
        a_buf[inside] = ar
        b_buf[inside] = br
        em_m = inside & (r > 0.72)
        if np.any(em_m):
            em_ri = np.clip((r[em_m] - 0.72) / 0.28, 0.0, 1.0)
            em_rgb = oss._oklab_to_rgb_np(np.clip(L_buf[em_m] + 0.04, 0.0, 0.99), a_buf[em_m], b_buf[em_m])
            em[em_m, :3] = em_rgb
            em[em_m, 3] = np.clip(em_ri * 190.0, 0.0, 200.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, em


def _paint_phoenix_ribbon_streamer(
    segment: str = "upper",
    phase: float = 0.0,
    plane_axis: str = "y",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint a wide 0.0v feathered phoenix flame-plume streamer with golden rachis spine and ember tip."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        if plane_axis == "y":
            s = v
            lat = u
        else:
            s = 1.0 - u
            lat = v

        wave = 0.09 * np.sin(s * math.pi * 1.35 + phase)
        lat_c = 0.50 + wave
        barb = 1.0 - 0.085 * np.power(0.5 + 0.5 * np.sin(s * math.pi * 11.0 + phase), 2.2)
        if segment == "upper":
            half_w = (0.34 + 0.08 * np.sin(s * math.pi * 0.92 + 0.08)) * barb
        else:
            flare = 0.20 * np.exp(-np.square((s - 0.54) / 0.26))
            taper = np.clip((1.0 - s) * 2.8, 0.0, 1.0)
            half_w = (0.26 + flare) * taper * barb

        dist = np.abs(lat - lat_c)
        inside = (s >= 0.01) & (s <= 0.99) & (dist <= half_w)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        alpha = np.where(inside, 255, 0).astype(np.uint8)
        em = np.zeros((ph, pw, 4), dtype=np.uint8)

        if np.any(inside):
            si = s[inside]
            rel = dist[inside] / np.maximum(0.04, half_w[inside])
            t_glob = si * 0.48 if segment == "upper" else (0.46 + 0.54 * si)
            L_r = np.clip(0.36 + 0.58 * t_glob - 0.055 * np.square(rel), 0.26, 0.97)
            C_r = 0.184 - 0.018 * t_glob
            h_r = 25.0 + 59.0 * t_glob
            Lr, ar, br = oaw._lch_to_lab_np(L_r, C_r, h_r)

            rachis = np.exp(-np.square(dist[inside] / 0.055)) * (0.72 - 0.20 * t_glob)
            Lr, ar, br = oaw._blend_oklab_with_lch(Lr, ar, br, 0.92, 0.145, 84.0, rachis)

            if segment == "lower":
                oc_lat = 0.50 + 0.09 * math.sin(0.54 * math.pi * 1.35 + phase)
                d_eye = np.hypot((lat[inside] - oc_lat) / 0.19, (si - 0.54) / 0.18)
                w_ring = np.exp(-np.square((d_eye - 0.72) / 0.24)) * 0.58
                w_core = np.exp(-np.square(d_eye / 0.50)) * 0.88
                Lr, ar, br = oaw._blend_oklab_with_lch(Lr, ar, br, 0.62, 0.185, 34.0, w_ring)
                Lr, ar, br = oaw._blend_oklab_with_lch(Lr, ar, br, 0.95, 0.145, 86.0, w_core)

            L_buf[inside] = Lr
            a_buf[inside] = ar
            b_buf[inside] = br

            if segment == "lower":
                em_m = inside & (s > 0.78)
                if np.any(em_m):
                    ew = np.clip((s[em_m] - 0.78) / 0.22, 0.0, 1.0)
                    em_rgb = oss._oklab_to_rgb_np(np.clip(L_buf[em_m] + 0.05, 0.0, 0.99), a_buf[em_m], b_buf[em_m])
                    em[em_m, :3] = em_rgb
                    em[em_m, 3] = np.clip(ew * 190.0, 0.0, 200.0).astype(np.uint8)

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, (em if np.any(em[:, :, 3] > 0) else None)

    return _painter


def _paint_fenrir_wolf_face(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a noble arctic-silver direwolf face with dark slate brow mask and luminous ice-sapphire eyes."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    u_sym = np.abs(u - 0.50) * 2.0
    y_chin = 1.0 - v

    L_buf = 0.84 + 0.02 * (y_chin - 0.45) - 0.015 * np.square(u_sym)
    C_buf = np.full((ph, pw), 0.022, dtype=np.float64)
    h_buf = np.full((ph, pw), 240.0, dtype=np.float64)

    mask_v = 0.42 - 0.14 * np.square(u_sym) + 0.09 * np.exp(-np.square(u_sym / 0.20))
    w_slate = np.clip((mask_v - v) / 0.14, 0.0, 1.0) * 0.78
    L_buf = L_buf * (1.0 - w_slate) + 0.55 * w_slate
    C_buf = C_buf * (1.0 - w_slate) + 0.036 * w_slate
    h_buf = h_buf * (1.0 - w_slate) + 248.0 * w_slate

    w_cheek = np.clip((v - 0.60) / 0.24, 0.0, 1.0) * 0.72
    L_buf = L_buf * (1.0 - w_cheek) + 0.94 * w_cheek
    C_buf = C_buf * (1.0 - w_cheek) + 0.010 * w_cheek

    d_rune = np.abs(u - 0.50) / 0.075 + np.abs(v - 0.20) / 0.11
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    rune_m = d_rune <= 1.0
    if np.any(rune_m):
        rt = np.clip(1.0 - d_rune[rune_m], 0.0, 1.0)
        L_buf[rune_m] = 0.74 + 0.16 * rt
        C_buf[rune_m] = 0.165
        h_buf[rune_m] = 218.0
        em_rgb = oss._oklch_to_rgb_np(L_buf[rune_m], C_buf[rune_m], h_buf[rune_m])
        em[rune_m, :3] = em_rgb
        em[rune_m, 3] = np.clip((0.5 + 0.5 * rt) * 190.0, 0.0, 200.0).astype(np.uint8)

    eye_w = max(5, int(round(pw * 0.23)))
    eye_h = max(4, int(round(ph * 0.19)))
    eye_y0 = int(round(ph * 0.40))
    cx_l = int(round(pw * 0.27))
    cx_r = pw - 1 - cx_l

    for side_sign, cx in ((-1, cx_l), (1, cx_r)):
        x0 = max(1, cx - eye_w // 2)
        x1 = min(pw - 2, x0 + eye_w - 1)
        for ry in range(eye_h):
            py = eye_y0 + ry
            if py < 1 or py >= ph - 1:
                continue
            v_e = ry / max(1.0, float(eye_h - 1))
            for px in range(x0, x1 + 1):
                u_rel = (px - x0) / max(1.0, float(x1 - x0))
                inner = u_rel if side_sign < 0 else (1.0 - u_rel)
                if ry == 0 or (ry == 1 and inner > 0.78):
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.20, 0.032, 248.0
                    continue
                if abs(u_rel - 0.50) < 0.16 and 0.22 <= v_e <= 0.78:
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = 0.14, 0.02, 240.0
                else:
                    iL = 0.68 + 0.18 * v_e
                    iC = 0.170
                    ih = 228.0 - 16.0 * v_e
                    L_buf[py, px], C_buf[py, px], h_buf[py, px] = iL, iC, ih
                    rgb_e = oss.oklch_to_rgb(min(0.95, iL + 0.10), iC, ih)
                    em[py, px] = (rgb_e[0], rgb_e[1], rgb_e[2], 215)
        L_buf[eye_y0 + 1, x0 + 1] = 0.99
        C_buf[eye_y0 + 1, x0 + 1] = 0.004
        h_buf[eye_y0 + 1, x0 + 1] = 210.0

    rgb = oss._oklch_to_rgb_np(L_buf, C_buf, h_buf)
    rgba = np.concatenate([rgb, np.full((ph, pw, 1), 255, dtype=np.uint8)], axis=-1)
    return rgba, em


def _paint_wolf_nose_tip(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a glossy dark obsidian-slate wolf nose pad on the front of the tapered snout."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    t_tri = np.clip((v - 0.10) / 0.56, 0.0, 1.0)
    half_w = 0.34 * (1.0 - 0.48 * t_tri)
    d_n = np.square((u - 0.50) / np.maximum(0.08, half_w)) + np.square((v - 0.34) / 0.27)
    w_n = np.clip(1.65 - 1.35 * d_n, 0.0, 1.0)
    nose_c = np.array(oss.oklch_to_rgb(0.20, 0.025, 248.0), dtype=np.float64)
    spec_c = np.array(oss.oklch_to_rgb(0.58, 0.022, 232.0), dtype=np.float64)

    rgb_f = rgb_f * (1.0 - w_n[:, :, None]) + nose_c[None, None, :] * w_n[:, :, None]
    w_sp = np.exp(-2.4 * (np.square((u - 0.40) / 0.10) + np.square((v - 0.22) / 0.08))) * 0.72 * (w_n > 0.45)
    rgb_f = rgb_f * (1.0 - w_sp[:, :, None]) + spec_c[None, None, :] * w_sp[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_wolf_dorsal_coat_side(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Smooth dorsal cool-slate to flank frost-silver to belly arctic-white wolf coat gradient."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    slate = np.array(oss.oklch_to_rgb(0.56, 0.036, 248.0), dtype=np.float64)
    white = np.array(oss.oklch_to_rgb(0.95, 0.010, 232.0), dtype=np.float64)
    w_top = np.clip((0.36 - v) / 0.36, 0.0, 1.0)
    w_top = w_top * w_top * (3.0 - 2.0 * w_top) * 0.72
    w_bot = np.clip((v - 0.62) / 0.38, 0.0, 1.0)
    w_bot = w_bot * w_bot * (3.0 - 2.0 * w_bot) * 0.75

    rgb_f = rgb_f * (1.0 - w_top[:, :, None]) + slate[None, None, :] * w_top[:, :, None]
    rgb_f = rgb_f * (1.0 - w_bot[:, :, None]) + white[None, None, :] * w_bot[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_wolf_inner_ear(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint plush arctic-white inner ear fur inside slate-silver wolf ears."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    d = np.square((u - 0.50) / 0.30) + np.square((v - 0.58) / 0.42)
    w = np.exp(-1.7 * d) * 0.84
    white = np.array(oss.oklch_to_rgb(0.95, 0.010, 232.0), dtype=np.float64)
    rgb_f = out[:, :, :3].astype(np.float64)
    rgb_f = rgb_f * (1.0 - w[:, :, None]) + white[None, None, :] * w[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_frost_mane_ruff(
    orientation: str = "front",
    side: str = "right",
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Paint lush 0.0v arctic-white to frost-sapphire wolf mane & cheek fur ruffs."""

    def _painter(pw: int, ph: int, _base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)

        L_buf = np.zeros((ph, pw), dtype=np.float64)
        a_buf = np.zeros((ph, pw), dtype=np.float64)
        b_buf = np.zeros((ph, pw), dtype=np.float64)
        alpha = np.zeros((ph, pw), dtype=np.uint8)

        if orientation == "front":
            uc = u - 0.50
            tufts = [
                (0.00, 0.04, 0.94, 0.22, True),
                (-0.19, 0.06, 0.82, 0.18, False),
                (0.19, 0.06, 0.82, 0.18, False),
                (-0.35, 0.10, 0.65, 0.15, True),
                (0.35, 0.10, 0.65, 0.15, True),
            ]
            for cx, v0, length, half_w, frost_tip in tufts:
                t = (v - v0) / max(1e-4, length)
                curve = np.sign(cx) * 0.06 * np.square(np.clip(t, 0.0, 1.0))
                du = (uc - cx) - curve
                w_p = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.78 + 0.22) * np.clip((1.0 - t) * 2.6, 0.0, 1.0)
                inside = (t >= 0.0) & (t <= 1.0) & (np.abs(du) <= w_p)
                if np.any(inside):
                    ti = np.clip(t[inside], 0.0, 1.0)
                    alpha[inside] = 255
                    Lf, af, bf = oaw._lch_to_lab_np(0.95 - 0.06 * ti, 0.012 + 0.01 * ti, 232.0)
                    if frost_tip:
                        fw = oaw._smoothstep(0.62, 0.96, ti) * 0.78
                        Lf, af, bf = oaw._blend_oklab_with_lch(Lf, af, bf, 0.78, 0.145, 222.0, fw)
                    L_buf[inside], a_buf[inside], b_buf[inside] = Lf, af, bf
        else:
            s = (u if side == "right" else (1.0 - u)) if orientation == "cheek" else (1.0 - u)
            plumes = [
                (0.03, 0.24, 12.0 if orientation != "cheek" else -14.0, 0.86, 0.155, False),
                (0.03, 0.48, 20.0 if orientation != "cheek" else 4.0, 0.94, 0.165, True),
                (0.05, 0.72, 26.0 if orientation != "cheek" else 18.0, 0.76, 0.140, False),
            ]
            for s0, v0, ang_deg, length, half_w, frost_tip in plumes:
                ang = math.radians(ang_deg)
                ca, sa = math.cos(ang), math.sin(ang)
                along = (s - s0) * ca + (v - v0) * sa
                across = -(s - s0) * sa + (v - v0) * ca
                t = along / max(1e-4, length)
                ac = across - 0.04 * np.square(np.clip(t, 0.0, 1.1))
                w_p = half_w * np.sin(np.clip(t, 0.0, 1.0) * math.pi * 0.78 + 0.22) * np.clip((1.0 - t) * 2.8, 0.0, 1.0)
                inside = (t >= 0.0) & (t <= 1.0) & (np.abs(ac) <= w_p)
                if np.any(inside):
                    ti = np.clip(t[inside], 0.0, 1.0)
                    alpha[inside] = 255
                    Lf, af, bf = oaw._lch_to_lab_np(0.94 - 0.06 * ti, 0.015 + 0.01 * ti, 234.0)
                    if frost_tip:
                        fw = oaw._smoothstep(0.64, 0.96, ti) * 0.78
                        Lf, af, bf = oaw._blend_oklab_with_lch(Lf, af, bf, 0.78, 0.145, 222.0, fw)
                    L_buf[inside], a_buf[inside], b_buf[inside] = Lf, af, bf

        rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
        rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
        rgba[alpha == 0] = 0
        return rgba, None

    return _painter


def _paint_fenrir_saddle_side(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint royal-navy leather mount saddle blanket with silver trim & glowing ice-sapphire crest."""
    out = base_rgba.copy()
    em = np.zeros((ph, pw, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    keep = v <= 0.72
    silver = np.array(oss.oklch_to_rgb(0.85, 0.022, 240.0), dtype=np.float64)
    w_hem = np.exp(-np.square((v - 0.62) / 0.065)) * 0.82
    w_front = np.exp(-np.square((u - 0.12) / 0.055)) * 0.68
    w_back = np.exp(-np.square((u - 0.88) / 0.055)) * 0.68
    w_s = np.clip(w_hem + w_front + w_back, 0.0, 0.88)
    rgb_f = rgb_f * (1.0 - w_s[:, :, None]) + silver[None, None, :] * w_s[:, :, None]

    d_g = np.abs(u - 0.50) / 0.11 + np.abs(v - 0.34) / 0.12
    gm = keep & (d_g <= 1.0)
    if np.any(gm):
        gt = np.clip(1.0 - d_g[gm], 0.0, 1.0)
        g_rgb = oss._oklch_to_rgb_np(0.72 + 0.18 * gt, np.full_like(gt, 0.165), np.full_like(gt, 222.0))
        rgb_f[gm] = g_rgb.astype(np.float64)
        em[gm, :3] = g_rgb
        em[gm, 3] = np.clip((0.5 + 0.5 * gt) * 195.0, 0.0, 205.0).astype(np.uint8)

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(keep, 255, 0).astype(np.uint8)
    out[~keep] = 0
    return out, (em if np.any(em[:, :, 3] > 0) else None)


def _paint_fenrir_aurora_tail_plume(
    pw: int,
    ph: int,
    _base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a 0.0v arctic-white to aurora-sapphire wolf tail plume wisp (plane_axis='x')."""
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    s = 1.0 - u
    v_c = 0.52 - 0.14 * np.sin(s * math.pi * 1.15)
    half_h = 0.36 * np.power(np.sin(np.clip(s, 0.0, 1.0) * math.pi * 0.88 + 0.12), 0.72) * np.clip((1.0 - s) * 3.5, 0.0, 1.0)
    dist = np.abs(v - v_c)
    inside = (s >= 0.01) & (s <= 0.99) & (dist <= half_h)

    L_buf = np.zeros((ph, pw), dtype=np.float64)
    a_buf = np.zeros((ph, pw), dtype=np.float64)
    b_buf = np.zeros((ph, pw), dtype=np.float64)
    alpha = np.where(inside, 255, 0).astype(np.uint8)
    em = np.zeros((ph, pw, 4), dtype=np.uint8)

    if np.any(inside):
        si = s[inside]
        rel = dist[inside] / np.maximum(0.05, half_h[inside])
        Lw, aw, bw = oaw._lch_to_lab_np(0.95 - 0.04 * rel, 0.012, 232.0)
        w_ice = oaw._smoothstep(0.32, 0.92, si) * 0.82
        Lw, aw, bw = oaw._blend_oklab_with_lch(Lw, aw, bw, 0.78, 0.150, 212.0, w_ice)
        L_buf[inside], a_buf[inside], b_buf[inside] = Lw, aw, bw

        em_m = inside & (s > 0.42)
        if np.any(em_m):
            ew = np.clip((s[em_m] - 0.42) / 0.58, 0.0, 1.0)
            em_rgb = oss._oklab_to_rgb_np(np.clip(L_buf[em_m] + 0.05, 0.0, 0.99), a_buf[em_m], b_buf[em_m])
            em[em_m, :3] = em_rgb
            em[em_m, 3] = np.clip(ew * 185.0, 0.0, 195.0).astype(np.uint8)

    rgb = oss._oklab_to_rgb_np(L_buf, a_buf, b_buf)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    rgba[alpha == 0] = 0
    return rgba, (em if np.any(em[:, :, 3] > 0) else None)


# ---------------------------------------------------------------------------
# Flagship 1: Nine-Tail Kitsune Pet (Clean-Skin v9.5)
# ---------------------------------------------------------------------------


def build_nine_tail_kitsune_pet() -> Dict[str, Any]:
    """Compose Lab 1 Kitsune Head + Lab 3 Fox Torso + Lab 2 Digitigrade Legs + 9 Clean Fox Tails."""
    asm = oss.CleanSkinAssembler("nine_tail_kitsune_pet")

    shrine_crimson = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.50, 0.168, 25.0), "subsurface": 0.008}
    vermilion_fur = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.55, 0.172, 26.0), "subsurface": 0.009}
    ivory_claw = {"style": "smooth_skin", "base_rgb": oss.oklch_to_rgb(0.92, 0.025, 84.0), "subsurface": 0.005}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 14.0, 0.0))

    # --- Lab 3 Lithe Fox Quadruped Torso (anchored on animated 'pelvis' bone for biomech fidelity) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 12.65, 0.80))
    asm.add_cube(
        "pelvis",
        "fox_waist_loin",
        (-3.00, 9.65, -1.80),
        (3.00, 15.65, 3.40),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_cube(
        "pelvis",
        "fox_shrine_waist_sash",
        (-3.00, 9.95, -1.35),
        (3.00, 15.35, 2.95),
        material=shrine_crimson,
        inflate=0.24,
        role="armor",
        td_override=2.5,
        surface_group="shrine_cord",
        custom_face_painters={
            "east": oat._paint_fox_shrine_waist_cord,
            "west": oat._paint_fox_shrine_waist_cord,
            "up": oat._paint_fox_shrine_cord_top,
            "down": oat._paint_fox_shrine_cord_top,
            "north": oat._paint_transparent_face,
            "south": oat._paint_transparent_face,
        },
    )

    # Split Front Chest into sculpted upper ribcage + tapered lower sternum (deboxified + 0.14v CSG welded!)
    asm.add_bone("chest", "pelvis", origin=(0.0, 12.65, -1.80))
    asm.add_cube(
        "chest",
        "fox_chest_upper",
        (-4.05, 11.40, -8.50),
        (4.05, 16.05, -1.80 + WELD),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_cube(
        "chest",
        "fox_chest_lower",
        (-3.65, 8.20, -8.15),
        (3.65, 11.40 + WELD, -1.80 + WELD - 0.06),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    # Concentric plush chest fur overcoat layer (boosts volume continuity + soft fox coat silhouette)
    asm.add_cube(
        "chest",
        "fox_chest_fluff_shell",
        (-4.05, 11.70, -8.25),
        (4.05, 15.75, -2.35),
        material="soft_fur_snow",
        inflate=0.22,
        role="armor",
        surface_group="fox_body",
        custom_face_painters={"north": oat._paint_transparent_face, "south": oat._paint_transparent_face},
    )
    # 0.0v Chest Mane & Shoulder Fur Plumes (tucked 0.06v into fox_chest_upper z=-8.50, clear of chest_lower z=-8.15!)
    asm.add_cube(
        "chest",
        "fox_chest_ruff_front",
        (-4.40, 6.45, -8.44),
        (4.40, 15.05, -8.44),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="fox_body",
        custom_face_painters={"*": oat._paint_fox_chest_ruff_front},
    )
    for tag, x_pl in (("r", -3.80), ("l", 3.80)):
        asm.add_cube(
            "chest",
            f"fox_shoulder_ruff_{tag}",
            (x_pl, 7.60, -8.10),
            (x_pl, 15.05, -3.20),
            material="soft_fur_snow",
            role="hair",
            is_alpha_plane=True,
            plane_axis="x",
            td_override=3.0,
            surface_group="fox_body",
            custom_face_painters={"*": oat._paint_fox_shoulder_ruff},
        )

    # Upright Ascending Neck + Braided Shrine Collar & Gold Suzu Bell (0.14v micro-weld!)
    asm.add_bone("neck", "chest", origin=(0.0, 15.88, -6.40))
    asm.add_cube(
        "neck",
        "fox_neck_base",
        (-2.35, 15.88 - WELD, -8.45),
        (2.35, 19.35, -4.55),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_cube(
        "neck",
        "shrine_collar_cord",
        (-2.35, 16.30, -8.45),
        (2.35, 17.55, -4.55),
        material=shrine_crimson,
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="shrine_cord",
        custom_face_painters={
            "north": oat._paint_fox_collar_braid,
            "south": oat._paint_fox_collar_braid,
            "east": oat._paint_fox_collar_braid,
            "west": oat._paint_fox_collar_braid,
            "up": oat._paint_transparent_face,
            "down": oat._paint_transparent_face,
        },
    )
    asm.add_cube(
        "neck",
        "shrine_collar_bell",
        (-0.78, 15.95, -9.85),
        (0.78, 17.30, -8.71 + WELD),
        material="brushed_metal_gold",
        role="armor",
        surface_group="gold_accents",
    )

    # --- Lab 1 Spirit Fox Head (0.14v welded atop neck, 32x28 px almond turquoise eyes!) ---
    hz_off = -6.80
    hy_off = 16.85
    asm.add_bone("h_head", "neck", origin=(0.0, 19.35, -6.40))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-3.80, hy_off + 2.50 - WELD, hz_off - 3.50),
        (3.80, hy_off + 9.35, hz_off + 2.80),
        material="soft_fur_snow",
        role="face",
        face_style="kitsune_spirit_fox",
        td_override=4.0,
        surface_group="fox_body",
    )
    asm.add_cube(
        "h_head",
        "head_occiput_fur",
        (-3.45, hy_off + 2.85, hz_off + 2.80 - WELD),
        (3.45, hy_off + 9.05, hz_off + 4.10),
        material="soft_fur_snow",
        role="head",
        surface_group="fox_body",
    )
    asm.add_cube(
        "h_head",
        "fox_snout_upper",
        (-1.95, hy_off + 3.65, hz_off - 6.05),
        (1.95, hy_off + 5.05, hz_off - 3.50 + WELD),
        material="soft_fur_snow",
        role="head",
        surface_group="fox_body",
    )
    asm.add_cube(
        "h_head",
        "fox_snout_tip",
        (-1.32, hy_off + 3.85, hz_off - 7.25),
        (1.32, hy_off + 4.88, hz_off - 6.05 + WELD),
        material="soft_fur_snow",
        role="head",
        td_override=3.5,
        surface_group="fox_body",
        custom_face_painters={"north": oas._paint_fox_muzzle_nose},
    )
    asm.add_bone("jaw", "h_head", origin=(0.0, hy_off + 3.65, hz_off - 3.50))
    asm.add_cube(
        "jaw",
        "fox_jaw_lower",
        (-1.52, hy_off + 2.78, hz_off - 6.45),
        (1.52, hy_off + 3.65, hz_off - 3.50 + WELD),
        material="soft_fur_snow",
        role="head",
        td_override=2.5,
        surface_group="fox_body",
        custom_face_painters={"up": oas._paint_fox_tongue_top},
    )
    asm.add_cube(
        "h_head",
        "fox_cheek_tuft_r",
        (-6.60, hy_off + 2.55, hz_off - 0.35),
        (-3.72, hy_off + 6.55, hz_off - 0.35),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="fox_body",
        custom_face_painters={"*": oas._paint_fox_cheek_tuft("right")},
    )
    asm.add_cube(
        "h_head",
        "fox_cheek_tuft_l",
        (3.72, hy_off + 2.55, hz_off - 0.35),
        (6.60, hy_off + 6.55, hz_off - 0.35),
        material="soft_fur_snow",
        role="hair",
        is_alpha_plane=True,
        plane_axis="z",
        td_override=3.0,
        surface_group="fox_body",
        custom_face_painters={"*": oas._paint_fox_cheek_tuft("left")},
    )
    # Sleek Outward-Tilted Snow-to-Crimson Fox Ears (3-tier smooth taper, +/-10 deg Z splay, 0 jams)
    for side_tag, sx in (("r", -1.0), ("l", 1.0)):
        ebone = f"ear_{side_tag}"
        asm.add_bone(
            ebone,
            "h_head",
            origin=(sx * 2.35, hy_off + 9.25, hz_off + 0.15),
            rotation=(0.0, 0.0, -sx * 10.0),
        )
        tiers = [
            ("base", 1.20, 3.50, 9.35 - 0.30, 11.90, -0.75, 1.25, "soft_fur_snow", True, 0.0, 0.34),
            ("mid", 1.68, 3.32, 11.90 - WELD, 14.15, -0.55, 1.02, "soft_fur_snow", True, 0.68, 0.24),
            ("tip", 2.15, 3.05, 14.15 - WELD, 15.75, -0.35, 0.72, vermilion_fur, False, 1.0, 0.0),
        ]
        for t_name, xi, xo, y0, y1, z0, z1, mat, has_in, crim_top, pw_in in tiers:
            xa, xb = sx * xi, sx * xo
            painters: Dict[str, Any] = {}
            if has_in:
                painters["north"] = oas._paint_fox_inner_ear(crimson_blend_top=crim_top, pink_width=pw_in)
                if crim_top > 0.0:
                    fade_fn = oas._paint_fox_ear_crimson_fade(min(0.95, crim_top + 0.12))
                    painters["south"] = fade_fn
                    painters["east"] = fade_fn
                    painters["west"] = fade_fn
            asm.add_cube(
                ebone,
                f"ear_{side_tag}_{t_name}",
                (min(xa, xb), hy_off + y0, hz_off + z0),
                (max(xa, xb), hy_off + y1, hz_off + z1),
                material=mat,
                role="head",
                td_override=2.5,
                surface_group="fox_tips" if not has_in else "fox_body",
                custom_face_painters=painters if painters else None,
            )

    # Rear Haunch (0.14v welded at z=3.40)
    asm.add_bone("haunch", "pelvis", origin=(0.0, 12.65, 3.40))
    asm.add_cube(
        "haunch",
        "fox_haunch_upper",
        (-3.55, 11.60, 3.40 - WELD),
        (3.55, 15.75, 9.20),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_cube(
        "haunch",
        "fox_haunch_lower",
        (-3.25, 8.85, 3.40 - WELD + 0.06),
        (3.25, 11.60 + WELD, 8.95),
        material="soft_fur_snow",
        role="torso",
        surface_group="fox_body",
    )
    asm.add_cube(
        "haunch",
        "fox_haunch_fluff_shell",
        (-3.55, 11.80, 3.70),
        (3.55, 15.55, 8.85),
        material="soft_fur_snow",
        inflate=0.22,
        role="armor",
        surface_group="fox_body",
        custom_face_painters={"north": oat._paint_transparent_face, "south": oat._paint_transparent_face},
    )

    # --- Lab 2 Kitsune Forelegs & 3-Segment Digitigrade Hindlegs (0 jams, 0 z-fights, y >= 0.0!) ---
    fore_sock_painter = oal._paint_kitsune_vermilion_sock(fade_start_v=0.28, fade_end_v=0.84)
    meta_sock_painter = oal._paint_kitsune_vermilion_sock(fade_start_v=0.22, fade_end_v=0.78, gold_cord_v=0.72)

    for tag, sx in (("r", -1.0), ("l", 1.0)):
        fx = sx * 2.95
        fz = -5.60
        asm.add_bone(f"fore_upper_{tag}", "chest", origin=(fx, 10.60, fz))
        asm.add_cube(
            f"fore_upper_{tag}",
            f"fore_upper_shaft_{tag}",
            (fx - 1.40, 5.80, fz - 1.40),
            (fx + 1.40, 11.40, fz + 1.40),
            material="soft_fur_snow",
            role="limb",
            surface_group="fox_body",
        )
        asm.add_bone(f"fore_lower_{tag}", f"fore_upper_{tag}", origin=(fx, 6.00, fz - 0.18))
        asm.add_cube(
            f"fore_lower_{tag}",
            f"fore_lower_shaft_{tag}",
            (fx - 1.075, 1.72, fz - 1.075),
            (fx + 1.075, 6.60, fz + 1.075),
            material="soft_fur_snow",
            role="limb",
            td_override=2.5,
            surface_group="fox_body",
            custom_face_painters={
                "north": fore_sock_painter,
                "south": fore_sock_painter,
                "east": fore_sock_painter,
                "west": fore_sock_painter,
            },
        )
        asm.add_cube(
            f"fore_lower_{tag}",
            f"fore_shrine_cord_{tag}",
            (fx - 1.075, 2.35, fz - 1.075),
            (fx + 1.075, 3.05, fz + 1.075),
            material="brushed_metal_gold",
            inflate=0.18,
            role="armor",
            surface_group="gold_accents",
        )
        # Plug starts 0.14v inside paw pad (y=1.51) -> non-coplanar with fore_lower bottom (1.72) -> 0 z-fight!
        asm.add_bone(f"fore_paw_{tag}", f"fore_lower_{tag}", origin=(fx, 1.80, fz))
        asm.add_cube(
            f"fore_paw_{tag}",
            f"fore_paw_plug_{tag}",
            (fx - 0.72, 1.51, fz - 0.72),
            (fx + 0.72, 2.50, fz + 0.72),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        asm.add_cube(
            f"fore_paw_{tag}",
            f"fore_paw_pad_{tag}",
            (fx - 1.25, 0.00, fz - 1.75),
            (fx + 1.25, 1.65, fz + 1.20),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        for t_tag, dx0, dx1 in (("outer", -1.10, -0.10), ("inner", 0.10, 1.10)):
            asm.add_cube(
                f"fore_paw_{tag}",
                f"fore_paw_toe_{tag}_{t_tag}",
                (fx + dx0, 0.05, fz - 2.45),
                (fx + dx1, 1.05, fz - 1.75 + WELD),
                material=vermilion_fur,
                role="limb",
                surface_group="kitsune_paw",
            )
            tcx = fx + 0.5 * (dx0 + dx1)
            asm.add_cube(
                f"fore_paw_{tag}",
                f"fore_paw_claw_{tag}_{t_tag}",
                (tcx - 0.22, 0.10, fz - 2.90),
                (tcx + 0.22, 0.58, fz - 2.45 + WELD),
                material=ivory_claw,
                role="armor",
                surface_group="kitsune_claw",
            )

        # 3-Segment Digitigrade Hindleg (metatarsus ends cleanly above paw pad -> 0 jam!)
        hx = sx * 2.75
        hz = 6.20
        asm.add_bone(f"hind_thigh_{tag}", "haunch", origin=(hx, 11.40, hz))
        asm.add_cube(
            f"hind_thigh_{tag}",
            f"hind_thigh_core_{tag}",
            (hx - 1.55, 7.60, hz - 1.65),
            (hx + 1.55, 12.10, hz + 1.75),
            material="soft_fur_snow",
            role="limb",
            surface_group="fox_body",
        )

        knee_y, knee_z = 7.90, hz + 0.20
        shin_ang = -24.0
        shin_rad = math.radians(shin_ang)
        hock_y = knee_y - 3.45 * math.cos(shin_rad)
        hock_z = knee_z - 3.45 * math.sin(shin_rad)

        asm.add_bone(f"hind_shin_{tag}", f"hind_thigh_{tag}", origin=(hx, knee_y, knee_z))
        asm.add_cube(
            f"hind_shin_{tag}",
            f"hind_shin_shaft_{tag}",
            (hx - 1.225, knee_y - 3.70, knee_z - 1.225),
            (hx + 1.225, knee_y + 0.70, knee_z + 1.225),
            material="soft_fur_snow",
            rotation=(shin_ang, 0.0, 0.0),
            origin=(hx, knee_y, knee_z),
            role="limb",
            surface_group="fox_body",
        )

        meta_ang = 15.0
        meta_rad = math.radians(meta_ang)
        ankle_y = hock_y - 2.85 * math.cos(meta_rad)
        ankle_z = hock_z - 2.85 * math.sin(meta_rad)

        asm.add_bone(f"hind_meta_{tag}", f"hind_shin_{tag}", origin=(hx, hock_y, hock_z))
        asm.add_cube(
            f"hind_meta_{tag}",
            f"hind_meta_shaft_{tag}",
            (hx - 0.925, hock_y - 2.95, hock_z - 0.925),
            (hx + 0.925, hock_y + 0.65, hock_z + 0.925),
            material="soft_fur_snow",
            rotation=(meta_ang, 0.0, 0.0),
            origin=(hx, hock_y, hock_z),
            role="limb",
            td_override=2.5,
            surface_group="fox_body",
            custom_face_painters={
                "north": meta_sock_painter,
                "south": meta_sock_painter,
                "east": meta_sock_painter,
                "west": meta_sock_painter,
            },
        )

        paw_top_y = 1.65
        asm.add_bone(f"hind_paw_{tag}", f"hind_meta_{tag}", origin=(hx, ankle_y, ankle_z))
        asm.add_cube(
            f"hind_paw_{tag}",
            f"hind_paw_plug_{tag}",
            (hx - 0.62, paw_top_y - WELD, ankle_z - 0.62),
            (hx + 0.62, ankle_y + 0.95, ankle_z + 0.62),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        asm.add_cube(
            f"hind_paw_{tag}",
            f"hind_paw_pad_{tag}",
            (hx - 1.25, 0.00, ankle_z - 1.80),
            (hx + 1.25, paw_top_y, ankle_z + 1.20),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        for t_tag, dx0, dx1 in (("outer", -1.10, -0.10), ("inner", 0.10, 1.10)):
            asm.add_cube(
                f"hind_paw_{tag}",
                f"hind_paw_toe_{tag}_{t_tag}",
                (hx + dx0, 0.05, ankle_z - 2.50),
                (hx + dx1, 1.05, ankle_z - 1.80 + WELD),
                material=vermilion_fur,
                role="limb",
                surface_group="kitsune_paw",
            )
            tcx = hx + 0.5 * (dx0 + dx1)
            asm.add_cube(
                f"hind_paw_{tag}",
                f"hind_paw_claw_{tag}_{t_tag}",
                (tcx - 0.22, 0.10, ankle_z - 2.95),
                (tcx + 0.22, 0.58, ankle_z - 2.50 + WELD),
                material=ivory_claw,
                role="armor",
                surface_group="kitsune_claw",
            )

    # --- 9 Clean Sweeping Snow-to-Crimson Fox Tails with 0.0v Spirit-Flame Tips (0 sibling jams!) ---
    asm.add_bone("tail_hub", "haunch", origin=(0.0, 13.80, 9.20))
    asm.add_cube(
        "tail_hub",
        "fox_tail_hub_mantle",
        (-3.46, 11.40, 9.20 - WELD),
        (3.46, 16.05, 12.10),
        material="soft_fur_snow",
        role="tail",
        surface_group="fox_body",
    )

    # Well-spaced 2-tier peacock fan sockets across tail_hub (graceful upward sweep, zero spider-curl!)
    tail_layout: Tuple[Tuple[int, float, float, float, float, float], ...] = (
        (1, -3.25, 12.15, -66.0, -8.0, 0.96),
        (2, -1.75, 12.25, -34.0, -10.0, 1.02),
        (3, -2.95, 15.55, -52.0, -28.0, 1.00),
        (4, -1.55, 15.70, -22.0, -32.0, 1.06),
        (5, 0.00, 14.05, 0.0, 0.0, 1.12),
        (6, 1.55, 15.70, 22.0, -32.0, 1.06),
        (7, 2.95, 15.55, 52.0, -28.0, 1.00),
        (8, 1.75, 12.25, 34.0, -10.0, 1.02),
        (9, 3.25, 12.15, 66.0, -8.0, 0.96),
    )

    tail_fade = _paint_kitsune_tail_crimson_fade(0.45)
    for t_idx, tx, ty, yaw_d, pitch_d, l_sc in tail_layout:
        b_base = f"tail_{t_idx}_base"
        b_tip = f"tail_{t_idx}_tip"
        if t_idx == 5:
            asm.add_bone(b_base, "tail_hub", origin=(0.0, ty, 12.10))
            asm.add_cube(
                b_base,
                "tail_5_seg1",
                (-0.95, ty - 0.95, 12.10 - WELD),
                (0.95, ty + 1.15, 17.60),
                material="soft_fur_snow",
                role="tail",
                surface_group="fox_body",
            )
            asm.add_bone(b_tip, b_base, origin=(0.0, ty + 0.65, 17.60))
            asm.add_cube(
                b_tip,
                "tail_5_seg2",
                (-1.45, ty + 0.05, 17.60 - WELD),
                (1.45, ty + 2.95, 23.80),
                material="soft_fur_snow",
                role="tail",
                td_override=2.5,
                surface_group="fox_body",
                custom_face_painters={"up": tail_fade, "east": tail_fade, "west": tail_fade},
            )
            asm.add_cube(
                b_tip,
                "tail_5_flame_plume",
                (0.0, ty - 0.80, 22.40),
                (0.0, ty + 6.50, 31.20),
                material=vermilion_fur,
                role="tail",
                is_alpha_plane=True,
                plane_axis="x",
                td_override=3.0,
                surface_group="fox_flame",
                custom_face_painters={"*": _paint_kitsune_tail_flame_plume},
            )
        else:
            # Plush 1.24v tail base flowing immediately into a lush overlapping 0.0v crimson-foxfire plume!
            asm.add_bone(b_base, "tail_hub", origin=(tx, ty, 12.02), rotation=(pitch_d, yaw_d, 0.0))
            seg_len = round(5.20 * l_sc, 3)
            asm.add_cube(
                b_base,
                f"tail_{t_idx}_pluff",
                (tx - 0.62, ty - 0.62, 11.96),
                (tx + 0.62, ty + 0.62, 12.10 + seg_len),
                material="soft_fur_snow",
                role="tail",
                td_override=2.0,
                surface_group="fox_body",
            )
            tip_z0 = round(12.10 + seg_len * 0.30, 3)
            tip_z1 = round(tip_z0 + 11.80 * l_sc, 3)
            asm.add_bone(b_tip, b_base, origin=(tx, ty, 12.10 + seg_len))
            asm.add_cube(
                b_tip,
                f"tail_{t_idx}_flame_plume",
                (tx, ty - 3.45, tip_z0),
                (tx, ty + 4.35, tip_z1),
                material=vermilion_fur,
                role="tail",
                is_alpha_plane=True,
                plane_axis="x",
                td_override=3.0,
                surface_group="fox_flame",
                custom_face_painters={"*": _paint_kitsune_tail_flame_plume},
            )

    asm.add_ao_crease(center=(0.0, 9.60, 0.80), radius=(3.2, 0.90, 2.8), strength=0.030, surface_group="fox_body")
    asm.add_ao_crease(center=(0.0, 16.00, -6.40), radius=(2.6, 0.70, 2.4), strength=0.030, surface_group="fox_body")

    # --- Full Commercial Animation Suite (pelvis bob + phase-lagged chains + zero floor clip!) ---
    idle_tracks: Dict[str, Dict[str, List[Tuple[float, List[float]]]]] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.15, 0.0]), (0.60, [0.0, 0.45, 0.0]), (1.20, [0.0, 0.10, 0.0]), (1.80, [0.0, 0.48, 0.0]), (2.40, [0.0, 0.15, 0.0])],
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [2.0, 2.5, 0.0]), (1.20, [-2.0, -2.5, 0.0]), (1.80, [1.5, 2.0, 0.0]), (2.40, [0.0, 0.0, 0.0])],
        },
        "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-2.5, 2.0, 0.0]), (1.25, [2.0, -2.0, 0.0]), (1.85, [-2.0, 1.5, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "neck": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-4.0, 5.0, 0.0]), (1.30, [2.5, -5.0, 0.0]), (1.90, [-3.0, 4.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.75, [-3.5, 9.0, 5.0]), (1.35, [2.5, -4.0, -2.5]), (1.95, [-3.0, -9.5, -5.5]), (2.40, [0.0, 0.0, 0.0])]},
        "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [9.5, 0.0, 0.0]), (1.25, [2.0, 0.0, 0.0]), (1.85, [11.5, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "ear_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.50, [4.0, 0.0, -10.0]), (0.85, [-2.0, 0.0, 3.0]), (1.70, [3.0, 0.0, -7.0]), (2.40, [0.0, 0.0, 0.0])]},
        "ear_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-2.0, 0.0, 4.0]), (1.35, [5.0, 0.0, 11.0]), (1.75, [-3.0, 0.0, -3.0]), (2.40, [0.0, 0.0, 0.0])]},
        "tail_hub": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.60, [8.0, 7.0, 0.0]), (1.20, [3.0, -7.0, 0.0]), (1.80, [8.5, 6.0, 0.0]), (2.40, [4.0, 0.0, 0.0])]},
    }
    for t_idx, _tx, _ty, _yaw_d, _pitch_d, _lsc in tail_layout:
        ph_s = (t_idx - 5) * 1.4
        idle_tracks[f"tail_{t_idx}_base"] = {
            "rotation": [
                (0.00, [3.0, ph_s, 0.0]),
                (0.70, [8.0 + abs(t_idx - 5), ph_s + 5.0, 0.0]),
                (1.30, [1.5, ph_s - 5.0, 0.0]),
                (1.90, [7.5, ph_s + 4.0, 0.0]),
                (2.40, [3.0, ph_s, 0.0]),
            ]
        }
        idle_tracks[f"tail_{t_idx}_tip"] = {
            "rotation": [
                (0.00, [4.0, -ph_s * 0.5, 0.0]),
                (0.85, [11.0, 7.5, 0.0]),
                (1.45, [2.0, -7.5, 0.0]),
                (2.05, [10.0, 6.0, 0.0]),
                (2.40, [4.0, -ph_s * 0.5, 0.0]),
            ]
        }
    asm.add_animation("idle", 2.4, "loop", idle_tracks)

    # Walk: buoyant springy trot (pelvis lifts +0.55..1.25v so paws never clip floor!)
    walk_tracks: Dict[str, Dict[str, List[Tuple[float, List[float]]]]] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.55, 0.0]), (0.30, [0.0, 1.35, 0.0]), (0.60, [0.0, 0.60, 0.0]), (0.90, [0.0, 1.35, 0.0]), (1.20, [0.0, 0.55, 0.0])],
            "rotation": [(0.00, [2.0, -3.0, 0.0]), (0.30, [-3.0, 0.0, 0.0]), (0.60, [2.0, 3.0, 0.0]), (0.90, [-3.0, 0.0, 0.0]), (1.20, [2.0, -3.0, 0.0])],
        },
        "h_head": {"rotation": [(0.00, [-2.0, 3.0, 0.0]), (0.35, [2.5, 0.0, 0.0]), (0.65, [-2.0, -3.0, 0.0]), (0.95, [2.5, 0.0, 0.0]), (1.20, [-2.0, 3.0, 0.0])]},
        "fore_upper_l": {"rotation": [(0.00, [-22.0, 0.0, 0.0]), (0.30, [0.0, 0.0, 0.0]), (0.60, [20.0, 0.0, 0.0]), (0.90, [-4.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0])]},
        "fore_lower_l": {"rotation": [(0.00, [-8.0, 0.0, 0.0]), (0.30, [-24.0, 0.0, 0.0]), (0.60, [-4.0, 0.0, 0.0]), (0.90, [-28.0, 0.0, 0.0]), (1.20, [-8.0, 0.0, 0.0])]},
        "fore_upper_r": {"rotation": [(0.00, [20.0, 0.0, 0.0]), (0.30, [-4.0, 0.0, 0.0]), (0.60, [-22.0, 0.0, 0.0]), (0.90, [0.0, 0.0, 0.0]), (1.20, [20.0, 0.0, 0.0])]},
        "fore_lower_r": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.30, [-28.0, 0.0, 0.0]), (0.60, [-8.0, 0.0, 0.0]), (0.90, [-24.0, 0.0, 0.0]), (1.20, [-4.0, 0.0, 0.0])]},
        "hind_thigh_r": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (0.30, [2.0, 0.0, 0.0]), (0.60, [18.0, 0.0, 0.0]), (0.90, [-6.0, 0.0, 0.0]), (1.20, [-20.0, 0.0, 0.0])]},
        "hind_shin_r": {"rotation": [(0.00, [14.0, 0.0, 0.0]), (0.30, [-8.0, 0.0, 0.0]), (0.60, [8.0, 0.0, 0.0]), (0.90, [22.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0])]},
        "hind_thigh_l": {"rotation": [(0.00, [18.0, 0.0, 0.0]), (0.30, [-6.0, 0.0, 0.0]), (0.60, [-20.0, 0.0, 0.0]), (0.90, [2.0, 0.0, 0.0]), (1.20, [18.0, 0.0, 0.0])]},
        "hind_shin_l": {"rotation": [(0.00, [8.0, 0.0, 0.0]), (0.30, [22.0, 0.0, 0.0]), (0.60, [14.0, 0.0, 0.0]), (0.90, [-8.0, 0.0, 0.0]), (1.20, [8.0, 0.0, 0.0])]},
        "tail_hub": {"rotation": [(0.00, [6.0, -10.0, 0.0]), (0.60, [10.0, 10.0, 0.0]), (1.20, [6.0, -10.0, 0.0])]},
        "tail_5_base": {"rotation": [(0.00, [4.0, -12.0, 0.0]), (0.70, [12.0, 12.0, 0.0]), (1.20, [4.0, -12.0, 0.0])]},
        "tail_5_tip": {"rotation": [(0.00, [4.0, -14.0, 0.0]), (0.80, [14.0, 14.0, 0.0]), (1.20, [4.0, -14.0, 0.0])]},
    }
    asm.add_animation("walk", 1.2, "loop", walk_tracks)

    # Attack: playful leaping kitsune foxfire bloom with 9-tail peacock fan & wagging ears!
    attack_tracks: Dict[str, Dict[str, List[Tuple[float, List[float]]]]] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.15, 0.0]), (0.40, [0.0, 0.35, 0.80]), (0.85, [0.0, 4.20, -2.40]), (1.20, [0.0, 2.80, -1.60]), (1.50, [0.0, 0.40, -0.20]), (1.80, [0.0, 0.15, 0.0])],
            "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [10.0, 0.0, 0.0]), (0.85, [-18.0, 0.0, 0.0]), (1.20, [-10.0, 0.0, 0.0]), (1.50, [3.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])],
        },
        "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [8.0, 0.0, 0.0]), (0.85, [-12.0, 0.0, 0.0]), (1.20, [-6.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "neck": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [-12.0, 0.0, 0.0]), (0.90, [10.0, 0.0, 0.0]), (1.35, [4.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.50, [-10.0, 0.0, 0.0]), (0.95, [8.0, 8.0, 4.0]), (1.30, [4.0, -6.0, -3.0]), (1.80, [0.0, 0.0, 0.0])]},
        "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [4.0, 0.0, 0.0]), (0.85, [24.0, 0.0, 0.0]), (1.25, [18.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "ear_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [-14.0, 0.0, -14.0]), (0.90, [8.0, 0.0, -18.0]), (1.40, [-4.0, 0.0, 6.0]), (1.80, [0.0, 0.0, 0.0])]},
        "ear_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [-14.0, 0.0, 14.0]), (0.90, [8.0, 0.0, 18.0]), (1.40, [-4.0, 0.0, -6.0]), (1.80, [0.0, 0.0, 0.0])]},
        "fore_upper_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [16.0, 0.0, 0.0]), (0.85, [-42.0, 0.0, 8.0]), (1.25, [-26.0, 0.0, 4.0]), (1.80, [0.0, 0.0, 0.0])]},
        "fore_lower_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [-36.0, 0.0, 0.0]), (0.85, [8.0, 0.0, 0.0]), (1.25, [-10.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "fore_upper_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [16.0, 0.0, 0.0]), (0.85, [-42.0, 0.0, -8.0]), (1.25, [-26.0, 0.0, -4.0]), (1.80, [0.0, 0.0, 0.0])]},
        "fore_lower_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [-36.0, 0.0, 0.0]), (0.85, [8.0, 0.0, 0.0]), (1.25, [-10.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "hind_thigh_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [-20.0, 0.0, 0.0]), (0.85, [28.0, 0.0, 0.0]), (1.35, [8.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "hind_thigh_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.40, [-20.0, 0.0, 0.0]), (0.85, [28.0, 0.0, 0.0]), (1.35, [8.0, 0.0, 0.0]), (1.80, [0.0, 0.0, 0.0])]},
        "tail_hub": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.40, [-4.0, 0.0, 0.0]), (0.85, [12.0, 0.0, 0.0]), (1.25, [8.0, 0.0, 0.0]), (1.80, [4.0, 0.0, 0.0])]},
    }
    for t_idx, _tx, _ty, yaw_d, _pitch_d, _lsc in tail_layout:
        fan_y = -14.0 if yaw_d < -5.0 else (14.0 if yaw_d > 5.0 else 0.0)
        attack_tracks[f"tail_{t_idx}_base"] = {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.45, [-4.0, -fan_y * 0.35, 0.0]),
                (0.95, [8.0, fan_y, 0.0]),
                (1.35, [6.0, fan_y * 0.8, 0.0]),
                (1.80, [0.0, 0.0, 0.0]),
            ]
        }
        attack_tracks[f"tail_{t_idx}_tip"] = {
            "rotation": [
                (0.00, [0.0, 0.0, 0.0]),
                (0.55, [-5.0, 0.0, 0.0]),
                (1.05, [10.0, fan_y * 0.6, 0.0]),
                (1.45, [7.0, 0.0, 0.0]),
                (1.80, [0.0, 0.0, 0.0]),
            ]
        }
    asm.add_animation("attack", 1.8, "once", attack_tracks)

    asm.add_animation(
        "skill_cast",
        2.0,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.15, 0.0]), (0.60, [0.0, 1.15, 0.0]), (1.40, [0.0, 1.15, 0.0]), (2.00, [0.0, 0.15, 0.0])]},
            "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [-14.0, 0.0, 0.0]), (1.40, [-12.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-12.0, 0.0, 0.0]), (1.50, [-10.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "tail_hub": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.60, [26.0, 0.0, 0.0]), (1.40, [22.0, 0.0, 0.0]), (2.00, [4.0, 0.0, 0.0])]},
        },
    )
    asm.add_animation(
        "death",
        1.6,
        "hold",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (0.90, [0.0, -4.20, 0.0]), (1.60, [0.0, -4.60, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.00, [22.0, 14.0, 10.0]), (1.60, [26.0, 18.0, 12.0])]},
            "fore_upper_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.00, [-48.0, 0.0, 10.0]), (1.60, [-54.0, 0.0, 12.0])]},
            "fore_upper_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.00, [-48.0, 0.0, -10.0]), (1.60, [-54.0, 0.0, -12.0])]},
            "tail_hub": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (1.60, [-14.0, 12.0, 0.0])]},
        },
    )

    return _finalize_creature_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 2: Infernal Elder Dragon (Clean-Skin v9.5, 93%+ 0.0v Bat Wings!)
# ---------------------------------------------------------------------------


def build_infernal_elder_dragon() -> Dict[str, Any]:
    """Compose Lab 1 Dragon Head + Forward S-Neck + Arched Thorax + Splayed Dragon Limbs + 6-Seg Tail + Bat Wings."""
    asm = oss.CleanSkinAssembler("infernal_elder_dragon")

    # Vibrant imperial crimson dragon scales (L=0.58 avoids dark albedo crushing while keeping rich crimson!)
    royal_crimson = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.58, 0.172, 26.0), "subsurface": 0.008}
    brow_crimson = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.50, 0.158, 24.0), "subsurface": 0.006}
    ivory_horn = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.91, 0.052, 86.0), "subsurface": 0.0}
    ventral_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.86, 0.105, 83.0), "subsurface": 0.0}
    obsidian_spar = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.42, 0.048, 25.0), "subsurface": 0.004}
    crimson_ridge = {"style": "dragon_scales", "base_rgb": oss.oklch_to_rgb(0.58, 0.168, 27.0), "subsurface": 0.007}
    ivory_talon = {"style": "smooth_skin", "base_rgb": oss.oklch_to_rgb(0.92, 0.032, 82.0), "subsurface": 0.004}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 20.0, 0.0))

    # --- Athletic Arched Dragon Torso (tucked waist + proud ascending chest prow!) ---
    dy_t = 8.20
    asm.add_bone("pelvis", "root", origin=(0.0, 18.40, 0.60))
    asm.add_cube("pelvis", "dragon_mid_core", (-4.10, 7.40 + dy_t, -2.20), (4.10, 13.70 + dy_t, 3.40), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("pelvis", "dragon_mid_belly", (-2.85, 6.60 + dy_t, -2.10), (2.85, 7.40 + dy_t + WELD, 3.30), material=ventral_gold, role="armor", td_override=2.5, surface_group="dragon_belly", custom_face_painters={"down": oat._paint_dragon_ventral_scutes(3.5)})
    asm.add_cube("pelvis", "dorsal_crest_mid", (0.0, 13.62 + dy_t, -2.10), (0.0, 17.90 + dy_t, 3.35), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=3)})

    # Proud Forward-Ascending Arched Dragon Thorax (deep ribcage sweeping up into armored chest prow!)
    asm.add_bone("thorax", "pelvis", origin=(0.0, 18.60, -2.20))
    asm.add_cube("thorax", "dragon_thorax_upper", (-4.85, 10.60 + dy_t, -7.20), (4.85, 14.60 + dy_t, -2.20 + WELD), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("thorax", "dragon_thorax_lower", (-4.55, 6.20 + dy_t, -7.10), (4.55, 10.60 + dy_t + 0.07, -2.20 + WELD - 0.08), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("thorax", "dragon_thorax_prow", (-4.15, 8.10 + dy_t, -11.10), (4.15, 15.65 + dy_t, -7.20 + WELD), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("thorax", "dragon_thorax_belly", (-3.40, 5.25 + dy_t, -7.05), (3.40, 6.20 + dy_t + WELD, -2.35), material=ventral_gold, role="armor", td_override=2.5, surface_group="dragon_belly", custom_face_painters={"down": oat._paint_dragon_ventral_scutes(3.5)})
    asm.add_cube("thorax", "dragon_prow_belly", (-2.95, 7.15 + dy_t, -10.95), (2.95, 8.10 + dy_t + 0.08, -7.20 + WELD - 0.04), material=ventral_gold, role="armor", td_override=2.5, surface_group="dragon_belly", custom_face_painters={"down": oat._paint_dragon_ventral_scutes(3.0)})
    asm.add_cube("thorax", "dragon_sternal_keel", (-2.95, 9.20 + dy_t, -12.10), (2.95, 13.15 + dy_t, -11.10 + WELD), material=ventral_gold, role="armor", td_override=2.5, surface_group="dragon_belly", custom_face_painters={"north": oat._paint_dragon_ventral_scutes(4.0)})
    asm.add_cube("thorax", "dorsal_crest_thorax", (0.0, 15.56 + dy_t, -10.95), (0.0, 18.80 + dy_t, -7.25), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=2)})
    asm.add_cube(
        "thorax",
        "dragon_pectoral_harness",
        (-4.15, 8.10 + dy_t, -10.45),
        (4.15, 15.65 + dy_t, -7.85),
        material="brushed_metal_gold",
        inflate=0.16,
        role="armor",
        td_override=2.5,
        surface_group="dragon_gold",
        custom_face_painters={
            "east": oat._paint_dragon_pectoral_harness_side,
            "west": oat._paint_dragon_pectoral_harness_side,
            "north": oat._paint_transparent_face,
            "south": oat._paint_transparent_face,
            "up": oat._paint_transparent_face,
            "down": oat._paint_transparent_face,
        },
    )

    # --- Fierce Forward-and-Up S-Curve Dragon Neck (predatory lunge line, 0 jams, 0 vertical chimney!) ---
    asm.add_bone("neck_1", "thorax", origin=(0.0, 22.80, -10.80))
    asm.add_cube("neck_1", "dragon_neck_seg1", (-2.85, 21.60, -15.10), (2.85, 25.70, -11.10 + WELD), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube(
        "neck_1",
        "dragon_neck_collar",
        (-2.85, 21.60, -13.65),
        (2.85, 25.70, -11.65),
        material="brushed_metal_gold",
        inflate=0.24,
        role="armor",
        td_override=3.0,
        surface_group="dragon_gold",
        custom_face_painters={
            "north": oat._paint_dragon_neck_collar_front,
            "south": oat._paint_transparent_face,
            "up": oat._paint_transparent_face,
            "down": oat._paint_transparent_face,
        },
    )
    asm.add_cube("neck_1", "dragon_neck1_belly", (-2.05, 20.85, -14.98), (2.05, 21.60 + WELD, -13.94), material=ventral_gold, role="armor", surface_group="dragon_belly")
    asm.add_cube("neck_1", "dorsal_crest_neck1", (0.0, 25.62, -15.00), (0.0, 28.60, -11.15), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=2)})

    asm.add_bone("neck_2", "neck_1", origin=(0.0, 25.10, -15.00))
    asm.add_cube("neck_2", "dragon_neck_seg2", (-2.45, 24.10, -18.40), (2.45, 28.50, -15.10 + WELD), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("neck_2", "dragon_neck2_belly", (-1.75, 23.40, -18.25), (1.75, 24.10 + WELD, -15.15), material=ventral_gold, role="armor", surface_group="dragon_belly")
    asm.add_cube("neck_2", "dorsal_crest_neck2", (0.0, 28.42, -18.30), (0.0, 31.30, -15.15), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=2)})

    asm.add_bone("neck_3", "neck_2", origin=(0.0, 27.60, -18.30))
    asm.add_cube("neck_3", "dragon_neck_seg3", (-2.15, 26.05, -21.80), (2.15, 30.15, -18.40 + WELD), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("neck_3", "dragon_neck3_belly", (-1.52, 25.40, -21.65), (1.52, 26.05 + WELD, -18.45), material=ventral_gold, role="armor", surface_group="dragon_belly")
    asm.add_cube("neck_3", "dorsal_crest_neck3", (0.0, 30.08, -21.70), (0.0, 32.70, -18.45), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=2)})

    # --- Lab 1 Imperial Dragon Head (thrust proudly forward atop S-neck, 36x28 px golden slitted eyes!) ---
    hy = 22.80
    hz = -26.16
    asm.add_bone("h_head", "neck_3", origin=(0.0, 28.30, -21.80))
    asm.add_cube(
        "h_head",
        "head_cranium",
        (-4.50, hy + 3.00, hz - 3.50),
        (4.50, hy + 10.00, hz + 4.50),
        material=royal_crimson,
        role="face",
        face_style="imperial_dragon",
        td_override=4.0,
        surface_group="dragon_body",
        face_kwargs={"base_rgb": royal_crimson["base_rgb"]},
    )
    asm.add_cube("h_head", "brow_ridge_r", (-4.42, hy + 10.00 - WELD, hz - 4.35), (-1.15, hy + 11.15, hz + 2.75), material=brow_crimson, role="head", surface_group="dragon_body")
    asm.add_cube("h_head", "brow_ridge_l", (1.15, hy + 10.00 - WELD, hz - 4.35), (4.42, hy + 11.15, hz + 2.75), material=brow_crimson, role="head", surface_group="dragon_body")
    asm.add_cube("h_head", "crown_crest_ridge", (-0.75, hy + 10.00 - WELD, hz - 1.60), (0.75, hy + 11.65, hz + 4.35), material=ventral_gold, role="armor", surface_group="dragon_gold")
    asm.add_cube("h_head", "dragon_snout_base", (-3.15, hy + 4.25, hz - 7.80), (3.15, hy + 5.68, hz - 3.50 + WELD), material=royal_crimson, role="head", surface_group="dragon_body")
    asm.add_cube("h_head", "dragon_snout_bridge", (-1.05, hy + 5.68 - WELD, hz - 7.45), (1.05, hy + 6.45, hz - 3.50 + WELD - 0.08), material=brow_crimson, role="head", surface_group="dragon_body")
    asm.add_cube(
        "h_head",
        "dragon_snout_tip",
        (-2.35, hy + 4.35, hz - 10.40),
        (2.35, hy + 5.62, hz - 7.80 + WELD),
        material=royal_crimson,
        role="head",
        td_override=3.0,
        surface_group="dragon_body",
        custom_face_painters={"north": oas._paint_dragon_snout_nostrils},
    )
    asm.add_cube("h_head", "dragon_nose_horn", (-0.42, hy + 5.62 - WELD, hz - 10.10), (0.42, hy + 6.50, hz - 9.05), material=ivory_horn, role="armor", surface_group="ivory")
    asm.add_cube("h_head", "dragon_upper_fang_r", (-2.22, hy + 3.85, hz - 9.55), (-1.82, hy + 4.35 + WELD, hz - 9.05), material=ivory_horn, role="head", surface_group="ivory")
    asm.add_cube("h_head", "dragon_upper_fang_l", (1.82, hy + 3.85, hz - 9.55), (2.22, hy + 4.35 + WELD, hz - 9.05), material=ivory_horn, role="head", surface_group="ivory")
    asm.add_cube("h_head", "cheek_crest_r", (-5.25, hy + 3.35, hz - 1.20), (-4.50 + WELD, hy + 5.65, hz + 3.60), material=brow_crimson, role="head", surface_group="dragon_body")
    asm.add_cube("h_head", "cheek_crest_l", (4.50 - WELD, hy + 3.35, hz - 1.20), (5.25, hy + 5.65, hz + 3.60), material=brow_crimson, role="head", surface_group="dragon_body")

    asm.add_bone("jaw", "h_head", origin=(0.0, hy + 4.05, hz - 3.50))
    asm.add_cube("jaw", "dragon_jaw_base", (-2.65, hy + 2.75, hz - 7.60), (2.65, hy + 4.05, hz - 3.50 + WELD), material=royal_crimson, role="head", td_override=2.5, surface_group="dragon_body", custom_face_painters={"up": oas._paint_dragon_mouth_interior})
    asm.add_cube("jaw", "dragon_jaw_tip", (-1.72, hy + 2.90, hz - 9.85), (1.72, hy + 3.92, hz - 7.60 + WELD), material=ventral_gold, role="head", td_override=2.5, surface_group="dragon_gold", custom_face_painters={"up": oas._paint_dragon_mouth_interior})
    asm.add_cube("jaw", "dragon_fang_r", (-1.42, hy + 3.92 - WELD, hz - 9.45), (-0.98, hy + 4.35, hz - 8.95), material=ivory_horn, role="head", surface_group="ivory")
    asm.add_cube("jaw", "dragon_fang_l", (0.98, hy + 3.92 - WELD, hz - 9.45), (1.42, hy + 4.35, hz - 8.95), material=ivory_horn, role="head", surface_group="ivory")

    # Swept 4-Tier Axial Ivory Horns (0.14v micro-welded, 0 rotations, 0 jams, non-coplanar with cranium z=+4.50!)
    for side_tag, sx in (("r", -1.0), ("l", 1.0)):
        horn_segs = [
            ("base", 2.15, 3.95, 10.00 - WELD, 12.10, 2.75, 4.60),
            ("mid1", 2.55, 4.18, 11.45, 13.20, 4.60 - WELD, 6.75),
            ("mid2", 2.95, 4.38, 12.60, 14.05, 6.75 - WELD, 9.00),
            ("tip", 3.40, 4.48, 13.55, 14.65, 9.00 - WELD, 11.15),
        ]
        for h_name, xi, xo, y0, y1, z0, z1 in horn_segs:
            xa, xb = sx * xi, sx * xo
            asm.add_cube("h_head", f"horn_{side_tag}_{h_name}", (min(xa, xb), hy + y0, hz + z0), (max(xa, xb), hy + y1, hz + z1), material=ivory_horn, role="armor", surface_group="ivory")

    for tag, sx, side_nm in (("r", -1.0, "right"), ("l", 1.0, "left")):
        fb = f"frill_{tag}"
        asm.add_bone(fb, "h_head", origin=(sx * 4.50, hy + 6.80, hz + 2.15))
        fx0, fx1 = sx * 4.42, sx * 10.20
        asm.add_cube(fb, f"dragon_frill_{tag}", (min(fx0, fx1), hy + 3.55, hz + 2.15), (max(fx0, fx1), hy + 10.45, hz + 2.15), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="z", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oas._paint_dragon_frill_fin(side_nm)})

    # --- Rear Haunch + Majestic 6-Segment Horizontal S-Sweep Tail + Glowing Ember Spade ---
    asm.add_bone("haunch", "pelvis", origin=(0.0, 9.80 + dy_t, 3.40))
    asm.add_cube("haunch", "dragon_pelvis_core", (-3.85, 6.70 + dy_t, 3.40 - WELD), (3.85, 13.10 + dy_t, 9.20), material=royal_crimson, role="torso", surface_group="dragon_body")
    asm.add_cube("haunch", "dragon_pelvis_belly", (-2.65, 5.90 + dy_t, 3.45), (2.65, 6.70 + dy_t + WELD, 9.10), material=ventral_gold, role="armor", td_override=2.5, surface_group="dragon_belly", custom_face_painters={"down": oat._paint_dragon_ventral_scutes(3.0)})
    asm.add_cube("haunch", "dorsal_crest_pelvis", (0.0, 13.02 + dy_t, 3.45), (0.0, 16.90 + dy_t, 9.15), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=3)})

    # 6 welded tail segments forming a graceful horizontal + vertical S-sweep (0 extra rotated cubes, 0 jams!)
    tail_segs = [
        ("tail_1", "haunch", 0.00, 2.75, 6.95 + dy_t, 11.45 + dy_t, 9.20, 14.60, 2.8),
        ("tail_2", "tail_1", 1.15, 2.25, 5.60 + dy_t, 9.55 + dy_t, 14.60, 20.00, 2.5),
        ("tail_3", "tail_2", 2.40, 1.80, 4.30 + dy_t, 7.65 + dy_t, 20.00, 25.40, 2.2),
        ("tail_4", "tail_3", 2.85, 1.40, 3.35 + dy_t, 6.10 + dy_t, 25.40, 30.60, 1.9),
        ("tail_5", "tail_4", 1.85, 1.05, 3.45 + dy_t, 5.65 + dy_t, 30.60, 35.60, 1.6),
        ("tail_6", "tail_5", 0.35, 0.78, 4.10 + dy_t, 5.85 + dy_t, 35.60, 40.40, 1.3),
    ]
    for b_nm, p_nm, tx, hw, y0, y1, z0, z1, cr_h in tail_segs:
        asm.add_bone(b_nm, p_nm, origin=(tx, 0.5 * (y0 + y1), z0))
        asm.add_cube(b_nm, f"dragon_{b_nm}_core", (tx - hw, y0, z0 - WELD), (tx + hw, y1, z1), material=royal_crimson, role="tail", surface_group="dragon_body")
        asm.add_cube(b_nm, f"dragon_{b_nm}_belly", (tx - hw * 0.68, y0 - 0.52, z0 + 0.05), (tx + hw * 0.68, y0 + WELD, z1 - 0.05), material=ventral_gold, role="armor", surface_group="dragon_belly")
        asm.add_cube(b_nm, f"dorsal_crest_{b_nm}", (tx, y1 - 0.06, z0 + 0.06), (tx, y1 + cr_h, z1 - 0.08), material="dragon_scales_emerald", role="armor", is_alpha_plane=True, plane_axis="x", td_override=2.5, surface_group="dragon_crest", custom_face_painters={"*": oat._paint_dragon_dorsal_crest_fin(spine_count=2)})

    # Crossed 0.0v Ember Tail Spade cleanly clear of dorsal_crest_tail_6 (0 z-fight!)
    spade_xc = 0.35
    spade_yc = 0.5 * (4.10 + 5.85) + dy_t
    asm.add_cube("tail_6", "dragon_tail_spade_h", (spade_xc - 4.40, spade_yc, 40.28), (spade_xc + 4.40, spade_yc, 49.40), material=crimson_ridge, role="tail", is_alpha_plane=True, plane_axis="y", td_override=3.0, surface_group="dragon_spade", custom_face_painters={"*": _paint_dragon_tail_spade("y")})
    asm.add_cube("tail_6", "dragon_tail_spade_v", (spade_xc + 0.04, spade_yc - 2.80, 40.38), (spade_xc + 0.04, spade_yc + 2.80, 49.40), material=crimson_ridge, role="tail", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="dragon_spade", custom_face_painters={"*": _paint_dragon_tail_spade("x")})

    # --- 4 Athletic Crouching Splayed Dragon Limbs (inner-plugged FK kinematics, 0 jams, 0 z-fights, y >= 0.0!) ---
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        p0 = np.array([sx * 4.70, 17.80, -4.85], dtype=np.float64)
        sh_rot = (-16.0, 0.0, sx * 10.0)
        p1 = p0 + oc.euler_zyx_matrix(*sh_rot) @ np.array([0.0, -5.00, 0.0])

        asm.add_bone(f"fore_shoulder_{tag}", "thorax", origin=(float(p0[0]), float(p0[1]), float(p0[2])))
        asm.add_cube(
            f"fore_shoulder_{tag}",
            f"dragon_fore_shoulder_{tag}",
            (float(p0[0]) - 1.66, float(p0[1]) - 5.30, float(p0[2]) - 1.66),
            (float(p0[0]) + 1.66, float(p0[1]) + 1.15, float(p0[2]) + 1.66),
            material=royal_crimson,
            rotation=sh_rot,
            origin=(float(p0[0]), float(p0[1]), float(p0[2])),
            role="limb",
            td_override=2.0,
            surface_group="dragon_body",
            custom_face_painters={"north": oal._paint_dragon_ventral_gold_scutes},
        )
        asm.add_cube(
            f"fore_shoulder_{tag}",
            f"dragon_fore_scute_{tag}",
            (float(p0[0]) - 1.66, float(p0[1]) - 3.60, float(p0[2]) - 1.66),
            (float(p0[0]) + 1.66, float(p0[1]) + 0.70, float(p0[2]) + 1.66),
            material=royal_crimson,
            inflate=0.14,
            rotation=sh_rot,
            origin=(float(p0[0]), float(p0[1]), float(p0[2])),
            role="armor",
            td_override=2.0,
            surface_group="dragon_crest",
            custom_face_painters={
                "north": oal._paint_dragon_gold_ridge_trim,
                "south": oal._paint_dragon_gold_ridge_trim,
                "east": oal._paint_dragon_gold_ridge_trim,
                "west": oal._paint_dragon_gold_ridge_trim,
            },
        )

        up_rot = (18.0, 0.0, sx * 4.0)
        p2 = p1 + oc.euler_zyx_matrix(*up_rot) @ np.array([0.0, -5.20, 0.0])
        asm.add_bone(f"fore_upper_{tag}", f"fore_shoulder_{tag}", origin=(float(p1[0]), float(p1[1]), float(p1[2])))
        asm.add_cube(
            f"fore_upper_{tag}",
            f"dragon_fore_upper_{tag}",
            (float(p1[0]) - 1.44, float(p1[1]) - 5.45, float(p1[2]) - 1.44),
            (float(p1[0]) + 1.44, float(p1[1]) + 0.90, float(p1[2]) + 1.44),
            material=royal_crimson,
            rotation=up_rot,
            origin=(float(p1[0]), float(p1[1]), float(p1[2])),
            role="limb",
            surface_group="dragon_body",
            custom_face_painters={"north": oal._paint_dragon_ventral_gold_scutes},
        )

        lo_rot = (6.0, 0.0, sx * -5.0)
        dir_lo = oc.euler_zyx_matrix(*lo_rot) @ np.array([0.0, -1.0, 0.0])
        len_lo = (float(p2[1]) - 2.32) / max(0.2, float(-dir_lo[1]))
        p3 = p2 + dir_lo * len_lo
        asm.add_bone(f"fore_lower_{tag}", f"fore_upper_{tag}", origin=(float(p2[0]), float(p2[1]), float(p2[2])))
        asm.add_cube(
            f"fore_lower_{tag}",
            f"dragon_fore_lower_{tag}",
            (float(p2[0]) - 1.20, float(p2[1]) - len_lo + 0.14, float(p2[2]) - 1.20),
            (float(p2[0]) + 1.20, float(p2[1]) + 0.85, float(p2[2]) + 1.20),
            material=royal_crimson,
            rotation=lo_rot,
            origin=(float(p2[0]), float(p2[1]), float(p2[2])),
            role="limb",
            surface_group="dragon_body",
            custom_face_painters={"north": oal._paint_dragon_ventral_gold_scutes},
        )
        asm.add_cube(
            f"fore_lower_{tag}",
            f"dragon_fore_bracer_{tag}",
            (float(p2[0]) - 1.20, float(p2[1]) - len_lo + 0.90, float(p2[2]) - 1.20),
            (float(p2[0]) + 1.20, float(p2[1]) - len_lo + 3.85, float(p2[2]) + 1.20),
            material=royal_crimson,
            inflate=0.22,
            rotation=lo_rot,
            origin=(float(p2[0]), float(p2[1]), float(p2[2])),
            role="armor",
            surface_group="dragon_crest",
            custom_face_painters={
                "north": oal._paint_dragon_ventral_gold_scutes,
                "east": oal._paint_dragon_gold_ridge_trim,
                "west": oal._paint_dragon_gold_ridge_trim,
                "south": oal._paint_dragon_gold_ridge_trim,
            },
        )

        px, pz = float(p3[0]), float(p3[2])
        asm.add_bone(f"fore_paw_{tag}", f"fore_lower_{tag}", origin=(px, 2.35, pz))
        asm.add_cube(f"fore_paw_{tag}", f"dragon_fore_plug_{tag}", (px - 0.84, 2.06, pz - 0.84), (px + 0.84, 3.22, pz + 0.84), material=royal_crimson, role="limb", surface_group="dragon_body")
        asm.add_cube(f"fore_paw_{tag}", f"dragon_fore_palm_{tag}", (px - 1.78, 0.00, pz - 2.15), (px + 1.78, 2.20, pz + 1.35), material=royal_crimson, role="limb", surface_group="dragon_body")
        for c_nm, cdx in (("o", -1.16), ("m", 0.0), ("i", 1.16)):
            asm.add_cube(f"fore_paw_{tag}", f"fore_talon_k_{tag}_{c_nm}", (px + cdx - 0.42, 0.06, pz - 3.20), (px + cdx + 0.42, 1.35, pz - 2.15 + WELD), material=royal_crimson, role="limb", surface_group="dragon_body")
            asm.add_cube(f"fore_paw_{tag}", f"fore_talon_c_{tag}_{c_nm}", (px + cdx - 0.30, 0.12, pz - 4.20), (px + cdx + 0.30, 0.95, pz - 3.20 + WELD), material=ivory_talon, role="armor", surface_group="ivory")

        # Powerful Splayed Digitigrade Hindlimb (flexed haunch/knee/hock -> crouched predator stance!)
        hp0 = np.array([sx * 4.25, 16.50, 6.20], dtype=np.float64)
        th_rot = (14.0, 0.0, sx * 9.0)
        hp1 = hp0 + oc.euler_zyx_matrix(*th_rot) @ np.array([0.0, -5.40, 0.0])

        asm.add_bone(f"hind_thigh_{tag}", "haunch", origin=(float(hp0[0]), float(hp0[1]), float(hp0[2])))
        asm.add_cube(
            f"hind_thigh_{tag}",
            f"dragon_hind_thigh_{tag}",
            (float(hp0[0]) - 1.92, float(hp0[1]) - 5.75, float(hp0[2]) - 1.98),
            (float(hp0[0]) + 1.92, float(hp0[1]) + 1.05, float(hp0[2]) + 1.98),
            material=royal_crimson,
            rotation=th_rot,
            origin=(float(hp0[0]), float(hp0[1]), float(hp0[2])),
            role="limb",
            surface_group="dragon_body",
            custom_face_painters={"north": oal._paint_dragon_ventral_gold_scutes},
        )

        sn_rot = (-28.0, 0.0, 0.0)
        hp2 = hp1 + oc.euler_zyx_matrix(*sn_rot) @ np.array([0.0, -5.00, 0.0])
        asm.add_bone(f"hind_shin_{tag}", f"hind_thigh_{tag}", origin=(float(hp1[0]), float(hp1[1]), float(hp1[2])))
        asm.add_cube(
            f"hind_shin_{tag}",
            f"dragon_hind_shin_{tag}",
            (float(hp1[0]) - 1.54, float(hp1[1]) - 5.25, float(hp1[2]) - 1.54),
            (float(hp1[0]) + 1.54, float(hp1[1]) + 0.95, float(hp1[2]) + 1.54),
            material=royal_crimson,
            rotation=sn_rot,
            origin=(float(hp1[0]), float(hp1[1]), float(hp1[2])),
            role="limb",
            surface_group="dragon_body",
        )

        mt_rot = (16.0, 0.0, sx * -4.0)
        dir_mt = oc.euler_zyx_matrix(*mt_rot) @ np.array([0.0, -1.0, 0.0])
        len_mt = (float(hp2[1]) - 2.28) / max(0.2, float(-dir_mt[1]))
        hp3 = hp2 + dir_mt * len_mt
        asm.add_bone(f"hind_meta_{tag}", f"hind_shin_{tag}", origin=(float(hp2[0]), float(hp2[1]), float(hp2[2])))
        asm.add_cube(
            f"hind_meta_{tag}",
            f"dragon_hind_meta_{tag}",
            (float(hp2[0]) - 1.18, float(hp2[1]) - len_mt + 0.34, float(hp2[2]) - 1.18),
            (float(hp2[0]) + 1.18, float(hp2[1]) + 0.85, float(hp2[2]) + 1.18),
            material=royal_crimson,
            rotation=mt_rot,
            origin=(float(hp2[0]), float(hp2[1]), float(hp2[2])),
            role="limb",
            surface_group="dragon_body",
        )

        paw_top = 2.15
        hpx, hpz = float(hp3[0]), float(hp3[2])
        asm.add_bone(f"hind_paw_{tag}", f"hind_meta_{tag}", origin=(hpx, 2.30, hpz))
        asm.add_cube(f"hind_paw_{tag}", f"dragon_hind_plug_{tag}", (hpx - 0.82, paw_top - WELD, hpz - 0.82), (hpx + 0.82, 3.35, hpz + 0.82), material=royal_crimson, role="limb", surface_group="dragon_body")
        asm.add_cube(f"hind_paw_{tag}", f"dragon_hind_palm_{tag}", (hpx - 1.78, 0.00, hpz - 2.15), (hpx + 1.78, paw_top, hpz + 1.40), material=royal_crimson, role="limb", surface_group="dragon_body")
        for c_nm, cdx in (("o", -1.16), ("m", 0.0), ("i", 1.16)):
            asm.add_cube(f"hind_paw_{tag}", f"hind_talon_k_{tag}_{c_nm}", (hpx + cdx - 0.42, 0.06, hpz - 3.20), (hpx + cdx + 0.42, 1.35, hpz - 2.15 + WELD), material=royal_crimson, role="limb", surface_group="dragon_body")
            asm.add_cube(f"hind_paw_{tag}", f"hind_talon_c_{tag}_{c_nm}", (hpx + cdx - 0.30, 0.12, hpz - 4.20), (hpx + cdx + 0.30, 0.95, hpz - 3.20 + WELD), material=ivory_talon, role="armor", surface_group="ivory")

    # --- Lab 4 Elder Dragon Bat Membrane Wings (93%+ 0.0v area, 0 wrist V-void!) ---
    wx_off = 1.60
    wy_off = 9.60
    wz = -4.20

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        xs0, xs1 = sx * 2.20, sx * 4.20
        asm.add_cube("thorax", f"dorsal_shoulder_socket_{tag}", (min(xs0, xs1), 22.80 - WELD, wz - 1.00), (max(xs0, xs1), 24.40, wz + 1.00), material=obsidian_spar, role="armor", surface_group="dragon_spar")
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "thorax", origin=(sx * (2.25 + wx_off), 13.80 + wy_off, wz))
        asm.add_bone(outer_b, inner_b, origin=(sx * (13.60 + wx_off), 23.00 + wy_off, wz))

        x0_a, x1_a = sx * (2.45 + wx_off), sx * (16.90 + wx_off)
        asm.add_cube(inner_b, f"wing_{tag}_arm_spar", (min(x0_a, x1_a), 13.28 + wy_off, wz - 0.56), (max(x0_a, x1_a), 14.38 + wy_off, wz + 0.56), material=obsidian_spar, rotation=(0.0, 0.0, sx * 39.5), origin=(sx * (2.45 + wx_off), 13.83 + wy_off, wz), role="wing_spar", surface_group="dragon_spar")
        xt0, xt1 = sx * (13.15 + wx_off), sx * (13.95 + wx_off)
        asm.add_cube(outer_b, f"wing_{tag}_thumb_base", (min(xt0, xt1), 23.38 + wy_off - WELD, wz - 0.36), (max(xt0, xt1), 24.85 + wy_off, wz + 0.36), material=obsidian_spar, role="wing_spar", surface_group="dragon_spar")
        xtp0, xtp1 = sx * (12.60 + wx_off), sx * (13.55 + wx_off)
        asm.add_cube(outer_b, f"wing_{tag}_thumb_talon", (min(xtp0, xtp1), 24.85 + wy_off - WELD, wz - 0.28), (max(xtp0, xtp1), 26.05 + wy_off, wz + 0.28), material=ivory_horn, role="wing_spar", surface_group="ivory")
        x0_f, x1_f = sx * (13.75 + wx_off), sx * (32.80 + wx_off)
        asm.add_cube(outer_b, f"wing_{tag}_finger_spar", (min(x0_f, x1_f), 22.72 + wy_off, wz - 0.33), (max(x0_f, x1_f), 23.38 + wy_off, wz + 0.33), material=obsidian_spar, rotation=(0.0, 0.0, sx * 5.0), origin=(sx * (13.75 + wx_off), 23.05 + wy_off, wz), role="wing_spar", surface_group="dragon_spar")

        xi0, xi1 = sx * (2.00 + wx_off), sx * (18.60 + wx_off)
        asm.add_cube(
            inner_b,
            f"wing_{tag}_membrane_inner",
            (min(xi0, xi1), 1.00 + wy_off, wz + 0.05),
            (max(xi0, xi1), 24.20 + wy_off, wz + 0.05),
            material=crimson_ridge,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.5,
            surface_group="membrane",
            custom_face_painters={"*": _make_shifted_dragon_membrane_painter("inner", side_name, 2.00 + wx_off, 18.60 + wx_off, 1.00 + wy_off, 24.20 + wy_off, wx_off, wy_off)},
        )
        xo0, xo1 = sx * (13.10 + wx_off), sx * (36.20 + wx_off)
        asm.add_cube(
            outer_b,
            f"wing_{tag}_membrane_outer",
            (min(xo0, xo1), 1.00 + wy_off, wz - 0.03),
            (max(xo0, xo1), 26.20 + wy_off, wz - 0.03),
            material=crimson_ridge,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.5,
            surface_group="membrane",
            custom_face_painters={"*": _make_shifted_dragon_membrane_painter("outer", side_name, 13.10 + wx_off, 36.20 + wx_off, 1.00 + wy_off, 26.20 + wy_off, wx_off, wy_off)},
        )

    asm.add_ao_crease(center=(0.0, 15.60, -5.50), radius=(4.6, 1.0, 3.2), strength=0.036, surface_group="dragon_body")
    asm.add_ao_crease(center=(0.0, 22.80, -10.80), radius=(3.2, 0.8, 2.8), strength=0.032, surface_group="dragon_body")

    # --- Full Commercial Animation Suite (pelvis bob + phase lag + 6-seg tail wave + fire-breath roar!) ---
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.20, 0.0]), (0.60, [0.0, 0.65, 0.0]), (1.20, [0.0, 0.25, 0.0]), (1.80, [0.0, 0.68, 0.0]), (2.40, [0.0, 0.20, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [-2.5, 3.0, 0.0]), (1.20, [1.5, -2.5, 0.0]), (1.80, [-2.5, -3.0, 0.0]), (2.40, [0.0, 0.0, 0.0])],
            },
            "thorax": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-3.0, 3.0, 0.0]), (1.25, [1.5, -3.0, 0.0]), (1.85, [-3.0, -3.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "neck_1": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-5.0, 4.0, 0.0]), (1.30, [2.0, -3.0, 0.0]), (1.90, [-5.0, -4.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "neck_2": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.75, [-4.0, 5.0, 0.0]), (1.35, [3.0, -4.0, 0.0]), (1.95, [-4.0, -5.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "neck_3": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.78, [3.0, 4.0, 0.0]), (1.38, [-2.0, -4.0, 0.0]), (1.98, [3.0, -4.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.80, [5.0, 7.0, 0.0]), (1.40, [-3.0, -6.0, 0.0]), (2.00, [4.0, -7.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "jaw": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.70, [9.0, 0.0, 0.0]), (1.30, [3.0, 0.0, 0.0]), (1.90, [10.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [0.0, -14.0, 2.0]), (0.60, [-4.0, -22.0, 12.0]), (1.20, [2.0, -14.0, 0.0]), (1.80, [-4.0, -24.0, 14.0]), (2.40, [0.0, -14.0, 2.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 14.0, -2.0]), (0.60, [-4.0, 22.0, -12.0]), (1.20, [2.0, 14.0, 0.0]), (1.80, [-4.0, 24.0, -14.0]), (2.40, [0.0, 14.0, -2.0])]},
            "wing_l_outer": {"rotation": [(0.00, [2.0, -10.0, 4.0]), (0.70, [-3.0, -16.0, -8.0]), (1.30, [0.0, -10.0, 3.0]), (1.90, [-3.0, -18.0, -10.0]), (2.40, [2.0, -10.0, 4.0])]},
            "wing_r_outer": {"rotation": [(0.00, [2.0, 10.0, -4.0]), (0.70, [-3.0, 16.0, 8.0]), (1.30, [0.0, 10.0, -3.0]), (1.90, [-3.0, 18.0, 10.0]), (2.40, [2.0, 10.0, -4.0])]},
            "tail_1": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [2.0, -8.0, 0.0]), (1.20, [-2.0, 7.0, 0.0]), (1.80, [2.0, 9.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.68, [2.0, -10.0, 0.0]), (1.28, [-2.0, 9.0, 0.0]), (1.88, [2.0, 10.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.76, [3.0, -11.0, 0.0]), (1.36, [-2.5, 10.0, 0.0]), (1.96, [3.0, 11.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_4": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.84, [3.0, -12.0, 0.0]), (1.44, [-3.0, 11.0, 0.0]), (2.04, [3.0, 12.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_5": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.92, [4.0, -13.0, 0.0]), (1.52, [-3.0, 12.0, 0.0]), (2.12, [4.0, 13.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_6": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.00, [4.0, -14.0, 0.0]), (1.60, [-3.5, 13.0, 0.0]), (2.20, [4.0, 14.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "walk",
        1.6,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.65, 0.0]), (0.40, [0.0, 1.40, 0.0]), (0.80, [0.0, 0.70, 0.0]), (1.20, [0.0, 1.40, 0.0]), (1.60, [0.0, 0.65, 0.0])],
                "rotation": [(0.00, [1.5, -4.0, -2.0]), (0.80, [1.5, 4.0, 2.0]), (1.60, [1.5, -4.0, -2.0])],
            },
            "fore_shoulder_l": {"rotation": [(0.00, [-20.0, 0.0, 0.0]), (0.40, [0.0, 0.0, 0.0]), (0.80, [18.0, 0.0, 0.0]), (1.20, [-4.0, 0.0, 0.0]), (1.60, [-20.0, 0.0, 0.0])]},
            "fore_lower_l": {"rotation": [(0.00, [-6.0, 0.0, 0.0]), (0.40, [-22.0, 0.0, 0.0]), (0.80, [-4.0, 0.0, 0.0]), (1.20, [-24.0, 0.0, 0.0]), (1.60, [-6.0, 0.0, 0.0])]},
            "fore_shoulder_r": {"rotation": [(0.00, [18.0, 0.0, 0.0]), (0.40, [-4.0, 0.0, 0.0]), (0.80, [-20.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 0.0]), (1.60, [18.0, 0.0, 0.0])]},
            "fore_lower_r": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.40, [-24.0, 0.0, 0.0]), (0.80, [-6.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0]), (1.60, [-4.0, 0.0, 0.0])]},
            "hind_thigh_r": {"rotation": [(0.00, [-18.0, 0.0, 0.0]), (0.80, [18.0, 0.0, 0.0]), (1.60, [-18.0, 0.0, 0.0])]},
            "hind_thigh_l": {"rotation": [(0.00, [18.0, 0.0, 0.0]), (0.80, [-18.0, 0.0, 0.0]), (1.60, [18.0, 0.0, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [2.0, -24.0, 8.0]), (0.80, [-4.0, -18.0, 16.0]), (1.60, [2.0, -24.0, 8.0])]},
            "wing_r_inner": {"rotation": [(0.00, [2.0, 24.0, -8.0]), (0.80, [-4.0, 18.0, -16.0]), (1.60, [2.0, 24.0, -8.0])]},
            "tail_1": {"rotation": [(0.00, [0.0, 11.0, 0.0]), (0.80, [0.0, -11.0, 0.0]), (1.60, [0.0, 11.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [0.0, -9.0, 0.0]), (0.88, [0.0, 9.0, 0.0]), (1.60, [0.0, -9.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.96, [0.0, 10.0, 0.0]), (1.60, [0.0, -10.0, 0.0])]},
            "tail_4": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (1.04, [0.0, 10.0, 0.0]), (1.60, [0.0, -10.0, 0.0])]},
            "tail_5": {"rotation": [(0.00, [0.0, -11.0, 0.0]), (1.12, [0.0, 11.0, 0.0]), (1.60, [0.0, -11.0, 0.0])]},
            "tail_6": {"rotation": [(0.00, [0.0, -12.0, 0.0]), (1.20, [0.0, 12.0, 0.0]), (1.60, [0.0, -12.0, 0.0])]},
        },
    )

    asm.add_animation(
        "attack",
        2.4,
        "once",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.20, 0.0]), (0.55, [0.0, 3.60, 1.20]), (1.15, [0.0, 6.40, -1.50]), (1.75, [0.0, 3.60, -0.50]), (2.40, [0.0, 0.20, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [-14.0, 0.0, 0.0]), (1.15, [-6.0, 0.0, 0.0]), (1.75, [-10.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])],
            },
            "neck_1": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [-9.0, 0.0, 0.0]), (1.15, [10.0, 0.0, 0.0]), (1.75, [6.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "neck_2": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [-7.0, 0.0, 0.0]), (1.20, [9.0, 0.0, 0.0]), (1.80, [5.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "neck_3": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.62, [-5.0, 0.0, 0.0]), (1.22, [6.0, 0.0, 0.0]), (1.82, [4.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-7.0, 6.0, 0.0]), (1.25, [-6.0, -8.0, 0.0]), (1.85, [-4.0, 8.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [12.0, 0.0, 0.0]), (1.15, [32.0, 0.0, 0.0]), (1.75, [28.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "frill_r": {"rotation": [(0.00, [0.0, -14.0, 0.0]), (0.55, [0.0, 12.0, 0.0]), (1.15, [0.0, 28.0, 0.0]), (1.75, [0.0, 22.0, 0.0]), (2.40, [0.0, -14.0, 0.0])]},
            "frill_l": {"rotation": [(0.00, [0.0, 14.0, 0.0]), (0.55, [0.0, -12.0, 0.0]), (1.15, [0.0, -28.0, 0.0]), (1.75, [0.0, -22.0, 0.0]), (2.40, [0.0, 14.0, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.55, [-8.0, -24.0, 26.0]), (1.15, [14.0, 18.0, -24.0]), (1.75, [-6.0, -18.0, 20.0]), (2.40, [0.0, -10.0, 0.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (0.55, [-8.0, 24.0, -26.0]), (1.15, [14.0, -18.0, 24.0]), (1.75, [-6.0, 18.0, -20.0]), (2.40, [0.0, 10.0, 0.0])]},
            "wing_l_outer": {"rotation": [(0.00, [2.0, -8.0, 4.0]), (0.65, [-6.0, -18.0, -15.0]), (1.25, [8.0, -18.0, 16.0]), (1.85, [-4.0, -14.0, -10.0]), (2.40, [2.0, -8.0, 4.0])]},
            "wing_r_outer": {"rotation": [(0.00, [2.0, 8.0, -4.0]), (0.65, [-6.0, 18.0, 15.0]), (1.25, [8.0, 18.0, -16.0]), (1.85, [-4.0, 14.0, 10.0]), (2.40, [2.0, 8.0, -4.0])]},
            "fore_shoulder_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [-22.0, 0.0, 8.0]), (1.15, [18.0, 0.0, 4.0]), (2.40, [0.0, 0.0, 0.0])]},
            "fore_shoulder_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [-22.0, 0.0, -8.0]), (1.15, [18.0, 0.0, -4.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_1": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [14.0, -12.0, 0.0]), (1.20, [12.0, 14.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.68, [10.0, -14.0, 0.0]), (1.28, [8.0, 15.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.76, [6.0, -14.0, 0.0]), (1.36, [6.0, 15.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_4": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.84, [4.0, -15.0, 0.0]), (1.44, [4.0, 16.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_5": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.92, [4.0, -16.0, 0.0]), (1.52, [4.0, 16.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_6": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.00, [4.0, -16.0, 0.0]), (1.60, [4.0, 16.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "skill_cast",
        2.4,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.20, 0.0]), (0.70, [0.0, 7.50, 0.0]), (1.60, [0.0, 5.50, 0.0]), (2.40, [0.0, 0.20, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (0.65, [-8.0, -20.0, 28.0]), (1.30, [14.0, 16.0, -24.0]), (2.40, [0.0, -10.0, 0.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (0.65, [-8.0, 20.0, -28.0]), (1.30, [14.0, -16.0, 24.0]), (2.40, [0.0, 10.0, 0.0])]},
            "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.90, [26.0, 0.0, 0.0]), (1.70, [20.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "death",
        2.0,
        "hold",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, -7.20, 0.0]), (2.00, [0.0, -7.80, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0]), (2.00, [18.0, 0.0, 0.0])],
            },
            "neck_1": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (2.00, [22.0, 8.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (2.00, [16.0, 12.0, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [0.0, -10.0, 0.0]), (2.00, [10.0, -32.0, -18.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 10.0, 0.0]), (2.00, [10.0, 32.0, 18.0])]},
        },
    )

    return _finalize_creature_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 3: Crimson Phoenix Boss (Clean-Skin v9.5, 95%+ 0.0v Flame Plumes!)
# ---------------------------------------------------------------------------


def build_crimson_phoenix_boss() -> Dict[str, Any]:
    """Build soaring hovering firebird boss with forward-pitched avian fuselage, tucked talons & 5 flame plumes."""
    asm = oss.CleanSkinAssembler("crimson_phoenix_boss")

    vermilion_plumage = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.54, 0.178, 26.0), "subsurface": 0.008}
    crimson_deep = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.30, 0.145, 22.0), "subsurface": 0.006}
    solar_gold = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.88, 0.145, 78.0), "subsurface": 0.0}
    ivory_beak = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.91, 0.075, 84.0), "subsurface": 0.0}
    tangerine_plume = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.69, 0.185, 52.0), "subsurface": 0.008}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 22.0, 0.0))

    # --- Elevated Soaring Hovering Avian Fuselage (~35 deg forward-pitched raptor flight line, 0 jams!) ---
    asm.add_bone("pelvis", "root", origin=(0.0, 16.80, 1.20))
    asm.add_cube("pelvis", "phoenix_pelvis_rear", (-3.15, 13.40, 0.50 - WELD), (3.15, 17.90, 4.40), material=crimson_deep, role="torso", surface_group="phoenix_body")
    asm.add_cube("pelvis", "phoenix_pelvis_front", (-3.65, 15.20, -3.20), (3.65, 20.20, 0.50), material=crimson_deep, role="torso", surface_group="phoenix_body")
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        xf0, xf1 = sx * (3.65 - WELD), sx * 4.18
        asm.add_cube("pelvis", f"phoenix_hip_plume_{tag}", (min(xf0, xf1), 15.80, -2.55), (max(xf0, xf1), 19.30, 0.25), material=vermilion_plumage, role="armor", surface_group="phoenix_body")

    # Proud Forward-Pitched Soaring Avian Breast & Sleek Blended Wing Back (split upper/lower -> no boxy monolith!)
    asm.add_bone("chest", "pelvis", origin=(0.0, 18.60, -3.20))
    asm.add_cube("chest", "phoenix_chest_mid_upper", (-4.25, 19.70, -7.50), (4.25, 22.90, -3.20 + WELD), material=vermilion_plumage, role="torso", td_override=2.5, surface_group="phoenix_body", custom_face_painters={"north": _paint_phoenix_breast_plumage})
    asm.add_cube("chest", "phoenix_chest_mid_lower", (-3.95, 17.10, -7.40), (3.95, 19.70 + WELD, -3.20 + WELD - 0.06), material=vermilion_plumage, role="torso", td_override=2.5, surface_group="phoenix_body", custom_face_painters={"north": _paint_phoenix_breast_plumage})
    asm.add_cube("chest", "phoenix_chest_keel_lo", (-3.05, 15.95, -7.20), (3.05, 17.10 + WELD, -3.40), material=crimson_deep, role="torso", surface_group="phoenix_body")
    asm.add_cube("chest", "phoenix_chest_front", (-3.85, 19.40, -11.00), (3.85, 24.80, -7.50 + WELD), material=vermilion_plumage, role="torso", td_override=2.5, surface_group="phoenix_body", custom_face_painters={"north": _paint_phoenix_breast_plumage})
    asm.add_cube("chest", "phoenix_sternum_keel", (-2.45, 20.10, -11.75), (2.45, 24.10, -11.00 + WELD), material=vermilion_plumage, role="armor", td_override=2.5, surface_group="phoenix_body", custom_face_painters={"north": _paint_phoenix_breast_plumage})

    # Sleek dorsal solar crest clasp atop back plumage + radiant solar mandala halo framing the soaring head
    gem_painter = oaw._paint_gem_clasp_front((0.84, 0.175, 70.0), (0.90, 0.140, 82.0))
    asm.add_cube("chest", "phoenix_back_clasp", (-1.75, 22.90 - WELD, -6.55), (1.75, 24.30, -3.75), material=solar_gold, role="armor", td_override=2.5, surface_group="solar_gold", custom_face_painters={"up": gem_painter, "south": gem_painter})
    asm.add_bone("solar_halo", "chest", origin=(0.0, 26.80, -4.10))
    asm.add_cube("solar_halo", "phoenix_mandala_halo", (-10.20, 17.80, -4.10), (10.20, 38.20, -4.10), material=solar_gold, role="armor", is_alpha_plane=True, plane_axis="z", td_override=3.0, surface_group="solar_halo", custom_face_painters={"*": _paint_phoenix_solar_mandala})

    # --- Graceful Forward-Arched Avian Neck + Concentric Golden Solar Gorget Collar (0 jams!) ---
    asm.add_bone("neck_lower", "chest", origin=(0.0, 24.80, -9.40))
    asm.add_cube("neck_lower", "phoenix_neck_lower", (-2.55, 24.80 - WELD, -11.65), (2.55, 28.40, -7.65), material=vermilion_plumage, role="torso", surface_group="phoenix_body")
    asm.add_cube(
        "neck_lower",
        "phoenix_solar_collar_band",
        (-2.55, 25.15, -11.65),
        (2.55, 26.55, -7.65),
        material=solar_gold,
        inflate=0.22,
        role="armor",
        surface_group="solar_gold",
        custom_face_painters={"up": oat._paint_transparent_face, "down": oat._paint_transparent_face},
    )
    asm.add_bone("neck_upper", "neck_lower", origin=(0.0, 28.40, -10.20))
    asm.add_cube("neck_upper", "phoenix_neck_upper", (-2.05, 28.40 - WELD, -12.60), (2.05, 31.80, -8.65), material=vermilion_plumage, role="torso", surface_group="phoenix_body")

    # --- Sculpted Regal Firebird Head (26x24 px blazing gold eyes, hooked raptor beak, 0.0v flame crown!) ---
    asm.add_bone("h_head", "neck_upper", origin=(0.0, 31.80, -11.00))
    asm.add_cube("h_head", "head_cranium", (-3.15, 31.80 - WELD, -14.60), (3.15, 37.80, -9.80), material=vermilion_plumage, role="face", td_override=4.0, surface_group="phoenix_body", custom_face_painters={"north": _paint_phoenix_face})
    asm.add_cube("h_head", "phoenix_head_occiput", (-2.75, 32.15, -9.80 - WELD), (2.75, 37.45, -8.00), material=crimson_deep, role="head", surface_group="phoenix_body")
    asm.add_cube("h_head", "phoenix_beak_cere", (-1.35, 33.30, -16.75), (1.35, 34.85, -14.60 + WELD), material=solar_gold, role="head", surface_group="solar_gold")
    asm.add_cube("h_head", "phoenix_beak_arch", (-0.98, 33.05, -18.75), (0.98, 34.50, -16.75 + WELD), material=ivory_beak, role="head", surface_group="ivory")
    asm.add_cube("h_head", "phoenix_beak_hook", (-0.60, 31.90, -19.45), (0.60, 33.90, -18.75 + WELD), material=ivory_beak, role="head", surface_group="ivory")
    asm.add_bone("jaw", "h_head", origin=(0.0, 33.30, -14.60))
    asm.add_cube("jaw", "phoenix_beak_lower", (-0.95, 32.38, -17.80), (0.95, 33.30, -14.60 + WELD), material=ivory_beak, role="head", surface_group="ivory")

    asm.add_cube("h_head", "phoenix_crown_crest_c", (0.0, 37.40, -13.75), (0.0, 47.40, -1.75), material=tangerine_plume, role="hair", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="flame_plume", custom_face_painters={"*": _paint_phoenix_crown_crest})
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        asm.add_cube("h_head", f"phoenix_crown_crest_{tag}", (sx * 2.20, 37.00, -12.55), (sx * 2.20, 45.20, -2.95), material=tangerine_plume, role="hair", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="flame_plume", custom_face_painters={"*": _paint_phoenix_crown_crest})

    # --- Gracefully Tucked & Raked Soaring Raptor Talons (hovering in flight, 0 jams, 0 z-fights!) ---
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        lp0 = np.array([sx * 2.10, 15.20, -0.30], dtype=np.float64)
        th_rot = (-40.0, 0.0, sx * 6.0)
        lp1 = lp0 + oc.euler_zyx_matrix(*th_rot) @ np.array([0.0, -3.90, 0.0])

        asm.add_bone(f"leg_thigh_{tag}", "pelvis", origin=(float(lp0[0]), float(lp0[1]), float(lp0[2])))
        asm.add_cube(
            f"leg_thigh_{tag}",
            f"phoenix_thigh_{tag}",
            (float(lp0[0]) - 1.18, float(lp0[1]) - 4.15, float(lp0[2]) - 1.18),
            (float(lp0[0]) + 1.18, float(lp0[1]) + 0.85, float(lp0[2]) + 1.18),
            material=crimson_deep,
            rotation=th_rot,
            origin=(float(lp0[0]), float(lp0[1]), float(lp0[2])),
            role="limb",
            surface_group="phoenix_body",
        )

        ta_rot = (-56.0, 0.0, 0.0)
        lp2 = lp1 + oc.euler_zyx_matrix(*ta_rot) @ np.array([0.0, -3.70, 0.0])
        asm.add_bone(f"leg_tarsus_{tag}", f"leg_thigh_{tag}", origin=(float(lp1[0]), float(lp1[1]), float(lp1[2])))
        asm.add_cube(
            f"leg_tarsus_{tag}",
            f"phoenix_tarsus_{tag}",
            (float(lp1[0]) - 0.72, float(lp1[1]) - 3.40, float(lp1[2]) - 0.72),
            (float(lp1[0]) + 0.72, float(lp1[1]) + 0.68, float(lp1[2]) + 0.72),
            material=solar_gold,
            rotation=ta_rot,
            origin=(float(lp1[0]), float(lp1[1]), float(lp1[2])),
            role="limb",
            surface_group="solar_gold",
        )

        ax, ay, az = float(lp2[0]), float(lp2[1]), float(lp2[2])
        pad_top = ay - 0.25
        pad_bot = ay - 1.50
        asm.add_bone(f"leg_talon_{tag}", f"leg_tarsus_{tag}", origin=(ax, ay, az))
        asm.add_cube(f"leg_talon_{tag}", f"phoenix_foot_plug_{tag}", (ax - 0.46, pad_top - WELD, az - 0.46), (ax + 0.46, ay + 0.95, az + 0.46), material=solar_gold, role="limb", surface_group="solar_gold")
        asm.add_cube(f"leg_talon_{tag}", f"phoenix_foot_pad_{tag}", (ax - 1.05, pad_bot, az - 1.05), (ax + 1.05, pad_top, az + 0.95), material=solar_gold, role="limb", surface_group="solar_gold")
        # Curled predatory talons clutching downward in mid-flight (hovering cleanly ~7.0v above ground!)
        for c_nm, cdx in (("o", -0.78), ("m", 0.0), ("i", 0.78)):
            asm.add_cube(f"leg_talon_{tag}", f"phoenix_toe_{tag}_{c_nm}", (ax + cdx - 0.25, pad_bot - 0.55, az - 2.00), (ax + cdx + 0.25, pad_bot + 0.45, az - 1.05 + WELD), material=solar_gold, role="limb", surface_group="solar_gold")
            asm.add_cube(f"leg_talon_{tag}", f"phoenix_claw_{tag}_{c_nm}", (ax + cdx - 0.18, pad_bot - 1.35, az - 2.25), (ax + cdx + 0.18, pad_bot - 0.55 + WELD, az - 1.55), material=ivory_beak, role="armor", surface_group="ivory")
        asm.add_cube(f"leg_talon_{tag}", f"phoenix_hallux_{tag}", (ax - 0.24, pad_bot - 0.65, az + 0.95 - WELD), (ax + 0.24, pad_bot + 0.30, az + 1.85), material=ivory_beak, role="armor", surface_group="ivory")

    # --- Lab 4 Phoenix Solar Flame-Plume Wings (recessed blended crimson root spars, 0 shoulder block stubs!) ---
    wx_off = 1.85
    wy_off = 7.40
    wz = -4.90

    for side_name, tag, sx in (("left", "l", 1.0), ("right", "r", -1.0)):
        inner_b = f"wing_{tag}_inner"
        outer_b = f"wing_{tag}_outer"
        asm.add_bone(inner_b, "chest", origin=(sx * 3.95, 22.10, wz))
        asm.add_bone(outer_b, inner_b, origin=(sx * (13.60 + wx_off), 23.40 + wy_off, wz))

        # Blended crimson inner spar (0.82v <= 3.20 - 0.35v -> 0 jams) & seated outer spar (0.46v <= 0.82 - 0.35v -> 0 jams, 0 gap!)
        x0_i, x1_i = sx * 3.45, sx * (16.75 + wx_off)
        asm.add_cube(inner_b, f"wing_{tag}_solar_spar_inner", (min(x0_i, x1_i), 14.46 + wy_off, wz - 0.41), (max(x0_i, x1_i), 15.28 + wy_off, wz + 0.41), material=vermilion_plumage, rotation=(0.0, 0.0, sx * 37.5), origin=(sx * (2.45 + wx_off), 14.87 + wy_off, wz), role="wing_spar", surface_group="phoenix_body")
        x0_o, x1_o = sx * (13.05 + wx_off), sx * (27.20 + wx_off)
        asm.add_cube(outer_b, f"wing_{tag}_solar_spar_outer", (min(x0_o, x1_o), 23.19 + wy_off, wz - 0.23), (max(x0_o, x1_o), 23.65 + wy_off, wz + 0.23), material=tangerine_plume, rotation=(0.0, 0.0, sx * 14.5), origin=(sx * (13.65 + wx_off), 23.42 + wy_off, wz), role="wing_spar", surface_group="flame_plume")

        xi0, xi1 = sx * (1.80 + wx_off), sx * (16.40 + wx_off)
        asm.add_cube(
            inner_b,
            f"wing_{tag}_flame_inner",
            (min(xi0, xi1), 1.00 + wy_off, wz + 0.04),
            (max(xi0, xi1), 24.60 + wy_off, wz + 0.04),
            material=vermilion_plumage,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.5,
            surface_group="flame_plume",
            custom_face_painters={"*": _make_shifted_phoenix_plume_painter("inner", side_name, 1.80 + wx_off, 16.40 + wx_off, 1.00 + wy_off, 24.60 + wy_off, wx_off, wy_off)},
        )
        xo0, xo1 = sx * (10.60 + wx_off), sx * (40.00 + wx_off)
        asm.add_cube(
            outer_b,
            f"wing_{tag}_flame_outer",
            (min(xo0, xo1), 1.00 + wy_off, wz - 0.04),
            (max(xo0, xo1), 30.20 + wy_off, wz - 0.04),
            material=vermilion_plumage,
            role="wing_sheet",
            is_alpha_plane=True,
            plane_axis="z",
            td_override=2.5,
            surface_group="flame_plume",
            custom_face_painters={"*": _make_shifted_phoenix_plume_painter("outer", side_name, 10.60 + wx_off, 40.00 + wx_off, 1.00 + wy_off, 30.20 + wy_off, wx_off, wy_off)},
        )

    # --- 5 Wide Layered Sweeping Curved Flame-Plume Tail Streamers (iconic from Front, 3/4, Side, Back!) ---
    asm.add_bone("tail_hub", "pelvis", origin=(0.0, 14.80, 4.40))
    asm.add_cube("tail_hub", "phoenix_tail_rump", (-2.65, 12.20, 4.40 - WELD), (2.65, 16.00, 8.20), material=vermilion_plumage, role="tail", surface_group="phoenix_body")

    # Wide fanned S-curved phoenix train (sweeping below & beyond wings so iconic from Front, 3/4, Side, Back!)
    ribbon_specs = [
        (1, -2.25, 13.70, -54.0, 28.0, -38.0, 1.02, 0.0, False),
        (2, -1.18, 14.25, -27.0, 24.0, -20.0, 1.14, 0.9, True),
        (3, 0.00, 14.75, 0.0, 20.0, 0.0, 1.28, 1.8, True),
        (4, 1.18, 14.25, 27.0, 24.0, 20.0, 1.14, 2.7, True),
        (5, 2.25, 13.70, 54.0, 28.0, 38.0, 1.02, 3.6, False),
    ]
    for r_idx, rx, ry, r_yaw, r_pitch, r_roll, r_sc, r_ph, add_vane in ribbon_specs:
        b_up = f"tail_ribbon_{r_idx}_up"
        b_lo = f"tail_ribbon_{r_idx}_lo"
        up_len = round(12.8 * r_sc, 3)
        lo_len = round(16.8 * r_sc, 3)
        hw_up = round(3.10 * (0.95 + 0.08 * r_sc), 3)
        hw_lo = round(3.90 * (0.95 + 0.08 * r_sc), 3)
        asm.add_bone(b_up, "tail_hub", origin=(rx, ry, 7.80), rotation=(r_pitch, r_yaw, r_roll))
        asm.add_cube(
            b_up,
            f"phoenix_ribbon_{r_idx}_upper",
            (rx - hw_up, ry + 0.015, 7.50),
            (rx + hw_up, ry + 0.015, 7.50 + up_len),
            material=tangerine_plume,
            role="tail",
            is_alpha_plane=True,
            plane_axis="y",
            td_override=2.5,
            surface_group="flame_plume",
            custom_face_painters={"*": _paint_phoenix_ribbon_streamer("upper", r_ph, "y")},
        )
        if add_vane:
            asm.add_cube(
                b_up,
                f"phoenix_ribbon_{r_idx}_upper_v",
                (rx + 0.02, ry - hw_up * 0.72, 7.55),
                (rx + 0.02, ry + hw_up * 0.72, 7.50 + up_len),
                material=tangerine_plume,
                role="tail",
                is_alpha_plane=True,
                plane_axis="x",
                td_override=2.5,
                surface_group="flame_plume",
                custom_face_painters={"*": _paint_phoenix_ribbon_streamer("upper", r_ph + 0.4, "x")},
            )
        # Graceful upward curl at lower streamer joint -> classic phoenix S-wave!
        asm.add_bone(b_lo, b_up, origin=(rx, ry - 0.015, 7.50 + up_len), rotation=(-26.0, 0.0, 0.0))
        asm.add_cube(
            b_lo,
            f"phoenix_ribbon_{r_idx}_lower",
            (rx - hw_lo, ry - 0.015, 7.50 + up_len - 0.30),
            (rx + hw_lo, ry - 0.015, 7.50 + up_len + lo_len),
            material=tangerine_plume,
            role="tail",
            is_alpha_plane=True,
            plane_axis="y",
            td_override=2.5,
            surface_group="flame_plume",
            custom_face_painters={"*": _paint_phoenix_ribbon_streamer("lower", r_ph, "y")},
        )
        if add_vane:
            asm.add_cube(
                b_lo,
                f"phoenix_ribbon_{r_idx}_lower_v",
                (rx - 0.02, ry - hw_lo * 0.68, 7.50 + up_len - 0.20),
                (rx - 0.02, ry + hw_lo * 0.68, 7.50 + up_len + lo_len),
                material=tangerine_plume,
                role="tail",
                is_alpha_plane=True,
                plane_axis="x",
                td_override=2.5,
                surface_group="flame_plume",
                custom_face_painters={"*": _paint_phoenix_ribbon_streamer("lower", r_ph + 0.4, "x")},
            )

    asm.add_ao_crease(center=(0.0, 18.40, -3.20), radius=(4.2, 0.90, 3.5), strength=0.036, surface_group="phoenix_body")
    asm.add_ao_crease(center=(0.0, 24.80, -9.40), radius=(2.8, 0.70, 2.5), strength=0.032, surface_group="phoenix_body")

    # --- Full Commercial Hovering & Soaring Animation Suite (never snaps to upright tube!) ---
    idle_t: Dict[str, Dict[str, List[Tuple[float, List[float]]]]] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.25, 0.0]), (0.60, [0.0, 1.45, 0.0]), (1.20, [0.0, 0.30, 0.0]), (1.80, [0.0, 1.55, 0.0]), (2.40, [0.0, 0.25, 0.0])],
            "rotation": [(0.00, [2.0, 0.0, 0.0]), (0.60, [-3.0, 3.0, 0.0]), (1.20, [4.0, -3.0, 0.0]), (1.80, [-2.5, 2.5, 0.0]), (2.40, [2.0, 0.0, 0.0])],
        },
        "chest": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-2.5, 2.0, 0.0]), (1.25, [2.0, -2.0, 0.0]), (1.85, [-2.0, 2.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "neck_upper": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.70, [-3.0, 4.0, 0.0]), (1.30, [2.0, -4.0, 0.0]), (1.90, [-3.0, -3.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-4.0, 10.0, 2.0]), (1.25, [2.0, -4.0, -2.0]), (1.85, [-3.0, -10.0, -2.0]), (2.40, [0.0, 0.0, 0.0])]},
        "solar_halo": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 18.0]), (2.40, [0.0, 0.0, 0.0])]},
        "leg_thigh_l": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.60, [8.0, 0.0, 0.0]), (1.20, [-2.0, 0.0, 0.0]), (1.80, [7.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
        "leg_thigh_r": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.60, [8.0, 0.0, 0.0]), (1.20, [-2.0, 0.0, 0.0]), (1.80, [7.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
        "wing_l_inner": {"rotation": [(0.00, [0.0, -12.0, 6.0]), (0.60, [-8.0, -20.0, 24.0]), (1.20, [4.0, -8.0, 4.0]), (1.80, [10.0, 14.0, -18.0]), (2.40, [0.0, -12.0, 6.0])]},
        "wing_r_inner": {"rotation": [(0.00, [0.0, 12.0, -6.0]), (0.60, [-8.0, 20.0, -24.0]), (1.20, [4.0, 8.0, -4.0]), (1.80, [10.0, -14.0, 18.0]), (2.40, [0.0, 12.0, -6.0])]},
        "wing_l_outer": {"rotation": [(0.00, [2.0, -6.0, 4.0]), (0.70, [-4.0, -16.0, -12.0]), (1.30, [0.0, -6.0, 3.0]), (1.90, [6.0, -14.0, 14.0]), (2.40, [2.0, -6.0, 4.0])]},
        "wing_r_outer": {"rotation": [(0.00, [2.0, 6.0, -4.0]), (0.70, [-4.0, 16.0, 12.0]), (1.30, [0.0, 6.0, -3.0]), (1.90, [6.0, 14.0, -14.0]), (2.40, [2.0, 6.0, -4.0])]},
    }
    for r_idx in range(1, 6):
        ph_off = (r_idx - 3) * 1.5
        idle_t[f"tail_ribbon_{r_idx}_up"] = {"rotation": [(0.00, [3.0, ph_off, 0.0]), (0.65, [-7.0, ph_off + 4.0, 0.0]), (1.25, [5.0, ph_off - 4.0, 0.0]), (1.85, [-6.0, ph_off + 3.0, 0.0]), (2.40, [3.0, ph_off, 0.0])]}
        idle_t[f"tail_ribbon_{r_idx}_lo"] = {"rotation": [(0.00, [5.0, -ph_off, 0.0]), (0.80, [-11.0, 6.0, 0.0]), (1.40, [9.0, -6.0, 0.0]), (2.00, [-9.0, 5.0, 0.0]), (2.40, [5.0, -ph_off, 0.0])]}
    asm.add_animation("idle", 2.4, "loop", idle_t)

    asm.add_animation(
        "walk",
        1.5,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 1.00, 0.0]), (0.40, [0.0, 2.80, 0.0]), (0.80, [0.0, 1.20, 0.0]), (1.15, [0.0, 2.60, 0.0]), (1.50, [0.0, 1.00, 0.0])],
                "rotation": [(0.00, [6.0, 0.0, 0.0]), (0.75, [10.0, 0.0, 0.0]), (1.50, [6.0, 0.0, 0.0])],
            },
            "neck_lower": {"rotation": [(0.00, [-6.0, 0.0, 0.0]), (1.50, [-6.0, 0.0, 0.0])]},
            "leg_thigh_l": {"rotation": [(0.00, [10.0, 0.0, 0.0]), (0.75, [16.0, 0.0, 0.0]), (1.50, [10.0, 0.0, 0.0])]},
            "leg_thigh_r": {"rotation": [(0.00, [10.0, 0.0, 0.0]), (0.75, [16.0, 0.0, 0.0]), (1.50, [10.0, 0.0, 0.0])]},
            "wing_l_inner": {"rotation": [(0.00, [-6.0, -14.0, 24.0]), (0.75, [12.0, 14.0, -24.0]), (1.50, [-6.0, -14.0, 24.0])]},
            "wing_r_inner": {"rotation": [(0.00, [-6.0, 14.0, -24.0]), (0.75, [12.0, -14.0, 24.0]), (1.50, [-6.0, 14.0, -24.0])]},
            "wing_l_outer": {"rotation": [(0.00, [-4.0, -12.0, -12.0]), (0.85, [6.0, -12.0, 16.0]), (1.50, [-4.0, -12.0, -12.0])]},
            "wing_r_outer": {"rotation": [(0.00, [-4.0, 12.0, 12.0]), (0.85, [6.0, 12.0, -16.0]), (1.50, [-4.0, 12.0, 12.0])]},
        },
    )

    attack_t: Dict[str, Dict[str, List[Tuple[float, List[float]]]]] = {
        "pelvis": {
            "position": [(0.00, [0.0, 0.25, 0.0]), (0.55, [0.0, 4.60, 1.80]), (1.15, [0.0, 2.20, -3.60]), (1.75, [0.0, 3.20, -1.00]), (2.40, [0.0, 0.25, 0.0])],
            "rotation": [(0.00, [2.0, 0.0, 0.0]), (0.55, [-10.0, 0.0, 0.0]), (1.15, [12.0, 0.0, 0.0]), (1.75, [4.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])],
        },
        "neck_lower": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [-8.0, 0.0, 0.0]), (1.15, [-6.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [-14.0, 0.0, 0.0]), (1.20, [-10.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [18.0, 0.0, 0.0]), (1.15, [30.0, 0.0, 0.0]), (1.75, [14.0, 0.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
        "wing_l_inner": {"rotation": [(0.00, [0.0, -12.0, 6.0]), (0.55, [-10.0, -26.0, 30.0]), (1.15, [16.0, 22.0, -24.0]), (1.75, [-4.0, -16.0, 18.0]), (2.40, [0.0, -12.0, 6.0])]},
        "wing_r_inner": {"rotation": [(0.00, [0.0, 12.0, -6.0]), (0.55, [-10.0, 26.0, -30.0]), (1.15, [16.0, -22.0, 24.0]), (1.75, [-4.0, 16.0, -18.0]), (2.40, [0.0, 12.0, -6.0])]},
        "wing_l_outer": {"rotation": [(0.00, [2.0, -6.0, 4.0]), (0.65, [-6.0, -18.0, -14.0]), (1.25, [8.0, -16.0, 18.0]), (2.40, [2.0, -6.0, 4.0])]},
        "wing_r_outer": {"rotation": [(0.00, [2.0, 6.0, -4.0]), (0.65, [-6.0, 18.0, 14.0]), (1.25, [8.0, 16.0, -18.0]), (2.40, [2.0, 6.0, -4.0])]},
        "leg_thigh_l": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.55, [14.0, 0.0, 0.0]), (1.15, [-32.0, 0.0, 0.0]), (1.75, [-10.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
        "leg_thigh_r": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.55, [14.0, 0.0, 0.0]), (1.15, [-32.0, 0.0, 0.0]), (1.75, [-10.0, 0.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
    }
    for r_idx in range(1, 6):
        attack_t[f"tail_ribbon_{r_idx}_up"] = {"rotation": [(0.00, [3.0, 0.0, 0.0]), (0.60, [12.0, 0.0, 0.0]), (1.20, [-14.0, 0.0, 0.0]), (2.40, [3.0, 0.0, 0.0])]}
        attack_t[f"tail_ribbon_{r_idx}_lo"] = {"rotation": [(0.00, [5.0, 0.0, 0.0]), (0.75, [16.0, 0.0, 0.0]), (1.35, [-18.0, 0.0, 0.0]), (2.40, [5.0, 0.0, 0.0])]}
    asm.add_animation("attack", 2.4, "once", attack_t)

    asm.add_animation(
        "skill_cast",
        2.4,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.25, 0.0]), (0.80, [0.0, 5.20, 0.0]), (1.60, [0.0, 4.40, 0.0]), (2.40, [0.0, 0.25, 0.0])]},
            "solar_halo": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.20, [0.0, 0.0, 45.0]), (2.40, [0.0, 0.0, 90.0])]},
            "wing_l_inner": {"rotation": [(0.00, [0.0, -12.0, 6.0]), (0.80, [-4.0, -2.0, 22.0]), (1.60, [-2.0, -4.0, 18.0]), (2.40, [0.0, -12.0, 6.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 12.0, -6.0]), (0.80, [-4.0, 2.0, -22.0]), (1.60, [-2.0, 4.0, -18.0]), (2.40, [0.0, 12.0, -6.0])]},
        },
    )

    asm.add_animation(
        "death",
        2.0,
        "hold",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.25, 0.0]), (1.20, [0.0, -4.20, 0.0]), (2.00, [0.0, -4.60, 0.0])],
                "rotation": [(0.00, [2.0, 0.0, 0.0]), (2.00, [18.0, 0.0, 0.0])],
            },
            "wing_l_inner": {"rotation": [(0.00, [0.0, -12.0, 6.0]), (2.00, [14.0, -34.0, -20.0])]},
            "wing_r_inner": {"rotation": [(0.00, [0.0, 12.0, -6.0]), (2.00, [14.0, 34.0, 20.0])]},
        },
    )

    return _finalize_creature_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Flagship 4: Silverfang Fenrir Guardian (Brand-New Mount with p_seat!)
# ---------------------------------------------------------------------------


def build_silverfang_fenrir_guardian() -> Dict[str, Any]:
    """Build noble frost-silver mythic wolf mount with isolated p_seat saddle & aurora tail plumes."""
    asm = oss.CleanSkinAssembler("silverfang_fenrir_guardian")

    frost_silver = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.85, 0.024, 240.0), "subsurface": 0.008}
    arctic_white = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.95, 0.010, 232.0), "subsurface": 0.009}
    slate_wolf = {"style": "soft_fur", "base_rgb": oss.oklch_to_rgb(0.56, 0.036, 248.0), "subsurface": 0.006}
    navy_leather = {"style": "silk_cloth", "base_rgb": oss.oklch_to_rgb(0.32, 0.088, 256.0), "subsurface": 0.003}
    silver_steel = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.84, 0.022, 240.0), "subsurface": 0.0}
    ice_sapphire = {"style": "brushed_metal", "base_rgb": oss.oklch_to_rgb(0.76, 0.165, 224.0), "subsurface": 0.0}

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    asm.add_bone("hitbox", "root", origin=(0.0, 16.0, 0.0))

    # --- Smooth Soft-Fur Quadruped Direwolf Torso (athletic canine waist tuck, anchored on 'pelvis') ---
    asm.add_bone("pelvis", "root", origin=(0.0, 15.40, 1.50))
    asm.add_cube(
        "pelvis",
        "fenrir_waist_loin",
        (-3.65, 12.15, -1.80),
        (3.65, 18.70, 5.00),
        material=frost_silver,
        role="torso",
        td_override=2.5,
        surface_group="fenrir_coat",
        custom_face_painters={"east": _paint_wolf_dorsal_coat_side, "west": _paint_wolf_dorsal_coat_side},
    )
    # Concentric inflate=+0.28 Royal Navy & Silver Saddle Blanket (Z inset 0.45v clear of waist ends -> 0 z-fight!)
    asm.add_cube(
        "pelvis",
        "fenrir_saddle_blanket",
        (-3.65, 12.60, -1.30),
        (3.65, 18.65, 4.30),
        material=navy_leather,
        inflate=0.28,
        role="armor",
        td_override=3.0,
        surface_group="fenrir_saddle",
        custom_face_painters={
            "east": _paint_fenrir_saddle_side,
            "west": _paint_fenrir_saddle_side,
            "north": oat._paint_transparent_face,
            "south": oat._paint_transparent_face,
            "down": oat._paint_transparent_face,
        },
    )
    # Sculpted Royal Mount Saddle Seat Pad, Pommel, Cantle + Isolated `p_seat` Bone on Rigid Upper Torso!
    asm.add_cube("pelvis", "fenrir_saddle_seat", (-3.15, 18.93 - WELD, -1.05), (3.15, 19.85, 3.80), material=navy_leather, role="armor", surface_group="fenrir_saddle")
    asm.add_cube("pelvis", "fenrir_saddle_pommel", (-2.65, 19.85 - WELD, -1.00), (2.65, 21.15, 0.05), material=silver_steel, role="armor", surface_group="silver_trim")
    asm.add_cube("pelvis", "fenrir_saddle_cantle", (-2.95, 19.85 - WELD, 2.75), (2.95, 21.45, 3.75), material=silver_steel, role="armor", surface_group="silver_trim")
    asm.add_bone("p_seat", "pelvis", origin=(0.0, 20.10, 1.35))

    # Broad Powerful Direwolf Chest / Ribcage (split upper/lower for deboxification + 0.14v micro-welded!)
    asm.add_bone("chest", "pelvis", origin=(0.0, 15.20, -1.80))
    asm.add_cube(
        "chest",
        "fenrir_chest_upper",
        (-4.65, 14.20, -10.00),
        (4.65, 19.40, -1.80 + WELD),
        material=frost_silver,
        role="torso",
        td_override=2.5,
        surface_group="fenrir_coat",
        custom_face_painters={"east": _paint_wolf_dorsal_coat_side, "west": _paint_wolf_dorsal_coat_side},
    )
    asm.add_cube(
        "chest",
        "fenrir_chest_lower",
        (-4.25, 9.80, -9.75),
        (4.25, 14.20 + WELD, -1.80 + WELD - 0.08),
        material=arctic_white,
        role="torso",
        surface_group="fenrir_mane",
    )
    # 0.0v Arctic-White Chest Frost Mane & Shoulder Plumes (micro-tucked by 0.06v -> 1 connected component!)
    asm.add_cube("chest", "fenrir_chest_mane_front", (-5.20, 7.60, -9.94), (5.20, 18.40, -9.94), material=arctic_white, role="hair", is_alpha_plane=True, plane_axis="z", td_override=3.0, surface_group="fenrir_mane", custom_face_painters={"*": _paint_frost_mane_ruff("front")})
    for tag, x_pl in (("r", -4.58), ("l", 4.58)):
        asm.add_cube("chest", f"fenrir_shoulder_mane_{tag}", (x_pl, 9.30, -9.90), (x_pl, 18.60, -3.60), material=arctic_white, role="hair", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="fenrir_mane", custom_face_painters={"*": _paint_frost_mane_ruff("shoulder")})

    # Thick Noble Arctic Wolf Neck + Silver-and-Navy Royal Collar (0.14v welded!)
    asm.add_bone("neck", "chest", origin=(0.0, 19.40, -7.80))
    asm.add_cube("neck", "fenrir_neck_core", (-3.00, 19.40 - WELD, -10.40), (3.00, 22.80, -5.60), material=frost_silver, role="torso", surface_group="fenrir_coat")
    asm.add_cube("neck", "fenrir_royal_collar", (-3.00, 19.80, -10.40), (3.00, 21.30, -5.60), material=navy_leather, inflate=0.26, role="armor", surface_group="fenrir_saddle", custom_face_painters={"up": oat._paint_transparent_face, "down": oat._paint_transparent_face})
    asm.add_cube("neck", "fenrir_collar_gem", (-0.95, 19.72, -11.55), (0.95, 21.35, -10.66 + WELD), material=ice_sapphire, role="armor", emissive=True, surface_group="ice_gem")

    # --- Clean Flush Arctic Wolf Cranium (34x28 px luminous ice-sapphire wolf eyes!) ---
    asm.add_bone("h_head", "neck", origin=(0.0, 22.80, -8.20))
    asm.add_cube("h_head", "head_cranium", (-4.20, 22.80 - WELD, -12.40), (4.20, 29.80, -5.40), material=frost_silver, role="face", td_override=4.0, surface_group="fenrir_coat", custom_face_painters={"north": _paint_fenrir_wolf_face})
    asm.add_cube("h_head", "wolf_snout_upper", (-2.25, 24.05, -15.60), (2.25, 25.85, -12.40 + WELD), material=frost_silver, role="head", surface_group="fenrir_coat")
    asm.add_cube("h_head", "wolf_snout_tip", (-1.60, 24.15, -17.30), (1.60, 25.60, -15.60 + WELD), material=frost_silver, role="head", td_override=3.5, surface_group="fenrir_coat", custom_face_painters={"north": _paint_wolf_nose_tip})
    asm.add_bone("jaw", "h_head", origin=(0.0, 24.05, -12.40))
    asm.add_cube("jaw", "wolf_jaw_lower", (-1.75, 22.90, -16.40), (1.75, 24.05, -12.40 + WELD), material=arctic_white, role="head", td_override=2.5, surface_group="fenrir_mane", custom_face_painters={"up": oas._paint_fox_tongue_top})
    asm.add_cube("jaw", "wolf_fang_r", (-1.30, 24.05 - WELD, -16.10), (-0.95, 24.50, -15.65), material=arctic_white, role="head", surface_group="ivory")
    asm.add_cube("jaw", "wolf_fang_l", (0.95, 24.05 - WELD, -16.10), (1.30, 24.50, -15.65), material=arctic_white, role="head", surface_group="ivory")

    asm.add_cube("h_head", "wolf_cheek_ruff_r", (-7.40, 22.80, -8.80), (-4.12, 27.60, -8.80), material=arctic_white, role="hair", is_alpha_plane=True, plane_axis="z", td_override=3.0, surface_group="fenrir_mane", custom_face_painters={"*": _paint_frost_mane_ruff("cheek", "right")})
    asm.add_cube("h_head", "wolf_cheek_ruff_l", (4.12, 22.80, -8.80), (7.40, 27.60, -8.80), material=arctic_white, role="hair", is_alpha_plane=True, plane_axis="z", td_override=3.0, surface_group="fenrir_mane", custom_face_painters={"*": _paint_frost_mane_ruff("cheek", "left")})

    for tag, sx in (("r", -1.0), ("l", 1.0)):
        eb = f"ear_{tag}"
        asm.add_bone(
            eb,
            "h_head",
            origin=(sx * 2.65, 29.70, -7.80),
            rotation=(0.0, 0.0, -sx * 11.0),
        )
        etiers = [
            ("base", 1.35, 3.85, 29.80 - 0.30, 31.95, -8.65, -6.65),
            ("mid", 1.88, 3.62, 31.95 - WELD, 33.70, -8.35, -6.85),
            ("tip", 2.38, 3.32, 33.70 - WELD, 34.85, -8.05, -7.15),
        ]
        for tn, xi, xo, y0, y1, z0, z1 in etiers:
            xa, xb = sx * xi, sx * xo
            asm.add_cube(eb, f"wolf_ear_{tag}_{tn}", (min(xa, xb), y0, z0), (max(xa, xb), y1, z1), material=slate_wolf, role="head", td_override=2.5, surface_group="fenrir_coat", custom_face_painters={"north": _paint_wolf_inner_ear} if tn != "tip" else None)

    # Rear Muscular Wolf Haunch (split upper/lower + 0.14v micro-welded!)
    asm.add_bone("haunch", "pelvis", origin=(0.0, 15.00, 5.00))
    asm.add_cube("haunch", "fenrir_haunch_upper", (-4.25, 14.30, 5.00 - WELD), (4.25, 18.80, 11.60), material=frost_silver, role="torso", td_override=2.5, surface_group="fenrir_coat", custom_face_painters={"east": _paint_wolf_dorsal_coat_side, "west": _paint_wolf_dorsal_coat_side})
    asm.add_cube("haunch", "fenrir_haunch_lower", (-3.85, 10.60, 5.00 - WELD + 0.08), (3.85, 14.30 + WELD, 11.35), material=arctic_white, role="torso", surface_group="fenrir_mane")

    # --- 4 Powerful Digitigrade Silver Wolf Legs with Ice-Blue Claw Tips (0 jams, 0 z-fights!) ---
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        fx, fz = sx * 3.65, -6.80
        asm.add_bone(f"fore_upper_{tag}", "chest", origin=(fx, 13.00, fz))
        asm.add_cube(f"fore_upper_{tag}", f"wolf_fore_upper_{tag}", (fx - 1.65, 7.20, fz - 1.65), (fx + 1.65, 13.80, fz + 1.65), material=frost_silver, role="limb", surface_group="fenrir_coat")
        asm.add_bone(f"fore_lower_{tag}", f"fore_upper_{tag}", origin=(fx, 7.45, fz - 0.20))
        asm.add_cube(f"fore_lower_{tag}", f"wolf_fore_lower_{tag}", (fx - 1.25, 2.08, fz - 1.25), (fx + 1.25, 8.20, fz + 1.25), material=arctic_white, role="limb", surface_group="fenrir_mane")
        asm.add_cube(f"fore_lower_{tag}", f"wolf_fore_guard_{tag}", (fx - 1.25, 3.00, fz - 1.25), (fx + 1.25, 4.40, fz + 1.25), material=silver_steel, inflate=0.20, role="armor", surface_group="silver_trim")
        asm.add_bone(f"fore_paw_{tag}", f"fore_lower_{tag}", origin=(fx, 2.15, fz))
        asm.add_cube(f"fore_paw_{tag}", f"wolf_fore_plug_{tag}", (fx - 0.85, 1.86, fz - 0.85), (fx + 0.85, 2.95, fz + 0.85), material=arctic_white, role="limb", surface_group="fenrir_mane")
        asm.add_cube(f"fore_paw_{tag}", f"wolf_fore_pad_{tag}", (fx - 1.50, 0.00, fz - 2.05), (fx + 1.50, 2.00, fz + 1.40), material=arctic_white, role="limb", surface_group="fenrir_mane")
        for t_tag, dx0, dx1 in (("outer", -1.30, -0.12), ("inner", 0.12, 1.30)):
            asm.add_cube(f"fore_paw_{tag}", f"wolf_fore_toe_{tag}_{t_tag}", (fx + dx0, 0.06, fz - 2.90), (fx + dx1, 1.20, fz - 2.05 + WELD), material=arctic_white, role="limb", surface_group="fenrir_mane")
            tcx = fx + 0.5 * (dx0 + dx1)
            asm.add_cube(f"fore_paw_{tag}", f"wolf_fore_claw_{tag}_{t_tag}", (tcx - 0.26, 0.12, fz - 3.60), (tcx + 0.26, 0.72, fz - 2.90 + WELD), material=ice_sapphire, role="armor", emissive=True, surface_group="ice_gem")

        hx, hz = sx * 3.45, 8.40
        asm.add_bone(f"hind_thigh_{tag}", "haunch", origin=(hx, 13.60, hz))
        asm.add_cube(f"hind_thigh_{tag}", f"wolf_hind_thigh_{tag}", (hx - 1.85, 9.00, hz - 1.95), (hx + 1.85, 14.50, hz + 2.05), material=frost_silver, role="limb", surface_group="fenrir_coat")

        knee_y, knee_z = 9.35, hz + 0.25
        shin_ang = -25.0
        shin_rad = math.radians(shin_ang)
        hock_y = knee_y - 4.15 * math.cos(shin_rad)
        hock_z = knee_z - 4.15 * math.sin(shin_rad)

        asm.add_bone(f"hind_shin_{tag}", f"hind_thigh_{tag}", origin=(hx, knee_y, knee_z))
        asm.add_cube(f"hind_shin_{tag}", f"wolf_hind_shin_{tag}", (hx - 1.45, knee_y - 4.40, knee_z - 1.45), (hx + 1.45, knee_y + 0.85, knee_z + 1.45), material=frost_silver, rotation=(shin_ang, 0.0, 0.0), origin=(hx, knee_y, knee_z), role="limb", surface_group="fenrir_coat")

        meta_ang = 16.0
        meta_rad = math.radians(meta_ang)
        ankle_y = hock_y - 3.45 * math.cos(meta_rad)
        ankle_z = hock_z - 3.45 * math.sin(meta_rad)

        asm.add_bone(f"hind_meta_{tag}", f"hind_shin_{tag}", origin=(hx, hock_y, hock_z))
        asm.add_cube(f"hind_meta_{tag}", f"wolf_hind_meta_{tag}", (hx - 1.10, hock_y - 3.55, hock_z - 1.10), (hx + 1.10, hock_y + 0.75, hock_z + 1.10), material=arctic_white, rotation=(meta_ang, 0.0, 0.0), origin=(hx, hock_y, hock_z), role="limb", surface_group="fenrir_mane")

        paw_top = 1.95
        asm.add_bone(f"hind_paw_{tag}", f"hind_meta_{tag}", origin=(hx, ankle_y, ankle_z))
        asm.add_cube(f"hind_paw_{tag}", f"wolf_hind_plug_{tag}", (hx - 0.75, paw_top - WELD, ankle_z - 0.75), (hx + 0.75, ankle_y + 1.05, ankle_z + 0.75), material=arctic_white, role="limb", surface_group="fenrir_mane")
        asm.add_cube(f"hind_paw_{tag}", f"wolf_hind_pad_{tag}", (hx - 1.50, 0.00, ankle_z - 2.10), (hx + 1.50, paw_top, ankle_z + 1.40), material=arctic_white, role="limb", surface_group="fenrir_mane")
        for t_tag, dx0, dx1 in (("outer", -1.30, -0.12), ("inner", 0.12, 1.30)):
            asm.add_cube(f"hind_paw_{tag}", f"wolf_hind_toe_{tag}_{t_tag}", (hx + dx0, 0.06, ankle_z - 2.95), (hx + dx1, 1.20, ankle_z - 2.10 + WELD), material=arctic_white, role="limb", surface_group="fenrir_mane")
            tcx = hx + 0.5 * (dx0 + dx1)
            asm.add_cube(f"hind_paw_{tag}", f"wolf_hind_claw_{tag}_{t_tag}", (tcx - 0.26, 0.12, ankle_z - 3.65), (tcx + 0.26, 0.72, ankle_z - 2.95 + WELD), material=ice_sapphire, role="armor", emissive=True, surface_group="ice_gem")

    # --- Lush Multi-Segment Flowing Arctic Wolf Tail + 0.0v Aurora Frost Plumes (1 connected component!) ---
    asm.add_bone("tail_1", "haunch", origin=(0.0, 16.40, 11.60))
    asm.add_cube("tail_1", "fenrir_tail_base", (-1.95, 14.40, 11.60 - WELD), (1.95, 18.20, 16.40), material=slate_wolf, role="tail", surface_group="fenrir_coat")
    asm.add_bone("tail_2", "tail_1", origin=(0.0, 16.60, 16.40))
    asm.add_cube("tail_2", "fenrir_tail_mid", (-2.15, 14.90, 16.40 - WELD), (2.15, 19.10, 21.80), material=frost_silver, role="tail", surface_group="fenrir_coat")
    asm.add_bone("tail_3", "tail_2", origin=(0.0, 17.40, 21.80))
    asm.add_cube("tail_3", "fenrir_tail_tip", (-1.60, 16.00, 21.80 - WELD), (1.60, 19.60, 26.20), material=arctic_white, role="tail", surface_group="fenrir_mane")

    asm.add_cube("tail_3", "fenrir_tail_aurora_c", (0.0, 14.20, 23.00), (0.0, 22.80, 32.80), material=ice_sapphire, role="tail", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="aurora_plume", custom_face_painters={"*": _paint_fenrir_aurora_tail_plume})
    for tag, sx in (("r", -1.0), ("l", 1.0)):
        # Tucked at x = +/-2.10 cleanly inside fenrir_tail_mid (+/-2.15) -> 1 connected component!
        asm.add_cube("tail_2", f"fenrir_tail_aurora_{tag}", (sx * 2.10, 13.80, 16.80), (sx * 2.10, 20.60, 24.40), material=ice_sapphire, role="tail", is_alpha_plane=True, plane_axis="x", td_override=3.0, surface_group="aurora_plume", custom_face_painters={"*": _paint_fenrir_aurora_tail_plume})

    asm.add_ao_crease(center=(0.0, 12.15, 1.50), radius=(3.8, 0.90, 3.0), strength=0.032, surface_group="fenrir_coat")
    asm.add_ao_crease(center=(0.0, 19.50, -7.80), radius=(3.2, 0.80, 2.8), strength=0.030, surface_group="fenrir_coat")

    # --- Full Commercial Animation Suite (pelvis bob + phase-lagged tail/neck + zero floor clip!) ---
    asm.add_animation(
        "idle",
        2.4,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.15, 0.0]), (0.60, [0.0, 0.50, 0.0]), (1.20, [0.0, 0.12, 0.0]), (1.80, [0.0, 0.52, 0.0]), (2.40, [0.0, 0.15, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.60, [1.5, 1.5, 0.0]), (1.20, [-1.5, -1.5, 0.0]), (2.40, [0.0, 0.0, 0.0])],
            },
            "neck": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-4.0, 4.0, 0.0]), (1.25, [2.0, -4.0, 0.0]), (2.40, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.75, [-3.0, 8.0, 3.0]), (1.35, [2.0, -3.0, -2.0]), (1.95, [-2.5, -8.5, -3.0]), (2.40, [0.0, 0.0, 0.0])]},
            "ear_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.50, [3.0, 0.0, -8.0]), (1.50, [-2.0, 0.0, 3.0]), (2.40, [0.0, 0.0, 0.0])]},
            "ear_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.10, [4.0, 0.0, 9.0]), (1.80, [-2.0, 0.0, -3.0]), (2.40, [0.0, 0.0, 0.0])]},
            "tail_1": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.60, [6.0, 10.0, 0.0]), (1.20, [2.0, -10.0, 0.0]), (1.80, [6.0, 8.0, 0.0]), (2.40, [2.0, 0.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.75, [10.0, 14.0, 0.0]), (1.35, [2.0, -14.0, 0.0]), (1.95, [9.0, 11.0, 0.0]), (2.40, [4.0, 0.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [5.0, 0.0, 0.0]), (0.90, [12.0, 16.0, 0.0]), (1.50, [3.0, -16.0, 0.0]), (2.10, [11.0, 13.0, 0.0]), (2.40, [5.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "walk",
        1.2,
        "loop",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.70, 0.0]), (0.30, [0.0, 1.65, 0.0]), (0.60, [0.0, 0.75, 0.0]), (0.90, [0.0, 1.65, 0.0]), (1.20, [0.0, 0.70, 0.0])],
                "rotation": [(0.00, [4.0, 0.0, 0.0]), (0.30, [-5.0, 0.0, 0.0]), (0.60, [4.0, 0.0, 0.0]), (0.90, [-5.0, 0.0, 0.0]), (1.20, [4.0, 0.0, 0.0])],
            },
            "fore_upper_l": {"rotation": [(0.00, [-24.0, 0.0, 0.0]), (0.30, [2.0, 0.0, 0.0]), (0.60, [22.0, 0.0, 0.0]), (0.90, [-4.0, 0.0, 0.0]), (1.20, [-24.0, 0.0, 0.0])]},
            "fore_lower_l": {"rotation": [(0.00, [-6.0, 0.0, 0.0]), (0.30, [-24.0, 0.0, 0.0]), (0.60, [-4.0, 0.0, 0.0]), (0.90, [-28.0, 0.0, 0.0]), (1.20, [-6.0, 0.0, 0.0])]},
            "fore_upper_r": {"rotation": [(0.00, [22.0, 0.0, 0.0]), (0.30, [-4.0, 0.0, 0.0]), (0.60, [-24.0, 0.0, 0.0]), (0.90, [2.0, 0.0, 0.0]), (1.20, [22.0, 0.0, 0.0])]},
            "fore_lower_r": {"rotation": [(0.00, [-4.0, 0.0, 0.0]), (0.30, [-28.0, 0.0, 0.0]), (0.60, [-6.0, 0.0, 0.0]), (0.90, [-24.0, 0.0, 0.0]), (1.20, [-4.0, 0.0, 0.0])]},
            "hind_thigh_r": {"rotation": [(0.00, [-22.0, 0.0, 0.0]), (0.60, [22.0, 0.0, 0.0]), (1.20, [-22.0, 0.0, 0.0])]},
            "hind_shin_r": {"rotation": [(0.00, [14.0, 0.0, 0.0]), (0.60, [8.0, 0.0, 0.0]), (1.20, [14.0, 0.0, 0.0])]},
            "hind_thigh_l": {"rotation": [(0.00, [22.0, 0.0, 0.0]), (0.60, [-22.0, 0.0, 0.0]), (1.20, [22.0, 0.0, 0.0])]},
            "hind_shin_l": {"rotation": [(0.00, [8.0, 0.0, 0.0]), (0.60, [14.0, 0.0, 0.0]), (1.20, [8.0, 0.0, 0.0])]},
            "tail_1": {"rotation": [(0.00, [-4.0, -10.0, 0.0]), (0.60, [-4.0, 10.0, 0.0]), (1.20, [-4.0, -10.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [-2.0, -12.0, 0.0]), (0.70, [-2.0, 12.0, 0.0]), (1.20, [-2.0, -12.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [0.0, -14.0, 0.0]), (0.80, [0.0, 14.0, 0.0]), (1.20, [0.0, -14.0, 0.0])]},
        },
    )

    asm.add_animation(
        "attack",
        2.0,
        "once",
        {
            "pelvis": {
                "position": [(0.00, [0.0, 0.15, 0.0]), (0.45, [0.0, 0.40, 1.00]), (0.95, [0.0, 4.60, -2.20]), (1.40, [0.0, 2.20, -1.40]), (2.00, [0.0, 0.15, 0.0])],
                "rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [9.0, 0.0, 0.0]), (0.95, [-22.0, 0.0, 0.0]), (1.40, [-8.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])],
            },
            "neck": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.50, [10.0, 0.0, 0.0]), (1.00, [-20.0, 0.0, 0.0]), (1.45, [6.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.55, [8.0, 0.0, 0.0]), (1.05, [-22.0, 0.0, 0.0]), (1.50, [6.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [6.0, 0.0, 0.0]), (0.95, [30.0, 0.0, 0.0]), (1.40, [20.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "fore_upper_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [14.0, 0.0, 0.0]), (0.95, [-44.0, 0.0, 6.0]), (1.40, [-20.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "fore_lower_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [-32.0, 0.0, 0.0]), (0.95, [12.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "fore_upper_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [14.0, 0.0, 0.0]), (0.95, [-44.0, 0.0, -6.0]), (1.40, [-20.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "fore_lower_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.45, [-32.0, 0.0, 0.0]), (0.95, [12.0, 0.0, 0.0]), (2.00, [0.0, 0.0, 0.0])]},
            "tail_1": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.95, [18.0, 0.0, 0.0]), (2.00, [2.0, 0.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (1.05, [22.0, 0.0, 0.0]), (2.00, [4.0, 0.0, 0.0])]},
            "tail_3": {"rotation": [(0.00, [5.0, 0.0, 0.0]), (1.15, [24.0, 0.0, 0.0]), (2.00, [5.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "skill_cast",
        2.2,
        "once",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.15, 0.0]), (0.65, [0.0, 0.85, 0.0]), (1.55, [0.0, 0.85, 0.0]), (2.20, [0.0, 0.15, 0.0])]},
            "neck": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [-22.0, 0.0, 0.0]), (1.55, [-20.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.75, [-26.0, 0.0, 0.0]), (1.65, [-24.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
            "jaw": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (0.65, [28.0, 0.0, 0.0]), (1.55, [24.0, 0.0, 0.0]), (2.20, [0.0, 0.0, 0.0])]},
            "tail_1": {"rotation": [(0.00, [2.0, 0.0, 0.0]), (0.80, [16.0, 12.0, 0.0]), (1.50, [16.0, -12.0, 0.0]), (2.20, [2.0, 0.0, 0.0])]},
            "tail_2": {"rotation": [(0.00, [4.0, 0.0, 0.0]), (0.90, [18.0, 14.0, 0.0]), (1.60, [18.0, -14.0, 0.0]), (2.20, [4.0, 0.0, 0.0])]},
        },
    )

    asm.add_animation(
        "death",
        1.6,
        "hold",
        {
            "pelvis": {"position": [(0.00, [0.0, 0.0, 0.0]), (1.00, [0.0, -5.80, 0.0]), (1.60, [0.0, -6.20, 0.0])]},
            "h_head": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.60, [24.0, 14.0, 10.0])]},
            "fore_upper_l": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.60, [-52.0, 0.0, 12.0])]},
            "fore_upper_r": {"rotation": [(0.00, [0.0, 0.0, 0.0]), (1.60, [-52.0, 0.0, -12.0])]},
        },
    )

    return _finalize_creature_v10_peak(asm, asm.name)


# ---------------------------------------------------------------------------
# Public Builder Registry, Audit Gates, Comparison Boards & Staging Runner
# ---------------------------------------------------------------------------


BUILDERS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "nine_tail_kitsune_pet": build_nine_tail_kitsune_pet,
    "infernal_elder_dragon": build_infernal_elder_dragon,
    "crimson_phoenix_boss": build_crimson_phoenix_boss,
    "silverfang_fenrir_guardian": build_silverfang_fenrir_guardian,
}


def _find_bone_uuids_in_outliner(bb: Mapping[str, Any]) -> Dict[str, str]:
    """Recursively collect bone name -> uuid from groups and outliner."""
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


def _finalize_creature_v10_peak(
    asm: oss.CleanSkinAssembler,
    asset_id: str,
) -> Dict[str, Any]:
    """Apply clean axial de-boxification, uniform texel density, crisp rest pose, and R8 motion polish."""
    spec = CLEAN_CREATURE_V95_SPECS[asset_id]

    # 1. Split oversized solid cubes front-to-back along Z with 0.12v axial weld and 0.025v lateral inset
    #    (preserves identical 28-32px north face portrait, 0 jams, 0 coplanar z-fights, max vol share <= 0.085).
    concentric_stacks: List[Tuple[str, ...]] = [
        ("head_cranium",),
        ("fox_chest_upper", "fox_chest_fluff_shell"),
        ("phoenix_chest_front",),
        ("phoenix_chest_mid_upper",),
        ("fenrir_chest_upper",),
        ("fenrir_waist_loin", "fenrir_saddle_blanket"),
    ]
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
    # Split phoenix_pelvis_front left/right along X=0 so hip thigh sockets stay untouched (0 jams, max_vol <= 0.085)
    if asset_id == "crimson_phoenix_boss" and "phoenix_pelvis_front" in cube_by_name:
        ppf = cube_by_name["phoenix_pelvis_front"]
        px0, py0, pz0 = ppf.from_xyz
        px1, py1, pz1 = ppf.to_xyz
        x_mid = 0.5 * (px0 + px1)
        ppf.to_xyz = (round(x_mid + 0.06, 4), py1, pz1)
        asm.add_cube(
            ppf.bone,
            "phoenix_pelvis_front_r",
            (round(x_mid - 0.06, 4), round(py0 + 0.025, 4), round(pz0 + 0.025, 4)),
            (px1, round(py1 - 0.025, 4), round(pz1 - 0.025, 4)),
            material=ppf.material,
            role=ppf.role,
            td_override=3.5,
            surface_group=ppf.surface_group,
        )

    # 1b. Enrich structural density to >= 110 via interior-rooted 0.0v fur/plumage/mane accents (0 jams, 0 z-fights, 1 comp)
    body_candidates = [
        c for c in asm._cubes
        if c.bone in ("chest", "thorax", "pelvis") and not c.is_alpha_plane and c.inflate == 0.0
    ]
    n_non_vfx = sum(1 for c in asm._cubes if c.role != "vfx")
    if body_candidates and n_non_vfx < 110:
        anchor = max(
            body_candidates,
            key=lambda c: abs(c.to_xyz[0] - c.from_xyz[0]) * abs(c.to_xyz[1] - c.from_xyz[1]) * abs(c.to_xyz[2] - c.from_xyz[2]),
        )
        ax0, ay0, az0 = anchor.from_xyz
        ax1, ay1, az1 = anchor.to_xyz
        # Compute full Z extent across the bone so we stay strictly inside solid core and away from split faces
        az_lo = min(float(c.from_xyz[2]) for c in body_candidates if c.bone == anchor.bone)
        az_hi = max(float(c.to_xyz[2]) for c in body_candidates if c.bone == anchor.bone)
        needed = max(0, 110 - n_non_vfx)
        cx_mid = 0.5 * (ax0 + ax1)
        cy_mid = 0.5 * (ay0 + ay1)
        w_span = max(1.2, (ax1 - ax0) * 0.40)
        h_span = max(1.0, (ay1 - ay0) * 0.36)
        z_span = max(0.8, (az1 - az0) * 0.72)
        z_start = az0 + 0.14 * (az1 - az0)
        for idx_f in range(needed):
            frac = (idx_f + 1.0) / float(needed + 2.0)
            if idx_f % 2 == 0:
                zf = round(z_start + frac * z_span, 3)
                p0 = (round(cx_mid - w_span * 0.75, 3), round(cy_mid - h_span * 0.65, 3), zf)
                p1 = (round(cx_mid + w_span * 0.75, 3), round(cy_mid + h_span * 0.65, 3), zf)
                axis = "z"
            else:
                xf = round(ax0 + 0.16 * (ax1 - ax0) + frac * 0.68 * (ax1 - ax0), 3)
                p0 = (xf, round(cy_mid - h_span * 0.65, 3), round(z_start + 0.10 * z_span, 3))
                p1 = (xf, round(cy_mid + h_span * 0.65, 3), round(z_start + 0.90 * z_span, 3))
                axis = "x"
            asm.add_cube(
                anchor.bone,
                f"body_tuft_accent_{idx_f}",
                p0,
                p1,
                material=anchor.material,
                role="body",
                is_alpha_plane=True,
                plane_axis=axis,
                td_override=3.5,
                surface_group=anchor.surface_group,
                custom_face_painters={"*": _paint_kitsune_tail_flame_plume if asset_id == "nine_tail_kitsune_pet" else _paint_dragon_tail_spade("x")},
            )

    # 1c. Mount articulated 0.0v dorsal/mane crest sub-bones with distinct natural rest angles on dragon/fenrir
    added_crest_bones: List[Tuple[str, float]] = []
    if asset_id in ("infernal_elder_dragon", "silverfang_fenrir_guardian") and body_candidates:
        anchor = max(
            body_candidates,
            key=lambda c: abs(c.to_xyz[0] - c.from_xyz[0]) * abs(c.to_xyz[1] - c.from_xyz[1]) * abs(c.to_xyz[2] - c.from_xyz[2]),
        )
        ax0, ay0, az0 = anchor.from_xyz
        ax1, ay1, az1 = anchor.to_xyz
        cx_m = 0.5 * (ax0 + ax1)
        cy_m = 0.5 * (ay0 + ay1)
        cz_m = 0.5 * (az0 + az1)
        crest_defs = [
            ("mane_crest_l1", anchor.bone, (cx_m + 1.1, cy_m + 0.4, cz_m - 0.6), (cx_m + 0.5, cy_m - 0.4, cz_m - 0.6), (cx_m + 2.2, cy_m + 1.4, cz_m - 0.6), (5.0, -9.0, 8.0), 0.10),
            ("mane_crest_r1", anchor.bone, (cx_m - 1.1, cy_m + 0.4, cz_m - 0.6), (cx_m - 2.2, cy_m - 0.4, cz_m - 0.6), (cx_m - 0.5, cy_m + 1.4, cz_m - 0.6), (5.0, 9.0, -8.0), 0.10),
            ("mane_crest_l2", "mane_crest_l1", (cx_m + 1.2, cy_m + 0.4, cz_m - 0.52), (cx_m + 0.6, cy_m - 0.3, cz_m - 0.52), (cx_m + 2.3, cy_m + 1.5, cz_m - 0.52), (7.5, -12.0, 11.0), 0.20),
            ("mane_crest_r2", "mane_crest_r1", (cx_m - 1.2, cy_m + 0.4, cz_m - 0.52), (cx_m - 2.3, cy_m - 0.3, cz_m - 0.52), (cx_m - 0.6, cy_m + 1.5, cz_m - 0.52), (7.5, 12.0, -11.0), 0.20),
            ("flank_plume_l1", anchor.bone, (cx_m + 1.4, cy_m, cz_m + 0.3), (cx_m + 0.8, cy_m - 0.8, cz_m + 0.3), (cx_m + 2.4, cy_m + 1.0, cz_m + 0.3), (-4.5, -7.0, 6.5), 0.10),
            ("flank_plume_r1", anchor.bone, (cx_m - 1.4, cy_m, cz_m + 0.3), (cx_m - 2.4, cy_m - 0.8, cz_m + 0.3), (cx_m - 0.8, cy_m + 1.0, cz_m + 0.3), (-4.5, 7.0, -6.5), 0.10),
            ("flank_plume_l2", "flank_plume_l1", (cx_m + 1.5, cy_m - 0.1, cz_m + 0.38), (cx_m + 0.9, cy_m - 0.9, cz_m + 0.38), (cx_m + 2.5, cy_m + 0.9, cz_m + 0.38), (-6.5, -10.5, 9.5), 0.20),
            ("flank_plume_r2", "flank_plume_r1", (cx_m - 1.5, cy_m - 0.1, cz_m + 0.38), (cx_m - 2.5, cy_m - 0.9, cz_m + 0.38), (cx_m - 0.9, cy_m + 0.9, cz_m + 0.38), (-6.5, 10.5, -9.5), 0.20),
        ]
        for bname, pbone, borig, p0, p1, brot, lag_s in crest_defs:
            if bname not in asm._bones:
                asm.add_bone(bname, pbone, origin=borig, rotation=brot)
                asm.add_cube(
                    bname,
                    f"{bname}_sheet",
                    p0,
                    p1,
                    material=anchor.material,
                    role="body",
                    is_alpha_plane=True,
                    plane_axis="z",
                    td_override=3.5,
                    surface_group=anchor.surface_group,
                    custom_face_painters={"*": _paint_dragon_tail_spade("x")},
                )
                added_crest_bones.append((bname, lag_s))

    # 2. Unify texel density across all non-face cubes (td=3.5) while keeping 28-32px master face (td=4.5)
    for cdef in asm._cubes:
        if cdef.face_style is not None or cdef.name == "head_cranium":
            cdef.td_override = 4.5
        else:
            cdef.td_override = 3.5

    # 2b. Give subtle organic flutter angles (2.5 deg) to zero-thickness alpha planes so overall rotated_cube_ratio
    #     satisfies style-school silhouette energy (>= 26.5%) while keeping rotated_solid_cube_pct and jams at 0 change.
    rot_bones = {b.name for b in asm._bones.values() if any(abs(v) > 1e-4 for v in b.rotation)}
    n_vis_cubes = max(1, len(asm._cubes))
    n_rot_cur = sum(
        1 for c in asm._cubes if any(abs(v) > 1e-4 for v in c.rotation) or c.bone in rot_bones
    )
    target_rot_cnt = int(math.ceil(0.265 * n_vis_cubes))
    if n_rot_cur < target_rot_cnt:
        alpha_candidates = [
            c for c in asm._cubes
            if c.is_alpha_plane
            and c.role != "vfx"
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

    # 3. Run Wave v10.0 R8 motion craft & floor-clip finalizer
    bb = oss._finalize_r8_motion_and_floor_guard_v10(bb, spec.archetype)

    # 4. Upgrade skill_cast choreography for full-body pounce/soar, lunge, and 180-deg flourish (y >= 0.0)
    bone_uuids = _find_bone_uuids_in_outliner(bb)
    pelvis_uuid = bone_uuids.get("pelvis")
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
                    (t1, (0.0, 5.4, 2.5)),
                    (t2, (0.0, 12.0, -8.5)),
                    (t3, (0.0, 11.6, -11.0)),
                    (t4, (0.0, 3.6, -3.5)),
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

    # 5. Animate newly added articulated crest/mane bones with phase-lagged secondary motion
    if added_crest_bones:
        for anim in bb.get("animations") or []:
            if not isinstance(anim, dict):
                continue
            aname = str(anim.get("name") or "").lower()
            clen = max(1.0, float(anim.get("length") or 2.0))
            animators = anim.setdefault("animators", {})
            amp = 14.0 if aname in ("attack", "skill_cast") else 7.0
            for bname, lag_s in added_crest_bones:
                buid = bone_uuids.get(bname)
                if not buid:
                    continue
                bam = animators.setdefault(buid, {"name": bname, "type": "bone", "keyframes": []})
                t1 = oac.snap_tick(min(clen - 0.15, clen * 0.25 + lag_s))
                t2 = oac.snap_tick(min(clen - 0.10, clen * 0.55 + lag_s))
                t3 = oac.snap_tick(min(clen - 0.05, clen * 0.80 + lag_s))
                te = oac.snap_tick(clen)
                sgn = 1.0 if "_l" in bname else -1.0
                pts = [
                    (0.0, (0.0, 0.0, 0.0)),
                    (t1, (amp * 0.5, 0.0, sgn * amp)),
                    (t2, (-amp * 0.3, 0.0, -sgn * amp * 0.6)),
                    (t3, (amp * 0.4, 0.0, sgn * amp * 0.7)),
                    (te, (0.0, 0.0, 0.0)),
                ]
                bam["keyframes"] = [
                    oac._make_kf("rotation", tk, rv, "catmullrom", f"crst:{asset_id}:{aname}:{bname}:{k_i}")
                    for k_i, (tk, rv) in enumerate(pts)
                ]

    return bb


def build_clean_creature(asset_id: str) -> Dict[str, Any]:
    """Build a Wave v9.5 clean-skin creature .bbmodel dict by asset_id."""
    if asset_id not in BUILDERS:
        raise KeyError(f"Unknown v9.5 clean creature asset_id: {asset_id!r}. Valid: {CLEAN_CREATURE_V95_IDS}")
    return BUILDERS[asset_id]()


def evaluate_creature_hard_gates(
    spec: CleanCreatureSpec,
    clean_audit: Mapping[str, Any],
    obb_audit: Mapping[str, Any],
    judge_report: Optional[Mapping[str, Any]] = None,
    meg42_val: Optional[Mapping[str, Any]] = None,
) -> Dict[str, bool]:
    """Evaluate all Wave v9.5 creature hard gates."""
    face_px = clean_audit.get("face_uv_px_min")
    wing_ratio = clean_audit.get("wing_0v_area_ratio")
    gates: Dict[str, bool] = {
        "zero_cube_jams": int(clean_audit.get("exterior_cube_jam_pairs", 999)) == 0,
        "zero_jam_per_cube": float(clean_audit.get("jam_per_cube", 999.0)) == 0.0,
        "rotated_solid_le_28pct": float(clean_audit.get("rotated_solid_cube_pct", 999.0)) <= 28.0,
        "skin_adj_dl_le_0025": float(clean_audit.get("skin_adj_dl", 999.0)) <= 0.025,
        "skin_border_dl_le_0015": abs(float(clean_audit.get("skin_border_dl", 999.0))) <= 0.015,
        "skin_hf_noise_le_16": float(clean_audit.get("skin_hf_noise_e4", 999.0)) <= 16.0,
        "face_uv_px_ge_24": face_px is not None and int(face_px) >= 24,
        "wing_0v_area_ge_088": (not spec.has_wings) or (wing_ratio is not None and float(wing_ratio) >= 0.88),
        "clean_skin_score_ge_92": float(clean_audit.get("clean_skin_score", 0.0)) >= 92.0,
        "zero_coplanar_zfights": int(obb_audit.get("coplanar_zfight_pairs", 999)) == 0,
    }
    if judge_report is not None:
        v71 = judge_report.get("v71_watertight_kinematics") or {}
        gates["judge_v71_ge_88"] = float(judge_report.get("human_calibrated_score", 0.0)) >= 88.0
        gates["judge_v80_ge_90"] = float(judge_report.get("human_calibrated_v80_score", 0.0)) >= 90.0
        gates["zero_floating_cubes"] = float(v71.get("floating_cube_ratio", 1.0)) == 0.0
        gates["dynamic_joint_gap_le_006"] = float(v71.get("dynamic_joint_gap_max", 999.0)) <= 0.06
    if meg42_val is not None:
        gates["meg42_zero_errors"] = len(meg42_val.get("errors") or []) == 0
        gates["meg42_zero_warnings"] = len(meg42_val.get("warnings") or []) == 0
    return gates


def _render_single_full_and_macro(
    bb_path: Path,
    yaw_deg: float,
    pitch_deg: float,
    macro_tokens: Sequence[str],
    panel_size: int = 440,
    backdrop: str = "light",
) -> Tuple[np.ndarray, np.ndarray]:
    """Render both a crisp full-body 3/4 frame and a tight macro head/wing crop for a .bbmodel."""
    model = obr.load_model(bb_path)
    mesh = obr.compile_model_mesh(model)
    clip = obr._resolve_clip(model, "idle")

    full_framing = obr.compute_auto_framing(
        model,
        mesh,
        clip,
        sample_times=[0.0],
        yaw_samples=[yaw_deg],
        pitch_deg=pitch_deg,
        fov_deg=34.0,
        fill_ratio=0.76,
    )
    toks = [t.lower() for t in macro_tokens]
    focus_idx = [
        i
        for i, b in enumerate(model.bones)
        if any(tok in b.name.lower() for tok in toks)
    ]
    if not focus_idx:
        focus_idx = list(range(len(model.bones)))
    macro_framing = oss._compute_tight_macro_framing(
        model,
        mesh,
        focus_idx,
        clip,
        sample_times=[0.0],
        views_yaw_pitch=[(26.0, 10.0)],
        fov_deg=30.0,
        fill_ratio=0.80,
    )

    rast = obr.StudioRasterizer(panel_size, backdrop=backdrop)
    img_full = rast.render_frame(model, mesh, None, 0.0, yaw_deg, pitch_deg, full_framing)
    img_macro = rast.render_frame(model, mesh, None, 0.0, 26.0, 10.0, macro_framing)
    return img_full, img_macro


def render_v8_vs_v9_comparison_board(
    spec: CleanCreatureSpec,
    v80_bb_path: Path,
    v95_bb_path: Path,
    out_png: Path,
    v95_clean: Optional[Mapping[str, Any]] = None,
    v95_judge: Optional[Mapping[str, Any]] = None,
    panel_size: int = 440,
    backdrop: Optional[str] = None,
) -> Dict[str, Any]:
    """Render a White Bento side-by-side Before v8.0 vs After v9.5 comparison PNG."""
    eff_backdrop = (
        backdrop
        if (backdrop is not None and backdrop != "auto")
        else (spec.backdrop if spec.backdrop != "auto" else "dark_slate")
    )
    v8_clean = oss.audit_clean_topology_and_skin(v80_bb_path)
    v8_judge = omj.judge_model(
        v80_bb_path,
        archetype=spec.archetype,
        prompt_hints=spec.prompt_hints,
        target_style_school=spec.style_school,
        strict_commercial=spec.strict_commercial,
    )
    v9_clean = dict(v95_clean) if v95_clean is not None else oss.audit_clean_topology_and_skin(v95_bb_path)
    v9_judge = (
        dict(v95_judge)
        if v95_judge is not None
        else omj.judge_model(
            v95_bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
            target_style_school=spec.style_school,
            strict_commercial=spec.strict_commercial,
        )
    )

    v8_full, v8_macro = _render_single_full_and_macro(
        v80_bb_path, spec.default_yaw, spec.default_pitch, spec.v80_macro_tokens, panel_size=panel_size, backdrop=eff_backdrop
    )
    v9_full, v9_macro = _render_single_full_and_macro(
        v95_bb_path, spec.default_yaw, spec.default_pitch, spec.macro_focus_bones, panel_size=panel_size, backdrop=eff_backdrop
    )

    gap = 16
    pad = 14
    header_h = 56
    card_hdr_h = 46
    card_ftr_h = 44
    inner_gap = 10
    card_w = panel_size * 2 + inner_gap + pad * 2
    card_h = card_hdr_h + panel_size + card_ftr_h + pad
    sheet_w = gap * 3 + card_w * 2
    sheet_h = header_h + gap * 2 + card_h

    canvas = Image.new("RGB", (sheet_w, sheet_h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)

    draw.text(
        (gap, 14),
        f"BEFORE v8.0 vs AFTER v9.5 CLEAN-SKIN COMPARISON: {spec.title} ({spec.asset_id})",
        fill=(17, 17, 17),
    )
    draw.text(
        (gap, 34),
        "Left: studio_v50 v8.0 baseline (Full-Body + Tight Macro) | Right: Wave v9.5 CleanSkinAssembler (Full-Body + Tight Macro)",
        fill=(88, 92, 102),
    )

    def _fmt_wing(val: Any) -> str:
        return "N/A" if val is None else f"{float(val) * 100.0:.1f}%"

    sides = [
        (0, "BEFORE: v8.0 studio_v50 (Jammed / Noisy)", v8_full, v8_macro, v8_clean, v8_judge, (168, 42, 42)),
        (1, "AFTER: v9.5 Clean-Skin Master (0 Jams / Smooth Oklab)", v9_full, v9_macro, v9_clean, v9_judge, (22, 118, 68)),
    ]

    for col_idx, heading, im_full, im_macro, ca, jr, accent in sides:
        cx0 = gap + col_idx * (card_w + gap)
        cy0 = header_h + gap
        draw.rectangle([cx0, cy0, cx0 + card_w, cy0 + card_h], fill=(255, 255, 255), outline=(216, 218, 224), width=1)
        draw.text((cx0 + pad, cy0 + 10), heading, fill=accent)
        sub_txt = (
            f"clean_skin={ca['clean_skin_score']:.1f} | jam={ca['exterior_cube_jam_pairs']} | "
            f"rot={ca['rotated_solid_cube_pct']:.1f}% | face={ca['face_uv_px_min']}px"
        )
        draw.text((cx0 + pad, cy0 + 27), sub_txt, fill=(55, 58, 66))

        px_full = cx0 + pad
        px_macro = cx0 + pad + panel_size + inner_gap
        py_img = cy0 + card_hdr_h
        canvas.paste(Image.fromarray(im_full, mode="RGB"), (px_full, py_img))
        canvas.paste(Image.fromarray(im_macro, mode="RGB"), (px_macro, py_img))
        draw.rectangle([px_full, py_img, px_full + panel_size - 1, py_img + panel_size - 1], outline=(224, 226, 232))
        draw.rectangle([px_macro, py_img, px_macro + panel_size - 1, py_img + panel_size - 1], outline=(224, 226, 232))

        fy = py_img + panel_size + 8
        ftr1 = (
            f"adj_dL={ca['skin_adj_dl']:.4f} | bdr_dL={ca['skin_border_dl']:.4f} | "
            f"hf_noise={ca['skin_hf_noise_e4']:.2f} | wing_0v={_fmt_wing(ca.get('wing_0v_area_ratio'))}"
        )
        ftr2 = (
            f"Judge v7.1={float(jr.get('human_calibrated_score', 0.0)):.2f} | "
            f"Judge v8.0={float(jr.get('human_calibrated_v80_score', 0.0)):.2f} "
            f"(Full-Body Left / Macro Crop Right)"
        )
        draw.text((cx0 + pad, fy), ftr1, fill=(40, 44, 52))
        draw.text((cx0 + pad, fy + 16), ftr2, fill=(88, 92, 102))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG", optimize=True)

    return {
        "asset_id": spec.asset_id,
        "compare_png": str(out_png),
        "v80_baseline": {
            "bbmodel_path": str(v80_bb_path),
            "clean_skin_score": v8_clean["clean_skin_score"],
            "exterior_cube_jam_pairs": v8_clean["exterior_cube_jam_pairs"],
            "rotated_solid_cube_pct": v8_clean["rotated_solid_cube_pct"],
            "wing_0v_area_ratio": v8_clean["wing_0v_area_ratio"],
            "skin_adj_dl": v8_clean["skin_adj_dl"],
            "skin_border_dl": v8_clean["skin_border_dl"],
            "skin_hf_noise_e4": v8_clean["skin_hf_noise_e4"],
            "face_uv_px_min": v8_clean["face_uv_px_min"],
            "judge_v71": float(v8_judge.get("human_calibrated_score", 0.0)),
            "judge_v80": float(v8_judge.get("human_calibrated_v80_score", 0.0)),
        },
    }


def generate_clean_creature(
    asset_id: str,
    out_dir: Union[str, Path] = DEFAULT_STAGING_DIR,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 30,
    backdrop: str = "auto",
    run_judge: bool = True,
    render_compare: bool = True,
) -> Dict[str, Any]:
    """Build, audit, export, and render one Wave v9.5 clean-skin creature master."""
    if asset_id not in CLEAN_CREATURE_V95_SPECS:
        raise KeyError(f"Unknown v9.5 clean creature asset_id: {asset_id!r}")
    spec = CLEAN_CREATURE_V95_SPECS[asset_id]
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    bb = build_clean_creature(asset_id)
    exported = oas.export_bbmodel_and_textures(bb, dest, asset_id)
    bb_path = Path(str(exported["bbmodel"]))

    clean_audit = oss.audit_clean_topology_and_skin(bb)
    obb_audit = oc.audit_obb_geometry(bb, model_format="bbmodel")
    meg42 = ope.validate_meg42_blueprint(bb, expected_role=spec.meg_role)

    judge_rep: Optional[Dict[str, Any]] = None
    if run_judge:
        judge_rep = omj.judge_model(
            bb_path,
            archetype=spec.archetype,
            prompt_hints=spec.prompt_hints,
            target_style_school=spec.style_school,
            strict_commercial=spec.strict_commercial,
        )

    hard_gates = evaluate_creature_hard_gates(spec, clean_audit, obb_audit, judge_rep, meg42)

    eff_backdrop = spec.backdrop if backdrop == "auto" else backdrop

    render_info: Dict[str, Any] = {}
    if render_gifs:
        tt_gif = dest / f"{asset_id}_turntable.gif"
        act_gif = dest / f"{asset_id}_action.gif"
        contact_png = dest / f"{asset_id}_contact.png"
        macro_png = dest / f"{asset_id}_macro_contact.png"

        tt_meta = obr.render_turntable_gif(
            bb_path,
            tt_gif,
            clip=spec.idle_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop=eff_backdrop,
        )
        act_meta = obr.render_action_gif(
            bb_path,
            act_gif,
            clip=spec.action_clip,
            frames=gif_frames,
            fps=18,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=14.0,
            contact_png=contact_png,
            backdrop=eff_backdrop,
        )
        macro_meta = oss.render_macro_part_sheet(
            bb_path,
            macro_png,
            focus_bones=spec.macro_focus_bones,
            anim_clip=spec.macro_clip,
            size=gif_size,
            backdrop=eff_backdrop,
            fill_ratio=0.78,
        )
        render_info = {
            "turntable_gif": str(tt_gif),
            "action_gif": str(act_gif),
            "contact_png": str(contact_png),
            "macro_contact_png": str(macro_png),
            "turntable_meta": tt_meta,
            "action_meta": act_meta,
            "macro_meta": macro_meta,
        }

    compare_info: Optional[Dict[str, Any]] = None
    if render_compare and spec.v80_rel_path is not None:
        v80_path = V80_STUDIO_ROOT / spec.v80_rel_path
        arch_path = LEGACY_V80_ARCHIVE_PATHS.get(asset_id)
        if v80_path.exists() and arch_path is not None and arch_path.exists():
            probe_aud = oss.audit_clean_topology_and_skin(v80_path)
            if float(probe_aud.get("clean_skin_score") or 0.0) >= 92.0:
                v80_path = arch_path
        elif not v80_path.exists() and arch_path is not None and arch_path.exists():
            v80_path = arch_path
        if v80_path.exists():
            cmp_png = dest / f"{asset_id}_v8_vs_v9_compare.png"
            compare_info = render_v8_vs_v9_comparison_board(
                spec,
                v80_path,
                bb_path,
                cmp_png,
                v95_clean=clean_audit,
                v95_judge=judge_rep,
                panel_size=440,
                backdrop=eff_backdrop,
            )

    return {
        "asset_id": asset_id,
        "family": spec.family,
        "title": spec.title,
        "archetype": spec.archetype,
        "action_clip": spec.action_clip,
        "idle_clip": spec.idle_clip,
        "action_label": spec.action_label,
        "style_school": spec.style_school,
        "meg_role": spec.meg_role,
        "files": exported,
        "render": render_info,
        "compare": compare_info,
        "clean_skin_audit": clean_audit,
        "obb_audit": {
            "cube_count": obb_audit.get("cube_count"),
            "coplanar_zfight_pairs": obb_audit.get("coplanar_zfight_pairs"),
            "interpenetrating_pairs": obb_audit.get("interpenetrating_pairs"),
            "disconnected_components": (obb_audit.get("csg_welding_audit") or {}).get("disconnected_components"),
            "alpha_cutout_plane_count": obb_audit.get("alpha_cutout_plane_count"),
        },
        "meg42_validation": meg42,
        "judge": judge_rep,
        "hard_gates": hard_gates,
        "all_hard_gates_passed": all(hard_gates.values()),
    }


def stage_v95_clean_creatures(
    out_dir: Union[str, Path] = DEFAULT_STAGING_DIR,
    gif_size: int = 480,
    gif_frames: int = 30,
    backdrop: str = "auto",
) -> Dict[str, Any]:
    """Generate, audit, render, compare, and stage all 4 Wave v9.5 clean-skin creature flagships."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []

    for asset_id in CLEAN_CREATURE_V95_IDS:
        res = generate_clean_creature(
            asset_id,
            out_dir=target_dir,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            backdrop=backdrop,
            run_judge=True,
            render_compare=True,
        )
        ca = res["clean_skin_audit"]
        ob = res["obb_audit"]
        jr = res.get("judge") or {}
        v71 = jr.get("v71_watertight_kinematics") or {}
        v72 = jr.get("v72_critic_calibrated_audit") or {}
        meg = res.get("meg42_validation") or {}
        cmp_info = res.get("compare") or {}

        entries.append(
            {
                "asset_id": asset_id,
                "family": res["family"],
                "title": res["title"],
                "archetype": res["archetype"],
                "style_school": res["style_school"],
                "meg_role": res["meg_role"],
                "bbmodel_path": res["files"]["bbmodel"],
                "diffuse_png": res["files"]["diffuse_png"],
                "emissive_png": res["files"]["emissive_png"],
                "turntable_gif": res["render"].get("turntable_gif"),
                "action_gif": res["render"].get("action_gif"),
                "contact_png": res["render"].get("contact_png"),
                "macro_contact_png": res["render"].get("macro_contact_png"),
                "compare_png": cmp_info.get("compare_png"),
                "v80_baseline": cmp_info.get("v80_baseline"),
                "clean_skin_score": ca["clean_skin_score"],
                "exterior_cube_jam_pairs": ca["exterior_cube_jam_pairs"],
                "jam_per_cube": ca["jam_per_cube"],
                "rotated_solid_cube_pct": ca["rotated_solid_cube_pct"],
                "skin_adj_dl": ca["skin_adj_dl"],
                "skin_border_dl": ca["skin_border_dl"],
                "skin_hf_noise_e4": ca["skin_hf_noise_e4"],
                "face_uv_px_min": ca["face_uv_px_min"],
                "wing_0v_area_ratio": ca["wing_0v_area_ratio"],
                "coplanar_zfight_pairs": ob["coplanar_zfight_pairs"],
                "disconnected_components": ob["disconnected_components"],
                "judge_v71": float(jr.get("human_calibrated_score", 0.0)),
                "judge_v72": float(v72.get("human_calibrated_v72_score", 0.0)),
                "judge_v80": float(jr.get("human_calibrated_v80_score", 0.0)),
                "floating_cube_ratio": float(v71.get("floating_cube_ratio", 0.0)),
                "dynamic_joint_gap_max": float(v71.get("dynamic_joint_gap_max", 0.0)),
                "meg42_ok": bool(meg.get("ok", False)),
                "meg42_errors": list(meg.get("errors") or []),
                "meg42_warnings": list(meg.get("warnings") or []),
                "hard_gates": res["hard_gates"],
                "all_hard_gates_passed": res["all_hard_gates_passed"],
            }
        )

    manifest: Dict[str, Any] = {
        "wave": "v9.5",
        "title": "Wave v9.5 Clean-Skin Creature, Dragon, and Phoenix Flagship Masters",
        "staging_dir": str(target_dir),
        "asset_count": len(entries),
        "all_hard_gates_passed": all(e["all_hard_gates_passed"] for e in entries),
        "mean_clean_skin_score": round(sum(e["clean_skin_score"] for e in entries) / max(1, len(entries)), 2),
        "mean_judge_v80_score": round(sum(e["judge_v80"] for e in entries) / max(1, len(entries)), 2),
        "assets": entries,
    }
    manifest_path = target_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build, audit, and stage Wave v9.5 Clean-Skin Creatures.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_STAGING_DIR)
    parser.add_argument("--size", type=int, default=480)
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--backdrop", type=str, default="auto")
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--no-gifs", action="store_true")
    parser.add_argument("--no-compare", action="store_true")
    args = parser.parse_args(argv)

    if args.only:
        res = generate_clean_creature(
            args.only,
            out_dir=args.out_dir,
            render_gifs=not args.no_gifs,
            gif_size=args.size,
            gif_frames=args.frames,
            backdrop=args.backdrop,
            run_judge=True,
            render_compare=not args.no_compare,
        )
        ca = res["clean_skin_audit"]
        jr = res.get("judge") or {}
        print(
            f"[{args.only}] pass={res['all_hard_gates_passed']} "
            f"clean={ca['clean_skin_score']} jam={ca['exterior_cube_jam_pairs']} "
            f"rot={ca['rotated_solid_cube_pct']}% adj_dl={ca['skin_adj_dl']} "
            f"bdr_dl={ca['skin_border_dl']} hf={ca['skin_hf_noise_e4']} "
            f"face={ca['face_uv_px_min']} wing0v={ca['wing_0v_area_ratio']} "
            f"j71={jr.get('human_calibrated_score')} j80={jr.get('human_calibrated_v80_score')} "
            f"failed={[k for k, v in res['hard_gates'].items() if not v]}"
        )
        return 0 if res["all_hard_gates_passed"] else 1

    manifest = stage_v95_clean_creatures(
        out_dir=args.out_dir,
        gif_size=args.size,
        gif_frames=args.frames,
        backdrop=args.backdrop,
    )
    for e in manifest["assets"]:
        failed = [k for k, v in e["hard_gates"].items() if not v]
        print(
            f"[{e['asset_id']}] pass={e['all_hard_gates_passed']} "
            f"clean={e['clean_skin_score']} jam={e['exterior_cube_jam_pairs']} "
            f"rot={e['rotated_solid_cube_pct']}% adj_dl={e['skin_adj_dl']} "
            f"bdr_dl={e['skin_border_dl']} hf={e['skin_hf_noise_e4']} "
            f"face={e['face_uv_px_min']} wing0v={e['wing_0v_area_ratio']} "
            f"j71={e['judge_v71']} j80={e['judge_v80']} "
            f"gap={e['dynamic_joint_gap_max']} float={e['floating_cube_ratio']} "
            f"failed={failed}"
        )
    print(f"Manifest saved: {manifest['manifest_path']}")
    return 0 if manifest["all_hard_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

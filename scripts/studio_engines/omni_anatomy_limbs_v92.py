#!/usr/bin/env python3
"""Wave v9.2 Lab 2: Arms, Hands, Legs & Clean Joint Articulation Mastery Studio.

Builds 4 master limb sets using CleanSkinAssembler with R10 nested inner joint
plugs (width_plug <= width_parent - 0.50v tucked inside parent cuffs), exact
0.00v flush rest seams, concentric inflate=+0.25..+0.35v armor/garment cuffs,
and flexion-biased pivots engineered for 65-68 deg bends with zero daylight
gaps and zero back-corner poke-through.
"""

from __future__ import annotations

import argparse
import base64
from collections import defaultdict
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import omni_bb_renderer as obr
import omni_corpus as oc
import omni_model_judge as omj
import omni_skin_shader as oss


DEFAULT_TRAINING_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/training_history"
)
LAB_ID = "v92_limbs_lab"
MANIFEST_FILENAME = "manifest_v92_limbs.json"


@dataclass(frozen=True)
class LimbAssetSpec:
    """Metadata and builder entry for a single Lab 2 limb articulation asset."""

    name: str
    lab_id: str
    builder: Callable[[], Dict[str, Any]]
    focus_bones: Tuple[str, ...]
    anim_clip: str = "flex_test"
    backdrop: str = "auto"
    description: str = ""
    expected_peak_flex_deg: float = 60.0


# ---------------------------------------------------------------------------
# Smooth Oklab Custom Face Painters (Zero Noise / Zero Dark 1px Borders)
# ---------------------------------------------------------------------------


def _paint_kimono_cuff_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Overlay smooth ivory-and-gold silk hem trim near the lower edge of a kimono cuff."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.125, 83.0), dtype=np.float64)
    ivory_rgb = np.array(oss.oklch_to_rgb(0.91, 0.022, 82.0), dtype=np.float64)

    w_ivory = np.exp(-np.square((v - 0.80) / 0.14)) * 0.55
    w_gold = np.exp(-np.square((v - 0.66) / 0.11)) * 0.72
    rgb_f = rgb_f * (1.0 - w_ivory[:, :, None]) + ivory_rgb[None, None, :] * w_ivory[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_laced_boot_front(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Overlay smooth brushed-gold top cuff trim and subtle warm-ivory front boot lacing."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.79, 0.120, 82.0), dtype=np.float64)
    lace_rgb = np.array(oss.oklch_to_rgb(0.74, 0.048, 72.0), dtype=np.float64)

    # Top cuff gold turn-down accent
    w_top = np.exp(-np.square((v - 0.14) / 0.11)) * 0.68
    rgb_f = rgb_f * (1.0 - w_top[:, :, None]) + gold_rgb[None, None, :] * w_top[:, :, None]

    # Gentle central vertical lacing tongue highlight with soft rhythmic horizontal cords
    center_band = np.exp(-np.square((u - 0.50) / 0.18))
    in_lace_y = np.clip((v - 0.24) / 0.10, 0.0, 1.0) * np.clip((0.88 - v) / 0.10, 0.0, 1.0)
    cord_wave = 0.5 + 0.5 * np.cos((v - 0.30) * math.pi * 6.0)
    w_lace = center_band * in_lace_y * (0.28 + 0.32 * cord_wave)
    rgb_f = rgb_f * (1.0 - w_lace[:, :, None]) + lace_rgb[None, None, :] * w_lace[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_boot_cuff_gold_rim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add a smooth brushed-gold top rim to side/rear faces of the laced boot shaft."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.79, 0.120, 82.0), dtype=np.float64)
    w_top = np.exp(-np.square((v - 0.14) / 0.11)) * 0.68
    rgb_f = rgb_f * (1.0 - w_top[:, :, None]) + gold_rgb[None, None, :] * w_top[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_paladin_plate_gold_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Overlay smooth upper and lower brushed-gold enamel trim bands onto ivory/steel knight armor."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_rgb = np.array(oss.oklch_to_rgb(0.80, 0.130, 83.0), dtype=np.float64)
    w_top = np.exp(-np.square((v - 0.16) / 0.11)) * 0.65
    w_bot = np.exp(-np.square((v - 0.84) / 0.11)) * 0.72
    w_gold = np.clip(w_top + w_bot, 0.0, 0.80)
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_vambrace_gold_filigree(
    with_sapphire: bool = True,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Return a smooth painter for brushed-steel vambrace gold filigree and optional sapphire crest."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        em = np.zeros((ph, pw, 4), dtype=np.uint8)
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        u = (xx + 0.5) / float(pw)
        v = (yy + 0.5) / float(ph)
        rgb_f = out[:, :, :3].astype(np.float64)

        gold_rgb = np.array(oss.oklch_to_rgb(0.80, 0.132, 83.0), dtype=np.float64)
        w_cuff = np.exp(-np.square((v - 0.82) / 0.12)) * 0.74
        w_ridge = np.exp(-np.square((u - 0.50) / 0.16)) * np.exp(-np.square((v - 0.48) / 0.34)) * 0.55
        w_gold = np.clip(w_cuff + w_ridge, 0.0, 0.80)
        rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

        has_em = False
        if with_sapphire:
            d2 = np.square((u - 0.50) / 0.18) + np.square((v - 0.42) / 0.15)
            w_gem = np.exp(-2.2 * d2)
            mask = w_gem > 0.25
            if np.any(mask):
                t_g = np.clip((w_gem[mask] - 0.25) / 0.75, 0.0, 1.0)
                L_g = 0.56 + 0.26 * t_g
                C_g = np.full_like(t_g, 0.180)
                h_g = 238.0 - 24.0 * t_g
                gem_rgb = oss._oklch_to_rgb_np(L_g, C_g, h_g)
                blend = np.clip(t_g * 1.15, 0.0, 1.0)[:, None]
                rgb_f[mask] = rgb_f[mask] * (1.0 - blend) + gem_rgb.astype(np.float64) * blend
                em[mask, :3] = gem_rgb
                em[mask, 3] = np.clip(t_g * 210.0, 0.0, 215.0).astype(np.uint8)
                has_em = True

        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, (em if has_em else None)

    return _painter


def _paint_greave_ivory_gold(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Paint a smooth central ivory-and-gold fluted shin crest onto the knight greave front."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    ivory_rgb = np.array(oss.oklch_to_rgb(0.90, 0.022, 82.0), dtype=np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.80, 0.130, 83.0), dtype=np.float64)

    w_ivory = np.exp(-np.square((u - 0.50) / 0.24)) * 0.52
    w_gold = (
        np.exp(-np.square((v - 0.14) / 0.10)) * 0.70
        + np.exp(-np.square((v - 0.86) / 0.10)) * 0.70
        + np.exp(-np.square((u - 0.50) / 0.10)) * 0.36
    )
    w_gold = np.clip(w_gold, 0.0, 0.78)
    rgb_f = rgb_f * (1.0 - w_ivory[:, :, None]) + ivory_rgb[None, None, :] * w_ivory[:, :, None]
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_kitsune_vermilion_sock(
    fade_start_v: float = 0.34,
    fade_end_v: float = 0.88,
    gold_cord_v: Optional[float] = None,
) -> Callable[[int, int, np.ndarray], Tuple[np.ndarray, Optional[np.ndarray]]]:
    """Smooth snow-white to shrine-vermilion fur sock gradient down lower kitsune legs."""

    def _painter(pw: int, ph: int, base_rgba: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        out = base_rgba.copy()
        yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
        v = (yy + 0.5) / float(ph)
        span = max(0.15, float(fade_end_v - fade_start_v))
        t = np.clip((v - fade_start_v) / span, 0.0, 1.0)
        # Smooth cubic ease so adjacent pixel dL stays buttery smooth
        w_verm = t * t * (3.0 - 2.0 * t)
        verm_rgb = np.array(oss.oklch_to_rgb(0.55, 0.172, 26.0), dtype=np.float64)
        rgb_f = out[:, :, :3].astype(np.float64)
        rgb_f = rgb_f * (1.0 - w_verm[:, :, None]) + verm_rgb[None, None, :] * w_verm[:, :, None]
        if gold_cord_v is not None:
            gold_rgb = np.array(oss.oklch_to_rgb(0.81, 0.128, 83.0), dtype=np.float64)
            w_gold = np.exp(-np.square((v - float(gold_cord_v)) / 0.085)) * 0.78
            rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
        out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
        return out, None

    return _painter


def _paint_dragon_ventral_gold_scutes(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Blend smooth warm-gold ventral scute plates along the center of a crimson dragon limb."""
    out = base_rgba.copy()
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    u = (xx + 0.5) / float(pw)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)

    gold_hi = np.array(oss.oklch_to_rgb(0.77, 0.125, 78.0), dtype=np.float64)
    gold_lo = np.array(oss.oklch_to_rgb(0.66, 0.120, 72.0), dtype=np.float64)

    center_w = np.exp(-np.square((u - 0.50) / 0.28)) * 0.72
    scute_wave = 0.5 + 0.5 * np.sin(v * math.pi * 5.0)
    scute_rgb = gold_lo[None, None, :] * (1.0 - scute_wave[:, :, None]) + gold_hi[None, None, :] * scute_wave[:, :, None]
    rgb_f = rgb_f * (1.0 - center_w[:, :, None]) + scute_rgb * center_w[:, :, None]

    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


def _paint_dragon_gold_ridge_trim(
    pw: int,
    ph: int,
    base_rgba: np.ndarray,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Add a smooth imperial-gold armor edge band along crimson dragon shoulder/forearm scutes."""
    out = base_rgba.copy()
    yy, _xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    v = (yy + 0.5) / float(ph)
    rgb_f = out[:, :, :3].astype(np.float64)
    gold_rgb = np.array(oss.oklch_to_rgb(0.78, 0.128, 80.0), dtype=np.float64)
    w_gold = np.exp(-np.square((v - 0.80) / 0.14)) * 0.65
    rgb_f = rgb_f * (1.0 - w_gold[:, :, None]) + gold_rgb[None, None, :] * w_gold[:, :, None]
    out[:, :, :3] = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return out, None


# ---------------------------------------------------------------------------
# Minimal Museum Mounting Rail Helper (Single Connected Watertight Component)
# ---------------------------------------------------------------------------


def _add_pair_display_rail(
    asm: oss.CleanSkinAssembler,
    arm_x: float,
    arm_z: float,
    leg_x: float,
    leg_z: float,
    rail_y_bottom: float,
    rail_material: Any = "leather_dark",
    cap_material: Any = "brushed_metal_gold",
) -> None:
    """Attach a minimal flush top anatomical display rail linking shoulder and hip sockets."""
    y0 = float(rail_y_bottom)
    y1 = y0 + 1.10
    x_min = min(arm_x, leg_x) - 1.40
    x_max = max(arm_x, leg_x) + 1.40
    z_mid = 0.5 * (arm_z + leg_z)

    # Central horizontal crossbar (avoid ModelEngine seat/mount token names so CSG keeps it connected)
    asm.add_cube(
        "root",
        "display_rail_bar",
        (x_min, y0, z_mid - 0.65),
        (x_max, y1, z_mid + 0.65),
        material=rail_material,
        role="armor",
        surface_group="display_stand",
    )
    # Flush left/right end caps
    asm.add_cube(
        "root",
        "display_cap_left",
        (x_min - 0.45, y0 - 0.05, z_mid - 0.72),
        (x_min, y1 + 0.05, z_mid + 0.72),
        material=cap_material,
        role="armor",
        surface_group="display_cap",
    )
    asm.add_cube(
        "root",
        "display_cap_right",
        (x_max, y0 - 0.05, z_mid - 0.72),
        (x_max + 0.45, y1 + 0.05, z_mid + 0.72),
        material=cap_material,
        role="armor",
        surface_group="display_cap",
    )

    # Flush short socket brackets bridging z_mid to arm_z and leg_z (0.00v abutment to bar)
    for tag, sx, sz in (("left", arm_x, arm_z), ("right", leg_x, leg_z)):
        if sz < z_mid - 0.65:
            asm.add_cube(
                "root",
                f"display_bracket_{tag}",
                (sx - 0.90, y0, sz - 0.85),
                (sx + 0.90, y1, z_mid - 0.65),
                material=rail_material,
                role="armor",
                surface_group="display_stand",
            )
        elif sz > z_mid + 0.65:
            asm.add_cube(
                "root",
                f"display_bracket_{tag}",
                (sx - 0.90, y0, z_mid + 0.65),
                (sx + 0.90, y1, sz + 0.85),
                material=rail_material,
                role="armor",
                surface_group="display_stand",
            )


# ---------------------------------------------------------------------------
# Master Limb Set 1: Slender Silk-Robed Arm + Sculpted Heeled Boot Leg
# ---------------------------------------------------------------------------


def build_limb_01_slender_robe_arm_and_boot_leg() -> Dict[str, Any]:
    """Master Limb Set 1: Slender humanoid arm with kimono sleeve + slender heeled-boot leg."""
    asm = oss.CleanSkinAssembler("limb_01_slender_robe_arm_and_boot_leg")

    arm_x, arm_z = -5.00, 1.30
    leg_x, leg_z = 5.00, -1.30
    top_y = 21.60

    boot_leather = {
        "style": "silk_cloth",
        "base_rgb": oss.oklch_to_rgb(0.37, 0.055, 42.0),
        "subsurface": 0.004,
    }
    boot_sole_dark = {
        "style": "silk_cloth",
        "base_rgb": oss.oklch_to_rgb(0.24, 0.032, 40.0),
        "subsurface": 0.002,
    }

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    _add_pair_display_rail(asm, arm_x, arm_z, leg_x, leg_z, rail_y_bottom=top_y)

    # --- Slender Humanoid Arm (upper_arm -> forearm -> hand with thumb) ---
    # Upper arm: 3.0 x 6.0 x 3.0v (y in 15.6..21.6)
    asm.add_bone("arm_upper", "root", origin=(arm_x, top_y, arm_z))
    asm.add_cube(
        "arm_upper",
        "upper_arm_core",
        (arm_x - 1.50, 15.60, arm_z - 1.50),
        (arm_x + 1.50, top_y, arm_z + 1.50),
        material="silk_cloth_ivory",
        role="limb",
        surface_group="arm_sleeve",
    )
    asm.add_cube(
        "arm_upper",
        "upper_sleeve_cuff",
        (arm_x - 1.50, 15.93, arm_z - 1.50),
        (arm_x + 1.50, 18.85, arm_z + 1.50),
        material="silk_cloth_azure",
        inflate=0.25,
        role="armor",
        td_override=2.5,
        surface_group="arm_cuff",
        custom_face_painters={
            "north": _paint_kimono_cuff_trim,
            "south": _paint_kimono_cuff_trim,
            "east": _paint_kimono_cuff_trim,
            "west": _paint_kimono_cuff_trim,
        },
    )
    asm.add_cube(
        "arm_upper",
        "upper_shoulder_cap",
        (arm_x - 1.50, 19.65, arm_z - 1.50),
        (arm_x + 1.50, 21.30, arm_z + 1.50),
        material="silk_cloth_ivory",
        inflate=0.18,
        role="armor",
        surface_group="arm_sleeve",
    )
    asm.add_ao_crease(
        center=(arm_x, 15.65, arm_z),
        radius=(1.8, 0.75, 1.8),
        strength=0.045,
        surface_group="arm_skin",
    )

    # Forearm: narrower inner joint plug (2.35v <= 3.00 - 0.60v) tucked +0.95v inside upper_arm
    # Flexion-biased elbow pivot shifted +0.25v up and -0.25v forward (-Z bend direction)
    asm.add_bone("arm_forearm", "arm_upper", origin=(arm_x, 15.85, arm_z - 0.25))
    asm.add_cube(
        "arm_forearm",
        "forearm_skin",
        (arm_x - 1.175, 9.60, arm_z - 1.175),
        (arm_x + 1.175, 16.55, arm_z + 1.175),
        material="porcelain_skin",
        role="limb",
        td_override=2.5,
        surface_group="arm_skin",
    )
    asm.add_cube(
        "arm_forearm",
        "wrist_silk_cuff",
        (arm_x - 1.175, 9.93, arm_z - 1.175),
        (arm_x + 1.175, 11.45, arm_z + 1.175),
        material="silk_cloth_azure",
        inflate=0.25,
        role="armor",
        td_override=2.5,
        surface_group="arm_cuff",
        custom_face_painters={
            "north": _paint_kimono_cuff_trim,
            "south": _paint_kimono_cuff_trim,
            "east": _paint_kimono_cuff_trim,
            "west": _paint_kimono_cuff_trim,
        },
    )

    # Hand: tapered slender palm tucked +0.65v inside forearm + flush fingers + thumb
    asm.add_bone("arm_hand", "arm_forearm", origin=(arm_x, 9.75, arm_z - 0.12))
    asm.add_cube(
        "arm_hand",
        "hand_palm",
        (arm_x - 0.925, 7.60, arm_z - 0.825),
        (arm_x + 0.925, 10.25, arm_z + 0.825),
        material="porcelain_skin",
        role="limb",
        td_override=2.5,
        surface_group="arm_skin",
    )
    asm.add_cube(
        "arm_hand",
        "hand_fingers",
        (arm_x - 0.825, 6.25, arm_z - 0.725),
        (arm_x + 0.825, 7.60, arm_z + 0.525),
        material="porcelain_skin",
        role="limb",
        td_override=2.5,
        surface_group="arm_skin",
    )
    asm.add_cube(
        "arm_hand",
        "hand_thumb",
        (arm_x + 0.925, 7.65, arm_z - 0.75),
        (arm_x + 1.50, 9.10, arm_z + 0.05),
        material="porcelain_skin",
        role="limb",
        td_override=2.5,
        surface_group="arm_skin",
    )

    # --- Slender Humanoid Leg (thigh -> shin -> sculpted heeled boot) ---
    # Thigh: 3.8 x 8.4 x 3.8v (y in 13.2..21.6)
    asm.add_bone("leg_thigh", "root", origin=(leg_x, top_y, leg_z))
    asm.add_cube(
        "leg_thigh",
        "thigh_core",
        (leg_x - 1.90, 13.20, leg_z - 1.90),
        (leg_x + 1.90, top_y, leg_z + 1.90),
        material="silk_cloth_ivory",
        role="limb",
        surface_group="leg_cloth",
    )
    asm.add_cube(
        "leg_thigh",
        "thigh_tunic_skirt",
        (leg_x - 1.90, 17.70, leg_z - 1.90),
        (leg_x + 1.90, 21.30, leg_z + 1.90),
        material="silk_cloth_azure",
        inflate=0.25,
        role="armor",
        td_override=2.5,
        surface_group="leg_cuff",
        custom_face_painters={
            "north": _paint_kimono_cuff_trim,
            "south": _paint_kimono_cuff_trim,
            "east": _paint_kimono_cuff_trim,
            "west": _paint_kimono_cuff_trim,
        },
    )
    asm.add_cube(
        "leg_thigh",
        "thigh_hem_gold",
        (leg_x - 1.90, 13.45, leg_z - 1.90),
        (leg_x + 1.90, 14.30, leg_z + 1.90),
        material="brushed_metal_gold",
        inflate=0.18,
        role="armor",
        surface_group="leg_trim",
    )
    asm.add_ao_crease(
        center=(leg_x, 13.25, leg_z),
        radius=(2.1, 0.85, 2.1),
        strength=0.048,
        surface_group="leg_skin",
    )

    # Shin: narrower inner joint plug (3.0v <= 3.80 - 0.60v) tucked +1.00v inside thigh
    # Flexion-biased knee pivot shifted +0.25v up and +0.25v backward (+Z bend direction)
    asm.add_bone("leg_shin", "leg_thigh", origin=(leg_x, 13.45, leg_z + 0.25))
    asm.add_cube(
        "leg_shin",
        "shin_core",
        (leg_x - 1.50, 6.00, leg_z - 1.50),
        (leg_x + 1.50, 14.20, leg_z + 1.50),
        material="porcelain_skin",
        role="limb",
        td_override=2.5,
        surface_group="leg_skin",
    )
    # Laced riding boot cuff wrapped at inflate=+0.25v cleanly clear of the knee crease
    asm.add_cube(
        "leg_shin",
        "boot_shaft_cuff",
        (leg_x - 1.50, 6.33, leg_z - 1.50),
        (leg_x + 1.50, 11.40, leg_z + 1.50),
        material=boot_leather,
        inflate=0.25,
        role="armor",
        td_override=3.0,
        surface_group="boot_leather",
        custom_face_painters={
            "north": _paint_laced_boot_front,
            "south": _paint_boot_cuff_gold_rim,
            "east": _paint_boot_cuff_gold_rim,
            "west": _paint_boot_cuff_gold_rim,
        },
    )

    # Heeled Boot Foot: narrow ankle plug tucked +1.0v inside shin + sculpted heeled boot
    asm.add_bone("leg_boot", "leg_shin", origin=(leg_x, 6.15, leg_z))
    asm.add_cube(
        "leg_boot",
        "boot_ankle_plug",
        (leg_x - 1.10, 5.88, leg_z - 1.10),
        (leg_x + 1.10, 7.00, leg_z + 1.10),
        material=boot_leather,
        role="limb",
        surface_group="boot_leather",
    )
    asm.add_cube(
        "leg_boot",
        "boot_foot_body",
        (leg_x - 1.60, 3.80, leg_z - 2.40),
        (leg_x + 1.60, 6.00, leg_z + 1.80),
        material=boot_leather,
        role="limb",
        surface_group="boot_leather",
    )
    asm.add_cube(
        "leg_boot",
        "boot_toe_cap",
        (leg_x - 1.35, 3.80, leg_z - 3.60),
        (leg_x + 1.35, 5.20, leg_z - 2.40),
        material=boot_leather,
        role="limb",
        surface_group="boot_leather",
    )
    asm.add_cube(
        "leg_boot",
        "boot_heel",
        (leg_x - 1.25, 2.80, leg_z + 0.35),
        (leg_x + 1.25, 3.80, leg_z + 1.70),
        material=boot_sole_dark,
        role="armor",
        surface_group="boot_sole",
    )
    asm.add_cube(
        "leg_boot",
        "boot_fore_sole",
        (leg_x - 1.45, 3.20, leg_z - 3.45),
        (leg_x + 1.45, 3.80, leg_z - 0.10),
        material=boot_sole_dark,
        role="armor",
        surface_group="boot_sole",
    )

    # flex_test: 0 deg rest -> 35 deg mid (25%, t=0.50s) -> -68/+65 deg peak (55%, t=1.10s) -> recovery (85%, t=1.70s)
    asm.add_animation(
        "flex_test",
        2.0,
        "loop",
        {
            "arm_upper": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-8.0, 0.0, 0.0]),
                    (1.10, [-14.0, 0.0, 0.0]),
                    (1.70, [10.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "arm_forearm": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-35.0, 0.0, 0.0]),
                    (1.10, [-68.0, 0.0, 0.0]),
                    (1.70, [-18.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "arm_hand": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-10.0, 0.0, 0.0]),
                    (1.10, [-18.0, 0.0, 0.0]),
                    (1.70, [6.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_thigh": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [-20.0, 0.0, 0.0]),
                    (1.70, [14.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_shin": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [34.0, 0.0, 0.0]),
                    (1.10, [65.0, 0.0, 0.0]),
                    (1.70, [16.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_boot": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-10.0, 0.0, 0.0]),
                    (1.10, [-18.0, 0.0, 0.0]),
                    (1.70, [8.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Master Limb Set 2: Heroic Paladin Gauntlet Arm + Knee-Cop Greave Leg
# ---------------------------------------------------------------------------


def build_limb_02_paladin_gauntlet_and_greave() -> Dict[str, Any]:
    """Master Limb Set 2: Armored knight gauntlet arm with sapphire gem + greave & sabaton leg."""
    asm = oss.CleanSkinAssembler("limb_02_paladin_gauntlet_and_greave")

    arm_x, arm_z = -5.20, 1.30
    leg_x, leg_z = 5.20, -1.30
    top_y = 22.20

    ivory_enamel = {
        "style": "brushed_metal",
        "base_rgb": oss.oklch_to_rgb(0.89, 0.024, 82.0),
        "subsurface": 0.0,
    }
    gunmetal_mail = {
        "style": "brushed_metal",
        "base_rgb": oss.oklch_to_rgb(0.41, 0.018, 250.0),
        "subsurface": 0.0,
    }
    sapphire_gem = {
        "style": "brushed_metal",
        "base_rgb": oss.oklch_to_rgb(0.68, 0.185, 232.0),
        "subsurface": 0.0,
    }

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    _add_pair_display_rail(
        asm,
        arm_x,
        arm_z,
        leg_x,
        leg_z,
        rail_y_bottom=top_y,
        rail_material="brushed_metal_obsidian",
        cap_material="brushed_metal_gold",
    )

    # --- Heroic Paladin Arm (upper_arm -> forearm -> gauntlet hand -> plated fingers) ---
    asm.add_bone("arm_upper", "root", origin=(arm_x, top_y, arm_z))
    asm.add_cube(
        "arm_upper",
        "upper_arm_core",
        (arm_x - 1.80, 15.80, arm_z - 1.80),
        (arm_x + 1.80, top_y, arm_z + 1.80),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    # Sculpted ivory-and-gold pauldron cap (inflate=+0.30v)
    asm.add_cube(
        "arm_upper",
        "pauldron_cap",
        (arm_x - 1.80, 18.60, arm_z - 1.80),
        (arm_x + 1.80, 21.82, arm_z + 1.80),
        material=ivory_enamel,
        inflate=0.30,
        role="armor",
        td_override=2.5,
        surface_group="knight_ivory",
        custom_face_painters={
            "north": _paint_paladin_plate_gold_trim,
            "south": _paint_paladin_plate_gold_trim,
            "east": _paint_paladin_plate_gold_trim,
            "west": _paint_paladin_plate_gold_trim,
        },
    )
    # Brushed-steel rerebrace lower lame (inflate=+0.24v, clean clearance below pauldron)
    asm.add_cube(
        "arm_upper",
        "rerebrace_lame",
        (arm_x - 1.80, 16.12, arm_z - 1.80),
        (arm_x + 1.80, 18.02, arm_z + 1.80),
        material="brushed_metal_silver",
        inflate=0.24,
        role="armor",
        surface_group="knight_steel",
    )

    # Forearm: narrower inner core (2.8v <= 3.60 - 0.60v) tucked +1.00v inside upper_arm
    asm.add_bone("arm_forearm", "arm_upper", origin=(arm_x, 16.10, arm_z - 0.28))
    asm.add_cube(
        "arm_forearm",
        "forearm_core",
        (arm_x - 1.40, 9.40, arm_z - 1.40),
        (arm_x + 1.40, 16.80, arm_z + 1.40),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    # Concentric brushed-steel vambrace gauntlet (inflate=+0.30v, clear of elbow crease)
    asm.add_cube(
        "arm_forearm",
        "vambrace_shell",
        (arm_x - 1.40, 9.78, arm_z - 1.40),
        (arm_x + 1.40, 14.85, arm_z + 1.40),
        material="brushed_metal_silver",
        inflate=0.30,
        role="armor",
        td_override=2.5,
        surface_group="knight_steel",
        custom_face_painters={
            "north": _paint_vambrace_gold_filigree(with_sapphire=True),
            "west": _paint_vambrace_gold_filigree(with_sapphire=False),
            "east": _paint_vambrace_gold_filigree(with_sapphire=False),
            "south": _paint_vambrace_gold_filigree(with_sapphire=False),
        },
    )

    # Gauntlet Hand + glowing sapphire knuckle gem + articulated plated fingers
    asm.add_bone("arm_hand", "arm_forearm", origin=(arm_x, 9.60, arm_z - 0.14))
    asm.add_cube(
        "arm_hand",
        "gauntlet_wrist_plug",
        (arm_x - 1.05, 9.28, arm_z - 1.05),
        (arm_x + 1.05, 10.45, arm_z + 1.05),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    asm.add_cube(
        "arm_hand",
        "gauntlet_palm",
        (arm_x - 1.30, 7.00, arm_z - 1.10),
        (arm_x + 1.30, 9.40, arm_z + 1.10),
        material="brushed_metal_silver",
        role="armor",
        surface_group="knight_steel",
    )
    # Brushed-gold knuckle crest bar flush on front (-Z) of gauntlet palm
    asm.add_cube(
        "arm_hand",
        "gauntlet_knuckle_guard",
        (arm_x - 1.25, 7.20, arm_z - 1.48),
        (arm_x + 1.25, 8.20, arm_z - 1.10),
        material="brushed_metal_gold",
        role="armor",
        surface_group="knight_gold",
    )
    # Glowing sapphire knuckle gem mounted flush on the gold knuckle bezel
    asm.add_cube(
        "arm_hand",
        "knuckle_sapphire_gem",
        (arm_x - 0.45, 7.35, arm_z - 1.76),
        (arm_x + 0.45, 8.05, arm_z - 1.48),
        material=sapphire_gem,
        role="armor",
        emissive=True,
        surface_group="knight_gem",
    )
    # Plated thumb flush on inner (+X) palm
    asm.add_cube(
        "arm_hand",
        "gauntlet_thumb",
        (arm_x + 1.30, 7.25, arm_z - 0.90),
        (arm_x + 2.00, 8.85, arm_z + 0.15),
        material="brushed_metal_gold",
        role="armor",
        surface_group="knight_gold",
    )

    # Articulated plated fingers (child of arm_hand) with tucked inner hinge plug
    asm.add_bone("gauntlet_fingers", "arm_hand", origin=(arm_x, 7.15, arm_z - 0.10))
    asm.add_cube(
        "gauntlet_fingers",
        "finger_hinge_plug",
        (arm_x - 0.95, 6.88, arm_z - 0.70),
        (arm_x + 0.95, 7.75, arm_z + 0.70),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    for f_tag, fx0, fx1 in (
        ("index", arm_x - 1.20, arm_x - 0.48),
        ("middle", arm_x - 0.36, arm_x + 0.36),
        ("ring", arm_x + 0.48, arm_x + 1.20),
    ):
        asm.add_cube(
            "gauntlet_fingers",
            f"finger_plate_{f_tag}",
            (fx0, 5.55, arm_z - 0.85),
            (fx1, 7.00, arm_z + 0.65),
            material="brushed_metal_silver",
            role="armor",
            surface_group="knight_steel",
        )

    # --- Heroic Paladin Leg (thigh -> knee-cop greave -> armored sabaton boot) ---
    asm.add_bone("leg_thigh", "root", origin=(leg_x, top_y, leg_z))
    asm.add_cube(
        "leg_thigh",
        "thigh_core",
        (leg_x - 2.10, 13.40, leg_z - 2.10),
        (leg_x + 2.10, top_y, leg_z + 2.10),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    # Ivory-and-gold armored cuisse plate (inflate=+0.30v)
    asm.add_cube(
        "leg_thigh",
        "cuisse_plate",
        (leg_x - 2.10, 15.30, leg_z - 2.10),
        (leg_x + 2.10, 21.65, leg_z + 2.10),
        material=ivory_enamel,
        inflate=0.30,
        role="armor",
        td_override=2.5,
        surface_group="knight_ivory",
        custom_face_painters={
            "north": _paint_paladin_plate_gold_trim,
            "south": _paint_paladin_plate_gold_trim,
            "east": _paint_paladin_plate_gold_trim,
            "west": _paint_paladin_plate_gold_trim,
        },
    )
    # Gold-trimmed poleyn / knee-cop guard (inflate=+0.36v, clean vertical gap below cuisse)
    asm.add_cube(
        "leg_thigh",
        "knee_cop_shell",
        (leg_x - 2.10, 13.84, leg_z - 2.10),
        (leg_x + 2.10, 14.85, leg_z + 2.10),
        material="brushed_metal_gold",
        inflate=0.36,
        role="armor",
        surface_group="knight_gold",
    )

    # Shin: narrower inner leg (3.3v <= 4.20 - 0.60v) tucked +1.00v inside thigh
    asm.add_bone("leg_shin", "leg_thigh", origin=(leg_x, 13.70, leg_z + 0.30))
    asm.add_cube(
        "leg_shin",
        "shin_core",
        (leg_x - 1.65, 5.80, leg_z - 1.65),
        (leg_x + 1.65, 14.40, leg_z + 1.65),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    # Concentric brushed-steel & gold greave (inflate=+0.30v, clear below knee-cop)
    asm.add_cube(
        "leg_shin",
        "greave_shell",
        (leg_x - 1.65, 6.20, leg_z - 1.65),
        (leg_x + 1.65, 12.50, leg_z + 1.65),
        material="brushed_metal_silver",
        inflate=0.30,
        role="armor",
        td_override=2.5,
        surface_group="knight_steel",
        custom_face_painters={
            "north": _paint_greave_ivory_gold,
            "south": _paint_paladin_plate_gold_trim,
            "east": _paint_paladin_plate_gold_trim,
            "west": _paint_paladin_plate_gold_trim,
        },
    )

    # Armored Sabaton Boot (tucked ankle plug + steel sabaton + gold toe beak + spur)
    asm.add_bone("leg_boot", "leg_shin", origin=(leg_x, 6.00, leg_z))
    asm.add_cube(
        "leg_boot",
        "sabaton_ankle_plug",
        (leg_x - 1.25, 5.68, leg_z - 1.25),
        (leg_x + 1.25, 6.85, leg_z + 1.25),
        material=gunmetal_mail,
        role="limb",
        surface_group="knight_under",
    )
    asm.add_cube(
        "leg_boot",
        "sabaton_main",
        (leg_x - 1.85, 3.50, leg_z - 2.60),
        (leg_x + 1.85, 5.80, leg_z + 2.00),
        material="brushed_metal_silver",
        role="armor",
        surface_group="knight_steel",
    )
    asm.add_cube(
        "leg_boot",
        "sabaton_toe_beak",
        (leg_x - 1.50, 3.50, leg_z - 4.10),
        (leg_x + 1.50, 5.05, leg_z - 2.60),
        material="brushed_metal_gold",
        role="armor",
        surface_group="knight_gold",
    )
    asm.add_cube(
        "leg_boot",
        "sabaton_sole",
        (leg_x - 1.70, 2.80, leg_z - 3.85),
        (leg_x + 1.70, 3.50, leg_z + 1.90),
        material="brushed_metal_obsidian",
        role="armor",
        surface_group="knight_under",
    )
    asm.add_cube(
        "leg_boot",
        "sabaton_heel_spur",
        (leg_x - 0.55, 3.90, leg_z + 2.00),
        (leg_x + 0.55, 4.55, leg_z + 3.00),
        material="brushed_metal_gold",
        role="armor",
        surface_group="knight_gold",
    )

    # flex_test: dynamic sword-raise arm bend (-65 deg) + heroic knight stride (+60 deg)
    asm.add_animation(
        "flex_test",
        2.0,
        "loop",
        {
            "arm_upper": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-16.0, 0.0, 0.0]),
                    (1.10, [-26.0, 0.0, 0.0]),
                    (1.70, [10.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "arm_forearm": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-34.0, 0.0, 0.0]),
                    (1.10, [-65.0, 0.0, 0.0]),
                    (1.70, [-18.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "arm_hand": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-8.0, 0.0, 0.0]),
                    (1.10, [-14.0, 0.0, 0.0]),
                    (1.70, [6.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "gauntlet_fingers": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-22.0, 0.0, 0.0]),
                    (1.10, [-42.0, 0.0, 0.0]),
                    (1.70, [-14.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_thigh": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-14.0, 0.0, 0.0]),
                    (1.10, [-24.0, 0.0, 0.0]),
                    (1.70, [15.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_shin": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [32.0, 0.0, 0.0]),
                    (1.10, [60.0, 0.0, 0.0]),
                    (1.70, [16.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "leg_boot": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-10.0, 0.0, 0.0]),
                    (1.10, [-18.0, 0.0, 0.0]),
                    (1.70, [8.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Master Limb Set 3: Kitsune Foreleg + 3-Segment Digitigrade Hindleg
# ---------------------------------------------------------------------------


def build_limb_03_kitsune_digitigrade_legs() -> Dict[str, Any]:
    """Master Limb Set 3: Snow-white to vermilion-tip kitsune foreleg + 3-segment digitigrade hindleg."""
    asm = oss.CleanSkinAssembler("limb_03_kitsune_digitigrade_legs")

    fore_x, fore_z = 5.00, -1.40
    hind_x, hind_z = -5.00, 1.40
    top_y = 20.80

    vermilion_fur = {
        "style": "soft_fur",
        "base_rgb": oss.oklch_to_rgb(0.55, 0.172, 26.0),
        "subsurface": 0.009,
    }
    shrine_lacquer = {
        "style": "silk_cloth",
        "base_rgb": oss.oklch_to_rgb(0.42, 0.145, 24.0),
        "subsurface": 0.004,
    }
    ivory_claw = {
        "style": "smooth_skin",
        "base_rgb": oss.oklch_to_rgb(0.92, 0.025, 84.0),
        "subsurface": 0.005,
    }

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))
    _add_pair_display_rail(
        asm,
        fore_x,
        fore_z,
        hind_x,
        hind_z,
        rail_y_bottom=top_y,
        rail_material=shrine_lacquer,
        cap_material="brushed_metal_gold",
    )

    # --- Kitsune Foreleg (shoulder -> upper_foreleg -> lower_foreleg -> vermilion paw) ---
    asm.add_bone("fore_shoulder", "root", origin=(fore_x, top_y, fore_z))
    asm.add_cube(
        "fore_shoulder",
        "fore_shoulder_cap",
        (fore_x - 1.95, 16.40, fore_z - 2.05),
        (fore_x + 1.95, top_y, fore_z + 2.05),
        material="soft_fur_snow",
        role="limb",
        surface_group="kitsune_fur",
    )
    asm.add_cube(
        "fore_shoulder",
        "fore_shoulder_fluff",
        (fore_x - 1.95, 17.80, fore_z - 2.05),
        (fore_x + 1.95, 20.50, fore_z + 2.05),
        material="soft_fur_snow",
        inflate=0.22,
        role="armor",
        surface_group="kitsune_fur",
    )

    asm.add_bone("fore_upper", "fore_shoulder", origin=(fore_x, 16.65, fore_z - 0.20))
    asm.add_cube(
        "fore_upper",
        "fore_upper_shaft",
        (fore_x - 1.55, 11.40, fore_z - 1.55),
        (fore_x + 1.55, 17.40, fore_z + 1.55),
        material="soft_fur_snow",
        role="limb",
        td_override=2.5,
        surface_group="kitsune_fur",
    )

    asm.add_bone("fore_lower", "fore_upper", origin=(fore_x, 11.65, fore_z - 0.22))
    fore_sock_painter = _paint_kitsune_vermilion_sock(fade_start_v=0.28, fade_end_v=0.84)
    asm.add_cube(
        "fore_lower",
        "fore_lower_shaft",
        (fore_x - 1.225, 5.90, fore_z - 1.225),
        (fore_x + 1.225, 12.35, fore_z + 1.225),
        material="soft_fur_snow",
        role="limb",
        td_override=2.5,
        surface_group="kitsune_fur",
        custom_face_painters={
            "north": fore_sock_painter,
            "south": fore_sock_painter,
            "east": fore_sock_painter,
            "west": fore_sock_painter,
        },
    )
    asm.add_cube(
        "fore_lower",
        "fore_shrine_cord",
        (fore_x - 1.225, 7.00, fore_z - 1.225),
        (fore_x + 1.225, 7.80, fore_z + 1.225),
        material="brushed_metal_gold",
        inflate=0.20,
        role="armor",
        surface_group="shrine_gold",
    )

    asm.add_bone("fore_paw", "fore_lower", origin=(fore_x, 6.05, fore_z))
    asm.add_cube(
        "fore_paw",
        "fore_paw_plug",
        (fore_x - 0.90, 5.78, fore_z - 0.90),
        (fore_x + 0.90, 6.80, fore_z + 0.90),
        material=vermilion_fur,
        role="limb",
        surface_group="kitsune_paw",
    )
    asm.add_cube(
        "fore_paw",
        "fore_paw_pad",
        (fore_x - 1.40, 4.10, fore_z - 1.95),
        (fore_x + 1.40, 5.90, fore_z + 1.35),
        material=vermilion_fur,
        role="limb",
        surface_group="kitsune_paw",
    )
    for t_tag, tx0, tx1 in (
        ("outer", fore_x - 1.25, fore_x - 0.12),
        ("inner", fore_x + 0.12, fore_x + 1.25),
    ):
        asm.add_cube(
            "fore_paw",
            f"fore_paw_toe_{t_tag}",
            (tx0, 4.10, fore_z - 2.75),
            (tx1, 5.30, fore_z - 1.95),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        cx_t = 0.5 * (tx0 + tx1)
        asm.add_cube(
            "fore_paw",
            f"fore_paw_claw_{t_tag}",
            (cx_t - 0.25, 4.10, fore_z - 3.25),
            (cx_t + 0.25, 4.75, fore_z - 2.75),
            material=ivory_claw,
            role="armor",
            surface_group="kitsune_claw",
        )

    # --- Kitsune 3-Segment Digitigrade Hindleg (thigh -> angled shin -> metatarsus -> paw) ---
    # 1. Thigh (axis-aligned muscular snow-white fox haunch)
    asm.add_bone("hind_thigh", "root", origin=(hind_x, top_y, hind_z))
    asm.add_cube(
        "hind_thigh",
        "hind_thigh_core",
        (hind_x - 2.15, 13.40, hind_z - 2.30),
        (hind_x + 2.15, top_y, hind_z + 2.50),
        material="soft_fur_snow",
        role="limb",
        surface_group="kitsune_fur",
    )
    asm.add_cube(
        "hind_thigh",
        "hind_haunch_fluff",
        (hind_x - 2.15, 16.50, hind_z - 2.30),
        (hind_x + 2.15, 20.45, hind_z + 2.50),
        material="soft_fur_snow",
        inflate=0.24,
        role="armor",
        surface_group="kitsune_fur",
    )

    # 2. Angled Digitigrade Shin / Hock (single rotated cube keeps rotated_solid_cube_pct <= 15%!)
    # Knee pivot tucked inside lower thigh; shaft tilts -28 deg so distal hock sweeps backward (+Z)
    knee_y, knee_z = 13.75, hind_z + 0.45
    shin_ang_deg = -28.0
    shin_rad = math.radians(shin_ang_deg)
    # Local bottom at dy = -5.45 below knee_y: world hock position
    hock_y = knee_y - 5.45 * math.cos(shin_rad)
    hock_z = knee_z - 5.45 * math.sin(shin_rad)

    asm.add_bone("hind_shin", "hind_thigh", origin=(hind_x, knee_y, knee_z))
    asm.add_cube(
        "hind_shin",
        "hind_shin_shaft",
        (hind_x - 1.60, knee_y - 5.75, knee_z - 1.60),
        (hind_x + 1.60, knee_y + 0.90, knee_z + 1.60),
        material="soft_fur_snow",
        rotation=(shin_ang_deg, 0.0, 0.0),
        origin=(hind_x, knee_y, knee_z),
        role="limb",
        td_override=2.5,
        surface_group="kitsune_fur",
    )

    # 3. Digitigrade Metatarsus (tilts +16 deg forward from hock down to ankle)
    meta_ang_deg = 16.0
    meta_rad = math.radians(meta_ang_deg)
    ankle_y = hock_y - 4.45 * math.cos(meta_rad)
    ankle_z = hock_z - 4.45 * math.sin(meta_rad)

    asm.add_bone("hind_metatarsus", "hind_shin", origin=(hind_x, hock_y, hock_z))
    meta_sock_painter = _paint_kitsune_vermilion_sock(fade_start_v=0.22, fade_end_v=0.78, gold_cord_v=0.72)
    asm.add_cube(
        "hind_metatarsus",
        "hind_metatarsus_shaft",
        (hind_x - 1.225, hock_y - 4.65, hock_z - 1.225),
        (hind_x + 1.225, hock_y + 0.85, hock_z + 1.225),
        material="soft_fur_snow",
        rotation=(meta_ang_deg, 0.0, 0.0),
        origin=(hind_x, hock_y, hock_z),
        role="limb",
        td_override=2.5,
        surface_group="kitsune_fur",
        custom_face_painters={
            "north": meta_sock_painter,
            "south": meta_sock_painter,
            "east": meta_sock_painter,
            "west": meta_sock_painter,
        },
    )

    # 4. Flat Grounded Vermilion Hind Paw (axis-aligned, with narrow inner ankle plug)
    paw_top_y = round(ankle_y - 0.10, 4)
    paw_bot_y = round(paw_top_y - 1.80, 4)
    asm.add_bone("hind_paw", "hind_metatarsus", origin=(hind_x, ankle_y, ankle_z))
    asm.add_cube(
        "hind_paw",
        "hind_paw_plug",
        (hind_x - 0.88, paw_top_y - 0.12, ankle_z - 0.88),
        (hind_x + 0.88, paw_top_y + 0.95, ankle_z + 0.88),
        material=vermilion_fur,
        role="limb",
        surface_group="kitsune_paw",
    )
    asm.add_cube(
        "hind_paw",
        "hind_paw_pad",
        (hind_x - 1.40, paw_bot_y, ankle_z - 2.05),
        (hind_x + 1.40, paw_top_y, ankle_z + 1.35),
        material=vermilion_fur,
        role="limb",
        surface_group="kitsune_paw",
    )
    for t_tag, tx0, tx1 in (
        ("outer", hind_x - 1.25, hind_x - 0.12),
        ("inner", hind_x + 0.12, hind_x + 1.25),
    ):
        asm.add_cube(
            "hind_paw",
            f"hind_paw_toe_{t_tag}",
            (tx0, paw_bot_y, ankle_z - 2.85),
            (tx1, paw_bot_y + 1.20, ankle_z - 2.05),
            material=vermilion_fur,
            role="limb",
            surface_group="kitsune_paw",
        )
        cx_t = 0.5 * (tx0 + tx1)
        asm.add_cube(
            "hind_paw",
            f"hind_paw_claw_{t_tag}",
            (cx_t - 0.25, paw_bot_y, ankle_z - 3.35),
            (cx_t + 0.25, paw_bot_y + 0.65, ankle_z - 2.85),
            material=ivory_claw,
            role="armor",
            surface_group="kitsune_claw",
        )

    # flex_test: graceful fox trot (25%) -> deep springy pounce crouch flexing all 3 hindleg joints (55%) -> bound (85%)
    asm.add_animation(
        "flex_test",
        2.0,
        "loop",
        {
            "fore_shoulder": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [-20.0, 0.0, 0.0]),
                    (1.70, [16.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "fore_upper": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [14.0, 0.0, 0.0]),
                    (1.10, [28.0, 0.0, 0.0]),
                    (1.70, [-12.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "fore_lower": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-26.0, 0.0, 0.0]),
                    (1.10, [-54.0, 0.0, 0.0]),
                    (1.70, [-14.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "fore_paw": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [18.0, 0.0, 0.0]),
                    (1.10, [34.0, 0.0, 0.0]),
                    (1.70, [8.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "hind_thigh": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-16.0, 0.0, 0.0]),
                    (1.10, [-30.0, 0.0, 0.0]),
                    (1.70, [18.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "hind_shin": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [24.0, 0.0, 0.0]),
                    (1.10, [44.0, 0.0, 0.0]),
                    (1.70, [-10.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "hind_metatarsus": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-26.0, 0.0, 0.0]),
                    (1.10, [-48.0, 0.0, 0.0]),
                    (1.70, [12.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "hind_paw": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [16.0, 0.0, 0.0]),
                    (1.10, [28.0, 0.0, 0.0]),
                    (1.70, [-12.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Master Limb Set 4: Muscular Crimson-and-Gold Dragon Clawed Forelimb
# ---------------------------------------------------------------------------


def build_limb_04_dragon_clawed_forelimb() -> Dict[str, Any]:
    """Master Limb Set 4: Dragon forelimb with 3 articulated forward-hooked ivory talons + dewclaw."""
    asm = oss.CleanSkinAssembler("limb_04_dragon_clawed_forelimb")

    ivory_talon = {
        "style": "smooth_skin",
        "base_rgb": oss.oklch_to_rgb(0.90, 0.032, 82.0),
        "subsurface": 0.004,
    }
    ivory_tip = {
        "style": "smooth_skin",
        "base_rgb": oss.oklch_to_rgb(0.94, 0.022, 86.0),
        "subsurface": 0.003,
    }

    asm.add_bone("root", None, origin=(0.0, 0.0, 0.0))

    # Shoulder deltoid (single heroic muscular chain)
    asm.add_bone("shoulder", "root", origin=(0.0, 21.00, 0.0))
    asm.add_cube(
        "shoulder",
        "shoulder_deltoid",
        (-3.10, 15.80, -3.00),
        (3.10, 21.00, 3.00),
        material="dragon_scales_crimson",
        role="limb",
        td_override=2.5,
        surface_group="dragon_limb",
        custom_face_painters={"north": _paint_dragon_ventral_gold_scutes},
    )
    asm.add_cube(
        "shoulder",
        "shoulder_scale_crest",
        (-3.10, 17.50, -3.00),
        (3.10, 20.65, 3.00),
        material="dragon_scales_crimson",
        inflate=0.28,
        role="armor",
        td_override=2.5,
        surface_group="dragon_crest",
        custom_face_painters={
            "north": _paint_dragon_gold_ridge_trim,
            "south": _paint_dragon_gold_ridge_trim,
            "east": _paint_dragon_gold_ridge_trim,
            "west": _paint_dragon_gold_ridge_trim,
        },
    )
    asm.add_cube(
        "shoulder",
        "shoulder_dorsal_spine",
        (-0.85, 18.20, 3.28),
        (0.85, 20.60, 4.45),
        material="brushed_metal_gold",
        role="armor",
        surface_group="dragon_gold",
    )

    # Upper arm (narrower 5.0v <= 6.00 - 0.60v tucked +1.40v inside shoulder deltoid)
    asm.add_bone("upper_arm", "shoulder", origin=(0.0, 16.20, -0.30))
    asm.add_cube(
        "upper_arm",
        "upper_arm_muscle",
        (-2.50, 10.40, -2.50),
        (2.50, 17.20, 2.50),
        material="dragon_scales_crimson",
        role="limb",
        td_override=2.5,
        surface_group="dragon_limb",
        custom_face_painters={"north": _paint_dragon_ventral_gold_scutes},
    )
    asm.add_cube(
        "upper_arm",
        "upper_arm_scute_wrap",
        (-2.50, 11.70, -2.50),
        (2.50, 15.10, 2.50),
        material="dragon_scales_crimson",
        inflate=0.24,
        role="armor",
        td_override=2.5,
        surface_group="dragon_crest",
        custom_face_painters={
            "north": _paint_dragon_ventral_gold_scutes,
            "east": _paint_dragon_gold_ridge_trim,
            "west": _paint_dragon_gold_ridge_trim,
            "south": _paint_dragon_gold_ridge_trim,
        },
    )

    # Forearm (narrower 4.1v <= 5.00 - 0.60v tucked +1.40v inside upper_arm)
    # Flexion-biased elbow pivot shifted +0.35v up and -0.40v forward (-Z bend direction)
    asm.add_bone("forearm", "upper_arm", origin=(0.0, 10.75, -0.40))
    asm.add_cube(
        "forearm",
        "forearm_muscle",
        (-2.05, 4.70, -2.05),
        (2.05, 11.80, 2.05),
        material="dragon_scales_crimson",
        role="limb",
        td_override=2.5,
        surface_group="dragon_limb",
        custom_face_painters={"north": _paint_dragon_ventral_gold_scutes},
    )
    asm.add_cube(
        "forearm",
        "forearm_bracer_scales",
        (-2.05, 5.40, -2.05),
        (2.05, 9.35, 2.05),
        material="dragon_scales_crimson",
        inflate=0.26,
        role="armor",
        td_override=2.5,
        surface_group="dragon_crest",
        custom_face_painters={
            "north": _paint_dragon_ventral_gold_scutes,
            "east": _paint_dragon_gold_ridge_trim,
            "west": _paint_dragon_gold_ridge_trim,
            "south": _paint_dragon_gold_ridge_trim,
        },
    )
    # Flush rear ulnar dragon spur ridge
    asm.add_cube(
        "forearm",
        "forearm_ulnar_spur",
        (-0.55, 6.20, 2.31),
        (0.55, 9.10, 3.45),
        material="brushed_metal_gold",
        role="armor",
        surface_group="dragon_gold",
    )

    # Sculpted Wrist & Dragon Palm
    asm.add_bone("wrist", "forearm", origin=(0.0, 4.95, -0.20))
    asm.add_cube(
        "wrist",
        "wrist_plug",
        (-1.60, 4.58, -1.60),
        (1.60, 5.95, 1.60),
        material="dragon_scales_crimson",
        role="limb",
        surface_group="dragon_limb",
    )
    asm.add_cube(
        "wrist",
        "claw_palm",
        (-2.40, 2.40, -2.80),
        (2.40, 4.70, 1.80),
        material="dragon_scales_crimson",
        role="limb",
        td_override=2.5,
        surface_group="dragon_limb",
        custom_face_painters={"north": _paint_dragon_ventral_gold_scutes},
    )
    asm.add_cube(
        "wrist",
        "wrist_gold_band",
        (-2.40, 3.55, -2.80),
        (2.40, 4.45, 1.80),
        material="brushed_metal_gold",
        inflate=0.20,
        role="armor",
        surface_group="dragon_gold",
    )

    # 3 Articulated Forward-Hooked Ivory Talons (children of wrist; tucked knuckle plugs)
    talon_specs = (
        ("talon_l", -1.65, 1.85),
        ("talon_mid", 0.00, 2.15),
        ("talon_r", 1.65, 1.85),
    )
    for t_name, tx, reach in talon_specs:
        asm.add_bone(t_name, "wrist", origin=(tx, 3.30, -2.70))
        # Crimson knuckle phalanx tucked +0.60v inside claw_palm (1.15v <= 2.30 - 0.35v -> 0 jam!)
        asm.add_cube(
            t_name,
            f"{t_name}_knuckle",
            (tx - 0.575, 2.60, -2.80 - reach * 0.58),
            (tx + 0.575, 3.90, -2.20),
            material="dragon_scales_crimson",
            role="limb",
            surface_group="dragon_limb",
        )
        z_knuck_front = -2.80 - reach * 0.58
        z_shaft_front = z_knuck_front - reach * 0.65
        # Ivory upper claw arch flush on knuckle front
        asm.add_cube(
            t_name,
            f"{t_name}_ivory_arch",
            (tx - 0.44, 2.75, z_shaft_front),
            (tx + 0.44, 3.75, z_knuck_front),
            material=ivory_talon,
            role="armor",
            surface_group="dragon_talon",
        )
        # Forward-hooked downward ivory razor tip flush beneath front of ivory arch
        asm.add_cube(
            t_name,
            f"{t_name}_ivory_hook",
            (tx - 0.34, 1.35, z_shaft_front - 0.55),
            (tx + 0.34, 2.75, z_shaft_front + 0.45),
            material=ivory_tip,
            role="armor",
            surface_group="dragon_talon",
        )

    # Articulated Rear/Inner Dewclaw (child of wrist, tucked knuckle plug on +X/+Z flank)
    asm.add_bone("dewclaw", "wrist", origin=(2.35, 3.25, 0.35))
    asm.add_cube(
        "dewclaw",
        "dewclaw_knuckle",
        (1.85, 2.65, -0.20),
        (3.25, 3.75, 0.90),
        material="dragon_scales_crimson",
        role="limb",
        surface_group="dragon_limb",
    )
    asm.add_cube(
        "dewclaw",
        "dewclaw_ivory_spur",
        (3.25, 2.70, -0.10),
        (4.15, 3.60, 0.80),
        material=ivory_talon,
        role="armor",
        surface_group="dragon_talon",
    )
    asm.add_cube(
        "dewclaw",
        "dewclaw_ivory_tip",
        (3.60, 1.65, -0.02),
        (4.25, 2.70, 0.72),
        material=ivory_tip,
        role="armor",
        surface_group="dragon_talon",
    )

    # flex_test: wind-up spread (25%) -> fierce claw-swipe -66 deg + downward talon grasp (55%) -> follow-through (85%)
    asm.add_animation(
        "flex_test",
        2.0,
        "loop",
        {
            "shoulder": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-14.0, 0.0, 0.0]),
                    (1.10, [-20.0, 0.0, 0.0]),
                    (1.70, [14.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "upper_arm": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [-10.0, 0.0, 0.0]),
                    (1.70, [10.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "forearm": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-34.0, 0.0, 0.0]),
                    (1.10, [-66.0, 0.0, 0.0]),
                    (1.70, [-20.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "wrist": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [24.0, 0.0, 0.0]),
                    (1.70, [8.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "talon_l": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [44.0, 0.0, 0.0]),
                    (1.70, [18.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "talon_mid": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-14.0, 0.0, 0.0]),
                    (1.10, [48.0, 0.0, 0.0]),
                    (1.70, [20.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "talon_r": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [-12.0, 0.0, 0.0]),
                    (1.10, [44.0, 0.0, 0.0]),
                    (1.70, [18.0, 0.0, 0.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
            "dewclaw": {
                "rotation": [
                    (0.00, [0.0, 0.0, 0.0]),
                    (0.50, [0.0, 0.0, -10.0]),
                    (1.10, [0.0, 0.0, 32.0]),
                    (1.70, [0.0, 0.0, 12.0]),
                    (2.00, [0.0, 0.0, 0.0]),
                ]
            },
        },
    )
    return asm.build()


# ---------------------------------------------------------------------------
# Lab 2 Registry, Dynamic Joint Gap Verifier, Hard Gates, and Export Runner
# ---------------------------------------------------------------------------


LAB_2_LIMBS: Tuple[LimbAssetSpec, ...] = (
    LimbAssetSpec(
        name="limb_01_slender_robe_arm_and_boot_leg",
        lab_id=LAB_ID,
        builder=build_limb_01_slender_robe_arm_and_boot_leg,
        focus_bones=("arm_upper", "arm_forearm", "arm_hand", "leg_thigh", "leg_shin", "leg_boot"),
        anim_clip="flex_test",
        backdrop="auto",
        description="Slender silk-robed humanoid arm (-68 deg elbow) and heeled laced-boot leg (+65 deg knee) with nested inner joint plugs.",
        expected_peak_flex_deg=68.0,
    ),
    LimbAssetSpec(
        name="limb_02_paladin_gauntlet_and_greave",
        lab_id=LAB_ID,
        builder=build_limb_02_paladin_gauntlet_and_greave,
        focus_bones=("arm_upper", "arm_forearm", "arm_hand", "gauntlet_fingers", "leg_thigh", "leg_shin", "leg_boot"),
        anim_clip="flex_test",
        backdrop="auto",
        description="Heroic paladin ivory-and-gold pauldron, sapphire-gemmed gauntlet (-65 deg), and knee-cop greave + sabaton (+60 deg).",
        expected_peak_flex_deg=65.0,
    ),
    LimbAssetSpec(
        name="limb_03_kitsune_digitigrade_legs",
        lab_id=LAB_ID,
        builder=build_limb_03_kitsune_digitigrade_legs,
        focus_bones=(
            "fore_shoulder",
            "fore_upper",
            "fore_lower",
            "fore_paw",
            "hind_thigh",
            "hind_shin",
            "hind_metatarsus",
            "hind_paw",
        ),
        anim_clip="flex_test",
        backdrop="auto",
        description="Snow-white to shrine-vermilion kitsune foreleg and 3-segment digitigrade hindleg flexing cleanly through fox trot and pounce.",
        expected_peak_flex_deg=54.0,
    ),
    LimbAssetSpec(
        name="limb_04_dragon_clawed_forelimb",
        lab_id=LAB_ID,
        builder=build_limb_04_dragon_clawed_forelimb,
        focus_bones=("shoulder", "upper_arm", "forearm", "wrist", "talon_l", "talon_mid", "talon_r", "dewclaw"),
        anim_clip="flex_test",
        backdrop="auto",
        description="Muscular crimson-and-gold dragon forelimb (-66 deg swipe) with 3 articulated forward-hooked ivory talons and dewclaw.",
        expected_peak_flex_deg=66.0,
    ),
)


def audit_dynamic_limb_articulation(
    bbmodel: Mapping[str, Any],
    clip_name: str = "flex_test",
    sample_count: int = 21,
) -> Dict[str, Any]:
    """Audit exact parent-child OBB joint cohesion across deep flexion frames + omni_model_judge."""
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".bbmodel", delete=False, encoding="utf-8") as tf:
            json.dump(bbmodel, tf)
            tmp_path = Path(tf.name)

        model = obr.load_model(tmp_path)
        clip = obr._resolve_clip(model, clip_name)

        bone_cubes: Dict[int, List[obr.CubePart]] = defaultdict(list)
        for cube in model.cubes:
            bname = model.bones[cube.bone_idx].name if 0 <= cube.bone_idx < len(model.bones) else ""
            if oc._is_floating_vfx_bone_name(bname) or oc._is_floating_vfx_bone_name(cube.name):
                continue
            bone_cubes[cube.bone_idx].append(cube)

        eval_joints: List[Tuple[int, int]] = []
        for bi in sorted(bone_cubes.keys()):
            if bi <= 0 or bi >= len(model.bones):
                continue
            pi = model.bones[bi].parent_idx
            hops = 0
            while pi > 0 and pi not in bone_cubes and hops < 2:
                pi = model.bones[pi].parent_idx
                hops += 1
            if pi > 0 and pi in bone_cubes:
                eval_joints.append((pi, bi))

        # Sample dense grid plus exact 25% / 55% / 85% contact-sheet timestamps
        if clip is not None and clip.length > 1e-6:
            clen = float(clip.length)
            t_set = {round(clen * k / max(1, sample_count - 1), 4) for k in range(sample_count)}
            t_set.update({round(clen * 0.25, 4), round(clen * 0.55, 4), round(clen * 0.85, 4)})
            times = sorted(t_set)
        else:
            times = [0.0]

        rest_max_gap = 0.0
        dyn_max_gap = 0.0
        peak_55_max_gap = 0.0
        per_joint_max: Dict[str, float] = {}

        t_55 = round(float(clip.length) * 0.55, 4) if (clip is not None and clip.length > 1e-6) else 0.0

        for t_sec in times:
            wm, am = obr.evaluate_bone_matrices(model, clip if t_sec > 0.0 else None, t_sec)
            posed: Dict[int, List[oc.OBB]] = {}
            for pi, bi in eval_joints:
                if not (am[pi] and am[bi]):
                    continue
                if pi not in posed:
                    posed[pi] = [omj._cube_world_obb(c, wm[pi]) for c in bone_cubes[pi]]
                if bi not in posed:
                    posed[bi] = [omj._cube_world_obb(c, wm[bi]) for c in bone_cubes[bi]]
                min_sep = float("inf")
                for po in posed[pi]:
                    for co in posed[bi]:
                        d = float(oc._obb_separation_distance(po, co))
                        if d < min_sep:
                            min_sep = d
                            if min_sep <= 1e-6:
                                break
                    if min_sep <= 1e-6:
                        break
                if not math.isfinite(min_sep):
                    min_sep = 0.0
                jkey = f"{model.bones[pi].name}->{model.bones[bi].name}"
                per_joint_max[jkey] = max(per_joint_max.get(jkey, 0.0), min_sep)
                if t_sec == 0.0:
                    rest_max_gap = max(rest_max_gap, min_sep)
                dyn_max_gap = max(dyn_max_gap, min_sep)
                if abs(t_sec - t_55) <= 1e-3:
                    peak_55_max_gap = max(peak_55_max_gap, min_sep)

        # Also invoke omni_model_judge's animated air-gap counter directly
        anim_air_gaps = omj._count_animated_joint_air_gaps(model, set(), clip, threshold=0.05)

        # Compute max absolute bone flexion angle reached in the clip
        max_flex_deg = 0.0
        if clip is not None:
            for am_data in clip.animators_by_uuid.values():
                for kf in am_data.channels.get("rotation") or []:
                    for pt in (kf.pre, kf.post):
                        for axis_val in pt:
                            try:
                                max_flex_deg = max(max_flex_deg, abs(float(axis_val)))
                            except (TypeError, ValueError):
                                pass

        return {
            "joint_count": len(eval_joints),
            "rest_joint_gap_max": round(rest_max_gap, 4),
            "dynamic_joint_gap_max": round(dyn_max_gap, 4),
            "peak_flex_55pct_gap_max": round(peak_55_max_gap, 4),
            "judge_anim_air_gaps_gt_005v": int(anim_air_gaps),
            "max_flex_angle_deg": round(max_flex_deg, 2),
            "per_joint_max_gap": {k: round(v, 4) for k, v in sorted(per_joint_max.items())},
        }
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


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


def evaluate_limb_hard_gates(
    clean_audit: Mapping[str, Any],
    obb_audit: Mapping[str, Any],
    dynamic_audit: Mapping[str, Any],
) -> Dict[str, bool]:
    """Check Lab 2 strict quantitative topology, smooth-skin, and deep-bend joint gates."""
    return {
        "zero_cube_jams": int(clean_audit.get("exterior_cube_jam_pairs", 999)) == 0,
        "zero_jam_per_cube": float(clean_audit.get("jam_per_cube", 999.0)) == 0.0,
        "rotated_solid_le_25pct": float(clean_audit.get("rotated_solid_cube_pct", 999.0)) <= 25.0,
        "skin_adj_dl_le_0025": float(clean_audit.get("skin_adj_dl", 999.0)) <= 0.025,
        "skin_border_dl_le_0015": abs(float(clean_audit.get("skin_border_dl", 999.0))) <= 0.015,
        "skin_hf_noise_le_15": float(clean_audit.get("skin_hf_noise_e4", 999.0)) <= 15.0,
        "clean_skin_score_ge_92": float(clean_audit.get("clean_skin_score", 0.0)) >= 92.0,
        "zero_coplanar_zfights": int(obb_audit.get("coplanar_zfight_pairs", 999)) == 0,
        "single_connected_component": int((obb_audit.get("csg_welding_audit") or {}).get("disconnected_components", 99)) == 1,
        "dynamic_joint_gap_le_005v": float(dynamic_audit.get("dynamic_joint_gap_max", 999.0)) <= 0.05,
        "peak_55pct_gap_le_005v": float(dynamic_audit.get("peak_flex_55pct_gap_max", 999.0)) <= 0.05,
        "zero_judge_anim_air_gaps": int(dynamic_audit.get("judge_anim_air_gaps_gt_005v", 999)) == 0,
    }


def build_and_render_limb_asset(
    spec: LimbAssetSpec,
    out_dir: Union[str, Path],
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Build, audit, export, and render 480x480 macro bend-test sheet + GIFs for one limb asset."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    bb = spec.builder()
    clean_audit = oss.audit_clean_topology_and_skin(bb)
    obb_audit = oc.audit_obb_geometry(bb)
    dynamic_audit = audit_dynamic_limb_articulation(bb, clip_name=spec.anim_clip)
    hard_gates = evaluate_limb_hard_gates(clean_audit, obb_audit, dynamic_audit)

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
        "dynamic_articulation_audit": dynamic_audit,
        "hard_gates": hard_gates,
        "all_hard_gates_passed": all(hard_gates.values()),
    }


def run_limbs_lab(
    out_dir: Optional[Union[str, Path]] = None,
    render_size: int = 480,
    render_gifs: bool = True,
    gif_frames: int = 24,
) -> Dict[str, Any]:
    """Execute Lab 2 (v92_limbs_lab) across all 4 master limb sets and emit manifest JSON."""
    target_dir = Path(out_dir) if out_dir is not None else (DEFAULT_TRAINING_ROOT / LAB_ID)
    target_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    for spec in LAB_2_LIMBS:
        results.append(
            build_and_render_limb_asset(
                spec,
                target_dir,
                render_size=render_size,
                render_gifs=render_gifs,
                gif_frames=gif_frames,
            )
        )

    manifest: Dict[str, Any] = {
        "lab_id": LAB_ID,
        "asset_count": len(results),
        "all_passed": all(r["all_hard_gates_passed"] for r in results),
        "assets": results,
    }
    manifest_path = target_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OmniFactory Wave v9.2 Lab 2: Limbs & Joint Articulation Studio")
    parser.add_argument("--out-dir", default=None, help="Override output directory.")
    parser.add_argument("--size", type=int, default=480, help="Panel/GIF resolution in pixels.")
    parser.add_argument("--no-gifs", action="store_true", help="Skip turntable and action GIF export.")
    parser.add_argument("--gif-frames", type=int, default=24, help="Frames per rendered GIF.")
    args = parser.parse_args(argv)

    manifest = run_limbs_lab(
        out_dir=args.out_dir,
        render_size=args.size,
        render_gifs=not args.no_gifs,
        gif_frames=args.gif_frames,
    )
    for item in manifest["assets"]:
        ca = item["clean_skin_audit"]
        ob = item["obb_audit"]
        da = item["dynamic_articulation_audit"]
        print(
            f"[{item['name']}] pass={item['all_hard_gates_passed']} "
            f"score={ca['clean_skin_score']} jam={ca['exterior_cube_jam_pairs']} "
            f"rot={ca['rotated_solid_cube_pct']}% adj_dL={ca['skin_adj_dl']} "
            f"bdr_dL={ca['skin_border_dl']} hf={ca['skin_hf_noise_e4']} "
            f"zfight={ob['coplanar_zfight_pairs']} comps={ob['disconnected_components']} "
            f"dyn_gap={da['dynamic_joint_gap_max']}v peak_deg={da['max_flex_angle_deg']}"
        )
        if not item["all_hard_gates_passed"]:
            failed = [k for k, v in item["hard_gates"].items() if not v]
            print(f"  FAILED GATES: {failed}")
            if ca.get("jam_examples"):
                print(f"  JAM EXAMPLES: {ca['jam_examples']}")
    print(f"Manifest saved: {manifest['manifest_path']}")
    return 0 if manifest["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

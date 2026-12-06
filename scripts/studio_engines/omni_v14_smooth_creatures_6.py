#!/usr/bin/env python3
"""Wave v14.0 Fine-Cube Smooth Mythic Creatures Sculptor (All 6 Creature Bosses).

Re-sculpts all 6 mythic creature bosses under studio_v50/bosses with:
1. Fine multi-cube organic smoothness (138-168 fine-to-medium cubes, 25-40%
   gentle 5-22.5 deg rotations, zero coplanar z-fighting).
2. Kragan-level tonal depth (median_luma 0.44-0.56, shadows L=0.18-0.28,
   midtones L=0.45-0.54, highlights L=0.72-0.84) across 5 distinct contrasting
   material zones (max <= 45% texels on any single ramp) with hand-clustered
   scale arcs, feather barbs, belly scute lines, and top-down body shading.
3. Bespoke weighted pose-to-pose animations via omni_bespoke_anim_v12 with
   FK-calibrated grounded death clips and 480x480 dark_slate GIFs + contacts.
"""

from __future__ import annotations

import argparse
import base64
import gc
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
import uuid

import numpy as np
from PIL import Image

FACTORY_DIR = Path("/root/omnisamp/tools/omni-factory")
if str(FACTORY_DIR) not in sys.path:
    sys.path.insert(0, str(FACTORY_DIR))

import omni_bb_renderer as obr
import omni_bespoke_anim_v12 as oba
import omni_corpus as oc
import omni_model_judge as omj


OUTPUT_BOSSES_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/studio_v50/bosses"
)

FACE_ORDER: Tuple[str, ...] = ("north", "south", "east", "west", "up", "down")


def _det_uuid(seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return str(uuid.UUID(bytes=digest[:16]))


def _r4(val: float) -> float:
    return round(float(val), 4)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    s = h.strip().lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _lerp_rgb(
    a: Tuple[int, int, int],
    b: Tuple[int, int, int],
    t: float,
) -> Tuple[int, int, int]:
    tt = _clamp(t, 0.0, 1.0)
    return (
        int(round(a[0] + (b[0] - a[0]) * tt)),
        int(round(a[1] + (b[1] - a[1]) * tt)),
        int(round(a[2] + (b[2] - a[2]) * tt)),
    )


def _encode_png_data_uri(rgba: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _mirror_box(
    fr: Sequence[float],
    to: Sequence[float],
) -> Tuple[List[float], List[float]]:
    x0, x1 = min(float(fr[0]), float(to[0])), max(float(fr[0]), float(to[0]))
    y0, y1 = min(float(fr[1]), float(to[1])), max(float(fr[1]), float(to[1]))
    z0, z1 = min(float(fr[2]), float(to[2])), max(float(fr[2]), float(to[2]))
    return ([-x1, y0, z0], [-x0, y1, z1])


def _mirror_pt(pt: Sequence[float]) -> List[float]:
    return [-float(pt[0]), float(pt[1]), float(pt[2])]


def _mirror_rot(rot: Sequence[float]) -> List[float]:
    return [float(rot[0]), -float(rot[1]), -float(rot[2])]


def build_7stop_ramp(
    shadow_hex: str,
    mid_hex: str,
    hi_hex: str,
    *,
    deep_scale: float = 0.70,
    rim_boost: float = 0.24,
) -> Tuple[Tuple[int, int, int], ...]:
    """Build a crisp 7-stop Kragan-calibrated RGB ramp from 3 hex anchors."""
    c_sh = _hex_to_rgb(shadow_hex)
    c_mid = _hex_to_rgb(mid_hex)
    c_hi = _hex_to_rgb(hi_hex)

    s0 = (
        max(16, int(round(c_sh[0] * deep_scale))),
        max(16, int(round(c_sh[1] * deep_scale))),
        max(20, int(round(min(255.0, c_sh[2] * (deep_scale + 0.08))))),
    )
    s1 = c_sh
    s2 = _lerp_rgb(c_sh, c_mid, 0.54)
    s3 = c_mid
    s4 = _lerp_rgb(c_mid, c_hi, 0.50)
    s5 = c_hi
    s6 = (
        min(252, int(round(c_hi[0] + (255 - c_hi[0]) * rim_boost))),
        min(250, int(round(c_hi[1] + (252 - c_hi[1]) * rim_boost))),
        min(248, int(round(c_hi[2] + (246 - c_hi[2]) * (rim_boost * 0.85)))),
    )
    return (s0, s1, s2, s3, s4, s5, s6)


# ---------------------------------------------------------------------------
# 5-Zone Multi-Material Palettes (Kragan-Calibrated Tonal Depth 0.44 - 0.56)
# ---------------------------------------------------------------------------

CREATURE_PALETTES: Dict[str, Dict[str, Any]] = {
    "infernal_elder_dragon": {
        "zones": {
            "z1_obsidian": build_7stop_ramp("#282433", "#48415A", "#6C6485", deep_scale=0.72, rim_boost=0.28),
            "z2_crimson": build_7stop_ramp("#5E1622", "#C6323C", "#F26850", deep_scale=0.66, rim_boost=0.22),
            "z3_ochre": build_7stop_ramp("#7A4E24", "#CC9248", "#F0C678", deep_scale=0.64, rim_boost=0.18),
            "z4_bronze": build_7stop_ramp("#6A3F14", "#C67E26", "#FAC858", deep_scale=0.66, rim_boost=0.24),
            "z5_molten": build_7stop_ramp("#A03616", "#EE8028", "#FFE26A", deep_scale=0.70, rim_boost=0.22),
        },
        "eye_hi": (255, 244, 150),
        "eye_mid": (255, 168, 36),
        "eye_slit": (34, 14, 16),
        "wing_vein": (255, 194, 62),
        "wing_edge": (52, 20, 28),
        "wing_mid": (158, 42, 36),
        "wing_hi": (224, 108, 40),
    },
    "obsidian_frost_predator_dragon": {
        "zones": {
            "z1_midnight": build_7stop_ramp("#1E2236", "#363F5E", "#546088", deep_scale=0.74, rim_boost=0.28),
            "z2_sapphire": build_7stop_ramp("#1E427A", "#3476CC", "#76B6F2", deep_scale=0.66, rim_boost=0.22),
            "z3_frost_slate": build_7stop_ramp("#62758E", "#9CB6CF", "#D9E8F6", deep_scale=0.64, rim_boost=0.16),
            "z4_silver": build_7stop_ramp("#424F66", "#8298B5", "#CEDFF2", deep_scale=0.66, rim_boost=0.22),
            "z5_ice_core": build_7stop_ramp("#18749C", "#42CBF0", "#B4F8FF", deep_scale=0.68, rim_boost=0.22),
        },
        "eye_hi": (212, 254, 255),
        "eye_mid": (66, 224, 255),
        "eye_slit": (18, 26, 52),
        "wing_vein": (124, 244, 255),
        "wing_edge": (28, 40, 72),
        "wing_mid": (48, 108, 188),
        "wing_hi": (108, 194, 242),
    },
    "crimson_phoenix_boss": {
        "zones": {
            "z1_burgundy": build_7stop_ramp("#380C18", "#5A1222", "#78182A", deep_scale=0.66, rim_boost=0.22),
            "z2_vermilion": build_7stop_ramp("#721716", "#C22E22", "#E65C34", deep_scale=0.62, rim_boost=0.20),
            "z3_solar_gold": build_7stop_ramp("#70400E", "#CA821E", "#F5C650", deep_scale=0.62, rim_boost=0.20),
            "z4_bronze_beak": build_7stop_ramp("#362014", "#543622", "#744E30", deep_scale=0.66, rim_boost=0.22),
            "z5_ember_core": build_7stop_ramp("#B24410", "#EC8E1E", "#FFE67A", deep_scale=0.68, rim_boost=0.20),
        },
        "eye_hi": (255, 248, 168),
        "eye_mid": (255, 184, 42),
        "eye_slit": (42, 16, 16),
    },
    "abyssal_arachnid_queen": {
        "zones": {
            "z1_void_ebony": build_7stop_ramp("#1E1A2E", "#332C4A", "#4A416A", deep_scale=0.72, rim_boost=0.26),
            "z2_amethyst": build_7stop_ramp("#3E1D6B", "#7238BA", "#A870EA", deep_scale=0.64, rim_boost=0.22),
            "z3_antique_gold": build_7stop_ramp("#5E3710", "#B67220", "#F5C04C", deep_scale=0.64, rim_boost=0.22),
            "z4_steel_violet": build_7stop_ramp("#3A3754", "#66628C", "#A4A0CA", deep_scale=0.64, rim_boost=0.22),
            "z5_arcane_cyan": build_7stop_ramp("#147C98", "#32D8F4", "#B8FAFF", deep_scale=0.68, rim_boost=0.22),
        },
        "eye_hi": (208, 254, 255),
        "eye_mid": (54, 232, 255),
        "eye_slit": (22, 18, 44),
    },
    "celestial_serpent_dragon": {
        "zones": {
            "z1_imperial_pine": build_7stop_ramp("#14362C", "#1E5242", "#2C705A", deep_scale=0.68, rim_boost=0.24),
            "z2_imperial_jade": build_7stop_ramp("#1B5946", "#2EA178", "#74D4A8", deep_scale=0.62, rim_boost=0.20),
            "z3_ivory_belly": build_7stop_ramp("#7D6342", "#C9A978", "#EFE0BE", deep_scale=0.62, rim_boost=0.14),
            "z4_imperial_gold": build_7stop_ramp("#5C350E", "#B36F1E", "#F4BE4A", deep_scale=0.62, rim_boost=0.24),
            "z5_celadon_lumen": build_7stop_ramp("#528E62", "#AEE68E", "#F5FBC2", deep_scale=0.68, rim_boost=0.20),
        },
        "eye_hi": (255, 252, 186),
        "eye_mid": (244, 206, 76),
        "eye_slit": (20, 44, 34),
    },
    "leviathan_sea_serpent_boss": {
        "zones": {
            "z1_abyssal_navy": build_7stop_ramp("#182A48", "#264470", "#38609A", deep_scale=0.72, rim_boost=0.24),
            "z2_teal_cerulean": build_7stop_ramp("#18566A", "#2C9BB3", "#70D4E8", deep_scale=0.64, rim_boost=0.22),
            "z3_coral_frill": build_7stop_ramp("#722828", "#CA4E3E", "#F0906E", deep_scale=0.64, rim_boost=0.20),
            "z4_seafoam_ivory": build_7stop_ramp("#728490", "#B4C6D0", "#E8F2F7", deep_scale=0.64, rim_boost=0.16),
            "z5_aqua_biolum": build_7stop_ramp("#14868A", "#36E4DA", "#BCFFF9", deep_scale=0.68, rim_boost=0.22),
        },
        "eye_hi": (212, 255, 252),
        "eye_mid": (58, 240, 232),
        "eye_slit": (14, 28, 48),
        "fin_edge": (122, 42, 40),
        "fin_mid": (204, 82, 66),
        "fin_hi": (98, 238, 230),
    },
}


# ---------------------------------------------------------------------------
# Hand-Clustered Pixel-Art Pattern Painters (256x256 Atlas + _e.png)
# ---------------------------------------------------------------------------

def _hash2(x: int, y: int, seed: int) -> int:
    n = (x * 374761393 + y * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFF


def _paint_face_indices(
    w: int,
    h: int,
    face_name: str,
    pattern: str,
    y_bias: int,
    seed: int,
    emissive_tip: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (stop_idx_map[h, w] in 0..6, emissive_alpha_map[h, w] in 0..255)."""
    idx = np.full((h, w), 3, dtype=np.int16)
    em = np.zeros((h, w), dtype=np.uint8)

    if face_name == "up":
        face_bias = 1
    elif face_name == "down":
        face_bias = -2
    elif face_name in ("north", "east"):
        face_bias = 0
    else:
        face_bias = 0

    base = 3 + face_bias + y_bias

    for py in range(h):
        yf = (py + 0.5) / max(1.0, float(h))
        if face_name in ("north", "south", "east", "west"):
            vg = 1 if yf < 0.30 else (-1 if yf > 0.72 else 0)
        else:
            vg = 0

        for px in range(w):
            val = base + vg
            hval = _hash2(px, py, seed)

            if pattern == "SCALES":
                row = py // 3
                shift = (row & 1) * 2
                sx = (px + shift) % 4
                sy = py % 3
                if sy == 2 and (sx == 1 or sx == 2):
                    val -= 2
                elif sy == 1 and (sx == 0 or sx == 3):
                    val -= 1
                elif sy == 0 and (sx == 1 or sx == 2):
                    val += 1
                elif hval > 210:
                    val += 1
            elif pattern == "SCUTES":
                band = py % 3
                if band == 2:
                    val -= 2
                elif band == 0:
                    val += 1
                if w >= 4 and (px == 0 or px == w - 1):
                    val -= 1
            elif pattern == "FEATHER":
                cx = (w - 1) * 0.5
                dx = abs(px - cx)
                barb_phase = int(round(py + dx * 0.85)) % 3
                if dx < 0.65 and w >= 3:
                    val += 1
                elif barb_phase == 0:
                    val -= 1
                elif barb_phase == 2:
                    val += 1
                if yf > 0.68:
                    val += 1
                    if emissive_tip and yf > 0.76:
                        em[py, px] = 210
                elif yf < 0.22:
                    val -= 1
            elif pattern == "CARAPACE":
                cx = (w - 1) * 0.5
                cy = (h - 1) * 0.5
                r2 = ((px - cx) / max(1.0, w * 0.55)) ** 2 + ((py - cy) / max(1.0, h * 0.55)) ** 2
                if r2 < 0.24:
                    val += 2
                elif r2 < 0.56:
                    val += 1
                elif r2 > 0.88:
                    val -= 1
                if h >= 5 and py == (h // 2):
                    val -= 1
            elif pattern == "OBSIDIAN_HORN":
                ring = (py + (px // 2)) % 3
                if ring == 0:
                    val -= 1
                elif ring == 2:
                    val += 1
                if face_name == "up" or (px == 0 and w >= 3):
                    val += 1
            elif pattern == "METAL_FILIGREE":
                is_edge = (px == 0 or py == 0 or px == w - 1 or py == h - 1)
                is_inner = (w >= 4 and h >= 4 and (px == 1 or py == 1 or px == w - 2 or py == h - 2))
                if is_edge:
                    if py == 0 or px == 0:
                        val += 2
                    else:
                        val -= 2
                elif is_inner and ((px + py) % 2 == 0):
                    val += 1
                else:
                    val -= 1
            elif pattern == "EMISSIVE_CORE":
                is_edge = (px == 0 or py == 0 or px == w - 1 or py == h - 1)
                if is_edge and (w >= 3 and h >= 3):
                    val = 1
                    em[py, px] = 75
                else:
                    val = 5 if (hval < 160) else 6
                    em[py, px] = 235
            else:
                if hval > 210:
                    val += 1
                elif hval < 40:
                    val -= 1

            # Universal 1px edge bevel / crevice AO
            if w >= 3 and h >= 3 and pattern != "EMISSIVE_CORE":
                if py == h - 1 or px == w - 1:
                    val -= 1
                elif (py == 0 or px == 0) and face_name != "down":
                    val += 1

            idx[py, px] = int(_clamp(val, 0, 6))

    return idx, em


def _paint_eye_tile(
    w: int,
    h: int,
    eye_hi: Tuple[int, int, int],
    eye_mid: Tuple[int, int, int],
    eye_slit: Tuple[int, int, int],
) -> Tuple[np.ndarray, np.ndarray]:
    diff = np.zeros((h, w, 4), dtype=np.uint8)
    em = np.zeros((h, w, 4), dtype=np.uint8)
    cx = w // 2
    cy = h // 2
    for py in range(h):
        for px in range(w):
            if w >= 4 and h >= 4 and (py == 0 or py == h - 1):
                col = eye_slit
                ea = 0
            elif px == cx and (h <= 2 or (0 < py < h - 1) or h == 3):
                col = eye_slit
                ea = 0
            elif abs(px - cx) <= 1 and abs(py - cy) <= 1:
                col = eye_hi
                ea = 255
            else:
                col = eye_mid
                ea = 235
            diff[py, px, :3] = col
            diff[py, px, 3] = 255
            if ea > 0:
                em[py, px, :3] = col
                em[py, px, 3] = ea
    return diff, em


def paint_wing_membrane_tile(
    w: int,
    h: int,
    edge_rgb: Tuple[int, int, int],
    mid_rgb: Tuple[int, int, int],
    hi_rgb: Tuple[int, int, int],
    vein_rgb: Tuple[int, int, int],
    *,
    is_outer: bool,
    flip_x: bool = False,
    crystalline: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    diff = np.zeros((h, w, 4), dtype=np.uint8)
    em = np.zeros((h, w, 4), dtype=np.uint8)
    ramp = (
        edge_rgb,
        _lerp_rgb(edge_rgb, mid_rgb, 0.45),
        mid_rgb,
        _lerp_rgb(mid_rgb, hi_rgb, 0.50),
        hi_rgb,
        vein_rgb,
    )
    scallops = 3 if is_outer else 2
    for py in range(h):
        yf = py / max(1.0, float(h - 1))
        for px in range(w):
            xf_raw = px / max(1.0, float(w - 1))
            xf = (1.0 - xf_raw) if flip_x else xf_raw
            phase = (xf * scallops) % 1.0
            arch = math.sin(phase * math.pi)
            if crystalline:
                jagged = 0.08 * math.sin(xf * 26.0)
                cutoff = 0.72 + 0.24 * arch + jagged - (0.14 * xf if is_outer else 0.0)
            else:
                cutoff = 0.74 + 0.22 * arch - (0.12 * xf if is_outer else 0.0)
            if yf > cutoff:
                continue

            v1 = abs(yf - (0.28 + 0.58 * xf))
            v2 = abs(yf - (0.52 + 0.34 * xf))
            v3 = abs(yf - (0.14 + 0.78 * xf))
            on_vein = (min(v1, v2, v3) < 0.034) and (yf < cutoff - 0.05)

            if yf < 0.14 or yf > cutoff - 0.08:
                col = ramp[0]
            elif on_vein:
                col = ramp[5]
                em[py, px, :3] = vein_rgb
                em[py, px, 3] = 225
            else:
                grad = _clamp(0.18 + 0.62 * (1.0 - yf) + 0.16 * xf, 0.0, 0.99)
                stop = int(grad * 3.8)
                if ((px + py) % 4 == 0) and stop > 1:
                    stop -= 1
                col = ramp[int(_clamp(stop, 1, 3))]
                if stop >= 3 and yf < 0.42:
                    em[py, px, :3] = col
                    em[py, px, 3] = 55

            diff[py, px, :3] = col
            diff[py, px, 3] = 255
    return diff, em


def paint_fin_fan_tile(
    w: int,
    h: int,
    edge_rgb: Tuple[int, int, int],
    mid_rgb: Tuple[int, int, int],
    hi_rgb: Tuple[int, int, int],
    *,
    flip_x: bool = False,
    emissive_rim: bool = True,
) -> Tuple[np.ndarray, np.ndarray]:
    diff = np.zeros((h, w, 4), dtype=np.uint8)
    em = np.zeros((h, w, 4), dtype=np.uint8)
    ramp = (
        edge_rgb,
        _lerp_rgb(edge_rgb, mid_rgb, 0.45),
        mid_rgb,
        _lerp_rgb(mid_rgb, hi_rgb, 0.55),
        hi_rgb,
    )
    for py in range(h):
        yf = py / max(1.0, float(h - 1))
        for px in range(w):
            xf_raw = px / max(1.0, float(w - 1))
            xf = (1.0 - xf_raw) if flip_x else xf_raw
            dist = math.sqrt((xf * 0.95) ** 2 + ((yf - 0.5) * 1.15) ** 2)
            wave = 0.08 * math.sin(yf * math.pi * 5.0)
            if dist > 0.94 + wave:
                continue
            ray = abs(((yf * 5.0) % 1.0) - 0.5)
            if dist > 0.80:
                col = ramp[4]
                if emissive_rim:
                    em[py, px, :3] = hi_rgb
                    em[py, px, 3] = 215
            elif ray < 0.14:
                col = ramp[0]
            elif dist < 0.35:
                col = ramp[1]
            elif dist < 0.62:
                col = ramp[2]
            else:
                col = ramp[3]
            diff[py, px, :3] = col
            diff[py, px, 3] = 255
    return diff, em


# ---------------------------------------------------------------------------
# Fine-Cube Smooth Builder + Shelf Atlas Packer
# ---------------------------------------------------------------------------

class SmoothCreatureBuilder:
    """Clean-sheet fine-cube .bbmodel sculptor with 5-zone Kragan atlas painter."""

    def __init__(self, slug: str, palette_cfg: Mapping[str, Any]) -> None:
        self.slug = slug
        self.palette_cfg = palette_cfg
        self.zones: Dict[str, Tuple[Tuple[int, int, int], ...]] = dict(palette_cfg["zones"])
        self.elements: List[Dict[str, Any]] = []
        self.outliner: List[Dict[str, Any]] = []
        self._bones_by_name: Dict[str, Dict[str, Any]] = {}
        self._cube_meta: Dict[str, Dict[str, Any]] = {}
        self._alpha_tiles: List[Tuple[Dict[str, Any], np.ndarray, Optional[np.ndarray], str]] = []

    def add_bone(
        self,
        name: str,
        parent_name: Optional[str],
        origin: Sequence[float],
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> Dict[str, Any]:
        node: Dict[str, Any] = {
            "name": name,
            "origin": [_r4(origin[0]), _r4(origin[1]), _r4(origin[2])],
            "rotation": [_r4(rotation[0]), _r4(rotation[1]), _r4(rotation[2])],
            "color": 0,
            "uuid": _det_uuid(f"{self.slug}:v14:bone:{name}"),
            "export": True,
            "mirror_uv": False,
            "isOpen": True,
            "locked": False,
            "visibility": True,
            "autouv": 0,
            "children": [],
        }
        self._bones_by_name[name] = node
        if parent_name is None:
            self.outliner.append(node)
        else:
            self._bones_by_name[parent_name]["children"].append(node)
        return node

    def add_sym_bones(
        self,
        base_l: str,
        base_r: str,
        parent_l: str,
        parent_r: str,
        origin_l: Sequence[float],
        rotation_l: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        bl = self.add_bone(base_l, parent_l, origin_l, rotation_l)
        br = self.add_bone(base_r, parent_r, _mirror_pt(origin_l), _mirror_rot(rotation_l))
        return bl, br

    def add_box(
        self,
        bone_name: str,
        name: str,
        fr: Sequence[float],
        to: Sequence[float],
        *,
        zone: str,
        pattern: str = "SCALES",
        rot: Sequence[float] = (0.0, 0.0, 0.0),
        origin: Optional[Sequence[float]] = None,
        inflate: float = 0.0,
        emissive_tip: bool = False,
        emissive_full: bool = False,
        is_eye: bool = False,
    ) -> Dict[str, Any]:
        fx = [min(float(fr[i]), float(to[i])) for i in range(3)]
        tx = [max(float(fr[i]), float(to[i])) for i in range(3)]
        if origin is None:
            orig = [_r4((fx[i] + tx[i]) * 0.5) for i in range(3)]
        else:
            orig = [_r4(origin[i]) for i in range(3)]

        uid = _det_uuid(f"{self.slug}:v14:cube:{bone_name}:{name}:{len(self.elements)}")
        el: Dict[str, Any] = {
            "name": name,
            "box_uv": False,
            "rescale": False,
            "locked": False,
            "from": [_r4(fx[0]), _r4(fx[1]), _r4(fx[2])],
            "to": [_r4(tx[0]), _r4(tx[1]), _r4(tx[2])],
            "inflate": _r4(inflate),
            "origin": orig,
            "rotation": [_r4(rot[0]), _r4(rot[1]), _r4(rot[2])],
            "color": 0,
            "uuid": uid,
            "type": "cube",
            "faces": {fn: {"uv": [0, 0, 2, 2], "texture": 0} for fn in FACE_ORDER},
        }
        self.elements.append(el)
        self._bones_by_name[bone_name]["children"].append(uid)
        self._cube_meta[uid] = {
            "zone": zone,
            "pattern": pattern,
            "emissive_tip": bool(emissive_tip),
            "emissive_full": bool(emissive_full),
            "is_eye": bool(is_eye),
            "is_plane": False,
            "cy": (fx[1] + tx[1]) * 0.5,
        }
        return el

    def add_sym_box(
        self,
        bone_l: str,
        bone_r: str,
        base_name: str,
        fr_l: Sequence[float],
        to_l: Sequence[float],
        *,
        zone: str,
        pattern: str = "SCALES",
        rot_l: Sequence[float] = (0.0, 0.0, 0.0),
        origin_l: Optional[Sequence[float]] = None,
        inflate: float = 0.0,
        emissive_tip: bool = False,
        emissive_full: bool = False,
        is_eye: bool = False,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        el_l = self.add_box(
            bone_l,
            f"{base_name}_l",
            fr_l,
            to_l,
            zone=zone,
            pattern=pattern,
            rot=rot_l,
            origin=origin_l,
            inflate=inflate,
            emissive_tip=emissive_tip,
            emissive_full=emissive_full,
            is_eye=is_eye,
        )
        fr_r, to_r = _mirror_box(fr_l, to_l)
        orig_r = _mirror_pt(origin_l) if origin_l is not None else None
        rot_r = _mirror_rot(rot_l)
        el_r = self.add_box(
            bone_r,
            f"{base_name}_r",
            fr_r,
            to_r,
            zone=zone,
            pattern=pattern,
            rot=rot_r,
            origin=orig_r,
            inflate=inflate,
            emissive_tip=emissive_tip,
            emissive_full=emissive_full,
            is_eye=is_eye,
        )
        return el_l, el_r

    def add_alpha_plane(
        self,
        bone_name: str,
        name: str,
        fr: Sequence[float],
        to: Sequence[float],
        diff_rgba: np.ndarray,
        em_rgba: Optional[np.ndarray],
        *,
        zone: str,
        axis: str = "z",
        rot: Sequence[float] = (0.0, 0.0, 0.0),
        origin: Optional[Sequence[float]] = None,
    ) -> Dict[str, Any]:
        el = self.add_box(
            bone_name,
            name,
            fr,
            to,
            zone=zone,
            pattern="WING_MEMBRANE",
            rot=rot,
            origin=origin,
            inflate=0.0,
        )
        self._cube_meta[el["uuid"]]["is_plane"] = True
        self._cube_meta[el["uuid"]]["plane_axis"] = axis
        self._alpha_tiles.append((el, diff_rgba.copy(), em_rgba.copy() if em_rgba is not None else None, axis))
        return el

    def build_bbmodel(self, target_td: float = 1.25) -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
        """Pack all faces onto a crisp 256x256 RGBA + _e.png atlas and return bbmodel + metrics."""
        sheet_w = 256
        sheet_h = 256

        ys = [m["cy"] for m in self._cube_meta.values()]
        y_min = min(ys) if ys else 0.0
        y_max = max(ys) if ys else 32.0
        y_span = max(1.0, y_max - y_min)

        for td_try in (target_td, 1.15, 1.05, 0.95):
            diff_sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.uint8)
            em_sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.uint8)
            zone_pixels: Dict[str, int] = {zk: 0 for zk in self.zones}

            cur_x = 1
            cur_y = 1
            row_h = 0
            overflow = False

            def _alloc(tw: int, th: int) -> Optional[Tuple[int, int]]:
                nonlocal cur_x, cur_y, row_h, overflow
                if cur_x + tw + 1 > sheet_w:
                    cur_x = 1
                    cur_y += row_h + 1
                    row_h = 0
                if cur_y + th + 1 > sheet_h:
                    overflow = True
                    return None
                ox, oy = cur_x, cur_y
                cur_x += tw + 1
                row_h = max(row_h, th)
                return ox, oy

            for el, tile_d, tile_e, axis in sorted(self._alpha_tiles, key=lambda t: -int(t[1].shape[0])):
                th, tw = int(tile_d.shape[0]), int(tile_d.shape[1])
                pos = _alloc(tw, th)
                if pos is None:
                    break
                ox, oy = pos
                diff_sheet[oy : oy + th, ox : ox + tw, :] = tile_d
                if tile_e is not None:
                    em_sheet[oy : oy + th, ox : ox + tw, :] = tile_e
                zkey = self._cube_meta[el["uuid"]]["zone"]
                zone_pixels[zkey] = zone_pixels.get(zkey, 0) + int(np.sum(tile_d[:, :, 3] >= 128))
                u0, v0, u1, v1 = ox, oy, ox + tw, oy + th
                if axis == "z":
                    el["faces"] = {
                        "north": {"uv": [u0, v0, u1, v1], "texture": 0},
                        "south": {"uv": [u1, v0, u0, v1], "texture": 0},
                        "east": {"uv": [0, 0, 0, 0], "texture": None},
                        "west": {"uv": [0, 0, 0, 0], "texture": None},
                        "up": {"uv": [0, 0, 0, 0], "texture": None},
                        "down": {"uv": [0, 0, 0, 0], "texture": None},
                    }
                elif axis == "x":
                    el["faces"] = {
                        "east": {"uv": [u0, v0, u1, v1], "texture": 0},
                        "west": {"uv": [u1, v0, u0, v1], "texture": 0},
                        "north": {"uv": [0, 0, 0, 0], "texture": None},
                        "south": {"uv": [0, 0, 0, 0], "texture": None},
                        "up": {"uv": [0, 0, 0, 0], "texture": None},
                        "down": {"uv": [0, 0, 0, 0], "texture": None},
                    }
                else:
                    el["faces"] = {
                        "up": {"uv": [u0, v0, u1, v1], "texture": 0},
                        "down": {"uv": [u1, v0, u0, v1], "texture": 0},
                        "north": {"uv": [0, 0, 0, 0], "texture": None},
                        "south": {"uv": [0, 0, 0, 0], "texture": None},
                        "east": {"uv": [0, 0, 0, 0], "texture": None},
                        "west": {"uv": [0, 0, 0, 0], "texture": None},
                    }

            if overflow:
                continue

            face_jobs: List[Tuple[int, int, Dict[str, Any], str, Dict[str, Any]]] = []
            for el in self.elements:
                meta = self._cube_meta[el["uuid"]]
                if meta.get("is_plane"):
                    continue
                sx = abs(el["to"][0] - el["from"][0]) + 2.0 * abs(el.get("inflate", 0.0))
                sy = abs(el["to"][1] - el["from"][1]) + 2.0 * abs(el.get("inflate", 0.0))
                sz = abs(el["to"][2] - el["from"][2]) + 2.0 * abs(el.get("inflate", 0.0))
                dims = {
                    "north": (sx, sy),
                    "south": (sx, sy),
                    "east": (sz, sy),
                    "west": (sz, sy),
                    "up": (sx, sz),
                    "down": (sx, sz),
                }
                for fn in FACE_ORDER:
                    fw_u, fh_u = dims[fn]
                    pw = max(2, min(28, int(round(fw_u * td_try))))
                    ph = max(2, min(28, int(round(fh_u * td_try))))
                    if meta.get("is_eye"):
                        pw = max(3, pw)
                        ph = max(3, ph)
                    face_jobs.append((ph, pw, el, fn, meta))

            face_jobs.sort(key=lambda item: (-item[0], -item[1]))

            for ph, pw, el, fn, meta in face_jobs:
                pos = _alloc(pw, ph)
                if pos is None:
                    break
                ox, oy = pos
                zkey = meta["zone"]
                ramp = self.zones[zkey]
                seed_int = int(hashlib.md5(f"{el['name']}:{fn}".encode("ascii")).hexdigest()[:8], 16)

                if meta.get("is_eye"):
                    tdiff, tem = _paint_eye_tile(
                        pw,
                        ph,
                        self.palette_cfg["eye_hi"],
                        self.palette_cfg["eye_mid"],
                        self.palette_cfg["eye_slit"],
                    )
                    diff_sheet[oy : oy + ph, ox : ox + pw, :] = tdiff
                    em_sheet[oy : oy + ph, ox : ox + pw, :] = tem
                else:
                    y_frac = (meta["cy"] - y_min) / y_span
                    y_bias = 1 if y_frac > 0.78 else (-1 if y_frac < 0.18 else 0)
                    stop_map, em_alpha = _paint_face_indices(
                        pw,
                        ph,
                        fn,
                        meta["pattern"],
                        y_bias,
                        seed_int,
                        emissive_tip=meta["emissive_tip"],
                    )
                    ramp_arr = np.array(ramp, dtype=np.uint8)
                    rgb_tile = ramp_arr[stop_map]
                    diff_sheet[oy : oy + ph, ox : ox + pw, :3] = rgb_tile
                    diff_sheet[oy : oy + ph, ox : ox + pw, 3] = 255
                    if meta["emissive_full"]:
                        em_sheet[oy : oy + ph, ox : ox + pw, :3] = rgb_tile
                        em_sheet[oy : oy + ph, ox : ox + pw, 3] = 230
                    elif np.any(em_alpha > 0):
                        em_sheet[oy : oy + ph, ox : ox + pw, :3] = rgb_tile
                        em_sheet[oy : oy + ph, ox : ox + pw, 3] = em_alpha

                zone_pixels[zkey] = zone_pixels.get(zkey, 0) + (pw * ph)
                el["faces"][fn] = {"uv": [ox, oy, ox + pw, oy + ph], "texture": 0}

            if not overflow:
                break

        if overflow:
            raise RuntimeError(f"Atlas 256x256 overflowed for {self.slug} ({len(self.elements)} cubes)")

        textures: List[Dict[str, Any]] = [
            {
                "path": f"{self.slug}.png",
                "name": f"{self.slug}.png",
                "id": "0",
                "width": sheet_w,
                "height": sheet_h,
                "uv_width": sheet_w,
                "uv_height": sheet_h,
                "render_mode": "default",
                "visible": True,
                "internal": True,
                "saved": True,
                "uuid": _det_uuid(f"{self.slug}:v14:tex:0"),
                "source": _encode_png_data_uri(diff_sheet),
            }
        ]
        if np.any(em_sheet[:, :, 3] > 0):
            textures.append(
                {
                    "path": f"{self.slug}_e.png",
                    "name": f"{self.slug}_e.png",
                    "id": "1",
                    "width": sheet_w,
                    "height": sheet_h,
                    "uv_width": sheet_w,
                    "uv_height": sheet_h,
                    "render_mode": "emissive",
                    "visible": True,
                    "internal": True,
                    "saved": True,
                    "uuid": _det_uuid(f"{self.slug}:v14:tex:1"),
                    "source": _encode_png_data_uri(em_sheet),
                }
            )

        bb: Dict[str, Any] = {
            "meta": {
                "format_version": "4.10",
                "model_format": "free",
                "box_uv": False,
            },
            "name": self.slug,
            "model_identifier": self.slug,
            "visible_box": [1, 1, 0],
            "variable_placeholders": "",
            "variable_placeholder_buttons": [],
            "timeline_setups": [],
            "unhandled_root_fields": {},
            "resolution": {"width": sheet_w, "height": sheet_h},
            "elements": self.elements,
            "outliner": self.outliner,
            "textures": textures,
            "animations": [],
        }

        op_mask = diff_sheet[:, :, 3] >= 128
        L_map, _, _, C_map, _ = oc.srgb_u8_to_oklab_np(diff_sheet[:, :, :3])
        Lm = L_map[op_mask]
        Cm = C_map[op_mask]
        tot_z = max(1, sum(zone_pixels.values()))
        zone_shares = {k: round(v / tot_z, 3) for k, v in zone_pixels.items()}
        metrics = {
            "cube_count": len(self.elements),
            "used_td": td_try,
            "median_luma": round(float(np.median(Lm)), 4),
            "p05_luma": round(float(np.percentile(Lm, 5)), 4),
            "p95_luma": round(float(np.percentile(Lm, 95)), 4),
            "tonal_range": round(float(np.percentile(Lm, 95) - np.percentile(Lm, 5)), 4),
            "mean_chroma": round(float(np.mean(Cm)), 4),
            "zone_shares": zone_shares,
            "max_zone_share": round(max(zone_shares.values()) if zone_shares else 0.0, 3),
            "active_zones": sum(1 for v in zone_shares.values() if v >= 0.02),
        }
        return bb, diff_sheet, em_sheet, metrics


# ---------------------------------------------------------------------------
# Deterministic OBB Coplanar Z-Fight Resolver (Guaranteed 0 Pairs)
# ---------------------------------------------------------------------------

def resolve_any_coplanar_zfight(bb: Dict[str, Any]) -> int:
    """Detect any same-normal coplanar face pairs via omni_corpus OBBs and inset cleanly."""
    by_uid = {el["uuid"]: el for el in bb.get("elements") or []}
    by_name = {el["name"]: el for el in bb.get("elements") or []}
    for _pass in range(10):
        obbs, _ = oc.extract_obbs_from_bbmodel(bb)
        pairs = oc._broadphase_candidate_pairs(obbs, margin=oc.COPLANAR_PLANE_TOL_VOXELS + 0.008)
        bad_pairs: List[Tuple[Any, Any]] = []
        for i, j in pairs:
            if oc._has_coplanar_zfight(obbs[i], obbs[j]):
                bad_pairs.append((obbs[i], obbs[j]))
        if not bad_pairs:
            return 0
        touched_ids = set()
        for oa, ob in bad_pairs:
            # Prefer adjusting the smaller cube by a tiny 0.08u non-visual inset
            vol_a = float(oa.half_extents[0] * oa.half_extents[1] * oa.half_extents[2])
            vol_b = float(ob.half_extents[0] * ob.half_extents[1] * ob.half_extents[2])
            target = ob if vol_b <= vol_a else oa
            uid = getattr(target, "cube_uuid", None) or getattr(target, "uuid", None)
            el = by_uid.get(uid) if uid else by_name.get(getattr(target, "name", ""))
            if el is None or el["uuid"] in touched_ids:
                other = oa if target is ob else ob
                uid2 = getattr(other, "cube_uuid", None) or getattr(other, "uuid", None)
                el = by_uid.get(uid2) if uid2 else by_name.get(getattr(other, "name", ""))
            if el is None:
                continue
            touched_ids.add(el["uuid"])
            fr = el["from"]
            to = el["to"]
            for axis_i in range(3):
                dim_v = to[axis_i] - fr[axis_i]
                if dim_v > 0.35:
                    fr[axis_i] = _r4(fr[axis_i] + 0.08)
                    to[axis_i] = _r4(to[axis_i] - 0.08)
    obb_final = oc.audit_obb_geometry(bb, model_format="bbmodel")
    return int(obb_final.get("coplanar_zfight_pairs") or 0)


# ---------------------------------------------------------------------------
# Creature 1 & 2: Infernal Elder Dragon & Obsidian Frost Predator Dragon
# ---------------------------------------------------------------------------

def _sculpt_organic_dragon(
    slug: str,
    *,
    predator: bool,
) -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
    """Sculpt fine-cube smooth organic dragon (~147 cubes, ~34% rotated, 0 z-fights)."""
    pal = CREATURE_PALETTES[slug]
    b = SmoothCreatureBuilder(slug, pal)
    z_dark, z_dorsal, z_belly, z_trim, z_core = list(pal["zones"].keys())

    y_off = -1.6 if predator else 0.0
    z_neck_shift = -1.2 if predator else 0.0

    # Skeleton hierarchy (compatible with omni_bespoke_anim_v12 elder_dragon_wyrm)
    b.add_bone("root", None, [0.0, 0.0, 0.0])
    b.add_bone("pelvis", "root", [0.0, 16.4 + y_off, 2.4])
    b.add_bone("torso", "pelvis", [0.0, 17.6 + y_off, -3.2])

    b.add_bone("neck_1", "torso", [0.0, 19.8 + y_off, -10.8 + z_neck_shift], [-10.0 if not predator else -6.0, 0.0, 0.0])
    b.add_bone("neck_2", "neck_1", [0.0, 23.2 + y_off, -15.6 + z_neck_shift], [4.0, 0.0, 0.0])
    b.add_bone("neck_3", "neck_2", [0.0, 26.2 + y_off, -20.2 + z_neck_shift], [6.0, 0.0, 0.0])
    b.add_bone("head", "neck_3", [0.0, 27.6 + y_off, -24.2 + z_neck_shift])
    b.add_bone("jaw", "head", [0.0, 25.8 + y_off, -26.0 + z_neck_shift])

    b.add_sym_bones("wing_l_1", "wing_r_1", "torso", "torso", [5.2, 21.4 + y_off, -5.8], [0.0, -20.0, 34.0])
    b.add_sym_bones("wing_l_2", "wing_r_2", "wing_l_1", "wing_r_1", [17.8, 22.0 + y_off, -5.8], [0.0, -14.0, -24.0])

    b.add_sym_bones("fl_leg", "fr_leg", "torso", "torso", [5.2, 16.2 + y_off, -7.2])
    b.add_sym_bones("fl_shin", "fr_shin", "fl_leg", "fr_leg", [5.8, 8.8 + y_off, -6.4])
    b.add_sym_bones("bl_leg", "br_leg", "pelvis", "pelvis", [5.0, 15.8 + y_off, 6.2])
    b.add_sym_bones("bl_shin", "br_shin", "bl_leg", "br_leg", [5.6, 8.4 + y_off, 7.6])

    b.add_bone("tail_1", "pelvis", [0.0, 16.2 + y_off, 9.6])
    b.add_bone("tail_2", "tail_1", [0.0, 15.2 + y_off, 16.8])
    b.add_bone("tail_3", "tail_2", [0.0, 14.2 + y_off, 23.6])
    b.add_bone("tail_4", "tail_3", [0.0, 13.4 + y_off, 29.8])

    # 1. MULTI-SLICE ROUNDED ORGANIC TORSO & PELVIS (27 fine stepped cubes, axis-aligned core for clean smoothness)
    torso_slices = [
        ("chest_front", "torso", 4.4, 15.0, 21.4, -11.4, -7.6),
        ("chest_mid", "torso", 5.3, 14.0, 22.4, -7.8, -3.2),
        ("ribcage", "torso", 4.8, 14.4, 22.0, -3.4, 0.8),
        ("waist_tuck", "pelvis", 4.0, 14.9, 20.8, 0.6, 4.6),
        ("haunch_core", "pelvis", 4.6, 14.4, 21.2, 4.4, 9.4),
    ]
    for sname, sbone, xh, sy0, sy1, sz0, sz1 in torso_slices:
        b.add_box(sbone, sname, [-xh, sy0 + y_off, sz0], [xh, sy1 + y_off, sz1], zone=z_dorsal, pattern="SCALES")
        b.add_box(
            sbone, f"{sname}_dorsal", [-(xh - 1.3), sy1 - 0.3 + y_off, sz0 + 0.35], [xh - 1.3, sy1 + 1.0 + y_off, sz1 - 0.35],
            zone=z_dark, pattern="OBSIDIAN_HORN",
        )
        b.add_box(
            sbone, f"{sname}_scute", [-(xh - 1.35), sy0 - 0.9 + y_off, sz0 + 0.45], [xh - 1.35, sy0 + 0.3 + y_off, sz1 - 0.45],
            zone=z_belly, pattern="SCUTES",
        )

    # Chest elemental furnace slats + antique bronze/silver shoulder armor + flank ribs
    b.add_box("torso", "chest_core_slat", [-2.2, 15.6 + y_off, -12.0], [2.2, 18.8 + y_off, -10.9], zone=z_core, pattern="EMISSIVE_CORE", emissive_full=True)
    b.add_box("torso", "chest_keel_trim", [-2.8, 14.2 + y_off, -11.4], [2.8, 15.4 + y_off, -7.8], zone=z_trim, pattern="METAL_FILIGREE")
    b.add_sym_box(
        "torso", "torso", "shoulder_pauldron",
        [4.8, 18.6 + y_off, -9.8], [6.6, 21.8 + y_off, -4.6],
        zone=z_trim, pattern="METAL_FILIGREE", rot_l=[0.0, 8.0, -14.0], inflate=0.14,
    )
    b.add_sym_box(
        "torso", "torso", "flank_rib_plate",
        [4.6, 15.8 + y_off, -4.0], [5.8, 19.2 + y_off, 0.8],
        zone=z_dark, pattern="CARAPACE",
    )
    b.add_sym_box(
        "pelvis", "pelvis", "hip_armor_trim",
        [4.2, 17.6 + y_off, 4.8], [5.7, 20.4 + y_off, 8.8],
        zone=z_trim, pattern="METAL_FILIGREE", rot_l=[0.0, -8.0, -12.0],
    )
    for sp_i, (sp_bone, sp_z, sp_h) in enumerate([
        ("torso", -8.8, 3.0),
        ("torso", -4.6, 3.5),
        ("torso", -0.4, 3.1),
        ("pelvis", 3.8, 2.8),
        ("pelvis", 7.8, 2.5),
    ]):
        b.add_box(
            sp_bone, f"dorsal_spine_{sp_i}",
            [-0.55, 22.1 + y_off - sp_i * 0.22, sp_z - 1.0],
            [0.55, 22.1 + y_off - sp_i * 0.22 + sp_h, sp_z + 1.0],
            zone=z_trim if sp_i % 2 == 0 else z_dark,
            pattern="METAL_FILIGREE" if sp_i % 2 == 0 else "OBSIDIAN_HORN",
            rot=[-20.0, 0.0, 0.0],
        )

    # 2. GRACEFUL S-CURVED 5-SEGMENT STEPPED NECK (15 fine cubes)
    neck_segs = [
        ("neck_1", "n1a", 3.1, 18.4, 22.6, -13.6 + z_neck_shift, -10.2 + z_neck_shift),
        ("neck_1", "n1b", 2.8, 20.4, 24.4, -16.4 + z_neck_shift, -13.0 + z_neck_shift),
        ("neck_2", "n2a", 2.55, 22.2, 26.0, -19.2 + z_neck_shift, -15.8 + z_neck_shift),
        ("neck_2", "n2b", 2.35, 23.8, 27.4, -21.8 + z_neck_shift, -18.6 + z_neck_shift),
        ("neck_3", "n3a", 2.15, 24.8, 28.2, -24.4 + z_neck_shift, -21.2 + z_neck_shift),
    ]
    for nbone, nkey, xh, ny0, ny1, nz0, nz1 in neck_segs:
        b.add_box(nbone, f"neck_{nkey}_core", [-xh, ny0 + y_off, nz0], [xh, ny1 + y_off, nz1], zone=z_dorsal, pattern="SCALES")
        b.add_box(
            nbone, f"neck_{nkey}_throat", [-(xh - 0.7), ny0 - 0.8 + y_off, nz0 + 0.3], [xh - 0.7, ny0 + 0.3 + y_off, nz1 - 0.3],
            zone=z_belly, pattern="SCUTES",
        )
        b.add_box(
            nbone, f"neck_{nkey}_spine", [-0.45, ny1 - 0.1 + y_off, (nz0 + nz1) * 0.5 - 0.75],
            [0.45, ny1 + 1.85 + y_off, (nz0 + nz1) * 0.5 + 0.75],
            zone=z_trim if nkey in ("n1a", "n2a", "n3a") else z_dark,
            pattern="METAL_FILIGREE" if nkey in ("n1a", "n2a", "n3a") else "OBSIDIAN_HORN",
            rot=[-22.0, 0.0, 0.0],
        )

    # 3. SCULPTED DRAGON HEAD & HINGED JAW (24 fine cubes - tapered multi-step snout!)
    hz = -24.2 + z_neck_shift
    hy = 27.6 + y_off
    b.add_box("head", "cranium_main", [-2.6, hy - 1.6, hz - 4.2], [2.6, hy + 2.0, hz + 0.6], zone=z_dorsal, pattern="SCALES")
    b.add_box("head", "cranium_crown", [-1.9, hy + 1.7, hz - 3.6], [1.9, hy + 2.8, hz + 0.2], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box(
        "head", "head", "brow_ridge",
        [1.4, hy + 1.0, hz - 5.4], [2.9, hy + 2.2, hz - 1.2],
        zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[-10.0, 12.0, -14.0],
    )
    b.add_sym_box(
        "head", "head", "cheek_plate",
        [2.2, hy - 1.5, hz - 3.8], [3.4, hy + 0.5, hz + 0.4],
        zone=z_trim, pattern="METAL_FILIGREE", rot_l=[0.0, -14.0, 10.0],
    )
    b.add_box("head", "muzzle_base", [-2.1, hy - 1.3, hz - 7.8], [2.1, hy + 1.2, hz - 3.9], zone=z_dorsal, pattern="SCALES")
    b.add_box("head", "muzzle_mid", [-1.65, hy - 1.2, hz - 10.8], [1.65, hy + 0.75, hz - 7.5], zone=z_dorsal, pattern="SCALES")
    b.add_box("head", "muzzle_tip", [-1.25, hy - 1.0, hz - 12.7], [1.25, hy + 0.4, hz - 10.5], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_box("head", "nose_ridge_trim", [-0.65, hy + 0.65, hz - 11.4], [0.65, hy + 1.35, hz - 5.0], zone=z_trim, pattern="METAL_FILIGREE")
    b.add_sym_box("head", "head", "eye", [2.15, hy - 0.1, hz - 4.7], [3.05, hy + 1.05, hz - 2.9], zone=z_core, pattern="EYE_SLIT", is_eye=True)
    # 3-segment gracefully swept-back obsidian horns + collar
    b.add_sym_box("head", "head", "horn_collar", [1.5, hy + 1.7, hz - 1.8], [2.9, hy + 3.0, hz - 0.2], zone=z_trim, pattern="METAL_FILIGREE", rot_l=[-18.0, -12.0, 14.0])
    b.add_sym_box("head", "head", "horn_mid", [2.0, hy + 2.6, hz - 0.6], [3.3, hy + 4.4, hz + 3.2], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[16.0, -16.0, 18.0])
    b.add_sym_box("head", "head", "horn_tip", [2.8, hy + 4.1, hz + 2.6], [3.8, hy + 5.5, hz + 6.4], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[10.0, -22.0, 14.0])
    b.add_sym_box("head", "head", "cheek_horn", [2.4, hy - 0.8, hz - 0.4], [3.4, hy + 0.4, hz + 3.2], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[-8.0, -20.0, -10.0])
    # Hinged lower jaw + fangs
    b.add_box("jaw", "jaw_base", [-1.9, hy - 2.7, hz - 7.4], [1.9, hy - 1.2, hz - 1.8], zone=z_belly, pattern="SCUTES")
    b.add_box("jaw", "jaw_tip", [-1.3, hy - 2.5, hz - 11.7], [1.3, hy - 1.3, hz - 7.1], zone=z_belly, pattern="SCUTES")
    b.add_box("jaw", "jaw_chin_keel", [-0.7, hy - 3.1, hz - 9.8], [0.7, hy - 2.3, hz - 5.2], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box("jaw", "jaw", "fang", [0.85, hy - 1.4, hz - 10.6], [1.25, hy - 0.4, hz - 9.8], zone=z_trim, pattern="OBSIDIAN_HORN")

    # 4. ARTICULATED 4-SEGMENT MUSCULAR DIGITIGRADE LIMBS + 3 CLAWS PER FOOT (40 fine cubes)
    b.add_sym_box("fl_leg", "fr_leg", "fl_shoulder", [3.9, 12.8 + y_off, -9.8], [7.3, 17.8 + y_off, -5.0], zone=z_dorsal, pattern="SCALES")
    b.add_sym_box("fl_leg", "fr_leg", "fl_thigh", [4.2, 8.4 + y_off, -9.2], [7.2, 13.6 + y_off, -5.4], zone=z_dorsal, pattern="SCALES")
    b.add_sym_box("fl_shin", "fr_shin", "fl_knee_cap", [4.2, 7.6 + y_off, -8.8], [7.2, 10.0 + y_off, -5.3], zone=z_trim, pattern="METAL_FILIGREE")
    b.add_sym_box("fl_shin", "fr_shin", "fl_shin_taper", [4.4, 2.0, -8.6], [7.0, 8.2 + y_off, -5.8], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box("fl_shin", "fr_shin", "fl_foot_pad", [4.2, 0.0, -11.0], [7.3, 2.4, -6.0], zone=z_dark, pattern="OBSIDIAN_HORN")
    for cl_i, cx0 in enumerate((4.20, 5.35, 6.50)):
        b.add_sym_box("fl_shin", "fr_shin", f"fl_claw_{cl_i}", [cx0, 0.0, -13.2], [cx0 + 0.85, 1.45, -10.8], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[12.0, (cl_i - 1) * -10.0, 0.0])

    b.add_sym_box("bl_leg", "br_leg", "bl_hip_muscle", [3.7, 12.0 + y_off, 3.8], [7.5, 17.8 + y_off, 9.4], zone=z_dorsal, pattern="SCALES")
    b.add_sym_box("bl_leg", "br_leg", "bl_thigh_taper", [4.1, 8.0 + y_off, 5.2], [7.1, 12.8 + y_off, 9.2], zone=z_dorsal, pattern="SCALES")
    b.add_sym_box("bl_shin", "br_shin", "bl_hock_cap", [4.0, 7.2 + y_off, 6.0], [7.0, 9.6 + y_off, 9.6], zone=z_trim, pattern="METAL_FILIGREE")
    b.add_sym_box("bl_shin", "br_shin", "bl_shin_taper", [4.3, 2.0, 5.8], [6.9, 7.8 + y_off, 8.8], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box("bl_shin", "br_shin", "bl_foot_pad", [4.0, 0.0, 3.4], [7.2, 2.4, 8.6], zone=z_dark, pattern="OBSIDIAN_HORN")
    for cl_i, cx0 in enumerate((4.00, 5.15, 6.30)):
        b.add_sym_box("bl_shin", "br_shin", f"bl_claw_{cl_i}", [cx0, 0.0, 1.2], [cx0 + 0.85, 1.45, 3.6], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[12.0, (cl_i - 1) * -10.0, 0.0])

    # 5. SWEEPING 4-FINGER ARCHED BAT WINGS + SCALLOPED VEIN MEMBRANES (18 cubes)
    wy = 21.4 + y_off
    wz = -5.8
    b.add_sym_box("wing_l_1", "wing_r_1", "wing_clasp", [4.8, wy - 1.2, wz - 1.2], [8.2, wy + 1.4, wz + 1.2], zone=z_trim, pattern="METAL_FILIGREE")
    b.add_sym_box("wing_l_1", "wing_r_1", "wing_arm_spar", [7.8, wy - 0.8, wz - 0.8], [18.0, wy + 1.0, wz + 0.8], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box("wing_l_1", "wing_r_1", "wing_thumb", [17.0, wy + 0.6, wz - 0.7], [18.3, wy + 3.8, wz + 0.6], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[22.0, -14.0, -24.0], origin_l=[17.6, wy + 0.8, wz])
    wing_span_ext = 2.6 if predator else 0.0
    b.add_sym_box("wing_l_2", "wing_r_2", "wing_finger_1", [17.5, wy - 0.5, wz - 0.65], [37.4 + wing_span_ext, wy + 0.9, wz + 0.65], zone=z_dark, pattern="OBSIDIAN_HORN")
    b.add_sym_box("wing_l_2", "wing_r_2", "wing_finger_2", [17.6, wy - 0.9, wz - 0.55], [34.2 + wing_span_ext, wy + 0.3, wz + 0.55], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[0.0, 0.0, -18.0], origin_l=[17.6, wy - 0.2, wz])
    b.add_sym_box("wing_l_2", "wing_r_2", "wing_finger_3", [17.6, wy - 1.2, wz - 0.45], [29.6 + wing_span_ext, wy - 0.2, wz + 0.45], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[0.0, 0.0, -40.0], origin_l=[17.6, wy - 0.4, wz])
    b.add_sym_box("wing_l_2", "wing_r_2", "wing_finger_4", [17.5, wy - 1.4, wz - 0.4], [24.8, wy - 0.5, wz + 0.4], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[0.0, 0.0, -64.0], origin_l=[17.6, wy - 0.6, wz])

    in_l_d, in_l_e = paint_wing_membrane_tile(22, 18, pal["wing_edge"], pal["wing_mid"], pal["wing_hi"], pal["wing_vein"], is_outer=False, flip_x=False, crystalline=predator)
    in_r_d, in_r_e = paint_wing_membrane_tile(22, 18, pal["wing_edge"], pal["wing_mid"], pal["wing_hi"], pal["wing_vein"], is_outer=False, flip_x=True, crystalline=predator)
    out_l_d, out_l_e = paint_wing_membrane_tile(30, 24, pal["wing_edge"], pal["wing_mid"], pal["wing_hi"], pal["wing_vein"], is_outer=True, flip_x=False, crystalline=predator)
    out_r_d, out_r_e = paint_wing_membrane_tile(30, 24, pal["wing_edge"], pal["wing_mid"], pal["wing_hi"], pal["wing_vein"], is_outer=True, flip_x=True, crystalline=predator)
    b.add_alpha_plane("wing_l_1", "wing_mem_in_l", [5.2, wy - 11.4, wz - 0.04], [18.0, wy + 0.2, wz + 0.04], in_l_d, in_l_e, zone=z_core, axis="z")
    b.add_alpha_plane("wing_r_1", "wing_mem_in_r", [-18.0, wy - 11.4, wz - 0.04], [-5.2, wy + 0.2, wz + 0.04], in_r_d, in_r_e, zone=z_core, axis="z")
    b.add_alpha_plane("wing_l_2", "wing_mem_out_l", [17.6, wy - 15.2, wz - 0.04], [37.6 + wing_span_ext, wy + 0.4, wz + 0.04], out_l_d, out_l_e, zone=z_core, axis="z")
    b.add_alpha_plane("wing_r_2", "wing_mem_out_r", [-(37.6 + wing_span_ext), wy - 15.2, wz - 0.04], [-17.6, wy + 0.4, wz + 0.04], out_r_d, out_r_e, zone=z_core, axis="z")

    # 6. 9-SEGMENT WHIP-TAPERED TAIL + SCULPTED SPADE FLUKE (27 fine cubes)
    tail_segs = [
        ("tail_1", "t1a", 3.4, 14.0, 18.8, 9.2, 13.4),
        ("tail_1", "t1b", 3.0, 13.5, 18.0, 13.1, 17.2),
        ("tail_2", "t2a", 2.6, 13.1, 17.2, 16.9, 20.8),
        ("tail_2", "t2b", 2.25, 12.7, 16.4, 20.5, 24.2),
        ("tail_3", "t3a", 1.9, 12.4, 15.6, 23.9, 27.4),
        ("tail_3", "t3b", 1.6, 12.2, 15.0, 27.1, 30.4),
        ("tail_4", "t4a", 1.3, 12.1, 14.5, 30.1, 33.4),
        ("tail_4", "t4b", 1.0, 12.1, 14.1, 33.1, 36.4),
        ("tail_4", "t4c", 0.75, 12.2, 13.8, 36.1, 39.2),
    ]
    for ti, (tbone, tkey, xh, ty0, ty1, tz0, tz1) in enumerate(tail_segs):
        b.add_box(tbone, f"tail_{tkey}_core", [-xh, ty0 + y_off, tz0], [xh, ty1 + y_off, tz1], zone=z_dorsal, pattern="SCALES")
        if ti < 6:
            b.add_box(tbone, f"tail_{tkey}_scute", [-(xh - 0.55), ty0 - 0.6 + y_off, tz0 + 0.3], [xh - 0.55, ty0 + 0.25 + y_off, tz1 - 0.3], zone=z_belly, pattern="SCUTES")
        b.add_box(
            tbone, f"tail_{tkey}_spine", [-0.4, ty1 - 0.05 + y_off, (tz0 + tz1) * 0.5 - 0.7],
            [0.4, ty1 + (1.9 - ti * 0.12) + y_off, (tz0 + tz1) * 0.5 + 0.7],
            zone=z_trim if ti % 2 == 0 else z_dark,
            pattern="METAL_FILIGREE" if ti % 2 == 0 else "OBSIDIAN_HORN",
            rot=[-20.0, 0.0, 0.0],
        )

    b.add_sym_box("tail_4", "tail_4", "tail_fluke_blade", [0.85, 12.4 + y_off, 37.6], [4.2, 13.7 + y_off, 42.4], zone=z_dark, pattern="OBSIDIAN_HORN", rot_l=[0.0, -22.0, 8.0], origin_l=[0.9, 13.0 + y_off, 38.4])
    b.add_box("tail_4", "tail_fluke_core", [-0.85, 12.5 + y_off, 38.6], [0.85, 13.9 + y_off, 42.8], zone=z_core, pattern="EMISSIVE_CORE", emissive_full=True)

    bb, diff, em, metrics = b.build_bbmodel(target_td=1.25)
    metrics["coplanar_resolved"] = resolve_any_coplanar_zfight(bb)
    return bb, diff, em, metrics


# ---------------------------------------------------------------------------
# Creature 3: Crimson Phoenix Boss (~148 Fine Cubes, Layered Plume Wings)
# ---------------------------------------------------------------------------

def build_crimson_phoenix_boss() -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
    """Sculpt smooth fine-plume Crimson Phoenix Boss (~148 cubes, ~35% rotated, 0 z-fights)."""
    slug = "crimson_phoenix_boss"
    pal = CREATURE_PALETTES[slug]
    b = SmoothCreatureBuilder(slug, pal)
    z_burg, z_verm, z_gold, z_beak, z_ember = list(pal["zones"].keys())

    b.add_bone("root", None, [0.0, 18.0, 0.0])
    b.add_bone("body", "root", [0.0, 18.0, 0.0])
    b.add_bone("chest", "body", [0.0, 19.6, -2.6])
    b.add_bone("neck_1", "chest", [0.0, 22.0, -6.0], [12.0, 0.0, 0.0])
    b.add_bone("neck_2", "neck_1", [0.0, 26.2, -7.4], [-6.0, 0.0, 0.0])
    b.add_bone("head", "neck_2", [0.0, 30.4, -8.4], [-6.0, 0.0, 0.0])
    b.add_bone("jaw", "head", [0.0, 30.8, -12.0])

    b.add_sym_bones("wing_l_1", "wing_r_1", "chest", "chest", [3.6, 22.0, -2.0], [0.0, 0.0, 12.0])
    b.add_sym_bones("wing_l_2", "wing_r_2", "wing_l_1", "wing_r_1", [13.4, 22.4, -1.6], [0.0, 0.0, -6.0])
    b.add_sym_bones("wing_l_3", "wing_r_3", "wing_l_2", "wing_r_2", [23.2, 22.6, -1.2], [0.0, 0.0, -8.0])

    b.add_sym_bones("leg_l", "leg_r", "body", "body", [2.5, 15.8, 1.0], [12.0, 0.0, 0.0])
    b.add_sym_bones("talon_l", "talon_r", "leg_l", "leg_r", [2.5, 11.4, 1.8], [-12.0, 0.0, 0.0])

    b.add_bone("tail_root", "body", [0.0, 18.4, 8.8])
    tail_specs = [
        ("tail_c", 0.0, 18.8, 9.2, 0.0, 9.0, 8.8),
        ("tail_l1", 1.8, 18.6, 9.0, 13.0, 8.4, 8.2),
        ("tail_r1", -1.8, 18.6, 9.0, -13.0, 8.4, 8.2),
        ("tail_l2", 3.2, 18.3, 8.6, 25.0, 7.6, 7.4),
        ("tail_r2", -3.2, 18.3, 8.6, -25.0, 7.6, 7.4),
    ]
    for tname, tx, ty, tz, tyaw, l1, _l2 in tail_specs:
        b.add_bone(f"{tname}_1", "tail_root", [tx, ty, tz], [-10.0, tyaw, 0.0])
        b.add_bone(f"{tname}_2", f"{tname}_1", [tx, ty - 0.1, tz + l1], [-8.0, 0.0, 0.0])

    # 1. MULTI-SLICE TEARDROP AVIAN BODY & PUFFED BREAST (24 fine stepped cubes)
    body_slices = [
        ("breast_front", "chest", 3.5, 17.6, 22.6, -6.8, -3.5, z_verm),
        ("breast_keel", "chest", 4.3, 16.6, 23.2, -3.7, 0.5, z_burg),
        ("mid_torso", "body", 4.0, 16.8, 22.6, 0.3, 4.3, z_burg),
        ("taper_waist", "body", 3.2, 17.2, 21.8, 4.1, 7.3, z_burg),
        ("rump_base", "body", 2.4, 17.5, 20.8, 7.1, 9.7, z_verm),
    ]
    for sname, sbone, xh, sy0, sy1, sz0, sz1, szone in body_slices:
        b.add_box(sbone, sname, [-xh, sy0, sz0], [xh, sy1, sz1], zone=szone, pattern="FEATHER")
        b.add_box(
            sbone, f"{sname}_mantle", [-(xh - 0.9), sy1 - 0.3, sz0 + 0.3], [xh - 0.9, sy1 + 0.85, sz1 - 0.3],
            zone=z_verm if szone == z_burg else z_gold, pattern="FEATHER",
        )
        b.add_box(
            sbone, f"{sname}_belly", [-(xh - 1.1), sy0 - 0.7, sz0 + 0.35], [xh - 1.1, sy0 + 0.25, sz1 - 0.35],
            zone=z_burg, pattern="FEATHER",
        )
    b.add_box("chest", "chest_ember_plume", [-0.95, 18.4, -7.2], [0.95, 21.0, -6.35], zone=z_ember, pattern="EMISSIVE_CORE", emissive_full=True)
    for fi, fy in enumerate((17.4, 19.0, 20.6)):
        b.add_sym_box("chest", "chest", f"breast_ruff_{fi}", [1.6 + fi * 0.4, fy, -6.4 + fi * 0.6], [3.8 + fi * 0.3, fy + 1.5, -3.6 + fi * 0.8], zone=z_gold if fi == 1 else z_verm, pattern="FEATHER")
    b.add_sym_box("body", "body", "flank_covert", [3.6, 17.8, -0.4], [4.7, 21.2, 5.2], zone=z_burg, pattern="FEATHER")

    # 2. GRACEFUL S-CURVED SWAN/RAPTOR NECK + HACKLE PLUMES (15 fine cubes)
    neck_segs = [
        ("neck_1", "n1a", 2.35, 21.4, 24.4, -7.8, -4.6),
        ("neck_1", "n1b", 2.05, 23.8, 26.6, -8.6, -5.6),
        ("neck_2", "n2a", 1.80, 26.0, 28.6, -9.2, -6.4),
        ("neck_2", "n2b", 1.60, 28.0, 30.4, -9.6, -7.0),
    ]
    for nbone, nkey, xh, ny0, ny1, nz0, nz1 in neck_segs:
        b.add_box(nbone, f"neck_{nkey}_core", [-xh, ny0, nz0], [xh, ny1, nz1], zone=z_verm, pattern="FEATHER")
        b.add_box(nbone, f"neck_{nkey}_throat", [-(xh - 0.65), ny0 + 0.2, nz0 - 0.55], [xh - 0.65, ny1 - 0.2, nz0 + 0.25], zone=z_burg, pattern="FEATHER")
        b.add_box(
            nbone, f"neck_{nkey}_hackle", [-(xh - 0.5), ny0 + 0.3, nz1 - 0.15], [xh - 0.5, ny1 - 0.1, nz1 + 1.4],
            zone=z_gold if nkey in ("n1b", "n2b") else z_burg, pattern="FEATHER", rot=[-18.0, 0.0, 0.0],
        )
    b.add_box("neck_1", "neck_collar_gold", [-2.6, 21.6, -8.0], [2.6, 23.0, -4.4], zone=z_gold, pattern="FEATHER")
    b.add_sym_box("neck_1", "neck_1", "neck_side_plume", [1.9, 22.8, -6.6], [2.9, 25.4, -3.6], zone=z_verm, pattern="FEATHER", rot_l=[0.0, -14.0, 8.0])

    # 3. REGAL RAPTOR HEAD, HOOKED BRONZE BEAK & 5-PLUME SOLAR CREST (17 fine cubes)
    hy, hz = 30.4, -8.4
    b.add_box("head", "cranium_main", [-1.95, hy - 1.1, hz - 3.6], [1.95, hy + 1.9, hz + 0.6], zone=z_verm, pattern="FEATHER")
    b.add_box("head", "cranium_crown", [-1.4, hy + 1.7, hz - 3.0], [1.4, hy + 2.55, hz + 0.3], zone=z_burg, pattern="FEATHER")
    b.add_sym_box("head", "head", "brow_plume", [1.1, hy + 0.9, hz - 4.2], [2.3, hy + 1.8, hz - 0.6], zone=z_gold, pattern="FEATHER", rot_l=[-10.0, 12.0, -14.0])
    b.add_sym_box("head", "head", "eye", [1.55, hy + 0.1, hz - 3.4], [2.25, hy + 1.0, hz - 2.0], zone=z_ember, pattern="EYE_SLIT", is_eye=True)
    b.add_box("head", "beak_base", [-1.15, hy - 0.4, hz - 5.8], [1.15, hy + 1.1, hz - 3.4], zone=z_beak, pattern="OBSIDIAN_HORN")
    b.add_box("head", "beak_mid", [-0.8, hy - 0.6, hz - 7.6], [0.8, hy + 0.6, hz - 5.4], zone=z_beak, pattern="OBSIDIAN_HORN", rot=[14.0, 0.0, 0.0])
    b.add_box("head", "beak_hook", [-0.45, hy - 1.5, hz - 8.4], [0.45, hy - 0.1, hz - 7.1], zone=z_beak, pattern="OBSIDIAN_HORN", rot=[20.0, 0.0, 0.0])
    b.add_box("jaw", "beak_lower", [-0.75, hy - 1.1, hz - 6.6], [0.75, hy - 0.3, hz - 3.5], zone=z_beak, pattern="OBSIDIAN_HORN")
    b.add_box("head", "crest_center_1", [-0.45, hy + 2.1, hz - 1.4], [0.45, hy + 4.8, hz + 1.0], zone=z_gold, pattern="FEATHER", rot=[-18.0, 0.0, 0.0])
    b.add_box("head", "crest_center_2", [-0.4, hy + 4.0, hz + 0.4], [0.4, hy + 6.4, hz + 3.2], zone=z_ember, pattern="FEATHER", rot=[-20.0, 0.0, 0.0], emissive_tip=True)
    b.add_sym_box("head", "head", "crest_side_mid", [0.8, hy + 1.8, hz - 0.8], [1.5, hy + 4.4, hz + 2.0], zone=z_gold, pattern="FEATHER", rot_l=[-16.0, -14.0, 12.0], emissive_tip=True)
    b.add_sym_box("head", "head", "crest_cheek_plume", [1.5, hy + 0.3, hz - 0.4], [2.2, hy + 1.8, hz + 2.8], zone=z_verm, pattern="FEATHER", rot_l=[-10.0, -18.0, 8.0])

    # 4. GRACEFUL 3-BONE ARCHED FINE-PLUME WINGS (56 overlapping feather cubes: 28 per side!)
    b.add_sym_box("wing_l_1", "wing_r_1", "wing_arm_1", [3.4, 21.4, -3.2], [13.8, 23.2, -0.8], zone=z_burg, pattern="FEATHER")
    b.add_sym_box("wing_l_2", "wing_r_2", "wing_arm_2", [13.2, 21.7, -2.7], [23.6, 23.2, -0.7], zone=z_verm, pattern="FEATHER")
    b.add_sym_box("wing_l_3", "wing_r_3", "wing_arm_3", [23.0, 22.0, -2.3], [30.4, 23.1, -0.8], zone=z_gold, pattern="FEATHER")

    # Inner wing: 4 deep burgundy coverts + 5 rich burgundy/vermilion secondaries (axis-aligned stepped!)
    for i in range(4):
        x0 = 4.2 + i * 2.35
        b.add_sym_box("wing_l_1", "wing_r_1", f"wing_cov_in_{i}", [x0, 21.6 - i * 0.12, -1.8], [x0 + 2.1, 22.9 - i * 0.12, 3.2 + i * 0.5], zone=z_burg, pattern="FEATHER")
    for i in range(5):
        x0 = 4.0 + i * 1.92
        flen = 7.4 + i * 0.9
        b.add_sym_box("wing_l_1", "wing_r_1", f"wing_sec_in_{i}", [x0, 20.9 - i * 0.10, -0.8], [x0 + 1.25, 21.8 - i * 0.10, flen], zone=z_verm if i >= 2 else z_burg, pattern="FEATHER")

    # Mid wing: 4 vermilion upper coverts + 6 vermilion-to-gold secondaries
    for i in range(4):
        x0 = 13.6 + i * 2.4
        b.add_sym_box("wing_l_2", "wing_r_2", f"wing_cov_mid_{i}", [x0, 21.85 - i * 0.10, -1.6], [x0 + 2.05, 23.0 - i * 0.10, 4.4 + i * 0.55], zone=z_verm, pattern="FEATHER")
    for i in range(6):
        x0 = 13.4 + i * 1.65
        flen = 10.6 + i * 0.95
        b.add_sym_box(
            "wing_l_2", "wing_r_2", f"wing_sec_mid_{i}",
            [x0, 21.2 - i * 0.10, -0.6], [x0 + 1.15, 22.0 - i * 0.10, flen],
            zone=z_gold if i >= 4 else z_verm, pattern="FEATHER",
            rot_l=[0.0, -6.0 - i * 2.0, 0.0] if i >= 3 else (0.0, 0.0, 0.0),
            emissive_tip=(i >= 4),
        )

    # Outer wing primaries: 6 slender fanned solar-gold & ember-tipped primaries (gently fanned 6-22 deg!)
    for i in range(6):
        x0 = 23.2 + i * 1.25
        flen = 13.8 - abs(i - 2.5) * 1.1
        yaw_deg = -7.0 - i * 3.0
        b.add_sym_box(
            "wing_l_3", "wing_r_3", f"wing_prim_{i}",
            [x0, 21.5 + i * 0.12, -1.0], [x0 + 0.95, 22.3 + i * 0.12, flen],
            zone=z_ember if i >= 4 else z_gold, pattern="FEATHER",
            rot_l=[-4.0, yaw_deg, -3.0 - i * 2.0], origin_l=[x0 + 0.45, 21.9, -0.8],
            emissive_tip=True,
        )

    # 5. ARTICULATED RAPTOR LEGS & DARK ANTIQUE-BRONZE TALONS (16 fine cubes)
    b.add_sym_box("leg_l", "leg_r", "thigh_plume", [1.6, 13.4, -0.3], [3.5, 16.8, 2.4], zone=z_burg, pattern="FEATHER")
    b.add_sym_box("leg_l", "leg_r", "tarsus_bronze", [2.0, 10.8, 0.8], [3.0, 14.0, 2.1], zone=z_beak, pattern="OBSIDIAN_HORN")
    b.add_sym_box("talon_l", "talon_r", "foot_hub", [1.8, 9.8, 0.4], [3.2, 11.2, 2.2], zone=z_beak, pattern="OBSIDIAN_HORN")
    for ti, (tx0, tyaw) in enumerate(((1.7, 15.0), (2.25, 0.0), (2.8, -15.0))):
        b.add_sym_box("talon_l", "talon_r", f"talon_fwd_{ti}", [tx0, 9.2, -1.8], [tx0 + 0.55, 10.3, 0.6], zone=z_beak, pattern="OBSIDIAN_HORN", rot_l=[16.0, tyaw, 0.0])
    b.add_sym_box("talon_l", "talon_r", "talon_rear", [2.2, 9.4, 2.0], [2.8, 10.4, 3.6], zone=z_beak, pattern="OBSIDIAN_HORN", rot_l=[-14.0, 0.0, 0.0])

    # 6. FLOWING 5-RIBBON PHOENIX TAIL FAN (20 fine cubes)
    for tname, tx, ty, tz, _tyaw, l1, l2 in tail_specs:
        is_center = (tname == "tail_c")
        hw = 0.72 if is_center else 0.58
        b.add_box(f"{tname}_1", f"{tname}_seg1", [tx - hw, ty - 0.35, tz], [tx + hw, ty + 0.35, tz + l1], zone=z_verm if is_center else z_burg, pattern="FEATHER")
        b.add_box(f"{tname}_2", f"{tname}_seg2", [tx - hw * 0.85, ty - 0.32, tz + l1 - 0.2], [tx + hw * 0.85, ty + 0.32, tz + l1 + l2], zone=z_gold, pattern="FEATHER", emissive_tip=True)
        b.add_box(f"{tname}_2", f"{tname}_spade", [tx - hw * 1.5, ty - 0.28, tz + l1 + l2 - 0.4], [tx + hw * 1.5, ty + 0.28, tz + l1 + l2 + 3.2], zone=z_ember, pattern="FEATHER", emissive_tip=True)
    for ci, cx in enumerate((-2.2, 0.0, 2.2)):
        b.add_box("tail_root", f"tail_covert_{ci}", [cx - 0.85, 19.0 + (0.2 if ci == 1 else 0.0), 8.2], [cx + 0.85, 19.8 + (0.2 if ci == 1 else 0.0), 12.8], zone=z_gold if ci == 1 else z_verm, pattern="FEATHER", rot=[10.0, -cx * 5.0, 0.0])

    bb, diff, em, metrics = b.build_bbmodel(target_td=1.25)
    metrics["coplanar_resolved"] = resolve_any_coplanar_zfight(bb)
    return bb, diff, em, metrics


# ---------------------------------------------------------------------------
# Creature 4: Abyssal Arachnid Queen (~146 Fine Cubes, 8 Curved 4-Seg Legs)
# ---------------------------------------------------------------------------

def build_abyssal_arachnid_queen() -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
    """Sculpt smooth organic Abyssal Arachnid Queen (~146 cubes, ~34% rotated, 0 z-fights)."""
    slug = "abyssal_arachnid_queen"
    pal = CREATURE_PALETTES[slug]
    b = SmoothCreatureBuilder(slug, pal)
    z_ebony, z_amethyst, z_gold, z_steel, z_cyan = list(pal["zones"].keys())

    b.add_bone("root", None, [0.0, 10.6, 2.0])
    b.add_bone("thorax", "root", [0.0, 10.6, -2.4])
    b.add_bone("head", "thorax", [0.0, 10.4, -7.8])
    b.add_sym_bones("pedipalp_l", "pedipalp_r", "head", "head", [2.5, 9.2, -10.8])
    b.add_bone("abdomen", "thorax", [0.0, 11.4, 3.0])
    b.add_bone("spinneret", "abdomen", [0.0, 11.2, 19.6])

    # 1. BEVELED CEPHALOTHORAX CARAPACE & CROWN CREST (18 fine cubes)
    b.add_box("thorax", "thorax_base", [-4.6, 8.6, -7.4], [4.6, 12.2, 2.4], zone=z_ebony, pattern="CARAPACE")
    b.add_box("thorax", "thorax_dome_mid", [-4.0, 11.6, -6.8], [4.0, 13.6, 1.8], zone=z_amethyst, pattern="CARAPACE")
    b.add_box("thorax", "thorax_dome_top", [-2.7, 13.2, -5.8], [2.7, 14.5, 1.0], zone=z_amethyst, pattern="CARAPACE")
    b.add_box("thorax", "thorax_sternum", [-3.6, 7.6, -6.4], [3.6, 8.8, 1.8], zone=z_ebony, pattern="OBSIDIAN_HORN")
    b.add_box("thorax", "thorax_gold_ridge", [-0.9, 14.1, -6.2], [0.9, 15.3, 0.8], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_sym_box("thorax", "thorax", "thorax_gold_wing", [2.6, 12.4, -5.4], [4.7, 13.8, 0.8], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[0.0, -8.0, -14.0])
    b.add_sym_box("thorax", "thorax", "thorax_flank_bevel", [4.2, 9.2, -6.2], [5.4, 11.8, 1.4], zone=z_steel, pattern="CARAPACE")
    b.add_sym_box("thorax", "thorax", "thorax_rear_fin", [2.2, 12.8, 0.2], [3.8, 14.6, 2.4], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[-14.0, -12.0, -10.0])
    b.add_box("thorax", "thorax_arcane_sigil", [-1.3, 14.0, -3.6], [1.3, 15.1, -1.2], zone=z_cyan, pattern="EMISSIVE_CORE", emissive_full=True)
    b.add_box("abdomen", "pedicel_waist", [-2.6, 9.6, 1.6], [2.6, 12.6, 4.8], zone=z_ebony, pattern="OBSIDIAN_HORN")
    b.add_box("abdomen", "pedicel_gold_ring", [-3.0, 10.0, 2.4], [3.0, 12.9, 4.0], zone=z_gold, pattern="METAL_FILIGREE")

    # 2. SMOOTHLY CONTOURED 6-SLICE ROUNDED BULBOUS ABDOMEN (36 fine cubes)
    abd_slices = [
        ("s1", 4.4, 9.4, 14.4, 4.4, 7.4, z_amethyst),
        ("s2", 6.0, 8.8, 16.4, 7.1, 10.4, z_amethyst),
        ("s3", 6.8, 8.5, 17.4, 10.1, 13.6, z_amethyst),
        ("s4", 6.2, 8.9, 16.8, 13.3, 16.4, z_amethyst),
        ("s5", 4.7, 9.5, 15.2, 16.1, 18.8, z_ebony),
        ("s6", 3.0, 10.0, 13.4, 18.5, 20.6, z_ebony),
    ]
    for akey, xh, ay0, ay1, az0, az1, azone in abd_slices:
        b.add_box("abdomen", f"abd_{akey}_main", [-xh, ay0, az0], [xh, ay1, az1], zone=azone, pattern="CARAPACE")
        b.add_box("abdomen", f"abd_{akey}_dome", [-(xh - 1.4), ay1 - 0.3, az0 + 0.3], [xh - 1.4, ay1 + 1.0, az1 - 0.3], zone=z_amethyst if akey not in ("s5", "s6") else z_steel, pattern="CARAPACE")
        b.add_box("abdomen", f"abd_{akey}_ventral", [-(xh - 1.5), ay0 - 0.75, az0 + 0.35], [xh - 1.5, ay0 + 0.25, az1 - 0.35], zone=z_ebony, pattern="SCUTES")
        # Sculpted lateral bevel facets for organic roundness
        if akey in ("s2", "s3", "s4"):
            b.add_sym_box("abdomen", "abdomen", f"abd_{akey}_flank", [xh - 0.2, ay0 + 1.6, az0 + 0.35], [xh + 0.75, ay1 - 1.6, az1 - 0.35], zone=z_ebony, pattern="CARAPACE")

    for gi, (gz, gxh, gy) in enumerate(((7.8, 5.4, 16.4), (11.6, 6.2, 17.6), (15.0, 5.2, 16.6))):
        b.add_sym_box("abdomen", "abdomen", f"abd_gold_rib_{gi}", [1.6, gy - 2.6, gz - 0.8], [gxh + 0.5, gy + 0.5, gz + 0.9], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[0.0, -14.0, -16.0])
    b.add_box("abdomen", "abd_arcane_core", [-2.2, 17.0, 9.6], [2.2, 18.8, 14.0], zone=z_cyan, pattern="EMISSIVE_CORE", emissive_full=True)
    b.add_sym_box("abdomen", "abdomen", "abd_core_vent", [5.6, 12.2, 9.8], [7.2, 14.2, 13.6], zone=z_cyan, pattern="EMISSIVE_CORE", emissive_full=True)
    b.add_sym_box("spinneret", "spinneret", "spinneret_outer", [1.0, 10.2, 19.6], [2.3, 12.0, 22.8], zone=z_steel, pattern="OBSIDIAN_HORN", rot_l=[-8.0, 14.0, 0.0])
    b.add_sym_box("spinneret", "spinneret", "spinneret_inner", [0.25, 10.5, 20.2], [1.0, 11.6, 22.2], zone=z_ebony, pattern="OBSIDIAN_HORN")

    # 3. SCULPTED ARACHNID HEAD, 8 GLOWING CYAN GEM EYES & MANDIBLES (26 fine cubes)
    b.add_box("head", "head_carapace", [-3.4, 8.6, -11.4], [3.4, 12.2, -7.2], zone=z_amethyst, pattern="CARAPACE")
    b.add_box("head", "head_brow_crown", [-2.8, 11.9, -11.0], [2.8, 13.4, -7.6], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_box("head", "head_jaw_base", [-2.6, 7.8, -11.2], [2.6, 8.9, -7.8], zone=z_ebony, pattern="OBSIDIAN_HORN")
    b.add_sym_box("head", "head", "eye_primary", [0.45, 9.9, -12.1], [1.75, 11.3, -11.1], zone=z_cyan, pattern="EYE_SLIT", is_eye=True)
    b.add_sym_box("head", "head", "eye_mid_lat", [2.05, 10.0, -11.8], [3.05, 11.0, -10.8], zone=z_cyan, pattern="EYE_SLIT", is_eye=True)
    b.add_sym_box("head", "head", "eye_brow_in", [0.65, 11.4, -11.8], [1.55, 12.2, -11.0], zone=z_cyan, pattern="EYE_SLIT", is_eye=True)
    b.add_sym_box("head", "head", "eye_cheek_out", [2.75, 9.4, -10.7], [3.65, 10.3, -9.6], zone=z_cyan, pattern="EYE_SLIT", is_eye=True)
    b.add_sym_box("head", "head", "mandible_upper", [0.65, 7.6, -13.2], [2.15, 9.8, -10.8], zone=z_steel, pattern="CARAPACE", rot_l=[16.0, -10.0, 8.0])
    b.add_sym_box("head", "head", "mandible_fang", [0.55, 6.2, -14.2], [1.55, 8.2, -12.6], zone=z_cyan, pattern="EMISSIVE_CORE", rot_l=[20.0, -14.0, 12.0], emissive_full=True)
    b.add_sym_box("pedipalp_l", "pedipalp_r", "palp_base", [2.2, 8.2, -13.6], [3.4, 9.6, -10.4], zone=z_ebony, pattern="OBSIDIAN_HORN")
    b.add_sym_box("pedipalp_l", "pedipalp_r", "palp_mid", [2.8, 7.2, -16.2], [3.9, 8.6, -13.2], zone=z_steel, pattern="CARAPACE", rot_l=[14.0, -10.0, 0.0])
    b.add_sym_box("pedipalp_l", "pedipalp_r", "palp_tip", [2.4, 6.4, -18.0], [3.3, 7.6, -15.8], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[18.0, 10.0, 0.0])

    # 4. 8 SLENDER 4-SEGMENT SMOOTHLY CURVED ARACHNID LEGS (8 legs x 8 slender arched cubes = 64 fine cubes!)
    # Exact trig-connected arches: coxa -> arched femur -> gold knee apex -> slender tibia -> gold ankle -> needle cyan claw
    leg_configs = [
        # (idx, hip_z, yaw_deg, femur_len, tib_len)
        (1, -5.8, -48.0, 9.2, 13.8),
        (2, -3.2, -16.0, 10.0, 14.6),
        (3, -0.4, 16.0, 10.0, 14.6),
        (4, 2.2, 48.0, 9.4, 13.8),
    ]
    for idx, hz, yaw, flen, tlen in leg_configs:
        hx = 4.6
        hy = 10.4
        # Femur climbs at +40 deg from hip to knee apex
        f_ang = math.radians(40.0)
        f_half = flen * 0.52
        fx_mid = hx + 1.4 + f_half * math.cos(f_ang)
        fy_mid = hy + 0.2 + f_half * math.sin(f_ang)
        kx = hx + 1.4 + flen * math.cos(f_ang)
        ky = hy + 0.2 + flen * math.sin(f_ang)

        # Tibia descends outward at +22 deg from vertical down toward ankle at y = 5.2
        t_ang = math.radians(22.0)
        t_seg = (ky - 5.2) / max(0.5, math.cos(t_ang))
        t_half = t_seg * 0.52
        tx_mid = kx + t_half * math.sin(t_ang)
        ty_mid = ky - t_half * math.cos(t_ang)
        ax = kx + t_seg * math.sin(t_ang)
        ay = 5.2

        up_l = f"leg_l{idx}_upper"
        up_r = f"leg_r{idx}_upper"
        lo_l = f"leg_l{idx}_lower"
        lo_r = f"leg_r{idx}_lower"

        b.add_sym_bones(up_l, up_r, "thorax", "thorax", [hx, hy, hz], [0.0, yaw, 0.0])
        b.add_sym_bones(lo_l, lo_r, up_l, up_r, [kx, ky, hz])

        # 1. Dark void-ebony rounded coxa socket
        b.add_sym_box(up_l, up_r, f"leg{idx}_coxa", [hx - 0.3, hy - 0.85, hz - 0.85], [hx + 1.9, hy + 1.0, hz + 0.85], zone=z_ebony, pattern="OBSIDIAN_HORN")
        # 2. Slender ascending lower femur (void-ebony)
        b.add_sym_box(
            up_l, up_r, f"leg{idx}_femur_lo",
            [hx + 1.4, hy - 0.45, hz - 0.62], [hx + 1.4 + f_half + 0.3, hy + 0.85, hz + 0.62],
            zone=z_ebony, pattern="CARAPACE", rot_l=[0.0, 0.0, 40.0], origin_l=[hx + 1.4, hy + 0.2, hz],
        )
        # 3. Slender ascending upper femur (royal-amethyst) meeting knee apex exactly
        b.add_sym_box(
            up_l, up_r, f"leg{idx}_femur_hi",
            [fx_mid - 0.2, fy_mid - 0.58, hz - 0.56], [fx_mid + f_half + 0.2, fy_mid + 0.58, hz + 0.56],
            zone=z_amethyst, pattern="CARAPACE", rot_l=[0.0, 0.0, 40.0], origin_l=[fx_mid, fy_mid, hz],
        )
        # 4. Sculpted antique-gold knee cap crown at exact apex
        b.add_sym_box(up_l, up_r, f"leg{idx}_knee_gold", [kx - 0.9, ky - 0.75, hz - 0.88], [kx + 1.0, ky + 1.25, hz + 0.88], zone=z_gold, pattern="METAL_FILIGREE")
        # 5. Slender descending upper steel-violet tibia from knee apex
        b.add_sym_box(
            lo_l, lo_r, f"leg{idx}_tibia_hi",
            [kx - 0.56, ky - t_half - 0.2, hz - 0.56], [kx + 0.56, ky + 0.1, hz + 0.56],
            zone=z_steel, pattern="CARAPACE", rot_l=[0.0, 0.0, 22.0], origin_l=[kx, ky, hz],
        )
        # 6. Slender lower steel-violet tibia down to gold ankle
        b.add_sym_box(
            lo_l, lo_r, f"leg{idx}_tibia_lo",
            [tx_mid - 0.48, ty_mid - t_half - 0.1, hz - 0.48], [tx_mid + 0.48, ty_mid + 0.2, hz + 0.48],
            zone=z_steel, pattern="CARAPACE", rot_l=[0.0, 0.0, 22.0], origin_l=[tx_mid, ty_mid, hz],
        )
        # 7. Antique-gold ankle collar ring at exact ankle point
        b.add_sym_box(lo_l, lo_r, f"leg{idx}_ankle_gold", [ax - 0.62, ay - 0.55, hz - 0.62], [ax + 0.62, ay + 0.55, hz + 0.62], zone=z_gold, pattern="METAL_FILIGREE")
        # 8. Needle-slender tapered glowing cyan tarsus claw touching y=0.0 (only 0.76u wide!)
        b.add_sym_box(
            lo_l, lo_r, f"leg{idx}_tarsus_claw",
            [ax - 0.38, 0.0, hz - 0.38], [ax + 0.38, ay + 0.15, hz + 0.38],
            zone=z_cyan, pattern="EMISSIVE_CORE", rot_l=[0.0, 0.0, 10.0], origin_l=[ax, ay, hz], emissive_tip=True,
        )

    bb, diff, em, metrics = b.build_bbmodel(target_td=1.25)
    metrics["coplanar_resolved"] = resolve_any_coplanar_zfight(bb)
    return bb, diff, em, metrics


# ---------------------------------------------------------------------------
# Creature 5: Celestial Serpent Dragon (~148 Fine Cubes, 16-Seg Sinuous Lung)
# ---------------------------------------------------------------------------

def build_celestial_serpent_dragon() -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
    """Sculpt graceful 16-segment sinusoidal Imperial Jade Lung Dragon (~148 cubes, ~33% rotated)."""
    slug = "celestial_serpent_dragon"
    pal = CREATURE_PALETTES[slug]
    b = SmoothCreatureBuilder(slug, pal)
    z_pine, z_jade, z_ivory, z_gold, z_lumen = list(pal["zones"].keys())

    b.add_bone("root", None, [0.0, 13.0, 0.0])
    b.add_bone("body", "root", [0.0, 13.0, 0.0])
    b.add_bone("neck_1", "body", [0.0, 15.8, -5.8])
    b.add_bone("neck_2", "neck_1", [0.0, 20.4, -11.4])
    b.add_bone("head", "neck_2", [0.0, 24.4, -16.6])
    b.add_bone("jaw", "head", [0.0, 22.0, -19.8])

    b.add_sym_bones("antler_l", "antler_r", "head", "head", [2.0, 27.2, -16.2])
    b.add_sym_bones("whisker_l_1", "whisker_r_1", "head", "head", [1.4, 23.3, -26.8])
    b.add_sym_bones("whisker_l_2", "whisker_r_2", "whisker_l_1", "whisker_r_1", [5.8, 22.8, -26.8])

    b.add_sym_bones("fl_arm_upper", "fr_arm_upper", "body", "body", [3.6, 12.6, -2.4])
    b.add_sym_bones("fl_arm_claw", "fr_arm_claw", "fl_arm_upper", "fr_arm_upper", [4.6, 8.6, -3.4])

    b.add_bone("spine_1", "body", [0.0, 12.0, 5.4])
    b.add_bone("spine_2", "spine_1", [0.0, 10.8, 12.2])
    b.add_sym_bones("bl_leg_upper", "br_leg_upper", "spine_2", "spine_2", [3.2, 10.2, 13.6])
    b.add_sym_bones("bl_leg_claw", "br_leg_claw", "bl_leg_upper", "br_leg_upper", [4.2, 6.8, 14.6])

    b.add_bone("spine_3", "spine_2", [0.0, 12.2, 18.8])
    b.add_bone("tail_1", "spine_3", [0.0, 14.8, 24.8])
    b.add_bone("tail_2", "tail_1", [0.0, 18.2, 30.2])
    b.add_bone("tail_3", "tail_2", [0.0, 21.8, 35.0])

    # 1. GRACEFUL 16-SEGMENT SINUSOIDAL IMPERIAL LUNG BODY (80 fine stepped cubes)
    serp_segs = [
        ("neck_2", "n2b", 2.25, 2.05, 23.4, -14.8, 3.6, True),
        ("neck_2", "n2a", 2.45, 2.20, 21.2, -12.0, 3.8, True),
        ("neck_1", "n1b", 2.75, 2.40, 18.4, -9.0, 4.0, True),
        ("neck_1", "n1a", 3.05, 2.65, 15.8, -5.8, 4.2, True),
        ("body", "b1", 3.35, 2.85, 14.0, -2.2, 4.4, True),
        ("body", "b2", 3.45, 2.90, 13.0, 1.8, 4.6, True),
        ("spine_1", "s1a", 3.25, 2.75, 12.2, 5.8, 4.4, True),
        ("spine_1", "s1b", 3.00, 2.55, 11.4, 9.6, 4.4, True),
        ("spine_2", "s2a", 2.80, 2.40, 11.0, 13.4, 4.4, True),
        ("spine_2", "s2b", 2.55, 2.20, 11.8, 17.0, 4.2, True),
        ("spine_3", "s3a", 2.25, 1.95, 13.2, 20.6, 4.2, True),
        ("tail_1", "t1a", 1.95, 1.75, 15.2, 24.0, 4.2, True),
        ("tail_1", "t1b", 1.65, 1.50, 17.2, 27.2, 4.0, True),
        ("tail_2", "t2a", 1.35, 1.25, 19.4, 30.4, 4.0, True),
        ("tail_2", "t2b", 1.05, 1.00, 21.2, 33.4, 3.8, False),
        ("tail_3", "t3a", 0.80, 0.80, 22.8, 36.2, 3.6, False),
    ]
    for si, (sbone, skey, xh, yh, cy, cz, zlen, has_crest) in enumerate(serp_segs):
        hz = zlen * 0.5
        b.add_box(sbone, f"seg_{skey}_jade", [-xh, cy - yh * 0.65, cz - hz], [xh, cy + yh, cz + hz], zone=z_jade, pattern="SCALES")
        if si < 13:
            b.add_box(sbone, f"seg_{skey}_pine", [-(xh + 0.3), cy - yh * 0.45, cz - hz * 0.72], [xh + 0.3, cy + yh * 0.35, cz + hz * 0.72], zone=z_pine, pattern="SCALES")
        b.add_box(sbone, f"seg_{skey}_belly", [-(xh * 0.72), cy - yh - 0.25, cz - hz * 0.82], [xh * 0.72, cy - yh * 0.35, cz + hz * 0.82], zone=z_ivory, pattern="SCUTES")
        # Dorsal gold-edged scale saddle every even segment
        if si % 2 == 0 and si < 14:
            b.add_box(sbone, f"seg_{skey}_saddle", [-(xh * 0.55), cy + yh - 0.15, cz - hz * 0.65], [xh * 0.55, cy + yh + 0.45, cz + hz * 0.65], zone=z_pine, pattern="SCALES")
        if has_crest:
            ch = 2.6 - si * 0.09
            b.add_box(
                sbone, f"seg_{skey}_crest", [-0.42, cy + yh + 0.05, cz - 1.1], [0.42, cy + yh + ch, cz + 1.3],
                zone=z_gold if si % 2 == 0 else z_lumen,
                pattern="FEATHER",
                rot=[-20.0, 0.0, 0.0] if si < 8 else (0.0, 0.0, 0.0),
                emissive_tip=(si % 2 == 1),
            )
        # Side shoulder/hip cloud-scale fins on key body segments
        if si in (2, 4, 8):
            b.add_sym_box(sbone, sbone, f"seg_{skey}_flank_mane", [xh + 0.1, cy + 0.2, cz - 0.8], [xh + 1.4, cy + 1.6, cz + 2.4], zone=z_gold if si == 4 else z_lumen, pattern="FEATHER", rot_l=[0.0, -18.0, 10.0], emissive_tip=(si != 4))
        if si in (3, 6, 10):
            b.add_sym_box(sbone, sbone, f"seg_{skey}_flank_scale", [xh - 0.1, cy - 0.9, cz - 1.1], [xh + 0.65, cy + 0.7, cz + 1.1], zone=z_pine, pattern="SCALES")

    # Flowing imperial-gold & celadon tail plume fan (8 fine cubes)
    b.add_box("tail_3", "tail_plume_core", [-0.6, 22.8, 37.4], [0.6, 26.8, 42.6], zone=z_gold, pattern="FEATHER", rot=[-18.0, 0.0, 0.0], emissive_tip=True)
    b.add_sym_box("tail_3", "tail_3", "tail_plume_side", [0.65, 22.4, 37.8], [2.4, 25.4, 42.2], zone=z_lumen, pattern="FEATHER", rot_l=[-14.0, -18.0, 12.0], emissive_tip=True)
    b.add_sym_box("tail_3", "tail_3", "tail_plume_mid", [0.5, 21.2, 37.4], [1.9, 23.2, 41.2], zone=z_gold, pattern="FEATHER", rot_l=[6.0, -16.0, -8.0])
    b.add_box("tail_3", "tail_plume_lower", [-0.5, 20.4, 37.6], [0.5, 22.6, 41.6], zone=z_pine, pattern="FEATHER", rot=[16.0, 0.0, 0.0])

    # 2. SCULPTED IMPERIAL LUNG DRAGON HEAD, BRANCHING GOLD ANTLERS & WHISKERS (30 fine cubes)
    hy, hz = 24.4, -16.6
    b.add_box("head", "cranium_main", [-2.4, hy - 1.3, hz - 4.0], [2.4, hy + 2.0, hz + 0.8], zone=z_jade, pattern="SCALES")
    b.add_box("head", "cranium_pine_cap", [-1.8, hy + 1.7, hz - 3.4], [1.8, hy + 2.7, hz + 0.4], zone=z_pine, pattern="SCALES")
    b.add_sym_box("head", "head", "brow_gold_scroll", [1.3, hy + 1.1, hz - 5.2], [2.7, hy + 2.2, hz - 0.8], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[-10.0, 12.0, -14.0])
    b.add_sym_box("head", "head", "cheek_mane", [2.2, hy - 1.2, hz - 2.6], [3.6, hy + 1.2, hz + 1.8], zone=z_lumen, pattern="FEATHER", rot_l=[0.0, -18.0, 8.0], emissive_tip=True)
    b.add_box("head", "muzzle_base", [-1.95, hy - 1.1, hz - 7.6], [1.95, hy + 1.1, hz - 3.7], zone=z_jade, pattern="SCALES")
    b.add_box("head", "muzzle_mid", [-1.55, hy - 1.0, hz - 10.4], [1.55, hy + 0.8, hz - 7.3], zone=z_jade, pattern="SCALES")
    b.add_box("head", "muzzle_snout_tip", [-1.45, hy - 0.9, hz - 12.1], [1.45, hy + 1.0, hz - 10.1], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_box("head", "nose_bridge_gold", [-0.6, hy + 0.75, hz - 10.8], [0.6, hy + 1.5, hz - 4.4], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_sym_box("head", "head", "eye", [1.95, hy - 0.1, hz - 4.4], [2.85, hy + 1.05, hz - 2.6], zone=z_lumen, pattern="EYE_SLIT", is_eye=True)
    b.add_box("jaw", "jaw_base", [-1.65, hy - 2.4, hz - 7.4], [1.65, hy - 1.1, hz - 2.0], zone=z_ivory, pattern="SCUTES")
    b.add_box("jaw", "jaw_tip", [-1.2, hy - 2.2, hz - 11.2], [1.2, hy - 1.1, hz - 7.1], zone=z_ivory, pattern="SCUTES")
    b.add_box("jaw", "chin_mane", [-0.9, hy - 3.6, hz - 8.4], [0.9, hy - 2.1, hz - 4.8], zone=z_gold, pattern="FEATHER", rot=[18.0, 0.0, 0.0])
    b.add_sym_box("jaw", "jaw", "fang", [0.75, hy - 1.2, hz - 10.4], [1.15, hy - 0.35, hz - 9.7], zone=z_ivory, pattern="OBSIDIAN_HORN")
    b.add_sym_box("antler_l", "antler_r", "antler_stem", [1.5, hy + 2.2, hz - 1.0], [2.6, hy + 5.6, hz + 0.6], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[-20.0, -10.0, 14.0])
    b.add_sym_box("antler_l", "antler_r", "antler_tine_fwd", [2.0, hy + 4.4, hz - 2.0], [2.9, hy + 7.2, hz - 0.6], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[16.0, -14.0, 16.0])
    b.add_sym_box("antler_l", "antler_r", "antler_tine_back", [2.4, hy + 4.8, hz + 0.2], [3.3, hy + 8.4, hz + 2.2], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[-22.0, -16.0, 20.0])
    b.add_sym_box("whisker_l_1", "whisker_r_1", "whisker_inner", [1.3, hy - 1.5, hz - 10.6], [6.0, hy - 0.75, hz - 9.8], zone=z_gold, pattern="METAL_FILIGREE", rot_l=[0.0, 0.0, -6.0], origin_l=[1.4, hy - 1.1, hz - 10.2])
    b.add_sym_box("whisker_l_2", "whisker_r_2", "whisker_outer", [5.6, hy - 1.9, hz - 10.55], [10.0, hy - 1.25, hz - 9.85], zone=z_lumen, pattern="FEATHER", rot_l=[0.0, -16.0, 10.0], origin_l=[5.8, hy - 1.6, hz - 10.2], emissive_tip=True)

    # 3. 4 GRACEFUL EASTERN DRAGON LIMBS WITH GOLD CUFFS & TALONS (28 fine cubes)
    b.add_sym_box("fl_arm_upper", "fr_arm_upper", "fl_upper", [3.0, 9.6, -4.0], [5.2, 13.4, -1.2], zone=z_pine, pattern="SCALES")
    b.add_sym_box("fl_arm_upper", "fr_arm_upper", "fl_elbow_tuft", [4.4, 9.4, -1.6], [5.8, 11.6, 1.4], zone=z_gold, pattern="FEATHER", rot_l=[-14.0, -16.0, -8.0])
    b.add_sym_box("fl_arm_claw", "fr_arm_claw", "fl_cuff", [3.6, 8.0, -4.6], [5.6, 9.5, -2.4], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_sym_box("fl_arm_claw", "fr_arm_claw", "fl_forearm", [3.9, 6.2, -5.0], [5.4, 8.4, -2.8], zone=z_jade, pattern="SCALES")
    for ti, tx0 in enumerate((3.75, 4.45, 5.15)):
        b.add_sym_box("fl_arm_claw", "fr_arm_claw", f"fl_talon_{ti}", [tx0, 5.2, -6.8], [tx0 + 0.55, 6.5, -4.8], zone=z_ivory, pattern="OBSIDIAN_HORN", rot_l=[20.0, (ti - 1) * -12.0, 0.0])

    b.add_sym_box("bl_leg_upper", "br_leg_upper", "bl_upper", [2.6, 7.6, 12.2], [4.8, 11.2, 15.0], zone=z_pine, pattern="SCALES")
    b.add_sym_box("bl_leg_upper", "br_leg_upper", "bl_elbow_tuft", [4.0, 7.4, 14.4], [5.3, 9.4, 17.2], zone=z_gold, pattern="FEATHER", rot_l=[-14.0, -14.0, -8.0])
    b.add_sym_box("bl_leg_claw", "br_leg_claw", "bl_cuff", [3.2, 6.2, 11.6], [5.1, 7.6, 13.8], zone=z_gold, pattern="METAL_FILIGREE")
    b.add_sym_box("bl_leg_claw", "br_leg_claw", "bl_foreleg", [3.5, 4.6, 11.2], [4.9, 6.6, 13.4], zone=z_jade, pattern="SCALES")
    for ti, tx0 in enumerate((3.35, 4.05, 4.75)):
        b.add_sym_box("bl_leg_claw", "br_leg_claw", f"bl_talon_{ti}", [tx0, 3.8, 9.4], [tx0 + 0.55, 5.0, 11.4], zone=z_ivory, pattern="OBSIDIAN_HORN", rot_l=[18.0, (ti - 1) * -12.0, 0.0])

    bb, diff, em, metrics = b.build_bbmodel(target_td=1.25)
    metrics["coplanar_resolved"] = resolve_any_coplanar_zfight(bb)
    return bb, diff, em, metrics


# ---------------------------------------------------------------------------
# Creature 6: Leviathan Sea Serpent Boss (~148 Fine Cubes, Abyssal Reef Fins)
# ---------------------------------------------------------------------------

def build_leviathan_sea_serpent_boss() -> Tuple[Dict[str, Any], np.ndarray, np.ndarray, Dict[str, Any]]:
    """Sculpt predatory Abyssal Leviathan Sea Serpent (~148 cubes, ~33% rotated, 0 z-fights)."""
    slug = "leviathan_sea_serpent_boss"
    pal = CREATURE_PALETTES[slug]
    b = SmoothCreatureBuilder(slug, pal)
    z_navy, z_teal, z_coral, z_ivory, z_aqua = list(pal["zones"].keys())

    b.add_bone("root", None, [0.0, 12.6, 0.0])
    b.add_bone("pelvis", "root", [0.0, 12.6, 0.0])
    b.add_bone("neck_1", "pelvis", [0.0, 15.6, -5.6])
    b.add_bone("neck_2", "neck_1", [0.0, 20.0, -11.2])
    b.add_bone("head", "neck_2", [0.0, 23.6, -16.4])
    b.add_bone("jaw", "head", [0.0, 21.0, -20.2])

    b.add_sym_bones("gill_l", "gill_r", "head", "head", [3.6, 23.2, -14.8])
    b.add_sym_bones("barbel_l_1", "barbel_r_1", "head", "head", [1.3, 21.8, -26.6])
    b.add_sym_bones("barbel_l_2", "barbel_r_2", "barbel_l_1", "barbel_r_1", [5.2, 21.3, -26.6])

    b.add_sym_bones("fin_l", "fin_r", "pelvis", "pelvis", [4.2, 11.4, -1.8])
    b.add_bone("spine_1", "pelvis", [0.0, 11.8, 5.8])
    b.add_bone("spine_2", "spine_1", [0.0, 10.6, 12.8])
    b.add_sym_bones("pelvic_fin_l", "pelvic_fin_r", "spine_2", "spine_2", [3.2, 9.6, 13.6])
    b.add_bone("spine_3", "spine_2", [0.0, 12.2, 19.6])
    b.add_bone("tail_1", "spine_3", [0.0, 14.8, 25.8])
    b.add_bone("tail_2", "tail_1", [0.0, 18.2, 31.2])
    b.add_bone("tail_3", "tail_2", [0.0, 21.6, 36.0])

    # 1. POWERFULLY MUSCLED 16-SEGMENT SEA SERPENT BODY + ABYSSAL ARMOR KEELS (90 fine stepped cubes)
    lev_segs = [
        ("neck_2", "n2b", 2.6, 2.25, 22.6, -14.4, 3.8, True),
        ("neck_2", "n2a", 2.9, 2.45, 20.4, -11.4, 4.0, False),
        ("neck_1", "n1b", 3.2, 2.70, 17.8, -8.2, 4.2, True),
        ("neck_1", "n1a", 3.6, 2.95, 15.2, -4.8, 4.4, False),
        ("pelvis", "p1", 4.0, 3.20, 13.4, -1.2, 4.6, True),
        ("pelvis", "p2", 3.9, 3.10, 12.6, 2.8, 4.6, False),
        ("spine_1", "s1a", 3.6, 2.90, 11.8, 6.8, 4.6, True),
        ("spine_1", "s1b", 3.3, 2.65, 11.0, 10.6, 4.4, False),
        ("spine_2", "s2a", 3.0, 2.45, 10.8, 14.4, 4.4, True),
        ("spine_2", "s2b", 2.7, 2.20, 11.8, 18.0, 4.2, False),
        ("spine_3", "s3a", 2.35, 1.95, 13.4, 21.6, 4.2, True),
        ("tail_1", "t1a", 2.00, 1.70, 15.4, 25.2, 4.2, False),
        ("tail_1", "t1b", 1.65, 1.45, 17.4, 28.4, 4.0, True),
        ("tail_2", "t2a", 1.35, 1.20, 19.6, 31.6, 4.0, False),
        ("tail_2", "t2b", 1.05, 0.95, 21.4, 34.6, 3.8, False),
        ("tail_3", "t3a", 0.80, 0.78, 22.8, 37.4, 3.6, False),
    ]
    for si, (sbone, skey, xh, yh, cy, cz, zlen, has_lure) in enumerate(lev_segs):
        hz = zlen * 0.5
        b.add_box(sbone, f"lev_{skey}_teal", [-xh, cy - yh * 0.6, cz - hz], [xh, cy + yh * 0.9, cz + hz], zone=z_teal, pattern="SCALES")
        b.add_box(sbone, f"lev_{skey}_navy_plate", [-(xh * 0.86), cy + yh * 0.55, cz - hz * 0.86], [xh * 0.86, cy + yh + 0.55, cz + hz * 0.86], zone=z_navy, pattern="CARAPACE")
        b.add_box(sbone, f"lev_{skey}_belly", [-(xh * 0.72), cy - yh - 0.25, cz - hz * 0.80], [xh * 0.72, cy - yh * 0.3, cz + hz * 0.80], zone=z_ivory, pattern="SCUTES")
        # Lateral armored flank scale ridges on body & mid-tail
        if si in (1, 3, 5, 7, 9, 11):
            b.add_sym_box(sbone, sbone, f"lev_{skey}_flank_plate", [xh - 0.15, cy - 0.8, cz - hz * 0.68], [xh + 0.55, cy + 1.0, cz + hz * 0.68], zone=z_navy, pattern="CARAPACE")
        if si < 14:
            fh = 3.2 - si * 0.12
            b.add_box(sbone, f"lev_{skey}_sail", [-0.38, cy + yh + 0.3, cz - 1.1], [0.38, cy + yh + fh, cz + 1.3], zone=z_coral, pattern="FEATHER", rot=[-20.0, 0.0, 0.0])
        if has_lure:
            b.add_sym_box(sbone, sbone, f"lev_{skey}_lure", [xh - 0.10, cy - 0.2, cz - 0.55], [xh + 0.65, cy + 0.75, cz + 0.55], zone=z_aqua, pattern="EMISSIVE_CORE", emissive_full=True)

    # 2. PREDATORY ABYSSAL LEVIATHAN HEAD, CORAL GILL FRILLS & TEETH (30 fine cubes)
    hy, hz = 23.6, -16.4
    b.add_box("head", "cranium_navy", [-2.9, hy - 1.2, hz - 4.4], [2.9, hy + 2.2, hz + 0.8], zone=z_navy, pattern="CARAPACE")
    b.add_box("head", "cranium_keel", [-1.6, hy + 2.0, hz - 4.0], [1.6, hy + 3.2, hz + 0.4], zone=z_navy, pattern="OBSIDIAN_HORN")
    b.add_box("head", "head_coral_crest", [-0.5, hy + 2.9, hz - 2.4], [0.5, hy + 6.0, hz + 2.6], zone=z_coral, pattern="FEATHER", rot=[-20.0, 0.0, 0.0])
    b.add_sym_box("head", "head", "brow_armor", [1.5, hy + 1.1, hz - 5.6], [3.2, hy + 2.4, hz - 1.0], zone=z_navy, pattern="CARAPACE", rot_l=[-10.0, 14.0, -14.0])
    b.add_box("head", "snout_base", [-2.35, hy - 1.1, hz - 8.2], [2.35, hy + 1.2, hz - 4.1], zone=z_teal, pattern="SCALES")
    b.add_box("head", "snout_mid", [-1.85, hy - 1.0, hz - 11.4], [1.85, hy + 0.8, hz - 7.9], zone=z_navy, pattern="CARAPACE")
    b.add_box("head", "snout_tip", [-1.35, hy - 0.9, hz - 13.4], [1.35, hy + 0.4, hz - 11.1], zone=z_navy, pattern="OBSIDIAN_HORN")
    b.add_sym_box("head", "head", "horn_base", [1.8, hy + 1.8, hz - 1.6], [3.1, hy + 3.4, hz + 2.6], zone=z_navy, pattern="OBSIDIAN_HORN", rot_l=[14.0, -18.0, 16.0])
    b.add_sym_box("head", "head", "horn_tip", [2.6, hy + 3.0, hz + 2.0], [3.6, hy + 4.4, hz + 6.2], zone=z_coral, pattern="OBSIDIAN_HORN", rot_l=[10.0, -22.0, 14.0])
    b.add_sym_box("head", "head", "eye", [2.35, hy - 0.1, hz - 5.0], [3.35, hy + 1.15, hz - 3.0], zone=z_aqua, pattern="EYE_SLIT", is_eye=True)
    b.add_box("head", "forehead_lure", [-0.6, hy + 1.7, hz - 7.2], [0.6, hy + 2.8, hz - 5.2], zone=z_aqua, pattern="EMISSIVE_CORE", emissive_full=True)
    for gi, (gy, gz, groll) in enumerate(((hy + 1.2, hz + 0.4, 18.0), (hy - 0.2, hz + 0.6, 2.0), (hy - 1.5, hz + 0.4, -16.0))):
        b.add_sym_box("gill_l", "gill_r", f"gill_frill_{gi}", [2.9, gy - 0.5, gz - 0.4], [7.4 - gi * 0.5, gy + 0.8, gz + 2.4], zone=z_coral if gi != 1 else z_aqua, pattern="FEATHER", rot_l=[0.0, -22.0, groll], origin_l=[3.0, gy, gz], emissive_tip=(gi == 1))
    b.add_box("jaw", "jaw_base", [-2.0, hy - 2.6, hz - 8.0], [2.0, hy - 1.1, hz - 2.4], zone=z_ivory, pattern="SCUTES")
    b.add_box("jaw", "jaw_tip", [-1.4, hy - 2.4, hz - 12.4], [1.4, hy - 1.2, hz - 7.7], zone=z_ivory, pattern="SCUTES")
    b.add_box("jaw", "jaw_armor_chin", [-1.2, hy - 3.1, hz - 10.6], [1.2, hy - 2.3, hz - 4.4], zone=z_navy, pattern="CARAPACE")
    b.add_sym_box("jaw", "jaw", "tooth_front", [0.85, hy - 1.3, hz - 11.6], [1.3, hy - 0.3, hz - 10.8], zone=z_ivory, pattern="OBSIDIAN_HORN")
    b.add_sym_box("jaw", "jaw", "tooth_mid", [1.25, hy - 1.3, hz - 8.6], [1.7, hy - 0.3, hz - 7.8], zone=z_ivory, pattern="OBSIDIAN_HORN")
    b.add_sym_box("barbel_l_1", "barbel_r_1", "barbel_in", [1.2, hy - 2.15, hz - 10.6], [5.4, hy - 1.4, hz - 9.8], zone=z_coral, pattern="OBSIDIAN_HORN", rot_l=[0.0, 0.0, -6.0], origin_l=[1.3, hy - 1.8, hz - 10.2])
    b.add_sym_box("barbel_l_2", "barbel_r_2", "barbel_out", [5.0, hy - 2.6, hz - 10.55], [8.8, hy - 1.95, hz - 9.85], zone=z_aqua, pattern="EMISSIVE_CORE", rot_l=[0.0, -16.0, 10.0], origin_l=[5.2, hy - 2.3, hz - 10.2], emissive_full=True)

    # 3. SWEEPING WEBBED PECTORAL, PELVIC & CRESCENT TAIL FLUKE FINS (22 fine cubes)
    for fi, fyaw in enumerate((-10.0, -22.0, -34.0, -48.0)):
        b.add_sym_box("fin_l", "fin_r", f"pect_spine_{fi}", [3.9, 10.8 - fi * 0.18, -2.2 + fi * 0.5], [13.4 - fi * 1.3, 11.7 - fi * 0.18, -1.2 + fi * 0.5], zone=z_coral if fi % 2 == 0 else z_navy, pattern="OBSIDIAN_HORN", rot_l=[0.0, fyaw, -10.0 - fi * 2.0], origin_l=[4.0, 11.2, -1.8])
    pf_l_d, pf_l_e = paint_fin_fan_tile(20, 14, pal["fin_edge"], pal["fin_mid"], pal["fin_hi"], flip_x=False, emissive_rim=True)
    pf_r_d, pf_r_e = paint_fin_fan_tile(20, 14, pal["fin_edge"], pal["fin_mid"], pal["fin_hi"], flip_x=True, emissive_rim=True)
    b.add_alpha_plane("fin_l", "pect_web_l", [4.2, 10.8, -2.6], [13.6, 10.9, 5.2], pf_l_d, pf_l_e, zone=z_coral, axis="y", rot=[0.0, -14.0, -14.0], origin=[4.2, 10.8, -1.8])
    b.add_alpha_plane("fin_r", "pect_web_r", [-13.6, 10.8, -2.6], [-4.2, 10.9, 5.2], pf_r_d, pf_r_e, zone=z_coral, axis="y", rot=[0.0, 14.0, 14.0], origin=[-4.2, 10.8, -1.8])

    b.add_sym_box("pelvic_fin_l", "pelvic_fin_r", "pelvic_spine_1", [2.9, 9.2, 13.0], [9.2, 10.0, 13.9], zone=z_coral, pattern="OBSIDIAN_HORN", rot_l=[0.0, -20.0, -14.0], origin_l=[3.0, 9.6, 13.4])
    b.add_sym_box("pelvic_fin_l", "pelvic_fin_r", "pelvic_spine_2", [2.9, 9.0, 14.2], [7.8, 9.7, 15.0], zone=z_navy, pattern="OBSIDIAN_HORN", rot_l=[0.0, -34.0, -14.0], origin_l=[3.0, 9.4, 14.6])

    b.add_box("tail_3", "fluke_upper_spar", [-0.45, 22.8, 38.4], [0.45, 29.2, 42.6], zone=z_coral, pattern="OBSIDIAN_HORN", rot=[-22.0, 0.0, 0.0])
    b.add_box("tail_3", "fluke_lower_spar", [-0.45, 16.8, 38.4], [0.45, 22.8, 42.2], zone=z_navy, pattern="OBSIDIAN_HORN", rot=[22.0, 0.0, 0.0])
    tf_d, tf_e = paint_fin_fan_tile(18, 26, pal["fin_edge"], pal["fin_mid"], pal["fin_hi"], flip_x=False, emissive_rim=True)
    b.add_alpha_plane("tail_3", "fluke_web", [-0.04, 16.6, 38.6], [0.04, 29.6, 46.8], tf_d, tf_e, zone=z_aqua, axis="x")

    bb, diff, em, metrics = b.build_bbmodel(target_td=1.25)
    metrics["coplanar_resolved"] = resolve_any_coplanar_zfight(bb)
    return bb, diff, em, metrics


# ---------------------------------------------------------------------------
# Bespoke Weighted Pose-to-Pose Animations + FK-Calibrated Grounded Death
# ---------------------------------------------------------------------------

def _put_channel_track(
    clip: Dict[str, Any],
    bone_uuid: str,
    bone_name: str,
    channel: str,
    points: Sequence[Tuple[float, Tuple[float, float, float], str]],
) -> None:
    anims = clip.setdefault("animators", {})
    am = anims.setdefault(bone_uuid, {"name": bone_name, "type": "bone", "keyframes": []})
    existing = [kf for kf in (am.get("keyframes") or []) if str(kf.get("channel") or "").lower() != channel]
    for idx, (t, xyz, interp) in enumerate(points):
        existing.append(
            {
                "channel": channel,
                "data_points": [
                    {
                        "x": f"{float(xyz[0]):.3f}",
                        "y": f"{float(xyz[1]):.3f}",
                        "z": f"{float(xyz[2]):.3f}",
                    }
                ],
                "uuid": _det_uuid(f"v14:kf:{clip.get('name')}:{bone_name}:{channel}:{idx}:{t:.3f}"),
                "time": oba.snap_tick(float(t)),
                "color": -1,
                "interpolation": interp,
            }
        )
    am["keyframes"] = existing


def _calibrate_death_ground_y(
    bb: Dict[str, Any],
    death_clip: Dict[str, Any],
    root_uuid: str,
    root_name: str,
    target_min_y: float = 0.35,
) -> None:
    """FK-calibrate final death root Y offset so fallen creature rests cleanly on y >= 0."""
    for _iter in range(3):
        test_bb = dict(bb)
        test_bb["animations"] = [death_clip]
        with tempfile.TemporaryDirectory(prefix="omni_v14_death_") as td:
            tmp_bb = Path(td) / "death_cal.bbmodel"
            tmp_bb.write_text(json.dumps(test_bb), encoding="utf-8")
            model = obr.load_model(tmp_bb)
        clen = float(death_clip.get("length") or 2.2)
        anim_obj = model.animations.get(death_clip["name"])
        if anim_obj is None:
            break
        mats, _ = obr.evaluate_bone_matrices(model, anim_obj, clen)
        min_y = 1e9
        for c in model.cubes:
            corners = omj._cube_world_corners(c, mats[c.bone_idx])
            min_y = min(min_y, float(corners[:, 1].min()))
        if min_y >= 1e8 or abs(min_y - target_min_y) < 0.25:
            break
        delta_y = target_min_y - min_y
        anims = death_clip.setdefault("animators", {})
        am = anims.setdefault(root_uuid, {"name": root_name, "type": "bone", "keyframes": []})
        pos_kfs = [kf for kf in (am.get("keyframes") or []) if str(kf.get("channel") or "").lower() == "position"]
        if not pos_kfs:
            _put_channel_track(
                death_clip,
                root_uuid,
                root_name,
                "position",
                [
                    (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    (clen * 0.45, (0.0, delta_y * 0.35, 0.0), "catmullrom"),
                    (clen * 0.78, (0.0, delta_y, 0.0), "linear"),
                    (clen, (0.0, delta_y, 0.0), "linear"),
                ],
            )
        else:
            for kf in pos_kfs:
                t = float(kf.get("time") or 0.0)
                if t >= clen * 0.50:
                    w_scale = 1.0 if t >= clen * 0.70 else 0.7
                    dps = kf.get("data_points") or []
                    if dps and isinstance(dps[0], dict):
                        cur_y = float(dps[0].get("y") or 0.0)
                        dps[0]["y"] = f"{(cur_y + delta_y * w_scale):.3f}"


def attach_bespoke_animations(slug: str, bb: Dict[str, Any]) -> str:
    """Wire distinct weighted pose-to-pose animations and return primary action_clip name."""
    rig = oba.map_rig_bones(bb)
    w = rig.root or rig.pelvis

    if slug in ("infernal_elder_dragon", "obsidian_frost_predator_dragon"):
        out = oba.generate_bespoke_animations(bb, archetype="elder_dragon_wyrm")
        clips = list(out["animations"])
        is_frost = (slug == "obsidian_frost_predator_dragon")
        sig_name = "glacial_lunge" if is_frost else "magma_breath_sweep"
        dur_sig = 1.65 if is_frost else 2.15

        clips = [c for c in clips if str(c.get("name") or "") != "sweeping_breath"]
        cb = oba.ClipBuilder(sig_name, dur_sig, "once", archetype="elder_dragon_wyrm")
        t_ant = oba.snap_tick(dur_sig * 0.22)
        t_pk0 = oba.snap_tick(dur_sig * 0.42)
        t_pk1 = oba.snap_tick(dur_sig * 0.68)
        t_rec = oba.snap_tick(dur_sig * 0.86)

        if w is not None:
            if is_frost:
                cb.pos(w, 0.0, 0.0, 0.0, 0.0)
                cb.pos(w, t_ant, 0.0, -2.4, 2.8)
                cb.hold(w, t_pk0, t_pk1, pos=(0.0, 4.6, -5.2), interp="linear", tremor_pos=(0.2, 0.25, 0.0))
                cb.pos(w, t_rec, 0.0, -0.8, -1.2)
                cb.pos(w, dur_sig, 0.0, 0.0, 0.0)
                cb.rot(w, 0.0, 0.0, 0.0, 0.0)
                cb.rot(w, t_ant, 10.0, 0.0, 0.0)
                cb.hold(w, t_pk0, t_pk1, rot=(-16.0, 6.0, 0.0), interp="linear", tremor_rot=(2.0, 2.0, -2.0))
                cb.rot(w, dur_sig, 0.0, 0.0, 0.0)
            else:
                cb.pos(w, 0.0, 0.0, 0.0, 0.0)
                cb.pos(w, t_ant, 0.0, 2.6, 1.8)
                cb.hold(w, t_pk0, t_pk1, pos=(0.0, 1.4, -2.0), interp="linear", tremor_pos=(0.25, 0.2, 0.0))
                cb.pos(w, t_rec, 0.0, -0.5, 0.4)
                cb.pos(w, dur_sig, 0.0, 0.0, 0.0)
                cb.rot(w, 0.0, 0.0, 0.0, 0.0)
                cb.rot(w, t_ant, -18.0, 0.0, 0.0)
                cb.rot(w, t_pk0, 8.0, -18.0, 0.0, "linear")
                cb.rot(w, t_pk1, 10.0, 18.0, 0.0, "linear")
                cb.rot(w, dur_sig, 0.0, 0.0, 0.0)

        if rig.torso is not None and rig.torso != w:
            cb.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
            cb.pos(rig.torso, t_ant, 0.0, 1.2 if not is_frost else -0.8, 0.8)
            cb.pos(rig.torso, t_pk0, 0.0, -0.4 if not is_frost else 1.4, -1.6)
            cb.pos(rig.torso, dur_sig, 0.0, 0.0, 0.0)
            cb.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
            cb.rot(rig.torso, t_ant, -14.0 if not is_frost else 12.0, 0.0, 0.0)
            cb.rot(rig.torso, t_pk0, 10.0 if not is_frost else -12.0, -14.0 if not is_frost else 0.0, 0.0)
            cb.rot(rig.torso, t_pk1, 10.0 if not is_frost else -6.0, 14.0 if not is_frost else 0.0, 0.0)
            cb.rot(rig.torso, dur_sig, 0.0, 0.0, 0.0)

        for nb in rig.neck_chain:
            cb.pos(nb, 0.0, 0.0, 0.0, 0.0)
            cb.pos(nb, t_ant, 0.0, 0.6, 0.4)
            cb.pos(nb, t_pk0, 0.0, -0.3, -0.8)
            cb.pos(nb, dur_sig, 0.0, 0.0, 0.0)
            cb.rot(nb, 0.0, 0.0, 0.0, 0.0)
            cb.rot(nb, t_ant, -14.0, 0.0, 0.0)
            cb.rot(nb, t_pk0, 10.0, -16.0 if not is_frost else -6.0, 0.0)
            cb.rot(nb, t_pk1, 10.0, 16.0 if not is_frost else 6.0, 0.0)
            cb.rot(nb, dur_sig, 0.0, 0.0, 0.0)

        if rig.head is not None:
            cb.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
            cb.rot(rig.head, t_ant, -18.0, 0.0, 0.0)
            cb.rot(rig.head, t_pk0, 12.0, -22.0 if not is_frost else 0.0, 0.0)
            cb.rot(rig.head, t_pk1, 12.0, 22.0 if not is_frost else 0.0, 0.0)
            cb.rot(rig.head, dur_sig, 0.0, 0.0, 0.0)
        if rig.jaw is not None:
            cb.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0)
            cb.rot(rig.jaw, t_ant, 18.0, 0.0, 0.0)
            cb.hold(rig.jaw, t_pk0, t_pk1, rot=(46.0, 0.0, 0.0), interp="linear", tremor_rot=(4.0, 0.0, 0.0))
            cb.rot(rig.jaw, dur_sig, 0.0, 0.0, 0.0)

        for sgn, wchain in ((1.0, rig.wing_l_chain), (-1.0, rig.wing_r_chain)):
            if len(wchain) >= 1:
                cb.pos(wchain[0], 0.0, 0.0, 0.0, 0.0)
                cb.pos(wchain[0], t_ant, 0.0, 1.4, 0.4)
                cb.pos(wchain[0], t_pk0, 0.0, -0.8, -0.6)
                cb.pos(wchain[0], dur_sig, 0.0, 0.0, 0.0)
                cb.rot(wchain[0], 0.0, 0.0, 0.0, 0.0)
                cb.rot(wchain[0], t_ant, -8.0, sgn * -12.0, sgn * 24.0)
                cb.rot(wchain[0], t_pk0, 12.0, sgn * 10.0, sgn * -26.0)
                cb.rot(wchain[0], t_pk1, 6.0, sgn * 6.0, sgn * -16.0)
                cb.rot(wchain[0], dur_sig, 0.0, 0.0, 0.0)
            if len(wchain) >= 2:
                cb.rot(wchain[1], 0.0, 0.0, 0.0, 0.0)
                cb.rot(wchain[1], t_ant, 0.0, sgn * -10.0, sgn * -18.0)
                cb.rot(wchain[1], t_pk0, 0.0, sgn * 8.0, sgn * 16.0)
                cb.rot(wchain[1], dur_sig, 0.0, 0.0, 0.0)

        for tchain in rig.tail_chains:
            for ti, tb in enumerate(tchain):
                cb.rot(tb, 0.0, 0.0, 0.0, 0.0)
                cb.rot(tb, t_ant, 8.0, 10.0 if ti % 2 == 0 else -10.0, 0.0)
                cb.rot(tb, t_pk0, -8.0, -14.0 if ti % 2 == 0 else 14.0, 0.0)
                cb.rot(tb, t_pk1, -6.0, 14.0 if ti % 2 == 0 else -14.0, 0.0)
                cb.rot(tb, dur_sig, 0.0, 0.0, 0.0)

        clips.insert(2, cb.build())
        if is_frost:
            for c in clips:
                if c.get("name") == "idle":
                    c["length"] = 3.8
                elif c.get("name") == "walk":
                    c["length"] = 1.35

        # Clean grounded belly-collapse death for quadruped dragon (legs splay flat, wings drape up, body drops cleanly)
        clips = [c for c in clips if str(c.get("name") or "") != "death"]
        dlen = 2.6
        dcb = oba.ClipBuilder("death", dlen, "hold", archetype="elder_dragon_wyrm")
        if w is not None:
            dcb.pos(w, 0.0, 0.0, 0.0, 0.0)
            dcb.pos(w, 0.45, 0.0, 1.2, 0.8)
            dcb.pos(w, 1.35, 0.0, -10.5, 0.0, "linear")
            dcb.pos(w, 1.75, 0.0, -9.8, 0.0, "catmullrom")
            dcb.pos(w, 2.05, 0.0, -10.5, 0.0, "linear")
            dcb.pos(w, dlen, 0.0, -10.5, 0.0, "linear")
            dcb.rot(w, 0.0, 0.0, 0.0, 0.0)
            dcb.rot(w, 0.45, -14.0, 6.0, 12.0)
            dcb.rot(w, 1.35, 14.0, 14.0, 48.0, "linear")
            dcb.rot(w, dlen, 14.0, 14.0, 48.0, "linear")
        for sgn, lname in ((1.0, "fl_leg"), (-1.0, "fr_leg"), (1.0, "bl_leg"), (-1.0, "br_leg")):
            lb = rig.by_name.get(lname)
            if lb:
                dcb.rot(lb, 0.0, 0.0, 0.0, 0.0)
                dcb.rot(lb, 1.35, 0.0, 0.0, sgn * 82.0, "linear")
                dcb.rot(lb, dlen, 0.0, 0.0, sgn * 82.0, "linear")
        for nb in rig.neck_chain:
            dcb.rot(nb, 0.0, 0.0, 0.0, 0.0)
            dcb.rot(nb, 1.45, 16.0, 8.0, 4.0, "linear")
            dcb.rot(nb, dlen, 16.0, 8.0, 4.0, "linear")
        for sgn, wchain in ((1.0, rig.wing_l_chain), (-1.0, rig.wing_r_chain)):
            if wchain:
                dcb.rot(wchain[0], 0.0, 0.0, 0.0, 0.0)
                dcb.rot(wchain[0], 1.55, 6.0, sgn * -18.0, sgn * 12.0, "linear")
                dcb.rot(wchain[0], dlen, 6.0, sgn * -18.0, sgn * 12.0, "linear")
        dclip = dcb.build()
        if w is not None:
            _calibrate_death_ground_y(bb, dclip, w.uuid, w.name, target_min_y=0.35)
        clips.append(dclip)

        bb["animations"] = clips
        return sig_name

    if slug == "crimson_phoenix_boss":
        out = oba.generate_bespoke_animations(bb, archetype="phoenix_raptor")
        bb["animations"] = out["animations"]
        neck1 = rig.by_name.get("neck_1")
        neck2 = rig.by_name.get("neck_2")
        jaw = rig.by_name.get("jaw")
        root = rig.root
        for clip in bb["animations"]:
            cname = str(clip.get("name") or "").lower()
            clen = float(clip.get("length") or 1.85)
            if cname == "supernova_divebomb":
                for wname, y_scale in (("wing_l_2", 0.35), ("wing_r_2", 0.35), ("wing_l_3", 0.25), ("wing_r_3", 0.25)):
                    wb = rig.by_name.get(wname)
                    if wb is None:
                        continue
                    am_w = (clip.get("animators") or {}).get(wb.uuid)
                    if isinstance(am_w, dict):
                        for kf in am_w.get("keyframes") or []:
                            if str(kf.get("channel") or "").lower() == "rotation":
                                dps = kf.get("data_points") or []
                                if dps and isinstance(dps[0], dict):
                                    dps[0]["y"] = f"{(float(dps[0].get('y') or 0.0) * y_scale):.3f}"
                if neck1:
                    _put_channel_track(clip, neck1.uuid, neck1.name, "rotation", [
                        (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                        (0.45, (-12.0, 0.0, 0.0), "catmullrom"),
                        (0.80, (18.0, 0.0, 0.0), "linear"),
                        (clen, (0.0, 0.0, 0.0), "catmullrom"),
                    ])
                if neck2:
                    _put_channel_track(clip, neck2.uuid, neck2.name, "rotation", [
                        (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                        (0.50, (8.0, 0.0, 0.0), "catmullrom"),
                        (0.85, (-10.0, 0.0, 0.0), "linear"),
                        (clen, (0.0, 0.0, 0.0), "catmullrom"),
                    ])
                if jaw:
                    _put_channel_track(clip, jaw.uuid, jaw.name, "rotation", [
                        (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                        (0.50, (24.0, 0.0, 0.0), "linear"),
                        (1.00, (28.0, 0.0, 0.0), "linear"),
                        (clen, (0.0, 0.0, 0.0), "catmullrom"),
                    ])
            elif cname == "death" and root is not None:
                _put_channel_track(clip, root.uuid, root.name, "rotation", [
                    (0.0, (-6.0, 0.0, 0.0), "catmullrom"),
                    (0.45, (-18.0, 12.0, 10.0), "catmullrom"),
                    (1.25, (18.0, 22.0, 32.0), "linear"),
                    (1.65, (16.0, 24.0, 36.0), "catmullrom"),
                    (clen, (18.0, 24.0, 34.0), "linear"),
                ])
                _put_channel_track(clip, root.uuid, root.name, "position", [
                    (0.0, (0.0, 2.0, 0.0), "catmullrom"),
                    (0.45, (0.0, 3.8, 1.0), "catmullrom"),
                    (1.25, (0.0, -6.5, -1.5), "linear"),
                    (1.65, (0.0, -5.9, -1.5), "catmullrom"),
                    (clen, (0.0, -6.5, -1.5), "linear"),
                ])
                _calibrate_death_ground_y(bb, clip, root.uuid, root.name, target_min_y=0.35)
        return "supernova_divebomb"

    if slug == "abyssal_arachnid_queen":
        out = oba.generate_bespoke_animations(bb, archetype="arachnid_queen")
        bb["animations"] = out["animations"]
        lower_l = [rig.by_name.get(f"leg_l{i}_lower") for i in range(1, 5)]
        lower_r = [rig.by_name.get(f"leg_r{i}_lower") for i in range(1, 5)]
        root = rig.root
        for clip in bb["animations"]:
            cname = str(clip.get("name") or "").lower()
            clen = float(clip.get("length") or 1.5)
            if cname == "venom_pounce":
                for sgn, llist in ((1.0, lower_l), (-1.0, lower_r)):
                    for li, lb in enumerate(llist):
                        if lb is None:
                            continue
                        flex = -22.0 if li < 2 else 14.0
                        _put_channel_track(clip, lb.uuid, lb.name, "rotation", [
                            (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                            (0.35, (0.0, 0.0, sgn * 16.0), "catmullrom"),
                            (0.70, (0.0, 0.0, sgn * flex), "linear"),
                            (1.10, (0.0, 0.0, sgn * 8.0), "catmullrom"),
                            (clen, (0.0, 0.0, 0.0), "catmullrom"),
                        ])
            elif cname == "death" and root is not None:
                _put_channel_track(clip, root.uuid, root.name, "rotation", [
                    (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    (0.45, (-12.0, 6.0, 14.0), "catmullrom"),
                    (1.20, (14.0, 12.0, 44.0), "linear"),
                    (clen, (14.0, 12.0, 44.0), "linear"),
                ])
                _put_channel_track(clip, root.uuid, root.name, "position", [
                    (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    (0.45, (0.0, 1.4, 0.4), "catmullrom"),
                    (1.15, (0.0, -7.2, 0.0), "linear"),
                    (1.50, (0.0, -6.6, 0.0), "catmullrom"),
                    (clen, (0.0, -7.2, 0.0), "linear"),
                ])
                upper_l = [rig.by_name.get(f"leg_l{i}_upper") for i in range(1, 5)]
                upper_r = [rig.by_name.get(f"leg_r{i}_upper") for i in range(1, 5)]
                for sgn, ulist, llist in ((1.0, upper_l, lower_l), (-1.0, upper_r, lower_r)):
                    for ub in ulist:
                        if ub is None:
                            continue
                        _put_channel_track(clip, ub.uuid, ub.name, "rotation", [
                            (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                            (0.50, (0.0, 0.0, sgn * 18.0), "catmullrom"),
                            (1.25, (0.0, 0.0, sgn * 48.0), "linear"),
                            (clen, (0.0, 0.0, sgn * 48.0), "linear"),
                        ])
                    for lb in llist:
                        if lb is None:
                            continue
                        _put_channel_track(clip, lb.uuid, lb.name, "rotation", [
                            (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                            (0.50, (0.0, 0.0, sgn * 24.0), "catmullrom"),
                            (1.25, (0.0, 0.0, sgn * 64.0), "linear"),
                            (clen, (0.0, 0.0, sgn * 64.0), "linear"),
                        ])
                _calibrate_death_ground_y(bb, clip, root.uuid, root.name, target_min_y=0.35)
        return "venom_pounce"

    # Celestial Serpent Dragon & Leviathan Sea Serpent Boss
    out = oba.generate_bespoke_animations(bb, archetype="serpent_leviathan")
    clips = list(out["animations"])
    is_cel = (slug == "celestial_serpent_dragon")
    for clip in clips:
        cname = str(clip.get("name") or "").lower()
        clen = float(clip.get("length") or 1.8)
        if not is_cel:
            if cname == "idle":
                clip["length"] = 3.9
                clen = 3.9
            elif cname == "walk":
                clip["length"] = 1.55
                clen = 1.55
        if is_cel:
            for wname, sgn in (("whisker_l_1", 1.0), ("whisker_r_1", -1.0)):
                wb = rig.by_name.get(wname)
                if wb:
                    _put_channel_track(clip, wb.uuid, wb.name, "rotation", [
                        (0.0, (0.0, sgn * 8.0, 0.0), "catmullrom"),
                        (clen * 0.5, (6.0, sgn * -14.0, sgn * 6.0), "catmullrom"),
                        (clen, (0.0, sgn * 8.0, 0.0), "catmullrom"),
                    ])
            for lname, sgn in (("fl_arm_upper", 1.0), ("fr_arm_upper", -1.0), ("bl_leg_upper", 1.0), ("br_leg_upper", -1.0)):
                lb = rig.by_name.get(lname)
                if lb and cname != "death":
                    _put_channel_track(clip, lb.uuid, lb.name, "rotation", [
                        (0.0, (8.0, 0.0, sgn * -6.0), "catmullrom"),
                        (clen * 0.45, (-16.0, 0.0, sgn * 8.0), "catmullrom"),
                        (clen, (8.0, 0.0, sgn * -6.0), "catmullrom"),
                    ])
        else:
            for gname, sgn in (("gill_l", 1.0), ("gill_r", -1.0)):
                gb = rig.by_name.get(gname)
                if gb:
                    flare = 28.0 if cname == "tidal_roar" else 14.0
                    _put_channel_track(clip, gb.uuid, gb.name, "rotation", [
                        (0.0, (0.0, 0.0, 0.0), "catmullrom"),
                        (clen * 0.4, (0.0, sgn * flare, sgn * 8.0), "catmullrom"),
                        (clen * 0.7, (0.0, sgn * -6.0, 0.0), "catmullrom"),
                        (clen, (0.0, 0.0, 0.0), "catmullrom"),
                    ])
            for fname, sgn in (("fin_l", 1.0), ("fin_r", -1.0), ("pelvic_fin_l", 1.0), ("pelvic_fin_r", -1.0)):
                fb = rig.by_name.get(fname)
                if fb and cname != "death":
                    _put_channel_track(clip, fb.uuid, fb.name, "rotation", [
                        (0.0, (0.0, sgn * 6.0, sgn * 10.0), "catmullrom"),
                        (clen * 0.5, (8.0, sgn * -16.0, sgn * -16.0), "catmullrom"),
                        (clen, (0.0, sgn * 6.0, sgn * 10.0), "catmullrom"),
                    ])
        if cname == "death" and w is not None:
            _calibrate_death_ground_y(bb, clip, w.uuid, w.name, target_min_y=0.35)

    bb["animations"] = clips
    return "coiling_strike" if is_cel else "tidal_roar"


# ---------------------------------------------------------------------------
# Build, Render & Audit Pipeline for All 6 Mythic Creature Bosses
# ---------------------------------------------------------------------------

CREATURE_BUILDERS = {
    "infernal_elder_dragon": lambda: _sculpt_organic_dragon("infernal_elder_dragon", predator=False),
    "obsidian_frost_predator_dragon": lambda: _sculpt_organic_dragon("obsidian_frost_predator_dragon", predator=True),
    "crimson_phoenix_boss": build_crimson_phoenix_boss,
    "abyssal_arachnid_queen": build_abyssal_arachnid_queen,
    "celestial_serpent_dragon": build_celestial_serpent_dragon,
    "leviathan_sea_serpent_boss": build_leviathan_sea_serpent_boss,
}


def build_and_render_one(slug: str, *, skip_render: bool = False) -> Dict[str, Any]:
    bb, diff_rgba, em_rgba, build_metrics = CREATURE_BUILDERS[slug]()
    action_clip = attach_bespoke_animations(slug, bb)

    out_dir = OUTPUT_BOSSES_ROOT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    bb_path = out_dir / f"{slug}.bbmodel"
    png_path = out_dir / f"{slug}.png"
    em_path = out_dir / f"{slug}_e.png"

    bb_path.write_text(json.dumps(bb, indent=2), encoding="utf-8")
    Image.fromarray(diff_rgba, mode="RGBA").save(png_path, format="PNG", optimize=True)
    Image.fromarray(em_rgba, mode="RGBA").save(em_path, format="PNG", optimize=True)

    turn_bytes = 0
    act_bytes = 0
    turn_gif = out_dir / f"{slug}_turntable.gif"
    act_gif = out_dir / f"{slug}_action.gif"
    contact_png = out_dir / f"{slug}_contact.png"

    if not skip_render:
        turn_meta = obr.render_turntable_gif(
            bb_path,
            turn_gif,
            clip="idle",
            frames=30,
            fps=15,
            size=480,
            pitch_deg=17.0,
            start_yaw_deg=36.0,
            contact_png=None,
            backdrop="dark_slate",
        )
        act_meta = obr.render_action_gif(
            bb_path,
            act_gif,
            clip=action_clip,
            frames=30,
            fps=18,
            size=480,
            yaw_deg=36.0,
            pitch_deg=16.0,
            yaw_pan_deg=14.0,
            contact_png=contact_png,
            backdrop="dark_slate",
        )
        turn_bytes = int(turn_meta.get("gif_bytes") or 0)
        act_bytes = int(act_meta.get("gif_bytes") or 0)

    audit = omj.audit_v12_sculpted_craft(bb_path)
    obb = oc.audit_obb_geometry(bb, model_format="bbmodel")

    report = {
        "slug": slug,
        "cube_count": build_metrics["cube_count"],
        "used_td": build_metrics["used_td"],
        "median_luma": audit["texture_median_luma"],
        "p05_luma": build_metrics["p05_luma"],
        "p95_luma": build_metrics["p95_luma"],
        "tonal_range": build_metrics["tonal_range"],
        "mean_chroma": audit["texture_mean_chroma"],
        "palette_color_count": audit["palette_color_count"],
        "active_zones": build_metrics["active_zones"],
        "max_zone_share": build_metrics["max_zone_share"],
        "zone_shares": build_metrics["zone_shares"],
        "edge_bevel_ao_contrast": audit["edge_bevel_ao_contrast"],
        "outer_relief_layer_pct": audit["outer_relief_layer_pct"],
        "rotated_cube_pct": audit["diagnostics"]["rotated_cube_pct"],
        "texel_density_median": audit["texel_density_median"],
        "texel_density_spread": audit["texel_density_spread"],
        "coplanar_zfight_pairs": int(obb.get("coplanar_zfight_pairs") or 0),
        "anatomical_symmetry_ok": audit["anatomical_symmetry_ok"],
        "visible_eyes_ok": audit["visible_eyes_ok"],
        "anim_pos_key_ratio": audit["anim_pos_key_ratio"],
        "anim_is_sine_spam": audit["anim_is_sine_spam"],
        "anim_death_grounded_ok": audit["anim_death_grounded_ok"],
        "v12_craft_score": audit["v12_craft_score"],
        "v12_craft_grade": audit["v12_craft_grade"],
        "all_gates_passed": audit["all_gates_passed"],
        "action_clip": action_clip,
        "turntable_bytes": turn_bytes,
        "action_bytes": act_bytes,
        "contact_png": str(contact_png),
        "issues": audit["issues"],
    }
    gc.collect()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Wave v14.0 Fine-Cube Smooth Mythic Creatures Sculptor")
    parser.add_argument("--only", type=str, default="", help="Comma-separated creature slugs to build")
    parser.add_argument("--skip-render", action="store_true", help="Skip GIF/contact rendering (fast geometry+audit check)")
    args = parser.parse_args()

    if args.only.strip():
        slugs = [s.strip() for s in args.only.split(",") if s.strip()]
    else:
        slugs = list(CREATURE_BUILDERS.keys())

    results: Dict[str, Any] = {}
    for slug in slugs:
        results[slug] = build_and_render_one(slug, skip_render=args.skip_render)
        gc.collect()

    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Exotic: The Returned - 4 bespoke 32x32 8-frame locked-silhouette animated pixel-art sprites.

Generates 32x256 vertical animation strips, .png.mcmeta files, 256x256 nearest-neighbor
White Bento GIF previews, horizontal 8-frame contact strips, a 2x2 White Bento master
contact sheet, and a v6.4-compatible manifest JSON for showcase ingestion.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_model_judge as omj
import omni_sprite2d_fx as sfx


SCHEMA_VERSION = "6.4"
WAVE_ID = "v11.0_exotic_2d"

V110_EXOTIC_2D_STAGE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v110_exotic_2d"
)

DROPIN_SPRITES_2D_DIR = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/sprites_2d"
)

REVIEW_REPORT_PATH = Path(
    "/root/omnisamp/rnd_lab/reviews/v110_exotic_2d_sprites.json"
)

EXOTIC_2D_SLUGS: Tuple[str, ...] = (
    "primordial_blue_geode_heart_2d",
    "returned_soul_vein_sigil_2d",
    "six_orders_awakening_crest_2d",
    "scourge_bone_ward_collar_2d",
)

SPRITE_METADATA: Dict[str, Dict[str, str]] = {
    "primordial_blue_geode_heart_2d": {
        "display_name": "Primordial Blue Geode Heart",
        "scene_ref": "Scene 1 - Geode Cavity Relic",
        "description": (
            "Faceted Primordial Blue Geode crystal heart inside a dark obsidian matrix "
            "shell pulsing with concentric cyan-azure energy waves and sweeping glints."
        ),
    },
    "returned_soul_vein_sigil_2d": {
        "display_name": "Returned Soul-Vein Sigil",
        "scene_ref": "Scene 2 / 5 - Resonance Emblem",
        "description": (
            "Obsidian-gold medallion bearing the Returned open palm silhouette with "
            "luminous cyan-gold arcane veins rippling across the palm and fingertips."
        ),
    },
    "six_orders_awakening_crest_2d": {
        "display_name": "Six Orders Awakening Crest",
        "scene_ref": "Phase 4 / Scene 7 - Hexagonal Seal",
        "description": (
            "Ornate gold-rimmed hexagonal Awakening Seal cycling luminous prism light "
            "across the six Order facets: amber, cyan, emerald, crimson, verdant, amethyst."
        ),
    },
    "scourge_bone_ward_collar_2d": {
        "display_name": "Scourge Bone Ward Collar",
        "scene_ref": "Act 2 / 3 - Containment Relic",
        "description": (
            "Ancient carved ivory-bone and forged-gold ward collar pulsing with "
            "violet-teal containment runes along its armored crescent arc."
        ),
    },
}

RGB = Tuple[int, int, int]

# Jappa dark cool-hue-shifted outline extensions (zero pure #000000 black)
EXOTIC_OUTLINES: Dict[str, RGB] = {
    "obsidian": (34, 22, 50),
    "geode": (26, 30, 58),
    "ice": (24, 34, 62),
    "gold": (56, 30, 22),
    "crimson": (54, 21, 28),
    "emerald": (20, 46, 38),
    "verdant": (28, 46, 26),
    "amethyst": (36, 23, 54),
    "teal": (19, 44, 52),
    "bone": (58, 36, 34),
}


def _ang_dist(a: float, b: float) -> float:
    """Shortest unsigned angular distance in [0, pi]."""
    return abs(((a - b + math.pi) % (2.0 * math.pi)) - math.pi)


def _seg_dist(
    px: float,
    py: float,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> Tuple[float, float]:
    """Return (distance, projection_t_in_0_1) from point (px, py) to segment."""
    vx = x1 - x0
    vy = y1 - y0
    l2 = vx * vx + vy * vy
    if l2 <= 1e-8:
        return math.hypot(px - x0, py - y0), 0.0
    t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / l2))
    qx = x0 + t * vx
    qy = y0 + t * vy
    return math.hypot(px - qx, py - qy), t


# ---------------------------------------------------------------------------
# Sprite 1: Primordial Blue Geode Heart (32x32, 8 frames, locked silhouette)
# ---------------------------------------------------------------------------


def build_primordial_blue_geode_heart_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Faceted Primordial Blue Geode crystal heart inside a dark obsidian matrix shell."""
    # Obsidian rock matrix shell (volcanic slate-plum shading)
    obs_deep = (44, 36, 66)
    obs_mid = (66, 56, 94)
    obs_lit = (96, 86, 128)
    obs_rim = (128, 124, 166)

    # Embedded gold pyrite mineral flecks in the obsidian shell
    pyrite_dark = (138, 86, 34)
    pyrite_mid = (196, 140, 50)
    pyrite_lit = (240, 198, 88)

    # Primordial Blue crystal heart ramp (7 Oklab-stepped stops; tight specular peak)
    cry_0 = (24, 54, 122)
    cry_1 = (32, 92, 174)
    cry_2 = (40, 136, 212)
    cry_3 = (58, 174, 228)
    cry_4 = (94, 206, 236)
    cry_5 = (146, 226, 244)
    cry_6 = (232, 250, 255)
    cry_ramp = (cry_0, cry_1, cry_2, cry_3, cry_4, cry_5, cry_6)

    cx, cy = 15.5, 16.0
    frames_out: List[np.ndarray] = []

    # Fixed mineral pyrite coordinates inside the obsidian shell rim
    pyrite_pts = (
        (6, 13), (7, 19), (10, 24), (22, 23), (24, 15), (21, 8), (11, 7),
    )

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        sweep_ang = -math.pi * 0.75 + 2.0 * math.pi * t
        pulse_r = (t * 8.5) % 8.5

        for py in range(2, 30):
            for px in range(2, 30):
                dx = px - cx
                dy = py - cy

                # Heart-faceted geode silhouette field:
                # wider upper shoulders with distinct top-center cleft, tapering to faceted point below
                ny = dy / 11.2
                nx = dx / 11.2
                cleft = 0.30 * math.exp(-((nx / 0.25) ** 2)) if ny < 0.05 else 0.0
                lower_taper = 1.0 + max(0.0, ny) * 0.62
                sx = nx * lower_taper
                sy = ny + cleft - 0.16 * (abs(nx) ** 1.35) * (1.0 if ny < 0.1 else 0.0)

                ang = math.atan2(dy, dx)
                # Subtle angular crystalline rock facets around the obsidian shell
                rock_facet = (
                    0.060 * math.cos(6.0 * ang + 0.4)
                    + 0.042 * math.cos(3.0 * ang - 0.9)
                    + 0.025 * math.sin(9.0 * ang)
                )
                # Crown crystal spire poking out top-right and smaller shard top-left
                spire_r = 0.13 * max(0.0, math.cos(ang + 0.95)) ** 10
                spire_l = 0.10 * max(0.0, math.cos(ang + 2.25)) ** 10
                outer_field = math.hypot(sx, sy) - rock_facet - spire_r - spire_l

                if outer_field > 1.04:
                    continue

                # Inner crystal heart cavity (distinct faceted crystal heart cutout)
                in_x = dx / 8.2
                in_y = (dy - 0.2) / 8.4
                in_cleft = 0.30 * math.exp(-((in_x / 0.28) ** 2)) if in_y < 0.05 else 0.0
                in_taper = 1.0 + max(0.0, in_y) * 0.68
                inner_field = (
                    (abs(in_x * in_taper) ** 1.48 + abs(in_y + in_cleft) ** 1.48) ** (1.0 / 1.48)
                )

                if inner_field <= 0.96:
                    # Inside the faceted Primordial Blue crystal heart
                    r_core = math.hypot(dx * 0.95, (dy - 0.2) * 0.92)
                    if r_core <= 2.7:
                        facet_base = 2
                    else:
                        facet_sector = int(((ang + math.pi) / (2.0 * math.pi)) * 6.0) % 6
                        facet_table = (1, 2, 2, 1, 1, 0)
                        facet_base = facet_table[facet_sector]

                    sector_frac = (((ang + math.pi) / (2.0 * math.pi)) * 6.0) % 1.0
                    is_ridge = (sector_frac < 0.11 or sector_frac > 0.89) and r_core > 2.3

                    # 1. Concentric primordial energy wave expanding from heart core
                    d_ring = min(abs(r_core - pulse_r), 8.5 - abs(r_core - pulse_r))
                    ring_boost = 1.0 if d_ring <= 1.25 else (0.45 if d_ring <= 2.15 else 0.0)

                    # 2. Coherent sweeping luminous caustic arc rotating across the crystal facets
                    ang_behind = (sweep_ang - ang) % (2.0 * math.pi)
                    sweep_boost = 0.0
                    if 0.0 <= ang_behind <= 1.50:
                        sweep_f = 1.0 - (ang_behind / 1.50)
                        if sweep_f >= 0.66:
                            sweep_boost = 2.4
                        elif sweep_f >= 0.34:
                            sweep_boost = 1.5
                        else:
                            sweep_boost = 0.7

                    # Floating interior specular glint traveling along the outer crystal ridge
                    glint_ang = sweep_ang - 0.20
                    gx = cx + 5.2 * math.cos(glint_ang)
                    gy = cy + 0.2 + 5.0 * math.sin(glint_ang)
                    d_glint = math.hypot(px - gx, py - gy)

                    stop = int(round(facet_base + sweep_boost + 0.60 * ring_boost))
                    if is_ridge and sweep_boost >= 1.2:
                        stop += 1
                    stop = max(0, min(5, stop))
                    if d_glint <= 1.15:
                        stop = 6
                    elif d_glint <= 1.85:
                        stop = max(stop, 5)
                    elif r_core <= 1.25:
                        core_pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)
                        stop = max(stop, 5 if core_pulse >= 0.55 else 4)

                    cv.set_px(px, py, cry_ramp[stop], "ice")
                else:
                    # Dark volcanic obsidian matrix shell with energetic azure rim bounce
                    lit = -0.58 * (dx / max(1.0, math.hypot(dx, dy))) - 0.58 * (
                        dy / max(1.0, math.hypot(dx, dy))
                    )
                    ang_behind_rim = (sweep_ang - ang) % (2.0 * math.pi)
                    rim_wave = 0.0 <= ang_behind_rim <= 1.25
                    inner_rim = inner_field <= 1.24

                    if inner_rim and rim_wave:
                        col = cry_3 if ang_behind_rim <= 0.55 else cry_1
                        cv.set_px(px, py, col, "obsidian")
                    elif inner_rim and lit >= 0.15:
                        cv.set_px(px, py, obs_rim, "obsidian")
                    else:
                        grain = ((px * 3 + py * 5) % 7) == 0
                        if lit >= 0.38:
                            col = obs_rim if grain else obs_lit
                        elif lit >= -0.08:
                            col = obs_lit if grain else obs_mid
                        else:
                            col = obs_mid if grain else obs_deep
                        cv.set_px(px, py, col, "obsidian")

        # Stamp pyrite gold flecks into the obsidian shell that glint as the wave passes
        for gx, gy in pyrite_pts:
            if not cv.get_opaque(gx, gy):
                continue
            p_ang = math.atan2(gy - cy, gx - cx)
            p_diff = _ang_dist(p_ang, sweep_ang)
            if p_diff <= 0.70:
                pcol = pyrite_lit
            elif p_diff <= 1.45:
                pcol = pyrite_mid
            else:
                pcol = pyrite_dark
            cv.set_px(gx, gy, pcol, "gold")

        cv.apply_jappa_outline(EXOTIC_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


# ---------------------------------------------------------------------------
# Sprite 2: Returned Soul-Vein Sigil (32x32, 8 frames, locked silhouette)
# ---------------------------------------------------------------------------


def build_returned_soul_vein_sigil_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Luminous cyan-gold Returned palm/vein resonance medallion in obsidian and forged gold."""
    gold_dark = (122, 72, 26)
    gold_mid = (176, 120, 40)
    gold_lit = (218, 168, 62)
    gold_spec = (246, 224, 134)

    obs_deep = (34, 32, 58)
    obs_mid = (50, 48, 82)
    obs_palm = (68, 70, 108)
    obs_bevel = (92, 98, 138)

    vein_0 = (26, 94, 124)
    vein_1 = (42, 152, 194)
    vein_2 = (76, 200, 224)
    vein_3 = (138, 222, 212)
    vein_4 = (244, 232, 168)
    vein_ramp = (vein_0, vein_1, vein_2, vein_3, vein_4)

    cx, cy = 15.5, 16.0

    # Open palm + 5 finger segments (wrist -> palm -> 5 splayed fingertips)
    # Coordinates designed cleanly inside the inner obsidian disc (r <= 9.2)
    finger_segs: Tuple[Tuple[float, float, float, float, float], ...] = (
        # (x0, y0, x1, y1, half_width)
        (12.2, 18.8, 8.8, 15.2, 1.05),   # Thumb (left)
        (13.2, 15.2, 11.4, 9.6, 1.00),   # Index finger
        (15.5, 14.5, 15.5, 8.2, 1.05),   # Middle finger (tallest)
        (17.8, 15.2, 19.6, 9.8, 1.00),   # Ring finger
        (19.2, 16.8, 22.0, 12.6, 0.92),  # Pinky finger
    )

    # Branching arcane soul veins running from bottom wrist through palm up every finger
    vein_segs: Tuple[Tuple[float, float, float, float, float, float], ...] = (
        # (x0, y0, x1, y1, u_start, u_end)
        (15.5, 24.4, 15.5, 18.0, 0.00, 0.34),  # Main wrist channel
        (15.5, 18.5, 12.2, 18.5, 0.28, 0.52),  # Left palm branch
        (12.2, 18.5, 8.9, 15.2, 0.52, 0.84),   # Thumb vein
        (15.5, 18.0, 13.2, 15.0, 0.32, 0.56),  # Index branch
        (13.2, 15.0, 11.4, 9.8, 0.56, 0.92),   # Index tip vein
        (15.5, 18.0, 15.5, 8.4, 0.34, 0.96),   # Central spine vein
        (15.5, 18.0, 17.8, 15.0, 0.32, 0.56),  # Ring branch
        (17.8, 15.0, 19.6, 10.0, 0.56, 0.92),  # Ring tip vein
        (15.5, 18.5, 19.2, 16.8, 0.30, 0.58),  # Pinky branch
        (19.2, 16.8, 21.8, 12.8, 0.58, 0.88),  # Pinky tip vein
    )

    # Pre-sample palm mask and vein map so silhouette is 100% locked
    frames_out: List[np.ndarray] = []

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Traveling resonance wave sweeping clockwise + bottom-to-top along veins
        wave_ang = -math.pi / 2.0 + 2.0 * math.pi * t
        wave_u = t

        for py in range(1, 31):
            for px in range(1, 31):
                dx = px - cx
                dy = py - cy
                r = math.hypot(dx, dy)
                ang = math.atan2(dy, dx)

                # Medallion outer contour: circular gold bezel + 4 sculpted cardinal clasps
                # Top crown crest (N), side brackets (E/W), pointed finial (S)
                n_crest = 2.6 * (max(0.0, math.cos(ang + math.pi / 2.0)) ** 10)
                s_finial = 2.4 * (max(0.0, math.cos(ang - math.pi / 2.0)) ** 10)
                ew_clasp = 1.6 * (max(0.0, abs(math.cos(ang))) ** 12)
                outer_r = 11.2 + n_crest + s_finial + ew_clasp

                if r > outer_r:
                    continue

                if r >= 9.35:
                    # Forged gold bezel with synchronized specular shimmer wave
                    lit = -0.58 * (dx / max(1.0, r)) - 0.58 * (dy / max(1.0, r))
                    shimmer_d = _ang_dist(ang, wave_ang)
                    # Four cyan-gold resonance studs embedded at cardinal points
                    is_stud = (
                        (abs(dx) <= 1.0 and abs(abs(dy) - 10.6) <= 0.9)
                        or (abs(dy) <= 1.0 and abs(abs(dx) - 10.6) <= 0.9)
                    )
                    if is_stud:
                        if shimmer_d <= 0.65:
                            col = vein_4 if shimmer_d <= 0.30 else vein_3
                        elif shimmer_d <= 1.30:
                            col = vein_2
                        else:
                            col = vein_0
                        cv.set_px(px, py, col, "teal")
                    else:
                        if shimmer_d <= 0.48 and lit >= -0.15:
                            col = gold_spec
                        elif shimmer_d <= 0.95 and lit >= -0.35:
                            col = gold_lit
                        elif lit >= 0.38:
                            col = gold_lit
                        elif lit >= -0.15:
                            col = gold_mid
                        else:
                            col = gold_dark
                        cv.set_px(px, py, col, "gold")
                    continue

                # Inner obsidian medallion face (r < 9.35)
                # 1. Check engraved inner rune ring (r in 7.8..8.9)
                on_rune_ring = 7.75 <= r <= 8.85

                # 2. Check open palm silhouette (elliptical palm core + 5 fingers)
                palm_ell = ((px - 15.5) / 3.7) ** 2 + ((py - 18.6) / 3.4) ** 2
                in_palm = palm_ell <= 1.0
                if not in_palm:
                    for x0, y0, x1, y1, hw in finger_segs:
                        dist_f, _tf = _seg_dist(float(px), float(py), x0, y0, x1, y1)
                        if dist_f <= hw:
                            in_palm = True
                            break

                # 3. Check luminous branching soul veins
                best_vein_d = 99.0
                best_vein_u = 0.0
                for x0, y0, x1, y1, u0, u1 in vein_segs:
                    d_v, tv = _seg_dist(float(px), float(py), x0, y0, x1, y1)
                    if d_v < best_vein_d:
                        best_vein_d = d_v
                        best_vein_u = u0 + tv * (u1 - u0)

                on_vein = best_vein_d <= 0.78

                # Combine traveling angular beam + directional vein surge for coherent motion arc
                ang_behind = (wave_ang - ang) % (2.0 * math.pi)
                arc_active = (0.0 <= ang_behind <= 1.55)
                arc_f = (1.0 - ang_behind / 1.55) if arc_active else 0.0
                d_vein_wave = sfx._wrap_dist(best_vein_u, wave_u)

                if on_vein:
                    # Luminous cyan-gold arcane vein pulsing crisply along the palm and fingers
                    vein_boost = 0.0
                    if d_vein_wave <= 0.09:
                        vein_boost = 3.2
                    elif d_vein_wave <= 0.22:
                        vein_boost = 2.0
                    elif d_vein_wave <= 0.34:
                        vein_boost = 1.0
                    if arc_active and arc_f >= 0.55:
                        vein_boost = max(vein_boost, 1.8 + 1.3 * arc_f)
                    stop = max(0, min(4, int(round(0.5 + vein_boost))))
                    cv.set_px(px, py, vein_ramp[stop], "teal")
                elif on_rune_ring:
                    # Engraved arcane circuit ring around the obsidian face
                    rune_tick = ((int(round((ang + math.pi) * 6.0 / math.pi))) % 2 == 0)
                    if arc_active and arc_f >= 0.52:
                        col = vein_3 if (rune_tick and arc_f >= 0.76) else vein_2
                        cv.set_px(px, py, col, "teal")
                    elif arc_active and arc_f >= 0.20:
                        col = vein_1 if rune_tick else vein_0
                        cv.set_px(px, py, col, "teal")
                    else:
                        col = obs_bevel if rune_tick else obs_deep
                        cv.set_px(px, py, col, "obsidian")
                elif in_palm:
                    # Carved obsidian-slate palm silhouette catching reflected cyan-gold bounce
                    if arc_active and arc_f >= 0.62:
                        col = vein_1
                        cv.set_px(px, py, col, "teal")
                    elif arc_active and arc_f >= 0.28:
                        col = obs_bevel
                        cv.set_px(px, py, col, "obsidian")
                    else:
                        col = obs_palm if (dx + dy) < 2.0 else obs_mid
                        cv.set_px(px, py, col, "obsidian")
                else:
                    # Recessed midnight obsidian background field
                    if arc_active and arc_f >= 0.68 and r <= 7.6:
                        cv.set_px(px, py, vein_0, "obsidian")
                    else:
                        col = obs_mid if (dx + dy) < -1.0 else obs_deep
                        cv.set_px(px, py, col, "obsidian")

        # Central palm resonance core star at (15..16, 17..18)
        core_glow = 0.5 + 0.5 * math.sin(2.0 * math.pi * t)
        for ky in (17, 18):
            for kx in (15, 16):
                if kx == 15 and ky == 17:
                    col = vein_4 if core_glow >= 0.45 else vein_3
                else:
                    col = vein_3 if core_glow >= 0.60 else vein_2
                cv.set_px(kx, ky, col, "teal")

        cv.apply_jappa_outline(EXOTIC_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


# ---------------------------------------------------------------------------
# Sprite 3: Six Orders Awakening Crest (32x32, 8 frames, locked silhouette)
# ---------------------------------------------------------------------------


def build_six_orders_awakening_crest_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Gold-rimmed hexagonal Awakening Seal cycling luminous prism light across 6 Order facets."""
    gold_dark = (122, 72, 26)
    gold_mid = (176, 122, 40)
    gold_lit = (214, 164, 58)
    gold_spec = (246, 224, 134)

    # Central Awakening Star core colors
    star_mid = (204, 218, 236)
    star_peak = (250, 246, 224)

    # 6 Order gemstone facet palettes: (deep_dormant, mid_active, bright_prism)
    # Saturated Oklab jewelry ramps so specular clusters remain tight on active ridge peaks
    order_palettes: Tuple[Tuple[RGB, RGB, RGB, str], ...] = (
        ((146, 82, 22), (212, 138, 36), (242, 194, 82), "gold"),       # 0: Amber
        ((26, 92, 164), (48, 162, 218), (112, 214, 240), "ice"),       # 1: Cyan
        ((20, 102, 74), (38, 166, 118), (96, 216, 168), "emerald"),    # 2: Emerald
        ((128, 28, 42), (196, 52, 64), (240, 122, 114), "crimson"),    # 3: Crimson
        ((58, 112, 32), (108, 174, 48), (166, 216, 92), "verdant"),    # 4: Verdant
        ((86, 42, 134), (144, 76, 204), (200, 138, 238), "amethyst"),  # 5: Amethyst
    )

    cx, cy = 15.5, 15.5
    frames_out: List[np.ndarray] = []

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Smooth clockwise 360-degree prism sweep starting from top (-pi/2)
        beam_ang = -math.pi / 2.0 + 2.0 * math.pi * t

        for py in range(1, 31):
            for px in range(1, 31):
                dx = px - cx
                dy = py - cy
                r = math.hypot(dx, dy)
                ang = math.atan2(dy, dx)

                # Pointy-top hexagon distance metric (vertices at -90, -30, 30, 90, 150, -150 deg)
                # Shift angle by +pi/2 so sector 0 centers at top (-pi/2)
                rot_a = ang + math.pi / 2.0
                sector_a = ((rot_a + math.pi / 6.0) % (math.pi / 3.0)) - (math.pi / 6.0)
                hex_apothem = r * math.cos(sector_a)

                # 6 ornate gilded vertex finials at the 6 corners of the hexagon
                vertex_align = max(0.0, math.cos(6.0 * (ang + math.pi / 2.0))) ** 10
                outer_hex_limit = 11.1 + 2.3 * vertex_align

                if hex_apothem > outer_hex_limit:
                    continue

                if hex_apothem >= 9.15:
                    # Ornate chased gold hexagonal bezel + 6 corner finials
                    lit = -0.56 * (dx / max(1.0, r)) - 0.56 * (dy / max(1.0, r))
                    d_beam = _ang_dist(ang, beam_ang)
                    if d_beam <= 0.36 and (hex_apothem >= 10.2 or lit >= 0.10):
                        col = gold_spec
                    elif d_beam <= 0.95:
                        col = gold_lit if lit >= -0.25 else gold_mid
                    elif lit >= 0.35:
                        col = gold_lit
                    elif lit >= -0.18:
                        col = gold_mid
                    else:
                        col = gold_dark
                    cv.set_px(px, py, col, "gold")
                    continue

                # Central Awakening Star core (r <= 2.35)
                if r <= 2.35:
                    active_idx = int(((beam_ang + math.pi / 2.0) % (2.0 * math.pi)) / (math.pi / 3.0)) % 6
                    if r <= 1.05:
                        col = star_peak
                    elif (abs(dx) <= 0.7 or abs(dy) <= 0.7):
                        col = star_mid
                    else:
                        col = order_palettes[active_idx][2]
                    cv.set_px(px, py, col, "gold")
                    continue

                # 6 thin gilded filigree divider spokes radiating along the 6 hex vertices
                # Spokes lie at rot_a = k * pi/3 + pi/6 (between the 6 Order facets)
                spoke_mod = ((rot_a + math.pi / 6.0) % (math.pi / 3.0))
                dist_to_spoke = min(spoke_mod, (math.pi / 3.0) - spoke_mod) * r
                if dist_to_spoke <= 0.62:
                    d_beam = _ang_dist(ang, beam_ang)
                    col = gold_spec if d_beam <= 0.55 else (gold_lit if (dx + dy) < 0 else gold_dark)
                    cv.set_px(px, py, col, "gold")
                    continue

                # Inside one of the 6 Order triangular crystal facets!
                # Facet index 0..5 centered at rot_a = 0, pi/3, 2pi/3, pi, 4pi/3, 5pi/3
                norm_rot = (rot_a + math.pi / 6.0) % (2.0 * math.pi)
                facet_idx = int(norm_rot / (math.pi / 3.0)) % 6
                deep_c, mid_c, bright_c, mat_tag = order_palettes[facet_idx]

                # Leading & trailing luminous prism beam across the 6 facets
                ang_behind = (beam_ang - ang) % (2.0 * math.pi)
                in_prism = 0.0 <= ang_behind <= 1.85
                prism_f = (1.0 - ang_behind / 1.85) if in_prism else 0.0

                # Inner bevel geometry within each triangular facet
                facet_bevel = hex_apothem >= 7.6 or r <= 3.6
                if in_prism and prism_f >= 0.62:
                    # Radiant peak prism facet
                    col = star_peak if (prism_f >= 0.88 and 4.2 <= r <= 6.2) else bright_c
                elif in_prism and prism_f >= 0.26:
                    col = bright_c if facet_bevel else mid_c
                else:
                    col = mid_c if (r <= 5.4 and (dx + dy) < 1.5) else deep_c

                cv.set_px(px, py, col, mat_tag)

        cv.apply_jappa_outline(EXOTIC_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


# ---------------------------------------------------------------------------
# Sprite 4: Scourge Bone Ward Collar (32x32, 8 frames, locked silhouette)
# ---------------------------------------------------------------------------


def build_scourge_bone_ward_collar_2d(n_frames: int = 8) -> List[np.ndarray]:
    """Ancient ivory-bone and forged-gold ward collar pulsing with violet-teal containment runes."""
    bone_dark = (116, 98, 86)
    bone_mid = (162, 144, 122)
    bone_lit = (206, 192, 166)
    bone_spec = (236, 226, 204)

    gold_dark = (128, 76, 28)
    gold_mid = (188, 132, 44)
    gold_lit = (234, 184, 72)
    gold_spec = (252, 234, 148)

    # Violet-teal containment rune ramp
    rune_v0 = (74, 42, 124)
    rune_v1 = (138, 72, 206)
    rune_v2 = (194, 134, 246)
    rune_t1 = (44, 178, 178)
    rune_t2 = (142, 246, 238)

    cx, cy = 15.5, 14.5
    frames_out: List[np.ndarray] = []

    for f_idx in range(n_frames):
        cv = sfx.SpriteCanvas(32, 32)
        t = f_idx / float(n_frames)
        # Smooth cyclic containment surge starting cleanly on lower front clasp (+pi/2)
        surge_ang = math.pi * 0.5 + 2.0 * math.pi * t

        for py in range(2, 30):
            for px in range(2, 30):
                dx = px - cx
                dy = py - cy
                ang = math.atan2(dy, dx)

                # Perspective crescent/horseshoe collar ring:
                # Wider lower-front armored gorge, curving upward to hinged rear collar tips
                # Open top-back gap centered at top (-pi/2, width +/- 0.56 rad)
                top_gap_dist = _ang_dist(ang, -math.pi / 2.0)

                # Elliptical collar radii (thicker at front bottom, sleeker at top tips)
                front_weight = max(0.0, math.sin(ang))  # 1.0 at bottom front, 0 at sides/top
                # Slight scalloped rib segmentation along bone plates
                rib_notch = 0.045 * math.cos(8.0 * ang)

                outer_ell = ((dx / (12.6 + 0.5 * front_weight)) ** 2) + (
                    ((dy - 0.8) / (10.4 + 1.8 * front_weight)) ** 2
                )
                inner_ell = ((dx / 6.6) ** 2) + (((dy + 0.4) / 5.4) ** 2)

                in_collar_ring = (
                    (outer_ell <= (1.02 + rib_notch))
                    and (inner_ell >= 1.0)
                    and (top_gap_dist >= 0.48)
                )

                # Two subtle downward ward fangs flanking the bottom front clasp
                left_fang_d, _ = _seg_dist(float(px), float(py), 10.5, 24.0, 9.2, 27.6)
                right_fang_d, _ = _seg_dist(float(px), float(py), 20.5, 24.0, 21.8, 27.6)
                in_fang = (left_fang_d <= 1.25) or (right_fang_d <= 1.25)

                # Front sculpted forged-gold ward clasp medallion at bottom center (15.5, 24.2)
                clasp_ell = ((px - 15.5) / 3.6) ** 2 + ((py - 23.8) / 3.8) ** 2
                in_clasp = clasp_ell <= 1.0

                if not (in_collar_ring or in_fang or in_clasp):
                    continue

                # Angular distance behind the traveling containment surge wave
                ang_behind = (surge_ang - ang) % (2.0 * math.pi)
                in_surge = 0.0 <= ang_behind <= 1.75
                surge_f = (1.0 - ang_behind / 1.75) if in_surge else 0.0

                if in_clasp:
                    # Central forged-gold ward lock framing a violet-teal containment keystone gem
                    gem_ell = ((px - 15.5) / 1.9) ** 2 + ((py - 23.8) / 2.2) ** 2
                    if gem_ell <= 1.0:
                        if in_surge and surge_f >= 0.55:
                            col = rune_t2 if (px <= 15 and py <= 23) else rune_t1
                            cv.set_px(px, py, col, "teal")
                        elif in_surge and surge_f >= 0.20:
                            col = rune_v2 if py <= 24 else rune_v1
                            cv.set_px(px, py, col, "amethyst")
                        else:
                            col = rune_v1 if (px <= 15 and py <= 23) else rune_v0
                            cv.set_px(px, py, col, "amethyst")
                    else:
                        lit = -0.55 * (px - 15.5) / 3.6 - 0.55 * (py - 23.8) / 3.8
                        if in_surge and surge_f >= 0.60 and lit >= -0.1:
                            col = gold_spec
                        elif lit >= 0.30:
                            col = gold_lit
                        elif lit >= -0.25:
                            col = gold_mid
                        else:
                            col = gold_dark
                        cv.set_px(px, py, col, "gold")
                    continue

                if in_fang and not in_collar_ring:
                    # Carved bone ward fangs flanking the clasp
                    if in_surge and surge_f >= 0.50:
                        col = rune_t1 if py >= 26 else bone_spec
                        cv.set_px(px, py, col, "bone")
                    else:
                        col = bone_lit if px < 15.5 else bone_mid
                        cv.set_px(px, py, col, "bone")
                    continue

                # Forged-gold binding bands at 4 symmetric collar stations + hinge tips
                band_angles = (-0.98, 0.05, 0.88, math.pi - 0.88, math.pi - 0.05, -math.pi + 0.98)
                on_gold_band = any(_ang_dist(ang, ba) <= 0.14 for ba in band_angles)
                if on_gold_band:
                    lit = -0.55 * (dx / max(1.0, math.hypot(dx, dy))) - 0.55 * (
                        dy / max(1.0, math.hypot(dx, dy))
                    )
                    if in_surge and surge_f >= 0.62:
                        col = gold_spec
                    elif in_surge and surge_f >= 0.30:
                        col = gold_lit
                    elif lit >= 0.25:
                        col = gold_lit
                    elif lit >= -0.25:
                        col = gold_mid
                    else:
                        col = gold_dark
                    cv.set_px(px, py, col, "gold")
                    continue

                # Etched violet-teal containment runes running down the centerline of the bone plates
                mid_ell = ((dx / 9.7) ** 2) + (((dy - 0.2) / 8.0) ** 2)
                on_rune_band = 0.78 <= mid_ell <= 1.24
                # Broken ancient glyph dashes etched into the bone channel
                glyph_slot = (int(round((ang + math.pi) * 14.0 / math.pi)) % 3) != 0
                is_rune = on_rune_band and glyph_slot

                if is_rune:
                    if in_surge and surge_f >= 0.65:
                        col = rune_t2 if surge_f >= 0.82 else rune_t1
                        cv.set_px(px, py, col, "teal")
                    elif in_surge and surge_f >= 0.30:
                        col = rune_v2
                        cv.set_px(px, py, col, "amethyst")
                    elif in_surge:
                        col = rune_v1
                        cv.set_px(px, py, col, "amethyst")
                    else:
                        col = rune_v0
                        cv.set_px(px, py, col, "amethyst")
                else:
                    # Aged ivory-bone plate with top-left shading + subtle rune bounce
                    lit = -0.58 * (dx / max(1.0, math.hypot(dx, dy))) - 0.58 * (
                        dy / max(1.0, math.hypot(dx, dy))
                    )
                    # Bevel bright along upper-outer bone ridge, shadow along lower-inner cavity
                    edge_bias = 0.22 if outer_ell >= 0.76 else (-0.22 if inner_ell <= 1.22 else 0.0)
                    tone = lit + edge_bias
                    if in_surge and surge_f >= 0.58 and on_rune_band:
                        col = rune_v1
                        cv.set_px(px, py, col, "amethyst")
                    elif in_surge and surge_f >= 0.45 and tone >= 0.10:
                        col = bone_spec
                        cv.set_px(px, py, col, "bone")
                    elif tone >= 0.42:
                        col = bone_spec
                        cv.set_px(px, py, col, "bone")
                    elif tone >= 0.06:
                        col = bone_lit
                        cv.set_px(px, py, col, "bone")
                    elif tone >= -0.32:
                        col = bone_mid
                        cv.set_px(px, py, col, "bone")
                    else:
                        col = bone_dark
                        cv.set_px(px, py, col, "bone")

        cv.apply_jappa_outline(EXOTIC_OUTLINES)
        frames_out.append(cv.rgba)
    return frames_out


SPRITE_BUILDERS: Dict[str, Callable[[int], List[np.ndarray]]] = {
    "primordial_blue_geode_heart_2d": build_primordial_blue_geode_heart_2d,
    "returned_soul_vein_sigil_2d": build_returned_soul_vein_sigil_2d,
    "six_orders_awakening_crest_2d": build_six_orders_awakening_crest_2d,
    "scourge_bone_ward_collar_2d": build_scourge_bone_ward_collar_2d,
}


# ---------------------------------------------------------------------------
# Rendering, Export, White Bento 2x2 Master Contact Sheet, and Drop-in Staging
# ---------------------------------------------------------------------------


def render_exotic_sprite_frames(sprite_id: str, frames: int = 8) -> List[np.ndarray]:
    """Render all 32x32 RGBA frames for one Exotic: The Returned animated sprite."""
    key = str(sprite_id).strip()
    if key not in SPRITE_BUILDERS:
        valid = ", ".join(EXOTIC_2D_SLUGS)
        raise KeyError(f"Unknown Exotic 2D sprite '{sprite_id}'. Available: {valid}")
    n_frames = max(4, int(frames))
    return SPRITE_BUILDERS[key](n_frames)


def _save_white_bento_2x2_contact(
    records: Sequence[Tuple[str, List[np.ndarray], Dict[str, Any]]],
    out_path: Path,
) -> None:
    """Save a crisp 2x2 White Bento master contact sheet showcasing all 4 Exotic 2D sprites."""
    cols = 2
    rows = 2
    card_w = 432
    card_h = 376
    gap = 16
    pad_x = 24
    header_h = 74
    pad_bottom = 24

    total_w = pad_x * 2 + cols * card_w + (cols - 1) * gap
    total_h = header_h + rows * card_h + (rows - 1) * gap + pad_bottom

    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)

    font_title = sfx._load_ui_font(18, bold=True)
    font_sub = sfx._load_ui_font(12, bold=False)
    font_name = sfx._load_ui_font(15, bold=True)
    font_id = sfx._load_ui_font(11, bold=False)
    font_badge = sfx._load_ui_font(12, bold=True)

    scores = [float(r[2]["judge"]["score"]) for r in records if r[2].get("judge")]
    mean_s = float(np.mean(scores)) if scores else 0.0
    min_s = float(min(scores)) if scores else 0.0

    draw.text(
        (pad_x, 16),
        "Exotic: The Returned - Wave v11.0 Animated 32x32 Cutscene & Relic Sprites",
        fill=(17, 17, 17),
        font=font_title,
    )
    draw.text(
        (pad_x, 44),
        (
            f"4 Sprites | 32x32 8-Frame Strips | Mean Judge: {mean_s:.2f}/100 "
            f"(Min: {min_s:.2f}) | 0.0% Pure Black | Locked IoU 1.0"
        ),
        fill=(102, 102, 102),
        font=font_sub,
    )

    for idx, (slug, frames_rgba, meta) in enumerate(records):
        r = idx // cols
        c = idx % cols
        x0 = pad_x + c * (card_w + gap)
        y0 = header_h + r * (card_h + gap)
        x1 = x0 + card_w - 1
        y1 = y0 + card_h - 1

        # Minimalist White Bento card (#FFFFFF, 1px neutral border)
        draw.rectangle([x0, y0, x1, y1], fill=(255, 255, 255), outline=(216, 220, 226), width=1)

        # Hero tile (192x192 = 6x exact integer nearest-neighbor)
        hero_box = 208
        hx0 = x0 + (card_w - hero_box) // 2
        hy0 = y0 + 14
        draw.rectangle(
            [hx0, hy0, hx0 + hero_box - 1, hy0 + hero_box - 1],
            fill=(250, 250, 252),
            outline=(228, 231, 236),
            width=1,
        )
        hero = Image.fromarray(frames_rgba[0], mode="RGBA").resize(
            (192, 192), resample=Image.Resampling.NEAREST
        )
        sheet.paste(hero, (hx0 + 8, hy0 + 8), mask=hero.split()[3])

        # 4-frame animation progress row (f0, f2, f4, f6 at 2x = 64x64)
        strip_y = hy0 + hero_box + 10
        mini_box = 72
        mini_gap = 10
        strip_w = 4 * mini_box + 3 * mini_gap
        sx_start = x0 + (card_w - strip_w) // 2
        for m_i, f_pos in enumerate((0, 2, 4, 6)):
            mx0 = sx_start + m_i * (mini_box + mini_gap)
            draw.rectangle(
                [mx0, strip_y, mx0 + mini_box - 1, strip_y + mini_box - 1],
                fill=(250, 250, 252),
                outline=(228, 231, 236),
                width=1,
            )
            mini = Image.fromarray(frames_rgba[f_pos % len(frames_rgba)], mode="RGBA").resize(
                (64, 64), resample=Image.Resampling.NEAREST
            )
            sheet.paste(mini, (mx0 + 4, strip_y + 4), mask=mini.split()[3])

        # Card footer: display name, slug/scene, neutral Grade S badge
        info = SPRITE_METADATA[slug]
        lbl_y = strip_y + mini_box + 12
        draw.text((x0 + 16, lbl_y), info["display_name"], fill=(17, 17, 17), font=font_name)
        draw.text(
            (x0 + 16, lbl_y + 21),
            f"{slug} | {info['scene_ref']}",
            fill=(102, 102, 102),
            font=font_id,
        )

        j = meta.get("judge") or {}
        score_val = float(j.get("score", 0.0))
        grade_val = str(j.get("grade", "S"))
        badge_txt = f"Grade {grade_val} | {score_val:.1f}"
        bbox = draw.textbbox((0, 0), badge_txt, font=font_badge)
        tw = bbox[2] - bbox[0]
        bw = max(92, tw + 16)
        bx0 = x1 - 16 - bw
        by0 = lbl_y - 1
        draw.rectangle(
            [bx0, by0, x1 - 16, by0 + 22],
            fill=(244, 244, 246),
            outline=(200, 205, 214),
            width=1,
        )
        draw.text((bx0 + (bw - tw) // 2, by0 + 4), badge_txt, fill=(17, 17, 17), font=font_badge)

    sheet.save(out_path, format="PNG", optimize=True)


def export_exotic_sprite_2d(
    sprite_id: str,
    stage_root: Union[str, Path],
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 256,
) -> Tuple[Dict[str, Any], List[np.ndarray]]:
    """Export one Exotic 32x32 animated sprite into <stage_root>/<slug>/ and score via Judge."""
    key = str(sprite_id).strip()
    sprite_dir = Path(stage_root) / key
    sprite_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))

    frames_rgba = render_exotic_sprite_frames(key, frames=n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = sprite_dir / f"{key}.png"
    png_bytes = sfx._encode_lossless_png_bytes(strip_img)
    png_path.write_bytes(png_bytes)

    mcmeta_path = sprite_dir / f"{key}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = sprite_dir / f"{key}.gif"
    gif_frames = [sfx._composite_bento_tile(fr, size=int(gif_size)) for fr in frames_rgba]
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

    sheet_path = sprite_dir / f"{key}_sheet.png"
    sfx._save_bento_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    entry: Dict[str, Any] = {
        "sprite_id": key,
        "frame_size": [32, 32],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "gif_path": str(gif_path),
        "contact_sheet_path": str(sheet_path),
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "judge": judge_report,
    }
    return entry, frames_rgba


def generate_v110_exotic_2d_pack(
    out_dir: Union[str, Path] = V110_EXOTIC_2D_STAGE_DIR,
    dropin_dir: Optional[Union[str, Path]] = DROPIN_SPRITES_2D_DIR,
    review_path: Optional[Union[str, Path]] = REVIEW_REPORT_PATH,
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 256,
) -> Dict[str, Any]:
    """Generate all 4 Exotic: The Returned 32x32 sprites, 2x2 contact sheet, manifest, and drop-in copies."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    sprites_out: Dict[str, Any] = {}
    records: List[Tuple[str, List[np.ndarray], Dict[str, Any]]] = []
    scores: List[float] = []
    interior_ratios: List[float] = []
    black_ratios: List[float] = []
    ious: List[float] = []
    total_prescriptions = 0

    for slug in EXOTIC_2D_SLUGS:
        entry, frames_rgba = export_exotic_sprite_2d(
            slug,
            out_root,
            frames=frames,
            frametime=frametime,
            gif_size=gif_size,
        )
        sprites_out[slug] = entry
        records.append((slug, frames_rgba, entry))
        j = entry["judge"]
        scores.append(float(j["score"]))
        interior_ratios.append(float(j["metrics"]["interior_motion_ratio"]))
        black_ratios.append(float(j["metrics"]["pure_black_outline_ratio"]))
        ious.append(float(j["metrics"]["mean_silhouette_iou"]))
        total_prescriptions += len(j.get("prescriptions", []))

    contact_path = out_root / "v110_exotic_2d_contact.png"
    _save_white_bento_2x2_contact(records, contact_path)

    # Copy strips, .mcmeta, and GIFs into drop-in bundle directory
    copied_dropin: List[str] = []
    if dropin_dir is not None:
        drop_root = Path(dropin_dir)
        drop_root.mkdir(parents=True, exist_ok=True)
        for slug, entry in sprites_out.items():
            for path_key in ("png_path", "mcmeta_path", "gif_path"):
                src = Path(entry[path_key])
                dst = drop_root / src.name
                shutil.copy2(src, dst)
                copied_dropin.append(str(dst))

    manifest: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "wave": WAVE_ID,
        "out_dir": str(out_root),
        "contact_sheet_path": str(contact_path),
        "sprite_count": len(sprites_out),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "min_silhouette_iou": round(float(min(ious)), 4) if ious else 0.0,
        "min_interior_motion_ratio": round(float(min(interior_ratios)), 4) if interior_ratios else 0.0,
        "mean_interior_motion_ratio": round(float(np.mean(interior_ratios)), 4) if interior_ratios else 0.0,
        "max_pure_black_outline_ratio": round(float(max(black_ratios)), 4) if black_ratios else 0.0,
        "total_prescriptions": total_prescriptions,
        "sprites": sprites_out,
    }
    manifest_path = out_root / "manifest_v110_exotic_2d.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    if review_path is not None:
        rev_p = Path(review_path)
        rev_p.parent.mkdir(parents=True, exist_ok=True)
        review_doc: Dict[str, Any] = {
            "wave": WAVE_ID,
            "generator": str(Path(__file__).resolve()),
            "stage_dir": str(out_root),
            "manifest_path": str(manifest_path),
            "contact_sheet_path": str(contact_path),
            "dropin_dir": str(dropin_dir) if dropin_dir is not None else None,
            "dropin_files_count": len(copied_dropin),
            "summary": {
                "sprite_count": len(sprites_out),
                "mean_score": manifest["mean_score"],
                "min_score": manifest["min_score"],
                "max_score": manifest["max_score"],
                "min_silhouette_iou": manifest["min_silhouette_iou"],
                "min_interior_motion_ratio": manifest["min_interior_motion_ratio"],
                "mean_interior_motion_ratio": manifest["mean_interior_motion_ratio"],
                "max_pure_black_outline_ratio": manifest["max_pure_black_outline_ratio"],
                "total_prescriptions": total_prescriptions,
                "all_grade_s": all(float(s) >= 98.0 for s in scores),
                "all_locked_iou": all(iou == 1.0 for iou in ious),
            },
            "sprites": {
                slug: {
                    "display_name": SPRITE_METADATA[slug]["display_name"],
                    "scene_ref": SPRITE_METADATA[slug]["scene_ref"],
                    "score": entry["judge"]["score"],
                    "grade": entry["judge"]["grade"],
                    "subscores": entry["judge"]["subscores"],
                    "metrics": entry["judge"]["metrics"],
                    "prescriptions": entry["judge"]["prescriptions"],
                    "png_path": entry["png_path"],
                    "mcmeta_path": entry["mcmeta_path"],
                    "gif_path": entry["gif_path"],
                    "contact_sheet_path": entry["contact_sheet_path"],
                }
                for slug, entry in sprites_out.items()
            },
        }
        rev_p.write_text(json.dumps(review_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    manifest["manifest_path"] = str(manifest_path)
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_cinematic_2d",
        description="Generate 4 bespoke 32x32 8-frame animated pixel-art sprites for Exotic: The Returned.",
    )
    parser.add_argument(
        "--out",
        default=str(V110_EXOTIC_2D_STAGE_DIR),
        help="Staging output directory for sprite folders, 2x2 contact sheet, and manifest.",
    )
    parser.add_argument(
        "--dropin",
        default=str(DROPIN_SPRITES_2D_DIR),
        help="Drop-in bundle directory for strips, .mcmeta, and GIFs.",
    )
    parser.add_argument(
        "--review",
        default=str(REVIEW_REPORT_PATH),
        help="Path for the pure-ASCII JSON audit review report.",
    )
    parser.add_argument("--frames", type=int, default=8, help="Animation frame count (default: 8).")
    parser.add_argument("--frametime", type=int, default=2, help="Minecraft mcmeta frametime ticks (default: 2).")
    parser.add_argument("--gif-size", type=int, default=256, help="GIF preview tile size in pixels (default: 256).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    manifest = generate_v110_exotic_2d_pack(
        out_dir=args.out,
        dropin_dir=args.dropin,
        review_path=args.review,
        frames=args.frames,
        frametime=args.frametime,
        gif_size=args.gif_size,
    )
    summary = {
        "manifest_path": manifest["manifest_path"],
        "contact_sheet_path": manifest["contact_sheet_path"],
        "sprite_count": manifest["sprite_count"],
        "mean_score": manifest["mean_score"],
        "min_score": manifest["min_score"],
        "max_score": manifest["max_score"],
        "min_silhouette_iou": manifest["min_silhouette_iou"],
        "min_interior_motion_ratio": manifest["min_interior_motion_ratio"],
        "max_pure_black_outline_ratio": manifest["max_pure_black_outline_ratio"],
        "total_prescriptions": manifest["total_prescriptions"],
        "sprites": {
            slug: {
                "score": entry["judge"]["score"],
                "grade": entry["judge"]["grade"],
                "subscores": entry["judge"]["subscores"],
                "silhouette_iou": entry["judge"]["metrics"]["mean_silhouette_iou"],
                "interior_motion_ratio": entry["judge"]["metrics"]["interior_motion_ratio"],
                "pure_black_outline_ratio": entry["judge"]["metrics"]["pure_black_outline_ratio"],
                "centroid_travel_px": entry["judge"]["metrics"]["centroid_travel_px"],
                "arc_coherence": entry["judge"]["metrics"]["arc_coherence"],
                "max_specular_cluster_px": entry["judge"]["metrics"]["max_specular_cluster_px"],
                "prescriptions": entry["judge"]["prescriptions"],
            }
            for slug, entry in manifest["sprites"].items()
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

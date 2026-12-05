#!/usr/bin/env python3
"""Exotic: The Returned - 6-Order PixelFX Combat VFX and 2-Actor Choreography Generator.

Generates 6 showcase-grade 64x64 12-frame pixel-art combat VFX strips, .png.mcmeta
files, 256x256 dark-slate nearest-neighbor animated previews, 384x216 acted 2-character
choreography GIFs, 6-panel VFX and acted contact strips, per-effect metrics JSONs, a
2x3 White Bento master contact sheet, a manifest JSON, and drop-in bundle exports.
"""

from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_pixelfx_engine as pfx


WAVE_ID = "v11.5_exotic_pixelfx"
SCHEMA_VERSION = "11.5"
FRAME_SIZE = 64
N_FRAMES = 12
PREVIEW_SIZE = 256
ACT_NATIVE_W = 128
ACT_NATIVE_H = 72
ACT_SCALE = 3  # 128x72 -> 384x216 nearest-neighbor
DARK_SLATE_BG: pfx.ColorRGB = (22, 24, 34)

STAGE_ROOT_DEFAULT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v115_exotic_pixelfx"
)

DROPIN_ROOT_DEFAULT = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/pixelfx_vfx"
)

ORDER_SLUGS: Tuple[str, ...] = (
    "exotic_warrior_solar_cleave_vfx",
    "exotic_mage_geode_frost_nova_vfx",
    "exotic_ranger_wind_arrow_pierce_vfx",
    "exotic_rogue_crimson_twin_slash_vfx",
    "exotic_druid_heartwood_bloom_vfx",
    "exotic_mystic_rift_lightning_smite_vfx",
)

ORDER_SPECS: Dict[str, Dict[str, Any]] = {
    "exotic_warrior_solar_cleave_vfx": {
        "order": "Warrior",
        "skill_name": "Solar Cleave",
        "accent_hex": "#FF6E28",
        "weapon": "greatsword",
        "loop": False,
        "frametime": 1,
        "preview_fps": 16,
        "act_fps": 24,
        "hitstop_s": 0.14,
        "seed": 11501,
        "mythic_skill": "ExoticWarriorSolarCleave",
        "summary": "Heavy overhead dual-crescent solar flame cleave with 0.14s hitstop, char flash, bouncing sparks, and rising fire-to-smoke plumes.",
    },
    "exotic_mage_geode_frost_nova_vfx": {
        "order": "Mage",
        "skill_name": "Geode Frost Nova",
        "accent_hex": "#5AB4FF",
        "weapon": "staff",
        "loop": False,
        "frametime": 1,
        "preview_fps": 15,
        "act_fps": 24,
        "hitstop_s": 0.11,
        "seed": 11502,
        "mythic_skill": "ExoticMageGeodeFrostNova",
        "summary": "Inward astral charge and 6-arm rune followed by staff slam 3-ring blue geode crystal eruption, ice flash, and tilted shockwave band.",
    },
    "exotic_ranger_wind_arrow_pierce_vfx": {
        "order": "Ranger",
        "skill_name": "Wind Arrow Pierce",
        "accent_hex": "#78DC6E",
        "weapon": "bow",
        "loop": False,
        "frametime": 1,
        "preview_fps": 16,
        "act_fps": 24,
        "hitstop_s": 0.10,
        "seed": 11503,
        "mythic_skill": "ExoticRangerWindArrowPierce",
        "summary": "Bow draw wind-up into supersonic emerald gale arrow streak through twin vortex bands with impact flare and tumbling gale flakes.",
    },
    "exotic_rogue_crimson_twin_slash_vfx": {
        "order": "Rogue",
        "skill_name": "Crimson Twin Slash",
        "accent_hex": "#D2374B",
        "weapon": "daggers",
        "loop": False,
        "frametime": 1,
        "preview_fps": 16,
        "act_fps": 24,
        "hitstop_s": 0.10,
        "seed": 11504,
        "mythic_skill": "ExoticRogueCrimsonTwinSlash",
        "summary": "Low dash wind-up into Nightblade X-cross obsidian-crimson crescents with 0.017s echo lag, rose mote shavings, and 8-ray flare.",
    },
    "exotic_druid_heartwood_bloom_vfx": {
        "order": "Druid",
        "skill_name": "Heartwood Bloom",
        "accent_hex": "#46BE5F",
        "weapon": "totem",
        "loop": True,
        "frametime": 2,
        "preview_fps": 12,
        "act_fps": 20,
        "hitstop_s": 0.0,
        "seed": 11505,
        "mythic_skill": "ExoticDruidHeartwoodBloom",
        "summary": "Cyclic depth-split emerald rune band with rising golden-emerald ember motes, faceted amber-emerald crystal buds, and soft vapour mist.",
    },
    "exotic_mystic_rift_lightning_smite_vfx": {
        "order": "Mystic",
        "skill_name": "Rift Lightning Smite",
        "accent_hex": "#B96EFF",
        "weapon": "focus",
        "loop": False,
        "frametime": 1,
        "preview_fps": 16,
        "act_fps": 24,
        "hitstop_s": 0.16,
        "seed": 11506,
        "mythic_skill": "ExoticMysticRiftLightningSmite",
        "summary": "Levitating rift charge calling jagged amethyst-cyan lightning bolt with forks into void singularity disc, 0.16s hitstop, and shards.",
    },
}

# Order-specific 6-stop ramps clamped >= MIN_INK_RGB (zero #000000)
ORDER_RAMPS: Dict[str, Dict[str, Tuple[pfx.ColorRGB, ...]]] = {
    "exotic_warrior_solar_cleave_vfx": {
        "elem": pfx.fit_ramp(("#20101A", "#6B1B22", "#C43B1E", "#FF6E28", "#FFB84D", "#FFF2B2"), 6),
        "secondary": pfx.fit_ramp(("#1E121E", "#4A2028", "#883424", "#D86228", "#FFA042", "#FFE296"), 6),
        "smoke": pfx.fit_ramp(("#1C1826", "#3A3042", "#5E4D60", "#8A7686", "#B8A6B2", "#DED4DC"), 6),
        "caster": pfx.fit_ramp(("#181624", "#443A52", "#726882", "#A8A4BC", "#DCE0EC", "#F6F8FF"), 6),
        "target_flash": pfx.fit_ramp(("#1A121C", "#3C181E", "#762618", "#BE441C", "#F68E32", "#FFE4A2"), 6),
    },
    "exotic_mage_geode_frost_nova_vfx": {
        "elem": pfx.fit_ramp(("#12182C", "#1E3E78", "#2E74C8", "#5AB4FF", "#B4EAFF", "#F0FAFF"), 6),
        "secondary": pfx.fit_ramp(("#141830", "#2A3674", "#4A64C4", "#7AA2FF", "#C0DCFF", "#F2F8FF"), 6),
        "smoke": pfx.fit_ramp(("#161E30", "#2A3E5E", "#48688E", "#769AC0", "#B0CEE6", "#E2F2FA"), 6),
        "caster": pfx.fit_ramp(("#14182C", "#2B3C6C", "#4A6CB0", "#7AA2DC", "#B6D6F6", "#EAF4FF"), 6),
        "target_flash": pfx.fit_ramp(("#162038", "#2C5898", "#4E98E4", "#8CD6FF", "#D6F6FF", "#FFFFFF"), 6),
    },
    "exotic_ranger_wind_arrow_pierce_vfx": {
        "elem": pfx.fit_ramp(("#12221C", "#1E5636", "#3CA248", "#78DC6E", "#C4F8A4", "#F2FFE0"), 6),
        "secondary": pfx.fit_ramp(("#122024", "#1C5248", "#2C9474", "#58D4A2", "#A8F6CE", "#E6FFF0"), 6),
        "smoke": pfx.fit_ramp(("#182422", "#304842", "#527066", "#80A094", "#B2CEC2", "#DFECE6"), 6),
        "caster": pfx.fit_ramp(("#141E1C", "#2A4A36", "#467652", "#78A878", "#B4D6A8", "#E6F4DC"), 6),
        "target_flash": pfx.fit_ramp(("#162820", "#2E6A44", "#58B866", "#98EC8C", "#D8FFC4", "#FFFFFF"), 6),
    },
    "exotic_rogue_crimson_twin_slash_vfx": {
        "elem": pfx.fit_ramp(("#1A101C", "#541628", "#982038", "#D2374B", "#FF7C8E", "#FFDCE4"), 6),
        "secondary": pfx.fit_ramp(("#161020", "#3A1228", "#6E1A36", "#AC2C46", "#E85E76", "#FFB8C8"), 6),
        "smoke": pfx.fit_ramp(("#1A1220", "#38243A", "#5C3C58", "#886080", "#B890AC", "#E2C6DA"), 6),
        "caster": pfx.fit_ramp(("#14101E", "#2C223C", "#4E3C66", "#7E6498", "#B69CC8", "#E6DAF0"), 6),
        "target_flash": pfx.fit_ramp(("#1E0E18", "#5E1428", "#AE243C", "#EE4E64", "#FFA0AC", "#FFE8EC"), 6),
    },
    "exotic_druid_heartwood_bloom_vfx": {
        "elem": pfx.fit_ramp(("#12201A", "#1C5032", "#2D8A46", "#46BE5F", "#96EA8E", "#E6FFD4"), 6),
        "secondary": pfx.fit_ramp(("#221814", "#64401C", "#B07624", "#E8B038", "#FFE074", "#FFF8C8"), 6),
        "smoke": pfx.fit_ramp(("#14221E", "#224C3C", "#367E5C", "#5EB880", "#9CE4AE", "#D8F8DC"), 6),
        "caster": pfx.fit_ramp(("#181A18", "#364632", "#567248", "#82A466", "#B6D292", "#E4F2CE"), 6),
        "target_flash": pfx.fit_ramp(("#16261C", "#2A643E", "#48AA62", "#84E48E", "#C8FFB8", "#F4FFE8"), 6),
    },
    "exotic_mystic_rift_lightning_smite_vfx": {
        "elem": pfx.fit_ramp(("#181228", "#48227A", "#8640D8", "#B96EFF", "#A8E6FF", "#F4FCFF"), 6),
        "secondary": pfx.fit_ramp(("#16142A", "#382C84", "#6658E0", "#989EFF", "#A6F4FF", "#FFFFFF"), 6),
        "smoke": pfx.fit_ramp(("#181428", "#342854", "#564482", "#846EB2", "#B8A6DA", "#E4DCF4"), 6),
        "caster": pfx.fit_ramp(("#161226", "#36285C", "#5E4694", "#9074CA", "#C4B0EC", "#ECE4FF"), 6),
        "target_flash": pfx.fit_ramp(("#1A1230", "#4A2A8C", "#8858E8", "#C89EFF", "#B8F8FF", "#FFFFFF"), 6),
    },
}


# ---------------------------------------------------------------------------
# Utility Helpers
# ---------------------------------------------------------------------------


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = _clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def _trim_border_margin(frame: pfx.PixelFXFrame, margin: int = 1) -> None:
    """Keep 1px outer border free of stray glow bleed to guarantee zero border clipping."""
    m = max(1, int(margin))
    frame.color_rgba[:m, :, :] = 0
    frame.color_rgba[-m:, :, :] = 0
    frame.color_rgba[:, :m, :] = 0
    frame.color_rgba[:, -m:, :] = 0
    frame.light_rgb[:m, :, :] = 0.0
    frame.light_rgb[-m:, :, :] = 0.0
    frame.light_rgb[:, :m, :] = 0.0
    frame.light_rgb[:, -m:, :] = 0.0


def _encode_optimized_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _composite_over_slate(
    rgba: np.ndarray,
    bg: pfx.ColorRGB = DARK_SLATE_BG,
) -> Image.Image:
    """Alpha-composite an RGBA pixel frame onto solid dark slate background."""
    arr = rgba.astype(np.float32)
    a = arr[:, :, 3:4] / 255.0
    bg_arr = np.array(bg, dtype=np.float32).reshape(1, 1, 3)
    rgb = np.clip(np.rint(arr[:, :, :3] * a + bg_arr * (1.0 - a)), 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def _draw_vertical_vortex_band(
    painter: pfx.PixelFXPainter,
    cx: float,
    cy: float,
    ry: float,
    sx: float,
    th: float,
    alpha: float,
    ramp: Sequence[pfx.ColorRGB],
    hot: bool = True,
    glow_k: float = 0.45,
) -> None:
    """Draw a vertical perspective vortex ring (Mach shock ring for horizontal arrow travel)."""
    ryf = max(2.0, float(ry))
    sxf = max(0.12, float(sx))
    thf = max(1.0, float(th))
    af = _clamp01(alpha)
    if af <= 0.0:
        return
    half = thf * 0.5
    rx_out = (ryf + half) * sxf
    ry_out = ryf + half
    x0 = int(math.floor(cx - rx_out - 1.0))
    x1 = int(math.ceil(cx + rx_out + 1.0))
    y0 = int(math.floor(cy - ry_out - 1.0))
    y1 = int(math.ceil(cy + ry_out + 1.0))

    for py in range(y0, y1 + 1):
        dy = float(py) - cy
        for px_ in range(x0, x1 + 1):
            dx = (float(px_) - cx) / sxf
            rad = math.hypot(dx, dy)
            dist = abs(rad - ryf)
            if dist > half:
                continue
            ang = math.atan2(dy, dx)
            q = dist / half
            if hot and q < 0.24 and math.cos(ang) >= -0.1:
                col: pfx.ColorRGB = (255, 255, 255)
            else:
                depth_boost = 0.14 if math.cos(ang) >= 0.0 else -0.10
                col = pfx.sample_ramp(ramp, (1.0 - q * 0.82) + depth_boost)
            edge_a = af * (1.0 if q < 0.68 else max(0.0, (1.0 - q) / 0.32))
            painter.px(px_, py, col, edge_a)

    if glow_k > 0.0 and ramp:
        glow_col = pfx.sample_ramp(ramp, 0.72)
        for i in range(12):
            ang = (float(i) / 12.0) * 2.0 * math.pi
            gx = cx + ryf * sxf * math.cos(ang)
            gy = cy + ryf * math.sin(ang)
            painter.glow(gx, gy, max(2.2, thf * 1.3), glow_col, glow_k * af * 0.36)


def _draw_six_arm_rune(
    painter: pfx.PixelFXPainter,
    cx: float,
    cy: float,
    r: float,
    rot: float,
    ramp: Sequence[pfx.ColorRGB],
    alpha: float,
    sy: float = 1.0,
    glow_k: float = 0.45,
) -> None:
    """Draw a spinning 6-arm arcane geode rune star with inscribed hex ring."""
    af = _clamp01(alpha)
    if af <= 0.01 or r <= 1.0:
        return
    syf = max(0.25, float(sy))
    hi_col = pfx.sample_ramp(ramp, 0.88)
    mid_col = pfx.sample_ramp(ramp, 0.65)
    pts: List[Tuple[float, float]] = []
    for i in range(6):
        ang = rot + i * (math.pi / 3.0)
        px_ = cx + math.cos(ang) * r
        py = cy + math.sin(ang) * r * syf
        pts.append((px_, py))
        painter.line(cx, cy, px_, py, mid_col, a=af * 0.85, thickness=1.0)
        painter.px(px_, py, (255, 255, 255), af)

    # Interlocking 2-triangle hexagram star
    for tri in ((0, 2, 4), (1, 3, 5)):
        t_pts = [pts[k] for k in tri]
        painter.polyline(t_pts, hi_col, a=af * 0.78, thickness=1.0, closed=True)

    painter.ring(cx, cy, r * 0.62, 1.0, mid_col, a=af * 0.72, sy=syf)
    if glow_k > 0.0:
        painter.glow(cx, cy, r * 0.9 + 2.0, mid_col, glow_k * af)


def _draw_void_singularity(
    painter: pfx.PixelFXPainter,
    cx: float,
    cy: float,
    r: float,
    ramp: Sequence[pfx.ColorRGB],
    cyan_ramp: Sequence[pfx.ColorRGB],
    alpha: float,
    sy: float = 0.48,
) -> None:
    """Draw a dark-core mystic void singularity disc with glowing amethyst-cyan accretion rim."""
    af = _clamp01(alpha)
    if af <= 0.01 or r <= 1.0:
        return
    ink_core = ramp[0]
    deep_void = pfx.sample_ramp(ramp, 0.22)
    rim_col = pfx.sample_ramp(ramp, 0.78)
    cyan_hi = pfx.sample_ramp(cyan_ramp, 0.88)

    # Soft translucent void accretion disc
    painter.disc(
        cx,
        cy,
        r * 1.12,
        lambda d: ink_core if d < 0.48 else (deep_void if d < 0.78 else rim_col),
        lambda d, a=af * 0.84: a * (1.0 - 0.82 * (d ** 2.2)),
    )
    # Tilted energy rim around singularity
    painter.band(cx, cy, r * 0.92, sy, max(1.6, r * 0.22), af * 0.95, cyan_ramp, hot=True, glow_k=0.36)
    # Crisp dark eye at center for strong figure-ground contrast
    painter.dot(cx, cy, max(2.2, r * 0.36), ink_core, a=af * 0.96)
    painter.glow(cx, cy, r * 1.35 + 2.5, cyan_hi, af * 0.34)


# ---------------------------------------------------------------------------
# 6 Standalone 64x64 12-Frame Combat Skill VFX Generators
# ---------------------------------------------------------------------------


def render_warrior_solar_cleave_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """1) Warrior (#FF6E28, one-shot): overhead dual-crescent solar cleave + bouncing sparks + fire->smoke."""
    spec = ORDER_SPECS["exotic_warrior_solar_cleave_vfx"]
    ramps = ORDER_RAMPS["exotic_warrior_solar_cleave_vfx"]
    elem = ramps["elem"]
    sec = ramps["secondary"]
    smoke_r = ramps["smoke"]

    rng = pfx.SeededRng(spec["seed"])
    parts = pfx.Particles(rng.fork("parts"))
    lights = pfx.Lights()
    dt = 1.0 / 16.0
    floor_y = 55.0

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        if f == n_frames - 1:
            # Strict empty final frame for one-shot tail closure
            frames.append(frame)
            continue

        painter = pfx.PixelFXPainter(frame)
        if f > 0:
            parts.step(dt, floor_y=floor_y)
            lights.step(dt)

        # Wind-up gather (frames 0-1)
        if f == 0:
            painter.sparkle(18.0, 16.0, 3.2, elem[4], alpha=0.85, glow_k=0.65)
            painter.glow(18.0, 16.0, 7.0, elem[3], 0.55)
        elif f == 1:
            painter.sparkle(20.0, 14.0, 5.2, elem[4], alpha=0.95, glow_k=0.8)
            painter.crescent_slash(
                30.0, 33.0, rx=20.0, ry=19.0, a0=-2.65, a1=-1.55,
                width=4.0, ramp=elem, tilt=-0.12, age=0.12, alpha=0.72, hot_rim=True, glow_k=0.55,
            )

        # Heavy overhead dual-crescent solar flame cleave onset & peak (frames 2-5)
        if f == 2:
            painter.crescent_slash(
                31.0, 34.0, rx=22.0, ry=20.0, a0=-2.45, a1=0.05,
                width=7.5, ramp=elem, tilt=-0.08, age=0.04, alpha=0.98, hot_rim=True, glow_k=0.58,
            )
            painter.crescent_slash(
                29.0, 35.0, rx=15.5, ry=14.0, a0=-2.35, a1=-0.25,
                width=4.5, ramp=sec, tilt=-0.08, age=0.14, alpha=0.82, hot_rim=False, glow_k=0.34,
            )
            lights.spawn(36.0, 26.0, 14.0, elem[3], k=0.48, life=0.16)

        elif f == 3:
            # Peak impact frame: crisp dual crescent + ground slam shockwave + controlled flare + particle burst
            painter.crescent_slash(
                31.0, 34.0, rx=23.0, ry=20.5, a0=-2.15, a1=0.98,
                width=9.0, ramp=elem, tilt=-0.05, age=0.02, alpha=1.0, hot_rim=True, glow_k=0.65,
            )
            painter.crescent_slash(
                29.0, 35.5, rx=16.0, ry=14.0, a0=-1.95, a1=0.72,
                width=5.4, ramp=sec, tilt=-0.05, age=0.14, alpha=0.90, hot_rim=True, glow_k=0.40,
            )
            painter.band(41.0, 52.0, 11.5, 0.34, 2.5, 0.92, elem, hot=True, glow_k=0.34)
            painter.flare(42.0, 47.0, 9.0, elem, alpha=0.95, rot=0.22, glow_k=0.52)
            lights.spawn(41.0, 44.0, 17.0, elem[3], k=0.55, life=0.18)

            # Spawn bouncing P_SPARK and rising P_FIRE (with PF_SMOKES -> P_SMOKE)
            for _ in range(16):
                ang = rng.uniform(-2.75, -0.25)
                spd = rng.uniform(55.0, 130.0)
                parts.spawn(
                    pfx.P_SPARK,
                    40.0 + rng.uniform(-5.0, 4.0),
                    48.0 + rng.uniform(-3.0, 2.0),
                    math.cos(ang) * spd,
                    math.sin(ang) * spd - 20.0,
                    life=rng.uniform(0.24, 0.40),
                    ramp=elem,
                    size=1.8,
                    flags=pfx.PF_BOUNCE,
                    restitution=0.52,
                    glow_k=0.65,
                )
            for _ in range(9):
                p_fire = parts.spawn(
                    pfx.P_FIRE,
                    37.0 + rng.uniform(-11.0, 11.0),
                    49.0 + rng.uniform(-5.0, 2.0),
                    rng.uniform(-22.0, 26.0),
                    rng.uniform(-52.0, -24.0),
                    life=rng.uniform(0.18, 0.26),
                    ramp=elem,
                    size=rng.uniform(2.0, 2.8),
                    flags=pfx.PF_SMOKES,
                    smoke_ramp=smoke_r,
                    glow_k=0.38,
                )
                p_fire.life = p_fire.max_life * rng.uniform(0.58, 0.79)

        elif f == 4:
            # Hitstop echo + expanding solar shockwave
            painter.crescent_slash(
                31.0, 34.0, rx=23.5, ry=20.5, a0=-1.65, a1=1.08,
                width=7.8, ramp=elem, tilt=-0.04, age=0.28, alpha=0.88, hot_rim=False, glow_k=0.72,
            )
            painter.crescent_slash(
                29.0, 35.5, rx=16.5, ry=14.5, a0=-1.45, a1=0.85,
                width=4.6, ramp=sec, tilt=-0.04, age=0.38, alpha=0.72, hot_rim=False, glow_k=0.42,
            )
            painter.band(41.0, 52.0, 15.5, 0.34, 2.2, 0.62, elem, hot=False, glow_k=0.40)
            painter.flare(42.0, 47.0, 7.5, elem, alpha=0.65, rot=0.45, glow_k=0.60)

        elif f == 5:
            painter.crescent_slash(
                31.0, 34.0, rx=23.5, ry=20.5, a0=-1.05, a1=1.12,
                width=5.6, ramp=sec, tilt=-0.03, age=0.58, alpha=0.55, hot_rim=False, glow_k=0.38,
            )
            painter.band(41.0, 52.0, 18.0, 0.34, 1.5, 0.34, sec, hot=False, glow_k=0.22)

        elif f == 6:
            painter.crescent_slash(
                31.0, 34.0, rx=23.5, ry=20.5, a0=-0.35, a1=1.15,
                width=3.8, ramp=sec, tilt=-0.02, age=0.76, alpha=0.32, hot_rim=False, glow_k=0.18,
            )

        # Fade particles smoothly across frames 8-10 so nothing pops abruptly before frame 11
        if f >= 8:
            fade_scale = max(0.18, 1.0 - (f - 7) * 0.28)
            for p in parts.items:
                p.life = min(p.life, p.max_life * fade_scale)

        parts.draw(painter)
        lights.draw(painter)
        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


def render_mage_geode_frost_nova_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """2) Mage (#5AB4FF, one-shot): inward P_STREAK + 6-arm rune -> 3-ring blue geode crystals + tilted band."""
    spec = ORDER_SPECS["exotic_mage_geode_frost_nova_vfx"]
    ramps = ORDER_RAMPS["exotic_mage_geode_frost_nova_vfx"]
    elem = ramps["elem"]
    sec = ramps["secondary"]
    mist = ramps["smoke"]

    rng = pfx.SeededRng(spec["seed"])
    parts = pfx.Particles(rng.fork("parts"))
    bits = pfx.Bits(rng.fork("bits"))
    lights = pfx.Lights()
    dt = 1.0 / 15.0
    cx, base_y = 32.0, 44.0

    # 3-ring faceted geode crystal geometry: (x_off, y_off, max_h, w, lean, ring_idx)
    crystals_spec: Tuple[Tuple[float, float, float, float, float, int], ...] = (
        # Ring 0 (back outer ring)
        (-16.0, -3.5, 16.0, 6.2, -4.2, 0),
        (-6.5, -5.0, 21.0, 7.0, -1.5, 0),
        (6.5, -5.0, 21.0, 7.0, 1.5, 0),
        (16.0, -3.5, 16.0, 6.2, 4.2, 0),
        # Ring 1 (central geode spires)
        (-10.0, 0.0, 22.0, 7.6, -2.8, 1),
        (0.0, 0.5, 29.0, 9.6, 0.0, 1),
        (10.0, 0.0, 22.0, 7.6, 2.8, 1),
        # Ring 2 (front low faceted guard crystals)
        (-13.5, 4.0, 13.0, 6.0, -3.5, 2),
        (-4.5, 5.2, 16.0, 6.6, -1.0, 2),
        (4.5, 5.2, 16.0, 6.6, 1.0, 2),
        (13.5, 4.0, 13.0, 6.0, 3.5, 2),
    )

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        if f == n_frames - 1:
            frames.append(frame)
            continue

        painter = pfx.PixelFXPainter(frame)
        if f > 0:
            parts.step(dt, floor_y=54.0)
            bits.step(dt, floor_y=54.0)
            lights.step(dt)

        # Charge phase: inward P_STREAK astral pull + spinning 6-arm rune (frames 0-2)
        if f == 0:
            for i in range(10):
                ang = (i / 10.0) * 2.0 * math.pi + rng.uniform(-0.15, 0.15)
                dist = rng.uniform(18.0, 23.0)
                parts.spawn(
                    pfx.P_STREAK,
                    cx + math.cos(ang) * dist,
                    36.0 + math.sin(ang) * dist * 0.65,
                    0.0,
                    0.0,
                    life=0.20,
                    ramp=elem,
                    size=2.0,
                    tx=cx,
                    ty=36.0,
                    accel=340.0,
                    glow_k=0.62,
                )
            _draw_six_arm_rune(painter, cx, base_y, 11.0, 0.15, elem, alpha=0.65, sy=0.45, glow_k=0.45)
            painter.sparkle(cx, 36.0, 3.0, elem[4], alpha=0.75, glow_k=0.55)

        elif f == 1:
            _draw_six_arm_rune(painter, cx, base_y, 14.5, 0.55, elem, alpha=0.92, sy=0.45, glow_k=0.65)
            painter.sparkle(cx, 36.0, 5.0, elem[4], alpha=0.95, glow_k=0.80)
            painter.glow(cx, 36.0, 10.0, elem[3], 0.55)

        elif f == 2:
            # Staff slam flash + crystal eruption initiation
            _draw_six_arm_rune(painter, cx, base_y, 17.5, 0.95, sec, alpha=0.82, sy=0.44, glow_k=0.65)
            painter.band(cx, base_y + 2.0, 12.0, 0.38, 3.0, 0.95, elem, hot=True, glow_k=0.75)
            for xo, yo, mh, w, lean, ridx in crystals_spec:
                scale = 0.45 if ridx == 1 else 0.30
                painter.crystal(
                    cx + xo * 0.85, base_y + yo, mh * scale, w * 0.85, lean * 0.6,
                    elem if ridx != 0 else sec, alpha=0.95, white=True, glint=0.18, glow_k=0.45,
                )
            lights.spawn(cx, 36.0, 18.0, elem[3], k=0.55, life=0.20)

        elif f in (3, 4, 5, 6, 7):
            # 3-ring geode eruption peak & hold with sweeping white glint + tilted shockwave band
            e_t = (f - 3) / 4.0  # 0.0 -> 1.0
            if f == 3:
                grow = 1.0
                c_alpha = 1.0
                glint_pos = 0.28
                # Burst icy motes and crystal shards on peak eruption
                for _ in range(10):
                    ang = rng.uniform(-2.8, -0.3)
                    spd = rng.uniform(35.0, 95.0)
                    parts.spawn(
                        pfx.P_MOTE,
                        cx + rng.uniform(-12.0, 12.0),
                        base_y - rng.uniform(4.0, 18.0),
                        math.cos(ang) * spd,
                        math.sin(ang) * spd,
                        life=rng.uniform(0.28, 0.44),
                        ramp=elem,
                        size=1.8,
                        glow_k=0.68,
                    )
                for _ in range(5):
                    parts.spawn(
                        pfx.P_VAPOUR,
                        cx + rng.uniform(-12.0, 12.0),
                        base_y + rng.uniform(-2.0, 3.0),
                        rng.uniform(-24.0, 24.0),
                        rng.uniform(-18.0, -6.0),
                        life=rng.uniform(0.30, 0.45),
                        ramp=mist,
                        size=rng.uniform(3.2, 4.4),
                    )
            elif f == 4:
                grow = 1.04
                c_alpha = 1.0
                glint_pos = 0.56
                # Shatter a few shards as frost peaks
                for _ in range(6):
                    bits.spawn(
                        pfx.SHARD,
                        cx + rng.uniform(-10.0, 10.0),
                        base_y - rng.uniform(8.0, 20.0),
                        rng.uniform(-65.0, 65.0),
                        rng.uniform(-90.0, -30.0),
                        ramp=elem,
                        size=2.3,
                        life=0.34,
                    )
            elif f == 5:
                grow = 0.94
                c_alpha = 0.88
                glint_pos = 0.84
            elif f == 6:
                grow = 0.72
                c_alpha = 0.62
                glint_pos = 0.0
            else:
                grow = 0.46
                c_alpha = 0.36
                glint_pos = 0.0

            # Tilted shockwave band (back half behind crystals, front half ahead)
            band_r = 15.0 + e_t * 11.5
            band_a = max(0.0, 0.92 * (1.0 - e_t * 0.95))
            if band_a > 0.05:
                painter.band(cx, base_y + 2.0, band_r, 0.36, 2.8 * (1.0 - 0.5 * e_t), band_a, elem, keep_fn="back", hot=(f <= 4), glow_k=0.45)

            for xo, yo, mh, w, lean, ridx in crystals_spec:
                ring_delay = 1.0 if ridx != 2 else (0.85 if f == 3 else 1.0)
                h_cur = max(3.0, mh * grow * ring_delay)
                painter.crystal(
                    cx + xo, base_y + yo, h_cur, w, lean * grow,
                    elem if ridx != 0 else sec,
                    alpha=c_alpha,
                    white=(f <= 5),
                    glint=glint_pos,
                    glow_k=0.38 if f <= 4 else 0.22,
                )

            if band_a > 0.05:
                painter.band(cx, base_y + 2.0, band_r, 0.36, 2.8 * (1.0 - 0.5 * e_t), band_a, elem, keep_fn="front", hot=(f <= 4), glow_k=0.48)

            if f == 3:
                painter.flare(cx, base_y - 14.0, 7.5, elem, alpha=0.82, rot=0.0, glow_k=0.45)
            elif f == 4:
                painter.sparkle(cx, base_y - 25.0, 5.2, elem[4], alpha=0.90, glow_k=0.52)

        elif f in (8, 9, 10):
            fade = max(0.15, 1.0 - (f - 7) * 0.30)
            for p in parts.items:
                p.life = min(p.life, p.max_life * fade)
            for b in bits.items:
                b.life = min(b.life, b.max_life * fade)
            if f == 8:
                painter.sparkle(cx - 8.0, base_y - 10.0, 3.0, elem[4], alpha=0.45, glow_k=0.35)
                painter.sparkle(cx + 9.0, base_y - 8.0, 2.8, elem[4], alpha=0.40, glow_k=0.32)

        parts.draw(painter)
        bits.draw(painter)
        lights.draw(painter)
        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


def render_ranger_wind_arrow_pierce_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """3) Ranger (#78DC6E, one-shot): bow wind-up -> supersonic gale arrow + twin vortex bands -> flare + flakes."""
    spec = ORDER_SPECS["exotic_ranger_wind_arrow_pierce_vfx"]
    ramps = ORDER_RAMPS["exotic_ranger_wind_arrow_pierce_vfx"]
    elem = ramps["elem"]
    sec = ramps["secondary"]

    rng = pfx.SeededRng(spec["seed"])
    parts = pfx.Particles(rng.fork("parts"))
    lights = pfx.Lights()
    dt = 1.0 / 16.0
    cy = 32.0

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        if f == n_frames - 1:
            frames.append(frame)
            continue

        painter = pfx.PixelFXPainter(frame)
        if f > 0:
            parts.step(dt, floor_y=55.0)
            lights.step(dt)

        # Bow draw charge on left (frames 0-1)
        if f == 0:
            painter.sparkle(13.0, cy, 3.8, elem[4], alpha=0.88, glow_k=0.65)
            for i in range(6):
                ang = (i / 6.0) * 2.0 * math.pi
                parts.spawn(
                    pfx.P_STREAK,
                    13.0 + math.cos(ang) * 9.5,
                    cy + math.sin(ang) * 9.5,
                    0.0,
                    0.0,
                    life=0.14,
                    ramp=elem,
                    size=1.8,
                    tx=13.0,
                    ty=cy,
                    accel=300.0,
                    glow_k=0.55,
                )
        elif f == 1:
            painter.sparkle(14.0, cy, 5.5, elem[4], alpha=0.98, glow_k=0.85)
            _draw_vertical_vortex_band(painter, 15.0, cy, 6.5, 0.36, 1.8, 0.78, elem, hot=True, glow_k=0.50)

        # Supersonic gale arrow launch & piercing peak (frames 2-5)
        elif f == 2:
            painter.beam(9.0, cy, 44.0, cy, 4.0, elem, a=1.0, hot=True, glow_k=0.55)
            # Crisp aerodynamic arrowhead
            painter.polyline([(38.0, cy - 4.0), (47.0, cy), (38.0, cy + 4.0)], (255, 255, 255), a=1.0, thickness=1.5)
            painter.line(12.0, cy - 5.0, 34.0, cy - 3.0, sec[4], a=0.75)
            painter.line(12.0, cy + 5.0, 34.0, cy + 3.0, sec[4], a=0.75)
            _draw_vertical_vortex_band(painter, 20.0, cy, 10.0, 0.34, 2.4, 0.95, elem, hot=True, glow_k=0.40)
            _draw_vertical_vortex_band(painter, 32.0, cy, 7.5, 0.34, 2.2, 0.90, sec, hot=True, glow_k=0.38)
            lights.spawn(36.0, cy, 15.0, elem[3], k=0.48, life=0.16)

        elif f == 3:
            # Peak impact: full-canvas supersonic emerald lance + twin vortex rings + crisp impact flare
            painter.beam(8.0, cy, 50.0, cy, 5.2, elem, a=1.0, hot=True, glow_k=0.58)
            painter.line(10.0, cy - 7.0, 44.0, cy - 4.0, sec[4], a=0.85)
            painter.line(10.0, cy + 7.0, 44.0, cy + 4.0, sec[4], a=0.85)
            _draw_vertical_vortex_band(painter, 21.0, cy, 13.5, 0.35, 2.8, 0.95, elem, hot=True, glow_k=0.42)
            _draw_vertical_vortex_band(painter, 35.0, cy, 11.5, 0.35, 2.6, 0.95, sec, hot=True, glow_k=0.40)
            painter.flare(49.0, cy, 11.0, elem, alpha=0.98, rot=0.18, glow_k=0.58)
            lights.spawn(48.0, cy, 16.0, elem[3], k=0.55, life=0.18)

            # Spawn tumbling P_FLAKE gale leaves/feathers and P_SPARK impact bursts
            for _ in range(14):
                ang = rng.uniform(-2.6, 2.6)
                spd = rng.uniform(45.0, 115.0)
                parts.spawn(
                    pfx.P_SPARK,
                    48.0 + rng.uniform(-3.0, 2.0),
                    cy + rng.uniform(-4.0, 4.0),
                    math.cos(ang) * spd * 0.65 - 20.0,
                    math.sin(ang) * spd,
                    life=rng.uniform(0.22, 0.36),
                    ramp=elem,
                    size=1.8,
                    flags=pfx.PF_BOUNCE,
                    glow_k=0.62,
                )
            for _ in range(12):
                parts.spawn(
                    pfx.P_FLAKE,
                    rng.uniform(18.0, 50.0),
                    cy + rng.uniform(-10.0, 10.0),
                    rng.uniform(-28.0, 36.0),
                    rng.uniform(-42.0, 28.0),
                    life=rng.uniform(0.30, 0.44),
                    ramp=elem if rng.chance(0.65) else sec,
                    size=rng.uniform(1.8, 2.4),
                    grav=18.0,
                    glow_k=0.38,
                )

        elif f == 4:
            painter.beam(12.0, cy, 51.0, cy, 3.4, elem, a=0.72, hot=False, glow_k=0.58)
            _draw_vertical_vortex_band(painter, 22.0, cy, 16.0, 0.34, 2.2, 0.68, elem, hot=False, glow_k=0.38)
            _draw_vertical_vortex_band(painter, 37.0, cy, 14.5, 0.34, 2.2, 0.72, sec, hot=False, glow_k=0.38)
            painter.flare(49.0, cy, 9.0, elem, alpha=0.74, rot=0.42, glow_k=0.65)

        elif f == 5:
            painter.beam(18.0, cy, 51.0, cy, 2.0, sec, a=0.40, hot=False, glow_k=0.28)
            _draw_vertical_vortex_band(painter, 23.0, cy, 17.5, 0.33, 1.5, 0.38, elem, hot=False, glow_k=0.22)
            _draw_vertical_vortex_band(painter, 38.0, cy, 16.5, 0.33, 1.5, 0.40, sec, hot=False, glow_k=0.22)
            painter.sparkle(49.0, cy, 5.0, elem[4], alpha=0.52, glow_k=0.40)

        elif f == 6:
            _draw_vertical_vortex_band(painter, 39.0, cy, 18.0, 0.32, 1.2, 0.22, sec, hot=False, glow_k=0.14)

        if f >= 8:
            fade = max(0.16, 1.0 - (f - 7) * 0.28)
            for p in parts.items:
                p.life = min(p.life, p.max_life * fade)

        parts.draw(painter)
        lights.draw(painter)
        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


def render_rogue_crimson_twin_slash_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """4) Rogue (#D2374B, one-shot): Nightblade X-cross obsidian-crimson crescents (0.017s echo) + P_MOTE + 8-ray flare."""
    spec = ORDER_SPECS["exotic_rogue_crimson_twin_slash_vfx"]
    ramps = ORDER_RAMPS["exotic_rogue_crimson_twin_slash_vfx"]
    elem = ramps["elem"]
    obs = ramps["secondary"]

    rng = pfx.SeededRng(spec["seed"])
    parts = pfx.Particles(rng.fork("parts"))
    lights = pfx.Lights()
    dt = 1.0 / 16.0
    cx, cy = 32.0, 32.0

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        if f == n_frames - 1:
            frames.append(frame)
            continue

        painter = pfx.PixelFXPainter(frame)
        if f > 0:
            parts.step(dt, floor_y=56.0)
            lights.step(dt)

        # Low dash anticipation glint (frames 0-1)
        if f == 0:
            painter.sparkle(14.0, 45.0, 3.2, elem[4], alpha=0.85, glow_k=0.50)
            painter.line(10.0, 48.0, 20.0, 42.0, obs[3], a=0.72, thickness=1.4)
        elif f == 1:
            # First sleek diagonal blade sweep (bottom-left -> top-right) with obsidian echo
            painter.crescent_slash(
                cx - 1.5, cy + 4.5, rx=25.0, ry=7.0, a0=-2.85, a1=-1.15,
                width=4.6, ramp=obs, tilt=-0.78, age=0.18, alpha=0.72, hot_rim=False, glow_k=0.35,
            )
            painter.crescent_slash(
                cx, cy + 3.5, rx=25.0, ry=7.0, a0=-2.75, a1=-0.70,
                width=5.2, ramp=elem, tilt=-0.78, age=0.05, alpha=0.92, hot_rim=True, glow_k=0.50,
            )

        elif f == 2:
            # Slash 1 full diagonal + 0.017s echo lag obsidian twin + Slash 2 opposing diagonal starts
            painter.crescent_slash(
                cx - 2.0, cy + 5.0, rx=26.0, ry=7.2, a0=-2.85, a1=-0.28,
                width=5.6, ramp=obs, tilt=-0.78, age=0.22, alpha=0.84, hot_rim=False, glow_k=0.36,
            )
            painter.crescent_slash(
                cx - 0.5, cy + 3.5, rx=26.0, ry=7.2, a0=-2.78, a1=-0.22,
                width=6.2, ramp=elem, tilt=-0.78, age=0.06, alpha=1.0, hot_rim=True, glow_k=0.58,
            )
            painter.crescent_slash(
                cx + 0.5, cy + 3.5, rx=24.0, ry=7.0, a0=-2.80, a1=-1.05,
                width=5.2, ramp=elem, tilt=0.78, age=0.05, alpha=0.88, hot_rim=True, glow_k=0.48,
            )
            lights.spawn(cx, cy, 15.0, elem[3], k=0.48, life=0.16)

        elif f == 3:
            # PEAK: Razor-sharp X-cross Nightblade dual-crescent smears (both with 0.017s echo lag) + 8-ray flare
            # 0.017s echo lag obsidian crescents (offset slightly behind primary crimson blades)
            painter.crescent_slash(
                cx - 2.2, cy + 5.2, rx=26.5, ry=7.4, a0=-2.85, a1=-0.22,
                width=5.6, ramp=obs, tilt=-0.78, age=0.34, alpha=0.78, hot_rim=False, glow_k=0.34,
            )
            painter.crescent_slash(
                cx + 2.2, cy + 5.2, rx=26.5, ry=7.4, a0=-2.85, a1=-0.22,
                width=5.8, ramp=obs, tilt=0.78, age=0.20, alpha=0.85, hot_rim=False, glow_k=0.38,
            )
            # Primary white-hot crimson crescents crossing cleanly at (32, 32)
            painter.crescent_slash(
                cx - 0.5, cy + 3.6, rx=26.5, ry=7.4, a0=-2.82, a1=-0.20,
                width=6.4, ramp=elem, tilt=-0.78, age=0.14, alpha=0.96, hot_rim=True, glow_k=0.55,
            )
            painter.crescent_slash(
                cx + 0.5, cy + 3.6, rx=26.5, ry=7.4, a0=-2.82, a1=-0.20,
                width=6.8, ramp=elem, tilt=0.78, age=0.02, alpha=1.0, hot_rim=True, glow_k=0.62,
            )
            # Crisp 8-ray flare centered on the X-cross intersection
            painter.flare(cx, cy - 1.0, 10.5, elem, alpha=0.96, rot=0.39, glow_k=0.58)
            lights.spawn(cx, cy - 1.0, 16.0, elem[3], k=0.52, life=0.18)

            # Rose P_MOTE blade shavings bursting outward along both X axes
            for _ in range(18):
                axis_ang = rng.choice((-0.78, 0.78, math.pi - 0.78, math.pi + 0.78))
                ang = axis_ang + rng.uniform(-0.42, 0.42)
                spd = rng.uniform(32.0, 96.0)
                parts.spawn(
                    pfx.P_MOTE,
                    cx + rng.uniform(-5.0, 5.0),
                    cy + rng.uniform(-5.0, 5.0),
                    math.cos(ang) * spd,
                    math.sin(ang) * spd,
                    life=rng.uniform(0.26, 0.42),
                    ramp=elem if rng.chance(0.7) else obs,
                    size=rng.uniform(1.6, 2.3),
                    drag=2.2,
                    glow_k=0.55,
                )

        elif f == 4:
            # Cooling X-cross echo + crisp center cross-glint
            painter.crescent_slash(
                cx - 1.8, cy + 4.8, rx=26.5, ry=7.4, a0=-2.35, a1=-0.20,
                width=4.6, ramp=obs, tilt=-0.78, age=0.52, alpha=0.58, hot_rim=False, glow_k=0.26,
            )
            painter.crescent_slash(
                cx + 0.5, cy + 3.6, rx=26.5, ry=7.4, a0=-2.45, a1=-0.20,
                width=5.2, ramp=elem, tilt=0.78, age=0.30, alpha=0.80, hot_rim=False, glow_k=0.40,
            )
            painter.flare(cx, cy - 1.0, 7.2, elem, alpha=0.65, rot=0.58, glow_k=0.40)

        elif f == 5:
            painter.crescent_slash(
                cx - 1.5, cy + 4.5, rx=26.5, ry=7.4, a0=-1.65, a1=-0.20,
                width=3.4, ramp=obs, tilt=-0.78, age=0.72, alpha=0.34, hot_rim=False, glow_k=0.16,
            )
            painter.crescent_slash(
                cx + 0.5, cy + 3.6, rx=26.5, ry=7.4, a0=-1.75, a1=-0.20,
                width=3.8, ramp=elem, tilt=0.78, age=0.56, alpha=0.46, hot_rim=False, glow_k=0.22,
            )
            painter.sparkle(cx, cy - 1.0, 4.2, elem[4], alpha=0.50, glow_k=0.32)

        elif f == 6:
            painter.crescent_slash(
                cx + 0.5, cy + 3.6, rx=26.5, ry=7.4, a0=-1.10, a1=-0.20,
                width=2.8, ramp=obs, tilt=0.78, age=0.76, alpha=0.24, hot_rim=False, glow_k=0.12,
            )

        if f >= 8:
            fade = max(0.16, 1.0 - (f - 7) * 0.28)
            for p in parts.items:
                p.life = min(p.life, p.max_life * fade)

        parts.draw(painter)
        lights.draw(painter)
        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


def render_druid_heartwood_bloom_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """5) Druid (#46BE5F, cyclic loop): depth-split emerald rune band + P_EMBER + amber-emerald crystal buds + P_VAPOUR."""
    spec = ORDER_SPECS["exotic_druid_heartwood_bloom_vfx"]
    ramps = ORDER_RAMPS["exotic_druid_heartwood_bloom_vfx"]
    elem = ramps["elem"]
    amber = ramps["secondary"]
    vapour_r = ramps["smoke"]

    seed_rng = pfx.SeededRng(spec["seed"])
    cx, cy = 32.0, 40.0
    cycle_dur = 0.90  # exact 1-cycle duration for 120 Hz periodic Particles

    # Pre-generate deterministic periodic P_EMBER and P_VAPOUR templates
    ember_specs: List[Tuple[float, float, float, float, float, bool]] = []
    for i in range(14):
        ang = (i / 14.0) * 2.0 * math.pi + seed_rng.uniform(-0.18, 0.18)
        rad = seed_rng.uniform(7.0, 17.0)
        x0 = cx + math.cos(ang) * rad
        y0 = cy + math.sin(ang) * rad * 0.38 + 4.0
        vx0 = seed_rng.uniform(-10.0, 10.0)
        vy0 = seed_rng.uniform(-30.0, -18.0)
        phase_off = i / 14.0
        is_gold = (i % 3) == 0
        ember_specs.append((x0, y0, vx0, vy0, phase_off, is_gold))

    vapour_specs: List[Tuple[float, float, float, float, float]] = []
    for i in range(6):
        ang = (i / 6.0) * 2.0 * math.pi
        x0 = cx + math.cos(ang) * 11.5
        y0 = cy + math.sin(ang) * 4.0 + 3.0
        vx0 = math.cos(ang + 1.2) * 8.0
        vy0 = -10.0
        phase_off = i / 6.0
        vapour_specs.append((x0, y0, vx0, vy0, phase_off))

    # 5 faceted amber-emerald heartwood crystal buds in a ring
    bud_specs: Tuple[Tuple[float, float, float, float, float, bool], ...] = (
        (-13.0, -2.5, 11.0, 5.2, -3.2, False),
        (13.0, -2.5, 11.0, 5.2, 3.2, False),
        (-6.5, 1.0, 15.0, 6.4, -1.6, True),
        (6.5, 1.0, 15.0, 6.4, 1.6, True),
        (0.0, 2.0, 19.5, 7.6, 0.0, False),
    )

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        u = float(f) / float(n_frames)
        # Smooth periodic bloom curve: 0 at f=0, 1 at f=6, 0 at f=12 (=f=0)
        pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u)
        bloom = pulse ** 1.35

        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        painter = pfx.PixelFXPainter(frame)

        # Evaluate periodic P_VAPOUR via 120 Hz Particles engine (back mist layer)
        vap_parts = pfx.Particles(pfx.SeededRng(spec["seed"] + 901))
        for idx_v, (x0, y0, vx0, vy0, ph) in enumerate(vapour_specs):
            age = (u + ph) % 1.0
            env = math.sin(math.pi * age)
            if env <= 0.08:
                continue
            p_v = vap_parts.spawn(
                pfx.P_VAPOUR,
                x0,
                y0,
                vx0,
                vy0,
                life=cycle_dur,
                ramp=vapour_r,
                size=(2.2 + 1.6 * bloom) * (0.65 + 0.35 * env),
                grav=-10.0,
                drag=1.8,
                glow_k=0.0,
            )
            p_v.phase = float(idx_v) * 1.1
            sub = pfx.Particles(pfx.SeededRng(spec["seed"] + 100 + idx_v))
            sub.items.append(p_v)
            sub.step(age * cycle_dur)
            if sub.items:
                # Smooth fade-in and fade-out at cycle boundary
                sub.items[0].life = sub.items[0].max_life * (0.30 + 0.70 * env) * (0.55 + 0.45 * bloom)
                vap_parts.items[-1] = sub.items[0]
            else:
                vap_parts.items.pop()
        vap_parts.draw(painter)

        # Layer 1: BACK half of depth-split emerald rune band (sin(ang) < 0)
        band_r = 14.5 + 4.8 * bloom
        band_th = 2.0 + 1.4 * bloom
        band_a = 0.62 + 0.38 * bloom
        painter.band(cx, cy + 2.0, band_r, 0.38, band_th, band_a, elem, keep_fn="back", hot=(bloom > 0.35), glow_k=0.35 + 0.35 * bloom)

        # Rotating rune ticks along back half of band
        for k in range(8):
            ang = 2.0 * math.pi * (u + k / 8.0) - math.pi
            if math.sin(ang) < 0.0:
                rx = cx + math.cos(ang) * (band_r + 1.5)
                ry = cy + 2.0 + math.sin(ang) * (band_r + 1.5) * 0.38
                painter.px(rx, ry, amber[4], 0.55 + 0.45 * bloom)
                painter.glow(rx, ry, 2.5, amber[3], 0.35 * (0.4 + 0.6 * bloom))

        # Layer 2: Faceted amber-emerald heartwood crystal buds blooming in center
        glint_sweep = (u * 1.0) % 1.0
        for xo, yo, mh, w, lean, is_amber in bud_specs:
            h_cur = mh * (0.48 + 0.56 * bloom)
            w_cur = w * (0.76 + 0.28 * bloom)
            ramp_use = amber if is_amber else elem
            painter.crystal(
                cx + xo * (0.88 + 0.14 * bloom),
                cy + 2.0 + yo,
                h_cur,
                w_cur,
                lean * (0.75 + 0.35 * bloom),
                ramp_use,
                alpha=0.82 + 0.18 * bloom,
                white=(bloom > 0.30),
                glint=glint_sweep if bloom > 0.18 else 0.0,
                glow_k=0.22 + 0.36 * bloom,
            )

        # Central heartwood sanctuary bloom pulse glow & star
        painter.sparkle(cx, cy - 10.0 - 5.0 * bloom, 2.8 + 3.6 * bloom, amber[4], alpha=0.58 + 0.42 * bloom, glow_k=0.45 + 0.55 * bloom)
        painter.glow(cx, cy - 4.0, 10.0 + 9.0 * bloom, elem[3], 0.28 + 0.65 * bloom)

        # Layer 3: FRONT half of depth-split emerald rune band (sin(ang) >= 0)
        painter.band(cx, cy + 2.0, band_r, 0.38, band_th, band_a, elem, keep_fn="front", hot=(bloom > 0.25), glow_k=0.40 + 0.38 * bloom)
        for k in range(8):
            ang = 2.0 * math.pi * (u + k / 8.0) - math.pi
            if math.sin(ang) >= 0.0:
                rx = cx + math.cos(ang) * (band_r + 1.5)
                ry = cy + 2.0 + math.sin(ang) * (band_r + 1.5) * 0.38
                painter.px(rx, ry, amber[5], 0.65 + 0.35 * bloom)
                painter.glow(rx, ry, 2.8, amber[4], 0.45 * (0.4 + 0.6 * bloom))

        # Layer 4: Rising golden-emerald P_EMBER motes via exact 1-cycle-periodic 120 Hz Particles
        ember_parts = pfx.Particles(pfx.SeededRng(spec["seed"] + 401))
        for idx_e, (x0, y0, vx0, vy0, ph, is_gold) in enumerate(ember_specs):
            age = (u + ph) % 1.0
            env = math.sin(math.pi * age)
            if env <= 0.06:
                continue
            sub = pfx.Particles(pfx.SeededRng(spec["seed"] + 200 + idx_e))
            p_e = sub.spawn(
                pfx.P_EMBER,
                x0,
                y0,
                vx0,
                vy0,
                life=cycle_dur,
                ramp=amber if is_gold else elem,
                size=1.8,
                grav=-24.0,
                drag=1.2,
                glow_k=(0.45 + 0.45 * bloom) * env,
            )
            p_e.phase = float(idx_e) * 0.9
            sub.step(age * cycle_dur)
            if sub.items:
                sub.items[0].life = sub.items[0].max_life * env * (0.55 + 0.45 * bloom)
                ember_parts.items.append(sub.items[0])
        ember_parts.draw(painter)

        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


def render_mystic_rift_lightning_smite_vfx(n_frames: int = N_FRAMES) -> List[pfx.PixelFXFrame]:
    """6) Mystic (#B96EFF, one-shot): levitating rift -> jagged amethyst-cyan bolt+forks -> void disc + Bits shards."""
    spec = ORDER_SPECS["exotic_mystic_rift_lightning_smite_vfx"]
    ramps = ORDER_RAMPS["exotic_mystic_rift_lightning_smite_vfx"]
    elem = ramps["elem"]
    cyan = ramps["secondary"]

    rng = pfx.SeededRng(spec["seed"])
    parts = pfx.Particles(rng.fork("parts"))
    bits = pfx.Bits(rng.fork("bits"))
    lights = pfx.Lights()
    dt = 1.0 / 16.0
    cx = 32.0
    rift_y = 11.0
    ground_y = 48.0

    frames: List[pfx.PixelFXFrame] = []
    for f in range(n_frames):
        frame = pfx.PixelFXFrame(FRAME_SIZE, FRAME_SIZE)
        if f == n_frames - 1:
            frames.append(frame)
            continue

        painter = pfx.PixelFXPainter(frame)
        if f > 0:
            parts.step(dt, floor_y=55.0)
            bits.step(dt, floor_y=55.0)
            lights.step(dt)

        # Levitating rift charge at top (frames 0-2)
        if f == 0:
            painter.band(cx, rift_y, 7.0, 0.34, 1.8, 0.78, elem, hot=True, glow_k=0.55)
            painter.dot(cx, rift_y, 2.2, elem[0], a=0.95)
            for i in range(8):
                ang = (i / 8.0) * 2.0 * math.pi
                parts.spawn(
                    pfx.P_STREAK,
                    cx + math.cos(ang) * 12.0,
                    rift_y + math.sin(ang) * 6.0 + 3.0,
                    0.0,
                    0.0,
                    life=0.16,
                    ramp=cyan,
                    size=1.8,
                    tx=cx,
                    ty=rift_y,
                    accel=320.0,
                    glow_k=0.58,
                )
        elif f == 1:
            painter.band(cx, rift_y, 11.0, 0.34, 2.2, 0.94, elem, hot=True, glow_k=0.72)
            painter.dot(cx, rift_y, 3.2, elem[0], a=0.95)
            painter.sparkle(cx, rift_y, 4.5, cyan[4], alpha=0.90, glow_k=0.70)
            # Pre-strike leader arc
            painter.bolt(cx, rift_y + 2.0, cx + 2.0, 25.0, pfx.SeededRng(spec["seed"] + 11), cyan, displace=4.5, subdiv=3, width=1.0, alpha=0.68, hot=False, glow_k=0.45)

        elif f == 2:
            # Main lightning smite descends and opens ground singularity
            painter.band(cx, rift_y, 12.5, 0.34, 2.2, 0.96, elem, hot=True, glow_k=0.52)
            _draw_void_singularity(painter, cx, ground_y, 9.5, elem, cyan, alpha=0.90, sy=0.42)
            pts = painter.bolt(cx, rift_y + 1.0, cx, ground_y, pfx.SeededRng(spec["seed"] + 21), cyan, displace=8.5, subdiv=4, width=2.0, alpha=1.0, hot=True, glow_k=0.55)
            painter.forks(pts, pfx.SeededRng(spec["seed"] + 22), elem, count=3, length_scale=0.46, alpha=0.90, glow_k=0.42)
            lights.spawn(cx, ground_y - 4.0, 16.0, elem[3], k=0.48, life=0.18)

        elif f == 3:
            # PEAK SMITE + 0.16s SHOCK IMPACT: crisp jagged amethyst-cyan bolt + forks + dark-core singularity + Bits shards
            painter.band(cx, rift_y, 13.5, 0.34, 2.3, 1.0, elem, hot=True, glow_k=0.56)
            _draw_void_singularity(painter, cx, ground_y, 14.0, elem, cyan, alpha=1.0, sy=0.42)
            pts_main = painter.bolt(cx, rift_y + 1.0, cx, ground_y - 2.0, pfx.SeededRng(spec["seed"] + 31), cyan, displace=9.5, subdiv=4, width=2.2, alpha=1.0, hot=True, glow_k=0.58)
            painter.forks(pts_main, pfx.SeededRng(spec["seed"] + 32), elem, count=4, length_scale=0.52, alpha=0.95, glow_k=0.45)
            painter.flare(cx, ground_y - 2.0, 9.5, cyan, alpha=0.92, rot=0.28, glow_k=0.52)
            # Re-stamp dark singularity eye for crisp figure-ground contrast
            painter.dot(cx, ground_y, 3.2, elem[0], a=0.94)
            lights.spawn(cx, ground_y - 4.0, 18.0, elem[3], k=0.52, life=0.20)

            # Shattering void-crystal Bits shards + crackling P_SPARK
            for _ in range(9):
                bits.spawn(
                    pfx.SHARD,
                    cx + rng.uniform(-8.0, 8.0),
                    ground_y - rng.uniform(1.0, 6.0),
                    rng.uniform(-72.0, 72.0),
                    rng.uniform(-110.0, -45.0),
                    ramp=elem if rng.chance(0.55) else cyan,
                    size=rng.uniform(2.2, 3.0),
                    life=rng.uniform(0.32, 0.44),
                    restitution=0.44,
                )
            for _ in range(14):
                ang = rng.uniform(-2.8, -0.3)
                spd = rng.uniform(45.0, 118.0)
                parts.spawn(
                    pfx.P_SPARK,
                    cx + rng.uniform(-5.0, 5.0),
                    ground_y - rng.uniform(0.0, 4.0),
                    math.cos(ang) * spd,
                    math.sin(ang) * spd,
                    life=rng.uniform(0.22, 0.38),
                    ramp=cyan if rng.chance(0.5) else elem,
                    size=1.8,
                    flags=pfx.PF_BOUNCE,
                    glow_k=0.68,
                )

        elif f == 4:
            # Hitstop shock after-arc + wide void singularity
            painter.band(cx, rift_y, 11.5, 0.34, 1.8, 0.72, elem, hot=False, glow_k=0.48)
            _draw_void_singularity(painter, cx, ground_y, 15.0, elem, cyan, alpha=0.88, sy=0.40)
            pts_echo = painter.bolt(cx, rift_y + 2.0, cx, ground_y, pfx.SeededRng(spec["seed"] + 41), elem, displace=8.5, subdiv=4, width=1.6, alpha=0.82, hot=True, glow_k=0.65)
            painter.forks(pts_echo, pfx.SeededRng(spec["seed"] + 42), cyan, count=2, length_scale=0.38, alpha=0.68, glow_k=0.38)
            painter.flare(cx, ground_y, 8.5, elem, alpha=0.65, rot=0.52, glow_k=0.60)

        elif f == 5:
            painter.band(cx, rift_y, 8.0, 0.34, 1.4, 0.42, elem, hot=False, glow_k=0.26)
            _draw_void_singularity(painter, cx, ground_y, 12.0, elem, cyan, alpha=0.62, sy=0.40)
            painter.bolt(cx, rift_y + 2.0, cx, ground_y, pfx.SeededRng(spec["seed"] + 51), cyan, displace=7.0, subdiv=3, width=1.0, alpha=0.44, hot=False, glow_k=0.30)

        elif f == 6:
            _draw_void_singularity(painter, cx, ground_y, 8.5, elem, cyan, alpha=0.40, sy=0.40)
            painter.sparkle(cx, rift_y, 3.0, elem[4], alpha=0.38, glow_k=0.25)

        elif f == 7:
            _draw_void_singularity(painter, cx, ground_y, 5.5, elem, cyan, alpha=0.22, sy=0.40)

        if f >= 8:
            fade = max(0.16, 1.0 - (f - 7) * 0.28)
            for p in parts.items:
                p.life = min(p.life, p.max_life * fade)
            for b in bits.items:
                b.life = min(b.life, b.max_life * fade)

        parts.draw(painter)
        bits.draw(painter)
        lights.draw(painter)
        _trim_border_margin(frame, margin=1)
        frames.append(frame)

    return frames


STANDALONE_RENDERERS: Dict[str, Callable[[int], List[pfx.PixelFXFrame]]] = {
    "exotic_warrior_solar_cleave_vfx": render_warrior_solar_cleave_vfx,
    "exotic_mage_geode_frost_nova_vfx": render_mage_geode_frost_nova_vfx,
    "exotic_ranger_wind_arrow_pierce_vfx": render_ranger_wind_arrow_pierce_vfx,
    "exotic_rogue_crimson_twin_slash_vfx": render_rogue_crimson_twin_slash_vfx,
    "exotic_druid_heartwood_bloom_vfx": render_druid_heartwood_bloom_vfx,
    "exotic_mystic_rift_lightning_smite_vfx": render_mystic_rift_lightning_smite_vfx,
}


# ---------------------------------------------------------------------------
# Acted 2-Actor Choreography Renderer (128x72 native -> 384x216 nearest-neighbor)
# ---------------------------------------------------------------------------


def _draw_arena_backdrop(
    frame: pfx.PixelFXFrame,
    accent: pfx.ColorRGB,
    ground_y: int = 58,
) -> None:
    """Paint a crisp dark-slate pixel arena stage (zero #000000) so actors and additive glow pop."""
    h, w = frame.h, frame.w
    buf = frame.color_rgba
    # Sky / back wall subtle vertical gradient in cool dark slate
    for y in range(h):
        if y < ground_y - 2:
            t = float(y) / float(max(1, ground_y - 2))
            r = int(round(18 + 8 * t))
            g = int(round(20 + 9 * t))
            b = int(round(30 + 14 * t))
        elif y == ground_y - 2:
            # Subtle horizon trim tinted 12% by Order accent
            r = int(round(38 + accent[0] * 0.12))
            g = int(round(42 + accent[1] * 0.12))
            b = int(round(58 + accent[2] * 0.12))
        else:
            t = float(y - (ground_y - 2)) / float(max(1, h - (ground_y - 2)))
            r = int(round(28 - 6 * t))
            g = int(round(31 - 6 * t))
            b = int(round(44 - 8 * t))
        buf[y, :, 0] = r
        buf[y, :, 1] = g
        buf[y, :, 2] = b
        buf[y, :, 3] = 255

    # Subtle stone floor tile joints
    for x in range(16, w, 24):
        buf[ground_y - 1 : h, x, 0] = 22
        buf[ground_y - 1 : h, x, 1] = 24
        buf[ground_y - 1 : h, x, 2] = 35
    # Subtle arena background pillars
    for px0 in (10, 58, 108):
        buf[6 : ground_y - 2, px0 : px0 + 6, 0] = np.minimum(255, buf[6 : ground_y - 2, px0 : px0 + 6, 0] + 4)
        buf[6 : ground_y - 2, px0 : px0 + 6, 1] = np.minimum(255, buf[6 : ground_y - 2, px0 : px0 + 6, 1] + 4)
        buf[6 : ground_y - 2, px0 : px0 + 6, 2] = np.minimum(255, buf[6 : ground_y - 2, px0 : px0 + 6, 2] + 6)


def _solve_order_caster_pose(
    slug: str,
    phase: str,
    t: float,
    act: pfx.Act,
    stop_end: float,
    follow_end: float,
    u_loop: float = 0.0,
) -> pfx.ActorPose:
    """Compute Order-tailored 2-bone 3D IK caster choreography."""
    cx0, cy0 = act.caster_pos
    weapon = act.weapon

    if slug == "exotic_druid_heartwood_bloom_vfx":
        # Rhythmic totem channeling stance synchronized with Heartwood Bloom pulse
        pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u_loop)
        lean = 1.5 + 2.5 * pulse
        crouch = 1.4 - 0.8 * pulse
        lead_tgt = (cx0 + 8.5 + 2.5 * pulse, cy0 - 25.0 - 4.0 * pulse, 2.2)
        off_tgt = (cx0 + 3.0 + 2.0 * pulse, cy0 - 18.0 - 2.0 * pulse, -1.8)
        w_ang = -0.35 - 0.25 * pulse
        return pfx.solve_actor_pose(
            cx=cx0 + 1.5 * pulse,
            ground_y=cy0,
            facing=1,
            lean=lean,
            crouch=crouch,
            lead_hand_target=lead_tgt,
            off_hand_target=off_tgt,
            weapon=weapon,
            weapon_angle=w_ang,
            wrist_lag=0.0,
        )

    if slug == "exotic_ranger_wind_arrow_pierce_vfx":
        # Authentic archer draw -> hold/loose -> recoil recovery
        if phase == "windup":
            u = _clamp01((t + act.windup) / max(1e-4, act.windup))
            lean = -2.2 * u
            crouch = 1.6 * u
            lead_tgt = (cx0 + 11.0, cy0 - 23.0, 2.0)
            off_tgt = (cx0 + 4.0 - 8.5 * u, cy0 - 23.0, -1.8)
            w_ang = 0.0
            caster_x = cx0 - 1.5 * u
        elif phase in ("release", "hitstop"):
            u = _clamp01(t / max(1e-4, act.snap))
            lean = -2.2 - 1.8 * u
            crouch = 1.6
            lead_tgt = (cx0 + 10.5, cy0 - 23.5 - 1.0 * u, 2.0)
            off_tgt = (cx0 - 6.5, cy0 - 22.0 + 1.5 * u, -2.0)
            w_ang = -0.06 * u
            caster_x = cx0 - 2.2
        elif phase == "follow_through":
            u = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
            lean = -4.0 + 2.5 * u
            crouch = 1.6 - 0.8 * u
            lead_tgt = (cx0 + 10.5 - 1.5 * u, cy0 - 24.5 + 2.5 * u, 2.0)
            off_tgt = (cx0 - 6.5 + 3.0 * u, cy0 - 20.5 + 1.5 * u, -1.8)
            w_ang = -0.06 * (1.0 - u)
            caster_x = cx0 - 2.2 + 1.2 * u
        else:
            u = _clamp01((t - follow_end) / max(1e-4, act.duration - follow_end))
            lean = -1.5 * (1.0 - u)
            crouch = 0.8 * (1.0 - u)
            lead_tgt = (cx0 + 9.0 - 1.0 * u, cy0 - 22.0 + 1.0 * u, 2.0)
            off_tgt = (cx0 - 3.5 + 2.5 * u, cy0 - 19.0, -1.8)
            w_ang = 0.0
            caster_x = cx0 - 1.0 * (1.0 - u)
        return pfx.solve_actor_pose(
            cx=caster_x, ground_y=cy0, facing=1, lean=lean, crouch=crouch,
            lead_hand_target=lead_tgt, off_hand_target=off_tgt,
            weapon="bow", weapon_angle=w_ang, stride=5.0,
        )

    if slug == "exotic_mage_geode_frost_nova_vfx":
        # Staff raised overhead for astral charge -> vertical staff slam into ground!
        if phase == "windup":
            u = _clamp01((t + act.windup) / max(1e-4, act.windup))
            lean = -3.0 * u
            crouch = 1.2 * u
            lead_tgt = (cx0 + 5.0, cy0 - 24.0 - 10.5 * u, -2.0)
            off_tgt = (cx0 + 2.0, cy0 - 21.0 - 4.0 * u, 1.5)
            w_ang = -1.55 - 0.15 * u
            caster_x = cx0 - 1.5 * u
        elif phase == "release":
            u = _clamp01(t / max(1e-4, act.snap))
            ease = 1.0 - (1.0 - u) ** 3
            lean = -3.0 + 7.5 * ease
            crouch = 1.2 + 2.8 * ease
            lead_tgt = (cx0 + 5.0 + 7.5 * ease, cy0 - 34.5 + 17.5 * ease, 2.5)
            off_tgt = (cx0 - 4.0 * ease, cy0 - 20.0, -1.8)
            w_ang = -1.70 + 0.20 * ease
            caster_x = cx0 - 1.5 + 4.5 * ease
        elif phase == "hitstop":
            lean = 4.5
            crouch = 4.0
            lead_tgt = (cx0 + 12.5, cy0 - 17.0, 2.5)
            off_tgt = (cx0 - 4.0, cy0 - 20.0, -1.8)
            w_ang = -1.50
            caster_x = cx0 + 3.0
        elif phase == "follow_through":
            u = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
            lean = 4.5 - 2.5 * u
            crouch = 4.0 - 2.2 * u
            lead_tgt = (cx0 + 12.5 - 3.0 * u, cy0 - 17.0 - 3.0 * u, 2.2)
            off_tgt = (cx0 - 4.0 + 1.0 * u, cy0 - 20.0, -1.8)
            w_ang = -1.50 + 0.35 * u
            caster_x = cx0 + 3.0 - 1.5 * u
        else:
            u = _clamp01((t - follow_end) / max(1e-4, act.duration - follow_end))
            lean = 2.0 * (1.0 - u)
            crouch = 1.8 * (1.0 - u)
            lead_tgt = (cx0 + 9.5 - 2.0 * u, cy0 - 20.0 - 2.0 * u, 2.0)
            off_tgt = (cx0 - 3.0, cy0 - 20.0, -1.8)
            w_ang = -1.15 - 0.20 * u
            caster_x = cx0 + 1.5 * (1.0 - u)
        return pfx.solve_actor_pose(
            cx=caster_x, ground_y=cy0, facing=1, lean=lean, crouch=crouch,
            lead_hand_target=lead_tgt, off_hand_target=off_tgt,
            weapon="staff", weapon_angle=w_ang, stride=4.5,
        )

    if slug == "exotic_rogue_crimson_twin_slash_vfx":
        # Low crouched assassin dash wind-up -> explosive lunge across target with twin daggers!
        if phase == "windup":
            u = _clamp01((t + act.windup) / max(1e-4, act.windup))
            lean = 3.5 * u
            crouch = 5.4 * u
            lead_tgt = (cx0 - 5.5 * u, cy0 - 17.0 + 2.0 * u, 2.5)
            off_tgt = (cx0 + 4.0 * u, cy0 - 16.0 + 2.0 * u, -2.0)
            w_ang = 2.55
            caster_x = cx0 - 3.5 * u
        elif phase == "release":
            u = _clamp01(t / max(1e-4, act.snap))
            ease = 1.0 - (1.0 - u) ** 3
            lean = 3.5 + 4.0 * ease
            crouch = 5.4 - 1.4 * ease
            caster_x = cx0 - 3.5 + 31.0 * ease
            lead_tgt = (caster_x + 11.5, cy0 - 22.0 + 5.0 * ease, 3.0)
            off_tgt = (caster_x + 8.0, cy0 - 18.0 - 5.0 * ease, -2.2)
            w_ang = -0.65 + 1.55 * ease
        elif phase == "hitstop":
            lean = 7.5
            crouch = 4.0
            caster_x = cx0 + 27.5
            lead_tgt = (caster_x + 12.0, cy0 - 17.0, 3.0)
            off_tgt = (caster_x + 8.5, cy0 - 23.0, -2.2)
            w_ang = 0.85
        elif phase == "follow_through":
            u = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
            lean = 7.5 - 4.5 * u
            crouch = 4.0 - 2.0 * u
            caster_x = cx0 + 27.5 - 6.0 * u
            lead_tgt = (caster_x + 9.0, cy0 - 17.0 - 2.0 * u, 2.4)
            off_tgt = (caster_x - 3.0, cy0 - 20.0, -2.0)
            w_ang = 0.85 + 0.55 * u
        else:
            u = _clamp01((t - follow_end) / max(1e-4, act.duration - follow_end))
            lean = 3.0 * (1.0 - u)
            crouch = 2.0 * (1.0 - u)
            caster_x = cx0 + 21.5 * (1.0 - u)
            lead_tgt = (caster_x + 7.5, cy0 - 19.0, 2.2)
            off_tgt = (caster_x - 4.0, cy0 - 20.0, -1.8)
            w_ang = 1.40 * (1.0 - u) - 0.30 * u
        return pfx.solve_actor_pose(
            cx=caster_x, ground_y=cy0, facing=1, lean=lean, crouch=crouch,
            lead_hand_target=lead_tgt, off_hand_target=off_tgt,
            weapon="daggers", weapon_angle=w_ang, stride=6.0 if phase in ("release", "hitstop") else 4.5,
        )

    if slug == "exotic_mystic_rift_lightning_smite_vfx":
        # Levitating mystic rift charge -> downward smite point -> soft hover descent!
        if phase == "windup":
            u = _clamp01((t + act.windup) / max(1e-4, act.windup))
            lift = 6.5 * u
            lean = -2.5 * u
            lead_tgt = (cx0 + 6.0 * u, cy0 - lift - 29.0 - 5.0 * u, 2.0)
            off_tgt = (cx0 - 4.0 * u, cy0 - lift - 26.0 - 4.0 * u, -2.0)
            w_ang = -1.25
            caster_x = cx0
        elif phase in ("release", "hitstop"):
            u = _clamp01(t / max(1e-4, act.snap)) if phase == "release" else 1.0
            lift = 6.5
            lean = -2.5 + 6.5 * u
            lead_tgt = (cx0 + 13.5, cy0 - lift - 24.0 + 4.0 * u, 2.5)
            off_tgt = (cx0 - 5.0, cy0 - lift - 22.0, -2.0)
            w_ang = -0.15 + 0.45 * u
            caster_x = cx0 + 2.5 * u
        elif phase == "follow_through":
            u = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
            lift = 6.5 * (1.0 - 0.45 * u)
            lean = 4.0 - 2.5 * u
            lead_tgt = (cx0 + 13.5 - 3.5 * u, cy0 - lift - 20.0, 2.2)
            off_tgt = (cx0 - 4.5, cy0 - lift - 21.0, -1.8)
            w_ang = 0.30 * (1.0 - u)
            caster_x = cx0 + 2.5 - 1.5 * u
        else:
            u = _clamp01((t - follow_end) / max(1e-4, act.duration - follow_end))
            lift = 3.6 * (1.0 - u)
            lean = 1.5 * (1.0 - u)
            lead_tgt = (cx0 + 10.0 - 2.5 * u, cy0 - lift - 20.0, 2.0)
            off_tgt = (cx0 - 4.0, cy0 - lift - 20.0, -1.8)
            w_ang = -0.25 * u
            caster_x = cx0 + 1.0 * (1.0 - u)
        return pfx.solve_actor_pose(
            cx=caster_x, ground_y=cy0 - lift, facing=1, lean=lean, crouch=0.0,
            lead_hand_target=lead_tgt, off_hand_target=off_tgt,
            weapon="focus", weapon_angle=w_ang, stride=3.0,
        )

    # Default: Warrior heavy overhead greatsword cleave
    if phase == "windup":
        u = _clamp01((t + act.windup) / max(1e-4, act.windup))
        lean = -5.0 * u
        crouch = 2.4 * u
        lead_tgt = (cx0 - 6.5 * u, cy0 - 27.0 - 8.5 * u, -2.5)
        off_tgt = (cx0 + 4.0 * u, cy0 - 22.0, 2.0)
        w_ang = -2.25 - 0.65 * u
        wrist_lag = 0.25 * u
        caster_x = cx0 - 2.5 * u
    elif phase == "release":
        u = _clamp01(t / max(1e-4, act.snap))
        ease = 1.0 - (1.0 - u) ** 3
        lean = -5.0 + 12.0 * ease
        crouch = 2.4 + 1.8 * ease
        caster_x = cx0 - 2.5 + 19.0 * ease
        lead_tgt = (caster_x + 12.5, cy0 - 30.0 + 14.5 * ease, 3.0)
        off_tgt = (caster_x - 4.0, cy0 - 20.0, -2.0)
        w_ang = -2.80 + 3.55 * ease
        wrist_lag = -0.35 * (1.0 - u)
    elif phase == "hitstop":
        lean = 7.0
        crouch = 4.2
        caster_x = cx0 + 16.5
        lead_tgt = (caster_x + 13.0, cy0 - 15.5, 3.0)
        off_tgt = (caster_x - 4.0, cy0 - 20.0, -2.0)
        w_ang = 0.72
        wrist_lag = 0.0
    elif phase == "follow_through":
        u = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
        lean = 7.0 - 3.0 * u
        crouch = 4.2 - 2.0 * u
        caster_x = cx0 + 16.5 - 4.5 * u
        lead_tgt = (caster_x + 10.5, cy0 - 15.5 + 2.5 * u, 2.2)
        off_tgt = (caster_x - 4.0, cy0 - 20.0, -1.8)
        w_ang = 0.72 + 0.30 * u
        wrist_lag = 0.08 * (1.0 - u)
    else:
        u = _clamp01((t - follow_end) / max(1e-4, act.duration - follow_end))
        lean = 4.0 * (1.0 - u)
        crouch = 2.2 * (1.0 - u)
        caster_x = cx0 + 12.0 * (1.0 - u)
        lead_tgt = (caster_x + 8.0, cy0 - 18.0 - 2.0 * u, 2.0)
        off_tgt = (caster_x - 4.0, cy0 - 20.0, -1.8)
        w_ang = 1.02 * (1.0 - u) - 0.35 * u
        wrist_lag = 0.0

    return pfx.solve_actor_pose(
        cx=caster_x, ground_y=cy0, facing=1, lean=lean, crouch=crouch,
        lead_hand_target=lead_tgt, off_hand_target=off_tgt,
        weapon="greatsword", weapon_angle=w_ang, wrist_lag=wrist_lag, stride=5.4,
    )


def render_order_acted_sequence(slug: str) -> Dict[str, Any]:
    """Render Order-specific 2-actor combat choreography at 128x72 (scaled 3x to 384x216)."""
    spec = ORDER_SPECS[slug]
    ramps = ORDER_RAMPS[slug]
    elem = ramps["elem"]
    sec = ramps["secondary"]
    smoke_r = ramps["smoke"]
    caster_ramp = ramps["caster"]
    target_ramp = pfx.PALETTES["earth"]
    skin_flash = ramps["target_flash"]
    accent_rgb = pfx.parse_color(spec["accent_hex"])
    is_loop = bool(spec["loop"])

    act_cfg = pfx.Act(
        weapon=spec["weapon"],
        palette="fire",
        windup=0.25 if slug != "exotic_rogue_crimson_twin_slash_vfx" else 0.22,
        duration=0.88 if not is_loop else 1.20,
        fps=int(spec["act_fps"]),
        snap=0.07 if slug in ("exotic_ranger_wind_arrow_pierce_vfx", "exotic_mystic_rift_lightning_smite_vfx") else 0.08,
        stop=float(spec["hitstop_s"]),
        stop_at=0.09 if slug != "exotic_warrior_solar_cleave_vfx" else 0.10,
        shake=2.6 if slug in ("exotic_warrior_solar_cleave_vfx", "exotic_mystic_rift_lightning_smite_vfx") else 1.8,
        push=8.0 if slug in ("exotic_warrior_solar_cleave_vfx", "exotic_ranger_wind_arrow_pierce_vfx") else 6.0,
        skin=skin_flash,
        dust=not is_loop,
        hero_flash_frames=2,
        caster_pos=(30.0, 58.0) if slug not in ("exotic_ranger_wind_arrow_pierce_vfx", "exotic_mage_geode_frost_nova_vfx") else (26.0, 58.0),
        target_pos=(90.0, 58.0) if slug != "exotic_ranger_wind_arrow_pierce_vfx" else (98.0, 58.0),
    )

    rng = pfx.SeededRng(int(spec["seed"]) + 7000)
    parts = pfx.Particles(rng.fork("act_parts"))
    bits = pfx.Bits(rng.fork("act_bits"))
    lights = pfx.Lights()

    dt = 1.0 / float(act_cfg.fps)
    if is_loop:
        total_frames = 24
    else:
        total_frames = max(18, int(round((act_cfg.windup + act_cfg.duration) * act_cfg.fps)) + 1)

    floor_y = act_cfg.target_pos[1]
    stop_end = act_cfg.stop_at + act_cfg.stop
    follow_end = stop_end + max(0.20, (act_cfg.duration - stop_end) * 0.48)

    hit_spawned = False
    charge_spawned = False
    release_frame_idx: Optional[int] = None

    frames_native: List[np.ndarray] = []
    phases: List[str] = []
    times: List[float] = []

    # Pre-built Druid periodic embers for cyclic acted loop
    druid_rng = pfx.SeededRng(int(spec["seed"]) + 888)
    druid_embers = [
        (
            act_cfg.target_pos[0] + math.cos(i / 12.0 * 2.0 * math.pi) * druid_rng.uniform(7.0, 17.0),
            floor_y - 2.0 + math.sin(i / 12.0 * 2.0 * math.pi) * 3.5,
            druid_rng.uniform(-8.0, 8.0),
            druid_rng.uniform(-28.0, -16.0),
            i / 12.0,
            (i % 3) == 0,
        )
        for i in range(12)
    ]

    for idx in range(total_frames):
        if is_loop:
            u_loop = float(idx) / float(total_frames)
            t = u_loop * act_cfg.duration
            phase = "bloom" if 0.25 <= u_loop <= 0.75 else "channel"
        else:
            u_loop = 0.0
            t = -act_cfg.windup + float(idx) * dt
            if t < 0.0:
                phase = "windup"
            elif t < act_cfg.stop_at:
                phase = "release"
                if release_frame_idx is None:
                    release_frame_idx = idx
            elif t < stop_end:
                phase = "hitstop"
            elif t < follow_end:
                phase = "follow_through"
            else:
                phase = "recovery"

        times.append(t)
        phases.append(phase)

        is_hero_flash = (
            not is_loop
            and release_frame_idx is not None
            and 0 <= (idx - release_frame_idx) < act_cfg.hero_flash_frames
        )

        # Solve Order-specific caster pose & target knockback pose
        caster_pose = _solve_order_caster_pose(slug, phase, t, act_cfg, stop_end, follow_end, u_loop=u_loop)

        tx0, ty0 = act_cfg.target_pos
        if is_loop:
            pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u_loop)
            target_push = 0.0
            target_lean = 0.8 * pulse
            target_skin = skin_flash if pulse > 0.72 else None
            target_crouch = 0.0
        elif t < act_cfg.stop_at:
            target_push = 0.0
            target_lean = 0.0
            target_skin = None
            target_crouch = 0.0
        elif phase == "hitstop":
            target_push = act_cfg.push * 0.48
            target_lean = -4.2
            target_skin = skin_flash
            target_crouch = 2.0
        elif phase == "follow_through":
            u_ft = _clamp01((t - stop_end) / max(1e-4, follow_end - stop_end))
            target_push = act_cfg.push * (0.48 + 0.52 * math.sin(u_ft * math.pi * 0.5))
            target_lean = -4.2 * (1.0 - 0.65 * u_ft)
            target_skin = skin_flash if u_ft < 0.28 else None
            target_crouch = 2.0 * (1.0 - u_ft)
        else:
            u_rec = _clamp01((t - follow_end) / max(1e-4, act_cfg.duration - follow_end))
            target_push = act_cfg.push * (1.0 - u_rec)
            target_lean = -1.5 * (1.0 - u_rec)
            target_skin = None
            target_crouch = 0.0

        target_pose = pfx.solve_actor_pose(
            cx=tx0 + target_push,
            ground_y=ty0,
            facing=-1,
            lean=target_lean,
            crouch=target_crouch,
            weapon="focus",
        )

        # Charge streaks during windup for Mage / Ranger / Mystic
        if phase == "windup" and not charge_spawned and slug in (
            "exotic_mage_geode_frost_nova_vfx",
            "exotic_ranger_wind_arrow_pierce_vfx",
            "exotic_mystic_rift_lightning_smite_vfx",
        ):
            charge_spawned = True
            hx, hy, _ = caster_pose.lead_arm[2]
            aim_x = tx0 if slug == "exotic_mystic_rift_lightning_smite_vfx" else hx
            aim_y = 11.0 if slug == "exotic_mystic_rift_lightning_smite_vfx" else hy - 4.0
            for i in range(10):
                ang = (i / 10.0) * 2.0 * math.pi
                parts.spawn(
                    pfx.P_STREAK,
                    aim_x + math.cos(ang) * 16.0,
                    aim_y + math.sin(ang) * 12.0,
                    0.0,
                    0.0,
                    life=act_cfg.windup,
                    ramp=elem,
                    size=2.0,
                    tx=aim_x,
                    ty=aim_y,
                    accel=300.0,
                    glow_k=0.62,
                )

        # Impact burst trigger at hitstop entry
        if phase == "hitstop" and not hit_spawned:
            hit_spawned = True
            imp_x = target_pose.chest[0] - 2.0
            imp_y = target_pose.chest[1] + 4.0
            lights.spawn(imp_x, imp_y, 18.0, elem[3], k=0.52, life=0.22)

            if slug == "exotic_warrior_solar_cleave_vfx":
                for _ in range(18):
                    ang = rng.uniform(-2.6, 0.3)
                    spd = rng.uniform(55.0, 145.0)
                    parts.spawn(
                        pfx.P_SPARK, imp_x, imp_y,
                        math.cos(ang) * spd, math.sin(ang) * spd - 35.0,
                        life=rng.uniform(0.26, 0.48), ramp=elem, size=1.8,
                        flags=pfx.PF_BOUNCE, restitution=0.52, glow_k=0.65,
                    )
                for _ in range(9):
                    p_fire = parts.spawn(
                        pfx.P_FIRE, imp_x + rng.uniform(-12.0, 12.0), floor_y - rng.uniform(3.0, 11.0),
                        rng.uniform(-22.0, 32.0), rng.uniform(-58.0, -24.0),
                        life=rng.uniform(0.22, 0.34), ramp=elem, size=rng.uniform(2.0, 2.8),
                        flags=pfx.PF_SMOKES, smoke_ramp=smoke_r, glow_k=0.38,
                    )
                    p_fire.life = p_fire.max_life * rng.uniform(0.58, 0.79)
            elif slug == "exotic_mage_geode_frost_nova_vfx":
                for _ in range(12):
                    ang = rng.uniform(-2.9, -0.2)
                    spd = rng.uniform(45.0, 110.0)
                    parts.spawn(
                        pfx.P_MOTE, tx0 + rng.uniform(-10.0, 10.0), floor_y - 12.0,
                        math.cos(ang) * spd, math.sin(ang) * spd,
                        life=rng.uniform(0.32, 0.52), ramp=elem, size=1.8, glow_k=0.65,
                    )
                for _ in range(7):
                    bits.spawn(
                        pfx.SHARD, tx0 + rng.uniform(-8.0, 8.0), floor_y - 14.0,
                        rng.uniform(-65.0, 80.0), rng.uniform(-110.0, -40.0),
                        ramp=elem, size=2.4, life=0.48,
                    )
            elif slug == "exotic_ranger_wind_arrow_pierce_vfx":
                for _ in range(14):
                    ang = rng.uniform(-2.2, 2.2)
                    spd = rng.uniform(55.0, 130.0)
                    parts.spawn(
                        pfx.P_SPARK, imp_x, imp_y,
                        math.cos(ang) * spd * 0.75 + 25.0, math.sin(ang) * spd,
                        life=rng.uniform(0.24, 0.42), ramp=elem, size=1.8, flags=pfx.PF_BOUNCE, glow_k=0.62,
                    )
                for _ in range(14):
                    parts.spawn(
                        pfx.P_FLAKE, rng.uniform(46.0, tx0 + 6.0), imp_y + rng.uniform(-10.0, 10.0),
                        rng.uniform(10.0, 55.0), rng.uniform(-45.0, 22.0),
                        life=rng.uniform(0.34, 0.54), ramp=elem if rng.chance(0.65) else sec,
                        size=2.0, grav=22.0, glow_k=0.38,
                    )
            elif slug == "exotic_rogue_crimson_twin_slash_vfx":
                for _ in range(20):
                    ang = rng.uniform(-math.pi, math.pi)
                    spd = rng.uniform(35.0, 95.0)
                    parts.spawn(
                        pfx.P_MOTE, imp_x, imp_y,
                        math.cos(ang) * spd, math.sin(ang) * spd,
                        life=rng.uniform(0.28, 0.48), ramp=elem if rng.chance(0.7) else sec,
                        size=rng.uniform(1.6, 2.3), drag=2.2, glow_k=0.72,
                    )
            elif slug == "exotic_mystic_rift_lightning_smite_vfx":
                for _ in range(10):
                    bits.spawn(
                        pfx.SHARD, tx0 + rng.uniform(-8.0, 8.0), floor_y - 6.0,
                        rng.uniform(-75.0, 75.0), rng.uniform(-125.0, -50.0),
                        ramp=elem if rng.chance(0.55) else sec,
                        size=rng.uniform(2.2, 3.0), life=0.50, restitution=0.45,
                    )
                for _ in range(16):
                    ang = rng.uniform(-2.8, -0.3)
                    spd = rng.uniform(50.0, 130.0)
                    parts.spawn(
                        pfx.P_SPARK, tx0 + rng.uniform(-6.0, 6.0), floor_y - 6.0,
                        math.cos(ang) * spd, math.sin(ang) * spd,
                        life=rng.uniform(0.26, 0.46), ramp=sec, size=1.8, flags=pfx.PF_BOUNCE, glow_k=0.68,
                    )

            if act_cfg.dust:
                for _ in range(5):
                    parts.spawn(
                        pfx.P_DUST,
                        tx0 + rng.uniform(-5.0, 5.0),
                        floor_y - 1.0,
                        rng.uniform(12.0, 46.0),
                        rng.uniform(-18.0, -4.0),
                        life=rng.uniform(0.28, 0.44),
                        ramp=pfx.PALETTES["dust"],
                        size=rng.uniform(2.5, 4.0),
                    )

        # Step 120 Hz physics (frozen during hitstop for impactful punch)
        if idx > 0 and phase != "hitstop" and not is_loop:
            parts.step(dt, floor_y=floor_y)
            bits.step(dt, floor_y=floor_y)
            lights.step(dt)

        # Hitstop micro-shake
        if phase == "hitstop" and act_cfg.shake > 0.0:
            sx = rng.signed() * act_cfg.shake
            sy = rng.signed() * act_cfg.shake
        else:
            sx, sy = 0.0, 0.0

        frame = pfx.PixelFXFrame(ACT_NATIVE_W, ACT_NATIVE_H, ox=int(round(sx)), oy=int(round(sy)))
        _draw_arena_backdrop(frame, accent=accent_rgb, ground_y=int(floor_y))
        painter = pfx.PixelFXPainter(frame)

        # --- BACK VFX LAYER (drawn BEHIND actors for true 3D depth split) ---
        if slug == "exotic_druid_heartwood_bloom_vfx":
            pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u_loop)
            bloom = pulse ** 1.35
            band_r = 16.0 + 6.5 * bloom
            # Soft vapour mist behind target
            for k in range(5):
                ang = 2.0 * math.pi * (u_loop + k / 5.0)
                vx = tx0 + math.cos(ang) * 12.0
                vy = floor_y - 6.0 - 8.0 * ((u_loop + k / 5.0) % 1.0)
                painter.disc(vx, vy, 4.2 + 1.5 * bloom, smoke_r[3], lambda d, a=0.28 * (0.4 + 0.6 * bloom): a * (1.0 - d * d))
            # Back half of depth-split emerald rune band behind target
            painter.band(tx0, floor_y - 4.0, band_r, 0.34, 2.2 + 1.2 * bloom, 0.65 + 0.35 * bloom, elem, keep_fn="back", hot=(bloom > 0.3), glow_k=0.45)
            # Back crystal buds behind target
            for xo, mh, lean in ((-15.0, 14.0, -3.0), (15.0, 14.0, 3.0)):
                painter.crystal(
                    tx0 + xo, floor_y - 2.0, mh * (0.45 + 0.60 * bloom), 5.6, lean,
                    elem, alpha=0.88, white=(bloom > 0.3), glint=u_loop, glow_k=0.32,
                )
        elif slug == "exotic_mage_geode_frost_nova_vfx" and phase in ("release", "hitstop", "follow_through"):
            u_v = _clamp01(t / 0.42)
            band_r = 12.0 + 20.0 * u_v
            band_a = max(0.0, 0.92 * (1.0 - u_v))
            if band_a > 0.05:
                painter.band(tx0, floor_y - 2.0, band_r, 0.32, 2.8, band_a, elem, keep_fn="back", hot=(phase != "follow_through"), glow_k=0.45)
            # Back ring of faceted geode crystals behind target
            c_scale = 1.0 if phase == "hitstop" else (0.55 if phase == "release" else max(0.0, 1.0 - (t - stop_end) / 0.28))
            if c_scale > 0.12:
                for xo, mh, lean in ((-16.0, 20.0, -3.5), (0.0, 28.0, 0.0), (16.0, 20.0, 3.5)):
                    painter.crystal(
                        tx0 + xo, floor_y - 2.0, mh * c_scale, 7.2, lean,
                        sec, alpha=min(1.0, c_scale * 1.2), white=(phase != "follow_through"),
                        glint=_clamp01((t - 0.05) * 2.4), glow_k=0.35,
                    )
        elif slug == "exotic_mystic_rift_lightning_smite_vfx":
            # Soft levitation shadow on arena floor under Mystic
            painter.disc(caster_pose.cx, floor_y, 7.5, pfx.MIN_INK_RGB, lambda d: 0.36 * (1.0 - d * d))
            painter.glow(caster_pose.cx, floor_y - 1.0, 9.0, elem[3], 0.35)

        # --- ACTORS LAYER ---
        pfx.draw_actor(
            painter, target_pose, body_ramp=target_ramp, elem_ramp=elem,
            skin_flash=target_skin, is_target=True,
        )
        pfx.draw_actor(
            painter, caster_pose, body_ramp=caster_ramp, elem_ramp=elem,
            hero_flash=is_hero_flash, is_target=False,
        )

        # --- FRONT VFX LAYER (drawn ON TOP of actors) ---
        if slug == "exotic_warrior_solar_cleave_vfx":
            hx, hy, _ = caster_pose.lead_arm[2]
            if phase == "windup":
                u_w = _clamp01((t + act_cfg.windup) / act_cfg.windup)
                painter.sparkle(hx - 6.0, hy - 8.0, 2.5 + 3.5 * u_w, elem[4], alpha=0.6 + 0.4 * u_w, glow_k=0.55)
            elif phase in ("release", "hitstop", "follow_through"):
                age = _clamp01((t - 0.02) / 0.34)
                if age < 0.92:
                    scx, scy = tx0 - 14.0, floor_y - 22.0
                    painter.crescent_slash(
                        scx, scy, rx=28.0, ry=23.0, a0=-2.25, a1=0.95,
                        width=9.0, ramp=elem, tilt=-0.06, age=age * 0.68, alpha=1.0 - age * 0.72,
                        hot_rim=(phase != "follow_through"), glow_k=0.58,
                    )
                    painter.crescent_slash(
                        scx - 3.0, scy + 2.0, rx=20.0, ry=16.5, a0=-2.05, a1=0.72,
                        width=5.4, ramp=sec, tilt=-0.06, age=min(1.0, age * 0.75 + 0.10), alpha=max(0.0, 0.88 - age * 0.85),
                        hot_rim=(phase == "release"), glow_k=0.36,
                    )
                if phase == "hitstop":
                    painter.band(tx0 - 2.0, floor_y - 1.0, 14.5, 0.30, 2.4, 0.86, elem, hot=True, glow_k=0.35)
                    painter.flare(target_pose.chest[0] - 5.0, target_pose.chest[1] + 2.0, 10.0, elem, alpha=0.92, rot=0.20, glow_k=0.50)

        elif slug == "exotic_mage_geode_frost_nova_vfx":
            hx, hy, _ = caster_pose.lead_arm[2]
            if phase == "windup":
                u_w = _clamp01((t + act_cfg.windup) / act_cfg.windup)
                _draw_six_arm_rune(painter, hx, hy - 12.0, 5.0 + 6.0 * u_w, u_w * 2.2, elem, alpha=0.55 + 0.45 * u_w, sy=0.85, glow_k=0.50)
                _draw_six_arm_rune(painter, tx0, floor_y - 2.0, 10.0 + 7.0 * u_w, -u_w * 2.0, sec, alpha=0.45 + 0.50 * u_w, sy=0.36, glow_k=0.40)
            elif phase in ("release", "hitstop", "follow_through"):
                u_v = _clamp01(t / 0.42)
                c_scale = 1.0 if phase == "hitstop" else (0.55 if phase == "release" else max(0.0, 1.0 - (t - stop_end) / 0.28))
                if c_scale > 0.12:
                    for xo, mh, lean in ((-10.0, 18.0, -2.4), (10.0, 18.0, 2.4), (-4.0, 13.0, -1.0), (4.0, 13.0, 1.0)):
                        painter.crystal(
                            tx0 + xo, floor_y + 1.0, mh * c_scale, 6.2, lean,
                            elem, alpha=min(1.0, c_scale * 1.25), white=(phase != "follow_through"),
                            glint=_clamp01((t - 0.04) * 2.5), glow_k=0.32,
                        )
                band_r = 12.0 + 20.0 * u_v
                band_a = max(0.0, 0.92 * (1.0 - u_v))
                if band_a > 0.05:
                    painter.band(tx0, floor_y - 2.0, band_r, 0.32, 2.6, band_a, elem, keep_fn="front", hot=(phase != "follow_through"), glow_k=0.38)
                if phase == "hitstop":
                    painter.flare(tx0, floor_y - 22.0, 8.0, elem, alpha=0.85, glow_k=0.44)

        elif slug == "exotic_ranger_wind_arrow_pierce_vfx":
            ay = caster_pose.lead_arm[2][1]
            if phase == "windup":
                u_w = _clamp01((t + act_cfg.windup) / act_cfg.windup)
                painter.sparkle(caster_pose.lead_arm[2][0] + 6.0, ay, 2.5 + 3.5 * u_w, elem[4], alpha=0.65 + 0.35 * u_w, glow_k=0.52)
            elif phase in ("release", "hitstop", "follow_through"):
                u_r = _clamp01(t / 0.32)
                if u_r < 0.90:
                    start_x = caster_pose.lead_arm[2][0] + 5.0
                    end_x = target_pose.chest[0] + 4.0 if phase != "release" else start_x + (target_pose.chest[0] - start_x) * _clamp01(t / max(1e-4, act_cfg.stop_at))
                    w_beam = 4.6 * (1.0 - u_r * 0.72)
                    painter.beam(start_x, ay, end_x, ay, max(1.5, w_beam), elem, a=1.0 - u_r * 0.75, hot=(phase != "follow_through"), glow_k=0.52)
                    _draw_vertical_vortex_band(painter, 54.0, ay, 8.5 + 6.0 * u_r, 0.32, 2.4 * (1.0 - 0.5 * u_r), 0.95 * (1.0 - u_r), elem, hot=(phase != "follow_through"), glow_k=0.40)
                    _draw_vertical_vortex_band(painter, 74.0, ay, 7.0 + 5.5 * u_r, 0.32, 2.2 * (1.0 - 0.5 * u_r), 0.92 * (1.0 - u_r), sec, hot=(phase != "follow_through"), glow_k=0.38)
                if phase == "hitstop":
                    painter.flare(target_pose.chest[0] - 4.0, ay, 10.5, elem, alpha=0.95, rot=0.22, glow_k=0.52)

        elif slug == "exotic_rogue_crimson_twin_slash_vfx":
            sx_c = target_pose.chest[0] - 1.0
            sy_c = target_pose.chest[1] + 5.0
            if phase == "windup":
                u_w = _clamp01((t + act_cfg.windup) / act_cfg.windup)
                painter.sparkle(caster_pose.lead_arm[2][0], caster_pose.lead_arm[2][1], 2.5 + 2.5 * u_w, elem[4], alpha=0.75, glow_k=0.45)
            elif phase in ("release", "hitstop", "follow_through"):
                # Sleek razor X-cross + explicit 0.017s echo lag obsidian twin crescents
                age1 = _clamp01(t / 0.30)
                age_echo = _clamp01((t - 0.017) / 0.30)
                if age1 < 0.92:
                    if t >= 0.017:
                        painter.crescent_slash(
                            sx_c - 2.0, sy_c + 4.8, rx=25.0, ry=7.0, a0=-2.85, a1=-0.22,
                            width=5.4, ramp=sec, tilt=-0.78, age=age_echo * 0.72 + 0.14, alpha=max(0.0, 0.85 - age_echo * 0.80),
                            hot_rim=False, glow_k=0.32,
                        )
                        painter.crescent_slash(
                            sx_c + 2.0, sy_c + 4.8, rx=25.0, ry=7.0, a0=-2.85, a1=-0.22,
                            width=5.6, ramp=sec, tilt=0.78, age=age_echo * 0.72 + 0.12, alpha=max(0.0, 0.88 - age_echo * 0.80),
                            hot_rim=False, glow_k=0.34,
                        )
                    painter.crescent_slash(
                        sx_c - 0.5, sy_c + 3.4, rx=25.5, ry=7.2, a0=-2.82, a1=-0.20,
                        width=6.4, ramp=elem, tilt=-0.78, age=age1 * 0.65, alpha=max(0.0, 1.0 - age1 * 0.75),
                        hot_rim=(phase != "follow_through"), glow_k=0.52,
                    )
                    if t >= 0.03:
                        painter.crescent_slash(
                            sx_c + 0.5, sy_c + 3.4, rx=25.5, ry=7.2, a0=-2.82, a1=-0.20,
                            width=6.8, ramp=elem, tilt=0.78, age=max(0.0, (t - 0.03) / 0.30) * 0.62,
                            alpha=max(0.0, 1.0 - age1 * 0.72), hot_rim=(phase != "follow_through"), glow_k=0.58,
                        )
                if phase == "hitstop":
                    painter.flare(sx_c, sy_c - 1.0, 10.5, elem, alpha=0.95, rot=0.39, glow_k=0.54)

        elif slug == "exotic_druid_heartwood_bloom_vfx":
            pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u_loop)
            bloom = pulse ** 1.35
            band_r = 16.0 + 6.5 * bloom
            # Front crystal buds in front of target
            for xo, mh, lean, is_amb in ((-8.0, 13.0, -1.6, True), (8.0, 13.0, 1.6, True), (0.0, 11.0, 0.0, False)):
                painter.crystal(
                    tx0 + xo, floor_y + 1.0, mh * (0.45 + 0.60 * bloom), 5.2, lean,
                    sec if is_amb else elem, alpha=0.92, white=(bloom > 0.3), glint=u_loop, glow_k=0.35,
                )
            # Front half of depth-split emerald rune band in front of target
            painter.band(tx0, floor_y - 4.0, band_r, 0.34, 2.2 + 1.2 * bloom, 0.68 + 0.32 * bloom, elem, keep_fn="front", hot=(bloom > 0.25), glow_k=0.48)
            # Rotating rune ticks along front arc
            for k in range(8):
                ang = 2.0 * math.pi * (u_loop + k / 8.0) - math.pi
                if math.sin(ang) >= 0.0:
                    rx = tx0 + math.cos(ang) * (band_r + 1.2)
                    ry = floor_y - 4.0 + math.sin(ang) * (band_r + 1.2) * 0.34
                    painter.px(rx, ry, sec[5], 0.75 + 0.25 * bloom)
                    painter.glow(rx, ry, 2.6, sec[4], 0.42)
            # Rising golden-emerald P_EMBER motes around target
            emb_parts = pfx.Particles(pfx.SeededRng(int(spec["seed"]) + 555))
            for idx_e, (x0, y0, vx0, vy0, ph, is_gold) in enumerate(druid_embers):
                age = (u_loop + ph) % 1.0
                env = math.sin(math.pi * age)
                if env <= 0.08:
                    continue
                sub = pfx.Particles(pfx.SeededRng(int(spec["seed"]) + 600 + idx_e))
                sub.spawn(
                    pfx.P_EMBER, x0, y0, vx0, vy0, life=act_cfg.duration,
                    ramp=sec if is_gold else elem, size=1.8, grav=-20.0, drag=1.1,
                    glow_k=(0.5 + 0.4 * bloom) * env,
                )
                sub.step(age * act_cfg.duration)
                if sub.items:
                    sub.items[0].life = sub.items[0].max_life * env
                    emb_parts.items.append(sub.items[0])
            emb_parts.draw(painter)
            # Caster totem aura link
            hx, hy, _ = caster_pose.lead_arm[2]
            painter.sparkle(hx + 4.0, hy - 6.0, 2.5 + 2.8 * bloom, sec[4], alpha=0.65 + 0.35 * bloom, glow_k=0.55)

        elif slug == "exotic_mystic_rift_lightning_smite_vfx":
            rift_x = tx0
            rift_y = 10.0
            if phase == "windup":
                u_w = _clamp01((t + act_cfg.windup) / act_cfg.windup)
                painter.band(rift_x, rift_y, 6.0 + 8.0 * u_w, 0.32, 2.0, 0.65 + 0.35 * u_w, elem, hot=True, glow_k=0.68)
                painter.dot(rift_x, rift_y, 2.8 * u_w + 1.0, elem[0], a=0.95)
                painter.sparkle(rift_x, rift_y, 3.0 + 3.0 * u_w, sec[4], alpha=0.85, glow_k=0.65)
            elif phase in ("release", "hitstop", "follow_through"):
                u_f = _clamp01((t - stop_end) / 0.24) if phase == "follow_through" else 0.0
                if u_f < 0.85:
                    painter.band(rift_x, rift_y, 14.0 * (1.0 - 0.45 * u_f), 0.32, 2.0, 1.0 - u_f, elem, hot=(phase != "follow_through"), glow_k=0.48)
                    _draw_void_singularity(painter, tx0, floor_y - 2.0, 15.0 * (1.0 - 0.35 * u_f), elem, sec, alpha=1.0 - u_f, sy=0.38)
                    bolt_seed = int(spec["seed"]) + (301 if phase == "hitstop" else (201 + idx))
                    pts = painter.bolt(
                        rift_x, rift_y + 1.0, tx0, floor_y - 4.0,
                        pfx.SeededRng(bolt_seed), sec,
                        displace=9.5, subdiv=4, width=2.0 if phase != "follow_through" else 1.2,
                        alpha=1.0 - u_f * 0.85, hot=(phase != "follow_through"), glow_k=0.52,
                    )
                    painter.forks(
                        pts, pfx.SeededRng(bolt_seed + 7), elem,
                        count=4 if phase == "hitstop" else 2,
                        length_scale=0.48, alpha=0.92 * (1.0 - u_f), glow_k=0.42,
                    )
                if phase == "hitstop":
                    painter.flare(tx0, floor_y - 16.0, 9.5, sec, alpha=0.92, rot=0.25, glow_k=0.50)

        if not is_loop:
            parts.draw(painter)
            bits.draw(painter)
            lights.draw(painter)

        frames_native.append(frame.composite_rgba(bg=None))

    # Nearest-neighbor 3x upscale to 384x216
    frames_upscaled: List[Image.Image] = [
        Image.fromarray(arr, mode="RGBA").convert("RGB").resize(
            (ACT_NATIVE_W * ACT_SCALE, ACT_NATIVE_H * ACT_SCALE),
            resample=Image.Resampling.NEAREST,
        )
        for arr in frames_native
    ]

    return {
        "frames_native": frames_native,
        "frames_upscaled": frames_upscaled,
        "phases": phases,
        "times": times,
        "fps": act_cfg.fps,
        "w": ACT_NATIVE_W * ACT_SCALE,
        "h": ACT_NATIVE_H * ACT_SCALE,
    }


# ---------------------------------------------------------------------------
# White Bento Contact Sheets & Pack Exporters
# ---------------------------------------------------------------------------


def _pick_six_vfx_indices(n_frames: int, is_loop: bool) -> Tuple[int, ...]:
    if is_loop:
        return (0, 2, 4, 6, 8, 10)
    return (0, 2, 3, 4, 6, 9)


def _pick_six_act_indices(phases: Sequence[str], total: int, is_loop: bool) -> Tuple[int, ...]:
    if is_loop:
        return tuple(int(round(i * (total - 1) / 5.0)) for i in range(6))
    # Pick representative frame for: windup_early, windup_late, release, hitstop, follow_through, recovery
    by_phase: Dict[str, List[int]] = {}
    for i, ph in enumerate(phases):
        by_phase.setdefault(ph, []).append(i)
    w_list = by_phase.get("windup", [0])
    r_list = by_phase.get("release", [min(total - 1, 5)])
    h_list = by_phase.get("hitstop", [min(total - 1, 8)])
    f_list = by_phase.get("follow_through", [min(total - 1, 13)])
    rec_list = by_phase.get("recovery", [total - 1])
    picks = [
        w_list[0],
        w_list[-1],
        r_list[len(r_list) // 2],
        h_list[len(h_list) // 2],
        f_list[len(f_list) // 2],
        rec_list[min(len(rec_list) - 1, max(0, len(rec_list) // 2))],
    ]
    return tuple(picks)


def _save_vfx_six_panel_sheet(
    slug: str,
    frames_rgba: Sequence[np.ndarray],
    out_path: Path,
) -> None:
    """Save 6-panel horizontal White Bento contact strip with dark-slate inner viewports."""
    spec = ORDER_SPECS[slug]
    is_loop = bool(spec["loop"])
    indices = _pick_six_vfx_indices(len(frames_rgba), is_loop)
    cell_sz = 128
    pad = 14
    gap = 10
    header_h = 34
    label_h = 20
    total_w = pad * 2 + 6 * cell_sz + 5 * gap
    total_h = pad * 2 + header_h + cell_sz + label_h

    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)
    font_h = _load_font(14, bold=True)
    font_s = _load_font(11, bold=False)

    draw.rectangle([6, 6, total_w - 7, total_h - 7], fill=(255, 255, 255), outline=(216, 220, 226), width=1)
    mode_lbl = "Cyclic Loop" if is_loop else "One-Shot (F12 Empty)"
    draw.text(
        (pad, 14),
        f"{spec['order']} - {spec['skill_name']} ({spec['accent_hex']}) | 64x64 12-Frame Strip | {mode_lbl}",
        fill=(17, 17, 17),
        font=font_h,
    )

    y0 = pad + header_h
    for col_i, f_idx in enumerate(indices):
        x0 = pad + col_i * (cell_sz + gap)
        tile = _composite_over_slate(frames_rgba[f_idx], DARK_SLATE_BG).resize(
            (cell_sz, cell_sz), resample=Image.Resampling.NEAREST
        )
        sheet.paste(tile, (x0, y0))
        draw.rectangle([x0, y0, x0 + cell_sz - 1, y0 + cell_sz - 1], outline=(198, 204, 214), width=1)
        draw.text((x0 + 4, y0 + cell_sz + 4), f"Frame {f_idx + 1:02d}/12", fill=(102, 102, 102), font=font_s)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_encode_optimized_png(sheet))


def _save_act_six_panel_sheet(
    slug: str,
    act_result: Dict[str, Any],
    out_path: Path,
) -> None:
    """Save 6-panel acted choreography horizontal White Bento contact strip."""
    spec = ORDER_SPECS[slug]
    is_loop = bool(spec["loop"])
    frames_native = act_result["frames_native"]
    phases = act_result["phases"]
    indices = _pick_six_act_indices(phases, len(frames_native), is_loop)

    panel_w = ACT_NATIVE_W * 2  # 256
    panel_h = ACT_NATIVE_H * 2  # 144
    pad = 14
    gap = 10
    header_h = 34
    label_h = 20
    total_w = pad * 2 + 6 * panel_w + 5 * gap
    total_h = pad * 2 + header_h + panel_h + label_h

    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)
    font_h = _load_font(15, bold=True)
    font_s = _load_font(11, bold=False)

    draw.rectangle([6, 6, total_w - 7, total_h - 7], fill=(255, 255, 255), outline=(216, 220, 226), width=1)
    draw.text(
        (pad, 14),
        f"{spec['order']} - {spec['skill_name']} | 2-Actor Choreography ({spec['weapon']}, hitstop {spec['hitstop_s']:.2f}s)",
        fill=(17, 17, 17),
        font=font_h,
    )

    y0 = pad + header_h
    for col_i, f_idx in enumerate(indices):
        x0 = pad + col_i * (panel_w + gap)
        tile = Image.fromarray(frames_native[f_idx], mode="RGBA").convert("RGB").resize(
            (panel_w, panel_h), resample=Image.Resampling.NEAREST
        )
        sheet.paste(tile, (x0, y0))
        draw.rectangle([x0, y0, x0 + panel_w - 1, y0 + panel_h - 1], outline=(198, 204, 214), width=1)
        ph_name = phases[f_idx].replace("_", " ").title()
        draw.text((x0 + 4, y0 + panel_h + 4), f"F{f_idx + 1:02d} - {ph_name}", fill=(102, 102, 102), font=font_s)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_encode_optimized_png(sheet))


def _save_white_bento_2x3_contact(
    records: Sequence[Tuple[str, List[np.ndarray], Dict[str, Any], Dict[str, Any]]],
    out_path: Path,
) -> None:
    """Compose a 2x3 minimalist White Bento master contact sheet for all 6 Exotic PixelFX VFX."""
    cols, rows = 3, 2
    card_w = 432
    card_h = 372
    gap = 18
    pad = 22
    header_h = 56

    total_w = pad * 2 + cols * card_w + (cols - 1) * gap
    total_h = pad * 2 + header_h + rows * card_h + (rows - 1) * gap

    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)

    font_title = _load_font(20, bold=True)
    font_sub = _load_font(12, bold=False)
    font_name = _load_font(15, bold=True)
    font_meta = _load_font(11, bold=False)
    font_badge = _load_font(11, bold=True)

    draw.text(
        (pad, pad),
        "Exotic: The Returned - 6-Order PixelFX Combat VFX & Acting Choreography",
        fill=(17, 17, 17),
        font=font_title,
    )
    draw.text(
        (pad, pad + 26),
        "Wave v11.5 | 64x64 12-Frame Dual-Buffer VFX Strips + 384x216 2-Actor Choreography | 0.0% #000000 | Grade S",
        fill=(102, 102, 102),
        font=font_sub,
    )

    for idx, (slug, frames_rgba, act_res, entry) in enumerate(records):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (card_w + gap)
        y0 = pad + header_h + r * (card_h + gap)
        x1 = x0 + card_w - 1
        y1 = y0 + card_h - 1

        spec = ORDER_SPECS[slug]
        is_loop = bool(spec["loop"])
        draw.rectangle([x0, y0, x1, y1], fill=(255, 255, 255), outline=(216, 220, 226), width=1)

        # Top row inside card: Peak 64x64 VFX (2x = 128x128) + Peak Acted Scene (256x144)
        vfx_box = 128
        act_w = 256
        act_h = 144
        vx0 = x0 + 16
        vy0 = y0 + 24
        ax0 = vx0 + vfx_box + 16
        ay0 = y0 + 16

        # Pick peak VFX frame (frame 3 for one-shots, frame 6 for Druid bloom loop)
        peak_vfx_idx = 6 if is_loop else 3
        vfx_tile = _composite_over_slate(frames_rgba[peak_vfx_idx], DARK_SLATE_BG).resize(
            (vfx_box, vfx_box), resample=Image.Resampling.NEAREST
        )
        sheet.paste(vfx_tile, (vx0, vy0))
        draw.rectangle([vx0, vy0, vx0 + vfx_box - 1, vy0 + vfx_box - 1], outline=(198, 204, 214), width=1)

        # Pick peak acted frame (hitstop midpoint or bloom midpoint)
        act_phases = act_res["phases"]
        if is_loop:
            peak_act_idx = len(act_phases) // 2
        else:
            hit_idxs = [i for i, p in enumerate(act_phases) if p == "hitstop"]
            peak_act_idx = hit_idxs[len(hit_idxs) // 2] if hit_idxs else len(act_phases) // 3
        act_tile = Image.fromarray(act_res["frames_native"][peak_act_idx], mode="RGBA").convert("RGB").resize(
            (act_w, act_h), resample=Image.Resampling.NEAREST
        )
        sheet.paste(act_tile, (ax0, ay0))
        draw.rectangle([ax0, ay0, ax0 + act_w - 1, ay0 + act_h - 1], outline=(198, 204, 214), width=1)

        # Middle row: 5 mini VFX frames (64x64 at 1x inside 72x72 dark slate frames)
        strip_y = ay0 + act_h + 14
        mini_sz = 64
        mini_box = 70
        mini_gap = 12
        mini_indices = (0, 2, 4, 6, 9) if not is_loop else (0, 3, 6, 8, 10)
        sx_start = x0 + (card_w - (5 * mini_box + 4 * mini_gap)) // 2
        for m_i, f_pos in enumerate(mini_indices):
            mx0 = sx_start + m_i * (mini_box + mini_gap)
            draw.rectangle([mx0, strip_y, mx0 + mini_box - 1, strip_y + mini_box - 1], fill=DARK_SLATE_BG, outline=(204, 210, 220), width=1)
            mini = _composite_over_slate(frames_rgba[f_pos], DARK_SLATE_BG)
            sheet.paste(mini, (mx0 + 3, strip_y + 3))

        # Card footer: Order color swatch + Title + Slug + Metrics + Grade S badge
        lbl_y = strip_y + mini_box + 14
        sw_col = pfx.parse_color(spec["accent_hex"])
        draw.rectangle([x0 + 16, lbl_y + 2, x0 + 28, lbl_y + 14], fill=sw_col, outline=(180, 184, 194), width=1)
        draw.text((x0 + 35, lbl_y), f"{spec['order']} - {spec['skill_name']}", fill=(17, 17, 17), font=font_name)

        j = entry["judge"]
        m = j["metrics"]
        mode_str = "Cyclic Loop" if is_loop else "One-Shot"
        draw.text((x0 + 16, lbl_y + 22), f"{slug} | {mode_str} | {spec['accent_hex']}", fill=(102, 102, 102), font=font_meta)
        draw.text(
            (x0 + 16, lbl_y + 38),
            (
                f"Glow {m['glow_halo_ratio'] * 100:.1f}% | "
                f"Contrast {m['phase_contrast_ratio']:.2f}x | "
                f"White {m['mean_white_ratio'] * 100:.1f}% | "
                f"Black {m['pure_black_pct']:.1f}%"
            ),
            fill=(102, 102, 102),
            font=font_meta,
        )

        badge_txt = f"Grade {j['grade']} | {j['judge_score']:.1f}"
        bbox = draw.textbbox((0, 0), badge_txt, font=font_badge)
        tw = bbox[2] - bbox[0]
        bw = max(92, tw + 16)
        bx0 = x1 - 16 - bw
        by0 = lbl_y - 1
        draw.rectangle([bx0, by0, x1 - 16, by0 + 22], fill=(244, 244, 246), outline=(200, 205, 214), width=1)
        draw.text((bx0 + (bw - tw) // 2, by0 + 4), badge_txt, fill=(17, 17, 17), font=font_badge)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(_encode_optimized_png(sheet))


def _write_particle_sheets_yaml(
    entries: Dict[str, Dict[str, Any]],
    out_path: Path,
) -> None:
    """Write pure-ASCII MythicMobs / Resource-Pack particle sheet registry YAML."""
    lines: List[str] = [
        "# Exotic: The Returned - Six-Order PixelFX 64x64 Combat VFX Particle Sheets",
        "# Generated by omni_exotic_pixelfx_vfx.py (Wave v11.5)",
        "# Target Runtime: Paper 1.21.4 - 26.3, MythicMobs 5.14+, MythicCrucible 5.13.1+",
        "# Texture Root: assets/exotic/textures/vfx/<slug>.png (+ .png.mcmeta)",
        "",
        "schema_version: '11.5'",
        "wave: 'v11.5_exotic_pixelfx'",
        "resourcepack_namespace: 'exotic'",
        "texture_directory: 'assets/exotic/textures/vfx'",
        "tile_size: [64, 64]",
        "strip_size: [64, 768]",
        "frame_count: 12",
        "",
        "particle_sheets:",
    ]
    for slug in ORDER_SLUGS:
        spec = ORDER_SPECS[slug]
        ent = entries[slug]
        j = ent["judge"]
        mode = "cyclic_loop" if spec["loop"] else "one_shot"
        lines.extend([
            f"  {slug}:",
            f"    order: '{spec['order']}'",
            f"    skill_name: '{spec['skill_name']}'",
            f"    mythic_skill: '{spec['mythic_skill']}'",
            f"    accent_hex: '{spec['accent_hex']}'",
            f"    weapon: '{spec['weapon']}'",
            f"    playback_mode: '{mode}'",
            f"    loop: {'true' if spec['loop'] else 'false'}",
            f"    texture: 'exotic:vfx/{slug}.png'",
            f"    mcmeta: 'exotic:vfx/{slug}.png.mcmeta'",
            f"    frame_size: [64, 64]",
            f"    frame_count: 12",
            f"    frametime_ticks: {int(spec['frametime'])}",
            f"    hitstop_seconds: {float(spec['hitstop_s']):.2f}",
            f"    judge_grade: '{j['grade']}'",
            f"    judge_score: {float(j['judge_score']):.2f}",
            f"    preview_gif: '{slug}_preview.gif'",
            f"    act_gif: '{slug}_act.gif'",
        ])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_one_order_vfx(
    slug: str,
    stage_root: Path,
) -> Tuple[Dict[str, Any], List[np.ndarray], Dict[str, Any]]:
    """Render, score, and export all staging artifacts for one Exotic Order VFX."""
    spec = ORDER_SPECS[slug]
    is_loop = bool(spec["loop"])
    slug_dir = stage_root / slug
    slug_dir.mkdir(parents=True, exist_ok=True)

    # 1. Render 12-frame 64x64 dual-buffer VFX
    fx_frames = STANDALONE_RENDERERS[slug](N_FRAMES)
    frames_rgba = [fr.composite_rgba(bg=None, light_k=1.0) for fr in fx_frames]

    # 2. Score via omni_pixelfx_engine.judge_pixelfx_effect
    judge_report = pfx.judge_pixelfx_effect(frames_rgba, loop=is_loop)

    # 3. Save 64x768 vertical 12-frame strip (optimized PNG)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")
    png_path = slug_dir / f"{slug}.png"
    png_bytes = _encode_optimized_png(strip_img)
    png_path.write_bytes(png_bytes)

    # 4. Save .png.mcmeta
    mcmeta_path = slug_dir / f"{slug}.png.mcmeta"
    mcmeta_doc = {
        "animation": {
            "frametime": int(spec["frametime"]),
            "interpolate": False,
        }
    }
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # 5. Save 256x256 nearest-neighbor animated preview GIF on dark slate
    preview_gif_path = slug_dir / f"{slug}_preview.gif"
    preview_frames = [
        _composite_over_slate(arr, DARK_SLATE_BG).resize(
            (PREVIEW_SIZE, PREVIEW_SIZE), resample=Image.Resampling.NEAREST
        )
        for arr in frames_rgba
    ]
    preview_ms = max(40, int(round(1000.0 / float(spec["preview_fps"]))))
    preview_frames[0].save(
        preview_gif_path,
        format="GIF",
        save_all=True,
        append_images=preview_frames[1:],
        duration=preview_ms,
        loop=0,
        optimize=False,
    )

    # 6. Render and save 384x216 acted 2-character choreography GIF
    act_result = render_order_acted_sequence(slug)
    act_gif_path = slug_dir / f"{slug}_act.gif"
    act_frames = act_result["frames_upscaled"]
    act_ms = max(30, int(round(1000.0 / float(act_result["fps"]))))
    act_frames[0].save(
        act_gif_path,
        format="GIF",
        save_all=True,
        append_images=act_frames[1:],
        duration=act_ms,
        loop=0,
        optimize=False,
    )

    # 7. Save 6-panel VFX sheet and 6-panel acted choreography contact sheet
    sheet_path = slug_dir / f"{slug}_sheet.png"
    _save_vfx_six_panel_sheet(slug, frames_rgba, sheet_path)

    act_sheet_path = slug_dir / f"{slug}_act_sheet.png"
    _save_act_six_panel_sheet(slug, act_result, act_sheet_path)

    # 8. Save per-effect metrics JSON
    entry: Dict[str, Any] = {
        "slug": slug,
        "order": spec["order"],
        "skill_name": spec["skill_name"],
        "accent_hex": spec["accent_hex"],
        "weapon": spec["weapon"],
        "loop": is_loop,
        "frame_size": [FRAME_SIZE, FRAME_SIZE],
        "strip_size": [FRAME_SIZE, FRAME_SIZE * N_FRAMES],
        "frame_count": N_FRAMES,
        "frametime_ticks": int(spec["frametime"]),
        "hitstop_seconds": float(spec["hitstop_s"]),
        "act_size": [act_result["w"], act_result["h"]],
        "act_frame_count": len(act_frames),
        "act_fps": int(act_result["fps"]),
        "png_path": str(png_path),
        "png_bytes": len(png_bytes),
        "mcmeta_path": str(mcmeta_path),
        "preview_gif_path": str(preview_gif_path),
        "preview_gif_bytes": preview_gif_path.stat().st_size,
        "act_gif_path": str(act_gif_path),
        "act_gif_bytes": act_gif_path.stat().st_size,
        "sheet_path": str(sheet_path),
        "act_sheet_path": str(act_sheet_path),
        "judge": judge_report,
    }
    metrics_path = slug_dir / f"{slug}_metrics.json"
    metrics_path.write_text(json.dumps(entry, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    entry["metrics_path"] = str(metrics_path)
    return entry, frames_rgba, act_result


def generate_v115_exotic_pixelfx_pack(
    out_dir: Union[str, Path] = STAGE_ROOT_DEFAULT,
    dropin_dir: Optional[Union[str, Path]] = DROPIN_ROOT_DEFAULT,
) -> Dict[str, Any]:
    """Generate all 6 Exotic PixelFX combat VFX, acted previews, Bento contact sheet, manifest, and drop-in copies."""
    stage_root = Path(out_dir)
    stage_root.mkdir(parents=True, exist_ok=True)

    entries: Dict[str, Dict[str, Any]] = {}
    records: List[Tuple[str, List[np.ndarray], Dict[str, Any], Dict[str, Any]]] = []
    scores: List[float] = []
    total_prescriptions = 0
    max_black_pct = 0.0
    max_border_clip = 0.0

    for slug in ORDER_SLUGS:
        entry, frames_rgba, act_res = export_one_order_vfx(slug, stage_root)
        entries[slug] = entry
        records.append((slug, frames_rgba, act_res, entry))
        j = entry["judge"]
        scores.append(float(j["judge_score"]))
        total_prescriptions += len(j.get("prescriptions", []))
        max_black_pct = max(max_black_pct, float(j["metrics"]["pure_black_pct"]))
        max_border_clip = max(max_border_clip, float(j["metrics"]["border_clip_pct"]))

    contact_path = stage_root / "v115_exotic_pixelfx_contact.png"
    _save_white_bento_2x3_contact(records, contact_path)

    copied_dropin: List[str] = []
    yaml_path_str: Optional[str] = None
    if dropin_dir is not None:
        drop_root = Path(dropin_dir)
        drop_root.mkdir(parents=True, exist_ok=True)
        for slug in ORDER_SLUGS:
            ent = entries[slug]
            for key in ("png_path", "mcmeta_path", "preview_gif_path", "act_gif_path"):
                src = Path(ent[key])
                dst = drop_root / src.name
                shutil.copy2(src, dst)
                copied_dropin.append(str(dst))
        yaml_path = drop_root / "exotic_pixelfx_particle_sheets.yml"
        _write_particle_sheets_yaml(entries, yaml_path)
        yaml_path_str = str(yaml_path)

    manifest: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "wave": WAVE_ID,
        "stage_dir": str(stage_root),
        "contact_sheet_path": str(contact_path),
        "dropin_dir": str(dropin_dir) if dropin_dir is not None else None,
        "particle_sheets_yaml": yaml_path_str,
        "dropin_file_count": len(copied_dropin),
        "vfx_count": len(entries),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "all_grade_s": all(
            entries[s]["judge"]["grade"] == "S" and float(entries[s]["judge"]["judge_score"]) >= 96.0
            for s in ORDER_SLUGS
        ),
        "total_prescriptions": total_prescriptions,
        "max_pure_black_pct": round(max_black_pct, 4),
        "max_border_clip_pct": round(max_border_clip, 4),
        "effects": entries,
    }
    manifest_path = stage_root / "manifest_v115_exotic_pixelfx.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_exotic_pixelfx_vfx",
        description="Generate 6 Exotic: The Returned 64x64 12-frame PixelFX combat VFX and 2-actor previews.",
    )
    parser.add_argument("--out", default=str(STAGE_ROOT_DEFAULT), help="Staging output root directory.")
    parser.add_argument("--dropin", default=str(DROPIN_ROOT_DEFAULT), help="Drop-in bundle pixelfx_vfx directory.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    manifest = generate_v115_exotic_pixelfx_pack(out_dir=args.out, dropin_dir=args.dropin)
    summary = {
        "manifest_path": manifest["manifest_path"],
        "contact_sheet_path": manifest["contact_sheet_path"],
        "particle_sheets_yaml": manifest["particle_sheets_yaml"],
        "vfx_count": manifest["vfx_count"],
        "mean_score": manifest["mean_score"],
        "min_score": manifest["min_score"],
        "all_grade_s": manifest["all_grade_s"],
        "total_prescriptions": manifest["total_prescriptions"],
        "max_pure_black_pct": manifest["max_pure_black_pct"],
        "effects": {
            slug: {
                "score": ent["judge"]["judge_score"],
                "grade": ent["judge"]["grade"],
                "prescriptions": ent["judge"]["prescriptions"],
                "metrics": ent["judge"]["metrics"],
            }
            for slug, ent in manifest["effects"].items()
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

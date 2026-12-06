#!/usr/bin/env python3
"""Wave v13.0 Vanilla 16x Block-Scale Reference Proofs & All-87 Master Visual Grids.

Renders honest Vanilla 16x Block-Scale Reference Sheets showing representative
Bosses, Weapons, Pets/Mounts, Scenes, Props, and Kill Effects standing on real
16x16 Minecraft Cobblestone, Stone-Brick, and Oak-Plank ground blocks beside a
true 16x32 vanilla Steve silhouette under clean standard directional skylight
with zero bloom. Also builds the compact All-87 f01 master grid (77 studio_v50
+ 10 v64_voxel_bevel) and the 5-model zoom comparison sheet.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FACTORY_DIR = Path(__file__).resolve().parent
if str(FACTORY_DIR) not in sys.path:
    sys.path.insert(0, str(FACTORY_DIR))

import omni_bb_renderer as obr  # noqa: E402


BBB_MEDIA_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media"
)
STUDIO_V50_ROOT = BBB_MEDIA_ROOT / "studio_v50"
V64_VOXEL_ROOT = BBB_MEDIA_ROOT / "training_history" / "v64_voxel_bevel"
VANILLA_OUT_DIR = BBB_MEDIA_ROOT / "vanilla_scale_v13"
REVIEWS_DIR = Path("/root/omnisamp/rnd_lab/reviews")
MC_TEX_DIR = Path("/root/omnisamp/rnd_lab/05_cinema_3d/mc_textures")

FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

CATEGORY_SPECS: List[Tuple[str, str, str, Tuple[int, int, int], List[str]]] = [
    (
        "bosses",
        "Bosses",
        "board_01_bosses.png",
        (185, 45, 58),
        [
            "infernal_elder_dragon",
            "crimson_phoenix_boss",
            "abyssal_sovereign_boss",
            "valkyrie_celestial_paladin_boss",
        ],
    ),
    (
        "weapons",
        "Weapons",
        "board_02_weapons.png",
        (196, 112, 24),
        [
            "exotic_warrior_solar_greatsword_3d",
            "exotic_ranger_wind_longbow_3d",
            "exotic_mage_astral_staff_3d",
            "astrum_chronos_scythe_3d",
        ],
    ),
    (
        "pets_mounts_cosmetics",
        "Pets and Mounts",
        "board_03_pets_mounts.png",
        (36, 134, 92),
        [
            "stormwing_griffin_mount",
            "runebound_war_stag_mount",
            "nine_tail_kitsune_pet",
            "dwarven_runeforge_golem_mount",
        ],
    ),
    (
        "scenes_dioramas",
        "Scenes",
        "board_04_scenes.png",
        (46, 102, 186),
        [
            "ancient_class_awakening_portal_scene",
            "emberforge_blacksmith_scene",
            "sakura_lantern_tavern_scene",
            "primordial_blue_geode_sanctuary_scene",
        ],
    ),
    (
        "furniture_crops_fishing",
        "Props",
        "board_05_props.png",
        (122, 86, 52),
        [
            "royal_dragon_throne",
            "scourge_siege_catapult_prop",
            "arcanist_spell_table",
            "mimic_treasure_chest",
        ],
    ),
    (
        "kill_effects",
        "Kill Effects",
        "board_06_kill_effects.png",
        (124, 62, 178),
        [
            "phoenix_rebirth_supernova_kfx",
            "jade_dragon_spirit_kfx",
            "abyssal_reaper_chains_kfx",
            "thunder_kirin_judgment_kfx",
        ],
    ),
]

ZOOM_TARGETS: List[Tuple[str, str, str, float, float]] = [
    (
        "scenes_dioramas",
        "ancient_class_awakening_portal_scene",
        "ancient_class_awakening_portal_scene",
        24.0,
        14.0,
    ),
    (
        "bosses",
        "infernal_elder_dragon",
        "infernal_elder_dragon_boss",
        34.0,
        16.0,
    ),
    (
        "bosses",
        "crimson_phoenix_boss",
        "crimson_phoenix_boss",
        30.0,
        17.0,
    ),
    (
        "weapons",
        "exotic_warrior_solar_greatsword_3d",
        "exotic_warrior_solar_greatsword_3d",
        26.0,
        12.0,
    ),
    (
        "weapons",
        "exotic_ranger_wind_longbow_3d",
        "exotic_ranger_wind_longbow_3d",
        28.0,
        12.0,
    ),
]

MODEL_ALIASES: Dict[str, str] = {
    "infernal_elder_dragon_boss": "infernal_elder_dragon",
}

CAT_SHORT_BADGE: Dict[str, Tuple[str, Tuple[int, int, int]]] = {
    "bosses": ("BOSS", (185, 45, 58)),
    "weapons": ("WEAP", (196, 112, 24)),
    "pets_mounts_cosmetics": ("PET", (36, 134, 92)),
    "scenes_dioramas": ("SCEN", (46, 102, 186)),
    "furniture_crops_fishing": ("PROP", (122, 86, 52)),
    "kill_effects": ("KFX", (124, 62, 178)),
    "v64_voxel_bevel": ("V64", (68, 78, 96)),
}


@dataclass
class QuadBatch:
    """World-space quads ready for unified Z-buffered daylight rasterization."""

    verts: np.ndarray  # (N, 4, 3) float64
    uvs: np.ndarray  # (N, 4, 2) float32
    tex_idx: np.ndarray  # (N,) int32
    double_sided: np.ndarray  # (N,) bool
    alpha_cutout: np.ndarray  # (N,) bool
    is_ground: np.ndarray  # (N,) bool
    textures: List[obr.TextureAsset]


@dataclass
class ScaleMetrics:
    model_id: str
    display_name: str
    category: str
    width_px: float
    height_px: float
    depth_px: float
    width_blocks: float
    height_blocks: float
    depth_blocks: float
    cube_count: int
    steve_ratio_h: float


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_MONO_PATH if mono else (FONT_BOLD_PATH if bold else FONT_REG_PATH)
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _load_mc_block_texture(name: str, fallback_rgb: Tuple[int, int, int]) -> obr.TextureAsset:
    """Load real 16x16 vanilla Minecraft block PNG with deterministic fallback."""
    tex_path = MC_TEX_DIR / f"{name}.png"
    if tex_path.is_file():
        img = Image.open(tex_path).convert("RGBA")
        if img.size != (16, 16):
            img = img.resize((16, 16), Image.Resampling.NEAREST)
        rgba = np.asarray(img, dtype=np.uint8).copy()
    else:
        rgba = np.zeros((16, 16, 4), dtype=np.uint8)
        rng = np.random.default_rng(abs(hash(name)) % (2**32))
        noise = rng.integers(-14, 15, size=(16, 16, 1))
        base = np.array(fallback_rgb, dtype=np.int16)[None, None, :]
        rgba[:, :, :3] = np.clip(base + noise, 0, 255).astype(np.uint8)
        rgba[:, :, 3] = 255
    return obr.TextureAsset(
        rgba=rgba,
        width=16,
        height=16,
        uv_width=16.0,
        uv_height=16.0,
        frame_height=16,
        frame_count=1,
        is_emissive=False,
        emissive_rgba=None,
        name=name,
    )


def _make_steve_textures() -> Dict[str, obr.TextureAsset]:
    """Create crisp 16x16 pixel-grid matte Vanilla Steve silhouette textures."""

    def _asset(arr: np.ndarray, name: str) -> obr.TextureAsset:
        h, w = arr.shape[:2]
        return obr.TextureAsset(
            rgba=arr,
            width=w,
            height=h,
            uv_width=float(w),
            uv_height=float(h),
            frame_height=h,
            frame_count=1,
            is_emissive=False,
            emissive_rgba=None,
            name=name,
        )

    # Head front (8x8): neutral slate-blueprint vanilla Steve face silhouette
    head_front = np.full((8, 8, 4), [168, 178, 192, 255], dtype=np.uint8)
    head_front[0:2, :, :3] = [84, 94, 110]
    head_front[2, 0, :3] = [84, 94, 110]
    head_front[2, 7, :3] = [84, 94, 110]
    # Classic Steve 2px eyes at row 4
    head_front[4, 1, :3] = [232, 238, 246]
    head_front[4, 2, :3] = [74, 88, 118]
    head_front[4, 5, :3] = [74, 88, 118]
    head_front[4, 6, :3] = [232, 238, 246]
    # Nose and goatee hint
    head_front[5, 3:5, :3] = [146, 156, 170]
    head_front[6, 2:6, :3] = [120, 130, 145]
    head_front[7, 2:6, :3] = [120, 130, 145]
    head_front[6, 3:5, :3] = [154, 164, 178]

    # Head side/back/top (8x8)
    head_side = np.full((8, 8, 4), [160, 170, 184, 255], dtype=np.uint8)
    head_side[0:3, :, :3] = [84, 94, 110]
    head_side[3, 0:4, :3] = [84, 94, 110]
    head_top = np.full((8, 8, 4), [84, 94, 110, 255], dtype=np.uint8)
    head_top[1:7, 1:7, :3] = [92, 102, 118]

    # Shirt torso (8x12): muted cyan-slate Steve tunic silhouette
    torso = np.full((12, 8, 4), [96, 132, 154, 255], dtype=np.uint8)
    torso[0, 2:6, :3] = [144, 154, 168]
    torso[1, 3:5, :3] = [144, 154, 168]
    torso[10:12, :, :3] = [82, 116, 136]
    torso[:, 0, :3] = [86, 120, 140]
    torso[:, 7, :3] = [86, 120, 140]

    # Arm (4x12): sleeve upper 4px + neutral forearm lower 8px
    arm = np.full((12, 4, 4), [158, 168, 182, 255], dtype=np.uint8)
    arm[0:4, :, :3] = [94, 128, 150]
    arm[3, :, :3] = [80, 112, 132]
    arm[11, :, :3] = [138, 148, 162]

    # Leg (4x12): slate-indigo Steve pants + dark boots bottom 2px
    leg = np.full((12, 4, 4), [76, 86, 116, 255], dtype=np.uint8)
    leg[0, :, :3] = [66, 76, 102]
    leg[10:12, :, :3] = [62, 68, 80]
    leg[:, 0, :3] = [70, 80, 108]

    return {
        "head_front": _asset(head_front, "steve_head_front"),
        "head_side": _asset(head_side, "steve_head_side"),
        "head_top": _asset(head_top, "steve_head_top"),
        "torso": _asset(torso, "steve_torso"),
        "arm": _asset(arm, "steve_arm"),
        "leg": _asset(leg, "steve_leg"),
    }


def _append_box_quads(
    verts_out: List[np.ndarray],
    uvs_out: List[np.ndarray],
    tex_out: List[int],
    ds_out: List[bool],
    cutout_out: List[bool],
    ground_out: List[bool],
    x0: float,
    y0: float,
    z0: float,
    x1: float,
    y1: float,
    z1: float,
    face_tex_map: Dict[str, int],
    is_ground: bool = False,
    faces: Sequence[str] = obr.FACE_ORDER,
) -> None:
    unit_uv = np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0]], dtype=np.float32)
    for fname in faces:
        t_idx = face_tex_map[fname]
        corners = obr._face_corners_ccw(fname, x0, y0, z0, x1, y1, z1)
        verts_out.append(np.array(corners, dtype=np.float64))
        uvs_out.append(unit_uv)
        tex_out.append(t_idx)
        ds_out.append(False)
        cutout_out.append(False)
        ground_out.append(is_ground)


def _add_steve_geometry(
    verts_out: List[np.ndarray],
    uvs_out: List[np.ndarray],
    tex_out: List[int],
    ds_out: List[bool],
    cutout_out: List[bool],
    ground_out: List[bool],
    cx: float,
    cz: float,
    steve_tex_ids: Dict[str, int],
) -> None:
    """Append exact 16x32 Vanilla Steve box geometry at (cx, 0, cz) facing -Z."""
    hf = steve_tex_ids["head_front"]
    hs = steve_tex_ids["head_side"]
    ht = steve_tex_ids["head_top"]
    to = steve_tex_ids["torso"]
    ar = steve_tex_ids["arm"]
    lg = steve_tex_ids["leg"]

    leg_map = {f: lg for f in obr.FACE_ORDER}
    arm_map = {f: ar for f in obr.FACE_ORDER}
    torso_map = {f: to for f in obr.FACE_ORDER}
    head_map = {
        "north": hf,
        "south": hs,
        "east": hs,
        "west": hs,
        "up": ht,
        "down": hs,
    }

    # Right & left legs: 4x12x4 each (total width 8, height 12)
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx - 4.0, 0.0, cz - 2.0, cx + 0.0, 12.0, cz + 2.0, leg_map,
    )
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx + 0.0, 0.0, cz - 2.0, cx + 4.0, 12.0, cz + 2.0, leg_map,
    )
    # Torso: 8x12x4 (y=12..24)
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx - 4.0, 12.0, cz - 2.0, cx + 4.0, 24.0, cz + 2.0, torso_map,
    )
    # Right & left arms: 4x12x4 each (total width 16, y=12..24)
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx - 8.0, 12.0, cz - 2.0, cx - 4.0, 24.0, cz + 2.0, arm_map,
    )
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx + 4.0, 12.0, cz - 2.0, cx + 8.0, 24.0, cz + 2.0, arm_map,
    )
    # Head: 8x8x8 (y=24..32)
    _append_box_quads(
        verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
        cx - 4.0, 24.0, cz - 4.0, cx + 4.0, 32.0, cz + 4.0, head_map,
    )


def _add_ground_blocks(
    verts_out: List[np.ndarray],
    uvs_out: List[np.ndarray],
    tex_out: List[int],
    ds_out: List[bool],
    cutout_out: List[bool],
    ground_out: List[bool],
    bx_min: int,
    bx_max: int,
    bz_min: int,
    bz_max: int,
    cobble_id: int,
    brick_id: int,
    oak_id: int,
) -> None:
    """Build a 1-block-thick 16x16x16 Minecraft ground pad mixing Cobblestone, Stone Bricks, and Oak Planks."""
    for bx in range(bx_min, bx_max + 1):
        for bz in range(bz_min, bz_max + 1):
            is_outer = (bx == bx_min) or (bx == bx_max) or (bz == bz_min) or (bz == bz_max)
            is_inner_ring = (
                not is_outer
                and (
                    (bx == bx_min + 1)
                    or (bx == bx_max - 1)
                    or (bz == bz_min + 1)
                    or (bz == bz_max - 1)
                )
            )
            # Front edge (bz == bz_min) cycles Cobblestone, Stone Bricks, Oak Planks
            # so all three 16x16 vanilla block faces are prominently visible in elevation.
            if bz == bz_min:
                cycle = (bx - bx_min) % 3
                tid = cobble_id if cycle == 0 else (brick_id if cycle == 1 else oak_id)
            elif is_outer:
                tid = cobble_id
            elif is_inner_ring:
                tid = oak_id
            else:
                tid = brick_id

            # Only emit visible exterior faces to keep rasterization fast
            faces: List[str] = ["up"]
            if bz == bz_min:
                faces.append("north")
            if bz == bz_max:
                faces.append("south")
            if bx == bx_min:
                faces.append("west")
            if bx == bx_max:
                faces.append("east")

            x0 = float(bx * 16)
            z0 = float(bz * 16)
            fmap = {f: tid for f in faces}
            _append_box_quads(
                verts_out, uvs_out, tex_out, ds_out, cutout_out, ground_out,
                x0, -16.0, z0, x0 + 16.0, 0.0, z0 + 16.0, fmap,
                is_ground=True, faces=faces,
            )


def _rasterize_daylight_scene(
    batch: QuadBatch,
    size: int,
    target: np.ndarray,
    yaw_deg: float,
    pitch_deg: float,
    distance: float,
    fov_deg: float,
    shadow_discs: Sequence[Tuple[float, float, float, float]],
) -> np.ndarray:
    """Rasterize world-space quads under clean standard Minecraft directional skylight (zero bloom)."""
    cam_pos, right, up, forward = obr._build_camera_basis(target, yaw_deg, pitch_deg, distance)

    # Clean Minecraft daytime skylight backdrop (bright blue zenith -> soft pale horizon)
    ty_grad = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None, None]
    zenith = np.array([196.0, 220.0, 246.0], dtype=np.float32)[None, None, :]
    horizon = np.array([236.0, 243.0, 250.0], dtype=np.float32)[None, None, :]
    low_mist = np.array([224.0, 232.0, 240.0], dtype=np.float32)[None, None, :]
    upper_t = np.clip(ty_grad / 0.62, 0.0, 1.0)
    lower_t = np.clip((ty_grad - 0.62) / 0.38, 0.0, 1.0)
    sky_row = np.where(
        ty_grad <= 0.62,
        zenith * (1.0 - upper_t) + horizon * upper_t,
        horizon * (1.0 - lower_t) + low_mist * lower_t,
    )
    color_buf = np.broadcast_to(sky_row, (size, size, 3)).astype(np.float32).copy()

    if batch.verts.shape[0] == 0:
        return np.clip(color_buf, 0, 255).astype(np.uint8)

    wv = batch.verts
    uvs = batch.uvs
    tex_ids = batch.tex_idx
    ds_flags = batch.double_sided
    cutout_flags = batch.alpha_cutout
    ground_flags = batch.is_ground

    rel = wv - cam_pos[None, None, :]
    cx = rel @ right
    cy = rel @ up
    cz = rel @ forward

    in_front = np.all(cz > 0.25, axis=1)
    if not np.any(in_front):
        return np.clip(color_buf, 0, 255).astype(np.uint8)

    wv = wv[in_front]
    cx = cx[in_front]
    cy = cy[in_front]
    cz = cz[in_front]
    uvs = uvs[in_front]
    tex_ids = tex_ids[in_front]
    ds_flags = ds_flags[in_front]
    cutout_flags = cutout_flags[in_front]
    ground_flags = ground_flags[in_front]

    e1_w = wv[:, 1, :] - wv[:, 0, :]
    e2_w = wv[:, 2, :] - wv[:, 0, :]
    n_w = np.cross(e1_w, e2_w)
    n_len = np.linalg.norm(n_w, axis=1)
    non_deg = n_len > 1e-8
    if not np.any(non_deg):
        return np.clip(color_buf, 0, 255).astype(np.uint8)

    wv = wv[non_deg]
    cx = cx[non_deg]
    cy = cy[non_deg]
    cz = cz[non_deg]
    uvs = uvs[non_deg]
    tex_ids = tex_ids[non_deg]
    ds_flags = ds_flags[non_deg]
    cutout_flags = cutout_flags[non_deg]
    ground_flags = ground_flags[non_deg]
    n_w = n_w[non_deg] / n_len[non_deg, None]

    q_center = wv.mean(axis=1)
    view_dot = np.einsum("qi,qi->q", n_w, q_center - cam_pos[None, :])
    front_facing = view_dot < 0.0
    keep = front_facing | ds_flags
    if not np.any(keep):
        return np.clip(color_buf, 0, 255).astype(np.uint8)

    wv = wv[keep]
    cx = cx[keep]
    cy = cy[keep]
    cz = cz[keep]
    uvs = uvs[keep]
    tex_ids = tex_ids[keep]
    cutout_flags = cutout_flags[keep]
    ground_flags = ground_flags[keep]
    n_w = n_w[keep]
    flipped = (~front_facing[keep]) & ds_flags[keep]
    if np.any(flipped):
        n_w = np.where(flipped[:, None], -n_w, n_w)

    # Standard Minecraft directional daylight (no rim glow, no bloom, no neon fill)
    sun_dir = np.array([-0.38, 0.85, -0.36], dtype=np.float64)
    sun_dir = sun_dir / np.linalg.norm(sun_dir)
    nd_sun = np.clip(n_w @ sun_dir, 0.0, 1.0)
    # Vanilla Minecraft axis-face luminance weighting (+Y brightest, Z medium, X side, -Y shadow)
    axis_weight = (
        np.where(n_w[:, 1] >= 0.0, 1.00, 0.56) * (n_w[:, 1] ** 2)
        + 0.84 * (n_w[:, 2] ** 2)
        + 0.72 * (n_w[:, 0] ** 2)
    )
    lambert = 0.58 + 0.42 * nd_sun
    shades = np.clip(0.55 * axis_weight + 0.45 * lambert, 0.54, 1.00).astype(np.float32)

    f_scale = (size * 0.5) / math.tan(math.radians(fov_deg * 0.5))
    inv_z = (1.0 / cz).astype(np.float32)
    sx = (size * 0.5 + cx * inv_z * f_scale).astype(np.float32)
    sy = (size * 0.5 - cy * inv_z * f_scale).astype(np.float32)

    px_1d = np.arange(size, dtype=np.float32) + np.float32(0.5)
    py_1d = np.arange(size, dtype=np.float32) + np.float32(0.5)
    inv_z_buf = np.zeros((size, size), dtype=np.float32)

    q_order = np.argsort(cz.mean(axis=1))
    for qi in q_order:
        tex = batch.textures[int(tex_ids[qi])]
        tex_rgba = tex.rgba
        em_rgba = tex.emissive_rgba
        tex_is_em = tex.is_emissive
        tw = tex.width
        fh = tex.frame_height
        shade = shades[qi]
        is_cutout = bool(cutout_flags[qi])
        is_gnd = bool(ground_flags[qi]) and (n_w[qi, 1] > 0.85)

        qx = sx[qi]
        qy = sy[qi]
        qiz = inv_z[qi]
        quv = uvs[qi]
        qwx = wv[qi, :, 0].astype(np.float32)
        qwz = wv[qi, :, 2].astype(np.float32)

        for i0, i1, i2 in ((0, 1, 2), (0, 2, 3)):
            x0, y0 = float(qx[i0]), float(qy[i0])
            x1, y1 = float(qx[i1]), float(qy[i1])
            x2, y2 = float(qx[i2]), float(qy[i2])

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 0.25:
                continue
            if area < 0.0:
                x1, x2 = x2, x1
                y1, y2 = y2, y1
                i1, i2 = i2, i1
                area = -area

            xmin = max(0, int(math.floor(min(x0, x1, x2))))
            xmax = min(size, int(math.ceil(max(x0, x1, x2))))
            ymin = max(0, int(math.floor(min(y0, y1, y2))))
            ymax = min(size, int(math.ceil(max(y0, y1, y2))))
            if xmin >= xmax or ymin >= ymax:
                continue

            xs = px_1d[xmin:xmax][None, :]
            ys = py_1d[ymin:ymax][:, None]

            e0 = (x2 - x1) * (ys - y1) - (y2 - y1) * (xs - x1)
            e1 = (x0 - x2) * (ys - y2) - (y0 - y2) * (xs - x2)
            e2 = (x1 - x0) * (ys - y0) - (y1 - y0) * (xs - x0)

            inside = (e0 >= -1e-3) & (e1 >= -1e-3) & (e2 >= -1e-3)
            if not np.any(inside):
                continue

            iy, ix = np.nonzero(inside)
            inv_area = np.float32(1.0 / area)
            w0_v = e0[iy, ix] * inv_area
            w1_v = e1[iy, ix] * inv_area
            w2_v = e2[iy, ix] * inv_area

            iz0, iz1, iz2 = qiz[i0], qiz[i1], qiz[i2]
            iz_v = w0_v * iz0 + w1_v * iz1 + w2_v * iz2

            gy = iy + ymin
            gx = ix + xmin
            depth_pass = iz_v > inv_z_buf[gy, gx]
            if not np.any(depth_pass):
                continue

            if not np.all(depth_pass):
                gy = gy[depth_pass]
                gx = gx[depth_pass]
                iz_v = iz_v[depth_pass]
                w0_v = w0_v[depth_pass]
                w1_v = w1_v[depth_pass]
                w2_v = w2_v[depth_pass]

            u_v = (
                w0_v * (quv[i0, 0] * iz0)
                + w1_v * (quv[i1, 0] * iz1)
                + w2_v * (quv[i2, 0] * iz2)
            ) / iz_v
            v_v = (
                w0_v * (quv[i0, 1] * iz0)
                + w1_v * (quv[i1, 1] * iz1)
                + w2_v * (quv[i2, 1] * iz2)
            ) / iz_v

            tx = np.clip(np.floor(u_v * tw).astype(np.int32), 0, tw - 1)
            ty = np.clip(np.floor(v_v * fh).astype(np.int32), 0, fh - 1)

            samp = tex_rgba[ty, tx]
            opaque = (samp[:, 3] > 128) if is_cutout else (samp[:, 3] >= 24)
            if not np.any(opaque):
                continue

            if not np.all(opaque):
                gy = gy[opaque]
                gx = gx[opaque]
                iz_v = iz_v[opaque]
                w0_v = w0_v[opaque]
                w1_v = w1_v[opaque]
                w2_v = w2_v[opaque]
                tx = tx[opaque]
                ty = ty[opaque]
                samp = samp[opaque]

            inv_z_buf[gy, gx] = iz_v
            base_rgb = samp[:, :3].astype(np.float32)

            if tex_is_em:
                # Honest daylight: unshaded emissive albedo with ZERO bloom halo
                color_buf[gy, gx] = base_rgb
            else:
                shaded = base_rgb * shade
                if is_gnd and shadow_discs:
                    wx_v = (
                        w0_v * (qwx[i0] * iz0)
                        + w1_v * (qwx[i1] * iz1)
                        + w2_v * (qwx[i2] * iz2)
                    ) / iz_v
                    wz_v = (
                        w0_v * (qwz[i0] * iz0)
                        + w1_v * (qwz[i1] * iz1)
                        + w2_v * (qwz[i2] * iz2)
                    ) / iz_v
                    ao = np.ones_like(wx_v, dtype=np.float32)
                    for scx, scz, srx, srz in shadow_discs:
                        d2 = ((wx_v - np.float32(scx)) / np.float32(srx)) ** 2 + (
                            (wz_v - np.float32(scz)) / np.float32(srz)
                        ) ** 2
                        ao *= np.float32(1.0) - np.float32(0.32) * np.exp(
                            np.float32(-1.6) * d2
                        )
                    shaded = shaded * ao[:, None]
                if em_rgba is not None:
                    em_s = em_rgba[ty, tx]
                    em_mask = em_s[:, 3] >= 24
                    if np.any(em_mask):
                        shaded[em_mask] = em_s[em_mask, :3].astype(np.float32)
                color_buf[gy, gx] = shaded

    return np.clip(color_buf, 0.0, 255.0).astype(np.uint8)


def _compute_tight_distance(
    pts: np.ndarray,
    target: np.ndarray,
    right: np.ndarray,
    up: np.ndarray,
    forward: np.ndarray,
    fov_deg: float,
    fill_ratio: float = 0.82,
) -> float:
    rel = pts - target[None, :]
    x_proj = rel @ right
    y_proj = rel @ up
    z_proj = rel @ forward
    tan_h = math.tan(math.radians(fov_deg * 0.5))
    d_x = np.max(np.abs(x_proj) / (fill_ratio * tan_h) - z_proj)
    d_y = np.max(np.abs(y_proj) / (fill_ratio * tan_h) - z_proj)
    return float(max(28.0, d_x, d_y))


def _resolve_bbmodel(category: str, model_id: str) -> Path:
    real_id = MODEL_ALIASES.get(model_id, model_id)
    cand = STUDIO_V50_ROOT / category / real_id / f"{real_id}.bbmodel"
    if cand.is_file():
        return cand
    for hit in STUDIO_V50_ROOT.glob(f"*/{real_id}/{real_id}.bbmodel"):
        return hit
    raise FileNotFoundError(f"Could not locate bbmodel for {category}/{model_id}")


def render_vanilla_scale_panel(
    category: str,
    model_id: str,
    display_name: str,
    mc_textures: Dict[str, obr.TextureAsset],
    steve_textures: Dict[str, obr.TextureAsset],
    panel_size: int = 440,
    yaw_deg: float = 28.0,
    pitch_deg: float = 17.0,
    include_steve: bool = True,
    macro_zoom: bool = False,
) -> Tuple[np.ndarray, ScaleMetrics]:
    """Render a model on real 16x16 Minecraft blocks beside a 16x32 vanilla Steve silhouette."""
    bb_path = _resolve_bbmodel(category, model_id)
    model = obr.load_model(bb_path)
    mesh = obr.compile_model_mesh(model)
    clip = obr._resolve_clip(model, "idle") if "idle" in model.animations else obr._resolve_clip(model, None)
    w_mats, a_mask = obr.evaluate_bone_matrices(model, clip, 0.0)
    w_verts, q_active = obr.skin_mesh_vertices(mesh, w_mats, a_mask)

    active_ids = np.nonzero(q_active)[0]
    m_verts = w_verts[active_ids].copy()
    m_uvs = mesh.quad_uvs[active_ids].copy()
    m_tex = mesh.quad_tex_idx[active_ids].copy()
    m_ds = mesh.quad_double_sided[active_ids].copy()
    m_cut = (
        mesh.quad_alpha_cutout[active_ids].copy()
        if mesh.quad_alpha_cutout.size == mesh.num_quads
        else np.zeros(active_ids.shape[0], dtype=bool)
    )

    # Determine honest hero bounds (exclude temporary VFX bones unless kill_effects)
    if category != "kill_effects":
        bone_ids = mesh.quad_bone_idx[active_ids]
        hero_mask = np.array(
            [not obr._is_vfx_framing_bone(model.bones[int(b)].name) for b in bone_ids],
            dtype=bool,
        )
        hero_pts = m_verts[hero_mask].reshape(-1, 3) if np.any(hero_mask) else m_verts.reshape(-1, 3)
    else:
        hero_pts = m_verts.reshape(-1, 3)

    mn = hero_pts.min(axis=0)
    mx = hero_pts.max(axis=0)
    ext = mx - mn

    # Center horizontally at (0, 0); ground honestly on y = 0 block top surface
    shift_x = -0.5 * (mn[0] + mx[0])
    shift_z = -0.5 * (mn[2] + mx[2])
    if category == "weapons":
        shift_y = 2.0 - mn[1]
    elif mn[1] > 4.0:
        # Preserve natural flight/hover clearance capped at 0.5 blocks (8 px)
        shift_y = min(mn[1], 8.0) - mn[1]
    else:
        shift_y = -mn[1]

    m_verts[:, :, 0] += shift_x
    m_verts[:, :, 1] += shift_y
    m_verts[:, :, 2] += shift_z

    h_pts_shifted = hero_pts.copy()
    h_pts_shifted[:, 0] += shift_x
    h_pts_shifted[:, 1] += shift_y
    h_pts_shifted[:, 2] += shift_z

    h_mn = h_pts_shifted.min(axis=0)
    h_mx = h_pts_shifted.max(axis=0)

    # Combine textures: model textures + 3 vanilla 16x16 blocks + Steve silhouette textures
    all_textures: List[obr.TextureAsset] = list(model.textures)
    cobble_id = len(all_textures)
    all_textures.append(mc_textures["cobblestone"])
    brick_id = len(all_textures)
    all_textures.append(mc_textures["stone_bricks"])
    oak_id = len(all_textures)
    all_textures.append(mc_textures["oak_planks"])

    steve_tex_ids: Dict[str, int] = {}
    for k, asset in steve_textures.items():
        steve_tex_ids[k] = len(all_textures)
        all_textures.append(asset)

    extra_verts: List[np.ndarray] = []
    extra_uvs: List[np.ndarray] = []
    extra_tex: List[int] = []
    extra_ds: List[bool] = []
    extra_cut: List[bool] = []
    extra_gnd: List[bool] = []

    # Compute screen-left axis at exact same camera depth so Steve vs Model scale has zero perspective distortion
    _, cam_right, _, _ = obr._build_camera_basis(np.zeros(3), yaw_deg, pitch_deg, 100.0)
    right_xz = np.array([cam_right[0], 0.0, cam_right[2]], dtype=np.float64)
    rn = float(np.linalg.norm(right_xz))
    if rn > 1e-6:
        right_xz /= rn
    else:
        right_xz = np.array([-1.0, 0.0, 0.0], dtype=np.float64)

    proj_r = h_pts_shifted[:, 0] * right_xz[0] + h_pts_shifted[:, 2] * right_xz[2]
    left_extent = float(-proj_r.min())  # positive distance along -right_xz (screen-left)

    steve_cx = 0.0
    steve_cz = 0.0
    shadow_discs: List[Tuple[float, float, float, float]] = [
        (
            0.0,
            0.0,
            max(8.0, float(ext[0]) * 0.45),
            max(8.0, float(ext[2]) * 0.45),
        )
    ]

    if include_steve:
        steve_offset = left_extent + 13.0
        steve_cx = float(-right_xz[0] * steve_offset)
        steve_cz = float(-right_xz[2] * steve_offset)
        _add_steve_geometry(
            extra_verts, extra_uvs, extra_tex, extra_ds, extra_cut, extra_gnd,
            steve_cx, steve_cz, steve_tex_ids,
        )
        shadow_discs.append((steve_cx, steve_cz, 8.5, 6.5))

    # Build real 16x16x16 Minecraft ground pad comfortably enclosing model + Steve
    pad_xmin = min(float(h_mn[0]), steve_cx - 10.0 if include_steve else float(h_mn[0])) - 16.0
    pad_xmax = max(float(h_mx[0]), steve_cx + 10.0 if include_steve else float(h_mx[0])) + 16.0
    pad_zmin = min(float(h_mn[2]), steve_cz - 10.0 if include_steve else float(h_mn[2])) - 16.0
    pad_zmax = max(float(h_mx[2]), steve_cz + 10.0 if include_steve else float(h_mx[2])) + 16.0

    bx_min = int(math.floor(pad_xmin / 16.0))
    bx_max = int(math.ceil(pad_xmax / 16.0)) - 1
    bz_min = int(math.floor(pad_zmin / 16.0))
    bz_max = int(math.ceil(pad_zmax / 16.0)) - 1

    # Ensure at least a 5x5 block platform (80x80 px) so all 3 block rings read clearly
    while (bx_max - bx_min + 1) < 5:
        bx_min -= 1
        bx_max += 1
    while (bz_max - bz_min + 1) < 5:
        bz_min -= 1
        bz_max += 1
    # Cap extreme ground spread for wide wingspans so blocks remain crisp and fast
    bx_min = max(bx_min, -5)
    bx_max = min(bx_max, 5)
    bz_min = max(bz_min, -4)
    bz_max = min(bz_max, 4)

    _add_ground_blocks(
        extra_verts, extra_uvs, extra_tex, extra_ds, extra_cut, extra_gnd,
        bx_min, bx_max, bz_min, bz_max, cobble_id, brick_id, oak_id,
    )

    if extra_verts:
        all_verts = np.concatenate([m_verts, np.stack(extra_verts, axis=0)], axis=0)
        all_uvs = np.concatenate([m_uvs, np.stack(extra_uvs, axis=0)], axis=0)
        all_tex = np.concatenate([m_tex, np.array(extra_tex, dtype=np.int32)], axis=0)
        all_ds = np.concatenate([m_ds, np.array(extra_ds, dtype=bool)], axis=0)
        all_cut = np.concatenate([m_cut, np.array(extra_cut, dtype=bool)], axis=0)
        all_gnd = np.concatenate(
            [np.zeros(m_verts.shape[0], dtype=bool), np.array(extra_gnd, dtype=bool)],
            axis=0,
        )
    else:
        all_verts = m_verts
        all_uvs = m_uvs
        all_tex = m_tex
        all_ds = m_ds
        all_cut = m_cut
        all_gnd = np.zeros(m_verts.shape[0], dtype=bool)

    batch = QuadBatch(
        verts=all_verts,
        uvs=all_uvs,
        tex_idx=all_tex,
        double_sided=all_ds,
        alpha_cutout=all_cut,
        is_ground=all_gnd,
        textures=all_textures,
    )

    fov_deg = 34.0
    if macro_zoom:
        # Tight daylight macro zoom focused on the model hero upper/center craft
        y_center = float(h_mn[1] + 0.54 * (h_mx[1] - h_mn[1]))
        target = np.array([0.0, y_center, 0.0], dtype=np.float64)
        _, right, up, forward = obr._build_camera_basis(target, yaw_deg, pitch_deg, 100.0)
        dist = _compute_tight_distance(
            h_pts_shifted, target, right, up, forward, fov_deg, fill_ratio=0.92
        )
        # Zoom closer for macro craft inspection without clipping head/tips
        dist = max(24.0, dist * 0.80)
    else:
        # Frame model + Steve + front block side faces cleanly together
        frame_pts_list = [h_pts_shifted]
        if include_steve:
            steve_box = np.array(
                [
                    [steve_cx - 8.5, -10.0, steve_cz - 4.5],
                    [steve_cx + 8.5, 33.5, steve_cz + 4.5],
                ],
                dtype=np.float64,
            )
            frame_pts_list.append(steve_box)
        floor_corners = np.array(
            [
                [h_mn[0] - 8.0, -14.0, h_mn[2] - 8.0],
                [h_mx[0] + 8.0, 0.0, h_mx[2] + 8.0],
            ],
            dtype=np.float64,
        )
        frame_pts_list.append(floor_corners)
        frame_pts = np.concatenate(frame_pts_list, axis=0)
        f_min = frame_pts.min(axis=0)
        f_max = frame_pts.max(axis=0)
        target = np.array(
            [
                0.5 * (f_min[0] + f_max[0]),
                0.46 * (f_min[1] + f_max[1]) + 2.0,
                0.5 * (f_min[2] + f_max[2]),
            ],
            dtype=np.float64,
        )
        _, right, up, forward = obr._build_camera_basis(target, yaw_deg, pitch_deg, 100.0)
        dist = _compute_tight_distance(
            frame_pts, target, right, up, forward, fov_deg, fill_ratio=0.80
        )

    rgb = _rasterize_daylight_scene(
        batch=batch,
        size=panel_size,
        target=target,
        yaw_deg=yaw_deg,
        pitch_deg=pitch_deg,
        distance=dist,
        fov_deg=fov_deg,
        shadow_discs=shadow_discs,
    )

    metrics = ScaleMetrics(
        model_id=MODEL_ALIASES.get(model_id, model_id),
        display_name=display_name,
        category=category,
        width_px=round(float(ext[0]), 1),
        height_px=round(float(ext[1]), 1),
        depth_px=round(float(ext[2]), 1),
        width_blocks=round(float(ext[0]) / 16.0, 2),
        height_blocks=round(float(ext[1]) / 16.0, 2),
        depth_blocks=round(float(ext[2]) / 16.0, 2),
        cube_count=len(model.cubes),
        steve_ratio_h=round(float(ext[1]) / 32.0, 2),
    )
    return rgb, metrics


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    bg_rgb: Tuple[int, int, int],
    font: ImageFont.FreeTypeFont,
    pad_x: int = 8,
    pad_y: int = 3,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    w = tw + pad_x * 2
    h = th + pad_y * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=5, fill=bg_rgb)
    draw.text((x + pad_x, y + pad_y - 1), text, fill=(255, 255, 255), font=font)
    return w


def _compose_category_board(
    cat_key: str,
    cat_title: str,
    badge_rgb: Tuple[int, int, int],
    panels: Sequence[Tuple[np.ndarray, ScaleMetrics]],
    out_path: Path,
) -> None:
    """Compose a 2x2 White Bento Vanilla 16x Block-Scale Reference Sheet for one category."""
    tile = panels[0][0].shape[0]
    cols = 2
    rows = 2
    pad = 22
    gap = 18
    header_h = 84
    card_footer_h = 58
    card_w = tile
    card_h = tile + card_footer_h

    w = pad * 2 + cols * card_w + (cols - 1) * gap
    h = pad + header_h + rows * card_h + (rows - 1) * gap + pad

    canvas = Image.new("RGB", (w, h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)

    f_title = _load_font(24, bold=True)
    f_sub = _load_font(13, bold=False)
    f_card = _load_font(14, bold=True)
    f_meta = _load_font(12, mono=True)
    f_pill = _load_font(11, bold=True)

    # Top Bento header bar
    draw.rounded_rectangle(
        [pad, pad, w - pad, pad + header_h - 14],
        radius=10,
        fill=(255, 255, 255),
        outline=(220, 224, 232),
        width=1,
    )
    pw = _draw_pill(draw, pad + 16, pad + 15, cat_title.upper(), badge_rgb, f_pill, pad_x=10, pad_y=4)
    draw.text(
        (pad + 26 + pw, pad + 11),
        f"Vanilla 16x Block-Scale Reference: {cat_title}",
        fill=(17, 17, 17),
        font=f_title,
    )
    draw.text(
        (pad + 16, pad + 44),
        "1:1 Blockbench Scale | 16x16 Cobblestone, Stone Bricks, Oak Planks | 16x32 Steve | Daylight, Zero Bloom",
        fill=(92, 98, 110),
        font=f_sub,
    )

    y_base = pad + header_h
    for idx, (arr, m) in enumerate(panels[:4]):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (card_w + gap)
        y0 = y_base + r * (card_h + gap)
        draw.rounded_rectangle(
            [x0 - 1, y0 - 1, x0 + card_w + 1, y0 + card_h + 1],
            radius=8,
            fill=(255, 255, 255),
            outline=(216, 220, 228),
            width=1,
        )
        canvas.paste(Image.fromarray(arr, mode="RGB"), (x0, y0))
        # Subtle corner scale badge inside top-left of viewport (auto-sized to text)
        badge_str = f"Steve 16x32 | {m.steve_ratio_h:.2f}x H"
        bb = draw.textbbox((0, 0), badge_str, font=f_meta)
        bw = (bb[2] - bb[0]) + 14
        draw.rounded_rectangle(
            [x0 + 10, y0 + 10, x0 + 10 + bw, y0 + 32],
            radius=4,
            fill=(255, 255, 255),
            outline=(200, 206, 216),
            width=1,
        )
        draw.text(
            (x0 + 17, y0 + 14),
            badge_str,
            fill=(30, 36, 48),
            font=f_meta,
        )

        # Card footer
        fy = y0 + tile + 9
        draw.text((x0 + 12, fy), m.display_name, fill=(17, 17, 17), font=f_card)
        draw.text(
            (x0 + 12, fy + 22),
            f"H: {m.height_blocks:.2f}B ({m.height_px:.0f}px) | {m.width_blocks:.2f}x{m.depth_blocks:.2f}B | {m.cube_count} cubes",
            fill=(96, 102, 114),
            font=f_meta,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)


def _compose_master_scale_board(
    items: Sequence[Tuple[str, str, Tuple[int, int, int], np.ndarray, ScaleMetrics]],
    out_path: Path,
) -> None:
    """Compose 4x3 master overview board of 12 flagship models across all 6 categories."""
    tile = items[0][3].shape[0]
    cols = 4
    rows = 3
    pad = 24
    gap = 16
    header_h = 88
    footer_h = 54
    card_w = tile
    card_h = tile + footer_h

    w = pad * 2 + cols * card_w + (cols - 1) * gap
    h = pad + header_h + rows * card_h + (rows - 1) * gap + pad

    canvas = Image.new("RGB", (w, h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)

    f_title = _load_font(26, bold=True)
    f_sub = _load_font(14, bold=False)
    f_card = _load_font(13, bold=True)
    f_meta = _load_font(11, mono=True)
    f_pill = _load_font(10, bold=True)

    draw.rounded_rectangle(
        [pad, pad, w - pad, pad + header_h - 14],
        radius=10,
        fill=(255, 255, 255),
        outline=(220, 224, 232),
        width=1,
    )
    draw.text(
        (pad + 18, pad + 12),
        "OmniStudio v4.0 Master Vanilla 16x Block-Scale Reference Board (All 6 Categories)",
        fill=(17, 17, 17),
        font=f_title,
    )
    draw.text(
        (pad + 18, pad + 47),
        "Honest 1:1 Blockbench world-unit proof on real 16x16 Cobblestone, Stone-Brick, and Oak-Plank blocks beside 16x32 Vanilla Steve | Clean Directional Skylight | Zero Bloom",
        fill=(92, 98, 110),
        font=f_sub,
    )

    y_base = pad + header_h
    for idx, (_cat_key, cat_label, badge_rgb, arr, m) in enumerate(items[:12]):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (card_w + gap)
        y0 = y_base + r * (card_h + gap)
        draw.rounded_rectangle(
            [x0 - 1, y0 - 1, x0 + card_w + 1, y0 + card_h + 1],
            radius=8,
            fill=(255, 255, 255),
            outline=(216, 220, 228),
            width=1,
        )
        canvas.paste(Image.fromarray(arr, mode="RGB"), (x0, y0))
        _draw_pill(draw, x0 + 8, y0 + 8, cat_label.upper(), badge_rgb, f_pill, pad_x=7, pad_y=3)
        draw.rounded_rectangle(
            [x0 + card_w - 86, y0 + 8, x0 + card_w - 8, y0 + 27],
            radius=4,
            fill=(255, 255, 255),
            outline=(200, 206, 216),
            width=1,
        )
        draw.text(
            (x0 + card_w - 80, y0 + 11),
            f"{m.height_blocks:.2f}B H",
            fill=(25, 30, 40),
            font=f_meta,
        )

        fy = y0 + tile + 8
        short_name = m.display_name if len(m.display_name) <= 42 else m.display_name[:39] + "..."
        draw.text((x0 + 10, fy), short_name, fill=(17, 17, 17), font=f_card)
        draw.text(
            (x0 + 10, fy + 21),
            f"{m.width_blocks:.2f}x{m.height_blocks:.2f}x{m.depth_blocks:.2f} blk | {m.steve_ratio_h:.2f}x Steve",
            fill=(96, 102, 114),
            font=f_meta,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)


def _extract_contact_f01(contact_path: Path, out_size: int) -> Image.Image:
    """Extract the top-left f01 (280x280) panel from an omni_bb_renderer _contact.png."""
    with Image.open(contact_path) as im:
        rgb = im.convert("RGB")
        # _save_contact_sheet places f01 at (pad=8, pad=8, pad+280=288, pad+280=288)
        if rgb.size == (872, 628):
            crop = rgb.crop((8, 8, 288, 288))
        else:
            w, h = rgb.size
            crop = rgb.crop((0, 0, min(w // 3, h // 2), min(w // 3, h // 2)))
        if crop.size != (out_size, out_size):
            crop = crop.resize((out_size, out_size), Image.Resampling.LANCZOS)
        return crop


def build_all_87_f01_grid(out_path: Path) -> Dict[str, Any]:
    """Assemble compact labeled grid of all 77 studio_v50 + 10 v64_voxel_bevel models."""
    entries: List[Tuple[str, str, Path]] = []

    cat_order = [
        "bosses",
        "weapons",
        "pets_mounts_cosmetics",
        "scenes_dioramas",
        "furniture_crops_fishing",
        "kill_effects",
    ]
    counts: Dict[str, int] = {}

    for cat in cat_order:
        cat_dir = STUDIO_V50_ROOT / cat
        bbs = sorted(cat_dir.glob("*/*.bbmodel"))
        counts[cat] = len(bbs)
        for bb in bbs:
            stem = bb.stem
            contact = bb.with_name(f"{stem}_contact.png")
            if not contact.is_file():
                raise FileNotFoundError(f"Missing contact PNG: {contact}")
            entries.append((cat, stem, contact))

    v64_bbs = sorted(V64_VOXEL_ROOT.glob("*.bbmodel"))
    counts["v64_voxel_bevel"] = len(v64_bbs)
    for bb in v64_bbs:
        stem = bb.stem
        contact = bb.with_name(f"{stem}_contact.png")
        if not contact.is_file():
            raise FileNotFoundError(f"Missing v64 contact PNG: {contact}")
        entries.append(("v64_voxel_bevel", stem, contact))

    if len(entries) != 87:
        raise RuntimeError(f"Expected 87 models (77 studio_v50 + 10 v64_voxel_bevel), found {len(entries)}")

    tile = 210
    cols = 10
    rows = 9
    pad = 18
    gap = 10
    header_h = 74
    label_h = 34
    cell_w = tile
    cell_h = tile + label_h

    w = pad * 2 + cols * cell_w + (cols - 1) * gap
    h = pad + header_h + rows * cell_h + (rows - 1) * gap + pad

    canvas = Image.new("RGB", (w, h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)

    f_title = _load_font(24, bold=True)
    f_sub = _load_font(13, bold=False)
    f_idx = _load_font(10, bold=True)
    f_name = _load_font(11, mono=True)
    f_leg_h = _load_font(16, bold=True)
    f_leg = _load_font(13, mono=True)

    draw.rounded_rectangle(
        [pad, pad, w - pad, pad + header_h - 12],
        radius=10,
        fill=(255, 255, 255),
        outline=(220, 224, 232),
        width=1,
    )
    draw.text(
        (pad + 16, pad + 10),
        "OmniStudio v4.0 All-87 Master Visual Grid (77 Studio 3D + 10 Voxel 3D-Pixel)",
        fill=(17, 17, 17),
        font=f_title,
    )
    draw.text(
        (pad + 16, pad + 40),
        f"Bosses: {counts['bosses']} | Weapons: {counts['weapons']} | Pets/Mounts: {counts['pets_mounts_cosmetics']} | Scenes: {counts['scenes_dioramas']} | Props: {counts['furniture_crops_fishing']} | Kill FX: {counts['kill_effects']} | V64 Voxel: {counts['v64_voxel_bevel']} | Total: {len(entries)}",
        fill=(92, 98, 110),
        font=f_sub,
    )

    y_base = pad + header_h
    for idx, (cat, stem, contact_path) in enumerate(entries):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (cell_w + gap)
        y0 = y_base + r * (cell_h + gap)

        draw.rounded_rectangle(
            [x0 - 1, y0 - 1, x0 + cell_w + 1, y0 + cell_h + 1],
            radius=6,
            fill=(255, 255, 255),
            outline=(216, 220, 228),
            width=1,
        )
        tile_img = _extract_contact_f01(contact_path, tile)
        canvas.paste(tile_img, (x0, y0))

        badge_txt, badge_rgb = CAT_SHORT_BADGE[cat]
        _draw_pill(draw, x0 + 5, y0 + 5, f"#{idx + 1:02d} {badge_txt}", badge_rgb, f_idx, pad_x=5, pad_y=2)

        # Clean 2-line wrap for long model names in 34px footer
        if len(stem) <= 27:
            draw.text((x0 + 6, y0 + tile + 10), stem, fill=(24, 28, 36), font=f_name)
        else:
            split_at = stem.rfind("_", 0, 27)
            if split_at < 10:
                split_at = 26
            line1 = stem[:split_at]
            line2 = stem[split_at:].lstrip("_")
            if len(line2) > 27:
                line2 = line2[:24] + "..."
            draw.text((x0 + 6, y0 + tile + 4), line1, fill=(24, 28, 36), font=f_name)
            draw.text((x0 + 6, y0 + tile + 18), line2, fill=(84, 90, 104), font=f_name)

    # Use remaining 3 cells on row 8 (cols 7..9) as a clean summary card
    lx0 = pad + 7 * (cell_w + gap)
    ly0 = y_base + 8 * (cell_h + gap)
    lx1 = pad + 10 * cell_w + 9 * gap
    ly1 = ly0 + cell_h
    draw.rounded_rectangle(
        [lx0, ly0, lx1, ly1],
        radius=8,
        fill=(255, 255, 255),
        outline=(212, 218, 228),
        width=1,
    )
    draw.text((lx0 + 18, ly0 + 16), "OmniStudio v4.0 Inventory Summary", fill=(17, 17, 17), font=f_leg_h)
    summary_lines = [
        f"studio_v50 Bosses:               {counts['bosses']:2d}",
        f"studio_v50 Weapons:              {counts['weapons']:2d}",
        f"studio_v50 Pets / Mounts:        {counts['pets_mounts_cosmetics']:2d}",
        f"studio_v50 Scenes / Dioramas:    {counts['scenes_dioramas']:2d}",
        f"studio_v50 Props / Furniture:    {counts['furniture_crops_fishing']:2d}",
        f"studio_v50 Kill Effects:         {counts['kill_effects']:2d}",
        f"v64_voxel_bevel 3D Pixel:        {counts['v64_voxel_bevel']:2d}",
        f"TOTAL VERIFIED MODELS:           {len(entries):2d}",
    ]
    for si, sline in enumerate(summary_lines):
        col = (17, 17, 17) if si == len(summary_lines) - 1 else (76, 82, 94)
        draw.text((lx0 + 18, ly0 + 48 + si * 22), sline, fill=col, font=f_leg)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)
    return {
        "total_models": len(entries),
        "counts": counts,
        "output": str(out_path),
        "dimensions": [w, h],
    }


def build_zoom_portal_sheet(
    mc_textures: Dict[str, obr.TextureAsset],
    steve_textures: Dict[str, obr.TextureAsset],
    out_path: Path,
) -> List[Dict[str, Any]]:
    """Build 5-row x 3-column zoom comparison of the 5 flagship portal/boss/weapon assets."""
    tile = 360
    pad = 22
    gap_x = 16
    gap_y = 18
    header_h = 84
    row_hdr_h = 34
    col_lbl_h = 28

    w = pad * 2 + 3 * tile + 2 * gap_x
    h = pad + header_h + col_lbl_h + len(ZOOM_TARGETS) * (row_hdr_h + tile) + (len(ZOOM_TARGETS) - 1) * gap_y + pad

    canvas = Image.new("RGB", (w, h), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)

    f_title = _load_font(23, bold=True)
    f_sub = _load_font(13, bold=False)
    f_col = _load_font(13, bold=True)
    f_row = _load_font(14, bold=True)
    f_meta = _load_font(12, mono=True)
    f_pill = _load_font(10, bold=True)

    draw.rounded_rectangle(
        [pad, pad, w - pad, pad + header_h - 12],
        radius=10,
        fill=(255, 255, 255),
        outline=(220, 224, 232),
        width=1,
    )
    draw.text(
        (pad + 16, pad + 11),
        "OmniStudio v4.0 Hero Zoom Comparison: Portal, Dragon, Phoenix, Greatsword, Longbow",
        fill=(17, 17, 17),
        font=f_title,
    )
    draw.text(
        (pad + 16, pad + 42),
        "Left: Vanilla 16x Block-Scale w/ 16x32 Steve (Daylight, Zero Bloom) | Center: Tight Macro Craft Zoom (Daylight, Zero Bloom) | Right: Fresh Studio f01",
        fill=(92, 98, 110),
        font=f_sub,
    )

    col_titles = [
        "1. VANILLA 16x SCALE + 16x32 STEVE",
        "2. DAYLIGHT MACRO DETAIL ZOOM (NO BLOOM)",
        "3. STUDIO CONTACT f01 REFERENCE",
    ]
    col_y = pad + header_h
    for ci, ctitle in enumerate(col_titles):
        cx0 = pad + ci * (tile + gap_x)
        draw.text((cx0 + 4, col_y + 4), ctitle, fill=(62, 68, 82), font=f_col)

    results: List[Dict[str, Any]] = []
    y_cur = col_y + col_lbl_h
    for cat, real_id, display_id, yaw, pitch in ZOOM_TARGETS:
        scale_rgb, metrics = render_vanilla_scale_panel(
            category=cat,
            model_id=real_id,
            display_name=display_id,
            mc_textures=mc_textures,
            steve_textures=steve_textures,
            panel_size=tile,
            yaw_deg=yaw,
            pitch_deg=pitch,
            include_steve=True,
            macro_zoom=False,
        )
        macro_rgb, _ = render_vanilla_scale_panel(
            category=cat,
            model_id=real_id,
            display_name=display_id,
            mc_textures=mc_textures,
            steve_textures=steve_textures,
            panel_size=tile,
            yaw_deg=yaw - 10.0,
            pitch_deg=max(8.0, pitch - 5.0),
            include_steve=False,
            macro_zoom=True,
        )
        bb_path = _resolve_bbmodel(cat, real_id)
        contact_path = bb_path.with_name(f"{bb_path.stem}_contact.png")
        f01_img = _extract_contact_f01(contact_path, tile)

        # Row container card
        draw.rounded_rectangle(
            [pad - 2, y_cur - 2, w - pad + 2, y_cur + row_hdr_h + tile + 4],
            radius=8,
            fill=(255, 255, 255),
            outline=(216, 220, 228),
            width=1,
        )
        badge_txt, badge_rgb = CAT_SHORT_BADGE[cat]
        pw = _draw_pill(draw, pad + 10, y_cur + 7, badge_txt, badge_rgb, f_pill, pad_x=7, pad_y=3)
        label_str = display_id if display_id == real_id else f"{display_id} ({real_id}.bbmodel)"
        draw.text((pad + 18 + pw, y_cur + 7), label_str, fill=(17, 17, 17), font=f_row)
        stat_str = (
            f"H: {metrics.height_blocks:.2f}B ({metrics.height_px:.0f}px) | "
            f"W x D: {metrics.width_blocks:.2f}x{metrics.depth_blocks:.2f}B | "
            f"{metrics.steve_ratio_h:.2f}x Steve | {metrics.cube_count} cubes"
        )
        sbox = draw.textbbox((0, 0), stat_str, font=f_meta)
        draw.text((w - pad - 12 - (sbox[2] - sbox[0]), y_cur + 9), stat_str, fill=(92, 98, 110), font=f_meta)

        py = y_cur + row_hdr_h
        for ci, img_obj in enumerate(
            [
                Image.fromarray(scale_rgb, mode="RGB"),
                Image.fromarray(macro_rgb, mode="RGB"),
                f01_img,
            ]
        ):
            px0 = pad + ci * (tile + gap_x)
            canvas.paste(img_obj, (px0, py))
            draw.rectangle([px0, py, px0 + tile - 1, py + tile - 1], outline=(218, 222, 230), width=1)

        results.append(
            {
                "display_id": display_id,
                "model_id": real_id,
                "category": cat,
                "height_blocks": metrics.height_blocks,
                "width_blocks": metrics.width_blocks,
                "depth_blocks": metrics.depth_blocks,
                "steve_ratio_h": metrics.steve_ratio_h,
                "cube_count": metrics.cube_count,
            }
        )
        y_cur += row_hdr_h + tile + gap_y

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)
    return results


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render Wave v13.0 Vanilla 16x Block-Scale Reference Boards and All-87 Master Visual Grids."
    )
    parser.add_argument(
        "--panel-size",
        type=int,
        default=420,
        help="Square pixel resolution for each Vanilla 16x block-scale panel (default: 420).",
    )
    args = parser.parse_args(argv)

    t0 = time.monotonic()
    VANILLA_OUT_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    mc_textures = {
        "cobblestone": _load_mc_block_texture("cobblestone", (128, 128, 128)),
        "stone_bricks": _load_mc_block_texture("stone_bricks", (122, 122, 122)),
        "oak_planks": _load_mc_block_texture("oak_planks", (162, 130, 78)),
    }
    steve_textures = _make_steve_textures()

    master_items: List[Tuple[str, str, Tuple[int, int, int], np.ndarray, ScaleMetrics]] = []
    manifest_boards: List[Dict[str, Any]] = []

    for cat_key, cat_title, board_filename, badge_rgb, model_ids in CATEGORY_SPECS:
        cat_panels: List[Tuple[np.ndarray, ScaleMetrics]] = []
        cat_metrics_dicts: List[Dict[str, Any]] = []
        for idx, mid in enumerate(model_ids):
            yaw = 30.0 if cat_key in ("bosses", "pets_mounts_cosmetics") else 26.0
            pitch = 17.0 if cat_key != "weapons" else 13.0
            arr, metrics = render_vanilla_scale_panel(
                category=cat_key,
                model_id=mid,
                display_name=mid,
                mc_textures=mc_textures,
                steve_textures=steve_textures,
                panel_size=args.panel_size,
                yaw_deg=yaw,
                pitch_deg=pitch,
                include_steve=True,
                macro_zoom=False,
            )
            cat_panels.append((arr, metrics))
            cat_metrics_dicts.append(
                {
                    "model_id": metrics.model_id,
                    "width_blocks": metrics.width_blocks,
                    "height_blocks": metrics.height_blocks,
                    "depth_blocks": metrics.depth_blocks,
                    "steve_ratio_h": metrics.steve_ratio_h,
                    "cube_count": metrics.cube_count,
                }
            )
            if idx < 2:
                master_items.append((cat_key, cat_title, badge_rgb, arr, metrics))

        board_out = VANILLA_OUT_DIR / board_filename
        _compose_category_board(cat_key, cat_title, badge_rgb, cat_panels, board_out)
        manifest_boards.append(
            {
                "category": cat_key,
                "title": cat_title,
                "board_path": str(board_out),
                "models": cat_metrics_dicts,
            }
        )
        print(f"[v13_scale] Wrote {board_out}")

    master_board_path = REVIEWS_DIR / "v13_vanilla_16x_scale_board.png"
    _compose_master_scale_board(master_items, master_board_path)
    print(f"[v13_scale] Wrote {master_board_path}")

    all_87_path = REVIEWS_DIR / "all_87_v13_f01_grid.png"
    grid_meta = build_all_87_f01_grid(all_87_path)
    print(f"[v13_scale] Wrote {all_87_path} ({grid_meta['total_models']} models)")

    zoom_path = REVIEWS_DIR / "zoom_portal_v13.png"
    zoom_meta = build_zoom_portal_sheet(mc_textures, steve_textures, zoom_path)
    print(f"[v13_scale] Wrote {zoom_path} ({len(zoom_meta)} hero models)")

    manifest_path = VANILLA_OUT_DIR / "vanilla_scale_v13_manifest.json"
    manifest = {
        "version": "v13.0",
        "lighting": "standard_directional_skylight_zero_bloom",
        "ground_blocks_16x16": ["cobblestone", "stone_bricks", "oak_planks"],
        "steve_reference_px": [16, 32, 8],
        "category_boards": manifest_boards,
        "master_scale_board": str(master_board_path),
        "all_87_f01_grid": grid_meta,
        "zoom_portal_v13": {
            "output": str(zoom_path),
            "targets": zoom_meta,
        },
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="ascii")
    print(f"[v13_scale] Wrote {manifest_path} in {manifest['elapsed_sec']:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

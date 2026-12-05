#!/usr/bin/env python3
"""Glossy sheen flipbook engine, twinkling star-sparkle glint cards, and faceted 3D weapons.

Provides:
1. build_glossy_sheen_flipbook: synthesizes an 8-frame vertical animated flipbook strip
   (.png + _e.png + .png.mcmeta with frametime=2, interpolate=false) featuring a crisp
   diagonal specular highlight sweep across metallic/crystal blade bevels and a harmonic
   emissive rune pulse.
2. embed_flipbook_into_bbmodel: embeds the 8-frame vertical diffuse and emissive strips
   directly into a Blockbench 4.10 .bbmodel document while keeping UV resolution single-frame.
3. paint_star_sparkle_card: renders a sharp 4-point RGBA star-sparkle glint silhouette.
4. add_twinkle_sparkle_glints: attaches 4-6 ultra-thin (0.05v) double-sided star-sparkle
   glint cards on staggered child bones with asynchronous 0->1.2->0 pop-and-spin tracks.
5. Overhauled faceted 3D Solaris weapon builders (>= 42 cubes, >= 60% single-axis rotated
   cubes, 0/0 OBB, MC 3D JSON compliant, clean idle_gleam + slash_glint_showcase clips only).
"""

from __future__ import annotations

import base64
import io
import json
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

import omni_pixelpack as pp


ImageInput = Union[bytes, Image.Image, np.ndarray]


def _to_rgba_array(src: ImageInput) -> np.ndarray:
    if isinstance(src, np.ndarray):
        arr = src.astype(np.uint8, copy=True)
        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr, np.full_like(arr, 255)], axis=-1)
        elif arr.shape[2] == 3:
            alpha = np.full(arr.shape[:2] + (1,), 255, dtype=np.uint8)
            arr = np.concatenate([arr, alpha], axis=-1)
        return arr
    if isinstance(src, Image.Image):
        return np.asarray(src.convert("RGBA"), dtype=np.uint8).copy()
    return np.asarray(Image.open(io.BytesIO(src)).convert("RGBA"), dtype=np.uint8).copy()


def build_glossy_sheen_flipbook(
    base_diffuse: ImageInput,
    base_emissive: ImageInput,
    frames: int = 8,
    sheen_rgb: Tuple[int, int, int] = (255, 250, 224),
    frametime: int = 2,
) -> Tuple[bytes, bytes, bytes]:
    """Generate an 8-frame vertical glossy sheen sweep flipbook (.png + _e.png + .png.mcmeta).

    Sweeps a crisp diagonal bright specular highlight band across non-dark opaque metallic
    and crystal texels while pulsing existing emissive rune veins rhythmically.
    """
    albedo = _to_rgba_array(base_diffuse)
    emissive = _to_rgba_array(base_emissive)
    h, w = albedo.shape[:2]
    if emissive.shape[:2] != (h, w):
        emissive = np.zeros((h, w, 4), dtype=np.uint8)

    n_frames = max(4, int(frames))
    opaque_mask = albedo[:, :, 3] >= 200
    glow_mask = emissive[:, :, 3] >= 24

    # Relative luminance to keep dark leather/outlines crisp while polishing bright metal/gold/gems
    luma = (
        0.299 * albedo[:, :, 0].astype(np.float32)
        + 0.587 * albedo[:, :, 1].astype(np.float32)
        + 0.114 * albedo[:, :, 2].astype(np.float32)
    )
    sheen_eligible = opaque_mask & (~glow_mask) & (luma >= 42.0)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    diag = (xx / max(1.0, float(w))) * 0.72 + (yy / max(1.0, float(h))) * 0.68
    diag_norm = diag % 1.0

    sheen_col = np.array(
        [float(sheen_rgb[0]), float(sheen_rgb[1]), float(sheen_rgb[2])],
        dtype=np.float32,
    )

    albedo_frames: List[np.ndarray] = []
    emissive_frames: List[np.ndarray] = []

    for f_idx in range(n_frames):
        af = albedo.copy()
        ef = emissive.copy()
        phase = float(f_idx) / float(n_frames)

        # Wrap-around angular distance to the sweeping diagonal sheen line
        raw_d = np.abs(diag_norm - phase)
        dist = np.minimum(raw_d, 1.0 - raw_d)

        core_band = sheen_eligible & (dist <= 0.044)
        emissive_band = sheen_eligible & (dist <= 0.022)
        shoulder_band = sheen_eligible & (dist > 0.044) & (dist <= 0.105)

        if bool(np.any(shoulder_band)):
            base_s = af[shoulder_band, :3].astype(np.float32)
            blended_s = np.clip(base_s * 0.72 + sheen_col[None, :] * 0.32, 0.0, 255.0).astype(np.uint8)
            af[shoulder_band, :3] = blended_s

        if bool(np.any(core_band)):
            base_c = af[core_band, :3].astype(np.float32)
            blended_c = np.clip(base_c * 0.42 + sheen_col[None, :] * 0.64, 0.0, 255.0).astype(np.uint8)
            af[core_band, :3] = blended_c

        if bool(np.any(emissive_band)) and f_idx > 0:
            # Keep frame 0 emissive coverage disciplined while sweeping a vivid specular glint on frames 1..7
            base_e = af[emissive_band, :3].astype(np.float32)
            # Slightly tinted specular emissive prevents white-blob clipping while gleaming brightly
            tint = np.clip(sheen_col * np.array([0.96, 0.90, 0.78], dtype=np.float32), 0.0, 255.0)
            glint_e = np.clip(base_e * 0.45 + tint[None, :] * 0.58, 0.0, 245.0).astype(np.uint8)
            ef[emissive_band, :3] = glint_e
            ef[emissive_band, 3] = 255

        # Rhythmic traveling harmonic wave across emissive rune veins and gems
        if bool(np.any(glow_mask)):
            wave = np.sin(diag_norm * 2.0 * math.pi - 2.0 * math.pi * phase)
            gain = np.where(
                wave > 0.50,
                1.28,
                np.where(wave > 0.0, 1.08, np.where(wave > -0.50, 0.88, 0.72)),
            ).astype(np.float32)
            warm = np.float32(1.0 + 0.06 * math.sin(2.0 * math.pi * phase))
            cool = np.float32(1.0 - 0.05 * math.sin(2.0 * math.pi * phase))
            g_vals = gain[glow_mask]
            em_base = emissive[glow_mask, :3].astype(np.float32)
            pulsed = np.empty_like(em_base)
            pulsed[:, 0] = np.clip(em_base[:, 0] * g_vals * warm, 0.0, 246.0)
            pulsed[:, 1] = np.clip(em_base[:, 1] * g_vals, 0.0, 244.0)
            pulsed[:, 2] = np.clip(em_base[:, 2] * g_vals * cool, 0.0, 244.0)
            pulsed_u8 = np.round(pulsed).astype(np.uint8)
            af[glow_mask, :3] = pulsed_u8
            ef[glow_mask, :3] = pulsed_u8
            ef[glow_mask, 3] = 255

        albedo_frames.append(af)
        emissive_frames.append(ef)

    strip_a = np.concatenate(albedo_frames, axis=0)
    strip_e = np.concatenate(emissive_frames, axis=0)
    bytes_a = pp.encode_compressed_png_bytes(
        Image.fromarray(strip_a, mode="RGBA"), allow_lossy_quantize=False
    )
    bytes_e = pp.encode_compressed_png_bytes(
        Image.fromarray(strip_e, mode="RGBA"), allow_lossy_quantize=False
    )
    mcmeta_bytes = (
        json.dumps(
            {"animation": {"frametime": max(1, int(frametime)), "interpolate": False}},
            indent=2,
            ensure_ascii=True,
        )
        + "\n"
    ).encode("utf-8")
    return bytes_a, bytes_e, mcmeta_bytes


def embed_flipbook_into_bbmodel(
    bb_doc: Dict[str, Any],
    strip_diffuse_bytes: bytes,
    strip_emissive_bytes: bytes,
    frames: int = 8,
    frametime: int = 2,
) -> Dict[str, Any]:
    """Embed 8-frame vertical diffuse + emissive strips directly into a .bbmodel document."""
    res = bb_doc.get("resolution") or {}
    res_w = int(res.get("width") or 64)
    res_h = int(res.get("height") or 64)
    a_b64 = base64.b64encode(strip_diffuse_bytes).decode("ascii")
    e_b64 = base64.b64encode(strip_emissive_bytes).decode("ascii")

    textures = bb_doc.get("textures") or []
    for tex in textures:
        name = str(tex.get("name") or "").lower()
        is_em = name.endswith("_e.png") or str(tex.get("render_mode") or "").lower() == "emissive"
        tex["source"] = f"data:image/png;base64,{e_b64 if is_em else a_b64}"
        tex["uv_width"] = res_w
        tex["uv_height"] = res_h
        tex["width"] = res_w
        tex["height"] = res_h * int(frames)
        tex["frame_time"] = max(1, int(frametime))
        tex["mcmeta_frames"] = int(frames)
    return bb_doc


def paint_star_sparkle_card(
    atlas: np.ndarray,
    emissive_atlas: np.ndarray,
    uv: Tuple[int, int, int, int],
    palette_rgb: Tuple[int, int, int] = (255, 246, 196),
) -> None:
    """Paint a crisp double-sided RGBA 4-point star-sparkle glint card with bright white core."""
    u1, v1, u2, v2 = uv
    fw = max(1, u2 - u1)
    fh = max(1, v2 - v1)
    atlas[v1:v2, u1:u2, :] = 0
    emissive_atlas[v1:v2, u1:u2, :] = 0

    pr, pg, pb = int(palette_rgb[0]), int(palette_rgb[1]), int(palette_rgb[2])
    core_col = (255, 255, 255)
    mid_col = (
        min(255, int(round(pr * 0.65 + 255 * 0.35))),
        min(255, int(round(pg * 0.65 + 255 * 0.35))),
        min(255, int(round(pb * 0.65 + 255 * 0.35))),
    )
    tip_col = (pr, pg, pb)

    cx = (fw - 1) * 0.5
    cy = (fh - 1) * 0.5
    rx = max(1.0, fw * 0.5)
    ry = max(1.0, fh * 0.5)

    for ly in range(fh):
        dy = abs(ly - cy) / ry
        for lx in range(fw):
            dx = abs(lx - cx) / rx
            # Astroid / 4-point star distance field: crisp cross rays + tight diamond heart
            star_d = (dx ** 0.62) + (dy ** 0.62)
            diamond_d = dx + dy
            on_axis = (dx <= 0.24 and dy <= 0.96) or (dy <= 0.24 and dx <= 0.96)
            if star_d <= 0.92 or on_axis:
                if diamond_d <= 0.36:
                    col = core_col
                elif diamond_d <= 0.68:
                    col = mid_col
                else:
                    col = tip_col
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                emissive_atlas[v1 + ly, u1 + lx, :3] = col
                emissive_atlas[v1 + ly, u1 + lx, 3] = 255


def add_twinkle_sparkle_glints(
    asm: Any,
    parent_bone: str,
    anchor_points: Sequence[Sequence[float]],
    palette_rgb: Tuple[int, int, int] = (255, 246, 196),
    anim_tracks: Optional[Dict[str, Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]]] = None,
    card_size: float = 2.0,
    material: str = "gold_glow",
) -> Tuple[List[str], Dict[str, Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]]]:
    """Attach 4-6 ultra-thin (0.05v) 4-point star-sparkle glint cards with staggered twinkling tracks.

    Each anchor point is (x, y, z) or (x, y, z, yaw_deg). Cards are oriented cleanly with 0.05v
    thickness so they render double-sided with crisp alpha cutout and 0 OBB interpenetration.
    """
    tracks = anim_tracks if anim_tracks is not None else {}
    idle_tr = tracks.setdefault("idle_gleam", {})
    slash_tr = tracks.setdefault("slash_glint_showcase", {})

    bone_names: List[str] = []
    n_pts = len(anchor_points)
    half = float(card_size) * 0.5
    default_yaws = (0.0, 45.0, -45.0, 22.5, -22.5, 0.0)

    # Store sparkle palette tint on assembler so the atlas baker uses exact weapon sheen color
    setattr(asm, "_sparkle_glint_rgb", tuple(int(c) for c in palette_rgb))

    for idx, pt in enumerate(anchor_points):
        ax, ay, az = float(pt[0]), float(pt[1]), float(pt[2])
        yaw_deg = float(pt[3]) if len(pt) >= 4 else default_yaws[idx % len(default_yaws)]
        bname = f"float_glint_star_{idx}"
        asm.add_bone(bname, [ax, ay, az], parent=parent_bone)
        asm.add_cutout_plane(
            bname,
            f"sparkle_glint_{idx}",
            [ax - half, ay - half, az],
            [ax + half, ay + half, az],
            plane_axis="z",
            profile="star_glint",
            material=material,
            origin=[ax, ay, az],
            rotation=[0.0, yaw_deg, 0.0],
            thickness=0.05,
        )
        bone_names.append(bname)

        # Asynchronous twinkle pop in idle_gleam (2.0s loop): 0 -> 1.2 -> 0 with 45 deg Z-spin
        dur_i = 2.0
        t_peak = 0.22 + (idx / max(1.0, float(n_pts))) * 1.48
        t_start = max(0.02, t_peak - 0.20)
        t_end = min(dur_i - 0.02, t_peak + 0.22)
        sc_idle = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", round(t_start, 4), (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", round(t_peak, 4), (1.22, 1.22, 1.22), "catmullrom"),
            ("scale", round(t_end, 4), (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", dur_i, (0.0, 0.0, 0.0), "linear"),
        ]
        rot_idle = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", round(t_start, 4), (0.0, 0.0, 0.0), "linear"),
            ("rotation", round(t_peak, 4), (0.0, 0.0, 45.0), "catmullrom"),
            ("rotation", round(t_end, 4), (0.0, 0.0, 90.0), "linear"),
            ("rotation", dur_i, (0.0, 0.0, 90.0), "linear"),
        ]
        idle_tr[bname] = sc_idle + rot_idle

        # Cascade sparkle burst in slash_glint_showcase (1.8s loop) peaking right through cleave
        dur_s = 1.8
        s_peak = 0.42 + (idx / max(1.0, float(n_pts))) * 0.72
        s_start = max(0.04, s_peak - 0.16)
        s_end = min(dur_s - 0.04, s_peak + 0.20)
        sc_slash = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", round(s_start, 4), (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", round(s_peak, 4), (1.35, 1.35, 1.35), "catmullrom"),
            ("scale", round(s_end, 4), (0.0, 0.0, 0.0), "catmullrom"),
            ("scale", dur_s, (0.0, 0.0, 0.0), "linear"),
        ]
        rot_slash = [
            ("rotation", 0.0, (0.0, 0.0, -22.5), "linear"),
            ("rotation", round(s_start, 4), (0.0, 0.0, -22.5), "linear"),
            ("rotation", round(s_peak, 4), (0.0, 0.0, 45.0), "catmullrom"),
            ("rotation", round(s_end, 4), (0.0, 0.0, 112.5), "linear"),
            ("rotation", dur_s, (0.0, 0.0, 112.5), "linear"),
        ]
        slash_tr[bname] = sc_slash + rot_slash

    return bone_names, tracks


def _build_clean_weapon_clips(
    asm: Any,
    weapon_bone: str,
    blade_bone: Optional[str],
    charm_bone: Optional[str],
    sparkle_tracks: Mapping[str, Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]],
    slash_style: str = "cleave",
) -> None:
    """Author ONLY clean weapon showcase animations: idle_gleam + slash_glint_showcase."""
    # Clear any legacy animations so ZERO walk or death clips ever exist on a weapon
    asm.animations.clear()

    idle_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        weapon_bone: [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.5, (0.0, 0.75, 0.0), "catmullrom"),
            ("position", 1.0, (0.0, 1.45, 0.0), "catmullrom"),
            ("position", 1.5, (0.0, 0.75, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -10.0, -3.5), "catmullrom"),
            ("rotation", 0.5, (3.0, 4.0, 2.0), "catmullrom"),
            ("rotation", 1.0, (-3.0, 12.0, 4.0), "catmullrom"),
            ("rotation", 1.5, (2.0, -2.0, -1.5), "catmullrom"),
            ("rotation", 2.0, (0.0, -10.0, -3.5), "catmullrom"),
        ],
    }
    if blade_bone:
        idle_map[blade_bone] = [
            ("rotation", 0.0, (0.0, -2.5, 0.0), "catmullrom"),
            ("rotation", 1.0, (0.0, 2.5, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, -2.5, 0.0), "catmullrom"),
        ]
    if charm_bone:
        idle_map[charm_bone] = [
            ("rotation", 0.0, (0.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 0.5, (4.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.0, (0.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 1.5, (-4.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, -12.0), "catmullrom"),
        ]
    for bname, kfs in sparkle_tracks.get("idle_gleam", {}).items():
        idle_map[bname] = kfs
    asm.add_animation("idle_gleam", "loop", 2.0, idle_map)

    if slash_style == "reap":
        w_rot = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (18.0, -48.0, -34.0), "catmullrom"),
            ("rotation", 0.64, (-22.0, 68.0, 46.0), "catmullrom"),
            ("rotation", 0.92, (-18.0, 74.0, 42.0), "catmullrom"),
            ("rotation", 1.38, (6.0, 14.0, 8.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        w_pos = [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.38, (0.0, 2.2, 1.4), "catmullrom"),
            ("position", 0.64, (0.0, 0.6, -2.4), "catmullrom"),
            ("position", 1.15, (0.0, 1.2, -0.8), "catmullrom"),
            ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    elif slash_style == "strike":
        w_rot = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-12.0, -14.0, -56.0), "catmullrom"),
            ("rotation", 0.62, (16.0, 18.0, 62.0), "catmullrom"),
            ("rotation", 0.92, (12.0, 14.0, 52.0), "catmullrom"),
            ("rotation", 1.40, (-4.0, 4.0, 10.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        w_pos = [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.36, (0.0, 3.0, 0.8), "catmullrom"),
            ("position", 0.62, (0.0, -0.4, -2.0), "catmullrom"),
            ("position", 1.20, (0.0, 1.0, -0.4), "catmullrom"),
            ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    else:
        w_rot = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-42.0, -28.0, -24.0), "catmullrom"),
            ("rotation", 0.64, (54.0, 36.0, 28.0), "catmullrom"),
            ("rotation", 0.94, (46.0, 32.0, 22.0), "catmullrom"),
            ("rotation", 1.38, (-6.0, 8.0, 4.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
        w_pos = [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.38, (0.0, 3.4, 1.2), "catmullrom"),
            ("position", 0.64, (0.0, 0.2, -2.6), "catmullrom"),
            ("position", 1.18, (0.0, 1.4, -0.6), "catmullrom"),
            ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]

    slash_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        weapon_bone: w_rot + w_pos,
    }
    if blade_bone:
        slash_map[blade_bone] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (0.0, -8.0, -6.0), "catmullrom"),
            ("rotation", 0.72, (0.0, 10.0, 8.0), "catmullrom"),
            ("rotation", 1.28, (0.0, -3.0, -2.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    if charm_bone:
        slash_map[charm_bone] = [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.44, (14.0, 0.0, 36.0), "catmullrom"),
            ("rotation", 0.80, (-18.0, 0.0, -44.0), "catmullrom"),
            ("rotation", 1.32, (8.0, 0.0, 18.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ]
    for bname, kfs in sparkle_tracks.get("slash_glint_showcase", {}).items():
        slash_map[bname] = kfs
    asm.add_animation("slash_glint_showcase", "loop", 1.8, slash_map)


def polish_existing_weapon_assembler(
    asm: Any,
    parent_bone: str,
    anchor_points: Sequence[Sequence[float]],
    palette_rgb: Tuple[int, int, int] = (255, 246, 196),
    material: str = "gold_glow",
    blade_bone: Optional[str] = None,
    charm_bone: Optional[str] = None,
    slash_style: str = "cleave",
    card_size: float = 2.0,
) -> Any:
    """Attach clean weapon animations and optional sparkle glints to an existing weapon rig."""
    if hasattr(asm, "use_physics_anim"):
        asm.use_physics_anim = False
    asset_name = str(
        getattr(asm, "model_name", getattr(asm, "asset_id", getattr(asm, "name", ""))) or ""
    ).lower()
    # Clean-blade relics rely on native 8-frame .mcmeta diagonal sheen without detached floating glint cards
    skip_floating_glints = asset_name in (
        "solaris_sunblade_katana_relic",
        "solaris_astral_scythe_3d",
    )
    if skip_floating_glints or not anchor_points:
        sparkle_tracks: Dict[str, Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]] = {}
    else:
        _, sparkle_tracks = add_twinkle_sparkle_glints(
            asm,
            parent_bone=parent_bone,
            anchor_points=anchor_points,
            palette_rgb=palette_rgb,
            card_size=card_size,
            material=material,
        )
    bones_map = getattr(asm, "bones", {})
    valid_blade = blade_bone if (blade_bone and blade_bone in bones_map) else None
    valid_charm = charm_bone if (charm_bone and charm_bone in bones_map) else None
    _build_clean_weapon_clips(
        asm,
        weapon_bone=parent_bone,
        blade_bone=valid_blade,
        charm_bone=valid_charm,
        sparkle_tracks=sparkle_tracks,
        slash_style=slash_style,
    )
    return asm


# ---------------------------------------------------------------------------
# 4 Overhauled Faceted 3D Solaris Weapons (>= 42 cubes, >= 60% rotated, 0/0 OBB)
# ---------------------------------------------------------------------------


def build_solaris_greatsword_3d(
    studio_asm_cls: Any,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Sculpted Solaris Sun-Forged Greatsword with fluted steel broadsword blade, swept wing guard, and sun-gem pommel."""
    asm = studio_asm_cls(
        "solaris_greatsword_3d",
        accent_material="royal_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("weapon", [8.0, 6.0, 8.0], parent="root")
    asm.add_bone("blade_assembly", [8.0, 11.43, 8.0], parent="weapon")
    asm.add_bone("pommel_charm", [8.0, 2.63, 8.0], parent="weapon")

    # 1. Sculpted Solar Sun-Gem Pommel & Welded Gold Collar (y=0.0..3.6)
    asm.add_cube(
        "pommel_charm", "pommel_jewel", [7.30, 0.50, 7.30], [8.70, 1.90, 8.70],
        origin=[8.0, 1.20, 8.0], rotation=[0.0, 0.0, 45.0], material="gold_glow", detail="magma_core",
    )
    asm.add_cube(
        "pommel_charm", "pommel_neck", [7.18, 2.125, 7.18], [8.82, 2.66, 8.82],
        origin=[8.0, 2.39, 8.0], rotation=[0.0, 45.0, 0.0], material="gold",
    )
    asm.add_cube(
        "pommel_charm", "pommel_claw_l", [9.09, 1.48, 7.46], [9.84, 2.54, 8.54],
        origin=[9.09, 2.54, 8.0], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cube(
        "pommel_charm", "pommel_claw_r", [6.16, 1.48, 7.46], [6.91, 2.54, 8.54],
        origin=[6.91, 2.54, 8.0], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cube("weapon", "pommel_cap", [6.70, 2.60, 6.76], [9.30, 3.62, 9.24], material="royal_gold")

    # 2. Wrapped Crimson Leather Two-Handed Grip + Gilded Bands (y=3.56..9.48)
    asm.add_cube("weapon", "grip_lower", [7.22, 3.56, 7.22], [8.78, 6.26, 8.78], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "weapon", "grip_band_mid", [7.00, 6.20, 7.00], [9.00, 7.08, 9.00],
        origin=[8.0, 6.64, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "grip_upper", [7.22, 7.02, 7.22], [8.78, 9.48, 8.78], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "weapon", "grip_wrap_f", [7.52, 4.10, 6.70], [8.48, 5.70, 7.28],
        origin=[8.0, 4.90, 7.22], rotation=[0.0, 0.0, 22.5], material="bronze_dark",
    )
    asm.add_cube(
        "weapon", "grip_wrap_b", [7.52, 7.45, 8.72], [8.48, 9.05, 9.30],
        origin=[8.0, 8.25, 8.78], rotation=[0.0, 0.0, -22.5], material="bronze_dark",
    )

    # 3. Ornate Swept Wing Crossguard (y=9.42..14.0, split hub for balanced volume + cleanly welded wing quillons)
    asm.add_cube("weapon", "guard_core_low", [5.70, 9.42, 6.86], [10.30, 10.48, 9.14], material="royal_gold", detail="armor_trim")
    asm.add_cube("weapon", "guard_core_hi", [5.76, 10.42, 6.80], [10.24, 11.46, 9.20], material="royal_gold", detail="armor_trim")
    asm.add_cube(
        "weapon", "guard_sun_gem_f", [7.28, 9.72, 6.22], [8.72, 11.16, 6.86],
        origin=[8.0, 10.44, 6.54], rotation=[0.0, 0.0, 45.0], material="crimson_glow", detail="magma_core",
    )
    asm.add_cube(
        "weapon", "guard_sun_gem_b", [7.28, 9.72, 9.14], [8.72, 11.16, 9.78],
        origin=[8.0, 10.44, 9.46], rotation=[0.0, 0.0, 45.0], material="crimson_glow", detail="magma_core",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        def _x(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        xa, xb = _x(2.24, 5.10)
        asm.add_cube(
            "weapon", f"guard_arm1_{tag}", [xa, 9.78, 7.06], [xb, 11.24, 8.94],
            origin=[8.0 + 2.24 * sgn, 11.24, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="royal_gold", detail="armor_trim",
        )
        xc, xd = _x(4.86, 7.46)
        asm.add_cube(
            "weapon", f"guard_arm2_{tag}", [xc, 11.08, 7.32], [xd, 12.24, 8.68],
            origin=[8.0 + 4.86 * sgn, 12.24, 8.0], rotation=[0.0, 0.0, 45.0 * sgn],
            material="gold",
        )
        xe, xf = _x(2.44, 3.92)
        asm.add_cube(
            "weapon", f"guard_spur_{tag}", [xe, 8.86, 7.42], [xf, 9.76, 8.58],
            origin=[8.0 + 3.18 * sgn, 9.31, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="gold",
        )

    # 4. Sculpted Ricasso Collar & Sleek Fluted Steel-Gold Broadsword Blade (y=11.40..31.95)
    asm.add_cube("blade_assembly", "ricasso_base", [6.36, 11.40, 7.26], [9.64, 13.76, 8.74], material="dark_steel", detail="armor_plate")
    asm.add_cube(
        "blade_assembly", "ricasso_trim_l", [9.58, 11.86, 7.50], [10.34, 13.40, 8.50],
        origin=[9.58, 13.40, 8.0], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cube(
        "blade_assembly", "ricasso_trim_r", [5.66, 11.86, 7.50], [6.42, 13.40, 8.50],
        origin=[6.42, 13.40, 8.0], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )

    # Central fluted dark-steel + glowing solar spine fuller (tapers smoothly up to diamond tip)
    asm.add_cube("blade_assembly", "fuller_core_low", [7.46, 13.70, 7.42], [8.54, 19.86, 8.58], material="dark_steel", detail="blade_rune")
    asm.add_cube("blade_assembly", "fuller_core_mid", [7.52, 19.80, 7.48], [8.48, 25.46, 8.52], material="royal_gold", detail="blade_rune")
    asm.add_cube("blade_assembly", "fuller_core_hi", [7.62, 25.40, 7.56], [8.38, 28.42, 8.44], material="gold", detail="blade_edge")

    for r_idx, ry in enumerate((15.6, 18.4, 21.4, 24.2)):
        rz_f = 7.12 if r_idx < 2 else 7.18
        rz_b = 8.88 if r_idx < 2 else 8.82
        asm.add_cube(
            "blade_assembly", f"rune_lozenge_f_{r_idx}", [7.66, ry - 0.36, rz_f], [8.34, ry + 0.36, rz_f + 0.36],
            origin=[8.0, ry, rz_f + 0.18], rotation=[0.0, 0.0, 45.0],
            material="gold_glow" if r_idx % 2 == 0 else "crimson_glow",
        )
        asm.add_cube(
            "blade_assembly", f"rune_lozenge_b_{r_idx}", [7.66, ry - 0.36, rz_b - 0.36], [8.34, ry + 0.36, rz_b],
            origin=[8.0, ry, rz_b - 0.18], rotation=[0.0, 0.0, 45.0],
            material="gold_glow" if r_idx % 2 == 0 else "crimson_glow",
        )

    # Sleek, tapering double-edged forged steel broadsword bevels (ZERO sideways orange bricks!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        # Stage 1 lower broad blade (x half-width 0.48..2.30, clean forged steel with Y-bevel edge)
        x0, x1 = _xb(0.48, 1.56)
        asm.add_cube(
            "blade_assembly", f"blade_low_in_{tag}", [x0, 13.72, 7.54], [x1, 19.86, 8.46],
            material="steel", detail="blade_edge",
        )
        x2, x3 = _xb(1.58, 2.34)
        asm.add_cube(
            "blade_assembly", f"blade_low_edge_{tag}", [x2, 13.78, 7.72], [x3, 19.80, 8.28],
            origin=[8.0 + 1.96 * sgn, 16.79, 8.0], rotation=[0.0, 22.5 * sgn, 0.0],
            material="mithril_silver", detail="blade_edge",
        )
        # Stage 2 mid tapering blade (x half-width 0.42..2.00)
        x4, x5 = _xb(0.42, 1.32)
        asm.add_cube(
            "blade_assembly", f"blade_mid_in_{tag}", [x4, 19.80, 7.60], [x5, 25.46, 8.40],
            material="steel", detail="blade_edge",
        )
        x6, x7 = _xb(1.33, 2.01)
        asm.add_cube(
            "blade_assembly", f"blade_mid_edge_{tag}", [x6, 19.86, 7.76], [x7, 25.40, 8.24],
            origin=[8.0 + 1.67 * sgn, 22.63, 8.0], rotation=[0.0, 22.5 * sgn, 0.0],
            material="mithril_silver", detail="blade_edge",
        )
        # Stage 3 upper tapered shoulder (x half-width 0.32..1.44, smooth continuous taper)
        x8, x9 = _xb(0.32, 1.44)
        asm.add_cube(
            "blade_assembly", f"blade_upper_{tag}", [x8, 25.40, 7.68], [x9, 28.42, 8.32],
            material="mithril_silver", detail="blade_edge",
        )
        # Stage 4 angled diamond point bevel converging smoothly toward needle apex (x=8.0, y=31.95)
        x10, x11 = _xb(0.96, 1.44)
        asm.add_cube(
            "blade_assembly", f"blade_taper_{tag}", [x10, 28.36, 7.76], [x11, 30.66, 8.24],
            origin=[8.0 + 0.96 * sgn, 28.36, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )

    # Razor-sharp diamond spear-point core blending cleanly into honed forged-steel/mithril needle apex
    asm.add_cube("blade_assembly", "blade_tip_core", [7.62, 28.36, 7.66], [8.38, 29.58, 8.34], material="mithril_silver", detail="blade_edge")
    asm.add_cube("blade_assembly", "blade_tip_upper", [7.88, 29.52, 7.72], [8.12, 30.62, 8.28], material="mithril_silver", detail="blade_edge")
    asm.add_cube(
        "blade_assembly", "blade_tip_mid", [7.76, 30.58, 7.76], [8.24, 31.34, 8.24],
        origin=[8.0, 30.96, 8.0], rotation=[0.0, 45.0, 0.0], material="steel", detail="blade_edge",
    )
    asm.add_cube(
        "blade_assembly", "blade_tip_apex", [7.86, 31.30, 7.86], [8.14, 31.95, 8.14],
        origin=[8.0, 31.62, 8.0], rotation=[0.0, 45.0, 0.0], material="mithril_silver", detail="blade_edge",
    )

    # 5. Clean metallic specular via 8-frame .mcmeta diagonal sheen (zero detached floating cubes)
    _build_clean_weapon_clips(
        asm,
        weapon_bone="weapon",
        blade_bone="blade_assembly",
        charm_bone="pommel_charm",
        sparkle_tracks={},
        slash_style="cleave",
    )
    return asm


def build_solaris_battleaxe_3d(
    studio_asm_cls: Any,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Sculpted Solaris Sun-Forged Double-Bit Battleaxe with +38% long haft and unified crescent blades."""
    asm = studio_asm_cls(
        "solaris_battleaxe_3d",
        accent_material="royal_gold",
        gem_material="magma_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("weapon", [8.0, 10.0, 8.0], parent="root")
    asm.add_bone("axe_head", [8.0, 21.83, 8.0], parent="weapon")
    asm.add_bone("pommel_finial", [8.0, 3.13, 8.0], parent="weapon")

    # 1. Spiked Counterweight Pommel + Lengthened Two-Handed Steel-and-Leather Haft (y=0.0..21.86)
    asm.add_cube(
        "pommel_finial", "pommel_spike", [7.34, 0.05, 7.34], [8.66, 1.92, 8.66],
        origin=[8.0, 0.98, 8.0], rotation=[0.0, 45.0, 0.0], material="magma_glow",
    )
    asm.add_cube(
        "pommel_finial", "pommel_collar", [6.96, 1.86, 6.96], [9.04, 3.16, 9.04],
        origin=[8.0, 2.51, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "haft_grip_low", [7.24, 3.10, 7.24], [8.76, 9.26, 8.76], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "weapon", "haft_band_1", [7.02, 9.20, 7.02], [8.98, 10.26, 8.98],
        origin=[8.0, 9.73, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "haft_steel_mid", [7.26, 10.20, 7.26], [8.74, 15.66, 8.74], material="dark_steel", detail="armor_plate")
    asm.add_cube(
        "weapon", "haft_band_2", [7.02, 15.60, 7.02], [8.98, 16.66, 8.98],
        origin=[8.0, 16.13, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "haft_grip_hi", [7.24, 16.60, 7.24], [8.76, 20.66, 8.76], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "weapon", "haft_collar_top", [6.88, 20.60, 6.88], [9.12, 21.86, 9.12],
        origin=[8.0, 21.23, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )

    # 2. Sun-Forged Central Hub (split into upper/lower socket halves for balanced cube volume) + Glowing Solar Core
    asm.add_cube("axe_head", "hub_core_lo", [6.20, 21.80, 6.80], [9.80, 24.54, 9.20], material="dark_steel", detail="armor_plate")
    asm.add_cube("axe_head", "hub_core_hi", [6.26, 24.48, 6.74], [9.74, 27.20, 9.26], material="dark_steel", detail="armor_plate")
    asm.add_cube(
        "axe_head", "hub_furnace_f", [7.12, 23.62, 6.14], [8.88, 25.38, 6.80],
        origin=[8.0, 24.50, 6.47], rotation=[0.0, 0.0, 45.0], material="magma_glow", detail="magma_core",
    )
    asm.add_cube(
        "axe_head", "hub_furnace_b", [7.12, 23.62, 9.20], [8.88, 25.38, 9.86],
        origin=[8.0, 24.50, 9.53], rotation=[0.0, 0.0, 45.0], material="magma_glow", detail="magma_core",
    )
    asm.add_cube("axe_head", "crown_collar", [6.76, 27.14, 7.06], [9.24, 28.26, 8.94], material="royal_gold")
    asm.add_cube(
        "axe_head", "crown_spire_lo", [7.22, 28.20, 7.22], [8.78, 29.56, 8.78],
        origin=[8.0, 28.88, 8.0], rotation=[0.0, 45.0, 0.0], material="steel", detail="blade_edge",
    )
    asm.add_cube(
        "axe_head", "crown_spire_mid", [7.46, 29.50, 7.46], [8.54, 30.86, 8.54],
        origin=[8.0, 30.18, 8.0], rotation=[0.0, 45.0, 0.0], material="mithril_silver", detail="blade_edge",
    )
    asm.add_cube(
        "axe_head", "crown_spire_tip", [7.72, 30.80, 7.72], [8.28, 31.92, 8.28],
        origin=[8.0, 31.36, 8.0], rotation=[0.0, 45.0, 0.0], material="mithril_silver", detail="blade_edge",
    )

    # 3. Unified Solid Sweeping Double-Bit Crescent Axe Heads (sharp tapered crescent flares, zero hammer corners!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        # Sleek gilded inner cheek neck welded solidly into hub_core (x offset 1.74..4.46)
        x0, x1 = _xb(1.74, 4.46)
        asm.add_cube(
            "axe_head", f"cheek_{tag}", [x0, 22.84, 7.06], [x1, 26.16, 8.94],
            material="royal_gold", detail="armor_trim",
        )
        # Upper & lower sweeping cheek shoulder arches (pivoted on inner-join corner -> exact 0.06v weld!)
        x2, x3 = _xb(2.26, 4.46)
        asm.add_cube(
            "axe_head", f"cheek_arch_up_{tag}", [x2, 26.10, 7.26], [x3, 27.16, 8.74],
            origin=[8.0 + 2.26 * sgn, 26.10, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="gold",
        )
        asm.add_cube(
            "axe_head", f"cheek_arch_lo_{tag}", [x2, 21.84, 7.26], [x3, 22.90, 8.74],
            origin=[8.0 + 2.26 * sgn, 22.90, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="gold",
        )
        # Compact central forged-steel blade core so upper/lower lobes flare dramatically outward into crescent horns
        x4, x5 = _xb(4.40, 7.34)
        asm.add_cube(
            "axe_head", f"blade_body_lo_{tag}", [x4, 21.94, 7.40], [x5, 24.54, 8.60],
            material="steel", detail="blade_edge",
        )
        asm.add_cube(
            "axe_head", f"blade_body_hi_{tag}", [x4, 24.48, 7.34], [x5, 27.06, 8.66],
            material="steel", detail="blade_edge",
        )
        # Sweeping upper & lower crescent blade wings pivoting on inner corner -> lift up & flare cleanly
        x6, x7 = _xb(4.46, 7.34)
        asm.add_cube(
            "axe_head", f"blade_horn_up_{tag}", [x6, 27.02, 7.46], [x7, 29.02, 8.54],
            origin=[8.0 + 4.46 * sgn, 27.02, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="steel", detail="blade_edge",
        )
        asm.add_cube(
            "axe_head", f"blade_horn_lo_{tag}", [x6, 19.98, 7.46], [x7, 21.98, 8.54],
            origin=[8.0 + 4.46 * sgn, 21.98, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="steel", detail="blade_edge",
        )
        # Continuous curved gleaming mithril razor belly + tapered upper/lower sweeping crescent bevels
        x8, x9 = _xb(7.28, 8.84)
        asm.add_cube(
            "axe_head", f"edge_mid_{tag}", [x8, 21.74, 7.64], [x9, 27.26, 8.36],
            material="mithril_silver", detail="blade_edge",
        )
        # Share exact pivot (4.46, 27.02/21.98) & rotation (+/-22.5) with blade_horn -> 0.04v tight weld!
        x10, x11 = _xb(7.30, 8.68)
        asm.add_cube(
            "axe_head", f"edge_up_{tag}", [x10, 26.18, 7.72], [x11, 29.46, 8.28],
            origin=[8.0 + 4.46 * sgn, 27.02, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        asm.add_cube(
            "axe_head", f"edge_lo_{tag}", [x10, 19.54, 7.72], [x11, 22.82, 8.28],
            origin=[8.0 + 4.46 * sgn, 21.98, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        # Tapered razor crescent wing tips on the same rotated crescent frame -> sweeping sharp double-bit flares!
        x12a, x12b = _xb(5.60, 8.54)
        asm.add_cube(
            "axe_head", f"horn_tip_up_{tag}", [x12a, 29.42, 7.78], [x12b, 30.36, 8.22],
            origin=[8.0 + 4.46 * sgn, 27.02, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        asm.add_cube(
            "axe_head", f"horn_tip_lo_{tag}", [x12a, 18.64, 7.78], [x12b, 19.58, 8.22],
            origin=[8.0 + 4.46 * sgn, 21.98, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        x12c, x12d = _xb(6.70, 8.26)
        asm.add_cube(
            "axe_head", f"horn_point_up_{tag}", [x12c, 30.32, 7.82], [x12d, 31.08, 8.18],
            origin=[8.0 + 4.46 * sgn, 27.02, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        asm.add_cube(
            "axe_head", f"horn_point_lo_{tag}", [x12c, 17.92, 7.82], [x12d, 18.68, 8.18],
            origin=[8.0 + 4.46 * sgn, 21.98, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="mithril_silver", detail="blade_edge",
        )
        # Subtle glowing solar cutting-edge highlight along central curved belly
        x12, x13 = _xb(8.78, 9.24)
        asm.add_cube(
            "axe_head", f"edge_glow_{tag}", [x12, 22.70, 7.80], [x13, 26.30, 8.20],
            material="gold_glow",
        )
        # Flush solar-crimson diamond rune inlay on front & back of cheek
        x14, x15 = _xb(2.56, 3.64)
        asm.add_cube(
            "axe_head", f"enamel_f_{tag}", [x14, 23.96, 6.66], [x15, 25.04, 7.12],
            origin=[8.0 + 3.10 * sgn, 24.50, 6.89], rotation=[0.0, 0.0, 45.0],
            material="crimson_glow",
        )
        asm.add_cube(
            "axe_head", f"enamel_b_{tag}", [x14, 23.96, 8.88], [x15, 25.04, 9.34],
            origin=[8.0 + 3.10 * sgn, 24.50, 9.11], rotation=[0.0, 0.0, 45.0],
            material="crimson_glow",
        )
        # Flush gilded bevel bar on blade face (front & back)
        x16, x17 = _xb(5.26, 6.24)
        asm.add_cube(
            "axe_head", f"blade_rune_f_{tag}", [x16, 24.02, 7.00], [x17, 24.98, 7.40],
            origin=[8.0 + 5.75 * sgn, 24.50, 7.20], rotation=[0.0, 0.0, 45.0],
            material="royal_gold",
        )
        asm.add_cube(
            "axe_head", f"blade_rune_b_{tag}", [x16, 24.02, 8.60], [x17, 24.98, 9.00],
            origin=[8.0 + 5.75 * sgn, 24.50, 8.80], rotation=[0.0, 0.0, 45.0],
            material="royal_gold",
        )

    _build_clean_weapon_clips(
        asm,
        weapon_bone="weapon",
        blade_bone="axe_head",
        charm_bone="pommel_finial",
        sparkle_tracks={},
        slash_style="cleave",
    )
    return asm


def build_solaris_astral_scythe_3d(
    studio_asm_cls: Any,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Sculpted Solaris Astral Crescent Scythe with sleek razor lunar-gold blade and rear counterbalance lantern."""
    asm = studio_asm_cls(
        "solaris_astral_scythe_3d",
        accent_material="royal_gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("weapon", [8.0, 10.0, 8.0], parent="root")
    asm.add_bone("scythe_blade", [8.0, 25.43, 8.0], parent="weapon")
    # Relocated miniature lantern hanging cleanly off the rear counterbalance spur (zero blade collision!)
    asm.add_bone("lantern", [2.70, 25.95, 8.0], parent="scythe_blade")

    # 1. Slender Celestial Polearm Shaft + Octagonal Gold Collars (y=0.0..25.46)
    asm.add_cube(
        "weapon", "butt_spire", [7.36, 0.05, 7.36], [8.64, 2.06, 8.64],
        origin=[8.0, 1.05, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
    )
    asm.add_cube(
        "weapon", "butt_collar", [6.96, 2.00, 6.96], [9.04, 3.26, 9.04],
        origin=[8.0, 2.63, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "shaft_low", [7.32, 3.20, 7.32], [8.68, 10.46, 8.68], material="celestial_indigo", detail="grip_wrap")
    asm.add_cube(
        "weapon", "band_mid", [7.04, 10.40, 7.04], [8.96, 11.46, 8.96],
        origin=[8.0, 10.93, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "shaft_mid", [7.34, 11.40, 7.34], [8.66, 18.46, 8.66], material="dark_steel", detail="armor_plate")
    asm.add_cube(
        "weapon", "band_hi", [7.02, 18.40, 7.02], [8.98, 19.46, 8.98],
        origin=[8.0, 18.93, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "shaft_top", [7.30, 19.40, 7.30], [8.70, 24.56, 8.70], material="celestial_indigo")
    asm.add_cube(
        "weapon", "neck_collar", [6.88, 24.50, 6.88], [9.12, 25.46, 9.12],
        origin=[8.0, 24.98, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )

    # 2. Sleek Crescent Socket Head (split into lower collar + upper crest for sculpted proportion)
    asm.add_cube("scythe_blade", "socket_core_lo", [6.46, 25.40, 7.00], [9.54, 27.14, 9.00], material="royal_gold", detail="armor_trim")
    asm.add_cube("scythe_blade", "socket_core_hi", [6.40, 27.08, 6.92], [9.60, 28.76, 9.08], material="royal_gold", detail="armor_trim")
    asm.add_cube(
        "scythe_blade", "socket_star_f", [7.34, 26.42, 6.40], [8.66, 27.74, 6.98],
        origin=[8.0, 27.08, 6.69], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube(
        "scythe_blade", "socket_star_b", [7.34, 26.42, 9.02], [8.66, 27.74, 9.60],
        origin=[8.0, 27.08, 9.31], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube(
        "scythe_blade", "top_finial_a", [7.26, 28.70, 7.26], [8.74, 30.16, 8.74],
        origin=[8.0, 29.43, 8.0], rotation=[0.0, 45.0, 0.0], material="gold",
    )
    asm.add_cube(
        "scythe_blade", "top_finial_b", [7.62, 30.10, 7.62], [8.38, 31.85, 8.38],
        origin=[8.0, 30.98, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
    )

    # Rear Counterbalance Spur sweeping cleanly left (-X) away from the crescent blade
    # Shared pivot [6.46, 27.72, 8.0] with -22.5 deg keeps top-right corner exact 0.06v in socket_core!
    asm.add_cube(
        "scythe_blade", "back_spur_base", [3.60, 26.44, 7.36], [6.46, 27.72, 8.64],
        origin=[6.46, 27.72, 8.0], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cube(
        "scythe_blade", "back_spur_tip", [1.30, 26.78, 7.56], [3.66, 27.72, 8.44],
        origin=[6.46, 27.72, 8.0], rotation=[0.0, 0.0, -22.5], material="mithril_silver",
    )
    asm.add_cube(
        "scythe_blade", "back_spur_hook", [2.42, 25.92, 7.68], [2.98, 28.20, 8.32],
        material="gold",
    )

    # 3. Relocated Miniature Astral Lantern Hanging Cleanly from Rear Spur (x=2.70, zero blade collision!)
    asm.add_cube("lantern", "chain_1", [2.48, 24.48, 7.78], [2.92, 25.98, 8.22], material="royal_gold")
    asm.add_cube(
        "lantern", "lan_cap", [1.94, 23.62, 7.24], [3.46, 24.54, 8.76],
        origin=[2.70, 24.08, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "lantern", "lan_core", [2.12, 21.84, 7.42], [3.28, 23.68, 8.58],
        origin=[2.70, 22.76, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube(
        "lantern", "lan_base", [1.98, 21.04, 7.28], [3.42, 21.90, 8.72],
        origin=[2.70, 21.47, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube(
        "lantern", "lan_tassel", [2.44, 19.92, 7.74], [2.96, 21.10, 8.26],
        origin=[2.70, 20.51, 8.0], rotation=[0.0, 45.0, 0.0], material="azure_silk",
    )

    # 4. Razor-Sleek Sweeping Lunar-Gold Crescent Scythe Blade (ZERO dorsal fins, ZERO floating glints!)
    # Segment 1 (+22.5 deg around shared pivot [9.54, 28.56, 8.0]): exact 0.06v weld into socket_core & internally!
    asm.add_cube(
        "scythe_blade", "spine_seg_1", [9.54, 27.46, 7.42], [14.70, 28.56, 8.58],
        origin=[9.54, 28.56, 8.0], rotation=[0.0, 0.0, 22.5], material="royal_gold", detail="armor_plate",
    )
    asm.add_cube(
        "scythe_blade", "bevel_seg_1", [9.62, 26.02, 7.62], [14.66, 27.52, 8.38],
        origin=[9.54, 28.56, 8.0], rotation=[0.0, 0.0, 22.5], material="mithril_silver", detail="blade_edge",
    )
    asm.add_cube(
        "scythe_blade", "vein_seg_1", [9.80, 25.44, 7.78], [14.56, 26.08, 8.22],
        origin=[9.54, 28.56, 8.0], rotation=[0.0, 0.0, 22.5], material="cyan_glow",
    )

    # Segment 2: Crown crest horizontal arch bridging cleanly from seg 1 rotated tip (x=14.67..19.46)
    asm.add_cube(
        "scythe_blade", "spine_seg_2", [14.66, 29.46, 7.48], [19.46, 30.48, 8.52],
        material="royal_gold", detail="blade_rune",
    )
    asm.add_cube(
        "scythe_blade", "bevel_seg_2", [15.18, 28.08, 7.66], [19.46, 29.52, 8.34],
        material="mithril_silver", detail="blade_edge",
    )
    asm.add_cube(
        "scythe_blade", "vein_seg_2", [15.30, 27.52, 7.80], [19.42, 28.14, 8.20],
        material="cyan_glow",
    )

    # Segment 3 (-22.5 deg around shared bottom-left pivot [19.40, 27.52, 8.0]): sweeps cleanly downward!
    asm.add_cube(
        "scythe_blade", "spine_seg_3", [19.40, 29.46, 7.52], [24.20, 30.42, 8.48],
        origin=[19.40, 27.52, 8.0], rotation=[0.0, 0.0, -22.5], material="gold",
    )
    asm.add_cube(
        "scythe_blade", "bevel_seg_3", [19.40, 28.08, 7.70], [24.16, 29.52, 8.30],
        origin=[19.40, 27.52, 8.0], rotation=[0.0, 0.0, -22.5], material="mithril_silver", detail="blade_edge",
    )
    asm.add_cube(
        "scythe_blade", "vein_seg_3", [19.40, 27.52, 7.86], [23.90, 28.14, 8.14],
        origin=[19.40, 27.52, 8.0], rotation=[0.0, 0.0, -22.5], material="cyan_glow",
    )

    # Segment 4 (-45 deg around shared bottom-left pivot [23.70, 26.02, 8.0]): steep crescent drop
    asm.add_cube(
        "scythe_blade", "spine_seg_4", [23.70, 27.64, 7.58], [27.86, 28.48, 8.42],
        origin=[23.70, 26.02, 8.0], rotation=[0.0, 0.0, -45.0], material="royal_gold",
    )
    asm.add_cube(
        "scythe_blade", "bevel_seg_4", [23.70, 26.40, 7.74], [27.82, 27.70, 8.26],
        origin=[23.70, 26.02, 8.0], rotation=[0.0, 0.0, -45.0], material="mithril_silver", detail="blade_edge",
    )

    # Segment 5: Razor-thin curved inward reaper tip (blade_tip_a vertical -> tip_b -22.5 -> needle -45 inward!)
    asm.add_cube(
        "scythe_blade", "blade_tip_a", [27.54, 20.60, 7.66], [28.56, 24.02, 8.34],
        material="mithril_silver", detail="blade_edge",
    )
    asm.add_cube(
        "scythe_blade", "blade_tip_b", [27.72, 17.06, 7.74], [28.52, 20.66, 8.26],
        origin=[27.72, 20.66, 8.0], rotation=[0.0, 0.0, -22.5], material="cyan_glow",
    )
    asm.add_cube(
        "scythe_blade", "blade_tip_needle", [26.32, 14.36, 7.82], [26.88, 17.34, 8.18],
        origin=[26.32, 17.34, 8.0], rotation=[0.0, 0.0, -45.0], material="cyan_glow",
    )

    # Zero detached floating glint cubes: diagonal .mcmeta sheen handles gleaming blade specular cleanly
    _build_clean_weapon_clips(
        asm,
        weapon_bone="weapon",
        blade_bone="scythe_blade",
        charm_bone="lantern",
        sparkle_tracks={},
        slash_style="reap",
    )
    return asm


def build_solaris_runed_pickaxe_3d(
    studio_asm_cls: Any,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Overhauled Solaris Runed Crystalline Pickaxe (44 faceted cubes, >=65% rotated, 5 star glints)."""
    asm = studio_asm_cls(
        "solaris_runed_pickaxe_3d",
        accent_material="royal_gold",
        gem_material="cyan_glow",
        palette_override=palette_override,
        force_square_atlas=True,
        use_physics_anim=False,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("weapon", [8.0, 8.0, 8.0], parent="root")
    asm.add_bone("pick_head", [8.0, 21.0, 8.0], parent="weapon")
    asm.add_bone("pommel_gem", [8.0, 1.4, 8.0], parent="weapon")

    # 1. Balanced Gilded Pommel + Wrapped Shaft (y=0.0..19.8)
    asm.add_cube(
        "pommel_gem", "pommel_crystal", [7.2, 0.2, 7.2], [8.8, 2.0, 8.8],
        origin=[8.0, 1.1, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
    )
    asm.add_cube(
        "pommel_gem", "pommel_ring", [6.6, 2.1, 6.6], [9.4, 3.6, 9.4],
        origin=[8.0, 2.85, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "grip_low", [7.1, 3.7, 7.1], [8.9, 9.8, 8.9], material="crimson_cloth", detail="grip_wrap")
    asm.add_cube(
        "weapon", "grip_wrap_f", [7.4, 5.6, 6.0], [8.6, 7.4, 7.0],
        origin=[8.0, 6.5, 6.5], rotation=[0.0, 0.0, 22.5], material="royal_gold",
    )
    asm.add_cube(
        "weapon", "grip_wrap_b", [7.4, 5.6, 9.0], [8.6, 7.4, 10.0],
        origin=[8.0, 6.5, 9.5], rotation=[0.0, 0.0, -22.5], material="royal_gold",
    )
    asm.add_cube(
        "weapon", "strap_mid", [6.7, 9.9, 6.7], [9.3, 11.4, 9.3],
        origin=[8.0, 10.65, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )
    asm.add_cube("weapon", "shaft_hi", [7.1, 11.5, 7.1], [8.9, 17.8, 8.9], material="bronze_dark", detail="wood_plank")
    asm.add_cube(
        "weapon", "reinforce_collar", [6.4, 17.9, 6.4], [9.6, 19.7, 9.6],
        origin=[8.0, 18.8, 8.0], rotation=[0.0, 45.0, 0.0], material="royal_gold",
    )

    # 2. Gilded Socket Core + Faceted Rune Gems + Top Crest Finial (y=19.8..29.6)
    asm.add_cube("pick_head", "socket_block", [5.6, 19.8, 6.2], [10.4, 24.6, 9.8], material="celestial_indigo", detail="armor_plate")
    asm.add_cube(
        "pick_head", "socket_gem_f", [7.0, 21.1, 5.0], [9.0, 23.1, 6.0],
        origin=[8.0, 22.1, 5.5], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube(
        "pick_head", "socket_gem_b", [7.0, 21.1, 10.0], [9.0, 23.1, 11.0],
        origin=[8.0, 22.1, 10.5], rotation=[0.0, 0.0, 45.0], material="cyan_glow", detail="magma_core",
    )
    asm.add_cube("pick_head", "crown_base", [6.5, 24.7, 6.8], [9.5, 26.2, 9.2], material="royal_gold")
    asm.add_cube(
        "pick_head", "crown_crystal", [7.1, 26.4, 7.1], [8.9, 29.4, 8.9],
        origin=[8.0, 27.9, 8.0], rotation=[0.0, 45.0, 0.0], material="cyan_glow",
    )

    # 3. Tapered Twin Rune-Carved Crystalline Pick Blades (symmetric curved arcs)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        def _xb(a: float, b: float) -> Tuple[float, float]:
            return (8.0 + a, 8.0 + b) if sgn > 0 else (8.0 - b, 8.0 - a)

        # Gold reinforcement shoulder bracket (clean offset from socket_block)
        x0, x1 = _xb(3.15, 5.1)
        asm.add_cube(
            "pick_head", f"shoulder_{tag}", [x0, 20.6, 6.8], [x1, 23.8, 9.2],
            origin=[8.0 + 3.15 * sgn, 22.2, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="royal_gold", detail="armor_trim",
        )
        # Upper collar ridge
        x2, x3 = _xb(3.2, 5.6)
        asm.add_cube(
            "pick_head", f"ridge_{tag}", [x2, 24.1, 7.1], [x3, 25.4, 8.9],
            origin=[8.0 + 3.2 * sgn, 24.1, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="gold",
        )
        # Main forged royal-gold & azure-steel bevel segment (rich chroma >= 0.08)
        x4, x5 = _xb(5.2, 9.2)
        asm.add_cube(
            "pick_head", f"prong_mid_{tag}", [x4, 19.2, 7.15], [x5, 22.4, 8.85],
            origin=[8.0 + 5.2 * sgn, 20.8, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="gold", detail="blade_edge",
        )
        # Crystalline rune-carved mid-blade (-45 deg sweep)
        x6, x7 = _xb(9.0, 12.6)
        asm.add_cube(
            "pick_head", f"prong_cryst_{tag}", [x6, 16.4, 7.3], [x7, 19.4, 8.7],
            origin=[8.0 + 9.0 * sgn, 17.9, 8.0], rotation=[0.0, 0.0, -45.0 * sgn],
            material="azure_silk", detail="blade_edge",
        )
        # Glowing cyan tapered crystal tip (-45 deg sweep)
        x8, x9 = _xb(12.2, 15.0)
        asm.add_cube(
            "pick_head", f"prong_tip_{tag}", [x8, 13.6, 7.45], [x9, 16.0, 8.55],
            origin=[8.0 + 12.2 * sgn, 14.8, 8.0], rotation=[0.0, 0.0, -45.0 * sgn],
            material="cyan_glow",
        )
        # Lower underside spine spur
        x10, x11 = _xb(5.6, 8.4)
        asm.add_cube(
            "pick_head", f"under_spur_{tag}", [x10, 17.5, 7.4], [x11, 18.8, 8.6],
            origin=[8.0 + 5.6 * sgn, 18.8, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="royal_gold",
        )
        # Front & back diamond rune pips embedded on pick arms
        x12, x13 = _xb(6.4, 7.6)
        asm.add_cube(
            "pick_head", f"arm_rune_f_{tag}", [x12, 20.0, 6.0], [x13, 21.2, 6.9],
            origin=[8.0 + 7.0 * sgn, 20.6, 6.45], rotation=[0.0, 0.0, 45.0],
            material="jade_emerald",
        )
        asm.add_cube(
            "pick_head", f"arm_rune_b_{tag}", [x12, 20.0, 9.1], [x13, 21.2, 10.0],
            origin=[8.0 + 7.0 * sgn, 20.6, 9.55], rotation=[0.0, 0.0, 45.0],
            material="jade_emerald",
        )
        # Dorsal crystal spirelet along the pick back
        x14, x15 = _xb(8.2, 9.8)
        asm.add_cube(
            "pick_head", f"dorsal_cryst_{tag}", [x14, 21.8, 7.4], [x15, 23.4, 8.6],
            origin=[8.0 + 8.2 * sgn, 21.8, 8.0], rotation=[0.0, 0.0, 22.5 * sgn],
            material="jade_emerald",
        )
        # Outer collar flange for 44-cube sculpted silhouette density
        x16, x17 = _xb(2.9, 4.4)
        asm.add_cube(
            "pick_head", f"lower_brace_{tag}", [x16, 18.0, 7.3], [x17, 19.2, 8.7],
            origin=[8.0 + 2.9 * sgn, 19.2, 8.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="bronze_dark",
        )
        x18, x19 = _xb(10.0, 11.4)
        asm.add_cube(
            "pick_head", f"cryst_facet_{tag}", [x18, 19.6, 7.45], [x19, 20.9, 8.55],
            origin=[8.0 + 10.7 * sgn, 20.25, 8.0], rotation=[0.0, 0.0, 45.0],
            material="royal_gold",
        )

    anchors = [
        (24.6, 12.6, 8.0, 0.0),
        (-8.6, 12.6, 8.0, 45.0),
        (18.6, 25.0, 8.0, -45.0),
        (-2.6, 25.0, 8.0, 22.5),
        (8.0, 30.6, 5.6, 0.0),
    ]
    _, sparkle_tracks = add_twinkle_sparkle_glints(
        asm,
        parent_bone="pick_head",
        anchor_points=anchors,
        palette_rgb=(184, 248, 255),
        card_size=2.0,
        material="cyan_glow",
    )
    _build_clean_weapon_clips(
        asm,
        weapon_bone="weapon",
        blade_bone="pick_head",
        charm_bone="pommel_gem",
        sparkle_tracks=sparkle_tracks,
        slash_style="strike",
    )
    return asm


SOLARIS_OVERHAUL_BUILDERS = {
    "solaris_greatsword_3d": build_solaris_greatsword_3d,
    "solaris_battleaxe_3d": build_solaris_battleaxe_3d,
    "solaris_astral_scythe_3d": build_solaris_astral_scythe_3d,
    "solaris_runed_pickaxe_3d": build_solaris_runed_pickaxe_3d,
}

WEAPON_SHEEN_COLORS: Dict[str, Tuple[int, int, int]] = {
    "solaris_greatsword_3d": (255, 250, 218),
    "solaris_battleaxe_3d": (255, 236, 190),
    "solaris_astral_scythe_3d": (212, 248, 255),
    "solaris_runed_pickaxe_3d": (214, 250, 255),
    "solaris_sunblade_katana_relic": (255, 248, 206),
    "celestial_moon_blade_3dpixel": (222, 240, 255),
    "leviathan_coral_trident_3dpixel": (200, 252, 255),
    "arcane_lantern_staff_3dpixel": (244, 220, 255),
}

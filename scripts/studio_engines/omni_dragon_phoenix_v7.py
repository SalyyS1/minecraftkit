#!/usr/bin/env python3
"""Majestic Anti-Lizard Dragons and Hovering Immortal Phoenix Builders (v7).

Rebuilds the four mythical aerial/serpentine bosses with faceted organic anatomy:
  1. crimson_phoenix_boss: Hovering upright (+50 deg) firebird with narrow
     chamfered breast keel, broad 3-tier parabolic feathered wings, and 5 ribbon tails.
  2. infernal_elder_dragon: Elevated predator (+21 deg) volcanic wyrm with
     4-segment S-neck, wedge skull, continuous 4-finger bat-spar wings, and 7-seg tail.
  3. obsidian_frost_predator_dragon: Sleek glacial obsidian-crystal wyvern-dragon
     with faceted crystal ribcage, antler-horns, frost-spar wings, and cryo lance.
  4. celestial_serpent_dragon: Round-bodied octagonal 12-segment eastern cloud
     shenlong with whiskers, branching antlers, eagle claws, and lustre orb helix.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_anim_engine as anim_engine
import omni_bb_renderer as bb_renderer
import omni_corpus
import omni_model_judge as model_judge


V7_ASSET_IDS: Tuple[str, ...] = (
    "crimson_phoenix_boss",
    "infernal_elder_dragon",
    "obsidian_frost_predator_dragon",
    "celestial_serpent_dragon",
)


def _resolve_assembler_cls(assembler_cls: Optional[type]) -> type:
    if assembler_cls is not None:
        return assembler_cls
    import omni_blockbench_studio as studio

    return studio.StudioAssembler


# ---------------------------------------------------------------------------
# Animation Track Helpers (Catmull-Rom Dynamics, Phase Lag, Zero VFX Leaks)
# ---------------------------------------------------------------------------


def _kfs_to_tuples(
    kfs: Sequence[Mapping[str, Any]],
) -> List[Tuple[str, float, Tuple[float, float, float], str]]:
    out: List[Tuple[str, float, Tuple[float, float, float], str]] = []
    for kf in kfs:
        ch = str(kf["channel"])
        t = round(float(kf["time"]), 4)
        dp = kf["data_points"][0]
        vec = (
            round(float(dp["x"]), 4),
            round(float(dp["y"]), 4),
            round(float(dp["z"]), 4),
        )
        interp = str(kf.get("interpolation", "catmullrom"))
        out.append((ch, t, vec, interp))
    return out


def _add_tracks_to_anim(
    tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]],
    bone_name: str,
    entries: Sequence[Tuple[str, float, Tuple[float, float, float], str]],
) -> None:
    tracks.setdefault(bone_name, []).extend(entries)


def _hide_vfx_bones(
    tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]],
    vfx_bones: Sequence[str],
    duration: float,
) -> None:
    dur = round(float(duration), 4)
    for bn in vfx_bones:
        tracks[bn] = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("scale", dur, (0.0, 0.0, 0.0), "linear"),
        ]


def _pulse_vfx_scale(
    t_on: float,
    t_peak: float,
    t_hold: float,
    t_off: float,
    duration: float,
    peak: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> List[Tuple[str, float, Tuple[float, float, float], str]]:
    dur = round(float(duration), 4)
    kfs: List[Tuple[str, float, Tuple[float, float, float], str]] = [
        ("scale", 0.0, (0.0, 0.0, 0.0), "linear"),
        ("scale", round(t_on, 4), (0.0, 0.0, 0.0), "linear"),
        ("scale", round(t_peak, 4), peak, "linear"),
    ]
    if t_hold > t_peak + 0.02:
        kfs.append(("scale", round(t_hold, 4), peak, "linear"))
    kfs.append(("scale", round(t_off, 4), (0.0, 0.0, 0.0), "linear"))
    if dur > t_off + 0.01:
        kfs.append(("scale", dur, (0.0, 0.0, 0.0), "linear"))
    return kfs


def _wave_chain_tuples(
    bones: Sequence[str],
    duration: float,
    freq_cycles: float = 1.0,
    base_amp_deg: float = 8.0,
    tip_amp_deg: float = 20.0,
    phase_lag_deg: float = 40.0,
    axis: str = "y",
    secondary_axis: Optional[str] = "x",
    secondary_scale: float = 0.35,
    samples: int = 13,
    initial_phase_deg: float = 0.0,
    anim_name: str = "idle",
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    raw = anim_engine.generate_traveling_wave_chain(
        list(bones),
        duration=duration,
        freq_cycles=freq_cycles,
        base_amp_deg=base_amp_deg,
        tip_amp_deg=tip_amp_deg,
        phase_lag_deg=phase_lag_deg,
        axis=axis,
        secondary_axis=secondary_axis,
        secondary_scale=secondary_scale,
        samples=samples,
        initial_phase_deg=initial_phase_deg,
        anim_name=anim_name,
    )
    return {bn: _kfs_to_tuples(kfs) for bn, kfs in raw.items()}


def _sample_keyed_curve(
    pts: Sequence[Tuple[float, Tuple[float, float, float]]],
    channel: str = "rotation",
    interp: str = "catmullrom",
) -> List[Tuple[str, float, Tuple[float, float, float], str]]:
    return [
        (
            channel,
            round(float(t), 4),
            (round(float(v[0]), 3), round(float(v[1]), 3), round(float(v[2]), 3)),
            interp,
        )
        for t, v in pts
    ]


def _xw(a: float, b: float, sgn: float) -> Tuple[float, float]:
    return (a, b) if sgn > 0.0 else (-b, -a)


# ---------------------------------------------------------------------------
# Sculpting Primitives & Tight-Seam Same-Bone OBB SAT Clearance Solver
# ---------------------------------------------------------------------------


def _add_bevel_plate(
    asm: Any,
    bone: str,
    name: str,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rotation: Tuple[float, float, float],
    material: str,
    detail: str = "plain",
    origin: Optional[Tuple[float, float, float]] = None,
) -> None:
    cx, cy, cz = center
    sx, sy, sz = size
    f_xyz = [round(cx - 0.5 * sx, 4), round(cy - 0.5 * sy, 4), round(cz - 0.5 * sz, 4)]
    t_xyz = [round(cx + 0.5 * sx, 4), round(cy + 0.5 * sy, 4), round(cz + 0.5 * sz, 4)]
    orig = list(origin) if origin is not None else [round(cx, 4), round(cy, 4), round(cz, 4)]
    asm.add_cube(
        bone,
        name,
        f_xyz,
        t_xyz,
        origin=orig,
        rotation=[round(rotation[0], 3), round(rotation[1], 3), round(rotation[2], 3)],
        material=material,
        detail=detail,
    )


def _cube_part_to_local_obb(cube: Any) -> omni_corpus.OBB:
    """Build an OBB in bone-local rest space matching omni_corpus exact axes convention."""
    f = np.array(cube.from_xyz, dtype=np.float64)
    t = np.array(cube.to_xyz, dtype=np.float64)
    inf = float(cube.inflate)
    lo = np.minimum(f, t) - inf
    hi = np.maximum(f, t) + inf
    half_ext = np.maximum(0.0, 0.5 * (hi - lo))
    center = 0.5 * (lo + hi)
    axes = np.eye(3, dtype=np.float64)
    orig = np.array(cube.origin, dtype=np.float64)
    rx, ry, rz = (float(cube.rotation[0]), float(cube.rotation[1]), float(cube.rotation[2]))
    rotated = bool(abs(rx) > 1e-6 or abs(ry) > 1e-6 or abs(rz) > 1e-6)
    if rotated:
        rot = omni_corpus.euler_zyx_matrix(rx, ry, rz)
        center, axes = omni_corpus._apply_rotation_about_origin(center, axes, rot, orig)
    return omni_corpus.OBB(
        name=cube.name,
        center=center,
        axes=axes,
        half_extents=half_ext,
        inflate=inf,
        rotated=rotated,
        bone_uuid=cube.bone_name,
        bone_name=cube.bone_name,
    )


def _sat_mtv_direction(oa: omni_corpus.OBB, ob: omni_corpus.OBB) -> Tuple[float, np.ndarray]:
    """Compute exact minimum penetration depth and unit push direction moving ob away from oa."""
    delta = ob.center - oa.center
    best_pen = float("inf")
    best_axis = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    axes_list: List[np.ndarray] = [
        oa.axes[:, 0], oa.axes[:, 1], oa.axes[:, 2],
        ob.axes[:, 0], ob.axes[:, 1], ob.axes[:, 2],
    ]
    for i in range(3):
        for j in range(3):
            c = np.cross(oa.axes[:, i], ob.axes[:, j])
            n = float(np.linalg.norm(c))
            if n > 1e-6:
                axes_list.append(c / n)
    for ax in axes_list:
        n = float(np.linalg.norm(ax))
        if n < 1e-8:
            continue
        u = ax / n
        ra = float(np.sum(np.abs(oa.axes.T @ u) * oa.half_extents))
        rb = float(np.sum(np.abs(ob.axes.T @ u) * ob.half_extents))
        dist = float(np.dot(delta, u))
        pen = (ra + rb) - abs(dist)
        if pen <= 0.0:
            return 0.0, best_axis
        if pen < best_pen:
            best_pen = pen
            best_axis = u if dist >= 0.0 else -u
    return best_pen, best_axis


def _resolve_same_bone_clearances(asm: Any, max_passes: int = 32, margin: float = 0.03) -> None:
    """Resolve tiny same-bone bevel overlaps along exact minimum-translation axes (tight seams, zero drift)."""
    by_bone: Dict[str, List[Any]] = {}
    for cube in asm.cubes:
        if cube.is_hitbox:
            continue
        by_bone.setdefault(cube.bone_name, []).append(cube)

    for _bone_name, cubes in by_bone.items():
        n = len(cubes)
        if n < 2:
            continue
        for _ in range(max_passes):
            moved = False
            obbs = [_cube_part_to_local_obb(c) for c in cubes]
            for i in range(n):
                for j in range(i + 1, n):
                    oa, ob = obbs[i], obbs[j]
                    if omni_corpus._is_concentric_inflate_pair(oa, ob):
                        continue
                    if np.any(oa.aabb_max + 0.03 < ob.aabb_min) or np.any(ob.aabb_max + 0.03 < oa.aabb_min):
                        continue
                    pen = omni_corpus._sat_penetration_depth(oa, ob)
                    zf = omni_corpus._has_coplanar_zfight(oa, ob)
                    if pen <= 0.04 and not zf:
                        continue
                    ca, cb = cubes[i], cubes[j]
                    if abs(float(cb.inflate)) > 1e-6 and abs(float(ca.inflate)) <= 1e-6:
                        move_idx, fixed_obb, move_obb = i, ob, oa
                    else:
                        move_idx, fixed_obb, move_obb = j, oa, ob
                    mtv_pen, direction = _sat_mtv_direction(fixed_obb, move_obb)
                    shift_mag = max(pen, mtv_pen, 0.035) + margin
                    shift = direction * shift_mag
                    cm = cubes[move_idx]
                    cm.from_xyz = (
                        round(float(cm.from_xyz[0]) + float(shift[0]), 4),
                        round(float(cm.from_xyz[1]) + float(shift[1]), 4),
                        round(float(cm.from_xyz[2]) + float(shift[2]), 4),
                    )
                    cm.to_xyz = (
                        round(float(cm.to_xyz[0]) + float(shift[0]), 4),
                        round(float(cm.to_xyz[1]) + float(shift[1]), 4),
                        round(float(cm.to_xyz[2]) + float(shift[2]), 4),
                    )
                    cm.origin = (
                        round(float(cm.origin[0]) + float(shift[0]), 4),
                        round(float(cm.origin[1]) + float(shift[1]), 4),
                        round(float(cm.origin[2]) + float(shift[2]), 4),
                    )
                    obbs[move_idx] = _cube_part_to_local_obb(cm)
                    moved = True
            if not moved:
                break


def _add_octagonal_segment_geometry(
    asm: Any,
    bone: str,
    prefix: str,
    cx: float,
    cy: float,
    z_front: float,
    z_back: float,
    radius: float,
    core_mat: str,
    chamfer_mat: str,
    belly_mat: str,
    mane_mat: str,
    mane_x_offset: float = 0.0,
    add_mane: bool = True,
    add_cloud_fin: bool = False,
    emissive_mane: bool = False,
) -> None:
    """Build an 8-sided chamfered serpent segment that reads round and organic."""
    r = float(radius)
    seg_len = max(2.4, z_back - z_front)
    zc = 0.5 * (z_front + z_back)
    c_r = round(r * 0.64, 4)
    asm.add_cube(
        bone,
        f"{prefix}_core",
        [round(cx - c_r, 4), round(cy - c_r, 4), round(z_front, 4)],
        [round(cx + c_r, 4), round(cy + c_r, 4), round(z_back, 4)],
        material=core_mat,
        detail="dragon_body",
    )
    diag = r * 0.86
    strip_w = max(0.95, r * 0.58)
    strip_t = max(0.85, r * 0.28)
    strip_l = max(1.8, seg_len - 1.15)
    for tag, dx_s, dy_s, rz in (
        ("ul", 1.0, 1.0, -45.0),
        ("ur", -1.0, 1.0, 45.0),
        ("ll", 1.0, -1.0, 45.0),
        ("lr", -1.0, -1.0, -45.0),
    ):
        _add_bevel_plate(
            asm,
            bone,
            f"{prefix}_ch_{tag}",
            (cx + dx_s * diag, cy + dy_s * diag, zc),
            (strip_w, strip_t, strip_l),
            (0.0, 0.0, rz),
            material=chamfer_mat,
        )
    cap_w = max(1.1, r * 0.86)
    cap_t = max(0.85, r * 0.30)
    _add_bevel_plate(
        asm,
        bone,
        f"{prefix}_dorsal",
        (cx, cy + c_r + 0.5 * cap_t + 0.14, zc),
        (cap_w, cap_t, strip_l),
        (3.5, 0.0, 0.0),
        material=chamfer_mat,
    )
    _add_bevel_plate(
        asm,
        bone,
        f"{prefix}_belly",
        (cx, cy - c_r - 0.5 * cap_t - 0.14, zc),
        (cap_w * 1.04, cap_t, strip_l),
        (-3.5, 0.0, 0.0),
        material=belly_mat,
    )
    side_t = max(0.85, r * 0.28)
    side_h = max(1.0, r * 0.82)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm,
            bone,
            f"{prefix}_side_{tag}",
            (cx + sgn * (c_r + 0.5 * side_t + 0.14), cy, zc),
            (side_t, side_h, strip_l),
            (0.0, 0.0, -8.0 * sgn),
            material=core_mat,
        )
    if add_mane:
        fin_h = max(3.6, r * 1.88)
        y0 = cy + c_r + cap_t + 0.28
        asm.add_cutout_plane(
            bone,
            f"{prefix}_mane",
            [round(cx + mane_x_offset, 4), round(y0, 4), round(z_front + 0.35, 4)],
            [round(cx + mane_x_offset, 4), round(y0 + fin_h, 4), round(z_back - 0.25, 4)],
            plane_axis="x",
            profile="dorsal_fin_crest",
            material=mane_mat,
            emissive_tip=emissive_mane,
        )
        # Flanking tapered golden dorsal crest fins for rich 3/4 Eastern Shenlong silhouette
        for ftag, fsgn in (("l", 1.0), ("r", -1.0)):
            fx_m = cx + fsgn * (c_r * 0.44)
            asm.add_cutout_plane(
                bone,
                f"{prefix}_mane_side_{ftag}",
                [round(fx_m, 4), round(y0 + 0.95, 4), round(z_front + 1.05, 4)],
                [round(fx_m, 4), round(y0 + 0.95 + fin_h * 0.65, 4), round(z_back - 0.95, 4)],
                plane_axis="x",
                profile="dorsal_fin_crest",
                material="imperial_gold_mane",
                origin=[round(fx_m, 4), round(y0 + 0.95, 4), round(zc, 4)],
                rotation=[-10.0, 0.0, round(24.0 * fsgn, 2)],
                emissive_tip=False,
            )
    if add_cloud_fin:
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            fx0, fx1 = _xw(c_r + side_t + 0.36, c_r + side_t + 4.2, sgn)
            asm.add_cutout_plane(
                bone,
                f"{prefix}_cloud_{tag}",
                [round(cx + fx0, 4), round(cy + 0.2, 4), round(z_front + 0.35, 4)],
                [round(cx + fx1, 4), round(cy + 0.2, 4), round(z_back - 0.30, 4)],
                plane_axis="y",
                profile="koi_silk_veil",
                material="imperial_gold_mane",
                origin=[round(cx + sgn * (c_r + side_t + 0.36), 4), round(cy + 0.2, 4), round(zc, 4)],
                rotation=[0.0, -24.0 * sgn, 18.0 * sgn],
                flip_u=(sgn < 0.0),
                emissive_tip=False,
            )


# ---------------------------------------------------------------------------
# 1. CRIMSON PHOENIX BOSS (Hovering Upright Immortal Firebird)
# ---------------------------------------------------------------------------


def build_crimson_phoenix_boss(
    assembler_cls: Optional[type] = None,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build a hovering upright (+50 deg) immortal phoenix with soaring 3-tier wings and 5 tail ribbons."""
    cls = _resolve_assembler_cls(assembler_cls)
    asm = cls(
        "crimson_phoenix_boss",
        accent_material="phoenix_gold",
        gem_material="gold_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-26.0, 0.0, -26.0], [26.0, 48.0, 26.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 22.0, 0.0], parent="root")
    asm.add_bone("ef_aura", [0.0, 24.0, 0.0], parent="root")

    # Hovering Airborne Upright Posture: suspended high at y=+20.0v, proud breast pitched +50 deg!
    by = 20.0
    asm.add_bone("body", [0.0, by, 0.0], parent="root", rotation=[50.0, 0.0, 0.0])

    # Narrow Sculpted Breast Keel decomposed into 11 chamfered bevel plates (max_single_cube <= 5.5%)
    asm.add_cube(
        "body", "keel_core_front", [-1.65, by - 1.85, -4.3], [1.65, by + 1.85, -0.35],
        material="phoenix_crimson", detail="dragon_body",
    )
    asm.add_cube(
        "body", "keel_core_rear", [-1.55, by - 1.75, -0.2], [1.55, by + 1.75, 3.45],
        material="phoenix_crimson", detail="dragon_body",
    )
    _add_bevel_plate(
        asm, "body", "breast_upper_keel",
        (0.0, by + 1.05, -5.8), (3.2, 2.1, 2.2),
        (18.0, 0.0, 0.0), material="phoenix_vermilion",
    )
    _add_bevel_plate(
        asm, "body", "breast_lower_keel",
        (0.0, by - 1.75, -5.5), (2.3, 1.95, 2.1),
        (-20.0, 0.0, 0.0), material="phoenix_breast",
    )
    _add_bevel_plate(
        asm, "body", "breast_solar_crest",
        (0.0, by - 2.15, -6.95), (1.35, 1.55, 0.9),
        (16.0, 0.0, 45.0), material="gold_glow",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm, "body", f"flank_front_{tag}",
            (2.85 * sgn, by + 0.1, -2.55), (1.2, 3.0, 3.9),
            (0.0, 18.0 * sgn, -16.0 * sgn), material="phoenix_crimson",
        )
        _add_bevel_plate(
            asm, "body", f"flank_rear_{tag}",
            (2.55 * sgn, by - 0.15, 2.1), (1.1, 2.6, 3.4),
            (0.0, -20.0 * sgn, -15.0 * sgn), material="phoenix_vermilion",
        )
        _add_bevel_plate(
            asm, "body", f"shoulder_saddle_{tag}",
            (2.15 * sgn, by + 2.65, -1.6), (1.6, 1.05, 4.4),
            (12.0, 12.0 * sgn, 24.0 * sgn), material="phoenix_gold",
        )
    _add_bevel_plate(
        asm, "body", "dorsal_back_plate",
        (0.0, by + 2.75, 0.35), (2.4, 1.05, 5.1),
        (-15.0, 0.0, 0.0), material="phoenix_crimson",
    )
    _add_bevel_plate(
        asm, "body", "rump_taper_wedge",
        (0.0, by - 0.15, 5.25), (5.2, 2.15, 2.85),
        (-18.0, 0.0, 0.0), material="phoenix_crimson",
    )
    _add_bevel_plate(
        asm, "body", "ventral_underbelly",
        (0.0, by - 2.65, 0.45), (2.25, 0.95, 5.2),
        (16.0, 0.0, 0.0), material="phoenix_breast",
    )
    asm.add_inflate_trim(
        "body", "keel_front_gold_trim",
        [-1.65, by - 1.85, -4.3], [1.65, by + 1.85, -0.35],
        inflate=0.18, material="phoenix_gold",
    )

    # Tucked Golden Raptor Talons hovering freely beneath the upright breast keel
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        th = f"{side}_talon_thigh"
        sh = f"{side}_talon_shin"
        cl = f"{side}_talon_claws"
        tx = 2.45 * sgn
        asm.add_bone(th, [tx, by - 2.1, 1.3], parent="body", rotation=[-16.0, 6.0 * sgn, -12.0 * sgn])
        asm.add_cube(
            th, f"{side}_thigh_plumage",
            [tx - 1.05, by - 5.2, 0.25], [tx + 1.05, by - 1.45, 2.35],
            material="phoenix_vermilion",
        )
        asm.add_inflate_trim(
            th, f"{side}_thigh_gold_trim",
            [tx - 1.05, by - 5.2, 0.25], [tx + 1.05, by - 1.45, 2.35],
            inflate=0.16, material="phoenix_gold",
        )
        asm.add_bone(sh, [tx, by - 5.0, 1.3], parent=th, rotation=[-52.0, 0.0, 0.0])
        asm.add_cube(
            sh, f"{side}_tarsus",
            [tx - 0.65, by - 8.4, 0.65], [tx + 0.65, by - 4.7, 1.95],
            material="phoenix_gold",
        )
        asm.add_bone(cl, [tx, by - 8.2, 1.3], parent=sh, rotation=[45.0, 0.0, 0.0])
        asm.add_cube(
            cl, f"{side}_foot_pad",
            [tx - 0.85, by - 9.05, 0.4], [tx + 0.85, by - 7.85, 2.0],
            material="phoenix_gold",
        )
        for c_tag, dx_c, yaw_c in (("in", -0.68 * sgn, 18.0 * sgn), ("mid", 0.0, 0.0), ("out", 0.68 * sgn, -18.0 * sgn)):
            _add_bevel_plate(
                asm, cl, f"{side}_claw_{c_tag}",
                (tx + dx_c, by - 8.85, -0.55), (0.85, 0.85, 1.75),
                (-38.0, yaw_c, 0.0), material="horn_dark",
            )
        _add_bevel_plate(
            asm, cl, f"{side}_claw_rear",
            (tx, by - 8.85, 2.55), (0.85, 0.85, 1.45),
            (32.0, 0.0, 0.0), material="horn_dark",
        )

    # Proud Arched Swan-Raptor 3-Segment S-Neck towering high above shoulders
    asm.add_bone("neck_1", [0.0, by + 1.4, -5.8], parent="body", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("neck_1", "neck_seg_1", [-1.75, by - 0.25, -9.4], [1.75, by + 3.05, -5.6], material="phoenix_crimson")
    asm.add_inflate_trim("neck_1", "neck_collar_trim", [-1.75, by - 0.25, -9.4], [1.75, by + 3.05, -5.6], inflate=0.16, material="phoenix_gold")

    asm.add_bone("neck_2", [0.0, by + 1.5, -9.1], parent="neck_1", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube("neck_2", "neck_seg_2", [-1.42, by + 0.1, -12.8], [1.42, by + 2.9, -8.5], material="phoenix_vermilion")
    asm.add_cutout_plane(
        "neck_2", "neck_mane_plume", [0.0, by + 3.05, -12.4], [0.0, by + 6.0, -8.6],
        plane_axis="x", profile="tail_flame_tuft", material="phoenix_gold",
        origin=[0.0, by + 3.05, -10.5], rotation=[-20.0, 0.0, 0.0], emissive_tip=False,
    )

    asm.add_bone("neck_3", [0.0, by + 1.6, -12.5], parent="neck_2", rotation=[-16.0, 0.0, 0.0])
    asm.add_cube("neck_3", "neck_seg_3", [-1.18, by + 0.42, -15.8], [1.18, by + 2.78, -12.0], material="phoenix_crimson")

    # Proud Raptor Head (tapered cranium + hooked 5-stage beak + 4 swept flaming crown plumes)
    hy = by + 1.75
    hz = -15.4
    asm.add_bone("h_head", [0.0, hy, hz], parent="neck_3", rotation=[-16.0, 0.0, 0.0])
    asm.add_cube(
        "h_head", "head_cranium", [-1.85, hy - 1.45, hz - 4.2], [1.85, hy + 2.05, hz + 0.35],
        material="phoenix_crimson", detail="phoenix_head",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm, "h_head", f"head_brow_{tag}",
            (1.75 * sgn, hy + 2.15, hz - 2.4), (1.1, 0.9, 3.4),
            (-12.0, 14.0 * sgn, -18.0 * sgn), material="phoenix_gold",
        )
        _add_bevel_plate(
            asm, "h_head", f"head_cheek_{tag}",
            (2.4 * sgn, hy - 0.25, hz - 1.8), (0.9, 1.9, 3.0),
            (0.0, 20.0 * sgn, -12.0 * sgn), material="phoenix_vermilion",
        )
        asm.add_cutout_plane(
            "h_head", f"cheek_plume_{tag}",
            [_xw(2.9, 5.8, sgn)[0], hy - 0.6, hz - 0.6],
            [_xw(2.9, 5.8, sgn)[1], hy + 2.2, hz - 0.6],
            plane_axis="z", profile="feather_primary", material="phoenix_gold",
            origin=[2.9 * sgn, hy + 0.8, hz - 0.6], rotation=[0.0, -34.0 * sgn, 18.0 * sgn],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

    # 5-Stage Hooked Golden Raptor Beak
    beak_stages = (
        ("beak_s1", 2.15, 1.45, 1.15, hy - 0.15, hz - 5.05, 4.0, "phoenix_gold"),
        ("beak_s2", 1.70, 1.24, 1.05, hy - 0.28, hz - 6.24, -6.0, "phoenix_gold"),
        ("beak_s3", 1.30, 1.04, 0.98, hy - 0.58, hz - 7.28, -16.0, "royal_gold"),
        ("beak_s4", 1.02, 0.92, 0.90, hy - 1.06, hz - 8.16, -28.0, "royal_gold"),
        ("beak_s5_hook", 0.85, 0.88, 0.85, hy - 1.76, hz - 8.82, -42.0, "horn_dark"),
    )
    for bname, bw, bh, bl, bcy, bcz, b_pitch, bmat in beak_stages:
        _add_bevel_plate(
            asm, "h_head", bname,
            (0.0, bcy, bcz), (bw, bh, bl),
            (b_pitch, 0.0, 0.0), material=bmat,
        )
    asm.add_bone("jaw", [0.0, hy - 0.95, hz - 4.3], parent="h_head", rotation=[0.0, 0.0, 0.0])
    _add_bevel_plate(
        asm, "jaw", "beak_lower",
        (0.0, hy - 1.35, hz - 5.8), (1.35, 0.88, 2.7),
        (8.0, 0.0, 0.0), material="phoenix_gold",
    )

    # 6 Sculpted Swept-Back Flaming Crown Plumes (layered royal crest feathers with glowing tips)
    crest_specs = (
        ("crest_plume_c1", -0.10, hy + 2.30, hz - 2.4, 5.6, 7.2, (-20.0, 0.0, 0.0), "phoenix_gold", "feather_primary", True),
        ("crest_plume_c2", 0.10, hy + 2.40, hz + 0.1, 6.8, 9.2, (-32.0, 0.0, 0.0), "phoenix_vermilion", "tail_flame_tuft", True),
        ("crest_plume_in_l", 0.92, hy + 2.32, hz - 1.4, 5.2, 7.4, (-30.0, -12.0, 10.0), "phoenix_gold", "feather_primary", False),
        ("crest_plume_in_r", -0.92, hy + 2.32, hz - 1.4, 5.2, 7.4, (-30.0, 12.0, -10.0), "phoenix_gold", "feather_primary", False),
        ("crest_plume_l", 1.55, hy + 2.20, hz - 0.5, 5.4, 7.8, (-42.0, -22.0, 16.0), "phoenix_vermilion", "feather_primary", False),
        ("crest_plume_r", -1.55, hy + 2.20, hz - 0.5, 5.4, 7.8, (-42.0, 22.0, -16.0), "phoenix_vermilion", "feather_primary", False),
    )
    for cname, cx_p, cy_p, cz_p, ch_p, cl_p, crot, cmat, cprof, em_tip in crest_specs:
        asm.add_cutout_plane(
            "h_head", cname,
            [cx_p, cy_p, cz_p], [cx_p, cy_p + ch_p, cz_p + cl_p],
            plane_axis="x", profile=cprof, material=cmat,
            origin=[cx_p, cy_p, cz_p], rotation=list(crot), emissive_tip=em_tip,
        )

    # Massive Soaring 3-Tier Parabolic Arched Feathered Wings:
    # Sculpted tapered golden wing spars + scalloped 0.0v feathered coverts + blazing primary pinions
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wr = f"{side}_wing_root"
        wm = f"{side}_wing_mid"
        ww = f"{side}_wing_wrist"
        wt = f"{side}_wing_tip"

        # Tier 1 + 2: Wing Root (soaring V-arch with sculpted scalloped covert plumage, zero brick slabs)
        asm.add_bone(wr, [2.75 * sgn, by + 1.8, -1.2], parent="body", rotation=[-44.0, 14.0 * sgn, 40.0 * sgn])
        x0, x1 = _xw(2.3, 15.8, sgn)
        asm.add_cube(wr, f"{side}_wing_spar_root", [x0, by + 1.45, -1.85], [x1, by + 2.45, -0.65], material="phoenix_gold")
        asm.add_inflate_trim(wr, f"{side}_wing_root_trim", [x0, by + 1.45, -1.85], [x1, by + 2.45, -0.65], inflate=0.14, material="gold_glow")
        for ci, (xa, xb, y_off, z_off, rot_x, rot_y, cmat) in enumerate((
            (3.4, 7.0, 2.55, -0.25, 22.0, -10.0, "phoenix_vermilion"),
            (6.8, 10.4, 2.62, 0.05, 24.0, -12.0, "phoenix_gold"),
            (10.0, 13.4, 2.58, 0.20, 22.0, -10.0, "phoenix_vermilion"),
            (12.8, 15.8, 2.50, 0.30, 20.0, -8.0, "gold_glow"),
        )):
            cx0, cx1 = _xw(xa, xb, sgn)
            _add_bevel_plate(
                asm, wr, f"{side}_covert_root_{ci}",
                (0.5 * (cx0 + cx1), by + y_off, z_off), (abs(cx1 - cx0), 0.38, 1.55),
                (rot_x, rot_y * sgn, 12.0 * sgn), material=cmat,
            )
        # Layered 0.0v feathered covert + secondary canopies (replaces boxy bat-membrane)
        fx0, fx1 = _xw(3.4, 16.4, sgn)
        asm.add_cutout_plane(
            wr, f"{side}_sec_root_upper",
            [fx0, by - 7.8, 0.15], [fx1, by + 1.55, 0.15],
            plane_axis="z", profile="feather_covert", material="phoenix_crimson",
            origin=[0.5 * (fx0 + fx1), by + 1.55, 0.15], rotation=[16.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        fx0, fx1 = _xw(3.8, 16.6, sgn)
        asm.add_cutout_plane(
            wr, f"{side}_sec_root_mid",
            [fx0, by - 11.6, 0.78], [fx1, by + 0.80, 0.78],
            plane_axis="z", profile="feather_covert", material="phoenix_vermilion",
            origin=[0.5 * (fx0 + fx1), by + 0.80, 0.78], rotation=[18.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        fx0, fx1 = _xw(4.2, 16.8, sgn)
        asm.add_cutout_plane(
            wr, f"{side}_sec_root_lower",
            [fx0, by - 15.2, 1.45], [fx1, by - 0.8, 1.45],
            plane_axis="z", profile="feather_primary", material="phoenix_gold",
            origin=[0.5 * (fx0 + fx1), by - 0.8, 1.45], rotation=[20.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        # Wing Mid (soaring crest + tapered covert plates + 3-layer feathered secondary plumes)
        asm.add_bone(wm, [15.4 * sgn, by + 1.95, -1.2], parent=wr, rotation=[4.0, -6.0 * sgn, 12.0 * sgn])
        x0, x1 = _xw(14.8, 30.2, sgn)
        asm.add_cube(wm, f"{side}_wing_spar_mid", [x0, by + 1.52, -1.75], [x1, by + 2.42, -0.65], material="phoenix_gold")
        for ci, (xa, xb, y_off, z_off, cmat) in enumerate((
            (15.6, 20.6, 2.55, 0.02, "phoenix_vermilion"),
            (20.2, 25.4, 2.52, 0.18, "phoenix_gold"),
            (25.0, 30.2, 2.46, 0.30, "gold_glow"),
        )):
            cx0, cx1 = _xw(xa, xb, sgn)
            _add_bevel_plate(
                asm, wm, f"{side}_covert_mid_{ci}",
                (0.5 * (cx0 + cx1), by + y_off, z_off), (abs(cx1 - cx0), 0.36, 1.45),
                (20.0, -8.0 * sgn, 6.0 * sgn), material=cmat,
            )
        fx0, fx1 = _xw(15.0, 31.6, sgn)
        asm.add_cutout_plane(
            wm, f"{side}_sec_mid_upper",
            [fx0, by - 9.4, 0.25], [fx1, by + 1.48, 0.25],
            plane_axis="z", profile="feather_covert", material="phoenix_crimson",
            origin=[0.5 * (fx0 + fx1), by + 1.48, 0.25], rotation=[16.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        fx0, fx1 = _xw(15.2, 31.8, sgn)
        asm.add_cutout_plane(
            wm, f"{side}_sec_mid_mid",
            [fx0, by - 13.8, 0.88], [fx1, by + 0.45, 0.88],
            plane_axis="z", profile="feather_covert", material="phoenix_vermilion",
            origin=[0.5 * (fx0 + fx1), by + 0.45, 0.88], rotation=[18.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        fx0, fx1 = _xw(15.6, 32.0, sgn)
        asm.add_cutout_plane(
            wm, f"{side}_sec_mid_lower",
            [fx0, by - 17.8, 1.52], [fx1, by - 1.6, 1.52],
            plane_axis="z", profile="feather_primary", material="phoenix_gold",
            origin=[0.5 * (fx0 + fx1), by - 1.6, 1.52], rotation=[20.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        # Wing Wrist (graceful arch + layered covert sheet + fanned flaming primary pinions)
        asm.add_bone(ww, [29.8 * sgn, by + 1.95, -1.2], parent=wm, rotation=[5.0, 6.0 * sgn, -24.0 * sgn])
        x0, x1 = _xw(29.2, 43.2, sgn)
        asm.add_cube(ww, f"{side}_wing_spar_wrist", [x0, by + 1.54, -1.68], [x1, by + 2.42, -0.72], material="phoenix_gold")
        fx0, fx1 = _xw(28.8, 44.2, sgn)
        asm.add_cutout_plane(
            ww, f"{side}_pinion_wrist_canopy",
            [fx0, by - 11.4, 0.25], [fx1, by + 1.48, 0.25],
            plane_axis="z", profile="feather_covert", material="phoenix_vermilion",
            origin=[0.5 * (fx0 + fx1), by + 1.48, 0.25], rotation=[16.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        for pi, (xa, xb, y_drop, z_off, roll_fan, pmat, pprof, em_t) in enumerate((
            (30.2, 40.4, 17.8, 0.95, -10.0, "phoenix_vermilion", "feather_primary", False),
            (34.2, 45.2, 17.4, 1.55, -18.0, "phoenix_gold", "feather_primary", False),
            (37.6, 48.8, 16.0, 2.15, -26.0, "phoenix_gold", "koi_silk_veil", True),
        )):
            px0, px1 = _xw(xa, xb, sgn)
            asm.add_cutout_plane(
                ww, f"{side}_pinion_wrist_{pi}",
                [px0, by + 1.38 - y_drop, z_off], [px1, by + 1.38, z_off],
                plane_axis="z", profile=pprof, material=pmat,
                origin=[px0 if sgn > 0 else px1, by + 1.38, z_off],
                rotation=[18.0, 0.0, roll_fan * sgn],
                flip_u=(sgn < 0.0), emissive_tip=em_t,
            )

        # Wing Tip (crisp alpha-cutout flaming primary pinion tips fanning outward)
        asm.add_bone(wt, [42.8 * sgn, by + 1.95, -1.2], parent=ww, rotation=[6.0, 8.0 * sgn, -18.0 * sgn])
        x0, x1 = _xw(42.2, 53.0, sgn)
        asm.add_cube(wt, f"{side}_wing_spar_tip", [x0, by + 1.60, -1.58], [x1, by + 2.38, -0.82], material="phoenix_gold")
        fx0, fx1 = _xw(42.0, 54.4, sgn)
        asm.add_cutout_plane(
            wt, f"{side}_pinion_tip_canopy",
            [fx0, by - 9.8, 0.20], [fx1, by + 1.48, 0.20],
            plane_axis="z", profile="feather_covert", material="phoenix_gold",
            origin=[0.5 * (fx0 + fx1), by + 1.48, 0.20], rotation=[16.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        for pi, (xa, xb, y_drop, z_off, roll_fan, pmat, pprof, em_t) in enumerate((
            (43.0, 55.2, 15.8, 0.85, -16.0, "phoenix_gold", "feather_primary", False),
            (44.8, 59.0, 14.2, 1.45, -30.0, "phoenix_vermilion", "tail_flame_tuft", True),
            (46.8, 63.0, 12.2, 2.05, -44.0, "phoenix_gold", "koi_silk_veil", True),
            (48.4, 64.5, 9.6, 2.60, -56.0, "phoenix_gold", "tail_flame_tuft", True),
        )):
            px0, px1 = _xw(xa, xb, sgn)
            asm.add_cutout_plane(
                wt, f"{side}_pinion_tip_{pi}",
                [px0, by + 1.44 - y_drop, z_off], [px1, by + 1.44, z_off],
                plane_axis="z", profile=pprof, material=pmat,
                origin=[px0 if sgn > 0 else px1, by + 1.44, z_off],
                rotation=[16.0, 0.0, roll_fan * sgn],
                flip_u=(sgn < 0.0), emissive_tip=em_t,
            )

    # 5 Long Flowing Ribbon Tail Plumes sweeping backward & gracefully billowing in mid-air
    streamer_specs = (
        ("c", 0.0, 0.0, -28.0, 8.2, 6.2, -0.35),
        ("l1", 1.35, 19.0, -26.0, 7.8, 6.2, 0.25),
        ("r1", -1.35, -19.0, -26.0, 7.8, 6.2, 0.25),
        ("l2", 2.55, 36.0, -24.0, 7.2, 6.1, 0.85),
        ("r2", -2.55, -36.0, -24.0, 7.2, 6.1, 0.85),
    )
    cascade_pitches = (0.0, 5.0, 4.0, -5.0, -7.0)
    tail_mats = ("phoenix_crimson", "phoenix_vermilion", "phoenix_vermilion", "phoenix_gold", "phoenix_gold")
    ribbon_widths = (0.58, 1.32, 1.85, 2.75, 3.85)
    shaft_radii = (0.48, 0.38, 0.28, 0.0, 0.0)
    for stag, sx_off, fan_yaw, base_pitch, seg_len, start_z, y_stagger in streamer_specs:
        prev_bone = "body"
        cur_z = start_z
        ty = by - 0.35 + y_stagger
        for si in range(5):
            bname = f"tail_{stag}_{si + 1}"
            p_rot = [base_pitch, fan_yaw, 0.0] if si == 0 else [cascade_pitches[si], 0.0, 0.0]
            asm.add_bone(bname, [sx_off, round(ty, 3), round(cur_z, 3)], parent=prev_bone, rotation=p_rot)
            next_z = cur_z + seg_len
            sr = shaft_radii[si]
            if sr > 0.0:
                asm.add_cube(
                    bname, f"{bname}_shaft",
                    [round(sx_off - sr, 3), round(ty - sr, 3), round(cur_z - 0.35, 3)],
                    [round(sx_off + sr, 3), round(ty + sr, 3), round(next_z + 0.15, 3)],
                    material="phoenix_gold" if si == 2 else "phoenix_crimson",
                )
            plume_w = ribbon_widths[si]
            rib_y = ty + sr + 0.08 if sr > 0.0 else ty
            tail_prof = "koi_silk_veil" if si == 4 else ("tail_flame_tuft" if si == 3 else "feather_primary")
            asm.add_cutout_plane(
                bname, f"{bname}_ribbon",
                [round(sx_off - plume_w, 3), round(rib_y, 3), round(cur_z + 0.25, 3)],
                [round(sx_off + plume_w, 3), round(rib_y, 3), round(next_z + (3.2 if si == 4 else 0.35), 3)],
                plane_axis="y",
                profile=tail_prof,
                material=tail_mats[si],
                flip_v=True,
                emissive_tip=(si >= 4),
            )
            prev_bone = bname
            cur_z = next_z

    # Attack-only Continuous Solar Mandala Halo & Chest-Anchored Flame Plumes (hidden in idle/walk/death)
    vfx_bones = ("vfx_solar_halo", "vfx_ember_burst_l", "vfx_ember_burst_r")
    asm.add_bone("vfx_solar_halo", [0.0, by + 3.5, 9.2], parent="body", rotation=[-38.0, 0.0, 0.0])
    halo_r = 18.5
    for hi in range(8):
        ang_deg = hi * 45.0
        ang_rad = math.radians(ang_deg)
        hx = math.cos(ang_rad) * halo_r
        hy_p = by + 3.5 + math.sin(ang_rad) * halo_r
        asm.add_cutout_plane(
            "vfx_solar_halo", f"solar_halo_seg_{hi}",
            [round(hx - 9.4, 3), round(hy_p - 3.6, 3), 9.2],
            [round(hx + 9.4, 3), round(hy_p + 3.6, 3), 9.2],
            plane_axis="z", profile="solar_halo_arc",
            material="fire_core" if (hi % 2 == 0) else "fire_mid",
            origin=[round(hx, 3), round(hy_p, 3), 9.2],
            rotation=[0.0, 0.0, round(ang_deg + 90.0, 2)],
            emissive_tip=True, thickness=0.05,
        )
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        vb = f"vfx_ember_burst_{side}"
        asm.add_bone(vb, [8.5 * sgn, by + 1.5, -10.8], parent="body")
        bx0, bx1 = _xw(5.5, 22.5, sgn)
        asm.add_cutout_plane(
            vb, f"ember_plume_{side}",
            [bx0, by - 3.0, -10.8], [bx1, by + 6.5, -10.8],
            plane_axis="z", profile="koi_silk_veil", material="fire_mid",
            origin=[8.5 * sgn, by + 1.5, -10.8], rotation=[0.0, -24.0 * sgn, 20.0 * sgn],
            flip_u=(sgn < 0.0), emissive_tip=True, thickness=0.05,
        )

    _resolve_same_bone_clearances(asm)

    # -----------------------------------------------------------------------
    # 5 Distinct Commercial Animations for Crimson Phoenix Boss
    # -----------------------------------------------------------------------
    tail_chains = [[f"tail_{s}_{i}" for i in range(1, 6)] for s in ("c", "l1", "r1", "l2", "r2")]

    # 1. IDLE (2.4s loop)
    idle_dur = 2.4
    idle_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(idle_tr, vfx_bones, idle_dur)
    _add_tracks_to_anim(idle_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (0.0, 2.0, 0.0)), (1.2, (0.0, 0.2, 0.0)),
        (1.8, (0.0, -1.2, 0.0)), (2.4, (0.0, 0.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(idle_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (-4.5, 0.0, 0.0)), (1.2, (2.0, 0.0, 0.0)),
        (1.8, (4.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
    ]))
    w_idle = anim_engine.generate_wing_flap_chain(
        {
            "left": ["left_wing_root", "left_wing_mid", "left_wing_wrist", "left_wing_tip"],
            "right": ["right_wing_root", "right_wing_mid", "right_wing_wrist", "right_wing_tip"],
        },
        duration=idle_dur, flap_amp_deg=22.0, fold_lag_deg=36.0, sweep_amp_deg=10.0, samples=13, anim_name="idle",
    )
    for bn, kfs in w_idle.items():
        _add_tracks_to_anim(idle_tr, bn, _kfs_to_tuples(kfs))
    for bn, kfs in _wave_chain_tuples(["neck_1", "neck_2", "neck_3", "h_head"], idle_dur, 1.0, 4.0, 9.0, 38.0, "x", "y", 0.45, anim_name="idle").items():
        _add_tracks_to_anim(idle_tr, bn, kfs)
    for idx_c, chain in enumerate(tail_chains):
        for bn, kfs in _wave_chain_tuples(chain, idle_dur, 1.0, 7.0, 20.0, 42.0, "x", "y", 0.40, initial_phase_deg=idx_c * 32.0, anim_name="idle").items():
            _add_tracks_to_anim(idle_tr, bn, kfs)
    for side in ("left", "right"):
        _add_tracks_to_anim(idle_tr, f"{side}_talon_thigh", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.8, (8.0, 0.0, 0.0)), (1.6, (-6.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(idle_tr, f"{side}_talon_claws", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.9, (-12.0, 0.0, 0.0)), (1.7, (8.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ]))
    asm.add_animation("idle", "loop", idle_dur, idle_tr)

    # 2. WALK / GLIDE (1.5s loop)
    walk_dur = 1.5
    walk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(walk_tr, vfx_bones, walk_dur)
    _add_tracks_to_anim(walk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 1.0, 0.0)), (0.45, (0.0, 4.2, -2.5)), (0.95, (0.0, 2.0, -1.0)), (1.5, (0.0, 1.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(walk_tr, "body", _sample_keyed_curve([
        (0.0, (14.0, 0.0, 0.0)), (0.45, (22.0, 0.0, 6.0)), (1.05, (18.0, 0.0, -6.0)), (1.5, (14.0, 0.0, 0.0)),
    ]))
    w_walk = anim_engine.generate_wing_flap_chain(
        {
            "left": ["left_wing_root", "left_wing_mid", "left_wing_wrist", "left_wing_tip"],
            "right": ["right_wing_root", "right_wing_mid", "right_wing_wrist", "right_wing_tip"],
        },
        duration=walk_dur, flap_amp_deg=34.0, fold_lag_deg=44.0, sweep_amp_deg=18.0, samples=13, anim_name="walk",
    )
    for bn, kfs in w_walk.items():
        _add_tracks_to_anim(walk_tr, bn, _kfs_to_tuples(kfs))
    for bn, kfs in _wave_chain_tuples(["neck_1", "neck_2", "neck_3", "h_head"], walk_dur, 1.0, 5.0, 11.0, 35.0, "x", "y", 0.3, anim_name="walk").items():
        _add_tracks_to_anim(walk_tr, bn, kfs)
    for idx_c, chain in enumerate(tail_chains):
        for bn, kfs in _wave_chain_tuples(chain, walk_dur, 2.0, 9.0, 24.0, 46.0, "y", "x", 0.35, initial_phase_deg=idx_c * 28.0, anim_name="walk").items():
            _add_tracks_to_anim(walk_tr, bn, kfs)
    asm.add_animation("walk", "loop", walk_dur, walk_tr)

    # 3. ATTACK = SIG-02: solar_zenith_supernova_dive (3.2s once - majestic open-wing solar glide, zero inversion)
    atk_dur = 3.2
    atk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, 5.0, 1.5)), (1.18, (0.0, 15.5, 0.0)),
        (1.60, (0.0, 14.0, -3.0)), (2.05, (0.0, 5.5, -10.5)),
        (2.55, (0.0, 7.5, -4.0)), (3.2, (0.0, 0.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.60, (0.0, -16.0, 0.0)), (1.24, (0.0, 18.0, 0.0)),
        (1.88, (0.0, -14.0, 0.0)), (2.52, (0.0, 10.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (-10.0, 0.0, 6.0)), (1.20, (-16.0, 0.0, -4.0)),
        (1.85, (2.0, 0.0, 8.0)), (2.45, (-12.0, 0.0, -6.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(atk_tr, f"{side}_wing_root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.58, (-6.0, -12.0 * sgn, 12.0 * sgn)),
            (1.22, (-10.0, -18.0 * sgn, 10.0 * sgn)), (1.86, (6.0, 14.0 * sgn, -16.0 * sgn)),
            (2.48, (-6.0, -12.0 * sgn, 10.0 * sgn)), (3.2, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{side}_wing_mid", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.64, (0.0, -8.0 * sgn, 8.0 * sgn)),
            (1.28, (0.0, -10.0 * sgn, 8.0 * sgn)), (1.92, (0.0, 10.0 * sgn, -12.0 * sgn)),
            (2.56, (0.0, -8.0 * sgn, 8.0 * sgn)), (3.2, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{side}_wing_wrist", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.70, (0.0, -6.0 * sgn, 6.0 * sgn)),
            (1.34, (0.0, -8.0 * sgn, 6.0 * sgn)), (1.98, (0.0, 8.0 * sgn, -10.0 * sgn)),
            (2.62, (0.0, -6.0 * sgn, 6.0 * sgn)), (3.2, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{side}_wing_tip", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.76, (0.0, -4.0 * sgn, 4.0 * sgn)),
            (1.40, (0.0, -6.0 * sgn, 4.0 * sgn)), (2.05, (0.0, 6.0 * sgn, -8.0 * sgn)),
            (2.68, (0.0, -4.0 * sgn, 4.0 * sgn)), (3.2, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{side}_talon_thigh", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.95, (14.0, 0.0, 0.0)), (1.85, (-34.0, 0.0, 0.0)),
            (2.45, (-12.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
        ]))
    _add_tracks_to_anim(atk_tr, "neck_1", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (-12.0, 0.0, 0.0)), (1.25, (-18.0, 0.0, 0.0)),
        (1.88, (14.0, 0.0, 0.0)), (2.55, (-10.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "neck_2", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.72, (-10.0, 0.0, 0.0)), (1.32, (-14.0, 0.0, 0.0)),
        (1.94, (12.0, 0.0, 0.0)), (2.62, (-8.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "h_head", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.78, (-12.0, 0.0, 0.0)), (1.38, (-16.0, 0.0, 0.0)),
        (2.00, (10.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.85, (10.0, 0.0, 0.0)), (1.22, (42.0, 0.0, 0.0)),
        (1.68, (36.0, 0.0, 0.0)), (2.15, (28.0, 0.0, 0.0)), (3.2, (0.0, 0.0, 0.0)),
    ]))
    for idx_c, chain in enumerate(tail_chains):
        fan_sgn = (0.0, 1.0, -1.0, 1.7, -1.7)[idx_c]
        for seg_i, bn in enumerate(chain):
            lag = 0.06 * seg_i
            _add_tracks_to_anim(atk_tr, bn, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)),
                (min(atk_dur - 0.1, 0.65 + lag), (-4.0 - 1.2 * seg_i, -8.0 * fan_sgn, 0.0)),
                (min(atk_dur - 0.1, 1.26 + lag), (6.0 + 1.4 * seg_i, 15.0 * fan_sgn, 0.0)),
                (min(atk_dur - 0.1, 1.92 + lag), (5.0 + 1.1 * seg_i, 12.0 * fan_sgn, 0.0)),
                (min(atk_dur - 0.05, 2.54 + lag), (-5.0 - 1.3 * seg_i, -10.0 * fan_sgn, 0.0)),
                (atk_dur, (0.0, 0.0, 0.0)),
            ]))
    atk_tr["vfx_solar_halo"] = _pulse_vfx_scale(
        0.92, 1.14, 2.08, 2.48, atk_dur, peak=(1.18, 1.18, 1.18)
    ) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.92, (0.0, 0.0, 0.0)), (1.48, (0.0, 0.0, 220.0)),
        (2.10, (0.0, 0.0, 520.0)), (2.55, (0.0, 0.0, 640.0)), (atk_dur, (0.0, 0.0, 640.0)),
    ])
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        atk_tr[f"vfx_ember_burst_{side}"] = _pulse_vfx_scale(
            0.98, 1.20, 2.02, 2.42, atk_dur, peak=(1.12, 1.12, 1.12)
        ) + _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.24, (0.0, -18.0 * sgn, 16.0 * sgn)),
            (1.96, (0.0, 14.0 * sgn, -12.0 * sgn)), (atk_dur, (0.0, 0.0, 0.0)),
        ])
    asm.add_animation("attack", "once", atk_dur, atk_tr)

    # 4. SKILL_CAST (2.6s once)
    sk_dur = 2.6
    sk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _add_tracks_to_anim(sk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.7, (0.0, 9.5, 0.0)), (1.5, (0.0, 11.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(sk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (-16.0, 0.0, 0.0)), (1.2, (12.0, 0.0, 0.0)),
        (1.8, (-10.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(sk_tr, f"{side}_wing_root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, -34.0 * sgn, 32.0 * sgn)),
            (0.95, (0.0, 28.0 * sgn, -36.0 * sgn)), (1.45, (0.0, -30.0 * sgn, 28.0 * sgn)),
            (2.6, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(sk_tr, f"{side}_wing_mid", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.62, (0.0, -20.0 * sgn, 24.0 * sgn)),
            (1.05, (0.0, 22.0 * sgn, -26.0 * sgn)), (1.55, (0.0, -18.0 * sgn, 20.0 * sgn)),
            (2.6, (0.0, 0.0, 0.0)),
        ]))
    _add_tracks_to_anim(sk_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (38.0, 0.0, 0.0)), (1.65, (32.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    sk_tr["vfx_solar_halo"] = _pulse_vfx_scale(0.55, 0.85, 1.85, 2.25, sk_dur, peak=(1.42, 1.42, 1.42)) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.3, (0.0, 0.0, -360.0)), (2.6, (0.0, 0.0, -720.0)),
    ])
    for side in ("l", "r"):
        sk_tr[f"vfx_ember_burst_{side}"] = _pulse_vfx_scale(0.75, 1.0, 1.75, 2.15, sk_dur, peak=(1.1, 1.1, 1.1))
    asm.add_animation("skill_cast", "once", sk_dur, sk_tr)

    # 5. DEATH (2.1s hold)
    death_dur = 2.1
    death_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(death_tr, vfx_bones, death_dur)
    _add_tracks_to_anim(death_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, 3.0, 0.0)), (1.45, (0.0, -9.5, 0.0)), (2.1, (0.0, -10.5, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(death_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (-12.0, 0.0, 0.0)), (1.50, (44.0, 0.0, 12.0)), (2.1, (48.0, 0.0, 16.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(death_tr, f"{side}_wing_root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.7, (0.0, 18.0 * sgn, -16.0 * sgn)), (2.1, (14.0, 48.0 * sgn, -48.0 * sgn)),
        ]))
        _add_tracks_to_anim(death_tr, f"{side}_wing_mid", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (2.1, (0.0, 26.0 * sgn, -32.0 * sgn)),
        ]))
    _add_tracks_to_anim(death_tr, "neck_1", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.2, (24.0, 10.0, 0.0)), (2.1, (36.0, 16.0, 0.0)),
    ]))
    _add_tracks_to_anim(death_tr, "h_head", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (2.1, (28.0, 14.0, -12.0)),
    ]))
    asm.add_animation("death", "hold", death_dur, death_tr)

    return asm


# ---------------------------------------------------------------------------
# Shared Anti-Lizard Winged Predator Dragon Builder (Infernal + Frost)
# ---------------------------------------------------------------------------


def _build_winged_predator_dragon(
    model_name: str,
    assembler_cls: Optional[type],
    palette_override: Optional[Mapping[str, str]],
    *,
    accent_material: str,
    gem_material: str,
    scale_main: str,
    scale_dark: str,
    belly_mat: str,
    horn_mat: str,
    claw_mat: str,
    wing_mem_a: str,
    wing_mem_b: str,
    crest_mat: str,
    eye_mat: str,
    chest_pitch_deg: float,
    waist_taper_scale: float,
    horn_style: str,
    vfx_theme: str,
) -> Any:
    """Build a proud elevated anti-lizard winged dragon with 11-plate chest and continuous 4-finger wings."""
    cls = _resolve_assembler_cls(assembler_cls)
    asm = cls(
        model_name,
        accent_material=accent_material,
        gem_material=gem_material,
        palette_override=palette_override,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-24.0, 0.0, -24.0], [24.0, 44.0, 24.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 19.0, 0.0], parent="root")
    asm.add_bone("ef_aura", [0.0, 22.0, -4.0], parent="root")

    # Elevated Predator Torso pitched proudly (+21 to +22.5 deg) so chest towers high above hips
    by = 19.4
    asm.add_bone("body", [0.0, by, 1.5], parent="root", rotation=[chest_pitch_deg, 0.0, 0.0])

    # 11-Plate Chamfered Torso (max_single_cube <= 5.5% volume, zero monolithic chest brick!)
    asm.add_cube(
        "body", "thorax_spine_core", [-2.6, by - 2.2, -10.2], [2.6, by + 2.6, -1.2],
        material=scale_main, detail="dragon_body",
    )
    asm.add_inflate_trim(
        "body", "thorax_collar_trim", [-2.6, by - 2.2, -10.2], [2.6, by + 2.6, -1.2],
        inflate=0.18, material=scale_dark,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm, "body", f"pectoral_plate_{tag}",
            (4.35 * sgn, by + 0.55, -7.2), (2.2, 4.6, 5.8),
            (14.0, 16.0 * sgn, -16.0 * sgn), material=scale_main,
        )
        _add_bevel_plate(
            asm, "body", f"rib_oblique_{tag}",
            (4.35 * sgn, by - 0.15, -1.6), (1.65, 3.8, 3.9),
            (0.0, -20.0 * sgn, -18.0 * sgn), material=scale_dark,
        )
        _add_bevel_plate(
            asm, "body", f"shoulder_cowl_{tag}",
            (3.15 * sgn, by + 3.65, -6.4), (2.5, 1.4, 6.4),
            (12.0, 10.0 * sgn, 24.0 * sgn), material=scale_dark,
        )
    _add_bevel_plate(
        asm, "body", "sternum_keel",
        (0.0, by - 3.65, -7.1), (4.1, 1.6, 6.0),
        (-20.0, 0.0, 0.0), material=belly_mat,
    )
    _add_bevel_plate(
        asm, "body", "chest_energy_core",
        (0.0, by - 4.85, -7.8), (2.5, 0.9, 4.2),
        (-20.0, 0.0, 0.0), material=gem_material,
    )
    ww_half = round(3.3 * waist_taper_scale, 3)
    asm.add_cube(
        "body", "waist_cinched", [-ww_half, by - 1.85, -0.8], [ww_half, by + 2.25, 5.2],
        material=scale_main,
    )
    _add_bevel_plate(
        asm, "body", "waist_belly_scutes",
        (0.0, by - 2.95, 2.2), (ww_half * 1.44, 1.15, 5.2),
        (14.0, 0.0, 0.0), material=belly_mat,
    )
    _add_bevel_plate(
        asm, "body", "pelvis_core",
        (0.0, by + 0.1, 8.8), (7.4, 4.8, 6.0),
        (-16.0, 0.0, 0.0), material=scale_dark,
    )
    _add_bevel_plate(
        asm, "body", "dorsal_spine_ridge",
        (0.0, by + 3.85, 0.8), (1.95, 1.2, 16.8),
        (-6.0, 0.0, 0.0), material=horn_mat,
    )
    asm.add_cutout_plane(
        "body", "dorsal_fin_front", [0.0, by + 4.75, -8.8], [0.0, by + 9.8, -1.2],
        plane_axis="x", profile="dorsal_fin_crest", material=crest_mat, emissive_tip=False,
    )
    asm.add_cutout_plane(
        "body", "dorsal_fin_rear", [0.0, by + 4.45, -0.2], [0.0, by + 9.0, 10.4],
        plane_axis="x", profile="dorsal_fin_crest", material=scale_dark, emissive_tip=False,
    )

    # Raised Predator Forelimbs: 3-bone chain (fl_arm_upper -> fl_arm_lower -> fl_arm_claw)
    for tag, sgn in (("fl", 1.0), ("fr", -1.0)):
        u_b = f"{tag}_arm_upper"
        l_b = f"{tag}_arm_lower"
        p_b = f"{tag}_arm_claw"
        px = 6.4 * sgn
        pz = -6.8
        asm.add_bone(u_b, [px, by - 1.2, pz], parent="body", rotation=[-chest_pitch_deg - 20.0, 0.0, 12.0 * sgn])
        asm.add_cube(
            u_b, f"{tag}_upper_arm",
            [px - 1.75, by - 10.8, pz - 1.85], [px + 1.75, by - 0.6, pz + 1.85],
            material=scale_main,
        )
        asm.add_inflate_trim(
            u_b, f"{tag}_arm_trim",
            [px - 1.75, by - 10.8, pz - 1.85], [px + 1.75, by - 0.6, pz + 1.85],
            inflate=0.18, material=scale_dark,
        )
        asm.add_bone(l_b, [px, by - 10.4, pz], parent=u_b, rotation=[34.0, 0.0, -12.0 * sgn])
        asm.add_cube(
            l_b, f"{tag}_lower_arm",
            [px - 1.38, by - 19.6, pz - 1.42], [px + 1.38, by - 9.8, pz + 1.42],
            material=scale_dark,
        )
        asm.add_bone(p_b, [px, by - 19.4, pz], parent=l_b, rotation=[-14.0, 0.0, 0.0])
        asm.add_cube(
            p_b, f"{tag}_palm",
            [px - 1.85, by - 21.3, pz - 2.6], [px + 1.85, by - 19.2, pz + 1.4],
            material=horn_mat,
        )
        for c_tag, dx_c, yaw_c in (("in", -1.25 * sgn, 20.0 * sgn), ("mid", 0.0, 0.0), ("out", 1.25 * sgn, -20.0 * sgn)):
            _add_bevel_plate(
                asm, p_b, f"{tag}_claw_{c_tag}",
                (px + dx_c, by - 20.6, pz - 3.85), (0.85, 1.05, 2.2),
                (-16.0, yaw_c, 0.0), material=claw_mat,
            )

    # Digitigrade 3-Bone Hindlegs (thigh +30 -> shin -62 -> ankle +34)
    for tag, sgn in (("bl", 1.0), ("br", -1.0)):
        th_b = f"{tag}_thigh"
        sh_b = f"{tag}_shin"
        ak_b = f"{tag}_ankle"
        hx = 5.6 * sgn
        hz = 8.8
        asm.add_bone(th_b, [hx, by - 0.8, hz], parent="body", rotation=[-chest_pitch_deg + 30.0, 0.0, 10.0 * sgn])
        asm.add_cube(
            th_b, f"{tag}_thigh_muscle",
            [hx - 2.0, by - 9.2, hz - 2.2], [hx + 2.0, by + 0.6, hz + 2.2],
            material=scale_main,
        )
        asm.add_inflate_trim(
            th_b, f"{tag}_thigh_trim",
            [hx - 2.0, by - 9.2, hz - 2.2], [hx + 2.0, by + 0.6, hz + 2.2],
            inflate=0.18, material=scale_dark,
        )
        asm.add_bone(sh_b, [hx, by - 8.8, hz], parent=th_b, rotation=[-62.0, 0.0, -6.0 * sgn])
        asm.add_cube(
            sh_b, f"{tag}_tibia",
            [hx - 1.45, by - 16.6, hz - 1.5], [hx + 1.45, by - 8.2, hz + 1.5],
            material=scale_dark,
        )
        asm.add_bone(ak_b, [hx, by - 16.2, hz], parent=sh_b, rotation=[34.0, 0.0, -4.0 * sgn])
        asm.add_cube(
            ak_b, f"{tag}_metatarsus",
            [hx - 1.25, by - 21.8, hz - 1.3], [hx + 1.25, by - 15.6, hz + 1.3],
            material=horn_mat,
        )
        asm.add_cube(
            ak_b, f"{tag}_foot",
            [hx - 1.95, by - 23.2, hz - 2.8], [hx + 1.95, by - 21.5, hz + 1.6],
            material=horn_mat,
        )
        for c_tag, dx_c, yaw_c in (("in", -1.28 * sgn, 22.0 * sgn), ("mid", 0.0, 0.0), ("out", 1.28 * sgn, -22.0 * sgn)):
            _add_bevel_plate(
                asm, ak_b, f"{tag}_claw_{c_tag}",
                (hx + dx_c, by - 22.5, hz - 4.0), (0.85, 1.05, 2.3),
                (-16.0, yaw_c, 0.0), material=claw_mat,
            )

    # Tall Muscular 4-Segment Arched S-Neck lifting skull high above shoulders
    neck_specs = (
        ("neck_1", "body", -9.6, 22.0, 3.05, 2.65, 6.4, -0.08),
        ("neck_2", "neck_1", -15.4, 10.0, 2.68, 2.38, 6.2, 0.08),
        ("neck_3", "neck_2", -21.0, -22.0, 2.38, 2.15, 6.0, -0.08),
        ("neck_4", "neck_3", -26.4, -22.0, 2.12, 1.95, 5.4, 0.08),
    )
    for idx_n, (nb, nparent, nz0, npitch, nr_w, nr_h, nlen, fin_x) in enumerate(neck_specs):
        asm.add_bone(nb, [0.0, by + 1.0, nz0], parent=nparent, rotation=[npitch, 0.0, 0.0])
        nz1 = nz0 - nlen
        asm.add_cube(
            nb, f"{nb}_core",
            [-nr_w, by + 1.0 - nr_h, nz1], [nr_w, by + 1.0 + nr_h, nz0 + 0.8],
            material=scale_main if (idx_n % 2 == 0) else scale_dark,
        )
        _add_bevel_plate(
            asm, nb, f"{nb}_throat",
            (0.0, by + 1.0 - nr_h - 0.72, 0.5 * (nz0 + nz1)),
            (nr_w * 1.38, 0.95, nlen - 1.0),
            (-12.0, 0.0, 0.0), material=belly_mat,
        )
        asm.add_cutout_plane(
            nb, f"{nb}_crest",
            [fin_x, by + 1.0 + nr_h + 0.16, nz1 + 0.8],
            [fin_x, by + 1.0 + nr_h + 4.4 - 0.35 * idx_n, nz0 - 0.8],
            plane_axis="x", profile="dorsal_fin_crest",
            material=crest_mat if (idx_n % 2 == 0) else horn_mat,
            emissive_tip=False,
        )

    # Fierce Wedge-Tapered Dragon Skull (snout_tip_w / cranium_w <= 0.52)
    hy = by + 1.0
    hz = -31.4
    asm.add_bone("h_head", [0.0, hy, hz], parent="neck_4", rotation=[-12.0, 0.0, 0.0])
    asm.add_cube(
        "h_head", "skull_cranium", [-3.15, hy - 2.15, hz - 6.6], [3.15, hy + 2.75, hz + 0.5],
        material=scale_main, detail="dragon_head",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm, "h_head", f"skull_cheek_{tag}",
            (3.85 * sgn, hy - 0.2, hz - 3.2), (1.15, 3.4, 5.4),
            (0.0, 18.0 * sgn, -14.0 * sgn), material=scale_dark,
        )
        _add_bevel_plate(
            asm, "h_head", f"skull_brow_{tag}",
            (2.55 * sgn, hy + 3.25, hz - 5.0), (1.75, 1.15, 5.4),
            (-10.0, 14.0 * sgn, -16.0 * sgn), material=horn_mat,
        )
        asm.add_cube(
            "h_head", f"eye_{tag}",
            [_xw(1.75, 3.15, sgn)[0], hy + 1.05, hz - 7.52],
            [_xw(1.75, 3.15, sgn)[1], hy + 2.25, hz - 6.68],
            material=eye_mat,
        )
        _add_bevel_plate(
            asm, "h_head", f"cheek_spike_{tag}",
            (5.15 * sgn, hy - 0.85, hz - 0.4), (1.1, 1.15, 4.2),
            (-12.0, 38.0 * sgn, 0.0), material=horn_mat,
        )
        asm.add_cutout_plane(
            "h_head", f"cheek_frill_{tag}",
            [_xw(5.1, 8.8, sgn)[0], hy - 1.6, hz - 1.8],
            [_xw(5.1, 8.8, sgn)[1], hy + 3.0, hz - 1.8],
            plane_axis="z", profile="fur_cheek_ruff",
            material="frost_ice" if horn_style == "frost_antler" else horn_mat,
            origin=[5.1 * sgn, hy + 0.7, hz - 1.8], rotation=[0.0, -24.0 * sgn, 14.0 * sgn],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

    _add_bevel_plate(
        asm, "h_head", "snout_bridge",
        (0.0, hy - 0.15, hz - 9.7), (4.4, 2.85, 4.9),
        (-8.0, 0.0, 0.0), material=scale_main, detail="dragon_snout_upper",
    )
    _add_bevel_plate(
        asm, "h_head", "snout_tip_wedge",
        (0.0, hy - 0.65, hz - 14.1), (3.1, 2.15, 3.4),
        (-12.0, 0.0, 0.0), material=scale_dark, detail="dragon_snout_upper",
    )
    _add_bevel_plate(
        asm, "h_head", "nasal_horn",
        (0.0, hy + 1.85, hz - 12.6), (1.15, 1.95, 2.6),
        (24.0, 0.0, 0.0), material=horn_mat,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fx0, fx1 = _xw(0.85, 1.72, sgn)
        asm.add_cube("h_head", f"upper_fang_{tag}", [fx0, hy - 2.95, hz - 14.7], [fx1, hy - 1.85, hz - 13.8], material=claw_mat)

    # Twin 3-Segment Swept Horns on cleanly socketed child bone chains (rx<0 sweeps UP, ry*sgn>0 flares OUT!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hb1 = f"horn_{tag}_1"
        hb2 = f"horn_{tag}_2"
        hb3 = f"horn_{tag}_3"
        asm.add_bone(hb1, [2.45 * sgn, hy + 2.45, hz - 1.4], parent="h_head", rotation=[-24.0, 18.0 * sgn, -10.0 * sgn])
        asm.add_cube(
            hb1, f"horn_{tag}_base",
            [2.45 * sgn - 0.85, hy + 1.6, hz - 1.8],
            [2.45 * sgn + 0.85, hy + 3.3, hz + 3.6],
            material=horn_mat, detail="horn_carved",
        )
        asm.add_bone(hb2, [2.45 * sgn, hy + 2.45, hz + 3.2], parent=hb1, rotation=[-14.0, 12.0 * sgn, -6.0 * sgn])
        asm.add_cube(
            hb2, f"horn_{tag}_mid",
            [2.45 * sgn - 0.68, hy + 1.77, hz + 2.8],
            [2.45 * sgn + 0.68, hy + 3.13, hz + 8.4],
            material=horn_mat, detail="horn_carved",
        )
        asm.add_bone(hb3, [2.45 * sgn, hy + 2.45, hz + 8.0], parent=hb2, rotation=[16.0, -6.0 * sgn, 4.0 * sgn])
        asm.add_cube(
            hb3, f"horn_{tag}_tip",
            [2.45 * sgn - 0.50, hy + 1.95, hz + 7.6],
            [2.45 * sgn + 0.50, hy + 2.95, hz + 12.6],
            material=gem_material if horn_style == "frost_antler" else accent_material,
        )
        if horn_style == "frost_antler":
            tine_b = f"horn_{tag}_tine"
            asm.add_bone(tine_b, [2.45 * sgn, hy + 2.9, hz + 5.2], parent=hb2, rotation=[28.0, 14.0 * sgn, -18.0 * sgn])
            asm.add_cube(
                tine_b, f"antler_tine_{tag}",
                [2.45 * sgn - 0.45, hy + 2.5, hz + 4.75],
                [2.45 * sgn + 0.45, hy + 6.5, hz + 5.65],
                material="frost_ice",
            )

    # Hinged Fanged Lower Jaw
    asm.add_bone("jaw", [0.0, hy - 2.0, hz - 5.2], parent="h_head", rotation=[0.0, 0.0, 0.0])
    _add_bevel_plate(
        asm, "jaw", "lower_jaw_base",
        (0.0, hy - 2.95, hz - 9.4), (3.7, 1.75, 7.4),
        (4.0, 0.0, 0.0), material=scale_dark, detail="dragon_snout_lower",
    )
    _add_bevel_plate(
        asm, "jaw", "lower_jaw_tip",
        (0.0, hy - 2.95, hz - 14.3), (2.45, 1.35, 2.8),
        (10.0, 0.0, 0.0), material=horn_mat,
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fx0, fx1 = _xw(0.75, 1.60, sgn)
        asm.add_cube("jaw", f"lower_fang_{tag}", [fx0, hy - 2.05, hz - 13.7], [fx1, hy - 1.15, hz - 12.8], material=claw_mat)

    # Colossal Continuous 4-Finger Radial Bat-Spar Wings (14 wing bones, span >= 186v -> >= 2.75x!)
    # Continuous full-chord membranes span RIGHT from wrist hub with Z-staggering -> ZERO gaps, ZERO paddles!
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        ws = f"{side}_wing_shoulder"
        wa = f"{side}_wing_arm"
        ww = f"{side}_wing_wrist"
        wf1 = f"{side}_wing_spar_1"
        wf2 = f"{side}_wing_spar_2"
        wf3 = f"{side}_wing_spar_3"
        wf4 = f"{side}_wing_spar_4"

        asm.add_bone(ws, [4.6 * sgn, by + 2.8, -5.2], parent="body", rotation=[-chest_pitch_deg + 8.0, -14.0 * sgn, 34.0 * sgn])
        x0, x1 = _xw(4.0, 28.0, sgn)
        asm.add_cube(ws, f"{side}_humerus", [x0, by + 1.95, -6.6], [x1, by + 4.35, -3.9], material=horn_mat, detail="horn_carved")
        wx0, wx1 = _xw(7.4, 28.2, sgn)
        asm.add_cutout_plane(
            ws, f"{side}_web_inner", [wx0, by - 16.5, -3.8], [wx1, by + 1.85, -3.8],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_a,
            origin=[0.5 * (wx0 + wx1), by + 1.85, -3.8], rotation=[28.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        asm.add_bone(wa, [27.6 * sgn, by + 3.15, -5.2], parent=ws, rotation=[-8.0, 12.0 * sgn, 16.0 * sgn])
        x0, x1 = _xw(27.0, 53.0, sgn)
        asm.add_cube(wa, f"{side}_radius", [x0, by + 2.2, -6.25], [x1, by + 4.15, -4.15], material=horn_mat)
        mx0, mx1 = _xw(27.8, 52.0, sgn)
        asm.add_cutout_plane(
            wa, f"{side}_web_forearm", [mx0, by - 19.8, -4.05], [mx1, by + 2.1, -4.05],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_a,
            origin=[0.5 * (mx0 + mx1), by + 2.1, -4.05], rotation=[28.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        asm.add_bone(ww, [52.6 * sgn, by + 3.2, -5.2], parent=wa, rotation=[6.0, -8.0 * sgn, -26.0 * sgn])
        x0, x1 = _xw(52.0, 56.0, sgn)
        asm.add_cube(ww, f"{side}_wrist_hub", [x0, by + 1.65, -6.5], [x1, by + 4.45, -2.6], material=horn_mat)
        gx0, gx1 = _xw(42.5, 60.5, sgn)
        asm.add_cutout_plane(
            ww, f"{side}_web_wrist_gusset", [gx0, by - 18.6, -3.55], [gx1, by + 1.60, -3.55],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_a,
            origin=[0.5 * (gx0 + gx1), by + 1.60, -3.55], rotation=[28.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        # Compact forward-hooked wing thumb talon embedded -0.6v into wrist_hub on child socket bones
        wth = f"{side}_wing_thumb"
        wth_tip = f"{side}_wing_thumb_tip"
        asm.add_bone(wth, [53.9 * sgn, by + 4.05, -6.15], parent=ww, rotation=[-36.0, 6.0 * sgn, -8.0 * sgn])
        cx0, cx1 = _xw(53.35, 54.45, sgn)
        asm.add_cube(
            wth, f"{side}_thumb_base",
            [cx0, by + 3.45, -7.25], [cx1, by + 4.75, -5.65],
            material=horn_mat,
        )
        asm.add_bone(wth_tip, [53.9 * sgn, by + 4.35, -7.05], parent=wth, rotation=[-40.0, 0.0, -6.0 * sgn])
        tx0_c, tx1_c = _xw(53.52, 54.28, sgn)
        asm.add_cube(
            wth_tip, f"{side}_thumb_claw",
            [tx0_c, by + 3.90, -8.75], [tx1_c, by + 4.78, -6.60],
            material=scale_dark,
        )

        # 4 Radial Finger Spars with DEEP, CONTINUOUS, Z-staggered bat-wing membranes (ZERO gaps, ZERO overlaps!)
        asm.add_bone(wf1, [55.5 * sgn, by + 4.25, -6.0], parent=ww, rotation=[2.0, 10.0 * sgn, 14.0 * sgn])
        x0, x1 = _xw(55.0, 94.5, sgn)
        asm.add_cube(wf1, f"{side}_spar1_bone", [x0, by + 3.65, -6.55], [x1, by + 4.85, -5.45], material=horn_mat)
        tx0, tx1 = _xw(55.6, 94.2, sgn)
        asm.add_cutout_plane(
            wf1, f"{side}_web_s1", [tx0, by - 12.2, -5.30], [tx1, by + 3.55, -5.30],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_b,
            origin=[0.5 * (tx0 + tx1), by + 3.55, -5.30], rotation=[28.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=(vfx_theme == "infernal_fire"),
        )

        asm.add_bone(wf2, [55.3 * sgn, by + 3.22, -4.95], parent=ww, rotation=[8.0, -4.0 * sgn, -10.0 * sgn])
        x0, x1 = _xw(54.8, 87.5, sgn)
        asm.add_cube(wf2, f"{side}_spar2_bone", [x0, by + 2.72, -5.45], [x1, by + 3.72, -4.45], material=horn_mat)
        tx0, tx1 = _xw(55.6, 87.2, sgn)
        asm.add_cutout_plane(
            wf2, f"{side}_web_s2", [tx0, by - 13.8, -4.20], [tx1, by + 2.62, -4.20],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_a,
            origin=[0.5 * (tx0 + tx1), by + 2.62, -4.20], rotation=[28.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        asm.add_bone(wf3, [54.9 * sgn, by + 2.40, -3.85], parent=ww, rotation=[16.0, -20.0 * sgn, -28.0 * sgn])
        x0, x1 = _xw(54.4, 79.0, sgn)
        asm.add_cube(wf3, f"{side}_spar3_bone", [x0, by + 1.93, -4.3], [x1, by + 2.87, -3.4], material=horn_mat)
        tx0, tx1 = _xw(56.8, 78.6, sgn)
        asm.add_cutout_plane(
            wf3, f"{side}_web_s3", [tx0, by - 10.8, -3.10], [tx1, by + 1.83, -3.10],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_b,
            origin=[0.5 * (tx0 + tx1), by + 1.83, -3.10], rotation=[30.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

        asm.add_bone(wf4, [54.4 * sgn, by + 1.55, -2.85], parent=ww, rotation=[24.0, -36.0 * sgn, -46.0 * sgn])
        x0, x1 = _xw(53.8, 70.0, sgn)
        asm.add_cube(wf4, f"{side}_spar4_bone", [x0, by + 1.12, -3.3], [x1, by + 1.98, -2.4], material=horn_mat)
        tx0, tx1 = _xw(58.4, 69.6, sgn)
        asm.add_cutout_plane(
            wf4, f"{side}_web_s4", [tx0, by - 6.8, -2.10], [tx1, by + 1.02, -2.10],
            plane_axis="z", profile="dragon_wing_web", material=wing_mem_a,
            origin=[0.5 * (tx0 + tx1), by + 1.02, -2.10], rotation=[30.0, 0.0, 0.0],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )

    # 7-Segment Tapered Whip Tail (0.84x smooth taper/seg, tail_len >= 1.35x body, bladed spade tip)
    tail_pitches = (-chest_pitch_deg + 8.0, 6.0, 8.0, 6.0, -10.0, -14.0, -10.0)
    tail_yaws = (0.0, 6.0, 8.0, -8.0, -10.0, 8.0, 6.0)
    prev_t = "body"
    tz = 12.2
    tw = 3.1
    th = 2.55
    tlen = 8.4
    for ti in range(7):
        tb = f"tail_{ti + 1}"
        asm.add_bone(tb, [0.0, by - 0.5, round(tz, 3)], parent=prev_t, rotation=[tail_pitches[ti], tail_yaws[ti], 0.0])
        nz = tz + tlen
        asm.add_cube(
            tb, f"tail_seg_{ti + 1}",
            [-round(tw, 3), round(by - 0.5 - th, 3), round(tz - 0.5, 3)],
            [round(tw, 3), round(by - 0.5 + th, 3), round(nz + 0.2, 3)],
            material=scale_main if (ti % 2 == 0) else scale_dark,
        )
        if ti < 5:
            tx_st = -0.12 if (ti % 2 == 0) else 0.12
            asm.add_cutout_plane(
                tb, f"tail_crest_{ti + 1}",
                [tx_st, round(by - 0.4 + th + 0.14, 3), round(tz + 0.9, 3)],
                [tx_st, round(by - 0.4 + th + 3.4 - 0.35 * ti, 3), round(nz - 0.7, 3)],
                plane_axis="x", profile="dorsal_fin_crest",
                material=crest_mat if (ti % 2 == 0) else horn_mat,
                emissive_tip=False,
            )
        if ti == 6:
            for stag, sgn in (("l", 1.0), ("r", -1.0)):
                bx0, bx1 = _xw(tw + 0.18, tw + 5.0, sgn)
                asm.add_cutout_plane(
                    tb, f"tail_spade_{stag}",
                    [bx0, round(by - 0.5, 3), round(tz + 0.4, 3)],
                    [bx1, round(by - 0.5, 3), round(nz + 3.6, 3)],
                    plane_axis="y", profile="blade_razor_edge", material=gem_material,
                    flip_u=(sgn < 0.0), emissive_tip=True,
                )
        prev_t = tb
        tz = nz
        tw *= 0.84
        th *= 0.84
        tlen *= 0.94

    # Attack-only Elemental Breath & Bold Blizzard Vortex VFX (strictly scale=(0,0,0) in idle/walk/death!)
    breath_y = hy - 1.2
    if vfx_theme == "infernal_fire":
        vfx_bones = ("vfx_breath_core", "vfx_breath_mid", "vfx_breath_tip")
        for vname, z0, z1, rad, mat_h, mat_v in (
            ("vfx_breath_core", hz - 17.6, hz - 29.8, 3.0, "fire_core", "fire_mid"),
            ("vfx_breath_mid", hz - 30.2, hz - 44.2, 4.6, "fire_mid", "fire_core"),
            ("vfx_breath_tip", hz - 44.6, hz - 58.6, 6.0, "fire_tip", "fire_mid"),
        ):
            asm.add_bone(vname, [0.0, breath_y, z0], parent="h_head")
            asm.add_cutout_plane(
                vname, f"{vname}_h", [-rad, breath_y, z1], [rad, breath_y, z0],
                plane_axis="y", profile="vortex_flame_plume", material=mat_h,
                flip_v=True, emissive_tip=True, thickness=0.05,
            )
            asm.add_cutout_plane(
                vname, f"{vname}_vu", [0.0, breath_y + 0.16, z1], [0.0, breath_y + rad, z0],
                plane_axis="x", profile="vortex_flame_plume", material=mat_v,
                flip_u=True, emissive_tip=True, thickness=0.05,
            )
            asm.add_cutout_plane(
                vname, f"{vname}_vd", [0.0, breath_y - rad, z1], [0.0, breath_y - 0.16, z0],
                plane_axis="x", profile="vortex_flame_plume", material=mat_h,
                flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
            )
    else:
        vfx_bones = ("vfx_blizzard_ring_a", "vfx_blizzard_ring_b", "vfx_cryo_lance_1", "vfx_cryo_lance_2")
        for rname, r_rad, r_y, r_tilt, r_mat in (
            ("vfx_blizzard_ring_a", 21.0, by + 29.0, 24.0, "cyan_glow"),
            ("vfx_blizzard_ring_b", 24.0, 3.2, -18.0, "blizzard_glow"),
        ):
            asm.add_bone(rname, [0.0, r_y, -2.0], parent="root", rotation=[r_tilt, 0.0, 0.0])
            for hi in range(6):
                ang = hi * 60.0
                rad_a = math.radians(ang)
                rx_p = math.cos(rad_a) * r_rad
                rz_p = -2.0 + math.sin(rad_a) * r_rad
                asm.add_cutout_plane(
                    rname, f"{rname}_s{hi}",
                    [round(rx_p - 7.8, 3), r_y, round(rz_p - 3.6, 3)],
                    [round(rx_p + 7.8, 3), r_y, round(rz_p + 3.6, 3)],
                    plane_axis="y", profile="solar_halo_arc", material=r_mat,
                    origin=[round(rx_p, 3), r_y, round(rz_p, 3)],
                    rotation=[0.0, round(-ang + 90.0, 2), 0.0],
                    emissive_tip=True, thickness=0.05,
                )
        for vname, z0, z1, rad, mat_h, mat_v in (
            ("vfx_cryo_lance_1", hz - 16.45, hz - 33.8, 3.2, "cyan_glow", "frost_ice"),
            ("vfx_cryo_lance_2", hz - 34.0, hz - 52.8, 4.8, "blizzard_glow", "cyan_glow"),
        ):
            asm.add_bone(vname, [0.0, breath_y, z0], parent="h_head")
            asm.add_cutout_plane(
                vname, f"{vname}_h", [-rad, breath_y, z1], [rad, breath_y, z0],
                plane_axis="y", profile="vortex_flame_plume", material=mat_h,
                flip_v=True, emissive_tip=True, thickness=0.05,
            )
            asm.add_cutout_plane(
                vname, f"{vname}_vu", [0.0, breath_y + 0.16, z1], [0.0, breath_y + rad, z0],
                plane_axis="x", profile="vortex_flame_plume", material=mat_v,
                flip_u=True, emissive_tip=True, thickness=0.05,
            )
            asm.add_cutout_plane(
                vname, f"{vname}_vd", [0.0, breath_y - rad, z1], [0.0, breath_y - 0.16, z0],
                plane_axis="x", profile="vortex_flame_plume", material=mat_h,
                flip_u=True, flip_v=True, emissive_tip=True, thickness=0.05,
            )

    _resolve_same_bone_clearances(asm)

    # -----------------------------------------------------------------------
    # 5 Distinct Commercial Animations for Winged Predator Dragons
    # -----------------------------------------------------------------------
    neck_chain = ["neck_1", "neck_2", "neck_3", "neck_4", "h_head"]
    tail_chain = [f"tail_{i}" for i in range(1, 8)]
    l_wings = ["left_wing_shoulder", "left_wing_arm", "left_wing_wrist", "left_wing_spar_1"]
    r_wings = ["right_wing_shoulder", "right_wing_arm", "right_wing_wrist", "right_wing_spar_1"]

    # 1. IDLE (2.4s loop)
    idle_dur = 2.4
    idle_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(idle_tr, vfx_bones, idle_dur)
    _add_tracks_to_anim(idle_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (0.0, 0.95, 0.0)), (1.2, (0.0, 0.0, 0.0)),
        (1.8, (0.0, -0.55, 0.0)), (2.4, (0.0, 0.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(idle_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (-2.8, 0.0, 0.0)), (1.2, (0.0, 0.0, 0.0)),
        (1.8, (2.2, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
    ]))
    for u_b, l_b, p_b in (
        ("fl_arm_upper", "fl_arm_lower", "fl_arm_claw"),
        ("fr_arm_upper", "fr_arm_lower", "fr_arm_claw"),
        ("bl_thigh", "bl_shin", "bl_ankle"),
        ("br_thigh", "br_shin", "br_ankle"),
    ):
        _add_tracks_to_anim(idle_tr, u_b, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.6, (0.0, -0.8, 0.0)), (1.2, (0.0, 0.0, 0.0)),
            (1.8, (0.0, 0.5, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ], channel="position"))
        _add_tracks_to_anim(idle_tr, u_b, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.6, (4.0, 0.0, 0.0)), (1.8, (-3.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(idle_tr, l_b, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.75, (-5.5, 0.0, 0.0)), (1.95, (4.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(idle_tr, p_b, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.90, (2.5, 0.0, 0.0)), (2.10, (-2.0, 0.0, 0.0)), (2.4, (0.0, 0.0, 0.0)),
        ]))
    w_idle = anim_engine.generate_wing_flap_chain(
        {"left": l_wings, "right": r_wings},
        duration=idle_dur, flap_amp_deg=11.0, fold_lag_deg=34.0, sweep_amp_deg=7.0, samples=13, anim_name="idle",
    )
    for bn, kfs in w_idle.items():
        _add_tracks_to_anim(idle_tr, bn, _kfs_to_tuples(kfs))
    for side in ("left", "right"):
        for s_idx, sp in enumerate((f"{side}_wing_spar_2", f"{side}_wing_spar_3", f"{side}_wing_spar_4")):
            for bn, kfs in _wave_chain_tuples([sp], idle_dur, 1.0, 6.0 + 2.0 * s_idx, 6.0 + 2.0 * s_idx, 35.0, "z", "x", 0.35, initial_phase_deg=95.0 + 22.0 * s_idx, anim_name="idle").items():
                _add_tracks_to_anim(idle_tr, bn, kfs)
    for bn, kfs in _wave_chain_tuples(neck_chain, idle_dur, 1.0, 3.5, 8.0, 36.0, "y", "x", 0.45, anim_name="idle").items():
        _add_tracks_to_anim(idle_tr, bn, kfs)
    for bn, kfs in _wave_chain_tuples(tail_chain, idle_dur, 1.0, 6.0, 20.0, 40.0, "y", "x", 0.25, anim_name="idle").items():
        _add_tracks_to_anim(idle_tr, bn, kfs)
    asm.add_animation("idle", "loop", idle_dur, idle_tr)

    # 2. WALK (1.6s loop)
    walk_dur = 1.6
    walk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(walk_tr, vfx_bones, walk_dur)
    _add_tracks_to_anim(walk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.4, 0.0)), (0.4, (0.0, 1.2, 0.0)), (0.8, (0.0, 0.4, 0.0)),
        (1.2, (0.0, 1.2, 0.0)), (1.6, (0.0, 0.4, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(walk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, -4.0, -3.0)), (0.4, (2.0, 0.0, 0.0)), (0.8, (0.0, 4.0, 3.0)),
        (1.2, (2.0, 0.0, 0.0)), (1.6, (0.0, -4.0, -3.0)),
    ]))
    for bone_u, bone_l, ph in (
        ("fl_arm_upper", "fl_arm_lower", 0.0),
        ("br_thigh", "br_shin", 0.0),
        ("fr_arm_upper", "fr_arm_lower", 1.0),
        ("bl_thigh", "bl_shin", 1.0),
    ):
        s = 1.0 if ph == 0.0 else -1.0
        _add_tracks_to_anim(walk_tr, bone_u, _sample_keyed_curve([
            (0.0, (-16.0 * s, 0.0, 0.0)), (0.4, (2.0, 0.0, 0.0)),
            (0.8, (16.0 * s, 0.0, 0.0)), (1.2, (-4.0, 0.0, 0.0)), (1.6, (-16.0 * s, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(walk_tr, bone_l, _sample_keyed_curve([
            (0.0, (12.0 * s, 0.0, 0.0)), (0.4, (-10.0, 0.0, 0.0)),
            (0.8, (-12.0 * s, 0.0, 0.0)), (1.2, (8.0, 0.0, 0.0)), (1.6, (12.0 * s, 0.0, 0.0)),
        ]))
    w_walk = anim_engine.generate_wing_flap_chain(
        {"left": l_wings, "right": r_wings},
        duration=walk_dur, flap_amp_deg=15.0, fold_lag_deg=38.0, sweep_amp_deg=10.0, samples=13, anim_name="walk",
    )
    for bn, kfs in w_walk.items():
        _add_tracks_to_anim(walk_tr, bn, _kfs_to_tuples(kfs))
    for bn, kfs in _wave_chain_tuples(neck_chain, walk_dur, 1.0, 4.5, 10.0, 34.0, "y", "x", 0.35, anim_name="walk").items():
        _add_tracks_to_anim(walk_tr, bn, kfs)
    for bn, kfs in _wave_chain_tuples(tail_chain, walk_dur, 1.0, 9.0, 26.0, 42.0, "y", "x", 0.25, anim_name="walk").items():
        _add_tracks_to_anim(walk_tr, bn, kfs)
    asm.add_animation("walk", "loop", walk_dur, walk_tr)

    # 3. ATTACK (3.4s once): Distinct choreographies for Infernal vs Frost dragons
    atk_dur = 3.4
    atk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    if vfx_theme == "frost_blizzard":
        # Distinct Glacial Frost-Dive Sweep + Ice Crest Flare choreography (wingtips stay cleanly above floor)
        _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (0.0, 0.0, 3.8)), (1.05, (-6.2, 22.5, -2.5)),
            (1.65, (0.0, 19.5, -8.2)), (2.25, (6.2, 24.5, -2.8)), (2.78, (0.0, 16.5, 2.5)),
            (3.15, (0.0, 2.6, 0.5)), (3.4, (0.0, 0.0, 0.0)),
        ], channel="position"))
        _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (4.0, -18.0, 0.0)), (1.08, (4.0, 32.0, 10.0)),
            (1.68, (8.0, -8.0, -8.0)), (2.28, (-8.0, -34.0, -10.0)), (2.82, (-6.0, 8.0, 4.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (0.0, -0.6, 0.0)), (1.10, (0.0, 1.8, 0.0)),
            (1.70, (0.0, 0.4, 0.0)), (2.32, (0.0, 2.8, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ], channel="position"))
        _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (12.0, 0.0, 0.0)), (1.10, (4.0, 0.0, 6.0)),
            (1.72, (8.0, 0.0, -6.0)), (2.32, (-20.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        for u_b, l_b, p_b, tuck_u, tuck_l in (
            ("fl_arm_upper", "fl_arm_lower", "fl_arm_claw", -44.0, 32.0),
            ("fr_arm_upper", "fr_arm_lower", "fr_arm_claw", -44.0, 32.0),
            ("bl_thigh", "bl_shin", "bl_ankle", -48.0, 36.0),
            ("br_thigh", "br_shin", "br_ankle", -48.0, 36.0),
        ):
            _add_tracks_to_anim(atk_tr, u_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.52, (16.0, 0.0, 0.0)), (1.05, (tuck_u, 0.0, 0.0)),
                (2.32, (tuck_u * 0.75, 0.0, 0.0)), (3.12, (6.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, l_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.58, (-14.0, 0.0, 0.0)), (1.14, (tuck_l, 0.0, 0.0)),
                (2.40, (tuck_l * 0.80, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, p_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.64, (6.0, 0.0, 0.0)), (1.20, (-22.0, 0.0, 0.0)),
                (2.48, (-16.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
        # Asymmetric banked dive wing strokes: cap combined shoulder+arm+wrist Z-fold <= 64 deg with graceful forward pitch flare
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            asym_1 = -8.0 if sgn > 0 else 8.0
            asym_2 = 8.0 if sgn > 0 else -8.0
            _add_tracks_to_anim(atk_tr, f"{side}_wing_shoulder", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.48, (-10.0, 10.0 * sgn, 8.0 * sgn)),
                (0.68, (-12.0, 8.0 * sgn, 6.0 * sgn)),
                (0.96, (-14.0, -14.0 * sgn, (-32.0 + asym_1) * sgn)),
                (1.32, (-6.0, 12.0 * sgn, 6.0 * sgn)),
                (1.74, (-12.0, -14.0 * sgn, (-30.0 + asym_2) * sgn)),
                (2.15, (-6.0, 10.0 * sgn, 8.0 * sgn)),
                (2.58, (-14.0, -16.0 * sgn, -36.0 * sgn)),
                (3.02, (-4.0, 8.0 * sgn, 8.0 * sgn)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, f"{side}_wing_arm", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.50, (-4.0, 4.0 * sgn, 4.0 * sgn)),
                (0.68, (-4.0, 4.0 * sgn, 2.0 * sgn)),
                (0.98, (0.0, -10.0 * sgn, -20.0 * sgn)),
                (1.32, (0.0, 6.0 * sgn, 4.0 * sgn)),
                (1.78, (0.0, -10.0 * sgn, -20.0 * sgn)),
                (2.15, (0.0, 4.0 * sgn, 4.0 * sgn)),
                (2.62, (0.0, -12.0 * sgn, -22.0 * sgn)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, f"{side}_wing_wrist", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.52, (0.0, 0.0, -6.0 * sgn)),
                (0.68, (0.0, 0.0, -4.0 * sgn)),
                (0.98, (0.0, 0.0, 14.0 * sgn)),
                (1.32, (0.0, 0.0, -8.0 * sgn)),
                (1.78, (0.0, 0.0, 14.0 * sgn)),
                (2.15, (0.0, 0.0, -8.0 * sgn)),
                (2.64, (0.0, 0.0, 16.0 * sgn)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
            for s_idx, sp in enumerate((f"{side}_wing_spar_1", f"{side}_wing_spar_2", f"{side}_wing_spar_3", f"{side}_wing_spar_4")):
                lag = 0.04 + 0.02 * s_idx
                _add_tracks_to_anim(atk_tr, sp, _sample_keyed_curve([
                    (0.0, (0.0, 0.0, 0.0)),
                    (0.52 + lag, (0.0, 0.0, -6.0 * sgn)),
                    (0.96 + lag, (0.0, 0.0, 12.0 * sgn)),
                    (1.32 + lag, (0.0, 0.0, -8.0 * sgn)),
                    (1.78 + lag, (0.0, 0.0, 12.0 * sgn)),
                    (2.15 + lag, (0.0, 0.0, -8.0 * sgn)),
                    (2.64 + lag, (0.0, 0.0, 14.0 * sgn)),
                    (3.4, (0.0, 0.0, 0.0)),
                ]))
        # Stalking low-sweep neck & sinuous S-curve ice-crest roar flare (graceful Y-yaw in f29)
        _add_tracks_to_anim(atk_tr, "neck_1", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (16.0, 18.0, 0.0)), (1.12, (8.0, 32.0, 0.0)),
            (1.72, (16.0, -32.0, 0.0)), (2.32, (-18.0, 16.0, 4.0)), (2.78, (-10.0, 14.0, 3.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_2", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.58, (12.0, 14.0, 0.0)), (1.20, (6.0, 22.0, 0.0)),
            (1.80, (12.0, -22.0, 0.0)), (2.40, (-12.0, 14.0, -4.0)), (2.82, (-8.0, 12.0, -3.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_3", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.64, (-10.0, 12.0, 0.0)), (1.26, (6.0, 18.0, 0.0)),
            (1.86, (10.0, -18.0, 0.0)), (2.46, (-8.0, -16.0, 4.0)), (2.86, (-6.0, -14.0, 3.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_4", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.70, (-12.0, 10.0, 0.0)), (1.32, (8.0, 14.0, 0.0)),
            (1.92, (12.0, -14.0, 0.0)), (2.52, (-6.0, -14.0, -3.0)), (2.90, (-5.0, -12.0, -2.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "h_head", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.76, (-16.0, 10.0, 0.0)), (1.36, (14.0, 12.0, 0.0)),
            (1.96, (16.0, -14.0, 0.0)), (2.56, (-10.0, 12.0, 3.0)), (2.94, (-6.0, 8.0, 2.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "jaw", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.52, (18.0, 0.0, 0.0)), (1.12, (48.0, 0.0, 0.0)),
            (2.25, (54.0, 0.0, 0.0)), (2.88, (16.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            _add_tracks_to_anim(atk_tr, f"horn_{tag}_1", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (1.15, (-8.0, 10.0 * sgn, -8.0 * sgn)),
                (2.35, (-14.0, 16.0 * sgn, -12.0 * sgn)), (3.4, (0.0, 0.0, 0.0)),
            ]))
        for ti, tb in enumerate(tail_chain):
            lag = 0.05 * ti
            amp = 11.0 + 3.5 * ti
            _add_tracks_to_anim(atk_tr, tb, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)),
                (min(3.3, 1.05 + lag), (6.0, -amp, 0.0)),
                (min(3.3, 1.85 + lag), (4.0, amp, 0.0)),
                (min(3.3, 2.55 + lag), (8.0, -amp * 0.5, 0.0)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
    else:
        _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.50, (0.0, 0.2, 2.0)), (0.95, (0.0, 18.8, 4.0)),
            (1.80, (0.0, 17.4, 2.5)), (2.55, (0.0, 16.2, 3.0)), (3.05, (0.0, 3.5, 0.5)),
            (3.4, (0.0, 0.0, 0.0)),
        ], channel="position"))
        _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.50, (0.0, -1.2, 0.0)), (0.95, (0.0, 2.4, 0.0)),
            (1.85, (0.0, 1.4, 0.0)), (2.60, (0.0, 1.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ], channel="position"))
        _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.50, (12.0, 0.0, 0.0)), (0.95, (-18.0, 0.0, 0.0)),
            (1.85, (-12.0, 0.0, 0.0)), (2.60, (-8.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        for u_b, l_b, p_b, tuck_u, tuck_l in (
            ("fl_arm_upper", "fl_arm_lower", "fl_arm_claw", -38.0, 26.0),
            ("fr_arm_upper", "fr_arm_lower", "fr_arm_claw", -38.0, 26.0),
            ("bl_thigh", "bl_shin", "bl_ankle", -44.0, 32.0),
            ("br_thigh", "br_shin", "br_ankle", -44.0, 32.0),
        ):
            _add_tracks_to_anim(atk_tr, u_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.50, (10.0, 0.0, 0.0)), (0.98, (tuck_u, 0.0, 0.0)),
                (2.55, (tuck_u * 0.9, 0.0, 0.0)), (3.15, (4.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, l_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.58, (-8.0, 0.0, 0.0)), (1.08, (tuck_l, 0.0, 0.0)),
                (2.62, (tuck_l * 0.85, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, p_b, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.64, (4.0, 0.0, 0.0)), (1.16, (-18.0, 0.0, 0.0)),
                (2.70, (-14.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
            ]))
        # Synchronized wing beats: cap combined shoulder+arm+wrist Z-fold <= 64 deg with graceful forward pitch flare
        for side, sgn in (("left", 1.0), ("right", -1.0)):
            _add_tracks_to_anim(atk_tr, f"{side}_wing_shoulder", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.48, (-10.0, 10.0 * sgn, 8.0 * sgn)),
                (0.68, (-12.0, 8.0 * sgn, 6.0 * sgn)),
                (0.94, (-16.0, -14.0 * sgn, -38.0 * sgn)), (1.32, (-8.0, 16.0 * sgn, 4.0 * sgn)),
                (1.74, (-12.0, -10.0 * sgn, -34.0 * sgn)), (2.15, (-6.0, 12.0 * sgn, 8.0 * sgn)),
                (2.58, (-10.0, -10.0 * sgn, -32.0 * sgn)), (3.00, (-4.0, 10.0 * sgn, 8.0 * sgn)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, f"{side}_wing_arm", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.50, (-4.0, 4.0 * sgn, 4.0 * sgn)),
                (0.68, (-4.0, 4.0 * sgn, 2.0 * sgn)),
                (0.96, (0.0, -10.0 * sgn, -24.0 * sgn)), (1.32, (0.0, 8.0 * sgn, 2.0 * sgn)),
                (1.78, (0.0, -8.0 * sgn, -22.0 * sgn)), (2.15, (0.0, 6.0 * sgn, 4.0 * sgn)),
                (2.62, (0.0, -8.0 * sgn, -20.0 * sgn)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            _add_tracks_to_anim(atk_tr, f"{side}_wing_wrist", _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (0.52, (0.0, 0.0, -6.0 * sgn)),
                (0.68, (0.0, 0.0, -4.0 * sgn)),
                (0.98, (0.0, 0.0, 16.0 * sgn)), (1.32, (0.0, 0.0, -8.0 * sgn)),
                (1.80, (0.0, 0.0, 14.0 * sgn)), (2.15, (0.0, 0.0, -8.0 * sgn)),
                (2.66, (0.0, 0.0, 14.0 * sgn)), (3.4, (0.0, 0.0, 0.0)),
            ]))
            for s_idx, sp in enumerate((f"{side}_wing_spar_1", f"{side}_wing_spar_2", f"{side}_wing_spar_3", f"{side}_wing_spar_4")):
                lag = 0.04 + 0.02 * s_idx
                _add_tracks_to_anim(atk_tr, sp, _sample_keyed_curve([
                    (0.0, (0.0, 0.0, 0.0)),
                    (0.52 + lag, (0.0, 0.0, -6.0 * sgn)),
                    (0.98 + lag, (0.0, 0.0, 12.0 * sgn)),
                    (1.32 + lag, (0.0, 0.0, -8.0 * sgn)),
                    (1.80 + lag, (0.0, 0.0, 12.0 * sgn)),
                    (2.15 + lag, (0.0, 0.0, -8.0 * sgn)),
                    (2.66 + lag, (0.0, 0.0, 12.0 * sgn)),
                    (3.4, (0.0, 0.0, 0.0)),
                ]))
        _add_tracks_to_anim(atk_tr, "neck_1", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.55, (-14.0, 0.0, 0.0)), (1.05, (-26.0, -32.0, 0.0)),
            (1.50, (12.0, -26.0, 0.0)), (2.25, (14.0, 32.0, 0.0)), (2.75, (-6.0, 10.0, 0.0)),
            (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_2", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.62, (-10.0, 0.0, 0.0)), (1.14, (-16.0, -20.0, 0.0)),
            (1.58, (10.0, -20.0, 0.0)), (2.32, (10.0, 22.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_3", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.70, (-8.0, 0.0, 0.0)), (1.22, (8.0, -16.0, 0.0)),
            (2.38, (10.0, 16.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "neck_4", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.76, (-8.0, 0.0, 0.0)), (1.28, (10.0, -12.0, 0.0)),
            (2.44, (10.0, 14.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "h_head", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.82, (-12.0, 0.0, 0.0)), (1.34, (18.0, -10.0, 0.0)),
            (2.48, (18.0, 12.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, "jaw", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.60, (14.0, 0.0, 0.0)), (1.15, (52.0, 0.0, 0.0)),
            (2.45, (48.0, 0.0, 0.0)), (2.95, (10.0, 0.0, 0.0)), (3.4, (0.0, 0.0, 0.0)),
        ]))
        for ti, tb in enumerate(tail_chain):
            lag = 0.05 * ti
            amp = 10.0 + 3.5 * ti
            _add_tracks_to_anim(atk_tr, tb, _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)),
                (min(3.3, 1.15 + lag), (-4.0, amp, 0.0)),
                (min(3.3, 2.35 + lag), (4.0, -amp, 0.0)),
                (3.4, (0.0, 0.0, 0.0)),
            ]))
    if vfx_theme == "infernal_fire":
        for vname, ton, tpk, thd, tof, pk, dz in (
            ("vfx_breath_core", 1.10, 1.24, 2.58, 2.86, (1.24, 1.24, 1.15), 2.8),
            ("vfx_breath_mid", 1.14, 1.28, 2.52, 2.78, (1.28, 1.28, 1.22), 4.2),
            ("vfx_breath_tip", 1.18, 1.32, 2.46, 2.70, (1.32, 1.32, 1.26), 5.6),
        ):
            atk_tr[vname] = (
                _pulse_vfx_scale(ton, tpk, thd, tof, atk_dur, peak=pk)
                + _sample_keyed_curve([
                    (0.0, (0.0, 0.0, 0.0)), (1.30, (0.0, 0.0, 35.0)), (1.95, (0.0, 0.0, -40.0)),
                    (2.60, (0.0, 0.0, 45.0)), (atk_dur, (0.0, 0.0, 0.0)),
                ])
                + _sample_keyed_curve([
                    (0.0, (0.0, 0.0, 0.0)), (ton, (0.0, -0.3, dz)), (tof, (0.0, -0.3, dz)), (atk_dur, (0.0, 0.0, 0.0)),
                ], channel="position")
            )
    else:
        atk_tr["vfx_blizzard_ring_a"] = _pulse_vfx_scale(0.82, 1.08, 2.55, 2.90, atk_dur, peak=(1.25, 1.25, 1.25)) + _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.85, (0.0, 0.0, 0.0)), (1.90, (0.0, 360.0, 0.0)),
            (2.95, (0.0, 720.0, 0.0)), (atk_dur, (0.0, 720.0, 0.0)),
        ])
        atk_tr["vfx_blizzard_ring_b"] = _pulse_vfx_scale(0.92, 1.18, 2.50, 2.86, atk_dur, peak=(1.22, 1.22, 1.22)) + _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.95, (0.0, 0.0, 0.0)), (1.95, (0.0, -360.0, 0.0)),
            (2.90, (0.0, -720.0, 0.0)), (atk_dur, (0.0, -720.0, 0.0)),
        ])
        atk_tr["vfx_cryo_lance_1"] = (
            _pulse_vfx_scale(1.10, 1.26, 2.58, 2.86, atk_dur, peak=(1.26, 1.26, 1.24))
            + _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (1.10, (0.0, -0.4, 3.6)), (2.86, (0.0, -0.4, 3.6)), (atk_dur, (0.0, 0.0, 0.0)),
            ], channel="position")
        )
        atk_tr["vfx_cryo_lance_2"] = (
            _pulse_vfx_scale(1.16, 1.32, 2.52, 2.78, atk_dur, peak=(1.30, 1.30, 1.28))
            + _sample_keyed_curve([
                (0.0, (0.0, 0.0, 0.0)), (1.16, (0.0, -0.4, 5.2)), (2.78, (0.0, -0.4, 5.2)), (atk_dur, (0.0, 0.0, 0.0)),
            ], channel="position")
        )
    asm.add_animation("attack", "once", atk_dur, atk_tr)

    # 4. SKILL_CAST (2.6s once)
    sk_dur = 2.6
    sk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(sk_tr, vfx_bones, sk_dur)
    _add_tracks_to_anim(sk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, -52.0, 0.0)), (1.35, (0.0, 96.0, 0.0)),
        (1.95, (0.0, 24.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(sk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.60, (-12.0, 0.0, -8.0)), (1.30, (6.0, 0.0, 10.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(sk_tr, f"{side}_wing_shoulder", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.65, (0.0, -24.0 * sgn, 28.0 * sgn)),
            (1.30, (0.0, 18.0 * sgn, -16.0 * sgn)), (2.6, (0.0, 0.0, 0.0)),
        ]))
    for ti, tb in enumerate(tail_chain):
        _add_tracks_to_anim(sk_tr, tb, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, -14.0 - 3.0 * ti, 0.0)),
            (1.20, (0.0, 22.0 + 4.0 * ti, 0.0)), (1.90, (0.0, -8.0 - 2.0 * ti, 0.0)), (2.6, (0.0, 0.0, 0.0)),
        ]))
    _add_tracks_to_anim(sk_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.75, (44.0, 0.0, 0.0)), (1.65, (38.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    asm.add_animation("skill_cast", "once", sk_dur, sk_tr)

    # 5. DEATH (2.2s hold)
    death_dur = 2.2
    death_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(death_tr, vfx_bones, death_dur)
    _add_tracks_to_anim(death_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.6, (0.0, 1.5, 0.0)), (1.5, (0.0, -6.5, 0.0)), (2.2, (0.0, -7.2, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(death_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (-8.0, 0.0, 0.0)), (1.55, (18.0, 0.0, 12.0)), (2.2, (20.0, 0.0, 14.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(death_tr, f"{side}_wing_shoulder", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.2, (8.0, -20.0 * sgn, -28.0 * sgn)), (2.2, (12.0, -28.0 * sgn, -36.0 * sgn)),
        ]))
        _add_tracks_to_anim(death_tr, f"{side}_wing_arm", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (2.2, (0.0, -14.0 * sgn, -24.0 * sgn)),
        ]))
    for ni, nb in enumerate(neck_chain):
        _add_tracks_to_anim(death_tr, nb, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (0.6, (-6.0, 0.0, 0.0)), (2.2, (14.0 + 2.0 * ni, 6.0 * (1 if ni % 2 == 0 else -1), 0.0)),
        ]))
    _add_tracks_to_anim(death_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.7, (36.0, 0.0, 0.0)), (2.2, (22.0, 0.0, 0.0)),
    ]))
    asm.add_animation("death", "hold", death_dur, death_tr)

    return asm


def build_infernal_elder_dragon(
    assembler_cls: Optional[type] = None,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build the colossal anti-lizard Infernal Elder Dragon with magma-veined 4-finger wings."""
    return _build_winged_predator_dragon(
        "infernal_elder_dragon",
        assembler_cls=assembler_cls,
        palette_override=palette_override,
        accent_material="royal_gold",
        gem_material="magma_glow",
        scale_main="dragon_crimson_scale",
        scale_dark="dragon_obsidian_scale",
        belly_mat="dragon_belly",
        horn_mat="horn_dark",
        claw_mat="ivory",
        wing_mem_a="dragon_crimson_scale",
        wing_mem_b="shrine_vermilion",
        crest_mat="shrine_vermilion",
        eye_mat="magma_glow",
        chest_pitch_deg=21.0,
        waist_taper_scale=1.0,
        horn_style="elder_curved",
        vfx_theme="infernal_fire",
    )


def build_obsidian_frost_predator_dragon(
    assembler_cls: Optional[type] = None,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build the sleek glacial Obsidian Frost Predator Dragon with crystal ribcage and frost wings."""
    return _build_winged_predator_dragon(
        "obsidian_frost_predator_dragon",
        assembler_cls=assembler_cls,
        palette_override=palette_override,
        accent_material="mithril_silver",
        gem_material="cyan_glow",
        scale_main="dragon_obsidian_scale",
        scale_dark="obsidian",
        belly_mat="stag_silver",
        horn_mat="horn_dark",
        claw_mat="frost_ice",
        wing_mem_a="frost_ice",
        wing_mem_b="fin_blue",
        crest_mat="frost_ice",
        eye_mat="cyan_glow",
        chest_pitch_deg=22.5,
        waist_taper_scale=0.94,
        horn_style="frost_antler",
        vfx_theme="frost_blizzard",
    )


# ---------------------------------------------------------------------------
# 4. CELESTIAL SERPENT DRAGON (Round-Bodied Octagonal 12-Seg Eastern Shenlong)
# ---------------------------------------------------------------------------


def build_celestial_serpent_dragon(
    assembler_cls: Optional[type] = None,
    palette_override: Optional[Mapping[str, str]] = None,
) -> Any:
    """Build a round-bodied octagonal 12-segment eastern cloud shenlong with lustre orb helix."""
    cls = _resolve_assembler_cls(assembler_cls)
    asm = cls(
        "celestial_serpent_dragon",
        accent_material="imperial_gold_mane",
        gem_material="gold_glow",
        palette_override=palette_override,
        use_physics_anim=False,
    )

    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-22.0, 0.0, -22.0], [22.0, 48.0, 22.0], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 23.0, -4.0], parent="root")
    asm.add_bone("ef_aura", [0.0, 26.0, -4.0], parent="root")

    # Majestic Floating Vertical S-Coil Spine cleanly above floor (min_y >= +4.0v, y_span_ratio >= 0.34!)
    by = 28.5
    asm.add_bone("body", [0.0, by, -6.0], parent="root", rotation=[12.0, 0.0, 0.0])
    _add_octagonal_segment_geometry(
        asm, "body", "chest", 0.0, by, -9.8, -2.4, radius=3.45,
        core_mat="jade_scale", chamfer_mat="jade_deep_scale",
        belly_mat="jade_belly", mane_mat="imperial_gold_mane",
        mane_x_offset=0.0, add_mane=True, add_cloud_fin=True, emissive_mane=False,
    )
    asm.add_inflate_trim(
        "body", "chest_gold_collar",
        [-2.2, by - 2.2, -9.8], [2.2, by + 2.2, -2.4],
        inflate=0.18, material="imperial_gold_mane",
    )

    # 2-Segment Proud Elevated S-Neck lifting the imperial dragon head dramatically high!
    asm.add_bone("neck_1", [0.0, by, -9.6], parent="body", rotation=[28.0, 0.0, 0.0])
    _add_octagonal_segment_geometry(
        asm, "neck_1", "neck1", 0.0, by, -16.0, -9.2, radius=3.05,
        core_mat="jade_scale", chamfer_mat="jade_deep_scale",
        belly_mat="jade_belly", mane_mat="imperial_gold_mane",
        mane_x_offset=0.08, add_mane=True, emissive_mane=False,
    )
    asm.add_bone("neck_2", [0.0, by, -15.8], parent="neck_1", rotation=[-20.0, 0.0, 0.0])
    _add_octagonal_segment_geometry(
        asm, "neck_2", "neck2", 0.0, by, -21.8, -15.4, radius=2.75,
        core_mat="jade_deep_scale", chamfer_mat="jade_scale",
        belly_mat="jade_belly", mane_mat="jade_emerald",
        mane_x_offset=-0.08, add_mane=True, emissive_mane=False,
    )

    # Fierce Imperial Eastern Dragon Head (compact cranium, connected branching antlers, flowing whiskers!)
    hy = by
    hz = -21.6
    asm.add_bone("h_head", [0.0, hy, hz], parent="neck_2", rotation=[-18.0, 0.0, 0.0])
    asm.add_cube(
        "h_head", "head_cranium", [-2.75, hy - 2.1, hz - 5.9], [2.75, hy + 2.35, hz + 0.35],
        material="jade_scale", detail="eastern_dragon_head",
    )
    asm.add_inflate_trim(
        "h_head", "head_crown_trim",
        [-2.75, hy - 2.1, hz - 5.9], [2.75, hy + 2.35, hz + 0.35],
        inflate=0.16, material="imperial_gold_mane",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        _add_bevel_plate(
            asm, "h_head", f"head_brow_{tag}",
            (2.25 * sgn, hy + 2.75, hz - 4.2), (1.7, 1.05, 5.0),
            (-10.0, 16.0 * sgn, -16.0 * sgn), material="imperial_gold_mane",
        )
        _add_bevel_plate(
            asm, "h_head", f"head_cheek_{tag}",
            (3.45 * sgn, hy - 0.1, hz - 2.8), (1.0, 3.0, 4.8),
            (0.0, 18.0 * sgn, -12.0 * sgn), material="jade_deep_scale",
        )
        asm.add_cube(
            "h_head", f"eye_{tag}",
            [_xw(1.45, 2.75, sgn)[0], hy + 0.85, hz - 6.75],
            [_xw(1.45, 2.75, sgn)[1], hy + 1.95, hz - 5.98],
            material="gold_glow",
        )
        asm.add_cutout_plane(
            "h_head", f"lion_mane_{tag}",
            [_xw(4.2, 9.6, sgn)[0], hy - 2.6, hz - 1.2],
            [_xw(4.2, 9.6, sgn)[1], hy + 3.2, hz - 1.2],
            plane_axis="z", profile="koi_silk_veil", material="imperial_gold_mane",
            origin=[4.2 * sgn, hy + 0.4, hz - 1.2], rotation=[0.0, -24.0 * sgn, 14.0 * sgn],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        asm.add_cutout_plane(
            "h_head", f"crown_mane_crest_{tag}",
            [0.95 * sgn, hy + 2.6, hz + 0.6], [0.95 * sgn, hy + 7.2, hz + 6.2],
            plane_axis="x", profile="dorsal_fin_crest", material="imperial_gold_mane",
            origin=[0.95 * sgn, hy + 2.6, hz + 3.4], rotation=[-16.0, -10.0 * sgn, 10.0 * sgn],
            emissive_tip=False,
        )
        # Cleanly connected branching jade-gold imperial stag antlers (rx<0 sweeps UP, ry*sgn>0 flares OUT!)
        ab1 = f"antler_{tag}_1"
        ab2 = f"antler_{tag}_2"
        ab_f = f"antler_{tag}_fork"
        ab_b = f"antler_{tag}_brow"
        asm.add_bone(ab1, [2.1 * sgn, hy + 2.15, hz - 1.2], parent="h_head", rotation=[-30.0, 20.0 * sgn, -12.0 * sgn])
        asm.add_cube(
            ab1, f"antler_base_{tag}",
            [2.1 * sgn - 0.55, hy + 1.6, hz - 1.5],
            [2.1 * sgn + 0.55, hy + 2.7, hz + 3.6],
            material="imperial_gold_mane",
        )
        asm.add_bone(ab_b, [2.1 * sgn, hy + 2.5, hz + 1.0], parent=ab1, rotation=[28.0, -10.0 * sgn, -14.0 * sgn])
        asm.add_cube(
            ab_b, f"antler_brow_tine_{tag}",
            [2.1 * sgn - 0.44, hy + 2.1, hz + 0.56],
            [2.1 * sgn + 0.44, hy + 5.2, hz + 1.44],
            material="royal_gold",
        )
        asm.add_bone(ab2, [2.1 * sgn, hy + 2.15, hz + 3.2], parent=ab1, rotation=[-12.0, 10.0 * sgn, -6.0 * sgn])
        asm.add_cube(
            ab2, f"antler_mid_{tag}",
            [2.1 * sgn - 0.48, hy + 1.67, hz + 2.9],
            [2.1 * sgn + 0.48, hy + 2.63, hz + 8.0],
            material="imperial_gold_mane",
        )
        asm.add_bone(ab_f, [2.1 * sgn, hy + 2.45, hz + 5.8], parent=ab2, rotation=[26.0, 12.0 * sgn, -16.0 * sgn])
        asm.add_cube(
            ab_f, f"antler_fork_up_{tag}",
            [2.1 * sgn - 0.44, hy + 2.05, hz + 5.36],
            [2.1 * sgn + 0.44, hy + 5.9, hz + 6.24],
            material="royal_gold",
        )

    _add_bevel_plate(
        asm, "h_head", "snout_muzzle",
        (0.0, hy - 0.1, hz - 8.5), (4.2, 2.6, 4.5),
        (-6.0, 0.0, 0.0), material="jade_scale", detail="dragon_snout_upper",
    )
    _add_bevel_plate(
        asm, "h_head", "snout_nostril_cap",
        (0.0, hy + 0.15, hz - 11.4), (3.8, 2.15, 2.2),
        (-10.0, 0.0, 0.0), material="jade_deep_scale",
    )
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        fx0, fx1 = _xw(0.95, 1.80, sgn)
        asm.add_cube("h_head", f"upper_fang_{tag}", [fx0, hy - 2.6, hz - 11.8], [fx1, hy - 1.5, hz - 10.9], material="ivory")

    # Flowing Articulated Twin Golden Whiskers
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        w1 = f"{side}_whisker_1"
        w2 = f"{side}_whisker_2"
        asm.add_bone(w1, [2.1 * sgn, hy - 0.4, hz - 10.6], parent="h_head", rotation=[-8.0, -34.0 * sgn, -12.0 * sgn])
        wx0, wx1 = _xw(1.9, 9.6, sgn)
        asm.add_cube(w1, f"{side}_whisker_rod_1", [wx0, hy - 0.85, hz - 11.05], [wx1, hy + 0.05, hz - 10.15], material="imperial_gold_mane")
        asm.add_bone(w2, [9.4 * sgn, hy - 0.4, hz - 10.6], parent=w1, rotation=[12.0, -28.0 * sgn, 18.0 * sgn])
        wx0, wx1 = _xw(9.2, 16.4, sgn)
        asm.add_cube(w2, f"{side}_whisker_rod_2", [wx0, hy - 0.82, hz - 11.02], [wx1, hy + 0.02, hz - 10.18], material="royal_gold")

    # Hinged Fanged Lower Jaw with Golden Beard Tuft
    asm.add_bone("jaw", [0.0, hy - 1.85, hz - 4.8], parent="h_head", rotation=[0.0, 0.0, 0.0])
    _add_bevel_plate(
        asm, "jaw", "lower_jaw",
        (0.0, hy - 2.65, hz - 8.4), (3.4, 1.55, 6.6),
        (6.0, 0.0, 0.0), material="jade_belly", detail="dragon_snout_lower",
    )
    asm.add_cutout_plane(
        "jaw", "chin_beard", [0.0, hy - 6.4, hz - 10.6], [0.0, hy - 3.55, hz - 6.4],
        plane_axis="x", profile="tail_flame_tuft", material="imperial_gold_mane",
        flip_v=True, emissive_tip=False,
    )

    # 9-Segment Octagonal Flowing S-Coil Spine (deep vertical S-wave: y_span_ratio >= 0.34, 0 FLOOR_CLIPPING!)
    spine_specs = (
        ("spine_1", 22.0, 6.0, 3.22, 6.8, False),
        ("spine_2", 24.0, 10.0, 3.04, 6.8, False),
        ("spine_3", -14.0, 8.0, 2.88, 6.6, True),
        ("spine_4", -36.0, -6.0, 2.72, 6.6, False),
        ("spine_5", -32.0, -12.0, 2.52, 6.4, False),
        ("spine_6", 10.0, -10.0, 2.32, 6.2, True),
        ("spine_7", 28.0, 8.0, 2.08, 6.0, False),
        ("spine_8", 18.0, 12.0, 1.82, 5.8, False),
        ("spine_9", -18.0, 8.0, 1.48, 5.2, False),
    )
    prev_b = "body"
    cur_z = -2.6
    for s_idx, (sname, spitch, syaw, srad, slen, scloud) in enumerate(spine_specs):
        asm.add_bone(sname, [0.0, by, round(cur_z, 3)], parent=prev_b, rotation=[spitch, syaw, 0.0])
        nxt_z = cur_z + slen
        mx_st = 0.08 if (s_idx % 2 == 0) else -0.08
        _add_octagonal_segment_geometry(
            asm, sname, sname, 0.0, by, cur_z - 0.35, nxt_z + 0.15, radius=srad,
            core_mat="jade_scale" if (s_idx % 2 == 0) else "jade_deep_scale",
            chamfer_mat="jade_emerald" if (s_idx % 3 == 0) else ("jade_deep_scale" if (s_idx % 2 == 0) else "jade_scale"),
            belly_mat="jade_belly",
            mane_mat="imperial_gold_mane" if (s_idx % 2 == 0) else "royal_gold",
            mane_x_offset=mx_st,
            add_mane=(s_idx < 8),
            add_cloud_fin=scloud,
            emissive_mane=False,
        )
        if s_idx in (1, 3, 5):
            c_r_s = round(srad * 0.64, 4)
            asm.add_inflate_trim(
                sname, f"{sname}_gold_band",
                [-c_r_s, round(by - c_r_s, 4), round(cur_z - 0.35, 4)],
                [c_r_s, round(by + c_r_s, 4), round(nxt_z + 0.15, 4)],
                inflate=0.16, material="imperial_gold_mane",
            )
        if s_idx == 8:
            # Lush multi-plane imperial jade-and-gold fan tail tuft (0.0v alpha-cutout silk plumes)
            asm.add_cutout_plane(
                sname, "tail_plume_h", [-6.2, by, round(cur_z + 4.8, 3)], [6.2, by, round(cur_z + 17.6, 3)],
                plane_axis="y", profile="koi_silk_veil", material="jade_emerald",
                flip_v=True, emissive_tip=True,
            )
            asm.add_cutout_plane(
                sname, "tail_plume_v", [0.0, by - 1.2, round(cur_z + 5.0, 3)], [0.0, by + 7.2, round(cur_z + 17.8, 3)],
                plane_axis="x", profile="koi_silk_veil", material="imperial_gold_mane",
                emissive_tip=True,
            )
            for ttag, tsgn in (("l", 1.0), ("r", -1.0)):
                asm.add_cutout_plane(
                    sname, f"tail_plume_diag_{ttag}",
                    [0.0, by - 0.8, round(cur_z + 5.2, 3)], [0.0, by + 5.8, round(cur_z + 16.4, 3)],
                    plane_axis="x", profile="tail_flame_tuft", material="royal_gold",
                    origin=[0.0, by + 0.4, round(cur_z + 5.2, 3)],
                    rotation=[0.0, round(18.0 * tsgn, 2), round(42.0 * tsgn, 2)],
                    emissive_tip=False,
                )
        prev_b = sname
        cur_z = nxt_z

    # 4 Sculpted Muscular Cloud-Tufted Eagle Claws (tapered thighs/shoulders + golden knee caps + curved talons)
    claw_mounts = (
        ("fl", "body", 3.9, by - 0.6, -6.2, 1.0),
        ("fr", "body", -3.9, by - 0.6, -6.2, -1.0),
        ("bl", "spine_4", 3.9, by - 0.5, 22.4, 1.0),
        ("br", "spine_4", -3.9, by - 0.5, 22.4, -1.0),
    )
    for tag, parent_b, cx_l, cy_l, cz_l, sgn in claw_mounts:
        u_b = f"{tag}_arm_upper"
        l_b = f"{tag}_arm_claw"
        asm.add_bone(u_b, [cx_l, cy_l, cz_l], parent=parent_b, rotation=[26.0, 14.0 * sgn, 24.0 * sgn])
        _add_bevel_plate(
            asm, u_b, f"{tag}_shoulder_guard",
            (cx_l + 0.95 * sgn, cy_l - 0.75, cz_l + 0.45), (2.2, 2.2, 2.2),
            (0.0, 14.0 * sgn, -18.0 * sgn), material="jade_deep_scale",
        )
        asm.add_cube(
            u_b, f"{tag}_upper",
            [cx_l - 1.15, cy_l - 5.2, cz_l - 1.15], [cx_l + 1.15, cy_l + 0.5, cz_l + 1.15],
            material="jade_scale",
        )
        asm.add_inflate_trim(
            u_b, f"{tag}_arm_trim",
            [cx_l - 1.15, cy_l - 5.2, cz_l - 1.15], [cx_l + 1.15, cy_l + 0.5, cz_l + 1.15],
            inflate=0.16, material="imperial_gold_mane",
        )
        asm.add_cutout_plane(
            u_b, f"{tag}_cloud_tuft",
            [cx_l + (0.8 if sgn > 0 else -5.6), cy_l - 2.6, cz_l + 1.0],
            [cx_l + (5.6 if sgn > 0 else -0.8), cy_l + 2.4, cz_l + 1.0],
            plane_axis="z", profile="koi_silk_veil", material="imperial_gold_mane",
            origin=[cx_l + 1.2 * sgn, cy_l - 0.2, cz_l + 1.0], rotation=[0.0, -28.0 * sgn, 16.0 * sgn],
            flip_u=(sgn < 0.0), emissive_tip=False,
        )
        asm.add_bone(l_b, [cx_l, cy_l - 4.9, cz_l], parent=u_b, rotation=[-48.0, 0.0, -14.0 * sgn])
        _add_bevel_plate(
            asm, l_b, f"{tag}_knee_cap",
            (cx_l, cy_l - 4.85, cz_l - 1.10), (1.85, 1.55, 0.95),
            (-18.0, 0.0, 0.0), material="royal_gold",
        )
        asm.add_cube(
            l_b, f"{tag}_forearm",
            [cx_l - 0.90, cy_l - 9.2, cz_l - 0.90], [cx_l + 0.90, cy_l - 4.6, cz_l + 0.90],
            material="jade_deep_scale",
        )
        asm.add_cube(
            l_b, f"{tag}_wrist_cuff",
            [cx_l - 1.02, cy_l - 9.45, cz_l - 1.02], [cx_l + 1.02, cy_l - 8.35, cz_l + 1.02],
            material="imperial_gold_mane",
        )
        for c_tag, dx_c, yaw_c in (("in", -0.95 * sgn, 26.0 * sgn), ("mid", 0.0, 0.0), ("out", 0.95 * sgn, -26.0 * sgn)):
            _add_bevel_plate(
                asm, l_b, f"{tag}_talon_{c_tag}",
                (cx_l + dx_c, cy_l - 9.65, cz_l - 1.45), (0.82, 0.82, 2.25),
                (-34.0, yaw_c, 0.0), material="ivory",
            )

    # Attack-only Radiant Faceted Celestial Sun-Orb + Cohesive Golden-Jade Aura Ring
    vfx_bones = ("vfx_lustre_orb", "vfx_cloud_halo")
    orb_y = by + 8.6
    orb_z = -41.5
    asm.add_bone("vfx_lustre_orb", [0.0, orb_y, orb_z], parent="root")
    asm.add_cube(
        "vfx_lustre_orb", "lustre_orb_core",
        [-1.95, orb_y - 1.95, orb_z - 1.95], [1.95, orb_y + 1.95, orb_z + 1.95],
        origin=[0.0, orb_y, orb_z], rotation=[45.0, 45.0, 35.0], material="gold_glow",
    )
    asm.add_inflate_trim(
        "vfx_lustre_orb", "lustre_orb_sheen",
        [-1.95, orb_y - 1.95, orb_z - 1.95], [1.95, orb_y + 1.95, orb_z + 1.95],
        inflate=0.22, origin=[0.0, orb_y, orb_z], rotation=[45.0, 45.0, 35.0], material="fire_core",
    )
    # 2 Crossed 0.0v radiant celestial sun-corona halo planes framing the orb
    asm.add_cutout_plane(
        "vfx_lustre_orb", "lustre_orb_corona_a",
        [-5.4, orb_y - 5.4, orb_z], [5.4, orb_y + 5.4, orb_z],
        plane_axis="z", profile="solar_halo_arc", material="gold_glow",
        origin=[0.0, orb_y, orb_z], rotation=[16.0, 20.0, 0.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "vfx_lustre_orb", "lustre_orb_corona_b",
        [-5.4, orb_y - 5.4, orb_z], [5.4, orb_y + 5.4, orb_z],
        plane_axis="z", profile="solar_halo_arc", material="cyan_glow",
        origin=[0.0, orb_y, orb_z], rotation=[-20.0, -16.0, 90.0],
        emissive_tip=True, thickness=0.05,
    )
    asm.add_bone("vfx_cloud_halo", [0.0, by + 11.5, 4.0], parent="root", rotation=[24.0, 0.0, -12.0])
    for hi in range(6):
        ang = hi * 60.0
        rad_a = math.radians(ang)
        hx = math.cos(rad_a) * 14.5
        hz_p = 4.0 + math.sin(rad_a) * 14.5
        asm.add_cutout_plane(
            "vfx_cloud_halo", f"cloud_halo_arc_{hi}",
            [round(hx - 8.6, 3), by + 11.5, round(hz_p - 3.6, 3)],
            [round(hx + 8.6, 3), by + 11.5, round(hz_p + 3.6, 3)],
            plane_axis="y", profile="solar_halo_arc",
            material="gold_glow" if (hi % 2 == 0) else "cyan_glow",
            origin=[round(hx, 3), by + 11.5, round(hz_p, 3)],
            rotation=[0.0, round(-ang + 90.0, 2), 0.0],
            emissive_tip=True, thickness=0.05,
        )

    _resolve_same_bone_clearances(asm)

    # -----------------------------------------------------------------------
    # 5 Distinct Commercial Animations for Celestial Serpent Dragon
    # -----------------------------------------------------------------------
    spine_chain = [f"spine_{i}" for i in range(1, 10)]
    neck_chain = ["neck_1", "neck_2", "h_head"]

    # 1. IDLE (2.6s loop)
    idle_dur = 2.6
    idle_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(idle_tr, vfx_bones, idle_dur)
    _add_tracks_to_anim(idle_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (0.0, 1.2, 0.0)), (1.30, (0.0, 0.0, 0.0)),
        (1.95, (0.0, -0.8, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ], channel="position"))
    for bn, kfs in _wave_chain_tuples(spine_chain, idle_dur, 1.0, 6.0, 18.0, 42.0, "y", "x", 0.35, anim_name="idle").items():
        _add_tracks_to_anim(idle_tr, bn, kfs)
    for bn, kfs in _wave_chain_tuples(neck_chain, idle_dur, 1.0, 4.5, 9.0, 36.0, "y", "x", 0.35, initial_phase_deg=90.0, anim_name="idle").items():
        _add_tracks_to_anim(idle_tr, bn, kfs)
    for side in ("left", "right"):
        for bn, kfs in _wave_chain_tuples([f"{side}_whisker_1", f"{side}_whisker_2"], idle_dur, 1.0, 8.0, 18.0, 45.0, "z", "y", 0.5, anim_name="idle").items():
            _add_tracks_to_anim(idle_tr, bn, kfs)
    for tag in ("fl", "fr", "bl", "br"):
        _add_tracks_to_anim(idle_tr, f"{tag}_arm_upper", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.3, (12.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(idle_tr, f"{tag}_arm_claw", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.45, (-16.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
        ]))
    asm.add_animation("idle", "loop", idle_dur, idle_tr)

    # 2. WALK / CLOUD_SWIM (1.6s loop)
    walk_dur = 1.6
    walk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(walk_tr, vfx_bones, walk_dur)
    _add_tracks_to_anim(walk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.4, (2.2, 1.8, -1.5)), (0.8, (0.0, 0.4, 0.0)),
        (1.2, (-2.2, 1.8, -1.5)), (1.6, (0.0, 0.0, 0.0)),
    ], channel="position"))
    for bn, kfs in _wave_chain_tuples(spine_chain, walk_dur, 2.0, 10.0, 26.0, 46.0, "y", "x", 0.30, anim_name="walk").items():
        _add_tracks_to_anim(walk_tr, bn, kfs)
    for bn, kfs in _wave_chain_tuples(neck_chain, walk_dur, 2.0, 6.0, 14.0, 40.0, "y", "x", 0.30, anim_name="walk").items():
        _add_tracks_to_anim(walk_tr, bn, kfs)
    for claw_b in ("fl_arm_upper", "fr_arm_upper", "bl_arm_upper", "br_arm_upper"):
        _add_tracks_to_anim(walk_tr, claw_b, _sample_keyed_curve([
            (0.0, (-12.0, 0.0, 0.0)), (0.8, (14.0, 0.0, 0.0)), (1.6, (-12.0, 0.0, 0.0)),
        ]))
    asm.add_animation("walk", "loop", walk_dur, walk_tr)

    # 3. ATTACK = SIG-03: celestial_vortex_coil_ascension (3.6s once - smooth S-wave flight around sun-orb)
    atk_dur = 3.6
    atk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (0.0, 7.5, 0.0)), (1.35, (0.0, 15.0, 0.0)),
        (2.05, (0.0, 18.5, -2.0)), (2.65, (0.0, 10.5, -6.0)), (3.15, (0.0, 4.5, -2.0)),
        (3.6, (0.0, 0.0, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(atk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.72, (0.0, -20.0, 0.0)), (1.42, (0.0, 22.0, 0.0)),
        (2.12, (0.0, -18.0, 0.0)), (2.82, (0.0, 14.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.95, (-12.0, 12.0, 4.0)), (1.95, (-16.0, -12.0, -4.0)),
        (2.65, (8.0, 10.0, 3.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    # Smooth sinusoidal S-wave yaw across spine_1..9 (eliminates tight pretzel kink in f15/f22)
    for si, sb in enumerate(spine_chain):
        lag = 0.05 * si
        phase_a = (si / 8.0) * math.pi * 1.45
        s_yaw_1 = round(16.0 * math.sin(phase_a + 0.45), 2)
        s_yaw_2 = round(-17.0 * math.sin(phase_a + 0.35), 2)
        s_yaw_3 = round(14.0 * math.cos(phase_a + 0.25), 2)
        s_pitch_1 = round(-6.0 * math.cos(phase_a), 2)
        s_pitch_2 = round(6.0 * math.sin(phase_a), 2)
        _add_tracks_to_anim(atk_tr, sb, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)),
            (min(3.45, 0.72 + lag), (s_pitch_1, s_yaw_1, 0.0)),
            (min(3.45, 1.42 + lag), (s_pitch_2, s_yaw_1 * 0.95, 0.0)),
            (min(3.45, 2.12 + lag), (-s_pitch_1, s_yaw_2, 0.0)),
            (min(3.50, 2.82 + lag), (s_pitch_2 * 0.7, s_yaw_3, 0.0)),
            (3.6, (0.0, 0.0, 0.0)),
        ]))
    _add_tracks_to_anim(atk_tr, "neck_1", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.15, (-16.0, 12.0, 0.0)), (1.95, (-22.0, -8.0, 0.0)),
        (2.60, (12.0, -10.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "neck_2", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.22, (-12.0, 10.0, 0.0)), (2.00, (-18.0, -6.0, 0.0)),
        (2.66, (10.0, -8.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "h_head", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.30, (-14.0, 6.0, 0.0)), (2.05, (-20.0, -6.0, 0.0)),
        (2.72, (10.0, 0.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    _add_tracks_to_anim(atk_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.15, (28.0, 0.0, 0.0)), (2.05, (48.0, 0.0, 0.0)),
        (2.75, (42.0, 0.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
    ]))
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        _add_tracks_to_anim(atk_tr, f"{side}_whisker_1", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.15, (0.0, 26.0 * sgn, 22.0 * sgn)),
            (2.25, (0.0, -22.0 * sgn, -16.0 * sgn)), (3.6, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{side}_whisker_2", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.28, (0.0, 30.0 * sgn, 26.0 * sgn)),
            (2.40, (0.0, -26.0 * sgn, -20.0 * sgn)), (3.6, (0.0, 0.0, 0.0)),
        ]))
    for tag in ("fl", "fr", "bl", "br"):
        _add_tracks_to_anim(atk_tr, f"{tag}_arm_upper", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.15, (-26.0, 0.0, 0.0)), (2.45, (18.0, 0.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
        ]))
        _add_tracks_to_anim(atk_tr, f"{tag}_arm_claw", _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (1.28, (22.0, 0.0, 0.0)), (2.58, (-22.0, 0.0, 0.0)), (3.6, (0.0, 0.0, 0.0)),
        ]))
    atk_tr["vfx_lustre_orb"] = _pulse_vfx_scale(
        0.55, 0.90, 2.65, 3.05, atk_dur, peak=(1.32, 1.32, 1.32)
    ) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.90, (0.0, 180.0, 90.0)), (1.95, (0.0, 540.0, 270.0)),
        (2.90, (0.0, 900.0, 450.0)), (3.6, (0.0, 1080.0, 540.0)),
    ]) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.15, (4.5, 4.0, 4.0)), (1.95, (-4.5, 7.0, 2.0)),
        (2.60, (0.0, 2.0, -6.0)), (3.6, (0.0, 0.0, 0.0)),
    ], channel="position")
    atk_tr["vfx_cloud_halo"] = _pulse_vfx_scale(
        0.95, 1.25, 2.25, 2.55, atk_dur, peak=(1.08, 1.08, 1.08)
    ) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.80, (0.0, -360.0, 0.0)), (3.6, (0.0, -720.0, 0.0)),
    ])
    asm.add_animation("attack", "once", atk_dur, atk_tr)

    # 4. SKILL_CAST (2.6s once)
    sk_dur = 2.6
    sk_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _add_tracks_to_anim(sk_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (6.0, 4.5, -4.0)), (1.30, (0.0, 6.0, -8.0)),
        (1.95, (-6.0, 4.5, -4.0)), (2.6, (0.0, 0.0, 0.0)),
    ], channel="position"))
    for bn, kfs in _wave_chain_tuples(spine_chain, sk_dur, 2.0, 14.0, 32.0, 48.0, "y", "x", 0.30, anim_name="skill_cast").items():
        _add_tracks_to_anim(sk_tr, bn, kfs)
    _add_tracks_to_anim(sk_tr, "jaw", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.65, (42.0, 0.0, 0.0)), (1.75, (38.0, 0.0, 0.0)), (2.6, (0.0, 0.0, 0.0)),
    ]))
    sk_tr["vfx_lustre_orb"] = _pulse_vfx_scale(0.45, 0.75, 1.85, 2.25, sk_dur, peak=(1.45, 1.45, 1.45)) + _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.3, (0.0, -360.0, 180.0)), (2.6, (0.0, -720.0, 360.0)),
    ])
    sk_tr["vfx_cloud_halo"] = _pulse_vfx_scale(0.60, 0.90, 1.75, 2.15, sk_dur, peak=(1.15, 1.15, 1.15))
    asm.add_animation("skill_cast", "once", sk_dur, sk_tr)

    # 5. DEATH (2.2s hold)
    death_dur = 2.2
    death_tr: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    _hide_vfx_bones(death_tr, vfx_bones, death_dur)
    _add_tracks_to_anim(death_tr, "root", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (0.55, (0.0, 2.5, 0.0)), (1.55, (0.0, -6.5, 0.0)), (2.2, (0.0, -7.2, 0.0)),
    ], channel="position"))
    _add_tracks_to_anim(death_tr, "body", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (1.5, (14.0, 0.0, 16.0)), (2.2, (16.0, 0.0, 20.0)),
    ]))
    for si, sb in enumerate(spine_chain):
        _add_tracks_to_anim(death_tr, sb, _sample_keyed_curve([
            (0.0, (0.0, 0.0, 0.0)), (2.2, (-4.0, 10.0 * (1 if si % 2 == 0 else -1), 0.0)),
        ]))
    _add_tracks_to_anim(death_tr, "h_head", _sample_keyed_curve([
        (0.0, (0.0, 0.0, 0.0)), (2.2, (24.0, 12.0, -14.0)),
    ]))
    asm.add_animation("death", "hold", death_dur, death_tr)

    return asm


BUILDERS: Dict[str, Callable[..., Any]] = {
    "crimson_phoenix_boss": build_crimson_phoenix_boss,
    "infernal_elder_dragon": build_infernal_elder_dragon,
    "obsidian_frost_predator_dragon": build_obsidian_frost_predator_dragon,
    "celestial_serpent_dragon": build_celestial_serpent_dragon,
}


# ---------------------------------------------------------------------------
# Quantitative Rig Metrics & Batch Exporter / Visual QA Driver
# ---------------------------------------------------------------------------


def compute_rig_metrics(bb_doc: Mapping[str, Any], bb_path: Optional[Path] = None) -> Dict[str, Any]:
    """Compute OBB SAT, max_single_cube_volume_share, rotated%, wingspan ratio, and airborne apex."""
    obb = omni_corpus.audit_obb_geometry(bb_doc, model_format="bbmodel")
    vols: List[Tuple[float, str]] = []
    for el in bb_doc.get("elements") or []:
        if el.get("visibility") is False:
            continue
        name = str(el.get("name") or "")
        if "hitbox" in name.lower():
            continue
        fr = el.get("from") or [0, 0, 0]
        to = el.get("to") or [0, 0, 0]
        dx = abs(float(to[0]) - float(fr[0]))
        dy = abs(float(to[1]) - float(fr[1]))
        dz = abs(float(to[2]) - float(fr[2]))
        vols.append((dx * dy * dz, name))
    total_vol = sum(v for v, _ in vols) or 1.0
    vols.sort(key=lambda item: -item[0])
    max_share = float(vols[0][0] / total_vol) if vols else 0.0
    top3 = [{"name": n, "volume": round(v, 2), "share_pct": round(100.0 * v / total_vol, 2)} for v, n in vols[:3]]

    if bb_path is not None:
        loaded = bb_renderer.load_model(bb_path)
    else:
        with tempfile.TemporaryDirectory() as td:
            tmp_p = Path(td) / f"{bb_doc.get('name', 'model')}.bbmodel"
            tmp_p.write_text(json.dumps(bb_doc), encoding="utf-8")
            loaded = bb_renderer.load_model(tmp_p)

    wingspan_audit = model_judge._audit_wingspan_to_body_ratio(
        loaded,
        model_judge.infer_archetype(loaded.name),
        model_path=bb_path,
    )
    max_root_y = 0.0
    atk_clip = loaded.animations.get("attack") if isinstance(loaded.animations, dict) else None
    if atk_clip is not None:
        clen = max(1e-4, float(atk_clip.length))
        for i in range(37):
            t = (i / 36.0) * clen
            wm, _ = bb_renderer.evaluate_bone_matrices(loaded, atk_clip, t)
            root_dy = float(wm[1, 1, 3]) if len(loaded.bones) > 1 else 0.0
            if root_dy > max_root_y:
                max_root_y = root_dy

    anim_names = [str(a.get("name") or "") for a in (bb_doc.get("animations") or [])]
    return {
        "visible_cube_count": int(obb["visible_cube_count"]),
        "bone_count": int(obb["bone_count"]),
        "interpenetrating_pairs": int(obb["interpenetrating_pairs"]),
        "coplanar_zfight_pairs": int(obb["coplanar_zfight_pairs"]),
        "socket_hinge_pairs": int(obb["socket_hinge_pairs"]),
        "air_gap_pairs": int(obb["joint_air_gap_audit"]["air_gap_pairs"]),
        "air_gap_details": list(obb["joint_air_gap_audit"]["air_gap_details"]),
        "rotated_cubes_pct": round(100.0 * float(obb["rotated_cube_ratio"]), 2),
        "max_single_cube_volume_share": round(max_share, 4),
        "max_single_cube_volume_share_pct": round(100.0 * max_share, 2),
        "top3_volume_cubes": top3,
        "wingspan_audit": wingspan_audit,
        "max_root_y_attack": round(max_root_y, 2),
        "animation_names": anim_names,
        "animation_count": len(anim_names),
    }


def export_v695_dragons_phoenix(
    out_dir: Path,
    size: int = 480,
    asset_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Export, render (480x480 auto backdrop), judge, and write manifest for all 4 v6.9.5 rigs."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = list(asset_ids) if asset_ids else list(V7_ASSET_IDS)
    cam_presets = {
        "crimson_phoenix_boss": (38.0, 14.0),
        "infernal_elder_dragon": (42.0, 16.0),
        "obsidian_frost_predator_dragon": (42.0, 16.0),
        "celestial_serpent_dragon": (44.0, 14.0),
    }

    records: List[Dict[str, Any]] = []
    for aid in targets:
        asm = BUILDERS[aid]()
        bb_doc, albedo_bytes, emissive_bytes = asm.build_dict()
        bb_path = out_dir / f"{aid}.bbmodel"
        png_path = out_dir / f"{aid}.png"
        em_path = out_dir / f"{aid}_e.png"
        tt_gif = out_dir / f"{aid}_turntable.gif"
        act_gif = out_dir / f"{aid}_action.gif"
        contact_png = out_dir / f"{aid}_contact.png"

        bb_path.write_text(json.dumps(bb_doc, indent=2), encoding="utf-8")
        png_path.write_bytes(albedo_bytes)
        em_path.write_bytes(emissive_bytes)

        yaw, pitch = cam_presets.get(aid, (40.0, 16.0))
        bb_renderer.render_turntable_gif(
            bb_path, tt_gif, clip="idle", frames=28, fps=16,
            size=size, pitch_deg=pitch, start_yaw_deg=yaw,
            contact_png=None, backdrop="auto",
        )
        bb_renderer.render_action_gif(
            bb_path, act_gif, clip="attack", frames=32, fps=18,
            size=size, yaw_deg=yaw, pitch_deg=pitch, yaw_pan_deg=18.0,
            contact_png=contact_png, backdrop="auto",
        )

        metrics = compute_rig_metrics(bb_doc, bb_path=bb_path)
        verdict = model_judge.judge_model(bb_path)
        records.append({
            "asset_id": aid,
            "bbmodel": str(bb_path),
            "albedo_png": str(png_path),
            "emissive_png": str(em_path),
            "turntable_gif": str(tt_gif),
            "action_gif": str(act_gif),
            "contact_png": str(contact_png),
            "metrics": metrics,
            "judge_score": round(float(verdict["score"]), 2),
            "judge_grade": str(verdict["grade"]),
            "judge_subscores": verdict.get("subscores") or {},
            "judge_prescriptions": [
                {
                    "code": p.get("code"),
                    "severity": p.get("severity"),
                    "summary": p.get("summary"),
                }
                for p in (verdict.get("prescriptions") or [])
            ],
        })

    manifest = {
        "wave": "v6.9.5_dragons_phoenix",
        "render_size": int(size),
        "backdrop": "auto",
        "asset_count": len(records),
        "assets": records,
    }
    manifest_path = out_dir / "manifest_v695_dragons_phoenix.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    default_out = Path(
        "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/"
        "rnd_media/training_history/v695_dragons_phoenix"
    )
    res = export_v695_dragons_phoenix(default_out, size=480)
    for rec in res["assets"]:
        m = rec["metrics"]
        w_ratio = m["wingspan_audit"].get("wingspan_to_body_ratio")
        print(
            f"{rec['asset_id']}: Judge={rec['judge_score']} ({rec['judge_grade']}) "
            f"OBB={m['interpenetrating_pairs']}/{m['coplanar_zfight_pairs']} "
            f"sock={m['socket_hinge_pairs']} gap={m['air_gap_pairs']} "
            f"maxCube={m['max_single_cube_volume_share_pct']}% rot={m['rotated_cubes_pct']}% "
            f"wing={w_ratio} apexY={m['max_root_y_attack']}"
        )
        for p in rec["judge_prescriptions"]:
            print(f"   [{p['severity']}] {p['code']}: {p['summary']}")

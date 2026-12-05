#!/usr/bin/env python3
"""Physics-driven Blockbench 3D animation solver and 2D pixel-art smear sprite animator.

Provides pure-Python analytical 2-bone/3-bone limb IK with foot-planting, traveling-wave
and damped-spring secondary motion chains, Disney combat arc keyframe generators,
Molang-to-keyframe baking, high-level .bbmodel physics rig animation compilation, and
procedural 32x32 animated pixel-art sprite synthesis with crisp Oklab smear arcs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as obr
import omni_model_judge as omj
import omni_pixelpack as pp


# ---------------------------------------------------------------------------
# 1. Core Keyframe Formatting, Merging, and Molang Baking
# ---------------------------------------------------------------------------


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _det_uuid(seed_key: str) -> str:
    h = hashlib.sha256(seed_key.encode("utf-8")).hexdigest()
    return f"{h[0:8]}-{h[8:12]}-4{h[13:16]}-a{h[17:20]}-{h[20:32]}"


def _fmt_num(val: float) -> str:
    if not math.isfinite(val) or abs(val) < 1e-6:
        return "0"
    txt = f"{float(val):.3f}".rstrip("0").rstrip(".")
    return "0" if txt in ("", "-0") else txt


def make_keyframe(
    channel: str,
    time_sec: float,
    vec: Sequence[float],
    interpolation: str = "catmullrom",
    uuid_seed: str = "",
) -> Dict[str, Any]:
    """Build a canonical Blockbench 4.x keyframe dictionary."""
    ch = str(channel).lower().strip()
    if ch not in ("rotation", "position", "scale"):
        raise ValueError(f"Unsupported keyframe channel '{channel}'")
    interp = str(interpolation).lower().strip()
    if interp not in ("catmullrom", "linear", "step", "bezier"):
        interp = "catmullrom"
    t_val = round(max(0.0, float(time_sec)), 4)
    vx = float(vec[0]) if len(vec) > 0 else (1.0 if ch == "scale" else 0.0)
    vy = float(vec[1]) if len(vec) > 1 else (1.0 if ch == "scale" else 0.0)
    vz = float(vec[2]) if len(vec) > 2 else (1.0 if ch == "scale" else 0.0)
    uid_key = uuid_seed or f"kf:{ch}:{t_val:.4f}:{vx:.3f}:{vy:.3f}:{vz:.3f}:{interp}"
    return {
        "channel": ch,
        "data_points": [
            {
                "x": _fmt_num(vx),
                "y": _fmt_num(vy),
                "z": _fmt_num(vz),
            }
        ],
        "uuid": _det_uuid(uid_key),
        "time": t_val,
        "color": -1,
        "interpolation": interp,
    }


def _kf_vec3(kf: Mapping[str, Any], anim_time: float = 0.0) -> np.ndarray:
    ch = str(kf.get("channel") or "rotation").lower()
    default_v = 1.0 if ch == "scale" else 0.0
    dps = kf.get("data_points") or []
    if not dps:
        return np.array([default_v, default_v, default_v], dtype=np.float64)
    dp = dps[0]
    return np.array(
        [
            obr._safe_molang_eval(dp.get("x", default_v), anim_time),
            obr._safe_molang_eval(dp.get("y", default_v), anim_time),
            obr._safe_molang_eval(dp.get("z", default_v), anim_time),
        ],
        dtype=np.float64,
    )


def merge_bone_tracks(
    *track_dicts: Mapping[str, Sequence[Mapping[str, Any]]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Merge multiple bone->keyframe track dictionaries, deduplicating same (channel, time)."""
    merged: Dict[str, Dict[Tuple[str, float], Dict[str, Any]]] = {}
    for td in track_dicts:
        if not td:
            continue
        for bone_name, kfs in td.items():
            bucket = merged.setdefault(str(bone_name), {})
            for kf in kfs:
                ch = str(kf.get("channel") or "rotation").lower()
                t_key = round(float(kf.get("time") or 0.0), 4)
                bucket[(ch, t_key)] = copy.deepcopy(dict(kf))
    out: Dict[str, List[Dict[str, Any]]] = {}
    for bone_name, bucket in merged.items():
        items = list(bucket.values())
        items.sort(key=lambda item: (str(item.get("channel", "")), float(item.get("time", 0.0))))
        out[bone_name] = items
    return out


def keyframes_to_assembler_tracks(
    tracks_by_bone: Mapping[str, Sequence[Mapping[str, Any]]],
) -> Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]:
    """Convert Blockbench keyframe dicts to BbmodelAssembler.add_animation tuple format."""
    converted: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    for bone_name, kfs in tracks_by_bone.items():
        entries: List[Tuple[str, float, Tuple[float, float, float], str]] = []
        for kf in kfs:
            ch = str(kf.get("channel") or "rotation").lower()
            t_val = float(kf.get("time") or 0.0)
            v = _kf_vec3(kf, t_val)
            interp = str(kf.get("interpolation") or "catmullrom").lower()
            entries.append((ch, t_val, (float(v[0]), float(v[1]), float(v[2])), interp))
        converted[str(bone_name)] = entries
    return converted


def bake_wave_to_bbmodel_keyframes(
    wave_spec: Union[Mapping[str, Any], Sequence[Union[str, float, int]]],
    duration: float = 2.0,
    samples: int = 13,
    channel: str = "rotation",
    interpolation: str = "catmullrom",
    bone_name: str = "bone",
    anim_name: str = "anim",
) -> List[Dict[str, Any]]:
    """Bake a Molang 3-vector expression or analytic wave spec into Blockbench keyframes."""
    dur = max(0.05, float(duration))
    n = max(3, int(samples))
    ch = str(channel).lower().strip()
    out: List[Dict[str, Any]] = []

    if isinstance(wave_spec, Mapping):
        axis = str(wave_spec.get("axis", "y")).lower()
        sec_axis = wave_spec.get("secondary_axis")
        sec_axis_str = str(sec_axis).lower() if sec_axis else ""
        amp = float(wave_spec.get("amp_deg", wave_spec.get("amp", 15.0)))
        sec_scale = float(wave_spec.get("secondary_scale", 0.0))
        freq_cycles = float(wave_spec.get("freq_cycles", 1.0))
        phase_deg = float(wave_spec.get("phase_deg", 0.0))
        sec_phase_offset = float(wave_spec.get("secondary_phase_offset_deg", -25.0))
        bias_raw = wave_spec.get("bias", (0.0, 0.0, 0.0))
        bias = [float(bias_raw[0]), float(bias_raw[1]), float(bias_raw[2])]
        ax_map = {"x": 0, "y": 1, "z": 2}
        p_idx = ax_map.get(axis, 1)
        s_idx = ax_map.get(sec_axis_str, -1)

        for s_i in range(n):
            u = s_i / float(n - 1)
            t_sec = u * dur
            ang = math.radians(360.0 * freq_cycles * u + phase_deg)
            vec = list(bias)
            vec[p_idx] += amp * math.sin(ang)
            if s_idx >= 0 and s_idx != p_idx and abs(sec_scale) > 1e-6:
                vec[s_idx] += amp * sec_scale * math.cos(ang + math.radians(sec_phase_offset))
            out.append(
                make_keyframe(
                    ch,
                    t_sec,
                    vec,
                    interpolation=interpolation,
                    uuid_seed=f"{anim_name}:{bone_name}:{ch}:bake:{s_i}",
                )
            )
        return out

    exprs = list(wave_spec)
    while len(exprs) < 3:
        exprs.append(1.0 if ch == "scale" else 0.0)
    for s_i in range(n):
        u = s_i / float(n - 1)
        t_sec = u * dur
        vec = [
            obr._safe_molang_eval(exprs[0], t_sec),
            obr._safe_molang_eval(exprs[1], t_sec),
            obr._safe_molang_eval(exprs[2], t_sec),
        ]
        out.append(
            make_keyframe(
                ch,
                t_sec,
                vec,
                interpolation=interpolation,
                uuid_seed=f"{anim_name}:{bone_name}:{ch}:molang:{s_i}",
            )
        )
    return out


# ---------------------------------------------------------------------------
# 2. Analytical 2-Bone and 3-Bone Limb IK + Foot-Planting Solver
# ---------------------------------------------------------------------------


def _extract_sagittal_coords(
    hip_pos: Sequence[float], target_pos: Sequence[float]
) -> Tuple[float, float]:
    """Project 2D (horiz, y) or 3D (x, y, z) hip/target into sagittal (d_horiz, d_down)."""
    if len(hip_pos) == 2 and len(target_pos) == 2:
        d_horiz = float(target_pos[0]) - float(hip_pos[0])
        d_down = float(hip_pos[1]) - float(target_pos[1])
        return d_horiz, d_down
    d_horiz = float(target_pos[2]) - float(hip_pos[2])
    d_down = float(hip_pos[1]) - float(target_pos[1])
    return d_horiz, d_down


def solve_two_bone_ik(
    hip_pos: Sequence[float],
    target_pos: Sequence[float],
    upper_len: float,
    lower_len: float,
    bend_sign: float = 1.0,
) -> Tuple[float, float]:
    """Exact Law-of-Cosines 2-bone IK returning (hip_pitch_deg, knee_pitch_deg).

    Uses Blockbench animation X-pitch convention where a rest limb hangs along -Y:
      knee = hip + (0, -upper_len * cos(a1), +upper_len * sin(a1))
      foot = knee + (0, -lower_len * cos(a1 + a2), +lower_len * sin(a1 + a2))
    bend_sign=+1.0 bends the knee forward (-Z, biped knee); bend_sign=-1.0 bends backward (+Z, hock).
    Safely clamps targets outside [|L1-L2|, L1+L2] without hyperextension or NaNs.
    """
    l1 = max(1e-5, abs(float(upper_len)))
    l2 = max(1e-5, abs(float(lower_len)))
    d_horiz, d_down = _extract_sagittal_coords(hip_pos, target_pos)
    dist = math.hypot(d_horiz, d_down)

    eps = 1e-6 * max(1.0, l1 + l2)
    min_reach = abs(l1 - l2) + eps
    max_reach = (l1 + l2) - eps
    if max_reach <= min_reach:
        return 0.0, 0.0

    base_angle = 0.0 if dist < 1e-9 else math.atan2(d_horiz, d_down)
    d_clamped = _clamp(dist, min_reach, max_reach)

    cos_alpha = _clamp(
        (l1 * l1 + d_clamped * d_clamped - l2 * l2) / (2.0 * l1 * d_clamped),
        -1.0,
        1.0,
    )
    cos_beta = _clamp(
        (l1 * l1 + l2 * l2 - d_clamped * d_clamped) / (2.0 * l1 * l2),
        -1.0,
        1.0,
    )
    alpha = math.acos(cos_alpha)
    beta = math.acos(cos_beta)

    s = 1.0 if float(bend_sign) >= 0.0 else -1.0
    hip_rad = base_angle - s * alpha
    knee_rad = s * (math.pi - beta)

    hip_deg = math.degrees(hip_rad)
    knee_deg = math.degrees(knee_rad)
    if not (math.isfinite(hip_deg) and math.isfinite(knee_deg)):
        return 0.0, 0.0
    return hip_deg, knee_deg


def forward_kinematics_two_bone(
    hip_pos: Sequence[float],
    hip_pitch_deg: float,
    knee_pitch_deg: float,
    upper_len: float,
    lower_len: float,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Compute world (knee_xyz, foot_xyz) from hip_pos and 2-bone pitch angles in degrees."""
    if len(hip_pos) == 2:
        hx, hy, hz = 0.0, float(hip_pos[1]), float(hip_pos[0])
    else:
        hx, hy, hz = float(hip_pos[0]), float(hip_pos[1]), float(hip_pos[2])
    a1 = math.radians(float(hip_pitch_deg))
    a12 = math.radians(float(hip_pitch_deg) + float(knee_pitch_deg))
    l1 = max(1e-5, abs(float(upper_len)))
    l2 = max(1e-5, abs(float(lower_len)))

    knee = (
        hx,
        hy - l1 * math.cos(a1),
        hz + l1 * math.sin(a1),
    )
    foot = (
        hx,
        knee[1] - l2 * math.cos(a12),
        knee[2] + l2 * math.sin(a12),
    )
    return knee, foot


def solve_three_bone_ik(
    hip_pos: Sequence[float],
    target_pos: Sequence[float],
    upper_len: float,
    mid_len: float,
    lower_len: float,
    bend_sign: float = 1.0,
    paw_pitch_deg: float = 0.0,
) -> Tuple[float, float, float]:
    """Analytical 3-bone limb IK returning (hip_pitch_deg, knee_pitch_deg, ankle_pitch_deg).

    Positions the ankle joint above target_pos using the desired terminal paw orientation,
    then solves upper + mid segments with exact 2-bone IK so the distal tip reaches target_pos.
    """
    l3 = max(0.0, float(lower_len))
    paw_rad = math.radians(float(paw_pitch_deg))
    if len(hip_pos) == 2 and len(target_pos) == 2:
        ankle_target: Sequence[float] = (
            float(target_pos[0]) - l3 * math.sin(paw_rad),
            float(target_pos[1]) + l3 * math.cos(paw_rad),
        )
    else:
        ankle_target = (
            float(target_pos[0]),
            float(target_pos[1]) + l3 * math.cos(paw_rad),
            float(target_pos[2]) - l3 * math.sin(paw_rad),
        )
    hip_deg, knee_deg = solve_two_bone_ik(
        hip_pos, ankle_target, upper_len, mid_len, bend_sign=bend_sign
    )
    ankle_deg = float(paw_pitch_deg) - (hip_deg + knee_deg)
    return hip_deg, knee_deg, ankle_deg


def _normalize_leg_chain_spec(
    role: str,
    spec: Union[Mapping[str, Any], Sequence[str]],
    default_hip_height: float = 10.0,
    default_upper_len: float = 5.5,
    default_lower_len: float = 5.5,
) -> Dict[str, Any]:
    role_low = str(role).lower()
    is_hind = any(tok in role_low for tok in ("back", "hind", "rear", "bl", "br"))
    is_left = any(tok in role_low for tok in ("left", "_l", "fl", "bl"))
    default_bend = -1.0 if is_hind else 1.0

    if isinstance(spec, Mapping):
        thigh = str(spec.get("thigh") or spec.get("upper") or "")
        shin = str(spec.get("shin") or spec.get("lower") or "")
        paw = str(spec.get("paw") or spec.get("foot") or spec.get("ankle") or "")
        if not thigh and "bones" in spec and isinstance(spec["bones"], (list, tuple)):
            b = list(spec["bones"])
            thigh = str(b[0]) if len(b) >= 1 else ""
            shin = str(b[1]) if len(b) >= 2 else ""
            paw = str(b[2]) if len(b) >= 3 else ""
        hip_pos = tuple(float(v) for v in spec.get("hip_pos", (0.0, default_hip_height, 0.0)))
        upper_len = float(spec.get("upper_len", default_upper_len))
        lower_len = float(spec.get("lower_len", default_lower_len))
        bend_sign = float(spec.get("bend_sign", default_bend))
        foot_z = float(spec.get("foot_z", hip_pos[2] if len(hip_pos) >= 3 else 0.0))
        parent_is_pelvis = bool(spec.get("parent_is_pelvis", False))
        return {
            "role": role_low,
            "thigh": thigh,
            "shin": shin,
            "paw": paw,
            "hip_pos": hip_pos,
            "upper_len": upper_len,
            "lower_len": lower_len,
            "bend_sign": bend_sign,
            "foot_z": foot_z,
            "is_hind": is_hind,
            "is_left": is_left,
            "parent_is_pelvis": parent_is_pelvis,
        }

    bones = [str(b) for b in spec]
    thigh = bones[0] if len(bones) >= 1 else ""
    shin = bones[1] if len(bones) >= 2 else ""
    paw = bones[2] if len(bones) >= 3 else ""
    return {
        "role": role_low,
        "thigh": thigh,
        "shin": shin,
        "paw": paw,
        "hip_pos": (0.0, default_hip_height, 0.0),
        "upper_len": default_upper_len,
        "lower_len": default_lower_len,
        "bend_sign": default_bend,
        "foot_z": 0.0,
        "is_hind": is_hind,
        "is_left": is_left,
        "parent_is_pelvis": False,
    }


def _quadruped_phase_offset(role_low: str, gait: str) -> float:
    is_hind = any(tok in role_low for tok in ("back", "hind", "rear", "bl", "br"))
    is_right = any(tok in role_low for tok in ("right", "_r", "fr", "br"))
    if gait == "gallop":
        if is_hind and not is_right:
            return 0.00
        if is_hind and is_right:
            return 0.14
        if not is_hind and not is_right:
            return 0.50
        return 0.64
    if gait == "pounce":
        return 0.0 if is_hind else 0.04
    # Default diagonal trot: FL + BR together, FR + BL offset by 0.5
    if (not is_hind and not is_right) or (is_hind and is_right):
        return 0.0
    return 0.50


def generate_quadruped_gait_tracks(
    leg_chains: Mapping[str, Union[Mapping[str, Any], Sequence[str]]],
    duration: float = 1.2,
    stride_len: float = 4.5,
    lift_height: float = 3.2,
    gait: str = "trot",
    samples: int = 13,
    pelvis_bone: Optional[str] = "body",
    ground_y: float = 0.0,
    interpolation: str = "catmullrom",
    anim_name: str = "walk",
) -> Dict[str, List[Dict[str, Any]]]:
    """Generate IK foot-planted quadruped gait keyframes for trot, gallop, or pounce.

    Produces hip/knee/paw rotation tracks with zero ground penetration (target_y >= ground_y)
    plus counter-balanced pelvis bob/pitch/roll tracks when pelvis_bone is provided.
    """
    dur = max(0.2, float(duration))
    n = max(5, int(samples))
    gait_mode = str(gait).lower().strip()
    if gait_mode not in ("trot", "gallop", "pounce"):
        gait_mode = "trot"

    tracks: Dict[str, List[Dict[str, Any]]] = {}
    parsed_legs = [
        _normalize_leg_chain_spec(role, spec) for role, spec in leg_chains.items()
    ]

    pelvis_dy_samples: List[float] = []
    pelvis_dz_samples: List[float] = []
    pelvis_rot_samples: List[Tuple[float, float, float]] = []

    for s_i in range(n):
        u = s_i / float(n - 1)
        if gait_mode == "trot":
            p_dy = 0.45 * math.cos(4.0 * math.pi * u) + 0.45
            p_dz = 0.35 * math.sin(4.0 * math.pi * u)
            p_pitch = 3.5 * math.sin(4.0 * math.pi * u)
            p_yaw = 4.0 * math.sin(2.0 * math.pi * u)
            p_roll = 3.0 * math.cos(2.0 * math.pi * u)
        elif gait_mode == "gallop":
            p_dy = 1.15 * math.sin(2.0 * math.pi * u - 0.4) + 1.15
            p_dz = -1.1 * math.cos(2.0 * math.pi * u)
            p_pitch = 13.0 * math.sin(2.0 * math.pi * u + 0.35)
            p_yaw = 2.5 * math.sin(2.0 * math.pi * u)
            p_roll = 3.5 * math.sin(2.0 * math.pi * u - 0.5)
        else:
            # Pounce: deep anticipation crouch -> explosive leap -> cushioned landing -> settle
            if u <= 0.30:
                q = u / 0.30
                ease = 0.5 - 0.5 * math.cos(math.pi * q)
                p_dy = -1.6 * ease
                p_dz = 2.2 * ease
                p_pitch = -14.0 * ease
            elif u <= 0.58:
                q = (u - 0.30) / 0.28
                arc = math.sin(math.pi * q)
                p_dy = -1.6 * (1.0 - q) + 4.8 * arc
                p_dz = 2.2 * (1.0 - q) - 3.6 * q
                p_pitch = -14.0 * (1.0 - q) + 18.0 * math.sin(math.pi * (q - 0.25))
            elif u <= 0.78:
                q = (u - 0.58) / 0.20
                dip = math.sin(math.pi * q)
                p_dy = -1.1 * dip
                p_dz = -3.6 * (1.0 - q) - 0.4 * q
                p_pitch = 11.0 * dip
            else:
                q = (u - 0.78) / 0.22
                ease = 0.5 - 0.5 * math.cos(math.pi * q)
                p_dy = 0.0
                p_dz = -0.4 * (1.0 - ease)
                p_pitch = 0.0
            p_yaw = 3.0 * math.sin(2.0 * math.pi * u)
            p_roll = 2.0 * math.sin(4.0 * math.pi * u)

        pelvis_dy_samples.append(p_dy)
        pelvis_dz_samples.append(p_dz)
        pelvis_rot_samples.append((p_pitch, p_yaw, p_roll))

    if pelvis_bone:
        p_kfs: List[Dict[str, Any]] = []
        for s_i in range(n):
            t_sec = (s_i / float(n - 1)) * dur
            p_kfs.append(
                make_keyframe(
                    "position",
                    t_sec,
                    (0.0, pelvis_dy_samples[s_i], pelvis_dz_samples[s_i]),
                    interpolation=interpolation,
                    uuid_seed=f"{anim_name}:{pelvis_bone}:pos:{s_i}",
                )
            )
            p_kfs.append(
                make_keyframe(
                    "rotation",
                    t_sec,
                    pelvis_rot_samples[s_i],
                    interpolation=interpolation,
                    uuid_seed=f"{anim_name}:{pelvis_bone}:rot:{s_i}",
                )
            )
        tracks[str(pelvis_bone)] = p_kfs

    eff_stride = float(stride_len) * (1.22 if gait_mode == "gallop" else 1.0)
    eff_lift = max(0.4, float(lift_height))
    stance_frac = 0.56 if gait_mode == "trot" else 0.44

    for leg in parsed_legs:
        thigh_name = leg["thigh"]
        shin_name = leg["shin"]
        paw_name = leg["paw"]
        hx, hy, hz = leg["hip_pos"]
        l1 = leg["upper_len"]
        l2 = leg["lower_len"]
        max_len = l1 + l2
        # Keep hip height slightly below full extension so stance knees flex cleanly without snapping
        base_hip_y = min(hy, ground_y + max_len * 0.94)
        bend = leg["bend_sign"]
        phase_off = _quadruped_phase_offset(leg["role"], gait_mode)
        is_hind = leg["is_hind"]

        thigh_kfs: List[Dict[str, Any]] = []
        shin_kfs: List[Dict[str, Any]] = []
        paw_kfs: List[Dict[str, Any]] = []

        for s_i in range(n):
            u = s_i / float(n - 1)
            t_sec = u * dur
            p_dy = pelvis_dy_samples[s_i]
            curr_hip = (hx, max(ground_y + abs(l1 - l2) + 0.5, base_hip_y + p_dy), hz)

            if gait_mode == "pounce":
                if u <= 0.30:
                    # Planted crouch coil
                    q = u / 0.30
                    ease = 0.5 - 0.5 * math.cos(math.pi * q)
                    foot_z = hz + (1.2 if is_hind else -0.8) * ease
                    foot_y = ground_y
                    paw_trail = 0.0
                elif u <= 0.58:
                    # Mid-air pounce extension
                    q = (u - 0.30) / 0.28
                    arc = math.sin(math.pi * q)
                    foot_z = hz + ((2.8 * arc) if is_hind else (-3.2 * arc))
                    foot_y = ground_y + eff_lift * 1.15 * arc
                    paw_trail = 22.0 * arc if is_hind else -18.0 * arc
                elif u <= 0.78:
                    # Planted cushioned landing
                    q = (u - 0.58) / 0.20
                    foot_z = hz + (-1.0 * (1.0 - q) if not is_hind else 0.8 * (1.0 - q))
                    foot_y = ground_y
                    paw_trail = 0.0
                else:
                    foot_z = hz
                    foot_y = ground_y
                    paw_trail = 0.0
            else:
                phi = (u + phase_off) % 1.0
                if phi <= stance_frac:
                    # Stance phase: foot stays strictly planted on ground_y while sweeping aft
                    s_u = phi / stance_frac
                    foot_z = hz + (-0.5 + s_u) * eff_stride
                    foot_y = ground_y
                    paw_trail = 0.0
                else:
                    # Swing phase: cycloid lift and forward reach with toe lag
                    w_u = (phi - stance_frac) / (1.0 - stance_frac)
                    foot_z = hz + (0.5 - 0.5 * (1.0 - math.cos(math.pi * w_u))) * eff_stride
                    foot_y = ground_y + eff_lift * math.sin(math.pi * w_u)
                    paw_trail = 20.0 * math.sin(math.pi * w_u) - 10.0 * math.sin(2.0 * math.pi * w_u)

            hip_deg, knee_deg = solve_two_bone_ik(
                curr_hip, (hx, foot_y, foot_z), l1, l2, bend_sign=bend
            )
            paw_deg = -(hip_deg + knee_deg) + paw_trail

            if thigh_name:
                thigh_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (hip_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{thigh_name}:rot:{s_i}",
                    )
                )
            if shin_name:
                shin_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (knee_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{shin_name}:rot:{s_i}",
                    )
                )
            if paw_name:
                paw_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (paw_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{paw_name}:rot:{s_i}",
                    )
                )

        if thigh_name and thigh_kfs:
            tracks[thigh_name] = thigh_kfs
        if shin_name and shin_kfs:
            tracks[shin_name] = shin_kfs
        if paw_name and paw_kfs:
            tracks[paw_name] = paw_kfs

    return tracks


def generate_biped_stance_ik_tracks(
    pelvis_y_curve: Sequence[Union[float, Sequence[float]]],
    leg_chains: Mapping[str, Union[Mapping[str, Any], Sequence[str]]],
    hip_height: float,
    upper_len: float,
    lower_len: float,
    duration: float = 1.8,
    stride_z_curve: Optional[Sequence[float]] = None,
    ground_y: float = 0.0,
    bend_sign: float = 1.0,
    interpolation: str = "catmullrom",
    anim_name: str = "stance",
) -> Dict[str, List[Dict[str, Any]]]:
    """Solve knee and ankle flexion via 2-bone IK so biped feet remain locked on ground_y.

    pelvis_y_curve may be a sequence of scalar pelvis vertical offsets (evenly spaced over
    [0, duration]) or a sequence of (time_sec, dy) / (time_sec, dy, dz) tuples.
    """
    if not pelvis_y_curve:
        return {}
    dur = max(0.1, float(duration))
    n = len(pelvis_y_curve)

    samples: List[Tuple[float, float, float]] = []
    for i, entry in enumerate(pelvis_y_curve):
        if isinstance(entry, (tuple, list)):
            t_sec = float(entry[0])
            dy = float(entry[1]) if len(entry) >= 2 else 0.0
            dz = float(entry[2]) if len(entry) >= 3 else 0.0
        else:
            t_sec = (i / float(max(1, n - 1))) * dur if n > 1 else 0.0
            dy = float(entry)
            dz = float(stride_z_curve[i]) if (stride_z_curve is not None and i < len(stride_z_curve)) else 0.0
        samples.append((t_sec, dy, dz))

    tracks: Dict[str, List[Dict[str, Any]]] = {}
    parsed_legs = [
        _normalize_leg_chain_spec(
            role,
            spec,
            default_hip_height=float(hip_height),
            default_upper_len=float(upper_len),
            default_lower_len=float(lower_len),
        )
        for role, spec in leg_chains.items()
    ]

    for leg in parsed_legs:
        thigh_name = leg["thigh"]
        shin_name = leg["shin"]
        paw_name = leg["paw"]
        l1 = float(leg["upper_len"])
        l2 = float(leg["lower_len"])
        hx = float(leg["hip_pos"][0])
        hz = float(leg["hip_pos"][2]) if len(leg["hip_pos"]) >= 3 else 0.0
        foot_z_base = float(leg["foot_z"])
        # Slight asymmetric stance offsets keep left/right knees organic during lunges
        stance_z_bias = -0.6 if leg["is_left"] else 0.6

        thigh_kfs: List[Dict[str, Any]] = []
        shin_kfs: List[Dict[str, Any]] = []
        paw_kfs: List[Dict[str, Any]] = []

        for s_i, (t_sec, dy, dz) in enumerate(samples):
            curr_hip_y = float(hip_height) + dy
            curr_hip = (hx, curr_hip_y, hz + dz)
            target_foot = (hx, float(ground_y), foot_z_base + stance_z_bias)
            hip_deg, knee_deg = solve_two_bone_ik(
                curr_hip, target_foot, l1, l2, bend_sign=bend_sign
            )
            ankle_deg = -(hip_deg + knee_deg)

            if thigh_name:
                thigh_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (hip_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{thigh_name}:ik_rot:{s_i}",
                    )
                )
            if shin_name:
                shin_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (knee_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{shin_name}:ik_rot:{s_i}",
                    )
                )
            if paw_name:
                paw_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (ankle_deg, 0.0, 0.0),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{paw_name}:ik_rot:{s_i}",
                    )
                )

        if thigh_name and thigh_kfs:
            tracks[thigh_name] = thigh_kfs
        if shin_name and shin_kfs:
            tracks[shin_name] = shin_kfs
        if paw_name and paw_kfs:
            tracks[paw_name] = paw_kfs

    return tracks


# ---------------------------------------------------------------------------
# 3. Traveling-Wave and Damped-Spring Secondary Motion Solvers
# ---------------------------------------------------------------------------


def generate_traveling_wave_chain(
    bone_names: Sequence[str],
    duration: float = 2.0,
    freq_cycles: float = 1.0,
    base_amp_deg: float = 12.0,
    tip_amp_deg: float = 26.0,
    phase_lag_deg: float = 40.0,
    axis: str = "y",
    secondary_axis: Optional[str] = "x",
    secondary_scale: float = 0.35,
    samples: int = 13,
    interpolation: str = "catmullrom",
    initial_phase_deg: float = 0.0,
    anim_name: str = "wave",
) -> Dict[str, List[Dict[str, Any]]]:
    """Generate progressive whip-amplified traveling-wave keyframes along a bone chain.

    Segment k lags behind segment k-1 by phase_lag_deg (typically 32-48 deg) so parent->child
    motion exhibits genuine follow-through and overlapping action.
    """
    names = [str(b) for b in bone_names if str(b).strip()]
    if not names:
        return {}
    dur = max(0.1, float(duration))
    n = max(5, int(samples))
    ax_map = {"x": 0, "y": 1, "z": 2}
    p_idx = ax_map.get(str(axis).lower(), 1)
    s_idx = ax_map.get(str(secondary_axis).lower(), -1) if secondary_axis else -1

    tracks: Dict[str, List[Dict[str, Any]]] = {}
    count = len(names)
    for seg_idx, b_name in enumerate(names):
        frac = seg_idx / float(max(1, count - 1)) if count > 1 else 0.0
        amp = float(base_amp_deg) + (float(tip_amp_deg) - float(base_amp_deg)) * (frac ** 1.15)
        phase_k_deg = float(initial_phase_deg) - seg_idx * float(phase_lag_deg)

        kfs: List[Dict[str, Any]] = []
        for s_i in range(n):
            u = s_i / float(n - 1)
            t_sec = u * dur
            theta = math.radians(360.0 * float(freq_cycles) * u + phase_k_deg)
            vec = [0.0, 0.0, 0.0]
            vec[p_idx] = amp * math.sin(theta)
            if s_idx >= 0 and s_idx != p_idx and abs(float(secondary_scale)) > 1e-6:
                vec[s_idx] = amp * float(secondary_scale) * math.cos(theta - math.radians(24.0))
            kfs.append(
                make_keyframe(
                    "rotation",
                    t_sec,
                    vec,
                    interpolation=interpolation,
                    uuid_seed=f"{anim_name}:{b_name}:wave:{s_i}",
                )
            )
        tracks[b_name] = kfs
    return tracks


def simulate_damped_spring_chain(
    driver_keyframes: Sequence[Mapping[str, Any]],
    bone_names: Sequence[str],
    duration: float = 1.8,
    stiffness: float = 48.0,
    damping: float = 7.4,
    gain: float = 1.08,
    samples: int = 13,
    interpolation: str = "catmullrom",
    anim_name: str = "spring",
) -> Dict[str, List[Dict[str, Any]]]:
    """Integrate a cascade of second-order damped springs driven by a parent rotation track."""
    names = [str(b) for b in bone_names if str(b).strip()]
    if not names or not driver_keyframes:
        return {}
    dur = max(0.1, float(duration))
    out_n = max(5, int(samples))

    kf_samples: List[obr.KeyframeSample] = []
    for kf in driver_keyframes:
        if str(kf.get("channel") or "rotation").lower() != "rotation":
            continue
        v = _kf_vec3(kf, float(kf.get("time") or 0.0))
        t_v = float(kf.get("time") or 0.0)
        tup = (float(v[0]), float(v[1]), float(v[2]))
        kf_samples.append(
            obr.KeyframeSample(
                time=t_v,
                pre=tup,
                post=tup,
                interpolation=str(kf.get("interpolation") or "catmullrom").lower(),
            )
        )
    kf_samples.sort(key=lambda s: s.time)
    if not kf_samples:
        return {}

    sim_steps = max(72, out_n * 8)
    dt = dur / float(sim_steps - 1)
    zero_v = np.zeros(3, dtype=np.float64)
    driver_curve = np.zeros((sim_steps, 3), dtype=np.float64)
    for i in range(sim_steps):
        t = i * dt
        driver_curve[i] = obr._eval_channel(kf_samples, t, dur, False, zero_v)

    tracks: Dict[str, List[Dict[str, Any]]] = {}
    prev_curve = driver_curve
    k_stiff = max(4.0, float(stiffness))
    c_damp = max(1.0, float(damping))

    for seg_idx, b_name in enumerate(names):
        seg_stiff = k_stiff * (0.86 ** seg_idx)
        seg_damp = c_damp * (0.92 ** seg_idx)
        pos = prev_curve[0].copy()
        vel = np.zeros(3, dtype=np.float64)
        curr_curve = np.zeros((sim_steps, 3), dtype=np.float64)
        for i in range(sim_steps):
            target = prev_curve[i] * float(gain)
            acc = seg_stiff * (target - pos) - seg_damp * vel
            vel = vel + acc * dt
            pos = pos + vel * dt
            curr_curve[i] = pos
        prev_curve = curr_curve

        kfs: List[Dict[str, Any]] = []
        for s_i in range(out_n):
            u = s_i / float(out_n - 1)
            t_sec = u * dur
            idx = int(round(u * (sim_steps - 1)))
            vec = curr_curve[idx]
            kfs.append(
                make_keyframe(
                    "rotation",
                    t_sec,
                    (float(vec[0]), float(vec[1]), float(vec[2])),
                    interpolation=interpolation,
                    uuid_seed=f"{anim_name}:{b_name}:spring:{s_i}",
                )
            )
        tracks[b_name] = kfs

    return tracks


def generate_wing_flap_chain(
    side_chains: Union[Mapping[str, Sequence[str]], Sequence[Sequence[str]]],
    duration: float = 1.6,
    flap_amp_deg: float = 44.0,
    fold_lag_deg: float = 42.0,
    samples: int = 13,
    interpolation: str = "catmullrom",
    sweep_amp_deg: float = 14.0,
    anim_name: str = "flap",
) -> Dict[str, List[Dict[str, Any]]]:
    """Generate aerodynamic bird/dragon/seraph wing flap keyframes with upstroke fold lag.

    Inner wing drives the primary downstroke while mid and outer feather bones lag by
    fold_lag_deg and tuck inward during the upstroke recovery phase.
    """
    dur = max(0.2, float(duration))
    n = max(5, int(samples))
    pairs: List[Tuple[float, List[str]]] = []

    if isinstance(side_chains, Mapping):
        for side_key, bones in side_chains.items():
            low = str(side_key).lower()
            sign = -1.0 if ("right" in low or low == "r" or low.endswith("_r")) else 1.0
            pairs.append((sign, [str(b) for b in bones if str(b).strip()]))
    else:
        for idx, bones in enumerate(side_chains):
            sign = 1.0 if idx % 2 == 0 else -1.0
            pairs.append((sign, [str(b) for b in bones if str(b).strip()]))

    tracks: Dict[str, List[Dict[str, Any]]] = {}
    for sign, chain in pairs:
        seg_count = len(chain)
        for seg_idx, b_name in enumerate(chain):
            frac = seg_idx / float(max(1, seg_count - 1)) if seg_count > 1 else 0.0
            # Inner segment carries primary lift amplitude; outer segments whip + fold on upstroke
            seg_amp = float(flap_amp_deg) * (1.0 - 0.14 * frac)
            lag_deg = seg_idx * float(fold_lag_deg)

            kfs: List[Dict[str, Any]] = []
            for s_i in range(n):
                u = s_i / float(n - 1)
                t_sec = u * dur
                phase = math.radians(360.0 * u - lag_deg)
                # Asymmetric downstroke punch (harmonic distortion mimics power stroke vs recovery)
                wave = math.sin(phase) + 0.18 * math.sin(2.0 * phase - 0.35)
                # Upstroke fold: when wing rises (cos(phase) < 0), mid/outer segments tuck inward
                upstroke = max(0.0, -math.cos(phase))
                fold_inward = (16.0 * frac + 6.0 * (frac ** 2)) * upstroke

                rot_z = sign * (seg_amp * wave - fold_inward)
                rot_y = sign * (float(sweep_amp_deg) * (0.5 + 0.6 * frac) * math.cos(phase))
                rot_x = (10.0 + 12.0 * frac) * math.cos(phase - 0.3)

                kfs.append(
                    make_keyframe(
                        "rotation",
                        t_sec,
                        (rot_x, rot_y, rot_z),
                        interpolation=interpolation,
                        uuid_seed=f"{anim_name}:{b_name}:wing:{s_i}",
                    )
                )
            tracks[b_name] = kfs

    return tracks


# ---------------------------------------------------------------------------
# 4. Disney Combat Strike and VFX Pulse Keyframe Generators
# ---------------------------------------------------------------------------


def generate_combat_arc_keyframes(
    duration: float = 1.8,
    anticipation_frac: float = 0.22,
    strike_frac: float = 0.14,
    hitstop_frac: float = 0.12,
    start_rot: Sequence[float] = (0.0, 0.0, 0.0),
    windup_rot: Sequence[float] = (-42.0, -24.0, 14.0),
    strike_rot: Sequence[float] = (68.0, 28.0, -18.0),
    overshoot_deg: float = 10.0,
    settle_rot: Sequence[float] = (0.0, 0.0, 0.0),
    channel: str = "rotation",
    interpolation: str = "catmullrom",
    bone_name: str = "weapon",
    anim_name: str = "attack",
) -> List[Dict[str, Any]]:
    """Build anticipation -> explosive strike -> hitstop overshoot -> damped settle keyframes."""
    dur = max(0.2, float(duration))
    a_frac = _clamp(float(anticipation_frac), 0.08, 0.45)
    s_frac = _clamp(float(strike_frac), 0.05, 0.28)
    h_frac = _clamp(float(hitstop_frac), 0.04, 0.25)
    hold_frac = min(0.06, max(0.02, 0.85 - (a_frac + s_frac + h_frac)))
    if a_frac + hold_frac + s_frac + h_frac > 0.88:
        scale_t = 0.88 / (a_frac + hold_frac + s_frac + h_frac)
        a_frac *= scale_t
        hold_frac *= scale_t
        s_frac *= scale_t
        h_frac *= scale_t

    v_start = np.array(start_rot[:3], dtype=np.float64)
    v_wind = np.array(windup_rot[:3], dtype=np.float64)
    v_strike = np.array(strike_rot[:3], dtype=np.float64)
    v_settle = np.array(settle_rot[:3], dtype=np.float64)

    delta = v_strike - v_wind
    norm = float(np.linalg.norm(delta))
    dir_v = (delta / norm) if norm > 1e-6 else np.array([1.0, 0.0, 0.0], dtype=np.float64)

    v_pre_coil = v_start + (v_wind - v_start) * 0.38
    v_coil_hold = v_wind - dir_v * min(4.0, float(overshoot_deg) * 0.35)
    v_over = v_strike + dir_v * float(overshoot_deg)
    v_rebound = v_strike - dir_v * (float(overshoot_deg) * 0.32)
    v_settle_mid = v_strike + (v_settle - v_strike) * 0.72

    t0 = 0.0
    t_pre = a_frac * 0.55 * dur
    t_coil = a_frac * dur
    t_hold = (a_frac + hold_frac) * dur
    t_strike = (a_frac + hold_frac + s_frac) * dur
    t_over = (a_frac + hold_frac + s_frac + h_frac * 0.42) * dur
    t_rebound = (a_frac + hold_frac + s_frac + h_frac) * dur
    t_settle_mid = t_rebound + (dur - t_rebound) * 0.52
    t_end = dur

    schedule = [
        (t0, v_start),
        (t_pre, v_pre_coil),
        (t_coil, v_wind),
        (t_hold, v_coil_hold),
        (t_strike, v_strike),
        (t_over, v_over),
        (t_rebound, v_rebound),
        (t_settle_mid, v_settle_mid),
        (t_end, v_settle),
    ]
    return [
        make_keyframe(
            channel,
            t_val,
            (float(vec[0]), float(vec[1]), float(vec[2])),
            interpolation=interpolation,
            uuid_seed=f"{anim_name}:{bone_name}:{channel}:combat:{idx}",
        )
        for idx, (t_val, vec) in enumerate(schedule)
    ]


def generate_vfx_pulse_keyframes(
    t_on: float,
    t_peak: float,
    t_off: float,
    peak_scale: float = 1.22,
    duration: Optional[float] = None,
    interpolation: str = "catmullrom",
    bone_name: str = "vfx",
    anim_name: str = "attack",
) -> List[Dict[str, Any]]:
    """Generate scale pulse keyframes (0 -> 1 -> peak_scale -> 0) for combat slash/aura VFX."""
    on_t = max(0.0, float(t_on))
    pk_t = max(on_t + 0.04, float(t_peak))
    off_t = max(pk_t + 0.04, float(t_off))
    dur = max(off_t, float(duration)) if duration is not None else off_t
    pk = max(0.1, float(peak_scale))

    t_unit = on_t + 0.35 * (pk_t - on_t)
    kfs: List[Dict[str, Any]] = []
    if on_t > 1e-4:
        kfs.append(
            make_keyframe(
                "scale",
                0.0,
                (0.0, 0.0, 0.0),
                interpolation="linear",
                uuid_seed=f"{anim_name}:{bone_name}:vfx:0",
            )
        )
    kfs.extend(
        [
            make_keyframe(
                "scale",
                on_t,
                (0.0, 0.0, 0.0),
                interpolation="linear",
                uuid_seed=f"{anim_name}:{bone_name}:vfx:1",
            ),
            make_keyframe(
                "scale",
                t_unit,
                (1.0, 1.0, 1.0),
                interpolation=interpolation,
                uuid_seed=f"{anim_name}:{bone_name}:vfx:2",
            ),
            make_keyframe(
                "scale",
                pk_t,
                (pk, pk, pk),
                interpolation=interpolation,
                uuid_seed=f"{anim_name}:{bone_name}:vfx:3",
            ),
            make_keyframe(
                "scale",
                off_t,
                (0.0, 0.0, 0.0),
                interpolation="linear",
                uuid_seed=f"{anim_name}:{bone_name}:vfx:4",
            ),
        ]
    )
    if dur > off_t + 1e-4:
        kfs.append(
            make_keyframe(
                "scale",
                dur,
                (0.0, 0.0, 0.0),
                interpolation="linear",
                uuid_seed=f"{anim_name}:{bone_name}:vfx:5",
            )
        )
    return kfs


def compute_curve_velocity_metrics(
    keyframes: Sequence[Mapping[str, Any]],
    duration: float = 1.8,
    samples: int = 36,
    is_loop: bool = False,
) -> Dict[str, float]:
    """Evaluate sampled speed crest factor (peak_vel / mean_vel) and excess kurtosis."""
    dur = max(1e-4, float(duration))
    n = max(12, int(samples))
    kf_samples: List[obr.KeyframeSample] = []
    for kf in keyframes:
        t_v = float(kf.get("time") or 0.0)
        v = _kf_vec3(kf, t_v)
        tup = (float(v[0]), float(v[1]), float(v[2]))
        kf_samples.append(
            obr.KeyframeSample(
                time=t_v,
                pre=tup,
                post=tup,
                interpolation=str(kf.get("interpolation") or "catmullrom").lower(),
            )
        )
    kf_samples.sort(key=lambda s: s.time)
    if len(kf_samples) < 2:
        return {"peak_vel": 0.0, "mean_vel": 0.0, "crest_factor": 1.0, "vel_kurtosis": 0.0}

    zero_v = np.zeros(3, dtype=np.float64)
    vals = np.zeros((n, 3), dtype=np.float64)
    for i in range(n):
        t = (i / float(n - 1)) * dur
        vals[i] = obr._eval_channel(kf_samples, t, dur, is_loop, zero_v)
    speeds = np.linalg.norm(np.diff(vals, axis=0), axis=1)
    mean_v = float(speeds.mean())
    peak_v = float(speeds.max()) if speeds.size > 0 else 0.0
    std_v = float(speeds.std())
    crest = (peak_v / mean_v) if mean_v > 1e-6 else 1.0
    kurt = float(np.mean(((speeds - mean_v) / std_v) ** 4) - 3.0) if std_v > 1e-6 else 0.0
    return {
        "peak_vel": round(peak_v, 4),
        "mean_vel": round(mean_v, 4),
        "crest_factor": round(crest, 4),
        "vel_kurtosis": round(kurt, 4),
    }


# ---------------------------------------------------------------------------
# 5. High-Level .bbmodel Physics Animation Rig Compiler
# ---------------------------------------------------------------------------


def _parse_bb_skeleton(bb_data: Mapping[str, Any]) -> Dict[str, Any]:
    """Extract bone hierarchy, origins, UUIDs, and cube Y bounds from a .bbmodel dict."""
    group_by_uuid: Dict[str, Dict[str, Any]] = {}
    for g in bb_data.get("groups") or []:
        if isinstance(g, dict) and g.get("uuid"):
            group_by_uuid[str(g["uuid"])] = g

    elem_by_uuid: Dict[str, Dict[str, Any]] = {}
    for el in bb_data.get("elements") or []:
        if isinstance(el, dict) and el.get("uuid"):
            elem_by_uuid[str(el["uuid"])] = el

    bones: Dict[str, Dict[str, Any]] = {}
    children_map: Dict[str, List[str]] = {}
    root_bones: List[str] = []

    def _walk(nodes: Sequence[Any], parent_name: Optional[str]) -> None:
        for item in nodes:
            if isinstance(item, str):
                if parent_name and item in elem_by_uuid:
                    el = elem_by_uuid[item]
                    f_y = float((el.get("from") or [0, 0, 0])[1])
                    t_y = float((el.get("to") or [0, 0, 0])[1])
                    bones[parent_name]["min_y"] = min(bones[parent_name]["min_y"], f_y, t_y)
                    bones[parent_name]["max_y"] = max(bones[parent_name]["max_y"], f_y, t_y)
                continue
            if not isinstance(item, dict):
                continue
            uid = str(item.get("uuid") or "")
            merged = dict(group_by_uuid.get(uid, {}))
            merged.update(item)
            name = str(merged.get("name") or uid or "bone")
            if obr._should_skip_bone(name):
                continue
            if merged.get("visibility", True) is False:
                continue
            orig = merged.get("origin") or [0.0, 0.0, 0.0]
            rot = merged.get("rotation") or [0.0, 0.0, 0.0]
            bones[name] = {
                "name": name,
                "uuid": uid or _det_uuid(f"bone:{name}"),
                "parent": parent_name,
                "origin": (float(orig[0]), float(orig[1]), float(orig[2])),
                "rotation": (float(rot[0]), float(rot[1]), float(rot[2])),
                "min_y": 1e9,
                "max_y": -1e9,
            }
            if parent_name is None:
                root_bones.append(name)
            else:
                children_map.setdefault(parent_name, []).append(name)
            _walk(merged.get("children") or [], name)

    _walk(bb_data.get("outliner") or [], None)
    return {
        "bones": bones,
        "children_map": children_map,
        "root_bones": root_bones,
    }


def _extract_linear_chain(
    start_bone: str, children_map: Mapping[str, List[str]], visited: set[str]
) -> List[str]:
    """Trace a parent->child linear chain starting at start_bone."""
    chain = [start_bone]
    visited.add(start_bone)
    curr = start_bone
    while True:
        kids = [c for c in children_map.get(curr, []) if c not in visited]
        if not kids:
            break
        nxt = kids[0]
        chain.append(nxt)
        visited.add(nxt)
        curr = nxt
    return chain


def _is_descendant_of(
    bone_name: str, ancestor_name: Optional[str], bones: Mapping[str, Mapping[str, Any]]
) -> bool:
    if not ancestor_name:
        return False
    curr = bones.get(bone_name, {}).get("parent")
    while curr:
        if curr == ancestor_name:
            return True
        curr = bones.get(curr, {}).get("parent")
    return False


def _pick_pelvis_bone(bones: Mapping[str, Mapping[str, Any]]) -> Optional[str]:
    pelvis_tokens = ("pelvis", "body", "torso", "hips", "hip", "chest", "core", "hull", "base", "root")
    for tok in pelvis_tokens:
        for b_name in bones:
            if b_name.lower() == tok:
                return b_name
    for tok in pelvis_tokens:
        for b_name in bones:
            if tok in b_name.lower():
                return b_name
    return next(iter(bones.keys()), None)


def _collect_subtree_depths(
    root_bone: str, children_map: Mapping[str, List[str]]
) -> List[Tuple[str, int]]:
    """Breadth-first traversal returning (bone_name, depth_from_root) for an entire branch."""
    out: List[Tuple[str, int]] = []
    queue: List[Tuple[str, int]] = [(root_bone, 0)]
    seen: set[str] = {root_bone}
    while queue:
        curr, depth = queue.pop(0)
        out.append((curr, depth))
        for child in children_map.get(curr, []):
            if child not in seen:
                seen.add(child)
                queue.append((child, depth + 1))
    return out


def _eval_bone_track_vec(
    kfs: Sequence[Mapping[str, Any]], channel: str, t_sec: float, duration: float, is_loop: bool
) -> np.ndarray:
    """Evaluate a bone's keyframe list for a single channel at t_sec."""
    ch = channel.lower()
    default_v = np.ones(3, dtype=np.float64) if ch == "scale" else np.zeros(3, dtype=np.float64)
    samples: List[obr.KeyframeSample] = []
    for kf in kfs:
        if str(kf.get("channel") or "").lower() != ch:
            continue
        kt = float(kf.get("time") or 0.0)
        v = _kf_vec3(kf, kt)
        tup = (float(v[0]), float(v[1]), float(v[2]))
        samples.append(
            obr.KeyframeSample(
                time=kt,
                pre=tup,
                post=tup,
                interpolation=str(kf.get("interpolation") or "catmullrom").lower(),
            )
        )
    if not samples:
        return default_v
    samples.sort(key=lambda s: s.time)
    return obr._eval_channel(samples, t_sec, duration, is_loop, default_v)


def _compute_pelvis_point_displacement(
    pelvis_origin: Tuple[float, float, float],
    pelvis_pos: np.ndarray,
    pelvis_rot_deg: np.ndarray,
    child_point: Tuple[float, float, float],
) -> np.ndarray:
    """Exact world-space displacement of child_point under Blockbench pelvis TRS."""
    rot3 = obr.euler_zyx_matrix(
        -float(pelvis_rot_deg[0]), float(pelvis_rot_deg[1]), float(pelvis_rot_deg[2])
    )
    mat = obr._make_trs_around_origin(
        pelvis_origin,
        rot3,
        (1.0, 1.0, 1.0),
        (float(pelvis_pos[0]), float(pelvis_pos[1]), float(pelvis_pos[2])),
    )
    pt = np.array([child_point[0], child_point[1], child_point[2], 1.0], dtype=np.float64)
    moved = (mat @ pt)[:3]
    return moved - np.array(child_point, dtype=np.float64)


def _compile_single_physics_clip(
    skel: Mapping[str, Any],
    archetype: str,
    clip_name: str,
    duration: Optional[float] = None,
) -> Dict[str, Any]:
    """Compile one named Blockbench animation clip with IK, wave lag, and combat curves."""
    bones: Dict[str, Dict[str, Any]] = skel["bones"]
    children_map: Dict[str, List[str]] = skel["children_map"]
    clip_low = str(clip_name).lower().strip()
    is_idle = any(k in clip_low for k in ("idle", "wait", "stand"))
    is_walk = any(k in clip_low for k in ("walk", "run", "move", "trot", "gallop", "swim", "fly"))
    is_death = "death" in clip_low or "die" in clip_low
    is_attack = not (is_idle or is_walk or is_death)

    if duration is not None:
        dur = max(0.3, float(duration))
    elif is_idle:
        dur = 2.0
    elif is_walk:
        dur = 1.2
    elif is_death:
        dur = 1.5
    else:
        dur = 1.8

    loop_mode = "once" if (is_attack or is_death) else "loop"
    is_loop = loop_mode == "loop"
    pelvis = _pick_pelvis_bone(bones)
    pelvis_orig = bones[pelvis]["origin"] if pelvis else (0.0, 0.0, 0.0)
    grounded = archetype in omj.GROUNDED_ARCHETYPES
    is_quadruped = archetype in ("kitsune_fox", "quadruped_mount", "dragon")

    all_tracks: Dict[str, List[Dict[str, Any]]] = {}
    assigned: set[str] = set()

    # Classify branch roots by semantic role
    tail_roots: List[str] = []
    wing_l_roots: List[str] = []
    wing_r_roots: List[str] = []
    leg_roots: List[str] = []
    arm_roots: List[str] = []
    head_roots: List[str] = []
    cloth_roots: List[str] = []
    vfx_bones: List[str] = []

    for b_name, b_info in bones.items():
        low = b_name.lower()
        p_name = b_info.get("parent")
        p_low = str(p_name or "").lower()

        if any(tok in low for tok in ("vfx", "ef_", "fx_", "aura", "orbit", "slash", "flame", "fire", "glow", "spark", "halo", "rune", "orb")):
            vfx_bones.append(b_name)
            continue
        if b_name == pelvis or low == "root":
            continue

        if "tail" in low:
            if "tail" not in p_low:
                tail_roots.append(b_name)
        elif "wing" in low or "feather" in low:
            if "wing" not in p_low and "feather" not in p_low:
                if any(tok in low for tok in ("right", "_r", "r_")):
                    wing_r_roots.append(b_name)
                else:
                    wing_l_roots.append(b_name)
        elif any(tok in low for tok in ("leg", "thigh", "hind", "front_l", "front_r", "back_l", "back_r")):
            if not any(tok in p_low for tok in ("leg", "thigh", "shin", "knee", "hind")):
                leg_roots.append(b_name)
        elif any(tok in low for tok in ("arm", "shoulder", "weapon", "sword", "scythe", "blade", "staff", "axe")):
            if not any(tok in p_low for tok in ("arm", "shoulder", "forearm")):
                arm_roots.append(b_name)
        elif any(tok in low for tok in ("neck", "head", "snout", "jaw", "ear")):
            if not any(tok in p_low for tok in ("neck", "head")):
                head_roots.append(b_name)
        elif any(tok in low for tok in ("cape", "cloak", "banner", "ribbon", "fin", "spine", "scarf", "tassel", "tentacle", "lid")):
            if not any(tok in p_low for tok in ("cape", "cloak", "banner", "ribbon", "fin", "spine", "scarf", "tassel", "tentacle")):
                cloth_roots.append(b_name)

    # Pre-check whether grounded creature legs are children of pelvis
    child_legs = [lr for lr in leg_roots if _is_descendant_of(lr, pelvis, bones)]
    leg_z_span = max(
        (abs(bones[lr]["origin"][2] - pelvis_orig[2]) for lr in child_legs),
        default=0.0,
    )

    # 1. Pelvis / primary body track (leads all child chains at phase 0 deg)
    pelvis_samples = 13
    pelvis_dy_curve: List[Tuple[float, float, float]] = []
    pelvis_rot_kfs: List[Dict[str, Any]] = []
    pelvis_pos_kfs: List[Dict[str, Any]] = []

    if pelvis:
        assigned.add(pelvis)
        if is_idle:
            # Keep pitch gentle when legs are mounted far fore/aft under pelvis
            idle_pitch = 2.6 if leg_z_span < 5.0 else 1.8
            idle_bob = 0.45 if grounded else 0.95
            for s_i in range(pelvis_samples):
                u = s_i / float(pelvis_samples - 1)
                t_sec = u * dur
                th = 2.0 * math.pi * u
                dy = idle_bob * (0.5 - 0.5 * math.cos(th))
                dx = 0.30 * math.sin(th)
                dz = 0.22 * math.cos(th)
                rx = idle_pitch * math.sin(th)
                ry = 2.8 * math.cos(th)
                rz = 1.6 * math.sin(th)
                pelvis_dy_curve.append((t_sec, dy, dz))
                pelvis_pos_kfs.append(
                    make_keyframe("position", t_sec, (dx, dy, dz), "catmullrom", f"{clip_name}:{pelvis}:pos:{s_i}")
                )
                pelvis_rot_kfs.append(
                    make_keyframe("rotation", t_sec, (rx, ry, rz), "catmullrom", f"{clip_name}:{pelvis}:rot:{s_i}")
                )
        elif is_walk:
            for s_i in range(pelvis_samples):
                u = s_i / float(pelvis_samples - 1)
                t_sec = u * dur
                th = 2.0 * math.pi * u
                dy = 0.75 * (0.5 - 0.5 * math.cos(2.0 * th)) + 0.35
                dx = 0.45 * math.sin(th)
                dz = 0.38 * math.sin(2.0 * th)
                rx = (3.5 if leg_z_span > 5.0 else 5.0) * math.sin(2.0 * th)
                ry = 5.0 * math.sin(th)
                rz = 2.8 * math.cos(th)
                pelvis_dy_curve.append((t_sec, dy, dz))
                pelvis_pos_kfs.append(
                    make_keyframe("position", t_sec, (dx, dy, dz), "catmullrom", f"{clip_name}:{pelvis}:pos:{s_i}")
                )
                pelvis_rot_kfs.append(
                    make_keyframe("rotation", t_sec, (rx, ry, rz), "catmullrom", f"{clip_name}:{pelvis}:rot:{s_i}")
                )
        elif is_death:
            pelvis_rot_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.20,
                strike_frac=0.22,
                hitstop_frac=0.14,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(-12.0, 8.0, -5.0),
                strike_rot=(14.0, -10.0, 48.0),
                overshoot_deg=6.0,
                settle_rot=(12.0, -8.0, 52.0),
                bone_name=pelvis,
                anim_name=clip_name,
            )
            pelvis_pos_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.20,
                strike_frac=0.22,
                hitstop_frac=0.14,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(0.0, 0.9, 0.5),
                strike_rot=(0.3, 0.2, -0.6),
                overshoot_deg=0.3,
                settle_rot=(0.3, 0.0, -0.6),
                channel="position",
                bone_name=pelvis,
                anim_name=clip_name,
            )
        else:
            # Attack clip: coiled anticipation -> explosive lunge -> hitstop recoil -> settle
            atk_pitch = 10.0 if (grounded and leg_z_span > 5.0) else 15.0
            pelvis_rot_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.24,
                strike_frac=0.13,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(-atk_pitch * 0.85, -20.0, 5.0),
                strike_rot=(atk_pitch, 24.0, -6.0),
                overshoot_deg=6.5,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=pelvis,
                anim_name=clip_name,
            )
            # Lift pelvis cleanly during lunge when legs hang beneath it so paws never clip floor
            pitch_lift = leg_z_span * math.sin(math.radians(atk_pitch + 6.5)) * 0.95 if grounded else 0.0
            pelvis_pos_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.24,
                strike_frac=0.13,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(0.4, max(0.0, pitch_lift * 0.65), 1.4),
                strike_rot=(-0.5, max(0.85, pitch_lift + 0.65), -2.2),
                overshoot_deg=0.5,
                settle_rot=(0.0, 0.0, 0.0),
                channel="position",
                bone_name=pelvis,
                anim_name=clip_name,
            )
            for kf in pelvis_pos_kfs:
                v = _kf_vec3(kf)
                pelvis_dy_curve.append((float(kf["time"]), float(v[1]), float(v[2])))

        all_tracks[pelvis] = pelvis_rot_kfs + pelvis_pos_kfs

    # 2. Legs with exact pelvis counter-compensation, IK foot-planting, and phase-lagged knee flexion
    if leg_roots:
        leg_specs: Dict[str, Dict[str, Any]] = {}
        for l_root in sorted(leg_roots):
            chain = _extract_linear_chain(l_root, children_map, set())
            for b in chain:
                assigned.add(b)
            orig = bones[l_root]["origin"]
            hip_h = max(3.0, float(orig[1]))
            if len(chain) >= 2:
                k_orig = bones[chain[1]]["origin"]
                u_len = max(1.5, math.hypot(orig[1] - k_orig[1], orig[2] - k_orig[2]))
                l_len = max(1.5, float(k_orig[1]))
            else:
                u_len = hip_h * 0.52
                l_len = hip_h * 0.52
            min_sum = hip_h * 1.08
            if u_len + l_len < min_sum:
                scale_l = min_sum / max(1e-4, u_len + l_len)
                u_len *= scale_l
                l_len *= scale_l
            leg_specs[l_root] = {
                "thigh": chain[0],
                "shin": chain[1] if len(chain) >= 2 else "",
                "paw": chain[2] if len(chain) >= 3 else "",
                "chain": chain,
                "hip_pos": orig,
                "upper_len": u_len,
                "lower_len": l_len,
                "foot_z": orig[2],
                "parent_is_pelvis": _is_descendant_of(l_root, pelvis, bones),
            }

        for l_idx, (l_root, l_spec) in enumerate(leg_specs.items()):
            chain = l_spec["chain"]
            parent_is_pelvis = l_spec["parent_is_pelvis"]
            hip_orig = l_spec["hip_pos"]
            foot_pt = (hip_orig[0], 0.0, hip_orig[2])

            if is_idle:
                # Pin feet strictly on y=0 during idle breathing by cancelling pelvis motion at foot_pt
                if parent_is_pelvis and pelvis:
                    pos_kfs: List[Dict[str, Any]] = []
                    rot_kfs: List[Dict[str, Any]] = []
                    for s_i in range(pelvis_samples):
                        t_sec = (s_i / float(pelvis_samples - 1)) * dur
                        p_pos = _eval_bone_track_vec(pelvis_pos_kfs, "position", t_sec, dur, is_loop)
                        p_rot = _eval_bone_track_vec(pelvis_rot_kfs, "rotation", t_sec, dur, is_loop)
                        disp = _compute_pelvis_point_displacement(pelvis_orig, p_pos, p_rot, foot_pt)
                        # Counter-translate leg hip and counter-rotate slightly to keep soles flat on floor
                        pos_kfs.append(
                            make_keyframe(
                                "position",
                                t_sec,
                                (0.0, -float(disp[1]), 0.0),
                                "catmullrom",
                                f"{clip_name}:{l_root}:idle_plant:{s_i}",
                            )
                        )
                        rot_kfs.append(
                            make_keyframe(
                                "rotation",
                                t_sec,
                                (-float(p_rot[0]) * 0.85, 0.0, -float(p_rot[2]) * 0.85),
                                "catmullrom",
                                f"{clip_name}:{l_root}:idle_level:{s_i}",
                            )
                        )
                    all_tracks = merge_bone_tracks(all_tracks, {l_root: pos_kfs + rot_kfs})
                elif len(chain) >= 2:
                    # Independent leg root: tiny athletic stance micro-flex with phase lag
                    leg_w = generate_traveling_wave_chain(
                        chain,
                        duration=dur,
                        freq_cycles=1.0,
                        base_amp_deg=2.5,
                        tip_amp_deg=3.5,
                        phase_lag_deg=42.0,
                        axis="x",
                        secondary_axis=None,
                        secondary_scale=0.0,
                        samples=pelvis_samples,
                        initial_phase_deg=-42.0,
                        anim_name=clip_name,
                    )
                    all_tracks = merge_bone_tracks(all_tracks, leg_w)
                if len(chain) >= 2 and parent_is_pelvis:
                    # Lagged subtle knee breathing on child shin/paw (stays above y=0)
                    sub_w = generate_traveling_wave_chain(
                        chain[1:],
                        duration=dur,
                        freq_cycles=1.0,
                        base_amp_deg=2.2,
                        tip_amp_deg=2.8,
                        phase_lag_deg=44.0,
                        axis="x",
                        secondary_axis=None,
                        secondary_scale=0.0,
                        samples=pelvis_samples,
                        initial_phase_deg=-84.0,
                        anim_name=clip_name,
                    )
                    all_tracks = merge_bone_tracks(all_tracks, sub_w)
            elif is_walk:
                if len(chain) >= 2 and is_quadruped:
                    gait_one = generate_quadruped_gait_tracks(
                        {l_root: l_spec},
                        duration=dur,
                        stride_len=3.6,
                        lift_height=2.6,
                        gait="trot",
                        samples=pelvis_samples,
                        pelvis_bone=None,
                        ground_y=0.0,
                        anim_name=clip_name,
                    )
                    all_tracks = merge_bone_tracks(all_tracks, gait_one)
                else:
                    # Single-segment leg gait: swing + lift so foot never dips below y=0
                    phase_off = _quadruped_phase_offset(l_root.lower(), "trot") if is_quadruped else (0.0 if l_idx % 2 == 0 else 0.5)
                    l_kfs: List[Dict[str, Any]] = []
                    for s_i in range(pelvis_samples):
                        u = s_i / float(pelvis_samples - 1)
                        t_sec = u * dur
                        ang = 2.0 * math.pi * (u + phase_off)
                        swing = 22.0 * math.sin(ang)
                        # Lift leg during forward swing and add cosine shortening clearance
                        lift_y = max(0.0, 1.8 * math.cos(ang)) + 0.45
                        l_kfs.append(
                            make_keyframe("rotation", t_sec, (swing, 0.0, 0.0), "catmullrom", f"{clip_name}:{l_root}:wrot:{s_i}")
                        )
                        l_kfs.append(
                            make_keyframe("position", t_sec, (0.0, lift_y, 0.0), "catmullrom", f"{clip_name}:{l_root}:wpos:{s_i}")
                        )
                    all_tracks = merge_bone_tracks(all_tracks, {l_root: l_kfs})
            else:
                # Attack / Death: keep grounded legs braced cleanly above y=0 with lagged knee follow-through
                if len(chain) >= 2:
                    # Build pelvis-aware braced stance with lagged knee/paw follow-through
                    thigh_kfs = generate_combat_arc_keyframes(
                        duration=dur,
                        anticipation_frac=0.27,
                        strike_frac=0.14,
                        hitstop_frac=0.12,
                        start_rot=(0.0, 0.0, 0.0),
                        windup_rot=(-10.0, 0.0, 0.0),
                        strike_rot=(12.0 if l_idx % 2 == 0 else -12.0, 0.0, 0.0),
                        overshoot_deg=4.0,
                        settle_rot=(0.0, 0.0, 0.0),
                        bone_name=chain[0],
                        anim_name=clip_name,
                    )
                    # Add slight vertical clearance on hip when swinging so paw never penetrates y=0
                    pos_kfs = [
                        make_keyframe(
                            "position",
                            float(kf["time"]),
                            (0.0, max(0.0, abs(float(_kf_vec3(kf)[0])) * 0.08), 0.0),
                            "catmullrom",
                            f"{clip_name}:{l_root}:apos:{idx}",
                        )
                        for idx, kf in enumerate(thigh_kfs)
                    ]
                    all_tracks = merge_bone_tracks(all_tracks, {chain[0]: thigh_kfs + pos_kfs})
                    spring_sub = simulate_damped_spring_chain(
                        thigh_kfs, chain[1:], duration=dur, stiffness=44.0, damping=7.0, gain=-0.95, anim_name=clip_name
                    )
                    all_tracks = merge_bone_tracks(all_tracks, spring_sub)
                else:
                    # Single-segment grounded leg: brace firmly with subtle lift clearance
                    sign = 1.0 if l_idx % 2 == 0 else -1.0
                    brace_rot = generate_combat_arc_keyframes(
                        duration=dur,
                        anticipation_frac=0.28,
                        strike_frac=0.14,
                        hitstop_frac=0.12,
                        start_rot=(0.0, 0.0, 0.0),
                        windup_rot=(-6.0 * sign, 0.0, 0.0),
                        strike_rot=(8.0 * sign, 0.0, 0.0),
                        overshoot_deg=3.0,
                        settle_rot=(0.0, 0.0, 0.0),
                        bone_name=l_root,
                        anim_name=clip_name,
                    )
                    brace_pos: List[Dict[str, Any]] = []
                    for idx, kf in enumerate(brace_rot):
                        t_sec = float(kf["time"])
                        extra_y = 0.0
                        if parent_is_pelvis and pelvis:
                            p_pos = _eval_bone_track_vec(pelvis_pos_kfs, "position", t_sec, dur, is_loop)
                            p_rot = _eval_bone_track_vec(pelvis_rot_kfs, "rotation", t_sec, dur, is_loop)
                            disp = _compute_pelvis_point_displacement(pelvis_orig, p_pos, p_rot, foot_pt)
                            extra_y = max(0.0, -float(disp[1]))
                        ang_y = abs(float(_kf_vec3(kf)[0])) * 0.08
                        brace_pos.append(
                            make_keyframe(
                                "position",
                                t_sec,
                                (0.0, extra_y + ang_y, 0.0),
                                "catmullrom",
                                f"{clip_name}:{l_root}:bpos:{idx}",
                            )
                        )
                    all_tracks = merge_bone_tracks(all_tracks, {l_root: brace_rot + brace_pos})

    # 3. Multi-segment Tails (full subtree support so kitsune tail_fan + all 9 tails lag & ripple!)
    if tail_roots:
        for t_idx, t_root in enumerate(sorted(tail_roots)):
            subtree = _collect_subtree_depths(t_root, children_map)
            for b_name, depth in subtree:
                assigned.add(b_name)
            by_depth: Dict[int, List[str]] = {}
            for b_name, depth in subtree:
                by_depth.setdefault(depth, []).append(b_name)
            max_d = max(by_depth.keys(), default=0)
            base_amp = 10.0 if is_idle else (14.0 if is_walk else 18.0)
            tip_amp = 24.0 if is_idle else (30.0 if is_walk else 36.0)
            freq = 1.0 if (is_idle or is_attack) else 2.0

            for depth, b_list in sorted(by_depth.items()):
                frac = depth / float(max(1, max_d)) if max_d > 0 else 0.0
                amp = base_amp + (tip_amp - base_amp) * (frac ** 1.1)
                for sib_idx, b_name in enumerate(sorted(b_list)):
                    # Depth lags behind pelvis (-42 deg) and behind parent (-42 deg per level);
                    # sibling tails stagger cleanly so 9 kitsune tails ripple like a silk lotus.
                    phase_deg = -42.0 - depth * 42.0 - t_idx * 32.0 - sib_idx * 14.0
                    kfs = bake_wave_to_bbmodel_keyframes(
                        {
                            "axis": "y",
                            "secondary_axis": "x",
                            "amp_deg": amp,
                            "secondary_scale": 0.38,
                            "freq_cycles": freq,
                            "phase_deg": phase_deg,
                        },
                        duration=dur,
                        samples=13,
                        channel="rotation",
                        interpolation="catmullrom",
                        bone_name=b_name,
                        anim_name=clip_name,
                    )
                    all_tracks = merge_bone_tracks(all_tracks, {b_name: kfs})

    # 4. Wings (aerodynamic downstroke lead + lagged upstroke fold, lagging behind pelvis)
    if wing_l_roots or wing_r_roots:
        side_map: Dict[str, List[str]] = {}
        for idx, wr in enumerate(sorted(wing_l_roots)):
            chain = _extract_linear_chain(wr, children_map, set())
            for b in chain:
                assigned.add(b)
            side_map[f"left_{idx}"] = chain
        for idx, wr in enumerate(sorted(wing_r_roots)):
            chain = _extract_linear_chain(wr, children_map, set())
            for b in chain:
                assigned.add(b)
            side_map[f"right_{idx}"] = chain
        if is_attack:
            # Clamp dragon/winged attack fold to preserve >= 35 deg outward V-dihedral (zero goalpost arch!)
            is_dragon_rig = archetype == "dragon"
            for side_key, chain in side_map.items():
                sign = -1.0 if "right" in side_key else 1.0
                if is_dragon_rig:
                    w_windup = (4.0, -8.0 * sign, 14.0 * sign)
                    w_strike = (-4.0, 10.0 * sign, -10.0 * sign)
                    w_over = 4.0
                    w_gain = 0.42
                else:
                    w_windup = (10.0, -12.0 * sign, -22.0 * sign)
                    w_strike = (-8.0, 14.0 * sign, 24.0 * sign)
                    w_over = 6.0
                    w_gain = 0.58
                lead_kfs = generate_combat_arc_keyframes(
                    duration=dur,
                    anticipation_frac=0.26,
                    strike_frac=0.13,
                    hitstop_frac=0.12,
                    start_rot=(0.0, 0.0, 0.0),
                    windup_rot=w_windup,
                    strike_rot=w_strike,
                    overshoot_deg=w_over,
                    settle_rot=(0.0, 0.0, 0.0),
                    bone_name=chain[0],
                    anim_name=clip_name,
                )
                all_tracks = merge_bone_tracks(all_tracks, {chain[0]: lead_kfs})
                if len(chain) > 1:
                    sp = simulate_damped_spring_chain(
                        lead_kfs, chain[1:], duration=dur, stiffness=44.0, damping=7.4, gain=w_gain, anim_name=clip_name
                    )
                    all_tracks = merge_bone_tracks(all_tracks, sp)
        else:
            w_amp = 24.0 if is_idle else 44.0
            wing_tracks = generate_wing_flap_chain(
                side_map,
                duration=dur,
                flap_amp_deg=w_amp,
                fold_lag_deg=44.0,
                samples=13,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, wing_tracks)

    # 5. Neck / Head / Jaw / Ears chains (lagging behind pelvis by 42 deg + progressive child lag)
    for h_idx, h_root in enumerate(sorted(head_roots)):
        chain = _extract_linear_chain(h_root, children_map, set())
        for b in chain:
            assigned.add(b)
        if is_attack:
            if archetype == "dragon":
                # Keep dragon breath-sweep neck lifted cleanly above floor plane (zero FLOOR_CLIPPING!)
                h_windup = (-14.0, -10.0, 3.0)
                h_strike = (6.0, 14.0, -3.0)
                h_over = 3.0
                h_gain = 0.40
            else:
                h_windup = (-16.0, -12.0, 4.0)
                h_strike = (16.0, 14.0, -4.0)
                h_over = 5.5
                h_gain = 0.85
            lead_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.28,
                strike_frac=0.13,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=h_windup,
                strike_rot=h_strike,
                overshoot_deg=h_over,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=chain[0],
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, {chain[0]: lead_kfs})
            if len(chain) > 1:
                spring_tracks = simulate_damped_spring_chain(
                    lead_kfs, chain[1:], duration=dur, stiffness=42.0, damping=7.2, gain=h_gain, anim_name=clip_name
                )
                all_tracks = merge_bone_tracks(all_tracks, spring_tracks)
        else:
            h_tracks = generate_traveling_wave_chain(
                chain,
                duration=dur,
                freq_cycles=1.0,
                base_amp_deg=6.0 if is_idle else 9.0,
                tip_amp_deg=14.0 if is_idle else 18.0,
                phase_lag_deg=42.0,
                axis="x",
                secondary_axis="y",
                secondary_scale=0.45,
                samples=13,
                initial_phase_deg=-42.0 - h_idx * 20.0,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, h_tracks)
        for b in list(chain):
            for child in children_map.get(b, []):
                if child in assigned or child in vfx_bones:
                    continue
                sub_chain = _extract_linear_chain(child, children_map, set())
                for sb in sub_chain:
                    assigned.add(sb)
                sub_tracks = generate_traveling_wave_chain(
                    sub_chain,
                    duration=dur,
                    freq_cycles=1.0,
                    base_amp_deg=10.0,
                    tip_amp_deg=18.0,
                    phase_lag_deg=44.0,
                    axis="x",
                    secondary_axis="z",
                    secondary_scale=0.35,
                    samples=13,
                    initial_phase_deg=-84.0,
                    anim_name=clip_name,
                )
                all_tracks = merge_bone_tracks(all_tracks, sub_tracks)

    # 6. Arms / Weapons (high-energy diagonal/horizontal cleave keeping sword clear of floor!)
    for a_idx, a_root in enumerate(sorted(arm_roots)):
        chain = _extract_linear_chain(a_root, children_map, set())
        for b in chain:
            assigned.add(b)
        is_right = any(tok in a_root.lower() for tok in ("right", "_r", "r_")) or (a_idx == 0)
        if is_attack:
            sign = 1.0 if is_right else -0.75
            # Diagonal overhead-to-cross-chest sweep (keeps tall blades cleanly above y=0)
            lead_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.28,
                strike_frac=0.13,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(-52.0 * sign, -28.0 * sign, 26.0 * sign),
                strike_rot=(26.0 * sign, 48.0 * sign, -32.0 * sign),
                overshoot_deg=11.0,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=chain[0],
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, {chain[0]: lead_kfs})
            if len(chain) > 1:
                spring_tracks = simulate_damped_spring_chain(
                    lead_kfs, chain[1:], duration=dur, stiffness=40.0, damping=6.6, gain=0.82, anim_name=clip_name
                )
                all_tracks = merge_bone_tracks(all_tracks, spring_tracks)
        else:
            arm_tracks = generate_traveling_wave_chain(
                chain,
                duration=dur,
                freq_cycles=1.0,
                base_amp_deg=8.0 if is_idle else 22.0,
                tip_amp_deg=16.0 if is_idle else 30.0,
                phase_lag_deg=44.0,
                axis="x",
                secondary_axis="z",
                secondary_scale=0.30,
                samples=13,
                initial_phase_deg=-44.0 if is_right else -128.0,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, arm_tracks)

    # 7. Cloth / Capes / Cloaks / Fins / Spines / Banners / Chest Lids (always lag behind pelvis)
    for c_idx, c_root in enumerate(sorted(cloth_roots)):
        chain = _extract_linear_chain(c_root, children_map, set())
        for b in chain:
            assigned.add(b)
        is_aquatic = archetype == "aquatic_fish" or "fin" in c_root.lower() or "spine" in c_root.lower()
        if is_attack and pelvis_rot_kfs and not is_aquatic:
            sp = simulate_damped_spring_chain(
                pelvis_rot_kfs, chain, duration=dur, stiffness=36.0, damping=6.2, gain=1.25, anim_name=clip_name
            )
            all_tracks = merge_bone_tracks(all_tracks, sp)
        else:
            c_tracks = generate_traveling_wave_chain(
                chain,
                duration=dur,
                freq_cycles=1.0 if is_idle else 2.0,
                base_amp_deg=10.0 if is_idle else 18.0,
                tip_amp_deg=24.0 if is_idle else 34.0,
                phase_lag_deg=44.0,
                axis="y" if is_aquatic else "x",
                secondary_axis="z",
                secondary_scale=0.32,
                samples=13,
                initial_phase_deg=-46.0 - c_idx * 24.0,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, c_tracks)

    # 8. Remaining unassigned structural chains
    for b_name in list(bones.keys()):
        if b_name in assigned or b_name in vfx_bones or b_name.lower() == "root":
            continue
        chain = _extract_linear_chain(b_name, children_map, set())
        for cb in chain:
            assigned.add(cb)
        if is_attack and len(arm_roots) == 0 and len(wing_l_roots) == 0:
            lead_kfs = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.28,
                strike_frac=0.14,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(-24.0, -14.0, 8.0),
                strike_rot=(36.0, 18.0, -10.0),
                overshoot_deg=8.0,
                settle_rot=(0.0, 0.0, 0.0),
                bone_name=chain[0],
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, {chain[0]: lead_kfs})
            if len(chain) > 1:
                sp = simulate_damped_spring_chain(
                    lead_kfs, chain[1:], duration=dur, stiffness=44.0, damping=7.0, gain=1.10, anim_name=clip_name
                )
                all_tracks = merge_bone_tracks(all_tracks, sp)
        else:
            rem_tracks = generate_traveling_wave_chain(
                chain,
                duration=dur,
                freq_cycles=1.0,
                base_amp_deg=7.0 if is_idle else 14.0,
                tip_amp_deg=15.0 if is_idle else 24.0,
                phase_lag_deg=44.0,
                axis="x",
                secondary_axis="y",
                secondary_scale=0.35,
                samples=13,
                initial_phase_deg=-48.0,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, rem_tracks)

    # 9. VFX / Aura / Orbit bones
    for v_idx, v_name in enumerate(sorted(vfx_bones)):
        if is_attack:
            v_kfs = generate_vfx_pulse_keyframes(
                t_on=dur * 0.28,
                t_peak=dur * 0.44,
                t_off=dur * 0.78,
                peak_scale=1.22,
                duration=dur,
                bone_name=v_name,
                anim_name=clip_name,
            )
            v_rot = generate_combat_arc_keyframes(
                duration=dur,
                anticipation_frac=0.28,
                strike_frac=0.14,
                hitstop_frac=0.12,
                start_rot=(0.0, 0.0, 0.0),
                windup_rot=(0.0, -25.0, 0.0),
                strike_rot=(0.0, 145.0, 0.0),
                overshoot_deg=12.0,
                settle_rot=(0.0, 180.0, 0.0),
                bone_name=v_name,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, {v_name: v_kfs + v_rot})
        else:
            v_wave = generate_traveling_wave_chain(
                [v_name],
                duration=dur,
                freq_cycles=1.0,
                base_amp_deg=20.0,
                tip_amp_deg=20.0,
                phase_lag_deg=42.0,
                axis="y",
                secondary_axis="z",
                secondary_scale=0.30,
                samples=9,
                initial_phase_deg=-52.0 - v_idx * 45.0,
                anim_name=clip_name,
            )
            all_tracks = merge_bone_tracks(all_tracks, v_wave)

    # Build Blockbench animators map keyed by bone UUID
    animators: Dict[str, Any] = {}
    for b_name, kf_list in all_tracks.items():
        if b_name not in bones:
            continue
        b_uid = bones[b_name]["uuid"]
        animators[b_uid] = {
            "name": b_name,
            "type": "bone",
            "keyframes": kf_list,
        }

    return {
        "uuid": _det_uuid(f"anim_engine:{archetype}:{clip_name}"),
        "name": clip_name,
        "loop": loop_mode,
        "override": False,
        "selected": False,
        "length": round(dur, 4),
        "snapping": 24,
        "animators": animators,
    }


def apply_physics_animation_rig(
    bb_data: Mapping[str, Any],
    archetype: str,
    clip: Union[str, Sequence[str]] = "attack",
    replace_existing: bool = True,
    duration: Optional[float] = None,
) -> Dict[str, Any]:
    """Compile smooth, phase-lagged, IK-grounded animations directly onto a .bbmodel dict.

    Supports clip="idle", "walk", "attack", "death", "all" (compiles idle+walk+attack+death),
    or a sequence of clip names. Returns a new deep-copied .bbmodel dict.
    """
    out = copy.deepcopy(dict(bb_data))
    skel = _parse_bb_skeleton(out)

    if isinstance(clip, str):
        if clip.lower().strip() == "all":
            clip_names = ["idle", "walk", "attack", "death"]
        else:
            clip_names = [clip.strip()]
    else:
        clip_names = [str(c).strip() for c in clip if str(c).strip()]

    existing_anims: List[Dict[str, Any]] = list(out.get("animations") or [])
    new_by_name: Dict[str, Dict[str, Any]] = {}
    for cname in clip_names:
        new_by_name[cname] = _compile_single_physics_clip(
            skel, str(archetype), cname, duration=duration
        )

    if replace_existing:
        kept = [a for a in existing_anims if str(a.get("name") or "") not in new_by_name]
        for cname in clip_names:
            kept.append(new_by_name[cname])
        out["animations"] = kept
    else:
        existing_names = {str(a.get("name") or "") for a in existing_anims}
        for cname in clip_names:
            if cname not in existing_names:
                existing_anims.append(new_by_name[cname])
        out["animations"] = existing_anims

    return apply_secondary_spring_pass(out, clip_names=tuple(clip_names))


def apply_secondary_spring_pass(
    bb_data: Mapping[str, Any],
    clip_names: Sequence[str] = ("idle", "walk", "attack"),
    ear_twitch_deg: float = 11.0,
    bell_sway_deg: float = 14.0,
    cape_gain: float = 1.18,
    breath_scale: float = 0.028,
) -> Dict[str, Any]:
    """Drive lively secondary spring-damper motion on ears, bells, capes, and ribcage breathing."""
    out = copy.deepcopy(dict(bb_data))
    skel = _parse_bb_skeleton(out)
    bones: Dict[str, Dict[str, Any]] = skel["bones"]
    children_map: Dict[str, List[str]] = skel["children_map"]
    if not bones:
        return out

    vfx_tokens = ("vfx", "ef_", "fx_", "slash", "beam", "breath", "ring", "aura", "orb", "wisp")
    ear_bones = [
        b for b in bones
        if ("ear_" in b.lower() or b.lower().endswith("_ear") or b.lower() in ("ear_l", "ear_r"))
        and not any(t in b.lower() for t in vfx_tokens)
    ]
    pendulum_bones = [
        b for b in bones
        if any(tok in b.lower() for tok in ("bell", "tassel", "lantern", "saya"))
        and not any(t in b.lower() for t in vfx_tokens)
    ]
    breath_bones = [
        b for b in bones
        if any(tok in b.lower() for tok in ("ribcage", "chest_emblem", "solar_crest", "shogun_mon", "dorsal_crest", "imperial_mane", "venom_glands", "chest_core"))
        and not any(t in b.lower() for t in vfx_tokens)
    ]
    cape_roots = [
        b for b in bones
        if any(tok in b.lower() for tok in ("cape_top", "cloak_back_1", "cape_1", "cloak_1"))
        and not any(t in b.lower() for t in vfx_tokens)
    ]

    target_clips = {str(c).lower().strip() for c in clip_names}
    for anim in out.get("animations") or []:
        cname = str(anim.get("name") or "").lower().strip()
        if cname not in target_clips:
            continue
        dur = max(0.2, float(anim.get("length") or 2.0))
        animators: Dict[str, Any] = anim.setdefault("animators", {})
        is_attack = any(k in cname for k in ("attack", "slash", "pounce", "strike", "breath"))

        def _get_rot_kfs(bname: str) -> List[Dict[str, Any]]:
            binfo = bones.get(bname)
            if not binfo:
                return []
            am = animators.get(binfo["uuid"])
            if not isinstance(am, dict):
                return []
            return [
                kf for kf in (am.get("keyframes") or [])
                if str(kf.get("channel") or "").lower() == "rotation"
            ]

        def _merge_into_animator(bname: str, new_kfs: Sequence[Mapping[str, Any]]) -> None:
            binfo = bones.get(bname)
            if not binfo or not new_kfs:
                return
            b_uid = str(binfo["uuid"])
            existing = list((animators.get(b_uid) or {}).get("keyframes") or [])
            merged = merge_bone_tracks({bname: existing}, {bname: list(new_kfs)})
            animators[b_uid] = {
                "name": bname,
                "type": "bone",
                "keyframes": merged[bname],
            }

        # 1. Independent lively ear twitches + spring follow-through from head
        for e_idx, eb in enumerate(sorted(ear_bones)):
            sgn = 1.0 if (eb.lower().endswith("_l") or "left" in eb.lower() or e_idx % 2 == 0) else -1.0
            parent_name = str(bones[eb].get("parent") or "")
            driver_kfs = _get_rot_kfs(parent_name)
            n_samp = 13
            kfs: List[Dict[str, Any]] = []
            # Asymmetric double-flick twitch envelope in idle/walk, crisp recoil in attack
            flick_center = 0.34 if sgn > 0 else 0.68
            for s_i in range(n_samp):
                u = s_i / float(n_samp - 1)
                t_s = u * dur
                sway_x = 3.2 * math.sin(2.0 * math.pi * u - 0.85 - e_idx * 0.6)
                sway_z = 4.2 * sgn * math.cos(2.0 * math.pi * u - 0.95)
                du = (u - flick_center) / 0.11
                flick = math.exp(-du * du) * (ear_twitch_deg * (1.35 if is_attack else 1.0))
                if is_attack and driver_kfs:
                    # Add parent-lagged spring recoil
                    lag_u = max(0.0, u - 0.08)
                    d_vec = _eval_bone_track_vec(driver_kfs, "rotation", lag_u * dur, dur, False)
                    sway_x += float(d_vec[0]) * 0.38
                    sway_z += float(d_vec[2]) * 0.35
                kfs.append(
                    make_keyframe(
                        "rotation",
                        t_s,
                        (sway_x + flick * 0.55, 2.5 * sgn * math.sin(2.0 * math.pi * u), sway_z - sgn * flick),
                        interpolation="catmullrom",
                        uuid_seed=f"sec_spring:{cname}:{eb}:{s_i}",
                    )
                )
            _merge_into_animator(eb, kfs)

        # 2. Dangling bells, tassels, lanterns, and scabbards (damped pendulum spring)
        for p_idx, pb in enumerate(sorted(pendulum_bones)):
            parent_name = str(bones[pb].get("parent") or "")
            driver_kfs = _get_rot_kfs(parent_name) or _get_rot_kfs("body")
            if driver_kfs and is_attack:
                sp = simulate_damped_spring_chain(
                    driver_kfs, [pb], duration=dur, stiffness=32.0, damping=5.2, gain=1.22,
                    samples=13, anim_name=f"sec_{cname}",
                )
                if pb in sp:
                    _merge_into_animator(pb, sp[pb])
                    continue
            n_samp = 13
            p_kfs: List[Dict[str, Any]] = []
            freq = 1.0 if cname == "idle" else 2.0
            amp = bell_sway_deg * (0.75 if cname == "idle" else 1.25)
            for s_i in range(n_samp):
                u = s_i / float(n_samp - 1)
                t_s = u * dur
                ang = 2.0 * math.pi * freq * u - 1.15 - p_idx * 0.45
                rx = amp * 0.78 * math.sin(ang)
                rz = amp * 0.62 * math.cos(ang - 0.55)
                p_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_s,
                        (rx, 0.0, rz),
                        interpolation="catmullrom",
                        uuid_seed=f"sec_pend:{cname}:{pb}:{s_i}",
                    )
                )
            _merge_into_animator(pb, p_kfs)

        # 3. Multi-strip capes and cloaks (damped spring-damper follow-through)
        body_rot_kfs = _get_rot_kfs("body")
        for c_idx, c_root in enumerate(sorted(cape_roots)):
            chain = _extract_linear_chain(c_root, children_map, set())
            if not chain:
                continue
            if is_attack and body_rot_kfs:
                sp = simulate_damped_spring_chain(
                    body_rot_kfs, chain, duration=dur, stiffness=34.0, damping=5.8,
                    gain=float(cape_gain), samples=13, anim_name=f"sec_{cname}",
                )
                for cb, ckfs in sp.items():
                    _merge_into_animator(cb, ckfs)
            else:
                wave = generate_traveling_wave_chain(
                    chain,
                    duration=dur,
                    freq_cycles=1.0 if cname == "idle" else 2.0,
                    base_amp_deg=8.0 if cname == "idle" else 16.0,
                    tip_amp_deg=22.0 if cname == "idle" else 34.0,
                    phase_lag_deg=46.0,
                    axis="x",
                    secondary_axis="z",
                    secondary_scale=0.35,
                    samples=13,
                    initial_phase_deg=-52.0 - c_idx * 22.0,
                    anim_name=f"sec_{cname}",
                )
                for cb, ckfs in wave.items():
                    _merge_into_animator(cb, ckfs)

        # 4. Subtle ribcage & chest-emblem breathing expansion (phase-lagged behind pelvis bob)
        for b_idx, bb in enumerate(sorted(breath_bones)):
            n_samp = 9
            b_kfs: List[Dict[str, Any]] = []
            for s_i in range(n_samp):
                u = s_i / float(n_samp - 1)
                t_s = u * dur
                pulse = 0.5 - 0.5 * math.cos(2.0 * math.pi * u - 0.55 - b_idx * 0.2)
                sx = 1.0 + breath_scale * pulse
                sy = 1.0 + breath_scale * 0.60 * pulse
                sz = 1.0 + breath_scale * pulse
                b_kfs.append(
                    make_keyframe(
                        "scale",
                        t_s,
                        (sx, sy, sz),
                        interpolation="catmullrom",
                        uuid_seed=f"sec_breath:{cname}:{bb}:sc:{s_i}",
                    )
                )
                b_kfs.append(
                    make_keyframe(
                        "rotation",
                        t_s,
                        (2.2 * math.sin(2.0 * math.pi * u - 0.75), 0.0, 0.0),
                        interpolation="catmullrom",
                        uuid_seed=f"sec_breath:{cname}:{bb}:rot:{s_i}",
                    )
                )
            _merge_into_animator(bb, b_kfs)

    return out


# ---------------------------------------------------------------------------
# 6. Procedural 2D Pixel-Art Smear & Sub-Pixel Sprite Animator (32x32)
# ---------------------------------------------------------------------------


FLAGSHIP_2D_SPRITES: Tuple[str, ...] = (
    "kitsune_spirit_orb_2d",
    "solaris_katana_slash_2d",
    "frost_crystal_staff_2d",
    "dragon_ember_blade_2d",
    "seraph_feather_charm_2d",
    "abyssal_scythe_reap_2d",
)


def _build_locked_ramps(
    engine: pp.OklabPaletteEngine,
    hex_map: Mapping[str, Tuple[str, int, bool, bool]],
) -> Dict[str, List[Tuple[int, int, int]]]:
    """Build deterministic Oklab ramps from {role: (hex, stops, metallic, emissive)}."""
    ramps: Dict[str, List[Tuple[int, int, int]]] = {}
    for role, (hex_col, stops, is_metal, is_emissive) in hex_map.items():
        ramps[role] = engine.build_ramp(
            hex_col,
            stops=stops,
            cool_shift=30.0,
            warm_shift=26.0,
            metallic=is_metal,
            emissive=is_emissive,
        )
    return ramps


def _apply_sel_outline(
    rgba: np.ndarray,
    outline_rgb: Tuple[int, int, int],
    exclude_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Add crisp 1px dark selective outline around opaque interior pixels."""
    h, w = rgba.shape[:2]
    out = rgba.copy()
    op = rgba[:, :, 3] >= 128
    if exclude_mask is not None:
        op = op & (~exclude_mask)
    pad = np.zeros((h + 2, w + 2), dtype=bool)
    pad[1:-1, 1:-1] = op
    dilated = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    border = dilated & (rgba[:, :, 3] < 128)
    out[border, 0] = outline_rgb[0]
    out[border, 1] = outline_rgb[1]
    out[border, 2] = outline_rgb[2]
    out[border, 3] = 255
    return out


def _put_px(
    rgba: np.ndarray, x: int, y: int, rgb: Tuple[int, int, int], alpha: int = 255
) -> None:
    if 0 <= x < rgba.shape[1] and 0 <= y < rgba.shape[0]:
        rgba[y, x, 0] = int(rgb[0])
        rgba[y, x, 1] = int(rgb[1])
        rgba[y, x, 2] = int(rgb[2])
        rgba[y, x, 3] = int(alpha)


def _draw_thick_segment(
    rgba: np.ndarray,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color_fn: Callable[[int, int, float], Tuple[int, int, int]],
    mask_out: Optional[np.ndarray] = None,
) -> None:
    """Rasterize a crisp pixel-art segment with deterministic shading along its length."""
    h, w = rgba.shape[:2]
    dx = x1 - x0
    dy = y1 - y0
    seg_len_sq = max(1e-6, dx * dx + dy * dy)
    min_x = max(1, int(math.floor(min(x0, x1) - radius - 1)))
    max_x = min(w - 2, int(math.ceil(max(x0, x1) + radius + 1)))
    min_y = max(1, int(math.floor(min(y0, y1) - radius - 1)))
    max_y = min(h - 2, int(math.ceil(max(y0, y1) + radius + 1)))
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            t = _clamp(((x - x0) * dx + (y - y0) * dy) / seg_len_sq, 0.0, 1.0)
            px = x0 + t * dx
            py = y0 + t * dy
            d = math.hypot(x - px, y - py)
            if d <= radius:
                rgb = color_fn(x, y, t)
                _put_px(rgba, x, y, rgb, 255)
                if mask_out is not None:
                    mask_out[y, x] = True


def _draw_crescent_smear(
    rgba: np.ndarray,
    cx: float,
    cy: float,
    r_inner: float,
    r_outer: float,
    ang_start_deg: float,
    ang_end_deg: float,
    ramp: Sequence[Tuple[int, int, int]],
    smear_mask: np.ndarray,
    grain_seed: int = 0,
) -> None:
    """Paint a crisp pixel-art crescent smear arc strictly from the sprite's Oklab ramp."""
    h, w = rgba.shape[:2]
    span = ang_end_deg - ang_start_deg
    if abs(span) < 1e-4:
        return
    n_stops = len(ramp)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)
            if dist < r_inner or dist > r_outer:
                continue
            ang = math.degrees(math.atan2(dy, dx))
            rel = (ang - ang_start_deg) % 360.0
            if span > 0:
                if rel > span:
                    continue
                u = rel / span
            else:
                rel_neg = (ang_start_deg - ang) % 360.0
                if rel_neg > abs(span):
                    continue
                u = rel_neg / abs(span)
            # Taper crescent thickness cleanly at tail (u->0) and razor-sharp head (u->1)
            taper = math.sin(math.pi * _clamp(u, 0.0, 1.0)) ** 0.72
            local_half = 0.5 * (r_outer - r_inner) * taper
            r_mid = 0.5 * (r_inner + r_outer)
            if abs(dist - r_mid) > max(0.55, local_half):
                continue
            # Leading edge brighter, trailing edge deeper hue-shifted shadow
            gh = ((x * 37 + y * 91 + grain_seed * 17) & 7)
            radial_bias = 0.18 if dist > r_mid else -0.10
            val = _clamp(0.15 + 0.80 * u + radial_bias + (0.05 if gh == 0 else -0.04 if gh == 7 else 0.0), 0.0, 0.96)
            idx = int(round(val * (n_stops - 1)))
            # Keep extreme bright tip stop strictly at the leading razor edge
            if idx == n_stops - 1 and u < 0.78:
                idx = max(0, n_stops - 2)
            _put_px(rgba, x, y, ramp[idx], 255)
            smear_mask[y, x] = True


def _render_kitsune_spirit_orb_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """White-vermilion shrine spirit orb with orbiting cyan foxfire wreath and bobbing tassel."""
    ramps = _build_locked_ramps(
        engine,
        {
            "orb": ("#D8D5DF", 6, False, False),
            "vermilion": ("#D93829", 5, False, False),
            "gold": ("#E8B238", 5, True, False),
            "foxfire": ("#2CE8E0", 5, False, True),
            "outline": ("#241C2B", 3, False, False),
        },
    )
    orb_r = ramps["orb"]
    verm_r = ramps["vermilion"]
    gold_r = ramps["gold"]
    fox_r = ramps["foxfire"]
    out_col = ramps["outline"][0]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)
        bob = 1 if fi in (2, 3, 4, 5) else 0
        cx, cy = 15.5, 13.0 + 0.35 * math.sin(2.0 * math.pi * u)

        # Back half of orbiting cyan foxfire wreath (behind orb)
        ang_head = (u * 360.0 - 40.0) % 360.0
        _draw_crescent_smear(
            rgba, 15.5, 13.5, 8.6, 11.8, ang_head - 125.0, ang_head - 55.0, fox_r, fx_mask, fi
        )

        # Alabaster shrine spirit sphere with sub-pixel highlight drift
        lx = cx - 3.2 + 1.1 * math.cos(2.0 * math.pi * u)
        ly = cy - 3.4 + 0.8 * math.sin(2.0 * math.pi * u)
        for y in range(4, 24):
            for x in range(6, 26):
                d = math.hypot(x - cx, y - cy)
                if d <= 7.2:
                    gh = ((x * 53 + y * 97) & 7)
                    ld = math.hypot(x - lx, y - ly) / 11.5
                    # Sub-pixel dithered specular contour
                    shade = _clamp(1.05 - ld * 1.12 + (0.08 if gh < 2 else -0.06 if gh == 7 else 0.0), 0.0, 0.94)
                    stop = int(round(shade * (len(orb_r) - 2)))
                    if ld < 0.24 and d < 5.5:
                        stop = len(orb_r) - 1
                    _put_px(rgba, x, y, orb_r[stop])
                    # Inner vermilion kitsune shrine seal swirl
                    ang_in = math.atan2(y - cy, x - cx) - 2.0 * math.pi * u
                    if 2.2 <= d <= 4.6 and math.sin(ang_in * 2.0) > 0.58:
                        _put_px(rgba, x, y, verm_r[3 if y < cy else 1])

        # Vermilion-gold shrine collar & ring crown
        for x in range(11, 21):
            col_top = gold_r[4 if x < 15 else 2]
            col_mid = verm_r[3 if x < 16 else 1]
            _put_px(rgba, x, 5 + (bob // 2), col_top)
            _put_px(rgba, x, 6 + (bob // 2), col_mid)
            _put_px(rgba, x, 20 + (bob // 2), gold_r[3 if x < 15 else 1])
            _put_px(rgba, x, 21 + (bob // 2), verm_r[3 if x < 16 else 1])

        # Swaying crimson shrine silk tassel below collar
        sway = int(round(math.sin(2.0 * math.pi * u)))
        for ty in range(22, 29):
            frac = (ty - 22) / 6.0
            tx_off = int(round(sway * frac * 1.6))
            half_w = 1 if ty < 25 else 2
            for dx in range(-half_w, half_w + 1):
                tx = 15 + tx_off + dx
                if ty == 28 and abs(dx) == 1 and ((fi + dx) & 1):
                    continue
                t_stop = 3 if dx <= 0 else 1
                if ty == 22:
                    _put_px(rgba, tx, ty, gold_r[3 if dx <= 0 else 1])
                else:
                    _put_px(rgba, tx, ty, verm_r[t_stop])

        # Front bright head of orbiting cyan foxfire wreath (clean coherent traveling arc)
        _draw_crescent_smear(
            rgba, 15.5, 13.5, 8.8, 12.2, ang_head - 62.0, ang_head + 18.0, fox_r, fx_mask, fi + 3
        )
        # Two crisp 1px orbiting foxfire glints
        for sp_off, rad in ((34.0, 12.6), (-145.0, 11.4)):
            rad_a = math.radians(ang_head + sp_off)
            sx = int(round(15.5 + rad * math.cos(rad_a)))
            sy = int(round(13.5 + rad * math.sin(rad_a)))
            _put_px(rgba, sx, sy, fox_r[4])
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx, 32)] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


def _clamp_idx(v: int, hi: int) -> int:
    return max(0, min(hi - 1, v))


def _render_solaris_katana_slash_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """Curved katana with crimson-gold multi-frame pixel smear slash arc and hamon sheen."""
    ramps = _build_locked_ramps(
        engine,
        {
            "steel": ("#9BA6B8", 6, True, False),
            "gold": ("#E8AC2C", 5, True, False),
            "crimson": ("#D93829", 5, False, True),
            "wrap": ("#4A2128", 4, False, False),
            "outline": ("#1D1624", 3, False, False),
        },
    )
    steel_r = ramps["steel"]
    gold_r = ramps["gold"]
    crim_r = ramps["crimson"]
    wrap_r = ramps["wrap"]
    out_col = ramps["outline"][0]
    smear_ramp = [crim_r[0], crim_r[1], crim_r[3], gold_r[3], gold_r[4]]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)

        # Curved katana blade running from (10, 22) up-right to (27, 4) with subtle sori curve
        sheen_pos = u
        for step in range(44):
            t = step / 43.0
            bx = 10.2 + 16.8 * t - 1.5 * math.sin(math.pi * t)
            by = 21.8 - 17.5 * t - 1.4 * math.sin(math.pi * t)
            # Blade thickness tapers sharply at kissaki tip
            width = 1.65 if t < 0.80 else 1.65 * (1.0 - (t - 0.80) / 0.22)
            for oy in range(-2, 3):
                for ox in range(-2, 3):
                    px = int(round(bx + ox))
                    py = int(round(by + oy))
                    if not (1 <= px < 31 and 1 <= py < 31):
                        continue
                    d = math.hypot(px - bx, py - by)
                    if d > max(0.55, width):
                        continue
                    # Upper-left cutting edge bright steel, lower-right mune spine darker
                    side = (px - bx) + (py - by)
                    gh = ((px * 43 + py * 89) & 7)
                    sheen = math.exp(-((t - sheen_pos) ** 2) / 0.018)
                    if sheen > 0.55 and side <= 0.4:
                        col = gold_r[4] if sheen > 0.82 else steel_r[5]
                    elif side < -0.35:
                        col = steel_r[4 if gh > 1 else 3]
                    elif side <= 0.35:
                        col = steel_r[2 if gh > 2 else 1]
                    else:
                        col = steel_r[1 if gh > 1 else 0]
                    _put_px(rgba, px, py, col)

        # Ornate gold tsuba guard around (10, 22)
        for ox, oy in ((-2, -2), (-1, -1), (0, 0), (1, 1), (2, 2), (-1, -2), (1, 2)):
            _put_px(rgba, 10 + ox, 22 + oy, gold_r[4 if ox <= 0 else 2])
        _put_px(rgba, 10, 22, crim_r[3])

        # Crimson diamond-wrapped tsuka hilt (10,22) -> (4,28)
        for k in range(1, 7):
            hx = 10 - k
            hy = 22 + k
            band = (k & 1)
            _put_px(rgba, hx, hy, wrap_r[3 if band == 0 else 1])
            _put_px(rgba, hx - 1, hy, wrap_r[2 if band == 0 else 0])
            _put_px(rgba, hx, hy - 1, crim_r[2 if band == 0 else 0])
        # Gold kashira pommel
        _put_px(rgba, 3, 28, gold_r[3])
        _put_px(rgba, 4, 29, gold_r[1])
        _put_px(rgba, 3, 29, gold_r[2])

        # Sweeping crimson-gold pixel smear crescent arc around katana strike path
        arc_head = (-165.0 + u * 360.0) % 360.0 - 180.0
        _draw_crescent_smear(
            rgba,
            15.0,
            16.5,
            10.2,
            14.2,
            arc_head - 92.0,
            arc_head + 16.0,
            smear_ramp,
            fx_mask,
            fi,
        )
        # Crisp spark trail off the smear leading edge
        for off_deg, rad in ((26.0, 12.8), (-106.0, 11.8)):
            a = math.radians(arc_head + off_deg)
            sx = int(round(15.0 + rad * math.cos(a)))
            sy = int(round(16.5 + rad * math.sin(a)))
            _put_px(rgba, sx, sy, gold_r[4])
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx, 32)] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


def _render_frost_crystal_staff_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """Ice crystal mage staff with orbiting snow-shard sparks and sub-pixel core pulse."""
    ramps = _build_locked_ramps(
        engine,
        {
            "wood": ("#3A4C6B", 5, False, False),
            "silver": ("#B4CAE0", 5, True, False),
            "crystal": ("#38D8F5", 6, False, True),
            "outline": ("#151E30", 3, False, False),
        },
    )
    wood_r = ramps["wood"]
    silv_r = ramps["silver"]
    crys_r = ramps["crystal"]
    out_col = ramps["outline"][0]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)
        pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * u)

        # Diagonal frostwood shaft (5, 27) -> (18, 14) with silver spiral bands
        def _shaft_col(x: int, y: int, t: float) -> Tuple[int, int, int]:
            if int(t * 10) % 3 == 0:
                return silv_r[4 if (x + y) < 32 else 2]
            gh = ((x * 41 + y * 79) & 7)
            return wood_r[3 if (x + y < 32 and gh > 1) else (2 if gh > 3 else 1)]

        _draw_thick_segment(rgba, 5.0, 27.0, 17.5, 14.5, 1.35, _shaft_col)

        # Silver ferrule pommel at bottom-left
        for ox, oy in ((0, 0), (-1, 1), (0, 1), (-1, 0)):
            _put_px(rgba, 5 + ox, 27 + oy, silv_r[3 if ox < 0 else 1])

        # Forked silver crescent cradle around crystal head (center 21, 10)
        for deg in range(55, 225, 6):
            rad = math.radians(deg)
            for rr in (4.4, 5.4):
                px = int(round(21.0 + rr * math.cos(rad)))
                py = int(round(10.5 + rr * math.sin(rad)))
                _put_px(rgba, px, py, silv_r[4 if deg < 140 else 2])

        # Faceted diamond ice crystal core at (21.5, 10.0) with sub-pixel internal pulse
        cx, cy = 21.5, 10.0
        for y in range(5, 16):
            for x in range(17, 27):
                md = abs(x - cx) / 3.6 + abs(y - cy) / 4.2
                if md <= 1.0:
                    left_f = x < cx
                    top_f = y < cy
                    if md < 0.36 + 0.14 * pulse:
                        stop = 5 if pulse > 0.55 else 4
                    elif left_f and top_f:
                        stop = 4 if pulse > 0.3 else 3
                    elif left_f or top_f:
                        stop = 3 if pulse > 0.6 else 2
                    else:
                        stop = 1 if md < 0.85 else 0
                    _put_px(rgba, x, y, crys_r[stop])

        # Coherent orbiting crescent ribbon of frost shards around staff head
        ang_head = (u * 360.0) % 360.0
        _draw_crescent_smear(
            rgba,
            19.5,
            12.0,
            7.4,
            10.6,
            ang_head - 95.0,
            ang_head + 15.0,
            [silv_r[2], crys_r[1], crys_r[2], crys_r[4], crys_r[5]],
            fx_mask,
            fi,
        )
        # Crisp orbiting diamond snow-shard glints
        for off_deg, rad in ((35.0, 9.8), (185.0, 9.2)):
            a = math.radians(ang_head + off_deg)
            sx = int(round(19.5 + rad * math.cos(a)))
            sy = int(round(12.0 + rad * math.sin(a)))
            _put_px(rgba, sx, sy, crys_r[5])
            _put_px(rgba, sx + 1, sy, crys_r[3])
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx, 32)] = True
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx + 1, 32)] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


def _render_dragon_ember_blade_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """Obsidian-magma greatsword with traveling molten flame wave surging up the fuller."""
    ramps = _build_locked_ramps(
        engine,
        {
            "obsidian": ("#4B455E", 5, True, False),
            "bronze": ("#C78832", 5, True, False),
            "magma": ("#FF5A1F", 6, False, True),
            "leather": ("#543226", 4, False, False),
            "outline": ("#1A1524", 3, False, False),
        },
    )
    obs_r = ramps["obsidian"]
    brz_r = ramps["bronze"]
    mag_r = ramps["magma"]
    lea_r = ramps["leather"]
    out_col = ramps["outline"][0]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)

        # Heavy broad obsidian blade from (11, 21) -> (27, 5)
        for step in range(44):
            t = step / 43.0
            bx = 11.0 + 16.2 * t
            by = 21.0 - 16.2 * t
            half_w = 2.9 if t < 0.78 else 2.9 * (1.0 - (t - 0.78) / 0.24)
            # Serrated dragon teeth along blade edge
            notch = -0.55 if (0.18 < t < 0.75 and int(t * 14) % 2 == 1) else 0.0
            for oy in range(-4, 5):
                for ox in range(-4, 5):
                    px = int(round(bx + ox))
                    py = int(round(by + oy))
                    if not (1 <= px < 31 and 1 <= py < 31):
                        continue
                    perp = ((px - bx) + (py - by)) / math.sqrt(2.0)
                    along = ((px - bx) - (py - by)) / math.sqrt(2.0)
                    if abs(along) > 1.2 or abs(perp) > max(0.6, half_w + notch):
                        continue
                    gh = ((px * 59 + py * 83) & 7)
                    # Traveling magma wave periodic along blade length t
                    wave_dist = ((t - u) % 1.0)
                    wave_d = min(wave_dist, 1.0 - wave_dist)
                    flame_pulse = math.exp(-(wave_d ** 2) / 0.030)

                    if abs(perp) <= 0.85 and 0.04 < t < 0.86:
                        # Central molten fuller channel with surging bright magma wave
                        m_idx = int(round(_clamp(0.18 + 0.80 * flame_pulse, 0.0, 0.98) * (len(mag_r) - 1)))
                        _put_px(rgba, px, py, mag_r[m_idx])
                    elif perp < 0:
                        # Lit bevel plane with warm sub-pixel heat reflection near wave
                        if flame_pulse > 0.72 and abs(perp) <= 1.75:
                            _put_px(rgba, px, py, mag_r[2 if gh > 2 else 1])
                        else:
                            _put_px(rgba, px, py, obs_r[4 if gh > 1 else 3])
                    else:
                        if flame_pulse > 0.78 and abs(perp) <= 1.65:
                            _put_px(rgba, px, py, mag_r[1])
                        else:
                            _put_px(rgba, px, py, obs_r[2 if gh > 2 else 1])

        # Horned draconic bronze crossguard around (10.5, 21.5)
        for ox, oy in (
            (-3, -3), (-2, -2), (-1, -1), (0, 0), (1, 1), (2, 2), (3, 3),
            (-3, -4), (-2, -3), (2, 3), (3, 4), (-1, -2), (1, 2),
        ):
            _put_px(rgba, 10 + ox, 21 + oy, brz_r[4 if ox <= 0 else 2])
        _put_px(rgba, 10, 21, mag_r[5 if (fi % 2 == 0) else 4])

        # Wrapped dragon-leather grip & ember pommel
        for k in range(1, 6):
            gx = 10 - k
            gy = 21 + k
            _put_px(rgba, gx, gy, lea_r[3 if (k & 1) else 1])
            _put_px(rgba, gx - 1, gy, lea_r[2 if (k & 1) else 0])
            _put_px(rgba, gx, gy - 1, lea_r[2 if (k & 1) else 0])
        for ox, oy in ((0, 0), (-1, 1), (0, 1), (-1, 0)):
            _put_px(rgba, 4 + ox, 27 + oy, brz_r[3 if ox < 0 else 1])
        _put_px(rgba, 4, 27, mag_r[4])

        # Traveling external magma flame plume licking along the upper blade edge
        t_center = u
        fx_cx = 11.0 + 15.5 * t_center - 2.3
        fx_cy = 21.0 - 15.5 * t_center - 2.3
        for oy in range(-3, 4):
            for ox in range(-3, 4):
                px = int(round(fx_cx + ox))
                py = int(round(fx_cy + oy))
                if not (1 <= px < 31 and 1 <= py < 31):
                    continue
                d = math.hypot(ox * 0.9, oy * 0.9)
                if d <= 2.45 and rgba[py, px, 3] < 128:
                    idx = 5 if d < 0.95 else (3 if d < 1.75 else 1)
                    _put_px(rgba, px, py, mag_r[idx])
                    fx_mask[py, px] = True
        # Second companion ember lick offset by 0.5 cycle for smooth periodic travel
        t_c2 = (u + 0.5) % 1.0
        fx2_x = int(round(11.0 + 15.5 * t_c2 + 2.4))
        fx2_y = int(round(21.0 - 15.5 * t_c2 + 2.4))
        for ox, oy, idx in ((0, 0, 4), (1, 0, 2), (0, -1, 3)):
            px, py = fx2_x + ox, fx2_y + oy
            if 1 <= px < 31 and 1 <= py < 31 and rgba[py, px, 3] < 128:
                _put_px(rgba, px, py, mag_r[idx])
                fx_mask[py, px] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


def _render_seraph_feather_charm_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """Radiant white-gold seraph feather gently swaying with traveling golden radiance and dust."""
    ramps = _build_locked_ramps(
        engine,
        {
            "ivory": ("#DDE3F0", 6, False, False),
            "gold": ("#F0B938", 5, True, False),
            "radiance": ("#FFE47A", 5, False, True),
            "outline": ("#2C2942", 3, False, False),
        },
    )
    ivo_r = ramps["ivory"]
    gold_r = ramps["gold"]
    rad_r = ramps["radiance"]
    out_col = ramps["outline"][0]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)
        sway_base = math.sin(2.0 * math.pi * u)

        # Curved feather quill from bottom-left (7, 26) to top-right (26, 5)
        for step in range(48):
            t = step / 47.0
            # Tip sways slightly with progressive phase lag behind base
            lag_sway = 0.9 * (t ** 1.6) * math.sin(2.0 * math.pi * u - 1.1 * t)
            qx = 7.2 + 18.4 * t - 2.6 * math.sin(math.pi * t) + lag_sway
            qy = 26.0 - 20.4 * t - 1.6 * math.sin(math.pi * t) - 0.5 * lag_sway

            # Feather vane width envelope (tapers at stem and tip, split barb notches)
            if t < 0.14:
                vane_w = 0.75
            else:
                vt = (t - 0.14) / 0.86
                vane_w = 4.6 * (math.sin(math.pi * (vt ** 0.78)) ** 0.85)
                if int(vt * 11) in (3, 7) and abs((vt * 11) % 1.0 - 0.5) < 0.16:
                    vane_w *= 0.65

            wave_d = min((t - u) % 1.0, 1.0 - ((t - u) % 1.0))
            shimmer = math.exp(-(wave_d ** 2) / 0.028)

            for oy in range(-5, 6):
                for ox in range(-5, 6):
                    px = int(round(qx + ox))
                    py = int(round(qy + oy))
                    if not (1 <= px < 31 and 1 <= py < 31):
                        continue
                    perp = ((px - qx) + (py - qy)) / math.sqrt(2.0)
                    along = ((px - qx) - (py - qy)) / math.sqrt(2.0)
                    if abs(along) > 1.05 or abs(perp) > max(0.55, vane_w):
                        continue
                    gh = ((px * 47 + py * 73) & 7)
                    if abs(perp) <= 0.65:
                        # Golden quill rachis
                        _put_px(rgba, px, py, gold_r[4 if shimmer > 0.5 else 3])
                    elif t < 0.16:
                        _put_px(rgba, px, py, gold_r[3 if perp < 0 else 1])
                    else:
                        edge_f = abs(perp) / max(1.0, vane_w)
                        if shimmer > 0.58 and edge_f > 0.35:
                            _put_px(rgba, px, py, rad_r[4 if shimmer > 0.82 else 2])
                        elif perp < 0:
                            stop = 5 if (edge_f > 0.65 and shimmer > 0.3) else (4 if gh > 1 else 3)
                            _put_px(rgba, px, py, ivo_r[stop])
                        else:
                            stop = 2 if (edge_f < 0.55 and gh > 2) else 1
                            _put_px(rgba, px, py, ivo_r[stop])

        # Filigree golden charm clasp & mini halo ring at quill base (8, 25)
        for ox, oy in ((-1, -1), (0, -1), (1, 0), (0, 1), (-1, 0)):
            _put_px(rgba, 8 + ox, 25 + oy, gold_r[4 if oy <= 0 else 2])
        _put_px(rgba, 8, 25, rad_r[4 if sway_base >= 0 else 3])

        # Coherent traveling golden radiance ribbon gliding outside feather vane
        arc_head = (u * 360.0 - 95.0) % 360.0
        _draw_crescent_smear(
            rgba,
            16.5,
            15.0,
            9.5,
            12.6,
            arc_head - 78.0,
            arc_head + 12.0,
            [gold_r[2], gold_r[3], rad_r[2], rad_r[3], rad_r[4]],
            fx_mask,
            fi,
        )
        # Orbiting 1-2px golden dust sparks
        for off_deg, rad in ((32.0, 11.8), (195.0, 10.6)):
            a = math.radians(arc_head + off_deg)
            sx = int(round(16.5 + rad * math.cos(a)))
            sy = int(round(15.0 + rad * math.sin(a)))
            _put_px(rgba, sx, sy, rad_r[4])
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx, 32)] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


def _render_abyssal_scythe_reap_frames(
    engine: pp.OklabPaletteEngine, n_frames: int = 8
) -> List[np.ndarray]:
    """Spectral teal reaper scythe with wide curved crescent smear frame and soul-edge glint."""
    ramps = _build_locked_ramps(
        engine,
        {
            "abyss": ("#45516B", 5, True, False),
            "bone": ("#B5C2CC", 5, False, False),
            "spectral": ("#22E3C4", 6, False, True),
            "wrap": ("#2C2840", 4, False, False),
            "outline": ("#121726", 3, False, False),
        },
    )
    aby_r = ramps["abyss"]
    bone_r = ramps["bone"]
    spec_r = ramps["spectral"]
    wrap_r = ramps["wrap"]
    out_col = ramps["outline"][0]

    frames: List[np.ndarray] = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        rgba = np.zeros((32, 32, 4), dtype=np.uint8)
        fx_mask = np.zeros((32, 32), dtype=bool)

        # Long curved abyssal shaft from bottom-left (6, 28) -> upper-right collar (22, 8)
        def _pole_col(x: int, y: int, t: float) -> Tuple[int, int, int]:
            if int(t * 11) % 3 == 0:
                return bone_r[3 if (x + y < 32) else 1]
            return wrap_r[3 if ((x + y) & 1) == 0 else 1]

        _draw_thick_segment(rgba, 6.0, 28.0, 21.5, 9.0, 1.25, _pole_col)

        # Wicked curved crescent scythe blade sweeping left-downward from collar (22, 9) to tip (5, 13)
        glint_u = u
        for step in range(52):
            t = step / 51.0
            ang = math.radians(-22.0 - 132.0 * t)
            bx = 14.2 + 9.4 * math.cos(ang)
            by = 14.5 + 8.8 * math.sin(ang)
            blade_thick = 2.5 * (1.0 - 0.65 * (t ** 1.4))
            for oy in range(-3, 4):
                for ox in range(-3, 4):
                    px = int(round(bx + ox))
                    py = int(round(by + oy))
                    if not (1 <= px < 31 and 1 <= py < 31):
                        continue
                    d = math.hypot(px - bx, py - by)
                    if d > max(0.55, blade_thick):
                        continue
                    r_from_c = math.hypot(px - 14.2, py - 14.5)
                    gh = ((px * 51 + py * 97) & 7)
                    g_d = min((t - glint_u) % 1.0, 1.0 - ((t - glint_u) % 1.0))
                    g_glow = math.exp(-(g_d ** 2) / 0.025)

                    if r_from_c < 8.4:
                        # Glowing spectral teal inner reaping edge
                        s_idx = 5 if g_glow > 0.65 else (4 if g_glow > 0.25 else 3)
                        _put_px(rgba, px, py, spec_r[s_idx])
                    elif r_from_c < 9.8:
                        _put_px(rgba, px, py, aby_r[4 if gh > 2 else 3])
                    else:
                        _put_px(rgba, px, py, aby_r[2 if gh > 2 else 1])

        # Oxidized bone-silver collar binding at (21, 9)
        for ox, oy in ((-1, -1), (0, -1), (1, 0), (0, 1), (-1, 0), (0, 0)):
            _put_px(rgba, 21 + ox, 9 + oy, bone_r[4 if oy <= 0 else 2])
        _put_px(rgba, 21, 9, spec_r[4])

        # Wide spectral teal reaping crescent smear arc sweeping outside the scythe curve
        arc_head = (195.0 - u * 360.0) % 360.0
        _draw_crescent_smear(
            rgba,
            15.0,
            15.5,
            10.4,
            14.4,
            arc_head + 16.0,
            arc_head - 96.0,
            [aby_r[2], spec_r[1], spec_r[2], spec_r[4], spec_r[5]],
            fx_mask,
            fi,
        )
        # Crisp spectral glint sparks trailing the reap
        for off_deg, rad in ((-26.0, 12.8), (112.0, 12.0)):
            a = math.radians(arc_head + off_deg)
            sx = int(round(15.0 + rad * math.cos(a)))
            sy = int(round(15.5 + rad * math.sin(a)))
            _put_px(rgba, sx, sy, spec_r[5])
            fx_mask[_clamp_idx(sy, 32), _clamp_idx(sx, 32)] = True

        rgba = _apply_sel_outline(rgba, out_col, exclude_mask=fx_mask)
        frames.append(rgba)
    return frames


_SPRITE_RENDERERS: Dict[str, Callable[[pp.OklabPaletteEngine, int], List[np.ndarray]]] = {
    "kitsune_spirit_orb_2d": _render_kitsune_spirit_orb_frames,
    "solaris_katana_slash_2d": _render_solaris_katana_slash_frames,
    "frost_crystal_staff_2d": _render_frost_crystal_staff_frames,
    "dragon_ember_blade_2d": _render_dragon_ember_blade_frames,
    "seraph_feather_charm_2d": _render_seraph_feather_charm_frames,
    "abyssal_scythe_reap_2d": _render_abyssal_scythe_reap_frames,
}


def _composite_studio_tile(frame_rgba: np.ndarray, size: int = 384) -> Image.Image:
    """Upscale a 32x32 RGBA frame with crisp nearest-neighbor onto a neutral White Bento tile."""
    canvas = Image.new("RGB", (size, size), (244, 244, 246))
    draw = ImageDraw.Draw(canvas)
    pad = max(12, size // 16)
    draw.rectangle(
        [pad // 2, pad // 2, size - pad // 2 - 1, size - pad // 2 - 1],
        fill=(255, 255, 255),
        outline=(216, 220, 226),
        width=1,
    )
    inner_sz = max(32, ((size - 2 * pad) // 32) * 32)
    spr_img = Image.fromarray(frame_rgba, mode="RGBA").resize(
        (inner_sz, inner_sz), resample=Image.Resampling.NEAREST
    )
    ox = (size - inner_sz) // 2
    oy = (size - inner_sz) // 2
    canvas.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    return canvas


def _save_horizontal_contact_sheet(
    frames_rgba: Sequence[np.ndarray], out_path: Path, cell_size: int = 128
) -> None:
    """Save an 8-frame horizontal nearest-neighbor preview strip on a clean Bento grid."""
    n = len(frames_rgba)
    gap = 8
    pad = 12
    total_w = pad * 2 + n * cell_size + max(0, n - 1) * gap
    total_h = pad * 2 + cell_size
    sheet = Image.new("RGB", (total_w, total_h), (244, 244, 246))
    draw = ImageDraw.Draw(sheet)
    for idx, fr in enumerate(frames_rgba):
        x0 = pad + idx * (cell_size + gap)
        y0 = pad
        draw.rectangle(
            [x0, y0, x0 + cell_size - 1, y0 + cell_size - 1],
            fill=(255, 255, 255),
            outline=(216, 220, 226),
            width=1,
        )
        spr_sz = max(32, ((cell_size - 16) // 32) * 32)
        spr_img = Image.fromarray(fr, mode="RGBA").resize(
            (spr_sz, spr_sz), resample=Image.Resampling.NEAREST
        )
        ox = x0 + (cell_size - spr_sz) // 2
        oy = y0 + (cell_size - spr_sz) // 2
        sheet.paste(spr_img, (ox, oy), mask=spr_img.split()[3])
    sheet.save(out_path, format="PNG", optimize=True)


def animate_2d_pixel_sprite(
    sprite_id: str,
    out_dir: Union[str, Path],
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 384,
    emit_contact_sheet: bool = True,
    evaluate_judge: bool = True,
) -> Dict[str, Any]:
    """Generate a 32x32 vertical animated strip (.png + .png.mcmeta + showcase .gif) and judge score."""
    key = str(sprite_id).strip()
    if key not in _SPRITE_RENDERERS:
        valid = ", ".join(FLAGSHIP_2D_SPRITES)
        raise KeyError(f"Unknown 2D sprite '{sprite_id}'. Available: {valid}")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    n_frames = max(4, int(frames))
    ft = max(1, int(frametime))
    engine = pp.OklabPaletteEngine()

    frames_rgba = _SPRITE_RENDERERS[key](engine, n_frames)
    strip_rgba = np.concatenate(frames_rgba, axis=0)
    strip_img = Image.fromarray(strip_rgba, mode="RGBA")

    png_path = out_root / f"{key}.png"
    png_bytes = pp.encode_compressed_png_bytes(strip_img, allow_lossy_quantize=False)
    png_path.write_bytes(png_bytes)

    mcmeta_path = out_root / f"{key}.png.mcmeta"
    mcmeta_doc = {"animation": {"frametime": ft, "interpolate": False}}
    mcmeta_path.write_text(json.dumps(mcmeta_doc, indent=2) + "\n", encoding="utf-8")

    gif_path = out_root / f"{key}.gif"
    gif_frames = [_composite_studio_tile(fr, size=int(gif_size)) for fr in frames_rgba]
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

    sheet_path: Optional[Path] = None
    if emit_contact_sheet:
        sheet_path = out_root / f"{key}_sheet.png"
        _save_horizontal_contact_sheet(frames_rgba, sheet_path, cell_size=128)

    judge_report: Optional[Dict[str, Any]] = None
    if evaluate_judge:
        judge_report = omj.judge_2d_sprite_animation(png_path, mcmeta_path=mcmeta_path)

    return {
        "sprite_id": key,
        "frame_size": [32, 32],
        "frame_count": n_frames,
        "frametime_ticks": ft,
        "png_path": str(png_path),
        "mcmeta_path": str(mcmeta_path),
        "gif_path": str(gif_path),
        "contact_sheet_path": str(sheet_path) if sheet_path else None,
        "png_bytes": len(png_bytes),
        "gif_bytes": gif_path.stat().st_size,
        "judge": judge_report,
    }


def generate_flagship_2d_sprites(
    out_dir: Union[str, Path],
    frames: int = 8,
    frametime: int = 2,
    gif_size: int = 384,
) -> Dict[str, Any]:
    """Generate all 6 flagship 2D animated smear/sub-pixel showcase sprites and manifest_2d.json."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    sprites_out: Dict[str, Any] = {}
    scores: List[float] = []

    for sid in FLAGSHIP_2D_SPRITES:
        res = animate_2d_pixel_sprite(
            sid,
            out_root,
            frames=frames,
            frametime=frametime,
            gif_size=gif_size,
            emit_contact_sheet=True,
            evaluate_judge=True,
        )
        sprites_out[sid] = res
        if res["judge"] is not None:
            scores.append(float(res["judge"]["score"]))

    manifest = {
        "schema_version": "1.0",
        "out_dir": str(out_root),
        "sprite_count": len(sprites_out),
        "mean_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_score": round(float(min(scores)), 2) if scores else 0.0,
        "max_score": round(float(max(scores)), 2) if scores else 0.0,
        "sprites": sprites_out,
    }
    manifest_path = out_root / "manifest_2d.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


# ---------------------------------------------------------------------------
# 7. CLI Entrypoint
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Physics-driven Blockbench animation solver and 2D pixel-art smear animator."
    )
    parser.add_argument(
        "--generate-2d-showcase",
        type=str,
        default=None,
        help="Output directory for the 6 flagship 32x32 animated showcase sprites and manifest_2d.json.",
    )
    parser.add_argument(
        "--apply-rig",
        type=str,
        default=None,
        help="Input .bbmodel path to compile physics animations onto.",
    )
    parser.add_argument(
        "--archetype",
        type=str,
        default="biped_boss",
        help="Model archetype for --apply-rig.",
    )
    parser.add_argument(
        "--clip",
        type=str,
        default="all",
        help="Clip name (idle, walk, attack, death, or all) for --apply-rig.",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Output .bbmodel path for --apply-rig.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.generate_2d_showcase:
        manifest = generate_flagship_2d_sprites(args.generate_2d_showcase)
        print(
            json.dumps(
                {
                    "manifest_path": manifest["manifest_path"],
                    "sprite_count": manifest["sprite_count"],
                    "mean_score": manifest["mean_score"],
                    "min_score": manifest["min_score"],
                    "scores": {
                        k: v["judge"]["score"] for k, v in manifest["sprites"].items()
                    },
                },
                indent=2,
            )
        )
        return 0

    if args.apply_rig:
        in_path = Path(args.apply_rig)
        bb_doc = json.loads(in_path.read_text(encoding="utf-8"))
        updated = apply_physics_animation_rig(bb_doc, args.archetype, clip=args.clip)
        out_path = Path(args.out) if args.out else in_path
        out_path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote animated rig to {out_path} ({len(updated.get('animations', []))} clips)")
        return 0

    print("Specify --generate-2d-showcase <dir> or --apply-rig <file.bbmodel>.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

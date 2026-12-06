#!/usr/bin/env python3
"""Weighted Pose-to-Pose Bespoke Kinematics Engine (v12.0) for Blockbench .bbmodel assets.

Generates sparse authored pose-to-pose animations (6-18 keyframes per bone per clip,
20 TPS 0.05s tick snapping, catmullrom arcs + linear impacts/hitstops, 22-38% position
weight channels, 5-phase weighted combat, grounded hold-loop deaths, and progressive
phase-lagged secondary chains) across 14 distinct archetypes and 7 weapon styles.
"""

from __future__ import annotations

import argparse
import base64
import copy
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
import uuid
import zlib

import numpy as np


TICK_SEC = 0.05
MIN_CLIP_LENGTH = 0.20

ARCHETYPE_NAMES: Tuple[str, ...] = (
    "samurai_iaijutsu",
    "valkyrie_aerial_paladin",
    "elder_dragon_wyrm",
    "phoenix_raptor",
    "serpent_leviathan",
    "arachnid_queen",
    "clockwork_colossus",
    "wendigo_stalker",
    "kitsune_miko_dancer",
    "arcane_archmage_wraith",
    "quadruped_mount_pet",
    "plushie_chibi",
    "weapon_bespoke",
    "scene_prop_catapult",
)

WEAPON_STYLES: Tuple[str, ...] = (
    "greatsword",
    "katana",
    "scythe",
    "longbow",
    "daggers",
    "staff_totem_focus",
    "axe_halberd_pick",
)

_HITBOX_TOKENS: Tuple[str, ...] = (
    "hitbox",
    "subhitbox",
    "sub_hitbox",
    "b_hitbox",
    "collision",
    "bounding_box",
    "p_seat",
    "seat",
    "nametag",
    "locator",
    "camera",
    "ob_",
)

_VFX_TOKENS: Tuple[str, ...] = (
    "vfx",
    "ef_",
    "fx_",
    "aura",
    "beam",
    "breath",
    "trail",
    "shockwave",
    "sparkle",
    "particle",
    "slash_fx",
    "rune_float",
    "mote",
    "mist",
    "vapor",
)


def _det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"omnisamp.bespoke_v12.{seed}"))


def snap_tick(t: float, step: float = TICK_SEC) -> float:
    """Snap a timestamp in seconds to the nearest 20 TPS Minecraft tick (0.05s)."""
    if not math.isfinite(t):
        return 0.0
    snapped = round(round(float(t) / step) * step, 4)
    return 0.0 if abs(snapped) < 1e-6 else snapped


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _fmt_num(val: float, digits: int = 3) -> str:
    if not math.isfinite(val):
        return "0"
    v = round(float(val), digits)
    if abs(v) < 1e-5:
        return "0"
    if abs(v - round(v)) < 1e-4:
        return str(int(round(v)))
    return f"{v:.{digits}f}".rstrip("0").rstrip(".")


def _safe_float(val: Any, default: float = 0.0) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        f = float(val)
        return f if math.isfinite(f) else default
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return default
        try:
            f = float(s)
            return f if math.isfinite(f) else default
        except ValueError:
            return default
    return default


def _is_hitbox_name(name: str) -> bool:
    low = (name or "").strip().lower()
    return bool(low) and any(tok in low for tok in _HITBOX_TOKENS)


def _is_vfx_name(name: str) -> bool:
    low = (name or "").strip().lower()
    return bool(low) and any(tok in low for tok in _VFX_TOKENS)


def _detect_side(name: str) -> str:
    low = (name or "").strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9]+", low) if t]
    if (
        "right" in tokens
        or "r" in tokens
        or low.startswith(("fr_", "br_", "r_", "right_"))
        or low.endswith(("_r", "_right"))
        or "_r_" in low
        or re.search(r"(?:^|_)r[0-9]+(?:$|_)", low) is not None
    ):
        return "R"
    if (
        "left" in tokens
        or "l" in tokens
        or low.startswith(("fl_", "bl_", "l_", "left_"))
        or low.endswith(("_l", "_left"))
        or "_l_" in low
        or re.search(r"(?:^|_)l[0-9]+(?:$|_)", low) is not None
    ):
        return "L"
    return ""


def _extract_index(name: str) -> int:
    m = re.search(r"(\d+)(?!.*\d)", name or "")
    if m:
        return int(m.group(1))
    low = (name or "").lower()
    for word, idx in (
        ("base", 0),
        ("root", 0),
        ("inner", 1),
        ("upper", 1),
        ("top", 1),
        ("mid", 2),
        ("middle", 2),
        ("lower", 3),
        ("outer", 3),
        ("hem", 4),
        ("tip", 5),
        ("end", 5),
    ):
        if word in low:
            return idx
    return 0


def _lerp3(
    a: Tuple[float, float, float],
    b: Tuple[float, float, float],
    u: float,
) -> Tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def _add3(
    a: Tuple[float, float, float],
    b: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _scale3(
    a: Tuple[float, float, float],
    s: float,
) -> Tuple[float, float, float]:
    return (a[0] * s, a[1] * s, a[2] * s)


# ---------------------------------------------------------------------------
# 1. Sparse Authored Pose-to-Pose Keyframe Builder (PoseTrack, ClipBuilder)
# ---------------------------------------------------------------------------


@dataclass
class BoneRef:
    """Resolved bone reference from a .bbmodel hierarchy."""

    uuid: str
    name: str
    parent_uuid: str = ""
    children_uuids: List[str] = field(default_factory=list)
    element_uuids: List[str] = field(default_factory=list)
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    depth: int = 0
    side: str = ""


class PoseTrack:
    """Sparse authored pose track for a single bone across rotation, position, scale."""

    def __init__(self, bone: BoneRef, clip_length: float) -> None:
        self.bone = bone
        self.clip_length = max(MIN_CLIP_LENGTH, snap_tick(clip_length))
        # channel -> time_snapped -> (vec3, interpolation)
        self._channels: Dict[str, Dict[float, Tuple[Tuple[float, float, float], str]]] = {
            "rotation": {},
            "position": {},
            "scale": {},
        }

    def _put(
        self,
        channel: str,
        t: float,
        vec: Sequence[float],
        interp: str = "catmullrom",
    ) -> "PoseTrack":
        ts = _clamp(snap_tick(t), 0.0, self.clip_length)
        mode = interp if interp in ("catmullrom", "linear", "step") else "catmullrom"
        self._channels[channel][ts] = (
            (float(vec[0]), float(vec[1]), float(vec[2])),
            mode,
        )
        return self

    def rot(
        self,
        t: float,
        rx: float,
        ry: float,
        rz: float,
        interp: str = "catmullrom",
    ) -> "PoseTrack":
        return self._put("rotation", t, (rx, ry, rz), interp)

    def pos(
        self,
        t: float,
        px: float,
        py: float,
        pz: float,
        interp: str = "catmullrom",
    ) -> "PoseTrack":
        return self._put("position", t, (px, py, pz), interp)

    def scale(
        self,
        t: float,
        sx: float,
        sy: float,
        sz: float,
        interp: str = "catmullrom",
    ) -> "PoseTrack":
        return self._put("scale", t, (sx, sy, sz), interp)

    def pose(
        self,
        t: float,
        *,
        rot: Optional[Sequence[float]] = None,
        pos: Optional[Sequence[float]] = None,
        scale: Optional[Sequence[float]] = None,
        interp: str = "catmullrom",
    ) -> "PoseTrack":
        if rot is not None:
            self.rot(t, rot[0], rot[1], rot[2], interp=interp)
        if pos is not None:
            self.pos(t, pos[0], pos[1], pos[2], interp=interp)
        if scale is not None:
            self.scale(t, scale[0], scale[1], scale[2], interp=interp)
        return self

    def hold(
        self,
        t_start: float,
        t_end: float,
        *,
        rot: Optional[Sequence[float]] = None,
        pos: Optional[Sequence[float]] = None,
        scale: Optional[Sequence[float]] = None,
        interp: str = "linear",
        tremor_rot: Optional[Sequence[float]] = None,
        tremor_pos: Optional[Sequence[float]] = None,
    ) -> "PoseTrack":
        """Author a crisp hitstop plateau with optional mid-hold micro-tremor."""
        ts = _clamp(snap_tick(t_start), 0.0, self.clip_length)
        te = _clamp(snap_tick(t_end), ts, self.clip_length)
        self.pose(ts, rot=rot, pos=pos, scale=scale, interp=interp)
        if te - ts >= 0.095 and (tremor_rot is not None or tremor_pos is not None):
            tm = snap_tick(0.5 * (ts + te))
            if ts < tm < te:
                m_rot = (
                    (rot[0] + tremor_rot[0], rot[1] + tremor_rot[1], rot[2] + tremor_rot[2])
                    if (rot is not None and tremor_rot is not None)
                    else rot
                )
                m_pos = (
                    (pos[0] + tremor_pos[0], pos[1] + tremor_pos[1], pos[2] + tremor_pos[2])
                    if (pos is not None and tremor_pos is not None)
                    else pos
                )
                self.pose(tm, rot=m_rot, pos=m_pos, scale=scale, interp="linear")
        self.pose(te, rot=rot, pos=pos, scale=scale, interp=interp)
        return self

    def eval_channel(
        self,
        channel: str,
        t: float,
        is_loop: bool = False,
    ) -> Tuple[float, float, float]:
        """Evaluate this track smoothly at arbitrary time t (used for chain phase lag)."""
        entries = sorted(self._channels[channel].items(), key=lambda kv: kv[0])
        default_v = 1.0 if channel == "scale" else 0.0
        default_vec = (default_v, default_v, default_v)
        if not entries:
            return default_vec
        if len(entries) == 1:
            return entries[0][1][0]
        if is_loop and self.clip_length > 1e-6:
            t = t % self.clip_length
        else:
            t = _clamp(t, entries[0][0], entries[-1][0])
        if t <= entries[0][0]:
            return entries[0][1][0]
        if t >= entries[-1][0]:
            return entries[-1][1][0]

        idx = 0
        for i in range(len(entries) - 1):
            if entries[i][0] <= t <= entries[i + 1][0]:
                idx = i
                break
        t1, (v1, m1) = entries[idx]
        t2, (v2, m2) = entries[idx + 1]
        span = t2 - t1
        if span <= 1e-9:
            return v1
        u = (t - t1) / span
        if m1 == "step":
            return v1
        if m1 == "catmullrom" or m2 == "catmullrom":
            n = len(entries)
            v0 = entries[idx - 1][1][0] if idx > 0 else (entries[-2][1][0] if is_loop and n >= 3 else v1)
            v3 = entries[idx + 2][1][0] if idx + 2 < n else (entries[1][1][0] if is_loop and n >= 3 else v2)
            u2 = u * u
            u3 = u2 * u
            return tuple(
                0.5
                * (
                    (2.0 * v1[c])
                    + (-v0[c] + v2[c]) * u
                    + (2.0 * v0[c] - 5.0 * v1[c] + 4.0 * v2[c] - v3[c]) * u2
                    + (-v0[c] + 3.0 * v1[c] - 3.0 * v2[c] + v3[c]) * u3
                )
                for c in range(3)
            )
        return _lerp3(v1, v2, u)

    def close_loop(self) -> None:
        """Ensure exact loop closure (t=0 matches t=clip_length) on populated channels."""
        for ch, cmap in self._channels.items():
            if not cmap:
                continue
            times = sorted(cmap.keys())
            if 0.0 not in cmap:
                v0 = self.eval_channel(ch, 0.0, is_loop=True)
                cmap[0.0] = (v0, cmap[times[0]][1])
            end_t = self.clip_length
            cmap[end_t] = (cmap[0.0][0], cmap[0.0][1])

    def has_keys(self) -> bool:
        return any(bool(cmap) for cmap in self._channels.values())

    def channel_times(self, channel: str) -> List[float]:
        return sorted(self._channels[channel].keys())

    def to_animator(self, seed_prefix: str) -> Dict[str, Any]:
        kfs: List[Dict[str, Any]] = []
        for ch in ("position", "rotation", "scale"):
            for t in sorted(self._channels[ch].keys()):
                vec, interp = self._channels[ch][t]
                kfs.append(
                    {
                        "channel": ch,
                        "data_points": [
                            {
                                "x": _fmt_num(vec[0]),
                                "y": _fmt_num(vec[1]),
                                "z": _fmt_num(vec[2]),
                            }
                        ],
                        "uuid": _det_uuid(
                            f"kf:{seed_prefix}:{self.bone.uuid}:{ch}:{t:.3f}:"
                            f"{vec[0]:.2f}:{vec[1]:.2f}:{vec[2]:.2f}"
                        ),
                        "time": t,
                        "color": -1,
                        "interpolation": interp,
                    }
                )
        return {
            "name": self.bone.name,
            "type": "bone",
            "keyframes": kfs,
        }


class ClipBuilder:
    """High-level sparse pose-to-pose clip builder emitting Blockbench .bbmodel clips."""

    def __init__(
        self,
        name: str,
        length: float,
        loop: str = "once",
        *,
        archetype: str = "",
    ) -> None:
        self.name = str(name)
        self.length = max(MIN_CLIP_LENGTH, snap_tick(length))
        self.loop = loop if loop in ("loop", "once", "hold") else "once"
        self.archetype = archetype
        self._tracks: Dict[str, PoseTrack] = {}

    @property
    def is_loop(self) -> bool:
        return self.loop == "loop"

    def track(self, bone: Optional[BoneRef]) -> Optional[PoseTrack]:
        if bone is None:
            return None
        tr = self._tracks.get(bone.uuid)
        if tr is None:
            tr = PoseTrack(bone, self.length)
            self._tracks[bone.uuid] = tr
        return tr

    def rot(
        self,
        bone: Optional[BoneRef],
        t: float,
        rx: float,
        ry: float,
        rz: float,
        interp: str = "catmullrom",
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            tr.rot(t, rx, ry, rz, interp=interp)
        return self

    def pos(
        self,
        bone: Optional[BoneRef],
        t: float,
        px: float,
        py: float,
        pz: float,
        interp: str = "catmullrom",
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            tr.pos(t, px, py, pz, interp=interp)
        return self

    def scale(
        self,
        bone: Optional[BoneRef],
        t: float,
        sx: float,
        sy: float,
        sz: float,
        interp: str = "catmullrom",
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            tr.scale(t, sx, sy, sz, interp=interp)
        return self

    def pose(
        self,
        bone: Optional[BoneRef],
        t: float,
        *,
        rot: Optional[Sequence[float]] = None,
        pos: Optional[Sequence[float]] = None,
        scale: Optional[Sequence[float]] = None,
        interp: str = "catmullrom",
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            tr.pose(t, rot=rot, pos=pos, scale=scale, interp=interp)
        return self

    def hold(
        self,
        bone: Optional[BoneRef],
        t_start: float,
        t_end: float,
        *,
        rot: Optional[Sequence[float]] = None,
        pos: Optional[Sequence[float]] = None,
        scale: Optional[Sequence[float]] = None,
        interp: str = "linear",
        tremor_rot: Optional[Sequence[float]] = None,
        tremor_pos: Optional[Sequence[float]] = None,
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            tr.hold(
                t_start,
                t_end,
                rot=rot,
                pos=pos,
                scale=scale,
                interp=interp,
                tremor_rot=tremor_rot,
                tremor_pos=tremor_pos,
            )
        return self

    def rot_keys(
        self,
        bone: Optional[BoneRef],
        keyframes: Sequence[Tuple[float, Tuple[float, float, float], str]],
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            for t, vec, mode in keyframes:
                tr.rot(t, vec[0], vec[1], vec[2], interp=mode)
        return self

    def pos_keys(
        self,
        bone: Optional[BoneRef],
        keyframes: Sequence[Tuple[float, Tuple[float, float, float], str]],
    ) -> "ClipBuilder":
        tr = self.track(bone)
        if tr is not None:
            for t, vec, mode in keyframes:
                tr.pos(t, vec[0], vec[1], vec[2], interp=mode)
        return self

    def propagate_chain(
        self,
        chain: Sequence[BoneRef],
        driver_track: Optional[PoseTrack] = None,
        *,
        lag_step: float = 0.10,
        amp_growth: float = 1.18,
        axis_weights: Tuple[float, float, float] = (1.0, 1.0, 1.0),
        base_bias: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        max_deg: float = 65.0,
        start_index: int = 0,
        fallback_times: Optional[Sequence[float]] = None,
        fallback_fn: Optional[Callable[[float, int], Tuple[float, float, float]]] = None,
        add_draft_pos: bool = True,
    ) -> "ClipBuilder":
        """Author progressive phase-lagged follow-through down a multi-segment bone chain.

        Each distal bone lags its parent by lag_step seconds (typically 0.10-0.18s)
        with controlled amplitude growth while maintaining sparse keyframe cadence.
        """
        if not chain:
            return self

        if driver_track is None and chain:
            driver_track = self._tracks.get(chain[0].uuid)

        use_driver = driver_track is not None and bool(driver_track.channel_times("rotation"))
        base_times: List[float] = (
            driver_track.channel_times("rotation")
            if use_driver and driver_track is not None
            else [snap_tick(t) for t in (fallback_times or _even_sparse_times(self.length, 6))]
        )

        # Keep authored cadence sparse (at most 10 timestamps per segment).
        if len(base_times) > 10:
            idxs = [round(i * (len(base_times) - 1) / 9.0) for i in range(10)]
            base_times = sorted(set(base_times[i] for i in idxs))

        for seg_idx in range(start_index, len(chain)):
            bone = chain[seg_idx]
            tr = self.track(bone)
            if tr is None:
                continue
            step_i = seg_idx - start_index + (1 if (use_driver and driver_track is not None and driver_track.bone.uuid != bone.uuid) else 0)
            if use_driver and driver_track is not None and driver_track.bone.uuid == bone.uuid:
                continue
            lag = lag_step * max(1, step_i)
            gain = min(2.1, amp_growth ** max(0, step_i - 1))

            if self.is_loop:
                sample_ts = sorted(set([0.0, self.length] + [snap_tick((t + lag) % self.length) for t in base_times]))
            else:
                shifted = [min(self.length, snap_tick(t + lag)) for t in base_times]
                sample_ts = sorted(set([0.0, self.length] + shifted))

            # Trim excessive near-duplicate ticks to preserve sparse authored clarity.
            pruned: List[float] = []
            for t in sample_ts:
                if not pruned or (t - pruned[-1]) >= 0.095 or t in (0.0, self.length):
                    pruned.append(t)

            for k_i, t in enumerate(pruned):
                if use_driver and driver_track is not None:
                    src_t = (t - lag) % self.clip_length_safe() if self.is_loop else max(0.0, t - lag)
                    raw = driver_track.eval_channel("rotation", src_t, is_loop=self.is_loop)
                elif fallback_fn is not None:
                    src_t = (t - lag) % self.clip_length_safe() if self.is_loop else max(0.0, t - lag)
                    raw = fallback_fn(src_t, seg_idx)
                else:
                    raw = (0.0, 0.0, 0.0)

                rx = _clamp(raw[0] * axis_weights[0] * gain + base_bias[0], -max_deg, max_deg)
                ry = _clamp(raw[1] * axis_weights[1] * gain + base_bias[1], -max_deg, max_deg)
                rz = _clamp(raw[2] * axis_weights[2] * gain + base_bias[2], -max_deg, max_deg)
                tr.rot(t, rx, ry, rz, interp="catmullrom")
                if add_draft_pos and seg_idx == start_index and (k_i % 2 == 0 or k_i == len(pruned) - 1):
                    # Subtle cloth/tail aerodynamic draft translation at the chain anchor.
                    tr.pos(
                        t,
                        _clamp(ry * 0.015, -0.5, 0.5),
                        _clamp(-abs(rx) * 0.012 + 0.15, -0.4, 0.5),
                        _clamp(rx * 0.015, -0.5, 0.6),
                        interp="catmullrom",
                    )

        return self

    def clip_length_safe(self) -> float:
        return max(MIN_CLIP_LENGTH, self.length)

    def add_weighted_combat_5phase(
        self,
        rig: "RigMap",
        *,
        antic_t: float,
        strike_dur: float = 0.12,
        hitstop_dur: float = 0.12,
        follow_t: Optional[float] = None,
        antic_z: float = 2.4,
        crouch_y: float = -2.0,
        lunge_z: float = -5.0,
        lunge_y: float = -0.6,
        torso_coil: Tuple[float, float, float] = (14.0, -34.0, -6.0),
        torso_strike: Tuple[float, float, float] = (-22.0, 46.0, 8.0),
        arm_r_coil: Tuple[float, float, float] = (-115.0, -28.0, 22.0),
        arm_r_strike: Tuple[float, float, float] = (48.0, 32.0, -18.0),
        arm_l_coil: Tuple[float, float, float] = (-42.0, 22.0, -26.0),
        arm_l_strike: Tuple[float, float, float] = (28.0, -24.0, 18.0),
        weapon_coil: Tuple[float, float, float] = (-38.0, -14.0, 12.0),
        weapon_strike: Tuple[float, float, float] = (54.0, 16.0, -14.0),
        tremor_deg: float = 2.0,
        tremor_pos: float = 0.25,
    ) -> Tuple[float, float, float, float]:
        """Author canonical 5-phase weighted combat across core body, limbs, weapon, and chains.

        Phases:
        1. Anticipation Recoil (0 -> t_antic): Z pullback, Y crouch, torso coil.
        2. Explosive Lunge (t_antic -> t_strike, 0.10-0.15s): forward Z surge + weapon whip.
        3. Hitstop Plateau (t_strike -> t_hold_end, 0.08-0.16s): linear hold + micro-tremor.
        4. Phase-Lagged Follow-Through (t_hold_end -> t_follow): overshoot + lagged secondary chains.
        5. Recovery (t_follow -> length): smooth return to neutral stance.
        """
        t_antic = snap_tick(_clamp(antic_t, 0.20, self.length * 0.45))
        s_dur = snap_tick(_clamp(strike_dur, 0.10, 0.15))
        h_dur = snap_tick(_clamp(hitstop_dur, 0.10, 0.16))
        t_strike = snap_tick(t_antic + s_dur)
        t_hold_end = snap_tick(min(self.length - 0.30, t_strike + h_dur))
        t_follow = snap_tick(
            follow_t if follow_t is not None else min(self.length - 0.15, t_hold_end + 0.25)
        )
        t_end = self.length

        root = rig.root
        pelvis = rig.pelvis
        torso = rig.torso
        head = rig.head

        # 1-5 on root/pelvis position & hip twist
        weight_bone = root or pelvis
        if weight_bone is not None:
            self.pos(weight_bone, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(weight_bone, t_antic, 0.4, crouch_y, antic_z, "catmullrom")
            self.hold(
                weight_bone,
                t_strike,
                t_hold_end,
                pos=(-0.3, lunge_y, lunge_z),
                interp="linear",
                tremor_pos=(tremor_pos, -tremor_pos * 0.8, -tremor_pos),
            )
            self.pos(weight_bone, t_follow, -0.2, lunge_y * 0.4, lunge_z * 0.45, "catmullrom")
            self.pos(weight_bone, t_end, 0.0, 0.0, 0.0, "catmullrom")

            self.rot(weight_bone, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(weight_bone, t_antic, 6.0, torso_coil[1] * 0.35, -3.0, "catmullrom")
            self.hold(
                weight_bone,
                t_strike,
                t_hold_end,
                rot=(-8.0, torso_strike[1] * 0.35, 4.0),
                interp="linear",
                tremor_rot=(1.0, -1.2, 0.8),
            )
            self.rot(weight_bone, t_follow, -4.0, torso_strike[1] * 0.22, 2.0, "catmullrom")
            self.rot(weight_bone, t_end, 0.0, 0.0, 0.0, "catmullrom")

        if pelvis is not None and pelvis != weight_bone:
            self.pos(pelvis, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(pelvis, t_antic, 0.0, crouch_y * 0.35, antic_z * 0.25, "catmullrom")
            self.hold(pelvis, t_strike, t_hold_end, pos=(0.0, -0.5, -0.9), interp="linear")
            self.pos(pelvis, t_follow, 0.0, -0.2, -0.3, "catmullrom")
            self.pos(pelvis, t_end, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(pelvis, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(pelvis, t_antic, 8.0, torso_coil[1] * 0.4, -4.0, "catmullrom")
            self.hold(pelvis, t_strike, t_hold_end, rot=(-10.0, torso_strike[1] * 0.4, 4.0), interp="linear")
            self.rot(pelvis, t_follow, -5.0, torso_strike[1] * 0.2, 2.0, "catmullrom")
            self.rot(pelvis, t_end, 0.0, 0.0, 0.0, "catmullrom")

        if torso is not None and torso != weight_bone:
            # Hip/pelvis initiates rotation; torso lags by 1 tick (0.05s) on whip & follow-through.
            t_t_antic = snap_tick(min(t_strike - 0.05, t_antic + 0.05))
            t_t_strike = snap_tick(min(t_hold_end, t_strike + 0.05))
            t_t_hold = snap_tick(min(t_end - 0.15, t_hold_end + 0.05))
            t_torso_follow = snap_tick(min(t_end - 0.10, t_follow + 0.10))
            self.pos(torso, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(torso, t_t_antic, 0.0, -0.5, 0.5, "catmullrom")
            self.hold(torso, t_t_strike, t_t_hold, pos=(0.0, 0.3, -0.8), interp="linear")
            self.pos(torso, t_end, 0.0, 0.0, 0.0, "catmullrom")

            self.rot(torso, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(torso, t_t_antic, *torso_coil, interp="catmullrom")
            self.hold(
                torso,
                t_t_strike,
                t_t_hold,
                rot=torso_strike,
                interp="linear",
                tremor_rot=(tremor_deg, -tremor_deg, tremor_deg * 0.6),
            )
            self.rot(
                torso,
                t_torso_follow,
                torso_strike[0] * 1.12,
                torso_strike[1] * 1.08,
                torso_strike[2] * 1.10,
                interp="catmullrom",
            )
            self.rot(torso, t_end, 0.0, 0.0, 0.0, "catmullrom")

        # Head counter-tracks target with slight lag behind torso
        if head is not None:
            t_h_antic = snap_tick(min(t_strike - 0.05, t_antic + 0.05))
            t_h_follow = snap_tick(min(t_end - 0.10, t_follow + 0.10))
            self.rot(head, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(head, t_h_antic, -10.0, -torso_coil[1] * 0.55, 5.0, "catmullrom")
            self.hold(
                head,
                t_strike,
                t_hold_end,
                rot=(12.0, -torso_strike[1] * 0.45, -6.0),
                interp="linear",
            )
            self.rot(head, t_h_follow, 16.0, -torso_strike[1] * 0.30, -8.0, "catmullrom")
            self.rot(head, t_end, 0.0, 0.0, 0.0, "catmullrom")

        # Striking right arm + forearm
        if rig.arm_r is not None:
            self.pos(rig.arm_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.arm_r, t_antic, -0.6, 0.8, 1.4, "catmullrom")
            self.hold(rig.arm_r, t_strike, t_hold_end, pos=(0.6, -0.5, -2.2), interp="linear")
            self.pos(rig.arm_r, t_follow, 0.4, -0.3, -1.0, "catmullrom")
            self.pos(rig.arm_r, t_end, 0.0, 0.0, 0.0, "catmullrom")

            self.rot(rig.arm_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.arm_r, t_antic, *arm_r_coil, interp="catmullrom")
            self.hold(
                rig.arm_r,
                t_strike,
                t_hold_end,
                rot=arm_r_strike,
                interp="linear",
                tremor_rot=(tremor_deg * 1.1, tremor_deg, -tremor_deg),
            )
            self.rot(
                rig.arm_r,
                t_follow,
                arm_r_strike[0] * 1.12,
                arm_r_strike[1] * 1.08,
                arm_r_strike[2] * 1.10,
                interp="catmullrom",
            )
            self.rot(rig.arm_r, t_end, 0.0, 0.0, 0.0, "catmullrom")

        if rig.forearm_r is not None:
            t_fa_f = snap_tick(min(t_end - 0.05, t_follow + 0.05))
            self.rot(rig.forearm_r, 0.0, -12.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.forearm_r, t_antic, -42.0, 12.0, 8.0, "catmullrom")
            self.hold(rig.forearm_r, t_strike, t_hold_end, rot=(-8.0, -16.0, -12.0), interp="linear")
            self.rot(rig.forearm_r, t_fa_f, -18.0, -22.0, -15.0, "catmullrom")
            self.rot(rig.forearm_r, t_end, -12.0, 0.0, 0.0, "catmullrom")

        # Off-hand counter-balance arm
        if rig.arm_l is not None:
            self.pos(rig.arm_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.arm_l, t_antic, 0.5, 0.4, -0.8, "catmullrom")
            self.hold(rig.arm_l, t_strike, t_hold_end, pos=(-0.5, -0.4, 1.2), interp="linear")
            self.pos(rig.arm_l, t_end, 0.0, 0.0, 0.0, "catmullrom")

            self.rot(rig.arm_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.arm_l, t_antic, *arm_l_coil, interp="catmullrom")
            self.hold(rig.arm_l, t_strike, t_hold_end, rot=arm_l_strike, interp="linear")
            self.rot(rig.arm_l, t_follow, arm_l_strike[0] * 1.1, arm_l_strike[1], arm_l_strike[2], "catmullrom")
            self.rot(rig.arm_l, t_end, 0.0, 0.0, 0.0, "catmullrom")

        if rig.forearm_l is not None:
            self.rot(rig.forearm_l, 0.0, -10.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.forearm_l, t_antic, -28.0, -8.0, -6.0, "catmullrom")
            self.hold(rig.forearm_l, t_strike, t_hold_end, rot=(-16.0, 10.0, 8.0), interp="linear")
            self.rot(rig.forearm_l, t_end, -10.0, 0.0, 0.0, "catmullrom")

        # Weapon whip with crisp hitstop tremor
        if rig.weapon_main is not None:
            t_w_f = snap_tick(min(t_end - 0.05, t_follow + 0.05))
            self.pos(rig.weapon_main, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.weapon_main, t_antic, 0.0, 0.6, 0.9, "catmullrom")
            self.hold(rig.weapon_main, t_strike, t_hold_end, pos=(0.0, -0.4, -1.6), interp="linear")
            self.pos(rig.weapon_main, t_end, 0.0, 0.0, 0.0, "catmullrom")

            self.rot(rig.weapon_main, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.weapon_main, t_antic, *weapon_coil, interp="catmullrom")
            self.hold(
                rig.weapon_main,
                t_strike,
                t_hold_end,
                rot=weapon_strike,
                interp="linear",
                tremor_rot=(tremor_deg * 1.4, -tremor_deg, tremor_deg),
            )
            self.rot(
                rig.weapon_main,
                t_w_f,
                weapon_strike[0] * 1.14,
                weapon_strike[1] * 1.1,
                weapon_strike[2] * 1.12,
                interp="catmullrom",
            )
            self.rot(rig.weapon_main, t_end, 0.0, 0.0, 0.0, "catmullrom")

        # Legs brace & lunge-plant
        if rig.leg_l is not None:
            self.pos(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.leg_l, t_antic, 0.0, 0.6, -1.0, "catmullrom")
            self.hold(rig.leg_l, t_strike, t_hold_end, pos=(0.0, 0.4, -2.4), interp="linear")
            self.pos(rig.leg_l, t_end, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.leg_l, t_antic, -24.0, -8.0, -4.0, "catmullrom")
            self.hold(rig.leg_l, t_strike, t_hold_end, rot=(-36.0, 6.0, -5.0), interp="linear")
            self.rot(rig.leg_l, t_end, 0.0, 0.0, 0.0, "catmullrom")

        if rig.leg_r is not None:
            self.pos(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.leg_r, t_antic, 0.0, 0.3, 1.2, "catmullrom")
            self.hold(rig.leg_r, t_strike, t_hold_end, pos=(0.0, 0.0, 2.2), interp="linear")
            self.pos(rig.leg_r, t_end, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.leg_r, t_antic, 26.0, 10.0, 4.0, "catmullrom")
            self.hold(rig.leg_r, t_strike, t_hold_end, rot=(34.0, -8.0, 6.0), interp="linear")
            self.rot(rig.leg_r, t_end, 0.0, 0.0, 0.0, "catmullrom")

        # Progressive phase-lagged follow-through on all secondary chains
        driver = self._tracks.get((torso or pelvis or root).uuid) if (torso or pelvis or root) else None
        for cape in rig.cape_chains:
            self.propagate_chain(
                cape,
                driver_track=driver,
                lag_step=0.12,
                amp_growth=1.24,
                axis_weights=(0.85, 0.70, 0.65),
                base_bias=(14.0, 0.0, 0.0),
            )
        for tail in rig.tail_chains:
            self.propagate_chain(
                tail,
                driver_track=driver,
                lag_step=0.11,
                amp_growth=1.20,
                axis_weights=(0.65, 0.90, 0.55),
            )
        for hair in rig.hair_chains:
            self.propagate_chain(
                hair,
                driver_track=driver,
                lag_step=0.10,
                amp_growth=1.18,
                axis_weights=(0.75, 0.65, 0.55),
                base_bias=(8.0, 0.0, 0.0),
            )
        if rig.wing_l_chain:
            self.propagate_chain(
                rig.wing_l_chain,
                driver_track=driver,
                lag_step=0.10,
                amp_growth=1.16,
                axis_weights=(0.55, 0.85, 0.60),
                base_bias=(0.0, -18.0, -10.0),
            )
        if rig.wing_r_chain:
            self.propagate_chain(
                rig.wing_r_chain,
                driver_track=driver,
                lag_step=0.10,
                amp_growth=1.16,
                axis_weights=(0.55, -0.85, -0.60),
                base_bias=(0.0, 18.0, 10.0),
            )

        return (t_antic, t_strike, t_hold_end, t_follow)

    def add_grounded_death(
        self,
        rig: "RigMap",
        *,
        style: str = "forward_kneel",
        drop_scale: float = 1.0,
    ) -> "ClipBuilder":
        """Author a grounded 1.8s-2.8s hold-loop collapse with 1 damped settle bounce."""
        self.loop = "hold"
        L = self.length
        t_stagger = snap_tick(L * 0.18)
        t_kneel = snap_tick(L * 0.42)
        t_fall = snap_tick(L * 0.62)
        t_impact = snap_tick(L * 0.72)
        t_bounce = snap_tick(L * 0.80)
        t_settle = snap_tick(L * 0.88)

        ground_drop = -_clamp(rig.ground_drop_y * drop_scale, 5.5, 18.0)
        mid_drop = round(ground_drop * 0.48, 2)
        bounce_y = round(ground_drop + abs(ground_drop) * 0.12, 2)

        weight = rig.root or rig.pelvis
        pitch_sign = 1.0
        roll_final = 0.0
        if style == "backward_flop":
            pitch_sign = -1.0
        elif style == "side_roll":
            pitch_sign = 0.35
            roll_final = 82.0
        elif style == "aerial_plummet":
            mid_drop = round(ground_drop * 0.25, 2)

        if weight is not None:
            self.pos(weight, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(weight, t_stagger, 0.5, -1.2, 1.4, "catmullrom")
            self.pos(weight, t_kneel, -0.4, mid_drop, 0.6, "catmullrom")
            self.pos(weight, t_impact, 0.0, ground_drop, -1.8 * pitch_sign, "linear")
            self.pos(weight, t_bounce, 0.0, bounce_y, -2.1 * pitch_sign, "catmullrom")
            self.pos(weight, t_settle, 0.0, ground_drop, -2.2 * pitch_sign, "linear")
            self.pos(weight, L, 0.0, ground_drop, -2.2 * pitch_sign, "linear")

            final_rx = 84.0 * pitch_sign
            self.rot(weight, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(weight, t_stagger, -14.0 * pitch_sign, 6.0, -5.0, "catmullrom")
            self.rot(weight, t_kneel, 22.0 * pitch_sign, -4.0, roll_final * 0.3, "catmullrom")
            self.rot(weight, t_impact, final_rx, 0.0, roll_final, "linear")
            self.rot(weight, t_bounce, final_rx - 8.0 * pitch_sign, 0.0, roll_final * 0.92, "catmullrom")
            self.rot(weight, t_settle, final_rx, 0.0, roll_final, "linear")
            self.rot(weight, L, final_rx, 0.0, roll_final, "linear")

        if rig.torso is not None and rig.torso != weight:
            self.rot(rig.torso, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.torso, t_stagger, -18.0, 8.0, -6.0, "catmullrom")
            self.rot(rig.torso, t_kneel, 32.0 * pitch_sign, -5.0, 4.0, "catmullrom")
            self.rot(rig.torso, t_impact, 16.0 * pitch_sign, 0.0, 5.0, "linear")
            self.rot(rig.torso, t_bounce, 10.0 * pitch_sign, 0.0, 3.0, "catmullrom")
            self.rot(rig.torso, t_settle, 14.0 * pitch_sign, 0.0, 4.0, "linear")
            self.rot(rig.torso, L, 14.0 * pitch_sign, 0.0, 4.0, "linear")

        if rig.head is not None:
            self.rot(rig.head, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.head, t_stagger, -24.0, -10.0, 8.0, "catmullrom")
            self.rot(rig.head, t_kneel, 28.0 * pitch_sign, 12.0, -8.0, "catmullrom")
            self.rot(rig.head, t_impact, 20.0 * pitch_sign, 18.0, -14.0, "linear")
            self.rot(rig.head, t_bounce, 12.0 * pitch_sign, 15.0, -10.0, "catmullrom")
            self.rot(rig.head, t_settle, 18.0 * pitch_sign, 18.0, -14.0, "linear")
            self.rot(rig.head, L, 18.0 * pitch_sign, 18.0, -14.0, "linear")

        if rig.jaw is not None:
            self.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.jaw, t_stagger, 36.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.jaw, t_impact, 24.0, 0.0, 0.0, "linear")
            self.rot(rig.jaw, t_settle, 18.0, 0.0, 0.0, "linear")
            self.rot(rig.jaw, L, 18.0, 0.0, 0.0, "linear")

        for idx, arm in enumerate((rig.arm_l, rig.arm_r)):
            if arm is None:
                continue
            sgn = -1.0 if idx == 0 else 1.0
            self.pos(arm, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(arm, t_kneel, sgn * 0.4, -0.8, 0.6, "catmullrom")
            self.pos(arm, t_impact, sgn * 1.2, -1.6, -1.0, "linear")
            self.pos(arm, t_settle, sgn * 1.2, -1.6, -1.0, "linear")
            self.pos(arm, L, sgn * 1.2, -1.6, -1.0, "linear")

            self.rot(arm, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(arm, t_stagger, -38.0, sgn * 12.0, sgn * 22.0, "catmullrom")
            self.rot(arm, t_kneel, 26.0, sgn * 18.0, sgn * 32.0, "catmullrom")
            self.rot(arm, t_impact, -64.0 * pitch_sign, sgn * 24.0, sgn * 48.0, "linear")
            self.rot(arm, t_bounce, -52.0 * pitch_sign, sgn * 20.0, sgn * 40.0, "catmullrom")
            self.rot(arm, t_settle, -62.0 * pitch_sign, sgn * 24.0, sgn * 46.0, "linear")
            self.rot(arm, L, -62.0 * pitch_sign, sgn * 24.0, sgn * 46.0, "linear")

        for idx, leg in enumerate((rig.leg_l, rig.leg_r)):
            if leg is None:
                continue
            sgn = -1.0 if idx == 0 else 1.0
            self.pos(leg, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(leg, t_kneel, sgn * 0.6, 1.4, -1.2, "catmullrom")
            self.pos(leg, t_impact, sgn * 1.0, 0.8, -0.6, "linear")
            self.pos(leg, L, sgn * 1.0, 0.8, -0.6, "linear")

            self.rot(leg, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(leg, t_kneel, -58.0, sgn * 16.0, sgn * 10.0, "catmullrom")
            self.rot(leg, t_impact, -18.0, sgn * 22.0, sgn * 14.0, "linear")
            self.rot(leg, t_settle, -16.0, sgn * 22.0, sgn * 14.0, "linear")
            self.rot(leg, L, -16.0, sgn * 22.0, sgn * 14.0, "linear")

        if rig.weapon_main is not None:
            self.pos(rig.weapon_main, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.pos(rig.weapon_main, t_fall, 0.8, -1.2, -0.8, "catmullrom")
            self.pos(rig.weapon_main, t_impact, 2.2, -3.4, -1.8, "linear")
            self.pos(rig.weapon_main, t_bounce, 2.5, -2.5, -2.0, "catmullrom")
            self.pos(rig.weapon_main, t_settle, 2.6, -3.4, -2.0, "linear")
            self.pos(rig.weapon_main, L, 2.6, -3.4, -2.0, "linear")

            self.rot(rig.weapon_main, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            self.rot(rig.weapon_main, t_fall, 24.0, 12.0, 32.0, "catmullrom")
            self.rot(rig.weapon_main, t_impact, 68.0, 26.0, 74.0, "linear")
            self.rot(rig.weapon_main, t_bounce, 58.0, 22.0, 62.0, "catmullrom")
            self.rot(rig.weapon_main, t_settle, 68.0, 26.0, 74.0, "linear")
            self.rot(rig.weapon_main, L, 68.0, 26.0, 74.0, "linear")

        # Collapse wings, capes, and tails smoothly onto ground
        for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
            for i, wb in enumerate(wchain):
                dt_lag = snap_tick(0.05 * i)
                self.rot(wb, 0.0, 0.0, 0.0, 0.0, "catmullrom")
                self.rot(wb, min(L, t_stagger + dt_lag), 12.0, side_sgn * -24.0, side_sgn * -28.0, "catmullrom")
                fold_y = side_sgn * (42.0 if style == "wing_fold" else -18.0)
                fold_z = side_sgn * (36.0 if style == "wing_fold" else 52.0)
                self.rot(wb, min(L, t_impact + dt_lag), 18.0, fold_y, fold_z, "linear")
                self.rot(wb, min(L, t_settle + dt_lag), 16.0, fold_y * 0.95, fold_z * 0.96, "linear")
                self.rot(wb, L, 16.0, fold_y * 0.95, fold_z * 0.96, "linear")

        for chain in list(rig.cape_chains) + list(rig.tail_chains):
            for i, cb in enumerate(chain):
                dt_lag = snap_tick(0.05 * (i + 1))
                self.rot(cb, 0.0, 0.0, 0.0, 0.0, "catmullrom")
                self.rot(cb, min(L, t_kneel + dt_lag), 18.0, 6.0 * (i + 1), 0.0, "catmullrom")
                self.rot(cb, min(L, t_impact + dt_lag), -12.0 * pitch_sign, 4.0 * (i + 1), 0.0, "linear")
                self.rot(cb, min(L, t_settle + dt_lag), -6.0 * pitch_sign, 4.0 * (i + 1), 0.0, "linear")
                self.rot(cb, L, -6.0 * pitch_sign, 4.0 * (i + 1), 0.0, "linear")

        return self

    def build(self) -> Dict[str, Any]:
        animators: Dict[str, Dict[str, Any]] = {}
        seed_prefix = f"{self.archetype}:{self.name}"
        for uid, tr in self._tracks.items():
            if not tr.has_keys():
                continue
            if self.is_loop:
                tr.close_loop()
            animators[uid] = tr.to_animator(seed_prefix)

        return {
            "uuid": _det_uuid(f"clip:{seed_prefix}:{self.length}:{self.loop}"),
            "name": self.name,
            "loop": self.loop,
            "override": False,
            "length": self.length,
            "snapping": 20,
            "selected": False,
            "anim_time_update": "",
            "blend_weight": "",
            "start_delay": "",
            "loop_delay": "",
            "animators": animators,
        }


def _even_sparse_times(length: float, segments: int) -> List[float]:
    n = max(3, int(segments))
    return sorted(set(snap_tick(length * i / n) for i in range(n + 1)))


# ---------------------------------------------------------------------------
# 2. Bone Auto-Mapper (map_rig_bones, RigMap)
# ---------------------------------------------------------------------------


@dataclass
class RigMap:
    """Semantic bone map auto-discovered from any Blockbench .bbmodel."""

    model_name: str
    bbox_height: float
    ground_drop_y: float
    all_bones: Dict[str, BoneRef]
    by_name: Dict[str, BoneRef]
    root_uuids: List[str]
    root: Optional[BoneRef] = None
    pelvis: Optional[BoneRef] = None
    torso: Optional[BoneRef] = None
    abdomen: Optional[BoneRef] = None
    spine_chain: List[BoneRef] = field(default_factory=list)
    neck_chain: List[BoneRef] = field(default_factory=list)
    head: Optional[BoneRef] = None
    jaw: Optional[BoneRef] = None
    arm_l: Optional[BoneRef] = None
    arm_r: Optional[BoneRef] = None
    forearm_l: Optional[BoneRef] = None
    forearm_r: Optional[BoneRef] = None
    leg_l: Optional[BoneRef] = None
    leg_r: Optional[BoneRef] = None
    shin_l: Optional[BoneRef] = None
    shin_r: Optional[BoneRef] = None
    quad_legs: Dict[str, BoneRef] = field(default_factory=dict)
    quad_shins: Dict[str, BoneRef] = field(default_factory=dict)
    arachnid_legs_l: List[BoneRef] = field(default_factory=list)
    arachnid_legs_r: List[BoneRef] = field(default_factory=list)
    pedipalps: List[BoneRef] = field(default_factory=list)
    wing_l_chain: List[BoneRef] = field(default_factory=list)
    wing_r_chain: List[BoneRef] = field(default_factory=list)
    tail_chains: List[List[BoneRef]] = field(default_factory=list)
    cape_chains: List[List[BoneRef]] = field(default_factory=list)
    hair_chains: List[List[BoneRef]] = field(default_factory=list)
    ear_bones: List[BoneRef] = field(default_factory=list)
    weapon_main: Optional[BoneRef] = None
    weapon_off: Optional[BoneRef] = None
    shield: Optional[BoneRef] = None
    weapon_parts: Dict[str, BoneRef] = field(default_factory=dict)
    mechanical_gears: List[BoneRef] = field(default_factory=list)
    mechanical_pistons: List[BoneRef] = field(default_factory=list)
    prop_parts: Dict[str, BoneRef] = field(default_factory=dict)
    hover_props: List[BoneRef] = field(default_factory=list)
    vfx_bones: List[BoneRef] = field(default_factory=list)

    def first_valid(self, *candidates: Optional[BoneRef]) -> Optional[BoneRef]:
        for c in candidates:
            if c is not None:
                return c
        return None


def _measure_bbox_height(bbmodel: Mapping[str, Any]) -> Tuple[float, float]:
    """Return (height, min_y) in Blockbench voxels across visible structural elements."""
    y_vals: List[float] = []
    for el in bbmodel.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        if _is_hitbox_name(str(el.get("name") or "")):
            continue
        fr = el.get("from")
        to = el.get("to")
        if isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3:
            y_vals.append(_safe_float(fr[1]))
            y_vals.append(_safe_float(to[1]))
    if len(y_vals) < 2:
        return (28.0, 0.0)
    lo, hi = min(y_vals), max(y_vals)
    return (max(8.0, hi - lo), lo)


def _parse_bones(bbmodel: Mapping[str, Any]) -> Tuple[Dict[str, BoneRef], List[str]]:
    """Parse Blockbench 4.x embedded outliner or 5.0 groups[] + outliner[] into BoneRefs."""
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {}
    for grp in bbmodel.get("groups") or []:
        if isinstance(grp, Mapping) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    bones: Dict[str, BoneRef] = {}
    roots: List[str] = []

    def _walk(nodes: Sequence[Any], parent_uid: str, depth: int) -> None:
        for item in nodes:
            if isinstance(item, str):
                if parent_uid and parent_uid in bones:
                    bones[parent_uid].element_uuids.append(item)
                continue
            if not isinstance(item, Mapping):
                continue
            uid = str(item.get("uuid") or _det_uuid(f"bone:{item.get('name', 'unnamed')}:{depth}"))
            gdict = groups_by_uuid.get(uid, item)
            name = str(gdict.get("name") or item.get("name") or uid[:8])
            orig_raw = gdict.get("origin") or item.get("origin") or [0.0, 0.0, 0.0]
            origin = (
                _safe_float(orig_raw[0]) if len(orig_raw) > 0 else 0.0,
                _safe_float(orig_raw[1]) if len(orig_raw) > 1 else 0.0,
                _safe_float(orig_raw[2]) if len(orig_raw) > 2 else 0.0,
            )
            node = BoneRef(
                uuid=uid,
                name=name,
                parent_uuid=parent_uid,
                origin=origin,
                depth=depth,
                side=_detect_side(name),
            )
            bones[uid] = node
            if parent_uid and parent_uid in bones:
                bones[parent_uid].children_uuids.append(uid)
            else:
                roots.append(uid)
            children = item.get("children") or []
            if isinstance(children, list):
                _walk(children, uid, depth + 1)

    outliner = bbmodel.get("outliner") or []
    if isinstance(outliner, list):
        _walk(outliner, "", 0)

    if not bones and groups_by_uuid:
        for uid, gdict in groups_by_uuid.items():
            name = str(gdict.get("name") or uid[:8])
            orig_raw = gdict.get("origin") or [0.0, 0.0, 0.0]
            origin = (
                _safe_float(orig_raw[0]) if len(orig_raw) > 0 else 0.0,
                _safe_float(orig_raw[1]) if len(orig_raw) > 1 else 0.0,
                _safe_float(orig_raw[2]) if len(orig_raw) > 2 else 0.0,
            )
            bones[uid] = BoneRef(
                uuid=uid,
                name=name,
                parent_uuid="",
                origin=origin,
                depth=0,
                side=_detect_side(name),
            )
            roots.append(uid)

    return bones, roots


def _build_ancestor_chains(
    bones_subset: Sequence[BoneRef],
    all_bones: Mapping[str, BoneRef],
) -> List[List[BoneRef]]:
    """Group matching bones into ordered parent->child chains, bridging up to 2 helper spacer nodes."""
    subset_ids = {b.uuid for b in bones_subset}

    def _has_subset_ancestor(b: BoneRef, max_hops: int = 2) -> bool:
        cur_p = b.parent_uuid
        for _ in range(max_hops):
            if not cur_p:
                return False
            if cur_p in subset_ids:
                return True
            pnode = all_bones.get(cur_p)
            if pnode is None:
                return False
            cur_p = pnode.parent_uuid
        return False

    def _next_subset_descendants(cur: BoneRef, visited: Set[str], max_hops: int = 2) -> List[BoneRef]:
        found: List[BoneRef] = []

        def _scan(node: BoneRef, hops: int) -> None:
            if hops > max_hops:
                return
            for cid in node.children_uuids:
                if cid in visited or cid not in all_bones:
                    continue
                cnode = all_bones[cid]
                if cid in subset_ids:
                    found.append(cnode)
                elif hops < max_hops:
                    _scan(cnode, hops + 1)

        _scan(cur, 1)
        return found

    starts = [b for b in bones_subset if not _has_subset_ancestor(b, max_hops=2)]
    starts.sort(key=lambda b: (b.depth, _extract_index(b.name), b.name.lower()))

    chains: List[List[BoneRef]] = []
    visited: Set[str] = set()

    def _dfs(cur: BoneRef, path: List[BoneRef]) -> None:
        visited.add(cur.uuid)
        next_kids = _next_subset_descendants(cur, visited, max_hops=2)
        if not next_kids:
            chains.append(list(path))
            return
        next_kids.sort(key=lambda b: (_extract_index(b.name), b.name.lower()))
        if len(next_kids) == 1:
            _dfs(next_kids[0], path + [next_kids[0]])
        else:
            for kid in next_kids:
                _dfs(kid, path + [kid])

    for st in starts:
        if st.uuid not in visited:
            _dfs(st, [st])

    return chains


def map_rig_bones(bbmodel: Mapping[str, Any]) -> RigMap:
    """Auto-discover semantic bone slots and chains from any Blockbench .bbmodel."""
    all_bones, roots = _parse_bones(bbmodel)
    bbox_h, min_y = _measure_bbox_height(bbmodel)
    model_name = str(bbmodel.get("name") or bbmodel.get("model_identifier") or "model")
    by_name = {b.name.lower(): b for b in all_bones.values()}

    structural = [
        b for b in all_bones.values()
        if not _is_hitbox_name(b.name) and not _is_vfx_name(b.name)
    ]
    vfx_bones = [
        b for b in all_bones.values()
        if _is_vfx_name(b.name) and not _is_hitbox_name(b.name)
    ]

    rig = RigMap(
        model_name=model_name,
        bbox_height=bbox_h,
        ground_drop_y=max(6.0, min(16.0, bbox_h * 0.36)),
        all_bones=all_bones,
        by_name=by_name,
        root_uuids=roots,
        vfx_bones=vfx_bones,
    )

    def _pick(
        patterns: Sequence[str],
        *,
        side: str = "",
        exclude: Sequence[str] = (),
        prefer_shallow: bool = True,
    ) -> Optional[BoneRef]:
        cands: List[Tuple[int, int, int, BoneRef]] = []
        for b in structural:
            low = b.name.lower()
            if side and b.side != side:
                continue
            if any(ex in low for ex in exclude):
                continue
            for p_idx, pat in enumerate(patterns):
                if re.search(pat, low):
                    depth_key = b.depth if prefer_shallow else -b.depth
                    cands.append((p_idx, depth_key, _extract_index(b.name), b))
                    break
        if not cands:
            return None
        cands.sort(key=lambda item: (item[0], item[1], item[2], item[3].name.lower()))
        return cands[0][3]

    # Root, pelvis, torso, abdomen
    rig.root = _pick(
        (r"^root$", r"body_root", r"^chassis$", r"^siege_bed_chassis$", r"^base$", r"^weapon_root$", r"^prop_root$", r"root"),
        prefer_shallow=True,
    )
    if rig.root is None and roots:
        for ruid in roots:
            rb = all_bones.get(ruid)
            if rb is not None and not _is_hitbox_name(rb.name):
                rig.root = rb
                break
    if rig.root is None and structural:
        rig.root = sorted(structural, key=lambda b: (b.depth, b.name.lower()))[0]

    rig.pelvis = _pick(
        (r"pelvis", r"hips?", r"waist", r"lower_body", r"body_root", r"^body$", r"haunch"),
        exclude=("head", "arm", "leg", "wing", "tail", "cape"),
    )
    rig.torso = _pick(
        (r"upper_body", r"torso", r"chest", r"thorax", r"ribcage", r"boiler", r"spine_?[23]", r"^spine$", r"^body$"),
        exclude=("head", "arm", "leg", "wing", "tail", "cape", "abdomen"),
    )
    rig.abdomen = _pick((r"abdomen", r"gaster", r"rear_body", r"haunch"))

    if rig.pelvis is None and rig.root is not None:
        rig.pelvis = rig.root
    if rig.torso is None and rig.pelvis is not None:
        rig.torso = rig.pelvis

    # Refine grounded drop height using pelvis/torso origin if positive
    anchor_y = 0.0
    for ref in (rig.pelvis, rig.torso, rig.root):
        if ref is not None and ref.origin[1] > 2.0:
            anchor_y = ref.origin[1] - min_y
            break
    if anchor_y > 3.0:
        rig.ground_drop_y = _clamp(anchor_y * 0.78, 5.5, 16.5)

    # Spine chain (important for serpents, dragons, humanoids)
    spine_nodes = [
        b for b in structural
        if re.search(r"(?:spine|body_seg|segment|coil|torso|chest|pelvis|waist|upper_body|lower_body)", b.name.lower())
        and not re.search(r"(?:leg|arm|wing|head|jaw|cape|weapon|sword)", b.name.lower())
    ]
    if spine_nodes:
        s_chains = _build_ancestor_chains(spine_nodes, all_bones)
        if s_chains:
            rig.spine_chain = max(s_chains, key=len)

    # Neck & head & jaw
    neck_nodes = [
        b for b in structural
        if "neck" in b.name.lower() and not _is_hitbox_name(b.name)
    ]
    if neck_nodes:
        n_chains = _build_ancestor_chains(neck_nodes, all_bones)
        rig.neck_chain = max(n_chains, key=len) if n_chains else sorted(neck_nodes, key=lambda b: (b.depth, _extract_index(b.name)))

    rig.head = _pick(
        (r"^h_head$", r"^hi_head$", r"^head$", r"head_pivot", r"head", r"skull", r"cranium", r"hood"),
        exclude=("headband", "headgear", "behead"),
    )
    rig.jaw = _pick((r"jaw", r"mandible", r"mouth", r"beak_lower", r"lower_beak"))

    # Arms & forearms
    rig.arm_l = _pick(
        (r"(?:upper_)?arm", r"shoulder", r"bicep", r"front_claw"),
        side="L",
        exclude=("forearm", "elbow", "wrist", "hand", "armor", "pauldron", "charm"),
    )
    rig.arm_r = _pick(
        (r"(?:upper_)?arm", r"shoulder", r"bicep", r"front_claw"),
        side="R",
        exclude=("forearm", "elbow", "wrist", "hand", "armor", "pauldron", "charm"),
    )
    rig.forearm_l = _pick(
        (r"forearm", r"lower_arm", r"elbow", r"wrist", r"hand", r"claw"),
        side="L",
        exclude=("weapon", "sword", "shield"),
        prefer_shallow=False,
    )
    rig.forearm_r = _pick(
        (r"forearm", r"lower_arm", r"elbow", r"wrist", r"hand", r"claw"),
        side="R",
        exclude=("weapon", "sword", "shield"),
        prefer_shallow=False,
    )

    # Quadruped legs (fl/fr/bl/br) and arachnid legs (4 per side)
    leg_candidates = [
        b for b in structural
        if re.search(r"(?:leg|thigh|hind|foreleg|paw|hoof|tarsus|femur)", b.name.lower())
        and not re.search(r"(?:armor|greave_deco|shield|legging_trim)", b.name.lower())
    ]

    # Arachnid detection: >= 3 numbered leg roots on a side (e.g., leg_l1..l4 or leg_1_l..4_l)
    arach_l = [
        b for b in leg_candidates
        if b.side == "L" and re.search(r"(?:leg|femur|coxa).*[1-4]|(?:[1-4]).*leg|l[1-4]", b.name.lower())
        and not re.search(r"(?:shin|calf|foot|tip|tarsus|lower|distal)", b.name.lower())
    ]
    arach_r = [
        b for b in leg_candidates
        if b.side == "R" and re.search(r"(?:leg|femur|coxa).*[1-4]|(?:[1-4]).*leg|r[1-4]", b.name.lower())
        and not re.search(r"(?:shin|calf|foot|tip|tarsus|lower|distal)", b.name.lower())
    ]
    if len(arach_l) >= 3 and len(arach_r) >= 3:
        rig.arachnid_legs_l = sorted(arach_l, key=lambda b: (_extract_index(b.name), b.name.lower()))
        rig.arachnid_legs_r = sorted(arach_r, key=lambda b: (_extract_index(b.name), b.name.lower()))

    rig.pedipalps = sorted(
        [b for b in structural if re.search(r"(?:pedipalp|fang|chelicera|pincer|mandible)", b.name.lower())],
        key=lambda b: (b.side, b.name.lower()),
    )

    # Quadruped slots
    for slot, pat, side in (
        ("fl", r"(?:^fl_|front_left|left_front|fore_?leg|front_leg)", "L"),
        ("fr", r"(?:^fr_|front_right|right_front|fore_?leg|front_leg)", "R"),
        ("bl", r"(?:^bl_|back_left|left_back|hind_?leg|back_leg|rear_leg)", "L"),
        ("br", r"(?:^br_|back_right|right_back|hind_?leg|back_leg|rear_leg)", "R"),
    ):
        found = _pick((pat,), side=side, exclude=("shin", "calf", "foot", "paw", "hoof", "lower"))
        if found is not None:
            rig.quad_legs[slot] = found
        shin_found = _pick((pat,), side=side, exclude=("thigh", "upper"))
        if shin_found is not None and shin_found != found:
            rig.quad_shins[slot] = shin_found

    # Biped legs & shins
    rig.leg_l = rig.quad_legs.get("fl") or _pick(
        (r"(?:upper_)?leg", r"thigh", r"hip_leg"),
        side="L",
        exclude=("shin", "calf", "foot", "ankle", "lower"),
    )
    rig.leg_r = rig.quad_legs.get("fr") or _pick(
        (r"(?:upper_)?leg", r"thigh", r"hip_leg"),
        side="R",
        exclude=("shin", "calf", "foot", "ankle", "lower"),
    )
    rig.shin_l = _pick((r"shin", r"calf", r"lower_leg", r"knee", r"foot", r"talon"), side="L", prefer_shallow=False)
    rig.shin_r = _pick((r"shin", r"calf", r"lower_leg", r"knee", r"foot", r"talon"), side="R", prefer_shallow=False)

    # Wings (ordered inner -> outer chains per side)
    wing_l_nodes = [
        b for b in structural
        if re.search(r"(?:wing|pinion|feather_arm)", b.name.lower()) and b.side == "L"
    ]
    wing_r_nodes = [
        b for b in structural
        if re.search(r"(?:wing|pinion|feather_arm)", b.name.lower()) and b.side == "R"
    ]
    if wing_l_nodes:
        wc = _build_ancestor_chains(wing_l_nodes, all_bones)
        rig.wing_l_chain = max(wc, key=len) if wc else sorted(wing_l_nodes, key=lambda b: (b.depth, _extract_index(b.name)))
    if wing_r_nodes:
        wc = _build_ancestor_chains(wing_r_nodes, all_bones)
        rig.wing_r_chain = max(wc, key=len) if wc else sorted(wing_r_nodes, key=lambda b: (b.depth, _extract_index(b.name)))

    # Tails (supports single segmented tail OR 9-tail radial kitsune fans)
    tail_nodes = [
        b for b in structural
        if re.search(r"(?:tail|tentacle|plume_tail)", b.name.lower())
        and not re.search(r"(?:tail_hub|tail_root|tail_mount)", b.name.lower())
    ]
    if tail_nodes:
        rig.tail_chains = _build_ancestor_chains(tail_nodes, all_bones)
        rig.tail_chains.sort(key=lambda ch: (_extract_index(ch[0].name), ch[0].name.lower()))

    # Capes / cloaks / ribbons / skirts / sashes / tassets
    cape_nodes = [
        b for b in structural
        if re.search(r"(?:cape|cloak|robe|skirt|ribbon|scarf|sash|mantle|tasset|drape|banner|streamer)", b.name.lower())
    ]
    if cape_nodes:
        raw_capes = _build_ancestor_chains(cape_nodes, all_bones)
        raw_capes.sort(key=lambda ch: (-len(ch), ch[0].depth, ch[0].name.lower()))
        rig.cape_chains = raw_capes[:6]

    # Hair / mane / crest / ears
    hair_nodes = [
        b for b in structural
        if re.search(r"(?:hair|ponytail|braid|mane|crest|plume|tuft|tassel)", b.name.lower())
        and "tail" not in b.name.lower().replace("ponytail", "")
    ]
    if hair_nodes:
        raw_hairs = _build_ancestor_chains(hair_nodes, all_bones)
        raw_hairs.sort(key=lambda ch: (-len(ch), ch[0].depth, ch[0].name.lower()))
        rig.hair_chains = raw_hairs[:4]

    rig.ear_bones = sorted(
        [b for b in structural if re.search(r"(?:^ear|ear_|_ear|antenna|whisker)", b.name.lower())],
        key=lambda b: (b.side, _extract_index(b.name), b.name.lower()),
    )

    # Weapons & shields & weapon sub-parts
    rig.shield = _pick((r"shield", r"buckler", r"aegis"))
    rig.weapon_main = _pick(
        (
            r"katana",
            r"greatsword",
            r"sword",
            r"scythe",
            r"spear",
            r"lance",
            r"halberd",
            r"glaive",
            r"axe",
            r"hammer",
            r"pickaxe",
            r"staff",
            r"wand",
            r"totem",
            r"bow",
            r"fan",
            r"bell",
            r"dagger",
            r"weapon",
            r"blade",
        ),
        exclude=("shield", "saya", "sheath", "scabbard", "offhand", "_l", "left"),
    )
    if rig.weapon_main is None:
        rig.weapon_main = _pick((r"weapon", r"blade", r"dagger", r"staff", r"bow", r"sword", r"scythe", r"axe"))

    rig.weapon_off = _pick(
        (r"dagger", r"blade", r"fan", r"bell", r"orb", r"offhand", r"saya", r"sheath"),
        side="L",
        exclude=("shield",),
    )
    if rig.weapon_off == rig.weapon_main:
        rig.weapon_off = None

    for key, pat in (
        ("blade", r"(?:blade|edge|head_axe|scythe_blade|pick_head|spear_tip)"),
        ("hilt", r"(?:hilt|grip|handle|shaft|pole|stock)"),
        ("guard", r"(?:guard|crossguard|tsuba|collar)"),
        ("gem", r"(?:gem|core|crystal|orb|focus|lantern|skull_top|bell)"),
        ("ring", r"(?:ring|halo|rune|orbit|wheel)"),
        ("bow_top", r"(?:bow_?limb_?top|upper_limb|limb_top|top_limb)"),
        ("bow_bot", r"(?:bow_?limb_?bot|lower_limb|limb_bot|bot_limb)"),
        ("bow_string", r"(?:string|bowstring|cord)"),
        ("arrow", r"(?:arrow|bolt|shaft_arrow)"),
        ("dagger_l", r"(?:dagger_l|left_dagger|blade_l|off_dagger)"),
        ("dagger_r", r"(?:dagger_r|right_dagger|blade_r|main_dagger)"),
    ):
        found = _pick((pat,))
        if found is not None:
            rig.weapon_parts[key] = found

    # Mechanical & prop parts
    rig.mechanical_gears = sorted(
        [b for b in structural if re.search(r"(?:gear|cog|wheel|turbine|flywheel|rotor|dial)", b.name.lower())],
        key=lambda b: b.name.lower(),
    )
    rig.mechanical_pistons = sorted(
        [b for b in structural if re.search(r"(?:piston|boiler|valve|vent|hydraulic|hammer_arm)", b.name.lower())],
        key=lambda b: b.name.lower(),
    )

    for key, pat in (
        ("catapult_arm", r"(?:catapult_arm|throwing_arm|beam_arm|trebuchet_arm|arm_beam)"),
        ("sling_cup", r"(?:sling_cup|cup|bucket|cradle|pouch)"),
        ("winch", r"(?:winch|crank|ratchet|drum|windlass)"),
        ("projectile", r"(?:projectile|boulder|magma_boulder|rock|payload|fireball)"),
        ("chassis", r"(?:chassis|siege_bed|frame|carriage|dais|pedestal|anvil|table|cauldron)"),
        ("halo_inner", r"(?:halo_inner|inner_ring|astrolabe|crown_halo)"),
        ("halo_outer", r"(?:halo_outer|outer_ring|constellation|portal_halo)"),
        ("core", r"(?:geode_core|core|crystal|grimoire|quill|vial|flame)"),
    ):
        found = _pick((pat,))
        if found is not None:
            rig.prop_parts[key] = found

    rig.hover_props = sorted(
        [
            b
            for b in structural
            if re.search(r"(?:hover|float|halo|orb|vial|crystal|card|quill|grimoire|shard|ring|crown|flame)", b.name.lower())
        ],
        key=lambda b: b.name.lower(),
    )

    return rig


# ---------------------------------------------------------------------------
# 3. 14 Distinct Archetype & Signature Clip Generators
# ---------------------------------------------------------------------------


def _author_biped_stride(
    cb: ClipBuilder,
    rig: RigMap,
    *,
    drop_y: float = -1.4,
    sway_x: float = 0.7,
    surge_z: float = -0.8,
    leg_amp: float = 32.0,
    arm_amp: float = 24.0,
    foot_lift_y: float = 1.6,
    torso_lean_x: float = 8.0,
    torso_twist_y: float = 10.0,
    stomp_pause: bool = False,
) -> None:
    """Author a grounded biped walk cycle with contact weight-drop, hip sway, and Z surge."""
    L = cb.length
    t1 = snap_tick(L * 0.25)
    t2 = snap_tick(L * 0.50)
    t3 = snap_tick(L * 0.75)
    contact_mode = "linear" if stomp_pause else "catmullrom"

    weight = rig.root or rig.pelvis
    if weight is not None:
        # Contact at 0.0 and 0.50 -> Y drops; passing at 0.25 and 0.75 -> Y rises
        cb.pos(weight, 0.0, sway_x, drop_y, 0.0, contact_mode)
        cb.pos(weight, t1, 0.0, 0.4, surge_z, "catmullrom")
        cb.pos(weight, t2, -sway_x, drop_y, 0.0, contact_mode)
        cb.pos(weight, t3, 0.0, 0.4, surge_z, "catmullrom")
        cb.pos(weight, L, sway_x, drop_y, 0.0, contact_mode)

        cb.rot(weight, 0.0, torso_lean_x * 0.4, -torso_twist_y * 0.4, -2.5, "catmullrom")
        cb.rot(weight, t1, torso_lean_x * 0.25, 0.0, 0.0, "catmullrom")
        cb.rot(weight, t2, torso_lean_x * 0.4, torso_twist_y * 0.4, 2.5, "catmullrom")
        cb.rot(weight, t3, torso_lean_x * 0.25, 0.0, 0.0, "catmullrom")
        cb.rot(weight, L, torso_lean_x * 0.4, -torso_twist_y * 0.4, -2.5, "catmullrom")

    if rig.pelvis is not None and rig.pelvis != weight:
        cb.rot(rig.pelvis, 0.0, torso_lean_x * 0.3, torso_twist_y * 0.75, 2.0, "catmullrom")
        cb.rot(rig.pelvis, t1, torso_lean_x * 0.15, 0.0, 0.0, "catmullrom")
        cb.rot(rig.pelvis, t2, torso_lean_x * 0.3, -torso_twist_y * 0.75, -2.0, "catmullrom")
        cb.rot(rig.pelvis, t3, torso_lean_x * 0.15, 0.0, 0.0, "catmullrom")
        cb.rot(rig.pelvis, L, torso_lean_x * 0.3, torso_twist_y * 0.75, 2.0, "catmullrom")

    if rig.torso is not None and rig.torso != weight:
        # Lag torso twist slightly behind pelvis weight transfer for authentic spine whip.
        t_lag0 = snap_tick(L * 0.10)
        t_lag1 = snap_tick(L * 0.35)
        t_lag2 = snap_tick(L * 0.60)
        t_lag3 = snap_tick(L * 0.85)
        cb.pos(rig.torso, 0.0, 0.0, -0.35, 0.15, "catmullrom")
        cb.pos(rig.torso, t1, 0.0, 0.25, -0.20, "catmullrom")
        cb.pos(rig.torso, t2, 0.0, -0.35, 0.15, "catmullrom")
        cb.pos(rig.torso, t3, 0.0, 0.25, -0.20, "catmullrom")
        cb.pos(rig.torso, L, 0.0, -0.35, 0.15, "catmullrom")

        cb.rot(rig.torso, t_lag0, torso_lean_x, torso_twist_y, 2.5, "catmullrom")
        cb.rot(rig.torso, t_lag1, torso_lean_x - 3.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.torso, t_lag2, torso_lean_x, -torso_twist_y, -2.5, "catmullrom")
        cb.rot(rig.torso, t_lag3, torso_lean_x - 3.0, 0.0, 0.0, "catmullrom")

    if rig.head is not None:
        cb.rot(rig.head, 0.0, -torso_lean_x * 0.5, -torso_twist_y * 0.5, -1.5, "catmullrom")
        cb.rot(rig.head, t1, -torso_lean_x * 0.3, 0.0, 0.0, "catmullrom")
        cb.rot(rig.head, t2, -torso_lean_x * 0.5, torso_twist_y * 0.5, 1.5, "catmullrom")
        cb.rot(rig.head, t3, -torso_lean_x * 0.3, 0.0, 0.0, "catmullrom")
        cb.rot(rig.head, L, -torso_lean_x * 0.5, -torso_twist_y * 0.5, -1.5, "catmullrom")

    # Left leg leads at t=0, lifts at t3; right leg leads at t2, lifts at t1
    if rig.leg_l is not None:
        cb.pos(rig.leg_l, 0.0, 0.0, 0.0, -0.8, contact_mode)
        cb.pos(rig.leg_l, t1, 0.0, 0.0, 0.0, "catmullrom")
        cb.pos(rig.leg_l, t2, 0.0, 0.0, 0.8, contact_mode)
        cb.pos(rig.leg_l, t3, 0.0, foot_lift_y, -0.3, "catmullrom")
        cb.pos(rig.leg_l, L, 0.0, 0.0, -0.8, contact_mode)

        cb.rot(rig.leg_l, 0.0, -leg_amp, 0.0, 0.0, contact_mode)
        cb.rot(rig.leg_l, t1, 4.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.leg_l, t2, leg_amp * 0.85, 0.0, 0.0, contact_mode)
        cb.rot(rig.leg_l, t3, -leg_amp * 0.45, 0.0, 0.0, "catmullrom")
        cb.rot(rig.leg_l, L, -leg_amp, 0.0, 0.0, contact_mode)

    if rig.leg_r is not None:
        cb.pos(rig.leg_r, 0.0, 0.0, 0.0, 0.8, contact_mode)
        cb.pos(rig.leg_r, t1, 0.0, foot_lift_y, -0.3, "catmullrom")
        cb.pos(rig.leg_r, t2, 0.0, 0.0, -0.8, contact_mode)
        cb.pos(rig.leg_r, t3, 0.0, 0.0, 0.0, "catmullrom")
        cb.pos(rig.leg_r, L, 0.0, 0.0, 0.8, contact_mode)

        cb.rot(rig.leg_r, 0.0, leg_amp * 0.85, 0.0, 0.0, contact_mode)
        cb.rot(rig.leg_r, t1, -leg_amp * 0.45, 0.0, 0.0, "catmullrom")
        cb.rot(rig.leg_r, t2, -leg_amp, 0.0, 0.0, contact_mode)
        cb.rot(rig.leg_r, t3, 4.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.leg_r, L, leg_amp * 0.85, 0.0, 0.0, contact_mode)

    if rig.shin_l is not None:
        cb.rot(rig.shin_l, 0.0, 8.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_l, t2, 16.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_l, t3, 42.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_l, L, 8.0, 0.0, 0.0, "catmullrom")

    if rig.shin_r is not None:
        cb.rot(rig.shin_r, 0.0, 16.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_r, t1, 42.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_r, t2, 8.0, 0.0, 0.0, "catmullrom")
        cb.rot(rig.shin_r, L, 16.0, 0.0, 0.0, "catmullrom")

    # Counter-swing arms
    if rig.arm_l is not None:
        cb.rot(rig.arm_l, 0.0, arm_amp, 0.0, -5.0, "catmullrom")
        cb.rot(rig.arm_l, t1, 0.0, 0.0, -4.0, "catmullrom")
        cb.rot(rig.arm_l, t2, -arm_amp, 0.0, -6.0, "catmullrom")
        cb.rot(rig.arm_l, t3, 0.0, 0.0, -4.0, "catmullrom")
        cb.rot(rig.arm_l, L, arm_amp, 0.0, -5.0, "catmullrom")

    if rig.arm_r is not None:
        cb.rot(rig.arm_r, 0.0, -arm_amp * 0.75, 0.0, 6.0, "catmullrom")
        cb.rot(rig.arm_r, t1, 0.0, 0.0, 5.0, "catmullrom")
        cb.rot(rig.arm_r, t2, arm_amp * 0.75, 0.0, 7.0, "catmullrom")
        cb.rot(rig.arm_r, t3, 0.0, 0.0, 5.0, "catmullrom")
        cb.rot(rig.arm_r, L, -arm_amp * 0.75, 0.0, 6.0, "catmullrom")

    driver = cb.track(rig.torso or weight)
    for cape in rig.cape_chains:
        cb.propagate_chain(
            cape,
            driver_track=driver,
            lag_step=0.10,
            amp_growth=1.22,
            axis_weights=(0.9, 0.7, 0.5),
            base_bias=(16.0, 0.0, 0.0),
        )
    for hair in rig.hair_chains:
        cb.propagate_chain(
            hair,
            driver_track=driver,
            lag_step=0.10,
            amp_growth=1.18,
            axis_weights=(0.8, 0.6, 0.5),
            base_bias=(8.0, 0.0, 0.0),
        )


# --- Archetype 1: samurai_iaijutsu ---


def _gen_samurai_iaijutsu(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (3.4s): low sheathed breath, poised hand on katana hilt
    idle = ClipBuilder("idle", 3.4, "loop", archetype="samurai_iaijutsu")
    if w is not None:
        idle.pos(w, 0.0, 0.0, -0.6, 0.0)
        idle.pos(w, 0.9, 0.25, -0.9, 0.15)
        idle.pos(w, 1.75, 0.0, -0.4, -0.10)
        idle.pos(w, 2.6, -0.25, -0.85, 0.10)
        idle.rot(w, 0.0, 4.0, -14.0, 0.0)
        idle.rot(w, 1.7, 5.5, -16.0, -1.5)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.torso, 1.5, 0.0, 0.45, -0.15)
        idle.pos(rig.torso, 2.6, 0.0, -0.15, 0.10)
        idle.rot(rig.torso, 0.0, 6.0, 8.0, 0.0)
        idle.rot(rig.torso, 1.5, 2.5, 10.0, 1.5)
        idle.rot(rig.torso, 2.6, 7.0, 7.0, -1.0)
    if rig.head is not None:
        idle.rot(rig.head, 0.0, -4.0, 6.0, 0.0)
        idle.rot(rig.head, 1.6, -2.0, 9.0, -2.0)
        idle.rot(rig.head, 2.7, -5.0, 4.0, 1.5)
    if rig.arm_r is not None:
        idle.rot(rig.arm_r, 0.0, -28.0, 24.0, 12.0)
        idle.rot(rig.arm_r, 1.5, -24.0, 26.0, 10.0)
        idle.rot(rig.arm_r, 2.6, -30.0, 22.0, 13.0)
    if rig.arm_l is not None:
        idle.rot(rig.arm_l, 0.0, -34.0, -26.0, -14.0)
        idle.rot(rig.arm_l, 1.6, -31.0, -24.0, -12.0)
    if rig.weapon_main is not None:
        idle.rot(rig.weapon_main, 0.0, 14.0, -12.0, 8.0)
        idle.rot(rig.weapon_main, 1.7, 17.0, -10.0, 10.0)
    drv = idle.track(rig.torso or w)
    for ch in rig.cape_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.15, amp_growth=1.22, base_bias=(6.0, 0.0, 0.0))
    for ch in rig.hair_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.12, amp_growth=1.18, base_bias=(4.0, 0.0, 0.0))
    clips.append(idle.build())

    # 2. walk (1.2s): grounded armored stride
    walk = ClipBuilder("walk", 1.2, "loop", archetype="samurai_iaijutsu")
    _author_biped_stride(
        walk,
        rig,
        drop_y=-1.45,
        sway_x=0.75,
        surge_z=-0.95,
        leg_amp=30.0,
        arm_amp=18.0,
        foot_lift_y=1.5,
        torso_lean_x=9.0,
        torso_twist_y=11.0,
    )
    if rig.weapon_main is not None:
        walk.rot(rig.weapon_main, 0.0, 12.0, -10.0, 6.0)
        walk.rot(rig.weapon_main, 0.6, 16.0, -14.0, 9.0)
    clips.append(walk.build())

    # 3. iaijutsu_blitz (1.55s): grounded low kendo/iaijutsu lunge + chiburi shake
    blitz = ClipBuilder("iaijutsu_blitz", 1.55, "once", archetype="samurai_iaijutsu")
    t_antic, t_strike, t_hold, t_follow = blitz.add_weighted_combat_5phase(
        rig,
        antic_t=0.40,
        strike_dur=0.10,
        hitstop_dur=0.15,
        follow_t=0.90,
        antic_z=2.2,
        crouch_y=-2.2,
        lunge_z=-5.0,
        lunge_y=-1.4,
        torso_coil=(18.0, 35.0, -6.0),
        torso_strike=(14.0, -52.0, 8.0),
        arm_r_coil=(-24.0, 44.0, 16.0),
        arm_r_strike=(-84.0, -54.0, -40.0),
        arm_l_coil=(-44.0, -28.0, -16.0),
        arm_l_strike=(32.0, 26.0, 18.0),
        weapon_coil=(18.0, -22.0, 12.0),
        weapon_strike=(76.0, -34.0, -46.0),
        tremor_deg=2.0,
    )
    # Enforce grounded forward-leaning pelvis and planted feet across crouch and blitz lunge.
    if w is not None:
        blitz.rot(w, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(w, t_antic, 6.0, 14.0, -2.0, "catmullrom")
        blitz.hold(
            w,
            t_strike,
            t_hold,
            rot=(8.0, -18.0, 3.0),
            interp="linear",
            tremor_rot=(1.0, -1.2, 0.6),
        )
        blitz.rot(w, t_follow, 5.0, -10.0, 2.0, "catmullrom")
        blitz.rot(w, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    if rig.pelvis is not None and rig.pelvis != w:
        blitz.pos(rig.pelvis, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.pos(rig.pelvis, t_antic, 0.0, -0.3, 0.4, "catmullrom")
        blitz.hold(rig.pelvis, t_strike, t_hold, pos=(0.0, -0.4, -0.6), interp="linear")
        blitz.pos(rig.pelvis, t_follow, 0.0, -0.2, -0.2, "catmullrom")
        blitz.pos(rig.pelvis, 1.55, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.pelvis, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.pelvis, t_antic, 6.0, 16.0, -2.0, "catmullrom")
        blitz.hold(rig.pelvis, t_strike, t_hold, rot=(8.0, -22.0, 3.0), interp="linear")
        blitz.rot(rig.pelvis, t_follow, 4.0, -10.0, 2.0, "catmullrom")
        blitz.rot(rig.pelvis, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    if rig.leg_l is not None:
        blitz.pos(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.pos(rig.leg_l, t_antic, 0.0, 0.5, -0.6, "catmullrom")
        blitz.hold(rig.leg_l, t_strike, t_hold, pos=(0.0, 0.4, -1.6), interp="linear")
        blitz.pos(rig.leg_l, t_follow, 0.0, 0.2, -0.8, "catmullrom")
        blitz.pos(rig.leg_l, 1.55, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.leg_l, t_antic, -22.0, -6.0, -3.0, "catmullrom")
        blitz.hold(rig.leg_l, t_strike, t_hold, rot=(-32.0, 6.0, -4.0), interp="linear")
        blitz.rot(rig.leg_l, t_follow, -16.0, 3.0, -2.0, "catmullrom")
        blitz.rot(rig.leg_l, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    if rig.shin_l is not None:
        blitz.rot(rig.shin_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.shin_l, t_antic, 24.0, 0.0, 0.0, "catmullrom")
        blitz.hold(rig.shin_l, t_strike, t_hold, rot=(34.0, 0.0, 0.0), interp="linear")
        blitz.rot(rig.shin_l, t_follow, 16.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.shin_l, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    if rig.leg_r is not None:
        blitz.pos(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.pos(rig.leg_r, t_antic, 0.0, 0.4, 0.6, "catmullrom")
        blitz.hold(rig.leg_r, t_strike, t_hold, pos=(0.0, 0.0, 1.8), interp="linear")
        blitz.pos(rig.leg_r, t_follow, 0.0, 0.0, 0.9, "catmullrom")
        blitz.pos(rig.leg_r, 1.55, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.leg_r, t_antic, -18.0, 8.0, 3.0, "catmullrom")
        blitz.hold(rig.leg_r, t_strike, t_hold, rot=(30.0, -8.0, 4.0), interp="linear")
        blitz.rot(rig.leg_r, t_follow, 14.0, -4.0, 2.0, "catmullrom")
        blitz.rot(rig.leg_r, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    if rig.shin_r is not None:
        blitz.rot(rig.shin_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.shin_r, t_antic, 22.0, 0.0, 0.0, "catmullrom")
        blitz.hold(rig.shin_r, t_strike, t_hold, rot=(12.0, 0.0, 0.0), interp="linear")
        blitz.rot(rig.shin_r, t_follow, 8.0, 0.0, 0.0, "catmullrom")
        blitz.rot(rig.shin_r, 1.55, 0.0, 0.0, 0.0, "catmullrom")
    # Signature chiburi wrist flick at t=1.10 -> 1.20 before resheath
    if rig.arm_r is not None:
        blitz.rot(rig.arm_r, 1.10, -44.0, -28.0, 22.0, "catmullrom")
        blitz.rot(rig.arm_r, 1.20, -18.0, -46.0, 48.0, "linear")
        blitz.rot(rig.arm_r, 1.35, -26.0, 18.0, 16.0, "catmullrom")
    if rig.weapon_main is not None:
        blitz.rot(rig.weapon_main, 1.10, 28.0, -18.0, 14.0, "catmullrom")
        blitz.rot(rig.weapon_main, 1.20, 68.0, 22.0, 42.0, "linear")
        blitz.rot(rig.weapon_main, 1.35, 16.0, -10.0, 8.0, "catmullrom")
    clips.append(blitz.build())

    # 4. war_stomp (1.45s): grounded martial shiko step-plant shockwave slam
    stomp = ClipBuilder("war_stomp", 1.45, "once", archetype="samurai_iaijutsu")
    s_antic, s_strike, s_hold, s_follow = stomp.add_weighted_combat_5phase(
        rig,
        antic_t=0.40,
        strike_dur=0.10,
        hitstop_dur=0.15,
        follow_t=0.90,
        antic_z=1.8,
        crouch_y=-1.8,
        lunge_z=-3.4,
        lunge_y=-2.4,
        torso_coil=(12.0, 22.0, -6.0),
        torso_strike=(24.0, -18.0, 6.0),
        arm_r_coil=(-86.0, -18.0, 32.0),
        arm_r_strike=(24.0, 22.0, -26.0),
        arm_l_coil=(-72.0, 18.0, -34.0),
        arm_l_strike=(28.0, -18.0, 22.0),
        weapon_coil=(-28.0, 10.0, 18.0),
        weapon_strike=(42.0, -12.0, -16.0),
    )
    if w is not None:
        stomp.rot(w, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(w, s_antic, 5.0, 8.0, -2.0, "catmullrom")
        stomp.hold(w, s_strike, s_hold, rot=(10.0, -8.0, 2.0), interp="linear", tremor_rot=(1.0, -0.8, 0.5))
        stomp.rot(w, s_follow, 5.0, -4.0, 1.0, "catmullrom")
        stomp.rot(w, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    if rig.pelvis is not None and rig.pelvis != w:
        stomp.rot(rig.pelvis, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.pelvis, s_antic, 5.0, 10.0, -2.0, "catmullrom")
        stomp.hold(rig.pelvis, s_strike, s_hold, rot=(10.0, -10.0, 2.0), interp="linear")
        stomp.rot(rig.pelvis, s_follow, 4.0, -5.0, 1.0, "catmullrom")
        stomp.rot(rig.pelvis, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    if rig.leg_l is not None:
        stomp.pos(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.pos(rig.leg_l, s_antic, 0.0, 0.4, 0.4, "catmullrom")
        stomp.hold(rig.leg_l, s_strike, s_hold, pos=(0.0, 0.2, 1.2), interp="linear")
        stomp.pos(rig.leg_l, 1.45, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.leg_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.leg_l, s_antic, -14.0, -4.0, -2.0, "catmullrom")
        stomp.hold(rig.leg_l, s_strike, s_hold, rot=(20.0, 4.0, -3.0), interp="linear")
        stomp.rot(rig.leg_l, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    if rig.shin_l is not None:
        stomp.rot(rig.shin_l, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.shin_l, s_antic, 16.0, 0.0, 0.0, "catmullrom")
        stomp.hold(rig.shin_l, s_strike, s_hold, rot=(10.0, 0.0, 0.0), interp="linear")
        stomp.rot(rig.shin_l, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    if rig.leg_r is not None:
        stomp.pos(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.pos(rig.leg_r, 0.35, 0.0, 1.2, -0.8, "catmullrom")
        stomp.hold(rig.leg_r, 0.50, 0.65, pos=(0.0, 0.0, -1.6), interp="linear")
        stomp.pos(rig.leg_r, 1.45, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.leg_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.leg_r, 0.35, -24.0, 6.0, 3.0, "catmullrom")
        stomp.hold(rig.leg_r, 0.50, 0.65, rot=(-16.0, -4.0, 2.0), interp="linear")
        stomp.rot(rig.leg_r, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    if rig.shin_r is not None:
        stomp.rot(rig.shin_r, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        stomp.rot(rig.shin_r, 0.35, 28.0, 0.0, 0.0, "catmullrom")
        stomp.hold(rig.shin_r, 0.50, 0.65, rot=(18.0, 0.0, 0.0), interp="linear")
        stomp.rot(rig.shin_r, 1.45, 0.0, 0.0, 0.0, "catmullrom")
    clips.append(stomp.build())

    # 5. death (2.3s, hold): kneeling forward death
    death = ClipBuilder("death", 2.3, "hold", archetype="samurai_iaijutsu")
    death.add_grounded_death(rig, style="forward_kneel", drop_scale=1.0)
    clips.append(death.build())

    return clips


# --- Archetype 2: valkyrie_aerial_paladin ---


def _gen_valkyrie_aerial_paladin(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (3.8s): floating vigil
    idle = ClipBuilder("idle", 3.8, "loop", archetype="valkyrie_aerial_paladin")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 1.4, 0.0)
        idle.pos(w, 0.95, 0.4, 2.6, -0.3)
        idle.pos(w, 1.9, 0.0, 1.2, 0.0)
        idle.pos(w, 2.85, -0.4, 2.4, 0.3)
        idle.rot(w, 0.0, 4.0, 0.0, 0.0)
        idle.rot(w, 1.9, 7.0, 3.0, -2.0)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.torso, 1.9, 0.0, 0.4, -0.2)
        idle.rot(rig.torso, 0.0, -4.0, 0.0, 0.0)
        idle.rot(rig.torso, 1.9, -8.0, -4.0, 2.0)
    if rig.leg_l is not None:
        idle.rot(rig.leg_l, 0.0, 16.0, 0.0, -4.0)
        idle.rot(rig.leg_l, 1.9, 24.0, 0.0, -6.0)
    if rig.leg_r is not None:
        idle.rot(rig.leg_r, 0.0, 10.0, 0.0, 4.0)
        idle.rot(rig.leg_r, 1.9, 18.0, 0.0, 6.0)
    if rig.arm_l is not None:
        idle.rot(rig.arm_l, 0.0, -24.0, 18.0, -14.0)
        idle.rot(rig.arm_l, 1.9, -20.0, 22.0, -10.0)
    if rig.arm_r is not None:
        idle.rot(rig.arm_r, 0.0, -18.0, -12.0, 16.0)
        idle.rot(rig.arm_r, 1.9, -12.0, -8.0, 20.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            idle.pos(wb0, 0.0, 0.0, 0.0, 0.0)
            idle.pos(wb0, 0.95, side_sgn * 0.4, 0.9, 0.3)
            idle.pos(wb0, 1.9, 0.0, -0.2, 0.0)
            idle.pos(wb0, 2.85, side_sgn * 0.35, 0.8, 0.25)
            idle.rot(wb0, 0.0, 4.0, side_sgn * -16.0, side_sgn * -10.0)
            idle.rot(wb0, 0.95, 8.0, side_sgn * -34.0, side_sgn * -24.0)
            idle.rot(wb0, 1.9, 2.0, side_sgn * -12.0, side_sgn * -6.0)
            idle.rot(wb0, 2.85, 7.0, side_sgn * -30.0, side_sgn * -20.0)
            idle.propagate_chain(wchain, driver_track=idle.track(wb0), lag_step=0.14, amp_growth=1.18, start_index=1)
    if rig.weapon_main is not None:
        idle.pos(rig.weapon_main, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.weapon_main, 1.9, 0.0, 0.6, -0.2)
    if rig.shield is not None:
        idle.pos(rig.shield, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.shield, 1.9, 0.2, 0.5, -0.2)
    drv = idle.track(rig.torso or w)
    for ch in rig.cape_chains + rig.hair_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.15, amp_growth=1.22, base_bias=(10.0, 0.0, 0.0))
    clips.append(idle.build())

    # 2. walk (1.3s): winged hover-march
    walk = ClipBuilder("walk", 1.3, "loop", archetype="valkyrie_aerial_paladin")
    if w is not None:
        walk.pos(w, 0.0, 0.6, 1.8, 0.0)
        walk.pos(w, 0.35, 0.0, 3.6, -1.4)
        walk.pos(w, 0.65, -0.6, 1.6, 0.0)
        walk.pos(w, 0.95, 0.0, 3.4, -1.4)
        walk.rot(w, 0.0, 16.0, -4.0, -4.0)
        walk.rot(w, 0.65, 20.0, 4.0, 4.0)
    if rig.torso is not None and rig.torso != w:
        walk.rot(rig.torso, 0.0, 8.0, 5.0, 2.0)
        walk.rot(rig.torso, 0.65, 12.0, -5.0, -2.0)
    if rig.leg_l is not None:
        walk.pos(rig.leg_l, 0.0, 0.0, 0.4, 0.6)
        walk.pos(rig.leg_l, 0.65, 0.0, 1.2, 1.4)
        walk.rot(rig.leg_l, 0.0, 28.0, 0.0, -4.0)
        walk.rot(rig.leg_l, 0.65, 42.0, 0.0, -6.0)
    if rig.leg_r is not None:
        walk.pos(rig.leg_r, 0.0, 0.0, 1.2, 1.4)
        walk.pos(rig.leg_r, 0.65, 0.0, 0.4, 0.6)
        walk.rot(rig.leg_r, 0.0, 40.0, 0.0, 6.0)
        walk.rot(rig.leg_r, 0.65, 24.0, 0.0, 4.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            walk.pos(wb0, 0.0, 0.0, 0.8, 0.4)
            walk.pos(wb0, 0.35, side_sgn * 0.5, -0.8, -0.4)
            walk.pos(wb0, 0.65, 0.0, 0.8, 0.4)
            walk.pos(wb0, 0.95, side_sgn * 0.5, -0.8, -0.4)
            walk.rot(wb0, 0.0, 10.0, side_sgn * -12.0, side_sgn * -36.0)
            walk.rot(wb0, 0.35, -8.0, side_sgn * -42.0, side_sgn * 26.0)
            walk.rot(wb0, 0.65, 10.0, side_sgn * -14.0, side_sgn * -34.0)
            walk.rot(wb0, 0.95, -8.0, side_sgn * -40.0, side_sgn * 24.0)
            walk.propagate_chain(wchain, driver_track=walk.track(wb0), lag_step=0.10, amp_growth=1.18, start_index=1)
    drv_w = walk.track(rig.torso or w)
    for ch in rig.cape_chains + rig.hair_chains:
        walk.propagate_chain(ch, driver_track=drv_w, lag_step=0.10, amp_growth=1.24, base_bias=(24.0, 0.0, 0.0))
    clips.append(walk.build())

    # 3. shield_bash_thrust (1.45s): shield bash + spear thrust
    bash = ClipBuilder("shield_bash_thrust", 1.45, "once", archetype="valkyrie_aerial_paladin")
    bash.add_weighted_combat_5phase(
        rig,
        antic_t=0.35,
        strike_dur=0.12,
        hitstop_dur=0.13,
        follow_t=0.85,
        antic_z=2.4,
        crouch_y=-1.6,
        lunge_z=-5.4,
        lunge_y=0.4,
        torso_coil=(10.0, 32.0, 6.0),
        torso_strike=(-18.0, -44.0, -8.0),
        arm_r_coil=(-72.0, -22.0, 18.0),
        arm_r_strike=(-96.0, 12.0, -8.0),
        arm_l_coil=(-44.0, 48.0, -22.0),
        arm_l_strike=(-68.0, -32.0, 26.0),
        weapon_coil=(-20.0, -8.0, 10.0),
        weapon_strike=(48.0, 8.0, -8.0),
    )
    if rig.shield is not None:
        bash.pos(rig.shield, 0.0, 0.0, 0.0, 0.0)
        bash.pos(rig.shield, 0.35, 0.8, 0.4, 1.4)
        bash.hold(rig.shield, 0.45, 0.60, pos=(-0.6, 0.2, -3.2), interp="linear")
        bash.pos(rig.shield, 1.45, 0.0, 0.0, 0.0)
        bash.rot(rig.shield, 0.0, 0.0, 0.0, 0.0)
        bash.rot(rig.shield, 0.35, 10.0, 24.0, -14.0)
        bash.hold(rig.shield, 0.45, 0.60, rot=(-16.0, -28.0, 18.0), interp="linear")
        bash.rot(rig.shield, 1.45, 0.0, 0.0, 0.0)
    clips.append(bash.build())

    # 4. skyfall_dive (1.9s): skyfall leap Y +11.5u dive slam
    dive = ClipBuilder("skyfall_dive", 1.9, "once", archetype="valkyrie_aerial_paladin")
    if w is not None:
        dive.pos(w, 0.0, 0.0, 1.2, 0.0)
        dive.pos(w, 0.30, 0.0, -2.2, 2.2)
        dive.pos(w, 0.65, 0.0, 11.5, -1.2)
        dive.pos(w, 0.90, 0.0, 11.2, -2.0)
        dive.hold(w, 1.05, 1.20, pos=(0.0, -1.8, -5.2), interp="linear", tremor_pos=(0.35, -0.35, -0.25))
        dive.pos(w, 1.50, 0.0, 0.4, -2.2)
        dive.pos(w, 1.90, 0.0, 1.2, 0.0)

        dive.rot(w, 0.0, 4.0, 0.0, 0.0)
        dive.rot(w, 0.30, 22.0, 0.0, 0.0)
        dive.rot(w, 0.65, -24.0, 0.0, 0.0)
        dive.rot(w, 0.90, 38.0, 0.0, 0.0)
        dive.hold(w, 1.05, 1.20, rot=(28.0, 0.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 1.5))
        dive.rot(w, 1.90, 4.0, 0.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        dive.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
        dive.rot(rig.torso, 0.30, 18.0, 0.0, 0.0)
        dive.rot(rig.torso, 0.65, -30.0, -16.0, 0.0)
        dive.hold(rig.torso, 1.05, 1.20, rot=(36.0, 24.0, 0.0), interp="linear", tremor_rot=(2.5, -1.5, 0.0))
        dive.rot(rig.torso, 1.55, 12.0, 8.0, 0.0)
        dive.rot(rig.torso, 1.90, 0.0, 0.0, 0.0)
    if rig.arm_r is not None:
        dive.rot(rig.arm_r, 0.0, -15.0, 0.0, 12.0)
        dive.rot(rig.arm_r, 0.65, -155.0, -14.0, 22.0)
        dive.hold(rig.arm_r, 1.05, 1.20, rot=(38.0, 18.0, -16.0), interp="linear", tremor_rot=(2.5, 1.5, -1.5))
        dive.rot(rig.arm_r, 1.90, -15.0, 0.0, 12.0)
    if rig.weapon_main is not None:
        dive.pos(rig.weapon_main, 0.0, 0.0, 0.0, 0.0)
        dive.pos(rig.weapon_main, 0.65, 0.0, 2.2, 0.5)
        dive.hold(rig.weapon_main, 1.05, 1.20, pos=(0.0, -2.4, -2.0), interp="linear")
        dive.pos(rig.weapon_main, 1.90, 0.0, 0.0, 0.0)
        dive.rot(rig.weapon_main, 0.0, 0.0, 0.0, 0.0)
        dive.rot(rig.weapon_main, 0.65, -52.0, 0.0, 0.0)
        dive.hold(rig.weapon_main, 1.05, 1.20, rot=(68.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 2.0))
        dive.rot(rig.weapon_main, 1.90, 0.0, 0.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            dive.pos(wb0, 0.0, 0.0, 0.0, 0.0)
            dive.pos(wb0, 0.65, side_sgn * 0.6, 1.4, 0.8)
            dive.hold(wb0, 1.05, 1.20, pos=(side_sgn * 1.0, -0.6, -0.5), interp="linear")
            dive.pos(wb0, 1.90, 0.0, 0.0, 0.0)
            dive.rot(wb0, 0.0, 0.0, side_sgn * -16.0, side_sgn * -12.0)
            dive.rot(wb0, 0.30, 14.0, side_sgn * -8.0, side_sgn * -42.0)
            dive.rot(wb0, 0.65, -18.0, side_sgn * -46.0, side_sgn * 34.0)
            dive.rot(wb0, 0.90, 22.0, side_sgn * -60.0, side_sgn * -20.0)
            dive.hold(wb0, 1.05, 1.20, rot=(-10.0, side_sgn * -52.0, side_sgn * 38.0), interp="linear")
            dive.rot(wb0, 1.90, 0.0, side_sgn * -16.0, side_sgn * -12.0)
            dive.propagate_chain(wchain, driver_track=dive.track(wb0), lag_step=0.10, amp_growth=1.18, start_index=1)
    drv_d = dive.track(rig.torso or w)
    for ch in rig.cape_chains:
        dive.propagate_chain(ch, driver_track=drv_d, lag_step=0.12, amp_growth=1.22, base_bias=(22.0, 0.0, 0.0))
    clips.append(dive.build())

    # 5. aegis_prayer (1.8s): levitating shield prayer + radiant wing spread
    prayer = ClipBuilder("aegis_prayer", 1.8, "once", archetype="valkyrie_aerial_paladin")
    if w is not None:
        prayer.pos(w, 0.0, 0.0, 1.2, 0.0)
        prayer.pos(w, 0.45, 0.0, 0.6, 1.4)
        prayer.hold(w, 0.60, 0.95, pos=(0.0, 4.0, -0.6), interp="linear", tremor_pos=(0.0, 0.2, 0.0))
        prayer.pos(w, 1.40, 0.0, 2.2, 0.0)
        prayer.pos(w, 1.80, 0.0, 1.2, 0.0)
    if rig.torso is not None and rig.torso != w:
        prayer.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
        prayer.rot(rig.torso, 0.45, 16.0, 0.0, 0.0)
        prayer.hold(rig.torso, 0.60, 0.95, rot=(-22.0, 0.0, 0.0), interp="linear", tremor_rot=(1.5, 0.0, 0.0))
        prayer.rot(rig.torso, 1.80, 0.0, 0.0, 0.0)
    if rig.arm_l is not None:
        prayer.rot(rig.arm_l, 0.0, -24.0, 18.0, -14.0)
        prayer.rot(rig.arm_l, 0.45, -48.0, 32.0, -12.0)
        prayer.hold(rig.arm_l, 0.60, 0.95, rot=(-124.0, -18.0, -36.0), interp="linear")
        prayer.rot(rig.arm_l, 1.80, -24.0, 18.0, -14.0)
    if rig.arm_r is not None:
        prayer.rot(rig.arm_r, 0.0, -18.0, -12.0, 16.0)
        prayer.rot(rig.arm_r, 0.45, -42.0, -24.0, 12.0)
        prayer.hold(rig.arm_r, 0.60, 0.95, rot=(-120.0, 18.0, 34.0), interp="linear")
        prayer.rot(rig.arm_r, 1.80, -18.0, -12.0, 16.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            prayer.rot(wb0, 0.0, 0.0, side_sgn * -16.0, side_sgn * -10.0)
            prayer.rot(wb0, 0.45, 8.0, side_sgn * 14.0, side_sgn * -24.0)
            prayer.hold(wb0, 0.60, 0.95, rot=(-14.0, side_sgn * -56.0, side_sgn * 28.0), interp="linear")
            prayer.rot(wb0, 1.80, 0.0, side_sgn * -16.0, side_sgn * -10.0)
            prayer.propagate_chain(wchain, driver_track=prayer.track(wb0), lag_step=0.12, amp_growth=1.18, start_index=1)
    clips.append(prayer.build())

    # 6. death (2.4s, hold): wing-fold death
    death = ClipBuilder("death", 2.4, "hold", archetype="valkyrie_aerial_paladin")
    death.add_grounded_death(rig, style="wing_fold", drop_scale=1.05)
    clips.append(death.build())

    return clips


# --- Archetype 3: elder_dragon_wyrm ---


def _author_quadruped_gait(
    cb: ClipBuilder,
    rig: RigMap,
    *,
    drop_y: float = -1.8,
    lift_y: float = 0.8,
    sway_x: float = 0.8,
    surge_z: float = -1.2,
    leg_amp: float = 34.0,
    foot_lift_y: float = 2.0,
    gallop: bool = False,
) -> None:
    """Author a 4-legged quadruped walk/prowl or bounding gallop with suspension phase."""
    L = cb.length
    t1 = snap_tick(L * 0.25)
    t2 = snap_tick(L * 0.50)
    t3 = snap_tick(L * 0.75)

    weight = rig.root or rig.pelvis
    if weight is not None:
        if gallop:
            # Gallop: contact crouch at 0.0, pushoff at 0.25, aerial suspension peak at 0.55, landing at 0.85
            t_susp = snap_tick(L * 0.55)
            t_land = snap_tick(L * 0.85)
            cb.pos(weight, 0.0, 0.0, drop_y, 0.4)
            cb.pos(weight, t1, 0.2, lift_y * 0.6, surge_z * 1.2)
            cb.pos(weight, t_susp, 0.0, lift_y * 2.4, surge_z * 1.8)
            cb.pos(weight, t_land, -0.2, drop_y * 1.15, 0.2, "linear")
            cb.pos(weight, L, 0.0, drop_y, 0.4)

            cb.rot(weight, 0.0, 12.0, 0.0, 0.0)
            cb.rot(weight, t1, -14.0, 0.0, 0.0)
            cb.rot(weight, t_susp, -4.0, 0.0, 0.0)
            cb.rot(weight, t_land, 16.0, 0.0, 0.0)
            cb.rot(weight, L, 12.0, 0.0, 0.0)
        else:
            cb.pos(weight, 0.0, sway_x, drop_y, 0.0)
            cb.pos(weight, t1, 0.0, lift_y, surge_z)
            cb.pos(weight, t2, -sway_x, drop_y, 0.0)
            cb.pos(weight, t3, 0.0, lift_y, surge_z)
            cb.pos(weight, L, sway_x, drop_y, 0.0)

            cb.rot(weight, 0.0, 4.0, -5.0, -3.0)
            cb.rot(weight, t1, 0.0, 0.0, 0.0)
            cb.rot(weight, t2, 4.0, 5.0, 3.0)
            cb.rot(weight, t3, 0.0, 0.0, 0.0)
            cb.rot(weight, L, 4.0, -5.0, -3.0)

    if rig.torso is not None and rig.torso != weight:
        cb.pos(rig.torso, 0.0, 0.0, -0.4, 0.2)
        cb.pos(rig.torso, t1, 0.0, 0.5, -0.4)
        cb.pos(rig.torso, t2, 0.0, -0.4, 0.2)
        cb.pos(rig.torso, t3, 0.0, 0.5, -0.4)
        cb.rot(rig.torso, 0.0, 6.0 if not gallop else -10.0, 6.0, 2.0)
        cb.rot(rig.torso, t2, 6.0 if not gallop else 14.0, -6.0, -2.0)

    # Diagonal phase offsets for walk/prowl (FL=0, BR=0.1, FR=0.5, BL=0.6)
    # Transverse rotary gallop (FL=0.0, FR=0.15, BL=0.55, BR=0.70)
    phases = (
        {"fl": 0.0, "fr": 0.15, "bl": 0.55, "br": 0.70}
        if gallop
        else {"fl": 0.0, "br": 0.10, "fr": 0.50, "bl": 0.60}
    )
    for slot, ph in phases.items():
        lb = rig.quad_legs.get(slot)
        if lb is None:
            continue
        ts_0 = snap_tick((ph * L) % L)
        ts_1 = snap_tick(((ph + 0.25) * L) % L)
        ts_2 = snap_tick(((ph + 0.50) * L) % L)
        ts_3 = snap_tick(((ph + 0.75) * L) % L)
        cb.pos(lb, ts_0, 0.0, 0.0, -1.0)
        cb.pos(lb, ts_1, 0.0, 0.0, 0.2)
        cb.pos(lb, ts_2, 0.0, 0.0, 1.0)
        cb.pos(lb, ts_3, 0.0, foot_lift_y, -0.4)

        cb.rot(lb, ts_0, -leg_amp, 0.0, 0.0)
        cb.rot(lb, ts_1, 4.0, 0.0, 0.0)
        cb.rot(lb, ts_2, leg_amp * 0.9, 0.0, 0.0)
        cb.rot(lb, ts_3, -leg_amp * 0.4, 0.0, 0.0)

        sb = rig.quad_shins.get(slot)
        if sb is not None:
            cb.rot(sb, ts_0, 8.0, 0.0, 0.0)
            cb.rot(sb, ts_2, 18.0, 0.0, 0.0)
            cb.rot(sb, ts_3, 44.0, 0.0, 0.0)

    drv = cb.track(rig.torso or weight)
    if rig.neck_chain:
        cb.propagate_chain(rig.neck_chain, driver_track=drv, lag_step=0.10, amp_growth=1.12, axis_weights=(0.7, -0.8, 0.5))
    for tail in rig.tail_chains:
        cb.propagate_chain(tail, driver_track=drv, lag_step=0.10, amp_growth=1.22, axis_weights=(0.5, 1.4, 0.4))


def _gen_elder_dragon_wyrm(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (4.2s): bellows chest breath
    idle = ClipBuilder("idle", 4.2, "loop", archetype="elder_dragon_wyrm")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0)
        idle.pos(w, 1.4, 0.0, 0.6, -0.3)
        idle.pos(w, 2.2, 0.0, 0.8, -0.4)
        idle.pos(w, 3.4, 0.0, -0.3, 0.2)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.torso, 1.6, 0.0, 1.1, -0.5)
        idle.pos(rig.torso, 2.4, 0.0, 1.2, -0.5)
        idle.pos(rig.torso, 3.6, 0.0, -0.2, 0.2)
        idle.rot(rig.torso, 0.0, 4.0, 0.0, 0.0)
        idle.rot(rig.torso, 1.8, -8.0, 4.0, 0.0)
        idle.rot(rig.torso, 3.4, 6.0, -4.0, 0.0)
    if rig.neck_chain:
        nb0 = rig.neck_chain[0]
        idle.pos(nb0, 0.0, 0.0, 0.0, 0.0)
        idle.pos(nb0, 1.6, 0.0, 0.9, -0.7)
        idle.pos(nb0, 3.2, 0.0, -0.4, 0.4)
        idle.rot(nb0, 0.0, 6.0, -4.0, 0.0)
        idle.rot(nb0, 1.6, -10.0, 6.0, -2.0)
        idle.rot(nb0, 3.2, 8.0, -6.0, 2.0)
        idle.propagate_chain(rig.neck_chain, driver_track=idle.track(nb0), lag_step=0.14, amp_growth=1.15, start_index=1)
    if rig.head is not None:
        idle.pos(rig.head, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.head, 1.8, 0.0, 0.6, -0.5)
        idle.pos(rig.head, 3.3, 0.0, -0.3, 0.3)
        idle.rot(rig.head, 0.0, -4.0, 6.0, 0.0)
        idle.rot(rig.head, 1.8, -12.0, -8.0, 3.0)
        idle.rot(rig.head, 3.3, 4.0, 8.0, -3.0)
    if rig.jaw is not None:
        idle.rot(rig.jaw, 0.0, 4.0, 0.0, 0.0)
        idle.rot(rig.jaw, 1.7, 16.0, 0.0, 0.0)
        idle.rot(rig.jaw, 2.5, 14.0, 0.0, 0.0)
        idle.rot(rig.jaw, 3.5, 3.0, 0.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            idle.pos(wb0, 0.0, 0.0, 0.0, 0.0)
            idle.pos(wb0, 1.8, side_sgn * 0.5, 1.2, 0.4)
            idle.pos(wb0, 3.3, 0.0, -0.3, 0.0)
            idle.rot(wb0, 0.0, 4.0, side_sgn * -18.0, side_sgn * -14.0)
            idle.rot(wb0, 1.8, -4.0, side_sgn * -28.0, side_sgn * -24.0)
            idle.rot(wb0, 3.3, 6.0, side_sgn * -14.0, side_sgn * -10.0)
            idle.propagate_chain(wchain, driver_track=idle.track(wb0), lag_step=0.16, amp_growth=1.18, start_index=1)
    for tail in rig.tail_chains:
        if tail:
            tb0 = tail[0]
            idle.pos(tb0, 0.0, 0.4, 0.0, 0.0)
            idle.pos(tb0, 2.1, -0.4, 0.3, 0.4)
            idle.rot(tb0, 0.0, -4.0, 12.0, 0.0)
            idle.rot(tb0, 1.05, -2.0, 0.0, 0.0)
            idle.rot(tb0, 2.1, -6.0, -14.0, 0.0)
            idle.rot(tb0, 3.15, -2.0, 0.0, 0.0)
            idle.propagate_chain(tail, driver_track=idle.track(tb0), lag_step=0.16, amp_growth=1.22, start_index=1)
    clips.append(idle.build())

    # 2. walk (1.6s): heavy quadruped prowl
    walk = ClipBuilder("walk", 1.6, "loop", archetype="elder_dragon_wyrm")
    _author_quadruped_gait(
        walk,
        rig,
        drop_y=-2.0,
        lift_y=0.6,
        sway_x=1.0,
        surge_z=-1.3,
        leg_amp=30.0,
        foot_lift_y=2.2,
        gallop=False,
    )
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            walk.rot(wb0, 0.0, 8.0, side_sgn * -24.0, side_sgn * -18.0)
            walk.rot(wb0, 0.4, 2.0, side_sgn * -30.0, side_sgn * -12.0)
            walk.rot(wb0, 0.8, 10.0, side_sgn * -22.0, side_sgn * -20.0)
            walk.rot(wb0, 1.2, 2.0, side_sgn * -30.0, side_sgn * -12.0)
            walk.propagate_chain(wchain, driver_track=walk.track(wb0), lag_step=0.12, amp_growth=1.18, start_index=1)
    clips.append(walk.build())

    # 3. hover_wingbeat (1.4s): true aerodynamic wingbeat hover (+3.5u lift on downstroke, -1.5u dip on upstroke)
    hover = ClipBuilder("hover_wingbeat", 1.4, "loop", archetype="elder_dragon_wyrm")
    if w is not None:
        hover.pos(w, 0.0, 0.0, -1.5, 0.4)
        hover.pos(w, 0.35, 0.0, 0.2, 0.0)
        hover.pos(w, 0.70, 0.0, 3.5, -0.8)
        hover.pos(w, 1.05, 0.0, 1.6, -0.3)
        hover.rot(w, 0.0, -16.0, 0.0, 0.0)
        hover.rot(w, 0.70, -28.0, 0.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        hover.pos(rig.torso, 0.0, 0.0, -0.4, 0.0)
        hover.pos(rig.torso, 0.70, 0.0, 0.9, -0.4)
        hover.rot(rig.torso, 0.0, -10.0, 0.0, 0.0)
        hover.rot(rig.torso, 0.70, -20.0, 0.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            # Upstroke prep at 0.0-0.25 -> powerful downstroke 0.25-0.65 (drives body lift Y +3.5u)
            hover.pos(wb0, 0.0, 0.0, 1.2, 0.6)
            hover.pos(wb0, 0.25, side_sgn * 0.5, 1.6, 0.8)
            hover.pos(wb0, 0.65, side_sgn * 0.8, -1.4, -0.6)
            hover.pos(wb0, 1.05, 0.0, 0.4, 0.2)
            hover.rot(wb0, 0.0, 12.0, side_sgn * -18.0, side_sgn * -48.0)
            hover.rot(wb0, 0.25, 18.0, side_sgn * -24.0, side_sgn * -56.0)
            hover.rot(wb0, 0.65, -24.0, side_sgn * -12.0, side_sgn * 44.0)
            hover.rot(wb0, 1.05, -6.0, side_sgn * -34.0, side_sgn * -8.0)
            hover.propagate_chain(wchain, driver_track=hover.track(wb0), lag_step=0.14, amp_growth=1.20, start_index=1)
    for slot, lb in rig.quad_legs.items():
        hover.pos(lb, 0.0, 0.0, -0.6, 0.5)
        hover.pos(lb, 0.70, 0.0, -1.4, 1.0)
        hover.rot(lb, 0.0, 36.0, 0.0, 0.0)
        hover.rot(lb, 0.75, 52.0, 0.0, 0.0)
    if rig.head is not None:
        hover.pos(rig.head, 0.0, 0.0, 0.8, -0.4)
        hover.pos(rig.head, 0.70, 0.0, -0.8, -0.8)
    for tail in rig.tail_chains:
        if tail:
            tb0 = tail[0]
            hover.rot(tb0, 0.0, 18.0, 6.0, 0.0)
            hover.rot(tb0, 0.70, -14.0, -6.0, 0.0)
            hover.propagate_chain(tail, driver_track=hover.track(tb0), lag_step=0.12, amp_growth=1.22, start_index=1)
    clips.append(hover.build())

    # 4. sweeping_breath (2.1s): jaw-wide sweeping fire breath
    breath = ClipBuilder("sweeping_breath", 2.1, "once", archetype="elder_dragon_wyrm")
    if w is not None:
        breath.pos(w, 0.0, 0.0, 0.0, 0.0)
        breath.pos(w, 0.55, 0.0, -2.2, 3.2)
        breath.hold(w, 0.70, 0.85, pos=(0.0, 0.8, -4.4), interp="linear", tremor_pos=(0.3, 0.3, -0.3))
        breath.pos(w, 1.45, 0.0, 0.4, -3.6)
        breath.pos(w, 2.10, 0.0, 0.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        breath.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
        breath.rot(rig.torso, 0.55, -24.0, -22.0, 0.0)
        breath.hold(rig.torso, 0.70, 0.85, rot=(14.0, -34.0, -6.0), interp="linear", tremor_rot=(2.0, 0.0, 1.5))
        breath.rot(rig.torso, 1.45, 16.0, 36.0, 6.0)
        breath.rot(rig.torso, 2.10, 0.0, 0.0, 0.0)
    if rig.neck_chain:
        nb0 = rig.neck_chain[0]
        breath.pos(nb0, 0.0, 0.0, 0.0, 0.0)
        breath.pos(nb0, 0.55, 0.0, 1.2, 2.4)
        breath.hold(nb0, 0.70, 1.45, pos=(0.0, 0.4, -3.2), interp="linear")
        breath.pos(nb0, 2.10, 0.0, 0.0, 0.0)
        breath.rot(nb0, 0.0, 0.0, 0.0, 0.0)
        breath.rot(nb0, 0.55, -36.0, -18.0, 0.0)
        breath.hold(nb0, 0.70, 0.85, rot=(22.0, -38.0, 0.0), interp="linear", tremor_rot=(2.5, -2.0, 0.0))
        breath.rot(nb0, 1.45, 18.0, 42.0, 0.0)
        breath.rot(nb0, 2.10, 0.0, 0.0, 0.0)
        breath.propagate_chain(rig.neck_chain, driver_track=breath.track(nb0), lag_step=0.10, amp_growth=1.15, start_index=1)
    if rig.head is not None:
        breath.pos(rig.head, 0.0, 0.0, 0.0, 0.0)
        breath.pos(rig.head, 0.55, 0.0, 1.0, 1.6)
        breath.hold(rig.head, 0.70, 1.45, pos=(0.0, 0.0, -2.4), interp="linear")
        breath.pos(rig.head, 2.10, 0.0, 0.0, 0.0)
        breath.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
        breath.rot(rig.head, 0.55, -28.0, -16.0, 0.0)
        breath.hold(rig.head, 0.70, 0.85, rot=(12.0, -30.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 2.0))
        breath.rot(rig.head, 1.45, 10.0, 34.0, 0.0)
        breath.rot(rig.head, 2.10, 0.0, 0.0, 0.0)
    if rig.jaw is not None:
        breath.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0)
        breath.rot(rig.jaw, 0.55, 14.0, 0.0, 0.0)
        breath.hold(rig.jaw, 0.70, 1.45, rot=(52.0, 0.0, 0.0), interp="linear", tremor_rot=(4.0, 0.0, 0.0))
        breath.rot(rig.jaw, 1.75, 16.0, 0.0, 0.0)
        breath.rot(rig.jaw, 2.10, 0.0, 0.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            breath.rot(wb0, 0.0, 0.0, side_sgn * -18.0, side_sgn * -12.0)
            breath.rot(wb0, 0.55, 12.0, side_sgn * -8.0, side_sgn * -40.0)
            breath.hold(wb0, 0.70, 1.45, rot=(-18.0, side_sgn * -48.0, side_sgn * 18.0), interp="linear")
            breath.rot(wb0, 2.10, 0.0, side_sgn * -18.0, side_sgn * -12.0)
            breath.propagate_chain(wchain, driver_track=breath.track(wb0), lag_step=0.12, amp_growth=1.18, start_index=1)
    drv_b = breath.track(rig.torso or w)
    for tail in rig.tail_chains:
        breath.propagate_chain(tail, driver_track=drv_b, lag_step=0.12, amp_growth=1.22, axis_weights=(0.4, -1.1, 0.3))
    clips.append(breath.build())

    # 5. claw_rend (1.45s): 5-phase heavy foreclaw swipe
    rend = ClipBuilder("claw_rend", 1.45, "once", archetype="elder_dragon_wyrm")
    rend.add_weighted_combat_5phase(
        rig,
        antic_t=0.40,
        strike_dur=0.12,
        hitstop_dur=0.13,
        follow_t=0.90,
        antic_z=2.8,
        crouch_y=-2.0,
        lunge_z=-5.2,
        lunge_y=-0.8,
        torso_coil=(-16.0, -34.0, -8.0),
        torso_strike=(20.0, 44.0, 10.0),
    )
    fr_leg = rig.quad_legs.get("fr")
    if fr_leg is not None:
        rend.pos(fr_leg, 0.0, 0.0, 0.0, 0.0)
        rend.pos(fr_leg, 0.40, 1.2, 4.5, 1.5)
        rend.hold(fr_leg, 0.52, 0.65, pos=(-2.4, 1.2, -4.2), interp="linear")
        rend.pos(fr_leg, 1.45, 0.0, 0.0, 0.0)
        rend.rot(fr_leg, 0.0, 0.0, 0.0, 0.0)
        rend.rot(fr_leg, 0.40, -92.0, -24.0, 26.0)
        rend.hold(fr_leg, 0.52, 0.65, rot=(34.0, 46.0, -22.0), interp="linear", tremor_rot=(2.5, 2.0, 0.0))
        rend.rot(fr_leg, 1.45, 0.0, 0.0, 0.0)
    clips.append(rend.build())

    # 6. death (2.7s, hold): massive dragon crash death
    death = ClipBuilder("death", 2.7, "hold", archetype="elder_dragon_wyrm")
    death.add_grounded_death(rig, style="side_roll", drop_scale=1.1)
    clips.append(death.build())

    return clips


# --- Archetype 4: phoenix_raptor ---


def _gen_phoenix_raptor(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (3.2s): soaring figure-8 hover
    idle = ClipBuilder("idle", 3.2, "loop", archetype="phoenix_raptor")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 2.0, 0.0)
        idle.pos(w, 0.8, 1.6, 3.4, -0.6)
        idle.pos(w, 1.6, 0.0, 1.8, 0.4)
        idle.pos(w, 2.4, -1.6, 3.4, -0.6)
        idle.rot(w, 0.0, -8.0, 0.0, 0.0)
        idle.rot(w, 0.8, -14.0, 8.0, -10.0)
        idle.rot(w, 1.6, -6.0, 0.0, 0.0)
        idle.rot(w, 2.4, -14.0, -8.0, 10.0)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, -0.3, 0.0)
        idle.pos(rig.torso, 0.8, 0.3, 0.5, -0.3)
        idle.pos(rig.torso, 1.6, 0.0, -0.3, 0.2)
        idle.pos(rig.torso, 2.4, -0.3, 0.5, -0.3)
        idle.rot(rig.torso, 0.0, -4.0, 0.0, 0.0)
        idle.rot(rig.torso, 0.8, -10.0, 6.0, -6.0)
        idle.rot(rig.torso, 2.4, -10.0, -6.0, 6.0)
    if rig.head is not None:
        idle.pos(rig.head, 0.0, 0.0, 0.4, -0.4)
        idle.pos(rig.head, 0.8, -0.4, -0.4, -0.8)
        idle.pos(rig.head, 1.6, 0.0, 0.5, -0.3)
        idle.pos(rig.head, 2.4, 0.4, -0.4, -0.8)
        idle.rot(rig.head, 0.0, 4.0, 0.0, 0.0)
        idle.rot(rig.head, 0.8, 8.0, -6.0, 4.0)
        idle.rot(rig.head, 2.4, 8.0, 6.0, -4.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            idle.pos(wb0, 0.0, 0.0, 0.8, 0.3)
            idle.pos(wb0, 0.8, side_sgn * 0.5, -0.8, -0.4)
            idle.pos(wb0, 1.6, 0.0, 0.8, 0.3)
            idle.pos(wb0, 2.4, side_sgn * 0.5, -0.8, -0.4)
            idle.rot(wb0, 0.0, 8.0, side_sgn * -16.0, side_sgn * -36.0)
            idle.rot(wb0, 0.8, -14.0, side_sgn * -24.0, side_sgn * 34.0)
            idle.rot(wb0, 1.6, 8.0, side_sgn * -16.0, side_sgn * -36.0)
            idle.rot(wb0, 2.4, -14.0, side_sgn * -24.0, side_sgn * 34.0)
            idle.propagate_chain(wchain, driver_track=idle.track(wb0), lag_step=0.14, amp_growth=1.20, start_index=1)
    for tail in rig.tail_chains:
        if tail:
            tb0 = tail[0]
            idle.pos(tb0, 0.0, 0.3, -0.3, 0.2)
            idle.pos(tb0, 1.6, -0.3, 0.4, -0.2)
            idle.rot(tb0, 0.0, 14.0, 8.0, 0.0)
            idle.rot(tb0, 0.8, -10.0, -12.0, 0.0)
            idle.rot(tb0, 1.6, 16.0, 10.0, 0.0)
            idle.rot(tb0, 2.4, -10.0, -10.0, 0.0)
            idle.propagate_chain(tail, driver_track=idle.track(tb0), lag_step=0.14, amp_growth=1.24, start_index=1)
    clips.append(idle.build())

    # 2. walk (1.3s): glide swoop
    walk = ClipBuilder("walk", 1.3, "loop", archetype="phoenix_raptor")
    if w is not None:
        walk.pos(w, 0.0, 0.0, 3.2, 0.6)
        walk.pos(w, 0.35, 1.4, 0.4, -2.2)
        walk.pos(w, 0.65, 0.0, 2.8, -0.4)
        walk.pos(w, 0.95, -1.4, 0.6, -2.0)
        walk.rot(w, 0.0, 24.0, 0.0, 0.0)
        walk.rot(w, 0.35, 36.0, 10.0, -18.0)
        walk.rot(w, 0.65, 14.0, 0.0, 0.0)
        walk.rot(w, 0.95, 36.0, -10.0, 18.0)
    if rig.torso is not None and rig.torso != w:
        walk.pos(rig.torso, 0.0, 0.0, 0.4, 0.3)
        walk.pos(rig.torso, 0.35, 0.4, -0.4, -0.8)
        walk.pos(rig.torso, 0.65, 0.0, 0.3, 0.1)
        walk.pos(rig.torso, 0.95, -0.4, -0.4, -0.8)
    if rig.head is not None:
        walk.pos(rig.head, 0.0, 0.0, 0.3, -0.6)
        walk.pos(rig.head, 0.35, -0.3, -0.5, -1.4)
        walk.pos(rig.head, 0.65, 0.0, 0.4, -0.5)
        walk.pos(rig.head, 0.95, 0.3, -0.5, -1.4)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            walk.pos(wb0, 0.0, side_sgn * 0.4, 0.6, 0.4)
            walk.pos(wb0, 0.35, side_sgn * -0.5, -0.4, 1.2)
            walk.pos(wb0, 0.65, side_sgn * 0.4, 0.8, 0.2)
            walk.pos(wb0, 0.95, side_sgn * -0.5, -0.4, 1.2)
            walk.rot(wb0, 0.0, -6.0, side_sgn * -36.0, side_sgn * -18.0)
            walk.rot(wb0, 0.35, 14.0, side_sgn * -54.0, side_sgn * 14.0)
            walk.rot(wb0, 0.65, -12.0, side_sgn * -24.0, side_sgn * -32.0)
            walk.rot(wb0, 0.95, 14.0, side_sgn * -54.0, side_sgn * 14.0)
            walk.propagate_chain(wchain, driver_track=walk.track(wb0), lag_step=0.10, amp_growth=1.18, start_index=1)
    for tail in rig.tail_chains:
        if tail:
            walk.pos(tail[0], 0.0, 0.0, 0.3, 0.4)
            walk.pos(tail[0], 0.65, 0.0, -0.4, 0.8)
            walk.propagate_chain(tail, driver_track=walk.track(w), lag_step=0.10, amp_growth=1.22, axis_weights=(0.8, 0.9, 0.6))
    clips.append(walk.build())

    # 3. supernova_divebomb (1.85s): tucked supernova divebomb
    dive = ClipBuilder("supernova_divebomb", 1.85, "once", archetype="phoenix_raptor")
    if w is not None:
        dive.pos(w, 0.0, 0.0, 2.0, 0.0)
        dive.pos(w, 0.45, 0.0, 7.5, 3.0)
        dive.pos(w, 0.70, 0.0, 6.2, 1.5)
        dive.hold(w, 0.85, 1.00, pos=(0.0, -2.6, -6.4), interp="linear", tremor_pos=(0.35, -0.35, -0.35))
        dive.pos(w, 1.35, 0.0, 1.8, -2.8)
        dive.pos(w, 1.85, 0.0, 2.0, 0.0)

        dive.rot(w, 0.0, -8.0, 0.0, 0.0)
        dive.rot(w, 0.45, -42.0, 0.0, 0.0)
        dive.rot(w, 0.70, 66.0, 0.0, 0.0)
        dive.hold(w, 0.85, 1.00, rot=(18.0, 0.0, 0.0), interp="linear", tremor_rot=(2.5, 2.0, 2.0))
        dive.rot(w, 1.35, -22.0, 0.0, 0.0)
        dive.rot(w, 1.85, -8.0, 0.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        dive.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        dive.pos(rig.torso, 0.45, 0.0, 0.8, 0.6)
        dive.hold(rig.torso, 0.85, 1.00, pos=(0.0, -1.2, -1.4), interp="linear")
        dive.pos(rig.torso, 1.85, 0.0, 0.0, 0.0)
    if rig.head is not None:
        dive.pos(rig.head, 0.0, 0.0, 0.0, 0.0)
        dive.pos(rig.head, 0.70, 0.0, -0.6, -1.8)
        dive.hold(rig.head, 0.85, 1.00, pos=(0.0, 0.4, -2.2), interp="linear")
        dive.pos(rig.head, 1.85, 0.0, 0.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            dive.pos(wb0, 0.0, 0.0, 0.0, 0.0)
            dive.pos(wb0, 0.45, side_sgn * -0.8, 0.8, 1.6)
            dive.hold(wb0, 0.85, 1.00, pos=(side_sgn * 1.4, -0.4, -0.8), interp="linear")
            dive.pos(wb0, 1.85, 0.0, 0.0, 0.0)
            dive.rot(wb0, 0.0, 0.0, side_sgn * -18.0, side_sgn * -14.0)
            dive.rot(wb0, 0.45, 22.0, side_sgn * -64.0, side_sgn * -36.0)
            dive.rot(wb0, 0.70, 28.0, side_sgn * -72.0, side_sgn * -44.0)
            dive.hold(wb0, 0.85, 1.00, rot=(-24.0, side_sgn * 14.0, side_sgn * 32.0), interp="linear", tremor_rot=(3.0, 0.0, 2.5))
            dive.rot(wb0, 1.40, -10.0, side_sgn * -24.0, side_sgn * 12.0)
            dive.rot(wb0, 1.85, 0.0, side_sgn * -18.0, side_sgn * -14.0)
            dive.propagate_chain(wchain, driver_track=dive.track(wb0), lag_step=0.10, amp_growth=1.20, start_index=1)
    for tail in rig.tail_chains:
        dive.propagate_chain(tail, driver_track=dive.track(w), lag_step=0.12, amp_growth=1.25, axis_weights=(0.8, 0.6, 0.5))
    clips.append(dive.build())

    # 4. rebirth_spiral (2.0s): ember curl -> 360 corkscrew ascent -> unfurl
    spiral = ClipBuilder("rebirth_spiral", 2.0, "once", archetype="phoenix_raptor")
    if w is not None:
        spiral.pos(w, 0.0, 0.0, 2.0, 0.0)
        spiral.pos(w, 0.40, 0.0, -1.8, 1.8)
        spiral.pos(w, 0.75, 0.8, 3.4, -1.0)
        spiral.hold(w, 1.00, 1.20, pos=(0.0, 7.2, -1.6), interp="linear", tremor_pos=(0.25, 0.25, 0.0))
        spiral.pos(w, 1.60, 0.0, 3.6, -0.4)
        spiral.pos(w, 2.00, 0.0, 2.0, 0.0)

        spiral.rot(w, 0.0, -8.0, 0.0, 0.0)
        spiral.rot(w, 0.40, 32.0, -30.0, 0.0)
        spiral.rot(w, 0.70, -18.0, 180.0, 14.0)
        spiral.hold(w, 1.00, 1.20, rot=(-26.0, 360.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 0.0))
        spiral.rot(w, 2.00, -8.0, 360.0, 0.0)
    for side_sgn, wchain in ((-1.0, rig.wing_l_chain), (1.0, rig.wing_r_chain)):
        if wchain:
            wb0 = wchain[0]
            spiral.pos(wb0, 0.0, 0.0, 0.0, 0.0)
            spiral.pos(wb0, 0.40, side_sgn * -0.8, -0.4, -0.8)
            spiral.hold(wb0, 1.00, 1.20, pos=(side_sgn * 1.4, 0.8, 0.4), interp="linear")
            spiral.pos(wb0, 2.00, 0.0, 0.0, 0.0)
            spiral.rot(wb0, 0.0, 0.0, side_sgn * -18.0, side_sgn * -14.0)
            spiral.rot(wb0, 0.40, 18.0, side_sgn * 38.0, side_sgn * -24.0)
            spiral.hold(wb0, 1.00, 1.20, rot=(-20.0, side_sgn * -54.0, side_sgn * 30.0), interp="linear")
            spiral.rot(wb0, 2.00, 0.0, side_sgn * -18.0, side_sgn * -14.0)
            spiral.propagate_chain(wchain, driver_track=spiral.track(wb0), lag_step=0.12, amp_growth=1.18, start_index=1)
    for tail in rig.tail_chains:
        spiral.propagate_chain(tail, driver_track=spiral.track(w), lag_step=0.12, amp_growth=1.22, axis_weights=(0.7, 0.4, 0.6))
    clips.append(spiral.build())

    # 5. death (2.2s, hold): aerial plummet death
    death = ClipBuilder("death", 2.2, "hold", archetype="phoenix_raptor")
    death.add_grounded_death(rig, style="aerial_plummet", drop_scale=1.05)
    clips.append(death.build())

    return clips


# --- Archetype 5: serpent_leviathan ---


def _collect_serpent_chain(rig: RigMap) -> List[BoneRef]:
    """Assemble full head-to-tail undulating chain for serpent/leviathan rigs."""
    seen: Set[str] = set()
    chain: List[BoneRef] = []
    for candidate_list in (rig.spine_chain, rig.tail_chains[0] if rig.tail_chains else []):
        for b in candidate_list:
            if b.uuid not in seen:
                seen.add(b.uuid)
                chain.append(b)
    if not chain:
        for b in (rig.pelvis, rig.torso):
            if b is not None and b.uuid not in seen:
                seen.add(b.uuid)
                chain.append(b)
    return chain


def _gen_serpent_leviathan(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis
    serp_chain = _collect_serpent_chain(rig)

    def _add_traveling_swave(
        cb: ClipBuilder,
        amp_yaw: float,
        amp_pitch: float,
        lat_x: float,
        surge_z: float,
        phase_rad: float = 0.55,
    ) -> None:
        L = cb.length
        times = _even_sparse_times(L, 6)
        if w is not None:
            for t in times:
                ang = 2.0 * math.pi * (t / L)
                px = lat_x * math.sin(ang)
                py = 0.55 * math.cos(2.0 * ang)
                pz = surge_z * math.sin(2.0 * ang)
                cb.pos(w, t, px, py, pz, "catmullrom")
                cb.rot(w, t, 3.0 * math.cos(ang), amp_yaw * 0.45 * math.sin(ang), 4.0 * math.sin(ang), "catmullrom")

        for seg_i, bone in enumerate(serp_chain):
            if bone == w:
                continue
            seg_gain = 1.0 + 0.14 * seg_i
            for t in times:
                ang = 2.0 * math.pi * (t / L) - seg_i * phase_rad
                ry = _clamp(amp_yaw * seg_gain * math.sin(ang), -58.0, 58.0)
                rx = _clamp(amp_pitch * seg_gain * math.cos(ang), -28.0, 28.0)
                rz = _clamp(amp_yaw * 0.22 * math.sin(ang - 0.3), -24.0, 24.0)
                cb.rot(bone, t, rx, ry, rz, "catmullrom")
            # Lateral position.x undulation + subtle buoyancy travelling along spine/tail
            for t in times[::2]:
                ang = 2.0 * math.pi * (t / L) - seg_i * phase_rad
                cb.pos(bone, t, lat_x * 0.45 * math.sin(ang), 0.30 * math.cos(ang), 0.0, "catmullrom")

        if rig.head is not None:
            for t in times:
                ang = 2.0 * math.pi * (t / L)
                cb.rot(rig.head, t, -4.0 * math.cos(ang), -amp_yaw * 0.6 * math.sin(ang), -3.0 * math.sin(ang), "catmullrom")
            for t in times[::2]:
                ang = 2.0 * math.pi * (t / L)
                cb.pos(rig.head, t, -lat_x * 0.3 * math.sin(ang), 0.35 * math.cos(ang), -0.4 * math.sin(ang), "catmullrom")

    # 1. idle (3.6s): hypnotic travelling S-wave
    idle = ClipBuilder("idle", 3.6, "loop", archetype="serpent_leviathan")
    _add_traveling_swave(idle, amp_yaw=18.0, amp_pitch=5.0, lat_x=1.4, surge_z=-0.4, phase_rad=0.55)
    if rig.jaw is not None:
        idle.rot(rig.jaw, 0.0, 2.0, 0.0, 0.0)
        idle.rot(rig.jaw, 1.6, 14.0, 0.0, 0.0)
        idle.rot(rig.jaw, 2.2, 4.0, 0.0, 0.0)
    clips.append(idle.build())

    # 2. walk (1.4s): brisk slither undulation
    walk = ClipBuilder("walk", 1.4, "loop", archetype="serpent_leviathan")
    _add_traveling_swave(walk, amp_yaw=32.0, amp_pitch=7.0, lat_x=2.6, surge_z=-1.6, phase_rad=0.55)
    clips.append(walk.build())

    # 3. coiling_strike (1.55s): 5-phase S-coil pullback -> explosive fang lunge
    strike = ClipBuilder("coiling_strike", 1.55, "once", archetype="serpent_leviathan")
    if w is not None:
        strike.pos(w, 0.0, 0.0, 0.0, 0.0)
        strike.pos(w, 0.45, 1.4, -1.6, 3.4)
        strike.hold(w, 0.55, 0.70, pos=(0.0, 0.8, -6.4), interp="linear", tremor_pos=(0.4, 0.2, -0.3))
        strike.pos(w, 1.05, -0.6, 0.2, -2.6)
        strike.pos(w, 1.55, 0.0, 0.0, 0.0)
        strike.rot(w, 0.0, 0.0, 0.0, 0.0)
        strike.rot(w, 0.45, -18.0, -24.0, 0.0)
        strike.hold(w, 0.55, 0.70, rot=(10.0, 12.0, 0.0), interp="linear", tremor_rot=(2.0, -3.0, 2.0))
        strike.rot(w, 1.55, 0.0, 0.0, 0.0)
    for seg_i, bone in enumerate(serp_chain):
        if bone == w:
            continue
        sgn = 1.0 if seg_i % 2 == 0 else -1.0
        dt = snap_tick(0.05 * seg_i)
        strike.pos(bone, 0.0, 0.0, 0.0, 0.0)
        strike.pos(bone, min(1.55, 0.45 + dt * 0.5), 1.1 * sgn, -0.4, 0.8)
        strike.hold(bone, min(1.55, 0.55 + dt), min(1.55, 0.70 + dt), pos=(-0.4 * sgn, 0.2, -1.2), interp="linear")
        strike.pos(bone, 1.55, 0.0, 0.0, 0.0)
        strike.rot(bone, 0.0, 0.0, 0.0, 0.0)
        strike.rot(bone, min(1.55, 0.45 + dt * 0.5), -14.0 * sgn, 34.0 * sgn, 0.0)
        strike.hold(bone, min(1.55, 0.55 + dt), min(1.55, 0.70 + dt), rot=(4.0, -10.0 * sgn, 0.0), interp="linear")
        strike.rot(bone, min(1.55, 1.05 + dt), 8.0 * sgn, -16.0 * sgn, 0.0)
        strike.rot(bone, 1.55, 0.0, 0.0, 0.0)
    if rig.head is not None:
        strike.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
        strike.rot(rig.head, 0.45, -24.0, 14.0, 0.0)
        strike.hold(rig.head, 0.55, 0.70, rot=(14.0, -8.0, 0.0), interp="linear", tremor_rot=(2.0, 4.0, -3.0))
        strike.rot(rig.head, 1.55, 0.0, 0.0, 0.0)
    if rig.jaw is not None:
        strike.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0)
        strike.rot(rig.jaw, 0.45, 56.0, 0.0, 0.0)
        strike.hold(rig.jaw, 0.55, 0.70, rot=(8.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        strike.rot(rig.jaw, 1.10, 18.0, 0.0, 0.0)
        strike.rot(rig.jaw, 1.55, 0.0, 0.0, 0.0)
    clips.append(strike.build())

    # 4. tidal_roar (1.85s): towering rear-up roar + crest slam
    roar = ClipBuilder("tidal_roar", 1.85, "once", archetype="serpent_leviathan")
    if w is not None:
        roar.pos(w, 0.0, 0.0, 0.0, 0.0)
        roar.pos(w, 0.40, 0.0, -1.6, 2.2)
        roar.hold(w, 0.55, 0.90, pos=(0.0, 4.8, -1.2), interp="linear", tremor_pos=(0.3, 0.3, 0.0))
        roar.pos(w, 1.25, 0.0, -1.2, -3.0)
        roar.pos(w, 1.85, 0.0, 0.0, 0.0)
    for seg_i, bone in enumerate(serp_chain):
        dt = snap_tick(0.05 * seg_i)
        if bone != w:
            roar.pos(bone, 0.0, 0.0, 0.0, 0.0)
            roar.pos(bone, min(1.85, 0.40 + dt * 0.5), 0.5 if seg_i % 2 == 0 else -0.5, -0.5, 0.6)
            roar.hold(bone, min(1.85, 0.55 + dt), min(1.85, 0.90 + dt), pos=(0.0, 1.4 if seg_i < 2 else -0.4, -0.6), interp="linear")
            roar.pos(bone, 1.85, 0.0, 0.0, 0.0)
        roar.rot(bone, 0.0, 0.0, 0.0, 0.0)
        roar.rot(bone, min(1.85, 0.40 + dt * 0.5), 16.0, 12.0 if seg_i % 2 == 0 else -12.0, 0.0)
        roar.hold(bone, min(1.85, 0.55 + dt), min(1.85, 0.90 + dt), rot=(-28.0 if seg_i < 2 else 14.0, 0.0, 0.0), interp="linear")
        roar.rot(bone, 1.85, 0.0, 0.0, 0.0)
    if rig.jaw is not None:
        roar.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0)
        roar.hold(rig.jaw, 0.55, 0.95, rot=(54.0, 0.0, 0.0), interp="linear", tremor_rot=(4.0, 0.0, 0.0))
        roar.rot(rig.jaw, 1.85, 0.0, 0.0, 0.0)
    clips.append(roar.build())

    # 5. death (2.4s, hold): progressive limp spine collapse
    death = ClipBuilder("death", 2.4, "hold", archetype="serpent_leviathan")
    death.add_grounded_death(rig, style="side_roll", drop_scale=0.85)
    for seg_i, bone in enumerate(serp_chain):
        if bone == w:
            continue
        dt = snap_tick(0.05 * seg_i)
        death.rot(bone, 0.0, 0.0, 0.0, 0.0)
        death.rot(bone, min(2.4, 0.55 + dt), -18.0, 28.0 if seg_i % 2 == 0 else -28.0, 12.0)
        death.rot(bone, min(2.4, 1.65 + dt), 4.0, 14.0 if seg_i % 2 == 0 else -14.0, 68.0, "linear")
        death.rot(bone, 2.4, 4.0, 14.0 if seg_i % 2 == 0 else -14.0, 68.0, "linear")
    clips.append(death.build())

    return clips


# --- Archetype 6: arachnid_queen ---


def _gen_arachnid_queen(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis
    legs_l = rig.arachnid_legs_l or ([b for b in (rig.quad_legs.get("fl"), rig.quad_legs.get("bl"), rig.leg_l) if b])
    legs_r = rig.arachnid_legs_r or ([b for b in (rig.quad_legs.get("fr"), rig.quad_legs.get("br"), rig.leg_r) if b])

    # 1. idle (3.0s): pedipalp twitch + pulsing abdomen
    idle = ClipBuilder("idle", 3.0, "loop", archetype="arachnid_queen")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0)
        idle.pos(w, 1.0, 0.25, -0.6, 0.15)
        idle.pos(w, 2.0, -0.25, 0.35, -0.15)
    if rig.abdomen is not None:
        idle.pos(rig.abdomen, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.abdomen, 0.9, 0.0, 0.9, 0.4)
        idle.pos(rig.abdomen, 1.8, 0.0, -0.4, -0.2)
        idle.rot(rig.abdomen, 0.0, -6.0, 0.0, 0.0)
        idle.rot(rig.abdomen, 0.9, 10.0, 4.0, 0.0)
        idle.rot(rig.abdomen, 1.8, -8.0, -4.0, 0.0)
        idle.scale(rig.abdomen, 0.0, 1.0, 1.0, 1.0)
        idle.scale(rig.abdomen, 0.9, 1.06, 1.05, 1.06)
        idle.scale(rig.abdomen, 1.8, 0.97, 0.98, 0.97)
    for i, pal in enumerate(rig.pedipalps):
        sgn = -1.0 if i % 2 == 0 else 1.0
        idle.rot(pal, 0.0, 0.0, sgn * 8.0, 0.0, "catmullrom")
        idle.rot(pal, 0.65, -18.0, sgn * 22.0, 0.0, "linear")
        idle.rot(pal, 0.80, -4.0, sgn * 6.0, 0.0, "linear")
        idle.rot(pal, 1.85, -24.0, sgn * 26.0, 0.0, "linear")
        idle.rot(pal, 2.00, 0.0, sgn * 8.0, 0.0, "linear")
    for side_sgn, leg_list in ((-1.0, legs_l), (1.0, legs_r)):
        for i, lb in enumerate(leg_list):
            t_mid = snap_tick(0.6 + 0.35 * (i % 4))
            idle.rot(lb, 0.0, 0.0, 0.0, side_sgn * -6.0)
            idle.rot(lb, t_mid, 0.0, side_sgn * 5.0, side_sgn * -12.0)
    clips.append(idle.build())

    # 2. walk (0.95s): 8-leg alternating tetrapod skitter gait
    walk = ClipBuilder("walk", 0.95, "loop", archetype="arachnid_queen")
    L = walk.length
    t1, t2, t3 = snap_tick(L * 0.25), snap_tick(L * 0.50), snap_tick(L * 0.75)
    if w is not None:
        walk.pos(w, 0.0, 0.6, -1.1, 0.0)
        walk.pos(w, t1, 0.0, 0.3, -1.2)
        walk.pos(w, t2, -0.6, -1.1, 0.0)
        walk.pos(w, t3, 0.0, 0.3, -1.2)
        walk.rot(w, 0.0, 4.0, -4.0, -4.0)
        walk.rot(w, t2, 4.0, 4.0, 4.0)
    if rig.abdomen is not None:
        walk.pos(rig.abdomen, 0.0, 0.0, 0.5, 0.0)
        walk.pos(rig.abdomen, t2, 0.0, -0.6, 0.3)
        walk.rot(rig.abdomen, 0.0, -8.0, 8.0, 4.0)
        walk.rot(rig.abdomen, t1, 6.0, 0.0, 0.0)
        walk.rot(rig.abdomen, t2, -8.0, -8.0, -4.0)
        walk.rot(rig.abdomen, t3, 6.0, 0.0, 0.0)

    # Tetrapod alternating gait: Group A (L0, R1, L2, R3) vs Group B (R0, L1, R2, L3)
    for side_idx, (side_sgn, leg_list) in enumerate(((-1.0, legs_l), (1.0, legs_r))):
        for leg_i, lb in enumerate(leg_list):
            in_group_b = ((leg_i + side_idx) % 2) == 1
            ph = 0.50 if in_group_b else 0.0
            ta = snap_tick((ph * L) % L)
            tb = snap_tick(((ph + 0.25) * L) % L)
            tc = snap_tick(((ph + 0.50) * L) % L)
            td = snap_tick(((ph + 0.75) * L) % L)
            walk.pos(lb, ta, 0.0, 0.0, -0.6)
            walk.pos(lb, tb, 0.0, 0.0, 0.6)
            walk.pos(lb, tc, 0.0, 1.8, 0.2)
            walk.pos(lb, td, 0.0, 1.4, -0.4)

            walk.rot(lb, ta, 0.0, side_sgn * -24.0, side_sgn * -4.0)
            walk.rot(lb, tb, 0.0, side_sgn * 20.0, side_sgn * -2.0)
            walk.rot(lb, tc, 0.0, side_sgn * 14.0, side_sgn * -34.0)
            walk.rot(lb, td, 0.0, side_sgn * -18.0, side_sgn * -26.0)
    clips.append(walk.build())

    # 3. venom_pounce (1.5s): rear-up venom pounce
    pounce = ClipBuilder("venom_pounce", 1.5, "once", archetype="arachnid_queen")
    if w is not None:
        pounce.pos(w, 0.0, 0.0, 0.0, 0.0)
        pounce.pos(w, 0.40, 0.0, -1.8, 2.6)
        pounce.pos(w, 0.55, 0.0, 3.2, -2.4)
        pounce.hold(w, 0.65, 0.80, pos=(0.0, -1.6, -5.8), interp="linear", tremor_pos=(0.3, -0.3, -0.25))
        pounce.pos(w, 1.10, 0.0, -0.5, -2.2)
        pounce.pos(w, 1.50, 0.0, 0.0, 0.0)

        pounce.rot(w, 0.0, 0.0, 0.0, 0.0)
        pounce.rot(w, 0.40, -34.0, 0.0, 0.0)
        pounce.hold(w, 0.65, 0.80, rot=(18.0, 0.0, 0.0), interp="linear", tremor_rot=(2.5, 2.0, 0.0))
        pounce.rot(w, 1.50, 0.0, 0.0, 0.0)
    if rig.abdomen is not None:
        pounce.rot(rig.abdomen, 0.0, 0.0, 0.0, 0.0)
        pounce.rot(rig.abdomen, 0.45, 28.0, 0.0, 0.0)
        pounce.hold(rig.abdomen, 0.70, 0.85, rot=(-26.0, 0.0, 0.0), interp="linear")
        pounce.rot(rig.abdomen, 1.15, 10.0, 0.0, 0.0)
        pounce.rot(rig.abdomen, 1.50, 0.0, 0.0, 0.0)
    for i, pal in enumerate(rig.pedipalps):
        sgn = -1.0 if i % 2 == 0 else 1.0
        pounce.rot(pal, 0.0, 0.0, sgn * 8.0, 0.0)
        pounce.rot(pal, 0.40, -48.0, sgn * 36.0, 0.0)
        pounce.hold(pal, 0.65, 0.80, rot=(28.0, sgn * -24.0, 0.0), interp="linear", tremor_rot=(3.0, sgn * 3.0, 0.0))
        pounce.rot(pal, 1.50, 0.0, sgn * 8.0, 0.0)
    for side_sgn, leg_list in ((-1.0, legs_l), (1.0, legs_r)):
        for i, lb in enumerate(leg_list):
            if i == 0:
                pounce.rot(lb, 0.0, 0.0, 0.0, 0.0)
                pounce.rot(lb, 0.40, -32.0, side_sgn * -24.0, side_sgn * -56.0)
                pounce.hold(lb, 0.65, 0.80, rot=(26.0, side_sgn * 18.0, side_sgn * 14.0), interp="linear")
                pounce.rot(lb, 1.50, 0.0, 0.0, 0.0)
            else:
                pounce.rot(lb, 0.0, 0.0, 0.0, 0.0)
                pounce.rot(lb, 0.40, 0.0, side_sgn * 12.0, side_sgn * -18.0)
                pounce.hold(lb, 0.65, 0.80, rot=(0.0, side_sgn * -14.0, side_sgn * 10.0), interp="linear")
                pounce.rot(lb, 1.50, 0.0, 0.0, 0.0)
    clips.append(pounce.build())

    # 4. web_barrage (1.6s): abdomen firing barrage pulses
    web = ClipBuilder("web_barrage", 1.6, "once", archetype="arachnid_queen")
    if w is not None:
        web.pos(w, 0.0, 0.0, 0.0, 0.0)
        web.pos(w, 0.35, 0.0, -1.6, 1.8)
        web.hold(w, 0.45, 0.60, pos=(0.0, 0.8, -2.4), interp="linear", tremor_pos=(0.0, 0.3, -0.3))
        web.pos(w, 0.85, 0.0, -1.2, 1.4)
        web.hold(w, 0.95, 1.10, pos=(0.0, 0.8, -2.6), interp="linear", tremor_pos=(0.0, 0.3, -0.3))
        web.pos(w, 1.60, 0.0, 0.0, 0.0)
    if rig.abdomen is not None:
        web.rot(rig.abdomen, 0.0, 0.0, 0.0, 0.0)
        web.rot(rig.abdomen, 0.35, -24.0, 0.0, 0.0)
        web.hold(rig.abdomen, 0.45, 0.60, rot=(38.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        web.rot(rig.abdomen, 0.85, -18.0, 0.0, 0.0)
        web.hold(rig.abdomen, 0.95, 1.10, rot=(42.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        web.rot(rig.abdomen, 1.60, 0.0, 0.0, 0.0)
        web.scale(rig.abdomen, 0.0, 1.0, 1.0, 1.0)
        web.scale(rig.abdomen, 0.35, 1.16, 1.12, 0.92)
        web.scale(rig.abdomen, 0.50, 0.88, 0.92, 1.14, "linear")
        web.scale(rig.abdomen, 1.00, 0.86, 0.90, 1.16, "linear")
        web.scale(rig.abdomen, 1.60, 1.0, 1.0, 1.0)
    clips.append(web.build())

    # 5. death (2.1s, hold): legs-curled arachnid death
    death = ClipBuilder("death", 2.1, "hold", archetype="arachnid_queen")
    death.add_grounded_death(rig, style="backward_flop", drop_scale=0.9)
    for side_sgn, leg_list in ((-1.0, legs_l), (1.0, legs_r)):
        for i, lb in enumerate(leg_list):
            dt = snap_tick(0.05 * i)
            death.rot(lb, 0.0, 0.0, 0.0, 0.0)
            death.rot(lb, min(2.1, 0.45 + dt), 0.0, side_sgn * 14.0, side_sgn * -36.0)
            death.rot(lb, min(2.1, 1.45 + dt), 0.0, side_sgn * -18.0, side_sgn * 68.0, "linear")
            death.rot(lb, min(2.1, 1.70 + dt), 0.0, side_sgn * -14.0, side_sgn * 60.0, "catmullrom")
            death.rot(lb, min(2.1, 1.85 + dt), 0.0, side_sgn * -16.0, side_sgn * 66.0, "linear")
            death.rot(lb, 2.1, 0.0, side_sgn * -16.0, side_sgn * 66.0, "linear")
    clips.append(death.build())

    return clips


# --- Archetype 7: clockwork_colossus ---


def _gen_clockwork_colossus(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (3.6s): ratcheted mechanical gear-tick idle
    idle = ClipBuilder("idle", 3.6, "loop", archetype="clockwork_colossus")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0, "linear")
        idle.pos(w, 0.85, 0.0, -0.55, 0.0, "linear")
        idle.pos(w, 1.00, 0.0, -0.55, 0.0, "linear")
        idle.pos(w, 1.80, 0.0, 0.25, 0.0, "catmullrom")
        idle.pos(w, 2.70, 0.0, -0.45, 0.0, "linear")
        idle.pos(w, 2.85, 0.0, -0.45, 0.0, "linear")
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        idle.pos(rig.torso, 0.95, 0.0, 0.7, 0.0, "linear")
        idle.pos(rig.torso, 1.85, 0.0, -0.2, 0.0, "catmullrom")
        idle.pos(rig.torso, 2.75, 0.0, 0.6, 0.0, "linear")
        # Lag boiler_torso yaw 0.15s behind pelvis ticks for mechanical linkage inertia
        idle.rot(rig.torso, 0.0, 0.0, -4.0, 0.0, "linear")
        idle.rot(rig.torso, 1.05, 3.0, -4.0, 0.0, "linear")
        idle.rot(rig.torso, 1.95, 0.0, 5.0, 0.0, "linear")
        idle.rot(rig.torso, 2.85, 3.0, 5.0, 0.0, "linear")
    if rig.pelvis is not None and rig.pelvis != rig.torso:
        idle.rot(rig.pelvis, 0.0, 0.0, -3.0, 0.0, "linear")
        idle.rot(rig.pelvis, 0.90, 2.0, -3.0, 0.0, "linear")
        idle.rot(rig.pelvis, 1.80, 0.0, 4.0, 0.0, "linear")
        idle.rot(rig.pelvis, 2.70, 2.0, 4.0, 0.0, "linear")
    for gi, gear in enumerate(rig.mechanical_gears):
        sgn = 1.0 if gi % 2 == 0 else -1.0
        for step_i in range(8):
            t_s = snap_tick(step_i * 0.45)
            idle.rot(gear, t_s, 0.0, 0.0, sgn * step_i * 45.0, "linear")
        idle.rot(gear, 3.6, 0.0, 0.0, sgn * 360.0, "linear")
    for pi, pis in enumerate(rig.mechanical_pistons):
        ph = 0.0 if pi % 2 == 0 else 0.90
        idle.pos(pis, snap_tick((0.0 + ph) % 3.6), 0.0, 0.0, 0.0, "linear")
        idle.pos(pis, snap_tick((0.45 + ph) % 3.6), 0.0, 1.6, 0.0, "linear")
        idle.pos(pis, snap_tick((0.90 + ph) % 3.6), 0.0, 0.0, 0.0, "linear")
        idle.pos(pis, snap_tick((1.80 + ph) % 3.6), 0.0, 1.6, 0.0, "linear")
    if rig.head is not None:
        idle.rot(rig.head, 0.0, 0.0, -10.0, 0.0, "linear")
        idle.rot(rig.head, 0.90, 0.0, -10.0, 0.0, "linear")
        idle.rot(rig.head, 1.05, 0.0, 10.0, 0.0, "linear")
        idle.rot(rig.head, 2.70, 0.0, 10.0, 0.0, "linear")
        idle.rot(rig.head, 2.85, 0.0, -10.0, 0.0, "linear")
    clips.append(idle.build())

    # 2. walk (1.6s): heavy piston stomp walk with impact pause
    walk = ClipBuilder("walk", 1.6, "loop", archetype="clockwork_colossus")
    _author_biped_stride(
        walk,
        rig,
        drop_y=-2.2,
        sway_x=1.1,
        surge_z=-1.0,
        leg_amp=26.0,
        arm_amp=16.0,
        foot_lift_y=2.2,
        torso_lean_x=6.0,
        torso_twist_y=8.0,
        stomp_pause=True,
    )
    for gi, gear in enumerate(rig.mechanical_gears):
        sgn = 1.0 if gi % 2 == 0 else -1.0
        walk.rot(gear, 0.0, 0.0, 0.0, 0.0, "linear")
        walk.rot(gear, 0.8, 0.0, 0.0, sgn * 180.0, "linear")
        walk.rot(gear, 1.6, 0.0, 0.0, sgn * 360.0, "linear")
    clips.append(walk.build())

    # 3. boiler_overdrive_spin (1.8s): steam pressure spin + clutch brake hitstop
    spin = ClipBuilder("boiler_overdrive_spin", 1.8, "once", archetype="clockwork_colossus")
    if w is not None:
        spin.pos(w, 0.0, 0.0, 0.0, 0.0)
        spin.pos(w, 0.40, 0.0, -2.5, 2.2)
        spin.pos(w, 0.75, 0.0, -0.6, -2.4)
        spin.hold(w, 1.00, 1.15, pos=(0.0, -1.6, -4.4), interp="linear", tremor_pos=(0.35, -0.35, -0.2))
        spin.pos(w, 1.80, 0.0, 0.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        spin.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
        spin.rot(rig.torso, 0.40, 16.0, -45.0, 0.0)
        spin.rot(rig.torso, 0.70, 6.0, 160.0, 0.0, "linear")
        spin.hold(rig.torso, 1.00, 1.15, rot=(-10.0, 360.0, 0.0), interp="linear", tremor_rot=(2.0, 3.0, 0.0))
        spin.rot(rig.torso, 1.45, 4.0, 378.0, 0.0)
        spin.rot(rig.torso, 1.80, 0.0, 360.0, 0.0)
    for side_sgn, arm in ((-1.0, rig.arm_l), (1.0, rig.arm_r)):
        if arm is not None:
            spin.rot(arm, 0.0, 0.0, 0.0, 0.0)
            spin.rot(arm, 0.40, -32.0, 0.0, side_sgn * -18.0)
            spin.hold(arm, 0.55, 1.15, rot=(-6.0, 0.0, side_sgn * 84.0), interp="linear", tremor_rot=(2.0, 0.0, 2.0))
            spin.rot(arm, 1.80, 0.0, 0.0, 0.0)
    for gi, gear in enumerate(rig.mechanical_gears):
        sgn = 1.0 if gi % 2 == 0 else -1.0
        spin.rot(gear, 0.0, 0.0, 0.0, 0.0, "linear")
        spin.rot(gear, 1.00, 0.0, 0.0, sgn * 720.0, "linear")
        spin.rot(gear, 1.80, 0.0, 0.0, sgn * 810.0, "catmullrom")
    clips.append(spin.build())

    # 4. seismic_double_slam (1.75s): twin-fist hydraulic ground quake
    slam = ClipBuilder("seismic_double_slam", 1.75, "once", archetype="clockwork_colossus")
    slam.add_weighted_combat_5phase(
        rig,
        antic_t=0.50,
        strike_dur=0.12,
        hitstop_dur=0.16,
        follow_t=1.10,
        antic_z=2.6,
        crouch_y=-2.2,
        lunge_z=-4.8,
        lunge_y=-2.8,
        torso_coil=(-28.0, 0.0, 0.0),
        torso_strike=(42.0, 0.0, 0.0),
        arm_r_coil=(-162.0, -14.0, 18.0),
        arm_r_strike=(24.0, 14.0, -14.0),
        arm_l_coil=(-162.0, 14.0, -18.0),
        arm_l_strike=(24.0, -14.0, 14.0),
        tremor_deg=2.8,
        tremor_pos=0.4,
    )
    clips.append(slam.build())

    # 5. death (2.5s, hold): mechanical power-down collapse
    death = ClipBuilder("death", 2.5, "hold", archetype="clockwork_colossus")
    death.add_grounded_death(rig, style="forward_kneel", drop_scale=1.05)
    for gi, gear in enumerate(rig.mechanical_gears):
        sgn = 1.0 if gi % 2 == 0 else -1.0
        death.rot(gear, 0.0, 0.0, 0.0, 0.0, "linear")
        death.rot(gear, 0.45, 0.0, 0.0, sgn * 90.0, "linear")
        death.rot(gear, 0.70, 0.0, 0.0, sgn * 72.0, "linear")
        death.rot(gear, 1.35, 0.0, 0.0, sgn * 84.0, "linear")
        death.rot(gear, 2.50, 0.0, 0.0, sgn * 84.0, "linear")
    clips.append(death.build())

    return clips


# --- Archetype 8: wendigo_stalker ---


def _gen_wendigo_stalker(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (2.8s): asymmetric hunched predator idle
    idle = ClipBuilder("idle", 2.8, "loop", archetype="wendigo_stalker")
    if w is not None:
        idle.pos(w, 0.0, -0.4, -1.2, 0.0)
        idle.pos(w, 0.9, 0.3, -1.7, -0.3)
        idle.pos(w, 1.8, -0.5, -0.9, 0.2)
        idle.rot(w, 0.0, 18.0, -6.0, -5.0)
        idle.rot(w, 1.4, 24.0, 4.0, 3.0)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.torso, 1.1, 0.0, 0.7, -0.3)
        idle.pos(rig.torso, 2.0, 0.0, -0.3, 0.2)
        idle.rot(rig.torso, 0.0, 22.0, -8.0, 6.0)
        idle.rot(rig.torso, 1.2, 16.0, 10.0, -4.0)
    if rig.head is not None:
        idle.rot(rig.head, 0.0, -18.0, 12.0, -16.0, "catmullrom")
        idle.rot(rig.head, 0.85, -14.0, -18.0, 22.0, "linear")
        idle.rot(rig.head, 1.15, -14.0, -16.0, 20.0, "linear")
        idle.rot(rig.head, 2.00, -24.0, 16.0, -12.0, "catmullrom")
    if rig.arm_l is not None:
        idle.rot(rig.arm_l, 0.0, -18.0, 10.0, -14.0)
        idle.rot(rig.arm_l, 1.4, -8.0, 16.0, -18.0)
    if rig.arm_r is not None:
        idle.rot(rig.arm_r, 0.0, 12.0, -12.0, 22.0)
        idle.rot(rig.arm_r, 1.4, -22.0, -6.0, 14.0)
    drv = idle.track(rig.torso or w)
    for ch in rig.hair_chains + rig.tail_chains + rig.cape_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.12, amp_growth=1.20)
    clips.append(idle.build())

    # 2. walk (1.15s): knuckle-dragging feral lope
    walk = ClipBuilder("walk", 1.15, "loop", archetype="wendigo_stalker")
    _author_biped_stride(
        walk,
        rig,
        drop_y=-1.9,
        sway_x=1.0,
        surge_z=-1.5,
        leg_amp=38.0,
        arm_amp=46.0,
        foot_lift_y=2.2,
        torso_lean_x=34.0,
        torso_twist_y=18.0,
    )
    # Asymmetric dragging knuckle reach on arms
    if rig.arm_r is not None:
        walk.pos(rig.arm_r, 0.0, 0.4, -1.4, -1.6)
        walk.pos(rig.arm_r, 0.60, -0.4, 0.6, 1.4)
    if rig.arm_l is not None:
        walk.pos(rig.arm_l, 0.0, -0.4, 0.6, 1.4)
        walk.pos(rig.arm_l, 0.60, 0.4, -1.4, -1.6)
    clips.append(walk.build())

    # 3. feral_charge_slam (1.5s): 5-phase feral predator lunge & rend
    charge = ClipBuilder("feral_charge_slam", 1.5, "once", archetype="wendigo_stalker")
    charge.add_weighted_combat_5phase(
        rig,
        antic_t=0.40,
        strike_dur=0.11,
        hitstop_dur=0.14,
        follow_t=0.90,
        antic_z=3.2,
        crouch_y=-2.6,
        lunge_z=-6.3,
        lunge_y=-1.2,
        torso_coil=(36.0, -32.0, -10.0),
        torso_strike=(12.0, 50.0, 14.0),
        arm_r_coil=(-128.0, -34.0, 32.0),
        arm_r_strike=(52.0, 44.0, -28.0),
        arm_l_coil=(-116.0, 32.0, -34.0),
        arm_l_strike=(48.0, -38.0, 26.0),
        tremor_deg=2.6,
    )
    clips.append(charge.build())

    # 4. blizzard_howl (1.85s): rib crouch -> skyward jaw-wide howl
    howl = ClipBuilder("blizzard_howl", 1.85, "once", archetype="wendigo_stalker")
    if w is not None:
        howl.pos(w, 0.0, 0.0, -1.0, 0.0)
        howl.pos(w, 0.40, 0.0, -2.6, 1.8)
        howl.hold(w, 0.60, 1.10, pos=(0.0, 0.6, -1.0), interp="linear", tremor_pos=(0.25, 0.25, 0.0))
        howl.pos(w, 1.85, 0.0, -1.0, 0.0)
    if rig.torso is not None and rig.torso != w:
        howl.rot(rig.torso, 0.0, 22.0, 0.0, 0.0)
        howl.rot(rig.torso, 0.40, 42.0, 0.0, 0.0)
        howl.hold(rig.torso, 0.60, 1.10, rot=(-28.0, 0.0, 0.0), interp="linear", tremor_rot=(2.5, 0.0, 1.5))
        howl.rot(rig.torso, 1.85, 22.0, 0.0, 0.0)
    if rig.head is not None:
        howl.rot(rig.head, 0.0, -16.0, 0.0, 0.0)
        howl.rot(rig.head, 0.40, 22.0, 0.0, 0.0)
        howl.hold(rig.head, 0.60, 1.10, rot=(-54.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 2.0, 2.0))
        howl.rot(rig.head, 1.85, -16.0, 0.0, 0.0)
    if rig.jaw is not None:
        howl.rot(rig.jaw, 0.0, 6.0, 0.0, 0.0)
        howl.hold(rig.jaw, 0.60, 1.15, rot=(48.0, 0.0, 0.0), interp="linear", tremor_rot=(4.0, 0.0, 0.0))
        howl.rot(rig.jaw, 1.85, 6.0, 0.0, 0.0)
    for side_sgn, arm in ((-1.0, rig.arm_l), (1.0, rig.arm_r)):
        if arm is not None:
            howl.rot(arm, 0.0, -12.0, 0.0, side_sgn * 14.0)
            howl.rot(arm, 0.40, 24.0, side_sgn * 18.0, side_sgn * -16.0)
            howl.hold(arm, 0.60, 1.10, rot=(-36.0, side_sgn * -24.0, side_sgn * 52.0), interp="linear")
            howl.rot(arm, 1.85, -12.0, 0.0, side_sgn * 14.0)
    clips.append(howl.build())

    # 5. death (2.2s, hold): feral sideways crumple
    death = ClipBuilder("death", 2.2, "hold", archetype="wendigo_stalker")
    death.add_grounded_death(rig, style="side_roll", drop_scale=1.0)
    clips.append(death.build())

    return clips


# --- Archetype 9: kitsune_miko_dancer ---


def _gen_kitsune_miko_dancer(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    def _add_radial_tails(cb: ClipBuilder, amp_yaw: float, amp_pitch: float, radial_lag: float = 0.08) -> None:
        L = cb.length
        times = _even_sparse_times(L, 6)
        n_tails = max(1, len(rig.tail_chains))
        for t_idx, chain in enumerate(rig.tail_chains):
            # Fan angle across the 9 tails (-4..+4)
            fan_pos = (t_idx - 0.5 * (n_tails - 1)) / max(1.0, 0.5 * n_tails)
            fan_yaw = fan_pos * 26.0
            fan_pitch = 10.0 + abs(fan_pos) * 8.0
            for seg_i, bone in enumerate(chain):
                seg_lag = t_idx * radial_lag + seg_i * 0.12
                gain = 1.0 + 0.22 * seg_i
                for t in times:
                    ang = 2.0 * math.pi * ((t - seg_lag) / L)
                    rx = _clamp(fan_pitch + amp_pitch * gain * math.sin(ang), -55.0, 55.0)
                    ry = _clamp(fan_yaw + amp_yaw * gain * math.cos(ang), -62.0, 62.0)
                    rz = _clamp(amp_yaw * 0.35 * gain * math.sin(ang + 0.4), -35.0, 35.0)
                    cb.rot(bone, t, rx, ry, rz, "catmullrom")
                if seg_i == 0:
                    for t in times[::2]:
                        ang = 2.0 * math.pi * ((t - seg_lag) / L)
                        cb.pos(bone, t, 0.45 * math.cos(ang), 0.35 * math.sin(ang), 0.2 * math.cos(ang), "catmullrom")

    # 1. idle (3.5s): graceful sway + 9-tail radial phase wave
    idle = ClipBuilder("idle", 3.5, "loop", archetype="kitsune_miko_dancer")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0)
        idle.pos(w, 0.90, 0.9, 0.7, -0.2)
        idle.pos(w, 1.75, 0.0, -0.3, 0.2)
        idle.pos(w, 2.65, -0.9, 0.7, -0.2)
        idle.rot(w, 0.0, 0.0, 0.0, 0.0)
        idle.rot(w, 0.90, 2.0, 8.0, -4.0)
        idle.rot(w, 2.65, 2.0, -8.0, 4.0)
    if rig.torso is not None and rig.torso != w:
        idle.rot(rig.torso, 0.0, -2.0, 0.0, 0.0)
        idle.rot(rig.torso, 0.90, -5.0, -10.0, 5.0)
        idle.rot(rig.torso, 2.65, -5.0, 10.0, -5.0)
    if rig.head is not None:
        idle.rot(rig.head, 0.0, 0.0, 0.0, 4.0)
        idle.rot(rig.head, 1.75, 4.0, -8.0, -8.0)
    if rig.arm_r is not None:
        idle.rot(rig.arm_r, 0.0, -34.0, -18.0, 26.0)
        idle.rot(rig.arm_r, 1.75, -52.0, 12.0, 42.0)
    if rig.arm_l is not None:
        idle.rot(rig.arm_l, 0.0, -28.0, 22.0, -22.0)
        idle.rot(rig.arm_l, 1.75, -18.0, 8.0, -36.0)
    _add_radial_tails(idle, amp_yaw=14.0, amp_pitch=10.0, radial_lag=0.08)
    drv = idle.track(rig.torso or w)
    for ch in rig.cape_chains + rig.hair_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.14, amp_growth=1.22, base_bias=(8.0, 0.0, 0.0))
    clips.append(idle.build())

    # 2. walk (1.25s): graceful gliding dancer step
    walk = ClipBuilder("walk", 1.25, "loop", archetype="kitsune_miko_dancer")
    _author_biped_stride(
        walk,
        rig,
        drop_y=-0.95,
        sway_x=0.85,
        surge_z=-1.0,
        leg_amp=26.0,
        arm_amp=22.0,
        foot_lift_y=1.4,
        torso_lean_x=6.0,
        torso_twist_y=14.0,
    )
    _add_radial_tails(walk, amp_yaw=22.0, amp_pitch=14.0, radial_lag=0.06)
    clips.append(walk.build())

    # 3. kagura_bell_spin (1.65s): ceremonial pirouette strike + radial tail bloom
    spin = ClipBuilder("kagura_bell_spin", 1.65, "once", archetype="kitsune_miko_dancer")
    if w is not None:
        spin.pos(w, 0.0, 0.0, 0.0, 0.0)
        spin.pos(w, 0.35, 0.6, -1.8, 2.0)
        spin.pos(w, 0.60, -0.4, 2.2, -2.2)
        spin.hold(w, 0.75, 0.90, pos=(0.0, 0.4, -4.6), interp="linear", tremor_pos=(0.2, 0.2, -0.2))
        spin.pos(w, 1.25, 0.0, -0.6, -1.8)
        spin.pos(w, 1.65, 0.0, 0.0, 0.0)

        spin.rot(w, 0.0, 0.0, 0.0, 0.0)
        spin.rot(w, 0.35, 14.0, -40.0, 0.0)
        spin.rot(w, 0.55, -8.0, 180.0, 8.0, "linear")
        spin.hold(w, 0.75, 0.90, rot=(-12.0, 360.0, 0.0), interp="linear", tremor_rot=(1.5, 2.0, 0.0))
        spin.rot(w, 1.65, 0.0, 360.0, 0.0)
    if rig.arm_r is not None:
        spin.rot(rig.arm_r, 0.0, -34.0, -18.0, 26.0)
        spin.rot(rig.arm_r, 0.35, -18.0, 34.0, 12.0)
        spin.hold(rig.arm_r, 0.75, 0.90, rot=(-108.0, -28.0, 68.0), interp="linear", tremor_rot=(2.0, 2.0, 0.0))
        spin.rot(rig.arm_r, 1.65, -34.0, -18.0, 26.0)
    if rig.arm_l is not None:
        spin.rot(rig.arm_l, 0.0, -28.0, 22.0, -22.0)
        spin.rot(rig.arm_l, 0.35, -16.0, -30.0, -12.0)
        spin.hold(rig.arm_l, 0.75, 0.90, rot=(-96.0, 26.0, -64.0), interp="linear")
        spin.rot(rig.arm_l, 1.65, -28.0, 22.0, -22.0)
    for t_idx, chain in enumerate(rig.tail_chains):
        dt = snap_tick(0.05 * (t_idx % 4))
        for seg_i, bone in enumerate(chain):
            s_dt = snap_tick(dt + 0.08 * seg_i)
            if seg_i == 0:
                spin.pos(bone, 0.0, 0.0, 0.0, 0.0)
                spin.pos(bone, min(1.65, 0.35 + s_dt), 0.0, -0.5, 0.5)
                spin.hold(bone, min(1.65, 0.75 + s_dt), min(1.65, 0.90 + s_dt), pos=(0.4, 0.8, -0.4), interp="linear")
                spin.pos(bone, 1.65, 0.0, 0.0, 0.0)
            spin.rot(bone, 0.0, 10.0, 0.0, 0.0)
            spin.rot(bone, min(1.65, 0.35 + s_dt), 24.0, -36.0, 0.0)
            spin.hold(bone, min(1.65, 0.75 + s_dt), min(1.65, 0.90 + s_dt), rot=(-18.0, 44.0, 14.0), interp="linear")
            spin.rot(bone, 1.65, 10.0, 0.0, 0.0)
    clips.append(spin.build())

    # 4. foxfire_fan_cast (1.55s): 5-phase snapping fan cast
    cast = ClipBuilder("foxfire_fan_cast", 1.55, "once", archetype="kitsune_miko_dancer")
    cast.add_weighted_combat_5phase(
        rig,
        antic_t=0.40,
        strike_dur=0.12,
        hitstop_dur=0.13,
        follow_t=0.95,
        antic_z=2.4,
        crouch_y=-1.6,
        lunge_z=-4.8,
        lunge_y=0.4,
        torso_coil=(8.0, -40.0, -8.0),
        torso_strike=(-16.0, 52.0, 8.0),
        arm_r_coil=(-42.0, 46.0, 18.0),
        arm_r_strike=(-98.0, -48.0, 46.0),
        arm_l_coil=(-34.0, -34.0, -24.0),
        arm_l_strike=(-88.0, 42.0, -44.0),
        weapon_coil=(-14.0, 28.0, -18.0),
        weapon_strike=(42.0, -34.0, 38.0),
    )
    clips.append(cast.build())

    # 5. death (2.1s, hold): graceful collapse + 9-tail fan settle
    death = ClipBuilder("death", 2.1, "hold", archetype="kitsune_miko_dancer")
    death.add_grounded_death(rig, style="forward_kneel", drop_scale=0.95)
    clips.append(death.build())

    return clips


# --- Archetype 10: arcane_archmage_wraith ---


def _gen_arcane_archmage_wraith(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (4.0s): levitating figure-8 drift
    idle = ClipBuilder("idle", 4.0, "loop", archetype="arcane_archmage_wraith")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 1.8, 0.0)
        idle.pos(w, 1.0, 1.2, 2.9, -0.5)
        idle.pos(w, 2.0, 0.0, 1.4, 0.4)
        idle.pos(w, 3.0, -1.2, 2.9, -0.5)
        idle.rot(w, 0.0, 6.0, 0.0, 0.0)
        idle.rot(w, 1.0, 10.0, 6.0, -6.0)
        idle.rot(w, 2.0, 4.0, 0.0, 0.0)
        idle.rot(w, 3.0, 10.0, -6.0, 6.0)
    if rig.torso is not None and rig.torso != w:
        idle.rot(rig.torso, 0.0, -4.0, 0.0, 0.0)
        idle.rot(rig.torso, 1.0, -8.0, -6.0, 4.0)
        idle.rot(rig.torso, 3.0, -8.0, 6.0, -4.0)
    if rig.arm_r is not None:
        idle.pos(rig.arm_r, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.arm_r, 2.0, 0.0, 0.8, -0.4)
        idle.rot(rig.arm_r, 0.0, -28.0, -12.0, 18.0)
        idle.rot(rig.arm_r, 2.0, -38.0, -6.0, 26.0)
    if rig.arm_l is not None:
        idle.rot(rig.arm_l, 0.0, -32.0, 18.0, -20.0)
        idle.rot(rig.arm_l, 2.0, -22.0, 12.0, -28.0)
    if rig.weapon_main is not None:
        idle.pos(rig.weapon_main, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.weapon_main, 1.0, 0.0, 1.2, 0.0)
        idle.pos(rig.weapon_main, 2.0, 0.0, -0.4, 0.0)
        idle.pos(rig.weapon_main, 3.0, 0.0, 1.2, 0.0)
        idle.rot(rig.weapon_main, 0.0, 0.0, 0.0, 6.0)
        idle.rot(rig.weapon_main, 2.0, 8.0, 14.0, -6.0)
    drv = idle.track(rig.torso or w)
    for ch in rig.cape_chains + rig.hair_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.16, amp_growth=1.24, base_bias=(14.0, 0.0, 0.0))
    clips.append(idle.build())

    # 2. walk (1.35s): spectral forward glide
    walk = ClipBuilder("walk", 1.35, "loop", archetype="arcane_archmage_wraith")
    if w is not None:
        walk.pos(w, 0.0, 0.5, 2.4, 0.0)
        walk.pos(w, 0.35, 0.0, 1.2, -1.4)
        walk.pos(w, 0.70, -0.5, 2.4, 0.0)
        walk.pos(w, 1.05, 0.0, 1.2, -1.4)
        walk.rot(w, 0.0, 22.0, -4.0, -5.0)
        walk.rot(w, 0.70, 26.0, 4.0, 5.0)
    if rig.torso is not None and rig.torso != w:
        walk.rot(rig.torso, 0.0, 10.0, 6.0, 3.0)
        walk.rot(rig.torso, 0.70, 14.0, -6.0, -3.0)
    for leg in (rig.leg_l, rig.leg_r):
        if leg is not None:
            walk.rot(leg, 0.0, 28.0, 0.0, 0.0)
            walk.rot(leg, 0.70, 40.0, 0.0, 0.0)
    drv_w = walk.track(rig.torso or w)
    for ch in rig.cape_chains + rig.hair_chains:
        walk.propagate_chain(ch, driver_track=drv_w, lag_step=0.12, amp_growth=1.26, base_bias=(28.0, 0.0, 0.0))
    clips.append(walk.build())

    # 3. sigil_summon_charge (1.75s): levitation gather -> outward sigil detonation
    summon = ClipBuilder("sigil_summon_charge", 1.75, "once", archetype="arcane_archmage_wraith")
    if w is not None:
        summon.pos(w, 0.0, 0.0, 1.8, 0.0)
        summon.pos(w, 0.50, 0.0, 4.4, 2.4)
        summon.hold(w, 0.65, 0.85, pos=(0.0, 3.2, -4.2), interp="linear", tremor_pos=(0.3, 0.3, -0.25))
        summon.pos(w, 1.25, 0.0, 2.4, -1.4)
        summon.pos(w, 1.75, 0.0, 1.8, 0.0)
    if rig.torso is not None and rig.torso != w:
        summon.rot(rig.torso, 0.0, 0.0, 0.0, 0.0)
        summon.rot(rig.torso, 0.50, 20.0, 0.0, 0.0)
        summon.hold(rig.torso, 0.65, 0.85, rot=(-28.0, 0.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 2.0))
        summon.rot(rig.torso, 1.75, 0.0, 0.0, 0.0)
    for side_sgn, arm in ((-1.0, rig.arm_l), (1.0, rig.arm_r)):
        if arm is not None:
            summon.rot(arm, 0.0, -28.0, 0.0, side_sgn * 18.0)
            summon.rot(arm, 0.50, -56.0, side_sgn * -36.0, side_sgn * -16.0)
            summon.hold(arm, 0.65, 0.85, rot=(-112.0, side_sgn * 32.0, side_sgn * 66.0), interp="linear", tremor_rot=(2.5, 0.0, 2.5))
            summon.rot(arm, 1.75, -28.0, 0.0, side_sgn * 18.0)
    drv_s = summon.track(rig.torso or w)
    for ch in rig.cape_chains:
        summon.propagate_chain(ch, driver_track=drv_s, lag_step=0.12, amp_growth=1.22, base_bias=(22.0, 0.0, 0.0))
    clips.append(summon.build())

    # 4. void_scythe_reap (1.55s): 5-phase diving spectral scythe reap / beam cast
    reap = ClipBuilder("void_scythe_reap", 1.55, "once", archetype="arcane_archmage_wraith")
    reap.add_weighted_combat_5phase(
        rig,
        antic_t=0.45,
        strike_dur=0.12,
        hitstop_dur=0.14,
        follow_t=0.95,
        antic_z=3.0,
        crouch_y=2.4,
        lunge_z=-5.8,
        lunge_y=-1.2,
        torso_coil=(-16.0, -52.0, -12.0),
        torso_strike=(24.0, 62.0, 14.0),
        arm_r_coil=(-128.0, -42.0, 34.0),
        arm_r_strike=(46.0, 48.0, -32.0),
        weapon_coil=(-44.0, -22.0, 18.0),
        weapon_strike=(66.0, 28.0, -34.0),
        tremor_deg=2.5,
    )
    clips.append(reap.build())

    # 5. death (2.3s, hold): levitation loss -> plummet collapse
    death = ClipBuilder("death", 2.3, "hold", archetype="arcane_archmage_wraith")
    death.add_grounded_death(rig, style="aerial_plummet", drop_scale=1.1)
    clips.append(death.build())

    return clips


# --- Archetype 11: quadruped_mount_pet ---


def _gen_quadruped_mount_pet(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (3.2s): tail wag + ear perk + head curiosity tilt
    idle = ClipBuilder("idle", 3.2, "loop", archetype="quadruped_mount_pet")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0)
        idle.pos(w, 1.1, 0.0, 0.55, -0.2)
        idle.pos(w, 2.2, 0.0, -0.25, 0.1)
    if rig.torso is not None and rig.torso != w:
        idle.pos(rig.torso, 0.0, 0.0, 0.0, 0.0)
        idle.pos(rig.torso, 1.2, 0.0, 0.65, -0.25)
        idle.rot(rig.torso, 0.0, 2.0, 0.0, 0.0)
        idle.rot(rig.torso, 1.5, -4.0, 3.0, 0.0)
    if rig.head is not None:
        idle.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
        idle.rot(rig.head, 0.9, -6.0, 10.0, 12.0)
        idle.rot(rig.head, 2.1, -4.0, -10.0, -10.0)
    for i, ear in enumerate(rig.ear_bones):
        sgn = -1.0 if (ear.side == "L" or i % 2 == 0) else 1.0
        idle.rot(ear, 0.0, 0.0, 0.0, sgn * 4.0, "catmullrom")
        idle.rot(ear, 0.70, -18.0, sgn * 8.0, sgn * -14.0, "linear")
        idle.rot(ear, 0.85, 6.0, 0.0, sgn * 10.0, "linear")
        idle.rot(ear, 2.10, -22.0, sgn * 10.0, sgn * -16.0, "linear")
        idle.rot(ear, 2.25, 0.0, 0.0, sgn * 4.0, "linear")
    for tail in rig.tail_chains:
        if tail:
            tb0 = tail[0]
            idle.rot(tb0, 0.0, 16.0, 28.0, 8.0)
            idle.rot(tb0, 0.8, 22.0, -28.0, -8.0)
            idle.rot(tb0, 1.6, 16.0, 28.0, 8.0)
            idle.rot(tb0, 2.4, 22.0, -28.0, -8.0)
            idle.propagate_chain(tail, driver_track=idle.track(tb0), lag_step=0.10, amp_growth=1.22, start_index=1)
    clips.append(idle.build())

    # 2. walk (0.90s): bounding gallop with suspension phase
    walk = ClipBuilder("walk", 0.90, "loop", archetype="quadruped_mount_pet")
    _author_quadruped_gait(
        walk,
        rig,
        drop_y=-1.5,
        lift_y=1.1,
        sway_x=0.5,
        surge_z=-1.6,
        leg_amp=42.0,
        foot_lift_y=2.6,
        gallop=True,
    )
    for ear in rig.ear_bones:
        walk.rot(ear, 0.0, 18.0, 0.0, 0.0)
        walk.rot(ear, 0.45, -14.0, 0.0, 0.0)
    clips.append(walk.build())

    # 3. playful_bounce (1.35s): play-bow crouch -> spring leap -> cushioned squash
    bounce = ClipBuilder("playful_bounce", 1.35, "once", archetype="quadruped_mount_pet")
    if w is not None:
        bounce.pos(w, 0.0, 0.0, 0.0, 0.0)
        bounce.pos(w, 0.35, 0.0, -2.2, 1.8)
        bounce.hold(w, 0.50, 0.65, pos=(0.0, 4.6, -3.6), interp="linear", tremor_pos=(0.0, 0.25, 0.0))
        bounce.pos(w, 0.85, 0.0, -1.6, -3.4, "linear")
        bounce.pos(w, 1.10, 0.0, 0.4, -1.2)
        bounce.pos(w, 1.35, 0.0, 0.0, 0.0)

        bounce.rot(w, 0.0, 0.0, 0.0, 0.0)
        bounce.rot(w, 0.35, 22.0, 0.0, 0.0)
        bounce.hold(w, 0.50, 0.65, rot=(-24.0, 0.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 0.0))
        bounce.rot(w, 0.85, 16.0, 0.0, 0.0, "linear")
        bounce.rot(w, 1.35, 0.0, 0.0, 0.0)
    for slot, lb in rig.quad_legs.items():
        is_front = slot in ("fl", "fr")
        bounce.rot(lb, 0.0, 0.0, 0.0, 0.0)
        bounce.rot(lb, 0.35, -44.0 if is_front else 24.0, 0.0, 0.0)
        bounce.hold(lb, 0.50, 0.65, rot=(-62.0 if is_front else 58.0, 0.0, 0.0), interp="linear")
        bounce.rot(lb, 1.35, 0.0, 0.0, 0.0)
    for tail in rig.tail_chains:
        if tail:
            tb0 = tail[0]
            bounce.rot(tb0, 0.0, 12.0, 0.0, 0.0)
            bounce.rot(tb0, 0.35, 42.0, 32.0, 0.0)
            bounce.rot(tb0, 0.65, -18.0, -34.0, 0.0)
            bounce.rot(tb0, 1.00, 26.0, 24.0, 0.0)
            bounce.rot(tb0, 1.35, 12.0, 0.0, 0.0)
            bounce.propagate_chain(tail, driver_track=bounce.track(tb0), lag_step=0.10, amp_growth=1.22, start_index=1)
    clips.append(bounce.build())

    # 4. bite_lunge (1.25s): 5-phase rapid snap bite
    bite = ClipBuilder("bite_lunge", 1.25, "once", archetype="quadruped_mount_pet")
    if w is not None:
        bite.pos(w, 0.0, 0.0, 0.0, 0.0)
        bite.pos(w, 0.35, 0.0, -1.8, 2.4)
        bite.hold(w, 0.45, 0.60, pos=(0.0, 0.6, -4.8), interp="linear", tremor_pos=(0.3, 0.2, -0.25))
        bite.pos(w, 0.90, 0.0, -0.4, -1.8)
        bite.pos(w, 1.25, 0.0, 0.0, 0.0)
    if rig.head is not None:
        bite.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
        bite.rot(rig.head, 0.35, -26.0, -12.0, 0.0)
        bite.hold(rig.head, 0.45, 0.60, rot=(24.0, 16.0, -10.0), interp="linear", tremor_rot=(2.5, -2.5, 2.0))
        bite.rot(rig.head, 1.25, 0.0, 0.0, 0.0)
    if rig.jaw is not None:
        bite.rot(rig.jaw, 0.0, 0.0, 0.0, 0.0)
        bite.rot(rig.jaw, 0.35, 48.0, 0.0, 0.0)
        bite.hold(rig.jaw, 0.45, 0.60, rot=(2.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        bite.rot(rig.jaw, 1.25, 0.0, 0.0, 0.0)
    drv_b = bite.track(rig.head or w)
    for tail in rig.tail_chains:
        bite.propagate_chain(tail, driver_track=drv_b, lag_step=0.10, amp_growth=1.20)
    clips.append(bite.build())

    # 5. death (2.0s, hold): grounded side-slump death
    death = ClipBuilder("death", 2.0, "hold", archetype="quadruped_mount_pet")
    death.add_grounded_death(rig, style="side_roll", drop_scale=0.9)
    clips.append(death.build())

    return clips


# --- Archetype 12: plushie_chibi ---


def _gen_plushie_chibi(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    w = rig.root or rig.pelvis

    # 1. idle (2.8s): soft-body squash-and-stretch breath, head tilt, floppy ear wave
    idle = ClipBuilder("idle", 2.8, "loop", archetype="plushie_chibi")
    if w is not None:
        idle.pos(w, 0.0, 0.0, 0.0, 0.0)
        idle.pos(w, 0.7, 0.2, -0.5, 0.0)
        idle.pos(w, 1.4, 0.0, 0.6, 0.0)
        idle.pos(w, 2.1, -0.2, -0.5, 0.0)
        idle.scale(w, 0.0, 1.0, 1.0, 1.0)
        idle.scale(w, 0.7, 1.07, 0.92, 1.07)
        idle.scale(w, 1.4, 0.95, 1.08, 0.95)
        idle.scale(w, 2.1, 1.07, 0.92, 1.07)
    if rig.head is not None:
        idle.rot(rig.head, 0.0, 0.0, 0.0, 0.0)
        idle.rot(rig.head, 0.85, 6.0, 8.0, 16.0)
        idle.rot(rig.head, 1.95, -4.0, -8.0, -16.0)
    for i, ear in enumerate(rig.ear_bones):
        sgn = -1.0 if (ear.side == "L" or i % 2 == 0) else 1.0
        dt = snap_tick(0.10 * (i % 2))
        idle.rot(ear, snap_tick((0.0 + dt) % 2.8), 6.0, 0.0, sgn * 10.0)
        idle.rot(ear, snap_tick((0.7 + dt) % 2.8), -14.0, 0.0, sgn * 28.0)
        idle.rot(ear, snap_tick((1.4 + dt) % 2.8), 16.0, 0.0, sgn * -8.0)
        idle.rot(ear, snap_tick((2.1 + dt) % 2.8), -12.0, 0.0, sgn * 24.0)
    for side_sgn, arm in ((-1.0, rig.arm_l), (1.0, rig.arm_r)):
        if arm is not None:
            idle.rot(arm, 0.0, 0.0, 0.0, side_sgn * 14.0)
            idle.rot(arm, 1.4, -14.0, 0.0, side_sgn * 28.0)
    drv = idle.track(rig.head or w)
    for ch in rig.hair_chains + rig.tail_chains + rig.cape_chains:
        idle.propagate_chain(ch, driver_track=drv, lag_step=0.12, amp_growth=1.22)
    clips.append(idle.build())

    # 2. walk (0.85s): bouncy soft-body squash-and-stretch hop
    walk = ClipBuilder("walk", 0.85, "loop", archetype="plushie_chibi")
    if w is not None:
        walk.pos(w, 0.0, 0.0, -1.1, 0.3, "linear")
        walk.pos(w, 0.20, 0.4, 2.2, -0.6)
        walk.pos(w, 0.40, 0.0, 3.6, -1.2)
        walk.pos(w, 0.65, -0.4, 1.4, -0.5)
        walk.pos(w, 0.85, 0.0, -1.1, 0.3, "linear")

        walk.scale(w, 0.0, 1.15, 0.83, 1.15, "linear")
        walk.scale(w, 0.20, 0.88, 1.16, 0.88)
        walk.scale(w, 0.40, 0.94, 1.08, 0.94)
        walk.scale(w, 0.65, 0.90, 1.12, 0.90)
        walk.scale(w, 0.85, 1.15, 0.83, 1.15, "linear")

        walk.rot(w, 0.0, 10.0, 0.0, 0.0)
        walk.rot(w, 0.40, -12.0, 0.0, 8.0)
    if rig.head is not None:
        walk.rot(rig.head, 0.0, 12.0, 0.0, -6.0)
        walk.rot(rig.head, 0.45, -14.0, 0.0, 8.0)
    for i, ear in enumerate(rig.ear_bones):
        sgn = -1.0 if (ear.side == "L" or i % 2 == 0) else 1.0
        walk.rot(ear, 0.0, 26.0, 0.0, sgn * 28.0)
        walk.rot(ear, 0.25, -24.0, 0.0, sgn * -12.0)
        walk.rot(ear, 0.55, 34.0, 0.0, sgn * 36.0)
    for leg in (rig.leg_l, rig.leg_r):
        if leg is not None:
            walk.rot(leg, 0.0, -14.0, 0.0, 0.0)
            walk.rot(leg, 0.40, 32.0, 0.0, 0.0)
    clips.append(walk.build())

    # 3. cheer_hop (1.35s): 5-phase joyful star-jump
    cheer = ClipBuilder("cheer_hop", 1.35, "once", archetype="plushie_chibi")
    if w is not None:
        cheer.pos(w, 0.0, 0.0, 0.0, 0.0)
        cheer.pos(w, 0.30, 0.0, -1.8, 1.2)
        cheer.hold(w, 0.45, 0.60, pos=(0.0, 5.4, -2.4), interp="linear", tremor_pos=(0.0, 0.25, 0.0))
        cheer.pos(w, 0.85, 0.0, -1.4, -2.0, "linear")
        cheer.pos(w, 1.05, 0.0, 0.6, -0.8)
        cheer.pos(w, 1.35, 0.0, 0.0, 0.0)

        cheer.scale(w, 0.0, 1.0, 1.0, 1.0)
        cheer.scale(w, 0.30, 1.20, 0.78, 1.20)
        cheer.hold(w, 0.45, 0.60, scale=(0.86, 1.18, 0.86), interp="linear")
        cheer.scale(w, 0.85, 1.18, 0.82, 1.18, "linear")
        cheer.scale(w, 1.35, 1.0, 1.0, 1.0)
    for side_sgn, arm in ((-1.0, rig.arm_l), (1.0, rig.arm_r)):
        if arm is not None:
            cheer.rot(arm, 0.0, 0.0, 0.0, side_sgn * 14.0)
            cheer.rot(arm, 0.30, 24.0, 0.0, side_sgn * 8.0)
            cheer.hold(arm, 0.45, 0.60, rot=(-148.0, 0.0, side_sgn * 36.0), interp="linear", tremor_rot=(3.0, 0.0, 2.0))
            cheer.rot(arm, 1.35, 0.0, 0.0, side_sgn * 14.0)
    clips.append(cheer.build())

    # 4. bonk_tackle (1.25s): 5-phase chibi headbutt
    bonk = ClipBuilder("bonk_tackle", 1.25, "once", archetype="plushie_chibi")
    bonk.add_weighted_combat_5phase(
        rig,
        antic_t=0.35,
        strike_dur=0.11,
        hitstop_dur=0.12,
        follow_t=0.85,
        antic_z=2.2,
        crouch_y=-1.4,
        lunge_z=-4.4,
        lunge_y=0.6,
        torso_coil=(-20.0, 0.0, 0.0),
        torso_strike=(38.0, 0.0, 0.0),
        arm_r_coil=(-40.0, 0.0, 42.0),
        arm_r_strike=(48.0, 0.0, 18.0),
        arm_l_coil=(-40.0, 0.0, -42.0),
        arm_l_strike=(48.0, 0.0, -18.0),
    )
    clips.append(bonk.build())

    # 5. death (1.9s, hold): comical soft backward flop
    death = ClipBuilder("death", 1.9, "hold", archetype="plushie_chibi")
    death.add_grounded_death(rig, style="backward_flop", drop_scale=0.85)
    clips.append(death.build())

    return clips


# --- Archetype 13: weapon_bespoke (7 distinct heroic showcase + VFX choreographies) ---


_WEAPON_DEFAULT_ACCENTS: Dict[str, Tuple[int, int, int]] = {
    "greatsword": (255, 198, 92),
    "katana": (120, 220, 255),
    "scythe": (196, 118, 255),
    "longbow": (132, 245, 198),
    "daggers": (255, 106, 148),
    "staff_totem_focus": (112, 186, 255),
    "axe_halberd_pick": (255, 136, 72),
}

_WEAPON_VFX_BONE_TOKENS: Tuple[str, ...] = (
    "vfx_slash",
    "vfx_projectile",
    "vfx_arrow",
    "vfx_rune",
)


def _encode_rgba_png_data_uri(rgba: np.ndarray) -> str:
    """Encode an HxWx4 uint8 RGBA numpy array into a Blockbench PNG data URI."""
    arr = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    raw_rows = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw_rows, level=6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def _normalize_accent_rgb(
    accent_rgb: Optional[Sequence[int]],
    weapon_style: str,
) -> Tuple[int, int, int]:
    if accent_rgb is not None and len(accent_rgb) >= 3:
        return (
            int(_clamp(float(accent_rgb[0]), 0.0, 255.0)),
            int(_clamp(float(accent_rgb[1]), 0.0, 255.0)),
            int(_clamp(float(accent_rgb[2]), 0.0, 255.0)),
        )
    return _WEAPON_DEFAULT_ACCENTS.get(weapon_style, (120, 215, 255))


def _accent_ramp(rgb: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
    r, g, b = rgb
    core = (
        int(round(r + (255 - r) * 0.72)),
        int(round(g + (255 - g) * 0.72)),
        int(round(b + (255 - b) * 0.72)),
    )
    mid = (r, g, b)
    rim = (
        int(round(r * 0.58)),
        int(round(g * 0.58)),
        int(round(b * 0.64)),
    )
    return core, mid, rim


def _paint_vfx_crescent_slash_rgba(
    accent_rgb: Tuple[int, int, int],
    size: int = 32,
) -> np.ndarray:
    """Paint a crisp 32x32 alpha-cutout glowing crescent slash wave sprite."""
    core, mid, rim = _accent_ramp(accent_rgb)
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    cx = (size - 1) * 0.5
    cy = (size - 1) * 0.52
    outer_r = size * 0.45
    inner_cx = cx + size * 0.04
    inner_cy = cy + size * 0.16
    inner_r = size * 0.37

    for y in range(size):
        for x in range(size):
            dx = x - cx
            dy = y - cy
            d_out = math.hypot(dx, dy)
            d_in = math.hypot(x - inner_cx, y - inner_cy)
            ang = math.atan2(-dy, dx)
            # Sweeping upper crescent spanning ~155 deg with tapered leading and trailing horns.
            if d_out <= outer_r and d_in >= inner_r and -0.18 <= ang <= math.pi + 0.18:
                t_edge = (d_out - (outer_r - 2.2)) / 2.2
                if t_edge >= 0.35:
                    rgba[y, x] = (core[0], core[1], core[2], 255)
                elif d_in >= inner_r + 1.4:
                    rgba[y, x] = (mid[0], mid[1], mid[2], 255)
                else:
                    rgba[y, x] = (rim[0], rim[1], rim[2], 255)
            # Subtle secondary wind-wake sliver inside the arc.
            elif (outer_r * 0.66) <= d_out <= (outer_r * 0.73) and 0.55 <= ang <= (math.pi - 0.55):
                rgba[y, x] = (mid[0], mid[1], mid[2], 255)
    return rgba


def _paint_vfx_wind_arrow_rgba(
    accent_rgb: Tuple[int, int, int],
    size: int = 32,
) -> np.ndarray:
    """Paint a crisp 32x32 alpha-cutout glowing wind-arrow projectile sprite (tip at v=0)."""
    core, mid, rim = _accent_ramp(accent_rgb)
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    mid_x = (size - 1) * 0.5

    for y in range(size):
        for x in range(size):
            adx = abs(x - mid_x)
            # Sharp arrowhead (y: 1..10)
            if 1 <= y <= 10:
                half_w = (y - 1) * 0.62 + 0.6
                if adx <= half_w:
                    col = core if adx <= max(0.8, half_w * 0.45) else (mid if adx <= half_w * 0.8 else rim)
                    rgba[y, x] = (col[0], col[1], col[2], 255)
                    continue
            # Radiant energy shaft (y: 9..28)
            if 9 <= y <= 28 and adx <= 1.6:
                col = core if adx <= 0.7 else mid
                rgba[y, x] = (col[0], col[1], col[2], 255)
                continue
            # Swept wind-vane fletching fins (y: 21..30)
            if 21 <= y <= 30:
                fin_span = 1.6 + (y - 21) * 0.72
                fin_in = max(1.6, (y - 24) * 0.62)
                if fin_in <= adx <= fin_span:
                    col = mid if adx <= (fin_span - 1.2) else rim
                    rgba[y, x] = (col[0], col[1], col[2], 255)
                    continue
            # Flanking aerodynamic slipstream streaks (y: 10..24)
            if 10 <= y <= 24 and 4.2 <= adx <= 5.4 and (y % 2 == 0 or y <= 18):
                rgba[y, x] = (rim[0], rim[1], rim[2], 255)
    return rgba


def _paint_vfx_rune_ring_rgba(
    accent_rgb: Tuple[int, int, int],
    size: int = 32,
) -> np.ndarray:
    """Paint a crisp 32x32 alpha-cutout radiant concentric arcane rune shockwave ring."""
    core, mid, rim = _accent_ramp(accent_rgb)
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    cx = (size - 1) * 0.5
    cy = (size - 1) * 0.5

    for y in range(size):
        for x in range(size):
            dx = x - cx
            dy = y - cy
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            # Outer radiant circle (r: 12.2..14.8)
            if 12.2 <= r <= 14.8:
                col = core if 13.0 <= r <= 14.0 else mid
                rgba[y, x] = (col[0], col[1], col[2], 255)
                continue
            # Inner arcane circle (r: 8.6..10.1)
            if 8.6 <= r <= 10.1:
                col = mid if 9.0 <= r <= 9.8 else rim
                rgba[y, x] = (col[0], col[1], col[2], 255)
                continue
            # 8 radial rune spoke pips bridging inner and outer ring
            if 9.8 <= r <= 12.6:
                sector = abs(((ang + math.pi) % (math.pi * 0.25)) - (math.pi * 0.125))
                if sector <= 0.11:
                    rgba[y, x] = (core[0], core[1], core[2], 255)
                    continue
            # 4 cardinal star diamond tips inside inner ring
            if 5.5 <= r <= 8.6:
                card = min(abs(dx), abs(dy))
                if card <= 0.9:
                    rgba[y, x] = (rim[0], rim[1], rim[2], 255)
    return rgba


def _measure_weapon_bounds(bbmodel: Mapping[str, Any]) -> Tuple[float, float, float, float, float, float]:
    """Return (min_x, max_x, min_y, max_y, min_z, max_z) across structural elements."""
    xs: List[float] = []
    ys: List[float] = []
    zs: List[float] = []
    for el in bbmodel.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        ename = str(el.get("name") or "")
        if _is_hitbox_name(ename) or _is_vfx_name(ename):
            continue
        fr = el.get("from")
        to = el.get("to")
        if isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3:
            xs.extend((_safe_float(fr[0]), _safe_float(to[0])))
            ys.extend((_safe_float(fr[1]), _safe_float(to[1])))
            zs.extend((_safe_float(fr[2]), _safe_float(to[2])))
    if len(xs) < 2:
        return (-4.0, 4.0, 0.0, 24.0, -4.0, 4.0)
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def _mk_vfx_plane_cube(
    seed_scope: str,
    name: str,
    fr: Sequence[float],
    to: Sequence[float],
    origin: Sequence[float],
    tex_idx: int,
    plane_axis: str,
    *,
    rotation: Optional[Sequence[float]] = None,
    uv_size: int = 32,
) -> Dict[str, Any]:
    """Create a 0.0v alpha-cutout emissive Blockbench plane element."""
    if plane_axis == "y":
        active_faces = ("up", "down")
    elif plane_axis == "x":
        active_faces = ("east", "west")
    else:
        active_faces = ("north", "south")
    faces: Dict[str, Dict[str, Any]] = {}
    for fn in ("north", "east", "south", "west", "up", "down"):
        if fn in active_faces:
            faces[fn] = {"uv": [0, 0, uv_size, uv_size], "texture": tex_idx}
        else:
            faces[fn] = {"uv": [0, 0, 0, 0], "texture": None}
    el: Dict[str, Any] = {
        "name": name,
        "box_uv": False,
        "rescale": False,
        "locked": False,
        "light_emission": 15,
        "render_order": "default",
        "allow_mirror_modeling": True,
        "from": [round(float(v), 4) for v in fr],
        "to": [round(float(v), 4) for v in to],
        "autouv": 0,
        "color": 0,
        "origin": [round(float(v), 4) for v in origin],
        "faces": faces,
        "type": "cube",
        "uuid": _det_uuid(f"v13_vfx_cube:{seed_scope}:{name}"),
    }
    if rotation is not None and any(abs(float(r)) > 1e-4 for r in rotation):
        el["rotation"] = [round(float(r), 4) for r in rotation]
    return el


def _has_weapon_vfx_bone(bbmodel: Mapping[str, Any]) -> bool:
    bones, _ = _parse_bones(bbmodel)
    for b in bones.values():
        low = b.name.lower()
        if any(tok in low for tok in _WEAPON_VFX_BONE_TOKENS):
            return True
    return False


def attach_weapon_slash_vfx_bones(
    bb: Dict[str, Any],
    weapon_style: str = "auto",
    accent_rgb: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Attach a lightweight 0.0v alpha-cutout energy VFX bone onto a weapon .bbmodel.

    Idempotent: if the model already contains a vfx_slash_arc, vfx_projectile,
    vfx_arrow, or vfx_rune_ring bone, returns bb unchanged. Mutates bb in place
    and returns bb so both in-place and assignment call patterns work cleanly.
    """
    rig = map_rig_bones(bb)
    style = weapon_style if weapon_style in WEAPON_STYLES else detect_weapon_style(rig)
    if _has_weapon_vfx_bone(bb):
        return bb

    rgb = _normalize_accent_rgb(accent_rgb, style)
    model_name = str(bb.get("name") or bb.get("model_identifier") or "weapon")
    seed_scope = f"{model_name}:{style}"

    if style == "longbow":
        rgba = _paint_vfx_wind_arrow_rgba(rgb, size=32)
        tex_stem = f"{model_name}_vfx_arrow_v13"
    elif style == "staff_totem_focus":
        rgba = _paint_vfx_rune_ring_rgba(rgb, size=32)
        tex_stem = f"{model_name}_vfx_rune_v13"
    else:
        rgba = _paint_vfx_crescent_slash_rgba(rgb, size=32)
        tex_stem = f"{model_name}_vfx_slash_v13"

    textures = bb.setdefault("textures", [])
    if not isinstance(textures, list):
        textures = []
        bb["textures"] = textures

    # If the model has structural elements referencing texture 0 but no texture list yet,
    # preserve slot 0 with a neutral base texture so structural faces stay intact.
    if not textures and (bb.get("elements") or []):
        neutral = np.full((16, 16, 4), (210, 214, 222, 255), dtype=np.uint8)
        textures.append(
            {
                "path": f"{model_name}_base.png",
                "name": f"{model_name}_base.png",
                "id": "0",
                "width": 16,
                "height": 16,
                "uv_width": 16,
                "uv_height": 16,
                "render_mode": "default",
                "visible": True,
                "internal": True,
                "saved": True,
                "uuid": _det_uuid(f"v13_vfx_base:{seed_scope}"),
                "source": _encode_rgba_png_data_uri(neutral),
            }
        )

    vfx_tex_idx = len(textures)
    vfx_uri = _encode_rgba_png_data_uri(rgba)
    textures.append(
        {
            "path": f"{tex_stem}.png",
            "name": f"{tex_stem}.png",
            "id": str(vfx_tex_idx),
            "width": 32,
            "height": 32,
            "uv_width": 32,
            "uv_height": 32,
            "render_mode": "default",
            "visible": True,
            "internal": True,
            "saved": True,
            "uuid": _det_uuid(f"v13_vfx_tex:{seed_scope}:diff"),
            "source": vfx_uri,
        }
    )
    textures.append(
        {
            "path": f"{tex_stem}_e.png",
            "name": f"{tex_stem}_e.png",
            "id": str(vfx_tex_idx + 1),
            "width": 32,
            "height": 32,
            "uv_width": 32,
            "uv_height": 32,
            "render_mode": "emissive",
            "visible": True,
            "internal": True,
            "saved": True,
            "uuid": _det_uuid(f"v13_vfx_tex:{seed_scope}:em"),
            "source": vfx_uri,
        }
    )

    min_x, max_x, min_y, max_y, min_z, max_z = _measure_weapon_bounds(bb)
    cx = round(0.5 * (min_x + max_x), 3)
    cy = round(0.5 * (min_y + max_y), 3)
    cz = round(0.5 * (min_z + max_z), 3)
    span = _clamp(max(max_x - min_x, max_y - min_y, max_z - min_z), 14.0, 40.0)

    bones_to_attach: List[Tuple[str, List[float], List[Dict[str, Any]]]] = []
    if style == "longbow":
        arrow_bone = rig.weapon_parts.get("arrow")
        ax, ay, az = arrow_bone.origin if arrow_bone is not None else (cx, cy, cz)
        c_h = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_arrow_plane_h",
            [ax - 2.2, ay, az - 9.0],
            [ax + 2.2, ay, az + 7.0],
            [ax, ay, az],
            vfx_tex_idx,
            "y",
        )
        c_v = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_arrow_plane_v",
            [ax, ay - 2.2, az - 9.0],
            [ax, ay + 2.2, az + 7.0],
            [ax, ay, az],
            vfx_tex_idx,
            "x",
        )
        bones_to_attach.append(("vfx_arrow", [round(ax, 3), round(ay, 3), round(az, 3)], [c_h, c_v]))
    elif style == "staff_totem_focus":
        ry = round(min_y + 0.5, 3)
        rad = round(_clamp(span * 0.58, 11.0, 20.0), 3)
        c_ring = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_rune_ring_plane",
            [cx - rad, ry, cz - rad],
            [cx + rad, ry, cz + rad],
            [cx, ry, cz],
            vfx_tex_idx,
            "y",
        )
        bones_to_attach.append(("vfx_rune_ring", [cx, ry, cz], [c_ring]))
    elif style == "daggers":
        dag_l = rig.weapon_parts.get("dagger_l") or rig.weapon_off
        dag_r = rig.weapon_parts.get("dagger_r")
        rad = round(_clamp(span * 0.52, 8.5, 16.0), 3)
        lx, ly, lz = dag_l.origin if dag_l is not None else (cx + 2.5, cy + 0.15, cz)
        rx, ry, rz = dag_r.origin if dag_r is not None else (cx - 2.5, cy - 0.15, cz)
        c_l = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_slash_arc_l_plane",
            [lx - rad, ly + 0.15, lz - rad],
            [lx + rad, ly + 0.15, lz + rad],
            [lx, ly + 0.15, lz],
            vfx_tex_idx,
            "y",
            rotation=[0.0, 0.0, 32.0],
        )
        c_r = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_slash_arc_r_plane",
            [rx - rad, ry - 0.15, rz - rad],
            [rx + rad, ry - 0.15, rz + rad],
            [rx, ry - 0.15, rz],
            vfx_tex_idx,
            "y",
            rotation=[0.0, 0.0, -32.0],
        )
        bones_to_attach.append(("vfx_slash_arc_l", [round(lx, 3), round(ly + 0.15, 3), round(lz, 3)], [c_l]))
        bones_to_attach.append(("vfx_slash_arc_r", [round(rx, 3), round(ry - 0.15, 3), round(rz, 3)], [c_r]))
    else:
        rad = round(_clamp(span * 0.60, 11.0, 22.0), 3)
        c_arc = _mk_vfx_plane_cube(
            seed_scope,
            "vfx_slash_arc_plane",
            [cx - rad, cy, cz - rad],
            [cx + rad, cy, cz + rad],
            [cx, cy, cz],
            vfx_tex_idx,
            "y",
        )
        bones_to_attach.append(("vfx_slash_arc", [cx, cy, cz], [c_arc]))

    elements = bb.setdefault("elements", [])
    outliner = bb.setdefault("outliner", [])
    is_bb5 = isinstance(bb.get("groups"), list) and len(bb["groups"]) > 0

    for bname, borigin, cubes in bones_to_attach:
        cube_uuids: List[str] = []
        for c in cubes:
            elements.append(c)
            cube_uuids.append(c["uuid"])
        b_uid = _det_uuid(f"v13_vfx_bone:{seed_scope}:{bname}")
        if is_bb5:
            bb["groups"].append(
                {
                    "uuid": b_uid,
                    "name": bname,
                    "origin": list(borigin),
                    "color": 0,
                    "export": True,
                    "isOpen": True,
                    "locked": False,
                    "visibility": True,
                    "autouv": 0,
                }
            )
            outliner.append({"uuid": b_uid, "isOpen": True, "children": cube_uuids})
        else:
            outliner.append(
                {
                    "name": bname,
                    "origin": list(borigin),
                    "color": 0,
                    "uuid": b_uid,
                    "export": True,
                    "isOpen": True,
                    "locked": False,
                    "visibility": True,
                    "autouv": 0,
                    "children": cube_uuids,
                }
            )

    return bb


def detect_weapon_style(rig: RigMap, hint: str = "") -> str:
    text = f"{hint} {rig.model_name} " + " ".join(b.name for b in rig.all_bones.values())
    low = text.lower()
    if any(k in low for k in ("katana", "odachi", "wakizashi", "tachi", "iaijutsu", "saya")):
        return "katana"
    if any(k in low for k in ("scythe", "reaper", "sickle")):
        return "scythe"
    if any(k in low for k in ("longbow", "bow", "bowstring", "arrow", "quiver", "crossbow")):
        return "longbow"
    if any(k in low for k in ("dagger", "kunai", "twin_blade", "dual_blade", "sai")):
        return "daggers"
    if any(k in low for k in ("staff", "totem", "focus", "wand", "scepter", "grimoire", "orb")):
        return "staff_totem_focus"
    if any(k in low for k in ("axe", "halberd", "glaive", "pickaxe", "pick", "hammer", "poleaxe")):
        return "axe_halberd_pick"
    return "greatsword"


def _collect_weapon_secondary_bones(
    rig: RigMap,
    excluded: Set[str],
) -> Tuple[List[BoneRef], List[BoneRef], List[BoneRef]]:
    """Collect deduplicated orbiting rings, crystal/gem cores, and dangling tassels/ribbons."""
    rings: List[BoneRef] = []
    gems: List[BoneRef] = []
    tassels: List[BoneRef] = []
    seen: Set[str] = set(excluded)

    for b in ([rig.weapon_parts.get("ring")] + list(rig.mechanical_gears) + list(rig.hover_props)):
        if b is None or b.uuid in seen or _is_vfx_name(b.name) or _is_hitbox_name(b.name):
            continue
        low = b.name.lower()
        if re.search(r"(?:ring|halo|rune|orbit|wheel|gear|astrolabe|clock)", low):
            rings.append(b)
            seen.add(b.uuid)

    for b in ([rig.weapon_parts.get("gem")] + list(rig.hover_props)):
        if b is None or b.uuid in seen or _is_vfx_name(b.name) or _is_hitbox_name(b.name):
            continue
        low = b.name.lower()
        if re.search(r"(?:gem|core|crystal|orb|focus|lantern|star|eye|flame|shard|bell)", low):
            gems.append(b)
            seen.add(b.uuid)

    for chain in list(rig.cape_chains) + list(rig.hair_chains):
        for b in chain:
            if b.uuid not in seen:
                tassels.append(b)
                seen.add(b.uuid)
    for b in rig.all_bones.values():
        if b.uuid in seen or _is_vfx_name(b.name) or _is_hitbox_name(b.name):
            continue
        if re.search(r"(?:tassel|ribbon|charm|censer|pendulum|streamer|scarf|drape|chain)", b.name.lower()):
            tassels.append(b)
            seen.add(b.uuid)

    return rings, gems, tassels


def _resolve_weapon_vfx_bones(
    rig: RigMap,
) -> Dict[str, Optional[BoneRef]]:
    """Locate attached weapon VFX bones (slash arcs, arrow/projectile, rune ring)."""
    out: Dict[str, Optional[BoneRef]] = {
        "slash": None,
        "slash_l": None,
        "slash_r": None,
        "arrow": None,
        "rune": None,
    }
    for b in rig.vfx_bones:
        low = b.name.lower()
        if "vfx_slash_arc_l" in low or ("vfx_slash" in low and b.side == "L"):
            out["slash_l"] = b
        elif "vfx_slash_arc_r" in low or ("vfx_slash" in low and b.side == "R"):
            out["slash_r"] = b
        elif "vfx_slash" in low or "slash_arc" in low:
            out["slash"] = b
        elif "vfx_arrow" in low or "vfx_projectile" in low or ("vfx" in low and ("arrow" in low or "proj" in low)):
            out["arrow"] = b
        elif "vfx_rune" in low or ("vfx" in low and ("rune" in low or "shockwave" in low)):
            out["rune"] = b
    if out["slash"] is None:
        out["slash"] = out["slash_r"] or out["slash_l"]
    return out


def _hide_all_vfx_in_idle(cb: ClipBuilder, rig: RigMap) -> None:
    """Keep every VFX bone strictly scaled to [0.001, 0.001, 0.001] across idle."""
    for vb in rig.vfx_bones:
        cb.scale(vb, 0.0, 0.001, 0.001, 0.001, "linear")
        cb.scale(vb, cb.length, 0.001, 0.001, 0.001, "linear")


def _animate_heroic_showcase_accessories(
    idle: ClipBuilder,
    rings: Sequence[BoneRef],
    gems: Sequence[BoneRef],
    tassels: Sequence[BoneRef],
    *,
    hover_amp: float = 0.75,
) -> None:
    L = idle.length
    t_mid = snap_tick(L * 0.50)
    t_q1 = snap_tick(L * 0.25)
    t_q3 = snap_tick(L * 0.75)

    for idx, rg in enumerate(rings):
        direction = -1.0 if (idx % 2 == 0) else 1.0
        tilt = 10.0 if (idx % 2 == 0) else -10.0
        idle.rot(rg, 0.0, tilt, 0.0, 0.0, "linear")
        idle.rot(rg, t_mid, -tilt, direction * 180.0, 0.0, "linear")
        idle.rot(rg, L, tilt, direction * 360.0, 0.0, "linear")

    for idx, gm in enumerate(gems):
        direction = 1.0 if (idx % 2 == 0) else -1.0
        idle.pos(gm, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        idle.pos(gm, t_mid, 0.0, round(hover_amp * 0.85, 3), 0.0, "catmullrom")
        idle.rot(gm, 0.0, 0.0, 0.0, 0.0, "linear")
        idle.rot(gm, t_mid, 0.0, direction * 180.0, 0.0, "linear")
        idle.rot(gm, L, 0.0, direction * 360.0, 0.0, "linear")

    for idx, ts in enumerate(tassels):
        phase = 0.14 * (idx % 3)
        t0 = snap_tick((0.0 + phase) % L)
        t1 = snap_tick((t_q1 + phase) % L)
        t2 = snap_tick((t_mid + phase) % L)
        t3 = snap_tick((t_q3 + phase) % L)
        sway = 7.5 + (idx % 2) * 2.0
        idle.rot(ts, t0, 4.0, 0.0, sway, "catmullrom")
        idle.rot(ts, t1, 6.5, 2.0, 0.0, "catmullrom")
        idle.rot(ts, t2, 4.0, 0.0, -sway, "catmullrom")
        idle.rot(ts, t3, 2.5, -2.0, 0.0, "catmullrom")


def _build_heroic_weapon_clips_from_rig(
    rig: RigMap,
    weapon_style: str = "auto",
    seed_offset: int = 0,
) -> List[Dict[str, Any]]:
    style = weapon_style if weapon_style in WEAPON_STYLES else detect_weapon_style(rig)
    seed_i = int(seed_offset)
    # Small dignified deterministic variation from seed_offset within strict style bounds.
    angle_steps = (0.0, 1.4, -1.4, 2.0, -2.0)
    len_steps = (0.0, 0.05, -0.05, 0.10, -0.10)
    angle_nudge = angle_steps[seed_i % len(angle_steps)]
    len_nudge = len_steps[seed_i % len(len_steps)]
    arch_tag = f"weapon_bespoke:{style}" if seed_i == 0 else f"weapon_bespoke:{style}:s{seed_i}"

    carrier = rig.first_valid(rig.root, rig.weapon_main, rig.pelvis)
    pivot = rig.weapon_main if (rig.weapon_main is not None and rig.weapon_main != carrier) else carrier
    blade = rig.weapon_parts.get("blade")
    if blade in (carrier, pivot):
        blade = None
    guard = rig.weapon_parts.get("guard")
    if guard in (carrier, pivot):
        guard = None

    excluded_ids: Set[str] = {
        b.uuid for b in (carrier, pivot, blade, guard) if b is not None
    }
    for k in ("bow_top", "bow_bot", "bow_string", "arrow", "dagger_l", "dagger_r"):
        bp = rig.weapon_parts.get(k)
        if bp is not None:
            excluded_ids.add(bp.uuid)
    rings, gems, tassels = _collect_weapon_secondary_bones(rig, excluded_ids)
    vfx = _resolve_weapon_vfx_bones(rig)
    clips: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Family B: Longbow (upright aim -> limb flex + +5.0u draw -> -18.0u arrow release)
    # ------------------------------------------------------------------
    if style == "longbow":
        bow_top = rig.weapon_parts.get("bow_top")
        bow_bot = rig.weapon_parts.get("bow_bot")
        bow_str = rig.weapon_parts.get("bow_string")
        arrow_part = rig.weapon_parts.get("arrow")
        vfx_arrow = vfx["arrow"]

        idle_len = _clamp(snap_tick(3.40 + len_nudge), 3.20, 3.80)
        idle = ClipBuilder("idle", idle_len, "loop", archetype=arch_tag)
        L = idle.length
        t_q1, t_mid, t_q3 = snap_tick(L * 0.25), snap_tick(L * 0.50), snap_tick(L * 0.75)
        cant_y = round(18.0 + angle_nudge, 2)
        if carrier is not None:
            idle.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            idle.pos(carrier, t_q1, 0.0, 1.50, -0.15, "catmullrom")
            idle.pos(carrier, t_mid, 0.0, 0.75, 0.0, "catmullrom")
            idle.pos(carrier, t_q3, 0.0, 0.0, 0.15, "catmullrom")
        if pivot is not None:
            idle.rot(pivot, 0.0, 0.0, cant_y, -4.0, "catmullrom")
            idle.rot(pivot, t_mid, 1.5, cant_y + 2.5, -5.0, "catmullrom")
        if bow_top is not None:
            idle.rot(bow_top, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            idle.rot(bow_top, t_mid, 2.0, 0.0, 0.0, "catmullrom")
        if bow_bot is not None:
            idle.rot(bow_bot, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            idle.rot(bow_bot, t_mid, -2.0, 0.0, 0.0, "catmullrom")
        _animate_heroic_showcase_accessories(idle, rings, gems, tassels, hover_amp=0.75)
        _hide_all_vfx_in_idle(idle, rig)
        clips.append(idle.build())

        # attack (1.50s): upright aim -> +5.0u draw (0.0-0.45s) -> hold (0.45-0.60s) -> -18.0u launch (0.60-0.85s) -> settle
        atk_len = _clamp(snap_tick(1.50 + len_nudge), 1.45, 1.85)
        atk = ClipBuilder("attack", atk_len, "once", archetype=arch_tag)
        if carrier is not None:
            atk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            atk.pos(carrier, 0.45, 0.0, 1.05, 1.4, "catmullrom")
            atk.hold(carrier, 0.45, 0.60, pos=(0.0, 1.05, 1.55), interp="linear", tremor_pos=(0.12, 0.08, 0.12))
            atk.pos(carrier, 0.65, 0.0, 0.45, -1.8, "linear")
            atk.pos(carrier, 1.05, 0.0, 0.85, -0.4, "catmullrom")
            atk.pos(carrier, atk_len, 0.0, 0.75, 0.0, "catmullrom")
        if pivot is not None:
            atk.rot(pivot, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.hold(pivot, 0.45, 0.60, rot=(-5.0, 0.0, 0.0), interp="linear", tremor_rot=(0.9, 0.6, 0.0))
            atk.rot(pivot, 0.65, 11.0, 0.0, 0.0, "linear")
            atk.rot(pivot, 0.90, -2.5, 0.0, 0.0, "catmullrom")
            atk.rot(pivot, atk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_top is not None:
            atk.rot(bow_top, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.hold(bow_top, 0.45, 0.60, rot=(26.0, 0.0, 0.0), interp="linear", tremor_rot=(1.2, 0.0, 0.0))
            atk.rot(bow_top, 0.65, -9.0, 0.0, 0.0, "linear")
            atk.rot(bow_top, 0.75, 5.0, 0.0, 0.0, "catmullrom")
            atk.rot(bow_top, 0.85, -2.0, 0.0, 0.0, "catmullrom")
            atk.rot(bow_top, atk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_bot is not None:
            atk.rot(bow_bot, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.hold(bow_bot, 0.45, 0.60, rot=(-26.0, 0.0, 0.0), interp="linear", tremor_rot=(-1.2, 0.0, 0.0))
            atk.rot(bow_bot, 0.65, 9.0, 0.0, 0.0, "linear")
            atk.rot(bow_bot, 0.75, -5.0, 0.0, 0.0, "catmullrom")
            atk.rot(bow_bot, 0.85, 2.0, 0.0, 0.0, "catmullrom")
            atk.rot(bow_bot, atk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_str is not None:
            atk.pos(bow_str, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.hold(bow_str, 0.45, 0.60, pos=(0.0, 0.0, 5.0), interp="linear", tremor_pos=(0.0, 0.0, 0.18))
            atk.pos(bow_str, 0.65, 0.0, 0.0, -1.4, "linear")
            atk.pos(bow_str, 0.75, 0.0, 0.0, 0.8, "linear")
            atk.pos(bow_str, 0.85, 0.0, 0.0, -0.3, "catmullrom")
            atk.pos(bow_str, atk_len, 0.0, 0.0, 0.0, "catmullrom")
        if arrow_part is not None:
            atk.pos(arrow_part, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.hold(arrow_part, 0.45, 0.60, pos=(0.0, 0.0, 5.0), interp="linear")
            atk.pos(arrow_part, 0.85, 0.0, 0.0, -18.0, "linear")
            atk.pos(arrow_part, 1.20, 0.0, 0.0, 0.0, "catmullrom")
            atk.pos(arrow_part, atk_len, 0.0, 0.0, 0.0, "catmullrom")
        if vfx_arrow is not None:
            atk.scale(vfx_arrow, 0.0, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_arrow, 0.10, 1.0, 1.0, 1.0, "linear")
            atk.scale(vfx_arrow, 0.65, 1.15, 1.15, 1.15, "linear")
            atk.scale(vfx_arrow, 0.85, 1.0, 1.0, 1.0, "linear")
            atk.scale(vfx_arrow, 0.90, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_arrow, atk_len, 0.001, 0.001, 0.001, "linear")
            atk.pos(vfx_arrow, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            atk.hold(vfx_arrow, 0.45, 0.60, pos=(0.0, 1.05, 5.0), interp="linear")
            atk.pos(vfx_arrow, 0.85, 0.0, 1.05, -18.0, "linear")
            atk.pos(vfx_arrow, 0.95, 0.0, 0.75, 0.0, "linear")
            atk.pos(vfx_arrow, atk_len, 0.0, 0.75, 0.0, "linear")
        clips.append(atk.build())

        # signature_skill (1.70s): elevated gale-piercer power shot
        sk_len = _clamp(snap_tick(1.70 + len_nudge), 1.45, 1.85)
        sk = ClipBuilder("signature_skill", sk_len, "once", archetype=arch_tag)
        if carrier is not None:
            sk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            sk.pos(carrier, 0.50, 0.0, 2.4, 2.0, "catmullrom")
            sk.hold(carrier, 0.50, 0.65, pos=(0.0, 2.5, 2.1), interp="linear", tremor_pos=(0.15, 0.12, 0.14))
            sk.pos(carrier, 0.75, 0.0, 1.6, -2.6, "linear")
            sk.pos(carrier, sk_len, 0.0, 0.75, 0.0, "catmullrom")
        if pivot is not None:
            sk.rot(pivot, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            sk.hold(pivot, 0.50, 0.65, rot=(-22.0, 0.0, 0.0), interp="linear", tremor_rot=(1.4, 0.0, 0.0))
            sk.rot(pivot, 0.75, 8.0, 0.0, 0.0, "linear")
            sk.rot(pivot, sk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_top is not None:
            sk.rot(bow_top, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            sk.hold(bow_top, 0.50, 0.65, rot=(32.0, 0.0, 0.0), interp="linear", tremor_rot=(1.5, 0.0, 0.0))
            sk.rot(bow_top, 0.75, -12.0, 0.0, 0.0, "linear")
            sk.rot(bow_top, 0.90, 6.0, 0.0, 0.0, "catmullrom")
            sk.rot(bow_top, sk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_bot is not None:
            sk.rot(bow_bot, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            sk.hold(bow_bot, 0.50, 0.65, rot=(-32.0, 0.0, 0.0), interp="linear", tremor_rot=(-1.5, 0.0, 0.0))
            sk.rot(bow_bot, 0.75, 12.0, 0.0, 0.0, "linear")
            sk.rot(bow_bot, 0.90, -6.0, 0.0, 0.0, "catmullrom")
            sk.rot(bow_bot, sk_len, 0.0, 0.0, 0.0, "catmullrom")
        if bow_str is not None:
            sk.pos(bow_str, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            sk.hold(bow_str, 0.50, 0.65, pos=(0.0, 0.0, 5.6), interp="linear", tremor_pos=(0.0, 0.0, 0.2))
            sk.pos(bow_str, 0.75, 0.0, 0.0, -1.8, "linear")
            sk.pos(bow_str, 0.90, 0.0, 0.0, 0.9, "catmullrom")
            sk.pos(bow_str, sk_len, 0.0, 0.0, 0.0, "catmullrom")
        if vfx_arrow is not None:
            sk.scale(vfx_arrow, 0.0, 0.001, 0.001, 0.001, "linear")
            sk.scale(vfx_arrow, 0.15, 1.0, 1.0, 1.0, "linear")
            sk.scale(vfx_arrow, 0.70, 1.25, 1.25, 1.25, "linear")
            sk.scale(vfx_arrow, 0.90, 1.0, 1.0, 1.0, "linear")
            sk.scale(vfx_arrow, 0.95, 0.001, 0.001, 0.001, "linear")
            sk.scale(vfx_arrow, sk_len, 0.001, 0.001, 0.001, "linear")
            sk.pos(vfx_arrow, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            sk.hold(vfx_arrow, 0.50, 0.65, pos=(0.0, 2.5, 5.6), interp="linear")
            sk.pos(vfx_arrow, 0.90, 0.0, 5.5, -20.0, "linear")
            sk.pos(vfx_arrow, 1.00, 0.0, 0.75, 0.0, "linear")
            sk.pos(vfx_arrow, sk_len, 0.0, 0.75, 0.0, "linear")
        clips.append(sk.build())
        return clips

    # ------------------------------------------------------------------
    # Family C: Twin Daggers (poised V-guard + alternating X-cross slashes with twin arcs)
    # ------------------------------------------------------------------
    if style == "daggers":
        dag_l = rig.weapon_parts.get("dagger_l") or rig.weapon_off or blade
        dag_r = rig.weapon_parts.get("dagger_r") or (pivot if pivot != dag_l else None)
        vfx_l = vfx["slash_l"] or vfx["slash"]
        vfx_r = vfx["slash_r"] or (vfx["slash"] if vfx["slash"] != vfx_l else None)

        idle_len = _clamp(snap_tick(3.25 + len_nudge), 3.20, 3.80)
        idle = ClipBuilder("idle", idle_len, "loop", archetype=arch_tag)
        L = idle.length
        t_q1, t_mid, t_q3 = snap_tick(L * 0.25), snap_tick(L * 0.50), snap_tick(L * 0.75)
        guard_z = round(20.0 + angle_nudge, 2)
        if carrier is not None:
            idle.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            idle.pos(carrier, t_q1, 0.0, 1.50, -0.15, "catmullrom")
            idle.pos(carrier, t_mid, 0.0, 0.75, 0.0, "catmullrom")
            idle.pos(carrier, t_q3, 0.0, 0.0, 0.15, "catmullrom")
        if dag_l is not None:
            idle.pos(dag_l, 0.0, 0.35, 0.0, 0.0, "catmullrom")
            idle.pos(dag_l, t_mid, 0.55, 0.35, -0.15, "catmullrom")
            idle.rot(dag_l, 0.0, -4.0, 12.0, guard_z, "catmullrom")
            idle.rot(dag_l, t_mid, -2.0, 15.0, guard_z + 2.0, "catmullrom")
        if dag_r is not None and dag_r != dag_l:
            idle.pos(dag_r, 0.0, -0.35, 0.0, 0.0, "catmullrom")
            idle.pos(dag_r, t_mid, -0.55, 0.35, -0.15, "catmullrom")
            idle.rot(dag_r, 0.0, -4.0, -12.0, -guard_z, "catmullrom")
            idle.rot(dag_r, t_mid, -2.0, -15.0, -(guard_z + 2.0), "catmullrom")
        _animate_heroic_showcase_accessories(idle, rings, gems, tassels, hover_amp=0.75)
        _hide_all_vfx_in_idle(idle, rig)
        clips.append(idle.build())

        # attack (1.50s): alternating right-then-left X-cross slashes with twin crescent trails
        atk_len = _clamp(snap_tick(1.50 + len_nudge), 1.45, 1.85)
        atk = ClipBuilder("attack", atk_len, "once", archetype=arch_tag)
        if carrier is not None:
            atk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            atk.pos(carrier, 0.30, -0.5, 0.3, 1.8, "catmullrom")
            atk.hold(carrier, 0.45, 0.55, pos=(0.4, 0.6, -3.4), interp="linear", tremor_pos=(0.15, 0.1, -0.15))
            atk.hold(carrier, 0.85, 0.95, pos=(-0.4, 0.5, -4.2), interp="linear", tremor_pos=(-0.15, 0.1, -0.15))
            atk.pos(carrier, atk_len, 0.0, 0.75, 0.0, "catmullrom")
        if dag_r is not None:
            atk.pos(dag_r, 0.0, -0.35, 0.0, 0.0, "catmullrom")
            atk.pos(dag_r, 0.30, -1.4, 1.4, 2.0, "catmullrom")
            atk.hold(dag_r, 0.45, 0.55, pos=(1.2, -1.1, -4.2), interp="linear")
            atk.pos(dag_r, 1.00, -0.6, 0.2, -1.0, "catmullrom")
            atk.pos(dag_r, atk_len, -0.35, 0.0, 0.0, "catmullrom")
            atk.rot(dag_r, 0.0, -4.0, -12.0, -guard_z, "catmullrom")
            atk.rot(dag_r, 0.30, -54.0, -40.0, 32.0, "catmullrom")
            atk.hold(dag_r, 0.45, 0.55, rot=(46.0, 52.0, -44.0), interp="linear", tremor_rot=(2.0, -2.0, 0.0))
            atk.rot(dag_r, 1.05, 8.0, -18.0, -24.0, "catmullrom")
            atk.rot(dag_r, atk_len, -4.0, -12.0, -guard_z, "catmullrom")
        if dag_l is not None and dag_l != dag_r:
            atk.pos(dag_l, 0.0, 0.35, 0.0, 0.0, "catmullrom")
            atk.pos(dag_l, 0.65, 1.4, 1.4, 1.8, "catmullrom")
            atk.hold(dag_l, 0.85, 0.95, pos=(-1.2, -1.1, -4.4), interp="linear")
            atk.pos(dag_l, 1.20, 0.5, 0.2, -0.8, "catmullrom")
            atk.pos(dag_l, atk_len, 0.35, 0.0, 0.0, "catmullrom")
            atk.rot(dag_l, 0.0, -4.0, 12.0, guard_z, "catmullrom")
            atk.rot(dag_l, 0.65, -54.0, 40.0, -32.0, "catmullrom")
            atk.hold(dag_l, 0.85, 0.95, rot=(46.0, -52.0, 44.0), interp="linear", tremor_rot=(2.0, 2.0, 0.0))
            atk.rot(dag_l, 1.25, 8.0, 18.0, 24.0, "catmullrom")
            atk.rot(dag_l, atk_len, -4.0, 12.0, guard_z, "catmullrom")
        if vfx_r is not None:
            atk.scale(vfx_r, 0.0, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_r, 0.30, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_r, 0.35, 1.15, 1.15, 1.15, "linear")
            atk.scale(vfx_r, 0.50, 1.0, 1.0, 1.0, "linear")
            atk.scale(vfx_r, 0.65, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_r, atk_len, 0.001, 0.001, 0.001, "linear")
            atk.rot(vfx_r, 0.30, 12.0, -55.0, -28.0, "linear")
            atk.rot(vfx_r, 0.45, 12.0, 48.0, -28.0, "linear")
            atk.rot(vfx_r, 0.65, 12.0, 72.0, -28.0, "catmullrom")
            atk.pos(vfx_r, 0.30, 0.0, 0.75, 0.0, "linear")
            atk.pos(vfx_r, 0.50, 0.0, 0.5, -2.6, "linear")
            atk.pos(vfx_r, atk_len, 0.0, 0.75, 0.0, "linear")
        if vfx_l is not None and vfx_l != vfx_r:
            atk.scale(vfx_l, 0.0, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_l, 0.70, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_l, 0.75, 1.15, 1.15, 1.15, "linear")
            atk.scale(vfx_l, 0.90, 1.0, 1.0, 1.0, "linear")
            atk.scale(vfx_l, 1.05, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_l, atk_len, 0.001, 0.001, 0.001, "linear")
            atk.rot(vfx_l, 0.70, 12.0, 55.0, 28.0, "linear")
            atk.rot(vfx_l, 0.85, 12.0, -48.0, 28.0, "linear")
            atk.rot(vfx_l, 1.05, 12.0, -72.0, 28.0, "catmullrom")
            atk.pos(vfx_l, 0.70, 0.0, 0.75, 0.0, "linear")
            atk.pos(vfx_l, 0.90, 0.0, 0.5, -3.0, "linear")
            atk.pos(vfx_l, atk_len, 0.0, 0.75, 0.0, "linear")
        clips.append(atk.build())

        # signature_skill (1.75s): synchronized twin X-scissor execution
        sk_len = _clamp(snap_tick(1.75 + len_nudge), 1.45, 1.85)
        sk = ClipBuilder("signature_skill", sk_len, "once", archetype=arch_tag)
        if carrier is not None:
            sk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            sk.pos(carrier, 0.40, 0.0, 0.2, 2.4, "catmullrom")
            sk.hold(carrier, 0.55, 0.70, pos=(0.0, 0.6, -5.2), interp="linear", tremor_pos=(0.2, 0.15, -0.25))
            sk.pos(carrier, 1.15, 0.0, 0.9, -1.6, "catmullrom")
            sk.pos(carrier, sk_len, 0.0, 0.75, 0.0, "catmullrom")
        for sgn, dag in ((-1.0, dag_r), (1.0, dag_l)):
            if dag is None:
                continue
            sk.pos(dag, 0.0, sgn * 0.35, 0.0, 0.0, "catmullrom")
            sk.pos(dag, 0.40, sgn * 2.2, 1.4, 1.8, "catmullrom")
            sk.hold(dag, 0.55, 0.70, pos=(-sgn * 1.4, -1.2, -3.4), interp="linear")
            sk.pos(dag, sk_len, sgn * 0.35, 0.0, 0.0, "catmullrom")
            sk.rot(dag, 0.0, -4.0, sgn * 12.0, sgn * guard_z, "catmullrom")
            sk.rot(dag, 0.40, -60.0, sgn * 52.0, -sgn * 38.0, "catmullrom")
            sk.hold(dag, 0.55, 0.70, rot=(52.0, -sgn * 62.0, sgn * 48.0), interp="linear", tremor_rot=(2.4, sgn * 2.0, 0.0))
            sk.rot(dag, 1.15, 10.0, sgn * 16.0, sgn * 26.0, "catmullrom")
            sk.rot(dag, sk_len, -4.0, sgn * 12.0, sgn * guard_z, "catmullrom")
        for sgn, vb in ((-1.0, vfx_r), (1.0, vfx_l)):
            if vb is None:
                continue
            sk.scale(vb, 0.0, 0.001, 0.001, 0.001, "linear")
            sk.scale(vb, 0.40, 0.001, 0.001, 0.001, "linear")
            sk.scale(vb, 0.45, 1.20, 1.20, 1.20, "linear")
            sk.scale(vb, 0.65, 1.0, 1.0, 1.0, "linear")
            sk.scale(vb, 0.85, 0.001, 0.001, 0.001, "linear")
            sk.scale(vb, sk_len, 0.001, 0.001, 0.001, "linear")
            sk.rot(vb, 0.40, 10.0, sgn * 60.0, sgn * 32.0, "linear")
            sk.rot(vb, 0.55, 10.0, -sgn * 56.0, sgn * 32.0, "linear")
            sk.rot(vb, 0.85, 10.0, -sgn * 76.0, sgn * 32.0, "catmullrom")
            sk.pos(vb, 0.40, 0.0, 0.6, 0.0, "linear")
            sk.pos(vb, 0.60, 0.0, 0.5, -3.4, "linear")
            sk.pos(vb, sk_len, 0.0, 0.75, 0.0, "linear")
        clips.append(sk.build())
        return clips

    # ------------------------------------------------------------------
    # Family D: Staff / Totem / Focus (upright levitation -> orbital spin + +3.0u rise -> -2.5u ground-slam -> rune ring)
    # ------------------------------------------------------------------
    if style == "staff_totem_focus":
        vfx_rune = vfx["rune"] or vfx["slash"]
        idle_len = _clamp(snap_tick(3.75 + len_nudge), 3.20, 3.80)
        idle = ClipBuilder("idle", idle_len, "loop", archetype=arch_tag)
        L = idle.length
        t_q1, t_mid, t_q3 = snap_tick(L * 0.25), snap_tick(L * 0.50), snap_tick(L * 0.75)
        pose_z = round(-18.0 + angle_nudge, 2)
        if carrier is not None:
            idle.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            idle.pos(carrier, t_q1, 0.0, 1.50, 0.0, "catmullrom")
            idle.pos(carrier, t_mid, 0.0, 0.75, -0.15, "catmullrom")
            idle.pos(carrier, t_q3, 0.0, 0.0, 0.0, "catmullrom")
        if pivot is not None:
            idle.rot(pivot, 0.0, 2.0, 0.0, pose_z, "catmullrom")
            idle.rot(pivot, t_mid, -2.0, 6.0, pose_z - 1.5, "catmullrom")
        _animate_heroic_showcase_accessories(idle, rings, gems, tassels, hover_amp=0.75)
        _hide_all_vfx_in_idle(idle, rig)
        clips.append(idle.build())

        # attack (1.65s): orbital charge + +3.0u rise -> -2.5u vertical ground-slam -> vfx_rune_ring 0 -> 1.3 -> 0
        atk_len = _clamp(snap_tick(1.65 + len_nudge), 1.45, 1.85)
        atk = ClipBuilder("attack", atk_len, "once", archetype=arch_tag)
        if carrier is not None:
            atk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            atk.pos(carrier, 0.45, 0.0, 3.75, 0.8, "catmullrom")
            atk.hold(carrier, 0.60, 0.70, pos=(0.0, -2.5, -1.6), interp="linear", tremor_pos=(0.18, -0.20, -0.15))
            atk.pos(carrier, 1.15, 0.0, 0.3, -0.5, "catmullrom")
            atk.pos(carrier, atk_len, 0.0, 0.75, 0.0, "catmullrom")
        if pivot is not None:
            atk.rot(pivot, 0.0, 2.0, 0.0, pose_z, "catmullrom")
            atk.rot(pivot, 0.45, -10.0, -14.0, -6.0, "catmullrom")
            atk.hold(pivot, 0.60, 0.70, rot=(8.0, 8.0, 0.0), interp="linear", tremor_rot=(1.8, -1.2, 1.0))
            atk.rot(pivot, 1.15, 4.0, 4.0, pose_z * 0.6, "catmullrom")
            atk.rot(pivot, atk_len, 2.0, 0.0, pose_z, "catmullrom")
        for idx, rg in enumerate(rings):
            d = 1.0 if idx % 2 == 0 else -1.0
            atk.rot(rg, 0.0, 10.0, 0.0, 0.0, "linear")
            atk.rot(rg, 0.45, 0.0, d * 240.0, 0.0, "linear")
            atk.rot(rg, 0.70, 0.0, d * 360.0, 0.0, "linear")
            atk.rot(rg, atk_len, 10.0, d * 540.0, 0.0, "catmullrom")
        for idx, gm in enumerate(gems):
            atk.pos(gm, 0.0, 0.0, 0.0, 0.0, "catmullrom")
            atk.pos(gm, 0.45, 0.0, 1.4, 0.0, "catmullrom")
            atk.hold(gm, 0.60, 0.70, pos=(0.0, -0.4, 0.0), interp="linear")
            atk.pos(gm, atk_len, 0.0, 0.0, 0.0, "catmullrom")
            atk.scale(gm, 0.0, 1.0, 1.0, 1.0, "catmullrom")
            atk.hold(gm, 0.60, 0.70, scale=(1.26, 1.26, 1.26), interp="linear")
            atk.scale(gm, atk_len, 1.0, 1.0, 1.0, "catmullrom")
        if vfx_rune is not None:
            atk.scale(vfx_rune, 0.0, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_rune, 0.55, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_rune, 0.60, 0.70, 1.0, 0.70, "linear")
            atk.scale(vfx_rune, 0.75, 1.30, 1.0, 1.30, "catmullrom")
            atk.scale(vfx_rune, 0.95, 1.12, 1.0, 1.12, "catmullrom")
            atk.scale(vfx_rune, 1.15, 0.001, 0.001, 0.001, "linear")
            atk.scale(vfx_rune, atk_len, 0.001, 0.001, 0.001, "linear")
            atk.rot(vfx_rune, 0.55, 0.0, 0.0, 0.0, "linear")
            atk.rot(vfx_rune, 0.85, 0.0, 90.0, 0.0, "linear")
            atk.rot(vfx_rune, 1.15, 0.0, 150.0, 0.0, "linear")
        clips.append(atk.build())

        # signature_skill (1.85s): sovereign arcane nova double-pulse convergence
        sk_len = _clamp(snap_tick(1.85 + len_nudge), 1.45, 1.85)
        sk = ClipBuilder("signature_skill", sk_len, "once", archetype=arch_tag)
        if carrier is not None:
            sk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
            sk.pos(carrier, 0.50, 0.0, 4.35, 1.2, "catmullrom")
            sk.hold(carrier, 0.65, 0.80, pos=(0.0, -2.6, -2.2), interp="linear", tremor_pos=(0.22, -0.22, -0.18))
            sk.pos(carrier, 1.30, 0.0, 0.4, -0.6, "catmullrom")
            sk.pos(carrier, sk_len, 0.0, 0.75, 0.0, "catmullrom")
        if pivot is not None:
            sk.rot(pivot, 0.0, 2.0, 0.0, pose_z, "catmullrom")
            sk.rot(pivot, 0.50, -16.0, -24.0, 0.0, "catmullrom")
            sk.hold(pivot, 0.65, 0.80, rot=(14.0, 12.0, 0.0), interp="linear", tremor_rot=(2.0, -1.6, 1.2))
            sk.rot(pivot, 1.35, 4.0, 6.0, pose_z * 0.7, "catmullrom")
            sk.rot(pivot, sk_len, 2.0, 0.0, pose_z, "catmullrom")
        for idx, rg in enumerate(rings):
            d = 1.0 if idx % 2 == 0 else -1.0
            sk.rot(rg, 0.0, 10.0, 0.0, 0.0, "linear")
            sk.rot(rg, 0.50, 0.0, d * 360.0, 0.0, "linear")
            sk.rot(rg, 0.80, 0.0, d * 540.0, 0.0, "linear")
            sk.rot(rg, sk_len, 10.0, d * 720.0, 0.0, "catmullrom")
        if vfx_rune is not None:
            sk.scale(vfx_rune, 0.0, 0.001, 0.001, 0.001, "linear")
            sk.scale(vfx_rune, 0.60, 0.001, 0.001, 0.001, "linear")
            sk.scale(vfx_rune, 0.65, 0.85, 1.0, 0.85, "linear")
            sk.scale(vfx_rune, 0.85, 1.40, 1.0, 1.40, "catmullrom")
            sk.scale(vfx_rune, 1.05, 1.15, 1.0, 1.15, "catmullrom")
            sk.scale(vfx_rune, 1.30, 0.001, 0.001, 0.001, "linear")
            sk.scale(vfx_rune, sk_len, 0.001, 0.001, 0.001, "linear")
            sk.rot(vfx_rune, 0.60, 0.0, 0.0, 0.0, "linear")
            sk.rot(vfx_rune, 0.95, 0.0, 120.0, 0.0, "linear")
            sk.rot(vfx_rune, 1.30, 0.0, 210.0, 0.0, "linear")
        clips.append(sk.build())
        return clips

    # ------------------------------------------------------------------
    # Family A: Blades (greatsword, katana, scythe, axe_halberd_pick)
    # ------------------------------------------------------------------
    blade_specs: Dict[str, Dict[str, Any]] = {
        "greatsword": {
            "idle_len": 3.50,
            "guard_rot": (2.0, 6.0, -20.0),
            "atk_len": 1.65,
            "antic_pos": (1.6, 1.9, 2.6),
            "strike_pos": (-1.4, -1.6, -4.6),
            "antic_rot": (-78.0, -22.0, -20.0),
            "strike_rot": (62.0, 28.0, -44.0),
            "vfx_rot_start": (28.0, -68.0, -26.0),
            "vfx_rot_end": (28.0, 68.0, -26.0),
            "sk_len": 1.80,
            "sk_antic_pos": (-1.6, -1.2, 2.8),
            "sk_strike_pos": (1.6, 2.2, -5.2),
            "sk_antic_rot": (66.0, -34.0, 24.0),
            "sk_strike_rot": (-74.0, 42.0, -36.0),
            "sk_vfx_rot_start": (-24.0, -76.0, 28.0),
            "sk_vfx_rot_end": (-24.0, 74.0, 28.0),
        },
        "katana": {
            "idle_len": 3.30,
            "guard_rot": (4.0, -8.0, -19.0),
            "atk_len": 1.45,
            "antic_pos": (2.0, -0.5, 2.4),
            "strike_pos": (-2.2, 0.4, -5.2),
            "antic_rot": (10.0, -68.0, -74.0),
            "strike_rot": (-14.0, 76.0, -82.0),
            "vfx_rot_start": (6.0, -78.0, -10.0),
            "vfx_rot_end": (6.0, 72.0, -10.0),
            "sk_len": 1.60,
            "sk_antic_pos": (2.2, -1.0, 2.8),
            "sk_strike_pos": (-2.4, 0.8, -5.8),
            "sk_antic_rot": (16.0, -76.0, -64.0),
            "sk_strike_rot": (-22.0, 82.0, -78.0),
            "sk_vfx_rot_start": (14.0, -82.0, -18.0),
            "sk_vfx_rot_end": (14.0, 78.0, -18.0),
        },
        "scythe": {
            "idle_len": 3.60,
            "guard_rot": (0.0, 10.0, -21.0),
            "atk_len": 1.70,
            "antic_pos": (2.2, 1.4, 2.8),
            "strike_pos": (-2.4, -1.2, -4.8),
            "antic_rot": (-18.0, -72.0, -24.0),
            "strike_rot": (16.0, 74.0, 22.0),
            "vfx_rot_start": (14.0, -80.0, 18.0),
            "vfx_rot_end": (14.0, 74.0, 18.0),
            "sk_len": 1.85,
            "sk_antic_pos": (2.6, 0.8, 3.0),
            "sk_strike_pos": (-2.8, -0.8, -5.4),
            "sk_antic_rot": (-16.0, -78.0, -32.0),
            "sk_strike_rot": (18.0, 80.0, 28.0),
            "sk_vfx_rot_start": (8.0, -88.0, 12.0),
            "sk_vfx_rot_end": (8.0, 84.0, 12.0),
        },
        "axe_halberd_pick": {
            "idle_len": 3.55,
            "guard_rot": (3.0, -6.0, -18.5),
            "atk_len": 1.60,
            "antic_pos": (1.0, 2.2, 2.8),
            "strike_pos": (-1.2, -2.0, -4.4),
            "antic_rot": (-86.0, -16.0, -18.0),
            "strike_rot": (58.0, 24.0, -34.0),
            "vfx_rot_start": (34.0, -64.0, -22.0),
            "vfx_rot_end": (34.0, 64.0, -22.0),
            "sk_len": 1.75,
            "sk_antic_pos": (2.4, 0.6, 2.8),
            "sk_strike_pos": (-2.6, -0.4, -5.0),
            "sk_antic_rot": (12.0, -74.0, -68.0),
            "sk_strike_rot": (-12.0, 78.0, -74.0),
            "sk_vfx_rot_start": (10.0, -76.0, -14.0),
            "sk_vfx_rot_end": (10.0, 74.0, -14.0),
        },
    }
    sp = blade_specs[style]
    g_rot = (sp["guard_rot"][0], sp["guard_rot"][1], round(sp["guard_rot"][2] + angle_nudge, 2))
    vfx_arc = vfx["slash"]

    # 1. idle (3.30s - 3.60s): dignified upright heroic diagonal showcase presentation
    idle_len = _clamp(snap_tick(sp["idle_len"] + len_nudge), 3.20, 3.80)
    idle = ClipBuilder("idle", idle_len, "loop", archetype=arch_tag)
    L = idle.length
    t_q1, t_mid, t_q3 = snap_tick(L * 0.25), snap_tick(L * 0.50), snap_tick(L * 0.75)
    if carrier is not None:
        idle.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
        idle.pos(carrier, t_q1, 0.0, 1.50, -0.15, "catmullrom")
        idle.pos(carrier, t_mid, 0.0, 0.75, 0.0, "catmullrom")
        idle.pos(carrier, t_q3, 0.0, 0.0, 0.15, "catmullrom")
    if pivot is not None:
        idle.rot(pivot, 0.0, g_rot[0], g_rot[1], g_rot[2], "catmullrom")
        idle.rot(pivot, t_mid, g_rot[0] - 1.5, g_rot[1] + 3.0, g_rot[2] - 1.2, "catmullrom")
    if blade is not None:
        idle.rot(blade, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        idle.rot(blade, t_mid, -1.5, 0.0, 0.0, "catmullrom")
    _animate_heroic_showcase_accessories(idle, rings, gems, tassels, hover_amp=0.75)
    _hide_all_vfx_in_idle(idle, rig)
    clips.append(idle.build())

    # 2. attack (1.45s - 1.70s): grip-pivot draw-back (0.0-0.35s) -> 120-160 deg arc cut (0.35-0.55s)
    #    synced with vfx_slash_arc sweep -> 0.10s hitstop (0.55-0.65s) -> heroic flourish return
    atk_len = _clamp(snap_tick(sp["atk_len"] + len_nudge), 1.45, 1.85)
    atk = ClipBuilder("attack", atk_len, "once", archetype=arch_tag)
    ta, ts, th = 0.35, 0.55, 0.65
    t_follow = 0.90
    t_flourish = snap_tick(min(atk_len - 0.20, 1.15))
    if carrier is not None:
        atk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
        atk.pos(carrier, ta, *sp["antic_pos"], interp="catmullrom")
        atk.hold(carrier, ts, th, pos=sp["strike_pos"], interp="linear", tremor_pos=(0.20, -0.18, -0.20))
        atk.pos(carrier, t_follow, sp["strike_pos"][0] * 0.45, sp["strike_pos"][1] * 0.35, sp["strike_pos"][2] * 0.40, "catmullrom")
        atk.pos(carrier, t_flourish, 0.0, 1.25, -0.5, "catmullrom")
        atk.pos(carrier, atk_len, 0.0, 0.75, 0.0, "catmullrom")
    if pivot is not None:
        atk.rot(pivot, 0.0, *g_rot, interp="catmullrom")
        atk.rot(pivot, ta, *sp["antic_rot"], interp="catmullrom")
        atk.hold(pivot, ts, th, rot=sp["strike_rot"], interp="linear", tremor_rot=(2.0, -1.8, 1.6))
        atk.rot(
            pivot,
            t_follow,
            sp["strike_rot"][0] * 1.08,
            sp["strike_rot"][1] * 1.06,
            sp["strike_rot"][2] * 1.05,
            "catmullrom",
        )
        atk.rot(pivot, t_flourish, g_rot[0] - 12.0, g_rot[1] + 10.0, g_rot[2] + 6.0, "catmullrom")
        atk.rot(pivot, atk_len, *g_rot, interp="catmullrom")
    if blade is not None:
        atk.rot(blade, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        atk.rot(blade, 0.40, -12.0, 0.0, 0.0, "catmullrom")
        atk.hold(blade, ts, th, rot=(14.0, 0.0, 0.0), interp="linear", tremor_rot=(2.2, 0.0, 0.0))
        atk.rot(blade, t_follow, 8.0, 0.0, 0.0, "catmullrom")
        atk.rot(blade, atk_len, 0.0, 0.0, 0.0, "catmullrom")
    if guard is not None:
        atk.rot(guard, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        atk.hold(guard, ts, th, rot=(0.0, 0.0, 10.0), interp="linear")
        atk.rot(guard, atk_len, 0.0, 0.0, 0.0, "catmullrom")
    for gm in gems:
        atk.scale(gm, 0.0, 1.0, 1.0, 1.0, "catmullrom")
        atk.hold(gm, ts, th, scale=(1.24, 1.24, 1.24), interp="linear")
        atk.scale(gm, atk_len, 1.0, 1.0, 1.0, "catmullrom")
    for rg in rings:
        atk.rot(rg, 0.0, 10.0, 0.0, 0.0, "linear")
        atk.rot(rg, th, 0.0, 240.0, 0.0, "linear")
        atk.rot(rg, atk_len, 10.0, 360.0, 0.0, "catmullrom")
    if vfx_arc is not None:
        atk.scale(vfx_arc, 0.0, 0.001, 0.001, 0.001, "linear")
        atk.scale(vfx_arc, ta, 0.001, 0.001, 0.001, "linear")
        atk.scale(vfx_arc, 0.40, 1.15, 1.15, 1.15, "linear")
        atk.scale(vfx_arc, ts, 1.0, 1.0, 1.0, "linear")
        atk.scale(vfx_arc, 0.85, 0.001, 0.001, 0.001, "linear")
        atk.scale(vfx_arc, atk_len, 0.001, 0.001, 0.001, "linear")
        atk.rot(vfx_arc, ta, *sp["vfx_rot_start"], interp="linear")
        atk.rot(vfx_arc, ts, *sp["vfx_rot_end"], interp="linear")
        atk.rot(vfx_arc, 0.85, sp["vfx_rot_end"][0], sp["vfx_rot_end"][1] + 18.0, sp["vfx_rot_end"][2], "catmullrom")
        atk.pos(vfx_arc, ta, 0.0, 0.75, 0.0, "linear")
        atk.pos(vfx_arc, ts, 0.0, 0.4, -2.2, "linear")
        atk.pos(vfx_arc, atk_len, 0.0, 0.75, 0.0, "linear")
    clips.append(atk.build())

    # 3. signature_skill (1.60s - 1.85s): committed heroic finisher + energized vfx_slash_arc flare
    sk_len = _clamp(snap_tick(sp["sk_len"] + len_nudge), 1.45, 1.85)
    sk = ClipBuilder("signature_skill", sk_len, "once", archetype=arch_tag)
    s_ta, s_ts, s_th = 0.40, 0.60, 0.70
    s_follow = 1.00
    s_flourish = snap_tick(min(sk_len - 0.25, 1.30))
    if carrier is not None:
        sk.pos(carrier, 0.0, 0.0, 0.75, 0.0, "catmullrom")
        sk.pos(carrier, s_ta, *sp["sk_antic_pos"], interp="catmullrom")
        sk.hold(carrier, s_ts, s_th, pos=sp["sk_strike_pos"], interp="linear", tremor_pos=(0.24, -0.20, -0.22))
        sk.pos(carrier, s_follow, sp["sk_strike_pos"][0] * 0.40, sp["sk_strike_pos"][1] * 0.40, sp["sk_strike_pos"][2] * 0.40, "catmullrom")
        sk.pos(carrier, s_flourish, 0.0, 1.35, -0.4, "catmullrom")
        sk.pos(carrier, sk_len, 0.0, 0.75, 0.0, "catmullrom")
    if pivot is not None:
        sk.rot(pivot, 0.0, *g_rot, interp="catmullrom")
        sk.rot(pivot, s_ta, *sp["sk_antic_rot"], interp="catmullrom")
        sk.hold(pivot, s_ts, s_th, rot=sp["sk_strike_rot"], interp="linear", tremor_rot=(2.2, -2.0, 1.8))
        sk.rot(
            pivot,
            s_follow,
            sp["sk_strike_rot"][0] * 1.08,
            sp["sk_strike_rot"][1] * 1.06,
            sp["sk_strike_rot"][2] * 1.05,
            "catmullrom",
        )
        sk.rot(pivot, s_flourish, g_rot[0] - 14.0, g_rot[1] - 12.0, g_rot[2] - 8.0, "catmullrom")
        sk.rot(pivot, sk_len, *g_rot, interp="catmullrom")
    if blade is not None:
        sk.rot(blade, 0.0, 0.0, 0.0, 0.0, "catmullrom")
        sk.rot(blade, 0.45, -16.0, 0.0, 0.0, "catmullrom")
        sk.hold(blade, s_ts, s_th, rot=(18.0, 0.0, 0.0), interp="linear", tremor_rot=(2.6, 0.0, 0.0))
        sk.rot(blade, sk_len, 0.0, 0.0, 0.0, "catmullrom")
    if vfx_arc is not None:
        sk.scale(vfx_arc, 0.0, 0.001, 0.001, 0.001, "linear")
        sk.scale(vfx_arc, s_ta, 0.001, 0.001, 0.001, "linear")
        sk.scale(vfx_arc, 0.45, 1.25, 1.25, 1.25, "linear")
        sk.scale(vfx_arc, s_ts, 1.05, 1.05, 1.05, "linear")
        sk.scale(vfx_arc, 0.90, 0.001, 0.001, 0.001, "linear")
        sk.scale(vfx_arc, sk_len, 0.001, 0.001, 0.001, "linear")
        sk.rot(vfx_arc, s_ta, *sp["sk_vfx_rot_start"], interp="linear")
        sk.rot(vfx_arc, s_ts, *sp["sk_vfx_rot_end"], interp="linear")
        sk.rot(vfx_arc, 0.90, sp["sk_vfx_rot_end"][0], sp["sk_vfx_rot_end"][1] + 22.0, sp["sk_vfx_rot_end"][2], "catmullrom")
        sk.pos(vfx_arc, s_ta, 0.0, 0.75, 0.0, "linear")
        sk.pos(vfx_arc, s_ts, 0.0, 0.6, -2.8, "linear")
        sk.pos(vfx_arc, sk_len, 0.0, 0.75, 0.0, "linear")
    clips.append(sk.build())

    return clips


def build_v13_heroic_weapon_clips(
    bb: Mapping[str, Any],
    weapon_style: str = "auto",
    seed_offset: int = 0,
) -> List[Dict[str, Any]]:
    """Build Wave v13.0 heroic showcase idle and VFX-synced attack/skill clips for a weapon .bbmodel."""
    rig = map_rig_bones(bb)
    return _build_heroic_weapon_clips_from_rig(rig, weapon_style=weapon_style, seed_offset=seed_offset)


def _gen_weapon_bespoke(rig: RigMap, weapon_style: str = "auto") -> List[Dict[str, Any]]:
    return _build_heroic_weapon_clips_from_rig(rig, weapon_style=weapon_style, seed_offset=0)


# --- Archetype 14: scene_prop_catapult ---


def _gen_scene_prop_catapult(rig: RigMap) -> List[Dict[str, Any]]:
    clips: List[Dict[str, Any]] = []
    chassis = rig.prop_parts.get("chassis") or rig.root or rig.pelvis
    arm = rig.prop_parts.get("catapult_arm")
    cup = rig.prop_parts.get("sling_cup")
    winch = rig.prop_parts.get("winch")
    proj = rig.prop_parts.get("projectile")
    halo_in = rig.prop_parts.get("halo_inner")
    halo_out = rig.prop_parts.get("halo_outer")
    core = rig.prop_parts.get("core")

    # 1. idle (3.8s): living workshop / sanctuary multi-prop motion
    idle = ClipBuilder("idle", 3.8, "loop", archetype="scene_prop_catapult")
    if chassis is not None:
        idle.pos(chassis, 0.0, 0.0, 0.0, 0.0)
        idle.pos(chassis, 1.9, 0.0, 0.25, 0.0)
    if arm is not None:
        idle.rot(arm, 0.0, -12.0, 0.0, 0.0)
        idle.rot(arm, 1.9, -15.0, 0.0, 0.0)
    if cup is not None:
        idle.rot(cup, 0.0, 6.0, 0.0, 0.0)
        idle.rot(cup, 2.05, 11.0, 0.0, 0.0)
    if halo_in is not None:
        idle.rot(halo_in, 0.0, 0.0, 0.0, 0.0, "linear")
        idle.rot(halo_in, 1.9, 12.0, 180.0, 0.0, "linear")
        idle.rot(halo_in, 3.8, 0.0, 360.0, 0.0, "linear")
    if halo_out is not None:
        idle.rot(halo_out, 0.0, 0.0, 0.0, 0.0, "linear")
        idle.rot(halo_out, 1.9, -10.0, -180.0, 0.0, "linear")
        idle.rot(halo_out, 3.8, 0.0, -360.0, 0.0, "linear")
    if core is not None:
        idle.pos(core, 0.0, 0.0, 0.0, 0.0)
        idle.pos(core, 0.95, 0.0, 1.4, 0.0)
        idle.pos(core, 1.90, 0.0, 0.2, 0.0)
        idle.pos(core, 2.85, 0.0, 1.6, 0.0)
    for idx, hp in enumerate(rig.hover_props):
        if hp in (halo_in, halo_out, core):
            continue
        ph = snap_tick((0.45 * idx) % 3.8)
        ph2 = snap_tick((ph + 1.9) % 3.8)
        idle.pos(hp, ph, 0.0, 0.0, 0.0)
        idle.pos(hp, ph2, 0.0, 1.4 + 0.25 * (idx % 3), 0.0)
        idle.rot(hp, ph, 0.0, -8.0, 0.0)
        idle.rot(hp, ph2, 0.0, 8.0, 0.0)
    for ch in rig.cape_chains:
        if ch:
            cb0 = ch[0]
            idle.rot(cb0, 0.0, 6.0, 0.0, 4.0)
            idle.rot(cb0, 1.9, 16.0, 0.0, -6.0)
            idle.propagate_chain(ch, driver_track=idle.track(cb0), lag_step=0.14, amp_growth=1.22, start_index=1)
    clips.append(idle.build())

    # 2. catapult_fire (2.1s): winch-back -> release -> frame recoil kick -> damped settle!
    fire = ClipBuilder("catapult_fire", 2.1, "once", archetype="scene_prop_catapult")
    if chassis is not None:
        # Squat under winch tension -> crossbar recoil kick up & back -> slam -> settle
        fire.pos(chassis, 0.0, 0.0, 0.0, 0.0)
        fire.pos(chassis, 0.65, 0.0, -0.9, 0.8)
        fire.hold(chassis, 0.75, 0.90, pos=(0.0, 1.9, 3.0), interp="linear", tremor_pos=(0.25, -0.3, 0.3))
        fire.pos(chassis, 1.10, 0.0, -0.8, 1.2, "linear")
        fire.pos(chassis, 1.35, 0.0, 0.45, 0.4)
        fire.pos(chassis, 1.65, 0.0, -0.15, 0.0)
        fire.pos(chassis, 2.10, 0.0, 0.0, 0.0)

        fire.rot(chassis, 0.0, 0.0, 0.0, 0.0)
        fire.rot(chassis, 0.65, 4.0, 0.0, 0.0)
        fire.hold(chassis, 0.75, 0.90, rot=(-11.0, 0.0, 0.0), interp="linear", tremor_rot=(2.0, 0.0, 1.5))
        fire.rot(chassis, 1.15, 5.0, 0.0, 0.0)
        fire.rot(chassis, 1.55, -2.0, 0.0, 0.0)
        fire.rot(chassis, 2.10, 0.0, 0.0, 0.0)

    if winch is not None:
        # Ratcheted winch crank back, then free-spin release
        fire.rot(winch, 0.0, 0.0, 0.0, 0.0, "linear")
        fire.rot(winch, 0.20, -60.0, 0.0, 0.0, "linear")
        fire.rot(winch, 0.40, -120.0, 0.0, 0.0, "linear")
        fire.rot(winch, 0.65, -180.0, 0.0, 0.0, "linear")
        fire.rot(winch, 0.80, 90.0, 0.0, 0.0, "linear")
        fire.rot(winch, 1.40, 120.0, 0.0, 0.0)
        fire.rot(winch, 2.10, 120.0, 0.0, 0.0)

    if arm is not None:
        fire.rot(arm, 0.0, -12.0, 0.0, 0.0)
        fire.rot(arm, 0.65, -66.0, 0.0, 0.0)
        fire.hold(arm, 0.75, 0.90, rot=(54.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        fire.rot(arm, 1.15, 22.0, 0.0, 0.0)
        fire.rot(arm, 1.45, 42.0, 0.0, 0.0)
        fire.rot(arm, 1.75, 26.0, 0.0, 0.0)
        fire.rot(arm, 2.10, -12.0, 0.0, 0.0)

    if cup is not None:
        # Lagged sling cup whip after arm impact
        fire.rot(cup, 0.0, 6.0, 0.0, 0.0)
        fire.rot(cup, 0.70, 34.0, 0.0, 0.0)
        fire.hold(cup, 0.85, 1.00, rot=(-48.0, 0.0, 0.0), interp="linear", tremor_rot=(3.0, 0.0, 0.0))
        fire.rot(cup, 1.25, 18.0, 0.0, 0.0)
        fire.rot(cup, 1.60, -12.0, 0.0, 0.0)
        fire.rot(cup, 2.10, 6.0, 0.0, 0.0)

    if proj is not None:
        fire.pos(proj, 0.0, 0.0, 0.0, 0.0)
        fire.pos(proj, 0.65, 0.0, -2.2, 3.6)
        fire.pos(proj, 0.80, 0.0, 4.5, -2.5, "linear")
        fire.pos(proj, 1.10, 0.0, 14.0, -16.0, "linear")
        fire.pos(proj, 1.60, 0.0, 0.0, 0.0, "step")
        fire.pos(proj, 2.10, 0.0, 0.0, 0.0)
        fire.scale(proj, 0.0, 1.0, 1.0, 1.0)
        fire.scale(proj, 1.10, 1.0, 1.0, 1.0)
        fire.scale(proj, 1.20, 0.0, 0.0, 0.0, "step")
        fire.scale(proj, 1.85, 1.0, 1.0, 1.0, "catmullrom")
        fire.scale(proj, 2.10, 1.0, 1.0, 1.0)

    for ch in rig.cape_chains:
        fire.propagate_chain(ch, driver_track=fire.track(chassis), lag_step=0.12, amp_growth=1.22, base_bias=(12.0, 0.0, 0.0))
    clips.append(fire.build())

    # 3. sanctuary_pulse (2.0s): coordinated shrine/workshop pulse
    pulse = ClipBuilder("sanctuary_pulse", 2.0, "once", archetype="scene_prop_catapult")
    if chassis is not None:
        pulse.pos(chassis, 0.0, 0.0, 0.0, 0.0)
        pulse.pos(chassis, 0.45, 0.0, -0.5, 0.0)
        pulse.hold(chassis, 0.60, 0.85, pos=(0.0, 1.4, 0.0), interp="linear", tremor_pos=(0.0, 0.2, 0.0))
        pulse.pos(chassis, 2.00, 0.0, 0.0, 0.0)
    if core is not None:
        pulse.pos(core, 0.0, 0.0, 0.0, 0.0)
        pulse.pos(core, 0.45, 0.0, -1.0, 0.0)
        pulse.hold(core, 0.60, 0.85, pos=(0.0, 4.2, 0.0), interp="linear", tremor_pos=(0.2, 0.25, 0.2))
        pulse.pos(core, 2.00, 0.0, 0.0, 0.0)
        pulse.scale(core, 0.0, 1.0, 1.0, 1.0)
        pulse.hold(core, 0.60, 0.85, scale=(1.22, 1.22, 1.22), interp="linear")
        pulse.scale(core, 2.00, 1.0, 1.0, 1.0)
    for idx, hp in enumerate(rig.hover_props):
        if hp == core:
            continue
        dt = snap_tick(0.05 * (idx % 4))
        pulse.pos(hp, 0.0, 0.0, 0.0, 0.0)
        pulse.hold(hp, min(2.0, 0.60 + dt), min(2.0, 0.85 + dt), pos=(0.0, 3.0 + 0.5 * (idx % 3), 0.0), interp="linear")
        pulse.pos(hp, 2.0, 0.0, 0.0, 0.0)
    clips.append(pulse.build())

    # 4. death (2.1s, hold): structural collapse / shutdown
    collapse = ClipBuilder("death", 2.1, "hold", archetype="scene_prop_catapult")
    collapse.add_grounded_death(rig, style="forward_kneel", drop_scale=0.65)
    if arm is not None:
        collapse.rot(arm, 0.0, -12.0, 0.0, 0.0)
        collapse.rot(arm, 1.20, 48.0, 0.0, 0.0, "linear")
        collapse.rot(arm, 1.45, 36.0, 0.0, 0.0)
        collapse.rot(arm, 1.70, 46.0, 0.0, 0.0, "linear")
        collapse.rot(arm, 2.10, 46.0, 0.0, 0.0, "linear")
    clips.append(collapse.build())

    return clips


# ---------------------------------------------------------------------------
# 4. Archetype Registry, Auto-Detection, and Public Apply API
# ---------------------------------------------------------------------------


_ARCHETYPE_GENERATORS: Dict[str, Callable[[RigMap], List[Dict[str, Any]]]] = {
    "samurai_iaijutsu": _gen_samurai_iaijutsu,
    "valkyrie_aerial_paladin": _gen_valkyrie_aerial_paladin,
    "elder_dragon_wyrm": _gen_elder_dragon_wyrm,
    "phoenix_raptor": _gen_phoenix_raptor,
    "serpent_leviathan": _gen_serpent_leviathan,
    "arachnid_queen": _gen_arachnid_queen,
    "clockwork_colossus": _gen_clockwork_colossus,
    "wendigo_stalker": _gen_wendigo_stalker,
    "kitsune_miko_dancer": _gen_kitsune_miko_dancer,
    "arcane_archmage_wraith": _gen_arcane_archmage_wraith,
    "quadruped_mount_pet": _gen_quadruped_mount_pet,
    "plushie_chibi": _gen_plushie_chibi,
    "weapon_bespoke": lambda rig: _gen_weapon_bespoke(rig, weapon_style="auto"),
    "scene_prop_catapult": _gen_scene_prop_catapult,
}


def detect_archetype(bbmodel: Mapping[str, Any], hint: str = "") -> str:
    """Auto-select the best fitting archetype from model name, hint, and bone topology."""
    rig = map_rig_bones(bbmodel)
    low = f"{hint} {rig.model_name} " + " ".join(b.name for b in rig.all_bones.values())
    low = low.lower()

    if any(k in low for k in ("catapult", "trebuchet", "siege_bed", "sanctuary", "forge_anvil", "cauldron", "workshop", "portal_arch", "dais")):
        return "scene_prop_catapult"
    if len(rig.arachnid_legs_l) >= 3 and len(rig.arachnid_legs_r) >= 3 or any(k in low for k in ("spider", "arachnid", "broodmother", "widow", "scorpion")):
        return "arachnid_queen"
    if any(k in low for k in ("samurai", "shogun", "ronin", "iaijutsu", "oyoroi", "kabuto")):
        return "samurai_iaijutsu"
    if any(k in low for k in ("valkyrie", "paladin", "seraph", "angel", "templar", "aegis")):
        return "valkyrie_aerial_paladin"
    if any(k in low for k in ("phoenix", "raptor", "griffin", "falcon", "eagle", "harpy", "roc")):
        return "phoenix_raptor"
    if any(k in low for k in ("dragon", "wyrm", "drake", "wyvern")):
        return "elder_dragon_wyrm"
    if any(k in low for k in ("serpent", "leviathan", "hydra", "naga", "cobra", "ouroboros", "eel")):
        return "serpent_leviathan"
    if any(k in low for k in ("clockwork", "colossus", "automaton", "golem", "mech", "steam", "titan")) or len(rig.mechanical_gears) >= 1:
        return "clockwork_colossus"
    if any(k in low for k in ("wendigo", "stalker", "werewolf", "ghoul", "beast", "berserker", "kragan")):
        return "wendigo_stalker"
    if any(k in low for k in ("kitsune", "miko", "dancer", "shrine_fan", "kagura")) or len(rig.tail_chains) >= 3:
        return "kitsune_miko_dancer"
    if any(k in low for k in ("archmage", "wraith", "lich", "necromancer", "sorcerer", "phantom", "reaper", "specter")):
        return "arcane_archmage_wraith"
    if any(k in low for k in ("plush", "chibi", "slime", "blob", "cute", "mini")):
        return "plushie_chibi"
    if len(rig.quad_legs) >= 3 or any(k in low for k in ("wolf", "fenrir", "fox", "horse", "mount", "hound", "lion", "tiger", "stag", "cat", "dog", "pet")):
        return "quadruped_mount_pet"
    if (
        rig.leg_l is None
        and rig.leg_r is None
        and not rig.quad_legs
        and (rig.weapon_main is not None or rig.weapon_parts)
    ):
        return "weapon_bespoke"
    if rig.wing_l_chain and rig.wing_r_chain:
        return "valkyrie_aerial_paladin"
    return "samurai_iaijutsu"


def build_archetype_clips(
    rig: RigMap,
    archetype: str,
    *,
    weapon_style: str = "auto",
) -> List[Dict[str, Any]]:
    """Build all bespoke animation clips for a mapped rig and chosen archetype."""
    if archetype == "weapon_bespoke":
        return _gen_weapon_bespoke(rig, weapon_style=weapon_style)
    gen = _ARCHETYPE_GENERATORS.get(archetype)
    if gen is None:
        raise ValueError(f"Unknown archetype '{archetype}'. Valid: {', '.join(ARCHETYPE_NAMES)}")
    return gen(rig)


def generate_bespoke_animations(
    bbmodel: Mapping[str, Any],
    archetype: str = "auto",
    *,
    weapon_style: str = "auto",
    replace_existing: bool = True,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Attach sparse pose-to-pose weighted animations onto any Blockbench .bbmodel."""
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    chosen = detect_archetype(model) if archetype in ("", "auto") else archetype
    if chosen == "weapon_bespoke":
        pre_rig = map_rig_bones(model)
        resolved_ws = weapon_style if weapon_style in WEAPON_STYLES else detect_weapon_style(pre_rig)
        attach_weapon_slash_vfx_bones(model, resolved_ws)
        new_clips = build_v13_heroic_weapon_clips(model, resolved_ws)
    else:
        rig = map_rig_bones(model)
        new_clips = build_archetype_clips(rig, chosen, weapon_style=weapon_style)

    if replace_existing:
        model["animations"] = new_clips
    else:
        existing = list(model.get("animations") or [])
        new_names = {c["name"] for c in new_clips}
        kept = [c for c in existing if not (isinstance(c, Mapping) and c.get("name") in new_names)]
        model["animations"] = kept + new_clips

    return model


# ---------------------------------------------------------------------------
# 5. Animation Quality Audit Helper (audit_animation_craft_v12)
# ---------------------------------------------------------------------------


def _classify_clip_kind(name: str) -> str:
    low = (name or "").strip().lower()
    if any(k in low for k in ("death", "die", "dead", "collapse")):
        return "death"
    if any(k in low for k in ("walk", "run", "gallop", "prowl", "skitter", "stride", "glide", "hover_wingbeat")):
        return "walk"
    if any(k in low for k in ("idle", "stand", "vigil", "rest")):
        return "idle"
    return "combat"


def _extract_anim_channel(
    animator: Mapping[str, Any],
    channel: str,
) -> List[Tuple[float, Tuple[float, float, float], str]]:
    pts: List[Tuple[float, Tuple[float, float, float], str]] = []
    for kf in animator.get("keyframes") or []:
        if not isinstance(kf, Mapping):
            continue
        if str(kf.get("channel") or "").lower() != channel:
            continue
        t = _safe_float(kf.get("time", 0.0))
        dps = kf.get("data_points") or [{}]
        dp = dps[0] if isinstance(dps[0], Mapping) else {}
        def_v = 1.0 if channel == "scale" else 0.0
        vec = (
            _safe_float(dp.get("x", def_v), def_v),
            _safe_float(dp.get("y", def_v), def_v),
            _safe_float(dp.get("z", def_v), def_v),
        )
        interp = str(kf.get("interpolation") or "linear").lower()
        pts.append((t, vec, interp))
    pts.sort(key=lambda item: item[0])
    return pts


def _eval_anim_track(
    track: Sequence[Tuple[float, Tuple[float, float, float], str]],
    t: float,
    clip_len: float,
    is_loop: bool,
) -> Tuple[float, float, float]:
    if not track:
        return (0.0, 0.0, 0.0)
    if len(track) == 1:
        return track[0][1]
    if is_loop and clip_len > 1e-6:
        t = t % clip_len
    else:
        t = _clamp(t, track[0][0], track[-1][0])
    if t <= track[0][0]:
        return track[0][1]
    if t >= track[-1][0]:
        return track[-1][1]
    idx = 0
    for i in range(len(track) - 1):
        if track[i][0] <= t <= track[i + 1][0]:
            idx = i
            break
    t1, v1, m1 = track[idx]
    t2, v2, m2 = track[idx + 1]
    span = t2 - t1
    if span <= 1e-9:
        return v1
    u = (t - t1) / span
    if m1 == "step":
        return v1
    if m1 == "catmullrom" or m2 == "catmullrom":
        n = len(track)
        v0 = track[idx - 1][1] if idx > 0 else (track[-2][1] if is_loop and n >= 3 else v1)
        v3 = track[idx + 2][1] if idx + 2 < n else (track[1][1] if is_loop and n >= 3 else v2)
        u2 = u * u
        u3 = u2 * u
        return tuple(
            0.5
            * (
                (2.0 * v1[c])
                + (-v0[c] + v2[c]) * u
                + (2.0 * v0[c] - 5.0 * v1[c] + 4.0 * v2[c] - v3[c]) * u2
                + (-v0[c] + 3.0 * v1[c] - 3.0 * v2[c] + v3[c]) * u3
            )
            for c in range(3)
        )
    return _lerp3(v1, v2, u)


def _sample_grid(
    track: Sequence[Tuple[float, Tuple[float, float, float], str]],
    clip_len: float,
    is_loop: bool,
    dt: float = 0.02,
) -> Tuple[np.ndarray, np.ndarray]:
    n = max(16, int(round(clip_len / dt)) + 1)
    times = np.linspace(0.0, clip_len, n, dtype=np.float64)
    vals = np.zeros((n, 3), dtype=np.float64)
    for i, t in enumerate(times):
        vals[i] = _eval_anim_track(track, float(t), clip_len, is_loop)
    return times, vals


def _measure_phase_lag_sec(
    p_vals: np.ndarray,
    c_vals: np.ndarray,
    dt: float,
    is_loop: bool,
) -> Optional[float]:
    """Cross-correlation lag where positive lag means child peaks after parent."""
    p_std = np.std(p_vals, axis=0)
    c_std = np.std(c_vals, axis=0)
    # Pick axis with strongest combined motion energy
    energies = p_std * c_std
    ax = int(np.argmax(energies))
    if p_std[ax] < 1.5 or c_std[ax] < 1.5:
        return None
    p = p_vals[:, ax] - np.mean(p_vals[:, ax])
    c = c_vals[:, ax] - np.mean(c_vals[:, ax])
    denom = float(np.linalg.norm(p) * np.linalg.norm(c))
    if denom < 1e-6:
        return None

    n = len(p)
    max_shift = min(n // 2, int(round(0.45 / dt)))
    best_lag = 0
    best_corr = -2.0
    for shift in range(-max_shift, max_shift + 1):
        if is_loop:
            c_shifted = np.roll(c, -shift)
            corr = float(np.dot(p, c_shifted)) / denom
        else:
            if shift >= 0:
                if n - shift < 6:
                    continue
                corr = float(np.dot(p[: n - shift], c[shift:])) / denom
            else:
                sh = -shift
                if n - sh < 6:
                    continue
                corr = float(np.dot(p[sh:], c[: n - sh])) / denom
        if corr > best_corr:
            best_corr = corr
            best_lag = shift
    if best_corr < 0.25:
        return None
    return round(best_lag * dt, 4)


def compute_clip_fingerprint(clip: Mapping[str, Any]) -> Tuple[str, Tuple[float, ...]]:
    """Compute a kinematic signature vector and short SHA-256 fingerprint for a clip."""
    clip_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
    is_loop = str(clip.get("loop") or "once").lower() == "loop"
    animators = clip.get("animators") or {}

    pos_y_span = 0.0
    pos_z_span = 0.0
    pos_x_span = 0.0
    rot_x_span = 0.0
    rot_y_span = 0.0
    rot_z_span = 0.0
    kf_total = 0
    pos_total = 0
    lin_total = 0

    for anim in animators.values():
        if not isinstance(anim, Mapping):
            continue
        for kf in anim.get("keyframes") or []:
            if not isinstance(kf, Mapping):
                continue
            kf_total += 1
            if str(kf.get("channel") or "").lower() == "position":
                pos_total += 1
            if str(kf.get("interpolation") or "").lower() == "linear":
                lin_total += 1
        ptr = _extract_anim_channel(anim, "position")
        if ptr:
            _, g = _sample_grid(ptr, clip_len, is_loop, dt=0.05)
            pos_x_span = max(pos_x_span, float(np.ptp(g[:, 0])))
            pos_y_span = max(pos_y_span, float(np.ptp(g[:, 1])))
            pos_z_span = max(pos_z_span, float(np.ptp(g[:, 2])))
        rtr = _extract_anim_channel(anim, "rotation")
        if rtr:
            _, g = _sample_grid(rtr, clip_len, is_loop, dt=0.05)
            rot_x_span = max(rot_x_span, float(np.ptp(g[:, 0])))
            rot_y_span = max(rot_y_span, float(np.ptp(g[:, 1])))
            rot_z_span = max(rot_z_span, float(np.ptp(g[:, 2])))

    sig = (
        round(clip_len, 2),
        1.0 if is_loop else (2.0 if str(clip.get("loop") or "") == "hold" else 0.0),
        float(len(animators)),
        round(pos_x_span, 2),
        round(pos_y_span, 2),
        round(pos_z_span, 2),
        round(rot_x_span, 1),
        round(rot_y_span, 1),
        round(rot_z_span, 1),
        round(pos_total / max(1, kf_total), 3),
        round(lin_total / max(1, kf_total), 3),
    )
    raw = f"{clip.get('name')}|{sig}".encode("ascii", errors="ignore")
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return digest, sig


def audit_animation_craft_v12(
    bbmodel: Mapping[str, Any],
    *,
    require_death: Optional[bool] = None,
) -> Dict[str, Any]:
    """Audit a .bbmodel against all Wave v12.0 weighted pose-to-pose kinematics gates."""
    rig = map_rig_bones(bbmodel)
    animations = [c for c in (bbmodel.get("animations") or []) if isinstance(c, Mapping)]

    total_kfs = 0
    pos_kfs = 0
    rot_kfs = 0
    scale_kfs = 0
    catmull_kfs = 0
    linear_kfs = 0
    tick_snapped_kfs = 0
    molang_count = 0
    orphan_bones: List[str] = []

    bone_clip_kf_counts: List[int] = []
    channel_track_counts: List[int] = []
    dense_sine_spam_tracks = 0
    total_channel_tracks = 0

    for clip in animations:
        animators = clip.get("animators") or {}
        for uid, anim in animators.items():
            if not isinstance(anim, Mapping):
                continue
            if str(uid) not in rig.all_bones:
                orphan_bones.append(f"{clip.get('name')}:{anim.get('name', uid)}")
            kfs = [k for k in (anim.get("keyframes") or []) if isinstance(k, Mapping)]
            if not kfs:
                continue
            bone_clip_kf_counts.append(len(kfs))
            by_ch: Dict[str, List[float]] = {"position": [], "rotation": [], "scale": []}

            for kf in kfs:
                total_kfs += 1
                ch = str(kf.get("channel") or "").lower()
                if ch == "position":
                    pos_kfs += 1
                elif ch == "rotation":
                    rot_kfs += 1
                elif ch == "scale":
                    scale_kfs += 1
                if ch in by_ch:
                    t_val = _safe_float(kf.get("time", 0.0))
                    by_ch[ch].append(t_val)
                    if abs(t_val - snap_tick(t_val)) <= 1e-3:
                        tick_snapped_kfs += 1
                interp = str(kf.get("interpolation") or "linear").lower()
                if interp == "catmullrom":
                    catmull_kfs += 1
                elif interp == "linear":
                    linear_kfs += 1
                for dp in kf.get("data_points") or []:
                    if isinstance(dp, Mapping):
                        for ax in ("x", "y", "z"):
                            val = dp.get(ax)
                            if isinstance(val, str):
                                s = val.strip()
                                if s:
                                    try:
                                        float(s)
                                    except ValueError:
                                        molang_count += 1

            for ch, ts in by_ch.items():
                if not ts:
                    continue
                total_channel_tracks += 1
                channel_track_counts.append(len(ts))
                if len(ts) >= 24:
                    ts_s = sorted(ts)
                    diffs = [round(ts_s[i + 1] - ts_s[i], 3) for i in range(len(ts_s) - 1)]
                    if diffs and sum(1 for d in diffs if abs(d - 0.05) <= 0.005) / len(diffs) >= 0.75:
                        dense_sine_spam_tracks += 1

    pos_key_ratio = round(pos_kfs / max(1, total_kfs), 4)
    tick_snapped_pct = round(100.0 * tick_snapped_kfs / max(1, total_kfs), 2)
    catmull_pct = round(100.0 * catmull_kfs / max(1, total_kfs), 2)
    median_bone_kfs = round(float(np.median(bone_clip_kf_counts)), 2) if bone_clip_kf_counts else 0.0
    max_bone_kfs = max(bone_clip_kf_counts) if bone_clip_kf_counts else 0
    sine_spam_ratio = round(dense_sine_spam_tracks / max(1, total_channel_tracks), 4)

    # Death clip check
    is_weapon_only = (
        rig.leg_l is None
        and rig.leg_r is None
        and not rig.quad_legs
        and not rig.arachnid_legs_l
        and not rig.wing_l_chain
        and (rig.weapon_main is not None or bool(rig.weapon_parts))
    )
    death_required = (not is_weapon_only) if require_death is None else bool(require_death)
    death_clips = [c for c in animations if _classify_clip_kind(str(c.get("name") or "")) == "death"]
    death_grounded = False
    death_loop_hold = False
    death_drop_y = 0.0
    if death_clips:
        dc = death_clips[0]
        death_loop_hold = str(dc.get("loop") or "").lower() == "hold"
        dc_len = _safe_float(dc.get("length", 0.0))
        for uid, anim in (dc.get("animators") or {}).items():
            if not isinstance(anim, Mapping):
                continue
            ptr = _extract_anim_channel(anim, "position")
            if len(ptr) >= 3:
                y_end = ptr[-1][1][1]
                y_prev = ptr[-2][1][1]
                y_start = ptr[0][1][1]
                drop = y_start - y_end
                if drop >= 3.0 and abs(y_end - y_prev) <= 0.5 and dc_len >= 1.8:
                    death_grounded = True
                    death_drop_y = max(death_drop_y, round(drop, 2))

    # Combat hitstop & velocity contrast check
    combat_clips = [c for c in animations if _classify_clip_kind(str(c.get("name") or "")) == "combat"]
    hitstop_count = 0
    vel_ratios: List[float] = []
    for clip in combat_clips:
        c_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
        clip_has_hitstop = False
        best_ratio = 0.0
        for anim in (clip.get("animators") or {}).values():
            if not isinstance(anim, Mapping):
                continue
            for ch in ("rotation", "position"):
                tr = _extract_anim_channel(anim, ch)
                if len(tr) < 4:
                    continue
                # Direct linear plateau check
                for i in range(len(tr) - 1):
                    t1, v1, m1 = tr[i]
                    t2, v2, m2 = tr[i + 1]
                    if m1 == "linear" or m2 == "linear":
                        dist = math.sqrt(sum((v2[c] - v1[c]) ** 2 for c in range(3)))
                        thresh = 5.0 if ch == "rotation" else 0.7
                        if (t2 - t1) >= 0.05 and dist <= thresh:
                            # Check contiguous linear hold span
                            span_t = t2 - t1
                            if i + 2 < len(tr) and (tr[i + 2][2] == "linear" or m2 == "linear"):
                                dist2 = math.sqrt(sum((tr[i + 2][1][c] - v1[c]) ** 2 for c in range(3)))
                                if dist2 <= thresh:
                                    span_t = tr[i + 2][0] - t1
                            if span_t >= 0.08:
                                clip_has_hitstop = True
                if ch == "rotation":
                    times, vals = _sample_grid(tr, c_len, False, dt=0.01)
                    if float(np.max(np.ptp(vals, axis=0))) < 12.0:
                        continue
                    speeds = np.linalg.norm(np.diff(vals, axis=0) / 0.01, axis=1)
                    if speeds.size >= 8:
                        pk = int(np.argmax(speeds))
                        v_pk = float(speeds[pk])
                        w_end = max(2, pk - 5)
                        v_wind = float(np.mean(speeds[:w_end]))
                        if v_wind > 1.0:
                            best_ratio = max(best_ratio, v_pk / v_wind)
        if clip_has_hitstop:
            hitstop_count += 1
        if best_ratio > 0.0:
            vel_ratios.append(best_ratio)

    median_vel_ratio = round(float(np.median(vel_ratios)), 2) if vel_ratios else 0.0

    # Phase lag across chains
    chains_to_check: List[List[BoneRef]] = []
    for ch in (
        [rig.spine_chain, rig.neck_chain, rig.wing_l_chain, rig.wing_r_chain]
        + rig.tail_chains
        + rig.cape_chains
        + rig.hair_chains
    ):
        if len(ch) >= 2:
            chains_to_check.append(ch)

    lag_samples: List[float] = []
    positive_lag_pairs = 0
    evaluated_pairs = 0
    for clip in animations:
        if _classify_clip_kind(str(clip.get("name") or "")) == "death":
            continue
        c_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
        is_loop = str(clip.get("loop") or "once").lower() == "loop"
        animators = clip.get("animators") or {}
        for ch in chains_to_check:
            for i in range(len(ch) - 1):
                pa = animators.get(ch[i].uuid)
                ca = animators.get(ch[i + 1].uuid)
                if not (isinstance(pa, Mapping) and isinstance(ca, Mapping)):
                    continue
                ptr = _extract_anim_channel(pa, "rotation")
                ctr = _extract_anim_channel(ca, "rotation")
                if len(ptr) < 3 or len(ctr) < 3:
                    continue
                _, pg = _sample_grid(ptr, c_len, is_loop, dt=0.02)
                _, cg = _sample_grid(ctr, c_len, is_loop, dt=0.02)
                lag = _measure_phase_lag_sec(pg, cg, 0.02, is_loop)
                if lag is not None:
                    evaluated_pairs += 1
                    if lag >= 0.03:
                        positive_lag_pairs += 1
                        lag_samples.append(lag)

    phase_lag_pct = round(100.0 * positive_lag_pairs / max(1, evaluated_pairs), 2) if evaluated_pairs else 100.0
    median_phase_lag = round(float(np.median(lag_samples)), 4) if lag_samples else 0.0

    # Clip uniqueness fingerprint
    clip_fps: Dict[str, str] = {}
    sig_list: List[Tuple[str, Tuple[float, ...]]] = []
    for clip in animations:
        cname = str(clip.get("name") or "unnamed")
        fp, sig = compute_clip_fingerprint(clip)
        clip_fps[cname] = fp
        sig_list.append((cname, sig))
    unique_fps = len(set(clip_fps.values()))
    all_clips_unique = unique_fps == len(animations) and len(animations) > 0

    # Failures & score
    failures: List[str] = []
    if not animations:
        failures.append("No animations found in bbmodel.")
    if pos_key_ratio < 0.18:
        failures.append(f"pos_key_ratio={pos_key_ratio:.3f} below minimum 0.18.")
    if sine_spam_ratio > 0.25:
        failures.append(f"Dense 0.05s sine spam detected ({sine_spam_ratio:.2%} of tracks).")
    if median_bone_kfs > 22.0:
        failures.append(f"Median keyframes per bone too dense ({median_bone_kfs} > 22).")
    if tick_snapped_pct < 99.0:
        failures.append(f"Tick snapping below 99% ({tick_snapped_pct}%).")
    if molang_count > 0:
        failures.append(f"Molang expressions remaining: {molang_count}.")
    if orphan_bones:
        failures.append(f"Orphan bone animators found: {len(orphan_bones)} ({orphan_bones[:3]}).")
    if death_required and not (death_grounded and death_loop_hold):
        failures.append(
            f"Grounded hold-loop death clip missing or incomplete (grounded={death_grounded}, hold={death_loop_hold})."
        )
    if combat_clips and hitstop_count == 0:
        failures.append("No combat hitstop plateau detected across combat clips.")
    if evaluated_pairs > 0 and phase_lag_pct < 60.0:
        failures.append(f"Chain phase lag positive ratio too low ({phase_lag_pct}%).")
    if not all_clips_unique:
        failures.append("Duplicate clip kinematic fingerprints detected.")

    # Composite 0..100 score
    score = 0.0
    score += 20.0 * min(1.0, pos_key_ratio / 0.22)
    score += 15.0 * (1.0 - min(1.0, sine_spam_ratio / 0.25))
    score += 15.0 * (1.0 if not orphan_bones and molang_count == 0 and tick_snapped_pct >= 99.0 else 0.0)
    score += 15.0 * (1.0 if (not death_required or (death_grounded and death_loop_hold)) else 0.0)
    score += 15.0 * (1.0 if (not combat_clips or hitstop_count > 0) else 0.0)
    score += 10.0 * min(1.0, phase_lag_pct / 80.0)
    score += 10.0 * (1.0 if all_clips_unique else 0.0)

    return {
        "passed": len(failures) == 0,
        "score": round(score, 2),
        "failures": failures,
        "metrics": {
            "clip_count": len(animations),
            "total_keyframes": total_kfs,
            "pos_keyframes": pos_kfs,
            "rot_keyframes": rot_kfs,
            "scale_keyframes": scale_kfs,
            "pos_key_ratio": pos_key_ratio,
            "catmullrom_pct": catmull_pct,
            "linear_pct": round(100.0 * linear_kfs / max(1, total_kfs), 2),
            "tick_snapped_pct": tick_snapped_pct,
            "molang_count": molang_count,
            "median_bone_kfs": median_bone_kfs,
            "max_bone_kfs": max_bone_kfs,
            "sine_spam_ratio": sine_spam_ratio,
            "orphan_bone_count": len(orphan_bones),
            "death_required": death_required,
            "death_grounded": death_grounded,
            "death_loop_hold": death_loop_hold,
            "death_drop_y": death_drop_y,
            "combat_clip_count": len(combat_clips),
            "hitstop_clip_count": hitstop_count,
            "combat_velocity_ratio": median_vel_ratio,
            "chain_pairs_evaluated": evaluated_pairs,
            "chain_positive_lag_pct": phase_lag_pct,
            "median_phase_lag_sec": median_phase_lag,
            "unique_clip_fingerprints": unique_fps,
        },
        "clip_fingerprints": clip_fps,
    }


# ---------------------------------------------------------------------------
# 6. Synthetic Rig Builder for Verification Across All 14 Archetypes
# ---------------------------------------------------------------------------


def _mk_group(name: str, origin: Tuple[float, float, float], children: Optional[List[Any]] = None) -> Dict[str, Any]:
    return {
        "name": name,
        "origin": list(origin),
        "color": 0,
        "uuid": _det_uuid(f"syn_bone:{name}:{origin}"),
        "export": True,
        "isOpen": True,
        "locked": False,
        "visibility": True,
        "autouv": 0,
        "children": list(children or []),
    }


def _mk_cube(name: str, fr: Sequence[float], to: Sequence[float]) -> Dict[str, Any]:
    uid = _det_uuid(f"syn_cube:{name}:{fr}:{to}")
    return {
        "name": name,
        "from": list(fr),
        "to": list(to),
        "origin": [0.5 * (fr[0] + to[0]), 0.5 * (fr[1] + to[1]), 0.5 * (fr[2] + to[2])],
        "rotation": [0, 0, 0],
        "type": "cube",
        "uuid": uid,
        "faces": {
            f: {"uv": [0, 0, 4, 4], "texture": 0}
            for f in ("north", "east", "south", "west", "up", "down")
        },
    }


def build_synthetic_test_bbmodel(
    archetype: str,
    *,
    weapon_style: str = "greatsword",
) -> Dict[str, Any]:
    """Construct a minimal valid .bbmodel skeleton matching an archetype for automated testing."""
    elems: List[Dict[str, Any]] = []

    def cube_box(name: str, x: float, y: float, z: float, sx: float = 4.0, sy: float = 4.0, sz: float = 4.0) -> str:
        c = _mk_cube(name, [x - sx * 0.5, y, z - sz * 0.5], [x + sx * 0.5, y + sy, z + sz * 0.5])
        elems.append(c)
        return c["uuid"]

    if archetype == "samurai_iaijutsu":
        cape = _mk_group("cape_1", (0, 22, 4), [
            cube_box("cape_1_m", 0, 14, 4),
            _mk_group("cape_2", (0, 14, 4), [
                cube_box("cape_2_m", 0, 6, 4),
                _mk_group("cape_3", (0, 6, 4), [cube_box("cape_3_m", 0, 0, 4)]),
            ]),
        ])
        hair = _mk_group("hair_1", (0, 28, 3), [
            _mk_group("hair_2", (0, 22, 3), [cube_box("hair_m", 0, 18, 3)]),
        ])
        katana = _mk_group("shogun_katana", (-8, 14, -4), [cube_box("katana_m", -8, 12, -12, 1, 2, 16)])
        torso = _mk_group("torso", (0, 14, 0), [
            cube_box("torso_m", 0, 14, 0, 10, 12, 6),
            _mk_group("h_head", (0, 26, 0), [cube_box("head_m", 0, 26, 0, 8, 8, 8), hair]),
            _mk_group("arm_l", (7, 24, 0), [_mk_group("forearm_l", (7, 18, 0), [cube_box("al", 7, 12, 0)])]),
            _mk_group("arm_r", (-7, 24, 0), [_mk_group("forearm_r", (-7, 18, 0), [cube_box("ar", -7, 12, 0), katana])]),
            cape,
        ])
        pelvis = _mk_group("pelvis", (0, 12, 0), [
            torso,
            _mk_group("leg_l", (3, 12, 0), [_mk_group("shin_l", (3, 6, 0), [cube_box("ll", 3, 0, 0)])]),
            _mk_group("leg_r", (-3, 12, 0), [_mk_group("shin_r", (-3, 6, 0), [cube_box("lr", -3, 0, 0)])]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "valkyrie_aerial_paladin":
        wl = _mk_group("wing_l_1", (4, 24, 3), [_mk_group("wing_l_2", (14, 24, 4), [_mk_group("wing_l_3", (24, 24, 5), [cube_box("wl", 24, 22, 5)])])])
        wr = _mk_group("wing_r_1", (-4, 24, 3), [_mk_group("wing_r_2", (-14, 24, 4), [_mk_group("wing_r_3", (-24, 24, 5), [cube_box("wr", -24, 22, 5)])])])
        cape = _mk_group("cape_1", (0, 22, 4), [_mk_group("cape_2", (0, 12, 4), [cube_box("cm", 0, 4, 4)])])
        torso = _mk_group("chest", (0, 14, 0), [
            cube_box("chest_m", 0, 14, 0, 10, 12, 6),
            _mk_group("head", (0, 26, 0), [cube_box("hm", 0, 26, 0, 8, 8, 8)]),
            _mk_group("arm_l", (7, 24, 0), [_mk_group("aegis_shield", (9, 18, -3), [cube_box("sh", 9, 14, -3)])]),
            _mk_group("arm_r", (-7, 24, 0), [_mk_group("sun_lance", (-8, 16, -6), [cube_box("sp", -8, 14, -14, 2, 2, 18)])]),
            wl,
            wr,
            cape,
        ])
        pelvis = _mk_group("pelvis", (0, 12, 0), [
            torso,
            _mk_group("leg_l", (3, 12, 0), [cube_box("ll", 3, 0, 0, 3, 12, 3)]),
            _mk_group("leg_r", (-3, 12, 0), [cube_box("lr", -3, 0, 0, 3, 12, 3)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "elder_dragon_wyrm":
        neck = _mk_group("neck_1", (0, 18, -10), [
            _mk_group("neck_2", (0, 22, -16), [
                _mk_group("head", (0, 24, -22), [
                    cube_box("hm", 0, 22, -24, 8, 6, 10),
                    _mk_group("jaw", (0, 21, -24), [cube_box("jm", 0, 20, -28, 6, 2, 8)]),
                ])
            ])
        ])
        tail = _mk_group("tail_1", (0, 14, 12), [
            _mk_group("tail_2", (0, 14, 20), [
                _mk_group("tail_3", (0, 14, 28), [
                    _mk_group("tail_4", (0, 14, 36), [cube_box("tm", 0, 13, 38)])
                ])
            ])
        ])
        wl = _mk_group("wing_l_1", (8, 22, -2), [_mk_group("wing_l_2", (22, 22, 0), [_mk_group("wing_l_3", (36, 22, 2), [cube_box("wl", 36, 20, 2)])])])
        wr = _mk_group("wing_r_1", (-8, 22, -2), [_mk_group("wing_r_2", (-22, 22, 0), [_mk_group("wing_r_3", (-36, 22, 2), [cube_box("wr", -36, 20, 2)])])])
        torso = _mk_group("chest", (0, 14, -4), [
            cube_box("chest_m", 0, 12, -4, 14, 12, 18),
            neck,
            wl,
            wr,
            _mk_group("fl_leg", (8, 12, -8), [cube_box("fl", 8, 0, -8, 4, 12, 4)]),
            _mk_group("fr_leg", (-8, 12, -8), [cube_box("fr", -8, 0, -8, 4, 12, 4)]),
        ])
        pelvis = _mk_group("pelvis", (0, 12, 8), [
            torso,
            tail,
            _mk_group("bl_leg", (8, 12, 10), [cube_box("bl", 8, 0, 10, 4, 12, 4)]),
            _mk_group("br_leg", (-8, 12, 10), [cube_box("br", -8, 0, 10, 4, 12, 4)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "phoenix_raptor":
        tail = _mk_group("tail_1", (0, 14, 8), [_mk_group("tail_2", (0, 14, 16), [_mk_group("tail_3", (0, 14, 24), [cube_box("tm", 0, 12, 26)])])])
        wl = _mk_group("wing_l_1", (5, 18, 0), [_mk_group("wing_l_2", (16, 18, 2), [_mk_group("wing_l_3", (28, 18, 4), [cube_box("wl", 28, 17, 4)])])])
        wr = _mk_group("wing_r_1", (-5, 18, 0), [_mk_group("wing_r_2", (-16, 18, 2), [_mk_group("wing_r_3", (-28, 18, 4), [cube_box("wr", -28, 17, 4)])])])
        torso = _mk_group("torso", (0, 14, 0), [
            cube_box("bm", 0, 12, 0, 10, 10, 14),
            _mk_group("head", (0, 22, -8), [cube_box("hm", 0, 22, -10, 6, 6, 8)]),
            wl,
            wr,
            tail,
        ])
        outliner = [_mk_group("root", (0, 0, 0), [torso])]

    elif archetype == "serpent_leviathan":
        seg = _mk_group("tail_5", (0, 8, 40), [cube_box("t5", 0, 6, 40)])
        for idx in (4, 3, 2, 1):
            seg = _mk_group(f"tail_{idx}", (0, 8, 8 * idx), [cube_box(f"t{idx}", 0, 6, 8 * idx), seg])
        spine = _mk_group("spine_2", (0, 8, 8), [cube_box("s2", 0, 6, 8), seg])
        head = _mk_group("head", (0, 12, -12), [
            cube_box("hm", 0, 10, -14, 8, 6, 10),
            _mk_group("jaw", (0, 10, -14), [cube_box("jm", 0, 8, -16, 6, 2, 8)]),
        ])
        pelvis = _mk_group("spine_1", (0, 10, 0), [cube_box("s1", 0, 8, 0, 8, 8, 10), head, spine])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "arachnid_queen":
        legs_l = [_mk_group(f"leg_l{i}", (6, 10, -6 + 4 * i), [cube_box(f"ll{i}", 12, 0, -6 + 4 * i, 10, 3, 3)]) for i in range(1, 5)]
        legs_r = [_mk_group(f"leg_r{i}", (-6, 10, -6 + 4 * i), [cube_box(f"lr{i}", -12, 0, -6 + 4 * i, 10, 3, 3)]) for i in range(1, 5)]
        palps = [
            _mk_group("pedipalp_l", (3, 10, -10), [cube_box("pl", 3, 8, -14, 2, 2, 6)]),
            _mk_group("pedipalp_r", (-3, 10, -10), [cube_box("pr", -3, 8, -14, 2, 2, 6)]),
        ]
        abdomen = _mk_group("abdomen", (0, 12, 10), [cube_box("abm", 0, 8, 14, 14, 12, 16)])
        thorax = _mk_group("thorax", (0, 10, 0), [cube_box("thm", 0, 8, 0, 10, 8, 12), abdomen] + legs_l + legs_r + palps)
        outliner = [_mk_group("root", (0, 0, 0), [thorax])]

    elif archetype == "clockwork_colossus":
        torso = _mk_group("boiler_torso", (0, 18, 0), [
            cube_box("bm", 0, 18, 0, 16, 16, 12),
            _mk_group("head", (0, 34, 0), [cube_box("hm", 0, 34, 0, 8, 8, 8)]),
            _mk_group("gear_l", (9, 26, 6), [cube_box("gl", 9, 24, 6, 4, 4, 2)]),
            _mk_group("gear_r", (-9, 26, 6), [cube_box("gr", -9, 24, 6, 4, 4, 2)]),
            _mk_group("piston_l", (6, 30, 5), [cube_box("pl", 6, 30, 5, 3, 6, 3)]),
            _mk_group("piston_r", (-6, 30, 5), [cube_box("pr", -6, 30, 5, 3, 6, 3)]),
            _mk_group("arm_l", (11, 30, 0), [cube_box("al", 11, 14, 0, 6, 16, 6)]),
            _mk_group("arm_r", (-11, 30, 0), [cube_box("ar", -11, 14, 0, 6, 16, 6)]),
        ])
        pelvis = _mk_group("pelvis", (0, 16, 0), [
            torso,
            _mk_group("leg_l", (5, 16, 0), [cube_box("ll", 5, 0, 0, 6, 16, 6)]),
            _mk_group("leg_r", (-5, 16, 0), [cube_box("lr", -5, 0, 0, 6, 16, 6)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "wendigo_stalker":
        mane = _mk_group("mane_1", (0, 26, 4), [_mk_group("mane_2", (0, 20, 6), [cube_box("mm", 0, 16, 6)])])
        torso = _mk_group("torso", (0, 16, 0), [
            cube_box("tm", 0, 16, 0, 10, 14, 6),
            _mk_group("head", (0, 30, -3), [
                cube_box("hm", 0, 30, -3, 8, 8, 8),
                _mk_group("jaw", (0, 28, -5), [cube_box("jm", 0, 27, -6, 6, 2, 6)]),
            ]),
            _mk_group("arm_l", (7, 28, 0), [cube_box("al", 7, 10, 0, 4, 18, 4)]),
            _mk_group("arm_r", (-7, 28, 0), [cube_box("ar", -7, 10, 0, 4, 18, 4)]),
            mane,
        ])
        pelvis = _mk_group("pelvis", (0, 14, 0), [
            torso,
            _mk_group("leg_l", (4, 14, 0), [cube_box("ll", 4, 0, 0, 4, 14, 4)]),
            _mk_group("leg_r", (-4, 14, 0), [cube_box("lr", -4, 0, 0, 4, 14, 4)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "kitsune_miko_dancer":
        tails = [
            _mk_group(f"tail_{i}_1", (0, 12, 4), [_mk_group(f"tail_{i}_2", (0, 12, 12), [cube_box(f"t{i}", (i - 5) * 2, 12, 14, 2, 2, 8)])])
            for i in range(1, 10)
        ]
        ribbon = _mk_group("ribbon_1", (0, 20, 4), [_mk_group("ribbon_2", (0, 12, 5), [cube_box("rb", 0, 6, 5)])])
        torso = _mk_group("torso", (0, 12, 0), [
            cube_box("tm", 0, 12, 0, 8, 12, 5),
            _mk_group("head", (0, 24, 0), [cube_box("hm", 0, 24, 0, 8, 8, 8)]),
            _mk_group("arm_l", (6, 22, 0), [cube_box("al", 6, 14, 0, 3, 10, 3)]),
            _mk_group("arm_r", (-6, 22, 0), [_mk_group("shrine_fan", (-6, 14, -4), [cube_box("fn", -6, 14, -6, 4, 6, 1)])]),
            ribbon,
        ])
        pelvis = _mk_group("pelvis", (0, 12, 0), [
            torso,
            _mk_group("leg_l", (2.5, 12, 0), [cube_box("ll", 2.5, 0, 0, 3, 12, 3)]),
            _mk_group("leg_r", (-2.5, 12, 0), [cube_box("lr", -2.5, 0, 0, 3, 12, 3)]),
        ] + tails)
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "arcane_archmage_wraith":
        cloak = _mk_group("cloak_1", (0, 22, 4), [_mk_group("cloak_2", (0, 14, 5), [_mk_group("cloak_3", (0, 6, 6), [cube_box("cl", 0, 2, 6)])])])
        torso = _mk_group("torso", (0, 14, 0), [
            cube_box("tm", 0, 14, 0, 9, 12, 6),
            _mk_group("head", (0, 26, 0), [cube_box("hm", 0, 26, 0, 8, 8, 8)]),
            _mk_group("arm_l", (7, 24, 0), [cube_box("al", 7, 14, 0, 3, 10, 3)]),
            _mk_group("arm_r", (-7, 24, 0), [_mk_group("void_scythe", (-8, 14, -6), [cube_box("sc", -8, 14, -12, 2, 16, 4)])]),
            cloak,
        ])
        pelvis = _mk_group("pelvis", (0, 12, 0), [
            torso,
            _mk_group("leg_l", (3, 12, 0), [cube_box("ll", 3, 2, 0, 3, 10, 3)]),
            _mk_group("leg_r", (-3, 12, 0), [cube_box("lr", -3, 2, 0, 3, 10, 3)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "quadruped_mount_pet":
        tail = _mk_group("tail_1", (0, 10, 8), [_mk_group("tail_2", (0, 10, 14), [_mk_group("tail_3", (0, 10, 20), [cube_box("tm", 0, 10, 20)])])])
        head = _mk_group("head", (0, 14, -10), [
            cube_box("hm", 0, 12, -12, 7, 6, 8),
            _mk_group("jaw", (0, 11, -13), [cube_box("jm", 0, 10, -15, 5, 2, 6)]),
            _mk_group("ear_l", (3, 18, -10), [cube_box("el", 3, 18, -10, 2, 4, 2)]),
            _mk_group("ear_r", (-3, 18, -10), [cube_box("er", -3, 18, -10, 2, 4, 2)]),
        ])
        torso = _mk_group("chest", (0, 10, -2), [
            cube_box("bm", 0, 8, 0, 10, 8, 16),
            head,
            _mk_group("fl_leg", (4, 8, -6), [cube_box("fl", 4, 0, -6, 3, 8, 3)]),
            _mk_group("fr_leg", (-4, 8, -6), [cube_box("fr", -4, 0, -6, 3, 8, 3)]),
        ])
        pelvis = _mk_group("pelvis", (0, 10, 6), [
            torso,
            tail,
            _mk_group("bl_leg", (4, 8, 6), [cube_box("bl", 4, 0, 6, 3, 8, 3)]),
            _mk_group("br_leg", (-4, 8, 6), [cube_box("br", -4, 0, 6, 3, 8, 3)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [pelvis])]

    elif archetype == "plushie_chibi":
        head = _mk_group("head", (0, 10, 0), [
            cube_box("hm", 0, 10, 0, 10, 10, 10),
            _mk_group("ear_l", (4, 19, 0), [cube_box("el", 4, 19, 0, 3, 6, 2)]),
            _mk_group("ear_r", (-4, 19, 0), [cube_box("er", -4, 19, 0, 3, 6, 2)]),
        ])
        torso = _mk_group("torso", (0, 4, 0), [
            cube_box("bm", 0, 4, 0, 8, 6, 7),
            head,
            _mk_group("arm_l", (5, 8, 0), [cube_box("al", 5, 5, 0, 3, 4, 3)]),
            _mk_group("arm_r", (-5, 8, 0), [cube_box("ar", -5, 5, 0, 3, 4, 3)]),
            _mk_group("leg_l", (2.5, 4, 0), [cube_box("ll", 2.5, 0, 0, 3, 4, 3)]),
            _mk_group("leg_r", (-2.5, 4, 0), [cube_box("lr", -2.5, 0, 0, 3, 4, 3)]),
        ])
        outliner = [_mk_group("root", (0, 0, 0), [torso])]

    elif archetype == "weapon_bespoke":
        if weapon_style == "longbow":
            outliner = [_mk_group("weapon_root", (0, 8, 0), [
                cube_box("grip", 0, 6, 0, 2, 6, 2),
                _mk_group("bow_limb_top", (0, 12, 0), [cube_box("bt", 0, 12, 2, 2, 10, 2)]),
                _mk_group("bow_limb_bot", (0, 6, 0), [cube_box("bb", 0, -4, 2, 2, 10, 2)]),
                _mk_group("bow_string", (0, 8, 4), [cube_box("bs", 0, 0, 4, 1, 16, 1)]),
                _mk_group("arrow", (0, 8, -2), [cube_box("ar", 0, 8, -10, 1, 1, 14)]),
            ])]
        elif weapon_style == "daggers":
            outliner = [_mk_group("weapon_root", (0, 8, 0), [
                _mk_group("dagger_l", (4, 8, 0), [cube_box("dl", 4, 8, -6, 2, 2, 12)]),
                _mk_group("dagger_r", (-4, 8, 0), [cube_box("dr", -4, 8, -6, 2, 2, 12)]),
            ])]
        else:
            outliner = [_mk_group("weapon_root", (0, 8, 0), [
                cube_box("hilt", 0, 0, 0, 2, 8, 2),
                _mk_group("guard", (0, 8, 0), [cube_box("gd", 0, 8, 0, 8, 2, 2)]),
                _mk_group("blade", (0, 10, 0), [cube_box("bl", 0, 10, 0, 3, 18, 1)]),
                _mk_group("gem_core", (0, 24, 0), [cube_box("gm", 0, 24, 0, 3, 3, 3)]),
                _mk_group("rune_ring", (0, 24, 0), [cube_box("rg", 0, 24, 0, 6, 1, 6)]),
            ])]

    else:  # scene_prop_catapult
        banner = _mk_group("banner_1", (10, 16, 0), [_mk_group("banner_2", (10, 8, 0), [cube_box("bn", 10, 2, 0)])])
        cup = _mk_group("sling_cup", (0, 14, 14), [
            cube_box("cp", 0, 13, 14, 6, 4, 6),
            _mk_group("magma_boulder", (0, 16, 14), [cube_box("pr", 0, 14, 14, 5, 5, 5)]),
        ])
        arm = _mk_group("catapult_arm", (0, 8, 0), [cube_box("am", 0, 8, 6, 3, 3, 16), cup])
        chassis = _mk_group("siege_bed_chassis", (0, 4, 0), [
            cube_box("ch", 0, 0, 0, 16, 8, 22),
            arm,
            _mk_group("winch", (0, 6, 10), [cube_box("wn", 0, 5, 10, 12, 3, 3)]),
            _mk_group("geode_core", (0, 14, -12), [cube_box("gc", 0, 12, -12, 4, 4, 4)]),
            _mk_group("portal_halo_inner", (0, 14, -12), [cube_box("hi", 0, 14, -12, 8, 1, 8)]),
            _mk_group("portal_halo_outer", (0, 14, -12), [cube_box("ho", 0, 14, -12, 12, 1, 12)]),
            _mk_group("hover_vial", (-10, 12, -6), [cube_box("hv", -10, 12, -6, 3, 5, 3)]),
            banner,
        ])
        outliner = [_mk_group("root", (0, 0, 0), [chassis])]

    return {
        "meta": {"format_version": "4.10", "model_format": "free", "box_uv": False},
        "name": f"syn_{archetype}_{weapon_style}" if archetype == "weapon_bespoke" else f"syn_{archetype}",
        "resolution": {"width": 64, "height": 64},
        "elements": elems,
        "outliner": outliner,
        "textures": [],
        "animations": [],
    }


def run_self_test() -> Dict[str, Any]:
    """Generate and audit all 14 archetypes plus all 7 weapon sub-choreographies."""
    results: Dict[str, Any] = {}
    archetype_fps: Dict[str, str] = {}
    all_passed = True

    for arch in ARCHETYPE_NAMES:
        if arch == "weapon_bespoke":
            for ws in WEAPON_STYLES:
                key = f"{arch}:{ws}"
                bb = build_synthetic_test_bbmodel(arch, weapon_style=ws)
                bb = generate_bespoke_animations(bb, archetype=arch, weapon_style=ws)
                rep = audit_animation_craft_v12(bb, require_death=False)
                results[key] = rep
                archetype_fps[key] = hashlib.sha256(
                    json.dumps(rep["clip_fingerprints"], sort_keys=True).encode("ascii")
                ).hexdigest()[:12]
                if not rep["passed"]:
                    all_passed = False
        else:
            bb = build_synthetic_test_bbmodel(arch)
            bb = generate_bespoke_animations(bb, archetype=arch)
            rep = audit_animation_craft_v12(bb)
            results[arch] = rep
            archetype_fps[arch] = hashlib.sha256(
                json.dumps(rep["clip_fingerprints"], sort_keys=True).encode("ascii")
            ).hexdigest()[:12]
            if not rep["passed"]:
                all_passed = False

    unique_archetypes = len(set(archetype_fps.values())) == len(archetype_fps)
    if not unique_archetypes:
        all_passed = False

    return {
        "passed": all_passed,
        "archetype_count": len(ARCHETYPE_NAMES),
        "weapon_style_count": len(WEAPON_STYLES),
        "total_profiles_tested": len(results),
        "unique_profile_fingerprints": len(set(archetype_fps.values())),
        "all_profiles_unique": unique_archetypes,
        "profiles": {
            k: {
                "passed": v["passed"],
                "score": v["score"],
                "failures": v["failures"],
                "metrics": v["metrics"],
            }
            for k, v in results.items()
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Weighted Pose-to-Pose Bespoke Kinematics Engine (v12.0)"
    )
    parser.add_argument("--self-test", action="store_true", help="Test all 14 archetypes and 7 weapon styles.")
    parser.add_argument("--audit", help="Audit an existing .bbmodel file.")
    parser.add_argument("--apply", nargs=2, metavar=("IN_BBMODEL", "OUT_BBMODEL"), help="Apply bespoke animations to a .bbmodel.")
    parser.add_argument("--archetype", default="auto", help="Archetype name or 'auto'.")
    parser.add_argument("--weapon-style", default="auto", help="Weapon style for weapon_bespoke or 'auto'.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    if args.self_test:
        rep = run_self_test()
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            for k, v in rep["profiles"].items():
                m = v["metrics"]
                st = "PASS" if v["passed"] else "FAIL"
                print(
                    f"[{st}] {k:34s} score={v['score']:5.1f} clips={m['clip_count']} "
                    f"pos={m['pos_key_ratio']*100:4.1f}% med_kf={m['median_bone_kfs']:4.1f} "
                    f"hitstop={m['hitstop_clip_count']} lag={m['median_phase_lag_sec']:.2f}s "
                    f"death={m['death_grounded']}"
                )
                for fl in v["failures"]:
                    print(f"    FAIL: {fl}")
            print(
                f"SUMMARY: passed={rep['passed']} profiles={rep['total_profiles_tested']} "
                f"unique_fps={rep['unique_profile_fingerprints']}"
            )
        return 0 if rep["passed"] else 1

    if args.audit:
        p = Path(args.audit)
        bb = json.loads(p.read_text(encoding="utf-8"))
        rep = audit_animation_craft_v12(bb)
        print(json.dumps(rep, indent=2))
        return 0 if rep["passed"] else 1

    if args.apply:
        in_p, out_p = Path(args.apply[0]), Path(args.apply[1])
        bb = json.loads(in_p.read_text(encoding="utf-8"))
        out_bb = generate_bespoke_animations(bb, archetype=args.archetype, weapon_style=args.weapon_style)
        out_p.write_text(json.dumps(out_bb, indent=2), encoding="utf-8")
        rep = audit_animation_craft_v12(out_bb)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            print(f"Wrote {out_p} | passed={rep['passed']} score={rep['score']}")
        return 0 if rep["passed"] else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

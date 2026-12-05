#!/usr/bin/env python3
"""Motion craft, traveling-wave follow-through, 4-phase combat timing,
alpha-plane silhouette softening, and texel-density UV normalization engine
for Blockbench .bbmodel assets targeting ModelEngine R4.
"""

from __future__ import annotations

import ast
import base64
from collections import defaultdict
import copy
from dataclasses import dataclass, field
import io
import math
import operator
import re
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
import uuid

import numpy as np
from PIL import Image, ImageDraw


TICK_SEC = 0.05
MIN_CLIP_LENGTH = 0.20

# Chain presets:
# (dt_cycle_frac, dt_min_s, dt_max_s, amp_schedule, damping_zeta, max_seg_deg, lr_asym_sec)
CHAIN_FOLLOW_THROUGH_PRESETS: Dict[
    str, Tuple[float, float, float, Tuple[float, ...], float, float, float]
] = {
    "tail": (0.096, 0.10, 0.25, (1.00, 1.18, 1.38, 1.58, 1.72, 1.82), 0.12, 55.0, 0.0),
    "wing": (0.0625, 0.08, 0.15, (1.00, 1.10, 1.22, 1.28, 1.32), 0.14, 55.0, 0.05),
    "cape_cloth": (0.108, 0.15, 0.30, (1.00, 1.35, 1.75, 2.00), 0.08, 55.0, 0.0),
    "neck_head": (0.054, 0.08, 0.15, (1.00, 1.08, 1.15, 1.18), 0.20, 42.0, 0.0),
    "ear_crest": (0.050, 0.05, 0.12, (1.00, 1.50, 1.90, 2.05), 0.10, 45.0, 0.05),
    "spine": (0.056, 0.08, 0.15, (1.00, 1.04, 1.08, 1.10), 0.22, 32.0, 0.0),
}

# 4-phase combat timing profiles:
# (t_antic, t_strike, t_hold_end, t_overshoot, antic_ratio, hold_drift, overshoot_ratio)
FOUR_PHASE_PROFILES: Dict[str, Tuple[float, float, float, float, float, float, float]] = {
    "attack": (0.30, 0.40, 0.55, 0.80, -0.32, 0.97, -0.12),
    "skill": (0.30, 0.40, 0.56, 0.82, -0.35, 0.96, -0.11),
    "breath_beam_roar": (0.28, 0.38, 0.62, 0.86, -0.32, 0.99, -0.09),
    "hover_dive_supernova": (0.30, 0.40, 0.56, 0.82, -0.38, 0.96, -0.12),
    "seismic_slam_shockwave": (0.30, 0.39, 0.57, 0.82, -0.36, 0.96, -0.11),
    "arcane_orbit_channel": (0.30, 0.40, 0.60, 0.84, -0.28, 0.98, -0.10),
    "predator_coil_pounce": (0.30, 0.39, 0.55, 0.80, -0.36, 0.97, -0.13),
    "ethereal_phase_bloom": (0.30, 0.40, 0.58, 0.83, -0.30, 0.98, -0.10),
}

SIGNATURE_ARCHETYPES: Tuple[str, ...] = (
    "breath_beam_roar",
    "hover_dive_supernova",
    "seismic_slam_shockwave",
    "arcane_orbit_channel",
    "predator_coil_pounce",
    "ethereal_phase_bloom",
)

TEXEL_DENSITY_TARGETS: Dict[str, float] = {
    "dragon": 1.0,
    "boss": 1.0,
    "mount": 1.0,
    "pet": 2.0,
    "mob": 2.0,
    "weapon": 4.0,
    "cosmetic": 4.0,
}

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
    "orbit",
    "beam",
    "breath",
    "trail",
    "shockwave",
    "sparkle",
    "particle",
    "slash_fx",
    "rune_float",
)

_WEAPON_COSMETIC_KEYWORDS: Tuple[str, ...] = (
    "sword",
    "greatsword",
    "katana",
    "blade",
    "dagger",
    "axe",
    "battleaxe",
    "scythe",
    "spear",
    "glaive",
    "halberd",
    "staff",
    "wand",
    "bow",
    "crossbow",
    "hammer",
    "shield",
    "weapon",
    "backpack",
    "hat",
    "crown",
    "cosmetic",
    "cloak_back",
)

_PET_MOB_KEYWORDS: Tuple[str, ...] = (
    "pet",
    "fox",
    "cat",
    "dog",
    "wolf",
    "slime",
    "plush",
    "chibi",
    "bunny",
    "rabbit",
    "owl",
    "bird",
    "companion",
    "minion",
    "imp",
    "sprite",
    "pup",
)

_FACE_NAMES: Tuple[str, ...] = ("north", "east", "south", "west", "up", "down")

_MOLANG_IDENT_RE = re.compile(r"[A-Za-z_]")


@dataclass
class BoneNode:
    """Resolved bone node from Blockbench outliner/groups."""

    uuid: str
    name: str
    parent_uuid: str
    children_uuids: List[str] = field(default_factory=list)
    element_uuids: List[str] = field(default_factory=list)
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    depth: int = 0
    side: str = ""
    chain_class: Optional[str] = None
    group_ref: Optional[Dict[str, Any]] = None
    outliner_ref: Optional[Dict[str, Any]] = None


def _det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"omnisamp.anim_craft.{seed}"))


def snap_tick(t: float, step: float = TICK_SEC) -> float:
    """Snap a timestamp in seconds to the nearest 20 TPS Minecraft tick (0.05s)."""
    if not math.isfinite(t):
        return 0.0
    snapped = round(round(float(t) / step) * step, 4)
    return 0.0 if abs(snapped) < 1e-6 else snapped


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


def _is_molang_expr(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    s = val.strip()
    if not s:
        return False
    try:
        float(s)
        return False
    except ValueError:
        return bool(_MOLANG_IDENT_RE.search(s) or any(ch in s for ch in ("(", ")", "*", "/")))


_SAFE_BIN_OPS: Dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: lambda a, b: a / b if abs(b) > 1e-9 else 0.0,
    ast.Mod: lambda a, b: a % b if abs(b) > 1e-9 else 0.0,
    ast.Pow: lambda a, b: math.pow(a, max(-8.0, min(8.0, b))) if a >= 0 else 0.0,
}

_SAFE_UNARY_OPS: Dict[type, Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_MOLANG_FUNCS: Dict[str, Callable[..., float]] = {
    "sin": lambda x: math.sin(math.radians(x)),
    "cos": lambda x: math.cos(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "abs": abs,
    "floor": math.floor,
    "ceil": math.ceil,
    "round": round,
    "sqrt": lambda x: math.sqrt(max(0.0, x)),
    "min": min,
    "max": max,
    "clamp": lambda x, lo, hi: max(lo, min(hi, x)),
    "lerp": lambda a, b, t: a + (b - a) * t,
    "pow": lambda a, b: math.pow(a, b) if a >= 0 else 0.0,
    "exp": lambda x: math.exp(max(-20.0, min(20.0, x))),
}


def _eval_molang_expr(expr: Any, time_sec: float, default: float = 0.0) -> float:
    """Safely evaluate numeric or Bedrock Molang expressions at a given time."""
    if isinstance(expr, (int, float)) and not isinstance(expr, bool):
        f = float(expr)
        return f if math.isfinite(f) else default
    if not isinstance(expr, str):
        return default
    raw = expr.strip()
    if not raw:
        return default
    try:
        f = float(raw)
        return f if math.isfinite(f) else default
    except ValueError:
        pass

    # Normalize common Molang prefixes to valid Python AST identifiers.
    norm = re.sub(r"\b(?:math|Math)\.", "math_", raw)
    norm = re.sub(r"\b(?:query|q)\.(?:anim_time|life_time|time)\b", "anim_time", norm, flags=re.IGNORECASE)
    norm = re.sub(r"\b(?:variable|v)\.[A-Za-z0-9_]+\b", "0.0", norm, flags=re.IGNORECASE)
    norm = norm.rstrip(";")

    try:
        tree = ast.parse(norm, mode="eval")
    except SyntaxError:
        return default

    def _visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            low = node.id.lower()
            if low in ("anim_time", "t", "time"):
                return float(time_sec)
            if low in ("math_pi", "pi"):
                return math.pi
            return 0.0
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY_OPS:
            return _SAFE_UNARY_OPS[type(node.op)](_visit(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BIN_OPS:
            return _SAFE_BIN_OPS[type(node.op)](_visit(node.left), _visit(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id.lower()
            if fname.startswith("math_"):
                fname = fname[5:]
            fn = _MOLANG_FUNCS.get(fname)
            if fn is not None:
                args = [_visit(a) for a in node.args]
                return float(fn(*args))
        return default

    try:
        val = float(_visit(tree))
        return val if math.isfinite(val) else default
    except Exception:
        return default


def _is_hitbox_name(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low:
        return False
    return any(tok in low for tok in _HITBOX_TOKENS)


def _is_vfx_name(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low:
        return False
    return any(tok in low for tok in _VFX_TOKENS)


def _detect_side(name: str) -> str:
    low = (name or "").strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9]+", low) if t]
    if (
        "right" in tokens
        or "r" in tokens
        or low.startswith(("fr_", "br_", "r_", "right_"))
        or low.endswith(("_r", "_right"))
        or "_r_" in low
    ):
        return "R"
    if (
        "left" in tokens
        or "l" in tokens
        or low.startswith(("fl_", "bl_", "l_", "left_"))
        or low.endswith(("_l", "_left"))
        or "_l_" in low
    ):
        return "L"
    return ""


def _classify_bone_chain(name: str) -> Optional[str]:
    low = (name or "").strip().lower()
    if not low or _is_hitbox_name(low) or _is_vfx_name(low):
        return None
    if any(tok in low for tok in ("scarf", "cape", "cloak", "robe", "drape", "skirt", "ribbon", "cloth", "tassel", "banner", "sash", "mantle")):
        return "cape_cloth"
    if any(tok in low for tok in ("tail", "tentacle", "whip", "streamer")):
        return "tail"
    if any(tok in low for tok in ("wing", "feather", "pinion")):
        return "wing"
    if any(tok in low for tok in ("ear", "crest", "hair", "mane", "plume", "whisker", "antenna", "tuft", "horn")):
        return "ear_crest"
    if any(tok in low for tok in ("neck", "head", "skull", "snout")):
        return "neck_head"
    if any(tok in low for tok in ("spine", "torso", "chest", "pelvis", "waist", "lower_body", "upper_body", "body")):
        return "spine"
    return None


def _classify_clip_type(clip_name: str) -> str:
    low = (clip_name or "").strip().lower()
    if any(k in low for k in ("death", "die", "dead", "defeat", "collapse")):
        return "death"
    if any(k in low for k in ("spawn", "intro", "emerge", "summon", "awaken")):
        return "spawn"
    if any(k in low for k in ("signature", "skill", "cast", "spell", "roar", "breath", "slam", "beam", "dive", "nova", "supernova", "pounce", "bloom", "channel", "ult", "special", "ability")):
        return "skill"
    if any(k in low for k in ("attack", "bite", "claw", "slash", "swing", "strike", "melee", "hit", "punch", "combo", "swipe")):
        return "attack"
    if any(k in low for k in ("walk", "run", "sprint", "trot", "gallop", "fly", "glide", "swim", "move", "stalk")):
        return "walk"
    if any(k in low for k in ("idle", "stand", "breathe", "rest", "hover", "float")):
        return "idle"
    return "other"


def _parse_bone_hierarchy(bbmodel: Mapping[str, Any]) -> Tuple[Dict[str, BoneNode], List[str]]:
    """Build a bone graph supporting both Blockbench 4.x embedded outliner and 5.0 groups list."""
    groups_by_uuid: Dict[str, Dict[str, Any]] = {}
    for grp in bbmodel.get("groups", []) or []:
        if isinstance(grp, dict) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    bones: Dict[str, BoneNode] = {}
    roots: List[str] = []

    def _walk(nodes: Sequence[Any], parent_uid: str, depth: int) -> None:
        for item in nodes:
            if isinstance(item, str):
                if parent_uid and parent_uid in bones:
                    bones[parent_uid].element_uuids.append(item)
                continue
            if not isinstance(item, dict):
                continue
            uid = str(item.get("uuid") or _det_uuid(f"bone:{item.get('name', 'unnamed')}:{depth}"))
            gdict = groups_by_uuid.get(uid, item)
            name = str(gdict.get("name") or item.get("name") or uid[:8])
            orig_raw = gdict.get("origin") or item.get("origin") or [0.0, 0.0, 0.0]
            rot_raw = gdict.get("rotation") or item.get("rotation") or [0.0, 0.0, 0.0]
            origin = (
                _safe_float(orig_raw[0]) if len(orig_raw) > 0 else 0.0,
                _safe_float(orig_raw[1]) if len(orig_raw) > 1 else 0.0,
                _safe_float(orig_raw[2]) if len(orig_raw) > 2 else 0.0,
            )
            rotation = (
                _safe_float(rot_raw[0]) if len(rot_raw) > 0 else 0.0,
                _safe_float(rot_raw[1]) if len(rot_raw) > 1 else 0.0,
                _safe_float(rot_raw[2]) if len(rot_raw) > 2 else 0.0,
            )
            node = BoneNode(
                uuid=uid,
                name=name,
                parent_uuid=parent_uid,
                origin=origin,
                rotation=rotation,
                depth=depth,
                side=_detect_side(name),
                chain_class=_classify_bone_chain(name),
                group_ref=gdict,
                outliner_ref=item,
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

    # Include orphan groups if outliner was empty.
    if not bones and groups_by_uuid:
        for uid, gdict in groups_by_uuid.items():
            name = str(gdict.get("name") or uid[:8])
            bones[uid] = BoneNode(
                uuid=uid,
                name=name,
                parent_uuid="",
                depth=0,
                side=_detect_side(name),
                chain_class=_classify_bone_chain(name),
                group_ref=gdict,
                outliner_ref=gdict,
            )
            roots.append(uid)

    return bones, roots


def _measure_bbox_height(bbmodel: Mapping[str, Any]) -> float:
    """Measure visible structural bounding height H in Blockbench voxels."""
    y_vals: List[float] = []
    for el in bbmodel.get("elements", []) or []:
        if not isinstance(el, dict):
            continue
        if el.get("visibility") is False:
            continue
        name = str(el.get("name") or "")
        if _is_hitbox_name(name) or _is_vfx_name(name):
            continue
        faces = el.get("faces")
        if isinstance(faces, dict) and faces:
            has_tex = any(
                isinstance(fd, dict) and fd.get("texture") not in (None, "")
                for fd in faces.values()
            )
            if not has_tex:
                continue
        fr = el.get("from")
        to = el.get("to")
        if isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3:
            y_vals.append(_safe_float(fr[1]))
            y_vals.append(_safe_float(to[1]))
    if len(y_vals) < 2:
        for el in bbmodel.get("elements", []) or []:
            if not isinstance(el, dict):
                continue
            fr = el.get("from")
            to = el.get("to")
            if isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3:
                y_vals.append(_safe_float(fr[1]))
                y_vals.append(_safe_float(to[1]))
    if len(y_vals) < 2:
        return 24.0
    h = max(y_vals) - min(y_vals)
    return max(8.0, float(h))


def _kf_vec3(kf: Mapping[str, Any], channel: str, time_sec: Optional[float] = None) -> Tuple[float, float, float]:
    default_v = 1.0 if channel == "scale" else 0.0
    dps = kf.get("data_points") or []
    if not dps or not isinstance(dps[0], Mapping):
        return (default_v, default_v, default_v)
    dp = dps[0]
    t = _safe_float(kf.get("time", 0.0)) if time_sec is None else time_sec
    return (
        _eval_molang_expr(dp.get("x", default_v), t, default_v),
        _eval_molang_expr(dp.get("y", default_v), t, default_v),
        _eval_molang_expr(dp.get("z", default_v), t, default_v),
    )


def _make_kf(
    channel: str,
    time_sec: float,
    vec: Sequence[float],
    interpolation: str = "catmullrom",
    seed: str = "",
) -> Dict[str, Any]:
    t = snap_tick(time_sec)
    vx, vy, vz = float(vec[0]), float(vec[1]), float(vec[2])
    return {
        "channel": channel,
        "data_points": [{"x": _fmt_num(vx), "y": _fmt_num(vy), "z": _fmt_num(vz)}],
        "uuid": _det_uuid(f"kf:{seed}:{channel}:{t}:{vx:.3f}:{vy:.3f}:{vz:.3f}"),
        "time": t,
        "color": -1,
        "interpolation": interpolation,
    }


def _extract_channel_track(
    animator: Mapping[str, Any],
    channel: str,
) -> List[Tuple[float, Tuple[float, float, float], str]]:
    """Return sorted (time, (x, y, z), interpolation) tuples for a single channel."""
    pts: List[Tuple[float, Tuple[float, float, float], str]] = []
    for kf in animator.get("keyframes", []) or []:
        if not isinstance(kf, Mapping):
            continue
        if str(kf.get("channel") or "").lower() != channel:
            continue
        t = _safe_float(kf.get("time", 0.0))
        vec = _kf_vec3(kf, channel, t)
        interp = str(kf.get("interpolation") or "linear").lower()
        pts.append((t, vec, interp))
    pts.sort(key=lambda item: item[0])
    # Deduplicate identical timestamps by retaining the latest entry.
    dedup: List[Tuple[float, Tuple[float, float, float], str]] = []
    for item in pts:
        if dedup and abs(dedup[-1][0] - item[0]) < 1e-5:
            dedup[-1] = item
        else:
            dedup.append(item)
    return dedup


def _eval_track_at(
    track: Sequence[Tuple[float, Tuple[float, float, float], str]],
    t: float,
    clip_length: float,
    is_loop: bool,
    default_vec: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Tuple[float, float, float]:
    """Evaluate a sorted keyframe track using Catmull-Rom, linear, or step interpolation."""
    if not track:
        return default_vec
    if len(track) == 1:
        return track[0][1]
    if is_loop and clip_length > 1e-6:
        t = t % clip_length
    else:
        t = max(track[0][0], min(track[-1][0], t))

    if t <= track[0][0]:
        return track[0][1]
    if t >= track[-1][0]:
        return track[-1][1]

    # Locate enclosing segment [i, i+1].
    idx = 0
    for i in range(len(track) - 1):
        if track[i][0] <= t <= track[i + 1][0]:
            idx = i
            break

    t1, v1, interp1 = track[idx]
    t2, v2, interp2 = track[idx + 1]
    span = t2 - t1
    if span <= 1e-9:
        return v1
    u = (t - t1) / span

    if interp1 == "step":
        return v1

    if interp1 == "catmullrom" or interp2 == "catmullrom":
        n = len(track)
        if idx > 0:
            v0 = track[idx - 1][1]
        elif is_loop and n >= 3:
            v0 = track[-2][1]
        else:
            v0 = v1

        if idx + 2 < n:
            v3 = track[idx + 2][1]
        elif is_loop and n >= 3:
            v3 = track[1][1]
        else:
            v3 = v2

        u2 = u * u
        u3 = u2 * u
        out = []
        for c in range(3):
            p0, p1, p2, p3 = v0[c], v1[c], v2[c], v3[c]
            val = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * u
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
            )
            out.append(val)
        return (out[0], out[1], out[2])

    return (
        v1[0] + (v2[0] - v1[0]) * u,
        v1[1] + (v2[1] - v1[1]) * u,
        v1[2] + (v2[2] - v1[2]) * u,
    )


def _sample_track_grid(
    track: Sequence[Tuple[float, Tuple[float, float, float], str]],
    clip_length: float,
    is_loop: bool,
    dt: float = 0.02,
) -> Tuple[np.ndarray, np.ndarray]:
    """Sample a track uniformly over [0, clip_length] into (times, Nx3 array)."""
    n = max(16, int(round(clip_length / dt)) + 1)
    times = np.linspace(0.0, clip_length, n, dtype=np.float64)
    vals = np.zeros((n, 3), dtype=np.float64)
    for i, t in enumerate(times):
        vals[i] = _eval_track_at(track, float(t), clip_length, is_loop)
    return times, vals


def _ensure_animator(clip: Dict[str, Any], bone_uuid: str, bone_name: str) -> Dict[str, Any]:
    animators = clip.setdefault("animators", {})
    if bone_uuid not in animators or not isinstance(animators[bone_uuid], dict):
        animators[bone_uuid] = {
            "name": bone_name,
            "type": "bone",
            "keyframes": [],
        }
    else:
        animators[bone_uuid].setdefault("name", bone_name)
        animators[bone_uuid].setdefault("type", "bone")
        animators[bone_uuid].setdefault("keyframes", [])
    return animators[bone_uuid]


def _replace_channel_keyframes(
    animator: Dict[str, Any],
    channel: str,
    new_kfs: List[Dict[str, Any]],
) -> None:
    existing = [
        kf
        for kf in (animator.get("keyframes") or [])
        if isinstance(kf, dict) and str(kf.get("channel") or "").lower() != channel
    ]
    existing.extend(new_kfs)
    existing.sort(key=lambda kf: (str(kf.get("channel") or ""), _safe_float(kf.get("time", 0.0))))
    animator["keyframes"] = existing


def _is_scale_visibility_pop(track: Sequence[Tuple[float, Tuple[float, float, float], str]]) -> bool:
    """Detect whether a scale track toggles between hidden (~0) and visible (~1)."""
    if len(track) < 2:
        return False
    mags = [max(abs(v[0]), abs(v[1]), abs(v[2])) for _, v, _ in track]
    has_zero = any(m <= 0.05 for m in mags)
    has_visible = any(m >= 0.5 for m in mags)
    return has_zero and has_visible


# ---------------------------------------------------------------------------
# 1. ModelEngine R4 Keyframe Canonicalizer
# ---------------------------------------------------------------------------

def canonicalize_keyframes_meg4(
    bbmodel: Mapping[str, Any],
    *,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Canonicalize all animation clips for ModelEngine R4 compatibility.

    - Snaps clip lengths and keyframe timestamps to 0.05s (20 TPS).
    - Evaluates and bakes 100% of Molang expressions to pure numeric strings.
    - Converts organic channels to catmullrom (>= 85% catmullrom, 0% bezier/Molang).
    - Enforces exact loop closure (t=0 matches t=length) on looping clips.
    - Guarantees >= 3 keyframes per animated channel with non-empty numeric [x, y, z].
    """
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    animations = model.get("animations")
    if not isinstance(animations, list):
        return model

    for anim_idx, clip in enumerate(animations):
        if not isinstance(clip, dict):
            continue
        clip_name = str(clip.get("name") or f"clip_{anim_idx}")
        raw_len = _safe_float(clip.get("length", 1.0), 1.0)
        clip_len = max(MIN_CLIP_LENGTH, snap_tick(raw_len))
        clip["length"] = clip_len
        clip["snapping"] = 20
        is_loop = str(clip.get("loop") or "once").lower() in ("loop", "true")

        animators = clip.get("animators")
        if not isinstance(animators, dict):
            continue

        for uid, anim in animators.items():
            if not isinstance(anim, dict):
                continue
            raw_kfs = anim.get("keyframes")
            if not isinstance(raw_kfs, list) or not raw_kfs:
                continue

            by_channel: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for kf in raw_kfs:
                if not isinstance(kf, dict):
                    continue
                ch = str(kf.get("channel") or "").lower()
                if ch not in ("rotation", "position", "scale"):
                    continue
                by_channel[ch].append(kf)

            rebuilt_kfs: List[Dict[str, Any]] = []
            for ch, kfs in by_channel.items():
                default_v = 1.0 if ch == "scale" else 0.0
                default_vec = (default_v, default_v, default_v)

                # Check if any keyframe in this channel carries a Molang expression.
                has_molang = False
                for kf in kfs:
                    dps = kf.get("data_points") or []
                    if dps and isinstance(dps[0], Mapping):
                        dp0 = dps[0]
                        if any(_is_molang_expr(dp0.get(ax)) for ax in ("x", "y", "z")):
                            has_molang = True
                            break

                baked_track: List[Tuple[float, Tuple[float, float, float], str]] = []
                if has_molang and len(kfs) <= 2:
                    # Bake continuous Molang wave onto a clean 0.10s / 0.05s numeric grid.
                    molang_kf = kfs[0]
                    dps = molang_kf.get("data_points") or [{}]
                    dp0 = dps[0] if isinstance(dps[0], Mapping) else {}
                    bake_step = 0.05 if clip_len <= 2.0 else 0.10
                    n_steps = max(4, int(round(clip_len / bake_step)))
                    for s_i in range(n_steps + 1):
                        t = clip_len if s_i == n_steps else snap_tick(s_i * bake_step)
                        t = min(clip_len, max(0.0, t))
                        vec = (
                            _eval_molang_expr(dp0.get("x", default_v), t, default_v),
                            _eval_molang_expr(dp0.get("y", default_v), t, default_v),
                            _eval_molang_expr(dp0.get("z", default_v), t, default_v),
                        )
                        baked_track.append((t, vec, "catmullrom"))
                else:
                    for kf in kfs:
                        t_raw = _safe_float(kf.get("time", 0.0))
                        t_snap = min(clip_len, max(0.0, snap_tick(t_raw)))
                        vec = _kf_vec3(kf, ch, t_raw)
                        orig_interp = str(kf.get("interpolation") or "linear").lower()
                        baked_track.append((t_snap, vec, orig_interp))

                baked_track.sort(key=lambda item: item[0])
                # Deduplicate identical snapped timestamps.
                dedup: List[Tuple[float, Tuple[float, float, float], str]] = []
                for item in baked_track:
                    if dedup and abs(dedup[-1][0] - item[0]) < 1e-5:
                        dedup[-1] = item
                    else:
                        dedup.append(item)
                baked_track = dedup

                # Determine channel interpolation policy: catmullrom for smooth motion,
                # preserving step only for genuine scale visibility pop toggles.
                keep_step_pop = (ch == "scale") and _is_scale_visibility_pop(baked_track)
                canon_track: List[Tuple[float, Tuple[float, float, float], str]] = []
                for t_val, vec, orig_interp in baked_track:
                    if keep_step_pop and orig_interp == "step":
                        interp = "step"
                    else:
                        interp = "catmullrom"
                    canon_track.append((t_val, vec, interp))

                # Ensure endpoints exist on looping clips and close with matching values.
                if is_loop:
                    if canon_track[0][0] > 1e-5:
                        v0 = _eval_track_at(canon_track, 0.0, clip_len, True, default_vec)
                        canon_track.insert(0, (0.0, v0, "catmullrom"))
                    if abs(canon_track[-1][0] - clip_len) > 1e-5:
                        canon_track.append((clip_len, canon_track[0][1], canon_track[0][2]))
                    else:
                        canon_track[-1] = (clip_len, canon_track[0][1], canon_track[-1][2])
                else:
                    if canon_track[0][0] > 1e-5 and len(canon_track) < 3:
                        canon_track.insert(0, (0.0, canon_track[0][1], "catmullrom"))
                    if abs(canon_track[-1][0] - clip_len) > 1e-5 and len(canon_track) < 3:
                        canon_track.append((clip_len, canon_track[-1][1], "catmullrom"))

                # Guarantee >= 3 keyframes per animated channel with distinct tick timestamps.
                if len(canon_track) == 1:
                    v_only = canon_track[0][1]
                    mid_t = snap_tick(clip_len * 0.5)
                    if mid_t <= 0.0 or mid_t >= clip_len:
                        mid_t = snap_tick(min(clip_len - TICK_SEC, TICK_SEC))
                    canon_track = [
                        (0.0, v_only, "catmullrom"),
                        (mid_t, v_only, "catmullrom"),
                        (clip_len, v_only, "catmullrom"),
                    ]
                elif len(canon_track) == 2:
                    t_a, v_a, _ = canon_track[0]
                    t_b, v_b, _ = canon_track[1]
                    if t_a > 1e-5:
                        canon_track.insert(0, (0.0, v_a, "catmullrom"))
                    elif abs(t_b - clip_len) > 1e-5:
                        canon_track.append((clip_len, v_a if is_loop else v_b, "catmullrom"))
                    else:
                        mid_t = snap_tick(0.5 * (t_a + t_b))
                        if mid_t <= t_a + 1e-5 or mid_t >= t_b - 1e-5:
                            mid_t = snap_tick(t_a + TICK_SEC)
                        v_mid = _eval_track_at(canon_track, mid_t, clip_len, is_loop, default_vec)
                        interp_mid = "step" if keep_step_pop else "catmullrom"
                        canon_track.insert(1, (mid_t, v_mid, interp_mid))

                for kf_idx, (t_val, vec, interp) in enumerate(canon_track):
                    rebuilt_kfs.append(
                        _make_kf(
                            ch,
                            t_val,
                            vec,
                            interpolation=interp,
                            seed=f"{clip_name}:{uid}:{kf_idx}",
                        )
                    )

            anim["keyframes"] = rebuilt_kfs

    # Final guard: if excessive step keyframes on VFX scale tracks ever push
    # model-wide catmullrom share below 85%, convert step keyframes to catmullrom.
    all_kfs: List[Dict[str, Any]] = []
    for clip in animations:
        if not isinstance(clip, dict):
            continue
        for anim in (clip.get("animators") or {}).values():
            if isinstance(anim, dict):
                for kf in anim.get("keyframes") or []:
                    if isinstance(kf, dict):
                        all_kfs.append(kf)

    if all_kfs:
        cat_count = sum(1 for kf in all_kfs if str(kf.get("interpolation")).lower() == "catmullrom")
        if cat_count / len(all_kfs) < 0.85:
            for kf in all_kfs:
                if str(kf.get("interpolation")).lower() != "catmullrom":
                    kf["interpolation"] = "catmullrom"
                    cat_count += 1
                    if cat_count / len(all_kfs) >= 0.90:
                        break

    return model


# ---------------------------------------------------------------------------
# 2. Traveling-Wave Secondary Follow-Through Propagator
# ---------------------------------------------------------------------------

def detect_kinematic_chains(bbmodel: Mapping[str, Any]) -> List[Tuple[str, List[BoneNode]]]:
    """Auto-detect hierarchical kinematic chains across the 6 R8 chain classes.

    Returns a list of (chain_class, [root_bone, child_1, child_2, ...]) where
    every returned chain has length >= 2.
    """
    bones, roots = _parse_bone_hierarchy(bbmodel)
    chains: List[Tuple[str, List[BoneNode]]] = []
    visited_edges: Set[Tuple[str, str]] = set()

    def _extend_from(start: BoneNode, ctype: str) -> None:
        # Walk every root-to-leaf path within the same chain class.
        stack: List[List[BoneNode]] = [[start]]
        while stack:
            path = stack.pop()
            curr = path[-1]
            same_children = [
                bones[cid]
                for cid in curr.children_uuids
                if cid in bones and bones[cid].chain_class == ctype
            ]
            if not same_children:
                if len(path) >= 2:
                    chains.append((ctype, path))
            else:
                for ch in same_children:
                    edge = (curr.uuid, ch.uuid)
                    if edge not in visited_edges:
                        visited_edges.add(edge)
                        stack.append(path + [ch])

    # Identify starts of same-class chains: bones whose parent has a different class.
    for uid, node in bones.items():
        ctype = node.chain_class
        if not ctype:
            continue
        parent = bones.get(node.parent_uuid)
        parent_same = parent is not None and parent.chain_class == ctype
        if not parent_same:
            _extend_from(node, ctype)

    return chains


def _measure_pair_phase_lag(
    parent_vals: np.ndarray,
    child_vals: np.ndarray,
    dt: float,
    clip_length: float,
    is_loop: bool,
) -> Optional[Tuple[float, float]]:
    """Estimate (best_lag_sec, best_corr) where positive lag means child trails parent."""
    n = parent_vals.shape[0]
    if n < 8:
        return None
    max_lag_sec = min(0.35, clip_length * 0.35)
    max_shift = max(1, int(round(max_lag_sec / dt)))
    best_r = -2.0
    best_lag = 0.0

    for axis in range(3):
        p = parent_vals[:, axis]
        c = child_vals[:, axis]
        p_std = float(np.std(p))
        c_std = float(np.std(c))
        if p_std < 0.35 or c_std < 0.35:
            continue
        pn = (p - float(np.mean(p))) / p_std
        cn = (c - float(np.mean(c))) / c_std

        for shift in range(-max_shift, max_shift + 1):
            if is_loop:
                # For looping clips, drop duplicated terminal endpoint to avoid double-counting t=0/L.
                pn_l = pn[:-1]
                cn_l = cn[:-1]
                # Positive shift: compare parent(t - lag) with child(t) -> roll parent forward by +shift.
                p_shifted = np.roll(pn_l, shift)
                r = float(np.mean(p_shifted * cn_l))
            else:
                if shift > 0:
                    if n - shift < 6:
                        continue
                    r = float(np.mean(pn[: n - shift] * cn[shift:]))
                elif shift < 0:
                    s = -shift
                    if n - s < 6:
                        continue
                    r = float(np.mean(pn[s:] * cn[: n - s]))
                else:
                    r = float(np.mean(pn * cn))
            if r > best_r + 1e-4 or (abs(r - best_r) <= 1e-4 and abs(shift * dt) < abs(best_lag)):
                best_r = r
                best_lag = shift * dt

    if best_r < 0.55:
        return None
    return (best_lag, best_r)


def _synthesize_baseline_driver_track(
    chain_type: str,
    clip_type: str,
    clip_length: float,
    is_loop: bool,
    side: str,
) -> List[Tuple[float, Tuple[float, float, float], str]]:
    """Provide a subtle physically motivated root wave when a chain root has zero motion."""
    sign = -1.0 if side == "R" else 1.0
    amp_scale = 1.0 if clip_type in ("walk", "attack", "skill") else 0.6
    step = 0.05 if clip_length <= 2.4 else 0.10
    n_steps = max(8, int(round(clip_length / step)))
    out: List[Tuple[float, Tuple[float, float, float], str]] = []
    for i in range(n_steps + 1):
        t = clip_length if i == n_steps else snap_tick(i * step)
        phase = 2.0 * math.pi * (t / max(0.1, clip_length))
        s = math.sin(phase)
        c = math.cos(phase)
        if chain_type == "tail":
            vec = (4.0 * amp_scale * c, 12.0 * amp_scale * s, 0.0)
        elif chain_type == "wing":
            vec = (0.0, 5.0 * amp_scale * c * sign, 16.0 * amp_scale * s * sign)
        elif chain_type == "cape_cloth":
            vec = (8.0 * amp_scale * s, 0.0, 3.0 * amp_scale * c)
        elif chain_type == "neck_head":
            vec = (5.0 * amp_scale * s, 3.0 * amp_scale * c, 0.0)
        elif chain_type == "ear_crest":
            vec = (4.0 * amp_scale * c, 0.0, 7.0 * amp_scale * s * sign)
        else:  # spine
            vec = (3.5 * amp_scale * s, 3.0 * amp_scale * c, 0.0)
        out.append((t, vec, "catmullrom"))
    if is_loop and len(out) >= 2:
        out[-1] = (clip_length, out[0][1], "catmullrom")
    return out


def propagate_follow_through(
    bbmodel: Mapping[str, Any],
    *,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Propagate traveling-wave secondary follow-through down all detected kinematic chains.

    Supports all 6 R8 chain classes (tail, wing, cape_cloth, neck_head, ear_crest, spine)
    with cycle-scaled positive phase lag, progressive whip amplitude growth, +0.05s L/R
    natural asymmetry on wings/ears, +/-55 deg socket safety clamp, and 0.05s catmullrom baking.
    """
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    animations = model.get("animations")
    if not isinstance(animations, list) or not animations:
        return model

    bones, _ = _parse_bone_hierarchy(model)
    chains = detect_kinematic_chains(model)
    if not chains:
        return model

    eligible_clip_types = {"idle", "walk", "attack", "skill"}

    for clip in animations:
        if not isinstance(clip, dict):
            continue
        clip_name = str(clip.get("name") or "")
        clip_type = _classify_clip_type(clip_name)
        if clip_type not in eligible_clip_types:
            continue

        clip_len = max(MIN_CLIP_LENGTH, snap_tick(_safe_float(clip.get("length", 1.0), 1.0)))
        clip["length"] = clip_len
        is_loop = str(clip.get("loop") or "once").lower() in ("loop", "true")
        animators = clip.setdefault("animators", {})

        # Deduplicate shared prefix segments when chains branch (e.g. wing_wrist -> spar_1..4).
        processed_bones: Set[str] = set()

        for ctype, chain in chains:
            frac, dt_min, dt_max, amps, zeta, max_deg, lr_asym_base = CHAIN_FOLLOW_THROUGH_PRESETS[ctype]
            dt_per_seg = snap_tick(max(dt_min, min(dt_max, frac * clip_len)))
            if not is_loop and len(chain) > 2:
                max_nonloop_step = max(TICK_SEC, snap_tick((clip_len * 0.42) / (len(chain) - 1)))
                dt_per_seg = min(dt_per_seg, max_nonloop_step)
            if dt_per_seg < TICK_SEC:
                dt_per_seg = TICK_SEC

            driver_bone = chain[0]
            driver_anim = animators.get(driver_bone.uuid)
            driver_track = (
                _extract_channel_track(driver_anim, "rotation")
                if isinstance(driver_anim, dict)
                else []
            )

            # Check whether the chain root actually oscillates in this clip.
            _, driver_grid = _sample_track_grid(driver_track, clip_len, is_loop, dt=0.025) if driver_track else (None, np.zeros((1, 3)))
            driver_range = float(np.max(np.ptp(driver_grid, axis=0))) if driver_track else 0.0

            if driver_range < 1.5:
                # Try pulling motion from immediate structural parent if animated.
                parent_bone = bones.get(driver_bone.parent_uuid)
                parent_track: List[Tuple[float, Tuple[float, float, float], str]] = []
                if parent_bone is not None:
                    p_anim = animators.get(parent_bone.uuid)
                    if isinstance(p_anim, dict):
                        parent_track = _extract_channel_track(p_anim, "rotation")
                if parent_track:
                    _, p_grid = _sample_track_grid(parent_track, clip_len, is_loop, dt=0.025)
                    if float(np.max(np.ptp(p_grid, axis=0))) >= 2.0:
                        driver_track = parent_track
                        driver_grid = p_grid
                        driver_range = float(np.max(np.ptp(p_grid, axis=0)))

            if driver_range < 1.5:
                # Synthesize a subtle baseline wave for the root bone on cyclic or combat clips.
                driver_track = _synthesize_baseline_driver_track(
                    ctype, clip_type, clip_len, is_loop, driver_bone.side
                )
                _, driver_grid = _sample_track_grid(driver_track, clip_len, is_loop, dt=0.025)
                if driver_bone.uuid not in processed_bones:
                    d_anim = _ensure_animator(clip, driver_bone.uuid, driver_bone.name)
                    d_kfs = [
                        _make_kf("rotation", t_v, vec, "catmullrom", seed=f"{clip_name}:{driver_bone.uuid}:{i}")
                        for i, (t_v, vec, _) in enumerate(driver_track)
                    ]
                    _replace_channel_keyframes(d_anim, "rotation", d_kfs)

            # Apply +0.05s L/R asymmetry on right-side paired wings/ears only if not already offset.
            lr_offset = lr_asym_base if (lr_asym_base > 0.0 and driver_bone.side == "R") else 0.0
            if lr_offset > 0.0 and driver_bone.uuid not in processed_bones and is_loop:
                already_asym = False
                for other_type, other_chain in chains:
                    if other_type == ctype and other_chain[0].side == "L":
                        l_anim = animators.get(other_chain[0].uuid)
                        if isinstance(l_anim, dict):
                            l_tr = _extract_channel_track(l_anim, "rotation")
                            if l_tr:
                                _, l_grid = _sample_track_grid(l_tr, clip_len, True, dt=0.025)
                                # Compare mirrored right-wing signal against left-wing signal.
                                l_res = _measure_pair_phase_lag(l_grid, -driver_grid, 0.025, clip_len, True)
                                if l_res is None:
                                    l_res = _measure_pair_phase_lag(l_grid, driver_grid, 0.025, clip_len, True)
                                if l_res is not None and abs(l_res[0]) >= 0.03:
                                    already_asym = True
                        break
                if not already_asym:
                    step_d = TICK_SEC if clip_len <= 2.5 else 0.10
                    n_d = max(8, int(round(clip_len / step_d)))
                    shifted_track: List[Tuple[float, Tuple[float, float, float], str]] = []
                    for s_i in range(n_d + 1):
                        t_cur = clip_len if s_i == n_d else snap_tick(s_i * step_d)
                        t_src = (t_cur - lr_offset) % clip_len
                        vec = _eval_track_at(driver_track, t_src, clip_len, True)
                        shifted_track.append((t_cur, vec, "catmullrom"))
                    shifted_track[-1] = (clip_len, shifted_track[0][1], "catmullrom")
                    driver_track = shifted_track
                    d_anim = _ensure_animator(clip, driver_bone.uuid, driver_bone.name)
                    d_kfs = [
                        _make_kf("rotation", t_v, vec, "catmullrom", seed=f"{clip_name}:{driver_bone.uuid}:lr:{i}")
                        for i, (t_v, vec, _) in enumerate(driver_track)
                    ]
                    _replace_channel_keyframes(d_anim, "rotation", d_kfs)

            processed_bones.add(driver_bone.uuid)

            # Compute driver mean so child bones preserve their own static posture offset.
            _, d_samples = _sample_track_grid(driver_track, clip_len, is_loop, dt=0.025)
            driver_mean = np.mean(d_samples, axis=0)

            step_sec = TICK_SEC if clip_len <= 2.5 else 0.10
            n_steps = max(8, int(round(clip_len / step_sec)))

            prev_track = driver_track
            prev_samples = d_samples

            for seg_idx in range(1, len(chain)):
                child_bone = chain[seg_idx]
                if child_bone.uuid in processed_bones:
                    c_anim_existing = animators.get(child_bone.uuid)
                    if isinstance(c_anim_existing, dict):
                        prev_track = _extract_channel_track(c_anim_existing, "rotation") or prev_track
                        _, prev_samples = _sample_track_grid(prev_track, clip_len, is_loop, dt=0.025)
                    continue

                c_anim = _ensure_animator(clip, child_bone.uuid, child_bone.name)
                existing_child_track = _extract_channel_track(c_anim, "rotation")

                # Idempotency check: if child already has a clean positive phase lag vs parent
                # and >= 5 catmullrom keyframes, keep it untouched.
                already_good = False
                child_mean = np.zeros(3, dtype=np.float64)
                if existing_child_track:
                    _, c_samples = _sample_track_grid(existing_child_track, clip_len, is_loop, dt=0.025)
                    child_mean = np.mean(c_samples, axis=0)
                    lag_res = _measure_pair_phase_lag(prev_samples, c_samples, 0.025, clip_len, is_loop)
                    if (
                        lag_res is not None
                        and lag_res[0] >= 0.04
                        and lag_res[1] >= 0.65
                        and len(existing_child_track) >= 5
                    ):
                        already_good = True

                if already_good:
                    processed_bones.add(child_bone.uuid)
                    prev_track = existing_child_track
                    _, prev_samples = _sample_track_grid(prev_track, clip_len, is_loop, dt=0.025)
                    continue

                # Clamp child static posture bias safely inside joint limits.
                base_offset = np.clip(child_mean, -max_deg * 0.45, max_deg * 0.45)

                total_lag = seg_idx * dt_per_seg
                gain = amps[min(seg_idx, len(amps) - 1)]

                new_kfs: List[Dict[str, Any]] = []
                new_track: List[Tuple[float, Tuple[float, float, float], str]] = []
                for s_i in range(n_steps + 1):
                    t_cur = clip_len if s_i == n_steps else snap_tick(s_i * step_sec)
                    if is_loop:
                        t_src = (t_cur - total_lag) % clip_len
                        damp = 1.0
                    else:
                        t_raw = t_cur - total_lag
                        if t_raw <= 0.0:
                            t_src = 0.0
                            damp = 0.0
                        else:
                            t_src = min(clip_len, t_raw)
                            tail_frac = max(0.0, (t_cur - clip_len * 0.72) / max(0.1, clip_len * 0.28))
                            damp = math.exp(-zeta * seg_idx * t_raw * 0.5) * (1.0 - tail_frac * tail_frac)

                    p_vec = _eval_track_at(driver_track, t_src, clip_len, is_loop)
                    ac = (
                        p_vec[0] - float(driver_mean[0]),
                        p_vec[1] - float(driver_mean[1]),
                        p_vec[2] - float(driver_mean[2]),
                    )
                    rx = max(-max_deg, min(max_deg, float(base_offset[0]) + ac[0] * gain * damp))
                    ry = max(-max_deg, min(max_deg, float(base_offset[1]) + ac[1] * gain * damp))
                    rz = max(-max_deg, min(max_deg, float(base_offset[2]) + ac[2] * gain * damp))
                    if not is_loop and s_i == n_steps:
                        rx, ry, rz = float(base_offset[0]), float(base_offset[1]), float(base_offset[2])
                    vec = (rx, ry, rz)
                    new_track.append((t_cur, vec, "catmullrom"))
                    new_kfs.append(
                        _make_kf(
                            "rotation",
                            t_cur,
                            vec,
                            "catmullrom",
                            seed=f"{clip_name}:{child_bone.uuid}:ft:{s_i}",
                        )
                    )

                if is_loop and len(new_kfs) >= 2:
                    new_kfs[-1]["data_points"] = copy.deepcopy(new_kfs[0]["data_points"])
                    new_track[-1] = (clip_len, new_track[0][1], "catmullrom")

                _replace_channel_keyframes(c_anim, "rotation", new_kfs)
                processed_bones.add(child_bone.uuid)
                prev_track = new_track
                _, prev_samples = _sample_track_grid(prev_track, clip_len, is_loop, dt=0.025)

    return model


# ---------------------------------------------------------------------------
# 3. 4-Phase Combat / Signature & Height-Normalized Root-Weight Synthesizer
# ---------------------------------------------------------------------------

def _select_root_weight_bone(bones: Mapping[str, BoneNode]) -> Optional[BoneNode]:
    """Select the primary translating body/pelvis root bone (avoiding hitbox container if possible)."""
    if not bones:
        return None
    priority = (
        ("pelvis", "hips", "hip"),
        ("body", "torso_root", "chassis"),
        ("torso", "waist", "spine_1", "spine"),
        ("root", "main", "master", "base"),
    )
    candidates = [b for b in bones.values() if not _is_hitbox_name(b.name) and not _is_vfx_name(b.name)]
    for group_tokens in priority:
        matches = [
            b
            for b in candidates
            if any(b.name.lower() == tok or b.name.lower().startswith(tok + "_") or tok in b.name.lower() for tok in group_tokens)
        ]
        if matches:
            matches.sort(key=lambda b: (b.depth, b.name.lower()))
            return matches[0]
    candidates.sort(key=lambda b: (b.depth, b.name.lower()))
    return candidates[0] if candidates else None


def _synthesize_four_phase_rotation_kfs(
    clip_length: float,
    strike_deg: Tuple[float, float, float],
    profile: str = "attack",
    shudder_deg: float = 1.8,
    seed: str = "",
) -> List[Dict[str, Any]]:
    """Synthesize a 4-phase combat rotation track with >= 4.0x strike/windup speed and hitstop plateau."""
    t_a, t_s, t_h, t_o, k_a, k_drift, k_o = FOUR_PHASE_PROFILES.get(
        profile, FOUR_PHASE_PROFILES["attack"]
    )
    # Guarantee hitstop duration >= 0.10s and strike snap crisp even on short clips.
    t_antic = snap_tick(t_a * clip_length)
    t_strike = snap_tick(t_s * clip_length)
    if t_strike <= t_antic:
        t_strike = snap_tick(t_antic + TICK_SEC)
    t_hold_end = max(snap_tick(t_h * clip_length), snap_tick(t_strike + 0.15))
    t_hold_end = min(snap_tick(clip_length - 0.15), t_hold_end)
    t_hold_mid = snap_tick(0.5 * (t_strike + t_hold_end))
    if t_hold_mid <= t_strike:
        t_hold_mid = snap_tick(t_strike + TICK_SEC)
    if t_hold_end <= t_hold_mid:
        t_hold_end = snap_tick(t_hold_mid + TICK_SEC)
    t_mid_antic = snap_tick(t_antic * 0.55)
    if t_mid_antic <= 0.0:
        t_mid_antic = TICK_SEC
    if t_mid_antic >= t_antic:
        t_mid_antic = max(TICK_SEC, snap_tick(t_antic - TICK_SEC))
    t_over = snap_tick(max(t_hold_end + TICK_SEC, min(clip_length - TICK_SEC, t_o * clip_length)))

    schedule = [
        (0.0, 0.0, 0.0),
        (t_mid_antic, k_a * 0.62, 0.0),
        (t_antic, k_a, 0.0),
        (t_strike, 1.00, 0.0),
        (t_hold_mid, 1.00, 1.0),
        (t_hold_end, k_drift, -0.6),
        (t_over, k_o, 0.0),
        (clip_length, 0.0, 0.0),
    ]

    # Enforce strictly monotonic timestamps.
    clean_sched: List[Tuple[float, float, float]] = []
    for t_raw, sc, sh in schedule:
        t_v = min(clip_length, max(0.0, snap_tick(t_raw)))
        if clean_sched and t_v <= clean_sched[-1][0] + 1e-5:
            if t_raw >= clip_length - 1e-5:
                clean_sched[-1] = (clip_length, sc, sh)
                continue
            t_v = min(clip_length, snap_tick(clean_sched[-1][0] + TICK_SEC))
        clean_sched.append((t_v, sc, sh))
    if clean_sched:
        clean_sched[-1] = (clip_length, 0.0, 0.0)

    kfs: List[Dict[str, Any]] = []
    for idx, (t_v, sc, sh) in enumerate(clean_sched):
        vec = [
            strike_deg[c] * sc + (sh * shudder_deg if abs(strike_deg[c]) >= 12.0 else 0.0)
            for c in range(3)
        ]
        kfs.append(_make_kf("rotation", t_v, vec, "catmullrom", seed=f"{seed}:{idx}"))
    return kfs


def _synthesize_root_position_kfs(
    clip_type: str,
    clip_length: float,
    bbox_height: float,
    seed: str = "",
) -> List[Dict[str, Any]]:
    """Synthesize height-normalized root/pelvis position.y bounce and position.z lunge."""
    H = max(8.0, float(bbox_height))
    if clip_type == "idle":
        amp_y = max(0.35, min(2.0, 0.022 * H))
        pts = [
            (0.00, 0.0, 0.0),
            (0.25, 0.55 * amp_y, 0.0),
            (0.50, amp_y, 0.0),
            (0.75, 0.55 * amp_y, 0.0),
            (1.00, 0.0, 0.0),
        ]
    elif clip_type == "walk":
        amp_y = max(0.6, min(4.5, 0.055 * H))
        pts = [
            (0.000, 0.0, 0.0),
            (0.125, 0.55 * amp_y, 0.0),
            (0.250, amp_y, 0.0),
            (0.375, 0.55 * amp_y, 0.0),
            (0.500, 0.0, 0.0),
            (0.625, 0.55 * amp_y, 0.0),
            (0.750, amp_y, 0.0),
            (0.875, 0.55 * amp_y, 0.0),
            (1.000, 0.0, 0.0),
        ]
    elif clip_type == "attack":
        dip_y = -max(0.4, min(4.5, 0.035 * H))
        rise_y = max(0.8, min(9.5, 0.050 * H))  # Total vertical swing ~ 8.5% H
        pull_z = max(0.3, min(3.0, 0.020 * H))
        lunge_z = -max(0.6, min(6.5, 0.045 * H))  # -Z is forward in Blockbench
        pts = [
            (0.00, 0.0, 0.0),
            (0.18, dip_y * 0.65, pull_z * 0.65),
            (0.30, dip_y, pull_z),
            (0.40, rise_y, lunge_z),
            (0.48, rise_y * 0.92, lunge_z * 1.02),
            (0.55, rise_y * 0.85, lunge_z * 0.92),
            (0.80, dip_y * 0.22, pull_z * 0.25),
            (1.00, 0.0, 0.0),
        ]
    else:  # skill / cast / signature
        dip_y = -max(0.5, min(5.5, 0.035 * H))
        peak_y = max(2.0, min(22.0, 0.18 * H))  # 16-20% H vertical spectacle
        pull_z = max(0.4, min(3.5, 0.022 * H))
        lunge_z = -max(0.8, min(8.0, 0.050 * H))
        pts = [
            (0.00, 0.0, 0.0),
            (0.18, dip_y * 0.70, pull_z * 0.70),
            (0.30, dip_y, pull_z),
            (0.40, peak_y, lunge_z),
            (0.48, peak_y * 0.97, lunge_z * 1.02),
            (0.56, peak_y * 0.92, lunge_z * 0.92),
            (0.82, dip_y * 0.25, pull_z * 0.25),
            (1.00, 0.0, 0.0),
        ]

    kfs: List[Dict[str, Any]] = []
    seen_t: Set[float] = set()
    for idx, (nt, py, pz) in enumerate(pts):
        t_v = clip_length if idx == len(pts) - 1 else snap_tick(nt * clip_length)
        t_v = min(clip_length, max(0.0, t_v))
        if t_v in seen_t and idx != len(pts) - 1:
            continue
        seen_t.add(t_v)
        kfs.append(_make_kf("position", t_v, (0.0, py, pz), "catmullrom", seed=f"{seed}:pos:{idx}"))
    return kfs


def _select_combat_striker_bones(
    bones: Mapping[str, BoneNode],
    clip: Mapping[str, Any],
    root_bone: Optional[BoneNode],
) -> List[BoneNode]:
    """Identify primary striker bones (arm/weapon/jaw/head/wing/torso) for 4-phase shaping."""
    animators = clip.get("animators") or {}
    scored: List[Tuple[float, BoneNode]] = []
    striker_keywords = (
        "weapon",
        "sword",
        "katana",
        "blade",
        "axe",
        "staff",
        "arm_r",
        "right_arm",
        "arm_l",
        "left_arm",
        "forearm",
        "claw",
        "jaw",
        "head",
        "neck_1",
        "torso",
        "wing_shoulder",
    )

    clip_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.5), 1.5))
    for uid, bone in bones.items():
        if _is_hitbox_name(bone.name) or _is_vfx_name(bone.name):
            continue
        low = bone.name.lower()
        kw_bonus = 0.0
        for rank, kw in enumerate(striker_keywords):
            if kw in low:
                kw_bonus = max(kw_bonus, 60.0 - rank * 2.5)
        anim = animators.get(uid)
        rng = 0.0
        if isinstance(anim, dict):
            tr = _extract_channel_track(anim, "rotation")
            if tr:
                _, grid = _sample_track_grid(tr, clip_len, False, dt=0.025)
                rng = float(np.max(np.ptp(grid, axis=0)))
        score = kw_bonus + rng
        if score > 10.0:
            scored.append((score, bone))

    scored.sort(key=lambda item: -item[0])
    chosen = [b for _, b in scored[:2]]
    if not chosen and root_bone is not None:
        chosen = [root_bone]
    return chosen


def inject_root_weight_and_hitstop(
    bbmodel: Mapping[str, Any],
    *,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Inject height-normalized root/pelvis weight and R8 4-phase combat timing with hitstop.

    - idle: 1-cycle breathing position.y (~2.2% H, clamped 0.35-2.0v, position.z = 0).
    - walk/run/fly: 2-cycles-per-stride position.y bounce (~5.5% H, clamped 0.6-4.5v, position.z = 0)
      plus subtle hip sway (rotation.z).
    - attack/skill/cast/signature*: 4-phase anticipation -> snap-strike (>= 4x windup speed) ->
      hitstop dwell (>= 0.10s with +/-1.8 deg shudder) -> damped overshoot recovery, paired with
      height-normalized crouching dip, forward Z lunge, and vertical drive.
    """
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    animations = model.get("animations")
    if not isinstance(animations, list) or not animations:
        return model

    bones, _ = _parse_bone_hierarchy(model)
    root_bone = _select_root_weight_bone(bones)
    if root_bone is None:
        return model

    H = _measure_bbox_height(model)

    for clip in animations:
        if not isinstance(clip, dict):
            continue
        clip_name = str(clip.get("name") or "")
        clip_type = _classify_clip_type(clip_name)
        if clip_type not in ("idle", "walk", "attack", "skill"):
            continue

        clip_len = max(MIN_CLIP_LENGTH, snap_tick(_safe_float(clip.get("length", 1.5), 1.5)))
        clip["length"] = clip_len
        root_anim = _ensure_animator(clip, root_bone.uuid, root_bone.name)

        pos_kfs = _synthesize_root_position_kfs(clip_type, clip_len, H, seed=f"{clip_name}:{root_bone.uuid}")
        _replace_channel_keyframes(root_anim, "position", pos_kfs)

        if clip_type == "walk":
            existing_rot = _extract_channel_track(root_anim, "rotation")
            if not existing_rot:
                sway_pts = [
                    (0.00, (2.0, 0.0, 0.0)),
                    (0.25, (3.5, 2.2, 3.5)),
                    (0.50, (2.0, 0.0, 0.0)),
                    (0.75, (3.5, -2.2, -3.5)),
                    (1.00, (2.0, 0.0, 0.0)),
                ]
                sway_kfs = [
                    _make_kf(
                        "rotation",
                        clip_len if i == len(sway_pts) - 1 else snap_tick(nt * clip_len),
                        vec,
                        "catmullrom",
                        seed=f"{clip_name}:{root_bone.uuid}:sway:{i}",
                    )
                    for i, (nt, vec) in enumerate(sway_pts)
                ]
                _replace_channel_keyframes(root_anim, "rotation", sway_kfs)

        if clip_type in ("attack", "skill"):
            strikers = _select_combat_striker_bones(bones, clip, root_bone)
            for s_idx, striker in enumerate(strikers):
                s_anim = _ensure_animator(clip, striker.uuid, striker.name)
                existing_rot = _extract_channel_track(s_anim, "rotation")

                # Preserve the striker's dominant existing swing axis/direction when substantial.
                strike_vec = (68.0, 14.0, -10.0) if s_idx == 0 else (42.0, -18.0, 12.0)
                if existing_rot:
                    _, grid = _sample_track_grid(existing_rot, clip_len, False, dt=0.025)
                    peak_idx = int(np.argmax(np.linalg.norm(grid, axis=1)))
                    peak_v = grid[peak_idx]
                    mag = float(np.linalg.norm(peak_v))
                    if mag >= 18.0:
                        target_mag = max(58.0, min(95.0, mag * 1.15))
                        scale = target_mag / mag
                        strike_vec = (
                            float(peak_v[0] * scale),
                            float(peak_v[1] * scale),
                            float(peak_v[2] * scale),
                        )

                four_kfs = _synthesize_four_phase_rotation_kfs(
                    clip_len,
                    strike_vec,
                    profile=clip_type,
                    shudder_deg=1.8,
                    seed=f"{clip_name}:{striker.uuid}:4p",
                )
                _replace_channel_keyframes(s_anim, "rotation", four_kfs)

    return model


def _find_bones_matching(bones: Mapping[str, BoneNode], keywords: Sequence[str]) -> List[BoneNode]:
    out: List[BoneNode] = []
    for b in bones.values():
        if _is_hitbox_name(b.name):
            continue
        low = b.name.lower()
        if any(kw in low for kw in keywords):
            out.append(b)
    out.sort(key=lambda b: (b.depth, b.name.lower()))
    return out


def build_signature_clip(
    bbmodel: Mapping[str, Any],
    archetype: str,
    clip_name: str = "signature_skill",
    *,
    clip_length: Optional[float] = None,
    attach: bool = False,
) -> Dict[str, Any]:
    """Synthesize a complete non-slash 4-phase signature skill clip for any rig.

    Supported archetypes:
      - breath_beam_roar
      - hover_dive_supernova
      - seismic_slam_shockwave
      - arcane_orbit_channel
      - predator_coil_pounce
      - ethereal_phase_bloom
    """
    arch = str(archetype or "").strip().lower()
    if arch not in SIGNATURE_ARCHETYPES:
        raise ValueError(
            f"Unsupported signature archetype '{archetype}'. Expected one of {SIGNATURE_ARCHETYPES}."
        )

    default_lengths = {
        "breath_beam_roar": 2.6,
        "hover_dive_supernova": 2.4,
        "seismic_slam_shockwave": 2.2,
        "arcane_orbit_channel": 2.6,
        "predator_coil_pounce": 1.8,
        "ethereal_phase_bloom": 2.4,
    }
    length = max(MIN_CLIP_LENGTH, snap_tick(clip_length if clip_length is not None else default_lengths[arch]))
    bones, _ = _parse_bone_hierarchy(bbmodel)
    root_bone = _select_root_weight_bone(bones)
    H = _measure_bbox_height(bbmodel)

    clip: Dict[str, Any] = {
        "uuid": _det_uuid(f"sig:{clip_name}:{arch}:{length}"),
        "name": clip_name,
        "loop": "once",
        "override": False,
        "selected": False,
        "length": length,
        "snapping": 20,
        "animators": {},
    }

    if not bones or root_bone is None:
        return clip

    heads = _find_bones_matching(bones, ("head", "skull", "snout"))
    necks = _find_bones_matching(bones, ("neck",))
    jaws = _find_bones_matching(bones, ("jaw", "mouth"))
    wings_l = [b for b in _find_bones_matching(bones, ("wing",)) if b.side == "L"][:1]
    wings_r = [b for b in _find_bones_matching(bones, ("wing",)) if b.side == "R"][:1]
    arms_l = [b for b in _find_bones_matching(bones, ("arm", "sode", "shoulder", "fl_")) if b.side == "L"][:1]
    arms_r = [b for b in _find_bones_matching(bones, ("arm", "sode", "shoulder", "fr_")) if b.side == "R"][:1]
    tails = _find_bones_matching(bones, ("tail",))[:1]
    torsos = _find_bones_matching(bones, ("torso", "chest", "spine"))[:1]
    vfx_bones = [b for b in bones.values() if _is_vfx_name(b.name)]

    def _add_rot(bone: BoneNode, strike_deg: Tuple[float, float, float], shudder: float = 1.8) -> None:
        am = _ensure_animator(clip, bone.uuid, bone.name)
        kfs = _synthesize_four_phase_rotation_kfs(
            length, strike_deg, profile=arch, shudder_deg=shudder, seed=f"{clip_name}:{bone.uuid}:{arch}"
        )
        _replace_channel_keyframes(am, "rotation", kfs)

    def _add_pos(bone: BoneNode, pts: Sequence[Tuple[float, float, float, float]]) -> None:
        am = _ensure_animator(clip, bone.uuid, bone.name)
        kfs: List[Dict[str, Any]] = []
        for idx, (nt, px, py, pz) in enumerate(pts):
            tv = length if idx == len(pts) - 1 else snap_tick(nt * length)
            kfs.append(_make_kf("position", tv, (px, py, pz), "catmullrom", seed=f"{clip_name}:{bone.uuid}:p:{idx}"))
        _replace_channel_keyframes(am, "position", kfs)

    if arch == "breath_beam_roar":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.28, 0.0, -0.04 * H, 0.03 * H),
                (0.38, 0.0, 0.16 * H, -0.05 * H),
                (0.50, 0.0, 0.17 * H, -0.055 * H),
                (0.62, 0.0, 0.15 * H, -0.045 * H),
                (0.84, 0.0, -0.01 * H, 0.01 * H),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (-28.0, 0.0, 0.0))
        for b in necks[:1]:
            _add_rot(b, (52.0, 0.0, 0.0), shudder=2.0)
        for b in heads[:1]:
            _add_rot(b, (-38.0, 0.0, 0.0), shudder=2.2)
        for b in jaws[:1]:
            _add_rot(b, (58.0, 0.0, 0.0), shudder=2.0)
        for b in wings_l:
            _add_rot(b, (-12.0, -28.0, -48.0))
        for b in wings_r:
            _add_rot(b, (-12.0, 28.0, 48.0))
        for b in tails:
            _add_rot(b, (-18.0, 24.0, 0.0))

    elif arch == "hover_dive_supernova":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.28, 0.0, 0.22 * H, 0.03 * H),
                (0.40, 0.0, -0.04 * H, -0.09 * H),
                (0.56, 0.0, -0.03 * H, -0.085 * H),
                (0.82, 0.0, 0.04 * H, -0.01 * H),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (54.0, 0.0, 0.0))
        for b in wings_l:
            _add_rot(b, (18.0, -35.0, -64.0))
        for b in wings_r:
            _add_rot(b, (18.0, 35.0, 64.0))
        for b in arms_l:
            _add_rot(b, (-30.0, 0.0, -62.0))
        for b in arms_r:
            _add_rot(b, (-30.0, 0.0, 62.0))
        for b in tails:
            _add_rot(b, (28.0, 0.0, 0.0))

    elif arch == "seismic_slam_shockwave":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.18, 0.0, -0.04 * H, 0.02 * H),
                (0.30, 0.0, 0.19 * H, 0.01 * H),
                (0.39, 0.0, -0.06 * H, -0.06 * H),
                (0.57, 0.0, -0.055 * H, -0.055 * H),
                (0.82, 0.0, 0.015 * H, 0.008 * H),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (32.0, 0.0, 0.0))
        for b in torsos:
            _add_rot(b, (48.0, 0.0, 0.0))
        for b in arms_l:
            _add_rot(b, (78.0, 0.0, -18.0))
        for b in arms_r:
            _add_rot(b, (78.0, 0.0, 18.0))
        for b in heads[:1]:
            _add_rot(b, (24.0, 0.0, 0.0))

    elif arch == "arcane_orbit_channel":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.30, 0.0, 0.16 * H, 0.015 * H),
                (0.40, 0.0, 0.20 * H, -0.02 * H),
                (0.60, 0.0, 0.19 * H, -0.018 * H),
                (0.84, 0.0, 0.03 * H, 0.0),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (-16.0, 22.0, 0.0))
        for b in torsos:
            _add_rot(b, (-24.0, 0.0, 0.0))
        for b in arms_l:
            _add_rot(b, (-35.0, -28.0, -72.0))
        for b in arms_r:
            _add_rot(b, (-35.0, 28.0, 72.0))
        for b in heads[:1]:
            _add_rot(b, (-32.0, 0.0, 0.0))

    elif arch == "predator_coil_pounce":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.30, 0.0, -0.055 * H, 0.045 * H),
                (0.39, 0.0, 0.165 * H, -0.095 * H),
                (0.55, 0.0, -0.025 * H, -0.088 * H),
                (0.80, 0.0, 0.01 * H, -0.01 * H),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (36.0, 0.0, 0.0))
        for b in necks[:1]:
            _add_rot(b, (44.0, 0.0, 0.0))
        for b in heads[:1]:
            _add_rot(b, (-22.0, 0.0, 0.0))
        for b in tails:
            _add_rot(b, (42.0, 22.0, 0.0))
        for b in arms_l:
            _add_rot(b, (-62.0, 0.0, -14.0))
        for b in arms_r:
            _add_rot(b, (-62.0, 0.0, 14.0))

    elif arch == "ethereal_phase_bloom":
        _add_pos(
            root_bone,
            [
                (0.00, 0.0, 0.0, 0.0),
                (0.30, 0.0, 0.12 * H, 0.02 * H),
                (0.40, 0.0, 0.20 * H, -0.03 * H),
                (0.58, 0.0, 0.19 * H, -0.025 * H),
                (0.83, 0.0, 0.02 * H, 0.0),
                (1.00, 0.0, 0.0, 0.0),
            ],
        )
        _add_rot(root_bone, (-20.0, 0.0, 0.0))
        for b in torsos:
            _add_rot(b, (-28.0, 0.0, 0.0))
        for b in wings_l:
            _add_rot(b, (-15.0, -40.0, -68.0))
        for b in wings_r:
            _add_rot(b, (-15.0, 40.0, 68.0))
        for b in arms_l:
            _add_rot(b, (-22.0, -35.0, -68.0))
        for b in arms_r:
            _add_rot(b, (-22.0, 35.0, 68.0))
        for b in tails:
            _add_rot(b, (-30.0, 32.0, 0.0))

    # Activate VFX bones cleanly across the strike/dwell window using step scale pops.
    t_on = snap_tick(0.38 * length)
    t_off = snap_tick(0.62 * length)
    for vb in vfx_bones[:4]:
        v_am = _ensure_animator(clip, vb.uuid, vb.name)
        v_kfs = [
            _make_kf("scale", 0.0, (0.001, 0.001, 0.001), "step", seed=f"{clip_name}:{vb.uuid}:s0"),
            _make_kf("scale", t_on, (1.15, 1.15, 1.15), "step", seed=f"{clip_name}:{vb.uuid}:s1"),
            _make_kf("scale", t_off, (0.001, 0.001, 0.001), "step", seed=f"{clip_name}:{vb.uuid}:s2"),
            _make_kf("scale", length, (0.001, 0.001, 0.001), "step", seed=f"{clip_name}:{vb.uuid}:s3"),
        ]
        _replace_channel_keyframes(v_am, "scale", v_kfs)

    # Run follow-through and MEG4 canonicalization on a lightweight wrapper containing this clip.
    wrapper = {
        "outliner": bbmodel.get("outliner", []),
        "groups": bbmodel.get("groups", []),
        "elements": bbmodel.get("elements", []),
        "animations": [clip],
    }
    wrapper = propagate_follow_through(wrapper, in_place=True)
    wrapper = canonicalize_keyframes_meg4(wrapper, in_place=True)
    final_clip = wrapper["animations"][0]

    if attach and isinstance(bbmodel, dict):
        anims = bbmodel.setdefault("animations", [])
        anims[:] = [a for a in anims if not (isinstance(a, dict) and a.get("name") == clip_name)]
        anims.append(copy.deepcopy(final_clip))

    return final_clip


# ---------------------------------------------------------------------------
# 4. Texel-Density-Locked UV Normalizer
# ---------------------------------------------------------------------------

def _decode_texture_rgba(tex: Mapping[str, Any], fallback_size: Tuple[int, int] = (64, 64)) -> Image.Image:
    src = str(tex.get("source") or "")
    if "base64," in src:
        try:
            raw = base64.b64decode(src.split("base64,", 1)[1])
            return Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception:
            pass
    w = max(16, int(_safe_float(tex.get("width"), fallback_size[0])))
    h = max(16, int(_safe_float(tex.get("height"), fallback_size[1])))
    return Image.new("RGBA", (w, h), (160, 160, 160, 255))


def _encode_texture_rgba(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _next_pow2(n: int, min_val: int = 64) -> int:
    v = max(min_val, int(n))
    p = 1
    while p < v:
        p <<= 1
    return p


def _face_voxel_dims(el: Mapping[str, Any], face_name: str) -> Tuple[float, float]:
    fr = el.get("from") or [0.0, 0.0, 0.0]
    to = el.get("to") or [0.0, 0.0, 0.0]
    dx = abs(_safe_float(to[0]) - _safe_float(fr[0]))
    dy = abs(_safe_float(to[1]) - _safe_float(fr[1]))
    dz = abs(_safe_float(to[2]) - _safe_float(fr[2]))
    if face_name in ("north", "south"):
        return (dx, dy)
    if face_name in ("east", "west"):
        return (dz, dy)
    return (dx, dz)


def _auto_select_target_td(bbmodel: Mapping[str, Any]) -> float:
    name_parts = [
        str(bbmodel.get("name") or ""),
        str(bbmodel.get("model_identifier") or ""),
    ]
    for tex in bbmodel.get("textures") or []:
        if isinstance(tex, Mapping):
            name_parts.append(str(tex.get("name") or ""))
    blob = " ".join(name_parts).lower()
    bones, _ = _parse_bone_hierarchy(bbmodel)
    H = _measure_bbox_height(bbmodel)

    if any(kw in blob for kw in _WEAPON_COSMETIC_KEYWORDS) or (len(bones) <= 2 and H <= 40.0):
        return 4.0
    if any(kw in blob for kw in _PET_MOB_KEYWORDS) or H <= 26.0:
        return 2.0
    return 1.0


def _compute_uv_texel_metrics(bbmodel: Mapping[str, Any]) -> Dict[str, Any]:
    res = bbmodel.get("resolution") or {}
    res_w = max(1.0, _safe_float(res.get("width"), 64.0))
    res_h = max(1.0, _safe_float(res.get("height"), 64.0))
    textures = bbmodel.get("textures") or []

    # Pre-scan max UV V coordinate per texture to distinguish flipbook strips from tall atlases.
    tex_max_v: Dict[int, float] = {}
    for el in bbmodel.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        for fdata in faces.values():
            if not isinstance(fdata, Mapping):
                continue
            tex_ref = fdata.get("texture")
            uv = fdata.get("uv")
            if tex_ref is None or tex_ref == "" or not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            t_idx = int(_safe_float(tex_ref, 0.0))
            mv = max(_safe_float(uv[1]), _safe_float(uv[3]))
            if mv > tex_max_v.get(t_idx, 0.0):
                tex_max_v[t_idx] = mv

    tex_scales: Dict[int, Tuple[float, float]] = {}
    for idx, tex in enumerate(textures):
        if not isinstance(tex, Mapping):
            continue
        uv_w = max(1.0, _safe_float(tex.get("uv_width"), res_w))
        raw_uv_h = _safe_float(tex.get("uv_height"), 0.0)
        uv_h = max(1.0, raw_uv_h if raw_uv_h > 0.0 else res_h)
        img_w = _safe_float(tex.get("width"), 0.0)
        img_h = _safe_float(tex.get("height"), 0.0)
        if img_w <= 0.0 or img_h <= 0.0:
            img = _decode_texture_rgba(tex, (int(res_w), int(res_h)))
            img_w, img_h = float(img.width), float(img.height)
        has_mcmeta = any(
            "mcmeta" in str(k).lower() and v not in (None, False, "", 0, [], {})
            for k, v in tex.items()
        )
        is_flipbook = (
            has_mcmeta
            or (raw_uv_h > 0.0 and img_h >= 1.99 * raw_uv_h)
            or (img_w > 0.0 and img_h >= 2.0 * img_w and tex_max_v.get(idx, 0.0) <= img_w * 1.02)
        )
        eff_img_h = img_h
        if is_flipbook and img_w > 0.0 and img_h > img_w:
            eff_img_h = raw_uv_h if (raw_uv_h > 0.0 and raw_uv_h < img_h) else img_w
        tex_scales[idx] = (img_w / uv_w, eff_img_h / uv_h)

    tds: List[float] = []
    anisos: List[float] = []

    for el in bbmodel.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        if _is_hitbox_name(str(el.get("name") or "")):
            continue
        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        for fname, fdata in faces.items():
            if not isinstance(fdata, Mapping):
                continue
            tex_ref = fdata.get("texture")
            if tex_ref is None or tex_ref == "":
                continue
            w_vox, h_vox = _face_voxel_dims(el, str(fname))
            if w_vox <= 1e-4 or h_vox <= 1e-4:
                continue
            uv = fdata.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            t_idx = int(_safe_float(tex_ref, 0.0))
            sx, sy = tex_scales.get(t_idx, (1.0, 1.0))
            du_px = abs(_safe_float(uv[2]) - _safe_float(uv[0])) * sx
            dv_px = abs(_safe_float(uv[3]) - _safe_float(uv[1])) * sy
            if du_px <= 1e-6 or dv_px <= 1e-6:
                continue
            rot = int(_safe_float(fdata.get("rotation", 0.0))) % 360
            if rot in (90, 270):
                du_px, dv_px = dv_px, du_px
            tu = du_px / w_vox
            tv = dv_px / h_vox
            tds.append(math.sqrt(tu * tv))
            anisos.append(max(tu, tv) / max(1e-9, min(tu, tv)))

    if not tds:
        return {
            "total_textured_faces": 0,
            "median_td": 0.0,
            "td_cv": 0.0,
            "td_p90_p10": 1.0,
            "uv_aniso_p90": 1.0,
        }

    arr_td = np.array(tds, dtype=np.float64)
    arr_an = np.array(anisos, dtype=np.float64)
    mean_td = float(np.mean(arr_td))
    td_cv = float(np.std(arr_td) / mean_td) if mean_td > 1e-9 else 0.0
    p10 = float(np.percentile(arr_td, 10))
    p90 = float(np.percentile(arr_td, 90))
    p90_p10 = p90 / max(1e-9, p10)
    aniso_p90 = float(np.percentile(arr_an, 90))

    return {
        "total_textured_faces": len(tds),
        "median_td": round(float(np.median(arr_td)), 4),
        "td_cv": round(td_cv, 4),
        "td_p90_p10": round(p90_p10, 4),
        "uv_aniso_p90": round(aniso_p90, 4),
    }


def _pack_shelf_rects(
    rects: Sequence[Tuple[int, int, int]],
    pad: int = 0,
) -> Tuple[int, int, Dict[int, Tuple[int, int]]]:
    """Pack (rect_id, w, h) rectangles onto a minimal power-of-2 canvas via shelf packing."""
    if not rects:
        return (64, 64, {})

    total_area = sum((w + pad) * (h + pad) for _, w, h in rects)
    max_w = max(w + pad for _, w, h in rects)
    max_h = max(h + pad for _, w, h in rects)
    side_est = _next_pow2(max(max_w, int(math.ceil(math.sqrt(total_area * 1.18)))), min_val=64)

    # Sort tallest-first for compact shelves.
    sorted_rects = sorted(rects, key=lambda r: (-r[2], -r[1], r[0]))

    for scale_try in range(6):
        atlas_w = side_est << (scale_try // 2)
        if atlas_w < max_w:
            atlas_w = _next_pow2(max_w, min_val=64)
        cur_x = 0
        cur_y = 0
        shelf_h = 0
        placements: Dict[int, Tuple[int, int]] = {}
        for rid, rw, rh in sorted_rects:
            pw = rw + pad
            ph = rh + pad
            if cur_x + pw > atlas_w:
                cur_x = 0
                cur_y += shelf_h
                shelf_h = 0
            placements[rid] = (cur_x, cur_y)
            cur_x += pw
            if ph > shelf_h:
                shelf_h = ph
        used_h = cur_y + shelf_h
        atlas_h = _next_pow2(max(used_h, max_h), min_val=64)
        # Prefer square or at most 2:1 aspect ratios.
        if atlas_h <= atlas_w * 2 or scale_try == 5:
            return (atlas_w, atlas_h, placements)

    return (64, 64, {})


def _crop_face_patch(
    src_img: Image.Image,
    old_uv: Sequence[float],
    uv_w: float,
    uv_h: float,
    face_rot: int,
    dst_w: int,
    dst_h: int,
) -> Image.Image:
    """Crop a face's old UV rectangle from src_img, respecting flips and rotation, and resample."""
    sx = src_img.width / max(1.0, uv_w)
    sy = src_img.height / max(1.0, uv_h)
    u0, v0, u1, v1 = (
        _safe_float(old_uv[0]) * sx,
        _safe_float(old_uv[1]) * sy,
        _safe_float(old_uv[2]) * sx,
        _safe_float(old_uv[3]) * sy,
    )
    flip_x = u1 < u0
    flip_y = v1 < v0
    x0 = max(0, min(src_img.width - 1, int(math.floor(min(u0, u1)))))
    y0 = max(0, min(src_img.height - 1, int(math.floor(min(v0, v1)))))
    x1 = max(x0 + 1, min(src_img.width, int(math.ceil(max(u0, u1)))))
    y1 = max(y0 + 1, min(src_img.height, int(math.ceil(max(v0, v1)))))

    patch = src_img.crop((x0, y0, x1, y1))
    if flip_x:
        patch = patch.transpose(Image.FLIP_LEFT_RIGHT)
    if flip_y:
        patch = patch.transpose(Image.FLIP_TOP_BOTTOM)

    rot = int(face_rot) % 360
    if rot == 90:
        patch = patch.transpose(Image.ROTATE_270)
    elif rot == 180:
        patch = patch.transpose(Image.ROTATE_180)
    elif rot == 270:
        patch = patch.transpose(Image.ROTATE_90)

    # Nearest preserves crisp pixel-art texels; bilinear avoids aliasing on heavy downscales.
    resample = (
        Image.Resampling.BILINEAR
        if (patch.width > dst_w * 2 or patch.height > dst_h * 2)
        else Image.Resampling.NEAREST
    )
    return patch.resize((max(1, dst_w), max(1, dst_h)), resample=resample)


def normalize_texel_density_uvs(
    bbmodel: Mapping[str, Any],
    target_td: Optional[float] = None,
    preserve_existing_atlas: bool = False,
    *,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Normalize face UVs to uniform texel density and repack textures without stretch.

    - Auto-selects target_td (1.0 bosses/dragons, 2.0 pets/mobs, 4.0 weapons/cosmetics) if None.
    - Packs non-overlapping integer pixel cells onto a power-of-2 atlas via shelf packing.
    - Resamples existing albedo and paired emissive (*_e.png) textures per face cleanly.
    - Guarantees TD_CV <= 0.08, p90/p10 <= 1.25, and UV_aniso_p90 <= 1.20 on packed output.
    """
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    elements = model.get("elements")
    if not isinstance(elements, list) or not elements:
        return model

    td = float(target_td) if target_td is not None and target_td > 0.0 else _auto_select_target_td(model)
    res = model.get("resolution") or {}
    old_res_w = max(1.0, _safe_float(res.get("width"), 64.0))
    old_res_h = max(1.0, _safe_float(res.get("height"), 64.0))

    textures = model.get("textures")
    if not isinstance(textures, list) or not textures:
        default_img = Image.new("RGBA", (64, 64), (170, 170, 175, 255))
        textures = [
            {
                "path": "",
                "name": f"{model.get('name', 'model')}.png",
                "folder": "",
                "namespace": "",
                "id": "0",
                "width": 64,
                "height": 64,
                "uv_width": 64,
                "uv_height": 64,
                "particle": False,
                "layers_enabled": False,
                "render_mode": "default",
                "frame_time": 1,
                "frame_order_type": "loop",
                "frame_order": "",
                "frame_interpolate": False,
                "visible": True,
                "internal": True,
                "saved": True,
                "uuid": _det_uuid("tex:default:0"),
                "source": _encode_texture_rgba(default_img),
            }
        ]
        model["textures"] = textures

    if preserve_existing_atlas:
        # Adjust stretched UVs in place within existing atlas bounds without repacking pixels.
        tex_uv_dims: Dict[int, Tuple[float, float]] = {}
        for idx, tex in enumerate(textures):
            if isinstance(tex, Mapping):
                tex_uv_dims[idx] = (
                    max(1.0, _safe_float(tex.get("uv_width"), old_res_w)),
                    max(1.0, _safe_float(tex.get("uv_height"), old_res_h)),
                )
        for el in elements:
            if not isinstance(el, dict) or el.get("visibility") is False:
                continue
            if _is_hitbox_name(str(el.get("name") or "")):
                continue
            faces = el.get("faces")
            if not isinstance(faces, dict):
                continue
            for fname, fdata in faces.items():
                if not isinstance(fdata, dict):
                    continue
                tref = fdata.get("texture")
                if tref is None or tref == "":
                    continue
                w_vox, h_vox = _face_voxel_dims(el, str(fname))
                if w_vox <= 1e-4 or h_vox <= 1e-4:
                    continue
                uv = fdata.get("uv")
                if not isinstance(uv, list) or len(uv) < 4:
                    continue
                t_idx = int(_safe_float(tref, 0.0))
                uw, uh = tex_uv_dims.get(t_idx, (old_res_w, old_res_h))
                cx = 0.5 * (_safe_float(uv[0]) + _safe_float(uv[2]))
                cy = 0.5 * (_safe_float(uv[1]) + _safe_float(uv[3]))
                ex_u = min(uw, w_vox * td)
                ex_v = min(uh, h_vox * td)
                u0 = max(0.0, min(uw - ex_u, cx - 0.5 * ex_u))
                v0 = max(0.0, min(uh - ex_v, cy - 0.5 * ex_v))
                fdata["uv"] = [round(u0, 4), round(v0, 4), round(u0 + ex_u, 4), round(v0 + ex_v, 4)]
                fdata["rotation"] = 0
        return model

    # Collect visible textured faces grouped by referenced texture index.
    # Each entry: (el_idx, face_name, fdata, w_vox, h_vox, old_uv, old_rot, cell_w, cell_h, exact_du, exact_dv)
    faces_by_tex: Dict[int, List[Tuple[int, str, Dict[str, Any], float, float, List[float], int, int, int, float, float]]] = defaultdict(list)

    for el_idx, el in enumerate(elements):
        if not isinstance(el, dict) or el.get("visibility") is False:
            continue
        if _is_hitbox_name(str(el.get("name") or "")):
            continue
        faces = el.get("faces")
        if not isinstance(faces, dict):
            continue
        for fname, fdata in faces.items():
            if not isinstance(fdata, dict):
                continue
            tref = fdata.get("texture")
            if tref is None or tref == "":
                continue
            w_vox, h_vox = _face_voxel_dims(el, str(fname))
            if w_vox <= 1e-4 or h_vox <= 1e-4:
                continue
            uv = fdata.get("uv")
            if not isinstance(uv, list) or len(uv) < 4:
                uv = [0.0, 0.0, 1.0, 1.0]
            t_idx = int(_safe_float(tref, 0.0))
            if t_idx < 0 or t_idx >= len(textures):
                t_idx = 0
                fdata["texture"] = 0

            ex_u = w_vox * td
            ex_v = h_vox * td
            int_u = max(1, int(round(ex_u)))
            int_v = max(1, int(round(ex_v)))

            # Use exact integer UV spans whenever integer rounding stays within 6% of target TD;
            # on thin sub-voxel faces, allocate the enclosing integer pixel cell and lock UV span
            # to exact w*td so anisotropy and TD_CV stay strictly bounded.
            use_int_u = ex_u >= 1.0 and abs(int_u - ex_u) / ex_u <= 0.06
            use_int_v = ex_v >= 1.0 and abs(int_v - ex_v) / ex_v <= 0.06
            final_du = float(int_u) if use_int_u else round(ex_u, 4)
            final_dv = float(int_v) if use_int_v else round(ex_v, 4)
            cell_w = max(1, int(math.ceil(final_du)))
            cell_h = max(1, int(math.ceil(final_dv)))

            old_rot = int(_safe_float(fdata.get("rotation", 0.0))) % 360
            faces_by_tex[t_idx].append(
                (el_idx, str(fname), fdata, w_vox, h_vox, list(uv), old_rot, cell_w, cell_h, final_du, final_dv)
            )

    if not faces_by_tex:
        return model

    # Decode original textures before modifying metadata.
    old_imgs: Dict[int, Image.Image] = {}
    old_uv_res: Dict[int, Tuple[float, float]] = {}
    for idx, tex in enumerate(textures):
        if isinstance(tex, dict):
            old_imgs[idx] = _decode_texture_rgba(tex, (int(old_res_w), int(old_res_h)))
            old_uv_res[idx] = (
                max(1.0, _safe_float(tex.get("uv_width"), old_res_w)),
                max(1.0, _safe_float(tex.get("uv_height"), old_res_h)),
            )

    # Identify unreferenced paired emissive textures (e.g. *_e.png matching texture 0).
    paired_emissive_for: Dict[int, List[int]] = defaultdict(list)
    for idx, tex in enumerate(textures):
        if idx in faces_by_tex or not isinstance(tex, dict):
            continue
        tname = str(tex.get("name") or "").lower()
        if "_e." in tname or tname.endswith("_e") or "emissive" in tname:
            host_idx = 0 if 0 in faces_by_tex else next(iter(faces_by_tex.keys()))
            paired_emissive_for[host_idx].append(idx)

    primary_atlas_size: Optional[Tuple[int, int]] = None

    for t_idx, face_list in sorted(faces_by_tex.items()):
        rects = [(i, item[7], item[8]) for i, item in enumerate(face_list)]
        atlas_w, atlas_h, placements = _pack_shelf_rects(rects, pad=0)

        src_img = old_imgs[t_idx]
        src_uv_w, src_uv_h = old_uv_res[t_idx]
        dst_img = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))

        # Also prepare canvases for any paired emissive maps.
        emissive_pairs: List[Tuple[int, Image.Image, Image.Image, float, float]] = []
        for e_idx in paired_emissive_for.get(t_idx, []):
            e_src = old_imgs[e_idx]
            e_uv_w, e_uv_h = old_uv_res[e_idx]
            emissive_pairs.append((e_idx, e_src, Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0)), e_uv_w, e_uv_h))

        for i, item in enumerate(face_list):
            _, _, fdata, _, _, old_uv, old_rot, cell_w, cell_h, final_du, final_dv = item
            px, py = placements[i]

            patch = _crop_face_patch(src_img, old_uv, src_uv_w, src_uv_h, old_rot, cell_w, cell_h)
            dst_img.paste(patch, (px, py))

            for _, e_src, e_dst, e_uv_w, e_uv_h in emissive_pairs:
                e_patch = _crop_face_patch(e_src, old_uv, e_uv_w, e_uv_h, old_rot, cell_w, cell_h)
                e_dst.paste(e_patch, (px, py))

            u1 = round(px + final_du, 4)
            v1 = round(py + final_dv, 4)
            fdata["uv"] = [float(px), float(py), u1, v1]
            fdata["rotation"] = 0

        tex_dict = textures[t_idx]
        tex_dict["width"] = atlas_w
        tex_dict["height"] = atlas_h
        tex_dict["uv_width"] = atlas_w
        tex_dict["uv_height"] = atlas_h
        tex_dict["source"] = _encode_texture_rgba(dst_img)

        for e_idx, _, e_dst, _, _ in emissive_pairs:
            e_dict = textures[e_idx]
            e_dict["width"] = atlas_w
            e_dict["height"] = atlas_h
            e_dict["uv_width"] = atlas_w
            e_dict["uv_height"] = atlas_h
            e_dict["source"] = _encode_texture_rgba(e_dst)

        if primary_atlas_size is None or t_idx == 0:
            primary_atlas_size = (atlas_w, atlas_h)

    if primary_atlas_size is not None:
        model["resolution"] = {"width": primary_atlas_size[0], "height": primary_atlas_size[1]}
    if isinstance(model.get("meta"), dict):
        model["meta"]["box_uv"] = False

    return model


# ---------------------------------------------------------------------------
# 5. Zero-Thickness Alpha-Plane Softener
# ---------------------------------------------------------------------------

def _sample_dominant_bone_color(
    bbmodel: Mapping[str, Any],
    bone_elem_uuids: Sequence[str],
) -> Tuple[int, int, int, int]:
    """Sample a representative opaque RGB color from the host bone's existing texture UVs."""
    textures = bbmodel.get("textures") or []
    if not textures or not isinstance(textures[0], Mapping):
        return (180, 150, 120, 255)
    img = _decode_texture_rgba(textures[0])
    arr = np.asarray(img, dtype=np.uint8)
    res = bbmodel.get("resolution") or {}
    uv_w = max(1.0, _safe_float(textures[0].get("uv_width"), _safe_float(res.get("width"), float(img.width))))
    uv_h = max(1.0, _safe_float(textures[0].get("uv_height"), _safe_float(res.get("height"), float(img.height))))
    sx, sy = img.width / uv_w, img.height / uv_h

    elem_by_uid = {
        str(el.get("uuid")): el
        for el in (bbmodel.get("elements") or [])
        if isinstance(el, Mapping) and el.get("uuid")
    }
    samples: List[np.ndarray] = []
    for euid in bone_elem_uuids:
        el = elem_by_uid.get(euid)
        if not el:
            continue
        for fd in (el.get("faces") or {}).values():
            if not isinstance(fd, Mapping) or fd.get("texture") not in (0, "0"):
                continue
            uv = fd.get("uv")
            if not isinstance(uv, (list, tuple)) or len(uv) < 4:
                continue
            x0 = max(0, min(img.width - 1, int(min(uv[0], uv[2]) * sx)))
            y0 = max(0, min(img.height - 1, int(min(uv[1], uv[3]) * sy)))
            x1 = max(x0 + 1, min(img.width, int(math.ceil(max(uv[0], uv[2]) * sx))))
            y1 = max(y0 + 1, min(img.height, int(math.ceil(max(uv[1], uv[3]) * sy))))
            patch = arr[y0:y1, x0:x1]
            opaque = patch[patch[:, :, 3] >= 128]
            if opaque.size > 0:
                samples.append(opaque[:, :3])

    if samples:
        all_rgb = np.vstack(samples)
        med = np.median(all_rgb, axis=0)
        return (int(med[0]), int(med[1]), int(med[2]), 255)

    opaque_all = arr[arr[:, :, 3] >= 128]
    if opaque_all.size > 0:
        med = np.median(opaque_all[:, :3], axis=0)
        return (int(med[0]), int(med[1]), int(med[2]), 255)
    return (180, 150, 120, 255)


def _render_alpha_card_patch(
    style: str,
    width_px: int,
    height_px: int,
    base_rgba: Tuple[int, int, int, int],
) -> Image.Image:
    """Paint an organic alpha-cutout card texture with clean transparent silhouette edges."""
    w = max(4, int(width_px))
    h = max(4, int(height_px))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    r, g, b, _ = base_rgba
    hi = (min(255, int(r * 1.18 + 18)), min(255, int(g * 1.15 + 14)), min(255, int(b * 1.12 + 12)), 255)
    mid = (r, g, b, 255)
    lo = (max(0, int(r * 0.72)), max(0, int(g * 0.72)), max(0, int(b * 0.78)), 255)

    if style in ("feather_curtain", "wing_trailing_edge"):
        # Scalloped feather tips along bottom edge.
        poly = [
            (0, 0),
            (w - 1, 0),
            (w - 1, int(h * 0.68)),
            (int(w * 0.75), h - 1),
            (int(w * 0.55), int(h * 0.76)),
            (int(w * 0.35), h - 1),
            (int(w * 0.12), int(h * 0.72)),
            (0, int(h * 0.58)),
        ]
        draw.polygon(poly, fill=mid)
        draw.line([(0, 0), (w - 1, 0)], fill=lo, width=1)
        draw.line([(int(w * 0.5), 1), (int(w * 0.5), int(h * 0.85))], fill=hi, width=1)
    elif style == "cape_hem":
        # Tattered asymmetric hem notches at the bottom.
        poly = [
            (0, 0),
            (w - 1, 0),
            (w - 1, int(h * 0.75)),
            (int(w * 0.80), h - 1),
            (int(w * 0.62), int(h * 0.55)),
            (int(w * 0.44), h - 1),
            (int(w * 0.25), int(h * 0.62)),
            (0, int(h * 0.82)),
        ]
        draw.polygon(poly, fill=mid)
        draw.line([(0, 0), (w - 1, 0)], fill=lo, width=max(1, h // 8))
    elif style == "cheek_tuft":
        # Swept twin-tip fur tuft.
        poly = [
            (0, int(h * 0.15)),
            (int(w * 0.65), 0),
            (w - 1, int(h * 0.30)),
            (int(w * 0.55), int(h * 0.55)),
            (w - 1, int(h * 0.78)),
            (int(w * 0.35), h - 1),
            (0, int(h * 0.85)),
        ]
        draw.polygon(poly, fill=hi)
        draw.line([(0, int(h * 0.5)), (int(w * 0.7), int(h * 0.45))], fill=mid, width=1)
    elif style == "weapon_aura":
        # Glowing tapered aura blade envelope.
        poly = [
            (int(w * 0.5), 0),
            (w - 1, int(h * 0.35)),
            (int(w * 0.82), h - 1),
            (int(w * 0.18), h - 1),
            (0, int(h * 0.35)),
        ]
        draw.polygon(poly, fill=hi)
        draw.line([(int(w * 0.5), 1), (int(w * 0.5), h - 2)], fill=(255, 255, 245, 255), width=1)
    else:  # dorsal_crest
        # Serrated dragon/beast dorsal fin crest.
        poly = [
            (0, h - 1),
            (int(w * 0.18), int(h * 0.18)),
            (int(w * 0.42), int(h * 0.52)),
            (int(w * 0.68), 0),
            (w - 1, int(h * 0.42)),
            (w - 1, h - 1),
        ]
        draw.polygon(poly, fill=mid)
        draw.line([(int(w * 0.18), int(h * 0.18)), (int(w * 0.68), 0)], fill=hi, width=1)

    return img


def _allocate_alpha_patch_on_tex0(
    model: Dict[str, Any],
    patch: Image.Image,
) -> Tuple[float, float, float, float]:
    """Place an alpha-cutout patch into free space on texture 0 (expanding height if needed)."""
    textures = model.setdefault("textures", [])
    if not textures:
        base_img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        textures.append(
            {
                "name": f"{model.get('name', 'model')}.png",
                "id": "0",
                "width": 64,
                "height": 64,
                "uv_width": 64,
                "uv_height": 64,
                "visible": True,
                "internal": True,
                "saved": True,
                "uuid": _det_uuid("tex:alpha:0"),
                "source": _encode_texture_rgba(base_img),
            }
        )
        model["resolution"] = {"width": 64, "height": 64}

    tex0 = textures[0]
    img = _decode_texture_rgba(tex0)
    res = model.get("resolution") or {}
    uv_w = max(1.0, _safe_float(tex0.get("uv_width"), _safe_float(res.get("width"), float(img.width))))
    uv_h = max(1.0, _safe_float(tex0.get("uv_height"), _safe_float(res.get("height"), float(img.height))))
    sx, sy = img.width / uv_w, img.height / uv_h

    pw, ph = patch.width, patch.height
    arr = np.asarray(img, dtype=np.uint8)
    alpha = arr[:, :, 3]

    # Scan for an unused fully transparent box in the existing canvas first.
    found: Optional[Tuple[int, int]] = None
    step_scan = max(2, min(pw, ph) // 2)
    for y in range(0, max(0, img.height - ph + 1), step_scan):
        for x in range(0, max(0, img.width - pw + 1), step_scan):
            if int(alpha[y : y + ph, x : x + pw].max()) == 0:
                found = (x, y)
                break
        if found is not None:
            break

    if found is None:
        # Expand atlas height to next power of 2 while preserving existing UV coordinates!
        new_w = max(img.width, _next_pow2(pw, min_val=64))
        new_h = _next_pow2(img.height + ph, min_val=64)
        expanded = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
        expanded.paste(img, (0, 0))
        found = (0, img.height)
        img = expanded
        # Keep existing element UVs valid by scaling uv_width/uv_height proportionally if 1:1.
        uv_w = uv_w * (new_w / max(1.0, float(arr.shape[1])))
        uv_h = uv_h * (new_h / max(1.0, float(arr.shape[0])))
        sx, sy = img.width / uv_w, img.height / uv_h

        # Also expand any paired emissive texture so dimensions stay synced.
        for extra in textures[1:]:
            if isinstance(extra, dict):
                ename = str(extra.get("name") or "").lower()
                if "_e." in ename or ename.endswith("_e") or "emissive" in ename:
                    e_img = _decode_texture_rgba(extra)
                    e_exp = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
                    e_exp.paste(e_img, (0, 0))
                    extra["width"] = new_w
                    extra["height"] = new_h
                    extra["uv_width"] = round(uv_w, 4)
                    extra["uv_height"] = round(uv_h, 4)
                    extra["source"] = _encode_texture_rgba(e_exp)

        model["resolution"] = {"width": int(round(uv_w)), "height": int(round(uv_h))}

    px, py = found
    img.paste(patch, (px, py))
    tex0["width"] = img.width
    tex0["height"] = img.height
    tex0["uv_width"] = round(uv_w, 4)
    tex0["uv_height"] = round(uv_h, 4)
    tex0["source"] = _encode_texture_rgba(img)

    return (
        round(px / sx, 4),
        round(py / sy, 4),
        round((px + pw) / sx, 4),
        round((py + ph) / sy, 4),
    )


def add_alpha_detail_planes(
    bbmodel: Mapping[str, Any],
    bone_name_or_uuid: str,
    style: str = "dorsal_crest",
    *,
    count: int = 2,
    plane_size: Optional[Tuple[float, float]] = None,
    fan_angles: Optional[Sequence[float]] = None,
    tint_rgba: Optional[Tuple[int, int, int, int]] = None,
    embed_depth: float = 0.6,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Attach 0.0v-thickness double-sided alpha-cutout detail planes to a bone.

    Planes are fanned at +/-22.5 deg / +/-45 deg and embedded into the bone's host
    geometry by embed_depth voxels so they remain welded with zero coplanar z-fighting.
    """
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    bones, _ = _parse_bone_hierarchy(model)
    target: Optional[BoneNode] = None
    query = str(bone_name_or_uuid or "").strip()
    if query in bones:
        target = bones[query]
    else:
        for b in bones.values():
            if b.name.lower() == query.lower():
                target = b
                break
    if target is None:
        raise KeyError(f"Bone '{bone_name_or_uuid}' not found in model outliner.")

    elements = model.setdefault("elements", [])
    elem_by_uid = {
        str(el.get("uuid")): el for el in elements if isinstance(el, dict) and el.get("uuid")
    }
    host_cubes = [
        elem_by_uid[uid]
        for uid in target.element_uuids
        if uid in elem_by_uid and not _is_hitbox_name(str(elem_by_uid[uid].get("name") or ""))
    ]

    # Anchor directly to the largest solid host cube on this bone so the plane
    # embeds cleanly into solid geometry without floating or air-gapping.
    host_rot = [0.0, 0.0, 0.0]
    if host_cubes:
        def _cube_vol(c: Mapping[str, Any]) -> float:
            f, t = c.get("from") or [0, 0, 0], c.get("to") or [0, 0, 0]
            return abs(_safe_float(t[0]) - _safe_float(f[0])) * abs(_safe_float(t[1]) - _safe_float(f[1])) * abs(_safe_float(t[2]) - _safe_float(f[2]))

        primary = max(host_cubes, key=_cube_vol)
        fr_p = primary.get("from") or [0, 0, 0]
        to_p = primary.get("to") or [0, 0, 0]
        min_x, max_x = min(_safe_float(fr_p[0]), _safe_float(to_p[0])), max(_safe_float(fr_p[0]), _safe_float(to_p[0]))
        min_y, max_y = min(_safe_float(fr_p[1]), _safe_float(to_p[1])), max(_safe_float(fr_p[1]), _safe_float(to_p[1]))
        min_z, max_z = min(_safe_float(fr_p[2]), _safe_float(to_p[2])), max(_safe_float(fr_p[2]), _safe_float(to_p[2]))
        r_raw = primary.get("rotation") or [0.0, 0.0, 0.0]
        if isinstance(r_raw, (list, tuple)) and len(r_raw) >= 3:
            host_rot = [_safe_float(r_raw[0]), _safe_float(r_raw[1]), _safe_float(r_raw[2])]
        o_raw = primary.get("origin")
        host_origin = (
            [_safe_float(o_raw[0]), _safe_float(o_raw[1]), _safe_float(o_raw[2])]
            if isinstance(o_raw, (list, tuple)) and len(o_raw) >= 3
            else None
        )
        # If the host cube itself is rotated around a non-center origin, compute its
        # rotated local-space center so the alpha plane anchors squarely inside it.
        if host_origin is not None and any(abs(r) > 1e-4 for r in host_rot):
            rx, ry, rz = (math.radians(host_rot[0]), math.radians(host_rot[1]), math.radians(host_rot[2]))
            cx0, cy0, cz0 = 0.5 * (min_x + max_x) - host_origin[0], 0.5 * (min_y + max_y) - host_origin[1], 0.5 * (min_z + max_z) - host_origin[2]
            # Blockbench Euler rotation order: Z -> Y -> X (intrinsic XYZ)
            c_x, s_x = math.cos(rx), math.sin(rx)
            c_y, s_y = math.cos(ry), math.sin(ry)
            c_z, s_z = math.cos(rz), math.sin(rz)
            # Apply X, then Y, then Z (standard Blockbench local vector transform Rz @ Ry @ Rx)
            y1 = c_x * cy0 - s_x * cz0
            z1 = s_x * cy0 + c_x * cz0
            x2 = c_y * cx0 + s_y * z1
            z2 = -s_y * cx0 + c_y * z1
            x3 = c_z * x2 - s_z * y1
            y3 = s_z * x2 + c_z * y1
            rcx, rcy, rcz = x3 + host_origin[0], y3 + host_origin[1], z2 + host_origin[2]
            hx, hy, hz = 0.5 * (max_x - min_x), 0.5 * (max_y - min_y), 0.5 * (max_z - min_z)
            min_x, max_x = rcx - hx, rcx + hx
            min_y, max_y = rcy - hy, rcy + hy
            min_z, max_z = rcz - hz, rcz + hz
    else:
        ox, oy, oz = target.origin
        min_x, max_x = ox - 2.0, ox + 2.0
        min_y, max_y = oy - 2.0, oy + 2.0
        min_z, max_z = oz - 2.0, oz + 2.0

    cx, cy, cz = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y), 0.5 * (min_z + max_z)
    span_x = max(1.5, max_x - min_x)
    span_y = max(1.5, max_y - min_y)
    span_z = max(1.5, max_z - min_z)

    td = _auto_select_target_td(model)
    base_rgba = tint_rgba if tint_rgba is not None else _sample_dominant_bone_color(model, target.element_uuids)

    n_planes = max(1, int(count))
    if fan_angles is not None and len(fan_angles) > 0:
        angles = [float(a) for a in fan_angles]
    elif n_planes == 1:
        angles = [22.5]
    elif n_planes == 2:
        angles = [-22.5, 22.5]
    elif n_planes == 3:
        angles = [-45.0, 22.5, 45.0]
    else:
        angles = [-45.0, -22.5, 22.5, 45.0]

    # Decide collapsed axis and default dimensions per style.
    if style in ("feather_curtain", "wing_trailing_edge"):
        axis = 1  # Y-collapsed horizontal feather card
        w_def = max(3.0, span_x * 0.85)
        h_def = max(4.0, span_z * 1.25)
    elif style == "cape_hem":
        axis = 2  # Z-collapsed vertical tattered hem
        w_def = max(3.0, span_x * 0.95)
        h_def = max(3.0, span_y * 0.75)
    elif style == "cheek_tuft":
        axis = 2  # Z-collapsed fanned fur tuft
        w_def = max(2.0, span_x * 0.45)
        h_def = max(2.0, span_y * 0.45)
    elif style == "weapon_aura":
        axis = 0  # X-collapsed blade aura fin
        w_def = max(3.0, span_z * 1.1)
        h_def = max(4.0, span_y * 0.95)
    else:  # dorsal_crest
        axis = 0  # X-collapsed vertical dorsal fin
        w_def = max(3.0, span_z * 0.85)
        h_def = max(2.5, span_y * 0.65)

    pw_vox = float(plane_size[0]) if plane_size is not None else round(w_def, 2)
    ph_vox = float(plane_size[1]) if plane_size is not None else round(h_def, 2)

    patch_w_px = max(4, int(round(pw_vox * td)))
    patch_h_px = max(4, int(round(ph_vox * td)))
    patch_img = _render_alpha_card_patch(style, patch_w_px, patch_h_px, base_rgba)
    uv_rect = _allocate_alpha_patch_on_tex0(model, patch_img)

    target_children = (
        target.outliner_ref.setdefault("children", [])
        if isinstance(target.outliner_ref, dict)
        else []
    )

    # Pivot all planes around the host cube center (with host_rot inheritance) so they
    # stay firmly embedded in the host OBB regardless of cube tilt.
    embed_x = max(embed_depth, min(1.5, 0.35 * span_x))
    embed_y = max(embed_depth, min(1.5, 0.35 * span_y))
    embed_z = max(embed_depth, min(1.5, 0.35 * span_z))

    for idx in range(n_planes):
        ang = angles[idx % len(angles)]
        # Slight non-coplanar offset between sibling planes prevents coplanar z-fighting.
        offset_step = (idx - 0.5 * (n_planes - 1)) * 0.22

        if axis == 0:
            px = round(cx + max(-span_x * 0.3, min(span_x * 0.3, offset_step)), 4)
            if style == "weapon_aura":
                y0 = round(min_y, 4)
                y1 = round(min_y + ph_vox, 4)
                z0 = round(cz - 0.5 * pw_vox, 4)
                z1 = round(cz + 0.5 * pw_vox, 4)
                origin = [px, round(cy, 4), round(cz, 4)]
                rot = [host_rot[0], round(host_rot[1] + ang, 2), host_rot[2]]
            else:  # dorsal_crest
                y0 = round(cy + max(0.0, 0.5 * span_y - embed_y), 4)
                y1 = round(y0 + ph_vox, 4)
                z0 = round(cz - 0.5 * pw_vox, 4)
                z1 = round(cz + 0.5 * pw_vox, 4)
                origin = [px, round(cy, 4), round(cz, 4)]
                rot = [host_rot[0], host_rot[1], round(host_rot[2] + ang, 2)]
            fr = [px, y0, z0]
            to = [px, y1, z1]
            active_faces = ("east", "west")
        elif axis == 1:
            py = round(cy + max(-span_y * 0.3, min(span_y * 0.3, offset_step)), 4)
            x0 = round(cx - 0.5 * pw_vox, 4)
            x1 = round(cx + 0.5 * pw_vox, 4)
            z0 = round(cz + max(0.0, 0.5 * span_z - embed_z), 4)
            z1 = round(z0 + ph_vox, 4)
            fr = [x0, py, z0]
            to = [x1, py, z1]
            origin = [round(cx, 4), py, round(cz, 4)]
            rot = [round(host_rot[0] + ang, 2), host_rot[1], host_rot[2]]
            active_faces = ("up", "down")
        else:  # axis == 2
            pz = round(cz + max(-span_z * 0.3, min(span_z * 0.3, offset_step)), 4)
            if style == "cheek_tuft":
                side_sign = -1.0 if (idx % 2 == 0) else 1.0
                edge_x = min_x if side_sign < 0 else max_x
                x0 = round(edge_x - pw_vox + embed_x, 4) if side_sign < 0 else round(edge_x - embed_x, 4)
                x1 = round(x0 + pw_vox, 4)
                y0 = round(cy - 0.5 * ph_vox, 4)
                y1 = round(y0 + ph_vox, 4)
                origin = [round(cx, 4), round(cy, 4), pz]
                rot = [host_rot[0], round(host_rot[1] + side_sign * abs(ang), 2), host_rot[2]]
            else:  # cape_hem
                x0 = round(cx - 0.5 * pw_vox, 4)
                x1 = round(cx + 0.5 * pw_vox, 4)
                y1 = round(cy - max(0.0, 0.5 * span_y - embed_y), 4)
                y0 = round(y1 - ph_vox, 4)
                origin = [round(cx, 4), round(cy, 4), pz]
                rot = [round(host_rot[0] + ang * 0.5, 2), host_rot[1], host_rot[2]]
            fr = [x0, y0, pz]
            to = [x1, y1, pz]
            active_faces = ("north", "south")

        faces_dict: Dict[str, Any] = {}
        for fname in _FACE_NAMES:
            if fname in active_faces:
                faces_dict[fname] = {"uv": list(uv_rect), "texture": 0}
            else:
                faces_dict[fname] = {"uv": [0, 0, 0, 0], "texture": None}

        el_uid = _det_uuid(f"alpha_plane:{target.uuid}:{style}:{idx}:{len(elements)}")
        plane_elem = {
            "name": f"{target.name}_{style}_plane_{idx + 1}",
            "box_uv": False,
            "rescale": False,
            "locked": False,
            "from": fr,
            "to": to,
            "inflate": 0,
            "rotation": rot,
            "origin": origin,
            "color": 0,
            "type": "cube",
            "uuid": el_uid,
            "faces": faces_dict,
        }
        elements.append(plane_elem)
        target_children.append(el_uid)
        target.element_uuids.append(el_uid)

    return model


def _compute_zero_thickness_pct(bbmodel: Mapping[str, Any]) -> Tuple[float, int, int]:
    """Return (pct, zero_plane_count, visible_structural_count)."""
    vis_count = 0
    zero_count = 0
    for el in bbmodel.get("elements") or []:
        if not isinstance(el, Mapping) or el.get("visibility") is False:
            continue
        if _is_hitbox_name(str(el.get("name") or "")):
            continue
        fr = el.get("from")
        to = el.get("to")
        if not (isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3):
            continue
        vis_count += 1
        dims = [
            abs(_safe_float(to[0]) - _safe_float(fr[0])),
            abs(_safe_float(to[1]) - _safe_float(fr[1])),
            abs(_safe_float(to[2]) - _safe_float(fr[2])),
        ]
        if min(dims) <= 0.01:
            zero_count += 1
    pct = (100.0 * zero_count / vis_count) if vis_count > 0 else 0.0
    return (round(pct, 2), zero_count, vis_count)


def soften_silhouette_planes(
    bbmodel: Mapping[str, Any],
    *,
    target_plane_pct: float = 14.0,
    in_place: bool = False,
) -> Dict[str, Any]:
    """Automatically soften blocky silhouettes with 0.0v alpha-cutout detail planes."""
    model = bbmodel if in_place else copy.deepcopy(dict(bbmodel))
    cur_pct, cur_zero, cur_vis = _compute_zero_thickness_pct(model)
    if cur_vis == 0 or cur_pct >= target_plane_pct:
        return model

    bones, _ = _parse_bone_hierarchy(model)
    # Needed count k such that (cur_zero + k) / (cur_vis + k) >= target_plane_pct / 100.
    frac = min(0.45, max(0.05, target_plane_pct / 100.0))
    needed = max(2, int(math.ceil((frac * cur_vis - cur_zero) / max(0.05, 1.0 - frac))))

    elem_by_uid = {
        str(el.get("uuid") or ""): el
        for el in (model.get("elements") or [])
        if isinstance(el, Mapping) and el.get("uuid")
    }

    def _bone_has_solid_host(bone_node: BoneNode) -> bool:
        for uid in bone_node.element_uuids:
            el = elem_by_uid.get(uid)
            if not isinstance(el, Mapping) or el.get("visibility") is False:
                continue
            fr = el.get("from")
            to = el.get("to")
            if not (isinstance(fr, (list, tuple)) and isinstance(to, (list, tuple)) and len(fr) >= 3 and len(to) >= 3):
                continue
            dims = [
                abs(_safe_float(to[0]) - _safe_float(fr[0])),
                abs(_safe_float(to[1]) - _safe_float(fr[1])),
                abs(_safe_float(to[2]) - _safe_float(fr[2])),
            ]
            if min(dims) > 0.05:
                return True
        return False

    candidates: List[Tuple[BoneNode, str]] = []
    for bone in bones.values():
        if not bone.element_uuids or _is_hitbox_name(bone.name) or _is_vfx_name(bone.name):
            continue
        if not _bone_has_solid_host(bone):
            continue
        low = bone.name.lower()
        if any(k in low for k in ("wing", "spar", "feather")):
            candidates.append((bone, "wing_trailing_edge"))
        elif any(k in low for k in ("cape", "scarf", "cloak", "drape", "hem", "skirt")):
            candidates.append((bone, "cape_hem"))
        elif any(k in low for k in ("head", "cheek", "ear")):
            candidates.append((bone, "cheek_tuft"))
        elif any(k in low for k in ("sword", "katana", "blade", "axe", "weapon", "staff")):
            candidates.append((bone, "weapon_aura"))
        elif any(k in low for k in ("tail", "neck", "spine", "torso", "body")):
            candidates.append((bone, "dorsal_crest"))

    if not candidates:
        fallback = [b for b in bones.values() if b.element_uuids and not _is_hitbox_name(b.name)]
        candidates = [(b, "dorsal_crest") for b in fallback[:4]]

    added = 0
    for bone, style in candidates:
        if added >= needed:
            break
        batch = min(2, needed - added)
        add_alpha_detail_planes(model, bone.uuid, style=style, count=batch, in_place=True)
        added += batch

    return model


# ---------------------------------------------------------------------------
# 6. Quantitative Motion & Texel Craft Auditor
# ---------------------------------------------------------------------------

def _audit_combat_clips(
    bbmodel: Mapping[str, Any],
    bones: Mapping[str, BoneNode],
) -> Tuple[float, bool]:
    """Measure combat strike-to-windup angular velocity ratio and hitstop plateau detection."""
    ratios: List[float] = []
    hitstop_found = False

    for clip in bbmodel.get("animations") or []:
        if not isinstance(clip, Mapping):
            continue
        ctype = _classify_clip_type(str(clip.get("name") or ""))
        if ctype not in ("attack", "skill"):
            continue
        clip_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
        animators = clip.get("animators") or {}

        candidate_tracks: List[Tuple[float, List[Tuple[float, Tuple[float, float, float], str]]]] = []

        for uid, anim in animators.items():
            if not isinstance(anim, Mapping):
                continue
            b = bones.get(str(uid))
            if b is not None and (_is_hitbox_name(b.name) or _is_vfx_name(b.name)):
                continue
            tr = _extract_channel_track(anim, "rotation")
            if len(tr) < 3:
                continue
            _, grid = _sample_track_grid(tr, clip_len, False, dt=0.01)
            rng = float(np.max(np.ptp(grid, axis=0)))
            if rng >= 12.0:
                candidate_tracks.append((rng, tr))

        if not candidate_tracks:
            continue

        candidate_tracks.sort(key=lambda item: -item[0])

        clip_ratio: Optional[float] = None
        for _, cand_track in candidate_tracks[:6]:
            times, vals = _sample_track_grid(cand_track, clip_len, False, dt=0.01)
            dt = float(times[1] - times[0]) if len(times) > 1 else 0.01
            dtheta = np.diff(vals, axis=0) / max(1e-6, dt)
            speeds = np.linalg.norm(dtheta, axis=1)
            if speeds.size < 6:
                continue

            peak_idx = int(np.argmax(speeds))
            v_peak = float(speeds[peak_idx])
            t_peak_vel = float(times[peak_idx])

            # Wind-up speed is measured prior to the snap-strike burst.
            windup_end = max(2, int((t_peak_vel - 0.06 * clip_len) / dt))
            windup_speeds = speeds[:windup_end]
            v_windup = float(np.mean(windup_speeds)) if windup_speeds.size >= 2 else 0.0

            # Hitstop plateau: contiguous dwell within <= 8.0 deg around strike apex after peak velocity.
            post_start = peak_idx
            post_end = min(len(vals), int((t_peak_vel + 0.35 * clip_len) / dt) + 1)
            if post_end > post_start + 3:
                sub = vals[post_start:post_end]
                apex_rel = int(np.argmax(np.linalg.norm(sub - vals[0], axis=1)))
                apex_val = sub[apex_rel]
                dists = np.linalg.norm(sub - apex_val, axis=1)
                lo_i = apex_rel
                while lo_i > 0 and dists[lo_i - 1] <= 8.0:
                    lo_i -= 1
                hi_i = apex_rel
                while hi_i + 1 < len(dists) and dists[hi_i + 1] <= 8.0:
                    hi_i += 1
                dwell_sec = (hi_i - lo_i) * dt
                if dwell_sec >= 0.08:
                    hitstop_found = True

            if v_windup > 1.0 and clip_ratio is None:
                clip_ratio = v_peak / v_windup

        if clip_ratio is not None:
            ratios.append(clip_ratio)

    ratio_val = round(float(np.median(ratios)), 3) if ratios else 0.0
    return (ratio_val, hitstop_found)


def _audit_walk_root_bounce(bbmodel: Mapping[str, Any], H: float) -> float:
    """Measure root/pelvis position.y range divided by bounding height H on walk/run/fly clips."""
    ratios: List[float] = []
    for clip in bbmodel.get("animations") or []:
        if not isinstance(clip, Mapping):
            continue
        if _classify_clip_type(str(clip.get("name") or "")) != "walk":
            continue
        clip_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
        is_loop = str(clip.get("loop") or "once").lower() in ("loop", "true")
        best_y_span = 0.0
        for anim in (clip.get("animators") or {}).values():
            if not isinstance(anim, Mapping):
                continue
            tr = _extract_channel_track(anim, "position")
            if not tr:
                continue
            _, grid = _sample_track_grid(tr, clip_len, is_loop, dt=0.02)
            y_span = float(np.ptp(grid[:, 1]))
            if y_span > best_y_span:
                best_y_span = y_span
        if best_y_span > 0.0:
            ratios.append(best_y_span / max(8.0, H))
    return round(float(np.median(ratios)), 4) if ratios else 0.0


def audit_motion_and_texel_craft(bbmodel: Mapping[str, Any]) -> Dict[str, Any]:
    """Audit a Blockbench .bbmodel across all R8 motion craft and texel-density gates."""
    bones, _ = _parse_bone_hierarchy(bbmodel)
    H = _measure_bbox_height(bbmodel)
    animations = bbmodel.get("animations") or []

    # 1. Keyframe canonicalization metrics.
    total_kfs = 0
    catmull_kfs = 0
    tick_snapped_kfs = 0
    molang_count = 0

    for clip in animations:
        if not isinstance(clip, Mapping):
            continue
        for anim in (clip.get("animators") or {}).values():
            if not isinstance(anim, Mapping):
                continue
            for kf in anim.get("keyframes") or []:
                if not isinstance(kf, Mapping):
                    continue
                total_kfs += 1
                if str(kf.get("interpolation") or "linear").lower() == "catmullrom":
                    catmull_kfs += 1
                t_val = _safe_float(kf.get("time", 0.0))
                if abs(t_val - snap_tick(t_val)) <= 1e-3:
                    tick_snapped_kfs += 1
                for dp in kf.get("data_points") or []:
                    if isinstance(dp, Mapping):
                        for ax in ("x", "y", "z"):
                            if _is_molang_expr(dp.get(ax)):
                                molang_count += 1

    catmullrom_pct = round(100.0 * catmull_kfs / total_kfs, 2) if total_kfs > 0 else 100.0
    tick_snapped_pct = round(100.0 * tick_snapped_kfs / total_kfs, 2) if total_kfs > 0 else 100.0

    # 2. Secondary follow-through wave metrics across detected chains.
    chains = detect_kinematic_chains(bbmodel)
    pair_lags: List[float] = []
    positive_lag_pairs = 0
    evaluated_pairs = 0
    eligible_ft_clips = {"idle", "walk", "attack", "skill"}

    for clip in animations:
        if not isinstance(clip, Mapping):
            continue
        if _classify_clip_type(str(clip.get("name") or "")) not in eligible_ft_clips:
            continue
        clip_len = max(MIN_CLIP_LENGTH, _safe_float(clip.get("length", 1.0), 1.0))
        is_loop = str(clip.get("loop") or "once").lower() in ("loop", "true")
        animators = clip.get("animators") or {}

        seen_edges_clip: Set[Tuple[str, str]] = set()
        for _, chain in chains:
            for idx in range(len(chain) - 1):
                p_bone = chain[idx]
                c_bone = chain[idx + 1]
                edge = (p_bone.uuid, c_bone.uuid)
                if edge in seen_edges_clip:
                    continue
                seen_edges_clip.add(edge)
                p_anim = animators.get(p_bone.uuid)
                c_anim = animators.get(c_bone.uuid)
                if not (isinstance(p_anim, Mapping) and isinstance(c_anim, Mapping)):
                    continue
                p_tr = _extract_channel_track(p_anim, "rotation")
                c_tr = _extract_channel_track(c_anim, "rotation")
                if not p_tr or not c_tr:
                    continue
                _, p_grid = _sample_track_grid(p_tr, clip_len, is_loop, dt=0.02)
                _, c_grid = _sample_track_grid(c_tr, clip_len, is_loop, dt=0.02)
                lag_res = _measure_pair_phase_lag(p_grid, c_grid, 0.02, clip_len, is_loop)
                if lag_res is None:
                    continue
                lag_s, _ = lag_res
                evaluated_pairs += 1
                if lag_s >= 0.03:
                    positive_lag_pairs += 1
                    pair_lags.append(lag_s)

    ft_pos_pct = round(100.0 * positive_lag_pairs / evaluated_pairs, 2) if evaluated_pairs > 0 else 0.0
    median_lag = round(float(np.median(pair_lags)), 4) if pair_lags else 0.0

    # 3. Root weight & 4-phase combat metrics.
    root_bounce_walk_ratio = _audit_walk_root_bounce(bbmodel, H)
    combat_ratio, hitstop_detected = _audit_combat_clips(bbmodel, bones)

    # 4. Texel density & UV stretch metrics.
    uv_metrics = _compute_uv_texel_metrics(bbmodel)
    td_cv = float(uv_metrics["td_cv"])
    td_p90_p10 = float(uv_metrics["td_p90_p10"])
    uv_aniso_p90 = float(uv_metrics["uv_aniso_p90"])

    # 5. Zero-thickness alpha-plane metric.
    zero_plane_pct, zero_plane_count, visible_elem_count = _compute_zero_thickness_pct(bbmodel)

    # Composite 0-100 craft score.
    # Pillar A: Keyframe canonicalization (20 pts)
    s_molang = 6.0 if molang_count == 0 else 0.0
    s_cat = 8.0 * min(1.0, catmullrom_pct / 85.0)
    s_tick = 6.0 * min(1.0, tick_snapped_pct / 98.0)
    score_canon = s_molang + s_cat + s_tick

    # Pillar B: Follow-through waves (20 pts)
    if evaluated_pairs > 0:
        s_ft_pct = 14.0 * min(1.0, ft_pos_pct / 75.0)
        if 0.05 <= median_lag <= 0.28:
            s_ft_lag = 6.0
        elif median_lag > 0.0:
            s_ft_lag = 6.0 * max(0.0, 1.0 - abs(median_lag - 0.14) / 0.25)
        else:
            s_ft_lag = 0.0
        score_ft = s_ft_pct + s_ft_lag
    else:
        score_ft = 14.0 if not chains else 0.0

    # Pillar C: Root weight & 4-phase combat (20 pts)
    has_walk = any(_classify_clip_type(str(c.get("name") or "")) == "walk" for c in animations if isinstance(c, Mapping))
    has_combat = any(
        _classify_clip_type(str(c.get("name") or "")) in ("attack", "skill")
        for c in animations
        if isinstance(c, Mapping)
    )
    if has_walk:
        if 0.030 <= root_bounce_walk_ratio <= 0.095:
            s_walk = 7.0
        elif root_bounce_walk_ratio > 0.0:
            s_walk = 7.0 * max(0.0, 1.0 - abs(root_bounce_walk_ratio - 0.055) / 0.06)
        else:
            s_walk = 0.0
    else:
        s_walk = 5.0

    if has_combat:
        s_vel = 8.0 * max(0.0, min(1.0, (combat_ratio - 1.0) / 3.0))
        s_hit = 5.0 if hitstop_detected else 0.0
    else:
        s_vel = 6.0
        s_hit = 3.0
    score_combat = s_walk + s_vel + s_hit

    # Pillar D: Texel density & zero-stretch UV discipline (25 pts)
    s_cv = 10.0 * max(0.0, min(1.0, (0.45 - td_cv) / (0.45 - 0.08)))
    s_p90 = 7.0 * max(0.0, min(1.0, (2.50 - td_p90_p10) / (2.50 - 1.25)))
    s_aniso = 8.0 * max(0.0, min(1.0, (2.60 - uv_aniso_p90) / (2.60 - 1.20)))
    score_uv = s_cv + s_p90 + s_aniso

    # Pillar E: Zero-thickness organic planes (15 pts)
    score_planes = 15.0 * min(1.0, zero_plane_pct / 12.0)

    if not animations:
        # Static prop/weapon: normalize over UV (25) + planes (15) = 40 pts -> 0..100.
        craft_score = round(100.0 * (score_uv + score_planes) / 40.0, 2)
    else:
        craft_score = round(score_canon + score_ft + score_combat + score_uv + score_planes, 2)

    return {
        "craft_score": craft_score,
        "catmullrom_pct": catmullrom_pct,
        "molang_count": int(molang_count),
        "tick_snapped_pct": tick_snapped_pct,
        "follow_through_pairs_detected": int(evaluated_pairs),
        "follow_through_positive_lag_pct": ft_pos_pct,
        "median_phase_lag_sec": median_lag,
        "root_bounce_walk_ratio": root_bounce_walk_ratio,
        "combat_4phase_velocity_ratio": combat_ratio,
        "hitstop_plateau_detected": bool(hitstop_detected),
        "td_cv": td_cv,
        "td_p90_p10": td_p90_p10,
        "uv_aniso_p90": uv_aniso_p90,
        "zero_thickness_plane_pct": zero_plane_pct,
        "bbox_height": round(H, 2),
        "median_td": float(uv_metrics["median_td"]),
        "total_keyframes": int(total_kfs),
        "total_textured_faces": int(uv_metrics["total_textured_faces"]),
        "zero_thickness_plane_count": int(zero_plane_count),
        "visible_element_count": int(visible_elem_count),
        "chains_detected": len(chains),
        "clip_count": len(animations),
        "subscores": {
            "canonicalization": round(score_canon, 2),
            "follow_through": round(score_ft, 2),
            "combat_and_root_weight": round(score_combat, 2),
            "texel_density_uv": round(score_uv, 2),
            "silhouette_alpha_planes": round(score_planes, 2),
        },
    }


# ---------------------------------------------------------------------------
# 7. Unified Entrypoint
# ---------------------------------------------------------------------------

def enhance_motion_and_texel_craft(
    bbmodel: Mapping[str, Any],
    *,
    repack_uvs: bool = True,
    add_follow_through: bool = True,
    add_root_weight: bool = True,
    soften_planes: bool = False,
    target_td: Optional[float] = None,
    preserve_existing_atlas: bool = False,
) -> Dict[str, Any]:
    """Safe, idempotent, deepcopy-based R8 motion & texel-density craft enhancer."""
    model = copy.deepcopy(dict(bbmodel))

    if soften_planes:
        model = soften_silhouette_planes(model, in_place=True)

    if repack_uvs:
        model = normalize_texel_density_uvs(
            model,
            target_td=target_td,
            preserve_existing_atlas=preserve_existing_atlas,
            in_place=True,
        )

    model = canonicalize_keyframes_meg4(model, in_place=True)

    if add_root_weight:
        model = inject_root_weight_and_hitstop(model, in_place=True)

    if add_follow_through:
        model = propagate_follow_through(model, in_place=True)

    model = canonicalize_keyframes_meg4(model, in_place=True)
    return model

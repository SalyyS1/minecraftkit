#!/usr/bin/env python3
"""Commercial value multipliers for OmniStudio 3D/2D packs.

Implements three turnkey commercial multipliers in pure Python (100% ASCII):
1. Full 5-State Commercial Animation Completer (`ensure_commercial_animations`):
   - boss/creature/pet/mount: guarantees 5 distinct, non-duplicated animations
     (idle, walk, attack, skill_cast, death) with contra-pposto 2x-bob gait,
     distinct channeled burst skill_cast, grounded death collapse, and strict
     VFX bone hiding during idle, walk, and death.
   - crop: guarantees the 7-clip Crop Physics suite (idle_sway, grow_pop,
     rustle_n, rustle_s, rustle_e, rustle_w, harvest_burst) and strips combat
     clips.
   - furniture/weapon/relic: strips bogus walk/death clips and keeps clean
     idle + activate/inspect clips without tilting grounded furniture roots.
2. Oklch Chroma Elemental Skin Variant Generator (`generate_chroma_variants`):
   - Rotates chromatic hue families in Bjorn Ottosson Oklab/Oklch space while
     preserving lightness L, neutral whites/greys, and dark outlines to produce
     4 cohesive elemental skins (crimson, frost, jade, void) with updated PNGs
     and .bbmodel files.
3. Turnkey Multi-Plugin Server Config Compiler (`compile_commercial_plugin_configs`):
   - Emits validated, clean-room YAML configs for MythicMobs (Mobs + Skills),
     ModelEngine v4, MCPets, Nexo, ItemsAdder, CraftEngine, CustomCrops, and
     an operator-focused README_INSTALL.txt.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image
import yaml

SCHEMA_VERSION = "6.9"

REQUIRED_CREATURE_ANIMS: Tuple[str, ...] = (
    "idle",
    "walk",
    "attack",
    "skill_cast",
    "death",
)

REQUIRED_CROP_ANIMS: Tuple[str, ...] = (
    "idle_sway",
    "grow_pop",
    "rustle_n",
    "rustle_s",
    "rustle_e",
    "rustle_w",
    "harvest_burst",
)

DEFAULT_CHROMA_VARIANTS: Tuple[str, ...] = ("crimson", "frost", "jade", "void")

CHROMA_THEMES: Dict[str, Dict[str, Any]] = {
    "crimson": {
        "display_name": "Crimson",
        "tier_label": "Infernal Tier",
        "primary_hue_deg": 28.0,
        "emissive_hue_deg": 42.0,
        "chroma_scale": 1.08,
        "particle": "flame",
        "sound": "omnistudio:combat.phoenix_flame_burst",
    },
    "frost": {
        "display_name": "Frost",
        "tier_label": "Glacier Tier",
        "primary_hue_deg": 228.0,
        "emissive_hue_deg": 204.0,
        "chroma_scale": 1.02,
        "particle": "snowflake",
        "sound": "omnistudio:combat.dragon_frost_breath",
    },
    "jade": {
        "display_name": "Jade",
        "tier_label": "Celestial Tier",
        "primary_hue_deg": 156.0,
        "emissive_hue_deg": 164.0,
        "chroma_scale": 1.05,
        "particle": "happy_villager",
        "sound": "omnistudio:magic.arcane_rune_chime",
    },
    "void": {
        "display_name": "Void",
        "tier_label": "Abyssal Tier",
        "primary_hue_deg": 296.0,
        "emissive_hue_deg": 308.0,
        "chroma_scale": 1.10,
        "particle": "witch",
        "sound": "omnistudio:magic.portal_vortex_whoosh",
    },
    "solar": {
        "display_name": "Solar",
        "tier_label": "Radiant Tier",
        "primary_hue_deg": 78.0,
        "emissive_hue_deg": 86.0,
        "chroma_scale": 1.06,
        "particle": "end_rod",
        "sound": "omnistudio:magic.arcane_star_cast",
    },
    "sakura": {
        "display_name": "Sakura",
        "tier_label": "Shrine Tier",
        "primary_hue_deg": 345.0,
        "emissive_hue_deg": 352.0,
        "chroma_scale": 0.96,
        "particle": "cherry_leaves",
        "sound": "omnistudio:magic.sakura_wind_chime",
    },
}

_VFX_BONE_TOKENS: Tuple[str, ...] = (
    "vfx",
    "ef_",
    "fx_",
    "slash",
    "beam",
    "breath",
    "shockwave",
    "projectile",
    "spark",
    "particle",
    "aura",
    "orbit",
    "ring",
    "orb",
    "wisp",
    "flame",
    "fire",
    "rune",
    "magic",
    "halo",
    "energy",
)

_CREATURE_KINDS: frozenset[str] = frozenset(
    {
        "boss",
        "bosses",
        "creature",
        "creatures",
        "mob",
        "mobs",
        "pet",
        "pets",
        "mount",
        "mounts",
        "companion",
        "familiar",
        "npc",
        "dragon",
        "biped_boss",
        "kitsune_fox",
        "quadruped_mount",
        "wraith",
        "aquatic_fish",
    }
)

_CROP_KINDS: frozenset[str] = frozenset(
    {"crop", "crops", "plant", "plants", "crop_plant", "farming"}
)

_FURNITURE_KINDS: frozenset[str] = frozenset(
    {"furniture", "furniture_chest", "decor", "decoration", "prop", "shrine", "throne", "chest"}
)

_WEAPON_RELIC_KINDS: frozenset[str] = frozenset(
    {"weapon", "weapons", "weapon_3d", "tool", "tools", "relic", "relics", "cosmetic", "wearable_prop", "mask", "wings"}
)

_ID_CLEAN_RE = re.compile(r"[^a-z0-9_]+")
_DATA_URI_RE = re.compile(r"^data:image/[a-zA-Z0-9.+-]+;base64,(.+)$", re.DOTALL)


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------


def _slugify(raw: str, fallback: str = "omni_asset") -> str:
    cleaned = _ID_CLEAN_RE.sub("_", str(raw or "").strip().lower()).strip("_")
    return cleaned or fallback


def _pascal_id(slug: str) -> str:
    parts = [p for p in _slugify(slug).split("_") if p]
    return "".join(p.capitalize() for p in parts) or "OmniAsset"


def _det_uuid(seed: str) -> str:
    digest = hashlib.sha256(seed.encode("ascii", errors="ignore")).hexdigest()
    return f"{digest[0:8]}-{digest[8:12]}-4{digest[13:16]}-a{digest[17:20]}-{digest[20:32]}"


def _fmt_num(val: float) -> str:
    if not math.isfinite(val) or abs(val) < 1e-5:
        return "0"
    txt = f"{float(val):.3f}".rstrip("0").rstrip(".")
    return "0" if txt in ("", "-0") else txt


def _make_kf(
    channel: str,
    time_sec: float,
    vec: Sequence[float],
    interpolation: str = "catmullrom",
    seed: str = "",
) -> Dict[str, Any]:
    ch = str(channel).lower().strip()
    t_val = round(max(0.0, float(time_sec)), 4)
    vx, vy, vz = float(vec[0]), float(vec[1]), float(vec[2])
    uid = _det_uuid(seed or f"{ch}:{t_val:.4f}:{vx:.3f}:{vy:.3f}:{vz:.3f}:{interpolation}")
    return {
        "channel": ch,
        "data_points": [{"x": _fmt_num(vx), "y": _fmt_num(vy), "z": _fmt_num(vz)}],
        "uuid": uid,
        "time": t_val,
        "color": -1,
        "interpolation": interpolation,
    }


def _normalize_asset_kind(asset_kind: str) -> str:
    key = str(asset_kind or "boss").strip().lower().replace("-", "_")
    if key in _CROP_KINDS:
        return "crop"
    if key in _FURNITURE_KINDS:
        return "furniture"
    if key in _WEAPON_RELIC_KINDS:
        return "weapon" if key in ("weapon", "weapons", "weapon_3d", "tool", "tools") else "relic"
    if key in _CREATURE_KINDS:
        if key in ("pet", "pets", "companion", "familiar"):
            return "pet"
        if key in ("mount", "mounts", "quadruped_mount"):
            return "mount"
        if key in ("creature", "creatures", "mob", "mobs", "npc", "aquatic_fish"):
            return "creature"
        return "boss"
    return "boss"


def _is_vfx_bone_name(name: str) -> bool:
    low = str(name or "").lower()
    return any(tok in low for tok in _VFX_BONE_TOKENS)


def _extract_bones(bbmodel_dict: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Extract all bone groups from both Blockbench 4.x inline outliner and 5.x groups list."""
    groups_by_uuid: Dict[str, Dict[str, Any]] = {}
    for grp in bbmodel_dict.get("groups") or []:
        if isinstance(grp, Mapping) and isinstance(grp.get("uuid"), str):
            groups_by_uuid[grp["uuid"]] = dict(grp)

    bones: List[Dict[str, Any]] = []
    seen_uuids: set[str] = set()

    def walk(node: Any, parent_uuid: Optional[str], depth: int) -> None:
        if isinstance(node, str):
            if node in groups_by_uuid:
                walk(groups_by_uuid[node], parent_uuid, depth)
            return
        if not isinstance(node, Mapping):
            return
        is_group = (
            "children" in node
            or node.get("type") == "group"
            or ("origin" in node and "from" not in node)
        )
        if not is_group:
            return
        name = str(node.get("name") or f"bone_{len(bones)}")
        uid = str(node.get("uuid") or _det_uuid(f"bone:{parent_uuid}:{name}:{depth}"))
        if uid in seen_uuids:
            return
        seen_uuids.add(uid)
        origin_raw = node.get("origin") or [0.0, 0.0, 0.0]
        origin = [
            float(origin_raw[0]) if len(origin_raw) > 0 else 0.0,
            float(origin_raw[1]) if len(origin_raw) > 1 else 0.0,
            float(origin_raw[2]) if len(origin_raw) > 2 else 0.0,
        ]
        bones.append(
            {
                "uuid": uid,
                "name": name,
                "origin": origin,
                "parent_uuid": parent_uuid,
                "depth": depth,
                "role": _classify_bone_role(name, origin, depth),
            }
        )
        for ch in node.get("children") or []:
            walk(ch, uid, depth + 1)

    for entry in bbmodel_dict.get("outliner") or []:
        walk(entry, None, 0)

    if not bones and groups_by_uuid:
        for grp in groups_by_uuid.values():
            walk(grp, None, 0)

    if not bones:
        bones.append(
            {
                "uuid": _det_uuid("synthetic_root_bone"),
                "name": "root",
                "origin": [0.0, 0.0, 0.0],
                "parent_uuid": None,
                "depth": 0,
                "role": "root",
            }
        )
    return bones


def _classify_bone_role(name: str, origin: Sequence[float], depth: int) -> str:
    low = str(name or "").lower()
    if _is_vfx_bone_name(low):
        return "vfx"
    if depth == 0 or low in ("root", "base", "main", "model", "rig"):
        return "root"
    if any(tok in low for tok in ("head", "skull", "jaw", "face", "helmet", "kabuto", "snout")) or low.startswith(
        ("h_", "hi_")
    ):
        return "head"
    is_left = (
        low.endswith("_l")
        or "_l_" in low
        or "left" in low
        or (abs(origin[0]) > 0.25 and origin[0] > 0.0)
    )
    is_right = (
        low.endswith("_r")
        or "_r_" in low
        or "right" in low
        or (abs(origin[0]) > 0.25 and origin[0] < 0.0)
    )
    if any(tok in low for tok in ("wing", "feather", "pinion")):
        return "wing_l" if is_left else ("wing_r" if is_right else "wing_l")
    if any(tok in low for tok in ("shin", "calf", "foot", "hoof", "paw", "ankle", "lower_leg")):
        return "shin_l" if is_left else ("shin_r" if is_right else "shin_l")
    if any(tok in low for tok in ("leg", "thigh", "hind", "knee")):
        return "leg_l" if is_left else ("leg_r" if is_right else "leg_l")
    if any(tok in low for tok in ("weapon", "sword", "katana", "staff", "blade", "scythe", "trident", "naginata", "odachi", "axe", "hammer", "spear", "wand")):
        return "weapon"
    if any(tok in low for tok in ("forearm", "hand", "wrist", "claw", "gauntlet")):
        return "forearm_l" if is_left else ("forearm_r" if is_right else "forearm_r")
    if any(tok in low for tok in ("arm", "shoulder", "pauldron")):
        return "arm_l" if is_left else ("arm_r" if is_right else "arm_r")
    if any(tok in low for tok in ("tail", "plume", "ribbon", "tassel", "mane", "whisker", "tentacle")):
        return "tail"
    if any(tok in low for tok in ("cape", "cloak", "skirt", "robe", "scarf", "haori", "cloth")):
        return "cape"
    if any(tok in low for tok in ("leaf", "leaves", "petal", "blossom", "fruit", "berry", "flower", "sprout", "crown", "bud")):
        return "foliage"
    if any(tok in low for tok in ("pelvis", "hip", "waist")):
        return "pelvis"
    if any(tok in low for tok in ("body", "torso", "chest", "spine", "neck", "core", "abdomen", "thorax", "stem", "stalk")):
        return "torso"
    return "other"


def _estimate_model_height(bbmodel_dict: Mapping[str, Any]) -> float:
    min_y = math.inf
    max_y = -math.inf
    for elem in bbmodel_dict.get("elements") or []:
        if not isinstance(elem, Mapping):
            continue
        frm = elem.get("from")
        to = elem.get("to")
        if isinstance(frm, Sequence) and len(frm) >= 2 and isinstance(to, Sequence) and len(to) >= 2:
            min_y = min(min_y, float(frm[1]), float(to[1]))
            max_y = max(max_y, float(frm[1]), float(to[1]))
    if not math.isfinite(min_y) or not math.isfinite(max_y):
        return 24.0
    return max(6.0, max_y - min_y)


def _kf_num(raw: Any, default: float = 0.0) -> float:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw.strip())
        except ValueError:
            return default
    return default


def animation_signature(anim: Mapping[str, Any]) -> Tuple[Tuple[str, str, Tuple[Tuple[float, float, float, float], ...]], ...]:
    """Build a deterministic canonical signature of an animation's bone keyframe tracks."""
    animators = anim.get("animators")
    if not isinstance(animators, Mapping):
        return ()
    rows: List[Tuple[str, str, Tuple[Tuple[float, float, float, float], ...]]] = []
    for uid, a_obj in animators.items():
        if not isinstance(a_obj, Mapping):
            continue
        bname = str(a_obj.get("name") or uid).lower().strip()
        kfs = a_obj.get("keyframes")
        if not isinstance(kfs, list) or not kfs:
            continue
        by_ch: Dict[str, List[Tuple[float, float, float, float]]] = {}
        for kf in kfs:
            if not isinstance(kf, Mapping):
                continue
            ch = str(kf.get("channel") or "rotation").lower().strip()
            t = round(float(kf.get("time") or 0.0), 3)
            dps = kf.get("data_points") or []
            if not dps or not isinstance(dps[0], Mapping):
                continue
            dp = dps[0]
            default_v = 1.0 if ch == "scale" else 0.0
            vx = round(_kf_num(dp.get("x", default_v), default_v), 2)
            vy = round(_kf_num(dp.get("y", default_v), default_v), 2)
            vz = round(_kf_num(dp.get("z", default_v), default_v), 2)
            by_ch.setdefault(ch, []).append((t, vx, vy, vz))
        for ch, pts in sorted(by_ch.items()):
            pts.sort()
            rows.append((bname, ch, tuple(pts)))
    rows.sort()
    return tuple(rows)


def are_animations_duplicate(anim_a: Mapping[str, Any], anim_b: Mapping[str, Any]) -> bool:
    """Return True if two animations are shallow copies or functionally identical."""
    sig_a = animation_signature(anim_a)
    sig_b = animation_signature(anim_b)
    if not sig_a or not sig_b:
        return False
    if sig_a == sig_b:
        return True
    set_a = set(sig_a)
    set_b = set(sig_b)
    union = len(set_a | set_b)
    if union == 0:
        return False
    jaccard = len(set_a & set_b) / float(union)
    return jaccard >= 0.92


def _hide_vfx_in_clip(anim: Dict[str, Any], vfx_bones: Sequence[Mapping[str, Any]]) -> None:
    """Force every VFX bone to scale=[0, 0, 0] for the full duration of a clip."""
    if not vfx_bones:
        return
    length = max(0.5, float(anim.get("length") or 2.0))
    animators = anim.setdefault("animators", {})
    name_to_key: Dict[str, str] = {}
    for k, v in animators.items():
        if isinstance(v, Mapping) and v.get("name"):
            name_to_key[str(v["name"]).lower()] = str(k)

    for vb in vfx_bones:
        uid = vb["uuid"]
        bname = vb["name"]
        key = uid if uid in animators else name_to_key.get(bname.lower(), uid)
        entry = animators.get(key)
        if not isinstance(entry, dict):
            entry = {"name": bname, "type": "bone", "keyframes": []}
            animators[key] = entry
        kept = [
            kf
            for kf in (entry.get("keyframes") or [])
            if str(kf.get("channel", "")).lower() != "scale"
        ]
        kept.append(_make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{anim.get('name')}:{bname}:hide:0"))
        kept.append(_make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{anim.get('name')}:{bname}:hide:1"))
        entry["keyframes"] = kept


def _build_anim_dict(
    name: str,
    loop_mode: str,
    length: float,
    animators: Dict[str, Dict[str, Any]],
    model_id: str,
) -> Dict[str, Any]:
    return {
        "uuid": _det_uuid(f"anim:{model_id}:{name}"),
        "name": name,
        "loop": loop_mode,
        "override": False,
        "length": round(float(length), 3),
        "snapping": 24,
        "selected": False,
        "anim_time_update": "",
        "blend_weight": "",
        "start_delay": "",
        "loop_delay": "",
        "animators": animators,
    }


def _add_track(
    animators: Dict[str, Dict[str, Any]],
    bone: Mapping[str, Any],
    keyframes: List[Dict[str, Any]],
) -> None:
    if not keyframes:
        return
    uid = bone["uuid"]
    entry = animators.setdefault(uid, {"name": bone["name"], "type": "bone", "keyframes": []})
    entry["keyframes"].extend(keyframes)


# ---------------------------------------------------------------------------
# 1. Full 5-State Commercial Animation Completer + Crop Physics Suite
# ---------------------------------------------------------------------------


def _synthesize_creature_idle(bones: Sequence[Mapping[str, Any]], model_id: str) -> Dict[str, Any]:
    length = 2.4
    samples = 12
    animators: Dict[str, Dict[str, Any]] = {}
    vfx_bones = [b for b in bones if b["role"] == "vfx"]

    for b in bones:
        role = b["role"]
        depth = int(b["depth"])
        bname = b["name"]
        kfs: List[Dict[str, Any]] = []
        if role == "vfx":
            kfs.append(_make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{model_id}:idle:{bname}:s0"))
            kfs.append(_make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{model_id}:idle:{bname}:s1"))
        elif role == "root":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                bob = 0.25 * math.sin(2.0 * math.pi * u)
                kfs.append(_make_kf("position", t, (0.0, bob, 0.0), "catmullrom", f"{model_id}:idle:{bname}:p:{i}"))
        elif role in ("torso", "pelvis"):
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                pitch = 2.6 * math.sin(2.0 * math.pi * u)
                sway = 1.4 * math.sin(2.0 * math.pi * u - 0.6)
                kfs.append(_make_kf("rotation", t, (pitch, sway, 0.0), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        elif role == "head":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                pitch = -1.8 * math.sin(2.0 * math.pi * u - 0.5)
                yaw = 4.5 * math.sin(2.0 * math.pi * u + 0.4)
                kfs.append(_make_kf("rotation", t, (pitch, yaw, 0.0), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        elif role in ("wing_l", "wing_r"):
            sign = 1.0 if role == "wing_l" else -1.0
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                flap = sign * (8.0 + 9.0 * math.sin(2.0 * math.pi * u - depth * 0.45))
                kfs.append(_make_kf("rotation", t, (2.0, 0.0, flap), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        elif role in ("tail", "cape"):
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                lag = depth * 0.55
                amp = 6.5 + depth * 2.5
                yaw = amp * math.sin(2.0 * math.pi * u - lag)
                pitch = 3.5 * math.cos(2.0 * math.pi * u - lag)
                kfs.append(_make_kf("rotation", t, (pitch, yaw, 0.0), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        elif role in ("arm_l", "arm_r", "forearm_l", "forearm_r", "weapon"):
            sign = 1.0 if "l" in role else -1.0
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                pitch = 3.2 * math.sin(2.0 * math.pi * u - 0.4 * depth)
                roll = sign * (2.5 + 1.8 * math.cos(2.0 * math.pi * u))
                kfs.append(_make_kf("rotation", t, (pitch, 0.0, roll), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        else:
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                wobble = 1.6 * math.sin(2.0 * math.pi * u - depth * 0.35)
                kfs.append(_make_kf("rotation", t, (wobble, 0.0, 0.0), "catmullrom", f"{model_id}:idle:{bname}:r:{i}"))
        _add_track(animators, b, kfs)

    anim = _build_anim_dict("idle", "loop", length, animators, model_id)
    _hide_vfx_in_clip(anim, vfx_bones)
    return anim


def _synthesize_creature_walk(
    bones: Sequence[Mapping[str, Any]], model_id: str, model_height: float
) -> Dict[str, Any]:
    """Contra-pposto gait with 2x stride-frequency root vertical bob and leg swing."""
    length = 1.2
    samples = 12
    bob_amp = min(1.5, max(0.65, model_height * 0.04))
    animators: Dict[str, Dict[str, Any]] = {}
    vfx_bones = [b for b in bones if b["role"] == "vfx"]

    for b in bones:
        role = b["role"]
        depth = int(b["depth"])
        bname = b["name"]
        kfs: List[Dict[str, Any]] = []
        if role == "vfx":
            kfs.append(_make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{model_id}:walk:{bname}:s0"))
            kfs.append(_make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{model_id}:walk:{bname}:s1"))
        elif role == "root":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                # 2x stride-frequency vertical bob: lowest at passing poses (u=0.25, 0.75)
                y_bob = -bob_amp * abs(math.sin(2.0 * math.pi * u))
                x_sway = 0.55 * math.sin(2.0 * math.pi * u)
                roll = 2.2 * math.sin(2.0 * math.pi * u)
                kfs.append(_make_kf("position", t, (x_sway, y_bob, 0.0), "catmullrom", f"{model_id}:walk:{bname}:p:{i}"))
                kfs.append(_make_kf("rotation", t, (3.0, 0.0, roll), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role == "pelvis":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                yaw = 8.0 * math.sin(2.0 * math.pi * u)
                kfs.append(_make_kf("rotation", t, (4.0, yaw, -2.0 * math.sin(2.0 * math.pi * u)), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role == "torso":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                # Contra-pposto counter-rotation opposing pelvis yaw
                yaw = -6.0 * math.sin(2.0 * math.pi * u - 0.35)
                pitch = 5.5 + 2.2 * math.cos(4.0 * math.pi * u)
                kfs.append(_make_kf("rotation", t, (pitch, yaw, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role == "head":
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                yaw = 4.2 * math.sin(2.0 * math.pi * u - 0.35)
                pitch = -2.5 + 1.8 * math.cos(4.0 * math.pi * u)
                kfs.append(_make_kf("rotation", t, (pitch, yaw, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role in ("leg_l", "leg_r"):
            phase = 0.0 if role == "leg_l" else math.pi
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                swing = 28.0 * math.sin(2.0 * math.pi * u + phase)
                kfs.append(_make_kf("rotation", t, (swing, 0.0, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role in ("shin_l", "shin_r"):
            phase = 0.0 if role == "shin_l" else math.pi
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                knee = 24.0 * max(0.0, math.cos(2.0 * math.pi * u + phase))
                kfs.append(_make_kf("rotation", t, (knee, 0.0, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role in ("arm_l", "arm_r", "forearm_l", "forearm_r", "weapon"):
            # Opposite phase to ipsilateral leg
            phase = math.pi if "l" in role else 0.0
            amp = 22.0 if "arm" in role else 14.0
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                swing = amp * math.sin(2.0 * math.pi * u + phase - 0.25 * depth)
                kfs.append(_make_kf("rotation", t, (swing, 0.0, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role in ("wing_l", "wing_r"):
            sign = 1.0 if role == "wing_l" else -1.0
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                flap = sign * (12.0 + 14.0 * math.sin(2.0 * math.pi * u - depth * 0.4))
                kfs.append(_make_kf("rotation", t, (4.0, 0.0, flap), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        elif role in ("tail", "cape"):
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                lag = depth * 0.55
                amp = 10.0 + depth * 3.2
                yaw = amp * math.sin(2.0 * math.pi * u - lag)
                kfs.append(_make_kf("rotation", t, (6.0, yaw, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        else:
            for i in range(samples + 1):
                u = i / float(samples)
                t = u * length
                kfs.append(_make_kf("rotation", t, (3.5 * math.sin(2.0 * math.pi * u), 0.0, 0.0), "catmullrom", f"{model_id}:walk:{bname}:r:{i}"))
        _add_track(animators, b, kfs)

    anim = _build_anim_dict("walk", "loop", length, animators, model_id)
    _hide_vfx_in_clip(anim, vfx_bones)
    return anim


def _synthesize_creature_attack(bones: Sequence[Mapping[str, Any]], model_id: str) -> Dict[str, Any]:
    """4-stage melee/strike arc: anticipation -> smear snap -> 3-frame hitstop -> overshoot settle."""
    length = 1.4
    animators: Dict[str, Dict[str, Any]] = {}

    for b in bones:
        role = b["role"]
        bname = b["name"]
        kfs: List[Dict[str, Any]] = []
        if role == "vfx":
            kfs.extend(
                [
                    _make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{model_id}:atk:{bname}:s0"),
                    _make_kf("scale", 0.42, (1.15, 1.15, 1.15), "step", f"{model_id}:atk:{bname}:s1"),
                    _make_kf("scale", 0.78, (0.0, 0.0, 0.0), "step", f"{model_id}:atk:{bname}:s2"),
                    _make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{model_id}:atk:{bname}:s3"),
                    _make_kf("rotation", 0.42, (-12.0, -35.0, 0.0), "linear", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.64, (14.0, 48.0, 0.0), "linear", f"{model_id}:atk:{bname}:r1"),
                ]
            )
        elif role == "root":
            kfs.extend(
                [
                    _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:p0"),
                    _make_kf("position", 0.30, (0.0, -0.8, 1.4), "catmullrom", f"{model_id}:atk:{bname}:p1"),
                    _make_kf("position", 0.50, (0.0, 0.4, -2.6), "linear", f"{model_id}:atk:{bname}:p2"),
                    _make_kf("position", 0.62, (0.0, 0.4, -2.6), "linear", f"{model_id}:atk:{bname}:p3"),
                    _make_kf("position", 0.85, (0.0, -0.3, -1.0), "catmullrom", f"{model_id}:atk:{bname}:p4"),
                    _make_kf("position", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:p5"),
                ]
            )
        elif role in ("torso", "pelvis"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.30, (-14.0, -28.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.50, (24.0, 32.0, 0.0), "linear", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", 0.62, (24.0, 32.0, 0.0), "linear", f"{model_id}:atk:{bname}:r3"),
                    _make_kf("rotation", 0.82, (28.0, 36.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r4"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r5"),
                ]
            )
        elif role in ("arm_r", "forearm_r", "weapon"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.30, (-96.0, -22.0, -18.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.50, (48.0, 28.0, 12.0), "linear", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", 0.62, (48.0, 28.0, 12.0), "linear", f"{model_id}:atk:{bname}:r3"),
                    _make_kf("rotation", 0.80, (56.0, 32.0, 14.0), "catmullrom", f"{model_id}:atk:{bname}:r4"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r5"),
                    _make_kf("scale", 0.0, (1.0, 1.0, 1.0), "step", f"{model_id}:atk:{bname}:sc0"),
                    _make_kf("scale", 0.44, (1.0, 1.18, 1.0), "step", f"{model_id}:atk:{bname}:sc1"),
                    _make_kf("scale", 0.56, (1.0, 1.0, 1.0), "step", f"{model_id}:atk:{bname}:sc2"),
                ]
            )
        elif role in ("arm_l", "forearm_l"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.30, (22.0, 16.0, 14.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.50, (-30.0, -18.0, 20.0), "linear", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", 0.62, (-30.0, -18.0, 20.0), "linear", f"{model_id}:atk:{bname}:r3"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r4"),
                ]
            )
        elif role == "head":
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.30, (-10.0, 14.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.50, (12.0, -16.0, 0.0), "linear", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", 0.62, (12.0, -16.0, 0.0), "linear", f"{model_id}:atk:{bname}:r3"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r4"),
                ]
            )
        elif role in ("wing_l", "wing_r"):
            sign = 1.0 if role == "wing_l" else -1.0
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.30, (-12.0, 0.0, sign * 28.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.52, (16.0, 0.0, -sign * 14.0), "catmullrom", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r3"),
                ]
            )
        else:
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r0"),
                    _make_kf("rotation", 0.35, (-8.0, -10.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r1"),
                    _make_kf("rotation", 0.55, (12.0, 14.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r2"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:atk:{bname}:r3"),
                ]
            )
        _add_track(animators, b, kfs)

    return _build_anim_dict("attack", "once", length, animators, model_id)


def _synthesize_creature_skill_cast(
    bones: Sequence[Mapping[str, Any]], model_id: str, model_height: float
) -> Dict[str, Any]:
    """Distinct channeled burst / summon skill_cast choreography (non-duplicate of attack)."""
    length = 2.2
    lift = min(3.2, max(1.4, model_height * 0.11))
    animators: Dict[str, Dict[str, Any]] = {}

    for b in bones:
        role = b["role"]
        depth = int(b["depth"])
        bname = b["name"]
        kfs: List[Dict[str, Any]] = []
        if role == "vfx":
            kfs.extend(
                [
                    _make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{model_id}:cast:{bname}:s0"),
                    _make_kf("scale", 0.45, (0.65, 0.65, 0.65), "catmullrom", f"{model_id}:cast:{bname}:s1"),
                    _make_kf("scale", 1.05, (1.35, 1.35, 1.35), "catmullrom", f"{model_id}:cast:{bname}:s2"),
                    _make_kf("scale", 1.45, (1.55, 1.55, 1.55), "catmullrom", f"{model_id}:cast:{bname}:s3"),
                    _make_kf("scale", 1.72, (0.0, 0.0, 0.0), "step", f"{model_id}:cast:{bname}:s4"),
                    _make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{model_id}:cast:{bname}:s5"),
                    _make_kf("rotation", 0.45, (0.0, 0.0, 0.0), "linear", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 1.55, (0.0, 360.0, 0.0), "linear", f"{model_id}:cast:{bname}:r1"),
                ]
            )
        elif role == "root":
            kfs.extend(
                [
                    _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:p0"),
                    _make_kf("position", 0.35, (0.0, -0.9, 0.0), "catmullrom", f"{model_id}:cast:{bname}:p1"),
                    _make_kf("position", 0.95, (0.0, lift, 0.0), "catmullrom", f"{model_id}:cast:{bname}:p2"),
                    _make_kf("position", 1.32, (0.0, lift + 0.6, 0.0), "catmullrom", f"{model_id}:cast:{bname}:p3"),
                    _make_kf("position", 1.58, (0.0, -0.5, -1.2), "catmullrom", f"{model_id}:cast:{bname}:p4"),
                    _make_kf("position", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:p5"),
                ]
            )
        elif role in ("torso", "pelvis"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.45, (-12.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.05, (-22.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", 1.48, (26.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                    _make_kf("rotation", 1.75, (18.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r4"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r5"),
                ]
            )
        elif role == "head":
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.55, (-24.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.15, (-30.0, 4.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", 1.50, (16.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r4"),
                ]
            )
        elif role in ("arm_l", "arm_r", "forearm_l", "forearm_r", "weapon"):
            # Symmetric dual-arm skyward channel -> wide radial burst release
            sign = 1.0 if "l" in role else -1.0
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.55, (-68.0, sign * 18.0, sign * 36.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.12, (-84.0, sign * 24.0, sign * 48.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", 1.50, (18.0, -sign * 22.0, sign * 58.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                    _make_kf("rotation", 1.82, (8.0, -sign * 8.0, sign * 16.0), "catmullrom", f"{model_id}:cast:{bname}:r4"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r5"),
                ]
            )
        elif role in ("wing_l", "wing_r"):
            sign = 1.0 if role == "wing_l" else -1.0
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.65, (-16.0, 0.0, sign * 42.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.25, (-22.0, 0.0, sign * 54.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", 1.55, (14.0, 0.0, -sign * 20.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r4"),
                ]
            )
        elif role in ("tail", "cape"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.70, (24.0 + depth * 4.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.35, (34.0 + depth * 5.0, 12.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", 1.65, (-14.0, -10.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r4"),
                ]
            )
        else:
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r0"),
                    _make_kf("rotation", 0.85, (-14.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r1"),
                    _make_kf("rotation", 1.50, (16.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r2"),
                    _make_kf("rotation", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:cast:{bname}:r3"),
                ]
            )
        _add_track(animators, b, kfs)

    return _build_anim_dict("skill_cast", "once", length, animators, model_id)


def _synthesize_creature_death(
    bones: Sequence[Mapping[str, Any]], model_id: str, model_height: float
) -> Dict[str, Any]:
    """Dramatic collapse-to-ground fade with hold on final fallen pose and hidden VFX."""
    length = 1.8
    drop_y = -min(9.5, max(3.5, model_height * 0.28))
    animators: Dict[str, Dict[str, Any]] = {}
    vfx_bones = [b for b in bones if b["role"] == "vfx"]

    for b in bones:
        role = b["role"]
        bname = b["name"]
        kfs: List[Dict[str, Any]] = []
        if role == "vfx":
            kfs.append(_make_kf("scale", 0.0, (0.0, 0.0, 0.0), "step", f"{model_id}:death:{bname}:s0"))
            kfs.append(_make_kf("scale", length, (0.0, 0.0, 0.0), "step", f"{model_id}:death:{bname}:s1"))
        elif role == "root":
            kfs.extend(
                [
                    _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:p0"),
                    _make_kf("position", 0.35, (0.0, -0.6, 1.0), "catmullrom", f"{model_id}:death:{bname}:p1"),
                    _make_kf("position", 1.05, (0.0, drop_y, 2.2), "catmullrom", f"{model_id}:death:{bname}:p2"),
                    _make_kf("position", 1.32, (0.0, drop_y + 0.55, 2.4), "catmullrom", f"{model_id}:death:{bname}:p3"),
                    _make_kf("position", length, (0.0, drop_y, 2.5), "catmullrom", f"{model_id}:death:{bname}:p4"),
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 0.35, (-16.0, 8.0, 4.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", 1.05, (80.0, 12.0, 10.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                    _make_kf("rotation", 1.35, (86.0, 12.0, 10.0), "catmullrom", f"{model_id}:death:{bname}:r3"),
                    _make_kf("rotation", length, (84.0, 12.0, 10.0), "catmullrom", f"{model_id}:death:{bname}:r4"),
                ]
            )
        elif role in ("torso", "pelvis"):
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 0.35, (-20.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", 1.10, (14.0, 0.0, 6.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                    _make_kf("rotation", length, (12.0, 0.0, 6.0), "catmullrom", f"{model_id}:death:{bname}:r3"),
                ]
            )
        elif role == "head":
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 0.32, (-26.0, 12.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", 1.15, (28.0, 22.0, 16.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                    _make_kf("rotation", length, (26.0, 22.0, 16.0), "catmullrom", f"{model_id}:death:{bname}:r3"),
                ]
            )
        elif role in ("arm_l", "arm_r", "forearm_l", "forearm_r", "weapon"):
            sign = 1.0 if "l" in role else -1.0
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 0.35, (-32.0, 0.0, sign * 35.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", 1.15, (-74.0, sign * 18.0, sign * 24.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                    _make_kf("rotation", length, (-72.0, sign * 18.0, sign * 24.0), "catmullrom", f"{model_id}:death:{bname}:r3"),
                ]
            )
        elif role in ("leg_l", "leg_r", "shin_l", "shin_r"):
            sign = 1.0 if "l" in role else -1.0
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 0.55, (34.0, 0.0, sign * 8.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", length, (18.0, 0.0, sign * 14.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                ]
            )
        else:
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r0"),
                    _make_kf("rotation", 1.10, (24.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r1"),
                    _make_kf("rotation", length, (22.0, 0.0, 0.0), "catmullrom", f"{model_id}:death:{bname}:r2"),
                ]
            )
        _add_track(animators, b, kfs)

    anim = _build_anim_dict("death", "hold", length, animators, model_id)
    _hide_vfx_in_clip(anim, vfx_bones)
    return anim


def _synthesize_crop_suite(bones: Sequence[Mapping[str, Any]], model_id: str) -> List[Dict[str, Any]]:
    """Build the full 7-clip Crop Physics animation suite."""
    clips: List[Dict[str, Any]] = []

    # 1. idle_sway
    len_idle = 2.8
    anim_idle: Dict[str, Dict[str, Any]] = {}
    for b in bones:
        depth = int(b["depth"])
        amp = 4.5 + depth * 2.5
        kfs = []
        for i in range(13):
            u = i / 12.0
            t = u * len_idle
            rx = amp * math.sin(2.0 * math.pi * u - depth * 0.45)
            rz = (amp * 0.7) * math.cos(2.0 * math.pi * u * 1.0 - depth * 0.35)
            kfs.append(_make_kf("rotation", t, (rx, 0.0, rz), "catmullrom", f"{model_id}:idle_sway:{b['name']}:{i}"))
        _add_track(anim_idle, b, kfs)
    clips.append(_build_anim_dict("idle_sway", "loop", len_idle, anim_idle, model_id))

    # 2. grow_pop (squash-and-stretch stage promotion pop)
    len_grow = 0.6
    anim_grow: Dict[str, Dict[str, Any]] = {}
    for b in bones:
        kfs = [
            _make_kf("scale", 0.0, (0.55, 0.45, 0.55), "catmullrom", f"{model_id}:grow_pop:{b['name']}:s0"),
            _make_kf("scale", 0.16, (1.24, 0.74, 1.24), "catmullrom", f"{model_id}:grow_pop:{b['name']}:s1"),
            _make_kf("scale", 0.32, (0.88, 1.22, 0.88), "catmullrom", f"{model_id}:grow_pop:{b['name']}:s2"),
            _make_kf("scale", 0.46, (1.06, 0.96, 1.06), "catmullrom", f"{model_id}:grow_pop:{b['name']}:s3"),
            _make_kf("scale", len_grow, (1.0, 1.0, 1.0), "catmullrom", f"{model_id}:grow_pop:{b['name']}:s4"),
        ]
        _add_track(anim_grow, b, kfs)
    clips.append(_build_anim_dict("grow_pop", "once", len_grow, anim_grow, model_id))

    # 3-6. rustle_n, rustle_s, rustle_e, rustle_w (damped spring impulse per compass direction)
    rustle_specs = (
        ("rustle_n", -24.0, 0.0),
        ("rustle_s", 24.0, 0.0),
        ("rustle_e", 0.0, -24.0),
        ("rustle_w", 0.0, 24.0),
    )
    len_rustle = 0.75
    for clip_name, peak_x, peak_z in rustle_specs:
        anim_r: Dict[str, Dict[str, Any]] = {}
        for b in bones:
            depth = int(b["depth"])
            scale_d = 1.0 + depth * 0.25
            kfs = []
            for i in range(11):
                u = i / 10.0
                t = u * len_rustle
                env = math.exp(-4.2 * u) * math.sin(2.5 * math.pi * u) if i < 10 else 0.0
                rx = peak_x * scale_d * env
                rz = peak_z * scale_d * env
                kfs.append(_make_kf("rotation", t, (rx, 0.0, rz), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:{i}"))
            _add_track(anim_r, b, kfs)
        clips.append(_build_anim_dict(clip_name, "once", len_rustle, anim_r, model_id))

    # 7. harvest_burst (ballistic pop-out tumble & squash-and-pop harvest)
    len_burst = 0.55
    anim_burst: Dict[str, Dict[str, Any]] = {}
    root_bone = bones[0]
    for b in bones:
        kfs = []
        if b["uuid"] == root_bone["uuid"]:
            kfs.extend(
                [
                    _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:harvest_burst:p0"),
                    _make_kf("position", 0.18, (0.8, 6.2, -0.6), "catmullrom", f"{model_id}:harvest_burst:p1"),
                    _make_kf("position", 0.38, (1.5, 4.4, -1.2), "catmullrom", f"{model_id}:harvest_burst:p2"),
                    _make_kf("position", len_burst, (2.0, 0.0, -1.6), "catmullrom", f"{model_id}:harvest_burst:p3"),
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "linear", f"{model_id}:harvest_burst:r0"),
                    _make_kf("rotation", 0.28, (180.0, 120.0, 60.0), "linear", f"{model_id}:harvest_burst:r1"),
                    _make_kf("rotation", len_burst, (360.0, 240.0, 120.0), "linear", f"{model_id}:harvest_burst:r2"),
                    _make_kf("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom", f"{model_id}:harvest_burst:s0"),
                    _make_kf("scale", 0.14, (1.22, 0.82, 1.22), "catmullrom", f"{model_id}:harvest_burst:s1"),
                    _make_kf("scale", 0.36, (1.05, 1.05, 1.05), "catmullrom", f"{model_id}:harvest_burst:s2"),
                    _make_kf("scale", len_burst, (0.25, 0.25, 0.25), "catmullrom", f"{model_id}:harvest_burst:s3"),
                ]
            )
        else:
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:harvest_burst:{b['name']}:r0"),
                    _make_kf("rotation", 0.25, (28.0, 0.0, -18.0), "catmullrom", f"{model_id}:harvest_burst:{b['name']}:r1"),
                    _make_kf("rotation", len_burst, (-16.0, 0.0, 14.0), "catmullrom", f"{model_id}:harvest_burst:{b['name']}:r2"),
                ]
            )
        _add_track(anim_burst, b, kfs)
    clips.append(_build_anim_dict("harvest_burst", "once", len_burst, anim_burst, model_id))

    return clips


def _synthesize_prop_clip(
    bones: Sequence[Mapping[str, Any]],
    model_id: str,
    clip_name: str,
    is_furniture: bool,
) -> Dict[str, Any]:
    """Generate clean grounded furniture or weapon/relic idle/activate/inspect animations."""
    animators: Dict[str, Dict[str, Any]] = {}
    secondary_bones = [b for b in bones if b["role"] != "root"]
    target_bones = secondary_bones if (is_furniture and secondary_bones) else list(bones)

    if clip_name == "idle":
        length = 2.4
        for b in target_bones:
            kfs = []
            if is_furniture:
                # Never tilt furniture roots off the floor; use subtle vertical shimmer or accent sway
                if b["role"] == "root":
                    for i in range(9):
                        u = i / 8.0
                        sc = 1.0 + 0.012 * math.sin(2.0 * math.pi * u)
                        kfs.append(_make_kf("scale", u * length, (1.0, sc, 1.0), "catmullrom", f"{model_id}:idle:{b['name']}:{i}"))
                else:
                    for i in range(9):
                        u = i / 8.0
                        dy = 0.25 * math.sin(2.0 * math.pi * u)
                        kfs.append(_make_kf("position", u * length, (0.0, dy, 0.0), "catmullrom", f"{model_id}:idle:{b['name']}:{i}"))
            else:
                for i in range(9):
                    u = i / 8.0
                    dy = 0.45 * math.sin(2.0 * math.pi * u)
                    rz = 2.5 * math.sin(2.0 * math.pi * u)
                    kfs.append(_make_kf("position", u * length, (0.0, dy, 0.0), "catmullrom", f"{model_id}:idle:{b['name']}:p:{i}"))
                    kfs.append(_make_kf("rotation", u * length, (0.0, 0.0, rz), "catmullrom", f"{model_id}:idle:{b['name']}:r:{i}"))
            _add_track(animators, b, kfs)
        return _build_anim_dict("idle", "loop", length, animators, model_id)

    # activate (furniture) or inspect (weapon/relic)
    length = 1.6
    for b in target_bones:
        kfs = []
        if is_furniture:
            if b["role"] == "root":
                kfs.extend(
                    [
                        _make_kf("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:s0"),
                        _make_kf("scale", 0.35, (1.05, 0.94, 1.05), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:s1"),
                        _make_kf("scale", 0.75, (0.98, 1.06, 0.98), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:s2"),
                        _make_kf("scale", length, (1.0, 1.0, 1.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:s3"),
                    ]
                )
            else:
                kfs.extend(
                    [
                        _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p0"),
                        _make_kf("position", 0.55, (0.0, 1.6, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p1"),
                        _make_kf("position", 1.10, (0.0, 1.2, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p2"),
                        _make_kf("position", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p3"),
                        _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r0"),
                        _make_kf("rotation", 0.80, (0.0, 180.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r1"),
                        _make_kf("rotation", length, (0.0, 360.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r2"),
                    ]
                )
        else:
            kfs.extend(
                [
                    _make_kf("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r0"),
                    _make_kf("rotation", 0.40, (-12.0, 90.0, 10.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r1"),
                    _make_kf("rotation", 0.85, (8.0, 210.0, -8.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r2"),
                    _make_kf("rotation", 1.25, (-6.0, 315.0, 4.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r3"),
                    _make_kf("rotation", length, (0.0, 360.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:r4"),
                    _make_kf("position", 0.0, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p0"),
                    _make_kf("position", 0.80, (0.0, 1.4, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p1"),
                    _make_kf("position", length, (0.0, 0.0, 0.0), "catmullrom", f"{model_id}:{clip_name}:{b['name']}:p2"),
                ]
            )
        _add_track(animators, b, kfs)
    return _build_anim_dict(clip_name, "once", length, animators, model_id)


def ensure_commercial_animations(
    bbmodel_dict: Mapping[str, Any],
    asset_kind: str = "boss",
) -> Dict[str, Any]:
    """Guarantee commercial-grade, non-duplicated animations tailored to asset_kind.

    Returns a deep-copied .bbmodel dictionary with completed animations.
    """
    out = copy.deepcopy(dict(bbmodel_dict))
    kind = _normalize_asset_kind(asset_kind)
    model_id = _slugify(str(out.get("model_identifier") or out.get("name") or "omni_model"))
    bones = _extract_bones(out)
    vfx_bones = [b for b in bones if b["role"] == "vfx"]
    height = _estimate_model_height(out)

    existing_raw = [a for a in (out.get("animations") or []) if isinstance(a, dict)]

    if kind == "crop":
        out["animations"] = _synthesize_crop_suite(bones, model_id)
        return out

    if kind in ("furniture", "weapon", "relic"):
        is_furniture = kind == "furniture"
        secondary_name = "activate" if is_furniture else "inspect"
        forbidden = {"walk", "run", "death", "die", "attack", "skill_cast"}
        kept_by_name: Dict[str, Dict[str, Any]] = {}
        for anim in existing_raw:
            aname = str(anim.get("name") or "").strip().lower()
            if not aname or aname in forbidden:
                continue
            if aname == "action" and secondary_name not in kept_by_name:
                renamed = copy.deepcopy(anim)
                renamed["name"] = secondary_name
                kept_by_name[secondary_name] = renamed
            elif aname in ("idle", "activate", "inspect"):
                kept_by_name[aname] = anim

        if is_furniture:
            # Strip any root-bone rotation keyframes that would tip furniture off the ground
            root_uuids = {b["uuid"] for b in bones if b["role"] == "root"}
            root_names = {b["name"].lower() for b in bones if b["role"] == "root"}
            for anim in kept_by_name.values():
                for a_uid, a_obj in (anim.get("animators") or {}).items():
                    if not isinstance(a_obj, dict):
                        continue
                    if a_uid in root_uuids or str(a_obj.get("name", "")).lower() in root_names:
                        a_obj["keyframes"] = [
                            kf
                            for kf in (a_obj.get("keyframes") or [])
                            if str(kf.get("channel", "")).lower() != "rotation"
                        ]

        if "idle" not in kept_by_name or not animation_signature(kept_by_name["idle"]):
            kept_by_name["idle"] = _synthesize_prop_clip(bones, model_id, "idle", is_furniture)
        if (
            secondary_name not in kept_by_name
            or not animation_signature(kept_by_name[secondary_name])
            or are_animations_duplicate(kept_by_name["idle"], kept_by_name[secondary_name])
        ):
            kept_by_name[secondary_name] = _synthesize_prop_clip(
                bones, model_id, secondary_name, is_furniture
            )

        ordered = [kept_by_name["idle"], kept_by_name[secondary_name]]
        for k, v in kept_by_name.items():
            if k not in ("idle", secondary_name):
                ordered.append(v)
        out["animations"] = ordered
        return out

    # Creature / Boss / Pet / Mount: guarantee 5 distinct non-duplicated animations
    existing_by_name: Dict[str, Dict[str, Any]] = {}
    extras: List[Dict[str, Any]] = []
    for anim in existing_raw:
        aname = str(anim.get("name") or "").strip().lower()
        if not aname:
            continue
        if aname in REQUIRED_CREATURE_ANIMS:
            existing_by_name[aname] = anim
        elif aname == "cast" and "skill_cast" not in existing_by_name:
            cand = copy.deepcopy(anim)
            cand["name"] = "skill_cast"
            existing_by_name["skill_cast"] = cand
        else:
            extras.append(anim)

    synth_map = {
        "idle": lambda: _synthesize_creature_idle(bones, model_id),
        "walk": lambda: _synthesize_creature_walk(bones, model_id, height),
        "attack": lambda: _synthesize_creature_attack(bones, model_id),
        "skill_cast": lambda: _synthesize_creature_skill_cast(bones, model_id, height),
        "death": lambda: _synthesize_creature_death(bones, model_id, height),
    }

    final_required: List[Dict[str, Any]] = []
    for state_name in REQUIRED_CREATURE_ANIMS:
        cand = existing_by_name.get(state_name)
        valid_cand = cand is not None and bool(animation_signature(cand))
        if valid_cand and cand is not None:
            is_dup = any(are_animations_duplicate(cand, prev) for prev in final_required)
            if is_dup:
                valid_cand = False
        chosen = cand if (valid_cand and cand is not None) else synth_map[state_name]()
        chosen["name"] = state_name
        if state_name in ("idle", "walk", "death"):
            _hide_vfx_in_clip(chosen, vfx_bones)
        final_required.append(chosen)

    # Keep non-duplicate custom extra clips (such as flight, roar, takeoff)
    final_all = list(final_required)
    for ex in extras:
        if animation_signature(ex) and not any(are_animations_duplicate(ex, k) for k in final_all):
            final_all.append(ex)

    out["animations"] = final_all
    return out


# ---------------------------------------------------------------------------
# 2. Oklch Chroma Elemental Skin Variant Generator
# ---------------------------------------------------------------------------


def _srgb_u8_to_oklab_np(
    rgb_u8: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    rgb = rgb_u8.astype(np.float64) * (1.0 / 255.0)
    lin = np.where(
        rgb <= 0.04045,
        rgb * (1.0 / 12.92),
        np.power(np.clip((rgb + 0.055) * (1.0 / 1.055), 0.0, 1.0), 2.4),
    )
    r = lin[..., 0]
    g = lin[..., 1]
    b = lin[..., 2]
    l_c = np.cbrt(np.clip(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b, 0.0, None))
    m_c = np.cbrt(np.clip(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b, 0.0, None))
    s_c = np.cbrt(np.clip(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b, 0.0, None))
    L = 0.2104542553 * l_c + 0.7936177850 * m_c - 0.0040720468 * s_c
    a = 1.9779984951 * l_c - 2.4285922050 * m_c + 0.4505937099 * s_c
    b_ch = 0.0259040371 * l_c + 0.7827717662 * m_c - 0.8086757660 * s_c
    return L, a, b_ch


def _oklab_to_linear_srgb_np(
    L: np.ndarray, a: np.ndarray, b_ch: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    l_c = L + 0.3963377774 * a + 0.2158037573 * b_ch
    m_c = L - 0.1055613458 * a - 0.0638541728 * b_ch
    s_c = L - 0.0894841775 * a - 1.2914855480 * b_ch
    l3 = l_c * l_c * l_c
    m3 = m_c * m_c * m_c
    s3 = s_c * s_c * s_c
    r = 4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3
    g = -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3
    b = -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3
    return r, g, b


def _oklab_to_srgb_u8_gamut_safe(
    L: np.ndarray, a: np.ndarray, b_ch: np.ndarray
) -> np.ndarray:
    """Convert Oklab (L, a, b) to uint8 sRGB while compressing chroma inside sRGB gamut to preserve L."""
    r, g, b = _oklab_to_linear_srgb_np(L, a, b_ch)
    oob = (r < 0.0) | (r > 1.0) | (g < 0.0) | (g > 1.0) | (b < 0.0) | (b > 1.0)
    if np.any(oob):
        lo = np.zeros_like(L)
        hi = np.ones_like(L)
        a_work = a.copy()
        b_work = b_ch.copy()
        for _ in range(8):
            mid = 0.5 * (lo + hi)
            rm, gm, bm = _oklab_to_linear_srgb_np(L, a_work * mid, b_work * mid)
            ok = (rm >= 0.0) & (rm <= 1.0) & (gm >= 0.0) & (gm <= 1.0) & (bm >= 0.0) & (bm <= 1.0)
            lo = np.where(oob & ok, mid, lo)
            hi = np.where(oob & (~ok), mid, hi)
        scale = np.where(oob, lo, 1.0)
        r, g, b = _oklab_to_linear_srgb_np(L, a * scale, b_ch * scale)

    lin = np.stack([np.clip(r, 0.0, 1.0), np.clip(g, 0.0, 1.0), np.clip(b, 0.0, 1.0)], axis=-1)
    srgb = np.where(
        lin <= 0.0031308,
        12.92 * lin,
        1.055 * np.power(np.clip(lin, 0.0, 1.0), 1.0 / 2.4) - 0.055,
    )
    return np.clip(np.rint(srgb * 255.0), 0.0, 255.0).astype(np.uint8)


def _decode_bb_texture_rgba(tex_entry: Mapping[str, Any]) -> Optional[np.ndarray]:
    src = str(tex_entry.get("source") or "").strip()
    if not src:
        return None
    m = _DATA_URI_RE.match(src)
    b64 = m.group(1) if m else src
    try:
        raw = base64.b64decode(b64, validate=False)
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        return np.asarray(img, dtype=np.uint8)
    except Exception:
        return None


def _encode_rgba_to_png_bytes(rgba: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
    return buf.getvalue()


def _is_emissive_tex(tex_entry: Mapping[str, Any]) -> bool:
    if str(tex_entry.get("render_mode") or "").strip().lower() == "emissive":
        return True
    for k in ("name", "path"):
        val = str(tex_entry.get(k) or "").strip().lower()
        if val.endswith("_e.png") or val.endswith("_emissive.png"):
            return True
    return False


def _dominant_chromatic_hue_deg(rgba: np.ndarray, neutral_chroma_thresh: float = 0.032) -> float:
    opaque = rgba[..., 3] >= 24
    if not np.any(opaque):
        return 0.0
    L, a, b_ch = _srgb_u8_to_oklab_np(rgba[..., :3])
    C = np.sqrt(a * a + b_ch * b_ch)
    H = np.arctan2(b_ch, a)
    mask = opaque & (C >= neutral_chroma_thresh) & (L >= 0.16)
    if not np.any(mask):
        return 0.0
    w = C[mask] ** 2
    sin_sum = float(np.sum(w * np.sin(H[mask])))
    cos_sum = float(np.sum(w * np.cos(H[mask])))
    return float((math.degrees(math.atan2(sin_sum, cos_sum)) + 360.0) % 360.0)


def recolor_rgba_oklch_chroma(
    rgba: np.ndarray,
    target_hue_deg: float,
    source_dominant_hue_deg: Optional[float] = None,
    chroma_scale: float = 1.0,
    neutral_chroma_thresh: float = 0.032,
    preserve_dark_outlines: bool = True,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Rotate chromatic pixels in Oklch while preserving lightness L, neutrals, and dark outlines."""
    out = rgba.copy()
    opaque = rgba[..., 3] >= 24
    if not np.any(opaque):
        return out, {
            "source_dominant_hue_deg": 0.0,
            "target_hue_deg": float(target_hue_deg),
            "mean_L_drift": 0.0,
            "neutral_pixels_preserved_pct": 100.0,
        }

    L, a, b_ch = _srgb_u8_to_oklab_np(rgba[..., :3])
    C = np.sqrt(a * a + b_ch * b_ch)
    H = np.arctan2(b_ch, a)

    dom_h = (
        float(source_dominant_hue_deg)
        if source_dominant_hue_deg is not None
        else _dominant_chromatic_hue_deg(rgba, neutral_chroma_thresh=neutral_chroma_thresh)
    )
    delta_rad = math.radians(float(target_hue_deg) - dom_h)

    lo_c = neutral_chroma_thresh * 0.7
    hi_c = max(0.01, neutral_chroma_thresh * 0.8)
    w_chroma = np.clip((C - lo_c) / hi_c, 0.0, 1.0)
    if preserve_dark_outlines:
        w_dark = np.clip((L - 0.12) / 0.12, 0.0, 1.0)
        w = w_chroma * w_dark
    else:
        w = w_chroma

    H_rot = H + delta_rad
    C_rot = np.clip(C * float(chroma_scale), 0.0, 0.34)
    a_rot = C_rot * np.cos(H_rot)
    b_rot = C_rot * np.sin(H_rot)

    a_new = a * (1.0 - w) + a_rot * w
    b_new = b_ch * (1.0 - w) + b_rot * w

    rgb_new = _oklab_to_srgb_u8_gamut_safe(L, a_new, b_new)
    out[..., :3] = np.where(opaque[..., None], rgb_new, rgba[..., :3])

    L_after, _, _ = _srgb_u8_to_oklab_np(out[..., :3])
    mean_l_drift = float(np.mean(np.abs(L_after[opaque] - L[opaque])))

    neutral_mask = opaque & (C < neutral_chroma_thresh)
    if np.any(neutral_mask):
        diff_n = np.abs(out[neutral_mask, :3].astype(np.int16) - rgba[neutral_mask, :3].astype(np.int16)).max(axis=1)
        preserved_pct = float(np.mean(diff_n <= 4) * 100.0)
    else:
        preserved_pct = 100.0

    return out, {
        "source_dominant_hue_deg": round(dom_h, 2),
        "target_hue_deg": round(float(target_hue_deg) % 360.0, 2),
        "mean_L_drift": round(mean_l_drift, 5),
        "neutral_pixels_preserved_pct": round(preserved_pct, 2),
    }


def generate_chroma_variants(
    bbmodel_dict: Mapping[str, Any],
    variants: Sequence[str] = DEFAULT_CHROMA_VARIANTS,
    out_dir: Optional[Union[str, Path]] = None,
    neutral_chroma_thresh: float = 0.032,
) -> Dict[str, Dict[str, Any]]:
    """Generate Oklch-recolored elemental skin variants (crimson, frost, jade, void) for any .bbmodel."""
    base_id = _slugify(str(bbmodel_dict.get("model_identifier") or bbmodel_dict.get("name") or "omni_model"))
    textures_raw = [t for t in (bbmodel_dict.get("textures") or []) if isinstance(t, Mapping)]

    # Compute source dominant hue once from primary diffuse texture for consistent multi-texture rotation
    source_dom_hue: Optional[float] = None
    for tex in textures_raw:
        if not _is_emissive_tex(tex):
            arr = _decode_bb_texture_rgba(tex)
            if arr is not None:
                source_dom_hue = _dominant_chromatic_hue_deg(arr, neutral_chroma_thresh=neutral_chroma_thresh)
                break
    if source_dom_hue is None:
        source_dom_hue = 0.0

    dest_dir = Path(out_dir) if out_dir is not None else None
    if dest_dir is not None:
        dest_dir.mkdir(parents=True, exist_ok=True)

    results: Dict[str, Dict[str, Any]] = {}
    for raw_variant in variants:
        vkey = str(raw_variant).strip().lower()
        theme = CHROMA_THEMES.get(vkey)
        if theme is None:
            raise ValueError(f"Unsupported chroma variant '{raw_variant}'. Valid: {sorted(CHROMA_THEMES)}")

        v_model = copy.deepcopy(dict(bbmodel_dict))
        v_id = f"{base_id}_{vkey}"
        v_model["name"] = v_id
        v_model["model_identifier"] = v_id

        diffuse_bytes: Optional[bytes] = None
        emissive_bytes: Optional[bytes] = None
        stats_diffuse: Dict[str, float] = {
            "source_dominant_hue_deg": round(source_dom_hue, 2),
            "target_hue_deg": float(theme["primary_hue_deg"]),
            "mean_L_drift": 0.0,
            "neutral_pixels_preserved_pct": 100.0,
        }
        written_files: List[str] = []

        for tex in v_model.get("textures") or []:
            if not isinstance(tex, dict):
                continue
            arr = _decode_bb_texture_rgba(tex)
            if arr is None:
                continue
            is_em = _is_emissive_tex(tex)
            target_h = float(theme["emissive_hue_deg"] if is_em else theme["primary_hue_deg"])
            dom_h = (
                _dominant_chromatic_hue_deg(arr, neutral_chroma_thresh=0.025)
                if is_em
                else source_dom_hue
            )
            recolored, st = recolor_rgba_oklch_chroma(
                arr,
                target_hue_deg=target_h,
                source_dominant_hue_deg=dom_h,
                chroma_scale=float(theme["chroma_scale"]),
                neutral_chroma_thresh=neutral_chroma_thresh,
                preserve_dark_outlines=not is_em,
            )
            png_bytes = _encode_rgba_to_png_bytes(recolored)
            b64 = base64.b64encode(png_bytes).decode("ascii")
            tex["source"] = f"data:image/png;base64,{b64}"
            if is_em:
                tex["name"] = f"{v_id}_e.png"
                tex["path"] = f"{v_id}_e.png"
                if emissive_bytes is None:
                    emissive_bytes = png_bytes
            else:
                tex["name"] = f"{v_id}.png"
                tex["path"] = f"{v_id}.png"
                if diffuse_bytes is None:
                    diffuse_bytes = png_bytes
                    stats_diffuse = st

        if dest_dir is not None:
            bb_out = dest_dir / f"{v_id}.bbmodel"
            bb_out.write_text(json.dumps(v_model, indent=2) + "\n", encoding="utf-8")
            written_files.append(str(bb_out))
            if diffuse_bytes is not None:
                dif_out = dest_dir / f"{v_id}.png"
                dif_out.write_bytes(diffuse_bytes)
                written_files.append(str(dif_out))
            if emissive_bytes is not None:
                em_out = dest_dir / f"{v_id}_e.png"
                em_out.write_bytes(emissive_bytes)
                written_files.append(str(em_out))

        results[vkey] = {
            "variant": vkey,
            "display_name": theme["display_name"],
            "model_id": v_id,
            "bbmodel": v_model,
            "diffuse_png_bytes": diffuse_bytes,
            "emissive_png_bytes": emissive_bytes,
            "source_dominant_hue_deg": stats_diffuse["source_dominant_hue_deg"],
            "target_hue_deg": stats_diffuse["target_hue_deg"],
            "mean_L_drift": stats_diffuse["mean_L_drift"],
            "neutral_pixels_preserved_pct": stats_diffuse["neutral_pixels_preserved_pct"],
            "written_files": written_files,
        }

    return results


# ---------------------------------------------------------------------------
# 3. Turnkey Multi-Plugin Server Config Compiler
# ---------------------------------------------------------------------------


def _crop_seed_id(asset_id: str) -> str:
    if asset_id.endswith("_crop"):
        return f"{asset_id[:-5]}_seeds"
    return f"{asset_id}_seeds"


def _select_creature_sounds(entry: Mapping[str, Any]) -> Tuple[str, str, str]:
    """Map creature/boss/pet/mount entries to thematic omnistudio:* Foley sound events."""
    aid = str(entry.get("asset_id") or "").lower()
    kind = str(entry.get("kind") or "boss").lower()

    if "frost" in aid and "dragon" in aid:
        return (
            "omnistudio:combat.dragon_wing_flap",
            "omnistudio:combat.dragon_frost_breath",
            "omnistudio:combat.dragon_roar",
        )
    if "dragon" in aid:
        return (
            "omnistudio:combat.dragon_wing_flap",
            "omnistudio:combat.dragon_roar",
            "omnistudio:combat.phoenix_flame_burst",
        )
    if "tempest" in aid or "samurai" in aid or "shogun" in aid:
        cast_snd = (
            "omnistudio:combat.katana_slash_lightning"
            if ("tempest" in aid or "samurai" in aid)
            else "omnistudio:combat.katana_slash_fire"
        )
        return (
            "omnistudio:combat.katana_draw",
            cast_snd,
            "omnistudio:combat.samurai_hitstop_clang",
        )
    if "sovereign" in aid:
        return (
            "omnistudio:combat.katana_slash_fire",
            "omnistudio:magic.portal_vortex_whoosh",
            "omnistudio:combat.samurai_hitstop_clang",
        )
    if "titan" in aid or "clockwork" in aid:
        return (
            "omnistudio:combat.titan_piston_slam",
            "omnistudio:combat.titan_steam_hiss",
            "omnistudio:combat.titan_piston_slam",
        )
    if "colossus" in aid or "crystal" in aid:
        return (
            "omnistudio:combat.titan_piston_slam",
            "omnistudio:combat.colossus_crystal_shatter",
            "omnistudio:combat.colossus_crystal_shatter",
        )
    if "phoenix" in aid:
        return (
            "omnistudio:combat.dragon_wing_flap",
            "omnistudio:combat.phoenix_flame_burst",
            "omnistudio:magic.throne_ember_flare",
        )
    if "arachnid" in aid or "spider" in aid:
        return (
            "omnistudio:combat.arachnid_venom_hiss",
            "omnistudio:combat.arachnid_venom_hiss",
            "omnistudio:combat.samurai_hitstop_clang",
        )
    if "sakura" in aid:
        return (
            "omnistudio:magic.sakura_wind_chime",
            "omnistudio:magic.kitsune_spirit_bell",
            "omnistudio:magic.arcane_rune_chime",
        )
    if "miko" in aid:
        return (
            "omnistudio:magic.kitsune_spirit_bell",
            "omnistudio:magic.arcane_star_cast",
            "omnistudio:magic.sakura_wind_chime",
        )
    if "archmage" in aid or "wraith" in aid:
        return (
            "omnistudio:magic.arcane_rune_chime",
            "omnistudio:magic.arcane_star_cast",
            "omnistudio:magic.portal_vortex_whoosh",
        )
    if "plushie" in aid or "bunny" in aid:
        return (
            "omnistudio:pets.plushie_squeak_hop",
            "omnistudio:pets.plushie_land_boing",
            "omnistudio:pets.plushie_land_boing",
        )
    if "slime" in aid:
        return (
            "omnistudio:pets.slime_squish_jump",
            "omnistudio:pets.slime_water_splash",
            "omnistudio:pets.slime_water_splash",
        )
    if "fox" in aid or "kitsune" in aid:
        return (
            "omnistudio:pets.fox_happy_yip",
            "omnistudio:magic.kitsune_spirit_bell",
            "omnistudio:pets.fox_happy_yip",
        )
    if "fairy" in aid:
        return (
            "omnistudio:pets.fairy_sparkle_cast",
            "omnistudio:magic.arcane_rune_chime",
            "omnistudio:pets.fairy_sparkle_cast",
        )
    if "stag" in aid or kind == "mount":
        return (
            "omnistudio:pets.stag_antler_chime",
            "omnistudio:magic.arcane_star_cast",
            "omnistudio:pets.stag_antler_chime",
        )
    if "fish" in aid:
        return (
            "omnistudio:pets.slime_water_splash",
            "omnistudio:pets.slime_squish_jump",
            "omnistudio:pets.slime_water_splash",
        )
    if kind == "boss":
        return (
            "omnistudio:combat.katana_slash_fire",
            "omnistudio:magic.arcane_star_cast",
            "omnistudio:combat.samurai_hitstop_clang",
        )
    return (
        "omnistudio:pets.fox_happy_yip",
        "omnistudio:pets.fairy_sparkle_cast",
        "omnistudio:pets.plushie_land_boing",
    )


def _normalize_catalog_entry(entry: Mapping[str, Any], idx: int) -> Dict[str, Any]:
    raw_id = str(entry.get("asset_id") or entry.get("id") or entry.get("model_id") or f"omni_asset_{idx}")
    asset_id = _slugify(raw_id)
    title = str(entry.get("title") or entry.get("name") or asset_id.replace("_", " ").title())
    family = str(entry.get("family") or "").strip().lower()
    raw_kind = str(entry.get("asset_kind") or entry.get("kind") or entry.get("family") or entry.get("category") or "boss")
    raw_kind_low = raw_kind.strip().lower()
    if raw_kind_low in ("ui_pack", "gui_hud_fonts", "hud_pack", "ui"):
        kind = "ui_pack"
    elif raw_kind_low in ("icon", "icons", "icon_16x16", "icon_32x32", "sprite_2d", "2d_icon", "gui"):
        kind = "icon_2d"
    else:
        kind = _normalize_asset_kind(raw_kind)

    style_school = str(entry.get("style_school") or entry.get("recommended_style_school") or "cinematic_boss")

    # Respect explicit empty variants list (zero unbaked Chroma pointers)
    if "variants" in entry and entry["variants"] is not None:
        raw_variants = list(entry["variants"])
    else:
        raw_variants = list(DEFAULT_CHROMA_VARIANTS)
    variants = [str(v).lower() for v in raw_variants if str(v).lower() in CHROMA_THEMES]

    if "item_variants" in entry and entry["item_variants"] is not None:
        raw_item_variants = list(entry["item_variants"])
    else:
        raw_item_variants = list(variants)
    item_variants = [str(v).lower() for v in raw_item_variants if str(v).lower() in CHROMA_THEMES]

    raw_subdir = str(entry.get("model_subdir") or "").strip().strip("/")
    if raw_subdir:
        model_subdir = raw_subdir
    elif family == "voxel_3dpixel":
        model_subdir = "item/voxel3d"
    elif family == "sprites32" or raw_kind_low == "icon_32x32":
        model_subdir = "item/sprites32"
    elif family == "icons16" or raw_kind_low == "icon_16x16":
        model_subdir = "item/icons16"
    else:
        model_subdir = "item"

    raw_bp = str(entry.get("blueprint_path") or "").strip()
    if raw_bp:
        blueprint_path = raw_bp
    elif family == "voxel_3dpixel":
        blueprint_path = f"blueprints/voxel_3dpixel/{asset_id}.bbmodel"
    else:
        blueprint_path = f"modelengine/blueprints/{asset_id}.bbmodel"

    if kind in ("boss", "creature", "pet", "mount"):
        default_anims = list(REQUIRED_CREATURE_ANIMS)
    elif kind == "crop":
        default_anims = list(REQUIRED_CROP_ANIMS)
    elif kind == "furniture":
        default_anims = ["idle", "activate"]
    elif kind in ("weapon", "relic"):
        default_anims = ["idle", "inspect"]
    else:
        default_anims = []

    anims = list(entry.get("animations") or default_anims)
    hitbox_w = float(entry.get("hitbox_width") or (2.2 if kind == "boss" else (1.0 if kind in ("pet", "mount", "creature") else 1.0)))
    hitbox_h = float(entry.get("hitbox_height") or (3.4 if kind == "boss" else (1.4 if kind in ("pet", "mount", "creature") else 1.0)))
    cmd_base = int(entry.get("custom_model_data") or (21000 + idx * 10))
    material = str(entry.get("material") or (
        "NETHERITE_SWORD" if kind == "weapon"
        else ("PAPER" if kind in ("furniture", "crop", "icon_2d") else "AMETHYST_SHARD")
    )).upper()

    bones = list(entry.get("bones") or [])
    head_bones = [b for b in bones if str(b).lower().startswith(("h_", "hi_"))] or (
        ["h_head"] if kind in ("boss", "creature", "pet", "mount") else []
    )
    mount_bones = [b for b in bones if str(b).lower().startswith("p_")] or (
        ["p_mount"] if kind in ("mount", "pet") else []
    )
    emitter_bones = [b for b in bones if str(b).lower().startswith(("ef_", "vfx_"))] or (
        ["ef_cast_core", "ef_impact"] if kind in ("boss", "creature") else []
    )

    has_item_model = (
        bool(entry["has_item_model"])
        if "has_item_model" in entry
        else (kind in ("weapon", "relic", "furniture", "crop", "icon_2d"))
    )

    return {
        "asset_id": asset_id,
        "pascal_id": _pascal_id(asset_id),
        "title": title,
        "family": family,
        "kind": kind,
        "style_school": style_school,
        "variants": variants,
        "item_variants": item_variants,
        "model_subdir": model_subdir,
        "blueprint_path": blueprint_path,
        "has_item_model": has_item_model,
        "animations": anims,
        "hitbox_width": round(hitbox_w, 2),
        "hitbox_height": round(hitbox_h, 2),
        "custom_model_data": cmd_base,
        "material": material,
        "head_bones": head_bones,
        "mount_bones": mount_bones,
        "emitter_bones": emitter_bones,
        "health": int(entry.get("health") or (450 if kind == "boss" else (120 if kind == "creature" else 60))),
        "damage": int(entry.get("damage") or (14 if kind == "boss" else 6)),
        "stages": int(entry.get("stages") or 3),
    }


def _dump_yaml(data: Any, header_comment: str) -> str:
    body = yaml.safe_dump(
        data,
        sort_keys=False,
        allow_unicode=False,
        default_flow_style=False,
        width=110,
    )
    return f"# {header_comment}\n# Generated by OmniStudio Commercial Pack Compiler (Paper/Folia 1.21.4-26.3)\n\n{body}"


def _build_mythicmobs_mobs(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    mobs: Dict[str, Any] = {}
    for e in entries:
        kind = e["kind"]
        pid = e["pascal_id"]
        aid = e["asset_id"]
        if kind in ("boss", "creature", "pet", "mount"):
            base_type = "IRON_GOLEM" if kind == "boss" else ("WOLF" if kind == "pet" else ("HORSE" if kind == "mount" else "ZOMBIE"))
            mob_key = f"Omni_{pid}"
            mobs[mob_key] = {
                "Type": base_type,
                "Display": f"<gold>{e['title']}</gold>",
                "Health": e["health"],
                "Damage": e["damage"],
                "Faction": "omnistudio_boss" if kind == "boss" else "omnistudio_companion",
                "Options": {
                    "MovementSpeed": 0.28 if kind == "boss" else 0.34,
                    "KnockbackResistance": 0.85 if kind == "boss" else 0.35,
                    "FollowRange": 32 if kind == "boss" else 18,
                    "PreventOtherDrops": True,
                    "Silent": True,
                },
                "Skills": [
                    f"model{{mid={aid};n=false;d=false}} @self ~onSpawn",
                    f"skill{{s=Omni_{pid}_Attack}} @target ~onAttack",
                    f"skill{{s=Omni_{pid}_SkillCast}} @target ~onTimer:160",
                    f"skill{{s=Omni_{pid}_Death}} @self ~onDeath",
                ],
            }
            for vkey in e["variants"]:
                theme = CHROMA_THEMES[vkey]
                v_mob_key = f"Omni_{pid}_{theme['display_name']}"
                mobs[v_mob_key] = {
                    "Type": base_type,
                    "Display": f"<gold>{e['title']} [{theme['display_name']}]</gold>",
                    "Health": int(e["health"] * 1.15),
                    "Damage": int(e["damage"] * 1.1),
                    "Faction": "omnistudio_boss" if kind == "boss" else "omnistudio_companion",
                    "Options": {
                        "MovementSpeed": 0.30 if kind == "boss" else 0.35,
                        "KnockbackResistance": 0.85 if kind == "boss" else 0.35,
                        "FollowRange": 32 if kind == "boss" else 18,
                        "PreventOtherDrops": True,
                        "Silent": True,
                    },
                    "Skills": [
                        f"model{{mid={aid}_{vkey};n=false;d=false}} @self ~onSpawn",
                        f"skill{{s=Omni_{pid}_Attack}} @target ~onAttack",
                        f"skill{{s=Omni_{pid}_SkillCast_{theme['display_name']}}} @target ~onTimer:160",
                        f"skill{{s=Omni_{pid}_Death}} @self ~onDeath",
                    ],
                }
        elif kind == "crop":
            crop_mob_key = f"Omni_Crop_{pid}_Pop"
            mobs[crop_mob_key] = {
                "Type": "ARMOR_STAND",
                "Display": e["title"],
                "Health": 20,
                "Options": {
                    "Invisible": True,
                    "Small": True,
                    "Invincible": True,
                    "Silent": True,
                    "Despawn": True,
                },
                "Skills": [
                    f"model{{mid={aid};n=false;d=false}} @self ~onSpawn",
                    "skill{s=Omni_Crop_Harvest_Tumble} @self ~onSpawn",
                    "skill{s=Omni_Crop_Radius_Pickup} @trigger ~onInteract",
                ],
            }

    if not mobs:
        mobs["Omni_Default_Guardian"] = {
            "Type": "IRON_GOLEM",
            "Display": "<gold>OmniStudio Guardian</gold>",
            "Health": 300,
            "Damage": 10,
            "Skills": [
                "model{mid=omni_guardian;n=false;d=false} @self ~onSpawn",
                "state{s=attack;li=2;lo=3} @self ~onAttack",
                "state{s=death;li=1;lo=0} @self ~onDeath",
            ],
        }
    return mobs


def _build_mythicmobs_skills(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    skills: Dict[str, Any] = {}
    has_crop = False

    for e in entries:
        kind = e["kind"]
        pid = e["pascal_id"]
        if kind in ("boss", "creature", "pet", "mount"):
            atk_snd, cast_snd, death_snd = _select_creature_sounds(e)
            skills[f"Omni_{pid}_Attack"] = {
                "Cooldown": 1.6,
                "Skills": [
                    "state{s=attack;li=2;lo=3} @self",
                    f"sound{{s={atk_snd};v=1.0;p=1.0}} @self",
                    "delay 10",
                    f"damage{{a={e['damage']}}} @target",
                    "particles{p=crit;a=14;hs=0.6;vs=0.4;s=0.1} @target",
                ],
            }
            skills[f"Omni_{pid}_SkillCast"] = {
                "Cooldown": 8.0,
                "Skills": [
                    "state{s=skill_cast;li=2;lo=4} @self",
                    f"sound{{s={cast_snd};v=1.1;p=1.0}} @self",
                    "particles{p=enchant;a=28;hs=1.2;vs=1.0;s=0.15} @self",
                    "delay 28",
                    f"sound{{s={atk_snd};v=0.95;p=1.05}} @self",
                    f"damage{{a={int(e['damage'] * 1.6)}}} @EntitiesInRadius{{r=5.5}}",
                    "particles{p=explosion_emitter;a=2;hs=0.8;vs=0.5} @self",
                ],
            }
            skills[f"Omni_{pid}_Death"] = {
                "Skills": [
                    "state{s=death;li=1;lo=0} @self",
                    f"sound{{s={death_snd};v=0.95;p=0.9}} @self",
                    "particles{p=smoke;a=24;hs=0.9;vs=0.7;s=0.05} @self",
                ],
            }
            for vkey in e["variants"]:
                theme = CHROMA_THEMES[vkey]
                skills[f"Omni_{pid}_SkillCast_{theme['display_name']}"] = {
                    "Cooldown": 8.0,
                    "Skills": [
                        "state{s=skill_cast;li=2;lo=4} @self",
                        f"sound{{s={theme['sound']};v=1.1;p=1.0}} @self",
                        f"particles{{p={theme['particle']};a=32;hs=1.3;vs=1.0;s=0.12}} @self",
                        "delay 28",
                        f"damage{{a={int(e['damage'] * 1.75)}}} @EntitiesInRadius{{r=6.0}}",
                    ],
                }
        elif kind == "crop":
            has_crop = True

    skills["Omni_Crop_Grow_Pop"] = {
        "Skills": [
            "state{s=grow_pop;li=1;lo=2} @self",
            "sound{s=omnistudio:ui.crop_grow_pop;v=0.85;p=1.0} @self",
            "particles{p=happy_villager;a=10;hs=0.4;vs=0.4;s=0.05} @self",
        ]
    }
    skills["Omni_Crop_Harvest_Tumble"] = {
        "Skills": [
            "state{s=harvest_burst;li=0;lo=1} @self",
            "velocity{m=set;x=0.14;y=0.26;z=-0.12} @self",
            "sound{s=omnistudio:ui.crop_harvest_burst;v=0.95;p=1.0} @self",
            "particles{p=composter;a=12;hs=0.35;vs=0.35;s=0.05} @self",
            "aura{auraName=omni_crop_despawn;d=1200;oe=Omni_Crop_Despawn_Cleanup} @self",
        ]
    }
    skills["Omni_Crop_Radius_Pickup"] = {
        "Skills": [
            "sudoskill{s=Omni_Crop_Despawn_Cleanup} @EntitiesInRadius{r=1.5;types=ARMOR_STAND}",
            "sound{s=omnistudio:ui.crop_grow_pop;v=0.8;p=1.15} @trigger",
        ]
    }
    skills["Omni_Crop_Despawn_Cleanup"] = {
        "Skills": [
            "state{s=harvest_burst;li=0;lo=0} @self",
            "delay 5",
            "particles{p=cloud;a=6;hs=0.25;vs=0.25;s=0.03} @self",
            "remove @self",
        ]
    }
    if has_crop:
        for direction in ("n", "s", "e", "w"):
            skills[f"Omni_Crop_Rustle_{direction.upper()}"] = {
                "Cooldown": 0.4,
                "Skills": [
                    f"state{{s=rustle_{direction};li=1;lo=2}} @self",
                    "sound{s=omnistudio:ui.crop_rustle_sway;v=0.7;p=1.0} @self",
                ],
            }

    # Reusable ambient/prop/relic utility skills wiring remaining custom Foley events
    skills["Omni_Portal_Activate_FX"] = {
        "Skills": [
            "state{s=activate;li=2;lo=3} @self",
            "sound{s=omnistudio:magic.portal_activate_hum;v=0.95;p=1.0} @self",
            "delay 12",
            "sound{s=omnistudio:magic.portal_vortex_whoosh;v=0.95;p=1.0} @self",
        ]
    }
    skills["Omni_Throne_Ember_FX"] = {
        "Skills": [
            "state{s=activate;li=2;lo=3} @self",
            "sound{s=omnistudio:magic.throne_ember_flare;v=0.9;p=1.0} @self",
            "particles{p=flame;a=18;hs=0.6;vs=0.5;s=0.04} @self",
        ]
    }
    skills["Omni_Relic_Weapon_Hum_FX"] = {
        "Skills": [
            "sound{s=omnistudio:ui.weapon_flipbook_hum;v=0.8;p=1.0} @self",
            "sound{s=omnistudio:ui.relic_equip_shimmer;v=0.85;p=1.0} @self",
        ]
    }
    skills["Omni_Owl_Familiar_Hoot_FX"] = {
        "Skills": [
            "sound{s=omnistudio:pets.owl_soft_hoot;v=0.85;p=1.0} @self",
        ]
    }
    return skills


def _build_modelengine_manifest(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    blueprints: Dict[str, Any] = {}
    for e in entries:
        if e["kind"] in ("icon_2d", "ui_pack"):
            continue
        aid = e["asset_id"]
        blueprints[aid] = {
            "blueprint_file": e["blueprint_path"],
            "title": e["title"],
            "asset_kind": e["kind"],
            "style_school": e["style_school"],
            "hitbox": {
                "width": e["hitbox_width"],
                "height": e["hitbox_height"],
                "eye_height": round(e["hitbox_height"] * 0.78, 2),
            },
            "bone_tags": {
                "head": e["head_bones"],
                "mount": e["mount_bones"],
                "emitters": e["emitter_bones"],
            },
            "animations": e["animations"],
            "chroma_variants": [f"{aid}_{v}" for v in e["variants"]],
        }
    return {
        "modelengine_version": "R4.0+",
        "namespace": "omnistudio",
        "blueprint_count": len(blueprints),
        "models": blueprints,
    }


def _build_mcpets_config(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    pets: Dict[str, Any] = {}
    for e in entries:
        if e["kind"] not in ("pet", "mount"):
            continue
        aid = e["asset_id"]
        pid = e["pascal_id"]
        pets[aid] = {
            "Id": aid,
            "MythicMobName": f"Omni_{pid}",
            "Permission": f"omnistudio.pet.{aid}",
            "Mountable": e["kind"] == "mount",
            "MountType": "walking" if e["kind"] == "mount" else "none",
            "Distance": 3.5,
            "SpawnRange": 2.0,
            "ComingBackRange": 14.0,
            "DespawnSkill": f"Omni_{pid}_Death",
            "Signals": {
                "Values": ["idle", "walk", "attack", "skill_cast"],
            },
            "Icon": {
                "Material": e["material"],
                "DisplayName": f"<gold>{e['title']}</gold>",
                "CustomModelData": e["custom_model_data"],
                "Lore": [
                    f"<gray>Style: {e['style_school']}</gray>",
                    "<gray>Right-click to summon companion.</gray>",
                ],
            },
        }
        for idx, vkey in enumerate(e["variants"], start=1):
            theme = CHROMA_THEMES[vkey]
            vid = f"{aid}_{vkey}"
            pets[vid] = {
                "Id": vid,
                "MythicMobName": f"Omni_{pid}_{theme['display_name']}",
                "Permission": f"omnistudio.pet.{vid}",
                "Mountable": e["kind"] == "mount",
                "MountType": "walking" if e["kind"] == "mount" else "none",
                "Distance": 3.5,
                "SpawnRange": 2.0,
                "ComingBackRange": 14.0,
                "DespawnSkill": f"Omni_{pid}_Death",
                "Icon": {
                    "Material": e["material"],
                    "DisplayName": f"<gold>{e['title']} [{theme['display_name']}]</gold>",
                    "CustomModelData": e["custom_model_data"] + idx,
                    "Lore": [
                        f"<gray>Chroma Skin: {theme['tier_label']}</gray>",
                        "<gray>Right-click to summon companion.</gray>",
                    ],
                },
            }
    if not pets:
        pets["omnistudio_companion_default"] = {
            "Id": "omnistudio_companion_default",
            "MythicMobName": "Omni_Default_Guardian",
            "Permission": "omnistudio.pet.default",
            "Mountable": False,
            "Distance": 3.5,
            "SpawnRange": 2.0,
            "Icon": {
                "Material": "AMETHYST_SHARD",
                "DisplayName": "<gold>OmniStudio Companion</gold>",
                "CustomModelData": 21000,
                "Lore": ["<gray>Summon your OmniStudio pet.</gray>"],
            },
        }
    return pets


def _item_entries(entries: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    selected = [e for e in entries if e["has_item_model"] and e["kind"] != "ui_pack"]
    return selected if selected else [e for e in entries if e["kind"] != "ui_pack"]


def _build_nexo_items(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    items: Dict[str, Any] = {}
    for e in _item_entries(entries):
        aid = e["asset_id"]
        kind = e["kind"]
        subdir = e["model_subdir"]
        if kind == "crop":
            seed_id = _crop_seed_id(aid)
            items[seed_id] = {
                "itemname": f"<green>{e['title']} Seeds</green>",
                "material": "PAPER",
                "Lore": [
                    f"<gray>Style: {e['style_school']}</gray>",
                    "<gray>Plant on fertile soil for multi-stage Crop Physics growth.</gray>",
                ],
                "Pack": {
                    "generate_model": False,
                    "model": f"omnistudio:{subdir}/{seed_id}",
                    "textures": [f"omnistudio:{subdir}/{seed_id}"],
                    "custom_model_data": e["custom_model_data"],
                },
            }
            for st in range(e["stages"]):
                items[f"{aid}_stage_{st}"] = {
                    "itemname": f"<green>{e['title']} (Stage {st})</green>",
                    "material": "PAPER",
                    "Pack": {
                        "model": f"omnistudio:{subdir}/{aid}_stage_{st}",
                        "custom_model_data": e["custom_model_data"] + st + 1,
                    },
                    "Mechanics": {
                        "furniture": {
                            "type": "ITEM_DISPLAY",
                            "limited_placing": {"floor": True, "wall": False, "roof": False},
                            "hitbox": {"barriers": ["0,0,0"]},
                        }
                    },
                }
        elif kind == "furniture":
            items[aid] = {
                "itemname": f"<gold>{e['title']}</gold>",
                "material": e["material"],
                "Lore": [f"<gray>OmniStudio Furniture ({e['style_school']})</gray>"],
                "Pack": {
                    "model": f"omnistudio:{subdir}/{aid}",
                    "custom_model_data": e["custom_model_data"],
                },
                "Mechanics": {
                    "furniture": {
                        "type": "ITEM_DISPLAY",
                        "limited_placing": {"floor": True, "wall": False, "roof": False},
                        "hitbox": {"barriers": ["0,0,0"]},
                    }
                },
            }
        elif kind == "icon_2d":
            items[aid] = {
                "itemname": f"<aqua>{e['title']}</aqua>",
                "material": "PAPER",
                "Lore": [f"<gray>OmniStudio 2D RPG Icon ({e['style_school']})</gray>"],
                "Pack": {
                    "generate_model": False,
                    "model": f"omnistudio:{subdir}/{aid}",
                    "textures": [f"omnistudio:{subdir}/{aid}"],
                    "custom_model_data": e["custom_model_data"],
                },
            }
        else:
            item_doc: Dict[str, Any] = {
                "itemname": f"<gold>{e['title']}</gold>",
                "material": e["material"],
                "Lore": [f"<gray>OmniStudio 3D Relic ({e['style_school']})</gray>"],
                "Pack": {
                    "model": f"omnistudio:{subdir}/{aid}",
                    "custom_model_data": e["custom_model_data"],
                },
            }
            if kind == "weapon":
                item_doc["AttributeModifiers"] = [
                    {
                        "attribute": "GENERIC_ATTACK_DAMAGE",
                        "amount": 9.0,
                        "operation": "ADD_NUMBER",
                        "slot": "HAND",
                    }
                ]
            items[aid] = item_doc
            for idx, vkey in enumerate(e["item_variants"], start=1):
                theme = CHROMA_THEMES[vkey]
                items[f"{aid}_{vkey}"] = {
                    "itemname": f"<gold>{e['title']} [{theme['display_name']}]</gold>",
                    "material": e["material"],
                    "Lore": [f"<gray>Chroma Variant: {theme['tier_label']} ({e['style_school']})</gray>"],
                    "Pack": {
                        "model": f"omnistudio:{subdir}/{aid}_{vkey}",
                        "custom_model_data": e["custom_model_data"] + idx,
                    },
                }
    return items


def _build_itemsadder_items(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    items: Dict[str, Any] = {}
    for e in _item_entries(entries):
        aid = e["asset_id"]
        kind = e["kind"]
        subdir = e["model_subdir"]
        if kind == "crop":
            seed_id = _crop_seed_id(aid)
            items[seed_id] = {
                "display_name": f"{e['title']} Seeds",
                "permission": f"omnistudio.item.{seed_id}",
                "lore": [f"Style: {e['style_school']}"],
                "resource": {
                    "material": "PAPER",
                    "generate": False,
                    "model_path": f"{subdir}/{seed_id}",
                    "textures": [f"{subdir}/{seed_id}.png"],
                    "model_id": e["custom_model_data"],
                },
            }
            for st in range(e["stages"]):
                items[f"{aid}_stage_{st}"] = {
                    "display_name": f"{e['title']} Stage {st}",
                    "resource": {
                        "material": "PAPER",
                        "generate": False,
                        "model_path": f"{subdir}/{aid}_stage_{st}",
                        "model_id": e["custom_model_data"] + st + 1,
                    },
                    "behaviours": {
                        "furniture": {
                            "entity": "item_display",
                            "solid": False,
                            "placeable_on": {"floor": True, "walls": False, "ceiling": False},
                        }
                    },
                }
        elif kind == "furniture":
            items[aid] = {
                "display_name": e["title"],
                "permission": f"omnistudio.item.{aid}",
                "lore": [f"OmniStudio Furniture ({e['style_school']})"],
                "resource": {
                    "material": e["material"],
                    "generate": False,
                    "model_path": f"{subdir}/{aid}",
                    "model_id": e["custom_model_data"],
                },
                "behaviours": {
                    "furniture": {
                        "entity": "item_display",
                        "solid": True,
                        "placeable_on": {"floor": True, "walls": False, "ceiling": False},
                    }
                },
            }
        elif kind == "icon_2d":
            items[aid] = {
                "display_name": e["title"],
                "permission": f"omnistudio.item.{aid}",
                "lore": [f"OmniStudio 2D Icon ({e['style_school']})"],
                "resource": {
                    "material": "PAPER",
                    "generate": False,
                    "model_path": f"{subdir}/{aid}",
                    "textures": [f"{subdir}/{aid}.png"],
                    "model_id": e["custom_model_data"],
                },
            }
        else:
            items[aid] = {
                "display_name": e["title"],
                "permission": f"omnistudio.item.{aid}",
                "lore": [f"OmniStudio {kind.title()} ({e['style_school']})"],
                "resource": {
                    "material": e["material"],
                    "generate": False,
                    "model_path": f"{subdir}/{aid}",
                    "model_id": e["custom_model_data"],
                },
            }
            for idx, vkey in enumerate(e["item_variants"], start=1):
                theme = CHROMA_THEMES[vkey]
                items[f"{aid}_{vkey}"] = {
                    "display_name": f"{e['title']} [{theme['display_name']}]",
                    "permission": f"omnistudio.item.{aid}_{vkey}",
                    "lore": [f"Chroma Skin: {theme['tier_label']} ({e['style_school']})"],
                    "resource": {
                        "material": e["material"],
                        "generate": False,
                        "model_path": f"{subdir}/{aid}_{vkey}",
                        "model_id": e["custom_model_data"] + idx,
                    },
                }
    return {
        "info": {"namespace": "omnistudio"},
        "items": items,
    }


def _build_craftengine_items(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    items: Dict[str, Any] = {}
    for e in _item_entries(entries):
        aid = e["asset_id"]
        kind = e["kind"]
        subdir = e["model_subdir"]
        if kind == "crop":
            seed_id = _crop_seed_id(aid)
            items[f"omnistudio:{seed_id}"] = {
                "material": "minecraft:paper",
                "data": {
                    "item-name": f"<green>{e['title']} Seeds</green>",
                    "lore": [
                        f"<gray>Style: {e['style_school']}</gray>",
                        "<gray>Plantable OmniStudio Crop Physics seed.</gray>",
                    ],
                },
                "model": {
                    "type": "minecraft:model",
                    "path": f"omnistudio:{subdir}/{seed_id}",
                },
            }
            for st in range(e["stages"]):
                items[f"omnistudio:{aid}_stage_{st}"] = {
                    "material": "minecraft:paper",
                    "data": {"item-name": f"<green>{e['title']} Stage {st}</green>"},
                    "model": {
                        "type": "minecraft:model",
                        "path": f"omnistudio:{subdir}/{aid}_stage_{st}",
                    },
                    "behavior": {
                        "type": "furniture_item",
                        "furniture": {"placement": {"ground": {"rules": {"rotation": "ANY"}}}},
                    },
                }
        elif kind == "furniture":
            items[f"omnistudio:{aid}"] = {
                "material": f"minecraft:{e['material'].lower()}",
                "data": {
                    "item-name": f"<gold>{e['title']}</gold>",
                    "lore": [f"<gray>OmniStudio Furniture ({e['style_school']})</gray>"],
                },
                "model": {
                    "type": "minecraft:model",
                    "path": f"omnistudio:{subdir}/{aid}",
                },
                "behavior": {
                    "type": "furniture_item",
                    "furniture": {"placement": {"ground": {"rules": {"rotation": "FOUR"}}}},
                },
            }
        elif kind == "icon_2d":
            items[f"omnistudio:{aid}"] = {
                "material": "minecraft:paper",
                "data": {
                    "item-name": f"<aqua>{e['title']}</aqua>",
                    "lore": [f"<gray>OmniStudio 2D RPG Icon ({e['style_school']})</gray>"],
                },
                "model": {
                    "type": "minecraft:model",
                    "path": f"omnistudio:{subdir}/{aid}",
                },
            }
        else:
            items[f"omnistudio:{aid}"] = {
                "material": f"minecraft:{e['material'].lower()}",
                "data": {
                    "item-name": f"<gold>{e['title']}</gold>",
                    "lore": [f"<gray>OmniStudio 3D Asset ({e['style_school']})</gray>"],
                },
                "model": {
                    "type": "minecraft:model",
                    "path": f"omnistudio:{subdir}/{aid}",
                },
            }
            for vkey in e["item_variants"]:
                theme = CHROMA_THEMES[vkey]
                items[f"omnistudio:{aid}_{vkey}"] = {
                    "material": f"minecraft:{e['material'].lower()}",
                    "data": {
                        "item-name": f"<gold>{e['title']} [{theme['display_name']}]</gold>",
                        "lore": [f"<gray>Chroma Variant: {theme['tier_label']} ({e['style_school']})</gray>"],
                    },
                    "model": {
                        "type": "minecraft:model",
                        "path": f"omnistudio:{subdir}/{aid}_{vkey}",
                    },
                }
    return {"items": items}


def _build_customcrops_config(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    crops: Dict[str, Any] = {}
    crop_entries = [e for e in entries if e["kind"] == "crop"]
    if not crop_entries:
        crop_entries = [
            _normalize_catalog_entry(
                {
                    "asset_id": "starlight_berry_crop",
                    "title": "Starlight Berry Crop",
                    "kind": "crop",
                    "style_school": "vanilla_plus",
                    "stages": 4,
                },
                0,
            )
        ]

    for e in crop_entries:
        aid = e["asset_id"]
        pid = e["pascal_id"]
        seed_id = _crop_seed_id(aid)
        stages_map: Dict[int, Any] = {}
        for st in range(e["stages"]):
            stage_doc: Dict[str, Any] = {
                "model": f"omnistudio:{aid}_stage_{st}",
                "hologram-offset-correction": -0.2 if st == 0 else 0.0,
            }
            if st == e["stages"] - 1:
                stage_doc["events"] = {
                    "break": {
                        "mythic_spawn": {
                            "type": "command",
                            "value": [f"mm mobs spawn Omni_Crop_{pid}_Pop 1 %world%,%x%,%y%,%z%"],
                        },
                        "drop_action": {
                            "type": "drop-item",
                            "value": {
                                "item": f"omnistudio:{seed_id}",
                                "min": 1,
                                "max": 3,
                            },
                        },
                    }
                }
            else:
                stage_doc["events"] = {
                    "grow": {
                        "grow_pop_fx": {
                            "type": "sound",
                            "value": {"key": "omnistudio:ui.crop_grow_pop", "volume": 0.8, "pitch": 1.0},
                        }
                    }
                }
            stages_map[st] = stage_doc

        crops[aid] = {
            "type": "FURNITURE",
            "seed": f"omnistudio:{seed_id}",
            "rotation": True,
            "max-points": e["stages"] - 1,
            "pot-whitelist": ["default_pot", "farmland"],
            "requirements": {
                "water": {"type": "water-more-than", "value": 0},
                "light": {"type": "light-more-than", "value": 8},
            },
            "physics_animations": {
                "idle": "idle_sway",
                "grow": "grow_pop",
                "rustle": ["rustle_n", "rustle_s", "rustle_e", "rustle_w"],
                "harvest": "harvest_burst",
            },
            "stages": stages_map,
        }
    return crops


def _build_betterhud_config(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    _ = entries
    return {
        "namespace": "omnistudio",
        "resource_pack_fonts": {
            "hud_font": "omnistudio:hud",
            "gui_font": "omnistudio:gui",
        },
        "sounds": {
            "button_click": "omnistudio:ui.gui_button_click",
            "tab_switch": "omnistudio:ui.gui_tab_switch",
        },
        "layouts": {
            "omnistudio_dragon_bossbar": {
                "font": "omnistudio:hud",
                "texture": "omnistudio:font/hud_dragon_bossbar.png",
                "glyph_codepoint": "U+E110",
                "height": 22,
                "ascent": 7,
                "anchor": "TOP_CENTER",
                "y_offset": 8,
            },
            "omnistudio_skill_hotbar": {
                "font": "omnistudio:hud",
                "texture": "omnistudio:font/hud_skill_hotbar.png",
                "glyph_codepoint": "U+E111",
                "height": 22,
                "ascent": 7,
                "anchor": "BOTTOM_CENTER",
                "y_offset": -42,
            },
            "omnistudio_resource_bars": {
                "font": "omnistudio:hud",
                "texture": "omnistudio:font/hud_resource_bars.png",
                "glyph_codepoint": "U+E112",
                "height": 22,
                "ascent": 7,
                "anchor": "BOTTOM_LEFT",
                "y_offset": -18,
            },
            "omnistudio_ornate_forge_chest_54": {
                "font": "omnistudio:gui",
                "texture": "omnistudio:font/ornate_forge_chest_54.png",
                "glyph_codepoint": "U+E100",
                "height": 256,
                "ascent": 21,
                "negative_shift_codepoint": "U+F804",
                "inventory_slots": 54,
            },
        },
    }


def _build_tab_ranks_config(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    _ = entries
    badge_specs = (
        ("owner", "U+E200", "omnistudio:font/rank_owner.png", 100, "<#F59E0B>"),
        ("admin", "U+E201", "omnistudio:font/rank_admin.png", 90, "<#EF4444>"),
        ("dev", "U+E202", "omnistudio:font/rank_dev.png", 80, "<#38BDF8>"),
        ("mod", "U+E203", "omnistudio:font/rank_mod.png", 70, "<#10B981>"),
        ("mvp_plus", "U+E204", "omnistudio:font/rank_mvp_plus.png", 60, "<#A855F7>"),
        ("vip", "U+E205", "omnistudio:font/rank_vip.png", 50, "<#22C55E>"),
        ("hero", "U+E206", "omnistudio:font/rank_hero.png", 40, "<#F97316>"),
        ("member", "U+E207", "omnistudio:font/rank_member.png", 10, "<#94A3B8>"),
    )
    groups: Dict[str, Any] = {}
    for rank_id, codepoint, tex_path, weight, color_tag in badge_specs:
        groups[rank_id] = {
            "luckperms_group": rank_id,
            "weight": weight,
            "font": "minecraft:default",
            "texture": tex_path,
            "glyph_codepoint": codepoint,
            "tabprefix": f"{color_tag}[{rank_id.upper()}] </{color_tag[1:]}",
            "tagprefix": f"{color_tag}[{rank_id.upper()}] ",
            "permission": f"omnistudio.rank.{rank_id}",
            "unlock_sound": "omnistudio:ui.rank_unlock_fanfare",
        }
    return {
        "namespace": "omnistudio",
        "font_definition": "minecraft:default",
        "badge_height": 9,
        "badge_ascent": 8,
        "groups": groups,
    }


def _build_hmccosmetics_config(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    cosmetics: Dict[str, Any] = {}
    for e in _item_entries(entries):
        aid = e["asset_id"]
        subdir = e["model_subdir"]
        slot: Optional[str] = None
        equip_snd = "omnistudio:ui.relic_equip_shimmer"
        if "wings" in aid:
            slot = "BACKPACK"
            equip_snd = "omnistudio:magic.seraph_wing_whoosh"
        elif "backpack" in aid:
            slot = "BACKPACK"
        elif any(tok in aid for tok in ("mask", "crown", "halo", "owl_familiar", "bunny_plushie")):
            slot = "HELMET"
        if slot is None:
            continue

        cosmetics[aid] = {
            "permission": f"omnistudio.cosmetic.{aid}",
            "slot": slot,
            "style_school": e["style_school"],
            "equip-sound": equip_snd,
            "item": {
                "material": e["material"],
                "name": f"<gold>{e['title']}</gold>",
                "model": f"omnistudio:{subdir}/{aid}",
                "model-data": e["custom_model_data"],
                "lore": [
                    f"<gray>Style: {e['style_school']}</gray>",
                    "<gray>OmniStudio Wearable Cosmetic</gray>",
                ],
            },
        }
        for idx, vkey in enumerate(e["item_variants"], start=1):
            theme = CHROMA_THEMES[vkey]
            vid = f"{aid}_{vkey}"
            cosmetics[vid] = {
                "permission": f"omnistudio.cosmetic.{vid}",
                "slot": slot,
                "style_school": e["style_school"],
                "equip-sound": equip_snd,
                "item": {
                    "material": e["material"],
                    "name": f"<gold>{e['title']} [{theme['display_name']}]</gold>",
                    "model": f"omnistudio:{subdir}/{vid}",
                    "model-data": e["custom_model_data"] + idx,
                    "lore": [
                        f"<gray>Chroma Variant: {theme['tier_label']}</gray>",
                        "<gray>OmniStudio Wearable Cosmetic</gray>",
                    ],
                },
            }

    if not cosmetics:
        cosmetics["valkyrie_seraph_wings"] = {
            "permission": "omnistudio.cosmetic.valkyrie_seraph_wings",
            "slot": "BACKPACK",
            "style_school": "ornate_fantasy",
            "equip-sound": "omnistudio:magic.seraph_wing_whoosh",
            "item": {
                "material": "AMETHYST_SHARD",
                "name": "<gold>Valkyrie Seraph Wings</gold>",
                "model": "omnistudio:item/valkyrie_seraph_wings",
                "model-data": 21000,
            },
        }
    return cosmetics


def _build_install_readme(
    entries: Sequence[Dict[str, Any]],
    file_rel_paths: Sequence[str],
    config_prefix: str = "configs",
    chroma_variant_count: Optional[int] = None,
    custom_sound_count: int = 0,
    geckolib_rig_count: int = 0,
) -> str:
    pfx = config_prefix.strip("/")
    base_cnt = len(entries)
    chroma_cnt = (
        int(chroma_variant_count)
        if chroma_variant_count is not None
        else sum(len(e["variants"]) for e in entries)
    )
    total_visual = base_cnt + chroma_cnt

    lines = [
        "======================================================================",
        "OmniStudio Enterprise Mega-Pack - Turnkey Server Installation Guide",
        "======================================================================",
        "",
        "Supported Server & Mod Platforms:",
        "- Paper / Purpur / Folia 1.21.4 through 26.3 (Java 21+)",
        "- ModelEngine v4 (R4.0+), MythicMobs 5.7+, and MCPets 4.x",
        "- Nexo, ItemsAdder 4.x, CraftEngine 0.0.40+, and CustomCrops 3.6+",
        "- BetterHUD, TAB / LuckPerms, and HMCCosmetics",
        "- GeckoLib 4 / AzureLib (Fabric / NeoForge / Forge via geckolib/)",
        "",
        "Included Config Files:",
    ]
    for rel in file_rel_paths:
        lines.append(f"  - {rel}")
    lines.extend(
        [
            "",
            "Quick Install Steps:",
            "1. ModelEngine v4:",
            "   - Copy modelengine/blueprints/*.bbmodel, blueprints/voxel_3dpixel/*.bbmodel,",
            "     and blueprints/chroma_variants/*.bbmodel into plugins/ModelEngine/blueprints/.",
            f"   - Reference {pfx}/ModelEngine/omnistudio_manifest.yml for hitbox, style_school, and bone tags.",
            "   - Run /meg reload.",
            "",
            "2. MythicMobs & MCPets:",
            f"   - Copy {pfx}/MythicMobs/Mobs/omnistudio_bosses_pets.yml into plugins/MythicMobs/Mobs/.",
            f"   - Copy {pfx}/MythicMobs/Skills/omnistudio_skills.yml into plugins/MythicMobs/Skills/.",
            f"   - Copy {pfx}/MCPets/omnistudio_pets.yml into plugins/MCPets/Pets/.",
            "   - Run /mm reload and /mcpets reload.",
            "",
            "3. Resource Pack & Custom Items (Choose ONE item plugin):",
            f"   - Nexo: copy {pfx}/Nexo/items/omnistudio_items.yml into plugins/Nexo/items/ and run /nexo reload all.",
            f"   - ItemsAdder: copy {pfx}/ItemsAdder/contents/omnistudio/ into plugins/ItemsAdder/contents/ and run /iazip.",
            f"   - CraftEngine: copy {pfx}/CraftEngine/resources/omnistudio/ into plugins/CraftEngine/resources/ and run /ce reload.",
            "",
            "4. CustomCrops (Crop Physics):",
            f"   - Copy {pfx}/CustomCrops/omnistudio_crops.yml into plugins/CustomCrops/contents/crops/ and run /customcrops reload.",
            "",
            "5. BetterHUD, TAB & HMCCosmetics (Optional Enterprise Integrations):",
            f"   - BetterHUD: import {pfx}/BetterHUD/omnistudio_hud.yml for BossBar, Skill Hotbar, Resource Bars, and 54-slot GUI.",
            f"   - TAB: import {pfx}/TAB/omnistudio_ranks.yml for 8 pixel rank badges (Owner through Member).",
            f"   - HMCCosmetics: import {pfx}/HMCCosmetics/omnistudio_cosmetics.yml for wearable wings, backpacks, and masks.",
            "",
            "6. Custom Foley Sounds & GeckoLib 4 Modder Export:",
            "   - All custom omnistudio:* sound events are packaged under assets/omnistudio/sounds/ with assets/omnistudio/sounds.json.",
            "   - Modders (Fabric / NeoForge / Forge) can drop geckolib/geo/*.geo.json (1.12.0) and",
            "     geckolib/animations/*.animation.json (1.8.0) directly into their GeckoLib 4 / AzureLib resource folder.",
            "",
            f"Catalog Summary: {base_cnt} base assets + {chroma_cnt} Chroma variants = {total_visual} visual models/packs",
            f"+ {custom_sound_count} custom .ogg Foley sounds + {geckolib_rig_count} GeckoLib 4 rigs.",
            "",
        ]
    )
    return "\n".join(lines)


def compile_commercial_plugin_configs(
    catalog_entries: Sequence[Mapping[str, Any]],
    out_dir: Union[str, Path],
    include_enterprise_configs: bool = False,
    config_prefix: str = "configs",
    chroma_variant_count: Optional[int] = None,
    custom_sound_count: int = 0,
    geckolib_rig_count: int = 0,
    namespace: str = "omnistudio",
) -> Dict[str, Any]:
    """Write the server configs and README_INSTALL.txt for the resource pack with this namespace."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    pfx = config_prefix.strip("/") or "configs"

    normalized = [
        _normalize_catalog_entry(entry, idx)
        for idx, entry in enumerate(catalog_entries)
    ]

    yaml_specs: List[Tuple[str, str, Any]] = [
        (
            f"{pfx}/MythicMobs/Mobs/omnistudio_bosses_pets.yml",
            "MythicMobs Bosses, Pets, Mounts, Chroma Tiers, and Crop Physics Carriers",
            _build_mythicmobs_mobs(normalized),
        ),
        (
            f"{pfx}/MythicMobs/Skills/omnistudio_skills.yml",
            "MythicMobs Combat, Chroma Skill Cast, Death, and Crop Physics Tumble Skills",
            _build_mythicmobs_skills(normalized),
        ),
        (
            f"{pfx}/ModelEngine/omnistudio_manifest.yml",
            "ModelEngine v4 Blueprint, Hitbox, Style School, Bone Tag, and Animation Manifest",
            _build_modelengine_manifest(normalized),
        ),
        (
            f"{pfx}/MCPets/omnistudio_pets.yml",
            "MCPets 4.x Pet, Mount, and Chroma Companion Definitions",
            _build_mcpets_config(normalized),
        ),
        (
            f"{pfx}/Nexo/items/omnistudio_items.yml",
            "Nexo Weapons, 3D Relics, Furniture, 2D RPG Icons, and Multi-Stage Crops",
            _build_nexo_items(normalized),
        ),
        (
            f"{pfx}/ItemsAdder/contents/omnistudio/configs/items.yml",
            "ItemsAdder Drag-and-Drop Namespace (omnistudio)",
            _build_itemsadder_items(normalized),
        ),
        (
            f"{pfx}/CraftEngine/resources/omnistudio/configuration/items.yml",
            "CraftEngine Native 1.21.4+ Client-Item Definitions",
            _build_craftengine_items(normalized),
        ),
        (
            f"{pfx}/CustomCrops/omnistudio_crops.yml",
            "CustomCrops Multi-Stage Growth and Crop Physics Sway Triggers",
            _build_customcrops_config(normalized),
        ),
    ]

    if include_enterprise_configs:
        yaml_specs.extend(
            [
                (
                    f"{pfx}/BetterHUD/omnistudio_hud.yml",
                    "BetterHUD BossBar, Skill Hotbar, Resource Bars, and 54-Slot GUI Font Layouts",
                    _build_betterhud_config(normalized),
                ),
                (
                    f"{pfx}/TAB/omnistudio_ranks.yml",
                    "TAB & LuckPerms 8-Tier Pixel Rank Badge Definitions",
                    _build_tab_ranks_config(normalized),
                ),
                (
                    f"{pfx}/HMCCosmetics/omnistudio_cosmetics.yml",
                    "HMCCosmetics Wearable Wings, Backpacks, Masks, and Crowns",
                    _build_hmccosmetics_config(normalized),
                ),
            ]
        )

    written_yaml: List[Dict[str, Any]] = []
    total_yaml_lines = 0
    for rel_path, header, payload in yaml_specs:
        rel_path = rel_path.replace("omnistudio", namespace)
        dest = root / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        text = _dump_yaml(payload, header).replace("omnistudio", namespace)
        dest.write_text(text, encoding="ascii")
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict) and len(parsed) > 0, f"Invalid YAML generated for {rel_path}"
        line_cnt = text.count("\n")
        total_yaml_lines += line_cnt
        written_yaml.append(
            {
                "rel_path": rel_path,
                "abs_path": str(dest),
                "lines": line_cnt,
                "top_level_keys": len(parsed),
                "yaml_valid": True,
            }
        )

    readme_rel = "README_INSTALL.txt"
    readme_path = root / readme_rel
    readme_text = _build_install_readme(
        normalized,
        [x["rel_path"] for x in written_yaml],
        config_prefix=pfx,
        chroma_variant_count=chroma_variant_count,
        custom_sound_count=custom_sound_count,
        geckolib_rig_count=geckolib_rig_count,
    )
    readme_path.write_text(readme_text.replace("omnistudio", namespace), encoding="ascii")

    return {
        "schema_version": SCHEMA_VERSION,
        "out_dir": str(root),
        "catalog_entry_count": len(normalized),
        "yaml_file_count": len(written_yaml),
        "total_yaml_lines": total_yaml_lines,
        "yaml_files": written_yaml,
        "readme_path": str(readme_path),
        "all_yaml_valid": all(item["yaml_valid"] for item in written_yaml),
    }

#!/usr/bin/env python3
"""Exhaustive Minecraft resource pack, 3D .bbmodel / .json geometry, and 2D sprite corpus analyzer."""

from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union
import zipfile

import numpy as np
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "4.0"

PENETRATION_THRESHOLD_VOXELS = 0.08
SOCKET_HINGE_MAX_PENETRATION_VOXELS = 8.0
THIN_PLANE_MAX_THICKNESS_VOXELS = 0.25
JOINT_AIR_GAP_THRESHOLD_VOXELS = 0.15
COPLANAR_PLANE_TOL_VOXELS = 0.02
COPLANAR_NORMAL_DOT_MIN = 0.999
COPLANAR_OVERLAP_AREA_MIN = 0.25
CSG_FLOATING_SEP_THRESHOLD_VOXELS = 0.10
CSG_MICRO_FLOATING_SEP_THRESHOLD_VOXELS = 0.04
CSG_WELDED_PEN_THRESHOLD_VOXELS = 0.05
SPECULAR_L_THRESHOLD = 0.86

FLOATING_VFX_BONE_TOKENS: Tuple[str, ...] = (
    "vfx",
    "fx_",
    "ef_",
    "aura",
    "orbit",
    "slash",
    "beam",
    "breath",
    "halo",
    "wisp",
    "orb",
    "particle",
    "ring",
    "flame",
    "fire",
    "spark",
    "projectile",
    "shockwave",
    "float",
    "hover",
    "lantern",
    "petal",
    "blossom",
    "spirit",
    "tassel",
)

NESTED_ARCHIVE_EXTS: frozenset[str] = frozenset(
    {".zip", ".rar", ".7z", ".tar", ".tgz", ".gz", ".bz2", ".xz"}
)

ECOSYSTEM_MARKERS: Dict[str, str] = {
    "itemsadder": "ItemsAdder",
    "oraxen": "Oraxen",
    "nexo": "Nexo",
    "mythicmobs": "MythicMobs",
    "modelengine": "ModelEngine",
    "meg": "ModelEngine",
    "crucible": "Crucible",
    "mcpets": "MCPets",
    "mmoitems": "MMOItems",
    "mmocore": "MMOCore",
    "hmccosmetics": "HMCCosmetics",
    "cosmeticscore": "CosmeticsCore",
    "magiccosmetics": "MagicCosmetics",
    "betterhud": "BetterHud",
    "deluxemenus": "DeluxeMenus",
    "customfishing": "CustomFishing",
    "customcrops": "CustomCrops",
    "citizens": "Citizens",
    "betonquest": "BetonQuest",
    "quests": "Quests",
    "resourcepack": "VanillaResourcePack",
    "resource_pack": "VanillaResourcePack",
    "pack": "VanillaResourcePack",
}

PACK_BOUNDARY_DIR_NAMES: frozenset[str] = frozenset(
    {
        "assets",
        "itemsadder",
        "oraxen",
        "nexo",
        "mythicmobs",
        "modelengine",
        "crucible",
        "mcpets",
        "mmoitems",
        "hmccosmetics",
        "cosmeticscore",
        "magiccosmetics",
        "betterhud",
        "customfishing",
        "customcrops",
    }
)

HITBOX_BONE_PREFIXES: Tuple[str, ...] = ("b_", "ob_", "tag_", "p_", "mount")
HITBOX_EXACT_NAMES: frozenset[str] = frozenset(
    {"hitbox", "subhitbox", "sub_hitbox", "b_hitbox", "collision", "bounding_box"}
)

CATEGORY_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("boss", ("boss", "dragon", "titan", "wyrm", "hydra", "kraken", "behemoth", "leviathan", "colossus", "overlord", "reaper", "lich", "golem_king", "demon_lord")),
    ("mount", ("mount", "steed", "horse", "griffin", "gryphon", "wyvern", "drake", "chariot", "broom")),
    ("pet", ("pet", "companion", "familiar", "minipet", "plushie", "plush", "baby_")),
    ("npc", ("npc", "merchant", "villager", "blacksmith", "shopkeeper", "guard", "wizard", "mage", "knight", "pirate", "trader")),
    ("mob", ("mob", "monster", "goblin", "orc", "skeleton", "zombie", "spider", "slime", "wraith", "ghost", "imp", "elemental", "golem", "wolf", "bear", "deer", "fox", "shark", "crab", "fish", "bee", "owl", "frog", "beetle", "scorpion", "serpent", "gargoyle", "minotaur", "troll", "ogre", "bandit", "cultist", "creature", "animal", "enemy")),
    ("weapon", ("sword", "blade", "katana", "greatsword", "dagger", "knife", "axe", "battleaxe", "waraxe", "hammer", "warhammer", "mace", "flail", "spear", "lance", "halberd", "glaive", "scythe", "staff", "wand", "scepter", "bow", "crossbow", "gun", "rifle", "pistol", "cannon", "shield", "trident", "claymore", "rapier", "scimitar", "club", "weapon")),
    ("tool", ("pickaxe", "shovel", "hoe", "fishing_rod", "rod", "wrench", "saw", "shears", "sickle", "brush", "compass", "spyglass", "lantern", "torch", "tool")),
    ("armor", ("armor", "armour", "helmet", "chestplate", "leggings", "boots", "gauntlet", "pauldron", "cuirass", "greaves")),
    ("cosmetic", ("cosmetic", "hat", "crown", "tiara", "horns", "halo", "wings", "wing", "backpack", "cape", "cloak", "scarf", "mask", "glasses", "goggles", "ears", "tail", "balloon", "aura", "headband", "visor", "hood")),
    ("furniture", ("furniture", "chair", "table", "desk", "bench", "sofa", "couch", "bed", "shelf", "bookshelf", "cabinet", "wardrobe", "throne", "stool", "lamp", "chandelier", "rug", "carpet", "fireplace", "clock", "piano", "mirror", "curtain", "bathtub", "sink", "toilet", "stove", "oven", "fridge", "couch")),
    ("vfx", ("vfx", "fx", "effect", "slash", "beam", "explosion", "projectile", "fireball", "meteor", "lightning", "portal", "magic_circle", "rune", "orb", "particle", "shockwave")),
    ("vehicle", ("vehicle", "car", "boat", "ship", "airship", "plane", "helicopter", "tank", "train", "cart", "wagon", "bike", "scooter", "mech")),
    ("crate", ("crate", "chest", "lootbox", "key", "vault", "safe", "barrel", "coffer")),
    ("food", ("food", "potion", "drink", "cake", "pie", "bread", "apple", "berry", "steak", "meat", "soup", "stew", "tea", "coffee", "beer", "wine", "candy", "burger", "pizza", "sushi", "donut", "cookie", "bottle", "elixir")),
    ("decoration", ("decor", "decoration", "statue", "fountain", "banner", "flag", "sign", "poster", "painting", "trophy", "flower", "plant", "tree", "bush", "crystal", "gem", "rock", "pillar", "column", "arch", "gate", "fence", "bridge", "tent", "campfire", "cauldron", "anvil", "totem", "altar", "shrine", "tomb", "grave", "pumpkin", "snowman", "gift", "present", "plush", "prop")),
    ("block", ("block", "ore", "brick", "stone", "wood", "plank", "log", "tile", "slab", "stair", "door", "window", "glass", "wall", "floor")),
)

MOLANG_TOKEN_RE = re.compile(
    r"\b(?:math\.|query\.|q\.|variable\.|v\.|temp\.|t\.)", re.IGNORECASE
)
DATA_URI_PNG_RE = re.compile(r"^data:image/[a-zA-Z0-9.+-]+;base64,(.+)$", re.DOTALL)


def _is_junk_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    for part in parts:
        if part == "__MACOSX" or part.startswith("._"):
            return True
    return False


def _safe_float(val: Any, default: float = 0.0) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        fval = float(val)
        return fval if math.isfinite(fval) else default
    if isinstance(val, str):
        try:
            fval = float(val.strip())
            return fval if math.isfinite(fval) else default
        except ValueError:
            return default
    return default


def _safe_vec3(val: Any, default: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> np.ndarray:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        return np.array(
            [
                _safe_float(val[0], default[0]),
                _safe_float(val[1], default[1]),
                _safe_float(val[2], default[2]),
            ],
            dtype=np.float64,
        )
    return np.array(default, dtype=np.float64)


def _ascii_clean(text: str, max_len: int = 120) -> str:
    cleaned = "".join(ch if 32 <= ord(ch) < 127 else "_" for ch in str(text))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3] + "..."
    return cleaned


def _slugify(text: str, max_len: int = 80) -> str:
    s = _ascii_clean(text, max_len=max_len * 2).lower()
    s = re.sub(r"[^a-z0-9._-]+", "_", s).strip("._-")
    if not s:
        s = "item"
    return s[:max_len]


def _round_opt(val: Optional[float], ndigits: int = 5) -> Optional[float]:
    if val is None or not math.isfinite(val):
        return None
    return round(float(val), ndigits)


def _quantiles_summary(values: Sequence[float], ndigits: int = 5) -> Dict[str, Any]:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not clean:
        return {
            "count": 0,
            "mean": None,
            "p10": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "min": None,
            "max": None,
        }
    arr = np.asarray(clean, dtype=np.float64)
    q10, q25, q50, q75, q90 = np.quantile(arr, [0.10, 0.25, 0.50, 0.75, 0.90])
    return {
        "count": int(arr.size),
        "mean": round(float(arr.mean()), ndigits),
        "p10": round(float(q10), ndigits),
        "p25": round(float(q25), ndigits),
        "p50": round(float(q50), ndigits),
        "p75": round(float(q75), ndigits),
        "p90": round(float(q90), ndigits),
        "min": round(float(arr.min()), ndigits),
        "max": round(float(arr.max()), ndigits),
    }


# ---------------------------------------------------------------------------
# 1. Vectorized NumPy Oklab & Texture / Shading / Plasticity Analyzer
# ---------------------------------------------------------------------------


def srgb_u8_to_oklab_np(
    rgb_u8: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Convert uint8 sRGB array (..., 3) to Oklab (L, a, b, C, h_deg) via Bjorn Ottosson matrices."""
    rgb = rgb_u8.astype(np.float64) * (1.0 / 255.0)
    lin = np.where(rgb <= 0.04045, rgb * (1.0 / 12.92), np.power((rgb + 0.055) * (1.0 / 1.055), 2.4))
    r = lin[..., 0]
    g = lin[..., 1]
    b = lin[..., 2]

    l_cone = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_cone = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_cone = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_root = np.cbrt(l_cone)
    m_root = np.cbrt(m_cone)
    s_root = np.cbrt(s_cone)

    L = 0.2104542553 * l_root + 0.7936177850 * m_root - 0.0040720468 * s_root
    a = 1.9779984951 * l_root - 2.4285922050 * m_root + 0.4505937099 * s_root
    b_ok = 0.0259040371 * l_root + 0.7827717662 * m_root - 0.8086757660 * s_root
    C = np.hypot(a, b_ok)
    h_deg = np.degrees(np.arctan2(b_ok, a)) % 360.0
    return L, a, b_ok, C, h_deg


def max_4connected_component_px(mask: np.ndarray) -> int:
    """Return pixel count of the largest 4-connected True cluster using row-run Union-Find."""
    h, w = mask.shape
    total = int(mask.sum())
    if total == 0:
        return 0
    if total == h * w:
        return total

    # Extract horizontal runs per row using vectorized diff
    padded = np.zeros((h, w + 2), dtype=np.int8)
    padded[:, 1:-1] = mask.astype(np.int8)
    diff = np.diff(padded, axis=1)

    parent: List[int] = []
    size: List[int] = []

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int) -> None:
        rx = find(x)
        ry = find(y)
        if rx != ry:
            if size[rx] < size[ry]:
                rx, ry = ry, rx
            parent[ry] = rx
            size[rx] += size[ry]

    prev_runs: List[Tuple[int, int, int]] = []
    for r in range(h):
        row_diff = diff[r]
        starts = np.flatnonzero(row_diff == 1)
        if starts.size == 0:
            prev_runs = []
            continue
        ends = np.flatnonzero(row_diff == -1)
        curr_runs: List[Tuple[int, int, int]] = []
        p_idx = 0
        n_prev = len(prev_runs)
        for s_val, e_val in zip(starts.tolist(), ends.tolist()):
            rid = len(parent)
            parent.append(rid)
            size.append(e_val - s_val)
            curr_runs.append((s_val, e_val, rid))
            while p_idx < n_prev and prev_runs[p_idx][1] <= s_val:
                p_idx += 1
            k = p_idx
            while k < n_prev and prev_runs[k][0] < e_val:
                union(rid, prev_runs[k][2])
                k += 1
        prev_runs = curr_runs

    return max(size) if size else 0


def _load_rgba_array(
    source: Union[Image.Image, np.ndarray, bytes, bytearray, Path, str],
    max_dim: int = 2048,
) -> Tuple[np.ndarray, int, int]:
    """Return (rgba_u8_array, original_width, original_height)."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr, np.full_like(arr, 255)], axis=-1)
        elif arr.ndim == 3 and arr.shape[2] == 3:
            alpha = np.full((arr.shape[0], arr.shape[1], 1), 255, dtype=np.uint8)
            arr = np.concatenate([arr.astype(np.uint8), alpha], axis=-1)
        elif arr.ndim == 3 and arr.shape[2] == 4:
            arr = arr.astype(np.uint8)
        else:
            raise ValueError(f"Unsupported array shape: {arr.shape}")
        orig_h, orig_w = int(arr.shape[0]), int(arr.shape[1])
        return arr, orig_w, orig_h

    if isinstance(source, Image.Image):
        img = source
    elif isinstance(source, (bytes, bytearray)):
        img = Image.open(io.BytesIO(source))
    else:
        img = Image.open(Path(source))

    orig_w, orig_h = img.size
    rgba = img.convert("RGBA")
    if max_dim > 0 and (orig_w > max_dim or orig_h > max_dim):
        scale = max_dim / float(max(orig_w, orig_h))
        nw = max(1, int(round(orig_w * scale)))
        nh = max(1, int(round(orig_h * scale)))
        rgba = rgba.resize((nw, nh), Image.Resampling.NEAREST)
    return np.asarray(rgba, dtype=np.uint8), int(orig_w), int(orig_h)


def _classify_outline_style(outline_L: float, outline_C: float, median_L: float) -> str:
    if outline_L <= 0.22 and outline_C < 0.035:
        return "dark_black"
    if outline_L <= 0.45 and outline_C >= 0.055:
        return "colored_selout"
    if outline_L <= 0.42 or (outline_L <= 0.50 and outline_L < median_L - 0.08):
        return "hybrid_rpg"
    return "bright_or_none"


def analyze_texture_image(
    source: Union[Image.Image, np.ndarray, bytes, bytearray, Path, str],
    cube_faces_uv: Optional[Sequence[Tuple[float, float, float, float]]] = None,
    uv_resolution: Optional[Tuple[float, float]] = None,
) -> Dict[str, Any]:
    """Compute vectorized NumPy Oklab color, shading, plasticity, outline, and UV-face metrics."""
    arr, orig_w, orig_h = _load_rgba_array(source)
    h, w = int(arr.shape[0]), int(arr.shape[1])
    opaque = arr[:, :, 3] >= 128
    opaque_px = int(opaque.sum())

    if opaque_px == 0:
        return {
            "width": orig_w,
            "height": orig_h,
            "opaque_px": 0,
            "unique_colors": 0,
            "L_p05": 0.0,
            "L_p25": 0.0,
            "L_p50": 0.0,
            "L_p75": 0.0,
            "L_p95": 0.0,
            "dL": 0.0,
            "C_p05": 0.0,
            "C_p50": 0.0,
            "C_p90": 0.0,
            "C_p95": 0.0,
            "dC": 0.0,
            "dh_deg": 0.0,
            "abs_dh_deg": 0.0,
            "micro_grain_std": 0.0,
            "specular_ratio": 0.0,
            "max_specular_cluster_px": 0,
            "outline_L_mean": None,
            "outline_C_mean": None,
            "outline_style": None,
            "mean_face_dL": None,
            "uv_fill_pct": None,
        }

    rgb_op = arr[opaque][:, :3]
    packed = (
        (rgb_op[:, 0].astype(np.uint32) << 16)
        | (rgb_op[:, 1].astype(np.uint32) << 8)
        | rgb_op[:, 2].astype(np.uint32)
    )
    unique_colors = int(np.unique(packed).size)

    L_op, a_op, b_op, C_op, _ = srgb_u8_to_oklab_np(rgb_op)

    l_p05, l_p25, l_p50, l_p75, l_p95 = np.quantile(L_op, [0.05, 0.25, 0.50, 0.75, 0.95])
    dL = float(l_p95 - l_p05)

    c_p05, c_p50, c_p90, c_p95 = np.quantile(C_op, [0.05, 0.50, 0.90, 0.95])
    dC = float(c_p95 - c_p05)

    # Shadow-to-highlight hue shift via chroma-weighted Oklab circular mean
    dark_sel = L_op <= l_p25
    bright_sel = L_op >= l_p75
    dark_a = float(a_op[dark_sel].mean()) if dark_sel.any() else 0.0
    dark_b = float(b_op[dark_sel].mean()) if dark_sel.any() else 0.0
    bright_a = float(a_op[bright_sel].mean()) if bright_sel.any() else 0.0
    bright_b = float(b_op[bright_sel].mean()) if bright_sel.any() else 0.0

    if math.hypot(dark_a, dark_b) < 1e-4 or math.hypot(bright_a, bright_b) < 1e-4:
        dh_deg = 0.0
    else:
        h_dark = math.degrees(math.atan2(dark_b, dark_a)) % 360.0
        h_bright = math.degrees(math.atan2(bright_b, bright_a)) % 360.0
        dh_deg = ((h_bright - h_dark + 180.0) % 360.0) - 180.0

    # Scatter L and C onto 2D grid for spatial grain, specular cluster, outline, and UV face stats
    L_grid = np.zeros((h, w), dtype=np.float64)
    C_grid = np.zeros((h, w), dtype=np.float64)
    L_grid[opaque] = L_op
    C_grid[opaque] = C_op

    # Local 4-neighbor finite-difference |dL| across adjacent opaque pixels
    diff_sum = 0.0
    diff_cnt = 0
    if w > 1:
        h_mask = opaque[:, :-1] & opaque[:, 1:]
        cnt_h = int(h_mask.sum())
        if cnt_h > 0:
            diff_sum += float(np.abs(L_grid[:, 1:] - L_grid[:, :-1])[h_mask].sum())
            diff_cnt += cnt_h
    if h > 1:
        v_mask = opaque[:-1, :] & opaque[1:, :]
        cnt_v = int(v_mask.sum())
        if cnt_v > 0:
            diff_sum += float(np.abs(L_grid[1:, :] - L_grid[:-1, :])[v_mask].sum())
            diff_cnt += cnt_v
    micro_grain_std = float(diff_sum / diff_cnt) if diff_cnt > 0 else 0.0

    # Specular ratio and largest 4-connected bright highlight blob
    spec_mask = opaque & (L_grid >= SPECULAR_L_THRESHOLD)
    spec_px = int(spec_mask.sum())
    specular_ratio = float(spec_px / opaque_px)
    max_spec_cluster = max_4connected_component_px(spec_mask) if spec_px > 0 else 0

    # 2D sprite outline analysis for textures <= 64x64
    outline_L_mean: Optional[float] = None
    outline_C_mean: Optional[float] = None
    outline_style: Optional[str] = None
    if orig_w <= 64 and orig_h <= 64:
        pad = np.zeros((h + 2, w + 2), dtype=bool)
        pad[1:-1, 1:-1] = opaque
        outline_mask = opaque & (
            (~pad[:-2, 1:-1])
            | (~pad[2:, 1:-1])
            | (~pad[1:-1, :-2])
            | (~pad[1:-1, 2:])
        )
        if outline_mask.any():
            outline_L_mean = float(L_grid[outline_mask].mean())
            outline_C_mean = float(C_grid[outline_mask].mean())
            outline_style = _classify_outline_style(outline_L_mean, outline_C_mean, float(l_p50))

    # Optional per-cube-face UV sampling for .bbmodel / 3D .json textures
    mean_face_dL: Optional[float] = None
    uv_fill_pct: Optional[float] = None
    if cube_faces_uv is not None and len(cube_faces_uv) > 0:
        res_w = float(uv_resolution[0]) if uv_resolution and uv_resolution[0] > 0 else float(w)
        res_h = float(uv_resolution[1]) if uv_resolution and uv_resolution[1] > 0 else float(h)
        sx = float(w) / res_w
        sy = float(h) / res_h

        uv_mask = np.zeros((h, w), dtype=bool)
        face_dls: List[float] = []
        for u0, v0, u1, v1 in cube_faces_uv:
            x0 = int(math.floor(min(u0, u1) * sx))
            x1 = int(math.ceil(max(u0, u1) * sx))
            y0 = int(math.floor(min(v0, v1) * sy))
            y1 = int(math.ceil(max(v0, v1) * sy))
            x0 = max(0, min(w, x0))
            x1 = max(0, min(w, x1))
            y0 = max(0, min(h, y0))
            y1 = max(0, min(h, y1))
            if x1 <= x0 or y1 <= y0:
                continue
            uv_mask[y0:y1, x0:x1] = True
            sub_op = opaque[y0:y1, x0:x1]
            if int(sub_op.sum()) >= 2:
                sub_L = L_grid[y0:y1, x0:x1][sub_op]
                q05, q95 = np.quantile(sub_L, [0.05, 0.95])
                face_dls.append(float(q95 - q05))
        uv_fill_pct = float(100.0 * uv_mask.sum() / float(h * w))
        if face_dls:
            mean_face_dL = float(sum(face_dls) / len(face_dls))

    return {
        "width": orig_w,
        "height": orig_h,
        "opaque_px": opaque_px,
        "unique_colors": unique_colors,
        "L_p05": round(float(l_p05), 5),
        "L_p25": round(float(l_p25), 5),
        "L_p50": round(float(l_p50), 5),
        "L_p75": round(float(l_p75), 5),
        "L_p95": round(float(l_p95), 5),
        "dL": round(dL, 5),
        "C_p05": round(float(c_p05), 5),
        "C_p50": round(float(c_p50), 5),
        "C_p90": round(float(c_p90), 5),
        "C_p95": round(float(c_p95), 5),
        "dC": round(dC, 5),
        "dh_deg": round(float(dh_deg), 3),
        "abs_dh_deg": round(abs(float(dh_deg)), 3),
        "micro_grain_std": round(micro_grain_std, 5),
        "specular_ratio": round(specular_ratio, 5),
        "max_specular_cluster_px": int(max_spec_cluster),
        "outline_L_mean": _round_opt(outline_L_mean, 5),
        "outline_C_mean": _round_opt(outline_C_mean, 5),
        "outline_style": outline_style,
        "mean_face_dL": _round_opt(mean_face_dL, 5),
        "uv_fill_pct": _round_opt(uv_fill_pct, 3),
    }


# ---------------------------------------------------------------------------
# 2. Exact 3D OBB + 15-Axis SAT + Coplanar Z-Fighting Geometry Analyzer
# ---------------------------------------------------------------------------


@dataclass
class OBB:
    """World-space 3D Oriented Bounding Box."""

    name: str
    center: np.ndarray        # shape (3,)
    axes: np.ndarray          # shape (3, 3), columns are unit local X, Y, Z axes
    half_extents: np.ndarray  # shape (3,), non-negative
    inflate: float = 0.0
    rotated: bool = False
    aabb_min: np.ndarray = None  # type: ignore[assignment]
    aabb_max: np.ndarray = None  # type: ignore[assignment]
    bone_uuid: str = ""
    bone_name: str = ""

    def __post_init__(self) -> None:
        aabb_half = np.abs(self.axes) @ self.half_extents
        self.aabb_min = self.center - aabb_half
        self.aabb_max = self.center + aabb_half


def euler_zyx_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """Blockbench / Three.js ZYX intrinsic Euler rotation matrix R = Rz @ Ry @ Rx."""
    if rx_deg == 0.0 and ry_deg == 0.0 and rz_deg == 0.0:
        return np.eye(3, dtype=np.float64)

    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float64)
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    Rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    return Rz @ Ry @ Rx


def _apply_rotation_about_origin(
    center: np.ndarray,
    axes: np.ndarray,
    rot_mat: np.ndarray,
    origin: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    new_center = rot_mat @ (center - origin) + origin
    new_axes = rot_mat @ axes
    return new_center, new_axes


def _clip_polygon_halfplane(
    poly: List[Tuple[float, float]],
    coord_idx: int,
    bound: float,
    keep_le: bool,
) -> List[Tuple[float, float]]:
    if not poly:
        return []
    out: List[Tuple[float, float]] = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        v1 = p1[coord_idx]
        v2 = p2[coord_idx]
        in1 = (v1 <= bound) if keep_le else (v1 >= bound)
        in2 = (v2 <= bound) if keep_le else (v2 >= bound)
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            denom = v2 - v1
            if abs(denom) > 1e-12:
                t = (bound - v1) / denom
                out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            denom = v2 - v1
            if abs(denom) > 1e-12:
                t = (bound - v1) / denom
                out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    return out


def clip_quad_to_aabb_2d(
    quad: Sequence[Tuple[float, float]],
    hx: float,
    hy: float,
) -> float:
    """Return exact 2D intersection area between a convex quad and [-hx, hx] x [-hy, hy]."""
    poly: List[Tuple[float, float]] = list(quad)
    poly = _clip_polygon_halfplane(poly, 0, -hx, keep_le=False)
    poly = _clip_polygon_halfplane(poly, 0, hx, keep_le=True)
    poly = _clip_polygon_halfplane(poly, 1, -hy, keep_le=False)
    poly = _clip_polygon_halfplane(poly, 1, hy, keep_le=True)
    if len(poly) < 3:
        return 0.0
    area2 = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return 0.5 * abs(area2)


def _sat_penetration_depth(a: OBB, b: OBB) -> float:
    """Exact 15-axis Separating Axis Theorem penetration depth between two 3D OBBs."""
    t = b.center - a.center
    A = a.axes
    B = b.axes
    eA = a.half_extents
    eB = b.half_extents

    # R[i, j] = dot(A[:, i], B[:, j])
    R = A.T @ B
    absR = np.abs(R) + 1e-9
    tA = A.T @ t

    min_overlap = float("inf")

    # 3 face normals of A
    for i in range(3):
        ra = float(eA[i])
        rb = float(eB[0] * absR[i, 0] + eB[1] * absR[i, 1] + eB[2] * absR[i, 2])
        overlap = ra + rb - abs(float(tA[i]))
        if overlap < min_overlap:
            min_overlap = overlap
            if min_overlap <= 0.0:
                return min_overlap

    # 3 face normals of B
    tB = B.T @ t
    for j in range(3):
        ra = float(eA[0] * absR[0, j] + eA[1] * absR[1, j] + eA[2] * absR[2, j])
        rb = float(eB[j])
        overlap = ra + rb - abs(float(tB[j]))
        if overlap < min_overlap:
            min_overlap = overlap
            if min_overlap <= 0.0:
                return min_overlap

    # 9 cross-product edge axes (A_i x B_j)
    # Skip if cubes are axis-aligned with each other (all cross products parallel to face axes)
    if a.rotated or b.rotated:
        for i in range(3):
            ai = A[:, i]
            for j in range(3):
                axis = np.cross(ai, B[:, j])
                norm = float(np.linalg.norm(axis))
                if norm < 1e-6:
                    continue
                u = axis * (1.0 / norm)
                ra = float(
                    eA[0] * abs(float(np.dot(u, A[:, 0])))
                    + eA[1] * abs(float(np.dot(u, A[:, 1])))
                    + eA[2] * abs(float(np.dot(u, A[:, 2])))
                )
                rb = float(
                    eB[0] * abs(float(np.dot(u, B[:, 0])))
                    + eB[1] * abs(float(np.dot(u, B[:, 1])))
                    + eB[2] * abs(float(np.dot(u, B[:, 2])))
                )
                overlap = ra + rb - abs(float(np.dot(t, u)))
                if overlap < min_overlap:
                    min_overlap = overlap
                    if min_overlap <= 0.0:
                        return min_overlap

    return min_overlap


def _has_coplanar_zfight(
    a: OBB,
    b: OBB,
    plane_tol: float = COPLANAR_PLANE_TOL_VOXELS,
    normal_dot_min: float = COPLANAR_NORMAL_DOT_MIN,
    area_min: float = COPLANAR_OVERLAP_AREA_MIN,
) -> bool:
    """Return True if distinct cubes A and B share same-normal near-coplanar overlapping faces."""
    A = a.axes
    B = b.axes
    eA = a.half_extents
    eB = b.half_extents
    R = A.T @ B  # R[i, j] = dot(A_i, B_j)

    other_axes = ((1, 2), (0, 2), (0, 1))

    for i in range(3):
        u1_idx, u2_idx = other_axes[i]
        hu1_a = float(eA[u1_idx])
        hu2_a = float(eA[u2_idx])
        if hu1_a <= 1e-6 or hu2_a <= 1e-6:
            continue
        u1_a = A[:, u1_idx]
        u2_a = A[:, u2_idx]

        for j in range(3):
            dot_ij = float(R[i, j])
            if abs(dot_ij) < normal_dot_min:
                continue
            v1_idx, v2_idx = other_axes[j]
            hv1_b = float(eB[v1_idx])
            hv2_b = float(eB[v2_idx])
            if hv1_b <= 1e-6 or hv2_b <= 1e-6:
                continue

            # Same outward normal means s_a * A_i and s_b * B_j point the same direction
            # => s_b = s_a * sign(dot_ij)
            sign_align = 1.0 if dot_ij > 0.0 else -1.0

            for s_a in (-1.0, 1.0):
                s_b = s_a * sign_align
                n_a = s_a * A[:, i]
                fc_a = a.center + (s_a * float(eA[i])) * A[:, i]
                fc_b = b.center + (s_b * float(eB[j])) * B[:, j]
                plane_dist = abs(float(np.dot(fc_b - fc_a, n_a)))
                if plane_dist > plane_tol:
                    continue

                # Project face B's 4 corners into face A's 2D tangent frame (u1_a, u2_a)
                rel = fc_b - fc_a
                cx = float(np.dot(rel, u1_a))
                cy = float(np.dot(rel, u2_a))

                v1_b = B[:, v1_idx]
                v2_b = B[:, v2_idx]
                dv1x = hv1_b * float(np.dot(v1_b, u1_a))
                dv1y = hv1_b * float(np.dot(v1_b, u2_a))
                dv2x = hv2_b * float(np.dot(v2_b, u1_a))
                dv2y = hv2_b * float(np.dot(v2_b, u2_a))

                # Fast axis-aligned check when in-plane tangents align with u1_a/u2_a
                if (
                    abs(dv1y) < 1e-6 and abs(dv2x) < 1e-6
                ) or (
                    abs(dv1x) < 1e-6 and abs(dv2y) < 1e-6
                ):
                    bx = abs(dv1x) + abs(dv2x)
                    by = abs(dv1y) + abs(dv2y)
                    ox = min(hu1_a, cx + bx) - max(-hu1_a, cx - bx)
                    oy = min(hu2_a, cy + by) - max(-hu2_a, cy - by)
                    area = max(0.0, ox) * max(0.0, oy)
                else:
                    quad = (
                        (cx - dv1x - dv2x, cy - dv1y - dv2y),
                        (cx + dv1x - dv2x, cy + dv1y - dv2y),
                        (cx + dv1x + dv2x, cy + dv1y + dv2y),
                        (cx - dv1x + dv2x, cy - dv1y + dv2y),
                    )
                    area = clip_quad_to_aabb_2d(quad, hu1_a, hu2_a)

                if area > area_min:
                    return True

    return False


def _is_concentric_inflate_pair(a: OBB, b: OBB) -> bool:
    """Check if one cube is a concentric inflate shell wrapping another cube."""
    if abs(a.inflate - b.inflate) <= 1e-5:
        return False
    outer, inner = (a, b) if a.inflate > b.inflate else (b, a)
    if outer.inflate <= 0.0:
        return False
    # Inner AABB strictly inside outer AABB with same approximate center
    if float(np.linalg.norm(outer.center - inner.center)) > max(0.5, outer.inflate * 2.0):
        return False
    return bool(
        np.all(inner.aabb_min >= outer.aabb_min - 1e-4)
        and np.all(inner.aabb_max <= outer.aabb_max + 1e-4)
    )


def _is_hitbox_name(name: str) -> bool:
    low = name.strip().lower()
    if low in HITBOX_EXACT_NAMES:
        return True
    for pfx in HITBOX_BONE_PREFIXES:
        if low.startswith(pfx):
            return True
    return False


def _is_floating_vfx_bone_name(name: str) -> bool:
    low = name.strip().lower()
    if not low or _is_hitbox_name(low):
        return True
    return any(tok in low for tok in FLOATING_VFX_BONE_TOKENS)


def _point_to_obb_distance(pt: np.ndarray, o: OBB) -> float:
    rel = o.axes.T @ (pt - o.center)
    excess = np.maximum(0.0, np.abs(rel) - o.half_extents)
    return float(np.linalg.norm(excess))


def _obb_corners(o: OBB) -> np.ndarray:
    signs = np.array(
        [
            [-1.0, -1.0, -1.0],
            [-1.0, -1.0, 1.0],
            [-1.0, 1.0, -1.0],
            [-1.0, 1.0, 1.0],
            [1.0, -1.0, -1.0],
            [1.0, -1.0, 1.0],
            [1.0, 1.0, -1.0],
            [1.0, 1.0, 1.0],
        ],
        dtype=np.float64,
    )
    local_pts = signs * o.half_extents[None, :]
    return o.center[None, :] + local_pts @ o.axes.T


def _obb_separation_distance(a: OBB, b: OBB) -> float:
    """Nearest Euclidean separation distance in voxels between two 3D OBBs (0.0 if intersecting)."""
    if _sat_penetration_depth(a, b) > 0.0:
        return 0.0

    # Exact separating-axis lower bound along the 6 face normals
    t = b.center - a.center
    A = a.axes
    B = b.axes
    eA = a.half_extents
    eB = b.half_extents
    absR = np.abs(A.T @ B) + 1e-9
    tA = A.T @ t
    tB = B.T @ t
    max_sep = 0.0
    for i in range(3):
        ra = float(eA[i])
        rb = float(eB[0] * absR[i, 0] + eB[1] * absR[i, 1] + eB[2] * absR[i, 2])
        sep = abs(float(tA[i])) - (ra + rb)
        if sep > max_sep:
            max_sep = sep
    for j in range(3):
        ra = float(eA[0] * absR[0, j] + eA[1] * absR[1, j] + eA[2] * absR[2, j])
        rb = float(eB[j])
        sep = abs(float(tB[j])) - (ra + rb)
        if sep > max_sep:
            max_sep = sep

    # Tight upper bound from corners and face centers of each OBB to the other
    pts_a = _obb_corners(a)
    pts_b = _obb_corners(b)
    rel_b_in_a = (pts_b - a.center[None, :]) @ A
    exc_b = np.maximum(0.0, np.abs(rel_b_in_a) - eA[None, :])
    d_b_to_a = float(np.linalg.norm(exc_b, axis=1).min())

    rel_a_in_b = (pts_a - b.center[None, :]) @ B
    exc_a = np.maximum(0.0, np.abs(rel_a_in_b) - eB[None, :])
    d_a_to_b = float(np.linalg.norm(exc_a, axis=1).min())

    # Include centers to handle crossed-bar configurations cleanly
    d_cent = min(_point_to_obb_distance(b.center, a), _point_to_obb_distance(a.center, b))
    upper = min(d_b_to_a, d_a_to_b, d_cent)
    return max(max_sep, upper) if upper <= max_sep * 1.75 + 0.05 else max_sep


def _extract_obbs_and_hierarchy_from_bbmodel(
    data: Mapping[str, Any],
    include_hidden: bool = False,
) -> Tuple[List[OBB], Dict[str, Any], Dict[str, str], Dict[str, str]]:
    """Build world-space OBBs plus parent-child bone maps from a parsed .bbmodel dict."""
    elements = data.get("elements")
    if not isinstance(elements, list):
        elements = []

    groups_by_uuid: Dict[str, Mapping[str, Any]] = {}
    raw_groups = data.get("groups")
    if isinstance(raw_groups, list):
        for g in raw_groups:
            if isinstance(g, Mapping) and isinstance(g.get("uuid"), str):
                groups_by_uuid[g["uuid"]] = g

    elem_ancestors: Dict[str, List[Mapping[str, Any]]] = {}
    elem_bone_id: Dict[str, str] = {}
    elem_bone_name: Dict[str, str] = {}
    elem_hidden_by_group: Dict[str, bool] = {}
    elem_in_hitbox_group: Dict[str, bool] = {}
    bone_parent: Dict[str, str] = {}
    bone_names: Dict[str, str] = {}
    bone_count = 0
    max_bone_depth = 0

    def walk_outliner(
        nodes: Any,
        ancestors: List[Mapping[str, Any]],
        parent_bone_id: str,
        parent_bone_name: str,
        hidden: bool,
        in_hitbox: bool,
        depth: int,
    ) -> None:
        nonlocal bone_count, max_bone_depth
        if not isinstance(nodes, list):
            return
        for node in nodes:
            if isinstance(node, str):
                if node in groups_by_uuid:
                    g = groups_by_uuid[node]
                    bone_count += 1
                    if depth + 1 > max_bone_depth:
                        max_bone_depth = depth + 1
                    g_name = str(g.get("name", ""))
                    g_hidden = hidden or (g.get("visibility") is False) or (g.get("export") is False)
                    g_hitbox = in_hitbox or _is_hitbox_name(g_name)
                    bone_parent[node] = parent_bone_id
                    bone_names[node] = g_name
                    walk_outliner(
                        g.get("children", []),
                        ancestors + [g],
                        node,
                        g_name,
                        g_hidden,
                        g_hitbox,
                        depth + 1,
                    )
                else:
                    elem_ancestors[node] = list(ancestors)
                    elem_bone_id[node] = parent_bone_id
                    elem_bone_name[node] = parent_bone_name
                    elem_hidden_by_group[node] = hidden
                    elem_in_hitbox_group[node] = in_hitbox
            elif isinstance(node, Mapping):
                g_uuid = node.get("uuid")
                g_ref = groups_by_uuid.get(g_uuid, node) if isinstance(g_uuid, str) else node
                bone_count += 1
                if depth + 1 > max_bone_depth:
                    max_bone_depth = depth + 1
                g_id = str(g_uuid) if isinstance(g_uuid, str) and g_uuid else f"__grp_{bone_count}"
                g_name = str(g_ref.get("name", node.get("name", "")))
                g_vis = node.get("visibility", g_ref.get("visibility", True))
                g_exp = node.get("export", g_ref.get("export", True))
                g_hidden = hidden or (g_vis is False) or (g_exp is False)
                g_hitbox = in_hitbox or _is_hitbox_name(g_name)
                bone_parent[g_id] = parent_bone_id
                bone_names[g_id] = g_name
                walk_outliner(
                    node.get("children", []),
                    ancestors + [g_ref],
                    g_id,
                    g_name,
                    g_hidden,
                    g_hitbox,
                    depth + 1,
                )

    walk_outliner(data.get("outliner", []), [], "", "", False, False, 0)

    obbs: List[OBB] = []
    cube_count = 0
    mesh_count = 0
    locator_count = 0
    hitbox_cube_count = 0
    hidden_cube_count = 0
    unique_rotations: Set[Tuple[float, float, float]] = set()

    for idx, el in enumerate(elements):
        if not isinstance(el, Mapping):
            continue
        el_type = str(el.get("type", "cube")).lower()
        if el_type == "mesh":
            mesh_count += 1
            continue
        if el_type in ("locator", "null_object", "camera", "texture_mesh"):
            locator_count += 1
            continue
        if "from" not in el or "to" not in el:
            continue

        cube_count += 1
        el_uuid = str(el.get("uuid", f"cube_{idx}"))
        el_name = str(el.get("name", f"cube_{idx}"))

        is_hitbox = elem_in_hitbox_group.get(el_uuid, False) or _is_hitbox_name(el_name)
        if is_hitbox:
            hitbox_cube_count += 1
            continue

        is_hidden = (
            elem_hidden_by_group.get(el_uuid, False)
            or (el.get("visibility") is False)
            or (el.get("export") is False)
        )
        if is_hidden:
            hidden_cube_count += 1
            if not include_hidden:
                continue

        from_pt = _safe_vec3(el.get("from"))
        to_pt = _safe_vec3(el.get("to"))
        inflate = _safe_float(el.get("inflate", 0.0), 0.0)

        mn = np.minimum(from_pt, to_pt) - inflate
        mx = np.maximum(from_pt, to_pt) + inflate
        half_extents = np.maximum(0.0, 0.5 * (mx - mn))
        if float(half_extents.max()) <= 1e-7:
            continue

        center = 0.5 * (mn + mx)
        axes = np.eye(3, dtype=np.float64)
        rotated = False

        rot_vec = _safe_vec3(el.get("rotation"))
        if np.any(np.abs(rot_vec) > 1e-6):
            rotated = True
            unique_rotations.add((round(float(rot_vec[0]), 2), round(float(rot_vec[1]), 2), round(float(rot_vec[2]), 2)))
            R_cube = euler_zyx_matrix(float(rot_vec[0]), float(rot_vec[1]), float(rot_vec[2]))
            o_cube = _safe_vec3(el.get("origin"))
            center, axes = _apply_rotation_about_origin(center, axes, R_cube, o_cube)

        ancestors = elem_ancestors.get(el_uuid, [])
        for grp in reversed(ancestors):
            g_rot = _safe_vec3(grp.get("rotation"))
            if np.any(np.abs(g_rot) > 1e-6):
                rotated = True
                R_grp = euler_zyx_matrix(float(g_rot[0]), float(g_rot[1]), float(g_rot[2]))
                o_grp = _safe_vec3(grp.get("origin"))
                center, axes = _apply_rotation_about_origin(center, axes, R_grp, o_grp)

        obbs.append(
            OBB(
                name=el_name,
                center=center,
                axes=axes,
                half_extents=half_extents,
                inflate=inflate,
                rotated=rotated,
                bone_uuid=elem_bone_id.get(el_uuid, ""),
                bone_name=elem_bone_name.get(el_uuid, ""),
            )
        )

    meta = {
        "total_elements": len(elements),
        "cube_count": cube_count,
        "visible_cube_count": len(obbs),
        "mesh_count": mesh_count,
        "locator_count": locator_count,
        "hitbox_cube_count": hitbox_cube_count,
        "hidden_cube_count": hidden_cube_count,
        "bone_count": bone_count,
        "max_bone_depth": max_bone_depth,
        "unique_rotations_count": len(unique_rotations),
    }
    return obbs, meta, bone_parent, bone_names


def extract_obbs_from_bbmodel(
    data: Mapping[str, Any],
    include_hidden: bool = False,
) -> Tuple[List[OBB], Dict[str, Any]]:
    """Build world-space OBBs from a parsed .bbmodel dict with full parent group rotation chains."""
    obbs, meta, _, _ = _extract_obbs_and_hierarchy_from_bbmodel(data, include_hidden=include_hidden)
    return obbs, meta


def extract_obbs_from_mc_json(data: Mapping[str, Any]) -> Tuple[List[OBB], Dict[str, Any]]:
    """Build world-space OBBs from a parsed Minecraft 3D JSON model dict."""
    elements = data.get("elements")
    if not isinstance(elements, list):
        elements = []

    obbs: List[OBB] = []
    cube_count = 0
    unique_rotations: Set[Tuple[str, float]] = set()

    for idx, el in enumerate(elements):
        if not isinstance(el, Mapping):
            continue
        if "from" not in el or "to" not in el:
            continue
        cube_count += 1
        from_pt = _safe_vec3(el.get("from"))
        to_pt = _safe_vec3(el.get("to"))
        inflate = _safe_float(el.get("inflate", 0.0), 0.0)

        mn = np.minimum(from_pt, to_pt) - inflate
        mx = np.maximum(from_pt, to_pt) + inflate
        half_extents = np.maximum(0.0, 0.5 * (mx - mn))
        if float(half_extents.max()) <= 1e-7:
            continue

        center = 0.5 * (mn + mx)
        axes = np.eye(3, dtype=np.float64)
        rotated = False

        rot = el.get("rotation")
        if isinstance(rot, Mapping):
            origin = _safe_vec3(rot.get("origin"), (8.0, 8.0, 8.0))
            if "angle" in rot and "axis" in rot:
                axis_name = str(rot.get("axis", "y")).lower()
                angle = _safe_float(rot.get("angle", 0.0), 0.0)
                if abs(angle) > 1e-6:
                    rotated = True
                    unique_rotations.add((axis_name, round(angle, 2)))
                    if rot.get("rescale") is True:
                        c_ang = abs(math.cos(math.radians(angle)))
                        if c_ang > 1e-3:
                            scale_factor = 1.0 / c_ang
                            for k, ax_ch in enumerate(("x", "y", "z")):
                                if ax_ch != axis_name:
                                    half_extents[k] *= scale_factor
                    rx = angle if axis_name == "x" else 0.0
                    ry = angle if axis_name == "y" else 0.0
                    rz = angle if axis_name == "z" else 0.0
                    R_mat = euler_zyx_matrix(rx, ry, rz)
                    center, axes = _apply_rotation_about_origin(center, axes, R_mat, origin)
            elif any(k in rot for k in ("x", "y", "z")):
                rx = _safe_float(rot.get("x", 0.0))
                ry = _safe_float(rot.get("y", 0.0))
                rz = _safe_float(rot.get("z", 0.0))
                if abs(rx) > 1e-6 or abs(ry) > 1e-6 or abs(rz) > 1e-6:
                    rotated = True
                    R_mat = euler_zyx_matrix(rx, ry, rz)
                    center, axes = _apply_rotation_about_origin(center, axes, R_mat, origin)

        obbs.append(
            OBB(
                name=str(el.get("name", f"elem_{idx}")),
                center=center,
                axes=axes,
                half_extents=half_extents,
                inflate=inflate,
                rotated=rotated,
            )
        )

    meta = {
        "total_elements": len(elements),
        "cube_count": cube_count,
        "visible_cube_count": len(obbs),
        "mesh_count": 0,
        "locator_count": 0,
        "hitbox_cube_count": 0,
        "hidden_cube_count": 0,
        "bone_count": 0,
        "max_bone_depth": 0,
        "unique_rotations_count": len(unique_rotations),
    }
    return obbs, meta


def _broadphase_candidate_pairs(obbs: Sequence[OBB], margin: float = 0.025) -> List[Tuple[int, int]]:
    """Fast AABB broadphase returning index pairs (i, j) with i < j within margin."""
    n = len(obbs)
    if n < 2:
        return []

    mins = np.array([o.aabb_min for o in obbs], dtype=np.float64)
    maxs = np.array([o.aabb_max for o in obbs], dtype=np.float64)

    if n <= 1600:
        # Vectorized upper-triangle overlap check
        ov_x = (mins[:, None, 0] <= maxs[None, :, 0] + margin) & (
            mins[None, :, 0] <= maxs[:, None, 0] + margin
        )
        ov_y = (mins[:, None, 1] <= maxs[None, :, 1] + margin) & (
            mins[None, :, 1] <= maxs[:, None, 1] + margin
        )
        ov_z = (mins[:, None, 2] <= maxs[None, :, 2] + margin) & (
            mins[None, :, 2] <= maxs[:, None, 2] + margin
        )
        ov = np.triu(ov_x & ov_y & ov_z, k=1)
        ii, jj = np.nonzero(ov)
        return list(zip(ii.tolist(), jj.tolist()))

    # Sweep-and-prune along X for huge models (> 1600 cubes)
    order = np.argsort(mins[:, 0])
    pairs: List[Tuple[int, int]] = []
    for a_pos in range(n):
        i = int(order[a_pos])
        max_x_i = float(maxs[i, 0]) + margin
        min_y_i = float(mins[i, 1]) - margin
        max_y_i = float(maxs[i, 1]) + margin
        min_z_i = float(mins[i, 2]) - margin
        max_z_i = float(maxs[i, 2]) + margin
        for b_pos in range(a_pos + 1, n):
            j = int(order[b_pos])
            if float(mins[j, 0]) > max_x_i:
                break
            if (
                float(mins[j, 1]) <= max_y_i
                and float(maxs[j, 1]) >= min_y_i
                and float(mins[j, 2]) <= max_z_i
                and float(maxs[j, 2]) >= min_z_i
            ):
                pairs.append((i, j) if i < j else (j, i))
    return pairs


def audit_obb_geometry(
    model_or_obbs: Union[Mapping[str, Any], Sequence[OBB]],
    model_format: str = "auto",
    include_hidden: bool = False,
    penetration_threshold: float = PENETRATION_THRESHOLD_VOXELS,
) -> Dict[str, Any]:
    """Run exact 15-axis SAT interpenetration, socket-hinge, air-gap, and coplanar z-fight analysis."""
    meta: Dict[str, Any]
    bone_parent: Dict[str, str] = {}
    bone_names: Dict[str, str] = {}
    if isinstance(model_or_obbs, Mapping):
        if model_format == "auto":
            is_bb = (
                "outliner" in model_or_obbs
                or "meta" in model_or_obbs
                or "resolution" in model_or_obbs
                or "groups" in model_or_obbs
            )
            fmt = "bbmodel" if is_bb else "mc_json_3d"
        else:
            fmt = model_format
        if fmt == "bbmodel":
            obbs, meta, bone_parent, bone_names = _extract_obbs_and_hierarchy_from_bbmodel(
                model_or_obbs, include_hidden=include_hidden
            )
        else:
            obbs, meta = extract_obbs_from_mc_json(model_or_obbs)
    else:
        obbs = list(model_or_obbs)
        meta = {
            "total_elements": len(obbs),
            "cube_count": len(obbs),
            "visible_cube_count": len(obbs),
            "mesh_count": 0,
            "locator_count": 0,
            "hitbox_cube_count": 0,
            "hidden_cube_count": 0,
            "bone_count": 0,
            "max_bone_depth": 0,
            "unique_rotations_count": 0,
        }

    n = len(obbs)
    if n == 0:
        return {
            **meta,
            "rotated_cube_count": 0,
            "rotated_cube_ratio": 0.0,
            "bounding_box": [0.0, 0.0, 0.0],
            "min_xyz": [0.0, 0.0, 0.0],
            "max_xyz": [0.0, 0.0, 0.0],
            "interpenetrating_pairs": 0,
            "max_penetration_voxels": 0.0,
            "interpenetration_rate": 0.0,
            "coplanar_zfight_pairs": 0,
            "concentric_inflate_pairs": 0,
            "socket_hinge_pairs": 0,
            "same_bone_sculpt_pairs": 0,
            "alpha_cutout_plane_count": 0,
            "joint_air_gap_audit": {
                "parent_child_pairs": 0,
                "socket_embedded_pairs": 0,
                "air_gap_pairs": 0,
                "max_joint_gap_voxels": 0.0,
                "air_gap_details": [],
            },
            "csg_welding_audit": {
                "structural_cube_count": 0,
                "floating_cube_count": 0,
                "floating_cube_ratio": 0.0,
                "micro_floating_cube_count": 0,
                "micro_floating_cube_ratio": 0.0,
                "welded_cube_count": 0,
                "welded_cube_ratio": 0.0,
                "touching_cube_count": 0,
                "sibling_welded_ratio": 1.0,
                "overall_nn_sep_p50": 0.0,
                "disconnected_components": 0,
                "fragmentation_ratio": 0.0,
                "same_bone_csg_weld_pairs": 0,
            },
            "inflate_stats": {
                "nonzero_count": 0,
                "distinct_inflates": [],
                "min": 0.0,
                "max": 0.0,
            },
        }

    all_mins = np.min(np.array([o.aabb_min for o in obbs], dtype=np.float64), axis=0)
    all_maxs = np.max(np.array([o.aabb_max for o in obbs], dtype=np.float64), axis=0)
    bbox = all_maxs - all_mins

    rotated_count = sum(1 for o in obbs if o.rotated)
    alpha_cutout_plane_count = sum(
        1 for o in obbs if float(np.min(o.half_extents) * 2.0) <= THIN_PLANE_MAX_THICKNESS_VOXELS + 1e-6
    )
    inflates = [o.inflate for o in obbs]
    nonzero_inflates = [round(v, 4) for v in inflates if abs(v) > 1e-6]
    distinct_inflates = sorted(set(nonzero_inflates))

    # Group OBBs by owning bone UUID and resolve immediate cube-owning parent bone
    bone_obbs: Dict[str, List[OBB]] = defaultdict(list)
    for o in obbs:
        if o.bone_uuid:
            bone_obbs[o.bone_uuid].append(o)

    def _effective_structural_parent(bid: str) -> str:
        cur = bone_parent.get(bid, "")
        hops = 0
        while cur and cur not in bone_obbs and hops < 2:
            if _is_floating_vfx_bone_name(bone_names.get(cur, "")):
                return ""
            cur = bone_parent.get(cur, "")
            hops += 1
        return cur if (cur and cur in bone_obbs) else ""

    eff_parent: Dict[str, str] = {
        bid: _effective_structural_parent(bid) for bid in bone_obbs
    }

    def _is_direct_parent_child_structural(ba: str, bb: str) -> bool:
        if not ba or not bb or ba == bb:
            return False
        if _is_floating_vfx_bone_name(bone_names.get(ba, "")) or _is_floating_vfx_bone_name(
            bone_names.get(bb, "")
        ):
            return False
        if bone_parent.get(ba) == bb or bone_parent.get(bb) == ba:
            return True
        return eff_parent.get(ba) == bb or eff_parent.get(bb) == ba

    pairs = _broadphase_candidate_pairs(obbs, margin=COPLANAR_PLANE_TOL_VOXELS + 0.005)
    interpenetrating_pairs = 0
    max_penetration = 0.0
    coplanar_zfight_pairs = 0
    concentric_inflate_pairs = 0
    socket_hinge_pairs = 0
    same_bone_sculpt_pairs = 0

    for i, j in pairs:
        oa = obbs[i]
        ob = obbs[j]
        pen = _sat_penetration_depth(oa, ob)
        is_zf = _has_coplanar_zfight(oa, ob)
        if is_zf:
            coplanar_zfight_pairs += 1
        if pen > penetration_threshold:
            if _is_concentric_inflate_pair(oa, ob):
                concentric_inflate_pairs += 1
            elif (
                (not is_zf)
                and pen <= SOCKET_HINGE_MAX_PENETRATION_VOXELS
                and _is_direct_parent_child_structural(oa.bone_uuid, ob.bone_uuid)
            ):
                socket_hinge_pairs += 1
            else:
                interpenetrating_pairs += 1
                if pen > max_penetration:
                    max_penetration = pen
                if (
                    (not is_zf)
                    and oa.bone_uuid
                    and oa.bone_uuid == ob.bone_uuid
                ):
                    same_bone_sculpt_pairs += 1

    # Structural parent-child joint air-gap audit
    pc_pairs = 0
    socket_embedded = 0
    air_gap_pairs = 0
    max_joint_gap = 0.0
    air_gap_details: List[Dict[str, Any]] = []

    for child_id, c_obbs in bone_obbs.items():
        child_name = bone_names.get(child_id, "")
        if _is_floating_vfx_bone_name(child_name):
            continue
        parent_id = eff_parent.get(child_id, "")
        if not parent_id or parent_id == child_id:
            continue
        parent_name = bone_names.get(parent_id, "")
        if _is_floating_vfx_bone_name(parent_name):
            continue
        p_obbs = bone_obbs.get(parent_id)
        if not p_obbs:
            continue

        pc_pairs += 1
        min_gap = float("inf")
        for pc in p_obbs:
            for cc in c_obbs:
                d = _obb_separation_distance(pc, cc)
                if d < min_gap:
                    min_gap = d
                    if min_gap <= 1e-6:
                        break
            if min_gap <= 1e-6:
                break

        if not math.isfinite(min_gap):
            min_gap = 0.0
        if min_gap <= 0.02:
            socket_embedded += 1
        if min_gap > max_joint_gap:
            max_joint_gap = min_gap
        if min_gap > JOINT_AIR_GAP_THRESHOLD_VOXELS:
            air_gap_pairs += 1
            if len(air_gap_details) < 16:
                air_gap_details.append(
                    {
                        "parent": parent_name,
                        "child": child_name,
                        "gap_voxels": round(float(min_gap), 4),
                    }
                )

    air_gap_details.sort(key=lambda item: -float(item["gap_voxels"]))

    # Watertight CSG welding & connectivity audit across structural (non-VFX) cubes
    struct_obbs = [
        o for o in obbs
        if not _is_floating_vfx_bone_name(o.bone_name) and not _is_floating_vfx_bone_name(o.name)
    ]
    if not struct_obbs:
        struct_obbs = list(obbs)
    m = len(struct_obbs)
    floating_010 = 0
    floating_004 = 0
    welded_005 = 0
    sib_eligible = 0
    sib_welded = 0
    nn_signed: List[float] = []
    disconnected_components = 1 if m == 1 else 0

    if m >= 2:
        s_mins = np.array([o.aabb_min for o in struct_obbs], dtype=np.float64)
        s_maxs = np.array([o.aabb_max for o in struct_obbs], dtype=np.float64)
        bone_counts: Counter[str] = Counter(o.bone_uuid for o in struct_obbs if o.bone_uuid)
        adj_struct: List[List[int]] = [[] for _ in range(m)]

        if m <= 1200:
            aabb_sep = np.linalg.norm(
                np.maximum(
                    0.0,
                    np.maximum(
                        s_mins[:, None, :] - s_maxs[None, :, :],
                        s_mins[None, :, :] - s_maxs[:, None, :],
                    ),
                ),
                axis=2,
            )
            np.fill_diagonal(aabb_sep, float("inf"))
        else:
            aabb_sep = None

        for i in range(m):
            oi = struct_obbs[i]
            best_sep = float("inf")
            best_weld_pen = 0.0
            best_sib_pen = 0.0
            has_sib = bool(oi.bone_uuid and bone_counts[oi.bone_uuid] >= 2)
            if has_sib:
                sib_eligible += 1

            if aabb_sep is not None:
                row = aabb_sep[i]
                cand_idx = np.where(row <= CSG_FLOATING_SEP_THRESHOLD_VOXELS + 0.05)[0]
                if cand_idx.size == 0:
                    cand_idx = np.argsort(row)[: min(6, m - 1)]
                cand_list = [int(x) for x in cand_idx if int(x) != i]
            else:
                cand_list = [j for j in range(m) if j != i]

            for j in cand_list:
                oj = struct_obbs[j]
                gap_lb = float(aabb_sep[i, j]) if aabb_sep is not None else float(
                    np.linalg.norm(
                        np.maximum(0.0, np.maximum(oi.aabb_min - oj.aabb_max, oj.aabb_min - oi.aabb_max))
                    )
                )
                if gap_lb <= 0.025:
                    pen = _sat_penetration_depth(oi, oj)
                    if pen > 0.0:
                        best_sep = 0.0
                        adj_struct[i].append(j)
                        adj_struct[j].append(i)
                        if pen >= CSG_WELDED_PEN_THRESHOLD_VOXELS and not _has_coplanar_zfight(oi, oj):
                            if pen > best_weld_pen:
                                best_weld_pen = pen
                            if has_sib and oi.bone_uuid == oj.bone_uuid and pen > best_sib_pen:
                                best_sib_pen = pen
                    else:
                        d = _obb_separation_distance(oi, oj)
                        if d < best_sep:
                            best_sep = d
                        if d <= CSG_MICRO_FLOATING_SEP_THRESHOLD_VOXELS:
                            adj_struct[i].append(j)
                            adj_struct[j].append(i)
                elif gap_lb < best_sep or gap_lb <= CSG_FLOATING_SEP_THRESHOLD_VOXELS + 0.02:
                    d = _obb_separation_distance(oi, oj)
                    if d < best_sep:
                        best_sep = d
                    if d <= CSG_MICRO_FLOATING_SEP_THRESHOLD_VOXELS:
                        adj_struct[i].append(j)
                        adj_struct[j].append(i)

            if not math.isfinite(best_sep):
                best_sep = 0.0
            if best_sep > CSG_FLOATING_SEP_THRESHOLD_VOXELS:
                floating_010 += 1
            if best_sep > CSG_MICRO_FLOATING_SEP_THRESHOLD_VOXELS:
                floating_004 += 1
            if best_weld_pen >= CSG_WELDED_PEN_THRESHOLD_VOXELS:
                welded_005 += 1
                nn_signed.append(-best_weld_pen)
            else:
                nn_signed.append(best_sep)
            if has_sib and best_sib_pen >= CSG_WELDED_PEN_THRESHOLD_VOXELS:
                sib_welded += 1

        # Connected components via BFS at <= 0.04v touch threshold
        vis_s = [False] * m
        disconnected_components = 0
        for i in range(m):
            if vis_s[i]:
                continue
            disconnected_components += 1
            stack = [i]
            vis_s[i] = True
            while stack:
                u = stack.pop()
                for v in adj_struct[u]:
                    if not vis_s[v]:
                        vis_s[v] = True
                        stack.append(v)
    elif m == 1:
        welded_005 = 1
        nn_signed.append(0.0)

    csg_welding_audit = {
        "structural_cube_count": int(m),
        "floating_cube_count": int(floating_010),
        "floating_cube_ratio": round(float(floating_010 / max(1, m)), 4),
        "micro_floating_cube_count": int(floating_004),
        "micro_floating_cube_ratio": round(float(floating_004 / max(1, m)), 4),
        "welded_cube_count": int(welded_005),
        "welded_cube_ratio": round(float(welded_005 / max(1, m)), 4),
        "touching_cube_count": int(max(0, m - floating_010 - welded_005)),
        "sibling_welded_ratio": round(float(sib_welded / sib_eligible), 4) if sib_eligible > 0 else 1.0,
        "overall_nn_sep_p50": round(float(np.median(nn_signed)), 4) if nn_signed else 0.0,
        "disconnected_components": int(disconnected_components),
        "fragmentation_ratio": round(float((disconnected_components - 1) / max(1, m - 1)), 4) if m > 1 else 0.0,
        "same_bone_csg_weld_pairs": int(same_bone_sculpt_pairs),
    }

    return {
        **meta,
        "rotated_cube_count": int(rotated_count),
        "rotated_cube_ratio": round(float(rotated_count / n), 4),
        "bounding_box": [round(float(bbox[0]), 3), round(float(bbox[1]), 3), round(float(bbox[2]), 3)],
        "min_xyz": [round(float(all_mins[0]), 3), round(float(all_mins[1]), 3), round(float(all_mins[2]), 3)],
        "max_xyz": [round(float(all_maxs[0]), 3), round(float(all_maxs[1]), 3), round(float(all_maxs[2]), 3)],
        "interpenetrating_pairs": int(interpenetrating_pairs),
        "max_penetration_voxels": round(float(max_penetration), 4),
        "interpenetration_rate": round(float(interpenetrating_pairs / max(1, n)), 4),
        "coplanar_zfight_pairs": int(coplanar_zfight_pairs),
        "concentric_inflate_pairs": int(concentric_inflate_pairs),
        "socket_hinge_pairs": int(socket_hinge_pairs),
        "same_bone_sculpt_pairs": int(same_bone_sculpt_pairs),
        "alpha_cutout_plane_count": int(alpha_cutout_plane_count),
        "joint_air_gap_audit": {
            "parent_child_pairs": int(pc_pairs),
            "socket_embedded_pairs": int(socket_embedded),
            "air_gap_pairs": int(air_gap_pairs),
            "max_joint_gap_voxels": round(float(max_joint_gap), 4),
            "air_gap_details": air_gap_details,
        },
        "csg_welding_audit": csg_welding_audit,
        "inflate_stats": {
            "nonzero_count": len(nonzero_inflates),
            "distinct_inflates": distinct_inflates[:32],
            "min": round(float(min(inflates)), 4),
            "max": round(float(max(inflates)), 4),
        },
    }


# ---------------------------------------------------------------------------
# 3. Model & Pack Classifiers and Parsers
# ---------------------------------------------------------------------------


def classify_category(
    rel_path: str,
    model_name: str = "",
    has_animations: bool = False,
    bone_count: int = 0,
    bbox: Optional[Sequence[float]] = None,
) -> str:
    """Classify a model or asset into a concise RPG category from path, name, and structure."""
    hay = f"{rel_path} {model_name}".lower().replace("-", "_")
    tokens = set(re.split(r"[^a-z0-9]+", hay))
    for cat, keywords in CATEGORY_KEYWORDS:
        for kw in keywords:
            if "_" in kw:
                if kw in hay:
                    return cat
            elif kw in tokens or kw in hay:
                return cat
    if has_animations and bone_count >= 5:
        max_dim = max(bbox) if bbox else 0.0
        return "boss" if max_dim >= 48.0 else "mob"
    return "prop" if bbox and max(bbox) > 0 else "unknown"


def classify_png_role(rel_path: str, width: int, height: int) -> str:
    """Classify a PNG file role (sprite_2d, gui_overlay, model_texture, font_atlas, other_texture)."""
    low = rel_path.lower().replace("\\", "/")
    if width > 2048 or height > 2048:
        return "banner_or_render"
    if any(tok in low for tok in ("/gui/", "/hud/", "/menu/", "/menus/", "/container/", "/interface/", "_gui.", "_menu.")):
        return "gui_overlay"
    if any(tok in low for tok in ("/font/", "/fonts/", "/glyph/", "/glyphs/", "/emoji/", "/ranks/", "/tags/")):
        return "font_atlas"
    if any(tok in low for tok in ("/entity/", "/mob/", "/mobs/", "/boss/", "/modelengine/", "/models/", "/armor/", "/furniture/")):
        if width > 64 or height > 64:
            return "model_texture"
    if width <= 64 and height <= 64:
        return "sprite_2d"
    if any(tok in low for tok in ("/item/", "/items/", "/icon/", "/icons/", "/block/", "/blocks/")):
        return "sprite_2d" if (width <= 128 and height <= 128) else "model_texture"
    return "model_texture"


def _extract_bbmodel_animations(data: Mapping[str, Any]) -> Dict[str, Any]:
    raw_anims = data.get("animations")
    if not isinstance(raw_anims, list):
        return {
            "animation_count": 0,
            "animation_names": [],
            "total_anim_length_sec": 0.0,
            "has_idle": False,
            "has_walk": False,
            "has_attack": False,
            "has_death": False,
            "has_molang_math": False,
            "keyframe_count": 0,
            "interpolation_types": [],
        }

    names: List[str] = []
    total_len = 0.0
    keyframe_count = 0
    interp_types: Set[str] = set()
    has_molang = False

    for anim in raw_anims:
        if not isinstance(anim, Mapping):
            continue
        aname = _ascii_clean(str(anim.get("name", "")), max_len=48)
        if aname:
            names.append(aname)
        total_len += max(0.0, _safe_float(anim.get("length", 0.0)))
        animators = anim.get("animators")
        if isinstance(animators, Mapping):
            for animator in animators.values():
                if not isinstance(animator, Mapping):
                    continue
                kfs = animator.get("keyframes")
                if not isinstance(kfs, list):
                    continue
                keyframe_count += len(kfs)
                for kf in kfs:
                    if not isinstance(kf, Mapping):
                        continue
                    itype = kf.get("interpolation")
                    if isinstance(itype, str) and itype:
                        interp_types.add(itype.lower())
                    dps = kf.get("data_points")
                    if isinstance(dps, list) and not has_molang:
                        for dp in dps:
                            if isinstance(dp, Mapping):
                                for v in dp.values():
                                    if isinstance(v, str) and MOLANG_TOKEN_RE.search(v):
                                        has_molang = True
                                        break
                            if has_molang:
                                break

    joined = " ".join(n.lower() for n in names)
    return {
        "animation_count": len(names),
        "animation_names": names[:32],
        "total_anim_length_sec": round(total_len, 3),
        "has_idle": "idle" in joined,
        "has_walk": any(k in joined for k in ("walk", "run", "move", "fly", "swim")),
        "has_attack": any(k in joined for k in ("attack", "slash", "bite", "cast", "skill", "shoot", "stomp", "roar")),
        "has_death": any(k in joined for k in ("death", "die", "dead")),
        "has_molang_math": has_molang,
        "keyframe_count": keyframe_count,
        "interpolation_types": sorted(interp_types),
    }


def _collect_bbmodel_face_uvs_by_tex(
    data: Mapping[str, Any],
) -> Dict[int, List[Tuple[float, float, float, float]]]:
    """Collect per-texture UV rectangles from all visible cubes in a .bbmodel dict."""
    by_tex: Dict[int, List[Tuple[float, float, float, float]]] = defaultdict(list)
    elements = data.get("elements")
    if not isinstance(elements, list):
        return by_tex

    for el in elements:
        if not isinstance(el, Mapping):
            continue
        if str(el.get("type", "cube")).lower() != "cube":
            continue
        if el.get("visibility") is False or el.get("export") is False:
            continue
        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        for face in faces.values():
            if not isinstance(face, Mapping):
                continue
            tex_id = face.get("texture")
            if tex_id is None or isinstance(tex_id, bool):
                continue
            try:
                tidx = int(tex_id)
            except (TypeError, ValueError):
                continue
            uv = face.get("uv")
            if isinstance(uv, (list, tuple)) and len(uv) >= 4:
                by_tex[tidx].append(
                    (
                        _safe_float(uv[0]),
                        _safe_float(uv[1]),
                        _safe_float(uv[2]),
                        _safe_float(uv[3]),
                    )
                )
    return by_tex


def _decode_bbmodel_texture_bytes(
    tex_entry: Mapping[str, Any],
    external_lookup: Optional[Mapping[str, bytes]] = None,
) -> Optional[bytes]:
    src = tex_entry.get("source")
    if isinstance(src, str) and src:
        m = DATA_URI_PNG_RE.match(src.strip())
        if m:
            try:
                return base64.b64decode(m.group(1), validate=False)
            except Exception:
                return None
    if external_lookup:
        for key_field in ("relative_path", "path", "name"):
            val = tex_entry.get(key_field)
            if isinstance(val, str) and val:
                base = Path(val.replace("\\", "/")).name.lower()
                if base in external_lookup:
                    return external_lookup[base]
                if not base.endswith(".png") and f"{base}.png" in external_lookup:
                    return external_lookup[f"{base}.png"]
    return None


def _aggregate_texture_metrics(tex_results: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not tex_results:
        return {
            "texture_count": 0,
            "resolutions": [],
            "opaque_px": 0,
            "unique_colors": 0,
            "L_p05": None,
            "L_p25": None,
            "L_p50": None,
            "L_p75": None,
            "L_p95": None,
            "dL": None,
            "C_p50": None,
            "C_p90": None,
            "C_p95": None,
            "dC": None,
            "dh_deg": None,
            "abs_dh_deg": None,
            "micro_grain_std": None,
            "specular_ratio": None,
            "max_specular_cluster_px": 0,
            "mean_face_dL": None,
            "uv_fill_pct": None,
        }

    def avg_field(key: str) -> Optional[float]:
        vals = [float(r[key]) for r in tex_results if r.get(key) is not None]
        return round(sum(vals) / len(vals), 5) if vals else None

    resolutions = sorted({f"{r['width']}x{r['height']}" for r in tex_results})
    return {
        "texture_count": len(tex_results),
        "resolutions": resolutions,
        "opaque_px": int(sum(int(r.get("opaque_px", 0)) for r in tex_results)),
        "unique_colors": int(max(int(r.get("unique_colors", 0)) for r in tex_results)),
        "L_p05": avg_field("L_p05"),
        "L_p25": avg_field("L_p25"),
        "L_p50": avg_field("L_p50"),
        "L_p75": avg_field("L_p75"),
        "L_p95": avg_field("L_p95"),
        "dL": avg_field("dL"),
        "C_p50": avg_field("C_p50"),
        "C_p90": avg_field("C_p90"),
        "C_p95": avg_field("C_p95"),
        "dC": avg_field("dC"),
        "dh_deg": avg_field("dh_deg"),
        "abs_dh_deg": avg_field("abs_dh_deg"),
        "micro_grain_std": avg_field("micro_grain_std"),
        "specular_ratio": avg_field("specular_ratio"),
        "max_specular_cluster_px": int(max(int(r.get("max_specular_cluster_px", 0)) for r in tex_results)),
        "mean_face_dL": avg_field("mean_face_dL"),
        "uv_fill_pct": avg_field("uv_fill_pct"),
    }


def _build_model_tags(
    geom: Mapping[str, Any],
    anims: Mapping[str, Any],
    tex: Mapping[str, Any],
    has_emissive: bool,
) -> List[str]:
    tags: List[str] = []
    cubes = int(geom.get("visible_cube_count", 0))
    zfight = int(geom.get("coplanar_zfight_pairs", 0))
    overlap = int(geom.get("interpenetrating_pairs", 0))
    inflate_nz = int(geom.get("inflate_stats", {}).get("nonzero_count", 0))

    if cubes > 0 and zfight == 0:
        tags.append("zero_zfight")
    elif zfight > 0:
        tags.append("zfight_detected")

    if cubes > 0 and overlap == 0:
        tags.append("zero_overlap")
    elif overlap > max(5, cubes * 0.4):
        tags.append("heavy_overlap")

    if inflate_nz > 0:
        tags.append("uses_inflate")
    if cubes >= 60:
        tags.append("high_detail_rig")
    elif 0 < cubes <= 15:
        tags.append("compact_mesh")

    if int(anims.get("animation_count", 0)) > 0:
        tags.append("animated")
    if anims.get("has_molang_math"):
        tags.append("molang_rig")
    if has_emissive:
        tags.append("emissive")

    dL = tex.get("dL")
    grain = tex.get("micro_grain_std")
    spec_cluster = int(tex.get("max_specular_cluster_px", 0))
    abs_dh = tex.get("abs_dh_deg")

    if dL is not None:
        if dL >= 0.45:
            tags.append("rich_shading")
        elif dL < 0.20:
            tags.append("flat_shading")
    if grain is not None:
        if grain >= 0.045:
            tags.append("hand_pixeled_grain")
        elif grain < 0.015:
            tags.append("smooth_plastic")
    if abs_dh is not None and abs_dh >= 15.0:
        tags.append("hue_shifted")
    if spec_cluster >= 25:
        tags.append("oversized_specular")
    return tags


def parse_bbmodel_dict(
    data: Mapping[str, Any],
    pack_id: str,
    rel_path: str,
    archive_path: Optional[str] = None,
    external_textures: Optional[Mapping[str, bytes]] = None,
) -> Dict[str, Any]:
    """Parse a .bbmodel JSON object into a complete catalog entry."""
    meta = data.get("meta") if isinstance(data.get("meta"), Mapping) else {}
    res = data.get("resolution") if isinstance(data.get("resolution"), Mapping) else {}
    res_w = _safe_float(res.get("width", 16), 16.0)
    res_h = _safe_float(res.get("height", 16), 16.0)

    geom = audit_obb_geometry(data, model_format="bbmodel")
    anims = _extract_bbmodel_animations(data)
    uvs_by_tex = _collect_bbmodel_face_uvs_by_tex(data)

    raw_textures = data.get("textures")
    tex_results: List[Dict[str, Any]] = []
    has_emissive = False
    if isinstance(raw_textures, list):
        for idx, tex_entry in enumerate(raw_textures):
            if not isinstance(tex_entry, Mapping):
                continue
            tname = str(tex_entry.get("name", "")).lower()
            if tname.endswith("_e.png") or tname.endswith("_e") or "emissive" in tname or "glow" in tname:
                has_emissive = True
            raw_bytes = _decode_bbmodel_texture_bytes(tex_entry, external_lookup=external_textures)
            if not raw_bytes:
                continue
            try:
                uv_res = (
                    _safe_float(tex_entry.get("uv_width", res_w), res_w),
                    _safe_float(tex_entry.get("uv_height", res_h), res_h),
                )
                t_metrics = analyze_texture_image(
                    raw_bytes,
                    cube_faces_uv=uvs_by_tex.get(idx, []),
                    uv_resolution=uv_res,
                )
                tex_results.append(t_metrics)
            except Exception:
                continue

    tex_agg = _aggregate_texture_metrics(tex_results)
    tex_agg["has_emissive_texture"] = has_emissive

    raw_name = str(data.get("name") or Path(rel_path).stem)
    name = _ascii_clean(raw_name, max_len=80)
    category = classify_category(
        rel_path=rel_path,
        model_name=name,
        has_animations=anims["animation_count"] > 0,
        bone_count=int(geom["bone_count"]),
        bbox=geom["bounding_box"],
    )
    tags = _build_model_tags(geom, anims, tex_agg, has_emissive)

    summary = (
        f"{category} bbmodel ({geom['visible_cube_count']} cubes, {geom['bone_count']} bones, "
        f"{anims['animation_count']} anims, overlap={geom['interpenetrating_pairs']}, "
        f"zfight={geom['coplanar_zfight_pairs']}, dL={tex_agg['dL']})"
    )

    model_id = _slugify(f"{pack_id}__{rel_path}", max_len=120)
    return {
        "model_id": model_id,
        "name": name,
        "pack_id": pack_id,
        "rel_path": _ascii_clean(rel_path, max_len=240),
        "archive_path": _ascii_clean(archive_path, max_len=240) if archive_path else None,
        "format": "bbmodel",
        "bb_format_version": _ascii_clean(str(meta.get("format_version", "")), max_len=24),
        "model_format": _ascii_clean(str(meta.get("model_format", "")), max_len=32),
        "box_uv": bool(meta.get("box_uv", False)),
        "resolution": [int(round(res_w)), int(round(res_h))],
        "category": category,
        "geometry": geom,
        "animations": anims,
        "textures": tex_agg,
        "tags": tags,
        "summary": summary,
    }


def _collect_mc_json_face_uvs(
    data: Mapping[str, Any],
) -> Dict[str, List[Tuple[float, float, float, float]]]:
    by_tex_key: Dict[str, List[Tuple[float, float, float, float]]] = defaultdict(list)
    elements = data.get("elements")
    if not isinstance(elements, list):
        return by_tex_key
    for el in elements:
        if not isinstance(el, Mapping):
            continue
        faces = el.get("faces")
        if not isinstance(faces, Mapping):
            continue
        for face in faces.values():
            if not isinstance(face, Mapping):
                continue
            tex_ref = face.get("texture")
            if not isinstance(tex_ref, str) or not tex_ref:
                continue
            key = tex_ref.lstrip("#")
            uv = face.get("uv")
            if isinstance(uv, (list, tuple)) and len(uv) >= 4:
                by_tex_key[key].append(
                    (
                        _safe_float(uv[0]),
                        _safe_float(uv[1]),
                        _safe_float(uv[2]),
                        _safe_float(uv[3]),
                    )
                )
    return by_tex_key


def _resolve_mc_texture_bytes(
    tex_ref: str,
    texture_index: Optional[Mapping[str, bytes]],
) -> Optional[bytes]:
    if not texture_index or not tex_ref:
        return None
    ref = tex_ref.strip().lstrip("#")
    if ":" in ref:
        ns, sub = ref.split(":", 1)
        candidates = (
            f"assets/{ns}/textures/{sub}.png",
            f"textures/{sub}.png",
            f"{sub}.png",
            Path(sub).name + ".png",
        )
    else:
        candidates = (
            f"assets/minecraft/textures/{ref}.png",
            f"textures/{ref}.png",
            f"{ref}.png",
            Path(ref).name + ".png",
        )
    for cand in candidates:
        low = cand.lower()
        if low in texture_index:
            return texture_index[low]
    return None


def is_3d_mc_json_model(data: Any) -> bool:
    """Return True if parsed JSON is a Minecraft 3D model with non-empty elements[]."""
    if not isinstance(data, Mapping):
        return False
    elements = data.get("elements")
    if not isinstance(elements, list) or len(elements) == 0:
        return False
    for el in elements:
        if isinstance(el, Mapping) and "from" in el and "to" in el:
            return True
    return False


def parse_mc_json_dict(
    data: Mapping[str, Any],
    pack_id: str,
    rel_path: str,
    archive_path: Optional[str] = None,
    texture_index: Optional[Mapping[str, bytes]] = None,
) -> Dict[str, Any]:
    """Parse a 3D Minecraft .json model dict into a complete catalog entry."""
    geom = audit_obb_geometry(data, model_format="mc_json_3d")
    raw_textures = data.get("textures") if isinstance(data.get("textures"), Mapping) else {}
    tex_size = data.get("texture_size")
    uv_res = (
        (_safe_float(tex_size[0], 16.0), _safe_float(tex_size[1], 16.0))
        if isinstance(tex_size, (list, tuple)) and len(tex_size) >= 2
        else (16.0, 16.0)
    )
    uvs_by_key = _collect_mc_json_face_uvs(data)

    tex_results: List[Dict[str, Any]] = []
    seen_refs: Set[str] = set()
    has_emissive = False
    for tkey, tref in raw_textures.items():
        if not isinstance(tref, str) or tref.startswith("#") or tkey == "particle":
            continue
        if tref in seen_refs:
            continue
        seen_refs.add(tref)
        if tref.lower().endswith("_e") or "emissive" in tref.lower():
            has_emissive = True
        raw_bytes = _resolve_mc_texture_bytes(tref, texture_index)
        if not raw_bytes:
            continue
        try:
            t_metrics = analyze_texture_image(
                raw_bytes,
                cube_faces_uv=uvs_by_key.get(str(tkey), []),
                uv_resolution=uv_res,
            )
            tex_results.append(t_metrics)
        except Exception:
            continue

    tex_agg = _aggregate_texture_metrics(tex_results)
    tex_agg["has_emissive_texture"] = has_emissive

    empty_anims = {
        "animation_count": 0,
        "animation_names": [],
        "total_anim_length_sec": 0.0,
        "has_idle": False,
        "has_walk": False,
        "has_attack": False,
        "has_death": False,
        "has_molang_math": False,
        "keyframe_count": 0,
        "interpolation_types": [],
    }
    name = _ascii_clean(Path(rel_path).stem, max_len=80)
    category = classify_category(
        rel_path=rel_path,
        model_name=name,
        has_animations=False,
        bone_count=0,
        bbox=geom["bounding_box"],
    )
    tags = _build_model_tags(geom, empty_anims, tex_agg, has_emissive)
    display = data.get("display") if isinstance(data.get("display"), Mapping) else {}
    summary = (
        f"{category} mc_json_3d ({geom['visible_cube_count']} cubes, "
        f"overlap={geom['interpenetrating_pairs']}, zfight={geom['coplanar_zfight_pairs']}, "
        f"dL={tex_agg['dL']})"
    )
    model_id = _slugify(f"{pack_id}__{rel_path}", max_len=120)
    return {
        "model_id": model_id,
        "name": name,
        "pack_id": pack_id,
        "rel_path": _ascii_clean(rel_path, max_len=240),
        "archive_path": _ascii_clean(archive_path, max_len=240) if archive_path else None,
        "format": "mc_json_3d",
        "parent": _ascii_clean(str(data.get("parent", "")), max_len=120) if data.get("parent") else None,
        "texture_refs": [_ascii_clean(str(v), max_len=120) for v in sorted(seen_refs)[:16]],
        "display_slots": sorted(str(k) for k in display.keys())[:16],
        "category": category,
        "geometry": geom,
        "animations": empty_anims,
        "textures": tex_agg,
        "tags": tags,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# 4. Safe Tar Extractor (TarSlip-Hardened)
# ---------------------------------------------------------------------------


def _validate_tar_member_path(name: str) -> Optional[str]:
    """Return normalized safe relative POSIX path or None if unsafe (TarSlip)."""
    if not name or "\x00" in name:
        return None
    norm = name.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        return None
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if not parts:
        return None
    if any(p == ".." for p in parts):
        return None
    return "/".join(parts)


def _is_safe_tar_link(member: tarfile.TarInfo, safe_rel: str, out_root: Path) -> bool:
    linkname = member.linkname
    if not linkname or "\x00" in linkname:
        return False
    norm_link = linkname.replace("\\", "/")
    if norm_link.startswith("/") or re.match(r"^[A-Za-z]:", norm_link):
        return False
    if member.issym():
        parent_dir = (out_root / safe_rel).parent
        resolved = (parent_dir / norm_link).resolve()
    else:
        resolved = (out_root / norm_link).resolve()
    try:
        return resolved.is_relative_to(out_root)
    except AttributeError:
        return str(resolved).startswith(str(out_root) + os.sep) or resolved == out_root


def extract_tar_safe(
    tar_path: Path,
    out_dir: Path,
    manifest_path: Path,
    progress_interval: int = 5000,
    manifest_only: bool = False,
) -> Dict[str, Any]:
    """Scan all tar members for TarSlip, write manifest JSON, and extract safely in O(N) streaming passes."""
    t0 = time.monotonic()
    tar_path = Path(tar_path).resolve()
    out_dir = Path(out_dir).resolve()
    manifest_path = Path(manifest_path).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    ext_hist: Counter[str] = Counter()
    top_folders: Dict[str, Dict[str, int]] = defaultdict(lambda: {"files": 0, "bytes": 0})
    nested_archives: List[Dict[str, Any]] = []
    blocked_samples: List[Dict[str, str]] = []
    blocked_count = 0
    total_members = 0
    safe_count = 0
    total_files = 0
    total_dirs = 0
    total_bytes = 0

    def classify_member(m: tarfile.TarInfo) -> Tuple[Optional[str], Optional[str]]:
        safe_rel = _validate_tar_member_path(m.name)
        if safe_rel is None:
            return None, "unsafe_path"
        if m.ischr() or m.isblk() or m.isfifo():
            return None, "special_device"
        if m.issym() or m.islnk():
            if not _is_safe_tar_link(m, safe_rel, out_dir):
                return None, f"unsafe_link:{_ascii_clean(m.linkname, 120)}"
        dest = (out_dir / safe_rel).resolve()
        if dest != out_dir and not dest.is_relative_to(out_dir):
            return None, "escape_root"
        return safe_rel, None

    # Pass 1: sequential scan and TarSlip validation
    with tarfile.open(tar_path, "r:*") as tf:
        for m in tf:
            total_members += 1
            safe_rel, block_reason = classify_member(m)
            if safe_rel is None:
                blocked_count += 1
                if len(blocked_samples) < 200:
                    blocked_samples.append(
                        {"name": _ascii_clean(m.name, 160), "reason": block_reason or "blocked"}
                    )
                continue

            safe_count += 1
            top = safe_rel.split("/", 1)[0]
            if m.isdir():
                total_dirs += 1
            elif m.isfile():
                total_files += 1
                sz = max(0, int(m.size))
                total_bytes += sz
                top_folders[top]["files"] += 1
                top_folders[top]["bytes"] += sz
                ext = PurePosixPath(safe_rel).suffix.lower() or "(no_ext)"
                ext_hist[ext] += 1
                if ext in NESTED_ARCHIVE_EXTS:
                    nested_archives.append({"rel_path": _ascii_clean(safe_rel, 240), "bytes": sz})

    manifest: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tar_path": str(tar_path),
        "out_dir": str(out_dir),
        "total_members": total_members,
        "safe_members": safe_count,
        "blocked_members_count": blocked_count,
        "blocked_samples": blocked_samples,
        "total_files": total_files,
        "total_dirs": total_dirs,
        "total_uncompressed_bytes": total_bytes,
        "top_level_folders": [
            {"name": _ascii_clean(k, 120), "files": v["files"], "bytes": v["bytes"]}
            for k, v in sorted(top_folders.items(), key=lambda kv: (-kv[1]["bytes"], kv[0]))
        ],
        "extension_histogram": dict(ext_hist.most_common()),
        "nested_archives_count": len(nested_archives),
        "nested_archives": nested_archives,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # Pass 2: sequential safe extraction (O(N) for both raw .tar and compressed .tar.gz)
    if not manifest_only:
        extracted_files = 0
        with tarfile.open(tar_path, "r:*") as tf:
            for m in tf:
                safe_rel, _ = classify_member(m)
                if safe_rel is None:
                    continue
                dest = out_dir / safe_rel
                if m.isdir():
                    dest.mkdir(parents=True, exist_ok=True)
                elif m.isfile():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    src_f = tf.extractfile(m)
                    if src_f is not None:
                        with src_f, open(dest, "wb") as dst_f:
                            shutil.copyfileobj(src_f, dst_f, length=1024 * 1024)
                    extracted_files += 1
                    if progress_interval > 0 and extracted_files % progress_interval == 0:
                        elapsed = time.monotonic() - t0
                        print(
                            f"[extract-tar] extracted {extracted_files}/{total_files} files ({elapsed:.1f}s)",
                            flush=True,
                        )
                elif m.issym():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if dest.exists() or dest.is_symlink():
                        dest.unlink()
                    os.symlink(m.linkname, dest)
                elif m.islnk():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    target = (out_dir / m.linkname.replace("\\", "/")).resolve()
                    if target.is_relative_to(out_dir) and target.exists():
                        if dest.exists():
                            dest.unlink()
                        os.link(target, dest)

        manifest["extracted_files"] = extracted_files
        manifest["elapsed_sec"] = round(time.monotonic() - t0, 2)
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    return manifest


# ---------------------------------------------------------------------------
# 5. Corpus Pack Discovery & Parallel Analyzer
# ---------------------------------------------------------------------------


@dataclass
class DiscoveredPack:
    pack_id: str
    name: str
    source_type: str  # "directory" | "zip"
    root_path: str    # absolute path to folder or zip
    rel_path: str     # relative path under corpus_root
    ecosystems: List[str]
    nested_zips: List[str]  # absolute paths to nested zips inside directory pack


def _detect_ecosystems_from_names(names: Iterable[str]) -> List[str]:
    found: Set[str] = set()
    for raw in names:
        low = raw.lower().replace("\\", "/")
        parts = [p for p in low.split("/") if p]
        for p in parts:
            if p in ECOSYSTEM_MARKERS:
                found.add(ECOSYSTEM_MARKERS[p])
            elif p == "pack.mcmeta" or p == "assets":
                found.add("VanillaResourcePack")
            elif p.endswith(".bbmodel"):
                found.add("BlockbenchModel")
    return sorted(found)


def _dir_has_strong_pack_marker(d: Path) -> bool:
    """True if directory directly contains pack.mcmeta, assets/, or an ecosystem folder."""
    try:
        entries = list(d.iterdir())
    except OSError:
        return False
    for entry in entries:
        low = entry.name.lower()
        if entry.is_file() and low == "pack.mcmeta":
            return True
        if entry.is_dir() and (low in PACK_BOUNDARY_DIR_NAMES or low in ("resourcepack", "resource_pack")):
            return True
    return False


def _dir_has_direct_pack_marker(d: Path) -> bool:
    """True if directory is a pack root (avoiding collapsing collection dirs with child packs)."""
    try:
        entries = list(d.iterdir())
    except OSError:
        return False
    has_strong = False
    has_bbmodel = False
    child_pack_dirs = 0
    for entry in entries:
        low = entry.name.lower()
        if entry.is_file():
            if low == "pack.mcmeta":
                has_strong = True
            elif low.endswith(".bbmodel"):
                has_bbmodel = True
        elif entry.is_dir() and not low.startswith(".") and low != "__macosx":
            if low in PACK_BOUNDARY_DIR_NAMES or low in ("resourcepack", "resource_pack"):
                has_strong = True
            elif _dir_has_strong_pack_marker(entry):
                child_pack_dirs += 1
    if child_pack_dirs >= 2:
        return False
    if has_strong:
        return True
    if has_bbmodel and child_pack_dirs == 0:
        return True
    return False


def _zip_has_pack_assets(zip_path: Path) -> Tuple[bool, List[str]]:
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = [n for n in zf.namelist() if not n.endswith("/") and not _is_junk_path(n)]
    except (zipfile.BadZipFile, OSError):
        return False, []
    has_asset = False
    for n in names:
        low = n.lower()
        if (
            low.endswith(".bbmodel")
            or low.endswith(".png")
            or low.endswith(".json")
            or low.endswith("pack.mcmeta")
        ):
            has_asset = True
            break
    if not has_asset:
        return False, []
    return True, _detect_ecosystems_from_names(names)


def discover_packs(corpus_root: Path) -> List[DiscoveredPack]:
    """Discover every folder pack and standalone/nested zip pack without double-counting."""
    corpus_root = Path(corpus_root).resolve()
    packs: List[DiscoveredPack] = []
    used_pack_ids: Set[str] = set()

    def unique_pack_id(rel_str: str) -> str:
        base = _slugify(rel_str.replace("/", "__"), max_len=96)
        pid = base
        idx = 2
        while pid in used_pack_ids:
            pid = f"{base}_{idx}"
            idx += 1
        used_pack_ids.add(pid)
        return pid

    # Walk directory tree top-down; stop descending once a directory is claimed as a folder pack
    claimed_dirs: List[Path] = []
    standalone_zips: List[Path] = []
    unclaimed_loose_files: Dict[Path, List[Path]] = defaultdict(list)

    for dirpath, dirnames, filenames in os.walk(corpus_root, followlinks=True):
        d = Path(dirpath)
        dirnames[:] = sorted(
            dn for dn in dirnames if dn != "__MACOSX" and not dn.startswith(".")
        )
        if d != corpus_root and _dir_has_direct_pack_marker(d):
            claimed_dirs.append(d)
            dirnames[:] = []  # Do not split sub-ecosystems of this pack into separate packs
            continue

        # If corpus_root itself is a single pack (directly contains pack.mcmeta or assets/)
        if d == corpus_root and _dir_has_direct_pack_marker(d):
            claimed_dirs.append(d)
            dirnames[:] = []
            continue

        for fn in sorted(filenames):
            if fn.startswith("._"):
                continue
            fp = d / fn
            ext = fp.suffix.lower()
            if ext == ".zip":
                standalone_zips.append(fp)
            elif ext in (".bbmodel", ".json", ".png"):
                unclaimed_loose_files[d].append(fp)

    # Register claimed directory packs (including any nested .zip inside them)
    for pdir in claimed_dirs:
        rel = "." if pdir == corpus_root else pdir.relative_to(corpus_root).as_posix()
        name = _ascii_clean(pdir.name, max_len=96)
        all_names: List[str] = []
        nested_zips: List[str] = []
        for rdir, rsubs, rfiles in os.walk(pdir, followlinks=True):
            rsubs[:] = [s for s in rsubs if s != "__MACOSX" and not s.startswith(".")]
            rp = Path(rdir)
            for s in rsubs:
                all_names.append(s)
            for rf in rfiles:
                if rf.startswith("._"):
                    continue
                fp = rp / rf
                all_names.append(fp.relative_to(pdir).as_posix())
                if fp.suffix.lower() == ".zip":
                    nested_zips.append(str(fp))
        ecos = _detect_ecosystems_from_names(all_names)
        for nz in nested_zips:
            ok, z_ecos = _zip_has_pack_assets(Path(nz))
            if ok:
                ecos = sorted(set(ecos) | set(z_ecos))
        packs.append(
            DiscoveredPack(
                pack_id=unique_pack_id(rel if rel != "." else name),
                name=name,
                source_type="directory",
                root_path=str(pdir),
                rel_path=_ascii_clean(rel, max_len=240),
                ecosystems=ecos or ["GenericPack"],
                nested_zips=sorted(nested_zips),
            )
        )

    # Register loose asset folders that had no pack markers
    for ldir, _files in sorted(unclaimed_loose_files.items()):
        if any(ldir == c or c in ldir.parents for c in claimed_dirs):
            continue
        rel = "." if ldir == corpus_root else ldir.relative_to(corpus_root).as_posix()
        name = _ascii_clean(ldir.name, max_len=96)
        packs.append(
            DiscoveredPack(
                pack_id=unique_pack_id(rel if rel != "." else name),
                name=name,
                source_type="directory",
                root_path=str(ldir),
                rel_path=_ascii_clean(rel, max_len=240),
                ecosystems=["LooseAssets"],
                nested_zips=[],
            )
        )

    # Register standalone .zip packs
    for zp in standalone_zips:
        ok, z_ecos = _zip_has_pack_assets(zp)
        if not ok:
            continue
        rel = zp.relative_to(corpus_root).as_posix()
        name = _ascii_clean(zp.stem, max_len=96)
        packs.append(
            DiscoveredPack(
                pack_id=unique_pack_id(rel),
                name=name,
                source_type="zip",
                root_path=str(zp),
                rel_path=_ascii_clean(rel, max_len=240),
                ecosystems=z_ecos or ["ZipPack"],
                nested_zips=[],
            )
        )

    return packs


def _safe_zip_member(name: str) -> bool:
    if not name or name.endswith("/") or "\x00" in name:
        return False
    if _is_junk_path(name):
        return False
    norm = name.replace("\\", "/")
    if norm.startswith("/") or ".." in norm.split("/"):
        return False
    return True


def _analyze_zip_stream(
    zf: zipfile.ZipFile,
    pack_id: str,
    archive_rel: str,
    allow_inner_zip: bool = True,
) -> Dict[str, Any]:
    """Inspect a ZipFile in-place without writing temporary uncompressed copies to disk."""
    models: List[Dict[str, Any]] = []
    sprites: List[Dict[str, Any]] = []
    counts = Counter()
    parse_errors = 0

    names = [n for n in zf.namelist() if _safe_zip_member(n)]

    # Build fast lookup map for PNG textures in this zip (only read on demand or cache small textures)
    png_names = [n for n in names if n.lower().endswith(".png")]
    bb_names = [n for n in names if n.lower().endswith(".bbmodel")]
    json_names = [n for n in names if n.lower().endswith(".json")]
    inner_zips = [n for n in names if n.lower().endswith(".zip")]

    for n in names:
        ext = PurePosixPath(n).suffix.lower()
        if ext in (".ogg", ".wav", ".mp3"):
            counts["sounds"] += 1
        elif ext in (".yml", ".yaml"):
            counts["yaml_configs"] += 1

    # Lazy-cached PNG bytes index for resolving 3D json / external bbmodel textures
    png_bytes_cache: Dict[str, bytes] = {}
    tex_index: Dict[str, bytes] = {}

    # Analyze all PNGs in the zip first (and populate small texture lookup for 3D models!)
    for pn in png_names:
        try:
            raw = zf.read(pn)
            metrics = analyze_texture_image(raw)
        except Exception:
            parse_errors += 1
            continue

        counts["png_total"] += 1
        role = classify_png_role(pn, metrics["width"], metrics["height"])
        counts[role] += 1

        if len(raw) <= 2_000_000:
            low_pn = pn.replace("\\", "/").lower()
            base_pn = PurePosixPath(low_pn).name
            tex_index[low_pn] = raw
            tex_index[base_pn] = raw
            if "assets/" in low_pn:
                tex_index[low_pn[low_pn.index("assets/") :]] = raw
            if "textures/" in low_pn:
                tex_index[low_pn[low_pn.index("textures/") :]] = raw
            png_bytes_cache[base_pn] = raw

        if role == "sprite_2d":
            sprites.append(
                {
                    "pack_id": pack_id,
                    "rel_path": _ascii_clean(pn, 240),
                    "archive_path": _ascii_clean(archive_rel, 240),
                    "role": role,
                    "metrics": metrics,
                }
            )

    # Parse every .bbmodel in zip
    for bn in bb_names:
        try:
            raw_text = zf.read(bn).decode("utf-8-sig", errors="replace")
            data = json.loads(raw_text)
            if not isinstance(data, Mapping):
                parse_errors += 1
                continue
            entry = parse_bbmodel_dict(
                data=data,
                pack_id=pack_id,
                rel_path=bn,
                archive_path=archive_rel,
                external_textures=png_bytes_cache,
            )
            models.append(entry)
            counts["bbmodels"] += 1
        except Exception:
            parse_errors += 1

    # Parse every 3D Minecraft .json model in zip
    for jn in json_names:
        low_jn = jn.lower()
        if low_jn.endswith("sounds.json") or "/lang/" in low_jn or low_jn.endswith("pack.mcmeta"):
            continue
        try:
            info = zf.getinfo(jn)
            if info.file_size > 25_000_000:
                continue
            raw_text = zf.read(jn).decode("utf-8-sig", errors="replace")
            if '"elements"' not in raw_text:
                continue
            data = json.loads(raw_text)
            if not is_3d_mc_json_model(data):
                continue
            entry = parse_mc_json_dict(
                data=data,
                pack_id=pack_id,
                rel_path=jn,
                archive_path=archive_rel,
                texture_index=tex_index,
            )
            models.append(entry)
            counts["mc_json_3d"] += 1
        except Exception:
            parse_errors += 1

    # Optionally inspect 1-level inner nested zips in memory (up to 128 MB compressed)
    if allow_inner_zip:
        for iz in inner_zips:
            try:
                info = zf.getinfo(iz)
                if info.file_size > 128_000_000:
                    continue
                counts["nested_zips"] += 1
                inner_bytes = zf.read(iz)
                with zipfile.ZipFile(io.BytesIO(inner_bytes), "r") as izf:
                    sub = _analyze_zip_stream(
                        izf,
                        pack_id=pack_id,
                        archive_rel=f"{archive_rel}::{iz}",
                        allow_inner_zip=False,
                    )
                models.extend(sub["models"])
                sprites.extend(sub["sprites"])
                counts.update(sub["counts"])
                parse_errors += sub["parse_errors"]
            except Exception:
                parse_errors += 1

    return {
        "models": models,
        "sprites": sprites,
        "counts": dict(counts),
        "parse_errors": parse_errors,
    }


def _analyze_single_pack_worker(task: Dict[str, Any]) -> Dict[str, Any]:
    """Worker entrypoint analyzing one DiscoveredPack completely."""
    pack_id = task["pack_id"]
    source_type = task["source_type"]
    root_path = Path(task["root_path"])
    rel_path = task["rel_path"]
    corpus_root = Path(task["corpus_root"])

    models: List[Dict[str, Any]] = []
    sprites: List[Dict[str, Any]] = []
    counts: Counter[str] = Counter()
    parse_errors = 0

    if source_type == "zip":
        try:
            with zipfile.ZipFile(root_path, "r") as zf:
                res = _analyze_zip_stream(zf, pack_id=pack_id, archive_rel=rel_path, allow_inner_zip=True)
            models.extend(res["models"])
            sprites.extend(res["sprites"])
            counts.update(res["counts"])
            parse_errors += res["parse_errors"]
        except Exception:
            parse_errors += 1
    else:
        # Directory pack: scan files + any nested zips
        png_files: List[Tuple[str, Path]] = []
        bb_files: List[Tuple[str, Path]] = []
        json_files: List[Tuple[str, Path]] = []
        zip_files: List[Path] = []

        for rdir, rsubs, rfiles in os.walk(root_path):
            rsubs[:] = sorted(s for s in rsubs if s != "__MACOSX" and not s.startswith("."))
            rp = Path(rdir)
            for fn in sorted(rfiles):
                if fn.startswith("._"):
                    continue
                fp = rp / fn
                ext = fp.suffix.lower()
                rel_in_pack = fp.relative_to(root_path).as_posix()
                if ext == ".png":
                    png_files.append((rel_in_pack, fp))
                elif ext == ".bbmodel":
                    bb_files.append((rel_in_pack, fp))
                elif ext == ".json":
                    json_files.append((rel_in_pack, fp))
                elif ext == ".zip":
                    zip_files.append(fp)
                elif ext in (".ogg", ".wav", ".mp3"):
                    counts["sounds"] += 1
                elif ext in (".yml", ".yaml"):
                    counts["yaml_configs"] += 1

        tex_index: Dict[str, bytes] = {}
        png_by_base: Dict[str, bytes] = {}

        for rel_in_pack, fp in png_files:
            try:
                raw = fp.read_bytes()
                metrics = analyze_texture_image(raw)
            except Exception:
                parse_errors += 1
                continue

            counts["png_total"] += 1
            role = classify_png_role(rel_in_pack, metrics["width"], metrics["height"])
            counts[role] += 1

            if len(raw) <= 2_000_000:
                low_p = rel_in_pack.lower()
                base_p = fp.name.lower()
                tex_index[low_p] = raw
                tex_index[base_p] = raw
                if "assets/" in low_p:
                    tex_index[low_p[low_p.index("assets/") :]] = raw
                if "textures/" in low_p:
                    tex_index[low_p[low_p.index("textures/") :]] = raw
                png_by_base[base_p] = raw

            if role == "sprite_2d":
                sprites.append(
                    {
                        "pack_id": pack_id,
                        "rel_path": _ascii_clean(rel_in_pack, 240),
                        "archive_path": None,
                        "role": role,
                        "metrics": metrics,
                    }
                )

        for rel_in_pack, fp in bb_files:
            try:
                raw_text = fp.read_text(encoding="utf-8-sig", errors="replace")
                data = json.loads(raw_text)
                if not isinstance(data, Mapping):
                    parse_errors += 1
                    continue
                entry = parse_bbmodel_dict(
                    data=data,
                    pack_id=pack_id,
                    rel_path=rel_in_pack,
                    archive_path=None,
                    external_textures=png_by_base,
                )
                models.append(entry)
                counts["bbmodels"] += 1
            except Exception:
                parse_errors += 1

        for rel_in_pack, fp in json_files:
            low_jn = rel_in_pack.lower()
            if low_jn.endswith("sounds.json") or "/lang/" in low_jn:
                continue
            try:
                if fp.stat().st_size > 25_000_000:
                    continue
                raw_text = fp.read_text(encoding="utf-8-sig", errors="replace")
                if '"elements"' not in raw_text:
                    continue
                data = json.loads(raw_text)
                if not is_3d_mc_json_model(data):
                    continue
                entry = parse_mc_json_dict(
                    data=data,
                    pack_id=pack_id,
                    rel_path=rel_in_pack,
                    archive_path=None,
                    texture_index=tex_index,
                )
                models.append(entry)
                counts["mc_json_3d"] += 1
            except Exception:
                parse_errors += 1

        for zfp in zip_files:
            counts["nested_zips"] += 1
            try:
                z_rel = zfp.relative_to(corpus_root).as_posix()
                with zipfile.ZipFile(zfp, "r") as zf:
                    res = _analyze_zip_stream(zf, pack_id=pack_id, archive_rel=z_rel, allow_inner_zip=True)
                models.extend(res["models"])
                sprites.extend(res["sprites"])
                counts.update(res["counts"])
                parse_errors += res["parse_errors"]
            except Exception:
                parse_errors += 1

    # Summarize this pack
    pack_summary = _build_pack_catalog_entry(task, models, sprites, dict(counts), parse_errors)
    return {
        "pack": pack_summary,
        "models": models,
        "sprites": sprites,
        "parse_errors": parse_errors,
    }


def _build_pack_catalog_entry(
    task: Mapping[str, Any],
    models: Sequence[Mapping[str, Any]],
    sprites: Sequence[Mapping[str, Any]],
    counts: Mapping[str, int],
    parse_errors: int,
) -> Dict[str, Any]:
    # Collect art metrics across 2D sprites + model textures
    dLs: List[float] = []
    C_p50s: List[float] = []
    dCs: List[float] = []
    abs_dhs: List[float] = []
    grains: List[float] = []
    spec_ratios: List[float] = []
    spec_clusters: List[float] = []
    outline_styles: Counter[str] = Counter()
    resolutions: Counter[str] = Counter()

    for sp in sprites:
        m = sp["metrics"]
        if m.get("opaque_px", 0) > 0:
            dLs.append(float(m["dL"]))
            C_p50s.append(float(m["C_p50"]))
            dCs.append(float(m["dC"]))
            abs_dhs.append(float(m["abs_dh_deg"]))
            grains.append(float(m["micro_grain_std"]))
            spec_ratios.append(float(m["specular_ratio"]))
            spec_clusters.append(float(m["max_specular_cluster_px"]))
            if m.get("outline_style"):
                outline_styles[str(m["outline_style"])] += 1
            resolutions[f"{m['width']}x{m['height']}"] += 1

    for md in models:
        tm = md.get("textures", {})
        if tm.get("dL") is not None:
            dLs.append(float(tm["dL"]))
            C_p50s.append(float(tm["C_p50"]))
            dCs.append(float(tm["dC"]))
            abs_dhs.append(float(tm["abs_dh_deg"]))
            grains.append(float(tm["micro_grain_std"]))
            spec_ratios.append(float(tm["specular_ratio"]))
            spec_clusters.append(float(tm["max_specular_cluster_px"]))
        for r in tm.get("resolutions", []):
            resolutions[str(r)] += 1

    def med(vals: Sequence[float]) -> Optional[float]:
        return round(float(np.median(vals)), 5) if vals else None

    art_sig = {
        "median_dL": med(dLs),
        "median_C_p50": med(C_p50s),
        "median_dC": med(dCs),
        "median_abs_dh_deg": med(abs_dhs),
        "median_micro_grain_std": med(grains),
        "median_specular_ratio": med(spec_ratios),
        "median_max_specular_cluster_px": med(spec_clusters),
        "dominant_outline_style": outline_styles.most_common(1)[0][0] if outline_styles else None,
        "dominant_resolution": resolutions.most_common(1)[0][0] if resolutions else None,
    }

    n_models = len(models)
    zero_zfight = sum(1 for m in models if int(m["geometry"]["coplanar_zfight_pairs"]) == 0)
    zero_overlap = sum(1 for m in models if int(m["geometry"]["interpenetrating_pairs"]) == 0)
    uses_inflate = sum(1 for m in models if int(m["geometry"]["inflate_stats"]["nonzero_count"]) > 0)

    geom_clean = {
        "total_3d_models": n_models,
        "zero_zfight_pct": round(100.0 * zero_zfight / n_models, 2) if n_models else None,
        "zero_overlap_pct": round(100.0 * zero_overlap / n_models, 2) if n_models else None,
        "uses_inflate_pct": round(100.0 * uses_inflate / n_models, 2) if n_models else None,
        "median_cubes": med([float(m["geometry"]["visible_cube_count"]) for m in models]),
        "median_interpenetrating_pairs": med([float(m["geometry"]["interpenetrating_pairs"]) for m in models]),
        "median_coplanar_zfight_pairs": med([float(m["geometry"]["coplanar_zfight_pairs"]) for m in models]),
    }

    cat_hist = Counter(str(m["category"]) for m in models)
    pack_tags: List[str] = []
    if art_sig["median_dL"] is not None and art_sig["median_dL"] >= 0.45:
        pack_tags.append("rich_contrast")
    if art_sig["median_micro_grain_std"] is not None and art_sig["median_micro_grain_std"] >= 0.045:
        pack_tags.append("textured_pixel_art")
    if geom_clean["zero_zfight_pct"] is not None and geom_clean["zero_zfight_pct"] >= 90.0:
        pack_tags.append("clean_3d_geometry")
    if counts.get("bbmodels", 0) > 0:
        pack_tags.append("has_bbmodels")
    if counts.get("mc_json_3d", 0) > 0:
        pack_tags.append("has_3d_json")
    if counts.get("sprite_2d", 0) > 0:
        pack_tags.append("has_2d_sprites")
    if counts.get("gui_overlay", 0) > 0:
        pack_tags.append("has_gui")

    asset_counts = {
        "bbmodels": int(counts.get("bbmodels", 0)),
        "mc_json_3d": int(counts.get("mc_json_3d", 0)),
        "png_total": int(counts.get("png_total", 0)),
        "sprites_2d": int(counts.get("sprite_2d", 0)),
        "gui_overlays": int(counts.get("gui_overlay", 0)),
        "model_textures": int(counts.get("model_texture", 0)),
        "font_atlases": int(counts.get("font_atlas", 0)),
        "sounds": int(counts.get("sounds", 0)),
        "yaml_configs": int(counts.get("yaml_configs", 0)),
        "nested_zips": int(counts.get("nested_zips", 0)),
    }

    eco_str = "/".join(task["ecosystems"][:3])
    summary = (
        f"{eco_str} pack: {asset_counts['bbmodels']} bbmodels, {asset_counts['mc_json_3d']} 3D json, "
        f"{asset_counts['sprites_2d']} 2D sprites; median dL={art_sig['median_dL']}, "
        f"grain={art_sig['median_micro_grain_std']}, zero_zfight={geom_clean['zero_zfight_pct']}%"
    )

    return {
        "pack_id": task["pack_id"],
        "name": task["name"],
        "source_type": task["source_type"],
        "rel_path": task["rel_path"],
        "ecosystems": task["ecosystems"],
        "asset_counts": asset_counts,
        "art_signature": art_sig,
        "geometry_cleanliness": geom_clean,
        "categories": dict(cat_hist.most_common()),
        "tags": pack_tags,
        "parse_errors": int(parse_errors),
        "summary": summary,
    }


def _build_corpus_priors(
    models: Sequence[Mapping[str, Any]],
    sprites: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Compute aggregated quantile targets across 2D sprites, .bbmodel textures, and 3D geometry."""
    # 1. 2D Sprites
    valid_sprites = [s["metrics"] for s in sprites if int(s["metrics"].get("opaque_px", 0)) >= 8]
    clean_rpg_sprites = [
        m
        for m in valid_sprites
        if float(m["dL"]) >= 0.30
        and float(m["micro_grain_std"]) >= 0.03
        and int(m["max_specular_cluster_px"]) <= 12
    ]

    def sprite_block(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        outlines = Counter(str(m["outline_style"]) for m in items if m.get("outline_style"))
        res_hist = Counter(f"{m['width']}x{m['height']}" for m in items)
        return {
            "sample_count": len(items),
            "dL": _quantiles_summary([m["dL"] for m in items]),
            "L_p05": _quantiles_summary([m["L_p05"] for m in items]),
            "L_p25": _quantiles_summary([m["L_p25"] for m in items]),
            "L_p50": _quantiles_summary([m["L_p50"] for m in items]),
            "L_p75": _quantiles_summary([m["L_p75"] for m in items]),
            "L_p95": _quantiles_summary([m["L_p95"] for m in items]),
            "C_p50": _quantiles_summary([m["C_p50"] for m in items]),
            "C_p90": _quantiles_summary([m["C_p90"] for m in items]),
            "C_p95": _quantiles_summary([m["C_p95"] for m in items]),
            "dC": _quantiles_summary([m["dC"] for m in items]),
            "dh_deg": _quantiles_summary([m["dh_deg"] for m in items], ndigits=3),
            "abs_dh_deg": _quantiles_summary([m["abs_dh_deg"] for m in items], ndigits=3),
            "micro_grain_std": _quantiles_summary([m["micro_grain_std"] for m in items]),
            "specular_ratio": _quantiles_summary([m["specular_ratio"] for m in items]),
            "max_specular_cluster_px": _quantiles_summary([m["max_specular_cluster_px"] for m in items], ndigits=2),
            "unique_colors": _quantiles_summary([m["unique_colors"] for m in items], ndigits=2),
            "outline_L_mean": _quantiles_summary(
                [m["outline_L_mean"] for m in items if m.get("outline_L_mean") is not None]
            ),
            "outline_C_mean": _quantiles_summary(
                [m["outline_C_mean"] for m in items if m.get("outline_C_mean") is not None]
            ),
            "outline_style_distribution": dict(outlines.most_common()),
            "resolution_distribution": dict(res_hist.most_common(16)),
        }

    # 2. .bbmodel Textures
    bb_models = [m for m in models if m["format"] == "bbmodel"]
    mc_models = [m for m in models if m["format"] == "mc_json_3d"]
    bb_tex = [m["textures"] for m in bb_models if m.get("textures", {}).get("dL") is not None]
    bb_tex_res = Counter()
    for t in bb_tex:
        for r in t.get("resolutions", []):
            bb_tex_res[str(r)] += 1

    bb_tex_priors = {
        "sample_count": len(bb_tex),
        "dL": _quantiles_summary([t["dL"] for t in bb_tex]),
        "L_p05": _quantiles_summary([t["L_p05"] for t in bb_tex if t.get("L_p05") is not None]),
        "L_p50": _quantiles_summary([t["L_p50"] for t in bb_tex if t.get("L_p50") is not None]),
        "L_p95": _quantiles_summary([t["L_p95"] for t in bb_tex if t.get("L_p95") is not None]),
        "C_p50": _quantiles_summary([t["C_p50"] for t in bb_tex if t.get("C_p50") is not None]),
        "C_p90": _quantiles_summary([t["C_p90"] for t in bb_tex if t.get("C_p90") is not None]),
        "dC": _quantiles_summary([t["dC"] for t in bb_tex if t.get("dC") is not None]),
        "dh_deg": _quantiles_summary([t["dh_deg"] for t in bb_tex if t.get("dh_deg") is not None], ndigits=3),
        "abs_dh_deg": _quantiles_summary([t["abs_dh_deg"] for t in bb_tex if t.get("abs_dh_deg") is not None], ndigits=3),
        "micro_grain_std": _quantiles_summary([t["micro_grain_std"] for t in bb_tex if t.get("micro_grain_std") is not None]),
        "specular_ratio": _quantiles_summary([t["specular_ratio"] for t in bb_tex if t.get("specular_ratio") is not None]),
        "max_specular_cluster_px": _quantiles_summary([t["max_specular_cluster_px"] for t in bb_tex], ndigits=2),
        "mean_face_dL": _quantiles_summary([t["mean_face_dL"] for t in bb_tex if t.get("mean_face_dL") is not None]),
        "uv_fill_pct": _quantiles_summary([t["uv_fill_pct"] for t in bb_tex if t.get("uv_fill_pct") is not None], ndigits=3),
        "unique_colors": _quantiles_summary([t["unique_colors"] for t in bb_tex], ndigits=2),
        "resolution_distribution": dict(bb_tex_res.most_common(16)),
    }

    # 3. 3D Geometry Priors (.bbmodel and mc_json_3d)
    def geom_block(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        n = len(items)
        zero_zf = sum(1 for m in items if int(m["geometry"]["coplanar_zfight_pairs"]) == 0)
        zero_ov = sum(1 for m in items if int(m["geometry"]["interpenetrating_pairs"]) == 0)
        uses_inf = sum(1 for m in items if int(m["geometry"]["inflate_stats"]["nonzero_count"]) > 0)
        nonzero_inf_vals: List[float] = []
        for m in items:
            nonzero_inf_vals.extend(float(v) for v in m["geometry"]["inflate_stats"]["distinct_inflates"])
        return {
            "sample_count": n,
            "visible_cube_count": _quantiles_summary([m["geometry"]["visible_cube_count"] for m in items], ndigits=2),
            "bone_count": _quantiles_summary([m["geometry"]["bone_count"] for m in items], ndigits=2),
            "max_bone_depth": _quantiles_summary([m["geometry"]["max_bone_depth"] for m in items], ndigits=2),
            "rotated_cube_ratio": _quantiles_summary([m["geometry"]["rotated_cube_ratio"] for m in items]),
            "interpenetrating_pairs": _quantiles_summary([m["geometry"]["interpenetrating_pairs"] for m in items], ndigits=2),
            "interpenetration_rate": _quantiles_summary([m["geometry"]["interpenetration_rate"] for m in items]),
            "max_penetration_voxels": _quantiles_summary([m["geometry"]["max_penetration_voxels"] for m in items], ndigits=4),
            "coplanar_zfight_pairs": _quantiles_summary([m["geometry"]["coplanar_zfight_pairs"] for m in items], ndigits=2),
            "inflate_nonzero_count": _quantiles_summary([m["geometry"]["inflate_stats"]["nonzero_count"] for m in items], ndigits=2),
            "nonzero_inflate_values": _quantiles_summary(nonzero_inf_vals, ndigits=4),
            "animation_count": _quantiles_summary([m["animations"]["animation_count"] for m in items], ndigits=2),
            "zero_zfight_rate": round(zero_zf / n, 4) if n else None,
            "zero_overlap_rate": round(zero_ov / n, 4) if n else None,
            "uses_inflate_rate": round(uses_inf / n, 4) if n else None,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sprites_2d": sprite_block(valid_sprites),
        "sprites_2d_clean_rpg": sprite_block(clean_rpg_sprites),
        "bbmodel_textures": bb_tex_priors,
        "bbmodel_geometry": geom_block(bb_models),
        "mc_json_3d_geometry": geom_block(mc_models),
    }


def analyze_corpus(
    corpus_root: Path,
    analysis_dir: Path,
    workers: int = 4,
) -> Dict[str, Any]:
    """Discover and analyze every pack, 3D model, and 2D sprite across corpus_root."""
    t0 = time.monotonic()
    corpus_root = Path(corpus_root).resolve()
    analysis_dir = Path(analysis_dir).resolve()
    analysis_dir.mkdir(parents=True, exist_ok=True)

    discovered = discover_packs(corpus_root)
    tasks: List[Dict[str, Any]] = [
        {
            "pack_id": p.pack_id,
            "name": p.name,
            "source_type": p.source_type,
            "root_path": p.root_path,
            "rel_path": p.rel_path,
            "ecosystems": p.ecosystems,
            "nested_zips": p.nested_zips,
            "corpus_root": str(corpus_root),
        }
        for p in discovered
    ]

    packs_out: List[Dict[str, Any]] = []
    models_out: List[Dict[str, Any]] = []
    sprites_out: List[Dict[str, Any]] = []
    total_parse_errors = 0

    eff_workers = max(1, min(int(workers), os.cpu_count() or 1, max(1, len(tasks))))
    if eff_workers <= 1 or len(tasks) <= 2:
        for task in tasks:
            res = _analyze_single_pack_worker(task)
            packs_out.append(res["pack"])
            models_out.extend(res["models"])
            sprites_out.extend(res["sprites"])
            total_parse_errors += int(res["parse_errors"])
    else:
        with ProcessPoolExecutor(max_workers=eff_workers) as pool:
            futures = {pool.submit(_analyze_single_pack_worker, task): task["pack_id"] for task in tasks}
            done_cnt = 0
            for fut in as_completed(futures):
                res = fut.result()
                packs_out.append(res["pack"])
                models_out.extend(res["models"])
                sprites_out.extend(res["sprites"])
                total_parse_errors += int(res["parse_errors"])
                done_cnt += 1
                if done_cnt % 25 == 0 or done_cnt == len(tasks):
                    print(
                        f"[analyze] processed {done_cnt}/{len(tasks)} packs "
                        f"({len(models_out)} models, {len(sprites_out)} 2D sprites, {time.monotonic() - t0:.1f}s)",
                        flush=True,
                    )

    # Deterministic sorting
    packs_out.sort(key=lambda p: p["pack_id"])
    models_out.sort(key=lambda m: (m["pack_id"], m["rel_path"]))
    sprites_out.sort(key=lambda s: (s["pack_id"], s["rel_path"]))

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    bb_cnt = sum(1 for m in models_out if m["format"] == "bbmodel")
    mc_cnt = sum(1 for m in models_out if m["format"] == "mc_json_3d")

    models_catalog = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "corpus_root": str(corpus_root),
        "total_models": len(models_out),
        "bbmodel_count": bb_cnt,
        "mc_json_3d_count": mc_cnt,
        "models": models_out,
    }
    packs_catalog = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "corpus_root": str(corpus_root),
        "total_packs": len(packs_out),
        "packs": packs_out,
    }
    sprites_catalog = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "corpus_root": str(corpus_root),
        "total_sprites_2d": len(sprites_out),
        "sprites": sprites_out,
    }
    priors = _build_corpus_priors(models_out, sprites_out)

    # Build high-level corpus_summary.json
    format_hist = Counter(m["format"] for m in models_out)
    cat_hist = Counter(m["category"] for m in models_out)
    eco_hist: Counter[str] = Counter()
    for p in packs_out:
        for e in p["ecosystems"]:
            eco_hist[e] += 1

    cleanest_models = sorted(
        (
            m
            for m in models_out
            if int(m["geometry"]["coplanar_zfight_pairs"]) == 0
            and int(m["geometry"]["interpenetrating_pairs"]) == 0
            and int(m["geometry"]["visible_cube_count"]) >= 4
        ),
        key=lambda m: (
            -int(m["geometry"]["visible_cube_count"]),
            -(float(m["textures"]["dL"]) if m["textures"].get("dL") is not None else 0.0),
            m["model_id"],
        ),
    )[:30]

    richest_packs = sorted(
        (
            p
            for p in packs_out
            if p["art_signature"]["median_dL"] is not None
            and p["art_signature"]["median_micro_grain_std"] is not None
        ),
        key=lambda p: (
            -(
                float(p["art_signature"]["median_dL"])
                + 2.5 * float(p["art_signature"]["median_micro_grain_std"])
                - 0.005 * float(p["art_signature"]["median_max_specular_cluster_px"] or 0.0)
            ),
            p["pack_id"],
        ),
    )[:30]

    summary = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "corpus_root": str(corpus_root),
        "elapsed_sec": round(time.monotonic() - t0, 2),
        "workers_used": eff_workers,
        "totals": {
            "packs": len(packs_out),
            "models_3d": len(models_out),
            "bbmodels": bb_cnt,
            "mc_json_3d": mc_cnt,
            "sprites_2d": len(sprites_out),
            "png_total": sum(int(p["asset_counts"]["png_total"]) for p in packs_out),
            "parse_errors": total_parse_errors,
        },
        "format_histogram": dict(format_hist.most_common()),
        "category_histogram": dict(cat_hist.most_common()),
        "ecosystem_histogram": dict(eco_hist.most_common()),
        "top_cleanest_models": [
            {
                "model_id": m["model_id"],
                "pack_id": m["pack_id"],
                "format": m["format"],
                "category": m["category"],
                "cubes": m["geometry"]["visible_cube_count"],
                "dL": m["textures"].get("dL"),
                "summary": m["summary"],
            }
            for m in cleanest_models
        ],
        "top_richest_shaded_packs": [
            {
                "pack_id": p["pack_id"],
                "name": p["name"],
                "ecosystems": p["ecosystems"],
                "median_dL": p["art_signature"]["median_dL"],
                "median_micro_grain_std": p["art_signature"]["median_micro_grain_std"],
                "median_abs_dh_deg": p["art_signature"]["median_abs_dh_deg"],
                "dominant_outline_style": p["art_signature"]["dominant_outline_style"],
                "summary": p["summary"],
            }
            for p in richest_packs
        ],
    }

    (analysis_dir / "models_catalog.json").write_text(
        json.dumps(models_catalog, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (analysis_dir / "packs_catalog.json").write_text(
        json.dumps(packs_catalog, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (analysis_dir / "sprites_catalog.json").write_text(
        json.dumps(sprites_catalog, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (analysis_dir / "corpus_priors.json").write_text(
        json.dumps(priors, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (analysis_dir / "corpus_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return summary


# ---------------------------------------------------------------------------
# 6. Representative Visual Contact Sheet Renderer (`render-samples`)
# ---------------------------------------------------------------------------


def _read_asset_bytes(
    corpus_root: Path,
    pack_rel: str,
    pack_source_type: str,
    rel_path: str,
    archive_path: Optional[str],
) -> Optional[bytes]:
    """Load raw asset bytes directly from folder or (nested) zip archive."""
    try:
        if archive_path:
            parts = archive_path.split("::")
            outer_zip = corpus_root / parts[0]
            with zipfile.ZipFile(outer_zip, "r") as zf:
                if len(parts) == 1:
                    return zf.read(rel_path)
                inner_bytes = zf.read(parts[1])
                with zipfile.ZipFile(io.BytesIO(inner_bytes), "r") as izf:
                    return izf.read(rel_path)
        if pack_source_type == "zip":
            with zipfile.ZipFile(corpus_root / pack_rel, "r") as zf:
                return zf.read(rel_path)
        base = corpus_root if pack_rel == "." else (corpus_root / pack_rel)
        return (base / rel_path).read_bytes()
    except Exception:
        return None


def _draw_checkerboard(w: int, h: int, cell: int = 8) -> Image.Image:
    ys = (np.arange(h) // cell)[:, None]
    xs = (np.arange(w) // cell)[None, :]
    dark = ((xs + ys) % 2) == 0
    arr = np.empty((h, w, 4), dtype=np.uint8)
    arr[dark] = (42, 44, 50, 255)
    arr[~dark] = (56, 59, 66, 255)
    return Image.fromarray(arr, mode="RGBA")


def _render_sprite_contact_sheet(
    pack_name: str,
    tiles: Sequence[Tuple[str, Image.Image, Mapping[str, Any]]],
    out_path: Path,
) -> None:
    if not tiles:
        return
    cols = 4 if len(tiles) <= 16 else 6
    rows = max(1, math.ceil(len(tiles) / cols))
    tile_img_size = 96
    cell_w = 124
    cell_h = 136
    pad = 12
    header_h = 36

    canvas_w = pad * 2 + cols * cell_w
    canvas_h = header_h + pad * 2 + rows * cell_h
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (244, 244, 246, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, canvas_w, header_h], fill=(255, 255, 255, 255))
    draw.line([(0, header_h - 1), (canvas_w, header_h - 1)], fill=(220, 222, 226, 255))
    draw.text((pad, 10), _ascii_clean(f"Pack: {pack_name} ({len(tiles)} sprites)", 88), fill=(17, 17, 17, 255))

    checker = _draw_checkerboard(tile_img_size, tile_img_size, cell=8)

    for idx, (label, img, m) in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * cell_w
        y0 = header_h + pad + r * cell_h
        draw.rectangle(
            [x0, y0, x0 + cell_w - 6, y0 + cell_h - 6],
            fill=(255, 255, 255, 255),
            outline=(216, 218, 224, 255),
        )
        rgba = img.convert("RGBA")
        iw, ih = rgba.size
        scale = min(tile_img_size / max(1, iw), tile_img_size / max(1, ih))
        nw = max(1, int(round(iw * scale)))
        nh = max(1, int(round(ih * scale)))
        up = rgba.resize((nw, nh), Image.Resampling.NEAREST)

        box_x = x0 + (cell_w - 6 - tile_img_size) // 2
        box_y = y0 + 6
        canvas.paste(checker, (box_x, box_y))
        canvas.alpha_composite(up, (box_x + (tile_img_size - nw) // 2, box_y + (tile_img_size - nh) // 2))

        cap1 = _ascii_clean(label, 18)
        cap2 = f"{iw}x{ih} dL={m.get('dL', 0):.2f}"
        draw.text((x0 + 6, box_y + tile_img_size + 4), cap1, fill=(24, 24, 24, 255))
        draw.text((x0 + 6, box_y + tile_img_size + 16), cap2, fill=(96, 96, 104, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)


def render_samples(
    corpus_root: Path,
    catalog_dir: Path,
    out_dir: Path,
    max_packs: int = 40,
    max_bbmodels: int = 32,
) -> Dict[str, Any]:
    """Render representative 2D sprite contact sheets and .bbmodel texture sheets for visual audit."""
    corpus_root = Path(corpus_root).resolve()
    catalog_dir = Path(catalog_dir).resolve()
    out_dir = Path(out_dir).resolve()
    sprites_out_dir = out_dir / "sprites"
    bb_out_dir = out_dir / "bbmodel_textures"
    sprites_out_dir.mkdir(parents=True, exist_ok=True)
    bb_out_dir.mkdir(parents=True, exist_ok=True)

    packs_data = json.loads((catalog_dir / "packs_catalog.json").read_text(encoding="utf-8"))
    models_data = json.loads((catalog_dir / "models_catalog.json").read_text(encoding="utf-8"))
    sprites_path = catalog_dir / "sprites_catalog.json"
    sprites_data = (
        json.loads(sprites_path.read_text(encoding="utf-8"))
        if sprites_path.exists()
        else {"sprites": []}
    )

    packs_by_id: Dict[str, Mapping[str, Any]] = {p["pack_id"]: p for p in packs_data.get("packs", [])}
    sprites_by_pack: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for sp in sprites_data.get("sprites", []):
        sprites_by_pack[sp["pack_id"]].append(sp)

    # Sort packs with 2D sprites by sprite count descending
    major_sprite_packs = sorted(
        (pid for pid, lst in sprites_by_pack.items() if lst),
        key=lambda pid: (-len(sprites_by_pack[pid]), pid),
    )[:max_packs]

    generated_sprite_sheets: List[str] = []
    for pid in major_sprite_packs:
        pinfo = packs_by_id.get(pid)
        if not pinfo:
            continue
        # Rank sprites by shading richness and grain to pick representative tiles
        ranked = sorted(
            sprites_by_pack[pid],
            key=lambda s: (
                -(float(s["metrics"].get("dL", 0.0)) + 2.0 * float(s["metrics"].get("micro_grain_std", 0.0))),
                s["rel_path"],
            ),
        )[:24]
        tiles: List[Tuple[str, Image.Image, Mapping[str, Any]]] = []
        for sp in ranked:
            raw = _read_asset_bytes(
                corpus_root=corpus_root,
                pack_rel=pinfo["rel_path"],
                pack_source_type=pinfo["source_type"],
                rel_path=sp["rel_path"],
                archive_path=sp.get("archive_path"),
            )
            if not raw:
                continue
            try:
                img = Image.open(io.BytesIO(raw))
                img.load()
                tiles.append((Path(sp["rel_path"]).stem, img, sp["metrics"]))
            except Exception:
                continue
        if tiles:
            sheet_path = sprites_out_dir / f"{_slugify(pid, 64)}_sheet.png"
            _render_sprite_contact_sheet(pinfo["name"], tiles, sheet_path)
            generated_sprite_sheets.append(str(sheet_path))

    # Render representative .bbmodel texture sheets (diverse across packs, cleanest + richest shaded)
    bb_candidates = [
        m
        for m in models_data.get("models", [])
        if m.get("format") == "bbmodel" and int(m.get("textures", {}).get("texture_count", 0)) > 0
    ]
    bb_candidates.sort(
        key=lambda m: (
            int(m["geometry"]["coplanar_zfight_pairs"]) > 0,
            -(float(m["textures"].get("dL") or 0.0) + 1.5 * float(m["textures"].get("micro_grain_std") or 0.0)),
            -int(m["geometry"]["visible_cube_count"]),
            m["model_id"],
        )
    )

    generated_bb_sheets: List[str] = []
    overview_tiles: List[Tuple[str, Image.Image, Mapping[str, Any]]] = []
    per_pack_cap: Counter[str] = Counter()

    for m in bb_candidates:
        if len(generated_bb_sheets) >= max_bbmodels:
            break
        pid = m["pack_id"]
        if per_pack_cap[pid] >= 3 and len(bb_candidates) > max_bbmodels:
            continue
        pinfo = packs_by_id.get(pid)
        if not pinfo:
            continue
        raw_bb = _read_asset_bytes(
            corpus_root=corpus_root,
            pack_rel=pinfo["rel_path"],
            pack_source_type=pinfo["source_type"],
            rel_path=m["rel_path"],
            archive_path=m.get("archive_path"),
        )
        if not raw_bb:
            continue
        try:
            bb_json = json.loads(raw_bb.decode("utf-8-sig", errors="replace"))
        except Exception:
            continue
        raw_textures = bb_json.get("textures")
        if not isinstance(raw_textures, list):
            continue
        tex_img: Optional[Image.Image] = None
        for t in raw_textures:
            if isinstance(t, Mapping):
                tb = _decode_bbmodel_texture_bytes(t)
                if tb:
                    try:
                        tex_img = Image.open(io.BytesIO(tb)).convert("RGBA")
                        break
                    except Exception:
                        continue
        if tex_img is None:
            continue

        # Render upscaled labeled texture card
        tw, th = tex_img.size
        target_dim = 256
        scale = max(1, min(target_dim // max(1, tw), target_dim // max(1, th)))
        rw, rh = min(512, tw * scale), min(512, th * scale)
        up = tex_img.resize((rw, rh), Image.Resampling.NEAREST)

        card_w = max(320, rw + 24)
        card_h = rh + 54
        card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
        draw = ImageDraw.Draw(card)
        checker = _draw_checkerboard(rw, rh, cell=8)
        card.paste(checker, (12, 42))
        card.alpha_composite(up, (12, 42))
        draw.text((12, 8), _ascii_clean(f"{m['pack_id']} / {m['name']} ({tw}x{th})", 56), fill=(17, 17, 17, 255))
        draw.text(
            (12, 24),
            _ascii_clean(
                f"cubes={m['geometry']['visible_cube_count']} zf={m['geometry']['coplanar_zfight_pairs']} "
                f"ov={m['geometry']['interpenetrating_pairs']} dL={m['textures'].get('dL')} "
                f"face_dL={m['textures'].get('mean_face_dL')}",
                64,
            ),
            fill=(85, 85, 92, 255),
        )

        out_file = bb_out_dir / f"{_slugify(m['model_id'], 72)}_tex.png"
        card.convert("RGB").save(out_file, format="PNG", optimize=True)
        generated_bb_sheets.append(str(out_file))
        overview_tiles.append((m["name"], tex_img, m["textures"]))
        per_pack_cap[pid] += 1

    overview_path: Optional[str] = None
    if overview_tiles:
        ov_file = bb_out_dir / "_bbmodel_overview_sheet.png"
        _render_sprite_contact_sheet("BBModel Representative Textures", overview_tiles[:24], ov_file)
        overview_path = str(ov_file)

    index = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sprite_sheets_count": len(generated_sprite_sheets),
        "sprite_sheets": generated_sprite_sheets,
        "bbmodel_texture_sheets_count": len(generated_bb_sheets),
        "bbmodel_texture_sheets": generated_bb_sheets,
        "bbmodel_overview_sheet": overview_path,
    }
    (out_dir / "samples_index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return index


# ---------------------------------------------------------------------------
# 7. CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_corpus.py",
        description="TarSlip-safe extractor and exhaustive 3D/2D Minecraft pack corpus analyzer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ext = sub.add_parser("extract-tar", help="Safely scan, manifest, and extract a tar archive.")
    p_ext.add_argument("tar_path", help="Path to source .tar/.tar.gz archive")
    p_ext.add_argument("--out", required=True, help="Output directory for safe extraction")
    p_ext.add_argument("--manifest", required=True, help="Output path for tar_manifest.json")
    p_ext.add_argument("--progress-interval", type=int, default=5000, help="Print progress every N files")
    p_ext.add_argument("--manifest-only", action="store_true", help="Scan and write manifest without extracting")

    p_ana = sub.add_parser("analyze", help="Analyze every pack, .bbmodel, 3D .json, and 2D .png sprite.")
    p_ana.add_argument("corpus_root", help="Root directory containing extracted packs and/or .zip archives")
    p_ana.add_argument("--out", required=True, help="Output directory for catalog and prior JSON files")
    p_ana.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)), help="Parallel worker count")

    p_ren = sub.add_parser("render-samples", help="Render representative 2D sprite and .bbmodel contact sheets.")
    p_ren.add_argument("corpus_root", help="Root directory containing corpus packs")
    p_ren.add_argument("--catalog", required=True, help="Analysis directory containing catalog JSON files")
    p_ren.add_argument("--out", required=True, help="Output directory for sample sheets")
    p_ren.add_argument("--max-packs", type=int, default=40, help="Maximum packs for sprite sheets")
    p_ren.add_argument("--max-bbmodels", type=int, default=32, help="Maximum bbmodel texture cards")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "extract-tar":
        manifest = extract_tar_safe(
            tar_path=Path(args.tar_path),
            out_dir=Path(args.out),
            manifest_path=Path(args.manifest),
            progress_interval=args.progress_interval,
            manifest_only=args.manifest_only,
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "total_members": manifest["total_members"],
                    "safe_members": manifest["safe_members"],
                    "blocked_members_count": manifest["blocked_members_count"],
                    "total_files": manifest["total_files"],
                    "nested_archives_count": manifest["nested_archives_count"],
                    "manifest": str(Path(args.manifest).resolve()),
                },
                indent=2,
                ensure_ascii=True,
            )
        )
        return 0

    if args.command == "analyze":
        summary = analyze_corpus(
            corpus_root=Path(args.corpus_root),
            analysis_dir=Path(args.out),
            workers=args.workers,
        )
        print(json.dumps({"ok": True, **summary["totals"], "elapsed_sec": summary["elapsed_sec"]}, indent=2))
        return 0

    if args.command == "render-samples":
        idx = render_samples(
            corpus_root=Path(args.corpus_root),
            catalog_dir=Path(args.catalog),
            out_dir=Path(args.out),
            max_packs=args.max_packs,
            max_bbmodels=args.max_bbmodels,
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "sprite_sheets_count": idx["sprite_sheets_count"],
                    "bbmodel_texture_sheets_count": idx["bbmodel_texture_sheets_count"],
                    "bbmodel_overview_sheet": idx["bbmodel_overview_sheet"],
                },
                indent=2,
                ensure_ascii=True,
            )
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())

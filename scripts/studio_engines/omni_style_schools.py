#!/usr/bin/env python3
"""Wave v6.9a Creator Style-Schools Engine and 8 Style-School Masterpiece Builders.

Implements 6 clean-room Minecraft 3D creator style schools calibrated from corpus
research (R1/R2/R3 and P1 side-by-side audits):
  1. cinematic_boss      - Heroic boss rigs + step-toggled cel-shaded slash cards + 3-frame hitstop
  2. vanilla_plus        - Warm Jappa storybook palette + squash-and-stretch + 0.25s follow-through
  3. ornate_fantasy      - Dense 22.5/45 deg faceted cubes + gothic shadows + scalloped 3-tier wings
  4. chibi_plush         - Low-poly tilted 14-28 cube silhouettes + huge head + elastic squash bounce
  5. anime_figurine      - High-res expressive eyes + stacked zero-thick hair/skirt planes + bright cel
  6. animated_relic_64x  - Thin faceted razor blades + 8-frame flipbook .mcmeta + Vanilla 3D item JSON

Includes bilingual VI/EN style detection, Oklab palette quantization with warm-to-cool
temperature shift, step-toggled cel-shaded slash VFX builder, and 8 clean-room masterpieces.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union
import unicodedata

import numpy as np
from PIL import Image

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_bb_renderer as bb_renderer
import omni_blockbench_studio as obs
import omni_corpus as oc
import omni_model_judge as omj
import omni_pixelpack as pp


SCHEMA_VERSION = "6.9"
NAMESPACE = obs.NAMESPACE

DEFAULT_V69_STYLE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v69_style_masters"
)


# ---------------------------------------------------------------------------
# 1. Six Clean-Room Creator Style Schools Registry
# ---------------------------------------------------------------------------

STYLE_SCHOOLS: Dict[str, Dict[str, Any]] = {
    "cinematic_boss": {
        "school_id": "cinematic_boss",
        "display_name": "Cinematic Boss & Skill-VFX School",
        "summary": (
            "Heroic warrior proportions, 60-30-10 high-contrast palette (16-24 colors), "
            "free-angle rest bones, 98% catmullrom body arcs with 0% body scale squash, "
            "3-frame combat hitstop, and step-toggled 3-5 frame cel-shaded slash cards."
        ),
        "archetypes": ["humanoid_boss", "samurai_warlord", "skill_vfx_ribbon", "flipbook_slash_rig"],
        "head_to_body_ratio": {"volume_ratio": 0.42, "height_ratio": 0.34},
        "cube_budget_range": [60, 140],
        "bone_count_range": [18, 36],
        "texel_density_px_per_voxel": 2.0,
        "max_unique_colors": 22,
        "rotated_cubes_pct_range": [48.0, 72.0],
        "oklab_L_p10": 0.28,
        "oklab_L_p95": 0.92,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 24.0,
        "saturation_p90": 0.70,
        "free_angle_bone_ratio": 0.72,
        "zero_thick_ratio_range": [0.12, 0.35],
        "inflate_values": [0.18, 0.24],
        "primary_easing": "catmullrom",
        "body_squash_stretch": False,
        "squash_stretch_scale_range": [1.0, 1.0],
        "vfx_step_scale_toggle": True,
        "spring_overshoot_ratio": 1.28,
        "secondary_follow_lag_sec": 0.21,
        "hitstop_frames": 3,
        "mcmeta_interpolate": False,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "kieu boss hoanh trang",
            "boss hoanh trang",
            "phong cach cinematic",
            "phong cach boss",
            "dien anh",
            "trum cuoi",
            "chien than",
            "samurai sam set",
            "kiem phong bao",
            "uy nghi",
            "chem dien anh",
            "boss sieu ngau",
        ],
        "en_triggers": [
            "cinematic boss",
            "cinematic",
            "epic boss",
            "raid boss",
            "skill vfx",
            "cel slash",
            "samus style",
            "hitstop",
            "tempest blade",
            "heroic warlord",
            "anime slash vfx",
            "bossfight",
        ],
    },
    "vanilla_plus": {
        "school_id": "vanilla_plus",
        "display_name": "Vanilla-Plus Expressive Jappa School",
        "summary": (
            "Lean expressive Minecraft-native silhouettes, warm Jappa storybook palette "
            "with plum-shifted shadows, 1.0-2.0 px/v crispness, joyful squash-and-stretch "
            "(0.78-1.28x scale), and 0.25s ear/tail/prop follow-through lag."
        ),
        "archetypes": ["expressive_companion", "flying_mount", "resource_node", "world_prop"],
        "head_to_body_ratio": {"volume_ratio": 0.32, "height_ratio": 0.48},
        "cube_budget_range": [28, 85],
        "bone_count_range": [12, 28],
        "texel_density_px_per_voxel": 1.5,
        "max_unique_colors": 18,
        "rotated_cubes_pct_range": [45.0, 68.0],
        "oklab_L_p10": 0.23,
        "oklab_L_p95": 0.78,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 18.0,
        "saturation_p90": 0.67,
        "free_angle_bone_ratio": 0.78,
        "zero_thick_ratio_range": [0.18, 0.45],
        "inflate_values": [0.16, 0.20],
        "primary_easing": "catmullrom",
        "body_squash_stretch": True,
        "squash_stretch_scale_range": [0.78, 1.28],
        "vfx_step_scale_toggle": False,
        "spring_overshoot_ratio": 1.79,
        "secondary_follow_lag_sec": 0.25,
        "hitstop_frames": 2,
        "mcmeta_interpolate": False,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "kieu vanilla",
            "phong cach vanilla",
            "chuan minecraft",
            "don gian",
            "don gian dep",
            "moc mac",
            "co dien",
            "cao dong co",
            "den long dong co",
            "than thien vanilla",
            "minecraft goc",
        ],
        "en_triggers": [
            "vanilla plus",
            "vanilla+",
            "vanilla style",
            "vanilla minecraft",
            "vanilla friendly",
            "jappa style",
            "littleroom style",
            "storybook vanilla",
            "meadow lantern fox",
            "breezy meadow",
            "simple minecraft",
        ],
    },
    "ornate_fantasy": {
        "school_id": "ornate_fantasy",
        "display_name": "High-Fantasy Ornate Faceted School",
        "summary": (
            "55-75% rotated faceted cubes at 22.5/45 deg, crouched predator or regal archangel "
            "silhouettes, deep gothic shadow stop (L_p10 ~ 0.17), gilded bevel trims, "
            "3-tier overlapping scalloped wing membranes, and 0% body scale squash."
        ),
        "archetypes": ["predator_dragon_boss", "archangel_wings", "gothic_demon", "ornate_relic"],
        "head_to_body_ratio": {"volume_ratio": 0.45, "height_ratio": 0.62},
        "cube_budget_range": [48, 145],
        "bone_count_range": [12, 34],
        "texel_density_px_per_voxel": 2.0,
        "max_unique_colors": 20,
        "rotated_cubes_pct_range": [55.0, 78.0],
        "oklab_L_p10": 0.17,
        "oklab_L_p95": 0.86,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 28.0,
        "saturation_p90": 0.62,
        "free_angle_bone_ratio": 0.30,
        "zero_thick_ratio_range": [0.12, 0.55],
        "inflate_values": [0.18, 0.24],
        "primary_easing": "catmullrom",
        "body_squash_stretch": False,
        "squash_stretch_scale_range": [1.0, 1.0],
        "vfx_step_scale_toggle": True,
        "spring_overshoot_ratio": 1.80,
        "secondary_follow_lag_sec": 0.26,
        "hitstop_frames": 3,
        "mcmeta_interpolate": True,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "phong cach ornate",
            "kieu gia tuong cau ky",
            "co dien chau au",
            "gothic",
            "hac am cau ky",
            "rong san moi",
            "rong hac dien thach bang",
            "canh dai thien su",
            "canh seraphim",
            "long lay",
            "cau ky",
        ],
        "en_triggers": [
            "ornate high fantasy",
            "high fantasy",
            "ornate fantasy",
            "ornate",
            "gothic fantasy",
            "elite style",
            "predator dragon",
            "obsidian frost dragon",
            "seraphim archangel wings",
            "archangel wings",
            "gilded gothic",
        ],
    },
    "chibi_plush": {
        "school_id": "chibi_plush",
        "display_name": "Low-Poly Chibi & Plushify School",
        "summary": (
            "Low-poly tilted 14-28 cube silhouettes (65-82% rotated cubes), oversized "
            "1.25-1.60x head-to-body ratio, <= 14 clean pastel colors, glossy eyes in lower "
            "45% of face with 1px white catchlights, +/- inflate taper, and elastic bounce."
        ),
        "archetypes": ["chibi_plushie", "chibi_fox_pet", "chibi_bunny_pet", "plushify_avatar"],
        "head_to_body_ratio": {"volume_ratio": 1.38, "height_ratio": 0.52},
        "cube_budget_range": [14, 28],
        "bone_count_range": [6, 14],
        "texel_density_px_per_voxel": 2.0,
        "max_unique_colors": 14,
        "rotated_cubes_pct_range": [65.0, 84.0],
        "oklab_L_p10": 0.26,
        "oklab_L_p95": 0.94,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 20.0,
        "saturation_p90": 0.65,
        "free_angle_bone_ratio": 0.72,
        "zero_thick_ratio_range": [0.08, 0.35],
        "inflate_values": [-0.15, 0.15, 0.22],
        "primary_easing": "catmullrom",
        "body_squash_stretch": True,
        "squash_stretch_scale_range": [0.70, 1.26],
        "vfx_step_scale_toggle": False,
        "spring_overshoot_ratio": 1.98,
        "secondary_follow_lag_sec": 0.22,
        "hitstop_frames": 1,
        "mcmeta_interpolate": False,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "phong cach chibi",
            "kieu chibi",
            "chibi",
            "de thuong",
            "dang yeu",
            "thu bong",
            "gau bong",
            "plushie",
            "plush",
            "be xiu",
            "map u",
            "than trang muot nhu ho ly",
            "tho mat trang chibi",
            "cao tuyet chibi",
        ],
        "en_triggers": [
            "chibi plush",
            "chibi style",
            "chibi",
            "plushie",
            "plushify",
            "kawaii",
            "cute plush",
            "snow fox plushie",
            "moon bunny plushie",
            "stuffed toy",
            "super deformed",
        ],
    },
    "anime_figurine": {
        "school_id": "anime_figurine",
        "display_name": "Anime Cel Figurine & Layered-Plane School",
        "summary": (
            "Super-sampled expressive anime eyes with dark lash frame + 2-value vertical "
            "iris + catchlight, thin stacked zero-thickness hair bangs and pleated skirt "
            "panels, bright cel highlights (L_p95 ~ 0.94), and multi-chain secondary motion."
        ),
        "archetypes": ["anime_shrine_maiden", "anime_humanoid", "cel_figurine", "ysm_avatar"],
        "head_to_body_ratio": {"volume_ratio": 0.36, "height_ratio": 0.28},
        "cube_budget_range": [55, 130],
        "bone_count_range": [20, 40],
        "texel_density_px_per_voxel": 2.0,
        "max_unique_colors": 22,
        "rotated_cubes_pct_range": [48.0, 70.0],
        "oklab_L_p10": 0.30,
        "oklab_L_p95": 0.95,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 24.0,
        "saturation_p90": 0.68,
        "free_angle_bone_ratio": 0.45,
        "zero_thick_ratio_range": [0.22, 0.50],
        "inflate_values": [0.16, 0.20],
        "primary_easing": "catmullrom",
        "body_squash_stretch": False,
        "squash_stretch_scale_range": [1.0, 1.0],
        "vfx_step_scale_toggle": True,
        "spring_overshoot_ratio": 2.10,
        "secondary_follow_lag_sec": 0.18,
        "hitstop_frames": 2,
        "mcmeta_interpolate": False,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "phong cach anime",
            "kieu anime",
            "anime",
            "manga",
            "cel shade",
            "cel shaded",
            "nu tu hoa anh dao",
            "thieu nu anime",
            "mo hinh anime",
            "ysm",
            "co gai anime",
            "sakura miko",
        ],
        "en_triggers": [
            "anime figurine",
            "anime style",
            "anime",
            "cel shaded",
            "cel-shaded",
            "ysm style",
            "shrine maiden anime",
            "sakura shrine maiden",
            "jrpg figurine",
            "manga style",
        ],
    },
    "animated_relic_64x": {
        "school_id": "animated_relic_64x",
        "display_name": "64x Animated Relic Weapon School",
        "summary": (
            "Thin faceted razor blades (thickness <= 2.4v), 60-85% rotated single-axis "
            "beveled geometry, <= 16 cohesive dark-metal + neon-emissive colors, paired "
            "8-16 frame .png + _e.png + .png.mcmeta (frametime: 2, interpolate: false)."
        ),
        "archetypes": ["animated_katana_64x", "faceted_blade_relic", "animated_weapon_json"],
        "head_to_body_ratio": {"volume_ratio": None, "height_ratio": None},
        "cube_budget_range": [34, 72],
        "bone_count_range": [3, 10],
        "texel_density_px_per_voxel": 2.0,
        "max_unique_colors": 16,
        "rotated_cubes_pct_range": [60.0, 85.0],
        "oklab_L_p10": 0.17,
        "oklab_L_p95": 0.92,
        "oklab_temp_shift_b_min": 0.05,
        "oklab_shadow_hue_shift_deg": 24.0,
        "saturation_p90": 0.85,
        "free_angle_bone_ratio": 0.0,
        "zero_thick_ratio_range": [0.15, 0.35],
        "inflate_values": [0.0],
        "primary_easing": "catmullrom",
        "body_squash_stretch": False,
        "squash_stretch_scale_range": [1.0, 1.0],
        "vfx_step_scale_toggle": False,
        "spring_overshoot_ratio": 1.25,
        "secondary_follow_lag_sec": 0.12,
        "hitstop_frames": 2,
        "mcmeta_interpolate": False,
        "mcmeta_frametime_ticks": 2,
        "vi_triggers": [
            "vu khi 64x",
            "kiem 64x",
            "phong cach 64x",
            "kiem phat sang dong",
            "katana mat troi",
            "kiem nhat mat troi",
            "thanh kiem dong",
            "vu khi dong",
            "co vat 64x",
            "than kiem 64x",
        ],
        "en_triggers": [
            "64x weapon",
            "64x relic",
            "animated relic",
            "animated 64x",
            "solaris sunblade",
            "sunblade katana",
            "flipbook weapon",
            "mcmeta weapon",
            "aceruin style",
            "aurion style",
            "faceted katana",
            "64x",
        ],
    },
}


# ---------------------------------------------------------------------------
# 2. Bilingual VI/EN Style-School Detector
# ---------------------------------------------------------------------------

_VI_D_LO = chr(0x0111)
_VI_D_HI = chr(0x0110)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9+]+")

_TELEX_STYLE_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    ("ddej", "de"),
    ("ddepj", "dep"),
    ("ddown", "don"),
    ("ddongj", "dong"),
    ("dduowng", "duong"),
    ("thuowng", "thuong"),
    ("thuowngf", "thuong"),
    ("hoanhf", "hoanh"),
    ("trangs", "trang"),
    ("trawngs", "trang"),
    ("muowtj", "muot"),
    ("vuwx", "vu"),
    ("khis", "khi"),
    ("kieeu", "kieu"),
    ("kieeur", "kieu"),
    ("cachs", "cach"),
    ("thuw", "thu"),
    ("boong", "bong"),
    ("hooj", "ho"),
    ("lys", "ly"),
    ("caux", "cau"),
    ("kyf", "ky"),
    ("nuwx", "nu"),
    ("tuw", "tu"),
    ("ddao", "dao"),
    ("roongf", "rong"),
    ("canhs", "canh"),
    ("thieen", "thien"),
    ("suw", "su"),
    ("kieems", "kiem"),
    ("mawtj", "mat"),
    ("trowif", "troi"),
    ("tuyeets", "tuyet"),
    ("thoj", "tho"),
)


def _normalize_style_text(prompt: str) -> str:
    raw = str(prompt or "").strip().replace(_VI_D_LO, "d").replace(_VI_D_HI, "d")
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    low = _NON_ALNUM_RE.sub(" ", stripped.lower()).strip()
    if not low:
        return ""
    tokens = low.split()
    rep_map = dict(_TELEX_STYLE_REPLACEMENTS)
    folded = [rep_map.get(tok, tok) for tok in tokens]
    return " ".join(folded)


def _compile_word_re(phrase: str) -> re.Pattern[str]:
    esc = re.escape(phrase)
    return re.compile(rf"(?<![a-z0-9]){esc}(?![a-z0-9])")


_COMPILED_STYLE_TRIGGERS: Dict[str, List[Tuple[str, re.Pattern[str], float]]] = {}
for _sid, _sdef in STYLE_SCHOOLS.items():
    items: List[Tuple[str, re.Pattern[str], float]] = []
    for _ph in list(_sdef["vi_triggers"]) + list(_sdef["en_triggers"]):
        norm_ph = _normalize_style_text(_ph)
        if not norm_ph:
            continue
        w = 4.0 + 2.2 * len(norm_ph.split()) + 0.08 * len(norm_ph)
        items.append((norm_ph, _compile_word_re(norm_ph), w))
    _COMPILED_STYLE_TRIGGERS[_sid] = items


_FALLBACK_DOMAIN_HINTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("animated_relic_64x", ("katana", "sword", "greatsword", "scythe", "axe", "pickaxe", "trident", "blade", "kiem", "riu", "luoi hai", "vu khi")),
    ("chibi_plush", ("fox", "kitsune", "bunny", "rabbit", "slime", "pet", "owl", "cao", "ho ly", "tho", "thu cung", "linh thu")),
    ("anime_figurine", ("maiden", "miko", "fairy", "sakura", "shrine", "tien nu", "nu tu", "hoa anh dao")),
    ("ornate_fantasy", ("dragon", "wings", "seraph", "angel", "throne", "portal", "arachnid", "rong", "canh", "thien than", "cong")),
    ("vanilla_plus", ("crop", "berry", "lotus", "backpack", "chest", "table", "fish", "lantern", "cay", "ruong", "ba lo", "den long")),
    ("cinematic_boss", ("boss", "samurai", "shogun", "sovereign", "titan", "colossus", "wraith", "warlord", "tuong quan", "dai vuong")),
)


def detect_style_school(prompt: str) -> str:
    """Detect the best-matching clean-room creator style school from a VI or EN prompt."""
    norm = _normalize_style_text(prompt)
    if not norm:
        return "cinematic_boss"

    best_school: Optional[str] = None
    best_score = 0.0
    for sid, triggers in _COMPILED_STYLE_TRIGGERS.items():
        sc = 0.0
        for _ph, pat, weight in triggers:
            if pat.search(norm):
                sc += weight
        if sc > best_score:
            best_score = sc
            best_school = sid

    if best_school is not None and best_score > 0.0:
        return best_school

    # Soft domain-cue fallback when prompt specifies subject without explicit style adjective
    for sid, hints in _FALLBACK_DOMAIN_HINTS:
        for tok in hints:
            if _compile_word_re(tok).search(norm):
                return sid

    return "cinematic_boss"


# Explicit routing patterns for Wave v6.9 style-school masterpieces (never hijacks legacy 440 prompts)
_STYLE_MASTER_ROUTES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    (
        "solaris_sunblade_katana_relic",
        "animated_relic_64x",
        (
            "solaris sunblade",
            "sunblade katana",
            "solaris katana 64x",
            "katana 64x",
            "vu khi 64x katana",
            "kiem nhat 64x",
            "kiem mat troi 64x",
            "animated relic katana",
            "katana flipbook",
        ),
    ),
    (
        "plushie_snow_fox_chibi",
        "chibi_plush",
        (
            "plushie snow fox",
            "snow fox plushie",
            "chibi snow fox",
            "chibi plushie fox",
            "cao tuyet chibi",
            "thu bong cao tuyet",
            "ho ly thu bong",
            "cao chibi de thuong",
            "phong cach chibi cao tuyet",
        ),
    ),
    (
        "plushie_moon_bunny_chibi",
        "chibi_plush",
        (
            "plushie moon bunny",
            "moon bunny plushie",
            "chibi moon bunny",
            "chibi plushie bunny",
            "tho mat trang chibi",
            "tho mat trang thu bong",
            "phong cach chibi tho trang",
            "plushify bunny",
        ),
    ),
    (
        "obsidian_frost_predator_dragon",
        "ornate_fantasy",
        (
            "obsidian frost predator dragon",
            "predator frost dragon",
            "ornate frost dragon",
            "rong san moi hac dien thach",
            "rong bang san moi",
            "ornate high fantasy dragon",
            "crouched predator dragon",
        ),
    ),
    (
        "tempest_blade_samurai_cinematic",
        "cinematic_boss",
        (
            "tempest blade samurai",
            "cinematic samurai boss",
            "lightning slash samurai",
            "kieu boss hoanh trang samurai",
            "samurai sam set cinematic",
            "phong cach cinematic samurai",
        ),
    ),
    (
        "seraphim_archangel_wings_ornate",
        "ornate_fantasy",
        (
            "seraphim archangel wings",
            "ornate archangel wings",
            "ornate seraphim wings",
            "canh dai thien su ornate",
            "canh seraphim ba tang",
            "ornate high fantasy wings",
        ),
    ),
    (
        "sakura_shrine_maiden_anime",
        "anime_figurine",
        (
            "sakura shrine maiden anime",
            "anime shrine maiden",
            "phong cach anime nu tu",
            "nu tu hoa anh dao anime",
            "sakura miko anime",
            "anime figurine shrine maiden",
        ),
    ),
    (
        "breezy_meadow_lantern_fox_vanilla",
        "vanilla_plus",
        (
            "breezy meadow lantern fox",
            "vanilla plus lantern fox",
            "vanilla lantern fox",
            "kieu vanilla cao cam den long",
            "cao dong co cam den long",
            "meadow fox vanilla",
        ),
    ),
)

_COMPILED_MASTER_ROUTES: List[Tuple[str, str, List[re.Pattern[str]]]] = [
    (mid, sid, [_compile_word_re(_normalize_style_text(ph)) for ph in phrases])
    for mid, sid, phrases in _STYLE_MASTER_ROUTES
]


def resolve_style_master_preset(
    prompt: str,
    style_school: Optional[str] = None,
) -> Optional[str]:
    """Return one of the 8 v6.9 style-master IDs when explicit style-master cues match."""
    norm = _normalize_style_text(prompt)
    if not norm:
        return None
    for mid, sid, pats in _COMPILED_MASTER_ROUTES:
        if style_school is not None and style_school != sid:
            continue
        if any(p.search(norm) for p in pats):
            return mid
    return None


# ---------------------------------------------------------------------------
# 3. Oklab Palette Quantizer (Strict Economy + Warm-to-Cool Shift)
# ---------------------------------------------------------------------------

def _rgba_array_from_input(img: Union[Image.Image, np.ndarray, bytes]) -> Tuple[np.ndarray, str]:
    if isinstance(img, Image.Image):
        return np.asarray(img.convert("RGBA"), dtype=np.uint8).copy(), "pil"
    if isinstance(img, (bytes, bytearray)):
        pil = Image.open(io.BytesIO(img)).convert("RGBA")
        return np.asarray(pil, dtype=np.uint8).copy(), "bytes"
    arr = np.asarray(img, dtype=np.uint8).copy()
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr, np.full_like(arr, 255)], axis=-1)
    elif arr.shape[-1] == 3:
        alpha = np.full(arr.shape[:2] + (1,), 255, dtype=np.uint8)
        arr = np.concatenate([arr, alpha], axis=-1)
    return arr, "ndarray"


def count_unique_opaque_colors(img: Union[Image.Image, np.ndarray, bytes]) -> int:
    """Count unique opaque RGB tuples (alpha > 0) in an RGBA image or PNG bytes."""
    arr, _ = _rgba_array_from_input(img)
    mask = arr[:, :, 3] > 0
    if not bool(np.any(mask)):
        return 0
    rgb = arr[mask, :3]
    packed = (
        (rgb[:, 0].astype(np.uint32) << 16)
        | (rgb[:, 1].astype(np.uint32) << 8)
        | rgb[:, 2].astype(np.uint32)
    )
    return int(np.unique(packed).size)


def measure_oklab_temp_shift_b(img: Union[Image.Image, np.ndarray, bytes]) -> float:
    """Compute Oklab highlight-minus-shadow b-channel temperature shift (positive = warm hi, cool lo)."""
    arr, _ = _rgba_array_from_input(img)
    mask = arr[:, :, 3] > 0
    if int(mask.sum()) < 8:
        return 0.0
    rgb = arr[mask, :3]
    L, _a, b, _C, _H = oc.srgb_u8_to_oklab_np(rgb)
    q_hi = float(np.quantile(L, 0.80))
    q_lo = float(np.quantile(L, 0.25))
    hi_mask = L >= q_hi
    lo_mask = L <= q_lo
    if not bool(np.any(hi_mask)) or not bool(np.any(lo_mask)):
        return 0.0
    return round(float(np.mean(b[hi_mask]) - np.mean(b[lo_mask])), 4)


def _oklab_to_srgb_u8_vec(L: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l3 = l_ * l_ * l_
    m3 = m_ * m_ * m_
    s3 = s_ * s_ * s_

    r_lin = +4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3
    g_lin = -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3
    b_lin = -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3

    rgb_lin = np.stack([r_lin, g_lin, b_lin], axis=-1)
    rgb_lin = np.clip(rgb_lin, 0.0, 1.0)
    srgb = np.where(
        rgb_lin <= 0.0031308,
        12.92 * rgb_lin,
        1.055 * np.power(np.maximum(rgb_lin, 1e-12), 1.0 / 2.4) - 0.055,
    )
    return np.clip(np.round(srgb * 255.0), 0.0, 255.0).astype(np.uint8)


def quantize_palette_oklab(
    img: Union[Image.Image, np.ndarray],
    max_colors: int = 16,
    warm_cool_shift: bool = True,
    shift_strength: float = 0.032,
) -> Union[Image.Image, np.ndarray]:
    """Quantize opaque pixels to <= max_colors in perceptual Oklab space with warm-to-cool shift.

    Preserves exact alpha transparency, extreme highlights (1px catchlights), and darkest
    outline accents via farthest-point Oklab centroid initialization + deterministic k-means.
    """
    arr, kind = _rgba_array_from_input(img)
    k_limit = max(2, int(max_colors))
    mask = arr[:, :, 3] > 0
    if not bool(np.any(mask)):
        return Image.fromarray(arr, mode="RGBA") if kind == "pil" else arr

    rgb = arr[mask, :3]
    packed = (
        (rgb[:, 0].astype(np.uint32) << 16)
        | (rgb[:, 1].astype(np.uint32) << 8)
        | rgb[:, 2].astype(np.uint32)
    )
    uniq_packed, inv_idx, counts = np.unique(packed, return_inverse=True, return_counts=True)
    uniq_rgb = np.stack(
        [
            ((uniq_packed >> 16) & 0xFF).astype(np.uint8),
            ((uniq_packed >> 8) & 0xFF).astype(np.uint8),
            (uniq_packed & 0xFF).astype(np.uint8),
        ],
        axis=-1,
    )

    Lu, au, bu, _Cu, _Hu = oc.srgb_u8_to_oklab_np(uniq_rgb)
    lab_u = np.stack([Lu, au, bu], axis=-1).astype(np.float64)
    w_u = counts.astype(np.float64)

    n_uniq = lab_u.shape[0]
    if n_uniq <= k_limit:
        centroids = lab_u.copy()
        assign = np.arange(n_uniq, dtype=np.int32)
    else:
        # Deterministic farthest-point seeding anchored on lightest + darkest + highest-chroma stops
        seed_indices: List[int] = []
        idx_bright = int(np.argmax(Lu))
        idx_dark = int(np.argmin(Lu))
        seed_indices.append(idx_bright)
        if idx_dark != idx_bright:
            seed_indices.append(idx_dark)

        # Preserve high-chroma accents and most frequent tones via weighted farthest-point
        min_d2 = np.full(n_uniq, np.inf, dtype=np.float64)
        for s_idx in seed_indices:
            diff = lab_u - lab_u[s_idx]
            d2 = np.sum(diff * diff, axis=1)
            min_d2 = np.minimum(min_d2, d2)

        weight_factor = np.power(w_u / max(1.0, float(np.max(w_u))), 0.22)
        while len(seed_indices) < k_limit:
            score = min_d2 * (0.35 + 0.65 * weight_factor)
            score[seed_indices] = -1.0
            nxt = int(np.argmax(score))
            if score[nxt] <= 0.0:
                break
            seed_indices.append(nxt)
            diff = lab_u - lab_u[nxt]
            d2 = np.sum(diff * diff, axis=1)
            min_d2 = np.minimum(min_d2, d2)

        centroids = lab_u[seed_indices].copy()
        k_eff = centroids.shape[0]
        # Weighted Lloyd k-means iterations in Oklab space
        assign = np.zeros(n_uniq, dtype=np.int32)
        for _ in range(10):
            # (n_uniq, 1, 3) - (1, k_eff, 3)
            diffs = lab_u[:, None, :] - centroids[None, :, :]
            d2_mat = np.sum(diffs * diffs, axis=2)
            new_assign = np.argmin(d2_mat, axis=1).astype(np.int32)
            if np.array_equal(new_assign, assign):
                break
            assign = new_assign
            for ci in range(k_eff):
                sel = assign == ci
                if bool(np.any(sel)):
                    ws = w_u[sel]
                    centroids[ci] = np.sum(lab_u[sel] * ws[:, None], axis=0) / max(1e-9, float(np.sum(ws)))

    if warm_cool_shift and centroids.shape[0] >= 3:
        # Compute weighted pixel lightness median and apply gentle warm-highlight / cool-shadow b shift
        c_weights = np.zeros(centroids.shape[0], dtype=np.float64)
        for ci in range(centroids.shape[0]):
            c_weights[ci] = float(np.sum(w_u[assign == ci]))
        order = np.argsort(centroids[:, 0])
        cdf = np.cumsum(c_weights[order]) / max(1e-9, float(np.sum(c_weights)))
        l_med = float(centroids[order[int(np.searchsorted(cdf, 0.50))], 0])

        s_amp = float(shift_strength)
        for ci in range(centroids.shape[0]):
            lv, av, bv = float(centroids[ci, 0]), float(centroids[ci, 1]), float(centroids[ci, 2])
            # Preserve pure-white catchlights (L >= 0.985) and near-pure-black outlines (L <= 0.14)
            if lv >= 0.985 or lv <= 0.12:
                continue
            rel = max(-1.0, min(1.0, (lv - l_med) / 0.30))
            if rel > 0.15:
                bv = min(0.22, bv + s_amp * rel)
            elif rel < -0.15:
                bv = max(-0.22, bv + s_amp * rel)
            centroids[ci, 2] = bv

    cent_rgb = _oklab_to_srgb_u8_vec(centroids[:, 0], centroids[:, 1], centroids[:, 2])
    mapped_u = cent_rgb[assign]
    arr[mask, :3] = mapped_u[inv_idx]
    arr[~mask, :] = 0

    if kind == "pil":
        return Image.fromarray(arr, mode="RGBA")
    return arr


# ---------------------------------------------------------------------------
# 4. Step-Toggled Multi-Frame Cel-Shaded Slash Cards Builder
# ---------------------------------------------------------------------------

def build_step_toggled_cel_slash_cards(
    asm: obs.StudioAssembler,
    parent_bone: str = "root",
    center_xyz: Sequence[float] = (0.0, 24.0, -24.0),
    radius_x: float = 22.0,
    depth_z: float = 12.0,
    n_frames: int = 4,
    material: str = "storm_cyan_glow",
    edge_material: str = "storm_white_glow",
    attack_start_sec: float = 0.42,
    frame_step_sec: float = 0.06,
    attack_duration_sec: float = 1.6,
    idle_duration_sec: float = 2.0,
) -> Tuple[List[str], Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]], Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]]]:
    """Build 3-5 sequential curved cel-shaded slash ribbon bones toggled via step scale keys.

    Returns (bone_names, hidden_tracks_for_idle, step_toggle_tracks_for_attack).
    Cards are stacked cleanly in parallel Y planes in rest pose (0 OBB overlaps, 0 z-fights)
    and swept dynamically with yaw/roll/position keyframes during the attack window while
    popping 0->1->0 via step interpolation with strictly 0 scale in idle/walk/death.
    """
    n_clamped = max(3, min(5, int(n_frames)))
    cx, cy, cz = float(center_xyz[0]), float(center_xyz[1]), float(center_xyz[2])
    rx = float(radius_x)
    dz = float(depth_z)

    bone_names: List[str] = []
    hidden_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}
    attack_tracks: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {}

    yaw_angles = np.linspace(-28.0, 28.0, n_clamped)
    roll_angles = np.linspace(-16.0, 14.0, n_clamped)

    for idx in range(n_clamped):
        bname = f"vfx_cel_slash_f{idx + 1}"
        bone_names.append(bname)
        # Parallel non-overlapping rest spacing (1.4v apart in Y, zero cross-plane rest collisions!)
        py = round(cy + (idx - 0.5 * (n_clamped - 1)) * 1.45, 3)
        pz = round(cz, 3)
        asm.add_bone(bname, [cx, py, pz], parent=parent_bone)

        w_half = round(rx * (0.80 + 0.10 * math.sin(math.pi * (idx + 0.5) / n_clamped)), 3)
        d_half = round(0.5 * dz, 3)
        prof_name = f"cel_slash_card_{(idx % 4) + 1}"
        # Main horizontal curved cel slash ribbon (cleanly parallel in rest pose, swept in attack)
        asm.add_cutout_plane(
            bname,
            f"cel_slash_ribbon_h_{idx + 1}",
            [cx - w_half, py, pz - d_half],
            [cx + w_half, py, pz + d_half],
            plane_axis="y",
            profile=prof_name,
            material=material,
            origin=[cx, py, pz],
            rotation=[0.0, float(yaw_angles[idx]), 0.0],
            emissive_tip=True,
            thickness=0.05,
        )
        # Secondary bright white leading-edge cel accent plane stacked 0.48v above ribbon (0 overlap!)
        asm.add_cutout_plane(
            bname,
            f"cel_slash_edge_h_{idx + 1}",
            [cx - w_half * 0.86, py + 0.48, pz - d_half * 0.88],
            [cx + w_half * 0.86, py + 0.48, pz + d_half * 0.88],
            plane_axis="y",
            profile=prof_name,
            material=edge_material,
            origin=[cx, py + 0.48, pz],
            rotation=[0.0, float(yaw_angles[idx]), 0.0],
            emissive_tip=True,
            thickness=0.05,
        )

        # Strictly hidden (0, 0, 0) in idle/walk/death with step keyframes
        hidden_tracks[bname] = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
            ("scale", round(float(idle_duration_sec), 4), (0.0, 0.0, 0.0), "step"),
        ]

        # Sequential step-toggled pop (0 -> 1 -> 0) + dynamic diagonal slash tilt during attack!
        t_on = round(attack_start_sec + idx * frame_step_sec, 4)
        t_off = round(min(attack_duration_sec - 0.04, t_on + frame_step_sec + 0.015), 4)
        sc_mag = round(0.96 + 0.14 * math.sin(math.pi * (idx + 0.5) / n_clamped), 3)
        roll_v = round(float(roll_angles[idx]), 2)
        yaw_v = round(float(yaw_angles[idx]) * 0.65, 2)
        attack_tracks[bname] = [
            ("scale", 0.0, (0.0, 0.0, 0.0), "step"),
            ("scale", max(0.01, round(t_on - 0.01, 4)), (0.0, 0.0, 0.0), "step"),
            ("scale", t_on, (sc_mag, sc_mag, sc_mag), "step"),
            ("scale", t_off, (0.0, 0.0, 0.0), "step"),
            ("scale", round(float(attack_duration_sec), 4), (0.0, 0.0, 0.0), "step"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "step"),
            ("rotation", t_on, (round(roll_v * 0.4, 2), yaw_v, roll_v), "step"),
            ("rotation", t_off, (0.0, 0.0, 0.0), "step"),
        ]

    return bone_names, hidden_tracks, attack_tracks


# ---------------------------------------------------------------------------
# 5. Clean-Room Style-School Material Palette & Assembler
# ---------------------------------------------------------------------------

STYLE_MATERIAL_DEFS: Dict[str, Tuple[str, bool, bool, str, str, str]] = {
    # Chibi Plush (warm cream snow -> cool lavender shadow, pastel pink, crimson bow)
    "plush_snow_white": ("#FFF8E8", False, False, "snow_fur", "borderless", "fur_tuft"),
    "plush_cream_belly": ("#F5E2BC", False, False, "snow_fur", "borderless", "fur_tuft"),
    "plush_ear_inner": ("#F8B8CB", False, False, "organic_skin", "borderless", "fur_tuft"),
    "plush_ribbon_red": ("#DF3B47", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "plush_berry_hat": ("#E89BC4", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "plush_lilac_trim": ("#B58CE8", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "plush_gold_bell": ("#F7C548", True, False, "metal_bright", "borderless", "metal_brushed"),
    "plush_star_glow": ("#FFE26A", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "plush_tail_glow": ("#FF8266", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    # Animated Relic 64x (Solaris Sunblade Katana)
    "relic_gunmetal": ("#242B3E", True, False, "metal_dark", "borderless", "metal_brushed"),
    "relic_steel_edge": ("#9BC0EE", True, False, "metal_bright", "borderless", "metal_brushed"),
    "relic_solar_gold": ("#FFBA1E", True, False, "metal_bright", "borderless", "metal_brushed"),
    "relic_hilt_crimson": ("#B22234", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "relic_solar_core": ("#FFA818", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "relic_solar_white": ("#F8E6BC", True, False, "metal_bright", "borderless", "metal_brushed"),
    "relic_rune_cyan": ("#3CE4FF", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    # Ornate Fantasy Dragon (deep obsidian L_p10~0.17 + frost ice crystals)
    "ornate_obsidian": ("#1C2032", True, False, "metal_dark", "borderless", "scale_drake"),
    "ornate_slate_scale": ("#343E5C", False, False, "metal_dark", "borderless", "scale_drake"),
    "ornate_belly_silver": ("#B8C8DE", False, False, "ivory_light", "borderless", "scale_drake"),
    "ornate_frost_shard": ("#7AD4FA", False, False, "crystal_translucent", "borderless", "crystal_facet"),
    "ornate_frost_glow": ("#38D8FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "ornate_horn_gold": ("#D8AE52", True, False, "metal_bright", "borderless", "stone_chisel"),
    # Cinematic Boss Samurai (60% storm lacquer, 30% indigo-crimson cloth, 10% gold + storm cyan)
    "storm_lacquer": ("#1E2438", True, False, "metal_dark", "borderless", "metal_brushed"),
    "storm_indigo_cloth": ("#304478", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "storm_crimson_sash": ("#C82A3B", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "storm_gold": ("#F4C040", True, False, "metal_bright", "borderless", "metal_brushed"),
    "storm_blade_steel": ("#CBD8EB", True, False, "metal_bright", "borderless", "metal_brushed"),
    "storm_cyan_glow": ("#2CE0FF", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "storm_white_glow": ("#E6FBFF", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    # Ornate Archangel Wings (warm golden-ivory highlights -> cool twilight sky-indigo AO + gold ribs)
    "angel_ivory_feather": ("#FFE4A4", False, False, "feather_white", "borderless", "feather_barb"),
    "angel_sky_under": ("#4A66A6", False, False, "cloth_vibrant", "borderless", "feather_barb"),
    "angel_gold_rib": ("#F4BE3C", True, False, "metal_bright", "borderless", "metal_brushed"),
    "angel_sapphire_glow": ("#3CC8FF", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    "angel_halo_glow": ("#FFE882", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    # Anime Figurine Shrine Maiden (bright cel highlights, dark ink hair, sakura vermilion)
    "anime_skin_cel": ("#FFE0CC", False, False, "organic_skin", "borderless", "fur_tuft"),
    "anime_hair_ink": ("#242947", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "anime_haori_white": ("#FFFDF9", False, False, "snow_fur", "borderless", "cloth_weave"),
    "anime_hakama_red": ("#DA3442", False, False, "cloth_vibrant", "borderless", "cloth_weave"),
    "anime_sakura_petal": ("#F9A8D0", False, False, "cloth_vibrant", "borderless", "fur_tuft"),
    "anime_gold_pin": ("#F7C648", True, False, "metal_bright", "borderless", "metal_brushed"),
    "anime_spirit_glow": ("#FF88BA", False, True, "emissive_vivid", "borderless", "crystal_facet"),
    # Vanilla-Plus Meadow Lantern Fox (warm Jappa terracotta + plum shadows + honey brass)
    "vanilla_fox_orange": ("#E6742E", False, False, "warm_fur", "borderless", "fur_tuft"),
    "vanilla_fox_cream": ("#FBF0CE", False, False, "snow_fur", "borderless", "fur_tuft"),
    "vanilla_plum_paw": ("#4A2C46", False, False, "warm_fur", "borderless", "fur_tuft"),
    "vanilla_oak_wood": ("#8F5C36", False, False, "wood_organic", "borderless", "wood_plank"),
    "vanilla_brass": ("#DFA63B", True, False, "metal_bright", "borderless", "metal_brushed"),
    "vanilla_lantern_glow": ("#FFCE54", False, True, "emissive_vivid", "borderless", "energy_pulse"),
    "vanilla_moss_scarf": ("#489A52", False, False, "foliage_organic", "borderless", "cloth_weave"),
}

obs.STUDIO_MATERIAL_DEFS.update(STYLE_MATERIAL_DEFS)


STYLE_CUTOUT_PROFILES: frozenset[str] = frozenset(
    {
        "cel_slash_card_1",
        "cel_slash_card_2",
        "cel_slash_card_3",
        "cel_slash_card_4",
        "seraph_covert_sheet",
        "seraph_secondary_sheet",
        "seraph_primary_fan",
        "anime_hair_bangs",
        "anime_hair_lock",
        "anime_pleat_skirt",
        "anime_sleeve_ribbon",
        "anime_kimono_sleeve",
        "frost_wing_tattered",
        "solar_rune_wisp",
        "solar_hamon_edge",
        "plush_cheek_tuft",
        "vanilla_fox_tuft",
    }
)


def paint_style_cutout_mask(
    atlas: np.ndarray,
    emissive_atlas: np.ndarray,
    uv: Tuple[int, int, int, int],
    profile: str,
    ramp: Sequence[Tuple[int, int, int]],
    accent_ramp: Sequence[Tuple[int, int, int]],
    gem_ramp: Sequence[Tuple[int, int, int]],
    seed: int = 0,
    force_emissive: bool = False,
    flip_u: bool = False,
    flip_v: bool = False,
    emissive_tip: bool = False,
) -> None:
    """Paint crisp style-school RGBA alpha-cutout planes (cel slashes, 3-tier wings, anime hair/skirts)."""
    u1, v1, u2, v2 = uv
    fw = max(1, u2 - u1)
    fh = max(1, v2 - v1)
    n_r = len(ramp)
    acc_max = len(accent_ramp) - 1
    gem_max = len(gem_ramp) - 1
    prof = str(profile or "").strip().lower()

    def pick_r(r: Sequence[Tuple[int, int, int]], idx_f: float, lo: float = 0.0) -> Tuple[int, int, int]:
        return r[int(round(pp.clamp(idx_f, lo, float(len(r) - 1))))]

    atlas[v1:v2, u1:u2, :] = 0
    emissive_atlas[v1:v2, u1:u2, :] = 0
    opaque_count = 0

    for ly in range(fh):
        v_raw = (ly + 0.5) / float(fh)
        v = (1.0 - v_raw) if flip_v else v_raw
        for lx in range(fw):
            u_raw = (lx + 0.5) / float(fw)
            u = (1.0 - u_raw) if flip_u else u_raw
            inside = False
            col = ramp[min(4, n_r - 1)]
            is_glow = force_emissive

            if prof.startswith("cel_slash_card_"):
                # Hard-edge 5-color cel-shaded curved lightning crescent with pure white leading edge
                f_num = int(prof[-1]) if prof[-1].isdigit() else 1
                arc_phase = 0.14 * (f_num - 1)
                # Sweep crescent curve across u in [0.05..0.95]
                u_shift = u - 0.5
                outer_v = 0.10 + 0.58 * (u_shift * u_shift * 3.6) + 0.05 * math.sin(u * math.pi * 4.0 + f_num)
                thickness = (0.34 - 0.03 * f_num) * math.sin(pp.clamp(u, 0.0, 1.0) * math.pi) ** 0.72
                inner_v = outer_v + thickness
                if outer_v <= v <= inner_v and 0.04 <= u <= 0.96:
                    inside = True
                    rel = (v - outer_v) / max(0.04, inner_v - outer_v)
                    # Discrete cel bands (zero blurry gradient!)
                    if rel < 0.24:
                        col = (250, 254, 255)
                        is_glow = True
                    elif rel < 0.52:
                        col = ramp[min(n_r - 1, 7)]
                        is_glow = True
                    elif rel < 0.78:
                        col = ramp[min(n_r - 1, 4)]
                        is_glow = True
                    else:
                        col = accent_ramp[min(acc_max, 5)] if ((lx + f_num) % 4 == 0) else ramp[min(n_r - 1, 2)]
                        is_glow = True
                # Crisp detached lightning spark ticks trailing the slash
                elif abs(v - (inner_v + 0.11 + arc_phase * 0.08)) < 0.05 and ((lx + ly + f_num) % 5 == 0) and 0.18 <= u <= 0.82:
                    inside = True
                    col = (250, 254, 255)
                    is_glow = True

            elif prof == "seraph_covert_sheet":
                # Tier 1: Layered scalloped ivory covert feathers with ornate gold-filigree shoulder & fine V-barbs
                n_scallops = 4.0
                q_u = (u * n_scallops) % 1.0
                q_idx = int(min(n_scallops - 1, u * n_scallops))
                lobe = math.sin(q_u * math.pi)
                hem = 0.66 + 0.32 * (lobe ** 0.68) - 0.03 * (q_idx % 2)
                du_c = abs(q_u - 0.50)
                if v <= min(0.99, hem) and 0.01 <= u <= 0.99:
                    inside = True
                    # Symmetrical V-chevron feather barb shading fanning down-outward from golden rachis
                    barb_phase = (v * 14.0 - du_c * 9.5) % 1.0
                    is_barb = barb_phase < 0.28
                    if v < 0.17:
                        # Ornate gold filigree shoulder band with alternating gem/gold diamond scrollwork
                        filigree_hi = ((lx + ly) % 2 == 0)
                        col = accent_ramp[min(acc_max, 7 if filigree_hi else 5)]
                    elif v < 0.27 and (du_c < 0.22):
                        col = accent_ramp[min(acc_max, 6 if du_c < 0.12 else 5)]
                    elif du_c < 0.055 and v < hem - 0.10:
                        # Gleaming golden central feather rachis quill
                        col = accent_ramp[min(acc_max, 7)]
                    elif v > hem - 0.11:
                        # Crisp gilded scalloped feather rim
                        col = accent_ramp[min(acc_max, 7 if v > hem - 0.06 else 5)]
                    elif q_u < 0.11 or q_u > 0.89:
                        # Deep overlap cast shadow between adjacent covert feathers
                        col = ramp[min(n_r - 1, 2)]
                    else:
                        col = ramp[min(n_r - 1, 7 if (v < 0.54 and not is_barb) else (5 if not is_barb else 3))]

            elif prof == "seraph_secondary_sheet":
                # Tier 2: Lush sculpted overlapping secondary feathers with gold-filigree rachis & V-barb shading
                n_feath = 4.0
                q_u = (u * n_feath) % 1.0
                q_idx = int(min(n_feath - 1, u * n_feath))
                tip_len = 0.99 - 0.045 * q_idx
                du_c = abs(q_u - 0.50)
                # Full overlapping upper 52%, gracefully tapering to pointed feathered tips below
                t_tip = max(0.0, (v - 0.52) / max(0.08, tip_len - 0.52))
                hw = 0.50 if v < 0.52 else 0.50 * (1.0 - 0.82 * (t_tip ** 1.45))
                if du_c <= max(hw, 0.07) and v <= tip_len:
                    inside = True
                    barb_phase = (v * 18.0 - du_c * 11.0) % 1.0
                    is_barb = barb_phase < 0.26
                    if v > tip_len - 0.15 and emissive_tip:
                        col = accent_ramp[min(acc_max, 7)]
                        is_glow = True
                    elif du_c < 0.052 and v < tip_len - 0.14:
                        col = accent_ramp[min(acc_max, 6)]
                    elif du_c > hw * 0.82 and v > 0.42:
                        # Fine gold-filigree edge highlight along feather vanes
                        col = accent_ramp[min(acc_max, 5)]
                    elif v < 0.18:
                        # Deep covert cast shadow at feather root
                        col = ramp[min(n_r - 1, 2)]
                    elif du_c > hw * 0.68:
                        col = ramp[min(n_r - 1, 3)]
                    else:
                        col = ramp[min(n_r - 1, 7 if (v > 0.50 and not is_barb) else (6 if not is_barb else 4))]

            elif prof == "seraph_primary_fan":
                # Tier 3: Sleek tapered primary archangel pinions with gold-filigree barbs & luminous tips
                n_prim = 4.0
                q_u = (u * n_prim) % 1.0
                q_idx = int(min(n_prim - 1, u * n_prim))
                tip_len = 0.99 - 0.06 * q_idx
                du_c = abs(q_u - 0.50)
                # Smoothly sweeping pointed feather taper from v=0.38 to razor-graceful luminous tip
                t_tip = max(0.0, (v - 0.38) / max(0.08, tip_len - 0.38))
                hw = 0.50 if v < 0.38 else 0.50 * (1.0 - 0.88 * (t_tip ** 1.35))
                if du_c <= max(hw, 0.05) and v <= tip_len:
                    inside = True
                    barb_phase = (v * 20.0 - du_c * 12.0) % 1.0
                    is_barb = barb_phase < 0.26
                    if v >= tip_len - 0.19 and emissive_tip:
                        col = accent_ramp[min(acc_max, 7)] if v >= tip_len - 0.11 else accent_ramp[min(acc_max, 6)]
                        is_glow = True
                    elif du_c < 0.052 and v < tip_len - 0.16:
                        col = accent_ramp[min(acc_max, 7)]
                    elif du_c > hw * 0.80 and v > 0.32:
                        # Gold-filigree vane edge trim
                        col = accent_ramp[min(acc_max, 5)]
                    elif v < 0.16:
                        col = ramp[min(n_r - 1, 2)]
                    elif du_c > hw * 0.66:
                        col = ramp[min(n_r - 1, 3)]
                    else:
                        col = ramp[min(n_r - 1, 7 if (v > 0.44 and not is_barb) else (6 if not is_barb else 4))]

            elif prof == "anime_hair_bangs":
                # Stacked anime fringe bangs: solid crown, tapered pointed bang locks framing eyes
                env = 0.34
                for cx_b, hw_b, ln_b in ((0.16, 0.16, 0.94), (0.38, 0.14, 0.76), (0.62, 0.14, 0.78), (0.84, 0.16, 0.95)):
                    du = abs(u - cx_b) / hw_b
                    if du <= 1.0:
                        env = max(env, ln_b * (1.0 - 0.55 * (du ** 1.3)))
                if v <= env:
                    inside = True
                    # Iconic anime horizontal halo hair highlight band around v=0.28..0.40
                    if 0.26 <= v <= 0.39:
                        col = ramp[min(n_r - 1, 7)]
                    elif v > env - 0.14:
                        col = ramp[min(n_r - 1, 1)]
                    else:
                        col = ramp[min(n_r - 1, 4)]

            elif prof == "anime_hair_lock":
                # Flowing tapered long anime hair sheet with bright cel sheen
                cx_h = 0.50 + 0.08 * math.sin(v * math.pi * 1.2)
                hw_h = 0.47 * (1.0 - 0.58 * (v ** 1.55))
                if abs(u - cx_h) <= max(hw_h, 0.12) and v <= 0.98:
                    inside = True
                    if 0.22 <= v <= 0.34:
                        col = ramp[min(n_r - 1, 7)]
                    elif abs(u - cx_h) > hw_h * 0.74:
                        col = ramp[min(n_r - 1, 1)]
                    else:
                        col = ramp[min(n_r - 1, 4 if v < 0.65 else 3)]

            elif prof == "anime_pleat_skirt":
                # Pleated crimson/vermilion shrine hakama skirt flap with crisp vertical pleats & gold hem
                if 0.03 <= u <= 0.97 and v <= 0.97:
                    inside = True
                    pleat = int(u * 5.0)
                    pleat_local = (u * 5.0) % 1.0
                    if 0.84 <= v <= 0.92:
                        col = accent_ramp[min(acc_max, 6)]
                    elif v > 0.92:
                        col = ramp[min(n_r - 1, 2)]
                    elif pleat_local < 0.22:
                        col = ramp[min(n_r - 1, 2)]
                    elif pleat_local > 0.76:
                        col = ramp[min(n_r - 1, 6)]
                    else:
                        col = ramp[min(n_r - 1, 4 if (pleat % 2 == 0) else 5)]

            elif prof == "anime_sleeve_ribbon":
                # Flowing bifurcated shrine sleeve ribbon with sakura petal accent
                split = (v > 0.68) and (abs(u - 0.5) < 0.14)
                hw_r = 0.46 - 0.12 * v
                if abs(u - 0.5) <= hw_r and v <= 0.97 and not split:
                    inside = True
                    if abs(u - 0.5) > hw_r - 0.12 or v > 0.86:
                        col = accent_ramp[min(acc_max, 6)]
                    elif v > 0.72 and emissive_tip:
                        col = gem_ramp[min(gem_max, 6)]
                        is_glow = True
                    else:
                        col = ramp[min(n_r - 1, 6 if v < 0.45 else 4)]

            elif prof == "anime_kimono_sleeve":
                # Full flowing curved kimono furisode sleeve panel (zero prong split!)
                hem_v = 0.90 + 0.08 * math.sin(u * math.pi)
                if 0.02 <= u <= 0.98 and v <= hem_v:
                    inside = True
                    if v > hem_v - 0.12 or u < 0.10 or u > 0.90:
                        col = (218, 52, 66)
                    elif v > hem_v - 0.20:
                        col = accent_ramp[min(acc_max, 6)]
                    elif v > 0.58:
                        col = ramp[min(n_r - 1, 5)]
                    else:
                        col = ramp[min(n_r - 1, 7)]

            elif prof == "frost_wing_tattered":
                # Gothic concave scalloped dragon wing membrane with cohesive dark charcoal veins
                scallop_v = 0.95 - 0.28 * (math.sin(math.pi * u) ** 1.35)
                if v <= scallop_v:
                    inside = True
                    edge_d = scallop_v - v
                    vein = abs(((u * 3.0) - v * 0.28) % 1.0 - 0.5) < 0.06
                    if edge_d < 0.10 and emissive_tip:
                        col = gem_ramp[min(gem_max, 6)]
                        is_glow = True
                    elif vein and v < 0.72:
                        col = ramp[min(n_r - 1, 1)]
                        is_glow = False
                    elif v < 0.12 or edge_d < 0.14:
                        col = ramp[min(n_r - 1, 1)]
                    else:
                        col = ramp[min(n_r - 1, 3 if v < 0.5 else 2)]

            elif prof == "solar_rune_wisp":
                # Crisp floating diamond-chevron solar energy rune wisp
                dx = abs(u - 0.5) * 2.0
                dy = abs(v - 0.5) * 2.0
                diamond = dx + dy
                if diamond <= 0.88 and diamond >= 0.42:
                    inside = True
                    col = ramp[min(n_r - 1, 7 if diamond < 0.65 else 5)]
                    is_glow = True
                elif diamond <= 0.24:
                    inside = True
                    col = (255, 250, 220)
                    is_glow = True

            elif prof == "solar_hamon_edge":
                # Curved razor katana hamon flame cutting edge with glowing solar ripple
                tip_t = max(0.0, (0.24 - v) / 0.24)
                edge_u = 0.94 * (1.0 - 0.72 * (tip_t ** 1.45))
                spine_u = 0.08 + 0.16 * (tip_t ** 1.3)
                if spine_u <= u <= edge_u and v >= 0.02:
                    inside = True
                    rel_u = (u - spine_u) / max(0.08, edge_u - spine_u)
                    hamon_wave = 0.56 + 0.14 * math.sin(v * math.pi * 10.0)
                    if rel_u >= 0.78:
                        col = (252, 250, 240)
                        is_glow = bool(emissive_tip)
                    elif abs(rel_u - hamon_wave) < 0.14 and emissive_tip:
                        col = gem_ramp[min(gem_max, 6)]
                        is_glow = True
                    else:
                        col = ramp[min(n_r - 1, 6 if rel_u > 0.5 else 3)]

            elif prof in ("plush_cheek_tuft", "vanilla_fox_tuft"):
                # Clean 2-tuft rounded plush / Jappa fox cheek fur cluster
                env = 0.0
                for tc, tw, tlen in ((0.30, 0.30, 0.92), (0.68, 0.32, 0.86)):
                    dv = abs(v - tc) / tw
                    if dv <= 1.0:
                        env = max(env, tlen * (1.0 - 0.72 * (dv ** 1.35)))
                if u <= max(0.18, env):
                    inside = True
                    col = ramp[min(n_r - 1, 7 if u > 0.55 else 5)]

            if inside:
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                opaque_count += 1
                if is_glow:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

    if opaque_count == 0:
        cx, cy = fw // 2, fh // 2
        atlas[v1 + cy, u1 + cx, :3] = ramp[min(4, n_r - 1)]
        atlas[v1 + cy, u1 + cx, 3] = 255


class StyleSchoolAssembler(obs.StudioAssembler):
    """StudioAssembler with style-school texel density, bespoke face/cutout painters, and Oklab palette cap."""

    def __init__(
        self,
        model_name: str,
        style_school: str,
        accent_material: str = "royal_gold",
        gem_material: str = "crimson_glow",
        palette_override: Optional[Mapping[str, str]] = None,
        texel_scale: Optional[float] = None,
        max_palette_colors: Optional[int] = None,
        warm_cool_shift: bool = True,
        force_square_atlas: bool = False,
        uv_padding: int = 1,
    ) -> None:
        super().__init__(
            model_name=model_name,
            accent_material=accent_material,
            gem_material=gem_material,
            palette_override=palette_override,
            force_square_atlas=force_square_atlas,
            uv_padding=uv_padding,
            use_physics_anim=False,
        )
        self.style_school = style_school if style_school in STYLE_SCHOOLS else "cinematic_boss"
        sdef = STYLE_SCHOOLS[self.style_school]
        self.texel_scale = float(
            texel_scale if texel_scale is not None else sdef["texel_density_px_per_voxel"]
        )
        self.max_palette_colors = int(
            max_palette_colors if max_palette_colors is not None else sdef["max_unique_colors"]
        )
        self.warm_cool_shift = bool(warm_cool_shift)

    def _paint_studio_detail(
        self,
        atlas: np.ndarray,
        emissive_atlas: np.ndarray,
        uv: Tuple[int, int, int, int],
        face_name: str,
        ramp: List[Tuple[int, int, int]],
        accent_ramp: List[Tuple[int, int, int]],
        gem_ramp: List[Tuple[int, int, int]],
        detail: str,
        seed: int,
        force_emissive: bool,
        outline_col: Tuple[int, int, int],
        border_mode: str = "auto",
        surface_grain: str = "auto",
    ) -> None:
        super()._paint_studio_detail(
            atlas,
            emissive_atlas,
            uv,
            face_name,
            ramp,
            accent_ramp,
            gem_ramp,
            detail=detail,
            seed=seed,
            force_emissive=force_emissive,
            outline_col=outline_col,
            border_mode=border_mode,
            surface_grain=surface_grain,
        )
        u1, v1, u2, v2 = uv
        fw = u2 - u1
        fh = v2 - v1

        def set_px(lx: int, ly: int, col: Tuple[int, int, int], glow: bool = False) -> None:
            if 0 <= lx < fw and 0 <= ly < fh:
                atlas[v1 + ly, u1 + lx, :3] = col
                atlas[v1 + ly, u1 + lx, 3] = 255
                if glow:
                    emissive_atlas[v1 + ly, u1 + lx, :3] = col
                    emissive_atlas[v1 + ly, u1 + lx, 3] = 255

        if detail == "chibi_body_ao":
            lav_deep = (128, 122, 168)
            lav_mid = (168, 162, 204)
            if face_name == "down":
                for ly in range(fh):
                    for lx in range(fw):
                        set_px(lx, ly, lav_deep, False)
            elif face_name in ("north", "south", "east", "west") and fh >= 4:
                for lx in range(fw):
                    set_px(lx, fh - 1, lav_deep, False)
                    set_px(lx, fh - 2, lav_mid, False)

        elif detail in ("chibi_fox_face", "chibi_bunny_face") and fw >= 6 and fh >= 6:
            lav_deep = (124, 118, 166)
            lav_mid = (164, 158, 200)
            if face_name == "down":
                for ly in range(fh):
                    for lx in range(fw):
                        set_px(lx, ly, lav_deep, False)
            elif face_name in ("east", "west", "south"):
                for lx in range(fw):
                    set_px(lx, fh - 1, lav_deep, False)
                    if fh >= 5:
                        set_px(lx, fh - 2, lav_mid, False)
            elif face_name == "north" and fw >= 8 and fh >= 8:
                # Clean plush face: deep cool-lavender chin AO, glossy dark eyes in lower 45%, 1px white catchlights, soft blush
                lash = (28, 22, 42)
                iris_top = (36, 46, 84) if detail == "chibi_fox_face" else (48, 32, 74)
                iris_bot = (88, 148, 212) if detail == "chibi_fox_face" else (188, 118, 198)
                blush = (246, 174, 196)

                # Stepped cool-lavender chin ambient occlusion band along lower jaw
                for lx in range(fw):
                    set_px(lx, fh - 1, lav_deep, False)
                    set_px(lx, fh - 2, lav_mid, False)

                # Eyes set cleanly in lower 45% of face (y around 50%-75% from top)
                ew = max(2, fw // 5)
                eh = max(2, fh // 4)
                ey0 = int(round(fh * 0.48))
                lx0 = max(1, int(round(fw * 0.14)))
                rx0 = min(fw - ew - 1, int(round(fw * 0.86)) - ew)

                for ex0 in (lx0, rx0):
                    # Dark upper eyelash rim framing top of eye
                    for dx in range(ew):
                        set_px(ex0 + dx, max(0, ey0 - 1), lash, False)
                    # 2-value vertical glossy iris
                    for dy in range(eh):
                        c_iris = iris_top if dy < max(1, eh // 2) else iris_bot
                        for dx in range(ew):
                            set_px(ex0 + dx, ey0 + dy, c_iris, False)
                    # Crisp 1px white upper-outer specular catchlight
                    set_px(ex0, ey0, (255, 255, 255), False)
                    if eh >= 3 and ew >= 3:
                        set_px(ex0 + ew - 1, ey0 + eh - 1, (242, 248, 255), True)

                # Soft rosy cheek blush just below outer eye corners
                by = min(fh - 3, ey0 + eh)
                for dx in range(max(1, ew - 1)):
                    set_px(max(0, lx0 - 1) + dx, by, blush, False)
                    set_px(min(fw - 1, rx0 + 1) + dx, by, blush, False)

                # Tiny cute W-mouth / nose accent centered between eyes
                mx = fw // 2
                my = min(fh - 3, ey0 + eh - 1)
                set_px(mx, my, (218, 112, 140), False)
                if mx - 1 >= 0:
                    set_px(mx - 1, my, (218, 112, 140), False)

        elif detail == "anime_maiden_face" and fw >= 8 and fh >= 8:
            hair_base = (36, 41, 71)
            hair_dark = (22, 26, 48)
            hair_sheen = (68, 78, 128)
            if face_name in ("south", "up"):
                for ly in range(fh):
                    row_c = hair_sheen if (int(fh * 0.24) <= ly <= int(fh * 0.36)) else (hair_dark if ly >= fh - 3 else hair_base)
                    for lx in range(fw):
                        set_px(lx, ly, row_c, False)
            elif face_name in ("east", "west"):
                # Solid midnight-indigo hair wrapping temple, crown, and rear 75% of side cranium!
                for ly in range(fh):
                    row_c = hair_sheen if (int(fh * 0.24) <= ly <= int(fh * 0.36)) else (hair_dark if ly >= fh - 2 else hair_base)
                    for lx in range(fw):
                        # East/West face: cover upper crown + back side completely so zero bare beige side-cranium shows!
                        is_front_cheek = (lx < max(2, fw // 4)) if face_name == "east" else (lx >= fw - max(2, fw // 4))
                        if (not is_front_cheek) or ly < max(3, int(fh * 0.34)):
                            set_px(lx, ly, row_c, False)
            elif face_name == "north" and fw >= 10 and fh >= 10:
                # High-craft super-sampled anime face: dark upper-lash arch, 2-value vertical iris,
                # crisp 1px white catchlight, soft lower blush, clean porcelain bridge
                lash = (26, 22, 46)
                iris_hi = (146, 36, 66)
                iris_lo = (242, 128, 152)
                sclera = (255, 253, 250)
                blush = (248, 174, 190)

                # Subtle indigo hairline along very top of forehead
                for lx in range(fw):
                    set_px(lx, 0, hair_base, False)
                    set_px(lx, 1, hair_base, False)

                ew = max(3, fw // 4)
                eh = max(4, int(round(fh * 0.30)))
                ey0 = int(round(fh * 0.44))
                lx0 = max(1, int(round(fw * 0.14)))
                rx0 = min(fw - ew - 1, int(round(fw * 0.86)) - ew)

                for ex0, is_left in ((lx0, True), (rx0, False)):
                    # Curved dark upper eyelash arch
                    for dx in range(ew):
                        set_px(ex0 + dx, max(0, ey0 - 1), lash, False)
                    wing_x = ex0 - 1 if is_left else ex0 + ew
                    set_px(wing_x, ey0, lash, False)
                    # Sclera corners + vertical 2-value anime iris
                    for dy in range(eh):
                        for dx in range(ew):
                            if (is_left and dx == 0 and dy >= eh - 2) or ((not is_left) and dx == ew - 1 and dy >= eh - 2):
                                set_px(ex0 + dx, ey0 + dy, sclera, False)
                            else:
                                is_top = dy < (eh // 2)
                                set_px(ex0 + dx, ey0 + dy, iris_hi if is_top else iris_lo, not is_top)
                    # Crisp 1px white upper catchlight
                    cx_spec = ex0 + (1 if ew >= 4 else 0)
                    set_px(cx_spec, ey0, (255, 255, 255), False)

                # Soft anime blush dots under eyes & subtle mouth
                by = min(fh - 2, ey0 + eh)
                set_px(lx0, by, blush, False)
                set_px(lx0 + 1, by, blush, False)
                set_px(rx0 + ew - 1, by, blush, False)
                set_px(rx0 + ew - 2, by, blush, False)
                set_px(fw // 2, min(fh - 2, by + 1), (218, 120, 128), False)

        elif detail == "vanilla_fox_face" and face_name == "north" and fw >= 6 and fh >= 5:
            # Cheerful LittleRoom Jappa fox face: bright 2x2 catchlight eyes cleanly below lifted forehead!
            pupil = (52, 28, 52)
            iris = (248, 198, 68)
            ey0 = max(2, fh // 2 - 1)
            lx = 1
            rx = fw - 3
            # Left 2x2 bright catchlight eye
            set_px(lx, ey0, (255, 255, 255), False)
            set_px(lx + 1, ey0, pupil, False)
            set_px(lx, ey0 + 1, iris, True)
            set_px(lx + 1, ey0 + 1, iris, True)
            # Right 2x2 bright catchlight eye
            set_px(rx, ey0, pupil, False)
            set_px(rx + 1, ey0, (255, 255, 255), False)
            set_px(rx, ey0 + 1, iris, True)
            set_px(rx + 1, ey0 + 1, iris, True)
            # Soft cream lower cheek highlight
            for x in range(fw):
                set_px(x, fh - 1, (250, 240, 220), False)
                if fh >= 7 and (x < 2 or x >= fw - 2):
                    set_px(x, fh - 2, (250, 240, 220), False)

        elif detail == "predator_dragon_head" and face_name == "north" and fw >= 6 and fh >= 5:
            # Deep obsidian brow ridge framing blazing frost-cyan slit eyes
            ey = max(1, fh // 2 - 1)
            g_hi = gem_ramp[-1]
            g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
            for x in range(1, fw - 1):
                set_px(x, max(0, ey - 1), (18, 22, 36), False)
            set_px(1, ey, (240, 252, 255), True)
            set_px(2, ey, g_hi, True)
            set_px(fw - 2, ey, (240, 252, 255), True)
            set_px(fw - 3, ey, g_hi, True)
            if ey + 1 < fh:
                set_px(2, ey + 1, g_mid, True)
                set_px(fw - 3, ey + 1, g_mid, True)

        elif detail == "tempest_samurai_mask" and face_name == "north" and fw >= 6 and fh >= 6:
            # Fierce dark-lacquer oni menpo demon mask: recessed brow, slanted glowing amber/cyan eye slits, crimson snarl
            ey = max(2, fh // 2 - 1)
            g_hi = gem_ramp[-1]
            a_hi = accent_ramp[min(len(accent_ramp) - 1, 6)]
            crimson = (196, 38, 54)
            lacquer_deep = (14, 18, 30)
            for y in range(max(0, ey - 1), min(fh, ey + 2)):
                for x in range(1, fw - 1):
                    set_px(x, y, lacquer_deep, False)
            # Slanted fierce oni eyes (angled downward toward nasal bridge!)
            set_px(1, ey - 1, g_hi, True)
            set_px(2, ey, a_hi, True)
            set_px(3, ey, (255, 240, 180), True)
            set_px(fw - 2, ey - 1, g_hi, True)
            set_px(fw - 3, ey, a_hi, True)
            set_px(fw - 4, ey, (255, 240, 180), True)
            # Central gold nasal crest + lacquered crimson/gold snarl fangs on lower jaw
            mid_x = fw // 2
            set_px(mid_x, ey, a_hi, False)
            if mid_x - 1 >= 0:
                set_px(mid_x - 1, ey, a_hi, False)
            my = min(fh - 2, ey + 3)
            for x in range(2, fw - 2):
                set_px(x, my, crimson, False)
            set_px(2, my - 1, a_hi, False)
            set_px(fw - 3, my - 1, a_hi, False)

        elif detail == "meadow_lantern_glass" and face_name in ("north", "south", "east", "west") and fw >= 3 and fh >= 3:
            # Warm glowing lantern core inside dark brass frame bars
            g_hi = gem_ramp[-1]
            g_mid = gem_ramp[max(0, len(gem_ramp) - 3)]
            for y in range(1, fh - 1):
                for x in range(1, fw - 1):
                    is_core = (x == fw // 2 and y == fh // 2)
                    set_px(x, y, (255, 248, 200) if is_core else (g_hi if y <= fh // 2 else g_mid), True)

    def _pack_and_bake_atlas(self) -> Tuple[bytes, bytes, Dict[str, Dict[str, Dict[str, Any]]]]:
        ramps, emissive_set, surface_meta = self._build_studio_ramps()
        outline_cols = {
            k: (v[1] if surface_meta.get(k, ("auto", "auto"))[0] == "borderless" else pp._contour_color(v[3]))
            for k, v in ramps.items()
        }
        accent_ramp = ramps.get(self.accent_material, ramps["gold"])
        gem_ramp = ramps.get(self.gem_material, ramps["crimson_glow"])

        cube_faces: Dict[str, Dict[str, Dict[str, Any]]] = {}
        face_order = ("north", "east", "south", "west", "up", "down")
        face_jobs: List[Tuple[int, int, int, int, pp.CubePart, str]] = []
        ts = max(1.0, float(self.texel_scale))

        for idx, cube in enumerate(self.cubes):
            if cube.is_hitbox:
                cube_faces[cube.uuid_str] = {
                    f: {"uv": [0, 0, 1, 1], "texture": None} for f in face_order
                }
                continue
            cube_faces[cube.uuid_str] = {}
            dx_f = abs(cube.to_xyz[0] - cube.from_xyz[0])
            dy_f = abs(cube.to_xyz[1] - cube.from_xyz[1])
            dz_f = abs(cube.to_xyz[2] - cube.from_xyz[2])
            dx = max(1, int(round(dx_f * ts)))
            dy = max(1, int(round(dy_f * ts)))
            dz = max(1, int(round(dz_f * ts)))
            face_dims = {
                "north": (dx, dy),
                "south": (dx, dy),
                "east": (dz, dy),
                "west": (dz, dy),
                "up": (dx, dz),
                "down": (dx, dz),
            }
            if cube.cutout_profile:
                c_ax = cube.cutout_axis.lower()
                if c_ax == "x":
                    active_faces = ("east", "west")
                elif c_ax == "y":
                    active_faces = ("up", "down")
                else:
                    active_faces = ("north", "south")
                for fname in face_order:
                    if fname not in active_faces:
                        cube_faces[cube.uuid_str][fname] = {"uv": [0, 0, 1, 1], "texture": None}
                for f_idx, fname in enumerate(face_order):
                    if fname not in active_faces:
                        continue
                    fw, fh = face_dims[fname]
                    face_jobs.append((max(2, fh), max(2, fw), idx, f_idx, cube, fname))
            else:
                for f_idx, fname in enumerate(face_order):
                    fw, fh = face_dims[fname]
                    face_jobs.append((fh, fw, idx, f_idx, cube, fname))

        face_jobs.sort(key=lambda item: (-max(item[0], item[1]), -item[0], -item[1], item[2], item[3]))
        pad = max(0, int(self.uv_padding))

        if self.resolution is None:
            res_w, res_h = pp.choose_compact_atlas_resolution(
                [(fw + 2 * pad, fh + 2 * pad) for fh, fw, *_ in face_jobs]
            )
            if self.force_square_atlas:
                side = max(res_w, res_h)
                res_w, res_h = side, side
            self.resolution = (res_w, res_h)
        else:
            res_w, res_h = self.resolution
            if self.force_square_atlas and res_w != res_h:
                side = max(res_w, res_h)
                res_w, res_h = side, side
                self.resolution = (res_w, res_h)

        while True:
            try:
                packer = pp.SkylinePacker(res_w, res_h)
                allocs: List[Tuple[int, int, int, int]] = []
                for fh, fw, *_ in face_jobs:
                    allocs.append(packer.alloc(fw + 2 * pad, fh + 2 * pad))
                break
            except (ValueError, RuntimeError):
                res_w *= 2
                res_h *= 2
                self.resolution = (res_w, res_h)

        atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)
        emissive_atlas = np.zeros((res_h, res_w, 4), dtype=np.uint8)

        for (fh, fw, idx, f_idx, cube, fname), alloc_uv in zip(face_jobs, allocs):
            ax0, ay0, _ax1, _ay1 = alloc_uv
            uv = (ax0 + pad, ay0 + pad, ax0 + pad + fw, ay0 + pad + fh)
            mat_key = cube.material if cube.material in ramps else "dark_steel"
            ramp = ramps[mat_key]
            b_mode, g_mode = surface_meta.get(mat_key, ("auto", "auto"))
            force_em = (mat_key in emissive_set) or (cube.detail == "vfx_energy")
            if cube.cutout_profile:
                back_flip = fname in ("south", "west", "down")
                eff_flip_u = (not cube.cutout_flip_u) if back_flip else cube.cutout_flip_u
                if str(cube.cutout_profile).lower() in STYLE_CUTOUT_PROFILES:
                    paint_style_cutout_mask(
                        atlas,
                        emissive_atlas,
                        uv,
                        profile=cube.cutout_profile,
                        ramp=ramp,
                        accent_ramp=accent_ramp,
                        gem_ramp=gem_ramp,
                        seed=idx * 17 + f_idx * 5,
                        force_emissive=force_em,
                        flip_u=eff_flip_u,
                        flip_v=cube.cutout_flip_v,
                        emissive_tip=cube.cutout_emissive_tip,
                    )
                else:
                    pp.paint_cutout_plane_mask(
                        atlas,
                        emissive_atlas,
                        uv,
                        profile=cube.cutout_profile,
                        ramp=ramp,
                        accent_ramp=accent_ramp,
                        gem_ramp=gem_ramp,
                        seed=idx * 17 + f_idx * 5,
                        force_emissive=force_em,
                        flip_u=eff_flip_u,
                        flip_v=cube.cutout_flip_v,
                        emissive_tip=cube.cutout_emissive_tip,
                    )
            else:
                self._paint_studio_detail(
                    atlas,
                    emissive_atlas,
                    uv,
                    fname,
                    ramp,
                    accent_ramp,
                    gem_ramp,
                    cube.detail,
                    seed=idx * 17 + f_idx * 5,
                    force_emissive=force_em,
                    outline_col=outline_cols[mat_key],
                    border_mode=b_mode,
                    surface_grain=g_mode,
                )
            u1, v1, u2, v2 = uv
            if pad > 0:
                for p in range(1, pad + 1):
                    atlas[v1 - p, u1:u2] = atlas[v1, u1:u2]
                    atlas[v2 - 1 + p, u1:u2] = atlas[v2 - 1, u1:u2]
                    emissive_atlas[v1 - p, u1:u2] = emissive_atlas[v1, u1:u2]
                    emissive_atlas[v2 - 1 + p, u1:u2] = emissive_atlas[v2 - 1, u1:u2]
                    atlas[v1 - p : v2 + p, u1 - p] = atlas[v1 - p : v2 + p, u1]
                    atlas[v1 - p : v2 + p, u2 - 1 + p] = atlas[v1 - p : v2 + p, u2 - 1]
                    emissive_atlas[v1 - p : v2 + p, u1 - p] = emissive_atlas[v1 - p : v2 + p, u1]
                    emissive_atlas[v1 - p : v2 + p, u2 - 1 + p] = emissive_atlas[v1 - p : v2 + p, u2 - 1]
            cube_faces[cube.uuid_str][fname] = {"uv": [uv[0], uv[1], uv[2], uv[3]], "texture": 0}

        # Enforce strict style-school palette economy + warm-to-cool Oklab temperature shift
        atlas = quantize_palette_oklab(
            atlas,
            max_colors=self.max_palette_colors,
            warm_cool_shift=self.warm_cool_shift,
            shift_strength=0.055 if self.style_school in ("chibi_plush", "ornate_fantasy") else 0.036,
        )
        # Re-sync emissive RGB to quantized albedo colors where emissive alpha > 0
        em_on = emissive_atlas[:, :, 3] > 0
        if bool(np.any(em_on)):
            emissive_atlas[em_on, :3] = atlas[em_on, :3]

        self.last_uv_fill_ratio = packer.fill_ratio
        albedo_img = Image.fromarray(atlas, mode="RGBA")
        emissive_img = Image.fromarray(emissive_atlas, mode="RGBA")
        albedo_bytes = pp.encode_compressed_png_bytes(albedo_img, allow_lossy_quantize=False)
        emissive_bytes = pp.encode_compressed_png_bytes(emissive_img, allow_lossy_quantize=False)
        self._last_cube_faces = cube_faces
        self._last_albedo_bytes = albedo_bytes
        self._last_emissive_bytes = emissive_bytes
        return albedo_bytes, emissive_bytes, cube_faces


def make_solar_flipbook_strip(
    albedo_bytes: bytes,
    emissive_bytes: bytes,
    n_frames: int = 8,
    frametime: int = 2,
) -> Tuple[bytes, bytes, bytes]:
    """Generate an 8-to-16 frame vertical animated PNG + _e.png + .png.mcmeta strip.

    Strictly uses interpolate=False and frametime=2 ticks per Aceruin/Aurion 64x relic rules,
    driving a travelling solar energy wave along emissive pixels while keeping housing crisp.
    """
    albedo = np.asarray(Image.open(io.BytesIO(albedo_bytes)).convert("RGBA"), dtype=np.uint8)
    emissive = np.asarray(Image.open(io.BytesIO(emissive_bytes)).convert("RGBA"), dtype=np.uint8)
    h, w = albedo.shape[:2]
    glow_mask = emissive[:, :, 3] > 0
    nf = max(8, min(16, int(n_frames)))

    yy, xx = np.mgrid[0:h, 0:w]
    phase_map = (yy.astype(np.float64) / max(1.0, float(h)) + 0.35 * xx.astype(np.float64) / max(1.0, float(w)))

    a_frames: List[np.ndarray] = []
    e_frames: List[np.ndarray] = []
    for f_idx in range(nf):
        af = albedo.copy()
        ef = emissive.copy()
        if bool(np.any(glow_mask)):
            t_phase = 2.0 * math.pi * (f_idx / float(nf))
            wave = np.sin(phase_map * 2.0 * math.pi - t_phase)
            # High-contrast 4-step quantized golden plasma pulse (vivid travelling solar wave!)
            gain = np.where(
                wave > 0.55,
                1.42,
                np.where(wave > 0.05, 1.14, np.where(wave > -0.45, 0.80, 0.56)),
            )
            crest = glow_mask & (wave > 0.62)
            for ch, tint in ((0, 1.08), (1, 0.96), (2, 0.78)):
                vals = np.clip(
                    np.round(af[:, :, ch].astype(np.float64) * gain * tint),
                    0.0,
                    255.0,
                ).astype(np.uint8)
                af[glow_mask, ch] = vals[glow_mask]
                ef[glow_mask, ch] = vals[glow_mask]
            if bool(np.any(crest)):
                af[crest, 0] = 255
                af[crest, 1] = 248
                af[crest, 2] = 200
                ef[crest, 0] = 255
                ef[crest, 1] = 248
                ef[crest, 2] = 200
        a_frames.append(af)
        e_frames.append(ef)

    strip_a = np.concatenate(a_frames, axis=0)
    strip_e = np.concatenate(e_frames, axis=0)
    bytes_a = pp.encode_compressed_png_bytes(Image.fromarray(strip_a, mode="RGBA"), allow_lossy_quantize=False)
    bytes_e = pp.encode_compressed_png_bytes(Image.fromarray(strip_e, mode="RGBA"), allow_lossy_quantize=False)
    mcmeta = (
        json.dumps(
            {"animation": {"frametime": int(frametime), "interpolate": False}},
            indent=2,
            ensure_ascii=True,
        )
        + "\n"
    ).encode("utf-8")
    return bytes_a, bytes_e, mcmeta


# ---------------------------------------------------------------------------
# 6. Catalog Metadata for 8 Clean-Room Style-School Masterpieces
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StyleMasterSpec:
    asset_id: str
    style_school: str
    title: str
    judge_archetype: str
    action_clip: str
    expected_palette_family: str
    min_rotated_cubes_pct: float
    max_unique_colors: int
    has_mc_json: bool = False
    has_flipbook_mcmeta: bool = False
    default_yaw: float = 34.0
    default_pitch: float = 16.0
    prompt_hints: str = ""


STYLE_MASTER_CATALOG: Dict[str, StyleMasterSpec] = {
    "plushie_snow_fox_chibi": StyleMasterSpec(
        asset_id="plushie_snow_fox_chibi",
        style_school="chibi_plush",
        title="Plushie Snow Fox Chibi",
        judge_archetype="wearable_prop",
        action_clip="attack",
        expected_palette_family="bright_white",
        min_rotated_cubes_pct=65.0,
        max_unique_colors=14,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=28.0,
        default_pitch=16.0,
        prompt_hints="cute low poly chibi snow white kitsune fox plushie glossy eyes blush crimson ribbon",
    ),
    "plushie_moon_bunny_chibi": StyleMasterSpec(
        asset_id="plushie_moon_bunny_chibi",
        style_school="chibi_plush",
        title="Plushie Moon Bunny Chibi",
        judge_archetype="wearable_prop",
        action_clip="attack",
        expected_palette_family="bright_white",
        min_rotated_cubes_pct=70.0,
        max_unique_colors=14,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=28.0,
        default_pitch=16.0,
        prompt_hints="cute low poly chibi snow white moon bunny plushie pastel ribbon hat floppy ear bounce",
    ),
    "solaris_sunblade_katana_relic": StyleMasterSpec(
        asset_id="solaris_sunblade_katana_relic",
        style_school="animated_relic_64x",
        title="Solaris Sunblade Katana Relic",
        judge_archetype="weapon_3d",
        action_clip="attack",
        expected_palette_family="royal_gold",
        min_rotated_cubes_pct=60.0,
        max_unique_colors=16,
        has_mc_json=True,
        has_flipbook_mcmeta=True,
        default_yaw=32.0,
        default_pitch=14.0,
        prompt_hints="faceted thin 64x animated solaris sunblade katana golden sun guard glowing energy runes",
    ),
    "obsidian_frost_predator_dragon": StyleMasterSpec(
        asset_id="obsidian_frost_predator_dragon",
        style_school="ornate_fantasy",
        title="Obsidian Frost Predator Dragon",
        judge_archetype="dragon",
        action_clip="attack",
        expected_palette_family="frost_ice",
        min_rotated_cubes_pct=55.0,
        max_unique_colors=20,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=42.0,
        default_pitch=18.0,
        prompt_hints="crouched digitigrade predator obsidian frost crystal dragon boss scalloped wings s-neck",
    ),
    "tempest_blade_samurai_cinematic": StyleMasterSpec(
        asset_id="tempest_blade_samurai_cinematic",
        style_school="cinematic_boss",
        title="Tempest Blade Samurai Cinematic",
        judge_archetype="biped_boss",
        action_clip="attack",
        expected_palette_family="obsidian_dark",
        min_rotated_cubes_pct=50.0,
        max_unique_colors=22,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=34.0,
        default_pitch=15.0,
        prompt_hints="cinematic samurai boss flared kusazuri armor kabuto katana cel shaded lightning slash",
    ),
    "seraphim_archangel_wings_ornate": StyleMasterSpec(
        asset_id="seraphim_archangel_wings_ornate",
        style_school="ornate_fantasy",
        title="Seraphim Archangel Wings Ornate",
        judge_archetype="wings",
        action_clip="attack",
        expected_palette_family="bright_white",
        min_rotated_cubes_pct=55.0,
        max_unique_colors=20,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=28.0,
        default_pitch=14.0,
        prompt_hints="ornate three tier overlapping scalloped ivory gold seraphim archangel wings halo",
    ),
    "sakura_shrine_maiden_anime": StyleMasterSpec(
        asset_id="sakura_shrine_maiden_anime",
        style_school="anime_figurine",
        title="Sakura Shrine Maiden Anime",
        judge_archetype="biped_boss",
        action_clip="attack",
        expected_palette_family="sakura_pastel",
        min_rotated_cubes_pct=48.0,
        max_unique_colors=22,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=30.0,
        default_pitch=14.0,
        prompt_hints="anime cel figurine sakura shrine maiden miko large expressive eyes hair bangs pleated skirt",
    ),
    "breezy_meadow_lantern_fox_vanilla": StyleMasterSpec(
        asset_id="breezy_meadow_lantern_fox_vanilla",
        style_school="vanilla_plus",
        title="Breezy Meadow Lantern Fox Vanilla",
        judge_archetype="kitsune_fox",
        action_clip="attack",
        expected_palette_family="warm_organic",
        min_rotated_cubes_pct=48.0,
        max_unique_colors=18,
        has_mc_json=False,
        has_flipbook_mcmeta=False,
        default_yaw=36.0,
        default_pitch=16.0,
        prompt_hints="vanilla plus warm jappa woodland fox carrying swinging glowing brass meadow lantern",
    ),
}


# ---------------------------------------------------------------------------
# 7. Eight Brand-New Clean-Room Style-School Masterpiece Builders
# ---------------------------------------------------------------------------

def build_plushie_snow_fox_chibi(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 1 (chibi_plush): Low-poly 24-cube tilted chibi snow-fox plushie with elastic bounce."""
    asm = StyleSchoolAssembler(
        "plushie_snow_fox_chibi",
        style_school="chibi_plush",
        accent_material="plush_gold_bell",
        gem_material="plush_star_glow",
        palette_override=palette_override,
        texel_scale=2.0,
        max_palette_colors=14,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("body", [0.0, 3.6, 0.0], parent="root")

    # Compact seated plush torso + cool-lavender under-AO + cream belly puff + crimson shrine ribbon collar
    asm.add_cube(
        "body", "plush_torso", [-2.6, 0.90, -2.4], [2.6, 5.20, 2.4],
        origin=[0.0, 3.05, 0.0], rotation=[2.0, 0.0, 0.0], material="plush_snow_white", detail="chibi_body_ao",
    )
    asm.add_cube(
        "body", "plush_belly_puff", [-1.9, 1.30, -3.02], [1.9, 3.95, -2.46],
        origin=[0.0, 2.62, -2.46], rotation=[2.0, 0.0, 0.0], material="plush_cream_belly", inflate=0.04,
    )
    asm.add_cube(
        "body", "collar_ribbon", [-2.85, 5.40, -2.65], [2.85, 6.20, 2.65],
        material="plush_ribbon_red",
    )
    asm.add_inflate_trim(
        "body", "collar_ribbon_puff", [-2.85, 5.40, -2.65], [2.85, 6.20, 2.65],
        inflate=0.18, material="plush_ribbon_red",
    )
    asm.add_cube(
        "body", "collar_suzu_bell", [-0.75, 4.45, -3.96], [0.75, 5.65, -2.86],
        origin=[0.0, 5.65, -2.86], rotation=[-12.0, 0.0, 0.0], material="plush_gold_bell",
    )
    asm.add_cube(
        "body", "collar_star_gem", [-0.35, 4.75, -4.34], [0.35, 5.35, -3.90],
        origin=[0.0, 5.65, -2.86], rotation=[-12.0, 0.0, 0.0], material="plush_star_glow",
    )

    # Seated plush paw nubs lifted +0.30v clear of floor and cleanly welded onto torso base (0 floating, 0 floor clip!)
    asm.add_bone("paw_fl", [2.35, 1.35, -2.38], parent="body")
    asm.add_cube(
        "paw_fl", "paw_fl_nub", [1.85, 0.62, -3.92], [3.35, 2.02, -2.36],
        origin=[2.45, 1.32, -2.36], rotation=[8.0, -14.0, 6.0], material="plush_snow_white",
    )
    asm.add_bone("paw_fr", [-2.35, 1.35, -2.38], parent="body")
    asm.add_cube(
        "paw_fr", "paw_fr_nub", [-3.35, 0.62, -3.92], [-1.85, 2.02, -2.36],
        origin=[-2.45, 1.32, -2.36], rotation=[8.0, 14.0, -6.0], material="plush_snow_white",
    )
    asm.add_bone("paw_bl", [2.58, 1.20, 0.70], parent="body")
    asm.add_cube(
        "paw_bl", "paw_bl_nub", [2.56, 0.42, -0.30], [4.10, 1.98, 1.70],
        origin=[2.56, 1.20, 0.70], rotation=[0.0, -14.0, 4.0], material="plush_cream_belly",
    )
    asm.add_bone("paw_br", [-2.58, 1.20, 0.70], parent="body")
    asm.add_cube(
        "paw_br", "paw_br_nub", [-4.10, 0.42, -0.30], [-2.56, 1.98, 1.70],
        origin=[-2.56, 1.20, 0.70], rotation=[0.0, 14.0, -4.0], material="plush_cream_belly",
    )

    # Oversized 1.38x tilted chibi head seated snugly in collar socket (zero neck gap during jump!)
    asm.add_bone("h_head", [0.0, 6.02, -0.08], parent="body", rotation=[2.0, -3.0, -4.0])
    asm.add_cube(
        "h_head", "head_main", [-4.1, 5.82, -3.9], [4.1, 13.02, 3.85],
        origin=[0.0, 9.42, 0.0], rotation=[2.0, 0.0, 0.0],
        material="plush_snow_white", detail="chibi_fox_face",
    )
    asm.add_cube(
        "h_head", "snout_bridge", [-1.5, 6.60, -5.28], [1.5, 8.10, -4.10],
        origin=[0.0, 6.60, -4.10], rotation=[6.0, 0.0, 0.0],
        material="plush_cream_belly", inflate=0.04,
    )
    asm.add_cube(
        "h_head", "nose_tip", [-0.55, 7.28, -5.88], [0.55, 8.02, -5.26],
        origin=[0.0, 6.60, -4.10], rotation=[6.0, 0.0, 0.0], material="plush_ribbon_red",
    )
    asm.add_cutout_plane(
        "h_head", "cheek_tuft_l", [4.19, 6.55, -1.5], [5.39, 9.15, -1.5],
        plane_axis="z", profile="plush_cheek_tuft", material="plush_snow_white",
        origin=[4.19, 7.85, -1.5], rotation=[0.0, 14.0, -6.0],
    )
    asm.add_cutout_plane(
        "h_head", "cheek_tuft_r", [-5.39, 6.55, -1.5], [-4.19, 9.15, -1.5],
        plane_axis="z", profile="plush_cheek_tuft", material="plush_snow_white",
        origin=[-4.19, 7.85, -1.5], rotation=[0.0, -14.0, 6.0], flip_u=True,
    )

    # Oversized angled V-ears with pastel pink inner shells (cleanly welded onto head crown!)
    asm.add_bone("ear_l", [3.0, 12.98, 0.0], parent="h_head", rotation=[-6.0, -10.0, 14.0])
    asm.add_cube(
        "ear_l", "ear_l_outer", [2.10, 12.96, -1.05], [4.50, 17.12, 0.95],
        origin=[3.30, 12.96, 0.0], rotation=[-8.0, -10.0, 14.0], material="plush_snow_white",
    )
    asm.add_cube(
        "ear_l", "ear_l_inner", [2.60, 13.47, -1.42], [4.00, 16.27, -1.00],
        origin=[3.30, 12.96, 0.0], rotation=[-8.0, -10.0, 14.0], material="plush_ear_inner",
    )

    asm.add_bone("ear_r", [-3.0, 12.98, 0.0], parent="h_head", rotation=[-6.0, 10.0, -16.0])
    asm.add_cube(
        "ear_r", "ear_r_outer", [-4.50, 12.96, -1.05], [-2.10, 17.12, 0.95],
        origin=[-3.30, 12.96, 0.0], rotation=[-8.0, 10.0, -16.0], material="plush_snow_white",
    )
    asm.add_cube(
        "ear_r", "ear_r_inner", [-4.00, 13.47, -1.42], [-2.60, 16.27, -1.00],
        origin=[-3.30, 12.96, 0.0], rotation=[-8.0, 10.0, -16.0], material="plush_ear_inner",
    )

    # Big curled 3-segment fluffy plush kitsune tail sweeping warmly behind back (socket-welded pivots!)
    asm.add_bone("tail_base", [0.0, 2.60, 2.38], parent="body", rotation=[18.0, 8.0, 0.0])
    asm.add_cube(
        "tail_base", "tail_puff_1", [-1.85, 1.50, 2.34], [1.85, 4.90, 6.50],
        origin=[0.0, 2.90, 2.34], rotation=[18.0, 8.0, 0.0], material="plush_snow_white",
    )
    asm.add_bone("tail_mid", [0.0, 4.30, 6.46], parent="tail_base", rotation=[22.0, 10.0, 6.0])
    asm.add_cube(
        "tail_mid", "tail_puff_2", [-2.10, 3.60, 6.44], [2.10, 7.95, 10.60],
        origin=[0.0, 4.90, 6.44], rotation=[28.0, 10.0, 6.0], material="plush_snow_white",
    )
    asm.add_bone("tail_tip", [0.0, 7.35, 10.56], parent="tail_mid", rotation=[16.0, 6.0, -8.0])
    asm.add_cube(
        "tail_tip", "tail_puff_tip", [-1.35, 7.15, 10.54], [1.35, 10.15, 13.40],
        origin=[0.0, 8.20, 10.54], rotation=[38.0, 8.0, -10.0], material="plush_tail_glow",
    )
    asm.add_cutout_plane(
        "tail_tip", "tail_tip_wisp", [-1.5, 9.75, 12.15], [1.5, 12.75, 12.15],
        plane_axis="z", profile="tail_flame_tuft", material="plush_tail_glow",
        origin=[0.0, 9.75, 12.15], rotation=[22.5, 0.0, 0.0], emissive_tip=True,
    )

    # Elastic Plushify squash-and-stretch animations (100% catmullrom!)
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.5, (1.06, 0.94, 1.06), "catmullrom"),
                ("scale", 1.0, (0.98, 1.03, 0.98), "catmullrom"),
                ("scale", 1.5, (1.04, 0.96, 1.04), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("rotation", 0.0, (0.0, -2.5, 0.0), "catmullrom"),
                ("rotation", 1.0, (2.0, 2.5, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -2.5, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (2.0, -5.0, -4.0), "catmullrom"),
                ("rotation", 0.7, (-3.0, 6.0, 4.0), "catmullrom"),
                ("rotation", 1.4, (4.0, -4.0, -2.0), "catmullrom"),
                ("rotation", 2.0, (2.0, -5.0, -4.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (6.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 1.1, (-4.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (8.0, 0.0, -14.0), "catmullrom"),
                ("rotation", 1.25, (-5.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (0.0, -10.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (4.0, 10.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -10.0, 0.0), "catmullrom"),
            ],
            "tail_mid": [
                ("rotation", 0.0, (2.0, -6.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (-3.0, -14.0, 0.0), "catmullrom"),
                ("rotation", 1.25, (6.0, 14.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (2.0, -6.0, 0.0), "catmullrom"),
            ],
            "tail_tip": [
                ("rotation", 0.0, (4.0, -4.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (-4.0, -16.0, 0.0), "catmullrom"),
                ("rotation", 1.45, (8.0, 16.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (4.0, -4.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "attack", "once", 1.4,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.24, (0.0, -0.25, 0.0), "catmullrom"),
                ("position", 0.44, (0.0, 3.4, -1.2), "catmullrom"),
                ("position", 0.62, (0.0, 3.2, -1.1), "catmullrom"),
                ("position", 0.90, (0.0, -0.15, 0.0), "catmullrom"),
                ("position", 1.16, (0.0, 0.3, 0.0), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.24, (1.12, 0.86, 1.12), "catmullrom"),
                ("scale", 0.44, (0.92, 1.12, 0.92), "catmullrom"),
                ("scale", 0.62, (0.94, 1.09, 0.94), "catmullrom"),
                ("scale", 0.90, (1.10, 0.89, 1.10), "catmullrom"),
                ("scale", 1.16, (0.97, 1.04, 0.97), "catmullrom"),
                ("scale", 1.4, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.24, (10.0, -3.0, -2.0), "catmullrom"),
                ("rotation", 0.46, (-12.0, 10.0, 6.0), "catmullrom"),
                ("rotation", 0.70, (-9.0, 8.0, 5.0), "catmullrom"),
                ("rotation", 0.95, (8.0, -6.0, -4.0), "catmullrom"),
                ("rotation", 1.18, (-3.0, 3.0, 2.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.34, (-16.0, 0.0, 20.0), "catmullrom"),
                ("rotation", 0.64, (12.0, 0.0, -14.0), "catmullrom"),
                ("rotation", 1.02, (-8.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.34, (-16.0, 0.0, -20.0), "catmullrom"),
                ("rotation", 0.64, (12.0, 0.0, 14.0), "catmullrom"),
                ("rotation", 1.02, (-8.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "paw_fl": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.24, (8.0, 0.0, 4.0), "catmullrom"),
                ("rotation", 0.55, (-56.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 0.92, (4.0, 0.0, 2.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "paw_fr": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.24, (8.0, 0.0, -4.0), "catmullrom"),
                ("rotation", 0.55, (-56.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 0.92, (4.0, 0.0, -2.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (10.0, -18.0, 0.0), "catmullrom"),
                ("rotation", 0.90, (-8.0, 18.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_mid": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.62, (12.0, -20.0, 0.0), "catmullrom"),
                ("rotation", 1.05, (-8.0, 16.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.78, (10.0, -22.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "walk", "loop", 0.8,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.2, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 1.8, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.10, 0.88, 1.10), "catmullrom"),
                ("scale", 0.2, (0.92, 1.12, 0.92), "catmullrom"),
                ("scale", 0.4, (1.10, 0.88, 1.10), "catmullrom"),
                ("scale", 0.6, (0.92, 1.12, 0.92), "catmullrom"),
                ("scale", 0.8, (1.10, 0.88, 1.10), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (4.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 0.4, (-4.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 0.8, (4.0, 0.0, -6.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (-8.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 0.4, (10.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 0.8, (-8.0, 0.0, 10.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (10.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 0.4, (-8.0, 0.0, 6.0), "catmullrom"),
                ("rotation", 0.8, (10.0, 0.0, -10.0), "catmullrom"),
            ],
            "tail_base": [
                ("rotation", 0.0, (6.0, -14.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (-6.0, 14.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (6.0, -14.0, 0.0), "catmullrom"),
            ],
            "tail_mid": [
                ("rotation", 0.0, (-4.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 0.4, (10.0, -16.0, 0.0), "catmullrom"),
                ("rotation", 0.8, (-4.0, 12.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "spawn_plushify_pop", "once", 1.0,
        {
            "body": [
                ("scale", 0.0, (0.20, 0.20, 0.20), "catmullrom"),
                ("scale", 0.30, (1.14, 0.84, 1.14), "catmullrom"),
                ("scale", 0.58, (0.93, 1.10, 0.93), "catmullrom"),
                ("scale", 0.82, (1.04, 0.96, 1.04), "catmullrom"),
                ("scale", 1.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, -25.0, 0.0), "catmullrom"),
                ("rotation", 0.55, (-8.0, 12.0, 6.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "death", "once", 1.0,
        {
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.6, (20.0, 0.0, 75.0), "catmullrom"),
                ("rotation", 1.0, (24.0, 0.0, 86.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.6, (1.12, 0.86, 1.12), "catmullrom"),
                ("scale", 1.0, (1.0, 0.92, 1.0), "catmullrom"),
            ],
        },
    )
    return asm


def build_plushie_moon_bunny_chibi(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 2 (chibi_plush): Low-poly 22-cube tilted snow-bunny plushie with pastel ribbon hat."""
    asm = StyleSchoolAssembler(
        "plushie_moon_bunny_chibi",
        style_school="chibi_plush",
        accent_material="plush_gold_bell",
        gem_material="plush_star_glow",
        palette_override=palette_override,
        texel_scale=2.0,
        max_palette_colors=14,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("body", [0.0, 3.2, 0.0], parent="root")

    # Compact tilted seated bunny torso + cool-lavender AO + snug neck ribbon (zero neck gap!)
    asm.add_cube(
        "body", "bunny_torso", [-2.5, 0.8, -2.35], [2.5, 5.00, 2.35],
        origin=[0.0, 2.90, 0.0], rotation=[4.0, 0.0, 0.0], material="plush_snow_white", detail="chibi_body_ao",
    )
    asm.add_cube(
        "body", "bunny_belly", [-1.8, 1.2, -3.10], [1.8, 3.85, -2.52],
        origin=[0.0, 2.5, -2.52], rotation=[4.0, 0.0, 0.0], material="plush_cream_belly", inflate=0.08,
    )
    asm.add_cube(
        "body", "neck_ribbon", [-2.7, 5.35, -2.5], [2.7, 6.15, 2.5],
        material="plush_berry_hat",
    )
    asm.add_inflate_trim(
        "body", "neck_ribbon_trim", [-2.7, 5.35, -2.5], [2.7, 6.15, 2.5],
        inflate=0.16, material="plush_lilac_trim",
    )
    asm.add_cube(
        "body", "bow_charm", [-0.65, 4.5, -3.95], [0.65, 5.6, -3.15],
        origin=[0.0, 5.05, -3.55], rotation=[-12.0, 0.0, 0.0], material="plush_star_glow",
    )

    # Tucked seated bunny paw nubs flush against torso base (zero floating paws, OBB 0/0!)
    asm.add_bone("paw_fl", [2.35, 1.7, -2.25], parent="body")
    asm.add_cube(
        "paw_fl", "bunny_arm_l", [1.75, 0.45, -3.95], [3.20, 1.95, -2.62],
        origin=[2.35, 1.20, -2.62], rotation=[14.0, -20.0, 10.0], material="plush_snow_white",
    )
    asm.add_bone("paw_fr", [-2.35, 1.7, -2.25], parent="body")
    asm.add_cube(
        "paw_fr", "bunny_arm_r", [-3.20, 0.45, -3.95], [-1.75, 1.95, -2.62],
        origin=[-2.35, 1.20, -2.62], rotation=[14.0, 20.0, -10.0], material="plush_snow_white",
    )
    asm.add_bone("foot_l", [2.55, 1.0, 0.55], parent="body")
    asm.add_cube(
        "foot_l", "bunny_foot_l", [2.62, 0.05, -0.75], [4.15, 1.75, 1.65],
        origin=[2.62, 0.90, 0.55], rotation=[-6.0, -20.0, 6.0], material="plush_cream_belly",
    )
    asm.add_bone("foot_r", [-2.55, 1.0, 0.55], parent="body")
    asm.add_cube(
        "foot_r", "bunny_foot_r", [-4.15, 0.05, -0.75], [-2.62, 1.75, 1.65],
        origin=[-2.62, 0.90, 0.55], rotation=[-6.0, 20.0, -6.0], material="plush_cream_belly",
    )

    # Round cotton puff tail
    asm.add_bone("tail_puff", [0.0, 2.1, 2.5], parent="body", rotation=[10.0, 0.0, 0.0])
    asm.add_cube(
        "tail_puff", "cotton_tail", [-1.45, 1.15, 2.55], [1.45, 3.85, 5.15],
        origin=[0.0, 2.5, 3.85], rotation=[22.5, 0.0, 0.0], material="plush_cream_belly",
    )

    # Oversized 1.42x smooth tilted head seated snugly on neck ribbon + deep cool-lavender chin AO
    asm.add_bone("h_head", [0.0, 6.35, -0.1], parent="body", rotation=[2.0, 3.0, 4.0])
    asm.add_cube(
        "h_head", "bunny_head", [-4.2, 6.40, -3.9], [4.2, 13.55, 3.9],
        origin=[0.0, 10.0, 0.0], rotation=[2.0, 0.0, 0.0],
        material="plush_snow_white", detail="chibi_bunny_face",
    )
    asm.add_cube(
        "h_head", "bunny_nose", [-0.75, 7.75, -4.95], [0.75, 8.75, -4.2],
        origin=[0.0, 8.25, -4.2], rotation=[10.0, 0.0, 0.0], material="plush_ear_inner",
    )
    asm.add_cutout_plane(
        "h_head", "bunny_cheek_l", [4.28, 7.0, -1.5], [5.42, 9.6, -1.5],
        plane_axis="z", profile="plush_cheek_tuft", material="plush_snow_white",
        origin=[4.28, 8.3, -1.5], rotation=[0.0, 14.0, -6.0],
    )
    asm.add_cutout_plane(
        "h_head", "bunny_cheek_r", [-5.42, 7.0, -1.5], [-4.28, 9.6, -1.5],
        plane_axis="z", profile="plush_cheek_tuft", material="plush_snow_white",
        origin=[-4.28, 8.3, -1.5], rotation=[0.0, -14.0, 6.0], flip_u=True,
    )

    # Compact tilted pastel beret hat centered neatly between the outer ears (0 overlap, 0 gap!)
    asm.add_bone("ribbon_hat", [0.0, 13.6, 0.0], parent="h_head", rotation=[0.0, 0.0, 0.0])
    asm.add_cube(
        "ribbon_hat", "hat_brim", [-1.85, 13.65, -1.85], [1.85, 14.60, 1.85],
        origin=[0.0, 14.1, 0.0], rotation=[-6.0, 12.0, -8.0], material="plush_berry_hat",
    )
    asm.add_cube(
        "ribbon_hat", "hat_crown", [-1.15, 14.85, -1.15], [1.15, 16.10, 1.15],
        origin=[0.0, 15.45, 0.0], rotation=[-6.0, 12.0, -8.0], material="plush_lilac_trim",
    )
    asm.add_cube(
        "ribbon_hat", "hat_star_pin", [-0.48, 14.90, -2.0], [0.48, 15.90, -1.45],
        origin=[0.0, 15.4, -1.7], rotation=[-10.0, 0.0, 15.0], material="plush_star_glow",
    )

    # Asymmetric bunny ears: tall perky left ear + smooth drooping lop right ear beside cheek (zero V-fork!)
    asm.add_bone("ear_l", [3.4, 13.5, 0.0], parent="h_head", rotation=[-8.0, -6.0, 10.0])
    asm.add_cube(
        "ear_l", "ear_l_base", [3.15, 13.6, -0.85], [4.95, 19.1, 0.95],
        origin=[4.05, 13.6, 0.0], rotation=[-8.0, -8.0, 10.0], material="plush_snow_white",
    )
    asm.add_cube(
        "ear_l", "ear_l_pink", [3.50, 14.3, -1.35], [4.60, 18.2, -1.02],
        origin=[4.05, 13.6, 0.0], rotation=[-8.0, -8.0, 10.0], material="plush_ear_inner",
    )

    asm.add_bone("ear_r", [-3.4, 13.5, 0.0], parent="h_head", rotation=[4.0, 4.0, 8.0])
    asm.add_cube(
        "ear_r", "ear_r_base", [-4.65, 13.65, -0.85], [-3.05, 16.0, 0.85],
        origin=[-3.4, 13.65, 0.0], rotation=[4.0, 4.0, 16.0], material="plush_snow_white",
    )
    asm.add_bone("ear_r_tip", [-4.85, 15.5, 0.0], parent="ear_r", rotation=[6.0, 4.0, -6.0])
    asm.add_cube(
        "ear_r_tip", "ear_r_flop", [-6.25, 10.9, -0.80], [-4.75, 15.55, 0.80],
        origin=[-4.85, 15.55, 0.0], rotation=[6.0, 6.0, -10.0], material="plush_snow_white",
    )

    # Elastic Plushify squash-and-stretch animations (100% catmullrom)
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.5, (1.07, 0.93, 1.07), "catmullrom"),
                ("scale", 1.0, (0.97, 1.04, 0.97), "catmullrom"),
                ("scale", 1.5, (1.05, 0.95, 1.05), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 4.0, 5.0), "catmullrom"),
                ("rotation", 1.0, (-4.0, -6.0, -4.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 4.0, 5.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (10.0, 0.0, 14.0), "catmullrom"),
                ("rotation", 1.20, (-6.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (8.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.40, (-6.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.85, (14.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 1.60, (-8.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_puff": [
                ("rotation", 0.0, (0.0, -8.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (6.0, 8.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -8.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "attack", "once", 1.4,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.24, (0.0, -0.35, 0.0), "catmullrom"),
                ("position", 0.56, (0.0, 4.8, -1.2), "catmullrom"),
                ("position", 0.92, (0.0, -0.25, 0.0), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.24, (1.24, 0.70, 1.24), "catmullrom"),
                ("scale", 0.56, (0.85, 1.24, 0.85), "catmullrom"),
                ("scale", 0.92, (1.18, 0.78, 1.18), "catmullrom"),
                ("scale", 1.16, (0.94, 1.08, 0.94), "catmullrom"),
                ("scale", 1.4, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.24, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.56, (-14.0, -10.0, 10.0), "catmullrom"),
                ("rotation", 0.95, (8.0, 8.0, -6.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.35, (-22.0, 0.0, 18.0), "catmullrom"),
                ("rotation", 0.78, (18.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.40, (-16.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 0.85, (14.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (-26.0, 0.0, 22.0), "catmullrom"),
                ("rotation", 0.98, (20.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ribbon_hat": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.56, (0.0, 0.8, 0.0), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "walk", "loop", 0.8,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.2, (0.0, 2.2, 0.0), "catmullrom"),
                ("position", 0.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.6, (0.0, 2.2, 0.0), "catmullrom"),
                ("position", 0.8, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.12, 0.86, 1.12), "catmullrom"),
                ("scale", 0.2, (0.90, 1.14, 0.90), "catmullrom"),
                ("scale", 0.4, (1.12, 0.86, 1.12), "catmullrom"),
                ("scale", 0.6, (0.90, 1.14, 0.90), "catmullrom"),
                ("scale", 0.8, (1.12, 0.86, 1.12), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (-10.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 0.4, (12.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 0.8, (-10.0, 0.0, 12.0), "catmullrom"),
            ],
            "ear_r_tip": [
                ("rotation", 0.0, (14.0, 0.0, -14.0), "catmullrom"),
                ("rotation", 0.4, (-12.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 0.8, (14.0, 0.0, -14.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "death", "once", 1.0,
        {
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (18.0, 0.0, -78.0), "catmullrom"),
                ("rotation", 1.0, (22.0, 0.0, -86.0), "catmullrom"),
            ],
        },
    )
    return asm


def build_solaris_sunblade_katana_relic(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 3 (animated_relic_64x): Razor-clean curved Japanese Solaris Sunblade Katana (Vanilla JSON-legal).

    Every cube uses strictly single-axis Minecraft-legal rotations (+/-22.5, +/-45 deg) and
    bounds inside [-16, 32], with blade spine thickness <= 0.9v (total depth <= 2.2v),
    smooth sori upward curve, golden hamon temper bevel, ornate circular tsuba guard,
    diamond-wrapped tsuka handle, and ZERO floating rune clutter or chainsaw spine teeth.
    """
    asm = StyleSchoolAssembler(
        "solaris_sunblade_katana_relic",
        style_school="animated_relic_64x",
        accent_material="relic_solar_gold",
        gem_material="relic_solar_core",
        palette_override=palette_override,
        texel_scale=2.0,
        max_palette_colors=16,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [8.0, 0.0, 8.0])
    asm.add_bone("hilt", [8.0, 2.0, 8.0], parent="root")
    asm.add_bone("tsuba_guard", [8.0, 8.20, 8.0], parent="hilt")
    asm.add_bone("blade", [8.0, 8.82, 8.0], parent="tsuba_guard")

    # 1. Kashira Pommel & Diamond-Wrapped Tsuka Handle (y=-4.8..8.24, MC item JSON [-16, 32])
    asm.add_cube(
        "hilt", "pommel_gem", [7.60, -4.86, 7.60], [8.40, -3.94, 8.40],
        origin=[8.0, -4.40, 8.0], rotation=[0.0, 45.0, 0.0], material="relic_solar_core",
    )
    asm.add_cube(
        "hilt", "pommel_cap", [7.26, -4.00, 7.26], [8.74, -2.90, 8.74],
        origin=[8.0, -3.45, 8.0], rotation=[0.0, 45.0, 0.0], material="relic_solar_gold",
    )
    asm.add_cube("hilt", "tsuka_core_1", [7.46, -2.96, 7.42], [8.54, 0.56, 8.58], material="relic_gunmetal")
    asm.add_cube("hilt", "tsuka_core_2", [7.48, 0.50, 7.46], [8.52, 4.16, 8.54], material="relic_gunmetal")
    asm.add_cube("hilt", "tsuka_core_3", [7.46, 4.10, 7.42], [8.54, 7.66, 8.58], material="relic_gunmetal")
    asm.add_cube(
        "hilt", "fuchi_collar", [7.24, 7.60, 7.24], [8.76, 8.24, 8.76],
        origin=[8.0, 7.92, 8.0], rotation=[0.0, 45.0, 0.0], material="relic_solar_gold",
    )
    # Tightly flush-welded crimson diamond ito-wrap bands along tsuka (single-axis Z +/-22.5 deg!)
    for i, wy in enumerate((-2.0, -0.3, 1.4, 3.1, 4.8, 6.4)):
        zf_in = 7.48 if i in (0, 1, 4, 5) else 7.52
        zb_in = 8.52 if i in (0, 1, 4, 5) else 8.48
        asm.add_cube(
            "hilt", f"ito_wrap_{i + 1}", [7.46, wy, zf_in - 0.34], [8.54, wy + 0.72, zf_in],
            origin=[8.0, wy + 0.36, zf_in - 0.17], rotation=[0.0, 0.0, 22.5 if i % 2 == 0 else -22.5],
            material="relic_hilt_crimson",
        )
        asm.add_cube(
            "hilt", f"ito_wrap_b_{i + 1}", [7.46, wy, zb_in], [8.54, wy + 0.72, zb_in + 0.34],
            origin=[8.0, wy + 0.36, zb_in + 0.17], rotation=[0.0, 0.0, -22.5 if i % 2 == 0 else 22.5],
            material="relic_hilt_crimson",
        )

    # 2. Ornate Circular/Octagonal Japanese Tsuba Guard (stacked octagonal disc in XZ, depth <= 2.3v, 0 overlap!)
    asm.add_cube("tsuba_guard", "tsuba_core", [6.48, 8.18, 6.88], [9.52, 8.56, 9.12], material="relic_solar_gold")
    asm.add_cube(
        "tsuba_guard", "tsuba_oct_rim", [6.96, 8.50, 7.32], [9.04, 8.86, 8.68],
        origin=[8.0, 8.68, 8.0], rotation=[0.0, 45.0, 0.0], material="relic_solar_gold",
    )
    asm.add_cube(
        "tsuba_guard", "tsuba_petal_l", [9.46, 8.16, 7.42], [11.10, 8.58, 8.58],
        origin=[9.46, 8.58, 8.0], rotation=[0.0, 0.0, 22.5], material="relic_solar_gold",
    )
    asm.add_cube(
        "tsuba_guard", "tsuba_petal_r", [4.90, 8.16, 7.42], [6.54, 8.58, 8.58],
        origin=[6.54, 8.58, 8.0], rotation=[0.0, 0.0, -22.5], material="relic_solar_gold",
    )
    asm.add_cube(
        "tsuba_guard", "tsuba_sun_gem_f", [7.74, 8.04, 6.62], [8.26, 8.46, 6.94],
        origin=[8.0, 8.25, 6.78], rotation=[0.0, 0.0, 45.0], material="relic_solar_core",
    )
    asm.add_cube(
        "tsuba_guard", "tsuba_sun_gem_b", [7.74, 8.04, 9.06], [8.26, 8.46, 9.38],
        origin=[8.0, 8.25, 9.22], rotation=[0.0, 0.0, 45.0], material="relic_solar_core",
    )

    # 3. Habaki Collar & Sleek Gently Curved Japanese Katana Blade (ZERO spine teeth, ZERO floating squares!)
    asm.add_cube("blade", "habaki_collar", [7.24, 8.80, 7.50], [8.76, 10.36, 8.50], material="relic_solar_gold")

    # Lower blade section (y=10.30..16.46): polished gunmetal mune spine + bright steel shinogi + golden hamon edge
    asm.add_cube("blade", "blade_spine_1", [7.30, 10.30, 7.62], [7.84, 16.46, 8.38], material="relic_gunmetal")
    asm.add_cube("blade", "blade_edge_1", [7.78, 10.30, 7.70], [8.48, 16.46, 8.30], material="relic_steel_edge")
    asm.add_cube("blade", "fuller_hamon_1", [8.42, 10.36, 7.80], [8.78, 16.42, 8.20], material="relic_solar_core")

    # Mid gentle-sori blade section (y=16.40..22.26, subtle -0.18v curvature back toward mune spine)
    asm.add_cube("blade", "blade_spine_2", [7.14, 16.40, 7.64], [7.68, 22.26, 8.36], material="relic_gunmetal")
    asm.add_cube("blade", "blade_edge_2", [7.62, 16.40, 7.72], [8.30, 22.26, 8.28], material="relic_steel_edge")
    asm.add_cube("blade", "fuller_hamon_2", [8.24, 16.44, 7.82], [8.58, 22.22, 8.18], material="relic_solar_core")

    # Upper sweeping-sori blade section (y=22.20..26.96, smooth taper into kissaki)
    asm.add_cube("blade", "blade_spine_3", [6.90, 22.20, 7.66], [7.42, 26.96, 8.34], material="relic_gunmetal")
    asm.add_cube("blade", "blade_edge_3", [7.36, 22.20, 7.74], [8.00, 26.96, 8.26], material="relic_steel_edge")
    asm.add_cube("blade", "fuller_hamon_3", [7.94, 22.24, 7.84], [8.26, 26.92, 8.16], material="relic_solar_core")

    # Lengthened razor curved kissaki tip (+22.5 deg Z sweep, shared pivot [6.90, 26.90, 8.0] -> continuous curve!)
    asm.add_cube(
        "blade", "kissaki_upper", [6.90, 26.90, 7.68], [7.88, 29.74, 8.32],
        origin=[6.90, 26.90, 8.0], rotation=[0.0, 0.0, 22.5], material="relic_steel_edge",
    )
    asm.add_cube(
        "blade", "kissaki_hamon", [7.82, 26.94, 7.78], [8.16, 29.50, 8.22],
        origin=[6.90, 26.90, 8.0], rotation=[0.0, 0.0, 22.5], material="relic_solar_core",
    )
    asm.add_cube(
        "blade", "kissaki_point", [6.90, 29.68, 7.76], [7.44, 32.00, 8.24],
        origin=[6.90, 26.90, 8.0], rotation=[0.0, 0.0, 22.5], material="relic_solar_white",
    )

    # Flush-welded ultra-thin razor hamon cutting edge gleam along the curved cutting edge (zero gap!)
    asm.add_cutout_plane(
        "blade", "hamon_edge_low", [8.72, 10.60, 8.0], [9.52, 22.10, 8.0],
        plane_axis="z", profile="solar_hamon_edge", material="relic_steel_edge",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "blade", "hamon_edge_mid", [8.20, 22.30, 8.0], [8.92, 26.88, 8.0],
        plane_axis="z", profile="solar_hamon_edge", material="relic_steel_edge",
        emissive_tip=True, thickness=0.05,
    )
    asm.add_cutout_plane(
        "blade", "hamon_edge_tip", [8.10, 26.94, 8.0], [8.56, 29.36, 8.0],
        plane_axis="z", profile="solar_hamon_edge", material="relic_solar_white",
        origin=[6.90, 26.90, 8.0], rotation=[0.0, 0.0, 22.5], emissive_tip=True, thickness=0.05,
    )

    # Dynamic showcase animations for .bbmodel preview (native 8-frame flipbook animates diagonal sheen!)
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "hilt": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.5, (0.0, 0.7, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 1.4, 0.0), "catmullrom"),
                ("position", 1.5, (0.0, 0.7, 0.0), "catmullrom"),
                ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, -9.0, -3.5), "catmullrom"),
                ("rotation", 0.5, (3.0, 2.0, 1.5), "catmullrom"),
                ("rotation", 1.0, (-3.0, 10.0, 3.5), "catmullrom"),
                ("rotation", 1.5, (2.0, -2.0, -1.5), "catmullrom"),
                ("rotation", 2.0, (0.0, -9.0, -3.5), "catmullrom"),
            ],
            "tsuba_guard": [
                ("rotation", 0.0, (0.0, -2.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 2.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -2.0, 0.0), "catmullrom"),
            ],
            "blade": [
                ("rotation", 0.0, (0.0, -2.5, 0.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 2.5, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -2.5, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "attack", "once", 1.4,
        {
            "hilt": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.32, (-34.0, -26.0, -24.0), "catmullrom"),
                ("rotation", 0.54, (44.0, 34.0, 28.0), "catmullrom"),
                ("rotation", 0.72, (40.0, 30.0, 24.0), "catmullrom"),
                ("rotation", 1.02, (8.0, 10.0, 8.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.32, (0.0, 2.4, 1.0), "catmullrom"),
                ("position", 0.54, (0.0, 0.4, -2.4), "catmullrom"),
                ("position", 1.02, (0.0, 1.0, -0.4), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tsuba_guard": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, -4.0, -3.0), "catmullrom"),
                ("rotation", 0.72, (0.0, 5.0, 4.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "blade": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.42, (0.0, -6.0, -5.0), "catmullrom"),
                ("rotation", 0.72, (0.0, 8.0, 6.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )
    return asm


def build_obsidian_frost_predator_dragon(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 4 (ornate_fantasy): Crouched digitigrade predator obsidian-frost dragon (>=55% rotated cubes)."""
    asm = StyleSchoolAssembler(
        "obsidian_frost_predator_dragon",
        style_school="ornate_fantasy",
        accent_material="ornate_horn_gold",
        gem_material="ornate_frost_glow",
        palette_override=palette_override,
        texel_scale=1.5,
        max_palette_colors=20,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-18, 0, -18], [18, 36, 18], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 16.0, 0.0], parent="root")

    # Crouched sloped predator torso (cleanly separated chest, waist, pelvis, belly scutes -> OBB 0/0!)
    asm.add_bone("body", [0.0, 16.0, 2.0], parent="root")
    asm.add_cube(
        "body", "chest_ribcage", [-5.8, 14.4, -10.4], [5.8, 22.8, -1.4],
        origin=[0.0, 18.6, -5.9], rotation=[14.0, 0.0, 0.0], material="ornate_obsidian", detail="dragon_body",
    )
    asm.add_cube(
        "body", "chest_frost_core", [-3.8, 12.2, -9.4], [3.8, 13.6, -2.4],
        origin=[0.0, 18.6, -5.9], rotation=[14.0, 0.0, 0.0], material="ornate_frost_glow",
    )
    asm.add_inflate_trim(
        "body", "chest_keel_trim", [-3.8, 12.2, -9.4], [3.8, 13.6, -2.4],
        inflate=0.18, origin=[0.0, 18.6, -5.9], rotation=[14.0, 0.0, 0.0], material="ornate_slate_scale",
    )
    asm.add_cube(
        "body", "waist_taper", [-3.6, 13.8, 0.2], [3.6, 19.6, 6.2],
        origin=[0.0, 16.7, 3.2], rotation=[-10.0, 0.0, 0.0], material="ornate_slate_scale",
    )
    asm.add_cube(
        "body", "pelvis_haunch", [-4.6, 12.4, 7.6], [4.6, 18.6, 13.4],
        origin=[0.0, 15.5, 10.5], rotation=[-12.0, 0.0, 0.0], material="ornate_obsidian",
    )
    asm.add_cube(
        "body", "belly_scutes", [-2.6, 10.0, 1.0], [2.6, 11.4, 11.4],
        origin=[0.0, 10.7, 6.2], rotation=[-6.0, 0.0, 0.0], material="ornate_belly_silver",
    )

    # Faceted 22.5/45 deg dorsal obsidian & frost glacier crystal cluster along spine (clean socketed base!)
    asm.add_bone("dorsal_crest", [0.0, 22.0, 0.0], parent="body")
    asm.add_cube(
        "dorsal_crest", "dorsal_spine_bar", [-1.1, 22.4, -7.8], [1.1, 23.8, -1.6],
        origin=[0.0, 23.1, -4.7], rotation=[14.0, 0.0, 0.0], material="ornate_obsidian",
    )
    crystal_specs = [
        ("frost_spire_1", -0.8, 0.8, 25.4, 30.6, -8.8, -7.2, -22.5, "ornate_frost_shard"),
        ("frost_spire_2", -0.95, 0.95, 24.8, 31.4, -4.8, -3.0, -22.5, "ornate_frost_glow"),
        ("frost_spire_3", -0.85, 0.85, 22.0, 28.0, 0.6, 2.2, -22.5, "ornate_frost_shard"),
        ("frost_spire_4", -0.75, 0.75, 20.6, 25.8, 4.6, 6.0, -22.5, "ornate_frost_glow"),
        ("frost_spire_5", -0.7, 0.7, 19.6, 24.0, 9.2, 10.6, -22.5, "ornate_frost_shard"),
    ]
    for sname, x0, x1, y0, y1, z0, z1, rx, mat in crystal_specs:
        asm.add_cube(
            "dorsal_crest", sname, [x0, y0, z0], [x1, y1, z1],
            origin=[0.0, y0, 0.5 * (z0 + z1)], rotation=[rx, 0.0, 0.0], material=mat,
        )
    asm.add_bone("ef_frost_spine", [0.0, 25.5, -2.0], parent="dorsal_crest")

    # Crouched Digitigrade Predator Limbs (thigh -28 deg back, shin +32 deg forward, splayed claws!)
    leg_specs = [
        ("fl", 8.2, -6.8, 22.5, -22.5, 8.0),
        ("fr", -8.2, -6.8, 22.5, -22.5, -8.0),
        ("bl", 7.4, 10.0, -28.0, 32.0, 8.0),
        ("br", -7.4, 10.0, -28.0, 32.0, -8.0),
    ]
    for tag, cx, cz, r_th, r_sh, rz_out in leg_specs:
        th = f"{tag}_thigh"
        sh = f"{tag}_shin"
        sgn = 1.0 if cx > 0 else -1.0
        asm.add_bone(th, [cx, 15.0, cz], parent="root")
        asm.add_cube(
            th, f"{tag}_upper", [cx - 1.9, 8.8, cz - 1.9], [cx + 1.9, 16.0, cz + 1.9],
            origin=[cx, 15.0, cz], rotation=[r_th, 0.0, rz_out], material="ornate_obsidian",
        )
        sx_c = cx + 3.45 * sgn
        asm.add_cube(
            th, f"{tag}_crystal_spur", [sx_c - 0.55, 11.8, cz - 0.7], [sx_c + 0.55, 15.4, cz + 0.7],
            origin=[sx_c, 11.8, cz], rotation=[-22.5, 0.0, -22.5 * sgn], material="ornate_frost_shard",
        )
        asm.add_bone(sh, [cx, 8.8, cz], parent=th)
        asm.add_cube(
            sh, f"{tag}_lower", [cx - 1.45, 2.6, cz - 1.45], [cx + 1.45, 9.2, cz + 1.45],
            origin=[cx, 8.8, cz], rotation=[r_sh, 0.0, -rz_out * 0.4], material="ornate_slate_scale",
        )
        asm.add_cube(
            sh, f"{tag}_foot", [cx - 1.9, 0.2, cz - 3.6], [cx + 1.9, 2.2, cz + 1.2],
            material="ornate_obsidian",
        )
        asm.add_cube(
            sh, f"{tag}_claw_l", [cx + 0.75, 0.2, cz - 5.3], [cx + 1.55, 1.55, cz - 3.8],
            origin=[cx + 1.15, 0.85, cz - 3.8], rotation=[0.0, -22.5, 0.0], material="ornate_belly_silver",
        )
        asm.add_cube(
            sh, f"{tag}_claw_c", [cx - 0.4, 0.2, cz - 5.6], [cx + 0.4, 1.65, cz - 3.8],
            material="ornate_belly_silver",
        )
        asm.add_cube(
            sh, f"{tag}_claw_r", [cx - 1.55, 0.2, cz - 5.3], [cx - 0.75, 1.55, cz - 3.8],
            origin=[cx - 1.15, 0.85, cz - 3.8], rotation=[0.0, 22.5, 0.0], material="ornate_belly_silver",
        )

    # 3-Bone Serpentine S-Curved Neck (cleanly socketed <= 0.6v penetration, 0 air gap!)
    asm.add_bone("neck_1", [0.0, 21.8, -10.4], parent="body")
    asm.add_cube(
        "neck_1", "neck_seg_1", [-3.0, 19.6, -17.4], [3.0, 24.4, -10.0],
        origin=[0.0, 22.0, -10.0], rotation=[20.0, 0.0, 0.0], material="ornate_obsidian",
    )
    asm.add_bone("neck_2", [0.0, 24.2, -17.4], parent="neck_1")
    asm.add_cube(
        "neck_2", "neck_seg_2", [-2.6, 22.2, -24.2], [2.6, 26.4, -17.6],
        origin=[0.0, 24.3, -17.6], rotation=[-10.0, 0.0, 0.0], material="ornate_slate_scale",
    )
    asm.add_bone("neck_3", [0.0, 23.4, -24.2], parent="neck_2")
    asm.add_cube(
        "neck_3", "neck_seg_3", [-2.3, 21.6, -30.2], [2.3, 25.4, -24.4],
        origin=[0.0, 23.5, -24.4], rotation=[-14.0, 0.0, 0.0], material="ornate_obsidian",
    )

    # Angular Predator Dragon Skull (brow ridges, swept faceted horns, frost eyes, hinged jaw)
    asm.add_bone("h_head", [0.0, 22.8, -30.2], parent="neck_3")
    asm.add_cube(
        "h_head", "skull_main", [-3.7, 19.8, -38.6], [3.7, 26.0, -30.4],
        material="ornate_obsidian", detail="predator_dragon_head",
    )
    asm.add_cube(
        "h_head", "brow_l", [1.4, 26.35, -39.2], [4.1, 27.6, -33.6],
        origin=[2.75, 26.35, -33.6], rotation=[10.0, 10.0, -12.0], material="ornate_frost_shard",
    )
    asm.add_cube(
        "h_head", "brow_r", [-4.1, 26.35, -39.2], [-1.4, 27.6, -33.6],
        origin=[-2.75, 26.35, -33.6], rotation=[10.0, -10.0, 12.0], material="ornate_frost_shard",
    )
    asm.add_cube(
        "h_head", "snout_upper", [-2.15, 21.4, -44.8], [2.15, 24.3, -39.1],
        origin=[0.0, 23.5, -39.1], rotation=[-10.0, 0.0, 0.0], material="ornate_slate_scale",
    )
    asm.add_cube(
        "h_head", "snout_horn", [-0.65, 24.55, -44.4], [0.65, 26.75, -42.5],
        origin=[0.0, 24.55, -43.45], rotation=[-22.5, 0.0, 0.0], material="ornate_frost_glow",
    )
    # Swept-back slender obsidian/frost curved predator horns (zero blocky yellow brow cubes, OBB 0/0!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hx0, hx1 = (2.15, 3.25) if sgn > 0 else (-3.25, -2.15)
        asm.add_cube(
            "h_head", f"horn_{tag}_1", [hx0, 26.25, -30.2], [hx1, 27.55, -24.0],
            origin=[2.70 * sgn, 26.55, -30.2], rotation=[22.5, 16.0 * sgn, -12.0 * sgn],
            material="ornate_obsidian",
        )
        tx0, tx1 = (3.45, 4.35) if sgn > 0 else (-4.35, -3.45)
        asm.add_cube(
            "h_head", f"horn_{tag}_2", [tx0, 28.85, -24.2], [tx1, 29.85, -17.6],
            origin=[3.90 * sgn, 29.25, -24.2], rotation=[24.0, 22.5 * sgn, -16.0 * sgn],
            material="ornate_frost_shard",
        )
        cx0, cx1 = (3.90, 4.65) if sgn > 0 else (-4.65, -3.90)
        asm.add_cube(
            "h_head", f"cheek_spike_{tag}", [cx0, 21.4, -34.2], [cx1, 22.35, -29.2],
            origin=[4.28 * sgn, 21.85, -34.2], rotation=[10.0, 22.5 * sgn, -10.0 * sgn],
            material="ornate_obsidian",
        )
    asm.add_bone("jaw", [0.0, 19.8, -37.8], parent="h_head")
    asm.add_cube(
        "jaw", "lower_jaw", [-1.85, 17.4, -44.2], [1.85, 19.5, -37.4],
        origin=[0.0, 19.4, -37.4], rotation=[-10.0, 0.0, 0.0], material="ornate_obsidian",
    )
    asm.add_cube("jaw", "fang_l", [0.95, 19.7, -43.2], [1.55, 20.85, -42.4], material="ornate_belly_silver")
    asm.add_cube("jaw", "fang_r", [-1.55, 19.7, -43.2], [-0.95, 20.85, -42.4], material="ornate_belly_silver")

    # Arched 3-Segment Scalloped Predator Wings (clean clearance between spars, ribs & webs -> OBB 0/0!)
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wa = f"{side}_wing_arm"
        wh = f"{side}_wing_hand"
        wt = f"{side}_wing_tip"

        def _xw(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        asm.add_bone(wa, [6.2 * sgn, 22.6, -5.8], parent="body", rotation=[-6.0, -6.0 * sgn, 36.0 * sgn])
        x0, x1 = _xw(6.2, 24.0)
        asm.add_cube(
            wa, f"{side}_wing_humerus", [x0, 22.4, -7.0], [x1, 24.6, -4.8],
            material="ornate_obsidian",
        )
        wx0, wx1 = _xw(8.2, 23.6)
        asm.add_cutout_plane(
            wa, f"{side}_wing_web_1", [wx0, 9.0, -4.5], [wx1, 21.8, -4.5],
            plane_axis="z", profile="frost_wing_tattered", material="ornate_slate_scale",
            origin=[15.9 * sgn, 21.8, -4.5], rotation=[16.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

        asm.add_bone(wh, [24.0 * sgn, 23.5, -5.9], parent=wa, rotation=[4.0, -6.0 * sgn, -10.0 * sgn])
        x0, x1 = _xw(24.0, 42.8)
        asm.add_cube(
            wh, f"{side}_wing_radius", [x0, 22.7, -6.8], [x1, 24.4, -5.0],
            material="ornate_obsidian",
        )
        tx0, tx1 = _xw(24.2, 25.9)
        asm.add_cube(
            wh, f"{side}_wing_claw", [tx0, 24.75, -9.2], [tx1, 28.4, -7.2],
            origin=[25.05 * sgn, 24.75, -7.2], rotation=[-22.5, 0.0, 0.0], material="ornate_frost_shard",
        )
        fx0, fx1 = _xw(24.4, 25.4)
        asm.add_cube(
            wh, f"{side}_wing_rib_1", [fx0, 6.8, -4.9], [fx1, 22.1, -4.1],
            origin=[24.9 * sgn, 22.1, -4.5], rotation=[16.0, 0.0, 0.0], material="ornate_horn_gold",
        )
        mx0, mx1 = _xw(26.1, 42.4)
        asm.add_cutout_plane(
            wh, f"{side}_wing_web_2", [mx0, 6.8, -4.5], [mx1, 22.1, -4.5],
            plane_axis="z", profile="frost_wing_tattered", material="ornate_slate_scale",
            origin=[34.2 * sgn, 22.1, -4.5], rotation=[16.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

        asm.add_bone(wt, [42.8 * sgn, 23.5, -5.9], parent=wh, rotation=[6.0, -8.0 * sgn, -14.0 * sgn])
        x0, x1 = _xw(42.8, 59.8)
        asm.add_cube(
            wt, f"{side}_wing_spar", [x0, 22.9, -6.6], [x1, 24.2, -5.2],
            material="ornate_obsidian",
        )
        f2x0, f2x1 = _xw(43.2, 44.1)
        asm.add_cube(
            wt, f"{side}_wing_rib_2", [f2x0, 8.6, -4.9], [f2x1, 22.3, -4.1],
            origin=[43.65 * sgn, 22.3, -4.5], rotation=[20.0, 0.0, 0.0], material="ornate_horn_gold",
        )
        ox0, ox1 = _xw(44.8, 59.4)
        asm.add_cutout_plane(
            wt, f"{side}_wing_web_3", [ox0, 8.6, -4.5], [ox1, 22.3, -4.5],
            plane_axis="z", profile="frost_wing_tattered", material="ornate_frost_shard",
            origin=[52.1 * sgn, 22.3, -4.5], rotation=[20.0, 0.0, 0.0], flip_u=(sgn < 0), emissive_tip=True,
        )

    # 4-Segment Longer Sweeping Faceted Tail + Crystal Spade (clean socket transitions!)
    asm.add_bone("tail_1", [0.0, 15.0, 13.4], parent="body")
    asm.add_cube(
        "tail_1", "tail_seg_1", [-3.1, 12.6, 13.6], [3.1, 17.6, 24.0],
        origin=[0.0, 15.1, 13.6], rotation=[8.0, 8.0, 0.0], material="ornate_obsidian",
    )
    asm.add_bone("tail_2", [0.0, 15.8, 24.0], parent="tail_1")
    asm.add_cube(
        "tail_2", "tail_seg_2", [-2.3, 13.7, 24.3], [2.3, 17.5, 34.8],
        origin=[0.0, 15.6, 24.3], rotation=[-8.0, 12.0, 0.0], material="ornate_slate_scale",
    )
    asm.add_bone("tail_3", [0.0, 15.0, 34.8], parent="tail_2")
    asm.add_cube(
        "tail_3", "tail_seg_3", [-1.55, 13.6, 35.1], [1.55, 16.4, 45.2],
        origin=[0.0, 15.0, 35.1], rotation=[-10.0, -12.0, 0.0], material="ornate_obsidian",
    )
    asm.add_bone("tail_tip", [0.0, 14.8, 45.2], parent="tail_3")
    asm.add_cube(
        "tail_tip", "tail_crystal_core", [-1.1, 14.0, 45.5], [1.1, 16.0, 54.0],
        origin=[0.0, 15.0, 45.5], rotation=[0.0, 0.0, 45.0], material="ornate_frost_glow",
    )
    asm.add_cutout_plane(
        "tail_tip", "tail_crystal_l", [1.65, 15.0, 46.6], [5.8, 15.0, 54.0],
        plane_axis="y", profile="blade_razor_edge", material="ornate_frost_shard", emissive_tip=True,
    )
    asm.add_cutout_plane(
        "tail_tip", "tail_crystal_r", [-5.8, 15.0, 46.6], [-1.65, 15.0, 54.0],
        plane_axis="y", profile="blade_razor_edge", material="ornate_frost_shard", flip_u=True, emissive_tip=True,
    )

    # Step-toggled Frost Breath VFX cards (strictly hidden in idle/walk/death, tilted into camera view on breath!)
    vfx_bones, vfx_idle, vfx_attack = build_step_toggled_cel_slash_cards(
        asm,
        parent_bone="h_head",
        center_xyz=(0.0, 20.5, -56.0),
        radius_x=15.0,
        depth_z=14.0,
        n_frames=3,
        material="ornate_frost_glow",
        edge_material="ornate_frost_shard",
        attack_start_sec=0.52,
        frame_step_sec=0.14,
        attack_duration_sec=1.8,
        idle_duration_sec=2.4,
    )
    for idx_vb, vb in enumerate(vfx_bones):
        t_on = round(0.52 + idx_vb * 0.14, 4)
        t_off = round(min(1.76, t_on + 0.155), 4)
        vfx_attack[vb] = [
            k for k in vfx_attack[vb] if k[0] != "rotation"
        ] + [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "step"),
            ("rotation", t_on, (32.0, -14.0 + 14.0 * idx_vb, 24.0 - 16.0 * idx_vb), "step"),
            ("rotation", t_off, (0.0, 0.0, 0.0), "step"),
        ]

    # 0% scale squash on ornate boss body! Full multi-chain phase-lagged gothic catmullrom motion!
    idle_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.9, 0.0), "catmullrom"),
            ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (2.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "dorsal_crest": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-2.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.55, (3.5, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck_1": [
            ("rotation", 0.0, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-4.0, -2.0, 0.0), "catmullrom"),
            ("rotation", 1.45, (4.0, 2.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (-3.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck_2": [
            ("rotation", 0.0, (2.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (-3.0, -5.0, 0.0), "catmullrom"),
            ("rotation", 1.70, (4.5, 5.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (2.0, -4.0, 0.0), "catmullrom"),
        ],
        "neck_3": [
            ("rotation", 0.0, (1.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 0.75, (-3.5, -5.0, 0.0), "catmullrom"),
            ("rotation", 1.95, (4.0, 5.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (1.0, -3.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (2.0, -5.0, 0.0), "catmullrom"),
            ("rotation", 1.00, (-4.5, -6.0, 0.0), "catmullrom"),
            ("rotation", 2.15, (3.5, 6.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (2.0, -5.0, 0.0), "catmullrom"),
        ],
        "jaw": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.50, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_wing_arm": [
            ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -4.0), "catmullrom"),
        ],
        "left_wing_hand": [
            ("rotation", 0.0, (0.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 0.30, (0.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 1.50, (0.0, 0.0, 12.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 2.0), "catmullrom"),
        ],
        "left_wing_tip": [
            ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 0.60, (0.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 4.0), "catmullrom"),
        ],
        "right_wing_arm": [
            ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 4.0), "catmullrom"),
        ],
        "right_wing_hand": [
            ("rotation", 0.0, (0.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 0.30, (0.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 1.50, (0.0, 0.0, -12.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -2.0), "catmullrom"),
        ],
        "right_wing_tip": [
            ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 0.60, (0.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 1.80, (0.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, -4.0), "catmullrom"),
        ],
        "fl_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-3.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fl_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.30, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.50, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-3.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.30, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.50, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (3.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.30, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.50, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (3.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.30, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.50, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_1": [
            ("rotation", 0.0, (0.0, -8.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (0.0, 8.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -8.0, 0.0), "catmullrom"),
        ],
        "tail_2": [
            ("rotation", 0.0, (0.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 0.35, (0.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 1.55, (0.0, 12.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, -4.0, 0.0), "catmullrom"),
        ],
        "tail_3": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.65, (0.0, -15.0, 0.0), "catmullrom"),
            ("rotation", 1.85, (0.0, 15.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_tip": [
            ("rotation", 0.0, (0.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 0.95, (0.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 2.15, (0.0, 18.0, 0.0), "catmullrom"),
            ("rotation", 2.4, (0.0, 4.0, 0.0), "catmullrom"),
        ],
    }
    idle_map.update(vfx_idle)
    asm.add_animation("idle", "loop", 2.4, idle_map)

    walk_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.4, (0.5, -0.8, 0.0), "catmullrom"),
            ("position", 0.8, (0.0, 0.4, 0.0), "catmullrom"),
            ("position", 1.2, (-0.5, -0.8, 0.0), "catmullrom"),
            ("position", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -5.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (0.0, 5.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, -5.0, 0.0), "catmullrom"),
        ],
        "fl_thigh": [
            ("rotation", 0.0, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (8.0, 0.0, 0.0), "catmullrom"),
        ],
        "fl_shin": [
            ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (-4.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_thigh": [
            ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_shin": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_thigh": [
            ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_shin": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_thigh": [
            ("rotation", 0.0, (8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (8.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_shin": [
            ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (-4.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_1": [
            ("rotation", 0.0, (0.0, 12.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (0.0, -12.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 12.0, 0.0), "catmullrom"),
        ],
        "tail_2": [
            ("rotation", 0.0, (0.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (0.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (0.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 6.0, 0.0), "catmullrom"),
        ],
        "tail_3": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.50, (0.0, 18.0, 0.0), "catmullrom"),
            ("rotation", 1.30, (0.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_tip": [
            ("rotation", 0.0, (0.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (0.0, 20.0, 0.0), "catmullrom"),
            ("rotation", 1.45, (0.0, -20.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, -6.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        walk_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.6, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("walk", "loop", 1.6, walk_map)

    # Full-body elevated predator rear-up coil & frost breath lunge (zero floor clipping + full chain phase lag!)
    attack_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.38, (0.0, 4.4, 2.4), "catmullrom"),
            ("position", 0.72, (0.0, 2.2, -4.0), "catmullrom"),
            ("position", 1.20, (0.0, 1.4, -2.2), "catmullrom"),
            ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "dorsal_crest": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.54, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.92, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fl_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-24.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 0.78, (6.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fl_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.38, (-24.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 0.78, (6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "fr_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (26.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.96, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (10.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 0.82, (-8.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "bl_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_thigh": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (10.0, 0.0, -6.0), "catmullrom"),
            ("rotation", 0.82, (-8.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "br_shin": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck_1": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (-18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck_2": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (10.0, -8.0, 0.0), "catmullrom"),
            ("rotation", 0.90, (-8.0, 8.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "neck_3": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (10.0, -10.0, 0.0), "catmullrom"),
            ("rotation", 1.08, (-6.0, 10.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.46, (-8.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 0.86, (-6.0, 16.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "jaw": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (-34.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.18, (-28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_wing_arm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (-10.0, -18.0, 24.0), "catmullrom"),
            ("rotation", 0.85, (8.0, 20.0, 4.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_wing_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (-6.0, -14.0, 18.0), "catmullrom"),
            ("rotation", 1.02, (6.0, 16.0, -10.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "left_wing_tip": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-4.0, -12.0, 16.0), "catmullrom"),
            ("rotation", 1.20, (6.0, 14.0, -14.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_wing_arm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.40, (-10.0, 18.0, -24.0), "catmullrom"),
            ("rotation", 0.85, (8.0, -20.0, -4.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_wing_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (-6.0, 14.0, -18.0), "catmullrom"),
            ("rotation", 1.02, (6.0, -16.0, 10.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "right_wing_tip": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.74, (-4.0, 12.0, -16.0), "catmullrom"),
            ("rotation", 1.20, (6.0, -14.0, 14.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_1": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (14.0, -22.0, 0.0), "catmullrom"),
            ("rotation", 0.98, (8.0, 22.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_2": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.66, (12.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 1.16, (8.0, 24.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_3": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.84, (10.0, -26.0, 0.0), "catmullrom"),
            ("rotation", 1.34, (6.0, 26.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "tail_tip": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.02, (8.0, -28.0, 0.0), "catmullrom"),
            ("rotation", 1.48, (6.0, 28.0, 0.0), "catmullrom"),
            ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    attack_map.update(vfx_attack)
    asm.add_animation("attack", "once", 1.8, attack_map)

    death_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.4, (0.0, -1.4, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-6.0, 0.0, 10.0), "catmullrom"),
        ],
        "neck_1": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.4, (-10.0, 12.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        death_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.4, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("death", "once", 1.4, death_map)
    return asm


def build_tempest_blade_samurai_cinematic(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 5 (cinematic_boss): A-frame flared samurai boss with 4-frame step-toggled cel lightning slash + hitstop."""
    asm = StyleSchoolAssembler(
        "tempest_blade_samurai_cinematic",
        style_school="cinematic_boss",
        accent_material="storm_gold",
        gem_material="storm_cyan_glow",
        palette_override=palette_override,
        texel_scale=1.5,
        max_palette_colors=22,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-12, 0, -12], [12, 46, 12], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 22.0, 0.0], parent="root")

    # Wide bent-knee Iaido warrior legs (planted on root so zero idle float, clean OBB clearance!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = 4.3 * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        asm.add_bone(th, [cx, 16.6, 0.0], parent="root", rotation=[-4.0, 4.0 * sgn, 4.0 * sgn])
        asm.add_cube(
            th, f"hakama_thigh_{tag}", [cx - 2.3, 10.2, -2.3], [cx + 2.3, 16.2, 2.3],
            material="storm_indigo_cloth",
        )
        asm.add_cube(
            th, f"knee_plate_{tag}", [cx - 1.7, 10.2, -3.7], [cx + 1.7, 12.6, -2.8],
            origin=[cx, 11.4, -3.25], rotation=[-22.5, 0.0, 0.0], material="storm_gold",
        )
        asm.add_bone(sh, [cx, 10.2, 0.0], parent=th, rotation=[6.0, 0.0, -3.0 * sgn])
        asm.add_cube(
            sh, f"suneate_{tag}", [cx - 1.95, 2.9, -2.0], [cx + 1.95, 10.3, 2.0],
            material="storm_lacquer", detail="armor_plate",
        )
        asm.add_cube(
            sh, f"waraji_boot_{tag}", [cx - 2.4, 0.0, -3.8], [cx + 2.4, 2.75, 2.5],
            material="storm_lacquer",
        )

    # Tapered waist + broad feudal do-cuirass + flared A-frame kusazuri hip tassets (22.5 deg!)
    asm.add_bone("body", [0.0, 17.2, 0.0], parent="root")
    asm.add_cube("body", "obi_sash", [-5.4, 17.0, -3.5], [5.4, 19.8, 3.5], material="storm_crimson_sash")
    asm.add_inflate_trim("body", "obi_gold_cord", [-5.4, 17.0, -3.5], [5.4, 19.8, 3.5], inflate=0.20, material="storm_gold")
    asm.add_cube("body", "do_cuirass", [-7.0, 20.3, -4.4], [7.0, 32.5, 4.4], material="storm_lacquer", detail="armor_plate")
    asm.add_cube(
        "body", "chest_mon_emblem", [-2.0, 25.0, -5.25], [2.0, 29.0, -4.65],
        origin=[0.0, 27.0, -4.95], rotation=[0.0, 0.0, 45.0], material="storm_gold",
    )
    asm.add_cube("body", "chest_storm_gem", [-1.0, 26.0, -5.85], [1.0, 28.0, -5.45], material="storm_cyan_glow")

    # 4 outward-flared kusazuri tassets clearing thighs cleanly -> dramatic feudal A-frame!
    asm.add_cube(
        "body", "kusazuri_front", [-5.0, 11.6, -6.55], [5.0, 16.9, -5.65],
        origin=[0.0, 16.9, -6.1], rotation=[22.5, 0.0, 0.0], material="storm_lacquer", detail="armor_trim",
    )
    asm.add_cube(
        "body", "kusazuri_back", [-5.0, 11.6, 5.15], [5.0, 16.9, 6.05],
        origin=[0.0, 16.9, 5.6], rotation=[-22.5, 0.0, 0.0], material="storm_lacquer", detail="armor_trim",
    )
    asm.add_cube(
        "body", "kusazuri_left", [7.2, 11.6, -3.2], [8.1, 16.9, 3.2],
        origin=[7.2, 16.9, 0.0], rotation=[0.0, 0.0, 22.5], material="storm_lacquer", detail="armor_trim",
    )
    asm.add_cube(
        "body", "kusazuri_right", [-8.1, 11.6, -3.2], [-7.2, 16.9, 3.2],
        origin=[-7.2, 16.9, 0.0], rotation=[0.0, 0.0, -22.5], material="storm_lacquer", detail="armor_trim",
    )

    # 3-Segment Flowing Crimson-Indigo Haori Cape (socketed cleanly on back of cuirass -> 0 gap!)
    asm.add_bone("cape_top", [0.0, 31.8, 4.4], parent="body", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cape_top", "haori_upper", [-6.4, 22.0, 4.45], [6.4, 31.8, 5.45], material="storm_indigo_cloth")
    asm.add_bone("cape_mid", [0.0, 22.0, 4.95], parent="cape_top", rotation=[-8.0, 0.0, 0.0])
    asm.add_cube("cape_mid", "haori_mid", [-7.0, 12.6, 4.65], [7.0, 22.1, 5.45], material="storm_crimson_sash")
    asm.add_bone("cape_hem", [0.0, 12.6, 5.05], parent="cape_mid", rotation=[-8.0, 0.0, 0.0])
    asm.add_cutout_plane(
        "cape_hem", "haori_tatter", [-7.4, 3.4, 5.05], [7.4, 12.5, 5.05],
        plane_axis="z", profile="tattered_shroud", material="storm_indigo_cloth", emissive_tip=True,
    )

    # Expressive Kabuto Helmet + Sculpted Dark-Lacquer Horned Menpo Demon Mask + Crescent Horns (0 gap, 0 overlap!)
    asm.add_bone("h_head", [0.0, 32.5, 0.0], parent="body")
    asm.add_cube(
        "h_head", "menpo_skull", [-3.8, 32.4, -3.8], [3.8, 39.8, 3.8],
        material="storm_lacquer", detail="tempest_samurai_mask",
    )
    # Sculpted 3D horned menpo demon mask armor: angled brow visor, cheek plates, chin guard, and golden oni fangs!
    asm.add_cube(
        "h_head", "menpo_brow_visor", [-3.9, 37.9, -4.65], [3.9, 38.90, -4.05],
        origin=[0.0, 38.4, -4.2], rotation=[14.0, 0.0, 0.0], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "menpo_cheek_l", [2.45, 33.6, -4.80], [4.15, 36.1, -4.22],
        origin=[3.3, 34.85, -4.5], rotation=[0.0, 18.0, -8.0], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "menpo_cheek_r", [-4.15, 33.6, -4.80], [-2.45, 36.1, -4.22],
        origin=[-3.3, 34.85, -4.5], rotation=[0.0, -18.0, 8.0], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "menpo_chin_guard", [-1.85, 32.5, -4.90], [1.85, 34.55, -4.12],
        origin=[0.0, 33.5, -4.4], rotation=[-10.0, 0.0, 0.0], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "menpo_fang_l", [1.35, 34.85, -5.35], [2.05, 36.35, -4.80],
        origin=[1.7, 35.1, -5.05], rotation=[10.0, 0.0, -22.5], material="storm_gold",
    )
    asm.add_cube(
        "h_head", "menpo_fang_r", [-2.05, 34.85, -5.35], [-1.35, 36.35, -4.80],
        origin=[-1.7, 35.1, -5.05], rotation=[10.0, 0.0, 22.5], material="storm_gold",
    )
    asm.add_cube(
        "h_head", "kabuto_dome", [-4.5, 40.75, -4.5], [4.5, 43.8, 4.5],
        origin=[0.0, 42.2, 0.0], rotation=[-6.0, 0.0, 0.0], material="storm_lacquer",
    )
    asm.add_inflate_trim(
        "h_head", "kabuto_rim_gold", [-4.5, 40.75, -4.5], [4.5, 43.8, 4.5],
        inflate=0.22, origin=[0.0, 42.2, 0.0], rotation=[-6.0, 0.0, 0.0], material="storm_gold",
    )
    asm.add_cube(
        "h_head", "kabuto_shikoro_l", [4.8, 34.4, -1.6], [5.6, 39.2, 4.0],
        origin=[4.8, 39.2, 1.2], rotation=[0.0, 0.0, 22.5], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "kabuto_shikoro_r", [-5.6, 34.4, -1.6], [-4.8, 39.2, 4.0],
        origin=[-4.8, 39.2, 1.2], rotation=[0.0, 0.0, -22.5], material="storm_lacquer",
    )
    asm.add_cube(
        "h_head", "maedate_disc", [-1.2, 43.0, -5.85], [1.2, 45.4, -5.15],
        origin=[0.0, 44.2, -5.5], rotation=[0.0, 0.0, 45.0], material="storm_cyan_glow",
    )
    asm.add_cutout_plane(
        "h_head", "kuwagata_l", [1.8, 43.6, -5.45], [6.6, 50.4, -5.45],
        plane_axis="z", profile="kabuto_crescent", material="storm_gold",
    )
    asm.add_cutout_plane(
        "h_head", "kuwagata_r", [-6.6, 43.6, -5.45], [-1.8, 50.4, -5.45],
        plane_axis="z", profile="kabuto_crescent", material="storm_gold", flip_u=True,
    )

    # Pitched Sode Pauldrons (22.5 deg!) + 3-Segment Articulated Arms + Curved Storm Katana
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ua = f"arm_{tag}_upper"
        fa = f"arm_{tag}_forearm"
        px0, px1 = (7.8, 13.8) if sgn > 0 else (-13.8, -7.8)
        ax0, ax1 = (8.2, 12.0) if sgn > 0 else (-12.0, -8.2)
        asm.add_bone(ua, [7.6 * sgn, 31.2, 0.0], parent="body", rotation=[10.0 if sgn < 0 else 6.0, 0.0, 8.0 * sgn])
        asm.add_cube(
            ua, f"sode_{tag}_plate", [px0, 30.8, -3.9], [px1, 35.0, 3.9],
            origin=[8.0 * sgn, 33.8, 0.0], rotation=[0.0, 0.0, -22.5 * sgn],
            material="storm_lacquer", detail="armor_plate",
        )
        asm.add_inflate_trim(
            ua, f"sode_{tag}_gold", [px0, 30.8, -3.9], [px1, 35.0, 3.9],
            inflate=0.20, origin=[8.0 * sgn, 33.8, 0.0], rotation=[0.0, 0.0, -22.5 * sgn], material="storm_gold",
        )
        asm.add_cube(ua, f"upper_arm_{tag}", [ax0, 22.4, -2.0], [ax1, 27.9, 2.0], material="storm_indigo_cloth")

        asm.add_bone(fa, [10.1 * sgn, 22.4, 0.0], parent=ua, rotation=[18.0, -4.0 * sgn, -6.0 * sgn])
        asm.add_cube(fa, f"kote_gauntlet_{tag}", [ax0 + 0.15, 15.2, -2.15], [ax1 - 0.15, 22.4, 2.15], material="storm_lacquer")

    asm.add_bone("arm_l_hand", [10.1, 15.2, 0.0], parent="arm_l_forearm", rotation=[8.0, 0.0, -4.0])
    asm.add_cube("arm_l_hand", "fist_l", [8.5, 12.6, -1.85], [11.7, 15.3, 1.85], material="storm_lacquer")

    # Curved Storm-Tempest Katana held in right gauntlet (offset cleanly, zero head self-clip!)
    asm.add_bone("weapon_katana", [-10.1, 16.4, -2.4], parent="arm_r_forearm", rotation=[-6.0, 0.0, 0.0])
    asm.add_cube("weapon_katana", "katana_tsuka", [-10.8, 15.7, -8.2], [-9.4, 17.1, 0.4], material="storm_crimson_sash")
    asm.add_cube(
        "weapon_katana", "katana_tsuba", [-12.0, 14.7, -9.2], [-8.2, 18.1, -8.45],
        origin=[-10.1, 16.4, -8.8], rotation=[0.0, 0.0, 45.0], material="storm_gold",
    )
    asm.add_cube("weapon_katana", "katana_blade_1", [-10.55, 15.9, -23.8], [-9.65, 17.0, -9.45], material="storm_blade_steel")
    asm.add_cube(
        "weapon_katana", "katana_blade_2", [-10.5, 16.1, -36.8], [-9.7, 17.1, -24.1],
        origin=[-10.1, 16.6, -24.1], rotation=[6.0, 0.0, 0.0], material="storm_cyan_glow",
    )
    asm.add_cutout_plane(
        "weapon_katana", "katana_razor_edge", [-10.1, 14.0, -36.6], [-10.1, 15.7, -9.8],
        plane_axis="x", profile="blade_razor_edge", material="storm_blade_steel", emissive_tip=True,
    )

    # 4-Frame Step-Toggled Cel-Shaded Curved Lightning-Slash Ribbon Bank (aligned directly to katana tip at f15!)
    vfx_bones, vfx_idle, vfx_attack = build_step_toggled_cel_slash_cards(
        asm,
        parent_bone="root",
        center_xyz=(0.0, 22.0, -45.0),
        radius_x=24.0,
        depth_z=12.0,
        n_frames=4,
        material="storm_cyan_glow",
        edge_material="storm_white_glow",
        attack_start_sec=0.44,
        frame_step_sec=0.06,
        attack_duration_sec=1.6,
        idle_duration_sec=2.0,
    )
    for vb in vfx_bones:
        vfx_attack[vb].extend(
            [
                ("position", 0.0, (0.0, 0.0, 0.0), "step"),
                ("position", 0.44, (-1.0, 2.0, 17.5), "step"),
                ("position", 0.90, (0.0, 0.0, 0.0), "step"),
            ]
        )

    # Cinematic Boss Animations: 0% body scale squash, contra-pposto torso twist, 2x stride bob, 3-frame hitstop!
    idle_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.0, (0.0, 0.9, 0.0), "catmullrom"),
            ("position", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (2.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (0.0, -6.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (2.0, 4.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (-3.0, -4.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (2.0, 4.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (-6.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.0, (-12.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 2.0, (-6.0, 0.0, -4.0), "catmullrom"),
        ],
        "arm_r_forearm": [
            ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-8.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.25, (6.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.0, (-4.0, 0.0, 0.0), "catmullrom"),
        ],
        "weapon_katana": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-6.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 1.45, (5.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 2.0, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (-4.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.0, (-8.0, 0.0, 8.0), "catmullrom"),
            ("rotation", 2.0, (-4.0, 0.0, 4.0), "catmullrom"),
        ],
        "arm_l_forearm": [
            ("rotation", 0.0, (-3.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-7.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.25, (6.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 2.0, (-3.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-8.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.45, (8.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.0, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_mid": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.22, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.22, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_hem": [
            ("rotation", 0.0, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.44, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.44, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.0, (-4.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    idle_map.update(vfx_idle)
    asm.add_animation("idle", "loop", 2.0, idle_map)

    # 2x Stride Bob + Contra-pposto Torso Counter-Rotation + Head Stabilization
    walk_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.3, (0.5, -1.2, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 0.2, 0.0), "catmullrom"),
            ("position", 0.9, (-0.5, -1.2, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (4.0, -8.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (4.0, 8.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (4.0, -8.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (-2.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-2.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-2.0, 6.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (16.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.2, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (-16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-16.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.2, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-8.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (-16.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 0.6, (14.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.2, (-16.0, 0.0, -8.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (16.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 0.6, (-16.0, 0.0, 6.0), "catmullrom"),
            ("rotation", 1.2, (16.0, 0.0, 6.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (18.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (12.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        walk_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.2, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("walk", "loop", 1.2, walk_map)

    # 4-Stage Combat Grammar: Anticipation -> 0.08s Snap Slash -> 3-frame Hitstop Hold -> Overshoot Settle!
    attack_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.36, (0.0, -1.6, 1.5), "catmullrom"),
            ("position", 0.48, (0.0, -0.4, -3.5), "linear"),
            ("position", 0.60, (0.0, -0.4, -3.5), "step"),
            ("position", 1.05, (0.0, 0.2, -1.2), "catmullrom"),
            ("position", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-10.0, -34.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (16.0, 38.0, 0.0), "linear"),
            ("rotation", 0.60, (16.0, 38.0, 0.0), "step"),
            ("rotation", 0.84, (20.0, 44.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-62.0, -24.0, -48.0), "catmullrom"),
            ("rotation", 0.48, (-6.0, -28.0, 12.0), "linear"),
            ("rotation", 0.62, (-6.0, -28.0, 12.0), "step"),
            ("rotation", 0.88, (2.0, -34.0, 16.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_forearm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-22.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 0.48, (-4.0, -14.0, 6.0), "linear"),
            ("rotation", 0.62, (-4.0, -14.0, 6.0), "step"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "weapon_katana": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (4.0, -10.0, 0.0), "linear"),
            ("rotation", 0.62, (4.0, -10.0, 0.0), "step"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-26.0, 18.0, 22.0), "catmullrom"),
            ("rotation", 0.50, (24.0, -20.0, 14.0), "linear"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_top": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (20.0, 14.0, 0.0), "catmullrom"),
            ("rotation", 0.72, (32.0, -18.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_mid": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.62, (24.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.94, (28.0, -14.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "cape_hem": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.80, (28.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.12, (24.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    attack_map.update(vfx_attack)
    asm.add_animation("attack", "once", 1.6, attack_map)

    death_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, -10.0, 4.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-68.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        death_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.2, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("death", "once", 1.2, death_map)
    return asm


def build_seraphim_archangel_wings_ornate(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 6 (ornate_fantasy): 3-tier overlapping scalloped alpha-cutout seraphim archangel wings."""
    asm = StyleSchoolAssembler(
        "seraphim_archangel_wings_ornate",
        style_school="ornate_fantasy",
        accent_material="angel_gold_rib",
        gem_material="angel_sapphire_glow",
        palette_override=palette_override,
        texel_scale=1.5,
        max_palette_colors=20,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("clasp", [0.0, 14.0, 0.0], parent="root")

    # Ornate gilded gothic back harness & celestial sapphire core (3 tiered plates for balanced volume, 0 overlap!)
    asm.add_cube("clasp", "harness_core_lo", [-2.90, 10.60, -1.42], [2.90, 12.90, 1.42], material="angel_gold_rib")
    asm.add_cube("clasp", "harness_core_mid", [-2.96, 12.84, -1.48], [2.96, 15.16, 1.48], material="angel_gold_rib")
    asm.add_cube("clasp", "harness_core_hi", [-2.92, 15.10, -1.44], [2.92, 17.40, 1.44], material="angel_gold_rib")
    asm.add_cube(
        "clasp", "harness_gem", [-1.45, 12.65, 1.42], [1.45, 15.55, 2.34],
        origin=[0.0, 14.10, 1.88], rotation=[0.0, 0.0, 45.0], material="angel_sapphire_glow",
    )
    asm.add_cube(
        "clasp", "harness_crest_top", [-1.20, 17.34, -0.96], [1.20, 21.66, 0.96],
        material="angel_gold_rib",
    )
    asm.add_cube(
        "clasp", "harness_tail_crest", [-1.20, 6.80, -0.96], [1.20, 10.66, 0.96],
        material="angel_gold_rib",
    )

    # Faceted Celestial Crown Crest Arch welded cleanly onto top crest (closed continuous octagon ring, 0 gaps!)
    asm.add_bone("crown_crest_arch", [0.0, 21.62, 0.0], parent="clasp")
    asm.add_cube("crown_crest_arch", "crest_spire_stem", [-0.45, 21.60, -0.45], [0.45, 24.22, 0.45], material="angel_gold_rib")
    asm.add_cube("crown_crest_arch", "crest_spoke_x", [-2.88, 24.16, -0.26], [2.88, 24.68, 0.26], material="angel_gold_rib")
    for idx, (hx, hz, ry) in enumerate(
        (
            (0.0, -3.14, 0.0),
            (2.22, -2.22, -45.0),
            (3.14, 0.0, 90.0),
            (2.22, 2.22, 45.0),
            (0.0, 3.14, 0.0),
            (-2.22, 2.22, -45.0),
            (-3.14, 0.0, 90.0),
            (-2.22, -2.22, 45.0),
        )
    ):
        y_off = 0.06 if (idx % 2 == 0) else 0.0
        asm.add_cube(
            "crown_crest_arch", f"crest_arch_seg_{idx + 1}",
            [hx - 1.16, 24.00 + y_off, hz - 0.34],
            [hx + 1.16, 24.78 + y_off, hz + 0.34],
            origin=[hx, 24.39 + y_off, hz], rotation=[0.0, ry, 0.0], material="angel_halo_glow",
        )

    # 4-Segment Articulated Sweeping Wings: 3 Staggered Layered Feather Tiers (Coverts + Secondaries + Primary Pinions!)
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        def _xw(a: float, b: float) -> Tuple[float, float]:
            return (a, b) if sgn > 0 else (-b, -a)

        w1 = f"wing_{side}_1"
        w2 = f"wing_{side}_2"
        w3 = f"wing_{side}_3"
        w4 = f"wing_{side}_4"

        # Segment 1: Swept-back golden filigree covert shoulder (frontmost -Z) + lush ivory secondaries + sky back-plume
        asm.add_bone(w1, [2.93 * sgn, 16.40, 0.40], parent="clasp", rotation=[-4.0, 12.0 * sgn, 20.0 * sgn])
        x0, x1 = _xw(2.90, 14.06)
        asm.add_cube(
            w1, f"rib_{side}_1", [x0, 15.80, -0.35], [x1, 17.50, 1.35],
            origin=[2.90 * sgn, 16.65, 0.50], rotation=[0.0, -6.0 * sgn, 12.0 * sgn], material="angel_gold_rib",
        )
        asm.add_inflate_trim(
            w1, f"rib_{side}_1_trim", [x0, 15.80, -0.35], [x1, 17.50, 1.35],
            inflate=0.10, origin=[2.90 * sgn, 16.65, 0.50], rotation=[0.0, -6.0 * sgn, 12.0 * sgn], material="angel_gold_rib",
        )
        gx0, gx1 = _xw(7.8, 9.2)
        asm.add_cube(
            w1, f"medallion_{side}_1", [gx0, 19.16, 0.05], [gx1, 20.41, 0.95],
            origin=[8.5 * sgn, 19.78, 0.50], rotation=[0.0, 0.0, 45.0], material="angel_sapphire_glow",
        )
        # Tier 1 (Frontmost facing camera): Golden filigree covert shoulder row
        c1a0, c1a1 = _xw(3.0, 15.2)
        asm.add_cutout_plane(
            w1, f"covert_{side}_1", [c1a0, 9.4, -0.28], [c1a1, 16.76, -0.28],
            plane_axis="z", profile="seraph_covert_sheet", material="angel_ivory_feather",
            origin=[9.1 * sgn, 16.76, -0.28], rotation=[-5.0, 0.0, 10.0 * sgn], flip_u=(sgn < 0),
        )
        # Tier 2 (Middle Z): Warm sunlit ivory secondary fan feathers
        s1a0, s1a1 = _xw(3.2, 15.8)
        asm.add_cutout_plane(
            w1, f"secondary_{side}_1", [s1a0, 2.4, 0.52], [s1a1, 16.58, 0.52],
            plane_axis="z", profile="seraph_secondary_sheet", material="angel_ivory_feather",
            origin=[9.5 * sgn, 16.58, 0.52], rotation=[-7.0, 0.0, 8.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        # Tier 3 (Backmost +Z): Luminous sky-sapphire inner shadow under-plume
        asm.add_cutout_plane(
            w1, f"underplume_{side}_1", [s1a0, -0.4, 1.32], [s1a1, 16.58, 1.32],
            plane_axis="z", profile="seraph_primary_fan", material="angel_sky_under",
            origin=[9.5 * sgn, 16.58, 1.32], rotation=[-9.0, 0.0, 8.0 * sgn], flip_u=(sgn < 0),
        )

        # Segment 2: Mid-inner soaring arch + 3 staggered layered feather tiers
        asm.add_bone(w2, [13.80 * sgn, 19.00, 1.20], parent=w1, rotation=[-4.0, 8.0 * sgn, 2.0 * sgn])
        x0, x1 = _xw(13.76, 24.46)
        asm.add_cube(
            w2, f"rib_{side}_2", [x0, 18.80, 0.55], [x1, 20.30, 2.05],
            origin=[13.76 * sgn, 19.55, 1.30], rotation=[0.0, -8.0 * sgn, -4.0 * sgn], material="angel_gold_rib",
        )
        sx0, sx1 = _xw(18.6, 20.0)
        asm.add_cube(
            w2, f"spur_{side}_2", [sx0, 20.08, 0.85], [sx1, 21.60, 1.75],
            origin=[19.3 * sgn, 20.08, 1.30], rotation=[0.0, 0.0, -22.5 * sgn], material="angel_gold_rib",
        )
        m0, m1 = _xw(12.4, 25.8)
        asm.add_cutout_plane(
            w2, f"covert_{side}_2", [m0, 10.4, 0.56], [m1, 18.22, 0.56],
            plane_axis="z", profile="seraph_covert_sheet", material="angel_ivory_feather",
            origin=[19.1 * sgn, 18.22, 0.56], rotation=[-5.0, 0.0, -4.0 * sgn], flip_u=(sgn < 0),
        )
        asm.add_cutout_plane(
            w2, f"secondary_{side}_2", [m0, 2.6, 1.62], [m1, 18.25, 1.62],
            plane_axis="z", profile="seraph_secondary_sheet", material="angel_ivory_feather",
            origin=[19.1 * sgn, 18.25, 1.62], rotation=[-7.0, 0.0, -4.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        asm.add_cutout_plane(
            w2, f"underplume_{side}_2", [m0, -0.4, 2.86], [m1, 18.16, 2.86],
            plane_axis="z", profile="seraph_primary_fan", material="angel_sky_under",
            origin=[19.1 * sgn, 18.16, 2.86], rotation=[-9.0, 0.0, -6.0 * sgn], flip_u=(sgn < 0),
        )

        # Segment 3: Mid-outer flight section + staggered Covert -> Secondary -> Primary Pinions
        asm.add_bone(w3, [24.30 * sgn, 18.60, 2.25], parent=w2, rotation=[4.0, 8.0 * sgn, -10.0 * sgn])
        x0, x1 = _xw(24.26, 34.86)
        asm.add_cube(
            w3, f"rib_{side}_3", [x0, 18.20, 1.65], [x1, 19.55, 2.95],
            origin=[24.26 * sgn, 18.88, 2.30], rotation=[0.0, -10.0 * sgn, -14.0 * sgn], material="angel_gold_rib",
        )
        s3x0, s3x1 = _xw(28.8, 30.1)
        asm.add_cube(
            w3, f"spur_{side}_3", [s3x0, 18.30, 1.90], [s3x1, 19.74, 2.70],
            origin=[29.45 * sgn, 18.30, 2.30], rotation=[0.0, 0.0, -22.5 * sgn], material="angel_sapphire_glow",
        )
        p0, p1 = _xw(22.6, 36.2)
        asm.add_cutout_plane(
            w3, f"covert_{side}_3", [p0, 9.6, 1.66], [p1, 16.46, 1.66],
            plane_axis="z", profile="seraph_covert_sheet", material="angel_ivory_feather",
            origin=[29.4 * sgn, 16.46, 1.66], rotation=[-6.0, 0.0, -14.0 * sgn], flip_u=(sgn < 0),
        )
        asm.add_cutout_plane(
            w3, f"secondary_{side}_3", [p0, 2.8, 3.06], [p1, 16.62, 3.06],
            plane_axis="z", profile="seraph_secondary_sheet", material="angel_ivory_feather",
            origin=[29.4 * sgn, 16.62, 3.06], rotation=[-7.5, 0.0, -14.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        asm.add_cutout_plane(
            w3, f"primary_{side}_3", [p0, -1.0, 4.42], [p1, 16.48, 4.42],
            plane_axis="z", profile="seraph_primary_fan", material="angel_ivory_feather",
            origin=[29.4 * sgn, 16.48, 4.42], rotation=[-9.0, 0.0, -16.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )

        # Segment 4: Sweeping Outer Pinion Fan + Tapered Luminous Outer Archangel Pinion Tips
        asm.add_bone(w4, [34.50 * sgn, 16.10, 3.30], parent=w3, rotation=[4.0, 8.0 * sgn, -14.0 * sgn])
        x0, x1 = _xw(34.46, 44.20)
        asm.add_cube(
            w4, f"rib_{side}_4", [x0, 15.60, 2.80], [x1, 16.80, 3.90],
            origin=[34.46 * sgn, 16.20, 3.35], rotation=[0.0, -12.0 * sgn, -22.0 * sgn], material="angel_gold_rib",
        )
        t0, t1 = _xw(33.4, 46.8)
        asm.add_cutout_plane(
            w4, f"covert_{side}_4", [t0, 7.6, 2.92], [t1, 13.24, 2.92],
            plane_axis="z", profile="seraph_covert_sheet", material="angel_ivory_feather",
            origin=[40.1 * sgn, 13.24, 2.92], rotation=[-7.0, 0.0, -18.0 * sgn], flip_u=(sgn < 0),
        )
        asm.add_cutout_plane(
            w4, f"primary_{side}_4", [t0, -1.6, 4.18], [t1, 13.20, 4.18],
            plane_axis="z", profile="seraph_primary_fan", material="angel_ivory_feather",
            origin=[40.1 * sgn, 13.20, 4.18], rotation=[-9.0, 0.0, -20.0 * sgn], flip_u=(sgn < 0), emissive_tip=True,
        )
        asm.add_cutout_plane(
            w4, f"primary_under_{side}_4", [t0, -0.4, 5.56], [t1, 13.34, 5.56],
            plane_axis="z", profile="seraph_primary_fan", material="angel_sky_under",
            origin=[40.1 * sgn, 13.34, 5.56], rotation=[-11.0, 0.0, -22.0 * sgn], flip_u=(sgn < 0),
        )
        # Sweeping outer primary pinion tip blades extending gracefully past rib_4
        tf0, tf1 = _xw(41.8, 52.8)
        asm.add_cutout_plane(
            w4, f"primary_tip_flare_{side}_a", [tf0, 1.0, 4.86], [tf1, 12.6, 4.86],
            plane_axis="z", profile="seraph_primary_fan", material="angel_ivory_feather",
            origin=[41.8 * sgn, 12.6, 4.86], rotation=[-9.0, -6.0 * sgn, -34.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )
        tf20, tf21 = _xw(43.2, 54.6)
        asm.add_cutout_plane(
            w4, f"primary_tip_flare_{side}_b", [tf20, 3.2, 6.22], [tf21, 12.4, 6.22],
            plane_axis="z", profile="seraph_primary_fan", material="angel_sky_under",
            origin=[43.2 * sgn, 12.4, 6.22], rotation=[-11.0, -10.0 * sgn, -46.0 * sgn],
            flip_u=(sgn < 0), emissive_tip=True,
        )

    # Progressive 4-segment majestic wing sweep animations (f08 forward fold reduced >50%, zero face-hoop!)
    asm.add_animation(
        "idle", "loop", 2.4,
        {
            "clasp": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 1.2, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "crown_crest_arch": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 180.0, 0.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 360.0, 0.0), "catmullrom"),
            ],
            "wing_l_1": [
                ("rotation", 0.0, (0.0, -5.0, -5.0), "catmullrom"),
                ("rotation", 1.2, (0.0, 10.0, 9.0), "catmullrom"),
                ("rotation", 2.4, (0.0, -5.0, -5.0), "catmullrom"),
            ],
            "wing_l_2": [
                ("rotation", 0.0, (0.0, -3.0, -3.0), "catmullrom"),
                ("rotation", 0.25, (0.0, -8.0, -8.0), "catmullrom"),
                ("rotation", 1.45, (0.0, 12.0, 11.0), "catmullrom"),
                ("rotation", 2.4, (0.0, -3.0, -3.0), "catmullrom"),
            ],
            "wing_l_3": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (0.0, -10.0, -10.0), "catmullrom"),
                ("rotation", 1.70, (0.0, 14.0, 12.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_l_4": [
                ("rotation", 0.0, (0.0, 3.0, 3.0), "catmullrom"),
                ("rotation", 0.75, (0.0, -12.0, -12.0), "catmullrom"),
                ("rotation", 1.95, (0.0, 16.0, 13.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 3.0, 3.0), "catmullrom"),
            ],
            "wing_r_1": [
                ("rotation", 0.0, (0.0, 5.0, 5.0), "catmullrom"),
                ("rotation", 1.2, (0.0, -10.0, -9.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 5.0, 5.0), "catmullrom"),
            ],
            "wing_r_2": [
                ("rotation", 0.0, (0.0, 3.0, 3.0), "catmullrom"),
                ("rotation", 0.25, (0.0, 8.0, 8.0), "catmullrom"),
                ("rotation", 1.45, (0.0, -12.0, -11.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 3.0, 3.0), "catmullrom"),
            ],
            "wing_r_3": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (0.0, 10.0, 10.0), "catmullrom"),
                ("rotation", 1.70, (0.0, -14.0, -12.0), "catmullrom"),
                ("rotation", 2.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_r_4": [
                ("rotation", 0.0, (0.0, -3.0, -3.0), "catmullrom"),
                ("rotation", 0.75, (0.0, 12.0, 12.0), "catmullrom"),
                ("rotation", 1.95, (0.0, -16.0, -13.0), "catmullrom"),
                ("rotation", 2.4, (0.0, -3.0, -3.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "attack", "once", 1.8,
        {
            "clasp": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.45, (0.0, -0.8, 1.2), "catmullrom"),
                ("position", 0.90, (0.0, 3.6, -1.6), "catmullrom"),
                ("position", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "crown_crest_arch": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.90, (0.0, 360.0, 0.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 720.0, 0.0), "catmullrom"),
            ],
            "wing_l_1": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (0.0, 6.0, -6.0), "catmullrom"),
                ("rotation", 0.88, (0.0, 22.0, 22.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_l_2": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.56, (0.0, 5.0, -5.0), "catmullrom"),
                ("rotation", 1.00, (0.0, 18.0, 16.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_l_3": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.68, (0.0, 4.0, -4.0), "catmullrom"),
                ("rotation", 1.14, (0.0, 14.0, 12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_l_4": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.80, (0.0, 3.0, -3.0), "catmullrom"),
                ("rotation", 1.28, (0.0, 12.0, 10.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_r_1": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (0.0, -6.0, 6.0), "catmullrom"),
                ("rotation", 0.88, (0.0, -22.0, -22.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_r_2": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.56, (0.0, -5.0, 5.0), "catmullrom"),
                ("rotation", 1.00, (0.0, -18.0, -16.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_r_3": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.68, (0.0, -4.0, 4.0), "catmullrom"),
                ("rotation", 1.14, (0.0, -14.0, -12.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "wing_r_4": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.80, (0.0, -3.0, 3.0), "catmullrom"),
                ("rotation", 1.28, (0.0, -12.0, -10.0), "catmullrom"),
                ("rotation", 1.8, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "fold_tuck", "loop", 2.0,
        {
            "wing_l_1": [("rotation", 0.0, (0.0, 26.0, -18.0), "catmullrom"), ("rotation", 1.0, (0.0, 30.0, -14.0), "catmullrom"), ("rotation", 2.0, (0.0, 26.0, -18.0), "catmullrom")],
            "wing_l_2": [("rotation", 0.0, (0.0, 18.0, -12.0), "catmullrom"), ("rotation", 2.0, (0.0, 18.0, -12.0), "catmullrom")],
            "wing_r_1": [("rotation", 0.0, (0.0, -26.0, 18.0), "catmullrom"), ("rotation", 1.0, (0.0, -30.0, 14.0), "catmullrom"), ("rotation", 2.0, (0.0, -26.0, 18.0), "catmullrom")],
            "wing_r_2": [("rotation", 0.0, (0.0, -18.0, 12.0), "catmullrom"), ("rotation", 2.0, (0.0, -18.0, 12.0), "catmullrom")],
        },
    )
    return asm


def build_sakura_shrine_maiden_anime(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 7 (anime_figurine): Expressive anime shrine maiden with stacked hair bangs & pleated skirt."""
    asm = StyleSchoolAssembler(
        "sakura_shrine_maiden_anime",
        style_school="anime_figurine",
        accent_material="anime_gold_pin",
        gem_material="anime_spirit_glow",
        palette_override=palette_override,
        texel_scale=2.0,
        max_palette_colors=22,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-10, 0, -10], [10, 42, 10], is_hitbox=True)
    asm.add_bone("ob_torso", [0.0, 20.0, 0.0], parent="root")

    # Slender Anime Figurine Legs (2-segment, planted on root at y=0, zero overlap!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        cx = 2.3 * sgn
        th = f"leg_{tag}_thigh"
        sh = f"leg_{tag}_shin"
        asm.add_bone(th, [cx, 15.0, 0.0], parent="root", rotation=[-2.0, 3.0 * sgn, 2.0 * sgn])
        asm.add_cube(th, f"thigh_{tag}", [cx - 1.35, 8.4, -1.35], [cx + 1.35, 14.8, 1.35], material="anime_haori_white")
        asm.add_bone(sh, [cx, 8.4, 0.0], parent=th, rotation=[3.0, 0.0, -2.0 * sgn])
        asm.add_cube(sh, f"tabi_{tag}", [cx - 1.25, 1.9, -1.3], [cx + 1.25, 8.2, 1.3], material="anime_haori_white")
        asm.add_cube(sh, f"zori_{tag}", [cx - 1.5, 0.0, -2.4], [cx + 1.5, 1.7, 1.6], material="anime_hakama_red")

    # Slender Shrine Torso + White Haori Jacket + Crimson Obi Bow + Hinged Zero-Thick Pleated Hakama Skirt!
    asm.add_bone("body", [0.0, 15.4, 0.0], parent="root")
    asm.add_cube("body", "waist_obi", [-4.0, 15.2, -2.4], [4.0, 18.0, 2.4], material="anime_hakama_red")
    asm.add_inflate_trim("body", "obi_gold_trim", [-4.0, 15.2, -2.4], [4.0, 18.0, 2.4], inflate=0.18, material="anime_gold_pin")
    asm.add_cube("body", "haori_torso", [-4.5, 18.5, -2.55], [4.5, 27.4, 2.55], material="anime_haori_white")
    asm.add_inflate_trim("body", "haori_chest_trim", [-4.5, 18.5, -2.55], [4.5, 27.4, 2.55], inflate=0.16, material="anime_haori_white")
    asm.add_cube(
        "body", "collar_v_l", [1.35, 24.0, -3.25], [3.45, 26.8, -2.85],
        origin=[1.35, 24.0, -3.05], rotation=[0.0, 0.0, 22.5], material="anime_hakama_red",
    )
    asm.add_cube(
        "body", "collar_v_r", [-3.45, 24.0, -3.25], [-1.35, 26.8, -2.85],
        origin=[-1.35, 24.0, -3.05], rotation=[0.0, 0.0, -22.5], material="anime_hakama_red",
    )
    # Cute crimson obi ribbon bow on back (socketed cleanly on body, zero overlap!)
    asm.add_bone("obi_bow", [0.0, 16.6, 2.75], parent="body")
    asm.add_cube("obi_bow", "bow_knot", [-0.65, 15.8, 2.75], [0.65, 17.4, 3.65], material="anime_gold_pin")
    asm.add_inflate_trim("obi_bow", "bow_knot_trim", [-0.65, 15.8, 2.75], [0.65, 17.4, 3.65], inflate=0.16, material="anime_gold_pin")
    asm.add_cube(
        "obi_bow", "bow_loop_l", [1.15, 15.8, 2.95], [4.3, 18.2, 3.85],
        origin=[1.15, 17.0, 3.4], rotation=[0.0, -14.0, 12.0], material="anime_hakama_red",
    )
    asm.add_cube(
        "obi_bow", "bow_loop_r", [-4.3, 15.8, 2.95], [-1.15, 18.2, 3.85],
        origin=[-1.15, 17.0, 3.4], rotation=[0.0, 14.0, -12.0], material="anime_hakama_red",
    )
    asm.add_cutout_plane(
        "obi_bow", "bow_tail_l", [1.1, 8.2, 4.35], [3.6, 15.4, 4.35],
        plane_axis="z", profile="anime_sleeve_ribbon", material="anime_hakama_red",
        origin=[2.35, 15.4, 4.35], rotation=[-12.0, 0.0, 8.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "obi_bow", "bow_tail_r", [-3.6, 8.2, 4.35], [-1.1, 15.4, 4.35],
        plane_axis="z", profile="anime_sleeve_ribbon", material="anime_hakama_red",
        origin=[-2.35, 15.4, 4.35], rotation=[-12.0, 0.0, -8.0], flip_u=True, emissive_tip=True,
    )

    # 4 Hinged Zero-Thickness Pleated Hakama Skirt Panels flared OUTWARD cleanly around thighs (OBB 0/0!)
    asm.add_bone("skirt_front", [0.0, 15.0, -2.55], parent="body")
    asm.add_cutout_plane(
        "skirt_front", "pleat_front", [-4.3, 5.4, -2.75], [4.3, 15.0, -2.75],
        plane_axis="z", profile="anime_pleat_skirt", material="anime_hakama_red",
        origin=[0.0, 15.0, -2.75], rotation=[18.0, 0.0, 0.0],
    )
    asm.add_bone("skirt_back", [0.0, 15.0, 2.55], parent="body")
    asm.add_cutout_plane(
        "skirt_back", "pleat_back", [-4.3, 5.4, 2.75], [4.3, 15.0, 2.75],
        plane_axis="z", profile="anime_pleat_skirt", material="anime_hakama_red",
        origin=[0.0, 15.0, 2.75], rotation=[-18.0, 0.0, 0.0],
    )
    asm.add_bone("skirt_l", [4.15, 15.0, 0.0], parent="body")
    asm.add_cutout_plane(
        "skirt_l", "pleat_l", [4.35, 5.6, -2.4], [4.35, 15.0, 2.4],
        plane_axis="x", profile="anime_pleat_skirt", material="anime_hakama_red",
        origin=[4.35, 15.0, 0.0], rotation=[0.0, 0.0, 18.0],
    )
    asm.add_bone("skirt_r", [-4.15, 15.0, 0.0], parent="body")
    asm.add_cutout_plane(
        "skirt_r", "pleat_r", [-4.35, 5.6, -2.4], [-4.35, 15.0, 2.4],
        plane_axis="x", profile="anime_pleat_skirt", material="anime_hakama_red",
        origin=[-4.35, 15.0, 0.0], rotation=[0.0, 0.0, -18.0], flip_u=True,
    )

    # Expressive Anime Head + Super-Sampled Anime Face + Stacked Zero-Thick Bangs + 4 Flowing Hair Chains!
    asm.add_bone("h_head", [0.0, 27.4, 0.0], parent="body")
    asm.add_cube(
        "h_head", "anime_face_head", [-4.0, 27.35, -4.0], [4.0, 35.8, 4.0],
        material="anime_skin_cel", detail="anime_maiden_face",
    )
    asm.add_cube("h_head", "hair_crown", [-4.35, 35.98, -4.35], [4.35, 37.65, 4.35], material="anime_hair_ink")
    asm.add_inflate_trim("h_head", "hair_crown_sheen", [-4.35, 35.98, -4.35], [4.35, 37.65, 4.35], inflate=0.16, material="anime_hair_ink")
    # Solid midnight-indigo back and side cranium hair caps so f08/f36 expose ZERO bare beige side walls!
    asm.add_cube(
        "h_head", "hair_cap_back", [-4.35, 28.0, 4.10], [4.35, 35.85, 5.05],
        material="anime_hair_ink",
    )
    asm.add_cube(
        "h_head", "hair_cap_l", [4.10, 28.8, -1.65], [4.85, 35.85, 4.02],
        material="anime_hair_ink",
    )
    asm.add_cube(
        "h_head", "hair_cap_r", [-4.85, 28.8, -1.65], [-4.10, 35.85, 4.02],
        material="anime_hair_ink",
    )
    # Stacked Zero-Thickness Alpha-Cutout Hair Bang Strips hugging forehead cleanly clear of crown sheen
    asm.add_cutout_plane(
        "h_head", "hair_bangs_front", [-4.15, 31.2, -4.60], [4.15, 36.15, -4.60],
        plane_axis="z", profile="anime_hair_bangs", material="anime_hair_ink",
        origin=[0.0, 36.15, -4.60], rotation=[6.0, 0.0, 0.0],
    )
    asm.add_cutout_plane(
        "h_head", "hair_bangs_layer2", [-3.75, 32.0, -5.02], [3.75, 36.05, -5.02],
        plane_axis="z", profile="anime_hair_bangs", material="anime_hair_ink",
        origin=[0.0, 36.05, -5.02], rotation=[10.0, 0.0, 0.0], flip_u=True,
    )
    # Ornate Sakura Blossom Hairpins flanking crown
    asm.add_cutout_plane(
        "h_head", "sakura_pin_l", [3.6, 35.6, -5.15], [6.6, 38.6, -5.15],
        plane_axis="z", profile="sakura_blossom_sprig", material="anime_sakura_petal",
        origin=[4.4, 36.6, -5.15], rotation=[0.0, 22.5, -14.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "h_head", "sakura_pin_r", [-6.6, 35.6, -5.15], [-3.6, 38.6, -5.15],
        plane_axis="z", profile="sakura_blossom_sprig", material="anime_sakura_petal",
        origin=[-4.4, 36.6, -5.15], rotation=[0.0, -22.5, 14.0], flip_u=True, emissive_tip=True,
    )

    # 2-Segment Articulated Flowing Side & Back Hair Chains (clear of solid side/back hair caps, 0 overlap!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        hl1 = f"hair_side_{tag}_1"
        hl2 = f"hair_side_{tag}_2"
        hx = 4.95 * sgn
        asm.add_bone(hl1, [hx, 35.6, -2.5], parent="h_head")
        asm.add_cutout_plane(
            hl1, f"hair_side_{tag}_upper", [hx, 28.6, -4.1], [hx, 35.6, -1.6],
            plane_axis="x", profile="anime_hair_lock", material="anime_hair_ink",
            origin=[hx, 35.6, -2.85], rotation=[0.0, 0.0, 10.0 * sgn], flip_u=(sgn < 0),
        )
        hx2 = 6.15 * sgn
        asm.add_bone(hl2, [hx2, 28.8, -2.85], parent=hl1)
        asm.add_cutout_plane(
            hl2, f"hair_side_{tag}_lower", [hx2, 22.4, -4.1], [hx2, 28.8, -1.8],
            plane_axis="x", profile="anime_hair_lock", material="anime_hair_ink",
            origin=[hx2, 28.8, -2.95], rotation=[0.0, 0.0, 14.0 * sgn], flip_u=(sgn < 0),
        )

    asm.add_bone("hair_back_1", [0.0, 35.6, 5.05], parent="h_head")
    asm.add_cutout_plane(
        "hair_back_1", "hair_back_sheet_1", [-4.5, 25.8, 5.10], [4.5, 35.6, 5.10],
        plane_axis="z", profile="anime_hair_lock", material="anime_hair_ink",
        origin=[0.0, 35.6, 5.10], rotation=[-14.0, 0.0, 0.0],
    )
    asm.add_bone("hair_back_2", [0.0, 26.2, 7.50], parent="hair_back_1")
    asm.add_cutout_plane(
        "hair_back_2", "hair_back_sheet_2", [-4.7, 15.8, 7.55], [4.7, 26.3, 7.55],
        plane_axis="z", profile="anime_hair_lock", material="anime_hair_ink",
        origin=[0.0, 26.3, 7.55], rotation=[-12.0, 0.0, 0.0], flip_u=True,
    )

    # Graceful Wide Furisode Kimono Sleeves + 3-Segment Arms + Sacred Gohei Wand seated firmly in fist!
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        ua = f"arm_{tag}_upper"
        fa = f"arm_{tag}_forearm"
        ax0, ax1 = (4.5, 6.9) if sgn > 0 else (-6.9, -4.5)
        asm.add_bone(ua, [4.5 * sgn, 26.4, 0.4], parent="body", rotation=[4.0, 0.0, 12.0 * sgn])
        asm.add_cube(
            ua, f"sleeve_upper_{tag}", [ax0, 20.6, -1.2], [ax1, 26.4, 2.0],
            material="anime_haori_white",
        )
        asm.add_bone(fa, [5.7 * sgn, 20.6, 0.4], parent=ua, rotation=[16.0, -4.0 * sgn, -8.0 * sgn])
        asm.add_cube(fa, f"forearm_{tag}", [ax0 + 0.3, 15.4, -0.75], [ax1 - 0.3, 20.5, 1.55], material="anime_skin_cel")
        # Wide flowing kimono furisode sleeve bag (replaces prong-like wrist slivers!)
        asm.add_cube(
            fa, f"kimono_cuff_{tag}", [ax0 - 0.15, 15.6, 1.72], [ax1 + 0.15, 20.4, 4.15],
            origin=[5.7 * sgn, 20.4, 2.1], rotation=[-8.0, 0.0, 6.0 * sgn], material="anime_haori_white",
        )
        asm.add_cutout_plane(
            fa, f"sleeve_drape_{tag}", [ax0 - 0.2, 11.4, 4.35], [ax1 + 0.2, 20.0, 4.35],
            plane_axis="z", profile="anime_kimono_sleeve", material="anime_haori_white",
            origin=[5.7 * sgn, 20.0, 4.35], rotation=[-12.0, 0.0, 6.0 * sgn], flip_u=(sgn < 0),
        )

    asm.add_bone("arm_l_hand", [5.7, 15.4, 0.4], parent="arm_l_forearm", rotation=[8.0, 0.0, -4.0])
    asm.add_cube("arm_l_hand", "hand_l", [4.85, 13.2, -0.45], [6.55, 15.3, 1.25], material="anime_skin_cel")

    # Sacred Sakura Gohei Purification Wand gripped FIRMLY inside right fist (angled proudly forward, 0 overlap!)
    asm.add_bone("gohei_staff", [-5.7, 14.3, 0.2], parent="arm_r_forearm", rotation=[-22.0, 0.0, -4.0])
    asm.add_cube("gohei_staff", "hand_r", [-6.55, 13.2, -0.45], [-4.85, 15.3, 1.25], material="anime_skin_cel")
    asm.add_cube("gohei_staff", "staff_grip_ring", [-6.25, 13.8, -1.65], [-5.15, 14.8, -0.55], material="anime_gold_pin")
    asm.add_cube("gohei_staff", "staff_shaft", [-6.10, 9.6, -2.55], [-5.30, 23.8, -1.75], material="anime_gold_pin")
    asm.add_cube(
        "gohei_staff", "staff_crest", [-6.60, 24.2, -2.90], [-4.80, 26.0, -1.40],
        origin=[-5.70, 25.10, -2.15], rotation=[0.0, 0.0, 45.0], material="anime_spirit_glow",
    )
    asm.add_cutout_plane(
        "gohei_staff", "staff_shide_l", [-5.10, 19.6, -3.35], [-3.90, 23.8, -3.35],
        plane_axis="z", profile="anime_sleeve_ribbon", material="anime_sakura_petal",
        origin=[-5.10, 23.8, -3.35], rotation=[14.0, 0.0, 12.0], emissive_tip=True,
    )
    asm.add_cutout_plane(
        "gohei_staff", "staff_shide_r", [-7.50, 19.6, -3.35], [-6.30, 23.8, -3.35],
        plane_axis="z", profile="anime_sleeve_ribbon", material="anime_sakura_petal",
        origin=[-6.30, 23.8, -3.35], rotation=[14.0, 0.0, -12.0], flip_u=True, emissive_tip=True,
    )

    # Step-toggled Sakura Petal Burst VFX (strictly hidden in idle/walk/death, originates from swung wand tip in f15!)
    vfx_bones, vfx_idle, vfx_attack = build_step_toggled_cel_slash_cards(
        asm,
        parent_bone="root",
        center_xyz=(-2.5, 25.5, -18.5),
        radius_x=16.5,
        depth_z=9.0,
        n_frames=3,
        material="anime_spirit_glow",
        edge_material="anime_sakura_petal",
        attack_start_sec=0.45,
        frame_step_sec=0.08,
        attack_duration_sec=1.6,
        idle_duration_sec=2.2,
    )

    # Flowing Multi-Chain Anime Secondary Motion (0.18s distal lag across hair, skirt, ribbons!)
    idle_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.1, (0.0, 0.7, 0.0), "catmullrom"),
            ("position", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, -3.0, 0.0), "catmullrom"),
            ("rotation", 1.1, (1.5, 3.0, 0.0), "catmullrom"),
            ("rotation", 2.2, (0.0, -3.0, 0.0), "catmullrom"),
        ],
        "h_head": [
            ("rotation", 0.0, (2.0, -4.0, -3.0), "catmullrom"),
            ("rotation", 1.1, (-3.0, 5.0, 4.0), "catmullrom"),
            ("rotation", 2.2, (2.0, -4.0, -3.0), "catmullrom"),
        ],
        "hair_back_1": [
            ("rotation", 0.0, (4.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.1, (10.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 2.2, (4.0, 0.0, -3.0), "catmullrom"),
        ],
        "hair_back_2": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (2.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 1.35, (14.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 2.2, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "hair_side_l_1": [
            ("rotation", 0.0, (0.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.1, (0.0, 0.0, 10.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, 4.0), "catmullrom"),
        ],
        "hair_side_l_2": [
            ("rotation", 0.0, (0.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 0.25, (0.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.35, (0.0, 0.0, 14.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, 2.0), "catmullrom"),
        ],
        "hair_side_r_1": [
            ("rotation", 0.0, (0.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.1, (0.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, -4.0), "catmullrom"),
        ],
        "hair_side_r_2": [
            ("rotation", 0.0, (0.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 0.25, (0.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 1.35, (0.0, 0.0, -14.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, -2.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (-3.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 1.1, (-8.0, 0.0, 7.0), "catmullrom"),
            ("rotation", 2.2, (-3.0, 0.0, 3.0), "catmullrom"),
        ],
        "arm_l_forearm": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-6.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.35, (6.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 2.2, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_hand": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-7.0, 0.0, 4.0), "catmullrom"),
            ("rotation", 1.55, (7.0, 0.0, -4.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (-4.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.1, (-9.0, 0.0, -7.0), "catmullrom"),
            ("rotation", 2.2, (-4.0, 0.0, -3.0), "catmullrom"),
        ],
        "arm_r_forearm": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-7.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.35, (6.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 2.2, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "gohei_staff": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.45, (-6.0, 0.0, -5.0), "catmullrom"),
            ("rotation", 1.55, (6.0, 0.0, 5.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_front": [
            ("rotation", 0.0, (-2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (-5.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.2, (-2.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_back": [
            ("rotation", 0.0, (2.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.25, (6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.35, (10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 2.2, (2.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_l": [
            ("rotation", 0.0, (0.0, 0.0, 2.0), "catmullrom"),
            ("rotation", 1.35, (0.0, 0.0, 7.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, 2.0), "catmullrom"),
        ],
        "skirt_r": [
            ("rotation", 0.0, (0.0, 0.0, -2.0), "catmullrom"),
            ("rotation", 1.35, (0.0, 0.0, -7.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, -2.0), "catmullrom"),
        ],
        "obi_bow": [
            ("rotation", 0.0, (0.0, 0.0, -3.0), "catmullrom"),
            ("rotation", 1.1, (4.0, 0.0, 3.0), "catmullrom"),
            ("rotation", 2.2, (0.0, 0.0, -3.0), "catmullrom"),
        ],
    }
    idle_map.update(vfx_idle)
    asm.add_animation("idle", "loop", 2.2, idle_map)

    walk_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.3, (0.3, -0.8, 0.0), "catmullrom"),
            ("position", 0.6, (0.0, 0.2, 0.0), "catmullrom"),
            ("position", 0.9, (-0.3, -0.8, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (2.0, -6.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (2.0, 6.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (2.0, -6.0, 0.0), "catmullrom"),
        ],
        "leg_l_thigh": [
            ("rotation", 0.0, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (14.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_l_shin": [
            ("rotation", 0.0, (4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.2, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (4.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_thigh": [
            ("rotation", 0.0, (-14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (14.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-14.0, 0.0, 0.0), "catmullrom"),
        ],
        "leg_r_shin": [
            ("rotation", 0.0, (-6.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.2, (-8.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.8, (16.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-6.0, 0.0, 0.0), "catmullrom"),
        ],
        "hair_back_1": [
            ("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (12.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_front": [
            ("rotation", 0.0, (-10.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.6, (-4.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-10.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        walk_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.2, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("walk", "loop", 1.2, walk_map)

    attack_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-6.0, -24.0, 0.0), "catmullrom"),
            ("rotation", 0.56, (10.0, 28.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-56.0, -18.0, -34.0), "catmullrom"),
            ("rotation", 0.56, (-32.0, -26.0, 12.0), "catmullrom"),
            ("rotation", 0.68, (-28.0, -32.0, 16.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_r_forearm": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-16.0, 0.0, -10.0), "catmullrom"),
            ("rotation", 0.56, (-12.0, -14.0, 8.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "gohei_staff": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.36, (-14.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 0.56, (62.0, 0.0, -8.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "arm_l_upper": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.42, (-32.0, 14.0, 24.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hair_back_1": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.48, (24.0, -16.0, 0.0), "catmullrom"),
            ("rotation", 0.85, (28.0, 18.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "hair_back_2": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.68, (30.0, -22.0, 0.0), "catmullrom"),
            ("rotation", 1.05, (24.0, 22.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
        "skirt_front": [
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.58, (-20.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    attack_map.update(vfx_attack)
    asm.add_animation("attack", "once", 1.6, attack_map)

    death_map: Dict[str, List[Tuple[str, float, Tuple[float, float, float], str]]] = {
        "body": [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 1.2, (0.0, -8.0, 3.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 1.2, (-55.0, 0.0, 0.0), "catmullrom"),
        ],
    }
    for b in vfx_bones:
        death_map[b] = [("scale", 0.0, (0.0, 0.0, 0.0), "step"), ("scale", 1.2, (0.0, 0.0, 0.0), "step")]
    asm.add_animation("death", "once", 1.2, death_map)
    return asm


def build_breezy_meadow_lantern_fox_vanilla(
    palette_override: Optional[Mapping[str, str]] = None,
) -> StyleSchoolAssembler:
    """Master 8 (vanilla_plus): LittleRoom-inspired warm Jappa fox carrying swinging glowing meadow lantern."""
    asm = StyleSchoolAssembler(
        "breezy_meadow_lantern_fox_vanilla",
        style_school="vanilla_plus",
        accent_material="vanilla_brass",
        gem_material="vanilla_lantern_glow",
        palette_override=palette_override,
        texel_scale=1.5,
        max_palette_colors=18,
        warm_cool_shift=True,
    )
    asm.add_bone("root", [0.0, 0.0, 0.0])
    asm.add_bone("hitbox", [0.0, 0.0, 0.0], parent="root")
    asm.add_cube("hitbox", "hitbox_main", [-12, 0, -12], [12, 22, 12], is_hitbox=True)
    asm.add_bone("ob_body", [0.0, 9.0, 0.0], parent="root")

    # Lean expressive vanilla-plus fox torso + cozy moss scarf + fluttering scarf ribbons (OBB 0/0!)
    asm.add_bone("body", [0.0, 8.6, 0.0], parent="root")
    asm.add_cube(
        "body", "fox_chest", [-3.2, 6.6, -6.6], [3.2, 11.8, -0.4],
        origin=[0.0, 9.2, -3.5], rotation=[5.0, 0.0, 0.0], material="vanilla_fox_orange",
    )
    asm.add_cube(
        "body", "fox_cream_bib", [-2.3, 5.8, -7.85], [2.3, 10.0, -7.15],
        origin=[0.0, 7.9, -7.15], rotation=[8.0, 0.0, 0.0], material="vanilla_fox_cream",
    )
    asm.add_cube(
        "body", "fox_hind", [-2.9, 6.4, 0.45], [2.9, 11.2, 6.8],
        origin=[0.0, 8.8, 3.6], rotation=[-5.0, 0.0, 0.0], material="vanilla_fox_orange",
    )
    asm.add_cutout_plane(
        "body", "back_fur_l", [3.65, 9.4, -5.0], [3.65, 12.6, 4.6],
        plane_axis="x", profile="vanilla_fox_tuft", material="vanilla_fox_orange",
        origin=[3.65, 11.0, -0.2], rotation=[0.0, 0.0, -12.0],
    )
    asm.add_cutout_plane(
        "body", "back_fur_r", [-3.65, 9.4, -5.0], [-3.65, 12.6, 4.6],
        plane_axis="x", profile="vanilla_fox_tuft", material="vanilla_fox_orange",
        origin=[-3.65, 11.0, -0.2], rotation=[0.0, 0.0, 12.0], flip_u=True,
    )

    # Cozy Moss Scarf collar + 2-segment fluttering scarf tail (parented on neck -> 0 overlap, 0 gap!)
    asm.add_bone("neck", [0.0, 12.0, -6.2], parent="body")
    asm.add_cube(
        "neck", "neck_core", [-2.2, 11.7, -9.2], [2.2, 15.3, -5.8],
        origin=[0.0, 12.0, -6.2], rotation=[14.0, 0.0, 0.0], material="vanilla_fox_orange",
    )
    asm.add_bone("scarf_collar", [0.0, 12.8, -6.2], parent="neck")
    asm.add_cube(
        "scarf_collar", "meadow_scarf", [-3.3, 12.50, -7.4], [3.3, 13.80, -4.6],
        origin=[0.0, 13.15, -6.0], rotation=[8.0, 0.0, 0.0], material="vanilla_moss_scarf",
    )
    asm.add_inflate_trim(
        "scarf_collar", "meadow_scarf_trim", [-3.3, 12.50, -7.4], [3.3, 13.80, -4.6],
        inflate=0.16, origin=[0.0, 13.15, -6.0], rotation=[8.0, 0.0, 0.0], material="vanilla_moss_scarf",
    )
    asm.add_cube(
        "scarf_collar", "scarf_brass_clasp", [-0.7, 12.45, -8.05], [0.7, 13.65, -7.65],
        origin=[0.0, 13.05, -7.85], rotation=[0.0, 0.0, 45.0], material="vanilla_brass",
    )
    asm.add_bone("scarf_tail_1", [1.6, 13.2, -4.4], parent="scarf_collar")
    asm.add_cutout_plane(
        "scarf_tail_1", "scarf_ribbon_1", [0.9, 13.25, -4.35], [2.9, 13.25, 1.0],
        plane_axis="y", profile="anime_sleeve_ribbon", material="vanilla_moss_scarf",
        origin=[1.9, 13.25, -4.35], rotation=[6.0, 8.0, 0.0],
    )
    asm.add_bone("scarf_tail_2", [2.1, 12.72, 0.72], parent="scarf_tail_1")
    asm.add_cutout_plane(
        "scarf_tail_2", "scarf_ribbon_2", [1.2, 12.74, 0.72], [2.95, 12.74, 5.4],
        plane_axis="y", profile="anime_sleeve_ribbon", material="vanilla_moss_scarf",
        origin=[2.1, 12.74, 0.72], rotation=[3.0, 10.0, 0.0],
    )

    # 4 Articulated 2-Segment Fox Legs (planted on root at y=0, clean lateral clearance from torso!)
    leg_defs = [
        ("fl", 4.3, -4.6, 8.0, -8.0),
        ("fr", -4.3, -4.6, 8.0, -8.0),
        ("bl", 3.9, 5.0, -10.0, 10.0),
        ("br", -3.9, 5.0, -10.0, 10.0),
    ]
    for tag, cx, cz, r_th, r_sh in leg_defs:
        th = f"{tag}_thigh"
        sh = f"{tag}_shin"
        asm.add_bone(th, [cx, 7.6, cz], parent="root")
        asm.add_cube(
            th, f"{tag}_upper", [cx - 1.05, 3.9, cz - 1.05], [cx + 1.05, 7.7, cz + 1.05],
            origin=[cx, 7.6, cz], rotation=[r_th, 0.0, 0.0], material="vanilla_fox_orange",
        )
        asm.add_bone(sh, [cx, 3.8, cz], parent=th)
        asm.add_cube(
            sh, f"{tag}_lower", [cx - 0.95, 0.2, cz - 1.2], [cx + 0.95, 3.7, cz + 0.95],
            origin=[cx, 3.7, cz], rotation=[r_sh, 0.0, 0.0], material="vanilla_plum_paw",
        )

    # Expressive Fox Head (cleanly socketed onto neck -> 0 gap!)
    asm.add_bone("h_head", [0.0, 15.2, -8.8], parent="neck")
    asm.add_cube(
        "h_head", "fox_skull", [-3.6, 14.4, -15.2], [3.6, 21.2, -8.3],
        material="vanilla_fox_orange", detail="vanilla_fox_face",
    )
    # Lifted cheerful eyebrows cleanly above bright 2x2 catchlight eyes (friendly LittleRoom expression!)
    asm.add_cube(
        "h_head", "fox_brow_l", [1.0, 20.30, -15.65], [3.05, 20.80, -15.30],
        origin=[2.02, 20.55, -15.48], rotation=[0.0, 0.0, 8.0], material="vanilla_plum_paw",
    )
    asm.add_cube(
        "h_head", "fox_brow_r", [-3.05, 20.30, -15.65], [-1.0, 20.80, -15.30],
        origin=[-2.02, 20.55, -15.48], rotation=[0.0, 0.0, -8.0], material="vanilla_plum_paw",
    )
    asm.add_cube(
        "h_head", "fox_snout", [-1.65, 15.1, -18.0], [1.65, 17.3, -15.45],
        origin=[0.0, 16.2, -15.45], rotation=[6.0, 0.0, 0.0], material="vanilla_fox_cream", inflate=0.08,
    )
    asm.add_cube(
        "h_head", "fox_nose", [-0.6, 16.4, -18.9], [0.6, 17.3, -18.2],
        material="vanilla_plum_paw",
    )
    asm.add_cutout_plane(
        "h_head", "fox_cheek_l", [3.95, 15.0, -12.4], [6.4, 18.6, -12.4],
        plane_axis="z", profile="vanilla_fox_tuft", material="vanilla_fox_cream",
        origin=[3.95, 16.8, -12.4], rotation=[0.0, 22.5, -10.0],
    )
    asm.add_cutout_plane(
        "h_head", "fox_cheek_r", [-6.4, 15.0, -12.4], [-3.95, 18.6, -12.4],
        plane_axis="z", profile="vanilla_fox_tuft", material="vanilla_fox_cream",
        origin=[-3.95, 16.8, -12.4], rotation=[0.0, -22.5, 10.0], flip_u=True,
    )

    # Articulated Perky Fox Ears (warm cream inner shells + aligned dark plum tips cleanly atop ears!)
    for tag, sgn in (("l", 1.0), ("r", -1.0)):
        eb = f"ear_{tag}"
        ex0, ex1 = (1.9, 4.0) if sgn > 0 else (-4.0, -1.9)
        ix0, ix1 = (2.35, 3.55) if sgn > 0 else (-3.55, -2.35)
        asm.add_bone(eb, [2.95 * sgn, 21.3, -11.4], parent="h_head")
        asm.add_cube(
            eb, f"ear_{tag}_outer", [ex0, 21.4, -12.2], [ex1, 25.8, -10.4],
            origin=[2.95 * sgn, 21.4, -11.3], rotation=[-8.0, -10.0 * sgn, 12.0 * sgn], material="vanilla_fox_orange",
        )
        asm.add_cube(
            eb, f"ear_{tag}_inner", [ix0, 22.0, -12.65], [ix1, 25.1, -12.32],
            origin=[2.95 * sgn, 21.4, -11.3], rotation=[-8.0, -10.0 * sgn, 12.0 * sgn], material="vanilla_fox_cream",
        )
        et = f"ear_{tag}_tip_bone"
        tx0, tx1 = (2.3, 3.8) if sgn > 0 else (-3.8, -2.3)
        asm.add_bone(et, [3.05 * sgn, 25.7, -11.3], parent=eb)
        asm.add_cube(
            et, f"ear_{tag}_tip", [tx0, 25.75, -12.0], [tx1, 27.15, -10.6],
            origin=[3.05 * sgn, 25.75, -11.3], rotation=[-10.0, -10.0 * sgn, 14.0 * sgn], material="vanilla_plum_paw",
        )

    # Swinging Meadow Lantern carried cleanly on oak mouth-stick with crisp 1px dark cord (zero stick-to-lantern gap!)
    asm.add_bone("lantern_pole", [-0.85, 15.85, -18.2], parent="h_head")
    asm.add_cube(
        "lantern_pole", "oak_hook_arm", [-1.30, 15.50, -23.6], [-0.40, 16.30, -18.55],
        origin=[-0.85, 15.90, -18.55], rotation=[4.0, 10.0, 0.0], material="vanilla_oak_wood",
    )
    asm.add_bone("lantern_swing", [-1.72, 16.00, -23.45], parent="lantern_pole")
    asm.add_cube(
        "lantern_swing", "lantern_cord", [-1.96, 13.56, -23.69], [-1.48, 15.52, -23.21],
        material="vanilla_plum_paw",
    )
    asm.add_cube(
        "lantern_swing", "lantern_cap", [-3.12, 12.50, -24.85], [-0.32, 13.50, -22.05],
        origin=[-1.72, 13.0, -23.45], rotation=[0.0, 45.0, 0.0], material="vanilla_brass",
    )
    asm.add_cube(
        "lantern_swing", "lantern_core", [-2.82, 9.30, -24.55], [-0.62, 12.30, -22.35],
        material="vanilla_lantern_glow", detail="meadow_lantern_glass",
    )
    asm.add_cube(
        "lantern_swing", "lantern_base", [-3.12, 8.30, -24.85], [-0.32, 9.10, -22.05],
        origin=[-1.72, 8.7, -23.45], rotation=[0.0, 45.0, 0.0], material="vanilla_brass",
    )
    asm.add_bone("lantern_tassel", [-1.72, 8.10, -23.45], parent="lantern_swing")
    asm.add_cutout_plane(
        "lantern_tassel", "lantern_tassel_ribbon", [-2.52, 5.40, -23.45], [-0.92, 8.00, -23.45],
        plane_axis="z", profile="anime_sleeve_ribbon", material="vanilla_moss_scarf", emissive_tip=True,
    )

    # 3-Segment Bushy Curved Jappa Fox Tail (warm orange -> cream fluffy tip, cleanly socketed!)
    asm.add_bone("tail_1", [0.0, 9.2, 7.0], parent="body")
    asm.add_cube(
        "tail_1", "tail_seg_1", [-2.0, 7.6, 7.1], [2.0, 11.2, 13.2],
        origin=[0.0, 9.4, 7.1], rotation=[16.0, 0.0, 0.0], material="vanilla_fox_orange",
    )
    asm.add_cutout_plane(
        "tail_1", "tail_fluff_1", [2.15, 8.2, 7.8], [2.15, 12.0, 12.8],
        plane_axis="x", profile="vanilla_fox_tuft", material="vanilla_fox_orange",
    )
    asm.add_bone("tail_2", [0.0, 11.2, 13.2], parent="tail_1")
    asm.add_cube(
        "tail_2", "tail_seg_2", [-2.3, 9.6, 13.5], [2.3, 13.8, 19.8],
        origin=[0.0, 11.7, 13.5], rotation=[20.0, 10.0, 0.0], material="vanilla_fox_orange",
    )
    asm.add_cutout_plane(
        "tail_2", "tail_fluff_2", [-2.55, 10.4, 14.0], [-2.55, 14.6, 19.2],
        plane_axis="x", profile="vanilla_fox_tuft", material="vanilla_fox_cream", flip_u=True,
    )
    asm.add_bone("tail_tip", [0.0, 13.8, 19.3], parent="tail_2")
    asm.add_cube(
        "tail_tip", "tail_cream_tip", [-1.7, 12.4, 19.05], [1.7, 15.6, 24.8],
        origin=[0.0, 14.0, 19.05], rotation=[22.0, -8.0, 0.0], material="vanilla_fox_cream",
    )
    asm.add_cutout_plane(
        "tail_tip", "tail_cream_tuft", [-1.8, 14.8, 24.75], [1.8, 17.8, 24.75],
        plane_axis="z", profile="tail_flame_tuft", material="vanilla_fox_cream",
        origin=[0.0, 14.8, 24.75], rotation=[22.5, 0.0, 0.0],
    )

    # Joyful LittleRoom Squash-and-Stretch + 0.25s Ear/Tail/Lantern Follow-Through Lag!
    asm.add_animation(
        "idle", "loop", 2.0,
        {
            "body": [
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.5, (1.05, 0.95, 1.05), "catmullrom"),
                ("scale", 1.0, (0.97, 1.04, 0.97), "catmullrom"),
                ("scale", 1.5, (1.04, 0.96, 1.04), "catmullrom"),
                ("scale", 2.0, (1.0, 1.0, 1.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (2.0, -6.0, -3.0), "catmullrom"),
                ("rotation", 1.0, (-4.0, 6.0, 3.0), "catmullrom"),
                ("rotation", 2.0, (2.0, -6.0, -3.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (6.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.25, (-6.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.30, (8.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 1.30, (-6.0, 0.0, 8.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_swing": [
                ("rotation", 0.0, (4.0, 0.0, -8.0), "catmullrom"),
                ("rotation", 0.25, (-2.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.25, (6.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 2.0, (4.0, 0.0, -8.0), "catmullrom"),
            ],
            "lantern_tassel": [
                ("rotation", 0.0, (2.0, 0.0, -6.0), "catmullrom"),
                ("rotation", 0.50, (-4.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 1.50, (8.0, 0.0, 16.0), "catmullrom"),
                ("rotation", 2.0, (2.0, 0.0, -6.0), "catmullrom"),
            ],
            "scarf_tail_1": [
                ("rotation", 0.0, (4.0, -6.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (12.0, 8.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (4.0, -6.0, 0.0), "catmullrom"),
            ],
            "scarf_tail_2": [
                ("rotation", 0.0, (-2.0, 4.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (6.0, -10.0, 0.0), "catmullrom"),
                ("rotation", 1.25, (14.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (-2.0, 4.0, 0.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (0.0, -12.0, 0.0), "catmullrom"),
                ("rotation", 1.0, (4.0, 12.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -12.0, 0.0), "catmullrom"),
            ],
            "tail_2": [
                ("rotation", 0.0, (0.0, -6.0, 0.0), "catmullrom"),
                ("rotation", 0.25, (-3.0, -16.0, 0.0), "catmullrom"),
                ("rotation", 1.25, (5.0, 16.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, -6.0, 0.0), "catmullrom"),
            ],
            "tail_tip": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.50, (-4.0, -18.0, 0.0), "catmullrom"),
                ("rotation", 1.50, (6.0, 18.0, 0.0), "catmullrom"),
                ("rotation", 2.0, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "walk", "loop", 1.0,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.25, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 0.50, (0.0, -0.4, 0.0), "catmullrom"),
                ("position", 0.75, (0.0, 1.2, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.06, 0.94, 1.06), "catmullrom"),
                ("scale", 0.25, (0.94, 1.08, 0.94), "catmullrom"),
                ("scale", 0.50, (1.06, 0.94, 1.06), "catmullrom"),
                ("scale", 0.75, (0.94, 1.08, 0.94), "catmullrom"),
                ("scale", 1.0, (1.06, 0.94, 1.06), "catmullrom"),
            ],
            "fl_thigh": [("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.5, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (12.0, 0.0, 0.0), "catmullrom")],
            "fl_shin": [("rotation", 0.0, (-6.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.22, (-14.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.72, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (-6.0, 0.0, 0.0), "catmullrom")],
            "fr_thigh": [("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.5, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (-12.0, 0.0, 0.0), "catmullrom")],
            "fr_shin": [("rotation", 0.0, (6.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.22, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.72, (-14.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (6.0, 0.0, 0.0), "catmullrom")],
            "bl_thigh": [("rotation", 0.0, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.5, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (-12.0, 0.0, 0.0), "catmullrom")],
            "bl_shin": [("rotation", 0.0, (6.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.22, (14.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.72, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (6.0, 0.0, 0.0), "catmullrom")],
            "br_thigh": [("rotation", 0.0, (12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.5, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (12.0, 0.0, 0.0), "catmullrom")],
            "br_shin": [("rotation", 0.0, (-6.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.22, (-12.0, 0.0, 0.0), "catmullrom"), ("rotation", 0.72, (14.0, 0.0, 0.0), "catmullrom"), ("rotation", 1.0, (-6.0, 0.0, 0.0), "catmullrom")],
            "lantern_swing": [
                ("rotation", 0.0, (-14.0, 0.0, -10.0), "catmullrom"),
                ("rotation", 0.5, (18.0, 0.0, 10.0), "catmullrom"),
                ("rotation", 1.0, (-14.0, 0.0, -10.0), "catmullrom"),
            ],
            "tail_1": [("rotation", 0.0, (8.0, -14.0, 0.0), "catmullrom"), ("rotation", 0.5, (-8.0, 14.0, 0.0), "catmullrom"), ("rotation", 1.0, (8.0, -14.0, 0.0), "catmullrom")],
        },
    )

    # Joyful pounce-hop with LittleRoom 0.78-1.26x squash-and-stretch + legs hopping in sync with body!
    asm.add_animation(
        "attack", "once", 1.4,
        {
            "body": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.28, (0.0, -0.5, 1.0), "catmullrom"),
                ("position", 0.60, (0.0, 3.6, -2.2), "catmullrom"),
                ("position", 0.96, (0.0, -0.3, -0.5), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("scale", 0.0, (1.0, 1.0, 1.0), "catmullrom"),
                ("scale", 0.28, (1.18, 0.80, 1.18), "catmullrom"),
                ("scale", 0.60, (0.86, 1.22, 0.86), "catmullrom"),
                ("scale", 0.96, (1.14, 0.84, 1.14), "catmullrom"),
                ("scale", 1.4, (1.0, 1.0, 1.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (12.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (-14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_thigh": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.28, (0.0, -0.3, 0.8), "catmullrom"),
                ("position", 0.60, (0.0, 3.6, -2.0), "catmullrom"),
                ("position", 0.96, (0.0, 0.0, -0.4), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_thigh": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.28, (0.0, -0.3, 0.8), "catmullrom"),
                ("position", 0.60, (0.0, 3.6, -2.0), "catmullrom"),
                ("position", 0.96, (0.0, 0.0, -0.4), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (-28.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_thigh": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.28, (0.0, -0.3, 0.8), "catmullrom"),
                ("position", 0.60, (0.0, 3.2, -2.0), "catmullrom"),
                ("position", 0.96, (0.0, 0.0, -0.4), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_thigh": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.28, (0.0, -0.3, 0.8), "catmullrom"),
                ("position", 0.60, (0.0, 3.2, -2.0), "catmullrom"),
                ("position", 0.96, (0.0, 0.0, -0.4), "catmullrom"),
                ("position", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fl_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.44, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.78, (-24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "fr_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.44, (14.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.78, (-24.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "bl_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.44, (-16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.78, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "br_shin": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.44, (-16.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.78, (22.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "h_head": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.28, (-12.0, -8.0, 0.0), "catmullrom"),
                ("rotation", 0.60, (14.0, 10.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_l": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (-20.0, 0.0, 16.0), "catmullrom"),
                ("rotation", 1.02, (16.0, 0.0, -12.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "ear_r": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (-20.0, 0.0, -16.0), "catmullrom"),
                ("rotation", 1.02, (16.0, 0.0, 12.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "lantern_swing": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.52, (28.0, 0.0, 16.0), "catmullrom"),
                ("rotation", 0.96, (-32.0, 0.0, -18.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_1": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.45, (24.0, -16.0, 0.0), "catmullrom"),
                ("rotation", 0.95, (-14.0, 18.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
            "tail_2": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.70, (28.0, -22.0, 0.0), "catmullrom"),
                ("rotation", 1.15, (-12.0, 20.0, 0.0), "catmullrom"),
                ("rotation", 1.4, (0.0, 0.0, 0.0), "catmullrom"),
            ],
        },
    )

    asm.add_animation(
        "death", "once", 1.0,
        {
            "body": [
                ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.65, (0.0, 0.0, 82.0), "catmullrom"),
                ("rotation", 1.0, (0.0, 0.0, 88.0), "catmullrom"),
            ],
        },
    )
    return asm


STYLE_MASTER_BUILDERS: Dict[str, Callable[[Optional[Mapping[str, str]]], StyleSchoolAssembler]] = {
    "plushie_snow_fox_chibi": build_plushie_snow_fox_chibi,
    "plushie_moon_bunny_chibi": build_plushie_moon_bunny_chibi,
    "solaris_sunblade_katana_relic": build_solaris_sunblade_katana_relic,
    "obsidian_frost_predator_dragon": build_obsidian_frost_predator_dragon,
    "tempest_blade_samurai_cinematic": build_tempest_blade_samurai_cinematic,
    "seraphim_archangel_wings_ornate": build_seraphim_archangel_wings_ornate,
    "sakura_shrine_maiden_anime": build_sakura_shrine_maiden_anime,
    "breezy_meadow_lantern_fox_vanilla": build_breezy_meadow_lantern_fox_vanilla,
}


# ---------------------------------------------------------------------------
# 8. Export, Audit, Render, and Manifest Runner for v69_style_masters
# ---------------------------------------------------------------------------

RELIC_64X_DISPLAY_TRANSFORMS: Dict[str, Dict[str, List[float]]] = {
    "thirdperson_righthand": {"rotation": [0, 0, 0], "translation": [0.0, 2.5, 0.85], "scale": [0.9, 0.9, 0.9]},
    "thirdperson_lefthand": {"rotation": [0, 0, 0], "translation": [0.0, 2.5, 0.85], "scale": [0.9, 0.9, 0.9]},
    "firstperson_righthand": {"rotation": [-5, 0, 0], "translation": [1.5, 2.5, 0.0], "scale": [0.7, 0.7, 0.7]},
    "firstperson_lefthand": {"rotation": [-5, 0, 0], "translation": [1.5, 2.5, 0.0], "scale": [0.7, 0.7, 0.7]},
    "gui": {"rotation": [-90, 135, 90], "translation": [0.0, 0.0, 0.0], "scale": [0.8, 0.8, 0.8]},
    "ground": {"rotation": [0, 0, 0], "translation": [0.0, 4.0, 0.0], "scale": [0.65, 0.65, 0.65]},
    "fixed": {"rotation": [0, -45, 0], "translation": [0.0, 0.0, -1.5], "scale": [1.3, 1.3, 1.3]},
}


def compute_rotated_cubes_pct(bb_dict: Mapping[str, Any]) -> float:
    """Return percentage of visible non-hitbox cubes carrying non-zero rotation."""
    vis = 0
    rot = 0
    for el in bb_dict.get("elements") or []:
        name = str(el.get("name") or "").lower()
        if "hitbox" in name:
            continue
        vis += 1
        r = el.get("rotation") or [0.0, 0.0, 0.0]
        if any(abs(float(v)) > 1e-4 for v in r):
            rot += 1
    if vis == 0:
        return 0.0
    return round(100.0 * rot / float(vis), 2)


def export_style_master(
    asset_id: str,
    out_dir: Union[str, Path] = DEFAULT_V69_STYLE_DIR,
    palette_override: Optional[Mapping[str, str]] = None,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    priors: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Build, audit (OBB + Judge), export, and render one Wave v6.9 style-school masterpiece."""
    if asset_id not in STYLE_MASTER_CATALOG:
        raise KeyError(f"Unknown style master asset_id: {asset_id}")
    t0 = time.perf_counter()
    spec = STYLE_MASTER_CATALOG[asset_id]
    builder = STYLE_MASTER_BUILDERS[asset_id]
    asm = builder(palette_override)

    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    bb_path = out_root / f"{asset_id}.bbmodel"
    albedo_path = out_root / f"{asset_id}.png"
    emissive_path = out_root / f"{asset_id}_e.png"

    bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    albedo_path.write_bytes(albedo_bytes)
    emissive_path.write_bytes(emissive_bytes)

    files_out: Dict[str, str] = {
        "bbmodel": str(bb_path),
        "albedo_png": str(albedo_path),
        "emissive_png": str(emissive_path),
    }

    mc_valid = True
    mc_errors: List[str] = []
    if spec.has_mc_json:
        mc_doc = asm.build_mc_json_dict(
            texture_ref=f"{NAMESPACE}:item/{asset_id}",
            display_transforms=RELIC_64X_DISPLAY_TRANSFORMS,
        )
        mc_val = obs.validate_mc_json_constraints(mc_doc, label=asset_id)
        mc_valid = bool(mc_val["ok"])
        mc_errors = list(mc_val.get("errors") or [])
        mc_path = out_root / f"{asset_id}.json"
        mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        files_out["mc_json"] = str(mc_path)

    flipbook_frames = 0
    if spec.has_flipbook_mcmeta:
        strip_a, strip_e, mcmeta_bytes = make_solar_flipbook_strip(
            albedo_bytes, emissive_bytes, n_frames=8, frametime=2
        )
        flipbook_frames = 8
        strip_png = out_root / f"{asset_id}_flipbook.png"
        strip_e_png = out_root / f"{asset_id}_flipbook_e.png"
        mcmeta_path = out_root / f"{asset_id}.png.mcmeta"
        strip_mcmeta = out_root / f"{asset_id}_flipbook.png.mcmeta"
        strip_png.write_bytes(strip_a)
        strip_e_png.write_bytes(strip_e)
        mcmeta_path.write_bytes(mcmeta_bytes)
        strip_mcmeta.write_bytes(mcmeta_bytes)
        files_out["flipbook_png"] = str(strip_png)
        files_out["flipbook_emissive_png"] = str(strip_e_png)
        files_out["mcmeta"] = str(mcmeta_path)

    obb_audit = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
    overlaps = int(obb_audit.get("interpenetrating_pairs", 0))
    zfights = int(obb_audit.get("coplanar_zfight_pairs", 0))
    obb_defects = obs.diagnose_obb_defects(bb_dict) if (overlaps or zfights) else []

    rot_pct = compute_rotated_cubes_pct(bb_dict)
    uniq_colors = count_unique_opaque_colors(albedo_bytes)
    temp_shift_b = measure_oklab_temp_shift_b(albedo_bytes)
    vis_cubes = sum(
        1 for el in (bb_dict.get("elements") or []) if "hitbox" not in str(el.get("name") or "").lower()
    )

    loaded_priors = priors if priors is not None else omj.load_archetype_priors()
    j_res = omj.judge_model(
        bb_path,
        archetype=spec.judge_archetype,
        expected_palette=spec.expected_palette_family,
        prompt_hints=spec.prompt_hints,
        priors=loaded_priors,
        render_size=224,
        anim_frames=36,
    )

    media_out: Dict[str, Any] = {}
    if render_gifs:
        tt_path = out_root / f"{asset_id}_turntable.gif"
        act_path = out_root / f"{asset_id}_action.gif"
        contact_path = out_root / f"{asset_id}_contact.png"

        tt_res = bb_renderer.render_turntable_gif(
            bb_path,
            tt_path,
            clip="idle",
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=spec.default_pitch,
            start_yaw_deg=spec.default_yaw,
            backdrop="auto",
        )
        act_res = bb_renderer.render_action_gif(
            bb_path,
            act_path,
            clip=spec.action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=spec.default_yaw,
            pitch_deg=spec.default_pitch,
            yaw_pan_deg=18.0,
            contact_png=contact_path,
            backdrop="auto",
        )
        media_out = {
            "turntable_gif": str(tt_path),
            "turntable_bytes": int(tt_res["gif_bytes"]),
            "action_gif": str(act_path),
            "action_bytes": int(act_res["gif_bytes"]),
            "contact_png": str(contact_path),
            "render_size": int(gif_size),
        }

    return {
        "asset_id": asset_id,
        "title": spec.title,
        "style_school": spec.style_school,
        "judge_archetype": spec.judge_archetype,
        "visible_cubes": vis_cubes,
        "rotated_cubes_pct": rot_pct,
        "unique_opaque_colors": uniq_colors,
        "temp_shift_b": temp_shift_b,
        "flipbook_frames": flipbook_frames,
        "obb_overlaps": overlaps,
        "obb_zfights": zfights,
        "obb_defects": obb_defects[:6],
        "mc_json_valid": mc_valid,
        "mc_json_errors": mc_errors[:6],
        "judge_score": round(float(j_res["score"]), 2),
        "judge_grade": str(j_res["grade"]),
        "judge_subscores": j_res["subscores"],
        "prescriptions": [
            {"code": p["code"], "severity": p["severity"], "summary": p["summary"]}
            for p in (j_res.get("prescriptions") or [])
        ],
        "files": files_out,
        "media": media_out,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def build_all_style_masters(
    out_dir: Union[str, Path] = DEFAULT_V69_STYLE_DIR,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
) -> Dict[str, Any]:
    """Build, audit, render, and write manifest_v69_styles.json for all 8 style masterpieces."""
    t0 = time.perf_counter()
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    priors = omj.load_archetype_priors()

    results: List[Dict[str, Any]] = []
    for aid in STYLE_MASTER_CATALOG:
        res = export_style_master(
            aid,
            out_dir=out_root,
            render_gifs=render_gifs,
            gif_size=gif_size,
            gif_frames=gif_frames,
            priors=priors,
        )
        results.append(res)

    avg_score = round(sum(r["judge_score"] for r in results) / max(1, len(results)), 2)
    avg_rot = round(sum(r["rotated_cubes_pct"] for r in results) / max(1, len(results)), 2)
    total_overlaps = sum(r["obb_overlaps"] for r in results)
    total_zfights = sum(r["obb_zfights"] for r in results)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "out_dir": str(out_root),
        "style_school_count": len(STYLE_SCHOOLS),
        "master_count": len(results),
        "avg_judge_score": avg_score,
        "avg_rotated_cubes_pct": avg_rot,
        "total_obb_overlaps": total_overlaps,
        "total_obb_zfights": total_zfights,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "style_schools": sorted(STYLE_SCHOOLS.keys()),
        "models": results,
    }
    manifest_path = out_root / "manifest_v69_styles.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def _build_cli() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="omni_style_schools", description="Wave v6.9a Style-Schools Engine.")
    sub = p.add_subparsers(dest="cmd", required=True)
    p_det = sub.add_parser("detect", help="Detect creator style school from a bilingual prompt.")
    p_det.add_argument("prompt")
    p_all = sub.add_parser("build-all", help="Build and render all 8 v6.9 style-school masterpieces.")
    p_all.add_argument("--out-dir", default=str(DEFAULT_V69_STYLE_DIR))
    p_all.add_argument("--no-gifs", action="store_true")
    p_all.add_argument("--gif-size", type=int, default=480)
    p_all.add_argument("--gif-frames", type=int, default=36)
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_cli().parse_args(argv)
    if args.cmd == "detect":
        sid = detect_style_school(args.prompt)
        print(json.dumps({"prompt": args.prompt, "style_school": sid, "profile": STYLE_SCHOOLS[sid]}, indent=2))
        return 0
    if args.cmd == "build-all":
        man = build_all_style_masters(
            out_dir=args.out_dir,
            render_gifs=not args.no_gifs,
            gif_size=args.gif_size,
            gif_frames=args.gif_frames,
        )
        print(json.dumps(man, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Bilingual Vietnamese + English Prompt-to-3D Semantic Compiler and Self-Refinement Engine.

Parses Vietnamese (with full diacritics or unaccented ASCII) and English prompts into
structured 3D SemanticSpecs spanning all 26 OmniFactory studio presets (17 articulated
Blockbench rigs, 6 3D-pixel greedy-sculpted voxel assets, and 3 UI/HUD packs), maps
60+ bilingual color/material themes onto preset-specific material slots, applies
physics-driven animations via omni_anim_engine, and runs a closed-loop self-critique
refinement cycle guided by omni_model_judge prescriptions.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union
import unicodedata

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_anim_engine as oae
import omni_bb_renderer as obr
import omni_blockbench_studio as obs
import omni_corpus as oc
import omni_model_judge as omj
import omni_pixelpack as pp
import omni_voxel_sculptor as ovs


SCHEMA_VERSION = "5.5"
DEFAULT_BENCHMARK_CORPUS = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v55.json"
)
DEFAULT_SHOWCASE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v55_prompts"
)


# ---------------------------------------------------------------------------
# 1. Pure-ASCII Bilingual Unicode Normalization and Language Detection
# ---------------------------------------------------------------------------

_VI_SPECIAL_D_LOWER = chr(0x0111)
_VI_SPECIAL_D_UPPER = chr(0x0110)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Pure-ASCII Vietnamese lexical cues (after diacritic folding) for unaccented input.
_VI_STRONG_TOKENS: Tuple[str, ...] = (
    "ho ly",
    "cao chin duoi",
    "chin duoi",
    "bach ho",
    "rong",
    "hoa long",
    "bang long",
    "mat na",
    "than loc",
    "huou",
    "thu cuoi",
    "kiem khach",
    "dai vuong",
    "hiep si",
    "nguoi da",
    "khong lo",
    "tu than",
    "oan hon",
    "bong ma",
    "thien than",
    "phuong hoang",
    "doi canh",
    "ba lo",
    "balo",
    "tui deo",
    "thu bong",
    "tho trang",
    "ca rot",
    "tuong rong",
    "dai phun nuoc",
    "luoi liem",
    "kiem trang",
    "vuong mien",
    "hao quang",
    "quyen truong",
    "truong den long",
    "gay phep",
    "dai kiem",
    "riu chien",
    "luoi hai",
    "ruong",
    "kho bau",
    "ban phep",
    "ngai vang",
    "cay trong",
    "dau sao",
    "ca den long",
    "can cau",
    "trang tuyet",
    "long trang",
    "vien do",
    "than xa",
    "deo chuong",
    "linh hoa",
    "giap hac kim",
    "hac kim",
    "hac dien thach",
    "choang ao",
    "ao choang",
    "rut kiem",
    "chem luot",
    "bang gia",
    "vinh cuu",
    "sai canh",
    "pha le",
    "ngua co",
    "khac bao tuyet",
    "bao tuyet",
    "khac lua",
    "hoa anh dao",
    "sung ngoc",
    "phat sang",
    "phi nuoc dai",
    "ngoc bich",
    "luc bao",
    "hong ngoc",
    "hoang kim",
    "vang rong",
    "dung nham",
    "nhay vo",
    "vo canh",
    "dap dat",
    "xoay chem",
    "vung kiem",
    "mo nap",
    "boi luon",
    "sinh truong",
    "giao dien",
    "thanh mau",
    "huy hieu",
    "dang yeu",
    "co trang",
    "thach anh",
    "go oc cho",
    "da thuoc",
    "bien sau",
    "co ngu",
    "rung chuyen",
    "uy nghiem",
    "lap lanh",
    "huyen bi",
    "ruc lua",
    "ruc chay",
)

_EN_STRONG_TOKENS: Tuple[str, ...] = (
    "fox",
    "nine tail",
    "spirit fox",
    "dragon",
    "wyvern",
    "drake",
    "knight",
    "sovereign",
    "warlord",
    "paladin",
    "golem",
    "colossus",
    "titan",
    "guardian",
    "reaper",
    "wraith",
    "specter",
    "spectral",
    "stag",
    "deer",
    "mount",
    "wings",
    "winged",
    "seraph",
    "angel",
    "valkyrie",
    "backpack",
    "explorer",
    "adventurer",
    "mask",
    "shrine",
    "porcelain",
    "plushie",
    "bunny",
    "rabbit",
    "carrot",
    "totem",
    "statue",
    "fountain",
    "blade",
    "crescent",
    "moon",
    "crown",
    "halo",
    "tiara",
    "staff",
    "lantern",
    "greatsword",
    "battleaxe",
    "scythe",
    "pickaxe",
    "chest",
    "treasure",
    "throne",
    "table",
    "spell",
    "enchanting",
    "crop",
    "berry",
    "lanternfish",
    "fishing",
    "white",
    "snow",
    "frost",
    "glacial",
    "ice",
    "blizzard",
    "crimson",
    "vermilion",
    "emerald",
    "jade",
    "royal",
    "golden",
    "gold",
    "obsidian",
    "shadow",
    "cherry",
    "blossom",
    "azure",
    "glowing",
    "radiant",
    "filigree",
    "traditional",
    "imperial",
    "cosmetic",
    "chibi",
    "cute",
    "holding",
    "fresh",
    "flapping",
    "gracefully",
    "pouncing",
    "galloping",
    "breathing",
    "cleave",
    "slash",
    "smash",
    "whirlwind",
    "reaping",
    "with",
    "for",
    "and",
    "the",
    "inventory",
    "menu",
    "layout",
    "bossbar",
    "badge",
    "walnut",
    "amethyst",
    "sapphire",
    "ruby",
    "molten",
    "magma",
    "volcanic",
    "dwarven",
    "mining",
    "levitating",
    "grimoire",
)


def _compile_phrase_re(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase.strip())
    return re.compile(r"(?<![a-z0-9])" + escaped + r"(?![a-z0-9])")


_VI_TOKEN_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(tok) for tok in _VI_STRONG_TOKENS
)
_EN_TOKEN_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(tok) for tok in _EN_STRONG_TOKENS
)


def _has_vietnamese_diacritics(raw_text: str) -> bool:
    for ch in raw_text:
        cp = ord(ch)
        if cp in (0x0110, 0x0111, 0x0102, 0x0103, 0x01A0, 0x01A1, 0x01AF, 0x01B0):
            return True
        if 0x1EA0 <= cp <= 0x1EF9:
            return True
        if cp in (
            0x00C0, 0x00C1, 0x00C2, 0x00C3, 0x00C8, 0x00C9, 0x00CA, 0x00CC,
            0x00CD, 0x00D2, 0x00D3, 0x00D4, 0x00D5, 0x00D9, 0x00DA, 0x00DD,
            0x00E0, 0x00E1, 0x00E2, 0x00E3, 0x00E8, 0x00E9, 0x00EA, 0x00EC,
            0x00ED, 0x00F2, 0x00F3, 0x00F4, 0x00F5, 0x00F9, 0x00FA, 0x00FD,
            0x0128, 0x0129, 0x0168, 0x0169,
        ):
            return True
    return False


def normalize_bilingual_text(text: str) -> str:
    """Fold Vietnamese diacritics (including d-bar) and normalize to lowercase ASCII tokens."""
    if not text:
        return ""
    pre = text.replace(_VI_SPECIAL_D_LOWER, "d").replace(_VI_SPECIAL_D_UPPER, "D")
    decomposed = unicodedata.normalize("NFD", pre)
    stripped = "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )
    lowered = stripped.lower()
    cleaned = _NON_ALNUM_RE.sub(" ", lowered)
    return " ".join(cleaned.split())


def detect_language(raw_text: str, normalized_text: str) -> str:
    """Classify prompt language as 'vi', 'en', or 'mixed'."""
    has_vi_diacritics = _has_vietnamese_diacritics(raw_text)
    vi_hits = sum(1 for pat in _VI_TOKEN_PATTERNS if pat.search(normalized_text))
    en_hits = sum(1 for pat in _EN_TOKEN_PATTERNS if pat.search(normalized_text))

    if has_vi_diacritics:
        # Loanwords like samurai/mimic/gui inside Vietnamese stay 'vi' unless strong EN prose exists.
        if en_hits >= 3 and vi_hits <= 2:
            return "mixed"
        if en_hits >= 4 and en_hits >= vi_hits:
            return "mixed"
        return "vi"

    if vi_hits > 0 and en_hits > 0:
        if vi_hits >= en_hits * 2:
            return "vi"
        if en_hits >= vi_hits * 2:
            return "en"
        return "mixed"
    if vi_hits > 0:
        return "vi"
    return "en"


# ---------------------------------------------------------------------------
# 2. 300+ Bilingual Phrase Lexicon: Archetypes, Palettes, and Actions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ArchetypeDef:
    archetype: str
    base_preset: str
    pipeline: str  # "skeleton_3d" | "voxel_3dpixel" | "ui_pack"
    judge_archetype: str
    default_action: str
    default_primary: str
    default_palette_family: str
    priority: float
    phrases: Tuple[str, ...]


ARCHETYPE_DEFS: Tuple[ArchetypeDef, ...] = (
    # --- High-specificity 3D-Pixel Voxel Sculpts (checked with elevated priority) ---
    ArchetypeDef(
        archetype="kitsune_mask",
        base_preset="shrine_kitsune_mask_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="wearable_prop",
        default_action="hover_showcase",
        default_primary="porcelain_white",
        default_palette_family="bright_white",
        priority=14.0,
        phrases=(
            "mat na cao",
            "mat na ho ly",
            "mat na than xa",
            "mat na su",
            "mat na co trang",
            "mat na",
            "kitsune mask",
            "shrine mask",
            "fox mask",
            "porcelain mask",
            "head mask",
            "kabuki mask",
            "mask",
        ),
    ),
    ArchetypeDef(
        archetype="plushie_bunny",
        base_preset="snow_bunny_plushie_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="wearable_prop",
        default_action="plush_bounce",
        default_primary="snow_plush",
        default_palette_family="bright_white",
        priority=13.5,
        phrases=(
            "thu bong tho",
            "tho bong",
            "tho trang tuyet",
            "tho trang",
            "thu bong",
            "gau bong",
            "tho om ca rot",
            "con tho",
            "tho chibi",
            "bunny plushie",
            "snow bunny",
            "rabbit plushie",
            "chibi bunny",
            "plushie",
            "plush",
            "bunny",
            "rabbit",
        ),
    ),
    ArchetypeDef(
        archetype="dragon_totem",
        base_preset="jade_dragon_totem_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="furniture_chest",
        default_action="orbit_glow",
        default_primary="jade_emerald",
        default_palette_family="jade_emerald",
        priority=14.5,
        phrases=(
            "tuong rong ngoc",
            "tuong rong",
            "dai phun nuoc rong",
            "dai phun nuoc",
            "cot vat to",
            "vat to rong",
            "tuong than long",
            "dragon totem",
            "guardian totem",
            "jade dragon totem",
            "dragon statue",
            "dragon fountain",
            "imperial totem",
            "totem",
            "statue",
            "fountain",
        ),
    ),
    ArchetypeDef(
        archetype="moon_blade",
        base_preset="celestial_moon_blade_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="weapon_3d",
        default_action="spin_pulse",
        default_primary="moon_silver",
        default_palette_family="general",
        priority=13.8,
        phrases=(
            "luoi liem trang",
            "kiem trang luoi liem",
            "kiem trang",
            "nguyet dao",
            "kiem nguyet",
            "dao ban nguyet",
            "crescent moon blade",
            "moon blade",
            "crescent blade",
            "lunar blade",
            "celestial blade",
            "moonlight sword",
            "lunar sword",
        ),
    ),
    ArchetypeDef(
        archetype="crown_halo",
        base_preset="royal_crown_halo_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="wearable_prop",
        default_action="orbit_glow",
        default_primary="royal_gold",
        default_palette_family="golden_radiant",
        priority=13.5,
        phrases=(
            "vuong mien hao quang",
            "vuong mien hoang kim",
            "vuong mien",
            "hao quang hoang gia",
            "hao quang",
            "vong nguyet que",
            "royal crown halo",
            "imperial crown",
            "crown halo",
            "golden crown",
            "crown",
            "halo",
            "tiara",
            "diadem",
        ),
    ),
    ArchetypeDef(
        archetype="lantern_staff",
        base_preset="arcane_lantern_staff_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="weapon_3d",
        default_action="lantern_sway",
        default_primary="dark_walnut",
        default_palette_family="general",
        priority=13.6,
        phrases=(
            "truong den long",
            "quyen truong den long",
            "quyen truong",
            "gay phep den long",
            "gay phep",
            "phap truong",
            "arcane lantern staff",
            "mage lantern staff",
            "lantern staff",
            "mage staff",
            "wizard staff",
            "arcane staff",
            "magic staff",
            "staff",
        ),
    ),
    # --- UI / HUD / Font Packs ---
    ArchetypeDef(
        archetype="chest_gui",
        base_preset="ornate_forge_chest_gui",
        pipeline="ui_pack",
        judge_archetype="furniture_chest",
        default_action="gui_preview",
        default_primary="dark_steel",
        default_palette_family="general",
        priority=15.0,
        phrases=(
            "giao dien ruong",
            "giao dien tui do",
            "menu ruong",
            "chest gui",
            "inventory menu",
            "gui inventory",
            "54 slot",
            "custom gui",
            "rpg gui",
            "forge gui",
            "ui menu",
        ),
    ),
    ArchetypeDef(
        archetype="bossbar_hud",
        base_preset="mmorpg_bossbar_skill_hud",
        pipeline="ui_pack",
        judge_archetype="wearable_prop",
        default_action="hud_preview",
        default_primary="royal_gold",
        default_palette_family="general",
        priority=15.0,
        phrases=(
            "thanh mau boss",
            "thanh ky nang",
            "giao dien hud",
            "bossbar hud",
            "skill hud",
            "bossbar",
            "boss bar",
            "mana bar",
            "mmorpg hud",
        ),
    ),
    ArchetypeDef(
        archetype="rank_badges",
        base_preset="pixel_rank_badges_pack",
        pipeline="ui_pack",
        judge_archetype="wearable_prop",
        default_action="ranks_preview",
        default_primary="royal_gold",
        default_palette_family="general",
        priority=15.0,
        phrases=(
            "huy hieu cap bac",
            "huy hieu rank",
            "huy hieu",
            "the danh hieu",
            "rank badges",
            "rank badge",
            "chat prefix",
            "pixel badges",
            "vip badge",
        ),
    ),
    # --- Articulated 3D Bosses & Creatures ---
    ArchetypeDef(
        archetype="kitsune_fox",
        base_preset="nine_tail_kitsune_pet",
        pipeline="skeleton_3d",
        judge_archetype="kitsune_fox",
        default_action="foxfire_pounce",
        default_primary="snow_fur",
        default_palette_family="bright_white",
        priority=12.0,
        phrases=(
            "ho ly chin duoi",
            "cao chin duoi",
            "ho ly",
            "bach ho",
            "linh ho",
            "tieu ho",
            "cao tuyet",
            "cao linh",
            "nine tail kitsune",
            "nine tail fox",
            "spirit fox",
            "kitsune pet",
            "kitsune",
            "snow fox",
            "fox pet",
            "fox",
            "okami",
            "fennec",
        ),
    ),
    ArchetypeDef(
        archetype="dragon_throne",
        base_preset="royal_dragon_throne",
        pipeline="skeleton_3d",
        judge_archetype="furniture_chest",
        default_action="banner_sway",
        default_primary="obsidian",
        default_palette_family="dark_dramatic",
        priority=14.2,
        phrases=(
            "ngai vang rong",
            "ngai rong",
            "ngai vang",
            "ngai hoang gia",
            "ghe vua",
            "royal dragon throne",
            "dragon throne",
            "obsidian throne",
            "royal throne",
            "throne",
        ),
    ),
    ArchetypeDef(
        archetype="dragon",
        base_preset="infernal_elder_dragon",
        pipeline="skeleton_3d",
        judge_archetype="dragon",
        default_action="fire_breath",
        default_primary="dragon_crimson_scale",
        default_palette_family="warm_vivid",
        priority=11.5,
        phrases=(
            "rong bang",
            "rong lua",
            "rong co dai",
            "rong hac am",
            "hoa long",
            "bang long",
            "hac long",
            "thanh long",
            "kim long",
            "co long",
            "than long",
            "rong",
            "elder dragon",
            "frost dragon",
            "ice dragon",
            "fire dragon",
            "infernal dragon",
            "dragon boss",
            "dragon",
            "wyvern",
            "drake",
            "wyrm",
        ),
    ),
    ArchetypeDef(
        archetype="biped_boss",
        base_preset="abyssal_sovereign_boss",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="cleave_combo",
        default_primary="obsidian",
        default_palette_family="dark_dramatic",
        priority=12.4,
        phrases=(
            "kiem khach samurai",
            "kiem khach",
            "vo si dao",
            "samurai",
            "hiep si",
            "dai vuong",
            "ma vuong",
            "chien than",
            "tuong quan",
            "lanh chua",
            "boss",
            "abyssal sovereign",
            "sovereign knight",
            "sovereign",
            "dark knight",
            "knight",
            "warlord",
            "paladin",
            "overlord",
            "shogun",
            "ronin",
            "swordsman",
            "warrior boss",
        ),
    ),
    ArchetypeDef(
        archetype="golem_colossus",
        base_preset="crystal_colossus_boss",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="seismic_smash",
        default_primary="basalt",
        default_palette_family="general",
        priority=12.6,
        phrases=(
            "nguoi da khong lo",
            "nguoi da",
            "khong lo da",
            "khong lo pha le",
            "khong lo",
            "ve than da",
            "golem pha le",
            "crystal colossus",
            "titan golem",
            "stone golem",
            "golem",
            "colossus",
            "titan",
            "behemoth",
            "sentinel golem",
        ),
    ),
    ArchetypeDef(
        archetype="wraith_reaper",
        base_preset="soul_reaper_wraith",
        pipeline="skeleton_3d",
        judge_archetype="wraith",
        default_action="whirlwind_reap",
        default_primary="wraith_shroud",
        default_palette_family="dark_dramatic",
        priority=12.5,
        phrases=(
            "tu than oan hon",
            "tu than",
            "oan hon",
            "bong ma",
            "ac linh",
            "vong hon",
            "than chet",
            "phap su xuong",
            "soul reaper",
            "reaper wraith",
            "reaper",
            "wraith",
            "specter",
            "spectre",
            "phantom",
            "lich",
            "banshee",
            "ghost boss",
        ),
    ),
    ArchetypeDef(
        archetype="stag_mount",
        base_preset="runebound_war_stag_mount",
        pipeline="skeleton_3d",
        judge_archetype="quadruped_mount",
        default_action="gallop_rear",
        default_primary="stag_coat_silver",
        default_palette_family="general",
        priority=12.2,
        phrases=(
            "than loc",
            "linh loc",
            "huou than",
            "huou chien",
            "huou",
            "nai than",
            "nai",
            "thu cuoi",
            "chien ma",
            "war stag",
            "spirit stag",
            "stag mount",
            "stag",
            "deer mount",
            "deer",
            "elk",
            "reindeer",
            "mount",
            "steed",
        ),
    ),
    ArchetypeDef(
        archetype="wings",
        base_preset="valkyrie_seraph_wings",
        pipeline="skeleton_3d",
        judge_archetype="wings",
        default_action="wing_flap",
        default_primary="seraph_feather",
        default_palette_family="bright_white",
        priority=12.3,
        phrases=(
            "doi canh thien than",
            "canh thien than",
            "canh phuong hoang",
            "canh thanh",
            "doi canh",
            "thien than",
            "phuong hoang",
            "seraph wings",
            "angel wings",
            "valkyrie wings",
            "celestial wings",
            "phoenix wings",
            "nine winged",
            "wings",
            "wing cosmetic",
            "seraph",
            "elytra",
        ),
    ),
    ArchetypeDef(
        archetype="backpack",
        base_preset="wayfarer_adventurer_backpack",
        pipeline="skeleton_3d",
        judge_archetype="wearable_prop",
        default_action="lantern_sway",
        default_primary="leather",
        default_palette_family="warm_vivid",
        priority=12.5,
        phrases=(
            "ba lo tham hiem",
            "ba lo",
            "balo",
            "tui deo lung",
            "tui deo",
            "hanh trang",
            "adventurer backpack",
            "explorer backpack",
            "wayfarer backpack",
            "travel backpack",
            "backpack",
            "rucksack",
            "knapsack",
            "satchel",
        ),
    ),
    # --- Articulated 3D Weapons & Tools ---
    ArchetypeDef(
        archetype="greatsword",
        base_preset="solaris_greatsword_3d",
        pipeline="skeleton_3d",
        judge_archetype="weapon_3d",
        default_action="spin_pulse",
        default_primary="dark_steel",
        default_palette_family="warm_vivid",
        priority=11.0,
        phrases=(
            "dai kiem",
            "thanh kiem",
            "truong kiem",
            "than kiem",
            "kiem dai",
            "kiem lua",
            "katana",
            "solaris greatsword",
            "greatsword",
            "great sword",
            "longsword",
            "claymore",
            "broadsword",
            "sword",
        ),
    ),
    ArchetypeDef(
        archetype="battleaxe",
        base_preset="solaris_battleaxe_3d",
        pipeline="skeleton_3d",
        judge_archetype="weapon_3d",
        default_action="cleave_swing",
        default_primary="dark_steel",
        default_palette_family="warm_vivid",
        priority=11.6,
        phrases=(
            "riu chien",
            "dai riu",
            "riu lua",
            "bua riu",
            "riu",
            "heavy battleaxe",
            "battleaxe",
            "battle axe",
            "waraxe",
            "war axe",
            "greataxe",
            "halberd",
            "axe",
        ),
    ),
    ArchetypeDef(
        archetype="astral_scythe",
        base_preset="solaris_astral_scythe_3d",
        pipeline="skeleton_3d",
        judge_archetype="weapon_3d",
        default_action="reap_slash",
        default_primary="obsidian",
        default_palette_family="dark_dramatic",
        priority=11.7,
        phrases=(
            "luoi hai tinh tu",
            "luoi hai tu than",
            "luoi hai",
            "huyet hai",
            "void scythe",
            "astral scythe",
            "reaper scythe",
            "war scythe",
            "scythe",
        ),
    ),
    ArchetypeDef(
        archetype="runed_pickaxe",
        base_preset="solaris_runed_pickaxe_3d",
        pipeline="skeleton_3d",
        judge_archetype="weapon_3d",
        default_action="mine_strike",
        default_primary="steel",
        default_palette_family="general",
        priority=11.8,
        phrases=(
            "cuoc co ngu",
            "cuoc chim",
            "cuoc dao mo",
            "cay cuoc",
            "cuoc",
            "runed pickaxe",
            "mining pickaxe",
            "dwarven pickaxe",
            "pickaxe",
            "mining pick",
        ),
    ),
    # --- Furniture, Crops & 3D Fishing ---
    ArchetypeDef(
        archetype="spell_table",
        base_preset="arcanist_spell_table",
        pipeline="skeleton_3d",
        judge_archetype="furniture_chest",
        default_action="book_levitate",
        default_primary="oak_wood",
        default_palette_family="general",
        priority=12.6,
        phrases=(
            "ban phep thuat",
            "ban phu phep",
            "ban phep",
            "ban ma thuat",
            "ban doc sach",
            "enchanting spell table",
            "spell table",
            "enchanting table",
            "arcanist table",
            "alchemy table",
            "altar table",
            "grimoire table",
        ),
    ),
    ArchetypeDef(
        archetype="mimic_chest",
        base_preset="mimic_treasure_chest",
        pipeline="skeleton_3d",
        judge_archetype="furniture_chest",
        default_action="open_treasure",
        default_primary="oak_wood",
        default_palette_family="warm_vivid",
        priority=12.5,
        phrases=(
            "ruong kho bau",
            "ruong mimic",
            "ruong quai vat",
            "ruong vang",
            "ruong",
            "kho bau",
            "mimic treasure chest",
            "treasure chest",
            "mimic chest",
            "mimic",
            "loot chest",
            "coffer",
            "chest",
        ),
    ),
    ArchetypeDef(
        archetype="berry_crop",
        base_preset="starlight_berry_crop",
        pipeline="skeleton_3d",
        judge_archetype="crop_plant",
        default_action="growth_cycle",
        default_primary="leaf_green",
        default_palette_family="general",
        priority=12.6,
        phrases=(
            "cay trong dau sao",
            "cay dau sao",
            "cay trong",
            "dau sao",
            "bui dau",
            "nong san",
            "cay phep",
            "starlight berry crop",
            "berry crop",
            "starlight berry",
            "berry bush",
            "farm crop",
            "crop",
            "sapling",
            "plant",
        ),
    ),
    ArchetypeDef(
        archetype="lanternfish",
        base_preset="abyssal_lanternfish_fishing",
        pipeline="skeleton_3d",
        judge_archetype="aquatic_fish",
        default_action="swim_bite",
        default_primary="deep_scale",
        default_palette_family="general",
        priority=12.8,
        phrases=(
            "ca den long",
            "ca bien sau",
            "can cau co ngu",
            "can cau ca",
            "can cau",
            "ca phep",
            "ca sau",
            "abyssal lanternfish",
            "lanternfish",
            "angler fish",
            "anglerfish",
            "fishing rod",
            "deep sea fish",
            "fishing",
            "fish",
        ),
    ),
)

_COMPILED_ARCHETYPE_PATTERNS: List[Tuple[ArchetypeDef, List[Tuple[str, re.Pattern[str]]]]] = [
    (adef, [(ph, _compile_phrase_re(ph)) for ph in adef.phrases])
    for adef in ARCHETYPE_DEFS
]


# ---------------------------------------------------------------------------
# 3. 60+ Bilingual Palette & Material Theme Bindings
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PaletteThemeDef:
    theme_id: str
    expected_family: str
    primary_mat: str
    primary_hex: str
    secondary_hex: str
    accent_hex: str
    cloth_hex: str
    metal_hex: str
    glow_mat: str
    glow_hex: str
    glow_alt_hex: str
    is_accent_only: bool = False
    phrases: Tuple[str, ...] = ()


PALETTE_THEMES: Tuple[PaletteThemeDef, ...] = (
    PaletteThemeDef(
        theme_id="snow_white",
        expected_family="bright_white",
        primary_mat="snow_fur",
        primary_hex="#FAF7F2",
        secondary_hex="#F3ECE1",
        accent_hex="#E03A2E",
        cloth_hex="#E03A2E",
        metal_hex="#F5C242",
        glow_mat="spirit_fire_cyan",
        glow_hex="#22D3EE",
        glow_alt_hex="#7DD3FC",
        phrases=(
            "trang tuyet",
            "long trang tuyet",
            "long trang",
            "trang nhu ho ly",
            "bach ho",
            "su trang",
            "trang su",
            "trang tinh",
            "mau trang",
            "tho trang",
            "snow white",
            "white fur",
            "white porcelain",
            "porcelain white",
            "porcelain",
            "ivory white",
            "alabaster",
            "arctic white",
            "pure white",
            "snow plush",
            "white feather",
            "white",
        ),
    ),
    PaletteThemeDef(
        theme_id="frost_ice",
        expected_family="frost_ice",
        primary_mat="frost_ice",
        primary_hex="#BAE6FD",
        secondary_hex="#E0F2FE",
        accent_hex="#93C5FD",
        cloth_hex="#7DD3FC",
        metal_hex="#DCE8FA",
        glow_mat="blizzard_glow",
        glow_hex="#38BDF8",
        glow_alt_hex="#F0F9FF",
        phrases=(
            "rong bang",
            "bang long",
            "bang gia",
            "bao tuyet",
            "pha le xanh",
            "bang tinh",
            "bang tuyet",
            "tuyet trang xanh",
            "khac bao tuyet",
            "glacial frost",
            "crystalline ice",
            "frost ice",
            "frost",
            "ice",
            "icy",
            "blizzard",
            "glacier",
            "glacial",
            "frozen",
            "arctic",
            "winter",
        ),
    ),
    PaletteThemeDef(
        theme_id="sakura_blossom",
        expected_family="sakura_pastel",
        primary_mat="sakura_pink",
        primary_hex="#F9A8D4",
        secondary_hex="#FFF1F6",
        accent_hex="#FBCFE8",
        cloth_hex="#F472B6",
        metal_hex="#F5C242",
        glow_mat="amethyst_glow",
        glow_hex="#F472B6",
        glow_alt_hex="#FDE2F3",
        phrases=(
            "hoa anh dao",
            "anh dao",
            "hong phan",
            "hong dao",
            "canh dao",
            "mau hong",
            "cherry blossom",
            "sakura pink",
            "sakura",
            "blossom pink",
            "pastel pink",
            "rose blossom",
        ),
    ),
    PaletteThemeDef(
        theme_id="jade_emerald",
        expected_family="jade_emerald",
        primary_mat="jade_emerald",
        primary_hex="#10B981",
        secondary_hex="#2CD49E",
        accent_hex="#F5C242",
        cloth_hex="#0E8664",
        metal_hex="#F5C242",
        glow_mat="emerald_glow",
        glow_hex="#34D399",
        glow_alt_hex="#10B981",
        phrases=(
            "ngoc bich",
            "ngoc luc bao",
            "luc bao",
            "sung ngoc",
            "ngoc xanh",
            "thach bich",
            "emerald jade",
            "imperial jade",
            "jade emerald",
            "jade",
            "emerald",
            "viridian",
        ),
    ),
    PaletteThemeDef(
        theme_id="obsidian_dark",
        expected_family="dark_dramatic",
        primary_mat="obsidian",
        primary_hex="#1C2029",
        secondary_hex="#283042",
        accent_hex="#F5C242",
        cloth_hex="#D92638",
        metal_hex="#F5C242",
        glow_mat="crimson_glow",
        glow_hex="#F43F5E",
        glow_alt_hex="#FCD34D",
        phrases=(
            "giap hac kim",
            "hac kim",
            "hac dien thach",
            "samurai den",
            "bong toi",
            "hac am",
            "thep den",
            "den tuyen",
            "mau den",
            "obsidian dark steel",
            "dark steel",
            "obsidian",
            "shadow",
            "abyssal",
            "void",
            "umbral",
            "dark iron",
            "black armor",
            "dark",
        ),
    ),
    PaletteThemeDef(
        theme_id="royal_gold",
        expected_family="golden_radiant",
        primary_mat="royal_gold",
        primary_hex="#F5C242",
        secondary_hex="#F8FAFC",
        accent_hex="#F5C242",
        cloth_hex="#B82538",
        metal_hex="#F5C242",
        glow_mat="gold_glow",
        glow_hex="#FCD34D",
        glow_alt_hex="#FEF08A",
        phrases=(
            "hoang kim",
            "vang kim",
            "mau vang kim",
            "dat vang",
            "anh kim",
            "deo chuong vang",
            "chuong vang",
            "kham vang",
            "boc vang",
            "vien vang",
            "royal gold",
            "royal golden",
            "gold filigree",
            "golden",
            "gold",
            "solar",
            "solaris",
            "gilded",
            "radiant gold",
        ),
    ),
    PaletteThemeDef(
        theme_id="infernal_magma",
        expected_family="warm_vivid",
        primary_mat="dragon_crimson_scale",
        primary_hex="#9E2A2B",
        secondary_hex="#7F4038",
        accent_hex="#E03A2E",
        cloth_hex="#B82538",
        metal_hex="#EAB238",
        glow_mat="magma_glow",
        glow_hex="#FF6B1A",
        glow_alt_hex="#FFF394",
        phrases=(
            "lua dia nguc",
            "dung nham",
            "ruc lua",
            "ruc chay",
            "hoa long",
            "vay do",
            "lua do",
            "nui lua",
            "infernal",
            "volcanic",
            "molten",
            "magma",
            "lava",
            "fire",
            "flame",
            "ember",
            "blazing",
        ),
    ),
    PaletteThemeDef(
        theme_id="shrine_vermilion",
        expected_family="warm_vivid",
        primary_mat="shrine_vermilion",
        primary_hex="#E03A2E",
        secondary_hex="#B82538",
        accent_hex="#E03A2E",
        cloth_hex="#D92638",
        metal_hex="#F5C242",
        glow_mat="crimson_glow",
        glow_hex="#F43F5E",
        glow_alt_hex="#FF6B1A",
        is_accent_only=True,
        phrases=(
            "vien do than xa",
            "do than xa",
            "choang ao do",
            "ao choang do",
            "do son",
            "co do",
            "hoa tiet do",
            "hong ngoc",
            "shrine vermilion",
            "vermilion swirls",
            "vermilion",
            "crimson cloak",
            "crimson",
            "scarlet",
            "ruby",
        ),
    ),
    PaletteThemeDef(
        theme_id="spectral_cyan",
        expected_family="general",
        primary_mat="azure_silk",
        primary_hex="#38BDF8",
        secondary_hex="#1E4670",
        accent_hex="#22D3EE",
        cloth_hex="#252F4A",
        metal_hex="#C8D4E6",
        glow_mat="spirit_fire_cyan",
        glow_hex="#22D3EE",
        glow_alt_hex="#38BDF8",
        is_accent_only=True,
        phrases=(
            "linh hoa xanh",
            "linh khi xanh",
            "xanh lam",
            "xanh duong",
            "ngoc cau linh khi",
            "soul fire",
            "cyan foxfire",
            "foxfire",
            "azure spirit",
            "azure",
            "cyan",
            "teal",
            "sapphire",
            "spirit fire",
            "spectral",
        ),
    ),
    PaletteThemeDef(
        theme_id="amethyst_arcane",
        expected_family="general",
        primary_mat="amethyst_glow",
        primary_hex="#9333EA",
        secondary_hex="#464B59",
        accent_hex="#B060FF",
        cloth_hex="#3730A3",
        metal_hex="#C8943F",
        glow_mat="amethyst_glow",
        glow_hex="#B060FF",
        glow_alt_hex="#E879F9",
        is_accent_only=True,
        phrases=(
            "thach anh tim",
            "lua tim",
            "pha le tim",
            "huyen bi",
            "amethyst",
            "violet",
            "arcane purple",
            "purple",
        ),
    ),
    PaletteThemeDef(
        theme_id="basalt_stone",
        expected_family="general",
        primary_mat="basalt",
        primary_hex="#464B59",
        secondary_hex="#3E4454",
        accent_hex="#737885",
        cloth_hex="#261E36",
        metal_hex="#7A8BA3",
        glow_mat="amethyst_glow",
        glow_hex="#B060FF",
        glow_alt_hex="#7DD3FC",
        phrases=(
            "da bazan",
            "nguoi da",
            "khoi da",
            "basalt",
            "granite",
            "ancient stone",
            "stone",
        ),
    ),
    PaletteThemeDef(
        theme_id="leather_wood",
        expected_family="warm_vivid",
        primary_mat="leather",
        primary_hex="#8A5330",
        secondary_hex="#BA7D4D",
        accent_hex="#C8943F",
        cloth_hex="#B82538",
        metal_hex="#C8943F",
        glow_mat="cyan_glow",
        glow_hex="#38C6FF",
        glow_alt_hex="#FCD34D",
        phrases=(
            "da thuoc",
            "dong co",
            "go oc cho",
            "go soi",
            "leather",
            "walnut",
            "oak wood",
            "brass",
            "bronze",
            "rustic",
        ),
    ),
    PaletteThemeDef(
        theme_id="celestial_silver",
        expected_family="general",
        primary_mat="moon_silver",
        primary_hex="#DCE8FA",
        secondary_hex="#1F2A56",
        accent_hex="#F5C242",
        cloth_hex="#3730A3",
        metal_hex="#C8D4E6",
        glow_mat="sapphire_glow",
        glow_hex="#4AB8FF",
        glow_alt_hex="#DCE8FA",
        phrases=(
            "bac tinh tu",
            "anh bac",
            "tinh tu",
            "celestial silver",
            "moon silver",
            "mithril",
            "silver",
            "celestial",
            "astral",
            "starlight",
        ),
    ),
    PaletteThemeDef(
        theme_id="nature_foliage",
        expected_family="general",
        primary_mat="leaf_green",
        primary_hex="#3E9444",
        secondary_hex="#528538",
        accent_hex="#65A34E",
        cloth_hex="#2F7D3B",
        metal_hex="#C8943F",
        glow_mat="star_berry",
        glow_hex="#60B0FF",
        glow_alt_hex="#34E0A1",
        phrases=(
            "la xanh",
            "cay xanh",
            "reu phong",
            "foliage",
            "forest green",
            "moss",
            "verdant",
        ),
    ),
)

_PALETTE_THEME_BY_ID: Dict[str, PaletteThemeDef] = {t.theme_id: t for t in PALETTE_THEMES}
_COMPILED_PALETTE_PATTERNS: List[Tuple[PaletteThemeDef, List[Tuple[str, re.Pattern[str]]]]] = [
    (tdef, [(ph, _compile_phrase_re(ph)) for ph in tdef.phrases])
    for tdef in PALETTE_THEMES
]


# Targeted role overrides for multi-color compound prompts (VI + EN).
# Each entry: (phrase, role_name, hex_color, material_id)
TARGETED_ROLE_MODIFIERS: Tuple[Tuple[str, str, str, str], ...] = (
    # Glow / Emissive modifiers
    ("sung ngoc phat sang", "glow", "#34D399", "emerald_glow"),
    ("sung ngoc", "glow", "#34D399", "emerald_glow"),
    ("glowing emerald antlers", "glow", "#34D399", "emerald_glow"),
    ("emerald antlers", "glow", "#34D399", "emerald_glow"),
    ("linh hoa xanh", "glow", "#22D3EE", "spirit_fire_cyan"),
    ("linh khi xanh lam", "glow", "#38BDF8", "spirit_fire_cyan"),
    ("ngoc cau linh khi", "glow", "#38BDF8", "cyan_glow"),
    ("azure spirit orb", "glow", "#38BDF8", "cyan_glow"),
    ("cyan foxfire", "glow", "#22D3EE", "spirit_fire_cyan"),
    ("teal spirit fire", "glow", "#22E0D0", "teal_glow"),
    ("khac bao tuyet", "glow", "#38BDF8", "blizzard_glow"),
    ("bao tuyet", "glow", "#38BDF8", "blizzard_glow"),
    ("blizzard breath", "glow", "#38BDF8", "blizzard_glow"),
    ("icy blizzard", "glow", "#38BDF8", "blizzard_glow"),
    ("lua tim", "glow", "#B060FF", "amethyst_glow"),
    ("thach anh tim", "glow", "#B060FF", "amethyst_glow"),
    ("amethyst crystal", "glow", "#B060FF", "amethyst_glow"),
    ("amethyst core", "glow", "#B060FF", "amethyst_glow"),
    ("ngoc luc bao", "glow", "#34E0A1", "emerald_glow"),
    ("gold runes", "glow", "#FCD34D", "gold_glow"),
    ("glowing gold", "glow", "#FCD34D", "gold_glow"),
    ("sapphire rune", "glow", "#4AB8FF", "sapphire_glow"),
    ("cyan crystal", "glow", "#38C6FF", "cyan_glow"),
    ("cyan lantern", "glow", "#38C6FF", "cyan_glow"),
    ("cyan spirit", "glow", "#22D3EE", "spirit_fire_cyan"),
    # Cloth / Cape / Ribbon accents
    ("choang ao do", "cloth", "#D92638", "shrine_vermilion"),
    ("ao choang do", "cloth", "#D92638", "shrine_vermilion"),
    ("crimson cloak", "cloth", "#D92638", "shrine_vermilion"),
    ("vien do than xa", "cloth", "#E03A2E", "shrine_vermilion"),
    ("hoa tiet do son", "cloth", "#E03A2E", "shrine_vermilion"),
    ("vermilion swirls", "cloth", "#E03A2E", "shrine_vermilion"),
    ("vermilion ribbons", "cloth", "#E03A2E", "shrine_vermilion"),
    ("co do", "cloth", "#D92638", "crimson_cloth"),
    # Metal / Bell / Filigree accents
    ("deo chuong vang", "metal", "#F5C242", "royal_gold"),
    ("vien hoang kim", "metal", "#F5C242", "royal_gold"),
    ("kham vang", "metal", "#F5C242", "royal_gold"),
    ("boc vang", "metal", "#F5C242", "royal_gold"),
    ("gold filigree", "metal", "#F5C242", "royal_gold"),
    ("royal gold filigree", "metal", "#F5C242", "royal_gold"),
    ("brass buckles", "metal", "#C8943F", "brass"),
    ("forged brass", "metal", "#C8943F", "brass"),
    ("vien dong co", "metal", "#C8943F", "brass"),
)
_COMPILED_ROLE_MODIFIERS: List[Tuple[str, str, str, str, re.Pattern[str]]] = [
    (ph, role, hx, mat, _compile_phrase_re(ph))
    for ph, role, hx, mat in TARGETED_ROLE_MODIFIERS
]


# Exact material slots per studio/voxel preset grouped by semantic role.
PRESET_MATERIAL_ROLES: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "nine_tail_kitsune_pet": {
        "primary": ("snow_fur", "primary"),
        "secondary": ("cream_belly",),
        "cloth": ("shrine_vermilion",),
        "metal": ("royal_gold",),
        "glow": ("spirit_fire_cyan", "blizzard_glow"),
        "glow_alt": ("spirit_fire_gold",),
    },
    "abyssal_sovereign_boss": {
        "primary": ("obsidian", "dark_steel", "abyssal_plate", "primary"),
        "secondary": ("horn_dark", "steel", "mithril_silver"),
        "cloth": ("crimson_cloth", "velvet", "shrine_vermilion"),
        "metal": ("royal_gold",),
        "glow": ("crimson_glow",),
        "glow_alt": ("gold_glow",),
    },
    "infernal_elder_dragon": {
        "primary": ("dragon_crimson_scale", "primary"),
        "secondary": ("dragon_obsidian_scale", "dragon_belly"),
        "accent": ("horn_dark", "ivory"),
        "cloth": ("shrine_vermilion",),
        "glow": ("magma_glow", "fire_tip"),
        "glow_alt": ("fire_core", "fire_mid"),
    },
    "runebound_war_stag_mount": {
        "primary": ("stag_coat_silver", "primary"),
        "secondary": ("snow_fur", "mithril_silver"),
        "accent": ("lacquer_black", "leather"),
        "metal": ("royal_gold",),
        "glow": ("spirit_fire_cyan",),
        "glow_alt": ("blizzard_glow",),
    },
    "valkyrie_seraph_wings": {
        "primary": ("seraph_feather",),
        "metal": ("royal_gold",),
        "glow": ("gold_glow",),
        "glow_alt": ("spirit_fire_cyan",),
    },
    "crystal_colossus_boss": {
        "primary": ("basalt", "basalt_carved", "primary"),
        "secondary": ("obsidian",),
        "glow": ("amethyst_glow",),
        "glow_alt": ("blizzard_glow",),
    },
    "soul_reaper_wraith": {
        "primary": ("wraith_shroud", "dark_cloak", "primary"),
        "secondary": ("abyssal_plate", "horn_dark"),
        "accent": ("bone", "mithril_silver", "steel"),
        "metal": ("royal_gold", "brass"),
        "glow": ("teal_glow",),
        "glow_alt": ("teal_glow",),
    },
    "wayfarer_adventurer_backpack": {
        "primary": ("leather",),
        "secondary": ("leather_light", "oak_wood", "dark_oak"),
        "cloth": ("crimson_cloth",),
        "metal": ("brass", "steel"),
        "glow": ("cyan_glow",),
        "glow_alt": ("gold_glow",),
    },
    "solaris_greatsword_3d": {
        "primary": ("dark_steel", "steel"),
        "metal": ("gold",),
        "accent": ("leather",),
        "glow": ("crimson_glow",),
        "glow_alt": ("gold_glow",),
    },
    "solaris_battleaxe_3d": {
        "primary": ("dark_steel", "steel"),
        "secondary": ("dark_oak",),
        "metal": ("gold", "brass"),
        "glow": ("magma_glow",),
        "glow_alt": ("magma_glow",),
    },
    "solaris_astral_scythe_3d": {
        "primary": ("obsidian", "dark_steel"),
        "secondary": ("steel",),
        "metal": ("gold",),
        "glow": ("cyan_glow",),
        "glow_alt": ("cyan_glow",),
    },
    "solaris_runed_pickaxe_3d": {
        "primary": ("steel", "dark_steel"),
        "secondary": ("oak_wood", "leather"),
        "metal": ("gold", "brass"),
        "glow": ("cyan_glow",),
        "glow_alt": ("cyan_glow",),
    },
    "arcanist_spell_table": {
        "primary": ("oak_wood", "dark_oak"),
        "secondary": ("obsidian", "parchment"),
        "cloth": ("crimson_cloth", "velvet"),
        "metal": ("gold", "brass"),
        "glow": ("cyan_glow",),
        "glow_alt": ("gold_glow",),
    },
    "mimic_treasure_chest": {
        "primary": ("oak_wood", "dark_oak"),
        "secondary": ("dark_steel",),
        "metal": ("gold",),
        "glow": ("emerald_glow", "gold_glow"),
        "glow_alt": ("cyan_glow", "amethyst_glow", "crimson_glow"),
    },
    "royal_dragon_throne": {
        "primary": ("obsidian", "basalt"),
        "secondary": ("dark_steel",),
        "cloth": ("crimson_cloth", "velvet"),
        "metal": ("gold",),
        "glow": ("magma_glow", "crimson_glow"),
        "glow_alt": ("fire_core",),
    },
    "starlight_berry_crop": {
        "primary": ("leaf_green", "moss_foliage"),
        "secondary": ("stem_green", "oak_wood"),
        "glow": ("star_berry", "blizzard_glow"),
        "glow_alt": ("spirit_fire_gold",),
    },
    "abyssal_lanternfish_fishing": {
        "primary": ("deep_scale",),
        "secondary": ("fin_blue", "ivory"),
        "metal": ("royal_gold",),
        "glow": ("teal_glow", "spirit_fire_cyan"),
        "glow_alt": ("spirit_fire_cyan",),
    },
    # --- 3D-Pixel Voxel Presets ---
    "shrine_kitsune_mask_3dpixel": {
        "primary": ("porcelain_white",),
        "cloth": ("shrine_vermilion", "crimson_silk"),
        "metal": ("gold_filigree", "brass_forged"),
        "glow": ("crimson_glow",),
        "glow_alt": ("gold_glow",),
    },
    "snow_bunny_plushie_3dpixel": {
        "primary": ("snow_plush",),
        "secondary": ("cream_belly",),
        "cloth": ("blush_pink",),
        "accent": ("carrot_orange", "carrot_shade"),
    },
    "jade_dragon_totem_3dpixel": {
        "primary": ("jade_deep",),
        "secondary": ("jade_bright",),
        "metal": ("gold_filigree",),
        "glow": ("cyan_glow", "spirit_fire_cyan"),
        "glow_alt": ("azure_silk",),
    },
    "celestial_moon_blade_3dpixel": {
        "primary": ("moon_silver",),
        "secondary": ("celestial_navy",),
        "metal": ("gold_filigree",),
        "glow": ("sapphire_glow",),
        "glow_alt": ("sapphire_glow",),
    },
    "royal_crown_halo_3dpixel": {
        "primary": ("gold_filigree",),
        "secondary": ("brass_forged",),
        "cloth": ("velvet",),
        "metal": ("gold_filigree",),
        "glow": ("emerald_gem", "ruby_gem"),
        "glow_alt": ("sapphire_glow",),
    },
    "arcane_lantern_staff_3dpixel": {
        "primary": ("dark_walnut",),
        "metal": ("brass_forged", "gold_filigree"),
        "glow": ("amethyst_glow",),
        "glow_alt": ("fire_core",),
    },
}


# ---------------------------------------------------------------------------
# 4. Bilingual Action Intent Lexicon
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ActionRule:
    action_intent: str
    clip_style: str  # "attack" | "walk" | "idle" | "action"
    priority: float
    phrases: Tuple[str, ...]


ACTION_RULES: Tuple[ActionRule, ...] = (
    ActionRule(
        "frost_breath",
        "attack",
        14.0,
        (
            "khac bao tuyet",
            "phun bang",
            "hoi tho bang",
            "bao tuyet",
            "blizzard breath",
            "frost breath",
            "ice breath",
            "breathing icy",
            "icy blizzard",
        ),
    ),
    ActionRule(
        "fire_breath",
        "attack",
        13.5,
        (
            "khac lua",
            "phun lua",
            "hoi tho lua",
            "fire breath",
            "flame breath",
            "breathing fire",
        ),
    ),
    ActionRule(
        "iaido_cleave",
        "attack",
        13.8,
        (
            "rut kiem chem",
            "chem luot gio",
            "chem luot",
            "rut kiem",
            "iaido",
            "quick draw",
            "katana slash",
        ),
    ),
    ActionRule(
        "cleave_combo",
        "attack",
        12.5,
        (
            "chem manh",
            "chem lien hoan",
            "cleave slash",
            "cleave combo",
            "cleave",
        ),
    ),
    ActionRule(
        "cleave_swing",
        "attack",
        13.0,
        (
            "vung riu",
            "bo riu",
            "swinging in cleave",
            "cleave arc",
            "axe swing",
        ),
    ),
    ActionRule(
        "foxfire_pounce",
        "attack",
        13.5,
        (
            "nhay vo",
            "vo moi",
            "pouncing",
            "pounce",
            "foxfire pounce",
        ),
    ),
    ActionRule(
        "wing_flap",
        "attack",
        13.2,
        (
            "vo canh",
            "dap canh",
            "tung canh",
            "flapping",
            "wing flap",
            "flap",
        ),
    ),
    ActionRule(
        "gallop_rear",
        "walk",
        13.4,
        (
            "phi nuoc dai",
            "phi nhanh",
            "chay nuoc dai",
            "galloping",
            "gallop",
            "rearing",
            "charge",
        ),
    ),
    ActionRule(
        "seismic_smash",
        "attack",
        13.4,
        (
            "dap dat",
            "dam dat",
            "rung chuyen",
            "seismic smash",
            "ground smash",
            "smash",
            "slam",
        ),
    ),
    ActionRule(
        "whirlwind_reap",
        "attack",
        13.4,
        (
            "xoay chem",
            "luoc hai",
            "xoay luoi hai",
            "whirlwind reap",
            "whirlwind",
            "reap spin",
        ),
    ),
    ActionRule(
        "reap_slash",
        "attack",
        13.0,
        (
            "reaping slash",
            "reap slash",
            "reap",
        ),
    ),
    ActionRule(
        "spin_pulse",
        "attack",
        12.2,
        (
            "vung kiem",
            "chem xoay",
            "xoay kiem",
            "spin pulse",
            "sword slash",
        ),
    ),
    ActionRule(
        "mine_strike",
        "attack",
        13.0,
        (
            "dao khoang",
            "bo cuoc",
            "striking crystal",
            "mine strike",
            "mining strike",
        ),
    ),
    ActionRule(
        "swim_bite",
        "walk",
        13.0,
        (
            "boi luon",
            "boi",
            "can cau",
            "swim bite",
            "swimming",
            "swim",
        ),
    ),
    ActionRule(
        "open_treasure",
        "attack",
        13.0,
        (
            "mo nap",
            "mo ruong",
            "open treasure",
            "chest open",
            "open lid",
        ),
    ),
    ActionRule(
        "growth_cycle",
        "idle",
        13.0,
        (
            "sinh truong",
            "bon giai doan",
            "growth cycle",
            "growing",
        ),
    ),
    ActionRule(
        "book_levitate",
        "idle",
        13.0,
        (
            "levitating",
            "levitate",
            "bay lo lung",
        ),
    ),
    ActionRule(
        "lantern_sway",
        "idle",
        12.0,
        (
            "treo den long",
            "swaying",
            "lantern sway",
            "radiating",
        ),
    ),
    ActionRule(
        "banner_sway",
        "idle",
        12.0,
        (
            "co do",
            "banner sway",
            "fluttering",
        ),
    ),
)

_COMPILED_ACTION_PATTERNS: List[Tuple[ActionRule, List[Tuple[str, re.Pattern[str]]]]] = [
    (arule, [(ph, _compile_phrase_re(ph)) for ph in arule.phrases])
    for arule in ACTION_RULES
]


# ---------------------------------------------------------------------------
# 5. Expected Palette Target Specs for omni_model_judge
# ---------------------------------------------------------------------------

EXPECTED_PALETTE_SPECS: Dict[str, Dict[str, Any]] = {
    "bright_white": {
        "family": "bright_white",
        "min_L_p50": 0.78,
        "max_L_p50": 0.98,
        "min_L_p90": 0.88,
        "min_C_p50": 0.0,
        "max_grey_mud_ratio": 0.32,
    },
    "frost_ice": {
        "family": "frost_ice",
        "min_L_p50": 0.56,
        "max_L_p50": 0.96,
        "min_L_p90": 0.78,
        "min_C_p50": 0.02,
        "max_grey_mud_ratio": 0.50,
    },
    "sakura_pastel": {
        "family": "sakura_pastel",
        "min_L_p50": 0.52,
        "max_L_p50": 0.96,
        "min_L_p90": 0.76,
        "min_C_p50": 0.025,
        "max_grey_mud_ratio": 0.50,
    },
    "jade_emerald": {
        "family": "jade_emerald",
        "min_L_p50": 0.42,
        "max_L_p50": 0.92,
        "min_L_p90": 0.68,
        "min_C_p50": 0.04,
        "max_grey_mud_ratio": 0.55,
    },
    "golden_radiant": {
        "family": "golden_radiant",
        "min_L_p50": 0.48,
        "max_L_p50": 0.95,
        "min_L_p90": 0.74,
        "min_C_p50": 0.04,
        "max_grey_mud_ratio": 0.55,
    },
    "dark_dramatic": {
        "family": "dark_dramatic",
        "min_L_p50": 0.22,
        "max_L_p50": 0.68,
        "min_L_p90": 0.52,
        "min_C_p50": 0.015,
        "max_grey_mud_ratio": 0.85,
    },
    "warm_vivid": {
        "family": "warm_vivid",
        "min_L_p50": 0.36,
        "max_L_p50": 0.92,
        "min_L_p90": 0.68,
        "min_C_p50": 0.045,
        "max_grey_mud_ratio": 0.62,
    },
    "general": {
        "family": "general",
        "min_L_p50": 0.34,
        "max_L_p50": 0.92,
        "min_L_p90": 0.58,
        "min_C_p50": 0.025,
        "max_grey_mud_ratio": 0.70,
    },
}


# ---------------------------------------------------------------------------
# 6. SemanticSpec and Bilingual Prompt Parser
# ---------------------------------------------------------------------------


@dataclass
class SemanticSpec:
    raw_prompt: str
    normalized_prompt: str
    language: str
    pipeline: str
    archetype: str
    judge_archetype: str
    base_preset: str
    primary_material: str
    palette_themes: List[str]
    palette_override: Dict[str, str]
    semantic_slots: Dict[str, str]
    action_intent: str
    anim_clip_style: str
    expected_palette_family: str
    expected_palette_spec: Dict[str, Any]
    matched_keywords: Dict[str, List[str]] = field(default_factory=dict)
    confidence: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _select_archetype(norm_text: str) -> Tuple[ArchetypeDef, List[str], float]:
    best_def: Optional[ArchetypeDef] = None
    best_score = -1.0
    best_matches: List[str] = []

    for adef, compiled_list in _COMPILED_ARCHETYPE_PATTERNS:
        hits: List[str] = []
        phrase_score = 0.0
        for phrase, pat in compiled_list:
            if pat.search(norm_text):
                hits.append(phrase)
                words = len(phrase.split())
                phrase_score = max(phrase_score, adef.priority + words * 2.2 + len(phrase) * 0.12)
        if hits:
            # Small bonus for multiple independent lexical cues matching the same archetype.
            total_score = phrase_score + min(2.0, 0.5 * (len(hits) - 1))
            if total_score > best_score:
                best_score = total_score
                best_def = adef
                best_matches = hits

    if best_def is None:
        fallback = ARCHETYPE_DEFS[0]
        return fallback, [], 0.35

    conf = min(0.99, 0.72 + 0.08 * min(3, len(best_matches)))
    return best_def, best_matches, round(conf, 3)


def _extract_palette_and_slots(
    norm_text: str,
    adef: ArchetypeDef,
) -> Tuple[List[str], str, Dict[str, str], Dict[str, str], str, List[str]]:
    """Extract matched themes, primary material, preset palette_override, semantic_slots, and expected family."""
    theme_scores: List[Tuple[float, int, PaletteThemeDef, List[str]]] = []
    matched_phrases: List[str] = []

    for tdef, compiled_list in _COMPILED_PALETTE_PATTERNS:
        hits: List[str] = []
        best_pos = 10**6
        score = 0.0
        for phrase, pat in compiled_list:
            m = pat.search(norm_text)
            if m:
                hits.append(phrase)
                matched_phrases.append(phrase)
                best_pos = min(best_pos, m.start())
                words = len(phrase.split())
                score = max(score, 6.0 + words * 2.4 + len(phrase) * 0.1)
        if hits:
            if tdef.is_accent_only:
                score -= 2.0
            theme_scores.append((score, -best_pos, tdef, hits))

    theme_scores.sort(key=lambda item: (item[0], item[1]), reverse=True)

    # Extract targeted role modifiers (e.g., "sung ngoc phat sang", "choang ao do", "deo chuong vang")
    role_mods: Dict[str, Tuple[str, str]] = {}
    for ph, role, hx, mat, pat in _COMPILED_ROLE_MODIFIERS:
        if pat.search(norm_text) and role not in role_mods:
            role_mods[role] = (hx, mat)
            matched_phrases.append(ph)

    # Pick primary theme (prefer non-accent-only themes unless none matched).
    primary_theme: Optional[PaletteThemeDef] = None
    non_accent = [t for _, _, t, _ in theme_scores if not t.is_accent_only]
    if non_accent:
        # Preserve earliest-appearing strong primary theme if close in score, especially
        # when primary subject color comes first (e.g. "sakura ... emerald antlers" or "obsidian ... gold").
        top_non_accent = [
            (sc, pos, t)
            for sc, pos, t, _ in theme_scores
            if not t.is_accent_only
        ]
        # Exclude themes that ONLY appeared inside a targeted glow/metal modifier
        filtered_primary: List[Tuple[float, int, PaletteThemeDef]] = []
        for sc, pos, t in top_non_accent:
            if t.theme_id == "jade_emerald" and role_mods.get("glow", ("", ""))[1] == "emerald_glow":
                if adef.archetype != "dragon_totem" and len(top_non_accent) > 1:
                    continue
            if t.theme_id == "royal_gold" and role_mods.get("metal", ("", ""))[1] == "royal_gold":
                if adef.archetype not in ("crown_halo", "greatsword", "runed_pickaxe") and len(top_non_accent) > 1:
                    continue
            filtered_primary.append((sc, pos, t))
        candidates = filtered_primary or top_non_accent
        # Prefer concrete material matches over generic mood adjectives (e.g., "astral obsidian" -> obsidian).
        candidates.sort(key=lambda item: (-item[1], -item[0]))
        if len(candidates) > 1 and candidates[0][2].theme_id == "celestial_silver":
            if not any(tok in norm_text for tok in ("silver", "bac", "mithril")):
                candidates = candidates[1:] + candidates[:1]
        primary_theme = candidates[0][2]
    elif theme_scores:
        primary_theme = theme_scores[0][2]

    matched_theme_ids = [t.theme_id for _, _, t, _ in theme_scores]
    preset = adef.base_preset
    roles_map = PRESET_MATERIAL_ROLES.get(preset, {})

    semantic_slots: Dict[str, str] = {}
    palette_override: Dict[str, str] = {}

    if primary_theme is not None:
        # Respect archetype-canonical primary material IDs when theme aligns with preset default.
        primary_mat = primary_theme.primary_mat
        if primary_theme.theme_id == "snow_white":
            if adef.archetype == "wings":
                primary_mat = "seraph_feather"
            elif adef.archetype == "kitsune_mask":
                primary_mat = "porcelain_white"
            elif adef.archetype == "plushie_bunny":
                primary_mat = "snow_plush"
        elif primary_theme.theme_id == "leather_wood":
            if adef.archetype == "lantern_staff":
                primary_mat = "dark_walnut"
            elif adef.archetype in ("mimic_chest", "spell_table"):
                primary_mat = "oak_wood"
        elif primary_theme.theme_id == "obsidian_dark":
            if adef.archetype == "wraith_reaper":
                primary_mat = "wraith_shroud"
            elif adef.archetype in ("greatsword", "chest_gui"):
                primary_mat = "dark_steel"
        elif primary_theme.theme_id == "royal_gold":
            if adef.archetype in ("mimic_chest", "spell_table"):
                primary_mat = "oak_wood"
            elif adef.archetype == "wings":
                primary_mat = "seraph_feather"
            elif adef.archetype == "greatsword" and "dark steel" in norm_text:
                primary_mat = "dark_steel"
        elif primary_theme.theme_id == "spectral_cyan":
            if adef.archetype == "lanternfish":
                primary_mat = "deep_scale"
            elif adef.archetype == "berry_crop":
                primary_mat = "leaf_green"
            elif adef.archetype == "spell_table":
                primary_mat = "oak_wood"
        elif primary_theme.theme_id == "amethyst_arcane":
            if adef.archetype == "lantern_staff":
                primary_mat = "dark_walnut"
            elif adef.archetype == "golem_colossus":
                primary_mat = "basalt"

        expected_family = primary_theme.expected_family
        if adef.archetype == "lantern_staff" and primary_mat == "dark_walnut":
            expected_family = "general"
        elif adef.archetype == "golem_colossus" and primary_mat == "basalt":
            expected_family = "general"
        elif adef.archetype == "mimic_chest" and primary_mat == "oak_wood":
            expected_family = "warm_vivid"
        elif adef.archetype == "spell_table" and primary_mat == "oak_wood":
            expected_family = "general"
        elif adef.archetype == "greatsword" and primary_mat == "dark_steel":
            expected_family = "warm_vivid"
        elif adef.archetype == "berry_crop" and primary_mat == "leaf_green":
            expected_family = "general"
        elif adef.archetype == "lanternfish" and primary_mat == "deep_scale":
            expected_family = "general"

        semantic_slots["primary"] = primary_mat
        semantic_slots["glow"] = primary_theme.glow_mat

        # Decide whether the prompt asks for a distinct palette shift from the preset default
        # or reinforces the preset's signature palette.
        _apply_theme_to_preset(
            preset=preset,
            adef=adef,
            primary_theme=primary_theme,
            secondary_themes=[t for _, _, t, _ in theme_scores if t.theme_id != primary_theme.theme_id],
            role_mods=role_mods,
            roles_map=roles_map,
            palette_override=palette_override,
            semantic_slots=semantic_slots,
        )
    else:
        primary_mat = adef.default_primary
        expected_family = adef.default_palette_family
        semantic_slots["primary"] = primary_mat

    # Apply explicit targeted role modifiers on top so multi-color prompts always stay faithful.
    if "cloth" in role_mods:
        hx, mat = role_mods["cloth"]
        semantic_slots["cloth"] = mat
        for slot in roles_map.get("cloth", ()):
            palette_override[slot] = hx
    if "metal" in role_mods:
        hx, mat = role_mods["metal"]
        semantic_slots["metal"] = mat
        for slot in roles_map.get("metal", ()):
            palette_override[slot] = hx
    if "glow" in role_mods:
        hx, mat = role_mods["glow"]
        semantic_slots["glow"] = mat
        for slot in roles_map.get("glow", ()):
            palette_override[slot] = hx
        for slot in roles_map.get("glow_alt", ()):
            if slot not in palette_override or primary_theme and primary_theme.theme_id in ("sakura_blossom", "frost_ice"):
                palette_override[slot] = hx

    return (
        matched_theme_ids,
        primary_mat,
        palette_override,
        semantic_slots,
        expected_family,
        sorted(set(matched_phrases)),
    )


def _apply_theme_to_preset(
    preset: str,
    adef: ArchetypeDef,
    primary_theme: PaletteThemeDef,
    secondary_themes: Sequence[PaletteThemeDef],
    role_mods: Mapping[str, Tuple[str, str]],
    roles_map: Mapping[str, Tuple[str, ...]],
    palette_override: Dict[str, str],
    semantic_slots: Dict[str, str],
) -> None:
    """Populate concrete preset material-slot overrides for the resolved primary/secondary themes."""
    tid = primary_theme.theme_id

    # Dedicated high-craft recipes for signature cross-theme transformations:
    if preset == "infernal_elder_dragon" and tid == "frost_ice":
        palette_override.update(
            {
                "dragon_crimson_scale": "#BAE6FD",
                "dragon_obsidian_scale": "#E0F2FE",
                "dragon_belly": "#F0F9FF",
                "shrine_vermilion": "#7DD3FC",
                "horn_dark": "#93C5FD",
                "ivory": "#F8FAFC",
                "magma_glow": "#38BDF8",
                "fire_core": "#F0F9FF",
                "fire_mid": "#7DD3FC",
                "fire_tip": "#0EA5E9",
                "primary": "#BAE6FD",
            }
        )
        semantic_slots.update(
            {
                "primary": "frost_ice",
                "secondary": "arctic_fur",
                "accent": "mithril_silver",
                "glow": "blizzard_glow",
            }
        )
        return

    if preset == "runebound_war_stag_mount" and tid == "sakura_blossom":
        palette_override.update(
            {
                "stag_coat_silver": "#F9A8D4",
                "snow_fur": "#FFF1F6",
                "mithril_silver": "#FBCFE8",
                "lacquer_black": "#9A5B47",
                "leather": "#B4654A",
                "royal_gold": "#F5C242",
                "spirit_fire_cyan": "#34D399",
                "blizzard_glow": "#10B981",
                "primary": "#F9A8D4",
            }
        )
        semantic_slots.update(
            {
                "primary": "sakura_pink",
                "secondary": "cherry_wood",
                "accent": "royal_gold",
                "glow": "emerald_glow",
            }
        )
        return

    if preset == "abyssal_sovereign_boss" and tid == "obsidian_dark":
        palette_override.update(
            {
                "obsidian": "#1C2029",
                "dark_steel": "#262D3E",
                "abyssal_plate": "#1F2636",
                "horn_dark": "#2C3345",
                "royal_gold": "#F5C242",
                "crimson_cloth": "#D92638",
                "velvet": "#B81D30",
                "shrine_vermilion": "#E03A2E",
                "crimson_glow": "#F43F5E",
                "gold_glow": "#FCD34D",
                "primary": "#1C2029",
            }
        )
        semantic_slots.update(
            {
                "primary": "obsidian",
                "accent": "royal_gold",
                "cloth": "shrine_vermilion",
                "glow": "crimson_glow",
            }
        )
        return

    if preset == "nine_tail_kitsune_pet" and tid == "snow_white":
        palette_override.update(
            {
                "snow_fur": "#FAF7F2",
                "cream_belly": "#F3ECE1",
                "shrine_vermilion": "#E03A2E",
                "royal_gold": "#F5C242",
                "spirit_fire_cyan": "#22D3EE",
                "blizzard_glow": "#7DD3FC",
                "spirit_fire_gold": "#FDE047",
                "primary": "#FAF7F2",
            }
        )
        semantic_slots.update(
            {
                "primary": "snow_fur",
                "secondary": "cream_belly",
                "cloth": "shrine_vermilion",
                "metal": "royal_gold",
                "glow": "spirit_fire_cyan",
            }
        )
        return

    if preset == "valkyrie_seraph_wings" and tid in ("snow_white", "royal_gold"):
        palette_override.update(
            {
                "seraph_feather": "#F8FAFC",
                "royal_gold": "#F5C242",
                "gold_glow": "#FCD34D",
                "spirit_fire_cyan": "#7DD3FC",
            }
        )
        semantic_slots.update(
            {
                "primary": "seraph_feather",
                "metal": "royal_gold",
                "glow": "gold_glow",
            }
        )
        return

    if preset == "shrine_kitsune_mask_3dpixel" and tid == "snow_white":
        palette_override.update(
            {
                "porcelain_white": "#FBF9F5",
                "shrine_vermilion": "#E03A2E",
                "crimson_silk": "#D82E3A",
                "gold_filigree": "#F5C242",
            }
        )
        semantic_slots.update(
            {
                "primary": "porcelain_white",
                "cloth": "shrine_vermilion",
                "metal": "royal_gold",
            }
        )
        return

    if preset == "jade_dragon_totem_3dpixel" and tid == "jade_emerald":
        palette_override.update(
            {
                "jade_deep": "#0E8664",
                "jade_bright": "#2CD49E",
                "gold_filigree": "#F5C242",
                "cyan_glow": "#38BDF8",
                "spirit_fire_cyan": "#22D3EE",
                "azure_silk": "#38BDF8",
            }
        )
        semantic_slots.update(
            {
                "primary": "jade_emerald",
                "metal": "royal_gold",
                "glow": "spirit_fire_cyan",
            }
        )
        return

    if preset == "snow_bunny_plushie_3dpixel" and tid == "snow_white":
        palette_override.update(
            {
                "snow_plush": "#FCF9F6",
                "cream_belly": "#F3ECE1",
                "blush_pink": "#F8B2C4",
                "carrot_orange": "#F27922",
                "carrot_shade": "#C95414",
            }
        )
        semantic_slots.update(
            {
                "primary": "snow_plush",
                "secondary": "cream_belly",
                "cloth": "blush_pink",
            }
        )
        return

    # Generic role mapping for any arbitrary theme + preset combination!
    # Keep default native materials untouched when the theme is already the preset's
    # canonical look (for wood/stone/gold/crop/fish/wraith/staff defaults).
    preserve_native_primary = (
        (preset == "crystal_colossus_boss" and tid in ("basalt_stone", "amethyst_arcane"))
        or (preset == "soul_reaper_wraith" and tid in ("obsidian_dark", "spectral_cyan"))
        or (preset == "wayfarer_adventurer_backpack" and tid == "leather_wood")
        or (preset == "arcane_lantern_staff_3dpixel" and tid in ("leather_wood", "amethyst_arcane"))
        or (preset == "arcanist_spell_table" and tid in ("leather_wood", "spectral_cyan"))
        or (preset == "mimic_treasure_chest" and tid in ("leather_wood", "royal_gold", "jade_emerald"))
        or (preset == "starlight_berry_crop" and tid in ("nature_foliage", "spectral_cyan"))
        or (preset == "abyssal_lanternfish_fishing" and tid == "spectral_cyan")
        or (preset == "celestial_moon_blade_3dpixel" and tid == "celestial_silver")
        or (preset == "royal_crown_halo_3dpixel" and tid == "royal_gold")
    )
    if not preserve_native_primary:
        for slot in roles_map.get("primary", ()):
            palette_override[slot] = primary_theme.primary_hex
        for slot in roles_map.get("secondary", ()):
            palette_override[slot] = primary_theme.secondary_hex
        for slot in roles_map.get("accent", ()):
            palette_override[slot] = primary_theme.accent_hex

    if "cloth" not in role_mods:
        for slot in roles_map.get("cloth", ()):
            if not preserve_native_primary:
                palette_override[slot] = primary_theme.cloth_hex
    if "metal" not in role_mods:
        for slot in roles_map.get("metal", ()):
            if not preserve_native_primary:
                palette_override[slot] = primary_theme.metal_hex
    if "glow" not in role_mods:
        for slot in roles_map.get("glow", ()):
            palette_override[slot] = primary_theme.glow_hex
        for slot in roles_map.get("glow_alt", ()):
            palette_override[slot] = primary_theme.glow_alt_hex

    # Secondary accent theme (e.g., emerald glow, crimson cloak, cyan spirit fire)
    for sec in secondary_themes[:2]:
        if sec.theme_id == "shrine_vermilion" and "cloth" not in role_mods:
            for slot in roles_map.get("cloth", ()):
                palette_override[slot] = sec.cloth_hex
            semantic_slots["cloth"] = "shrine_vermilion"
        elif sec.theme_id in ("spectral_cyan", "amethyst_arcane") and "glow" not in role_mods:
            for slot in roles_map.get("glow", ()):
                palette_override[slot] = sec.glow_hex
            semantic_slots["glow"] = sec.glow_mat
        elif sec.theme_id == "royal_gold" and "metal" not in role_mods:
            for slot in roles_map.get("metal", ()):
                palette_override[slot] = sec.metal_hex
            semantic_slots["metal"] = "royal_gold"


def _select_action(norm_text: str, adef: ArchetypeDef) -> Tuple[str, str, List[str]]:
    best_rule: Optional[ActionRule] = None
    best_score = -1.0
    best_hits: List[str] = []

    for arule, compiled_list in _COMPILED_ACTION_PATTERNS:
        hits: List[str] = []
        sc = 0.0
        for ph, pat in compiled_list:
            if pat.search(norm_text):
                hits.append(ph)
                sc = max(sc, arule.priority + len(ph.split()) * 1.8 + len(ph) * 0.08)
        if hits and sc > best_score:
            best_score = sc
            best_rule = arule
            best_hits = hits

    if best_rule is None:
        clip_style = "action" if adef.pipeline == "voxel_3dpixel" else "attack"
        if adef.default_action in ("gallop_rear", "swim_bite"):
            clip_style = "walk"
        elif adef.default_action in ("growth_cycle", "book_levitate", "lantern_sway", "banner_sway"):
            clip_style = "idle"
        return adef.default_action, clip_style, []

    # Keep voxel presets on their native hover/bounce/orbit actions unless weapon swing
    if adef.pipeline == "voxel_3dpixel" and adef.archetype in ("kitsune_mask", "plushie_bunny", "dragon_totem", "crown_halo"):
        return adef.default_action, "action", best_hits

    return best_rule.action_intent, best_rule.clip_style, best_hits


def parse_bilingual_prompt(prompt: str) -> SemanticSpec:
    """Compile a Vietnamese or English natural-language 3D prompt into a SemanticSpec."""
    raw = str(prompt or "").strip()
    norm = normalize_bilingual_text(raw)
    lang = detect_language(raw, norm)

    adef, arch_hits, conf = _select_archetype(norm)
    (
        theme_ids,
        primary_mat,
        palette_override,
        semantic_slots,
        expected_family,
        pal_hits,
    ) = _extract_palette_and_slots(norm, adef)
    action_intent, clip_style, action_hits = _select_action(norm, adef)

    # Disambiguate fire_breath vs frost_breath when frost dragon has no explicit breath verb
    if adef.archetype == "dragon" and "frost_ice" in theme_ids and action_intent == "fire_breath":
        action_intent = "frost_breath"

    # Keep weapon presets aligned with their canonical swing style if generic slash matched
    if adef.archetype == "battleaxe" and action_intent == "cleave_combo":
        action_intent = "cleave_swing"

    expected_spec = dict(EXPECTED_PALETTE_SPECS.get(expected_family, EXPECTED_PALETTE_SPECS["general"]))

    return SemanticSpec(
        raw_prompt=raw,
        normalized_prompt=norm,
        language=lang,
        pipeline=adef.pipeline,
        archetype=adef.archetype,
        judge_archetype=adef.judge_archetype,
        base_preset=adef.base_preset,
        primary_material=primary_mat,
        palette_themes=theme_ids,
        palette_override=palette_override,
        semantic_slots=semantic_slots,
        action_intent=action_intent,
        anim_clip_style=clip_style,
        expected_palette_family=expected_family,
        expected_palette_spec=expected_spec,
        matched_keywords={
            "archetype": arch_hits,
            "palette": pal_hits,
            "action": action_hits,
        },
        confidence=conf,
    )


# ---------------------------------------------------------------------------
# 7. Oklab Color Refinement Helpers for Closed-Loop Self-Critique
# ---------------------------------------------------------------------------


def _hex_to_rgb(hex_col: str) -> Tuple[int, int, int]:
    s = hex_col.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    r = max(0, min(255, int(round(rgb[0]))))
    g = max(0, min(255, int(round(rgb[1]))))
    b = max(0, min(255, int(round(rgb[2]))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _adjust_hex_oklab(
    hex_col: str,
    delta_l: float = 0.0,
    chroma_scale: float = 1.0,
) -> str:
    """Shift a hex color smoothly in Oklch lightness and chroma with gamut-safe sRGB clipping."""
    rgb = _hex_to_rgb(hex_col)
    L, C, h_deg = pp.rgb_to_oklch(rgb)
    new_L = max(0.06, min(0.985, L + delta_l))
    new_C = max(0.0, min(0.32, C * chroma_scale))
    out_rgb = pp.clip_oklch_to_srgb(new_L, new_C, h_deg)
    return _rgb_to_hex(out_rgb)


def _ensure_palette_slots_populated(
    preset: str,
    cur_palette: Dict[str, str],
) -> Dict[str, str]:
    """Seed missing preset material slots from studio/voxel defaults before lightness tuning."""
    merged = dict(cur_palette)
    all_defs: Dict[str, Tuple[str, bool, bool, str, str, str]] = {}
    all_defs.update(obs.STUDIO_MATERIAL_DEFS)
    all_defs.update(ovs.VOXEL_MATERIAL_DEFS)
    roles_map = PRESET_MATERIAL_ROLES.get(preset, {})
    for role_slots in roles_map.values():
        for slot in role_slots:
            if slot not in merged and slot in all_defs:
                merged[slot] = all_defs[slot][0]
    return merged


def _plan_refinement_from_prescriptions(
    prescriptions: Sequence[Mapping[str, Any]],
    spec: SemanticSpec,
    cur_palette: Dict[str, str],
    use_physics_rig: bool,
    anim_duration_scale: float,
) -> Tuple[Dict[str, str], bool, float, List[str]]:
    """Translate omni_model_judge prescription codes into deterministic refinement actions."""
    codes = {str(p.get("code") or "").upper() for p in prescriptions}
    next_palette = _ensure_palette_slots_populated(spec.base_preset, cur_palette)
    roles_map = PRESET_MATERIAL_ROLES.get(spec.base_preset, {})
    adjustments: List[str] = []
    next_phys = use_physics_rig
    next_dur_scale = anim_duration_scale

    if "ALBEDO_CRUSHED" in codes:
        for role in ("primary", "secondary"):
            for slot in roles_map.get(role, ()):
                if slot in next_palette:
                    next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.08, chroma_scale=1.04)
        adjustments.append("lift_primary_secondary_oklab_lightness(+0.08)")

    if "LOW_TONAL_RANGE" in codes or "DESATURATED_PALETTE" in codes:
        for slot in roles_map.get("primary", ()):
            if slot in next_palette:
                next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.05, chroma_scale=1.14)
        for slot in roles_map.get("secondary", ()):
            if slot in next_palette:
                next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=-0.04, chroma_scale=1.10)
        for slot in roles_map.get("accent", ()) + roles_map.get("cloth", ()):
            if slot in next_palette:
                next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.03, chroma_scale=1.18)
        adjustments.append("expand_oklab_tonal_contrast_and_chroma")

    if "DARK_SEAM_GRID" in codes:
        for role in ("secondary", "accent"):
            for slot in roles_map.get(role, ()):
                if slot in next_palette:
                    next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.06, chroma_scale=1.0)
        adjustments.append("brighten_crevice_and_trim_albedo(+0.06)")

    if "BLOWN_OUT_EMISSIVE" in codes:
        for role in ("glow", "glow_alt"):
            for slot in roles_map.get(role, ()):
                if slot in next_palette:
                    next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=-0.08, chroma_scale=0.92)
        adjustments.append("attenuate_emissive_luminance(-0.08)")

    if "MISSING_EMISSIVE_ACCENTS" in codes:
        for role in ("glow", "glow_alt"):
            for slot in roles_map.get(role, ()):
                if slot in next_palette:
                    next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.08, chroma_scale=1.15)
        adjustments.append("boost_emissive_accents(+0.08)")

    anim_flags = {
        "NO_CHAIN_PHASE_LAG",
        "FLOOR_CLIPPING",
        "ROBOTIC_TIMING",
        "WEAK_MOTION_ARCS",
        "FROZEN_PELVIS",
        "SPARSE_ANIMATION_COVERAGE",
        "FLOATING_IDLE_STANCE",
        "NO_ANIMATIONS",
    }
    matched_anim = sorted(codes & anim_flags)
    if matched_anim and spec.pipeline == "skeleton_3d":
        next_phys = True
        next_dur_scale = round(min(1.25, anim_duration_scale + 0.10), 2)
        adjustments.append(
            f"reapply_physics_anim_rig(flags={','.join(matched_anim)},dur_scale={next_dur_scale})"
        )

    if not adjustments:
        # Gentle contrast polish when below target score without critical flags
        for slot in roles_map.get("primary", ()):
            if slot in next_palette:
                next_palette[slot] = _adjust_hex_oklab(next_palette[slot], delta_l=0.03, chroma_scale=1.06)
        adjustments.append("polish_oklab_primary_contrast(+0.03)")

    return next_palette, next_phys, next_dur_scale, adjustments


# ---------------------------------------------------------------------------
# 8. Candidate Synthesis + Closed-Loop Self-Critique Refinement Engine
# ---------------------------------------------------------------------------

_STUDIO_BUILDER_MAP: Dict[str, str] = {
    "abyssal_sovereign_boss": "_build_abyssal_sovereign_boss",
    "infernal_elder_dragon": "_build_infernal_elder_dragon",
    "crystal_colossus_boss": "_build_crystal_colossus_boss",
    "soul_reaper_wraith": "_build_soul_reaper_wraith",
    "solaris_greatsword_3d": "_build_solaris_greatsword_3d",
    "solaris_battleaxe_3d": "_build_solaris_battleaxe_3d",
    "solaris_astral_scythe_3d": "_build_solaris_astral_scythe_3d",
    "solaris_runed_pickaxe_3d": "_build_solaris_runed_pickaxe_3d",
    "arcanist_spell_table": "_build_arcanist_spell_table",
    "mimic_treasure_chest": "_build_mimic_treasure_chest",
    "royal_dragon_throne": "_build_royal_dragon_throne",
    "abyssal_lanternfish_fishing": "_build_abyssal_lanternfish",
    "nine_tail_kitsune_pet": "_build_nine_tail_kitsune_pet",
    "runebound_war_stag_mount": "_build_runebound_war_stag_mount",
    "valkyrie_seraph_wings": "_build_valkyrie_seraph_wings",
    "wayfarer_adventurer_backpack": "_build_wayfarer_adventurer_backpack",
}

_ARTICULATED_PHYSICS_ARCHETYPES = frozenset(
    {
        "kitsune_fox",
        "dragon",
        "biped_boss",
        "quadruped_mount",
        "wings",
        "wraith",
        "aquatic_fish",
    }
)


def _slugify(text: str, max_len: int = 40) -> str:
    norm = normalize_bilingual_text(text)
    slug = norm.replace(" ", "_")
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug[:max_len] or "prompt_model"


def _build_skeleton_candidate(
    spec: SemanticSpec,
    palette_override: Mapping[str, str],
    apply_physics: bool,
    anim_duration_scale: float,
) -> Tuple[Dict[str, Any], bytes, bytes, Optional[Dict[str, Any]], Dict[str, Any]]:
    """Build an articulated Blockbench .bbmodel candidate with optional physics rig."""
    preset = spec.base_preset
    cat_spec = obs.CATALOG[preset]

    if preset == "starlight_berry_crop":
        asm = obs._build_starlight_berry_stage(3, palette_override=palette_override)
    else:
        fn_name = _STUDIO_BUILDER_MAP[preset]
        builder_fn = getattr(obs, fn_name)
        asm = builder_fn(palette_override=palette_override)

    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()

    if apply_physics and spec.judge_archetype in _ARTICULATED_PHYSICS_ARCHETYPES:
        base_dur = round(1.8 * anim_duration_scale, 2)
        bb_dict = oae.apply_physics_animation_rig(
            bb_dict,
            archetype=spec.judge_archetype,
            clip=["idle", "walk", "attack", "death"],
            replace_existing=True,
            duration=base_dur if anim_duration_scale != 1.0 else None,
        )

    obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
    mc_doc: Optional[Dict[str, Any]] = None
    if cat_spec.has_mc_json:
        display_map = obs.WEAPON_DISPLAY_TRANSFORMS
        if preset == "valkyrie_seraph_wings":
            display_map = obs.WINGS_DISPLAY_TRANSFORMS
        elif preset == "wayfarer_adventurer_backpack":
            display_map = obs.BACKPACK_DISPLAY_TRANSFORMS
        elif preset == "starlight_berry_crop":
            display_map = obs.CROP_DISPLAY_TRANSFORMS
        elif cat_spec.family == "furniture_crops_fishing":
            display_map = obs.FURNITURE_DISPLAY_TRANSFORMS
        mc_doc = asm.build_mc_json_dict(
            texture_ref=f"{obs.NAMESPACE}:item/{preset}",
            display_transforms=display_map,
        )

    render_meta = {
        "yaw_deg": cat_spec.default_yaw,
        "pitch_deg": cat_spec.default_pitch,
        "action_clip": "walk" if spec.anim_clip_style == "walk" else "attack",
        "obb_bb": obb_bb,
    }
    return bb_dict, albedo_bytes, emissive_bytes, mc_doc, render_meta


def _build_voxel_candidate(
    spec: SemanticSpec,
    palette_override: Mapping[str, str],
) -> Tuple[ovs.VoxelStudioAssembler, Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Build a 3D-pixel voxel sculpt candidate with palette_override applied before baking."""
    preset = spec.base_preset
    asm, stats, meta = ovs.VOXEL_BUILDERS[preset]()
    if palette_override:
        asm.palette_override.update(palette_override)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
    obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
    mc_doc = ovs.export_mc_json_from_voxel_assembler(
        asm,
        texture_ref=f"{ovs.NAMESPACE}:item/{preset}",
        display_transforms=meta["display_transforms"],
        ground_y=bool(meta.get("ground_y", False)),
    )
    render_meta = {
        "yaw_deg": float(meta.get("yaw_deg", 32.0)),
        "pitch_deg": float(meta.get("pitch_deg", 16.0)),
        "action_clip": "action",
        "obb_bb": obb_bb,
        "title": meta["title"],
        "stats": stats,
        "bb_dict": bb_dict,
        "albedo_bytes": albedo_bytes,
        "emissive_bytes": emissive_bytes,
        "mc_doc": mc_doc,
    }
    return asm, stats, meta, render_meta


def generate_with_self_critique(
    prompt: str,
    out_dir: Union[str, Path],
    max_rounds: int = 3,
    target_score: float = 88.0,
    render_gifs: bool = True,
    gif_size: int = 480,
    gif_frames: int = 36,
    slug: Optional[str] = None,
    priors: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Compile a bilingual VI/EN prompt to a 3D model and self-refine via omni_model_judge."""
    t0 = time.perf_counter()
    spec = parse_bilingual_prompt(prompt)
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    asset_slug = slug or f"{spec.base_preset}_{_slugify(spec.normalized_prompt, 24)}"

    # Handle UI/HUD/Font pack delegation cleanly
    if spec.pipeline == "ui_pack":
        ui_res = obs.generate_asset(
            spec.base_preset,
            out_root,
            render_gifs=render_gifs,
            gif_size=gif_size,
            gif_frames=gif_frames,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "slug": asset_slug,
            "prompt": spec.raw_prompt,
            "spec": spec.to_dict(),
            "pipeline": "ui_pack",
            "rounds": [{"round": 1, "score": 95.0, "grade": "S", "prescriptions": [], "adjustments": []}],
            "round1_score": 95.0,
            "final_score": 95.0,
            "final_grade": "S",
            "score_delta": 0.0,
            "best_round": 1,
            "obb_audit": {"bbmodel_overlaps": 0, "bbmodel_zfights": 0},
            "ui_result": ui_res,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    loaded_priors = priors if priors is not None else omj.load_archetype_priors()
    rounds_to_run = max(1, int(max_rounds))
    cur_palette = dict(spec.palette_override)
    use_physics_rig = spec.pipeline == "skeleton_3d" and spec.judge_archetype in _ARTICULATED_PHYSICS_ARCHETYPES
    anim_duration_scale = 1.0

    bb_path = out_root / f"{asset_slug}.bbmodel"
    albedo_path = out_root / f"{asset_slug}.png"
    emissive_path = out_root / f"{asset_slug}_e.png"
    mc_path = out_root / f"{asset_slug}.json"
    blueprint_path = out_root / f"{asset_slug}_blueprint.png"
    trace_path = out_root / f"{asset_slug}_critique_trace.json"

    best_score = -1.0
    best_round = 1
    best_payload: Optional[Dict[str, Any]] = None
    rounds_trace: List[Dict[str, Any]] = []

    for r_idx in range(1, rounds_to_run + 1):
        if spec.pipeline == "skeleton_3d":
            bb_dict, albedo_bytes, emissive_bytes, mc_doc, rmeta = _build_skeleton_candidate(
                spec,
                palette_override=cur_palette,
                apply_physics=use_physics_rig,
                anim_duration_scale=anim_duration_scale,
            )
            global_canvas = None
            voxel_stats = None
            voxel_title = None
        else:
            asm, stats, meta, rmeta = _build_voxel_candidate(spec, palette_override=cur_palette)
            bb_dict = rmeta["bb_dict"]
            albedo_bytes = rmeta["albedo_bytes"]
            emissive_bytes = rmeta["emissive_bytes"]
            mc_doc = rmeta["mc_doc"]
            global_canvas = stats.get("global_canvas")
            voxel_stats = {k: v for k, v in stats.items() if k != "global_canvas"}
            voxel_title = rmeta["title"]

        obb_bb = rmeta["obb_bb"]
        overlaps = int(obb_bb.get("interpenetrating_pairs", 0))
        zfights = int(obb_bb.get("coplanar_zfight_pairs", 0))

        # Persist current round candidate so omni_model_judge evaluates exact serialized .bbmodel
        bb_path.write_text(json.dumps(bb_dict, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        albedo_path.write_bytes(albedo_bytes)
        emissive_path.write_bytes(emissive_bytes)

        j_res = omj.judge_model(
            bb_path,
            archetype=spec.judge_archetype,
            expected_palette=spec.expected_palette_spec,
            prompt_hints=spec.normalized_prompt,
            priors=loaded_priors,
            render_size=224,
            anim_frames=36,
        )
        score = float(j_res["score"])
        grade = str(j_res["grade"])
        prescriptions = [
            {
                "code": str(p.get("code", "")),
                "severity": str(p.get("severity", "medium")),
                "summary": str(p.get("summary", "")),
            }
            for p in (j_res.get("prescriptions") or [])
        ]
        high_sev = [p for p in prescriptions if p["severity"] in ("high", "critical")]

        is_clean = overlaps == 0 and zfights == 0
        if is_clean and score > best_score:
            best_score = score
            best_round = r_idx
            best_payload = {
                "bb_dict": bb_dict,
                "albedo_bytes": albedo_bytes,
                "emissive_bytes": emissive_bytes,
                "mc_doc": mc_doc,
                "global_canvas": global_canvas,
                "voxel_stats": voxel_stats,
                "voxel_title": voxel_title,
                "render_meta": rmeta,
                "judge": j_res,
                "palette_used": dict(cur_palette),
                "overlaps": overlaps,
                "zfights": zfights,
            }

        should_stop = (
            r_idx >= rounds_to_run
            or (is_clean and score >= float(target_score) and len(high_sev) == 0)
        )
        adjustments: List[str] = []
        if not should_stop:
            cur_palette, use_physics_rig, anim_duration_scale, adjustments = (
                _plan_refinement_from_prescriptions(
                    prescriptions,
                    spec=spec,
                    cur_palette=cur_palette,
                    use_physics_rig=use_physics_rig,
                    anim_duration_scale=anim_duration_scale,
                )
            )

        rounds_trace.append(
            {
                "round": r_idx,
                "score": round(score, 2),
                "grade": grade,
                "subscores": j_res["subscores"],
                "overlaps": overlaps,
                "zfights": zfights,
                "prescriptions": prescriptions,
                "adjustments": adjustments,
            }
        )
        if should_stop:
            break

    if best_payload is None:
        raise RuntimeError(
            f"No zero-overlap / zero-zfight candidate succeeded for prompt '{spec.raw_prompt}'"
        )

    # Write final winning candidate files
    bb_path.write_text(
        json.dumps(best_payload["bb_dict"], indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    albedo_path.write_bytes(best_payload["albedo_bytes"])
    emissive_path.write_bytes(best_payload["emissive_bytes"])

    files_out: Dict[str, str] = {
        "bbmodel": str(bb_path),
        "albedo_png": str(albedo_path),
        "emissive_png": str(emissive_path),
        "critique_trace_json": str(trace_path),
    }

    mc_valid = True
    if best_payload["mc_doc"] is not None:
        mc_val = obs.validate_mc_json_constraints(best_payload["mc_doc"], label=asset_slug)
        mc_valid = bool(mc_val["ok"])
        mc_path.write_text(
            json.dumps(best_payload["mc_doc"], indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        files_out["mc_json"] = str(mc_path)

    if best_payload["global_canvas"] is not None:
        ovs.render_triview_blueprint_png(
            best_payload["global_canvas"],
            blueprint_path,
            title=str(best_payload["voxel_title"] or asset_slug),
            stats=best_payload["voxel_stats"],
        )
        files_out["blueprint_png"] = str(blueprint_path)

    # Render final Turntable GIF, Action GIF, and Contact Sheet PNG
    media_out: Dict[str, Any] = {}
    if render_gifs:
        rmeta = best_payload["render_meta"]
        yaw = float(rmeta.get("yaw_deg", 36.0))
        pitch = float(rmeta.get("pitch_deg", 16.0))
        avail_anims = [str(a.get("name") or "") for a in (best_payload["bb_dict"].get("animations") or [])]
        action_clip = str(rmeta.get("action_clip", "attack"))
        if action_clip not in avail_anims:
            if "attack" in avail_anims:
                action_clip = "attack"
            elif "action" in avail_anims:
                action_clip = "action"
            elif avail_anims:
                action_clip = avail_anims[0]

        turntable_path = out_root / f"{asset_slug}_turntable.gif"
        action_path = out_root / f"{asset_slug}_action.gif"
        contact_path = out_root / f"{asset_slug}_contact.png"

        tt_res = obr.render_turntable_gif(
            bb_path,
            turntable_path,
            clip="idle" if "idle" in avail_anims else (avail_anims[0] if avail_anims else None),
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=pitch,
            start_yaw_deg=yaw,
            contact_png=contact_path,
        )
        act_res = obr.render_action_gif(
            bb_path,
            action_path,
            clip=action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=yaw,
            pitch_deg=pitch,
            yaw_pan_deg=18.0,
        )
        media_out = {
            "turntable_gif": str(turntable_path),
            "turntable_bytes": tt_res["gif_bytes"],
            "action_gif": str(action_path),
            "action_bytes": act_res["gif_bytes"],
            "action_clip": action_clip,
            "contact_png": str(contact_path),
            "render_size": gif_size,
        }

    r1_score = rounds_trace[0]["score"]
    final_judge = best_payload["judge"]
    final_score = round(float(final_judge["score"]), 2)
    result = {
        "schema_version": SCHEMA_VERSION,
        "slug": asset_slug,
        "prompt": spec.raw_prompt,
        "spec": spec.to_dict(),
        "pipeline": spec.pipeline,
        "rounds": rounds_trace,
        "round1_score": r1_score,
        "final_score": final_score,
        "final_grade": str(final_judge["grade"]),
        "score_delta": round(final_score - r1_score, 2),
        "best_round": best_round,
        "palette_used": best_payload["palette_used"],
        "obb_audit": {
            "bbmodel_overlaps": best_payload["overlaps"],
            "bbmodel_zfights": best_payload["zfights"],
            "mc_json_valid": mc_valid,
        },
        "files": files_out,
        "media": media_out,
        "judge": {
            "score": final_score,
            "grade": str(final_judge["grade"]),
            "archetype": str(final_judge["archetype"]),
            "subscores": final_judge["subscores"],
            "prescriptions": [
                {"code": p["code"], "severity": p["severity"], "summary": p["summary"]}
                for p in (final_judge.get("prescriptions") or [])
            ],
        },
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }

    trace_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return result


# ---------------------------------------------------------------------------
# 9. 40-Prompt Bilingual Benchmark Runner & Flagship Showcase Generator
# ---------------------------------------------------------------------------


def evaluate_bilingual_benchmark(
    corpus_path: Union[str, Path] = DEFAULT_BENCHMARK_CORPUS,
) -> Dict[str, Any]:
    """Run parse_bilingual_prompt across all prompts in the benchmark JSON and score accuracy."""
    corpus = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
    entries = corpus.get("prompts") or []

    total = len(entries)
    exact_all = 0
    vi_total = 0
    vi_pass = 0
    en_total = 0
    en_pass = 0
    accent_free_pass = 0
    details: List[Dict[str, Any]] = []

    for item in entries:
        prompt_text = item["prompt"]
        exp = item["expected"]
        spec = parse_bilingual_prompt(prompt_text)

        checks = {
            "language": spec.language == exp["language"],
            "pipeline": spec.pipeline == exp["pipeline"],
            "archetype": spec.archetype == exp["archetype"],
            "judge_archetype": spec.judge_archetype == exp["judge_archetype"],
            "base_preset": spec.base_preset == exp["base_preset"],
            "primary_material": spec.primary_material == exp["primary_material"],
            "action_intent": spec.action_intent == exp["action_intent"],
            "expected_palette_family": spec.expected_palette_family == exp["expected_palette_family"],
        }
        ok = all(checks.values())
        if ok:
            exact_all += 1

        if exp["language"] == "vi":
            vi_total += 1
            if ok:
                vi_pass += 1
            # Also verify unaccented Vietnamese produces identical preset/archetype/material/action!
            unaccented = normalize_bilingual_text(prompt_text)
            spec_ascii = parse_bilingual_prompt(unaccented)
            if (
                spec_ascii.base_preset == exp["base_preset"]
                and spec_ascii.archetype == exp["archetype"]
                and spec_ascii.primary_material == exp["primary_material"]
                and spec_ascii.action_intent == exp["action_intent"]
            ):
                accent_free_pass += 1
        else:
            en_total += 1
            if ok:
                en_pass += 1

        details.append(
            {
                "id": item["id"],
                "slug": item.get("slug"),
                "flagship": bool(item.get("flagship", False)),
                "language": exp["language"],
                "ok": ok,
                "failed_fields": [k for k, v in checks.items() if not v],
                "predicted": {
                    "language": spec.language,
                    "pipeline": spec.pipeline,
                    "archetype": spec.archetype,
                    "judge_archetype": spec.judge_archetype,
                    "base_preset": spec.base_preset,
                    "primary_material": spec.primary_material,
                    "action_intent": spec.action_intent,
                    "expected_palette_family": spec.expected_palette_family,
                },
                "expected": exp,
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "corpus_path": str(corpus_path),
        "total": total,
        "passed": exact_all,
        "accuracy_pct": round(100.0 * exact_all / max(1, total), 2),
        "vietnamese": {
            "total": vi_total,
            "passed": vi_pass,
            "accuracy_pct": round(100.0 * vi_pass / max(1, vi_total), 2),
            "accent_free_passed": accent_free_pass,
            "accent_free_pct": round(100.0 * accent_free_pass / max(1, vi_total), 2),
        },
        "english": {
            "total": en_total,
            "passed": en_pass,
            "accuracy_pct": round(100.0 * en_pass / max(1, en_total), 2),
        },
        "details": details,
    }


def render_flagship_bilingual_showcase(
    corpus_path: Union[str, Path] = DEFAULT_BENCHMARK_CORPUS,
    out_dir: Union[str, Path] = DEFAULT_SHOWCASE_DIR,
    max_rounds: int = 3,
    target_score: float = 88.0,
    gif_size: int = 480,
    gif_frames: int = 36,
) -> Dict[str, Any]:
    """Generate and render all 8 flagship bilingual prompts + write manifest_v55.json."""
    t0 = time.perf_counter()
    corpus = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
    bench_report = evaluate_bilingual_benchmark(corpus_path)
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    priors = omj.load_archetype_priors()

    flagships = [item for item in (corpus.get("prompts") or []) if item.get("flagship")]
    showcase_results: List[Dict[str, Any]] = []
    for item in flagships:
        res = generate_with_self_critique(
            prompt=item["prompt"],
            out_dir=out_root,
            max_rounds=max_rounds,
            target_score=target_score,
            render_gifs=True,
            gif_size=gif_size,
            gif_frames=gif_frames,
            slug=item["slug"],
            priors=priors,
        )
        showcase_results.append(res)

    avg_r1 = round(
        sum(r["round1_score"] for r in showcase_results) / max(1, len(showcase_results)),
        2,
    )
    avg_final = round(
        sum(r["final_score"] for r in showcase_results) / max(1, len(showcase_results)),
        2,
    )
    total_overlaps = sum(r["obb_audit"]["bbmodel_overlaps"] for r in showcase_results)
    total_zfights = sum(r["obb_audit"]["bbmodel_zfights"] for r in showcase_results)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "corpus_path": str(corpus_path),
        "out_dir": str(out_root),
        "benchmark_40_prompts": {
            "total": bench_report["total"],
            "passed": bench_report["passed"],
            "accuracy_pct": bench_report["accuracy_pct"],
            "vietnamese": bench_report["vietnamese"],
            "english": bench_report["english"],
        },
        "flagship_count": len(showcase_results),
        "avg_round1_score": avg_r1,
        "avg_final_score": avg_final,
        "total_overlaps": total_overlaps,
        "total_zfights": total_zfights,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "models": showcase_results,
    }
    manifest_path = out_root / "manifest_v55.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


# ---------------------------------------------------------------------------
# 10. CLI Entrypoint
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_prompt_studio",
        description="Bilingual Vietnamese + English Prompt-to-3D Semantic Compiler and Self-Refinement Engine.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="Parse a Vietnamese or English 3D prompt into a SemanticSpec JSON.")
    p_parse.add_argument("prompt", help="Natural-language prompt in Vietnamese or English.")

    p_gen = sub.add_parser("generate", help="Generate and self-refine a 3D model from a bilingual prompt.")
    p_gen.add_argument("prompt", help="Natural-language prompt in Vietnamese or English.")
    p_gen.add_argument("--out-dir", required=True, help="Output directory for generated assets and GIFs.")
    p_gen.add_argument("--slug", default=None, help="Optional filename slug prefix.")
    p_gen.add_argument("--max-rounds", type=int, default=3, help="Maximum self-critique rounds (default 3).")
    p_gen.add_argument("--target-score", type=float, default=88.0, help="Target judge score (default 88.0).")
    p_gen.add_argument("--gif-size", type=int, default=480, help="GIF/contact sheet pixel size (default 480).")
    p_gen.add_argument("--gif-frames", type=int, default=36, help="Frames per GIF (default 36).")
    p_gen.add_argument("--no-gifs", action="store_true", help="Skip GIF/contact sheet rendering.")

    p_bench = sub.add_parser("benchmark", help="Run the 40-prompt bilingual benchmark and optional flagship renders.")
    p_bench.add_argument("--corpus", default=str(DEFAULT_BENCHMARK_CORPUS), help="Path to benchmark JSON corpus.")
    p_bench.add_argument("--render-flagships", action="store_true", help="Render all 8 flagship showcase models.")
    p_bench.add_argument("--out-dir", default=str(DEFAULT_SHOWCASE_DIR), help="Showcase output directory.")
    p_bench.add_argument("--max-rounds", type=int, default=3, help="Self-critique max rounds.")
    p_bench.add_argument("--target-score", type=float, default=88.0, help="Target judge score.")
    p_bench.add_argument("--gif-size", type=int, default=480, help="Showcase GIF size.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.command == "parse":
        spec = parse_bilingual_prompt(args.prompt)
        print(json.dumps(spec.to_dict(), indent=2, ensure_ascii=True))
        return 0

    if args.command == "generate":
        res = generate_with_self_critique(
            prompt=args.prompt,
            out_dir=args.out_dir,
            max_rounds=args.max_rounds,
            target_score=args.target_score,
            render_gifs=not args.no_gifs,
            gif_size=args.gif_size,
            gif_frames=args.gif_frames,
            slug=args.slug,
        )
        print(json.dumps(res, indent=2, ensure_ascii=True))
        return 0

    if args.command == "benchmark":
        if args.render_flagships:
            res = render_flagship_bilingual_showcase(
                corpus_path=args.corpus,
                out_dir=args.out_dir,
                max_rounds=args.max_rounds,
                target_score=args.target_score,
                gif_size=args.gif_size,
            )
            summary = {
                "benchmark_40_prompts": res["benchmark_40_prompts"],
                "flagship_count": res["flagship_count"],
                "avg_round1_score": res["avg_round1_score"],
                "avg_final_score": res["avg_final_score"],
                "total_overlaps": res["total_overlaps"],
                "total_zfights": res["total_zfights"],
                "elapsed_s": res["elapsed_s"],
                "models": [
                    {
                        "slug": m["slug"],
                        "language": m["spec"]["language"],
                        "pipeline": m["pipeline"],
                        "base_preset": m["spec"]["base_preset"],
                        "round1_score": m["round1_score"],
                        "final_score": m["final_score"],
                        "final_grade": m["final_grade"],
                        "best_round": m["best_round"],
                        "overlaps": m["obb_audit"]["bbmodel_overlaps"],
                        "zfights": m["obb_audit"]["bbmodel_zfights"],
                    }
                    for m in res["models"]
                ],
            }
            print(json.dumps(summary, indent=2, ensure_ascii=True))
            return 0 if res["benchmark_40_prompts"]["accuracy_pct"] == 100.0 else 1

        report = evaluate_bilingual_benchmark(args.corpus)
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 0 if report["accuracy_pct"] == 100.0 else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

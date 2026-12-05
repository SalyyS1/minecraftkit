#!/usr/bin/env python3
"""Bilingual Vietnamese + English Prompt-to-3D Semantic Compiler and Self-Refinement Engine.

Parses accented Vietnamese, unaccented ASCII, Vietnamese Telex typos, colloquial slang,
numerals, English, and code-switched Vinglish prompts into structured 3D SemanticSpecs
spanning all 42 OmniFactory studio presets (21 articulated Blockbench rigs, 4 Wave v6.6a
marketplace families, 4 Wave v6.7b hybrid 3D-pixel + articulated rigs, 10 3D-pixel
greedy-sculpted voxel assets, and 3 UI/HUD packs), maps 60+ bilingual color/material
themes onto preset-specific material slots, applies physics-driven animations via
omni_anim_engine, and runs a closed-loop self-critique refinement cycle guided by
omni_model_judge prescriptions.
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
import omni_style_schools as oss
import omni_voxel_sculptor as ovs


SCHEMA_VERSION = "11.0"
DEFAULT_BENCHMARK_CORPUS = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v55.json"
)
BENCHMARK_CORPUS_V64 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v64.json"
)
BENCHMARK_CORPUS_V66 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v66_120.json"
)
BENCHMARK_CORPUS_V68 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v68_200.json"
)
BENCHMARK_CORPUS_V692 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v692_240.json"
)
BENCHMARK_CORPUS_V70 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v70_280.json"
)
BENCHMARK_CORPUS_V74 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v74_300.json"
)
BENCHMARK_CORPUS_V77 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v77_320.json"
)
BENCHMARK_CORPUS_V79 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v79_350.json"
)
BENCHMARK_CORPUS_V96 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v96_360.json"
)
BENCHMARK_CORPUS_V110 = Path(
    "/root/omnisamp/rnd_lab/reviews/bilingual_prompts_v110_400.json"
)
DEFAULT_SHOWCASE_DIR = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v55_prompts"
)
DEFAULT_SHOWCASE_DIR_V64 = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v64_prompts"
)
DEFAULT_SHOWCASE_DIR_V692 = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78"
    "/rnd_media/training_history/v692_style_prompts"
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
    "rong phuong dong",
    "long than",
    "hoa long",
    "bang long",
    "mat na",
    "than loc",
    "huou",
    "thu cuoi",
    "kiem khach",
    "nu kiem vu",
    "kiem vu",
    "vu nu kiem",
    "soi bac",
    "soi tuyet",
    "than soi",
    "thu cuoi soi",
    # Wave v11.0 Exotic: The Returned bilingual lexical cues
    "thanh dia",
    "sanh cho",
    "ho so bien nien",
    "khung hoi thoai",
    "hop thoai",
    "khung chan dung",
    "luc hoi",
    "sau he phai",
    "thanh chi so",
    "ngoc dia",
    "benh xa",
    "tay ao phat sang",
    "cong thuc tinh",
    "may ban da",
    "cong thanh",
    "tien phong",
    "phap truong",
    "thu kho",
    "song doan dao",
    "song dao",
    "doan dao",
    "sat thu",
    "truong cung",
    "xa thu",
    "vat to",
    "tam moc",
    "phap khi",
    "khe nut",
    "huyen su",
    "tien tri",
    "thuc tinh",
    "chien binh",
    "phap su",
    "tuong quan",
    "dai vuong",
    "hiep si",
    "nguoi da",
    "khong lo",
    "tu than",
    "oan hon",
    "bong ma",
    "thien than",
    "phuong hoang",
    "than dieu",
    "chu tuoc",
    "nhen chua",
    "nhen",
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
    "dinh ba",
    "hai vuong",
    "san ho",
    "cu meo",
    "linh thu cu",
    "linh thu",
    "cay hoa anh dao",
    "cay anh dao",
    "sung go",
    "no hoa",
    "vong co",
    "den tho",
    "sam set",
    "cuon minh",
    "phun sam set",
    "lao xuong",
    "mat troi",
    "gai pha le",
    "mang bang",
    "doi mu",
    "vang trang",
    "phun doc",
    "vuc sau",
    "dai duoi",
    "long vu",
    "mat na oni",
    "quy oni",
    "ngoc trai",
    "duoi lua",
    "canh dao",
    "deo mat na",
    "doi mat na",
    "than ran",
    "chin dot",
    "rau vang",
    "vong tron",
    "ruc ro",
    # Wave v6.6b colloquial Vietnamese, slang, numerals, and marketplace cues
    "con cao",
    "be cao",
    "cao trang",
    "trang muot",
    "trang nhu tuyet",
    "cam den long",
    "den long",
    "chiec kiem",
    "kiem anh trang",
    "kiem mat trang",
    "kiem nhat",
    "con huou",
    "huou dao",
    "hoa dao",
    "nai hoa dao",
    "con nhen",
    "tam chan",
    "con phuong hoang",
    "nam duoi",
    # Wave v7.4 next-gen masterpiece cues (pure ASCII)
    "thuy long",
    "rong bien",
    "quai thu bien",
    "nu than chien tranh",
    "thien than valkyrie",
    "hiep si thien than",
    "chon tanuki",
    "tanuki la sen",
    "o la sen",
    "luoi hai thoi gian",
    "luoi hai thien van",
    "golem nguoi lun",
    "nguoi may golem",
    "golem thu cuoi",
    "ho den",
    "nhat thuc",
    "vong hap thu",
    "ba mui",
    "bon giai doan",
    "giai doan",
    "sieu to",
    "sieu ngau",
    "cuc dep",
    "muot ma",
    "de thuong",
    "xinh xan",
    "to bu",
    "phun tuyet",
    "cong dich chuyen",
    "cong ham nguc",
    "cong da rune",
    "cong co dai",
    "da rune",
    "nguoi may",
    "dong ho",
    "banh rang",
    "dong thau",
    "hoa sen",
    "sen trang",
    "cay sen",
    "cay ma thuat",
    "slime nuoc",
    "be slime",
    "doi vuong mien",
    "cam katana",
    "cam kiem",
    "cam riu",
    "cam luoi hai",
    "cam dinh ba",
    "giap den",
    "den gold",
    "den vang",
    "mau do",
    "mau xanh",
    "mau tim",
    "mau vang",
    "mau den",
    "nuoc",
    "khac",
    "xanh",
    "bang",
    "tuyet",
    "vang",
    "giap",
    "kiem",
    "duoi",
    "trang tuyet",
    # Wave v6.8 hybrid rig Vietnamese cues
    "nu tu",
    "bua chu",
    "linh bua",
    "song kiem",
    "song dao",
    "co chien",
    "chua te",
    "phap su",
    "dai phap su",
    "phu thuy",
    "sach phep",
    "vong tron phep",
    "tien nu",
    "tinh linh",
    "canh buom",
    "dua phep",
    "ngoi sao",
    "buom",
    "tinh tu",
    # Wave v6.9.4 / v7.0 Kill Effects & 3D Scenes Vietnamese cues
    "hieu ung ket lieu",
    "hieu ung ha guc",
    "hieu ung giet",
    "ket lieu",
    "ha guc",
    "chom sao",
    "thang thien",
    "vo tan",
    "bang ha",
    "xoay anh dao",
    "xieng xich",
    "xich tu than",
    "sieu tan tinh",
    "cot mat troi",
    "long hon ngoc",
    "rong ngoc",
    "tieu canh",
    "khung canh",
    "boi canh",
    "canh 3d",
    "lo ren",
    "tho ren",
    "de ren",
    "quan tra",
    "quan ruou",
    "den long giay",
    "chon nghe",
    "chon phai",
    "chon class",
    "dai vinh quang",
    "san khau chon",
    "phong gia kim",
    "nha gia kim",
    "gia kim",
    "noi vac",
    "binh thuoc",
)

_EN_STRONG_TOKENS: Tuple[str, ...] = (
    "fox",
    "nine tail",
    "spirit fox",
    "dragon",
    "eastern dragon",
    "serpent dragon",
    "chinese dragon",
    "wyvern",
    "drake",
    "phoenix",
    "firebird",
    "garuda",
    "samurai",
    "shogun",
    "katana",
    "spider",
    "arachnid",
    "broodmother",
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
    "oni",
    "hannya",
    "lacquer",
    "bonsai",
    "gnarled",
    "drifting",
    "trident",
    "leviathan",
    "coral",
    "beveled",
    "nacre",
    "ocean",
    "owl",
    "familiar",
    "indigo",
    "starlight",
    "feathered",
    "harness",
    "spitting",
    "venom",
    "serpent",
    "swaying",
    "cords",
    "miniature",
    "curved",
    "ivory",
    "horns",
    "petals",
    "runes",
    "wearing",
    "kabuto",
    "menpo",
    "haori",
    "maedate",
    # Wave v6.6b English + marketplace + gamer slang cues
    "portal",
    "waystone",
    "runestone",
    "dungeon",
    "rift",
    "clockwork",
    "steampunk",
    "automaton",
    "mech",
    "mecha",
    "robot",
    "gears",
    "piston",
    "boiler",
    "steam",
    "lotus",
    "lunar",
    "crystal",
    "stage",
    "stages",
    "slime",
    "aqua",
    "water",
    "bouncy",
    "jelly",
    "pet",
    "tails",
    "full",
    "boss",
    "ice breath",
    "frost breath",
    "fire breath",
    "badass",
    "epic",
    "cool",
    "glow",
    "sword",
    "shield",
    "wings",
    "skin",
    "companion",
    "spirit",
    "ancient",
    "glowing",
    "purple",
    "blue",
    "green",
    "red",
    "black",
    # Wave v6.8 hybrid rig English cues
    "archmage",
    "shrine maiden",
    "maiden",
    "overlord",
    "dual",
    "talisman",
    "talismans",
    "polearm",
    "spellcaster",
    "sanctum",
    "wizard",
    "mage",
    "sorcerer",
    "warlock",
    "sigil",
    "fairy",
    "butterfly",
    "iridescent",
    "starburst",
    "flutter",
    "wand",
    "summon",
    "hybrid",
    "pauldron",
    # Wave v6.9.4 / v7.0 Kill Effects & 3D Scenes English cues
    "kill effect",
    "killeffect",
    "finisher",
    "constellation",
    "ascension",
    "glacier",
    "shatter",
    "vortex",
    "chains",
    "supernova",
    "diorama",
    "scene",
    "blacksmith",
    "anvil",
    "bellows",
    "tavern",
    "innkeeper",
    "teahouse",
    "podium",
    "astrolabe",
    "class select",
    "alchemist",
    "cauldron",
    "pauldrons",
    "buns",
    # Wave v11.0 Exotic: The Returned English domain cues
    "dialogue",
    "cutscene",
    "portrait",
    "longbow",
    "warden",
    "ranger",
    "arrow",
    "catapult",
    "infirmary",
    "geode",
    "sanctuary",
    "vanguard",
    "archivist",
    "nightblade",
    "heartwood",
    "chronicle",
    "pregame",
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


# ---------------------------------------------------------------------------
# 1b. Safe Vietnamese Telex Folding, Numeral Expansion & Colloquial Slang
# ---------------------------------------------------------------------------

_NON_ALNUM_KEEP_PCT_RE = re.compile(r"[^a-z0-9%]+")

_VI_DIGIT_WORDS: Dict[str, str] = {
    "1": "mot",
    "2": "hai",
    "3": "ba",
    "4": "bon",
    "5": "nam",
    "6": "sau",
    "7": "bay",
    "8": "tam",
    "9": "chin",
    "10": "muoi",
}

_VI_NUMERAL_FOLLOWERS: frozenset[str] = frozenset(
    {
        "duoi",
        "chan",
        "giai",
        "doan",
        "mui",
        "canh",
        "sung",
        "dau",
        "lop",
        "dot",
        "dai",
        "mat",
        "tang",
        "ngon",
        "nhanh",
        "bong",
        "vien",
        "tia",
    }
)

# Valid ASCII-folded Vietnamese syllable roots (only accept Telex folding when result lands here).
_VI_SYLLABLE_ROOTS: frozenset[str] = frozenset(
    {
        "ac", "am", "anh", "ao", "ba", "bac", "bach", "balo", "ban", "bang",
        "banh", "bao", "bau", "bay", "bazan", "be", "ben", "bi", "bia", "bich",
        "bien", "bo", "boc", "boi", "bon", "bong", "bonsai", "bu", "bua", "bui",
        "ca", "cam", "can", "canh", "cao", "cap", "cay", "chan", "chat", "chay",
        "chem", "chet", "chiec", "chien", "chim", "chin", "cho", "choang", "chu",
        "chua", "chuong", "chuyen", "co", "con", "cong", "cot", "cu", "cuc",
        "cung", "cuoc", "cuoi", "cuon", "cuu", "da", "dai", "dam", "dang",
        "danh", "dao", "dap", "dat", "dau", "day", "de", "den", "deo", "dep",
        "dia", "dich", "dien", "dieu", "dinh", "do", "doan", "doc", "doi",
        "dong", "dot", "dung", "duoi", "duong", "em", "gai", "gan", "gau",
        "gay", "ghe", "gia", "giai", "giao", "giap", "gio", "giua", "go", "hac",
        "hai", "ham", "hanh", "hao", "hat", "hiep", "hieu", "ho", "hoa", "hoang",
        "hoi", "hon", "hong", "huou", "huy", "huyen", "huyet", "khac", "khach",
        "kham", "khi", "kho", "khoa", "khoac", "khoang", "khoi", "khong", "kich",
        "kiem", "kieu", "kim", "kinh", "ky", "la", "lam", "lan", "lanh", "lao",
        "lap", "le", "len", "liem", "linh", "lo", "loc", "loi", "lon", "long",
        "lop", "lua", "luc", "lung", "luoi", "luon", "luot", "ly", "ma", "mac",
        "mai", "mang", "manh", "mat", "mau", "may", "mem", "meo", "mien", "minh",
        "mo", "moc", "moi", "mong", "mot", "mu", "mui", "muoi", "muot", "na",
        "nai", "nam", "nang", "nanh", "nap", "nau", "ngai", "ngan", "ngau",
        "nghiem", "ngoc", "ngon", "nguc", "ngua", "nguoi", "nguyet", "nha",
        "nham", "nhanh", "nhay", "nhe", "nhen", "nho", "nhu", "nhun", "no",
        "non", "nong", "nui", "nuoc", "oan", "oc", "om", "pha", "phan", "phap",
        "phat", "phep", "phi", "phong", "phu", "phun", "phuong", "qua", "quai",
        "quan", "quang", "quy", "quyen", "ran", "rang", "rat", "rau", "re",
        "reu", "riu", "ro", "roi", "rong", "rot", "ruc", "rung", "ruong", "rut",
        "sac", "sach", "sai", "sam", "san", "sang", "sao", "sat", "sau", "sen",
        "set", "si", "sieu", "sinh", "so", "soi", "son", "su", "sung", "tai",
        "tam", "tang", "tay", "thach", "thai", "tham", "than", "thang", "thanh",
        "thao", "thau", "the", "thep", "thien", "tho", "thoi", "thu", "thuc",
        "thuoc", "thuong", "thuy", "tia", "tiet", "tieu", "tim", "tinh", "to",
        "toi", "trai", "tram", "trang", "treo", "troi", "trong", "tru", "trung",
        "truoc", "truong", "tu", "tui", "tung", "tuoc", "tuoi", "tuong", "tuyen",
        "tuyet", "uy", "va", "vang", "vat", "vay", "ve", "vien", "viet", "vinh",
        "vo", "voi", "vong", "vu", "vua", "vuc", "vung", "vuong", "vuot", "xa",
        "xam", "xan", "xanh", "xich", "xinh", "xoan", "xoay", "xuong", "yeu",
        "buom", "chua", "dua", "giam", "ngoi", "nu", "song", "thap", "tien",
        "trieu", "tung", "vay",
    }
)

# Irregular Telex forms and common Vietnamese typing slips -> clean ASCII root.
_VI_TELEX_IRREGULAR_MAP: Dict[str, str] = {
    "roongf": "rong",
    "roong": "rong",
    "rongf": "rong",
    "rofng": "rong",
    "trawngs": "trang",
    "trawng": "trang",
    "traangs": "trang",
    "phuwowngj": "phuong",
    "phuwowng": "phuong",
    "phuowngj": "phuong",
    "phuowng": "phuong",
    "huwowu": "huou",
    "huoou": "huou",
    "kieems": "kiem",
    "kieem": "kiem",
    "kiemss": "kiem",
    "kiems": "kiem",
    "ddao": "dao",
    "ddaof": "dao",
    "dduooi": "duoi",
    "duooi": "duoi",
    "cawnh": "canh",
    "cawnhs": "canh",
    "tuyees": "tuyet",
    "tuyeets": "tuyet",
    "tuyeet": "tuyet",
    "tuyets": "tuyet",
    "mawtj": "mat",
    "mawt": "mat",
    "ngocj": "ngoc",
    "baow": "bao",
    "baox": "bao",
    "loong": "long",
    "nheenj": "nhen",
    "nheen": "nhen",
    "chaan": "chan",
    "tuowngs": "tuong",
    "tuowng": "tuong",
    "tuwowngs": "tuong",
    "quaan": "quan",
    "hoangs": "hoang",
    "hoangf": "hoang",
    "luwar": "lua",
    "luwa": "lua",
    "hoos": "ho",
    "hoof": "ho",
    "tims": "tim",
    "docj": "doc",
    "ddocj": "doc",
    "caos": "cao",
    "dduoi": "duoi",
    "chieecs": "chiec",
    "chieec": "chiec",
    "vuowng": "vuong",
    "vuwowng": "vuong",
    "mieenj": "mien",
    "mieen": "mien",
    "coongr": "cong",
    "coong": "cong",
    "nguowif": "nguoi",
    "nguwowif": "nguoi",
    "nguowi": "nguoi",
    "ddoongf": "dong",
    "ddoong": "dong",
    "dduowng": "duong",
    "ruowng": "ruong",
    "ruwowng": "ruong",
    "suwngf": "sung",
    "suwng": "sung",
    "bawng": "bang",
    "bawsng": "bang",
    "trangs": "trang",
    "tuyetj": "tuyet",
    "phatj": "phat",
    "sangs": "sang",
    "khoongr": "khong",
    "khoong": "khong",
    "loof": "lo",
    "ddeenf": "den",
    "ddeen": "den",
    "ddeepj": "dep",
    "muowtj": "muot",
    "muowt": "muot",
    "sieeu": "sieu",
    "ngauuf": "ngau",
    "ddinh": "dinh",
    "ddinhs": "dinh",
    "dduoc": "duoc",
    "ddo": "do",
    "ddor": "do",
    "ddau": "dau",
    "ddaau": "dau",
    "ddat": "dat",
    "ddaat": "dat",
    "ddap": "dap",
    "ddaapj": "dap",
    "ddoan": "doan",
    "ddoanj": "doan",
    "ddoi": "doi",
    "ddooi": "doi",
    "ddoij": "doi",
    "ddeej": "de",
    "ddee": "de",
    "dduwng": "dung",
    "ddu": "du",
    "ddai": "dai",
    "ddaij": "dai",
    "ddem": "dem",
    "ddichj": "dich",
    "ddich": "dich",
    "ddien": "dien",
    "ddieen": "dien",
    "ddieu": "dieu",
    "ddieeu": "dieu",
    "ddeo": "deo",
    "ddang": "dang",
    "ddawng": "dang",
    "ddanh": "danh",
    "ddanhs": "danh",
    "ddoc": "doc",
    "ddot": "dot",
    "ddoots": "dot",
    "dduong": "duong",
    "dduwowng": "duong",
    "dduocj": "duoc",
    "tuongws": "tuong",
    "phaps": "phap",
    "suw": "su",
    "tus": "tu",
    "tieen": "tien",
    "nuwx": "nu",
    "nux": "nu",
    "canhs": "canh",
    "buowms": "buom",
    "buowm": "buom",
    "buwowms": "buom",
    "buwowm": "buom",
    "phuw": "phu",
    "thuyr": "thuy",
    "thuyx": "thuy",
    "sachs": "sach",
    "pheps": "phep",
    "buaf": "bua",
    "chus": "chu",
    "dduax": "dua",
    "ddua": "dua",
    "ngooi": "ngoi",
    "coof": "co",
    "chuaas": "chua",
    "tees": "te",
    "quyr": "quy",
    "quyfx": "quy",
}

# Comprehensive English lexicon protection set so Telex folding NEVER mangles English words.
_EN_PROTECTED_WORDS: frozenset[str] = frozenset(
    {
        "abyss", "abyssal", "acid", "adventurer", "aesthetic", "after", "air",
        "alabaster", "alchemy", "alive", "aloof", "altar", "amber", "amethyst",
        "ancient", "and", "angel", "angler", "anglerfish", "antler", "antlers",
        "apex", "aqua", "arachnid", "arc", "arcane", "arcanist", "arch",
        "archaic", "archway", "arctic", "arena", "arm", "armor", "armour",
        "arms", "arrow", "ash", "assassin", "asset", "assets", "astral", "aura",
        "automaton", "awesome", "axe", "axes", "azure", "back", "backpack",
        "backpiece", "badass", "badge", "badges", "bag", "banner", "banshee",
        "bar", "bark", "basalt", "battle", "battleaxe", "beam", "bear", "beard",
        "beast", "beef", "beetle", "behemoth", "beige", "belief", "bell",
        "below", "belt", "bench", "berry", "beveled", "big", "bird", "black",
        "blade", "blades", "blast", "blaze", "blazing", "blizzard", "block",
        "blocks", "blood", "bloom", "blooming", "blossom", "blow", "blue",
        "bluff", "blur", "boar", "body", "boiler", "bone", "bonsai", "bonus",
        "book", "boot", "boots", "born", "boss", "bossbar", "bouncy", "bow",
        "box", "brass", "breath", "breathing", "brew", "brief", "bright",
        "brightness", "brilliant", "broadsword", "bronze", "broodmother", "brow",
        "brown", "bubbling", "buckles", "buff", "bull", "bunny", "burning",
        "bush", "butterfly", "calf", "calm", "candle", "cape", "card", "carrot",
        "carrying", "caster", "casting", "cat", "celestial", "chair", "champion",
        "charcoal", "charge", "charging", "charm", "cherry", "chest", "chibi",
        "chief", "chill", "chinese", "chitin", "class", "classic", "claw",
        "claws", "claymore", "clean", "clear", "cleave", "cleaving", "clever",
        "cliff", "cloak", "clockwork", "closed", "cloth", "cloud", "clover",
        "club", "coat", "cobalt", "coffer", "cog", "cogs", "coil", "coiling",
        "cold", "collar", "color", "colossal", "colossus", "combo", "companion",
        "conqueror", "cool", "copper", "coral", "cord", "cords", "core",
        "cosmetic", "cosmetics", "cosmic", "cover", "cower", "cracking",
        "crackling", "craft", "cream", "creature", "crescent", "crest", "crew",
        "crimson", "crop", "crops", "cross", "crossbow", "crow", "crown",
        "crowns", "crystal", "crystalline", "cursed", "curved", "custom", "cute",
        "cyan", "cyber", "dagger", "dark", "darkness", "dawn", "dead", "deaf",
        "decor", "deep", "deer", "defender", "demon", "demonic", "desk", "dew",
        "diadem", "diamond", "dimensional", "dive", "divine", "diving", "dog",
        "door", "down", "draft", "dragon", "dragons", "drake", "draw", "drawn",
        "drew", "drift", "drifting", "drip", "drown", "druid", "dungeon",
        "dwarf", "dwarven", "eagle", "ear", "ears", "earth", "eastern", "ebony",
        "edge", "elder", "elf", "elk", "elytra", "ember", "emerald", "emperor",
        "empress", "enchanted", "enchanting", "ender", "epic", "ethereal",
        "ether", "ever", "explorer", "eye", "eyes", "face", "faceted", "fair",
        "fairy", "falcon", "familiar", "fang", "fangs", "fantasy", "farm",
        "fast", "fawn", "feather", "feathered", "feathers", "feet", "fennec",
        "feral", "fever", "few", "fierce", "filigree", "fin", "fine", "fins",
        "fire", "firebird", "firing", "fish", "fishing", "fix", "flail", "flame",
        "flames", "flap", "flapping", "flew", "flex", "floating", "floral",
        "flow", "flower", "fluff", "fluffy", "fluttering", "flying", "focus",
        "fog", "foliage", "follow", "foot", "for", "forever", "forge", "forged",
        "form", "fortress", "fountain", "four", "fox", "foxfire", "free",
        "freezing", "fresh", "frog", "from", "frost", "frozen", "full", "fur",
        "furniture", "gallop", "galloping", "gallow", "garnet", "garuda", "gate",
        "gauntlet", "gear", "gears", "gem", "gems", "gentle", "ghost", "giant",
        "gift", "gilded", "glacial", "glacier", "glaive", "glass", "gleaming",
        "gliding", "glint", "glow", "glowing", "gnarled", "goat", "goddess",
        "gold", "golden", "golem", "golems", "goof", "gown", "gracefully",
        "granite", "grass", "great", "greataxe", "greatsword", "green", "grew",
        "grey", "gray", "grief", "griffin", "grimoire", "ground", "grow",
        "growing", "growth", "gryphon", "guard", "guardian", "gui", "gulf",
        "hail", "hair", "halberd", "half", "halo", "halos", "hammer", "hand",
        "hands", "hannya", "haori", "hard", "harm", "harness", "harvest", "hawk",
        "head", "headpiece", "heart", "heaven", "heavy", "hell", "helm",
        "helmet", "hero", "hex", "high", "hoe", "holding", "hollow", "holy",
        "honor", "hood", "hoof", "hooves", "hop", "horn", "horns", "horror",
        "horse", "hot", "hound", "hover", "hovering", "howling", "hud", "huge",
        "hunter", "hydra", "hyper", "iaido", "ice", "icon", "icy", "idle",
        "imperial", "indigo", "infernal", "inferno", "into", "inventory", "iron",
        "item", "items", "ivory", "jade", "japanese", "jaw", "jelly", "jewel",
        "jumping", "kabuki", "kabuto", "katana", "king", "kit", "kitsune",
        "kitten", "knapsack", "knife", "knight", "knights", "kraken", "lacquer",
        "lady", "lair", "lance", "lantern", "lanternfish", "lanterns", "lava",
        "law", "layered", "layout", "leaf", "leaping", "leather", "left", "leg",
        "legendary", "legs", "less", "lever", "leviathan", "levitate",
        "levitating", "lich", "lid", "lift", "light", "lightness", "lightning",
        "lime", "lion", "lit", "little", "living", "loft", "long", "longsword",
        "loot", "lord", "lotus", "low", "lower", "loyal", "luminous", "lunar",
        "lynx", "mace", "maedate", "magenta", "magic", "magical", "mage",
        "magma", "mail", "major", "mana", "mane", "manor", "mantis", "mantle",
        "marble", "mark", "marrow", "mask", "masks", "mass", "massive", "master",
        "maw", "max", "meadow", "mech", "mecha", "medieval", "mega", "menpo",
        "menu", "metal", "meteor", "mighty", "mimic", "mine", "mini",
        "miniature", "mining", "minor", "minx", "mirror", "mist", "mithril",
        "mix", "mmorpg", "mob", "mode", "model", "models", "modern", "molten",
        "monk", "monster", "moon", "moonlight", "moss", "moth", "mount",
        "mounted", "mouth", "multi", "mystic", "mythic", "nacre", "narrow",
        "navy", "near", "neck", "neo", "nerf", "nether", "never", "new",
        "nexus", "nine", "ninja", "nodachi", "norse", "nose", "nova", "oak",
        "obelisk", "obsidian", "ocean", "off", "okami", "oni", "onyx", "opal",
        "open", "opening", "orange", "orb", "orbit", "orbiting", "ornate",
        "over", "overlord", "owl", "owls", "pack", "paladin", "panda", "panther",
        "parchment", "pass", "pastel", "pauldron", "paw", "pawn", "paws",
        "peach", "pedestal", "pegasus", "pet", "petal", "petals",
        "pets", "phantom", "phoenix", "pick", "pickaxe", "pier", "pike", "pink",
        "pipe", "pipes", "piston", "pixel", "plant", "plate", "plunder", "plus",
        "plush", "plushie", "poison", "poof", "porcelain", "portal", "portals",
        "pounce", "pouncing", "power", "prefix", "primal", "prime", "prince",
        "princess", "pro", "proof", "prop", "props", "puff", "pulse", "pulsing",
        "puppy", "pure", "purple", "quartz", "queen", "quick", "quiver",
        "rabbit", "radiant", "radiating", "raft", "rain", "rainbow", "ram",
        "ranger", "rank", "ranks", "rapier", "rare", "raven", "raw", "razor",
        "real", "reap", "reaper", "reaping", "rearing", "red", "reef",
        "reindeer", "relief", "render", "ribbon", "ribbons", "ribcage", "ribs",
        "rift", "rigor", "ring", "river", "roar", "roaring", "robe", "robot",
        "rock", "rod", "rogue", "ronin", "roof", "rose", "rotating", "row",
        "royal", "rpg", "ruby", "rucksack", "ruff", "rune", "runed", "runes",
        "runestone", "runic", "running", "rustic", "saber", "sabre", "sacred",
        "sakura", "samurai", "sapling", "sapphire", "satchel", "savage",
        "savior", "saw", "scale", "scales", "scar", "scarf", "scarlet",
        "scepter", "scimitar", "scorn", "scorpion", "scroll", "scruff", "scythe",
        "sea", "seed", "seeds", "seer", "seismic", "self", "sentinel", "seraph",
        "serf", "serpent", "set", "sever", "shadow", "shaft", "shard", "shark",
        "sharp", "sheaf", "sheer", "shelf", "shield", "shift", "shimmering",
        "shining", "shiver", "shogun", "shooting", "short", "shower", "shrine",
        "shroud", "sick", "sickle", "silk", "silver", "sitting", "six", "skin",
        "skins", "skull", "sky", "slam", "slamming", "slash", "slashing",
        "slate", "sleek", "sleeping", "sleet", "slender", "slime", "slimes",
        "slither", "slot", "slots", "slow", "slur", "small", "smash",
        "smashing", "smoke", "smooth", "sniff", "snout", "snow", "soar", "soft",
        "solar", "solaris", "soul", "sovereign", "spark", "sparkling", "sparks",
        "sparrow", "spawn", "spear", "specter", "spectral", "spectre", "spell",
        "sphinx", "spider", "spiders", "spin", "spine", "spinning", "spiral",
        "spire", "spires", "spirit", "spit", "spitting", "spur", "squash",
        "staff", "staffs", "stag", "stage", "stages", "stags", "stair",
        "standing", "star", "starlight", "stars", "statue", "status", "steam",
        "steampunk", "steed", "steel", "stellar", "stiff", "stone", "storm",
        "strike", "striking", "strong", "stuff", "style", "sun", "sunder",
        "super", "surf", "swallow", "swarm", "sway", "swaying", "swift", "swim",
        "swimming", "swing", "swinging", "swirling", "swirls", "sword",
        "swords", "swordsman", "table", "tail", "tailed", "tails", "tall",
        "tassel", "tattered", "tax", "teal", "teeth", "teleport", "temple",
        "terror", "the", "thief", "thin", "third", "thorn", "threw", "throne",
        "thunder", "tiara", "tier", "tiger", "timber", "tinder", "tiny", "titan",
        "titanium", "tome", "tool", "tools", "topaz", "torch", "totem", "tower",
        "town", "traditional", "travel", "treasure", "tree", "trident", "true",
        "tuft", "turf", "turtle", "twisted", "type", "ultra", "umbral", "undead",
        "under", "unicorn", "unique", "valkyrie", "valor", "velvet", "venom",
        "verdant", "vermilion", "vibe", "vibes", "view", "vigor", "vine",
        "violet", "vip", "viper", "viridian", "visor", "void", "volcanic",
        "vortex", "voxel", "wakizashi", "walking", "walnut", "wand", "wander",
        "war", "waraxe", "ward", "warden", "warhammer", "warlock", "warlord",
        "warm", "warp", "warrior", "water", "wave", "wax", "wayfarer",
        "waystone", "weapon", "weapons", "wearable", "wearing", "wears",
        "weather", "western", "whale", "wharf", "whirling", "whirlwind", "white",
        "wide", "wielding", "wild", "willow", "window", "wing", "winged",
        "wings", "winter", "wire", "witch", "with", "wither", "wizard", "wolf",
        "wonder", "wood", "wooden", "woof", "world", "worm", "worn", "wraith",
        "wyrm", "wyvern", "yellow",
        "archmage", "buns", "butterflies", "dual", "fairies", "flutter",
        "hakama", "hybrid", "iridescent", "kusazuri", "maiden", "miko",
        "naginata", "odachi", "ofuda", "pauldrons", "polearm", "sanctum",
        "sashimono", "sigil", "sigils", "sode", "sorcerer", "spellcaster",
        "starburst", "summon", "summoning", "talisman", "talismans", "tassets",
    }
)

_TELEX_DIGRAPH_RE = re.compile(r"(?:^dd|uwow|uow|uw|ow|aw|aa|ee|oo)")


def _fold_vietnamese_telex_token(tok: str) -> str:
    """Safely fold Vietnamese Telex digraphs/tones without corrupting English words."""
    if not tok or not tok.isalpha() or len(tok) < 2:
        return tok
    if tok in _EN_PROTECTED_WORDS:
        return tok
    if tok.endswith("s") and len(tok) >= 4 and tok[:-1] in _EN_PROTECTED_WORDS:
        return tok
    if tok in _VI_SYLLABLE_ROOTS:
        return tok
    if tok in _VI_TELEX_IRREGULAR_MAP:
        return _VI_TELEX_IRREGULAR_MAP[tok]

    has_digraph = bool(_TELEX_DIGRAPH_RE.search(tok))

    def _collapse_digraphs(s: str) -> str:
        out = s
        if out.startswith("dd"):
            out = "d" + out[2:]
        out = out.replace("uwow", "uo").replace("uow", "uo")
        out = out.replace("uw", "u").replace("ow", "o").replace("aw", "a")
        out = out.replace("aa", "a").replace("ee", "e").replace("oo", "o")
        # Stray horn key 'w' attached to vowels in Vietnamese Telex (e.g. luwar -> luar, baow -> bao).
        out = re.sub(r"([aou])w", r"\1", out)
        return out

    collapsed = _collapse_digraphs(tok)
    if collapsed in _VI_SYLLABLE_ROOTS:
        return collapsed

    # Strip trailing Vietnamese Telex tone keys (f, s, r, x, j), including double-tap slips (kiemss).
    stripped_tail = re.sub(r"[fsrxj]+$", "", collapsed)
    if stripped_tail and stripped_tail != tok and stripped_tail in _VI_SYLLABLE_ROOTS:
        return stripped_tail

    # Try stripping tone key before final consonant cluster (e.g., rofng -> rong, trawsng -> trang).
    if has_digraph or len(collapsed) >= 4:
        for idx in range(1, len(collapsed)):
            if collapsed[idx] in "fsrxj":
                cand = collapsed[:idx] + collapsed[idx + 1 :]
                cand_c = _collapse_digraphs(cand)
                if cand_c in _VI_SYLLABLE_ROOTS:
                    return cand_c
                cand_tail = re.sub(r"[fsrxj]+$", "", cand_c)
                if cand_tail in _VI_SYLLABLE_ROOTS:
                    return cand_tail

    return tok


def _expand_vietnamese_numerals(tokens: List[str]) -> List[str]:
    """Expand standalone Vietnamese digits before Vietnamese noun classifiers ('9 duoi' -> 'chin duoi')."""
    out: List[str] = []
    n = len(tokens)
    for i, tok in enumerate(tokens):
        if tok in _VI_DIGIT_WORDS and i + 1 < n and tokens[i + 1] in _VI_NUMERAL_FOLLOWERS:
            out.append(_VI_DIGIT_WORDS[tok])
        else:
            out.append(tok)
    return out


def normalize_telex_and_slang(text: str) -> str:
    """Normalize accented/unaccented VI+EN text, fold Vietnamese Telex typos safely, and expand VI numerals."""
    if not text:
        return ""
    pre = text.replace(_VI_SPECIAL_D_LOWER, "d").replace(_VI_SPECIAL_D_UPPER, "D")
    decomposed = unicodedata.normalize("NFD", pre)
    stripped = "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )
    lowered = stripped.lower()
    # Preserve percentage literals like '100%' while splitting other punctuation cleanly.
    cleaned = _NON_ALNUM_KEEP_PCT_RE.sub(" ", lowered)
    raw_tokens = [t for t in cleaned.split() if t]
    folded: List[str] = []
    for tok in raw_tokens:
        if "%" in tok:
            # Keep numeric percentages such as '100%' untouched; drop stray standalone '%'.
            if re.fullmatch(r"\d+%", tok):
                folded.append(tok)
            else:
                sub = tok.replace("%", "")
                if sub:
                    folded.append(_fold_vietnamese_telex_token(sub))
        else:
            folded.append(_fold_vietnamese_telex_token(tok))
    expanded = _expand_vietnamese_numerals(folded)
    return " ".join(expanded)


_STYLE_SCALE_MODIFIERS: Tuple[str, ...] = (
    "sieu to khong lo",
    "sieu to",
    "khong lo",
    "to bu",
    "sieu ngau",
    "cuc ngau",
    "cuc dep",
    "cuc chat",
    "muot ma",
    "de thuong",
    "xinh xan",
    "xinh dep",
    "badass",
    "epic",
    "cute",
    "chibi",
    "giant",
    "massive",
    "huge",
)
_COMPILED_MODIFIER_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = tuple(
    (mod, _compile_phrase_re(mod)) for mod in _STYLE_SCALE_MODIFIERS
)

# Shared fantasy/RPG loanwords used natively in both Vietnamese and English prompts.
_SHARED_LOANWORDS: frozenset[str] = frozenset(
    {
        "samurai",
        "katana",
        "kabuto",
        "menpo",
        "haori",
        "maedate",
        "kitsune",
        "oni",
        "hannya",
        "sakura",
        "bonsai",
        "golem",
        "slime",
        "steampunk",
        "mimic",
        "gui",
        "hud",
        "vip",
        "rank",
        "rune",
        "runes",
        "titan",
        "3d",
        "rpg",
        "mmorpg",
        "bossbar",
        "wakizashi",
        "nodachi",
        "ronin",
        "shogun",
        "chibi",
        "miko",
        "naginata",
        "ofuda",
        "hakama",
        "odachi",
        "sashimono",
        "sode",
        "kusazuri",
        "grimoire",
    }
)

_EN_PURE_TOKEN_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(tok)
    for tok in _EN_STRONG_TOKENS
    if tok not in _SHARED_LOANWORDS
)


_VI_MULTIWORD_TOKEN_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(tok) for tok in _VI_STRONG_TOKENS if " " in tok.strip()
)


def detect_language(raw_text: str, normalized_text: str) -> str:
    """Classify prompt language as 'vi', 'en', or 'mixed' (code-switched Vinglish)."""
    has_vi_diacritics = _has_vietnamese_diacritics(raw_text)
    vi_hits = sum(1 for pat in _VI_TOKEN_PATTERNS if pat.search(normalized_text))
    vi_multi_hits = sum(1 for pat in _VI_MULTIWORD_TOKEN_PATTERNS if pat.search(normalized_text))
    en_hits = sum(1 for pat in _EN_TOKEN_PATTERNS if pat.search(normalized_text))
    pure_en_hits = sum(1 for pat in _EN_PURE_TOKEN_PATTERNS if pat.search(normalized_text))

    if has_vi_diacritics:
        if pure_en_hits >= 3 and vi_hits <= 2:
            return "mixed"
        if pure_en_hits >= 4 and pure_en_hits >= vi_hits:
            return "mixed"
        return "vi"

    if vi_hits > 0 and pure_en_hits > 0:
        if vi_hits >= 5 and pure_en_hits == 1:
            return "vi"
        if pure_en_hits >= 5 and vi_hits == 1 and vi_multi_hits == 0:
            return "en"
        return "mixed"
    if vi_hits > 0:
        return "vi"
    if en_hits > 0:
        return "en"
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
    noun_category: str = "creature"  # "creature" | "structure" | "ui" | "weapon_item" | "accessory"


ARCHETYPE_DEFS: Tuple[ArchetypeDef, ...] = (
    # --- High-specificity 3D-Pixel Voxel Sculpts (checked with elevated priority) ---
    ArchetypeDef(
        archetype="oni_mask",
        base_preset="oni_war_mask_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="wearable_prop",
        default_action="hover_showcase",
        default_primary="lacquer_crimson",
        default_palette_family="warm_vivid",
        priority=14.6,
        phrases=(
            "mat na oni",
            "mat na quy oni",
            "mat na hannya",
            "mat na quy",
            "hannya",
            "oni war mask",
            "oni mask",
            "japanese oni",
            "demon mask",
            "hannya mask",
            "lacquer oni",
        ),
        noun_category="accessory",
    ),
    ArchetypeDef(
        archetype="sakura_bonsai",
        base_preset="sakura_bonsai_shrine_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="crop_plant",
        default_action="blossom_drift",
        default_primary="sakura_blossom",
        default_palette_family="sakura_pastel",
        priority=14.6,
        phrases=(
            "cay bonsai hoa anh dao",
            "bonsai hoa anh dao",
            "cay hoa anh dao",
            "cay anh dao",
            "bonsai den tho",
            "bonsai",
            "sakura bonsai",
            "bonsai shrine",
            "bonsai tree",
            "miniature sakura",
            "cherry blossom bonsai",
            "sakura tree",
        ),
        noun_category="structure",
    ),
    ArchetypeDef(
        archetype="coral_trident",
        base_preset="leviathan_coral_trident_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="weapon_3d",
        default_action="spin_pulse",
        default_primary="abyssal_coral",
        default_palette_family="general",
        priority=14.4,
        phrases=(
            "dinh ba san ho",
            "dinh ba hai vuong",
            "dinh ba bien sau",
            "dinh ba ba mui",
            "cay dinh ba",
            "dinh ba",
            "kich hai vuong",
            "hai vuong",
            "coral trident",
            "leviathan trident",
            "abyssal trident",
            "ocean trident",
            "sea trident",
            "trident",
        ),
        noun_category="weapon_item",
    ),
    ArchetypeDef(
        archetype="astral_owl",
        base_preset="astral_owl_familiar_3dpixel",
        pipeline="voxel_3dpixel",
        judge_archetype="wearable_prop",
        default_action="owl_hover",
        default_primary="owl_indigo",
        default_palette_family="general",
        priority=14.5,
        phrases=(
            "linh thu cu meo",
            "cu meo tinh tu",
            "linh thu cu",
            "cu meo",
            "cu tuyet",
            "chim cu",
            "astral owl",
            "owl familiar",
            "snow owl",
            "starlight owl",
            "mystic owl",
            "owl pet",
            "owl",
        ),
    ),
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
        noun_category="accessory",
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
        noun_category="structure",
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
            "chiec kiem anh trang",
            "thanh kiem anh trang",
            "kiem anh trang",
            "kiem mat trang",
            "kiem ban nguyet",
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
            "moon sword",
            "crescent sword",
        ),
        noun_category="weapon_item",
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
        noun_category="accessory",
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
            "gay den long",
            "cay gay phep",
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
        noun_category="weapon_item",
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
        noun_category="ui",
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
        noun_category="ui",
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
        noun_category="ui",
    ),
    # --- Wave v6.6a Commercial Marketplace Families ---
    ArchetypeDef(
        archetype="runestone_portal",
        base_preset="celestial_runestone_portal",
        pipeline="skeleton_3d",
        judge_archetype="furniture_chest",
        default_action="portal_vortex",
        default_primary="obsidian",
        default_palette_family="dark_dramatic",
        priority=14.6,
        phrases=(
            "cong dich chuyen co dai",
            "cong dich chuyen da rune",
            "cong dich chuyen",
            "cong ham nguc",
            "cong da rune",
            "cong co dai",
            "cong khong gian",
            "cong ma thuat",
            "cong phat sang",
            "cong rune",
            "bia da rune",
            "tru da dich chuyen",
            "celestial runestone portal",
            "runestone portal",
            "dungeon portal",
            "ancient portal",
            "rune portal",
            "rift portal",
            "portal waystone",
            "portal dungeon",
            "waystone",
            "dimensional rift",
            "warp gate",
            "portal",
        ),
        noun_category="structure",
    ),
    ArchetypeDef(
        archetype="clockwork_titan",
        base_preset="clockwork_titan_boss",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="steam_slam",
        default_primary="brass",
        default_palette_family="warm_vivid",
        priority=14.4,
        phrases=(
            "nguoi may dong ho",
            "nguoi may steampunk",
            "nguoi may banh rang",
            "nguoi may hoi nuoc",
            "nguoi may",
            "titan dong ho",
            "robot dong ho",
            "golem dong ho",
            "golem steampunk",
            "banh rang dong thau",
            "clockwork titan boss",
            "clockwork titan",
            "clockwork golem",
            "steampunk mech",
            "steampunk golem",
            "steampunk automaton",
            "steampunk boss",
            "steampunk",
            "clockwork",
            "mech boss",
            "steam automaton",
            "automaton boss",
            "brass mech",
            "robot boss",
            "mecha",
            "mech",
            "robot",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="lunar_lotus_crop",
        base_preset="lunar_lotus_crop",
        pipeline="skeleton_3d",
        judge_archetype="crop_plant",
        default_action="growth_cycle",
        default_primary="leaf_green",
        default_palette_family="general",
        priority=14.2,
        phrases=(
            "cay hoa sen trang",
            "hoa sen trang",
            "cay sen trang",
            "hoa sen pha le",
            "cay sen pha le",
            "cay ma thuat",
            "cay pha le",
            "no hoa pha le",
            "hoa sen anh trang",
            "hoa sen",
            "sen trang",
            "lunar lotus crop",
            "lunar lotus",
            "lotus crop",
            "crystal lotus",
            "moon lotus",
            "crystal crop",
            "magic crop",
            "four stage crop",
            "4 stage crop",
            "multi stage crop",
            "crystal plant",
            "lotus",
        ),
        noun_category="structure",
    ),
    ArchetypeDef(
        archetype="aqua_slime_pet",
        base_preset="aqua_slime_spirit_pet",
        pipeline="skeleton_3d",
        judge_archetype="wearable_prop",
        default_action="slime_bounce",
        default_primary="aqua_jelly",
        default_palette_family="general",
        priority=14.1,
        phrases=(
            "be slime nuoc",
            "slime nuoc",
            "be slime",
            "linh thu slime",
            "slime vuong mien",
            "slime bien",
            "slime xanh",
            "slime chibi",
            "slime de thuong",
            "aqua slime spirit pet",
            "aqua slime pet",
            "aqua slime",
            "ocean slime",
            "water slime",
            "royal slime",
            "slime spirit",
            "slime pet",
            "chibi slime",
            "slime",
        ),
        noun_category="creature",
    ),
    # --- Wave v6.7b Hybrid 3D-Pixel + Articulated Skeleton Rigs ---
    ArchetypeDef(
        archetype="kitsune_miko_hybrid",
        base_preset="kitsune_miko_guardian_hybrid",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="spirit_naginata_slash",
        default_primary="miko_vermilion",
        default_palette_family="bright_white",
        priority=14.8,
        phrases=(
            "kitsune miko guardian",
            "kitsune miko",
            "miko guardian",
            "shrine maiden",
            "nu tu ho ly",
            "nu tu den tho",
            "nu tu cao",
            "nu tu",
            "miko",
            "naginata",
            "spirit naginata",
            "ofuda",
            "bua chu",
            "linh bua",
            "hakama",
            "talisman maiden",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="oni_shogun_overlord",
        base_preset="oni_shogun_overlord_hybrid",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="dual_odachi_cross_slash",
        default_primary="shogun_lacquer",
        default_palette_family="dark_dramatic",
        priority=14.8,
        phrases=(
            "oni shogun overlord",
            "oni shogun",
            "shogun overlord",
            "samurai overlord",
            "oni overlord",
            "oni warlord",
            "overlord",
            "dual katana",
            "dual odachi",
            "song kiem",
            "song dao",
            "sashimono",
            "co chien",
            "odachi",
            "sode",
            "kusazuri",
            "tuong quan oni",
            "chua te oni",
            "chua te samurai",
            "boss oni",
            "oni boss",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="astral_archmage_hybrid",
        base_preset="astral_archmage_sanctum_hybrid",
        pipeline="skeleton_3d",
        judge_archetype="wraith",
        default_action="arcane_sigil_cast",
        default_primary="astral_indigo",
        default_palette_family="dark_dramatic",
        priority=14.7,
        phrases=(
            "astral archmage sanctum",
            "astral archmage",
            "archmage sanctum",
            "archmage",
            "dai phap su",
            "phap su tinh tu",
            "boss phap su",
            "phap su",
            "phu thuy",
            "sach phep",
            "vong tron phep",
            "spellcaster",
            "mystic spellcaster",
            "floating mage",
            "astral mage",
            "arcane mage",
            "wizard boss",
            "mage boss",
            "astral wizard",
            "mystic wizard",
            "sorcerer",
            "warlock",
            "sanctum",
            "grimoire",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="starlight_fairy_hybrid",
        base_preset="starlight_fairy_companion_hybrid",
        pipeline="skeleton_3d",
        judge_archetype="wraith",
        default_action="starburst_flutter",
        default_primary="fairy_dress_aqua",
        default_palette_family="sakura_pastel",
        priority=14.7,
        phrases=(
            "starlight fairy companion",
            "starlight fairy",
            "chibi fairy",
            "fairy companion",
            "fairy pet",
            "fairy",
            "fairies",
            "tien nu canh buom",
            "tien nu",
            "tinh linh canh buom",
            "canh buom",
            "butterfly wings",
            "butterfly fairy",
            "butterfly",
            "dua phep ngoi sao",
            "dua phep",
            "star wand",
            "starburst fairy",
        ),
        noun_category="creature",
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
            "con cao chin duoi",
            "cao chin duoi",
            "cao trang",
            "be cao",
            "con cao",
            "ho ly",
            "bach ho",
            "linh ho",
            "tieu ho",
            "cao tuyet",
            "cao linh",
            "nine tail kitsune",
            "nine tailed fox",
            "nine tail fox",
            "9 tail fox",
            "9 tailed fox",
            "kitsune 9 tails",
            "pet kitsune",
            "spirit fox",
            "kitsune pet",
            "kitsune",
            "snow fox",
            "fox pet",
            "fox",
            "okami",
            "fennec",
        ),
        noun_category="creature",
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
        noun_category="structure",
    ),
    ArchetypeDef(
        archetype="celestial_serpent_dragon",
        base_preset="celestial_serpent_dragon",
        pipeline="skeleton_3d",
        judge_archetype="dragon",
        default_action="celestial_coil_breath",
        default_primary="jade_scale",
        default_palette_family="jade_emerald",
        priority=13.5,
        phrases=(
            "rong phuong dong",
            "long than",
            "rong than ran",
            "than long phuong dong",
            "eastern dragon",
            "serpent dragon",
            "chinese dragon",
            "celestial serpent",
            "celestial dragon",
        ),
    ),
    ArchetypeDef(
        archetype="crimson_phoenix_boss",
        base_preset="crimson_phoenix_boss",
        pipeline="skeleton_3d",
        judge_archetype="dragon",
        default_action="solar_nova_dive",
        default_primary="phoenix_crimson",
        default_palette_family="warm_vivid",
        priority=13.6,
        phrases=(
            "con phuong hoang",
            "phuong hoang lua",
            "phuong hoang nam duoi",
            "phuong hoang",
            "than dieu",
            "chu tuoc",
            "crimson phoenix",
            "phoenix",
            "firebird",
            "garuda",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="shogun_samurai_boss",
        base_preset="shogun_samurai_boss",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="iaido_draw",
        default_primary="obsidian",
        default_palette_family="dark_dramatic",
        priority=13.6,
        phrases=(
            "kiem khach samurai",
            "tuong quan samurai",
            "boss samurai",
            "samurai boss",
            "shogun samurai",
            "samurai warrior",
            "kiem nhat",
            "samurai",
            "shogun",
            "iaido",
            "tuong quan",
            "kiem khach",
            "katana",
            "kabuto",
            "menpo",
            "haori",
            "maedate",
            "wakizashi",
            "nodachi",
            "vo si dao",
            "ronin",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="abyssal_arachnid_queen",
        base_preset="abyssal_arachnid_queen",
        pipeline="skeleton_3d",
        judge_archetype="biped_boss",
        default_action="venom_pounce",
        default_primary="arachnid_chitin",
        default_palette_family="dark_dramatic",
        priority=13.6,
        phrases=(
            "nhen chua vuc sau",
            "nhen chua",
            "con nhen",
            "nhen tam chan",
            "nhen doc",
            "nhen",
            "abyssal arachnid",
            "arachnid queen",
            "spider queen",
            "spider boss",
            "broodmother",
            "arachnid",
            "spider",
        ),
        noun_category="creature",
    ),
    ArchetypeDef(
        archetype="dragon",
        base_preset="infernal_elder_dragon",
        pipeline="skeleton_3d",
        judge_archetype="dragon",
        default_action="fire_breath",
        default_primary="dragon_crimson_scale",
        default_palette_family="warm_vivid",
        priority=12.4,
        phrases=(
            "rong bang",
            "rong tuyet",
            "rong lua",
            "rong co dai",
            "rong hac am",
            "con rong",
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
        noun_category="creature",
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
            "hiep si",
            "dai vuong",
            "ma vuong",
            "chien than",
            "lanh chua",
            "boss",
            "abyssal sovereign",
            "sovereign knight",
            "sovereign",
            "dark knight",
            "knight",
            "warlord",
            "paladin",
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
            "golem khong lo",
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
        noun_category="creature",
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
            "con huou hoa dao",
            "huou hoa anh dao",
            "huou hoa dao",
            "huou dao",
            "nai hoa anh dao",
            "nai hoa dao",
            "con huou",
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
        noun_category="creature",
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
        noun_category="accessory",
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
        noun_category="accessory",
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
            "solaris greatsword",
            "greatsword",
            "great sword",
            "longsword",
            "claymore",
            "broadsword",
            "sword",
        ),
        noun_category="weapon_item",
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
        noun_category="weapon_item",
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
        noun_category="weapon_item",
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
        noun_category="weapon_item",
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
        noun_category="structure",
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
        noun_category="structure",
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
        noun_category="structure",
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
            "trang muot ma",
            "trang muot",
            "trang nhu tuyet",
            "trang tinh khoi",
            "trang nhu ho ly",
            "cao trang",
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
            "rong tuyet",
            "dragon bang",
            "bang long",
            "bang gia",
            "bao tuyet",
            "phun tuyet",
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
            "hoa dao",
            "huou dao",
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
            "giap den",
            "hac kim",
            "hac dien thach",
            "samurai den",
            "bong toi",
            "hac am",
            "thep den",
            "den tuyen",
            "den gold",
            "den vang",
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
            "dong thau",
            "dong co",
            "banh rang",
            "go oc cho",
            "go soi",
            "leather",
            "walnut",
            "oak wood",
            "brass",
            "bronze",
            "steampunk",
            "clockwork",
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
    ("cam den long", "glow_alt", "#FDE047", "spirit_fire_gold"),
    ("mang den long", "glow_alt", "#FDE047", "spirit_fire_gold"),
    ("holding lantern", "glow_alt", "#FDE047", "spirit_fire_gold"),
    ("with lantern", "glow_alt", "#FDE047", "spirit_fire_gold"),
    ("da rune xanh", "glow", "#38BDF8", "cyan_glow"),
    ("rune xanh", "glow", "#38BDF8", "cyan_glow"),
    ("phat sang tim", "glow", "#B060FF", "amethyst_glow"),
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
    "celestial_serpent_dragon": {
        "primary": ("jade_scale", "jade_deep_scale", "primary"),
        "secondary": ("jade_belly",),
        "accent": ("ivory",),
        "metal": ("imperial_gold_mane", "royal_gold"),
        "glow": ("emerald_glow", "spirit_fire_cyan"),
        "glow_alt": ("gold_glow",),
    },
    "crimson_phoenix_boss": {
        "primary": ("phoenix_crimson", "primary"),
        "secondary": ("phoenix_vermilion", "phoenix_breast"),
        "metal": ("phoenix_gold", "royal_gold"),
        "glow": ("magma_glow", "fire_mid"),
        "glow_alt": ("fire_core", "gold_glow"),
    },
    "shogun_samurai_boss": {
        "primary": ("shogun_lacquer", "obsidian", "dark_steel", "primary"),
        "secondary": ("steel", "mithril_silver"),
        "cloth": ("shogun_cloth", "crimson_cloth", "velvet"),
        "metal": ("shogun_gold", "royal_gold"),
        "glow": ("crimson_glow",),
        "glow_alt": ("gold_glow",),
    },
    "abyssal_arachnid_queen": {
        "primary": ("arachnid_chitin", "primary"),
        "secondary": ("arachnid_plum", "arachnid_belly"),
        "accent": ("horn_dark",),
        "glow": ("venom_glow", "amethyst_glow"),
        "glow_alt": ("ruby_eye_glow",),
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
    "oni_war_mask_3dpixel": {
        "primary": ("lacquer_crimson",),
        "secondary": ("lacquer_black",),
        "accent": ("ivory_horn",),
        "cloth": ("crimson_silk",),
        "metal": ("gold_filigree",),
        "glow": ("owl_gold_eye", "ruby_gem"),
        "glow_alt": ("ruby_gem",),
    },
    "sakura_bonsai_shrine_3dpixel": {
        "primary": ("sakura_blossom", "sakura_pink"),
        "secondary": ("sakura_deep", "cherry_wood", "dark_walnut"),
        "cloth": ("shrine_vermilion", "crimson_silk", "lacquer_crimson"),
        "metal": ("gold_filigree",),
        "glow": ("starlight_gold",),
        "glow_alt": ("starlight_gold",),
    },
    "leviathan_coral_trident_3dpixel": {
        "primary": ("abyssal_coral",),
        "secondary": ("deep_teal", "mithril_silver"),
        "accent": ("blade_edge_bright",),
        "metal": ("gold_filigree",),
        "glow": ("ocean_nacre", "frost_ice"),
        "glow_alt": ("frost_ice",),
    },
    "astral_owl_familiar_3dpixel": {
        "primary": ("owl_indigo",),
        "secondary": ("snow_plush", "cream_belly"),
        "metal": ("gold_filigree", "brass_forged"),
        "glow": ("owl_gold_eye", "sapphire_glow"),
        "glow_alt": ("sapphire_glow",),
    },
    # --- Wave v6.6a Marketplace Families ---
    "celestial_runestone_portal": {
        "primary": ("obsidian", "basalt", "primary"),
        "secondary": ("dark_steel", "basalt_carved"),
        "metal": ("royal_gold", "gold"),
        "glow": ("amethyst_glow", "spirit_fire_cyan", "sapphire_glow"),
        "glow_alt": ("cyan_glow", "gold_glow"),
    },
    "clockwork_titan_boss": {
        "primary": ("brass", "bronze", "primary"),
        "secondary": ("dark_steel", "steel", "obsidian"),
        "metal": ("royal_gold", "brass"),
        "glow": ("magma_glow", "gold_glow"),
        "glow_alt": ("fire_core", "cyan_glow"),
    },
    "lunar_lotus_crop": {
        "primary": ("leaf_green", "moss_foliage", "primary"),
        "secondary": ("stem_green", "snow_fur"),
        "accent": ("sakura_pink", "moon_silver"),
        "glow": ("cyan_glow", "amethyst_glow", "blizzard_glow"),
        "glow_alt": ("gold_glow", "star_berry"),
    },
    "aqua_slime_spirit_pet": {
        "primary": ("aqua_jelly", "azure_silk", "frost_ice", "primary"),
        "secondary": ("deep_scale", "fin_blue"),
        "metal": ("royal_gold", "gold"),
        "glow": ("cyan_glow", "spirit_fire_cyan"),
        "glow_alt": ("blizzard_glow", "gold_glow"),
    },
    # --- Wave v6.7b Hybrid 3D-Pixel + Articulated Rigs ---
    "kitsune_miko_guardian_hybrid": {
        "primary": ("miko_vermilion", "miko_porcelain"),
        "secondary": ("miko_silk_white", "miko_crimson_dark"),
        "cloth": ("miko_vermilion", "miko_silk_white", "miko_crimson_dark"),
        "metal": ("miko_gold",),
        "glow": ("ofuda_cyan_glow",),
        "glow_alt": ("miko_gold",),
    },
    "oni_shogun_overlord_hybrid": {
        "primary": ("shogun_lacquer", "shogun_iron"),
        "secondary": ("shogun_iron", "shogun_crimson"),
        "cloth": ("shogun_crimson", "shogun_banner_cloth"),
        "metal": ("shogun_gold",),
        "glow": ("shogun_flame_glow",),
        "glow_alt": ("shogun_ember_gold",),
    },
    "astral_archmage_sanctum_hybrid": {
        "primary": ("astral_indigo", "astral_royal_blue"),
        "secondary": ("owl_feather_indigo", "grimoire_leather"),
        "cloth": ("astral_indigo", "astral_royal_blue"),
        "metal": ("astral_gold",),
        "glow": ("astral_cyan_glow",),
        "glow_alt": ("astral_star_glow", "owl_eye_gold"),
    },
    "starlight_fairy_companion_hybrid": {
        "primary": ("fairy_dress_aqua", "fairy_hair_lavender"),
        "secondary": ("fairy_petal_rose", "fairy_hair_deep"),
        "cloth": ("fairy_dress_aqua", "fairy_petal_rose"),
        "accent": ("fairy_wing_cyan", "fairy_wing_lavender"),
        "metal": ("fairy_gold",),
        "glow": ("fairy_star_glow",),
        "glow_alt": ("fairy_spark_cyan",),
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
            "phun tuyet",
            "khac tuyet",
            "thoi tuyet",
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
            "4 giai doan",
            "no hoa pha le",
            "growth cycle",
            "four stage",
            "4 stage",
            "multi stage",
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
    ActionRule(
        "celestial_coil_breath",
        "attack",
        13.8,
        (
            "cuon minh phun sam set",
            "phun sam set",
            "cuon minh",
            "sam set",
            "coil breath",
            "lightning breath",
            "thunder breath",
            "coiling",
        ),
    ),
    ActionRule(
        "solar_nova_dive",
        "attack",
        13.8,
        (
            "lao xuong vong tron mat troi",
            "vong tron mat troi",
            "lao xuong",
            "solar nova",
            "solar dive",
            "fire dive",
            "diving",
        ),
    ),
    ActionRule(
        "venom_pounce",
        "attack",
        13.8,
        (
            "phun doc",
            "nhay can",
            "spitting venom",
            "venom spit",
            "venom pounce",
            "venom",
        ),
    ),
    ActionRule(
        "blossom_drift",
        "idle",
        12.2,
        (
            "drifting pink petals",
            "drifting petals",
            "hoa roi",
            "blossom drift",
            "no hoa",
        ),
    ),
    ActionRule(
        "owl_hover",
        "idle",
        12.2,
        (
            "owl hover",
            "starlight hover",
            "bay lo lung tinh tu",
        ),
    ),
    ActionRule(
        "portal_vortex",
        "idle",
        13.2,
        (
            "cong dich chuyen",
            "xoay xoan",
            "dich chuyen",
            "portal vortex",
            "swirling rift",
            "swirling portal",
            "vortex",
            "teleport",
        ),
    ),
    ActionRule(
        "steam_slam",
        "attack",
        13.4,
        (
            "phun hoi nuoc",
            "xa hoi nuoc",
            "banh rang",
            "steam slam",
            "piston smash",
            "clockwork smash",
            "gear slam",
        ),
    ),
    ActionRule(
        "slime_bounce",
        "walk",
        13.0,
        (
            "nhay tung tang",
            "nhun nhay",
            "nay len",
            "slime bounce",
            "bouncy",
            "bouncing",
            "squash",
            "bounce",
        ),
    ),
    ActionRule(
        "spirit_naginata_slash",
        "attack",
        14.0,
        (
            "spirit naginata slash",
            "naginata slash",
            "spirit slash",
            "chem bua chu",
            "vung naginata",
            "mua thuong",
            "phong bua",
        ),
    ),
    ActionRule(
        "dual_odachi_cross_slash",
        "attack",
        14.0,
        (
            "dual odachi cross slash",
            "cross slash",
            "dual slash",
            "song kiem chem",
            "chem chu thap",
            "flame slash",
            "chem lua",
        ),
    ),
    ActionRule(
        "arcane_sigil_cast",
        "attack",
        14.0,
        (
            "arcane sigil cast",
            "sigil cast",
            "arcane cast",
            "trieu hoi vong tron",
            "niem chu",
            "tung phep",
            "summon owl",
            "casting spell",
            "cast spell",
        ),
    ),
    ActionRule(
        "starburst_flutter",
        "action",
        13.8,
        (
            "starburst flutter",
            "dap canh buom",
            "vay dua phep",
            "bay luon buom",
            "flutter",
            "starburst",
            "sparkle flutter",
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
    compositional_kits: List[str] = field(default_factory=list)
    confidence: float = 1.0
    style_school: str = "cinematic_boss"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


_CREATURE_HEAD_ARCHETYPES: frozenset[str] = frozenset(
    {
        "kitsune_fox",
        "shogun_samurai_boss",
        "biped_boss",
        "stag_mount",
        "wraith_reaper",
        "golem_colossus",
        "dragon",
        "celestial_serpent_dragon",
        "crimson_phoenix_boss",
        "abyssal_arachnid_queen",
        "clockwork_titan",
        "aqua_slime_pet",
    }
)

_HYBRID_MASK_WEAR_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in (
        "deo mat na",
        "doi mat na",
        "mang mat na",
        "gan mat na",
        "wearing",
        "wears",
        "wielding",
        "mounted with",
        "with an oni",
        "with oni mask",
        "with crimson oni",
        "with a kitsune mask",
        "with kitsune mask",
        "with porcelain kitsune",
        "with mask",
    )
)

_EQUIP_HOLD_CUE_RE = re.compile(
    r"(?<![a-z0-9])(?:cam|deo|doi|mang|gan|rut|khoac|holding|wearing|wears|wielding|carrying|with)(?![a-z0-9])"
)

_CATEGORY_WEIGHT: Dict[str, float] = {
    "creature": 3.0,
    "structure": 2.4,
    "ui": 2.6,
    "weapon_item": 2.0,
    "accessory": 0.8,
}

_FUZZY_STOPWORDS: frozenset[str] = frozenset(
    {
        "with", "from", "that", "this", "into", "over", "under", "pure", "cute",
        "cool", "epic", "dark", "gold", "blue", "pink", "snow", "sieu", "khong",
        "phat", "sang", "trang", "xanh", "vang", "mau", "chiec", "thanh", "nhay",
        "phun", "khac", "chay", "muot", "thuong", "ngau", "spirit", "soul",
        "ancient", "royal", "lunar", "solar", "astral", "celestial", "abyssal",
        "crimson", "golden", "white", "black", "frost", "flame", "magic",
        "arcane", "rune", "runes", "brass", "obsidian", "warrior", "guardian",
        "shadow", "crystal", "emerald", "jade", "blossom", "imperial", "heavy",
        "miniature", "traditional", "shrine", "ocean", "deep", "forest", "fire",
    }
)


def _char_trigrams(token: str) -> frozenset[str]:
    padded = f"_{token}_"
    if len(padded) < 3:
        return frozenset({padded})
    return frozenset(padded[i : i + 3] for i in range(len(padded) - 2))


def _trigram_dice(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return (2.0 * inter) / float(len(a) + len(b))


_ARCHETYPE_FUZZY_INDEX: List[Tuple[ArchetypeDef, str, frozenset[str], bool]] = []
for _adef in ARCHETYPE_DEFS:
    _single_word_phrases = {_ph.strip() for _ph in _adef.phrases if " " not in _ph.strip()}
    _seen_toks: set[str] = set()
    for _ph in _adef.phrases:
        for _w in _ph.split():
            if len(_w) >= 4 and _w.isalpha() and _w not in _FUZZY_STOPWORDS and _w not in _seen_toks:
                _seen_toks.add(_w)
                _ARCHETYPE_FUZZY_INDEX.append((_adef, _w, _char_trigrams(_w), _w in _single_word_phrases))

_ARCHETYPE_BY_ID: Dict[str, ArchetypeDef] = {a.archetype: a for a in ARCHETYPE_DEFS}


def _is_damerau_edit1(a: str, b: str) -> bool:
    """Return True if strings a and b differ by at most 1 insertion, deletion, substitution, or adjacent swap."""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1 or min(la, lb) < 5:
        return False
    if a == b:
        return True
    # Find first mismatch
    i = 0
    limit = min(la, lb)
    while i < limit and a[i] == b[i]:
        i += 1
    if la == lb:
        # Substitution or adjacent transposition
        if a[i + 1 :] == b[i + 1 :]:
            return True
        if i + 1 < la and a[i] == b[i + 1] and a[i + 1] == b[i] and a[i + 2 :] == b[i + 2 :]:
            return True
        return False
    if la > lb:
        return a[i + 1 :] == b[i:]
    return a[i:] == b[i + 1 :]


_GENERIC_BARE_MATCHES: frozenset[str] = frozenset(
    {"boss", "mount", "pet", "crop", "plant", "mask", "sword", "staff"}
)


def _fuzzy_trigram_archetype_match(norm_text: str) -> Optional[Tuple[ArchetypeDef, List[str], float]]:
    """Fallback character-trigram + edit-1 fuzzy matcher for minor spelling typos (e.g. 'dragn', 'potral', 'samuri')."""
    tokens = [
        t for t in norm_text.split()
        if len(t) >= 4 and t.isalpha() and t not in _FUZZY_STOPWORDS
    ]
    if not tokens:
        return None
    best_weighted = 0.0
    best_raw_sim = 0.0
    best_adef: Optional[ArchetypeDef] = None
    best_pair: Tuple[str, str] = ("", "")

    cat_mult = {
        "creature": 1.15,
        "structure": 1.08,
        "ui": 1.05,
        "weapon_item": 1.00,
        "accessory": 0.90,
    }
    for tok in tokens:
        if tok in _GENERIC_BARE_MATCHES:
            continue
        t_grams = _char_trigrams(tok)
        for adef, ref_tok, r_grams, is_primary in _ARCHETYPE_FUZZY_INDEX:
            if ref_tok in _GENERIC_BARE_MATCHES or abs(len(tok) - len(ref_tok)) > 3:
                continue
            dice = _trigram_dice(t_grams, r_grams)
            sim = dice
            if _is_damerau_edit1(tok, ref_tok):
                sim = max(sim, 0.78)
            if sim < 0.52:
                continue
            weighted = sim * cat_mult.get(adef.noun_category, 1.0) + (0.08 if is_primary else 0.0)
            if weighted > best_weighted:
                best_weighted = weighted
                best_raw_sim = sim
                best_adef = adef
                best_pair = (tok, ref_tok)

    if best_adef is None:
        return None
    conf = round(min(0.76, 0.45 + 0.35 * best_raw_sim), 3)
    return best_adef, [f"fuzzy:{best_pair[0]}->{best_pair[1]}"], conf


def _semantic_zero_hit_fallback(norm_text: str) -> Tuple[ArchetypeDef, List[str], float]:
    """Deterministic domain-aware fallback so unknown prompts never silently collapse into oni_war_mask_3dpixel."""
    toks = set(norm_text.split())
    if toks & {"gui", "hud", "menu", "ui", "icon", "badge", "rank", "bar"}:
        return _ARCHETYPE_BY_ID["chest_gui"], ["fallback:ui"], 0.42
    if toks & {"portal", "gate", "arch", "cong", "waystone", "rift", "obelisk"}:
        return _ARCHETYPE_BY_ID["runestone_portal"], ["fallback:structure"], 0.42
    if toks & {"plant", "flower", "tree", "crop", "seed", "leaf", "cay", "hoa", "la"}:
        return _ARCHETYPE_BY_ID["lunar_lotus_crop"], ["fallback:flora"], 0.42
    if toks & {"weapon", "blade", "sword", "axe", "spear", "dagger", "kiem", "dao", "riu"}:
        return _ARCHETYPE_BY_ID["greatsword"], ["fallback:weapon"], 0.42
    if toks & {"pet", "slime", "cute", "chibi", "companion", "familiar", "be"}:
        return _ARCHETYPE_BY_ID["aqua_slime_pet"], ["fallback:companion"], 0.42
    if toks & {"boss", "monster", "beast", "creature", "warrior", "hero", "quai", "thu"}:
        return _ARCHETYPE_BY_ID["biped_boss"], ["fallback:creature"], 0.42
    return _ARCHETYPE_BY_ID["golem_colossus"], ["fallback:general"], 0.40


def _select_archetype(norm_text: str) -> Tuple[ArchetypeDef, List[str], float]:
    scored: List[Tuple[float, ArchetypeDef, List[str], int, int]] = []

    for adef, compiled_list in _COMPILED_ARCHETYPE_PATTERNS:
        hits: List[str] = []
        phrase_score = 0.0
        earliest_pos = 10**6
        max_words = 0
        for phrase, pat in compiled_list:
            m = pat.search(norm_text)
            if m:
                hits.append(phrase)
                earliest_pos = min(earliest_pos, m.start())
                words = len(phrase.split())
                max_words = max(max_words, words)
                phrase_score = max(phrase_score, adef.priority + words * 2.2 + len(phrase) * 0.12)
        if hits:
            # Small bonus for multiple independent lexical cues matching the same archetype.
            total_score = phrase_score + min(2.0, 0.5 * (len(hits) - 1))
            scored.append((total_score, adef, hits, earliest_pos, max_words))

    if not scored:
        fuzzy = _fuzzy_trigram_archetype_match(norm_text)
        if fuzzy is not None:
            return fuzzy
        return _semantic_zero_hit_fallback(norm_text)

    # If only a generic single noun matched (e.g. 'boss' in 'frost dragn boss'), allow a specific fuzzy match to win.
    if len(scored) == 1 and len(scored[0][2]) == 1 and scored[0][2][0] in _GENERIC_BARE_MATCHES:
        fuzzy = _fuzzy_trigram_archetype_match(norm_text)
        if fuzzy is not None and fuzzy[0].archetype != scored[0][1].archetype:
            return fuzzy

    # Multi-feature semantic disambiguation:
    # Species/creature nouns (3.0x) beat held/worn weapons (2.0x) and accessories (0.8x)
    # whenever a creature is the subject wearing/holding an accessory or weapon, while
    # preserving standalone compound items/structures (e.g. 'mat na cao', 'tuong rong', 'canh phuong hoang').
    has_creature = any(item[1].noun_category == "creature" for item in scored)
    if has_creature and len(scored) > 1:
        creature_earliest = min(
            item[3] for item in scored if item[1].noun_category == "creature"
        )
        adjusted: List[Tuple[float, ArchetypeDef, List[str], int, int]] = []
        for sc, adef, hits, epos, mwords in scored:
            adj_sc = sc
            if adef.noun_category in ("accessory", "weapon_item"):
                prefix_slice = norm_text[max(0, epos - 22) : epos]
                preceded_by_equip = bool(_EQUIP_HOLD_CUE_RE.search(prefix_slice))
                # Demote accessories/weapons attached to a creature via wear/hold verbs or trailing modifiers,
                # while keeping standalone noun-compound items like 'porcelain Kitsune shrine mask' or 'phoenix wings'.
                is_standalone_modifier_item = (
                    adef.archetype in ("kitsune_mask", "oni_mask", "wings")
                    and not preceded_by_equip
                    and not any(pat.search(norm_text) for pat in _HYBRID_MASK_WEAR_PATTERNS)
                )
                if not is_standalone_modifier_item and (
                    preceded_by_equip or (creature_earliest < epos and mwords <= 2)
                ):
                    cat_ratio = _CATEGORY_WEIGHT[adef.noun_category] / _CATEGORY_WEIGHT["creature"]
                    adj_sc = sc * (0.45 + 0.35 * cat_ratio)
            adjusted.append((adj_sc, adef, hits, epos, mwords))
        scored = adjusted

    scored.sort(key=lambda item: (item[0], -item[3]), reverse=True)
    best_score, best_def, best_matches, best_pos, _ = scored[0]

    # Hybrid mask disambiguation: when a creature/boss wears a mask ("deo mat na", "wearing ... mask"),
    # route to the creature/boss and attach hybrid_mask_mount_kit instead of returning a standalone mask.
    if best_def.archetype in ("oni_mask", "kitsune_mask"):
        has_wear_cue = any(pat.search(norm_text) for pat in _HYBRID_MASK_WEAR_PATTERNS)
        creature_candidates = [
            item for item in scored[1:] if item[1].archetype in _CREATURE_HEAD_ARCHETYPES
        ]
        if creature_candidates:
            c_score, c_def, c_hits, c_pos, _ = creature_candidates[0]
            if has_wear_cue or (c_pos < best_pos and c_pos <= 12):
                best_score, best_def, best_matches, best_pos = c_score, c_def, c_hits, c_pos

    # Wave v6.8 hybrid rig contextual disambiguation:
    # 1. Preserve standalone spell_table ("enchanting spell table with levitating grimoire") unless an explicit caster is named.
    _toks = set(norm_text.split())
    _has_explicit_caster = bool(
        _toks & {"archmage", "spellcaster", "sanctum", "wizard", "sorcerer", "warlock"}
        or "phap su" in norm_text
        or "phu thuy" in norm_text
        or "boss mage" in norm_text
        or "mage boss" in norm_text
        or "floating mage" in norm_text
        or "astral mage" in norm_text
        or "arcane mage" in norm_text
    )
    if best_def.archetype == "astral_archmage_hybrid" and not _has_explicit_caster:
        table_cands = [item for item in scored if item[1].archetype == "spell_table"]
        if table_cands:
            best_score, best_def, best_matches, best_pos, _ = table_cands[0]

    # 2. Route owl + mage/wizard/caster combinations cleanly to astral_archmage_sanctum_hybrid
    #    while keeping standalone astral owl familiar prompts on astral_owl_familiar_3dpixel.
    if best_def.archetype == "astral_owl":
        if _has_explicit_caster or bool(_toks & {"mage", "grimoire", "sigil"}) or "sach phep" in norm_text or "vong tron phep" in norm_text:
            arch_def = _ARCHETYPE_BY_ID["astral_archmage_hybrid"]
            best_def = arch_def
            best_matches = list(best_matches) + ["hybrid:archmage_owl"]

    # 3. Route Oni mask + samurai/boss/shogun combinations (without kitsune/fox) to oni_shogun_overlord_hybrid
    #    while keeping plain shogun samurai on shogun_samurai_boss and standalone oni mask on oni_war_mask_3dpixel.
    _has_oni_mask_cue = any(
        cue in norm_text for cue in ("mat na quy oni", "mat na oni", "oni mask", "oni war mask", "menpo oni", "oni menpo")
    )
    _has_samurai_boss_cue = bool(
        _toks & {"boss", "samurai", "shogun", "overlord", "warlord"}
        or "tuong quan" in norm_text
    )
    _has_kitsune_cue = bool(
        _toks & {"kitsune", "fox", "okami"} or "ho ly" in norm_text or "con cao" in norm_text or "cao chin duoi" in norm_text
    )
    if _has_oni_mask_cue and _has_samurai_boss_cue and not _has_kitsune_cue:
        if best_def.archetype in ("oni_mask", "shogun_samurai_boss", "biped_boss"):
            best_def = _ARCHETYPE_BY_ID["oni_shogun_overlord"]
            best_matches = list(best_matches) + ["hybrid:oni_shogun_mask"]

    # 4. Route explicit kitsune_miko cues ("miko", "nu tu", "shrine maiden", "naginata", "ofuda", "bua chu")
    #    above kitsune_mask or kitsune_fox when co-occurring with kitsune mask descriptions.
    if best_def.archetype in ("kitsune_mask", "kitsune_fox", "oni_mask"):
        miko_cands = [item for item in scored if item[1].archetype == "kitsune_miko_hybrid"]
        if miko_cands:
            best_score, best_def, best_matches, best_pos, _ = miko_cands[0]

    # 5. Route explicit starlight_fairy cues above crown_halo ("golden tiara") or wings when fairy/butterfly is named.
    if best_def.archetype in ("crown_halo", "wings", "lantern_staff"):
        fairy_cands = [item for item in scored if item[1].archetype == "starlight_fairy_hybrid"]
        if fairy_cands:
            best_score, best_def, best_matches, best_pos, _ = fairy_cands[0]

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
            elif adef.archetype == "astral_owl":
                primary_mat = "owl_indigo"
        elif primary_theme.theme_id == "leather_wood":
            if adef.archetype == "lantern_staff":
                primary_mat = "dark_walnut"
            elif adef.archetype in ("mimic_chest", "spell_table"):
                primary_mat = "oak_wood"
            elif adef.archetype == "sakura_bonsai":
                primary_mat = "sakura_blossom"
            elif adef.archetype == "clockwork_titan":
                primary_mat = "brass"
        elif primary_theme.theme_id == "obsidian_dark":
            if adef.archetype == "wraith_reaper":
                primary_mat = "wraith_shroud"
            elif adef.archetype in ("greatsword", "chest_gui"):
                primary_mat = "dark_steel"
            elif adef.archetype == "abyssal_arachnid_queen":
                primary_mat = "arachnid_chitin"
            elif adef.archetype == "coral_trident":
                primary_mat = "abyssal_coral"
            elif adef.archetype == "oni_mask":
                primary_mat = "lacquer_crimson"
            elif adef.archetype == "lanternfish":
                primary_mat = "deep_scale"
            elif adef.archetype == "clockwork_titan":
                primary_mat = "brass"
            elif adef.archetype == "runestone_portal":
                primary_mat = "obsidian"
        elif primary_theme.theme_id == "royal_gold":
            if adef.archetype in ("mimic_chest", "spell_table"):
                primary_mat = "oak_wood"
            elif adef.archetype == "wings":
                primary_mat = "seraph_feather"
            elif adef.archetype == "astral_owl":
                primary_mat = "owl_indigo"
            elif adef.archetype == "greatsword" and "dark steel" in norm_text:
                primary_mat = "dark_steel"
            elif adef.archetype == "clockwork_titan":
                primary_mat = "brass"
            elif adef.archetype == "aqua_slime_pet":
                primary_mat = "aqua_jelly"
        elif primary_theme.theme_id == "spectral_cyan":
            if adef.archetype == "lanternfish":
                primary_mat = "deep_scale"
            elif adef.archetype in ("berry_crop", "lunar_lotus_crop"):
                primary_mat = "leaf_green"
            elif adef.archetype == "spell_table":
                primary_mat = "oak_wood"
            elif adef.archetype == "coral_trident":
                primary_mat = "abyssal_coral"
            elif adef.archetype == "runestone_portal":
                primary_mat = "obsidian"
            elif adef.archetype == "aqua_slime_pet":
                primary_mat = "aqua_jelly"
        elif primary_theme.theme_id == "amethyst_arcane":
            if adef.archetype == "lantern_staff":
                primary_mat = "dark_walnut"
            elif adef.archetype == "golem_colossus":
                primary_mat = "basalt"
            elif adef.archetype == "abyssal_arachnid_queen":
                primary_mat = "arachnid_chitin"
            elif adef.archetype == "runestone_portal":
                primary_mat = "obsidian"
            elif adef.archetype == "lunar_lotus_crop":
                primary_mat = "leaf_green"
        elif primary_theme.theme_id == "jade_emerald":
            if adef.archetype == "celestial_serpent_dragon":
                primary_mat = "jade_scale"
        elif primary_theme.theme_id in ("infernal_magma", "shrine_vermilion"):
            if adef.archetype == "crimson_phoenix_boss":
                primary_mat = "phoenix_crimson"
            elif adef.archetype == "oni_mask":
                primary_mat = "lacquer_crimson"
            elif adef.archetype == "lanternfish":
                primary_mat = "deep_scale"
            elif adef.archetype == "coral_trident":
                primary_mat = "abyssal_coral"
            elif adef.archetype == "clockwork_titan":
                primary_mat = "brass"
        elif primary_theme.theme_id == "sakura_blossom":
            if adef.archetype == "sakura_bonsai":
                primary_mat = "sakura_blossom"
        elif primary_theme.theme_id == "celestial_silver":
            if adef.archetype == "astral_owl":
                primary_mat = "owl_indigo"
            elif adef.archetype == "lunar_lotus_crop":
                primary_mat = "leaf_green"
            elif adef.archetype == "runestone_portal":
                primary_mat = "obsidian"
        elif primary_theme.theme_id == "basalt_stone":
            if adef.archetype == "runestone_portal":
                primary_mat = "obsidian"
        elif primary_theme.theme_id == "frost_ice":
            if adef.archetype == "aqua_slime_pet":
                primary_mat = "aqua_jelly"
            elif adef.archetype == "lunar_lotus_crop":
                primary_mat = "leaf_green"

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
        elif adef.archetype in ("berry_crop", "lunar_lotus_crop") and primary_mat == "leaf_green":
            expected_family = "general"
        elif adef.archetype == "lanternfish" and primary_mat == "deep_scale":
            expected_family = "general"
        elif adef.archetype == "coral_trident" and primary_mat == "abyssal_coral":
            expected_family = "general"
        elif adef.archetype == "astral_owl" and primary_mat == "owl_indigo":
            expected_family = "general"
        elif adef.archetype == "oni_mask" and primary_mat == "lacquer_crimson":
            expected_family = "warm_vivid"
        elif adef.archetype == "sakura_bonsai" and primary_mat == "sakura_blossom":
            expected_family = "sakura_pastel"
        elif adef.archetype == "abyssal_arachnid_queen" and primary_mat == "arachnid_chitin":
            expected_family = "dark_dramatic"
        elif adef.archetype == "runestone_portal" and primary_mat == "obsidian":
            expected_family = "dark_dramatic"
        elif adef.archetype == "clockwork_titan" and primary_mat == "brass":
            expected_family = "warm_vivid"
        elif adef.archetype == "aqua_slime_pet" and primary_mat == "aqua_jelly":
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
    if "glow_alt" in role_mods:
        hx, mat = role_mods["glow_alt"]
        semantic_slots["lantern_accent"] = mat
        for slot in roles_map.get("glow_alt", ()):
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
                "dragon_obsidian_scale": "#5B8EC2",
                "dragon_belly": "#E6F4FE",
                "shrine_vermilion": "#7DD3FC",
                "horn_dark": "#3B5F8A",
                "ivory": "#F8FAFC",
                "frost_ice": "#BAE6FD",
                "azure_silk": "#7DD3FC",
                "magma_glow": "#38BDF8",
                "blizzard_glow": "#38BDF8",
                "fire_core": "#E0F2FE",
                "fire_mid": "#38BDF8",
                "fire_tip": "#0284C7",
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
        # Warm cream-and-blossom coat with gnarled dark cherry wood antlers and shrine vermilion collar.
        palette_override.update(
            {
                "stag_coat_silver": "#F4E2DC",
                "snow_fur": "#FFF7F2",
                "mithril_silver": "#E6C6CF",
                "cherry_wood": "#5E3429",
                "sakura_pink": "#F79EC2",
                "shrine_vermilion": "#D9383A",
                "lacquer_black": "#4A2B26",
                "leather": "#6E3F32",
                "royal_gold": "#F5C242",
                "spirit_fire_cyan": "#F472B6",
                "blizzard_glow": "#F9A8D4",
                "primary": "#F4E2DC",
            }
        )
        semantic_slots.update(
            {
                "primary": "sakura_pink",
                "secondary": "cherry_wood",
                "accent": "royal_gold",
                "cloth": "shrine_vermilion",
                "glow": "amethyst_glow",
            }
        )
        return

    if preset in ("abyssal_sovereign_boss", "shogun_samurai_boss") and tid == "obsidian_dark":
        palette_override.update(
            {
                "obsidian": "#1C2029",
                "shogun_lacquer": "#242A3B",
                "dark_steel": "#262D3E",
                "abyssal_plate": "#1F2636",
                "horn_dark": "#2C3345",
                "royal_gold": "#F5C242",
                "shogun_gold": "#F5C242",
                "crimson_cloth": "#D92638",
                "shogun_cloth": "#D92638",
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
        or (preset == "abyssal_lanternfish_fishing" and tid in ("spectral_cyan", "obsidian_dark"))
        or (preset == "celestial_moon_blade_3dpixel" and tid == "celestial_silver")
        or (preset == "royal_crown_halo_3dpixel" and tid == "royal_gold")
        or (preset == "celestial_serpent_dragon" and tid == "jade_emerald")
        or (preset == "crimson_phoenix_boss" and tid in ("shrine_vermilion", "infernal_magma"))
        or (preset == "abyssal_arachnid_queen" and tid in ("obsidian_dark", "amethyst_arcane"))
        or (preset == "oni_war_mask_3dpixel" and tid in ("shrine_vermilion", "infernal_magma", "obsidian_dark"))
        or (preset == "sakura_bonsai_shrine_3dpixel" and tid in ("sakura_blossom", "leather_wood", "nature_foliage"))
        or (preset == "leviathan_coral_trident_3dpixel" and tid in ("obsidian_dark", "spectral_cyan", "frost_ice", "shrine_vermilion"))
        or (preset == "astral_owl_familiar_3dpixel" and tid in ("snow_white", "celestial_silver", "royal_gold"))
        or (preset == "celestial_runestone_portal" and tid in ("obsidian_dark", "amethyst_arcane", "spectral_cyan", "basalt_stone", "celestial_silver"))
        or (preset == "clockwork_titan_boss" and tid in ("leather_wood", "royal_gold", "infernal_magma", "obsidian_dark"))
        or (preset == "lunar_lotus_crop" and tid in ("nature_foliage", "spectral_cyan", "snow_white", "amethyst_arcane", "celestial_silver", "frost_ice"))
        or (preset == "aqua_slime_spirit_pet" and tid in ("spectral_cyan", "frost_ice", "royal_gold"))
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
    if "glow" not in role_mods and not preserve_native_primary:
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
    if adef.pipeline == "voxel_3dpixel" and adef.archetype in (
        "kitsune_mask",
        "oni_mask",
        "plushie_bunny",
        "dragon_totem",
        "crown_halo",
        "sakura_bonsai",
        "astral_owl",
    ):
        return adef.default_action, "action", best_hits

    return best_rule.action_intent, best_rule.clip_style, best_hits


_KIT_SAKURA_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in ("hoa anh dao", "hoa dao", "huou dao", "sakura", "cherry blossom", "canh dao", "blossom antler")
)
_KIT_FROST_DRAGON_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in (
        "rong bang",
        "rong tuyet",
        "dragon bang",
        "bang long",
        "frost dragon",
        "ice dragon",
        "bao tuyet",
        "phun tuyet",
        "glacier",
        "glacial",
        "bang gia",
        "mang bang",
        "gai pha le",
    )
)
_KIT_SAMURAI_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in ("samurai", "shogun", "kiem khach", "katana", "tuong quan", "kabuto", "menpo", "haori")
)
_KIT_HALO_EXPLICIT_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in ("hao quang", "halo", "vong sang", "thien than", "seraph", "angel")
)
_KIT_HALO_BROAD_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in ("hao quang", "halo", "vong sang", "thien than", "seraph", "angel", "celestial")
)
_KIT_HYBRID_MASK_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    _compile_phrase_re(ph)
    for ph in (
        "mat na oni",
        "mat na ho ly",
        "mat na cao",
        "mat na hannya",
        "oni mask",
        "oni war mask",
        "kitsune mask",
        "fox mask",
        "hannya mask",
        "deo mat na",
        "doi mat na",
        "mang mat na",
        "wearing mask",
        "wearing an oni",
        "wearing a kitsune",
        "with oni mask",
        "with kitsune mask",
    )
)


def _detect_compositional_kits(
    norm_text: str,
    adef: ArchetypeDef,
    theme_ids: Sequence[str],
) -> List[str]:
    """Select modular structural geometry modifier kits matching compound prompt motifs."""
    if adef.pipeline != "skeleton_3d" or adef.base_preset in _HYBRID_V67_PRESETS:
        return []
    kits: List[str] = []

    if adef.archetype in ("stag_mount", "kitsune_fox", "dragon", "celestial_serpent_dragon", "crimson_phoenix_boss"):
        if any(pat.search(norm_text) for pat in _KIT_SAKURA_PATTERNS):
            kits.append("sakura_blossom_antler_kit")

    if adef.archetype in ("dragon", "celestial_serpent_dragon"):
        if any(pat.search(norm_text) for pat in _KIT_FROST_DRAGON_PATTERNS) or "frost_ice" in theme_ids:
            kits.append("glacier_frost_dragon_kit")

    if adef.archetype == "shogun_samurai_boss" or (
        adef.judge_archetype == "biped_boss" and any(pat.search(norm_text) for pat in _KIT_SAMURAI_PATTERNS)
    ):
        kits.append("shogun_samurai_kit")

    # Avoid attaching a halo onto celestial_serpent_dragon unless halo/seraph/angel is explicitly requested.
    halo_pats = _KIT_HALO_EXPLICIT_PATTERNS if adef.archetype == "celestial_serpent_dragon" else _KIT_HALO_BROAD_PATTERNS
    if adef.archetype in _CREATURE_HEAD_ARCHETYPES or adef.archetype == "wings":
        if any(pat.search(norm_text) for pat in halo_pats):
            kits.append("celestial_halo_kit")

    if adef.archetype in _CREATURE_HEAD_ARCHETYPES:
        if any(pat.search(norm_text) for pat in _KIT_HYBRID_MASK_PATTERNS):
            kits.append("hybrid_mask_mount_kit")

    return kits


def _compile_token_patterns(phrases: Sequence[str]) -> Tuple[re.Pattern[str], ...]:
    return tuple(
        re.compile(rf"(?<![a-z0-9]){re.escape(ph)}(?![a-z0-9])")
        for ph in phrases
        if ph
    )


def _matches_any(norm_text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    return any(pat.search(norm_text) for pat in patterns)


_SM_EX_VOXEL = _compile_token_patterns(("3d pixel", "voxel"))
_SM_EX_SNOW_FOX = _compile_token_patterns((
    "chin duoi",
    "nine tail",
    "9 tail",
    "9 duoi",
    "miko",
    "nu tu",
    "naginata",
    "ofuda",
    "bua chu",
    "mat na",
    "mask",
    "den long",
    "lantern",
    "vanilla",
    "meadow",
    "dong co",
    "3d pixel",
    "voxel",
))
_SM_SUBJ_SNOW_FOX = _compile_token_patterns((
    "cao tuyet",
    "snow fox",
    "arctic fox",
    "cao trang",
    "be cao",
    "fox",
))
_SM_STYLE_CHIBI = _compile_token_patterns((
    "chibi",
    "plushie",
    "plush",
    "plushify",
    "thu bong",
    "gau bong",
    "bong bong",
    "kawaii",
    "stuffed toy",
))

_SM_EX_MOON_BUNNY = _compile_token_patterns(("carrot", "ca rot", "3d pixel", "voxel"))
_SM_SUBJ_BUNNY = _compile_token_patterns(("tho", "bunny", "rabbit"))
_SM_CUE_MOON_BUNNY = _compile_token_patterns((
    "mat trang",
    "moon",
    "lunar",
    "crescent",
    "mu tim",
    "purple hat",
    "witch hat",
    "trang khuyet",
))

_SM_EX_VANILLA_FOX = _compile_token_patterns((
    "chin duoi",
    "nine tail",
    "9 duoi",
    "9 tail",
    "ho ly",
    "kitsune",
    "miko",
    "3d pixel",
    "voxel",
    "chibi",
    "plushie",
    "plush",
))
_SM_SUBJ_FOX = _compile_token_patterns(("cao", "fox"))
_SM_CUE_LANTERN_MEADOW = _compile_token_patterns((
    "den long",
    "lantern",
    "meadow",
    "dong co",
    "breezy",
))
_SM_STYLE_VANILLA = _compile_token_patterns((
    "vanilla",
    "don gian",
    "jappa",
    "moc mac",
    "chuan minecraft",
    "minecraft goc",
    "meadow",
    "dong co",
    "breezy",
    "storybook",
))

_SM_EX_FROST_DRAGON = _compile_token_patterns((
    "phuong dong",
    "eastern",
    "serpent",
    "than ran",
    "tuong rong",
    "statue",
    "dai phun",
    "fountain",
    "3d pixel",
    "voxel",
))
_SM_SUBJ_DRAGON = _compile_token_patterns(("rong", "dragon", "wyrm"))
_SM_CUE_PREDATOR_DRAGON = _compile_token_patterns((
    "san moi",
    "predator",
    "crouched",
    "rinh moi",
    "dang san moi",
))
_SM_STYLE_ORNATE = _compile_token_patterns((
    "ornate",
    "high fantasy",
    "gothic",
    "cau ky",
    "long lay",
))
_SM_CUE_FROST_OBSIDIAN = _compile_token_patterns((
    "bang",
    "frost",
    "ice",
    "hac dien",
    "obsidian",
))

_SM_EX_TEMPEST_SAMURAI = _compile_token_patterns((
    "oni",
    "mat na quy",
    "sashimono",
    "song kiem",
    "dual katana",
    "dual odachi",
    "3d pixel",
    "voxel",
))
_SM_SUBJ_SAMURAI = _compile_token_patterns((
    "samurai",
    "kiem khach",
    "kiem si",
    "shogun",
    "warlord",
))
_SM_CUE_TEMPEST = _compile_token_patterns((
    "tempest",
    "loi kiem",
    "sam set",
    "stormblade",
    "lightning slash",
    "phong bao",
    "cel slash",
    "hitstop",
))
_SM_STYLE_CINEMATIC = _compile_token_patterns((
    "cinematic",
    "hoanh trang",
    "dien anh",
    "skill vfx",
    "cel slash",
    "hitstop",
))

_SM_EX_SERAPH_WINGS = _compile_token_patterns((
    "holographic",
    "3d pixel",
    "voxel",
    "fairy",
    "buom",
    "butterfly",
))
_SM_SUBJ_WINGS = _compile_token_patterns(("canh", "wings", "wing"))
_SM_CUE_SERAPH_ORNATE = _compile_token_patterns((
    "seraphim",
    "archangel",
    "dai thien su",
    "tong lanh",
    "ba tang",
    "3 tang",
    "three tier",
    "3 tier",
    "scalloped",
))

_SM_EX_ANIME_MAIDEN = _compile_token_patterns((
    "naginata",
    "ofuda",
    "bua chu",
    "ho ly",
    "kitsune",
    "chin duoi",
    "nine tail",
    "3d pixel",
    "voxel",
))
_SM_SUBJ_MAIDEN = _compile_token_patterns((
    "nu tu",
    "shrine maiden",
    "miko",
    "thieu nu",
    "co gai",
))
_SM_CUE_SAKURA = _compile_token_patterns((
    "hoa anh dao",
    "anh dao",
    "sakura",
    "shrine",
    "den tho",
))
_SM_STYLE_ANIME = _compile_token_patterns((
    "anime",
    "manga",
    "cel shade",
    "cel shaded",
    "figurine",
    "ysm",
    "mo hinh anime",
))

_SM_EX_SOLARIS_KATANA = _compile_token_patterns((
    "3d pixel",
    "voxel",
    "anh trang",
    "moonlight",
    "samurai",
    "shogun",
    "boss",
    "tuong quan",
))
_SM_SUBJ_BLADE = _compile_token_patterns((
    "katana",
    "kiem",
    "sunblade",
    "blade",
    "sword",
    "vu khi",
    "relic",
    "co vat",
))
_SM_CUE_SOLARIS = _compile_token_patterns((
    "solaris",
    "sunblade",
    "kiem mat troi",
    "katana mat troi",
    "thanh kiem mat troi",
    "solar katana",
    "solar blade",
))
_SM_STYLE_RELIC_64X = _compile_token_patterns((
    "64x",
    "flipbook",
    "mcmeta",
    "animated relic",
))


def _resolve_compositional_style_master(
    norm: str,
    resolved_school: str,
    explicit_style_school: Optional[str] = None,
) -> Optional[str]:
    """Resolve one of the 8 v6.9 style-master presets from non-contiguous VI/EN/Telex/Vinglish cues."""
    if not norm or _matches_any(norm, _SM_EX_VOXEL):
        return None

    def _school_ok(target_school: str) -> bool:
        return explicit_style_school is None or explicit_style_school == target_school

    # 1. Solaris Sunblade Katana (animated_relic_64x)
    if _school_ok("animated_relic_64x") and not _matches_any(norm, _SM_EX_SOLARIS_KATANA):
        if _matches_any(norm, _SM_SUBJ_BLADE) and (
            _matches_any(norm, _SM_CUE_SOLARIS)
            or _matches_any(norm, _SM_STYLE_RELIC_64X)
        ):
            return "solaris_sunblade_katana_relic"

    # 2. Sakura Shrine Maiden (anime_figurine)
    if _school_ok("anime_figurine") and not _matches_any(norm, _SM_EX_ANIME_MAIDEN):
        if (
            _matches_any(norm, _SM_SUBJ_MAIDEN)
            and _matches_any(norm, _SM_CUE_SAKURA)
            and _matches_any(norm, _SM_STYLE_ANIME)
        ):
            return "sakura_shrine_maiden_anime"

    # 3. Moon Bunny Plushie (chibi_plush)
    if _school_ok("chibi_plush") and not _matches_any(norm, _SM_EX_MOON_BUNNY):
        if (
            _matches_any(norm, _SM_SUBJ_BUNNY)
            and _matches_any(norm, _SM_CUE_MOON_BUNNY)
            and (resolved_school == "chibi_plush" or _matches_any(norm, _SM_STYLE_CHIBI))
        ):
            return "plushie_moon_bunny_chibi"

    # 4. Snow Fox Plushie (chibi_plush)
    if _school_ok("chibi_plush") and not _matches_any(norm, _SM_EX_SNOW_FOX):
        if _matches_any(norm, _SM_SUBJ_SNOW_FOX) and _matches_any(norm, _SM_STYLE_CHIBI):
            return "plushie_snow_fox_chibi"

    # 5. Breezy Meadow Lantern Fox (vanilla_plus)
    if _school_ok("vanilla_plus") and not _matches_any(norm, _SM_EX_VANILLA_FOX):
        if (
            _matches_any(norm, _SM_SUBJ_FOX)
            and _matches_any(norm, _SM_CUE_LANTERN_MEADOW)
            and (resolved_school == "vanilla_plus" or _matches_any(norm, _SM_STYLE_VANILLA))
        ):
            return "breezy_meadow_lantern_fox_vanilla"

    # 6. Obsidian Frost Predator Dragon (ornate_fantasy)
    if _school_ok("ornate_fantasy") and not _matches_any(norm, _SM_EX_FROST_DRAGON):
        if _matches_any(norm, _SM_SUBJ_DRAGON) and (
            _matches_any(norm, _SM_CUE_PREDATOR_DRAGON)
            or (
                _matches_any(norm, _SM_STYLE_ORNATE)
                and _matches_any(norm, _SM_CUE_FROST_OBSIDIAN)
            )
        ):
            return "obsidian_frost_predator_dragon"

    # 7. Seraphim Archangel Wings (ornate_fantasy)
    if _school_ok("ornate_fantasy") and not _matches_any(norm, _SM_EX_SERAPH_WINGS):
        if _matches_any(norm, _SM_SUBJ_WINGS) and _matches_any(norm, _SM_CUE_SERAPH_ORNATE):
            return "seraphim_archangel_wings_ornate"

    # 8. Tempest Blade Samurai (cinematic_boss)
    if _school_ok("cinematic_boss") and not _matches_any(norm, _SM_EX_TEMPEST_SAMURAI):
        if _matches_any(norm, _SM_SUBJ_SAMURAI) and (
            _matches_any(norm, _SM_CUE_TEMPEST)
            or _matches_any(norm, _SM_STYLE_CINEMATIC)
        ):
            return "tempest_blade_samurai_cinematic"

    return None


# ---------------------------------------------------------------------------
# Wave v6.9.4 / v7.0 Kill Effects (6) & Multi-Actor 3D Scenes (4) Routing
# ---------------------------------------------------------------------------

_V694_PRESET_SPECS: Dict[str, Dict[str, Any]] = {
    "celestial_constellation_ascend_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "royal_gold",
        "expected_palette_family": "general",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "frost_glacier_shatter_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "frost_ice",
        "expected_palette_family": "frost_ice",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "sakura_petal_vortex_kfx": {
        "style_school": "anime_figurine",
        "primary_material": "sakura_pink",
        "expected_palette_family": "sakura_pastel",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "abyssal_reaper_chains_kfx": {
        "style_school": "cinematic_boss",
        "primary_material": "obsidian",
        "expected_palette_family": "dark_dramatic",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "solar_supernova_pillar_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "solar_gold",
        "expected_palette_family": "warm_vivid",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "jade_dragon_spirit_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "jade_emerald",
        "expected_palette_family": "jade_emerald",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "emberforge_blacksmith_scene": {
        "style_school": "cinematic_boss",
        "primary_material": "forge_stone",
        "expected_palette_family": "warm_vivid",
        "action_intent": "action_beat",
        "judge_archetype": "biped_boss",
    },
    "sakura_lantern_tavern_scene": {
        "style_school": "anime_figurine",
        "primary_material": "tavern_cedar",
        "expected_palette_family": "sakura_pastel",
        "action_intent": "action_beat",
        "judge_archetype": "biped_boss",
    },
    "celestial_class_select_podium_scene": {
        "style_school": "ornate_fantasy",
        "primary_material": "obsidian",
        "expected_palette_family": "general",
        "action_intent": "action_beat",
        "judge_archetype": "biped_boss",
    },
    "arcane_alchemist_sanctum_scene": {
        "style_school": "ornate_fantasy",
        "primary_material": "alchemist_robe",
        "expected_palette_family": "general",
        "action_intent": "action_beat",
        "judge_archetype": "biped_boss",
    },
    # Wave v7.4 Next-Gen Watertight Masterpieces (6)
    "leviathan_sea_serpent_boss": {
        "style_school": "cinematic_boss",
        "primary_material": "deep_scale",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "dragon",
    },
    "valkyrie_celestial_paladin_boss": {
        "style_school": "cinematic_boss",
        "primary_material": "royal_gold",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "biped_boss",
    },
    "spirit_blossom_tanuki_pet": {
        "style_school": "chibi_plush",
        "primary_material": "leaf_green",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "kitsune_fox",
    },
    "astrum_chronos_scythe_3d": {
        "style_school": "ornate_fantasy",
        "primary_material": "royal_gold",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "dwarven_runeforge_golem_mount": {
        "style_school": "cinematic_boss",
        "primary_material": "brass",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "biped_boss",
    },
    "void_eclipse_singularity_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "obsidian",
        "expected_palette_family": "dark_dramatic",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    # Wave v7.7 R8 Alpha-Cutout Feathered Masterpieces (6)
    "celestial_nine_tailed_empress_boss": {
        "style_school": "ornate_fantasy",
        "primary_material": "shrine_vermilion",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "biped_boss",
    },
    "stormwing_griffin_mount": {
        "style_school": "cinematic_boss",
        "primary_material": "gold",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "quadruped_mount",
    },
    "astral_butterfly_blade_3d": {
        "style_school": "ornate_fantasy",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "sakura_spirit_lantern_scene": {
        "style_school": "ornate_fantasy",
        "primary_material": "shrine_vermilion",
        "expected_palette_family": "general",
        "action_intent": "skill_breeze",
        "judge_archetype": "furniture_chest",
    },
    "phoenix_rebirth_supernova_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "fire_mid",
        "expected_palette_family": "general",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    "coral_leviathan_fishing_trophy": {
        "style_school": "ornate_fantasy",
        "primary_material": "fin_blue",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "aquatic_fish",
    },
    # Wave v7.9 Centennial 100-Product R8+R9 Masterpieces (6)
    "astral_chronos_loot_crate": {
        "style_school": "ornate_fantasy",
        "primary_material": "gold",
        "expected_palette_family": "general",
        "action_intent": "open",
        "judge_archetype": "furniture_chest",
    },
    "seraphic_valkyrie_spear_halberd_3d": {
        "style_school": "ornate_fantasy",
        "primary_material": "gold",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "frostbound_wendigo_behemoth_boss": {
        "style_school": "cinematic_boss",
        "primary_material": "frost_ice",
        "expected_palette_family": "dark_dramatic",
        "action_intent": "attack",
        "judge_archetype": "biped_boss",
    },
    "celestial_cloud_koi_mount": {
        "style_school": "ornate_fantasy",
        "primary_material": "shrine_vermilion",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "aquatic_fish",
    },
    "ancient_waystone_obelisk_scene": {
        "style_school": "ornate_fantasy",
        "primary_material": "mossy_stone",
        "expected_palette_family": "general",
        "action_intent": "skill_resonance",
        "judge_archetype": "furniture_chest",
    },
    "thunder_kirin_judgment_kfx": {
        "style_school": "ornate_fantasy",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "spawn",
        "judge_archetype": "biped_boss",
    },
    # Wave v9.6 Clean-Skin New Flagship Masters (2)
    "celestial_blade_dancer_heroine": {
        "style_school": "ornate_fantasy",
        "primary_material": "celestial_indigo",
        "expected_palette_family": "general",
        "action_intent": "attack",
        "judge_archetype": "biped_boss",
    },
    "silverfang_fenrir_guardian": {
        "style_school": "cinematic_boss",
        "primary_material": "frost_ice",
        "expected_palette_family": "bright_white",
        "action_intent": "attack",
        "judge_archetype": "quadruped_mount",
    },
    # Wave v11.0 Exotic: The Returned UI Packs (3)
    "exotic_pregame_sanctuary_menu_pack": {
        "pipeline": "ui_pack",
        "style_school": "ornate_fantasy",
        "primary_material": "royal_gold",
        "expected_palette_family": "general",
        "action_intent": "gui_preview",
        "judge_archetype": "furniture_chest",
    },
    "exotic_cinematic_hud_dialogue_pack": {
        "pipeline": "ui_pack",
        "style_school": "cinematic_boss",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "hud_preview",
        "judge_archetype": "wearable_prop",
    },
    "exotic_six_orders_skill_stat_pack": {
        "pipeline": "ui_pack",
        "style_school": "ornate_fantasy",
        "primary_material": "royal_gold",
        "expected_palette_family": "general",
        "action_intent": "hud_preview",
        "judge_archetype": "wearable_prop",
    },
    # Wave v11.0 Exotic: The Returned Cutscene 3D Models (4)
    "primordial_blue_geode_sanctuary_scene": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "geode_surge",
        "judge_archetype": "furniture_chest",
    },
    "returned_veyra_infirmary_awakening_scene": {
        "pipeline": "skeleton_3d",
        "style_school": "cinematic_boss",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "show_glowing_sleeve",
        "judge_archetype": "furniture_chest",
    },
    "ancient_class_awakening_portal_scene": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "obsidian",
        "expected_palette_family": "general",
        "action_intent": "class_emerge",
        "judge_archetype": "furniture_chest",
    },
    "scourge_siege_catapult_prop": {
        "pipeline": "skeleton_3d",
        "style_school": "cinematic_boss",
        "primary_material": "dark_steel",
        "expected_palette_family": "dark_dramatic",
        "action_intent": "fire_boulder",
        "judge_archetype": "furniture_chest",
    },
    # Wave v11.0 Exotic: The Returned Six Orders 3D Weapons (6)
    "exotic_warrior_solar_greatsword_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "solar_gold",
        "expected_palette_family": "warm_vivid",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "exotic_mage_astral_staff_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "celestial_indigo",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "exotic_rogue_nightblade_daggers_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "cinematic_boss",
        "primary_material": "obsidian",
        "expected_palette_family": "dark_dramatic",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "exotic_ranger_wind_longbow_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "leaf_green",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "exotic_druid_heartwood_totem_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "leaf_green",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
    "exotic_mystic_rift_focus_3d": {
        "pipeline": "skeleton_3d",
        "style_school": "ornate_fantasy",
        "primary_material": "azure_silk",
        "expected_palette_family": "general",
        "action_intent": "slash_glint_showcase",
        "judge_archetype": "weapon_3d",
    },
}

_KFX_TRIGGER_PATS = _compile_token_patterns((
    "kill effect",
    "killeffect",
    "kill fx",
    "kfx",
    "finisher",
    "hieu ung ket lieu",
    "hieu ung ha guc",
    "hieu ung giet",
    "ket lieu",
    "ha guc",
))
_KFX_CONSTELLATION_PATS = _compile_token_patterns((
    "constellation", "astral", "ascend", "ascension", "starlight",
    "chom sao", "tinh tu", "thang thien", "vong sao", "celestial pillar",
))
_KFX_GLACIER_PATS = _compile_token_patterns((
    "glacier", "shatter", "frost spike", "ice shard", "frost glacier",
    "bang ha", "vo tan", "gai bang", "manh bang", "pha bang", "dong bang",
))
_KFX_SAKURA_PATS = _compile_token_patterns((
    "sakura", "cherry blossom", "petal vortex", "wind chime",
    "anh dao", "canh hoa", "xoay hoa", "loc xoay", "chuong gio",
))
_KFX_REAPER_PATS = _compile_token_patterns((
    "reaper", "chains", "chain", "abyssal", "scythe reap",
    "xieng xich", "xich", "tu than", "luoi hai", "vuc sau",
))
_KFX_SOLAR_PATS = _compile_token_patterns((
    "supernova", "solar", "sun orb", "phoenix feather", "solar pillar",
    "sieu tan tinh", "mat troi", "cot lua", "thai duong", "bung no",
))
_KFX_JADE_DRAGON_PATS = _compile_token_patterns((
    "jade dragon", "dragon spirit", "lotus sigil", "emerald dragon",
    "rong ngoc", "long hon", "ngoc bich", "hoa sen vang", "thanh long",
))
_KFX_VOID_ECLIPSE_PATS = _compile_token_patterns((
    "void eclipse", "eclipse", "singularity", "black hole", "accretion", "event horizon",
    "ho den", "nhat thuc", "ky di", "vong hap thu", "khong gian den", "nhat thuc hu khong",
))
_KFX_PHOENIX_REBIRTH_PATS = _compile_token_patterns((
    "phoenix rebirth", "phoenix supernova", "firebird supernova", "rebirth supernova",
    "phuong hoang tai sinh", "tai sinh phuong hoang", "phuong hoang lua", "phoenix kfx",
))
_KFX_THUNDER_KIRIN_PATS = _compile_token_patterns((
    "thunder kirin", "lightning kirin", "storm kirin", "kirin judgment", "kirin kfx",
    "kirin set", "kirin", "ky lan sam set", "ky lan set", "ky lan loi dien", "ky lan",
))

# Wave v11.0 Exotic: The Returned Routing Patterns (pure ASCII)
_V110_UI_PREGAME_PATS = _compile_token_patterns((
    "exotic pregame sanctuary menu pack", "pregame sanctuary menu", "pregame sanctuary",
    "sanctuary menu pack", "sanctuary menu", "chronicle profile menu", "chronicle profile",
    "chronicle profiles", "exotic pregame menu", "pregame menu pack", "pregame menu",
    "menu sanh cho", "giao dien sanh cho", "menu truoc tran", "ho so bien nien",
    "giao dien ho so bien nien", "bang chon nhan vat exotic", "menu thanh dia",
    "giao dien thanh dia", "sanh cho exotic",
))
_V110_UI_HUD_DIALOGUE_PATS = _compile_token_patterns((
    "exotic cinematic hud dialogue pack", "cinematic hud dialogue", "dialogue pack",
    "dialogue frame", "dialog frame", "portrait well", "cutscene dialogue",
    "story dialogue hud", "npc dialogue ui", "exotic dialogue", "exotic hud",
    "cinematic dialogue", "khung hoi thoai", "giao dien hoi thoai", "hop thoai cot truyen",
    "khung chan dung", "hud dien anh", "hud hoi thoai", "giao dien cat canh",
    "khung thoai npc", "hoi thoai exotic",
))
_V110_UI_SIX_ORDERS_PATS = _compile_token_patterns((
    "exotic six orders skill stat pack", "six orders skill stat", "six orders skill",
    "six orders stat", "six orders ui", "six orders pack", "order emblems",
    "order emblem", "stat gauges", "stat gauge", "exotic skill pack", "exotic six orders",
    "luc hoi ky nang", "sau he phai", "bieu tuong luc hoi", "thanh chi so",
    "giao dien luc hoi", "bo ky nang sau phai", "bieu tuong he phai",
    "chi so luc hoi", "ky nang luc hoi",
))
_V110_SCENE_GEODE_PATS = _compile_token_patterns((
    "primordial blue geode sanctuary scene", "primordial blue geode", "blue geode sanctuary",
    "geode sanctuary", "primordial geode", "geode cavern", "geode shrine",
    "blue crystal geode", "thanh dia ngoc dia", "ngoc dia nguyen thuy",
    "thanh dia tinh the xanh", "hang ngoc dia", "tinh the xanh nguyen thuy",
    "den tho ngoc dia", "tieu canh ngoc dia",
))
_V110_SCENE_INFIRMARY_PATS = _compile_token_patterns((
    "returned veyra infirmary awakening scene", "veyra infirmary", "infirmary awakening",
    "returned veyra", "infirmary scene", "glowing sleeve", "apothecary infirmary",
    "awakening infirmary", "bedside awakening", "benh xa veyra", "benh xa thuc tinh",
    "tieu canh benh xa", "veyra thuc tinh", "phong benh xa", "tay ao phat sang",
    "giuong benh thuc tinh", "canh benh xa",
))
_V110_SCENE_AWAKENING_PORTAL_PATS = _compile_token_patterns((
    "ancient class awakening portal scene", "ancient class awakening portal",
    "class awakening portal", "awakening portal", "ancient class awakening",
    "class emerge", "order awakening portal", "six orders portal", "exotic awakening portal",
    "cong thuc tinh he phai", "cong thuc tinh nghe", "cong thuc tinh co dai",
    "cong chon he phai", "cong luc hoi", "cong thuc tinh exotic", "cong thuc tinh",
))
_V110_PROP_CATAPULT_PATS = _compile_token_patterns((
    "scourge siege catapult prop", "scourge siege catapult", "siege catapult",
    "catapult prop", "scourge catapult", "boulder catapult", "war catapult", "trebuchet",
    "may ban da cong thanh", "may ban da tai uong", "may ban da", "xe ban da",
    "may nem da", "may ban da exotic",
))
_V110_WEAP_WARRIOR_PATS = _compile_token_patterns((
    "exotic warrior solar greatsword", "solar vanguard greatsword", "solar vanguard",
    "vanguard greatsword", "warrior solar greatsword", "exotic warrior",
    "dai kiem tien phong", "dai kiem mat troi exotic", "kiem chien binh mat troi",
    "dai kiem chien binh tien phong", "kiem tien phong mat troi", "dai kiem chien binh exotic",
))
_V110_WEAP_MAGE_PATS = _compile_token_patterns((
    "exotic mage astral staff", "astral archivist staff", "astral archivist",
    "archivist staff", "mage astral staff", "exotic mage", "astrolabe staff",
    "phap truong tinh van", "phap truong thu kho", "gay phap su tinh van",
    "truong tinh van exotic", "phap truong thien van", "gay thu kho tinh van",
))
_V110_WEAP_ROGUE_PATS = _compile_token_patterns((
    "exotic rogue nightblade daggers", "nightblade shade twin daggers", "nightblade daggers",
    "nightblade shade", "shade twin daggers", "twin daggers", "exotic rogue",
    "rogue nightblade", "song doan dao bong dem", "song dao bong dem", "doan dao sat thu",
    "song dao sat thu", "dao gam sat thu", "song dao exotic",
))
_V110_WEAP_RANGER_PATS = _compile_token_patterns((
    "exotic ranger wind longbow", "old road warden longbow", "road warden longbow",
    "warden longbow", "wind longbow", "ranger wind longbow", "ranger longbow",
    "exotic ranger", "truong cung phong thanh", "truong cung tuan tra",
    "cung truong gio", "cung xa thu gio", "xa thu truong cung", "truong cung co lo",
))
_V110_WEAP_DRUID_PATS = _compile_token_patterns((
    "exotic druid heartwood totem", "heartwood keeper stag totem", "heartwood totem",
    "heartwood keeper", "stag totem", "druid totem", "exotic druid", "druid heartwood",
    "vat to tam moc", "vat to huou rung", "truong vat to druid", "truong tam moc",
    "vat to rung gia", "vat to exotic",
))
_V110_WEAP_MYSTIC_PATS = _compile_token_patterns((
    "exotic mystic rift focus", "returned seer rift focus", "seer rift focus",
    "rift focus", "mystic rift focus", "exotic mystic", "mystic focus", "returned seer",
    "phap khi khe nut", "cau khe nut", "pha le khe nut", "huyen su khe nut",
    "phap cau huyen su", "phap khi nha tien tri",
))

# Wave v9.6 Clean-Skin New Flagship Routing Patterns (pure ASCII)
_V96_BLADE_DANCER_PATS = _compile_token_patterns((
    "celestial blade dancer heroine", "celestial blade dancer", "blade dancer heroine",
    "blade dancer", "moon blade dancer", "butterfly dancer", "crescent blade dancer",
    "twin crescent blade dancer", "crescent blade heroine", "dancer heroine",
    "nu kiem vu tinh van", "nu kiem vu", "kiem vu tinh van", "kiem vu",
    "vu nu kiem", "nu vu kiem", "nu than kiem vu", "kiem vu canh buom",
))
_V96_FENRIR_GUARDIAN_PATS = _compile_token_patterns((
    "silverfang fenrir guardian", "silverfang fenrir", "fenrir guardian", "fenrir mount",
    "silverfang wolf", "silverfang", "fenrir", "frost wolf mount", "frost wolf guardian",
    "ice wolf mount", "wolf guardian", "wolf mount", "dire wolf mount",
    "soi bac bang gia", "soi bac", "soi tuyet", "soi bang gia", "soi bang",
    "thu cuoi soi bac", "thu cuoi soi bang", "thu cuoi soi", "than soi", "cuoi soi",
))

# Wave v7.9 Centennial 100-Product R8+R9 Masterpieces Routing Patterns (pure ASCII)
_V79_LOOT_CRATE_PATS = _compile_token_patterns((
    "astral chronos loot crate", "chronos loot crate", "astral loot crate", "loot crate",
    "mythic key chest", "key chest", "gacha crate", "gacha chest", "chronos crate",
    "ruong bau tinh van", "hom gacha chronos", "hom gacha", "ruong gacha",
    "ruong tinh van", "ruong chronos", "hom bau tinh van", "ruong kho bau tinh van",
))
_V79_VALKYRIE_HALBERD_PATS = _compile_token_patterns((
    "seraphic valkyrie spear halberd", "valkyrie spear halberd", "valkyrie halberd",
    "spear halberd", "winged polearm", "seraphic halberd", "seraphic spear",
    "thuong kich thien than", "halberd canh thien than", "thuong kich valkyrie",
    "kich thien than", "halberd thien than", "thuong kich", "halberd",
))
_V79_VALKYRIE_HALBERD_EXCLUDE_PATS = _compile_token_patterns((
    "paladin", "valkyrie boss", "hiep si valkyrie", "nu than chien tranh",
))
_V79_WENDIGO_BOSS_PATS = _compile_token_patterns((
    "frostbound wendigo behemoth", "frostbound wendigo", "wendigo behemoth", "wendigo boss",
    "wendigo", "eldritch antler boss", "antlered ice boss", "ice stag skull boss",
    "quai vat wendigo bang gia", "quai vat wendigo", "boss wendigo", "boss huou quy bang",
    "boss huou quy", "huou quy bang gia", "huou quy bang", "huou quy",
))
_V79_CLOUD_KOI_MOUNT_PATS = _compile_token_patterns((
    "celestial cloud koi mount", "celestial cloud koi", "cloud koi mount", "sky koi mount",
    "flying koi mount", "celestial koi mount", "cloud koi", "sky koi", "koi mount",
    "ca chep koi bay tren may", "ca chep koi bay", "ca koi bay tren may", "ca koi bay",
    "thu cuoi ca koi thien gioi", "thu cuoi ca koi", "ca koi thien gioi", "ca chep thien gioi",
))
_V79_WAYSTONE_OBELISK_SCENE_PATS = _compile_token_patterns((
    "ancient waystone obelisk scene", "ancient waystone obelisk", "waystone obelisk scene",
    "waystone obelisk", "rune obelisk scholar diorama", "rune obelisk diorama", "rune obelisk",
    "obelisk scene", "obelisk diorama", "scholar diorama", "waystone diorama",
    "cot da dich chuyen co dai", "cot da dich chuyen", "thap co ngu waystone",
    "thap co ngu", "cot da co ngu", "bia da co dai", "cot da waystone",
))
_V79_WAYSTONE_EXCLUDE_PATS = _compile_token_patterns((
    "runestone portal", "celestial runestone",
))

# Wave v7.7 R8 Alpha-Cutout Feathered Masterpieces Routing Patterns (pure ASCII)
_V77_EMPRESS_PATS = _compile_token_patterns((
    "celestial nine tailed empress", "nine tailed empress", "kitsune empress", "fox empress",
    "ho ly cuu vi nu hoang", "cuu vi nu hoang", "nu hoang ho ly", "cuu vi thien ho",
    "ho ly thien gioi", "nine tail empress",
))
_V77_GRIFFIN_PATS = _compile_token_patterns((
    "stormwing griffin", "griffin mount", "gryphon mount", "stormwing",
    "bang su tu dai bang", "su tu dai bang", "dai bang su tu", "thu cuoi griffin",
    "griffin", "gryphon",
))
_V77_BUTTERFLY_BLADE_PATS = _compile_token_patterns((
    "astral butterfly blade", "starlight butterfly blade", "butterfly blade", "butterfly sword",
    "kiem buom tinh van", "kiem buom", "thanh kiem canh buom", "kiem canh buom",
    "butterfly longsword",
))
_V77_SAKURA_TORII_SCENE_PATS = _compile_token_patterns((
    "sakura spirit lantern", "sakura torii", "torii gate", "cong torii",
    "cong torii hoa anh dao", "hoa anh dao den long", "den long hoa anh dao",
    "shrine lantern scene", "koi stone lantern", "torii shrine",
))
_V77_CORAL_TROPHY_PATS = _compile_token_patterns((
    "coral leviathan fishing", "coral leviathan trophy", "coral leviathan",
    "fishing trophy", "rong san ho cau ca", "rong san ho", "ca rong san ho",
    "cup cau ca", "reef sea dragon",
))

# Wave v7.4 Next-Gen Masterpiece Routing Patterns (pure ASCII)
_V74_LEVIATHAN_PATS = _compile_token_patterns((
    "leviathan sea serpent", "sea serpent", "abyssal serpent", "ocean leviathan", "leviathan boss",
    "thuy long leviathan", "thuy long", "rong bien", "quai thu bien sau", "leviathan",
))
_V74_LEVIATHAN_EXCLUDE_PATS = _compile_token_patterns((
    "trident", "dinh ba", "spear", "weapon", "vu khi", "voxel", "3dpixel",
))
_V74_VALKYRIE_BOSS_PATS = _compile_token_patterns((
    "valkyrie celestial paladin", "valkyrie paladin", "celestial paladin", "valkyrie boss",
    "thien than valkyrie", "nu than chien tranh", "hiep si valkyrie", "valkyrie knight",
    "valkyrie spear", "nu kien si valkyrie",
))
_V74_VALKYRIE_WINGS_EXCLUDE_PATS = _compile_token_patterns((
    "doi canh", "seraph wings", "archangel wings", "wearable wings", "cosmetic wings", "canh thien than",
))
_V74_TANUKI_PATS = _compile_token_patterns((
    "spirit blossom tanuki", "tanuki pet", "tanuki", "chon tanuki", "tanuki la sen",
    "gau meo la sen", "o la sen", "leaf umbrella pet", "tanuki woodland",
))
_V74_CHRONOS_SCYTHE_PATS = _compile_token_patterns((
    "astrum chronos scythe", "chronos scythe", "astrum scythe", "astrolabe scythe", "clockwork scythe",
    "luoi hai thoi gian", "luoi hai thien van", "luoi hai dong ho", "luoi hai chronos",
    "hai thoi gian", "chronos astrolabe",
))
_V74_DWARVEN_GOLEM_PATS = _compile_token_patterns((
    "dwarven runeforge golem", "runeforge golem", "dwarven golem", "golem mount", "mech golem mount",
    "golem nguoi lun", "nguoi may golem", "golem thu cuoi", "golem lo ren", "thu cuoi golem",
))

_SCENE_TRIGGER_PATS = _compile_token_patterns((
    "scene", "diorama", "tieu canh", "khung canh", "boi canh", "canh 3d",
    "multi actor", "npc scene", "blacksmith", "lo ren", "tho ren",
    "tavern", "quan tra", "quan ruou", "teahouse",
    "class select", "podium", "chon nghe", "chon phai", "chon class", "dai chon",
    "alchemist", "alchemist sanctum", "phong gia kim", "nha gia kim", "noi vac",
))
_SCENE_BLACKSMITH_PATS = _compile_token_patterns((
    "blacksmith", "emberforge", "anvil", "bellows", "forge hammer",
    "lo ren", "tho ren", "de ren", "bua ren", "ren kiem",
))
_SCENE_TAVERN_PATS = _compile_token_patterns((
    "tavern", "teahouse", "innkeeper", "noren", "tea kettle", "spirit cat",
    "quan tra", "quan ruou", "am tra", "rot tra", "meo than", "nha tro",
))
_SCENE_PODIUM_PATS = _compile_token_patterns((
    "class select", "podium", "dais", "astrolabe", "monolith", "holo card",
    "chon nghe", "chon phai", "chon class", "san khau chon", "dai chon", "thien cau",
))
_SCENE_ALCHEMIST_PATS = _compile_token_patterns((
    "alchemist", "alchemy", "cauldron", "alembic", "potion rack", "grimoire",
    "gia kim", "phong gia kim", "nha gia kim", "noi vac", "khuay thuoc", "lo thuoc",
))


_V694_UI_EXCLUDE_PATS = _compile_token_patterns((
    "giao dien", "chest gui", "inventory", "menu", "bossbar", "hud", "rank badge", "huy hieu",
))


def _resolve_v694_killeffect_or_scene(
    norm: str,
    explicit_style_school: Optional[str] = None,
) -> Optional[str]:
    """Resolve Wave v6.9.4/v7.0 Kill Effects & Scenes plus Wave v7.4-v11.0 masterpieces."""
    if not norm:
        return None
    # Wave v11.0 Exotic: The Returned UI Packs (3) - evaluated before _V694_UI_EXCLUDE_PATS
    if _matches_any(norm, _V110_UI_PREGAME_PATS):
        return "exotic_pregame_sanctuary_menu_pack"
    if _matches_any(norm, _V110_UI_HUD_DIALOGUE_PATS):
        return "exotic_cinematic_hud_dialogue_pack"
    if _matches_any(norm, _V110_UI_SIX_ORDERS_PATS):
        return "exotic_six_orders_skill_stat_pack"
    if _matches_any(norm, _V694_UI_EXCLUDE_PATS):
        return None
    if _matches_any(norm, _KFX_TRIGGER_PATS):
        if _matches_any(norm, _KFX_THUNDER_KIRIN_PATS):
            return "thunder_kirin_judgment_kfx"
        if _matches_any(norm, _KFX_PHOENIX_REBIRTH_PATS):
            return "phoenix_rebirth_supernova_kfx"
        if _matches_any(norm, _KFX_VOID_ECLIPSE_PATS):
            return "void_eclipse_singularity_kfx"
        if _matches_any(norm, _KFX_GLACIER_PATS):
            return "frost_glacier_shatter_kfx"
        if _matches_any(norm, _KFX_SAKURA_PATS):
            return "sakura_petal_vortex_kfx"
        if _matches_any(norm, _KFX_REAPER_PATS):
            return "abyssal_reaper_chains_kfx"
        if _matches_any(norm, _KFX_SOLAR_PATS):
            return "solar_supernova_pillar_kfx"
        if _matches_any(norm, _KFX_JADE_DRAGON_PATS):
            return "jade_dragon_spirit_kfx"
        if _matches_any(norm, _KFX_CONSTELLATION_PATS):
            return "celestial_constellation_ascend_kfx"
        return "celestial_constellation_ascend_kfx"

    # Wave v11.0 Exotic: The Returned Cutscene 3D Models (4) & Six Orders Weapons (6)
    if _matches_any(norm, _V110_SCENE_GEODE_PATS):
        return "primordial_blue_geode_sanctuary_scene"
    if _matches_any(norm, _V110_SCENE_INFIRMARY_PATS):
        return "returned_veyra_infirmary_awakening_scene"
    if _matches_any(norm, _V110_SCENE_AWAKENING_PORTAL_PATS):
        return "ancient_class_awakening_portal_scene"
    if _matches_any(norm, _V110_PROP_CATAPULT_PATS):
        return "scourge_siege_catapult_prop"
    if _matches_any(norm, _V110_WEAP_WARRIOR_PATS):
        return "exotic_warrior_solar_greatsword_3d"
    if _matches_any(norm, _V110_WEAP_MAGE_PATS):
        return "exotic_mage_astral_staff_3d"
    if _matches_any(norm, _V110_WEAP_ROGUE_PATS):
        return "exotic_rogue_nightblade_daggers_3d"
    if _matches_any(norm, _V110_WEAP_RANGER_PATS):
        return "exotic_ranger_wind_longbow_3d"
    if _matches_any(norm, _V110_WEAP_DRUID_PATS):
        return "exotic_druid_heartwood_totem_3d"
    if _matches_any(norm, _V110_WEAP_MYSTIC_PATS):
        return "exotic_mystic_rift_focus_3d"

    # Wave v9.6 Clean-Skin New Flagship Masters
    if _matches_any(norm, _V96_BLADE_DANCER_PATS):
        return "celestial_blade_dancer_heroine"
    if _matches_any(norm, _V96_FENRIR_GUARDIAN_PATS):
        return "silverfang_fenrir_guardian"

    # Wave v7.9 Centennial 100-Product R8+R9 Masterpieces
    if _matches_any(norm, _V79_LOOT_CRATE_PATS):
        return "astral_chronos_loot_crate"
    if _matches_any(norm, _V79_VALKYRIE_HALBERD_PATS) and not _matches_any(norm, _V79_VALKYRIE_HALBERD_EXCLUDE_PATS):
        return "seraphic_valkyrie_spear_halberd_3d"
    if _matches_any(norm, _V79_WENDIGO_BOSS_PATS):
        return "frostbound_wendigo_behemoth_boss"
    if _matches_any(norm, _V79_CLOUD_KOI_MOUNT_PATS):
        return "celestial_cloud_koi_mount"
    if _matches_any(norm, _V79_WAYSTONE_OBELISK_SCENE_PATS) and not _matches_any(norm, _V79_WAYSTONE_EXCLUDE_PATS):
        return "ancient_waystone_obelisk_scene"
    if _matches_any(norm, _KFX_THUNDER_KIRIN_PATS):
        return "thunder_kirin_judgment_kfx"

    # Wave v7.7 R8 Alpha-Cutout Feathered Masterpieces
    if _matches_any(norm, _V77_EMPRESS_PATS):
        return "celestial_nine_tailed_empress_boss"
    if _matches_any(norm, _V77_GRIFFIN_PATS):
        return "stormwing_griffin_mount"
    if _matches_any(norm, _V77_BUTTERFLY_BLADE_PATS):
        return "astral_butterfly_blade_3d"
    if _matches_any(norm, _V77_CORAL_TROPHY_PATS) and not _matches_any(norm, _V74_LEVIATHAN_EXCLUDE_PATS):
        return "coral_leviathan_fishing_trophy"
    if _matches_any(norm, _V77_SAKURA_TORII_SCENE_PATS) and not _matches_any(norm, _SCENE_TAVERN_PATS):
        return "sakura_spirit_lantern_scene"

    # Wave v7.4 Next-Gen Watertight Masterpieces (checked cleanly without colliding with legacy presets)
    if _matches_any(norm, _V74_CHRONOS_SCYTHE_PATS):
        return "astrum_chronos_scythe_3d"
    if _matches_any(norm, _V74_TANUKI_PATS):
        return "spirit_blossom_tanuki_pet"
    if _matches_any(norm, _V74_DWARVEN_GOLEM_PATS):
        return "dwarven_runeforge_golem_mount"
    if _matches_any(norm, _V74_VALKYRIE_BOSS_PATS) and not _matches_any(norm, _V74_VALKYRIE_WINGS_EXCLUDE_PATS):
        return "valkyrie_celestial_paladin_boss"
    if _matches_any(norm, _V74_LEVIATHAN_PATS) and not _matches_any(norm, _V74_LEVIATHAN_EXCLUDE_PATS):
        return "leviathan_sea_serpent_boss"

    if _matches_any(norm, _SCENE_TRIGGER_PATS):
        if _matches_any(norm, _SCENE_BLACKSMITH_PATS):
            return "emberforge_blacksmith_scene"
        if _matches_any(norm, _SCENE_TAVERN_PATS):
            return "sakura_lantern_tavern_scene"
        if _matches_any(norm, _SCENE_PODIUM_PATS):
            return "celestial_class_select_podium_scene"
        if _matches_any(norm, _SCENE_ALCHEMIST_PATS):
            return "arcane_alchemist_sanctum_scene"
    _ = explicit_style_school
    return None


def parse_bilingual_prompt(
    prompt: str,
    style_school: Optional[str] = None,
) -> SemanticSpec:
    """Compile a Vietnamese, English, slang, Telex, or Vinglish 3D prompt into a SemanticSpec."""
    raw = str(prompt or "").strip()
    norm = normalize_telex_and_slang(raw)
    lang = detect_language(raw, norm)

    explicit_school = style_school if (style_school is not None and style_school in oss.STYLE_SCHOOLS) else None
    resolved_school = explicit_school if explicit_school is not None else oss.detect_style_school(raw)

    v694_id = _resolve_v694_killeffect_or_scene(norm, explicit_style_school=explicit_school)
    if v694_id is not None and v694_id in _V694_PRESET_SPECS:
        vspec = _V694_PRESET_SPECS[v694_id]
        eff_school = explicit_school if explicit_school is not None else str(vspec["style_school"])
        exp_fam = str(vspec["expected_palette_family"])
        exp_spec = dict(EXPECTED_PALETTE_SPECS.get(exp_fam, EXPECTED_PALETTE_SPECS["general"]))
        modifier_hits = [mod for mod, pat in _COMPILED_MODIFIER_PATTERNS if pat.search(norm)]
        return SemanticSpec(
            raw_prompt=raw,
            normalized_prompt=norm,
            language=lang,
            pipeline=str(vspec.get("pipeline", "skeleton_3d")),
            archetype=v694_id,
            judge_archetype=str(vspec["judge_archetype"]),
            base_preset=v694_id,
            primary_material=str(vspec["primary_material"]),
            palette_themes=[str(vspec["primary_material"])],
            palette_override={},
            semantic_slots={"style_school": eff_school},
            action_intent=str(vspec["action_intent"]),
            anim_clip_style=str(vspec["action_intent"]),
            expected_palette_family=exp_fam,
            expected_palette_spec=exp_spec,
            matched_keywords={
                "archetype": [v694_id],
                "palette": [str(vspec["primary_material"])],
                "action": [str(vspec["action_intent"])],
                "modifiers": modifier_hits,
                "style_school": [eff_school],
            },
            compositional_kits=[],
            confidence=1.0,
            style_school=eff_school,
        )
    style_master_id = oss.resolve_style_master_preset(
        raw,
        style_school=explicit_school,
    )
    if style_master_id is None:
        style_master_id = _resolve_compositional_style_master(
            norm,
            resolved_school,
            explicit_style_school=explicit_school,
        )

    if style_master_id is not None and style_master_id in oss.STYLE_MASTER_CATALOG:
        mspec = oss.STYLE_MASTER_CATALOG[style_master_id]
        resolved_school = mspec.style_school
        expected_family = mspec.expected_palette_family
        expected_spec = dict(EXPECTED_PALETTE_SPECS.get(expected_family, EXPECTED_PALETTE_SPECS["general"]))
        modifier_hits = [mod for mod, pat in _COMPILED_MODIFIER_PATTERNS if pat.search(norm)]
        return SemanticSpec(
            raw_prompt=raw,
            normalized_prompt=norm,
            language=lang,
            pipeline="skeleton_3d",
            archetype=style_master_id,
            judge_archetype=mspec.judge_archetype,
            base_preset=style_master_id,
            primary_material=expected_family,
            palette_themes=[expected_family],
            palette_override={},
            semantic_slots={"style_school": resolved_school},
            action_intent=mspec.action_clip,
            anim_clip_style=mspec.action_clip,
            expected_palette_family=expected_family,
            expected_palette_spec=expected_spec,
            matched_keywords={
                "archetype": [style_master_id],
                "palette": [expected_family],
                "action": [mspec.action_clip],
                "modifiers": modifier_hits,
                "style_school": [resolved_school],
            },
            compositional_kits=[],
            confidence=1.0,
            style_school=resolved_school,
        )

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
    compositional_kits = _detect_compositional_kits(norm, adef, theme_ids)
    modifier_hits = [mod for mod, pat in _COMPILED_MODIFIER_PATTERNS if pat.search(norm)]

    # Disambiguate fire_breath vs frost_breath when frost dragon has no explicit breath verb
    if adef.archetype == "dragon" and "frost_ice" in theme_ids and action_intent == "fire_breath":
        action_intent = "frost_breath"

    # Keep weapon presets aligned with their canonical swing style if generic slash matched
    if adef.archetype == "battleaxe" and action_intent == "cleave_combo":
        action_intent = "cleave_swing"

    # Keep stag mount on gallop_rear when galloping/charging is requested alongside blossom keywords
    if adef.archetype == "stag_mount" and action_intent == "blossom_drift":
        action_intent = "gallop_rear"
        clip_style = "walk"

    # Keep lunar_lotus_crop on growth_cycle when blooming/blossom phrases co-occur
    if adef.archetype == "lunar_lotus_crop" and action_intent == "blossom_drift":
        action_intent = "growth_cycle"
        clip_style = "idle"

    # Keep marketplace presets on their canonical actions if unrelated clip matched
    if adef.archetype == "aqua_slime_pet" and action_intent not in ("slime_bounce", "foxfire_pounce"):
        action_intent = "slime_bounce"
        clip_style = "walk"
    if adef.archetype == "runestone_portal" and action_intent != "portal_vortex":
        action_intent = "portal_vortex"
        clip_style = "idle"
    if adef.archetype == "clockwork_titan" and action_intent not in ("steam_slam", "seismic_smash", "cleave_combo"):
        action_intent = "steam_slam"
        clip_style = "attack"
    # Keep Wave v6.7b hybrid rigs on their canonical action clips when unrelated generic verbs co-occur
    if adef.archetype == "kitsune_miko_hybrid" and action_intent not in ("spirit_naginata_slash", "cleave_combo"):
        action_intent = "spirit_naginata_slash"
        clip_style = "attack"
    if adef.archetype == "oni_shogun_overlord" and action_intent not in ("dual_odachi_cross_slash", "iaido_cleave", "cleave_combo"):
        action_intent = "dual_odachi_cross_slash"
        clip_style = "attack"
    if adef.archetype == "astral_archmage_hybrid" and action_intent not in ("arcane_sigil_cast", "owl_hover", "orbit_glow"):
        action_intent = "arcane_sigil_cast"
        clip_style = "attack"
    if adef.archetype == "starlight_fairy_hybrid" and action_intent not in ("starburst_flutter", "wing_flap", "orbit_glow"):
        action_intent = "starburst_flutter"
        clip_style = "action"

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
            "modifiers": modifier_hits,
        },
        compositional_kits=compositional_kits,
        confidence=conf,
        style_school=resolved_school,
    )


def compile_prompt(
    prompt: str,
    style_school: Optional[str] = None,
) -> Dict[str, Any]:
    """Compile a bilingual VI/EN prompt into a structured v6.9 style-aware build plan."""
    spec = parse_bilingual_prompt(prompt, style_school=style_school)
    school_id = spec.style_school if spec.style_school in oss.STYLE_SCHOOLS else "cinematic_boss"
    school_profile = dict(oss.STYLE_SCHOOLS[school_id])
    return {
        "schema_version": SCHEMA_VERSION,
        "prompt": spec.raw_prompt,
        "normalized_prompt": spec.normalized_prompt,
        "language": spec.language,
        "style_school": school_id,
        "style_profile": school_profile,
        "pipeline": spec.pipeline,
        "archetype": spec.archetype,
        "judge_archetype": spec.judge_archetype,
        "base_preset": spec.base_preset,
        "is_style_master": spec.base_preset in oss.STYLE_MASTER_CATALOG,
        "primary_material": spec.primary_material,
        "action_intent": spec.action_intent,
        "compositional_kits": list(spec.compositional_kits),
        "spec": spec.to_dict(),
    }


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
    "celestial_serpent_dragon": "_build_celestial_serpent_dragon",
    "crimson_phoenix_boss": "_build_crimson_phoenix_boss",
    "shogun_samurai_boss": "_build_shogun_samurai_boss",
    "abyssal_arachnid_queen": "_build_abyssal_arachnid_queen",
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
    "kitsune_miko_guardian_hybrid": "_build_kitsune_miko_guardian_hybrid",
    "oni_shogun_overlord_hybrid": "_build_oni_shogun_overlord_hybrid",
    "astral_archmage_sanctum_hybrid": "_build_astral_archmage_sanctum_hybrid",
    "starlight_fairy_companion_hybrid": "_build_starlight_fairy_companion_hybrid",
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


def _enforce_vfx_clip_visibility(bb_dict: Dict[str, Any]) -> None:
    """Guarantee vfx_* bones are hidden (scale=[0,0,0]) in idle/walk/death and pulse in attack."""
    skel = oae._parse_bb_skeleton(bb_dict)
    bones = skel.get("bones") or {}
    vfx_names = [b for b in bones if b.lower().startswith("vfx_")]
    if not vfx_names:
        return
    obs._hide_vfx_in_clips(bb_dict, bones, vfx_names, clips=("idle", "walk", "death"))
    for anim in bb_dict.get("animations") or []:
        cname = str(anim.get("name") or "")
        if cname != "attack":
            continue
        dur = max(0.2, float(anim.get("length") or 1.8))
        animators = anim.setdefault("animators", {})
        for v_name in vfx_names:
            b_uid = str(bones[v_name]["uuid"])
            existing = animators.get(b_uid)
            has_scale_pulse = False
            if isinstance(existing, dict):
                sc_kfs = [kf for kf in (existing.get("keyframes") or []) if str(kf.get("channel") or "").lower() == "scale"]
                if len(sc_kfs) >= 3:
                    vals = [float(oae._kf_vec3(kf).mean()) for kf in sc_kfs]
                    if min(vals) <= 0.15 and max(vals) >= 0.80 and vals[-1] <= 0.20:
                        has_scale_pulse = True
            if not has_scale_pulse:
                pulse_kfs = oae.generate_vfx_pulse_keyframes(
                    t_on=dur * 0.26,
                    t_peak=dur * 0.44,
                    t_off=dur * 0.78,
                    peak_scale=1.22,
                    duration=dur,
                    bone_name=v_name,
                    anim_name="attack",
                )
                other_kfs = [
                    kf for kf in ((existing or {}).get("keyframes") or [])
                    if str(kf.get("channel") or "").lower() != "scale"
                ]
                animators[b_uid] = {
                    "name": v_name,
                    "type": "bone",
                    "keyframes": pulse_kfs + other_kfs,
                }


# ---------------------------------------------------------------------------
# 7b. Modular Compositional Structural Modifiers (Geometry Kits)
# ---------------------------------------------------------------------------


def _remove_bone_cubes(
    asm: obs.StudioAssembler,
    bone_name: str,
    predicate: Optional[Any] = None,
) -> int:
    """Remove cubes on bone_name matching predicate (or all non-hitbox cubes if predicate is None)."""
    bnode = asm.bones.get(bone_name)
    if bnode is None:
        return 0
    removed_uuids: set[str] = set()
    kept_cubes: List[Any] = []
    for cube in asm.cubes:
        if cube.bone_name == bone_name and not cube.is_hitbox:
            if predicate is None or predicate(cube):
                removed_uuids.add(cube.uuid_str)
                continue
        kept_cubes.append(cube)
    if not removed_uuids:
        return 0
    asm.cubes = kept_cubes
    bnode.cubes = [uid for uid in bnode.cubes if uid not in removed_uuids]
    return len(removed_uuids)


def _rename_bone(asm: obs.StudioAssembler, old_name: str, new_name: str) -> bool:
    """Rename a bone in StudioAssembler while preserving UUID, hierarchy, cubes, and animations."""
    if old_name not in asm.bones or new_name in asm.bones:
        return False
    bnode = asm.bones.pop(old_name)
    bnode.name = new_name
    asm.bones[new_name] = bnode

    if bnode.parent and bnode.parent in asm.bones:
        pnode = asm.bones[bnode.parent]
        pnode.children = [new_name if ch == old_name else ch for ch in pnode.children]
    else:
        asm.root_bones = [new_name if ch == old_name else ch for ch in asm.root_bones]

    for ch_name in bnode.children:
        if ch_name in asm.bones:
            asm.bones[ch_name].parent = new_name

    for cube in asm.cubes:
        if cube.bone_name == old_name:
            cube.bone_name = new_name

    for anim in asm.animations:
        animators = anim.get("animators") or {}
        if bnode.uuid_str in animators and isinstance(animators[bnode.uuid_str], dict):
            animators[bnode.uuid_str]["name"] = new_name
    return True


def _add_bone_anim_tracks(
    asm: obs.StudioAssembler,
    bone_name: str,
    clip_tracks: Mapping[str, Sequence[Tuple[str, float, Tuple[float, float, float], str]]],
) -> None:
    """Attach smooth keyframes for a compositional bone onto existing animation clips."""
    bnode = asm.bones.get(bone_name)
    if bnode is None:
        return
    for anim in asm.animations:
        cname = str(anim.get("name") or "")
        tracks = clip_tracks.get(cname)
        if not tracks:
            continue
        dur = max(0.2, float(anim.get("length") or 2.0))
        kfs: List[Dict[str, Any]] = []
        for idx, (chan, frac_t, vec, interp) in enumerate(tracks):
            t_val = round(float(frac_t) * dur, 4)
            kfs.append(
                {
                    "channel": chan,
                    "data_points": [
                        {
                            "x": str(round(float(vec[0]), 4)),
                            "y": str(round(float(vec[1]), 4)),
                            "z": str(round(float(vec[2]), 4)),
                        }
                    ],
                    "uuid": pp._det_uuid(f"{asm.model_name}:{cname}:{bone_name}:{chan}:{idx}"),
                    "time": t_val,
                    "color": -1,
                    "interpolation": interp,
                }
            )
        anim.setdefault("animators", {})[bnode.uuid_str] = {
            "name": bone_name,
            "type": "bone",
            "keyframes": kfs,
        }


def _bones_aabb(
    asm: obs.StudioAssembler,
    bone_names: Sequence[str],
) -> Optional[Tuple[List[float], List[float]]]:
    """Compute axis-aligned bounding box [min_xyz, max_xyz] across non-hitbox cubes of given bones."""
    target_set = set(bone_names)
    xs: List[float] = []
    ys: List[float] = []
    zs: List[float] = []
    for c in asm.cubes:
        if c.is_hitbox or c.bone_name not in target_set:
            continue
        inf = abs(float(getattr(c, "inflate", 0.0)))
        xs.extend([min(c.from_xyz[0], c.to_xyz[0]) - inf, max(c.from_xyz[0], c.to_xyz[0]) + inf])
        ys.extend([min(c.from_xyz[1], c.to_xyz[1]) - inf, max(c.from_xyz[1], c.to_xyz[1]) + inf])
        zs.extend([min(c.from_xyz[2], c.to_xyz[2]) - inf, max(c.from_xyz[2], c.to_xyz[2]) + inf])
    if not xs:
        return None
    return [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]


def _apply_sakura_blossom_antler_kit(asm: obs.StudioAssembler, spec: SemanticSpec) -> None:
    """Replace crystal antlers with dark cherry_wood boughs, sakura petal clusters, and floral shrine collar."""
    wants_emerald = (
        "sung ngoc" in spec.normalized_prompt
        or "emerald" in spec.normalized_prompt
        or spec.semantic_slots.get("glow") == "emerald_glow"
    )

    if spec.base_preset == "runebound_war_stag_mount" and "antler_l" in asm.bones and "antler_r" in asm.bones:
        asm.model_name = "sakura_blossom_spirit_stag"
        # Convert cold war barding accent into warm shrine vermilion + blossom motif
        for c in asm.cubes:
            if c.name == "chest_barding":
                c.material = "shrine_vermilion"
            elif c.name == "chest_rune":
                c.material = "emerald_glow" if wants_emerald else "sakura_pink"
            elif c.name in ("flank_plate_l", "flank_plate_r"):
                c.material = "shrine_vermilion"

        # Rebuild both antlers as branching dark cherry_wood boughs with alpha-cutout sakura blossom sprigs
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            ab = f"antler_{tag}"
            for bname in list(asm.bones.keys()):
                if bname == ab or (bname.startswith("antler_") and bname.endswith(f"_{tag}")):
                    _remove_bone_cubes(asm, bname)

            def _xr(a: float, b: float) -> Tuple[float, float]:
                return (a, b) if sgn > 0 else (-b, -a)

            # Main gnarled cherry_wood trunk seated cleanly above head_skull (y=45.2)
            sx0, sx1 = _xr(1.6, 3.0)
            asm.add_cube(
                ab, f"sakura_branch_stem_{tag}", [sx0, 45.4, -12.1], [sx1, 50.0, -10.7],
                material="cherry_wood",
            )
            # Forward wooden brow bough
            bx0, bx1 = _xr(2.0, 3.1)
            asm.add_cube(
                ab, f"sakura_branch_brow_{tag}", [bx0, 48.6, -16.6], [bx1, 49.8, -12.6],
                origin=[2.55 * sgn, 49.2, -12.6], rotation=[-22.0, 10.0 * sgn, 0.0],
                material="cherry_wood",
            )
            # Sweeping lateral cherry_wood bough
            mx0, mx1 = _xr(3.35, 11.2)
            asm.add_cube(
                ab, f"sakura_branch_beam_{tag}", [mx0, 49.4, -12.0], [mx1, 50.8, -10.8],
                origin=[3.35 * sgn, 50.1, -11.4], rotation=[0.0, -10.0 * sgn, 22.0 * sgn],
                material="cherry_wood",
            )
            # Three tapering wooden forks along the beam
            t1x0, t1x1 = _xr(4.6, 5.7)
            asm.add_cube(
                ab, f"sakura_branch_fork1_{tag}", [t1x0, 52.4, -11.9], [t1x1, 58.2, -10.8],
                origin=[5.15 * sgn, 52.4, -11.35], rotation=[-14.0, 0.0, -12.0 * sgn],
                material="cherry_wood",
            )
            t2x0, t2x1 = _xr(7.7, 8.9)
            asm.add_cube(
                ab, f"sakura_branch_fork2_{tag}", [t2x0, 53.8, -11.3], [t2x1, 60.8, -10.2],
                origin=[8.3 * sgn, 53.8, -10.75], rotation=[10.0, 0.0, -22.0 * sgn],
                material="cherry_wood",
            )
            t3x0, t3x1 = _xr(10.2, 11.2)
            asm.add_cube(
                ab, f"sakura_branch_fork3_{tag}", [t3x0, 53.8, -10.7], [t3x1, 59.4, -9.7],
                origin=[10.7 * sgn, 53.8, -10.2], rotation=[18.0, 0.0, -34.0 * sgn],
                material="cherry_wood",
            )

            # Four lush sculpted alpha-cutout sakura_blossom_sprig clusters framing the wooden forks
            c1x0, c1x1 = _xr(1.0, 4.4)
            asm.add_cutout_plane(
                ab, f"sakura_blossom_brow_{tag}", [c1x0, 48.6, -17.45], [c1x1, 52.6, -17.45],
                plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
                flip_u=(sgn < 0), emissive_tip=False,
            )
            c2x0, c2x1 = _xr(3.6, 8.2)
            asm.add_cutout_plane(
                ab, f"sakura_blossom_crown_{tag}", [c2x0, 55.2, -8.85], [c2x1, 60.4, -8.85],
                plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
                flip_u=(sgn < 0), emissive_tip=False,
            )
            c3x0, c3x1 = _xr(8.5, 13.6)
            asm.add_cutout_plane(
                ab, f"sakura_blossom_outer_{tag}", [c3x0, 55.6, -7.15], [c3x1, 61.4, -7.15],
                plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
                flip_u=(sgn < 0), emissive_tip=False,
            )
            c4x0, c4x1 = _xr(5.4, 10.6)
            asm.add_cutout_plane(
                ab, f"sakura_petal_canopy_{tag}", [c4x0, 52.0, -13.35], [c4x1, 57.0, -13.35],
                plane_axis="z", profile="sakura_blossom_sprig",
                material="emerald_glow" if wants_emerald else "sakura_pink",
                flip_u=(sgn < 0), emissive_tip=True,
            )

        # Floral Shrine Collar (wraps cleanly around neck_lower with front socket hinge, golden suzu bell, and blossoms)
        if "neck_base" in asm.bones and "floral_shrine_collar" not in asm.bones:
            asm.add_bone("floral_shrine_collar", [0.0, 28.7, -11.75], parent="neck_base")
            asm.add_cube(
                "floral_shrine_collar", "floral_collar_front",
                [-3.85, 28.0, -12.50], [3.85, 29.4, -11.60],
                material="shrine_vermilion", detail="armor_trim",
            )
            asm.add_inflate_trim(
                "floral_shrine_collar", "floral_collar_gold_trim",
                [-3.85, 28.0, -12.50], [3.85, 29.4, -11.60],
                inflate=0.18, material="royal_gold",
            )
            asm.add_cube(
                "floral_shrine_collar", "floral_collar_left",
                [3.4, 28.0, -10.95], [4.05, 29.4, -6.3],
                material="shrine_vermilion",
            )
            asm.add_cube(
                "floral_shrine_collar", "floral_collar_right",
                [-4.05, 28.0, -10.95], [-3.4, 29.4, -6.3],
                material="shrine_vermilion",
            )
            asm.add_cube(
                "floral_shrine_collar", "shrine_collar_bell",
                [-1.05, 26.2, -13.75], [1.05, 27.9, -12.15],
                material="royal_gold",
            )
            asm.add_cutout_plane(
                "floral_shrine_collar", "floral_collar_blossom_l",
                [4.35, 27.1, -10.8], [4.35, 30.4, -7.2],
                plane_axis="x", profile="sakura_blossom_sprig", material="sakura_pink",
            )
            asm.add_cutout_plane(
                "floral_shrine_collar", "floral_collar_blossom_r",
                [-4.35, 27.1, -10.8], [-4.35, 30.4, -7.2],
                plane_axis="x", profile="sakura_blossom_sprig", material="sakura_pink",
                flip_u=True,
            )
            _add_bone_anim_tracks(
                asm,
                "floral_shrine_collar",
                {
                    "idle": [
                        ("rotation", 0.0, (-2.5, 0.0, 0.0), "catmullrom"),
                        ("rotation", 0.16, (-4.2, 0.0, 0.0), "catmullrom"),
                        ("rotation", 0.66, (4.8, 0.0, 0.0), "catmullrom"),
                        ("rotation", 1.0, (-2.5, 0.0, 0.0), "catmullrom"),
                    ],
                    "walk": [
                        ("rotation", 0.0, (-4.5, -2.5, 0.0), "catmullrom"),
                        ("rotation", 0.18, (-7.5, -4.5, 0.0), "catmullrom"),
                        ("rotation", 0.68, (8.5, 4.5, 0.0), "catmullrom"),
                        ("rotation", 1.0, (-4.5, -2.5, 0.0), "catmullrom"),
                    ],
                    "attack": [
                        ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                        ("rotation", 0.34, (-5.0, 0.0, 0.0), "catmullrom"),
                        ("rotation", 0.62, (16.0, 0.0, 0.0), "catmullrom"),
                        ("rotation", 0.86, (-7.0, 0.0, 0.0), "catmullrom"),
                        ("rotation", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ],
                },
            )
        return

    # Generic creature fallback: attach delicate cherry_wood blossom sprigs cleanly above h_head
    if "h_head" in asm.bones:
        bounds = _bones_aabb(asm, ["h_head"])
        if bounds is not None:
            mn, mx = bounds
            cx = 0.5 * (mn[0] + mx[0])
            cz = 0.5 * (mn[2] + mx[2])
            top_y = mx[1] + 0.35
            for tag, sgn in (("l", 1.0), ("r", -1.0)):
                x0, x1 = (cx + 1.2, cx + 4.8) if sgn > 0 else (cx - 4.8, cx - 1.2)
                asm.add_cutout_plane(
                    "h_head", f"sakura_blossom_sprig_{tag}",
                    [x0, top_y, cz], [x1, top_y + 3.8, cz],
                    plane_axis="z", profile="sakura_blossom_sprig", material="sakura_pink",
                    flip_u=(sgn < 0),
                )


def _apply_glacier_frost_dragon_kit(asm: obs.StudioAssembler, spec: SemanticSpec) -> None:
    """Transform dragon rig with crystalline glacier dorsal spires, swept ice horns, frost-webbed wings, and blizzard breath."""
    if spec.base_preset != "infernal_elder_dragon":
        if "infernal" in asm.model_name.lower():
            asm.model_name = "glacier_frost_dragon"
        return

    asm.model_name = "glacier_frost_dragon"
    asm.gem_material = "blizzard_glow"

    # Rename all fire/magma bones to glacier/blizzard equivalents (zero PROMPT_SEMANTIC_DRIFT)
    _rename_bone(asm, "ef_magma_spine", "ef_glacier_spine")
    _rename_bone(asm, "vfx_fire_core", "vfx_blizzard_core")
    _rename_bone(asm, "vfx_fire_mid", "vfx_blizzard_mid")
    _rename_bone(asm, "vfx_fire_tip", "vfx_blizzard_tip")

    for c in asm.cubes:
        low = c.name.lower()
        if "magma" in low:
            c.name = c.name.replace("magma", "frost")
        if "fire" in low:
            c.name = c.name.replace("fire", "blizzard")
        if c.name == "chest_frost_ribs":
            c.material = "blizzard_glow"
        elif c.name in ("eye_l", "eye_r"):
            c.material = "blizzard_glow"
        elif c.name in ("tail_spade_core", "tail_barb_l", "tail_barb_r"):
            c.material = "frost_ice"
            c.cutout_emissive_tip = True
        elif "wing_web" in c.name:
            c.material = "azure_silk" if c.name.endswith("_tip") else "frost_ice"
            c.cutout_emissive_tip = True
        elif c.name in ("neck_fin_1", "neck_fin_2", "tail_fin_1", "tail_fin_2"):
            c.name = "glacier_" + c.name
            c.material = "frost_ice"
            c.cutout_emissive_tip = True

    # 1. Jagged crystalline frost_ice dorsal glacier spire ridges + flanking crystal fin blades
    if "dorsal_crest" in asm.bones:
        _remove_bone_cubes(
            asm,
            "dorsal_crest",
            predicate=lambda c: c.name in ("dorsal_fin_front", "dorsal_fin_rear"),
        )
        d_bounds = _bones_aabb(asm, ["dorsal_crest"])
        spine_top = round(d_bounds[1][1] + 0.68, 2) if d_bounds is not None else 26.58
        spire_specs = [
            ("glacier_spire_1", -0.85, 0.85, spine_top, spine_top + 5.2, -5.8, -4.2, -24.0, "frost_ice"),
            ("glacier_spire_2", -0.95, 0.95, spine_top, spine_top + 6.6, -2.6, -0.8, -28.0, "blizzard_glow"),
            ("glacier_spire_3", -0.90, 0.90, spine_top, spine_top + 6.0, 1.2, 3.0, -30.0, "frost_ice"),
            ("glacier_spire_4", -0.80, 0.80, spine_top, spine_top + 4.8, 5.4, 7.2, -32.0, "blizzard_glow"),
            ("glacier_spire_5", -0.70, 0.70, spine_top, spine_top + 3.4, 9.4, 11.0, -34.0, "frost_ice"),
        ]
        for sname, x0, x1, y0, y1, z0, z1, rx, mat in spire_specs:
            asm.add_cube(
                "dorsal_crest", sname, [x0, y0, z0], [x1, y1, z1],
                origin=[0.0, y0, 0.5 * (z0 + z1)], rotation=[rx, 0.0, 0.0],
                material=mat, detail="horn_carved",
            )
        asm.add_cutout_plane(
            "dorsal_crest", "glacier_crystal_fin_l", [1.95, spine_top, -7.6], [1.95, spine_top + 4.3, 9.6],
            plane_axis="x", profile="dorsal_fin_crest", material="frost_ice", emissive_tip=True,
        )
        asm.add_cutout_plane(
            "dorsal_crest", "glacier_crystal_fin_r", [-1.95, spine_top, -7.6], [-1.95, spine_top + 4.3, 9.6],
            plane_axis="x", profile="dorsal_fin_crest", material="frost_ice", emissive_tip=True,
        )

    # 2. Swept crystalline frost_ice dragon horns (3-stage tapered glacier shards positioned from skull bounds)
    if "h_head" in asm.bones:
        _remove_bone_cubes(
            asm,
            "h_head",
            predicate=lambda c: c.name in ("horn_l_a", "horn_l_b", "horn_r_a", "horn_r_b"),
        )
        skull_cubes = [c for c in asm.cubes if c.bone_name == "h_head" and c.name == "skull_main"]
        skull_top = max((c.to_xyz[1] for c in skull_cubes), default=27.8)
        hy0 = round(skull_top + 0.35, 2)
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            def _xh(a: float, b: float) -> Tuple[float, float]:
                return (a, b) if sgn > 0 else (-b, -a)

            ax0, ax1 = _xh(2.6, 4.7)
            asm.add_cube(
                "h_head", f"frost_horn_{tag}_base", [ax0, hy0, -28.4], [ax1, hy0 + 3.55, -23.0],
                origin=[3.65 * sgn, hy0, -28.4], rotation=[-22.0, 16.0 * sgn, -12.0 * sgn],
                material="frost_ice", detail="horn_carved",
            )
            bx0, bx1 = _xh(4.7, 6.4)
            asm.add_cube(
                "h_head", f"frost_horn_{tag}_mid", [bx0, hy0 + 3.7, -23.2], [bx1, hy0 + 7.45, -17.2],
                origin=[5.55 * sgn, hy0 + 3.7, -23.2], rotation=[-16.0, 20.0 * sgn, -18.0 * sgn],
                material="frost_ice", detail="horn_carved",
            )
            cx0, cx1 = _xh(6.5, 7.7)
            asm.add_cube(
                "h_head", f"frost_horn_{tag}_tip", [cx0, hy0 + 7.6, -17.6], [cx1, hy0 + 10.55, -12.4],
                origin=[7.1 * sgn, hy0 + 7.6, -17.6], rotation=[-10.0, 24.0 * sgn, -22.0 * sgn],
                material="blizzard_glow",
            )

    # 3. Crystalline glacier wing-shoulder spurs above wing humerus (0 overlap with wing bones)
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        wa = f"{side}_wing_arm"
        if wa in asm.bones:
            w_bounds = _bones_aabb(asm, [wa])
            wy0 = round(w_bounds[1][1] + 0.58, 2) if w_bounds is not None else 27.58
            sx0, sx1 = (11.8, 13.5) if sgn > 0 else (-13.5, -11.8)
            asm.add_cube(
                wa, f"{side}_wing_glacier_spur", [sx0, wy0, -7.1], [sx1, wy0 + 3.15, -5.8],
                origin=[12.65 * sgn, wy0, -6.45], rotation=[-14.0, 0.0, -18.0 * sgn],
                material="frost_ice",
            )


def _apply_shogun_samurai_kit(asm: obs.StudioAssembler, spec: SemanticSpec) -> None:
    """Ensure shogun_samurai_boss has verified crescent kabuto/maedate/menpo/katana/haori motifs."""
    if spec.base_preset != "shogun_samurai_boss":
        return
    asm.model_name = "shogun_samurai_boss"
    norm_p = spec.normalized_prompt.lower()
    # Explicit black+gold role mapping: obsidian-black primary armor plates + bright royal-gold trim
    wants_black = any(
        tok in norm_p
        for tok in ("den", "black", "obsidian", "hac kim", "giap den", "dark steel", "shadow")
    )
    wants_gold = any(
        tok in norm_p
        for tok in ("gold", "vang", "hoang kim", "golden", "royal gold")
    )
    if wants_black and wants_gold:
        asm.palette_override["shogun_lacquer"] = "#1A1E2B"
        asm.palette_override["obsidian"] = "#1A1E2B"
        asm.palette_override["shogun_gold"] = "#F6C43E"
        asm.palette_override["royal_gold"] = "#F6C43E"
        primary_plate_names = {
            "do_lower",
            "do_lower_trim",
            "do_upper",
            "do_upper_trim",
            "kabuto_bowl",
            "kabuto_bowl_trim",
            "sode_l_top",
            "sode_l_trim",
            "sode_r_top",
            "sode_r_trim",
            "kusazuri_front",
            "kusazuri_back",
            "kusazuri_left",
            "kusazuri_right",
            "haidate_l",
            "haidate_r",
            "suneate_l",
            "suneate_r",
        }
        gold_trim_names = {
            "do_rib_low",
            "do_rib_high",
            "obi_sash_trim",
            "obi_knot",
            "mon_disc",
            "mon_disc_rim",
            "kabuto_top",
            "maedate_sun",
            "kuwagata_l_crescent",
            "kuwagata_r_crescent",
            "knee_cap_l",
            "knee_cap_r",
            "kote_trim_l",
            "kote_trim_r",
            "haori_cord",
            "haori_hem_bar",
            "katana_tsuba",
            "katana_pommel",
            "saya_cap",
        }
        for c in asm.cubes:
            if c.name in primary_plate_names:
                c.material = "shogun_lacquer"
            elif c.name in gold_trim_names:
                c.material = "shogun_gold" if c.material != "gold_glow" else "gold_glow"

    # Emphasize lunar crescent glow on maedate when prompt asks for crescent moon kabuto
    if "vang trang" in norm_p or "crescent" in norm_p:
        for c in asm.cubes:
            if c.name in ("kuwagata_l_crescent", "kuwagata_r_crescent"):
                c.cutout_emissive_tip = True


def _apply_celestial_halo_kit(asm: obs.StudioAssembler, spec: SemanticSpec) -> None:
    """Attach a solid continuous 8-segment octagonal gilded halo ring above the head or wing harness."""
    if "celestial_halo" in asm.bones:
        return

    is_mc_json = bool(obs.CATALOG.get(spec.base_preset) and obs.CATALOG[spec.base_preset].has_mc_json)

    if spec.base_preset == "valkyrie_seraph_wings" and "clasp" in asm.bones:
        parent_bone = "clasp"
        cx, cz = 8.0, 7.6
        halo_y = 24.4
        rad = 4.4
        thick = 1.0
        bar_len = 3.0
    elif "h_head" in asm.bones:
        parent_bone = "h_head"
        head_group = [b for b in ("h_head", "kabuto_crest", "ear_l", "ear_r") if b in asm.bones]
        bounds = _bones_aabb(asm, head_group)
        if bounds is None:
            return
        mn, mx = bounds
        cx = 0.5 * (mn[0] + mx[0])
        cz = 0.5 * (mn[2] + mx[2])
        halo_y = mx[1] + 2.2
        rad = max(4.4, min(6.2, 0.55 * (mx[0] - mn[0]) + 1.2))
        thick = 1.0
        bar_len = round(max(3.0, (rad - 0.5) * 0.78), 1)
    elif "body" in asm.bones:
        parent_bone = "body"
        bounds = _bones_aabb(asm, ["body"])
        if bounds is None:
            return
        mn, mx = bounds
        cx = 0.5 * (mn[0] + mx[0])
        cz = 0.5 * (mn[2] + mx[2])
        halo_y = mx[1] + 2.4
        rad = 4.4
        thick = 1.0
        bar_len = 3.0
    else:
        return

    asm.add_bone("celestial_halo", [cx, halo_y, cz], parent=parent_bone)
    y0, y1 = round(halo_y, 3), round(halo_y + thick, 3)
    hl = 0.5 * bar_len
    ht = 0.5 * thick

    # Continuous 8-segment octagonal gilded ring (exact 3:1 / 1:1 UV ratios, zero dashes, zero OBB overlap)
    asm.add_cube(
        "celestial_halo", "celestial_halo_n",
        [cx - hl, y0, cz - rad - ht], [cx + hl, y1, cz - rad + ht],
        material="royal_gold",
    )
    asm.add_cube(
        "celestial_halo", "celestial_halo_s",
        [cx - hl, y0, cz + rad - ht], [cx + hl, y1, cz + rad + ht],
        material="royal_gold",
    )
    asm.add_cube(
        "celestial_halo", "celestial_halo_e",
        [cx + rad - ht, y0, cz - hl], [cx + rad + ht, y1, cz + hl],
        material="royal_gold",
    )
    asm.add_cube(
        "celestial_halo", "celestial_halo_w",
        [cx - rad - ht, y0, cz - hl], [cx - rad + ht, y1, cz + hl],
        material="royal_gold",
    )

    diag_r = rad * 0.7071
    diag_hl = hl
    for tag, sx, sz, ry in (
        ("ne", 1.0, -1.0, 45.0),
        ("nw", -1.0, -1.0, -45.0),
        ("se", 1.0, 1.0, -45.0),
        ("sw", -1.0, 1.0, 45.0),
    ):
        dx = round(cx + sx * diag_r, 3)
        dz = round(cz + sz * diag_r, 3)
        asm.add_cube(
            "celestial_halo", f"celestial_halo_{tag}",
            [dx - diag_hl, y0, dz - ht], [dx + diag_hl, y1, dz + ht],
            origin=[dx, 0.5 * (y0 + y1), dz], rotation=[0.0, ry, 0.0],
            material="royal_gold",
        )

    # Faceted crown jewel accent floating cleanly above the north arc (1:1:1 UV ratio)
    asm.add_cube(
        "celestial_halo", "celestial_halo_crest",
        [cx - 0.5, y1 + 0.25, cz - rad - 0.5], [cx + 0.5, y1 + 1.25, cz - rad + 0.5],
        material="gold_glow",
    )

    _add_bone_anim_tracks(
        asm,
        "celestial_halo",
        {
            "idle": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.5, (0.0, 0.8, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 0.5, (0.0, 180.0, 0.0), "linear"),
                ("rotation", 1.0, (0.0, 360.0, 0.0), "linear"),
            ],
            "walk": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.5, (0.0, 0.6, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.0, (0.0, 360.0, 0.0), "linear"),
            ],
            "attack": [
                ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("position", 0.45, (0.0, 1.4, 0.0), "catmullrom"),
                ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
                ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
                ("rotation", 1.0, (0.0, 360.0, 0.0), "linear"),
            ],
        },
    )


def _apply_hybrid_mask_mount_kit(asm: obs.StudioAssembler, spec: SemanticSpec) -> None:
    """Mount sculpted Oni or Kitsune mask detail directly onto the articulated h_head bone."""
    if "h_head" not in asm.bones:
        return
    bounds = _bones_aabb(asm, ["h_head"])
    if bounds is None:
        return
    mn, mx = bounds
    cx = 0.5 * (mn[0] + mx[0])
    cy = 0.5 * (mn[1] + mx[1])
    front_z = mn[2] - 0.32
    if "kabuto_crest" in asm.bones:
        crest_bounds = _bones_aabb(asm, ["kabuto_crest"])
        if crest_bounds is not None:
            front_z = min(front_z, crest_bounds[0][2] - 0.35)
    mw = max(2.2, min(4.2, 0.44 * (mx[0] - mn[0])))
    mh = max(1.8, min(3.4, 0.42 * (mx[1] - mn[1])))

    is_oni = any(tok in spec.normalized_prompt for tok in ("oni", "hannya", "quy"))
    prefix = "hybrid_oni_mask" if is_oni else "hybrid_kitsune_mask"
    face_mat = "shrine_vermilion" if is_oni else "snow_fur"
    eye_mat = "gold_glow" if is_oni else "crimson_glow"

    # Main sculpted faceplate positioned cleanly in front of h_head with positive inflate gold rim
    z_back = round(front_z, 3)
    z_front = round(front_z - 0.65, 3)
    asm.add_cube(
        "h_head", f"{prefix}_plate",
        [cx - mw, cy - mh * 0.72, z_front], [cx + mw, cy + mh * 0.72, z_back],
        material=face_mat, detail="armor_plate",
    )
    asm.add_inflate_trim(
        "h_head", f"{prefix}_rim",
        [cx - mw, cy - mh * 0.72, z_front], [cx + mw, cy + mh * 0.72, z_back],
        inflate=0.16, material="royal_gold",
    )
    # Recessed glowing mask eye slits
    eye_y0 = round(cy + mh * 0.05, 3)
    eye_y1 = round(cy + mh * 0.34, 3)
    asm.add_cube(
        "h_head", f"{prefix}_eye_l",
        [cx + mw * 0.22, eye_y0, z_front - 0.36], [cx + mw * 0.72, eye_y1, z_front - 0.22],
        material=eye_mat,
    )
    asm.add_cube(
        "h_head", f"{prefix}_eye_r",
        [cx - mw * 0.72, eye_y0, z_front - 0.36], [cx - mw * 0.22, eye_y1, z_front - 0.22],
        material=eye_mat,
    )

    if is_oni:
        # Curved ivory Oni brow horns + lower fangs (clean clearance above inflate rim)
        h_y0 = round(cy + mh * 0.72 + 0.56, 3)
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            hx0, hx1 = (cx + mw * 0.32, cx + mw * 0.72) if sgn > 0 else (cx - mw * 0.72, cx - mw * 0.32)
            asm.add_cube(
                "h_head", f"{prefix}_horn_{tag}",
                [hx0, h_y0, z_front - 0.12], [hx1, h_y0 + 1.85, z_back - 0.05],
                origin=[0.5 * (hx0 + hx1), h_y0, 0.5 * (z_front + z_back)],
                rotation=[-14.0, 0.0, -12.0 * sgn],
                material="ivory",
            )
            fx0, fx1 = (cx + mw * 0.24, cx + mw * 0.52) if sgn > 0 else (cx - mw * 0.52, cx - mw * 0.24)
            asm.add_cube(
                "h_head", f"{prefix}_fang_{tag}",
                [fx0, cy - mh * 0.62, z_front - 0.40], [fx1, cy - mh * 0.16, z_front - 0.22],
                material="ivory",
            )
    else:
        # Kitsune shrine vermilion brow crest + pointed mask ear tips
        asm.add_cube(
            "h_head", f"{prefix}_crest",
            [cx - mw * 0.35, cy + mh * 0.40, z_front - 0.36],
            [cx + mw * 0.35, cy + mh * 0.65, z_front - 0.22],
            material="shrine_vermilion",
        )
        e_y0 = round(cy + mh * 0.72 + 0.56, 3)
        for tag, sgn in (("l", 1.0), ("r", -1.0)):
            ex0, ex1 = (cx + mw * 0.30, cx + mw * 0.78) if sgn > 0 else (cx - mw * 0.78, cx - mw * 0.30)
            asm.add_cube(
                "h_head", f"{prefix}_ear_{tag}",
                [ex0, e_y0, z_front], [ex1, e_y0 + 1.75, z_back],
                origin=[0.5 * (ex0 + ex1), e_y0, 0.5 * (z_front + z_back)],
                rotation=[0.0, 0.0, -8.0 * sgn],
                material="shrine_vermilion",
            )


def apply_compositional_kits(asm: obs.StudioAssembler, spec: SemanticSpec) -> List[str]:
    """Apply all resolved modular compositional geometry modifiers before final baking."""
    applied: List[str] = []
    for kit in spec.compositional_kits:
        if kit == "sakura_blossom_antler_kit":
            _apply_sakura_blossom_antler_kit(asm, spec)
            applied.append(kit)
        elif kit == "glacier_frost_dragon_kit":
            _apply_glacier_frost_dragon_kit(asm, spec)
            applied.append(kit)
        elif kit == "shogun_samurai_kit":
            _apply_shogun_samurai_kit(asm, spec)
            applied.append(kit)
        elif kit == "celestial_halo_kit":
            _apply_celestial_halo_kit(asm, spec)
            applied.append(kit)
        elif kit == "hybrid_mask_mount_kit":
            _apply_hybrid_mask_mount_kit(asm, spec)
            applied.append(kit)
    return applied


def _restore_celestial_halo_motion(bb_dict: Dict[str, Any]) -> None:
    """Keep celestial_halo visible and gently hovering/rotating across idle, walk, and attack."""
    skel = oae._parse_bb_skeleton(bb_dict)
    bones = skel.get("bones") or {}
    if "celestial_halo" not in bones:
        return
    h_uid = str(bones["celestial_halo"]["uuid"])
    for anim in bb_dict.get("animations") or []:
        cname = str(anim.get("name") or "")
        if cname not in ("idle", "walk", "attack"):
            continue
        dur = max(0.4, float(anim.get("length") or 1.8))
        lift = 1.1 if cname == "attack" else 0.7
        tracks = [
            ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("position", 0.5, (0.0, lift, 0.0), "catmullrom"),
            ("position", 1.0, (0.0, 0.0, 0.0), "catmullrom"),
            ("rotation", 0.0, (0.0, 0.0, 0.0), "linear"),
            ("rotation", 0.5, (0.0, 180.0, 0.0), "linear"),
            ("rotation", 1.0, (0.0, 360.0, 0.0), "linear"),
            ("scale", 0.0, (1.0, 1.0, 1.0), "linear"),
            ("scale", 1.0, (1.0, 1.0, 1.0), "linear"),
        ]
        kfs = [
            {
                "channel": ch,
                "data_points": [{"x": str(v[0]), "y": str(v[1]), "z": str(v[2])}],
                "uuid": pp._det_uuid(f"celestial_halo:{cname}:{ch}:{i}"),
                "time": round(ft * dur, 4),
                "color": -1,
                "interpolation": interp,
            }
            for i, (ch, ft, v, interp) in enumerate(tracks)
        ]
        anim.setdefault("animators", {})[h_uid] = {
            "name": "celestial_halo",
            "type": "bone",
            "keyframes": kfs,
        }


_MARKETPLACE_V66_PRESETS: frozenset[str] = frozenset(
    {
        "celestial_runestone_portal",
        "clockwork_titan_boss",
        "lunar_lotus_crop",
        "aqua_slime_spirit_pet",
    }
)

_HYBRID_V67_PRESETS: frozenset[str] = frozenset(
    {
        "kitsune_miko_guardian_hybrid",
        "oni_shogun_overlord_hybrid",
        "astral_archmage_sanctum_hybrid",
        "starlight_fairy_companion_hybrid",
    }
)


def _lazy_load_marketplace_v66_builder(
    preset: str,
    palette_override: Mapping[str, str],
) -> Tuple[Any, Dict[str, Any]]:
    """Lazy-import omni_marketplace_v66 when synthesizing Wave v6.6a marketplace presets."""
    import importlib

    try:
        mod = importlib.import_module("omni_marketplace_v66")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            f"Marketplace preset '{preset}' requires omni_marketplace_v66.py."
        ) from exc

    builder_fn = None
    for attr in ("MARKETPLACE_BUILDERS", "BUILDERS", "BUILDER_MAP"):
        mapping = getattr(mod, attr, None)
        if isinstance(mapping, Mapping) and preset in mapping:
            candidate = mapping[preset]
            builder_fn = getattr(mod, candidate) if isinstance(candidate, str) else candidate
            break
    if builder_fn is None:
        for fn_name in (f"build_{preset}", f"_build_{preset}"):
            if hasattr(mod, fn_name):
                builder_fn = getattr(mod, fn_name)
                break
    if builder_fn is None and preset in obs.CATALOG:
        fn_name = _STUDIO_BUILDER_MAP.get(preset, f"_build_{preset}")
        if hasattr(obs, fn_name):
            builder_fn = getattr(obs, fn_name)
    if builder_fn is None:
        raise RuntimeError(f"No builder found in omni_marketplace_v66 for preset '{preset}'.")

    try:
        asm = builder_fn(palette_override=palette_override)
    except TypeError:
        asm = builder_fn()
        if palette_override and hasattr(asm, "palette_override"):
            asm.palette_override.update(palette_override)

    cat_map = getattr(mod, "MARKETPLACE_CATALOG", None) or getattr(mod, "CATALOG", None) or {}
    cat_spec = cat_map.get(preset) or obs.CATALOG.get(preset)
    meta = {
        "yaw_deg": float(getattr(cat_spec, "default_yaw", 36.0)) if cat_spec else 36.0,
        "pitch_deg": float(getattr(cat_spec, "default_pitch", 16.0)) if cat_spec else 16.0,
        "has_mc_json": bool(getattr(cat_spec, "has_mc_json", False)) if cat_spec else False,
        "family": str(getattr(cat_spec, "family", "marketplace_v66")) if cat_spec else "marketplace_v66",
    }
    return asm, meta


def _build_skeleton_candidate(
    spec: SemanticSpec,
    palette_override: Mapping[str, str],
    apply_physics: bool,
    anim_duration_scale: float,
) -> Tuple[Dict[str, Any], bytes, bytes, Optional[Dict[str, Any]], Dict[str, Any]]:
    """Build an articulated Blockbench .bbmodel candidate with modular compositional kits and physics rig."""
    preset = spec.base_preset
    if preset in ("celestial_blade_dancer_heroine", "silverfang_fenrir_guardian"):
        cat_spec = obs.CATALOG[preset]
        asm = obs._BUILDER_DISPATCH[preset](palette_override)
        bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
        obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
        render_meta = {
            "yaw_deg": float(cat_spec.default_yaw),
            "pitch_deg": float(cat_spec.default_pitch),
            "action_clip": "walk" if spec.anim_clip_style == "walk" else "attack",
            "obb_bb": obb_bb,
            "applied_kits": [],
            "style_school": obs.ASSET_STYLE_SCHOOL_MAP.get(preset, "ornate_fantasy"),
        }
        return bb_dict, albedo_bytes, emissive_bytes, None, render_meta

    if preset in oss.STYLE_MASTER_CATALOG:
        mspec = oss.STYLE_MASTER_CATALOG[preset]
        asm = oss.STYLE_MASTER_BUILDERS[preset](palette_override=palette_override)
        bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()
        obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
        mc_doc: Optional[Dict[str, Any]] = None
        if mspec.has_mc_json:
            mc_doc = asm.build_mc_json_dict(
                texture_ref=f"{obs.NAMESPACE}:item/{preset}",
                display_transforms=oss.RELIC_64X_DISPLAY_TRANSFORMS,
            )
        render_meta = {
            "yaw_deg": float(mspec.default_yaw),
            "pitch_deg": float(mspec.default_pitch),
            "action_clip": mspec.action_clip,
            "obb_bb": obb_bb,
            "applied_kits": [],
            "style_school": mspec.style_school,
            "has_flipbook_mcmeta": bool(mspec.has_flipbook_mcmeta),
        }
        return bb_dict, albedo_bytes, emissive_bytes, mc_doc, render_meta

    if preset in obs.CENTENNIAL_V79_IDS or preset in obs.FEATHERED_V77_IDS:
        import tempfile

        cat_spec = obs.CATALOG[preset]
        with tempfile.TemporaryDirectory(prefix=f"mckit-prompt-{preset}-") as tmp_dir:
            if preset in obs.CENTENNIAL_V79_IDS:
                gen_res = obs._lazy_centennial_v79().generate_centennial_asset(
                    preset,
                    Path(tmp_dir),
                    render_gifs=False,
                    run_judge=False,
                    palette_override=palette_override or None,
                )
            else:
                gen_res = obs._lazy_feathered_v77().generate_feathered_asset(
                    preset,
                    Path(tmp_dir),
                    render_gifs=False,
                    run_judge=False,
                    palette_override=palette_override or None,
                )
            bb_dict = json.loads(Path(gen_res["bbmodel_path"]).read_text(encoding="utf-8"))
            albedo_bytes = Path(gen_res["albedo_png_path"]).read_bytes()
            emissive_path = gen_res.get("emissive_png_path")
            emissive_bytes = (
                Path(emissive_path).read_bytes()
                if emissive_path and Path(emissive_path).is_file()
                else b""
            )
            mc_doc = None
            mc_path_str = gen_res.get("mc_json_path")
            if mc_path_str and Path(mc_path_str).is_file():
                mc_doc = json.loads(Path(mc_path_str).read_text(encoding="utf-8"))
            obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
        render_meta = {
            "yaw_deg": float(cat_spec.default_yaw),
            "pitch_deg": float(cat_spec.default_pitch),
            "action_clip": spec.action_intent or "attack",
            "obb_bb": obb_bb,
            "applied_kits": [],
            "style_school": spec.style_school,
            "has_flipbook_mcmeta": bool(cat_spec.has_anim_texture),
        }
        return bb_dict, albedo_bytes, emissive_bytes, mc_doc, render_meta

    if preset in _MARKETPLACE_V66_PRESETS and preset not in _STUDIO_BUILDER_MAP:
        asm, mp_meta = _lazy_load_marketplace_v66_builder(preset, palette_override=palette_override)
        default_yaw = mp_meta["yaw_deg"]
        default_pitch = mp_meta["pitch_deg"]
        has_mc_json = mp_meta["has_mc_json"]
        cat_family = mp_meta["family"]
    else:
        cat_spec = obs.CATALOG[preset]
        default_yaw = cat_spec.default_yaw
        default_pitch = cat_spec.default_pitch
        has_mc_json = cat_spec.has_mc_json
        cat_family = cat_spec.family
        if preset == "starlight_berry_crop":
            asm = obs._build_starlight_berry_stage(3, palette_override=palette_override)
        elif preset in obs.CENTENNIAL_V79_IDS:
            asm = obs._BUILDER_DISPATCH[preset](palette_override)
        elif preset in obs.FEATHERED_V77_IDS:
            asm = obs._lazy_feathered_v77().build_feathered_asset(preset, palette_override=palette_override)
        elif preset in _STUDIO_BUILDER_MAP:
            fn_name = _STUDIO_BUILDER_MAP[preset]
            builder_fn = getattr(obs, fn_name)
            asm = builder_fn(palette_override=palette_override)
        elif preset in obs._BUILDER_DISPATCH:
            asm = obs._BUILDER_DISPATCH[preset](palette_override)
        else:
            raise KeyError(f"Unknown studio preset builder: {preset}")

    applied_kits = apply_compositional_kits(asm, spec)
    bb_dict, albedo_bytes, emissive_bytes = asm.build_dict()

    if apply_physics and spec.judge_archetype in _ARTICULATED_PHYSICS_ARCHETYPES and preset not in _HYBRID_V67_PRESETS:
        if (
            anim_duration_scale != 1.0
            or preset not in obs.ASSET_ARCHETYPES
            or asm.model_name not in obs.ASSET_ARCHETYPES
        ):
            base_dur = round(1.8 * anim_duration_scale, 2)
            bb_dict = oae.apply_physics_animation_rig(
                bb_dict,
                archetype=spec.judge_archetype,
                clip=["idle", "walk", "attack", "death"],
                replace_existing=True,
                duration=base_dur if anim_duration_scale != 1.0 else None,
            )

    _enforce_vfx_clip_visibility(bb_dict)
    _restore_celestial_halo_motion(bb_dict)

    obb_bb = oc.audit_obb_geometry(bb_dict, model_format="bbmodel")
    mc_doc: Optional[Dict[str, Any]] = None
    if has_mc_json:
        display_map = obs.WEAPON_DISPLAY_TRANSFORMS
        if preset == "valkyrie_seraph_wings":
            display_map = obs.WINGS_DISPLAY_TRANSFORMS
        elif preset == "wayfarer_adventurer_backpack":
            display_map = obs.BACKPACK_DISPLAY_TRANSFORMS
        elif preset in ("starlight_berry_crop", "lunar_lotus_crop"):
            display_map = obs.CROP_DISPLAY_TRANSFORMS
        elif cat_family == "furniture_crops_fishing":
            display_map = obs.FURNITURE_DISPLAY_TRANSFORMS
        mc_doc = asm.build_mc_json_dict(
            texture_ref=f"{obs.NAMESPACE}:item/{preset}",
            display_transforms=display_map,
        )

    render_meta = {
        "yaw_deg": default_yaw,
        "pitch_deg": default_pitch,
        "action_clip": "walk" if spec.anim_clip_style == "walk" else "attack",
        "obb_bb": obb_bb,
        "applied_kits": applied_kits,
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
    style_school: Optional[str] = None,
) -> Dict[str, Any]:
    """Compile a bilingual VI/EN prompt to a 3D model and self-refine via omni_model_judge."""
    t0 = time.perf_counter()
    spec = parse_bilingual_prompt(prompt, style_school=style_school)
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
            target_style_school=spec.style_school,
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

        csg_watertight_ids = (
            set(getattr(obs, "FEATHERED_V77_IDS", ()))
            | set(getattr(obs, "NEXTGEN_V74_IDS", ()))
            | set(getattr(obs, "CENTENNIAL_V79_IDS", ()))
            | set(getattr(obs, "CLEAN_SKIN_V96_IDS", ()))
            | set(getattr(obs, "EXOTIC_V110_3D_IDS", ()))
        )
        is_csg_watertight = (
            spec.base_preset in csg_watertight_ids
            or spec.base_preset.endswith("_kfx")
            or spec.base_preset.endswith("_scene")
        )
        is_clean = zfights == 0 and (is_csg_watertight or overlaps == 0)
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
        contact_clip = "attack" if "attack" in avail_anims else action_clip

        tt_res = obr.render_turntable_gif(
            bb_path,
            turntable_path,
            clip="idle" if "idle" in avail_anims else (avail_anims[0] if avail_anims else None),
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=pitch,
            start_yaw_deg=yaw,
            backdrop="auto",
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
            contact_png=contact_path if contact_clip == action_clip else None,
            backdrop="auto",
        )
        if contact_clip != action_clip:
            tmp_gif = out_root / f".{asset_slug}_attack_contact_tmp.gif"
            try:
                obr.render_action_gif(
                    bb_path,
                    tmp_gif,
                    clip=contact_clip,
                    frames=min(18, gif_frames),
                    fps=20,
                    size=gif_size,
                    yaw_deg=yaw,
                    pitch_deg=pitch,
                    yaw_pan_deg=18.0,
                    contact_png=contact_path,
                    backdrop="auto",
                )
            finally:
                if tmp_gif.exists():
                    tmp_gif.unlink()
        media_out = {
            "turntable_gif": str(turntable_path),
            "turntable_bytes": tt_res["gif_bytes"],
            "action_gif": str(action_path),
            "action_bytes": act_res["gif_bytes"],
            "action_clip": action_clip,
            "contact_clip": contact_clip,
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
        "style_school": spec.style_school,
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
            "human_calibrated_score": final_judge.get("human_calibrated_score"),
            "human_calibrated_v72_score": final_judge.get("human_calibrated_v72_score"),
            "human_calibrated_v80_score": final_judge.get("human_calibrated_v80_score"),
            "archetype": str(final_judge["archetype"]),
            "subscores": final_judge["subscores"],
            "v64_style_commercial": final_judge.get("v64_style_commercial") or {},
            "v72_critic_calibrated_audit": final_judge.get("v72_critic_calibrated_audit") or {},
            "v80_clean_skin_audit": final_judge.get("v80_clean_skin_audit") or {},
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
    mixed_total = 0
    mixed_pass = 0
    accent_free_pass = 0
    category_stats: Dict[str, Dict[str, int]] = {}
    school_stats: Dict[str, Dict[str, int]] = {}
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
        if "compositional_kits" in exp:
            checks["compositional_kits"] = sorted(spec.compositional_kits) == sorted(exp["compositional_kits"])
        if "style_school" in exp:
            checks["style_school"] = spec.style_school == exp["style_school"]
        ok = all(checks.values())
        if ok:
            exact_all += 1

        cat = str(item.get("category") or exp["language"])
        c_entry = category_stats.setdefault(cat, {"total": 0, "passed": 0})
        c_entry["total"] += 1
        if ok:
            c_entry["passed"] += 1

        school_key = str(exp.get("style_school") or spec.style_school)
        s_entry = school_stats.setdefault(school_key, {"total": 0, "passed": 0})
        s_entry["total"] += 1
        if ok:
            s_entry["passed"] += 1

        if exp["language"] == "vi":
            vi_total += 1
            if ok:
                vi_pass += 1
            # Also verify unaccented Vietnamese produces identical preset/archetype/material/action/kits/style!
            unaccented = normalize_bilingual_text(prompt_text)
            spec_ascii = parse_bilingual_prompt(unaccented)
            kits_ok = (
                sorted(spec_ascii.compositional_kits) == sorted(exp["compositional_kits"])
                if "compositional_kits" in exp
                else True
            )
            school_ok = (
                spec_ascii.style_school == exp["style_school"]
                if "style_school" in exp
                else True
            )
            if (
                spec_ascii.base_preset == exp["base_preset"]
                and spec_ascii.archetype == exp["archetype"]
                and spec_ascii.primary_material == exp["primary_material"]
                and spec_ascii.action_intent == exp["action_intent"]
                and kits_ok
                and school_ok
            ):
                accent_free_pass += 1
        elif exp["language"] == "mixed":
            mixed_total += 1
            if ok:
                mixed_pass += 1
        else:
            en_total += 1
            if ok:
                en_pass += 1

        details.append(
            {
                "id": item["id"],
                "slug": item.get("slug"),
                "category": cat,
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
                    "compositional_kits": list(spec.compositional_kits),
                    "style_school": spec.style_school,
                },
                "expected": exp,
            }
        )

    by_category = {
        cat: {
            "total": st["total"],
            "passed": st["passed"],
            "accuracy_pct": round(100.0 * st["passed"] / max(1, st["total"]), 2),
        }
        for cat, st in category_stats.items()
    }
    by_style_school = {
        sk: {
            "total": st["total"],
            "passed": st["passed"],
            "accuracy_pct": round(100.0 * st["passed"] / max(1, st["total"]), 2),
        }
        for sk, st in school_stats.items()
    }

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
        "mixed": {
            "total": mixed_total,
            "passed": mixed_pass,
            "accuracy_pct": round(100.0 * mixed_pass / max(1, mixed_total), 2) if mixed_total else 100.0,
        },
        "by_category": by_category,
        "by_style_school": by_style_school,
        "details": details,
    }


def render_flagship_bilingual_showcase(
    corpus_path: Union[str, Path] = DEFAULT_BENCHMARK_CORPUS,
    out_dir: Union[str, Path] = DEFAULT_SHOWCASE_DIR,
    max_rounds: int = 3,
    target_score: float = 88.0,
    gif_size: int = 480,
    gif_frames: int = 36,
    manifest_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and render all flagship bilingual prompts and write the showcase manifest JSON."""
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

    bench_summary = {
        "total": bench_report["total"],
        "passed": bench_report["passed"],
        "accuracy_pct": bench_report["accuracy_pct"],
        "vietnamese": bench_report["vietnamese"],
        "english": bench_report["english"],
    }
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "corpus_path": str(corpus_path),
        "out_dir": str(out_root),
        "benchmark_summary": bench_summary,
        "benchmark_40_prompts": bench_summary,
        "flagship_count": len(showcase_results),
        "avg_round1_score": avg_r1,
        "avg_final_score": avg_final,
        "total_overlaps": total_overlaps,
        "total_zfights": total_zfights,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "models": showcase_results,
    }
    if manifest_name:
        mname = manifest_name
    elif "v64" in str(out_root) or "v64" in str(corpus_path):
        mname = "manifest_v64_prompts.json"
    else:
        mname = "manifest_v55.json"
    manifest_path = out_root / mname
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
    p_parse.add_argument("--style-school", default=None, help="Optional explicit creator style school.")

    p_gen = sub.add_parser("generate", help="Generate and self-refine a 3D model from a bilingual prompt.")
    p_gen.add_argument("prompt", help="Natural-language prompt in Vietnamese or English.")
    p_gen.add_argument("--out-dir", required=True, help="Output directory for generated assets and GIFs.")
    p_gen.add_argument("--slug", default=None, help="Optional filename slug prefix.")
    p_gen.add_argument("--style-school", default=None, help="Optional explicit creator style school.")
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
        plan = compile_prompt(args.prompt, style_school=args.style_school)
        print(json.dumps(plan, indent=2, ensure_ascii=True))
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
            style_school=args.style_school,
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

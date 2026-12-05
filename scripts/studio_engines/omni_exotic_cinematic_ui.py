#!/usr/bin/env python3
"""Exotic: The Returned 2D Pixel-Art UI, Cinematic HUD, and Six Orders Pack Generator.

Generates three commercial-grade, Oklab-calibrated dark-fantasy pixel-art UI packs
for Exotic: The Returned plus a ready-to-drop Minecraft resourcepack font/texture tree:
  1. exotic_pregame_sanctuary_menu_pack   (Phase 1 Sanctuary U+E200..U+E20F)
  2. exotic_cinematic_hud_dialogue_pack   (Phase 2 & 3 Cinematic + Frontier HUD + 800x600 Dialog Frame)
  3. exotic_six_orders_skill_stat_pack    (Phase 4 Six Orders Rail, 24 Skills, 5 Stat Gauges, 6 Relics)

All textures enforce strict 0/255 alpha edges (zero anti-alias haze), rich tinted
indigo/espresso outlines (#101420 / #16121C, never #000000), high Oklab luminance
dynamic range (dL >= 0.55), and harmonious Jappa hue-shifted Oklab chroma.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_corpus as oc
import omni_model_judge as omj
import omni_pixelpack as pp


DEFAULT_STAGE_ROOT = Path(
    "/root/omnisamp/staging/bbb_upload_pack/ed3428d5774125e57671cf78/rnd_media/studio_v50/gui_hud_fonts"
)
DEFAULT_DROPIN_ROOT = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/ui_resourcepack"
)
DEFAULT_REPORT_PATH = Path(
    "/root/omnisamp/rnd_lab/reviews/v110_exotic_ui_packs.json"
)

RGBA = Tuple[int, int, int, int]

# Core dark-fantasy palette (zero #000000, Oklab-calibrated C <= 0.22)
OUTLINE_INDIGO: RGBA = (16, 20, 32, 255)
OUTLINE_ESPRESSO: RGBA = (22, 18, 28, 255)
SLATE_DEEP: RGBA = (22, 27, 42, 255)
SLATE_DARK: RGBA = (30, 37, 56, 255)
SLATE_MID: RGBA = (44, 54, 78, 255)
SLATE_LIGHT: RGBA = (68, 82, 114, 255)
SLATE_RIM: RGBA = (108, 124, 158, 255)

STONE_DEEP: RGBA = (28, 30, 40, 255)
STONE_DARK: RGBA = (44, 48, 62, 255)
STONE_MID: RGBA = (66, 72, 88, 255)
STONE_LIGHT: RGBA = (98, 106, 124, 255)
STONE_SPEC: RGBA = (146, 154, 174, 255)

GOLD_SHADOW: RGBA = (86, 56, 26, 255)
GOLD_DARK: RGBA = (138, 94, 38, 255)
GOLD_MID: RGBA = (194, 146, 58, 255)
GOLD_LIGHT: RGBA = (232, 192, 98, 255)
GOLD_SPEC: RGBA = (252, 236, 176, 255)

CYAN_SHADOW: RGBA = (22, 52, 84, 255)
CYAN_DARK: RGBA = (34, 96, 140, 255)
CYAN_MID: RGBA = (62, 156, 204, 255)
CYAN_LIGHT: RGBA = (122, 210, 238, 255)
CYAN_SPEC: RGBA = (214, 246, 255, 255)

IVORY_BRIGHT: RGBA = (248, 242, 226, 255)
IVORY_MID: RGBA = (210, 202, 186, 255)
IVORY_DIM: RGBA = (146, 142, 138, 255)

VELLUM_DARK: RGBA = (42, 34, 32, 255)
VELLUM_MID: RGBA = (58, 48, 44, 255)
VELLUM_LIGHT: RGBA = (84, 70, 62, 255)

CRIMSON_SHADOW: RGBA = (62, 20, 28, 255)
CRIMSON_DARK: RGBA = (120, 34, 46, 255)
CRIMSON_MID: RGBA = (182, 56, 70, 255)
CRIMSON_LIGHT: RGBA = (226, 108, 114, 255)
CRIMSON_SPEC: RGBA = (252, 198, 194, 255)

EMERALD_SHADOW: RGBA = (20, 46, 30, 255)
EMERALD_DARK: RGBA = (38, 98, 58, 255)
EMERALD_MID: RGBA = (68, 158, 92, 255)
EMERALD_LIGHT: RGBA = (122, 210, 140, 255)
EMERALD_SPEC: RGBA = (208, 246, 212, 255)

AMBER_SHADOW: RGBA = (78, 34, 20, 255)
AMBER_DARK: RGBA = (144, 64, 28, 255)
AMBER_MID: RGBA = (204, 108, 42, 255)
AMBER_LIGHT: RGBA = (240, 162, 76, 255)
AMBER_SPEC: RGBA = (254, 226, 158, 255)

STEEL_SHADOW: RGBA = (34, 40, 56, 255)
STEEL_DARK: RGBA = (68, 78, 102, 255)
STEEL_MID: RGBA = (118, 130, 156, 255)
STEEL_LIGHT: RGBA = (176, 188, 212, 255)
STEEL_SPEC: RGBA = (234, 240, 250, 255)

# Six Orders calibrated 5-stop Jappa Oklab ramps (deep, dark, mid, light, spec)
ORDER_RAMPS: Dict[str, Tuple[RGBA, RGBA, RGBA, RGBA, RGBA]] = {
    "warrior": (
        (56, 24, 20, 255),
        (124, 48, 26, 255),
        (196, 88, 40, 255),
        (238, 140, 72, 255),
        (254, 212, 148, 255),
    ),
    "mage": (
        (20, 36, 66, 255),
        (42, 84, 144, 255),
        (72, 142, 208, 255),
        (128, 194, 242, 255),
        (214, 242, 255, 255),
    ),
    "ranger": (
        (22, 46, 28, 255),
        (48, 102, 54, 255),
        (82, 162, 84, 255),
        (134, 214, 126, 255),
        (216, 248, 204, 255),
    ),
    "rogue": (
        (52, 20, 30, 255),
        (116, 36, 52, 255),
        (178, 58, 76, 255),
        (220, 108, 124, 255),
        (252, 198, 204, 255),
    ),
    "druid": (
        (20, 44, 28, 255),
        (38, 94, 54, 255),
        (66, 152, 86, 255),
        (114, 202, 132, 255),
        (202, 244, 208, 255),
    ),
    "mystic": (
        (40, 22, 62, 255),
        (88, 52, 134, 255),
        (142, 92, 200, 255),
        (188, 142, 236, 255),
        (236, 214, 255, 255),
    ),
}

ORDER_META: Tuple[Dict[str, Any], ...] = (
    {
        "id": "warrior",
        "name": "WARRIOR",
        "title": "SOLAR VANGUARD",
        "hex": "#FF6E28",
        "relic_id": "exotic_warrior_greatsword",
        "relic_name": "VANGUARD GREATSWORD",
        "relic_file": "relic_warrior_vanguard_greatsword.png",
        "stats": {"atk": 9, "def": 8, "arc": 2, "spd": 5, "vit": 9},
        "skills": (
            ("Q", "FLAME CLEAVE", "skill_warrior_aegis_charge.png"),
            ("E", "AEGIS SLAM", "skill_warrior_sundering_cleave.png"),
            ("R", "WARCRY", "skill_warrior_bastion_stance.png"),
            ("ULT", "SOLAR EXECUTION", "skill_warrior_titan_roar.png"),
        ),
    },
    {
        "id": "mage",
        "name": "MAGE",
        "title": "ASTRAL ARCHIVIST",
        "hex": "#5AB4FF",
        "relic_id": "exotic_mage_staff",
        "relic_name": "ARCHIVIST RUNESTAFF",
        "relic_file": "relic_mage_archivist_runestaff.png",
        "stats": {"atk": 4, "def": 3, "arc": 10, "spd": 6, "vit": 4},
        "skills": (
            ("Q", "ARCANE BOLT", "skill_mage_arcane_lance.png"),
            ("E", "FROST NOVA", "skill_mage_runic_nova.png"),
            ("R", "BLINK STEP", "skill_mage_aether_ward.png"),
            ("ULT", "STARFALL", "skill_mage_astral_tempest.png"),
        ),
    },
    {
        "id": "ranger",
        "name": "RANGER",
        "title": "OLD ROAD WARDEN",
        "hex": "#78DC6E",
        "relic_id": "exotic_ranger_longbow",
        "relic_name": "OLD ROAD LONGBOW",
        "relic_file": "relic_ranger_old_road_longbow.png",
        "stats": {"atk": 8, "def": 5, "arc": 4, "spd": 9, "vit": 6},
        "skills": (
            ("Q", "GALE SHOT", "skill_ranger_piercing_shot.png"),
            ("E", "VINE SNARE", "skill_ranger_gale_volley.png"),
            ("R", "EAGLE EYE", "skill_ranger_briar_snare.png"),
            ("ULT", "TEMPEST VOLLEY", "skill_ranger_horizon_step.png"),
        ),
    },
    {
        "id": "rogue",
        "name": "ROGUE",
        "title": "NIGHTBLADE SHADE",
        "hex": "#D2374B",
        "relic_id": "exotic_rogue_daggers",
        "relic_name": "NIGHTBLADE DAGGERS",
        "relic_file": "relic_rogue_nightblade_daggers.png",
        "stats": {"atk": 9, "def": 4, "arc": 3, "spd": 10, "vit": 5},
        "skills": (
            ("Q", "SHADOW STEP", "skill_rogue_shadowstep.png"),
            ("E", "VENOM FANG", "skill_rogue_twin_fang.png"),
            ("R", "SMOKE VEIL", "skill_rogue_smoke_veil.png"),
            ("ULT", "PHANTOM FLURRY", "skill_rogue_phantom_flurry.png"),
        ),
    },
    {
        "id": "druid",
        "name": "DRUID",
        "title": "HEARTWOOD KEEPER",
        "hex": "#46BE5F",
        "relic_id": "exotic_druid_totem",
        "relic_name": "HEARTWOOD TOTEM",
        "relic_file": "relic_druid_heartwood_totem.png",
        "stats": {"atk": 5, "def": 7, "arc": 8, "spd": 6, "vit": 9},
        "skills": (
            ("Q", "THORN LASH", "skill_druid_verdant_mend.png"),
            ("E", "WILD MEND", "skill_druid_earthen_grasp.png"),
            ("R", "BEAR FORM", "skill_druid_thorn_barrier.png"),
            ("ULT", "WORLDTREE BLOOM", "skill_druid_wildbloom.png"),
        ),
    },
    {
        "id": "mystic",
        "name": "MYSTIC",
        "title": "RETURNED SEER",
        "hex": "#B96EFF",
        "relic_id": "exotic_mystic_focus",
        "relic_name": "RETURNED FOCUS",
        "relic_file": "relic_mystic_returned_focus.png",
        "stats": {"atk": 6, "def": 5, "arc": 10, "spd": 7, "vit": 6},
        "skills": (
            ("Q", "RIFT BOLT", "skill_mystic_astral_pulse.png"),
            ("E", "SOUL TETHER", "skill_mystic_crystal_prism.png"),
            ("R", "GRAVITY WELL", "skill_mystic_veil_shift.png"),
            ("ULT", "ECLIPSE COLLAPSE", "skill_mystic_resonance_collapse.png"),
        ),
    },
)

STAT_DEFS: Tuple[Dict[str, Any], ...] = (
    ("atk", "ATK", "ATTACK", ORDER_RAMPS["warrior"], 0xE530, 0xE540),
    ("def", "DEF", "DEFENSE", (GOLD_SHADOW, GOLD_DARK, GOLD_MID, GOLD_LIGHT, GOLD_SPEC), 0xE531, 0xE550),
    ("arc", "ARC", "ARCANA", ORDER_RAMPS["mage"], 0xE532, 0xE560),
    ("spd", "SPD", "SPEED", ORDER_RAMPS["ranger"], 0xE533, 0xE570),
    ("vit", "VIT", "VITALITY", ORDER_RAMPS["rogue"], 0xE534, 0xE580),
)

SPEAKER_DEFS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "narrator",
        "file": "crest_narrator.png",
        "code": 0xE164,
        "name": "NARRATOR",
        "role": "CHRONICLE",
        "ramp": (CYAN_SHADOW, CYAN_DARK, CYAN_MID, CYAN_LIGHT, CYAN_SPEC),
    },
    {
        "id": "guard",
        "file": "crest_guard.png",
        "code": 0xE165,
        "name": "CITY GUARD",
        "role": "FRONTIER WATCH",
        "ramp": (STEEL_SHADOW, STEEL_DARK, STEEL_MID, STEEL_LIGHT, STEEL_SPEC),
    },
    {
        "id": "captain",
        "file": "crest_captain.png",
        "code": 0xE166,
        "name": "CAPTAIN SERA",
        "role": "CITADEL VANGUARD",
        "ramp": (CRIMSON_SHADOW, CRIMSON_DARK, CRIMSON_MID, CRIMSON_LIGHT, CRIMSON_SPEC),
    },
    {
        "id": "player",
        "file": "crest_player.png",
        "code": 0xE167,
        "name": "TRAVELER",
        "role": "THE RETURNED",
        "ramp": (CYAN_SHADOW, CYAN_DARK, CYAN_MID, CYAN_LIGHT, CYAN_SPEC),
    },
    {
        "id": "returned_leader",
        "file": "crest_returned_leader.png",
        "code": 0xE168,
        "name": "VEYRA",
        "role": "ORDER ELDER",
        "ramp": (STEEL_SHADOW, CYAN_DARK, CYAN_MID, STEEL_LIGHT, CYAN_SPEC),
    },
    {
        "id": "inner_voice",
        "file": "crest_inner_voice.png",
        "code": 0xE169,
        "name": "INNER VOICE",
        "role": "ASTRAL ECHO",
        "ramp": (GOLD_SHADOW, GOLD_DARK, GOLD_MID, GOLD_LIGHT, GOLD_SPEC),
    },
    {
        "id": "dragon",
        "file": "crest_dragon.png",
        "code": 0xE16A,
        "name": "CRIMSON DRAGON",
        "role": "ANCIENT WYRM",
        "ramp": (AMBER_SHADOW, CRIMSON_DARK, AMBER_MID, AMBER_LIGHT, AMBER_SPEC),
    },
    {
        "id": "korrin",
        "file": "crest_guard_urgent.png",
        "code": 0xE16B,
        "name": "BLACKSMITH KORRIN",
        "role": "MASTER SMITH",
        "ramp": (AMBER_SHADOW, AMBER_DARK, AMBER_MID, GOLD_LIGHT, GOLD_SPEC),
    },
)


# ---------------------------------------------------------------------------
# Crisp Pixel Bitmap Fonts (3x5 Compact + 5x7 Bold RPG Capitals)
# ---------------------------------------------------------------------------

FONT_3X5: Dict[str, Tuple[str, ...]] = {
    "A": (".#.", "#.#", "###", "#.#", "#.#"),
    "B": ("##.", "#.#", "##.", "#.#", "##."),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": ("##.", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "###"),
    "F": ("###", "#..", "##.", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "H": ("#.#", "#.#", "###", "#.#", "#.#"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
    "L": ("#..", "#..", "#..", "#..", "###"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#"),
    "N": ("#..#", "##.#", "#.##", "#..#", "#..#"),
    "O": (".#.", "#.#", "#.#", "#.#", ".#."),
    "P": ("##.", "#.#", "##.", "#..", "#.."),
    "Q": (".#.", "#.#", "#.#", "##.", "..#"),
    "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "V": ("#.#", "#.#", "#.#", "#.#", ".#."),
    "W": ("#...#", "#...#", "#.#.#", "##.##", "#...#"),
    "X": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Y": ("#.#", "#.#", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "#..", "###"),
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"),
    "3": ("###", "..#", ".##", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "###"),
    "+": ("...", ".#.", "###", ".#.", "..."),
    "-": ("...", "...", "###", "...", "..."),
    ".": ("...", "...", "...", "...", ".#."),
    ",": ("...", "...", "...", ".#.", "#.."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    "|": (".#.", ".#.", ".#.", ".#.", ".#."),
    "[": ("##", "#.", "#.", "#.", "##"),
    "]": ("##", ".#", ".#", ".#", "##"),
    "(": (".#", "#.", "#.", "#.", ".#"),
    ")": ("#.", ".#", ".#", ".#", "#."),
    "&": (".##.", "#..#", ".##.", "#.#.", ".###"),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "?": ("##.", "..#", ".#.", "...", ".#."),
    "'": (".#.", ".#.", "...", "...", "..."),
    "%": ("#.#", "..#", ".#.", "#..", "#.#"),
    "#": (".#.#.", "#####", ".#.#.", "#####", ".#.#."),
    ">": ("#..", ".#.", "..#", ".#.", "#.."),
    "_": ("...", "...", "...", "...", "###"),
    " ": ("..", "..", "..", "..", ".."),
}

FONT_5X7: Dict[str, Tuple[str, ...]] = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"),
    "J": ("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."),
    "&": (".##..", "#..#.", ".##..", "#.#..", "#..#.", "#..#.", ".##.#"),
    ":": ("..", "..", ".#", "..", "..", ".#", ".."),
    "-": ("....", "....", "....", "####", "....", "....", "...."),
    ".": ("..", "..", "..", "..", "..", "..", ".#"),
    ",": ("..", "..", "..", "..", "..", ".#", "#."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    "|": (".#.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."),
    "[": ("###", "#..", "#..", "#..", "#..", "#..", "###"),
    "]": ("###", "..#", "..#", "..#", "..#", "..#", "###"),
    "(": ("..#", ".#.", "#..", "#..", "#..", ".#.", "..#"),
    ")": ("#..", ".#.", "..#", "..#", "..#", ".#.", "#.."),
    "#": (".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."),
    ">": ("#....", ".#...", "..#..", "...#.", "..#..", ".#...", "#...."),
    "_": ("....", "....", "....", "....", "....", "....", "####"),
    "!": (".#.", ".#.", ".#.", ".#.", ".#.", "...", ".#."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    " ": ("...", "...", "...", "...", "...", "...", "..."),
}


def measure_text(text: str, font_size: str = "5x7", scale: int = 1, tracking: int = 1) -> int:
    font = FONT_5X7 if font_size == "5x7" else FONT_3X5
    total = 0
    for ch in text.upper():
        glyph = font.get(ch, font[" "])
        gw = len(glyph[0])
        total += (gw + tracking) * scale
    return max(0, total - tracking * scale)


def draw_text(
    img: Image.Image,
    x: int,
    y: int,
    text: str,
    color: RGBA,
    color_bottom: Optional[RGBA] = None,
    shadow: Optional[RGBA] = OUTLINE_INDIGO,
    font_size: str = "5x7",
    scale: int = 1,
    tracking: int = 1,
) -> int:
    font = FONT_5X7 if font_size == "5x7" else FONT_3X5
    px = img.load()
    w, h = img.size
    cx = x
    gh = 7 if font_size == "5x7" else 5
    for ch in text.upper():
        glyph = font.get(ch, font[" "])
        gw = len(glyph[0])
        for gy, row in enumerate(glyph):
            if color_bottom is not None and gh > 1:
                t = gy / float(gh - 1)
                c_row: RGBA = (
                    int(round(color[0] * (1.0 - t) + color_bottom[0] * t)),
                    int(round(color[1] * (1.0 - t) + color_bottom[1] * t)),
                    int(round(color[2] * (1.0 - t) + color_bottom[2] * t)),
                    255,
                )
            else:
                c_row = color
            for gx, bit in enumerate(row):
                if bit != "#":
                    continue
                if shadow is not None:
                    for sy in range(scale):
                        for sx in range(scale):
                            sx_p = cx + gx * scale + sx + scale
                            sy_p = y + gy * scale + sy + scale
                            if 0 <= sx_p < w and 0 <= sy_p < h:
                                px[sx_p, sy_p] = shadow
                for sy in range(scale):
                    for sx in range(scale):
                        dx_p = cx + gx * scale + sx
                        dy_p = y + gy * scale + sy
                        if 0 <= dx_p < w and 0 <= dy_p < h:
                            px[dx_p, dy_p] = c_row
        cx += (gw + tracking) * scale
    return cx - x


def draw_text_centered(
    img: Image.Image,
    cx: int,
    y: int,
    text: str,
    color: RGBA,
    color_bottom: Optional[RGBA] = None,
    shadow: Optional[RGBA] = OUTLINE_INDIGO,
    font_size: str = "5x7",
    scale: int = 1,
    tracking: int = 1,
) -> int:
    tw = measure_text(text, font_size=font_size, scale=scale, tracking=tracking)
    return draw_text(
        img,
        cx - tw // 2,
        y,
        text,
        color,
        color_bottom=color_bottom,
        shadow=shadow,
        font_size=font_size,
        scale=scale,
        tracking=tracking,
    )


# ---------------------------------------------------------------------------
# Pixel-Exact Drawing Primitives & Oklab Helpers
# ---------------------------------------------------------------------------

BAYER_4X4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def _lerp_rgba(c0: RGBA, c1: RGBA, t: float) -> RGBA:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * t)),
        int(round(c0[1] + (c1[1] - c0[1]) * t)),
        int(round(c0[2] + (c1[2] - c0[2]) * t)),
        255,
    )


def set_px(img: Image.Image, x: int, y: int, col: RGBA) -> None:
    w, h = img.size
    if 0 <= x < w and 0 <= y < h:
        img.putpixel((x, y), col)


def fill_rect(img: Image.Image, x0: int, y0: int, x1: int, y1: int, col: RGBA) -> None:
    if x1 < x0 or y1 < y0:
        return
    draw = ImageDraw.Draw(img)
    draw.rectangle([x0, y0, x1, y1], fill=col)


def draw_line_px(img: Image.Image, x0: int, y0: int, x1: int, y1: int, col: RGBA, width: int = 1) -> None:
    draw = ImageDraw.Draw(img)
    draw.line([(x0, y0), (x1, y1)], fill=col, width=width)


def draw_circle_px(img: Image.Image, cx: int, cy: int, r: int, fill: Optional[RGBA], outline: Optional[RGBA] = None) -> None:
    draw = ImageDraw.Draw(img)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline)


def add_pixel_outline(img: Image.Image, outline_col: RGBA = OUTLINE_INDIGO) -> Image.Image:
    """Adds a crisp 1px 4-neighbor tinted outline around opaque pixels without #000000."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.uint8).copy()
    h, w = arr.shape[:2]
    op = arr[:, :, 3] >= 128
    pad = np.zeros((h + 2, w + 2), dtype=bool)
    pad[1:-1, 1:-1] = op
    near = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    ring = near & (~op)
    arr[ring] = np.array(outline_col, dtype=np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def enforce_crisp_alpha_and_no_black(img: Image.Image, fallback_outline: RGBA = OUTLINE_INDIGO) -> Image.Image:
    """Guarantees strict 0/255 pixel edges and zero pure-black (#000000) border pixels."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.uint8).copy()
    alpha = arr[:, :, 3]
    arr[alpha < 128, 3] = 0
    arr[alpha >= 128, 3] = 255
    op = arr[:, :, 3] == 255
    pure_black = op & (arr[:, :, 0] <= 4) & (arr[:, :, 1] <= 4) & (arr[:, :, 2] <= 4)
    arr[pure_black, :3] = np.array(fallback_outline[:3], dtype=np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def draw_ornate_plate(
    img: Image.Image,
    x: int,
    y: int,
    w: int,
    h: int,
    fill_top: RGBA = SLATE_MID,
    fill_bot: RGBA = SLATE_DEEP,
    border_outer: RGBA = OUTLINE_INDIGO,
    trim_dark: RGBA = GOLD_DARK,
    trim_mid: RGBA = GOLD_MID,
    trim_hi: RGBA = GOLD_SPEC,
    corner_gem: Optional[RGBA] = CYAN_LIGHT,
    chamfer: int = 2,
    glow_rim: Optional[RGBA] = None,
) -> None:
    """Renders a chamfered dark-fantasy obsidian-slate plate with gilded filigree corners."""
    px = img.load()
    iw, ih = img.size
    x1 = x + w - 1
    y1 = y + h - 1

    for yy in range(max(0, y), min(ih, y + h)):
        ry = yy - y
        t = ry / max(1.0, float(h - 1))
        base_col = _lerp_rgba(fill_top, fill_bot, t)
        for xx in range(max(0, x), min(iw, x + w)):
            rx = xx - x
            # Chamfered corners
            dist_corner = min(rx + ry, (w - 1 - rx) + ry, rx + (h - 1 - ry), (w - 1 - rx) + (h - 1 - ry))
            if dist_corner < chamfer:
                continue
            if dist_corner == chamfer or rx == 0 or rx == w - 1 or ry == 0 or ry == h - 1:
                px[xx, yy] = border_outer
            elif dist_corner == chamfer + 1 or rx == 1 or rx == w - 2 or ry == 1 or ry == h - 2:
                if glow_rim is not None:
                    px[xx, yy] = glow_rim if ry < h // 2 else trim_mid
                elif ry == 1:
                    px[xx, yy] = trim_hi if (chamfer + 2 <= rx <= w - chamfer - 3) else trim_mid
                elif ry == h - 2:
                    px[xx, yy] = trim_dark
                elif rx == 1:
                    px[xx, yy] = trim_mid
                else:
                    px[xx, yy] = trim_dark
            elif rx == 2 or rx == w - 3 or ry == 2 or ry == h - 3:
                if ry == 2:
                    px[xx, yy] = SLATE_RIM if glow_rim is None else glow_rim
                elif ry == h - 3:
                    px[xx, yy] = border_outer
                else:
                    px[xx, yy] = SLATE_DARK
            else:
                # Subtle micro-stone grain via deterministic Bayer threshold
                bval = BAYER_4X4[yy & 3][xx & 3]
                if bval == 0 and ry < h // 2:
                    px[xx, yy] = _lerp_rgba(base_col, SLATE_LIGHT, 0.16)
                elif bval == 15 and ry > h // 2:
                    px[xx, yy] = _lerp_rgba(base_col, border_outer, 0.18)
                else:
                    px[xx, yy] = base_col

    # Ornate L-shaped gilded corner brackets
    arm = min(7, w // 5, h // 3)
    if arm >= 3:
        for d in range(2, arm + 2):
            for bx, by, col in (
                (x + d, y + 1, trim_hi),
                (x + 1, y + d, trim_hi),
                (x1 - d, y + 1, trim_hi),
                (x1 - 1, y + d, trim_mid),
                (x + d, y1 - 1, trim_mid),
                (x + 1, y1 - d, trim_mid),
                (x1 - d, y1 - 1, trim_dark),
                (x1 - 1, y1 - d, trim_dark),
            ):
                set_px(img, bx, by, col)

    # Optional corner faceted crystal rivets
    if corner_gem is not None and w >= 24 and h >= 18:
        for gx, gy in ((x + 3, y + 3), (x1 - 3, y + 3), (x + 3, y1 - 3), (x1 - 3, y1 - 3)):
            set_px(img, gx, gy, corner_gem)
            set_px(img, gx - 1, gy, trim_mid)
            set_px(img, gx + 1, gy, trim_dark)
            set_px(img, gx, gy - 1, trim_hi)
            set_px(img, gx, gy + 1, trim_dark)


def draw_filigree_divider(
    img: Image.Image,
    cx: int,
    y: int,
    half_w: int,
    trim_mid: RGBA = GOLD_MID,
    trim_hi: RGBA = GOLD_SPEC,
    trim_dark: RGBA = GOLD_SHADOW,
    gem_col: RGBA = CYAN_LIGHT,
) -> None:
    for dx in range(-half_w, half_w + 1):
        ax = abs(dx)
        if ax <= 3:
            continue
        col = trim_hi if ax < half_w // 2 else (trim_mid if ax < (half_w * 4) // 5 else trim_dark)
        set_px(img, cx + dx, y, col)
        if ax < half_w - 4:
            set_px(img, cx + dx, y + 1, trim_dark)
        if ax in (half_w // 2, half_w - 3):
            set_px(img, cx + dx, y - 1, trim_hi)
            set_px(img, cx + dx, y + 1, trim_mid)
    # Center faceted diamond
    for dy in range(-2, 3):
        span = 2 - abs(dy)
        for dx in range(-span, span + 1):
            if abs(dx) + abs(dy) == 2:
                c = trim_hi if dy <= 0 else trim_dark
            elif dx == 0 and dy == -1:
                c = IVORY_BRIGHT
            else:
                c = gem_col
            set_px(img, cx + dx, y + dy, c)


def draw_blue_geode_crystal(img: Image.Image, cx: int, cy: int, scale: int = 1) -> None:
    """Hand-pixeled faceted Blue Geode crystal cluster (Exotic: The Returned emblem)."""
    # 15x17 pixel crystal matrix
    art = (
        ".......1.......",
        "......141......",
        ".....14531.....",
        "....1455321....",
        "..1.1454321.1..",
        ".1411443321131.",
        ".1531343221321.",
        "14531333221321.",
        "14421332221221.",
        "13321232211211.",
        ".132122211121..",
        ".122122111221..",
        "..1211111121...",
        "...11667611....",
        "....167761.....",
        ".....1661......",
        "......11.......",
    )
    pal = {
        "1": OUTLINE_INDIGO,
        "2": CYAN_SHADOW,
        "3": CYAN_DARK,
        "4": CYAN_MID,
        "5": CYAN_SPEC,
        "6": GOLD_MID,
        "7": GOLD_SPEC,
    }
    h = len(art)
    w = len(art[0])
    ox = cx - (w * scale) // 2
    oy = cy - (h * scale) // 2
    for ry, row in enumerate(art):
        for rx, ch in enumerate(row):
            if ch == ".":
                continue
            col = pal[ch]
            for sy in range(scale):
                for sx in range(scale):
                    set_px(img, ox + rx * scale + sx, oy + ry * scale + sy, col)


def _make_dither_vignette(
    w: int,
    h: int,
    stage: int,
    ramp: Tuple[RGBA, RGBA, RGBA, RGBA, RGBA],
    mode: str = "fire",
) -> Image.Image:
    """Renders 4-stage crisp Bayer-dithered Dragon Fire-Wash or RISE Celestial edge vignettes."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    # Outer border thickness expands across stages 0..3
    band = 0.14 + stage * 0.045
    for y in range(h):
        ny = abs((y + 0.5) / h - 0.5) * 2.0
        for x in range(w):
            nx = abs((x + 0.5) / w - 0.5) * 2.0
            edge = max(nx, ny)
            # Clear center for gameplay readability
            if edge < (1.0 - band * 1.45):
                continue
            angle = math.atan2(y - h * 0.5, x - w * 0.5)
            if mode == "fire":
                wave = 0.06 * math.sin(angle * 10.0 + stage * 1.3) + 0.03 * math.cos(angle * 23.0)
            else:
                wave = 0.05 * math.cos(angle * 8.0 - stage * 0.9) + 0.025 * math.sin(angle * 16.0)
            intensity = (edge + wave - (1.0 - band)) / max(0.01, band)
            if intensity <= 0.0:
                continue
            thresh = (BAYER_4X4[y & 3][x & 3] + 0.5) / 16.0
            if intensity >= thresh:
                if intensity > 1.12:
                    px[x, y] = ramp[0]
                elif intensity > 0.85:
                    px[x, y] = ramp[1]
                elif intensity > 0.55:
                    px[x, y] = ramp[2]
                elif intensity > 0.30:
                    px[x, y] = ramp[3]
                else:
                    px[x, y] = ramp[4]

    # Add crisp specular rune motes / ember sparks around inner perimeter
    rng_seed = 101 + stage * 37 + (0 if mode == "fire" else 500)
    for k in range(18 + stage * 6):
        ang = (k * 2.39996 + rng_seed * 0.17) % (2.0 * math.pi)
        rad_x = (0.40 + 0.07 * ((k * 7) % 3) / 2.0) * w
        rad_y = (0.39 + 0.08 * ((k * 5) % 3) / 2.0) * h
        sx = int(w * 0.5 + math.cos(ang) * rad_x)
        sy = int(h * 0.5 + math.sin(ang) * rad_y)
        if 2 <= sx < w - 2 and 2 <= sy < h - 2:
            set_px(img, sx, sy, ramp[4])
            set_px(img, sx - 1, sy, ramp[3])
            set_px(img, sx + 1, sy, ramp[3])
            set_px(img, sx, sy - 1, ramp[3])
            set_px(img, sx, sy + 1, ramp[2])
    return enforce_crisp_alpha_and_no_black(img)


# ---------------------------------------------------------------------------
# Hand-Pixeled 32x32 Speaker Medallions, Order Emblems, 24 Skills, 6 Relics
# ---------------------------------------------------------------------------

def _draw_bezel_32(ramp: Tuple[RGBA, RGBA, RGBA, RGBA, RGBA], gold_trim: bool = True) -> Image.Image:
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        32,
        32,
        fill_top=SLATE_DARK,
        fill_bot=OUTLINE_ESPRESSO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW if gold_trim else ramp[0],
        trim_mid=GOLD_MID if gold_trim else ramp[2],
        trim_hi=GOLD_SPEC if gold_trim else ramp[4],
        corner_gem=ramp[3],
        chamfer=2,
    )
    # Subtle inner radial aura ring
    for y in range(4, 28):
        for x in range(4, 28):
            d = math.hypot(x - 15.5, y - 15.5)
            if d < 9.5 and (BAYER_4X4[y & 3][x & 3] < int((1.0 - d / 10.0) * 10)):
                set_px(img, x, y, ramp[0])
    return img


def render_speaker_icon_28(speaker_id: str, ramp: Tuple[RGBA, RGBA, RGBA, RGBA, RGBA]) -> Image.Image:
    """Renders a 28x28 bespoke hand-pixeled speaker medallion emblem."""
    img = Image.new("RGBA", (28, 28), (0, 0, 0, 0))
    # Dark obsidian recessed octagon background
    for y in range(28):
        for x in range(28):
            dc = min(x + y, (27 - x) + y, x + (27 - y), (27 - x) + (27 - y))
            if dc < 4:
                continue
            if dc == 4 or x in (0, 27) or y in (0, 27):
                set_px(img, x, y, OUTLINE_INDIGO)
            elif dc == 5 or x in (1, 26) or y in (1, 26):
                set_px(img, x, y, GOLD_SPEC if y < 14 else GOLD_DARK)
            else:
                set_px(img, x, y, _lerp_rgba(SLATE_MID, OUTLINE_ESPRESSO, y / 27.0))

    icon = Image.new("RGBA", (28, 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(icon)

    if speaker_id == "narrator":
        draw_blue_geode_crystal(icon, 14, 14, scale=1)
    elif speaker_id == "guard":
        # Steel halberd + heater shield
        d.line([(6, 22), (20, 6)], fill=GOLD_DARK, width=2)
        d.polygon([(17, 5), (23, 5), (22, 12), (16, 10)], fill=STEEL_LIGHT)
        d.line([(17, 5), (23, 5)], fill=STEEL_SPEC)
        d.polygon([(8, 11), (18, 11), (18, 18), (13, 23), (8, 18)], fill=STEEL_MID)
        d.polygon([(10, 12), (13, 12), (13, 20), (10, 17)], fill=STEEL_SPEC)
        d.line([(13, 12), (13, 21)], fill=GOLD_MID)
    elif speaker_id == "captain":
        # Crimson-gold sword + radiant plume
        d.polygon([(13, 4), (15, 4), (16, 17), (12, 17)], fill=STEEL_SPEC)
        d.line([(14, 5), (14, 16)], fill=CRIMSON_LIGHT)
        d.rectangle([8, 16, 20, 18], fill=GOLD_LIGHT)
        d.rectangle([13, 19, 15, 23], fill=CRIMSON_MID)
        d.rectangle([12, 22, 16, 24], fill=GOLD_SPEC)
        # Crimson winged cape flourish behind hilt
        d.polygon([(6, 11), (11, 14), (8, 19)], fill=CRIMSON_MID)
        d.polygon([(22, 11), (17, 14), (20, 19)], fill=CRIMSON_DARK)
    elif speaker_id == "player":
        # Glowing Returned rune diamond + concentric cyan arc
        d.polygon([(14, 4), (22, 14), (14, 24), (6, 14)], fill=CYAN_DARK)
        d.polygon([(14, 7), (19, 14), (14, 21), (9, 14)], fill=CYAN_LIGHT)
        d.line([(14, 5), (14, 23)], fill=CYAN_SPEC, width=2)
        d.line([(9, 11), (19, 11)], fill=GOLD_SPEC)
        d.line([(9, 17), (19, 17)], fill=GOLD_MID)
    elif speaker_id == "returned_leader":
        # Veyra: Silver-cyan hooded cloak + astral clasp
        d.polygon([(14, 4), (22, 12), (23, 23), (5, 23), (6, 12)], fill=STEEL_DARK)
        d.polygon([(14, 5), (20, 12), (19, 22), (9, 22), (8, 12)], fill=CYAN_DARK)
        d.polygon([(14, 7), (18, 13), (14, 17), (10, 13)], fill=OUTLINE_INDIGO)
        d.point((12, 12), fill=CYAN_SPEC)
        d.point((16, 12), fill=CYAN_SPEC)
        d.rectangle([12, 18, 16, 20], fill=GOLD_SPEC)
        d.point((14, 19), fill=CYAN_SPEC)
        d.line([(14, 4), (6, 12)], fill=STEEL_SPEC)
        d.line([(14, 4), (22, 12)], fill=STEEL_LIGHT)
    elif speaker_id == "inner_voice":
        # Radiant 8-point celestial star
        d.line([(14, 4), (14, 24)], fill=GOLD_SPEC, width=2)
        d.line([(4, 14), (24, 14)], fill=GOLD_SPEC, width=2)
        d.line([(7, 7), (21, 21)], fill=GOLD_MID, width=1)
        d.line([(21, 7), (7, 21)], fill=GOLD_MID, width=1)
        d.polygon([(14, 8), (20, 14), (14, 20), (8, 14)], fill=GOLD_LIGHT)
        d.rectangle([12, 12, 16, 16], fill=IVORY_BRIGHT)
    elif speaker_id == "dragon":
        # Burning crimson dragon fang & fiery eye
        d.polygon([(7, 8), (16, 5), (22, 11), (20, 20), (14, 23), (9, 18)], fill=CRIMSON_DARK)
        d.polygon([(9, 9), (15, 7), (19, 12), (15, 19), (11, 16)], fill=CRIMSON_MID)
        # Curved ivory fangs
        d.polygon([(9, 15), (12, 23), (13, 16)], fill=IVORY_BRIGHT)
        d.polygon([(16, 15), (19, 22), (20, 14)], fill=AMBER_SPEC)
        # Burning gold slit eye
        d.rectangle([11, 10, 17, 12], fill=AMBER_SPEC)
        d.point((14, 11), fill=CRIMSON_SHADOW)
        # Ember horns
        d.line([(8, 8), (5, 4)], fill=AMBER_LIGHT, width=2)
        d.line([(18, 7), (22, 4)], fill=AMBER_LIGHT, width=2)
    else:
        # Blacksmith Korrin: Glowing forged anvil & sparks
        d.rectangle([6, 10, 21, 14], fill=STEEL_LIGHT)
        d.polygon([(4, 10), (7, 10), (7, 13)], fill=STEEL_SPEC)
        d.rectangle([10, 14, 18, 18], fill=STEEL_MID)
        d.rectangle([7, 18, 21, 22], fill=STEEL_DARK)
        d.line([(6, 10), (21, 10)], fill=STEEL_SPEC)
        # Glowing hot ingot & ember sparks above anvil
        d.rectangle([10, 8, 17, 10], fill=AMBER_LIGHT)
        d.line([(11, 8), (16, 8)], fill=AMBER_SPEC)
        for sx, sy in ((8, 5), (14, 4), (19, 6), (22, 8)):
            set_px(icon, sx, sy, GOLD_SPEC)

    icon_outlined = add_pixel_outline(icon, OUTLINE_INDIGO)
    img.alpha_composite(icon_outlined, (0, 0))
    return enforce_crisp_alpha_and_no_black(img)


def render_order_emblem_32(order_id: str) -> Image.Image:
    """Renders a bespoke 32x32 hand-pixeled Order Emblem."""
    ramp = ORDER_RAMPS[order_id]
    img = _draw_bezel_32(ramp, gold_trim=True)
    art = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)

    if order_id == "warrior":
        # Spiked kite shield + blazing greatsword bisecting vertically
        d.polygon([(8, 8), (23, 8), (24, 18), (16, 26), (7, 18)], fill=ramp[1])
        d.polygon([(10, 10), (16, 10), (16, 24), (9, 17)], fill=ramp[2])
        d.polygon([(16, 10), (22, 10), (22, 17), (16, 24)], fill=ramp[0])
        # Vertical greatsword
        d.polygon([(15, 4), (17, 4), (18, 20), (14, 20)], fill=STEEL_SPEC)
        d.line([(16, 5), (16, 19)], fill=ramp[4])
        d.rectangle([11, 19, 21, 21], fill=GOLD_LIGHT)
        d.rectangle([15, 22, 17, 26], fill=GOLD_MID)
        d.rectangle([14, 25, 18, 27], fill=ramp[4])
    elif order_id == "mage":
        # Astral staff + floating 4-point cyan star + orbital halo
        d.line([(9, 26), (17, 12)], fill=GOLD_MID, width=2)
        d.line([(10, 26), (17, 13)], fill=GOLD_SPEC, width=1)
        # Orbital ring
        d.arc([9, 5, 25, 19], 0, 360, fill=ramp[2], width=1)
        # 4-point star
        d.polygon([(17, 4), (19, 10), (25, 12), (19, 14), (17, 20), (15, 14), (9, 12), (15, 10)], fill=ramp[3])
        d.rectangle([16, 11, 18, 13], fill=ramp[4])
        for sx, sy in ((8, 9), (24, 7), (23, 21)):
            set_px(art, sx, sy, ramp[4])
    elif order_id == "ranger":
        # Recurve wind bow + fletched emerald arrow
        d.arc([5, 5, 22, 27], 275, 85, fill=GOLD_MID, width=3)
        d.arc([6, 6, 21, 26], 275, 85, fill=ramp[3], width=1)
        d.line([(13, 6), (13, 26)], fill=IVORY_MID, width=1)
        # Drawn arrow
        d.line([(8, 16), (25, 16)], fill=ramp[4], width=2)
        d.polygon([(22, 12), (27, 16), (22, 20)], fill=ramp[3])
        d.polygon([(24, 14), (27, 16), (24, 18)], fill=ramp[4])
        # Fletching
        d.line([(7, 13), (11, 16)], fill=GOLD_SPEC, width=1)
        d.line([(7, 19), (11, 16)], fill=GOLD_SPEC, width=1)
    elif order_id == "rogue":
        # Crimson crescent moon + crossed twin daggers
        d.ellipse([6, 5, 24, 23], fill=ramp[2])
        d.ellipse([10, 7, 25, 21], fill=(0, 0, 0, 0))
        # Twin crossed daggers
        d.line([(7, 24), (24, 7)], fill=STEEL_LIGHT, width=2)
        d.line([(8, 23), (24, 7)], fill=STEEL_SPEC, width=1)
        d.line([(24, 24), (7, 7)], fill=STEEL_MID, width=2)
        d.line([(23, 23), (8, 8)], fill=STEEL_SPEC, width=1)
        d.rectangle([7, 21, 11, 25], fill=ramp[3])
        d.rectangle([20, 21, 24, 25], fill=ramp[3])
        d.point((9, 23), fill=GOLD_SPEC)
        d.point((22, 23), fill=GOLD_SPEC)
    elif order_id == "druid":
        # Carved grove totem + lush emerald leaves
        d.rectangle([12, 8, 19, 26], fill=GOLD_DARK)
        d.rectangle([13, 9, 17, 25], fill=GOLD_MID)
        # Glowing spirit eyes on totem
        d.rectangle([13, 12, 14, 13], fill=ramp[4])
        d.rectangle([17, 12, 18, 13], fill=ramp[4])
        d.rectangle([14, 17, 17, 20], fill=ramp[3])
        # Flanking oak leaves & sprout crown
        d.polygon([(5, 13), (11, 9), (12, 16), (7, 18)], fill=ramp[2])
        d.polygon([(26, 13), (20, 9), (19, 16), (24, 18)], fill=ramp[3])
        d.polygon([(16, 4), (20, 9), (16, 11), (12, 9)], fill=ramp[4])
    else:
        # Mystic: Rift eye inside faceted amethyst diamond
        d.polygon([(16, 4), (27, 16), (16, 28), (5, 16)], fill=ramp[1])
        d.polygon([(16, 6), (24, 16), (16, 26), (8, 16)], fill=ramp[2])
        # All-seeing eye
        d.polygon([(8, 16), (16, 11), (24, 16), (16, 21)], fill=ramp[4])
        d.ellipse([13, 13, 19, 19], fill=ramp[0])
        d.rectangle([15, 14, 17, 18], fill=CYAN_SPEC)
        d.point((14, 14), fill=IVORY_BRIGHT)

    img.alpha_composite(add_pixel_outline(art, OUTLINE_INDIGO), (0, 0))
    return enforce_crisp_alpha_and_no_black(img)


def render_skill_icon_32(order_id: str, slot_idx: int) -> Image.Image:
    """Renders 1 of 24 distinct hand-pixeled 32x32 Class Skill Icons (6 Orders x 4 Skills)."""
    ramp = ORDER_RAMPS[order_id]
    img = _draw_bezel_32(ramp, gold_trim=(slot_idx == 3))
    art = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)

    if order_id == "warrior":
        if slot_idx == 0:
            # Q: Flame Cleave - diagonal greatsword + fiery crescent arc
            d.arc([4, 4, 27, 27], 210, 35, fill=ramp[2], width=4)
            d.arc([6, 6, 25, 25], 220, 25, fill=ramp[4], width=2)
            d.line([(7, 24), (23, 8)], fill=STEEL_SPEC, width=3)
            d.line([(9, 22), (24, 7)], fill=ramp[4], width=1)
            d.line([(7, 19), (13, 25)], fill=GOLD_SPEC, width=2)
            for sx, sy in ((22, 16), (25, 11), (14, 6)):
                set_px(art, sx, sy, ramp[4])
        elif slot_idx == 1:
            # E: Aegis Slam - plunging tower shield + shockwave ground arcs
            d.arc([4, 19, 27, 27], 0, 180, fill=ramp[3], width=2)
            d.arc([7, 21, 24, 27], 0, 180, fill=ramp[4], width=1)
            d.polygon([(10, 5), (22, 5), (22, 16), (16, 23), (10, 16)], fill=STEEL_MID)
            d.polygon([(12, 7), (16, 7), (16, 21), (12, 16)], fill=STEEL_SPEC)
            d.rectangle([15, 7, 17, 19], fill=GOLD_SPEC)
            d.rectangle([12, 11, 20, 13], fill=ramp[2])
        elif slot_idx == 2:
            # R: Warcry - golden warhorn + concentric sonic roar waves
            d.polygon([(6, 17), (14, 11), (17, 15), (9, 22)], fill=GOLD_MID)
            d.polygon([(13, 10), (18, 15), (15, 18), (11, 13)], fill=GOLD_SPEC)
            d.arc([13, 6, 24, 19], 290, 60, fill=ramp[2], width=2)
            d.arc([16, 4, 28, 22], 295, 65, fill=ramp[3], width=2)
            d.arc([19, 6, 29, 20], 310, 50, fill=ramp[4], width=1)
        else:
            # ULT: Solar Execution - radiant sun halo + descending blazing blade
            d.ellipse([6, 4, 26, 24], fill=ramp[1])
            d.ellipse([9, 7, 23, 21], fill=ramp[3])
            for ang in range(0, 360, 45):
                rx = int(16 + math.cos(math.radians(ang)) * 11)
                ry = int(14 + math.sin(math.radians(ang)) * 11)
                d.line([(16, 14), (rx, ry)], fill=ramp[4], width=1)
            d.polygon([(14, 5), (18, 5), (18, 21), (16, 27), (14, 21)], fill=IVORY_BRIGHT)
            d.rectangle([10, 11, 22, 13], fill=GOLD_SPEC)
    elif order_id == "mage":
        if slot_idx == 0:
            # Q: Arcane Bolt - diagonal astral spear bolt + twin spiral trail
            d.line([(6, 25), (21, 10)], fill=ramp[2], width=4)
            d.line([(8, 23), (23, 8)], fill=ramp[4], width=2)
            d.polygon([(19, 6), (26, 6), (26, 13)], fill=ramp[4])
            d.arc([6, 12, 18, 24], 40, 210, fill=ramp[3], width=1)
            for sx, sy in ((8, 17), (14, 11), (19, 20)):
                set_px(art, sx, sy, ramp[4])
        elif slot_idx == 1:
            # E: Frost Nova - crisp 6-point ice crystal burst
            d.line([(16, 4), (16, 28)], fill=ramp[3], width=2)
            d.line([(4, 16), (28, 16)], fill=ramp[3], width=2)
            d.line([(7, 7), (25, 25)], fill=ramp[2], width=2)
            d.line([(25, 7), (7, 25)], fill=ramp[2], width=2)
            d.polygon([(16, 9), (23, 16), (16, 23), (9, 16)], fill=ramp[4])
            d.rectangle([14, 14, 18, 18], fill=IVORY_BRIGHT)
        elif slot_idx == 2:
            # R: Blink Step - astral portal rift + phased runner silhouette
            d.ellipse([17, 6, 26, 26], fill=ramp[1], outline=ramp[4])
            d.ellipse([19, 9, 24, 23], fill=ramp[3])
            # Echo trail
            d.ellipse([7, 10, 12, 15], fill=ramp[2])
            d.rectangle([8, 15, 11, 22], fill=ramp[2])
            d.line([(12, 14), (21, 14)], fill=ramp[4], width=2)
            d.line([(10, 18), (19, 18)], fill=ramp[3], width=1)
        else:
            # ULT: Starfall - 3 blazing celestial meteors streaking down
            for mx, my, sz in ((10, 11, 3), (20, 9, 3), (15, 21, 4)):
                d.line([(mx - 5, my - 5), (mx, my)], fill=ramp[2], width=2)
                d.line([(mx - 3, my - 3), (mx, my)], fill=ramp[4], width=1)
                d.polygon([(mx, my - sz), (mx + sz, my), (mx, my + sz), (mx - sz, my)], fill=ramp[4])
                set_px(art, mx, my, GOLD_SPEC)
    elif order_id == "ranger":
        if slot_idx == 0:
            # Q: Gale Shot - emerald arrow slicing through swirling wind rings
            d.arc([7, 8, 22, 23], 30, 310, fill=ramp[2], width=2)
            d.line([(6, 24), (24, 7)], fill=ramp[3], width=2)
            d.line([(7, 23), (25, 6)], fill=ramp[4], width=1)
            d.polygon([(20, 6), (26, 6), (26, 12)], fill=ramp[4])
            d.line([(6, 20), (10, 24)], fill=GOLD_SPEC, width=2)
        elif slot_idx == 1:
            # E: Vine Snare - tangled emerald briar coil + thorns
            d.ellipse([6, 6, 26, 26], outline=ramp[2], width=3)
            d.ellipse([10, 10, 22, 22], outline=ramp[3], width=2)
            d.line([(8, 22), (24, 10)], fill=ramp[2], width=2)
            for tx, ty in ((9, 8), (23, 8), (24, 20), (10, 24), (16, 16)):
                d.rectangle([tx - 1, ty - 1, tx + 1, ty + 1], fill=ramp[4])
        elif slot_idx == 2:
            # R: Eagle Eye - sharp golden-emerald reticle eye
            d.polygon([(5, 16), (16, 8), (27, 16), (16, 24)], fill=ramp[2])
            d.polygon([(8, 16), (16, 10), (24, 16), (16, 22)], fill=ramp[4])
            d.ellipse([12, 12, 20, 20], fill=GOLD_MID)
            d.rectangle([15, 15, 17, 17], fill=OUTLINE_INDIGO)
            d.line([(16, 4), (16, 8)], fill=GOLD_SPEC)
            d.line([(16, 24), (16, 28)], fill=GOLD_SPEC)
            d.line([(4, 16), (8, 16)], fill=GOLD_SPEC)
            d.line([(24, 16), (28, 16)], fill=GOLD_SPEC)
        else:
            # ULT: Tempest Volley - 5 streaking arrows descending in fan formation
            for idx, (x0, x1) in enumerate(((10, 6), (13, 11), (16, 16), (19, 21), (22, 26))):
                col = ramp[4] if idx % 2 == 0 else ramp[3]
                d.line([(x0, 5), (x1, 24)], fill=col, width=1)
                d.polygon([(x1 - 1, 22), (x1 + 1, 22), (x1, 26)], fill=GOLD_SPEC)
            d.arc([6, 4, 26, 13], 180, 360, fill=ramp[2], width=2)
    elif order_id == "rogue":
        if slot_idx == 0:
            # Q: Shadow Step - crescent dash trail + crimson hooded strike
            d.arc([5, 6, 26, 26], 110, 320, fill=ramp[1], width=4)
            d.arc([7, 8, 24, 24], 120, 310, fill=ramp[3], width=2)
            d.polygon([(18, 7), (25, 14), (19, 21), (15, 14)], fill=STEEL_SPEC)
            d.point((20, 13), fill=ramp[4])
        elif slot_idx == 1:
            # E: Venom Fang - curved serrated crimson-venom fang + droplets
            d.polygon([(8, 24), (14, 10), (24, 6), (20, 17), (12, 25)], fill=STEEL_LIGHT)
            d.line([(14, 10), (24, 6)], fill=STEEL_SPEC, width=2)
            d.polygon([(14, 16), (20, 12), (18, 20)], fill=EMERALD_LIGHT)
            for dx, dy in ((22, 18), (24, 23), (18, 24)):
                d.rectangle([dx, dy, dx + 1, dy + 2], fill=EMERALD_SPEC)
        elif slot_idx == 2:
            # R: Smoke Veil - swirling dark smoke cloud + glowing crimson eyes
            for cx, cy, r, c in (
                (11, 18, 6, SLATE_MID),
                (21, 18, 6, SLATE_MID),
                (16, 13, 7, SLATE_LIGHT),
                (16, 20, 6, SLATE_RIM),
            ):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
            d.rectangle([11, 13, 14, 15], fill=ramp[3])
            d.rectangle([18, 13, 21, 15], fill=ramp[3])
            set_px(art, 12, 14, ramp[4])
            set_px(art, 19, 14, ramp[4])
        else:
            # ULT: Phantom Flurry - quadruple crimson cross-slashes
            d.line([(5, 8), (27, 24)], fill=ramp[2], width=3)
            d.line([(6, 8), (26, 23)], fill=ramp[4], width=1)
            d.line([(27, 8), (5, 24)], fill=ramp[2], width=3)
            d.line([(26, 8), (6, 23)], fill=ramp[4], width=1)
            d.line([(16, 4), (16, 28)], fill=STEEL_SPEC, width=2)
            d.line([(4, 16), (28, 16)], fill=ramp[3], width=1)
            d.rectangle([14, 14, 18, 18], fill=IVORY_BRIGHT)
    elif order_id == "druid":
        if slot_idx == 0:
            # Q: Thorn Lash - whipping thorny emerald tendril S-curve
            pts = [(6, 24), (11, 20), (14, 13), (20, 10), (25, 7)]
            for i in range(len(pts) - 1):
                d.line([pts[i], pts[i + 1]], fill=ramp[2], width=3)
                d.line([pts[i], pts[i + 1]], fill=ramp[4], width=1)
            for tx, ty in ((9, 17), (16, 16), (17, 8), (23, 12)):
                d.polygon([(tx, ty - 2), (tx + 2, ty + 1), (tx - 2, ty + 1)], fill=GOLD_SPEC)
        elif slot_idx == 1:
            # E: Wild Mend - blooming emerald-gold life orb & leaf cradle
            d.ellipse([9, 9, 23, 23], fill=ramp[2])
            d.ellipse([11, 11, 21, 21], fill=ramp[4])
            d.rectangle([14, 12, 18, 20], fill=IVORY_BRIGHT)
            d.rectangle([12, 14, 20, 18], fill=IVORY_BRIGHT)
            d.polygon([(6, 20), (12, 22), (14, 26), (7, 25)], fill=ramp[3])
            d.polygon([(26, 20), (20, 22), (18, 26), (25, 25)], fill=ramp[3])
        elif slot_idx == 2:
            # R: Bear Form - spirit bear paw / ferocious beast crest
            d.ellipse([9, 14, 23, 25], fill=GOLD_MID)
            d.ellipse([11, 16, 21, 23], fill=ramp[3])
            for cx, cy in ((8, 11), (13, 7), (19, 7), (24, 11)):
                d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=GOLD_LIGHT)
                set_px(art, cx, cy - 2, ramp[4])
        else:
            # ULT: Worldtree Bloom - glowing ancient golden-emerald Worldtree
            d.rectangle([14, 16, 18, 26], fill=GOLD_DARK)
            d.line([(15, 16), (15, 25)], fill=GOLD_LIGHT)
            d.line([(14, 25), (9, 27)], fill=GOLD_MID, width=2)
            d.line([(18, 25), (23, 27)], fill=GOLD_MID, width=2)
            for cx, cy, r, c in (
                (16, 11, 7, ramp[2]),
                (10, 14, 5, ramp[2]),
                (22, 14, 5, ramp[3]),
                (16, 9, 5, ramp[4]),
            ):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
            for bx, by in ((11, 11), (16, 7), (21, 12), (15, 14)):
                set_px(art, bx, by, GOLD_SPEC)
    else:
        if slot_idx == 0:
            # Q: Rift Bolt - jagged amethyst rift lightning lance
            pts = [(6, 25), (12, 18), (11, 15), (19, 12), (18, 9), (25, 6)]
            for i in range(len(pts) - 1):
                d.line([pts[i], pts[i + 1]], fill=ramp[2], width=3)
                d.line([pts[i], pts[i + 1]], fill=ramp[4], width=1)
            d.polygon([(21, 5), (26, 5), (26, 10)], fill=CYAN_SPEC)
        elif slot_idx == 1:
            # E: Soul Tether - twin spirit orbs linked by arcane energy chain
            d.line([(9, 22), (23, 10)], fill=ramp[3], width=2)
            d.line([(10, 21), (22, 11)], fill=CYAN_SPEC, width=1)
            d.ellipse([5, 17, 13, 25], fill=ramp[2], outline=ramp[4])
            d.ellipse([19, 6, 27, 14], fill=CYAN_MID, outline=CYAN_SPEC)
            d.rectangle([8, 20, 10, 22], fill=IVORY_BRIGHT)
            d.rectangle([22, 9, 24, 11], fill=IVORY_BRIGHT)
        elif slot_idx == 2:
            # R: Gravity Well - swirling concentric singularity vortex
            d.arc([4, 4, 28, 28], 10, 240, fill=ramp[2], width=3)
            d.arc([7, 7, 25, 25], 120, 350, fill=ramp[3], width=2)
            d.arc([10, 10, 22, 22], 220, 90, fill=ramp[4], width=2)
            d.ellipse([13, 13, 19, 19], fill=OUTLINE_INDIGO, outline=CYAN_SPEC)
            set_px(art, 16, 16, ramp[4])
        else:
            # ULT: Eclipse Collapse - eclipsed void sun + radiant violet-gold corona
            d.ellipse([5, 5, 27, 27], fill=ramp[2])
            d.ellipse([7, 7, 25, 25], fill=GOLD_SPEC)
            d.ellipse([9, 9, 23, 23], fill=OUTLINE_INDIGO)
            d.line([(4, 16), (28, 16)], fill=ramp[4], width=1)
            d.line([(16, 4), (16, 28)], fill=ramp[4], width=1)
            d.arc([8, 8, 24, 24], 200, 340, fill=CYAN_SPEC, width=2)

    img.alpha_composite(add_pixel_outline(art, OUTLINE_INDIGO), (0, 0))
    return enforce_crisp_alpha_and_no_black(img)


def render_weapon_relic_48(order_id: str) -> Image.Image:
    """Renders a 48x48 hand-pixeled Starter Weapon Relic inside an ornate frame."""
    ramp = ORDER_RAMPS[order_id]
    img = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        48,
        48,
        fill_top=SLATE_MID,
        fill_bot=OUTLINE_ESPRESSO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=ramp[3],
        chamfer=3,
    )
    # Recessed pedestal glow
    for y in range(6, 42):
        for x in range(6, 42):
            dist = math.hypot(x - 23.5, y - 23.5)
            if dist < 15.0 and BAYER_4X4[y & 3][x & 3] < int((1.0 - dist / 15.5) * 10):
                set_px(img, x, y, ramp[0])

    art = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)

    if order_id == "warrior":
        # Vanguard Greatsword
        d.polygon([(38, 7), (41, 10), (21, 30), (18, 27)], fill=STEEL_SPEC)
        d.polygon([(36, 9), (39, 12), (21, 30), (19, 28)], fill=STEEL_MID)
        d.line([(22, 26), (37, 11)], fill=ramp[3], width=2)
        d.line([(13, 23), (25, 35)], fill=GOLD_LIGHT, width=3)
        d.line([(14, 24), (24, 34)], fill=GOLD_SPEC, width=1)
        d.line([(10, 38), (18, 30)], fill=ramp[1], width=3)
        d.rectangle([8, 36, 12, 40], fill=GOLD_SPEC)
        d.point((10, 38), fill=ramp[3])
    elif order_id == "mage":
        # Archivist Runestaff
        d.line([(10, 39), (31, 18)], fill=GOLD_DARK, width=3)
        d.line([(11, 38), (30, 19)], fill=GOLD_MID, width=1)
        # Ornate crescent cradle + floating cyan crystal
        d.arc([24, 7, 41, 24], 40, 250, fill=GOLD_LIGHT, width=3)
        d.polygon([(34, 8), (39, 14), (34, 20), (29, 14)], fill=ramp[3])
        d.polygon([(34, 10), (37, 14), (34, 18), (31, 14)], fill=ramp[4])
        for sx, sy in ((26, 9), (40, 21), (22, 16)):
            set_px(art, sx, sy, ramp[4])
    elif order_id == "ranger":
        # Old-Road Recurve Longbow
        d.arc([9, 6, 36, 42], 270, 90, fill=GOLD_MID, width=4)
        d.arc([11, 8, 34, 40], 270, 90, fill=ramp[3], width=2)
        d.line([(21, 8), (21, 40)], fill=IVORY_MID, width=1)
        d.line([(12, 24), (39, 24)], fill=GOLD_SPEC, width=2)
        d.polygon([(35, 19), (41, 24), (35, 29)], fill=ramp[3])
        d.polygon([(37, 21), (41, 24), (37, 27)], fill=ramp[4])
        d.line([(11, 20), (16, 24)], fill=ramp[4], width=2)
        d.line([(11, 28), (16, 24)], fill=ramp[4], width=2)
    elif order_id == "rogue":
        # Nightblade Twin Daggers
        d.line([(10, 36), (36, 10)], fill=STEEL_LIGHT, width=3)
        d.line([(12, 34), (37, 9)], fill=STEEL_SPEC, width=1)
        d.line([(12, 28), (19, 35)], fill=GOLD_LIGHT, width=2)
        d.rectangle([8, 34, 13, 39], fill=ramp[2])
        d.line([(38, 36), (12, 10)], fill=STEEL_MID, width=3)
        d.line([(36, 34), (11, 9)], fill=STEEL_SPEC, width=1)
        d.line([(29, 35), (36, 28)], fill=GOLD_LIGHT, width=2)
        d.rectangle([35, 34, 40, 39], fill=ramp[2])
        d.point((24, 24), fill=ramp[4])
    elif order_id == "druid":
        # Heartwood Grove Totem
        d.rectangle([17, 11, 31, 39], fill=GOLD_DARK)
        d.rectangle([19, 12, 28, 38], fill=GOLD_MID)
        d.polygon([(24, 6), (31, 13), (24, 16), (17, 13)], fill=ramp[3])
        d.ellipse([20, 20, 28, 28], fill=ramp[2], outline=ramp[4])
        d.rectangle([23, 23, 25, 25], fill=IVORY_BRIGHT)
        d.polygon([(9, 22), (17, 17), (17, 27), (11, 29)], fill=ramp[2])
        d.polygon([(39, 22), (31, 17), (31, 27), (37, 29)], fill=ramp[3])
    else:
        # Returned Rift Focus (amethyst octagram + astrolabe)
        d.ellipse([9, 9, 39, 39], outline=GOLD_LIGHT, width=2)
        d.ellipse([13, 13, 35, 35], outline=ramp[3], width=1)
        d.polygon([(24, 8), (34, 24), (24, 40), (14, 24)], fill=ramp[2])
        d.polygon([(24, 12), (31, 24), (24, 36), (17, 24)], fill=ramp[4])
        d.ellipse([21, 21, 27, 27], fill=CYAN_SPEC)
        d.line([(8, 24), (14, 24)], fill=GOLD_SPEC, width=2)
        d.line([(34, 24), (40, 24)], fill=GOLD_SPEC, width=2)

    img.alpha_composite(add_pixel_outline(art, OUTLINE_INDIGO), (0, 0))
    return enforce_crisp_alpha_and_no_black(img)


# ---------------------------------------------------------------------------
# Pack 1: Pre-Game Sanctuary Menu Pack (U+E200..U+E20F)
# ---------------------------------------------------------------------------

def _render_sanctuary_crest_banner() -> Image.Image:
    """256x64 ornate pixel-art Blue Geode emblem + brushed gold & slate crest."""
    img = Image.new("RGBA", (256, 64), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        6,
        6,
        244,
        52,
        fill_top=SLATE_MID,
        fill_bot=SLATE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_LIGHT,
        chamfer=4,
    )
    # Ornamental crown wings at top center & bottom center
    d = ImageDraw.Draw(img)
    d.polygon([(112, 6), (128, 1), (144, 6)], fill=GOLD_MID, outline=OUTLINE_INDIGO)
    d.polygon([(118, 6), (128, 3), (138, 6)], fill=GOLD_SPEC)
    d.polygon([(116, 58), (128, 62), (140, 58)], fill=GOLD_DARK, outline=OUTLINE_INDIGO)

    # Flanking Blue Geode crystal clusters
    draw_blue_geode_crystal(img, 30, 32, scale=2)
    draw_blue_geode_crystal(img, 226, 32, scale=2)

    # Crisp title typography: EXOTIC: THE RETURNED
    draw_text_centered(
        img,
        128,
        14,
        "EXOTIC",
        GOLD_SPEC,
        color_bottom=GOLD_MID,
        shadow=OUTLINE_INDIGO,
        font_size="5x7",
        scale=2,
        tracking=2,
    )
    draw_filigree_divider(img, 128, 33, 66, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_text_centered(
        img,
        128,
        40,
        "THE RETURNED",
        CYAN_SPEC,
        color_bottom=CYAN_LIGHT,
        shadow=OUTLINE_INDIGO,
        font_size="5x7",
        scale=1,
        tracking=2,
    )
    return enforce_crisp_alpha_and_no_black(img)


def _render_menu_button(label: str, subtitle: str, hover: bool) -> Image.Image:
    """208x36 sculpted Sanctuary menu button (idle obsidian-gold vs hover cyan-gilded)."""
    img = Image.new("RGBA", (208, 36), (0, 0, 0, 0))
    if hover:
        draw_ornate_plate(
            img,
            0,
            0,
            208,
            36,
            fill_top=(38, 58, 86, 255),
            fill_bot=(24, 34, 54, 255),
            border_outer=OUTLINE_INDIGO,
            trim_dark=CYAN_DARK,
            trim_mid=GOLD_LIGHT,
            trim_hi=GOLD_SPEC,
            corner_gem=CYAN_SPEC,
            chamfer=3,
            glow_rim=CYAN_LIGHT,
        )
        # Active chevron indicators on left and right
        d = ImageDraw.Draw(img)
        d.polygon([(10, 12), (18, 18), (10, 24), (13, 18)], fill=CYAN_SPEC, outline=OUTLINE_INDIGO)
        d.polygon([(198, 12), (190, 18), (198, 24), (195, 18)], fill=CYAN_SPEC, outline=OUTLINE_INDIGO)
        # Luminous top accent strip
        d.line([(20, 2), (188, 2)], fill=CYAN_SPEC)
        draw_text_centered(img, 104, 10, label, GOLD_SPEC, color_bottom=IVORY_BRIGHT, font_size="5x7", scale=1, tracking=1)
        draw_text_centered(img, 104, 22, subtitle, CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    else:
        draw_ornate_plate(
            img,
            0,
            0,
            208,
            36,
            fill_top=SLATE_MID,
            fill_bot=SLATE_DEEP,
            border_outer=OUTLINE_INDIGO,
            trim_dark=GOLD_SHADOW,
            trim_mid=GOLD_MID,
            trim_hi=GOLD_LIGHT,
            corner_gem=GOLD_SPEC,
            chamfer=3,
        )
        # Subtle diamond pip on left and right
        for px_c in (14, 194):
            set_px(img, px_c, 16, GOLD_SPEC)
            set_px(img, px_c - 1, 17, GOLD_MID)
            set_px(img, px_c + 1, 17, GOLD_MID)
            set_px(img, px_c, 17, CYAN_MID)
            set_px(img, px_c, 18, GOLD_DARK)
        draw_text_centered(img, 104, 10, label, IVORY_BRIGHT, color_bottom=IVORY_MID, font_size="5x7", scale=1, tracking=1)
        draw_text_centered(img, 104, 22, subtitle, GOLD_LIGHT, font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_podium_plaque() -> Image.Image:
    """224x44 carved sanctuary stone dais nameplate (U+E20E)."""
    img = Image.new("RGBA", (224, 44), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        4,
        2,
        216,
        40,
        fill_top=STONE_MID,
        fill_bot=STONE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_LIGHT,
        chamfer=4,
    )
    # Stone pedestal chisel notches along bottom
    for bx in range(20, 204, 18):
        fill_rect(img, bx, 38, bx + 6, 40, STONE_LIGHT)
        fill_rect(img, bx + 1, 39, bx + 5, 40, OUTLINE_INDIGO)
    draw_text_centered(img, 112, 9, "SANCTUARY DAIS", GOLD_SPEC, color_bottom=GOLD_MID, font_size="5x7", scale=1, tracking=2)
    draw_filigree_divider(img, 112, 21, 56, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_text_centered(img, 112, 28, "ORDER YET ENTROPY - AWAKEN", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_entering_banner() -> Image.Image:
    """256x56 'ENTERING JOURNEY...' astral veil transition banner (U+E205)."""
    img = Image.new("RGBA", (256, 56), (0, 0, 0, 0))
    # Tapered astral ribbon
    draw_ornate_plate(
        img,
        8,
        6,
        240,
        44,
        fill_top=(28, 42, 68, 255),
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=CYAN_DARK,
        trim_mid=CYAN_MID,
        trim_hi=CYAN_SPEC,
        corner_gem=GOLD_SPEC,
        chamfer=5,
        glow_rim=CYAN_LIGHT,
    )
    # Starfield pixel motes
    for sx, sy in ((22, 16), (34, 38), (44, 22), (212, 18), (226, 36), (236, 20)):
        set_px(img, sx, sy, CYAN_SPEC)
        set_px(img, sx - 1, sy, CYAN_MID)
        set_px(img, sx + 1, sy, CYAN_MID)
    draw_text_centered(img, 128, 16, "ENTERING JOURNEY...", CYAN_SPEC, color_bottom=GOLD_SPEC, font_size="5x7", scale=1, tracking=2)
    draw_filigree_divider(img, 128, 30, 74, CYAN_MID, CYAN_SPEC, CYAN_DARK, GOLD_SPEC)
    draw_text_centered(img, 128, 37, "THE VEIL OF THE RETURNED OPENS", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_letterbox_veil() -> Image.Image:
    """256x144 astral sanctuary transition letterbox frame (U+E20F)."""
    img = Image.new("RGBA", (256, 144), (0, 0, 0, 0))
    # Top and bottom 24px gilded obsidian cinema bars
    fill_rect(img, 0, 0, 255, 21, SLATE_DEEP)
    fill_rect(img, 0, 122, 255, 143, SLATE_DEEP)
    draw_line_px(img, 0, 22, 255, 22, GOLD_MID)
    draw_line_px(img, 0, 23, 255, 23, CYAN_SPEC)
    draw_line_px(img, 0, 121, 255, 121, GOLD_MID)
    draw_line_px(img, 0, 120, 255, 120, CYAN_SPEC)
    draw_filigree_divider(img, 128, 11, 70, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_filigree_divider(img, 128, 133, 70, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    return enforce_crisp_alpha_and_no_black(img)


def _render_small_sanctuary_extras() -> Dict[str, Image.Image]:
    extras: Dict[str, Image.Image] = {}
    extras["card_active.png"] = _render_menu_button("ACTIVE SLOT", "CONTINUE JOURNEY", hover=True)
    extras["card_idle.png"] = _render_menu_button("EMPTY SLOT", "NEW CHRONICLE", hover=False)

    kb = Image.new("RGBA", (240, 20), (0, 0, 0, 0))
    draw_ornate_plate(kb, 0, 0, 240, 20, SLATE_MID, SLATE_DEEP, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, None, chamfer=2)
    draw_text_centered(kb, 120, 7, "[W/S] SELECT  |  [CLICK] CONFIRM  |  [ESC] BACK", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    extras["keybind_hints.png"] = enforce_crisp_alpha_and_no_black(kb)

    tc = Image.new("RGBA", (240, 18), (0, 0, 0, 0))
    draw_ornate_plate(tc, 0, 0, 240, 18, SLATE_MID, SLATE_DEEP, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, None, chamfer=2)
    draw_text_centered(tc, 120, 6, "SANCTUARY OF THE RETURNED  -  PHASE I", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    extras["top_compass_bar.png"] = enforce_crisp_alpha_and_no_black(tc)
    return extras


def generate_pregame_sanctuary_pack(out_dir: Path) -> Dict[str, Any]:
    """Builds Pack 1: exotic_pregame_sanctuary_menu_pack."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "assets/exotic/textures/font/start_v3"
    tex_dir.mkdir(parents=True, exist_ok=True)
    btn_dir = out_dir / "buttons"
    btn_dir.mkdir(parents=True, exist_ok=True)

    crest = _render_sanctuary_crest_banner()
    pp.save_compressed_png(crest, out_dir / "sanctuary_crest_banner.png", allow_lossy_quantize=False)
    pp.save_compressed_png(crest, tex_dir / "crest_banner.png", allow_lossy_quantize=False)

    btn_specs = (
        ("btn_begin_path", "BEGIN JOURNEY", "ENTER FRONTIER CITADEL", 0xE206, 0xE207),
        ("btn_chronicle_profiles", "CHRONICLE PROFILES", "LOAD OR CREATE HERO", 0xE208, 0xE209),
        ("btn_codex_returned", "CODEX OF THE RETURNED", "LORE & SIX ORDERS", 0xE20A, 0xE20B),
        ("btn_preferences", "UI & AUDIO PREFERENCES", "HUD MODE & VOLUME", 0xE20C, 0xE20D),
    )

    btn_pairs: List[Tuple[str, Image.Image, Image.Image]] = []
    for slug, label, sub, _c_idle, _c_hov in btn_specs:
        im_idle = _render_menu_button(label, sub, hover=False)
        im_hov = _render_menu_button(label, sub, hover=True)
        pp.save_compressed_png(im_idle, tex_dir / f"{slug}_idle.png", allow_lossy_quantize=False)
        pp.save_compressed_png(im_hov, tex_dir / f"{slug}_hover.png", allow_lossy_quantize=False)
        pp.save_compressed_png(im_idle, btn_dir / f"{slug}_idle.png", allow_lossy_quantize=False)
        pp.save_compressed_png(im_hov, btn_dir / f"{slug}_hover.png", allow_lossy_quantize=False)
        btn_pairs.append((label, im_idle, im_hov))

    # Composite sheet: menu_buttons_idle_hover.png
    btn_sheet = Image.new("RGBA", (452, 198), SLATE_DEEP)
    draw_ornate_plate(btn_sheet, 2, 2, 448, 194, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    draw_text_centered(btn_sheet, 118, 10, "IDLE STATE (OBSIDIAN & GOLD)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(btn_sheet, 336, 10, "HOVER STATE (RETURNED CYAN)", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    for idx, (_lbl, im_idle, im_hov) in enumerate(btn_pairs):
        by = 22 + idx * 42
        btn_sheet.alpha_composite(im_idle, (14, by))
        btn_sheet.alpha_composite(im_hov, (230, by))
    btn_sheet = enforce_crisp_alpha_and_no_black(btn_sheet)
    pp.save_compressed_png(btn_sheet, out_dir / "menu_buttons_idle_hover.png", allow_lossy_quantize=False)

    plaque = _render_podium_plaque()
    entering = _render_entering_banner()
    veil = _render_letterbox_veil()
    pp.save_compressed_png(plaque, tex_dir / "podium_plaque.png", allow_lossy_quantize=False)
    pp.save_compressed_png(entering, tex_dir / "entering_banner.png", allow_lossy_quantize=False)
    pp.save_compressed_png(veil, tex_dir / "letterbox_bars_v3.png", allow_lossy_quantize=False)

    extras = _render_small_sanctuary_extras()
    for fname, im in extras.items():
        pp.save_compressed_png(im, tex_dir / fname, allow_lossy_quantize=False)

    # Composite sheet: podium_plaque_and_transition.png
    pt_sheet = Image.new("RGBA", (300, 178), SLATE_DEEP)
    draw_ornate_plate(pt_sheet, 2, 2, 296, 174, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    draw_text_centered(pt_sheet, 150, 10, "SANCTUARY PODIUM PLAQUE (U+E20E)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    pt_sheet.alpha_composite(plaque, (38, 22))
    draw_filigree_divider(pt_sheet, 150, 76, 110, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_text_centered(pt_sheet, 150, 86, "ASTRAL TRANSITION VEIL (U+E205 / U+E20F)", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    pt_sheet.alpha_composite(entering, (22, 98))
    draw_text_centered(pt_sheet, 150, 160, "PHASE 1 PRE-GAME SANCTUARY ASSETS", IVORY_MID, font_size="3x5", scale=1, tracking=1)
    pt_sheet = enforce_crisp_alpha_and_no_black(pt_sheet)
    pp.save_compressed_png(pt_sheet, out_dir / "podium_plaque_and_transition.png", allow_lossy_quantize=False)

    # Preview Showcase Board (2x nearest upscale for razor-crisp readability)
    board = Image.new("RGBA", (540, 324), OUTLINE_INDIGO)
    draw_ornate_plate(board, 4, 4, 532, 316, (20, 26, 40, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    # Subtle starfield background grid
    for gx in range(16, 524, 24):
        draw_line_px(board, gx, 16, gx, 308, (26, 33, 50, 255))
    for gy in range(16, 308, 24):
        draw_line_px(board, 16, gy, 524, gy, (26, 33, 50, 255))

    draw_text_centered(board, 270, 12, "EXOTIC: THE RETURNED - PRE-GAME SANCTUARY MENU PACK", GOLD_SPEC, font_size="5x7", scale=1, tracking=1)
    # Left column: Sanctuary Menu Rail mockup
    board.alpha_composite(crest, (18, 28))
    # Show Begin Journey in HOVER state, rest in IDLE state
    board.alpha_composite(btn_pairs[0][2], (42, 98))
    board.alpha_composite(btn_pairs[1][1], (42, 140))
    board.alpha_composite(btn_pairs[2][1], (42, 182))
    board.alpha_composite(btn_pairs[3][1], (42, 224))
    board.alpha_composite(extras["keybind_hints.png"], (26, 268))
    draw_text_centered(board, 146, 296, "LEFT MENU RAIL (U+E200, U+E206..E20D)", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)

    # Right column: Hover State Showcase + Podium Plaque + Entering Veil
    draw_text_centered(board, 404, 30, "HOVER STATES & TRANSITION VEILS", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    board.alpha_composite(btn_pairs[1][2], (300, 42))
    board.alpha_composite(btn_pairs[2][2], (300, 84))
    board.alpha_composite(btn_pairs[3][2], (300, 126))
    board.alpha_composite(plaque, (292, 174))
    board.alpha_composite(entering, (276, 226))
    draw_text_centered(board, 404, 296, "PODIUM PLAQUE (U+E20E) & VEIL (U+E205)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)

    preview_2x = enforce_crisp_alpha_and_no_black(board).resize((board.width * 2, board.height * 2), Image.Resampling.NEAREST)
    preview_path = out_dir / "exotic_pregame_sanctuary_menu_pack_preview.png"
    pp.save_compressed_png(preview_2x, preview_path, allow_lossy_quantize=False)

    return {
        "pack_id": "exotic_pregame_sanctuary_menu_pack",
        "dir": str(out_dir),
        "preview": str(preview_path),
        "tex_dir": str(tex_dir),
        "pua_range": "U+E200..U+E20F",
    }


# ---------------------------------------------------------------------------
# Pack 2: Cinematic HUD, 8 Speaker Crests, 800x600 Dialog Frame & Frontier HUD
# ---------------------------------------------------------------------------

def _render_centered_dialogue_plate() -> Image.Image:
    """360x44 centered pixel dialogue plate (U+E161)."""
    img = Image.new("RGBA", (360, 44), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        2,
        2,
        356,
        40,
        fill_top=(26, 32, 48, 255),
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_LIGHT,
        chamfer=4,
    )
    # Center top accent ornament
    draw_filigree_divider(img, 180, 4, 48, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_SPEC)
    draw_filigree_divider(img, 180, 39, 48, GOLD_DARK, GOLD_MID, GOLD_SHADOW, CYAN_MID)
    return enforce_crisp_alpha_and_no_black(img)


def _render_speaker_crest(spec: Dict[str, Any]) -> Image.Image:
    """144x44 speaker portrait crest (U+E164..U+E16B)."""
    ramp = spec["ramp"]
    img = Image.new("RGBA", (144, 44), (0, 0, 0, 0))
    # Right nameplate wing
    draw_ornate_plate(
        img,
        26,
        6,
        116,
        32,
        fill_top=SLATE_MID,
        fill_bot=SLATE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=ramp[0],
        trim_mid=ramp[2],
        trim_hi=GOLD_SPEC,
        corner_gem=ramp[3],
        chamfer=3,
    )
    # Left circular/octagonal 28x28 portrait medallion socket
    draw_ornate_plate(
        img,
        2,
        4,
        36,
        36,
        fill_top=ramp[1],
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=None,
        chamfer=4,
    )
    med = render_speaker_icon_28(spec["id"], ramp)
    img.alpha_composite(med, (6, 8))

    # Speaker name + subtitle inside nameplate (x=42..138)
    name_txt = spec["name"]
    use_small = measure_text(name_txt, font_size="5x7", scale=1, tracking=1) > 94
    if use_small:
        draw_text(img, 42, 13, name_txt, GOLD_SPEC, color_bottom=IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    else:
        draw_text(img, 42, 12, name_txt, GOLD_SPEC, color_bottom=IVORY_BRIGHT, font_size="5x7", scale=1, tracking=1)
    draw_line_px(img, 42, 23, 132, 23, ramp[2])
    draw_text(img, 42, 26, spec["role"], ramp[4], font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_exotic_dialog_frame_800x600() -> Image.Image:
    """800x600 ornate HexoDialogues RPG frame with exact transparent 224x340 portrait well at (64,136)."""
    # Render at 2x pixel density (400x300 crisp pixel art scaled 2x -> 800x600)
    # so every filigree border, chamfer, and rivet looks boldly pixel-crafted and razor sharp!
    w2, h2 = 400, 300
    base = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))

    # Outer ornate window frame (x=8..391, y=8..291 -> 16..783, 16..583 at 800x600)
    draw_ornate_plate(
        base,
        8,
        8,
        384,
        284,
        fill_top=SLATE_MID,
        fill_bot=SLATE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_SPEC,
        chamfer=6,
    )
    # Secondary inner architectural border frame
    draw_ornate_plate(
        base,
        16,
        14,
        368,
        272,
        fill_top=(28, 34, 50, 255),
        fill_bot=(18, 22, 34, 255),
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_DARK,
        trim_hi=GOLD_LIGHT,
        corner_gem=None,
        chamfer=4,
    )

    # Gold-filigreed header bar at (106, 40) in 800x600 -> (53, 20), width 294, height 34
    draw_ornate_plate(
        base,
        53,
        20,
        294,
        34,
        fill_top=(34, 42, 64, 255),
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_SPEC,
        chamfer=4,
        glow_rim=GOLD_LIGHT,
    )
    draw_blue_geode_crystal(base, 72, 37, scale=1)
    draw_blue_geode_crystal(base, 328, 37, scale=1)
    draw_filigree_divider(base, 200, 48, 86, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)

    # Outer bezel around exact 3D Portrait Well: (64, 136) size 224x340 -> (32, 68) size 112x170
    draw_ornate_plate(
        base,
        28,
        64,
        120,
        178,
        fill_top=GOLD_MID,
        fill_bot=GOLD_SHADOW,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_LIGHT,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_SPEC,
        chamfer=3,
    )
    # 1px recessed inner rim around cutout
    fill_rect(base, 31, 67, 144, 238, OUTLINE_INDIGO)

    # Text Panel at (304, 136) size 432x340 -> (152, 68) size 216x170 with aligned outer matte bezel
    draw_ornate_plate(
        base,
        149,
        64,
        222,
        178,
        fill_top=GOLD_MID,
        fill_bot=GOLD_SHADOW,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_LIGHT,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_SPEC,
        chamfer=3,
    )
    draw_ornate_plate(
        base,
        152,
        68,
        216,
        170,
        fill_top=VELLUM_MID,
        fill_bot=VELLUM_DARK,
        border_outer=OUTLINE_ESPRESSO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=GOLD_SPEC,
        chamfer=3,
    )
    # Subtle parchment horizontal rule ornament inside text panel
    draw_filigree_divider(base, 260, 80, 74, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_filigree_divider(base, 260, 226, 74, GOLD_DARK, GOLD_MID, GOLD_SHADOW, GOLD_SPEC)

    # Bottom dialogue interaction bar (y=246..274 -> 492..548)
    draw_ornate_plate(
        base,
        28,
        248,
        340,
        26,
        fill_top=SLATE_DARK,
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_LIGHT,
        corner_gem=CYAN_LIGHT,
        chamfer=3,
    )
    draw_text_centered(
        base,
        198,
        258,
        "[CLICK] CONTINUE  |  [1-4] CHOOSE RESPONSE  |  [ESC] CLOSE",
        IVORY_BRIGHT,
        font_size="3x5",
        scale=1,
        tracking=1,
    )

    # Top crown jewel ornament centered on frame roof
    d = ImageDraw.Draw(base)
    d.polygon([(180, 8), (200, 1), (220, 8)], fill=GOLD_MID, outline=OUTLINE_INDIGO)
    d.polygon([(190, 8), (200, 3), (210, 8)], fill=GOLD_SPEC)
    d.rectangle([198, 5, 202, 7], fill=CYAN_SPEC)

    # Upscale 2x nearest-neighbor -> exact 800x600
    full = base.resize((800, 600), Image.Resampling.NEAREST)

    # Punch exact transparent cutout at x=64..287, y=136..475 (224x340) so live 3D NPC renders behind!
    arr = np.asarray(full, dtype=np.uint8).copy()
    arr[136 : 136 + 340, 64 : 64 + 224, :] = 0
    full = Image.fromarray(arr, mode="RGBA")
    return enforce_crisp_alpha_and_no_black(full)


def _render_frontier_vitals_and_compass() -> Dict[str, Image.Image]:
    """Generates Frontier City HUD bars, compass, and chapter tracker."""
    out: Dict[str, Image.Image] = {}

    # 1. Compass bar (256x18, U+E400)
    comp = Image.new("RGBA", (256, 18), (0, 0, 0, 0))
    draw_ornate_plate(comp, 0, 0, 256, 18, SLATE_MID, SLATE_DEEP, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, None, chamfer=2)
    for tx in range(16, 240, 8):
        th = 4 if tx % 32 == 0 else 2
        draw_line_px(comp, tx, 3, tx, 3 + th, GOLD_LIGHT if th == 4 else SLATE_RIM)
    for cx_lbl, lbl, col in ((40, "W", IVORY_MID), (84, "NW", SLATE_RIM), (128, "N", GOLD_SPEC), (172, "NE", SLATE_RIM), (216, "E", IVORY_MID)):
        draw_text_centered(comp, cx_lbl, 8, lbl, col, font_size="3x5", scale=1, tracking=1)
    # Center cyan diamond needle
    d = ImageDraw.Draw(comp)
    d.polygon([(128, 1), (131, 4), (128, 7), (125, 4)], fill=CYAN_SPEC, outline=OUTLINE_INDIGO)
    out["compass_frame_full.png"] = enforce_crisp_alpha_and_no_black(comp)

    # 2. Vitals Stack: Crimson Crystal HP, Cyan Resonance/Mana, Emerald Stamina (220x52)
    vitals = Image.new("RGBA", (220, 52), (0, 0, 0, 0))
    draw_ornate_plate(vitals, 0, 0, 220, 52, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    bar_specs = (
        (6, "HP", 0.86, (CRIMSON_SHADOW, CRIMSON_DARK, CRIMSON_MID, CRIMSON_LIGHT, CRIMSON_SPEC), "430/500"),
        (20, "RES", 0.72, (CYAN_SHADOW, CYAN_DARK, CYAN_MID, CYAN_LIGHT, CYAN_SPEC), "180/250"),
        (34, "STA", 0.94, (EMERALD_SHADOW, EMERALD_DARK, EMERALD_MID, EMERALD_LIGHT, EMERALD_SPEC), "94/100"),
    )
    for by, tag, frac, rmp, val_txt in bar_specs:
        draw_text(vitals, 7, by + 3, tag, rmp[4], font_size="3x5", scale=1, tracking=1)
        # Bar trough x=28..172 (w=144, h=10)
        fill_rect(vitals, 28, by, 172, by + 10, OUTLINE_INDIGO)
        fill_rect(vitals, 29, by + 1, 171, by + 9, GOLD_DARK)
        fill_rect(vitals, 30, by + 2, 170, by + 8, rmp[0])
        fw = int(140 * frac)
        for bx in range(30, 30 + fw):
            t = (bx - 30) / max(1.0, float(fw))
            c_mid = _lerp_rgba(rmp[1], rmp[3], t)
            set_px(vitals, bx, by + 2, rmp[4])
            set_px(vitals, bx, by + 3, rmp[3])
            set_px(vitals, bx, by + 4, c_mid)
            set_px(vitals, bx, by + 5, c_mid)
            set_px(vitals, bx, by + 6, rmp[2])
            set_px(vitals, bx, by + 7, rmp[1])
            set_px(vitals, bx, by + 8, rmp[0])
        # Crystal divider notches
        for nx in range(44, 170, 14):
            draw_line_px(vitals, nx, by + 2, nx, by + 8, OUTLINE_INDIGO)
        draw_text(vitals, 176, by + 3, val_txt, IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    out["frontier_vitals_panel.png"] = enforce_crisp_alpha_and_no_black(vitals)

    # 3. Chapter & Quest Tracker Card (186x46)
    tracker = Image.new("RGBA", (186, 46), (0, 0, 0, 0))
    draw_ornate_plate(tracker, 0, 0, 186, 46, SLATE_MID, SLATE_DEEP, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    draw_text(tracker, 8, 7, "CHAPTER II: FRONTIER GATE", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_line_px(tracker, 8, 15, 176, 15, GOLD_MID)
    draw_text(tracker, 8, 19, "> SPEAK WITH CAPTAIN SERA", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(tracker, 8, 28, "> REACH COUNCIL ROTUNDA  84M", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    # Mini progress pips
    for i in range(10):
        px0 = 8 + i * 16
        c = CYAN_LIGHT if i < 6 else SLATE_DARK
        fill_rect(tracker, px0, 37, px0 + 13, 40, OUTLINE_INDIGO)
        fill_rect(tracker, px0 + 1, 38, px0 + 12, 39, c)
    out["frontier_chapter_tracker.png"] = enforce_crisp_alpha_and_no_black(tracker)
    return out


def generate_cinematic_hud_dialogue_pack(out_dir: Path) -> Dict[str, Any]:
    """Builds Pack 2: exotic_cinematic_hud_dialogue_pack."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cine_dir = out_dir / "assets/exotic/textures/font/cinematic_v3"
    front_dir = out_dir / "assets/exotic/textures/font/frontier_v3/chrome"
    gui_dir = out_dir / "assets/exotic/textures/gui"
    cine_dir.mkdir(parents=True, exist_ok=True)
    front_dir.mkdir(parents=True, exist_ok=True)
    gui_dir.mkdir(parents=True, exist_ok=True)

    # 1. Centered 360x44 dialogue plate + 8 speaker crests (144x44)
    dlg_plate = _render_centered_dialogue_plate()
    pp.save_compressed_png(dlg_plate, cine_dir / "letterbox_bottom_banner.png", allow_lossy_quantize=False)

    top_bar = Image.new("RGBA", (360, 26), (0, 0, 0, 0))
    fill_rect(top_bar, 0, 0, 359, 23, SLATE_DEEP)
    draw_line_px(top_bar, 0, 24, 359, 24, GOLD_MID)
    draw_line_px(top_bar, 0, 25, 359, 25, GOLD_SPEC)
    draw_filigree_divider(top_bar, 180, 12, 90, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    top_bar = enforce_crisp_alpha_and_no_black(top_bar)
    pp.save_compressed_png(top_bar, cine_dir / "letterbox_top_bar.png", allow_lossy_quantize=False)

    crest_imgs: List[Tuple[Dict[str, Any], Image.Image]] = []
    for sp in SPEAKER_DEFS:
        cim = _render_speaker_crest(sp)
        pp.save_compressed_png(cim, cine_dir / sp["file"], allow_lossy_quantize=False)
        crest_imgs.append((sp, cim))

    # Composite Sheet: centered_dialogue_and_crests.png
    cd_sheet = Image.new("RGBA", (624, 290), SLATE_DEEP)
    draw_ornate_plate(cd_sheet, 2, 2, 620, 286, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    draw_text_centered(cd_sheet, 312, 10, "CENTERED DIALOGUE PLATE (360x44 U+E161) & 8 SPEAKER CRESTS (144x44 U+E164..E16B)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)

    # Top: centered dialogue plate with sample narrative line
    cd_sheet.alpha_composite(dlg_plate, (132, 24))
    draw_text_centered(cd_sheet, 312, 37, "FOR WHAT ORDER WROUGHT, ENTROPY WOULD INHERIT.", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(cd_sheet, 312, 47, "WHAT ENTROPY UNMADE, ORDER WOULD FIND ANEW.", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)

    draw_filigree_divider(cd_sheet, 312, 78, 250, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    # 2x4 grid of 8 144x44 speaker crests
    for idx, (sp, cim) in enumerate(crest_imgs):
        col = idx % 4
        row = idx // 4
        cx = 12 + col * 152
        cy = 92 + row * 94
        cd_sheet.alpha_composite(cim, (cx, cy))
        draw_text_centered(cd_sheet, cx + 72, cy + 50, f"U+{sp['code']:04X}", GOLD_LIGHT, font_size="3x5", scale=1, tracking=1)
        draw_text_centered(cd_sheet, cx + 72, cy + 59, sp["role"], IVORY_MID, font_size="3x5", scale=1, tracking=1)

    cd_sheet = enforce_crisp_alpha_and_no_black(cd_sheet)
    pp.save_compressed_png(cd_sheet, out_dir / "centered_dialogue_and_crests.png", allow_lossy_quantize=False)

    # 2. Exact 800x600 HexoDialogues frame (exotic_dialog_frame.png)
    dialog_frame = _render_exotic_dialog_frame_800x600()
    pp.save_compressed_png(dialog_frame, out_dir / "exotic_dialog_frame.png", allow_lossy_quantize=False)
    pp.save_compressed_png(dialog_frame, gui_dir / "exotic_dialog_frame.png", allow_lossy_quantize=False)

    # 3. Frontier Gameplay HUD + 4-stage Dragon Fire-Wash & RISE Celestial edge vignettes
    hud_parts = _render_frontier_vitals_and_compass()
    for fname, im in hud_parts.items():
        pp.save_compressed_png(im, front_dir / fname, allow_lossy_quantize=False)

    fire_ramp = (AMBER_SHADOW, CRIMSON_DARK, AMBER_MID, AMBER_LIGHT, AMBER_SPEC)
    rise_ramp = (CYAN_SHADOW, CYAN_DARK, CYAN_MID, CYAN_LIGHT, GOLD_SPEC)
    fire_stages = [_make_dither_vignette(128, 72, st, fire_ramp, mode="fire") for st in range(4)]
    rise_stages = [_make_dither_vignette(128, 72, st, rise_ramp, mode="rise") for st in range(4)]
    for st in range(4):
        pp.save_compressed_png(fire_stages[st], cine_dir / f"fire_wash_{st:02d}.png", allow_lossy_quantize=False)
        pp.save_compressed_png(rise_stages[st], cine_dir / f"rise_rune_vignette_{st:02d}.png", allow_lossy_quantize=False)

    # Composite Sheet: frontier_gameplay_hud.png
    fg_sheet = Image.new("RGBA", (572, 300), OUTLINE_INDIGO)
    draw_ornate_plate(fg_sheet, 2, 2, 568, 296, (20, 26, 40, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    draw_text_centered(fg_sheet, 286, 10, "FRONTIER CITY GAMEPLAY HUD & 4-STAGE CINEMATIC VIGNETTES", GOLD_SPEC, font_size="5x7", scale=1, tracking=1)

    # Top row: Compass + Vitals + Chapter Tracker
    fg_sheet.alpha_composite(hud_parts["compass_frame_full.png"], (158, 26))
    fg_sheet.alpha_composite(hud_parts["frontier_vitals_panel.png"], (24, 52))
    fg_sheet.alpha_composite(hud_parts["frontier_chapter_tracker.png"], (362, 52))
    draw_text_centered(fg_sheet, 286, 112, "4-STAGE DRAGON FIRE-WASH (U+E140..E143) & RISE CELESTIAL VIGNETTES (U+E150..E153)", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)

    # Row 1 of vignettes: 4 Dragon Fire-Wash stages
    for st in range(4):
        vx = 18 + st * 136
        fill_rect(fg_sheet, vx - 1, 124, vx + 128, 197, SLATE_DARK)
        fg_sheet.alpha_composite(fire_stages[st], (vx, 125))
        draw_text_centered(fg_sheet, vx + 64, 158, f"FIRE STAGE {st + 1}", AMBER_SPEC, font_size="3x5", scale=1, tracking=1)

    # Row 2 of vignettes: 4 RISE Celestial stages
    for st in range(4):
        vx = 18 + st * 136
        fill_rect(fg_sheet, vx - 1, 206, vx + 128, 279, SLATE_DARK)
        fg_sheet.alpha_composite(rise_stages[st], (vx, 207))
        draw_text_centered(fg_sheet, vx + 64, 240, f"RISE STAGE {st + 1}", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)

    fg_sheet = enforce_crisp_alpha_and_no_black(fg_sheet)
    pp.save_compressed_png(fg_sheet, out_dir / "frontier_gameplay_hud.png", allow_lossy_quantize=False)

    # Preview Showcase Board combining Dialog Frame (scaled cleanly 0.5x = 400x300) + Crests + Frontier HUD
    board = Image.new("RGBA", (960, 620), OUTLINE_INDIGO)
    draw_ornate_plate(board, 4, 4, 952, 612, (20, 25, 38, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=5)
    draw_text_centered(board, 480, 14, "EXOTIC: THE RETURNED - CINEMATIC HUD, DIALOGUE CRESTS & 800X600 NPC FRAME", GOLD_SPEC, font_size="5x7", scale=1, tracking=2)

    # Left: 400x300 preview of 800x600 HexoDialogues window (with dark backdrop showing transparent 3D well)
    df_half = dialog_frame.resize((400, 300), Image.Resampling.NEAREST)
    # Checkerboard studio backdrop inside the transparent portrait well ONLY in preview so cutout is obvious
    for py in range(68, 238):
        for px in range(32, 144):
            chk = (26, 36, 54, 255) if ((px // 8 + py // 8) % 2 == 0) else (20, 28, 44, 255)
            set_px(board, 20 + px, 38 + py, chk)
    board.alpha_composite(df_half, (20, 38))
    draw_text_centered(board, 108, 178, "3D NPC WELL", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(board, 108, 188, "224X340 ALPHA", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(board, 220, 66, "CAPTAIN SERA - CITADEL VANGUARD", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 188, 134, "THE GATE HOLDS, TRAVELER.", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 188, 146, "THE COUNCIL AWAITS YOUR OATH.", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(board, 220, 344, "HEXODIALOGUES FRAME (800X600, WELL AT 64,136)", GOLD_LIGHT, font_size="3x5", scale=1, tracking=1)

    # Right: Dialogue plate + 8 speaker crests (scaled down slightly or exact 1x)
    board.alpha_composite(dlg_plate, (510, 42))
    draw_text_centered(board, 690, 56, "ORDER YET ENTROPY - AWAKEN AT THE FRONTIER", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    for idx, (sp, cim) in enumerate(crest_imgs):
        col = idx % 2
        row = idx // 2
        board.alpha_composite(cim, (446 + col * 246, 98 + row * 56))
        draw_text(board, 594 + col * 246, 112 + row * 56, f"U+{sp['code']:04X}", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
        draw_text(board, 594 + col * 246, 122 + row * 56, sp["name"], CYAN_LIGHT, font_size="3x5", scale=1, tracking=1)

    # Bottom: Frontier HUD strip (Compass + Vitals + Chapter Tracker + Vignette strip)
    draw_filigree_divider(board, 480, 366, 420, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    board.alpha_composite(hud_parts["compass_frame_full.png"], (352, 378))
    board.alpha_composite(hud_parts["frontier_vitals_panel.png"], (24, 404))
    board.alpha_composite(hud_parts["frontier_chapter_tracker.png"], (256, 408))
    # Fire & Rise stage 4 samples on bottom-right
    for idx_v, (v_im, v_lbl, v_col) in enumerate((
        (fire_stages[1], "FIRE-WASH II", AMBER_SPEC),
        (fire_stages[3], "FIRE-WASH IV", AMBER_SPEC),
        (rise_stages[1], "RISE VEIL II", CYAN_SPEC),
        (rise_stages[3], "RISE VEIL IV", CYAN_SPEC),
    )):
        vx = 458 + (idx_v % 2) * 240
        vy = 404 + (idx_v // 2) * 96
        v_sc = v_im.resize((220, 82), Image.Resampling.NEAREST)
        fill_rect(board, vx - 1, vy - 1, vx + 220, vy + 82, SLATE_DARK)
        board.alpha_composite(v_sc, (vx, vy))
        draw_text_centered(board, vx + 110, vy + 37, v_lbl, v_col, font_size="5x7", scale=1, tracking=1)

    # Bottom-left legend box
    draw_ornate_plate(board, 24, 468, 418, 120, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    draw_text(board, 38, 480, "PACK CONTENTS (EXOTIC PHASE 2 & 3):", GOLD_SPEC, font_size="5x7", scale=1, tracking=1)
    draw_text(board, 38, 498, "- 360X44 CENTERED DIALOGUE PLATE (U+E161)", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 38, 510, "- 8 HAND-PIXELED 144X44 SPEAKER CRESTS (U+E164..E16B)", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 38, 522, "- 800X600 HEXODIALOGUES FRAME WITH 224X340 3D WELL", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 38, 534, "- FRONTIER HP / RESONANCE / STAMINA & COMPASS HUD", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 38, 546, "- 4-STAGE DRAGON FIRE-WASH & RISE CELESTIAL VIGNETTES", AMBER_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text(board, 38, 564, "100% CRISP 0/255 ALPHA  |  ZERO #000000  |  OKLAB CALIBRATED", GOLD_LIGHT, font_size="3x5", scale=1, tracking=1)

    preview_path = out_dir / "exotic_cinematic_hud_dialogue_pack_preview.png"
    pp.save_compressed_png(enforce_crisp_alpha_and_no_black(board), preview_path, allow_lossy_quantize=False)

    return {
        "pack_id": "exotic_cinematic_hud_dialogue_pack",
        "dir": str(out_dir),
        "preview": str(preview_path),
        "dialog_frame": str(out_dir / "exotic_dialog_frame.png"),
        "pua_range": "U+E111..U+E173, U+E400..U+E4A5",
    }


# ---------------------------------------------------------------------------
# Pack 3: Six Orders Rail, 24 Class Skills, 5 Stat Gauges & 6 Weapon Relics
# ---------------------------------------------------------------------------

def _render_order_card(meta: Dict[str, Any], emblem: Image.Image, selected: bool) -> Image.Image:
    """208x42 Order Rail Card (idle vs selected glowing state)."""
    oid = meta["id"]
    ramp = ORDER_RAMPS[oid]
    img = Image.new("RGBA", (208, 42), (0, 0, 0, 0))
    if selected:
        draw_ornate_plate(
            img,
            0,
            0,
            208,
            42,
            fill_top=ramp[0],
            fill_bot=OUTLINE_INDIGO,
            border_outer=OUTLINE_INDIGO,
            trim_dark=ramp[1],
            trim_mid=ramp[3],
            trim_hi=GOLD_SPEC,
            corner_gem=ramp[4],
            chamfer=3,
            glow_rim=ramp[3],
        )
        # Left glowing pillar bar
        fill_rect(img, 3, 4, 6, 37, ramp[4])
        img.alpha_composite(emblem, (10, 5))
        draw_text(img, 48, 9, meta["name"], GOLD_SPEC, color_bottom=ramp[4], font_size="5x7", scale=1, tracking=1)
        draw_text(img, 48, 22, meta["title"], IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
        draw_text(img, 48, 30, "SELECTED ORDER", ramp[4], font_size="3x5", scale=1, tracking=1)
        # Right glowing arrow chevron
        d = ImageDraw.Draw(img)
        d.polygon([(192, 14), (200, 21), (192, 28), (195, 21)], fill=ramp[4], outline=OUTLINE_INDIGO)
    else:
        draw_ornate_plate(
            img,
            0,
            0,
            208,
            42,
            fill_top=SLATE_MID,
            fill_bot=SLATE_DEEP,
            border_outer=OUTLINE_INDIGO,
            trim_dark=GOLD_SHADOW,
            trim_mid=GOLD_MID,
            trim_hi=GOLD_LIGHT,
            corner_gem=ramp[2],
            chamfer=3,
        )
        fill_rect(img, 3, 6, 5, 35, ramp[2])
        img.alpha_composite(emblem, (10, 5))
        draw_text(img, 48, 10, meta["name"], IVORY_BRIGHT, color_bottom=IVORY_MID, font_size="5x7", scale=1, tracking=1)
        draw_text(img, 48, 24, meta["title"], ramp[3], font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_stat_badge(stat_key: str, code_lbl: str, ramp: Tuple[RGBA, RGBA, RGBA, RGBA, RGBA]) -> Image.Image:
    """72x20 RPG Stat Badge (ATK, DEF, ARC, SPD, VIT)."""
    img = Image.new("RGBA", (72, 20), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        72,
        20,
        fill_top=ramp[0],
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=None,
        chamfer=2,
    )
    # Mini 10x10 stat glyph at x=6, y=5
    d = ImageDraw.Draw(img)
    if stat_key == "atk":
        d.line([(6, 14), (15, 5)], fill=ramp[4], width=2)
        d.line([(7, 11), (10, 14)], fill=GOLD_SPEC, width=1)
    elif stat_key == "def":
        d.polygon([(7, 5), (14, 5), (14, 11), (10, 15), (7, 11)], fill=ramp[3])
        d.line([(10, 6), (10, 14)], fill=ramp[4])
    elif stat_key == "arc":
        d.polygon([(10, 4), (12, 8), (16, 10), (12, 12), (10, 16), (8, 12), (4, 10), (8, 8)], fill=ramp[4])
    elif stat_key == "spd":
        d.line([(5, 13), (14, 6)], fill=ramp[4], width=2)
        d.line([(9, 14), (15, 9)], fill=ramp[3], width=1)
        d.line([(5, 9), (10, 6)], fill=GOLD_SPEC, width=1)
    else:
        # VIT heart
        d.polygon([(10, 15), (5, 9), (7, 6), (10, 8), (13, 6), (15, 9)], fill=ramp[3])
        set_px(img, 8, 8, ramp[4])

    draw_text(img, 22, 6, code_lbl, GOLD_SPEC, color_bottom=IVORY_BRIGHT, font_size="5x7", scale=1, tracking=2)
    return enforce_crisp_alpha_and_no_black(img)


def _render_stat_gauge(step: int, ramp: Tuple[RGBA, RGBA, RGBA, RGBA, RGBA]) -> Image.Image:
    """208x20 11-step pixel stat gauge (step 0..10)."""
    img = Image.new("RGBA", (208, 20), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        208,
        20,
        fill_top=SLATE_DARK,
        fill_bot=OUTLINE_INDIGO,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=GOLD_SPEC,
        chamfer=2,
    )
    # 10 crisp beveled segments (16px wide each + 2px spacing)
    for i in range(10):
        sx = 8 + i * 17
        sy = 5
        fill_rect(img, sx, sy, sx + 14, sy + 9, OUTLINE_INDIGO)
        if i < step:
            fill_rect(img, sx + 1, sy + 1, sx + 13, sy + 8, ramp[2])
            draw_line_px(img, sx + 1, sy + 1, sx + 13, sy + 1, ramp[4])
            draw_line_px(img, sx + 1, sy + 2, sx + 13, sy + 2, ramp[3])
            draw_line_px(img, sx + 1, sy + 8, sx + 13, sy + 8, ramp[0])
            set_px(img, sx + 2, sy + 2, IVORY_BRIGHT)
        else:
            fill_rect(img, sx + 1, sy + 1, sx + 13, sy + 8, SLATE_DEEP)
            draw_line_px(img, sx + 1, sy + 1, sx + 13, sy + 1, SLATE_MID)
            # Crisp gold notch pip on empty trough to preserve high contrast even at 00
            set_px(img, sx + 7, sy + 4, GOLD_MID)
            set_px(img, sx + 7, sy + 5, GOLD_SPEC)
    draw_text(img, 182, 7, f"{step:02d}", GOLD_SPEC if step >= 8 else IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_right_scroll_panel(
    meta: Dict[str, Any],
    emblem: Image.Image,
    skills: Sequence[Image.Image],
    relic: Image.Image,
) -> Image.Image:
    """240x252 Right Stat & Skill Scroll Panel for the selected Order."""
    oid = meta["id"]
    ramp = ORDER_RAMPS[oid]
    img = Image.new("RGBA", (240, 252), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        240,
        252,
        fill_top=SLATE_MID,
        fill_bot=SLATE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=ramp[3],
        chamfer=4,
    )
    # Header ribbon
    draw_ornate_plate(img, 8, 8, 224, 38, ramp[0], OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, ramp[4], chamfer=3)
    img.alpha_composite(emblem, (12, 11))
    draw_text(img, 50, 14, meta["name"], GOLD_SPEC, color_bottom=IVORY_BRIGHT, font_size="5x7", scale=1, tracking=2)
    draw_text(img, 50, 27, meta["title"], ramp[4], font_size="3x5", scale=1, tracking=1)

    # Stats section (5 compact gauges)
    draw_text(img, 12, 52, "ORDER ATTRIBUTES", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_filigree_divider(img, 120, 61, 102, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, ramp[3])
    for idx, (skey, slbl, _sname, srmp, _bc, _gc) in enumerate(STAT_DEFS):
        val = meta["stats"][skey]
        sy = 68 + idx * 14
        draw_text(img, 12, sy + 2, slbl, srmp[4], font_size="3x5", scale=1, tracking=1)
        for pip in range(10):
            px0 = 36 + pip * 16
            fill_rect(img, px0, sy, px0 + 13, sy + 8, OUTLINE_INDIGO)
            if pip < val:
                fill_rect(img, px0 + 1, sy + 1, px0 + 12, sy + 7, srmp[2])
                draw_line_px(img, px0 + 1, sy + 1, px0 + 12, sy + 1, srmp[4])
            else:
                fill_rect(img, px0 + 1, sy + 1, px0 + 12, sy + 7, SLATE_DEEP)
        draw_text(img, 204, sy + 2, f"{val:02d}/10", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)

    # 4 Skills strip
    draw_filigree_divider(img, 120, 142, 102, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, ramp[3])
    draw_text(img, 12, 149, "CLASS ABILITIES (Q / E / R / ULT)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    for idx, ((key_lbl, _sk_name, _f), sk_im) in enumerate(zip(meta["skills"], skills)):
        sx = 14 + idx * 56
        img.alpha_composite(sk_im, (sx + 6, 159))
        draw_text_centered(img, sx + 22, 194, f"[{key_lbl}]", ramp[4], font_size="3x5", scale=1, tracking=1)

    # Starter Weapon Relic pedestal
    draw_filigree_divider(img, 120, 204, 102, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, ramp[3])
    img.alpha_composite(relic.resize((36, 36), Image.Resampling.NEAREST), (14, 210))
    draw_text(img, 58, 214, "SIGNATURE STARTER RELIC", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text(img, 58, 224, meta["relic_name"], IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
    draw_text(img, 58, 234, meta["relic_id"].upper(), ramp[4], font_size="3x5", scale=1, tracking=1)
    return enforce_crisp_alpha_and_no_black(img)


def _render_bottom_keybind_bar() -> Image.Image:
    """360x26 Bottom Keybind Bar ([A/D] Browse | [SPACE] Confirm | [F] Codex | [Q] Return)."""
    img = Image.new("RGBA", (360, 26), (0, 0, 0, 0))
    draw_ornate_plate(
        img,
        0,
        0,
        360,
        26,
        fill_top=SLATE_MID,
        fill_bot=SLATE_DEEP,
        border_outer=OUTLINE_INDIGO,
        trim_dark=GOLD_SHADOW,
        trim_mid=GOLD_MID,
        trim_hi=GOLD_SPEC,
        corner_gem=CYAN_LIGHT,
        chamfer=3,
    )
    items = (
        ("A/D", "BROWSE", GOLD_SPEC),
        ("SPACE", "CONFIRM", CYAN_SPEC),
        ("F", "CODEX", GOLD_SPEC),
        ("Q", "RETURN", CRIMSON_SPEC),
    )
    cx = 12
    for idx, (kcap, act, kcol) in enumerate(items):
        kw = max(14, measure_text(kcap, font_size="3x5", scale=1, tracking=1) + 8)
        draw_ornate_plate(img, cx, 5, kw, 16, SLATE_LIGHT, SLATE_DARK, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, None, chamfer=1)
        draw_text_centered(img, cx + kw // 2, 10, kcap, kcol, font_size="3x5", scale=1, tracking=1)
        cx += kw + 5
        aw = draw_text(img, cx, 10, act, IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
        cx += aw + 8
        if idx < len(items) - 1:
            draw_line_px(img, cx, 6, cx, 19, GOLD_MID)
            cx += 9
    return enforce_crisp_alpha_and_no_black(img)


def generate_six_orders_skill_stat_pack(out_dir: Path) -> Dict[str, Any]:
    """Builds Pack 3: exotic_six_orders_skill_stat_pack."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cards_dir = out_dir / "assets/exotic/textures/font/hud_v3/cards"
    skills_dir = out_dir / "assets/exotic/textures/font/hud_v3/skills"
    stats_dir = out_dir / "assets/exotic/textures/font/hud_v3/stats"
    relics_dir = out_dir / "assets/exotic/textures/font/hud_v3/relics"
    scroll_dir = out_dir / "assets/exotic/textures/font/hud_v3/scroll"
    key_dir = out_dir / "assets/exotic/textures/font/hud_v3/keybinds"
    for d_p in (cards_dir, skills_dir, stats_dir, relics_dir, scroll_dir, key_dir):
        d_p.mkdir(parents=True, exist_ok=True)

    emblems: Dict[str, Image.Image] = {}
    cards_idle: Dict[str, Image.Image] = {}
    cards_sel: Dict[str, Image.Image] = {}
    all_skills: Dict[str, List[Image.Image]] = {}
    relics: Dict[str, Image.Image] = {}

    for meta in ORDER_META:
        oid = meta["id"]
        emb = render_order_emblem_32(oid)
        emblems[oid] = emb
        pp.save_compressed_png(emb, cards_dir / f"emblem_{oid}_32.png", allow_lossy_quantize=False)

        c_idle = _render_order_card(meta, emb, selected=False)
        c_sel = _render_order_card(meta, emb, selected=True)
        cards_idle[oid] = c_idle
        cards_sel[oid] = c_sel
        pp.save_compressed_png(c_idle, cards_dir / f"order_card_{oid}_idle.png", allow_lossy_quantize=False)
        pp.save_compressed_png(c_sel, cards_dir / f"order_card_{oid}_selected.png", allow_lossy_quantize=False)

        sk_list: List[Image.Image] = []
        for s_idx, (_k, _sname, fname) in enumerate(meta["skills"]):
            sk_im = render_skill_icon_32(oid, s_idx)
            sk_list.append(sk_im)
            pp.save_compressed_png(sk_im, skills_dir / fname, allow_lossy_quantize=False)
        all_skills[oid] = sk_list

        rel_im = render_weapon_relic_48(oid)
        relics[oid] = rel_im
        pp.save_compressed_png(rel_im, relics_dir / meta["relic_file"], allow_lossy_quantize=False)

    # Order rail header & footer
    rail_hdr = Image.new("RGBA", (208, 22), (0, 0, 0, 0))
    draw_ornate_plate(rail_hdr, 0, 0, 208, 22, SLATE_MID, SLATE_DEEP, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=2)
    draw_text_centered(rail_hdr, 104, 8, "THE SIX ORDERS - AWAKEN", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    rail_hdr = enforce_crisp_alpha_and_no_black(rail_hdr)
    pp.save_compressed_png(rail_hdr, cards_dir / "order_rail_header.png", allow_lossy_quantize=False)

    rail_ftr = Image.new("RGBA", (208, 12), (0, 0, 0, 0))
    draw_filigree_divider(rail_ftr, 104, 5, 92, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    rail_ftr = enforce_crisp_alpha_and_no_black(rail_ftr)
    pp.save_compressed_png(rail_ftr, cards_dir / "order_rail_footer.png", allow_lossy_quantize=False)

    # 5 Stat Badges + 5x11 Stat Gauges
    stat_badges: Dict[str, Image.Image] = {}
    stat_gauges: Dict[str, List[Image.Image]] = {}
    for skey, slbl, _sname, srmp, _bc, _gc in STAT_DEFS:
        bg = _render_stat_badge(skey, slbl, srmp)
        stat_badges[skey] = bg
        pp.save_compressed_png(bg, stats_dir / f"stat_badge_{skey}.png", allow_lossy_quantize=False)
        g_list: List[Image.Image] = []
        for st in range(11):
            gim = _render_stat_gauge(st, srmp)
            g_list.append(gim)
            pp.save_compressed_png(gim, stats_dir / f"stat_gauge_{skey}_{st:02d}.png", allow_lossy_quantize=False)
        stat_gauges[skey] = g_list

    # Right scroll panels + bottom keybind bar
    scroll_warrior = _render_right_scroll_panel(ORDER_META[0], emblems["warrior"], all_skills["warrior"], relics["warrior"])
    pp.save_compressed_png(scroll_warrior, scroll_dir / "scroll_panel_base.png", allow_lossy_quantize=False)
    for meta in ORDER_META:
        oid = meta["id"]
        sp_im = _render_right_scroll_panel(meta, emblems[oid], all_skills[oid], relics[oid])
        pp.save_compressed_png(sp_im, scroll_dir / f"scroll_accent_{oid}.png", allow_lossy_quantize=False)

    keybind_bar = _render_bottom_keybind_bar()
    pp.save_compressed_png(keybind_bar, key_dir / "keybind_bar_frame.png", allow_lossy_quantize=False)

    # Sheet 1: six_orders_rail_and_emblems.png
    rail_sheet = Image.new("RGBA", (544, 316), SLATE_DEEP)
    draw_ornate_plate(rail_sheet, 2, 2, 540, 312, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    draw_text_centered(rail_sheet, 272, 10, "SIX ORDERS CARD RAIL (IDLE & SELECTED) + 6X 32X32 ORDER EMBLEMS (U+E330..E347)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(rail_sheet, 118, 22, "IDLE RAIL CARDS", IVORY_MID, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(rail_sheet, 338, 22, "SELECTED GLOWING CARDS", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    draw_text_centered(rail_sheet, 492, 22, "32X32 EMBLEMS", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        ry = 34 + idx * 45
        rail_sheet.alpha_composite(cards_idle[oid], (14, ry))
        rail_sheet.alpha_composite(cards_sel[oid], (234, ry))
        rail_sheet.alpha_composite(emblems[oid], (476, ry + 5))
    rail_sheet = enforce_crisp_alpha_and_no_black(rail_sheet)
    pp.save_compressed_png(rail_sheet, out_dir / "six_orders_rail_and_emblems.png", allow_lossy_quantize=False)

    # Sheet 2: twenty_four_class_skills_sheet.png (ALL 24 distinct 32x32 skills, 2x crisp display!)
    sk_base = Image.new("RGBA", (548, 376), OUTLINE_INDIGO)
    draw_ornate_plate(sk_base, 2, 2, 544, 372, (20, 25, 38, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    draw_text_centered(sk_base, 274, 10, "EXOTIC: THE RETURNED - 24 CLASS SKILL ART ICONS (6 ORDERS X 4 ABILITIES)", GOLD_SPEC, font_size="5x7", scale=1, tracking=1)
    for col_i, col_hdr in enumerate(("Q - PRIMARY", "E - TACTICAL", "R - UTILITY", "ULT - AWAKENING")):
        draw_text_centered(sk_base, 146 + col_i * 108, 24, col_hdr, CYAN_SPEC if col_i < 3 else GOLD_SPEC, font_size="3x5", scale=1, tracking=1)

    for r_i, meta in enumerate(ORDER_META):
        oid = meta["id"]
        rmp = ORDER_RAMPS[oid]
        ry = 36 + r_i * 54
        # Row header badge with emblem + Order name
        draw_ornate_plate(sk_base, 12, ry + 2, 82, 46, rmp[0], OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, rmp[2], GOLD_SPEC, None, chamfer=2)
        sk_base.alpha_composite(emblems[oid], (37, ry + 5))
        draw_text_centered(sk_base, 53, ry + 39, meta["name"], rmp[4], font_size="3x5", scale=1, tracking=1)
        for c_i, ((k_lbl, s_name, _fn), sk_im) in enumerate(zip(meta["skills"], all_skills[oid])):
            cx = 98 + c_i * 108
            draw_ornate_plate(sk_base, cx, ry + 2, 102, 46, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, rmp[0], rmp[2], GOLD_SPEC if c_i == 3 else rmp[3], None, chamfer=2)
            sk_base.alpha_composite(sk_im, (cx + 4, ry + 9))
            draw_text(sk_base, cx + 40, ry + 11, f"[{k_lbl}]", GOLD_SPEC if c_i == 3 else rmp[4], font_size="3x5", scale=1, tracking=1)
            # Split multi-word skill names cleanly across 2 lines
            words = s_name.split(" ")
            if len(words) >= 2:
                draw_text(sk_base, cx + 40, ry + 21, words[0], IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)
                draw_text(sk_base, cx + 40, ry + 30, " ".join(words[1:]), IVORY_MID, font_size="3x5", scale=1, tracking=1)
            else:
                draw_text(sk_base, cx + 40, ry + 24, s_name, IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)

    sk_sheet_2x = enforce_crisp_alpha_and_no_black(sk_base).resize((sk_base.width * 2, sk_base.height * 2), Image.Resampling.NEAREST)
    pp.save_compressed_png(sk_sheet_2x, out_dir / "twenty_four_class_skills_sheet.png", allow_lossy_quantize=False)

    # Sheet 3: five_stats_gauges_and_relics.png
    sr_sheet = Image.new("RGBA", (600, 344), OUTLINE_INDIGO)
    draw_ornate_plate(sr_sheet, 2, 2, 596, 340, (20, 25, 38, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    draw_text_centered(sr_sheet, 300, 10, "5 STAT BADGES, 11-STEP GAUGES, 6 STARTER RELICS & RIGHT SCROLL PANEL", GOLD_SPEC, font_size="5x7", scale=1, tracking=1)

    # Top-left: 5 Stat Badges + representative high/mid/low 11-step gauges
    sample_steps = (9, 8, 10, 7, 6)
    for idx, (skey, _slbl, _sname, _srmp, _bc, _gc) in enumerate(STAT_DEFS):
        sy = 28 + idx * 24
        sr_sheet.alpha_composite(stat_badges[skey], (16, sy))
        sr_sheet.alpha_composite(stat_gauges[skey][sample_steps[idx]], (96, sy))

    # Mid-left: 11-step progression strip for ATK (00..10)
    draw_text(sr_sheet, 16, 152, "11-STEP PIXEL GAUGE PROGRESSION (00 -> 10):", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    for step_idx in (0, 3, 6, 10):
        gy = 162 + (0 if step_idx == 0 else (1 if step_idx == 3 else (2 if step_idx == 6 else 3))) * 22
        sr_sheet.alpha_composite(stat_gauges["arc"][step_idx], (16, gy))
        draw_text(sr_sheet, 232, gy + 7, f"STEP {step_idx:02d}/10", IVORY_BRIGHT, font_size="3x5", scale=1, tracking=1)

    # Bottom-left: 6 Starter Weapon Relics (48x48)
    draw_text(sr_sheet, 16, 254, "6 STARTER WEAPON RELICS (48X48 U+E528..E52D):", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    for idx, meta in enumerate(ORDER_META):
        rx = 16 + idx * 54
        sr_sheet.alpha_composite(relics[meta["id"]], (rx, 264))
        draw_text_centered(sr_sheet, rx + 24, 316, meta["name"], ORDER_RAMPS[meta["id"]][4], font_size="3x5", scale=1, tracking=1)

    # Right column: Right Stat/Skill Scroll Panel (native 1x) + Bottom Keybind Bar (native 1x centered below)
    sr_sheet.alpha_composite(scroll_warrior, (344, 28))
    draw_text_centered(sr_sheet, 464, 286, "RIGHT SCROLL PANEL (U+E500)", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)

    # Expand canvas bottom by 38px for crisp native 1x 360x26 Keybind Bar
    sr_full = Image.new("RGBA", (600, 384), OUTLINE_INDIGO)
    draw_ornate_plate(sr_full, 2, 2, 596, 380, (20, 25, 38, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=4)
    sr_full.alpha_composite(sr_sheet.crop((4, 4, 596, 336)), (4, 4))
    draw_filigree_divider(sr_full, 300, 338, 240, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    sr_full.alpha_composite(keybind_bar, (120, 346))

    sr_full = enforce_crisp_alpha_and_no_black(sr_full)
    pp.save_compressed_png(sr_full, out_dir / "five_stats_gauges_and_relics.png", allow_lossy_quantize=False)

    # Preview Showcase Board: Full Dual-Rail Class Awakening HUD + 24-Skill Ribbon + 6 Relics
    board = Image.new("RGBA", (680, 446), OUTLINE_INDIGO)
    draw_ornate_plate(board, 4, 4, 672, 438, (19, 24, 37, 255), OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=5)
    draw_text_centered(board, 340, 12, "EXOTIC: THE RETURNED - SIX ORDERS DUAL-RAIL AWAKENING HUD PACK", GOLD_SPEC, font_size="5x7", scale=1, tracking=2)

    # Left Rail: Header + 6 Order Cards (Warrior selected, others idle) + Footer
    board.alpha_composite(rail_hdr, (18, 28))
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        c_im = cards_sel[oid] if idx == 0 else cards_idle[oid]
        board.alpha_composite(c_im, (18, 52 + idx * 43))
    board.alpha_composite(rail_ftr, (18, 312))

    # Center portal preview bay: 6 Order Emblems (native 32x32) + 6 Relics (native 48x48) + 5 Stat Badges (native 72x20)
    draw_ornate_plate(board, 234, 28, 180, 288, SLATE_DARK, OUTLINE_INDIGO, OUTLINE_INDIGO, GOLD_SHADOW, GOLD_MID, GOLD_SPEC, CYAN_LIGHT, chamfer=3)
    draw_text_centered(board, 324, 35, "6 EMBLEMS & RELICS", CYAN_SPEC, font_size="3x5", scale=1, tracking=1)
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        col = idx % 3
        row = idx // 3
        board.alpha_composite(emblems[oid], (252 + col * 54, 46 + row * 38))
        board.alpha_composite(relics[oid], (244 + col * 54, 124 + row * 50))
    draw_filigree_divider(board, 324, 228, 70, GOLD_MID, GOLD_SPEC, GOLD_SHADOW, CYAN_LIGHT)
    draw_text_centered(board, 324, 235, "5 RPG STAT BADGES (NATIVE 1X)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    # Place native 72x20 stat badges cleanly without downscaling (2 + 2 + 1 centered)
    board.alpha_composite(stat_badges["atk"], (248, 244))
    board.alpha_composite(stat_badges["def"], (328, 244))
    board.alpha_composite(stat_badges["arc"], (248, 267))
    board.alpha_composite(stat_badges["spd"], (328, 267))
    board.alpha_composite(stat_badges["vit"], (288, 290))

    # Right Rail: Stat/Skill Scroll Panel (Mage preview to show multi-order diversity!)
    scroll_mage = _render_right_scroll_panel(ORDER_META[1], emblems["mage"], all_skills["mage"], relics["mage"])
    board.alpha_composite(scroll_mage, (422, 34))

    # Bottom: 24-Skill Icon Strip (2 rows x 12 icons) + Native Keybind Bar
    draw_text_centered(board, 340, 326, "ALL 24 HAND-PIXELED CLASS SKILL ICONS (6 ORDERS X Q / E / R / ULT)", GOLD_SPEC, font_size="3x5", scale=1, tracking=1)
    flat_skills = [sk for meta in ORDER_META for sk in all_skills[meta["id"]]]
    for idx, sk_im in enumerate(flat_skills):
        col = idx % 12
        row = idx // 12
        board.alpha_composite(sk_im, (40 + col * 51, 336 + row * 36))

    board.alpha_composite(keybind_bar, (160, 412))

    preview_2x = enforce_crisp_alpha_and_no_black(board).resize((board.width * 2, board.height * 2), Image.Resampling.NEAREST)
    preview_path = out_dir / "exotic_six_orders_skill_stat_pack_preview.png"
    pp.save_compressed_png(preview_2x, preview_path, allow_lossy_quantize=False)

    return {
        "pack_id": "exotic_six_orders_skill_stat_pack",
        "dir": str(out_dir),
        "preview": str(preview_path),
        "pua_range": "U+E330..U+E347, U+E500..U+E596",
        "skill_count": 24,
        "emblem_count": 6,
        "relic_count": 6,
        "stat_gauge_count": 55,
    }


# ---------------------------------------------------------------------------
# Clean Drop-In Resourcepack Exporter (Exact Non-Colliding PUA Mapping)
# ---------------------------------------------------------------------------

def _write_json_ascii(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _provider(file_ref: str, height: int, ascent: int, codepoint: int) -> Dict[str, Any]:
    return {
        "type": "bitmap",
        "file": file_ref,
        "height": height,
        "ascent": ascent,
        "chars": [chr(codepoint)],
    }


def export_dropin_ui_resourcepack(
    stage_root: Path,
    dropin_root: Path,
) -> Dict[str, Any]:
    """Assembles the clean ready-to-drop ui_resourcepack with exact PUA font JSONs."""
    if dropin_root.exists():
        shutil.rmtree(dropin_root)
    font_dir = dropin_root / "assets/exotic/font"
    tex_root = dropin_root / "assets/exotic/textures"
    font_dir.mkdir(parents=True, exist_ok=True)
    tex_root.mkdir(parents=True, exist_ok=True)

    # Copy all staged pack textures into unified drop-in tree
    copied_textures: List[str] = []
    for pack_name in (
        "exotic_pregame_sanctuary_menu_pack",
        "exotic_cinematic_hud_dialogue_pack",
        "exotic_six_orders_skill_stat_pack",
    ):
        src_tex = stage_root / pack_name / "assets/exotic/textures"
        if not src_tex.exists():
            continue
        for fp in sorted(src_tex.rglob("*.png")):
            rel = fp.relative_to(src_tex)
            dst = tex_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fp, dst)
            copied_textures.append(rel.as_posix())

    # pack.mcmeta (Format 46 + 65+ supported range)
    _write_json_ascii(
        dropin_root / "pack.mcmeta",
        {
            "pack": {
                "pack_format": 46,
                "supported_formats": {"min_inclusive": 34, "max_inclusive": 75},
                "description": "Exotic: The Returned - Cinematic UI, Sanctuary Menu & Six Orders Pack",
            }
        },
    )

    # space.json
    _write_json_ascii(
        font_dir / "space.json",
        {
            "providers": [
                {
                    "type": "space",
                    "advances": {
                        "\uf801": -1,
                        "\uf802": -2,
                        "\uf803": -4,
                        "\uf804": -8,
                        "\uf805": -16,
                        "\uf806": -32,
                        "\uf807": -64,
                        "\uf808": -128,
                        "\uf809": -256,
                        "\uf811": 1,
                        "\uf812": 2,
                        "\uf813": 4,
                        "\uf814": 8,
                        "\uf815": 16,
                        "\uf816": 32,
                        "\uf817": 64,
                        "\uf818": 128,
                        "\uf819": 256,
                    },
                }
            ]
        },
    )

    # 1. start_screen.json (U+E200..U+E20F)
    start_providers: List[Dict[str, Any]] = [
        {"type": "reference", "id": "exotic:space"},
        _provider("exotic:font/start_v3/crest_banner.png", 64, 52, 0xE200),
        _provider("exotic:font/start_v3/card_active.png", 36, 28, 0xE201),
        _provider("exotic:font/start_v3/card_idle.png", 36, 28, 0xE202),
        _provider("exotic:font/start_v3/keybind_hints.png", 20, 16, 0xE203),
        _provider("exotic:font/start_v3/top_compass_bar.png", 18, 7, 0xE204),
        _provider("exotic:font/start_v3/entering_banner.png", 42, 32, 0xE205),
        _provider("exotic:font/start_v3/btn_begin_path_idle.png", 36, 28, 0xE206),
        _provider("exotic:font/start_v3/btn_begin_path_hover.png", 36, 28, 0xE207),
        _provider("exotic:font/start_v3/btn_chronicle_profiles_idle.png", 36, 28, 0xE208),
        _provider("exotic:font/start_v3/btn_chronicle_profiles_hover.png", 36, 28, 0xE209),
        _provider("exotic:font/start_v3/btn_codex_returned_idle.png", 36, 28, 0xE20A),
        _provider("exotic:font/start_v3/btn_codex_returned_hover.png", 36, 28, 0xE20B),
        _provider("exotic:font/start_v3/btn_preferences_idle.png", 36, 28, 0xE20C),
        _provider("exotic:font/start_v3/btn_preferences_hover.png", 36, 28, 0xE20D),
        _provider("exotic:font/start_v3/podium_plaque.png", 44, 34, 0xE20E),
        _provider("exotic:font/start_v3/letterbox_bars_v3.png", 256, 128, 0xE20F),
        {"type": "reference", "id": "minecraft:default"},
    ]
    _write_json_ascii(font_dir / "start_screen.json", {"providers": start_providers})

    # 2. cinematic.json (U+E111..U+E173)
    cine_providers: List[Dict[str, Any]] = [
        {"type": "reference", "id": "exotic:space"},
        _provider("exotic:font/cinematic_v3/crest_narrator.png", 44, 34, 0xE111),
        _provider("exotic:font/cinematic_v3/crest_guard.png", 44, 34, 0xE112),
        _provider("exotic:font/cinematic_v3/crest_captain.png", 44, 34, 0xE113),
        _provider("exotic:font/cinematic_v3/crest_player.png", 44, 34, 0xE114),
        _provider("exotic:font/cinematic_v3/crest_returned_leader.png", 44, 34, 0xE115),
    ]
    for st in range(4):
        cine_providers.append(_provider(f"exotic:font/cinematic_v3/fire_wash_{st:02d}.png", 104, 49, 0xE140 + st))
    for st in range(4):
        cine_providers.append(_provider(f"exotic:font/cinematic_v3/rise_rune_vignette_{st:02d}.png", 208, 116, 0xE150 + st))
    cine_providers.append(_provider("exotic:font/cinematic_v3/letterbox_top_bar.png", 26, 10, 0xE160))
    cine_providers.append(_provider("exotic:font/cinematic_v3/letterbox_bottom_banner.png", 44, 24, 0xE161))
    for sp in SPEAKER_DEFS:
        cine_providers.append(_provider(f"exotic:font/cinematic_v3/{sp['file']}", 44, 34, sp["code"]))
    for st in range(4):
        cine_providers.append(_provider(f"exotic:font/cinematic_v3/fire_wash_{st:02d}.png", 104, 49, 0xE170 + st))
    cine_providers.append({"type": "reference", "id": "minecraft:default"})
    _write_json_ascii(font_dir / "cinematic.json", {"providers": cine_providers})

    # 3. frontier_hud.json (U+E400..U+E402)
    frontier_providers: List[Dict[str, Any]] = [
        {"type": "reference", "id": "exotic:space"},
        _provider("exotic:font/frontier_v3/chrome/compass_frame_full.png", 18, 7, 0xE400),
        _provider("exotic:font/frontier_v3/chrome/frontier_vitals_panel.png", 52, 26, 0xE401),
        _provider("exotic:font/frontier_v3/chrome/frontier_chapter_tracker.png", 46, 24, 0xE402),
        {"type": "reference", "id": "minecraft:default"},
    ]
    _write_json_ascii(font_dir / "frontier_hud.json", {"providers": frontier_providers})

    # 4. hud.json (U+E330..U+E347)
    hud_providers: List[Dict[str, Any]] = [{"type": "reference", "id": "exotic:space"}]
    ascents = (57, 46, 35, 24, 13, 2)
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        hud_providers.append(_provider(f"exotic:font/hud_v3/cards/order_card_{oid}_idle.png", 42, ascents[idx], 0xE330 + idx))
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        hud_providers.append(_provider(f"exotic:font/hud_v3/cards/order_card_{oid}_selected.png", 42, ascents[idx], 0xE336 + idx))
    for idx, meta in enumerate(ORDER_META):
        oid = meta["id"]
        hud_providers.append(_provider(f"exotic:font/hud_v3/cards/emblem_{oid}_32.png", 16, 13, 0xE340 + idx))
    hud_providers.append(_provider("exotic:font/hud_v3/cards/order_rail_header.png", 22, 62, 0xE346))
    hud_providers.append(_provider("exotic:font/hud_v3/cards/order_rail_footer.png", 12, -9, 0xE347))
    hud_providers.append({"type": "reference", "id": "minecraft:default"})
    _write_json_ascii(font_dir / "hud.json", {"providers": hud_providers})

    # 5. hud_v3.json (U+E500..U+E596)
    hud3_providers: List[Dict[str, Any]] = [
        {"type": "reference", "id": "exotic:space"},
        _provider("exotic:font/hud_v3/scroll/scroll_panel_base.png", 228, 114, 0xE500),
    ]
    for idx, meta in enumerate(ORDER_META):
        hud3_providers.append(_provider(f"exotic:font/hud_v3/scroll/scroll_accent_{meta['id']}.png", 228, 114, 0xE507 + idx))

    # 24 Class Skill Icons (U+E510..U+E527)
    sk_cp = 0xE510
    for meta in ORDER_META:
        for _k, _sn, fn in meta["skills"]:
            hud3_providers.append(_provider(f"exotic:font/hud_v3/skills/{fn}", 16, 13, sk_cp))
            sk_cp += 1

    # 6 Starter Weapon Relics (U+E528..U+E52D)
    for idx, meta in enumerate(ORDER_META):
        hud3_providers.append(_provider(f"exotic:font/hud_v3/relics/{meta['relic_file']}", 24, 19, 0xE528 + idx))

    # 5 Stat Badges (U+E530..U+E534) + 55 Stat Gauges (U+E540..U+E58A)
    for skey, _sl, _sn, _rm, b_cp, _g_cp in STAT_DEFS:
        hud3_providers.append(_provider(f"exotic:font/hud_v3/stats/stat_badge_{skey}.png", 10, 8, b_cp))
    for skey, _sl, _sn, _rm, _b_cp, g_cp in STAT_DEFS:
        for st in range(11):
            hud3_providers.append(_provider(f"exotic:font/hud_v3/stats/stat_gauge_{skey}_{st:02d}.png", 10, 8, g_cp + st))

    # Bottom keybind bar (U+E590)
    hud3_providers.append(_provider("exotic:font/hud_v3/keybinds/keybind_bar_frame.png", 22, 16, 0xE590))
    hud3_providers.append({"type": "reference", "id": "minecraft:default"})
    _write_json_ascii(font_dir / "hud_v3.json", {"providers": hud3_providers})

    # Verify zero PUA codepoint collisions and zero missing referenced PNGs
    seen_pua: Dict[str, str] = {}
    collisions: List[str] = []
    missing_refs: List[str] = []
    font_files = ("start_screen.json", "cinematic.json", "frontier_hud.json", "hud.json", "hud_v3.json")
    font_glyph_counts: Dict[str, int] = {}

    for ff in font_files:
        doc = json.loads((font_dir / ff).read_text(encoding="utf-8"))
        g_cnt = 0
        for prov in doc["providers"]:
            if prov.get("type") != "bitmap":
                continue
            g_cnt += 1
            fref = prov["file"]
            if fref.startswith("exotic:"):
                rel_p = fref[len("exotic:") :]
                if not (tex_root / rel_p).exists():
                    missing_refs.append(f"{ff} -> {fref}")
            for ch in prov["chars"]:
                cp_hex = f"U+{ord(ch):04X}"
                if cp_hex in seen_pua:
                    collisions.append(f"{cp_hex}: {seen_pua[cp_hex]} vs {ff}")
                else:
                    seen_pua[cp_hex] = ff
        font_glyph_counts[ff] = g_cnt

    manifest = {
        "schema_version": "1.0",
        "product": "Exotic: The Returned - Cinematic UI & Six Orders Drop-In Bundle",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dropin_root": str(dropin_root),
        "font_files": list(font_files) + ["space.json"],
        "font_glyph_counts": font_glyph_counts,
        "total_bitmap_glyphs": sum(font_glyph_counts.values()),
        "total_textures": len(copied_textures),
        "dialog_frame": {
            "path": "assets/exotic/textures/gui/exotic_dialog_frame.png",
            "size": [800, 600],
            "portrait_well_cutout": {"x": 64, "y": 136, "width": 224, "height": 340},
            "text_panel": {"x": 304, "y": 136, "width": 432, "height": 340},
            "header_bar": {"x": 106, "y": 40, "width": 588, "height": 68},
        },
        "pua_ranges": {
            "cinematic": "U+E111..U+E173",
            "start_screen": "U+E200..U+E20F",
            "hud": "U+E330..U+E347",
            "frontier_hud": "U+E400..U+E402",
            "hud_v3": "U+E500..U+E596",
        },
        "pua_collisions": collisions,
        "missing_texture_refs": missing_refs,
        "clean_integrity": len(collisions) == 0 and len(missing_refs) == 0,
    }
    _write_json_ascii(dropin_root / "manifest_exotic_ui.json", manifest)
    return manifest


def build_all_and_audit(
    stage_root: Path = DEFAULT_STAGE_ROOT,
    dropin_root: Path = DEFAULT_DROPIN_ROOT,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> Dict[str, Any]:
    """Generates all 3 staged packs, exports drop-in tree, and runs omni_model_judge audits."""
    p1_dir = stage_root / "exotic_pregame_sanctuary_menu_pack"
    p2_dir = stage_root / "exotic_cinematic_hud_dialogue_pack"
    p3_dir = stage_root / "exotic_six_orders_skill_stat_pack"

    r1 = generate_pregame_sanctuary_pack(p1_dir)
    r2 = generate_cinematic_hud_dialogue_pack(p2_dir)
    r3 = generate_six_orders_skill_stat_pack(p3_dir)

    manifest = export_dropin_ui_resourcepack(stage_root, dropin_root)

    # Judge all 3 staged packs via omni_model_judge.judge_ui_pack
    audits = {
        "exotic_pregame_sanctuary_menu_pack": omj.judge_ui_pack(p1_dir),
        "exotic_cinematic_hud_dialogue_pack": omj.judge_ui_pack(p2_dir),
        "exotic_six_orders_skill_stat_pack": omj.judge_ui_pack(p3_dir),
    }

    # Verify exact transparent cutout on exotic_dialog_frame.png
    df_arr = np.asarray(Image.open(p2_dir / "exotic_dialog_frame.png").convert("RGBA"), dtype=np.uint8)
    well_alpha_max = int(df_arr[136 : 136 + 340, 64 : 64 + 224, 3].max())
    df_check = {
        "width": int(df_arr.shape[1]),
        "height": int(df_arr.shape[0]),
        "portrait_well_transparent": well_alpha_max == 0,
        "portrait_well_max_alpha": well_alpha_max,
    }

    all_grade_s = all(
        a["total_score"] == 100.0
        and a["grade"] == "S"
        and len(a["prescriptions"]) == 0
        and a["metrics"]["mean_edge_haze_pct"] == 0.0
        and a["metrics"]["mean_pure_black_border_pct"] == 0.0
        and a["metrics"]["mean_dL"] >= 0.55
        for a in audits.values()
    )

    report = {
        "schema_version": "1.0",
        "wave": "v11.0-E1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generator_script": str(Path(__file__).resolve()),
        "stage_root": str(stage_root),
        "dropin_root": str(dropin_root),
        "packs_generated": [r1, r2, r3],
        "dialog_frame_verification": df_check,
        "dropin_manifest_summary": {
            "total_bitmap_glyphs": manifest["total_bitmap_glyphs"],
            "total_textures": manifest["total_textures"],
            "pua_collisions": len(manifest["pua_collisions"]),
            "missing_texture_refs": len(manifest["missing_texture_refs"]),
            "clean_integrity": manifest["clean_integrity"],
        },
        "judge_ui_pack_audits": audits,
        "all_packs_100_grade_s": all_grade_s,
    }

    _write_json_ascii(report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate Exotic: The Returned 2D Pixel-Art UI Packs and Drop-In Resourcepack."
    )
    parser.add_argument("--stage-root", default=str(DEFAULT_STAGE_ROOT))
    parser.add_argument("--dropin-root", default=str(DEFAULT_DROPIN_ROOT))
    parser.add_argument("--report-out", default=str(DEFAULT_REPORT_PATH))
    args = parser.parse_args(argv)

    report = build_all_and_audit(
        stage_root=Path(args.stage_root),
        dropin_root=Path(args.dropin_root),
        report_path=Path(args.report_out),
    )

    for pid, audit in report["judge_ui_pack_audits"].items():
        m = audit["metrics"]
        print(
            f"[JUDGE] {pid}: score={audit['total_score']} grade={audit['grade']} "
            f"dL={m['mean_dL']:.4f} C90={m['mean_C_p90']:.4f} oversat={m['mean_oversat_ratio']:.4f} "
            f"haze={m['mean_edge_haze_pct']:.3f}% pb={m['mean_pure_black_border_pct']:.3f}% "
            f"imgs={audit['images_audited']} rx={len(audit['prescriptions'])}"
        )
    print(
        f"[DROPIN] glyphs={report['dropin_manifest_summary']['total_bitmap_glyphs']} "
        f"textures={report['dropin_manifest_summary']['total_textures']} "
        f"clean={report['dropin_manifest_summary']['clean_integrity']}"
    )
    print(f"[DIALOG_FRAME] {report['dialog_frame_verification']}")
    print(f"[ALL_100_GRADE_S] {report['all_packs_100_grade_s']}")
    return 0 if report["all_packs_100_grade_s"] and report["dropin_manifest_summary"]["clean_integrity"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

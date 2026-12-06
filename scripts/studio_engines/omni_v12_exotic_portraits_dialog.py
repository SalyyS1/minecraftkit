#!/usr/bin/env python3
"""Exotic cutscene portraits, modular dialogue plate, dialog frame, and zero-mixel overlays.

Generates production pixel-art UI assets for the Exotic cutscene and dialogue suite:
  1. Eight hand-shaded 40x40 character dialogue portraits matching the cutscene roster:
     - the_void
     - captain_sera
     - frontier_guard
     - mystic_veyra
     - archdruid_elowen
     - gate_watchman
     - blacksmith_korrin
     - returned_player_frame (blank 32x32 transparent socket for dynamic player heads)
  2. Modular text-free 313x48 dialogue plate chrome with 3-band dithered slate interior,
     beveled gold border, transparent 40x40 left portrait socket, and blank top nameplate tab,
     plus separate showcase preview composites demonstrating dynamic speaker text.
  3. Fixed 320x180 exotic_dialog_frame.png placed under font/ (integer GUI-scale aligned,
     unified navy slate text pane, 100% transparent portrait window, zero hard-baked hints).
  4. Zero-mixel 8-frame 320x180 fire_wash_00..07.png, 8-frame 320x180
     rise_rune_vignette_00..07.png, and 320x24 letterbox_top_bar.png /
     letterbox_bottom_bar.png overlays.
  5. Nearest-neighbor visual proof sheet and strict automated pixel audit.

All generated textures enforce binary alpha (0 or 255 only), 0% #000000 pure black,
consistent #141013 outlines, 3-band slate (#1A1E2C/#222838/#2B3247), and beveled gold
(#8A6A2E/#C9A24B/#F1D27A).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


RGBA = Tuple[int, int, int, int]

DEFAULT_PACK_ROOT = Path(
    "/root/omnisamp/rnd_lab/exotic_cinematic_dropin_bundle/ui_resourcepack"
)
DEFAULT_PROOF_PATH = Path(
    "/root/omnisamp/rnd_lab/reviews/ex_v12_portraits_dialog_proof.png"
)
DEFAULT_REPORT_PATH = Path(
    "/root/omnisamp/rnd_lab/reviews/ex_v12_portraits_dialog_report.json"
)

# Shared core palette (0% #000000, binary alpha only)
TRANSPARENT: RGBA = (0, 0, 0, 0)
OUTLINE: RGBA = (20, 16, 19, 255)        # #141013

SLATE_DARK: RGBA = (26, 30, 44, 255)     # #1A1E2C
SLATE_MID: RGBA = (34, 40, 56, 255)      # #222838
SLATE_LIGHT: RGBA = (43, 50, 71, 255)    # #2B3247
SLATE_BEVEL: RGBA = (58, 67, 94, 255)    # #3A435E
SLATE_DEEP: RGBA = (19, 22, 34, 255)     # #131622

GOLD_DEEP: RGBA = (94, 70, 30, 255)      # #5E461E
GOLD_DARK: RGBA = (138, 106, 46, 255)    # #8A6A2E
GOLD_MID: RGBA = (201, 162, 75, 255)     # #C9A24B
GOLD_LIGHT: RGBA = (241, 210, 122, 255)  # #F1D27A
GOLD_SPEC: RGBA = (252, 241, 198, 255)   # #FCF1C6

CYAN_DARK: RGBA = (30, 78, 118, 255)     # #1E4E76
CYAN_MID: RGBA = (68, 158, 206, 255)     # #449ECE
CYAN_LIGHT: RGBA = (154, 226, 248, 255)  # #9AE2F8
CYAN_SPEC: RGBA = (228, 250, 255, 255)   # #E4FAFF

IVORY_TEXT: RGBA = (246, 240, 224, 255)  # #F6F0E0
IVORY_DIM: RGBA = (176, 182, 198, 255)   # #B0B6C6

# 4x4 Bayer threshold matrix normalized to 0..15 for crisp 1-bit alpha feathering
BAYER_4X4: Tuple[Tuple[int, ...], ...] = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)

# Crisp 5x7 uppercase ASCII bitmap font for proof sheet labels and preview mockups
FONT_5X7: Dict[str, List[str]] = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["#..#.", "#..#.", "#..#.", "#####", "...#.", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
    ".": ["..", "..", "..", "..", "..", "##", "##"],
    ",": ["..", "..", "..", "..", "..", ".#", "#."],
    ":": ["..", "##", "##", "..", "##", "##", ".."],
    ";": ["..", "##", "##", "..", "##", ".#", "#."],
    "!": ["#", "#", "#", "#", "#", ".", "#"],
    "?": [".###.", "#...#", "...#.", "..#..", "..#..", ".....", "..#.."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "(": [".#", "#.", "#.", "#.", "#.", "#.", ".#"],
    ")": ["#.", ".#", ".#", ".#", ".#", ".#", "#."],
    "[": ["##", "#.", "#.", "#.", "#.", "#.", "##"],
    "]": ["##", ".#", ".#", ".#", ".#", ".#", "##"],
    "<": ["..#", ".#.", "#..", ".#.", "..#", "...", "..."],
    ">": ["#..", ".#.", "..#", ".#.", "#..", "...", "..."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "%": ["##..#", "##.#.", "..#..", ".#...", ".#.##", "#..##", "....."],
    "|": ["#", "#", "#", "#", "#", "#", "#"],
    "'": ["#", "#", ".", ".", ".", ".", "."],
    "#": [".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "&": [".##..", "#..#.", "#.#..", ".##..", "#..#.", "#..#.", ".##.#"],
}


def put_px(arr: np.ndarray, x: int, y: int, col: RGBA) -> None:
    h, w, _ = arr.shape
    if 0 <= x < w and 0 <= y < h:
        arr[y, x] = col


def fill_rect(
    arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, col: RGBA
) -> None:
    h, w, _ = arr.shape
    cx0 = max(0, x0)
    cy0 = max(0, y0)
    cx1 = min(w - 1, x1)
    cy1 = min(h - 1, y1)
    if cx0 <= cx1 and cy0 <= cy1:
        arr[cy0 : cy1 + 1, cx0 : cx1 + 1] = col


def hline(arr: np.ndarray, x0: int, x1: int, y: int, col: RGBA) -> None:
    fill_rect(arr, x0, y, x1, y, col)


def vline(arr: np.ndarray, x: int, y0: int, y1: int, col: RGBA) -> None:
    fill_rect(arr, x, y0, x, y1, col)


def fill_stepped_3band_slate(
    arr: np.ndarray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    inner_recess: bool = True,
) -> None:
    """Fill a panel interior with 3 stepped slate bands and 2px Bayer dither seams."""
    height = max(1, y1 - y0 + 1)
    seam1 = y0 + int(round(height * 0.30))
    seam2 = y0 + int(round(height * 0.66))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if inner_recess and (y == y0 or x == x0 or x == x1):
                col = SLATE_DARK
            elif y < seam1:
                col = SLATE_LIGHT
            elif y <= seam1 + 1:
                col = SLATE_LIGHT if ((x + y) & 1) == 0 else SLATE_MID
            elif y < seam2:
                col = SLATE_MID
            elif y <= seam2 + 1:
                col = SLATE_MID if ((x + y) & 1) == 0 else SLATE_DARK
            else:
                col = SLATE_DARK
            put_px(arr, x, y, col)


def draw_pixel_text(
    arr: np.ndarray,
    x: int,
    y: int,
    text: str,
    col: RGBA,
    scale: int = 1,
    spacing: int = 1,
    shadow: Optional[RGBA] = OUTLINE,
) -> int:
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7["?"])
        gw = len(glyph[0])
        for ry, row in enumerate(glyph):
            for rx, cell in enumerate(row):
                if cell != "#":
                    continue
                px0 = cx + rx * scale
                py0 = y + ry * scale
                if shadow is not None:
                    fill_rect(
                        arr,
                        px0 + scale,
                        py0 + scale,
                        px0 + scale * 2 - 1,
                        py0 + scale * 2 - 1,
                        shadow,
                    )
                fill_rect(
                    arr,
                    px0,
                    py0,
                    px0 + scale - 1,
                    py0 + scale - 1,
                    col,
                )
        cx += (gw + spacing) * scale
    return cx - x


def measure_text(text: str, scale: int = 1, spacing: int = 1) -> int:
    if not text:
        return 0
    total = 0
    for idx, ch in enumerate(text.upper()):
        glyph = FONT_5X7.get(ch, FONT_5X7["?"])
        total += len(glyph[0]) * scale
        if idx + 1 < len(text):
            total += spacing * scale
    return total


def draw_grid_into(
    arr: np.ndarray,
    ox: int,
    oy: int,
    grid: Sequence[str],
    palette: Mapping[str, RGBA],
) -> None:
    for gy, row in enumerate(grid):
        for gx, ch in enumerate(row):
            if ch == ".":
                continue
            col = palette[ch]
            put_px(arr, ox + gx, oy + gy, col)


def add_medallion_frame_40x40(
    arr: np.ndarray,
    accent_hi: RGBA,
    accent_mid: RGBA,
    accent_dk: RGBA,
    transparent_inner_32: bool = False,
) -> None:
    """Apply the unified 40x40 chamfered medallion border onto an RGBA array."""
    w, h = 40, 40
    for y in range(h):
        for x in range(w):
            dx = min(x, w - 1 - x)
            dy = min(y, h - 1 - y)
            if dx + dy < 2:
                arr[y, x] = TRANSPARENT
                continue
            if dx == 0 or dy == 0 or dx + dy == 2:
                arr[y, x] = OUTLINE
            elif dx == 1 or dy == 1 or dx + dy == 3:
                if y == 1 or x == 1:
                    col = GOLD_LIGHT
                elif y == h - 2 or x == w - 2:
                    col = GOLD_DARK
                else:
                    col = GOLD_MID
                arr[y, x] = col
            elif dx == 2 or dy == 2:
                arr[y, x] = OUTLINE

    # Corner specular pins and bevel accents
    put_px(arr, 2, 1, GOLD_SPEC)
    put_px(arr, 1, 2, GOLD_SPEC)
    put_px(arr, 2, 2, GOLD_LIGHT)
    put_px(arr, 37, 2, GOLD_MID)
    put_px(arr, 2, 37, GOLD_MID)
    put_px(arr, 37, 37, GOLD_DEEP)

    # Top and bottom cardinal crest jewels in character accent color
    for cy, cap_col in ((0, GOLD_LIGHT), (39, GOLD_DARK)):
        hline(arr, 17, 22, cy, OUTLINE)
        put_px(arr, 18, cy, cap_col)
        put_px(arr, 21, cy, cap_col)
        put_px(arr, 19, cy, accent_hi)
        put_px(arr, 20, cy, accent_mid)
    put_px(arr, 19, 1, GOLD_SPEC)
    put_px(arr, 20, 1, accent_hi)
    put_px(arr, 19, 38, accent_mid)
    put_px(arr, 20, 38, accent_dk)

    # Left and right side accent clasps
    for cx in (0, 39):
        put_px(arr, cx, 18, GOLD_MID)
        put_px(arr, cx, 19, accent_hi)
        put_px(arr, cx, 20, accent_mid)
        put_px(arr, cx, 21, GOLD_DARK)

    if transparent_inner_32:
        # 1px accent trim ring at inset 3, then 100% transparent 32x32 center (4..35)
        for y in range(3, 37):
            for x in range(3, 37):
                if x in (3, 36) or y in (3, 36):
                    if (x in (3, 4, 35, 36)) and (y in (3, 4, 35, 36)):
                        arr[y, x] = GOLD_LIGHT if (x <= 4 and y <= 4) else GOLD_MID
                    elif x == 3 or y == 3:
                        arr[y, x] = accent_hi
                    else:
                        arr[y, x] = accent_dk
                else:
                    arr[y, x] = TRANSPARENT
        # Inner crisp #141013 corner notches without touching the 32x32 clear window
        put_px(arr, 3, 3, OUTLINE)
        put_px(arr, 36, 3, OUTLINE)
        put_px(arr, 3, 36, OUTLINE)
        put_px(arr, 36, 36, OUTLINE)


def _fill_portrait_backdrop(
    arr: np.ndarray,
    top_col: RGBA,
    mid_col: RGBA,
    bot_col: RGBA,
    spark_col: Optional[RGBA] = None,
    sparks: Sequence[Tuple[int, int]] = (),
    glow_center: Optional[Tuple[int, int, int, RGBA]] = None,
) -> None:
    """Paint a stepped 3-band dithered backdrop inside the 34x34 portrait interior."""
    for y in range(3, 37):
        ry = y - 3
        for x in range(3, 37):
            if ry <= 10:
                col = top_col
            elif ry <= 12:
                col = top_col if ((x + y) & 1) == 0 else mid_col
            elif ry <= 22:
                col = mid_col
            elif ry <= 24:
                col = mid_col if ((x + y) & 1) == 0 else bot_col
            else:
                col = bot_col
            if glow_center is not None:
                gx, gy, rad, gcol = glow_center
                d2 = (x - gx) * (x - gx) + (y - gy) * (y - gy)
                if d2 <= rad * rad:
                    if d2 <= (rad * rad) // 2 or ((x + y) & 1) == 0:
                        col = gcol
            arr[y, x] = col
    if spark_col is not None:
        for sx, sy in sparks:
            put_px(arr, 3 + sx, 3 + sy, spark_col)


def _assert_grid_34(grid: Sequence[str], name: str) -> None:
    if len(grid) != 34:
        raise ValueError(f"{name}: expected 34 rows, got {len(grid)}")
    for idx, row in enumerate(grid):
        if len(row) != 34:
            raise ValueError(f"{name} row {idx}: expected len 34, got {len(row)}")


def build_portrait_the_void() -> Image.Image:
    """Floating blue primordial geode crystal in cosmic stardust shroud (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=(20, 26, 46, 255),
        mid_col=(26, 35, 62, 255),
        bot_col=(18, 22, 38, 255),
        spark_col=CYAN_LIGHT,
        sparks=(
            (3, 4), (29, 5), (6, 11), (27, 13), (4, 24), (30, 22),
            (8, 29), (25, 30), (13, 3), (22, 4),
        ),
        glow_center=(20, 19, 12, (32, 50, 86, 255)),
    )
    # Cross starlight accents in backdrop
    for sx, sy, col in ((5, 6, GOLD_LIGHT), (28, 8, CYAN_SPEC), (6, 26, CYAN_MID)):
        put_px(arr, 3 + sx, 3 + sy, col)
        put_px(arr, 3 + sx - 1, 3 + sy, CYAN_DARK)
        put_px(arr, 3 + sx + 1, 3 + sy, CYAN_DARK)
        put_px(arr, 3 + sx, 3 + sy - 1, CYAN_DARK)
        put_px(arr, 3 + sx, 3 + sy + 1, CYAN_DARK)

    grid = [
        "..................................",
        "................O.................",
        "...............OSO................",
        "..............OSSCO...............",
        ".............OSLLCCO..............",
        "............OSLLCCBB..............",
        "...........OSLLCCBBDO.............",
        "..........OSLLCCBBBDO.............",
        ".........OSLLCCBBBBDDO.....OO.....",
        ".....OO..OSLCCGGBBBDDO....OSCO....",
        "....OSCO.OSLCGWWGBBDDO....OCBO....",
        "....OCBO.OSLCGWWGBBDDO.....OO.....",
        ".....OO..OSLLCGGBBBDDO....GGG.....",
        "........GGOLLCCBBBBDDO..GGHHG.....",
        "......GGHHGLLCCBBBBDDO.GHHGO......",
        ".....GHHG.OLCCBBBBDDDO.GGO........",
        ".....GGO..OLCCBBBBDDDO............",
        ".........O.LCCBBBBDDDO............",
        "........G..OCCBBBBDDDO............",
        ".......GH..OCCBBBBDDDO............",
        ".......GG..O.CBBBBDDDO............",
        "........GG..O.BBBBDDDO...OO.......",
        ".........GG..O.BBBDDDO..OSCO......",
        "..........GGG.O.BBDDDO..OCBO......",
        "...........GGHGO.BDDDO...OO.......",
        "............GGHGO.DDDO............",
        "..............GGHGO.DO............",
        "................GGHOO.............",
        ".................OO...............",
        "..............c..s..c.............",
        ".............c...c...c............",
        "..................................",
        "..................................",
        "..................................",
    ]
    _assert_grid_34(grid, "the_void")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "S": CYAN_SPEC,
        "L": CYAN_LIGHT,
        "C": CYAN_MID,
        "B": CYAN_DARK,
        "D": (22, 42, 74, 255),
        "W": GOLD_SPEC,
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "c": (52, 118, 168, 255),
        "s": CYAN_LIGHT,
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Continuous front orbital band across crystal waist for clear 3D wrap
    for ox, oy, col in (
        (11, 20, GOLD_DARK),
        (12, 20, GOLD_MID),
        (13, 21, GOLD_LIGHT),
        (14, 21, GOLD_SPEC),
        (15, 21, GOLD_LIGHT),
        (16, 22, GOLD_LIGHT),
        (17, 22, GOLD_SPEC),
        (18, 22, GOLD_LIGHT),
        (19, 21, GOLD_MID),
        (20, 21, GOLD_MID),
        (21, 20, GOLD_DARK),
    ):
        put_px(arr, 3 + ox, 3 + oy, col)

    add_medallion_frame_40x40(arr, CYAN_LIGHT, CYAN_MID, CYAN_DARK)
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_captain_sera() -> Image.Image:
    """Steel plumed vanguard helm with red crest and warm determined eyes (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=SLATE_DARK,
        mid_col=SLATE_MID,
        bot_col=(38, 28, 38, 255),
        spark_col=GOLD_DARK,
        sparks=((4, 5), (29, 7)),
        glow_center=(24, 24, 10, (48, 34, 44, 255)),
    )

    grid = [
        "..................................",
        "............OOOOOOO...............",
        "..........OORRRRRPPOO.............",
        ".........ORRRRRRPPPRRO............",
        "........ORRRRRPPPRRddRO...........",
        "........ORRRRPPRRRdddO............",
        ".........ORRRRGGGddOO.............",
        "..........OOOGHHHGOO..............",
        ".........OOSSLLLLMMOO.............",
        "........OSLLLLLLLLMMDO............",
        ".......OSLLSSLLLLMMMDDO...........",
        ".......OSLLLLLLLLMMMDDO...........",
        "......OOGGGGGGGGGGGGGGOO..........",
        "......OMGHKKKKKKHHHHGMDDO.........",
        "......OMGOfFFFFMFFFFfMDDO.........",
        "......OMGOfkkFFMFFkkfMDDO.........",
        "......OMGOFWEFFMFFEWFMDDO.........",
        "......OMGOFBBFFMFFBBFMDDO.........",
        "......OMGOhFFFFfFFFFhMDDO.........",
        ".......OMGhhFFmmmFFhhMDDO.........",
        ".......OOMMhFFFFFFhMMDOO..........",
        "........OOMMhFFFFhMMDOO...........",
        ".........OOMMhhhhMMDOO............",
        "........OOGGMMMMMMGGOO............",
        "......OOSSLLGRRRRGLLMMOO..........",
        ".....OSSLLLLGGRRGGLLMMMDO.........",
        "....OSLLLLLMMGHHGGMMMMMDDO........",
        "....OSLLLLMMGMMMMGMMMMMDDO........",
        "...OOSLLLMMGGMMMMGGMMMMDDOO.......",
        "...OMMLLMMGGRRRRRRGGMMMMDDO.......",
        "...OMMMMMMGGRRddRRGGMMMMDDO.......",
        "...OMMMMMMGGRRddRRGGMMMMDDO.......",
        "...ODDDDDDGGRRRRRRGGDDDDDDO.......",
        "...OOOOOOOOOOOOOOOOOOOOOOOO.......",
    ]
    _assert_grid_34(grid, "captain_sera")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "P": (244, 152, 146, 255),
        "R": (212, 66, 74, 255),
        "d": (132, 30, 42, 255),
        "S": (232, 240, 250, 255),
        "L": (176, 190, 212, 255),
        "M": (110, 124, 148, 255),
        "D": (62, 74, 96, 255),
        "H": GOLD_LIGHT,
        "G": GOLD_MID,
        "K": GOLD_DARK,
        "F": (244, 206, 170, 255),
        "f": (220, 172, 134, 255),
        "k": (110, 64, 42, 255),
        "m": (184, 118, 96, 255),
        "h": (96, 56, 38, 255),
        "W": (252, 248, 236, 255),
        "E": (168, 92, 42, 255),
        "B": (68, 42, 32, 255),
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Refined steel nasal highlight and subtle cheek shading
    for fx, fy, col in (
        (15, 14, (176, 190, 212, 255)),
        (15, 15, (176, 190, 212, 255)),
        (15, 16, (110, 124, 148, 255)),
        (15, 17, (62, 74, 96, 255)),
        (11, 18, (216, 172, 136, 255)),
        (19, 18, (216, 172, 136, 255)),
        (13, 21, (214, 166, 128, 255)),
        (17, 21, (214, 166, 128, 255)),
    ):
        put_px(arr, 3 + fx, 3 + fy, col)

    add_medallion_frame_40x40(
        arr, (240, 118, 118, 255), (204, 62, 72, 255), (126, 30, 42, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_frontier_guard() -> Image.Image:
    """Iron kettle-helm watchman bust (40x40), fixing legacy CITY GUARD mismatch."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=(22, 28, 44, 255),
        mid_col=(30, 38, 58, 255),
        bot_col=(22, 26, 40, 255),
        spark_col=(134, 162, 206, 255),
        sparks=((4, 4), (28, 5), (30, 12)),
    )

    grid = [
        "..................................",
        "..................................",
        "..................................",
        "..............OOOOOO..............",
        "............OOSSLLMMOO............",
        "...........OSLLLLLMMMDO...........",
        "..........OSLLSSLLMMMMDO..........",
        ".........OSLLLLLLLMMMMDDO.........",
        "........OSLLLLLLLLMMMMDDDO........",
        ".......OOSLLGLMMMLGMMMDDDOO.......",
        ".....OOSSLLLLLLLLLMMMMMMMDDOO.....",
        "....OSSLLLLLLMMMMMMMMMMMMDDDDO....",
        "...OOGLLLLLMMMMMMMMMMMMMMDDDGOO...",
        "....OODDDDDDDDDDDDDDDDDDDDDDOO....",
        "......OOODDDDDDDDDDDDDDDDOOO......",
        "........OOfffFFFFFFFFfffOO........",
        "........OOkFWEFFFFFFEWfkOO........",
        "........OOfFBBFFFFFFBBffOO........",
        "........OOfFFFFFnnFFFFffOO........",
        "........OObfFFFFFFFFFFfbOO........",
        "........OObbFFFmmmmFFFbbOO........",
        ".........ObbbFFFFFFFFbbbO.........",
        ".........OObbbffffffbbbOO.........",
        "..........OObbbbbbbbbbOO..........",
        "........OOODDDGGHHGGDDDOOO........",
        "......OOBBLLLLDDGGDDLLLLBBOO......",
        ".....OBBLLLLBBDDDDDDBBLLLLBBO.....",
        "....OBBLLLLBBBBBBBBBBBBLLLLBBO....",
        "....OBBLLLBBBGGHHHHGGBBBLLLBBO....",
        "...OOBBLLBBBGGGHHHHGGGBBBLLBBOO...",
        "...ODDLLBBBBBBGGGGGGGBBBBBBDDDO...",
        "...ODDDDBBBBBBBBBBBBBBBBBBBDDDO...",
        "...ODDDDBBBBBBBBBBBBBBBBBBBDDDO...",
        "...OOOOOOOOOOOOOOOOOOOOOOOOOOOO...",
    ]
    _assert_grid_34(grid, "frontier_guard")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "S": (222, 232, 244, 255),
        "L": (160, 174, 196, 255),
        "M": (104, 118, 140, 255),
        "D": (58, 68, 86, 255),
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "F": (236, 196, 158, 255),
        "f": (200, 154, 118, 255),
        "k": (96, 66, 48, 255),
        "n": (176, 128, 96, 255),
        "m": (150, 98, 76, 255),
        "b": (86, 62, 48, 255),
        "W": (248, 244, 232, 255),
        "E": (76, 112, 148, 255),
        "B": (44, 58, 88, 255),
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Gambeson quilting stitches and metal gorget rivets
    for gx in (9, 13, 20, 24):
        put_px(arr, 3 + gx, 3 + 29, (64, 82, 118, 255))
        put_px(arr, 3 + gx, 3 + 31, (34, 44, 68, 255))
    put_px(arr, 3 + 12, 3 + 24, GOLD_SPEC)
    put_px(arr, 3 + 21, 3 + 24, GOLD_LIGHT)

    add_medallion_frame_40x40(
        arr, (132, 174, 224, 255), (84, 128, 184, 255), (46, 74, 114, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_mystic_veyra() -> Image.Image:
    """Hooded indigo-gold seer with glowing cyan Returned eyes (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=(22, 22, 42, 255),
        mid_col=(30, 28, 56, 255),
        bot_col=(20, 20, 38, 255),
        spark_col=CYAN_LIGHT,
        sparks=((4, 6), (29, 5), (5, 16), (28, 18), (6, 26), (27, 24)),
        glow_center=(20, 18, 11, (36, 36, 70, 255)),
    )

    grid = [
        "..................................",
        "..................................",
        "...............OOOO...............",
        ".............OOLLMMOO.............",
        "............OLLLLMMPPO............",
        "...........OLLLMMMMPPPO...........",
        "..........OLLMMMGGGMPPPO..........",
        ".........OLMMGGHHHHHGGPPO.........",
        "........OLMMGHHDDDDDHHGPPO........",
        ".......OLMMGHDDDDGDDDDHGPPO.......",
        ".......OLMGHDDDDGHGDDDDHGPO.......",
        "......OLMMGHDDDDDDD.DDDHGPP.......",
        "......OLMGHDDDDDDDDDDDDDHGP.......",
        "......OLMGHDDcCCDDDCCcDDHGP.......",
        "......OLMGHDcCSScDcSSCcDHGP.......",
        "......OLMGHDcCSScDcSSCcDHGP.......",
        "......OLMGHDDcCCDDDCCcDDHGP.......",
        "......OLMMGHDDDDDDDDDDDHGPP.......",
        ".......OLMGHDDDDDDDDDDDHGPO.......",
        ".......OLMMGHHDDDDDDDHHGPPO.......",
        "........OLMMGGHHHHHHHGGPPO........",
        "........OLLMMPPGGGGGPPMPPO........",
        ".......OLLMMPPPGGGGPPPMMPPO.......",
        "......OLLMMPPGHHCCCHHGPPMPPO......",
        ".....OLLMMPPGHHCSSSCHHGPPMPPO.....",
        "....OLLMMPPPGHHCCSCCHHGPPPMMPO....",
        "....OLMMMPPPGGHHCCCHHGGPPPMPPO....",
        "...OLLMMPPPPPGGHHHHHGGPPPPPMPPO...",
        "...OLMMPPPPGGGPPGGGPPGGGPPPPDPO...",
        "...OLMMPPPGGPPPPGGGPPPPGGPPPDPO...",
        "...OMMPPPGGPPPPPPGPPPPPPGGPPDPO...",
        "...OMMPPPGPPPPPPPPPPPPPPPGPPDPO...",
        "...ODDDDDGPPPPPPPPPPPPPPPGDDDPO...",
        "...OOOOOOOOOOOOOOOOOOOOOOOOOOOO...",
    ]
    # Replace the single stray '.' inside hood interior with 'D' cleanly
    grid = [
        row.replace("DDDDDDD.DDD", "DDDDDDDDDDD") for row in grid
    ]
    _assert_grid_34(grid, "mystic_veyra")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "L": (92, 86, 146, 255),
        "M": (64, 58, 108, 255),
        "P": (44, 40, 78, 255),
        "D": (24, 22, 42, 255),
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "c": (44, 118, 162, 255),
        "C": CYAN_MID,
        "S": CYAN_SPEC,
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Crisp outer hood edge on right where rows 11..17 touch column 27
    for ry in range(11, 18):
        put_px(arr, 3 + 27, 3 + ry, OUTLINE)
    # Specular forehead talisman glint
    put_px(arr, 3 + 17, 3 + 10, GOLD_SPEC)

    add_medallion_frame_40x40(
        arr, (164, 142, 232, 255), (118, 96, 192, 255), (68, 54, 124, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_archdruid_elowen() -> Image.Image:
    """Woodland elf archdruid with emerald leaf circlet and oak mantle (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=(22, 36, 34, 255),
        mid_col=(28, 48, 42, 255),
        bot_col=(20, 32, 30, 255),
        spark_col=(182, 240, 158, 255),
        sparks=((4, 6), (29, 7), (6, 18), (28, 20), (5, 28)),
        glow_center=(19, 17, 11, (36, 62, 50, 255)),
    )

    grid = [
        "..................................",
        "..................................",
        "...........OO......OO.............",
        "..........OLLO....OLLO............",
        ".........OELLOOOOOOLLEO...........",
        ".........OYeeBBBBBBeeYO...........",
        "........OYYeeEEEEEEeeYYO..........",
        ".......OYYBeELLGHHGLLEeBYYO.......",
        ".......OYBeELGHHSSHGGELeBYO.......",
        "......OYYBeELLGGGGGGLEEeBYYO......",
        "......OYBBeeEEEEEEEEEEeeBBYO......",
        "......OYBBBFFFFFFFFFFFFBBBYO......",
        ".....OYYBBFkFFFFFFFFFkFBBYYO......",
        ".....OYBBFFWGFFFFFFFFGWFFBBYO.....",
        "....OOBBBFFGEFFFFFFFFEGFFBBBOO....",
        "...OOFOBBFFFFFFFFFFFFFFFFBBOFOO...",
        "....OOfBBFFFFFFFnnFFFFFFFBBfOO....",
        ".....OOBBFFFFFFFFFFFFFFFFBBOO.....",
        ".....OYBBfFFFFFmmmmFFFFFfBBYO.....",
        ".....OYBBBffFFFFFFFFFFffBBBYO.....",
        ".....OYBBBBfffFFFFFFfffBBBBYO.....",
        ".....OYBBBBBBffffffffBBBBBBYO.....",
        ".....OYBBBBBBBBffffBBBBBBBBYO.....",
        ".....OYYBBBOOGGHHHHGGOOBBBYYO.....",
        "....OOttBBOeeGGHSSHGGeeOBBttOO....",
        "...OttTTtOeeEEEGGGGEEEeeOtTTttO...",
        "..OttTTttOeeEEEEGGEEEEeeOttTTttO..",
        "..OtTTtttOeeEEEEEEEEEEeeOtttTTtO..",
        "..OtTttttOeeEeeeGGeeeEeeOttttTtO..",
        "..OttttttOeeeeeeGGeeeeeeOttttttO..",
        "..OttttddOeeeeeeGGeeeeeeOddttttO..",
        "..OddddddOeeeeeeGGeeeeeeOddddddO..",
        "..OddddddOeeeeeeGGeeeeeeOddddddO..",
        "..OOOOOOOOOOOOOOOOOOOOOOOOOOOOOO..",
    ]
    _assert_grid_34(grid, "archdruid_elowen")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "Y": (212, 166, 98, 255),
        "B": (154, 108, 54, 255),
        "e": (46, 118, 66, 255),
        "E": (94, 190, 106, 255),
        "L": (176, 238, 156, 255),
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "S": GOLD_SPEC,
        "F": (246, 214, 180, 255),
        "f": (218, 174, 138, 255),
        "k": (118, 78, 48, 255),
        "W": (252, 250, 240, 255),
        "n": (196, 146, 114, 255),
        "m": (184, 116, 98, 255),
        "T": (122, 88, 58, 255),
        "t": (88, 62, 42, 255),
        "d": (58, 40, 30, 255),
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Bright emerald iris pixels inside eyes so they read distinctly elven
    put_px(arr, 3 + 12, 3 + 14, (64, 178, 92, 255))
    put_px(arr, 3 + 21, 3 + 14, (64, 178, 92, 255))
    put_px(arr, 3 + 11, 3 + 13, (252, 250, 242, 255))
    put_px(arr, 3 + 22, 3 + 13, (252, 250, 242, 255))

    add_medallion_frame_40x40(
        arr, (150, 224, 138, 255), (86, 178, 98, 255), (42, 106, 58, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_gate_watchman() -> Image.Image:
    """Heavy crimson-crested iron parapet visor bust (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=SLATE_DARK,
        mid_col=(36, 40, 56, 255),
        bot_col=(32, 26, 36, 255),
        spark_col=(218, 122, 74, 255),
        sparks=((4, 22), (6, 26), (29, 7)),
        glow_center=(8, 24, 9, (52, 34, 38, 255)),
    )

    grid = [
        "..................................",
        "..................................",
        "..........OOOOOOOOOOOOOO..........",
        ".........OPPRRRRRRRRRddOO.........",
        "........OPPRRRRRRRRRRRddRO........",
        "........ORRRRRRRRRRRRRdddO........",
        "........OORRRRRRRRRRRdddOO........",
        ".........OOGGHHHHHHGGGGOO.........",
        "........OOSSLLLLLLLLMMMDOO........",
        ".......OSSLLLLLLLLLLMMMMDDO.......",
        ".......OSLLSSLLLLLLLMMMMDDO.......",
        ".......OSLLLLLLMMLLLMMMMDDO.......",
        "......OODDDDDDDMMDDDDDDDDDOO......",
        "......OOSLLLLLLMMLLLMMMMDDOO......",
        "......OODDDDDDDMMDDDDDDDDDOO......",
        "......OODDEEDDDMMDDDDEEDDDDO......",
        "......OODDDDDDDMMDDDDDDDDDOO......",
        "......OOSLLLLLLMMLLLMMMMDDOO......",
        "......OOSLLGLLLMMLLLGMMMDDOO......",
        "......OOSLLLLLLMMLLLMMMMDDOO......",
        ".......OOSLDDLLMMLLDDMMDDOO.......",
        ".......OOSLLLLLMMLLLMMMMDOO.......",
        "........OOSLDDLLMMLDDMMDOO........",
        ".........OOSLLLMMLLMMMDOO.........",
        ".......OOODDDDDGGDDDDDDDOOO.......",
        ".....OORRLLMMMMGGMMMMLLRROO.......",
        "....ORRLLLLMMMMGGMMMMLLLLRRO......",
        "...ORRLLGLLMMMMGGMMMMLLGLLRRO.....",
        "...ORLLLLLLMMMMGGMMMMLLLLLLRO.....",
        "...ODLLMMMMDDDDGGDDDDMMMMLLDO.....",
        "...ODMMMMMMMMMMGGMMMMMMMMMMDO.....",
        "...ODDDDDDDDDDDGGDDDDDDDDDDDO.....",
        "...ODDDDDDDDDDDGGDDDDDDDDDDDO.....",
        "...OOOOOOOOOOOOOOOOOOOOOOOOOO.....",
    ]
    _assert_grid_34(grid, "gate_watchman")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "P": (236, 118, 114, 255),
        "R": (188, 48, 58, 255),
        "d": (118, 26, 36, 255),
        "S": (206, 214, 228, 255),
        "L": (146, 156, 174, 255),
        "M": (94, 102, 120, 255),
        "D": (46, 52, 66, 255),
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "E": (246, 206, 112, 255),
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Subtle brass rivets on heavy bastion pauldrons
    for rx, ry in ((7, 27), (25, 27), (16, 25), (16, 29)):
        put_px(arr, 3 + rx, 3 + ry, GOLD_LIGHT)

    add_medallion_frame_40x40(
        arr, (226, 98, 104, 255), (176, 46, 56, 255), (104, 24, 34, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_blacksmith_korrin() -> Image.Image:
    """Bearded master smith with brass forge goggles and ember glow (40x40)."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    _fill_portrait_backdrop(
        arr,
        top_col=(32, 24, 30, 255),
        mid_col=(46, 30, 32, 255),
        bot_col=(62, 32, 26, 255),
        spark_col=(252, 208, 108, 255),
        sparks=((4, 8), (29, 6), (28, 15), (30, 22), (5, 20), (26, 28)),
        glow_center=(32, 28, 15, (112, 46, 28, 255)),
    )
    # Rising bright ember motes on right side
    for ex, ey, col in (
        (28, 11, (244, 150, 56, 255)),
        (30, 17, (254, 220, 122, 255)),
        (29, 25, (236, 116, 42, 255)),
    ):
        put_px(arr, 3 + ex, 3 + ey, col)

    grid = [
        "..................................",
        "..................................",
        "............OOOOOOOOOO............",
        "..........OOkkKkkggkkkOO..........",
        ".........OkkKKKKkkkggkkkO.........",
        "........OkKKkkKKKKkkkkkkkO........",
        ".......OOGGGGGGOOOGGGGGGOO........",
        "......OOGHWCCCHGGGHWCCCHGOO.......",
        "......OOGHCCCCGGGGHCCCCGGOO.......",
        "......OOGGCCBBGGGGGGCCBGGOO.......",
        ".......OOGGGGGGOOOGGGGGGOO........",
        ".......OkFFFFFFFFFFFFFFffO........",
        ".......OkFFkkFFFFFFkkFFffO........",
        ".......OkFFWEFFFFFFEWFFfeO........",
        ".......OkFFddFFFFFFddFFfeO........",
        ".......OfFFFFFFnnFFFFFFeeO........",
        ".......OfFFFFFnnnnFFFFFeeO........",
        "......OOkkFFFkkkkkkFFFkkeOO.......",
        ".....OkkkKKKKKKKKKKKKKKkkeO.......",
        ".....OkkKKgKKKKmmKKKKgKKkeO.......",
        ".....OkkKKKKKKKmmKKKKKKKkeO.......",
        "......OkkKKgKKKKKKKKgKKkeO........",
        "......OkkkKKKKKKKKKKKKkkeO........",
        ".......OkkkKKgKKKKgKKkkeO.........",
        ".....OOAAkkkKKKKKKKKkkeAAOO.......",
        "....OAAAaAkkkKKKKKKkkeAaAAAO......",
        "...OAAaaAAAkkkkkkkkkkAAAaaAAO.....",
        "...OAaaGGAAAOkkkkkkOAAAGGaaAO.....",
        "...OAaaGGAAAOOkkkkOOAAAGGaaAO.....",
        "...OAaaaaAAAAAOOOOAAAAAaaaaAO.....",
        "...OAaaaaAAAAAAAAAAAAAAaaaaAO.....",
        "...OaaaaaAAaAAAAAAAAaAAaaaaaO.....",
        "...OaaaaaAAaAAAAAAAAaAAaaaaaO.....",
        "...OOOOOOOOOOOOOOOOOOOOOOOOOO.....",
    ]
    _assert_grid_34(grid, "blacksmith_korrin")
    pal: Dict[str, RGBA] = {
        "O": OUTLINE,
        "K": (138, 78, 48, 255),
        "k": (94, 50, 32, 255),
        "g": (162, 158, 168, 255),
        "G": GOLD_MID,
        "H": GOLD_LIGHT,
        "W": CYAN_SPEC,
        "C": (118, 206, 218, 255),
        "B": (58, 114, 134, 255),
        "F": (236, 184, 146, 255),
        "f": (200, 142, 108, 255),
        "e": (244, 154, 72, 255),
        "n": (184, 120, 88, 255),
        "d": (62, 42, 32, 255),
        "E": (96, 62, 38, 255),
        "m": (168, 96, 78, 255),
        "A": (74, 52, 42, 255),
        "a": (48, 34, 30, 255),
    }
    draw_grid_into(arr, 3, 3, grid, pal)
    # Forge rim highlight along right apron shoulder and brass buckle glints
    for rx, ry, col in (
        (25, 25, (238, 136, 58, 255)),
        (26, 26, (238, 136, 58, 255)),
        (26, 27, (196, 94, 42, 255)),
        (7, 27, GOLD_LIGHT),
        (23, 27, GOLD_LIGHT),
        (10, 7, GOLD_SPEC),
        (19, 7, GOLD_SPEC),
    ):
        put_px(arr, 3 + rx, 3 + ry, col)

    add_medallion_frame_40x40(
        arr, (248, 178, 86, 255), (218, 118, 44, 255), (138, 56, 26, 255)
    )
    return Image.fromarray(arr, mode="RGBA")


def build_portrait_returned_player_frame() -> Image.Image:
    """Blank modular 40x40 portrait socket frame with 100% transparent 32x32 window."""
    arr = np.zeros((40, 40, 4), dtype=np.uint8)
    add_medallion_frame_40x40(
        arr,
        accent_hi=CYAN_LIGHT,
        accent_mid=CYAN_MID,
        accent_dk=CYAN_DARK,
        transparent_inner_32=True,
    )
    return Image.fromarray(arr, mode="RGBA")


PORTRAIT_ROSTER: Tuple[Tuple[str, str, str, Any], ...] = (
    ("the_void", "THE VOID", "ONLY A FEW RETURN BEYOND THE SHROUD.", build_portrait_the_void),
    ("captain_sera", "CAPTAIN SERA", "STAND DOWN. THEY BEAR THE ORDER MARK.", build_portrait_captain_sera),
    ("frontier_guard", "FRONTIER GUARD", "HOLD THE ARCHWAY. CHECK EVERY SEAL.", build_portrait_frontier_guard),
    ("mystic_veyra", "MYSTIC VEYRA", "THE VEIL FRACTURES FASTER EVERY DUSK.", build_portrait_mystic_veyra),
    ("archdruid_elowen", "ARCHDRUID ELOWEN", "LIVING ROOTS ANSWER OUR CALL, INITIATE.", build_portrait_archdruid_elowen),
    ("gate_watchman", "GATE WATCHMAN", "SIGNAL THE PARAPET IF THE FOG SHIFTS.", build_portrait_gate_watchman),
    ("blacksmith_korrin", "BLACKSMITH KORRIN", "GOOD STEEL NEEDS HEAT AND STEADY HANDS.", build_portrait_blacksmith_korrin),
    ("returned_player_frame", "<PLAYER_NAME>", "DYNAMIC PLAYER AVATAR + LOCALIZED NAME.", build_portrait_returned_player_frame),
)


def build_dialogue_plate_chrome_313x48() -> Image.Image:
    """Modular text-free 313x48 dialogue plate chrome.

    Features:
      - 3-band dithered slate interior (#2B3247 / #222838 / #1A1E2C)
      - Beveled gold double border (#F1D27A / #C9A24B / #8A6A2E) + #141013 outline
      - Left 40x40 transparent portrait socket at (5, 5) with chamfered gold flange
      - Blank top nameplate tab (x=48..176, y=0..10) with zero hard-baked speaker text
      - Zero semi-transparent haze (100% binary 0/255 alpha) and 0% #000000
    """
    w, h = 313, 48
    arr = np.zeros((h, w, 4), dtype=np.uint8)

    def body_mask(x: int, y: int) -> bool:
        # Tapered ornate left and right side wings (x=0..4 and x=308..312)
        if 0 <= x <= 4:
            half_span = 4 + x * 3
            return (25 - half_span) <= y <= (25 + half_span)
        if 308 <= x <= 312:
            dx = 312 - x
            half_span = 4 + dx * 3
            return (25 - half_span) <= y <= (25 + half_span)
        if 5 <= x <= 307:
            # Main chamfered plate body (y=8..45)
            if (x == 5 or x == 307) and (y < 10 or y > 43):
                return False
            if (x == 6 or x == 306) and (y < 9 or y > 44):
                return False
            return 8 <= y <= 45
        return False

    mask = [[body_mask(x, y) for x in range(w)] for y in range(h)]
    for y in range(h):
        for x in range(w):
            if not mask[y][x]:
                continue
            is_edge = False
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or not mask[ny][nx]:
                    is_edge = True
                    break
            if is_edge:
                arr[y, x] = OUTLINE
            elif y <= 9 or x <= 4:
                arr[y, x] = SLATE_BEVEL if y <= 9 else SLATE_LIGHT
            elif y >= 44 or x >= 308:
                arr[y, x] = SLATE_DARK
            else:
                arr[y, x] = SLATE_MID

    # Side wing gold accents (symmetric on odd 313px canvas around x=156)
    for y_fin in range(22, 29):
        put_px(arr, 1, y_fin, GOLD_LIGHT if y_fin <= 24 else GOLD_DARK)
        put_px(arr, 311, y_fin, GOLD_MID if y_fin <= 24 else GOLD_DEEP)
    for y_w in range(17, 34):
        put_px(arr, 3, y_w, GOLD_MID if y_w <= 25 else GOLD_DARK)
        put_px(arr, 309, y_w, GOLD_MID if y_w <= 25 else GOLD_DARK)
    put_px(arr, 2, 25, GOLD_SPEC)
    put_px(arr, 310, 25, GOLD_LIGHT)

    # Gold beveled outer frame around reading panel (x=46..306, y=9..44)
    hline(arr, 46, 305, 9, GOLD_LIGHT)
    hline(arr, 46, 305, 10, GOLD_MID)
    hline(arr, 46, 305, 44, GOLD_DARK)
    hline(arr, 47, 304, 43, GOLD_MID)
    vline(arr, 306, 10, 43, GOLD_DARK)
    vline(arr, 305, 11, 42, GOLD_MID)

    # Crisp inner #141013 panel cut
    hline(arr, 47, 304, 11, OUTLINE)
    hline(arr, 47, 304, 42, OUTLINE)
    vline(arr, 47, 11, 42, OUTLINE)
    vline(arr, 304, 11, 42, OUTLINE)

    # Periodic gold specular notches along top bar
    for x in range(184, 300):
        if x % 16 in (0, 1):
            put_px(arr, x, 9, GOLD_SPEC)
        elif x % 8 == 4:
            put_px(arr, x, 10, GOLD_DARK)

    # Stepped 3-band dithered slate reading panel interior (x=48..303, y=12..41)
    fill_stepped_3band_slate(arr, 48, 12, 303, 41, inner_recess=True)

    # Top-right and bottom-left interior gold filigree brackets
    put_px(arr, 300, 12, GOLD_MID)
    put_px(arr, 301, 12, GOLD_LIGHT)
    put_px(arr, 302, 12, GOLD_SPEC)
    put_px(arr, 303, 12, GOLD_MID)
    put_px(arr, 303, 13, GOLD_LIGHT)
    put_px(arr, 302, 14, GOLD_DARK)
    put_px(arr, 303, 15, GOLD_DARK)

    put_px(arr, 48, 39, GOLD_DARK)
    put_px(arr, 48, 40, GOLD_MID)
    put_px(arr, 49, 40, GOLD_LIGHT)
    put_px(arr, 48, 41, GOLD_MID)
    put_px(arr, 50, 41, GOLD_DARK)

    # Top crown ornament centered over right portion of plate (x=226..254)
    hline(arr, 226, 254, 8, OUTLINE)
    hline(arr, 228, 252, 9, GOLD_MID)
    hline(arr, 234, 246, 8, GOLD_LIGHT)
    put_px(arr, 240, 7, OUTLINE)
    put_px(arr, 239, 8, GOLD_SPEC)
    put_px(arr, 240, 8, CYAN_LIGHT)
    put_px(arr, 241, 8, GOLD_SPEC)
    put_px(arr, 240, 9, CYAN_MID)

    # Bottom center clasp centered at exact midpoint x=156 (x=148..164, y=42..47)
    clasp = [
        "..OOOOOOOOOOOOO..",
        ".OGHHHHHHHHHHHGO.",
        "OGRMJJSSSSSJJMRGO",
        ".OODDMJCCCJMDDDO.",
        "...OODMMMMMDDO...",
        ".....OOOOOOO.....",
    ]
    clasp_pal = {
        "O": OUTLINE,
        "G": GOLD_DARK,
        "H": GOLD_LIGHT,
        "S": GOLD_SPEC,
        "M": GOLD_MID,
        "D": GOLD_DEEP,
        "R": SLATE_BEVEL,
        "J": CYAN_MID,
        "C": CYAN_LIGHT,
    }
    draw_grid_into(arr, 148, 42, clasp, clasp_pal)

    # Bottom rail rivets
    for rx in (78, 114, 198, 234, 270):
        put_px(arr, rx, 44, GOLD_LIGHT)
        put_px(arr, rx + 1, 44, GOLD_MID)
        put_px(arr, rx, 45, GOLD_DARK)

    # Bottom-right continue-caret dock well (x=296..307, y=40..47)
    fill_rect(arr, 296, 40, 307, 47, OUTLINE)
    fill_rect(arr, 297, 41, 306, 46, SLATE_DEEP)
    hline(arr, 297, 306, 40, GOLD_MID)
    hline(arr, 298, 305, 47, GOLD_DARK)
    vline(arr, 296, 41, 46, GOLD_DARK)
    vline(arr, 307, 41, 46, GOLD_DEEP)
    put_px(arr, 297, 40, GOLD_SPEC)
    put_px(arr, 306, 40, GOLD_LIGHT)
    put_px(arr, 301, 43, GOLD_DARK)
    put_px(arr, 302, 43, GOLD_MID)
    put_px(arr, 302, 44, GOLD_DARK)

    # Blank Modular Top Nameplate Tab (x=48..188, y=0..12) - ZERO hard-baked text!
    # Interior y=2..10 gives clean 9px height for 7px bitmap names + 1px shadow.
    tab_x0, tab_x1 = 48, 188
    fill_rect(arr, tab_x0 + 1, 0, tab_x1 - 1, 12, OUTLINE)
    fill_rect(arr, tab_x0, 1, tab_x1, 11, OUTLINE)
    # Right tapered finial on nameplate tab
    put_px(arr, tab_x1 + 1, 4, OUTLINE)
    put_px(arr, tab_x1 + 1, 5, GOLD_LIGHT)
    put_px(arr, tab_x1 + 1, 6, CYAN_LIGHT)
    put_px(arr, tab_x1 + 1, 7, GOLD_MID)
    put_px(arr, tab_x1 + 1, 8, OUTLINE)
    put_px(arr, tab_x1 + 2, 5, OUTLINE)
    put_px(arr, tab_x1 + 2, 6, GOLD_SPEC)
    put_px(arr, tab_x1 + 2, 7, OUTLINE)

    # Gold rim on nameplate tab
    hline(arr, tab_x0 + 2, tab_x1 - 2, 1, GOLD_LIGHT)
    hline(arr, tab_x0 + 2, tab_x1 - 2, 11, GOLD_MID)
    vline(arr, tab_x0 + 1, 2, 10, GOLD_LIGHT)
    vline(arr, tab_x1 - 1, 2, 10, GOLD_DARK)
    put_px(arr, tab_x0 + 1, 1, GOLD_SPEC)
    put_px(arr, tab_x1 - 1, 1, GOLD_LIGHT)

    # Stepped 2-band slate interior inside blank nameplate tab (y=2..10)
    for ty in range(2, 11):
        row_col = SLATE_LIGHT if ty <= 5 else SLATE_MID
        hline(arr, tab_x0 + 2, tab_x1 - 2, ty, row_col)
    hline(arr, tab_x0 + 2, tab_x1 - 2, 2, SLATE_BEVEL)

    # Small left crest socket pip + gold divider (leaves x=62..185 completely blank!)
    put_px(arr, tab_x0 + 5, 5, GOLD_LIGHT)
    put_px(arr, tab_x0 + 4, 6, GOLD_MID)
    put_px(arr, tab_x0 + 5, 6, CYAN_LIGHT)
    put_px(arr, tab_x0 + 6, 6, GOLD_MID)
    put_px(arr, tab_x0 + 5, 7, GOLD_DARK)
    vline(arr, tab_x0 + 10, 3, 9, GOLD_DARK)
    put_px(arr, tab_x0 + 10, 3, GOLD_LIGHT)

    # Left 40x40 Portrait Socket at (5..44, 5..44) with gold outer mounting flange (4..45, 4..45)
    # Outer flange sits 1px outside the 40x40 portrait socket; interior 40x40 chamfered well is alpha=0!
    sx0, sy0, sx1, sy1 = 5, 5, 44, 44
    for y in range(sy0 - 1, sy1 + 2):
        for x in range(sx0 - 1, sx1 + 2):
            # Flange bounds
            fx = min(x - (sx0 - 1), (sx1 + 1) - x)
            fy = min(y - (sy0 - 1), (sy1 + 1) - y)
            if fx + fy < 2:
                continue
            if sx0 <= x <= sx1 and sy0 <= y <= sy1:
                px = min(x - sx0, sx1 - x)
                py = min(y - sy0, sy1 - y)
                if px + py < 2:
                    arr[y, x] = OUTLINE
                else:
                    # 100% transparent 40x40 portrait socket cutout
                    arr[y, x] = TRANSPARENT
            else:
                if fx == 0 or fy == 0 or fx + fy == 2:
                    arr[y, x] = OUTLINE
                else:
                    arr[y, x] = GOLD_MID

    # Gold mounting lugs flanking the portrait socket
    for lx in (9, 39):
        put_px(arr, lx, 4, GOLD_LIGHT)
        put_px(arr, lx + 1, 4, GOLD_MID)
        put_px(arr, lx, 45, GOLD_MID)
        put_px(arr, lx + 1, 45, GOLD_DARK)
    # Vertical gold rail bridging portrait socket and reading panel
    for y in range(12, 42):
        d_mid = abs(y - 26)
        col = GOLD_LIGHT if d_mid <= 3 else (GOLD_MID if d_mid <= 9 else GOLD_DARK)
        put_px(arr, 46, y, col)

    return Image.fromarray(arr, mode="RGBA")


def build_showcase_plate_preview(
    plate: Image.Image,
    portrait: Image.Image,
    speaker_name: str,
    sample_line: str,
    is_player_frame: bool = False,
) -> Image.Image:
    """Compose a showcase preview of the modular 313x48 plate with a portrait and dynamic text."""
    out = plate.copy()
    if is_player_frame:
        # Render a crisp 32x32 sample player head behind the transparent player socket
        head = np.zeros((40, 40, 4), dtype=np.uint8)
        # 8x8 stylized Returned adventurer face scaled 4x into x=4..35, y=4..35
        face_8 = [
            "HHHHHHHH",
            "HHHHHHHH",
            "HFFFFFFH",
            "FWBFFBWF",
            "FFFFFFFF",
            "FFmmmmFF",
            "FFbbbbFF",
            "OObbbbOO",
        ]
        fpal = {
            "H": (78, 52, 36, 255),
            "F": (236, 192, 154, 255),
            "W": (246, 244, 236, 255),
            "B": (68, 162, 212, 255),
            "m": (192, 134, 102, 255),
            "b": (106, 70, 48, 255),
            "O": (48, 62, 92, 255),
        }
        for fy, row in enumerate(face_8):
            for fx, ch in enumerate(row):
                fill_rect(head, 4 + fx * 4, 4 + fy * 4, 7 + fx * 4, 7 + fy * 4, fpal[ch])
        out.alpha_composite(Image.fromarray(head, mode="RGBA"), (5, 5))
    out.alpha_composite(portrait, (5, 5))

    arr = np.array(out, dtype=np.uint8)
    # Dynamic speaker name inside the blank nameplate tab (y=3..10, x=62..185)
    draw_pixel_text(arr, 63, 3, speaker_name, GOLD_SPEC, scale=1, spacing=1, shadow=OUTLINE)
    # Dynamic dialogue line inside the 3-band slate panel
    draw_pixel_text(arr, 54, 17, sample_line, IVORY_TEXT, scale=1, spacing=1, shadow=OUTLINE)
    draw_pixel_text(
        arr,
        54,
        28,
        "MODULAR CHROME - DYNAMIC ADVENTURE TEXT",
        IVORY_DIM,
        scale=1,
        spacing=1,
        shadow=OUTLINE,
    )
    return Image.fromarray(arr, mode="RGBA")


def build_exotic_dialog_frame_320x180() -> Image.Image:
    """Fixed 320x180 exotic_dialog_frame.png placed under font/.

    Fixes every defect from the legacy 800x600 gui/exotic_dialog_frame.png:
      - Integer 1:1 GUI-scale aligned 320x180 canvas (16:9 exact parity)
      - Unified 3-band dithered slate (#1A1E2C/#222838/#2B3247) + gold (#8A6A2E/#C9A24B/#F1D27A)
        across outer frame, header bar, text pane (zero mismatched brown!), and bottom dock
      - 100% transparent (alpha=0) left portrait window at x=22..109, y=46..137 (88x92, zero #000000!)
      - Zero hard-baked [ESC] / [1-4] / [CLICK] conflicting hints
      - Zero semi-transparent pixels and consistent #141013 outlines
    """
    w, h = 320, 180
    arr = np.zeros((h, w, 4), dtype=np.uint8)

    # Outer main panel body (x=8..311, y=6..173) with 2px chamfered corners
    ox0, oy0, ox1, oy1 = 8, 6, 311, 173
    for y in range(oy0, oy1 + 1):
        for x in range(ox0, ox1 + 1):
            dx = min(x - ox0, ox1 - x)
            dy = min(y - oy0, oy1 - y)
            if dx + dy < 2:
                continue
            if dx == 0 or dy == 0 or dx + dy == 2:
                arr[y, x] = OUTLINE
            elif dx == 1 or dy == 1 or dx + dy == 3:
                arr[y, x] = GOLD_LIGHT if (y == oy0 + 1 or x == ox0 + 1) else GOLD_DARK
            elif dx == 2 or dy == 2:
                arr[y, x] = GOLD_MID
            elif dx == 3 or dy == 3:
                arr[y, x] = OUTLINE
            else:
                # Subtle stepped 3-band slate outer mat
                if y < 60:
                    arr[y, x] = SLATE_LIGHT if ((x + y) % 4 == 0) else SLATE_MID
                elif y < 120:
                    arr[y, x] = SLATE_MID
                else:
                    arr[y, x] = SLATE_DARK if ((x + y) % 4 == 0) else SLATE_MID

    # Outer corner rivets and top-center crown diamond (x=154..165, y=2..7)
    for gx, gy in ((10, 8), (309, 8), (10, 171), (309, 171)):
        put_px(arr, gx, gy, GOLD_SPEC if gy == 8 else GOLD_LIGHT)
    crown = [
        ".....OO.....",
        "....OGGO....",
        "...OGHHGO...",
        "..OGHSSHGO..",
        ".OGHMCCMHGO.",
        "OOGGMMMMGGOO",
    ]
    crown_pal = {
        "O": OUTLINE,
        "G": GOLD_DARK,
        "M": GOLD_MID,
        "H": GOLD_LIGHT,
        "S": GOLD_SPEC,
        "C": CYAN_LIGHT,
    }
    draw_grid_into(arr, 154, 1, crown, crown_pal)

    def draw_framed_box(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        transparent_center: bool = False,
        slate_bands: bool = True,
    ) -> None:
        # Outer #141013 outline
        hline(arr, x0, x1, y0, OUTLINE)
        hline(arr, x0, x1, y1, OUTLINE)
        vline(arr, x0, y0, y1, OUTLINE)
        vline(arr, x1, y0, y1, OUTLINE)
        # Beveled gold rim (inset 1)
        hline(arr, x0 + 1, x1 - 1, y0 + 1, GOLD_LIGHT)
        vline(arr, x0 + 1, y0 + 1, y1 - 1, GOLD_LIGHT)
        hline(arr, x0 + 1, x1 - 1, y1 - 1, GOLD_DARK)
        vline(arr, x1 - 1, y0 + 1, y1 - 1, GOLD_DARK)
        # Mid gold fillet (inset 2)
        hline(arr, x0 + 2, x1 - 2, y0 + 2, GOLD_MID)
        hline(arr, x0 + 2, x1 - 2, y1 - 2, GOLD_DEEP)
        vline(arr, x0 + 2, y0 + 2, y1 - 2, GOLD_MID)
        vline(arr, x1 - 2, y0 + 2, y1 - 2, GOLD_DARK)
        # Inner crisp #141013 cut (inset 3)
        hline(arr, x0 + 3, x1 - 3, y0 + 3, OUTLINE)
        hline(arr, x0 + 3, x1 - 3, y1 - 3, OUTLINE)
        vline(arr, x0 + 3, y0 + 3, y1 - 3, OUTLINE)
        vline(arr, x1 - 3, y0 + 3, y1 - 3, OUTLINE)
        # Corner specular pips
        put_px(arr, x0 + 1, y0 + 1, GOLD_SPEC)
        put_px(arr, x1 - 1, y0 + 1, GOLD_LIGHT)
        put_px(arr, x0 + 1, y1 - 1, GOLD_MID)
        put_px(arr, x1 - 1, y1 - 1, GOLD_DEEP)
        # Interior fill
        if transparent_center:
            fill_rect(arr, x0 + 4, y0 + 4, x1 - 4, y1 - 4, TRANSPARENT)
        elif slate_bands:
            fill_stepped_3band_slate(arr, x0 + 4, y0 + 4, x1 - 4, y1 - 4, inner_recess=True)

    # 1. Top Header / Speaker Nameplate Bar (x=42..277, y=14..35) - text-free
    draw_framed_box(42, 14, 277, 35, transparent_center=False, slate_bands=True)
    # Flanking primordial crystal pips inside header bar
    crystal_pip = [
        "..O..",
        ".OSO.",
        "OSLCO",
        "OLCBO",
        ".OGO.",
        "..O..",
    ]
    cpal = {
        "O": OUTLINE,
        "S": CYAN_SPEC,
        "L": CYAN_LIGHT,
        "C": CYAN_MID,
        "B": CYAN_DARK,
        "G": GOLD_LIGHT,
    }
    draw_grid_into(arr, 52, 21, crystal_pip, cpal)
    draw_grid_into(arr, 263, 21, crystal_pip, cpal)
    # Subtle ornamental gold divider at bottom of header bar
    hline(arr, 86, 233, 30, GOLD_DARK)
    hline(arr, 110, 209, 30, GOLD_MID)
    put_px(arr, 159, 30, GOLD_SPEC)
    put_px(arr, 160, 30, CYAN_LIGHT)
    put_px(arr, 159, 29, GOLD_LIGHT)
    put_px(arr, 160, 31, GOLD_DARK)

    # 2. Left Portrait Window (outer bezel x=18..113, y=42..141; transparent cutout x=22..109, y=46..137)
    draw_framed_box(18, 42, 113, 141, transparent_center=True, slate_bands=False)
    # Subtle outer frame corner studs around the transparent portrait window
    for sx, sy in ((21, 45), (110, 45), (21, 138), (110, 138)):
        put_px(arr, sx, sy, GOLD_MID)

    # 3. Right Unified Slate Dialogue & Choice Pane (x=120..301, y=42..141) - ZERO brown!
    draw_framed_box(120, 42, 301, 141, transparent_center=False, slate_bands=True)
    # Top and bottom subtle gold divider rules inside the slate reading pane
    for ry in (52, 131):
        hline(arr, 144, 277, ry, GOLD_DARK)
        hline(arr, 168, 253, ry, GOLD_MID)
        put_px(arr, 210, ry, CYAN_LIGHT)
        put_px(arr, 211, ry, GOLD_SPEC)
        put_px(arr, 209, ry, GOLD_LIGHT)
        put_px(arr, 212, ry, GOLD_LIGHT)
    # Subtle corner L-filigree inside reading pane
    for fx, fy, dx, dy in (
        (126, 48, 1, 1),
        (295, 48, -1, 1),
        (126, 135, 1, -1),
        (295, 135, -1, -1),
    ):
        put_px(arr, fx, fy, GOLD_LIGHT)
        put_px(arr, fx + dx, fy, GOLD_MID)
        put_px(arr, fx + dx * 2, fy, GOLD_DARK)
        put_px(arr, fx, fy + dy, GOLD_MID)
        put_px(arr, fx, fy + dy * 2, GOLD_DARK)

    # 4. Bottom Action Dock Bar (x=18..301, y=147..166) - 100% BLANK, zero hard-baked keybinds!
    draw_framed_box(18, 147, 301, 166, transparent_center=False, slate_bands=True)
    # Minimal centered ornamental gold pip at top edge of bottom dock
    put_px(arr, 159, 148, GOLD_SPEC)
    put_px(arr, 160, 148, CYAN_LIGHT)

    return Image.fromarray(arr, mode="RGBA")


def build_fire_wash_frame(frame_idx: int, total_frames: int = 8) -> Image.Image:
    """Zero-mixel 320x180 fire_wash vignette frame (1:1 parity, 0/255 alpha, 0% #000000)."""
    w, h = 320, 180
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    phase = 2.0 * math.pi * (frame_idx / float(total_frames))

    # Fire palette from outer soot edge to hot inner core (zero #000000)
    c_soot: RGBA = (68, 22, 28, 255)
    c_red: RGBA = (138, 36, 38, 255)
    c_verm: RGBA = (198, 72, 36, 255)
    c_orange: RGBA = (232, 138, 44, 255)
    c_gold: RGBA = (246, 200, 90, 255)
    c_hot: RGBA = (254, 240, 182, 255)

    # Vectorized border-distance + multi-harmonic tongue field
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) * 0.5) / (w * 0.5)   # -1..1
    ny = (yy - (h - 1) * 0.5) / (h * 0.5)   # -1..1

    # Edge proximity: stronger along bottom and corners, clean open center
    dist_left = xx / 34.0
    dist_right = (w - 1 - xx) / 34.0
    dist_top = yy / 22.0
    dist_bot = (h - 1 - yy) / 32.0
    edge_min = np.minimum(np.minimum(dist_left, dist_right), np.minimum(dist_top, dist_bot))

    # Corner boost for classic cinematic vignette frame
    corner_r = np.sqrt(nx * nx + ny * ny)
    corner_boost = np.clip((corner_r - 0.92) * 1.45, 0.0, 0.75)

    # Periodic traveling flame tongues around all four borders with sharp organic peaks
    wave_x = (
        0.20 * np.sin(xx * 0.11 + phase)
        + 0.14 * np.sin(xx * 0.25 - phase * 2.0 + 1.1)
        + 0.09 * np.cos(xx * 0.43 + phase + 0.4)
    )
    wave_y = (
        0.18 * np.sin(yy * 0.14 - phase)
        + 0.12 * np.cos(yy * 0.29 + phase * 2.0)
        + 0.08 * np.sin(yy * 0.45 - phase)
    )
    heat = (1.0 - edge_min) + corner_boost + wave_x * 0.72 + wave_y * 0.62

    # Ordered 4x4 Bayer dithering for crisp 1-bit alpha edge without anti-alias haze
    bayer = np.array(BAYER_4X4, dtype=np.float32) / 16.0
    bayer_tiled = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]

    # Map continuous heat to discrete bands with crisp dither transitions
    visible = heat > (0.16 + 0.22 * bayer_tiled)

    # Rich dark-fantasy ember gradient: soot outer rim -> crimson -> vermilion -> orange -> gold tips
    dither_heat = heat + (bayer_tiled - 0.5) * 0.18
    for mask_cond, col in (
        (visible & (dither_heat >= 0.94), c_soot),
        (visible & (dither_heat >= 0.74) & (dither_heat < 0.94), c_red),
        (visible & (dither_heat >= 0.54) & (dither_heat < 0.74), c_verm),
        (visible & (dither_heat >= 0.36) & (dither_heat < 0.54), c_orange),
        (visible & (dither_heat >= 0.21) & (dither_heat < 0.36), c_gold),
        (visible & (dither_heat < 0.21), c_hot),
    ):
        arr[mask_cond] = col

    # Crisp 1px #141013 outermost corner framing pixels so vignette blends cleanly on dark edges
    outer_border = visible & (edge_min < 0.04) & (dither_heat > 1.05)
    arr[outer_border] = OUTLINE

    # Rising periodic ember sparks near border zones (smooth 8-frame upward drift)
    for idx in range(28):
        seed_x = (idx * 53 + 17) % (w - 16) + 8
        band = idx % 4
        if band == 0:
            # Bottom rising cinders
            base_y = h - 14 - ((idx * 13) % 26)
            sy = base_y - int((frame_idx * 3) % 24)
            sx = seed_x + int(round(math.sin(phase + idx) * 2.0))
        elif band == 1:
            # Left rising cinders
            sx = 10 + ((idx * 7) % 24) + int(round(math.cos(phase + idx) * 2.0))
            sy = 26 + ((idx * 23 - frame_idx * 7) % (h - 52))
        elif band == 2:
            # Right rising cinders
            sx = w - 11 - ((idx * 7) % 24) + int(round(math.sin(phase + idx) * 2.0))
            sy = 26 + ((idx * 29 - frame_idx * 7) % (h - 52))
        else:
            # Top corner drifting embers
            sx = (14 + (idx * 19) % 52) if (idx % 8 == 3) else (w - 15 - (idx * 19) % 52)
            sy = 12 + ((idx * 11 + frame_idx * 2) % 20)

        col = c_hot if (idx + frame_idx) % 2 == 0 else c_gold
        put_px(arr, sx, sy, col)
        if (idx + frame_idx) % 3 == 0:
            # Crisp 3x3 cross sparkle
            put_px(arr, sx - 1, sy, c_orange)
            put_px(arr, sx + 1, sy, c_orange)
            put_px(arr, sx, sy - 1, c_orange)
            put_px(arr, sx, sy + 1, c_orange)

    return Image.fromarray(arr, mode="RGBA")


def build_rise_rune_vignette_frame(frame_idx: int, total_frames: int = 8) -> Image.Image:
    """Zero-mixel 320x180 rise_rune_vignette frame (1:1 parity, 0/255 alpha, 0% #000000)."""
    w, h = 320, 180
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    phase = 2.0 * math.pi * (frame_idx / float(total_frames))

    c_navy: RGBA = SLATE_DARK
    c_indigo: RGBA = (30, 56, 94, 255)
    c_azure: RGBA = (45, 108, 158, 255)
    c_cyan: RGBA = (87, 178, 220, 255)
    c_ice: RGBA = (174, 230, 250, 255)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) * 0.5) / (w * 0.5)
    ny = (yy - (h - 1) * 0.5) / (h * 0.5)

    dist_left = xx / 30.0
    dist_right = (w - 1 - xx) / 30.0
    dist_top = yy / 22.0
    dist_bot = (h - 1 - yy) / 24.0
    edge_min = np.minimum(np.minimum(dist_left, dist_right), np.minimum(dist_top, dist_bot))

    corner_r = np.sqrt(nx * nx + ny * ny)
    corner_boost = np.clip((corner_r - 0.94) * 1.40, 0.0, 0.72)

    wave_x = (
        0.13 * np.sin(xx * 0.09 - phase)
        + 0.09 * np.cos(xx * 0.19 + phase * 2.0)
    )
    wave_y = (
        0.14 * np.sin(yy * 0.12 - phase)
        + 0.08 * np.cos(yy * 0.25 - phase * 2.0 + 0.7)
    )
    aura = (1.0 - edge_min) + corner_boost + wave_x * 0.60 + wave_y * 0.60

    bayer = np.array(BAYER_4X4, dtype=np.float32) / 16.0
    bayer_tiled = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]

    visible = aura > (0.16 + 0.18 * bayer_tiled)
    dither_aura = aura + (bayer_tiled - 0.5) * 0.14

    for mask_cond, col in (
        (visible & (dither_aura >= 0.92), c_navy),
        (visible & (dither_aura >= 0.72) & (dither_aura < 0.92), c_indigo),
        (visible & (dither_aura >= 0.50) & (dither_aura < 0.72), c_azure),
        (visible & (dither_aura >= 0.30) & (dither_aura < 0.50), c_cyan),
        (visible & (dither_aura < 0.30), c_ice),
    ):
        arr[mask_cond] = col

    # Subtle pulsing 5x7 geometric pixel-runes along left and right borders
    rune_glyphs = (
        ["..#..", ".#.#.", "#...#", ".#.#.", "..#.."],
        [".###.", "..#..", "#####", "..#..", ".###."],
        ["#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
        ["..#..", ".###.", "#.#.#", ".###.", "..#.."],
    )
    rune_positions = (
        (10, 34), (10, 76), (10, 118), (10, 148),
        (w - 15, 34), (w - 15, 76), (w - 15, 118), (w - 15, 148),
        (46, 8), (268, 8), (46, h - 13), (268, h - 13),
    )
    for r_idx, (rx, ry) in enumerate(rune_positions):
        # Sequential wave brightening across the 8 frames
        dist_phase = abs(((frame_idx - r_idx) % total_frames) - 3)
        if dist_phase <= 1:
            r_col = GOLD_LIGHT if (r_idx % 3 == 0) else CYAN_SPEC
        elif dist_phase == 2:
            r_col = c_ice
        else:
            r_col = c_cyan
        glyph = rune_glyphs[r_idx % len(rune_glyphs)]
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell == "#":
                    put_px(arr, rx + gx, ry + gy, r_col)

    # Ascending stardust diamond motes (smooth 8-frame loop)
    for idx in range(24):
        side = idx % 2
        sx = (20 + (idx * 11) % 24) if side == 0 else (w - 21 - (idx * 11) % 24)
        sy = 18 + ((idx * 29 - frame_idx * 9) % (h - 36))
        col = GOLD_LIGHT if (idx % 5 == 0) else CYAN_SPEC
        put_px(arr, sx, sy, col)
        if (idx + frame_idx) % 2 == 0:
            put_px(arr, sx - 1, sy, c_cyan)
            put_px(arr, sx + 1, sy, c_cyan)
            put_px(arr, sx, sy - 1, c_cyan)
            put_px(arr, sx, sy + 1, c_cyan)

    return Image.fromarray(arr, mode="RGBA")


def build_letterbox_bar(is_top: bool) -> Image.Image:
    """Zero-mixel 320x24 cinematic letterbox bar matching 320x180 UI parity."""
    w, h = 320, 24
    arr = np.zeros((h, w, 4), dtype=np.uint8)

    # Stepped 3-band dark slate body (darkest toward outer viewport edge)
    for y in range(h):
        dist_inner = (h - 1 - y) if is_top else y
        for x in range(w):
            if dist_inner == 0:
                col = OUTLINE
            elif dist_inner == 1:
                col = GOLD_LIGHT if is_top else GOLD_MID
            elif dist_inner == 2:
                col = GOLD_DARK if is_top else GOLD_LIGHT
            elif dist_inner == 3:
                col = OUTLINE
            elif dist_inner <= 6:
                col = SLATE_LIGHT if ((x + y) & 1) == 0 else SLATE_MID
            elif dist_inner <= 11:
                col = SLATE_MID
            elif dist_inner <= 13:
                col = SLATE_MID if ((x + y) & 1) == 0 else SLATE_DARK
            else:
                col = SLATE_DARK
            arr[y, x] = col

    # Subtle ornamental gold hairline & center diamond clasp on inner rail
    y_trim = (h - 2) if is_top else 1
    y_sub = (h - 3) if is_top else 2
    y_orn = (h - 6) if is_top else 5
    hline(arr, 88, 231, y_orn, GOLD_DARK)
    hline(arr, 118, 201, y_orn, GOLD_MID)
    for x in (88, 118, 201, 231):
        put_px(arr, x, y_orn, GOLD_LIGHT)
    # Center diamond pip at x=159..160
    put_px(arr, 159, y_orn - 1, GOLD_LIGHT)
    put_px(arr, 160, y_orn - 1, GOLD_LIGHT)
    put_px(arr, 158, y_orn, GOLD_MID)
    put_px(arr, 159, y_orn, CYAN_LIGHT)
    put_px(arr, 160, y_orn, GOLD_SPEC)
    put_px(arr, 161, y_orn, GOLD_MID)
    put_px(arr, 159, y_orn + 1, GOLD_DARK)
    put_px(arr, 160, y_orn + 1, GOLD_DARK)

    # Periodic gold glints along the main letterbox trim
    for x in range(16, w - 16, 32):
        put_px(arr, x, y_trim, GOLD_SPEC)
        put_px(arr, x + 1, y_sub, GOLD_MID)

    return Image.fromarray(arr, mode="RGBA")


def audit_image(img: Image.Image, expected_size: Tuple[int, int], label: str) -> Dict[str, Any]:
    """Enforce strict Wave v12 pixel-art invariants on every exported PNG."""
    arr = np.array(img.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    if (w, h) != expected_size:
        raise ValueError(f"{label}: expected {expected_size}, got {(w, h)}")
    alpha = arr[:, :, 3]
    semi_transparent = int(np.sum((alpha > 0) & (alpha < 255)))
    opaque_mask = alpha == 255
    rgb = arr[:, :, :3]
    pure_black = int(
        np.sum(opaque_mask & (rgb[:, :, 0] == 0) & (rgb[:, :, 1] == 0) & (rgb[:, :, 2] == 0))
    )
    outline_px = int(
        np.sum(
            opaque_mask
            & (rgb[:, :, 0] == OUTLINE[0])
            & (rgb[:, :, 1] == OUTLINE[1])
            & (rgb[:, :, 2] == OUTLINE[2])
        )
    )
    unique_opaque_colors = int(len(np.unique(rgb[opaque_mask].reshape(-1, 3), axis=0))) if np.any(opaque_mask) else 0
    if semi_transparent != 0:
        raise ValueError(f"{label}: found {semi_transparent} semi-transparent pixels")
    if pure_black != 0:
        raise ValueError(f"{label}: found {pure_black} #000000 pure black pixels")
    return {
        "label": label,
        "width": w,
        "height": h,
        "opaque_pixels": int(np.sum(opaque_mask)),
        "transparent_pixels": int(np.sum(alpha == 0)),
        "semi_transparent_pixels": semi_transparent,
        "pure_black_pixels": pure_black,
        "outline_141013_pixels": outline_px,
        "unique_opaque_colors": unique_opaque_colors,
    }


def save_audited_png(
    img: Image.Image, path: Path, expected_size: Tuple[int, int], label: str
) -> Dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    stats = audit_image(img, expected_size, label)
    img.save(path, format="PNG", optimize=True)
    stats["path"] = str(path)
    stats["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    stats["bytes"] = path.stat().st_size
    return stats


def make_checkerboard(w: int, h: int, tile: int = 8) -> Image.Image:
    """Subtle slate checkerboard to prove 100% alpha=0 cutouts on the proof sheet."""
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    c1: RGBA = (36, 42, 58, 255)
    c2: RGBA = (48, 56, 76, 255)
    yy, xx = np.mgrid[0:h, 0:w]
    mask = ((xx // tile) + (yy // tile)) % 2 == 0
    arr[mask] = c1
    arr[~mask] = c2
    return Image.fromarray(arr, mode="RGBA")


def scale_nn(img: Image.Image, factor: int) -> Image.Image:
    return img.resize((img.width * factor, img.height * factor), Image.Resampling.NEAREST)


def build_proof_sheet(
    portraits: Dict[str, Image.Image],
    plate_blank: Image.Image,
    plate_previews: Dict[str, Image.Image],
    dialog_frame: Image.Image,
    fire_frames: List[Image.Image],
    rune_frames: List[Image.Image],
    lb_top: Image.Image,
    lb_bot: Image.Image,
    audit_rows: Sequence[Dict[str, Any]],
) -> Image.Image:
    """Render a crisp nearest-neighbor proof sheet for visual review."""
    W = 1360
    H = 2160
    canvas = np.zeros((H, W, 4), dtype=np.uint8)
    canvas[:, :] = (20, 24, 36, 255)

    # Top title banner
    fill_rect(canvas, 0, 0, W - 1, 56, SLATE_DARK)
    hline(canvas, 0, W - 1, 56, GOLD_MID)
    hline(canvas, 0, W - 1, 57, OUTLINE)
    draw_pixel_text(
        canvas,
        24,
        14,
        "EXOTIC CUTSCENE PORTRAITS, MODULAR DIALOGUE PLATE, 320X180 DIALOG FRAME & ZERO-MIXEL OVERLAYS",
        GOLD_LIGHT,
        scale=2,
        spacing=1,
    )
    draw_pixel_text(
        canvas,
        24,
        36,
        "0% ANTI-ALIAS HAZE | 0% #000000 | #141013 OUTLINE | 3-BAND SLATE #1A1E2C/#222838/#2B3247 + GOLD #8A6A2E/#C9A24B/#F1D27A",
        IVORY_DIM,
        scale=1,
        spacing=1,
    )

    out_im = Image.fromarray(canvas, mode="RGBA")

    def section_header(y: int, title: str) -> None:
        arr = np.array(out_im, dtype=np.uint8)
        fill_rect(arr, 20, y, W - 21, y + 20, SLATE_MID)
        hline(arr, 20, W - 21, y, GOLD_DARK)
        hline(arr, 20, W - 21, y + 20, OUTLINE)
        draw_pixel_text(arr, 30, y + 7, title, GOLD_SPEC, scale=1, spacing=1)
        out_im.paste(Image.fromarray(arr, mode="RGBA"))

    # SECTION 1: 8 Hand-Shaded 40x40 Portraits at 3x (120x120)
    y_cur = 70
    section_header(y_cur, "1. EIGHT HAND-SHADED 40X40 CHARACTER PORTRAITS (SHOWN AT 3X NEAREST-NEIGHBOR)")
    y_cur += 30
    arr_tmp = np.array(out_im, dtype=np.uint8)
    for idx, (slug, label, _line, _fn) in enumerate(PORTRAIT_ROSTER):
        col_i = idx % 8
        px = 24 + col_i * 166
        py = y_cur
        # Card frame
        fill_rect(arr_tmp, px - 6, py - 6, px + 148, py + 150, SLATE_DARK)
        hline(arr_tmp, px - 6, px + 148, py - 6, GOLD_DARK)
        hline(arr_tmp, px - 6, px + 148, py + 150, OUTLINE)
        vline(arr_tmp, px - 6, py - 6, py + 150, GOLD_DARK)
        vline(arr_tmp, px + 148, py - 6, py + 150, OUTLINE)
        draw_pixel_text(arr_tmp, px, py + 130, label[:19], GOLD_LIGHT, scale=1, spacing=1)
        draw_pixel_text(arr_tmp, px, py + 140, slug[:22], IVORY_DIM, scale=1, spacing=1)
    out_im = Image.fromarray(arr_tmp, mode="RGBA")
    for idx, (slug, _label, _line, _fn) in enumerate(PORTRAIT_ROSTER):
        col_i = idx % 8
        px = 24 + col_i * 166 + 11
        py = y_cur + 4
        if slug == "returned_player_frame":
            out_im.alpha_composite(make_checkerboard(120, 120, tile=12), (px, py))
        out_im.alpha_composite(scale_nn(portraits[slug], 3), (px, py))

    # SECTION 2: Modular Text-Free 313x48 Dialogue Plate Chrome + 4 Showcase Previews (2x)
    y_cur += 168
    section_header(
        y_cur,
        "2. MODULAR TEXT-FREE DIALOGUE PLATE CHROME (313X48 AT 2X) + DYNAMIC SHOWCASE COMPOSITES",
    )
    y_cur += 28

    # Top row: Raw text-free blank plate over checkerboard (left) + player dynamic preview (right)
    cb_plate = make_checkerboard(626, 96, tile=12)
    out_im.alpha_composite(cb_plate, (24, y_cur))
    out_im.alpha_composite(scale_nn(plate_blank, 2), (24, y_cur))
    out_im.alpha_composite(scale_nn(plate_previews["returned_player_frame"], 2), (690, y_cur))
    arr_tmp = np.array(out_im, dtype=np.uint8)
    draw_pixel_text(
        arr_tmp,
        24,
        y_cur + 100,
        "RAW PRODUCTION CHROME (313X48): 0 HARD-BAKED TEXT, TRANSPARENT 40X40 PORTRAIT SOCKET",
        CYAN_LIGHT,
        scale=1,
    )
    draw_pixel_text(
        arr_tmp,
        690,
        y_cur + 100,
        "SHOWCASE PREVIEW: RETURNED PLAYER FRAME + DYNAMIC PLAYER AVATAR & NAMEPLATE",
        GOLD_LIGHT,
        scale=1,
    )
    out_im = Image.fromarray(arr_tmp, mode="RGBA")
    y_cur += 116

    # 6 NPC Showcase Composites in 2x3 grid at 2x
    npc_slugs = [
        "the_void",
        "captain_sera",
        "frontier_guard",
        "mystic_veyra",
        "archdruid_elowen",
        "blacksmith_korrin",
    ]
    for i, slug in enumerate(npc_slugs):
        col_i = i % 2
        row_i = i // 2
        px = 24 if col_i == 0 else 690
        py = y_cur + row_i * 106
        out_im.alpha_composite(scale_nn(plate_previews[slug], 2), (px, py))
    y_cur += 326

    # SECTION 3: Fixed 320x180 exotic_dialog_frame.png (2x = 640x360)
    section_header(
        y_cur,
        "3. FIXED 320X180 EXOTIC_DIALOG_FRAME.PNG UNDER FONT/ (2X): TRANSPARENT WINDOW, UNIFIED SLATE, ZERO BAKED HINTS",
    )
    y_cur += 28
    # Left: raw dialog frame over checkerboard proving 100% alpha=0 portrait window
    out_im.alpha_composite(make_checkerboard(640, 360, tile=16), (24, y_cur))
    out_im.alpha_composite(scale_nn(dialog_frame, 2), (24, y_cur))

    # Right: in-situ preview with Mystica Veyra portrait + dynamic Adventure text
    insitu = Image.new("RGBA", (320, 180), (24, 30, 46, 255))
    insitu.alpha_composite(scale_nn(portraits["mystic_veyra"], 2), (26, 52))
    insitu.alpha_composite(dialog_frame, (0, 0))
    insitu_arr = np.array(insitu, dtype=np.uint8)
    draw_pixel_text(insitu_arr, 118, 21, "MYSTIC VEYRA", GOLD_SPEC, scale=1, spacing=1)
    draw_pixel_text(insitu_arr, 132, 60, "THE COUNCIL WAITED LONG", IVORY_TEXT, scale=1, spacing=1)
    draw_pixel_text(insitu_arr, 132, 72, "FOR YOUR RETURN.", IVORY_TEXT, scale=1, spacing=1)
    draw_pixel_text(insitu_arr, 132, 92, "> 1. ASK ABOUT THE SHROUD", CYAN_LIGHT, scale=1, spacing=1)
    draw_pixel_text(insitu_arr, 132, 104, "  2. INSPECT GEODE SEAL", IVORY_DIM, scale=1, spacing=1)
    draw_pixel_text(insitu_arr, 132, 116, "  3. DEPART FOR FRONTIER", IVORY_DIM, scale=1, spacing=1)
    draw_pixel_text(
        insitu_arr,
        50,
        154,
        "[LMB] CONTINUE   [1-3] SELECT   [F] SKIP",
        GOLD_LIGHT,
        scale=1,
        spacing=1,
    )
    out_im.alpha_composite(scale_nn(Image.fromarray(insitu_arr, mode="RGBA"), 2), (690, y_cur))

    arr_tmp = np.array(out_im, dtype=np.uint8)
    draw_pixel_text(
        arr_tmp,
        24,
        y_cur + 366,
        "RAW FONT/CINEMATIC_V3/EXOTIC_DIALOG_FRAME.PNG (320X180): 100% ALPHA=0 PORTRAIT WINDOW, UNIFIED SLATE, ZERO HINTS",
        CYAN_LIGHT,
    )
    draw_pixel_text(
        arr_tmp,
        690,
        y_cur + 366,
        "IN-SITU MOCKUP: PORTRAIT SHOWS THROUGH ALPHA=0 WINDOW + DYNAMIC SERVER-SAFE KEYBINDS",
        GOLD_LIGHT,
    )
    out_im = Image.fromarray(arr_tmp, mode="RGBA")
    y_cur += 384

    # SECTION 4: Zero-Mixel 8-Frame 320x180 Vignettes & 320x24 Letterbox Parity Proof
    section_header(
        y_cur,
        "4. ZERO-MIXEL 8-FRAME 320X180 VIGNETTES (FIRE_WASH_00..07, RISE_RUNE_VIGNETTE_00..07) & 320X24 LETTERBOX",
    )
    y_cur += 26

    # Fire wash 8 frames (4x2 at 1:1 320x180 -> 4*328 = 1312px wide)
    for fi, fim in enumerate(fire_frames):
        col_i = fi % 4
        row_i = fi // 4
        fx = 24 + col_i * 330
        fy = y_cur + row_i * 190
        bg = Image.new("RGBA", (320, 180), (24, 28, 42, 255))
        bg.alpha_composite(fim, (0, 0))
        b_arr = np.array(bg, dtype=np.uint8)
        draw_pixel_text(b_arr, 114, 86, f"FIRE_WASH_0{fi}", GOLD_LIGHT, scale=1)
        out_im.alpha_composite(Image.fromarray(b_arr, mode="RGBA"), (fx, fy))
    y_cur += 386

    # Rise rune vignette 8 frames (4x2 at 1:1 320x180)
    for ri, rim in enumerate(rune_frames):
        col_i = ri % 4
        row_i = ri // 4
        rx = 24 + col_i * 330
        ry = y_cur + row_i * 190
        bg = Image.new("RGBA", (320, 180), (22, 26, 40, 255))
        bg.alpha_composite(rim, (0, 0))
        b_arr = np.array(bg, dtype=np.uint8)
        draw_pixel_text(b_arr, 96, 86, f"RISE_RUNE_0{ri}", CYAN_LIGHT, scale=1)
        out_im.alpha_composite(Image.fromarray(b_arr, mode="RGBA"), (rx, ry))
    y_cur += 388

    # Bottom parity strip: letterbox bars (2x) + full-screen 320x180 integrated parity composite
    out_im.alpha_composite(scale_nn(lb_top, 2), (24, y_cur))
    out_im.alpha_composite(scale_nn(lb_bot, 2), (24, y_cur + 58))

    parity = Image.new("RGBA", (320, 180), (28, 36, 54, 255))
    parity.alpha_composite(rune_frames[3], (0, 0))
    parity.alpha_composite(lb_top, (0, 0))
    parity.alpha_composite(lb_bot, (0, 180 - 24))
    parity.alpha_composite(plate_previews["gate_watchman"], (3, 108))
    out_im.alpha_composite(parity, (690, y_cur - 6))

    # Rightmost summary audit panel
    arr_final = np.array(out_im, dtype=np.uint8)
    draw_pixel_text(arr_final, 24, y_cur + 112, "LETTERBOX_TOP_BAR.PNG (320X24) & LETTERBOX_BOTTOM_BAR.PNG (320X24) AT 2X", GOLD_LIGHT)
    draw_pixel_text(arr_final, 690, y_cur + 178, "1:1 PIXEL PARITY STACK (320X180)", CYAN_LIGHT)

    total_files = len(audit_rows)
    total_semi = sum(r["semi_transparent_pixels"] for r in audit_rows)
    total_black = sum(r["pure_black_pixels"] for r in audit_rows)
    fill_rect(arr_final, 1024, y_cur - 6, W - 22, y_cur + 172, SLATE_DARK)
    hline(arr_final, 1024, W - 22, y_cur - 6, GOLD_MID)
    hline(arr_final, 1024, W - 22, y_cur + 172, OUTLINE)
    vline(arr_final, 1024, y_cur - 6, y_cur + 172, GOLD_MID)
    vline(arr_final, W - 22, y_cur - 6, y_cur + 172, OUTLINE)
    draw_pixel_text(arr_final, 1036, y_cur + 6, "AUTOMATED AUDIT SUMMARY", GOLD_SPEC)
    draw_pixel_text(arr_final, 1036, y_cur + 26, f"ASSETS AUDITED:  {total_files}", IVORY_TEXT)
    draw_pixel_text(arr_final, 1036, y_cur + 42, f"SEMI-ALPHA PX:   {total_semi}", CYAN_LIGHT)
    draw_pixel_text(arr_final, 1036, y_cur + 58, f"PURE #000000 PX: {total_black}", CYAN_LIGHT)
    draw_pixel_text(arr_final, 1036, y_cur + 74, "OUTLINE COLOR:   #141013", GOLD_LIGHT)
    draw_pixel_text(arr_final, 1036, y_cur + 90, "PORTRAIT WINDOW: ALPHA=0", CYAN_LIGHT)
    draw_pixel_text(arr_final, 1036, y_cur + 106, "DIALOG FRAME:    320X180", IVORY_TEXT)
    draw_pixel_text(arr_final, 1036, y_cur + 122, "VIGNETTE FRAMES: 8 + 8", IVORY_TEXT)
    draw_pixel_text(arr_final, 1036, y_cur + 138, "LETTERBOX PARITY: 1:1", IVORY_TEXT)
    draw_pixel_text(arr_final, 1036, y_cur + 154, "STATUS:          PASS", (134, 224, 138, 255))

    return Image.fromarray(arr_final, mode="RGBA")


def run_build(
    pack_root: Path,
    proof_path: Path,
    report_path: Path,
    remove_orphan_gui: bool = True,
) -> Dict[str, Any]:
    cinematic_dir = pack_root / "assets" / "exotic" / "textures" / "font" / "cinematic_v3"
    portraits_dir = cinematic_dir / "portraits"
    previews_dir = pack_root / "previews_v12"
    cinematic_dir.mkdir(parents=True, exist_ok=True)
    portraits_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)

    audit_rows: List[Dict[str, Any]] = []

    # 1. Eight 40x40 character portraits
    portraits: Dict[str, Image.Image] = {}
    for slug, _label, _line, builder in PORTRAIT_ROSTER:
        im = builder()
        portraits[slug] = im
        stats = save_audited_png(im, portraits_dir / f"{slug}.png", (40, 40), f"portrait:{slug}")
        if slug == "returned_player_frame":
            # Verify the 32x32 center socket (x=4..35, y=4..35) is 100% alpha=0
            center_alpha = np.array(im, dtype=np.uint8)[4:36, 4:36, 3]
            if int(np.sum(center_alpha != 0)) != 0:
                raise ValueError("returned_player_frame center 32x32 window must be 100% alpha=0")
            stats["transparent_socket_32x32_verified"] = True
        audit_rows.append(stats)

    # 2. Modular text-free 313x48 dialogue plate chrome + separate showcase previews
    plate_blank = build_dialogue_plate_chrome_313x48()
    plate_stats = save_audited_png(
        plate_blank,
        cinematic_dir / "dialogue_plate_313x48.png",
        (313, 48),
        "dialogue_plate_313x48",
    )
    # Verify the portrait socket interior (x=7..42, y=7..42) is 100% transparent
    socket_alpha = np.array(plate_blank, dtype=np.uint8)[7:43, 7:43, 3]
    if int(np.sum(socket_alpha != 0)) != 0:
        raise ValueError("dialogue_plate_313x48 portrait socket interior must be 100% alpha=0")
    plate_stats["portrait_socket_alpha0_verified"] = True
    audit_rows.append(plate_stats)

    plate_previews: Dict[str, Image.Image] = {}
    for slug, label, sample_line, _fn in PORTRAIT_ROSTER:
        prev = build_showcase_plate_preview(
            plate_blank,
            portraits[slug],
            label,
            sample_line,
            is_player_frame=(slug == "returned_player_frame"),
        )
        plate_previews[slug] = prev
        prev.save(previews_dir / f"preview_plate_{slug}.png", format="PNG", optimize=True)

    # 3. Fixed 320x180 exotic_dialog_frame.png placed under font/cinematic_v3/ (NOT orphan gui/)
    dialog_frame = build_exotic_dialog_frame_320x180()
    dialog_stats = save_audited_png(
        dialog_frame,
        cinematic_dir / "exotic_dialog_frame.png",
        (320, 180),
        "exotic_dialog_frame",
    )
    # Verify portrait window x=22..109, y=46..137 is 100% transparent (alpha=0)
    win_alpha = np.array(dialog_frame, dtype=np.uint8)[46:138, 22:110, 3]
    if int(np.sum(win_alpha != 0)) != 0:
        raise ValueError("exotic_dialog_frame portrait window must be 100% alpha=0")
    dialog_stats["portrait_window_cutout"] = {"x": 22, "y": 46, "width": 88, "height": 92, "alpha": 0}
    audit_rows.append(dialog_stats)

    orphan_gui_removed = False
    orphan_gui_path = pack_root / "assets" / "exotic" / "textures" / "gui" / "exotic_dialog_frame.png"
    if remove_orphan_gui and orphan_gui_path.exists():
        orphan_gui_path.unlink()
        orphan_gui_removed = True
        gui_dir = orphan_gui_path.parent
        if gui_dir.exists() and not any(gui_dir.iterdir()):
            gui_dir.rmdir()

    # 4. Zero-mixel 8-frame 320x180 vignettes & 320x24 letterbox bars
    fire_frames: List[Image.Image] = []
    for fi in range(8):
        fim = build_fire_wash_frame(fi, 8)
        fire_frames.append(fim)
        audit_rows.append(
            save_audited_png(
                fim,
                cinematic_dir / f"fire_wash_0{fi}.png",
                (320, 180),
                f"fire_wash_0{fi}",
            )
        )

    rune_frames: List[Image.Image] = []
    for ri in range(8):
        rim = build_rise_rune_vignette_frame(ri, 8)
        rune_frames.append(rim)
        audit_rows.append(
            save_audited_png(
                rim,
                cinematic_dir / f"rise_rune_vignette_0{ri}.png",
                (320, 180),
                f"rise_rune_vignette_0{ri}",
            )
        )

    lb_top = build_letterbox_bar(is_top=True)
    lb_bot = build_letterbox_bar(is_top=False)
    audit_rows.append(
        save_audited_png(
            lb_top,
            cinematic_dir / "letterbox_top_bar.png",
            (320, 24),
            "letterbox_top_bar",
        )
    )
    audit_rows.append(
        save_audited_png(
            lb_bot,
            cinematic_dir / "letterbox_bottom_bar.png",
            (320, 24),
            "letterbox_bottom_bar",
        )
    )

    # 5. Proof sheet
    proof_im = build_proof_sheet(
        portraits=portraits,
        plate_blank=plate_blank,
        plate_previews=plate_previews,
        dialog_frame=dialog_frame,
        fire_frames=fire_frames,
        rune_frames=rune_frames,
        lb_top=lb_top,
        lb_bot=lb_bot,
        audit_rows=audit_rows,
    )
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    proof_im.save(proof_path, format="PNG", optimize=True)

    # Build clean bitmap font provider entries for downstream pack assembly
    font_providers: List[Dict[str, Any]] = []
    for idx, (slug, _label, _line, _fn) in enumerate(PORTRAIT_ROSTER):
        font_providers.append(
            {
                "type": "bitmap",
                "file": f"exotic:font/cinematic_v3/portraits/{slug}.png",
                "height": 40,
                "ascent": 32,
                "chars": [f"\\u{0xE110 + idx:04x}"],
            }
        )
    font_providers.append(
        {
            "type": "bitmap",
            "file": "exotic:font/cinematic_v3/dialogue_plate_313x48.png",
            "height": 48,
            "ascent": 36,
            "chars": ["\\ue120"],
        }
    )
    font_providers.append(
        {
            "type": "bitmap",
            "file": "exotic:font/cinematic_v3/exotic_dialog_frame.png",
            "height": 180,
            "ascent": 90,
            "chars": ["\\ue121"],
        }
    )
    for fi in range(8):
        font_providers.append(
            {
                "type": "bitmap",
                "file": f"exotic:font/cinematic_v3/fire_wash_0{fi}.png",
                "height": 180,
                "ascent": 90,
                "chars": [f"\\u{0xE140 + fi:04x}"],
            }
        )
    for ri in range(8):
        font_providers.append(
            {
                "type": "bitmap",
                "file": f"exotic:font/cinematic_v3/rise_rune_vignette_0{ri}.png",
                "height": 180,
                "ascent": 90,
                "chars": [f"\\u{0xE150 + ri:04x}"],
            }
        )
    font_providers.append(
        {
            "type": "bitmap",
            "file": "exotic:font/cinematic_v3/letterbox_top_bar.png",
            "height": 24,
            "ascent": 24,
            "chars": ["\\ue160"],
        }
    )
    font_providers.append(
        {
            "type": "bitmap",
            "file": "exotic:font/cinematic_v3/letterbox_bottom_bar.png",
            "height": 24,
            "ascent": 0,
            "chars": ["\\ue161"],
        }
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pack_root": str(pack_root),
        "cinematic_dir": str(cinematic_dir),
        "previews_dir": str(previews_dir),
        "proof_path": str(proof_path),
        "orphan_gui_removed": orphan_gui_removed,
        "total_production_assets": len(audit_rows),
        "total_semi_transparent_pixels": sum(r["semi_transparent_pixels"] for r in audit_rows),
        "total_pure_black_pixels": sum(r["pure_black_pixels"] for r in audit_rows),
        "assets": audit_rows,
        "font_providers": font_providers,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    return report


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Exotic cutscene portraits, modular dialogue plate, 320x180 dialog frame, and zero-mixel overlays."
    )
    parser.add_argument("--pack-root", type=Path, default=DEFAULT_PACK_ROOT)
    parser.add_argument("--proof-path", type=Path, default=DEFAULT_PROOF_PATH)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--no-remove-orphan-gui", action="store_true")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    report = run_build(
        pack_root=args.pack_root,
        proof_path=args.proof_path,
        report_path=args.report_path,
        remove_orphan_gui=not args.no_remove_orphan_gui,
    )
    print(
        f"Generated {report['total_production_assets']} production assets | "
        f"semi_alpha={report['total_semi_transparent_pixels']} | "
        f"pure_black={report['total_pure_black_pixels']} | "
        f"proof={report['proof_path']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

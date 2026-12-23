#!/usr/bin/env python3
"""Wardrobe: skin tone, hair, eyes, clothes, shoes and hats for real players on vanilla clients (1.21.11, 26.3, 26.4), with a menu that shows a turning figure.

  python wardrobe_kit.py example cultivation > wardrobe.json  a small configuration to edit; themes: everyday, cultivation, vietnam, knight, winter
  python wardrobe_kit.py build wardrobe.json RESOURCES DATAPACK     (--mc 26.3, or --mc all for a pack that fits every version)
  python wardrobe_kit.py sheet out.png                        the clothes as a flat sheet with their real colours
  python wardrobe_kit.py menu wardrobe.json out.png           the menu's board, buttons and first look, drawn offline
  python wardrobe_kit.py figures out.png [--theme NAME]       figures drawn by the shader (needs EGL)
  python wardrobe_kit.py code --hair bob --hair-color copper ...    the four numbers for dyed_color

The clothes are four items in the armour slots. One picture holds every cut, the item's dyed_color (24 bits) chooses the cut and its
colours, core_shader_kit.py (feature `wardrobe`) reads it. The figure in the menu gets the same number, so it always shows what is worn.
Needs NumPy and Pillow for the pictures of the menu.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys

import numpy as np

import core_shader_kit as csk
from hud_map import write

NS = csk.NS
PARTS = ("head", "chest", "legs", "feet")

# Five steps each, shadow to light. Number 0 of skin means: keep the player's own skin; its colours are only for the figure in the menu.
SKINS = {
    "own": "#4A4E66 #6A7088 #8F96A8 #B4BAC4 #D6DADC", "porcelain": "#B07A78 #D9A493 #F2C9AE #FBE0C8 #FFF1E0", "rose": "#A86A62 #D08F7C #EDB596 #F8D0B2 #FFE6CC",
    "peach": "#9C5C48 #C98362 #E8AB80 #F6C89C #FFE0B8", "honey": "#8A4E38 #B8744C #DA9C66 #EDBB82 #FBD7A2", "olive": "#6E4A34 #977048 #BC9560 #D6B47C #EACF9C",
    "amber": "#74402C #A0603A #C6844E #DDA468 #F0C488", "copper": "#642F28 #8E4A34 #B46A44 #D08A5C #E6AA7C", "bronze": "#55291F #7C432C #A0603C #BE7E50 #D89E6C",
    "umber": "#44222A #653730 #875040 #A66C52 #C28A6A", "cocoa": "#351C26 #502C2C #6E4236 #8C5A46 #AA765A", "ebony": "#251620 #3A2228 #533430 #6E4A3E #8A6250",
    "frost": "#4E5E9C #7488C4 #9CB4E0 #C0D4F0 #E4F2FC", "moss": "#2C4838 #45704A #689A58 #92C070 #C0DE94", "ember": "#581C30 #8A2C34 #BC4A3C #E07450 #F6A878", "violet": "#40285C #62408A #8A62B4 #B08AD4 #D4B6EC"}
CLOTH = {
    "snow": "#8A92B4 #B4BED4 #DCE4EC #F2F6F6 #FFFFFF", "ash": "#3C3A50 #58586C #7C7E8C #A2A6AC #C8CCCC", "ink": "#14101E #221C30 #342C44 #4A4258 #665C70", "earth": "#33202A #553430 #7C4E3A #A06E4C #C49468",
    "sand": "#80604C #AC8A64 #D2B484 #EAD2A4 #FAEAC8", "rose": "#6A2A50 #A44468 #D86E84 #F2989E #FFC8C0", "red": "#4C1430 #7E2034 #B83438 #DC5844 #F48C68", "orange": "#642430 #A04030 #DA6A34 #F29648 #FFC478",
    "gold": "#6A3A2C #A86A30 #E0A038 #F6C850 #FFEC98", "lime": "#28482E #4A7838 #7CAC44 #AED060 #DCEC98", "forest": "#142C30 #204A3C #346C48 #54905A #84B87C", "teal": "#10303E #1A5058 #28787A #46A498 #84CEB8",
    "sky": "#24386E #3A60A4 #5A94D0 #88C0E8 #C0E4F8", "navy": "#12143A #1C2454 #2C3C78 #46609E #7090C4", "violet": "#2A1848 #46286E #6C4298 #9668BE #C49CE0", "plum": "#34122E #561E44 #82305C #AC4E78 #D480A0"}
HAIR = {
    "black": "#120E1A #1E1828 #2E2638 #443A4C #66586A", "coffee": "#1E1218 #35201F #4E3028 #6C4636 #90644C", "chestnut": "#2C1620 #4E2826 #74402E #9A5C3C #C08254", "auburn": "#3A1220 #641E26 #92342C #BC5438 #E08258",
    "copper": "#4C1C20 #843426 #BE582C #E2823C #FAB266", "honey": "#50301E #825428 #B68238 #DCAC52 #F4D484", "blond": "#74502E #A88044 #D8B060 #F2D488 #FFF0BC", "silver": "#4C4E68 #747A92 #A2AAB8 #CCD4D8 #F2F6F4",
    "white": "#8C90B0 #B8C0D4 #DEE4EA #F4F6F4 #FFFFFF", "rose": "#6A2850 #A2446C #DA7090 #F4A0AC #FFD0C8", "ruby": "#3E0C28 #701630 #A82438 #D64648 #F27C68", "leaf": "#163430 #26583E #41844A #6EB05C #A8D880",
    "teal": "#0E2C40 #17505E #268082 #48B0A0 #8CDCC0", "azure": "#16235C #24469A #3C76CC #66A8E8 #A8DAF8", "violet": "#241448 #422674 #6C42A8 #9C6CD0 #CCA4EE", "ash": "#26222E #403A48 #625C66 #8A848A #B4B0B0"}
EYES = {"brown": "#4A2820 #8A5434", "hazel": "#5A4420 #A08038", "green": "#1E5038 #4C9A54", "blue": "#24468C #58A0DC", "grey": "#4A5468 #94A4B0", "violet": "#50308C #A070D0", "amber": "#8A4418 #E8A030", "red": "#6C1428 #D04444"}
# Colours that no choice changes. Order counts: the number stands in the sheet.
FIXED = {"K": "#17121C", "k": "#2A2230", "W": "#F8F4EC", "w": "#C8C4CC", "g": "#A86A30", "G": "#F6C850", "Y": "#FFF0A8", "l": "#4E2C28", "L": "#8A5438", "T": "#B87E50", "s": "#565A70", "S": "#A2AAB8",
         "Z": "#E4ECF0", "r": "#A82C38", "R": "#E45C4C", "n": "#2E6048", "N": "#64A860", "p": "#D86E84", "P": "#FFC0BC", "b": "#2E4A8A", "B": "#66B5E8", "o": "#D9762F", "u": "#5E3A78", "m": "#9A4A44"}

CUTS = {"hair": ("bald", "crop", "swept", "bob", "long", "ponytail", "curls", "buns", "topknot", "halfup", "braid"),
        "hat": ("none", "cap", "beanie", "straw", "headband", "wreath", "crown", "headphones", "bamboo", "guan", "turban", "hood", "helmet", "furhat"),
        "top": ("none", "tee", "shirt", "hoodie", "overalls", "jacket", "tunic", "sailor", "robe", "ruqun", "aodai", "plate", "lamellar", "coat"),
        "bottom": ("none", "jeans", "shorts", "skirt", "cargo", "sash", "stripes", "leggings", "hem", "longskirt", "panels", "greaves", "tassets", "quilted"),
        "shoes": ("none", "sneakers", "boots", "sandals", "loafers", "highboots", "socks", "wellies", "cloth", "sabatons", "furboots")}      # up to 16 each, new ones at the end: the number is what players have saved
# Cuts that stand off the body: pixels to add at the upper and at the lower edge of the box. Without an entry the cloth lies close.
FLARE = {"hat": {"bamboo": (0.10, 4.6), "turban": (0.35, 0.35), "hood": (0.25, 0.0), "helmet": (0.20, 0.0), "furhat": (0.35, 0.10)}, "hair": {},
         "body": {"robe": (0.0, 0.15), "ruqun": (0.0, 0.35), "plate": (0.30, 0.05), "lamellar": (0.20, 0.25), "coat": (0.30, 0.50)},
         "sleeve": {"robe": (0.0, 1.55), "ruqun": (0.0, 1.95), "aodai": (0.0, 0.40), "plate": (0.50, -0.15), "lamellar": (0.45, 0.0), "coat": (0.30, 0.45), "hoodie": (0.05, 0.10)},
         "waist": {}, "leg": {"greaves": (0.10, 0.05), "quilted": (0.10, 0.10), "tassets": (0.10, 0.10), "sash": (0.0, 0.10)}, "shoes": {"furboots": (0.30, 0.15), "sabatons": (0.10, 0.20), "cloth": (-0.05, -0.05)}}
LONG = {"hem": (0.05, 0.95), "longskirt": (0.05, 1.45)}                   # skirts to the ground: the shoes' item draws them over the shoes, because its box is wider
TABLES = {"skin": tuple(SKINS), "eyes": tuple(EYES), "hair": CUTS["hair"], "hair_color": tuple(HAIR), "hat": CUTS["hat"], "hat_color": tuple(CLOTH),
          "top": CUTS["top"], "top_color": tuple(CLOTH), "top_accent": tuple(CLOTH), "bottom": CUTS["bottom"], "bottom_color": tuple(CLOTH), "bottom_accent": tuple(CLOTH),
          "shoes": CUTS["shoes"], "shoes_color": tuple(CLOTH), "shoes_accent": tuple(CLOTH)}
# Which choices fill the six places of 4 bits of each item.
CODE = {"head": ("skin", "hair", "hair_color", "eyes", "hat", "hat_color"), "chest": ("skin", "top", "top_color", "top_accent", None, None),
        "legs": ("skin", "bottom", "bottom_color", "bottom_accent", None, None), "feet": ("bottom_accent", "shoes", "shoes_color", "shoes_accent", "bottom", "bottom_color")}
PRESETS = {
    "gardener": {"skin": "peach", "eyes": "green", "hair": "bob", "hair_color": "auburn", "hat": "straw", "hat_color": "sand", "top": "overalls", "top_color": "forest", "top_accent": "sand",
                 "bottom": "jeans", "bottom_color": "forest", "bottom_accent": "earth", "shoes": "wellies", "shoes_color": "gold", "shoes_accent": "earth"},
    "sailor": {"skin": "bronze", "eyes": "amber", "hair": "swept", "hair_color": "black", "hat": "cap", "hat_color": "navy", "top": "sailor", "top_color": "snow", "top_accent": "navy",
               "bottom": "shorts", "bottom_color": "navy", "bottom_accent": "gold", "shoes": "sneakers", "shoes_color": "snow", "shoes_accent": "red"},
    "ranger": {"skin": "honey", "eyes": "hazel", "hair": "ponytail", "hair_color": "copper", "hat": "headband", "hat_color": "red", "top": "tunic", "top_color": "teal", "top_accent": "gold",
               "bottom": "leggings", "bottom_color": "earth", "bottom_accent": "ink", "shoes": "highboots", "shoes_color": "earth", "shoes_accent": "gold"},
    "disciple": {"skin": "porcelain", "eyes": "grey", "hair": "topknot", "hair_color": "black", "hat": "none", "hat_color": "teal", "top": "robe", "top_color": "snow", "top_accent": "teal",
                 "bottom": "hem", "bottom_color": "snow", "bottom_accent": "teal", "shoes": "cloth", "shoes_color": "ink", "shoes_accent": "teal"},
    "fairy": {"skin": "rose", "eyes": "violet", "hair": "halfup", "hair_color": "black", "hat": "none", "hat_color": "gold", "top": "ruqun", "top_color": "snow", "top_accent": "rose",
              "bottom": "longskirt", "bottom_color": "rose", "bottom_accent": "snow", "shoes": "cloth", "shoes_color": "rose", "shoes_accent": "gold"},
    "wanderer": {"skin": "honey", "eyes": "brown", "hair": "ponytail", "hair_color": "black", "hat": "bamboo", "hat_color": "sand", "top": "robe", "top_color": "navy", "top_accent": "red",
                 "bottom": "hem", "bottom_color": "navy", "bottom_accent": "red", "shoes": "boots", "shoes_color": "ink", "shoes_accent": "earth"},
    "aodai": {"skin": "peach", "eyes": "brown", "hair": "halfup", "hair_color": "black", "hat": "turban", "hat_color": "gold", "top": "aodai", "top_color": "red", "top_accent": "gold",
              "bottom": "panels", "bottom_color": "red", "bottom_accent": "snow", "shoes": "cloth", "shoes_color": "gold", "shoes_accent": "red"},
    "scholar": {"skin": "honey", "eyes": "brown", "hair": "crop", "hair_color": "black", "hat": "turban", "hat_color": "navy", "top": "aodai", "top_color": "navy", "top_accent": "gold",
                "bottom": "panels", "bottom_color": "navy", "bottom_accent": "snow", "shoes": "cloth", "shoes_color": "ink", "shoes_accent": "gold"},
    "farmer": {"skin": "amber", "eyes": "brown", "hair": "ponytail", "hair_color": "black", "hat": "bamboo", "hat_color": "sand", "top": "shirt", "top_color": "earth", "top_accent": "sand",
               "bottom": "sash", "bottom_color": "ink", "bottom_accent": "earth", "shoes": "sandals", "shoes_color": "earth", "shoes_accent": "sand"},
    "knight": {"skin": "peach", "eyes": "blue", "hair": "crop", "hair_color": "chestnut", "hat": "helmet", "hat_color": "ash", "top": "plate", "top_color": "ash", "top_accent": "gold",
               "bottom": "greaves", "bottom_color": "ash", "bottom_accent": "gold", "shoes": "sabatons", "shoes_color": "ash", "shoes_accent": "gold"},
    "guard": {"skin": "honey", "eyes": "brown", "hair": "topknot", "hair_color": "black", "hat": "headband", "hat_color": "red", "top": "lamellar", "top_color": "red", "top_accent": "gold",
              "bottom": "tassets", "bottom_color": "red", "bottom_accent": "ink", "shoes": "highboots", "shoes_color": "ink", "shoes_accent": "gold"},
    "trapper": {"skin": "rose", "eyes": "blue", "hair": "crop", "hair_color": "auburn", "hat": "furhat", "hat_color": "earth", "top": "coat", "top_color": "red", "top_accent": "snow",
                "bottom": "quilted", "bottom_color": "navy", "bottom_accent": "sky", "shoes": "furboots", "shoes_color": "earth", "shoes_accent": "snow"},
    "snowmaiden": {"skin": "porcelain", "eyes": "blue", "hair": "braid", "hair_color": "blond", "hat": "hood", "hat_color": "sky", "top": "coat", "top_color": "sky", "top_accent": "snow",
                   "bottom": "longskirt", "bottom_color": "sky", "bottom_accent": "snow", "shoes": "furboots", "shoes_color": "sand", "shoes_accent": "snow"}}
# What the menu offers for a theme. looks: the three ready ones in the last row, the first is what a new player wears. A cut list may be longer
# than the eight buttons of a row: the tab then has a second page. frame: a name of FRAMES.
THEMES = {
    "everyday": {"looks": ("gardener", "sailor", "ranger"), "frame": "wood", "cuts": {}},
    "cultivation": {"looks": ("disciple", "fairy", "wanderer"), "frame": "jade", "cuts": {"hair": ("topknot", "halfup", "long", "ponytail", "swept", "buns", "braid", "bald"), "hat": ("none", "guan", "bamboo", "headband", "wreath", "hood"),
        "top": ("robe", "ruqun", "tunic", "lamellar", "coat", "aodai", "none"), "bottom": ("hem", "longskirt", "sash", "tassets", "leggings", "none"), "shoes": ("cloth", "boots", "highboots", "sandals", "furboots", "none")}},
    "vietnam": {"looks": ("aodai", "scholar", "farmer"), "frame": "lacquer", "cuts": {"hair": ("halfup", "long", "ponytail", "bob", "crop", "swept", "topknot", "bald"), "hat": ("none", "turban", "bamboo", "headband", "wreath"),
        "top": ("aodai", "robe", "ruqun", "shirt", "lamellar", "none"), "bottom": ("panels", "sash", "hem", "longskirt", "tassets", "none"), "shoes": ("cloth", "sandals", "loafers", "boots", "none")}},
    "knight": {"looks": ("knight", "ranger", "guard"), "frame": "stone", "cuts": {"hair": ("crop", "swept", "long", "ponytail", "braid", "curls", "bob", "bald"), "hat": ("none", "helmet", "crown", "hood", "headband", "wreath"),
        "top": ("plate", "lamellar", "tunic", "coat", "robe", "shirt", "none"), "bottom": ("greaves", "tassets", "leggings", "sash", "longskirt", "none"), "shoes": ("sabatons", "highboots", "boots", "furboots", "none")}},
    "winter": {"looks": ("trapper", "snowmaiden", "ranger"), "frame": "frost", "cuts": {"hat": ("none", "furhat", "hood", "beanie", "headband", "headphones"),
        "top": ("coat", "hoodie", "jacket", "tunic", "robe", "none"), "bottom": ("quilted", "longskirt", "jeans", "cargo", "leggings", "none"), "shoes": ("furboots", "highboots", "boots", "wellies", "none")}}}
# Board, trim, curtain and carpet as colour ramps of hud_map, the wall behind the figure as three steps.
FRAMES = {"wood": ("wood", "gold", "red", "teal", "#2A2648 #34305A #403C6C"), "jade": ("teal", "gold", "stone", "green", "#1A2C38 #203846 #2C4C58"), "lacquer": ("red", "gold", "gold", "red", "#3A1420 #481A26 #5C2630"),
          "stone": ("stone", "gold", "blue", "red", "#2C2A3C #363448 #444258"), "frost": ("blue", "snow", "snow", "blue", "#2E4470 #385284 #4A689C"), "violet": ("violet", "gold", "pink", "violet", "#241844 #2E2054 #3C2C68")}


class WardrobeError(csk.KitError):
    """A look or configuration that cannot work, with the reason."""


# ---------------------------------------------------------------- numbers

def look(**choice) -> dict:
    """A complete look; what you leave out is taken from the gardener. Names or numbers."""
    out = dict(PRESETS["gardener"])
    for key, value in choice.items():
        if key not in TABLES:
            raise WardrobeError(f"unknown choice {key!r}; choose from {', '.join(TABLES)}")
        if isinstance(value, int):
            if not 0 <= value < len(TABLES[key]):
                raise WardrobeError(f"{key}: 0 to {len(TABLES[key]) - 1}")
            value = TABLES[key][value]
        if value not in TABLES[key]:
            raise WardrobeError(f"{key}: {value!r} is unknown; choose from {', '.join(TABLES[key])}")
        out[key] = value
    return out


def code(part: str, choice: dict) -> int:
    """The dyed_color of one item for a complete look."""
    n = 0
    for key in CODE[part]:
        n = n << 4 | (TABLES[key].index(choice[key]) if key else 0)
    return n


def random_look(rng=random) -> dict:
    """Every cut and colour by chance, but the second colours come from the same few, so that it looks chosen."""
    base = rng.sample(list(CLOTH), 3)
    out = {k: rng.choice(v) for k, v in TABLES.items()}
    out.update(skin=rng.choice(list(SKINS)[1:12]), hair=rng.choice(CUTS["hair"][1:]), top=rng.choice(CUTS["top"][1:]), bottom=rng.choice(CUTS["bottom"][1:]), shoes=rng.choice(CUTS["shoes"][1:]))
    out.update(top_color=base[0], top_accent=base[1], bottom_color=base[2], bottom_accent=base[1], shoes_color=base[1], shoes_accent=base[0], hat_color=base[0])
    return out


# ---------------------------------------------------------------- the drawings
# Characters: 0 to 4 = steps of the first colour, a to e = steps of the second colour, * = skin, others see FIXED, "." = nothing.

class Net:
    """The unfolded faces of one box: rows of characters, painted face by face."""

    def __init__(self, w, h, d):
        self.w, self.h, self.d = w, h, d
        self.px = [["."] * (2 * (w + d)) for _ in range(h + d)]
        self.at = {"top": (d, 0, w, d), "bottom": (d + w, 0, w, d), "right": (0, d, d, h), "front": (d, d, w, h), "left": (d + w, d, d, h), "back": (2 * d + w, d, w, h)}

    def put(self, face, rows, x=0, y=0, flip=False):
        """Paint rows of characters on a face; a space keeps what is there."""
        fx, fy, fw, fh = self.at[face]
        for j, row in enumerate(rows.split("/") if isinstance(rows, str) else rows):
            for i, c in enumerate(row[::-1] if flip else row):
                if c != " " and 0 <= x + i < fw and 0 <= y + j < fh:
                    self.px[fy + y + j][fx + x + i] = c
        return self

    def sides(self, rows, y=0):
        """The same drawing on both sides, mirrored, first column at the back."""
        return self.put("right", rows, 0, y).put("left", rows, 0, y, flip=True)

    def around(self, row, y):
        """One row that runs around the box; row is repeated."""
        for face in ("right", "front", "left", "back"):
            w = self.at[face][2]
            self.put(face, [(row * 8)[:w]], 0, y)
        return self

    def cloth(self, y0, y1, tone="2", hem=True):
        """Plain cloth from row y0 to y1: light from above, a darker inner side, folds near the hem."""
        up, low = chr(ord(tone) + 1), chr(ord(tone) - 1)
        for face in ("right", "front", "left", "back"):
            w = self.at[face][2]
            for y in range(y0, y1 + 1):
                row = [tone] * w
                if y == y0:
                    row = [up] * w
                elif y == y1 and hem:
                    row = [low] * w
                elif w >= 8 and y > y0 + 1:
                    row[0] = low if face == "back" else tone
                    row[-1] = low
                    if y % 5 == 3:
                        row[2] = low
                    if y % 5 == 1:
                        row[5] = up
                elif w < 8 and face in ("left",) and y > y0 + 1:
                    row[-1] = low
                self.put(face, ["".join(row)], 0, y)
        return self


def _hair_rows(rows, seed=0):
    """'#' becomes strands: light crown, a shine band, dark tips."""
    grid = [list(r) for r in rows.split("/")]
    out = []
    for y, row in enumerate(grid):
        line = ""
        for x, c in enumerate(row):
            if c != "#":
                line += c
                continue
            tip = y + 1 >= len(grid) or grid[y + 1][x] == "."
            strand = (x * 5 + seed) % 7
            shine = (y - (x * 3 + seed) % 2) in (1, 2) and strand != 3
            line += "1" if tip and y > 1 else "4" if shine and strand in (1, 5) else "3" if shine or y == 0 and strand % 2 else "1" if strand == 3 else "2"
        out.append(line)
    return out


def _hair(name) -> tuple[Net, Net]:
    """(tight layer on the head, loose layer around it). Front faces show columns from the figure's right to its left."""
    low, up = Net(8, 8, 8), Net(8, 8, 8)
    full = "/".join(["########"] * 8)
    crown = ["32332322", "24333432", "33432343", "23344332", "32343233", "23433432", "33232333", "22332322"]
    fronts = {  # low front, low side (back to front), low back, upper front, upper side, upper back
        "crop": ("########/###..###/#......#", "########/#######./#####.../###.....", "########/########/########/########/.######.", "", "", ""),
        "swept": ("########/########/####...#/##......", "########/########/######.#/#####.../###.....", "########/########/########/########/########/.######.",
                  "########/.#######/...####./.....##.", "########/######../###.....", "########/########/#.####.#"),
        "bob": ("########/########/##.##.##/#......#/#......#/#......#/#......#", "########/########/########/########/########/########/#######.", full,
                "########/##.##.##/#......#/#......#/#......#/#......#", "########/########/########/#######./#######./######../#####...", "########/########/########/########/########/########/.######."),
        "long": ("########/###..###/##....##/#......#/#......#/#......#/#......#/#......#", "/".join(["########"] * 8), full,
                 "###..###/##....##/#......#/#......#/#......#/#......#/#......#/#......#", "########/########/#######./######../######../######../#####.../#####...", full),
        "ponytail": ("########/###.####/##....##/#.......", "########/########/#######./######../####..../##......", "########/########/########/########/.######./..####..",
                     "", "......../......../##....../##......", "......../..RrrR../..####../.######./.######./..####../..####../...##..."),
        "curls": ("########/########/#.#..#.#/#......#/#......#", "########/########/########/########/#######./######..", "########/########/########/########/########/########/########/.######.",
                  "#.####.#/###.####/#.#..#.#/#......#/#......#/.......#", "##.###.#/########/###.####/########/######.#/###.##../.#.#....", "#.###.##/########/###.####/########/#.######/########/.#.##.#."),
        "buns": ("########/###..###/##....##/#......#", "########/########/#######./#####.../##......", "########/########/########/########/.##..##.", "", "", ""),
        "topknot": ("########/#......#", "########/#######./#####.../###...../##......", "########/########/########/.######./..####..", "#......#/#......#/#......#/#......#/#......#", ".......#/.......#/.......#/.......#", ""),
        "halfup": ("########/##....##/#......#/#......#/#......#/#......#/#......#/#......#", "/".join(["########"] * 8), full,
                   "##....##/#......#/#......#/#......#/#......#/#......#/#......#/#......#", "########/#######./######../#####.../#####.../#####.../####..../####....", full),
        "braid": ("########/###.####/##...###/#......#", "########/########/#######./######../####..../##......", "########/########/########/########/.######./..####..",
                  "", "......../......../##....../##....../##....../##......", "......../......../..####../..#22#../..2##2../..#22#../..2##2../..#22#..")}
    if name == "bald":
        return low, up
    a, b, c, d, e, f = fronts[name]
    low.put("top", crown).put("front", _hair_rows(a, 1)).sides(_hair_rows(b, 4)).put("back", _hair_rows(c, 2))
    if name in ("swept", "bob", "long", "curls", "halfup"):
        up.put("top", crown if name != "curls" else ["3.43.234", "43233432", ".3343234", "343.3343", "23433.32", "4333432.", "3432343.", "43.3433."])
    for face, rows, seed in (("front", d, 3), ("back", f, 5)):
        if rows:
            up.put(face, _hair_rows(rows, seed))
    if e:
        up.sides(_hair_rows(e, 2))
    if name in ("topknot", "halfup"):                                    # one knot with a pin through it and a band
        up.put("top", ["  1221  ", " 134431 ", " 244442 ", "GY3443YG", " 124421 ", "  1rr1  "], 0, 2)
        up.put("back", "..1rr1../..R11R../..r..r..", 0, 0) if name == "topknot" else up.put("back", "rRRRRRRr/...RR.../...rr...".replace(".", " "), 0, 1)
    if name == "braid":
        up.put("back", "..rRRr..", 0, 2)
    if name == "buns":                                                   # two knots on the crown
        up.put("top", ["........", "........", ".332.332", "3443344.", "2332233.", ".121.12.", "........", "........"])
        up.sides("..2332../..1221..").put("front", "2332.233/.12...21").put("back", "332..233/21....12")
    return low, up


def _hat(name) -> Net:
    n = Net(8, 8, 8)
    if name == "cap":                                                    # crown with panels, a button, the peak as a dark band in front
        n.put("top", ["23333332", "33233233", "33323333", "33344333", "33344333", "33323333", "33233233", "23333332"])
        n.around("33332333", 0).around("22221222", 1)
        n.put("front", "33GYYG33/22gGGg22/44444444/01111110").put("back", "33333333/22222222/11111111/.1K..K1.").sides("33332333/22221222/11111112/.......0")
    elif name == "beanie":
        n.put("top", ["12332321", "23233232", "32344323", "23433432", "33433433", "22344322", "23233232", "12323321"])
        n.around("23" * 4, 0).around("23" * 4, 1).around("34" * 4, 2).around("12" * 4, 3)
        n.put("top", "PWWP/WWWW/WWWP/pPPp", 2, 2)
    elif name == "straw":
        n.put("top", ["23232323", "32333332", "23344323", "32433432", "23433423", "32344332", "23333323", "32323232"])
        n.around("2323", 0).around("RrRR", 1).around("4343", 2).around("1212", 3)
        n.put("front", "YG", 5, 1).put("back", "rr", 3, 2)
    elif name == "headband":
        n.around("3343", 1).around("1121", 2)
        n.put("back", "44/21", 3, 1).put("back", "3..3/2..2/1...", 2, 3)
    elif name == "wreath":
        n.around("nNnN", 1).around("NnNn", 2).put("top", ["nNnNNnNn", "N......n", "n......N", "N......n", "n......N", "N......n", "n......N", "NnNnnNnN"])
        for face in ("front", "back", "right", "left"):
            n.put(face, " 4  3  4/4G43G34G/ 4  3  4", 0, 0)
    elif name == "crown":
        for face in ("front", "back", "right", "left"):
            n.put(face, "G..YY..G/GG.GG.GG/GYG34GYG/gggggggg", 0, 0)
    elif name == "headphones":
        n.put("top", ["........", "........", "........", "22333322", "11222211", "........", "........", "........"])
        n.sides("...22.../...22.../...22.../..1331../.133331./.13KK31./.133331./..1331..")
    elif name == "bamboo":                                               # a wide cone of woven strips, see FLARE; the rows below the brim stay empty
        n.put("top", ["22322322", "23333332", "33433433", "233YY332", "233YY332", "33433433", "23333332", "22322322"])
        for face in ("front", "back", "right", "left"):
            n.put(face, "33433433/23322332/10110110")
    elif name == "guan":                                                 # a small crown over the knot, held by a pin and a band
        n.put("top", ["........", "..gGGg..", ".gGYYGg.", "NGYnnYGN", ".gGYYGg.", "..gGGg..", "........", "........"])
        n.around("3343", 1).around("1121", 2).put("front", "..gGGg../ gGNNGg /   nn   ", 0, 0).put("back", "44/33/21/21", 3, 1)
    elif name == "turban":                                               # folded rings, open at the crown
        n.put("top", ["33333333", "31111113", "31....13", "31....13", "31....13", "31....13", "31111113", "33333333"])
        n.around("4444", 0).around("2222", 1).around("3333", 2).around("1111", 3)
        n.put("front", "33444433/12344321/33122133/11111111", 0, 0)
    elif name == "hood":
        n.put("top", ["22222222", "23333332", "23333332", "23333332", "23333332", "33333333", "WwWWwWWw", "wWwWWwWw"])
        n.put("front", "WwWWWwWw/w......W/W......w/w......W/W......w/w......W/Ww....wW/.WwWWwW.").put("back", "33333333/22322322/22222222/21222212/22222222/22122122/12222221/11111111")
        n.sides("333333Ww/222222wW/222322Ww/222222wW/212222Ww/222222wW/122222Ww/111111wW")
    elif name == "helmet":                                               # dome with a crest, a nose guard and cheek plates
        n.put("top", ["223dd322", "233dd332", "334dd433", "344dd443", "344dd443", "334dd433", "233dd332", "223dd322"])
        n.put("front", "344dd443/334dd433/233dd332/cddccddc/2..cd..2/2..cb..1/22....11/2......1").put("back", "334dd433/333dd333/233dd332/dccddccd/23333332/22333322/12222221/.111111.")
        n.sides("33444433/23333332/22333322/dccddccd/22332222/12222332/.1222321/...12221")
    elif name == "furhat":                                               # leather crown, turned up fur, flaps over the ears
        n.put("top", ["12222221", "23333332", "23344332", "23433432", "23433432", "23344332", "23333332", "12222221"])
        n.around("WwWWwWWw", 0).around("wWWwWWwW", 1).around("wwWwwwWw", 2)
        n.sides(".wWwWWw./..wWWw../..WwwW../...ww...", 3).put("back", "wWwWWwWw/.wwWwWw.", 0, 3)
    return n


def _body_arm(name) -> tuple[Net, Net]:
    b, a = Net(8, 12, 4), Net(4, 12, 4)

    def sleeve(y1, tone="2", cuff=None):
        a.put("top", [chr(ord(tone) + 1) * 4] * 4).cloth(0, y1, tone)
        if cuff:
            a.around(cuff * 4, y1)
    if name == "none":
        return b, a
    b.put("top", ["3333"[:4] * 2] * 4).put("top", "****/****", 2, 1).put("bottom", ["1" * 8] * 4)
    if name == "tee":
        b.cloth(0, 11).put("front", "32****23/222**222", 0, 0).put("back", "222**222")
        b.put("front", "bccb/cddc/bccb", 2, 4)
        sleeve(3)
        a.around("1111", 3)
    elif name == "shirt":                                                # collar, buttons, a pocket, rolled sleeves
        b.cloth(0, 11).put("front", "4d****d4/24d**d42/224dd422/222W1222/22231222/222W1222/22231222/222W1222/22231222/222W1222/33331333/11111111")
        b.put("front", "111/232/222", 5, 4).put("back", "44444444/33333333")
        sleeve(6)
        a.around("4343", 6).around("1111", 5)
    elif name == "hoodie":                                               # hood, cords, pouch, ribbed hem
        b.cloth(0, 11).put("front", "11d**d11/211dd112/22W11W22/22W22W22/22222w22/22222222/22333322/23222232/23222232/33222233/c1c1c1c1/bcbcbcbc")
        b.put("back", "21111112/32111123/33222233/13333331/21111112").sides("2222/2222", 0).around("bcbc", 11)
        b.put("top", ["11111111", "11****11", "1......1", "22222222"])
        sleeve(10)
        a.around("bcbc", 10)
    elif name == "overalls":                                             # shirt in the second colour, bib and straps
        b.cloth(0, 11, "c").put("front", "dd****dd/c3c**c3c/c3cccc3c/cG3333Gc/c322223c/c321123c/c322223c/33222233/22222222/22212222/22112212/11111111")
        b.put("back", "c3dccd3c/c3cccc3c/cc3cc3cc/ccc33ccc/ccc22ccc/cc3223cc/c322223c/33222233/22222222/22212222/22112212/11111111")
        b.sides("cccc/cccc/cccc/cccc/cccc/cccb/bcb3/3333/2222/2222/2122/1111", 0)
        sleeve(9, "c", "b")
        a.around("dddd", 6).around("bbbb", 7)
    elif name == "jacket":                                               # open jacket over a shirt of the second colour, zip, light lapels
        b.cloth(0, 11).put("front", "44d**d44/344dd443/234cc432/223dc322/222cc222/122dc221/1S2cc221/122dc2S1/222cb222/33scbs33/22scbs22/11kbbk11")
        b.put("back", "33344333/22222222/22222222/12222221/32222223/22211222/22222222/22222222/22122122/33333333/22222222/11111111")
        sleeve(11)
        a.around("3333", 9).around("SkSk", 10).around("1111", 11).put("right", "c44c/c33c", 0, 2)
    elif name == "tunic":                                                # crossed front, broad belt with buckle, embroidered edge
        b.cloth(0, 11).put("front", "2cd**dc2/22cddc22/222cc222/2222cd22/22222cd2/222222cd/lLTLLTLl/LLGGGYLL/lllglgll/22d22d22/cdcdcdcd/bbbbbbbb")
        b.put("back", "33cddc33/22222222/22122122/22222222/22122122/11222211/LTLLTLLT/lLLlLLLl/llllllll/22222222/cdcdcdcd/bbbbbbbb").sides("LTLL/LLlL/llll/2222/dcdc/bbbb", 6)
        sleeve(8)
        a.around("cdcd", 7).around("bbbb", 8)
    elif name == "sailor":                                               # big square collar with two stripes, knot
        b.cloth(0, 11).put("front", "cd****dc/bcd**dcb/2bcddcb2/22bRRb22/222RR222/22RrrR22/22r22r22/22222222/22222222/22222222/22122122/bbbbbbbb")
        b.put("back", "cccccccc/cddddddc/cccccccc/bbbbbbbb").sides("ccbb/dccb/ccb2/bb22", 0)
        sleeve(5)
        a.around("cccc", 4).around("dddd", 5)
    elif name == "robe":                                                 # left side over right, white under-robe, broad sash with a jade pendant; sleeves that widen, hands free
        b.cloth(0, 11).put("front", "3dW**Wd3/32dWWd33/322ddc22/222dc222/22dc2122/2dc22122/1c222121/bcdcccdb/acccbcca/1abbbba1/21332312/21332312")
        b.put("back", "33dWWd33/33333333/22333322/22233222/21233212/21222212/11222211/bcccccdb/accccbca/1abbbba1/21322312/21322312").sides("3333/2222/2222/2122/2122/2122/1121/cccc/bccb/abba/2132/2132", 0)
        b.put("front", "N/n/r/r", 6, 8)
        sleeve(9)
        a.sides("3333/2222/2232/2232/2132/2132/2132/2132/dccd/bbbb").put("front", "3332/3322/2322/2321/2321/2321/2321/2321/dccd/bbbb").put("back", "3333/2322/2322/2322/1322/1322/1322/1322/dccd/bbbb").put("bottom", ["1111"] * 4)
    elif name == "ruqun":                                                # short crossed blouse under a high skirt band; very wide sleeves with a border
        b.cloth(0, 4).put("front", "3dc**cd3/33dcdc33/332dc233/dddddddd/ccGYYGcc/cddccddc/bdcddcdb/bdcddcdb/bdcbdcdb/bdcbdcdb/bdcbdcdb/adcbdcda")
        b.put("back", "33dccd33/33333333/22322322/dddddddd/cccccccc/cddccddc/bdcddcdb/bdcddcdb/bdcbdcdb/bdcbdcdb/bdcbdcdb/adcbdcda").sides("3333/2232/2222/dddd/cccc/dcdc/dcbd/dcbd/dcbd/dcbd/dcbd/acba", 0)
        sleeve(9)
        a.sides("4433/3333/3332/3332/3232/3232/3232/3232/dddd/cbbc").put("front", "4433/3333/3332/3432/3432/3432/3432/2432/dddd/cbbc").put("back", "4433/3333/3333/3233/3233/3233/3233/2233/dddd/cbbc").put("bottom", ["2222"] * 4)
    elif name == "aodai":                                                # high collar, slanting row of buttons, a lotus on one side, long close sleeves
        b.put("top", ["33333333"] * 4).cloth(0, 11).put("front", "33d44d33/23344332/2222G322/222G3222/22G32222/1G322221/12222221/12222221/222222d2/22222ded/2222dcd2/22222n22")
        b.put("back", "33d44d33/33333333/22333322/22233222/12233221/12222221/11222211/12222221/22222222/22222222/22211222/22211222").sides("3333/2222/2222/1221/1221/1221/1221/2222/2222/2222/2222/2222", 0)
        sleeve(10)
        a.put("front", "3332/3322/2322/2322/2321/2321/2321/2321/2322/3332/dddd").sides("3333/2222/2232/2232/2132/2132/2122/2122/2222/3333/dddd")
    elif name == "plate":                                                # polished breastplate with brass edges, belt, short skirt of plates; shoulder plates, mail, bracers
        b.put("top", ["33333333"] * 4).put("top", "dSssSd/dsSSsd", 1, 1)
        b.put("front", "ddsSSsdd/d443333d/44443322/44433221/34433221/23433211/02332110/dccddccb/LlLGYLlL/33d22d22/22d21d21/11c11c11").put("back", "ddsSSsdd/d343343d/33433433/33322333/23322332/22322322/01222210/dccddccb/LlLLlLlL/33d33d22/22d21d21/11c11c11")
        b.sides("dddd/2333/2222/2222/1222/1122/0110/dccb/LlLl/3232/2121/1010", 0)
        a.put("top", ["dddd", "d43d", "d33d", "dddd"]).put("front", "4433/4332/3221/dccd/1bb1/sSsS/SsSs/dccd/4332/3322/dccb").sides("3443/3332/2221/dccd/1bb1/sSsS/SsSs/dccd/3332/2222/dccb").put("back", "3333/3222/2221/dccd/1bb1/sSsS/SsSs/dccd/3332/2222/dccb")
    elif name == "lamellar":                                             # rows of small plates on cords, broad belt; shoulder boards, cloth sleeves, bracers
        for y in range(1, 12):
            for face in ("front", "back", "right", "left"):
                b.put(face, ["43434343", "2c2c2c2c", "11111111"][y % 3][:b.at[face][2]], 0, y)
        b.put("front", "dc3**3cd/dc4343cd", 0, 0).put("back", "ddccccdd").sides("dddd/3232", 0)
        b.around("lTTl", 7).around("lLLl", 8).put("front", "GYYG/gGGg", 2, 7)
        a.put("top", ["dccd", "c33c", "c33c", "dccd"]).cloth(5, 10, "b")
        for face in ("front", "back", "right", "left"):
            a.put(face, "4343/2c2c/1111/4343/dccd/aaaa").put(face, "lTTl/lLLl/llll", 0, 8)
    elif name == "coat":                                                 # quilted, buttoned, with a fur collar, cuffs and edge
        b.put("top", ["WwWWwWWw", "wW****wW", "Ww****Ww", "wWwWWwWw"])
        quilt = ["33333333", "22232223", "11111111"]
        for y in range(2, 11):
            for face in ("front", "back", "right", "left"):
                b.put(face, quilt[(y - 2) % 3][:b.at[face][2]], 0, y)
        b.around("WwWW", 0).around("wWwW", 1).around("WwWw", 11).put("front", "21/G1/10/21/G1/10/21/G1/10", 3, 2)
        a.put("top", ["3333"] * 4)
        for y in range(10):
            a.around(quilt[y % 3], y)
        a.around("WwWW", 9).around("wWwW", 10)
    return b, a


def _body_leg(name) -> tuple[Net, Net]:
    b, g = Net(8, 12, 4), Net(4, 12, 4)
    if name == "none":                                                   # nobody stands there without underwear
        b.around("wwww", 10).around("wwww", 11)
        g.put("top", ["wwww"] * 4).around("WwWw", 0).around("wwww", 1)
        return b, g
    waist = lambda row, buckle="": b.around(row, 10).around("2222", 11).put("front", buckle, 3, 10) if buckle else b.around(row, 10).around("2222", 11)
    g.put("top", ["2222"] * 4)
    if name == "jeans":                                                  # seams, pockets, worn knees, turned up hem
        waist("lLlL", "GY")
        g.cloth(0, 11).put("front", "2212/2121/2222/2222/2333/2343/2333/2222/2222").put("right", "3121/1221/2222/2212/2222/2212/2222/2212/2222/2212").put("left", "1213/1221/2222/2122", 0, 0)
        g.put("back", "1221/2112/2112/1221").around("4343", 10).around("1111", 11)
    elif name == "shorts":
        waist("cdcd", "WW")
        g.cloth(0, 5).put("right", "2cd2/2cd2/2cd2/2cd2/2cd2/1bc1").around("1111", 5)
    elif name == "skirt":                                                # pleats
        waist("bcbc")
        for y in range(7):
            g.around("3212" if y else "4323", y)
        g.around("cdcd", 5).around("1010", 6)
    elif name == "cargo":
        waist("lLlL", "SZ")
        g.cloth(0, 11).put("right", "3333/1111/2222/2W22/2222/1111", 0, 4).put("left", "3333/1111/2222/22W2/2222/1111", 0, 4).put("front", "2222/2111", 0, 5).around("1212", 10).around("bcbc", 11)
    elif name == "sash":                                                 # wide trousers, a cloth belt with a hanging end
        waist("cdcc", "de")
        g.cloth(0, 11).put("right", "3dc2/2dc2/2cc2/2cb2/2dc2/2.c2".replace(".", "2")).put("front", "2321/2321/2321/2321/1321/2321/2321/2311/2321/3432/cdcd/bbbb").put("back", "1232/1232/1232/1232/1231/1232/1232/1132/1232/2343/cdcd/bbbb")
        g.around("cdcd", 10).around("bbbb", 11)
    elif name == "stripes":
        waist("1212", "GY")
        for y in range(12):
            g.around("2c2c" if y % 6 else "3d3d", y)
        g.around("1b1b", 11)
    elif name == "leggings":                                             # tight, with a laced seam
        waist("bcbc")
        g.cloth(0, 11, "2").put("right", "2cb2/2bc2/2cb2/2bc2/2cb2/2bc2/2cb2/2bc2/2cb2/2bc2/2cb2/1bc1").put("front", "2232/2332/2322", 0, 4)
    elif name == "hem":                                                  # the lower half of a robe, to the ground: folds, the ends of the sash in front, a border
        b.cloth(8, 11).around("cccd", 8).around("bbbc", 9)
        g.put("front", "132d/132d/232d/232d/232d/232c/232r/232r/2322/2322/dccd/bbbb").put("back", "2321/2321/2321/2321/2321/1321/1321/1322/1322/1322/dccd/bbbb")
        g.sides("2132/2132/2132/2132/2132/1132/1132/1232/1232/1232/dccd/bbbb")
    elif name == "longskirt":                                            # deep pleats, lighter towards the ground, a woven border
        b.cloth(7, 11).around("dddd", 7).around("cGcc", 8).around("3231", 9).around("3221", 10).around("3221", 11)
        for face in ("front", "back", "right", "left"):
            g.put(face, "3221/3221/3221/3231/3231/3232/3232/4232/4332/cdcd/dGdG/cccc")
        g.put("front", "d/d/e/d/d/e/c", 3, 0)
    elif name == "panels":                                               # the two long panels of an ao dai, open at the sides over wide trousers
        b.cloth(8, 11).sides("2222/2222/2dd2/cddc", 8)
        g.put("front", "2222/3221/3221/3221/3221/3221/3222/32d2/2ded/3d3d/cccd/bccc").put("back", "2222/3221/3221/3221/3221/3221/3222/3222/2222/3333/cccd/bccc")
        g.sides("3dd3/2dc2/2dc2/2dc2/2dc2/2dc2/2dc2/2dc2/2dc2/3dc3/cddc/bccb")
    elif name == "greaves":                                              # thigh plates, a round knee, shins with a ridge
        b.around("lLLl", 10).around("1111", 11).put("front", "GY", 3, 10)
        g.put("front", "4433/3332/2221/dccd/sSsS/3443/4dd3/2332/dccd/3432/2432/2321").put("back", "3333/2222/1221/dccd/KkKk/kKkK/lLLl/KkKk/dccd/2322/2322/1221").sides("3333/2322/1221/dccd/sSsS/2332/3dd2/1221/dccd/2332/2322/1221")
    elif name == "tassets":                                              # hanging rows of plates over cloth trousers
        b.around("43434343", 9).around("lTTl", 10).around("lLLl", 11)
        for face in ("front", "back", "right", "left"):
            g.put(face, "4343/2323/1c1c/4343/2323/1c1c/dccd/baab/cbbc/ccbc/cbbc/bbab")
    elif name == "quilted":                                              # padded winter trousers
        b.around("cdcc", 10).around("2222", 11)
        for y in range(12):
            g.around(("3333", "2232", "1111")[y % 3], y)
        g.put("right", "d/c/d/c/d/c/d/c/d/c/d/c", 1, 0).put("left", "d/c/d/c/d/c/d/c/d/c/d/c", 2, 0)
    return b, g


def _shoe(name) -> Net:
    g = Net(4, 12, 4)
    if name == "none":
        return g
    sole = lambda row: g.around(row, 11).put("bottom", ["K" * 4] * 4)
    if name == "sneakers":
        g.around("3323", 9).around("2222", 10).put("front", "WccW/2cc2/WWWW", 0, 9).put("right", "22c2/2cd2/WWWW", 0, 9).put("left", "2c22/2dc2/WWWW", 0, 9).around("dddd", 8)
        sole("WWWw")
    elif name == "boots":
        g.cloth(7, 10).around("3443", 7).put("front", "ScSc/2cc2/2cc2/3223", 0, 7)
        sole("lkll")
    elif name == "sandals":
        g.put("front", "LTTL/L**L/TLLT/llll", 0, 8).sides("L..T/.TL./llll", 9).put("back", "LTTL/L..L/TLLT/llll", 0, 8).around("llll", 11)
        g.put("bottom", ["llll"] * 4)
        g.put("front", "LTTL/*..*/TLLT".replace("*", "."), 0, 8)
    elif name == "loafers":
        g.around("2222", 10).put("front", "3443/GYYG/1111", 0, 9).sides("2233/2222", 9).put("back", "2112/2222", 0, 9)
        sole("KkKK")
    elif name == "highboots":                                            # folded top, buckle strap
        g.cloth(3, 10).around("cddc", 3).around("bccb", 4).around("1111", 5).around("lLLl", 8).put("front", "GG", 1, 8).put("right", "gG", 2, 8)
        sole("KkkK")
    elif name == "socks":
        g.cloth(5, 9).around("cccc", 6).around("dddd", 7).around("3333", 10)
        g.put("front", "2112", 0, 9)
        sole("2222")
    elif name == "wellies":
        g.cloth(5, 10).around("4343", 5).put("front", "2432/2432/2332", 0, 6).put("right", "2222/2W22", 0, 6)
        sole("cbcb")
    elif name == "cloth":                                                # low, embroidered, white sole
        g.sides("d..d/2332/2222", 8).put("front", "3dd3/2ed2", 0, 9).put("back", "3dd3/2222", 0, 9)
        sole("WWWw")
    elif name == "sabatons":                                             # overlapping plates
        g.put("front", "dccd/3443/2332/1221/3432", 0, 7).put("back", "dccd/3333/2222/1111/2222", 0, 7).sides("dccd/3332/2222/1221/2332", 7)
        sole("dccb")
    elif name == "furboots":
        g.cloth(7, 10).around("WwWW", 6).around("wWwW", 7).put("front", "3333/lTTl/2332", 0, 8).put("right", "2332/llll", 0, 8).put("left", "2332/llll", 0, 8)
        sole("KkkK")
    return g


def _skin_nets() -> tuple[Net, Net, Net, Net]:
    """Head with ears, brows' shadow, nose and mouth; body, arm and leg with a little modelling. Steps are skin colours."""
    head, body, arm, leg = Net(8, 8, 8), Net(8, 12, 4), Net(4, 12, 4), Net(4, 12, 4)
    head.put("top", ["33333333"] * 8).put("bottom", ["11111111"] * 8)
    head.put("front", "33333332/33433332/32222322/33333332/33322333/34333343/333mm332/22333321")
    head.sides("22222333/22223333/22223333/22213333/22312333/22232333/12222233/11112222").put("back", "22222222/22222222/22222222/22222222/22222222/12222221/11222211/11111111")
    body.put("top", ["33333333"] * 4).put("bottom", ["11111111"] * 4).cloth(0, 11, "2").put("front", "33233233/33333333/33333332/23322331/22222221/23322321/22333221/22332221/22222221/22222211/22222211/12222111")
    for limb in (arm, leg):
        limb.put("top", ["3333"] * 4).put("bottom", ["1111"] * 4).cloth(0, 11, "2")
        limb.put("front", "3332/3332/3332/3332/2322/2222/3332/3332/3322/3322/3322/2222")
    return head, body, arm, leg


def _eyes(i) -> list[str]:
    """Eye styles 0 to 7 share one drawing with small changes; q and Q are the two steps of the iris."""
    return ["........", "........", "........", ".hh..hh.", ".Wq..qW." if i % 2 == 0 else ".Wq..qW.", ".WQ..QW.", "........", "........"]


def sheet_codes() -> np.ndarray:
    """The picture of all cuts, 256 x 240 RGBA, encoded as wardrobe.glsl reads it."""
    out = np.zeros((240, 256, 4), np.uint8)
    out[0, 0], out[0, 1] = (77, 67, 75, 255), (0, 0, 0, 255)
    for table, x, n in ((SKINS, 8, 5), (CLOTH, 16, 5), (HAIR, 24, 5), (EYES, 32, 2)):
        for y, row in enumerate(table.values()):
            for i, c in enumerate(row.split()):
                out[y, x + i] = (*csk._rgb(c), 255)
    out[:16, 56:64] = (50, 50, 0, 255)                                   # FLARE in steps of 1/25 pixel, 50 = nothing
    for x, (kind, table) in enumerate((("hat", "hat"), ("hair", "hair"), ("body", "top"), ("sleeve", "top"), ("waist", "bottom"), ("leg", "bottom"), ("shoes", "shoes"))):
        for name, room in FLARE[kind].items():
            out[CUTS[table].index(name), 56 + x, :2] = [round((v + 2) * 25) for v in room]
    for name, room in LONG.items():
        out[CUTS["bottom"].index(name), 63, :3] = (*(round((v + 2) * 25) for v in room), 255)
    fixed = list(FIXED)
    for i, c in enumerate(FIXED.values()):
        out[i // 16, 40 + i % 16] = (*csk._rgb(c), 255)

    def draw(x0, y0, rows, first=2):
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c in ". ":
                    continue
                kind, step = ((first, int(c)) if c in "01234" else (3, ord(c) - 97) if c in "abcde" else (1, 3) if c == "*" else (5, 0) if c == "q" else (5, 1) if c == "Q" else
                              (1, 1) if c == "h" else (4, fixed.index(c)) if c in fixed else (0, 0))
                if not kind:
                    raise WardrobeError(f"unknown character {c!r} in a drawing")
                out[y0 + y, x0 + x] = (kind, step, 0, 255)
    head, body, arm, leg = _skin_nets()
    draw(0, 16, head.px, 1), draw(48, 16, body.px, 1), draw(72, 16, arm.px, 1), draw(88, 16, leg.px, 1)
    draw(32, 16, _eyes(0))
    for i, name in enumerate(CUTS["hair"]):
        low, up = _hair(name)
        draw(32 * (i % 8), 32 + 16 * (i // 8), low.px), draw(32 * (i % 8), 64 + 16 * (i // 8), up.px)
    for i, name in enumerate(CUTS["hat"]):
        draw(32 * (i % 8), 96 + 16 * (i // 8), _hat(name).px)
    for key, y, make in (("top", 128, _body_arm), ("bottom", 176, _body_leg)):
        for i, name in enumerate(CUTS[key]):
            b, a = make(name)
            draw(40 * (i % 6), y + 16 * (i // 6), b.px), draw(40 * (i % 6) + 24, y + 16 * (i // 6), a.px)
    for i, name in enumerate(CUTS["shoes"]):
        draw(16 * i, 224, _shoe(name).px)
    return out


def _png(art) -> bytes:
    return csk.write_png(art.shape[1], art.shape[0], np.ascontiguousarray(art, np.uint8).tobytes())


# ---------------------------------------------------------------- resource pack

VIEWS = ("front", "back", "turn")
FIGURE = (104, 160)                                                      # GUI pixels of the figure in the menu
TABS = ("skin", "eyes", "hair", "hat", "top", "bottom", "shoes")


def _spec(spec) -> dict:
    """Checked copy with the theme filled in: cuts (what the menu offers, in order), looks (three complete ones) and frame."""
    if "done" in spec:
        return spec
    known = {"namespace", "menu", "words", "theme", "cuts", "looks", "frame"}
    if set(spec) - known:
        raise WardrobeError(f"unknown {', '.join(sorted(set(spec) - known))}; known are {', '.join(sorted(known))}")
    out = {"namespace": "wardrobe", "menu": "wardrobe", "words": {}, "theme": "everyday", **spec}
    if out["theme"] not in THEMES:
        raise WardrobeError(f"theme {out['theme']!r} is unknown; choose from {', '.join(THEMES)}, and change cuts, looks and frame as you like")
    theme = THEMES[out["theme"]]
    bad = set(out.get("cuts", {})) - set(CUTS)
    if bad:
        raise WardrobeError(f"cuts: unknown {', '.join(sorted(bad))}; known are {', '.join(CUTS)}")
    out["cuts"] = {k: list(out.get("cuts", {}).get(k) or theme["cuts"].get(k) or CUTS[k]) for k in CUTS}
    for key, names in out["cuts"].items():
        wrong = [n for n in names if n not in CUTS[key]]
        if wrong or len(set(names)) != len(names):
            raise WardrobeError(f"cuts, {key}: {', '.join(map(str, wrong)) or 'a name'} {'is unknown' if wrong else 'stands there twice'}; choose from {', '.join(CUTS[key])}")
    wanted = out.get("looks") or theme["looks"]
    if isinstance(wanted, dict):                                         # own looks: the rest comes from the ready look of that name, else from the first one of the theme
        chosen = {n: look(**{**PRESETS.get(n, PRESETS[theme["looks"][0]]), **c}) for n, c in wanted.items()}
    else:
        unknown = [n for n in wanted if n not in PRESETS]
        if unknown:
            raise WardrobeError(f"looks: unknown {', '.join(map(str, unknown))}; ready ones are {', '.join(PRESETS)}. Or give your own: {{\"monk\": {{\"top\": \"robe\", \"top_color\": \"orange\"}}}}")
        chosen = {n: PRESETS[n] for n in wanted}
    if not 1 <= len(chosen) <= 3 or any(not re.fullmatch(r"[a-z0-9_]+", n) or n in ("random", "swap") for n in chosen):
        raise WardrobeError("looks: one to three, named with a-z, 0-9 and _ (not random or swap); the first one is what a new player wears")
    out["looks"] = chosen
    frame = out.get("frame") or theme["frame"]
    if isinstance(frame, str) and frame not in FRAMES:
        raise WardrobeError(f"frame {frame!r} is unknown; choose from {', '.join(FRAMES)}")
    if isinstance(frame, dict):
        from hud_map import RAMPS
        parts = ("board", "trim", "curtain", "carpet")
        if set(frame) - set(parts) or any(v not in RAMPS for v in frame.values()):
            raise WardrobeError(f"frame: {', '.join(parts)}, each one of {', '.join(RAMPS)}")
        base = FRAMES[theme["frame"]]
        frame = (*(frame.get(p, base[i]) for i, p in enumerate(parts)), base[4])
    out["frame"], out["done"] = FRAMES[frame] if isinstance(frame, str) else frame, True
    if not re.fullmatch(r"[a-z0-9_]{1,10}", out["namespace"]):
        raise WardrobeError("namespace: 1 to 10 of a-z, 0-9 and _ (it is part of scoreboard names)")
    return out


def assets(spec) -> tuple[dict[str, bytes], list[dict]]:
    """(files, glyphs) for core_shader_kit."""
    spec = _spec(spec)
    files, glyphs, sheet = {}, [], sheet_codes()
    for i, part in enumerate(PARTS):
        own = sheet.copy()
        own[0, 1, 0] = i
        layer = "humanoid_leggings" if part == "legs" else "humanoid"
        files[f"assets/{NS}/textures/entity/equipment/{layer}/wardrobe_{part}.png"] = _png(own)
        files[f"assets/{NS}/equipment/wardrobe_{part}.json"] = (json.dumps({"layers": {layer: [{"texture": f"{NS}:wardrobe_{part}", "dyeable": {"color_when_undyed": 0}}]}}) + "\n").encode()
        files[f"assets/{NS}/textures/item/wardrobe_{part}.png"] = _png(item_icon(part))
        files[f"assets/{NS}/models/item/wardrobe_{part}.json"] = (json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/wardrobe_{part}"}}) + "\n").encode()
    files["assets/minecraft/items/trial_key.json"] = (json.dumps({"model": {"type": "minecraft:select", "property": "minecraft:custom_model_data", "index": 0,
        "cases": [{"when": f"{NS}:{p}", "model": {"type": "minecraft:model", "model": f"{NS}:item/wardrobe_{p}"}} for p in PARTS],
        "fallback": {"type": "minecraft:model", "model": "minecraft:item/trial_key"}}}, indent=1) + "\n").encode()
    for v, view in enumerate(VIEWS):
        for i, part in enumerate((*PARTS, "bare")):
            glyphs.append({"id": f"figure_{view}_{part}", "kind": "doll", "art": (256, 240, sheet.tobytes()), "style": i + 8 * v, "slot": "wardrobe", "offset": (0, 6), "size": FIGURE,
                           "char": chr(0xF700 + len(glyphs))})
    glyphs += menu_glyphs(spec["frame"])
    files.update(icon_font(spec))
    files[f"assets/{NS}/textures/entity/wardrobe_bare.png"] = _png(bare_skin())
    return files, glyphs


def features(spec=None, more=None) -> dict:
    """Features for core_shader_kit.build(): the wardrobe with its menu figure."""
    return {**(more or {}), "wardrobe": {"spec": _spec(spec or {})}}


def figure(kit, choice: dict, view="front") -> dict:
    """The figure as a text component: any title, dialog or container title. It stands at the slot `wardrobe`."""
    g = kit.glyphs
    rows = [("bare", "#FFFFFF")] + [(p, f"#{code(p, choice):06X}") for p in ("legs", "feet", "chest", "head")]
    return {"text": "", "font": csk.FONT, "shadow_color": 0, "extra": [
        {"text": g[f"figure_{view}_{p}"]["char"] + csk.space(-g[f"figure_{view}_{p}"]["advance"]), "color": c} for p, c in rows]}


def item_icon(part) -> np.ndarray:
    """16 x 16 inventory icon: the garment from the front, in the colours of the gardener."""
    return _icon({"head": ("hat", "straw"), "chest": ("top", "jacket"), "legs": ("bottom", "jeans"), "feet": ("shoes", "boots")}[part], ("teal", "sand"))


# ---------------------------------------------------------------- pictures of the menu

def _colours(rows, first="teal", second="sand", skin="peach", hair=False) -> np.ndarray:
    """Rows of drawing characters as real pixels."""
    a, b, s = ([csk._rgb(c) for c in t.split()] for t in ((HAIR if hair else CLOTH)[first], CLOTH[second], SKINS[skin]))
    out = np.zeros((len(rows), len(rows[0]), 4), np.uint8)
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            tone = a[int(c)] if c in "01234" else b[ord(c) - 97] if c in "abcde" else s[3] if c == "*" else csk._rgb(FIXED[c]) if c in FIXED else None
            if tone:
                out[y, x] = (*tone, 255)
    return out


def _rim(art, colour=(23, 18, 28)) -> np.ndarray:
    seen = np.pad(art[..., 3] > 0, 1)
    near = seen | np.roll(seen, 1, 0) | np.roll(seen, -1, 0) | np.roll(seen, 1, 1) | np.roll(seen, -1, 1)
    out = np.zeros((*seen.shape, 4), np.uint8)
    out[near] = (*colour, 255)
    out[1:-1, 1:-1][art[..., 3] > 0] = art[art[..., 3] > 0]
    return out


def _face(net, name):
    x, y, w, h = net.at[name]
    return ["".join(r[x:x + w]) for r in net.px[y:y + h]]


def _icon(choice, tones=("teal", "sand"), size=16) -> np.ndarray:
    """A cut as a small picture, taken from the clothes themselves."""
    key, name = choice
    skin = [csk._rgb(c) for c in SKINS["peach"].split()]
    if key in ("hair", "hat"):
        # the head from the front and from one side, like a corner of the box, because most cuts differ at the side
        head = _skin_nets()[0]
        art = np.zeros((10, 14, 4), np.uint8)
        nets = [(head, None), (_hair("crop" if key == "hat" else name)[0], "chestnut"), (_hair(name)[1] if key == "hair" else _hat(name), "chestnut" if key == "hair" else tones[0])]
        for net, tone in nets:
            for face, x, take, dim in (("front", 0, slice(0, 8), 1.0), ("left", 8, slice(0, 6), 0.80)):
                part = _colours(_face(net, face), tone or "teal", tones[1], hair=key == "hair" and tone is not None or tone == "chestnut")[:, take]
                if tone is None:
                    part = np.array([[(*(skin[int(c)] if c in "01234" else csk._rgb(FIXED["m"])), 255) for c in row] for row in _face(net, face)], np.uint8)[:, take]
                seen = part[..., 3] > 0
                art[2:, x:x + part.shape[1]][seen] = np.concatenate([(part[seen][:, :3] * dim).astype(np.uint8), part[seen][:, 3:]], 1)
            if net is head:
                for x, white in ((1, 0), (6, 0)):
                    art[7, x], art[7, x + (1 if x == 1 else -1)] = (248, 244, 236, 255), (*csk._rgb("#3A2A3C"), 255)
        if name == "buns":
            art[0:2, 0:3] = art[0:2, 6:9] = (*csk._rgb(HAIR["chestnut"].split()[2]), 255)
            art[0, 0:3] = art[0, 6:9] = (*csk._rgb(HAIR["chestnut"].split()[3]), 255)
        if name in ("topknot", "halfup"):
            dark, light = (csk._rgb(HAIR["chestnut"].split()[k]) for k in (1, 3))
            art[0, 3:6], art[1, 2:7], art[1, 3:6] = (*light, 255), (*csk._rgb(FIXED["G"]), 255), (*dark, 255)
        if name == "bamboo":                                             # the brim is wider than the head
            cone = [csk._rgb(c) for c in CLOTH[tones[0]].split()]
            wide = np.zeros((12, 14, 4), np.uint8)
            wide[4:, 2:12] = art[2:, :10]
            for y, (reach, steps) in enumerate(((2, "44"), (4, "3433"), (6, "233433"), (7, "2323323"), (7, "1121211"))):
                for x in range(-reach, reach):
                    wide[y, 7 + x] = (*cone[int(steps[(x + reach) * len(steps) // (2 * reach)])], 255)
            art = _rim(wide)
        else:
            art = _rim(art[0 if name in ("buns", "topknot", "halfup") else 2:])
    elif key == "top":
        b, a = _body_arm(name)
        art = np.zeros((12, 14, 4), np.uint8)
        art[:, 3:11] = _colours(_face(b, "front"), *tones)
        art[:, :3] = _colours(_face(a, "front"), *tones)[:, :3]
        art[:, 11:] = _colours(_face(a, "front"), *tones)[:, 2::-1]
        art = _rim(art) if name != "none" else _none()
    elif key == "bottom":
        b, g = _body_leg(name)
        leg = _colours(_face(g, "front"), *tones)
        art = np.zeros((14, 9, 4), np.uint8)
        art[:2, :4], art[:2, 5:] = (part := _colours(_face(b, "front")[10:], *tones))[:, :4], part[:, 4:]
        art[:2, 4] = part[:, 4]
        art[2:, :4], art[2:, 5:] = leg, leg[:, ::-1]
        art[2, 4] = art[2, 3]
        if name in LONG:                                                 # one bell instead of two legs
            whole, art = np.concatenate([leg, leg[:, ::-1]], 1), np.concatenate([np.zeros((14, 2, 4), np.uint8), art, np.zeros((14, 3, 4), np.uint8)], 1)
            for y in range(12):
                w = 8 + 5 * y // 11
                art[2 + y] = 0
                art[2 + y, 6 - w // 2:6 - w // 2 + w] = whole[y, np.arange(w) * 8 // w]
        art = _rim(art) if name != "none" else _none()
    else:
        leg = _shoe(name)
        front = _colours(_face(leg, "right"), *tones)[3:]
        toe = _colours(_face(leg, "front"), *tones)[3:]
        art = np.zeros((9, 14, 4), np.uint8)
        art[:, 0:4], art[:, 7:11] = front, front
        art[6:, 4:6], art[6:, 11:13] = toe[6:, :2], toe[6:, :2]
        art = _rim(art) if name != "none" else _none()
    out = np.zeros((size, size, 4), np.uint8)
    h, w = min(size, art.shape[0]), min(size, art.shape[1])
    y, x = (size - h) // 2, (size - w) // 2
    out[y:y + h, x:x + w] = art[:h, :w]
    return out


def _none() -> np.ndarray:
    """A crossed circle: wear nothing."""
    yy, xx = np.mgrid[0:13, 0:13] - 6
    d = np.hypot(xx, yy)
    out = np.zeros((13, 13, 4), np.uint8)
    ring = (d < 6.4) & (d > 3.9) | (np.abs(xx - yy) < 1.5) & (d < 6)
    out[ring] = (*csk._rgb("#B83438"), 255)
    out[ring & (xx + yy < -2)] = (*csk._rgb("#E8695A"), 255)
    return _rim(out)


# 11 x 11: 1 to 5 blue, a to e greys to paper, A to E gold, x ink (see hud_map.ICONS)
SIGNS = {
    "turn": ["...xxxxx...", "..x44443x..", ".x43xxx43x.", ".x3x...x3x.", ".xxx..xxxxx", "......x333x", "xxx....x3x.", "x3x....xxx.", "x33xxxx3x..", ".x332223x..", "..xxxxxx..."],
    "random": ["...xxxxx...", ".xxeeeeexx.", "xeeexxeeedx", "xeeeeeeeddx", "xddeeeddccx", "xexdddccxcx", "xeeedcccccx", "xexedcxccxx", ".xeedccccx.", "..xxdccxx..", "....xxx...."],
    "swap": ["...........", "..xx.......", ".x4xxxxxx..", "x44444443x.", ".x3xxxxxx..", "..xx...xx..", "..xxxxxxCx.", ".xDDDDDDDCx", "..xxxxxxBx.", ".......xx..", "..........."],
    "armour": ["xxx.....xxx", "xedxxxxxdcx", "xeedddddccx", "xedddddcccx", ".xeddddccx.", ".xedddcccx.", ".xeddcccbx.", "..xddccbx..", "..xxdccxx..", "....xxx....", "..........."],
    "done": ["...........", ".........xx", "........x5x", ".......x54x", "xx....x54x.", "x5x..x54x..", "x44xx54x...", ".x4454x....", "..x44x.....", "...xx......", "..........."],
    "off": ["...xxxxx...", ".xx55544xx.", ".x5xxxx44x.", "x5xx..x43xx", "x5x..x43x3x", "x4x.x43x.3x", "x4xx43x..3x", "x443xx..x2x", ".x433xxx2x.", ".xx33222xx.", "...xxxxx..."]}


def _tile(art=None, lit=False, frame=FRAMES["wood"]) -> np.ndarray:
    """18 x 18: a sunken square of dark wood, or a lit one for the row of tabs."""
    from hud_map import RAMPS
    dark, ramp = [csk._rgb(c) for c in ("#17121C", "#2C2230", "#3C2E3C", "#55414A")], [csk._rgb(c) for c in RAMPS[frame[0]]]
    tone = [dark[0], ramp[1], ramp[2], ramp[3]] if lit else dark if frame[0] == "wood" else [dark[0], *(_mix(a, ramp[0], 0.45) for a in dark[1:])]
    out = np.zeros((18, 18, 4), np.uint8)
    out[:] = (*tone[2], 255)
    out[0], out[:, 0] = (*tone[1 if not lit else 3], 255), (*tone[1 if not lit else 3], 255)
    out[17], out[:, 17] = (*tone[3 if not lit else 1], 255), (*tone[3 if not lit else 1], 255)
    if art is not None:
        h, w = min(18, art.shape[0]), min(18, art.shape[1])
        part = out[(18 - h) // 2:(18 - h) // 2 + h, (18 - w) // 2:(18 - w) // 2 + w]
        seen = art[:h, :w, 3] > 0
        part[seen] = art[:h, :w][seen]
    return out


def _mix(a, b, part) -> tuple[int, int, int]:
    return tuple(int(x + (y - x) * part) for x, y in zip(a, b))


def _swatch(ramp) -> np.ndarray:
    """A ball of dyed wool."""
    c = [csk._rgb(x) for x in ramp.split()]
    c = c if len(c) == 5 else [c[0], c[0], c[1], c[1], tuple(min(255, v + 50) for v in c[1])]
    yy, xx = np.mgrid[0:14, 0:14] - 6.5
    d = np.maximum(np.maximum(np.abs(xx), np.abs(yy)), (np.abs(xx) + np.abs(yy)) * 0.70)
    out = np.zeros((14, 14, 4), np.uint8)
    out[d <= 7] = (23, 18, 28, 255)
    for part, tone in ((d <= 6, c[2]), ((d <= 6) & (xx + yy > 5), c[1]), ((d <= 6) & (xx + yy < -4), c[3])):
        out[part] = (*tone, 255)
    out[3:5, 3:5] = (*c[4], 255)
    out[3, 5] = (*c[4], 255)
    return out


def _eye(ramp) -> np.ndarray:
    lo, hi = (csk._rgb(c) for c in ramp.split())
    rows = ["..xxxxxxxx..", ".xWWWWWWWWx.", "xWWqqqqqqWWx", "xWqqQKKQqqWx", "xWqQQKKQQqWx", "xwqQQKKQQqwx", "xwwQQQQQQwwx", ".xwwQQQQwwx.", "..xxxxxxxx.."]
    out = np.zeros((9, 12, 4), np.uint8)
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c != ".":
                out[y, x] = (*{"x": (23, 18, 28), "K": (23, 18, 28), "W": (248, 244, 236), "w": (200, 196, 204), "q": lo, "Q": hi}[c], 255)
    out[3, 4] = (255, 255, 255, 255)
    return out


def _mark() -> np.ndarray:
    """20 x 20 golden frame around what is chosen."""
    out = np.zeros((20, 20, 4), np.uint8)
    yy, xx = np.mgrid[0:20, 0:20]
    d = np.minimum(np.minimum(xx, 19 - xx), np.minimum(yy, 19 - yy))
    out[d == 0], out[d == 1] = (*csk._rgb("#17121C"), 255), (*csk._rgb("#F6C64C"), 255)
    out[(d == 1) & (xx + yy < 14)] = (*csk._rgb("#FFEFA0"), 255)
    out[(d == 1) & (xx + yy > 26)] = (*csk._rgb("#D9932F"), 255)
    return out


def icon_table(spec=None) -> dict[str, np.ndarray]:
    """Every picture of the menu's buttons by name."""
    from hud_map import _drawing
    spec = _spec(spec or {})
    tile = lambda art=None, lit=False: _tile(art, lit, spec["frame"])
    first = next(iter(spec["looks"].values()))
    typical = lambda key: tile(_icon((key, next((n for n in (first[key], *spec["cuts"][key]) if n not in ("none", "bald")), "none")), (first[f"{key}_color"], first.get(f"{key}_accent", "sand")) if key != "hair" else ("teal", "sand")), True)
    sign = lambda n: _drawing(SIGNS[n], {"done": "green", "off": "red"}.get(n, "blue"))
    out = {"mark": _mark(), "empty": tile()}
    pictures = {"skin": _swatch(SKINS["peach"]), "eyes": _eye(EYES["blue"]), "hair": _icon(("hair", "bob")), "hat": _icon(("hat", "straw"), ("sand", "sand")), "top": _icon(("top", "tunic"), ("teal", "gold")),
                "bottom": _icon(("bottom", "jeans"), ("navy", "sand")), "shoes": _icon(("shoes", "boots"), ("red", "sand"))}
    out.update({f"tab_{t}": tile(pictures[t], True) if spec["theme"] == "everyday" or t in ("skin", "eyes") else typical(t) for t in TABS})
    out.update({f"sign_{n}": tile(sign(n), True) for n in SIGNS})
    for n, choice in spec["looks"].items():
        out[f"preset_{n}"] = tile(_icon(("top", choice["top"]), (choice["top_color"], choice["top_accent"])), True)
    for key in CUTS:
        for n in spec["cuts"][key]:
            out[f"{key}_{n}"] = tile(_none() if n in ("none", "bald") else _icon((key, n), ("teal", "sand")))
    out.update({f"eyes_{n}": tile(_eye(c)) for n, c in EYES.items()})
    for key, table in (("skins", SKINS), ("cloth", CLOTH), ("hairs", HAIR)):
        out.update({f"{key}_{n}": tile(_swatch(c) if n != "own" else _own()) for n, c in table.items()})
    return out


def _own() -> np.ndarray:
    """Keep your own skin: a head with a question mark."""
    from hud_map import _drawing
    return _drawing(["...xxxxxx...", "..xeeeeeex..", ".xeexxxxeex.", ".xeexeexeex.", ".xeeeeexeex.", ".xeeeexeeex.", ".xeeexeeeex.", ".xeeeeeeeex.", ".xeeexeeeex.", "..xddddddx..", "...xxxxxx..."], "blue")


FONT = f"{NS}:wardrobe"


def _chars(spec=None) -> dict[str, str]:
    return {n: chr(0xE000 + i) for i, n in enumerate(icon_table(spec))}


def icon_font(spec=None) -> dict[str, bytes]:
    """All button pictures in one texture, 12 in a row of 20 x 20 cells, and the font mck:wardrobe."""
    icons = icon_table(spec)
    rows = (len(icons) + 11) // 12
    art = np.zeros((rows * 20, 240, 4), np.uint8)
    for i, a in enumerate(icons.values()):
        y, x = i // 12 * 20, i % 12 * 20
        o = 1 if a.shape[0] == 18 else 0
        art[y + o:y + o + a.shape[0], x:x + a.shape[1]] = a
    chars = [chr(0xE000 + i) for i in range(len(icons))]
    lines = ["".join(chars[i:i + 12]).ljust(12, "\0") for i in range(0, len(chars), 12)]
    font = {"providers": [{"type": "space", "advances": {chr(csk.MINUS + i): -v for i, v in enumerate(csk.SPACES[:6])} | {chr(csk.PLUS + i): v for i, v in enumerate(csk.SPACES[:6])}},
                          {"type": "bitmap", "file": f"{NS}:font/wardrobe.png", "height": 20, "ascent": 13, "chars": lines}]}
    return {f"assets/{NS}/textures/font/wardrobe.png": _png(art), f"assets/{NS}/font/wardrobe.json": (json.dumps(font) + "\n").encode()}


def _board(w, h, stage=False, frame=FRAMES["wood"]) -> np.ndarray:
    """Wooden board of the menu. stage: a niche with a curtain and a round carpet for the figure."""
    from hud_map import RAMPS
    wood, gold, ink = ([csk._rgb(c) for c in RAMPS[k]] for k in (frame[0], frame[1], "ink"))
    base, bright, joint, grain = (csk._rgb(c) for c in ("#4A3038", "#5A3C40", "#2E2030", "#412A34"))
    if frame[0] != "wood":
        base, bright, joint, grain = _mix(wood[0], wood[1], 0.35), _mix(wood[0], wood[1], 0.75), _mix(wood[0], ink[0], 0.5), _mix(wood[0], wood[1], 0.15)
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    out = np.zeros((h, w, 4), np.uint8)
    light = (yy <= 6) | (xx <= 6)
    for k, tone in enumerate((ink[0], wood[3], wood[2], wood[2], wood[1], ink[0])):
        out[d == k] = (*tone, 255)
    out[(d == 1) & ~light] = (*wood[1], 255)
    out[(d == 3) & ((xx * 3 + yy * 7) % 23 < 3)] = (*wood[1], 255)
    inside = d > 5
    plank = (yy - 6) // 22
    out[inside] = (*base, 255)
    out[inside & ((yy - 6) % 22 == 0)] = (*bright, 255)
    out[inside & ((yy - 6) % 22 == 21)] = (*joint, 255)
    out[inside & ((xx * 5 + plank * 37 + (yy // 3) * 11) % 61 < 6) & ((yy - 6) % 22 % 7 == 4)] = (*grain, 255)
    if stage:
        wall = [csk._rgb(c) for c in frame[4].split()]
        out[inside] = (*wall[0], 255)
        out[inside & ((xx // 8 + yy // 8) % 2 == 0)] = (*wall[1], 255)
        out[inside & (np.abs(xx % 16 - 8) + np.abs(yy % 16 - 8) < 2)] = (*wall[2], 255)
        red, carpet = ([csk._rgb(c) for c in RAMPS[frame[k]]] for k in (2, 3))
        for side in (0, 1):
            x = xx - 6 if side == 0 else w - 7 - xx
            reach = 15 - np.clip(np.abs(yy - h * 0.62) * -0.10 + 6, 0, 6).astype(int)
            fold = (x + (yy > h * 0.62) * 1) % 5
            cloth = inside & (x >= 0) & (x < reach)
            for k, tone in ((0, 3), (1, 2), (2, 2), (3, 1), (4, 0)):
                out[cloth & (fold == k)] = (*red[tone], 255)
            tie = cloth & (np.abs(yy - int(h * 0.62)) < 2)
            out[tie] = (*gold[3], 255)
        for x in range(6, w - 6):                                        # valance in scallops
            drop = 15 + int(4 * abs(np.sin((x - 6) * np.pi / 14)))
            out[6:drop, x] = (*red[2 if x % 14 not in (6, 7) else 3], 255)
            out[drop - 2:drop - 1, x], out[drop - 1:drop, x] = (*gold[2], 255), (*ink[0], 255)
        floor = inside & (yy >= h - 30)
        out[floor] = (*wood[1], 255)
        out[floor & ((yy - h) % 6 == 0)] = (*wood[0], 255)
        out[floor & (yy == h - 30)] = (*ink[0], 255)
        e = ((xx + 0.5 - w / 2) / 36) ** 2 + ((yy - (h - 18)) / 9.5) ** 2
        for lim, tone in ((1.0, ink[0]), (0.90, gold[2]), (0.72, carpet[1]), (0.45, carpet[2]), (0.16, gold[2])):
            out[inside & (e < lim)] = (*tone, 255)
    for cx, cy in ((3, 3), (w - 4, 3), (3, h - 4), (w - 4, h - 4)):
        out[cy - 1:cy + 2, cx - 1:cx + 2] = (*gold[2], 255)
        out[cy - 1, cx - 1], out[cy + 1, cx + 1] = (*gold[4], 255), (*gold[1], 255)
    return out


def menu_glyphs(frame=FRAMES["wood"]) -> list[dict]:
    stage, board = _board(112, 172, True, frame), _board(192, 172, False, frame)
    as_art = lambda a: (a.shape[1], a.shape[0], np.ascontiguousarray(a, np.uint8).tobytes())
    return [{"id": "wardrobe_stage", "kind": "image", "art": as_art(stage), "slot": "wardrobe", "offset": (0, 0), "size": (112, 172), "char": "\uf720"},
            {"id": "wardrobe_board", "kind": "image", "art": as_art(board), "slot": "wardrobe_board", "offset": (0, 0), "size": (192, 172), "char": "\uf721",
             "height": 240, "ascent": 7}]     # as text it lies under all buttons; the game then draws every button above it, not only some


# ---------------------------------------------------------------- data pack

BASE_ITEM = "minecraft:trial_key"                                      # no recipe names it, so nobody gets a recipe message
ARMOUR = {"leather": "leather", "copper": "copper", "chainmail": "chainmail", "iron": "iron", "golden": "gold", "diamond": "diamond", "netherite": "netherite"}
PIECE = {"head": "helmet", "chest": "chestplate", "legs": "leggings", "feet": "boots"}
ROWS = {"skin": (None, "skin", None), "eyes": ("eyes", None, None), "hair": ("hair", "hair_color", None), "hat": ("hat", "hat_color", None), "top": ("top", "top_color", "top_accent"),
        "bottom": ("bottom", "bottom_color", "bottom_accent"), "shoes": ("shoes", "shoes_color", "shoes_accent")}
WORDS = {"title": "Wardrobe", "clothes": "Clothes", "random": "Surprise me", "swap": "Swap both colours", "armour": "Wear over armour: on or off", "off": "Take everything off", "done": "Done", "turn": "Turn around",
         "skin": "Skin", "eyes": "Eyes", "hair": "Hair", "hat": "Hat", "top": "Top", "bottom": "Trousers", "shoes": "Shoes", "own": "Keep my own skin", "highboots": "High boots", "tee": "T-shirt", "wellies": "Rubber boots", "bald": "No hair",
         "more": "press again for more", "topknot": "Top knot", "halfup": "Half up", "bamboo": "Bamboo hat", "guan": "Hair crown", "furhat": "Fur hat", "ruqun": "Wide sleeve blouse", "aodai": "Ao dai", "plate": "Plate armour",
         "lamellar": "Lamellar armour", "coat": "Winter coat", "hem": "Long robe", "longskirt": "Long skirt", "panels": "Ao dai panels", "greaves": "Leg armour", "tassets": "Plated skirt", "quilted": "Padded trousers",
         "cloth": "Cloth shoes", "sabatons": "Iron shoes", "furboots": "Fur boots",
         "now_on": "Now on", "now_off": "Now off", "keeps": "not covered, this piece keeps its own look", "head": "Head", "chest": "Chest", "legs": "Legs", "feet": "Feet"}
# A piece of armour that wears clothes, and any other real piece. In packs built earlier the mark was the number 1, without the old look.
DRESSED = "custom_data~{wardrobe_over:{}}|custom_data~{wardrobe_over:1b}"
REAL = "!custom_data~{wardrobe:1b},!custom_data~{wardrobe_over:{}},!custom_data~{wardrobe_over:1b}"


def item(part: str, value: int, name="Clothes") -> str:
    """The clothes as an item for /give and /item. Without the resource pack nothing is drawn on the player."""
    return (f"{BASE_ITEM}[custom_model_data={{strings:[\"{NS}:{part}\"]}},equippable={{slot:\"{part}\",asset_id:\"{NS}:wardrobe_{part}\",damage_on_hurt:false}},dyed_color={value},max_stack_size=1,"
            f"item_name=\"{name}\",enchantments={{\"minecraft:vanishing_curse\":1}},enchantment_glint_override=false,tooltip_display={{hidden_components:[\"minecraft:dyed_color\",\"minecraft:enchantments\"]}},custom_data={{wardrobe:1b}}]")


def _plain_looks() -> dict:
    """{item: equippable} of vanilla armour. Set to exactly this value, the component is the item's own again and is not stored."""
    looks = {}
    for p in PARTS:
        for name, asset in ({**ARMOUR, "turtle": "turtle_scute"} if p == "head" else ARMOUR).items():
            sound = {"golden": "gold", "chainmail": "chain"}.get(name, name)
            looks[f"minecraft:{name}_{PIECE[p]}"] = {"slot": p, "asset_id": f"minecraft:{asset}", "equip_sound": f"minecraft:item.armor.equip_{sound}"}
    return looks


def data_pack(kit, spec=None) -> dict[str, str]:
    """{path: text}: menu, choices, dressing. Players open it with /trigger NS.do set 9 or the function NS:open."""
    spec = _spec(spec or {})
    ns, words, out, chars = spec["namespace"], {**WORDS, **spec["words"]}, {}, _chars(spec)
    looks, first_look = spec["looks"], next(iter(spec["looks"]))
    keys = list(TABLES)
    obj = {k: f"{ns}.{i}" for i, k in enumerate(keys)}

    def fn(name, *lines):
        out[f"data/{ns}/function/{name}.mcfunction"] = "\n".join(lines) + "\n"
    op = lambda a, o, b: f"scoreboard players operation {a} {o} {b}"
    fn("load", f"scoreboard objectives add {ns} dummy", f"scoreboard objectives add {ns}.do trigger", f"scoreboard objectives add {ns}.tab dummy", f"scoreboard objectives add {ns}.view dummy", f"scoreboard objectives add {ns}.page dummy", f"scoreboard objectives add {ns}.over dummy",
       f"scoreboard objectives add {ns}.died deathCount", f"scoreboard objectives add {ns}.drop minecraft.custom:minecraft.drop",
       *(f"scoreboard objectives add {o} dummy" for o in obj.values()), f"scoreboard players set #16 {ns} 16", f"scoreboard players set #256 {ns} 256",
       f"data merge storage {ns}:t {{h:{json.dumps([f'{i:02X}' for i in range(256)])},plain:{json.dumps(_plain_looks())}}}")
    fn("tick", f"scoreboard players enable @a {ns}.do", f"execute as @a[scores={{{ns}.do=1..}}] at @s run function {ns}:do", f"scoreboard players add #beat {ns} 1",
       f"execute as @a[scores={{{ns}.over=1}}] run function {ns}:over/watch", *(f"execute as @a[scores={{{ns}.over=1,{ns}.{why}=1..}}] at @s run function {ns}:over/dropped" for why in ("died", "drop")),
       f"execute if score #beat {ns} matches 20.. run function {ns}:over/find",
       f"execute if score #beat {ns} matches 20.. as @a[tag={ns}.on] at @s run function {ns}:keep", f"execute if score #beat {ns} matches 20.. run scoreboard players set #beat {ns} 0")
    wears = lambda part, more="": f"*[custom_data~{{wardrobe:1b}}{more}]"
    fn("keep", "# Once a second: clothes that left their slot disappear, an empty slot is dressed again (after a death, or after real armour was taken off).",
       f"execute if items entity @s container.* {wears('')} run clear @s {BASE_ITEM}[custom_data~{{wardrobe:1b}}]", f"execute if items entity @s weapon.offhand {BASE_ITEM}[custom_data~{{wardrobe:1b}}] run item replace entity @s weapon.offhand with air",
       f"execute as @e[type=item,distance=..8] if items entity @s contents {BASE_ITEM}[custom_data~{{wardrobe:1b}}] run kill @s",
       f"tag @s remove {ns}.bare", *(f"execute unless items entity @s armor.{p} * run tag @s add {ns}.bare" for p in PARTS),
       f"# A piece that cannot be covered has the tag no_PART, so that it is not tried every second. Now and then it is, because another piece may be there.",
       *(f"execute if entity @s[tag={ns}.no_{p}] if predicate {{condition:\"minecraft:random_chance\",chance:0.2}} run tag @s remove {ns}.no_{p}" for p in PARTS),
       *(f"execute if score @s {ns}.over matches 1 if entity @s[tag=!{ns}.no_{p}] if items entity @s armor.{p} *[equippable,!glider,{REAL}] run tag @s add {ns}.bare" for p in PARTS),
       f"execute if entity @s[tag={ns}.bare] run function {ns}:wear")

    # --- numbers
    code_lines = []
    for i, part in enumerate(PARTS):
        code_lines.append(f"scoreboard players set #code {ns} 0")
        for j, key in enumerate(CODE[part]):
            if j:
                code_lines.append(op(f"#code {ns}", "*=", f"#16 {ns}"))
            if key:
                code_lines.append(op(f"#code {ns}", "+=", f"@s {obj[key]}"))
        code_lines.append(f"execute store result storage {ns}:v c.{part} int 1 run scoreboard players get #code {ns}")
        for b in (2, 1, 0):
            code_lines += [op(f"#byte {ns}", "=", f"#code {ns}"), op(f"#byte {ns}", "%=", f"#256 {ns}"), f"execute store result storage {ns}:v b.{part[0]}{b} int 1 run scoreboard players get #byte {ns}", op(f"#code {ns}", "/=", f"#256 {ns}")]
    fn("code", "# The look of @s as four numbers, for the clothes (storage v c) and in hex for the figure (v m).", *code_lines, f"function {ns}:hex with storage {ns}:v b")
    fn("hex", *(f"$data modify storage {ns}:v m.{p[0]}{b} set from storage {ns}:t h[$({p[0]}{b})]" for p in PARTS for b in range(3)))
    fn("wear", "# As a player: put the look on, for everybody to see.", f"tag @s add {ns}.on", f"function {ns}:code", f"function {ns}:dress with storage {ns}:v c")
    dress = []
    for p in PARTS:
        own = f"armor.{p} *[custom_data~{{wardrobe:1b}}]"
        put = item(p, 0, words["clothes"]).replace("dyed_color=0", f"dyed_color=$({p})")
        dress += [f"$execute if items entity @s {own} run item replace entity @s armor.{p} with {put}", f"$execute unless items entity @s armor.{p} * run item replace entity @s armor.{p} with {put}",
                  f"$execute if score @s {ns}.over matches 1 if items entity @s armor.{p} *[{DRESSED}] run item modify entity @s armor.{p} {{function:\"minecraft:set_components\",components:{{\"minecraft:dyed_color\":$({p})}}}}",
                  f"execute if score @s {ns}.over matches 1 if items entity @s armor.{p} *[{REAL}] run function {ns}:over/put {{p:\"{p}\"}}"]
    fn("dress", "# Only called by wear. Own clothes and empty slots get clothes; real armour is dressed over when the player wants it, its protection stays.", *dress)

    # --- over armour: the piece keeps everything and carries its old look in custom_data.wardrobe_over until it leaves the slot.
    # Every change of a piece is one single item command, so a failure leaves the piece as it was.
    store, old, data = f"storage {ns}:o", "i.components.\"minecraft:custom_data\".wardrobe_over", "\"minecraft:custom_data\""
    fn("over/read", "# As a player or a dropped item: a copy of the item in a slot as data, storage o i. A display that lives for this one moment reads any slot, and spares reading the whole player.",
       f"data modify {store} i set value {{}}", f"tag @s add {ns}.me", f"$execute at @s summon item_display run function {ns}:over/copy {{slot:\"$(slot)\"}}", f"tag @s remove {ns}.me")
    fn("over/copy", f"$item replace entity @s contents from entity @n[tag={ns}.me,distance=..1] $(slot)", f"data modify {store} i set from entity @s item", "kill @s")
    fn("over/plain", "# The look of a vanilla piece; it is not written in the item.", f"$data modify {store} e set from storage {ns}:t plain.\"$(id)\"")
    fn("over/set", "$item modify entity @s $(slot) {function:\"minecraft:set_components\",components:$(k)}")
    fn("over/put", "# As a player: the clothes over the armour in one slot. What has no look to give back, or wings, stays as it is; the menu says so (function note).",
       f"$execute if items entity @s armor.$(p) *[glider] run return run tag @s add {ns}.no_$(p)",
       f"$function {ns}:over/read {{slot:\"armor.$(p)\"}}", f"data modify {store} e set value {{}}", f"data modify {store} e set from {store} i.components.\"minecraft:equippable\"",
       f"execute unless data {store} e.slot unless data {store} i.components.\"!minecraft:equippable\" run function {ns}:over/plain with {store} i",
       f"$execute unless data {store} e{{slot:\"$(p)\"}} run return run tag @s add {ns}.no_$(p)",
       f"$data modify {store} w set value {{slot:\"armor.$(p)\",k:{{}}}}", f"data modify {store} w.k.\"minecraft:equippable\" set from {store} e",
       f"$data modify {store} w.k.\"minecraft:equippable\".asset_id set value \"{NS}:wardrobe_$(p)\"", f"$data modify {store} w.k.\"minecraft:dyed_color\" set from storage {ns}:v c.$(p)",
       f"data modify {store} w.k.{data} set from {store} i.components.{data}", f"data modify {store} w.k.{data}.wardrobe_over set value {{}}",
       f"data modify {store} w.k.{data}.wardrobe_over.equippable set from {store} e", f"data modify {store} w.k.{data}.wardrobe_over.dyed_color set from {store} i.components.\"minecraft:dyed_color\"",
       f"function {ns}:over/set with {store} w")
    fn("over/back", "# As a player or a dropped item: the piece in a slot gets its own look back and forgets the clothes.",
       f"$function {ns}:over/read {{slot:\"$(slot)\"}}", f"$data modify {store} w set value {{slot:\"$(slot)\",k:{{}}}}", f"data modify {store} e set value {{}}", f"data modify {store} e set from {store} {old}.equippable",
       f"execute unless data {store} e.slot run function {ns}:over/plain with {store} i", f"execute unless data {store} e.slot run return fail",
       f"data modify {store} w.k.\"minecraft:equippable\" set from {store} e",
       f"execute unless data {store} {old}.dyed_color run data modify {store} w.k.\"!minecraft:dyed_color\" set value {{}}", f"data modify {store} w.k.\"minecraft:dyed_color\" set from {store} {old}.dyed_color",
       f"data remove {store} {old}", f"execute store result score #count {ns} run data get {store} i.components.{data}",
       f"execute if score #count {ns} matches 0 run data modify {store} w.k.\"!minecraft:custom_data\" set value {{}}", f"execute unless score #count {ns} matches 0 run data modify {store} w.k.{data} set from {store} i.components.{data}",
       f"function {ns}:over/set with {store} w")
    loose = ["weapon.offhand", "player.cursor", *(f"player.crafting.{i}" for i in range(4))]
    fn("over/watch", "# As a player: a dressed piece outside the armour slots? Every tick for players who wear over armour, so it is itself again before it can be put into a chest.",
       *(f"execute if items entity @s {slot} *[{DRESSED}] run return run function {ns}:over/loose" for slot in ("container.*", "weapon.offhand", "player.cursor", "player.crafting.*")))
    back = lambda slot: f"execute if items entity @s {slot} *[{DRESSED}] run function {ns}:over/back {{slot:\"{slot}\"}}"
    fn("over/loose", *map(back, [f"container.{i}" for i in range(36)] + loose))
    fn("over/worn", *(back(f"armor.{p}") for p in PARTS))
    fn("over/dropped", "# As a player who died or dropped something.", f"execute as @e[type=item,distance=..16] {back('contents')[8:]}",
       f"scoreboard players set @s {ns}.died 0", f"scoreboard players set @s {ns}.drop 0")
    fn("over/find", "# Once a second: pieces that came to somebody in another way, out of a chest or from a plugin.", f"execute as @a run function {ns}:over/watch",
       f"execute as @a unless score @s {ns}.over matches 1 if items entity @s armor.* *[{DRESSED}] run function {ns}:over/worn", f"execute as @e[type=item] {back('contents')[8:]}")
    fn("armour", f"execute if score @s {ns}.over matches 1 run return run function {ns}:armour_off", f"scoreboard players set @s {ns}.over 1", f"function {ns}:wear")
    fn("armour_off", "# Real armour gets its own look back.", f"function {ns}:over/worn", f"scoreboard players set @s {ns}.over 0")
    fn("off", "# As a player: take the clothes off.", f"tag @s remove {ns}.on", f"function {ns}:armour_off", *(f"execute if items entity @s armor.{p} *[custom_data~{{wardrobe:1b}}] run item replace entity @s armor.{p} with air" for p in PARTS))

    # --- looks
    for name, choice in looks.items():
        fn(f"look/{name}", *(f"scoreboard players set @s {obj[k]} {TABLES[k].index(v)}" for k, v in choice.items()))
    lots = {k: [i for i, n in enumerate(t) if n in spec["cuts"][k] and (n not in ("none", "bald") or k == "hat")] or [0] for k, t in CUTS.items()}
    fn("look/random", *(f"execute store result score @s {obj[k]} run random value {int(k == 'skin')}..{11 if k == 'skin' else len(t) - 1}" for k, t in TABLES.items() if k not in CUTS),
       "# cuts only from the list of this menu", *(row for k, some in lots.items() for row in (f"execute store result score #pick {ns} run random value 0..{len(some) - 1}",
                                                    *(f"execute if score #pick {ns} matches {j} run scoreboard players set @s {obj[k]} {i}" for j, i in enumerate(some)))),
       "# second colours from the same few, so that it looks chosen", op(f"@s {obj['bottom_accent']}", "=", f"@s {obj['top_accent']}"), op(f"@s {obj['shoes_color']}", "=", f"@s {obj['top_accent']}"), op(f"@s {obj['hat_color']}", "=", f"@s {obj['top_color']}"))
    fn("look/swap", *(op(f"@s {obj[a]}", "><", f"@s {obj[b]}") for a, b in (("top_color", "top_accent"), ("bottom_color", "bottom_accent"), ("shoes_color", "shoes_accent"))))

    # --- menu
    fn("open", "# As a player: the menu. A first visit starts with a ready look.", f"execute unless score @s {ns}.tab matches 1..{len(TABS)} run function {ns}:look/{first_look}",
       f"execute unless score @s {ns}.tab matches 1..{len(TABS)} run scoreboard players set @s {ns}.tab 5", f"execute unless score @s {ns}.view matches 0..2 run scoreboard players set @s {ns}.view 0", f"function {ns}:draw")
    acts = ["random", "swap", *looks, *["empty"] * (3 - len(looks)), "armour", "off", "done"]
    many = [t for t in TABS if t in CUTS and len(spec["cuts"][t]) > 8]     # tabs with a second page: the pressed tab turns it
    do = [op(f"#do {ns}", "=", f"@s {ns}.do"), f"scoreboard players set @s {ns}.do 0", f"execute if score #do {ns} matches 9 run return run function {ns}:open", f"execute unless score @s {ns}.tab matches 1.. run return 0",
          f"execute if score #do {ns} matches 1..{len(TABS)} run function {ns}:tab", f"execute if score #do {ns} matches 8 run scoreboard players add @s {ns}.view 1", f"execute if score @s {ns}.view matches 3.. run scoreboard players set @s {ns}.view 0"]
    for t, tab in enumerate(TABS):
        for key, first in zip(ROWS[tab], (11, 21, 41)):
            if key in CUTS:                                              # buttons 11 to 18, on the second page 71 to 78
                do += [f"execute if score @s {ns}.tab matches {t + 1} if score #do {ns} matches {(11 if i < 8 else 63) + i} run scoreboard players set @s {obj[key]} {CUTS[key].index(n)}" for i, n in enumerate(spec["cuts"][key])]
            elif key:
                do += [f"execute if score @s {ns}.tab matches {t + 1} if score #do {ns} matches {first}..{first + len(TABLES[key]) - 1} store result score @s {obj[key]} run scoreboard players remove #do {ns} {first}"]
    signs = [f"execute if score #do {ns} matches {61 + i} run function {ns}:{'look/' + a if a in ('random', 'swap', *looks) else a}" for i, a in enumerate(acts) if a not in ("done", "empty")]
    fn("tab", "# Another tab, or the other page of this one.", f"scoreboard players operation #old {ns} = @s {ns}.tab", f"scoreboard players operation @s {ns}.tab = #do {ns}",
       f"execute unless score #old {ns} = #do {ns} run return run scoreboard players set @s {ns}.page 0", f"scoreboard players add @s {ns}.page 1", f"execute if score @s {ns}.page matches 2.. run scoreboard players set @s {ns}.page 0",
       *(f"execute if score @s {ns}.tab matches {i + 1} run scoreboard players set @s {ns}.page 0" for i, tab in enumerate(TABS) if tab not in many))
    fn("do", *do[:4], f"execute if score #do {ns} matches 68 run return run function {ns}:close", *signs, *do[4:7], op(f"#pick {ns}", "=", f"#do {ns}"),
       *(line.replace("if score #do", "if score #pick") for line in do[7:]),
       f"execute if score #pick {ns} matches 11..65 run function {ns}:wear", f"execute if score #pick {ns} matches 71..78 run function {ns}:wear", f"function {ns}:draw")
    fn("close", "dialog clear @s", f"function {ns}:wear", "playsound minecraft:item.armor.equip_leather player @s ~ ~ ~ 0.8 1.1")
    g = kit.glyphs
    for v, view in enumerate(VIEWS):
        fn(f"view/{v}", *(f"data modify storage {ns}:v m.g{i} set value \"{g[f'figure_{view}_{p}']['char'] + csk.space(-g[f'figure_{view}_{p}']['advance'])}\"" for i, p in enumerate(("bare", "legs", "feet", "chest", "head"))))
    fn("draw", "# One picture frame for everything that is chosen, then the page.", f"function {ns}:code", f"function {ns}:note", *(f"execute if score @s {ns}.view matches {v} run function {ns}:view/{v}" for v in range(3)),
       *(f"execute if score @s {ns}.tab matches {t + 1} run function {ns}:page/{tab}" for t, tab in enumerate(TABS) if tab not in many),
       *(f"execute if score @s {ns}.tab matches {t + 1} {when} score @s {ns}.page matches 1 run function {ns}:page/{tab}{end}" for t, tab in enumerate(TABS) if tab in many for when, end in (("unless", ""), ("if", "_2"))))
    line = lambda text: json.dumps(json.dumps("\n" + text, ensure_ascii=False)[1:-1], ensure_ascii=False)       # escaped twice: a macro puts it into the text of the button
    fn("note", "# For the tip of the button: is it on, and which pieces cannot be covered.",
       *(f"execute {when} score @s {ns}.over matches 1 run data modify storage {ns}:v m.n4 set value {line(words[w])}" for when, w in (("if", "now_on"), ("unless", "now_off"))),
       *(f"data modify storage {ns}:v m.n{i} set value \"\"" for i in range(4)),
       *(f"execute if score @s {ns}.over matches 1 if items entity @s armor.{p} *[{REAL}] run data modify storage {ns}:v m.n{i} set value {line(words[p] + ': ' + words['keeps'])}" for i, p in enumerate(PARTS)))
    armour_tip = {"text": words["armour"], "extra": [{"text": "$(n4)", "color": "gray"}, {"text": "$(n0)$(n1)$(n2)$(n3)", "color": "gold"}]}
    edge, tail = csk.space(-1), csk.space(-2)
    mark = csk.space(-20) + chars["mark"] + csk.space(-1)

    def button(icon, number, tip=None, slot_=None, on=False):
        text = edge + chars[icon] + (f"$({slot_})" if slot_ else mark if on else "") + tail
        out_ = {"label": {"text": text, "font": FONT, "color": "#FFFFFF", "shadow_color": 0}, "width": 20}
        if tip:
            out_["tooltip"] = tip
        if number:
            out_["action"] = {"type": "minecraft:run_command", "command": f"trigger {ns}.do set {number}"}
        return out_
    pretty = lambda n: words.get(n, n.replace("_", " ").capitalize())
    head = {"text": "", "extra": [{"text": csk.space(-110) + g["wardrobe_board"]["char"] + csk.space(110 - g["wardrobe_board"]["advance"]) + g["wardrobe_stage"]["char"] + csk.space(-g["wardrobe_stage"]["advance"]), "font": csk.FONT, "shadow_color": 0},
                                  *({"text": f"$(g{i})", "font": csk.FONT, "shadow_color": 0, "color": "#FFFFFF" if p == "bare" else f"#$({p[0]}0)$({p[0]}1)$({p[0]}2)"} for i, p in enumerate(("bare", "legs", "feet", "chest", "head"))), {"text": words["title"], "color": "#F6E3B8"}]}
    for tab, turned in [(tab, False) for tab in TABS] + [(tab, True) for tab in many]:
        style, first, second = ROWS[tab]
        name_of = lambda n: pretty(n) + (f" ({words['more']})" if n == tab and tab in many else "")
        rows = [button(f"tab_{n}", i + 1, name_of(n), on=n == tab) for i, n in enumerate(TABS)] + [button("sign_turn", 8, words["turn"])]
        marks, picks = [], []
        for key, start, count in ((style, 11, 8), (first, 21, 16), (second, 41, 16)):
            offer = [] if key is None else spec["cuts"][key][8 * turned:8 * turned + 8] if key in CUTS else list(TABLES[key])
            for i in range(count):
                if i >= len(offer):
                    rows.append(button("empty", None))
                    continue
                name, number = offer[i], start + i + (60 if turned and key in CUTS else 0)
                kind = key if key in CUTS or key == "eyes" else {"skin": "skins", "hair_color": "hairs"}.get(key, "cloth")
                rows.append(button(f"{kind}_{name}", number, pretty(name), f"m{number}"))
                marks.append(f"m{number}")
                if key in CUTS:
                    picks.append(f"execute if score @s {obj[key]} matches {CUTS[key].index(name)} run data modify storage {ns}:v m.m{number} set value \"{mark}\"")
            if key and key not in CUTS:
                picks += [f"scoreboard players operation #piece {ns} = @s {obj[key]}", f"scoreboard players add #piece {ns} {start}", f"execute store result storage {ns}:v p.n int 1 run scoreboard players get #piece {ns}", f"function {ns}:mark with storage {ns}:v p"]
        rows += [button("empty", None) if a == "empty" else button(f"preset_{a}" if a in looks else f"sign_{a}", 61 + i, armour_tip if a == "armour" else pretty(a)) for i, a in enumerate(acts)]
        dialog = {"type": "minecraft:multi_action", "title": head, "columns": 8, "pause": False, "after_action": "none", "can_close_with_escape": True, "actions": rows}
        blank, page = ",".join(f'{m}:""' for m in marks), tab + ("_2" if turned else "")
        fn(f"page/{page}", f"data merge storage {ns}:v {{m:{{{blank}}}}}", *picks, f"function {ns}:show/{page} with storage {ns}:v m")
        fn(f"show/{page}", "$dialog show @s " + json.dumps(dialog, ensure_ascii=False, separators=(",", ":")))
    fn("mark", f"$data modify storage {ns}:v m.m$(n) set value \"{mark}\"")

    # --- figures that are not players
    for name, choice in looks.items():
        gear = ",".join(f"{p}:{_as_nbt(p, code(p, choice), words['clothes'])}" for p in PARTS)
        fn(f"npc/{name}", "# A mannequin with a plain skin from the pack, dressed like a player.", f"summon mannequin ~ ~ ~ {{profile:{{texture:\"{NS}:entity/wardrobe_bare\",model:\"wide\"}},hide_description:1b,immovable:1b,Tags:[\"{ns}.npc\"],equipment:{{{gear}}}}}")
    fn("remove", f"execute as @a[tag={ns}.on] run function {ns}:off", f"function {ns}:over/find", f"data remove storage {ns}:o i", f"data remove storage {ns}:o w", f"kill @e[type=mannequin,tag={ns}.npc]", *(f"scoreboard objectives remove {o}" for o in (ns, f"{ns}.do", f"{ns}.tab", f"{ns}.view", f"{ns}.page", f"{ns}.over", f"{ns}.died", f"{ns}.drop", *obj.values())))
    out["data/minecraft/tags/function/load.json"] = json.dumps({"values": [f"{ns}:load"]}) + "\n"
    out["data/minecraft/tags/function/tick.json"] = json.dumps({"values": [f"{ns}:tick"]}) + "\n"
    fmt = csk.VERSIONS["1.21.11"]["data_pack"]
    out["pack.mcmeta"] = json.dumps({"pack": {"description": "Wardrobe", "min_format": fmt, "max_format": fmt}}) + "\n"
    return out


def _as_nbt(part, value, name) -> str:
    return (f"{{id:\"{BASE_ITEM}\",count:1,components:{{\"minecraft:equippable\":{{slot:\"{part}\",asset_id:\"{NS}:wardrobe_{part}\"}},\"minecraft:dyed_color\":{value},\"minecraft:item_name\":\"{name}\",\"minecraft:custom_data\":{{wardrobe:1b}}}}}}")


def bare_skin() -> np.ndarray:
    """A plain 64 x 64 player skin from the kit's own drawing, for mannequins."""
    out = np.zeros((64, 64, 4), np.uint8)
    head, body, arm, leg = (_colours(["".join(r) for r in n.px], "teal", "sand") for n in _skin_nets())
    tones = {csk._rgb(a): csk._rgb(b) for a, b in zip(CLOTH["teal"].split(), SKINS["peach"].split())}
    for net, spots in ((head, ((0, 0),)), (body, ((16, 16),)), (arm, ((40, 16), (32, 48))), (leg, ((0, 16), (16, 48)))):
        art = net.copy()
        for a, b in tones.items():
            art[(net[..., :3] == a).all(-1)] = (*b, 255)
        for x, y in spots:
            out[y:y + art.shape[0], x:x + art.shape[1]] = art
    for x in (9, 14):
        out[12:14, x], out[12:14, x + (1 if x == 9 else -1)] = (248, 244, 236, 255), (60, 40, 60, 255)
    return out


def build(spec, resources, datapack=None, more=None, mc=None) -> dict:
    """Write both packs. Parts of other tools in the same folders stay. more: other features of core_shader_kit for the same resource pack.
    mc: versions of the resource pack, see core_shader_kit.versions(); None keeps those of the folder. The data pack is written for 1.21.11; pack_port.py translates it."""
    spec = _spec(spec or {})
    manifest = csk.add("wardrobe_kit", features(spec, more), resources, standalone=True, mc=mc)
    if datapack:
        write(datapack, data_pack(csk.Kit(manifest), spec), "wardrobe_kit")
    return manifest


# ---------------------------------------------------------------- command line

def example(theme="everyday") -> dict:
    """A configuration with everything a server owner may want to change."""
    done = _spec({"theme": theme})
    names = {n for c in done["cuts"].values() for n in c}
    return {"namespace": "wardrobe", "theme": theme, "cuts": done["cuts"], "looks": done["looks"], "frame": THEMES[theme]["frame"],
            "words": {k: v for k, v in WORDS.items() if k in names or not any(k in c for c in CUTS.values())}}


def menu(spec, out) -> None:
    """Board, buttons and the first look as they stand on the screen, for judging the art. The game draws the same pictures."""
    from PIL import Image
    spec = _spec(spec)
    icons, first = {k: Image.fromarray(a) for k, a in icon_table(spec).items()}, next(iter(spec["looks"].values()))
    sheet = Image.new("RGBA", (112 + 4 + 192, 172), (0, 0, 0, 0))
    sheet.paste(Image.fromarray(_board(112, 172, True, spec["frame"])), (0, 0)), sheet.paste(Image.fromarray(_board(192, 172, False, spec["frame"])), (116, 0))
    kinds = ["tab_" + n for n in TABS] + ["sign_turn"], ["top_" + n for n in spec["cuts"]["top"][:8]], ["cloth_" + n for n in CLOTH], ["cloth_" + n for n in CLOTH], ["sign_random", "sign_swap", *("preset_" + n for n in spec["looks"]), *["empty"] * (3 - len(spec["looks"])), "sign_armour", "sign_off", "sign_done"]
    cells, chosen = [], {"tab_top", "top_" + first["top"]}
    for row in kinds:
        cells += row + ["empty"] * (-len(row) % 8)
    for i, name in enumerate(cells):
        x, y = 116 + 8 + i % 8 * 22, 10 + i // 8 * 22
        sheet.alpha_composite(icons[name], (x + 1, y + 1))
        if name in chosen:
            sheet.alpha_composite(icons["mark"], (x, y))
    sheet = sheet.resize((sheet.width * 3, sheet.height * 3), 0)
    try:
        body = figures([first], None, background=(255, 0, 255))
        px = np.array(body.convert("RGBA"))
        px[(px[..., :3] == (255, 0, 255)).all(-1)] = 0
        sheet.alpha_composite(Image.fromarray(px).crop((0, 0, 303, 512)), (31, 4))
    except csk.KitError as e:
        print(f"note: the figure needs EGL ({e})", file=sys.stderr)
    sheet.convert("RGB").save(out)


def figures(looks, out, view="front", background=(66, 60, 88)):
    """Figures side by side, drawn by the real shader without the game (needs EGL). Without out the picture is returned."""
    import tempfile
    from PIL import Image
    from core_shader_gl import render_line
    with tempfile.TemporaryDirectory() as tmp:
        build({}, tmp)
        files = csk._pack_files(tmp)
    sheet = Image.new("RGB", (330 * len(looks), 520))
    for i, choice in enumerate(looks):
        items = [(f"figure_{view}_bare", (255, 255, 255), 255)] + [(f"figure_{view}_{p}", csk._rgb(code(p, choice)), 255) for p in ("legs", "feet", "chest", "head")]
        raw = render_line(files, items, size=(1080, 720), gui_scale=3, background=background)
        sheet.paste(Image.frombytes("RGBA", (1080, 720), raw).convert("RGB").crop((0, 160, 330, 680)), (330 * i, 0))
    if out is None:
        return sheet
    sheet.save(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("example")
    p.add_argument("theme", nargs="?", default="everyday", choices=THEMES)
    p = sub.add_parser("menu")
    p.add_argument("config"), p.add_argument("out")
    p = sub.add_parser("build")
    p.add_argument("config"), p.add_argument("resources"), p.add_argument("datapack", nargs="?"), p.add_argument("--mc", help="1.21.11, 26.3, 26.4 or all")
    p = sub.add_parser("sheet")
    p.add_argument("out")
    p = sub.add_parser("figures")
    p.add_argument("out"), p.add_argument("--view", choices=VIEWS, default="front"), p.add_argument("--theme", choices=THEMES)
    p = sub.add_parser("code")
    for key, names in TABLES.items():
        p.add_argument("--" + key.replace("_", "-"), choices=names, metavar="NAME", help=", ".join(names))
    a = parser.parse_args(argv)
    try:
        if a.cmd == "example":
            print(json.dumps(example(a.theme), indent=1))
        elif a.cmd == "build":
            from pathlib import Path
            spec = json.loads(Path(a.config).read_text(encoding="utf-8"))
            build(spec, a.resources, a.datapack, mc=a.mc)
            ns = _spec(spec)["namespace"]
            print(a.resources + (f"\n{a.datapack}: /reload, then /trigger {ns}.do set 9 opens the menu" if a.datapack else ""))
        elif a.cmd == "menu":
            from pathlib import Path
            menu(json.loads(Path(a.config).read_text(encoding="utf-8")), a.out)
            print(a.out)
        elif a.cmd == "sheet":
            from PIL import Image
            icons = list(icon_table().values())
            out = Image.new("RGB", (12 * 20, (len(icons) + 11) // 12 * 20), (60, 60, 66))
            for i, art in enumerate(icons):
                out.paste(Image.fromarray(art), (i % 12 * 20, i // 12 * 20), Image.fromarray(art))
            out.resize((out.width * 4, out.height * 4), 0).save(a.out)
            print(a.out)
        elif a.cmd == "figures":
            figures([PRESETS[n] for n in THEMES[a.theme]["looks"]] if a.theme else list(PRESETS.values()), a.out, a.view)
            print(a.out)
        else:
            choice = look(**{k: v for k in TABLES if (v := getattr(a, k))})
            for part in PARTS:
                print(f"{part:6}{code(part, choice):9}  item replace entity @s armor.{part} with {item(part, code(part, choice))}")
    except (csk.KitError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

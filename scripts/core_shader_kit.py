#!/usr/bin/env python3
"""Compose server-driven core shaders for a vanilla resource pack: 1.21.11, 26.3, 26.4, or one pack for all of them.

The game loads one version of each core shader file, so two packs that both change text
overwrite each other. This tool builds one conflict-free set from the features you pick.
A server triggers every feature with things it can already send: a text colour, a glyph,
an item tint, a glowing team, a boss bar flag, a dimension attribute. No mod is needed.

  core_shader_kit.py list [FEATURE]                    features, triggers and limits
  core_shader_kit.py build OUT --features a,b,c        write the pack part into folder OUT
  core_shader_kit.py build OUT --config kit.json       same, with options (see `list --config`)
  core_shader_kit.py build OUT --merge PACK --merge P2 join whole resource packs (with or without shaders) into one
  core_shader_kit.py build OUT ... --mc 26.3           for another Minecraft version; --mc all: one pack that fits every version
  core_shader_kit.py check PACK [--compile]            find missing files, conflicts, bad GLSL
  core_shader_kit.py check PACK --mc 26.3              may this pack, also one from elsewhere, be sent to that version?
  core_shader_kit.py trigger --tint amber --effect wave --slot top_left --source actionbar
  core_shader_kit.py text "Boss" --effect fire [...]   the ready text component as JSON
  core_shader_kit.py commands PACK                     every trigger of a built pack as commands
  core_shader_kit.py hud PACK DATAPACK --config hud.json   data pack that keeps a HUD up to date from scores (`list --hud`)
  core_shader_kit.py overlay void --strength 0.7 --tint '#C8A060' --plain "Sandstorm"      ready title component
  core_shader_kit.py dimension DATAPACK orbit:nebula --mood void     a dimension with a painted sky
  core_shader_kit.py screens PACK DATAPACK             functions for the screen effects (low health, cold, arena ...), one per player
  core_shader_kit.py render PACK NAME out.png          draw an overlay, effect or bar offline
Minimap, waypoints: hud_map.py. Clothes and character menu: wardrobe_kit.py. Both write their part through this tool.

Python: from core_shader_kit import build, check, Kit
        kit = Kit(build(["text_effects", "hud_anchor"], "pack"))
        kit.text("Boss", effect="fire")                -> dict, a text component
All GLSL is original work in data/core-shader-kit. No Mojang file is read, copied or shipped.
"""

from __future__ import annotations

import argparse
import functools
import itertools
import json
import re
import struct
import sys
import zlib
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "core-shader-kit"
VERSIONS = {"1.21.11": {"resource_pack": [75, 0], "data_pack": [94, 1]},      # the source of all shaders; shader_port.py translates them for the others
            "26.3": {"resource_pack": [97, 1], "data_pack": [121, 0]}, "26.4.1": {"resource_pack": [104, 0], "data_pack": [129, 0]}}
SAME = {"26.4": "26.4.1"}                                             # these two read the same packs
NS, FONT = "mck", "mck:hud"
CORE = "assets/minecraft/shaders/"
INCLUDE = f"assets/{NS}/shaders/include/"
MANIFEST = f"assets/{NS}/core-shader-kit.json"


class KitError(ValueError):
    """A request that cannot work, with the reason."""


# ---------------------------------------------------------------- one table for every reserved value

# Tints a trigger can carry. Only the first hex digit of each channel goes over the wire; the shader restores
# the exact colour. Entry 0 is the text shadow.
PALETTE = {
    "shadow": "#171415", "white": "#FFFFFF", "black": "#000000", "dark_blue": "#0000AA", "dark_green": "#00AA00",
    "dark_aqua": "#00AAAA", "dark_red": "#AA0000", "dark_purple": "#AA00AA", "gold": "#FFAA00", "gray": "#AAAAAA",
    "dark_gray": "#555555", "blue": "#5555FF", "green": "#55FF55", "aqua": "#55FFFF", "red": "#FF5555",
    "light_purple": "#FF55FF", "yellow": "#FFFF55",
    "spring": "#F29BB2", "leaf": "#7FB069", "summer": "#1FA7A0", "sand": "#F2CC8F", "autumn": "#D9662B",
    "amber": "#F2B134", "winter": "#7FB7E6", "night": "#26365E", "paper": "#FFF8EC",
}
# Red low digit of a trigger colour.
EFFECTS = {"none": 0, "wave": 1, "shake": 2, "rainbow": 3, "shine": 4, "pulse": 5, "glitch": 6, "type": 7, "bounce": 8,
           "gradient": 9, "outline": 10, "fire": 11, "frost": 12, "neon": 13, "swing": 14}
SIZED = {"wave", "shake", "glitch", "bounce", "outline", "swing"}     # their parameter is the text scale
# Blue low digit: 13 = text effect in place, else the line the server uses. 0, 5, 10 and 15 stay free, because the
# sixteen vanilla colours end in them, so ordinary text can never be a trigger.
EFFECT_DIGIT = 13
SOURCES = {"actionbar": 1, "title": 2, "subtitle": 3, "bossbar1": 4, "bossbar2": 6, "bossbar3": 7, "bossbar4": 8, "bar": 9}     # bar = action bar or any boss bar, found by its height
# Green low digit of a HUD trigger. Screen point (0..1) and GUI pixels to add. Up to 16.
SLOTS = {
    "top_left": (0, 0, 4, 4), "top": (0.5, 0, 0, 4), "top_right": (1, 0, -4, 4),
    "left": (0, 0.5, 4, 0), "center": (0.5, 0.5, 0, 0), "right": (1, 0.5, -4, 0),
    "bottom_left": (0, 1, 4, -4), "bottom": (0.5, 1, 0, -4), "bottom_right": (1, 1, -4, -4),
    "corner": (0, 0, 0, 0),
}
# Slots of the ready parts keep one number in every pack. Their finished data packs carry it in colours, and a merge must not change it.
FIXED_SLOTS = {"map_text": 15, "wardrobe": 14, "wardrobe_board": 13}
KINDS = {"image": 1, "bar": 2, "dial": 3, "overlay": 4, "world": 5, "sky": 6, "map": 7, "pin": 8, "sheet": 9, "coords": 10, "waypoint": 11, "beam": 12,
         "route": 13, "doll": 14}
MAP_KINDS, WAY_KINDS = ("map", "pin", "sheet", "coords"), ("waypoint", "beam", "route")
SHIFT = {**{chr(0xF800 + i): 1 << i for i in range(23)}, **{chr(0xF820 + i): -(1 << i) for i in range(23)}}      # carries the view of the minimap, see hud_map.py
OVERLAYS = {
    "fade": "solid colour, #RRGGBB; opacity from the title fade", "low_health": "red heartbeat vignette",
    "freeze": "ice crystals from the edges", "burn": "flames at the bottom and sides",
    "poison": "green swirl with bubbles", "cinematic": "black bars, strength = height",
    "wipe": "petals close the screen, #RRGGBB, clock = title fade", "iris": "circle closes, #RRGGBB, clock = title fade",
    "hurt": "arc towards the attacker, param = angle", "speed": "speed lines", "void": "dark tendrils",
    "vignette": "still, soft edge in any tint", "wipe_hex": "growing hexagons, #RRGGBB, clock = title fade",
    "wipe_blocks": "blocks drop into place, #RRGGBB, clock = title fade", "wipe_scan": "scan lines slide in, #RRGGBB, clock = title fade",
    "wipe_ink": "ink blot from the middle, #RRGGBB, clock = title fade",
    "freeze_break": "the frost of freeze breaks off and falls, clock = title fade-out",
    "wipe_out": "the gust of wipe moves on and opens the screen, #RRGGBB, clock = title fade-out",
}
COLOR_OVERLAYS = {"fade", "wipe", "wipe_out", "iris", "wipe_hex", "wipe_blocks", "wipe_scan", "wipe_ink"}     # their colour is #RRGGBB
TINTED_OVERLAYS = {"low_health", "freeze", "freeze_break", "burn", "poison", "cinematic", "speed", "void", "vignette"}   # strength plus an own tint
# Drawn sheets: which effects show which one, and the pieces that must be there, in the order the shader counts them.
# The corner sheets (frost, health, vines, ink) may have any 1 to 16 pieces.
SHEET_OF = {"freeze": "frost", "freeze_break": "frost", "low_health": "health", "burn": "flames", "poison": "vines", "void": "ink", "wipe": "petals", "wipe_out": "petals",
            "circle": "mark", "cone": "mark", "lane": "mark", "shockwave": "mark", "runes": "runes", "portal": "portal", "slash": "slash"}
SHEET_PIECES = {"petals": ["petal1", "petal2", "petal3", "petal4", "petal5", "petal6", "small1", "small2", "small3", "small4", "near1", "near2", "front", "fill"],
                "mark": ["rim", "ground", "sign", "puff1", "puff2", "puff3", "stone1", "stone2"], "runes": ["rim", "ground", "sign"], "slash": ["stroke"],
                "portal": ["rim1", "rim2", "rim3", "sky", "far", "near", "bough", "bit1", "bit2", "bit3", "bit4", "bit5"],
                "flames": ["big1", "big2", "big3", "big4", "mid1", "mid2", "mid3", "mid4", "low1", "low2", "low3", "low4", "spark1", "spark2", "spark3", "spark4"]}
PLAIN_OVERLAY = {"low_health": "Low health!", "freeze": "You are freezing!", "burn": "You are burning!", "poison": "Poisoned!", "hurt": "!"}
OVERLAY_CHARS = {"freeze_break": 0xE930, "wipe_out": 0xE931}
MODULE_OVERLAY = 64                                                # first style number of overlays from modules
WORLD = {
    "circle": "round telegraph that fills", "cone": "90 degree telegraph", "lane": "straight telegraph",
    "shockwave": "expanding ring", "portal": "opening swirl", "shield": "hexagon force field",
    "runes": "magic circle that draws itself", "slash": "crescent sweep", "aura": "rising motes",
    "tech": "turning technical ring", "wall": "rectangular hexagon field", "target": "four corner brackets around a square",
}
ITEM_ALPHA = {"glow": 253, "shimmer": 252, "energy": 251, "hologram": 250, "rainbow": 249, "dissolve": 248, "pulse": 247,
              "flame": 246, "stars": 245}
GLOW_TEAMS = {"black": "rainbow", "dark_blue": "electric blue", "dark_gray": "ember"}
MOODS = {"blood_moon": 1, "void": 2, "storm": 3, "ember": 4, "aurora": 5, "golden_hour": 6}
MOOD_BASE, MOOD_STEP = 1152, 16

# What a player without the pack sees for a world effect: four lines of ordinary characters in the same square.
_RING = ["● ● ●", "●       ●", "●       ●", "● ● ●"]
_BOX = ["┌───┐", "│       │", "│       │", "└───┘"]
PLAIN_WORLD = {"cone": ["● ● ● ●", "●  ●", " ", " "], "lane": _BOX, "target": _BOX, "wall": ["▒▒▒▒"] * 4, "slash": ["● ● ● ●", "●       ●", " ", " "]}
PLAIN_KEY = "mck.skin"                                              # only the pack's language file knows this key

SPACES = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
MINUS, PLUS = 0xE901, 0xE911                                       # U+E901.. are -1, -2, -4 ... U+E911.. are +1, +2, +4 ...
FIRST = {**dict.fromkeys(("map", "pin", "sheet", "coords", "waypoint", "beam", "route", "doll"), 0xEC00), "overlay": 0xE920, "world": 0xE940, "sky": 0xE950, "bar": 0xE960, "dial": 0xE980, "image": 0xE9A0}

_HEARTS = [f"heart/{a}{b}{c}{d}" for a in ("", "poisoned_", "withered_", "absorbing_", "frozen_") for b in ("", "hardcore_")
           for c in ("full", "half") for d in ("", "_blinking")]
HIDE = {
    "hearts": [f"hud/{n}" for n in _HEARTS] + [f"hud/heart/container{a}{b}" for a in ("", "_hardcore") for b in ("", "_blinking")],
    "food": [f"hud/food_{a}{b}" for a in ("empty", "half", "full") for b in ("", "_hunger")],
    "armor": [f"hud/armor_{a}" for a in ("empty", "half", "full")],
    "air": ["hud/air", "hud/air_bursting", "hud/air_empty"],
    "xp_bar": ["hud/experience_bar_background", "hud/experience_bar_progress"],
    "xp_level": [],
    "locator_bar": ["hud/locator_bar_background", "hud/locator_bar_arrow_up", "hud/locator_bar_arrow_down"]
                   + [f"hud/locator_bar_dot/default_{i}" for i in range(4)] + ["hud/locator_bar_dot/bowtie"],
    "hotbar": ["hud/hotbar", "hud/hotbar_selection", "hud/hotbar_offhand_left", "hud/hotbar_offhand_right"],
    "crosshair": ["hud/crosshair"],
    "effect_icons_frame": ["hud/effect_background", "hud/effect_background_ambient"],
    **{f"bossbar_{c}": [f"boss_bar/{c}_background", f"boss_bar/{c}_progress"]
       for c in ("white", "pink", "blue", "red", "green", "yellow", "purple")},
}

TEXT_CORE = [f"core/rendertype_text{a}{b}.{s}" for a in ("", "_intensity") for b in ("", "_see_through") for s in ("vsh", "fsh")]
FEATURES = {
    "text_effects": {
        "about": "Letters that wave, shake, bounce, burn, shine or type themselves, in chat, titles, bars, lore, dialogs, name tags, signs and text displays.",
        "trigger": "text colour from trigger(): first digits = tint, last digits = effect, parameter, D",
        "limits": "Tints come from the palette. Set shadow_color too, or the shadow stays still. Outline works in the GUI only.",
        "core": TEXT_CORE},
    "hud_anchor": {
        "about": "Moves an action bar, title, subtitle or boss bar line to a slot such as top_left, at any GUI scale.",
        "trigger": "text colour from trigger(slot=, source=), or the helper kit.hud()",
        "limits": "The line must have a total width of zero (kit.hud adds the spaces). Boss bars 1 to 4 only.",
        "options": {"slots": {"NAME": "[screen x 0..1, screen y 0..1, pixels x, pixels y], at most 6 more"}},
        "core": TEXT_CORE},
    "images": {
        "about": "Any picture as a glyph that places itself: logos, frames, dialog panels, icons. Size is free.",
        "trigger": "glyph from kit.glyph(id) in any title, action bar, boss bar, dialog title or container title",
        "limits": "Art up to 256 x 254 pixels per glyph; bigger panels are drawn larger or cut into tiles.",
        "options": {"images": [{"id": "logo", "art": "logo.png", "slot": "top", "offset": [0, 0], "size": "[w, h], default art size"}]},
        "core": TEXT_CORE},
    "gauges": {
        "about": "Bars and round cooldown dials with a smooth fill and a ghost that shows recent loss.",
        "trigger": "glyph + colour #VVGG00: VV fill 00..FF, GG ghost",
        "limits": "One update per sent text, so 20 steps per second at most.",
        "options": {"gauges": [{"id": "boss", "kind": "bar or dial", "slot": "top", "offset": [0, 14], "size": [160, 8], "color": "#D9662B",
                                "art": "optional PNG: empty picture above, full picture below"}]},
        "core": TEXT_CORE},
    "overlays": {
        "about": "Full-screen effects from one glyph: " + ", ".join(OVERLAYS) + ".",
        "trigger": "glyph + colour #SSPP00: SS strength, PP parameter. fade, iris and all wipes: #RRGGBB. A tint of its own: `overlay NAME --tint`",
        "limits": "Drawn over the hotbar, under chat. A player with the HUD hidden (F1) sees none.",
        "options": {"sheets": {"freeze": {"sheet": "optional PNG", "pieces": {"NAME": {"box": "[x, y, w, h]", "slot": "top_left", "offset": [0, 0], "delay": 0.2}}, "tint": "#RRGGBB"}}},
        "core": TEXT_CORE},
    "world_fx": {
        "about": "Effects at a place in the world, on a text display: " + ", ".join(WORLD) + ".",
        "trigger": "text_display with the glyph; colour = tint, text_opacity -128..-1 = clock, interpolated by the client",
        "limits": "Flat. Seen from the front only; add a second display for the back. Does not follow uneven ground.",
        "options": {"sheets": {"circle": {"sheet": "optional PNG", "pieces": {"sign": {"box": "[x, y, w, h]"}}, "tint": "#RRGGBB"}}},
        "core": TEXT_CORE},
    "sky_display": {
        "about": "A painted sky for chosen players at any time, faded in and out: " + ", ".join(MOODS) + ".",
        "trigger": "text_display near the player with the glyph sky_NAME; text_opacity -128..-1 = opacity, interpolated by the client",
        "limits": "Everybody who receives the display sees it: hide it from others with a plugin, or keep it in the arena. Fog and light do not change; add sky_moods or arena_light with a boss bar.",
        "core": TEXT_CORE},
    "minimap": {
        "about": "A round or square minimap from a .schem of your map, with markers, compass, coordinates, day and night, and a full-screen world map. Made by hud_map.py.",
        "trigger": "one line of glyphs in the action bar or a boss bar; the way the player looks is the distance the line is moved (hud_map.shift)",
        "limits": "The picture is as old as the pack. The client scrolls it by itself; its turning is one tick behind the player.",
        "options": {"spec": "see `hud_map.py example`"},
        "core": TEXT_CORE},
    "waypoints": {
        "about": "Marker of constant size that is seen through walls and waits at the screen edge, light beam, arrows on the ground along a route. Made by hud_map.py.",
        "trigger": "text_display near the player with the glyphs way_ID, beam_ID, route_ID; way_quest and others take the target from colour and opacity",
        "limits": "Drawn in the world: F1 does not hide them. Names are part of the pack.",
        "options": {"spec": "see `hud_map.py example`"},
        "core": TEXT_CORE},
    "item_effects": {
        "about": "Pixels of an item or armour texture that glow, shimmer, flow, burn or dissolve.",
        "trigger": "alpha 245..253 in the texture (stamp_item) and the item's tint (custom_model_data colour or dyed_color)",
        "limits": "Inventory icons are cached: they only move if the texture is animated (stamp_item(animated=True)). Item textures and worn armour, not mobs.",
        "core": [f"core/{n}.{s}" for n in ("rendertype_item_entity_translucent_cull", "entity") for s in ("vsh", "fsh")]},
    "wardrobe": {
        "about": "Clothes, hair, eyes, skin tone and hats for real players, worn in the armour slots over the own skin, and a turning figure for menus. Made by wardrobe_kit.py.",
        "trigger": "dyed_color of the worn item holds six choices of 4 bits; the figure in a dialog or title reads the same colour",
        "limits": "Uses the armour slots: the clothes replace the look of armour, not its protection (see the guide). Boxes that may widen downwards (sleeves, long skirts, brims); no free shapes.",
        "options": {"spec": "see `wardrobe_kit.py example`"},
        "core": TEXT_CORE + ["core/entity.vsh", "core/entity.fsh"]},
    "glow_colors": {
        "about": "Glowing outlines that are a moving rainbow, electric blue or ember.",
        "trigger": "team colour black, dark_blue or dark_gray, or glow_color_override 0, 170, 5592405 on a display",
        "limits": "The vanilla outline is needed: the entity must glow.",
        "core": ["core/rendertype_outline.vsh", "core/rendertype_outline.fsh"]},
    "sky_moods": {
        "about": "Painted skies with matching fog: " + ", ".join(MOODS) + ".",
        "trigger": "dimension type or biome attribute visual/fog_end_distance = 1152 + 16 * number with fog_start_distance 0, or a boss bar with the CREATE_WORLD_FOG flag (plugin, fog only)",
        "limits": "Attributes load at server start; /fillbiome changes them later. With the boss bar flag the game draws no sky at all, so combine it with sky_display. It has one mood per pack (option boss_mood) and pauses in rain.",
        "options": {"boss_mood": "name, default blood_moon"},
        "core": ["core/sky.vsh", "core/sky.fsh", "core/position_tex.vsh", "core/position_tex.fsh", "include/fog.glsl"]},
    "arena_light": {
        "about": "The light of the whole world slides to a colour and back.",
        "trigger": "boss bar with the DARKEN_SCREEN flag (plugin), per player; 1 second in, 4 seconds out",
        "limits": "One colour per pack (option color).",
        "options": {"color": "#RRGGBB, default #FF5A4A"},
        "core": ["core/lightmap.fsh"]},
    "clean_sidebar": {
        "about": "Removes the dark boxes behind the scoreboard sidebar.",
        "trigger": "always on", "limits": "Assumes the default text background options.",
        "core": ["core/gui.vsh", "core/gui.fsh"]},
    "hide_hud": {
        "about": "Hides vanilla HUD pieces: " + ", ".join(HIDE) + ".",
        "trigger": "always on; bossbar_COLOR hides only bars of that colour, so a hidden bar can carry a glyph",
        "limits": "For every player with the pack, not per player.",
        "options": {"pieces": ["hearts", "food"]},
        "core": []},
}
# Screen effects of 26.3 and later (/posteffect): the picture of the world itself changes, below the HUD, and no title is used.
# Per effect: what it does, strength, tint, seconds to come in and to go, the drawn overlay it brings along, and the way 1.21.11 gets the same mood.
SCREENS = {
    "low_health": ("colours fade except red, the picture jumps with a heartbeat, thorns at the edge", 0.9, "#A3242E", 1.2, "low_health", {"overlay": "low_health", "strength": 0.8}),
    "cold": ("frost feathers bend the picture behind them, blue light, breath in the air", 0.85, "#9FD0EE", 2.0, "freeze", {"overlay": "freeze", "strength": 0.8}),
    "arena": ("everything beyond the fight sinks into the colour of the boss, hard light near, embers", 1.0, "#D8402E", 1.5, None, {"overlay": "vignette", "strength": 0.8, "tint": "#5A0A10"}),
    "dream": ("far things melt into milk, lamps bloom, everything breathes: memories, visions, sleep", 1.0, "#F2CDE4", 1.8, None, {"overlay": "vignette", "strength": 0.6, "tint": "#F2CDE4"}),
    "drunk": ("the picture leans and swims, a second one drifts away from it", 1.0, "#FFFFFF", 1.5, None, {"effect": "minecraft:nausea"}),
    "cutscene": ("bars slide in, the picture between them moves together, titles stay free", 0.5, "#08070B", 0.8, None, {"overlay": "cinematic", "strength": 0.5}),
}
FEATURES["screen_effects"] = {
    "about": "26.3 and later: the server changes the whole picture of one player: " + ", ".join(SCREENS) + ". In 1.21.11 the same names use the painted overlays.",
    "trigger": "/posteffect add PLAYER mck:NAME and /posteffect remove, or the functions of `screens` (NAME/on, NAME/off), which also let it fade out",
    "limits": "The HUD lies above it. Mojang may still redesign the command. The effect stays until it is taken away. At most two or three at once.",
    "options": {"effects": {"cold": {"strength": "0..1", "tint": "#RRGGBB", "seconds": "to come in"}}}, "core": []}
TEXT_FEATURES = {k for k, v in FEATURES.items() if set(TEXT_CORE) <= set(v["core"])}


# ---------------------------------------------------------------- small helpers

def _rgb(value) -> tuple[int, int, int]:
    if isinstance(value, str):
        m = re.fullmatch(r"#?([0-9a-fA-F]{6})", value)
        if not m:
            raise KitError(f"not a colour: {value!r} (use #RRGGBB)")
        value = int(m[1], 16)
    if isinstance(value, int):
        return value >> 16 & 255, value >> 8 & 255, value & 255
    r, g, b = value
    return int(r), int(g), int(b)


def _hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(rgb)


def _argb(rgb, alpha=255) -> int:
    v = alpha << 24 | rgb[0] << 16 | rgb[1] << 8 | rgb[2]
    return v - (1 << 32) if v >= 1 << 31 else v                      # the game reads a signed number


def write_png(width: int, height: int, rgba: bytes) -> bytes:
    """RGBA bytes to PNG. Keeps the colour of nearly transparent pixels, which markers need."""
    rows = b"".join(b"\0" + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", _squeezed(rows)) + chunk(b"IEND", b""))


@functools.lru_cache(maxsize=48)
def _squeezed(rows: bytes) -> bytes:
    """The same drawing is packed for many sets when all combinations are tried, and that is the slowest step of a build."""
    return zlib.compress(rows, 9)


def read_png(source) -> tuple[int, int, bytearray]:
    """(width, height, RGBA) of a path, PNG bytes or such a triple. Files written by this kit need no library, others need Pillow."""
    if isinstance(source, tuple):
        return source[0], source[1], bytearray(source[2])
    raw = source if isinstance(source, (bytes, bytearray)) else Path(source).read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise KitError(f"not a PNG: {source if not isinstance(source, (bytes, bytearray)) else 'data'}")
    w, h, depth, kind, _, _, lace = struct.unpack(">IIBBBBB", raw[16:29])
    if (depth, kind, lace) == (8, 6, 0):
        at, data = 8, b""
        while at < len(raw):
            size, name = struct.unpack(">I4s", raw[at:at + 8])
            data += raw[at + 8:at + 8 + size] if name == b"IDAT" else b""
            at += size + 12
        rows, out, stride = zlib.decompress(data), bytearray(), w * 4 + 1
        if not any(rows[y * stride] for y in range(h)):
            for y in range(h):
                out += rows[y * stride + 1:(y + 1) * stride]
            return w, h, out
    try:
        import io
        from PIL import Image
    except ImportError:
        raise KitError("reading this PNG needs Pillow (pip install pillow)") from None
    with Image.open(io.BytesIO(raw)) as im:
        im = im.convert("RGBA")
        return im.width, im.height, bytearray(im.tobytes())


def stamp(art, kind="image", slot=0, style=0, offset=(0, 0), size=None, ext=()) -> tuple[int, int, bytes]:
    """Add the marker rows to a picture. art: path, PNG bytes or (width, height, rgba). Returns (width, height, PNG)."""
    w, h, px = read_png(art)
    dw, dh = size or (w, h // 2 if kind in ("bar", "dial") else h)
    if not (0 < dw < 4096 and 0 < dh < 4096) or any(not -128 <= v <= 127 for v in offset):
        raise KitError(f"size {dw}x{dh} must stay below 4096 and offset {tuple(offset)} within -128..127; add a slot for bigger offsets")
    full = max(w, 8)
    if full > 256 or h + 2 > 256:
        raise KitError(f"art is {w}x{h}; one glyph holds at most 256 x 254 pixels. Draw it smaller and set size, or cut it")
    if full != w:                                                    # markers need 4 pixels from each side
        if kind != "image" or size:
            raise KitError("art must be at least 8 pixels wide")
        wide = bytearray()
        for y in range(h):
            wide += px[y * w * 4:(y + 1) * w * 4] + bytes((full - w) * 4)
        px, dw = wide, dw + full - w
    marks = [(77, 67, 75), (KINDS[kind], slot, style), (offset[0] + 128, offset[1] + 128, 0),
             (dw & 255, dh & 255, dw >> 8 << 4 | dh >> 8), *ext]
    if len(marks) * 2 > full:
        raise KitError(f"this {kind} needs art of at least {len(marks) * 2} pixels in width for its marker pixels")
    row = bytearray(full * 4)
    for i, m in enumerate(marks):
        for x in (i, full - 1 - i):
            row[x * 4:x * 4 + 4] = bytes((*m, 5))
    return full, h + 2, write_png(full, h + 2, bytes(row) + bytes(px) + bytes(row))


def stamp_item(texture, effect: str, out=None, where=None, animated=False) -> bytes:
    """Mark pixels of an item or armour texture. where(x, y, (r, g, b, a)) picks pixels, default every solid one.

    animated=True doubles the picture into two equal frames and, with out, writes OUT.mcmeta. Only then do
    inventory icons move: the game redraws an icon each frame only when its texture is animated."""
    if effect not in ITEM_ALPHA:
        raise KitError(f"unknown item effect {effect!r}; choose from {', '.join(ITEM_ALPHA)}")
    w, h, px = read_png(texture)
    for i in range(w * h):
        r, g, b, a = px[i * 4:i * 4 + 4]
        if a > 127 and (where is None or where(i % w, i // w, (r, g, b, a))):
            px[i * 4 + 3] = ITEM_ALPHA[effect]
        elif 245 <= a <= 253:
            continue                                                 # stamped before with another effect
    png = write_png(w, h * 2, bytes(px) * 2) if animated else write_png(w, h, bytes(px))
    if out:
        Path(out).write_bytes(png)
        if animated:
            Path(f"{out}.mcmeta").write_text('{"animation": {"frametime": 20, "width": %d, "height": %d}}\n' % (w, h))
    return png


def _births(w, h, px, box) -> bytearray:
    """When a pixel of a drawing without times appears: its way along the shape from the border of the sheet piece, 0..255."""
    x0, y0, bw, bh = box
    on = {(x, y) for y in range(y0, y0 + bh) for x in range(x0, x0 + bw) if px[(y * w + x) * 4 + 3] > 127}
    way, front, step = {}, [p for p in on if p[0] in (x0, x0 + bw - 1) or p[1] in (y0, y0 + bh - 1)] or sorted(on)[:1], 0
    while on:
        for p in front:
            way[p] = step
        on -= set(front)
        front = sorted({(x + dx, y + dy) for x, y in front for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & on) or (sorted(on)[:1] if on else [])
        step += 1
    most = max(way.values(), default=0) or 1
    out = bytearray(w * h)
    for (x, y), v in way.items():
        out[y * w + x] = v * 255 // most
    return out


@functools.lru_cache(maxsize=64)
def _own_sheet(name: str) -> tuple[int, int, bytes]:
    return load_sheet(name, {})


def load_sheet(name: str, spec=None) -> tuple[int, int, bytes]:
    """The picture of a drawn effect, encoded for the shader. name: frost, petals ... (see SHEET_OF). spec, from JSON:
    {"sheet": "mine.png", "pieces": {"sign": {"box": [x, y, w, h]}}, "tint": "#RRGGBB", "times": "mine-birth.png"}.
    A sheet has at most 256 x 252 pixels. Grey pixels take the tint, coloured ones (at most 16) stay. Pieces you leave out come from the kit's
    own sheet only if you leave out "sheet" as well."""
    if spec is None:                                                   # the kit's own drawing does not change while a program runs
        return _own_sheet(name)
    folder = DATA / "sheets"
    base = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    if "built" in spec:
        return spec["built"]
    odd = set(spec) - {"sheet", "pieces", "tint", "times"}
    if odd:
        raise KitError(f"sheet for {name}: unknown {', '.join(sorted(odd))}; it knows sheet, pieces, tint and times")
    w, h, px = read_png(spec.get("sheet") or folder / f"{name}.png")
    if w > 256 or h > 252:
        raise KitError(f"sheet for {name} is {w}x{h}; at most 256 x 252 pixels, one pixel is one GUI pixel or 1/16 block")
    pieces = spec.get("pieces") or base["pieces"]
    wanted = SHEET_PIECES.get(name)
    missing = [p for p in wanted or [] if p not in pieces]
    if missing or not 1 <= len(pieces) <= 16:
        raise KitError(f"sheet for {name}: missing pieces {', '.join(missing)}; it needs {', '.join(wanted)}" if missing else f"sheet for {name}: 1 to 16 pieces")
    order = wanted or list(pieces)
    for piece in order:
        x, y, bw, bh = pieces[piece]["box"]
        if not (0 <= x and 0 <= y and 0 < bw and 0 < bh and x + bw <= w and y + bh <= h) or bw > 255 and x:
            raise KitError(f"sheet for {name}: box of {piece} {pieces[piece]['box']} does not fit into {w}x{h}")
    times = read_png(spec["times"]) if spec.get("times") else read_png(folder / f"{name}-birth.png") if not spec.get("sheet") else None
    if times and times[:2] != (w, h):
        raise KitError(f"times for {name} must have the size of the sheet, {w}x{h}")
    if times:
        birth, group = bytes(times[2][0::4]), bytes(times[2][1::4])
    else:
        born, group = bytearray(w * h), bytes((x // 23 * 3 + y // 19 * 5) % 8 for y in range(h) for x in range(w))
        for piece in pieces.values():
            for i, v in enumerate(_births(w, h, px, piece["box"])):
                born[i] = born[i] or v
        birth = bytes(born)
    out, colours = bytearray(256 * 254 * 4), {}
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[(y * w + x) * 4:(y * w + x) * 4 + 4]
            if a < 128:
                continue
            code = (r + 25) // 51 if r == g == b else 16 + colours.setdefault((r, g, b), len(colours))
            i = ((y + 1) * 256 + x) * 4
            out[i:i + 4] = bytes((min(code, 255), birth[y * w + x], group[y * w + x] & 7, 255))
    if len(colours) > 16:
        raise KitError(f"sheet for {name} has {len(colours)} colours beside the greys; at most 16. Reduce the palette, a drawing needs few colours")

    def meta(x, rgb):
        out[x * 4:x * 4 + 4] = bytes((*(int(v) & 255 for v in rgb), 255))
    for colour, i in colours.items():
        meta(i, colour)
    corners = list(SLOTS)
    for k, piece in enumerate(order):
        p = pieces[piece]
        x, y, bw, bh = p["box"]
        slot, offset = p.get("slot", "top_left"), p.get("offset", (0, 0))
        if slot not in SLOTS or slot == "corner":
            raise KitError(f"sheet for {name}: {piece} has the unknown slot {slot!r}")
        meta(16 + k * 4, (x, y, bw)), meta(17 + k * 4, (bh, corners.index(slot), round(float(p.get("delay", 0)) * 255)))
        meta(18 + k * 4, (offset[0] + 128, offset[1] + 128, 0)), meta(19 + k * 4, (bw >> 8, 0, 0))
    meta(80, _rgb(spec.get("tint") or base["tint"])), meta(81, (len(order), 0, 0))
    return 256, 254, bytes(out)


def _bar_art(w, h, color) -> tuple[int, int, bytes]:
    """Default bar: ink frame with cut corners, light from above."""
    c, ink, out = _rgb(color), (0x1E, 0x1A, 0x24), bytearray()
    for full in (0, 1):
        for y in range(h):
            for x in range(w):
                rim = x in (0, w - 1) or y in (0, h - 1)
                if (x in (0, w - 1)) and (y in (0, h - 1)):
                    out += bytes(4)
                elif rim:
                    out += bytes((*ink, 255))
                elif not full:
                    out += bytes((*(int(v * (0.16 if y == 1 else 0.24)) + 12 for v in c), 225))
                else:
                    k = 1.28 if y == 1 else 0.74 if y == h - 2 else 1.0
                    out += bytes((*(min(255, int(v * k + (18 if y == 1 else 0))) for v in c), 255))
    return w, h * 2, bytes(out)


def _dial_art(w, h, color) -> tuple[int, int, bytes]:
    c, out = _rgb(color), bytearray()
    for full in (0, 1):
        for y in range(h):
            for x in range(w):
                dx, dy = x + 0.5 - w / 2, y + 0.5 - h / 2
                d = (dx * dx + dy * dy) ** 0.5 / (w / 2)
                px = 2 / w
                if d > 1.0:
                    out += bytes(4)
                elif d > 1 - px or 0.56 - px < d < 0.56:
                    out += bytes((0x1E, 0x1A, 0x24, 255))
                elif d < 0.56 - px:
                    out += bytes((0x1E, 0x1A, 0x24, 110))
                elif not full:
                    out += bytes((*(int(v * 0.22) + 14 for v in c), 225))
                else:
                    k = 1.0 - 0.35 * dy / (h / 2)
                    out += bytes((*(max(0, min(255, int(v * k))) for v in c), 255))
    return w, h * 2, bytes(out)


# ---------------------------------------------------------------- compose

def _normalise(features, empty=False) -> dict:
    if isinstance(features, str):
        features = [f for f in re.split(r"[,\s]+", features) if f]
    chosen = {f: {} for f in features} if not isinstance(features, dict) else {k: dict(v or {}) for k, v in features.items()}
    for name, options in chosen.items():
        if name not in FEATURES:
            raise KitError(f"unknown feature {name!r}; choose from {', '.join(FEATURES)}")
        bad = set(options) - set(FEATURES[name].get("options", {}))
        if bad:
            raise KitError(f"{name} has no option {', '.join(sorted(bad))}; it knows {', '.join(FEATURES[name].get('options', {})) or 'none'}")
    if not chosen and not empty:
        raise KitError("choose at least one feature")
    return {k: chosen[k] for k in FEATURES if k in chosen}            # fixed order, so output never depends on the request


def _palette(extra) -> dict[str, str]:
    palette = {**PALETTE, **{k: _hex(_rgb(v)) for k, v in (extra or {}).items()}}
    if len(palette) > 64:
        raise KitError("at most 64 tints")
    seen = {}
    for name, value in palette.items():
        key = tuple(v >> 4 for v in _rgb(value))
        if key in seen:
            raise KitError(f"tints {seen[key]!r} and {name!r} ({value}) share their first hex digits, the shader could not tell them apart. "
                           f"Change {value} by 16 in one channel, or give the new colour the name {seen[key]!r} to replace it")
        seen[key] = name
    return palette


def _slots(extra) -> dict[str, tuple]:
    slots = {**SLOTS, **{k: tuple(float(x) for x in v) for k, v in (extra or {}).items()}}
    if len(slots) > 16:
        raise KitError(f"{len(slots)} slots; at most 16, that is {16 - len(SLOTS)} of your own")
    for name, s in slots.items():
        if len(s) != 4 or not (0 <= s[0] <= 1 and 0 <= s[1] <= 1):
            raise KitError(f"slot {name!r} must be [screen x 0..1, screen y 0..1, pixels x, pixels y]")
    return slots


def slot_number(slots, name) -> int:
    """Number of a slot in triggers and marker pixels; others count in the order of the pack."""
    return FIXED_SLOTS[name] if name in FIXED_SLOTS else [s for s in slots if s not in FIXED_SLOTS].index(name)


def _f(v) -> str:
    return repr(round(float(v), 5))


def _palette_glsl(palette, slots, features) -> str:
    colors = [_rgb(v) for v in palette.values()]
    table = {slot_number(slots, n): s for n, s in slots.items()}
    places = [table.get(i, (0, 0, 0, 0)) for i in range(max(table) + 1)]
    sources = " || ".join(f"low.b == {v}" for v in SOURCES.values())
    return f"""#version 330
// Generated by core_shader_kit.py: tints, slots and the test for trigger colours.
const int MCK_PALETTE_SIZE = {len(colors)};
const vec3 MCK_PALETTE[MCK_PALETTE_SIZE] = vec3[](
    {(','+chr(10)+'    ').join('vec3(%s)' % ', '.join(_f(c / 255) for c in v) for v in colors)});
const int MCK_PALETTE_KEY[MCK_PALETTE_SIZE] = int[]({', '.join(str((r >> 4) << 8 | (g >> 4) << 4 | b >> 4) for r, g, b in colors)});
const int MCK_PALETTE_RAW[MCK_PALETTE_SIZE] = int[]({', '.join(str(r << 16 | g << 8 | b) for r, g, b in colors)});
const int MCK_SLOT_COUNT = {len(places)};
const vec4 MCK_SLOTS[MCK_SLOT_COUNT] = vec4[](
    {(','+chr(10)+'    ').join('vec4(%s)' % ', '.join(_f(c) for c in s) for s in places)});

// Palette index of a trigger colour, -1 for every other colour. The plain palette colours are not triggers.
int mck_find_trigger(vec3 color) {{
    ivec3 c = ivec3(round(color * 255.0));
    ivec3 low = c & 15;
    bool effect = {'low.b == %d && low.r <= %d' % (EFFECT_DIGIT, max(EFFECTS.values())) if 'text_effects' in features else 'false'};
    bool hud = {'low.g < MCK_SLOT_COUNT && low.r <= %d && (%s)' % (max(EFFECTS.values()), sources) if 'hud_anchor' in features else 'false'};
    if (!effect && !hud) return -1;
    int key = (c.r >> 4) << 8 | (c.g >> 4) << 4 | c.b >> 4;
    int raw = c.r << 16 | c.g << 8 | c.b;
    for (int i = 0; i < MCK_PALETTE_SIZE; i++) if (MCK_PALETTE_KEY[i] == key) return MCK_PALETTE_RAW[i] == raw ? -1 : i;
    return -1;
}}
"""


def _module(module) -> dict:
    """A user module: {"name", "files": {path: text or bytes}, "sky": "seasons_repaint", "sky_import": "seasons:x.glsl",
    "overlays": {"dust": {"import": "myns:dust.glsl", "function": "myns_dust"}}}. Includes are translated for newer versions. Files under core/ are
    not, because the programs of the game have changed: "mc": {"26.3": "folder"} names a folder of the module whose assets/ are used there."""
    if isinstance(module, (str, Path)):
        root = Path(module)
        spec = json.loads((root / "module.json").read_text(encoding="utf-8"))
        read = lambda top: {f.relative_to(top).as_posix(): f.read_bytes() for f in sorted((top / "assets").rglob("*")) if f.is_file()}
        spec["files"] = read(root)
        if "mc" in spec:
            spec["mc"] = {v: read(root / folder) for v, folder in spec["mc"].items()}
        return spec
    return module


def versions(mc) -> list[str]:
    """The versions a pack is for, oldest first: "26.3", "1.21.11,26.3", a list, or "all"."""
    wanted = list(VERSIONS) if mc == "all" else re.split(r"[,\s]+", mc.strip()) if isinstance(mc, str) else list(mc)
    wanted = [SAME.get(v, v) for v in wanted]
    unknown = [v for v in wanted if v not in VERSIONS]
    if unknown or not wanted:
        raise KitError(f"no shaders for {', '.join(unknown) or 'nothing'}; this kit has {', '.join(VERSIONS)}. Core shaders fit exactly one version")
    return [v for v in VERSIONS if v in wanted]


def compose(features, mc="1.21.11", palette=None, modules=(), imported=(), files=None) -> tuple[dict[str, bytes], dict]:
    """The whole pack part in memory: ({path: bytes}, manifest). build() writes it. mc: a version, or several, see versions()."""
    chosen = versions(mc)
    modules, copied = [_module(m) for m in modules], files or {}
    features = _normalise(features, empty=bool(modules or files))
    own = {}                                                          # slots that the drawn features bring along
    if features.get("minimap", {}).get("spec") is not None:
        import hud_map
        own["map_text"] = hud_map.map_slot(features["minimap"]["spec"])
    if features.get("wardrobe", {}).get("spec") is not None:
        own.update(wardrobe=[0.5, 0, -148, 53], wardrobe_board=[0.5, 0, 0, 53])      # a dialog hangs its buttons from the title
    if own:
        anchor = features.get("hud_anchor", {})
        features = _normalise({**features, "hud_anchor": {**anchor, "slots": {**own, **anchor.get("slots", {})}}})
    colors, slots = _palette(palette), _slots(features.get("hud_anchor", {}).get("slots"))
    slot_names, files, core = list(slots), {}, set()

    def put(path, data):
        data = data.encode() if isinstance(data, str) else bytes(data)
        if path in files and files[path] != data:
            raise KitError(f"two parts want different versions of {path}")
        files[path] = data

    def glsl(name):
        put(INCLUDE + name, (DATA / "include" / name).read_text(encoding="utf-8"))

    for name in features:
        core.update(FEATURES[name]["core"])
    skies = [m for m in modules if m.get("sky")]
    if skies:
        core.update(("core/sky.vsh", "core/sky.fsh"))
    for path in sorted(core):
        source = DATA / ("include/fog_with_moods.glsl" if path == "include/fog.glsl" else path)
        put(CORE + path, source.read_text(encoding="utf-8"))
    added = [(n, o) for m in modules for n, o in m.get("overlays", {}).items()]
    for n, o in added:
        if n in OVERLAYS or not {"import", "function"} <= set(o):
            raise KitError(f"module overlay {n!r} needs an unused name, an import and a function")
    if added and "overlays" not in features:
        raise KitError("a module adds overlays, so the feature overlays must be on")
    text = [f for f in features if f in TEXT_FEATURES]
    hide = features.get("hide_hud", {}).get("pieces", [])
    if "hide_hud" in features and not hide:
        raise KitError("hide_hud needs pieces: " + ", ".join(HIDE))
    for piece in hide:
        if piece not in HIDE:
            raise KitError(f"cannot hide {piece!r}; choose from {', '.join(HIDE)}")
        for sprite in HIDE[piece]:
            put(f"assets/minecraft/textures/gui/sprites/{sprite}.png", write_png(1, 1, bytes(4)))
    if "xp_level" in hide and not text:
        for path in TEXT_CORE:
            put(CORE + path, (DATA / path).read_text(encoding="utf-8"))
        text = ["xp_level"]
    stamps = [f for f in ("images", "gauges", "overlays", "world_fx", "sky_display", "minimap", "waypoints", "wardrobe") if f in features]
    if core - {"core/lightmap.fsh", "core/gui.vsh", "core/gui.fsh"} or text:
        glsl("base.glsl")

    if text:
        glsl("text_vertex.glsl"), glsl("text_fragment.glsl")
        put(INCLUDE + "palette.glsl", _palette_glsl(colors, slots, features))
        vertex, fragment, kinds = [], [], {}
        if stamps:
            vertex.append(("stamps_vertex", "mck_stamps_vertex();"))
            fragment.append("stamps_fragment")
        if {"overlays", "world_fx"} & set(features):
            fragment.append("sheets_fragment")
        guides = {"minimap", "waypoints"} & set(features)
        if guides:
            vertex.append(("map_common_vertex", ""))
            fragment.append("map_common_fragment")
            kinds[1] = "mck_image_color()"
        if "minimap" in features:
            fragment.append("map_fragment")
            kinds.update({7: "mck_map_color()", 8: "mck_pin_color()", 9: "mck_sheet_color()", 10: "mck_coords_color()"})
        if "waypoints" in features:
            fragment.append("waypoint_fragment")
            kinds.update({11: "mck_waypoint_color()", 12: "mck_beam_color()"})
        if guides:
            both = [n for n, f in (("mck_place.x > 0 ? mck_pin_color()", "minimap"), ("mck_guide_color()", "waypoints")) if f in features]
            kinds[13] = " : ".join(both) if len(both) == 2 else both[0] + (" : vec4(0.0)" if "?" in both[0] else "")
        if "sky_display" in features:
            vertex.append(("sky_display_vertex", "if (mck_kind == 6) mck_sky_display_vertex();"))
        if "hud_anchor" in features:
            vertex.append(("hud_anchor_vertex", "if (mck_kind == 0) mck_hud_anchor_vertex();"))
        if "text_effects" in features:
            vertex.append(("text_effects_vertex", "if (mck_kind == 0) mck_text_effects_vertex();"))
            fragment.append("text_effects_fragment")
        if "images" in features:
            kinds[1] = "mck_image_color()"
        if "gauges" in features:
            kinds[2], kinds[3] = "mck_gauge_color(false)", "mck_gauge_color(true)"
            fragment.append("gauges_fragment")
        if "overlays" in features:
            kinds[4] = "mck_overlay_color()"
            fragment.append("overlays_fragment")
            if added:                                                 # vec4 f(vec2 pixel, vec2 screen, vec4 color): pixel in GUI pixels, color as sent
                put(INCLUDE + "module_overlays.glsl", "#version 330\n// Generated by core_shader_kit.py: overlays of modules.\n"
                    + "".join(f"#moj_import <{i}>\n" for i in dict.fromkeys(o["import"] for _, o in added)) + "vec4 mck_module_overlay() {\n"
                    + "    vec2 size = max(mck_size, vec2(1.0)), pixel = floor(mck_local * size) + 0.5;\n"
                    + "".join(f"    if (mck_fx.w == {MODULE_OVERLAY + i}) return {o['function']}(pixel, size, mck_raw);\n" for i, (_, o) in enumerate(added)) + "    return vec4(0.0);\n}\n")
                fragment.append("module_overlays")
                kinds[4] = f"mck_fx.w >= {MODULE_OVERLAY} ? mck_module_overlay() : mck_overlay_color()"
        if "world_fx" in features:
            kinds[5] = "mck_world_fx_color()"
            fragment.append("world_fx_fragment")
        if "sky_display" in features:
            kinds[6] = "mck_sky_display_color()"
            fragment.append("sky_display_fragment")
        if "minimap" in features:
            vertex.append(("map_vertex", "MAP if (mck_gui && (mck_kind >= 7 && mck_kind <= 9 || mck_kind == 13)) mck_map_vertex();\n    if (mck_gui && mck_kind == 10) mck_coords_vertex();"))
        if "waypoints" in features:
            vertex.append(("waypoint_vertex", "MAP if (!mck_gui && mck_kind >= 11 && mck_kind <= 13) mck_waypoint_vertex();"))
        if "wardrobe" in features:
            vertex.append(("doll_vertex", "if (mck_kind == 14) mck_doll_vertex();"))
            fragment.append("doll_fragment")
            glsl("wardrobe.glsl")
            kinds[1], kinds[14] = "mck_image_color()", "mck_doll_color()"
        for name in [v[0] for v in vertex] + fragment:
            if name != "module_overlays":
                glsl(name + ".glsl")
        level = """    // The number above the experience bar and its black outline.
    if (mck_gui && mck_pos.y > mck_screen.y - 38.0 && mck_pos.y < mck_screen.y - 25.0 && abs(mck_pos.x - mck_screen.x / 2.0) < 40.0
        && (ivec3(round(Color.rgb * 255.0)) == ivec3(0) || ivec3(round(Color.rgb * 255.0)) == ivec3(128, 255, 32))) mck_pos.x = -9999.0;
""" if "xp_level" in hide else ""
        put(INCLUDE + "text_features_vertex.glsl", "#version 330\n// Generated by core_shader_kit.py.\n"
            + "".join(f"#moj_import <{NS}:{n}.glsl>\n" for n, _ in vertex)
            + "\nvoid mck_text_features_vertex() {\n" + level + "".join(
                f"#ifndef MCK_INTENSITY\n    {call[4:]}\n#endif\n" if call.startswith("MAP ") else f"    {call}\n" for _, call in vertex if call) + "}\n")
        plain = "mck_text_effects_color()" if "text_effects" in features else "mck_glyph(mck_uv) * mck_color"
        put(INCLUDE + "text_features_fragment.glsl", "#version 330\n// Generated by core_shader_kit.py.\n"
            + "".join(f"#moj_import <{NS}:{n}.glsl>\n" for n in fragment)
            + f"\nvec4 mck_text_color() {{ return {plain}; }}\n\nvec4 mck_kind_color() {{\n"
            + "".join(f"    if (mck_fx.z == {k}) return {v};\n" for k, v in kinds.items()) + "    return vec4(0.0);\n}\n")

    if "core/entity.fsh" in core or "item_effects" in features:
        glsl("item_effects.glsl")
        dress = "wardrobe" in features
        if dress:
            glsl("wardrobe.glsl"), glsl("entity_wardrobe_boxes.glsl"), glsl("entity_wardrobe_vertex.glsl"), glsl("entity_wardrobe_fragment.glsl")
        put(INCLUDE + "entity_hooks_vertex.glsl", "#version 330\n// Generated by core_shader_kit.py.\n" + (f"#moj_import <{NS}:entity_wardrobe_vertex.glsl>\n" if dress else "")
            + "void mck_entity_hook() { " + ("mck_entity_vertex(); " if dress else "") + "}\n")
        put(INCLUDE + "entity_hooks_fragment.glsl", "#version 330\n// Generated by core_shader_kit.py.\n" + (f"#moj_import <{NS}:entity_wardrobe_fragment.glsl>\n" if dress else "")
            + "vec4 mck_entity_hook_color() { return " + ("mck_entity_ward()" if dress else "vec4(0.0)") + "; }\n")
    if "glow_colors" in features:
        glsl("glow_colors.glsl")
    if {"sky_moods", "sky_display"} & set(features):
        glsl("moods.glsl"), glsl("mood_colors.glsl")
    boss_mood = features.get("sky_moods", {}).get("boss_mood", "blood_moon")
    if "sky_moods" in features:
        if boss_mood not in MOODS:
            raise KitError(f"unknown mood {boss_mood!r}; choose from {', '.join(MOODS)}")
        put(INCLUDE + "mood_signal.glsl", (DATA / "include/mood_signal.glsl").read_text(encoding="utf-8").replace(
            "#version 330\n", f"#version 330\n#define MCK_BOSS_MOOD {MOODS[boss_mood]}   // {boss_mood}\n", 1))
        for name in ("sky_moods_vertex", "sky_moods_fragment"):
            glsl(name + ".glsl")
    if "core/sky.fsh" in core:
        moods = "sky_moods" in features
        put(INCLUDE + "sky_hooks_vertex.glsl", "#version 330\n// Generated by core_shader_kit.py.\n"
            + (f"#moj_import <{NS}:sky_moods_vertex.glsl>\n" if moods else "")
            + f"vec3 mck_sky_vertex(vec3 at) {{ return {'mck_sky_moods_vertex(at)' if moods else 'at'}; }}\n")
        put(INCLUDE + "sky_hooks_fragment.glsl", "#version 330\n// Generated by core_shader_kit.py.\n"
            + "".join(f"#moj_import <{m['sky_import']}>\n" for m in skies)
            + (f"#moj_import <{NS}:moods.glsl>\n#moj_import <{NS}:sky_moods_fragment.glsl>\n" if moods else "")
            + "vec3 mck_sky_color(vec3 color, vec3 dir) {\n" + "".join(f"    color = {m['sky']}(color, dir);\n" for m in skies)
            + ("    color = mck_sky_moods(color, dir);\n" if moods else "") + "    return color;\n}\n")
    if "arena_light" in features:
        c = _rgb(features["arena_light"].get("color", "#FF5A4A"))
        put(INCLUDE + "arena_light.glsl", "#version 330\n// Generated by core_shader_kit.py.\nconst vec3 MCK_ARENA_COLOR = vec3(%s);\n"
            % ", ".join(_f(v / 255) for v in c))

    # --- modules bring their own files, the kit guards against two versions of one file
    for m in modules:
        for path, data in m.get("files", {}).items():
            if path == "pack.mcmeta":
                continue
            if m.get("sky") and path in (CORE + "core/sky.vsh", CORE + "core/sky.fsh"):
                raise KitError(f"module {m['name']} repaints the sky through a hook and must not also ship {path}")
            put(path, data)

    # --- glyphs
    glyphs: dict[str, dict] = {}
    used: dict[int, str] = {}

    def glyph(gid, kind, png, height, ascent, advance, char=None, **extra):
        if gid in glyphs:
            raise KitError(f"two glyphs are called {gid!r}")
        if char is None:
            char = next(c for c in range(FIRST[kind], 0xF800) if c not in used)
        code = ord(char) if isinstance(char, str) else char
        if code in used:
            raise KitError(f"glyphs {gid!r} and {used[code]!r} both use U+{code:04X}; give one of them another \"char\"")
        used[code] = gid
        texture = f"font/{re.sub(r'[^a-z0-9_/.-]', '_', gid.lower())}.png"
        put(f"assets/{NS}/textures/{texture}", png)
        glyphs[gid] = {"kind": kind, "char": chr(code), "texture": texture, "height": height, "ascent": ascent, "advance": advance, **extra}

    def slot_index(name, owner):
        if name not in slot_names:
            raise KitError(f"{owner}: unknown slot {name!r}; choose from {', '.join(slot_names)} or add it under hud_anchor slots")
        return slot_number(slot_names, name)

    for entry in imported:                                            # finished glyphs of other parts keep their character
        w, h, px = read_png(entry["png"])
        art = (w, h - 2, bytes(px[w * 4:-w * 4]))
        style = entry.get("style", 0)
        w, h, png = stamp(art, entry["kind"], slot_index(entry["slot"], entry["id"]), style, entry["offset"], entry["size"], entry.get("ext", ()))
        glyph(entry["id"], entry["kind"], png, entry["height"], entry["ascent"], entry["advance"], entry["char"],
              **{k: entry[k] for k in ("slot", "offset", "size", "style", "ext", "map") if k in entry})
    blank = (10, 2, bytes(80))
    sheets: dict[tuple, tuple] = {}

    def sheet(effect, feature):
        own = features[feature].get("sheets", {})
        spec = own.get(effect) or own.get({"freeze_break": "freeze", "wipe_out": "wipe"}.get(effect))
        key = (SHEET_OF[effect], json.dumps(spec, sort_keys=True, default=str))
        if key not in sheets:
            sheets[key] = load_sheet(SHEET_OF[effect], spec or None)
        return sheets[key]
    for feature in ("overlays", "world_fx"):
        for effect in features.get(feature, {}).get("sheets", {}):
            if effect not in SHEET_OF or effect not in (OVERLAYS if feature == "overlays" else WORLD):
                raise KitError(f"{feature} sheets: {effect!r} is not a drawn effect; these are: {', '.join(e for e in SHEET_OF if e in (OVERLAYS if feature == 'overlays' else WORLD))}")
    if "overlays" in features:
        for i, name in enumerate(OVERLAYS):
            if name in SHEET_OF:                                      # drawn small, so that the advance stays 11 pixels
                w, h, png = stamp(sheet(name, "overlays"), "overlay", 0, i, (0, 0), (10, 2))
                glyph(name, "overlay", png, 10, 4, 11, OVERLAY_CHARS.get(name, FIRST["overlay"] + i))
                continue
            w, h, png = stamp(blank, "overlay", 0, i, (0, 0), (10, 2))
            glyph(name, "overlay", png, h, 4, w + 1, OVERLAY_CHARS.get(name, FIRST["overlay"] + i))
        for i, (name, _) in enumerate(added):
            w, h, png = stamp(blank, "overlay", 0, MODULE_OVERLAY + i, (0, 0), (10, 2))
            glyph(name, "overlay", png, h, 4, w + 1, FIRST["overlay"] + 24 + i)
    if "world_fx" in features:
        for i, name in enumerate(WORLD):
            art = sheet(name, "world_fx") if name in SHEET_OF else (10, 8, bytes(320))
            w, h, png = stamp(art, "world", 0, i, (0, 0), (10, 8))
            glyph(name, "world", png, 40, 18, 41, FIRST["world"] + i)
    if "sky_display" in features:
        for name, number in MOODS.items():
            w, h, png = stamp((10, 8, bytes(320)), "sky", 0, number)
            glyph(f"sky_{name}", "sky", png, 40, 18, 41, FIRST["sky"] + number - 1)
    for g in features.get("gauges", {}).get("gauges", []):
        kind = g.get("kind", "bar")
        if kind not in ("bar", "dial") or "id" not in g:
            raise KitError(f"a gauge needs an id and the kind bar or dial: {g}")
        size = tuple(g.get("size", (80, 7) if kind == "bar" else (18, 18)))
        art = read_png(g["art"]) if g.get("art") else (_bar_art if kind == "bar" else _dial_art)(*size, g.get("color", "#D9662B"))
        slot, offset = g.get("slot", "top_left"), tuple(g.get("offset", (0, 0)))
        w, h, png = stamp(art, kind, slot_index(slot, g["id"]), 0, offset, size)
        glyph(g["id"], kind, png, h, min(h, h // 2 - 2), w + 1, g.get("char"), slot=slot, offset=offset, size=size)
    for g in features.get("images", {}).get("images", []):
        if "id" not in g or "art" not in g:
            raise KitError(f"an image needs an id and art: {g}")
        slot, offset = g.get("slot", "top_left"), tuple(g.get("offset", (0, 0)))
        art = read_png(g["art"])
        size = tuple(g.get("size") or art[:2])
        w, h, png = stamp(art, "image", slot_index(slot, g["id"]), 0, offset, tuple(g["size"]) if g.get("size") else None)
        glyph(g["id"], "image", png, h, min(h, h // 2 - 2), w + 1, g.get("char"), slot=slot, offset=offset, size=(max(size[0], w) if not g.get("size") else size[0], size[1]))

    for feature in ("minimap", "waypoints"):                          # hud_map.py draws them, the line keeps the size of its text
        spec = features.get(feature, {}).get("spec")
        if spec is None:
            continue
        import hud_map
        for g in hud_map.glyphs(spec)[feature == "waypoints"]:
            w, h, png = stamp(g["art"], g["kind"], slot_index(g["slot"], g["id"]), g["style"], g["offset"], g["size"], g["ext"])
            small = g["kind"] in ("waypoint", "beam")                 # drawn about 10 pixels high, so that a display stays small
            glyph(g["id"], g["kind"], png, 10 if small else h, 4 if small else min(h, h // 2 - 2), int(w * 10 / h + 0.5) + 1 if small else w + 1, g.get("char"),
                  slot=g["slot"], offset=g["offset"], size=g["size"], style=g["style"], ext=g["ext"], **({"map": g["map"]} if g.get("map") else {}))

    if features.get("wardrobe", {}).get("spec") is not None:
        import wardrobe_kit
        extra, more = wardrobe_kit.assets(features["wardrobe"]["spec"])
        for path, data in extra.items():                              # ordinary files: a later merge copies them
            put(path, data)
        copied = {**copied, **extra}
        for g in more:
            w, h, png = stamp(g["art"], g["kind"], slot_index(g["slot"], g["id"]), g.get("style", 0), g["offset"], g["size"])
            small = g["kind"] == "doll"
            tall = 10 if small else g.get("height", h)
            glyph(g["id"], g["kind"], png, tall, 4 if small else g.get("ascent", min(h, h // 2 - 2)), int(w * tall / h + 0.5) + 1, g.get("char"),
                  slot=g["slot"], offset=g["offset"], size=g["size"], style=g.get("style", 0))

    if text:
        space = {chr(MINUS + i): -v for i, v in enumerate(SPACES)} | {chr(PLUS + i): v for i, v in enumerate(SPACES)}
        if "minimap" in features:
            space.update(SHIFT)
        providers = [{"type": "space", "advances": space}]
        providers += [{"type": "bitmap", "file": f"{NS}:{g['texture']}", "height": g["height"], "ascent": g["ascent"], "chars": [g["char"]]}
                      for g in glyphs.values()]
        providers.append({"type": "reference", "id": "minecraft:default"})
        put(f"assets/{NS}/lang/en_us.json", json.dumps({PLAIN_KEY: "%1$s"}) + "\n")   # every language falls back to en_us
        put(f"assets/{NS}/font/hud.json", json.dumps({"providers": providers}, indent=1) + "\n")

    if "screen_effects" in features:
        screen_options(features["screen_effects"])                     # a wrong name is an error in every version
    if chosen != ["1.21.11"]:
        files = _for_versions(files, chosen, features, modules, {"features": features, "palette": colors, "slots": slots, "glyphs": glyphs, "files": []})
    for path, data in copied.items():
        put(path, data)
    manifest = {"tool": "core_shader_kit", "minecraft": chosen[0] if len(chosen) == 1 else chosen, "font": FONT, "features": {}, "palette": colors,
                "slots": {k: list(v) for k, v in slots.items()}, "modules": [m["name"] for m in modules], "glyphs": glyphs}
    for name, options in features.items():
        manifest["features"][name] = {k: {e: "in this pack" for e in v} if k == "sheets" else v for k, v in options.items() if k not in ("gauges", "images", "spec")}
    manifest["files"] = sorted([*files, MANIFEST])
    if copied:
        manifest["copied"] = sorted(copied)
    put(MANIFEST, json.dumps(manifest, indent=1, default=list) + "\n")
    return files, json.loads(files[MANIFEST])


def screen_options(options: dict) -> dict[str, dict]:
    """{name: {"strength", "tint", "seconds"}} of the chosen screen effects, with the defaults filled in. Without a choice: all of them."""
    out = {}
    for name, own in (options.get("effects") or {n: {} for n in SCREENS}).items():
        own = own or {}
        if name not in SCREENS or set(own) - {"strength", "tint", "seconds"}:
            raise KitError(f"screen effect {name!r}: choose from {', '.join(SCREENS)}, each with strength, tint and seconds")
        _, strength, tint, seconds, _, _ = SCREENS[name]
        out[name] = {"strength": float(own.get("strength", strength)), "tint": _hex(_rgb(own.get("tint", tint))), "seconds": float(own.get("seconds", seconds))}
        if not 0 < out[name]["strength"] <= 1 or not 0 <= out[name]["seconds"] <= 60:
            raise KitError(f"screen effect {name}: strength lies above 0 and up to 1, seconds between 0 and 60")
    return out


def screen_files(manifest: dict, files: dict[str, bytes]) -> dict:
    """What the feature screen_effects of a pack needs from 26.3 on: post effects NAME and NAME_out (the same on its way out), shaders and drawings.
    Empty when the pack does not ask for them. files: the pack, because an own drawing of an overlay is used here too."""
    if "screen_effects" not in manifest["features"]:
        return {}
    folder, out = DATA / "26" / "post", {}
    chosen = screen_options(manifest["features"]["screen_effects"] or {})
    if INCLUDE + "palette.glsl" not in files:
        out[INCLUDE + "palette.glsl"] = _palette_glsl(manifest["palette"], manifest["slots"], manifest["features"])
    for name in ("base", "sheets_fragment", "overlays_fragment"):
        out[INCLUDE + name + ".glsl"] = (DATA / "include" / f"{name}.glsl").read_text(encoding="utf-8")
    for f in ("screen.vsh", "clock.fsh", "keep.fsh", *(f"{n}.fsh" for n in chosen)):
        out[f"assets/{NS}/shaders/post/{f}"] = (folder / f).read_text(encoding="utf-8")
    drawn = {n: SCREENS[n][4] for n in chosen if SCREENS[n][4]}
    for f in ("screen_effect.glsl", *(["screen_drawn.glsl"] if drawn else [])):
        out[INCLUDE + f] = (folder / f).read_text(encoding="utf-8")
    for name, overlay in drawn.items():
        glyph = manifest["glyphs"].get(overlay, {}).get("texture")
        out[f"assets/{NS}/textures/effect/{name}.png"] = files.get(f"assets/{NS}/textures/{glyph}") or stamp(load_sheet(SHEET_OF[overlay]), "overlay", 0, list(OVERLAYS).index(overlay), (0, 0), (10, 2))[2]
    for name, o in chosen.items():
        for end, way in (("", 1.0), ("_out", -1.0)):
            effect = [{"name": "Tint", "type": "vec4", "value": [round(c / 255, 4) for c in _rgb(o["tint"])] + [1.0]}, {"name": "Strength", "type": "float", "value": o["strength"]},
                      {"name": "Seconds", "type": "float", "value": o["seconds"] * (1.0 if way > 0 else 0.7)}, {"name": "Way", "type": "float", "value": way}]
            step = lambda shader, inputs, output, **more: {"vertex_shader": f"{NS}:post/screen", "fragment_shader": f"{NS}:post/{shader}", "inputs": inputs, "output": output, **more}
            start, main = {"sampler_name": "Start", "target": f"{NS}:start"}, {"sampler_name": "In", "target": "minecraft:main"}
            sheet = [{"sampler_name": "Sheet", "location": f"{NS}:{name}", "width": 256, "height": 256}] if name in drawn else []
            out[f"assets/{NS}/post_effect/{name}{end}.json"] = json.dumps({
                "targets": {f"{NS}:start": {"width": 1, "height": 1, "persistent": True}, f"{NS}:start_next": {"width": 1, "height": 1}, f"{NS}:picture": {}},
                "passes": [step("clock", [start], f"{NS}:start_next", uniforms={"Effect": effect}), step("keep", [{"sampler_name": "In", "target": f"{NS}:start_next"}], f"{NS}:start"),
                           step(name, [main, {"sampler_name": "Depth", "target": "minecraft:main", "use_depth_buffer": True}, start, *sheet], f"{NS}:picture", uniforms={"Effect": effect}),
                           step("keep", [{"sampler_name": "In", "target": f"{NS}:picture"}], "minecraft:main")]}, indent=1) + "\n"
    return out


KNOWN = "mck_known"                                                   # overlay folder with what only versions with shaders may see


def _for_versions(files: dict[str, bytes], chosen: list[str], features: dict, modules, manifest: dict) -> dict[str, bytes]:
    """A finished 1.21.11 set for other versions. One version: its files stand in the usual place. Several: every version has its shaders in
    an overlay folder of its own, so a game that the pack does not know gets no shaders at all, reads the plain texts and shows its own HUD."""
    import shader_port as port
    source = {p: d for p, d in files.items() if port.is_shader(p)}
    rest = {p: d for p, d in files.items() if p not in source}
    sets = {}
    for v in chosen:
        own, theirs = dict(source), {}
        for m in modules if v != port.OLD else ():
            core = [p for p in m.get("files", {}) if p.startswith(CORE + "core/")]
            if core and v not in m.get("mc", {}):
                raise KitError(f"module {m['name']} brings {core[0].removeprefix(CORE)}, written for 1.21.11; Minecraft {v} has another program there, and a wrong one "
                               f'switches off all resource packs. Put its files for {v} into a folder of the module and name it in module.json: "mc": {{"{v}": "for-{v}"}}. '
                               "An empty folder leaves these files out in that version")
            for p in core:
                own.pop(p, None)
            theirs.update(m.get("mc", {}).get(v, {}))
        if v != port.OLD:
            drawings = {p: d for p, d in rest.items() if p.startswith((f"assets/{NS}/textures/font/", f"assets/{NS}/textures/entity/equipment/"))}
            own = port.port({**own, **drawings, MANIFEST: json.dumps(manifest, default=list).encode()}, v)
            own.pop(MANIFEST)
            own.update({p: d.encode() if isinstance(d, str) else d for p, d in theirs.items()})
        sets[v] = own
    if len(chosen) == 1:
        return {**rest, **sets[chosen[0]]}
    hidden = {f"assets/minecraft/textures/gui/sprites/{sprite}.png" for piece in features.get("hide_hud", {}).get("pieces", []) for sprite in HIDE[piece]}
    out = {f"{KNOWN}/{p}" if p in hidden or p == f"assets/{NS}/lang/en_us.json" else p: d for p, d in rest.items()}
    for v, own in sets.items():
        out.update({f"{port.GAMES[v]['folder']}/{p}": d for p, d in own.items()})
    return out


def pack_mcmeta(chosen: list[str], old: bytes | None = None) -> bytes:
    """pack.mcmeta for these versions. What an older one says besides the formats stays, also overlay folders of others."""
    import shader_port as port
    meta = json.loads(old) if old else {"pack": {"description": "Server effects"}}
    low, high = port.GAMES[chosen[0]]["formats"][0], port.GAMES[chosen[-1]]["formats"][1]
    pack = meta.setdefault("pack", {})
    for key in ("pack_format", "supported_formats"):
        pack.pop(key, None)
    pack.update(min_format=low, max_format=high)
    entries = [e for e in meta.pop("overlays", {}).get("entries", []) if not str(e.get("directory", "")).startswith("mck_")]
    if len(chosen) > 1:
        for v in chosen:
            low, high = port.GAMES[v]["formats"]
            entries += [{"directory": folder, "min_format": low, "max_format": high} for folder in (KNOWN, port.GAMES[v]["folder"])]
    if entries:
        meta["overlays"] = {"entries": entries}
    return (json.dumps(meta, indent=1, ensure_ascii=False) + "\n").encode()


def _join(files: dict[str, bytes], owner: dict[str, str], path: str, data: bytes, part) -> None:
    """Add one file of a pack. Lists that the game itself would add up are added up, anything else must be equal."""
    if files.get(path, data) == data:
        files[path] = data
        owner.setdefault(path, str(part))
        return
    clash = KitError(f"{owner[path]} and {part} contain different versions of {path}; only one can load. Rename one of them")
    if not path.endswith(".json"):
        raise clash
    a, b = json.loads(files[path]), json.loads(data)
    if re.fullmatch(r"assets/[^/]+/lang/[^/]+\.json", path) or re.fullmatch(r"assets/[^/]+/sounds\.json", path):
        for key, value in b.items():
            if a.get(key, value) != value:
                raise KitError(f"{owner[path]} and {part} both define {key!r} in {path}")
        a.update(b)
    elif re.fullmatch(r"assets/[^/]+/font/.+\.json", path) or re.fullmatch(r"assets/[^/]+/atlases/.+\.json", path):
        key = "providers" if "/font/" in path else "sources"
        a[key] = a.get(key, []) + [x for x in b.get(key, []) if x not in a.get(key, [])]
    else:
        raise clash
    files[path] = (json.dumps(a, ensure_ascii=False, indent=1) + "\n").encode()


def merge(parts, extra=None) -> dict:
    """Arguments for build(): everything in these resource packs (folders or zips) as one pack. Shader parts of this kit are
    composed again, all other files are copied. The order does not matter, except for pack.mcmeta and pack.png: first one wins."""
    features, palette, imported, seen = _normalise(extra) if extra else {}, {}, [], {}
    slots = dict(features.get("hud_anchor", {}).get("slots", {}))
    files, owner = {}, {}
    for part in parts:
        content = _pack_files(part)
        if "pack.mcmeta" not in content and MANIFEST not in content:
            raise KitError(f"{part} is not a resource pack (no pack.mcmeta). Name the folder that contains assets/")
        m = json.loads(content[MANIFEST]) if MANIFEST in content else None
        own = set(m["files"]) - set(m.get("copied", [])) if m else set()
        for path, data in sorted(content.items()):
            if path in own:
                continue
            if re.match(r"(?:[^/]+/)?" + CORE, path):
                raise KitError(f"{part} contains {path}, which is not from this kit. Turn it into a module and pass it with --module")
            if path in ("pack.mcmeta", "pack.png") and path in files:
                entries = json.loads(data).get("overlays", {}).get("entries", []) if path == "pack.mcmeta" else []
                if entries:                                          # folders for single versions, for example from pack_port.py
                    meta = json.loads(files[path])
                    there = meta.setdefault("overlays", {}).setdefault("entries", [])
                    there += [e for e in entries if e not in there]
                    files[path] = (json.dumps(meta, indent=1, ensure_ascii=False) + "\n").encode()
                continue
            _join(files, owner, path, data, part)
        if m is None:
            continue
        if m["modules"]:
            raise KitError(f"{part} contains the module {m['modules'][0]}; merge the parts first and pass the module to the final build")
        for name, options in m["features"].items():
            mine = features.setdefault(name, {})
            for key, value in options.items():
                if key == "slots":
                    continue
                if key == "sheets":                                   # take the finished sheet out of the glyph
                    for effect in value:
                        w, h, px = read_png(content[f"assets/{NS}/textures/{m['glyphs'][effect]['texture']}"])
                        built = {"built": (w, h - 2, bytes(px[w * 4:-w * 4]))}
                        if mine.setdefault("sheets", {}).setdefault(effect, built) != built and "sheet" not in mine["sheets"][effect]:
                            raise KitError(f"{name}: two parts have different sheets for {effect}")
                    continue
                if key == "pieces":
                    value = sorted({*mine.get(key, []), *value})
                elif mine.get(key, value) != value:
                    raise KitError(f"{name}: two parts want {key} = {mine[key]!r} and {value!r}")
                mine[key] = value
        for name, value in m["slots"].items():
            if tuple(slots.get(name, SLOTS.get(name, value))) != tuple(value):
                raise KitError(f"two parts define the slot {name!r} differently")
            if name not in SLOTS:
                slots[name] = value
        for name, value in m["palette"].items():
            if palette.get(name, value) != value:
                raise KitError(f"two parts define the tint {name!r} differently")
            palette[name] = value
        for gid, g in m["glyphs"].items():
            if g["kind"] in ("overlay", "world", "sky"):
                continue
            entry = {"id": gid, **g, "png": content[f"assets/{NS}/textures/{g['texture']}"]}
            if seen.get(gid) not in (None, entry):
                raise KitError(f"two parts have a different glyph called {gid!r}")
            if gid not in seen:
                seen[gid] = entry
                imported.append(entry)
    if slots:
        features.setdefault("hud_anchor", {})["slots"] = slots
    for piece in features.get("hide_hud", {}).get("pieces", []):       # another tool hides the same sprite with its own empty picture
        for path in (f"assets/minecraft/textures/gui/sprites/{sprite}.png" for sprite in HIDE.get(piece, ())):
            if path in files and not any(read_png(files[path])[2][3::4]):
                del files[path]
    return {"features": features, "palette": {k: v for k, v in palette.items() if PALETTE.get(k) != v}, "imported": imported, "files": files}


def build(features, out, mc="1.21.11", *, palette=None, modules=(), imported=(), files=None, standalone=False, tools=None) -> dict:
    """Write the chosen features into the resource pack folder `out` and return the manifest.

    features: ["text_effects", ...] or {"hud_anchor": {"slots": {...}}, ...}. palette: extra tints {"brand": "#12AB9F"}.
    modules: your own shader folders with a module.json. Files of an earlier build in `out` are replaced;
    core shader files that somebody else put there are an error, because only one version can load. tools: see add().
    mc: "26.3" builds for that version, "all" one pack for every version; then pack.mcmeta is written too, because it names the folders."""
    files, manifest = compose(features, mc, palette, modules, imported, files)
    out = Path(out)
    old = out / MANIFEST
    was = json.loads(old.read_text(encoding="utf-8")) if old.is_file() else {"files": []}
    before = set(was["files"])
    if was.get("tools") and tools is None:
        raise KitError(f"{out} also holds the part of {', '.join(sorted(was['tools']))}, which this build would remove. Build into a folder of its own, "
                       "then join both: core_shader_kit.py build FINAL --merge A --merge B")
    if tools:
        manifest["tools"] = tools
        files[MANIFEST] = (json.dumps(manifest, indent=1) + "\n").encode()
    for f in sorted((out / CORE).rglob("*")) if (out / CORE).is_dir() else []:
        rel = f.relative_to(out).as_posix()
        if f.is_file() and rel not in before and files.get(rel) != f.read_bytes():
            raise KitError(f"{f} is not from this kit. Two versions of a core shader cannot load together: "
                           "remove it, or turn it into a module (see core-shader-effects.md)")
    for rel in before - set(files):
        (out / rel).unlink(missing_ok=True)
    for rel, data in files.items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_bytes(data)
    chosen, meta = versions(mc), out / "pack.mcmeta"
    if chosen != ["1.21.11"] or meta.is_file() and f'"{KNOWN}"' in meta.read_text(encoding="utf-8"):
        meta.write_bytes(pack_mcmeta(chosen, meta.read_bytes() if meta.is_file() else None))     # the folders of the versions are named there
    elif standalone and not meta.exists():
        v = VERSIONS["1.21.11"]["resource_pack"]
        meta.write_text(json.dumps({"pack": {"description": "Server effects", "min_format": v, "max_format": v}}, indent=1) + "\n")
    return manifest


_SHARED = {"hud_anchor", "hide_hud"}                                  # several tools may want these at once


def add(tool, features, out, *, files=None, standalone=False, mc=None) -> dict:
    """build() for a tool that owns only a part of the pack, such as hud_map and wardrobe_kit: what other tools put into the folder `out`
    stays. The manifest remembers which part belongs to which tool, so the same tool can build again and replace its own.
    mc: None keeps the versions for which the folder was built."""
    import tempfile
    out, features = Path(out), _normalise(features)
    was = json.loads((out / MANIFEST).read_text(encoding="utf-8")) if (out / MANIFEST).is_file() else None
    tools = dict(was.get("tools", {})) if was else {}
    mine, mc = tools.pop(tool, None), mc or (was or {}).get("minecraft", "1.21.11")
    with tempfile.TemporaryDirectory() as tmp:
        parts, order = [], list(was["slots"]) if was else []
        if was:
            twice = sorted((set(was["features"]) - _SHARED) & set(features)) if mine is None else []
            if twice:
                raise KitError(f"{out} already holds {', '.join(twice)} from another build. Use an empty folder, then join both: core_shader_kit.py build FINAL --merge A --merge B")
            mine = mine or {"features": [], "glyphs": [], "slots": [], "pieces": [], "files": []}
            rest = merge([out])
            for name in set(mine["features"]) - _SHARED:
                rest["features"].pop(name, None)
            anchor, hide = rest["features"].get("hud_anchor", {}), rest["features"].get("hide_hud", {})
            anchor["slots"] = {k: v for k, v in anchor.get("slots", {}).items() if k not in mine["slots"]}
            hide["pieces"] = [p for p in hide.get("pieces", []) if p not in mine["pieces"]]
            if not hide["pieces"]:
                rest["features"].pop("hide_hud", None)
            rest["imported"] = [g for g in rest["imported"] if g["id"] not in mine["glyphs"]]
            rest["files"] = {k: v for k, v in rest["files"].items() if k in was.get("copied", []) and k not in mine["files"]}
            if set(rest["features"]) - {"hud_anchor"} or anchor["slots"] or rest["imported"] or rest["files"]:
                build(out=Path(tmp) / "rest", **rest)
                parts.append(Path(tmp) / "rest")
        alone = build(features, Path(tmp) / "own", files=files)
        there = json.loads((parts[0] / MANIFEST).read_text(encoding="utf-8")) if parts else {"features": {}, "slots": {}}
        tools[tool] = {"features": sorted(set(alone["features"]) - set(there["features"]) - _SHARED), "glyphs": sorted(alone["glyphs"]), "slots": sorted(set(alone["slots"]) - set(there["slots"]) - set(SLOTS)),
                       "pieces": sorted(set(alone["features"].get("hide_hud", {}).get("pieces", [])) - set(there["features"].get("hide_hud", {}).get("pieces", []))), "files": sorted(alone.get("copied", []))}
        if not parts:
            return build(features, out, mc, files=files, standalone=standalone, tools=tools)
        joined = merge([*parts, Path(tmp) / "own"])
    slots = joined["features"].get("hud_anchor", {}).get("slots", {})
    if slots:                                                        # triggers in finished data packs count the slots, so nobody's number may change
        joined["features"]["hud_anchor"]["slots"] = dict(sorted(slots.items(), key=lambda s: order.index(s[0]) if s[0] in order else len(order)))
    return build(out=out, mc=mc, standalone=standalone, tools=tools, **joined)


# ---------------------------------------------------------------- triggers

def trigger(tint="white", effect="none", param=0, slot=None, source="actionbar", *, palette=None, slots=None) -> str:
    """The #RRGGBB a server sends. With slot: a HUD line (its parameter is not used)."""
    palette, slots = palette or PALETTE, list(slots or SLOTS)
    for what, value, table in (("tint", tint, palette), ("effect", effect, EFFECTS), ("source", source, SOURCES)) + ((("slot", slot, slots),) if slot else ()):
        if value not in table:
            raise KitError(f"unknown {what} {value!r}; choose from {', '.join(table)}")
    if effect == "gradient" and isinstance(param, str):
        param = list(palette).index(param) if param in palette else 99
    if slot is None and not 0 <= int(param) <= 15:
        raise KitError("the parameter is one hex digit, 0..15" + (" (the second tint must be one of the first 16 palette entries)" if effect == "gradient" else ""))
    r, g, b = _rgb(palette[tint])
    low = (EFFECTS[effect], slot_number(slots, slot), SOURCES[source]) if slot else (EFFECTS[effect], int(param), EFFECT_DIGIT)
    out = _hex((r & 240 | low[0], g & 240 | low[1], b & 240 | low[2]))
    if out == palette[tint]:
        raise KitError(f"{out} is the plain colour {tint!r}, so it cannot also be a trigger; use another tint, slot or source")
    return out


_WIDTHS: dict[str, int] = {}


def text_width(text: str, bold=False, glyphs=None) -> int:
    """Pixels a line takes in the default font, plus this kit's spaces and glyphs."""
    if not _WIDTHS:
        table = json.loads((DATA / "default-font-widths.json").read_text(encoding="utf-8"))["widths"]
        _WIDTHS.update({c: int(w) for w, chars in table.items() for c in chars})
        _WIDTHS.update({chr(MINUS + i): -v for i, v in enumerate(SPACES)} | {chr(PLUS + i): v for i, v in enumerate(SPACES)})
    total = 0
    for c in text:
        if glyphs and c in glyphs:
            total += glyphs[c]
        elif c in _WIDTHS:
            total += _WIDTHS[c] + (1 if bold and ord(c) < MINUS else 0)
        else:
            total += 9 if ord(c) >= 0x2E80 else 5
    return total


def space(pixels: int) -> str:
    """Invisible characters (font mck:hud) that move the next letter by so many pixels, also to the left."""
    if abs(pixels) > 1023:
        raise KitError("a space is at most 1023 pixels")
    return "".join(chr((MINUS if pixels < 0 else PLUS) + i) for i in range(9, -1, -1) if abs(pixels) >> i & 1)


class Kit:
    """Ready text components and commands for a built pack: Kit(manifest) or Kit("folder of the pack")."""

    def __init__(self, manifest):
        if isinstance(manifest, (str, Path)):
            file = Path(manifest) / MANIFEST
            if not file.is_file():
                raise KitError(f"{manifest} was not built by this kit ({MANIFEST} is missing)")
            manifest = json.loads(file.read_text(encoding="utf-8"))
        self.m, self.palette, self.slots, self.glyphs = manifest, manifest["palette"], list(manifest["slots"]), manifest["glyphs"]
        self._advance = {g["char"]: g["advance"] for g in self.glyphs.values()}

    def need(self, feature):
        if feature not in self.m["features"]:
            raise KitError(f"this pack was built without {feature}")

    def trigger(self, tint="white", effect="none", param=0, slot=None, source="actionbar") -> str:
        return trigger(tint, effect, param, slot, source, palette=self.palette, slots=self.slots)

    def _styled(self, text, tint, effect, param, slot, source, font=None) -> dict:
        shade = self.trigger("shadow", effect, param, slot, source)
        return {"text": text, "color": self.trigger(tint, effect, param, slot, source), "shadow_color": _argb(_rgb(shade)), **({"font": font} if font else {})}

    def text(self, text: str, effect="wave", tint="white", param=None, where="chat") -> dict:
        """Text that stays where the game puts it. where="title" or "subtitle" makes moves as big as the letters."""
        self.need("text_effects")
        if effect == "type":                                          # letter by letter, driven by the opacity of a title
            n = max(1, len(text) - 1)
            return {"text": "", "extra": [self._styled(c, tint, effect, round(i * 14 / n), None, None or "actionbar") for i, c in enumerate(text)]}
        if param is None:
            param = {"title": 4, "subtitle": 2}.get(where, 0) if effect in SIZED else 0
        return self._styled(text, tint, effect, param, None, "actionbar")

    def hud(self, text: str, slot="top_left", source="actionbar", tint="white", effect="none", align=None, x=0, bold=False) -> dict:
        """Text at a screen slot. Its total width is zero, so several can stand in one line. align: left, center, right."""
        self.need("hud_anchor")
        side = self.m["slots"][slot][0] if slot in self.slots else 0
        align = align or ("left" if side < 0.34 else "right" if side > 0.66 else "center")
        w = text_width(text, bold, self._advance)
        before = x + {"left": 0, "center": -(w // 2), "right": -w}[align]
        # Only the spaces need the pack's font, so without the pack the text stays readable.
        part = self._styled(text, tint, effect, 0, slot, source)
        parts = [{"text": space(before), "font": FONT}, {**part, "bold": True} if bold else part, {"text": space(-w - before), "font": FONT}]
        return {"text": "", "extra": [q for q in parts if q["text"]]}

    @staticmethod
    def either(skin, plain="") -> dict:
        """One component with two looks: skin for players who have the pack, plain for everybody else. The client decides, so
        the server never has to know. Works in titles, bars, chat, items, dialogs and text displays. Lists become one line."""
        whole = lambda v: {"text": "", "extra": list(v)} if isinstance(v, (list, tuple)) else v if isinstance(v, dict) else {"text": str(v)}
        return {"translate": PLAIN_KEY, "fallback": "%2$s", "with": [whole(skin), whole(plain)]}

    def glyph(self, gid: str, color="#FFFFFF") -> dict:
        """An image, gauge or overlay glyph with zero width."""
        if gid not in self.glyphs:
            raise KitError(f"no glyph {gid!r} in this pack; it has {', '.join(self.glyphs) or 'none'}")
        g = self.glyphs[gid]
        return {"text": g["char"] + space(-g["advance"]), "font": FONT, "color": _hex(_rgb(color)), "shadow_color": 0}

    def gauge(self, gid: str, fill: float, ghost: float | None = None) -> dict:
        """fill and ghost 0..1."""
        v = round(max(0.0, min(1.0, fill)) * 255)
        return self.glyph(gid, (v, max(v, round(max(0.0, min(1.0, ghost if ghost is not None else fill)) * 255)), 0))

    def overlay(self, name: str, strength=1.0, param=0, color=None, tint=None, plain=None) -> dict:
        """color: for fade, iris and the wipes. tint: another colour for the overlays in TINTED_OVERLAYS.
        plain: text for players without the pack, True for a short default. None returns the bare glyph."""
        self.need("overlays")
        if tint is not None:
            if name not in TINTED_OVERLAYS and name in OVERLAYS:
                raise KitError(f"{name} has no tint; these have one: {', '.join(sorted(TINTED_OVERLAYS))}")
            r, g, b = _rgb(tint)
            color = (0, 0, max(1, (r * 31 + 127) // 255 << 11 | (g * 63 + 127) // 255 << 5 | (b * 31 + 127) // 255))     # 0 means: own colour
            color = (round(max(0.0, min(1.0, strength)) * 255), color[2] >> 8, color[2] & 255)
        elif color is None:
            color = (round(max(0.0, min(1.0, strength)) * 255), int(param) & 255, 0)
        glyph = self.glyph(name, color)
        return glyph if plain is None else self.either(glyph, PLAIN_OVERLAY.get(name, "") if plain is True else plain)

    def sequence(self, name: str, strength=0.8, color="#F29BB2", tint=None, hold=40, plain=None, selector="@s") -> list[tuple[int, list[str]]]:
        """[(tick, commands), ...] for the effects that end in another way than they begin: freeze grows, holds and breaks off;
        wipe closes and moves on. Teleport the player in the tick of the last step, the screen is closed then."""
        pair = {"freeze": "freeze_break", "wipe": "wipe_out"}
        if name not in pair:
            raise KitError(f"only {' and '.join(pair)} have a second half")
        first, last = ((self.overlay(n, strength, tint=tint, plain=q) for n, q in ((name, True if plain is None else plain), (pair[name], ""))) if name == "freeze" else
                       (self.overlay(n, color=color, plain="" if plain is None else plain) for n in (name, pair[name])))
        rise, fall = (24, 26) if name == "freeze" else (22, 24)
        say = lambda a, b, c, text: [f"title {selector} times {a} {b} {c}", f"title {selector} subtitle \"\"", f"title {selector} title {snbt(text)}"]
        return [(0, say(rise, hold + 5, 0, first)), (rise + hold, say(0, 1, fall, last))]

    def screen(self, name: str, on=True, mc=None, selector="@s") -> list[str]:
        """Commands that switch a screen effect of the feature screen_effects on or off for a player. mc: the version of the server; from 26.3 on the
        picture itself changes, 1.21.11 gets the painted overlay of the same mood. Off lets it fade; take NAME_out away a second later, or use screens()."""
        self.need("screen_effects")
        version = versions(mc or self.m["minecraft"])[-1]
        if name not in SCREENS or name not in screen_options(self.m["features"]["screen_effects"]):
            raise KitError(f"no screen effect {name!r} in this pack; it has {', '.join(screen_options(self.m['features']['screen_effects']))}")
        if version != "1.21.11":
            if version not in versions(self.m["minecraft"]):
                raise KitError(f"this pack was not built for Minecraft {version}")
            first, last = (f"{NS}:{name}", f"{NS}:{name}_out") if on else (f"{NS}:{name}_out", f"{NS}:{name}")
            return [f"posteffect remove {selector} {last}", f"posteffect add {selector} {first}"]
        old = SCREENS[name][5]
        if "effect" in old:
            return [f"effect give {selector} {old['effect']} infinite 0 true" if on else f"effect clear {selector} {old['effect']}"]
        text = self.overlay(old["overlay"], old["strength"], tint=old.get("tint"), plain=True)
        return [f"title {selector} times {'20 1000000 20' if on else '0 1 20'}", f'title {selector} subtitle ""', f"title {selector} title {snbt(text)}"]

    def minimap(self, yaw=180.0, map_id=None, **more) -> dict:
        """One picture of the minimap or world map as a component for the action bar or a boss bar, see hud_map.component()."""
        self.need("minimap")
        import hud_map
        return hud_map.component(self, map_id, yaw, **more)

    def figure(self, choice=None, view="front") -> dict:
        """The turning figure of the wardrobe for a dialog or title. choice: a look of wardrobe_kit.look()."""
        self.need("wardrobe")
        import wardrobe_kit
        return wardrobe_kit.figure(self, choice or wardrobe_kit.look(), view)

    def world_nbt(self, name: str, color="#F2B134", radius=3.0, flat=True, tag="mck_fx", see_through=False, size=None, plain=True) -> str:
        """Entity data of the text display. flat lies on the ground (the glyph's top points away from the display's yaw).
        size=(width, height) in blocks instead of radius, for wall and lane. plain: what players without the pack see: True for
        a frame of ordinary characters, a component or text of your own, None for the bare glyph (boxes without the pack)."""
        if name not in self.glyphs or self.glyphs[name]["kind"] not in ("world", "sky"):
            raise KitError(f"no world effect {name!r} in this pack")
        g, tone = self.glyphs[name], _hex(_rgb(color))
        text = {"text": space(-1) + g["char"], "font": FONT, "color": tone, "shadow_color": 0}
        turn = "[-0.7071068f,0f,0f,0.7071068f]" if flat else "[0f,0f,0f,1f]"
        w, h = size or (radius * 2, radius * 2)
        move = "[0f,0f,0f]"
        if plain is not None and g["kind"] == "sky":
            text = self.either(text, "" if plain is True else plain)
        elif plain is not None:                                       # both looks are four lines high, so they share one place
            text["text"] = " \n" + text["text"] + "\n \n "
            if plain is True:
                plain = {"text": "\n".join(PLAIN_WORLD.get(name, _RING)), "color": tone, "shadow_color": 0}
            text = self.either(text, plain)
            move = f"[0f,0f,{h / 2:g}f]" if flat else f"[0f,{-h / 2:g}f,0f]"
        return (f"{{Tags:[\"{tag}\"],text:{snbt(text)},background:0,text_opacity:-128b,brightness:{{sky:15,block:15}},see_through:{int(see_through)}b,"
                f"line_width:4000,transformation:{{translation:{move},left_rotation:{turn},right_rotation:[0f,0f,0f,1f],scale:[{w:g}f,{h:g}f,{min(w, h):g}f]}}}}")

    def world(self, name: str, color="#F2B134", radius=3.0, flat=True, at="~ ~0.03 ~", tag="mck_fx", ticks=20, see_through=False, size=None, plain=True) -> list[str]:
        """[summon, play]. Run play two or three ticks later: the client must have drawn the start value once."""
        return [f"summon text_display {at} {self.world_nbt(name, color, radius, flat, tag, see_through, size, plain)}",
                f"data merge entity @n[type=text_display,tag={tag}] {{start_interpolation:0,interpolation_duration:{ticks},text_opacity:-1}}"]

    def commands(self) -> list[tuple[str, str]]:
        """(what, command) for everything in the pack."""
        out = []
        f = self.m["features"]
        if "text_effects" in f:
            for e in list(EFFECTS)[1:]:
                param = "gold" if e == "gradient" else None
                out.append((f"text {e}", "title @s actionbar " + snbt(self.text(e.capitalize() + " text", e, param=param))))
        if "hud_anchor" in f:
            out += [(f"hud {s}", "title @s actionbar " + snbt(self.hud(s, s))) for s in self.slots]
        if "minimap" in f:
            for name in dict.fromkeys(g["map"] for g in self.glyphs.values() if g.get("map")):
                out += [(f"minimap {name}", "title @s actionbar " + snbt(self.minimap(180, name))), (f"world map {name}", "title @s actionbar " + snbt(self.minimap(180, name, world=True)))]
        if "waypoints" in f:
            import hud_map
            out += [(f"waypoint {gid[4:]}", "execute anchored eyes positioned ^ ^ ^ run summon text_display ~ ~ ~ " + hud_map.carrier_nbt(self, gid[4:], "mck_way"))
                    for gid, g in self.glyphs.items() if g["kind"] == "waypoint" and "beam_" + gid[4:] in self.glyphs]
        if "wardrobe" in f and "figure_front_bare" in self.glyphs:
            import wardrobe_kit
            out.append(("wardrobe figure", "title @s title " + snbt(self.figure())))
            out += [(f"wardrobe {part}", f"item replace entity @s armor.{part} with " + wardrobe_kit.item(part, wardrobe_kit.code(part, wardrobe_kit.look()))) for part in wardrobe_kit.PARTS]
        for gid, g in self.glyphs.items():
            if g["kind"] in (*MAP_KINDS, *WAY_KINDS, "doll") or gid in ("map_frame", "wardrobe_stage", "wardrobe_board"):
                continue
            if g["kind"] in ("bar", "dial"):
                out.append((f"{g['kind']} {gid}", "title @s actionbar " + snbt(self.gauge(gid, 0.6, 0.8))))
            elif g["kind"] == "overlay":
                part = self.overlay(gid, color="#F29BB2", plain=True) if gid in COLOR_OVERLAYS else self.overlay(gid, 0.8, 64 if gid == "hurt" else 0, plain=True)
                out += [(f"overlay {gid} times", "title @s times 15 30 20"), (f"overlay {gid}", "title @s title " + snbt(part))]
            elif g["kind"] in ("world", "sky"):
                out += list(zip((f"{g['kind']} {gid}", f"{g['kind']} {gid} play"), self.world(gid, flat=g["kind"] == "world" and gid not in ("wall", "slash", "portal", "shield"))))
            else:
                out.append((f"image {gid}", "title @s actionbar " + snbt(self.glyph(gid))))
        if "screen_effects" in f:
            newest = versions(self.m["minecraft"])[-1]
            out += [(f"screen {n}{'' if on else ' off'}", c) for n in screen_options(f["screen_effects"]) for on in (True, False) for c in self.screen(n, on, newest)] if newest != "1.21.11" or "overlays" in f else []
        if "glow_colors" in f:
            for color, look in GLOW_TEAMS.items():
                out += [(f"glow {look}", f"team add mck_{color}"), (f"glow {look}", f"team modify mck_{color} color {color}"),
                        (f"glow {look}", f"team join mck_{color} @s"), (f"glow {look}", "effect give @s glowing 30 0 true")]
        return out


def snbt(value) -> str:
    """Text components as the game's commands want them. Private characters are written as \\uXXXX."""
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def screens(kit: "Kit", namespace="screen", out=None, mc=None) -> dict[str, str]:
    """A data pack with /function NAMESPACE:NAME/on and /off for every screen effect of a built pack, run as the player. mc: the versions of the server,
    default those of the pack; several give one data pack in which every version finds its own way."""
    chosen = versions(mc or kit.m["minecraft"])
    if len(chosen) > 1:
        return _write_data_pack(layered({v: screens(kit, namespace, None, v) for v in chosen}), out)
    files, new, fmt = {}, chosen[0] != "1.21.11", VERSIONS[chosen[0]]["data_pack"]
    files["pack.mcmeta"] = json.dumps({"pack": {"description": "Screen effects", "min_format": fmt, "max_format": fmt}}, indent=1) + "\n"
    names = list(screen_options(kit.m["features"]["screen_effects"]))
    for name in names:
        base, tag = f"data/{namespace}/function/{name}/", f"{namespace}.{name}_out"
        on, off = kit.screen(name, True, chosen[0]), kit.screen(name, False, chosen[0])
        if new:                                                      # the way out is an effect of its own; when it is over it goes too
            on = [f"tag @s remove {tag}", *on]
            off = [f"execute unless entity @s[tag={tag}] run function {namespace}:{name}/leave"]
            files[base + "leave.mcfunction"] = "\n".join(["# Only for a player who has the effect: without it nothing fades.", f"execute store success score #was {namespace}.screen run posteffect remove @s {NS}:{name}",
                                                          f"execute if score #was {namespace}.screen matches 0 run return 0", f"posteffect add @s {NS}:{name}_out", f"tag @s add {tag}",
                                                          f"schedule function {namespace}:{name}/gone 3s append", ""])
            files[base + "gone.mcfunction"] = f"posteffect remove @a[tag={tag}] {NS}:{name}_out\ntag @a remove {tag}\n"
        files[base + "on.mcfunction"] = "\n".join([f"# As a player: {SCREENS[name][0]}.", *on, ""])
        files[base + "off.mcfunction"] = "\n".join([*off, ""])
    files[f"data/{namespace}/function/off.mcfunction"] = "\n".join(["# As a player: every screen effect ends at once, for example after a death or in a lobby.",
                                                                   *(["posteffect clear @s"] if new else ["title @s clear", "title @s reset", "effect clear @s minecraft:nausea"]), ""])
    if new:
        files[f"data/{namespace}/function/load.mcfunction"] = f"scoreboard objectives add {namespace}.screen dummy\n"
        files["data/minecraft/tags/function/load.json"] = json.dumps({"values": [f"{namespace}:load"]}) + "\n"
    return _write_data_pack(files, out)


def mood_attributes(mood: str, mc="1.21.11") -> dict:
    """Environment attributes for a dimension type or biome. From 26.3 on the shader of sun and moon cannot see the mood, so the attributes put them below the world;
    26.4 covers the lower sky with fog, which would hide the painted horizon."""
    if mood not in MOODS:
        raise KitError(f"unknown mood {mood!r}; choose from {', '.join(MOODS)}")
    out, version = {"minecraft:visual/fog_start_distance": 0.0, "minecraft:visual/fog_end_distance": float(MOOD_BASE + MOOD_STEP * MOODS[mood])}, versions(mc)[0]
    if version != "1.21.11":
        out.update({"minecraft:visual/sun_angle": 180.0, "minecraft:visual/moon_angle": 180.0})
        if version != "26.3":
            out["minecraft:visual/has_sky_occluder"] = False
    return out


HUD_FIELDS = {"gauge": {"max", "steps", "ghost"}, "number": {"slot", "tint", "effect", "align", "x", "before", "after"}, "glyph": {"color"},
              "text": {"slot", "tint", "effect", "align", "x", "bold"}, "overlay": {"max", "from", "to", "strength", "tint", "param", "steps"},
              "alert": {"slot", "tint", "effect", "align", "x", "bold", "max", "above", "below"}}


def live_hud(kit: "Kit", spec: dict, out=None) -> dict[str, bytes]:
    """A data pack that keeps a HUD up to date from scores, without a plugin. The functions come from pack_kit.py, which owns that
    engine; this only turns the glyphs and texts of a built pack into its parts. Needs Pillow. spec, see EXAMPLE_HUD:

      namespace, every (ticks), plain ("O2 {score:my.o2} %", what players without the pack read)
      parts, each with id, source (score:OBJECTIVE, health, food, air, xp), channel (actionbar or bossbar0..3) and one of
        gauge: id      max, steps, ghost (part of the bar shown as recently lost)
        number: places slot, tint, effect, align, before, after    fixed number of digits, blanks in front
        glyph: id  |  text: "..."                                    never change
        overlay: name  from (value where it starts), to (value of full strength), strength, tint
        alert: "..."   above or below: the value at which the text shows"""
    import pack_kit
    bad = set(spec) - {"namespace", "parts", "every", "plain", "folder"}
    if bad or not spec.get("parts"):
        raise KitError(f"a HUD has namespace, parts, every, plain and folder; {'unknown: ' + ', '.join(sorted(bad)) if bad else 'parts is empty'}")
    ns, folder, parts, seen = spec.get("namespace", "hud"), spec.get("folder", "hud"), [], set()
    empty = {"text": ""}
    for part in spec["parts"]:
        sort = next((k for k in HUD_FIELDS if k in part), None)
        pid = str(part.get("id") or (part.get(sort) if sort in ("gauge", "glyph", "overlay") else ""))
        where = f"HUD part {pid or part}"
        if sort is None or not pid or pid in seen:
            raise KitError(f"{where}: needs an id of its own and one of {', '.join(HUD_FIELDS)}")
        odd = set(part) - HUD_FIELDS[sort] - {sort, "id", "source", "channel"}
        if odd:
            raise KitError(f"{where} ({sort}): unknown {', '.join(sorted(odd))}; it knows {', '.join(sorted(HUD_FIELDS[sort]))}")
        seen.add(pid)
        channel, moving = part.get("channel", "actionbar"), sort not in ("glyph", "text")
        line = "actionbar" if channel == "actionbar" else f"bossbar{int(channel[7:]) + 1}" if re.fullmatch(r"bossbar[0-3]", channel) else None
        if line is None:
            raise KitError(f"{where}: channel is actionbar or bossbar0 to bossbar3")
        if moving and not re.fullmatch(r"health|food|air|xp|score:[A-Za-z0-9_.+-]+", part.get("source", "")):
            raise KitError(f"{where}: source is health, food, air, xp or score:OBJECTIVE")
        look = {k: part[k] for k in ("slot", "tint", "effect", "align", "x", "bold") if k in part}
        ready = {"id": re.sub(r"[^a-z0-9_]", "_", pid.lower()), "channel": channel, **({"source": part["source"]} if moving else {})}
        most = part.get("max", {"health": 20, "food": 20, "air": 300, "xp": 1}.get(part.get("source"), 100))
        steps = part.get("steps", most if isinstance(most, int) and 1 < most <= 100 else 100)
        if sort == "gauge":
            ghost = part.get("ghost", 0)
            ready.update(states=[kit.gauge(pid if part[sort] is True else part[sort], i / steps, i / steps + ghost if i else 0) for i in range(steps + 1)], max=most)
        elif sort == "overlay":
            first, full, power = part.get("from", most), part.get("to", 0), part.get("strength", 0.8)
            if first == full:
                raise KitError(f"{where}: from and to must differ")
            at = lambda i: max(0.0, min(1.0, (i / steps * most - first) / (full - first)))
            ready.update(states=[kit.overlay(part[sort], power * at(i), part.get("param", 0), tint=part.get("tint")) if at(i) > 0 else empty for i in range(steps + 1)], max=most)
        elif sort == "alert":
            if ("above" in part) == ("below" in part):
                raise KitError(f"{where}: give either above or below")
            show = (lambda v: v >= part["above"]) if "above" in part else (lambda v: v <= part["below"])
            text = kit.hud(part[sort], source=line, **look)
            ready.update(states=[text if show(i / steps * most) else empty for i in range(steps + 1)], max=most)
        elif sort == "number":
            places, before, after = int(part[sort]), part.get("before", ""), part.get("after", "")
            if not 1 <= places <= 8:
                raise KitError(f"{where}: 1 to 8 places")
            slot, w = look.get("slot", "top_left"), text_width(before) + text_width(after) + 6 * places
            side = kit.m["slots"].get(slot, (0,))[0]
            align = look.get("align") or ("left" if side < 0.34 else "right" if side > 0.66 else "center")
            lead = part.get("x", 0) + {"left": 0, "center": -(w // 2), "right": -w}[align]
            style = kit._styled("", look.get("tint", "white"), look.get("effect", "none"), 0, slot, line, FONT)
            style.pop("text")
            ready.update(digits=[[space(6), *"0123456789"]] * places, style=style, before=space(lead) + before, after=after + space(-w - lead))
        elif sort == "glyph":
            ready["component"] = kit.glyph(part[sort], part.get("color", "#FFFFFF"))
        else:
            ready["component"] = kit.hud(part[sort], source=line, **look)
        parts.append(ready)
    show, draw, plain = [], [], []
    for i, bit in enumerate(re.split(r"\{([^}]*)\}", spec.get("plain", ""))):
        if i % 2 == 0:
            plain += [{"text": bit}] if bit else []
        elif bit.startswith("score:"):
            plain.append({"score": {"name": "@s", "objective": bit[6:]}})
        elif bit in ("health", "food", "air"):                        # numbers of the player become a score, because text can only read whole scores
            path = {"health": "Health", "food": "foodLevel", "air": "Air"}[bit]
            show.append(f"scoreboard objectives add {ns}.{bit} dummy")
            draw.append(f"execute store result score @s {ns}.{bit} run data get entity @s {path}")
            plain.append({"score": {"name": "@s", "objective": f"{ns}.{bit}"}})
        else:
            raise KitError(f"plain: {{{bit}}} is unknown; use {{score:OBJECTIVE}}, {{health}}, {{food}} or {{air}}")
    channels = sorted({q["channel"] for q in parts})
    other = {"text": "", "extra": plain} if plain else empty
    texts = {c: other if c == ("actionbar" if "actionbar" in channels else channels[0]) else empty for c in channels}
    try:
        engine = pack_kit.Kit(ns, f"HUD {ns}")
        engine.hud(parts, every=spec.get("every", 5), folder=folder, on_show=show, on_draw=draw, plain=texts, skin_key=PLAIN_KEY)
        engine.finish()
    except pack_kit.KitError as e:
        raise KitError(str(e)) from None
    files = {k: v if isinstance(v, bytes) else str(v).encode() for k, v in engine.dat.items()}
    if out is not None:
        for rel, data in files.items():
            (Path(out) / rel).parent.mkdir(parents=True, exist_ok=True)
            (Path(out) / rel).write_bytes(data)
    return files


# Each look also works without the pack: fog, sky, light and stars are ordinary attributes and nothing moves with the time.
MOOD_LOOK = {  # fog, sky, light colour, light strength, stars, sun angle, moon angle (0 overhead, 180 below the world)
    "blood_moon": ("#4d0a0f", "#2a0508", "#ff9a88", 0.55, 0.4, 180, 40), "void": ("#0f051c", "#080312", "#b9a0ff", 0.5, 0.9, 180, 180),
    "storm": ("#4d5761", "#5c6670", "#aab6c8", 0.6, 0.0, 180, 180), "ember": ("#9e3812", "#6b2410", "#ffb48a", 0.7, 0.0, 180, 180),
    "aurora": ("#0a1c2e", "#071426", "#9ad8ff", 0.45, 0.8, 180, 180), "golden_hour": ("#f5ad70", "#c9a7b4", "#ffd9b0", 0.9, 0.0, 70, 180),
}
# From 26.1 on the light itself has colours: lamps and torches, the darkness that no light reaches, night vision.
# The number ambient_light of a dimension type does nothing on the screen any more, without a colour every unlit corner is black.
MOOD_LIGHT = {"blood_moon": ("#ff8a5c", "#1e0c12", "#c08a88"), "void": ("#d0a8ff", "#150d24", "#9a8ac0"), "storm": ("#ffe0ac", "#12161c", "#9aa2ac"), "ember": ("#ff9c50", "#20120a", "#c09a80"),
              "aurora": ("#a0ecff", "#0a1722", "#88a8b8"), "golden_hour": ("#ffd68c", "#1e1810", "#b8a890")}


def layered(by_version: dict[str, dict], since=None) -> dict:
    """One data pack out of the same pack made for several versions: the oldest is the base, each newer one lies in an overlay folder that holds only what differs.
    since: {version: lowest data format that may read its folder}, where that is older than the version itself."""
    names = [v for v in VERSIONS if v in by_version]
    base = dict(by_version[names[0]])
    last = {"1.21.11": 94, "26.3": 128, "26.4.1": 129}
    meta = json.loads(base["pack.mcmeta"])
    entries = [e for e in meta.get("overlays", {}).get("entries", []) if not e["directory"].startswith("mck_")]
    for v in names[1:]:
        folder = "mck_" + ("26_3" if v == "26.3" else "26_4")
        differs = {p: d for p, d in by_version[v].items() if p != "pack.mcmeta" and base.get(p) != d}
        entry = {"directory": folder, "min_format": (since or {}).get(v, VERSIONS[v]["data_pack"]), "max_format": last[v]}
        if differs and entries and entries[-1]["directory"].startswith("mck_") and {p: base.get(f"{entries[-1]['directory']}/{p}") for p in differs} == differs and len(differs) == sum(
                p.startswith(entries[-1]["directory"] + "/") for p in base):
            entries[-1]["max_format"] = last[v]                       # nothing new in this version: it reads the folder of the one before
        elif differs:
            base.update({f"{folder}/{p}": d for p, d in differs.items()})
            entries.append(entry)
    meta["pack"].update(min_format=VERSIONS[names[0]]["data_pack"], max_format=last[names[-1]])
    if entries:
        meta["overlays"] = {"entries": entries}
    base["pack.mcmeta"] = json.dumps(meta, indent=1) + "\n"
    return base


def dimension(name: str, mood="void", out=None, floor="minecraft:smooth_stone", spawn=(0.5, 65, 0.5), changes=None, mc="1.21.11") -> dict[str, str]:
    """A complete small dimension as a data pack: dimension, its type, its biome and functions to enter and build a floor.
    name: namespace:path. changes: attributes to set or replace, for example {"minecraft:visual/fog_color": "#203040"}.
    mc: from 26.3 on the lamps, the darkness and night vision of the dimension get the colour of the mood too. Several versions: one data pack for all."""
    ns, _, path = name.partition(":")
    if not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", name):
        raise KitError(f"dimension name {name!r} must look like mynamespace:nebula, lower case")
    chosen = versions(mc)
    if len(chosen) > 1:
        files = layered({v: dimension(name, mood, None, floor, spawn, changes, v) for v in chosen}, since={"26.3": [101, 0]})
        return _write_data_pack(files, out)
    new = chosen[0] != "1.21.11"
    attributes = {**mood_attributes(mood, mc)}
    fog, sky, light, strength, stars, sun, moon = MOOD_LOOK[mood]
    v = "minecraft:visual/"
    if new:
        torch, dark, sight = MOOD_LIGHT[mood]
        attributes.update({v + "block_light_tint": torch, v + "ambient_light_color": dark, v + "night_vision_color": sight})
        sun, moon = 180, 180
    attributes.update({v + "fog_color": fog, v + "sky_color": sky, v + "sky_light_color": light, v + "sky_light_factor": strength,
                       v + "star_brightness": stars, v + "sun_angle": float(sun), v + "moon_angle": float(moon), v + "cloud_color": "#00000000"})
    attributes.update(changes or {})
    x, y, z = spawn
    bx, by, bz = int(x // 1), int(y // 1) - 1, int(z // 1)
    fmt = VERSIONS[chosen[0]]["data_pack"]
    here = f"execute in {name} run "
    files = {
        "pack.mcmeta": {"pack": {"description": f"Dimension {name}", "min_format": fmt, "max_format": fmt}},
        f"data/{ns}/dimension/{path}.json": {"type": name, "generator": {"type": "minecraft:flat", "settings": {
            "biome": name, "layers": [{"block": "minecraft:air", "height": 1}], "structure_overrides": []}}},
        f"data/{ns}/dimension_type/{path}.json": {
            **({"has_ender_dragon_fight": False, "default_clock": "minecraft:overworld"} if new else {}), "ambient_light": 0.1, "coordinate_scale": 1.0, "has_ceiling": False, "has_skylight": True, "has_fixed_time": True, "height": 256, "logical_height": 256,
            "min_y": 0, "infiniburn": "#minecraft:infiniburn_overworld", "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0, "attributes": attributes},
        f"data/{ns}/worldgen/biome/{path}.json": {
            "has_precipitation": False, "temperature": 0.5, "downfall": 0.0, "effects": {"water_color": "#3f76e4"}, "attributes": {},
            "carvers": [], "spawners": {}, "spawn_costs": {}, "features": []},
        f"data/{ns}/function/{path}/enter.mcfunction": "\n".join([
            "# Takes the player who runs it there. The floor is laid once the place is loaded.", here + f"forceload add {bx - 16} {bz - 16} {bx + 16} {bz + 16}",
            f"tag @s add {ns}.travel", f"function {ns}:{path}/arrive", ""]),
        f"data/{ns}/function/{path}/arrive.mcfunction": "\n".join([
            f"execute in {name} unless loaded {bx - 12} {by} {bz - 12} run return run schedule function {ns}:{path}/arrive 5t replace",
            f"execute in {name} unless loaded {bx + 12} {by} {bz + 12} run return run schedule function {ns}:{path}/arrive 5t replace",
            here + f"fill {bx - 12} {by} {bz - 12} {bx + 12} {by} {bz + 12} {floor} keep", here + f"tp @a[tag={ns}.travel] {x} {y} {z}", f"tag @a remove {ns}.travel", ""]),
    }
    return _write_data_pack({k: d if isinstance(d, str) else json.dumps(d, indent=1) + "\n" for k, d in files.items()}, out)


def _write_data_pack(files: dict[str, str], out=None) -> dict[str, str]:
    if out is not None:
        for rel, data in files.items():
            if rel == "pack.mcmeta" and (Path(out) / rel).exists():
                if '"mck_' not in data:
                    continue
                there, new = json.loads((Path(out) / rel).read_text(encoding="utf-8")), json.loads(data)      # the folders of the versions must be named
                entries = there.setdefault("overlays", {}).setdefault("entries", [])
                entries += [e for e in new["overlays"]["entries"] if e not in entries]
                there["pack"].update(min_format=new["pack"]["min_format"], max_format=new["pack"]["max_format"])
                data = json.dumps(there, indent=1, ensure_ascii=False) + "\n"
            (Path(out) / rel).parent.mkdir(parents=True, exist_ok=True)
            (Path(out) / rel).write_text(data, encoding="utf-8")
    return files


# ---------------------------------------------------------------- check

_IMPORT = re.compile(r"^[ \t]*#moj_import\s+<([a-z0-9_.-]+):([^>]+)>[ \t]*$", re.M)
_DECLARED = re.compile(r"(?:\b(?:vec[234]|ivec[234]|mat[234](?:x[234])?|float|int|bool|void|sampler2D)|#define)\s+(\w+)")
_LISTED = re.compile(r",\s*(\w+)")
_DEFINE = re.compile(r"^(?:vec[234]|ivec[234]|mat[234](?:x[234])?|float|int|bool|void)\s+(\w+)\s*\(", re.M)
_STUBS = {"globals.glsl", "dynamictransforms.glsl", "projection.glsl", "chunksection.glsl", "light.glsl", "fog.glsl"}


def flatten(files: dict[str, bytes], path: str, seen=None) -> str:
    """One shader with its imports inlined, each file once, as the game does it. Vanilla includes come from stubs."""
    top = seen is None
    seen = set() if seen is None else seen
    text = files[path].decode("utf-8")

    def swap(m):
        inner = f"assets/{m[1]}/shaders/include/{m[2]}"
        if inner in seen:
            return ""
        seen.add(inner)
        if inner in files:
            return flatten(files, inner, seen)
        if m[1] == "minecraft" and m[2] in _STUBS:
            return (DATA / "stubs" / m[2]).read_text(encoding="utf-8").replace("#version 330\n", "")
        raise KitError(f"{path} imports <{m[1]}:{m[2]}>, which is not in the pack")
    text = re.sub(r"^#version.*\n", "", text, count=1)
    text = _IMPORT.sub(swap, text)
    return "#version 330\n" + text if top else text


def symbols(source: str) -> tuple[list[str], set[str]]:
    """(functions defined, kit names used) in a flattened shader, comments removed."""
    code = re.sub(r"//.*|/\*.*?\*/", "", source)
    return _DEFINE.findall(code), set(re.findall(r"\b(?:mck_|MCK_)\w+", code))


def _pack_files(pack) -> dict[str, bytes]:
    pack = Path(pack)
    if pack.is_file():
        import zipfile
        with zipfile.ZipFile(pack) as z:
            return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    if not pack.is_dir():
        raise KitError(f"{pack} is not a pack folder or zip")
    return {f.relative_to(pack).as_posix(): f.read_bytes() for f in sorted(pack.rglob("*")) if f.is_file()}


def write_zip(target, files: dict[str, bytes]) -> None:
    """A zip whose bytes depend on the content only."""
    import zipfile
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            z.writestr(zipfile.ZipInfo(name, (2025, 1, 1, 0, 0, 0)), files[name], zipfile.ZIP_DEFLATED)


# Words that GLSL 3.30 or a later version keeps for itself; Mesa accepts some of them as names, other compilers do not.
RESERVED = set("""active asm atomic_uint buffer cast class coherent common dmat2 dmat3 dmat4 double dvec2 dvec3 dvec4 enum extern external filter fixed fvec2 fvec3
fvec4 goto half hvec2 hvec3 hvec4 image1D image2D image3D inline input interface long namespace noinline noise output partition patch precise precision
public readonly resource restrict sample shared short sizeof static subroutine superp template this typedef union unsigned using varying attribute volatile writeonly""".split())


@functools.lru_cache(maxsize=512)
def _expressions(source: str) -> tuple[str, ...]:
    """Expressions of one file that drivers refuse or answer in different ways. Most files are the same in every set, so each is read once."""
    out = []
    number = r"-?\d+\.?\d*(?:e-?\d+)?"
    code = _plain(source)
    for a, b in re.findall(rf"\bsmoothstep\(\s*({number})\s*,\s*({number})\s*,", code):
        if float(a) >= float(b):
            out.append(f"smoothstep({a}, {b}, ...) is undefined, the first edge must be smaller; use 1.0 - smoothstep({b}, {a}, ...)")
    body = re.sub(r"\w+ mck_(?:dir|angle|pow)\([^\n]*", "", code)
    for call, instead in (("normalize", "mck_dir"), ("pow", "mck_pow")):
        if re.search(rf"\b{call}\((?!\s*(?:max|abs)\(|vec3\([^;]*, 1\.0, |normal\b)", body):
            out.append(f"{call}() is undefined for zero or negative input; use {instead}()")
    if re.search(r"\batan\([^()]*(?:\([^()]*\)[^()]*)*,", body):
        out.append("atan(y, x) is undefined at the middle; use mck_angle()")
    for call in ("sqrt", "log", "log2", "inversesqrt", "asin", "acos"):
        if re.search(rf"\b{call}\((?!\s*(?:max|min|clamp|abs|dot)\()", body):
            out.append(f"{call}() needs max(...), clamp(...) or abs(...) around its input")
    for left in re.findall(rf"([\w.\[\]]+)\s*[=!]=\s*vec[234]\((?!0\.0\))|(?:[=!]=)\s*{number}(?<=\d)(?=\D)", body):
        if left:
            out.append(f"{left} is compared exactly with a decimal colour; round to 0..255 first")
    for word in sorted(RESERVED & set(re.findall(r"\b(?:float|int|bool|uint|[iu]?vec[234]|mat[234])\s+(\w+)", code))):
        out.append(f"{word} is a reserved word")
    if re.search(r"\b(?!GL_)\w*__\w*\b", code):
        out.append("names with two underscores belong to the compiler")
    depth = 0
    for part in re.findall(r"[{}]|\b(?:dFdx|dFdy|fwidth)\(", code):
        depth += {"{": 1, "}": -1}.get(part, 0)
        if part[-1] == "(" and depth > 1:
            out.append("a derivative inside a branch is undefined; take it at the top of the function")
    return tuple(out)


def _plain(source: str) -> str:
    """Without comments and without the numbers of the newer language."""
    return re.sub(r"//.*|/\*[\s\S]*?\*/|\blayout\(location = \d+\) ", "", source)


def portability(vertex: str | None, fragment: str | None, own=()) -> list[str]:
    """What the lenient Mesa compiler accepts and other drivers may refuse, or answer in another way.

    vertex, fragment: complete sources of one program. own: {name: source} of single files whose expressions are checked too."""
    out, stages = [], {}
    for stage, source in (("vertex", vertex), ("fragment", fragment)):
        if source is None:
            continue
        if not source.startswith("#version 330"):
            out.append(f"{stage}: the first line must be #version 330")
        code = _plain(source)
        stages[stage] = {(d, n): (q or "", t) for q, d, t, n in re.findall(r"^\s*(flat\s+|noperspective\s+|centroid\s+)?(in|out)\s+(\w+)\s+(\w+)\s*;", code, re.M)}
        for (d, n), (q, t) in stages[stage].items():
            if d == "out" and not re.search(rf"\b{n}(?:\.\w+)?\s*[-+*/]?=[^=]", code):
                out.append(f"{stage}: output {n} is never written")
            if t.startswith(("int", "ivec", "uint", "uvec")) and "flat" not in q and (stage, d) in (("vertex", "out"), ("fragment", "in")):
                out.append(f"{stage}: whole number {n} needs flat")
        if stage == "fragment" and re.search(r"\bgl_Position\b|\bgl_VertexID\b", code):
            out.append("fragment: uses a built-in of the vertex stage")
    if len(stages) == 2:
        sent = {n: v for (d, n), v in stages["vertex"].items() if d == "out"}
        for (d, n), v in stages["fragment"].items():
            if d == "in" and sent.get(n) != v:
                out.append(f"fragment reads {n} as {' '.join(v).strip()}, the vertex stage sends {' '.join(sent[n]).strip() if n in sent else 'nothing'}")
    for name, source in dict(own).items():
        out += [f"{name}: {m}" for m in _expressions(source)]
    return list(dict.fromkeys(out))


def check(pack, compile=False, against=(), mc=None) -> list[str]:
    """Problems in a built pack (folder, zip or {path: bytes}), empty when it is fine.

    against: other packs in the stack; core shader files that both contain are reported.
    compile: also run every program through the compiler of its version: the OpenGL driver for 1.21.11 (needs EGL, for example Mesa), ShaderC for 26.3 and later.
    mc: say whether the pack may be sent to these versions, see versions(). Works for packs from elsewhere too."""
    files = pack if isinstance(pack, dict) else _pack_files(pack)
    problems = []
    if mc:
        import shader_port
        for v in versions(mc):
            problems += shader_port.outdated(files, v)
        if problems:
            return problems
    try:
        meta = json.loads(files.get("pack.mcmeta", b"{}"))
    except ValueError as e:
        return [f"pack.mcmeta is not valid JSON: {e}"]
    folders = {str(e.get("directory")) for e in meta.get("overlays", {}).get("entries", []) if isinstance(e, dict)}
    if MANIFEST not in files and not any(f"{d}/{MANIFEST}" in files for d in folders):
        if mc:                                                       # somebody else's pack: nothing to compare with, but the compiler can judge it
            return [m for v in versions(mc) if compile and v != "1.21.11" for m in shader_port.check(files, v)]
        return [f"no {MANIFEST}: the pack was not built by this kit"]
    views = {"": files}
    if folders or json.loads(files.get(MANIFEST, b"{}")).get("minecraft") != "1.21.11":
        import shader_port
        views = {v: shader_port.view(files, v) for v in VERSIONS} if folders else {json.loads(files[MANIFEST])["minecraft"]: files} if isinstance(json.loads(files[MANIFEST])["minecraft"], str) else {}
        if not views:                                                # built for several, but nothing names their folders
            return ["pack.mcmeta does not name the overlay folders, so no version finds its shaders. Build with --standalone or into the finished folder"]
    for v, seen in views.items():
        manifest = json.loads(seen[MANIFEST]) if MANIFEST in seen else None
        built = versions(manifest["minecraft"]) if manifest else []
        if v and v not in built:                                     # not made for this version: it must not see shaders of another one
            problems += [f"{v}: {m}" for m in (shader_port.outdated(files, v) if any(p.startswith(CORE) for p in seen) else [])]
            continue
        said = f"{v}: " if len(views) > 1 else ""
        if len(built) > 1:                                           # one list for all folders
            problems += [f"missing file {f}" for f in manifest["files"] if f not in files]
            owned = {p.split("/", 1)[1] if p.startswith("mck_") else p for p in manifest["files"]}
        else:
            problems += [f"{said}missing file {f}" for f in manifest["files"] if f not in seen]
            owned = set(manifest["files"])
        problems += [said + m for m in _check_shaders(seen, owned, None if v in ("", "1.21.11") else lambda f, p: shader_port.flatten(f, p, once=True))]
        problems += [said + m for m in _check_pictures(seen, manifest)]
        for other in against:
            theirs = _pack_files(other)
            theirs = shader_port.view(theirs, v) if v else theirs
            problems += [f"{said}{other} also contains {p}; only one can load. Build both parts together with merge" for p in sorted(p for p in seen if p.startswith(CORE) and p.endswith((".vsh", ".fsh"))) if p in theirs]
        if compile and v in ("", "1.21.11"):
            from core_shader_gl import compile_pack
            problems += compile_pack(seen)
        elif compile:
            problems += shader_port.check(files, v)
    return list(dict.fromkeys(problems))


def _check_shaders(files: dict[str, bytes], owned: set[str], flat=None) -> list[str]:
    """Shader files of one version: everything there, nothing twice, nothing that some compilers refuse."""
    problems, flat = [], flat or flatten
    shaders = [p for p in files if p.startswith(CORE) and p.endswith((".vsh", ".fsh"))]
    problems += [f"{p} was not made by the kit; it wins or loses by pack order" for p in files if p.startswith(CORE) and p not in owned]
    for path in shaders:
        try:
            source = flat(files, path)
        except KitError as e:
            problems.append(str(e))
            continue
        defined, used = symbols(source)
        problems += [f"{path}: {n} is defined twice" for n in sorted({d for d in defined if defined.count(d) > 1})]
        code = re.sub(r"//.*|/\*.*?\*/", "", source)
        known = {"MCK_INTENSITY", "MCK_SEE_THROUGH", *_DECLARED.findall(code), *_LISTED.findall(code)}
        problems += [f"{path}: {name} is used but never defined" for name in sorted(used - known)]
    for name in sorted({p[:-4] for p in shaders if p in owned}):
        try:
            both = [flat(files, name + end) if name + end in files else None for end in (".vsh", ".fsh")]
        except KitError:
            continue
        problems += [f"{name}: {m}" for m in portability(*both)]
    return problems + portability(None, None, {p.rsplit("/", 1)[1]: files[p].decode() for p in sorted(owned) if p in files and p.endswith((".vsh", ".fsh", ".glsl"))})


def _check_pictures(files: dict[str, bytes], manifest: dict) -> list[str]:
    """Fonts and stamped glyphs."""
    problems = []
    fonts = [p for p in files if re.fullmatch(r"assets/[^/]+/font/.+\.json", p)]
    for path in fonts:
        chars = {}
        for provider in json.loads(files[path])["providers"]:
            if provider["type"] != "bitmap":
                continue
            ns, _, tex = provider["file"].partition(":")
            if ns != "minecraft" and f"assets/{ns}/textures/{tex}" not in files:
                problems.append(f"{path}: texture {provider['file']} is missing")
            for c in "".join(provider["chars"]):
                if c != "\0" and chars.setdefault(c, tex) != tex:
                    problems.append(f"{path}: U+{ord(c):04X} is used by {chars[c]} and {tex}")
    for gid, g in manifest["glyphs"].items():
        path = f"assets/{NS}/textures/{g['texture']}"
        if path in files:
            w, h, px = read_png(files[path])
            for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
                if bytes(px[(y * w + x) * 4:(y * w + x) * 4 + 4]) != bytes((77, 67, 75, 5)):
                    problems.append(f"{path}: marker pixels are gone. An image optimiser that drops hidden colours does this; leave this folder out")
                    break
    return problems


def all_combinations(names=None):
    names = [n for n in (names or FEATURES)]
    for n in range(1, len(names) + 1):
        yield from itertools.combinations(names, n)


# ---------------------------------------------------------------- command line

EXAMPLE_HUD = {                                                      # fits EXAMPLE
    "namespace": "station", "every": 5, "plain": "Health {health}   Oxygen {score:station.o2} %",
    "parts": [
        {"id": "health", "gauge": "health", "source": "health", "max": 20},
        {"id": "dash", "gauge": "dash", "source": "score:station.dash", "max": 60},
        {"id": "oxygen", "number": 3, "slot": "top_right", "source": "score:station.o2", "tint": "aqua", "before": "O2 ", "after": "%"},
        {"id": "air", "overlay": "vignette", "source": "score:station.o2", "max": 100, "from": 30, "to": 0, "tint": "#101828"},
        {"id": "warn", "alert": "LOW OXYGEN", "slot": "above_hotbar", "source": "score:station.o2", "max": 100, "below": 15, "tint": "red", "effect": "pulse"}]}
EXAMPLE = {                                                          # builds as it is; add "art": "my.png" to use your own pictures
    "features": {
        "text_effects": {}, "overlays": {}, "world_fx": {}, "sky_display": {},
        "hud_anchor": {"slots": {"above_hotbar": [0.5, 1, 0, -50]}},
        "gauges": {"gauges": [{"id": "health", "kind": "bar", "slot": "bottom_left", "offset": [0, 0], "size": [92, 9], "color": "#D94B33"},
                              {"id": "dash", "kind": "dial", "slot": "bottom_right", "offset": [0, 0], "size": [24, 24], "color": "#1FA7A0"}]},
        "hide_hud": {"pieces": ["bossbar_white", "bossbar_yellow"]}},      # white for plugins, yellow for the bars of `hud`
    "palette": {"brand": "#12CB9F"}, "modules": []}

def _describe(name) -> str:
    f = FEATURES[name]
    text = f"{name}\n  {f['about']}\n  Trigger: {f['trigger']}\n  Limits:  {f['limits']}"
    return text + (f"\n  Options: {json.dumps(f['options'])}" if f.get("options") else "")


def _load_config(path) -> dict:
    """{"features": {...}, "palette": {...}, "modules": [...]}; art and module paths are relative to the file."""
    path = Path(path)
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise KitError(f"cannot read {path}: {e}") from None
    if "features" not in config:
        raise KitError(f'{path} needs "features"')
    if isinstance(config["features"], dict):
        for options in config["features"].values():
            for entry in (options or {}).get("images", []) + (options or {}).get("gauges", []):
                if entry.get("art"):
                    entry["art"] = str(path.parent / entry["art"])
            for entry in ((options or {}).get("spec") or {}).get("maps", []):
                entry["map"] = str(path.parent / entry["map"])
            for entry in (options or {}).get("sheets", {}).values():
                for key in ("sheet", "times"):
                    if entry.get(key):
                        entry[key] = str(path.parent / entry[key])
    config["modules"] = [path.parent / m for m in config.get("modules", [])]
    return config


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="features, triggers and limits")
    p.add_argument("feature", nargs="?")
    p.add_argument("--config", action="store_true", help="print an example configuration")
    p.add_argument("--hud", action="store_true", help="print an example for the hud command")
    p = sub.add_parser("build", help="write a pack part")
    p.add_argument("out")
    p.add_argument("--features", help="comma separated names, or all")
    p.add_argument("--config", help="JSON file with features, palette and modules")
    p.add_argument("--merge", action="append", default=[], metavar="PACK", help="resource pack (folder or zip) to include completely; repeat it")
    p.add_argument("--zip", metavar="FILE", help="also write the finished pack as a zip")
    p.add_argument("--module", action="append", default=[], metavar="DIR", help="folder with module.json and assets")
    p.add_argument("--mc", default="1.21.11", help="1.21.11, 26.3, 26.4, several with commas, or all: one pack that fits every version")
    p.add_argument("--standalone", action="store_true", help="also write pack.mcmeta")
    p = sub.add_parser("check", help="verify a built pack (folder or zip)")
    p.add_argument("pack")
    p.add_argument("--compile", action="store_true", help="compile with the local OpenGL driver through EGL, for 26.3 and later with ShaderC")
    p.add_argument("--mc", help="may the pack be sent to this version? Also for packs that this kit did not make")
    p.add_argument("--against", action="append", default=[], metavar="PACK", help="another pack that players load too")
    p = sub.add_parser("trigger", help="the colour to send")
    q = sub.add_parser("text", help="a finished text component")
    q.add_argument("text")
    for x in (p, q):
        x.add_argument("--tint", default="white", help="one of " + ", ".join(PALETTE) + ", or a tint of --pack")
        x.add_argument("--effect", default="none", choices=EFFECTS)
        x.add_argument("--param", default=None)
        x.add_argument("--slot")
        x.add_argument("--source", default="actionbar", choices=SOURCES)
        x.add_argument("--pack", help="built pack, for its own tints and slots")
    p = sub.add_parser("overlay", help="a finished title component for a screen effect")
    p.add_argument("name")
    p.add_argument("--strength", type=float, default=0.8)
    p.add_argument("--param", type=int, default=0, help="hurt: angle, 0 front, 64 right, 128 behind")
    p.add_argument("--color", help="#RRGGBB for fade, iris and the wipes")
    p.add_argument("--tint", help="#RRGGBB for " + ", ".join(sorted(TINTED_OVERLAYS)))
    p.add_argument("--plain", help="text for players without the pack")
    p.add_argument("--pack", help="built pack, needed for overlays of a module")
    p = sub.add_parser("hud", help="a data pack that keeps a HUD up to date from scores, no plugin")
    p.add_argument("pack", help="built resource pack with the gauges and slots")
    p.add_argument("out", help="data pack folder; other files in it stay")
    p.add_argument("--config", required=True, help="JSON, see `list --hud`")
    p = sub.add_parser("dimension", help="a data pack with a dimension, its type and its biome")
    p.add_argument("out")
    p.add_argument("name", help="namespace:path")
    p.add_argument("--mood", default="void", choices=MOODS)
    p.add_argument("--floor", default="minecraft:smooth_stone", help="block of the 25 x 25 floor")
    p.add_argument("--mc", default="1.21.11", help="1.21.11, 26.3, 26.4, or all")
    p = sub.add_parser("screens", help="a data pack with functions that switch the screen effects of a pack on and off")
    p.add_argument("pack", help="built resource pack with the feature screen_effects")
    p.add_argument("out", help="data pack folder; other files in it stay")
    p.add_argument("--namespace", default="screen")
    p.add_argument("--mc", help="versions of the server; default: those of the pack")
    p = sub.add_parser("commands", help="commands for every effect of a built pack")
    p.add_argument("pack")
    p = sub.add_parser("render", help="draw one glyph effect to a PNG without the game (needs EGL)")
    p.add_argument("pack")
    p.add_argument("name")
    p.add_argument("out")
    p.add_argument("--color", default="#CC4000")
    p.add_argument("--opacity", type=int, default=255, help="0..255; for world effects 128 is the start of the clock and 255 the end")
    p.add_argument("--time", type=float, default=100.0, help="seconds")
    a = parser.parse_args(argv)
    try:
        if a.cmd == "list":
            if a.hud:
                print(json.dumps(EXAMPLE_HUD, indent=1))
            elif a.config:
                print(json.dumps(EXAMPLE, indent=2))
            elif a.feature and a.feature not in FEATURES:
                raise KitError(f"unknown feature {a.feature!r}; choose from {', '.join(FEATURES)}")
            else:
                print("\n\n".join(_describe(f) for f in ([a.feature] if a.feature else FEATURES)))
        elif a.cmd == "build":
            config = _load_config(a.config) if a.config else {"features": {}}
            chosen = config["features"] if isinstance(config["features"], dict) else {f: {} for f in config["features"]}
            for f in (x.strip() for x in (a.features or "").split(",") if x.strip()):
                late = {"hide_hud"} | ({"screen_effects"} if versions(a.mc) == ["1.21.11"] else set())
                chosen.update({n: chosen.get(n, {}) for n in FEATURES if n not in late} if f == "all" else {f: chosen.get(f, {})})
            args = {"features": chosen, "palette": config.get("palette")}
            if a.merge:
                if any(Path(m).resolve() == Path(a.out).resolve() for m in a.merge):
                    raise KitError("OUT must be another folder than the parts, so that you can run the same line again")
                merged = merge(a.merge, chosen or None)
                args = {**merged, "palette": {**merged["palette"], **(config.get("palette") or {})}}
            m = build(out=a.out, mc=a.mc, modules=[*config.get("modules", []), *a.module], standalone=a.standalone, **args)
            print(f"{a.out}: {len(m['files'])} files, features {', '.join(m['features'])}")
            if a.zip:
                write_zip(a.zip, _pack_files(a.out))
                print(a.zip)
            for gid, g in m["glyphs"].items():
                print(f"  {g['kind']:8}{gid:16}\\u{ord(g['char']):04X}  advance {g['advance']}")
        elif a.cmd == "check":
            problems = check(a.pack, a.compile, a.against, a.mc)
            print("\n".join(problems) if problems else f"{a.pack}: ok" + (", every shader compiles" if a.compile else ""))
            return 1 if problems else 0
        elif a.cmd in ("trigger", "text"):
            param = int(a.param) if a.param and a.param.isdigit() else a.param
            files_manifest = json.loads(compose(["text_effects", "hud_anchor"])[0][MANIFEST]) if not a.pack else a.pack
            kit = Kit(files_manifest)
            if a.cmd == "trigger":
                print(kit.trigger(a.tint, a.effect, param or 0, a.slot, a.source))
            else:
                print(snbt(kit.hud(a.text, a.slot, a.source, a.tint, a.effect) if a.slot else kit.text(a.text, a.effect, a.tint, param)))
        elif a.cmd == "overlay":
            kit = Kit(a.pack or json.loads(compose(["overlays"])[0][MANIFEST]))
            if a.name in COLOR_OVERLAYS and not a.color:
                raise KitError(f"{a.name} needs --color")
            print(snbt(kit.overlay(a.name, a.strength, a.param, a.color, a.tint, a.plain)))
        elif a.cmd == "hud":
            spec = json.loads(Path(a.config).read_text(encoding="utf-8"))
            files = live_hud(Kit(a.pack), spec, a.out)
            ns, folder = spec.get("namespace", "hud"), spec.get("folder", "hud")
            print(f"{a.out}: {len(files)} files. /reload, then /function {ns}:{folder}/show and /function {ns}:{folder}/hide as a player.")
            print("Your functions or plugin fill: " + (", ".join(sorted({p["source"][6:] for p in spec["parts"] if p.get("source", "").startswith("score:")})) or "nothing"))
        elif a.cmd == "dimension":
            dimension(a.name, a.mood, a.out, a.floor, mc=a.mc)
            ns, _, path = a.name.partition(":")
            print(f"{a.out}: restart the server, then /function {ns}:{path}/enter. The painted sky needs the feature sky_moods in the resource pack.")
        elif a.cmd == "screens":
            kit = Kit(a.pack)
            screens(kit, a.namespace, a.out, a.mc)
            print(f"{a.out}: /reload, then as a player /function {a.namespace}:NAME/on and NAME/off with NAME = {', '.join(screen_options(kit.m['features'].get('screen_effects', {})))}")
        elif a.cmd == "commands":
            for what, command in Kit(a.pack).commands():
                print(f"# {what}\n{command}")
        elif a.cmd == "render":
            from core_shader_gl import render_glyph
            render_glyph(_pack_files(a.pack), a.name, a.out, _rgb(a.color), a.opacity, a.time)
            print(a.out)
    except (KitError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

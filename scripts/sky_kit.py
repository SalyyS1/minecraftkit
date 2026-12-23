#!/usr/bin/env python3
"""A living sky for plain Minecraft Java (1.21.11, 26.3, 26.4): sky, fog, sunrise, clouds, stars, light, particles, music over the whole day.

    sky_kit.py list                                        the finished moods
    sky_kit.py make OUT --moods ember_dusk                 one mood for the overworld
    sky_kit.py make OUT --moods jade_morning,storm_front   several, switched in the game with /function sky:mood/NAME
    sky_kit.py make OUT --config sky.json                  own colours, day length, areas, another dimension
    sky_kit.py make OUT --moods ... --language vi          menu and messages in Vietnamese
    sky_kit.py make OUT --moods ... --mc all               packs that fit 1.21.11, 26.3 and 26.4 (or --mc 26.3 for one version); from
                                                           26.1 on lamps and the dark have a colour of their own too
    sky_kit.py look OUT.png --moods jade_morning,monsoon   picture of the day without the game, one strip per mood
    sky_kit.py look OUT.png --moods ember_dusk --at 17:50  what a player sees at that hour (--face west to turn)
    sky_kit.py check sky.json                              mistakes in a config, in plain words
    sky_kit.py attach DIMENSION_TYPE.json [--config ...]   connect an own dimension type to the sky
    sky_kit.py attributes [WORD]                           every environment attribute: type, range, default, modifiers

OUT receives NAMESPACE-datapack.zip and NAMESPACE-resourcepack.zip (sun and moons). The data pack needs a server restart,
/reload is not enough: the game reads timelines, biomes and dimensions only when the world loads.

Config, every key is optional:
{"namespace": "sky", "dimension": "minecraft:overworld", "create": "void", "moods": ["jade_morning", {"name": "my_mood",
  "like": "ember_dusk", "sky": {"17:30": "#8e4148"}}], "day_minutes": 20, "blend_seconds": 6, "weather": true, "sun": "gold",
 "language": "en", "areas": [{"name": "market", "mood": "moon_festival", "from": [0, 60, 0], "to": [60, 110, 60], "restore": "minecraft:plains"}]}

How a mood is switched while the server runs: timelines cannot change after the start, but they follow the day count. The pack
holds one long timeline in which every mood owns its own days. A switch moves the world clock by whole days, so the hour stays.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sky_moods import MOODS  # noqa: E402

DATA_FORMAT, RESOURCE_FORMAT = [94, 1], [75, 0]
DATE = (2025, 12, 9, 0, 0, 0)
DAY = 24000
SPILL = 4000                     # a mood goes on for this long into the next day; within it the clock is set back unseen
FILL = 32768                     # blocks one /fillbiome may change
QUOTA = 2 * 1024 * 1024          # a client refuses the login when one timeline or biome counts more than this (see weight())

# name: (type, lowest, highest, default, sent to players, blends between areas). Read out of the 1.21.11 game with its own code.
_ATTRIBUTES = """
visual/fog_color rgb - - "#000000" yes yes
visual/fog_start_distance float - - 0 yes yes
visual/fog_end_distance float 0 - 1024 yes yes
visual/sky_fog_end_distance float 0 - 512 yes yes
visual/cloud_fog_end_distance float 0 - 2048 yes yes
visual/water_fog_color rgb - - "#050533" yes yes
visual/water_fog_start_distance float - - -8 yes yes
visual/water_fog_end_distance float 0 - 96 yes yes
visual/sky_color rgb - - "#000000" yes yes
visual/sunrise_sunset_color argb - - "#00000000" yes yes
visual/cloud_color argb - - "#00000000" yes yes
visual/cloud_height float - - 192.33 yes yes
visual/sun_angle angle - - 0 yes yes
visual/moon_angle angle - - 0 yes yes
visual/star_angle angle - - 0 yes yes
visual/moon_phase moon_phase - - "full_moon" yes no
visual/star_brightness float 0 1 0 yes yes
visual/sky_light_color rgb - - "#ffffff" yes yes
visual/sky_light_factor float 0 1 1 yes yes
visual/default_dripstone_particle particle - - {"type":"minecraft:dripping_dripstone_water"} yes no
visual/ambient_particles ambient_particles - - [] yes no
audio/background_music background_music - - {} yes no
audio/music_volume float 0 1 1 yes no
audio/ambient_sounds ambient_sounds - - {} yes no
audio/firefly_bush_sounds boolean - - false yes no
gameplay/sky_light_level float 0 15 15 yes no
gameplay/can_start_raid boolean - - true no no
gameplay/water_evaporates boolean - - false yes no
gameplay/bed_rule bed_rule - - {"can_sleep":"when_dark","can_set_spawn":"always"} no no
gameplay/respawn_anchor_works boolean - - false no no
gameplay/nether_portal_spawns_piglin boolean - - false no no
gameplay/fast_lava boolean - - false yes no
gameplay/increased_fire_burnout boolean - - false no no
gameplay/eyeblossom_open tri_state - - "default" no no
gameplay/turtle_egg_hatch_chance float 0 1 0 no no
gameplay/piglins_zombify boolean - - true yes no
gameplay/snow_golem_melts boolean - - false no no
gameplay/creaking_active boolean - - false yes no
gameplay/surface_slime_spawn_chance float 0 1 0 no no
gameplay/cat_waking_up_gift_chance float 0 1 0 no no
gameplay/bees_stay_in_hive boolean - - false no no
gameplay/monsters_burn boolean - - false no no
gameplay/can_pillager_patrol_spawn boolean - - true no no
gameplay/villager_activity activity - - "minecraft:idle" no no
gameplay/baby_villager_activity activity - - "minecraft:idle" no no
"""
ATTRIBUTES = {}
for _line in _ATTRIBUTES.strip().splitlines():
    _n, _t, _lo, _hi, _rest = _line.split(" ", 4)
    _d, _s, _b = _rest.rsplit(" ", 2)
    ATTRIBUTES["minecraft:" + _n] = {"type": _t, "min": None if _lo == "-" else float(_lo), "max": None if _hi == "-" else float(_hi),
                                     "default": json.loads(_d), "synced": _s == "yes", "blends": _b == "yes"}
MODIFIERS = {"float": "override alpha_blend add subtract multiply minimum maximum", "rgb": "override alpha_blend add subtract multiply blend_to_gray",
             "boolean": "override and nand or nor xor xnor"}
MODIFIERS["angle"], MODIFIERS["argb"] = MODIFIERS["float"], MODIFIERS["rgb"]

V = "minecraft:visual/"
CURVES = {                       # curve of a mood -> attribute, kind, lowest, highest
    "sky": (V + "sky_color", "rgb"), "horizon": (V + "fog_color", "rgb"), "glow": (V + "sunrise_sunset_color", "argb"),
    "clouds": (V + "cloud_color", "argb"), "cloud_height": (V + "cloud_height", "float", -2032, 2032),
    "haze": (V + "fog_end_distance", "float", 8, 4096), "near": (V + "fog_start_distance", "float", -256, 4096),
    "light": (V + "sky_light_color", "rgb"), "bright": (V + "sky_light_factor", "float", 0, 1), "stars": (V + "star_brightness", "float", 0, 1),
}
# From 26.1 on the light itself has colours that no earlier version knows: lamps and torches, and the darkness that no light reaches. These two
# curves go only into packs for those versions. Without them the game keeps its own colours.
LATER = {"lamps": (V + "block_light_tint", "rgb", "00 #ffd88c"), "dark": (V + "ambient_light_color", "rgb", "00 #0a0a0a")}
# Attributes that came after 1.21.11: (type, default, since).
NEWER = {V + "block_light_tint": ("rgb", "#FFD88C", "26.1"), V + "ambient_light_color": ("rgb", "#0A0A0A in the overworld", "26.1"), V + "night_vision_color": ("rgb", "#999999", "26.1"),
         "minecraft:gameplay/natural_mob_spawns": ("spawner list", "none", "26.3"), "minecraft:gameplay/creature_world_gen_spawn_probability": ("float", "0.1", "26.3"),
         "minecraft:gameplay/straw_bed_rule": ("bed_rule", "none", "26.3"), V + "has_sky_occluder": ("boolean", "true in the overworld", "26.4")}
DEFAULTS = {"clouds": "00 #ffffff 80%", "cloud_height": "00 192", "haze": "00 1024", "near": "00 0", "stars": "00 0", "glow": "00 #000000 0%",
            "light": "00 #ffffff", "bright": "04:50 0.24, 06:45 1, 17:15 1, 19:10 0.24"}
BIOME_COLOURS = {"grass": "grass_color", "leaves": "foliage_color", "dry_leaves": "dry_foliage_color", "water": "water_color"}
LANGUAGES = ("en", "vi")
TEXT = {                         # everything players read; names and descriptions of the moods stand in sky_moods.py
    "there": ("{} is already there.", "Đang là {} rồi."),
    "lost": ("Area {} could not be loaded within 30 seconds. Run the command again.", "Khu {} chưa tải xong sau 30 giây. Hãy gõ lại lệnh."),
    "gone": ("The sky has stopped. Take the data pack out of the world folder and restart the server.", "Bầu trời đã tắt. Hãy lấy datapack ra khỏi thư mục world rồi khởi động lại server."),
    "title": ("The sky", "Bầu trời"),
    "ask": ("The sky changes behind mist, then the clock runs to its best hour.", "Trời đổi trong màn sương, rồi thời gian chạy tới giờ đẹp nhất."),
    "ask_hour": ("Which hour shall it be?", "Bạn muốn tới giờ nào?"),
    "runs": ("The clock runs to {}.", "Thời gian chạy tới {}."),
    "keep": ("Keep the hour...", "Giữ nguyên giờ..."),
    "keep_tip": ("Only the sky changes, the hour stays.", "Chỉ đổi trời, giờ vẫn giữ nguyên."),
    "stop": ("Stop the clock", "Dừng thời gian"), "stop_tip": ("The hour stays until you let it run again.", "Giờ đứng yên cho tới khi bạn cho chạy tiếp."),
    "go": ("Let it run", "Cho chạy tiếp"), "go_tip": ("The day goes on.", "Ngày lại trôi như thường."),
    "back": ("Back", "Quay lại"), "pack": ("A living sky: {}", "Bầu trời sống: {}"), "areas": ("areas", "các khu riêng"),
    "dawn": ("Dawn", "Rạng đông"), "morning": ("Morning", "Buổi sáng"), "noon": ("Noon", "Giữa trưa"),
    "dusk": ("Dusk", "Hoàng hôn"), "night": ("Night", "Buổi tối"), "midnight": ("Midnight", "Nửa đêm"),
}
PHASES = ("full_moon", "waning_gibbous", "third_quarter", "waning_crescent", "new_moon", "waxing_crescent", "first_quarter", "waxing_gibbous")
# Which slot of the eight moon pictures a drawn moon takes. Without the resource pack the player sees that phase.
MOON_SLOT = {"plain": "full_moon", "festival": "full_moon", "halo": "waning_gibbous", "torn": "third_quarter", "ripple": "waning_crescent",
             "broken": "new_moon", "ice_crescent": "waxing_crescent", "jade": "first_quarter", "blood": "waxing_gibbous"}
PARTICLES = {"ash", "bubble_pop", "cherry_leaves", "cloud", "crimson_spore", "end_rod", "falling_water", "firefly", "glow", "glow_squid_ink", "mycelium",
             "pale_oak_leaves", "small_flame", "snowflake", "soul_fire_flame", "underwater", "warped_spore", "wax_off", "wax_on", "white_ash"}
HOURS = {"dawn": 5.75, "morning": 8, "noon": 12, "dusk": 17.8, "night": 21, "midnight": 0}
KNOWN = {"namespace", "dimension", "create", "moods", "start", "day_minutes", "blend_seconds", "weather", "sun", "areas", "every_day", "language"}
EXTRA = {"name", "title", "like", "about", "hour", "particles", "weather", "music", "sound", "moon", "water_fog", "dawn", "day", "dusk", "night"}


class SkyError(ValueError):
    """A mistake in the config, said in words that help."""


# ================================================================ reading moods
def hour(text) -> float:
    """"17:30", "5" or 17.5 -> hours."""
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*", str(text))
    if m and int(m[1]) <= 24 and int(m[2] or 0) < 60:
        return (int(m[1]) + int(m[2] or 0) / 60) % 24
    if isinstance(text, (int, float)) and 0 <= text <= 24:
        return float(text) % 24
    raise SkyError(f"{text!r} is not a time of day. Write it like \"17:30\".")


def ticks(h: float) -> int:
    """The game's day starts at six in the morning."""
    return round((h - 6) * 1000) % DAY


def colour(text, alpha=False) -> tuple[int, ...]:
    """"#ffcf8a" or "#ffcf8a 75%" -> (r, g, b) or (r, g, b, a), 0-255."""
    m = re.fullmatch(r"\s*#([0-9a-fA-F]{6})(?:\s+(\d{1,3})\s*%)?\s*", str(text))
    if not m or int(m[2] or 0) > 100:
        raise SkyError(f"{text!r} is not a colour. Write \"#ffcf8a\"" + (", or \"#ffcf8a 75%\" for a see-through one." if alpha else "."))
    if m[2] and not alpha:
        raise SkyError(f"{text!r}: only glow and clouds can be see-through. Leave out the percentage.")
    rgb = tuple(int(m[1][i:i + 2], 16) for i in (0, 2, 4))
    return rgb + (round(int(m[2] or 100) * 2.55),) if alpha else rgb


def entries(value) -> list[tuple[float, str]]:
    """A curve as text, as {hour: value} or as one value for the whole day -> [(hour, value)] in the order of the clock."""
    if isinstance(value, dict):
        out = [(hour(k), v) for k, v in value.items()]
    elif isinstance(value, str) and re.match(r"\s*\d{1,2}(:\d{2})?\s+\S", value):
        out = [(hour(p.split()[0]), p.split(None, 1)[1]) for p in value.split(",")]
    else:
        out = [(0.0, value)]
    if len({h for h, _ in out}) != len(out):
        raise SkyError("the same hour appears twice in one curve")
    return sorted(out, key=lambda e: e[0])


def number(value, name, low, high) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise SkyError(f"{name}: {value!r} is not a number") from None
    if not low <= n <= high:
        raise SkyError(f"{name}: {n:g} is outside {low:g} to {high:g}")
    return n


class Mood:
    """One day. curves: name -> [(tick, value)], sorted; values are tuples (colours) or numbers."""

    def __init__(self, ident: str, spec: dict, language: str = "en"):
        self.id, self.spec, self.language = ident, spec, language
        said = lambda v: str(v.get(language) or v.get("en") or next(iter(v.values()))) if isinstance(v, dict) and v else str(v or "")
        title = said(spec.get("title") or spec.get("name"))
        self.title = title if title and title != ident else ident.replace("_", " ").title()
        self.about = said(spec.get("about")) or self.title
        self.hour = hour(spec.get("hour", "12"))
        self.curves, self.later = {}, {name: sorted((ticks(h), colour(v)) for h, v in entries(spec.get(name, default))) for name, (_, _, default) in LATER.items()}
        for name, (_, kind, *limits) in CURVES.items():
            try:
                raw = entries(spec.get(name, DEFAULTS.get(name)))
                read = (lambda v: colour(v, kind == "argb")) if kind != "float" else (lambda v: (number(v, name, *limits),))
                self.curves[name] = sorted((ticks(h), read(v)) for h, v in raw)
            except SkyError as e:
                raise SkyError(f"mood {ident}, {name}: {e}") from None
        self.moon = spec.get("moon", "plain")
        if self.moon not in MOON_SLOT:
            raise SkyError(f"mood {ident}: no moon {self.moon!r}. There are: {', '.join(MOON_SLOT)}")
        self.steps = {k: sorted((ticks(h), v) for h, v in entries(spec[k])) for k in ("particles", "weather", "sound") if spec.get(k)}
        for _, w in self.steps.get("weather", []):
            if w not in ("clear", "rain", "thunder"):
                raise SkyError(f"mood {ident}: weather is clear, rain or thunder, not {w!r}")
        for _, group in self.steps.get("particles", []):
            for entry in group:
                particle(ident, entry)

    def at(self, name: str, tick: float):
        """The value of a curve at a tick, as the game computes it."""
        return sample(self.curves[name] if name in self.curves else self.later[name], tick, DAY)

    def step(self, name: str, tick: float, default):
        keys = self.steps.get(name)
        if not keys:
            return default
        return ([v for t, v in keys if t <= tick % DAY] or [keys[-1][1]])[-1]


def particle(where, entry) -> dict:
    if not (isinstance(entry, (list, tuple)) and len(entry) == 2):
        raise SkyError(f"mood {where}: a particle is written [\"firefly\", 0.002]")
    kind, chance = entry
    options = dict(kind) if isinstance(kind, dict) else {"type": str(kind)}
    name = str(options.get("type", "")).removeprefix("minecraft:")
    if not isinstance(kind, dict) and name not in PARTICLES:
        raise SkyError(f"mood {where}: {name!r} is not a particle that works in the air by itself. Good ones: {', '.join(sorted(PARTICLES))}")
    chance = number(chance, f"mood {where}, chance of {name}", 0, 1)
    if chance > .03:
        raise SkyError(f"mood {where}: chance {chance:g} for {name} is a snowstorm; 0.001 to 0.01 is the useful range")
    options["type"] = "minecraft:" + name
    return {"particle": options, "probability": chance}


def dried(mood: Mood) -> Mood:
    """The same day without real rain. Colours of wet hours are written brighter than they shall look, because rain greys them;
    where no rain comes (weather switched off, areas) they get what the rain would have done to them."""
    if "weather" not in mood.steps:
        return mood
    import sky_art
    dry = copy.copy(mood)
    dry.steps = {k: v for k, v in mood.steps.items() if k != "weather"}
    dry.curves = {}
    parts = {"sky": "sky", "horizon": "fog", "glow": "glow", "clouds": "clouds", "light": "light", "bright": "bright", "haze": "end", "near": "start"}
    for name, keys in mood.curves.items():
        dry.curves[name] = []
        for t, value in keys:
            if name in parts and mood.step("weather", t, "clear") != "clear":
                wet = getattr(sky_art.State(mood, t), parts[name])
                value = (float(wet),) if len(value) == 1 else tuple(255 * float(v) for v in wet)
            dry.curves[name].append((t, value))
    return dry


def sample(keys, tick, period):
    """Straight line between two keys; behind the last one towards the first of the next round."""
    tick %= period
    for (t0, a), (t1, b) in zip([(keys[-1][0] - period, keys[-1][1]), *keys], [*keys, (keys[0][0] + period, keys[0][1])]):
        if tick <= t1:
            f = 0 if t1 == t0 else (tick - t0) / (t1 - t0)
            return tuple(x + (y - x) * f for x, y in zip(a, b))
    return keys[-1][1]


def palette_curves(spec: dict) -> dict:
    """The short way to an own mood: "dawn", "day", "dusk", "night", each [sky, horizon] or [sky, horizon, glow]."""
    parts = {k: spec[k] for k in ("dawn", "day", "dusk", "night") if k in spec}
    if not parts:
        return {}
    if "day" not in parts or "night" not in parts:
        raise SkyError("a mood from a palette needs at least \"day\" and \"night\", each [sky, horizon]")
    for k, v in parts.items():
        if not isinstance(v, list) or len(v) not in (2, 3):
            raise SkyError(f"\"{k}\" is written [\"#sky\", \"#horizon\"] or [\"#sky\", \"#horizon\", \"#glow\"]")
    at = {"night": ("04", "20:20"), "dawn": ("05:40",), "day": ("08:30", "15:30"), "dusk": ("18",)}
    line = lambda i: ", ".join(f"{h} {v[i]}" for k, v in parts.items() for h in at[k])
    glow = {k: v[2] for k, v in parts.items() if len(v) == 3 and k in ("dawn", "dusk")}
    out = {"sky": line(0), "horizon": line(1)}
    if glow:
        around = {"dawn": ("04:20", "05:40", "07:20"), "dusk": ("16", "18", "19:50")}
        out["glow"] = ", ".join(f"{h} {c} {p}%" for k, c in glow.items() for h, p in zip(around[k], (0, 85, 0)))
    return out


def read_mood(entry, own: dict, language="en") -> Mood:
    if isinstance(entry, str):
        if entry not in MOODS and entry not in own:
            raise SkyError(f"no mood {entry!r}. There are: {', '.join(MOODS)}")
        return Mood(entry, own.get(entry) or MOODS[entry], language)
    if not isinstance(entry, dict) or not re.fullmatch(r"[a-z0-9_]{1,32}", str(entry.get("name", ""))):
        raise SkyError("an own mood needs a \"name\" of small letters, digits and _")
    unknown = set(entry) - set(CURVES) - set(LATER) - set(BIOME_COLOURS) - EXTRA
    if unknown:
        raise SkyError(f"mood {entry['name']}: unknown {', '.join(sorted(unknown))}. Curves are: {', '.join([*CURVES, *LATER])}")
    like = entry.get("like")
    if like and like not in MOODS:
        raise SkyError(f"mood {entry['name']}: \"like\" names {like!r}, there are: {', '.join(MOODS)}")
    base = {k: v for k, v in copy.deepcopy(MOODS[like]).items() if k != "about"} if like else {}
    spec = {**base, **palette_curves(entry), **{k: v for k, v in entry.items() if k not in ("dawn", "day", "dusk", "night")}}
    for need in ("sky", "horizon"):
        if need not in spec:
            raise SkyError(f"mood {entry['name']}: give \"like\" (a finished mood), or \"day\" and \"night\" colours, or the curve \"{need}\"")
    return Mood(entry["name"], spec, language)


# ================================================================ config
class Plan:
    def __init__(self, config: dict):
        unknown = set(config) - KNOWN
        if unknown:
            raise SkyError(f"unknown key {', '.join(sorted(unknown))}. Known: {', '.join(sorted(KNOWN))}")
        self.ns = config.get("namespace", "sky")
        if not re.fullmatch(r"[a-z0-9_]{1,24}", self.ns) or self.ns == "minecraft":
            raise SkyError(f"namespace {self.ns!r}: small letters, digits and _, and not \"minecraft\"")
        self.language = config.get("language", "en")
        if self.language not in LANGUAGES:
            raise SkyError(f"\"language\" is {' or '.join(LANGUAGES)}, not {self.language!r}. For another language write \"title\" and \"about\" into own moods.")
        self.create = config.get("create")
        if self.create not in (None, "void", "flat"):
            raise SkyError("\"create\" is \"void\" (empty dimension) or \"flat\" (a grass plain)")
        self.dim = config.get("dimension", f"{self.ns}:world" if self.create else "minecraft:overworld")
        if not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", self.dim):
            raise SkyError(f"dimension {self.dim!r} is written like minecraft:overworld")
        if self.create and self.dim.startswith("minecraft:"):
            raise SkyError("\"create\" makes a new dimension: give it an own name such as \"lobby:sky\"")
        self.areas = [self._area(a) for a in config.get("areas", [])]
        chosen = config.get("moods", [] if self.areas else ["jade_morning"])
        chosen = chosen.split(",") if isinstance(chosen, str) else chosen
        own = {}
        self.moods = []
        for entry in chosen:
            mood = read_mood(entry.strip() if isinstance(entry, str) else entry, own, self.language)
            own[mood.id] = mood.spec
            self.moods.append(mood if config.get("weather", True) else dried(mood))
        if len({m.id for m in self.moods}) != len(self.moods):
            raise SkyError("two moods have the same name")
        self.by_id = {m.id: m for m in self.moods}
        for a in self.areas:
            a["mood"] = self.by_id.get(a["mood_id"]) or read_mood(a["mood_id"], own, self.language)
            a["hour"] = hour(a["at"]) if a["at"] is not None else a["mood"].hour
        self.start = config.get("start", self.moods[0].id if self.moods else None)
        if self.moods and self.start not in self.by_id:
            raise SkyError(f"\"start\" names {self.start!r}, which is not in \"moods\"")
        self.minutes = number(config.get("day_minutes", 20), "day_minutes", 1, 1440)
        self.blend = number(config.get("blend_seconds", 6), "blend_seconds", 3, 30)
        self.weather = any("weather" in m.steps for m in self.moods)
        self.every_day = bool(config.get("every_day", False))
        self.sun = config.get("sun", "gold")
        self.moon_slot = self._moon_slots()
        # Every mood has a pair of days in three versions (normal, mist closing, mist opening). The version comes from a second
        # timeline that is three pairs long, so the number of moods must not be a multiple of three.
        self.slots = list(self.moods) + ([self.moods[0]] if self.moods and len(self.moods) % 3 == 0 else [])

    @staticmethod
    def _area(a):
        name = str(a.get("name", ""))
        if not re.fullmatch(r"[a-z0-9_]{1,32}", name):
            raise SkyError("an area needs a \"name\" of small letters, digits and _")
        if "mood" not in a:
            raise SkyError(f"area {name}: which \"mood\"?")
        try:
            box = [[int(v) for v in a[k]] for k in ("from", "to")]
            assert len(box[0]) == len(box[1]) == 3
        except Exception:
            raise SkyError(f"area {name}: \"from\" and \"to\" are two corners, [x, y, z] each") from None
        low, high = [min(p) for p in zip(*box)], [max(p) for p in zip(*box)]
        if max(h - l for l, h in zip(low, high)) > 512:
            raise SkyError(f"area {name}: larger than 512 blocks on one side. For so much, use a dimension of its own.")
        return {"name": name, "mood_id": a["mood"], "low": low, "high": high, "restore": a.get("restore", "minecraft:plains"), "at": a.get("at")}

    def _moon_slots(self) -> dict[str, str]:
        """Drawn moon -> its place among the eight moon pictures of the game. Nine moons exist: the ordinary one takes a free place,
        and where none is left it shares the picture of the festival. It must never push a drawn moon out."""
        used = list(dict.fromkeys(m.moon for m in [*self.moods, *(a["mood"] for a in self.areas)]))
        slots = {m: MOON_SLOT[m] for m in used if m != "plain"}
        if "plain" in used:
            free = [p for p in PHASES if p not in slots.values()]
            slots["plain"] = free[0] if free else MOON_SLOT["plain"]
        return slots

    def say(self, key: str, *values) -> str:
        return TEXT[key][LANGUAGES.index(self.language)].format(*values)

    def day_of(self, mood: Mood, version=0) -> int:
        """First day of the pair of days that shows this mood in this version."""
        n = len(self.slots)
        return next(2 * j for j in range(3 * n) if self.slots[j % n] is mood and j % 3 == version)


# ================================================================ timelines
def tone(value, kind):
    if kind == "float":
        return round(value[0], 4)
    c = [max(0, min(255, round(v))) for v in value]
    return "#%02x%02x%02x" % tuple(c) if kind == "rgb" else "#%02x%02x%02x%02x" % (c[3], *c[:3])


def background_music(sound):
    if not sound:
        return {}
    sound = sound if ":" in sound else "minecraft:" + sound
    return {"default": {"sound": sound, "min_delay": 6000, "max_delay": 12000}}


def ambient_sound(loop):
    return {"loop": loop if ":" in loop else "minecraft:" + loop} if loop else {}


def step_value(mood: Mood, name: str, tick: float):
    if name == "particles":
        return [particle(mood.id, p) for p in mood.step("particles", tick, [])]
    return ambient_sound(mood.step("sound", tick, ""))


def mood_timeline(plan: Plan, curves=None) -> dict:
    """Two days per mood: the day itself, and the first hours of the next one so that nobody sees the clock being set back.
    A single mood needs no such pair: it simply repeats every day. curves: only these, for example LATER."""
    tracks, only = {}, curves is not None
    many = len(plan.moods) > 1
    period = 2 * DAY * len(plan.slots) if many else DAY
    for name, (attribute, kind, *_) in (CURVES if curves is None else curves).items():
        keys = []
        for i, mood in enumerate(plan.slots):
            curve, base = (mood.later if only else mood.curves)[name], i * 2 * DAY
            if not many:
                keys = curve
                continue
            if len(curve) == 1:
                keys += [(base, curve[0][1]), (base + DAY + SPILL, curve[0][1])]
                continue
            day = {0: mood.at(name, 0), **dict(curve), DAY: mood.at(name, 0), DAY + SPILL: mood.at(name, SPILL)}
            day.update({DAY + t: v for t, v in curve if t < SPILL})
            keys += [(base + t, v) for t, v in sorted(day.items())]
        tracks[attribute] = {"keyframes": [{"ticks": t, "value": tone(v, kind)} for t, v in thin([(t, tone(v, kind), v) for t, v in keys])]}
    if only:
        return {"period_ticks": period, "tracks": tracks}
    for name, attribute in (("particles", V + "ambient_particles"), ("sound", "minecraft:audio/ambient_sounds")):
        keys = []
        for i, mood in enumerate(plan.slots):
            at = sorted({0, *(t for t, _ in mood.steps.get(name, []))})
            at += [DAY] + [DAY + t for t in at if 0 < t < SPILL] if many else []
            keys += [(i * 2 * DAY + t, step_value(mood, name, t)) for t in at]
        tracks[attribute] = step_track(keys)
    every = lambda pick: step_track([(i * 2 * DAY, pick(m)) for i, m in enumerate(plan.slots)])
    tracks[V + "moon_phase"] = every(lambda m: plan.moon_slot[m.moon])
    tracks["minecraft:audio/background_music"] = every(lambda m: background_music(m.spec.get("music")))
    return {"period_ticks": period, "tracks": tracks}


def thin(keys):
    """Leave out a key when its neighbours on both sides have the same value."""
    return [(t, v) for i, (t, shown, v) in enumerate(keys) if not 0 < i < len(keys) - 1 or not keys[i - 1][1] == shown == keys[i + 1][1]]


def step_track(keys):
    out = []
    for t, v in keys:
        if not out or out[-1]["value"] != v:
            out.append({"ticks": t, "value": v})
    return {"keyframes": out}


VEIL = Mood("veil", {"sky": "04:30 #161d2b, 06 #a8a9a6, 08 #cfd8d6, 16 #cfd6d0, 18 #a58f8c, 19:30 #161d2b", "horizon": "04:30 #1b2433, 06 #b9b3a8, 08 #dbe2de, 16 #dbdfd6, 18 #b39a92, 19:30 #1b2433",
                     "light": "04:30 #8ea0d0, 07 #f4f4ee, 17 #f4f0e6, 19:30 #8ea0d0", "bright": "04:30 0.28, 07 0.8, 17 0.8, 19:30 0.28"})
REST = 30                        # ticks the mist stays shut, so that slow connections do not see the change behind it


def blend_times(plan: Plan) -> tuple[int, int]:
    """(ticks the mist needs to close, length of the pattern that repeats all day). A short pattern would mean less waiting,
    but every repetition costs keys, and all of them travel to every player at login."""
    half = max(15, round((plan.blend * 20 - REST) / 2))
    need = 2 * half + REST + 40
    return half, next(s for s in (480, 500, 600, 750, 800, 1000, 1200, 1500) if s >= need)


def veil_timelines(plan: Plan) -> dict[str, dict]:
    """Mist over whatever the mood shows. Days 0-1: none. Days 2-3: closes again and again. Days 4-5: opens again and again.
    A blend enters the pattern at its start, so it can begin at almost any time of day. Two files share the load."""
    half, step = blend_times(plan)
    shut, shown = half + REST, 2 * half + REST

    def saw(soft):               # soft: distances need a middle key, because only the last hundred blocks are seen as mist
        keys = [(0, 0.0)]
        for base in range(0, DAY + SPILL, step):
            one, two = 2 * DAY + base, 4 * DAY + base
            keys += [(one, 0.0), (one + half, 1.0), (one + step - 1, 1.0), (two, 1.0), (two + shut, 1.0), (two + shown, 0.0), (two + step - 1, 0.0)]
            keys += [(one + half // 2, .86), (two + shut + half // 2, .86)] if soft else []
        return sorted(keys)
    plain = saw(False)
    hexa = lambda rgb, a: tone((*rgb, a * 255), "argb")
    track = lambda modifier, f, keys=plain: {"modifier": modifier, "keyframes": [{"ticks": t, "value": f(t % DAY, a)} for t, a in keys]}
    tint = lambda name: track("alpha_blend", lambda t, a: hexa(VEIL.at(name, t), a))
    fade = lambda: track("multiply", lambda t, a: hexa((255, 255, 255), 1 - a))
    towards = lambda v: track("alpha_blend", lambda t, a: {"value": v, "alpha": a}, saw(True))
    return {
        "veil": {"period_ticks": 6 * DAY, "tracks": {V + "sky_color": tint("sky"), V + "fog_color": tint("horizon"), V + "fog_end_distance": towards(40),
                                                     V + "sky_fog_end_distance": towards(24)}},
        "veil_light": {"period_ticks": 6 * DAY, "tracks": {
            V + "sky_light_color": tint("light"), V + "sunrise_sunset_color": fade(), V + "cloud_color": fade(), V + "star_brightness": track("multiply", lambda t, a: 1 - a),
            V + "sky_light_factor": track("alpha_blend", lambda t, a: {"value": round(VEIL.at("bright", t)[0], 3), "alpha": a})}}}


def weight(value) -> int:
    """What the client counts for a piece of data, which is far more than its bytes: a keyframe of 30 letters counts 260."""
    if isinstance(value, dict):
        return 48 + sum(64 + 2 * len(k) + weight(v) for k, v in value.items())
    if isinstance(value, list):
        return 36 + 4 * len(value) + sum(weight(v) for v in value)
    return 36 + 2 * len(value) if isinstance(value, str) else 9 if isinstance(value, bool) else 12


# ================================================================ biomes for areas
def clock_angle(tick: float) -> float:
    """Sun angle in degrees, 0 = straight above. The game bends the straight line a little, so that dawn and dusk linger."""
    x = ((tick - 6000) % DAY) / DAY
    lo, hi = 0.0, 1.0
    bend = lambda s, a, b: 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if bend(mid, .362, .638) < x else (lo, mid)
    return 360 * bend(lo, .241, .759)


def area_biome(mood: Mood, h: float, moon: str | None = None) -> dict:
    """The mood at one hour as a biome. In a world with a normal day the game darkens these colours at night by itself."""
    t, rains, mood = ticks(h), "weather" in mood.steps, dried(mood)
    attributes = {a: tone(mood.at(n, t), kind) for n, (a, kind, *_) in CURVES.items()}
    angle = round(clock_angle(t), 2)
    attributes |= {V + "sun_angle": angle, V + "star_angle": angle, V + "moon_angle": round((angle + 180) % 360, 2), V + "moon_phase": moon or MOON_SLOT[mood.moon],
                   V + "ambient_particles": step_value(mood, "particles", t), "minecraft:audio/ambient_sounds": step_value(mood, "sound", t),
                   "minecraft:audio/background_music": background_music(mood.spec.get("music"))}
    if mood.spec.get("water_fog"):
        attributes[V + "water_fog_color"] = mood.spec["water_fog"]
    effects = {"water_color": "#3f76e4"}
    for key, field in BIOME_COLOURS.items():
        if mood.spec.get(key):
            colour(mood.spec[key])
            effects[field] = mood.spec[key]
    return {"has_precipitation": rains, "temperature": 0.8, "downfall": 0.5, "attributes": attributes, "effects": effects,
            "carvers": [], "features": [], "spawners": {}, "spawn_costs": {}}


def tiles(low, high):
    """Boxes of at most FILL blocks, on the 4-block grid that biomes have."""
    low, high = [v // 4 * 4 for v in low], [v // 4 * 4 + 3 for v in high]
    side = 32
    for x in range(low[0], high[0] + 1, side):
        for z in range(low[2], high[2] + 1, side):
            for y in range(low[1], high[1] + 1, 32):
                yield (x, y, z), (min(x + side - 1, high[0]), min(y + 31, high[1]), min(z + side - 1, high[2]))


# ================================================================ functions
def functions(plan: Plan) -> dict[str, list[str]]:
    ns, dim, obj = plan.ns, plan.dim, f"{plan.ns}.sky"
    here = f"execute in {dim} run "
    say = lambda text, tone="gray": f"tellraw @s {json.dumps({'text': text, 'color': tone}, ensure_ascii=False)}"
    fn = clock_functions(plan, obj, here, say) if plan.moods else {}
    if len(plan.moods) > 1:
        fn |= switch_functions(plan, obj, here, say)
    if plan.weather:
        fn |= weather_functions(plan, obj, here)
    for a in plan.areas:
        ident = area_id(plan, a)
        # "if loaded" is true only close to a player (simulation distance), so a larger area could never pass. The area holds its own
        # chunks for a moment instead, waits for them, paints, and lets go. Nobody has to stand there.
        boxes, name = list(tiles(a["low"], a["high"])), f"{ns}:area/{a['name']}"
        columns = list(dict.fromkeys((p[0], p[2], q[0], q[2]) for p, q in boxes))
        hold = [f"{here}forceload {{}} {x} {z} {x2} {z2}" for x, z, x2, z2 in columns]
        spots = [f"execute in {dim} unless loaded {x} {a['low'][1]} {z} run return fail" for x, z in dict.fromkeys(
            (cx * 16, cz * 16) for x, z, x2, z2 in columns for cx in range(x // 16, x2 // 16 + 1) for cz in range(z // 16, z2 // 16 + 1))]
        fn[f"area/{a['name']}/loaded"] = [*spots, "return 1"]
        for word, biome in (("on", ident), ("off", a["restore"])):
            other = "off" if word == "on" else "on"
            fn[f"area/{a['name']}/{word}"] = [f"scoreboard objectives add {obj} dummy", *(h.format("add") for h in hold), f"schedule clear {name}/{other}_paint",
                                              f"scoreboard players set #{a['name']} {obj} 0", f"schedule function {name}/{word}_paint 5t"]
            fn[f"area/{a['name']}/{word}_paint"] = [
                f"scoreboard players add #{a['name']} {obj} 1",
                f"execute if score #{a['name']} {obj} matches ..60 unless function {name}/loaded run return run schedule function {name}/{word}_paint 10t",
                f"execute unless function {name}/loaded run tellraw @a {json.dumps({'text': plan.say('lost', a['name']), 'color': 'red'}, ensure_ascii=False)}",
                *(f"{here}fillbiome {' '.join(map(str, p))} {' '.join(map(str, q))} {biome}" for p, q in boxes), *(h.format("remove") for h in hold)]
    return fn


LATE = 23500                     # an hour that passed less than this many ticks before the full round counts as reached


def picks(plan: Plan) -> list[str]:
    """The functions behind the buttons of the menu; the trigger carries their number, from 1."""
    moods = [m.id for m in plan.moods] if len(plan.moods) > 1 else []
    return [f"scene/{m}" for m in moods] + [f"hour/{h}" for h in HOURS] + ["hold", "go"] + [f"mood/{m}" for m in moods]


def clock_functions(plan: Plan, obj: str, here: str, say) -> dict[str, list[str]]:
    """Start, tick, day length, running to an hour. The state lives in scores of #names, so it survives /reload and restarts."""
    ns, dim, many, custom = plan.ns, plan.dim, len(plan.moods) > 1, plan.minutes != 20
    half, step = blend_times(plan)
    fn = {
        "load": [f"scoreboard objectives add {obj} dummy",
                 f"execute unless score #mood {obj} matches 0..{len(plan.moods) - 1} run function {ns}:first_start",
                 f"scoreboard objectives add {ns}.pick trigger {json.dumps(plan.say('title'), ensure_ascii=False)}", f"scoreboard players set #late {obj} {LATE}",
                 f"scoreboard players set #rate {obj} {round(20000 / plan.minutes)}",
                 *(f"scoreboard players set #{n} {obj} {n}" for n in (1000, 24000)), f"scoreboard players set #step {obj} {step}"],
        "first_start": [f"scoreboard players set #mood {obj} {plan.moods.index(plan.by_id[plan.start])}",
                        *(f"scoreboard players set #{n} {obj} 0" for n in ("version", "blend", "part", "weather")), f"scoreboard players set #goal {obj} -1",
                        f"scoreboard players set #daily {obj} {int(plan.every_day)}",
                        *([here + "gamerule advance_weather false"] if plan.weather else []), f"function {ns}:go"],
        # the mist of a blend needs the clock: a word to stop or go counts from its end on
        "go": [f"scoreboard players set #run {obj} 1", f"execute unless score #blend {obj} matches 1.. run function {ns}:clock/{'own' if custom else 'game'}"],
        "hold": [f"scoreboard players set #run {obj} 0", f"execute unless score #blend {obj} matches 1.. run function {ns}:clock/own"],
        "clock/own": [here + "gamerule advance_time false"], "clock/game": [here + "gamerule advance_time true"],
        "tick": [f"execute store result score #t {obj} in {dim} run time query daytime",
                 *([f"function {ns}:clock/check"] if many else []),
                 f"execute if score #goal {obj} matches 0.. if score #blend {obj} matches 0 run function {ns}:clock/glide",
                 *([f"execute if score #blend {obj} matches 0 if score #run {obj} matches 1 run function {ns}:clock/length"] if custom else []),
                 *([f"function {ns}:weather"] if plan.weather else []), f"execute as @a[scores={{{ns}.pick=1..}}] run function {ns}:pick"],
        # the sky runs to an hour within nine seconds, usually four: fast at first, the last quarter of an hour softly
        "clock/glide": [f"scoreboard players operation #left {obj} = #goal {obj}", f"scoreboard players operation #left {obj} -= #t {obj}",
                        f"execute if score #left {obj} matches ..-1 run scoreboard players operation #left {obj} += #24000 {obj}",
                        # a little too late is not a reason to run through a whole day
                        f"execute if score #left {obj} >= #late {obj} run return run scoreboard players set #goal {obj} -1",
                        f"execute if score #left {obj} matches ..8 run return run scoreboard players set #goal {obj} -1",
                        f"execute if score #left {obj} matches 9..240 run {here}time add 8", f"execute if score #left {obj} matches 241..1300 run {here}time add 25",
                        f"execute if score #left {obj} matches 1301..4000 run {here}time add 90",
                        f"execute if score #left {obj} matches 4001.. run {here}time add 300"],
        "remove": [f"function {ns}:clock/game", *([here + "gamerule advance_weather true", here + "weather clear"] if plan.weather else []),
                   f"scoreboard objectives remove {obj}", f"scoreboard objectives remove {ns}.pick", f"data remove storage {ns}:sky to", f"data remove storage {ns}:sky add",
                   say(plan.say("gone"))],
        # The buttons use a trigger, because the game asks "are you sure" for every button with an operator command. Only who
        # may open the menu may press one button of it.
        "menu": [f"scoreboard players enable @s {ns}.pick", f"dialog show @s {ns}:menu"],
        "pick": [f"scoreboard players operation #pick {obj} = @s {ns}.pick", f"scoreboard players reset @s {ns}.pick",
                 *(f"execute if score #pick {obj} matches {i} run function {ns}:{run}" for i, run in enumerate(picks(plan), 1))],
    }
    for name, h in HOURS.items():
        fn[f"hour/{name}"] = [f"scoreboard players set #late {obj} {LATE}", f"scoreboard players set #goal {obj} {ticks(h)}"]
    for m in plan.moods if not many else []:
        fn[f"scene/{m.id}"] = [f"scoreboard players set #late {obj} {LATE}", f"scoreboard players set #goal {obj} {ticks(m.hour)}"]
    if custom:                   # parts of a tick are collected until a whole one is there
        fn["clock/length"] = [
            f"scoreboard players operation #part {obj} += #rate {obj}", f"scoreboard players operation #add {obj} = #part {obj}",
            f"scoreboard players operation #add {obj} /= #1000 {obj}", f"scoreboard players operation #part {obj} %= #1000 {obj}",
            f"execute if score #add {obj} matches 1.. store result storage {ns}:sky add int 1 run scoreboard players get #add {obj}",
            f"execute if score #add {obj} matches 1.. run function {ns}:clock/add with storage {ns}:sky"]
        fn["clock/add"] = [f"$execute in {dim} run time add $(add)"]
    return fn


def switch_functions(plan: Plan, obj: str, here: str, say) -> dict[str, list[str]]:
    """Several moods. #mood: which one, #version: 0 normal, 1 mist closing, 2 mist opening. #want: first day of the pair of days for both."""
    ns, count = plan.ns, len(plan.moods)
    half, step = blend_times(plan)
    fn = {
        "clock/check": [
            f"execute store result score #day {obj} in {plan.dim} run time query day",
            *(f"execute if score #mood {obj} matches {i} if score #version {obj} matches {v} run scoreboard players set #want {obj} {plan.day_of(m, v)}"
              for i, m in enumerate(plan.moods) for v in range(3)),
            f"scoreboard players operation #off {obj} = #day {obj}", f"scoreboard players operation #off {obj} -= #want {obj}",
            # one day too late is the spill-over after midnight; anything else is a new version, a new mood or somebody's /time set
            f"execute if score #off {obj} matches 1 if score #t {obj} matches 200.. if score #daily {obj} matches 1 if score #blend {obj} matches 0 run function {ns}:random",
            f"execute if score #off {obj} matches 1 if score #t {obj} matches 200.. run function {ns}:clock/place",
            f"execute unless score #off {obj} matches 0..1 run function {ns}:clock/place",
            f"execute if score #blend {obj} matches 1.. run function {ns}:blend/tick"],
        "clock/place": [         # same hour, right day
            f"scoreboard players operation #to {obj} = #want {obj}", f"scoreboard players operation #to {obj} *= #24000 {obj}",
            f"scoreboard players operation #to {obj} += #t {obj}", f"execute store result storage {ns}:sky to int 1 run scoreboard players get #to {obj}",
            f"function {ns}:clock/set with storage {ns}:sky"],
        "clock/set": [f"$execute in {plan.dim} run time set $(to)"],
        # #blend: 1 run to the start of the pattern, 2 mist closes, 3 mist opens
        "blend/start": [f"scoreboard players set #blend {obj} 1", f"function {ns}:clock/game"],
        "blend/tick": [
            f"execute if score #blend {obj} matches 2.. run scoreboard players remove #wait {obj} 1",
            f"execute if score #blend {obj} matches 1 run return run function {ns}:blend/align",
            f"execute if score #blend {obj} matches 3 if score #wait {obj} matches ..0 run return run function {ns}:blend/done",
            f"execute if score #blend {obj} matches 2 if score #wait {obj} matches ..0 run function {ns}:blend/swap"],
        "blend/align": [
            f"scoreboard players operation #left {obj} = #t {obj}", f"scoreboard players operation #left {obj} %= #step {obj}",
            f"execute if score #left {obj} matches 0..7 run return run function {ns}:blend/close",
            f"execute if score #left {obj} matches ..{step - 170} run {here}time add 24", f"execute if score #left {obj} matches {step - 169}..{step - 7} run {here}time add 6"],
        "blend/close": [f"scoreboard players set #blend {obj} 2", f"scoreboard players set #version {obj} 1", f"scoreboard players set #wait {obj} {half + 8}",
                        *([f"function {ns}:next_weather"] if plan.weather else [])],
        "blend/swap": [f"scoreboard players set #blend {obj} 3", f"scoreboard players set #version {obj} 2",
                       f"scoreboard players operation #mood {obj} = #next {obj}", f"scoreboard players set #wait {obj} {half + REST + 4}"],
        "blend/done": [f"scoreboard players set #blend {obj} 0", f"scoreboard players set #version {obj} 0",
                       # a wish that came while the mist was opening
                       f"execute unless score #next {obj} = #mood {obj} run return run function {ns}:blend/start",
                       f"execute if score #run {obj} matches 1 run function {ns}:go", f"execute if score #run {obj} matches 0 run function {ns}:hold"],
        "random": [f"execute store result score #next {obj} run random value 0..{count - 1}",
                   f"execute if score #next {obj} = #mood {obj} run scoreboard players add #next {obj} 1",
                   f"execute if score #next {obj} matches {count}.. run scoreboard players set #next {obj} 0",
                   f"scoreboard players set #goal {obj} -1", f"execute if score #blend {obj} matches 0 run function {ns}:blend/start"],
        "every_day/on": [f"scoreboard players set #daily {obj} 1"], "every_day/off": [f"scoreboard players set #daily {obj} 0"],
    }
    for i, m in enumerate(plan.moods):
        fn[f"mood/{m.id}"] = [f"execute if score #mood {obj} matches {i} if score #blend {obj} matches 0 run return run " + say(plan.say("there", m.title)),
                              f"scoreboard players set #goal {obj} -1", f"scoreboard players set #next {obj} {i}",
                              f"execute if score #blend {obj} matches 0 run function {ns}:blend/start"]
        # the mood at its best: the sun runs to the show hour as soon as the mist is open. The blend moves the hour on, so be generous
        fn[f"scene/{m.id}"] = [f"scoreboard players set #late {obj} {LATE - step - 500}", f"scoreboard players set #goal {obj} {ticks(m.hour)}",
                               f"execute if score #mood {obj} matches {i} if score #blend {obj} matches 0 run return 1",
                               f"scoreboard players set #next {obj} {i}", f"execute if score #blend {obj} matches 0 run function {ns}:blend/start"]
        fn[f"now/{m.id}"] = [f"scoreboard players set #mood {obj} {i}", f"scoreboard players set #next {obj} {i}", f"scoreboard players set #version {obj} 0",
                             f"scoreboard players set #blend {obj} 0", f"execute if score #run {obj} matches 1 run function {ns}:go",
                             f"execute if score #run {obj} matches 0 run function {ns}:hold"]
    return fn


def weather_functions(plan: Plan, obj: str, here: str) -> dict[str, list[str]]:
    """The mood's weather by the clock. #weather: 1 clear, 2 rain, 3 thunder; a command is sent only when it changes.
    Rain needs five seconds to come. So while the sun is on its way to an hour, the weather of that hour starts at once."""
    code = {"clear": 1, "rain": 2, "thunder": 3}
    ns, ask, early = plan.ns, [f"scoreboard players set #sky {obj} 1"], [f"scoreboard players set #sky {obj} 1"]
    when = [f"scoreboard players operation #at {obj} = #t {obj}", f"execute if score #goal {obj} matches 0.. unless score #blend {obj} matches 1 run scoreboard players operation #at {obj} = #goal {obj}"]
    for i, m in enumerate(plan.moods):
        keys = m.steps.get("weather")
        for k, (t, w) in enumerate(keys or []):
            spans = [(t, keys[k + 1][0] - 1)] if k + 1 < len(keys) else [(t, DAY - 1)] + ([(0, keys[0][0] - 1)] if keys[0][0] else [])
            for lines, who in ((ask, "#mood"), (early, "#next")):
                lines += [f"execute if score {who} {obj} matches {i} if score #at {obj} matches {lo}..{hi} run scoreboard players set #sky {obj} {code[w]}" for lo, hi in spans if w != "clear"]
    ends = [f"execute unless score #sky {obj} = #weather {obj} run function {ns}:weather_change"]
    return {"weather": [f"execute if score #blend {obj} matches 2 run return 0", *when, *ask, *ends],
            "next_weather": [when[0], when[1].replace(f" unless score #blend {obj} matches 1", ""), *early, *ends],
            "weather_change": [f"scoreboard players operation #weather {obj} = #sky {obj}",
                               *(f"execute if score #weather {obj} matches {n} run {here}weather {w} 1000000" for w, n in code.items())]}


def area_id(plan: Plan, a: dict) -> str:
    t = ticks(a["hour"])
    return f"{plan.ns}:{a['mood'].id}_{(t // 1000 + 6) % 24:02d}{round(t % 1000 * .06):02d}"


# ================================================================ packs
def dimension_type(plan: Plan) -> dict:
    return {"ambient_light": 0.0, "has_fixed_time": False, "has_ceiling": False, "has_skylight": True, "coordinate_scale": 1.0, "min_y": 0, "height": 256, "logical_height": 256,
            "infiniburn": "#minecraft:infiniburn_overworld", "monster_spawn_block_light_limit": 0, "monster_spawn_light_level": 0,
            "attributes": {V + "sky_color": "#78a7ff", V + "fog_color": "#c0d8ff", V + "cloud_color": "#ccffffff", V + "cloud_height": 192.33,
                           "minecraft:gameplay/bed_rule": {"can_set_spawn": "always", "can_sleep": "when_dark"}},
            "timelines": timeline_list(plan)}


def timeline_list(plan: Plan) -> list[str]:
    return ["minecraft:villager_schedule", "minecraft:day", "minecraft:moon"] + ([f"{plan.ns}:mood"] + ([f"{plan.ns}:veil", f"{plan.ns}:veil_light"] if len(plan.moods) > 1 else []) if plan.moods else [])


def build(config: dict) -> tuple[Plan, dict, dict]:
    """(plan, files of the data pack, files of the resource pack); a file is text, bytes or something for json."""
    plan = Plan(config)
    ns, dim = plan.ns, plan.dim
    data = {"pack.mcmeta": {"pack": {"description": plan.say("pack", ", ".join(m.title for m in plan.moods) or plan.say("areas")), "min_format": DATA_FORMAT, "max_format": 94}}}
    fns = functions(plan)
    data |= {f"data/{ns}/function/{k}.mcfunction": "\n".join(v) + "\n" for k, v in fns.items()}
    if plan.moods:
        data[f"data/{ns}/timeline/mood.json"] = mood_timeline(plan)
        if len(plan.moods) > 1:
            data |= {f"data/{ns}/timeline/{name}.json": line for name, line in veil_timelines(plan).items()}
        for path, line in data.items():
            if "/timeline/" in path and weight(line) > .9 * QUOTA:
                raise SkyError(f"{len(plan.moods)} moods are too much for one pack: players could not join any more. Use fewer moods, or fewer entries in the curves.")
        for tag in ("load", "tick"):
            data[f"data/minecraft/tags/function/{tag}.json"] = {"values": [f"{ns}:{tag}"]}
        data |= {f"data/{ns}/dialog/{name}.json": page for name, page in menus(plan).items()}
        place = {"minecraft:overworld": "in_overworld", "minecraft:the_nether": "in_nether", "minecraft:the_end": "in_end"}.get(dim)
        if place:                # joins the list of the game, replaces nothing
            data[f"data/minecraft/tags/timeline/{place}.json"] = {"replace": False, "values": timeline_list(plan)[3:]}
    if plan.create:
        space, path = dim.split(":")
        data[f"data/{space}/dimension_type/{path}.json"] = dimension_type(plan)
        layers = [{"block": "minecraft:air", "height": 1}] if plan.create == "void" else [{"block": "minecraft:stone", "height": 60}, {"block": "minecraft:dirt", "height": 3}, {"block": "minecraft:grass_block", "height": 1}]
        data[f"data/{space}/dimension/{path}.json"] = {"type": dim, "generator": {"type": "minecraft:flat", "settings": {
            "biome": "minecraft:plains", "features": False, "lakes": False, "structure_overrides": [], "layers": layers}}}
    for a in plan.areas:
        data[f"data/{ns}/worldgen/biome/{area_id(plan, a).split(':')[1]}.json"] = area_biome(a["mood"], a["hour"], plan.moon_slot[a["mood"].moon])
    import sky_art
    moons = {slot: name for name, slot in sorted(plan.moon_slot.items(), key=lambda e: e[0] != "plain")}     # a drawn moon beats the plain one
    art = "assets/minecraft/textures/environment/celestial/"
    pack = {"pack.mcmeta": {"pack": {"description": "Sun and moons of the living sky", "min_format": RESOURCE_FORMAT, "max_format": 75}},
            art + "sun.png": png(sky_art.sun(plan.sun))}
    for i, slot in enumerate(PHASES):
        pack[art + f"moon/{slot}.png"] = png(sky_art.moon(moons[slot]) if slot in moons else sky_art.phase(i))
    return plan, data, pack


def for_versions(plan: Plan, data: dict, pack: dict, mc: str) -> tuple[dict, dict]:
    """Both packs of build() for other versions: "26.3" for one, "all" for packs that fit every version. pack_port.py translates them; the colours
    of lamps and darkness, which 1.21.11 does not know, are added here."""
    if mc == "1.21.11":
        return data, pack
    import mc_versions
    import pack_port
    if mc != "all" and mc not in mc_versions.releases():
        raise SkyError(f"no Minecraft {mc!r}. Write one of {', '.join(mc_versions.releases())}, or all")
    raw = lambda files: {k: v if isinstance(v, bytes) else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, separators=(",", ":"))).encode() for k, v in files.items()}
    data, pack = ((pack_port.bundle(raw(f), kind) if mc == "all" else pack_port.port(raw(f), kind, mc))[0] for f, kind in ((data, "data"), (pack, "resource")))
    if any(name in m.spec for m in [*plan.moods, *(a["mood"] for a in plan.areas)] for name in LATER):
        area = {area_id(plan, a).split(":")[1]: a for a in plan.areas}
        for path, body in list(data.items()):
            line, biome = path.endswith(f"data/{plan.ns}/timeline/mood.json"), re.search(rf"data/{plan.ns}/worldgen/biome/(\w+)\.json$", path)
            if line and '"clock"' in body.decode() or biome and "gameplay/natural_mob_spawns" in body.decode():       # both signs stand only in files of the newer versions
                new = json.loads(body)
                if line:
                    new["tracks"].update(mood_timeline(plan, LATER)["tracks"])
                    if weight(new) > .9 * QUOTA:
                        raise SkyError(f"{len(plan.moods)} moods are too much for one pack: players could not join any more. Use fewer moods, or fewer entries in the curves.")
                else:
                    a = area[biome[1]]
                    new["attributes"].update({key: tone(a["mood"].at(n, ticks(a["hour"])), kind) for n, (key, kind, _) in LATER.items()})
                data[path] = json.dumps(new, ensure_ascii=False, separators=(",", ":")).encode()
    return data, pack


def menus(plan: Plan) -> dict[str, dict]:
    """/function NS:menu: a button for every mood at its best hour, for the hours, and a second page that only changes the mood."""
    number = {run: i for i, run in enumerate(picks(plan), 1)}
    clock = lambda h: f"{int(h):02d}:{round(h % 1 * 60):02d}"

    def button(label, tip, run, colour=None):
        return {"label": {"text": label, "color": colour} if colour else label, "tooltip": tip, "width": 122,
                "action": {"type": "minecraft:run_command", "command": f"trigger {plan.ns}.pick set {number[run]}"}}

    def page(ask, actions, **more):
        return {"type": "minecraft:multi_action", "title": plan.say("title"), "body": {"type": "minecraft:plain_message", "contents": ask, "width": 370}, "columns": 3,
                "can_close_with_escape": True, "after_action": "close", "actions": actions, **more}
    show = lambda label, tip, name: {"label": label, **({"tooltip": tip} if tip else {}), "width": 122, "action": {"type": "minecraft:show_dialog", "dialog": f"{plan.ns}:{name}"}}
    moods = plan.moods if len(plan.moods) > 1 else []
    first = [button(m.title, f"{m.about} {plan.say('runs', clock(m.hour))}", "scene/" + m.id) for m in moods]
    first += [button(plan.say(n), plan.say("runs", clock(h)), "hour/" + n, "#F2D583") for n, h in HOURS.items()]
    first += [show(plan.say("keep"), plan.say("keep_tip"), "menu_keep")] if moods else []
    first += [button(plan.say("stop"), plan.say("stop_tip"), "hold"), button(plan.say("go"), plan.say("go_tip"), "go")]
    out = {"menu": page(plan.say("ask" if moods else "ask_hour"), first)}
    if moods:
        out["menu_keep"] = page(plan.say("keep_tip"), [button(m.title, m.about, "mood/" + m.id) for m in moods], exit_action=show(plan.say("back"), "", "menu"))
    return out


def png(image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def zipped(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            raw = files[name]
            raw = raw if isinstance(raw, bytes) else (raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False, separators=(",", ":"))).encode()
            z.writestr(zipfile.ZipInfo(name, DATE), raw, zipfile.ZIP_DEFLATED)
    return buf.getvalue()


# ================================================================ advice
def advice(plan: Plan) -> list[str]:
    """What is allowed but would disappoint."""
    out = []
    lum = lambda c: (.3 * c[0] + .59 * c[1] + .11 * c[2])
    for m in plan.moods:
        if max(lum(m.at("horizon", t)) for t in range(0, DAY, 500)) - min(lum(m.at("horizon", t)) for t in range(0, DAY, 500)) < 40:
            out.append(f"{m.id}: the horizon hardly changes over the day; day and night look alike.")
        same = [t for t in range(0, DAY, 1000) if math.dist(m.at("sky", t), m.at("horizon", t)) < 12]
        if len(same) > 6:
            out.append(f"{m.id}: sky and horizon have nearly the same colour for {len(same)} hours: a flat wall instead of a sky.")
        dark = min(m.at("bright", t)[0] for t in range(0, DAY, 500))
        if dark < .15:
            out.append(f"{m.id}: \"bright\" falls to {dark:.2f}; below 0.2 players see nothing without a lamp.")
        for name in ("sky", "horizon", "light"):
            keys = m.curves[name]
            for (a, x), (b, y) in zip(keys, keys[1:] + [(keys[0][0] + DAY, keys[0][1])]):
                if b - a < 150 and math.dist(x, y) > 90:
                    out.append(f"{m.id}: {name} jumps at tick {a}; give a change of colour at least ten minutes on the clock, or it reads as a flash.")
        if any(w != "clear" for _, w in m.steps.get("weather", [])) and m.step("weather", ticks(m.hour), "clear") == "clear":
            out.append(f"{m.id}: it has rain, but none at its show hour, so /function {plan.ns}:scene/{m.id} shows a dry sky. Set \"hour\" to a wet hour.")
    if len(plan.moods) > 9:
        out.append(f"{len(plan.moods)} moods make a large timeline that every player receives when joining; up to nine are tested.")
    if plan.areas and plan.moods:
        out.append("areas and moods in one dimension: the mood of the dimension covers sky, fog and light of the areas; only grass, leaves and water stay theirs.")
    return out


def attach(path: Path, plan: Plan) -> str:
    kind = json.loads(path.read_text("utf-8"))
    if "infiniburn" not in kind:
        raise SkyError(f"{path} is not a dimension type (data/NAME/dimension_type/*.json)")
    kind["has_fixed_time"] = False
    old = kind.get("timelines", [])
    old = [old] if isinstance(old, str) else old
    if any(str(t).startswith("#") for t in old):
        raise SkyError(f"{path.name} uses the list {old[0]}. Add {', '.join(timeline_list(plan)[3:])} to that tag file instead.")
    kind["timelines"] = old + [t for t in timeline_list(plan) if t not in old]
    (kind.setdefault("attributes", {})).pop("minecraft:gameplay/sky_light_level", None)
    path.write_text(json.dumps(kind, indent=2) + "\n", "utf-8")
    return f"{path}: follows the clock now, timelines {', '.join(kind['timelines'])}"


# ================================================================ command line
def read_config(a) -> dict:
    config = {}
    if getattr(a, "config", None):
        try:
            config = json.loads(Path(a.config).read_text("utf-8"))
        except json.JSONDecodeError as e:
            raise SkyError(f"{a.config}, line {e.lineno}: not valid JSON ({e.msg})") from None
        except OSError as e:
            raise SkyError(f"cannot read {a.config}: {e.strerror}") from None
        if not isinstance(config, dict):
            raise SkyError("the config must be an object: { ... }")
    if getattr(a, "moods", None):
        config["moods"] = list(MOODS) if a.moods == "all" else [m.strip() for m in a.moods.split(",")]
    for key in ("namespace", "dimension", "create", "day_minutes", "language"):
        if getattr(a, key, None) is not None:
            config[key] = getattr(a, key)
    return config


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the finished moods")
    p = sub.add_parser("make", help="write data pack and resource pack")
    p.add_argument("out")
    p.add_argument("--day-minutes", dest="day_minutes", type=float, help="length of a day, 20 is normal")
    p.add_argument("--dimension", help="for example minecraft:overworld")
    p.add_argument("--namespace")
    p.add_argument("--create", choices=("void", "flat"), help="make a new dimension")
    p.add_argument("--language", choices=LANGUAGES, help="menu and messages, en is normal")
    p.add_argument("--mc", default="1.21.11", help="version of the server, or all: packs that fit 1.21.11 and every later version")
    look = sub.add_parser("look", help="a picture without the game")
    look.add_argument("out")
    look.add_argument("--at", help="hour, for example 17:50: the view of a player instead of the whole day")
    look.add_argument("--face", choices=("north", "east", "south", "west"), help="with --at; normal is where the sky has most to show")
    check = sub.add_parser("check", help="read a config and say what is wrong")
    check.add_argument("config")
    tie = sub.add_parser("attach", help="connect an own dimension type")
    tie.add_argument("type_file")
    for q in (p, look, tie):
        q.add_argument("--config")
        q.add_argument("--moods", help="names with commas, or all")
    tie.add_argument("--namespace")
    q = sub.add_parser("attributes", help="table of the environment attributes")
    q.add_argument("word", nargs="?", default="")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            for k, m in MOODS.items():
                print(f"{k:15} {m['name']['en']} / {m['name']['vi']}\n{'':15} {m['about']['en']}\n{'':15} {m['about']['vi']}")
        elif a.cmd == "attributes":
            for k, d in ATTRIBUTES.items():
                if a.word in k:
                    span = f"{'any' if d['min'] is None else format(d['min'], 'g')} to {'any' if d['max'] is None else format(d['max'], 'g')}" if d["type"] == "float" else ""
                    print(f"{k:45} {d['type']:17} {span:10} default {json.dumps(d['default'])}  modifiers: {MODIFIERS.get(d['type'], 'override')}")
            for k, (kind, default, since) in NEWER.items():
                if a.word in k:
                    print(f"{k:45} {kind:17} {'':10} default {default}  since {since}: older servers do not start with it")
        elif a.cmd == "check":
            plan = Plan(read_config(a))
            print("\n".join(advice(plan) or [f"good: {len(plan.moods)} moods, {len(plan.areas)} areas"]))
        elif a.cmd == "attach":
            print(attach(Path(a.type_file), Plan(read_config(a))))
        elif a.cmd == "look":
            import sky_art
            plan = Plan(read_config(a))
            moods = plan.moods + [dried(x["mood"]) for x in plan.areas if x["mood"] not in plan.moods]
            yaw = {"south": 0, "west": 90, "north": 180, "east": -90}.get(a.face)
            image = sky_art.views(moods, ticks(hour(a.at)), plan.sun, yaw) if a.at else sky_art.strips(moods, plan.sun)
            image.save(a.out)
            print(f"{a.out}: {image.width}x{image.height}")
            if a.at:
                print(", ".join(f"{m.title} faces {a.face or sky_art.facing(m, ticks(hour(a.at)))[1]}" for m in moods))
        else:
            plan, data, pack = build(read_config(a))
            data, pack = for_versions(plan, data, pack, a.mc)
            out = Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            for kind, files in (("datapack", data), ("resourcepack", pack)):
                raw = zipped(files)
                (out / f"{plan.ns}-{kind}.zip").write_bytes(raw)
                print(f"{out / f'{plan.ns}-{kind}.zip'}  {len(raw) / 1024:.0f} KB")
            print("\n".join(["Look out: " + x for x in advice(plan)]))
            print("Copy the data pack into world/datapacks and RESTART the server; /reload does not load a sky.")
            if plan.moods:
                print(f"Then: /function {plan.ns}:menu, or for an event /function {plan.ns}:scene/NAME (the mood at its best hour) with " + ", ".join(f"{m.id} {int(m.hour):02d}:{round(m.hour % 1 * 60):02d}" for m in plan.moods))
                if len(plan.moods) > 1:
                    print(f"/function {plan.ns}:mood/NAME changes the mood and keeps the hour.")
                if not plan.create and not plan.dim.startswith("minecraft:"):
                    print(f"{plan.dim} is your own dimension: run `sky_kit.py attach` on its dimension_type file, otherwise nothing changes there.")
            for x in plan.areas:
                print(f"Area {x['name']}: /function {plan.ns}:area/{x['name']}/on, back with .../off")
    except SkyError as e:
        print(f"sky_kit: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

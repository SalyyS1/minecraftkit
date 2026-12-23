#!/usr/bin/env python3
"""Configs for the Mythic family of plugins, from short descriptions, and a checker that reads them like the plugins do.

    python3 -B mythic_kit.py boss boss.json boss.bbmodel --out OUT          # one boss of our contract -> a MythicMobs pack
    python3 -B mythic_kit.py mobs mobs.json --out OUT                      # mobs, skills, drop tables, spawners
    python3 -B mythic_kit.py items items.json --for mmoitems --out OUT     # or crucible, nexo; uses the item models of a pack
    python3 -B mythic_kit.py example mobs|items                            # a small description to start from
    python3 -B mythic_kit.py check plugins/ [--log logs/latest.log]        # typos, missing skills, models, loops
    python3 -B mythic_kit.py log logs/latest.log                           # the plugins' own complaints in plain words
    python3 -B mythic_kit.py find particlering                             # parameters and link of a mechanic, condition ...
    python3 -B mythic_kit.py install OUT plugins/                          # copy OUT, add to files that exist, keep a backup

OUT always looks like the server folder: OUT/plugins/MythicMobs/packs/<Pack>/..., OUT/plugins/MMOItems/item/...
Works for MythicMobs 5.14, ModelEngine R4.2, MythicCrucible 5.13, MMOItems 6.10 with MythicLib 1.7 and Nexo 1.28.
Names come from data/mythic-reference.json, a table made from the official wiki. The plugins themselves are not included.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import io
import json
import math
import re
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import names_kit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "mythic-reference.json"
MAX_HEALTH = 1024              # attribute.maxHealth.max in spigot.yml until the owner raises it
PRIORITY_SKILL = 20            # ModelEngine: a skill clip lies above idle and walk
NO_CULL = "cullconfig{verticalcull=false;backcull=false;blockedcull=false} @self ~onSpawn"
FONT_COLOURS = {"RED": (229, 57, 53), "YELLOW": (255, 193, 46), "BLUE": (70, 170, 240), "GREEN": (110, 190, 80),
                "PURPLE": (150, 80, 210), "PINK": (240, 120, 180), "WHITE": (235, 235, 235)}


class KitError(ValueError):
    """The description cannot be turned into a config; the message says what to change."""


# --------------------------------------------------------------------------------------------------------- small helpers

def number(value) -> str:
    """12.0 -> 12, 0.30000004 -> 0.3"""
    return f"{round(float(value), 3):g}"


def ticks(seconds) -> int:
    return int(round(float(seconds) * 20))


LEGACY = dict(zip("0123456789abcdefklmnor", ("black dark_blue dark_green dark_aqua dark_red dark_purple gold gray dark_gray blue green aqua red light_purple yellow white "
                                             "obfuscated bold strikethrough underlined italic reset").split()))


def mini(text) -> str:
    """'&bFrost &lFang' -> MiniMessage, which Nexo and Mythic read; MMOItems keeps the & codes."""
    return re.sub(r"&([0-9a-fk-or])", lambda m: f"<{LEGACY[m[1]]}>", str(text))


def quote(text) -> str:
    """Single quotes are the only YAML quotes that leave < > & % and \\ alone."""
    return "'" + str(text).replace("'", "''") + "'"


def identifier(text) -> str:
    """'Red Light' -> 'RedLight'. Mythic names must not contain spaces."""
    parts = re.findall(r"[A-Za-z0-9]+", str(text))
    if not parts:
        raise KitError(f"{text!r} has no letter or number to make a name of")
    return "".join(p[0].upper() + p[1:] for p in parts)


def words(value, lang) -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or next(iter(value.values()))
    return str(value)


def bar_colour(hex_colour) -> str:
    want = tuple(int(str(hex_colour).lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return min(FONT_COLOURS, key=lambda name: sum((a - b) ** 2 for a, b in zip(want, FONT_COLOURS[name])))


def dump(value, depth=0) -> list[str]:
    """Plain block YAML. Strings that YAML could misread are quoted, everything else stays readable."""
    pad = "  " * depth
    out = []
    if isinstance(value, dict):
        for key, item in value.items():
            name = quote(key) if not re.fullmatch(r"[A-Za-z_][\w.-]*", str(key)) else str(key)
            if isinstance(item, (dict, list)) and item:
                out.append(f"{pad}{name}:")
                out += dump(item, depth + (0 if isinstance(item, list) else 1))
            else:
                out.append(f"{pad}{name}: {scalar(item)}")
    else:
        for item in value:
            if isinstance(item, dict):
                inner = dump(item, depth + 1)
                out.append(f"{pad}- {inner[0].strip()}")
                out += inner[1:]
            else:
                out.append(f"{pad}- {scalar(item)}")
    return out


def scalar(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return number(value) if isinstance(value, float) else str(value)
    if value in ({}, []):
        return "{}" if value == {} else "[]"
    text = str(value)
    plain = re.fullmatch(r"[A-Za-z][^#:'\"&*!|>%@`,\[\]{}\\\n]*", text) and text == text.strip()
    skill = re.match(r"[A-Za-z:]+[{ ]", text) and " #" not in text and ": " not in text and "'" not in text and not text.endswith(":")
    if (plain or skill) and text.lower() not in ("true", "false", "yes", "no", "on", "off", "null", "none"):
        return text
    return quote(text)


def write(files: dict, out: Path):
    for name, content in sorted(files.items()):
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


# ------------------------------------------------------------------------------------------------- warning marks as models

def png(image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def mark_name(shape, ratio=0) -> str:
    return f"mckit_mark_{shape}" + (f"_{ratio}" if shape != "circle" else "")


def _mark_layers(shape, ratio, size=128):
    """Two pictures of the danger zone seen from above, front of the boss at the top: outline with a pale floor, and hot floor."""
    from PIL import Image

    rim, floor, hot = Image.new("RGBA", (size, size)), Image.new("RGBA", (size, size)), Image.new("RGBA", (size, size))
    a, b, c = rim.load(), floor.load(), hot.load()
    half = size / 2
    for y in range(size):
        for x in range(size):
            if shape == "lane":                       # picture = width x length, so an edge is thinner along the short side
                wide = max(1.5, 3.2 * 100 / max(ratio, 1) * 0.35)
                edge = min(min(x + .5, size - x - .5) / wide, min(y + .5, size - y - .5) / 1.6)
                inside, deep = True, edge
                stripe = (y - abs(x + .5 - half) * ratio / 100) % 32 < 7       # arrows that point away from the boss
            else:
                dx, dy = x + .5 - half, half - y - .5
                far = math.hypot(dx, dy)
                deep = (half - 1 - far) / 2.2
                stripe = False
                if shape == "ring":
                    deep = min(deep, (far - half * ratio / 100) / 2.2)
                    stripe = int(math.degrees(math.atan2(dy, dx)) // 7.5) % 3 == 0
                elif shape == "cone":
                    turn = math.radians(ratio / 2)
                    along = abs(dx) * math.sin(turn) + dy * math.cos(turn)
                    side = abs(dx) * math.cos(turn) - dy * math.sin(turn)      # > 0 outside the edge of the cone
                    deep = min(deep, -side / 2.2 if along > 0 or side > 0 else far / 2.2)
                    stripe = far % 21 < 4.5
                else:
                    stripe = far % 21 < 4.5
                inside = deep > 0
            if not inside:
                continue
            if deep < 1:
                a[x, y] = (255, 236, 196, 255)
            elif deep < 2:
                a[x, y] = (232, 62, 34, 235)
            b[x, y] = (226, 62, 30, 92 if stripe else 54)
            c[x, y] = (255, 96, 34, 178 if stripe else 120)
    return rim, floor, hot


def mark_model(shape, ratio=0) -> dict:
    """A flat ModelEngine blueprint: one unit wide zone that is scaled to size, with the clip `warn` (one second)."""
    layers = _mark_layers(shape, ratio)
    names = ("rim", "floor", "hot")
    uid = lambda key: str(uuid.uuid5(uuid.NAMESPACE_URL, f"mckit/{mark_name(shape, ratio)}/{key}"))
    if shape == "lane":
        wide = 48 * ratio / 100
        low, high = [-wide / 2, 0, -48], [wide / 2, 0, 0]
    else:
        low, high = [-24, 0, -24], [24, 0, 24]
    elements, groups, textures = [], [], []
    size = layers[0].size[0]
    for i, (name, image) in enumerate(zip(names, layers)):
        height = 0.3 + 0.12 * i
        blank = {"uv": [0, 0, 0, 0], "texture": None}
        up = {"uv": [0, 0, size, size], "texture": i}
        elements.append({"name": name, "type": "cube", "uuid": uid("cube" + name), "from": [low[0], height, low[2]], "to": [high[0], height, high[2]],
                         "autouv": 0, "color": 0, "origin": [0, 0, 0], "rescale": False, "locked": False, "light_emission": 15,
                         "faces": {side: (up if side == "up" else dict(blank)) for side in ("north", "east", "south", "west", "up", "down")}})
        groups.append({"name": name, "uuid": uid("bone" + name), "origin": [0, 0, 0], "rotation": [0, 0, 0], "color": 0, "export": True,
                       "mirror_uv": False, "isOpen": False, "locked": False, "visibility": True, "autouv": 0, "children": [elements[-1]["uuid"]]})
        textures.append({"path": "", "name": f"{mark_name(shape, ratio)}_{name}.png", "folder": "", "namespace": "", "id": str(i), "width": size, "height": size,
                         "uv_width": size, "uv_height": size, "particle": False, "render_mode": "default", "render_sides": "auto", "visible": True,
                         "internal": True, "saved": False, "uuid": uid("texture" + name), "source": png(image)})

    def key(time, *value):
        return {"channel": "scale", "data_points": [dict(zip("xyz", map(str, value)))], "time": time, "interpolation": "linear", "uuid": uid(f"key{time}{value}")}

    if shape == "ring":            # a growing ring would paint the safe middle, so its floor heats up instead
        grow = [key(0, 0, 1, 0), key(0.45, 0, 1, 0), key(0.5, 1, 1, 1), key(1, 1, 1, 1)]
    elif shape == "lane":
        grow = [key(0, 1, 1, 0.02), key(1, 1, 1, 1)]
    else:
        grow = [key(0, 0.02, 1, 0.02), key(1, 1, 1, 1)]
    clip = {"uuid": uid("warn"), "name": "warn", "loop": "hold", "override": False, "length": 1, "snapping": 20, "selected": False, "saved": True,
            "path": "", "anim_time_update": "", "blend_weight": "", "start_delay": "", "loop_delay": "",
            "animators": {groups[2]["uuid"]: {"name": "hot", "type": "bone", "keyframes": grow}}}
    box = {"name": "hitbox", "type": "cube", "uuid": uid("hitbox"), "from": [-1.6, 0, -1.6], "to": [1.6, 3.2, 1.6], "autouv": 0, "color": 0,
           "origin": [0, 0, 0], "rescale": False, "locked": False,
           "faces": {side: {"uv": [0, 0, 1, 1], "texture": 0} for side in ("north", "east", "south", "west", "up", "down")}}
    elements.append(box)
    groups.append({"name": "hitbox", "uuid": uid("bonehitbox"), "origin": [0, 2, 0], "rotation": [0, 0, 0], "color": 0, "export": True, "mirror_uv": False,
                   "isOpen": False, "locked": False, "visibility": True, "autouv": 0, "children": [box["uuid"]]})
    return {"meta": {"format_version": "4.10", "model_format": "free", "box_uv": False}, "name": mark_name(shape, ratio), "model_identifier": "",
            "visible_box": [4, 1, 0], "variable_placeholders": "", "variable_placeholder_buttons": [], "timeline_setups": [], "unhandled_root_fields": {},
            "resolution": {"width": size, "height": size}, "elements": elements, "outliner": groups, "textures": textures, "animations": [clip]}


class Marks:
    """Collects the warning marks a pack needs. One hidden mob per size: it shows the mark and removes itself.
    With style "particles" nothing but red dust is used, for servers without ModelEngine."""

    def __init__(self, prefix="MCKitMark", style="models"):
        if style not in ("models", "particles"):
            raise KitError(f"marks must be 'models' or 'particles', not {style!r}")
        self.prefix, self.style, self.mobs, self.models = prefix, style, {}, {}

    def lines(self, hit, stay, warn) -> list[str]:
        """The skill lines that show the warning."""
        place = "@targetedLocation" if hit["shape"] == "target" else "@self"
        if self.style == "models":
            return [f"summon{{type={self.use(hit, stay, warn)};amount=1}} {place}"]
        dust = "p=dust;color=#FF3B22;size=1.1;a=1;hs=0;vs=0;s=0;y=0.15"
        again = f"repeat={max(0, stay // 5 - 1)};repeatinterval=5"
        if hit["shape"] in ("circle", "target"):
            return [f"particlering{{{dust};radius={number(r)};points={max(12, int(r * 9))};{again}}} {place}" for r in (float(hit["radius"]), float(hit["radius"]) / 2)]
        if hit["shape"] == "ring":
            return [f"particlering{{{dust};radius={number(r)};points={max(12, int(r * 9))};{again}}} @self" for r in (float(hit["radius"]), max(0.5, float(hit["radius"]) - float(hit["width"])))]
        if hit["shape"] == "cone":
            return [f"particles{{{dust};{again}}} @Cone{{a={number(hit['angle'])};r={number(hit['radius'])};p={int(20 + hit['radius'] * hit['angle'] / 12)}}}"]
        return [f"particles{{{dust.replace('hs=0;', 'hs=%s;' % number(float(hit['width']) / 4)).replace('a=1', 'a=3')};{again}}} @Line{{r=0.5}}"]

    def use(self, hit, stay: int, warn: int) -> str:
        shape = {"target": "circle", "self": "circle"}.get(hit["shape"], hit["shape"])
        if shape == "lane":
            reach, ratio = float(hit["length"]), max(4, int(round(100 * float(hit["width"]) / float(hit["length"]))))
            scale, size = reach / 3, f"{number(hit['length'])}x{number(hit['width'])}"
        else:
            reach = float(hit["radius"])
            ratio = int(round(100 * max(0.0, 1 - float(hit["width"]) / reach))) if shape == "ring" else int(round(float(hit["angle"]))) if shape == "cone" else 0
            scale, size = reach / 1.5, number(reach) + (f"_{ratio}" if ratio else "")
        name = re.sub(r"[^A-Za-z0-9_]", "_", f"{self.prefix}_{shape}_{size}_{stay}")
        model = mark_name(shape, ratio)
        self.models[model] = (shape, ratio)
        self.mobs[name] = {
            "Template": self.prefix,
            "Skills": [f"model{{mid={model};scale={number(scale)};hitbox=false;damagetint=false;showhitbox=false}} @self ~onSpawn",
                       NO_CULL,                                     # a mark lies on the floor, which counts as hidden behind blocks
                       f"state{{mid={model};s=warn;sp={number(20 / max(1, warn))};li=0;lo=0}} @self ~onSpawn",
                       f"remove{{delay={stay}}} @self ~onSpawn"]}
        return name

    def files(self, base) -> dict:
        if not self.mobs:
            return {}
        mobs = {self.prefix: {"Type": "ARMOR_STAND", "Hidden": True, "Health": 20, "Options": {
            "Invisible": True, "Marker": True, "NoGravity": True, "Invincible": True, "Collidable": False, "Silent": True,
            "PreventOtherDrops": True, "Despawn": "CHUNK", "Interactable": False}}}
        for name, mob in sorted(self.mobs.items()):
            mobs[name] = {"Template": mob["Template"], "Hidden": True, "Skills": mob["Skills"]}
        text = "# Warning marks on the ground. Each one shows its picture, waits, and removes itself, also when the boss is gone.\n"
        out = {f"{base}/Mobs/marks.yml": text + "\n".join(dump(mobs)) + "\n"}
        for model, (shape, ratio) in self.models.items():
            out[f"{base}/models/marks/{model}.bbmodel"] = json.dumps(mark_model(shape, ratio), separators=(",", ":"))
        return out


# -------------------------------------------------------------------------------------------------------------- a boss

SHAPES = ("circle", "cone", "lane", "ring", "target", "self")
NEEDS = {"circle": ("radius",), "target": ("radius",), "ring": ("radius", "width"), "cone": ("radius", "angle"), "lane": ("length", "width"), "self": ()}
EFFECTS = {
    "slow": ["potion{type=SLOWNESS;duration=40;level=1;particles=false}"],
    "blind": ["potion{type=BLINDNESS;duration=50;level=0;particles=false}"],
    "burn": ["ignite{ticks=60}"],
    "freeze": ["freeze{ticks=140}", "potion{type=SLOWNESS;duration=60;level=2;particles=false}"],
    "poison": ["potion{type=POISON;duration=80;level=0}"],
    "wither": ["potion{type=WITHER;duration=60;level=1}"],
    "weak": ["potion{type=WEAKNESS;duration=80;level=0}"],
    "heal": [], "none": [],
}


def check_boss(data, clips):
    problems = []
    for key in ("id", "name", "health", "speed", "hitbox", "skills"):
        if key not in data:
            problems.append(f"the boss file has no {key!r}")
    for skill in data.get("skills", []):
        where = skill.get("id", "?")
        for key in ("id", "clip", "length", "cooldown", "range", "hits"):
            if key not in skill:
                problems.append(f"skill {where} has no {key!r}")
        if clips and skill.get("clip") not in clips:
            close = difflib.get_close_matches(str(skill.get("clip")), clips, 1)
            problems.append(f"skill {where}: the model has no clip {skill.get('clip')!r}" + (f", did you mean {close[0]!r}?" if close else ""))
        for hit in skill.get("hits", []):
            if hit.get("shape") not in SHAPES:
                problems.append(f"skill {where}: unknown shape {hit.get('shape')!r}, use one of {', '.join(SHAPES)}")
                continue
            problems += [f"skill {where}: a {hit['shape']} needs {need!r}" for need in NEEDS[hit["shape"]] if need not in hit]
            if hit.get("at", 0) > skill.get("length", 99):
                problems.append(f"skill {where}: a hit at {hit['at']} s comes after the clip has ended ({skill['length']} s)")
            if hit.get("effect", "none") not in EFFECTS:
                problems.append(f"skill {where}: unknown effect {hit['effect']!r}, use one of {', '.join(EFFECTS)}")
    if problems:
        raise KitError("\n".join(problems))


def _bones(nodes, groups):
    """Every bone of a model. Blockbench 5 keeps the names in a list of their own."""
    for node in nodes:
        if isinstance(node, dict):
            yield {**groups.get(node.get("uuid"), {}), **node}
            yield from _bones(node.get("children", []), groups)


def blueprint(model, data) -> dict:
    """Our .bbmodel for ModelEngine: a hitbox bone (required), the head tag that takes jaw and horns along, death stays down."""
    out = json.loads(json.dumps(model))
    scale = float(data.get("scale", 1))
    wide, high = (float(v) * 16 / scale for v in data["hitbox"])
    names = {}

    def bones(nodes):
        for node in nodes:
            if isinstance(node, dict):
                names[node.get("name", "")] = node
                bones(node.get("children", []))

    bones(out["outliner"])
    for name, bone in names.items():
        if name.startswith("h_") and any(isinstance(child, dict) for child in bone["children"]):
            bone["name"] = "hi_" + name[2:]             # h_ would leave jaw, eyes and horns behind
            for clip in out.get("animations", []):
                for part in clip.get("animators", {}).values():
                    if part.get("name") == name:
                        part["name"] = bone["name"]
    if "hitbox" not in names:
        uid = lambda key: str(uuid.uuid5(uuid.NAMESPACE_URL, f"mckit/{data['id']}/{key}"))
        cube = {"name": "hitbox", "type": "cube", "uuid": uid("hitbox"), "from": [-wide / 2, 0, -wide / 2], "to": [wide / 2, high, wide / 2],
                "autouv": 0, "color": 0, "origin": [0, 0, 0], "rescale": False, "locked": False,
                "faces": {side: {"uv": [0, 0, 1, 1], "texture": 0} for side in ("north", "east", "south", "west", "up", "down")}}
        out["elements"].append(cube)
        # the height of this pivot is the eye height; without it the mob suffocates or looks at your feet
        out["outliner"].append({"name": "hitbox", "uuid": uid("hitbox bone"), "origin": [0, high * 0.85, 0], "rotation": [0, 0, 0], "color": 0,
                                "export": True, "mirror_uv": False, "isOpen": False, "locked": False, "visibility": True, "autouv": 0,
                                "children": [cube["uuid"]]})
    for thing in (*names.values(), *out["elements"], *out.get("groups", [])):
        thing.pop("visibility", None)                   # parts that wait for the second form are hidden by a line at the spawn, see boss()
    for clip in out.get("animations", []):
        if clip["name"] == "death":
            clip["loop"] = "hold"
        # a single clip holds the whole pose; without this flag ModelEngine multiplies it with idle, where all effect bones have scale 0
        clip["override"] = clip.get("loop") != "loop"
    out["name"] = data["id"]
    return out


def same_area(a, b) -> bool:
    return a["shape"] == b["shape"] and all(a.get(k) == b.get(k) for k in ("radius", "width", "length", "angle"))


def area_targeter(hit) -> str:
    """Everybody whose body touches the zone. 0.3 is half the width of a player."""
    body = 0.3
    if hit["shape"] == "circle":
        return f"@PlayersInRadius{{r={number(hit['radius'] + body)}}}"
    if hit["shape"] == "ring":
        return f"@PlayersInRing{{min={number(max(0, hit['radius'] - hit['width'] - body))};max={number(hit['radius'] + body)}}}"
    if hit["shape"] == "cone":
        return f"@LivingInCone{{a={number(hit['angle'])};r={number(hit['radius'] + body)};targetplayers=true;target=players}}"
    if hit["shape"] == "target":
        return f"@PlayersNearTargetLocations{{r={number(hit['radius'] + body)}}}"
    return f"@LivingInLine{{r={number(hit['width'] / 2 + body)};target=players}}"


def show_lines(hit) -> list[str]:
    """Particles that fill the zone, and the sound."""
    out = []
    particle = str(hit.get("particle", "")).removeprefix("minecraft:")
    shape = hit["shape"]
    if particle:
        if shape in ("circle", "target"):
            amount = int(min(70, 14 + hit["radius"] ** 2 * 0.8))
            where = "@self" if shape == "circle" else "@targetedLocation"
            out.append(f"particles{{p={particle};a={amount};hs={number(hit['radius'] / 2.2)};vs=0.15;s=0.02;y=0.3}} {where}")
        elif shape == "ring":
            middle = hit["radius"] - hit["width"] / 2
            points = int(min(60, 10 + middle * 6))
            out.append(f"particlering{{p={particle};radius={number(middle)};points={points};a=1;hs={number(hit['width'] / 4)};vs=0.15;s=0.02;y=0.3}} @self")
        elif shape == "cone":
            points = int(min(70, 10 + hit["radius"] ** 2 * hit["angle"] / 360))
            out.append(f"particles{{p={particle};a=1;hs=0.2;vs=0.15;s=0.02;y=0.3}} @Cone{{a={number(hit['angle'])};r={number(hit['radius'])};p={points}}}")
        elif shape == "lane":
            out.append(f"particles{{p={particle};a=3;hs={number(hit['width'] / 4)};vs=0.15;s=0.02;y=0.3}} @Line{{r=0.7}}")
        else:
            out.append(f"particles{{p={particle};a=24;hs=1.2;vs=1.2;s=0.02;y=2.5}} @self")
    if hit.get("sound"):
        out.append(f"sound{{s={hit['sound']};v=2.5;p=1}} " + ("@targetedLocation" if shape == "target" else "@self"))
    return out


def hurt_lines(hit) -> list[str]:
    """What the hit does to everybody it touches. The targets come from the line that calls this skill."""
    out = []
    if hit.get("damage", 0) > 0:
        out.append(f"damage{{a={number(hit['damage'])};ignoreinvulnerability=true;preventimmunity=true;preventknockback=true}}")
    push, lift = float(hit.get("push", 0)), float(hit.get("lift", 0))
    if push < 0:
        out.append(f"pull{{v={number(-push * 4)}}}")
    elif push or lift:
        out.append(f"throw{{v={number(push * 10)};vy={number(lift * 10)}}}")
    return out + EFFECTS[hit.get("effect", "none")]


def timeline(events) -> list[str]:
    """[(tick, line)] -> skill lines with the delays between them."""
    out, now = [], 0
    for tick, line in sorted(events, key=lambda e: e[0]):
        if tick > now:
            out.append(f"delay {tick - now}")
            now = tick
        out.append(line)
    return out


def second_clip(clip, clips, own=(), word="rage"):
    """The clip of the second form: walk_rage, or walk2 as in older models. attack2 is no second form if a skill uses it by itself.
    word: the boss's own ending, "phase2_clips" in his file: "burning" for walk_burning."""
    return next((c for c in (f"{clip}_{word}", f"{clip}_rage", f"{clip}2") if c in clips and c not in own), None)


def part_lines(mid, parts, visible) -> list[str]:
    """Shows or hides bones of a model, each with everything below it."""
    return [f"partvisibility{{mid={mid};pid={part};exactmatch=true;child=true;v={'true' if visible else 'false'}}} @self" for part in parts]


def boss_skill(prefix, model, skill, clips, marks: Marks, warn=1.0, pause=1.6, hold=None, own=(), word="rage") -> dict:
    """One skill of the contract -> metaskills: the cast with its warnings, and one small skill per hit. hold = seconds it stands still.
    own: clips that skills use by themselves. word: see second_clip."""
    name = f"{prefix}_{identifier(skill['id'].removeprefix('skill_'))}"
    length, lead = ticks(skill["length"]), ticks(warn)
    clip = skill["clip"]
    start = ["gcd{ticks=%d}" % (length + ticks(pause)),
             "look{headonly=false;force=true;immediately=true} @target",        # walking, it faces its path; without force a part of that can stay, and the aura holds it
             f"aura{{auraName={prefix}_Cast;duration={ticks(hold) if hold else length};components=[ - stun{{facing=false;noknockback=true}} ]}} @self"]
    play = f"state{{mid={model};s=%s;li=2;lo=4;priority={PRIORITY_SKILL}}} @self"
    if not model or not clip:
        pass                                                        # a mob without a model of its own, or without a clip for this
    elif other := second_clip(clip, clips, own, word):
        start += [play % clip + " ?!stance{s=second}", play % other + " ?stance{s=second}"]
    else:
        start.append(play % clip)
    events = [(0, line) for line in start]
    if model and (charge := skill.get("charge")) and skill["hits"]:             # light gathers on a part of the body until the first hit
        particle, first = str(charge["particle"]).removeprefix("minecraft:"), ticks(min(h["at"] for h in skill["hits"]))
        events += [(at, f"particles{{p={particle};a=5;hs=0.35;vs=0.35;s=0.01}} @modelpart{{mid={model};pid={charge['from']}}}") for at in range(4, first, 4)]
    hits = sorted(skill["hits"], key=lambda h: h["at"])
    metas, i = {}, 0
    plan = []                                                       # (first hit, warn tick, tick the mark goes away)
    while i < len(hits):
        hit, last = hits[i], i
        while last + 1 < len(hits) and hit["shape"] != "self" and same_area(hits[last + 1], hit) and ticks(hits[last + 1]["at"]) - lead <= ticks(hits[last]["at"]):
            last += 1                                               # hits on the same floor share one warning
        plan.append((hits[i:last + 1], max(1, ticks(hit["at"]) - lead)))
        i = last + 1
    for group, sign in plan:
        first = group[0]
        end = ticks(group[-1]["at"])
        zone = []                                                   # ticks counted from the moment the mark appears
        if first["shape"] != "self":
            zone += [(0, line) for line in marks.lines(first, end - sign, ticks(first["at"]) - sign)]
        for hit in group:
            at = ticks(hit["at"]) - sign
            zone += [(at, line) for line in show_lines(hit)]
            if hit.get("effect") == "heal":
                zone.append((at, "healpercent{m=0.05} @self"))
            lines = hurt_lines(hit)
            if lines and hit["shape"] != "self":
                same = next((n for n, m in metas.items() if m["Skills"] == lines), None)    # equal hits share one skill
                part = same or f"{name}_Hit{sum('_Hit' in n for n in metas) + 1}"
                metas[part] = {"Hidden": True, "Skills": lines}
                zone.append((at, f"skill{{s={part}}} {area_targeter(hit)}"))
        if first["shape"] in ("target", "lane"):                    # these need a fixed place, handed down as the inherited target
            part = f"{name}_Zone{sum('_Zone' in n for n in metas) + 1}"
            metas[part] = {"Hidden": True, "Skills": timeline(zone)}
            place = "@TargetLocation" if first["shape"] == "target" else f"@Forward{{f={number(first['length'])};lockpitch=true}}"
            events.append((sign, f"skill{{s={part}}} {place}"))
        else:
            events += [(sign + at, line) for at, line in zone]
    low, high = skill["range"]
    head = {"Cooldown": round(skill["cooldown"] + skill["length"], 2), "Conditions": ["offgcd true"]}
    if skill.get("phase", 1) > 1:
        head["Conditions"].append("stance{s=second} true")
    head["TargetConditions"] = [f"distance{{d={number(low)}to{number(high)}}} true"]
    return {name: {**head, "Skills": timeline(events)}, **metas}


def boss(data, model, lang="en", pack="MCKitBosses", marks=None, warn=1.0, health_cap=MAX_HEALTH) -> dict:
    """Files of one boss, as {path below the server folder: text}."""
    clips = {a["name"]: a for a in model.get("animations", [])}
    check_boss(data, list(clips))
    base, own = f"plugins/MythicMobs/packs/{pack}", marks is None
    marks = marks or Marks()
    prefix, mid = identifier(words(data["name"], "en")), data["id"].lower()
    name, title = words(data["name"], lang), words(data.get("title", ""), lang)
    colour, half = data.get("bar", "#E53935"), int(round(100 * float(data.get("phase2_at", 0.5))))
    change_clip, word = data.get("phase2_clip", "phase2"), data.get("phase2_clips", "rage")
    second = change_clip in clips
    bones = {b.get("name") for b in _bones(model.get("outliner", []), {g["uuid"]: g for g in model.get("groups", [])})}
    if strange := [p for p in (*data.get("phase2_show", ()), *data.get("phase2_hide", ())) if p not in bones]:
        raise KitError(f"{mid}: the model has no bone called {', '.join(strange)}, but phase2_show or phase2_hide names it")
    skills, chances = {}, []
    for skill in data["skills"]:
        skills.update(boss_skill(prefix, mid, skill, clips, marks, warn, own={s["clip"] for s in data["skills"]}, word=word))
        weight = (1 + skill["cooldown"] / 10) * (2 if skill.get("phase", 1) > 1 else 1)
        chances.append(f"{prefix}_{identifier(skill['id'].removeprefix('skill_'))} {number(weight)}")
    # nobody can hurt the boss while it arrives or changes; the clink tells players why their hits do nothing
    stand = ("aura{auraName=%s_Hold;duration=%d;components=[ - stun{facing=false;noknockback=true}"
             " - ondamaged{cancelevent=true;onhit=[ - sound{s=minecraft:item.shield.block;v=0.6;p=1.4} @self ]} ]} @self")
    enter = ticks(clips["spawn"]["length"]) if "spawn" in clips else 20
    skills[f"{prefix}_Enter"] = {"Skills": [
        "gcd{ticks=%d}" % (enter + 10), stand % (prefix, enter)]}
    if second:
        change = ticks(clips[change_clip]["length"])
        lines = ["setstance{s=second} @self", "gcd{ticks=%d}" % (change + 10), stand % (prefix, change),
                 *part_lines(mid, data.get("phase2_show", ()), True),
                 f"state{{mid={mid};s={change_clip};li=2;lo=4;priority={PRIORITY_SKILL + 10}}} @self",
                 "sound{s=minecraft:entity.warden.emerge;v=2.5;p=0.8} @self"]
        lines += [f"defaultstate{{mid={mid};t={kind};s={other};li=4;lo=4}} @self" for kind in ("idle", "walk") if (other := second_clip(kind, clips, word=word))]
        if gone := part_lines(mid, data.get("phase2_hide", ()), False):
            lines += [f"delay {change}", *gone]                                 # until then they are part of the show
        skills[f"{prefix}_SecondForm"] = {"Conditions": ["offgcd true", "stance{s=second} false"], "Skills": lines}
    if "hurt" in clips:
        play = f"state{{mid={mid};s=%s;li=1;lo=3;priority={PRIORITY_SKILL - 10}}} @self"
        other = second_clip("hurt", clips, word=word)
        lines = [play % "hurt" + " ?!stance{s=second}", play % other + " ?stance{s=second}"] if other else [play % "hurt"]
        skills[f"{prefix}_Hurt"] = {"Cooldown": 1.5, "Conditions": ["offgcd true"], "Skills": lines}
    health = float(data["health"])
    near = data["hitbox"][0] / 2 + 2
    trigger = [f"model{{mid={mid};scale={number(data.get('scale', 1))};usestatemachine=true;damagetint=true;radius=96}} @self ~onSpawn", NO_CULL,
               "bodyrotation{playermode=true} @self ~onSpawn", *(f"{line} ~onSpawn" for line in part_lines(mid, data.get("phase2_show", ()), False)),
               f"skill{{s={prefix}_Enter}} @self ~onSpawn",
               f"randomskill{{skills={','.join(chances)}}} @target ~onTimer:10"]
    if second:
        trigger.append(f"skill{{s={prefix}_SecondForm}} @self ~onTimer:5 <{half}%")
    if "hurt" in clips:
        trigger.append(f"skill{{s={prefix}_Hurt}} @self ~onDamaged")
    trigger += ["sound{s=minecraft:entity.wither.death;v=2;p=0.7} @self ~onDeath", "particles{p=explosion;a=12;hs=1.5;vs=1;y=1.5} @self ~onDeath"]
    mob = {
        "Type": "IRON_GOLEM", "Display": f"<{colour}>{name}", "Health": min(health, health_cap), "Damage": 0, "Faction": "mckit_boss",
        "BossBar": {"Enabled": True, "Title": f"<{colour}><bold>{name}</bold> <gray>{title}".rstrip(), "Range": 48, "Color": bar_colour(colour),
                    "Style": "SEGMENTED_10", "CreateFog": False, "DarkenSky": False, "PlayMusic": False},
        "Options": {"MovementSpeed": float(data["speed"]), "FollowRange": 48, "KnockbackResistance": 1, "MaxCombatDistance": 40, "NoDamageTicks": 5,
                    "Despawn": "CHUNK", "PreventOtherDrops": True, "PreventRandomEquipment": True, "PreventLeashing": True, "Silent": True, "ShowHealth": False,
                    "AlwaysShowName": False},
        "AIGoalSelectors": ["clear", f"movewithindistanceoftarget{{speed=1;minrange={number(near)};maxrange=48}}", "lookattarget"],
        "AITargetSelectors": ["clear", "attacker", "players"],
        "Drops": [f"{prefix}_Loot"],
        "DropOptions": {"DropMethod": "FANCY", "PerPlayerDrops": True, "Lootsplosion": True, "HologramItemNames": True, "RequiredDamagePercent": 0.05},
        "Skills": trigger}
    note = ""
    if health > health_cap:
        note = (f"# This boss is meant to have {number(health)} health. The game stops at {health_cap}: raise attribute.maxHealth.max in spigot.yml,\n"
                "# restart, then change Health below.\n")
    item = f"{prefix}_Core"
    files = {
        f"{base}/Mobs/{mid}.yml": f"# {words(data['name'], 'en')}: /mm mobs spawn {prefix}\n{note}" + "\n".join(dump({prefix: mob})) + "\n",
        f"{base}/Skills/{mid}.yml": "# Order of a cast: turn, lock, clip, mark on the ground, one second later the hit.\n" + "\n".join(dump(skills)) + "\n",
        f"{base}/DropTables/{mid}.yml": "\n".join(dump({f"{prefix}_Loot": {"Drops": [
            f"exp {int(health / 2)} 1", f"{item} 1 1", "DIAMOND 2to5 1", "GOLDEN_APPLE 1to2 0.6", "NETHERITE_SCRAP 1 0.25"]}})) + "\n",
        f"{base}/Items/{mid}.yml": "\n".join(dump({item: {
            "Id": "NETHER_STAR", "Display": f"<{colour}>" + ("Lõi " if lang == "vi" else "Core of ") + name,
            "Lore": ["<gray>" + ("Chiến lợi phẩm từ " + title if lang == "vi" else "Taken from " + title)] if title else [],
            "Options": {"Glint": False}}})) + "\n",
        f"{base}/models/{mid}.bbmodel": json.dumps(blueprint(model, data), separators=(",", ":"), ensure_ascii=False),
    }
    if own:
        files.update(marks.files(base))
        files[f"{base}/packinfo.yml"] = pack_info(pack, "Bosses made with MCKit")
    return files


def pack_info(name, about, icon="NETHER_STAR") -> str:
    return "\n".join(dump({"Name": name, "Version": "1.0.0", "Author": "MCKit", "Icon": icon, "Description": [about]})) + "\n"


# ----------------------------------------------------------------------------------------- mobs, skills, drops, spawners

MOB_BASES = {"melee": ["clear", "float", "meleeattack{speed=1.1}", "randomstroll", "lookatplayers"],
             "ranged": ["clear", "float", "movewithindistanceoftarget{speed=1;minrange=7;maxrange=24}", "lookattarget", "randomstroll"],
             "still": ["clear", "lookattarget"], "peaceful": ["clear", "float", "panic", "randomstroll", "lookatplayers"]}
SKILL_KINDS = ("bite", "slam", "breath", "charge", "bolt", "blink", "call", "mend", "rage", "burst")
KIND_KEYS = {"kind", "id", "damage", "effect", "cooldown", "range", "radius", "angle", "length", "width", "wind_up", "push", "lift", "particle", "sound",
             "chance", "speed", "mob", "amount", "limit", "share", "below", "clip", "strikes"}


def plain_skill(mob, spec, taken, marks, mid=None, clips=(), own=()) -> tuple[dict, str]:
    """One line of the description -> metaskills and the line for the mob."""
    kind = spec.get("kind")
    if kind not in SKILL_KINDS:
        close = difflib.get_close_matches(str(kind), SKILL_KINDS, 1)
        raise KitError(f"{mob}: unknown skill kind {kind!r}" + (f", did you mean {close[0]!r}?" if close else f", use one of {', '.join(SKILL_KINDS)}"))
    for key in set(spec) - KIND_KEYS:
        close = difflib.get_close_matches(key, KIND_KEYS, 1)
        raise KitError(f"{mob}, {kind}: unknown key {key!r}" + (f", did you mean {close[0]!r}?" if close else ""))
    name = f"{mob}_{identifier(spec.get('id', kind))}"
    if "id" not in spec:
        name += next(tail for tail in ("", *map(str, range(2, 99))) if name + tail not in taken)
    damage, effect = float(spec.get("damage", 4)), spec.get("effect", "none")
    if effect not in EFFECTS:
        raise KitError(f"{mob}, {kind}: unknown effect {effect!r}, use one of {', '.join(EFFECTS)}")
    cooldown, wind = float(spec.get("cooldown", 8)), float(spec.get("wind_up", 0.8))
    particle = str(spec.get("particle", "crit")).removeprefix("minecraft:")
    if kind in ("slam", "breath", "charge"):
        area = {"slam": {"shape": "circle", "radius": spec.get("radius", 4)},
                "breath": {"shape": "cone", "radius": spec.get("radius", 7), "angle": spec.get("angle", 60)},
                "charge": {"shape": "lane", "length": spec.get("length", 8), "width": spec.get("width", 2.4)}}[kind]
        strikes = int(spec.get("strikes", 3 if kind == "breath" else 1))
        hits = [{**area, "at": wind + 0.4 * i, "damage": damage, "push": spec.get("push", 0.2 if kind == "breath" else 0.7), "lift": spec.get("lift", 0.3 if kind != "breath" else 0),
                 "effect": effect, "particle": particle, "sound": spec.get("sound", {"slam": "minecraft:entity.generic.explode", "breath": "minecraft:entity.blaze.shoot",
                                                                                      "charge": "minecraft:entity.ravager.attack"}[kind])} for i in range(strikes)]
        far = area.get("length", area.get("radius"))
        skill = {"id": name[len(mob) + 1:], "clip": spec.get("clip", ""), "length": hits[-1]["at"] + 0.4, "cooldown": cooldown, "range": spec.get("range", [0, far]), "hits": hits}
        metas = boss_skill(mob, mid, skill, clips, marks, warn=wind, pause=0.8, hold=wind if kind == "charge" else None, own=own)
        if kind == "charge":                              # the run itself: free again and pushed forward on the tick of the hit
            metas[f"{name}_Zone1"]["Skills"].append("lunge{v=%s;vy=2} @self" % number(float(area["length"]) * 1.6))
        return metas, f"skill{{s={name}}} @target ~onTimer:20"
    ready = {"Cooldown": cooldown}
    low, high = spec.get("range", [0, 16])
    aim = {**ready, "Conditions": ["offgcd true"], "TargetConditions": [f"distance{{d={number(low)}to{number(high)}}} true"]}
    if kind == "bite":
        lines = ([f"damage{{a={number(damage)};ignoreinvulnerability=true}}"] if damage else []) + EFFECTS[effect]
        lines.append(f"particles{{p={particle};a=8;hs=0.3;vs=0.4;s=0.02;y=1}}")
        return {name: {**ready, "Skills": lines}}, f"skill{{s={name}}} @trigger ~onAttack {number(spec.get('chance', 1))}"
    if kind == "bolt":
        shot = (f"projectile{{onTick=[ - particles{{p={particle};a=3;hs=0.06;vs=0.06;s=0}} @origin ];onHit={name}_Hit;v={number(spec.get('speed', 14))};i=1;hr=0.7;vr=0.9;"
                f"mr={number(high + 4)};startyoffset=1.3;targetyoffset=1}} @targetlocation")
        sound = spec.get("sound", "minecraft:entity.blaze.shoot")
        return {name: {**aim, "Skills": ["gcd{ticks=%d}" % ticks(wind + 0.6), "look{headonly=false} @target", f"particles{{p={particle};a=12;hs=0.4;vs=0.4;s=0.02;y=1.4}} @self",
                                         f"delay {ticks(wind)}", f"sound{{s={sound};v=1;p=1}} @self", shot]},
                f"{name}_Hit": {"Hidden": True, "Skills": [f"damage{{a={number(damage)}}}", *EFFECTS[effect]]}}, f"skill{{s={name}}} @target ~onTimer:20"
    if kind == "blink":
        return {name: {**aim, "Skills": ["gcd{ticks=20}", "particles{p=portal;a=30;hs=0.4;vs=0.8;s=0.1;y=1} @self", "sound{s=minecraft:entity.enderman.teleport;v=1;p=1} @self",
                                         "teleport{spreadh=2;spreadv=0} @target", "look{headonly=false} @target"]}}, f"skill{{s={name}}} @target ~onTimer:20"
    if kind == "call":
        if not spec.get("mob"):
            raise KitError(f"{mob}, call: say which mob it calls, for example \"mob\": \"ZOMBIE\"")
        limit = int(spec.get("limit", 4))
        return {name: {**ready, "Conditions": [f"mobsinradius{{types={spec['mob']};a=<{limit};r=24}} true"], "Skills": [
            "sound{s=minecraft:entity.evoker.prepare_summon;v=1;p=1} @self", f"delay {ticks(wind)}",
            f"summon{{type={spec['mob']};amount={int(spec.get('amount', 2))};radius=4;onsurface=true}} @self"]}}, f"skill{{s={name}}} @self ~onTimer:40"
    if kind == "mend":
        share = float(spec.get("share", 0.2))
        return {name: {**ready, "Skills": ["particles{p=heart;a=8;hs=0.6;vs=0.6;s=0;y=1.5} @self", f"healpercent{{m={number(share)}}} @self"]}}, \
            f"skill{{s={name}}} @self ~onTimer:40 <{int(spec.get('below', 50))}%"
    if kind == "rage":
        return {name: {"Conditions": ["stance{s=rage} false"], "Skills": ["setstance{s=rage} @self", f"setspeed{{s={number(spec.get('speed', 1.4))}}} @self",
                                                                          "sound{s=minecraft:entity.ravager.roar;v=1.2;p=1.1} @self", "particles{p=angry_villager;a=10;hs=0.5;vs=0.6;s=0;y=1.6} @self"]}}, \
            f"skill{{s={name}}} @self ~onTimer:20 <{int(spec.get('below', 35))}%"
    lines = [f"particles{{p={spec.get('particle', 'explosion')};a=10;hs=1;vs=0.6;s=0.02;y=0.6}} @self", f"sound{{s={spec.get('sound', 'minecraft:entity.generic.explode')};v=1.5;p=1.2}} @self",
             f"skill{{s={name}_Hit}} @PlayersInRadius{{r={number(float(spec.get('radius', 3)) + 0.3)}}}"]
    return {name: {"Skills": lines}, f"{name}_Hit": {"Hidden": True, "Skills": hurt_lines({"damage": damage, "push": spec.get("push", 0.6), "lift": spec.get("lift", 0.4), "effect": effect})}}, \
        f"skill{{s={name}}} @self ~onDeath"


MOB_SPEC_KEYS = {"id", "name", "base", "health", "damage", "speed", "armor", "fight", "model", "scale", "skills", "drops", "exp", "equipment", "spawn", "spawner", "follow", "bar",
                 "faction", "level", "options", "knockback_resistance"}


def mobs(spec, lang="en", models=None) -> dict:
    """Files for mobs, skills, items, drop tables, spawners and natural spawns from one short description."""
    pack = identifier(spec.get("pack", "MCKitMobs"))
    style = spec.get("marks") or ("models" if any(m.get("model") for m in spec.get("mobs", [])) else "particles")
    base, marks = f"plugins/MythicMobs/packs/{pack}", Marks(f"{pack}Mark", style)
    out_mobs, out_skills, tables, spawners, natural = {}, {}, dict(spec.get("tables", {})), {}, {}
    for entry in spec.get("mobs", []):
        for key in set(entry) - MOB_SPEC_KEYS:
            close = difflib.get_close_matches(key, MOB_SPEC_KEYS, 1)
            raise KitError(f"mob {entry.get('id')}: unknown key {key!r}" + (f", did you mean {close[0]!r}?" if close else ""))
        if "id" not in entry:
            raise KitError("a mob has no 'id'")
        mob = identifier(entry["id"])
        fight = entry.get("fight", "melee")
        if fight not in MOB_BASES:
            raise KitError(f"mob {mob}: fight must be one of {', '.join(MOB_BASES)}")
        mid = entry.get("model")
        clips = (models or {}).get(mid, ())
        options = {"MovementSpeed": float(entry.get("speed", 0.23)), "FollowRange": int(entry.get("follow", 24)), "PreventOtherDrops": True, "PreventRandomEquipment": True,
                   "PreventSunburn": True, "Despawn": True, "Silent": bool(mid)}
        if entry.get("knockback_resistance"):
            options["KnockbackResistance"] = entry["knockback_resistance"]
        options.update(entry.get("options", {}))
        body = {"Type": str(entry.get("base", "ZOMBIE")).upper(), "Display": words(entry.get("name", entry["id"]), lang), "Health": entry.get("health", 20),
                "Damage": entry.get("damage", 3)}
        if entry.get("armor"):
            body["Armor"] = entry["armor"]
        if entry.get("faction"):
            body["Faction"] = entry["faction"]
        if entry.get("level"):
            body["LevelModifiers"] = [f"{k} {v}" for k, v in entry["level"].items()]
        if entry.get("bar"):
            body["BossBar"] = {"Enabled": True, "Title": body["Display"], "Range": 32, "Color": bar_colour(entry["bar"]), "Style": "SOLID"}
        body["Options"] = options
        body["AIGoalSelectors"] = MOB_BASES[fight]
        body["AITargetSelectors"] = ["clear"] if fight == "peaceful" else ["clear", "attacker", "players"]
        if entry.get("equipment"):
            body["Equipment"] = list(entry["equipment"])
        lines = []
        if mid:
            lines.append(f"model{{mid={mid};scale={number(entry.get('scale', 1))};usestatemachine=true}} @self ~onSpawn")
        for skill in entry.get("skills", []):
            metas, line = plain_skill(mob, skill, out_skills, marks, mid, clips, {s.get("clip") for s in entry["skills"]})
            for name in metas:
                if name in out_skills:
                    raise KitError(f"mob {mob}: two skills are called {name}, give one of them an 'id'")
            out_skills.update(metas)
            lines.append(line)
        drops = list(entry.get("drops", []))
        if entry.get("exp"):
            drops.insert(0, f"exp {entry['exp']} 1")
        if drops:
            tables[f"{mob}_Loot"] = {"Drops": drops}
            body["Drops"] = [f"{mob}_Loot"]
        if lines:
            body["Skills"] = lines
        out_mobs[mob] = body
        if entry.get("spawner"):
            s = entry["spawner"]
            x, y, z = s["at"]
            spawners[f"{pack}_{mob}"] = {"MobName": mob, "World": s.get("world", "world"), "SpawnerGroup": pack, "X": x, "Y": y, "Z": z, "Radius": s.get("radius", 5), "RadiusY": 1,
                                         "UseTimer": True, "MaxMobs": s.get("max", 3), "MobLevel": 1, "MobsPerSpawn": s.get("each", 1), "Cooldown": s.get("every", 30), "Warmup": 0,
                                         "CheckForPlayers": True, "ActivationRange": s.get("wake", 32), "LeashRange": s.get("leash", 28), "HealOnLeash": True, "ShowFlames": False}
        if entry.get("spawn"):
            s = entry["spawn"]
            body = {"Type": mob, "Action": s.get("action", "REPLACE").upper(), "Chance": s.get("chance", 0.05), "Priority": s.get("priority", 1)}
            if s.get("worlds"):
                body["Worlds"] = ",".join(s["worlds"])
            if s.get("biomes"):
                body["Biomes"] = ",".join(s["biomes"])
            if "night" in s:
                body["Conditions"] = [f"night {'true' if s['night'] else 'false'}"]
            natural[f"{pack}_{mob}_Natural"] = body
    files = {f"{base}/packinfo.yml": pack_info(pack, words(spec.get("about", "Made with MCKit"), lang), spec.get("icon", "BONE"))}
    for folder, content in (("Mobs", out_mobs), ("Skills", out_skills), ("DropTables", tables), ("RandomSpawns", natural), ("Items", mythic_items(spec.get("items", {}), lang))):
        if content:
            files[f"{base}/{folder}/{pack.lower()}.yml"] = "\n".join(dump(content)) + "\n"
    for name, body in spawners.items():                    # the plugin rewrites spawner files while it runs, so each gets its own
        files[f"{base}/Spawners/{name}.yml"] = "\n".join(dump({name: body})) + "\n"
    files.update(marks.files(base))
    return files


def mythic_items(items, lang) -> dict:
    out = {}
    for name, item in items.items():
        body = {"Id": str(item.get("material", "PAPER")).upper(), "Display": words(item.get("name", name), lang)}
        if item.get("lore"):
            body["Lore"] = [words(line, lang) for line in item["lore"]]
        options = dict(item.get("options", {}))
        if item.get("model"):
            options["ItemModel"] = item["model"]
        if options:
            body["Options"] = options
        out[identifier(name) if " " in name else name] = body
    return out


# ------------------------------------------------------------------------------------------------ items, furniture, blocks

ITEM_KEYS = {"id", "name", "material", "type", "model", "tier", "stats", "abilities", "set", "gems", "gem_colour", "lore", "recipe", "station", "unbreakable", "upgrade", "level"}


class Pack:
    """The item models of a resource pack: a folder or zip with assets/<namespace>/items/<name>.json, as pack_kit.py writes it."""

    def __init__(self, path=None):
        self.models, self.textures, self.path = {}, set(), path
        if not path:
            return
        path = Path(path)
        if not path.exists():
            raise KitError(f"there is no pack at {path}")
        names = self._names(path)
        for name in names:
            m = re.search(r"assets/([a-z0-9_.-]+)/items/(.+)\.json$", name)
            if m:
                self.models[f"{m[1]}:{m[2]}"] = name
            m = re.search(r"assets/([a-z0-9_.-]+)/textures/(.+)\.png$", name)
            if m:
                self.textures.add(f"{m[1]}:{m[2]}")
        if not self.models:
            raise KitError(f"{path.name} has no assets/<namespace>/items/*.json: this is not a pack with item models (1.21.4 or newer)")

    @staticmethod
    def _names(path):
        if path.is_file():
            import zipfile
            with zipfile.ZipFile(path) as z:
                return z.namelist()
        return [p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()]

    def need(self, model, where) -> str:
        """The full id of an item model; a name without a namespace is looked up."""
        if not self.path or model in self.models:
            return model
        same = [m for m in self.models if m.split(":")[1] == model or m.split(":")[1].split("/")[-1] == model]
        if len(same) == 1:
            return same[0]
        close = difflib.get_close_matches(model, self.models, 1, 0.5)
        raise KitError(f"{where}: the pack has no item model {model!r}" + (f", did you mean {close[0]!r}?" if close else ""))


def stat_value(value):
    """[10, 14] -> a range that is rolled for every item, 12 -> always 12, {"base": .., "scale": ..} -> grows with the level."""
    return {"min": value[0], "max": value[1]} if isinstance(value, list) else value


PLAYER_KINDS = ("nova", "wave", "bolt", "dash", "heal")


def player_skills(spec) -> dict:
    """Mythic skills for items: the player casts them, mobs are hit, other players are not."""
    out = {}
    for name, body in spec.get("skills", {}).items():
        kind, damage, effect = body.get("kind"), number(body.get("damage", 6)), EFFECTS.get(body.get("effect", "none"))
        if kind not in PLAYER_KINDS:
            raise KitError(f"skill {name}: kind must be one of {', '.join(PLAYER_KINDS)}")
        if effect is None:
            raise KitError(f"skill {name}: unknown effect {body['effect']!r}, use one of {', '.join(EFFECTS)}")
        particle, reach = str(body.get("particle", "crit")).removeprefix("minecraft:"), float(body.get("radius", 5))
        noise = f"sound{{s={body.get('sound', 'minecraft:entity.player.attack.sweep')};v=1;p=1}} @self"
        hit = {"Hidden": True, "Skills": [f"damage{{a={damage}}}", *effect]}
        if kind == "nova":
            lines = [noise, *(f"particlering{{p={particle};radius={number(reach * k / 3)};points={int(8 + reach * 3 * k)};a=1;hs=0.05;vs=0.1;s=0.02;y=0.4;delay={k * 2 - 2}}} @self" for k in (1, 2, 3)),
                     "delay 3", f"skill{{s={name}_Hit}} @EntitiesInRadius{{r={number(reach)};ignore=players}}"]
        elif kind == "wave":
            angle = body.get("angle", 70)
            lines = [noise]
            for k in (1, 2, 3):
                lines += ([] if k == 1 else ["delay 3"]) + [f"particles{{p={particle};a=2;hs=0.2;vs=0.15;s=0.02;y=0.4}} @Cone{{a={number(angle)};r={number(reach * k / 3)};p={int(6 + reach * 2 * k)}}}"]
            lines.append(f"skill{{s={name}_Hit}} @LivingInCone{{a={number(angle)};r={number(reach)};ignore=players}}")
        elif kind == "bolt":
            lines = [noise, f"projectile{{onTick=[ - particles{{p={particle};a=4;hs=0.06;vs=0.06;s=0}} @origin ];onHit={name}_Hit;v={number(body.get('speed', 24))};i=1;hr=0.7;vr=0.7;"
                            f"mr={number(body.get('range', 24))};hitplayers=false;hitnonplayers=true;startyoffset=1.4}} @targetlocation"]
        elif kind == "dash":
            lines = [noise, f"particles{{p={particle};a=16;hs=0.4;vs=0.5;s=0.05;y=1}} @self", f"lunge{{v={number(body.get('speed', 14))};vy=3}} @self", "delay 4",
                     f"skill{{s={name}_Hit}} @EntitiesInRadius{{r={number(body.get('radius', 2.5))};ignore=players}}"]
        else:
            lines, hit = [noise, f"particles{{p={str(body.get('particle', 'heart'))};a=8;hs=0.5;vs=0.6;s=0;y=1}} @self", f"heal{{a={number(body.get('amount', 6))}}} @self"], None
        out[name] = {"Skills": lines}
        if hit:
            out[f"{name}_Hit"] = hit
    if not out:
        return {}
    base = f"plugins/MythicMobs/packs/{identifier(spec.get('pack', 'MCKitItems'))}"
    return {f"{base}/packinfo.yml": pack_info(identifier(spec.get("pack", "MCKitItems")), "Items made with MCKit", "PAPER"), f"{base}/Skills/items.yml": "\n".join(dump(out)) + "\n"}


def mmoitems(spec, pack: Pack, lang="en") -> dict:
    """plugins/MMOItems/... and the MythicLib skills. The plugin keeps many items in one file: use `install`, it adds to files that exist."""
    ref, out, skills = reference(), {}, {}
    by_type: dict = {}
    known = set(ref["mmoitems"]["stats"])
    for item in spec.get("items", []):
        where = f"item {item.get('id', '?')}"
        for key in set(item) - ITEM_KEYS:
            close = difflib.get_close_matches(key, ITEM_KEYS, 1)
            raise KitError(f"{where}: unknown key {key!r}" + (f", did you mean {close[0]!r}?" if close else ""))
        kind = str(item.get("type", "MISCELLANEOUS")).upper()
        base = {"material": str(item.get("material", "PAPER")).upper(), "name": words(item.get("name", item["id"]), lang)}
        if item.get("model"):
            base["model"] = pack.need(item["model"], where)          # the stat is called model; item-model is refused
        if item.get("tier"):
            base["tier"] = item["tier"]
        if item.get("level"):
            base["required-level"] = item["level"]
        for stat, value in item.get("stats", {}).items():
            if stat not in known:
                close = difflib.get_close_matches(stat, known, 1)
                raise KitError(f"{where}: MMOItems has no stat {stat!r}" + (f", did you mean {close[0]!r}?" if close else ""))
            base[stat] = stat_value(value)
        if item.get("lore"):
            base["lore"] = [words(line, lang) for line in item["lore"]]
        if item.get("set"):
            base["set"] = item["set"]
        if item.get("gems"):
            base["gem-sockets"] = list(item["gems"])
        if item.get("gem_colour"):
            base["gem-color"] = item["gem_colour"]
        if item.get("unbreakable"):
            base["unbreakable"] = True
        if item.get("upgrade"):
            base["upgrade"] = {"template": item["upgrade"], "workbench": False, "max": 10, "success": 80, "destroy": False}
        for i, ability in enumerate(item.get("abilities", [])):
            use = str(ability.get("use", "RIGHT_CLICK")).upper()
            if use not in ref["mmoitems"]["triggers"]:
                close = difflib.get_close_matches(use, ref["mmoitems"]["triggers"], 1)
                raise KitError(f"{where}: unknown use {use!r}" + (f", did you mean {close[0]!r}?" if close else ""))
            name = ability["skill"]
            if name.upper() not in ref["mmoitems"]["skills"]:            # a Mythic skill: MythicLib has to know it under an own name
                key = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()
                skills[key] = {"source": f"mythicmobs:{name}", "name": words(ability.get("name", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)), lang),
                               "lore": ["&7{cooldown}s"], "icon": ability.get("icon", "BLAZE_POWDER"),
                               "parameters": {"cooldown": {"name": "Cooldown", "item": float(ability.get("cooldown", 8))}}}
                name = key
            entry = {"type": name.upper(), "mode": use, "cooldown": float(ability.get("cooldown", 8))}
            entry.update({k: v for k, v in ability.items() if k not in ("use", "skill", "cooldown", "name", "icon")})
            base.setdefault("ability", {})[f"ability-{i + 1}"] = entry
        if item.get("recipe"):
            base["crafting"] = {"shaped": {"1": {"input": ["|".join(ingredient(c) for c in row) for row in shaped(item["recipe"], where)]}}}
        by_type.setdefault(kind, {})[item["id"].upper().replace("-", "_")] = {"base": base}
    root = "plugins/MMOItems"
    for kind, items in by_type.items():
        out[f"{root}/item/{kind.lower()}.yml"] = items
    if spec.get("types"):
        out[f"{root}/item-types.yml"] = {k.upper(): item_type(k, v, lang) for k, v in spec["types"].items()}
    if spec.get("tiers"):
        out[f"{root}/item-tiers.yml"] = {k.upper(): {"name": words(v.get("name", k), lang), "unidentification": {"name": k.title(), "range": 6, "prefix": v.get("prefix", "&7")},
                                                     "item-glow": {"hint": True, "color": v.get("glow", "WHITE")},
                                                     "generation": {"chance": v.get("chance", 0.1), "capacity": {"base": v.get("capacity", 8), "scale": 0.1, "spread": 0.1, "max-spread": 0.3}}}
                                         for k, v in spec["tiers"].items()}
    if spec.get("sets"):
        out[f"{root}/item-sets.yml"] = {k.upper(): {"name": words(v.get("name", k), lang), "bonuses": {str(n): b for n, b in v["bonuses"].items()},
                                                    "lore-tag": [words(line, lang) for line in v.get("lore", [])]} for k, v in spec["sets"].items()}
    if spec.get("upgrades"):
        out[f"{root}/upgrade-templates.yml"] = spec["upgrades"]
    text = {name: "\n".join(dump(tree)) + "\n" for name, tree in out.items()}
    text.update(player_skills(spec))
    if skills:
        text[f"plugins/MythicLib/skill/{identifier(spec.get('pack', 'mckit')).lower()}.yml"] = "\n".join(dump(skills)) + "\n"
    for name, station in spec.get("stations", {}).items():
        text[f"{root}/crafting-stations/{name}.yml"] = "\n".join(dump({
            "name": words(station.get("name", name), lang), "max-queue-size": 7,
            "recipes": {key: {"output": station_item(r["output"]), "crafting-time": r.get("seconds", 0),
                              **({"conditions": [f"level{{level={r['level']}}}"]} if r.get("level") else {}),
                              "ingredients": [station_item(i) for i in r["ingredients"]]} for key, r in station["recipes"].items()},
            **station_layout(words(station.get("name", name), lang), lang)})) + "\n"
    return text


def item_type(name, spec, lang) -> dict:
    """An own item type. Without the section `unident-item` MMOItems refuses the type ("Config cannot be null")."""
    title = words(spec.get("name", name), lang)
    hidden = {"en": ("Unidentified", "&7Nobody knows yet what it can do."), "vi": ("Chưa giám định:", "&7Chưa ai biết nó làm được gì.")}
    first, line = hidden.get(lang, hidden["en"])
    return {"display": spec.get("icon", "IRON_SWORD") + ":0", "name": title, "parent": spec.get("parent", "SWORD").upper(),
            "unident-item": {"name": f"&f#prefix#{first} {title}", "lore": [line, "{tier}&7#prefix##tier#", "{range}&7Lv. &f#range#"]}}


STATION_TEXTS = {
    "en": {"prev": "&ePrevious page", "next": "&eNext page", "earlier": "&eEarlier", "later": "&eLater", "wait": "&f{name}", "ready": "&aReady: click to take it", "left": "&7Done in &f{time_left}",
           "cancel": "&cClick to cancel", "free": "&8Free place", "need": "&7You need", "if": "&7Only with", "time": "&7Takes &f{crafting_time}", "go": "&aClick to craft &8- &7right click to look first",
           "upgrade": "&aClick to improve it", "none": "&8Nothing here", "ok": "&aCraft it", "back": "&eBack", "look": "Recipe"},
    "vi": {"prev": "&eTrang trước", "next": "&eTrang sau", "earlier": "&eLùi lại", "later": "&eTới nữa", "wait": "&f{name}", "ready": "&aXong rồi: bấm để lấy", "left": "&7Còn &f{time_left}",
           "cancel": "&cBấm để hủy", "free": "&8Chỗ trống", "need": "&7Nguyên liệu", "if": "&7Yêu cầu", "time": "&7Mất &f{crafting_time}", "go": "&aBấm để chế tạo &8- &7chuột phải để xem trước",
           "upgrade": "&aBấm để nâng cấp", "none": "&8Không có gì", "ok": "&aChế tạo", "back": "&eQuay lại", "look": "Công thức"}}


def station_layout(title, lang) -> dict:
    """The two windows of a crafting station. 6.10.1 has no built-in layout any more: a station without them does not load."""
    t = STATION_TEXTS.get(lang, STATION_TEXTS["en"])
    pane = "BLACK_STAINED_GLASS_PANE"
    turn = lambda name, slot: {"item": "SPECTRAL_ARROW", "name": name, "slots": [slot], "click_sound": "UI_BUTTON_CLICK", "hide_if_no_page": True, "no_page": {"item": "AIR"}}
    craft = ["{conditions}" + t["if"], "{ingredients}" + t["need"], "{crafting_time}" + t["time"], "{lore}", "", t["go"]]
    window = {"name": title + " ({page}/{max_page})", "slots": 45, "enable_right_click_preview": True, "force_preview_on_click": False,
              "sound": {k: "ENTITY_EXPERIENCE_ORB_PICKUP" for k in ("craft", "upgrade", "queue_cancel", "queue_claim", "queue_add")},
              "items": {"previous_page": turn(t["prev"], 9), "next_page": turn(t["next"], 17),
                        "previous_queue_item": {"item": "ARROW", "function": "previous_queue_item", "name": t["earlier"], "slots": [36]},
                        "next_queue_item": {"item": "ARROW", "function": "next_queue_item", "name": t["later"], "slots": [44]},
                        "queued_item": {"slots": list(range(37, 44)), "existing": {"name": t["wait"], "delay_format": "smhdMy", "lore": ["{ready}" + t["ready"], "{queue}" + t["left"], "{queue}" + t["cancel"]]},
                                        "none": {"item": pane, "name": t["free"]}},
                        "recipe": {"function": "recipe", "slots": [*range(10, 17), *range(19, 26)], "delay_format": "smhdMy",
                                   "craft": {"name": "&f{name}", "name_multiple": "&f{amount}x {name}", "lore": craft},
                                   "upgrade": {"name": "&f{name}", "lore": [*craft[:2], "{lore}", "", t["upgrade"]]}, "none": {"item": "AIR", "name": t["none"]}}}}
    look = {"name": t["look"], "slots": 45, "items": {
        "confirm": {"item": "LIME_DYE", "name": t["ok"], "slots": [33]}, "back": {"item": "ARROW", "name": t["back"], "slots": [36]}, "preview_output": {"slots": [24]},
        "recipe": {"slots": [15], "material": "PAPER", "remove_lore_lines": 2}, "ingredient": {"slots": [10, 11, 12, 19, 20, 21, 28, 29, 30], "none": {"material": "AIR"}}}}
    return {"gui-layout": window, "preview-gui-layout": look}


def station_item(text) -> str:
    """'SWORD.FROSTFANG' or 'STICK 4' -> the brace form of crafting stations."""
    name, _, amount = str(text).partition(" ")
    more = f",amount={int(amount)}" if amount else ""
    if "." in name:
        kind, item = name.split(".")
        return f"mmoitem{{type={kind.upper()},id={item.upper()}{more}}}"
    if ":" in name:
        plugin, item = name.split(":")
        return f"{plugin}{{id={item}{more}}}"
    return f"vanilla{{type={name.upper()}{more}}}"


def ingredient(text) -> str:
    """The short form of recipe grids: v STONE - 1.0.. for the game, m TYPE ID 1.0.. for MMOItems."""
    if not text:
        return "v AIR 0 1.."
    name = str(text).split()[0]
    return "m {} {} 1.0..".format(*name.upper().split(".")) if "." in name else f"v {name.upper()} - 1.0.."


def shaped(recipe, where) -> list[list[str]]:
    """{"shape": [" G ", ...], "keys": {"G": "GOLD_INGOT"}} -> three rows of three names."""
    keys, rows = recipe.get("keys", {}), recipe.get("shape", [])
    if len(rows) > 3 or any(len(r) > 3 for r in rows) or not rows:
        raise KitError(f"{where}: a recipe has one to three rows of at most three signs")
    for sign in set("".join(rows)) - {" "} - set(keys):
        raise KitError(f"{where}: the recipe uses {sign!r}, but 'keys' does not say what it is")
    rows = [(r + "   ")[:3] for r in rows] + ["   "] * (3 - len(rows))
    return [[keys.get(sign, "") if sign != " " else "" for sign in row] for row in rows]


def crucible(spec, pack: Pack, lang="en") -> dict:
    """A MythicMobs pack with Crucible items, furniture and blocks that show the item models of your resource pack."""
    name = identifier(spec.get("pack", "MCKitItems"))
    base, items, left, builtin = f"plugins/MythicMobs/packs/{name}", {}, [], set(reference()["mmoitems"]["skills"])
    for item in spec.get("items", []):
        where = f"item {item.get('id', '?')}"
        body = {"Material": str(item.get("material", "PAPER")).upper(), "Display": mini(words(item.get("name", item["id"]), lang))}
        if item.get("lore"):
            body["Lore"] = [mini(words(line, lang)) for line in item["lore"]]
        options = {}
        if item.get("model"):
            options["ItemModel"] = pack.need(item["model"], where)
        if item.get("unbreakable"):
            options["Unbreakable"] = True
        if options:
            body["Options"] = options
        stats = item.get("mythic_stats") or {}
        if stats:
            body["Stats"] = [f"{k} {number(v)}" for k, v in stats.items()]
        lines = [f"skill{{s={a['skill']};cooldown={number(a.get('cooldown', 8))}}} @{a.get('at', 'self')} ~{CRUCIBLE_USE.get(str(a.get('use', 'RIGHT_CLICK')).upper(), a.get('use'))}"
                 for a in item.get("abilities", []) if str(a["skill"]).upper() not in builtin]
        left += [f"# {item['id']}: {a['skill']} is an ability of MythicLib; Crucible needs a Mythic skill here." for a in item.get("abilities", []) if str(a["skill"]).upper() in builtin]
        if lines:
            body["Skills"] = lines
        items[item["id"]] = body
    for thing in spec.get("furniture", []):
        where = f"furniture {thing.get('id', '?')}"
        wide, high = thing.get("size", [1, 1])
        body = {"Material": "PAPER", "Type": "FURNITURE", "Display": mini(words(thing.get("name", thing["id"]), lang)), "Options": {"ItemModel": pack.need(thing["model"], where)},
                "Furniture": {"Type": "DISPLAY", "Material": "PAPER", "Model": pack.need(thing["model"], where), "Placement": str(thing.get("place", "FLOOR")).upper(),
                              "Health": 3, "DropSelf": True, "Hitbox": {"Width": wide, "Height": high}}}
        if thing.get("solid"):
            body["Furniture"]["Barriers"] = [",".join(map(str, spot)) for spot in (thing["solid"] if isinstance(thing["solid"], list) else [[0, 0, 0]])]
        if thing.get("seat") is not None:
            body["Furniture"]["Seats"] = [f"0,{number(thing['seat'])},0"]
        if thing.get("light"):
            body["Furniture"]["Lights"] = [f"0,{1 if thing.get('solid') else 0},0 {int(thing['light'])}"]       # never where a barrier stands
        items[thing["id"]] = body
    for i, block in enumerate(spec.get("blocks", [])):
        items[block["id"]] = {"Material": "PAPER", "Type": "BLOCK", "Display": mini(words(block.get("name", block["id"]), lang)),
                              "CustomBlock": {"Type": "NOTE_BLOCK", "Id": int(block.get("number", 100 + i)), "Texture": block["texture"], "Hardness": block.get("hardness", 2)}}
    out = {**player_skills(spec), f"{base}/packinfo.yml": pack_info(name, "Items made with MCKit", "PAPER"), f"{base}/Items/{name.lower()}.yml": "\n".join(left + dump(items)) + "\n"}
    if spec.get("sets"):
        out[f"{base}/equipment-sets.yml"] = "\n".join(dump({k.upper(): {"Enabled": True, "Display": words(v.get("name", k), lang), "Bonuses": [
            {"Pieces": int(n), "Stats": [f"{s} {number(a)}" for s, a in b.items()]} for n, b in v.get("mythic_bonuses", {}).items()]} for k, v in spec["sets"].items()})) + "\n"
    return out


CRUCIBLE_USE = {"RIGHT_CLICK": "onUse", "LEFT_CLICK": "onSwing", "ATTACK": "onAttack", "DAMAGED": "onDamaged", "SNEAK": "onCrouch", "SHOOT_BOW": "onShoot", "TIMER": "onTimer:20",
                "BREAK_BLOCK": "onBlockBreak", "KILL_ENTITY": "onKill"}


def nexo(spec, pack: Pack, lang="en") -> dict:
    """plugins/Nexo/items/<pack>.yml. Item models come from your pack: put it into plugins/Nexo/pack/external_packs/."""
    name = identifier(spec.get("pack", "MCKitItems")).lower()
    items = {}
    for item in spec.get("items", []):
        body = {"itemname": mini(words(item.get("name", item["id"]), lang)), "material": str(item.get("material", "PAPER")).upper()}
        if item.get("lore"):
            body["lore"] = [mini(words(line, lang)) for line in item["lore"]]
        if item.get("model"):
            body["Components"] = {"item_model": pack.need(item["model"], f"item {item['id']}")}
        items[item["id"].lower()] = body
    for thing in spec.get("furniture", []):
        spots = thing["solid"] if isinstance(thing.get("solid"), list) else [[0, 0, 0]]
        wide, high = thing.get("size", [1, 1])
        hitbox = {"barriers": [",".join(map(str, s)) for s in spots]} if thing.get("solid") else {"interactions": [f"0,0,0 {number(wide)},{number(high)}"]}
        furniture = {"hitbox": hitbox, "properties": {"display_transform": thing.get("transform", "NONE")}, "drop": {"silktouch": False, "loots": [{"nexo_item": thing["id"].lower(), "probability": 1.0}]}}
        if thing.get("seat") is not None:
            furniture["seats"] = [f"0,{number(thing['seat'])},0"]
        if thing.get("light"):
            furniture["lights"] = {"lights": [f"0,0,0 {int(thing['light'])}"]}
        items[thing["id"].lower()] = {"itemname": mini(words(thing.get("name", thing["id"]), lang)), "material": "PAPER",
                                      "Components": {"item_model": pack.need(thing["model"], f"furniture {thing['id']}")}, "Mechanics": {"furniture": furniture}}
    for block in spec.get("blocks", []):
        texture = block["texture"] if ":" in block["texture"] else f"minecraft:{block['texture']}"
        if pack.path and texture not in pack.textures:
            raise KitError(f"block {block['id']}: the pack has no texture {texture}")
        items[block["id"].lower()] = {"itemname": mini(words(block.get("name", block["id"]), lang)), "material": "PAPER", "Pack": {"parent_model": "block/cube_all", "texture": texture},
                                      "Mechanics": {"custom_block": {"type": "NOTEBLOCK", "hardness": block.get("hardness", 2),
                                                                     "drop": {"silktouch": False, "loots": [{"nexo_item": block["id"].lower(), "probability": 1.0}]}}}}
    return {f"plugins/Nexo/items/{name}.yml": "\n".join(dump(items)) + "\n"}


MAKERS = {"mmoitems": mmoitems, "crucible": crucible, "nexo": nexo}


# ------------------------------------------------------------------------------------------------- reading YAML with lines

class Node:
    """A piece of a config: kind is map, list or text; line is where it starts."""
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind, self.value, self.line = kind, value, line

    def get(self, *names):
        """Child of a map; Mythic does not care about upper and lower case of most keys, so neither do we."""
        if self.kind == "map":
            for name in names:
                if name in self.value:
                    return self.value[name]
            low = {k.lower(): v for k, v in self.value.items()}
            for name in names:
                if name.lower() in low:
                    return low[name.lower()]
        return None

    def text(self, default=""):
        return self.value if self.kind == "text" and self.value is not None else default

    def items(self):
        return self.value if self.kind == "list" else []

    def lines(self):
        """The skill lines of a list, or of a single text."""
        return [n for n in self.items() if n.kind == "text" and n.value] if self.kind == "list" else [self] if self.kind == "text" and self.value else []

    def plain(self):
        if self.kind == "map":
            return {k: v.plain() for k, v in self.value.items()}
        return [v.plain() for v in self.value] if self.kind == "list" else self.value


class YamlTrouble(Exception):
    def __init__(self, line, text, hint=""):
        super().__init__(text)
        self.line, self.text, self.hint = line, text, hint


KEY = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s#'"\[\]{},&*!|>%@`-][^#]*?|-[^\s#][^#]*?)\s*:(?=\s|$)""")


def _uncomment(text) -> str:
    """Cuts ` # comment` off, but not inside quotes."""
    quote_sign = ""
    for i, c in enumerate(text):
        if quote_sign:
            if c == quote_sign:
                quote_sign = ""
        elif c in "'\"" and (i == 0 or text[i - 1] in " [,{:"):
            quote_sign = c
        elif c == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip()
    return text.rstrip()


def _unquote(text, line):
    text = text.strip()
    if text[:1] == "'":
        if len(text) < 2 or text[-1] != "'":
            raise YamlTrouble(line, "a text starts with ' but never ends", "close the quote, and write a ' inside the text twice: ''")
        return text[1:-1].replace("''", "'")
    if text[:1] == '"':
        if len(text) < 2 or text[-1] != '"':
            raise YamlTrouble(line, 'a text starts with " but never ends', "close the quote")
        try:
            return json.loads(text)
        except ValueError:
            bad = re.search(r"\\[^\"\\/abefnrtuvxNL0 ]", text)
            if bad:
                raise YamlTrouble(line, f"{bad[0]} is not allowed inside double quotes", "use single quotes for texts with a backslash") from None
            return text[1:-1]
    return text


def _flow(text, line):
    """[a, b] and {a: b}"""
    text = text.strip()
    if text[0] == "[" and text[-1] == "]" or text[0] == "{" and text[-1] == "}":
        parts, depth, start, mark = [], 0, 1, ""
        for i, c in enumerate(text[1:-1], 1):
            if mark:
                mark = "" if c == mark else mark
            elif c in "'\"":
                mark = c
            elif c in "[{":
                depth += 1
            elif c in "]}":
                depth -= 1
            elif c == "," and not depth:
                parts.append(text[start:i])
                start = i + 1
        parts.append(text[start:-1])
        parts = [p for p in parts if p.strip()]
        if text[0] == "[":
            return Node("list", [_flow(p, line) if p.strip()[0] in "[{" else Node("text", _unquote(p, line), line) for p in parts], line)
        out = {}
        for part in parts:
            name, _, value = part.partition(":")
            value = value.strip()
            out[_unquote(name, line)] = _flow(value, line) if value[:1] in ("[", "{") else Node("text", _unquote(value, line), line)
        return Node("map", out, line)
    raise YamlTrouble(line, "a list or map in brackets is not closed on this line", "close the bracket, or put the text into single quotes")


def read_yaml(text) -> Node:
    """The part of YAML that server configs use, with the line of everything. Raises YamlTrouble where the plugin would refuse the file."""
    rows = []
    for i, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        body = raw.lstrip(" ")
        if body.startswith("\t") and body.strip():
            raise YamlTrouble(i, "a tab is used for indentation", "YAML allows only spaces: replace every tab with two spaces")
        rows.append([len(raw) - len(body), body.rstrip(), i, raw])
    pos = 0

    def skip():
        nonlocal pos
        while pos < len(rows) and (not rows[pos][1] or rows[pos][1].startswith("#") or rows[pos][1] in ("---", "...")):
            pos += 1

    def scalar(first, line, indent):
        """A value that starts on this line and may go on below, deeper than `indent`."""
        nonlocal pos
        value = first
        if re.fullmatch(r"[|>][+-]?\d*", _uncomment(value)):
            block = []
            while pos < len(rows) and (not rows[pos][1] or rows[pos][0] > indent):
                block.append(rows[pos][3])
                pos += 1
            deep = min((len(r) - len(r.lstrip()) for r in block if r.strip()), default=0)
            return Node("text", ("\n" if value[0] == "|" else " ").join(r[deep:] for r in block).rstrip("\n"), line)
        if value[:1] in "'\"" and value:
            sign = value[0]
            closed = re.compile(r"'(?:[^']|'')*'" if sign == "'" else r'"(?:[^"\\]|\\.)*"')
            while not closed.match(value):
                if pos >= len(rows) or rows[pos][1] and rows[pos][0] <= indent:
                    raise YamlTrouble(line, f"a text starts with {sign} but never ends", "close the quote" + (", and write a ' inside the text twice: ''" if sign == "'" else ""))
                value += " " + rows[pos][1]
                pos += 1
            whole = closed.match(value)[0]
            rest = _uncomment(value[len(whole):]).strip()
            if rest:
                raise YamlTrouble(line, f"text after the closing quote: {rest[:40]}", "put the whole value into one pair of quotes, and write a ' inside it twice: ''")
            return Node("text", _unquote(whole, line), line)
        value = _uncomment(value)
        cut = value != first.rstrip()
        if value[:1] in ("[", "{"):
            while value.count(value[0]) > value.count("]" if value[0] == "[" else "}") and pos < len(rows) and (not rows[pos][1] or rows[pos][0] > indent):
                value += " " + _uncomment(rows[pos][1])
                pos += 1
            return _flow(value, line)
        if value[:1] in ("@", "`", "%", "&", "*", "!") and value:
            raise YamlTrouble(line, f"a value cannot start with {value[0]}", f"write it in quotes: '{value}'")
        while True:                                            # plain text goes on in deeper lines
            back = pos
            while pos < len(rows) and not rows[pos][1]:
                pos += 1
            if pos >= len(rows) or rows[pos][0] <= indent:
                pos = back
                break
            more = rows[pos][1]
            if more.startswith("#"):
                pos += 1
                cut = True
                continue
            if cut:
                raise YamlTrouble(rows[pos][2], "a comment stands in the middle of a skill that goes over several lines", "move the comment above the skill")
            if not value or KEY.match(more) and value.count("{") <= value.count("}") and value.count("[") <= value.count("]"):
                raise YamlTrouble(rows[pos][2], f"wrong indentation: {more[:40]!r} stands deeper than the lines around it", f"line {line} already has a value; give both lines the same number of spaces")
            if re.search(r": |:$", _uncomment(more)) and not re.search(r"['\"]", more):
                raise YamlTrouble(rows[pos][2], "': ' (colon and space) inside a text without quotes", "put the text into single quotes, or remove the space after the colon")
            value += " " + _uncomment(more)
            cut = _uncomment(more) != more
            pos += 1
        if re.search(r": |:$", value):
            raise YamlTrouble(line, "': ' (colon and space) inside a text without quotes", "put the whole line into single quotes, or remove the space after the colon")
        return Node("text", value if value not in ("", "~", "null") else None, line)

    def block(indent):
        nonlocal pos
        skip()
        first = rows[pos]
        if first[1].startswith("- ") or first[1] == "-":
            out = []
            while True:
                skip()
                if pos >= len(rows) or rows[pos][0] < indent:
                    break
                depth, body, line, _ = rows[pos]
                if depth > indent:
                    raise YamlTrouble(line, f"wrong indentation: {body[:40]!r} stands deeper than the list it belongs to", f"this list starts with {indent} spaces")
                if not (body.startswith("- ") or body == "-"):
                    break
                rest = body[1:].lstrip()
                inner = depth + len(body) - len(rest) if rest else depth + 2
                if not rest or rest.startswith("#"):
                    pos += 1
                    skip()
                    out.append(block(rows[pos][0]) if pos < len(rows) and rows[pos][0] > depth else Node("text", None, line))
                elif rest.startswith("- ") or KEY.match(rest) and not re.match(r"[\w:]+\{", rest):
                    rows[pos][0], rows[pos][1] = inner, rest          # a map or list that starts behind the dash
                    out.append(block(inner))
                else:
                    pos += 1
                    out.append(scalar(rest, line, depth))
            return Node("list", out, first[2])
        out, doubles = {}, []
        while True:
            skip()
            if pos >= len(rows) or rows[pos][0] < indent:
                break
            depth, body, line, _ = rows[pos]
            if depth > indent:
                raise YamlTrouble(line, f"wrong indentation: {body[:40]!r} stands deeper than the lines around it", f"the lines above it start with {indent} spaces")
            found = KEY.match(body)
            if not found:
                if body.startswith("- "):
                    raise YamlTrouble(line, "a list line stands where a key is expected", "indent it like the other list lines, or add the key above it")
                missing = re.match(r"([\w-]+):(\S)", body)
                raise YamlTrouble(line, f"{body[:40]!r} is not 'key: value'", f"add a space after the colon: '{missing[1]}: {missing[2]}...'" if missing else "a colon is missing, or the line belongs to the line above")
            name, rest = str(_unquote(found[1], line)), body[found.end():].strip()
            pos += 1
            if name in out:
                doubles.append((line, name))
            if not rest or rest.startswith("#"):
                skip()
                if pos < len(rows) and (rows[pos][0] > depth or rows[pos][0] == depth and (rows[pos][1].startswith("- ") or rows[pos][1] == "-")):
                    out[name] = block(rows[pos][0])
                    out[name].line = line
                else:
                    out[name] = Node("text", None, line)
            else:
                out[name] = scalar(rest, line, depth)
                out[name].line = line
        node = Node("map", out, first[2])
        if doubles:
            line, name = doubles[0]
            raise YamlTrouble(line, f"{name!r} is written twice in the same place", "only one of them can count: merge or rename them")
        return node

    skip()
    if pos >= len(rows):
        return Node("map", {}, 1)
    if rows[pos][0]:
        raise YamlTrouble(rows[pos][2], "the first line of the file is indented", "names of mobs, skills and items start at the left edge")
    tree = block(0)
    skip()
    if pos < len(rows):
        raise YamlTrouble(rows[pos][2], f"{rows[pos][1][:40]!r} does not fit to the lines above", "check the indentation")
    return tree


# ------------------------------------------------------------------------------------------------------ reading skill lines

PAIRS = {"{": "}", "[": "]", "(": ")"}


def split_top(text, sign) -> list[str]:
    """Splits at `sign`, but not inside brackets or double quotes."""
    out, stack, start, quoted = [], [], 0, False
    for i, c in enumerate(text):
        if c == '"':
            quoted = not quoted
        elif quoted:
            continue
        elif c in PAIRS:
            stack.append(PAIRS[c])
        elif stack and c == stack[-1]:
            stack.pop()
        elif c == sign and not stack:
            out.append(text[start:i])
            start = i + 1
    return [*out, text[start:]]


def unbalanced(text) -> str:
    """What is wrong with the brackets of a line, or ''."""
    stack, quoted = [], False
    for c in text:
        if c == '"':
            quoted = not quoted
        elif quoted:
            continue
        elif c in "{[":
            stack.append(c)
        elif c in "}]":
            if not stack or PAIRS[stack[-1]] != c:
                return f"a {c} without a matching {'{' if c == '}' else '['}"
            stack.pop()
    return f"a {stack[-1]} is never closed" if stack else ""


def split_call(text) -> tuple[str, str | None, str]:
    """'damage{a=5} rest' -> ('damage', 'a=5', ' rest')"""
    m = re.match(r"[^\s{]+", text)
    name = m[0] if m else ""
    rest = text[len(name):]
    if not rest.startswith("{"):
        return name, None, rest
    depth, quoted = 0, False
    for i, c in enumerate(rest):
        if c == '"':
            quoted = not quoted
        elif not quoted:
            depth += (c == "{") - (c == "}")
            if not depth:
                return name, rest[1:i], rest[i + 1:]
    return name, rest[1:], ""


def arguments(inner) -> dict:
    """'a=5;tags=X' -> {'a': '5', 'tags': 'X'}; keys in lower case, a value without a key gets the key ''."""
    out = {}
    for part in split_top(inner or "", ";"):
        if part.strip():
            name, eq, value = part.partition("=")
            if eq and re.fullmatch(r"\s*[\w$:.-]+\s*", name):
                out[name.strip().lower()] = value.strip()
            else:
                out[""] = part.strip()
    return out


class Line:
    """One skill line: mechanic{..} @targeter{..} ~trigger ?condition 0.5"""

    def __init__(self, text):
        self.targeter = self.trigger = None
        self.conditions, self.loose = [], []
        self.name, inner, rest = split_call(text.strip())
        self.args = arguments(inner)
        if inner is None and ":" in self.name and not self.name.split(":")[0].lower() in ("effect", "e", "meg", "mythic", "mm", "mythicenhanced", "crucible"):
            self.name, _, value = self.name.partition(":")                     # the old way: skill:Name
            self.args[""] = value
        while rest.strip():
            rest = rest.strip()
            name, inner, after = split_call(rest)
            if name[:1] == "@":
                self.targeter = (name[1:], arguments(inner))
            elif name[:1] == "~":
                word, _, extra = name[1:].partition(":")
                self.trigger = (word, extra or None)
            elif name[:1] == "?":
                self.conditions.append((name.lstrip("?~@!"), arguments(inner)))
            else:
                self.loose.append(name)
            if after == rest:
                break
            rest = after


def inline_lines(value) -> list[str]:
    """'[ - a{..} - b{..} ]' -> ['a{..}', 'b{..}']; also for several lists behind each other."""
    out = []
    for part in split_top(value, ","):
        part = re.sub(r"\s+[\d.]+$", "", part.strip())
        if part.startswith("[") and part.endswith("]"):
            body, depth, start, quoted = part[1:-1] + " ", 0, None, False
            for i, c in enumerate(body):
                if c == '"':
                    quoted = not quoted
                if quoted:
                    continue
                if not depth and c == "-" and body[i + 1] == " " and (i == 0 or body[i - 1] in " \n"):
                    if start is not None:
                        out.append(body[start:i].strip())
                    start = i + 1
                depth += (c in "[{") - (c in "]}")
            if start is not None:
                out.append(body[start:].strip())
    return [line for line in out if line]


# -------------------------------------------------------------------------------------------------------------- the checker

ENTITIES = set("""acacia_boat acacia_chest_boat allay area_effect_cloud armadillo armor_stand arrow axolotl bamboo_raft bamboo_chest_raft bat bee birch_boat birch_chest_boat
blaze block_display bogged breeze breeze_wind_charge camel camel_husk cat cave_spider cherry_boat cherry_chest_boat chest_minecart chicken cod command_block_minecart
copper_golem cow creaking creeper dark_oak_boat dark_oak_chest_boat dolphin donkey dragon_fireball drowned egg elder_guardian end_crystal ender_dragon ender_pearl enderman
endermite evoker evoker_fangs experience_bottle experience_orb eye_of_ender falling_block firework_rocket fox frog furnace_minecart ghast happy_ghast giant glow_item_frame
glow_squid goat guardian hoglin hopper_minecart horse husk illusioner interaction iron_golem item item_display item_frame jungle_boat jungle_chest_boat leash_knot
lightning_bolt lingering_potion llama llama_spit magma_cube mangrove_boat mangrove_chest_boat mannequin marker minecart mooshroom mule nautilus oak_boat oak_chest_boat ocelot
ominous_item_spawner painting pale_oak_boat pale_oak_chest_boat panda parched parrot phantom pig piglin piglin_brute pillager polar_bear potion pufferfish rabbit ravager salmon
sheep shulker shulker_bullet silverfish skeleton skeleton_horse slime small_fireball fireball sniffer snow_golem snowball spawner_minecart spectral_arrow spider splash_potion
spruce_boat spruce_chest_boat squid stray strider tadpole text_display tnt tnt_minecart trader_llama trident tropical_fish turtle vex villager vindicator wandering_trader
warden wind_charge witch wither wither_skeleton wither_skull wolf zoglin zombie zombie_horse zombie_nautilus zombie_villager zombified_piglin
snowman mushroom_cow player custom block textdisplay itemdisplay""".split())
SKILL_KEYS = ["Skills", "Skill", "Conditions", "TargetConditions", "TriggerConditions", "FailedConditionsSkill", "OnFailSkill", "FailedConditionsSkills", "OnFailSkills", "Cooldown",
              "OnCooldownSkill", "OnCooldownSkills", "CooldownMode", "Charges", "CancelIfNoTargets", "Hidden", "Template", "Parameters", "Command", "Display", "Icon", "Spell", "Group",
              "Description", "Lore", "Type", "Casting", "CastTime", "Cost", "Costs", "Reagents", "MaxLevel", "Level", "Tags", "Upgrades", "Global", "Cancellable"]
PARTICLES = set("""angry_villager ash block block_crumble block_marker bubble bubble_column_up bubble_pop campfire_cosy_smoke campfire_signal_smoke cherry_leaves cloud
composter copper_fire_flame crimson_spore crit current_down damage_indicator dolphin dragon_breath dripping_dripstone_lava dripping_dripstone_water dripping_honey dripping_lava
dripping_obsidian_tear dripping_water dust dust_color_transition dust_pillar dust_plume effect egg_crack elder_guardian electric_spark enchant enchanted_hit end_rod entity_effect
explosion explosion_emitter falling_dripstone_lava falling_dripstone_water falling_dust falling_honey falling_lava falling_nectar falling_obsidian_tear falling_spore_blossom
falling_water firefly firework fishing flame flash glow glow_squid_ink gust gust_emitter_large gust_emitter_small happy_villager heart infested instant_effect item item_cobweb
item_slime item_snowball landing_honey landing_lava landing_obsidian_tear large_smoke lava mycelium nautilus note ominous_spawning pale_oak_leaves poof portal raid_omen rain
reverse_portal scrape sculk_charge sculk_charge_pop sculk_soul shriek small_flame small_gust smoke sneeze snowflake sonic_boom soul soul_fire_flame spit splash spore_blossom_air
squid_ink sweep_attack tinted_leaves totem_of_undying trail trial_omen trial_spawner_detection trial_spawner_detection_ominous underwater vault_connection vibration warped_spore
wax_off wax_on white_ash white_smoke witch""".split())
OLD_PARTICLES = set("""redstone reddust smoke_normal smoke_large spell spell_witch spell_instant spell_mob villager_happy villager_angry explosion_normal explosion_large explosion_huge
fireworks_spark snow_shovel snowball slime drip_water drip_lava enchantment_table crit_magic water_drop water_splash water_wake water_bubble item_crack block_crack block_dust
suspended town_aura mob_appearance hugeexplode hugeexplosion largeexplode largeexplosion snowballpoof largesmoke fireworksspark instantspell mobspell witchmagic magiccrit townaura""".split())
POTIONS = set("""speed slowness haste mining_fatigue strength instant_health instant_damage jump_boost nausea regeneration regen resistance fire_resistance water_breathing invisibility
blindness night_vision hunger weakness poison wither health_boost absorption saturation glowing levitation luck unluck slow_falling conduit_power dolphins_grace bad_omen
hero_of_the_village darkness trial_omen raid_omen wind_charged weaving oozing infested breath_of_the_nautilus
slow fast_digging slow_digging increase_damage heal harm jump confusion damage_resistance""".split())
MOB_KEYS = ["Template", "Model", "MobType", "DisplayName", "Threat", "Despawn", "Bounties", "Dialog", "Dialogs", "Stats", "Spell", "VisualType", "Exclude", "ImmunityTable", "DropOptions",
            "HealthBar", "Factions", "Scale", "MannequinOptions", "KnockbackResistance", "MovementSpeed", "Nametag", "Tags", "Bossbar", "Passengers", "Rider"]
MOB_OPTIONS = ["Marker", "Small", "HasArms", "HasBasePlate", "UseThreatTable", "Scale", "Silent"]
ITEM_MORE = ["Material", "Skills", "Type", "Furniture", "CustomBlock", "Stats", "Generation", "Recipes", "EquipSlot", "EquipSlotSkill", "EquipConditions", "EquipLevel", "EquipLevelSkill",
             "EquipLevelKey", "EquipmentSet", "ArrowDamage", "Bag", "Hat", "Gem", "Augment", "Augmentation", "LoreTemplate", "Painting", "Durability", "CustomDurability", "Ammo", "Levels",
             "PaintBrush", "FurnitureStates", "Updater", "Item", "Tooltip", "TooltipTemplate", "MythicType", "Categories", "Quality", "Socket", "Sockets", "Variables", "Icon"]
ITEM_OPTIONS = ["CancelDamage", "Destroy", "DestroyOnDrop", "KeepOnDeath", "PreventDropping", "Permission", "Placeable", "PreventAnvil", "PreventSmithing", "PreventCrafting", "PreventEnchanting",
                "PreventTrading", "SkillType", "AppendType", "HideTooltip", "GenerateUUID", "Damageable", "Colors", "PreventGrindstone", "Repairable"]
BAR = {"Color": ("PINK", "BLUE", "RED", "GREEN", "YELLOW", "PURPLE", "WHITE"), "Style": ("SOLID", "SEGMENTED_6", "SEGMENTED_10", "SEGMENTED_12", "SEGMENTED_20")}
SKILL_PARAMS = re.compile(r"skills?$|^on[a-z]+$|^then$|^fallback")
FOLDERS = {"mobs": "mob", "skills": "skill", "items": "item", "droptables": "drop", "randomspawns": "natural", "spawners": "spawner"}
FILE_TAGS = {"mob": "mob", "skill": "skill", "item": "item", "droptable": "drop", "drop": "drop", "randomspawn": "natural", "rspawn": "natural", "spawn": "natural", "spawner": "spawner"}
NESTED = re.compile(r"^(on\w+|components?|skills?|then|m|meta|s|ot|oh|oe|os|od)$")
_reference = None


def reference() -> dict:
    """data/mythic-reference.json with a lookup by every alias."""
    global _reference
    if _reference is None:
        _reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
        _reference["look"] = {}
        for kind in ("mechanics", "conditions", "targeters", "triggers", "goals", "targets", "components"):
            table = {}
            for name, entry in _reference[kind].items():
                for word in [*entry.get("a", []), name]:
                    if word not in table or word == name:
                        table[word] = name
            _reference["look"][kind] = table
    return _reference


def look_up(kind, word):
    """The entry of a name or alias, or None."""
    ref, word = reference(), word.lower()
    table = ref["look"][kind]
    for form in (word, word.split(":", 1)[-1], word.replace("_", ""), "on" + word if kind == "triggers" else word):
        if form in table:
            return ref[kind][table[form]]
    return None


def allowed(kind, word) -> set | None:
    """Every parameter a mechanic, condition or targeter takes, with aliases. None: the documentation does not say."""
    ref, seen, out = reference(), set(), set()

    def add(k, w):
        entry = look_up(k, w)
        if not entry or (k, w) in seen:
            return False
        seen.add((k, w))
        for name, alias in entry.get("p", {}).items():
            out.update([name, *alias])
        for up in entry.get("up", []):
            if up.startswith("component:"):
                add("components", up[10:])
            else:
                add(k, up)
        return bool(entry.get("p"))

    add(kind, word)
    if not out:
        return None
    for name, alias in ref["common"].get("targeters" if kind == "targeters" else "mechanics", {}).items():
        out.update([name, *alias])
    return out


def suggest(word, choices, cutoff=0.72) -> str:
    low = {c.lower(): c for c in choices}
    if str(word).lower() in low:
        return ""
    close = difflib.get_close_matches(str(word).lower(), low, 1, cutoff)
    return low[close[0]] if close else ""


class Finding:
    ORDER = {"error": 0, "warning": 1, "hint": 2}

    def __init__(self, level, file, line, text, fix=""):
        self.level, self.file, self.line, self.text, self.fix = level, str(file), line, text, fix

    def as_dict(self):
        return {"level": self.level, "file": self.file, "line": self.line, "text": self.text, "fix": self.fix}

    def __str__(self):
        return f"{self.level.upper():7} {self.file}:{self.line}  {self.text}" + (f"\n        -> {self.fix}" if self.fix else "")


class Checker:
    """Reads a plugins folder (or a pack, or one file) and reports what the plugins would trip over or silently ignore."""

    def __init__(self, paths):
        self.found: list[Finding] = []
        self.names = {k: {} for k in ("mob", "skill", "item", "drop", "mmoitem", "mmoset", "mmotier", "mmotype", "mmoskill", "nexo", "natural", "spawner")}   # lower-case name -> (name, file, line)
        self.models: dict[str, set] = {}
        self.trees, self.edges, self.brakes = [], {}, set()
        self.nexo_seen = False
        self.root = Path(paths[0]) if len(paths) == 1 and Path(paths[0]).is_dir() else None
        files = []
        for path in map(Path, paths):
            if not path.exists():
                raise KitError(f"there is no file or folder {path}")
            files += sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
        for file in files:
            if file.suffix == ".bbmodel" and not {"internals", ".internal", "internal"} & set(file.parts):
                self._model(file)
        for file in files:
            if file.suffix in (".yml", ".yaml"):
                self._load(file)
        for kind, file, tree in self.trees:
            self._check(kind, file, tree)
        self._loops()
        self.found.sort(key=lambda f: (Finding.ORDER[f.level], f.file, f.line))

    # ---- collecting

    def say(self, level, file, line, text, fix=""):
        self.found.append(Finding(level, self._short(file), line, text, fix))

    def _short(self, file):
        try:
            return Path(file).relative_to(self.root).as_posix() if self.root else Path(file).name
        except ValueError:
            return Path(file).name

    def _kind(self, file: Path, tree=None):
        parts = [p.lower() for p in file.parts]
        if "plugins" in parts:                                  # folders above the server do not count
            parts = parts[len(parts) - parts[::-1].index("plugins"):]
        elif self.root:
            parts = [self.root.name.lower(), *(p.lower() for p in file.relative_to(self.root).parts)]
        tags = file.name.lower().split(".")
        if len(tags) == 3 and tags[1] in FILE_TAGS:
            return FILE_TAGS[tags[1]]
        if "mmoitems" in parts:
            if "item" in parts:
                return "mmoitem"
            if "crafting-stations" in parts:
                return "station"
            return {"item-sets.yml": "mmoset", "item-tiers.yml": "mmotier", "item-types.yml": "mmotype"}.get(file.name.lower())
        if "mythiclib" in parts:
            return "mmoskill" if "skill" in parts else None
        if "nexo" in parts:
            self.nexo_seen = True
            return "nexo" if "items" in parts else None
        for part in reversed(parts[:-1]):
            if part in FOLDERS:
                return FOLDERS[part]
        if tree is not None and tree.kind == "map" and "mythicmobs" not in parts:     # a loose file: look inside
            for body in tree.value.values():
                if body.kind != "map":
                    continue
                keys = set(body.value)
                if keys & {"Type", "AIGoalSelectors", "BossBar", "Health"} and not keys & {"Material", "Id"}:
                    return "natural" if "Action" in keys else "mob"
                if keys & {"Id", "Material"}:
                    return "item"
                if "Drops" in keys:
                    return "drop"
                if "Skills" in keys or "Conditions" in keys:
                    return "skill"
        return None

    def _load(self, file):
        kind = self._kind(file)
        text = file.read_text(encoding="utf-8", errors="replace")
        if kind is None and self.root and file.parent != self.root and not self._kind(file, Node("map", {}, 1)) and "plugins" in [p.lower() for p in file.parts]:
            return                                              # config.yml, language files and the like
        try:
            tree = read_yaml(text)
        except YamlTrouble as e:
            self.say("error", file, e.line, e.text + ". The plugin skips the whole file", e.hint)
            return
        kind = kind or self._kind(file, tree)
        if not kind or tree.kind != "map":
            return
        self.trees.append((kind, file, tree))
        for name, body in tree.value.items():
            key = f"{file.stem}.{name}".lower() if kind == "mmoitem" else name.lower()
            if kind in self.names:
                old = self.names[kind].get(key)
                if old and kind not in ("spawner", "natural"):
                    self.say("warning", file, body.line, f"{name} is already defined in {self._short(old[1])}:{old[2]}", "only one of them is loaded: rename or delete one")
                self.names[kind][key] = (name, file, body.line)

    def _model(self, file):
        name = file.stem.lower()
        try:
            model = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            self.say("error", file, 1, "this is not a Blockbench file (broken JSON)")
            return
        self.models[name] = {a.get("name", "") for a in model.get("animations", [])}
        if file.stem != name or " " in name:
            self.say("warning", file, 1, f"model names are lower case without spaces, but the file is called {file.stem!r}", f"rename it to {name.replace(' ', '_')}.bbmodel")
        bones = {}
        groups = {g.get("uuid"): g for g in model.get("groups", [])}

        def walk(nodes):
            for node in nodes:
                if isinstance(node, dict):
                    info = {**groups.get(node.get("uuid"), {}), **node}
                    bones[str(info.get("name", ""))] = info
                    walk(node.get("children", []))

        walk(model.get("outliner", []))
        box = bones.get("hitbox")
        if not box:
            self.say("warning", file, 1, "the model has no bone called 'hitbox'", "add a bone 'hitbox' with one cube; the height of its pivot is the eye height")
        elif float((box.get("origin") or [0, 0, 0])[1]) <= 0:
            self.say("error", file, 1, "the pivot of the bone 'hitbox' is not above 0, so the mob suffocates", "raise the pivot to the height of the eyes")
        for cube in model.get("elements", []):
            if "from" not in cube:
                continue
            if any(abs(b - a) > 48.01 for a, b in zip(cube["from"], cube["to"])) and cube.get("name") not in ("hitbox", "shadow"):
                self.say("warning", file, 1, f"cube {cube.get('name')!r} is longer than 48 units (3 blocks)", "cut it into two cubes")
                break

    # ---- one file

    def _check(self, kind, file, tree):
        if kind == "station":
            return self._whole_station(file, tree)
        for name, body in tree.value.items():
            where = lambda n: (file, n.line)
            if body.kind != "map":
                if kind in ("mob", "skill", "item", "mmoitem"):
                    self.say("error", file, body.line, f"{name} has nothing below it", "indent its keys with two spaces")
                continue
            if " " in name and kind in ("mob", "skill", "item", "drop"):
                self.say("error", file, body.line, f"the name {name!r} contains a space", f"use {name.replace(' ', '_')!r}")
            getattr(self, "_" + kind, lambda *a: None)(file, name, body)

    def _keys(self, file, body, known, what, level="warning"):
        low = {k.lower() for k in known}
        for key, node in body.value.items():
            if key.lower() not in low:
                close = suggest(key, known, 0.78)
                if close:
                    self.say(level, file, node.line, f"unknown {what} {key!r} is ignored", f"did you mean {close}?")

    def _mob(self, file, name, body):
        ref = reference()
        self._keys(file, body, ref["mob_keys"] + MOB_KEYS, "key")
        kind = body.get("Type", "MobType")
        if not kind and not body.get("Template") and name.lower() not in ENTITIES:
            self.say("error", file, body.line, f"mob {name} has no Type", "add for example 'Type: ZOMBIE'")
        elif kind:
            word = re.sub(r"^(baby|minecraft)[_:]", "", kind.text().lower())
            if word not in ENTITIES and not word.replace("_", "") in {e.replace("_", "") for e in ENTITIES}:
                close = suggest(word, ENTITIES)
                self.say("error", file, kind.line, f"there is no entity {kind.text()!r}, the mob is not loaded", f"did you mean {close.upper()}?" if close else "")
        health = body.get("Health")
        if health and re.fullmatch(r"[\d.]+", health.text()) and float(health.text()) > MAX_HEALTH:
            self.say("warning", file, health.line, f"{health.text()} health, but the server allows {MAX_HEALTH}", "raise settings.attribute.maxHealth.max in spigot.yml and restart")
        options = body.get("Options")
        if options and options.kind == "map":
            self._keys(file, options, ref["mob_options"] + MOB_OPTIONS, "option")
        bar = body.get("BossBar")
        if bar and bar.kind == "map":
            for key, choices in BAR.items():
                node = bar.get(key)
                if node and node.text().upper() not in choices:
                    self.say("error", file, node.line, f"BossBar {key} {node.text()!r} does not exist", f"use one of {', '.join(choices)}")
        for key, table in (("AIGoalSelectors", "goals"), ("AITargetSelectors", "targets")):
            for node in (body.get(key) or Node("list", [], 0)).lines():
                word = re.sub(r"^\d+\s+", "", node.text())
                word = re.split(r"[\s{]", word)[0].lower()
                if word not in ("clear", "reset", "attacker") and not look_up(table, word):
                    names = [*ref["look"][table], "clear", "attacker"]
                    close = suggest(word, names)
                    self.say("error", file, node.line, f"unknown AI {'goal' if table == 'goals' else 'target'} {word!r} is ignored", f"did you mean {close}?" if close else "")
        self._drops(file, body.get("Drops"))
        for node in (body.get("Skills") or Node("list", [], 0)).lines():
            self._line(file, node, node.text(), in_mob=True, owner=None)

    def _skill(self, file, name, body):
        self._keys(file, body, SKILL_KEYS, "key")
        edges = self.edges.setdefault(name.lower(), [])
        cool = body.get("Cooldown")
        if cool and cool.text() not in ("", "0"):
            self.brakes.add(name.lower())
        for key in ("Conditions", "TargetConditions", "TriggerConditions"):
            for node in (body.get(key) or Node("list", [], 0)).lines():
                self.brakes.add(name.lower())
                self._condition_line(file, node)
        for key in ("OnFailSkill", "FailedConditionsSkill", "OnCooldownSkill", "Skill"):
            node = body.get(key)
            if node and node.kind == "text" and node.value:
                self._need_skill(file, node.line, node.text())
                if key == "Skill":
                    edges.append((node.text().lower(), False, node.line, file))
        lines = body.get("Skills")
        if lines is None and not any(body.get(k) for k in ("Conditions", "Skill", "Template", "Cooldown", "TargetConditions", "TriggerConditions")):
            self.say("warning", file, body.line, f"skill {name} has no 'Skills:' list", "")
        waits = False
        for node in (lines or Node("list", [], 0)).lines():
            waits = self._line(file, node, node.text(), in_mob=False, owner=name.lower(), waits=waits) or waits

    def _condition_line(self, file, node):
        word, inner, rest = split_call(node.text())
        if word[:1] in "(!" or not word:
            return
        self._named(file, node.line, "conditions", word, arguments(inner))
        action = rest.split()
        if inner is None and len(action) > 1 and action[0].lower() not in ("true", "false", "power", "cast", "castinstead", "orelsecast", "level"):
            action = action[1:]                                             # the old way: distance <10 true
        if action and action[0].lower() in ("cast", "castinstead", "orelsecast") and len(action) > 1:
            self._need_skill(file, node.line, action[1])
        elif inner is not None and action and action[0].lower() not in ("true", "false", "power", "cast", "castinstead", "orelsecast", "level", "required", "&&", "||", "cancel"):
            close = suggest(action[0], ("true", "false", "power", "cast", "castInstead", "orElseCast"), 0.5)
            self.say("error", file, node.line, f"{action[0]!r} is not an action of a condition", f"did you mean {close}?" if close else "use true, false, power, cast, castInstead or orElseCast")

    def _named(self, file, line, kind, word, args):
        """Checks the name and the parameters of a mechanic, targeter or condition."""
        single = {"mechanics": "mechanic", "conditions": "condition", "targeters": "targeter", "components": "aura component"}[kind]
        entry = look_up(kind, word)
        if "<" in word or "$" in word:
            return None
        if not entry:
            if kind == "mechanics" and word.lower() in self.names["skill"]:
                return None
            close = suggest(word, reference()["look"][kind], 0.7)
            self.say("error", file, line, f"unknown {single} {word!r}", f"did you mean {close}?" if close else "")
            return None
        known = allowed(kind, word)
        if known is not None:
            for name in args:
                if name and name not in known and not name.startswith(("<", "$")) and not re.search(r"\d$", name):
                    close = suggest(name, known, 0.7)
                    self.say("warning", file, line, f"{word} has no parameter {name!r}, it is ignored", f"did you mean {close}?" if close else f"see {link(entry)}")
        if entry.get("old") and kind == "mechanics" and word.lower().startswith(("on", "stun")):
            self.say("hint", file, line, f"{word} is outdated", f"write aura{{...;components=[ - {word}{{...}} ]}}")
        return entry

    def _need_skill(self, file, line, name):
        name = re.sub(r"\s+[\d.]+$", "", name.strip()).strip("\"'")
        if not name or name[0] in "[<{" or "<" in name:
            return
        if name.lower() not in self.names["skill"]:
            close = suggest(name, [n for n, _, _ in self.names["skill"].values()], 0.6)
            self.say("error", file, line, f"there is no skill {name!r}", f"did you mean {close}?" if close else "add it to a file in Skills/, or remove this line")
        elif self.names["skill"][name.lower()][0] != name:
            self.say("hint", file, line, f"{name!r} is written {self.names['skill'][name.lower()][0]!r} in its file")

    def _line(self, file, node, text, in_mob, owner, waits=False, component=False):
        """Checks one skill line. Returns True when it is a delay."""
        text = re.sub(r"\s+", " ", text).strip()
        wrong = unbalanced(text)
        if wrong:
            self.say("error", file, node.line, f"{wrong}: {text[:70]}", "count the brackets of this line")
            return False
        line = Line(text)
        if line.name.lower() == "delay":
            if not line.loose and not line.args:
                self.say("error", file, node.line, "delay without a number of ticks", "write 'delay 20' for one second")
            return True
        entry = self._named(file, node.line, "components" if component else "mechanics", line.name, line.args)
        if not line.targeter and "@" in text and re.search(r"[}\w]@\w", re.sub(r"\{.*\}", "{}", text)):
            self.say("error", file, node.line, "a space is missing before the @", "")
        if line.targeter:
            self._named(file, node.line, "targeters", *line.targeter)
            for key, value in line.targeter[1].items():
                if value.startswith("[") and (key in ("c",) or "cond" in key):
                    for inner in inline_lines(value):
                        self._condition_line(file, Node("text", inner, node.line))
            radius = next((line.targeter[1][k] for k in ("r", "radius", "maxrange", "max") if k in line.targeter[1]), "0")
            if re.fullmatch(r"[\d.]+", radius) and float(radius) > 64:
                self.say("warning", file, node.line, f"@{line.targeter[0]} looks {radius} blocks far, every time it runs", "stay below 48")
        elif line.name[:1] != "@" and in_mob and entry and line.name.lower() not in ("skill", "metaskill", "cancelevent") and line.trigger and line.trigger[0].lower() in ("onspawn", "ontimer", "onload"):
            self.say("hint", file, node.line, f"{line.name} has no targeter", "add @self or @target, or it may hit nobody")
        if line.trigger:
            word, extra = line.trigger
            if not look_up("triggers", word):
                close = suggest(word, reference()["look"]["triggers"], 0.65)
                self.say("error", file, node.line, f"unknown trigger ~{word}, the line never runs", f"did you mean ~{'on' + close[2:].capitalize() if close.startswith('on') else close}?" if close else "")
            elif word.lower() == "ontimer":
                if not extra:
                    self.say("error", file, node.line, "~onTimer needs a number of ticks", "write ~onTimer:20 for once a second")
                elif re.fullmatch(r"\d+", extra) and int(extra) < 5:
                    self.say("warning", file, node.line, f"~onTimer:{extra} runs {20 // max(1, int(extra))} times a second for every mob", "use 10 or more, or an aura while it is needed")
            if not in_mob and not component:
                self.say("warning", file, node.line, f"~{word} stands in a skill, triggers only work in mobs and items", "move the trigger to the mob's line that calls this skill")
        for word, args in line.conditions:
            self._named(file, node.line, "conditions", word, args)
        if component:
            pass
        name = line.name.lower().split(":")[-1]
        canonical = reference()["look"]["mechanics"].get(line.name.lower()) or name
        calls = []
        for key, value in line.args.items():
            if value.startswith("[") and "cond" in key or key == "c" and value.startswith("[ "):
                for inner in inline_lines(value):
                    self._condition_line(file, Node("text", inner, node.line))
                continue
            if value.startswith("[") and (NESTED.match(key) or key == "") and " - " in " " + value or value.startswith("[ -") or value.startswith("[- "):
                nested_component = key in ("components", "component", "comp")
                rest = False
                for inner in inline_lines(value):
                    rest = self._line(file, node, inner, in_mob=False, owner=None if nested_component else owner, waits=waits or rest, component=nested_component) or rest
                continue
            if canonical == "randomskill" and key in ("skills", "s", "m", "meta", "metas", ""):
                calls += [part.strip() for part in split_top(value, ",") if part.strip()]
            elif canonical in ("skill", "metaskill", "cast", "sudoskill", "foreach", "chain") and key in ("s", "skill", "$", "m", "mechanics", "meta", "spell", ""):
                calls.append(value)
            elif SKILL_PARAMS.search(key) and key not in ("onsurface", "ongiveitem", "once", "onlyonce", "onlysolid") and re.fullmatch(r"[\w-]{3,}", value) and not re.fullmatch(r"true|false|\d+", value, re.I):
                if canonical not in ("setskillcooldown", "giveitem", "bindspell", "forgetspell", "castspell"):
                    calls.append(value)
        for call in calls:
            self._need_skill(file, node.line, call)
            if owner and canonical in ("skill", "metaskill", "randomskill"):
                self.edges.setdefault(owner, []).append((re.sub(r"\s+[\d.]+$", "", call).lower(), waits or bool(line.args.get("delay")) or bool(line.args.get("cooldown") or line.args.get("cd")) or bool(line.conditions), node.line, file))
        if canonical in ("summon", "summonpassenger", "summoni"):
            kind = next((line.args[k] for k in ("type", "t", "mob", "m") if k in line.args), "")
            for one in filter(None, kind.split(",")):
                one = one.split(":")[0].split()[0]
                if "<" not in one and one.lower() not in self.names["mob"] and one.lower() not in ENTITIES:
                    close = suggest(one, [n for n, _, _ in self.names["mob"].values()] + sorted(e.upper() for e in ENTITIES), 0.65)
                    self.say("error", file, node.line, f"summon: there is no mob {one!r}", f"did you mean {close}?" if close else "")
        if canonical in ("model", "state", "defaultstate", "vfx", "submodel") and self.models:
            mid = next((line.args[k] for k in ("mid", "m", "modelid", "model") if k in line.args), "")
            clip = next((line.args[k] for k in ("s", "state") if k in line.args), "") if canonical != "model" else ""
            if mid and "<" not in mid and mid.lower() not in self.models:
                close = suggest(mid, self.models, 0.6)
                self.say("error", file, node.line, f"there is no model {mid!r}", f"did you mean {close}?" if close else "put its .bbmodel into ModelEngine/blueprints/ or the models/ folder of the pack")
            elif mid and clip and "<" not in clip and line.args.get("srcmodelid") is None and clip not in self.models[mid.lower()]:
                close = suggest(clip, self.models[mid.lower()], 0.6)
                self.say("error", file, node.line, f"model {mid} has no animation {clip!r}", f"did you mean {close}?" if close else f"it has: {', '.join(sorted(self.models[mid.lower()]))[:120]}")
        if canonical in ("particles", "particle", "particlering", "particlesphere", "particleline"):
            amount = next((line.args[k] for k in ("amount", "a", "count", "c") if k in line.args), "1")
            points = next((line.args[k] for k in ("points", "pts") if k in line.args), "1")
            if re.fullmatch(r"\d+", amount) and re.fullmatch(r"\d+", points) and int(amount) * int(points) > 500:
                self.say("warning", file, node.line, f"{int(amount) * int(points)} particles at once", "60 to 120 are enough and keep weak clients alive")
        if canonical == "potion":
            kind = re.sub("^minecraft:", "", next((line.args[k] for k in ("type", "t", "effect") if k in line.args), "").lower())
            if kind and "<" not in kind and kind not in POTIONS:
                close = suggest(kind, POTIONS, 0.6)
                self.say("error", file, node.line, f"there is no potion effect {kind!r}", f"did you mean {close.upper()}?" if close else "")
        if canonical.startswith("particle") or canonical.startswith("effect:particle"):
            kind = re.sub("^minecraft:", "", next((line.args[k] for k in ("particle", "p") if k in line.args), "").lower())
            kind = {n.replace("_", ""): n for n in PARTICLES | OLD_PARTICLES}.get(kind.replace("_", ""), kind)
            close = suggest(kind, PARTICLES, 0.8) if re.fullmatch(r"[a-z_]+", kind) and kind not in PARTICLES else ""
            if re.fullmatch(r"[a-z_]+", kind) and kind not in PARTICLES | OLD_PARTICLES:
                self.say("error" if close else "warning", file, node.line, f"there is no particle {kind!r} in 1.21.11", f"did you mean {close}?" if close else "")
        if canonical in ("damage", "basedamage", "percentdamage", "heal", "throw"):
            for key in ("amount", "a", "velocity", "v"):
                value = line.args.get(key)
                if value and re.fullmatch(r"[A-Za-z]+", value):
                    self.say("error", file, node.line, f"{line.name}: {value!r} is not a number", "")
        return False

    def _drops(self, file, node):
        known = {**self.names["item"], **self.names["drop"]}
        for entry in (node or Node("list", [], 0)).lines():
            word, inner, rest = split_call(entry.text())
            args = arguments(inner)
            if word.lower() in ("mmoitems", "mmoitem", "mi"):
                self._mmo_exists(file, entry.line, args.get("type", args.get("t", "")), args.get("id", args.get("i", "")))
                continue
            if word.lower() == "nexo" or word.lower().startswith("nexo:"):
                item = (word.split(":")[1] if ":" in word else (rest.split() or [""])[0]).lower()
                if self.nexo_seen and item not in self.names["nexo"]:
                    self.say("error", file, entry.line, f"Nexo has no item {item!r}", "")
                continue
            if word.lower() in known or word != word.lower() and word != word.upper():
                if word.lower() not in known and known:
                    close = suggest(word, [n for n, _, _ in known.values()], 0.6)
                    self.say("error", file, entry.line, f"there is no item or drop table {word!r}", f"did you mean {close}?" if close else "")
                elif word.lower() not in known:
                    self.say("error", file, entry.line, f"there is no item or drop table {word!r}", "")
                continue
            close = suggest(word, [n for n, _, _ in known.values()], 0.82)
            if close:
                self.say("warning", file, entry.line, f"{word!r} looks like {close}", f"did you mean {close}?")

    def _drop(self, file, name, body):
        self._keys(file, body, ["Drops", "TotalItems", "MinItems", "MaxItems", "BonusLuckItems", "BonusLevelItems", "BiasStat", "Conditions", "TriggerConditions"], "key")
        for key in ("Conditions", "TriggerConditions"):
            for node in (body.get(key) or Node("list", [], 0)).lines():
                self._condition_line(file, node)
        self._drops(file, body.get("Drops"))

    def _item(self, file, name, body):
        ref = reference()
        self._keys(file, body, ref["item_keys"] + ITEM_MORE, "key")
        if not body.get("Id", "Material", "Item", "Template"):
            self.say("error", file, body.line, f"item {name} has no Material", "add for example 'Material: PAPER'")
        options = body.get("Options")
        if options and options.kind == "map":
            self._keys(file, options, ref["item_options"] + ITEM_OPTIONS, "option")
        kind = (body.get("Type") or Node("text", "", 0)).text().upper()
        for wanted, key in (("FURNITURE", "Furniture"), ("BLOCK", "CustomBlock")):
            if kind == wanted and not body.get(key):
                self.say("error", file, body.line, f"{name} is a {wanted} but has no '{key}:' section", "")
            if body.get(key) and kind != wanted:
                self.say("error", file, body.line, f"{name} has a '{key}:' section but no 'Type: {wanted}'", f"add 'Type: {wanted}'")
        for node in (body.get("Skills") or Node("list", [], 0)).lines():
            self._line(file, node, node.text(), in_mob=True, owner=None)

    def _natural(self, file, name, body):
        kinds = [k.strip() for k in (body.get("Type") or Node("text", "", 0)).text().split(",") if k.strip()] + [n.text().split()[0] for n in (body.get("Types") or Node("list", [], 0)).lines()]
        for kind in kinds:
            if kind.lower() not in self.names["mob"] and self.names["mob"]:
                close = suggest(kind, [n for n, _, _ in self.names["mob"].values()], 0.6)
                self.say("error", file, body.line, f"there is no mob {kind!r}", f"did you mean {close}?" if close else "")
        for node in (body.get("Conditions") or Node("list", [], 0)).lines():
            self._condition_line(file, node)

    def _spawner(self, file, name, body):
        kind = (body.get("MobName", "MobType") or Node("text", "", 0)).text().split(",")[0].split(" ")[0]
        if kind and self.names["mob"] and kind.lower() not in self.names["mob"] and kind.lower() not in ENTITIES:
            close = suggest(kind, [n for n, _, _ in self.names["mob"].values()], 0.6)
            self.say("error", file, body.line, f"there is no mob {kind!r}", f"did you mean {close}?" if close else "")
        players = body.get("CheckForPlayers")
        if players and players.text().lower() == "false":
            self.say("warning", file, players.line, "CheckForPlayers: false keeps spawning when nobody is near", "set it to true")

    # ---- MMOItems, Nexo

    def _mmo_exists(self, file, line, kind, item):
        if not self.names["mmoitem"] or not kind or not item:
            return
        if f"{kind}.{item}".lower() not in self.names["mmoitem"]:
            close = suggest(f"{kind}.{item}", list(self.names["mmoitem"]), 0.6)
            self.say("error", file, line, f"MMOItems has no {kind} {item}", f"did you mean {close.upper().replace('.', ' ')}?" if close else "")

    def _mmoitem(self, file, name, body):
        ref = reference()["mmoitems"]
        base = body.get("base")
        if not base or base.kind != "map":
            self.say("error", file, body.line, f"{name} has no 'base:' section", "material, name and stats stand below 'base:', two spaces deeper")
            return
        if name != name.upper():
            self.say("warning", file, body.line, f"item ids are written in capitals, this one is {name!r}", f"use {name.upper()}")
        if not base.get("material"):
            self.say("error", file, base.line, f"{name} has no material", "")
        for key, node in base.value.items():
            if key not in ref["stats"] and not key.startswith(("ability", "custom-", "profession-", "additional-experience", "required-", "additional-", "faction-damage", "lute-", "staff-")):
                close = suggest(key.replace("_", "-"), ref["stats"], 0.7)
                self.say("warning", file, node.line, f"unknown stat {key!r} is ignored", f"did you mean {close}?" if close else "")
        tier = base.get("tier")
        if tier and self.names["mmotier"] and tier.text().lower() not in self.names["mmotier"]:
            self.say("error", file, tier.line, f"there is no tier {tier.text()!r} in item-tiers.yml", "")
        group = base.get("set")
        if group and self.names["mmoset"] and group.text().lower() not in self.names["mmoset"]:
            self.say("error", file, group.line, f"there is no set {group.text()!r} in item-sets.yml", "")
        abilities = base.get("ability")
        for entry in (abilities.value.values() if abilities and abilities.kind == "map" else []):
            if entry.kind != "map":
                continue
            kind, mode = entry.get("type"), entry.get("mode")
            if kind and kind.text().upper().replace("-", "_") not in ref["skills"] and kind.text().lower() not in self.names["mmoskill"]:
                close = suggest(kind.text(), [*ref["skills"], *(n for n, _, _ in self.names["mmoskill"].values())], 0.6)
                self.say("error", file, kind.line, f"there is no ability {kind.text()!r}", f"did you mean {close}?" if close else "register a Mythic skill in plugins/MythicLib/skill/ first")
            if mode and mode.text().upper().replace("-", "_") not in ref["triggers"]:
                close = suggest(mode.text(), ref["triggers"], 0.5)
                self.say("error", file, mode.line, f"unknown mode {mode.text()!r}", f"did you mean {close}?" if close else "")

    def _mmotype(self, file, name, body):
        if not body.get("unident-item"):
            self.say("error", file, body.line, f"type {name} has no section 'unident-item', MMOItems refuses it", "add 'unident-item:' with a name and a lore")

    def _station(self, file, name, body):
        pass                                                    # stations are read as a whole in _whole_station

    def _whole_station(self, file, tree):
        for key in ("gui-layout", "preview-gui-layout"):
            if not tree.get(key):
                self.say("error", file, 1, f"the station has no {key!r}, it does not load since MMOItems 6.10.1", "copy that section from a station that works")
        recipes = tree.get("recipes")
        for recipe in (recipes.value.values() if recipes and recipes.kind == "map" else []):
            for node in [n for n in (recipe.get("output"), *(recipe.get("ingredients") or Node("list", [], 0)).items()) if n is not None and n.kind == "text"]:
                word, inner, _ = split_call(node.text())
                args = {k.strip(): v.strip() for k, _, v in (part.partition("=") for part in split_top(inner or "", ","))}
                if word.lower() in ("mmoitem", "mmoitems"):
                    self._mmo_exists(file, node.line, args.get("type", ""), args.get("id", ""))

    def _mmoskill(self, file, name, body):
        source = body.get("source")
        if source and source.text().lower().startswith("mythicmobs:") and self.names["skill"]:
            self._need_skill(file, source.line, source.text().split(":", 1)[1])

    def _nexo(self, file, name, body):
        if name != name.lower():
            self.say("hint", file, body.line, f"Nexo ids are usually lower case, this one is {name!r}")
        self._keys(file, body, ["itemname", "customname", "material", "lore", "Pack", "Mechanics", "Components", "color", "ItemFlags", "AttributeModifiers", "Enchantments", "PotionEffects",
                                "PersistentData", "template", "templates", "injectId", "excludeFromInventory", "excludeFromCommands", "unbreakable", "crucible_id", "mmoitem", "trim_pattern", "ecoitem"], "key")

    # ---- skills that call each other

    def _loops(self):
        done, reported = set(), set()

        def walk(name, path, waited):
            for to, waits, line, file in self.edges.get(name, []):
                if to in path:
                    ring = path[path.index(to):]
                    sign = tuple(sorted(ring))
                    if sign in reported:
                        continue
                    reported.add(sign)
                    title = lambda n: self.names["skill"].get(n, (n,))[0]
                    shown = " -> ".join(title(n) for n in [*ring, to])
                    if any(n in self.brakes for n in ring):
                        continue
                    if waits or any(waited[path.index(to) + 1:]):
                        self.say("warning", file, line, f"these skills call each other for ever: {shown}", "use ~onTimer or an aura instead, or give one of them a Cooldown or a condition")
                    else:
                        self.say("error", file, line, f"endless loop without a delay, the server freezes: {shown}", "remove one of the calls")
                elif (to, name) not in done:
                    done.add((to, name))
                    walk(to, [*path, to], [*waited, waits])

        for name in list(self.edges):
            walk(name, [name], [False])


def link(entry) -> str:
    return "https://wiki.mythiccraft.io/" + entry["u"] if entry.get("u") else "the wiki (this name is known only from the running plugin)"


# ------------------------------------------------------------------------------------------------------- the server log

FAMILY = ("MythicMobs", "MythicCrucible", "ModelEngine", "MMOItems", "MythicLib", "MMOCore", "MythicHUD", "MythicRPG", "MythicArmors", "MythicEnchants", "MythicDungeons", "Nexo")
LOG_WORDS = [
    (r"Failed to load custom mechanic (\S+)", "mechanics", "there is no mechanic {0}; a plugin that adds it may be missing"),
    (r"Failed to load custom targeter (\S+)", "targeters", "there is no targeter @{0}"),
    (r"Failed to load custom condition (\S+)", "conditions", "there is no condition {0}"),
    (r"Could not find MetaSkill (.+)", None, "a line calls the skill {0}, which no file defines"),
    (r"Material type '([^']+)' not found", None, "{0} is not an item of this Minecraft version"),
    (r"Enchantment '([^']+)' not found", None, "there is no enchantment {0}; 1.21 uses names like SHARPNESS and PROTECTION"),
    (r"Invalid enchantment configured: (.+)", None, "the enchantment {0} is not usable"),
    (r"Particle '([^']+)' is not supported", None, "there is no particle {0} in this Minecraft version"),
    (r"'type' attribute must be a valid MythicMob", None, "a summon line names a mob that no file defines"),
    (r"Drop type not found", None, "a drop line names an item or table that does not exist"),
    (r"Could not load MythicMob (\S+?)!? Invalid type", None, "the mob {0} has a Type that is no entity"),
    (r"Could not post-load item template '([^']+)': Could not find stat with ID '([^']+)'", None, "MMOItems item {0}: there is no stat {1} on this server; a typo, or the plugin that adds it (MMOCore) is missing"),
    (r"Could not post-load item template '([^']+)': (.+)", None, "MMOItems item {0}: {1}"),
    (r"Could not register type '([^']+)': Config cannot be null", None, "MMOItems type {0}: the section 'unident-item' is missing in item-types.yml"),
    (r"Could not load crafting station '([^']+)': .*\"config\" is null", None, "crafting station {0}: 'gui-layout' or 'preview-gui-layout' is missing, 6.10.1 needs both"),
    (r"Could not find stat with ID '([^']+)'", None, "an item uses the stat {0}, which this server does not know: a typo, or MMOCore is missing"),
    (r"Could not load skill '([^']+)' from file '([^']+)': (.+)", None, "MythicLib skill {0} in {1}: {2}"),
    (r"Texture name \S+ already exists", None, "two models use a texture with the same file name; ModelEngine renames one of them, nothing is broken"),
    (r"Unable to read the model ID cache file", None, "normal on the first start"),
    (r"[Ee]ye ?height", None, "the pivot of the bone 'hitbox' is missing or not above 0: raise it to the height of the eyes"),
]
HARMLESS = re.compile(r"Metrics|MineSkin|update|SNAPSHOT build|Dev Build|MMOCORE, using default|dependency cycle", re.I)


def read_log(text) -> list[dict]:
    """The complaints of the Mythic family in a server log, one entry per problem, with file, place and what to do."""
    text = re.sub(r"\x1b\[[0-9;]*m|§.", "", text)
    rows, out, seen = text.splitlines(), [], set()

    def add(plugin, what, file="", place="", raw=""):
        key = (plugin, what, file, place)
        if key not in seen:
            seen.add(key)
            out.append({"plugin": plugin, "problem": what, "file": re.sub(r"^.*?(plugins/)", r"\1", file), "place": place, "line": raw})

    def words_for(message):
        for pattern, kind, sentence in LOG_WORDS:
            m = re.search(pattern, message)
            if m:
                result = sentence.format(*(g.strip() for g in m.groups()))
                if kind:
                    close = suggest(m[1].lower(), reference()["look"][kind], 0.7)
                    result += f" (did you mean {close}?)" if close else ""
                return result
        return ""

    i = 0
    while i < len(rows):
        row = rows[i]
        i += 1
        m = re.match(r"\[[\d:]+ (WARN|ERROR|INFO|SEVERE)\]: (?:\[([\w-]+)\] )?(.*)", row) or re.match(r"\[[\d:]+\] \[[^\]]*/(WARN|ERROR|INFO)\]: (?:\[([\w-]+)\] )?(.*)", row)
        if not m:
            continue
        level, plugin, message = m[1], m[2], m[3].strip()
        jar = re.search(r"Could not load plugin '([^']+)'", message)
        if jar and any(name.lower() in jar[1].lower() for name in FAMILY):
            java = re.search(r"class file version (\d+)", "\n".join(rows[i:i + 3]))
            lacks = re.search(r"Unknown/missing dependency plugins: \[([^\]]+)", "\n".join(rows[i:i + 3]))
            add(next(name for name in FAMILY if name.lower() in jar[1].lower()),
                f"{jar[1]} does not start: it needs Java {int(java[1]) - 44} or newer" if java else f"{jar[1]} does not start: {lacks[1]} is missing" if lacks else f"{jar[1]} does not start", raw=message)
            continue
        if not plugin and (message.startswith("Nexo |") or "[MMOItems " in message):
            plugin = "Nexo" if message.startswith("Nexo") else "MMOItems"
        if plugin not in FAMILY:
            continue
        bad_file = re.search(r"error occurred while loading MythicConfig file (.+?):?$", message)
        if bad_file:
            line, why = "", ""
            for more in rows[i:i + 14]:
                spot = re.search(r"line (\d+), column", more)
                line = spot[1] if spot else line
                why = why or ("a tab is used for indentation" if "\\t(TAB)" in more or "TAB" in more else "wrong indentation" if "expected <block end>" in more else
                              "a colon and a space inside a text without quotes" if "mapping values are not allowed" in more else "")
            add(plugin, f"the whole file is skipped: {why or 'the YAML is broken'}", bad_file[1], f"line {line}" if line else "", message)
            continue
        if message.startswith("✗"):
            place = file = reason = ""
            head = message[1:].strip()
            while i < len(rows) and "--|" in rows[i]:
                part = rows[i].split("--|", 1)[1].strip()
                i += 1
                if part.startswith("Error Message:"):
                    reason = part[14:].strip()
                elif part.startswith("File:"):
                    file = part[5:].strip()
                elif "| File:" in part:
                    place, _, file = (p.strip() for p in part.partition("| File:"))
                elif "Line:" in part:
                    place += ("; " if place else "") + part.split("Line:", 1)[1].strip()
            add(plugin, words_for(reason or head) or f"{head}{': ' + reason if reason else ''}", file, place or re.sub(r"Configuration Error( in)?:? ?", "", head) if reason else place, message)
            continue
        if HARMLESS.search(message):
            continue
        known = words_for(message)
        if known or level in ("WARN", "ERROR", "SEVERE") or re.search(r"^\[?[AS]\]? ?--(Warn|Error)", message):
            if message and not message.startswith(("at ", "...", "Caused by")):
                add(plugin, known or re.sub(r"^\[[AS]\]\s*(--)?", "", message), "", "", message)
    return out


# ------------------------------------------------------------------------------------------------------- find and install

def find(word) -> list[str]:
    """Lines about a mechanic, condition, targeter, trigger, AI goal or MMOItems stat."""
    ref, out = reference(), []
    for kind, title in (("mechanics", "mechanic"), ("conditions", "condition"), ("targeters", "targeter"), ("triggers", "trigger"), ("goals", "AI goal"), ("targets", "AI target"), ("components", "aura component")):
        entry = look_up(kind, word.lstrip("@~?"))
        if entry:
            name = next(n for n, e in ref[kind].items() if e is entry)
            out.append(f"{title} {name}" + (f"  (from {entry['by']})" if entry.get("by") else "") + (f"  aliases: {', '.join(entry['a'])}" if entry.get("a") else ""))
            out += [f"    {p}" + (f"  ({', '.join(a)})" if a else "") for p, a in entry.get("p", {}).items()]
            out += [f"    and everything of {up.split(':')[-1]}" for up in entry.get("up", [])]
            out.append(f"    {link(entry)}")
    if word.lower() in ref["mmoitems"]["stats"]:
        out.append(f"MMOItems stat {word.lower()}  https://docs.phoenixdevt.fr/mmoitems/features/stats/stats")
    if not out:
        every = {w: k for k, table in ref["look"].items() for w in table}
        close = difflib.get_close_matches(word.lower(), every, 4, 0.55)
        out.append(f"nothing is called {word!r}" + (f"; similar: {', '.join(f'{c} ({every[c]})' for c in close)}" if close else ""))
    return out


def install(source: Path, plugins: Path) -> list[str]:
    """Copies OUT/plugins/* into a server. MMOItems keeps many items per file, so there new entries are added and old ones stay untouched."""
    root = source / "plugins" if (source / "plugins").is_dir() else source
    if not plugins.is_dir():
        raise KitError(f"there is no folder {plugins}")
    done = []
    for file in sorted(p for p in root.rglob("*") if p.is_file()):
        name = file.relative_to(root)
        target = plugins / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and name.parts[0] == "MMOItems" and "crafting-stations" not in name.parts:
            old, new = target.read_text(encoding="utf-8"), file.read_text(encoding="utf-8")
            have = {k.upper() for k in read_yaml(old).value}
            pieces = re.split(r"(?m)^(?=[^\s#])", new)
            fresh = [p for p in pieces if p.strip() and p.split(":")[0].strip("'\" ").upper() not in have]
            kept = [p.split(":")[0].strip("'\" ") for p in pieces if p.strip() and p not in fresh]
            if fresh:
                shutil.copy2(target, target.with_name(target.name + ".bak"))
                target.write_text(old.rstrip("\n") + "\n" + "".join(fresh), encoding="utf-8")
            done.append(f"added to {name.as_posix()}: {len(fresh)} new" + (f"; left alone because they exist: {', '.join(kept)}" if kept else ""))
            continue
        same = target.is_file() and target.read_bytes() == file.read_bytes()
        if target.is_file() and not same:
            shutil.copy2(target, target.with_name(target.name + ".bak"))
        if not same:
            shutil.copy2(file, target)
            done.append(f"copied {name.as_posix()}")
    return done


# ---------------------------------------------------------------------------------------------------------- examples, CLI

EXAMPLES = {
    "mobs": {
        "pack": "Marsh",
        "mobs": [
            {"id": "BogBrute", "name": {"en": "<#8FBF6A>Bog Brute", "vi": "<#8FBF6A>Gã Đầm Lầy"}, "base": "HUSK", "health": 60, "damage": 6, "speed": 0.22, "armor": 4,
             "skills": [{"kind": "slam", "radius": 4, "damage": 8, "effect": "slow", "cooldown": 8, "wind_up": 1.0, "particle": "splash"}, {"kind": "rage", "below": 35}],
             "drops": ["IRON_NUGGET 1to3 0.5", "MarshPearl 1 0.1"], "exp": 12, "spawner": {"world": "world", "at": [0, 64, 0], "max": 4, "every": 30, "radius": 6}},
            {"id": "MireWitch", "name": {"en": "<#6FA8A0>Mire Witch", "vi": "<#6FA8A0>Phù Thủy Bùn"}, "base": "STRAY", "fight": "ranged", "health": 34, "damage": 2,
             "skills": [{"kind": "bolt", "damage": 6, "effect": "poison", "cooldown": 4, "particle": "witch", "range": [3, 18]}, {"kind": "blink", "cooldown": 9, "range": [10, 22]},
                        {"kind": "call", "mob": "SILVERFISH", "amount": 2, "limit": 4, "cooldown": 16}],
             "drops": ["GLOWSTONE_DUST 1to4 0.6"], "exp": 10, "spawn": {"biomes": ["SWAMP", "MANGROVE_SWAMP"], "chance": 0.05, "night": True}}],
        "items": {"MarshPearl": {"material": "ENDER_PEARL", "name": {"en": "<#8FD6C4>Marsh Pearl", "vi": "<#8FD6C4>Ngọc Đầm"}, "lore": [{"en": "<gray>Cold, and a little alive.", "vi": "<gray>Lạnh ngắt, và hình như còn sống."}]}},
    },
    "items": {
        "pack": "Frost",
        "tiers": {"RARE": {"name": "&9&lRARE", "prefix": "&9", "glow": "BLUE", "chance": 0.1, "capacity": 10}},
        "items": [{"id": "FROSTFANG", "name": {"en": "&bFrostfang", "vi": "&bNanh Băng"}, "type": "SWORD", "material": "DIAMOND_SWORD", "model": "demo:frostfang", "tier": "RARE", "level": 10,
                   "stats": {"attack-damage": [10, 14], "attack-speed": 1.5, "critical-strike-chance": 8}, "gems": ["Blue"], "set": "FROST",
                   "abilities": [{"use": "RIGHT_CLICK", "skill": "FrostWave", "name": {"en": "Frost Wave", "vi": "Sóng Băng"}, "cooldown": 6}],
                   "recipe": {"shape": [" P ", " P ", " S "], "keys": {"P": "PACKED_ICE", "S": "STICK"}}}],
        "skills": {"FrostWave": {"kind": "wave", "damage": 7, "radius": 6, "angle": 70, "effect": "slow", "particle": "snowflake", "sound": "minecraft:block.glass.break"}},
        "sets": {"FROST": {"name": {"en": "&bFrost Set", "vi": "&bBộ Băng Giá"}, "bonuses": {"2": {"max-health": 4}}, "lore": ["&7[2] +4 Max Health"]}},
        "stations": {"frost-forge": {"name": {"en": "Frost Forge", "vi": "Lò Rèn Băng"}, "recipes": {"fang": {"output": "SWORD.FROSTFANG", "ingredients": ["PACKED_ICE 16", "DIAMOND 4"], "seconds": 10}}}},
    },
}


def model_clips(folder) -> dict:
    out = {}
    for file in Path(folder).rglob("*.bbmodel"):
        out[file.stem.lower()] = [a["name"] for a in json.loads(file.read_text(encoding="utf-8")).get("animations", [])]
    return out


def report(files: dict, out: Path):
    write(files, out)
    print(f"{len(files)} files in {out}")
    for name in sorted(files):
        if not name.endswith(".bbmodel") or "/marks/" not in name and "/warnings/" not in name:
            print("  " + name)
    checker = Checker([out])
    for finding in checker.found:
        print(finding)
    return 1 if any(f.level == "error" for f in checker.found) else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("boss", help="a boss of the kit's contract for MythicMobs and ModelEngine")
    p.add_argument("data", type=Path, nargs="+", help="pairs: boss.json boss.bbmodel [boss2.json boss2.bbmodel ...]")
    p.add_argument("--pack", default="MCKitBosses")
    p.add_argument("--warn", type=float, default=1.0, help="seconds between the mark on the ground and the hit")
    p.add_argument("--max-health", type=int, default=MAX_HEALTH, help="attribute.maxHealth.max of your spigot.yml")
    p2 = sub.add_parser("mobs", help="mobs, skills, drop tables, spawners from a short description")
    p2.add_argument("spec", type=Path)
    p2.add_argument("--models", type=Path, help="folder with the .bbmodel files the mobs use")
    p3 = sub.add_parser("items", help="items, furniture, blocks for MMOItems, Crucible or Nexo")
    p3.add_argument("spec", type=Path)
    p3.add_argument("--for", dest="target", choices=MAKERS, required=True)
    p3.add_argument("--resource-pack", type=Path, help="folder or zip of the resource pack, to check the item models")
    for q in (p, p2, p3):
        q.add_argument("--out", type=Path, required=True)
        q.add_argument("--lang", default="en")
    for q in (p, p2):
        q.add_argument("--names", choices=("auto", "plain", "keep"), default="auto", help="auto keeps the names of a pack that is there already, plain writes the new ones (Reap_Damage), keep the old ones (Reap_Hit1)")
    p4 = sub.add_parser("example", help="print a small description")
    p4.add_argument("kind", choices=EXAMPLES)
    p5 = sub.add_parser("check", help="find typos, missing skills, models, animations, loops")
    p5.add_argument("paths", nargs="+")
    p5.add_argument("--log", type=Path)
    p5.add_argument("--json", action="store_true")
    p6 = sub.add_parser("log", help="explain the plugins' messages in a server log")
    p6.add_argument("file", type=Path)
    p6.add_argument("--json", action="store_true")
    p7 = sub.add_parser("find", help="parameters and link of a mechanic, condition, targeter, trigger")
    p7.add_argument("word")
    p8 = sub.add_parser("install", help="copy generated files into a server, with backups")
    p8.add_argument("source", type=Path)
    p8.add_argument("plugins", type=Path)
    a = parser.parse_args(argv)
    try:
        if a.command == "boss":
            if len(a.data) % 2:
                raise KitError("give pairs of files: boss.json boss.bbmodel")
            marks, files = Marks(), {}
            for data, model in zip(a.data[::2], a.data[1::2]):
                files.update(boss(json.loads(data.read_text(encoding="utf-8")), json.loads(model.read_text(encoding="utf-8")), a.lang, a.pack, marks, a.warn, a.max_health))
            base = f"plugins/MythicMobs/packs/{a.pack}"
            files.update({**marks.files(base), f"{base}/packinfo.yml": pack_info(a.pack, "Bosses made with MCKit")})
            first = json.loads(a.data[0].read_text(encoding="utf-8"))
            return report(names_kit.export_mythic(files, identifier(words(first["name"], "en")) if len(a.data) == 2 else identifier(a.pack), a.out, wish=a.names), a.out)
        if a.command == "mobs":
            spec = json.loads(a.spec.read_text(encoding="utf-8"))
            pack = identifier(spec.get("pack", "MCKitMobs"))
            return report(names_kit.export_mythic(mobs(spec, a.lang, model_clips(a.models) if a.models else None), pack, a.out, f"{pack}Mark", a.names), a.out)
        if a.command == "items":
            return report(MAKERS[a.target](json.loads(a.spec.read_text(encoding="utf-8")), Pack(a.resource_pack), a.lang), a.out)
        if a.command == "example":
            print(json.dumps(EXAMPLES[a.kind], indent=1, ensure_ascii=False))
            return 0
        if a.command == "find":
            print("\n".join(find(a.word)))
            return 0
        if a.command == "install":
            print("\n".join(install(a.source, a.plugins)) or "nothing to do, everything is there already")
            return 0
        findings = Checker(a.paths).found if a.command == "check" else []
        log = a.log if a.command == "check" else a.file
        complaints = read_log(log.read_text(encoding="utf-8", errors="replace")) if log else []
        if a.json:
            print(json.dumps({"findings": [f.as_dict() for f in findings], "log": complaints}, indent=1, ensure_ascii=False))
        else:
            for finding in findings:
                print(finding)
            for c in complaints:
                print(f"LOG     {c['plugin']}: {c['problem']}" + (f"\n        in {c['file']}" if c["file"] else "") + (f"  {c['place']}" if c["place"] else ""))
            print(f"{sum(f.level == 'error' for f in findings)} errors, {sum(f.level == 'warning' for f in findings)} warnings" + (f", {len(complaints)} messages in the log" if log else ""))
        return 1 if any(f.level == "error" for f in findings) else 0
    except (KitError, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
